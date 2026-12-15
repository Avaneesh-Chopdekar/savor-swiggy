"""Address-aware restaurant discovery pages and HTMX partials."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, cast

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse

from app.adapters.swiggy.errors import SwiggyNotFoundError
from app.api.dependencies import (
    csrf_token_for_request,
    get_discovery_service,
    get_viewer_preferences,
)
from app.core.formatting import format_rupees
from app.domain import ViewerPreferences
from app.services.discovery import (
    DIET_CHOICES,
    SORT_ORDERS,
    DiscoveryResult,
    DiscoveryService,
    SortOrder,
)

router = APIRouter(tags=["discovery"])

ADDRESS_COOKIE = "savor_address_id"
ADDRESS_COOKIE_MAX_AGE = 60 * 60 * 24 * 30
BUDGET_PRESETS_PAISE = (15_000, 20_000, 50_000)


@dataclass(frozen=True, slots=True)
class DiscoverFilters:
    """Normalized query-string filters for discovery."""

    address_id: str | None
    query: str
    diet: str
    budget: str
    sort: SortOrder


def _resolve_max_cost(raw_budget: str, meal_budget_paise: int) -> int | None:
    if raw_budget == "any":
        return None
    if raw_budget == "mine":
        return meal_budget_paise
    try:
        value = int(raw_budget)
    except ValueError:
        return meal_budget_paise
    return value if value > 0 else None


def _budget_options(meal_budget_paise: int) -> list[dict[str, str]]:
    options = [
        {
            "value": "mine",
            "label": f"My budget ({format_rupees(meal_budget_paise)})",
        }
    ]
    for preset in BUDGET_PRESETS_PAISE:
        if preset == meal_budget_paise:
            continue
        options.append({"value": str(preset), "label": f"Under {format_rupees(preset)}"})
    options.append({"value": "any", "label": "Any budget"})
    return options


def discover_filters(
    viewer: Annotated[ViewerPreferences, Depends(get_viewer_preferences)],
    address: Annotated[str | None, Query(max_length=80)] = None,
    q: Annotated[str, Query(max_length=100)] = "",
    diet: Annotated[str | None, Query()] = None,
    budget: Annotated[str | None, Query()] = None,
    sort: Annotated[str | None, Query()] = None,
) -> DiscoverFilters:
    """Normalize and validate discovery query parameters."""

    resolved_diet = (
        diet if diet in DIET_CHOICES else ("veg" if viewer.prefers_vegetarian else "any")
    )
    resolved_sort = sort if sort in SORT_ORDERS else "rating"
    return DiscoverFilters(
        address_id=address or None,
        query=" ".join(q.split()),
        diet=resolved_diet,
        budget=budget or "mine",
        sort=cast(SortOrder, resolved_sort),
    )


def _render(
    request: Request,
    template_name: str,
    context: dict[str, object],
) -> HTMLResponse:
    templates = request.app.state.templates
    return templates.TemplateResponse(request, template_name, context)


def remember_address(
    request: Request,
    response: Response,
    address_id: str,
) -> None:
    settings = request.app.state.settings
    response.set_cookie(
        ADDRESS_COOKIE,
        address_id,
        max_age=ADDRESS_COOKIE_MAX_AGE,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.app_env == "prod",
    )


async def _discover(
    request: Request,
    filters: DiscoverFilters,
    viewer: ViewerPreferences,
    service: DiscoveryService,
) -> DiscoveryResult:
    requested_address = filters.address_id or request.cookies.get(ADDRESS_COOKIE)
    return await service.discover(
        address_id=requested_address,
        query=filters.query,
        veg_only=filters.diet == "veg",
        max_cost_for_one_paise=_resolve_max_cost(filters.budget, viewer.meal_budget_paise),
        sort=filters.sort,
        meal_budget_paise=viewer.meal_budget_paise,
    )


def _page_context(
    result: DiscoveryResult,
    viewer: ViewerPreferences,
) -> dict[str, object]:
    return {
        "page_title": "Discover · Savor",
        "active": "discover",
        "result": result,
        "viewer": viewer,
        "budget_options": _budget_options(result.meal_budget_paise),
    }


@router.get("/discover", response_class=HTMLResponse)
async def discover_page(
    request: Request,
    filters: Annotated[DiscoverFilters, Depends(discover_filters)],
    viewer: Annotated[ViewerPreferences, Depends(get_viewer_preferences)],
    service: Annotated[DiscoveryService, Depends(get_discovery_service)],
) -> HTMLResponse:
    """Render the full discovery page."""

    result = await _discover(request, filters, viewer, service)
    response = _render(request, "pages/discover.html", _page_context(result, viewer))
    remember_address(request, response, result.address.id)
    return response


@router.get("/discover/results", response_class=HTMLResponse)
async def discover_results(
    request: Request,
    filters: Annotated[DiscoverFilters, Depends(discover_filters)],
    viewer: Annotated[ViewerPreferences, Depends(get_viewer_preferences)],
    service: Annotated[DiscoveryService, Depends(get_discovery_service)],
) -> HTMLResponse:
    """Render just the restaurant results for HTMX swaps."""

    result = await _discover(request, filters, viewer, service)
    response = _render(
        request,
        "partials/restaurant_results.html",
        {"result": result},
    )
    remember_address(request, response, result.address.id)
    return response


@router.get("/restaurants/{restaurant_id}", response_class=HTMLResponse)
async def restaurant_menu(
    request: Request,
    restaurant_id: str,
    viewer: Annotated[ViewerPreferences, Depends(get_viewer_preferences)],
    service: Annotated[DiscoveryService, Depends(get_discovery_service)],
) -> HTMLResponse:
    """Render one restaurant's menu with budget annotations."""

    try:
        menu = await service.get_menu(
            restaurant_id,
            meal_budget_paise=viewer.meal_budget_paise,
        )
    except SwiggyNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Restaurant not found") from exc

    return _render(
        request,
        "pages/restaurant_menu.html",
        {
            "page_title": f"{menu.restaurant.name} · Savor",
            "active": "discover",
            "menu": menu,
            "viewer": viewer,
            "csrf_token": csrf_token_for_request(request),
        },
    )
