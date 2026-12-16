from email.message import EmailMessage
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from httpx import Response

from app.config import settings
from app.services.mail import parse_email
from tests.conftest import make_pdf

PDF = "application/pdf"


def make_email(
    *attachments: tuple[str, bytes, str],
    sender: str = "Acme Billing <billing@acme.test>",
) -> bytes:
    message = EmailMessage()
    message["From"] = sender
    message["To"] = "invoices@example.test"
    message["Subject"] = "Invoice for December"
    message["Message-ID"] = "<msg-1@acme.test>"
    message.set_content("Please find the invoice attached.")
    for filename, data, content_type in attachments:
        maintype, subtype = content_type.split("/")
        message.add_attachment(data, maintype=maintype, subtype=subtype, filename=filename)
    return message.as_bytes()


def post_email(client: TestClient, raw: bytes) -> Response:
    return client.post("/emails", files={"file": ("message.eml", raw, "message/rfc822")})


def test_parse_email_finds_pdf_attachments() -> None:
    raw = make_email(
        ("a.pdf", b"%PDF-a", PDF),
        ("b.PDF", b"%PDF-b", "application/octet-stream"),
        ("logo.png", b"\x89PNG", "image/png"),
    )

    parsed = parse_email(raw)

    assert parsed.sender == "billing@acme.test"
    assert parsed.subject == "Invoice for December"
    assert parsed.message_id == "<msg-1@acme.test>"
    assert [(a.filename, a.data) for a in parsed.attachments] == [
        ("a.pdf", b"%PDF-a"),
        ("b.PDF", b"%PDF-b"),
    ]


def test_parse_email_finds_pdf_in_forwarded_message() -> None:
    inner = EmailMessage()
    inner["From"] = "vendor@shop.test"
    inner.set_content("original")
    inner.add_attachment(b"%PDF-inner", maintype="application", subtype="pdf", filename="in.pdf")
    outer = EmailMessage()
    outer["From"] = "colleague@example.test"
    outer.set_content("forwarding")
    outer.add_attachment(inner)

    parsed = parse_email(outer.as_bytes())

    assert parsed.sender == "colleague@example.test"
    assert [a.data for a in parsed.attachments] == [b"%PDF-inner"]


def test_parse_email_with_encoded_sender_name() -> None:
    parsed = parse_email(make_email(sender="Бухгалтерія <buh@firma.test>"))
    assert parsed.sender == "buh@firma.test"
    assert parsed.attachments == []


def test_ingest_email_creates_documents(client: TestClient, storage_dir: Path) -> None:
    first, second = make_pdf("Invoice E-1"), make_pdf("Invoice E-2")

    response = post_email(client, make_email(("e1.pdf", first, PDF), ("e2.pdf", second, PDF)))

    assert response.status_code == 200
    body = response.json()
    assert body["sender"] == "billing@acme.test"
    assert body["skipped"] == []
    documents = body["documents"]
    assert [d["filename"] for d in documents] == ["e1.pdf", "e2.pdf"]
    assert all(d["source"] == "email" and d["status"] == "received" for d in documents)
    assert all(d["sender"] == "billing@acme.test" for d in documents)
    assert len(list(storage_dir.iterdir())) == 2
    detail = client.get(f"/documents/{documents[0]['id']}").json()
    assert "Invoice E-1" in detail["text"]


def test_ingest_same_email_twice_returns_same_documents(client: TestClient) -> None:
    pdf = make_pdf("Invoice E-3")
    raw = make_email(("e3.pdf", pdf, PDF), ("e3-copy.pdf", pdf, PDF))

    first = post_email(client, raw).json()["documents"]
    second = post_email(client, raw).json()["documents"]

    assert len(first) == 1
    assert [d["id"] for d in second] == [first[0]["id"]]


def test_invalid_attachment_is_skipped(client: TestClient) -> None:
    raw = make_email(("broken.pdf", b"not a pdf", PDF), ("ok.pdf", make_pdf("Invoice E-4"), PDF))

    body = post_email(client, raw).json()

    assert [d["filename"] for d in body["documents"]] == ["ok.pdf"]
    assert body["skipped"] == [{"filename": "broken.pdf", "reason": "file is not a PDF"}]


def test_too_large_attachment_is_skipped(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "max_upload_mb", 0)

    body = post_email(client, make_email(("big.pdf", make_pdf("Invoice E-5"), PDF))).json()

    assert body["documents"] == []
    assert body["skipped"] == [{"filename": "big.pdf", "reason": "attachment is larger than 0 MB"}]


def test_email_without_attachments(client: TestClient) -> None:
    body = post_email(client, make_email()).json()
    assert body["documents"] == []
    assert body["skipped"] == []


def test_rejects_empty_and_too_large_emails(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert post_email(client, b"").status_code == 400
    monkeypatch.setattr(settings, "max_email_mb", 0)
    assert post_email(client, make_email()).status_code == 413
