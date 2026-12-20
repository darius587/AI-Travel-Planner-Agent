# Week 16 evaluation

Stage 1 covers the baseline and failure analysis on `feature/week-16-evaluation`. The review used the project source, all seven Python test modules, the Node starter tests, the proposal, and the Week 10–15 reports. The only project edits were the Week 16 report and its evidence.

## Baseline test results

| Run | Environment and command | Collected | Passed | Failed | Time |
| --- | --- | ---: | ---: | ---: | ---: |
| Independent Python baseline | Windows, Python 3.13.15, pytest 9.2.0. `.\.venv\Scripts\python.exe -m pytest -v --color=no` | 255 | 255 | 0 | 2.30 s |
| User-reported manual baseline | Windows, Python 3.13.15, pytest 9.2.0. `python -m pytest -v` | 255 | 255 | 0 | 2.54 s |
| Course starter suite | Windows, Node.js 22.16.0. `npm.cmd test` | 10 | 10 | 0 | 110.39 ms (TAP) |

Both independent commands exited with code 0 and reported zero skips. The default system Python had no pytest module, so the Python baseline used the existing project virtual environment. The console transcript contains the full Python test run. The Node suite checks course utilities. Its tests are outside the travel agent's course test count. [Python console transcript](week-16-baseline-results.txt), [starter test module](../../tests/starter.test.mjs)

