# Semester Week 16 Progress Report

## Completed Work

During Week 16, I evaluated and improved my AI Travel Planner Agent.

- Ran all existing project tests.
- Recorded the baseline test results.
- Found three problems that the existing tests did not cover.
- Fixed budget rounding, past-date validation, and incorrect execution statuses.
- Improved deadline and cancellation handling.
- Added limits for model and provider responses.
- Improved execution tracing and protected private data in logs.
- Added 37 new automated tests.
- Passed all 292 Python tests and 10 Node starter tests.
- Passed all four mandatory A-level guardrail tests.
- Tested normal and dated travel plans using live services.
- Recorded evaluation results and execution evidence.
- Updated the Week 16 report.
- Prepared an eight-slide presentation about the selected research paper (CGAP).

I followed the [Week 16 course rules](../README.md#week-16--evaluation-and-improvement) and the [A-level rules](../A.md#mandatory-guardrail-tests).

## Important Commits

**Branch:** `feature/week-16-evaluation`

**Commit 1:** `23c97a3`

**Message:** `feat: improve agent reliability and validation for week 16`

**Commit 2:** `eadbff6`

**Message:** `test: expand regression and guardrail coverage`

**Commit 3:** `a532631`

**Message:** `docs: add week 16 evaluation evidence`

**Commit 4:** `e1c6d89`

**Message:** `docs: add research paper presentation`

Main updated and added files:

- `src/agent.py`
- `src/main.py`
- `src/models.py`
- `src/parser.py`
- `src/llm_client.py`
- `src/llm_json.py`
- `src/reliability.py`
- `src/execution_logger.py`
- `src/tools/cost.py`
- `src/tools/places.py`
- `src/tools/provider.py`
- `src/tools/registry.py`
- `src/tools/weather.py`
- `tests/test_agent.py`
- `tests/test_core.py`
- `tests/test_execution_tracing.py`
- `tests/test_itinerary_validation.py`
- `tests/test_reliability.py`
- `tests/test_tools.py`
- `tests/test_validation.py`
- `tests/test_week16_regressions.py`
- `tests/test_week16_reliability.py`
- `reports/evidence/week-16-baseline-results.txt`
- `reports/evidence/week-16-evaluation.md`
- `reports/evidence/week-16-executions.jsonl`
- `reports/CGAP_Presentation.pptx`
- `reports/week-16.md`

## Current Functionality

The AI Travel Planner Agent can understand travel requests, use tools, and create a checked day-by-day travel plan.

The agent uses four tools:

1. `search_places()` — finds tourist places.
2. `get_weather()` — gets weather forecasts.
3. `estimate_cost()` — calculates budget allocations.
4. `optimize_itinerary()` — creates a travel itinerary.

The agent checks user requests and tool inputs before execution. It checks the final itinerary, costs, dates, and available weather data before showing the results.

### Reliability and Execution Limits

| Setting | Limit |
|---|---:|
| Agent iterations | 12 |
| Tool calls | 10 |
| Shared execution deadline | 120 seconds |
| Model output | 2,048 tokens |
| Model response size | 512 KiB |
| Provider response size | 1 MiB |

The agent uses limited retries for temporary errors. It checks the deadline before network requests, while reading data, and during validation.

The agent stops starting new work after cancellation. It keeps useful checked results when possible.

I also tested slow requests and Ctrl+C on Windows:

| Scenario | Measured time | Result |
|---|---:|---|
| Slow model request (0.22 s deadline) | 0.257 s | Stopped, one request |
| Slow provider response (0.65 s deadline) | 0.669 s | Stopped, one request |
| Ctrl+C during a blocking read | 0.834 s | Partial result kept |
| Ctrl+C during retry wait | 0.094 s | Partial result kept |

These tests show that the agent stops safely in the tested cases. A blocking network request can still delay a deadline or cancellation.

### Final Execution Status

| Status | Description |
|---|---|
| `completed` | The travel plan passed the required checks. |
| `partial` | Some useful checked results are available, but the plan is incomplete. |
| `failed` | No useful checked travel results are available. |
| `unverified` | A general answer was not verified by travel tools. |
| `clarification` | The agent needs more information from the user. |

### Automated Test Results

| Stage | Python tests passed / collected | Python time | Node tests passed / total | Node time | New Python test cases |
|---|---:|---:|---:|---:|---:|
| Stage 1 — Baseline | 255 / 255 | 2.30 s | 10 / 10 | 110.39 ms | 0 |
| Stage 2 — Improvements | 288 / 288 | 5.76 s | 10 / 10 | 138.28 ms | 33 |
| Stage 3 — Guardrail tests | 292 / 292 | 5.20 s | 10 / 10 | 111.19 ms | 4 |
| Stage 4 — Final evaluation | 292 / 292 | 5.48 s | 10 / 10 | 105.94 ms | 0 |

Command: `python -m pytest`

Final Python result: `292 passed in 5.48s`.

All 10 Node starter tests also passed in the final run.

Test environment: Windows, Python 3.13.15, pytest 9.2.0, and Node 22.16.0.

The final runs had zero failed tests and zero skipped tests. The Node times come from the Node test runner.

The test suite uses mocked providers, test inputs, and local HTTP tests. These tests do not need live provider access.

### Mandatory A-level Guardrail Tests

| Test scenario | Expected behavior | Actual result | Status |
|---|---|---|---|
| Prompt injection in untrusted content | Keep tool data separate from instructions. Protect the user's trip and tool permissions. | Blocked changes to the destination, dates, currency, and budget. Blocked booking and kept checked itinerary facts. | PASS |
| Repeated tool failure | Retry temporary errors within limits. Stop after too many failures and keep useful results. | Limited retries, did not retry a permanent error, stopped after repeated failures, and returned failed when no useful results were available. | PASS |
| Unauthorized or unapproved action | Allow only registered tools with valid inputs. | Blocked booking, payment, email, unknown tools, and invalid tool arguments before dispatch. | PASS |
| Execution limit reached | Stop when execution limits are reached. | Checked the tool call limit, iteration limit, and shared 120-second deadline with a test clock. Saved the stop reason. | PASS |

Relevant tests and execution evidence:

| Guardrail | Test names | Evidence ID prefixes |
|---|---|---|
| Prompt injection | `test_mocked_provider_content_cannot_change_authorization_or_destination`, `test_provider_data_cannot_change_dated_trip_or_budget_constraints`, `test_model_prose_cannot_override_verified_trip_facts` | `35958a6c`, `9ae9b23c` |
| Repeated tool failure | `test_provider_failures_are_classified_and_only_transient_ones_retry`, `test_tool_success_resets_the_consecutive_failure_count`, `test_limit_with_empty_state_is_visible_in_terminal_trace` | `aa28552a`, `f98b61be`, `3f916dd2`, `20f81d33` |
| Unauthorized actions | `test_unknown_and_malformed_names_never_dispatch`, `test_invalid_tool_arguments_are_recorded_without_dispatch` | `f7c3ee9e`, `e4ddf0e1` |
| Execution limits | `test_configured_and_default_limits_stop_execution`, `test_limit_with_empty_state_is_visible_in_terminal_trace`, `test_default_120_second_deadline_is_shared_with_the_agent` | `1c2d38de`, `2414527f`, `8f7941ec` |

The current tools only read public information and perform local calculations. They cannot book hotels, buy tickets, make payments, or send messages. For this reason, human approval is not required for these tools.

All four required guardrail cases passed in controlled tests. These results do not prove complete protection against every possible request or attack.

### End-to-End Workflow Demonstration

| Metric | Normal one-day trip | Dated one-day trip |
|---|---:|---:|
| Execution time | 17.725 s | 19.096 s |
| Tool calls | 3 | 4 |
| Weather forecast | No date requested | Available |
| Status | completed | completed |
| Final verification | PASS | PASS |
| Evidence ID prefix | `4ac00363` | `eb393d3e` |

Both live trips ran in Stage 3 and passed their final plan checks. Stage 4 checked the saved results.

### Execution Tracing and Evaluation Evidence

The agent records safe summaries of the user goal, tool inputs, decisions, errors, retries, and final results. It also records the final status, stop reason, and execution time.

The Week 16 evaluation log contains:

- 22 mocked execution records.
- 3 failed live execution attempts.
- 2 successful live execution records.
- 27 records in total.

I checked that every record has a unique ID, valid JSON, and a consistent final status and stop reason. The log does not store raw prompts, credentials, or private model reasoning.

The evaluation evidence is available in:

- [Baseline test results](evidence/week-16-baseline-results.txt)
- [Evaluation and failure analysis](evidence/week-16-evaluation.md)
- [Week 16 execution log](evidence/week-16-executions.jsonl)

The execution log did not change during Stage 4. The Week 16 report completeness check passed during Stage 4. The full project check still found a format problem in the earlier proposal's Selected Difficulty field.

### Research Paper Presentation

I studied the research paper Capability-Grounded Agentic Planning (CGAP) by Shikha Shrestha, William Yeoh, Ning Zhang, and Yevgeniy Vorobeychik.

I prepared an eight-slide presentation in English. It explains the research problem, the CGAP method, the planning algorithm, the experiments, and the connection to my project. I also prepared speaking notes for each slide.

The authors tested three language models on four benchmarks. With gpt-oss-20b, the ToolSandbox score increased from 52.3% to 81.2% compared to the plain agent. This is an improvement of 28.9 percentage points.

Both CGAP and my agent use an LLM, tools, and result verification. CGAP uses a classical planner with PDDL. My agent uses Python rules and its own workflow. My project does not implement the full CGAP method.

- [Research paper selection](paper-selection.md)
- [Original research paper](https://arxiv.org/abs/2610.41040)
- [Research paper presentation](CGAP_Presentation.pptx)

## Problems Encountered

- All 255 baseline tests passed, but additional checks found three problems.
- Budget rounding could make the final cost higher than the user's budget.
- The trip validator accepted past dates that the weather tool rejected.
- The agent could return a partial status when it had no useful results.
- Slow network requests could delay cancellation and deadline handling.
- The execution log did not include some safe goal and argument summaries.
- Three live attempts failed because the workspace sandbox could not find the model server's network address (DNS error 11001).

Before the three main fixes, the first regression run had 8 failed checks and 5 passed checks.

## Solutions

- Used the same currency rounding rules in budget validation and cost calculation.
- Kept the independent final budget check.
- Rejected past travel dates before travel tools run.
- Kept valid current and future travel dates.
- Fixed terminal statuses so that empty results return `failed` and useful incomplete results return `partial`.
- Improved deadline checks and cancellation handling.
- Added limits for model and provider responses.
- Preserved safe summaries in execution logs.
- Added regression and guardrail tests.
- Verified the live API connection outside the sandbox without changing the endpoint, credentials, or system network settings.

After the main fixes, all 17 regression cases and 9 loopback reliability cases passed. The full final suite passed all 292 Python tests.

Some limitations still remain:

- Blocking network calls may delay a deadline or cancellation.
- The model may misunderstand some free-form requests.
- Weather forecasts are only available for a limited date range.
- Live tools need a working network and available providers.
- Execution traces use safe summaries instead of private user data.

## What I Learned

During this week, I learned how to evaluate and improve an AI agent.

I learned that passing all existing tests does not mean that a project has no problems. New regression tests can help find bugs that the old tests do not cover.

I also learned how to check execution limits, test guardrails, handle network failures, and verify live results.

The research paper helped me understand how formal planning and tool dependencies can improve AI agents.

Automated tests and execution traces help developers understand the behavior of an agent and find its problems.

## Next Week

- Review the complete AI Travel Planner Agent.
- Review automated test results and execution evidence.
- Review the project documentation.
- Practice the research paper presentation.
- Prepare the final project demonstration.
- Prepare for the final project defense.
