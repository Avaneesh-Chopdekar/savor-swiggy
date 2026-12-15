"""Alembic environment, wired to the Savor settings and async engine."""

from __future__ import annotations

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from app.config import get_settings
from app.db import models  # noqa: F401  (registers models on Base.metadata)
from app.db.base import Base
from app.db.session import (
    database_engine_config,
    is_libsql_url,
    sync_database_engine_config,
)

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = get_settings()
_is_turso = is_libsql_url(settings.database_url)
if _is_turso:
    # Turso migrations run through the sync libsql dialect (see app/db/session.py).
    _db_url, _db_connect_args = sync_database_engine_config(settings)
else:
    _db_url, _db_connect_args = database_engine_config(settings)
# Escape percent signs because ConfigParser interpolates them.
config.set_main_option("sqlalchemy.url", _db_url.replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in ``--sql`` mode without a DBAPI connection."""

    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=True,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Create an async engine and run migrations through a sync adapter."""

    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args=_db_connect_args,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_sync_turso_migrations() -> None:
    """Run migrations through a sync libsql engine (Turso path)."""

    from sqlalchemy import create_engine

    engine = create_engine(_db_url, connect_args=_db_connect_args)
    try:
        with engine.begin() as connection:
            do_run_migrations(connection)
    finally:
        engine.dispose()


def run_migrations_online() -> None:
    if _is_turso:
        run_sync_turso_migrations()
    else:
        asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
