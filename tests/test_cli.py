import json
from datetime import UTC, datetime

import pytest

from qa_platform import cli
from qa_platform.gates.status import FAIL, PASS, GateStatus, StatusFile


@pytest.fixture
def gate_files(tmp_path):
    status = StatusFile(
        {
            "npd": GateStatus(FAIL, "backend", "plan inactive", 1520),
            "login": GateStatus(PASS, "web"),
        },
        generated_at=datetime.now(UTC).isoformat(),
    )
    status.write(tmp_path / "status.json")
    (tmp_path / "projects.json").write_text(
        json.dumps(
            {
                "projects": [
                    {"name": "mobile", "requires": ["npd"]},
                    {"name": "web", "requires": ["login"]},
                ]
            }
        )
    )
    return tmp_path


def check(gate_files, project):
    return cli.main(
        [
            "gates-check",
            "--status",
            str(gate_files / "status.json"),
            "--projects",
            str(gate_files / "projects.json"),
            "--project",
            project,
        ]
    )


def test_gates_check_exit_codes(gate_files, capsys):
    assert check(gate_files, "web") == 0
    assert check(gate_files, "mobile") == cli.EXIT_SKIP
    assert "plan inactive" in capsys.readouterr().out
    assert check(gate_files, "nope") == 2


def test_gates_run_writes_status_with_unreachable_gate(tmp_path):
    cfg = tmp_path / "gates.json"
    cfg.write_text(
        json.dumps(
            [
                {
                    "name": "api",
                    "owner": "backend",
                    "url": "http://127.0.0.1:1/h",
                    "affected_cases": 5,
                }
            ]
        )
    )
    out = tmp_path / "status.json"
    assert cli.main(["gates-run", "--config", str(cfg), "--out", str(out)]) == 0
    gate = json.loads(out.read_text())["gates"]["api"]
    assert gate["passed"] is False and gate["affected_cases"] == 5


def test_rerun_classify_reports_flaky_and_persistent(tmp_path, capsys):
    suite = '<testsuite name="api">{}</testsuite>'
    case = '<testcase name="{}"><failure message="{}"/></testcase>'
    first, second = tmp_path / "a1", tmp_path / "a2"
    first.mkdir()
    second.mkdir()
    (first / "r.xml").write_text(suite.format(case.format("t1", "x") + case.format("t2", "y")))
    (second / "r.xml").write_text(suite.format(case.format("t2", "y")))
    rc = cli.main(
        ["rerun-classify", "--run-id", "9", "--first-dir", str(first), "--second-dir", str(second)]
    )
    out = capsys.readouterr().out
    assert rc == 0 and "Flaky (passed on rerun): 1" in out and "Likely real failures: 1" in out


def test_parser_requires_a_command():
    with pytest.raises(SystemExit):
        cli.main([])
