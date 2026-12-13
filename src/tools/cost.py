import math
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal, get_args


BUDGET_DISTRIBUTION = {
    "accommodation": Decimal("0.40"),
    "food": Decimal("0.30"),
    "activities": Decimal("0.20"),
    "reserve": Decimal("0.10"),
}

Currency = Literal[
    "USD",
    "EUR",
    "KZT",
    "GBP",
    "TRY",
    "RUB",
    "AED",
    "JPY",
    "CNY",
]
SUPPORTED_CURRENCIES = frozenset(get_args(Currency))
MAX_AMOUNT = 1_000_000_000


def normalize_currency(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("Currency must be a string.")
    currency = value.strip().upper()
    if currency not in SUPPORTED_CURRENCIES:
        raise ValueError("Unsupported currency.")
    return currency


def currency_precision(currency: str) -> Decimal:
    return Decimal("1") if currency == "JPY" else Decimal("0.01")


def validate_amount(value: float, name: str) -> None:
    """Validate a monetary value."""

    if isinstance(value, bool) or not isinstance(
        value, (int, float)
    ):
        raise ValueError(f"{name} must be a number.")

    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite.")

    if value < 0:
        raise ValueError(f"{name} cannot be negative.")

    if value > MAX_AMOUNT:
        raise ValueError(f"{name} is too large.")


def estimate_cost(
    days: int,
    daily_budget: float,
    transport_cost: float,
    currency: str = "USD",
) -> dict:
    """Calculate and distribute a travel budget."""

    if type(days) is not int or not 1 <= days <= 14:
        raise ValueError(
            "Days must be between 1 and 14."
        )

    validate_amount(daily_budget, "Daily budget")
    validate_amount(transport_cost, "Transport cost")

    if daily_budget <= 0:
        raise ValueError(
            "Daily budget must be positive."
        )

    currency = normalize_currency(currency)
    precision = currency_precision(currency)

    def money(value: Decimal) -> Decimal:
        return value.quantize(
            precision,
            rounding=ROUND_HALF_UP,
        )

    daily = money(Decimal(str(daily_budget)))
    transport = money(Decimal(str(transport_cost)))

    if daily <= 0:
        raise ValueError("Daily budget is too small.")

    daily_total = money(daily * days)

    accommodation = money(
        daily_total * BUDGET_DISTRIBUTION["accommodation"]
    )

    food = money(
        daily_total * BUDGET_DISTRIBUTION["food"]
    )

    activities = money(
        daily_total * BUDGET_DISTRIBUTION["activities"]
    )

    reserve = (
        daily_total - accommodation - food - activities
    )

    # Prevent negative reserve for very small budgets.
    if reserve < 0:
        activities += reserve
        reserve = Decimal("0")

    total = daily_total + transport

    print(f"[Cost] Calculating budget for {days} days")

    return {
        "status": "success",
        "days": days,
        "currency": currency,
        "daily_budget": float(daily),
        "breakdown": {
            "accommodation": float(accommodation),
            "food": float(food),
            "activities": float(activities),
            "transport": float(transport),
            "reserve": float(reserve),
        },
        "total_cost": float(total),
        "source": "Local budget allocation model",
        "is_estimate": True,
        "message": (
            "This is a budget allocation, "
            "not verified market prices."
        ),
    }
