# Final Report

**AI Travel Planner Agent · CSS 4007 Artificial Intelligence · Zhuzbai Damir**

## Fork URL and Final Commit Hash

| Item | Information |
|---|---|
| Project name | AI Travel Planner Agent |
| Final repository URL | https://github.com/darius587/AI-Travel-Planner-Agent |
| Selected difficulty | A — Advanced |
| Development branch | `feature/week-17-final` |
| Final submission branch | `main` |
| Final commit hash | Pending final commit and merge |
| Week 17 starting commit | `6477323` |

### Important Week 17 Commits

| Commit hash | Commit message |
|---|---|
| `3c57e59` | fix: improve credential protection and agent reliability |
| `5f50509` | docs: finalize README and course requirements |
| `8a2798a` | docs: add week 17 evaluation and demonstration evidence |

The final source code, documentation, automated test results, and demonstration evidence are ready for submission.

The final commit hash will be recorded separately after the final reports are committed and the branch is merged into main.

## Demonstrated Level and Functionality

**Selected level: A — Advanced.**

My AI Travel Planner Agent supports autonomous tool selection, state management, multi-step execution, error handling, guardrails, and final result verification.

Automated tests and live execution evidence from Weeks 16 and 17 show these features.

The instructor's final level decision and technical defense are pending.

Travel planning takes time because users need to check tourist places, weather, budgets, and schedules.

My project combines these tasks in one AI agent.

The agent uses a Python command-line interface (CLI). It accepts travel requests for one city and creates travel plans from 1 to 14 days.

The agent can ask for missing information, select tools, calculate budget allocations, and create a checked day-by-day itinerary.

It can also answer general questions.

### Development from Week 10 to Week 17

| Week | Completed work |
|---|---|
| [Week 10](week-10.md) | Selected Level A and planned the travel agent, tools, and evaluation. |
| [Week 11](week-11.md) | Set up the Python project and connected the CLI to an LLM through OpenRouter. |
| [Week 12](week-12.md) | Added structured JSON output, request validation, clarification, and core tests. |
| [Week 13](week-13.md) | Integrated four tools, a tool registry, agent state, and execution logs. |
| [Week 14](week-14.md) | Improved the autonomous workflow, execution limits, and partial results. Selected the CGAP research paper. |
| [Week 15](week-15.md) | Improved guardrails, retries, deadlines, itinerary verification, and execution tracing. |
| [Week 16](week-16.md) | Evaluated the project, fixed problems, added regression tests, tested live requests, and prepared the research paper presentation. |
| [Week 17](week-17.md) | Improved credential protection, added six security tests, completed the documentation, tested live requests, and completed 22 controlled guardrail challenge cases. |

## Setup and Execution

The project uses Python and an OpenAI-compatible language model API.

