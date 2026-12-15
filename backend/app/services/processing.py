import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import engine
from app.models import Document, DocumentStatus
from app.services.extraction import (
    DocumentNotExtractableError,
    ExtractionFailedError,
    extract_document,
)
from app.services.llm import LLMClient
from app.services.review import open_review

log = logging.getLogger(__name__)

LOCK_NAMESPACE = 1
BATCH_SIZE = 20


def pending_document_ids(session: Session, limit: int = BATCH_SIZE) -> list[int]:
    query = (
        select(Document.id)
        .where(Document.status == DocumentStatus.RECEIVED)
        .order_by(Document.id)
        .limit(limit)
    )
    return list(session.scalars(query))


def process_document(session: Session, document_id: int, client: LLMClient) -> bool:
    with engine.begin() as lock:
        if not lock.scalar(select(func.pg_try_advisory_xact_lock(LOCK_NAMESPACE, document_id))):
            return False
        document = session.get(Document, document_id, populate_existing=True)
        if document is None or document.status != DocumentStatus.RECEIVED:
            return False
        try:
            extract_document(session, document, client)
        except DocumentNotExtractableError as exc:
            open_review(session, document, str(exc))
            session.commit()
        except ExtractionFailedError as exc:
            log.warning("document %s: extraction failed: %s", document_id, exc)
        log.info("document %s: %s", document_id, document.status)
        return True


def process_pending(session: Session, client: LLMClient) -> int:
    return sum(
        process_document(session, document_id, client)
        for document_id in pending_document_ids(session)
    )
