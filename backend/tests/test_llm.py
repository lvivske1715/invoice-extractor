import json
from collections.abc import Callable
from typing import Any

import anthropic
import httpx
import httpx2
import pytest

from app.config import settings
from app.services.llm import (
    AnthropicClient,
    LLMClient,
    LLMConfigError,
    LLMError,
    OpenAIClient,
    get_llm_client,
)
from tests.test_invoice import make_invoice

INVOICE = make_invoice()
INVOICE_JSON = INVOICE.model_dump_json()


def llm_error(client: LLMClient) -> LLMError:
    with pytest.raises(LLMError) as exc:
        client.extract_invoice("text")
    return exc.value


def openai_client(handler: Callable[[httpx.Request], httpx.Response]) -> OpenAIClient:
    return OpenAIClient("key", "test-model", httpx.Client(transport=httpx.MockTransport(handler)))


def openai_response(content: str | None, refusal: str | None = None) -> httpx.Response:
    message = {"role": "assistant", "content": content, "refusal": refusal}
    return httpx.Response(
        200,
        json={
            "choices": [{"message": message}],
            "usage": {"prompt_tokens": 120, "completion_tokens": 30},
        },
    )


def test_openai_parses_json_output() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return openai_response(INVOICE_JSON)

    result = openai_client(handler).extract_invoice("text")

    assert result.invoice == INVOICE
    assert (result.input_tokens, result.output_tokens) == (120, 30)
    body = json.loads(requests[0].content)
    assert requests[0].headers["Authorization"] == "Bearer key"
    assert body["model"] == "test-model"
    assert body["response_format"]["json_schema"]["strict"] is True
    assert body["messages"][1] == {"role": "user", "content": "text"}


@pytest.mark.parametrize("content", ["{not json", json.dumps({"invoice_number": "INV-1"})])
def test_openai_invalid_output_is_retryable(content: str) -> None:
    assert llm_error(openai_client(lambda _: openai_response(content))).retryable


def test_openai_refusal_is_not_retryable() -> None:
    assert not llm_error(openai_client(lambda _: openai_response(None, "no"))).retryable


@pytest.mark.parametrize(
    ("status_code", "retryable"), [(400, False), (401, False), (429, True), (503, True)]
)
def test_openai_http_errors(status_code: int, retryable: bool) -> None:
    client = openai_client(lambda _: httpx.Response(status_code, text="error"))
    assert llm_error(client).retryable is retryable


def test_openai_timeout_is_retryable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    assert llm_error(openai_client(handler)).retryable


def anthropic_client(handler: Callable[[httpx2.Request], httpx2.Response]) -> AnthropicClient:
    sdk = anthropic.Anthropic(
        api_key="key",
        max_retries=0,
        http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler)),
    )
    return AnthropicClient(sdk, "test-model")


def anthropic_message(
    content: list[dict[str, Any]], stop_reason: str = "end_turn", **extra: Any
) -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "test-model",
            "content": content,
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": 200, "output_tokens": 40},
            **extra,
        },
    )


def test_anthropic_parses_structured_output() -> None:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return anthropic_message([{"type": "text", "text": INVOICE_JSON}])

    result = anthropic_client(handler).extract_invoice("text")

    assert result.invoice == INVOICE
    assert (result.input_tokens, result.output_tokens) == (200, 40)
    body = json.loads(requests[0].content)
    assert "key" in requests[0].headers["authorization"]
    assert "server-side-fallback-2026-07-01" in requests[0].headers["anthropic-beta"]
    assert body["model"] == "test-model"
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert body["fallbacks"] == "default"
    assert "tool_choice" not in body
    assert body["messages"] == [{"role": "user", "content": "text"}]


def test_anthropic_refusal_is_not_retryable() -> None:
    response = anthropic_message(
        [], "refusal", stop_details={"type": "refusal", "category": "cyber", "explanation": None}
    )
    error = llm_error(anthropic_client(lambda _: response))
    assert not error.retryable
    assert "cyber" in str(error)


def test_anthropic_max_tokens_is_not_retryable() -> None:
    response = anthropic_message([{"type": "text", "text": "{"}], "max_tokens")
    assert not llm_error(anthropic_client(lambda _: response)).retryable


@pytest.mark.parametrize("text", ["not json", json.dumps({"invoice_number": "INV-1"})])
def test_anthropic_invalid_output_is_retryable(text: str) -> None:
    response = anthropic_message([{"type": "text", "text": text}])
    assert llm_error(anthropic_client(lambda _: response)).retryable


@pytest.mark.parametrize(
    ("status_code", "retryable"), [(400, False), (401, False), (429, True), (529, True)]
)
def test_anthropic_http_errors(status_code: int, retryable: bool) -> None:
    def handler(_: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(
            status_code, json={"type": "error", "error": {"type": "error", "message": "boom"}}
        )

    assert llm_error(anthropic_client(handler)).retryable is retryable


def test_anthropic_connection_error_is_retryable() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("down", request=request)

    assert llm_error(anthropic_client(handler)).retryable


def test_get_llm_client_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "openai_api_key", "")
    with pytest.raises(LLMConfigError):
        get_llm_client()


def test_get_llm_client_unknown_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_provider", "other")
    with pytest.raises(LLMConfigError):
        get_llm_client()


def test_get_llm_client_builds_anthropic_client(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_provider", "anthropic")
    monkeypatch.setattr(settings, "anthropic_api_key", "key")
    monkeypatch.setattr(settings, "llm_model", "test-model")

    client = get_llm_client()

    assert isinstance(client, AnthropicClient)
    assert client.model == "test-model"
    assert client.client.max_retries == 0
    client.close()


def test_schema_mismatch_keeps_token_usage() -> None:
    content = json.dumps({"invoice_number": "INV-1"})
    error = llm_error(openai_client(lambda _: openai_response(content)))
    assert (error.input_tokens, error.output_tokens) == (120, 30)
