"""Configuration guards."""

from __future__ import annotations

import os

import pytest

from app.adapters.swiggy.errors import LiveSwiggyNotConfiguredError
from app.adapters.swiggy.factory import build_swiggy_client
from app.config import Settings


def test_mock_is_the_default(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in list(os.environ):
        if key.startswith("SAVOR_"):
            monkeypatch.delenv(key)

    settings = Settings(_env_file=None)

    assert settings.swiggy_mode == "mock"
    assert settings.database_url.startswith("sqlite+aiosqlite")


def test_live_mode_fails_fast_until_wired() -> None:
    settings = Settings(
        app_env="test",
        secret_key="test-only-secret",
        swiggy_mode="live",
        _env_file=None,
    )

    with pytest.raises(LiveSwiggyNotConfiguredError):
        build_swiggy_client(settings)


def test_non_sqlite_database_url_is_rejected() -> None:
    with pytest.raises(ValueError, match="SQLite"):
        Settings(
            app_env="test",
            secret_key="test-only-secret",
            database_url="postgresql+asyncpg://localhost/savor",
            _env_file=None,
        )
