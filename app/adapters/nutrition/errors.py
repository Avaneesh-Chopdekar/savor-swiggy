"""Nutrition data errors."""

from __future__ import annotations


class NutritionDataError(Exception):
    """Base class for invalid or missing nutrition data."""


class FoodNotFoundError(NutritionDataError):
    """A referenced food composition record does not exist."""
