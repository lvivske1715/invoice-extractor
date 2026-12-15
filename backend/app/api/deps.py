from typing import Annotated

from fastapi import Depends, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Document

SessionDep = Annotated[Session, Depends(get_session)]


def get_document_or_404(session: Session, document_id: int) -> Document:
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "document not found")
    return document


async def read_limited(file: UploadFile, max_mb: int) -> bytes:
    max_bytes = max_mb * 1024 * 1024
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"file is larger than {max_mb} MB")
    return data
