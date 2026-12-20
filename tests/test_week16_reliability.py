import _thread
import json
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread
from time import monotonic, sleep

import pytest

import agent
import main
from llm_client import MAX_MODEL_OUTPUT_TOKENS
from reliability import ExecutionDeadline, execution_deadline
from test_agent import FakeClient, REQUEST, SETTINGS, cost_arguments, make_response, make_tool_call
from tools import provider


@pytest.fixture
def local_http():
    def start(reply: Callable):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def handle_request(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length)
                requests.append((self.path, body))
                try:
                    reply(self)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    pass

            do_GET = do_POST = handle_request

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        thread.start()
        running.append((server, thread))
        return f"http://127.0.0.1:{server.server_port}", requests

    running = []
    yield start
    for server, thread in running:
        server.shutdown()
        thread.join()
        server.server_close()


def send(handler, body=b"{}", status=200, *, length=True):
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    if length:
        handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)
    handler.wfile.flush()


def test_slow_llm_respects_deadline_and_uses_no_sdk_retries(local_http):
    def reply(handler):
        sleep(0.55)
        send(handler)

    url, requests = local_http(reply)
    settings = replace(SETTINGS, base_url=url, request_timeout=0.22)
    with main.build_client(settings) as client:
        started = monotonic()
        _, state = agent.run_agent(client, settings, "Example question")
        elapsed = monotonic() - started

    print(f"LLM deadline {settings.request_timeout:.2f}s, elapsed {elapsed:.3f}s, requests {len(requests)}")
    assert 0.12 <= elapsed < 0.53
    assert (state.status, state.stop_reason) == ("failed", "request_deadline")
    assert len(requests) == 1
    assert client.max_retries == 0
    assert json.loads(requests[0][1])["max_tokens"] == MAX_MODEL_OUTPUT_TOKENS


def test_provider_checks_shared_deadline_between_body_chunks(local_http):
    def reply(handler):
        send(handler, b'{"value":"', length=False)
        for _ in range(40):
            sleep(0.04)
            handler.wfile.write(b"a")
            handler.wfile.flush()
        handler.wfile.write(b'"}')

    url, requests = local_http(reply)
    started = monotonic()
    with execution_deadline(0.65), pytest.raises(ExecutionDeadline):
        provider.get_json(url, params={}, timeout=1, provider="Fixture", component="places")
    elapsed = monotonic() - started

    print(f"Provider deadline 0.65s, elapsed {elapsed:.3f}s, requests {len(requests)}")
    assert 0.50 <= elapsed < 1.25
    assert len(requests) == 1


@pytest.mark.parametrize("known_length", [True, False])
def test_provider_body_limit_is_nonretryable(local_http, monkeypatch, known_length):
    monkeypatch.setattr(provider, "MAX_PROVIDER_RESPONSE_BYTES", 16)
    url, requests = local_http(lambda handler: send(handler, b'{"items":[1,2,3,4,5]}', length=known_length))
    with pytest.raises(provider.ProviderError, match="oversized") as error:
        provider.get_json(url, params={}, timeout=1, provider="Fixture", component="places")
    assert error.value.error_type == "provider_response_limit"
    assert len(requests) == 1


@pytest.mark.parametrize(
    "body,expected",
    [(b" " * 150, "llm_response_limit"), (b"{", "invalid_llm_response"), (b'{"choices":[]}', "empty_llm_response")],
)
def test_model_wire_body_is_checked_before_use(local_http, monkeypatch, body, expected):
    monkeypatch.setattr("llm_client.MAX_MODEL_RESPONSE_BYTES", 128)
    url, requests = local_http(lambda handler: send(handler, body, length=False))
    settings = replace(SETTINGS, base_url=url)

    with main.build_client(settings) as client:
        _, state = agent.run_agent(client, settings, "Example question")

    assert (state.status, state.stop_reason) == ("failed", expected)
    assert len(requests) == 1
    assert state.tool_calls == 0


@pytest.mark.parametrize("during", ["blocking_read", "retry_wait"])
def test_interrupt_during_io_and_backoff_stops_future_work(local_http, monkeypatch, during):
    request_started = Event()
    backoff_started = Event()
    interrupt_sent = Event()

    def reply(handler):
        request_started.set()
        if during == "blocking_read":
            sleep(0.30)
        send(handler, status=503)

    def notify_wait(event, **fields):
        if event == "retry_scheduled":
            backoff_started.set()

    def interrupt():
        trigger = request_started if during == "blocking_read" else backoff_started
        if trigger.wait(2):
            sleep(0.06)
            interrupt_sent.set()
            _thread.interrupt_main()

    url, requests = local_http(reply)
    settings = replace(SETTINGS, base_url=url, request_timeout=2, max_retries=2)
    monkeypatch.setattr("reliability.trace_event", notify_wait)

    first = make_response(tool_calls=[make_tool_call("estimate_cost", cost_arguments())])
    with main.build_client(settings) as real_client:
        class Client(FakeClient):
            def create(self, **options):
                if self.responses:
                    return super().create(**options)
                return real_client.chat.completions.create(**options)

        client = Client(first)
        with ThreadPoolExecutor(max_workers=1) as workers:
            interrupt_job = workers.submit(interrupt)
            started = monotonic()
            answer, state = agent.run_agent(client, settings, "Example trip", REQUEST)
            elapsed = monotonic() - started
            interrupt_job.result(timeout=3)

    print(f"Interrupt during {during}, elapsed {elapsed:.3f}s, requests {len(requests)}")
    assert interrupt_sent.is_set()
    assert (state.status, state.stop_reason) == ("partial", "cancelled")
    assert state.tool_calls == 1
    assert "Estimated budget allocation:" in answer
    assert len(requests) == 1
