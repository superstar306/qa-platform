"""Shared domain models."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class Priority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

    @property
    def is_high(self) -> bool:
        return self in (Priority.HIGH, Priority.CRITICAL)


class Complexity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass(frozen=True)
class TestCase:
    __test__ = False  # not a pytest class

    id: str
    title: str
    feature: str
    author: str
    created: str  # ISO date
    priority: Priority
    complexity: Complexity
    automated: bool = False
    tickets: tuple[str, ...] = ()


@dataclass(frozen=True)
class Ticket:
    key: str
    summary: str
    description: str = ""
    sprint: str = ""
    status: str = ""
    components: tuple[str, ...] = ()
    labels: tuple[str, ...] = ()
    created: str = ""
    resolved: str = ""


@dataclass(frozen=True)
class PullRequest:
    number: int
    title: str
    author: str
    body: str = ""
    files: tuple[str, ...] = ()


@dataclass(frozen=True)
class CiFailure:
    run_id: str
    test_id: str
    job: str
    message: str
    attempt: int = 1


@dataclass
class Report:
    title: str
    lines: list[str] = field(default_factory=list)

    def render(self) -> str:
        return "\n".join([f"*{self.title}*", *self.lines])
