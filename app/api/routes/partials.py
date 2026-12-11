"""HTMX partial endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from app.adapters.swiggy.base import SwiggyClient
from app.api.dependencies import get_swiggy_client

router = APIRouter(prefix="/partials", tags=["partials"])


@router.get("/adapter-status", response_class=HTMLResponse)
async def adapter_status(
    request: Request,
    client: Annotated[SwiggyClient, Depends(get_swiggy_client)],
) -> HTMLResponse:
    """Render the currently active Swiggy adapter summary."""

    templates = request.app.state.templates
    return templates.TemplateResponse(
        request,
        "partials/adapter_status.html",
        {"client": client},
    )
