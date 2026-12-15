"""Decision-engine page: ranked plates and a budget-aware day plan."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse

from app.api.dependencies import (
    csrf_token_for_request,
    get_decision_service,
    get_viewer_preferences,
)
from app.api.routes.discovery import ADDRESS_COOKIE, remember_address
from app.domain import MealGoal, ViewerPreferences
from app.services.decision import DecisionService

router = APIRouter(tags=["decision"])

GOAL_PRESETS = (
    {"label": "Balanced", "calories": 2_000, "protein": 60},
    {"label": "High protein", "calories": 2_000, "protein": 140},
    {"label": "Light day", "calories": 1_600, "protein": 70},
)


@router.get("/decide", response_class=HTMLResponse)
async def decide_page(
    request: Request,
    viewer: Annotated[ViewerPreferences, Depends(get_viewer_preferences)],
    service: Annotated[DecisionService, Depends(get_decision_service)],
    address: Annotated[str | None, Query(max_length=80)] = None,
    calories: Annotated[int | None, Query(ge=800, le=5_000)] = None,
    protein: Annotated[int | None, Query(ge=20, le=300)] = None,
    budget: Annotated[int | None, Query(ge=10, le=5_000)] = None,
) -> HTMLResponse:
    """Score the mock catalog and render a plan for the viewer's goals."""

    daily_calories = calories or viewer.daily_calorie_target
    daily_protein = protein or viewer.protein_target_g
    meal_budget_paise = budget * 100 if budget is not None else viewer.meal_budget_paise

    result = await service.build(
        viewer=viewer,
        address_id=address or request.cookies.get(ADDRESS_COOKIE),
        goal=MealGoal.from_daily(daily_calories, daily_protein),
        meal_budget_paise=meal_budget_paise,
        daily_calorie_target=daily_calories,
        daily_protein_target=daily_protein,
    )

    templates = request.app.state.templates
    response = templates.TemplateResponse(
        request,
        "pages/decide.html",
        {
            "page_title": "Day plan · Savor",
            "active": "decide",
            "result": result,
            "viewer": viewer,
            "presets": GOAL_PRESETS,
            "csrf_token": csrf_token_for_request(request),
            "selected_budget_rupees": round(result.meal_budget_paise / 100),
        },
    )
    remember_address(request, response, result.address.id)
    return response
