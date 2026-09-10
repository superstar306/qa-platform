"""Test management system client (generic REST TMS)."""

from __future__ import annotations

from typing import Any

from qa_platform.http import JsonClient
from qa_platform.models import Complexity, Priority, TestCase


def parse_case(raw: dict[str, Any]) -> TestCase:
    return TestCase(
        id=str(raw["id"]),
        title=raw["title"],
        feature=raw.get("feature", "unknown"),
        author=raw.get("author", "unknown"),
        created=raw.get("created", "")[:10],
        priority=Priority(str(raw.get("priority", "medium")).lower()),
        complexity=Complexity(str(raw.get("complexity", "medium")).lower()),
        automated=bool(raw.get("automated", False)),
        tickets=tuple(raw.get("tickets", ())),
    )


class TmsClient:
    def __init__(self, http: JsonClient):
        self.http = http

    @classmethod
    def from_settings(cls, url: str, token: str) -> TmsClient:
        return cls(JsonClient(url, {"Authorization": f"Bearer {token}"}))

    def cases_created_since(self, since: str) -> list[TestCase]:
        data = self.http.get(f"/cases?created_after={since}")
        return [parse_case(c) for c in data["items"]]

    def all_cases(self) -> list[TestCase]:
        return self.cases_created_since("1970-01-01")

    def mark_skipped(self, case_ids: list[str], reason: str) -> None:
        self.http.post("/results/skip", {"cases": case_ids, "reason": reason})

    def clear_skipped(self, case_ids: list[str]) -> None:
        self.http.post("/results/unskip", {"cases": case_ids})
