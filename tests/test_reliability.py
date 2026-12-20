import json
from dataclasses import replace
from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from openai import APITimeoutError, AuthenticationError, RateLimitError

import agent
import main
import reliability
from config import get_settings
from llm_json import StructuredOutputError
from test_agent import (
    FakeClient, REQUEST, SETTINGS, cost_arguments, cost_result, make_place, make_response, make_tool_call,
)
from tools import places, weather
from tools.registry import execute_tool


@pytest.fixture
def clock(monkeypatch):
    clock = SimpleNamespace(now=0.0, waits=[])

    def sleep(seconds):
        clock.waits.append(seconds)
        clock.now += seconds

    monkeypatch.setattr(reliability, "time", SimpleNamespace(monotonic=lambda: clock.now, sleep=sleep))
    return clock


class TimedClient(FakeClient):
    """Advance the request clock by the simulated time spent inside each send."""

    def __init__(self, clock, delays, *responses):
        super().__init__(*responses)
        self.clock = clock
        self.delays = iter(delays)

    def create(self, **kwargs):
        self.clock.now += next(self.delays)
        response = super().create(**kwargs)
        if isinstance(response, KeyboardInterrupt):
            raise response
        return response


@pytest.mark.parametrize(
    "field,value",
    [
        ("timeout", float("nan")), ("timeout", 0), ("request_timeout", float("inf")),
        ("request_timeout", -1), ("max_retries", 6), ("max_iterations", 13),
        ("max_tool_calls", 11), ("max_consecutive_tool_failures", 0),
    ],
)
def test_invalid_configuration_is_rejected(field, value):
    with pytest.raises(ValueError):
        replace(SETTINGS, **{field: value})


def test_configuration_loads_limits_and_disables_hidden_sdk_retries(monkeypatch):
    for name, value in {
        "LLM_API_KEY": "synthetic",
        "LLM_MODEL": "synthetic",
        "LLM_BASE_URL": "https://example.invalid",
        "LLM_TIMEOUT": "25",
        "LLM_MAX_RETRIES": "2",
        "AGENT_REQUEST_TIMEOUT": "8",
        "AGENT_MAX_ITERATIONS": "5",
        "AGENT_MAX_TOOL_CALLS": "4",
        "AGENT_MAX_CONSECUTIVE_TOOL_FAILURES": "2",
    }.items():
        monkeypatch.setenv(name, value)
    settings = get_settings()
    sdk = Mock()
    monkeypatch.setattr(main, "OpenAI", sdk)

    main.build_client(settings)

    assert (settings.request_timeout, settings.max_iterations, settings.max_tool_calls) == (8, 5, 4)
    assert settings.max_consecutive_tool_failures == settings.max_retries == 2
    assert sdk.call_args.kwargs["max_retries"] == 0


def llm_http_error(error_type, status, **headers):
    request = httpx.Request("POST", "https://example.invalid")
    response = httpx.Response(status, request=request, headers=headers)
    return error_type("Synthetic provider error", response=response, body=None)


def llm_timeout():
    return APITimeoutError(request=httpx.Request("POST", "https://example.invalid"))


def cost_call():
    return make_tool_call("estimate_cost", cost_arguments())


def test_llm_timeout_retries_within_the_same_iteration(clock):
    settings = replace(SETTINGS, max_retries=2, request_timeout=4)
    client = TimedClient(clock, [1, 0], llm_timeout(), make_response(content="General answer."))

    _, state = agent.run_agent(client, settings, "What is a travel itinerary?")

    assert state.status == "unverified"
    assert state.iterations == 1
    assert [call["timeout"] for call in client.calls] == [4, 2.75]
    assert clock.waits == [0.25]


def test_rate_limit_retries_are_exhausted_at_configured_count(clock):
    settings = replace(SETTINGS, max_retries=2)
    limited = llm_http_error(RateLimitError, 429, **{"Retry-After": "1"})
    client = FakeClient(limited, limited, limited)

    answer, state = agent.run_agent(client, settings, "Plan a trip.", REQUEST)

    assert len(client.calls) == 3
    assert clock.waits == [1, 1]
    assert state.stop_reason == "llm_error"
    assert state.errors == [{"tool": "llm", "error_type": "RateLimitError"}]
    assert "rate limit" in answer


