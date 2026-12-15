"""Shared FastAPI dependencies."""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Annotated, cast

from fastapi import Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.nutrition import LocalIfctSource, NutritionDataSource
from app.adapters.swiggy.base import SwiggyClient
from app.domain import ViewerPreferences
from app.repositories.preferences import PreferencesRepository
from app.services.decision import DecisionService
from app.services.discovery import DiscoveryService
from app.services.nutrition import NutritionService
from app.services.ordering import OrderingService


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Yield a request-scoped async database session."""

    session_factory = request.app.state.sessionmaker
    async with session_factory() as session:
        yield session


def csrf_token_for_request(request: Request) -> str:
    """Return the anti-CSRF token embedded in state-changing forms.

    Derived by HMAC from the app secret. This is a single-user local app with
    no session cookie yet, so the token is not per-session; it still stops a
    blind cross-origin form post, because another origin cannot read the
    token out of our pages (same-origin policy). Revisit with per-session
    tokens when real auth lands in Phase 6.
    """

    secret = request.app.state.settings.secret_key.get_secret_value()
    return hmac.new(secret.encode("utf-8"), b"savor-ordering-csrf", hashlib.sha256).hexdigest()


def require_csrf_token(request: Request, supplied: str | None) -> None:
    """Reject a state-changing form whose token is missing or wrong."""

    if not supplied or not hmac.compare_digest(supplied, csrf_token_for_request(request)):
        raise HTTPException(
            status_code=403,
            detail="Invalid form token. Reload the page and try again.",
        )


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


@lru_cache
def get_nutrition_source() -> NutritionDataSource:
    """Return the process-wide nutrition data source."""

    return LocalIfctSource()


@lru_cache
def get_nutrition_service() -> NutritionService:
    """Return the process-wide nutrition assessment service."""

    return NutritionService(get_nutrition_source())


def get_discovery_service(
    client: Annotated[SwiggyClient, Depends(get_swiggy_client)],
    nutrition: Annotated[NutritionService, Depends(get_nutrition_service)],
) -> DiscoveryService:
    """Return a discovery service backed by the active adapters."""

    return DiscoveryService(client, nutrition)


def get_decision_service(
    client: Annotated[SwiggyClient, Depends(get_swiggy_client)],
    nutrition: Annotated[NutritionService, Depends(get_nutrition_service)],
) -> DecisionService:
    """Return a decision service backed by the active adapters."""

    return DecisionService(client, nutrition)


def get_ordering_service(request: Request) -> OrderingService:
    """Return the process-wide ordering service.

    Checkout previews and placed orders are remembered on this instance so a
    confirmation issued on one request can be honoured (idempotently) on the
    next, within the same app process.
    """

    return cast(OrderingService, request.app.state.ordering_service)
