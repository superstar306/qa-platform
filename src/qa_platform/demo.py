"""Offline demo: run the real agents on seeded SAMPLE data and render an HTML dashboard.

No network, credentials or services needed. Nothing here is real project data.
"""

from __future__ import annotations

import html
from datetime import UTC, datetime
from pathlib import Path

from qa_platform.agents import (
    auto_rerun,
    ci_clustering,
    impact_analysis,
    sprint_report,
    tms_analysis,
)
from qa_platform.gates import planner
from qa_platform.gates.planner import Project
from qa_platform.gates.status import FAIL, PASS, GateStatus, StatusFile
from qa_platform.models import CiFailure, Complexity, Priority, PullRequest, TestCase, Ticket
from qa_platform.rex import collectors
from qa_platform.rex.embedder import HashingEmbedder
from qa_platform.rex.retrieval import Rex
from qa_platform.rex.store import RexStore

DAY = "2026-11-24"
P, C = Priority, Complexity


def sample_cases() -> list[TestCase]:
    # (feature, total, high, automated_high, low_complexity_unautomated)
    spec = [
        ("enrolment", 20, 5, 3, 6),
        ("billing", 16, 8, 3, 3),
        ("profile", 14, 3, 2, 5),
        ("search", 10, 1, 0, 4),
    ]
    cases: list[TestCase] = []
    n = 0
    for feature, total, high, auto_high, low in spec:
        for i in range(total):
            n += 1
            is_high = i < high
            cases.append(
                TestCase(
                    id=str(n),
                    title=f"{feature} scenario {i + 1}",
                    feature=feature,
                    author=("ann", "bob", "carla")[n % 3],
                    created=DAY if n % 4 == 0 else "2026-11-10",
                    priority=(P.CRITICAL if i == 0 else P.HIGH) if is_high else P.LOW,
                    complexity=C.LOW if (not is_high and i - high < low) else C.MEDIUM,
                    automated=(i < auto_high) if is_high else (i % 3 == 0),
                )
            )
    return cases


def sample_tickets() -> list[Ticket]:
    done = {"S1": 11, "S2": 13, "S3": 12, "S4": 15, "S5": 18}
    return [
        Ticket(f"APP-{s}{i}", "work item", sprint=s, status="Done")
        for s, count in done.items()
        for i in range(count)
    ]


def sample_failures() -> tuple[list[CiFailure], list[CiFailure]]:
    def f(i, msg, attempt):
        return CiFailure("run-1", f"tc_{i}", "api-e2e", msg, attempt)

    first = [f(i, f"membership plan {i} not active", 1) for i in range(1, 31)]
    first += [f(i, "locator '#submit-btn' not found", 1) for i in range(31, 37)]
    first += [f(i, f"Timeout {i * 100}ms waiting for response", 1) for i in range(37, 49)]
    second = [f(i, f"membership plan {i} not active", 2) for i in range(1, 31)]
    second += [f(i, "locator '#submit-btn' not found", 2) for i in range(31, 37)]
    return first, second  # the 12 timeouts passed on rerun = flaky


def esc(x: object) -> str:
    return html.escape(str(x))