def test_permanent_llm_error_is_not_retried(clock):
    settings = replace(SETTINGS, max_retries=2)
    client = FakeClient(llm_http_error(AuthenticationError, 401))

    answer, state = agent.run_agent(client, settings, "Plan a trip.", REQUEST)

    assert len(client.calls) == 1
    assert clock.waits == []
    assert state.stop_reason == "llm_error"
    assert "Authentication failed" in answer
    assert "Synthetic provider error" not in answer


def test_retry_wait_cannot_outlive_the_request_deadline(clock):
    settings = replace(SETTINGS, max_retries=2, request_timeout=0.5)
    client = FakeClient(llm_http_error(RateLimitError, 429, **{"Retry-After": "2"}))

    _, state = agent.run_agent(client, settings, "Plan a trip.", REQUEST)

    assert state.stop_reason == "request_deadline"
    assert len(client.calls) == 1
    assert clock.waits == []


def test_long_provider_retry_after_does_not_trigger_an_early_retry(clock):
    settings = replace(SETTINGS, max_retries=2)
    client = FakeClient(llm_http_error(RateLimitError, 429, **{"Retry-After": "60"}))

    _, state = agent.run_agent(client, settings, "Plan a trip.", REQUEST)

    assert state.stop_reason == "llm_error"
    assert len(client.calls) == 1
    assert clock.waits == []


