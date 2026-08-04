"""Eval harness for impact analysis: measures missed (false-negative) flags.

Run against a labelled set before trusting an analyzer or prompt change; the
gate that matters is zero missed high-impact items.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from qa_platform.agents.impact_analysis import Impact, Verdict


@dataclass(frozen=True)
class Labelled:
    subject: object  # Ticket or PullRequest
    expected: Impact


@dataclass(frozen=True)
class EvalResult:
    total: int
    missed: tuple[str, ...]  # expected impact but verdict was lower
    noisy: tuple[str, ...]  # expected NONE but flagged

    @property
    def recall(self) -> float:
        expected_hits = self.total - len(self.noisy)
        return 1.0 if not expected_hits else 1 - len(self.missed) / expected_hits

    @property
    def passed(self) -> bool:
        return not self.missed


def evaluate(dataset: list[Labelled], analyze: Callable[[object], Verdict]) -> EvalResult:
    missed: list[str] = []
    noisy: list[str] = []
    for item in dataset:
        verdict = analyze(item.subject)
        if verdict.impact < item.expected:
            missed.append(verdict.subject)
        elif item.expected is Impact.NONE and verdict.impact > Impact.NONE:
            noisy.append(verdict.subject)
    return EvalResult(len(dataset), tuple(missed), tuple(noisy))
