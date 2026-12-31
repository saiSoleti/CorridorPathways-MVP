"""CLABE (Clave Bancaria Estandarizada) validation.

Layout (18 digits): BBB PPP AAAAAAAAAAA C
  BBB  institution code   positions 1-3
  PPP  plaza code         positions 4-6
  A..  account number     positions 7-17
  C    check digit        position 18

Check digit: weight the first 17 digits by 3, 7, 1 (repeating), take each
product mod 10, sum, then ``(10 - sum % 10) % 10``.

Rule codes: clabe.format, clabe.checksum,
clabe.bank_code (blocked) and clabe.plaza_code (warning).
"""

from app.validators._mx_banks import BANKS
from app.validators._mx_plazas import PLAZAS
from app.validators.result import CheckResult, Severity

CLABE_LENGTH = 18
_WEIGHTS = (3, 7, 1)
_SEPARATORS = frozenset(" -.\t\u00a0")  # space, dash, dot, tab, no-break space


def compute_check_digit(first17: str) -> int:
    """Return the check digit for the first 17 digits of a CLABE."""
    if len(first17) != CLABE_LENGTH - 1 or not first17.isascii() or not first17.isdigit():
        raise ValueError("expected exactly 17 ASCII digits")
    total = sum((int(d) * _WEIGHTS[i % 3]) % 10 for i, d in enumerate(first17))
    return (10 - total % 10) % 10


def normalize_clabe(value: str) -> str:
    """Strip the separators people paste from spreadsheets and bank portals."""
    return "".join(ch for ch in value if ch not in _SEPARATORS)


def validate_clabe(value: str) -> list[CheckResult]:
    """Run every CLABE check that applies and return one result per check.

    Checks short-circuit: a malformed value only reports ``clabe.format``,
    since checksum and code lookups are meaningless on it.
    """
    clabe = normalize_clabe(value)

    fmt = _check_format(clabe)
    if not fmt.passed:
        return [fmt]

    bank_code, plaza_code = clabe[:3], clabe[3:6]
    expected = compute_check_digit(clabe[:17])
    given = int(clabe[17])
    checksum = CheckResult(
        passed=expected == given,
        code="clabe.checksum",
        severity=Severity.BLOCKED,
        message="Check digit verified"
        if expected == given
        else f"Check digit should be {expected}, received {given}",
        evidence={"computed": expected, "given": given},
    )

    bank = BANKS.get(bank_code)
    bank_result = CheckResult(
        passed=bank is not None,
        code="clabe.bank_code",
        severity=Severity.BLOCKED,
        message=f"Institution {bank_code} is {bank[0]}"
        if bank
        else f"Institution code {bank_code} is not a known SPEI participant",
        evidence={"bank_code": bank_code, "bank": bank[1] if bank else None},
    )

    plaza = PLAZAS.get(plaza_code)
    plaza_result = CheckResult(
        passed=plaza is not None,
        code="clabe.plaza_code",
        severity=Severity.WARNING,
        message=f"Plaza {plaza_code} resolves to {len(plaza)} location(s)"
        if plaza
        else f"Plaza code {plaza_code} is not in the Banxico plaza catalog",
        evidence={
            "plaza_code": plaza_code,
            "locations": [city for city, _ in plaza] if plaza else [],
        },
    )

    return [fmt, checksum, bank_result, plaza_result]


def _check_format(clabe: str) -> CheckResult:
    def fail(message: str, **evidence: object) -> CheckResult:
        return CheckResult(False, "clabe.format", Severity.BLOCKED, message, dict(evidence))

    if not clabe.isascii() or not clabe.isdigit():
        bad = next((i + 1 for i, ch in enumerate(clabe) if not ("0" <= ch <= "9")), None)
        if bad is None:  # empty string
            return fail(f"CLABE must be {CLABE_LENGTH} digits; received 0", length=0)
        return fail("CLABE must contain only digits", position=bad)
    if len(clabe) != CLABE_LENGTH:
        return fail(
            f"CLABE must be {CLABE_LENGTH} digits; received {len(clabe)}", length=len(clabe)
        )
    return CheckResult(
        True, "clabe.format", Severity.BLOCKED, "18 digits", {"length": CLABE_LENGTH}
    )
