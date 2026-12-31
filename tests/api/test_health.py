import pytest

from app.core.config import Settings


async def test_liveness(client):
    r = await client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": None}
    assert r.headers["x-request-id"].startswith("req_")


async def test_inbound_request_id_is_echoed(client):
    r = await client.get("/healthz", headers={"X-Request-ID": "trace-123"})
    assert r.headers["x-request-id"] == "trace-123"


async def test_not_found_uses_error_envelope(client):
    r = await client.get("/nope", headers={"X-Request-ID": "trace-404"})
    assert r.status_code == 404
    assert r.json() == {
        "error": {
            "code": "http.404",
            "message": "Not Found",
            "details": [],
            "request_id": "trace-404",
        }
    }


@pytest.fixture
def unreachable_db_settings() -> Settings:
    return Settings(
        env="test",
        log_level="WARNING",
        database_url="postgresql+asyncpg://nobody:nothing@127.0.0.1:1/none",
    )


async def test_readiness_reports_db_down(unreachable_db_settings):
    from httpx import ASGITransport, AsyncClient

    from app.main import create_app

    app = create_app(unreachable_db_settings)
    transport = ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=transport, base_url="http://t") as c,
    ):
        r = await c.get("/readyz")
    assert r.status_code == 503
    assert r.json() == {"status": "unavailable", "database": "unavailable"}


@pytest.mark.db
async def test_readiness_with_db(client):
    r = await client.get("/readyz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ok"}
