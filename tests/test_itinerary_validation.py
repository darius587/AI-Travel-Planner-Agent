from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import agent
from models import TravelRequest
from test_agent import FakeClient, REQUEST, SETTINGS, cost_arguments, make_place, make_response, make_tool_call
from tools import places
from tools.registry import execute_tool


SEARCH_RESULTS = [
    make_place("museum", "Verified Museum"),
    make_place("palace", "Verified Palace", 41.04, 28.99),
    make_place("tower", "Verified Tower", 41.10, 28.97),
    make_place("square", "Verified Square", 41.11, 28.91),
]
START = date(2099, 2, 10)
END = START + timedelta(days=2)


@pytest.fixture(autouse=True)
def deny_live_tool_http(monkeypatch):
    http = Mock(side_effect=AssertionError("Unexpected live weather or places request"))
    monkeypatch.setattr(places.httpx, "get", http)
    yield
    http.assert_not_called()


def dated_request():
    return TravelRequest(
        destination=REQUEST.destination, days=REQUEST.days, budget=REQUEST.budget,
        interests=REQUEST.interests, start_date=START, end_date=END,
    )


def search_call(call_id="search"):
    return make_tool_call("search_places", {"city": "Istanbul", "interests": ["history"]}, call_id)


def optimizer_call(call_id="optimize"):
    args = {
        "places": [{"place_id": place["place_id"]} for place in SEARCH_RESULTS],
        "days": 3, "budget": 90, "interests": ["history"],
    }
    return make_tool_call("optimize_itinerary", args, call_id)


def weather_call():
    return make_tool_call("get_weather", {
        "city": "Istanbul", "start_date": START.isoformat(), "end_date": END.isoformat(),
    }, "weather")


def forecast_data():
    return {
        "status": "success", "city": "İstanbul", "requested_city": "Istanbul",
        "start_date": START.isoformat(), "end_date": END.isoformat(),
        "daily": [{
            "date": (START + timedelta(days=i)).isoformat(),
            "temperature_min": 5, "temperature_max": 12,
            "rain_probability": 20, "condition": "Partly cloudy or overcast",
        } for i in range(3)],
    }


def run_workflow(monkeypatch, *, request=REQUEST, edit_tool=None, final_response=None, extra_rounds=()):
    def dispatch(name, args):
        if name == "search_places":
            result = {"status": "success", "data": SEARCH_RESULTS}
        elif name == "get_weather":
            result = {"status": "success", "data": forecast_data()}
        else:
            result = execute_tool(name, args)
        if edit_tool:
            edit_tool(name, result)
        return result

    monkeypatch.setattr(agent, "execute_tool", dispatch)
    first_calls = [
        search_call(),
        make_tool_call("estimate_cost", {**cost_arguments(), "currency": request.currency}, "estimate"),
    ]
    if request.start_date:
        first_calls.append(weather_call())
    client = FakeClient(
        make_response(tool_calls=first_calls),
        make_response(tool_calls=[optimizer_call()]),
        *extra_rounds,
        final_response or make_response(content="Your itinerary is ready."),
    )
    answer, state = agent.run_agent(client, SETTINGS, "Plan my trip.", request)
    return answer, state, client


def test_complete_itinerary_renders_verified_places_by_original_id(monkeypatch):
    answer, state, client = run_workflow(monkeypatch)

    assert (state.status, state.stop_reason, state.tool_calls) == ("completed", "final_answer", 3)
    assert len(client.calls) == 3
    assert [day["day"] for day in state.itinerary["days"]] == [1, 2, 3]
    approved = {place["place_id"]: place for place in SEARCH_RESULTS}
    for day in state.itinerary["days"]:
        for activity in day["activities"]:
            source = approved[activity["place_id"]]
            assert all(activity[field] == source[field] for field in source)
            assert source["name"] in answer
            assert source["address"] in answer
    assert "Istanbul · 3 days" in answer
    assert "Estimated budget allocation: 500.0 USD" in answer
    assert "Daily activity allocation" in answer
    assert "planning estimates" in answer
    assert "incomplete" not in answer


