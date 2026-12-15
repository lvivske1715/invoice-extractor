from fastapi import APIRouter, HTTPException, UploadFile, status

from app.api.deps import SessionDep, read_limited
from app.config import settings
from app.schemas import EmailIngestOut
from app.services.mail import EmailIngestResult, ingest_email

router = APIRouter(prefix="/emails", tags=["emails"])


@router.post("", response_model=EmailIngestOut)
async def ingest(file: UploadFile, session: SessionDep) -> EmailIngestResult:
    """Store the PDF attachments of a raw email (.eml) as documents."""
    raw = await read_limited(file, settings.max_email_mb)
    if not raw:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "file is empty")
    return ingest_email(session, raw)
