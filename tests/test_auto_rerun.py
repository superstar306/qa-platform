import pytest

from fakes import FakeHttp
from qa_platform.agents import auto_rerun as ar
from qa_platform.models import CiFailure
from qa_platform.sources.github import GitHubClient


def f(test_id, msg="boom", attempt=1):
    return CiFailure("r1", test_id, "api", msg, attempt)


def test_classify_splits_flaky_broken_and_backend():
    first = [f("1"), f("2"), f("3"), f("4"), f("5")]
    second = [
        f("3", "membership plan 1 inactive", 2),
        f("4", "membership plan 2 inactive", 2),
        f("5", "selector missing", 2),
    ]
    result = ar.classify(first, second, backend_min=2)
    assert result.flaky == ("1", "2")
    assert list(result.backend.values()) == [("3", "4")]
    assert result.broken == ("5",)
    assert result.affected == 5


def test_new_failures_on_second_attempt_are_ignored():
    result = ar.classify([f("1")], [f("9", attempt=2)])
    assert result.flaky == ("1",) and result.affected == 1


def test_wait_polls_until_completed():
    states = iter(["in_progress", "in_progress", "completed"])
    http = FakeHttp(
        {"/repos/o/r/actions/runs/7": lambda p: {"status": next(states), "run_attempt": 2}}
    )
    sleeps = []
    ar.wait_for_attempt(GitHubClient(http, "o/r"), "7", 2, poll=5, sleep=sleeps.append)
    assert sleeps == [5, 5]


def test_wait_times_out():
    http = FakeHttp({"/repos/o/r/actions/runs/7": {"status": "in_progress", "run_attempt": 1}})
    with pytest.raises(TimeoutError):
        ar.wait_for_attempt(
            GitHubClient(http, "o/r"), "7", 2, poll=10, timeout=20, sleep=lambda s: None
        )


def test_orchestrate_triggers_rerun_then_classifies():
    http = FakeHttp(
        {
            "/repos/o/r/actions/runs/7/rerun-failed-jobs": None,
            "/repos/o/r/actions/runs/7": {"status": "completed", "run_attempt": 2},
        }
    )
    attempts = {1: [f("1"), f("2")], 2: [f("2", attempt=2)]}
    result = ar.orchestrate(
        GitHubClient(http, "o/r"), "7", lambda run, n: attempts[n], sleep=lambda s: None
    )
    assert result.flaky == ("1",) and result.broken == ("2",)
    assert ("POST", "/repos/o/r/actions/runs/7/rerun-failed-jobs", None) in http.calls


def test_orchestrate_skips_rerun_when_green():
    http = FakeHttp({})
    result = ar.orchestrate(GitHubClient(http, "o/r"), "7", lambda run, n: [])
    assert result.affected == 0 and http.calls == []


def test_report_lists_backend_suspects():
    result = ar.RerunResult(("1",), {"abc": ("2", "3")}, ("4",))
    text = ar.build_report(result, 4).render()
    assert "Flaky (passed on rerun): 1" in text and "backend-suspect `abc`: 2" in text
