from qa_platform.agents import sprint_report as s
from qa_platform.models import Complexity, Priority, TestCase, Ticket


def tc(i, prio, auto):
    return TestCase(str(i), "t", "f", "a", "2026-06-01", prio, Complexity.LOW, automated=auto)


def tk(key, sprint, status="Done"):
    return Ticket(key, "s", sprint=sprint, status=status)


def test_coverage_counts_only_high_and_critical():
    cases = [tc(1, Priority.HIGH, True), tc(2, Priority.CRITICAL, False), tc(3, Priority.LOW, True)]
    cov = s.regression_coverage(cases)
    assert (cov.high_total, cov.high_automated, cov.percent) == (2, 1, 50.0)


def test_coverage_empty_is_zero():
    assert s.regression_coverage([]).percent == 0.0


def test_velocity_counts_done_only():
    tickets = [tk("A-1", "S1"), tk("A-2", "S1"), tk("A-3", "S1", "In Progress"), tk("A-4", "S2")]
    assert s.velocity_by_sprint(tickets) == {"S1": 2, "S2": 1}


def test_trend_variants():
    assert s.velocity_trend({"S1": 5}) == "insufficient-data"
    assert s.velocity_trend({"S1": 5, "S2": 5, "S3": 9}) == "speeding-up"
    assert s.velocity_trend({"S1": 8, "S2": 8, "S3": 4}) == "slowing-down"
    assert s.velocity_trend({"S1": 8, "S2": 8, "S3": 8}) == "steady"


def test_report_text():
    text = s.build_report([tc(1, Priority.HIGH, True)], [tk("A-1", "S1"), tk("A-2", "S2")]).render()
    assert "100.0%" in text and "steady" in text
