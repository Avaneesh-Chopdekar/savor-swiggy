"""Nutrition value objects and provenance labels.

Nutrition honesty is a product requirement: every figure must say where it came
from and how uncertain it is. This module holds those shared types so adapters,
services, and templates agree on the vocabulary.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class NutritionProvenance(StrEnum):
    """How a nutrition assessment was produced."""

    VERIFIED = "verified"
    IFCT_DERIVED = "ifct_derived"
    ESTIMATED = "estimated"


class Confidence(StrEnum):
    """How much trust to place in an assessment."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass(frozen=True, slots=True)
class NutritionFacts:
    """A point estimate of nutrients for one serving."""

    calories_kcal: float = 0.0
    protein_g: float = 0.0
    carbs_g: float = 0.0
    fat_g: float = 0.0
    fiber_g: float = 0.0

    def scaled(self, factor: float) -> NutritionFacts:
        """Return these facts multiplied by ``factor`` (for gram portions)."""

        return NutritionFacts(
            calories_kcal=self.calories_kcal * factor,
            protein_g=self.protein_g * factor,
            carbs_g=self.carbs_g * factor,
            fat_g=self.fat_g * factor,
            fiber_g=self.fiber_g * factor,
        )

    def __add__(self, other: NutritionFacts) -> NutritionFacts:
        return NutritionFacts(
            calories_kcal=self.calories_kcal + other.calories_kcal,
            protein_g=self.protein_g + other.protein_g,
            carbs_g=self.carbs_g + other.carbs_g,
            fat_g=self.fat_g + other.fat_g,
            fiber_g=self.fiber_g + other.fiber_g,
        )


@dataclass(frozen=True, slots=True)
class NutrientRange:
    """An uncertainty interval for one nutrient value."""

    low: float
    high: float


@dataclass(frozen=True, slots=True)
class NutritionAssessment:
    """Nutrition facts plus provenance, confidence, and method."""

    facts: NutritionFacts
    calories_range: NutrientRange
    protein_range: NutrientRange
    provenance: NutritionProvenance
    confidence: Confidence
    method: str
    basis: tuple[str, ...] = ()
    uncertainty_pct: int = 0

    @property
    def is_ifct_based(self) -> bool:
        return self.provenance is NutritionProvenance.IFCT_DERIVED
