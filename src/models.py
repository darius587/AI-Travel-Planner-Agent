from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints,
    field_validator, model_validator,
)
from pydantic_core import PydanticCustomError

from tools.cost import Currency, MAX_AMOUNT, currency_precision, normalize_currency


MAX_TRIP_DAYS = 14
TripDays = Annotated[int, Field(strict=True, ge=1, le=MAX_TRIP_DAYS)]
Destination = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
Interest = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Interests = Annotated[list[Interest], Field(max_length=10)]
CurrencyCode = Annotated[Currency, BeforeValidator(normalize_currency)]


def travel_today() -> date:
    return date.today()


def parse_trip_date(value: object) -> date:
    if type(value) is date:
        return value
    if isinstance(value, str):
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value:
            return parsed
    raise ValueError("Use a calendar date in YYYY-MM-DD format.")


TripDate = Annotated[date, BeforeValidator(parse_trip_date)]


class PartialRequest(BaseModel):
    """Что модель смогла извлечь из текста. Всё необязательное."""
    destination: str | None = None
    days: Annotated[int, Field(strict=True)] | None = None
    start_date: TripDate | None = None
    end_date: TripDate | None = None
    budget: Annotated[float, Field(strict=True, allow_inf_nan=False)] | None = None
    currency: str = "USD"
    interests: list[str] = Field(default_factory=list)

    @field_validator("destination")
    @classmethod
    def clean_destination(cls, v):
        v = (v or "").strip()
        return v or None

    @model_validator(mode="after")
    def derive_days(self):
        if self.days is None and self.start_date and self.end_date:
            self.days = (self.end_date - self.start_date).days + 1
        return self


class TravelRequest(BaseModel):
    """Полный валидный запрос."""
    model_config = ConfigDict(revalidate_instances="always")

    destination: Destination
    days: TripDays
    budget: float = Field(strict=True, gt=0, le=MAX_AMOUNT, allow_inf_nan=False)
    currency: CurrencyCode = "USD"
    start_date: TripDate | None = None
    interests: Interests = Field(default_factory=list)
    end_date: TripDate | None = None

    @model_validator(mode="after")
    def check_trip(self):
        if self.start_date is not None and self.end_date is not None:
            if (self.end_date - self.start_date).days + 1 != self.days:
                raise ValueError("Travel dates must be ordered and match the trip duration.")
        else:
            offset = timedelta(days=self.days - 1)
            try:
                if self.start_date is not None:
                    self.end_date = self.start_date + offset
                elif self.end_date is not None:
                    self.start_date = self.end_date - offset
            except OverflowError:
                raise ValueError("Travel dates are outside the supported calendar.") from None

        if self.start_date is not None and self.start_date < travel_today():
            raise PydanticCustomError("past_trip_date", "The trip start date cannot be in the past.")

        if Decimal(str(self.budget)) < self.days * currency_precision(self.currency):
            raise ValueError("The budget is too small for the duration and currency.")
        return self


class Activity(BaseModel):
    name: str = Field(min_length=2)
    time_of_day: Literal["morning", "afternoon", "evening"]
    estimated_cost: float = Field(ge=0)


class DayPlan(BaseModel):
    day: int = Field(ge=1)
    title: str = Field(min_length=2)
    activities: list[Activity] = Field(min_length=1)


class Itinerary(BaseModel):
    destination: str
    currency: str
    days: list[DayPlan] = Field(min_length=1)

    @property
    def total_cost(self) -> float:
        return sum(a.estimated_cost for d in self.days for a in d.activities)
