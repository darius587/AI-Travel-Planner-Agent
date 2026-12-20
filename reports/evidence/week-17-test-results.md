# Week 17 Test Results

These results are from the Stage 3 local run on 20 December 2026 (UTC+05:00). The Python tests used the existing project virtual environment.

| Environment | Version |
|---|---|
| Windows NT | 10.0.26300 |
| Python | 3.13.15 |
| pytest | 9.2.0 |
| Node.js | 22.16.0 |

## Commands

Run from the project root in PowerShell.

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q -ra
node --test
.\.venv\Scripts\python.exe -m pip check
```

## Results

| Check | Total | Passed | Failed | Skipped | Runner time | Exit code |
|---|---:|---:|---:|---:|---:|---:|
| Python travel agent | 298 | 298 | 0 | 0 | 6.24 s | 0 |
| Node.js course tests | 10 | 10 | 0 | 0 | 152.2708 ms | 0 |
| Dependency compatibility | — | — | — | — | — | 0 |

Python reported `298 passed in 6.24s`. Node reported ten passing tests and zero cancelled tests. `pip check` reported `No broken requirements found.`

The Python suite grew from 292 to 298 cases after [six credential and privacy regression cases](../../tests/test_credential_protection.py) were added in Stage 2. The Node count stayed at 10. The Python suite tests the travel agent and uses mocks, fake credentials, and local HTTP servers. The Node suite tests the course utilities. These results provide automated evidence. The Week 17 live provider demonstration is pending.

## Submission checks

| Local check | Result |
|---|---|
| `node scripts/validate-proposal.mjs` | Passed, exit code 0 |
| `node scripts/validate-weekly-report.mjs 17` | Passed, exit code 0 |
| `node scripts/validate.mjs` with `REQUIRED_WEEK=17` | Passed, exit code 0 |

These checks confirm that the proposal and weekly reports have the required sections. The instructor reviews the demo, defense, and final submission.

