from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.api.deps import SessionDep, get_document_or_404
from app.models import Extraction, Run
from app.schemas import ExtractionOut, RunOut
from app.services.extraction import (
    DocumentNotExtractableError,
    ExtractionFailedError,
    extract_document,
)
from app.services.llm import LLMClient, LLMConfigError, get_llm_client

router = APIRouter(prefix="/documents", tags=["extractions"])


def llm_client() -> Iterator[LLMClient]:
    try:
        client = get_llm_client()
    except LLMConfigError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    try:
        yield client
    finally:
        client.close()


@router.post(
    "/{document_id}/extract",
    response_model=ExtractionOut,
    status_code=status.HTTP_201_CREATED,
)
def extract(
    document_id: int,
    session: SessionDep,
    client: Annotated[LLMClient, Depends(llm_client)],
) -> Extraction:
    document = get_document_or_404(session, document_id)
    try:
        return extract_document(session, document, client)
    except DocumentNotExtractableError as exc:
        code = status.HTTP_409_CONFLICT if exc.conflict else status.HTTP_422_UNPROCESSABLE_CONTENT
        raise HTTPException(code, str(exc)) from exc
    except ExtractionFailedError as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, f"extraction failed (run {exc.run.id}): {exc.run.error}"
        ) from exc


@router.get("/{document_id}/extractions", response_model=list[ExtractionOut])
def list_extractions(document_id: int, session: SessionDep) -> list[Extraction]:
    get_document_or_404(session, document_id)
    query = (
        select(Extraction)
        .where(Extraction.document_id == document_id)
        .order_by(Extraction.id.desc())
    )
    return list(session.scalars(query))


@router.get("/{document_id}/runs", response_model=list[RunOut])
def list_runs(document_id: int, session: SessionDep) -> list[Run]:
    get_document_or_404(session, document_id)
    query = select(Run).where(Run.document_id == document_id).order_by(Run.id.desc())
    return list(session.scalars(query))
