import pytest

from qa_platform.models import CiFailure, Complexity, Priority, PullRequest, TestCase, Ticket
from qa_platform.rex import collectors
from qa_platform.rex.embedder import HashingEmbedder
from qa_platform.rex.retrieval import Rex
from qa_platform.rex.store import RexStore


@pytest.fixture
def store():
    return RexStore(":memory:", HashingEmbedder())


def test_ticket_keys_extracts_unique_sorted():
    assert collectors.ticket_keys("fix QA-12 and ABC-3, also QA-12") == ["ABC-3", "QA-12"]


def test_collect_cases_links_tickets(store):
    case = TestCase(
        "1",
        "Create NPD user",
        "enrol",
        "ann",
        "2026-03-01",
        Priority.HIGH,
        Complexity.LOW,
        tickets=("QA-5",),
    )
    assert collectors.collect_cases(store, [case]) == 1
    assert store.linked("jira:QA-5", "covers") == ["tc:1"]
    assert store.get("tc:1").meta["priority"] == "high"


def test_collect_prs_links_ticket_from_title(store):
    pr = PullRequest(4, "QA-9 rename attribute", "val", files=("pages/user.py",))
    collectors.collect_pull_requests(store, [pr])
    assert store.linked("jira:QA-9", "implemented_by") == ["pr:4"]


def test_collect_failures_links_case(store):
    collectors.collect_failures(store, [CiFailure("r1", "42", "api", "timeout")])
    assert store.linked("tc:42", "failed_as") == ["ci:r1:42:1"]


def test_rex_context_expands_neighbours_within_budget(store):
    collectors.collect_tickets(store, [Ticket("QA-5", "NPD enrolment flow")])
    case = TestCase(
        "1",
        "Create NPD user",
        "enrol",
        "ann",
        "2026-03-01",
        Priority.HIGH,
        Complexity.LOW,
        tickets=("QA-5",),
    )
    collectors.collect_cases(store, [case])
    ctx = Rex(store).context("create NPD user", k=1)
    assert "tc:1" in ctx and "jira:QA-5" in ctx
    assert len(Rex(store).context("create NPD user", max_chars=10)) == 10
