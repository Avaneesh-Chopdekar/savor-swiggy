"""Decision-engine value objects."""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_MEALS_PER_DAY = 3
MIN_MEAL_CALORIES = 100
MIN_MEAL_PROTEIN_G = 5


@dataclass(frozen=True, slots=True)
class MealGoal:
    """Per-meal calorie and protein targets used for ranking."""

    calories_kcal: int = 650
    protein_g: int = 25

    @classmethod
    def from_daily(
        cls,
        daily_calories_kcal: int,
        daily_protein_g: int,
        meals_per_day: int = DEFAULT_MEALS_PER_DAY,
    ) -> MealGoal:
        """Split a daily target into a simple per-meal goal."""

        meals = max(meals_per_day, 1)
        return cls(
            calories_kcal=max(round(daily_calories_kcal / meals), MIN_MEAL_CALORIES),
            protein_g=max(round(daily_protein_g / meals), MIN_MEAL_PROTEIN_G),
        )
