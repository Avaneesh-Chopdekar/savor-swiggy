"""Contract tests for the mock Swiggy adapter."""

from __future__ import annotations

import pytest

from app.adapters.swiggy.dto import CartItemInput
from app.adapters.swiggy.errors import (
    CartLimitExceededError,
    SwiggyNotFoundError,
    SwiggyValidationError,
)
from app.adapters.swiggy.mock import MockSwiggyClient


@pytest.fixture
def swiggy() -> MockSwiggyClient:
    return MockSwiggyClient(latency_ms=0)


async def test_addresses_and_default(swiggy: MockSwiggyClient) -> None:
    addresses = await swiggy.get_addresses()

    assert len(addresses) >= 2
    assert sum(address.is_default for address in addresses) == 1
    assert addresses[0].display_line.startswith("12th Main")


async def test_restaurant_search_filters_by_query_and_veg(
    swiggy: MockSwiggyClient,
) -> None:
    all_results = await swiggy.search_restaurants("addr_home")
    assert all_results

    filtered = await swiggy.search_restaurants("addr_home", "dosa")
    assert [restaurant.id for restaurant in filtered] == ["rest_dosa_junction"]

    vegetarian = await swiggy.search_restaurants("addr_home", veg_only=True)
    assert all(restaurant.veg_only for restaurant in vegetarian)


async def test_restaurant_menu_has_categories_and_items(swiggy: MockSwiggyClient) -> None:
    menu = await swiggy.get_restaurant_menu("rest_protein_pantry")

    assert menu.restaurant.name == "Protein Pantry"
    assert menu.item_count == 4
    assert any(item.tags for section in menu.sections for item in section.items)


async def test_missing_restaurant_raises(swiggy: MockSwiggyClient) -> None:
    with pytest.raises(SwiggyNotFoundError):
        await swiggy.get_restaurant_menu("rest_does_not_exist")


async def test_cart_totals_and_cod(swiggy: MockSwiggyClient) -> None:
    cart = await swiggy.update_food_cart(
        "rest_dosa_junction",
        [CartItemInput(menu_item_id="item_ghee_podi_dosa", quantity=2)],
    )

    assert cart.item_total_paise == 29_800
    assert cart.delivery_fee_paise == 2_900
    assert cart.taxes_paise == 1_490
    assert cart.total_paise == 34_190
    assert cart.payment_method == "COD"
    assert cart.is_empty is False


async def test_cart_cap_is_enforced(swiggy: MockSwiggyClient) -> None:
    with pytest.raises(CartLimitExceededError):
        await swiggy.update_food_cart(
            "rest_protein_pantry",
            [CartItemInput(menu_item_id="item_chicken_bowl", quantity=6)],
        )


async def test_empty_cart_update_is_rejected(swiggy: MockSwiggyClient) -> None:
    with pytest.raises(SwiggyValidationError):
        await swiggy.update_food_cart("rest_dosa_junction", [])


async def test_order_placement_is_idempotent(swiggy: MockSwiggyClient) -> None:
    cart = await swiggy.update_food_cart(
        "rest_pocket_pulao",
        [CartItemInput(menu_item_id="item_rajma_chawal", quantity=1)],
    )

    first = await swiggy.place_food_order(cart.id, "checkout-attempt-1")
    second = await swiggy.place_food_order(cart.id, "checkout-attempt-1")

    assert first.id == second.id
    assert first.payment_method == "COD"

    tracking = await swiggy.track_order(first.id)
    assert tracking.order_id == first.id
    assert tracking.status == "confirmed"
    assert len(tracking.steps) == 4


async def test_cart_aggregated_quantity_cap(swiggy: MockSwiggyClient) -> None:
    with pytest.raises(SwiggyValidationError, match="Max 20"):
        await swiggy.update_food_cart(
            "rest_dosa_junction",
            [
                CartItemInput(menu_item_id="item_filter_coffee", quantity=10),
                CartItemInput(menu_item_id="item_filter_coffee", quantity=11),
            ],
        )


async def test_idempotency_key_reuse_for_a_different_cart_is_rejected(
    swiggy: MockSwiggyClient,
) -> None:
    first_cart = await swiggy.update_food_cart(
        "rest_dosa_junction",
        [CartItemInput(menu_item_id="item_masala_dosa", quantity=1)],
    )
    await swiggy.place_food_order(first_cart.id, "checkout-attempt-x")

    second_cart = await swiggy.update_food_cart(
        "rest_pocket_pulao",
        [CartItemInput(menu_item_id="item_rajma_chawal", quantity=1)],
    )
    with pytest.raises(SwiggyValidationError, match="different cart"):
        await swiggy.place_food_order(second_cart.id, "checkout-attempt-x")


async def test_stale_cart_cannot_be_ordered(swiggy: MockSwiggyClient) -> None:
    cart = await swiggy.update_food_cart(
        "rest_pocket_pulao",
        [CartItemInput(menu_item_id="item_veg_pulao", quantity=1)],
    )
    await swiggy.flush_cart()

    with pytest.raises(SwiggyValidationError):
        await swiggy.place_food_order(cart.id, "checkout-attempt-2")
