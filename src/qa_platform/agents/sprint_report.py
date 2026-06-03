"""Sprint-demo metrics: high/critical regression coverage and ticket velocity."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass

from qa_platform.models import Report, TestCase, Ticket

DONE_STATUSES = {"done", "closed", "resolved"}


@dataclass(frozen=True)
class Coverage:
    high_total: int
    high_automated: int

    @property
    def percent(self) -> float:
        return round(100 * self.high_automated / self.high_total, 1) if self.high_total else 0.0


def regression_coverage(cases: list[TestCase]) -> Coverage:
    high = [c for c in cases if c.priority.is_high]
    return Coverage(len(high), sum(1 for c in high if c.automated))


def velocity_by_sprint(tickets: list[Ticket]) -> dict[str, int]:
    """Completed tickets per sprint, in sprint-name order."""
    done = Counter(
        t.sprint for t in tickets if t.sprint and t.status.lower() in DONE_STATUSES
    )
    return dict(sorted(done.items()))


def velocity_trend(velocity: dict[str, int], window: int = 3) -> str:
    """Compare the latest sprint with the mean of up to `window` sprints before it."""
    values = list(velocity.values())
    if len(values) < 2:
        return "insufficient-data"
    latest, earlier = values[-1], values[-1 - window : -1]
    baseline = sum(earlier) / len(earlier)
    if latest > baseline * 1.05:
        return "speeding-up"
    if latest < baseline * 0.95:
        return "slowing-down"
    return "steady"


def dashboard_data(cases: list[TestCase], tickets: list[Ticket]) -> dict:
    cov = regression_coverage(cases)
    vel = velocity_by_sprint(tickets)
    return {
        "coverage": {**asdict(cov), "percent": cov.percent},
        "velocity": vel,
        "velocity_trend": velocity_trend(vel),
    }


def build_report(cases: list[TestCase], tickets: list[Ticket]) -> Report:
    data = dashboard_data(cases, tickets)
    cov = data["coverage"]
    return Report(
        "Sprint metrics",
        [
            f"High/critical regression coverage: {cov['percent']}% "
            f"({cov['high_automated']}/{cov['high_total']})",
            f"Velocity: {data['velocity']} → {data['velocity_trend']}",
        ],
    )