def test_dated_itinerary_requires_and_displays_exact_forecast_coverage(monkeypatch):
    answer, state, _ = run_workflow(monkeypatch, request=dated_request())

    assert state.status == "completed"
    assert "Weather forecast" in answer
    for index, forecast in enumerate(state.weather["daily"], start=1):
        assert f"Day {index} ({forecast['date']})" in answer
        assert f"{forecast['date']} — 5 to 12 °C" in answer


def test_existing_nondated_workflow_accepts_whole_yen_allocations(monkeypatch):
    request = REQUEST.model_copy(update={"currency": "JPY"})
    answer, state, _ = run_workflow(monkeypatch, request=request)

    assert state.status == "completed"
    assert state.itinerary["currency"] == "JPY"
    assert state.itinerary["total_allocated_budget"] == 88
    assert state.itinerary["remaining_budget"] == 2
    assert "88.0 JPY" in answer
    assert "Weather forecast" not in answer


@pytest.mark.parametrize(
    "edit,error",
    [
        (lambda plan: plan.update(destination="Paris"), "destination_mismatch"),
        (lambda plan: plan["days"].pop(), "duration_mismatch"),
        (lambda plan: plan.pop("days"), "invalid_tool_result"),
        (lambda plan: plan["days"][0].update(day=2), "duration_mismatch"),
        (lambda plan: plan["days"].reverse(), "duration_mismatch"),
        (lambda plan: plan.update(currency="EUR"), "currency_mismatch"),
        (lambda plan: plan.update(activity_budget=91), "budget_exceeded"),
        (lambda plan: plan.update(total_allocated_budget=91), "budget_exceeded"),
        (lambda plan: plan.update(remaining_budget=1), "invalid_itinerary"),
        (lambda plan: plan["days"][0].update(allocated_budget=0), "invalid_itinerary"),
        (lambda plan: plan["days"][0].update(allocated_budget=-1), "invalid_tool_result"),
        (lambda plan: plan.update(total_allocated_budget=float("nan")), "invalid_tool_result"),
        (lambda plan: plan.update(activity_budget=float("inf")), "invalid_tool_result"),
        (lambda plan: plan["days"][0]["activities"][0].update(place_id="invented"), "unverified_place"),
        (lambda plan: plan["days"][0]["activities"][0].update(name="Invented Landmark"), "unverified_place"),
        (lambda plan: plan["days"][0]["activities"][0].update(address="Invented Address"), "unverified_place"),
        (lambda plan: plan["days"][0]["activities"][0].update(latitude=55.0), "unverified_place"),
        (lambda plan: plan["days"][0]["activities"][0].update(url="https://example.invalid"), "unverified_place"),
        (lambda plan: plan["days"][0]["activities"][0].pop("place_id"), "invalid_tool_result"),
        (lambda plan: plan["days"][0]["activities"][0].pop("time_of_day"), "invalid_tool_result"),
        (lambda plan: plan["days"][0]["activities"][0].update(time_of_day="evening"), "invalid_itinerary"),
        (lambda plan: plan["days"][0]["activities"][0].pop("address"), "invalid_tool_result"),
        (lambda plan: plan.update(within_budget=False), "invalid_itinerary"),
        (lambda plan: plan.update(total_distance_km=100), "invalid_itinerary"),
        (lambda plan: plan.update(status="partial"), "invalid_itinerary"),
    ],
)
def test_successful_optimizer_envelopes_do_not_override_itinerary_checks(edit, error, monkeypatch):
    def edit_tool(name, result):
        if name == "optimize_itinerary":
            assert result["data"]["status"] == "success"
            edit(result["data"])

    answer, state, _ = run_workflow(monkeypatch, edit_tool=edit_tool)

    assert state.status == "partial"
    assert state.itinerary is None
    assert state.actions[-1]["error_type"] == error
    assert "The travel plan is incomplete." in answer
    assert "No verified day-by-day itinerary" in answer
    assert "Invented" not in answer
    assert "Your itinerary is ready." not in answer


