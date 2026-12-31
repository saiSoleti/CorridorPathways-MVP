from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text

router = APIRouter(tags=["health"])


class Health(BaseModel):
    status: Literal["ok", "unavailable"]
    database: Literal["ok", "unavailable"] | None = None


@router.get("/healthz", response_model=Health)
async def liveness() -> Health:
    """Process is up. Never touches dependencies, so Cloud Run doesn't restart
    healthy containers when Postgres blips."""
    return Health(status="ok")


@router.get("/readyz", response_model=Health, responses={503: {"model": Health}})
async def readiness(request: Request) -> Health | JSONResponse:
    try:
        async with request.app.state.engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception:
        body = Health(status="unavailable", database="unavailable")
        return JSONResponse(status_code=503, content=body.model_dump())
    return Health(status="ok", database="ok")
