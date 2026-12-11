"""Shared domain types and enums."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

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

    @property
    def prefers_vegetarian(self) -> bool:
        return self.diet_type in {DietType.VEGETARIAN, DietType.VEGAN}


__all__ = [
    "DEFAULT_MEAL_BUDGET_PAISE",
    "Confidence",
    "DietType",
    "NutrientRange",
    "NutritionAssessment",
    "NutritionFacts",
    "NutritionProvenance",
    "NutritionSource",
    "SwiggyMode",
    "ViewerPreferences",
]
