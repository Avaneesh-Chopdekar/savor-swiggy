"""Shared domain types and enums."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from app.domain.decision import MealGoal
from app.domain.nutrition import (
    Confidence,
    NutrientRange,
    NutritionAssessment,
    NutritionFacts,
    NutritionProvenance,
)

DEFAULT_MEAL_BUDGET_PAISE = 30_000


class DietType(StrEnum):
    """Supported dietary preferences."""

    ANY = "any"
    VEGETARIAN = "vegetarian"
    VEGAN = "vegan"
    EGGETARIAN = "eggetarian"


class NutritionSource(StrEnum):
    """Where a nutrition figure came from."""

    IFCT = "ifct"
    USDA = "usda"
    OPEN_FOOD_FACTS = "open_food_facts"
    ESTIMATED = "estimated"
    MANUAL = "manual"


class SwiggyMode(StrEnum):
    """Which Swiggy adapter is active."""

    MOCK = "mock"
    LIVE = "live"


@dataclass(frozen=True, slots=True)
class ViewerPreferences:
    """The subset of user preferences the discovery UI needs."""

    meal_budget_paise: int = DEFAULT_MEAL_BUDGET_PAISE
    diet_type: DietType = DietType.ANY
    daily_calorie_target: int = 2_000
    protein_target_g: int = 60

    @property
    def prefers_vegetarian(self) -> bool:
        return self.diet_type in {DietType.VEGETARIAN, DietType.VEGAN}

    @property
    def meal_goal(self) -> MealGoal:
        """The per-meal goal used by the decision engine."""

        return MealGoal.from_daily(self.daily_calorie_target, self.protein_target_g)

    @property
    def meal_calorie_target(self) -> int:
        return self.meal_goal.calories_kcal

    @property
    def meal_protein_target(self) -> int:
        return self.meal_goal.protein_g


__all__ = [
    "DEFAULT_MEAL_BUDGET_PAISE",
    "Confidence",
    "DietType",
    "MealGoal",
    "NutrientRange",
    "NutritionAssessment",
    "NutritionFacts",
    "NutritionProvenance",
    "NutritionSource",
    "SwiggyMode",
    "ViewerPreferences",
]
