import json

from types import SimpleNamespace

import pytest
from openai import OpenAIError

import agent

from agent import (
    AgentState,
    run_agent,
    update_state,
    validate_context,
    build_partial_answer,
)

from config import Settings
from models import TravelRequest
from tools.registry import execute_tool


# =========================
# TEST HELPERS
# =========================


SETTINGS = Settings(
    api_key="test-key",
    model="test-model",
    base_url="https://example.com",
    timeout=10.0,
    max_retries=0,
)


REQUEST = TravelRequest(
    destination="Istanbul",
    days=3,
    budget=500,
    currency="USD",
    interests=["history"],
)


def make_place(
    place_id,
    name,
    latitude=41.01,
    longitude=28.95,
):

    return {
        "place_id": place_id,
        "name": name,
        "category": "tourism.sights",
        "latitude": latitude,
        "longitude": longitude,
        "address": "Test address",
        "source": "Geoapify",
        "attribution": "",
        "url": None,
    }


def make_tool_call(name, arguments, call_id="call_1"):

    return SimpleNamespace(
        id=call_id,
        type="function",
        function=SimpleNamespace(
            name=name,
            arguments=json.dumps(arguments),
        ),
    )


def make_response(content=None, tool_calls=None):

    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=content,
                    tool_calls=tool_calls or [],
                )
            )
        ]
    )


class FakeClient:

    def __init__(self, *responses):

        self.responses = list(responses)
        self.calls = []

        self.chat = SimpleNamespace(
            completions=SimpleNamespace(
                create=self.create,
            )
        )

    def create(self, **kwargs):

        # Save a snapshot of the messages.
        snapshot = dict(kwargs)
        snapshot["messages"] = [
            message.copy()
            for message in kwargs["messages"]
        ]

        self.calls.append(snapshot)

        if not self.responses:
            raise AssertionError(
                "Unexpected LLM request."
            )

        response = self.responses.pop(0)

        if isinstance(response, Exception):
            raise response

        return response


def cost_arguments():

    return {
        "days": 3,
        "daily_budget": 150,
        "transport_cost": 50,
        "currency": "USD",
    }


def cost_result():

    return execute_tool(
        "estimate_cost",
        cost_arguments(),
    )["data"]


# =========================
# GENERAL QUESTIONS
# =========================


def test_general_question_without_tools():

    client = FakeClient(
        make_response(
            content="An itinerary is a travel plan."
        )
    )

    answer, state = run_agent(
        client,
        SETTINGS,
        "What is an itinerary?",
    )

    assert "travel plan" in answer
    assert state.tool_calls == 0
    assert state.stop_reason == "final_answer"

    assert client.calls[0]["tool_choice"] == "auto"
    assert len(client.calls[0]["tools"]) == 4


# =========================
# STATE MANAGEMENT
# =========================


def test_state_accumulates_search_results():

    state = AgentState(request=REQUEST)

    first = make_place("1", "Museum")
    second = make_place("2", "Palace")

    update_state(
        "search_places",
        {
            "status": "success",
            "data": [first],
        },
        state,
    )

    update_state(
        "search_places",
        {
            "status": "success",
            "data": [second],
        },
        state,
    )

    assert len(state.places) == 2

    assert {
        place["place_id"]
        for place in state.places
    } == {"1", "2"}


def test_state_removes_duplicate_places():

    state = AgentState(request=REQUEST)

    place = make_place("1", "Museum")

    result = {
        "status": "success",
        "data": [place],
    }

    update_state("search_places", result, state)
    update_state("search_places", result, state)

    assert len(state.places) == 1


def test_empty_search_preserves_previous_results():

    state = AgentState(request=REQUEST)

    place = make_place("1", "Museum")

    update_state(
        "search_places",
        {
            "status": "success",
            "data": [place],
        },
        state,
    )

    update_state(
        "search_places",
        {
            "status": "success",
            "data": [],
        },
        state,
    )

    assert len(state.places) == 1


# =========================
# CONTEXT VALIDATION
# =========================


