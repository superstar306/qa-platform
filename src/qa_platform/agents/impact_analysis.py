"""Requirements impact analysis.

Iteration 1 inspects sprint tickets the day before the sprint starts; iteration 2
inspects each open PR. Deterministic signals set a floor on the risk level and the
LLM may only raise it - a model saying "nothing broken" never overrides a
heuristic hit (the false-negative risk called out in the design).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import IntEnum

from qa_platform.llm.gateway import Llm, complete_json
from qa_platform.models import PullRequest, Report, Ticket
from qa_platform.rex.retrieval import Rex

CHANGE_SIGNALS = re.compile(
    r"\b(renam\w*|remov\w*|delet\w*|deprecat\w*|replac\w*|attribute|selector|locator|"
    r"data-testid|endpoint|payload|schema|field|component|label|workflow|redesign)\b",
    re.I,
)
AUTOMATION_PATHS = re.compile(
    r"(^|/)(pages?|page_objects?|selectors?|fixtures?|tests?|e2e|playwright|api_clients?)(/|\.)",
    re.I,
)
UI_API_PATHS = re.compile(
    r"\.(tsx?|jsx?|vue|html|css|proto|graphql|ya?ml|json)$|/(api|routes)/", re.I
)

SYSTEM_PROMPT = (
    "You assess whether a change affects UI/API test automation (selectors, attributes, "
    'components, endpoints, payloads). Reply {"impact": "none|low|high", "reason": "..."}.'
)


class Impact(IntEnum):
    NONE = 0
    LOW = 1
    HIGH = 2


@dataclass
class Verdict:
    subject: str
    impact: Impact
    reasons: list[str] = field(default_factory=list)
    related_cases: list[str] = field(default_factory=list)


def _signals(text: str) -> list[str]:
    return sorted({m.group(0).lower() for m in CHANGE_SIGNALS.finditer(text)})


def _related_cases(rex: Rex, text: str, k: int = 3) -> list[str]:
    return [h.doc.id for h in rex.search(text, k=k, kind="test_case") if h.score > 0.1]


def _llm_floor(llm: Llm | None, subject: str, text: str, context: str) -> tuple[Impact, str]:
    if llm is None:
        return Impact.NONE, ""
    data = complete_json(
        llm, SYSTEM_PROMPT, f"{subject}\n{text}\n\nKnown related tests:\n{context}"
    )
    level = Impact[str(data.get("impact", "none")).upper()]
    return level, str(data.get("reason", ""))


def analyze_ticket(ticket: Ticket, rex: Rex, llm: Llm | None = None) -> Verdict:
    text = f"{ticket.summary}. {ticket.description}"
    signals = _signals(text)
    impact = Impact.NONE
    reasons: list[str] = []
    if signals:
        impact = Impact.HIGH if len(signals) >= 2 else Impact.LOW
        reasons.append(f"change signals: {', '.join(signals)}")
    if ticket.components:
        reasons.append(f"components: {', '.join(ticket.components)}")
    related = _related_cases(rex, text)
    llm_level, why = _llm_floor(llm, ticket.key, text, rex.context(text, k=2))
    if llm_level > impact:
        impact = llm_level
    if why:
        reasons.append(f"llm: {why}")
    return Verdict(ticket.key, impact, reasons, related)


def analyze_pr(pr: PullRequest, rex: Rex, llm: Llm | None = None) -> Verdict:
    text = f"{pr.title}. {pr.body}"
    reasons: list[str] = []
    impact = Impact.NONE
    touches_automation = [f for f in pr.files if AUTOMATION_PATHS.search(f)]
    touches_surface = [
        f for f in pr.files if UI_API_PATHS.search(f) and f not in touches_automation
    ]
    if touches_surface:
        impact = Impact.LOW
        reasons.append(f"touches UI/API surface: {', '.join(touches_surface[:5])}")
    signals = _signals(text)
    if signals and touches_surface:
        impact = Impact.HIGH
        reasons.append(f"change signals: {', '.join(signals)}")
    if touches_automation:
        reasons.append(f"updates QA framework: {', '.join(touches_automation[:5])}")
    related = _related_cases(rex, f"{text} {' '.join(pr.files)}")
    llm_level, why = _llm_floor(llm, f"PR #{pr.number}", text, rex.context(text, k=2))
    if llm_level > impact:
        impact = llm_level
    if why:
        reasons.append(f"llm: {why}")
    return Verdict(f"PR #{pr.number}", impact, reasons, related)


def build_report(verdicts: list[Verdict]) -> Report:
    flagged = sorted((v for v in verdicts if v.impact > Impact.NONE), key=lambda v: -v.impact)
    lines = [f"{len(flagged)} of {len(verdicts)} items may affect automation"]
    for v in flagged:
        lines.append(f"• [{v.impact.name}] {v.subject} — {'; '.join(v.reasons)}")
    if not flagged:
        lines.append("No automation impact detected.")
    return Report("Impact analysis", lines)
