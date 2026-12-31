from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app
from app.schemas.validate import MAX_PREVIEW_RECORDS
from app.validators import RULE_SET_VERSION
from examples.demo_data import (
    CLABE_CHARLIE,
    CLABE_CHARLIE_BODY,
    RFC_COMPANY,
    RFC_COMPANY_BODY,
    demo_payload,
)

URL = "/v1/validate/preview"

CLEAN = {
    "ref": "row-1",
    "legal_name": "Demo Supplier Alpha",
    "clabe": CLABE_CHARLIE,
    "rfc": RFC_COMPANY,
}


def codes(result):
    return {c["code"]: c for c in result["checks"]}


async def test_clean_record(client):
    r = await client.post(URL, json={"country": "MX", "records": [CLEAN]})
    assert r.status_code == 200
    body = r.json()
    assert body["rule_set_version"] == RULE_SET_VERSION
    assert body["summary"] == {"total": 1, "clean": 1, "warning": 0, "blocked": 0}
    (result,) = body["results"]
    assert result["ref"] == "row-1"
    assert result["overall"] == "clean"
    assert list(codes(result)) == [
        "clabe.format", "clabe.checksum", "clabe.bank_code", "clabe.plaza_code",
        "rfc.format", "rfc.checksum", "rfc.generic",
    ]  # fmt: skip
    bank = codes(result)["clabe.bank_code"]
    assert bank == {
        "code": "clabe.bank_code",
        "passed": True,
        "severity": "blocked",
        "message": "Institution 012 is BBVA BANCOMER",
        "evidence": {"bank_code": "012", "bank": "BBVA Bancomer"},
    }


async def test_synthetic_blocked_batch(client):
    # Deliberately invalid check digits and malformed lengths.
    records = [
        {
            "ref": "row-1",
            "legal_name": "Demo Supplier Alpha",
            "clabe": CLABE_CHARLIE_BODY + "8",
            "rfc": RFC_COMPANY_BODY + "7",
        },
        {
            "ref": "row-2",
            "legal_name": "Demo Supplier Bravo",
            "clabe": CLABE_CHARLIE[:16],
            "rfc": "DMO-020202",
        },
    ]
    r = await client.post(URL, json={"country": "MX", "records": records})
    assert r.status_code == 200
    body = r.json()
    assert body["summary"] == {"total": 2, "clean": 0, "warning": 0, "blocked": 2}
    row1, row2 = body["results"]
    assert not codes(row1)["clabe.checksum"]["passed"]
    assert not codes(row1)["rfc.checksum"]["passed"]
    assert codes(row2)["clabe.format"]["evidence"] == {"length": 16}
    assert codes(row2)["rfc.format"]["evidence"] == {"length": 9}


async def test_warning_only_record(client):
    rec = {**CLEAN, "rfc": RFC_COMPANY_BODY + "7"}  # bad RFC check digit is a warning
    body = (await client.post(URL, json={"records": [rec]})).json()
    assert body["results"][0]["overall"] == "warning"
    assert body["summary"]["warning"] == 1


async def test_missing_fields(client):
    records = [
        {"ref": "no-clabe", "rfc": RFC_COMPANY},
        {"ref": "no-rfc", "clabe": CLABE_CHARLIE, "rfc": "  "},
    ]
    body = (await client.post(URL, json={"records": records})).json()
    no_clabe, no_rfc = body["results"]
    assert no_clabe["overall"] == "blocked"
    assert codes(no_clabe)["clabe.missing"]["severity"] == "blocked"
    assert no_rfc["overall"] == "warning"
    assert codes(no_rfc)["rfc.missing"]["severity"] == "warning"


async def test_results_keep_request_order_and_refs(client):
    records = [{**CLEAN, "ref": f"r{i}"} for i in range(5)]
    body = (await client.post(URL, json={"records": records})).json()
    assert [x["ref"] for x in body["results"]] == [f"r{i}" for i in range(5)]


async def test_works_with_database_down():
    # Stateless by design: the demo must not depend on Postgres.
    app = create_app(
        Settings(
            env="test",
            log_level="WARNING",
            database_url="postgresql+asyncpg://nobody:nothing@127.0.0.1:1/none",
        )
    )
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c,
    ):
        r = await c.post(URL, json={"records": [CLEAN]})
    assert r.status_code == 200
    assert r.json()["summary"]["clean"] == 1


async def test_rejects_other_countries(client):
    r = await client.post(URL, json={"country": "US", "records": [CLEAN]})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "request.invalid"


async def test_rejects_empty_and_oversized_batches(client):
    r = await client.post(URL, json={"records": []})
    assert r.status_code == 422
    too_many = [{**CLEAN, "ref": str(i)} for i in range(MAX_PREVIEW_RECORDS + 1)]
    r = await client.post(URL, json={"records": too_many})
    assert r.status_code == 422


async def test_rejects_unknown_fields_and_oversized_values(client):
    r = await client.post(URL, json={"records": [{**CLEAN, "iban": "x"}]})
    assert r.status_code == 422
    r = await client.post(URL, json={"records": [{**CLEAN, "clabe": "1" * 201}]})
    assert r.status_code == 422


async def test_showcase_demo_payload(client):
    response = await client.post(URL, json=demo_payload())
    assert response.status_code == 200
    assert response.json()["summary"] == {"total": 3, "clean": 1, "warning": 1, "blocked": 1}
    assert [item["overall"] for item in response.json()["results"]] == [
        "clean",
        "warning",
        "blocked",
    ]
