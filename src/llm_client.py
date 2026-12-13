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
from reliability import retry_request, retryable_status


class InvalidCompletion(Exception):
    def __init__(self, stop_reason: str, message: str):
        super().__init__(message)
        self.stop_reason = stop_reason
        trace_event("llm_response", outcome="rejected", error_type=stop_reason)


def _retryable_llm_error(error: Exception) -> bool:
    return isinstance(error, APIConnectionError) or (
        isinstance(error, APIStatusError) and retryable_status(error.status_code)
    )


def request_completion(client: OpenAI, settings: Settings, **options):
    if isinstance(client, OpenAI) and client.max_retries:
        client = client.with_options(max_retries=0)
    try:
        return retry_request(
            lambda timeout: client.chat.completions.create(model=settings.model, timeout=timeout, **options),
            timeout=settings.timeout,
            max_retries=settings.max_retries,
            retryable=_retryable_llm_error,
            component="llm",
        )
    except OpenAIError as error:
        trace_event("llm_response", outcome="error", error_type=type(error).__name__)
        raise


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