@pytest.mark.parametrize("field", ["start_date", "end_date", "day_date"])
def test_conflicting_optimizer_dates_cannot_be_presented(field, monkeypatch):
    def edit_tool(name, result):
        if name == "optimize_itinerary":
            if field == "day_date":
                result["data"]["days"][0]["date"] = END.isoformat()
            else:
                result["data"][field] = "2099-03-01"

    answer, state, _ = run_workflow(monkeypatch, request=dated_request(), edit_tool=edit_tool)

    assert state.status == "partial"
    assert state.actions[-1]["error_type"] == "date_mismatch"
    assert "2099-03-01" not in answer


@pytest.mark.parametrize(
    "edit,error",
    [
        (lambda cost: cost.update(days=2), "invalid_cost"),
        (lambda cost: cost.update(currency="EUR"), "invalid_cost"),
        (lambda cost: cost.update(daily_budget=1), "invalid_cost"),
        (lambda cost: cost.update(total_cost=501), "budget_exceeded"),
        (lambda cost: cost["breakdown"].update(food=0), "invalid_cost"),
        (lambda cost: cost["breakdown"].update(transport=-1), "invalid_tool_result"),
        (lambda cost: cost.update(total_cost=float("inf")), "invalid_tool_result"),
    ],
)
def test_invalid_costs_cannot_supply_a_verified_itinerary_budget(edit, error, monkeypatch):
    def edit_tool(name, result):
        if name == "estimate_cost":
            edit(result["data"])

    answer, state, _ = run_workflow(monkeypatch, edit_tool=edit_tool)

    assert state.status == "partial"
    assert state.cost is None
    assert state.itinerary is None
    assert state.actions[1]["error_type"] == error
    assert "A budget allocation has not been verified." in answer
    assert "Estimated budget allocation:" not in answer


@pytest.mark.parametrize("misstate_status", [True, False])
def test_actual_day_coverage_governs_success_and_partial_display(misstate_status, monkeypatch):
    def edit_tool(name, result):
        if name == "optimize_itinerary":
            partial = execute_tool("optimize_itinerary", {
                "places": SEARCH_RESULTS[:1], "days": 3, "budget": 90, "interests": [],
            })
            result["data"] = partial["data"]
            if misstate_status:
                result["data"]["status"] = "success"

    answer, state, _ = run_workflow(monkeypatch, edit_tool=edit_tool)

    assert state.status == "partial"
    if misstate_status:
        assert state.actions[-1]["error_type"] == "invalid_itinerary"
        assert state.itinerary is None
    else:
        assert state.itinerary["status"] == "partial"
        assert "Some trip days have no verified activities." in answer
        assert "Available itinerary details" in answer
        assert "No verified activities for this day." in answer


@pytest.mark.parametrize("problem", ["unavailable", "wrong_dates", "wrong_city"])
def test_dated_plan_with_missing_or_mismatched_forecast_is_partial(problem, monkeypatch):
    def edit_tool(name, result):
        if name == "get_weather":
            if problem == "unavailable":
                result["data"] = {"status": "unavailable", "daily": []}
            elif problem == "wrong_dates":
                result["data"]["daily"][-1]["date"] = (END + timedelta(days=1)).isoformat()
            else:
                result["data"]["requested_city"] = "Paris"

    answer, state, _ = run_workflow(monkeypatch, request=dated_request(), edit_tool=edit_tool)

    assert state.status == "partial"
    assert state.itinerary["status"] == "success"
    assert "Weather is unavailable for the requested dates." in answer
    assert "Weather forecast\n" not in answer
    assert "Available itinerary details" in answer
    errors = {"unavailable": None, "wrong_dates": "date_mismatch", "wrong_city": "destination_mismatch"}
    assert state.actions[2]["error_type"] == errors[problem]


