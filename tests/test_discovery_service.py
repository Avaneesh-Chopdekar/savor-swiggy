"""Discovery service tests (budget math, filters, and menu annotations)."""

from __future__ import annotations

import pytest

from app.adapters.nutrition import LocalIfctSource
from app.adapters.swiggy.errors import SwiggyNotFoundError
from app.adapters.swiggy.mock import MockSwiggyClient
from app.services.discovery import DiscoveryService
from app.services.nutrition import NutritionService


@pytest.fixture
def service() -> DiscoveryService:
    return DiscoveryService(
        MockSwiggyClient(latency_ms=0),
        NutritionService(LocalIfctSource()),
    )


async def test_default_address_and_budget_marks(service: DiscoveryService) -> None:
    result = await service.discover(meal_budget_paise=20_000)

    assert result.address.id == "addr_home"
    assert [card.restaurant.id for card in result.cards] == [
        "rest_dosa_junction",
        "rest_protein_pantry",
        "rest_pocket_pulao",
    ]
    cards = {card.restaurant.id: card for card in result.cards}
    assert cards["rest_dosa_junction"].estimated_cost_for_one_paise == 12_500
    assert cards["rest_protein_pantry"].estimated_cost_for_one_paise == 20_000
    assert cards["rest_protein_pantry"].fits_budget is True


async def test_unknown_address_falls_back_to_default(
    service: DiscoveryService,
) -> None:
    result = await service.discover(address_id="addr_missing")

    assert result.address.id == "addr_home"
    assert result.address.is_default is True


async def test_veg_filter_hides_non_veg_restaurants(
    service: DiscoveryService,
) -> None:
    result = await service.discover(veg_only=True)

    assert {card.restaurant.id for card in result.cards} == {
        "rest_dosa_junction",
        "rest_pocket_pulao",
    }
    assert result.veg_only is True


async def test_query_filter_matches_name_and_cuisine(
    service: DiscoveryService,
) -> None:
    result = await service.discover(query="pulao")

    assert [card.restaurant.id for card in result.cards] == ["rest_pocket_pulao"]


async def test_budget_limit_filters_cards_but_keeps_match_count(
    service: DiscoveryService,
) -> None:
    result = await service.discover(max_cost_for_one_paise=15_000)

    assert {card.restaurant.id for card in result.cards} == {
        "rest_dosa_junction",
        "rest_pocket_pulao",
    }
    assert result.matched_count == 3
    assert result.filtered_out_count == 1
    assert result.budget_value == "15000"


async def test_cheapest_sort_orders_by_per_person_cost(
    service: DiscoveryService,
) -> None:
    result = await service.discover(sort="cheapest")

    assert [card.restaurant.id for card in result.cards] == [
        "rest_pocket_pulao",
        "rest_dosa_junction",
        "rest_protein_pantry",
    ]


async def test_fastest_sort_orders_by_delivery_time(
    service: DiscoveryService,
) -> None:
    result = await service.discover(sort="fastest")

    assert [card.restaurant.id for card in result.cards] == [
        "rest_dosa_junction",
        "rest_pocket_pulao",
        "rest_protein_pantry",
    ]


async def test_menu_annotates_items_against_budget(
    service: DiscoveryService,
) -> None:
    menu = await service.get_menu("rest_protein_pantry", meal_budget_paise=20_000)

    assert menu.item_count == 4
    assert menu.fits_budget_count == 2
    assert menu.nutrition_ifct_count == 4
    assert menu.nutrition_estimated_count == 0
    items = {
        view.item.name: view.fits_budget for section in menu.sections for view in section.items
    }
    assert items["Egg White Scramble"] is True
    assert items["Peanut Butter Toast"] is True
    assert items["Grilled Chicken Bowl"] is False
    assert items["Paneer Power Bowl"] is False

    views = [view for section in menu.sections for view in section.items]
    assert all(view.nutrition.facts.calories_kcal > 0 for view in views)
    assert all(view.nutrition.is_ifct_based for view in views)


async def test_unavailable_items_do_not_count_as_fitting_budget() -> None:
    from app.adapters.swiggy import fixtures

    menu = fixtures.MENUS["rest_dosa_junction"].model_copy(deep=True)
    menu.sections[0].items[0] = menu.sections[0].items[0].model_copy(update={"available": False})

    class _StubClient:
        async def get_restaurant_menu(self, restaurant_id: str):  # noqa: ARG002
            return menu

    stub_service = DiscoveryService(
        _StubClient(),  # type: ignore[arg-type]
        NutritionService(LocalIfctSource()),
    )
    view = await stub_service.get_menu("rest_dosa_junction", meal_budget_paise=30_000)

    assert view.item_count == 4
    assert view.fits_budget_count == 3


async def test_unknown_menu_raises_not_found(service: DiscoveryService) -> None:
    with pytest.raises(SwiggyNotFoundError):
        await service.get_menu("rest_missing")
