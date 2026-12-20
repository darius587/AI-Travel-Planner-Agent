# Semester Week 17 Progress Report

## Completed Work

During Week 17, I completed the final version of my AI Travel Planner Agent.

- Reviewed the complete project source code.
- Reviewed the agent workflow, tools, state, guardrails, and execution logs.
- Ran all existing project tests.
- Improved API key protection in settings, HTTP logs, and error messages.
- Added six new security regression tests.
- Passed all 298 Python tests and 10 Node starter tests.
- Checked all project dependencies.
- Completed the final project README.
- Saved the original instructor requirements in a separate file.
- Fixed the A-level declaration format in the project proposal.
- Completed the final project report.
- Tested three requests using live services.
- Demonstrated the autonomous agent workflow.
- Passed all 22 controlled guardrail challenge cases.
- Recorded final test results and execution evidence.
- Reviewed the research paper presentation.
- Prepared for the final project demonstration and technical defense.

I followed the Week 17 course rules in [COURSE_REQUIREMENTS.md](../COURSE_REQUIREMENTS.md).

## Important Commits

**Branch:** `feature/week-17-final`

**Starting commit:** `6477323`

**Commit 1:** `3c57e59`

**Message:** `fix: improve credential protection and agent reliability`

**Commit 2:** `5f50509`

**Message:** `docs: finalize README and course requirements`

**Commit 3:** `8a2798a`

**Message:** `docs: add week 17 evaluation and demonstration evidence`

Main updated and added files:

- `.env.example`
- `src/agent.py`
- `src/config.py`
- `src/llm_client.py`
- `src/llm_json.py`
- `src/main.py`
- `src/reliability.py`
- `src/tools/provider.py`
- `src/tools/registry.py`
- `tests/test_credential_protection.py`
- `README.md`
- `COURSE_REQUIREMENTS.md`
- `reports/proposal.md`
- `reports/evidence/week-17-demonstration.md`
- `reports/evidence/week-17-guardrail-challenge.md`
- `reports/evidence/week-17-guardrail-traces.jsonl`
- `reports/evidence/week-17-live-executions.jsonl`
- `reports/evidence/week-17-test-results.md`
- `reports/final-report.md`
- `reports/week-17.md`

## Current Functionality

The AI Travel Planner Agent can understand travel requests, select tools, and create a checked day-by-day travel plan.

The final project uses a Python command-line interface (CLI).

The agent uses four tools:

1. `search_places()` — finds tourist places.
2. `get_weather()` — gets weather forecasts.
3. `estimate_cost()` — calculates budget allocations.
4. `optimize_itinerary()` — creates a travel itinerary.

The agent uses an LLM to understand the user's goal and select the next action.

Python checks the user request, tool names, tool arguments, and execution limits before running tools.

The agent saves tool results in its state. It uses these results to select the next action and complete the travel plan.

### Security and Credential Protection

During Week 17, I improved the protection of API keys and other sensitive information.

- Protected API keys in settings objects.
- Protected sensitive information in HTTP logs.
- Replaced raw provider errors with safe error messages.
- Protected sensitive information during model response repair.
- Added six security regression tests.
- Kept the safe execution tracing system.

The real `.env` file is ignored by Git. The `.env.example` file shows the required configuration without real API keys.

### Reliability and Execution Limits

| Setting | Limit |
|---|---:|
| Agent iterations | 12 |
| Tool calls | 10 |
| Shared execution deadline | 120 seconds |
| Consecutive tool failures | 3 |
| Model output | 2,048 tokens |
| Model response size | 512 KiB |
| Provider response size | 1 MiB |

The agent uses limited retries for temporary errors. It stops when an execution limit or deadline is reached.

The agent also stops starting new work after cancellation. It keeps useful checked results when possible.

### Final Execution Status

| Status | Description |
|---|---|
| `completed` | The travel plan passed the required checks. |
| `partial` | Some useful checked results are available, but the plan is incomplete. |
| `failed` | No useful checked travel results are available. |
| `unverified` | A general answer was not verified by travel tools. |
| `clarification` | The agent needs more information from the user. |

The final status helps the user understand whether the travel plan is complete and verified.

### Automated Test Results

| Stage | Python tests passed / total | Node tests passed / total | New Python test cases |
|---|---:|---:|---:|
| Week 17 baseline | 292 / 292 | 10 / 10 | 0 |
| Security improvements | 298 / 298 | 10 / 10 | 6 |
| Final evaluation | 298 / 298 | 10 / 10 | 0 |

Final test results:

