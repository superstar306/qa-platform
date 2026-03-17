"""Test doubles shared across test modules."""

from __future__ import annotations


class FakeHttp:
    """Records requests and replies from a path-prefix routing table."""

    def __init__(self, routes: dict[str, object]):
        self.routes = routes
        self.calls: list[tuple[str, str, object]] = []

    def request(self, method, path, body=None):
        self.calls.append((method, path, body))
        for prefix, reply in self.routes.items():
            if path.startswith(prefix):
                return reply(path) if callable(reply) else reply
        raise AssertionError(f"unrouted {method} {path}")

    def get(self, path):
        return self.request("GET", path)

    def post(self, path, body=None):
        return self.request("POST", path, body)
