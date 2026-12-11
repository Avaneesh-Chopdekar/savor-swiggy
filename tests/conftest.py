"""Shared pytest fixtures."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db import models  # noqa: F401  (registers ORM models on Base.metadata)
from app.db.base import Base
from app.db.session import create_db
from app.main import create_app


async def _create_schema(settings: Settings) -> None:
    engine, _ = create_db(settings)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
    finally:
        await engine.dispose()


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        app_env="test",
        debug=True,
        secret_key="test-only-secret",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'test.db'}",
        swiggy_mode="mock",
        mock_latency_ms=0,
        log_level="WARNING",
    )


@pytest.fixture
def client(test_settings: Settings) -> Iterator[TestClient]:
    asyncio.run(_create_schema(test_settings))
    app = create_app(test_settings)
    with TestClient(app) as test_client:
        yield test_client
