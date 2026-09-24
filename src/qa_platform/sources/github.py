"""GitHub client: pull requests, workflow runs, reruns and failed jobs."""

from __future__ import annotations

import base64
from typing import Any

from qa_platform.http import JsonClient
from qa_platform.models import PullRequest


class GitHubClient:
    def __init__(self, http: JsonClient, repo: str):
        self.http = http
        self.repo = repo

    @classmethod
    def from_settings(cls, repo: str, token: str) -> GitHubClient:
        http = JsonClient(
            "https://api.github.com",
            {"Authorization": f"Bearer {token}", "X-GitHub-Api-Version": "2022-11-28"},
        )
        return cls(http, repo)

    def _p(self, path: str) -> str:
        return f"/repos/{self.repo}{path}"

    def open_pull_requests(self) -> list[PullRequest]:
        prs: list[PullRequest] = []
        for raw in self.http.get(self._p("/pulls?state=open&per_page=100")):
            files = self.http.get(self._p(f"/pulls/{raw['number']}/files?per_page=100"))
            prs.append(
                PullRequest(
                    number=raw["number"],
                    title=raw["title"],
                    author=raw["user"]["login"],
                    body=raw.get("body") or "",
                    files=tuple(f["filename"] for f in files),
                )
            )
        return prs

    def latest_run(self, workflow: str, branch: str = "main") -> dict[str, Any] | None:
        data = self.http.get(
            self._p(f"/actions/workflows/{workflow}/runs?branch={branch}&per_page=1")
        )
        runs = data["workflow_runs"]
        return runs[0] if runs else None

    def failed_jobs(self, run_id: int | str) -> list[dict[str, Any]]:
        data = self.http.get(self._p(f"/actions/runs/{run_id}/jobs?filter=latest&per_page=100"))
        return [j for j in data["jobs"] if j.get("conclusion") == "failure"]

    def default_branch_sha(self, branch: str = "main") -> str:
        return self.http.get(self._p(f"/git/ref/heads/{branch}"))["object"]["sha"]

    def create_branch(self, name: str, from_sha: str) -> None:
        self.http.post(self._p("/git/refs"), {"ref": f"refs/heads/{name}", "sha": from_sha})

    def put_file(self, branch: str, path: str, content: str, message: str) -> None:
        body = {
            "message": message,
            "branch": branch,
            "content": base64.b64encode(content.encode()).decode(),
        }
        self.http.request("PUT", self._p(f"/contents/{path}"), body)

    def open_pull_request(
        self, branch: str, title: str, body: str, labels: list[str], reviewers: list[str]
    ) -> int:
        """Open a PR for human review. Never merges."""
        pr = self.http.post(
            self._p("/pulls"), {"title": title, "head": branch, "base": "main", "body": body}
        )
        number = pr["number"]
        if labels:
            self.http.post(self._p(f"/issues/{number}/labels"), {"labels": labels})
        if reviewers:
            self.http.post(
                self._p(f"/pulls/{number}/requested_reviewers"), {"reviewers": reviewers}
            )
        return number

    def run_state(self, run_id: int | str) -> tuple[str, int]:
        """Return (status, run_attempt) for a workflow run."""
        run = self.http.get(self._p(f"/actions/runs/{run_id}"))
        return run["status"], run.get("run_attempt", 1)

    def rerun_failed(self, run_id: int | str) -> None:
        self.http.post(self._p(f"/actions/runs/{run_id}/rerun-failed-jobs"))
