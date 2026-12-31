# Corridor Pathways — Validation Proof of Concept

**FinTech · Cross-border payments · FastAPI**

Corridor Pathways explores how U.S. businesses can validate Mexican supplier payment information before initiating cross-border payments. Incorrect account details or tax identifiers can create avoidable payment exceptions and operational friction.

This showcase is **MVP 0**, a local proof of concept for the pre-payment validation layer. It does not send, hold, or settle money.

## What the MVP does

- Validates the structure, checksum, bank code, and plaza code of Mexican CLABE account identifiers.
- Validates the format, date, checksum, and generic-placeholder status of Mexican RFC tax identifiers.
- Processes up to 500 records in a single stateless API request, returning **clean**, **warning**, and **blocked** results with rule-level explanations and evidence.
- Provides versioned validation rules, structured error responses, request IDs, and liveness/readiness checks.
- Includes a PostgreSQL/SQLAlchemy foundation, Alembic migrations, Docker, and automated tests.

A structurally valid identifier is not proof of account ownership or an active account. A warning or blocked result is a validation outcome, not a regulatory determination.

## Architecture

```mermaid
flowchart LR
    A["Synthetic supplier records"] --> B["FastAPI /v1/validate/preview"]
    B --> C["Validation service"]
    C --> D["CLABE rules"]
    C --> E["RFC rules"]
    D --> F["Rule results"]
    E --> F
    F --> G["Clean / Warning / Blocked"]
```

The preview does not read from or write to PostgreSQL. The database foundation is separate, and the pure-Python validators have no external service dependencies.

| Layer | Technologies |
| --- | --- |
| API and schemas | Python 3.12, FastAPI, Pydantic |
| Data foundation | PostgreSQL 16, async SQLAlchemy, Alembic |
| Testing | pytest, Hypothesis, HTTPX |
| Quality checks | Ruff, mypy, pip-audit |
| Packaging | uv, Docker, GitHub Actions |

## Run a local demo

Prerequisites: Python 3.12+ and [uv](https://docs.astral.sh/uv/). No API keys or payment-service accounts are required.

```bash
uv sync --locked
cp .env.example .env
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [Swagger UI](http://localhost:8000/docs) or use a second terminal to send the included synthetic payload.

```bash
uv run python -m examples.demo_data | curl -s \
  http://localhost:8000/v1/validate/preview \
  -H 'Content-Type: application/json' -d @-
```

The demo contains three invented rows, one clean, one warning, and one blocked:

```json
{
  "summary": {
    "total": 3,
    "clean": 1,
    "warning": 1,
    "blocked": 1
  }
}
```

Each result additionally contains its reference, overall status, individual rule results, and the rule-set version in the response. The example account and tax-identifier values are generated structural test fixtures; never use them to pay an actual supplier.

### Optional database setup

```bash
make db
make migrate
```

The included Docker Compose service binds PostgreSQL to loopback and uses disposable local-only example credentials. Configure separate secrets for any real environment.

## API surface

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/healthz` | Application liveness |
| GET | `/readyz` | Database readiness |
| POST | `/v1/validate/preview` | Stateless batch validation |

## Project structure

```text
app/
  api/           FastAPI routes
  core/          Configuration, errors, logging, middleware
  db/            Async database session and engine
  models/        SQLAlchemy organization model
  schemas/       Validated request and response contracts
  services/      Batch validation orchestration
  validators/    Pure CLABE and RFC validation rules
examples/        Synthetic demonstration data
migrations/      Database schema migrations
tests/           Unit, property-based, API, and migration tests
```

Run the test suite with `uv run pytest -q`, or `make check` for lint, formatting, typing, and tests. Database-dependent tests require a running PostgreSQL instance and the `CORRIDOR_DATABASE_URL` environment variable.

## Scope and safety

- This is a local prototype, not a production payment system.
- The preview endpoint is unauthenticated and does not yet implement rate limiting. Do not expose it directly to the internet as a production service.
- It does not establish supplier identity, account ownership, sanctions status, or legal-name match; it does not execute any transactions.
- The bundled bank/plaza reference tables are research/demo data, not an authoritative real-time registry.
- All demonstration supplier records are invented. Do not submit actual taxpayer or bank-account information to a demo.

## Third-party notice

The bundled Mexican bank and plaza reference tables were generated from [clabe-validator v3.2.2](https://github.com/center-key/clabe-validator/tree/v3.2.2). Its MIT license and copyright notice are preserved in [THIRD_PARTY_LICENSES/clabe-validator-LICENSE.txt](THIRD_PARTY_LICENSES/clabe-validator-LICENSE.txt).

The third-party notice applies to those reference tables; it does not grant an open-source license to the remaining Corridor Pathways source.

