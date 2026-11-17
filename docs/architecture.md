# Architecture

```
SOURCES            TMS (cases, priority, complexity)   Jira (tickets, sprints)   GitHub (PRs, Actions)
                         │ API pull (daily)                  │                        │
                         ▼                                   ▼                        ▼
REX                collectors → normalise → embed → SQLite vector store + link graph
                   (ticket ↔ test case ↔ CI failure)        rex/collectors.py, store.py, retrieval.py
                         │ retrieval (vector first, then neighbour expansion)
                         ▼
AGENTS (scheduled) tms_analysis · impact_analysis · ci_clustering · auto_rerun · auto_author · sprint_report
                         │ via LiteLLM-compatible gateway (llm/gateway.py)
                         ▼
OUTPUTS            Slack reports · status file (shared gates repo) · PRs to QA framework repos
```

## REX

`collectors.py` turns tickets, test cases, PRs and CI failures into `Document`s, embeds them and
records links (`covers`, `implemented_by`, `failed_as`). `Rex.context()` returns the top hits plus
linked documents within a character budget, so agents send short prompts instead of whole systems.

## Agents

| Agent | Input | Output |
| --- | --- | --- |
| TMS analysis | all cases | per-day digest, over/under-prioritised features, unautomated high/critical, AI-delegable list |
| Sprint report | cases + tickets | coverage % and velocity trend |
| CI clustering | JUnit reports | clusters by normalised error signature, linked to tickets by REX similarity |
| Auto-rerun | attempt 1 + 2 reports | flaky / backend-suspect (≥10 cases, same signature) / real |
| Impact analysis | sprint tickets, open PRs | NONE/LOW/HIGH with reasons and related cases |
| Auto-author | delegable cases | draft PRs (max 5/run), syntax- and secret-checked |

## Scheduling

`.github/workflows/`: `daily-collect` (04:00 UTC), `quality-gates` (05:00 UTC),
`ci-failure-report` (after the `e2e-scheduled` workflow fails), `impact-analysis` (weekly dispatch
plus manual with the sprint name). `ci.yml` lints and tests every PR.

## Risks and mitigations

| Risk | Mitigation in code |
| --- | --- |
| Skip logic masks real regressions | skip only on fresh explicit `fail`; `error`/missing/stale ⇒ run |
| False "nothing broken" impact calls | heuristic floor, LLM can only raise; `impact_eval` reports misses |
| One backend outage floods reports | clusters + backend-suspect threshold |
| AI tests of unknown quality | PR-only, labelled, reviewers requested, never merged by the agent |
