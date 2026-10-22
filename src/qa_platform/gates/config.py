"""Load gate and project definitions from JSON files kept in the shared gates repo.

gates.json:
  [{"name": "npd-user-creation", "owner": "backend",
    "url": "https://api.example.com/health", "expect": 200,
    "affected_cases": 1520, "affected_case_ids": ["101", "102"]}]

projects.json:
  {"projects": [{"name": "mobile", "requires": ["npd-user-creation"]}]}
"""

from __future__ import annotations

import json
from pathlib import Path

from qa_platform.gates.planner import Project
from qa_platform.gates.runner import Gate, http_health_check


def load_gates(path: str | Path) -> list[Gate]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return [
        Gate(
            name=g["name"],
            owner=g["owner"],
            check=http_health_check(g["url"], g.get("expect", 200)),
            affected_case_ids=tuple(g.get("affected_case_ids", ())),
            affected_cases=g.get("affected_cases", 0),
        )
        for g in raw
    ]


def load_projects(path: str | Path) -> list[Project]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return [Project(p["name"], tuple(p["requires"])) for p in raw["projects"]]
