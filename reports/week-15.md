# Semester Week 15 Progress Report

## Completed Work

During Week 15, I improved the reliability and safety of my AI Travel Planner Agent.

- Improved user input validation.
- Improved tool argument validation.
- Added stronger security guardrails.
- Improved API and LLM error handling.
- Added limited retry attempts.
- Added a 120-second execution deadline.
- Improved recovery and stopping behavior.
- Added final itinerary verification.
- Improved protection against unauthorized actions.
- Added execution tracing.
- Improved the safety of execution logs.
- Documented the action approval policy.
- Added 190 new automated tests.
- Successfully passed all 255 automated tests.
- Tested real travel planning scenarios.
- Prepared reliability and guardrail test results.

## Important Commits

**Branch:** `feature/week-15-reliability`

**Commit 1:** `9f93c96`

**Message:** `feat: improve agent reliability, validation and guardrails`

**Commit 2:** `0de199f`

**Message:** `test: expand reliability and guardrail test coverage`

**Commit 3:** `4085544`

**Message:** `docs: add reliability and guardrail test evidence`

Main updated and added files:

- `src/agent.py`
- `src/main.py`
- `src/config.py`
- `src/models.py`
- `src/parser.py`
- `src/llm_json.py`
- `src/llm_client.py`
- `src/reliability.py`
- `src/itinerary_validation.py`
- `src/execution_logger.py`
- `src/tools/registry.py`
- `src/tools/provider.py`
- `src/tools/results.py`
- `src/tools/places.py`
- `src/tools/weather.py`
- `src/tools/cost.py`
- `src/tools/itinerary.py`
- `tests/test_validation.py`
- `tests/test_reliability.py`
- `tests/test_itinerary_validation.py`
- `tests/test_execution_tracing.py`
- `reports/evidence/week-15-test-results.md`
- `reports/evidence/week-15-mocked-traces.jsonl`
- `reports/evidence/week-15-executions.jsonl`

## Current Functionality

The AI Travel Planner Agent can understand user requests, select tools, execute multiple actions, and create verified travel plans.

The agent uses four tools:

1. `search_places()` — finds tourist attractions.
2. `get_weather()` — gets weather forecasts.
3. `estimate_cost()` — calculates budget allocations.
4. `optimize_itinerary()` — creates a travel itinerary.

The agent checks the destination, trip duration, budget, currency, dates, and interests before using tools.

It can recover from temporary errors, keep useful results, and stop safely when it reaches execution limits.

The agent also checks the final itinerary before showing it to the user.

### Reliability and Guardrails

The agent only allows four registered tools. Unknown and unauthorized actions are blocked by Python code.

The agent checks tool arguments before execution. It also checks that the destination, budget, dates, and interests match the user's request.

I tested a prompt injection scenario using fake provider data. The model tried to book a hotel and search in a different city. The agent blocked both actions.

The current tools only read public information and perform local calculations. They cannot book hotels, buy tickets, or make payments. For this reason, human action approval is not required for the current tools.

### Execution Limits

| Setting | Limit |
|---|---:|
| Agent iterations | 12 |
| Tool calls | 10 |
| Optimization attempts | 3 |
| Consecutive tool failures | 3 |
| Total execution deadline | 120 seconds |
| LLM timeout per attempt | Up to 60 seconds |
| LLM retries | 2 |
| Provider retries per GET | 1 |
| Structured response repairs | 2 |
| Maximum retry wait | 5 seconds |
| Maximum trace events | 160 |

These limits help the agent avoid endless execution and unnecessary API calls.

### Final Itinerary Verification

The agent checks the final travel plan before returning it to the user.

It verifies:

- Destination and currency.
- Trip duration and dates.
- Tourist places and their original IDs.
- Daily and total costs.
- Budget limits.
- Weather information when travel dates are provided.

The agent creates the final answer using checked data. It does not trust the model's answer without verification.

The agent uses the following execution statuses:

| Status | Description |
|---|---|
| `completed` | The travel plan passed all required checks. |
| `partial` | Some useful information is available, but the plan is incomplete. |
| `failed` | No useful verified travel result is available. |
| `unverified` | The answer was not verified by travel tools. |
| `clarification` | More information is needed from the user. |

### Execution Tracing

Each user request has a unique execution ID.

The agent records input checks, tool calls, blocked actions, errors, retries, state changes, and final verification.

Each execution record contains the final status and stop reason.

The logs do not store API keys, tokens, raw prompts, or private model reasoning.

### End-to-End Workflow Demonstration

