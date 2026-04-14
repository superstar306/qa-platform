"""Scheduled collectors: pull from sources, normalise to documents, embed, link."""

from __future__ import annotations

import re

from qa_platform.models import CiFailure, PullRequest, TestCase, Ticket
from qa_platform.rex.store import Document, RexStore

_TICKET_KEY = re.compile(r"\b[A-Z][A-Z0-9]+-\d+\b")


def ticket_keys(text: str) -> list[str]:
    return sorted(set(_TICKET_KEY.findall(text)))


def case_document(case: TestCase) -> Document:
    return Document(
        id=f"tc:{case.id}",
        kind="test_case",
        text=f"{case.title}. Feature: {case.feature}.",
        meta={
            "feature": case.feature,
            "author": case.author,
            "created": case.created,
            "priority": case.priority.value,
            "complexity": case.complexity.value,
            "automated": case.automated,
        },
    )


def ticket_document(ticket: Ticket) -> Document:
    return Document(
        id=f"jira:{ticket.key}",
        kind="ticket",
        text=f"{ticket.key} {ticket.summary}. {ticket.description}",
        meta={
            "sprint": ticket.sprint,
            "status": ticket.status,
            "components": list(ticket.components),
            "created": ticket.created,
            "resolved": ticket.resolved,
        },
    )


def pr_document(pr: PullRequest) -> Document:
    return Document(
        id=f"pr:{pr.number}",
        kind="pull_request",
        text=f"{pr.title}. {pr.body}. Files: {' '.join(pr.files)}",
        meta={"author": pr.author, "files": list(pr.files)},
    )


def failure_document(f: CiFailure) -> Document:
    return Document(
        id=f"ci:{f.run_id}:{f.test_id}:{f.attempt}",
        kind="ci_failure",
        text=f"{f.test_id} in {f.job}: {f.message}",
        meta={"run_id": f.run_id, "test_id": f.test_id, "job": f.job, "attempt": f.attempt},
    )


def collect_cases(store: RexStore, cases: list[TestCase]) -> int:
    for case in cases:
        doc = case_document(case)
        store.upsert(doc)
        for key in case.tickets:
            store.link(f"jira:{key}", doc.id, "covers")
    return len(cases)


def collect_tickets(store: RexStore, tickets: list[Ticket]) -> int:
    for ticket in tickets:
        store.upsert(ticket_document(ticket))
    return len(tickets)


def collect_pull_requests(store: RexStore, prs: list[PullRequest]) -> int:
    for pr in prs:
        doc = pr_document(pr)
        store.upsert(doc)
        for key in ticket_keys(f"{pr.title} {pr.body}"):
            store.link(f"jira:{key}", doc.id, "implemented_by")
    return len(prs)


def collect_failures(store: RexStore, failures: list[CiFailure]) -> int:
    for f in failures:
        doc = failure_document(f)
        store.upsert(doc)
        store.link(f"tc:{f.test_id}", doc.id, "failed_as")
    return len(failures)
