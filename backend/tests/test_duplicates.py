from fastapi.testclient import TestClient

from tests.test_extractions import VALID, FakeLLM, upload_invoice, use_llm


def extract(client: TestClient, text: str) -> dict:
    document_id = upload_invoice(client, text)
    return client.post(f"/documents/{document_id}/extract").json()


def test_same_number_and_vendor_is_a_duplicate(client: TestClient) -> None:
    use_llm(FakeLLM(VALID, {**VALID, "invoice_number": " inv-1 ", "vendor_name": "ACME"}))
    first = extract(client, "Invoice INV-1 original")

    second = extract(client, "Invoice INV-1 sent again")

    assert first["is_valid"] is True
    assert second["is_valid"] is False
    assert second["data"]["issues"] == [f"possible duplicate of document #{first['document_id']}"]
    status = client.get(f"/documents/{second['document_id']}").json()["status"]
    assert status == "needs_review"


def test_vendor_name_is_used_without_tax_id(client: TestClient) -> None:
    invoice = {**VALID, "vendor_tax_id": None}
    use_llm(
        FakeLLM(
            invoice, {**invoice, "vendor_name": "acme gmbh"}, {**invoice, "vendor_name": "Other"}
        )
    )
    first = extract(client, "Invoice INV-1 one")

    assert extract(client, "Invoice INV-1 two")["data"]["issues"] == [
        f"possible duplicate of document #{first['document_id']}"
    ]
    assert extract(client, "Invoice INV-1 three")["is_valid"] is True


def test_rejected_documents_are_not_duplicates(client: TestClient) -> None:
    use_llm(FakeLLM({**VALID, "total": "999"}, VALID))
    first = extract(client, "Invoice INV-1 wrong")
    [item] = client.get("/review-items", params={"document_id": first["document_id"]}).json()
    client.post(f"/review-items/{item['id']}/reject")

    assert extract(client, "Invoice INV-1 fixed")["is_valid"] is True


def test_reextraction_is_not_a_duplicate_of_itself(client: TestClient) -> None:
    use_llm(FakeLLM(VALID, VALID))
    document_id = upload_invoice(client)
    client.post(f"/documents/{document_id}/extract")

    assert client.post(f"/documents/{document_id}/extract").json()["is_valid"] is True
