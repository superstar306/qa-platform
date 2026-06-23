import pytest

from qa_platform.agents import ci_clustering as cc
from qa_platform.models import CiFailure, Ticket
from qa_platform.rex import collectors
from qa_platform.rex.embedder import HashingEmbedder
from qa_platform.rex.retrieval import Rex
from qa_platform.rex.store import RexStore


def fail(test_id, msg, run="r1"):
    return CiFailure(run, test_id, "api", msg)


def test_normalise_strips_volatile_tokens():
    a = "Timeout after 30000ms for user 8812 at 2026-06-01T10:00:00Z"
    b = "Timeout after 45000ms for user 9931 at 2026-06-02T11:30:12Z"
    assert cc.normalise(a) == cc.normalise(b)
    assert cc.signature(a) == cc.signature(b)


def test_different_errors_get_different_signatures():
    assert cc.signature("Timeout waiting for selector") != cc.signature("403 Forbidden")


def test_clusters_sorted_by_affected_cases():
    failures = [
        fail("1", "membership plan 12 not active"),
        fail("2", "membership plan 99 not active"),
        fail("3", "membership plan 7 not active"),
        fail("4", "selector #btn not found"),
        fail("1", "membership plan 12 not active", run="r2"),  # same case, retry
    ]
    clusters = cc.cluster_failures(failures)
    assert [len(c.test_ids) for c in clusters] == [3, 1]


@pytest.fixture
def rex():
    store = RexStore(":memory:", HashingEmbedder())
    collectors.collect_tickets(
        store, [Ticket("BUG-7", "membership plan not active enrolment fails")]
    )
    return Rex(store)


def test_link_tickets_matches_known_issue(rex):
    clusters = cc.cluster_failures(
        [fail("1", "membership plan 3 not active"), fail("2", "totally unrelated gizmo glitch")]
    )
    cc.link_tickets(clusters, rex)
    by_sample = {c.sample: c.ticket for c in clusters}
    assert by_sample["membership plan <n> not active"] == "BUG-7"
    assert by_sample["totally unrelated gizmo glitch"] is None


def test_report_flags_untriaged(rex):
    clusters = cc.link_tickets(cc.cluster_failures([fail("2", "gizmo glitch")]), rex)
    text = cc.build_report(clusters).render()
    assert "1 failing cases in 1 clusters" in text and "needs triage" in text
