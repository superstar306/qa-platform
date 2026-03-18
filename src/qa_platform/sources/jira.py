"""Jira client: sprint tickets and resolved-ticket history."""

from __future__ import annotations

import base64
from typing import Any
from urllib.parse import quote

from qa_platform.http import JsonClient
from qa_platform.models import Ticket


def parse_ticket(raw: dict[str, Any]) -> Ticket:
    f = raw["fields"]
    return Ticket(
        key=raw["key"],
        summary=f.get("summary", ""),
        description=f.get("description") or "",
        sprint=(f.get("sprint") or {}).get("name", ""),
        status=(f.get("status") or {}).get("name", ""),
        components=tuple(c["name"] for c in f.get("components", [])),
        labels=tuple(f.get("labels", [])),
        created=(f.get("created") or "")[:10],
        resolved=(f.get("resolutiondate") or "")[:10],
    )


class JiraClient:
    def __init__(self, http: JsonClient):
        self.http = http

    @classmethod
    def from_settings(cls, url: str, user: str, token: str) -> JiraClient:
        auth = base64.b64encode(f"{user}:{token}".encode()).decode()
        return cls(JsonClient(url, {"Authorization": f"Basic {auth}"}))

    def search(self, jql: str) -> list[Ticket]:
        data = self.http.get(f"/rest/api/2/search?jql={quote(jql)}&maxResults=200")
        return [parse_ticket(i) for i in data["issues"]]

    def sprint_tickets(self, sprint: str) -> list[Ticket]:
        return self.search(f'sprint = "{sprint}"')

    def resolved_since(self, since: str) -> list[Ticket]:
        return self.search(f'resolved >= "{since}"')
