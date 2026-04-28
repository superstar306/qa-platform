"""LLM access through a LiteLLM-compatible gateway (OpenAI chat-completions schema).

All model calls go through the gateway so budgets and governance stay central.
"""

from __future__ import annotations

import json
from typing import Any, Protocol

from qa_platform.http import JsonClient


class Llm(Protocol):
    def complete(self, system: str, prompt: str) -> str: ...


class GatewayLlm:
    def __init__(self, http: JsonClient, model: str, max_tokens: int = 1024):
        self.http = http
        self.model = model
        self.max_tokens = max_tokens

    @classmethod
    def from_settings(cls, url: str, key: str, model: str) -> GatewayLlm:
        return cls(JsonClient(url, {"Authorization": f"Bearer {key}"}, timeout=120), model)

    def complete(self, system: str, prompt: str) -> str:
        data = self.http.post(
            "/v1/chat/completions",
            {
                "model": self.model,
                "max_tokens": self.max_tokens,
                "temperature": 0,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
            },
        )
        return data["choices"][0]["message"]["content"]


def complete_json(llm: Llm, system: str, prompt: str) -> Any:
    """Ask for JSON and parse it, tolerating a fenced code block around the payload."""
    text = llm.complete(system + "\nRespond with JSON only.", prompt).strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"model returned non-JSON output: {text[:120]!r}") from exc
