from qa_platform import cli, demo


def test_demo_data_exercises_every_agent_outcome():
    d = demo.build()
    assert any(h.status == "over-prioritised" for h in d["hygiene"])
    assert d["rerun"].flaky and d["rerun"].backend and d["rerun"].broken
    assert any(c.ticket == "BUG-101" for c in d["clusters"])
    assert {x.project: x.run for x in d["plan"]} == {
        "backend": True,
        "mobile": False,
        "frontend": False,
    }
    assert {v.impact.name for v in d["verdicts"]} >= {"NONE", "HIGH"}


def test_cli_demo_writes_dashboard_and_status(tmp_path):
    assert cli.main(["demo", "--out", str(tmp_path)]) == 0
    page = (tmp_path / "dashboard.html").read_text(encoding="utf-8")
    assert "SAMPLE DATA" in page and "membership plan" in page
    assert (tmp_path / "status.json").exists()
