import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.validators import Severity, validate_clabe
from app.validators.clabe import compute_check_digit
from examples.demo_data import (
    CLABE_ALPHA,
    CLABE_ALPHA_BODY,
    CLABE_BRAVO,
    CLABE_CHARLIE,
    CLABE_CHARLIE_BODY,
)

# Synthetic account bodies; fixed digits retain deterministic regression coverage.
VALID = [CLABE_ALPHA, CLABE_BRAVO, CLABE_CHARLIE]


def by_code(results):
    return {r.code: r for r in results}


def overall(results):
    if any(not r.passed and r.severity is Severity.BLOCKED for r in results):
        return "blocked"
    if any(not r.passed for r in results):
        return "warning"
    return "clean"


@pytest.mark.parametrize("clabe", VALID)
def test_valid_clabes_pass_every_check(clabe):
    results = validate_clabe(clabe)
    assert [r.code for r in results] == [
        "clabe.format",
        "clabe.checksum",
        "clabe.bank_code",
        "clabe.plaza_code",
    ]
    assert all(r.passed for r in results), [r.message for r in results if not r.passed]


def test_bank_and_plaza_evidence():
    checks = by_code(validate_clabe(CLABE_ALPHA))
    assert checks["clabe.bank_code"].evidence == {
        "bank_code": "002",
        "bank": "Banco Nacional de México",
    }
    assert checks["clabe.plaza_code"].evidence["locations"] == ["Aguascalientes"]


def test_demo_clabe_has_bad_check_digit():
    checks = by_code(validate_clabe(CLABE_CHARLIE_BODY + "8"))
    assert not checks["clabe.checksum"].passed
    assert checks["clabe.checksum"].evidence == {"computed": 7, "given": 8}
    assert checks["clabe.checksum"].severity is Severity.BLOCKED


@pytest.mark.parametrize(
    ("raw", "expected_length"),
    [
        (CLABE_CHARLIE[:16], 16),
        (CLABE_ALPHA_BODY, 17),
        (CLABE_ALPHA + "0", 19),
    ],
)
def test_wrong_length_is_blocked_and_short_circuits(raw, expected_length):
    results = validate_clabe(raw)
    assert len(results) == 1
    (fmt,) = results
    assert fmt.code == "clabe.format"
    assert not fmt.passed
    assert fmt.severity is Severity.BLOCKED
    assert fmt.evidence == {"length": expected_length}
    assert f"received {expected_length}" in fmt.message


@pytest.mark.parametrize(
    ("raw", "position"),
    [
        (CLABE_ALPHA_BODY + "A", 18),
        ("O" + CLABE_ALPHA[1:], 1),  # letter O, not zero
        # Arabic-Indic digit: isdigit() but not ASCII
        (CLABE_ALPHA[:12] + "\u0667" + CLABE_ALPHA[13:], 13),
        (CLABE_ALPHA + "!", 19),
    ],
)
def test_non_numeric_is_blocked(raw, position):
    (fmt,) = validate_clabe(raw)
    assert not fmt.passed
    assert fmt.message == "CLABE must contain only digits"
    assert fmt.evidence == {"position": position}


def test_empty_string():
    (fmt,) = validate_clabe("")
    assert not fmt.passed
    assert fmt.evidence == {"length": 0}


@pytest.mark.parametrize(
    "pasted",
    [
        f"{CLABE_ALPHA[:3]} {CLABE_ALPHA[3:6]} {CLABE_ALPHA[6:-1]} {CLABE_ALPHA[-1]}",
        f"{CLABE_ALPHA[:3]}-{CLABE_ALPHA[3:6]}-{CLABE_ALPHA[6:-1]}-{CLABE_ALPHA[-1]}",
        f" {CLABE_ALPHA}\t",
        f"{CLABE_ALPHA[:3]}.{CLABE_ALPHA[3:6]}.{CLABE_ALPHA[6:]}",
    ],
)
def test_common_separators_are_tolerated(pasted):
    assert overall(validate_clabe(pasted)) == "clean"


def test_bad_check_digit_is_blocked():
    checks = by_code(validate_clabe(CLABE_ALPHA_BODY + "8"))
    assert not checks["clabe.checksum"].passed
    assert checks["clabe.checksum"].evidence == {"computed": 7, "given": 8}
    assert overall(checks.values()) == "blocked"


def test_unknown_bank_is_blocked():
    clabe17 = "999" + CLABE_ALPHA_BODY[3:]
    clabe = clabe17 + str(compute_check_digit(clabe17))
    checks = by_code(validate_clabe(clabe))
    assert checks["clabe.checksum"].passed
    assert not checks["clabe.bank_code"].passed
    assert checks["clabe.bank_code"].severity is Severity.BLOCKED
    assert overall(checks.values()) == "blocked"


def test_unknown_plaza_is_only_a_warning():
    clabe17 = CLABE_ALPHA_BODY[:3] + "000" + CLABE_ALPHA_BODY[6:]  # plaza 000 is not in the catalog
    clabe = clabe17 + str(compute_check_digit(clabe17))
    checks = by_code(validate_clabe(clabe))
    assert checks["clabe.bank_code"].passed
    assert not checks["clabe.plaza_code"].passed
    assert checks["clabe.plaza_code"].severity is Severity.WARNING
    assert overall(checks.values()) == "warning"


def test_compute_check_digit_rejects_bad_input():
    for bad in ["", "1234", CLABE_ALPHA_BODY[:-1] + "A", CLABE_ALPHA]:
        with pytest.raises(ValueError):
            compute_check_digit(bad)


# --- property-based -------------------------------------------------------

digits = st.text(alphabet="0123456789", min_size=17, max_size=17)


@given(digits)
def test_generated_check_digit_always_verifies(first17):
    clabe = first17 + str(compute_check_digit(first17))
    assert by_code(validate_clabe(clabe))["clabe.checksum"].passed


@given(digits, st.integers(min_value=1, max_value=9))
def test_any_other_final_digit_fails_checksum(first17, delta):
    good = compute_check_digit(first17)
    clabe = first17 + str((good + delta) % 10)
    assert not by_code(validate_clabe(clabe))["clabe.checksum"].passed


@given(digits, st.integers(min_value=0, max_value=16), st.integers(min_value=1, max_value=9))
def test_any_single_digit_typo_is_caught(first17, pos, delta):
    # Weights 3, 7, 1 are coprime with 10, so every single-digit substitution
    # changes the check digit. This is the property that makes the checksum
    # worth having for hand-keyed bank details.
    clabe = first17 + str(compute_check_digit(first17))
    typo_digit = (int(clabe[pos]) + delta) % 10
    typo = clabe[:pos] + str(typo_digit) + clabe[pos + 1 :]
    assert not by_code(validate_clabe(typo))["clabe.checksum"].passed


@given(st.text(max_size=40))
def test_never_raises_on_arbitrary_input(value):
    results = validate_clabe(value)
    assert results
    assert results[0].code == "clabe.format"