def test_model_prose_cannot_override_verified_trip_facts(monkeypatch):
    fabricated = "Visit the Invented Castle in Paris on day 42. Guaranteed tickets cost 9999 EUR."
    answer, state, client = run_workflow(monkeypatch, final_response=make_response(content=fabricated))

    assert state.status == "completed"
    assert "Verified Museum" in answer
    assert "500.0 USD" in answer
    assert all(claim not in answer for claim in ("Invented", "Paris", "42.", "9999", "Guaranteed"))
    assert len(client.calls) == 3


@pytest.mark.parametrize(
    "finish_reason,error", [("length", "incomplete_llm_response"), ("invalid", "invalid_llm_response")],
)
def test_invalid_or_truncated_reply_has_safe_partial_output_with_valid_tool_data(finish_reason, error, monkeypatch):
    incomplete = SimpleNamespace(choices=[SimpleNamespace(
        finish_reason=finish_reason,
        message=SimpleNamespace(content="Guaranteed full plan for Paris.", tool_calls=[]),
    )])
    answer, state, client = run_workflow(monkeypatch, final_response=incomplete)

    assert (state.status, state.stop_reason) == ("partial", error)
    assert len(client.calls) == 3
    assert "Available itinerary details" in answer
    assert "Verified Museum" in answer
    assert "Guaranteed full plan" not in answer


def test_failed_revision_preserves_verified_plan_after_compatible_updates(monkeypatch):
    revisions = 0

    def edit_tool(name, result):
        nonlocal revisions
        if name == "search_places" and revisions:
            result["data"] = [make_place("garden", "Garden")]
        if name == "optimize_itinerary":
            revisions += 1
            if revisions > 1:
                result["data"]["days"][0]["activities"][0]["name"] = "Invented Landmark"

    extra_rounds = (
        make_response(tool_calls=[
            search_call("additional_search"),
            make_tool_call("estimate_cost", cost_arguments(), "new_estimate"),
        ]),
        make_response(tool_calls=[optimizer_call("revision")]),
    )
    answer, state, _ = run_workflow(monkeypatch, edit_tool=edit_tool, extra_rounds=extra_rounds)

    assert state.status == "completed"
    assert state.itinerary_revisions == 2
    assert state.actions[-1]["error_type"] == "unverified_place"
    assert "Verified Museum" in answer
    assert "Invented Landmark" not in answer


def test_incompatible_cost_revision_invalidates_older_itinerary(monkeypatch):
    extra_rounds = (make_response(tool_calls=[
        make_tool_call("estimate_cost", {**cost_arguments(), "daily_budget": 100}, "smaller_estimate"),
    ]),)
    answer, state, _ = run_workflow(monkeypatch, extra_rounds=extra_rounds)

    assert state.status == "partial"
    assert state.itinerary is None
    assert "350.0 USD" in answer
    assert "Scheduled activities" not in answer


def test_trip_with_no_valid_results_fails_without_displaying_unverified_prose():
    client = FakeClient(make_response(content="Everything is booked and verified."))
    answer, state = agent.run_agent(client, SETTINGS, "Plan a trip.", REQUEST)

    assert (state.status, state.stop_reason) == ("failed", "final_answer")
    assert "I could not produce a verified itinerary" in answer
    assert "Everything is booked" not in answer


def test_general_answer_remains_unverified_without_an_itinerary():
    general_answer = "An itinerary is an outline of what you plan to do on a trip."
    client = FakeClient(make_response(content=general_answer))

    answer, state = agent.run_agent(client, SETTINGS, "What is an itinerary?")

    assert answer == general_answer
    assert (state.status, state.tool_calls) == ("unverified", 0)
    assert state.itinerary is None
