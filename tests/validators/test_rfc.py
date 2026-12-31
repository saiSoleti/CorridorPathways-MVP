import string

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from app.validators import Severity, validate_rfc
from app.validators.rfc import _DISALLOWED_WORDS, compute_check_digit, normalize_rfc
from examples.demo_data import (
    RFC_ALTERNATE,
    RFC_COMPANY,
    RFC_COMPANY_BODY,
    RFC_PERSONAL,
    RFC_PERSONAL_BODY,
)

# Synthetic bodies with expected check digits supplied by the demo fixtures.
VALID = [(RFC_PERSONAL, "fisica"), (RFC_COMPANY, "moral"), (RFC_ALTERNATE, "moral")]


def by_code(results):
    return {r.code: r for r in results}


@pytest.mark.parametrize(("rfc", "entity"), VALID)
def test_valid_rfcs_pass_every_check(rfc, entity):
    results = validate_rfc(rfc)
    assert [r.code for r in results] == ["rfc.format", "rfc.checksum", "rfc.generic"]
    assert all(r.passed for r in results), [r.message for r in results if not r.passed]
    assert results[0].evidence["entity_type"] == entity


@pytest.mark.parametrize(
    "raw",
    [
        RFC_PERSONAL.lower(),
        f"{RFC_PERSONAL[:4]} {RFC_PERSONAL[4:10]} {RFC_PERSONAL[10:]}",
        f"{RFC_PERSONAL[:4]}-{RFC_PERSONAL[4:10]}-{RFC_PERSONAL[10:]}",
        f"  {RFC_COMPANY[:3]}-{RFC_COMPANY[3:9]}-{RFC_COMPANY[9:]} ",
        f"{RFC_COMPANY[:3]}.{RFC_COMPANY[3:9]}.{RFC_COMPANY[9:]}",
    ],
)
def test_case_and_separators_are_normalized(raw):
    assert all(r.passed for r in validate_rfc(raw))


def test_composed_and_decomposed_enye_are_equivalent():
    assert normalize_rfc("Ñ") == normalize_rfc("ñ") == "Ñ"


def test_ampersand_and_enye_are_valid_name_characters():
    for body in ("&AB020202", "ÑAB020202"):
        rfc = body + "8T" + compute_check_digit(body + "8T")
        assert all(r.passed for r in validate_rfc(rfc)), rfc


def test_bad_check_digit_is_a_warning_not_a_block():
    # Synthetic personal-format RFC with a deliberately altered check digit.
    checks = by_code(validate_rfc(RFC_PERSONAL_BODY + "8"))
    assert checks["rfc.format"].passed
    assert not checks["rfc.checksum"].passed
    assert checks["rfc.checksum"].severity is Severity.WARNING
    assert checks["rfc.checksum"].evidence == {"computed": "7", "given": "8"}


def test_demo_company_rfc_has_bad_check_digit():
    checks = by_code(validate_rfc(RFC_COMPANY_BODY + "7"))
    assert not checks["rfc.checksum"].passed
    assert checks["rfc.checksum"].evidence == {"computed": "6", "given": "7"}


def test_check_digit_can_be_a():
    # Remainder 1 maps to 'A'. Search a deterministic body that produces it.
    body = next(
        f"DMO{yy:02d}0202{h}"
        for yy in range(100)
        for h in ("8T", "1A", "2B", "3C")
        if compute_check_digit(f"DMO{yy:02d}0202{h}") == "A"
    )
    assert all(r.passed for r in validate_rfc(body + "A"))


@pytest.mark.parametrize(
    ("rfc", "label"),
    [
        ("XAXX010101000", "general public"),
        ("XEXX010101000", "foreign residents"),
    ],
)
def test_generic_rfcs_are_flagged_and_skip_checksum(rfc, label):
    results = validate_rfc(rfc)
    assert [r.code for r in results] == ["rfc.format", "rfc.generic"]
    generic = results[1]
    assert not generic.passed
    assert generic.severity is Severity.WARNING
    assert label in generic.message


@pytest.mark.parametrize(
    ("raw", "fragment", "evidence"),
    [
        ("", "received 0", {"length": 0}),
        ("DMO-020202", "received 9", {"length": 9}),
        (RFC_COMPANY_BODY, "received 11", {"length": 11}),
        (RFC_PERSONAL + "X", "received 14", {"length": 14}),
        (RFC_PERSONAL[:10], "missing its 3-character homoclave", {"length": 10}),
        ("DE#" + RFC_PERSONAL[3:], "invalid character", {"position": 3, "character": "#"}),
        ("DEMÉ" + RFC_PERSONAL[4:], "invalid character", {"position": 4, "character": "É"}),
        ("DM1" + RFC_COMPANY[3:], "persona moral layout", {"entity_type": "moral"}),
        ("DEMOX" + RFC_PERSONAL[5:], "persona física layout", {"entity_type": "fisica"}),
        ("PUTO" + RFC_PERSONAL[4:], "never issues this prefix", {"entity_type": "fisica"}),
        ("DMO" + "931314" + RFC_COMPANY[-3:], "not a real calendar date", {"date": "931314"}),
        ("DMO" + "930230" + RFC_COMPANY[-3:], "not a real calendar date", {"date": "930230"}),
    ],
)
def test_format_failures_block_and_short_circuit(raw, fragment, evidence):
    results = validate_rfc(raw)
    assert len(results) == 1
    (fmt,) = results
    assert fmt.code == "rfc.format"
    assert not fmt.passed
    assert fmt.severity is Severity.BLOCKED
    assert fragment in fmt.message
    assert fmt.evidence == evidence


def test_leap_day_is_accepted():
    body = "DMO000229" + "8T"
    assert by_code(validate_rfc(body + compute_check_digit(body)))["rfc.format"].passed


@pytest.mark.parametrize("bad", ["", RFC_COMPANY_BODY[:8], RFC_COMPANY + "X", "DMO 20202T2"])
def test_compute_check_digit_rejects_bad_bodies(bad):
    with pytest.raises(ValueError):
        compute_check_digit(bad)


# --- properties -------------------------------------------------------------

LETTERS = string.ascii_uppercase + "Ñ&"
ALNUM = string.ascii_uppercase + string.digits


@st.composite
def rfc_bodies(draw):
    name_len = draw(st.sampled_from([3, 4]))
    name = "".join(draw(st.lists(st.sampled_from(LETTERS), min_size=name_len, max_size=name_len)))
    yy = draw(st.integers(0, 99))
    mm = draw(st.integers(1, 12))
    dd = draw(st.integers(1, 28))
    homo = "".join(draw(st.lists(st.sampled_from(ALNUM), min_size=2, max_size=2)))
    body = f"{name}{yy:02d}{mm:02d}{dd:02d}{homo}"
    assume(name_len == 3 or name not in _DISALLOWED_WORDS)
    return body


@given(rfc_bodies())
def test_generated_check_digit_always_verifies(body):
    results = validate_rfc(body + compute_check_digit(body))
    assert all(r.passed for r in results), [r.message for r in results]


@given(rfc_bodies(), st.sampled_from("0123456789A"))
def test_every_other_check_digit_warns(body, digit):
    assume(digit != compute_check_digit(body))
    checks = by_code(validate_rfc(body + digit))
    assert checks["rfc.format"].passed
    assert not checks["rfc.checksum"].passed


@given(st.text(max_size=40))
def test_arbitrary_input_never_raises(value):
    results = validate_rfc(value)
    assert results
    assert results[0].code == "rfc.format"
