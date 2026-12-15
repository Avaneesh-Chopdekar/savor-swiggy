"""Ordering service tests: cart safety, confirmation, and idempotency."""

from __future__ import annotations

import pytest

from app.adapters.nutrition import LocalIfctSource
from app.adapters.swiggy.errors import CartLimitExceededError, SwiggyNotFoundError
from app.adapters.swiggy.mock import MockSwiggyClient
from app.services.nutrition import NutritionService
from app.services.ordering import (
    CartConflictError,
    ConfirmationRequiredError,
    EmptyCartError,
    InvalidQuantityError,
    OrderingService,
    StaleCheckoutError,
)


@pytest.fixture
def nutrition() -> NutritionService:
    return NutritionService(LocalIfctSource())


@pytest.fixture
def client() -> MockSwiggyClient:
    return MockSwiggyClient(latency_ms=0)


@pytest.fixture
def service(client: MockSwiggyClient, nutrition: NutritionService) -> OrderingService:
    return OrderingService(client, nutrition)


async def _preview(service: OrderingService):
    cart = await service.add_item("rest_dosa_junction", "item_masala_dosa", 1)
    return cart, service.create_preview(cart)


async def test_add_item_merges_quantities_for_the_same_item(
    service: OrderingService,
    client: MockSwiggyClient,
) -> None:
    await service.add_item("rest_dosa_junction", "item_masala_dosa", 1)
    cart = await service.add_item("rest_dosa_junction", "item_masala_dosa", 2)

    assert len(cart.lines) == 1
    assert cart.lines[0].quantity == 3
    assert cart.item_total_paise == 3 * 12_900
    assert (await client.get_cart()).id == cart.id


async def test_add_item_rejects_a_second_restaurant_until_cleared(
    service: OrderingService,
    client: MockSwiggyClient,
) -> None:
    await service.add_item("rest_dosa_junction", "item_masala_dosa", 1)

    with pytest.raises(CartConflictError, match="Clear the cart"):
        await service.add_item("rest_pocket_pulao", "item_rajma_chawal", 1)

    cart = await client.get_cart()
    assert cart.restaurant_id == "rest_dosa_junction"
    assert [line.menu_item_id for line in cart.lines] == ["item_masala_dosa"]


async def test_add_item_rejects_quantities_above_the_line_max(service: OrderingService) -> None:
    # Filter coffee is cheap enough that 15 fit under the ₹1,000 cart cap, so
    # the per-line maximum is what rejects the merged quantity of 21.
    await service.add_item("rest_dosa_junction", "item_filter_coffee", 15)

    with pytest.raises(InvalidQuantityError):
        await service.add_item("rest_dosa_junction", "item_filter_coffee", 6)


async def test_update_quantities_removes_zero_lines_and_flushes_when_empty(
    service: OrderingService,
    client: MockSwiggyClient,
) -> None:
    await service.add_item("rest_dosa_junction", "item_masala_dosa", 2)
    await service.add_item("rest_dosa_junction", "item_ghee_podi_dosa", 1)

    cart = await service.update_quantities(
        "rest_dosa_junction",
        {"item_masala_dosa": 0, "item_ghee_podi_dosa": 3},
    )
    assert [line.menu_item_id for line in cart.lines] == ["item_ghee_podi_dosa"]
    assert cart.lines[0].quantity == 3

    emptied = await service.update_quantities(
        "rest_dosa_junction",
        {"item_ghee_podi_dosa": 0},
    )
    assert emptied.is_empty
    assert (await client.get_cart()).is_empty


async def test_update_quantities_rejects_items_not_in_the_cart(
    service: OrderingService,
    client: MockSwiggyClient,
) -> None:
    await service.add_item("rest_dosa_junction", "item_masala_dosa", 1)

    with pytest.raises(StaleCheckoutError):
        await service.update_quantities(
            "rest_dosa_junction",
            {"item_filter_coffee": 2},
        )

    cart = await client.get_cart()
    assert [line.menu_item_id for line in cart.lines] == ["item_masala_dosa"]
    assert cart.lines[0].quantity == 1


async def test_clear_cart_empties_the_mock_cart(
    service: OrderingService,
    client: MockSwiggyClient,
) -> None:
    await service.add_item("rest_dosa_junction", "item_masala_dosa", 1)

    await service.clear_cart()

    assert (await client.get_cart()).is_empty