def test_destination_mismatch():

    state = AgentState(request=REQUEST)

    result = validate_context(
        "search_places",
        {
            "city": "Paris",
            "interests": ["history"],
            "limit": 5,
        },
        state,
    )

    assert result["status"] == "error"
    assert result["error_type"] == (
        "destination_mismatch"
    )


def test_budget_exceeded():

    state = AgentState(request=REQUEST)

    result = validate_context(
        "estimate_cost",
        {
            "days": 3,
            "daily_budget": 200,
            "transport_cost": 50,
            "currency": "USD",
        },
        state,
    )

    assert result["status"] == "error"
    assert result["error_type"] == "budget_exceeded"


def test_currency_mismatch():

    state = AgentState(request=REQUEST)

    args = cost_arguments()
    args["currency"] = "EUR"

    result = validate_context(
        "estimate_cost",
        args,
        state,
    )

    assert result["error_type"] == (
        "currency_mismatch"
    )


def test_weather_without_dates():

    state = AgentState(request=REQUEST)

    result = validate_context(
        "get_weather",
        {
            "city": "Istanbul",
            "start_date": "2026-12-01",
            "end_date": "2026-12-03",
        },
        state,
    )

    assert result["error_type"] == "missing_dates"


def test_optimizer_missing_dependencies():

    state = AgentState(request=REQUEST)

    result = validate_context(
        "optimize_itinerary",
        {
            "places": [],
            "days": 3,
            "budget": 90,
            "interests": ["history"],
        },
        state,
    )

    assert result["error_type"] == (
        "missing_dependencies"
    )


def test_unverified_place_rejected():

    state = AgentState(
        request=REQUEST,
        places=[
            make_place("1", "Museum")
        ],
        cost=cost_result(),
    )

    result = validate_context(
        "optimize_itinerary",
        {
            "places": [
                make_place("fake-id", "Fake Palace")
            ],
            "days": 3,
            "budget": 90,
            "interests": ["history"],
        },
        state,
    )

    assert result["error_type"] == (
        "unverified_place"
    )


def test_original_coordinates_restored():

    original = make_place("1", "Museum")

    state = AgentState(
        request=REQUEST,
        places=[original],
        cost=cost_result(),
    )

    modified = original.copy()
    modified["latitude"] = 50.0
    modified["name"] = "Modified name"

    args = {
        "places": [modified],
        "days": 3,
        "budget": 90,
        "interests": ["history"],
    }

    result = validate_context(
        "optimize_itinerary",
        args,
        state,
    )

    assert result is None
    assert args["places"][0] == original
    assert args["places"][0]["latitude"] == 41.01


# =========================
# AGENT WORKFLOW
# =========================


def test_complete_agent_workflow(monkeypatch):

    places = [
        make_place("1", "Museum"),
        make_place("2", "Palace", 41.02, 28.96),
        make_place("3", "Monument", 41.03, 28.97),
    ]

    def fake_execute(name, arguments):

        if name == "search_places":
            return {
                "status": "success",
                "tool": name,
                "data": places,
            }

        # Use real local cost and itinerary tools.
        return execute_tool(name, arguments)

    monkeypatch.setattr(
        agent,
        "execute_tool",
        fake_execute,
    )

    client = FakeClient(

        make_response(
            tool_calls=[
                make_tool_call(
                    "search_places",
                    {
                        "city": "Istanbul",
                        "interests": ["history"],
                        "limit": 5,
                    },
                    "call_1",
                )
            ]
        ),

        make_response(
            tool_calls=[
                make_tool_call(
                    "estimate_cost",
                    cost_arguments(),
                    "call_2",
                )
            ]
        ),

        make_response(
            tool_calls=[
                make_tool_call(
                    "optimize_itinerary",
                    {
                        "places": places,
                        "days": 3,
                        "budget": 90,
                        "interests": ["history"],
                    },
                    "call_3",
                )
            ]
        ),

        make_response(
            content="Your itinerary is ready."
        ),
    )

    answer, state = run_agent(
        client,
        SETTINGS,
        "Plan a trip to Istanbul.",
        REQUEST,
    )

    assert state.status == "completed"
    assert state.tool_calls == 3
    assert len(state.places) == 3
    assert state.cost["total_cost"] == 500
    assert state.itinerary["within_budget"] is True
    assert len(state.itinerary["days"]) == 3

    assert [
        action["tool"]
        for action in state.actions
    ] == [
        "search_places",
        "estimate_cost",
        "optimize_itinerary",
    ]

    # Verify that tool results were sent back
    # to the LLM.
    tool_message = client.calls[1]["messages"][-1]

    assert tool_message["role"] == "tool"
    assert tool_message["tool_call_id"] == "call_1"

    returned_data = json.loads(
        tool_message["content"]
    )

    assert returned_data["data"] == places


