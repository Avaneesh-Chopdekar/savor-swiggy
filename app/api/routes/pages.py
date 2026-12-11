"""HTML page routes."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

router = APIRouter()

ROADMAP = (
    {
        "phase": "01",
        "title": "Foundation",
        "status": "done",
        "detail": "App shell, config, database, migrations, mock adapter contract, tests.",
    },
    {
        "phase": "02",
        "title": "Mock discovery",
        "status": "done",
        "detail": "Address picker, restaurant search, menus, and budget-aware filters.",
    },
    {
        "phase": "03",
        "title": "Nutrition",
        "status": "next",
        "detail": "IFCT-backed values, estimator, and provenance badges.",
    },
    {
        "phase": "04",
        "title": "Decision engine",
        "status": "planned",
        "detail": "Budget and nutrition-aware ranking and meal plans.",
    },
    {
        "phase": "05",
        "title": "Safe ordering",
        "status": "planned",
        "detail": "Mock cart, explicit confirmation, and idempotent placement.",
    },
    {
        "phase": "06",
        "title": "Live Swiggy",
        "status": "later",
        "detail": "OAuth 2.1 + PKCE and MCP tools behind a configuration switch.",
    },
)


@router.get("/", response_class=HTMLResponse)
async def home(request: Request) -> HTMLResponse:
    templates = request.app.state.templates
    return templates.TemplateResponse(
        request,
        "pages/home.html",
        {
            "page_title": "Savor · Budget-aware meal discovery",
            "active": "home",
            "roadmap": ROADMAP,
        },
    )
