"""Async database engine and session factory creation.

Local SQLite uses the async ``aiosqlite`` dialect as before.

Turso (libsql) goes through the *sync* ``sqlite+libsql`` dialect bridged into
async sessions: ``sqlalchemy-libsql`` 0.2.0's async dialect shim does not
provide the adapted async cursor modern SQLAlchemy requires (verified: the
async dialect fails on result handling), while its sync dialect is the
upstream-supported path. Savor's database surface is tiny (preferences reads,
health check), so a sync engine behind a small async session bridge — each
call executed via ``asyncio.to_thread`` — is the safe production route. The
bridge lives here so routes/repositories keep using ``await session.scalar``
etc. unchanged. Requires the ``turso`` extra to be installed.
"""

from __future__ import annotations

import asyncio
import os
from contextlib import AbstractAsyncContextManager
from pathlib import Path
from typing import Any

from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings


def is_libsql_url(database_url: str) -> bool:
    url = make_url(database_url)
    return url.get_backend_name() == "libsql" or url.drivername == "sqlite+aiolibsql"


def _turso_token(settings: Settings) -> str:
    if settings.turso_auth_token is not None:
        return settings.turso_auth_token.get_secret_value()
    return os.getenv("TURSO_AUTH_TOKEN", "")


def database_engine_config(settings: Settings) -> tuple[str, dict[str, object]]:
    """Async engine URL + connect args for the local/aiosqlite path."""

    url = make_url(settings.database_url)
    connect_args: dict[str, object] = {}
    if url.drivername == "sqlite+aiosqlite":
        connect_args["timeout"] = 30
    return settings.database_url, connect_args


def sync_database_engine_config(settings: Settings) -> tuple[str, dict[str, object]]:
    """Sync ``sqlite+libsql`` URL + connect args for Turso databases.

    Accepts the natural ``libsql://<db>-<org>.turso.io`` URL from the Turso
    CLI or a ready-made ``sqlite+aiolibsql://`` URL, normalizing both to the
    sync dialect with ``secure=true`` for remote hosts. The auth token goes
    via connect args so it never appears in the URL (or in logs).
    """

    url = make_url(settings.database_url)
    token = _turso_token(settings)
    connect_args: dict[str, object] = {}
    if token:
        connect_args["auth_token"] = token

    if url.get_backend_name() == "libsql":
        rendered = URL.create(
            "sqlite+libsql",
            host=url.host or "",
            query={"secure": "true"},
        ).render_as_string(hide_password=True)
        return rendered, connect_args

    if url.drivername == "sqlite+aiolibsql":
        query = dict(url.query)
        if url.host:
            query.setdefault("secure", "true")
        rendered = url.set(drivername="sqlite+libsql", query=query).render_as_string(
            hide_password=True
        )
        return rendered, connect_args

    return settings.database_url, connect_args


def _ensure_sqlite_parent_dir(database_url: str) -> None:
    """Create the parent directory for file-backed local SQLite databases."""

    url = make_url(database_url)
    if url.drivername != "sqlite+aiosqlite":
        return

    database = url.database
    if not database or database == ":memory:":
        return

    Path(database).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


class _BridgeSession:
    """AsyncSession-shaped wrapper around a sync session (Turso path)."""

    def __init__(self, session: Session) -> None:
        self._session = session

    async def scalar(self, statement: Any, *args: Any, **kwargs: Any) -> Any:
        return await asyncio.to_thread(self._session.scalar, statement, *args, **kwargs)

    async def execute(self, statement: Any, *args: Any, **kwargs: Any) -> Any:
        return await asyncio.to_thread(self._session.execute, statement, *args, **kwargs)

    def add(self, instance: Any) -> None:
        self._session.add(instance)

    async def commit(self) -> None:
        await asyncio.to_thread(self._session.commit)

    async def close(self) -> None:
        await asyncio.to_thread(self._session.close)

    async def __aenter__(self) -> _BridgeSession:
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.close()


class _BridgeConnection:
    """Connection shim exposing async ``run_sync`` over a sync connection."""

    def __init__(self, connection: Any) -> None:
        self._connection = connection

    async def run_sync(self, fn: Any) -> Any:
        return await asyncio.to_thread(fn, self._connection)


class _BridgeBegin(AbstractAsyncContextManager[_BridgeConnection]):
    def __init__(self, begin_cm: Any) -> None:
        self._begin_cm = begin_cm

    async def __aenter__(self) -> _BridgeConnection:
        return _BridgeConnection(self._begin_cm.__enter__())

    async def __aexit__(self, *exc: Any) -> bool | None:
        return self._begin_cm.__exit__(*exc)


class _BridgeEngine:
    """AsyncEngine-shaped wrapper around a sync engine (dispose/begin only)."""

    def __init__(self, engine: Any) -> None:
        self._engine = engine

    def begin(self) -> _BridgeBegin:
        return _BridgeBegin(self._engine.begin())

    async def dispose(self) -> None:
        await asyncio.to_thread(self._engine.dispose)


class _BridgeSessionFactory:
    """Callable producing bridge sessions, mirroring ``async_sessionmaker``."""

    def __init__(self, factory: sessionmaker[Session]) -> None:
        self._factory = factory

    def __call__(self) -> _BridgeSession:
        return _BridgeSession(self._factory())


def create_db(settings: Settings) -> tuple[Any, Any]:
    """Build the engine and session factory for the app.

    Returns ``(AsyncEngine, async_sessionmaker)`` for local SQLite, or the
    sync-bridge equivalents for Turso (see module docstring).
    """

    _ensure_sqlite_parent_dir(settings.database_url)

    if is_libsql_url(settings.database_url):
        from sqlalchemy import create_engine

        sync_url, connect_args = sync_database_engine_config(settings)
        sync_engine = create_engine(
            sync_url,
            echo=settings.sql_echo,
            pool_pre_ping=True,
            connect_args=connect_args,
        )
        sync_factory = sessionmaker(
            sync_engine,
            expire_on_commit=False,
            autoflush=False,
        )
        return _BridgeEngine(sync_engine), _BridgeSessionFactory(sync_factory)

    engine_url, connect_args = database_engine_config(settings)
    engine: AsyncEngine = create_async_engine(
        engine_url,
        echo=settings.sql_echo,
        pool_pre_ping=True,
        connect_args=connect_args,
    )
    session_factory = async_sessionmaker(
        engine,
        expire_on_commit=False,
        autoflush=False,
    )
    return engine, session_factory
