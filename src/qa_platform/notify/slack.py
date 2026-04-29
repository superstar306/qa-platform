"""Slack incoming-webhook notifier."""

from __future__ import annotations

from typing import Protocol

from qa_platform.http import JsonClient


class Notifier(Protocol):
    def send(self, text: str) -> None: ...


class SlackNotifier:
    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url
        self.http = JsonClient("")

    def send(self, text: str) -> None:
        self.http.post(self.webhook_url, {"text": text})


class ConsoleNotifier:
    """Fallback used when no webhook is configured (local runs, dry runs)."""

    def send(self, text: str) -> None:
        print(text)


def notifier_from(webhook_url: str) -> Notifier:
    return SlackNotifier(webhook_url) if webhook_url else ConsoleNotifier()
