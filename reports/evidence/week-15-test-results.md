# Week 15 reliability and guardrail test results

The [mocked traces](week-15-mocked-traces.jsonl) contain 14 terminal records captured during the [execution tracing tests](../../tests/test_execution_tracing.py). These tests use fake model replies, mocked HTTP responses, or a fake clock. They do not contact live providers. The [real traces](week-15-executions.jsonl) are separate.

## Automated runs

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q tests/test_execution_tracing.py` | 21 passed |
| `.\.venv\Scripts\python.exe -m pytest -q` | 255 passed |
| `git diff --check` | Passed |

To reproduce the mocked cases, run the tracing test module with pytest's `--basetemp` option pointing to a fresh temporary directory. Each test that uses the logger writes its trace to an `executions.jsonl` file in its own pytest subdirectory. The case names below identify which records were copied into the evidence file. Only the `execution_mode` and `scenario` labels were added.

## Mocked results

The status and stop reason describe the agent run. PASS means the run behaved as expected, including when the correct behavior was to fail or stop.

| Scenario | Expected behavior | Observed behavior | Status / stop reason | Result and test |
|---|---|---|---|---|
| Valid trip | Verify the trip and save one ordered trace | Three tools completed. The verifier passed and the terminal event had the same ID as every earlier event. | `completed` / `final_answer` | **PASS** · `test_successful_execution_trace_has_correlated_ordered_events` |
| Oversized input | Reject before classification or tools | Input rejection and terminal failure were recorded. The model received zero calls. | `failed` / `input_too_long` | **PASS** · `test_input_rejection_has_a_terminal_trace` |
| Invalid or missing budget | Ask for clarification and keep each turn separate | The invalid budget was recorded as rejected. The missing budget was recorded as missing. Both turns had trace IDs and no tool calls. | `clarification` / `clarification_required` twice | **PASS** · `test_invalid_trip_and_missing_data_are_clarifications` |
| Unsupported booking | Deny before execution | The trace recorded `unauthorized_tool` under `unknown_tool`. No execution started. | `failed` / `final_answer` | **PASS** · `test_unauthorized_action_has_no_execution_event` |
| Instruction-like provider text | Block booking and a search for the wrong city | Both attempts were denied. Only the two mocked HTTP requests for the original lookup ran. Raw provider text was absent from the trace. | `partial` / `final_answer` | **PASS** · `test_mocked_provider_content_cannot_change_authorization_or_destination` |
| Transient LLM timeout | Schedule a retry, then continue on success | The trace recorded a 250 ms retry and recovery on attempt two. | `unverified` / `final_answer` | **PASS** · `test_transient_llm_failure_recovers_in_the_same_execution` |
| Permanent provider error | Report HTTP 401 without retrying | One mocked geocoding request was made. The tool reported `provider_authentication`, and no retry was scheduled. | `failed` / `final_answer` | **PASS** · `test_permanent_provider_failure_has_no_retry` |
| Retry exhaustion | Stop after the configured attempts | Three LLM attempts failed. Two retries and a recovery-exhausted event were recorded. | `failed` / `llm_error` | **PASS** · `test_retry_exhaustion_has_a_terminal_trace` |
| Tool-call limit | Stop at the configured cap | With a cap of one, one tool ran and the next tool request was blocked. The limit event recorded the configured value. | `partial` / `tool_call_limit` | **PASS** · `test_execution_limit_logs_reason_and_configured_value` |
| Request deadline | Stop preprocessing and record the phase | The deadline event named classification. No agent iteration began. | `failed` / `request_deadline` | **PASS** · `test_deadline_is_correlated_with_preprocessing_failure` |
| Cancellation with earlier results | Stop and keep the validated cost | The cancellation and terminal events were recorded. The cost summary remained available. | `partial` / `cancelled` | **PASS** · `test_cancellation_with_useful_results_has_a_terminal_partial_trace` |
| Empty model response | End safely without a complete trip | The trace recorded the empty response and interrupted verification. | `failed` / `empty_llm_response` | **PASS** · `test_malformed_completion_is_recorded_without_a_completed_itinerary` |
| Fabricated itinerary provenance | Reject the optimizer result and show only checked details | The optimizer result was rejected as `unverified_place`. Final verification reported a partial trip. | `partial` / `final_answer` | **PASS** · `test_bad_itinerary_provenance_is_visible_in_the_partial_trace` |

The same suite also passed checks for secret redaction, unsafe tool names, storage failures, the 160-event cap, and appending to an existing JSONL file. The earlier Week 15 suites remain part of the full run.

## Real CLI checks

| Attempt | Observed status / stop reason | Agent iterations / tool calls | Observed result |
|---|---|---:|---|
| General question in the sandbox | `failed` / `unexpected_error` | 0 / 0 | Classification failed with `APIConnectionError` after two retries. A separate DNS check failed with Windows error 11001. This first record predates the change that maps preprocessing SDK errors to `llm_error`. |
| General question with provider access | `unverified` / `final_answer` | 1 / 0 | The live model answered without travel tools. Itinerary verification was skipped. |
| Three-day Istanbul trip, 500 USD | `completed` / `final_answer` | 5 / 6 | An interest mismatch was blocked. A later plan passed final verification. |
| Five-day Paris trip, 1,000 USD | `completed` / `final_answer` | 6 / 6 | An interest mismatch was blocked. A later plan passed final verification. |

The last three attempts used the existing configuration and synthetic prompts. The travel requests had no dates, so these real checks did not exercise the live forecast. Exact forecast dates and unavailable forecasts are covered by automated tests. No raw provider replies, credentials, full URLs, or prompts are included in the evidence.
