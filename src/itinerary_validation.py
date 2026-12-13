from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from itertools import pairwise
from unicodedata import category

from pydantic import ValidationError

from models import TravelRequest
from tools.cost import currency_precision
from tools.itinerary import TIME_SLOTS, distance_between
from tools.registry import PlaceArgs
from tools.results import CostResult, ForecastResult, ItineraryResult


class ItineraryVerificationError(ValueError):
    def __init__(self, error_type: str, message: str):
        super().__init__(message)
        self.error_type = error_type


def trip_dates(request: TravelRequest) -> list[date | None]:
    if request.start_date is None:
        return [None] * request.days
    return [request.start_date + timedelta(days=offset) for offset in range(request.days)]


def validate_cost(request: TravelRequest, data: dict) -> CostResult:
    try:
        cost = CostResult.model_validate(data)
    except ValidationError:
        raise ItineraryVerificationError("invalid_cost", "The budget allocation is missing or malformed.") from None
    if cost.days != request.days or cost.currency != request.currency:
        raise ItineraryVerificationError("invalid_cost", "The budget duration or currency does not match the trip.")

    daily = Decimal(str(cost.daily_budget))
    total = Decimal(str(cost.total_cost))
    breakdown = {name: Decimal(str(value)) for name, value in cost.breakdown.model_dump().items()}
    budget = Decimal(str(request.budget))
    amounts = [daily, total, *breakdown.values()]
    if any(amount > budget for amount in amounts):
        raise ItineraryVerificationError("budget_exceeded", "The budget allocation exceeds the requested budget.")

    precision = currency_precision(request.currency)
    if (
        any(amount % precision for amount in amounts)
        or sum(breakdown.values()) != total
        or daily * request.days + breakdown["transport"] != total
    ):
        raise ItineraryVerificationError("invalid_cost", "The daily and total budget allocations do not balance.")
    return cost


def _match_trip_metadata(request: TravelRequest, data: ItineraryResult | ForecastResult) -> None:
    destination = data.destination if isinstance(data, ItineraryResult) else (data.requested_city or data.city)
    if destination is not None and destination.strip().casefold() != request.destination.casefold():
        raise ItineraryVerificationError("destination_mismatch", "The result is for a different destination.")
    for name in ("start_date", "end_date"):
        if name in data.model_fields_set and getattr(data, name) != getattr(request, name):
            raise ItineraryVerificationError("date_mismatch", "The result dates do not match the requested trip.")


def validate_forecast(request: TravelRequest, data: dict) -> ForecastResult:
    try:
        forecast = ForecastResult.model_validate(data)
    except ValidationError:
        raise ItineraryVerificationError("invalid_forecast", "The weather forecast is missing or malformed.") from None
    _match_trip_metadata(request, forecast)
    if request.start_date is None or [day.date for day in forecast.daily] != trip_dates(request):
        raise ItineraryVerificationError("date_mismatch", "The weather forecast does not cover the requested dates.")
    if any(day.temperature_min > day.temperature_max for day in forecast.daily):
        raise ItineraryVerificationError("invalid_forecast", "The forecast contains inconsistent temperatures.")
    return forecast


def validate_itinerary(
    request: TravelRequest, data: dict, cost: CostResult, places: list[dict],
) -> ItineraryResult:
    try:
        itinerary = ItineraryResult.model_validate(data)
    except ValidationError:
        raise ItineraryVerificationError("invalid_itinerary", "The itinerary contains missing or malformed details.") from None

    _match_trip_metadata(request, itinerary)
    if itinerary.currency != request.currency:
        raise ItineraryVerificationError("currency_mismatch", "The itinerary currency does not match the trip.")
    if [day.day for day in itinerary.days] != list(range(1, request.days + 1)):
        raise ItineraryVerificationError("duration_mismatch", "The itinerary must contain every trip day in order.")

    approved = {place["place_id"]: place for place in places if place.get("place_id")}
    seen_ids = set()
    place_fields = set(PlaceArgs.model_fields)
    precision = currency_precision(request.currency)
    allowed = Decimal(str(cost.breakdown.activities))
    activity_budget = Decimal(str(itinerary.activity_budget))
    allocated = Decimal(str(itinerary.total_allocated_budget))
    remaining = Decimal(str(itinerary.remaining_budget))
    if activity_budget > allowed or allocated > activity_budget:
        raise ItineraryVerificationError("budget_exceeded", "The itinerary exceeds the verified activity budget.")
    if (
        any(amount % precision for amount in (activity_budget, allocated))
        or remaining != activity_budget - allocated
        or not itinerary.within_budget
    ):
        raise ItineraryVerificationError("invalid_itinerary", "The itinerary activity budget does not balance.")

    dates = trip_dates(request)
    day_total = Decimal("0")
    distance_total = 0.0
    for day, expected_date in zip(itinerary.days, dates, strict=True):
        if "date" in day.model_fields_set and day.date != expected_date:
            raise ItineraryVerificationError("date_mismatch", "An itinerary day falls outside the requested schedule.")

        source_records = []
        activity_total = Decimal("0")
        for index, activity in enumerate(day.activities):
            original = approved.get(activity.place_id)
            if original is None or activity.place_id in seen_ids:
                raise ItineraryVerificationError("unverified_place", "The itinerary lists an unknown or repeated place.")
            try:
                source = PlaceArgs.model_validate(original).model_dump()
            except ValidationError:
                raise ItineraryVerificationError("unverified_place", "The source place record is malformed.") from None
            if not display_name(activity.name) or activity.model_dump(include=place_fields) != source:
                raise ItineraryVerificationError("unverified_place", "An activity's details differ from the search result.")
            seen_ids.add(activity.place_id)
            source_records.append(source)

            amount = Decimal(str(activity.allocated_budget))
            if amount > activity_budget or amount % precision or activity.time_of_day != TIME_SLOTS[index]:
                raise ItineraryVerificationError("invalid_itinerary", "An activity has an invalid allocation or time slot.")
            activity_total += amount

        if Decimal(str(day.allocated_budget)) != activity_total:
            raise ItineraryVerificationError("invalid_itinerary", "A day's allocations do not sum to its total.")
        day_total += activity_total
        distance = sum(distance_between(first, second) for first, second in pairwise(source_records))
        if day.distance_km != round(distance, 2):
            raise ItineraryVerificationError("invalid_itinerary", "A day's distance does not match its scheduled places.")
        distance_total += distance

    if day_total != allocated or itinerary.total_distance_km != round(distance_total, 2):
        raise ItineraryVerificationError("invalid_itinerary", "The itinerary totals do not match its day plans.")
    all_days_filled = all(day.activities for day in itinerary.days)
    if (
        not seen_ids or len(seen_ids) != itinerary.places_used
        or (itinerary.status == "success") != all_days_filled
    ):
        raise ItineraryVerificationError("invalid_itinerary", "The optimizer status does not match the activity coverage.")
    return itinerary.model_copy(update={
        "destination": request.destination,
        "start_date": request.start_date,
        "end_date": request.end_date,
        "days": [
            day.model_copy(update={"date": scheduled_date})
            for day, scheduled_date in zip(itinerary.days, dates, strict=True)
        ],
    })


