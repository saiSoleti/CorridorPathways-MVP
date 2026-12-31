from functools import lru_cache
from typing import Literal

from pydantic import Field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="CORRIDOR_", extra="ignore")

    env: Literal["local", "test", "staging", "production"] = "local"
    log_level: str = "INFO"
    # Local disposable database default; use an environment-provided URL for deployments.
    database_url: PostgresDsn = Field(
        default=PostgresDsn(
            "postgresql+asyncpg://corridor:corridor_demo_only@localhost:5432/corridor"
        )
    )
    db_pool_size: int = 5
    db_echo: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
