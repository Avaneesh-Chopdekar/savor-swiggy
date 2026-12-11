"""Shared domain types and enums."""

from __future__ import annotations

from enum import StrEnum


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
