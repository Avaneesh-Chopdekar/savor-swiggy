"""Local nutrition data-source tests."""

from __future__ import annotations

import pytest

from app.adapters.nutrition import LocalIfctSource, NutritionDataSource
from app.adapters.nutrition.errors import FoodNotFoundError
from app.adapters.nutrition.fixtures import IFCT_FOODS
from app.domain import NutritionSource


def test_local_source_satisfies_the_protocol() -> None:
    assert isinstance(LocalIfctSource(), NutritionDataSource)


def test_lookup_by_id_name_and_alias() -> None:
    source = LocalIfctSource()

    assert source.get_food("rice_cooked").name == "Rice, cooked"
    assert source.get_food("paneer").name == "Paneer"
    assert source.find_food("steamed rice") is not None
    assert source.find_food("steamed rice").id == "rice_cooked"
    assert source.find_food("  Paneer  ").id == "paneer"
    assert source.find_food("rajma").id == "rajma_cooked"
    assert source.find_food("not a real food") is None


def test_unknown_food_id_raises_a_clear_error() -> None:
    source = LocalIfctSource()

    with pytest.raises(FoodNotFoundError, match="Unknown food composition id"):
        source.get_food("food_missing")


def test_source_metadata_and_demo_disclaimer() -> None:
    source = LocalIfctSource()

    assert source.food_count == len(IFCT_FOODS)
    assert "not the licensed IFCT database" in source.edition
    assert "not the complete" in source.disclaimer
    assert "not lab-verified" in source.disclaimer


def test_foods_are_tagged_with_a_source() -> None:
    source = LocalIfctSource()

    assert all(food.source is NutritionSource.IFCT for food in source.all_foods())
    assert all(food.per_100g.calories_kcal >= 0 for food in source.all_foods())


def test_all_foods_returns_a_defensive_copy() -> None:
    source = LocalIfctSource()
    foods = source.all_foods()

    foods.clear()

    assert source.food_count == len(IFCT_FOODS)
