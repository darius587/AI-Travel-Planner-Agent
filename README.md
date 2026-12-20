# AI Travel Planner Agent

**CSS 4007 Artificial Intelligence · Level A (Advanced) · Author: Zhuzbai Damir**

The AI Travel Planner Agent is an autonomous AI agent that creates travel plans for one city.

The project uses a Python command-line interface (CLI). The user provides a destination, trip duration, budget, and optional travel dates and interests.

The agent understands the request, selects tools, collects information, calculates budget allocations, and creates a checked day-by-day travel itinerary.

## Problem and Objectives

Travel planning takes time. Users need to search for tourist places, check the weather, calculate expenses, and organize daily activities.

This project combines these tasks in one AI agent.

The main objectives are:

- Create travel plans from 1 to 14 days.
- Understand natural language travel requests.
- Ask for missing travel information.
- Select tools autonomously.
- Use previous tool results to select the next action.
- Check user requests and tool arguments.
- Create and verify a day-by-day itinerary.
- Handle errors and execution limits.
- Keep useful results when a tool fails.
- Record safe execution traces.

## Main Features

- Natural language request understanding.
- Structured travel request validation.
- Multi-turn clarification.
- Autonomous tool selection.
- Multi-step agent workflow.
- Tourist place search.
- Weather forecasts.
- Budget allocation.
- Daily itinerary optimization.
- Agent state management.
- Tool authorization and guardrails.
- Retries and deadline handling.
- Final itinerary verification.
- Safe execution tracing.
- General question answering.

## Technology

| Technology | Use |
|---|---|
| Python 3.13 | Main programming language |
| Pydantic | Structured data and input validation |
| OpenAI Python SDK | Communication with an OpenAI-compatible language model |
| OpenRouter | Default language model API endpoint |
| HTTPX and HTTPX2 | HTTP requests for tools and the model |
| Geoapify | Tourist place search |
| Open-Meteo | City coordinates and weather forecasts |
| python-dotenv | Local environment configuration |
| JSONL | Execution traces |
| pytest | Automated Python tests |
| Node.js 22+ | Course tests and validation utilities |
| Git and GitHub | Version control and project submission |

## Installation and Setup

The project was tested on Windows with Python 3.13.15.

Node.js 22 or later is required for the course checks.

Run the following commands in PowerShell from the project root.

### 1. Create a Virtual Environment

```powershell
py -3.13 -m venv .venv
```

### 2. Install Dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Create the Environment File

```powershell
if (-not (Test-Path -LiteralPath .env)) {
    Copy-Item -LiteralPath .env.example -Destination .env
}
```

Open the `.env` file in a local editor.

Set the required API keys and language model.

The project needs an LLM API key and a Geoapify API key for live travel requests.

Open-Meteo does not require an API key in this project.

The real `.env` file is ignored by Git. Do not upload real API keys to GitHub.

Use the existing `.venv` if it already contains the project dependencies.

The commands use the virtual environment's Python directly, so activation is optional.

### Environment Variables

| Variable | Purpose or default |
|---|---|
| `LLM_API_KEY` | Required language model API key |
| `LLM_MODEL` | Required model ID that supports tool calling |
| `LLM_BASE_URL` | Default: `https://openrouter.ai/api/v1` |
| `LLM_TIMEOUT` | 60 seconds per model attempt |
| `LLM_MAX_RETRIES` | Two retries per model request |
| `GEOAPIFY_API_KEY` | Required for tourist place search |
| `AGENT_REQUEST_TIMEOUT` | 120 seconds for the full request |
| `AGENT_MAX_ITERATIONS` | 12 agent iterations |
| `AGENT_MAX_TOOL_CALLS` | 10 tool calls, including blocked calls |
| `AGENT_MAX_CONSECUTIVE_TOOL_FAILURES` | Three consecutive qualifying tool failures |

See the [environment template](.env.example) for configuration details.

## Run the CLI

Start the project:

```powershell
.\.venv\Scripts\python.exe src\main.py
```

Enter a request at the `You:` prompt.

### Example Requests

**Normal travel request:**

> Plan a 3-day trip to Istanbul for 500 USD. I like museums and history.

**Travel request with local currency:**

