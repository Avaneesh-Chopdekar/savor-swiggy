"""Nutrition integration adapters."""

from app.adapters.nutrition.base import NutritionDataSource
from app.adapters.nutrition.dto import FoodComposition
from app.adapters.nutrition.errors import FoodNotFoundError, NutritionDataError
from app.adapters.nutrition.local import LocalIfctSource

__all__ = [
    "FoodComposition",
    "FoodNotFoundError",
    "LocalIfctSource",
    "NutritionDataError",
    "NutritionDataSource",
]
