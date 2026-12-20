# AI Travel Planner Agent

**CSS 4007 Artificial Intelligence · Level A (Advanced) · Author: Zhuzbai Damir**

The AI Travel Planner Agent makes a travel plan for one city. It runs in the command-line interface (CLI). Give it a city, a trip length, and a budget. You can also give it travel dates and interests.

## Problem and objectives

Trip planning takes time. You need to look for places, check the weather, plan your spending, and choose what to do each day. This project brings these steps into one CLI session.

- Make a plan for a trip of 1 to 14 days.
- Let the language model choose tools and use their results to decide what to do next.
- Check the trip, tool inputs, and final itinerary in Python.
- Keep useful results when a tool fails and show why the agent stopped.

## Main features

The agent asks for missing trip details. It finds places, checks available weather, divides the budget, and builds a day-by-day plan. It also answers general questions. Each request has an execution summary and a local trace.

## Technology

| Technology | Use |
|---|---|
| Python 3.13 and Pydantic | CLI, agent, and data validation |
| OpenAI Python SDK | Connects to a model that supports tool calling through an OpenAI-compatible API. The default endpoint is OpenRouter. |
| HTTPX and HTTPX2 | HTTP requests for tools and the model |
| Geoapify and Open-Meteo | Places, city coordinates, and weather |
| python-dotenv and JSONL | Local settings and execution records |
| pytest and Node.js 22+ | Python application tests and course checks |

## Installation and setup

Use PowerShell from the project root. The project was tested with Python 3.13.15. Node.js 22 or later is needed for the course checks.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path -LiteralPath .env)) {
    Copy-Item -LiteralPath .env.example -Destination .env
}
```

Use the existing `.venv` if it already has the project dependencies. The commands use its Python directly, so activation is optional.

Open `.env` in a local editor. Set `LLM_API_KEY` and `LLM_MODEL` for your provider. Choose a model that supports tool calling. Set `GEOAPIFY_API_KEY` for place search. Open-Meteo does not need a key in this project. Keep real keys in the local `.env` file. Use `.env.example` when sharing setup instructions.

| Variable | Purpose or default |
|---|---|
| `LLM_API_KEY` | Required model API key |
| `LLM_MODEL` | Required model ID from your provider |
| `LLM_BASE_URL` | Defaults to `https://openrouter.ai/api/v1` |
| `LLM_TIMEOUT` | Timeout per model attempt, 60 seconds by default |
| `LLM_MAX_RETRIES` | Two retries per model request by default |
| `GEOAPIFY_API_KEY` | Required for place search |
| `AGENT_REQUEST_TIMEOUT` | 120 seconds for the full turn, including request parsing |
| `AGENT_MAX_ITERATIONS` | 12 agent iterations by default |
| `AGENT_MAX_TOOL_CALLS` | 10 tool calls by default, including blocked calls |
| `AGENT_MAX_CONSECUTIVE_TOOL_FAILURES` | Stop after three consecutive qualifying tool failures by default |

See the [environment template](.env.example) for the default values.

## Run the CLI

```powershell
.\.venv\Scripts\python.exe src\main.py
```

Enter one request at the `You:` prompt.

- Plan a 3-day trip to Istanbul for 500 USD. I like museums and history.
- Plan a 2-day trip to Almaty for 150000 KZT.
- Plan a trip to Paris. Answer the follow-up question with the length and budget.
- What is a travel itinerary?

For a dated trip, give a date in `YYYY-MM-DD` format and a trip length, or give both start and end dates. Dates are inclusive. Use `/help` for help, `/reset` to clear an open clarification, and `exit` to close the program. Press Ctrl+C during a request to cancel it.

## Architecture and autonomous workflow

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

The CLI starts one trace for each request, including clarification and general answers. A shared deadline covers request checks and the tool loop. During a trip, the model chooses tools and sees their checked results. It can change its next action after feedback. `AgentState` stores the validated request, places, weather, cost, itinerary, actions, and counters for one run. The loop uses this state to check dependencies and keep useful results. The Python verifier builds the final trip text from checked data.

### The four tools

| Tool | What it does |
|---|---|
| `search_places()` | Gets city coordinates from Open-Meteo and finds places with Geoapify. Results contain names, locations, and provider place IDs. |
| `get_weather()` | Gets daily temperatures and rain chances for the requested city and dates. It reports when the dates are outside the forecast window. |
| `estimate_cost()` | Uses local calculations to divide the budget into accommodation, food, activities, transport, and reserve. |
| `optimize_itinerary()` | Uses saved places and the activity budget to make a daily plan. It ranks places by interests and uses a greedy nearest-neighbor method to group nearby stops. |

### Input checks and guardrails

Python checks the city, trip length, positive budget, supported currency, and dates. Past start dates are rejected. The CLI limits the length of each message and the combined clarification text. The tool registry allows only the four tools above. Python checks tool arguments and compares them with the validated trip. A tool call cannot change the city, dates, or budget rules. The optimizer can only use saved place IDs and original place data. These tools do public lookups and local calculations. They cannot book, pay, or send messages.