def test_agent_recovers_from_invalid_budget():

    invalid_args = cost_arguments()
    invalid_args["daily_budget"] = 200

    client = FakeClient(

        make_response(
            tool_calls=[
                make_tool_call(
                    "estimate_cost",
                    invalid_args,
                    "call_1",
                )
            ]
        ),

        make_response(
            tool_calls=[
                make_tool_call(
                    "estimate_cost",
                    cost_arguments(),
                    "call_2",
                )
            ]
        ),

        make_response(
            content="The budget was corrected."
        ),
    )

    answer, state = run_agent(
        client,
        SETTINGS,
        "Calculate my travel budget.",
        REQUEST,
    )

    assert state.tool_calls == 2
    assert state.actions[0]["outcome"] == "error"

    assert state.actions[0]["error_type"] == (
        "budget_exceeded"
    )

    assert state.actions[1]["outcome"] == "success"
    assert state.cost["total_cost"] == 500

    # No itinerary was generated.
    assert state.status == "partial"


# =========================
# GUARDRAILS
# =========================


def test_agent_blocks_unauthorized_action():

    client = FakeClient(

        make_response(
            tool_calls=[
                make_tool_call(
                    "delete_files",
                    {"path": "test.txt"},
                )
            ]
        ),

        make_response(
            content="That action is not allowed."
        ),
    )

    answer, state = run_agent(
        client,
        SETTINGS,
        "Delete a file.",
    )

    assert state.tool_calls == 1

    assert state.actions[0]["error_type"] == (
        "unauthorized_tool"
    )


def test_agent_tool_call_limit(monkeypatch):

    monkeypatch.setattr(
        agent,
        "MAX_TOOL_CALLS",
        2,
    )

    responses = [
        make_response(
            tool_calls=[
                make_tool_call(
                    "estimate_cost",
                    cost_arguments(),
                    f"call_{index}",
                )
            ]
        )
        for index in range(3)
    ]

    client = FakeClient(*responses)

    answer, state = run_agent(
        client,
        SETTINGS,
        "Calculate the budget.",
        REQUEST,
    )

    assert state.tool_calls == 2
    assert state.status == "partial"
    assert state.stop_reason == "tool_call_limit"


def test_agent_iteration_limit(monkeypatch):

    monkeypatch.setattr(
        agent,
        "MAX_ITERATIONS",
        2,
    )

    responses = [
        make_response(
            tool_calls=[
                make_tool_call(
                    "estimate_cost",
                    cost_arguments(),
                    f"call_{index}",
                )
            ]
        )
        for index in range(2)
    ]

    client = FakeClient(*responses)

    answer, state = run_agent(
        client,
        SETTINGS,
        "Calculate the budget.",
        REQUEST,
    )

    assert state.tool_calls == 2
    assert state.status == "partial"
    assert state.stop_reason == "iteration_limit"


