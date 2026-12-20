import json
from typing import Callable, TypeVar

from pydantic import BaseModel

from execution_logger import trace_event
from llm_client import InvalidCompletion
from reliability import remaining_time

Complete = Callable[[list[dict]], str]
T = TypeVar("T", bound=BaseModel)


class StructuredOutputError(Exception):
    pass


def extract_json(raw: str) -> str:
    """Достаёт JSON, даже если модель обернула его в ```json ... ```."""
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object found in the answer")
    return raw[start : end + 1]


def ask_structured(
    complete: Complete,
    messages: list[dict],
    model_cls: type[T],
    retries: int = 2,
    check: Callable[[T], None] | None = None,
) -> T:
    messages = list(messages)
    last_error = "unknown"
    for attempt in range(retries + 1):
        raw = None
        try:
            raw = complete(messages)
        except InvalidCompletion as error:
            if error.stop_reason == "llm_response_limit":
                raise
            last_error = str(error)
        else:
            try:
                if not isinstance(raw, str):
                    raise ValueError("The model answer was not text.")
                obj = model_cls.model_validate(json.loads(extract_json(raw)))
                if check:
                    check(obj)
                remaining_time()
                if attempt:
                    trace_event("recovery_succeeded", component="structured_output", attempts=attempt + 1)
                return obj
            except (ValueError, RecursionError) as error:
                last_error = str(error)[:500]

        if attempt < retries:
            trace_event(
                "retry_scheduled", component="structured_output", attempt=attempt + 1,
                error_type="invalid_structured_response", wait_ms=0,
            )
            if isinstance(raw, str) and raw:
                messages.append({"role": "assistant", "content": raw})
            messages.append({
                "role": "user",
                "content": f"Your answer was invalid: {last_error}\nReturn corrected JSON only.",
            })
    trace_event(
        "recovery_exhausted", component="structured_output", attempts=retries + 1,
        error_type="invalid_structured_response", outcome="error",
    )
    raise StructuredOutputError(f"Model failed to produce valid output: {last_error}")
