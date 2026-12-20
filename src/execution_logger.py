from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic
from typing import TYPE_CHECKING
from uuid import uuid4

from tools.cost import SUPPORTED_CURRENCIES

if TYPE_CHECKING:
    from agent import AgentState


PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOG_DIRECTORY = PROJECT_ROOT / "logs"
LOG_FILE = LOG_DIRECTORY / "executions.jsonl"
MAX_TRACE_EVENTS = 160

_TOOLS = frozenset({"search_places", "get_weather", "estimate_cost", "optimize_itinerary", "llm"})
_STATUSES = frozenset({"completed", "partial", "failed", "unverified", "clarification"})
_OUTCOMES = frozenset({
    "started", "accepted", "rejected", "missing", "skipped", "blocked", "success", "error",
    "partial", "unavailable", "text", "empty", "tool_calls", "passed", "failed", "interrupted",
})
_STOP_REASONS = frozenset({
    "final_answer", "clarification_required", "input_too_long", "invalid_trip_context", "invalid_trip_request",
    "invalid_structured_response", "empty_llm_response", "invalid_llm_response", "incomplete_llm_response",
    "empty_final_answer", "llm_error", "llm_response_limit", "tool_call_limit", "iteration_limit", "tool_failure_limit",
    "request_deadline", "cancelled", "unexpected_error",
})
_ERRORS = _STOP_REASONS | {
    "unauthorized_tool", "invalid_arguments", "invalid_json", "validation_error", "invalid_input",
    "execution_error", "revision_limit", "missing_trip_context", "missing_dependencies", "invalid_places",
    "unverified_place", "destination_mismatch", "duration_mismatch", "missing_dates", "date_mismatch",
    "currency_mismatch", "invalid_budget", "budget_exceeded", "budget_violation", "interests_mismatch",
    "invalid_tool_result", "invalid_cost", "invalid_forecast", "invalid_itinerary", "other_error",
    "provider_timeout", "provider_authentication", "provider_rate_limit", "provider_http_error",
    "provider_connection", "invalid_provider_response", "provider_response_limit", "city_not_found",
    "provider_configuration", "past_trip_date",
    "OpenAIError", "APIError", "APIConnectionError", "APIStatusError", "APITimeoutError",
    "AuthenticationError", "PermissionDeniedError", "BadRequestError", "RateLimitError",
    "InternalServerError", "APIResponseValidationError", "NotFoundError", "UnprocessableEntityError",
    "ConflictError", "ReadTimeout", "ConnectTimeout", "ConnectError", "ReadError", "WriteError",
    "PoolTimeout", "RemoteProtocolError", "HTTPStatusError",
}
_EVENTS = frozenset({
    "execution_started", "intent_classification", "request_parsing", "input_validation",
    "clarification_required", "agent_iteration", "llm_response", "tool_requested", "argument_validation",
    "guardrail_decision", "unauthorized_action_blocked", "tool_execution_started",
    "tool_execution_succeeded", "tool_execution_failed", "retry_scheduled", "recovery_succeeded",
    "recovery_exhausted", "state_updated", "state_preserved", "execution_limit_reached",
    "deadline_exceeded", "user_cancelled", "final_itinerary_verification", "execution_finished",
})
_ENUM_FIELDS = {
    "outcome": _OUTCOMES,
    "status": _STATUSES,
    "stop_reason": _STOP_REASONS,
    "error_type": _ERRORS,
    "intent": {"travel_plan", "general"},
    "currency": SUPPORTED_CURRENCIES,
    "phase": {"input", "request", "classification", "parsing", "agent"},
    "component": {"llm", "geocoding", "places", "forecast", "structured_output"},
    "limit": {"iterations", "tool_calls", "itinerary_revisions", "consecutive_tool_failures"},
}
_NUMBER_FIELDS = frozenset({
    "iteration", "iterations", "call", "tool_calls", "itinerary_revisions", "attempt", "attempts",
    "wait_ms", "duration_ms", "places_found", "days", "place_count", "interest_count", "limit_value",
    "issue_count", "missing_count", "http_status", "result_limit",
})
_BOOL_FIELDS = frozenset({
    "has_dates", "has_destination", "has_budget", "cost_calculated", "itinerary_generated", "within_budget",
    "retryable", "has_transport",
})


def safe_tool_name(value: object) -> str:
    return value if type(value) is str and value in _TOOLS else "unknown_tool"


