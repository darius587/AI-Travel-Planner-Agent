import logging
import math
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import TypeVar

from execution_logger import trace_event

T = TypeVar("T")
MAX_RETRY_WAIT = 5.0
_deadline: ContextVar[float | None] = ContextVar("request_deadline", default=None)
_http_diagnostics_private: ContextVar[bool] = ContextVar("http_diagnostics_private", default=False)


def _allow_http_diagnostic(_record: logging.LogRecord) -> bool:
    return not _http_diagnostics_private.get()


# Filters on parent loggers do not apply to records emitted by their children.
# Register the emitters used by the pinned synchronous HTTP transports and SDK.
for _logger_name in ("httpx", "httpx2", "openai", "openai._base_client", "openai._response", "openai._legacy_response"):
    logging.getLogger(_logger_name).addFilter(_allow_http_diagnostic)
for _package in ("httpcore", "httpcore2"):
    for _module in ("connection", "http11", "http2", "proxy", "socks"):
        logging.getLogger(f"{_package}.{_module}").addFilter(_allow_http_diagnostic)


@contextmanager
def private_http_diagnostics() -> Iterator[None]:
    """Suppress raw SDK and wire diagnostics in the current request context."""
    token = _http_diagnostics_private.set(True)
    try:
        yield
    finally:
        _http_diagnostics_private.reset(token)


class ExecutionDeadline(Exception):
    """The current request has exhausted its time budget."""


class ResponseBoundsError(Exception):
    """A response cannot be read within the supported body limits."""


def check_response_headers(headers, max_bytes: int) -> None:
    remaining_time()
    if headers.get("Content-Encoding", "identity").strip().lower() != "identity":
        raise ResponseBoundsError("Unsupported response encoding.")
    content_length = headers.get("Content-Length", "")
    if content_length.isdecimal() and (
        len(content_length) > 10 or int(content_length) > max_bytes
    ):
        raise ResponseBoundsError("Response is too large.")


def bounded_chunks(chunks: Iterator[bytes], max_bytes: int) -> Iterator[bytes]:
    size = 0
    for chunk in chunks:
        remaining_time()
        size += len(chunk)
        if size > max_bytes:
            raise ResponseBoundsError("Response is too large.")
        yield chunk
    remaining_time()


def cap_http_timeout(request) -> None:
    """Check the deadline just before dispatch and cap each HTTP timeout phase."""
    remaining = remaining_time()
    timeouts = request.extensions.get("timeout", {})
    for phase, seconds in timeouts.items():
        timeouts[phase] = remaining if seconds is None else min(seconds, remaining)


@contextmanager
def execution_deadline(seconds: float) -> Iterator[None]:
    """Share one deadline across preprocessing, the agent loop, and provider calls."""
    if _deadline.get() is not None:
        yield
        return

    token = _deadline.set(time.monotonic() + seconds)
    try:
        yield
    finally:
        _deadline.reset(token)


def remaining_time() -> float:
    deadline = _deadline.get()
    if deadline is None:
        return math.inf
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise ExecutionDeadline
    return remaining


def retryable_status(status: int) -> bool:
    return status in (408, 429) or 500 <= status <= 599


def _retry_after(error: Exception) -> float:
    response = getattr(error, "response", None)
    header = response.headers.get("Retry-After") if response is not None else None
    if not header:
        return 0.0
    try:
        delay = float(header)
    except ValueError:
        try:
            retry_at = parsedate_to_datetime(header)
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=timezone.utc)
            delay = (retry_at - datetime.now(timezone.utc)).total_seconds()
        except (ValueError, OverflowError, TypeError):
            return 0.0
    return max(delay, 0.0) if math.isfinite(delay) else 0.0


def retry_request(
    send: Callable[[float], T],
    *,
    timeout: float,
    max_retries: int,
    retryable: Callable[[Exception], bool],
    component: str,
) -> T:
    """Apply a per-attempt timeout and a bounded retry policy to a transport call."""
    for attempt in range(max_retries + 1):
        attempt_timeout = min(timeout, remaining_time())
        try:
            result = send(attempt_timeout)
        except Exception as error:
            fields = {"component": component, "attempt": attempt + 1, "error_type": type(error).__name__}
            response = getattr(error, "response", None)
            if response is not None:
                fields["http_status"] = response.status_code
            fields["retryable"] = retryable(error)
            try:
                remaining = remaining_time()
            except ExecutionDeadline:
                trace_event("recovery_exhausted", outcome="interrupted", **fields)
                raise
            if not fields["retryable"]:
                trace_event("recovery_exhausted", outcome="failed", **fields)
                raise
            if attempt == max_retries:
                trace_event("recovery_exhausted", outcome="error", **fields)
                raise
            delay = max(0.25 * 2**attempt, _retry_after(error))
            if delay > MAX_RETRY_WAIT:
                trace_event("recovery_exhausted", outcome="skipped", **fields)
                raise
            if delay >= remaining:
                trace_event("recovery_exhausted", outcome="interrupted", **fields)
                raise ExecutionDeadline from None
            trace_event("retry_scheduled", wait_ms=round(delay * 1000), **fields)
            time.sleep(delay)
        else:
            remaining_time()
            if attempt:
                trace_event("recovery_succeeded", component=component, attempts=attempt + 1)
            return result

    raise AssertionError("Retry loop ended without an outcome.")
