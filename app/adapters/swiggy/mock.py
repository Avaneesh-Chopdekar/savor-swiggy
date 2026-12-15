"""In-memory Swiggy adapter for development and tests.

The mock keeps a tiny amount of cart and order state so the UI can exercise
multi-step flows without contacting Swiggy. It enforces the documented ₹1,000
Food cart cap and supports idempotent order placement.
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from datetime import UTC, datetime

from app.adapters.swiggy.dto import (
    Address,
    Cart,
    CartItemInput,
    CartLine,
    Order,
    OrderTracking,
    OrderTrackingStep,
    RestaurantMenu,
    RestaurantSummary,
)
from app.adapters.swiggy.errors import (
    CartLimitExceededError,
    SwiggyNotFoundError,
    SwiggyValidationError,
)
from app.adapters.swiggy.fixtures import ADDRESSES, MENUS, RESTAURANTS
from app.core.formatting import format_rupees

MAX_CART_PAISE = 100_000  # Swiggy Food's documented ₹1,000 cart cap.
DELIVERY_FEE_PAISE = 2_900
FREE_DELIVERY_THRESHOLD_PAISE = 50_000
TAX_RATE = 0.05


def _utcnow() -> datetime:
    return datetime.now(UTC)


class MockSwiggyClient:
    """A stateful, in-memory implementation of :class:`SwiggyClient`."""

    def __init__(self, latency_ms: int = 60) -> None:
        self._latency_ms = max(latency_ms, 0)
        self._lock = asyncio.Lock()
        self._cart_seq = 0
        self._cart = self._new_empty_cart()
        self._orders_by_key: dict[str, Order] = {}
        self._orders_by_id: dict[str, Order] = {}

    @property
    def mode(self) -> str:
        return "mock"

    @property
    def display_name(self) -> str:
        return "Mock Swiggy (local fixtures)"

    @property
    def is_mock(self) -> bool:
        return True

    @property
    def capabilities(self) -> tuple[str, ...]:
        return (
            "addresses",
            "restaurant search",
            "restaurant menu",
            "cart",
            "order placement",
            "order tracking",
        )

    async def _delay(self) -> None:
        if self._latency_ms:
            await asyncio.sleep(self._latency_ms / 1_000)

    def _new_empty_cart(self) -> Cart:
        self._cart_seq += 1
        return Cart(id=f"mock-cart-{self._cart_seq:03d}", updated_at=_utcnow())

    @staticmethod
    def _find_restaurant(restaurant_id: str) -> RestaurantSummary:
        for restaurant in RESTAURANTS:
            if restaurant.id == restaurant_id:
                return restaurant
        raise SwiggyNotFoundError(f"Restaurant {restaurant_id!r} was not found")

    async def get_addresses(self) -> list[Address]:
        await self._delay()
        return list(ADDRESSES)

    async def search_restaurants(
        self,
        address_id: str,
        query: str | None = None,
        *,
        veg_only: bool = False,
        max_cost_for_two_paise: int | None = None,
    ) -> list[RestaurantSummary]:
        await self._delay()

        if not any(address.id == address_id for address in ADDRESSES):
            raise SwiggyNotFoundError(f"Address {address_id!r} was not found")

        needle = (query or "").strip().lower()
        results: list[RestaurantSummary] = []
        for restaurant in RESTAURANTS:
            if veg_only and not restaurant.veg_only:
                continue
            if (
                max_cost_for_two_paise is not None
                and restaurant.cost_for_two_paise > max_cost_for_two_paise
            ):
                continue
            if needle:
                haystack = " ".join(
                    [restaurant.name, restaurant.area, *restaurant.cuisines]
                ).lower()
                if needle not in haystack:
                    continue
            results.append(restaurant)

        results.sort(key=lambda item: (-(item.rating or 0), item.delivery_time_min or 999))
        return results

    async def get_restaurant_menu(self, restaurant_id: str) -> RestaurantMenu:
        await self._delay()
        menu = MENUS.get(restaurant_id)
        if menu is None:
            raise SwiggyNotFoundError(f"Restaurant {restaurant_id!r} was not found")
        return menu.model_copy(deep=True)

    async def get_cart(self) -> Cart:
        await self._delay()
        async with self._lock:
            return self._cart.model_copy(deep=True)

    async def update_food_cart(
        self,
        restaurant_id: str,
        items: Sequence[CartItemInput],
    ) -> Cart:
        await self._delay()
        async with self._lock:
            restaurant = self._find_restaurant(restaurant_id)
            menu = MENUS.get(restaurant_id)
            if menu is None:
                raise SwiggyNotFoundError(f"Menu for {restaurant_id!r} was not found")
            if not items:
                raise SwiggyValidationError("Cart cannot be empty; use flush_cart instead")

            menu_items = {item.id: item for section in menu.sections for item in section.items}

            quantities: dict[str, int] = {}
            for requested in items:
                item = menu_items.get(requested.menu_item_id)
                if item is None:
                    raise SwiggyNotFoundError(f"Menu item {requested.menu_item_id!r} was not found")
                if not item.available:
                    raise SwiggyValidationError(f"{item.name!r} is unavailable")
                quantities[item.id] = quantities.get(item.id, 0) + requested.quantity

            if any(quantity > 20 for quantity in quantities.values()):
                raise SwiggyValidationError("Max 20 per item in a cart")

            lines = [
                CartLine(
                    menu_item_id=menu_items[item_id].id,
                    name=menu_items[item_id].name,
                    quantity=quantity,
                    unit_price_paise=menu_items[item_id].price_paise,
                )
                for item_id, quantity in quantities.items()
            ]
            item_total = sum(line.line_total_paise for line in lines)
            delivery_fee = 0 if item_total >= FREE_DELIVERY_THRESHOLD_PAISE else DELIVERY_FEE_PAISE
            taxes = round(item_total * TAX_RATE)
            total = item_total + delivery_fee + taxes

            if total > MAX_CART_PAISE:
                raise CartLimitExceededError(
                    f"Cart total {format_rupees(total)} exceeds the "
                    f"{format_rupees(MAX_CART_PAISE)} Swiggy cart cap"
                )

            self._cart = Cart(
                id=self._cart.id,
                restaurant_id=restaurant.id,
                restaurant_name=restaurant.name,
                lines=lines,
                item_total_paise=item_total,
                delivery_fee_paise=delivery_fee,
                taxes_paise=taxes,
                total_paise=total,
                updated_at=_utcnow(),
            )
            return self._cart.model_copy(deep=True)

    async def flush_cart(self) -> None:
        await self._delay()
        async with self._lock:
            self._cart = self._new_empty_cart()

    async def place_food_order(self, cart_id: str, idempotency_key: str) -> Order:
        await self._delay()
        async with self._lock:
            if not idempotency_key.strip():
                raise SwiggyValidationError("An idempotency key is required")
            existing = self._orders_by_key.get(idempotency_key)
            if existing is not None:
                if existing.cart_id != cart_id:
                    raise SwiggyValidationError(
                        "Idempotency key was already used for a different cart"
                    )
                return existing.model_copy(deep=True)

            if self._cart.id != cart_id:
                raise SwiggyValidationError("Cart changed since it was previewed; refresh the cart")
            if self._cart.is_empty:
                raise SwiggyValidationError("Cannot place an order with an empty cart")
            if self._cart.total_paise > MAX_CART_PAISE:
                raise CartLimitExceededError("Cart total exceeds the Swiggy cart cap")

            order = Order(
                id=f"mock-order-{len(self._orders_by_id) + 1:04d}",
                cart_id=self._cart.id,
                restaurant_name=self._cart.restaurant_name or "Mock restaurant",
                status="confirmed",
                total_paise=self._cart.total_paise,
                eta_minutes=32,
                payment_method="COD",
                placed_at=_utcnow(),
            )
            self._orders_by_key[idempotency_key] = order
            self._orders_by_id[order.id] = order
            self._cart = self._new_empty_cart()
            return order.model_copy(deep=True)

    async def track_order(self, order_id: str) -> OrderTracking:
        await self._delay()
        order = self._orders_by_id.get(order_id)
        if order is None:
            raise SwiggyNotFoundError(f"Order {order_id!r} was not found")

        return OrderTracking(
            order_id=order.id,
            status=order.status,
            steps=[
                OrderTrackingStep(label="Order confirmed", state="done"),
                OrderTrackingStep(label="Restaurant preparing", state="current"),
                OrderTrackingStep(label="Out for delivery", state="pending"),
                OrderTrackingStep(label="Delivered", state="pending"),
            ],
            updated_at=_utcnow(),
        )
