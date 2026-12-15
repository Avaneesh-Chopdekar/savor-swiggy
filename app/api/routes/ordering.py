"""Mock cart, confirmation, and order-tracking pages.

Safety model: nothing is ordered from a menu click. Items land in the cart,
the cart page issues a server-side checkout preview (idempotency key + cart
fingerprint), and only an explicit checkbox confirmation from that reviewed
preview can place the mock order. Re-submitting the same preview returns the
same order instead of duplicating it.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse

from app.adapters.swiggy.errors import SwiggyNotFoundError, SwiggyValidationError
from app.api.dependencies import (
    csrf_token_for_request,
    get_ordering_service,
    get_viewer_preferences,
    require_csrf_token,
)
from app.api.routes.discovery import ADDRESS_COOKIE
from app.domain import ViewerPreferences
from app.services.ordering import (
    CartConflictError,
    OrderingError,
    OrderingService,
    StaleCheckoutError,
)

router = APIRouter(tags=["ordering"])

CONFIRMED_VALUES = {"yes", "on", "true", "1"}


def _render(
    request: Request,
    template_name: str,
    context: dict[str, object],
    *,
    status_code: int = 200,
) -> HTMLResponse:
    templates = request.app.state.templates
    return templates.TemplateResponse(
        request,
        template_name,
        context,
        status_code=status_code,
    )


async def _render_cart(
    request: Request,
    service: OrderingService,
    viewer: ViewerPreferences,
    *,
    error: str | None = None,
    status_code: int = 200,
) -> HTMLResponse:
    cart_view = await service.get_cart_view(
        address_id=request.cookies.get(ADDRESS_COOKIE),
        meal_budget_paise=viewer.meal_budget_paise,
    )
    preview = service.create_preview(cart_view.cart) if not cart_view.cart.is_empty else None
    return _render(
        request,
        "pages/cart.html",
        {
            "page_title": "Cart · Savor",
            "active": "cart",
            "cart_view": cart_view,
            "preview": preview,
            "csrf_token": csrf_token_for_request(request),
            "error": error,
            "viewer": viewer,
        },
        status_code=status_code,
    )


def _error_status(exc: Exception) -> int:
    if isinstance(exc, (CartConflictError, StaleCheckoutError)):
        return 409
    return 400


@router.get("/cart", response_class=HTMLResponse)
async def cart_page(
    request: Request,
    viewer: Annotated[ViewerPreferences, Depends(get_viewer_preferences)],
    service: Annotated[OrderingService, Depends(get_ordering_service)],
) -> HTMLResponse:
    """Render the mock cart with totals, nutrition, and the confirmation gate."""

    return await _render_cart(request, service, viewer)


@router.post("/cart/items")
async def add_cart_item(
    request: Request,
    viewer: Annotated[ViewerPreferences, Depends(get_viewer_preferences)],
    service: Annotated[OrderingService, Depends(get_ordering_service)],
    csrf_token: Annotated[str, Form(max_length=128)],
    restaurant_id: Annotated[str, Form(max_length=80)],
    menu_item_id: Annotated[str, Form(max_length=80)],
    quantity: Annotated[int, Form(ge=1, le=20)] = 1,
) -> Response:
    """Add one menu item to the cart, then review it on the cart page."""

    require_csrf_token(request, csrf_token)
    try:
        await service.add_item(restaurant_id, menu_item_id, quantity)
    except SwiggyNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Restaurant not found") from exc
    except (OrderingError, SwiggyValidationError) as exc:
        return await _render_cart(
            request,
            service,
            viewer,
            error=str(exc),
            status_code=_error_status(exc),
        )
    return RedirectResponse("/cart", status_code=303)


@router.post("/cart/update")
async def update_cart(
    request: Request,
    viewer: Annotated[ViewerPreferences, Depends(get_viewer_preferences)],
    service: Annotated[OrderingService, Depends(get_ordering_service)],
    csrf_token: Annotated[str, Form(max_length=128)],
    restaurant_id: Annotated[str, Form(max_length=80)],
    menu_item_id: Annotated[list[str], Form()],
    quantity: Annotated[list[int], Form()],
) -> Response:
    """Apply edited quantities; zero-quantity lines are removed."""

    require_csrf_token(request, csrf_token)
    if len(menu_item_id) != len(quantity):
        return await _render_cart(
            request,
            service,
            viewer,
            error="Quantities could not be read. Review the cart and try again.",
            status_code=400,
        )
    try:
        await service.update_quantities(
            restaurant_id,
            dict(zip(menu_item_id, quantity, strict=False)),
        )
    except (OrderingError, SwiggyValidationError) as exc:
        return await _render_cart(
            request,
            service,
            viewer,
            error=str(exc),
            status_code=_error_status(exc),
        )
    except SwiggyNotFoundError as exc:
        return await _render_cart(
            request,
            service,
            viewer,
            error=f"{exc} Review the cart and try again.",
            status_code=400,
        )
    return RedirectResponse("/cart", status_code=303)


@router.post("/cart/clear")
async def clear_cart(
    request: Request,
    service: Annotated[OrderingService, Depends(get_ordering_service)],
    csrf_token: Annotated[str, Form(max_length=128)],
) -> RedirectResponse:
    """Empty the mock cart."""

    require_csrf_token(request, csrf_token)
    await service.clear_cart()
    return RedirectResponse("/cart", status_code=303)


@router.post("/cart/place")
async def place_cart_order(
    request: Request,
    viewer: Annotated[ViewerPreferences, Depends(get_viewer_preferences)],
    service: Annotated[OrderingService, Depends(get_ordering_service)],
    csrf_token: Annotated[str, Form(max_length=128)],
    cart_id: Annotated[str, Form(max_length=120)],
    fingerprint: Annotated[str, Form(max_length=128)],
    idempotency_key: Annotated[str, Form(max_length=128)],
    confirm: Annotated[str | None, Form()] = None,
) -> Response:
    """Place the mock order for a reviewed cart, gated by the confirmation box."""

    require_csrf_token(request, csrf_token)
    confirmed = (confirm or "").strip().casefold() in CONFIRMED_VALUES
    try:
        order = await service.place_order(
            idempotency_key=idempotency_key,
            cart_id=cart_id,
            fingerprint=fingerprint,
            confirmed=confirmed,
        )
    except (OrderingError, SwiggyValidationError) as exc:
        return await _render_cart(
            request,
            service,
            viewer,
            error=str(exc),
            status_code=_error_status(exc),
        )
    return RedirectResponse(f"/orders/{order.id}", status_code=303)


@router.get("/orders/{order_id}", response_class=HTMLResponse)
async def order_tracking(
    request: Request,
    order_id: str,
    viewer: Annotated[ViewerPreferences, Depends(get_viewer_preferences)],
    service: Annotated[OrderingService, Depends(get_ordering_service)],
) -> HTMLResponse:
    """Render the mock order confirmation and tracking timeline."""

    try:
        view = await service.get_tracking(
            order_id,
            address_id=request.cookies.get(ADDRESS_COOKIE),
        )
    except SwiggyNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Order not found") from exc

    return _render(
        request,
        "pages/order_tracking.html",
        {
            "page_title": f"Order {order_id} · Savor",
            "active": "cart",
            "order": view.order,
            "tracking": view.tracking,
            "address": view.address,
            "viewer": viewer,
        },
    )
