import json
import logging
from dataclasses import replace
from urllib.parse import parse_qs, urlsplit

import pytest

import execution_logger
import main
from llm_client import ModelServiceError, request_completion
from llm_json import StructuredOutputError, ask_structured
from test_agent import SETTINGS
from test_week16_reliability import local_http
from tools import places
from tools.registry import execute_tool


FAKE_MODEL_KEY = "synthetic-model-key-for-tests"
FAKE_PLACES_KEY = "synthetic-places-key-for-tests"


def test_settings_repr_omits_key_and_endpoint_credentials():
    settings = replace(
        SETTINGS,
        api_key=FAKE_MODEL_KEY,
        base_url=f"https://fixture.invalid/v1?token={FAKE_PLACES_KEY}",
    )

    assert FAKE_MODEL_KEY not in repr(settings)
    assert FAKE_PLACES_KEY not in repr(settings)
    assert settings.model in repr(settings)


def send_json_with_credential(handler, status, data, credential):
    body = json.dumps(data).encode()
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("X-Fixture-Echo", credential)
    handler.end_headers()
    handler.wfile.write(body)


@pytest.mark.parametrize("status", [200, 401])
def test_places_transport_omits_credentials_from_logs_and_errors(local_http, monkeypatch, caplog, status):
    def reply(handler):
        data = {"features": []} if status == 200 else {"error": FAKE_PLACES_KEY}
        send_json_with_credential(handler, status, data, FAKE_PLACES_KEY)

    url, requests = local_http(reply)
    monkeypatch.setenv("GEOAPIFY_API_KEY", FAKE_PLACES_KEY)
    monkeypatch.setattr(places, "PLACES_URL", url)
    monkeypatch.setattr(places, "geocode_city", lambda city: {"latitude": 41.0, "longitude": 29.0})
    caplog.set_level(logging.DEBUG)

    result = execute_tool("search_places", {"city": "Istanbul", "interests": [], "limit": 1})

    assert len(requests) == 1
    assert parse_qs(urlsplit(requests[0][0]).query)["apiKey"] == [FAKE_PLACES_KEY]
    if status == 200:
        assert result["status"] == "success"
        assert result["data"] == []
    else:
        assert result["error_type"] == "provider_authentication"
        assert result["message"] == "Geoapify rejected authorization."
    assert FAKE_PLACES_KEY not in caplog.text
    assert FAKE_PLACES_KEY not in repr(result)
    logging.getLogger("httpcore.http11").debug("Diagnostic outside the private request")
    assert "Diagnostic outside the private request" in caplog.text


def test_model_transport_and_cli_hide_authentication_details(local_http, tmp_path, monkeypatch, caplog, capsys):
    authorization = []

    def reply(handler):
        authorization.append(handler.headers.get("Authorization"))
        send_json_with_credential(handler, 401, {"error": {"message": FAKE_MODEL_KEY}}, FAKE_MODEL_KEY)

    url, requests = local_http(reply)
    settings = replace(SETTINGS, base_url=f"{url}/v1", api_key=FAKE_MODEL_KEY)
    trace_file = tmp_path / "executions.jsonl"
    monkeypatch.setattr(execution_logger, "LOG_FILE", trace_file)
    caplog.set_level(logging.DEBUG)

    with main.build_client(settings) as client:
        with pytest.raises(ModelServiceError, match="Authentication failed") as error:
            request_completion(client, settings, messages=[{"role": "user", "content": "What is an itinerary?"}])
        assert FAKE_MODEL_KEY not in repr(error.value)
        assert error.value.error_type == "AuthenticationError"
        assert main._run_turn("What is an itinerary?", "", client, settings) == ""

    assert len(requests) == 2
    assert authorization == [f"Bearer {FAKE_MODEL_KEY}"] * 2
    output = capsys.readouterr()
    assert "Authentication failed. Check your API key." in output.out
    assert FAKE_MODEL_KEY not in output.out + output.err + caplog.text
    record_text = trace_file.read_text(encoding="utf-8")
    assert FAKE_MODEL_KEY not in record_text
    record = json.loads(record_text)
    assert (record["status"], record["stop_reason"]) == ("failed", "llm_error")
    assert record["errors"] == [{"tool": "llm", "error_type": "AuthenticationError"}]


def test_structured_repair_does_not_repeat_sensitive_invalid_output():
    calls = []

    def complete(messages):
        calls.append(messages.copy())
        return json.dumps({"intent": FAKE_MODEL_KEY})

    with pytest.raises(StructuredOutputError) as error:
        ask_structured(complete, [{"role": "user", "content": "Classify my request."}], main.RequestIntent)

    assert len(calls) == 3
    assert "Return corrected JSON only." in calls[1][-1]["content"]
    assert FAKE_MODEL_KEY not in repr(calls)
    assert FAKE_MODEL_KEY not in str(error.value)


def test_extra_tool_field_names_are_omitted_from_validation_errors():
    result = execute_tool("search_places", {"city": "Istanbul", FAKE_PLACES_KEY: True})

    assert result["error_type"] == "validation_error"
    assert {"field": "<extra field>", "type": "extra_forbidden"} in result["details"]
    assert FAKE_PLACES_KEY not in repr(result)
