"""RFC (Registro Federal de Contribuyentes) validation.

Two layouts:
  persona moral   (company)     12 chars: LLL  YYMMDD HHC
  persona física  (individual)  13 chars: LLLL YYMMDD HHC

  L  letters from the name (A-Z, Ñ, &)
  YYMMDD  incorporation or birth date
  HH  homoclave assigned by SAT
  C   check digit (0-9 or A)

Check digit: left-pad the first 11 or 12 characters with spaces to 12, map
each through ``_ALPHABET`` to its index, weight positions by 13 down to 2, sum,
then take ``_ALPHABET[(11 - sum) % 11]``.

Rule codes: rfc.format (blocked) and rfc.checksum
(warning). The checksum is a warning, not a block, because a small share of
RFCs SAT actually issued carry check digits that don't verify. ``rfc.generic``
(warning) flags SAT's placeholder RFCs, which identify nobody.
"""

import re
import unicodedata
from datetime import date

from app.validators.result import CheckResult, Severity

_ALPHABET = "0123456789ABCDEFGHIJKLMN&OPQRSTUVWXYZ Ñ"
_SEPARATORS = frozenset(" -._\t\u00a0")

_MORAL = re.compile(r"[A-ZÑ&]{3}[0-9]{6}[0-9A-Z]{3}")
_FISICA = re.compile(r"[A-ZÑ&]{4}[0-9]{6}[0-9A-Z]{3}")
_FISICA_NO_HOMOCLAVE = re.compile(r"[A-ZÑ&]{4}[0-9]{6}")
_ALLOWED = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZÑ&0123456789")

# SAT replaces the last letter of these with X, so no issued RFC starts with them.
_DISALLOWED_WORDS = frozenset(
    {
        "BUEI", "BUEY", "CACA", "CACO", "CAGA", "CAGO", "CAKA", "CAKO", "COGE",
        "COJA", "COJE", "COJI", "COJO", "CULO", "FETO", "GUEY", "JOTO", "KACA",
        "KACO", "KAGA", "KAGO", "KAKA", "KOGE", "KOJO", "KULO", "MAME", "MAMO",
        "MEAR", "MEAS", "MEON", "MION", "MOCO", "MULA", "PEDA", "PEDO", "PENE",
        "PUTA", "PUTO", "QULO", "RATA", "RUIN",
    }
)  # fmt: skip

# SAT placeholders: sales to the general public, and foreign residents.
GENERIC_RFCS = {
    "XAXX010101000": "generic RFC for the general public",
    "XEXX010101000": "generic RFC for foreign residents",
}


def normalize_rfc(value: str) -> str:
    """Uppercase, compose accents (so N + combining tilde becomes Ñ), and strip
    the separators people type between the name, date and homoclave blocks."""
    composed = unicodedata.normalize("NFC", value).upper()
    return "".join(ch for ch in composed if ch not in _SEPARATORS)


def compute_check_digit(body: str) -> str:
    """Return the check digit for the first 11 (moral) or 12 (física) characters."""
    if len(body) not in (11, 12) or any(ch not in _ALPHABET or ch == " " for ch in body):
        raise ValueError("expected 11 or 12 RFC characters")
    padded = body.rjust(12)
    total = sum(_ALPHABET.index(ch) * (13 - i) for i, ch in enumerate(padded))
    return _ALPHABET[(11 - total) % 11]


def validate_rfc(value: str) -> list[CheckResult]:
    """Run every RFC check that applies and return one result per check.

    A format failure short-circuits: checksum and placeholder checks are
    meaningless on a value that isn't shaped like an RFC.
    """
    rfc = normalize_rfc(value)

    fmt = _check_format(rfc)
    if not fmt.passed:
        return [fmt]

    generic = GENERIC_RFCS.get(rfc)
    if generic is not None:
        # Placeholders aren't issued to anyone, so their check digit says nothing.
        return [
            fmt,
            CheckResult(
                False,
                "rfc.generic",
                Severity.WARNING,
                f"{rfc} is SAT's {generic}; it does not identify this supplier",
                {"generic": True},
            ),
        ]

    expected = compute_check_digit(rfc[:-1])
    given = rfc[-1]
    checksum = CheckResult(
        passed=expected == given,
        code="rfc.checksum",
        severity=Severity.WARNING,
        message="Check digit verified"
        if expected == given
        else f"Check digit should be {expected}, received {given}",
        evidence={"computed": expected, "given": given},
    )

    generic_result = CheckResult(
        True, "rfc.generic", Severity.WARNING, "RFC is supplier-specific", {"generic": False}
    )

    return [fmt, checksum, generic_result]


def _check_format(rfc: str) -> CheckResult:
    def fail(message: str, **evidence: object) -> CheckResult:
        return CheckResult(False, "rfc.format", Severity.BLOCKED, message, dict(evidence))

    if not rfc:
        return fail("RFC must be 12 (company) or 13 (individual) characters; received 0", length=0)

    bad = next((i + 1 for i, ch in enumerate(rfc) if ch not in _ALLOWED), None)
    if bad is not None:
        return fail("RFC contains an invalid character", position=bad, character=rfc[bad - 1])

    if len(rfc) == 10 and _FISICA_NO_HOMOCLAVE.fullmatch(rfc):
        return fail(
            "RFC is missing its 3-character homoclave; ask the supplier for the full RFC",
            length=10,
        )

    if len(rfc) == 12:
        entity, pattern, name_len = "moral", _MORAL, 3
    elif len(rfc) == 13:
        entity, pattern, name_len = "fisica", _FISICA, 4
    else:
        return fail(
            f"RFC must be 12 (company) or 13 (individual) characters; received {len(rfc)}",
            length=len(rfc),
        )

    if not pattern.fullmatch(rfc):
        return fail(
            f"RFC does not match the persona {_label(entity)} layout "
            f"({name_len} letters, 6-digit date, 3-character homoclave)",
            entity_type=entity,
        )

    if entity == "fisica" and rfc[:4] in _DISALLOWED_WORDS:
        return fail(
            f"RFC cannot start with {rfc[:4]}; SAT never issues this prefix",
            entity_type=entity,
        )

    stamp = rfc[name_len : name_len + 6]
    registered = _parse_date(stamp)
    if registered is None:
        return fail(f"RFC date {stamp} is not a real calendar date (YYMMDD)", date=stamp)

    return CheckResult(
        True,
        "rfc.format",
        Severity.BLOCKED,
        f"Valid persona {_label(entity)} RFC",
        {"entity_type": entity, "date": stamp},
    )


def _parse_date(stamp: str) -> date | None:
    # The century isn't encoded. 2000+YY accepts every MMDD that 1900+YY does
    # (and also 000229, which a 1900 reading would reject). Good enough for a
    # structural check: the goal is to catch typos, not establish a birth date.
    try:
        return date(2000 + int(stamp[:2]), int(stamp[2:4]), int(stamp[4:6]))
    except ValueError:
        return None


def _label(entity: str) -> str:
    return "física" if entity == "fisica" else "moral"
