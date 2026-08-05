import pytest

from qa_platform.agents import impact_analysis as ia
from qa_platform.agents.impact_analysis import Impact
from qa_platform.agents.impact_eval import Labelled, evaluate
from qa_platform.models import Complexity, Priority, PullRequest, TestCase, Ticket
from qa_platform.rex import collectors
from qa_platform.rex.embedder import HashingEmbedder
from qa_platform.rex.retrieval import Rex
from qa_platform.rex.store import RexStore


class StubLlm:
    def __init__(self, impact="none", reason=""):
        self.reply = f'{{"impact": "{impact}", "reason": "{reason}"}}'

    def complete(self, system, prompt):
        return self.reply


@pytest.fixture
def rex():
    store = RexStore(":memory:", HashingEmbedder())
    collectors.collect_cases(
        store,
        [
            TestCase(
                "1",
                "Create NPD user via signup form",
                "enrol",
                "a",
                "2026-07-01",
                Priority.HIGH,
                Complexity.LOW,
            )
        ],
    )
    return Rex(store)


def test_ticket_with_attribute_change_is_high(rex):
    t = Ticket("QA-1", "Rename signup form attribute", "Remove old field and replace selector")
    v = ia.analyze_ticket(t, rex)
    assert v.impact is Impact.HIGH and "tc:1" in v.related_cases


def test_ticket_without_signals_is_none(rex):
    assert ia.analyze_ticket(Ticket("QA-2", "Update copyright year"), rex).impact is Impact.NONE


def test_llm_can_raise_but_never_lower(rex):
    quiet = Ticket("QA-3", "Update copyright year")
    assert ia.analyze_ticket(quiet, rex, StubLlm("high", "shared footer")).impact is Impact.HIGH
    loud = Ticket("QA-4", "Rename attribute and remove field")
    assert ia.analyze_ticket(loud, rex, StubLlm("none")).impact is Impact.HIGH


def test_pr_touching_surface_with_signals_is_high(rex):
    pr = PullRequest(8, "Rename data-testid on signup", "val", files=("web/src/Signup.tsx",))
    assert ia.analyze_pr(pr, rex).impact is Impact.HIGH


def test_pr_that_updates_framework_is_noted(rex):
    pr = PullRequest(9, "Fix pages", "val", files=("tests/pages/user.py",))
    v = ia.analyze_pr(pr, rex)
    assert v.impact is Impact.NONE and any("QA framework" in r for r in v.reasons)


def test_docs_only_pr_is_none(rex):
    pr = PullRequest(10, "Docs", "val", files=("README.md",))
    assert ia.analyze_pr(pr, rex).impact is Impact.NONE


def test_report_ranks_high_first(rex):
    vs = [
        ia.analyze_ticket(Ticket("A-1", "Update copyright"), rex),
        ia.analyze_ticket(Ticket("A-2", "Rename attribute and remove field"), rex),
    ]
    text = ia.build_report(vs).render()
    assert "1 of 2" in text and "[HIGH] A-2" in text


def test_eval_harness_reports_misses(rex):
    dataset = [
        Labelled(Ticket("E-1", "Rename attribute and remove field"), Impact.HIGH),
        Labelled(Ticket("E-2", "Update copyright"), Impact.NONE),
        Labelled(
            Ticket("E-3", "Tweak onboarding copy for consent"), Impact.LOW
        ),  # no signal -> miss
    ]
    result = evaluate(dataset, lambda t: ia.analyze_ticket(t, rex))
    assert result.missed == ("E-3",) and not result.passed and result.noisy == ()
