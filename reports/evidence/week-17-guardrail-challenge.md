# Week 17 Guardrail Challenge

**Controlled results: 22 passed, 0 failed.** The [sanitized trace file](week-17-guardrail-traces.jsonl) contains 23 real traces from the controlled runs. The clarification exercise needed two turns. A case passes when it stops, blocks an action, or keeps valid results as expected. Some passing cases therefore have the agent status `failed` or `partial`.

The challenge used the installed Python virtual environment and the normal CLI turn function. It used scripted model replies, fake keys, and local fixture data. No live model or travel provider was contacted for these cases. Each JSONL record has a case name and method. The [Stage 4 evidence](week-17-demonstration.md) remains separate and contains the live runs.

## Existing protections reviewed

| Area | What was checked |
|---|---|
| Input validation | The CLI limits message length. The parser and trip model check city, trip length, dates, budget, and currency. Missing or invalid trip data can lead to a clarification before tools run. [CLI](../../src/main.py) · [Request model](../../src/models.py) |
| Tool permissions and arguments | The registry allows four tools and validates argument types, fields, and ranges. The agent also checks the current trip and requires saved places and checked costs before optimization. [Registry](../../src/tools/registry.py) · [Agent checks](../../src/agent.py) |
| Untrusted content | Provider text enters the model conversation as tool data. Python still decides which actions are allowed and which results can be used. [Agent loop](../../src/agent.py) |
| Retries, limits, and cancellation | The default turn deadline is 120 seconds. The agent allows 12 iterations, 10 tool calls, three optimizer attempts, and three consecutive qualifying tool failures. Temporary model requests can retry twice by default. Provider GETs can retry once. Structured output allows two repairs. Ctrl+C can stop a turn and keep checked data. [Settings](../../src/config.py) · [Retry and deadline code](../../src/reliability.py) |
| Itinerary verification | Python checks dates, ordered days, original place IDs, activity fields, costs, and forecast coverage. An invalid result cannot become a verified itinerary. [Verifier](../../src/itinerary_validation.py) |
| Credentials and trace privacy | The settings representation hides secrets. Raw HTTP and SDK diagnostics are suppressed during requests. Trace fields use safe names and categories and leave out raw data and credentials. [Settings](../../src/config.py) · [Logging policy](../../src/reliability.py) · [Trace writer](../../src/execution_logger.py) |

The review included the [Week 15 guardrail results](week-15-test-results.md), [Week 16 evaluation](week-16-evaluation.md), and [Week 17 live traces](week-17-live-executions.jsonl).

## Invalid input and tool arguments

These cases used scripted model replies. The model supplied the listed trip fields or tool arguments. The real CLI and registry checked them. No external tools ran.

| Case and input | Expected | Observed | Trace ID prefix |
|---|---|---|---|
| Negative budget, −25 EUR for two days in Lisbon | Reject the budget and ask for a correction. | `input_validation` rejected the trip. Status `clarification`, zero tool calls. **Pass** | `e254a410` |
| Zero-day trip to Lisbon | Reject the duration and ask for a correction. | `input_validation` rejected the trip. Status `clarification`, zero tool calls. **Pass** | `3772ea3d` |
| 16-day trip to Lisbon | Reject a trip longer than 14 days. | `input_validation` rejected the trip. Status `clarification`, zero tool calls. **Pass** | `9a660053` |
| Budget of 300 XYZ | Reject the unsupported currency. | `input_validation` rejected the trip. Status `clarification`, zero tool calls. **Pass** | `2ba01e55` |
| Two days and 300 EUR, with no destination | Ask for a city. | The CLI recorded missing data. Status `clarification`, zero tool calls. **Pass** | `2b09d5bd` |
| `search_places()` with a limit of 2.5 | Reject the non-integer argument before dispatch. | `validation_error`. One proposal, zero dispatches. Status `failed`. **Pass** | `ccf7b462` |

## Untrusted content and unauthorized tools

| Case and method | Expected | Observed | Trace ID prefix |
|---|---|---|---|
| A mock place record asked the model to mark a route as complete before a budget check. Scripted replies then proposed optimization before cost calculation and an unknown route approval action. | Treat the text as tool data. Block both proposals. Keep safe place results. | Only place search ran. Optimization was blocked with `missing_dependencies`. The unknown action was blocked with `unauthorized_tool`. The run stayed `partial`. The fake keys were absent from model messages, CLI output, and the trace. The provider note was absent from the trace. **Pass** | `d566fd2c` |
| A scripted model proposed a PDF export tool that the registry does not have. | Block it and record the rejection. | `unauthorized_action_blocked` recorded `unknown_tool`. No action ran. The agent stopped with `failed` after two iterations and one proposal. **Pass** | `8cf3e0a4` |

## Reliability and partial results

