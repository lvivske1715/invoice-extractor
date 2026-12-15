from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from app.models import Document, DocumentStatus, Extraction
from app.services.invoice import InvoiceData

IGNORED_STATUSES = (DocumentStatus.REJECTED, DocumentStatus.FAILED)


def _invoice_field(name: str) -> ColumnElement[str]:
    return func.lower(func.trim(Extraction.data[("invoice", name)].astext))


def _normalize(value: str) -> str:
    return value.strip().lower()


def find_duplicates(session: Session, document_id: int, invoice: InvoiceData) -> list[str]:
    if invoice.vendor_tax_id:
        vendor_field, vendor = "vendor_tax_id", invoice.vendor_tax_id
    else:
        vendor_field, vendor = "vendor_name", invoice.vendor_name
    if not invoice.invoice_number or not vendor:
        return []

    query = (
        select(Extraction.document_id)
        .join(Document)
        .where(
            Extraction.document_id != document_id,
            Document.status.not_in(IGNORED_STATUSES),
            _invoice_field("invoice_number") == _normalize(invoice.invoice_number),
            _invoice_field(vendor_field) == _normalize(vendor),
        )
        .distinct()
        .order_by(Extraction.document_id)
    )
    return [f"possible duplicate of document #{id_}" for id_ in session.scalars(query)]
