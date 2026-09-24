from fakes import FakeHttp
from qa_platform.agents import auto_author as aa
from qa_platform.models import Complexity, Priority, TestCase
from qa_platform.rex.embedder import HashingEmbedder
from qa_platform.rex.retrieval import Rex
from qa_platform.rex.store import RexStore
from qa_platform.sources.github import GitHubClient

GOOD = "```python\ndef test_login_page_loads(page):\n    page.goto('/login')\n```"


class StubLlm:
    def __init__(self, *replies):
        self.replies = list(replies)

    def complete(self, system, prompt):
        return self.replies.pop(0)


def case(i, title="Login page loads", cx=Complexity.LOW, prio=Priority.LOW):
    return TestCase(str(i), title, "auth", "ann", "2026-09-01", prio, cx)


def rex():
    return Rex(RexStore(":memory:", HashingEmbedder()))


def github():
    http = FakeHttp(
        {
            "/repos/o/r/git/ref/heads/main": {"object": {"sha": "abc"}},
            "/repos/o/r/git/refs": {},
            "/repos/o/r/contents/": {},
            "/repos/o/r/pulls/": {},
            "/repos/o/r/pulls": {"number": 41},
            "/repos/o/r/issues/": {},
        }
    )
    return GitHubClient(http, "o/r"), http


def test_validate_rules():
    assert aa.validate("def test_a():\n    pass\n") is None
    assert "syntax" in aa.validate("def test_a(:\n")
    assert "exactly one" in aa.validate("def helper():\n    pass\n")
    assert "secret" in aa.validate("def test_a():\n    password = 'hunter2'\n")


def test_draft_strips_fences_and_names_file():
    draft, problem = aa.draft_case(case(7), rex(), StubLlm(GOOD))
    assert problem is None and draft.path == "tests/e2e/ai/test_login_page_loads_7.py"
    assert draft.code.startswith("def test_login_page_loads")


def test_author_prs_opens_labelled_pr_with_reviewers_and_never_merges():
    gh, http = github()
    opened, rejected = aa.author_prs([case(7)], rex(), StubLlm(GOOD), gh, ["lead-qa"])
    assert opened == [41] and rejected == []
    calls = [(m, p) for m, p, _ in http.calls]
    assert ("PUT", "/repos/o/r/contents/tests/e2e/ai/test_login_page_loads_7.py") in calls
    assert ("POST", "/repos/o/r/issues/41/labels") in calls
    assert ("POST", "/repos/o/r/pulls/41/requested_reviewers") in calls
    assert not any("merge" in p for _, p in calls)


def test_invalid_draft_is_rejected_not_submitted():
    gh, http = github()
    opened, rejected = aa.author_prs([case(7)], rex(), StubLlm("not python ((("), gh, [])
    assert opened == [] and rejected[0][0] == "7"
    assert not any(m == "PUT" for m, _, _ in http.calls)


def test_only_delegable_cases_and_limit_respected():
    gh, _ = github()
    cases = [
        case(1),
        case(2, cx=Complexity.HIGH),
        case(3, prio=Priority.CRITICAL),
        case(4),
        case(5),
    ]
    llm = StubLlm(GOOD, GOOD, GOOD)
    opened, _ = aa.author_prs(cases, rex(), llm, gh, [], limit=2)
    assert len(opened) == 2 and len(llm.replies) == 1