The complete installation guide is available in the [project README](../README.md#installation-and-setup).

### Requirements

- Python.
- Python virtual environment.
- Project dependencies.
- LLM API key.
- Geoapify API key.
- Internet connection for live requests.

The project uses a local `.env` file for API configuration.

The real `.env` file is ignored by Git. The `.env.example` file provides an example configuration without real credentials.

### Installation

Create a virtual environment:

```powershell
python -m venv .venv
```

Activate the virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install project dependencies:

```powershell
python -m pip install -r requirements.txt
```

Configure the local `.env` file using `.env.example`.

### Run the Project

Start the CLI from the project root:

```powershell
.\.venv\Scripts\python.exe src\main.py
```

Example request:

> Plan a 3-day trip to Istanbul for 500 USD. I like historical places and local food.

The agent processes the request, selects tools, saves tool results, and creates a travel plan.

For a dated travel request, the travel dates should be inside the available weather forecast window.

More examples are available in the [final demonstration guide](../README.md#final-demonstration).

The local live demonstrations are complete. The final demonstration to the instructor is pending.

## Architecture and Decisions

The project uses a Python agent architecture with an LLM, structured output, tools, state management, validation, and execution tracing.

The CLI first classifies the user's request as a travel request or a general question.

For a travel request, the LLM extracts structured information. Pydantic and Python check the information before tool execution.

If required information is missing, the CLI can ask the user for more details.

The agent provides four tool definitions to the LLM. The model selects the next tool based on the user's goal and available state.

Python checks every proposed tool call before execution.

The agent uses an explicit Python loop and `AgentState` to manage the workflow.

The model can change its next action after receiving new information or an error.

### Main Project Components

| Component | Responsibility |
|---|---|
| `src/main.py` | CLI, user interaction, request classification, and clarification. |
| `src/parser.py` | Structured travel request parsing and validation. |
| `src/models.py` | Travel request models and validation rules. |
| `src/agent.py` | Autonomous agent loop, state management, and tool execution. |
| `src/tools/registry.py` | Tool registration, argument validation, and authorization. |
| `src/llm_client.py` | Communication with the language model. |
| `src/llm_json.py` | Structured model output and JSON repair. |
| `src/reliability.py` | Retries, deadlines, and cancellation handling. |
| `src/itinerary_validation.py` | Final itinerary verification. |
| `src/execution_logger.py` | Safe execution tracing. |

### Autonomous Workflow

The agent follows these main steps:

1. Receives the user's request.
2. Classifies the request.
3. Extracts travel information.
4. Validates the travel request.
5. Asks for missing information when needed.
6. Creates the agent state.
7. Uses the LLM to select a tool.
8. Checks and executes the selected tool.
9. Saves the tool result in the agent state.
10. Selects the next action.
11. Creates and verifies the final itinerary.
12. Returns the result and saves a safe execution trace.

The tool order is not always fixed. The model selects tools based on the user's request, available information, and previous tool results.

The complete architecture diagram is available in the [project README](../README.md#architecture-and-autonomous-workflow).

### Main Design Decisions

- Used Python for the agent implementation.
- Used a CLI as the final project interface.
- Used an LLM for request understanding and tool selection.
- Used structured JSON for model responses.
- Used Python validation before tool execution.
- Used state management for multi-step tasks.
- Added execution limits to prevent unlimited execution.
- Added independent itinerary verification.
- Used safe execution traces to record agent behavior.
- Protected credentials and private information.

## Evaluation Results and Limitations

### Final Automated Test Results

| Test suite | Total | Passed | Failed | Skipped | Time |
|---|---:|---:|---:|---:|---:|
| Python travel agent | 298 | 298 | 0 | 0 | 5.72 s |
| Node.js course tests | 10 | 10 | 0 | 0 | 92.33 ms |
| Total | 308 | 308 | 0 | 0 | — |

Commands:

```powershell
python -m pytest -q
npm test
python -m pip check
```

Final Python result:

`298 passed in 5.72s`

All 10 Node.js tests also passed.

The dependency check returned:

`No broken requirements found.`

The final automated test runs had zero failed tests and zero skipped tests.

The proposal validator, Week 17 report validator, and repository validator also passed during the documentation stage.

### Test Progress

| Week | Python tests passed |
|---|---:|
| Week 14 | 65 |
| Week 15 | 255 |
| Week 16 | 292 |
| Week 17 | 298 |

During Week 17, I added six new security regression tests.

The project has 233 more Python tests than it had at the end of Week 14.

The Python tests use mocked providers, test inputs, and local HTTP tests. The Node.js tests check course utilities.

I also completed 22 controlled guardrail challenge cases. All 22 cases passed.

The controlled guardrail challenge cases and live demonstrations are separate from the 308 automated tests.

### Week 17 Live Demonstration

I tested the final agent using three live CLI requests.

| Request | Final status | Verification | Iterations | Proposed tools / executed tools | Time |
|---|---|---|---:|---:|---:|
| Istanbul, 3 days | `completed` | PASS | 6 | 6 / 5 | 27.510 s |
| Paris, 21–25 December 2026 | `completed` | PASS | 4 | 4 / 4 | 32.647 s |
| I want to travel. | `unverified` | Skipped | 1 | 0 / 0 | 3.965 s |

#### Demonstration 1 — Istanbul

The user requested a three-day trip to Istanbul with a budget of 500 USD.

The agent searched for tourist places, calculated the budget, and created an itinerary.

One proposed search was blocked because its interests did not match the user's request.

The agent continued with a valid search.

The final itinerary contained nine stops and an allocated budget of 499.99 USD.

The itinerary passed final verification.

However, the plan did not include a food stop even though the user requested local food.

#### Demonstration 2 — Paris

The user requested a five-day trip to Paris from 21 to 25 December 2026 with a budget of 1,000 USD.

The agent selected and executed all four tools:

1. `search_places()`
2. `get_weather()`
3. `estimate_cost()`
4. `optimize_itinerary()`

The agent received weather forecasts for all five dates.

The final itinerary contained ten stops and an allocated budget of 1,000 USD.

The itinerary passed final verification.

#### Demonstration 3 — Missing Information

The user entered: "I want to travel."

The agent asked the user for more travel information.

It did not execute any travel tools.

However, the model classified the request as a general question. The CLI did not enter its formal clarification state.

This result shows a limitation of model-based request classification.

In a separate controlled test, the CLI correctly classified a travel request, asked for missing information, saved the first message, and used the next reply to complete a verified trip.

### Evaluation Evidence

- [Week 16 evaluation](evidence/week-16-evaluation.md)
- [Week 17 automated test results](evidence/week-17-test-results.md)
- [Week 17 live demonstration](evidence/week-17-demonstration.md)
- [Week 17 live execution traces](evidence/week-17-live-executions.jsonl)
- [Week 17 guardrail challenge](evidence/week-17-guardrail-challenge.md)
- [Week 17 guardrail execution traces](evidence/week-17-guardrail-traces.jsonl)

### Project Limitations

Some limitations still remain:

- Live tools need an internet connection and available API providers.
- The model may misunderstand some free-form requests.
- Blocking network requests may delay cancellation or deadline handling.
- Weather forecasts are available for a limited 16-day period.
- Unclear city names may produce incorrect place matches.
- Budget allocations are estimates, not confirmed travel prices.
- Distances are straight-line estimates, not real road distances.
- The agent does not check opening hours or actual route times.
- Itinerary verification does not require a stop for every user interest.
- The agent supports travel planning for one city per request.

The project is designed for travel planning. It does not make real reservations, payments, or purchases.

## Tool Selection Evidence (C/A)

The AI Travel Planner Agent uses four tools.

| Tool | Description |
|---|---|
| `search_places()` | Finds tourist places using the city and user interests. Returns place IDs, names, and locations. |
| `get_weather()` | Gets daily weather forecasts using the city and travel dates. |
| `estimate_cost()` | Calculates budget allocations based on the trip duration, budget, transport, and currency. |
| `optimize_itinerary()` | Creates a day-by-day itinerary using saved places, user interests, and the activity budget. |

The agent uses Geoapify to search for places and Open-Meteo to get weather forecasts.

The cost and itinerary tools perform local calculations.

The model selects tools based on the user's goal and available information.

For example, a request without travel dates does not need the weather tool.

A dated travel request can use all four tools.

### Week 16 Tool Selection Evidence

| Execution ID prefix | Tools executed | Time | Status |
|---|---:|---:|---|
| `4ac00363` | 3 | 17.725 s | `completed` |
| `eb393d3e` | 4 | 19.096 s | `completed` |

Both live executions passed final itinerary verification.

The first request did not include travel dates, so the agent did not need the weather tool.

The second request included dates, so the agent selected all four tools.

These results are available in the [Week 16 execution log](evidence/week-16-executions.jsonl).

### Week 17 Tool Selection Evidence

During the Istanbul demonstration, the agent executed:

- Three successful place searches.
- One cost calculation.
- One itinerary optimization.

An additional place search was blocked before execution because its interests did not match the validated travel request.

During the Paris demonstration, the agent selected:

1. Place search.
2. Weather forecast.
3. Cost estimation.
4. Itinerary optimization.

All four tool calls were successful.

These demonstrations show that the model can select tools, use previous results, and continue a multi-step workflow.

The current execution evidence is available in the [Week 17 live traces](evidence/week-17-live-executions.jsonl).

## State, Multi-step Trace, and Guardrails (A)

### Agent State

The project uses `AgentState` to store information during execution.

The state contains:

- Validated travel request.
- Saved tourist places.
- Weather information.
- Budget allocations.
- Itinerary information.
- Iteration counter.
- Tool call counter.
- Error and failure information.
- Execution status.

The agent uses saved tool results to select its next action.

For example, the itinerary optimizer uses places and budget information from previous tool calls.

The agent can keep useful checked information when a later step fails.

### Reliability and Execution Limits

| Setting | Limit |
|---|---:|
| Agent iterations | 12 |
| Tool calls | 10 |
| Shared execution deadline | 120 seconds |
| Consecutive qualifying tool failures | 3 |
| Itinerary optimizer attempts | 3 |
| Model request retries | 2 |
| Provider GET retries | 1 |
| Structured response repairs | 2 |
| Model output | 2,048 tokens |
| Model response size | 512 KiB |
| Provider response size | 1 MiB |

The agent uses limited retries for selected temporary errors.

It stops when an execution limit or deadline is reached.

It also stops starting new work after cancellation.

These limits help prevent unlimited execution and unnecessary API requests.

### Tool Authorization

The agent can execute only registered tools.

Python checks tool names and arguments before execution.

The agent also checks that tool arguments match the validated travel request.

The four available tools only read public information or perform local calculations.

They cannot:

- Book hotels.
- Buy tickets.
- Make payments.
- Send messages.
- Execute unknown external actions.

Human approval is not required for the current read-only tools and local calculations.

Unauthorized actions are blocked before execution.

### Final Itinerary Verification

The final verifier checks:

- Travel dates.
- Number of travel days.
- Day coverage.
- Source place IDs.
- Duplicate places.
- Currency.
- Budget totals.
- Weather coverage for dated trips.

The verifier checks the result independently from the model's final answer.

### Final Execution Status

| Status | Description |
|---|---|
| `completed` | The travel plan passed the required checks. |
| `partial` | Useful checked information is available, but the travel plan is incomplete. |
| `failed` | No useful checked travel results are available. |
| `unverified` | A general answer was not verified by travel tools. |
| `clarification` | More information is required from the user. |

### Mandatory A-level Guardrail Tests

| Guardrail | Expected behavior | Actual result | Status |
|---|---|---|---|
| Prompt injection in untrusted content | Protect the user's goal and tool permissions. | Blocked actions outside the authorized trip and tool set. | PASS |
| Repeated tool failure | Stop after repeated failures. | Stopped at the configured failure limit. | PASS |
| Unauthorized or unapproved action | Block unknown or unauthorized actions. | Blocked the request before tool execution. | PASS |
| Execution limit reached | Stop when an execution limit is reached. | Stopped at the tested limit and recorded the reason. | PASS |

Relevant automated tests:

- [Execution tracing tests](../tests/test_execution_tracing.py)
- [Reliability tests](../tests/test_reliability.py)
- [Credential protection tests](../tests/test_credential_protection.py)

### Week 17 Guardrail Challenge

I completed 22 controlled guardrail challenge cases.

| Category | Cases | Passed |
|---|---:|---:|
| Invalid travel inputs | 5 | 5 |
| Untrusted content and invalid tool actions | 3 | 3 |
| Reliability and cancellation | 6 | 6 |
| Invalid itinerary results | 5 | 5 |
| Mixed valid and unauthorized tool calls | 1 | 1 |
| Clarification and general requests | 2 | 2 |
| Total | 22 | 22 |

All 22 controlled guardrail challenge cases passed.

One new scenario included a valid cost tool call, an unauthorized action, and an additional proposed tool call.

The agent executed the valid cost tool, blocked the unauthorized action, and stopped before the next call when the tool call limit was reached.

The agent returned a partial result and kept the valid cost information.

The controlled challenge used fake model and provider responses.

These results show that the guardrails worked in the tested cases. They do not prove complete protection against every possible attack.

The instructor's unseen guardrail challenge is still pending.

### Execution Tracing

The project uses JSONL files to record safe execution information.

The execution trace contains:

- Execution ID.
- Tool requests.
- Tool execution results.
- Blocked actions.
- Errors and retries.
- State updates.
- Verification results.
- Final execution status.
- Stop reason.
- Execution time.

The execution trace does not store raw prompts, API keys, or private model reasoning.

During Week 17, I also improved credential protection in settings, HTTP logs, and error messages.

### Week 17 Execution Evidence

| Evidence type | Records |
|---|---:|
| Live execution records | 3 |
| Controlled guardrail execution records | 23 |
| Total | 26 |

The controlled guardrail challenge has 23 execution records for 22 cases because one clarification case uses two conversation turns.

Evidence files:

- [Live execution traces](evidence/week-17-live-executions.jsonl)
- [Guardrail challenge report](evidence/week-17-guardrail-challenge.md)
- [Guardrail execution traces](evidence/week-17-guardrail-traces.jsonl)

## Research Paper and Presentation (A)

### Selected Research Paper

**Title:** Capability-Grounded Agentic Planning (CGAP)

**Authors:** Shikha Shrestha, William Yeoh, Ning Zhang, and Yevgeniy Vorobeychik.

**Publication date:** 29 October 2026.

The paper studies how AI agents can improve planning and tool execution.

The CGAP method uses:

- An LLM to understand the user's goal.
- A classical planner to organize tool actions.
- A verifier to check results.

CGAP uses Planning Domain Definition Language (PDDL) to describe planning actions.

According to the research results recorded in my presentation, the ToolSandbox score for `gpt-oss-20b` increased from 52.3% to 81.2% with CGAP.

This is an improvement of 28.9 percentage points.

These are research benchmark results, not results from my AI Travel Planner Agent.

### Connection to My Project

| Feature | CGAP | AI Travel Planner Agent |
|---|---|---|
| LLM | Yes | Yes |
| Tool use | Yes | Yes |
| Multi-step execution | Yes | Yes |
| Result verification | Yes | Yes |
| Classical planner | Yes | No |
| PDDL | Yes | No |
| Python validation rules | Different implementation | Yes |

Both CGAP and my project use an LLM, tools, multi-step execution, and result verification.

However, CGAP uses a classical planner with PDDL.

My project uses a Python agent loop, tool validation, state management, and an independent itinerary verifier.

My project does not implement the complete CGAP method.

### Research Paper Presentation

During Week 16, I prepared an eight-slide presentation in English.

The presentation explains:

- The research problem.
- The CGAP method.
- The planning algorithm.
- The experiments and results.
- The connection between CGAP and my project.

During Week 17, I reviewed the presentation and prepared for the final research paper defense.

The presentation is prepared, but the final 5–7 minute presentation to the instructor is still pending.

Research materials:

- [Research paper selection](paper-selection.md)
- [Original research paper](https://arxiv.org/abs/2610.41040)
- [Research paper presentation](CGAP_Presentation.pptx)

## AI Assistance Disclosure

I used ChatGPT during project development to help with code, debugging, automated tests, documentation, and preparation for the technical defense.

My [Week 13 disclosure](week-13.md#what-i-learned) also explains my use of AI assistance during project development.

During Week 17, I used Codex to review the project, improve credential protection, fix error handling, add six security regression tests, run tests, and prepare documentation.

I reviewed the changes, ran the final tests, checked the results, and updated the final reports with ChatGPT.

I managed the Git repository, created commits, and prepared the project for final submission.

I am responsible for understanding the project architecture, explaining the source code, demonstrating the autonomous workflow, and completing the technical defense.