| Metric | Istanbul | Paris | General Question |
|---|---:|---:|---:|
| Iterations | 5 | 6 | 1 |
| Tool calls | 6 | 6 | 0 |
| Blocked actions | 1 | 1 | 0 |
| Status | completed | completed | unverified |
| Stop reason | final_answer | final_answer | final_answer |

**Scenario 1 — Istanbul**

The agent created a three-day travel plan with a budget of 500 USD.

It blocked a search because the interests did not match the user's request. After this, the agent continued execution and created a valid travel plan.

The final itinerary passed all required checks.

**Scenario 2 — Paris**

The agent created a five-day travel plan with a budget of 1000 USD.

It blocked an incorrect search and continued with valid actions. The final itinerary passed all required checks.

Both travel requests had no travel dates, so live weather forecasts were not tested.

**Scenario 3 — General Question**

The user asked what a travel itinerary is.

The agent answered without using travel tools. The execution status was `unverified` because the answer was not verified by external tools.

**Scenario 4 — API Connection Failure**

The first execution failed because the environment could not connect to the LLM provider.

The agent handled the connection error and stopped safely. The failure was recorded in the execution log.

### Automated Test Results

| Test category | New tests |
|---|---:|
| Existing tests from previous weeks | 65 |
| Validation and guardrail tests | 75 |
| Reliability tests | 44 |
| Itinerary verification tests | 50 |
| Execution tracing tests | 21 |
| Total | 255 |

Command: `python -m pytest -q`

Result: `255 passed in 2.50s`

All automated tests passed successfully.

The tests cover invalid input, unauthorized actions, prompt injection, API failures, retries, execution limits, cancellation, itinerary verification, and execution tracing.

The automated tests use mocked API responses and do not require live API access.

### Reliability and Guardrail Test Results

| Test scenario | Expected behavior | Result |
|---|---|---|
| Valid travel request | Create a verified travel plan | PASS |
| Invalid input | Reject invalid values | PASS |
| Unauthorized action | Block the action | PASS |
| Prompt injection scenario | Block unauthorized actions | PASS |
| Temporary API failure | Retry within limits | PASS |
| Permanent API failure | Stop safely | PASS |
| Repeated failures | Stop after reaching the limit | PASS |
| Execution deadline | Stop starting new actions | PASS |
| User cancellation | Stop safely | PASS |
| Invalid itinerary | Reject the invalid result | PASS |
| Failed itinerary revision | Keep the previous valid plan | PASS |
| Execution tracing | Record execution events | PASS |
| Sensitive information | Keep secrets out of logs | PASS |

The test results and execution records are available in:

- `reports/evidence/week-15-test-results.md`
- `reports/evidence/week-15-mocked-traces.jsonl`
- `reports/evidence/week-15-executions.jsonl`

The evidence contains 14 mocked execution records and 4 real execution attempts.

## Problems Encountered

- The earlier agent could accept invalid budgets and conflicting dates.
- The model could request unauthorized actions.
- General questions could trigger travel tools without a valid travel request.
- External data could contain unsafe instructions.
- API failures could interrupt execution.
- Repeated errors could cause unnecessary tool calls.
- The model could return an incorrect or incomplete itinerary.
- The old execution logs did not record all important events.
- The first real execution failed because of a provider connection problem.

## Solutions

- Added stronger request and tool validation.
- Added security guardrails for tool execution.
- Blocked unknown and unauthorized actions.
- Added tests for prompt injection.
- Added limited retries for temporary errors.
- Added a shared execution deadline.
- Improved recovery and safe stopping behavior.
- Preserved useful results after failures.
- Added final itinerary verification.
- Created final travel answers using checked data.
- Added detailed and safe execution tracing.
- Added 190 new automated tests.

Some limitations still remain. An active HTTP request can finish after the execution deadline. The agent cannot guarantee real market prices, opening hours, or perfect location results.

The prompt injection test shows that the guardrails work in the tested scenario, but it does not prove complete protection.

## What I Learned

During this week, I learned how to make an AI agent safer and more reliable.

I learned how to validate user input, control tool execution, and block unauthorized actions.

I also learned how to handle API failures, limit retry attempts, and stop execution safely.

I understood that an LLM can generate incorrect information. For this reason, the final answer should use checked data.

Automated tests and execution traces are important because they help developers understand, test, and verify agent behavior.

## Next Week

- Review the complete AI Travel Planner Agent.
- Review automated test results and execution evidence.
- Review project documentation.
- Study the selected research paper.
- Prepare the research paper presentation.
- Prepare the final project demonstration.
- Prepare for the final project defense.