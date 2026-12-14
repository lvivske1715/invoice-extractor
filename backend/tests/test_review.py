from typing import Any

from fastapi.testclient import TestClient

from tests.test_extractions import VALID, FakeLLM, upload_invoice, use_llm

INVALID = {**VALID, "total": "999"}


def needs_review(client: TestClient) -> dict[str, Any]:
    use_llm(FakeLLM(INVALID))
    document_id = upload_invoice(client)
    client.post(f"/documents/{document_id}/extract")
    [item] = review_items(client, document_id)
    return item


def review_items(client: TestClient, document_id: int, status: str = "open") -> list[dict]:
    params = {"document_id": document_id, "status": status}
    return client.get("/review-items", params=params).json()


def document(client: TestClient, document_id: int) -> dict[str, Any]:
    return client.get(f"/documents/{document_id}").json()


def test_invalid_extraction_is_listed(client: TestClient) -> None:
    item = needs_review(client)

    assert item["status"] == "open"
    assert item["reason"] == "subtotal + tax_amount != total"
    assert item["resolved_at"] is None
    assert document(client, item["document_id"])["status"] == "needs_review"


def test_detail_includes_document_and_extraction(client: TestClient) -> None:
    item = needs_review(client)

    detail = client.get(f"/review-items/{item['id']}").json()

    assert "INV-1" in detail["document"]["text"]
    assert detail["extraction"]["id"] == item["extraction_id"]
    assert detail["extraction"]["data"]["issues"] == ["subtotal + tax_amount != total"]


def test_approve_as_is(client: TestClient) -> None:
    item = needs_review(client)

    response = client.post(f"/review-items/{item['id']}/approve", json={"note": "checked"})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "approved"
    assert body["note"] == "checked"
    assert body["resolved_at"] is not None
    assert document(client, item["document_id"])["status"] == "approved"
    assert review_items(client, item["document_id"]) == []
    assert review_items(client, item["document_id"], "approved") == [body]


def test_approve_without_body(client: TestClient) -> None:
    item = needs_review(client)
    assert client.post(f"/review-items/{item['id']}/approve").status_code == 200


def test_approve_with_correction_saves_manual_extraction(client: TestClient) -> None:
    item = needs_review(client)

    response = client.post(f"/review-items/{item['id']}/approve", json={"invoice": VALID})

    assert response.status_code == 200
    latest = client.get(f"/documents/{item['document_id']}/extractions").json()[0]
    assert latest["run_id"] is None
    assert latest["is_valid"] is True
    assert latest["data"] == {"invoice": VALID, "issues": []}


def test_invalid_correction_is_rejected(client: TestClient) -> None:
    item = needs_review(client)

    response = client.post(f"/review-items/{item['id']}/approve", json={"invoice": INVALID})

    assert response.status_code == 422
    assert response.json()["detail"]["issues"] == ["subtotal + tax_amount != total"]
    assert client.get(f"/review-items/{item['id']}").json()["status"] == "open"


def test_reject(client: TestClient) -> None:
    item = needs_review(client)

    response = client.post(f"/review-items/{item['id']}/reject", json={"note": "duplicate"})

    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    assert document(client, item["document_id"])["status"] == "rejected"
    assert client.post(f"/documents/{item['document_id']}/extract").status_code == 409


def test_closed_item_cannot_be_resolved_again(client: TestClient) -> None:
    item = needs_review(client)
    client.post(f"/review-items/{item['id']}/approve")

    assert client.post(f"/review-items/{item['id']}/approve").status_code == 409
    assert client.post(f"/review-items/{item['id']}/reject").status_code == 409


def test_new_extraction_supersedes_open_item(client: TestClient) -> None:
    item = needs_review(client)
    use_llm(FakeLLM(VALID))

    client.post(f"/documents/{item['document_id']}/extract")

    old = client.get(f"/review-items/{item['id']}").json()
    assert old["status"] == "superseded"
    assert old["resolved_at"] is not None
    assert document(client, item["document_id"])["status"] == "extracted"
    assert review_items(client, item["document_id"]) == []


def test_missing_review_item(client: TestClient) -> None:
    assert client.get("/review-items/999999").status_code == 404
    assert client.post("/review-items/999999/approve").status_code == 404
    assert client.post("/review-items/999999/reject").status_code == 404


def test_unknown_status_filter(client: TestClient) -> None:
    assert client.get("/review-items?status=bogus").status_code == 422
