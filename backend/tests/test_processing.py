from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.db import engine
from app.models import Document, DocumentSource, DocumentStatus, ReviewItem
from app.services.llm import LLMError
from app.services.processing import (
    LOCK_NAMESPACE,
    pending_document_ids,
    process_document,
    process_pending,
)
from tests.test_extractions import VALID, FakeLLM


def add_document(session: Session, text: str | None, name: str) -> Document:
    document = Document(
        sha256=name.ljust(64, "0"), source=DocumentSource.UPLOAD, filename=name, text=text
    )
    session.add(document)
    session.commit()
    return document


def test_processes_received_document(session: Session) -> None:
    document = add_document(session, "Invoice INV-1", "a1")
    fake = FakeLLM(VALID)

    assert process_document(session, document.id, fake) is True

    assert document.status == DocumentStatus.EXTRACTED
    assert fake.calls == ["Invoice INV-1"]
    assert document.id not in pending_document_ids(session, limit=1000)


def test_document_without_text_goes_to_review(session: Session) -> None:
    document = add_document(session, None, "a2")

    assert process_document(session, document.id, FakeLLM()) is True

    assert document.status == DocumentStatus.NEEDS_REVIEW
    item = session.scalars(select(ReviewItem).where(ReviewItem.document_id == document.id)).one()
    assert item.reason == "document has no text to extract from"
    assert item.extraction_id is None


def test_failed_extraction_is_not_retried(session: Session) -> None:
    document = add_document(session, "Invoice INV-1", "a3")

    assert process_document(session, document.id, FakeLLM(LLMError("HTTP 401", retryable=False)))

    assert document.status == DocumentStatus.FAILED
    assert document.id not in pending_document_ids(session, limit=1000)


def test_skips_documents_locked_by_another_worker(session: Session) -> None:
    document = add_document(session, "Invoice INV-1", "a4")

    with engine.begin() as other_worker:
        other_worker.execute(select(func.pg_advisory_xact_lock(LOCK_NAMESPACE, document.id)))
        assert process_document(session, document.id, FakeLLM()) is False

    assert document.status == DocumentStatus.RECEIVED


def test_skips_documents_that_are_no_longer_received(session: Session) -> None:
    document = add_document(session, "Invoice INV-1", "a5")
    document.status = DocumentStatus.EXTRACTED
    session.commit()

    assert process_document(session, document.id, FakeLLM()) is False


def test_process_pending(session: Session) -> None:
    session.execute(
        update(Document)
        .where(Document.status == DocumentStatus.RECEIVED)
        .values(status=DocumentStatus.FAILED)
    )
    first = add_document(session, "Invoice INV-1", "a6")
    second = add_document(session, None, "a7")

    assert pending_document_ids(session) == [first.id, second.id]
    assert process_pending(session, FakeLLM(VALID)) == 2
    assert pending_document_ids(session) == []
