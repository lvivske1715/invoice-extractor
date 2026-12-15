import hashlib

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Document, DocumentSource
from app.services.pdf import extract_text


def find_by_sha256(session: Session, sha256: str) -> Document | None:
    return session.scalar(select(Document).where(Document.sha256 == sha256))


def store_pdf(
    session: Session,
    data: bytes,
    *,
    filename: str,
    source: DocumentSource,
    sender: str | None = None,
) -> tuple[Document, bool]:
    """Save a PDF as a document; returns the document and whether it was created."""
    sha256 = hashlib.sha256(data).hexdigest()
    existing = find_by_sha256(session, sha256)
    if existing is not None:
        return existing, False

    text = extract_text(data)

    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    (settings.storage_dir / f"{sha256}.pdf").write_bytes(data)

    document = Document(
        sha256=sha256,
        source=source,
        filename=filename[:255],
        sender=sender[:255] if sender else None,
        text=text or None,
    )
    session.add(document)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        existing = find_by_sha256(session, sha256)
        if existing is None:
            raise
        return existing, False
    return document, True