async def test_cart_view_annotates_lines_with_nutrition_and_budget(
    service: OrderingService,
    nutrition: NutritionService,
) -> None:
    await service.add_item("rest_dosa_junction", "item_masala_dosa", 2)

    view = await service.get_cart_view(meal_budget_paise=20_000)

    assert view.item_count == 2
    assert view.address.id == "addr_home"
    assert view.lines[0].nutrition is not None
    item = view.lines[0].item
    assert item is not None
    expected = nutrition.assess_item(item)
    assert view.total_nutrition.calories_kcal == pytest.approx(expected.facts.calories_kcal * 2)
    assert view.within_meal_budget is False
    assert view.over_budget_paise == view.cart.total_paise - 20_000


async def test_preview_on_empty_cart_is_rejected(service: OrderingService) -> None:
    cart = await service.get_cart_view()

    with pytest.raises(EmptyCartError):
        service.create_preview(cart.cart)


async def test_place_order_requires_explicit_confirmation(
    service: OrderingService,
    client: MockSwiggyClient,
) -> None:
    cart, preview = await _preview(service)

    with pytest.raises(ConfirmationRequiredError):
        await service.place_order(
            idempotency_key=preview.idempotency_key,
            cart_id=preview.cart_id,
            fingerprint=preview.fingerprint,
            confirmed=False,
        )

    assert (await client.get_cart()).id == cart.id
    assert not (await client.get_cart()).is_empty


async def test_place_order_rejects_unknown_or_stale_previews(
    service: OrderingService,
) -> None:
    cart, preview = await _preview(service)

    with pytest.raises(StaleCheckoutError):
        await service.place_order(
            idempotency_key="not-issued",
            cart_id=preview.cart_id,
            fingerprint=preview.fingerprint,
            confirmed=True,
        )

    with pytest.raises(StaleCheckoutError):
        await service.place_order(
            idempotency_key=preview.idempotency_key,
            cart_id=preview.cart_id,
            fingerprint="0" * 64,
            confirmed=True,
        )
    assert cart.id


async def test_place_order_rejects_a_cart_changed_after_review(
    service: OrderingService,
    client: MockSwiggyClient,
) -> None:
    _, preview = await _preview(service)
    await service.update_quantities("rest_dosa_junction", {"item_masala_dosa": 3})

    with pytest.raises(StaleCheckoutError):
        await service.place_order(
            idempotency_key=preview.idempotency_key,
            cart_id=preview.cart_id,
            fingerprint=preview.fingerprint,
            confirmed=True,
        )

    cart = await client.get_cart()
    assert not cart.is_empty
    assert cart.lines[0].quantity == 3


async def test_place_order_is_idempotent_and_clears_the_cart(
    service: OrderingService,
    client: MockSwiggyClient,
) -> None:
    _, preview = await _preview(service)

    first = await service.place_order(
        idempotency_key=preview.idempotency_key,
        cart_id=preview.cart_id,
        fingerprint=preview.fingerprint,
        confirmed=True,
    )
    second = await service.place_order(
        idempotency_key=preview.idempotency_key,
        cart_id=preview.cart_id,
        fingerprint=preview.fingerprint,
        confirmed=True,
    )

    assert first.id == second.id
    assert first.restaurant_name == "Dosa Junction"
    assert (await client.get_cart()).is_empty


async def test_tracking_view_returns_order_and_steps(service: OrderingService) -> None:
    _, preview = await _preview(service)
    order = await service.place_order(
        idempotency_key=preview.idempotency_key,
        cart_id=preview.cart_id,
        fingerprint=preview.fingerprint,
        confirmed=True,
    )

    view = await service.get_tracking(order.id)

    assert view.order is not None
    assert view.order.id == order.id
    assert view.tracking.status == "confirmed"
    assert [step.state for step in view.tracking.steps] == [
        "done",
        "current",
        "pending",
        "pending",
    ]


async def test_tracking_unknown_order_raises(service: OrderingService) -> None:
    with pytest.raises(SwiggyNotFoundError):
        await service.get_tracking("mock-order-9999")


async def test_cart_cap_is_surfaced_to_the_caller(service: OrderingService) -> None:
    with pytest.raises(CartLimitExceededError):
        await service.add_item("rest_protein_pantry", "item_chicken_bowl", 6)
