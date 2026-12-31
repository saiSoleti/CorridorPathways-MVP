"""Migrations apply cleanly from empty, roll back, and match the models.

These tests are sync on purpose: migrations/env.py calls asyncio.run().
"""

import asyncio

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy.ext.asyncio import create_async_engine

from app.models import Base
from tests.conftest import DATABASE_URL

pytestmark = pytest.mark.db


def _cfg() -> Config:
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", DATABASE_URL or "")
    return cfg


def test_upgrade_downgrade_upgrade():
    cfg = _cfg()
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


def test_models_match_migrations():
    command.upgrade(_cfg(), "head")

    async def diff():
        engine = create_async_engine(DATABASE_URL)
        async with engine.connect() as conn:
            result = await conn.run_sync(
                lambda c: compare_metadata(MigrationContext.configure(c), Base.metadata)
            )
        await engine.dispose()
        return result

    assert asyncio.run(diff()) == []
