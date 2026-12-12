"""HTML page routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from app.adapters.swiggy.dto import MenuItem
from app.api.dependencies import get_nutrition_service
from app.services.nutrition import NutritionService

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
        "status": "done",
        "detail": "Recipe-based estimates, provenance labels, and confidence ranges.",
    },
    {
        "phase": "04",
        "title": "Decision engine",
        "status": "done",
        "detail": "Budget- and goal-aware plate scores plus a multi-restaurant day plan.",
    },
    {
        "phase": "05",
        "title": "Safe ordering",
        "status": "done",
        "detail": "Mock cart, explicit confirmation gate, and idempotent placement.",
    },
    {
        "phase": "06",
        "title": "Live Swiggy",
        "status": "in progress",
        "detail": "OAuth 2.1 + PKCE and MCP tools behind a configuration switch. "
        "Stage A0 payload mapping is done; staging access is pending.",
    },
)


def _example_item(name: str, category: str) -> MenuItem:
    return MenuItem(
        id="example_item",
        restaurant_id="example_restaurant",
        name=name,
        category=category,
        price_paise=20_000,
        veg=True,
    )


def _nutrition_examples(service: NutritionService) -> list[dict[str, object]]:
    """Build one recipe-based and one heuristic example for the method page."""

    return [
        {
            "title": "Masala Dosa",
            "caption": "Matched to a weighed recipe template",
            "assessment": service.assess_item(_example_item("Masala Dosa", "Dosas")),
        },
        {
            "title": "Chef's Seasonal Platter",
            "caption": "No recipe match, so a coarse heuristic is used",
            "assessment": service.assess_item(
                _example_item("Chef's Seasonal Platter", "Chef specials")
            ),
        },
    ]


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


@router.get("/nutrition", response_class=HTMLResponse)
async def nutrition_methodology(
    request: Request,
    service: Annotated[NutritionService, Depends(get_nutrition_service)],
) -> HTMLResponse:
    """Explain how nutrition estimates and provenance labels are produced."""

    templates = request.app.state.templates
    return templates.TemplateResponse(
        request,
        "pages/nutrition.html",
        {
            "page_title": "Nutrition method · Savor",
            "active": "nutrition",
            "source": service.source_info,
            "examples": _nutrition_examples(service),
        },
    )
