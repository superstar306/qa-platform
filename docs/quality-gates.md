# Quality gates

Gates are language-agnostic: a job writes `status.json`; any CI/CD workflow reads it.

```json
{
  "schema": 1,
  "generated_at": "2026-09-10T05:00:12+00:00",
  "gates": {
    "npd-user-creation": {
      "passed": false, "state": "fail", "owner": "backend",
      "reason": "membership plan not active", "affected_cases": 1520,
      "affected_case_ids": []
    }
  }
}
```

`state` is `pass`, `fail` or `error` (the check itself could not run). `passed` is true only for `pass`.

## Pipeline

1. `qa gates-run --config gates/gates.json --out status.json --notify` runs pre-flight checks.
2. `qa gates-sync` marks `affected_case_ids` of red gates as *skipped(reason)* in the TMS and
   re-enables them when the gate is green again. Errored gates keep the previous state.
3. Each project's job runs `qa gates-check --project <name>`: exit `0` run, `3` skip (reason on
   stdout as JSON), `2` unknown project. Non-Python consumers can read `status.json` directly.

## Adding a gate

Add an entry to `gates/gates.json` (owner, URL, expected status, affected cases) and list it in the
`requires` of each dependent project in `gates/projects.json`. `tests/test_gate_configs.py`
fails if a project requires an undefined gate. The owning team is responsible for the gate's stability.

## Consumer rules

Skip only when a required gate is `fail` and the file is fresh (< 26h). Anything else runs the tests
and surfaces a warning.