def build() -> dict:
    cases, tickets = sample_cases(), sample_tickets()
    store = RexStore(":memory:", HashingEmbedder())
    collectors.collect_cases(store, cases)
    collectors.collect_tickets(
        store,
        [Ticket("BUG-101", "Membership plan not active breaks NPD enrolment", status="Open")]
        + [Ticket("APP-RENAME", "Rename signup attribute and remove old field", sprint="S6")],
    )
    rex = Rex(store)

    first, second = sample_failures()
    clusters = ci_clustering.link_tickets(ci_clustering.cluster_failures(first), rex)
    rerun = auto_rerun.classify(first, second)

    status = StatusFile(
        {
            "api-health": GateStatus(PASS, "backend"),
            "npd-user-creation": GateStatus(
                FAIL, "backend", "membership plan not active — NPD backend cannot enrol users", 1520
            ),
        },
        generated_at=datetime.now(UTC).isoformat(),
    )
    projects = [
        Project("backend", ("api-health",)),
        Project("mobile", ("api-health", "npd-user-creation")),
        Project("frontend", ("api-health", "npd-user-creation")),
    ]
    verdicts = [
        impact_analysis.analyze_ticket(t, rex)
        for t in (
            Ticket("APP-RENAME", "Rename signup attribute and remove old field", sprint="S6"),
            Ticket("APP-DOCS", "Update footer copyright year", sprint="S6"),
        )
    ] + [
        impact_analysis.analyze_pr(
            PullRequest(212, "Rename data-testid on signup", "valerie", files=("web/Signup.tsx",)),
            rex,
        ),
        impact_analysis.analyze_pr(
            PullRequest(213, "Fix page objects", "valerie", files=("tests/pages/user.py",)), rex
        ),
    ]
    return {
        "cases": cases,
        "hygiene": tms_analysis.feature_hygiene(cases),
        "digest": tms_analysis.daily_digest(cases, DAY),
        "delegable": len(tms_analysis.delegable_to_ai(cases)),
        "dash": sprint_report.dashboard_data(cases, tickets),
        "clusters": clusters,
        "rerun": rerun,
        "first": len(first),
        "status": status,
        "plan": planner.plan(status, projects),
        "verdicts": verdicts,
    }


CSS = """
:root{--bg:#f6f7f9;--card:#fff;--ink:#1c2430;--mut:#667085;--line:#e4e7ec;--ok:#12805c;
--bad:#c4321c;--warn:#b25e09;--blue:#2457c5}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);
font:14px/1.45 Segoe UI,system-ui,sans-serif}
header{padding:18px 28px;background:#101828;color:#fff;display:flex;justify-content:space-between;
align-items:center}h1{font-size:18px;margin:0}.badge{background:#f79009;color:#101828;
padding:3px 10px;border-radius:99px;font-size:12px;font-weight:600}
main{padding:20px 28px;display:grid;grid-template-columns:repeat(12,1fr);gap:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}
.card h2{font-size:13px;margin:0 0 10px;color:var(--mut);text-transform:uppercase;letter-spacing:.04em}
.k{grid-column:span 3}.k .v{font-size:30px;font-weight:700}.k .s{color:var(--mut);font-size:12px}
.w6{grid-column:span 6}.w12{grid-column:span 12}.w4{grid-column:span 4}.w8{grid-column:span 8}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:6px 8px;
border-bottom:1px solid var(--line);font-size:13px}th{color:var(--mut);font-weight:600}
.pill{padding:2px 8px;border-radius:99px;font-size:12px;font-weight:600}
.ok{background:#d1fadf;color:var(--ok)}.bad{background:#fee4e2;color:var(--bad)}
.warn{background:#fef0c7;color:var(--warn)}.mut{background:#eef0f3;color:var(--mut)}
code{background:#f2f4f7;padding:1px 5px;border-radius:4px;font-size:12px}
"""


def pill(text: str, kind: str) -> str:
    return f'<span class="pill {kind}">{esc(text)}</span>'


