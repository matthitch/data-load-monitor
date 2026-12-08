"""Data quality checks. Each check takes today's profile and recent passed days."""

from __future__ import annotations

from dataclasses import dataclass

PASS = "pass"
WARN = "warn"
FAIL = "fail"
SKIP = "skip"


@dataclass(frozen=True)
class CheckResult:
    """The outcome of one check for one day."""

    check_name: str
    status: str
    message: str
    observed: str = ""
    expected: str = ""
    threshold: str = ""

    @property
    def failed(self) -> bool:
        return self.status == FAIL
