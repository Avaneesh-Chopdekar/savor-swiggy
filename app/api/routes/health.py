"""Health and readiness endpoint."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app import __version__
from app.api.dependencies import get_session
from app.api.schemas import HealthResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["system"])


@router.get("/healthz", response_model=HealthResponse)
async def healthz(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> HealthResponse:
    """Return a small machine-readable health snapshot."""

    database_status: str = "ok"
    try:
        await session.execute(text("SELECT 1"))
    except Exception:  # pragma: no cover - only hit when the DB is broken
        logger.exception("Database health check failed")
        database_status = "error"

    settings = request.app.state.settings
    return HealthResponse(
        status="ok" if database_status == "ok" else "degraded",
        app=settings.app_name,
        version=__version__,
        environment=settings.app_env,
        swiggy_mode=settings.swiggy_mode,
        database=database_status,
    )