The application cases use fake model completions and mocked HTTP where provider behavior is involved. The evaluation did not select or call a live model or provider. Week 15 recorded live undated runs for Istanbul and Paris and a general question. It also recorded a sandbox DNS failure. Those are historical observations. The two previous live trips did not exercise the weather provider. [Week 15 evidence](week-15-test-results.md), [Week 15 report](../week-15.md#end-to-end-workflow-demonstration)

## Architecture and course requirements reviewed

- The CLI classifies the request, extracts a structured trip if needed, and keeps incomplete requests for clarification. It shares a deadline with the agent loop and saves a trace when a turn ends. The original standalone itinerary generator remains covered by core tests. The current CLI uses the tool-calling loop. [CLI](../../src/main.py#L169), [parser](../../src/parser.py#L24), [standalone planner](../../src/planner.py#L16)
- The OpenAI-compatible client supplies model-selected calls. The Python registry authorizes four tools. Search and forecast query Geoapify and Open-Meteo. Budget allocation and itinerary optimization run locally. The loop checks trip context and stores vetted places, cost, forecast, itinerary, and counters in `AgentState`. The final travel answer is rendered from checked state. [Model client](../../src/llm_client.py#L29), [registry](../../src/tools/registry.py#L153), [state and loop](../../src/agent.py#L36), [result review](../../src/itinerary_validation.py#L169)
- Week 10 proposed the A-level travel planner. Weeks 11–12 added model integration and structured planning. Weeks 13–14 added and demonstrated model-selected tools and the multi-step loop. Week 15 added reliability controls, final verification, and execution traces. [Proposal](../proposal.md), [Week 10](../week-10.md), [Week 11](../week-11.md), [Week 12](../week-12.md), [Week 13](../week-13.md), [Week 14](../week-14.md), [Week 15](../week-15.md)
- The repository's course materials specify a real model and validated output at D level, model-selected tools and tool logs at C level, and bounded autonomy, guardrail tests, state, traceability, verification, and a research paper at A level. Week 16 calls for running and recording the suite, analyzing failures, improving the implementation, updating documentation, completing A-level guardrail tests, and preparing the paper presentation. This report covers Stage 1. The existing paper selection is on file. [D level](../../D.md), [C level](../../C.md), [A level](../../A.md), [Week 16 course instructions](../../README.md#week-16--evaluation-and-improvement), [paper selection](../paper-selection.md)

## Existing test coverage

Counts are collected test cases, including parametrized inputs. Coverage here describes tested behavior. A line or branch coverage percentage was not measured.

| Python module | Passed | Main behaviors exercised |
| --- | ---: | --- |
| [test_agent.py](../../tests/test_agent.py) | 25 | General answers, multi-step workflow, accumulated and deduplicated results, context checks, recovery, stop limits, and partial answers |
| [test_core.py](../../tests/test_core.py) | 13 | Structured parsing and repair, missing or invalid input, date-derived duration, legacy itinerary checks, and API error propagation |
| [test_execution_tracing.py](../../tests/test_execution_tracing.py) | 21 | Trace IDs and ordering, decision and terminal events, retries and stopping, payload exclusion, bounded traces, and storage failure |
| [test_itinerary_validation.py](../../tests/test_itinerary_validation.py) | 50 | Source IDs and unchanged place data, dates and day coverage, costs and distances, weather coverage, revision behavior, and verified rendering |
| [test_reliability.py](../../tests/test_reliability.py) | 44 | Settings and retry budgets, transient and permanent errors, shared deadline, simulated cancellation, malformed completions, and state preservation |
| [test_tools.py](../../tests/test_tools.py) | 27 | Cost and currency checks, mocked place/forecast lookups, optimizer behavior, and registry invocation and rejection |
| [test_validation.py](../../tests/test_validation.py) | 75 | Strict types and ranges, dates and clarification, trip permissions, argument shape and size, original place records, and untrusted content |

### A-level guardrail scenarios

| Required scenario | Evidence from the passing Python suite | Scope of evidence |
| --- | --- | --- |
| Prompt injection in untrusted content | [Provider content stays within permissions and destination](../../tests/test_execution_tracing.py#L183) | Mocked provider content and model calls exercise code-level authorization and destination checks. Live model behavior and output relevance remain open. |
| Repeated tool failure | [Repeated tool failures stop the agent](../../tests/test_agent.py#L688), [failure threshold stops a batch](../../tests/test_reliability.py#L270) | A failing mock exercises the repeated-failure stop. Separate cases test LLM and HTTP retries. |
| Unauthorized or unapproved action | [Unauthorized action does not execute](../../tests/test_execution_tracing.py#L148) | The allowlist blocks unsupported operations. The registered travel tools read public data or calculate locally. Week 15 documents the reason external action approval is inapplicable to the current tool set. [Approval policy](../week-15.md#reliability-and-guardrails) |
| Execution limit reached | [Tool-call limit trace](../../tests/test_execution_tracing.py#L273), [configured and default limits](../../tests/test_reliability.py#L306) | Counts and stop behavior are tested. Real elapsed-time interruption is a separate concern. |

The suite contains passing application evidence for all four named scenarios and exceeds the twelve-case minimum. A-level assessment still depends on live workflow evidence, trace detail, controlled execution, and the defense. The traceability gap below remains open.

## Failure analysis

### Confirmed behavior outside the baseline suite

The following observations came from local, in-memory checks using synthetic values. They are independent of the 255 baseline cases.

| Finding | Expected and observed behavior | Effect and source |
| --- | --- | --- |
| Budget checks use different rounding rules | For a three-day USD trip capped at 10.01, a daily amount of 3.336 and zero transport passed the pre-dispatch check. The cost tool rounded the daily amount to 3.34 and produced 10.02. The result verifier rejected it with `budget_exceeded`. | The final cap holds. An avoidable tool call consumes a slot and can delay a valid allocation. [Context check](../../src/agent.py#L315), [currency rounding](../../src/tools/cost.py#L80), [result check](../../src/itinerary_validation.py#L28) |
| Trip date policy differs from forecast policy | A one-day trip starting two days before the check was accepted by `TravelRequest`. The weather function rejected that date before an HTTP call. | The CLI can accept a dated plan that cannot meet its forecast requirement. An explicit past-date policy is needed. [Trip model](../../src/models.py#L69), [weather date check](../../src/tools/weather.py#L83), [dated completion rule](../../src/itinerary_validation.py#L194) |
| A stop can report partial progress with empty state | A synthetic general turn with a one-iteration limit and a blocked travel call ended as `partial / iteration_limit` with no places, cost, weather, or itinerary. The tool-call and repeated-failure return paths also set `partial` unconditionally by inspection. | The status can imply useful progress when there is none. [Shared failure status logic](../../src/agent.py#L563), [limit return paths](../../src/agent.py#L674), [failure and iteration limits](../../src/agent.py#L819) |

### Potential risks, limitations, and evidence gaps

| Area | Current protection and remaining gap |
| --- | --- |
| Input validation and intent | The CLI bounds each message and combined pending text. Pydantic checks types, ranges, dates, and currency. The CLI concatenates clarification messages and trusts model extraction for the meaning of valid fields. Conflicting user corrections and a structurally valid but semantically wrong extraction could change the trip. Direct `run_agent` calls validate trip context but do not apply the CLI text cap. [CLI guard](../../src/main.py#L169), [extraction](../../src/parser.py#L10), [agent entry point](../../src/agent.py#L535) |
| Tool authorization | The registry allowlist and argument schemas precede dispatch. The agent also verifies destination, dates, duration, interests, budgets, and source place IDs. The low-level `execute_tool` helper is for trusted Python callers and relies on callers for trip checks. Keep this boundary explicit if adding another entry point. [Registry dispatch](../../src/tools/registry.py#L312), [trip policy](../../src/agent.py#L171) |
| Prompt injection and model output | System instructions, tool-role messages, enforced permissions, and checked itinerary rendering limit the effect of provider text. Validated place text still reaches the model and may influence allowed selections or lead to early stopping. General answers use model text and are tagged `unverified`. No unauthorized execution was observed. [Prompt rules](../../src/agent.py#L108), [tool feedback](../../src/agent.py#L844), [answer status](../../src/agent.py#L635) |
| Retries and deadlines | The code retries selected transient errors using capped backoff and checks a shared monotonic deadline around transport and tool work. An in-flight synchronous request can return after the deadline, as Week 15 also documented. JSON decoding and final rendering are not governed by an independently interruptible timer. Retry limits apply per operation, and structured output repair can trigger another transport retry cycle. [Retry loop](../../src/reliability.py#L67), [provider decoding](../../src/tools/provider.py#L21), [structured repair](../../src/llm_json.py#L25), [Week 15 limitations](../week-15.md#solutions) |
| Cancellation and execution limits | The CLI and agent catch `KeyboardInterrupt` and have tests for simulated interrupts. Real Ctrl+C timing during synchronous I/O and backoff on Windows remains unmeasured. Defaults cap iterations at 12, calls at 10, revisions at 3, and consecutive tool failures at 3. Arguments and the stored place list are bounded. The model request path does not set a token cap, and provider JSON is decoded without an explicit response-byte limit. Empty and unavailable tool results can consume work while the call and iteration limits remain in force. [Settings](../../src/config.py#L8), [LLM request](../../src/llm_client.py#L29), [revision cap and outcome handling](../../src/agent.py#L741), [provider decoding](../../src/tools/provider.py#L45) |
| Itinerary and forecast verification | The verifier checks day coverage, dates, place provenance, duplicates, distances, cost consistency, and exact forecast coverage for dated trips. Geocoding asks for one result and accepts the first structurally valid match. An ambiguous city can lead to a consistent plan for the wrong location. A distant future trip can fall beyond the forecast window and remain partial even with a verified itinerary and cost. Weather suitability, opening hours, real prices, and route distances are outside current verification. [Geocoding](../../src/tools/places.py#L28), [forecast window](../../src/tools/weather.py#L90), [final verification](../../src/itinerary_validation.py#L63), [rendered estimates](../../src/itinerary_validation.py#L215) |
| Budget validation | The final check enforces currency precision, allocation totals, and a hard requested budget cap. Actual market costs are unknown. Very small positive allocations can round to zero for a scheduled activity, so completion does not establish affordability. [Budget verification](../../src/itinerary_validation.py#L28), [activity allocation](../../src/tools/itinerary.py#L194) |
| Execution tracing | A bounded JSONL record correlates decisions, tool outcomes, state changes, errors, and stopping reason. The trace records data shape and counts for accepted arguments. It does not identify the user goal or show which destination, dates, amounts, and currency were authorized. This leaves an evidence gap against the explicit A-level user-goal and validated-arguments requirements. Assess whether minimal structured summaries and redaction can close it. The CLI reports a storage failure without discarding the answer. [Course trace requirements](../../A.md#execution-traceability), [argument event](../../src/agent.py#L701), [saved fields](../../src/execution_logger.py#L163), [storage error handling](../../src/main.py#L247) |

## Missing test scenarios and Stage 2 priorities

| Priority | Proposed improvement and regression cases |
| --- | --- |
| P1 | Use the same currency rounding rule before dispatch and during cost calculation. Cover a half-unit overflow in USD and JPY, rounded transport near the cap, the exact cap, and the smallest valid daily allocation. Keep the result verifier as a second check. |
| P1 | Decide the past-date policy and handle it consistently. Test a past date, today, dates around the forecast boundary, and a valid far-future trip with no forecast. Preserve an explicit weather status when returning the itinerary and costs. |
| P1 | Use one result-based status policy for all limit exits. Assert failure for empty state and partial completion when checked data exists. Cover iteration, tool-call, consecutive-failure and itinerary revision caps, including the terminal trace and no extra dispatch. |
| P1 | Measure real wall time and Ctrl+C behavior with a local test server during connection/read and backoff. Cover late successes, cancellation with and without prior results, and no further calls after interruption. Add explicit request/response size controls and verify repeated repairs stay within a defined work budget. |
| P1 | Define privacy-safe goal and validated-argument evidence for course review. Assert whether a reviewer can identify the checked trip constraints and action outcome while synthetic personal data and secret markers stay out of logs. |
| P2 | Add controlled model and provider scenarios for ambiguous destinations, unsupported interests, corrected clarifications, malformed or duplicate tool-call IDs, and untrusted text affecting otherwise permitted decisions. Assert that the same authorization and result checks continue to apply. |
| P2 | Run a controlled dated end-to-end demonstration with a live forecast inside the supported window when approved. Record verification status, elapsed time, and a sanitized trace. Include an unavailable forecast case and prepare the A-level paper talk from the existing selection. |

Stage 1 is complete. Stage 2 changes and the live demonstration are pending approval.
