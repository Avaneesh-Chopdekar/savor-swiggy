"""Nutrition assessment service.

Turns a menu item into a nutrient estimate with an explicit provenance label.
Two paths exist:

* a curated recipe template built from weighed reference ingredients
  (``IFCT_DERIVED``), or
* a coarse dish-type heuristic (``ESTIMATED``) when no recipe is known.

The service never labels a dish ``VERIFIED``: that tier is reserved for future
restaurant- or lab-supplied values.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.adapters.nutrition import FoodNotFoundError, NutritionDataSource
from app.adapters.nutrition.recipes import (
    HEURISTIC_PROFILES,
    RECIPE_TEMPLATES,
    HeuristicProfile,
    RecipeTemplate,
    find_heuristic,
    find_recipe,
)
from app.adapters.swiggy.dto import MenuItem
from app.domain import (
    Confidence,
    NutrientRange,
    NutritionAssessment,
    NutritionFacts,
    NutritionProvenance,
)

UNCERTAINTY_BY_CONFIDENCE: dict[Confidence, int] = {
    Confidence.HIGH: 12,
    Confidence.MEDIUM: 20,
    Confidence.LOW: 35,
}
HEURISTIC_UNCERTAINTY_PCT = 40


@dataclass(frozen=True, slots=True)
class NutritionSourceInfo:
    """Display-ready metadata about the active nutrition data source."""

    name: str
    edition: str
    disclaimer: str
    food_count: int
    recipe_count: int
    heuristic_count: int


class NutritionService:
    """Assess menu items against the active nutrition data source."""

    def __init__(
        self,
        source: NutritionDataSource,
        *,
        recipes: tuple[RecipeTemplate, ...] = RECIPE_TEMPLATES,
    ) -> None:
        self._source = source
        self._recipes = recipes

    @property
    def source(self) -> NutritionDataSource:
        return self._source

    @property
    def source_info(self) -> NutritionSourceInfo:
        return NutritionSourceInfo(
            name=self._source.name,
            edition=self._source.edition,
            disclaimer=self._source.disclaimer,
            food_count=self._source.food_count,
            recipe_count=len(self._recipes),
            heuristic_count=len(HEURISTIC_PROFILES),
        )

    def assess_item(self, item: MenuItem) -> NutritionAssessment:
        """Estimate one menu item's nutrition with provenance."""

        recipe = find_recipe(item.name, self._recipes)
        if recipe is not None:
            try:
                return self._from_recipe(recipe)
            except FoodNotFoundError:
                return self._from_heuristic(
                    item,
                    note="Recipe ingredients were unavailable; fell back to a coarse estimate.",
                )
        return self._from_heuristic(item)

    def assess_items(self, items: list[MenuItem]) -> list[NutritionAssessment]:
        """Assess a list of menu items in order."""

        return [self.assess_item(item) for item in items]

    def _from_recipe(self, recipe: RecipeTemplate) -> NutritionAssessment:
        facts = NutritionFacts()
        basis: list[str] = [recipe.serving_note]
        for ingredient in recipe.ingredients:
            food = self._source.get_food(ingredient.food_id)
            facts = facts + food.per_100g.scaled(ingredient.grams / 100)
            basis.append(f"{food.name} · {ingredient.grams:g} g")

        return _assessment(
            facts=facts,
            provenance=NutritionProvenance.IFCT_DERIVED,
            confidence=recipe.confidence,
            method=f"Recipe template · {recipe.label}",
            basis=tuple(basis),
        )

    def _from_heuristic(
        self,
        item: MenuItem,
        *,
        note: str | None = None,
    ) -> NutritionAssessment:
        profile = find_heuristic(item.name, item.category)
        basis = [profile.portion_note]
        if note:
            basis.append(note)

        return _assessment(
            facts=profile.facts,
            provenance=NutritionProvenance.ESTIMATED,
            confidence=Confidence.LOW,
            method=f"Heuristic estimate · {profile.label}",
            basis=tuple(basis),
            uncertainty_pct=HEURISTIC_UNCERTAINTY_PCT,
        )


def _assessment(
    *,
    facts: NutritionFacts,
    provenance: NutritionProvenance,
    confidence: Confidence,
    method: str,
    basis: tuple[str, ...],
    uncertainty_pct: int | None = None,
) -> NutritionAssessment:
    pct = uncertainty_pct or UNCERTAINTY_BY_CONFIDENCE[confidence]
    return NutritionAssessment(
        facts=_rounded(facts),
        calories_range=_range(facts.calories_kcal, pct),
        protein_range=_range(facts.protein_g, pct),
        provenance=provenance,
        confidence=confidence,
        method=method,
        basis=basis,
        uncertainty_pct=pct,
    )


def _rounded(facts: NutritionFacts) -> NutritionFacts:
    return NutritionFacts(
        calories_kcal=round(facts.calories_kcal, 1),
        protein_g=round(facts.protein_g, 1),
        carbs_g=round(facts.carbs_g, 1),
        fat_g=round(facts.fat_g, 1),
        fiber_g=round(facts.fiber_g, 1),
    )


def _range(value: float, pct: int) -> NutrientRange:
    delta = value * pct / 100
    return NutrientRange(
        low=round(max(value - delta, 0), 1),
        high=round(value + delta, 1),
    )


def find_heuristic_profile(name: str, category: str = "") -> HeuristicProfile:
    """Expose the heuristic matcher for tests and future decision tooling."""

    return find_heuristic(name, category)