def safe_error_type(value: object) -> str:
    return value if type(value) is str and value in _ERRORS else "other_error"


def _safe_fields(fields: dict) -> dict:
    safe = {}
    for key, value in fields.items():
        if key == "tool":
            safe[key] = safe_tool_name(value)
        elif key == "error_type" and value is not None:
            safe[key] = safe_error_type(value)
        elif key in _ENUM_FIELDS and type(value) is str and value in _ENUM_FIELDS[key]:
            safe[key] = value
        elif key in _NUMBER_FIELDS and type(value) is int and 0 <= value <= 86_400_000:
            safe[key] = value
        elif key in _BOOL_FIELDS and type(value) is bool:
            safe[key] = value
    return safe


class ExecutionTrace:
    def __init__(self):
        self.execution_id = str(uuid4())
        self.started = monotonic()
        self.events: list[dict] = []
        self.dropped_events = 0
        self.goal = "unknown"
        self.verification = "not_run"
        self.record("execution_started")

    def record(self, event: str, **fields) -> None:
        if event not in _EVENTS:
            return
        if self.events and self.events[-1]["event"] == "execution_finished":
            return
        safe = _safe_fields(fields)
        if event == "intent_classification" and "intent" in safe:
            self.goal = safe["intent"]
        if event == "final_itinerary_verification" and "outcome" in safe:
            self.verification = safe["outcome"]
        if event != "execution_finished" and len(self.events) >= MAX_TRACE_EVENTS - 1:
            self.dropped_events = min(self.dropped_events + 1, 86_400_000)
            return
        self.events.append({
            "execution_id": self.execution_id,
            "sequence": len(self.events) + 1,
            "event": event,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "elapsed_ms": min(max(round((monotonic() - self.started) * 1000), 0), 86_400_000),
            **safe,
        })


_active_trace: ContextVar[ExecutionTrace | None] = ContextVar("active_execution_trace", default=None)


@contextmanager
def execution_trace() -> Iterator[ExecutionTrace]:
    """Start one correlated trace before processing a CLI turn."""
    trace = ExecutionTrace()
    token = _active_trace.set(trace)
    try:
        yield trace
    finally:
        _active_trace.reset(token)


def trace_event(event: str, **fields) -> None:
    trace = _active_trace.get()
    if trace is not None:
        try:
            trace.record(event, **fields)
        except Exception:
            # Events are observational and must never interrupt request processing.
            pass


def _state_summary(state: AgentState) -> dict:
    summary = _safe_fields({
        "places_found": len(state.places),
        "cost_calculated": state.cost is not None,
        "itinerary_generated": state.itinerary is not None,
        "within_budget": state.itinerary.get("within_budget") if state.itinerary else None,
    })
    weather_status = state.weather.get("status") if state.weather else None
    summary["weather_status"] = weather_status if weather_status in ("success", "unavailable") else None
    return summary


def save_execution(state: AgentState, model: str) -> str:
    """Append one bounded JSONL record. The caller handles storage failures."""
    trace = _active_trace.get() or ExecutionTrace()
    counters = _safe_fields({
        "iterations": state.iterations,
        "tool_calls": state.tool_calls,
        "itinerary_revisions": state.itinerary_revisions,
    })
    status = state.status if state.status in _STATUSES else "failed"
    stop_reason = state.stop_reason if state.stop_reason in _STOP_REASONS else "unexpected_error"
    trace.record("execution_finished", status=status, stop_reason=stop_reason, **counters)

    record = {
        "schema_version": 2,
        "execution_id": trace.execution_id,
        "timestamp": trace.events[0]["timestamp"],
        "model": "configured_llm",
        "goal": trace.goal,
        "verification": trace.verification,
        "duration_ms": trace.events[-1]["elapsed_ms"],
        "request": _safe_fields({
            "days": state.request.days,
            "has_dates": state.request.start_date is not None,
            "interest_count": len(state.request.interests),
        }) if state.request is not None else None,
        "status": status,
        "stop_reason": stop_reason,
        **counters,
        "actions": [_safe_fields(action) for action in state.actions[:10]],
        "errors": [_safe_fields(error) for error in state.errors[:32]],
        "state_summary": _state_summary(state),
        "dropped_events": trace.dropped_events,
        "events": trace.events,
    }
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, allow_nan=False, separators=(",", ":")) + "\n")
    return trace.execution_id
