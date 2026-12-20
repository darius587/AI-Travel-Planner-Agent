import json

import pytest

from llm_json import StructuredOutputError
from models import PartialRequest, TravelRequest
from parser import check_request, parse_travel_request
from planner import generate_itinerary


class FakeLLM:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = 0

    def __call__(self, messages):
        self.calls += 1
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a


def plan_json(days=2, cost=50.0):
    return json.dumps({
        "destination": "Istanbul", "currency": "USD",
        "days": [{"day": i, "title": f"Day {i}", "activities": [
            {"name": "Hagia Sophia", "time_of_day": "morning", "estimated_cost": cost}]}
            for i in range(1, days + 1)],
    })


REQ = TravelRequest(destination="Istanbul", days=2, budget=200)


def test_parse_valid_request():
    llm = FakeLLM('{"destination": "Istanbul", "days": 3, "budget": 500, "interests": ["food"]}')
    p = parse_travel_request(llm, "3 days Istanbul $500 food")
    assert (p.destination, p.days, p.budget) == ("Istanbul", 3, 500)


def test_parse_json_inside_markdown_fence():
    llm = FakeLLM('```json\n{"destination": "Rome", "days": 2, "budget": 300}\n```')
    assert parse_travel_request(llm, "x").destination == "Rome"


def test_parse_retries_after_invalid_json():
    llm = FakeLLM("not json", '{"destination": "Rome", "days": 2, "budget": 300}')
    assert parse_travel_request(llm, "x").destination == "Rome"
    assert llm.calls == 2


def test_parse_gives_up_after_retries():
    llm = FakeLLM("bad", "bad", "bad")
    with pytest.raises(StructuredOutputError):
        parse_travel_request(llm, "x")


def test_missing_fields_trigger_clarification():
    request, question = check_request(PartialRequest())
    assert request is None
    assert "destination" in question and "budget" in question


@pytest.mark.parametrize("days,budget", [(0, 100), (30, 100), (3, -5)])
def test_invalid_values_rejected(days, budget):
    p = PartialRequest(destination="Rome", days=days, budget=budget)
    request, question = check_request(p)
    assert request is None and question


def test_days_derived_from_dates(monkeypatch):
    from datetime import date

    monkeypatch.setattr("models.travel_today", lambda: date(2026, 12, 1))
    p = PartialRequest(destination="Rome", start_date="2026-12-01",
                       end_date="2026-12-04", budget=300)
    assert p.days == 4
    assert check_request(p)[0] is not None


def test_itinerary_valid():
    plan = generate_itinerary(FakeLLM(plan_json()), REQ)
    assert len(plan.days) == 2 and plan.total_cost == 100


def test_itinerary_over_budget_is_retried():
    llm = FakeLLM(plan_json(cost=500), plan_json(cost=50))
    assert generate_itinerary(llm, REQ).total_cost == 100
    assert llm.calls == 2


def test_itinerary_wrong_day_count_fails():
    llm = FakeLLM(*[plan_json(days=3)] * 3)
    with pytest.raises(StructuredOutputError):
        generate_itinerary(llm, REQ)


def test_api_failure_propagates_for_main_to_handle():
    with pytest.raises(RuntimeError):
        generate_itinerary(FakeLLM(RuntimeError("API down")), REQ)