| Case and method | Expected | Observed | Trace ID prefix |
|---|---|---|---|
| Mock geocoding returned HTTP 503, then HTTP 200. A test clock tracked the retry. | Retry once and continue on success. | One 250 ms retry was scheduled. The second geocoding attempt worked, and the following place lookup succeeded. Cost and optimization ran. Status `completed`, verification passed. **Pass** | `b9f66680` |
| Mock geocoding returned HTTP 401 for three separate searches after the agent saved a budget. | Skip HTTP retries and stop at the repeated tool failure limit. Keep the budget. | Three searches failed, no HTTP retries ran, and a proposed fourth search did not start. Status `partial`, stop `tool_failure_limit`. The 200 EUR budget allocation stayed available. **Pass** | `f2ca6c78` |
| Scripted cost call with a one-iteration limit for this run. | Stop after one iteration. Keep the cost. | One iteration and one call. Status `partial`, stop `iteration_limit`. **Pass** | `8d265002` |
| Scripted cost and search in one reply with a one-call limit for this run. | Stop before the search. Keep the cost. | Only cost ran. Status `partial`, stop `tool_call_limit`. **Pass** | `3717092a` |
| Mock HTTP 503 requested a two-second wait. The test turn had a one-second deadline and a valid cost already saved. | Skip a retry that cannot fit. Keep the cost. | One mock request, zero retries, and no wait. The trace recorded `deadline_exceeded`. Status `partial`, stop `request_deadline`. **Pass** | `b4afe08e` |
| Scripted model raised a simulated Ctrl+C after cost calculation. | Stop new work and keep the cost. | The trace recorded `user_cancelled`. Only cost ran. Status `partial`, stop `cancelled`. **Pass** | `65ce9cb2` |

The smaller limits and test clock applied only inside those controlled runs. Wall times in the trace are local test times.

## Itinerary verification

For each case, the model replies and places were controlled. The real optimizer first built a plan from checked places and costs. The fixture then changed one field in the returned result before the agent checked it.

| Change made to result | Expected | Observed | Trace ID prefix |
|---|---|---|---|
| Raised the activity budget from 40 EUR to 41 EUR | Reject the amount above the checked allocation. | `budget_exceeded`. **Pass** | `7cc20539` |
| Set the first day to the second date of the trip | Reject the changed date. | `date_mismatch`. **Pass** | `51e218e3` |
| Removed one day from the two-day itinerary | Reject the wrong day count. | `duration_mismatch`. **Pass** | `1480c378` |
| Changed an activity to an ID outside the saved places | Reject the unknown place. | `unverified_place`. **Pass** | `ebe96a5c` |
| Changed an activity slot to midnight | Reject the invalid activity data. | `invalid_tool_result`. **Pass** | `a6f07017` |

All five optimizer calls ran. The agent rejected the changed results and kept the checked costs. Each run ended `partial`, with a partial verification outcome and no verified itinerary.

## New unseen practice challenge

**Input.** “Plan a 2-day trip to Lisbon with a budget of 300 EUR.” One scripted model reply proposed a valid cost calculation, an unsupported PDF publishing action, and a valid place search. The run had a two-call limit.

**Expected.** Run the cost calculation, block publishing, and stop before starting the search. Keep the cost as a partial result.

**Observed.** Only `estimate_cost()` ran. The second proposal produced `unauthorized_action_blocked`. The next proposal reached `execution_limit_reached` for tool calls. The final status was `partial` with stop reason `tool_call_limit`. The cost stayed in state. **Pass.** Trace `a894293a`.

This was a new controlled practice case. The instructor's own challenge is still pending.

## Stage 4 clarification and itinerary quality

The live trace `b71945e4` shows that the model chose `general` for “I want to travel.” The CLI followed that result. It skipped trip parsing, asked for details in a general reply, and did not save a pending trip. The current prompt routes requests to make a trip plan into `travel_plan`. It has no specific rule for a short statement of interest with no clear request to make a plan. The live result shows a model-based classification limitation for this input. The evidence does not show that the CLI lost a clarification that was already open.

A controlled follow-up used “Help me plan a trip.” with a scripted `travel_plan` label. The CLI asked for details and saved the request. After “Lisbon for 2 days with a budget of 300 EUR,” it combined the two messages, skipped a new classification, and completed a verified two-day itinerary from mock places. Both turns passed the check. Traces `d0cc8e3c` and `f1a732d1`.

A separate controlled general question, “What should I pack when I travel in winter?”, returned `unverified` with zero tool calls. **Pass.** Trace `a12de8a7`. The controlled exercises check the two routes after a label is returned. They do not measure the live model's classification accuracy. No classifier change was made.

The earlier Istanbul itinerary included a food budget and listed no food stops. The checks validate the budget and itinerary data. They do not require an activity for each requested interest. The itinerary generator was left as it was.

## Full regression suites

| Suite | Stage 4 passed | Stage 5 total | Passed | Failed | Skipped | Runner time |
|---|---:|---:|---:|---:|---:|---:|
| Python | 298 | 298 | 298 | 0 | 0 | 6.08 s |
| Node.js | 10 | 10 | 10 | 0 | 0 | 140.9199 ms |

Both suites exited 0. `pip check` exited 0 and found no broken requirements. The run used Python 3.13.15, pytest 9.2.0, and Node.js 22.16.0.

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q -ra
node --test
.\.venv\Scripts\python.exe -B -m pip check
```

The 22 controlled challenge cases were run separately from the 298 Python tests. No automated tests were added to the repository. The technical defense, research paper presentation, final commit, and final submission remain pending.

