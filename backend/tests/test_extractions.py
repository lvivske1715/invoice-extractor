from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.extractions import llm_client
from app.config import settings
from app.main import app
from app.models import Document, ReviewItem
from app.services.invoice import InvoiceData
from app.services.llm import LLMError, LLMResult
from tests.conftest import make_pdf, upload
from tests.test_invoice import make_invoice

VALID = make_invoice().model_dump(mode="json")


class FakeLLM:
    provider = "fake"
    model = "fake-model"

    def __init__(self, *responses: dict[str, Any] | LLMError) -> None:
        self.responses = list(responses)
        self.calls: list[str] = []

    def extract_invoice(self, text: str) -> LLMResult:
        self.calls.append(text)
        response = self.responses.pop(0)
        if isinstance(response, LLMError):
            raise response
        return LLMResult(InvoiceData.model_validate(response), input_tokens=100, output_tokens=20)

    def close(self) -> None:
        pass


@pytest.fixture(autouse=True)
def no_retry_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_retry_delay_s", 0)


def use_llm(fake: FakeLLM) -> FakeLLM:
    app.dependency_overrides[llm_client] = lambda: fake
    return fake


def upload_invoice(client: TestClient, text: str = "Invoice INV-1 Total 238.00 EUR") -> int:
    return upload(client, make_pdf(text)).json()["id"]


def document_status(client: TestClient, document_id: int) -> str:
    return client.get(f"/documents/{document_id}").json()["status"]


def test_valid_extraction(client: TestClient) -> None:
    fake = use_llm(FakeLLM(VALID))
    document_id = upload_invoice(client)

    response = client.post(f"/documents/{document_id}/extract")

    assert response.status_code == 201
    body = response.json()
    assert body["is_valid"] is True
    assert body["data"]["issues"] == []
    assert body["data"]["invoice"]["total"] == "238"
    assert "INV-1" in fake.calls[0]
    assert document_status(client, document_id) == "extracted"

    runs = client.get(f"/documents/{document_id}/runs").json()
    assert len(runs) == 1
    assert runs[0]["status"] == "succeeded"
    assert runs[0]["attempts"] == 1
    assert runs[0]["provider"] == "fake"
    assert runs[0]["prompt_version"] == "invoice-v1"
    assert (runs[0]["input_tokens"], runs[0]["output_tokens"]) == (100, 20)
    assert runs[0]["latency_ms"] is not None


def test_invalid_extraction_goes_to_review(client: TestClient, session: Session) -> None:
    use_llm(FakeLLM({**VALID, "total": "999"}))
    document_id = upload_invoice(client)

    body = client.post(f"/documents/{document_id}/extract").json()

    assert body["is_valid"] is False
    assert body["data"]["issues"] == ["subtotal + tax_amount != total"]
    assert document_status(client, document_id) == "needs_review"
    review = session.scalars(select(ReviewItem).where(ReviewItem.document_id == document_id)).one()
    assert review.extraction_id == body["id"]
    assert review.status == "open"
    assert review.reason == "subtotal + tax_amount != total"


def test_retries_transient_errors(client: TestClient) -> None:
    fake = use_llm(
        FakeLLM(
            LLMError("HTTP 503", retryable=True),
            LLMError("bad shape", retryable=True, input_tokens=100, output_tokens=20),
            VALID,
        )
    )
    document_id = upload_invoice(client)

    response = client.post(f"/documents/{document_id}/extract")

    assert response.status_code == 201
    assert len(fake.calls) == 3
    run = client.get(f"/documents/{document_id}/runs").json()[0]
    assert run["attempts"] == 3
    assert run["status"] == "succeeded"
    assert run["input_tokens"] == 200


def test_fails_after_max_attempts(client: TestClient) -> None:
    errors = [LLMError(f"HTTP 503 #{i}", retryable=True) for i in range(settings.llm_max_attempts)]
    use_llm(FakeLLM(*errors))
    document_id = upload_invoice(client)

    response = client.post(f"/documents/{document_id}/extract")

    assert response.status_code == 502
    assert document_status(client, document_id) == "failed"
    run = client.get(f"/documents/{document_id}/runs").json()[0]
    assert run["status"] == "failed"
    assert run["attempts"] == settings.llm_max_attempts
    assert run["error"] == f"HTTP 503 #{settings.llm_max_attempts - 1}"
    assert client.get(f"/documents/{document_id}/extractions").json() == []


def test_does_not_retry_permanent_errors(client: TestClient) -> None:
    fake = use_llm(FakeLLM(LLMError("HTTP 401", retryable=False), VALID))
    document_id = upload_invoice(client)

    assert client.post(f"/documents/{document_id}/extract").status_code == 502
    assert len(fake.calls) == 1


def test_failed_document_can_be_extracted_again(client: TestClient) -> None:
    use_llm(FakeLLM(LLMError("HTTP 401", retryable=False), VALID))
    document_id = upload_invoice(client)

    assert client.post(f"/documents/{document_id}/extract").status_code == 502
    assert client.post(f"/documents/{document_id}/extract").status_code == 201
    assert document_status(client, document_id) == "extracted"
    assert len(client.get(f"/documents/{document_id}/runs").json()) == 2


def test_too_long_text_is_rejected(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_max_input_chars", 10)
    fake = use_llm(FakeLLM(VALID))
    document_id = upload_invoice(client)

    response = client.post(f"/documents/{document_id}/extract")

    assert response.status_code == 422
    assert "LLM_MAX_INPUT_CHARS" in response.json()["detail"]
    assert fake.calls == []


def test_document_without_text(client: TestClient, session: Session) -> None:
    fake = use_llm(FakeLLM(VALID))
    document = Document(sha256="0" * 64, source="upload", filename="scan.pdf", text=None)
    session.add(document)
    session.commit()

    assert client.post(f"/documents/{document.id}/extract").status_code == 422
    assert fake.calls == []


def test_final_document_is_not_extracted(client: TestClient, session: Session) -> None:
    use_llm(FakeLLM(VALID))
    document_id = upload_invoice(client)
    session.get(Document, document_id).status = "approved"
    session.commit()

    assert client.post(f"/documents/{document_id}/extract").status_code == 409


def test_missing_document(client: TestClient) -> None:
    use_llm(FakeLLM())
    assert client.post("/documents/999999/extract").status_code == 404
    assert client.get("/documents/999999/extractions").status_code == 404
    assert client.get("/documents/999999/runs").status_code == 404


def test_missing_api_key_returns_503(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "openai_api_key", "")
    document_id = upload_invoice(client)

    response = client.post(f"/documents/{document_id}/extract")

    assert response.status_code == 503
    assert response.json()["detail"] == "OPENAI_API_KEY is not set"
