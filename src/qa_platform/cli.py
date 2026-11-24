"""`qa` command line: every scheduled job is one subcommand."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from qa_platform.agents import (
    auto_author,
    auto_rerun,
    ci_clustering,
    impact_analysis,
    sprint_report,
    tms_analysis,
)
from qa_platform.config import Settings
from qa_platform.gates import planner
from qa_platform.gates.config import load_gates, load_projects
from qa_platform.gates.runner import run_gates
from qa_platform.gates.status import StatusFile
from qa_platform.llm.gateway import GatewayLlm
from qa_platform.notify.slack import notifier_from
from qa_platform.rex import collectors
from qa_platform.rex.embedder import HashingEmbedder
from qa_platform.rex.retrieval import Rex
from qa_platform.rex.store import RexStore
from qa_platform.sources.github import GitHubClient
from qa_platform.sources.jira import JiraClient
from qa_platform.sources.junit import parse_junit_dir
from qa_platform.sources.tms import TmsClient

EXIT_SKIP = 3  # `gates check`: dependent tests should be skipped


def _rex(s: Settings) -> Rex:
    Path(s.data_dir).mkdir(parents=True, exist_ok=True)
    return Rex(RexStore(str(Path(s.data_dir) / "rex.sqlite3"), HashingEmbedder()))


def _tms(s: Settings) -> TmsClient:
    return TmsClient.from_settings(s.tms_url, s.tms_token)


def _jira(s: Settings) -> JiraClient:
    return JiraClient.from_settings(s.jira_url, s.jira_user, s.jira_token)


def _github(s: Settings) -> GitHubClient:
    return GitHubClient.from_settings(s.github_repo, s.github_token)


def _llm(s: Settings) -> GatewayLlm | None:
    return GatewayLlm.from_settings(s.llm_url, s.llm_key, s.llm_model) if s.llm_url else None


def cmd_collect(a: argparse.Namespace, s: Settings) -> int:
    rex = _rex(s)
    n_cases = collectors.collect_cases(rex.store, _tms(s).cases_created_since(a.since))
    n_tickets = collectors.collect_tickets(rex.store, _jira(s).resolved_since(a.since))
    n_prs = collectors.collect_pull_requests(rex.store, _github(s).open_pull_requests())
    print(f"collected cases={n_cases} tickets={n_tickets} prs={n_prs}")
    return 0


def cmd_tms_report(a: argparse.Namespace, s: Settings) -> int:
    day = a.day or datetime.now(UTC).date().isoformat()
    notifier_from(s.slack_webhook).send(
        tms_analysis.build_report(_tms(s).all_cases(), day).render()
    )
    return 0


def cmd_sprint_report(a: argparse.Namespace, s: Settings) -> int:
    report = sprint_report.build_report(_tms(s).all_cases(), _jira(s).search(a.jql))
    notifier_from(s.slack_webhook).send(report.render())
    return 0


def cmd_ci_report(a: argparse.Namespace, s: Settings) -> int:
    failures = parse_junit_dir(a.junit_dir, a.run_id)
    clusters = ci_clustering.link_tickets(ci_clustering.cluster_failures(failures), _rex(s))
    notifier_from(s.slack_webhook).send(ci_clustering.build_report(clusters).render())
    return 0


def cmd_rerun_trigger(a: argparse.Namespace, s: Settings) -> int:
    """Phase 1: re-run failed jobs and wait for attempt 2 to finish."""
    github = _github(s)
    github.rerun_failed(a.run_id)
    auto_rerun.wait_for_attempt(github, a.run_id, 2)
    return 0


def cmd_rerun_classify(a: argparse.Namespace, s: Settings) -> int:
    """Phase 2: compare attempt-1 and attempt-2 reports (downloaded by the workflow)."""
    first = parse_junit_dir(a.first_dir, a.run_id, 1)
    second = parse_junit_dir(a.second_dir, a.run_id, 2)
    result = auto_rerun.classify(first, second)
    notifier_from(s.slack_webhook).send(auto_rerun.build_report(result, len(first)).render())
    return 0


def cmd_impact(a: argparse.Namespace, s: Settings) -> int:
    rex, llm = _rex(s), _llm(s)
    verdicts = [
        impact_analysis.analyze_ticket(t, rex, llm) for t in _jira(s).sprint_tickets(a.sprint)
    ]
    if a.prs:
        verdicts += [
            impact_analysis.analyze_pr(p, rex, llm) for p in _github(s).open_pull_requests()
        ]
    notifier_from(s.slack_webhook).send(impact_analysis.build_report(verdicts).render())
    return 0


def cmd_author(a: argparse.Namespace, s: Settings) -> int:
    llm = _llm(s)
    if llm is None:
        print("LLM_GATEWAY_URL is required", file=sys.stderr)
        return 2
    opened, rejected = auto_author.author_prs(
        _tms(s).all_cases(), _rex(s), llm, _github(s), a.reviewer or []
    )
    print(f"opened PRs: {opened}; rejected drafts: {rejected}")
    return 0


def cmd_gates_run(a: argparse.Namespace, s: Settings) -> int:
    status = run_gates(load_gates(a.config))
    status.write(a.out)
    if a.notify:
        notifier_from(s.slack_webhook).send(planner.build_report(status).render())
    return 0


def cmd_gates_check(a: argparse.Namespace, s: Settings) -> int:
    status = StatusFile.read(a.status)
    decisions = {d.project: d for d in planner.plan(status, load_projects(a.projects))}
    decision = decisions.get(a.project)
    if decision is None:
        print(f"unknown project {a.project!r}", file=sys.stderr)
        return 2
    print(
        json.dumps({"run": decision.run, "reason": decision.reason, "warnings": decision.warnings})
    )
    return 0 if decision.run else EXIT_SKIP


def cmd_gates_sync(a: argparse.Namespace, s: Settings) -> int:
    state_path = Path(a.state)
    previous = json.loads(state_path.read_text()) if state_path.exists() else {}
    current = planner.sync_tms(StatusFile.read(a.status), _tms(s), previous)
    state_path.write_text(json.dumps(current, indent=2))
    return 0


def cmd_demo(a: argparse.Namespace, s: Settings) -> int:
    from qa_platform import demo

    print(f"wrote {demo.run(a.out)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="qa")
    sub = p.add_subparsers(dest="command", required=True)

    def add(name, fn, **kw):
        sp = sub.add_parser(name, **kw)
        sp.set_defaults(fn=fn)
        return sp

    add("demo", cmd_demo).add_argument("--out", default="demo-out")
    add("collect", cmd_collect).add_argument("--since", required=True)
    add("tms-report", cmd_tms_report).add_argument("--day")
    add("sprint-report", cmd_sprint_report).add_argument("--jql", required=True)

    ci = add("ci-report", cmd_ci_report)
    ci.add_argument("--junit-dir", required=True)
    ci.add_argument("--run-id", required=True)

    rt = add("rerun-trigger", cmd_rerun_trigger)
    rt.add_argument("--run-id", required=True)

    rc = add("rerun-classify", cmd_rerun_classify)
    rc.add_argument("--run-id", required=True)
    rc.add_argument("--first-dir", required=True)
    rc.add_argument("--second-dir", required=True)

    im = add("impact", cmd_impact)
    im.add_argument("--sprint", required=True)
    im.add_argument("--prs", action="store_true")

    add("author", cmd_author).add_argument("--reviewer", action="append")

    gr = add("gates-run", cmd_gates_run)
    gr.add_argument("--config", required=True)
    gr.add_argument("--out", required=True)
    gr.add_argument("--notify", action="store_true")

    gc = add("gates-check", cmd_gates_check)
    gc.add_argument("--status", required=True)
    gc.add_argument("--projects", required=True)
    gc.add_argument("--project", required=True)

    gs = add("gates-sync", cmd_gates_sync)
    gs.add_argument("--status", required=True)
    gs.add_argument("--state", required=True)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.fn(args, Settings.from_env())


if __name__ == "__main__":
    sys.exit(main())
