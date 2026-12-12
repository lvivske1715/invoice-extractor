import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from tests.conftest import make_pdf


def upload(client: TestClient, data: bytes, filename: str = "invoice.pdf"):
    return client.post("/documents", files={"file": (filename, data, "application/pdf")})


def test_upload_creates_document(client: TestClient, storage_dir: Path) -> None:
    data = make_pdf("Invoice 2026-001")

    response = upload(client, data)

    assert response.status_code == 201
    body = response.json()
    sha256 = hashlib.sha256(data).hexdigest()
    assert body["sha256"] == sha256
    assert body["source"] == "upload"
    assert body["filename"] == "invoice.pdf"
    assert body["status"] == "received"
    assert body["has_text"] is True
    assert (storage_dir / f"{sha256}.pdf").read_bytes() == data


def test_upload_same_file_returns_existing(client: TestClient) -> None:
    data = make_pdf("Invoice 2026-002")

    first = upload(client, data)
    second = upload(client, data, filename="copy.pdf")

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]


@pytest.mark.parametrize("data", [b"", b"not a pdf", b"%PDF-1.4\ngarbage"])
def test_upload_rejects_invalid_files(client: TestClient, data: bytes) -> None:
    assert upload(client, data).status_code == 400


def test_upload_rejects_too_large_file(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "max_upload_mb", 0)
    assert upload(client, make_pdf("big")).status_code == 413


def test_get_document_returns_text(client: TestClient) -> None:
    created = upload(client, make_pdf("Total 100.00 EUR")).json()

    response = client.get(f"/documents/{created['id']}")

    assert response.status_code == 200
    assert "Total 100.00 EUR" in response.json()["text"]


def test_get_missing_document(client: TestClient) -> None:
    assert client.get("/documents/999999").status_code == 404


def test_list_documents_newest_first(client: TestClient) -> None:
    first = upload(client, make_pdf("first")).json()
    second = upload(client, make_pdf("second")).json()

    response = client.get("/documents", params={"limit": 2})

    assert response.status_code == 200
    assert [d["id"] for d in response.json()] == [second["id"], first["id"]]
