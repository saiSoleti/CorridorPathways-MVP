"""Stateless preview: run every Mexico rule on a batch of supplier records.

Nothing here touches the database. This is the demo path: a controller pastes
a supplier list and sees what would have been blocked.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from app.validators import RULE_SET_VERSION, CheckResult, Severity, validate_clabe, validate_rfc


class Overall(StrEnum):
    CLEAN = "clean"
    WARNING = "warning"
    BLOCKED = "blocked"


@dataclass(frozen=True, slots=True)
class SupplierRecord:
    ref: str
    legal_name: str | None = None
    clabe: str | None = None
    rfc: str | None = None


@dataclass(frozen=True, slots=True)
class RecordResult:
    ref: str
    overall: Overall
    checks: list[CheckResult]


@dataclass(frozen=True, slots=True)
class PreviewReport:
    rule_set_version: str
    results: list[RecordResult]

    def count(self, overall: Overall) -> int:
        return sum(1 for r in self.results if r.overall is overall)


def check_record(record: SupplierRecord) -> RecordResult:
    checks: list[CheckResult] = []

    if _blank(record.clabe):
        # Without a CLABE there is nothing to send a SPEI payment to.
        checks.append(CheckResult(False, "clabe.missing", Severity.BLOCKED, "CLABE is missing", {}))
    else:
        checks.extend(validate_clabe(record.clabe or ""))

    if _blank(record.rfc):
        checks.append(
            CheckResult(
                False,
                "rfc.missing",
                Severity.WARNING,
                "RFC is missing; the supplier's tax identity can't be checked",
                {},
            )
        )
    else:
        checks.extend(validate_rfc(record.rfc or ""))

    return RecordResult(ref=record.ref, overall=overall_of(checks), checks=checks)


def preview(records: Sequence[SupplierRecord]) -> PreviewReport:
    return PreviewReport(
        rule_set_version=RULE_SET_VERSION, results=[check_record(r) for r in records]
    )


def overall_of(checks: Sequence[CheckResult]) -> Overall:
    failed = {c.severity for c in checks if not c.passed}
    if Severity.BLOCKED in failed:
        return Overall.BLOCKED
    if Severity.WARNING in failed:
        return Overall.WARNING
    return Overall.CLEAN


def _blank(value: str | None) -> bool:
    return value is None or not value.strip()