@dataclass
class TripReview:
    cost: CostResult | None = None
    itinerary: ItineraryResult | None = None
    forecast: ForecastResult | None = None
    issues: list[str] = field(default_factory=list)


def review_trip(
    request: TravelRequest, places: list[dict], cost: dict | None,
    itinerary: dict | None, weather: dict | None,
) -> TripReview:
    review = TripReview()
    if cost is None:
        review.issues.append("A budget allocation has not been verified.")
    else:
        try:
            review.cost = validate_cost(request, cost)
        except ItineraryVerificationError as error:
            review.issues.append(str(error))

    if not itinerary or itinerary.get("status") == "unavailable":
        review.issues.append("No verified day-by-day itinerary is available.")
    elif review.cost is None:
        review.issues.append("The itinerary needs a verified activity budget.")
    else:
        try:
            review.itinerary = validate_itinerary(request, itinerary, review.cost, places)
            if review.itinerary.status == "partial":
                review.issues.append("Some trip days have no verified activities.")
        except ItineraryVerificationError as error:
            review.issues.append(str(error))

    if request.start_date is not None:
        if not weather or weather.get("status") == "unavailable":
            review.issues.append("Weather is unavailable for the requested dates.")
        else:
            try:
                review.forecast = validate_forecast(request, weather)
            except ItineraryVerificationError as error:
                review.issues.append(str(error))
    return review


def display_name(value: str) -> str:
    # Render provider text on a single line without terminal or bidi controls.
    printable = "".join(
        " " if char.isspace() else char
        for char in value
        if char.isspace() or category(char) not in ("Cc", "Cf")
    )
    return " ".join(printable.split())


def render_trip_details(request: TravelRequest, review: TripReview, *, complete: bool) -> list[str]:
    duration = f"{request.days} day" if request.days == 1 else f"{request.days} days"
    lines = [f"{display_name(request.destination)} · {duration}"]
    if request.start_date is not None:
        lines.append(f"{request.start_date.isoformat()} to {request.end_date.isoformat()} (inclusive)")

    if review.itinerary is not None:
        lines.append("")
        if not complete:
            lines.append("Available itinerary details")
        for day in review.itinerary.days:
            date_label = f" ({day.date.isoformat()})" if day.date is not None else ""
            lines.append(f"Day {day.day}{date_label}")
            if not day.activities:
                lines.append("  No verified activities for this day.")
            for activity in day.activities:
                address = display_name(activity.address)
                address_label = f" — {address}" if address else ""
                lines.append(f"  {activity.time_of_day.title()} — {display_name(activity.name)}{address_label}")
            if day.activities:
                lines.append(f"  Daily activity allocation: {day.allocated_budget} {request.currency}")
            if len(day.activities) > 1:
                lines.append(f"  Straight-line distance between activities: {day.distance_km:.2f} km")

    if review.cost is not None:
        cost = review.cost
        lines.extend([
            "",
            f"Estimated budget allocation: {cost.total_cost} {cost.currency} of {request.budget} {request.currency}",
            "Allocations are planning estimates. Actual prices and fees may vary.",
        ])
        for name, amount in cost.breakdown.model_dump().items():
            lines.append(f"  {name.title()}: {amount} {cost.currency}")
        if review.itinerary is not None:
            lines.append(
                f"  Scheduled activities use {review.itinerary.total_allocated_budget} "
                f"{cost.currency} of the activity allocation."
            )

    if review.forecast is not None:
        lines.extend(["", "Weather forecast"])
        for day in review.forecast.daily:
            lines.append(
                f"  {day.date.isoformat()} — {day.temperature_min:g} to {day.temperature_max:g} °C, "
                f"{day.rain_probability:g}% chance of precipitation"
            )

    if review.issues:
        lines.extend(["", "Still needed or unverified"])
        lines.extend(f"  - {issue}" for issue in review.issues)
    return lines
