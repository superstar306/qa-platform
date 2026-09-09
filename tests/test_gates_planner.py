from datetime import UTC, datetime, timedelta

from fakes import FakeHttp
from qa_platform.gates import planner
from qa_platform.gates.planner import Project
from qa_platform.gates.status import ERROR, FAIL, PASS, GateStatus, StatusFile
from qa_platform.sources.tms import TmsClient

NOW = datetime(2026, 9, 10, 8, 0, tzinfo=UTC)
FRESH = (NOW - timedelta(hours=2)).isoformat()
NPD = GateStatus(FAIL, "backend", "membership plan not active", 1520, ("1", "2"))
PROJECTS = [Project("mobile", ("npd",)), Project("web", ("npd", "login")), Project("docs", ())]


def status(gates, at=FRESH):
    return StatusFile(gates, generated_at=at)


def test_fail_gate_skips_dependents_with_reason():
    d = {
        x.project: x
        for x in planner.plan(status({"npd": NPD, "login": GateStatus(PASS, "web")}), PROJECTS, NOW)
    }
    assert not d["mobile"].run and not d["web"].run and d["docs"].run
    assert "membership plan not active" in d["mobile"].reason
    assert "1,520 cases affected" in d["mobile"].reason and d["mobile"].blocking == ("npd",)


def test_green_gates_run_everything():
    s = status({"npd": GateStatus(PASS, "b"), "login": GateStatus(PASS, "w")})
    assert all(d.run and not d.warnings for d in planner.plan(s, PROJECTS, NOW))


def test_error_and_missing_gates_run_with_warnings():
    s = status({"npd": GateStatus(ERROR, "b", "check crashed")})
    d = {x.project: x for x in planner.plan(s, PROJECTS, NOW)}
    assert d["mobile"].run and "errored" in d["mobile"].warnings[0]
    assert d["web"].run and any("missing" in w for w in d["web"].warnings)


def test_stale_status_never_skips():
    old = (NOW - timedelta(days=3)).isoformat()
    d = planner.plan(status({"npd": NPD}, at=old), PROJECTS, NOW)
    assert all(x.run for x in d) and "stale" in d[0].warnings[0]


def test_sync_tms_skips_then_reenables():
    http = FakeHttp({"/results": None})
    tms = TmsClient(http)
    saved = planner.sync_tms(status({"npd": NPD}), tms, {})
    assert saved == {"npd": ["1", "2"]}
    assert http.calls[-1][1] == "/results/skip" and http.calls[-1][2]["cases"] == ["1", "2"]

    saved = planner.sync_tms(status({"npd": GateStatus(PASS, "backend")}), tms, saved)
    assert saved == {} and http.calls[-1] == ("POST", "/results/unskip", {"cases": ["1", "2"]})


def test_sync_keeps_skips_when_gate_errors():
    http = FakeHttp({"/results": None})
    saved = planner.sync_tms(
        status({"npd": GateStatus(ERROR, "b", "x")}), TmsClient(http), {"npd": ["1"]}
    )
    assert saved == {"npd": ["1"]} and http.calls == []


def test_report_groups_by_owner():
    text = planner.build_report(status({"npd": NPD, "login": GateStatus(PASS, "web")})).render()
    assert "1/2 gates green" in text and "@backend" in text
