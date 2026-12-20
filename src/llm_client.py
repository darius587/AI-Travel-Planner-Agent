from json import JSONDecodeError

import httpx2
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    OpenAI,
    OpenAIError,
    RateLimitError,
)

from config import Settings
from execution_logger import trace_event
from reliability import (
    ResponseBoundsError, bounded_chunks, cap_http_timeout, check_response_headers, private_http_diagnostics,
    retry_request, retryable_status,
)
from tools.registry import MAX_ARGUMENT_LENGTH


MAX_MODEL_RESPONSE_BYTES = 524_288
MAX_MODEL_OUTPUT_TOKENS = 2_048
MAX_MODEL_TEXT_LENGTH = 32_000
MAX_MODEL_TOOL_CALLS = 32


class InvalidCompletion(Exception):
    def __init__(self, stop_reason: str, message: str):
        super().__init__(message)
        self.stop_reason = stop_reason
        trace_event("llm_response", outcome="rejected", error_type=stop_reason)


class ModelServiceError(Exception):
    def __init__(self, error: OpenAIError):
        super().__init__(explain_error(error))
        self.error_type = type(error).__name__


class _BoundedModelStream(httpx2.SyncByteStream):
    def __init__(self, stream: httpx2.SyncByteStream):
        self.stream = stream

    def __iter__(self):
        yield from bounded_chunks(iter(self.stream), MAX_MODEL_RESPONSE_BYTES)

    def close(self) -> None:
        self.stream.close()


def _limit_model_response(response: httpx2.Response) -> None:
    try:
        check_response_headers(response.headers, MAX_MODEL_RESPONSE_BYTES)
        if response.is_stream_consumed:
            for _ in bounded_chunks(iter((response.content,)), MAX_MODEL_RESPONSE_BYTES):
                pass
        else:
            response.stream = _BoundedModelStream(response.stream)
            response.read()
    except ResponseBoundsError:
        raise InvalidCompletion("llm_response_limit", "The model returned an unsupported or oversized response.") from None
    finally:
        response.close()


def bounded_model_http_client() -> httpx2.Client:
    return httpx2.Client(
        headers={"Accept-Encoding": "identity"},
        event_hooks={"request": [cap_http_timeout], "response": [_limit_model_response]},
        follow_redirects=False,
    )


def _retryable_llm_error(error: Exception) -> bool:
    return isinstance(error, APIConnectionError) or (
        isinstance(error, APIStatusError) and retryable_status(error.status_code)
    )


@private_http_diagnostics()
def request_completion(client: OpenAI, settings: Settings, **options):
    if isinstance(client, OpenAI) and client.max_retries:
        client = client.with_options(max_retries=0)
    try:
        return retry_request(
            lambda timeout: client.chat.completions.create(
                model=settings.model, timeout=timeout, max_tokens=MAX_MODEL_OUTPUT_TOKENS, **options,
            ),
            timeout=settings.timeout,
            max_retries=settings.max_retries,
            retryable=_retryable_llm_error,
            component="llm",
        )
    except OpenAIError as error:
        trace_event("llm_response", outcome="error", error_type=type(error).__name__)
        raise ModelServiceError(error) from None
    except (JSONDecodeError, RecursionError):
        raise InvalidCompletion("invalid_llm_response", "The model returned a malformed response.") from None


def read_completion(response) -> tuple[str | None, list]:
    choices = getattr(response, "choices", None)
    if not isinstance(choices, list):
        raise InvalidCompletion("invalid_llm_response", "The model returned an invalid response.")
    if not choices:
        raise InvalidCompletion("empty_llm_response", "The model returned no response.")

    choice = choices[0]
    message = getattr(choice, "message", None)
    content = getattr(message, "content", None)
    tool_calls = getattr(message, "tool_calls", None)
    if (
        message is None
        or (content is not None and not isinstance(content, str))
        or (tool_calls is not None and not isinstance(tool_calls, list))
    ):
        raise InvalidCompletion("invalid_llm_response", "The model returned an invalid response.")

    if (
        len(content or "") > MAX_MODEL_TEXT_LENGTH
        or len(tool_calls or []) > MAX_MODEL_TOOL_CALLS
        or sum(
            len(arguments)
            for call in (tool_calls or [])
            if isinstance(arguments := getattr(getattr(call, "function", None), "arguments", None), str)
        ) > 4 * MAX_ARGUMENT_LENGTH
    ):
        raise InvalidCompletion("llm_response_limit", "The model response exceeded the allowed size.")

    finish_reason = getattr(choice, "finish_reason", None)
    if finish_reason in ("length", "content_filter", "function_call") or (
        finish_reason == "tool_calls" and not tool_calls
    ):
        raise InvalidCompletion("incomplete_llm_response", "The model stopped before producing a usable response.")
    if finish_reason not in (None, "stop", "tool_calls"):
        raise InvalidCompletion("invalid_llm_response", "The model returned an invalid stopping reason.")
    outcome = "tool_calls" if tool_calls else "text" if content and content.strip() else "empty"
    trace_event("llm_response", outcome=outcome)
    return content, tool_calls or []


def explain_error(error: Exception) -> str:
    if isinstance(error, AuthenticationError):
        return "Authentication failed. Check your API key."
    if isinstance(error, RateLimitError):
        return "API rate limit reached. Try again later."
    if isinstance(error, APITimeoutError):
        return "The LLM request timed out."
    if isinstance(error, APIConnectionError):
        return "Unable to connect to the LLM provider."
    if isinstance(error, APIStatusError):
        return f"API error: HTTP {error.status_code}"
    if isinstance(error, OpenAIError):
        return "The AI service is temporarily unavailable. Please try again later."
    return f"Unexpected error: {type(error).__name__}"
