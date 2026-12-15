import email
from dataclasses import dataclass, field
from email import policy
from email.message import Message
from email.utils import parseaddr

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Document, DocumentSource
from app.services.documents import store_pdf
from app.services.pdf import InvalidPdfError

PDF_CONTENT_TYPES = {"application/pdf", "application/x-pdf"}


@dataclass
class Attachment:
    filename: str
    data: bytes


@dataclass
class ParsedEmail:
    message_id: str | None
    sender: str | None
    subject: str | None
    attachments: list[Attachment]


@dataclass
class SkippedAttachment:
    filename: str
    reason: str


@dataclass
class EmailIngestResult:
    message_id: str | None
    sender: str | None
    subject: str | None
    documents: list[Document] = field(default_factory=list)
    skipped: list[SkippedAttachment] = field(default_factory=list)


def _header(message: Message, name: str) -> str | None:
    value = message.get(name)
    if value is None:
        return None
    return str(value).strip() or None


def _is_pdf(part: Message) -> bool:
    filename = part.get_filename() or ""
    return part.get_content_type() in PDF_CONTENT_TYPES or filename.lower().endswith(".pdf")


def parse_email(raw: bytes) -> ParsedEmail:
    message = email.message_from_bytes(raw, policy=policy.default)
    attachments = [
        Attachment(part.get_filename() or "attachment.pdf", part.get_payload(decode=True) or b"")
        for part in message.walk()
        if not part.is_multipart() and _is_pdf(part)
    ]
    _, sender = parseaddr(_header(message, "From") or "")
    return ParsedEmail(
        message_id=_header(message, "Message-ID"),
        sender=sender or None,
        subject=_header(message, "Subject"),
        attachments=attachments,
    )


def ingest_email(session: Session, raw: bytes) -> EmailIngestResult:
    """Store every PDF attached to a raw RFC 822 email as a document."""
    parsed = parse_email(raw)
    result = EmailIngestResult(parsed.message_id, parsed.sender, parsed.subject)
    max_bytes = settings.max_upload_mb * 1024 * 1024

    for attachment in parsed.attachments:
        if len(attachment.data) > max_bytes:
            reason = f"attachment is larger than {settings.max_upload_mb} MB"
            result.skipped.append(SkippedAttachment(attachment.filename, reason))
            continue
        try:
            document, _ = store_pdf(
                session,
                attachment.data,
                filename=attachment.filename,
                source=DocumentSource.EMAIL,
                sender=parsed.sender,
            )
        except InvalidPdfError as exc:
            result.skipped.append(SkippedAttachment(attachment.filename, str(exc)))
            continue
        if document not in result.documents:
            result.documents.append(document)

    return result
