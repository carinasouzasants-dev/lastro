from dataclasses import dataclass, field
from typing import Protocol


class _Check(Protocol):
    passed: bool
    blocking: bool
    message: str


@dataclass(frozen=True)
class Decision:
    launch: bool
    reasons: list[str] = field(default_factory=list)


def decide(checks: list[_Check]) -> Decision:
    reasons = [c.message for c in checks if c.blocking and not c.passed]
    return Decision(launch=not reasons, reasons=reasons)
