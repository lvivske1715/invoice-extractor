from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import select

from app.api.deps import SessionDep, get_document_or_404, read_limited
from app.config import settings
from app.models import Document, DocumentSource
from app.schemas import DocumentDetail, DocumentOut
from app.services.documents import store_pdf
from app.services.pdf import InvalidPdfError

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(file: UploadFile, session: SessionDep, response: Response) -> Document:
    data = await read_limited(file, settings.max_upload_mb)
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "file is empty")

    try:
        document, created = store_pdf(
            session, data, filename=file.filename or "upload.pdf", source=DocumentSource.UPLOAD
        )
    except InvalidPdfError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    if not created:
        response.status_code = status.HTTP_200_OK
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
    return get_document_or_404(session, document_id)
