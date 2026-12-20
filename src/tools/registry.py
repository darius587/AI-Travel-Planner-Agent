import json
from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import (
    BaseModel, ConfigDict, Field, StringConstraints, ValidationError, model_validator,
)

from models import CurrencyCode, Destination, Interests, MAX_TRIP_DAYS, TripDays, travel_today
from reliability import ExecutionDeadline
from tools.places import search_places
from tools.weather import get_weather
from tools.cost import MAX_AMOUNT, estimate_cost, round_money
from tools.itinerary import optimize_itinerary
from tools.provider import ProviderError


# Argument validation models

class ToolArguments(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        allow_inf_nan=False,
    )


class SearchPlacesArgs(ToolArguments):
    city: Destination
    interests: Interests

    limit: int = Field(
        default=10,
        ge=1,
        le=20,
    )


class GetWeatherArgs(ToolArguments):
    city: Destination

    start_date: str = Field(
        pattern=r"^\d{4}-\d{2}-\d{2}$",
    )

    end_date: str = Field(
        pattern=r"^\d{4}-\d{2}-\d{2}$",
    )

    @model_validator(mode="after")
    def check_dates(self):
        start = date.fromisoformat(self.start_date)
        end = date.fromisoformat(self.end_date)
        if start < travel_today() or not 1 <= (end - start).days + 1 <= MAX_TRIP_DAYS:
            raise ValueError("Use current or future dates for a trip of 1-14 days.")
        return self


class EstimateCostArgs(ToolArguments):
    days: TripDays

    daily_budget: float = Field(
        gt=0,
        le=MAX_AMOUNT,
    )

    transport_cost: float = Field(
        ge=0,
        le=MAX_AMOUNT,
    )

    currency: CurrencyCode = "USD"

    @model_validator(mode="after")
    def check_daily_budget(self):
        if round_money(Decimal(str(self.daily_budget)), self.currency) <= 0:
            raise ValueError("Daily budget is too small for the currency.")
        return self


PlaceId = Annotated[str, StringConstraints(max_length=500, pattern=r"\S")]


class PlaceArgs(ToolArguments):
    name: str = Field(
        pattern=r"\S",
        max_length=500,
    )

    category: str = Field(
        default="unknown",
        max_length=200,
    )

    latitude: float = Field(
        ge=-90,
        le=90,
    )

    longitude: float = Field(
        ge=-180,
        le=180,
    )

    address: str = Field(
        default="",
        max_length=1000,
    )

    source: str = Field(
        default="",
        max_length=100,
    )

    url: str | None = Field(
        default=None,
        max_length=500,
    )

    attribution: str = Field(
        default="",
        max_length=500,
    )

    place_id: PlaceId | None = None


class ItineraryArgs(ToolArguments):
    days: TripDays
    budget: float = Field(
        ge=0,
        le=MAX_AMOUNT,
    )
    interests: Interests


class OptimizeItineraryArgs(ItineraryArgs):
    places: list[PlaceArgs] = Field(max_length=20)
    currency: CurrencyCode = "USD"


class PlaceReference(ToolArguments):
    place_id: PlaceId


class SelectItineraryArgs(ItineraryArgs):
    places: list[PlaceReference | PlaceArgs] = Field(min_length=1, max_length=20)


# Registered tools

TOOL_REGISTRY = {
    "search_places": {
        "function": search_places,
        "schema": SearchPlacesArgs,
        "description": (
            "Find real tourist attractions, museums, "
            "parks, restaurants and other places in a city "
            "using Geoapify. Returns names, coordinates, "
            "categories, addresses and source links. "
            "Does not verify prices or opening hours."
        ),
    },

    "get_weather": {
        "function": get_weather,
        "schema": GetWeatherArgs,
        "description": (
            "Get a real daily weather forecast for a city "
            "using Open-Meteo. Dates must use YYYY-MM-DD. "
            "Only call when travel dates are known. "
            "Forecasts outside the supported range "
            "are unavailable."
        ),
    },

    "estimate_cost": {
        "function": estimate_cost,
        "schema": EstimateCostArgs,
        "description": (
            "Calculate a travel budget allocation. "
            "Total equals days multiplied by daily_budget "
            "plus transport_cost. Transport is a separate "
            "total expense, not a daily expense. "
            "Returns accommodation, food, activities, "
            "transport and reserve allocations. "
            "These are budget allocations, "
            "not verified market prices."
        ),
    },

    "optimize_itinerary": {
        "function": optimize_itinerary,
        "schema": OptimizeItineraryArgs,
        "selection_schema": SelectItineraryArgs,
        "description": (
            "Build a multi-day itinerary from real places "
            "previously returned by search_places. Pass each original place ID. "
            "Use the activities allocation from estimate_cost "
            "as the budget argument, not the total trip budget. "
            "Uses geographic distance and user interests. "
            "Never invent places or coordinates. "
            "Distances are straight-line estimates."
        ),
    },
}


