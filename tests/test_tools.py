import pytest

from tools.cost import estimate_cost
from tools.places import search_places
from tools.weather import get_weather
from tools.itinerary import (
    optimize_itinerary,
    calculate_distance,
)
from tools.registry import (
    execute_tool,
    get_tool_definitions,
)


def make_place(name, latitude, longitude):
    return {
        "name": name,
        "category": "tourism.sights",
        "latitude": latitude,
        "longitude": longitude,
        "address": "Test address",
        "source": "Geoapify",
        "place_id": name,
        "url": None,
    }


# =========================
# COST TOOL
# =========================


def test_estimate_cost_valid():

    result = estimate_cost(
        days=3,
        daily_budget=100,
        transport_cost=50,
        currency="USD",
    )

    assert result["status"] == "success"
    assert result["total_cost"] == 350
    assert result["currency"] == "USD"

    assert sum(
        result["breakdown"].values()
    ) == pytest.approx(350)


def test_estimate_cost_kzt():

    result = estimate_cost(
        days=5,
        daily_budget=20000,
        transport_cost=15000,
        currency="KZT",
    )

    assert result["total_cost"] == 115000
    assert result["currency"] == "KZT"


@pytest.mark.parametrize(
    "days,daily_budget,transport",
    [
        (0, 100, 50),
        (15, 100, 50),
        (3, -100, 50),
        (3, 100, -50),
        (3, float("nan"), 50),
        (3, float("inf"), 50),
    ],
)
def test_estimate_cost_invalid(
    days,
    daily_budget,
    transport,
):

    with pytest.raises(ValueError):
        estimate_cost(
            days,
            daily_budget,
            transport,
        )


def test_unsupported_currency():

    with pytest.raises(ValueError):
        estimate_cost(3, 100, 50, "ABC")


# =========================
# PLACES TOOL
# =========================


def test_search_places_empty_city():

    with pytest.raises(ValueError):
        search_places("", ["history"], 5)


def test_search_places_invalid_limit():

    with pytest.raises(ValueError):
        search_places("Istanbul", ["history"], 100)


def test_search_places_mocked(monkeypatch):

    monkeypatch.setenv(
        "GEOAPIFY_API_KEY",
        "test-key",
    )

    monkeypatch.setattr(
        "tools.places.geocode_city",
        lambda city: {
            "name": city,
            "latitude": 41.01,
            "longitude": 28.95,
        },
    )

    class FakeResponse:

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "features": [
                    {
                        "properties": {
                            "name": "Test Museum",
                            "lat": 41.01,
                            "lon": 28.95,
                            "categories": [
                                "entertainment.museum"
                            ],
                            "formatted": "Test address",
                            "place_id": "museum-1",
                        }
                    }
                ]
            }

    monkeypatch.setattr(
        "tools.provider.get_response",
        lambda *args, **kwargs: FakeResponse(),
    )

    result = search_places(
        "Istanbul",
        ["culture"],
        5,
    )

    assert len(result) == 1
    assert result[0]["name"] == "Test Museum"
    assert result[0]["source"] == "Geoapify"
    assert result[0]["place_id"] == "museum-1"


# =========================
# WEATHER TOOL
# =========================


def test_weather_invalid_date():

    with pytest.raises(ValueError):
        get_weather(
            "Istanbul",
            "invalid-date",
            "2027-01-03",
        )


def test_weather_reversed_dates():

    with pytest.raises(ValueError):
        get_weather(
            "Istanbul",
            "2027-01-05",
            "2027-01-01",
        )


def test_weather_outside_forecast():

    from datetime import date, timedelta

    start = date.today() + timedelta(days=100)
    end = start + timedelta(days=2)

    result = get_weather(
        "Istanbul",
        start.isoformat(),
        end.isoformat(),
    )

    assert result["status"] == "unavailable"
    assert result["daily"] == []


