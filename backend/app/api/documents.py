import hashlib
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_session
from app.models import Document, DocumentSource
from app.schemas import DocumentDetail, DocumentOut
from app.services.pdf import InvalidPdfError, extract_text

router = APIRouter(prefix="/documents", tags=["documents"])

SessionDep = Annotated[Session, Depends(get_session)]


async def read_limited(file: UploadFile, max_bytes: int) -> bytes:
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"file is larger than {settings.max_upload_mb} MB",
        )
    return data


def find_by_sha256(session: Session, sha256: str) -> Document | None:
    return session.scalar(select(Document).where(Document.sha256 == sha256))


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(file: UploadFile, session: SessionDep, response: Response) -> Document:
    data = await read_limited(file, settings.max_upload_mb * 1024 * 1024)
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "file is empty")

    sha256 = hashlib.sha256(data).hexdigest()
    existing = find_by_sha256(session, sha256)
    if existing is not None:
        response.status_code = status.HTTP_200_OK
        return existing

    try:
        text = extract_text(data)
    except InvalidPdfError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    (settings.storage_dir / f"{sha256}.pdf").write_bytes(data)

    document = Document(
        sha256=sha256,
        source=DocumentSource.UPLOAD,
        filename=(file.filename or "upload.pdf")[:255],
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
        response.status_code = status.HTTP_200_OK
        return existing
    return document


@router.get("", response_model=list[DocumentOut])
def list_documents(
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Document]:
    query = select(Document).order_by(Document.id.desc()).limit(limit).offset(offset)
    return list(session.scalars(query))


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(document_id: int, session: SessionDep) -> Document:
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "document not found")
    return document
