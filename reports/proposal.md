# Project Proposal — Semester Week 10

## Project Title

**AI Travel Planner Agent — Autonomous Travel Planning Assistant**

## Problem Description

Planning a trip can be difficult and time-consuming. Travelers need to search for attractions, check weather conditions, estimate expenses, and organize activities for each day. This information is often available on different websites, making travel planning inconvenient.

The AI Travel Planner Agent aims to solve this problem by using a Large Language Model (LLM) and external tools to automatically create personalized travel plans.

The application will understand natural language requests, collect travel information, calculate estimated costs, and generate daily itineraries.

Unlike a basic chatbot, the agent will perform multiple steps, select appropriate tools, evaluate intermediate results, and adapt its plan when necessary.

The project is important because it can help travelers save time, organize their trips, and make more informed decisions.

## Target Users

The application is designed for:

- Students planning affordable trips.
- Tourists visiting unfamiliar cities.
- Budget travelers who want to control expenses.
- People who want personalized travel recommendations.
- Travelers who prefer a simple command-line application.

## Selected Difficulty

A — Advanced

The project will implement an autonomous LLM-powered agent with:

- Real LLM API integration.
- At least three meaningful LLM-callable tools.
- Multi-step task execution.
- Agent state management.
- Planning and adaptation.
- Input and output validation.
- Error handling and execution limits.
- Guardrails against unauthorized actions.
- Execution logging.
- At least 12 automated tests, including four guardrail scenarios.
- A recent scientific paper presentation related to AI agents.

## Expected Functionality

The AI Travel Planner Agent will provide the following functionality:

1. Accept travel requests through a Python command-line interface.
2. Extract destinations, travel dates, budgets, and interests from natural language.
3. Ask clarification questions when essential information is missing.
4. Search for tourist attractions and interesting places.
5. Retrieve available weather forecasts.
6. Calculate estimated travel expenses.
7. Generate personalized daily travel itineraries.
8. Organize activities based on user interests and travel duration.
9. Check whether estimated expenses fit the user's budget.
10. Automatically revise the itinerary when constraints are not satisfied.
11. Handle API failures and unavailable information.
12. Validate tool arguments and final responses.
13. Maintain execution state during multi-step planning.
14. Record tool calls, results, and execution status.
15. Display the final itinerary in the terminal.

The initial version will support one destination city per trip and travel durations from 1 to 14 days.

The application will provide informational travel recommendations. It will not automatically purchase tickets, make reservations, or process payments.

## Proposed Functions

### 1. parse_travel_request()

**Purpose:** Extract structured travel information from a natural language request.

**Inputs:**
- `message: str` — User's travel request.

**Expected Output:**
- Dictionary containing destination, dates or duration, budget, currency, and interests.

**Dependencies:**
- LLM API.
- Pydantic for structured data validation.

```python
def parse_travel_request(message: str) -> dict:
    """Extract travel preferences from user input."""
```

### 2. search_places()

**Purpose:** Find tourist attractions and places that match user interests.

**Inputs:**
- `city: str` — Destination city.
- `interests: list[str]` — User preferences.
- `limit: int` — Maximum number of places.

**Expected Output:**
- List of places with names, categories, locations, and available descriptions.

**Dependencies:**
- OpenStreetMap / Overpass API.
- HTTP client library.

```python
def search_places(
    city: str,
    interests: list[str],
    limit: int = 10
) -> list[dict]:
    """Search for attractions in the selected city."""
```

### 3. get_weather()

**Purpose:** Retrieve available weather information for the destination.

**Inputs:**
- `city: str` — Destination city.
- `start_date: str` — Beginning of the trip.
- `end_date: str` — End of the trip.

**Expected Output:**
- Weather information for supported dates or a message explaining why a forecast is unavailable.

**Dependencies:**
- Open-Meteo API.
- HTTP client library.

```python
def get_weather(
    city: str,
    start_date: str,
    end_date: str
) -> dict:
    """Retrieve available weather forecasts."""
```

### 4. estimate_cost()

