"""TMS analysis agent: daily creation digest and priority/complexity hygiene.

Rules enforced:
  * only ~20-30% of a feature's cases should be high/critical;
  * every high/critical case needs automation coverage;
  * low-complexity, non-critical, not-yet-automated cases are delegable to AI authors.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

from qa_platform.models import Complexity, Priority, Report, TestCase

HIGH_SHARE_MIN = 0.20
HIGH_SHARE_MAX = 0.30
MIN_CASES_FOR_RULE = 5  # tiny features make the ratio meaningless


@dataclass(frozen=True)
class FeatureHygiene:
    feature: str
    total: int
    high: int
    unautomated_high: tuple[str, ...]

    @property
    def high_share(self) -> float:
        return self.high / self.total if self.total else 0.0

    @property
    def status(self) -> str:
        if self.total < MIN_CASES_FOR_RULE:
            return "too-small"
        if self.high_share > HIGH_SHARE_MAX:
            return "over-prioritised"
        if self.high_share < HIGH_SHARE_MIN:
            return "under-prioritised"
        return "ok"


def daily_digest(cases: list[TestCase], day: str) -> dict[str, dict[str, int]]:
    """Who added what on `day`, broken down by priority and complexity."""
    created = [c for c in cases if c.created == day]
    by_author = Counter(c.author for c in created)
    return {
        "by_author": dict(by_author),
        "by_priority": dict(Counter(c.priority.value for c in created)),
        "by_complexity": dict(Counter(c.complexity.value for c in created)),
    }


def feature_hygiene(cases: list[TestCase]) -> list[FeatureHygiene]:
    grouped: dict[str, list[TestCase]] = defaultdict(list)
    for c in cases:
        grouped[c.feature].append(c)
    result = []
    for feature, group in sorted(grouped.items()):
        high = [c for c in group if c.priority.is_high]
        result.append(
            FeatureHygiene(
                feature=feature,
                total=len(group),
                high=len(high),
                unautomated_high=tuple(c.id for c in high if not c.automated),
            )
        )
    return result


def delegable_to_ai(cases: list[TestCase]) -> list[TestCase]:
    return [
        c
        for c in cases
        if c.complexity is Complexity.LOW
        and c.priority is not Priority.CRITICAL
        and not c.automated
    ]


def build_report(cases: list[TestCase], day: str) -> Report:
    digest = daily_digest(cases, day)
    lines = [f"Cases added {day}: {sum(digest['by_author'].values())}"]
    for author, n in sorted(digest["by_author"].items()):
        lines.append(f"  • {author}: {n}")
    for h in feature_hygiene(cases):
        if h.status in ("over-prioritised", "under-prioritised"):
            lines.append(f"⚠ {h.feature}: {h.high}/{h.total} high/critical ({h.status})")
        if h.unautomated_high:
            lines.append(f"⚠ {h.feature}: {len(h.unautomated_high)} high/critical not automated")
    lines.append(f"Delegable to AI authors: {len(delegable_to_ai(cases))}")
    return Report("TMS hygiene", lines)