def test_agent_handles_repeated_tool_failures(
    monkeypatch,
):

    def failing_tool(name, arguments):

        return {
            "status": "error",
            "error_type": "execution_error",
            "message": "External API unavailable.",
        }

    monkeypatch.setattr(
        agent,
        "execute_tool",
        failing_tool,
    )

    responses = [
        make_response(
            tool_calls=[
                make_tool_call(
                    "search_places",
                    {
                        "city": "Istanbul",
                        "interests": ["history"],
                        "limit": 5,
                    },
                    f"call_{index}",
                )
            ]
        )
        for index in range(3)
    ]

    responses.append(
        make_response(
            content="The search service is unavailable."
        )
    )

    client = FakeClient(*responses)

    answer, state = run_agent(
        client,
        SETTINGS,
        "Plan a trip to Istanbul.",
        REQUEST,
    )

    assert state.status == "failed"
    assert state.stop_reason == "tool_failure_limit"
    assert state.tool_calls == 3
    assert len(state.errors) == 3
    assert state.places == []


def test_agent_empty_llm_response():

    client = FakeClient(
        SimpleNamespace(choices=[])
    )

    answer, state = run_agent(
        client,
        SETTINGS,
        "Plan a trip.",
        REQUEST,
    )

    assert state.status == "failed"

    assert state.stop_reason == (
        "empty_llm_response"
    )


def test_agent_empty_final_answer():

    client = FakeClient(
        make_response(content="")
    )

    answer, state = run_agent(
        client,
        SETTINGS,
        "Plan a trip.",
        REQUEST,
    )

    assert state.status == "failed"

    assert state.stop_reason == (
        "empty_final_answer"
    )

# =========================
# WORKFLOW RELIABILITY
# =========================


def test_agent_handles_llm_error():

    client = FakeClient(
        OpenAIError("API unavailable")
    )

    answer, state = run_agent(
        client,
        SETTINGS,
        "Plan a trip to Istanbul",
        REQUEST,
    )

    assert state.status == "failed"
    assert state.stop_reason == "llm_error"
    assert state.iterations == 1
    assert state.tool_calls == 0
    assert len(state.errors) == 1
    assert "temporarily unavailable" in answer


def test_agent_preserves_state_after_llm_error():

    client = FakeClient(
        make_response(
            tool_calls=[
                make_tool_call(
                    "estimate_cost",
                    cost_arguments(),
                )
            ]
        ),
        OpenAIError("API unavailable"),
    )

    answer, state = run_agent(
        client,
        SETTINGS,
        "Plan a trip to Istanbul",
        REQUEST,
    )

    assert state.status == "partial"
    assert state.stop_reason == "llm_error"
    assert state.iterations == 2
    assert state.tool_calls == 1
    assert state.cost is not None


def test_agent_tracks_iterations():

    client = FakeClient(
        make_response(
            content="An itinerary is a travel plan."
        )
    )

    answer, state = run_agent(
        client,
        SETTINGS,
        "What is an itinerary?",
    )

    assert state.iterations == 1
    assert state.stop_reason == "final_answer"


def test_partial_answer_includes_places():

    state = AgentState(
        places=[
            make_place("1", "Hagia Sophia"),
            make_place("2", "Galata Tower"),
        ],
        iterations=3,
        tool_calls=2,
        status="partial",
        stop_reason="llm_error",
    )

    answer = build_partial_answer(
        state,
        "API unavailable.",
    )

    assert "Hagia Sophia" in answer
    assert "Galata Tower" in answer
    assert "Iterations: 3" in answer
    assert "Tool calls: 2" in answer
    assert "Stop reason: llm_error" in answer


def test_partial_answer_includes_cost():

    state = AgentState(
        cost={
            "total_cost": 500,
            "currency": "USD",
        },
        status="partial",
        stop_reason="iteration_limit",
    )

    answer = build_partial_answer(
        state,
        "Iteration limit reached.",
    )

    assert "500 USD" in answer
    assert "iteration_limit" in answer


def test_partial_answer_without_results():

    state = AgentState(
        status="failed",
        stop_reason="llm_error",
    )

    answer = build_partial_answer(
        state,
        "API unavailable.",
    )

    assert "API unavailable." in answer
    assert "The travel plan is incomplete." in answer
    assert "Tool calls: 0" in answer
    assert "Places found:" not in answer
