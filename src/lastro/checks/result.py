from dataclasses import dataclass, field


@dataclass(frozen=True)
class CheckResult:
    code: str
    passed: bool
    blocking: bool
    message: str
    fields: list[str] = field(default_factory=list)


def check(code: str, ok: bool, good: str, bad: str, fields: list[str], blocking: bool = True) -> CheckResult:
    return CheckResult(code, ok, blocking, good if ok else bad, fields)
