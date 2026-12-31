"""Synthetic inputs for a local validation demo; never use them to make a payment.

These are invented structural test vectors, not records retrieved from any supplier.
A passing checksum does not establish that an identifier is assigned or owned.
"""

import json

# Independently specified account bodies and expected check digits.
CLABE_ALPHA_BODY = "002010" + "00000042424"
CLABE_BRAVO_BODY = "032180" + "00000031313"
CLABE_CHARLIE_BODY = "012180" + "00000052525"
CLABE_ALPHA = CLABE_ALPHA_BODY + "7"
CLABE_BRAVO = CLABE_BRAVO_BODY + "5"
CLABE_CHARLIE = CLABE_CHARLIE_BODY + "7"

RFC_PERSONAL_BODY = "DEMO" + "010101" + "T1"
RFC_COMPANY_BODY = "DMO" + "020202" + "T2"
RFC_ALTERNATE_BODY = "ZZZ" + "030303" + "T3"
RFC_PERSONAL = RFC_PERSONAL_BODY + "7"
RFC_COMPANY = RFC_COMPANY_BODY + "6"
RFC_ALTERNATE = RFC_ALTERNATE_BODY + "7"


def demo_payload() -> dict[str, object]:
    """Return a three-row demonstration with clean, warning, and blocked results."""
    return {
        "country": "MX",
        "records": [
            {
                "ref": "demo-clean",
                "legal_name": "Demo Supplier Alpha",
                "clabe": CLABE_CHARLIE,
                "rfc": RFC_COMPANY,
            },
            {
                "ref": "demo-warning",
                "legal_name": "Demo Supplier Bravo",
                "clabe": CLABE_BRAVO,
                "rfc": RFC_ALTERNATE_BODY + "8",
            },
            {
                "ref": "demo-blocked",
                "legal_name": "Demo Supplier Charlie",
                "clabe": CLABE_ALPHA_BODY + "8",
                "rfc": RFC_COMPANY,
            },
        ],
    }


if __name__ == "__main__":
    print(json.dumps(demo_payload(), indent=2))
