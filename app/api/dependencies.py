"""Shared FastAPI dependencies."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated, cast

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.swiggy.base import SwiggyClient
from app.domain import ViewerPreferences
from app.repositories.preferences import PreferencesRepository
from app.services.discovery import DiscoveryService


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Yield a request-scoped async database session."""

    session_factory = request.app.state.sessionmaker
    async with session_factory() as session:
        yield session


def get_swiggy_client(request: Request) -> SwiggyClient:
    """Return the active Swiggy adapter."""

    return cast(SwiggyClient, request.app.state.swiggy_client)


async def get_preferences_repository(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PreferencesRepository:
    """Return a repository bound to the request's database session."""

    return PreferencesRepository(session)


async def get_viewer_preferences(
    repository: Annotated[PreferencesRepository, Depends(get_preferences_repository)],
) -> ViewerPreferences:
    """Return the budget and diet defaults for the local viewer."""

    return await repository.get_viewer_preferences()


def get_discovery_service(
    client: Annotated[SwiggyClient, Depends(get_swiggy_client)],
) -> DiscoveryService:
    """Return a discovery service backed by the active adapter."""

    return DiscoveryService(client)