> Plan a 2-day trip to Almaty for 150000 KZT.

**Request with missing information:**

> Plan a trip to Paris.

Answer the follow-up question with the trip duration and budget.

**General question:**

> What is a travel itinerary?

For a dated trip, use dates in `YYYY-MM-DD` format.

The user can provide a start date and trip duration or both start and end dates. Dates are inclusive.

### CLI Commands

| Command | Description |
|---|---|
| `/help` | Shows available commands |
| `/reset` | Clears an open clarification |
| `exit` | Closes the program |
| `Ctrl+C` | Cancels the current request |

## Architecture and Autonomous Workflow

The project uses an LLM, Python validation rules, registered tools, agent state, and an independent itinerary verifier.

```mermaid
flowchart TD
    A["CLI request"] --> B["Classify and validate the request"]
    B -->|"Missing or invalid trip details"| C["Ask for clarification"]
    B -->|"Valid trip"| D["LLM selects an action"]
    B -->|"General question"| E["General answer marked unverified"]
    D -->|"Tool call"| F["Check tool name, arguments and trip rules"]
    F -->|"Allowed"| G["Run a registered tool"]
    F -->|"Blocked"| H["Return a safe error to the model"]
    G --> I["Check results and update agent state"]
    H --> D
    I --> D
    D -->|"Final answer or stop condition"| J["Review available itinerary data"]
    J --> K["Show result and execution summary"]
    C --> K
    E --> K
    K --> L["Save a sanitized JSONL trace"]
```

The CLI starts one execution trace for each request, including clarification and general answers.

The language model selects tools based on the user's goal and available information.

Python checks every proposed tool call before execution.

The model can change its next action after receiving a tool result or an error.

`AgentState` stores the validated travel request, places, weather, costs, itinerary, actions, and execution counters.

The agent uses this state to manage tool dependencies and keep useful results.

The Python verifier builds the final travel result from checked data.

### The Four Tools

| Tool | Description |
|---|---|
| `search_places()` | Gets city coordinates from Open-Meteo and searches for tourist places using Geoapify. Returns place names, locations, and provider place IDs. |
| `get_weather()` | Gets daily temperatures and rain chances for the requested city and dates. Reports when dates are outside the forecast window. |
| `estimate_cost()` | Uses local calculations to divide the budget into accommodation, food, activities, transport, and reserve. |
| `optimize_itinerary()` | Uses saved places, user interests, and the activity budget to create a daily travel plan. Uses a greedy nearest-neighbor method to group nearby stops. |

The model does not always use all four tools.

For example, a travel request without dates does not need a weather forecast.

A dated travel request can use all four tools.

### Agent State

The agent stores information during execution using `AgentState`.

The state contains:

- Validated travel request.
- Tourist places.
- Weather information.
- Budget allocations.
- Itinerary information.
- Tool actions.
- Execution counters.
- Error information.

The agent uses previous tool results to select its next action.

For example, the itinerary optimizer uses saved places and budget information from earlier tool calls.

### Input Checks and Guardrails

Python validates the travel request before running tools.

The validation checks:

- Destination.
- Trip duration from 1 to 14 days.
- Positive budget.
- Supported currency.
- Travel dates.
- User interests.

Past start dates are rejected.

The CLI also limits the length of each message and the combined clarification text.

The tool registry allows only the four registered tools.

Python checks tool names, arguments, and their connection to the validated travel request.

A tool call cannot change the authorized destination, dates, or budget rules.

The itinerary optimizer can only use saved place IDs and original place data.

The current tools only read public information or perform local calculations.

They cannot book hotels, buy tickets, make payments, or send messages.

Unknown and unauthorized actions are blocked before execution.

### Retries and Execution Limits

| Setting | Default limit |
|---|---:|
| Shared execution deadline | 120 seconds |
| Agent iterations | 12 |
| Tool calls | 10 |
| Itinerary optimizer attempts | 3 |
| Consecutive qualifying tool failures | 3 |
| Model request retries | 2 |
| Provider GET retries | 1 |
| Structured model output repairs | 2 |
| Maximum retry wait | 5 seconds |
| Model output | 2,048 tokens |
| Model response size | 512 KiB |
| Provider response size | 1 MiB |

