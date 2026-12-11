"""Decision engine service tests."""

from __future__ import annotations

import pytest

from app.adapters.nutrition import LocalIfctSource
from app.adapters.swiggy.mock import MockSwiggyClient
from app.domain import DietType, MealGoal, ViewerPreferences
from app.services.decision import DecisionService
from app.services.nutrition import NutritionService


@pytest.fixture
def service() -> DecisionService:
    return DecisionService(
        MockSwiggyClient(latency_ms=0),
        NutritionService(LocalIfctSource()),
    )


@pytest.fixture
def viewer() -> ViewerPreferences:
    return ViewerPreferences()


async def test_default_plan_picks_one_strong_plate_per_restaurant(
    service: DecisionService,
    viewer: ViewerPreferences,
) -> None:
    result = await service.build(viewer=viewer)

    assert len(result.picks) == 3
    assert {pick.restaurant.id for pick in result.picks} == {
        "rest_dosa_junction",
        "rest_protein_pantry",
        "rest_pocket_pulao",
    }
    assert result.plan.is_complete
    assert [meal.pick.restaurant.id for meal in result.plan.meals] == [
        pick.restaurant.id for pick in result.picks
    ]
    assert [meal.number for meal in result.plan.meals] == [1, 2, 3]


async def test_every_pick_fits_the_meal_budget(
    service: DecisionService,
    viewer: ViewerPreferences,
) -> None:
    result = await service.build(viewer=viewer)

    assert all(pick.price_paise <= result.meal_budget_paise for pick in result.picks)
    assert result.plan.total_price_paise <= result.plan.daily_budget_paise
    assert result.over_budget_items == 0


async def test_scores_are_transparent_and_bounded(
    service: DecisionService,
    viewer: ViewerPreferences,
) -> None:
    result = await service.build(viewer=viewer)

    for pick in result.picks:
        assert 0 <= pick.score <= 100
        assert sum(part.points for part in pick.breakdown) == pick.score
        assert {part.label for part in pick.breakdown} == {
            "Budget",
            "Protein",
            "Calories",
            "Rating",
        }
        assert pick.reasons


async def test_expensive_restaurant_is_dropped_when_all_items_break_budget(
    service: DecisionService,
    viewer: ViewerPreferences,
) -> None:
    result = await service.build(viewer=viewer, meal_budget_paise=10_000)

    assert "rest_protein_pantry" not in {pick.restaurant.id for pick in result.picks}
    assert result.restaurants_without_pick == 1
    assert result.plan.is_complete is False
    assert len(result.plan.meals) == 2


async def test_high_protein_goal_switches_the_protein_pantry_pick(
    service: DecisionService,
    viewer: ViewerPreferences,
) -> None:
    balanced = await service.build(viewer=viewer)
    balanced_pantry = next(
        pick for pick in balanced.picks if pick.restaurant.id == "rest_protein_pantry"
    )
    assert balanced_pantry.item.name == "Paneer Power Bowl"

    high_protein = await service.build(
        viewer=viewer,
        goal=MealGoal.from_daily(2_000, 140),
        daily_calorie_target=2_000,
        daily_protein_target=140,
    )
    high_pantry = next(
        pick for pick in high_protein.picks if pick.restaurant.id == "rest_protein_pantry"
    )
    assert high_pantry.item.name == "Grilled Chicken Bowl"


async def test_vegetarian_preference_limits_the_catalog(
    service: DecisionService,
) -> None:
    viewer = ViewerPreferences(diet_type=DietType.VEGETARIAN)
    result = await service.build(viewer=viewer)

    assert result.picks
    assert all(pick.restaurant.veg_only for pick in result.picks)
    assert "rest_protein_pantry" not in {pick.restaurant.id for pick in result.picks}


async def test_drinks_and_tiny_items_are_not_meal_plates(
    service: DecisionService,
    viewer: ViewerPreferences,
) -> None:
    result = await service.build(viewer=viewer)

    assert "Filter Coffee" not in {pick.item.name for pick in result.picks}
    assert result.light_items >= 1


async def test_an_impossible_budget_produces_an_empty_plan(
    service: DecisionService,
    viewer: ViewerPreferences,
) -> None:
    result = await service.build(viewer=viewer, meal_budget_paise=2_000)

    assert result.picks == []
    assert result.plan.is_empty
    assert result.over_budget_items == result.considered_items


async def test_reasons_explain_budget_and_protein(
    service: DecisionService,
    viewer: ViewerPreferences,
) -> None:
    result = await service.build(viewer=viewer)
    reasons = " ".join(result.picks[0].reasons)

    assert "under budget" in reasons
    assert "protein goal" in reasons


async def test_address_selection_and_fallback(
    service: DecisionService,
    viewer: ViewerPreferences,
) -> None:
    work = await service.build(viewer=viewer, address_id="addr_work")
    assert work.address.id == "addr_work"

    missing = await service.build(viewer=viewer, address_id="addr_missing")
    assert missing.address.id == "addr_home"


def test_meal_goal_splits_a_daily_target() -> None:
    goal = MealGoal.from_daily(2_000, 60)

    assert goal.calories_kcal == 667
    assert goal.protein_g == 20


def test_meal_goal_clamps_tiny_targets() -> None:
    goal = MealGoal.from_daily(120, 3)

    assert goal.calories_kcal >= 100
    assert goal.protein_g >= 5
