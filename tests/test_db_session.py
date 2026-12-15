"""Database engine-config translation tests (local SQLite + Turso)."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import select, text

from app.config import Settings
from app.db.base import Base
from app.db.models import User, UserPreference
from app.db.session import create_db, database_engine_config, sync_database_engine_config


def _settings(**overrides: object) -> Settings:
    kwargs: dict[str, object] = {
        "app_env": "test",
        "secret_key": "test-only-secret",
        "_env_file": None,
    }
    kwargs.update(overrides)
    return Settings(**kwargs)  # type: ignore[arg-type]


def test_local_sqlite_passes_through_with_timeout() -> None:
    url, connect_args = database_engine_config(_settings())

    assert url.startswith("sqlite+aiosqlite")
    assert connect_args == {"timeout": 30}


def test_turso_libsql_url_is_translated_to_sync_dialect() -> None:
    settings = _settings(
        database_url="libsql://savor-demo-org.turso.io",
        turso_auth_token="super-secret-token",
    )

    url, connect_args = sync_database_engine_config(settings)

    assert url == "sqlite+libsql://savor-demo-org.turso.io?secure=true"
    assert connect_args == {"auth_token": "super-secret-token"}
    assert "super-secret-token" not in url


def test_turso_token_can_come_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TURSO_AUTH_TOKEN", "env-token")
    settings = _settings(database_url="libsql://savor-demo-org.turso.io")

    _, connect_args = sync_database_engine_config(settings)

    assert connect_args == {"auth_token": "env-token"}


def test_ready_made_aiolibsql_url_gets_secure_query() -> None:
    settings = _settings(
        database_url="sqlite+aiolibsql://savor-demo-org.turso.io",
        turso_auth_token="super-secret-token",
    )

    url, connect_args = sync_database_engine_config(settings)

    assert url == "sqlite+libsql://savor-demo-org.turso.io?secure=true"
    assert connect_args == {"auth_token": "super-secret-token"}


def test_remote_turso_url_without_token_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TURSO_AUTH_TOKEN", raising=False)

    with pytest.raises(ValueError, match="TURSO_AUTH_TOKEN"):
        _settings(database_url="libsql://savor-demo-org.turso.io")


def test_turso_url_with_token_is_accepted() -> None:
    settings = _settings(
        database_url="libsql://savor-demo-org.turso.io",
        turso_auth_token="super-secret-token",
    )

    assert settings.database_url.startswith("libsql://")


async def test_turso_bridge_round_trips_preferences(tmp_path: Path) -> None:
    pytest.importorskip("sqlalchemy_libsql")

    settings = _settings(database_url=f"sqlite+aiolibsql:///{tmp_path / 't.db'}")
    engine, factory = create_db(settings)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        async with factory() as session:
            user = User(display_name="Turso Tester")
            user.preferences = UserPreference()
            session.add(user)
            await session.commit()

            budget = await session.scalar(select(UserPreference.meal_budget_paise))
            assert budget == 30_000
            health = (await session.execute(text("SELECT 1"))).scalar()
            assert health == 1
    finally:
        await engine.dispose()
