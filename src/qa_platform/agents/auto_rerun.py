"""Auto-rerun engine.

Run 1 is the scheduled CI job. Failures from it trigger a GitHub Actions
"re-run failed jobs"; comparing the two attempts separates:

  * flaky   - failed on attempt 1, passed on attempt 2
  * backend - failed on both attempts and shares an error signature with many
              other cases (one broken dependency taking down a swathe of tests)
  * broken  - failed on both attempts with a signature that is not widespread
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

from qa_platform.agents.ci_clustering import signature
from qa_platform.models import CiFailure, Report
from qa_platform.sources.github import GitHubClient

BACKEND_CLUSTER_MIN = 10  # cases sharing a signature before we call it a backend outage


@dataclass(frozen=True)
class RerunResult:
    flaky: tuple[str, ...]
    backend: dict[str, tuple[str, ...]]  # signature -> case ids
    broken: tuple[str, ...]

    @property
    def affected(self) -> int:
        return len(self.flaky) + sum(len(v) for v in self.backend.values()) + len(self.broken)


def classify(
    first: list[CiFailure], second: list[CiFailure], backend_min: int = BACKEND_CLUSTER_MIN
) -> RerunResult:
    first_ids = {f.test_id for f in first}
    persistent = {f.test_id: f for f in second if f.test_id in first_ids}
    flaky = sorted(first_ids - persistent.keys())

    by_sig: dict[str, list[str]] = {}
    for test_id, f in persistent.items():
        by_sig.setdefault(signature(f.message), []).append(test_id)

    backend = {s: tuple(sorted(ids)) for s, ids in by_sig.items() if len(ids) >= backend_min}
    backend_ids = {i for ids in backend.values() for i in ids}
    broken = sorted(set(persistent) - backend_ids)
    return RerunResult(tuple(flaky), backend, tuple(broken))


def wait_for_attempt(
    github: GitHubClient,
    run_id: str,
    attempt: int,
    poll: float = 30,
    timeout: float = 3600,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    waited = 0.0
    while waited <= timeout:
        status, current = github.run_state(run_id)
        if current >= attempt and status == "completed":
            return
        sleep(poll)
        waited += poll
    raise TimeoutError(f"run {run_id} attempt {attempt} did not complete in {timeout}s")


def orchestrate(
    github: GitHubClient,
    run_id: str,
    fetch_failures: Callable[[str, int], list[CiFailure]],
    **wait_kwargs,
) -> RerunResult:
    """Rerun failed jobs of `run_id` and classify the outcome."""
    first = fetch_failures(run_id, 1)
    if not first:
        return RerunResult((), {}, ())
    github.rerun_failed(run_id)
    wait_for_attempt(github, run_id, 2, **wait_kwargs)
    return classify(first, fetch_failures(run_id, 2))


def build_report(result: RerunResult, first_count: int) -> Report:
    lines = [
        f"First run failures: {first_count}",
        f"Flaky (passed on rerun): {len(result.flaky)}",
        f"Still failing: {result.affected - len(result.flaky)}",
    ]
    for sig, ids in result.backend.items():
        lines.append(f"🔥 backend-suspect `{sig}`: {len(ids)} cases")
    if result.broken:
        lines.append(f"Likely real failures: {len(result.broken)} cases")
    return Report("Auto-rerun summary", lines)