def render(d: dict) -> str:
    dash, status = d["dash"], d["status"]
    cov, vel = dash["coverage"], dash["velocity"]
    green = sum(g.passed for g in status.gates.values())
    maxv = max(vel.values())
    bars = "".join(
        f'<g><rect x="{i * 56 + 8}" y="{90 - v / maxv * 70}" width="36" height="{v / maxv * 70}" '
        f'rx="4" fill="#2457c5"/><text x="{i * 56 + 26}" y="104" text-anchor="middle" '
        f'font-size="11" fill="#667085">{esc(s)}</text><text x="{i * 56 + 26}" '
        f'y="{84 - v / maxv * 70}" text-anchor="middle" font-size="11" fill="#1c2430">{v}</text></g>'
        for i, (s, v) in enumerate(vel.items())
    )
    hyg = "".join(
        f"<tr><td>{esc(h.feature)}</td><td>{h.total}</td><td>{h.high} ({h.high_share:.0%})</td>"
        f"<td>{pill(h.status, 'ok' if h.status == 'ok' else 'warn')}</td>"
        f"<td>{len(h.unautomated_high)}</td></tr>"
        for h in d["hygiene"]
    )
    gates = "".join(
        f"<tr><td>{esc(n)}</td><td>{esc(g.owner)}</td>"
        f"<td>{pill('PASS' if g.passed else 'FAIL', 'ok' if g.passed else 'bad')}</td>"
        f"<td>{esc(g.reason)}</td><td>{g.affected_cases or ''}</td></tr>"
        for n, g in status.gates.items()
    )
    plan = "".join(
        f"<tr><td>{esc(x.project)}</td>"
        f"<td>{pill('RUN', 'ok') if x.run else pill('SKIP', 'bad')}</td>"
        f"<td>{esc(x.reason)}</td></tr>"
        for x in d["plan"]
    )
    clusters = "".join(
        f"<tr><td>{len(c.test_ids)}</td><td><code>{esc(c.sample)}</code></td>"
        f"<td>{pill(c.ticket, 'ok') if c.ticket else pill('needs triage', 'warn')}</td></tr>"
        for c in d["clusters"]
    )
    r = d["rerun"]
    backend_n = sum(len(v) for v in r.backend.values())
    impact = "".join(
        f"<tr><td>{esc(v.subject)}</td>"
        f"<td>{pill(v.impact.name, {2: 'bad', 1: 'warn', 0: 'ok'}[int(v.impact)])}</td>"
        f"<td>{esc('; '.join(v.reasons))}</td></tr>"
        for v in d["verdicts"]
    )
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>QA Platform MVP</title>
<style>{CSS}</style></head><body>
<header><h1>QA Platform — daily overview</h1><span class="badge">SAMPLE DATA · offline demo</span></header>
<main>
<div class="card k"><h2>High/critical regression coverage</h2><div class="v">{cov["percent"]}%</div>
<div class="s">{cov["high_automated"]} of {cov["high_total"]} automated</div></div>
<div class="card k"><h2>Ticket velocity</h2><div class="v">{esc(dash["velocity_trend"])}</div>
<div class="s">{list(vel.values())[-1]} done last sprint</div></div>
<div class="card k"><h2>Quality gates</h2><div class="v">{green}/{len(status.gates)} green</div>
<div class="s">{sum(len(x.blocking) > 0 for x in d["plan"])} projects skipped</div></div>
<div class="card k"><h2>CI first-run failures</h2><div class="v">{d["first"]}</div>
<div class="s">{len(r.flaky)} flaky · {backend_n} backend-suspect · {len(r.broken)} real</div></div>

<div class="card w6"><h2>Velocity per sprint</h2>
<svg viewBox="0 0 {len(vel) * 56 + 8} 112" width="100%" height="140">{bars}</svg></div>
<div class="card w6"><h2>Quality gates (pre-flight)</h2><table><tr><th>Gate</th><th>Owner</th>
<th>State</th><th>Reason</th><th>Cases</th></tr>{gates}</table></div>

<div class="card w6"><h2>Gate-driven plan</h2><table><tr><th>Project</th><th>Decision</th>
<th>Reason</th></tr>{plan}</table></div>
<div class="card w6"><h2>CI failure clusters</h2><table><tr><th>Cases</th><th>Signature</th>
<th>Ticket</th></tr>{clusters}</table></div>

<div class="card w6"><h2>TMS hygiene (target 20–30% high/critical)</h2><table><tr><th>Feature</th>
<th>Cases</th><th>High/critical</th><th>Status</th><th>Not automated</th></tr>{hyg}</table>
<p class="s">Added {DAY}: {sum(d["digest"]["by_author"].values())} cases ·
{d["delegable"]} delegable to AI authors</p></div>
<div class="card w6"><h2>Impact analysis (sprint S6 + open PRs)</h2><table><tr><th>Item</th>
<th>Impact</th><th>Reasons</th></tr>{impact}</table></div>
</main></body></html>"""


def run(out_dir: str) -> Path:
    path = Path(out_dir)
    path.mkdir(parents=True, exist_ok=True)
    data = build()
    data["status"].write(path / "status.json")
    target = path / "dashboard.html"
    target.write_text(render(data), encoding="utf-8")
    return target
