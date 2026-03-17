from fakes import FakeHttp
from qa_platform.models import Complexity, Priority
from qa_platform.sources.github import GitHubClient
from qa_platform.sources.jira import JiraClient
from qa_platform.sources.tms import TmsClient


def test_tms_parses_cases():
    http = FakeHttp(
        {
            "/cases": {
                "items": [
                    {
                        "id": 7,
                        "title": "Create NPD user",
                        "feature": "enrol",
                        "author": "ann",
                        "created": "2026-01-02T10:00:00Z",
                        "priority": "Critical",
                        "complexity": "LOW",
                    }
                ]
            }
        }
    )
    [case] = TmsClient(http).cases_created_since("2026-01-01")
    assert case.priority is Priority.CRITICAL and case.complexity is Complexity.LOW
    assert case.created == "2026-01-02"


def test_tms_mark_skipped_posts_reason():
    http = FakeHttp({"/results/skip": None})
    TmsClient(http).mark_skipped(["1", "2"], "backend down")
    assert http.calls[-1] == (
        "POST",
        "/results/skip",
        {"cases": ["1", "2"], "reason": "backend down"},
    )


def test_jira_parses_ticket():
    issue = {
        "key": "QA-1",
        "fields": {
            "summary": "s",
            "sprint": {"name": "S5"},
            "components": [{"name": "api"}],
            "created": "2026-02-01T00:00:00.000+0000",
        },
    }
    http = FakeHttp({"/rest/api/2/search": {"issues": [issue]}})
    [t] = JiraClient(http).sprint_tickets("S5")
    assert t.key == "QA-1" and t.components == ("api",) and t.sprint == "S5"


def test_github_open_prs_include_files():
    http = FakeHttp(
        {
            "/repos/o/r/pulls?": [{"number": 3, "title": "t", "user": {"login": "val"}}],
            "/repos/o/r/pulls/3/files": [{"filename": "a.py"}],
        }
    )
    [pr] = GitHubClient(http, "o/r").open_pull_requests()
    assert pr.author == "val" and pr.files == ("a.py",)


def test_github_rerun_endpoint():
    http = FakeHttp({"/repos/o/r/actions/runs/9/rerun-failed-jobs": None})
    GitHubClient(http, "o/r").rerun_failed(9)
    assert http.calls[-1][0] == "POST"
