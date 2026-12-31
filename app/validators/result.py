from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class Severity(StrEnum):
    """Effect of a failed check. ``blocked`` prevents approval; ``warning``
    permits it only with an acknowledgement recorded in the audit log."""

    BLOCKED = "blocked"
    WARNING = "warning"


@dataclass(frozen=True, slots=True)
class CheckResult:
    passed: bool
    code: str  # e.g. "clabe.checksum"
    severity: Severity
    message: str
    evidence: dict[str, Any] = field(default_factory=dict)
