"""Gate status file: the language-agnostic contract between gates and consumers.

Gates only write this JSON; any CI/CD workflow (mobile, frontend, other repos)
reads it and decides what to skip. No shared test framework coupling.

    {
      "schema": 1,
      "generated_at": "2026-09-01T06:00:00+00:00",
      "gates": {
        "npd-user-creation": {
          "passed": false, "state": "fail", "owner": "backend",
          "reason": "membership plan not active", "affected_cases": 1520
        }
      }
    }
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

SCHEMA_VERSION = 1

PASS, FAIL, ERROR = "pass", "fail", "error"


@dataclass(frozen=True)
class GateStatus:
    state: str  # pass | fail | error (the check itself could not run)
    owner: str
    reason: str = ""
    affected_cases: int = 0
    affected_case_ids: tuple[str, ...] = ()

    @property
    def passed(self) -> bool:
        return self.state == PASS


@dataclass
class StatusFile:
    gates: dict[str, GateStatus] = field(default_factory=dict)
    generated_at: str = ""

    def to_json(self) -> str:
        payload = {
            "schema": SCHEMA_VERSION,
            "generated_at": self.generated_at or datetime.now(UTC).isoformat(timespec="seconds"),
            "gates": {
                name: {
                    **asdict(g),
                    "passed": g.passed,
                    "affected_case_ids": list(g.affected_case_ids),
                }
                for name, g in sorted(self.gates.items())
            },
        }
        return json.dumps(payload, indent=2) + "\n"

    @classmethod
    def from_json(cls, text: str) -> StatusFile:
        data = json.loads(text)
        if data.get("schema") != SCHEMA_VERSION:
            raise ValueError(f"unsupported status schema: {data.get('schema')!r}")
        gates = {
            name: GateStatus(
                state=g["state"],
                owner=g["owner"],
                reason=g.get("reason", ""),
                affected_cases=g.get("affected_cases", 0),
                affected_case_ids=tuple(g.get("affected_case_ids", ())),
            )
            for name, g in data["gates"].items()
        }
        return cls(gates, data.get("generated_at", ""))

    def write(self, path: str | Path) -> None:
        Path(path).write_text(self.to_json(), encoding="utf-8")

    @classmethod
    def read(cls, path: str | Path) -> StatusFile:
        return cls.from_json(Path(path).read_text(encoding="utf-8"))

    def failing(self) -> dict[str, GateStatus]:
        return {n: g for n, g in self.gates.items() if g.state == FAIL}
