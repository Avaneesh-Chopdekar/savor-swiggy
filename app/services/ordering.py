"""Safe mock ordering: cart review, explicit confirmation, idempotent placement.

The Swiggy adapter owns cart/order state and the ₹1,000 cart cap. This service
adds the Savor safety rules on top of that contract:

* a cart holds items from one restaurant only (clear it to switch),
* placing an order requires an explicit confirmation flag from the UI,
* placement is bound to a short-lived *checkout preview* — a server-issued
  idempotency key plus a fingerprint of the exact cart that was reviewed, and
* retrying a confirmed placement with the same preview returns the same order
  instead of creating a duplicate.

Everything here is mock-only in this phase: the active adapter is local, so a
"placed" order never contacts Swiggy, charges anyone, or delivers food. The
preview/order registries are process-local, matching the in-memory mock
adapter; a live adapter would persist them server-side instead.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass

from app.adapters.swiggy.base import SwiggyClient
from app.adapters.swiggy.dto import (
    Address,
    Cart,
    CartItemInput,
    MenuItem,
    Order,
    OrderTracking,
)
from app.adapters.swiggy.errors import SwiggyNotFoundError
from app.domain import DEFAULT_MEAL_BUDGET_PAISE, NutritionAssessment, NutritionFacts
from app.services.addressing import load_addresses, pick_address
from app.services.nutrition import NutritionService

MAX_QUANTITY_PER_LINE = 20


class OrderingError(Exception):
    """Base class for user-correctable ordering problems."""


class CartConflictError(OrderingError):
    """The cart already contains items from a different restaurant."""


class EmptyCartError(OrderingError):
    """An action that needs items was attempted on an empty cart."""


class InvalidQuantityError(OrderingError):
    """A requested quantity is outside the supported range."""


class ConfirmationRequiredError(OrderingError):
    """Order placement was attempted without explicit confirmation."""


class StaleCheckoutError(OrderingError):
    """The reviewed cart changed, or the checkout preview is unknown/expired."""


@dataclass(frozen=True, slots=True)
class CartLineView:
    """One cart line annotated with its menu item and nutrition estimate."""

    line_menu_item_id: str
    name: str
    quantity: int
    unit_price_paise: int
    item: MenuItem | None
    nutrition: NutritionAssessment | None

    @property
    def line_total_paise(self) -> int:
        return self.quantity * self.unit_price_paise


@dataclass(frozen=True, slots=True)
class CartView:
    """Everything the cart/review page needs to render."""

    cart: Cart
    lines: list[CartLineView]
    address: Address
    meal_budget_paise: int
    total_nutrition: NutritionFacts

    @property
    def item_count(self) -> int:
        return sum(line.quantity for line in self.lines)

    @property
    def within_meal_budget(self) -> bool:
        return self.cart.total_paise <= self.meal_budget_paise

    @property
    def over_budget_paise(self) -> int:
        return max(self.cart.total_paise - self.meal_budget_paise, 0)


@dataclass(frozen=True, slots=True)
class CheckoutPreview:
    """A server-issued, single-use confirmation token for one cart state."""

    idempotency_key: str
    cart_id: str
    fingerprint: str


@dataclass(frozen=True, slots=True)
class OrderTrackingView:
    """A placed order (when known) plus its tracking steps and address."""

    order: Order | None
    tracking: OrderTracking
    address: Address


class OrderingService:
    """Cart mutations and confirmation-gated mock order placement."""

    def __init__(self, client: SwiggyClient, nutrition: NutritionService) -> None:
        self._client = client
        self._nutrition = nutrition
        self._previews: dict[str, CheckoutPreview] = {}
        self._orders_by_key: dict[str, Order] = {}
        self._orders_by_id: dict[str, Order] = {}

    async def get_cart_view(
        self,
        *,
        address_id: str | None = None,
        meal_budget_paise: int = DEFAULT_MEAL_BUDGET_PAISE,
    ) -> CartView:
        """Return the cart annotated with menu items, nutrition, and budget fit."""

        cart = await self._client.get_cart()
        addresses = await load_addresses(self._client)
        address = pick_address(addresses, address_id)

        items_by_id: dict[str, MenuItem] = {}
        if cart.restaurant_id:
            try:
                menu = await self._client.get_restaurant_menu(cart.restaurant_id)
            except SwiggyNotFoundError:
                menu = None
            if menu is not None:
                items_by_id = {item.id: item for section in menu.sections for item in section.items}

        lines: list[CartLineView] = []
        total_nutrition = NutritionFacts()
        for line in cart.lines:
            item = items_by_id.get(line.menu_item_id)
            nutrition = self._nutrition.assess_item(item) if item is not None else None
            if nutrition is not None:
                total_nutrition = total_nutrition + nutrition.facts.scaled(line.quantity)
            lines.append(
                CartLineView(
                    line_menu_item_id=line.menu_item_id,
                    name=line.name,
                    quantity=line.quantity,
                    unit_price_paise=line.unit_price_paise,
                    item=item,
                    nutrition=nutrition,
                )
            )

        return CartView(
            cart=cart,
            lines=lines,
            address=address,
            meal_budget_paise=meal_budget_paise,
            total_nutrition=_rounded(total_nutrition),
        )

    async def add_item(
        self,
        restaurant_id: str,
        menu_item_id: str,
        quantity: int,
    ) -> Cart:
        """Add an item, merging with any existing line for it.

        Raises :class:`CartConflictError` when the cart already holds items
        from another restaurant; the caller must clear the cart first.
        """

        _validate_quantity(quantity)
        cart = await self._client.get_cart()
        if not cart.is_empty and cart.restaurant_id not in (None, restaurant_id):
            current = cart.restaurant_name or "another restaurant"
            raise CartConflictError(
                f"Your cart already has items from {current}. "
                "Clear the cart before ordering from a different restaurant."
            )

        quantities = {line.menu_item_id: line.quantity for line in cart.lines}
        merged = quantities.get(menu_item_id, 0) + quantity
        if merged > MAX_QUANTITY_PER_LINE:
            raise InvalidQuantityError(f"Max {MAX_QUANTITY_PER_LINE} per item in a mock cart.")
        quantities[menu_item_id] = merged

        return await self._client.update_food_cart(
            restaurant_id,
            [
                CartItemInput(menu_item_id=item_id, quantity=qty)
                for item_id, qty in quantities.items()
            ],
        )

    async def update_quantities(
        self,
        restaurant_id: str,
        quantities: dict[str, int],
    ) -> Cart:
        """Replace line quantities; zero-quantity lines are removed."""

        cart = await self._client.get_cart()
        if cart.is_empty:
            raise EmptyCartError("Your cart is empty; add something before editing it.")
        if cart.restaurant_id != restaurant_id:
            raise CartConflictError(
                "This cart belongs to a different restaurant. Review the cart again."
            )
        current_ids = {line.menu_item_id for line in cart.lines}
        if set(quantities) - current_ids:
            raise StaleCheckoutError(
                "Your cart changed since it was viewed. Review the cart again."
            )

        cleaned: dict[str, int] = {}
        for menu_item_id, quantity in quantities.items():
            if quantity < 0 or quantity > MAX_QUANTITY_PER_LINE:
                raise InvalidQuantityError(
                    f"Quantity for each item must be between 0 and {MAX_QUANTITY_PER_LINE}."
                )
            if quantity > 0:
                cleaned[menu_item_id] = quantity

        if not cleaned:
            await self._client.flush_cart()
            return await self._client.get_cart()

        return await self._client.update_food_cart(
            restaurant_id,
            [CartItemInput(menu_item_id=item_id, quantity=qty) for item_id, qty in cleaned.items()],
        )

    async def clear_cart(self) -> None:
        """Empty the cart via the adapter."""

        await self._client.flush_cart()

    def create_preview(self, cart: Cart) -> CheckoutPreview:
        """Issue a confirmation preview bound to this exact cart contents."""

        if cart.is_empty:
            raise EmptyCartError("Your cart is empty; nothing to confirm yet.")

        # Only the freshest preview per cart stays valid, so a stale tab or
        # back-button form cannot place an order for an older cart state.
        for key, existing in list(self._previews.items()):
            if existing.cart_id == cart.id and key not in self._orders_by_key:
                del self._previews[key]

        preview = CheckoutPreview(
            idempotency_key=uuid.uuid4().hex,
            cart_id=cart.id,
            fingerprint=_cart_fingerprint(cart),
        )
        self._previews[preview.idempotency_key] = preview
        return preview

    async def place_order(
        self,
        *,
        idempotency_key: str,
        cart_id: str,
        fingerprint: str,
        confirmed: bool,
    ) -> Order:
        """Place a mock order for a previously reviewed cart.

        Retrying with the same preview returns the original order, even
        though the cart has already been cleared by the first placement.
        """

        key = idempotency_key.strip()
        if not key:
            raise StaleCheckoutError(
                "This confirmation is stale. Review your cart again before ordering."
            )
        if not confirmed:
            raise ConfirmationRequiredError("Tick the confirmation box to place this mock order.")

        preview = self._previews.get(key)
        if preview is None:
            raise StaleCheckoutError(
                "This confirmation is stale. Review your cart again before ordering."
            )
        if preview.cart_id != cart_id.strip() or preview.fingerprint != fingerprint.strip():
            raise StaleCheckoutError(
                "Your cart changed since it was reviewed. Review it again before ordering."
            )

        existing = self._orders_by_key.get(key)
        if existing is not None:
            return existing

        cart = await self._client.get_cart()
        if cart.is_empty:
            raise EmptyCartError("Your cart is empty; nothing to order.")
        if cart.id != preview.cart_id or _cart_fingerprint(cart) != preview.fingerprint:
            raise StaleCheckoutError(
                "Your cart changed since it was reviewed. Review it again before ordering."
            )

        order = await self._client.place_food_order(cart.id, key)
        self._orders_by_key[key] = order
        self._orders_by_id[order.id] = order
        return order

    async def get_tracking(
        self,
        order_id: str,
        *,
        address_id: str | None = None,
    ) -> OrderTrackingView:
        """Return tracking steps for a placed mock order."""

        tracking = await self._client.track_order(order_id)
        addresses = await load_addresses(self._client)
        return OrderTrackingView(
            order=self._orders_by_id.get(order_id),
            tracking=tracking,
            address=pick_address(addresses, address_id),
        )


def _validate_quantity(quantity: int) -> None:
    if quantity < 1 or quantity > MAX_QUANTITY_PER_LINE:
        raise InvalidQuantityError(f"Quantity must be between 1 and {MAX_QUANTITY_PER_LINE}.")


def _cart_fingerprint(cart: Cart) -> str:
    payload = {
        "restaurant_id": cart.restaurant_id,
        "lines": sorted(
            [line.menu_item_id, line.quantity, line.unit_price_paise] for line in cart.lines
        ),
        "item_total_paise": cart.item_total_paise,
        "delivery_fee_paise": cart.delivery_fee_paise,
        "taxes_paise": cart.taxes_paise,
        "total_paise": cart.total_paise,
    }
    encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _rounded(facts: NutritionFacts) -> NutritionFacts:
    return NutritionFacts(
        calories_kcal=round(facts.calories_kcal, 1),
        protein_g=round(facts.protein_g, 1),
        carbs_g=round(facts.carbs_g, 1),
        fat_g=round(facts.fat_g, 1),
        fiber_g=round(facts.fiber_g, 1),
    )