def test_weather_mocked(monkeypatch):

    from datetime import date, timedelta

    start = date.today() + timedelta(days=1)
    end = start + timedelta(days=1)

    monkeypatch.setattr(
        "tools.weather.geocode_city",
        lambda city: {
            "name": city,
            "country": "Turkey",
            "latitude": 41.01,
            "longitude": 28.95,
        },
    )

    class FakeResponse:

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "timezone": "Europe/Istanbul",
                "daily": {
                    "time": [
                        start.isoformat(),
                        end.isoformat(),
                    ],
                    "weather_code": [0, 61],
                    "temperature_2m_max": [15, 12],
                    "temperature_2m_min": [8, 7],
                    "precipitation_probability_max": [
                        10, 90
                    ],
                },
            }

    monkeypatch.setattr(
        "tools.provider.get_response",
        lambda *args, **kwargs: FakeResponse(),
    )

    result = get_weather(
        "Istanbul",
        start.isoformat(),
        end.isoformat(),
    )

    assert result["status"] == "success"
    assert len(result["daily"]) == 2
    assert result["daily"][0]["condition"] == "Clear sky"
    assert result["daily"][1]["condition"] == "Rain"


# =========================
# ITINERARY TOOL
# =========================


def test_distance_same_coordinates():

    result = calculate_distance(
        41.01, 28.95,
        41.01, 28.95,
    )

    assert result == pytest.approx(0)


def test_optimize_itinerary_valid():

    places = [
        make_place("Museum", 41.01, 28.95),
        make_place("Monument", 41.02, 28.96),
        make_place("Palace", 41.03, 28.97),
    ]

    result = optimize_itinerary(
        places=places,
        days=3,
        budget=90,
        interests=["history"],
    )

    assert result["status"] == "success"
    assert len(result["days"]) == 3
    assert result["places_used"] == 3
    assert result["within_budget"] is True
    assert result["total_allocated_budget"] <= 90


def test_optimize_empty_places():

    result = optimize_itinerary(
        [],
        3,
        100,
        ["history"],
    )

    assert result["status"] == "unavailable"


def test_optimize_invalid_coordinates():

    places = [
        make_place("Invalid place", 150, 28.95)
    ]

    with pytest.raises(ValueError):
        optimize_itinerary(
            places,
            3,
            100,
            ["history"],
        )


def test_optimize_no_duplicate_places():

    place = make_place("Museum", 41.01, 28.95)

    result = optimize_itinerary(
        [place, place],
        1,
        100,
        ["history"],
    )

    assert result["places_used"] == 1


# =========================
# TOOL REGISTRY
# =========================


def test_registry_definitions():

    definitions = get_tool_definitions()

    names = {
        tool["function"]["name"]
        for tool in definitions
    }

    assert names == {
        "search_places",
        "get_weather",
        "estimate_cost",
        "optimize_itinerary",
    }


def test_registry_valid_execution():

    result = execute_tool(
        "estimate_cost",
        {
            "days": 3,
            "daily_budget": 100,
            "transport_cost": 50,
        },
    )

    assert result["status"] == "success"
    assert result["data"]["total_cost"] == 350


def test_registry_invalid_arguments():

    result = execute_tool(
        "estimate_cost",
        {
            "days": -3,
            "daily_budget": 100,
            "transport_cost": 50,
        },
    )

    assert result["status"] == "error"
    assert result["error_type"] == "validation_error"


def test_registry_unauthorized_tool():

    result = execute_tool(
        "delete_files",
        {},
    )

    assert result["status"] == "error"
    assert result["error_type"] == "unauthorized_tool"


def test_registry_invalid_json():

    result = execute_tool(
        "estimate_cost",
        "{invalid json",
    )

    assert result["status"] == "error"
    assert result["error_type"] == "invalid_json"


def test_registry_extra_arguments():

    result = execute_tool(
        "estimate_cost",
        {
            "days": 3,
            "daily_budget": 100,
            "transport_cost": 50,
            "unexpected_argument": True,
        },
    )

    assert result["status"] == "error"
    assert result["error_type"] == "validation_error"