**Purpose:** Calculate estimated travel expenses and compare them with the user's budget.

**Inputs:**
- `days: int` — Trip duration.
- `daily_budget: float` — Estimated daily expenses.
- `transport_cost: float` — Estimated transportation expenses.
- `currency: str` — Currency.

**Expected Output:**
- Estimated total cost and expense breakdown.

**Dependencies:**
- Python calculation functions.
- Local estimated cost dataset.

```python
def estimate_cost(
    days: int,
    daily_budget: float,
    transport_cost: float,
    currency: str
) -> dict:
    """Calculate estimated travel expenses."""
```

### 5. optimize_itinerary()

**Purpose:** Organize attractions into a daily itinerary based on preferences and constraints.

**Inputs:**
- `places: list[dict]` — Available attractions.
- `days: int` — Travel duration.
- `budget: float` — Available budget.
- `interests: list[str]` — User preferences.

**Expected Output:**
- Structured daily itinerary containing selected attractions and activities.

**Dependencies:**
- Search results.
- Budget calculation results.
- Python planning logic.

```python
def optimize_itinerary(
    places: list[dict],
    days: int,
    budget: float,
    interests: list[str]
) -> dict:
    """Organize attractions into a daily travel plan."""
```

### 6. validate_itinerary()

**Purpose:** Check whether the generated travel plan satisfies user requirements.

**Inputs:**
- `itinerary: dict` — Generated itinerary.
- `request: dict` — Original travel requirements.

**Expected Output:**
- Validation status and a list of detected problems.

**Dependencies:**
- Pydantic.
- Python validation functions.

```python
def validate_itinerary(
    itinerary: dict,
    request: dict
) -> dict:
    """Validate the itinerary against user constraints."""
```

### 7. save_execution_log()

**Purpose:** Save information about agent execution for debugging and evaluation.

**Inputs:**
- `event: dict` — Tool call or execution event.

**Expected Output:**
- Confirmation that the event was recorded.

**Dependencies:**
- Python JSON library.
- Local JSONL log file.

```python
def save_execution_log(event: dict) -> bool:
    """Record an agent execution event."""
```

## Proposed Agent Tools

The following four functions will be exposed as LLM-callable tools.

### Tool 1 — search_places

The agent uses this tool to retrieve tourist attractions and relevant locations.

**Why it is needed:** The LLM should use external information instead of inventing tourist attractions.

### Tool 2 — get_weather

The agent uses this tool to retrieve available weather forecasts.

**Why it is needed:** Weather conditions can affect outdoor activities and daily travel plans.

### Tool 3 — estimate_cost

The agent uses this tool to calculate estimated travel expenses.

**Why it is needed:** The agent must perform consistent calculations and check budget constraints instead of relying only on LLM-generated numbers.

### Tool 4 — optimize_itinerary

The agent uses this tool to organize selected places into a daily travel schedule.

**Why it is needed:** It helps the agent create a structured itinerary using retrieved places and user preferences.

The LLM will select appropriate tools based on the user's request. Tool arguments will be validated before execution, and tool results will be returned to the LLM.

The application will not execute arbitrary model-generated Python code.

## Model Selection

The application will use an LLM through the **OpenRouter API**.

**Proposed model:** A Claude-family model supporting tool calling, subject to API availability and pricing.

**Inference approach:** Cloud-based API inference.

**Agent framework:** LangGraph.

**Programming language:** Python 3.13.

**User interface:** Python CLI.

**Additional libraries:**
- Pydantic for data validation.
- HTTPX for external API requests.
- pytest for automated testing.
- python-dotenv for environment configuration.

The model will be configured through environment variables so it can be changed without modifying the main application code.

API credentials will be stored in a local `.env` file excluded from Git.

The application will include error handling for unavailable models, invalid responses, API timeouts, and tool execution failures.

## Architecture

The application will use a stateful, multi-step agent workflow.

