"""CI failure clustering: group failures by error signature, link to known tickets."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

from qa_platform.models import CiFailure, Report
from qa_platform.rex.retrieval import Rex

_NORMALISERS = [
    (re.compile(r"\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b", re.I), "<uuid>"),
    (re.compile(r"\b0x[0-9a-f]+\b", re.I), "<hex>"),
    (re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(\.\d+)?Z?"), "<ts>"),
    (re.compile(r"(?:[A-Za-z]:)?(?:[\\/][\w.\-]+){2,}"), "<path>"),
    (re.compile(r"\b\d+(\.\d+)?(ms|s)\b"), "<dur>"),
    (re.compile(r"\b\d+\b"), "<n>"),
    (re.compile(r"(['\"]).*?\1"), "<str>"),
    (re.compile(r"\s+"), " "),
]

MIN_TICKET_SCORE = 0.35


def normalise(message: str) -> str:
    """Strip volatile tokens so equal root causes compare equal."""
    first = message.strip().splitlines()[0] if message.strip() else ""
    for pattern, repl in _NORMALISERS:
        first = pattern.sub(repl, first)
    return first.strip().lower()


def signature(message: str) -> str:
    return hashlib.sha1(normalise(message).encode()).hexdigest()[:10]


@dataclass
class Cluster:
    signature: str
    sample: str
    failures: list[CiFailure] = field(default_factory=list)
    ticket: str | None = None

    @property
    def test_ids(self) -> list[str]:
        return sorted({f.test_id for f in self.failures})


def cluster_failures(failures: list[CiFailure]) -> list[Cluster]:
    groups: dict[str, Cluster] = {}
    for f in failures:
        sig = signature(f.message)
        groups.setdefault(sig, Cluster(sig, normalise(f.message)))
        groups[sig].failures.append(f)
    return sorted(groups.values(), key=lambda c: len(c.test_ids), reverse=True)


def link_tickets(clusters: list[Cluster], rex: Rex) -> list[Cluster]:
    for cluster in clusters:
        hits = rex.search(cluster.sample, k=1, kind="ticket")
        if hits and hits[0].score >= MIN_TICKET_SCORE:
            cluster.ticket = hits[0].doc.id.removeprefix("jira:")
    return clusters


def build_report(clusters: list[Cluster], top: int = 10) -> Report:
    total = sum(len(c.test_ids) for c in clusters)
    lines = [f"{total} failing cases in {len(clusters)} clusters"]
    for c in clusters[:top]:
        ticket = c.ticket or "no ticket — needs triage"
        lines.append(f"• {len(c.test_ids)} cases — `{c.sample[:90]}` → {ticket}")
    return Report("CI failure clusters", lines)
