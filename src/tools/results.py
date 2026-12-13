import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from models import CurrencyCode, Destination, TripDate, TripDays
from tools.registry import PlaceArgs, PlaceId


Nonnegative = Annotated[float, Field(ge=0)]


class ToolResult(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)


class CostBreakdown(ToolResult):
    accommodation: Nonnegative
    food: Nonnegative
    activities: Nonnegative
    transport: Nonnegative
    reserve: Nonnegative


class CostResult(ToolResult):
    status: Literal["success"]
    days: TripDays
    currency: CurrencyCode
    daily_budget: float = Field(gt=0)
    total_cost: Nonnegative
    breakdown: CostBreakdown


class ForecastDay(ToolResult):
    date: TripDate
    temperature_max: float
    temperature_min: float
    rain_probability: float = Field(ge=0, le=100)
    condition: str


class ForecastResult(ToolResult):
    status: Literal["success"]
    city: str = Field(min_length=1)
    requested_city: Destination | None = None
    start_date: TripDate | None = None
    end_date: TripDate | None = None
    daily: list[ForecastDay] = Field(min_length=1, max_length=14)


class AllocatedActivity(PlaceArgs):
    place_id: PlaceId
    address: str = Field(max_length=1000)
    source: str = Field(max_length=100)
    time_of_day: Literal["morning", "afternoon", "evening"]
    allocated_budget: Nonnegative


class ItineraryDay(ToolResult):
    day: TripDays
    date: TripDate | None = None
    activities: list[AllocatedActivity] = Field(max_length=3)
    allocated_budget: Nonnegative
    distance_km: Nonnegative


class ItineraryResult(ToolResult):
    status: Literal["success", "partial"]
    days: list[ItineraryDay] = Field(min_length=1, max_length=14)
    currency: CurrencyCode
    destination: Destination | None = None
    start_date: TripDate | None = None
    end_date: TripDate | None = None
    activity_budget: Nonnegative
    total_allocated_budget: Nonnegative
    remaining_budget: Nonnegative
    places_used: int = Field(ge=1, le=20)
    total_distance_km: Nonnegative
    within_budget: bool


_RESULT_MODELS = {
    "estimate_cost": CostResult,
    "get_weather": ForecastResult,
    "optimize_itinerary": ItineraryResult,
}


def validate_tool_result(name: str, result: dict) -> dict:
    """Reject malformed responses before they can affect the state or model."""
    try:
        if not isinstance(result, dict):
            raise ValueError
        if result.get("status") == "success":
            data = result.get("data")
            if name == "search_places":
                if not isinstance(data, list) or len(data) > 20:
                    raise ValueError
                places = []
                for place in data:
                    try:
                        places.append(PlaceArgs.model_validate(place).model_dump(exclude_unset=True))
                    except ValidationError:
                        continue
                if data and not places:
                    raise ValueError
                result = {**result, "data": places}
            elif not (
                name in ("get_weather", "optimize_itinerary")
                and isinstance(data, dict)
                and data.get("status") == "unavailable"
                and data.get("daily" if name == "get_weather" else "days", []) == []
            ):
                _RESULT_MODELS[name].model_validate(data)
        elif result.get("status") != "error" or not isinstance(result.get("error_type"), str):
            raise ValueError

        json.dumps(result, allow_nan=False)
    except (ValueError, TypeError, RecursionError, OverflowError, KeyError):
        return {
            "status": "error",
            "error_type": "invalid_tool_result",
            "message": "The tool returned invalid or incomplete data.",
        }
    return result