The agent retries selected temporary network or service errors.

Authentication and invalid data errors do not trigger transport retries.

The shared deadline covers request validation and the agent tool loop.

The agent stops when an execution limit or deadline is reached.

Ctrl+C stops new work and can return a partial result.

The agent keeps useful checked results when possible.

### Itinerary Verification

Python checks the final itinerary before showing the result.

The verification checks:

- Destination and travel dates.
- Number and order of travel days.
- Day coverage.
- Original place IDs and place information.
- Duplicate places.
- Currency and budget totals.
- Weather coverage for dated trips.

The final verification is independent of the model's final answer.

### Execution Status

| Status | Description |
|---|---|
| `completed` | The travel plan passed the required checks. |
| `partial` | Useful checked information is available, but the travel plan is incomplete. |
| `failed` | No useful checked travel results are available. |
| `unverified` | A general answer was not verified by travel tools. |
| `clarification` | More information is required from the user. |

### Execution Tracing

Each request has a unique execution ID.

The CLI shows the final status, stop reason, and tool history.

The local file `logs/executions.jsonl` records safe execution information.

The trace includes:

- Execution ID.
- Tool requests and execution results.
- Blocked actions.
- Errors and retries.
- State changes.
- Verification results.
- Final status.
- Stop reason.
- Execution time.

Each trace can contain up to 160 events, including its final event.

Execution traces do not store raw prompts, credentials, or private model reasoning.

During Week 17, credential protection was improved in settings, HTTP logs, and error messages.

Saved execution examples:

- [Week 16 execution traces](reports/evidence/week-16-executions.jsonl)
- [Week 17 live execution traces](reports/evidence/week-17-live-executions.jsonl)
- [Week 17 guardrail execution traces](reports/evidence/week-17-guardrail-traces.jsonl)

## Project Directory

```text
src/
  main.py                  CLI entry point
  config.py                Environment settings and limits
  agent.py                 Autonomous tool loop and AgentState
  models.py                Travel request models
  parser.py                Request parsing and validation
  llm_client.py            Language model requests
  llm_json.py              Structured output checks and repairs
  reliability.py           Retries, deadlines, and cancellation
  itinerary_validation.py  Final itinerary verification
  execution_logger.py      Safe execution traces
  tools/                   Four tools and tool registry

tests/                     Python tests and Node.js course tests

reports/
  proposal.md              Project proposal
  week-10.md               Project planning
  week-11.md               LLM integration
  week-12.md               Core implementation
  week-13.md               Tool integration
  week-14.md               Autonomous workflow
  week-15.md               Reliability and guardrails
  week-16.md               Evaluation and improvement
  week-17.md               Final project completion
  final-report.md          Final project report
  paper-selection.md       Research paper selection
  CGAP_Presentation.pptx   Research paper presentation
  evidence/                Test results and execution traces

scripts/                   Course validators and utilities
templates/                 Course report templates
.env.example               Environment configuration example
requirements.txt           Python dependencies
COURSE_REQUIREMENTS.md     Original instructor specification
README.md                  Project documentation
```

## Automated Tests