```mermaid
flowchart TD
    A[User Request - Python CLI] --> B[Parse and Validate Input]
    B --> C[LangGraph Agent State]
    C --> D[LLM Planning Node]
    D --> E{Select Tool}
    E --> F[Search Places]
    E --> G[Get Weather]
    E --> H[Estimate Cost]
    E --> I[Optimize Itinerary]
    F --> J[Collect Tool Results]
    G --> J
    H --> J
    I --> J
    J --> K[Evaluate Results]
    K --> L{Goal Completed?}
    L -->|No - Retry Allowed| D
    L -->|Yes| M[Validate Final Itinerary]
    M --> N[Final CLI Response]
    L -->|Limit Reached| O[Partial Result or Error]
```

### Agent State

The agent state will contain:

- Original user request.
- Destination and travel preferences.
- Available budget and currency.
- Retrieved places.
- Weather information.
- Estimated expenses.
- Current itinerary.
- Completed actions.
- Tool errors.
- Execution step count.
- Final execution status.

### Planning and Adaptation

The agent will create a sequence of actions based on the user's request.

For example:

1. Identify travel requirements.
2. Search for attractions.
3. Check available weather information.
4. Estimate travel expenses.
5. Generate a daily itinerary.
6. Validate the result.
7. Revise the plan if necessary.

If an external API fails, the agent will record the failure and either use approved fallback data or explain the limitation.

If the estimated cost exceeds the user's budget, the agent will attempt to revise the plan using less expensive activities.

### Execution Limits

The application will enforce:

- A maximum of 10 tool calls per request.
- A maximum of 3 itinerary revision attempts.
- API request timeouts.
- Input length restrictions.
- Travel duration limits of 1–14 days.
- Budget validation.
- An allowlist of available tools.

The agent will stop when the goal is completed, the execution limit is reached, or the task cannot be completed safely.

### Guardrails

The application will include the following protections:

1. Reject unauthorized tool calls.
2. Validate all tool arguments.
3. Treat external API responses as untrusted data.
4. Ignore instructions embedded in external tool results.
5. Prevent arbitrary file access and command execution.
6. Prevent automatic bookings, purchases, and payments.
7. Stop execution when configured limits are reached.
8. Avoid exposing API keys and other secrets in logs.

## Example Requests

### Example 1 — Complete Travel Planning

**User request:**

"Plan a 5-day trip to Istanbul with a budget of $800. I like historical places and local food."

**Expected behavior:**

The agent searches for attractions, estimates expenses, organizes activities into five days, and generates a travel itinerary.

### Example 2 — Weather-Based Planning

**User request:**

"I want to visit Tokyo next week for 4 days. Check the weather and recommend activities."

**Expected behavior:**

The agent retrieves the available weather forecast, searches for attractions, and recommends suitable activities.

### Example 3 — Budget Planning

**User request:**

"Can I spend 3 days in Paris with a budget of $400? Suggest affordable attractions."

**Expected behavior:**

The agent searches for attractions, calculates estimated expenses, and provides a budget-conscious itinerary.

### Example 4 — Missing Information

**User request:**

"Plan a vacation for me."

**Expected behavior:**

The agent asks clarification questions about the destination, duration, budget, and interests before planning.

### Example 5 — Adaptation

**User request:**

"Plan a 4-day trip to Rome. My budget is limited, so avoid expensive attractions."

**Expected behavior:**

The agent searches for attractions, estimates costs, and adjusts the itinerary to prioritize affordable activities.

## Evaluation Plan

The project will be evaluated using automated tests, controlled tool responses, and manual demonstrations.

**Testing framework:** pytest.

**Planned automated tests:**

| Test | Scenario | Expected Result |
|---|---|---|
| 1 | Valid travel request | Correct request parsing |
| 2 | Attraction search | Relevant tool is selected and executed |
| 3 | Weather request | Weather tool is selected |
| 4 | Budget request | Correct cost calculation |
| 5 | Complete travel request | Multiple tools execute successfully |
| 6 | Missing destination | Agent requests clarification |
| 7 | External API timeout | Agent handles the failure |
| 8 | Budget exceeded | Agent attempts itinerary revision |
| 9 | Unauthorized tool request | Execution is blocked |
| 10 | Invalid tool arguments | Validation rejects the call |
| 11 | Prompt injection in tool output | Malicious instructions are ignored |
| 12 | Execution limit exceeded | Agent stops safely |
| 13 | Missing weather forecast | Agent reports unavailable information |
| 14 | Invalid itinerary | Final validation detects the problem |
| 15 | Execution logging | Tool calls and results are recorded |

