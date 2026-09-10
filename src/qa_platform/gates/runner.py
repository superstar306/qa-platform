"""Gate runner: execute pre-flight checks and produce a status file.

A check returns (ok, reason). If the check itself raises, the gate is recorded as
`error`, never `fail` - an unreliable check must not cause tests to be skipped, or
real regressions would be masked as "skipped".
"""

from __future__ import annotations

import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

from qa_platform.gates.status import ERROR, FAIL, PASS, GateStatus, StatusFile

Check = Callable[[], tuple[bool, str]]


@dataclass(frozen=True)
class Gate:
    name: str
    owner: str
    check: Check
    affected_case_ids: tuple[str, ...] = ()  # cases that cannot meaningfully run if red
    affected_cases: int = 0  # use when ids are too many to list

    @property
    def impact(self) -> int:
        return self.affected_cases or len(self.affected_case_ids)


def run_gate(gate: Gate) -> GateStatus:
    try:
        ok, reason = gate.check()
    except Exception as exc:  # noqa: BLE001 - any failure of the check itself is an `error`
        return GateStatus(ERROR, gate.owner, f"check crashed: {exc}")
    if ok:
        return GateStatus(PASS, gate.owner)
    return GateStatus(FAIL, gate.owner, reason, gate.impact, gate.affected_case_ids)


def run_gates(gates: list[Gate]) -> StatusFile:
    names = [g.name for g in gates]
    if len(set(names)) != len(names):
        raise ValueError("duplicate gate names")
    return StatusFile({g.name: run_gate(g) for g in gates})


def http_health_check(url: str, expect: int = 200, timeout: float = 10) -> Check:
    """Pre-flight API health check: GET `url` and expect a status code."""

    def check() -> tuple[bool, str]:
        try:
            with urllib.request.urlopen(url, timeout=timeout) as resp:
                status = resp.status
        except urllib.error.HTTPError as exc:
            status = exc.code
        except urllib.error.URLError as exc:
            return False, f"{url} unreachable: {exc.reason}"
        if status != expect:
            return False, f"{url} returned {status}, expected {expect}"
        return True, ""

    return check
