"""Nutrition data-source contract."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.adapters.nutrition.dto import FoodComposition


@runtime_checkable
class NutritionDataSource(Protocol):
    """A source of verified per-100 g food composition values.

    The local IFCT adapter implements this today. Future USDA or Open Food
    Facts adapters can implement the same contract without touching services.
    """

    @property
    def name(self) -> str: ...

    @property
    def edition(self) -> str: ...

    @property
    def disclaimer(self) -> str: ...

    @property
    def food_count(self) -> int: ...

    def get_food(self, food_id: str) -> FoodComposition: ...

    def find_food(self, name: str) -> FoodComposition | None: ...

    def all_foods(self) -> list[FoodComposition]: ...
