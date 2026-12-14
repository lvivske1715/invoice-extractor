from dataclasses import dataclass
from typing import Any, Protocol

import anthropic
import httpx
from pydantic import ValidationError

from app.config import settings
from app.services.invoice import INVOICE_JSON_SCHEMA, InvoiceData

PROMPT_VERSION = "invoice-v1"

SYSTEM_PROMPT = """\
You extract structured data from invoices. The user message contains the text of one \
invoice, extracted from a PDF, so the layout may be broken. Invoices can be in any \
language.

Rules:
- Copy values as they appear in the invoice. Do not compute or guess values that are \
not written in it; use null for any field that is not present.
- Dates must be YYYY-MM-DD.
- Currency must be an ISO 4217 code: convert names and symbols, e.g. грн -> UAH, \
€ -> EUR, $ -> USD.
- Amounts are plain numbers: drop currency symbols and thousands separators \
(spaces, commas or dots), keep the decimal part.
- The vendor (supplier) issues the invoice; the customer (buyer) receives it.
- Tax IDs: use the company's VAT or tax registration number as printed.
- Include every line item in the order it appears; amounts are as printed on the line."""

ANTHROPIC_MAX_TOKENS = 16_000
ANTHROPIC_EFFORT = "medium"
ANTHROPIC_FALLBACK_BETA = "server-side-fallback-2026-07-01"


class LLMError(Exception):
    def __init__(
        self,
        message: str,
        *,
        retryable: bool,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
    ) -> None:
        super().__init__(message)
        self.retryable = retryable
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens


class LLMConfigError(Exception):
    pass


@dataclass
class LLMResult:
    invoice: InvoiceData
    input_tokens: int | None
    output_tokens: int | None


class LLMClient(Protocol):
    provider: str
    model: str

    def extract_invoice(self, text: str) -> LLMResult: ...

    def close(self) -> None: ...


def _result(raw: str, input_tokens: int | None, output_tokens: int | None) -> LLMResult:
    try:
        invoice = InvoiceData.model_validate_json(raw)
    except ValidationError as exc:
        raise LLMError(
            f"response does not match schema: {exc}",
            retryable=True,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        ) from exc
    return LLMResult(invoice, input_tokens, output_tokens)


def _is_retryable_status(status_code: int) -> bool:
    return status_code in (408, 409, 429) or status_code >= 500


def _post(http: httpx.Client, url: str, headers: dict[str, str], body: dict) -> dict[str, Any]:
    try:
        response = http.post(url, headers=headers, json=body)
    except httpx.TimeoutException as exc:
        raise LLMError("request timed out", retryable=True) from exc
    except httpx.TransportError as exc:
        raise LLMError(f"connection error: {exc}", retryable=True) from exc

    if response.status_code >= 400:
        raise LLMError(
            f"HTTP {response.status_code}: {response.text[:500]}",
            retryable=_is_retryable_status(response.status_code),
        )
    try:
        return response.json()
    except ValueError as exc:
        raise LLMError("response body is not JSON", retryable=True) from exc


class OpenAIClient:
    provider = "openai"
    url = "https://api.openai.com/v1/chat/completions"

    def __init__(self, api_key: str, model: str, http: httpx.Client | None = None) -> None:
        self.api_key = api_key
        self.model = model
        self.http = http or httpx.Client(timeout=settings.llm_timeout_s)

    def extract_invoice(self, text: str) -> LLMResult:
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "invoice", "strict": True, "schema": INVOICE_JSON_SCHEMA},
            },
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        payload = _post(self.http, self.url, headers, body)

        try:
            message = payload["choices"][0]["message"]
        except (KeyError, IndexError) as exc:
            raise LLMError("unexpected response shape", retryable=True) from exc
        if message.get("refusal"):
            raise LLMError(f"model refused: {message['refusal']}", retryable=False)
        if not isinstance(message.get("content"), str):
            raise LLMError("response has no content", retryable=True)

        usage = payload.get("usage") or {}
        return _result(
            message["content"], usage.get("prompt_tokens"), usage.get("completion_tokens")
        )

    def close(self) -> None:
        self.http.close()


class AnthropicClient:
    provider = "anthropic"

    def __init__(self, client: anthropic.Anthropic, model: str) -> None:
        self.client = client
        self.model = model

    def extract_invoice(self, text: str) -> LLMResult:
        try:
            response = self.client.beta.messages.create(
                model=self.model,
                max_tokens=ANTHROPIC_MAX_TOKENS,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": text}],
                output_config={
                    "effort": ANTHROPIC_EFFORT,
                    "format": {"type": "json_schema", "schema": INVOICE_JSON_SCHEMA},
                },
                betas=[ANTHROPIC_FALLBACK_BETA],
                fallbacks="default",
            )
        except anthropic.APIConnectionError as exc:
            raise LLMError(f"connection error: {exc}", retryable=True) from exc
        except anthropic.APIStatusError as exc:
            raise LLMError(
                f"HTTP {exc.status_code}: {exc.message[:500]}",
                retryable=_is_retryable_status(exc.status_code),
            ) from exc

        if response.stop_reason == "refusal":
            details = response.stop_details
            category = details.category if details else None
            raise LLMError(f"model refused (category: {category})", retryable=False)
        if response.stop_reason == "max_tokens":
            raise LLMError("response was cut off at max_tokens", retryable=False)

        text_blocks = [block.text for block in response.content if block.type == "text"]
        if not text_blocks:
            raise LLMError("response has no text block", retryable=True)

        return _result(text_blocks[0], response.usage.input_tokens, response.usage.output_tokens)

    def close(self) -> None:
        self.client.close()


def get_llm_client() -> LLMClient:
    if settings.llm_provider == "openai":
        if not settings.openai_api_key:
            raise LLMConfigError("OPENAI_API_KEY is not set")
        return OpenAIClient(settings.openai_api_key, settings.llm_model)
    if settings.llm_provider == "anthropic":
        if not settings.anthropic_api_key:
            raise LLMConfigError("ANTHROPIC_API_KEY is not set")
        client = anthropic.Anthropic(
            api_key=settings.anthropic_api_key,
            timeout=settings.llm_timeout_s,
            # Retries are done by the extraction service so every attempt is counted in the run.
            max_retries=0,
        )
        return AnthropicClient(client, settings.llm_model)
    raise LLMConfigError(f"unknown LLM_PROVIDER {settings.llm_provider!r}")
