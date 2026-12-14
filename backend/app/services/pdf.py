from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PdfReadError

PDF_MAGIC = b"%PDF-"


class InvalidPdfError(ValueError):
    pass


def extract_text(data: bytes) -> str:
    if not data.startswith(PDF_MAGIC):
        raise InvalidPdfError("file is not a PDF")
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise InvalidPdfError("encrypted PDFs are not supported")
        pages = [page.extract_text() or "" for page in reader.pages]
    except PdfReadError as exc:
        raise InvalidPdfError(f"cannot read PDF: {exc}") from exc
    return "\n\n".join(page.strip() for page in pages).strip()