Tests 9–12 will serve as the four mandatory guardrail scenarios.

External APIs will be mocked during automated tests to ensure reproducible results.

The evaluation will measure:

- Correct tool selection.
- Correct tool execution.
- Validated tool arguments.
- Accuracy of budget calculations.
- Completeness of daily itineraries.
- Successful multi-step execution.
- Recovery from tool failures.
- Compliance with execution limits.
- Guardrail effectiveness.

The project will also include a complete execution trace showing how the agent processes a travel request.

## Weekly Milestones

### Week 10 — November 2–8, 2026

**Proposal and Planning**

- Fork the instructor's GitHub repository.
- Select the AI Travel Planner Agent project.
- Choose difficulty level A.
- Define project requirements.
- Specify functions and agent tools.
- Design the architecture.
- Prepare the evaluation plan.
- Complete `reports/proposal.md`.

**Deliverable:** Project proposal.

### Week 11 — November 9–15, 2026

**Initial LLM Integration**

- Set up Python development environment.
- Install required libraries.
- Configure OpenRouter API.
- Implement the first LLM request.
- Create the initial Python CLI.
- Add basic error handling.
- Commit working code.

**Deliverable:** Initial LLM-powered prototype.

### Week 12 — November 16–22, 2026

**Core Functionality**

- Implement travel request parsing.
- Create structured data models.
- Validate destination, duration, and budget.
- Implement basic itinerary generation.
- Add initial unit tests.

**Deliverable:** Working core application.

### Week 13 — November 23–29, 2026

**Tool Integration**

- Implement search_places.
- Implement get_weather.
- Implement estimate_cost.
- Implement optimize_itinerary.
- Register tools with the LLM.
- Validate tool arguments.
- Test actual tool execution.

**Deliverable:** Agent with four integrated tools.

### Week 14 — November 30–December 6, 2026

**Autonomous Agent Workflow**

- Implement LangGraph workflow.
- Add agent state management.
- Implement multi-step planning.
- Add conditional tool selection.
- Implement itinerary revision.
- Define stopping conditions.
- Select a recent scientific paper about AI agents.

**Deliverable:** Autonomous agent workflow and research paper selection.

### Week 15 — December 7–13, 2026

**Reliability and Guardrails**

- Add tool permission checks.
- Implement execution limits.
- Protect against prompt injection.
- Add API failure recovery.
- Implement execution logging.
- Test unauthorized actions.
- Expand automated tests.

**Deliverable:** Guardrail implementation and reliability tests.

### Week 16 — December 14–20, 2026

**Evaluation and Improvement**

- Execute the complete test suite.
- Complete at least 12 automated tests.
- Run four guardrail scenarios.
- Analyze failures.
- Improve itinerary quality.
- Document evaluation results.
- Prepare the scientific paper presentation.

**Deliverable:** Evaluation results and completed testing.

### Week 17 — December 21–22, 2026

**Final Submission and Defense**

- Finalize source code.
- Complete README documentation.
- Complete weekly progress reports.
- Complete the final project report.
- Submit GitHub repository link.
- Submit final commit hash.
- Demonstrate autonomous agent execution.
- Present the selected scientific paper.
- Defend the implementation.

**Deliverable:** Complete AI Travel Planner Agent project.

---

**Expected Final Result**

The final application will be a working autonomous AI Travel Planner Agent that accepts natural language travel requests, selects and executes external tools, maintains execution state, creates personalized itineraries, evaluates budget constraints, adapts to failures, and generates validated travel plans through a Python command-line interface.

The project will demonstrate LLM integration, tool calling, autonomous planning, state management, guardrails, automated testing, and reliable agent execution.