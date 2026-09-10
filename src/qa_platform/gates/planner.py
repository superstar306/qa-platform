"""Consumer side of quality gates: decide what to run or skip from a status file.

Trust rules (so real regressions are never masked as "skipped"):
  * skip only on an explicit, fresh `fail`;
  * `error`, missing or stale gate data means run the tests and warn.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from qa_platform.gates.status import ERROR, FAIL, GateStatus, StatusFile
from qa_platform.models import Report
from qa_platform.sources.tms import TmsClient

DEFAULT_MAX_AGE = timedelta(hours=26)  # daily cron plus slack


@dataclass(frozen=True)
class Project:
    name: str
    requires: tuple[str, ...]  # gate names this project's tests depend on


@dataclass(frozen=True)
class Decision:
    project: str
    run: bool
    reason: str = ""
    blocking: tuple[str, ...] = ()
    warnings: tuple[str, ...] = field(default_factory=tuple)


def skip_reason(name: str, gate: GateStatus) -> str:
    impact = f" — {gate.affected_cases:,} cases affected" if gate.affected_cases else ""
    return f"gate '{name}' failed: {gate.reason}{impact} (owner: {gate.owner})"


def is_stale(status: StatusFile, now: datetime, max_age: timedelta) -> bool:
    if not status.generated_at:
        return True
    return now - datetime.fromisoformat(status.generated_at) > max_age


def plan(
    status: StatusFile,
    projects: list[Project],
    now: datetime | None = None,
    max_age: timedelta = DEFAULT_MAX_AGE,
) -> list[Decision]:
    now = now or datetime.now(UTC)
    stale = is_stale(status, now, max_age)
    decisions = []
    for project in projects:
        warnings: list[str] = []
        if stale:
            warnings.append("status file is stale; running tests")
        blocking: list[str] = []
        for gate_name in project.requires:
            gate = status.gates.get(gate_name)
            if gate is None:
                warnings.append(f"gate '{gate_name}' missing from status file")
            elif gate.state == ERROR:
                warnings.append(f"gate '{gate_name}' errored: {gate.reason}")
            elif gate.state == FAIL and not stale:
                blocking.append(gate_name)
        if blocking:
            reason = "; ".join(skip_reason(n, status.gates[n]) for n in blocking)
            decisions.append(
                Decision(project.name, False, reason, tuple(blocking), tuple(warnings))
            )
        else:
            decisions.append(Decision(project.name, True, "", (), tuple(warnings)))
    return decisions


def sync_tms(
    status: StatusFile, tms: TmsClient, previously_skipped: dict[str, list[str]]
) -> dict[str, list[str]]:
    """Mark cases of red gates as skipped(reason); re-enable cases of recovered gates.

    Returns the new gate -> skipped-case-ids mapping to persist for the next run.
    """
    current: dict[str, list[str]] = {}
    for name, gate in status.failing().items():
        if gate.affected_case_ids:
            tms.mark_skipped(list(gate.affected_case_ids), skip_reason(name, gate))
            current[name] = list(gate.affected_case_ids)
    for name, ids in previously_skipped.items():
        gate = status.gates.get(name)
        if gate is not None and gate.passed:
            tms.clear_skipped(ids)
        elif name not in current:
            current[name] = ids  # unknown/errored: keep state, never silently re-enable or widen
    return current


def build_report(status: StatusFile) -> Report:
    failing = status.failing()
    lines = [f"{len(status.gates) - len(failing)}/{len(status.gates)} gates green"]
    by_owner: dict[str, list[str]] = {}
    for name, gate in failing.items():
        by_owner.setdefault(gate.owner, []).append(skip_reason(name, gate))
    for owner, items in sorted(by_owner.items()):
        lines.append(f"@{owner}")
        lines.extend(f"  • {i}" for i in items)
    return Report("Quality gates", lines)
