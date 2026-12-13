import math
from decimal import Decimal, ROUND_DOWN

from tools.cost import currency_precision, normalize_currency, validate_amount
from tools.places import get_categories


EARTH_RADIUS_KM = 6371
MAX_PLACES = 20
MAX_PLACES_PER_DAY = 3

TIME_SLOTS = [
    "morning",
    "afternoon",
    "evening",
]


def calculate_distance(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
) -> float:
    """Calculate distance using the Haversine formula."""

    lat1 = math.radians(lat1)
    lon1 = math.radians(lon1)
    lat2 = math.radians(lat2)
    lon2 = math.radians(lon2)

    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(delta_lon / 2) ** 2
    )

    a = min(1.0, max(0.0, a))

    c = 2 * math.asin(math.sqrt(a))

    return EARTH_RADIUS_KM * c


def distance_between(first: dict, second: dict) -> float:
    """Calculate distance between two places."""

    return calculate_distance(
        first["latitude"],
        first["longitude"],
        second["latitude"],
        second["longitude"],
    )


def validate_places(places: list[dict]) -> list[dict]:
    """Validate and remove duplicate places."""

    if not isinstance(places, list):
        raise ValueError("Places must be a list.")

    if len(places) > MAX_PLACES:
        raise ValueError("Too many places.")

    valid_places = []
    seen_names = set()

    for place in places:
        if not isinstance(place, dict):
            raise ValueError("Invalid place object.")

        name = place.get("name")
        latitude = place.get("latitude")
        longitude = place.get("longitude")

        if not isinstance(name, str) or not name.strip():
            raise ValueError("Place name is required.")

        if len(name) > 500:
            raise ValueError("Place name is too long.")

        for value in (latitude, longitude):
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                raise ValueError("Invalid coordinates.")

        if not -90 <= latitude <= 90:
            raise ValueError("Invalid latitude.")

        if not -180 <= longitude <= 180:
            raise ValueError("Invalid longitude.")

        normalized_name = name.strip().casefold()

        if normalized_name in seen_names:
            continue

        seen_names.add(normalized_name)

        category = place.get("category", "unknown")

        if not isinstance(category, str):
            raise ValueError("Invalid place category.")

        valid_places.append({
            "place_id": place.get("place_id"),
            "name": name,
            "category": category,
            "latitude": latitude,
            "longitude": longitude,
            "address": place.get("address", ""),
            "source": place.get("source", ""),
            "url": place.get("url"),
            "attribution": place.get("attribution", ""),
        })

    return valid_places


def interest_score(
    place: dict,
    categories: list[str],
) -> int:
    """Calculate relevance to user interests."""

    category = place.get("category", "")

    return sum(
        category == preferred
        or category.startswith(preferred + ".")
        for preferred in categories
    )


def optimize_itinerary(
    places: list[dict],
    days: int,
    budget: float,
    interests: list[str],
    currency: str = "USD",
) -> dict:
    """Build an itinerary using real places."""

    if type(days) is not int or not 1 <= days <= 14:
        raise ValueError(
            "Days must be between 1 and 14."
        )

    validate_amount(budget, "Budget")
    currency = normalize_currency(currency)

    if not isinstance(interests, list):
        raise ValueError("Interests must be a list.")

    if len(interests) > 10:
        raise ValueError("Too many interests.")

    if any(
        not isinstance(item, str) or len(item) > 100
        for item in interests
    ):
        raise ValueError("Invalid interest value.")

    valid_places = validate_places(places)

    if not valid_places:
        return {
            "status": "unavailable",
            "message": "No valid places available.",
            "days": [],
        }

    categories = get_categories(interests)

    ranked_places = sorted(
        valid_places,
        key=lambda place: (
            -interest_score(place, categories),
            place["name"].casefold(),
        ),
    )

    max_activities = days * MAX_PLACES_PER_DAY

    remaining = ranked_places[:max_activities]

    selected_count = len(remaining)

    # Budget is the amount allocated to activities,
    # not the entire trip budget.
    activity_budget = Decimal(str(budget))

    allocation_per_activity = (
        activity_budget / selected_count
    ).quantize(
        currency_precision(currency),
        rounding=ROUND_DOWN,
    )

    itinerary = []
    total_distance = 0.0

    for day in range(1, days + 1):
        daily_places = []
        daily_distance = 0.0

        days_left = days - day + 1

        target_count = min(
            MAX_PLACES_PER_DAY,
            math.ceil(len(remaining) / days_left),
        )

        if remaining and target_count > 0:
            current = remaining.pop(0)
            daily_places.append(current)

            while (
                remaining
                and len(daily_places) < target_count
            ):
                nearest = min(
                    remaining,
                    key=lambda place: distance_between(
                        current, place
                    ),
                )

                daily_distance += distance_between(
                    current, nearest
                )

                daily_places.append(nearest)
                remaining.remove(nearest)

                current = nearest

        activities = []

        for index, place in enumerate(daily_places):
            activities.append({
                "place_id": place["place_id"],
                "name": place["name"],
                "category": place["category"],
                "time_of_day": TIME_SLOTS[index],
                "allocated_budget": float(
                    allocation_per_activity
                ),
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "address": place["address"],
                "source": place["source"],
                "url": place["url"],
                "attribution": place["attribution"],
            })

        day_cost = (
            allocation_per_activity * len(activities)
        )

        itinerary.append({
            "day": day,
            "title": (
                f"Explore local attractions - Day {day}"
                if activities
                else "Free time - no verified places assigned"
            ),
            "activities": activities,
            "allocated_budget": float(day_cost),
            "distance_km": round(daily_distance, 2),
        })

        total_distance += daily_distance

    total_allocated = (
        allocation_per_activity * selected_count
    )

    print(
        f"[Itinerary] Optimized "
        f"{selected_count} places for {days} days."
    )

    return {
        "status": (
            "success"
            if selected_count >= days
            else "partial"
        ),
        "days": itinerary,
        "currency": currency,
        "places_used": selected_count,
        "places_not_used": (
            len(valid_places) - selected_count
        ),
        "activity_budget": budget,
        "total_allocated_budget": float(
            total_allocated
        ),
        "remaining_budget": float(
            activity_budget - total_allocated
        ),
        "total_distance_km": round(total_distance, 2),
        "within_budget": total_allocated <= activity_budget,
        "algorithm": "Greedy Nearest Neighbor",
        "message": (
            "Distances are straight-line estimates. "
            "Allocated budgets are not verified prices."
        ),
    }
