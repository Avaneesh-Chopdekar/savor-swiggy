"""The Swiggy client contract implemented by mock and live adapters."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from app.adapters.swiggy.dto import (
    Address,
    Cart,
    CartItemInput,
    Order,
    OrderTracking,
    RestaurantMenu,
    RestaurantSummary,
)


@runtime_checkable
class SwiggyClient(Protocol):
    """Operations Savor needs from a Swiggy backend.

    The mock adapter and the future live MCP adapter implement the same
    contract, so services never care which one is active.
    """

    @property
    def mode(self) -> str:
        """``mock`` or ``live``."""

    @property
    def display_name(self) -> str:
        """Human-readable adapter name for the status UI."""

    @property
    def is_mock(self) -> bool:
        """Whether responses are locally generated fixtures."""

    @property
    def capabilities(self) -> tuple[str, ...]:
        """Tool surface exposed by this adapter."""

    async def get_addresses(self) -> list[Address]: ...

    async def search_restaurants(
        self,
        address_id: str,
        query: str | None = None,
        *,
        veg_only: bool = False,
        max_cost_for_two_paise: int | None = None,
    ) -> list[RestaurantSummary]: ...

    async def get_restaurant_menu(self, restaurant_id: str) -> RestaurantMenu: ...

    async def get_cart(self) -> Cart: ...

    async def update_food_cart(
        self,
        restaurant_id: str,
        items: Sequence[CartItemInput],
    ) -> Cart: ...

    async def flush_cart(self) -> None: ...

    async def place_food_order(self, cart_id: str, idempotency_key: str) -> Order: ...

    async def track_order(self, order_id: str) -> OrderTracking: ...
