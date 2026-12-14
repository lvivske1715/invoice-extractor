import pytest

from app.services.pdf import InvalidPdfError, extract_text
from tests.conftest import make_pdf


def test_extract_text() -> None:
    assert "Invoice 2026-001" in extract_text(make_pdf("Invoice 2026-001"))


def test_rejects_non_pdf() -> None:
    with pytest.raises(InvalidPdfError):
        extract_text(b"hello")


def test_rejects_broken_pdf() -> None:
    with pytest.raises(InvalidPdfError):
        extract_text(b"%PDF-1.4\ngarbage")
