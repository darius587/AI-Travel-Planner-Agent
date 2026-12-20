# Week 17 Live CLI Demonstration

The demonstrations ran on 20 December 2026 with Python 3.13.15 from the existing `.venv`. The required LLM key, model setting, and Geoapify key were present. The CLI used the configured LLM, Geoapify place data, and Open-Meteo geocoding and forecasts. All three services responded during the runs. There were no provider retry events in these traces.

The existing `src/main.py` CLI handled all three requests. The model chose each tool. The CLI kept its normal validation, limits, and itinerary checks. The three [sanitized live traces](week-17-live-executions.jsonl) are separate from the controlled test evidence. Times below are from the CLI traces and include request processing.

## Results

| Demonstration | Result | Intent | Final status | Verification | Iterations | Tool calls proposed / run | Time |
|---|---|---|---|---|---:|---:|---:|
| 1. Istanbul | Pass | `travel_plan` | `completed` | Passed | 6 | 6 / 5 | 27.510 s |
| 2. Paris with dates | Pass | `travel_plan` | `completed` | Passed | 4 | 4 / 4 | 32.647 s |
| 3. Missing trip details | Failed the structured clarification check. The response still asked for details. | `general` | `unverified` | Skipped | 1 | 0 / 0 | 3.965 s |

All three runs ended with `final_answer`. No trace events were dropped.

## 1. Istanbul autonomous trip

> Plan a 3-day trip to Istanbul with a budget of 500 USD. I am interested in historical places and local food.

**Execution ID** `04299158-344f-4d4c-94b2-65ce6d478158`

| Call | Iteration | Tool | Observed result |
|---:|---:|---|---|
| 1 | 1 | `search_places()` | Succeeded and saved 10 places. |
| 2 | 1 | `search_places()` | Succeeded. The second search added no new places to state. |
| 3 | 2 | `search_places()` | Blocked before execution with `interests_mismatch`. The 10 saved places stayed in state. |
| 4 | 3 | `search_places()` | Succeeded and raised the saved total to 15 places. |
| 5 | 4 | `estimate_cost()` | Succeeded and saved the budget allocation. |
| 6 | 5 | `optimize_itinerary()` | Succeeded and used saved places to plan nine stops across three days. |

In iteration 6, the model returned a final reply and Python verified the itinerary. The plan included the Church of St. Polyeuktos, the Column of Marcian, and the Şehzade Mehmet Kervansarayı. The budget allocation was **499.99 USD out of 500.00 USD**. The plan used **79.92 USD** of the **80.00 USD** activity allocation. The output showed a food budget, but it listed no food stops. The agent did not select weather for this undated trip.

## 2. Paris trip with weather

> Plan a 5-day trip to Paris with a budget of 1000 USD. I am interested in museums and historical places. The travel dates are 2026-12-21 to 2026-12-25, inclusive.

**Execution ID** `01f1e372-b0c2-49c4-b22a-8844f0649292`

The dates were within the 16-day forecast window at execution time.

| Call | Iteration | Tool | Observed result |
|---:|---:|---|---|
| 1 | 1 | `search_places()` | Succeeded and saved 20 places. |
| 2 | 1 | `get_weather()` | Succeeded and saved forecasts for all five requested dates. |
| 3 | 2 | `estimate_cost()` | Succeeded and saved the budget allocation. |
| 4 | 3 | `optimize_itinerary()` | Succeeded and planned 10 stops across the five days. |

In iteration 4, Python verified the itinerary. The five day labels and forecast dates matched **21–25 December 2026**. The plan included the Archaeological Crypt of the Notre-Dame Forecourt and the Cathedral of Notre Dame. The budget allocation was **1,000.00 USD out of 1,000.00 USD**, including **180.00 USD** used for activities.

The following forecast values were shown by the CLI during the run.

| Date | Temperature range | Maximum chance of precipitation |
|---|---:|---:|
| 2026-12-21 | 7.4 to 9.5 °C | 100% |
| 2026-12-22 | 5.1 to 9 °C | 68% |
| 2026-12-23 | 4.2 to 8.4 °C | 20% |
| 2026-12-24 | 7.1 to 11.2 °C | 3% |
| 2026-12-25 | 10.6 to 12.9 °C | 0% |

## 3. Request with missing trip details

> I want to travel.

**Execution ID** `b71945e4-a781-4071-b8f1-800e2522b3a7`

The classifier returned `general`. The model asked for the destination, trip length or dates, budget and currency, transport, interests, travel pace, and departure city. It made no tool calls and gave no itinerary. The CLI used `unverified` with verification `skipped`.

The answer helped the user supply missing details. The formal `clarification` status and saved follow-up state were absent, so this run did not pass the structured clarification check. No follow-up was sent because this turn did not open an active clarification.

## What the traces show

1. `input_validation` accepted all three messages. `intent_classification` marked the two full requests as `travel_plan` and the short message as `general`.
2. `request_parsing` succeeded for both trip requests. Each `tool_requested` event shows which action the model selected and in which iteration.
3. `argument_validation` and `guardrail_decision` came before dispatch. Istanbul call 3 had valid argument format but failed the trip interest rule. It has no `tool_execution_started` event.
4. `tool_execution_succeeded` and `state_updated` show that the agent saved places, then used its checked state to create the cost and itinerary. In Paris, it also saved weather. Istanbul's second search produced `state_preserved` because the saved place count stayed at 10.
5. Both trip traces show the final model reply, `final_itinerary_verification` with `passed`, and `execution_finished` with `completed`. The third trace shows verification skipped and `unverified` at the end.

These are observable CLI events and displayed results. The live records contain no raw model reasoning, provider URLs, authentication headers, or keys. The costs are planning allocations. They do not confirm live prices, and the plans do not check opening hours. Forecast values reflect the time of the run.

The Stage 5 guardrail challenge, technical defense, paper talk, final commit, and final submission are pending.