def test_preprocessing_and_agent_share_one_request_deadline(monkeypatch, clock, capsys):
    settings = replace(SETTINGS, request_timeout=5)
    client = TimedClient(
        clock, [2, 1, 2],
        make_response(content='{"intent":"travel_plan"}'),
        make_response(content='{"destination":"Istanbul","days":3,"budget":500}'),
        make_response(tool_calls=[cost_call()]),
    )
    saved = Mock()
    dispatch = Mock()
    inputs = iter(["Plan a trip to Istanbul.", "exit"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    monkeypatch.setattr(main, "build_client", lambda _: client)
    monkeypatch.setattr(main, "save_execution", saved)
    monkeypatch.setattr(agent, "execute_tool", dispatch)

    main.main()

    assert [call["timeout"] for call in client.calls] == [5, 3, 2]
    assert saved.call_args.kwargs["state"].stop_reason == "request_deadline"
    assert "request timed out" in capsys.readouterr().out
    dispatch.assert_not_called()
    assert reliability.remaining_time() == float("inf")


@pytest.mark.parametrize(
    "response,stop_reason",
    [
        (SimpleNamespace(choices=[]), "empty_llm_response"),
        (SimpleNamespace(choices=[SimpleNamespace(message=None)]), "invalid_llm_response"),
        (make_response(content=["invalid content type"]), "invalid_llm_response"),
        (make_response(content=" "), "empty_final_answer"),
        (SimpleNamespace(choices=[SimpleNamespace(
            message=SimpleNamespace(content="The itinerary is complete.", tool_calls=[]),
            finish_reason="length",
        )]), "incomplete_llm_response"),
    ],
)
def test_invalid_llm_responses_keep_prior_useful_state(response, stop_reason):
    client = FakeClient(make_response(tool_calls=[cost_call()]), response)

    answer, state = agent.run_agent(client, SETTINGS, "Plan a trip.", REQUEST)

    assert state.status == "partial"
    assert state.stop_reason == stop_reason
    assert state.cost["total_cost"] == 500
    assert "500.0 USD" in answer
    assert "The itinerary is complete." not in answer


def test_structured_completion_repairs_empty_and_malformed_responses():
    client = FakeClient(
        SimpleNamespace(choices=[]),
        make_response(content="invalid JSON"),
        make_response(content='{"intent":"general"}'),
    )

    assert main.classify_request(lambda messages: main.ask_llm(client, SETTINGS, messages), "Question.") == "general"
    assert len(client.calls) == 3


def test_structured_completion_exhausts_its_output_repair_budget():
    client = FakeClient(*(make_response(content=" ") for _ in range(3)))

    with pytest.raises(StructuredOutputError):
        main.classify_request(lambda messages: main.ask_llm(client, SETTINGS, messages), "Question.")
    assert len(client.calls) == 3


@pytest.mark.parametrize("second_response,reason", [("deadline", "request_deadline"), ("cancel", "cancelled")])
def test_deadline_or_cancellation_returns_previous_cost_without_extra_calls(second_response, reason, clock):
    settings = replace(SETTINGS, request_timeout=3)
    response = make_response(tool_calls=[cost_call()]) if second_response == "deadline" else KeyboardInterrupt()
    client = TimedClient(
        clock, [0.5, 2.5 if second_response == "deadline" else 0],
        make_response(tool_calls=[cost_call()]), response,
    )

    answer, state = agent.run_agent(client, settings, "Plan a trip.", REQUEST)

    assert state.status == "partial"
    assert state.stop_reason == reason
    assert state.tool_calls == 1
    assert state.cost["total_cost"] == 500
    assert "500.0 USD" in answer


def test_cancelled_cli_preprocessing_returns_to_prompt(monkeypatch, capsys, clock):
    client = TimedClient(clock, [0], KeyboardInterrupt())
    inputs = iter(["Plan a trip.", "exit"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))
    monkeypatch.setattr(main, "get_settings", lambda: SETTINGS)
    monkeypatch.setattr(main, "build_client", lambda _: client)
    saved = Mock()
    monkeypatch.setattr(main, "save_execution", saved)

    main.main()

    output = capsys.readouterr().out
    assert "Request cancelled" in output
    assert "Goodbye" in output
    saved.assert_called_once()
    state = saved.call_args.kwargs["state"]
    assert (state.status, state.stop_reason) == ("failed", "cancelled")


def test_consecutive_tool_failures_stop_a_batch_without_consulting_the_model(monkeypatch):
    settings = replace(SETTINGS, max_consecutive_tool_failures=2)
    failed = {"status": "error", "error_type": "provider_connection", "message": "Unavailable."}
    dispatch = Mock(return_value=failed)
    monkeypatch.setattr(agent, "execute_tool", dispatch)
    client = FakeClient(make_response(tool_calls=[cost_call(), cost_call(), cost_call()]))

    _, state = agent.run_agent(client, settings, "Plan a trip.", REQUEST)

    assert state.stop_reason == "tool_failure_limit"
    assert state.tool_calls == dispatch.call_count == len(state.actions) == 2
    assert len(client.calls) == 1


def test_tool_success_resets_the_consecutive_failure_count(monkeypatch):
    settings = replace(SETTINGS, max_consecutive_tool_failures=2)
    failed = {"status": "error", "error_type": "execution_error"}
    success = {"status": "success", "data": cost_result()}
    dispatch = Mock(side_effect=[failed, success, failed])
    monkeypatch.setattr(agent, "execute_tool", dispatch)
    client = FakeClient(make_response(tool_calls=[cost_call()] * 3), make_response(content="Partial plan."))

    _, state = agent.run_agent(client, settings, "Plan a trip.", REQUEST)

    assert state.stop_reason == "final_answer"
    assert dispatch.call_count == 3


@pytest.mark.parametrize(
    "settings,expected,iterations",
    [
        (replace(SETTINGS, max_tool_calls=2), "tool_call_limit", 3),
        (replace(SETTINGS, max_iterations=2), "iteration_limit", 2),
        (SETTINGS, "tool_call_limit", 11),
    ],
)
def test_configured_and_default_limits_stop_execution(settings, expected, iterations):
    client = FakeClient(*(make_response(tool_calls=[cost_call()]) for _ in range(iterations)))

    _, state = agent.run_agent(client, settings, "Plan a trip.", REQUEST)

    assert state.stop_reason == expected
    assert state.iterations == len(client.calls) == iterations
    assert state.tool_calls == min(settings.max_tool_calls, iterations)


@pytest.mark.parametrize("malformed", [None, {"status": "success", "data": {"status": "success"}}])
def test_malformed_tool_results_do_not_replace_previous_cost(monkeypatch, malformed):
    dispatch = Mock(side_effect=[{"status": "success", "data": cost_result()}, malformed])
    monkeypatch.setattr(agent, "execute_tool", dispatch)
    client = FakeClient(make_response(tool_calls=[cost_call(), cost_call()]), make_response(content="Partial."))

    _, state = agent.run_agent(client, SETTINGS, "Plan a trip.", REQUEST)

    assert state.cost["total_cost"] == 500
    assert state.actions[-1]["error_type"] == "invalid_tool_result"
    last_tool_message = client.calls[-1]["messages"][-1]
    assert json.loads(last_tool_message["content"])["error_type"] == "invalid_tool_result"


def test_failed_optimizer_revision_keeps_usable_itinerary():
    request = REQUEST.model_copy(update={"days": 1})
    state = agent.AgentState(request=request)
    places_found = [make_place("museum", "Museum")]
    agent.update_state("search_places", {"status": "success", "data": places_found}, state)
    agent.update_state(
        "estimate_cost",
        execute_tool("estimate_cost", {"days": 1, "daily_budget": 450, "transport_cost": 50}),
        state,
    )
    args = {"places": places_found, "days": 1, "budget": 90, "interests": []}
    original = execute_tool("optimize_itinerary", args)
    agent.update_state("optimize_itinerary", original, state)
    assert state.itinerary == original["data"]
    agent.update_state("optimize_itinerary", {"status": "success", "data": {"status": "unavailable"}}, state)
    agent.update_state("optimize_itinerary", {"status": "success", "data": {"status": "success"}}, state)

    assert state.itinerary == original["data"]
    assert state.errors[-1]["error_type"] == "invalid_tool_result"


@pytest.mark.parametrize(
    "failure,attempts,expected",
    [
        (408, 2, "provider_http_error"),
        (429, 2, "provider_rate_limit"),
        (503, 2, "provider_http_error"),
        (401, 1, "provider_authentication"),
        (400, 1, "provider_http_error"),
        ("timeout", 2, "provider_timeout"),
        ("connection", 2, "provider_connection"),
        ("invalid_json", 1, "invalid_provider_response"),
        ("invalid_location", 1, "invalid_provider_response"),
    ],
)
def test_provider_failures_are_classified_and_only_transient_ones_retry(failure, attempts, expected, monkeypatch, clock):
    request = httpx.Request("GET", places.GEOCODING_URL)
    if failure == "timeout":
        http = Mock(side_effect=httpx.ReadTimeout("Synthetic timeout", request=request))
    elif failure == "connection":
        http = Mock(side_effect=httpx.ConnectError("Synthetic connection failure", request=request))
    elif failure == "invalid_json":
        http = Mock(return_value=httpx.Response(200, text="{", request=request))
    elif failure == "invalid_location":
        http = Mock(return_value=httpx.Response(200, json={"results": [None]}, request=request))
    else:
        http = Mock(return_value=httpx.Response(failure, request=request))
    monkeypatch.setattr("tools.provider.get_response", http)
    monkeypatch.setenv("GEOAPIFY_API_KEY", "synthetic")

    result = execute_tool("search_places", {"city": "Istanbul", "interests": []})

    assert result["error_type"] == expected
    assert http.call_count == attempts
    assert clock.waits == [0.25] * (attempts - 1)


def test_retry_between_geocoding_and_forecast_obeys_shared_deadline(monkeypatch, clock):
    today = date.today().isoformat()

    def get(url, **kwargs):
        request = httpx.Request("GET", url)
        if url == places.GEOCODING_URL:
            clock.now += 0.75
            return httpx.Response(200, request=request, json={
                "results": [{"name": "Istanbul", "latitude": 41.0, "longitude": 29.0}],
            })
        return httpx.Response(503, request=request)

    http = Mock(side_effect=get)
    monkeypatch.setattr("tools.provider.get_response", http)
    with reliability.execution_deadline(1):
        with pytest.raises(reliability.ExecutionDeadline):
            execute_tool("get_weather", {"city": "Istanbul", "start_date": today, "end_date": today})

    assert [call.kwargs["timeout"] for call in http.call_args_list] == [1, 0.25]
    assert clock.waits == []


def test_malformed_forecast_is_classified_without_transport_retry(monkeypatch, clock):
    today = date.today().isoformat()
    monkeypatch.setattr(weather, "geocode_city", lambda _: {
        "name": "Istanbul", "country": "Türkiye", "latitude": 41.0, "longitude": 29.0,
    })
    response = httpx.Response(200, request=httpx.Request("GET", weather.WEATHER_URL), json={
        "daily": {
            "time": [today],
            "weather_code": [0],
            "temperature_2m_max": [10],
            "temperature_2m_min": [4],
            "precipitation_probability_max": [101],
        },
    })
    http = Mock(return_value=response)
    monkeypatch.setattr("tools.provider.get_response", http)

    result = execute_tool("get_weather", {"city": "Istanbul", "start_date": today, "end_date": today})

    assert result["error_type"] == "invalid_provider_response"
    http.assert_called_once()
    assert clock.waits == []