Run the following commands from the project root:

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q -ra
npm test
.\.venv\Scripts\python.exe -m pip check
```

The Python test suite uses mocked providers, test inputs, and local HTTP servers.

The automated tests do not need live provider API keys.

The Node.js test suite checks course utilities.

### Final Test Results

| Test suite | Total | Passed | Failed | Skipped |
|---|---:|---:|---:|---:|
| Python travel agent | 298 | 298 | 0 | 0 |
| Node.js course tests | 10 | 10 | 0 | 0 |
| Total | 308 | 308 | 0 | 0 |

**All 308 automated tests passed.**

The dependency check found no broken requirements.

During Week 17, six new security regression tests were added.

### Test Progress

| Week | Python tests passed |
|---|---:|
| Week 14 | 65 |
| Week 15 | 255 |
| Week 16 | 292 |
| Week 17 | 298 |

The project has 233 more Python tests than it had at the end of Week 14.

Test evidence:

- [Week 16 evaluation](reports/evidence/week-16-evaluation.md)
- [Week 17 test results](reports/evidence/week-17-test-results.md)

## Guardrail Challenge

The project includes the four mandatory A-level guardrail cases.

| Guardrail | Result |
|---|---|
| Prompt injection in untrusted content | PASS |
| Repeated tool failure | PASS |
| Unauthorized or unapproved action | PASS |
| Execution limit reached | PASS |

During Week 17, 22 controlled guardrail challenge cases were completed.

| Category | Cases | Passed |
|---|---:|---:|
| Invalid travel inputs | 5 | 5 |
| Untrusted content and invalid tool actions | 3 | 3 |
| Reliability and cancellation | 6 | 6 |
| Invalid itinerary results | 5 | 5 |
| Mixed valid and unauthorized tool calls | 1 | 1 |
| Clarification and general requests | 2 | 2 |
| Total | 22 | 22 |

**All 22 controlled guardrail challenge cases passed.**

The challenge produced 23 execution traces because one clarification case uses two conversation turns.

The controlled challenge cases are separate from the 308 automated tests.

These results show that the guardrails worked in the tested cases. They do not prove complete protection against every possible attack.

Evidence:

- [Guardrail challenge report](reports/evidence/week-17-guardrail-challenge.md)
- [Guardrail execution traces](reports/evidence/week-17-guardrail-traces.jsonl)

## Autonomous Workflow Demonstration

During Week 17, the agent was tested using three live CLI requests.

| Request | Istanbul | Paris | I want to travel. |
|---|---|---|---|
| Duration | 3 days | 5 days | Not provided |
| Budget | 500 USD | 1,000 USD | Not provided |
| Agent iterations | 6 | 4 | 1 |
| Proposed tool calls | 6 | 4 | 0 |
| Executed tool calls | 5 | 4 | 0 |
| Execution time | 27.510 s | 32.647 s | 3.965 s |
| Final status | `completed` | `completed` | `unverified` |
| Verification | PASS | PASS | Skipped |

### Istanbul Demonstration

The agent searched for tourist places, calculated budget allocations, and created a three-day itinerary.

One proposed search was blocked because its interests did not match the validated travel request.

The agent continued with a valid search.

The final itinerary contained nine stops and an allocated budget of 499.99 USD.

The itinerary passed final verification.

However, the itinerary did not include a food stop even though the user requested local food.

### Paris Demonstration

The agent created a five-day travel plan for Paris from 21 to 25 December 2026.

The model selected all four tools:

1. `search_places()`
2. `get_weather()`
3. `estimate_cost()`
4. `optimize_itinerary()`

The agent received weather forecasts for all five dates.

The final itinerary contained ten stops and an allocated budget of 1,000 USD.

The itinerary passed final verification.

### Missing Information Demonstration

The user entered: "I want to travel."

The agent asked for more travel information without executing travel tools.

The model classified the request as a general question, so the CLI did not enter its formal clarification state.

A separate controlled test confirmed that the structured clarification workflow can save the first message and use the next reply to complete a verified travel plan.

This example shows a limitation of model-based request classification.

Demonstration evidence:

- [Week 17 demonstration report](reports/evidence/week-17-demonstration.md)
- [Week 17 live execution traces](reports/evidence/week-17-live-executions.jsonl)

## Known Limitations

- The agent plans one city per travel request.
- Unclear city names may lead to incorrect search areas.
- Weather forecasts are available for a limited 16-day period.
- Travel dates outside the forecast window may produce a partial result.
- Budget allocations are estimates, not confirmed travel prices.
- Distances are straight-line estimates, not actual road distances.
- The agent does not check opening hours or actual travel times.
- The model may misunderstand some free-form requests.
- The itinerary verifier does not require a stop for every user interest.
- Live requests depend on network access and available API providers.
- Blocking network calls may delay cancellation or deadline handling.

The project is a travel planning assistant. It does not make real reservations, purchases, or payments.

## Research Paper

**Title:** Capability-Grounded Agentic Planning (CGAP)

**Authors:** Shikha Shrestha, William Yeoh, Ning Zhang, and Yevgeniy Vorobeychik.

**Publication date:** 29 October 2026.

The paper studies how AI agents can improve planning and tool execution.

CGAP uses an LLM, a classical planner, and result verification.

Both CGAP and the AI Travel Planner Agent use language models, tools, multi-step execution, and result verification.

However, CGAP uses a classical planner with Planning Domain Definition Language (PDDL).

This project uses a Python agent loop, state management, tool validation, and an independent itinerary verifier.

The project does not implement the full CGAP method.

An eight-slide research paper presentation was prepared during Week 16 and reviewed during Week 17.

Research materials:

- [Research paper selection](reports/paper-selection.md)
- [Original research paper](https://arxiv.org/abs/2610.41040)
- [Research paper presentation](reports/CGAP_Presentation.pptx)

## Development Progress

| Week | Main work |
|---|---|
| [Week 10](reports/week-10.md) | Project proposal and planning |
| [Week 11](reports/week-11.md) | LLM integration |
| [Week 12](reports/week-12.md) | Core implementation and validation |
| [Week 13](reports/week-13.md) | Tool integration and agent state |
| [Week 14](reports/week-14.md) | Autonomous workflow |
| [Week 15](reports/week-15.md) | Reliability and guardrails |
| [Week 16](reports/week-16.md) | Evaluation, improvements, and research paper presentation |
| [Week 17](reports/week-17.md) | Final security improvements, evaluation, documentation, and demonstration |

## Final Demonstration

The following steps can be used during the technical defense.

1. Check that the language model API and Geoapify are available.
2. Start the CLI from the project root.
3. Ask for a one-day trip to Istanbul for 250 USD with an interest in museums.
4. Give tomorrow's date in `YYYY-MM-DD` format to include a weather forecast.
5. Explain how the language model selects tools.
6. Explain how Python checks tool names and arguments.
7. Show the final itinerary, execution status, and execution trace.
8. Demonstrate a guardrail or explain a controlled guardrail test.
9. Present the CGAP research paper in the separate 5–7 minute presentation.

The Week 17 live demonstrations are complete.

Two live travel plans passed final verification.

All 22 controlled guardrail challenge cases passed.

The technical defense, research paper presentation to the instructor, and unseen guardrail challenge are pending.

See the [course demonstration guide](COURSE_REQUIREMENTS.md#final-demonstration) for the suggested timing.

## Final Project Results

| Item | Result |
|---|---|
| Project name | AI Travel Planner Agent |
| Selected difficulty | A — Advanced |
| Final interface | Python CLI |
| Registered tools | 4 |
| Python automated tests | 298/298 passed |
| Node.js course tests | 10/10 passed |
| Total automated tests | 308/308 passed |
| Failed automated tests | 0 |
| Skipped automated tests | 0 |
| Controlled guardrail challenge | 22/22 passed |
| Week 17 live requests | 3 |
| Verified live travel plans | 2 |
| Week 17 execution records | 26 |
| Research paper presentation | 8 slides prepared |
| Final documentation | Completed |

### Final Deliverables

- [Final project report](reports/final-report.md)
- [Week 17 progress report](reports/week-17.md)
- [Final test results](reports/evidence/week-17-test-results.md)
- [Autonomous workflow demonstration](reports/evidence/week-17-demonstration.md)
- [Guardrail challenge results](reports/evidence/week-17-guardrail-challenge.md)
- [Research paper presentation](reports/CGAP_Presentation.pptx)

**GitHub repository:** https://github.com/darius587/AI-Travel-Planner-Agent

**Final submission branch:** `main`

## Course Requirements and Grading

The original instructor specification is available in [COURSE_REQUIREMENTS.md](COURSE_REQUIREMENTS.md).

It includes the course calendar, grading formula, rubrics, project requirements, and final submission checklist.

Difficulty requirements:

- [A-level requirements](A.md)
- [C-level requirements](C.md)
- [D-level requirements](D.md)

Additional course information:

- [Course grade preview](COURSE_REQUIREMENTS.md#grade-preview)
- [Week 16 course rules](COURSE_REQUIREMENTS.md#week-16--evaluation-and-improvement)
- [Week 17 course rules](COURSE_REQUIREMENTS.md#week-17--final-submission-and-defense)

The project was developed for Level A (Advanced). The final grade depends on the instructor's evaluation and technical defense.

## Author

**Zhuzbai Damir**

CSS 4007 — Artificial Intelligence

Narxoz University