| Test suite | Total | Passed | Failed | Skipped | Time |
|---|---:|---:|---:|---:|---:|
| Python travel agent | 298 | 298 | 0 | 0 | 5.72 s |
| Node.js course tests | 10 | 10 | 0 | 0 | 92.33 ms |
| Total | 308 | 308 | 0 | 0 | — |

Commands:

- `python -m pytest -q`
- `npm test`
- `python -m pip check`

Final Python result: `298 passed in 5.72s`.

All 10 Node starter tests also passed.

The dependency check returned `No broken requirements found.`

The proposal validator, Week 17 report validator, and repository validator also passed during the documentation stage.

The final automated test runs had zero failed tests and zero skipped tests.

The automated tests use mocked providers, test inputs, and local HTTP tests. They do not need live provider access.

The controlled guardrail challenge and live demonstrations are separate from the 308 automated tests.

### Project Test Progress

| Week | Python tests passed |
|---|---:|
| Week 14 | 65 |
| Week 15 | 255 |
| Week 16 | 292 |
| Week 17 | 298 |

The project now has 233 more Python tests than it had at the end of Week 14.

These tests help check the agent's functionality, reliability, security, and guardrails.

### Autonomous Workflow Demonstration

I tested the final agent using three live CLI requests.

The agent used the configured language model, Geoapify, and Open-Meteo during the travel demonstrations.

| Metric | Istanbul trip | Paris trip |
|---|---|---|
| Duration | 3 days | 5 days |
| Budget | 500 USD | 1,000 USD |
| Interests | Historical places and local food | Museums and historical places |
| Execution time | 27.510 s | 32.647 s |
| Agent iterations | 6 | 4 |
| Proposed tool calls | 6 | 4 |
| Executed tool calls | 5 | 4 |
| Itinerary stops | 9 | 10 |
| Allocated budget | 499.99 USD | 1,000 USD |
| Status | `completed` | `completed` |
| Final verification | PASS | PASS |

#### Demonstration 1 — Istanbul

The user requested a three-day trip to Istanbul with a budget of 500 USD.

The agent selected the tools, searched for places, calculated the budget, and created a travel plan.

One search was blocked because its interests did not match the user's request. The agent continued with a valid search.

The final itinerary had nine stops and an allocated budget of 499.99 USD.

The final plan passed verification. However, it did not include a food stop even though the user requested local food.

#### Demonstration 2 — Paris

The user requested a five-day trip to Paris from 21 to 25 December 2026 with a budget of 1,000 USD.

The agent selected all four tools:

1. `search_places()`
2. `get_weather()`
3. `estimate_cost()`
4. `optimize_itinerary()`

The agent received weather forecasts for all five requested dates.

The final itinerary had ten stops and an allocated budget of 1,000 USD.

The final plan passed verification.

#### Demonstration 3 — Missing Travel Information

The user entered: "I want to travel."

| Metric | Result |
|---|---|
| Execution time | 3.965 s |
| Agent iterations | 1 |
| Tool calls | 0 |
| Status | `unverified` |

The agent asked the user for more travel information without running tools.

The model classified the request as a general question. For this reason, the CLI did not enter its formal clarification state.

This test showed a limitation of model-based request classification.

### Guardrail Challenge

I prepared and ran 22 controlled guardrail challenge cases.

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

The four mandatory A-level guardrails were also covered.

| Guardrail | Expected behavior | Actual result | Status |
|---|---|---|---|
| Prompt injection in untrusted content | Protect the user's goal and tool permissions. | Untrusted content could not change the workflow. | PASS |
| Repeated tool failure | Stop after repeated failures and keep useful results. | The agent stopped safely and kept valid cost data when available. | PASS |
| Unauthorized or unapproved action | Block unknown and unauthorized tools. | Unknown actions and invalid tool arguments were blocked. | PASS |
| Execution limit reached | Stop when the execution limit is reached. | The agent stopped at its configured limits. | PASS |

I also tested a new mixed-call scenario.

The agent received a valid cost tool call and an unauthorized action. It executed the valid cost tool, blocked the unauthorized action, and stopped before the next call when the tool call limit was reached.

The agent returned a partial result and kept the useful cost information.

These results show that the guardrails worked in the tested cases. They do not prove complete protection against every possible attack.

The instructor's unseen guardrail challenge is still pending.

### Execution Tracing and Evaluation Evidence

The agent records safe execution information, including:

- Tool calls.
- Tool execution results.
- Blocked actions.
- Errors and retries.
- Execution limits.
- Final verification results.
- Final execution status.
- Stop reason.
- Execution time.

The Week 17 execution evidence contains:

| Evidence type | Records |
|---|---:|
| Live execution records | 3 |
| Controlled guardrail execution records | 23 |
| Total | 26 |

