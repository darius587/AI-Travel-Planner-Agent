from dataclasses import replace
from datetime import date, timedelta

import pytest

import agent
import models
from models import PartialRequest, TravelRequest
from parser import check_request
from test_agent import FakeClient, REQUEST, SETTINGS, make_response, make_tool_call
from tools import weather
from tools.registry import execute_tool


@pytest.mark.parametrize(
    "currency,budget,daily,transport,expected_total,blocked",
    [
        ("USD", 10.01, 3.336, 0, 10.02, True),
        ("USD", 10.02, 3.336, 0, 10.02, False),
        ("USD", 3.01, 1.005, 0.005, 3.04, True),
        ("JPY", 5, 1.5, 0, 6, True),
        ("JPY", 6, 1.5, 0, 6, False),
        ("JPY", 3, 0.5, 0, 3, False),
        ("USD", 3.00, 2, 0, 6, True),
    ],
)
def test_cost_dispatch_uses_the_rounded_total(
    monkeypatch, currency, budget, daily, transport, expected_total, blocked,
):
    trip = TravelRequest(destination="Istanbul", days=3, budget=budget, currency=currency)
    args = {"days": 3, "daily_budget": daily, "transport_cost": transport, "currency": currency}
    calls = []

    def record_tool(name, arguments):
        calls.append(name)
        return execute_tool(name, arguments)

    monkeypatch.setattr(agent, "execute_tool", record_tool)
    client = FakeClient(
        make_response(tool_calls=[make_tool_call("estimate_cost", args)]),
        make_response(content="The cost was checked."),
    )
    _, state = agent.run_agent(client, SETTINGS, "Check this travel budget.", trip)

    if blocked:
        assert calls == []
        assert state.errors == [{"tool": "estimate_cost", "error_type": "budget_exceeded"}]
        assert state.cost is None
    else:
        assert calls == ["estimate_cost"]
        assert state.cost["total_cost"] == expected_total


@pytest.fixture
def reference_date(monkeypatch):
    class FixedDate(date):
        @classmethod
        def today(cls):
            return date(2030, 6, 15)

    monkeypatch.setattr(models, "date", FixedDate)
    return FixedDate.today()


@pytest.mark.parametrize(
    "start_offset,end_offset",
    [(-2, 0), (-1, None), (None, 1)],
)
def test_past_start_requires_clarification(reference_date, start_offset, end_offset):
    fields = {
        key: (reference_date + timedelta(days=offset)).isoformat()
        for key, offset in (("start_date", start_offset), ("end_date", end_offset))
        if offset is not None
    }
    partial = PartialRequest(destination="Istanbul", days=3, budget=500, **fields)
    trip, message = check_request(partial)
    assert trip is None
    assert "past" in message.lower()


@pytest.mark.parametrize("offset", [0, 1, weather.MAX_FORECAST_DAYS - 1, weather.MAX_FORECAST_DAYS])
def test_valid_trip_dates_are_separate_from_the_forecast_horizon(reference_date, offset, monkeypatch):
    start = reference_date + timedelta(days=offset)
    partial = PartialRequest(destination="Istanbul", days=1, budget=100, end_date=start.isoformat())
    trip, message = check_request(partial)
    assert message is None
    assert trip.start_date == trip.end_date == start

    class WeatherLookupStarted(Exception):
        pass

    def geocode(_):
        raise WeatherLookupStarted()

    monkeypatch.setattr(weather, "geocode_city", geocode)
    if offset < weather.MAX_FORECAST_DAYS:
        with pytest.raises(WeatherLookupStarted):
            weather.get_weather(trip.destination, start.isoformat(), start.isoformat())
    else:
        forecast = weather.get_weather(trip.destination, start.isoformat(), start.isoformat())
        assert forecast["status"] == "unavailable"
        assert forecast["daily"] == []


@pytest.mark.parametrize("stop_reason", ["iteration_limit", "tool_call_limit", "tool_failure_limit"])
def test_limit_without_validated_data_fails(monkeypatch, stop_reason):
    monkeypatch.setattr(agent, "execute_tool", lambda *_: {"status": "error", "error_type": "execution_error"})
    first = make_tool_call("search_places", {"city": "Istanbul", "interests": []}, "first")
    second = make_tool_call("search_places", {"city": "Istanbul", "interests": []}, "second")
    settings = {
        "iteration_limit": replace(SETTINGS, max_iterations=1),
        "tool_call_limit": replace(SETTINGS, max_tool_calls=1),
        "tool_failure_limit": replace(SETTINGS, max_consecutive_tool_failures=1),
    }[stop_reason]
    calls = [first, second] if stop_reason == "tool_call_limit" else [first]
    client = FakeClient(make_response(tool_calls=calls))

    _, state = agent.run_agent(client, settings, "Find places for my trip.", REQUEST)

    assert (state.status, state.stop_reason) == ("failed", stop_reason)
    assert state.tool_calls == 1
