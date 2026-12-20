from pydantic import ValidationError

from execution_logger import trace_event
from llm_json import Complete, ask_structured
from models import PartialRequest, TravelRequest, travel_today


def _prompt() -> str:
    return (
        "Extract travel request fields from the user's text. "
        "Reply with a single JSON object, no markdown:\n"
        '{"destination": string|null, "days": integer|null, '
        '"start_date": "YYYY-MM-DD"|null, "end_date": "YYYY-MM-DD"|null, '
        '"budget": number|null, "currency": string, "interests": [string]}\n'
        "Preserve any explicitly stated duration and both dates. "
        "Use USD if no currency was specified and an empty list if there are no interests. "
        "Use null for other missing fields. Never guess. "
        f"Today is {travel_today().isoformat()}."
    )


def parse_travel_request(complete: Complete, text: str) -> PartialRequest:
    trace_event("request_parsing", outcome="started")
    messages = [
        {"role": "system", "content": _prompt()},
        {"role": "user", "content": text},
    ]
    partial = ask_structured(complete, messages, PartialRequest)
    trace_event(
        "request_parsing", outcome="success", has_destination=bool(partial.destination),
        has_budget=partial.budget is not None, has_dates=partial.start_date is not None or partial.end_date is not None,
    )
    return partial


def check_request(partial: PartialRequest) -> tuple[TravelRequest | None, str | None]:
    """Возвращает (запрос, None) или (None, уточняющий вопрос)."""
    missing = []
    if not partial.destination:
        missing.append("destination")
    if partial.days is None:
        missing.append("trip length (days or dates)")
    if partial.budget is None:
        missing.append("budget")
    if missing:
        trace_event("input_validation", phase="request", outcome="missing", missing_count=len(missing))
        return None, "I need a bit more information: " + ", ".join(missing) + "."

    try:
        request = TravelRequest(
            destination=partial.destination,
            days=partial.days,
            budget=partial.budget,
            currency=partial.currency,
            start_date=partial.start_date,
            end_date=partial.end_date,
            interests=partial.interests,
        )
    except ValidationError as error:
        if any(item["type"] == "past_trip_date" for item in error.errors(include_input=False)):
            trace_event("input_validation", phase="request", outcome="rejected", error_type="past_trip_date")
            return None, "The trip start date is in the past. Please give a start date of today or later."
        trace_event("input_validation", phase="request", outcome="rejected", error_type="invalid_trip_request")
        return None, (
            "Please check the destination, interests, dates, and budget. "
            "The trip must be 1-14 days, any dates must match that duration, "
            "and the budget must be a supported amount and currency."
        )
    trace_event("input_validation", phase="request", outcome="accepted", days=request.days)
    return request, None