There are 23 controlled execution records for 22 challenge cases because one clarification case uses two conversation turns.

The execution logs do not store raw prompts, API keys, or private model reasoning.

The final evaluation evidence is available in:

- [Week 17 test results](evidence/week-17-test-results.md)
- [Live demonstration report](evidence/week-17-demonstration.md)
- [Live execution log](evidence/week-17-live-executions.jsonl)
- [Guardrail challenge report](evidence/week-17-guardrail-challenge.md)
- [Guardrail execution log](evidence/week-17-guardrail-traces.jsonl)

### Research Paper Presentation

During Week 16, I prepared an eight-slide presentation about the research paper Capability-Grounded Agentic Planning (CGAP).

During Week 17, I reviewed the presentation and prepared for the final research paper defense.

The presentation explains:

- The research problem.
- The CGAP method.
- The planning algorithm.
- The experiments and results.
- The connection between CGAP and my project.

Both CGAP and my AI Travel Planner Agent use an LLM, tools, and result verification.

CGAP uses a classical planner with PDDL. My agent uses Python rules and its own workflow.

My project does not implement the full CGAP method.

- [Research paper selection](paper-selection.md)
- [Original research paper](https://arxiv.org/abs/2610.41040)
- [Research paper presentation](CGAP_Presentation.pptx)

The presentation is prepared, but the final presentation to the instructor is still pending.

### Final Project Documentation

I completed the final project documentation.

The project README explains the project goal, installation, configuration, architecture, tools, tests, guardrails, and demonstration steps.

I saved the original instructor requirements in a separate file.

- [Final project README](../README.md)
- [Course requirements](../COURSE_REQUIREMENTS.md)
- [Final project report](final-report.md)
- [Project proposal](proposal.md)

### Final Project Submission

**Project name:** AI Travel Planner Agent

**Selected difficulty:** A — Advanced

**Final interface:** Python CLI

**Repository:** https://github.com/darius587/AI-Travel-Planner-Agent

| Requirement | Status |
|---|---|
| Final source code | Completed |
| Final README | Completed |
| Complete test results | Completed |
| Final repository URL | Identified |
| Final commit hash | Pending final commit and merge |
| Working demonstration | Tested |
| Technical defense | Pending |
| Research paper presentation | Prepared |
| Autonomous workflow demonstration | Tested |
| Controlled guardrail challenge | 22 / 22 passed |
| Instructor's unseen guardrail challenge | Pending |

The final repository push, merge to the main branch, and submission are pending.

## Problems Encountered

- Settings objects could show API keys.
- HTTP debug logs could contain sensitive information.
- Raw provider errors could expose private values.
- The course validator rejected the proposal because of its Markdown format.
- The original README described the course instead of the project.
- A short travel request could be classified as a general question.
- The Istanbul itinerary did not include a food stop.
- Blocking network requests could delay cancellation.
- Live tools depended on network access and available providers.

## Solutions

- Protected API keys in settings objects.
- Suppressed raw HTTP transport logs during requests.
- Replaced raw provider errors with safe messages.
- Added six security regression tests.
- Fixed the A-level declaration format in the proposal.
- Created a final project README.
- Saved the original instructor requirements in a separate file.
- Tested normal travel requests using live services.
- Tested the clarification workflow using controlled model responses.
- Ran 22 controlled guardrail challenge cases.
- Recorded final test results and safe execution evidence.
- Reviewed the complete project documentation.

After the security improvements, all 298 Python tests and 10 Node starter tests passed.

Some limitations still remain:

- The model may misunderstand some free-form requests.
- The itinerary checks do not require a stop for every user interest.
- Blocking network calls may delay cancellation or deadline handling.
- Weather forecasts are only available for a limited date range.
- Budget allocations are estimates, not confirmed travel prices.
- Live tools need a working network and available providers.

## What I Learned

During this week, I learned how to prepare an AI agent for final project submission.

I learned that security is important even when all existing tests pass. API keys and private information must be protected in settings, logs, and error messages.

I also learned how to demonstrate an autonomous agent workflow and test its guardrails.

The final verification system helps the agent check its travel plans before showing the results to the user.

Automated tests, live demonstrations, and execution traces help developers understand how an AI agent works.

I also learned that good documentation helps other users install, run, test, and understand a project.

## Next Week

Week 17 is the final development week of the semester project.

The remaining tasks are:

- Create the final documentation commit.
- Push the final branch to GitHub.
- Merge the final branch into main.
- Record the final commit hash.
- Submit the final project.
- Present the research paper.
- Demonstrate the autonomous agent workflow.
- Complete the instructor's guardrail challenge.
- Complete the final technical defense.
