"""Nutrition assessment service tests."""

from __future__ import annotations

import pytest

from app.adapters.nutrition import LocalIfctSource
from app.adapters.nutrition.recipes import (
    RECIPE_TEMPLATES,
    RecipeIngredient,
    RecipeTemplate,
    find_recipe,
)
from app.adapters.swiggy.dto import MenuItem
from app.adapters.swiggy.fixtures import MENUS
from app.domain import Confidence, NutritionProvenance
from app.services.nutrition import NutritionService


@pytest.fixture
def service() -> NutritionService:
    return NutritionService(LocalIfctSource())


def _item(name: str, category: str = "Specials") -> MenuItem:
    return MenuItem(
        id="item_test",
        restaurant_id="rest_test",
        name=name,
        category=category,
        price_paise=20_000,
        veg=True,
    )


def test_known_dish_uses_a_recipe_and_ifct_provenance(
    service: NutritionService,
) -> None:
    assessment = service.assess_item(_item("Peanut Butter Toast", "All-day breakfast"))

    assert assessment.provenance is NutritionProvenance.IFCT_DERIVED
    assert assessment.confidence is Confidence.MEDIUM
    assert assessment.method == "Recipe template · Peanut butter toast"
    assert assessment.uncertainty_pct == 20
    assert assessment.facts.calories_kcal == pytest.approx(409.6)
    assert assessment.facts.protein_g == pytest.approx(15.0)
    assert assessment.facts.carbs_g == pytest.approx(55.4)
    assert assessment.facts.fat_g == pytest.approx(16.1)
    assert assessment.calories_range.low == pytest.approx(327.7)
    assert assessment.calories_range.high == pytest.approx(491.5)
    assert any("Sourdough bread" in line for line in assessment.basis)


def test_simple_recipe_can_be_high_confidence(service: NutritionService) -> None:
    assessment = service.assess_item(_item("Filter Coffee", "Drinks"))

    assert assessment.provenance is NutritionProvenance.IFCT_DERIVED
    assert assessment.confidence is Confidence.HIGH
    assert assessment.uncertainty_pct == 12
    assert assessment.facts.calories_kcal == pytest.approx(130.0)
    assert assessment.facts.protein_g == pytest.approx(4.0)
    assert assessment.calories_range.low == pytest.approx(114.4)
    assert assessment.calories_range.high == pytest.approx(145.6)


def test_recipe_matching_prefers_the_most_specific_keyword() -> None:
    assert find_recipe("Ghee Podi Dosa").id == "recipe_ghee_podi_dosa"
    assert find_recipe("Masala Dosa").id == "recipe_masala_dosa"
    assert find_recipe("Paneer Power Bowl").id == "recipe_paneer_bowl"


def test_unmatched_dish_falls_back_to_a_low_confidence_estimate(
    service: NutritionService,
) -> None:
    assessment = service.assess_item(_item("Chef Special Platter", "Chefs table"))

    assert assessment.provenance is NutritionProvenance.ESTIMATED
    assert assessment.confidence is Confidence.LOW
    assert assessment.uncertainty_pct == 40
    assert assessment.method == "Heuristic estimate · Typical restaurant portion"
    assert assessment.facts.calories_kcal == pytest.approx(450.0)
    assert assessment.calories_range.low == pytest.approx(270.0)
    assert assessment.calories_range.high == pytest.approx(630.0)
    assert "typical single-serve" in assessment.basis[0].lower()


def test_heuristic_matching_uses_name_and_category(service: NutritionService) -> None:
    assessment = service.assess_item(_item("House Special", "Biryani"))

    assert assessment.provenance is NutritionProvenance.ESTIMATED
    assert assessment.method == "Heuristic estimate · Rice plate or thali"
    assert assessment.facts.calories_kcal == pytest.approx(520.0)


def test_never_claims_verified_for_the_mock_catalog(service: NutritionService) -> None:
    assessments = [
        service.assess_item(item)
        for menu in MENUS.values()
        for section in menu.sections
        for item in section.items
    ]

    assert assessments
    assert all(a.provenance is not NutritionProvenance.VERIFIED for a in assessments)
    assert all(a.facts.calories_kcal > 0 for a in assessments)


def test_every_mock_menu_item_matches_a_recipe(service: NutritionService) -> None:
    assessments = [
        service.assess_item(item)
        for menu in MENUS.values()
        for section in menu.sections
        for item in section.items
    ]

    assert all(a.provenance is NutritionProvenance.IFCT_DERIVED for a in assessments)


def test_every_recipe_ingredient_exists_in_the_reference_table(
    service: NutritionService,
) -> None:
    for recipe in RECIPE_TEMPLATES:
        assert recipe.ingredients, recipe.id
        for ingredient in recipe.ingredients:
            assert service.source.get_food(ingredient.food_id).id == ingredient.food_id
            assert ingredient.grams > 0


def test_ranges_bracket_the_point_estimate(service: NutritionService) -> None:
    assessment = service.assess_item(_item("Rajma Chawal", "Comfort plates"))

    assert assessment.calories_range.low < assessment.facts.calories_kcal
    assert assessment.calories_range.high > assessment.facts.calories_kcal
    assert assessment.protein_range.low <= assessment.facts.protein_g
    assert assessment.protein_range.high >= assessment.facts.protein_g


def test_source_info_reports_the_active_tables(service: NutritionService) -> None:
    info = service.source_info

    assert info.food_count > 0
    assert info.recipe_count == len(RECIPE_TEMPLATES)
    assert info.heuristic_count >= 1
    assert "IFCT" in info.name
    assert "not the complete" in info.disclaimer


def test_service_matches_against_injected_recipes() -> None:
    custom = (
        RecipeTemplate(
            id="recipe_custom_test",
            label="Custom test dish",
            keywords=("custom test dish",),
            ingredients=(RecipeIngredient(food_id="rice_cooked", grams=100),),
            confidence=Confidence.HIGH,
            serving_note="One 100 g rice serving.",
        ),
    )
    service = NutritionService(LocalIfctSource(), recipes=custom)

    assessment = service.assess_item(_item("Custom Test Dish"))

    assert assessment.provenance is NutritionProvenance.IFCT_DERIVED
    assert assessment.method == "Recipe template · Custom test dish"
    assert assessment.facts.calories_kcal == pytest.approx(130.0)
    assert assessment.basis[0] == "One 100 g rice serving."
