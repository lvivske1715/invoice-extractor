from datetime import UTC, datetime

from sqlalchemy import func, update
from sqlalchemy.orm import Session

from app.models import Document, DocumentStatus, Extraction, ReviewItem, ReviewStatus
from app.services.invoice import InvoiceData, validate_invoice


class ReviewItemClosedError(Exception):
    pass


class InvalidCorrectionError(Exception):
    def __init__(self, issues: list[str]) -> None:
        super().__init__("; ".join(issues))
        self.issues = issues


def supersede_open_reviews(session: Session, document_id: int) -> None:
    session.execute(
        update(ReviewItem)
        .where(ReviewItem.document_id == document_id, ReviewItem.status == ReviewStatus.OPEN)
        .values(status=ReviewStatus.SUPERSEDED, resolved_at=func.now())
    )


def open_review(
    session: Session, document: Document, reason: str, extraction: Extraction | None = None
) -> None:
    document.status = DocumentStatus.NEEDS_REVIEW
    session.add(ReviewItem(document=document, extraction=extraction, reason=reason))


def _resolve(item: ReviewItem, status: ReviewStatus, note: str | None) -> None:
    if item.status != ReviewStatus.OPEN:
        raise ReviewItemClosedError(f"review item is already {item.status}")
    item.status = status
    item.note = note
    item.resolved_at = datetime.now(UTC)


def approve(
    session: Session, item: ReviewItem, correction: InvoiceData | None, note: str | None
) -> ReviewItem:
    if correction is not None:
        issues = validate_invoice(correction)
        if issues:
            raise InvalidCorrectionError(issues)
    _resolve(item, ReviewStatus.APPROVED, note)
    if correction is not None:
        session.add(
            Extraction(
                document_id=item.document_id,
                run_id=None,
                data={"invoice": correction.model_dump(mode="json"), "issues": []},
                is_valid=True,
            )
        )
    item.document.status = DocumentStatus.APPROVED
    session.commit()
    return item


def reject(session: Session, item: ReviewItem, note: str | None) -> ReviewItem:
    _resolve(item, ReviewStatus.REJECTED, note)
    item.document.status = DocumentStatus.REJECTED
    session.commit()
    return item
