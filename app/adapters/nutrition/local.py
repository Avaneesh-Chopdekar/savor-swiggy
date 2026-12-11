"""Local, in-memory nutrition data source."""

from __future__ import annotations

from collections.abc import Iterable

from app.adapters.nutrition.dto import FoodComposition
from app.adapters.nutrition.errors import FoodNotFoundError
from app.adapters.nutrition.fixtures import (
    IFCT_DISCLAIMER,
    IFCT_EDITION,
    IFCT_FOODS,
    IFCT_SOURCE_NAME,
)
from app.core.text import normalize_name


class LocalIfctSource:
    """A read-only reference table of per-100 g food composition values.

    Implements :class:`app.adapters.nutrition.base.NutritionDataSource`. A future
    USDA or Open Food Facts adapter can be swapped in without touching the
    nutrition service or templates.
    """

    def __init__(self, foods: Iterable[FoodComposition] = IFCT_FOODS) -> None:
        self._foods = tuple(foods)
        if not self._foods:
            raise ValueError("A nutrition source needs at least one food record")

        self._by_id = {food.id: food for food in self._foods}
        self._by_name: dict[str, FoodComposition] = {}
        for food in self._foods:
            keys = (food.id, food.name, *food.aliases)
            for key in keys:
                normalized = normalize_name(key)
                if normalized:
                    self._by_name.setdefault(normalized, food)

    @property
    def name(self) -> str:
        return IFCT_SOURCE_NAME

    @property
    def edition(self) -> str:
        return IFCT_EDITION

    @property
    def disclaimer(self) -> str:
        return IFCT_DISCLAIMER

    @property
    def food_count(self) -> int:
        return len(self._foods)

    def get_food(self, food_id: str) -> FoodComposition:
        food = self._by_id.get(food_id)
        if food is None:
            food = self._by_name.get(normalize_name(food_id))
        if food is None:
            raise FoodNotFoundError(f"Unknown food composition id: {food_id!r}")
        return food

    def find_food(self, name: str) -> FoodComposition | None:
        return self._by_name.get(normalize_name(name))

    def all_foods(self) -> list[FoodComposition]:
        return list(self._foods)