# Tool definitions for LLM

def get_tool_definitions() -> list[dict]:
    """Return OpenAI-compatible tool definitions."""

    definitions = []

    for name, tool in TOOL_REGISTRY.items():
        definitions.append({
            "type": "function",
            "function": {
                "name": name,
                "description": tool["description"],
                "parameters": (
                    tool.get("selection_schema", tool["schema"]).model_json_schema()
                ),
            },
        })

    return definitions


# Safe tool execution

MAX_ARGUMENT_LENGTH = 50_000


def _unique_argument_fields(pairs: list[tuple[str, object]]) -> dict:
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("Tool arguments contain duplicate fields.")
    return values


def validate_tool_arguments(
    name: str,
    arguments: str | dict,
    *,
    for_agent: bool = False,
) -> tuple[dict | None, dict | None]:
    """Authorize the tool and validate its arguments before dispatch."""

    if not isinstance(name, str) or name not in TOOL_REGISTRY:
        return None, {
            "status": "error",
            "error_type": "unauthorized_tool",
            "message": "Tool is not allowed.",
        }

    try:
        if for_agent and not isinstance(arguments, str):
            raise ValueError("Model tool arguments must be JSON text.")

        if isinstance(arguments, str):
            if len(arguments) > MAX_ARGUMENT_LENGTH:
                raise ValueError("Tool arguments are too large.")

            arguments = json.loads(arguments, object_pairs_hook=_unique_argument_fields)
        elif isinstance(arguments, dict):
            encoded = json.dumps(arguments, ensure_ascii=False, separators=(",", ":"))
            if len(encoded) > MAX_ARGUMENT_LENGTH:
                raise ValueError("Tool arguments are too large.")

        if not isinstance(arguments, dict):
            raise ValueError("Arguments must be a JSON object.")

        tool = TOOL_REGISTRY[name]
        schema = tool.get("selection_schema", tool["schema"]) if for_agent else tool["schema"]
        return schema.model_validate(arguments).model_dump(), None

    except json.JSONDecodeError:
        return None, {
            "status": "error",
            "error_type": "invalid_json",
            "message": "Invalid JSON arguments.",
        }

    except ValidationError as error:
        return None, {
            "status": "error",
            "error_type": "validation_error",
            "message": "Tool argument validation failed.",
            "details": [
                {
                    "field": "<extra field>" if item["type"] == "extra_forbidden" else ".".join(
                        str(part)
                        for part in item["loc"]
                    ),
                    "type": item["type"],
                }
                for item in error.errors(include_input=False, include_context=False)
            ],
        }

    except (ValueError, TypeError, RecursionError, OverflowError):
        return None, {
            "status": "error",
            "error_type": "invalid_arguments",
            "message": "Invalid or oversized tool arguments.",
        }


def execute_tool(name: str, arguments: str | dict) -> dict:
    """Validate and invoke a tool for Python callers after any required trip checks."""

    validated_args, error = validate_tool_arguments(name, arguments)
    if error is not None:
        return error

    try:
        print(f"[Tool Registry] Executing: {name}")

        result = TOOL_REGISTRY[name]["function"](
            **validated_args
        )

        return {
            "status": "success",
            "tool": name,
            "data": result,
        }

    except ExecutionDeadline:
        raise

    except ProviderError as error:
        return {
            "status": "error",
            "tool": name,
            "error_type": error.error_type,
            "message": str(error),
        }

    except ValueError:
        return {
            "status": "error",
            "tool": name,
            "error_type": "invalid_input",
            "message": "The tool rejected its input values.",
        }

    except Exception as error:
        return {
            "status": "error",
            "tool": name,
            "error_type": "execution_error",
            "message": (
                f"Tool execution failed: "
                f"{type(error).__name__}"
            ),
        }
