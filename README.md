# QA Platform

AI-assisted QA automation platform: a shared retrieval layer (**REX**), scheduled QA agents and
language-agnostic **quality gates**. Agents run as scheduled jobs (GitHub Actions cron), not
always-on services, and every model call goes through a LiteLLM-compatible gateway for budgets
and governance.

| Capability | Module | Entry point |
| --- | --- | --- |
| TMS hygiene: daily creation digest, 20–30% high/critical rule, automation gaps | `agents/tms_analysis.py` | `qa tms-report` |
| Sprint metrics: high/critical regression coverage, velocity trend | `agents/sprint_report.py` | `qa sprint-report` |
| CI failure clustering by error signature, linked to existing tickets | `agents/ci_clustering.py` | `qa ci-report` |
| Auto-rerun: flaky vs backend-suspect vs real failures | `agents/auto_rerun.py` | `qa rerun-trigger`, `qa rerun-classify` |
| Requirements impact analysis (sprint tickets, per-PR) + eval harness | `agents/impact_analysis.py`, `impact_eval.py` | `qa impact` |
| AI-drafted low-complexity tests as human-reviewed PRs | `agents/auto_author.py` | `qa author` |
| Quality gates: status file, skip planner, TMS sync | `gates/` | `qa gates-run`, `gates-check`, `gates-sync` |
| REX: collectors, embeddings, vector store, ticket↔case↔failure links | `rex/` | `qa collect` |

## MVP demo

`qa demo --out demo-out` runs the real agents on seeded sample data (offline, no credentials) and writes `demo-out/dashboard.html` plus a `status.json` gate file.

![MVP dashboard on sample data](docs/img/mvp-dashboard.png)

## Quick start

```bash
pip install -e ".[dev]"
ruff check . && pytest
qa --help
```

Configuration is environment-only (see `src/qa_platform/config.py`): `TMS_URL`, `TMS_TOKEN`,
`JIRA_URL`, `JIRA_USER`, `JIRA_TOKEN`, `GITHUB_REPOSITORY`, `GITHUB_TOKEN`, `LLM_GATEWAY_URL`,
`LLM_GATEWAY_KEY`, `LLM_MODEL`, `SLACK_WEBHOOK_URL`, `QA_DATA_DIR`. Without a Slack webhook,
reports print to the console; without an LLM gateway the impact agent uses heuristics only.

## Design rules

- **Data out, not code in.** Gates write a JSON status file; consuming workflows decide what to skip.
- **Skips must be trustworthy.** Tests are skipped only on an explicit, fresh `fail`. A crashed
  check is `error`, missing or stale data means *run the tests*, so regressions are never masked.
- **The LLM only raises risk.** Impact analysis has deterministic signals as a floor; a model
  saying "nothing broken" cannot downgrade them. Evaluate prompt changes with `impact_eval`.
- **Humans review AI tests.** The author agent opens labelled PRs with reviewers and never merges.

See [docs/architecture.md](docs/architecture.md) and [docs/quality-gates.md](docs/quality-gates.md).

## Known limitations

- The default embedder is a deterministic hashing embedder (no model needed); swap in a
  gateway-backed `Embedder` for semantic retrieval quality.
- The TMS client targets a generic REST shape (`/cases`, `/results/skip`, `/results/unskip`);
  adapt `sources/tms.py` to your TMS.
- Vector store / REX tenancy (shared vs QA-local) is an open question.
- Ownership of a red gate shared by several teams is a process decision, not encoded here.
