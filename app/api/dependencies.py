"""Shared FastAPI dependencies."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import cast

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.swiggy.base import SwiggyClient


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Yield a request-scoped async database session."""

    session_factory = request.app.state.sessionmaker
    async with session_factory() as session:
        yield session


def get_swiggy_client(request: Request) -> SwiggyClient:
    """Return the active Swiggy adapter."""

    return cast(SwiggyClient, request.app.state.swiggy_client)
