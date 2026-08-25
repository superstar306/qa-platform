import json

import pytest

from qa_platform.gates.runner import Gate, http_health_check, run_gate, run_gates
from qa_platform.gates.status import ERROR, FAIL, PASS, GateStatus, StatusFile


def test_passing_gate():
    s = run_gate(Gate("g", "backend", lambda: (True, "")))
    assert s.state == PASS and s.passed and s.reason == ""


def test_failing_gate_carries_reason_and_impact():
    gate = Gate("npd", "backend", lambda: (False, "plan inactive"), affected_cases=1520)
    s = run_gate(gate)
    assert s.state == FAIL and not s.passed
    assert (s.reason, s.affected_cases, s.owner) == ("plan inactive", 1520, "backend")


def test_impact_falls_back_to_listed_ids():
    gate = Gate("g", "o", lambda: (False, "x"), affected_case_ids=("1", "2"))
    assert run_gate(gate).affected_cases == 2


def test_crashing_check_is_error_not_fail():
    def boom():
        raise RuntimeError("dns")

    s = run_gate(Gate("g", "o", boom, affected_cases=99))
    assert s.state == ERROR and "dns" in s.reason and s.affected_cases == 0


def test_duplicate_names_rejected():
    ok = lambda: (True, "")  # noqa: E731
    with pytest.raises(ValueError):
        run_gates([Gate("g", "a", ok), Gate("g", "b", ok)])


def test_status_file_roundtrip(tmp_path):
    status = StatusFile(
        {"a": GateStatus(FAIL, "backend", "down", 3, ("1", "2", "3")), "b": GateStatus(PASS, "web")}
    )
    path = tmp_path / "status.json"
    status.write(path)
    raw = json.loads(path.read_text())
    assert raw["schema"] == 1 and raw["gates"]["a"]["passed"] is False
    assert raw["gates"]["b"]["passed"] is True
    again = StatusFile.read(path)
    assert again.gates == status.gates and list(again.failing()) == ["a"]


def test_unknown_schema_rejected():
    with pytest.raises(ValueError):
        StatusFile.from_json('{"schema": 99, "gates": {}}')


def test_http_health_check_unreachable():
    ok, reason = http_health_check("http://127.0.0.1:1/health", timeout=1)()
    assert not ok and "unreachable" in reason
