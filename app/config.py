"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOG_LEVELS = {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}


class Settings(BaseSettings):
    """Runtime settings for Savor.

    Values are read from ``SAVOR_*`` environment variables and, when present,
    a local ``.env`` file. Secrets are kept out of logs by using ``SecretStr``.
    """

    model_config = SettingsConfigDict(
        env_prefix="SAVOR_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Savor"
    app_env: Literal["dev", "test", "prod"] = "dev"
    debug: bool = True
    secret_key: SecretStr = SecretStr("dev-only-change-me-before-sharing")
    database_url: str = "sqlite+aiosqlite:///./data/savor.db"
    # Turso auth token (SAVOR_TURSO_AUTH_TOKEN); TURSO_AUTH_TOKEN is also
    # accepted as a fallback by the session layer. Never commit a real token.
    turso_auth_token: SecretStr | None = None
    sql_echo: bool = False

    # Swiggy integration. Live mode is intentionally not wired in Phase 1.
    swiggy_mode: Literal["mock", "live"] = "mock"
    swiggy_mcp_url: str = "https://mcp.swiggy.com/food"
    swiggy_redirect_uri: str = "http://localhost:8000/auth/swiggy/callback"
    mock_latency_ms: int = Field(default=60, ge=0, le=5_000)

    log_level: str = "INFO"

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        normalized = value.strip().upper()
        if normalized not in LOG_LEVELS:
            raise ValueError(f"log_level must be one of {sorted(LOG_LEVELS)}")
        return normalized

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        if not (value.startswith("sqlite") or value.startswith("libsql://")):
            raise ValueError("Phase 1 supports SQLite or Turso (libsql) database URLs only")
        return value

    @model_validator(mode="after")
    def validate_production_secret(self) -> Settings:
        if self.app_env == "prod" and self.secret_key.get_secret_value().startswith("dev-only"):
            raise ValueError("SAVOR_SECRET_KEY must be set to a real secret in production")
        if _is_remote_turso_url(self.database_url) and not (
            self.turso_auth_token or os.getenv("TURSO_AUTH_TOKEN")
        ):
            raise ValueError(
                "SAVOR_TURSO_AUTH_TOKEN (or TURSO_AUTH_TOKEN) must be set for Turso database URLs"
            )
        return self

    @property
    def is_dev(self) -> bool:
        return self.app_env == "dev"


def _is_remote_turso_url(database_url: str) -> bool:
    """Whether the URL points at a remote Turso database needing a token."""

    if database_url.startswith("libsql://"):
        return True
    if "sqlite+aiolibsql://" in database_url:
        host = database_url.split("://", 1)[1].split("/")[0].split("?")[0]
        return host not in ("", "localhost")
    return False


@lru_cache
def get_settings() -> Settings:
    """Return the cached application settings instance."""

    return Settings()
