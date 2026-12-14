import time
from collections.abc import Callable

from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    Document,
    DocumentStatus,
    Extraction,
    ReviewItem,
    Run,
    RunStatus,
)
from app.services.invoice import InvoiceData, validate_invoice
from app.services.llm import PROMPT_VERSION, LLMClient, LLMError
from app.services.review import supersede_open_reviews

FINAL_STATUSES = {DocumentStatus.APPROVED, DocumentStatus.REJECTED}


class DocumentNotExtractableError(Exception):
    def __init__(self, reason: str, *, conflict: bool = False) -> None:
        super().__init__(reason)
        self.conflict = conflict


class ExtractionFailedError(Exception):
    def __init__(self, run: Run) -> None:
        super().__init__(run.error)
        self.run = run


def check_extractable(document: Document) -> None:
    if document.status in FINAL_STATUSES:
        raise DocumentNotExtractableError(f"document is already {document.status}", conflict=True)
    if not document.text:
        raise DocumentNotExtractableError("document has no text to extract from")
    if len(document.text) > settings.llm_max_input_chars:
        raise DocumentNotExtractableError(
            f"document text is {len(document.text)} characters, "
            f"the limit is {settings.llm_max_input_chars} (LLM_MAX_INPUT_CHARS)"
        )


def _add_usage(run: Run, input_tokens: int | None, output_tokens: int | None) -> None:
    run.input_tokens = ((run.input_tokens or 0) + (input_tokens or 0)) or None
    run.output_tokens = ((run.output_tokens or 0) + (output_tokens or 0)) or None


def _call_with_retries(
    client: LLMClient, text: str, run: Run, sleep: Callable[[float], None]
) -> InvoiceData:
    while True:
        run.attempts += 1
        try:
            result = client.extract_invoice(text)
        except LLMError as exc:
            _add_usage(run, exc.input_tokens, exc.output_tokens)
            if not exc.retryable or run.attempts >= settings.llm_max_attempts:
                raise
            sleep(settings.llm_retry_delay_s * 2 ** (run.attempts - 1))
            continue
        _add_usage(run, result.input_tokens, result.output_tokens)
        return result.invoice


def extract_document(
    session: Session,
    document: Document,
    client: LLMClient,
    sleep: Callable[[float], None] = time.sleep,
) -> Extraction:
    check_extractable(document)

    run = Run(
        document=document,
        provider=client.provider,
        model=client.model,
        prompt_version=PROMPT_VERSION,
        status=RunStatus.STARTED,
        attempts=0,
    )
    session.add(run)
    session.commit()

    started = time.monotonic()
    try:
        invoice = _call_with_retries(client, document.text, run, sleep)
    except LLMError as exc:
        run.status = RunStatus.FAILED
        run.error = str(exc)[:2000]
        document.status = DocumentStatus.FAILED
        raise ExtractionFailedError(run) from exc
    else:
        run.status = RunStatus.SUCCEEDED
    finally:
        run.latency_ms = int((time.monotonic() - started) * 1000)
        session.commit()

    supersede_open_reviews(session, document.id)
    issues = validate_invoice(invoice)
    extraction = Extraction(
        document=document,
        run_id=run.id,
        data={"invoice": invoice.model_dump(mode="json"), "issues": issues},
        is_valid=not issues,
    )
    session.add(extraction)

    if issues:
        document.status = DocumentStatus.NEEDS_REVIEW
        session.flush()
        session.add(
            ReviewItem(
                document_id=document.id,
                extraction_id=extraction.id,
                reason="; ".join(issues),
            )
        )
    else:
        document.status = DocumentStatus.EXTRACTED

    session.commit()
    return extraction