### Retries and execution limits

The default limits are 120 seconds per turn, 12 agent iterations, 10 tool calls, three optimizer attempts, and three consecutive qualifying tool failures. The agent retries temporary network or service errors within the same deadline. It allows two LLM retries, one retry per provider GET, and two repairs of structured model output. Retry waits are capped at five seconds. Authentication and invalid data errors do not trigger transport retries. Model and provider response sizes are limited. Ctrl+C stops new work and can return a partial result.

### Itinerary verification and traces

Python checks the city and trip dates, the order and coverage of days, original place IDs, duplicates, cost totals, and weather coverage for dated trips. The result can be `completed`, `partial`, `failed`, `unverified`, or `clarification`.

Each turn has an execution ID. The CLI shows the status, stop reason, and tool history. The local file `logs/executions.jsonl` records ordered events for tool calls, blocked actions, retries, state changes, and verification. Current traces omit raw prompts, credentials, and private model reasoning. Each trace can hold up to 160 events, including its final event. See the [saved Week 16 example](reports/evidence/week-16-executions.jsonl) for past evidence.

## Project directory

```text
src/
  main.py                  CLI entry point
  config.py                Environment settings and limits
  agent.py                 Tool-calling loop and AgentState
  models.py, parser.py     Request models and parsing
  llm_client.py            Model calls and safe service errors
  llm_json.py              Structured output checks and repairs
  reliability.py           Retries, deadlines, and private HTTP diagnostics
  itinerary_validation.py  Final review and itinerary display
  execution_logger.py      Sanitized execution traces
  tools/                   Four tools, registry, and provider adapters
tests/                     Python tests and the Node starter suite
reports/                   Proposal, weekly reports, final report, and paper slides
reports/evidence/          Test results and saved execution traces
scripts/                   Course validators and utilities
templates/                 Course report templates
COURSE_REQUIREMENTS.md     Original instructor specification
```

## Automated tests

Run these commands from the project root. The Python suite uses fake providers and local HTTP servers. It does not need live provider keys.

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q -ra
node --test
.\.venv\Scripts\python.exe -m pip check
```

| Week 17 check | Total | Passed | Failed | Skipped | Time |
|---|---:|---:|---:|---:|---:|
| Python travel agent | 298 | 298 | 0 | 0 | 6.24 s |
| Node.js course tests | 10 | 10 | 0 | 0 | 152.27 ms |

`pip check` found no broken requirements. See the [Week 17 test evidence](reports/evidence/week-17-test-results.md).

## Known limitations

- The agent plans one city per trip. An unclear city name can lead to the wrong search area.
- A trip can be valid even when its dates are outside the 16-day forecast window. It can receive a partial result.
- Costs are budget allocations. The agent does not check market prices, opening hours, or actual travel times. Distances are straight-line estimates.
- The model may miss details in free text. Live runs depend on network access and service availability.
- A blocking network call can delay the deadline or cancellation.

## Research paper

*Capability-Grounded Agentic Planning* (CGAP) is by Shikha Shrestha, William Yeoh, Ning Zhang, and Yevgeniy Vorobeychik. It was released on 29 October 2026. CGAP uses an LLM, a classical planner, and result checks. This travel agent uses a Python tool loop and rules to check the trip and tools. [Paper selection](reports/paper-selection.md) · [Paper on arXiv](https://arxiv.org/abs/2610.41040) · [Presentation](reports/CGAP_Presentation.pptx)

## Final demonstration

1. Check that the model API and Geoapify work on the defense computer. Start the CLI from the project root.
2. Ask for a one-day trip to Istanbul for 250 USD with an interest in museums. Give tomorrow's date in `YYYY-MM-DD` format to include weather.
3. Explain how the model selects the tools and how Python checks each action. Show the itinerary, the final status, and the trace for that execution ID.
4. Be ready for a new request or a guardrail challenge. Use the existing controlled tests to explain blocked actions, retries, and execution limits.
5. Present CGAP in the separate 5–7 minute paper slot. Explain the weather example, the benchmark result, and one limitation.

The Week 17 live demonstration and defense are pending. The [course demonstration guide](COURSE_REQUIREMENTS.md#final-demonstration) gives the suggested timing.

## Course requirements and grading

The [original instructor specification](COURSE_REQUIREMENTS.md) includes the calendar, grading formula, rubrics, and submission checklist. See the [A-level requirements](A.md), [C-level requirements](C.md), and [D-level requirements](D.md). The [course grade preview](COURSE_REQUIREMENTS.md#grade-preview) explains the local grade calculator.

### Week 16 — Evaluation and Improvement

See the [original Week 16 course rules](COURSE_REQUIREMENTS.md#week-16--evaluation-and-improvement).

### Week 17 — Final Submission and Defense

See the [original Week 17 course rules](COURSE_REQUIREMENTS.md#week-17--final-submission-and-defense), the [Week 17 progress report](reports/week-17.md), and the [final project report](reports/final-report.md).
