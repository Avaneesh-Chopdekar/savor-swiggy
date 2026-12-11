"""Provider-neutral nutrition DTOs."""

from __future__ import annotations

from dataclasses import dataclass

from app.domain import NutritionFacts, NutritionSource


@dataclass(frozen=True, slots=True)
class FoodComposition:
    """Nutrient values for 100 g of an edible food."""

    id: str
    name: str
    category: str
    per_100g: NutritionFacts
    aliases: tuple[str, ...] = ()
    source: NutritionSource = NutritionSource.IFCT
    source_note: str | None = None
