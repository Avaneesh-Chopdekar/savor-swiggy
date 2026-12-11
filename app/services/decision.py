"""Transparent budget- and nutrition-aware meal decisions.

The engine scores every eligible menu item against four explicit signals:

* budget fit (35%),
* protein coverage of the per-meal goal (35%),
* closeness to the per-meal calorie goal (25%), and
* restaurant rating (5%).

Each score exposes its rounded point contributions so the UI can explain the
result. The engine then keeps the best plate per restaurant and assembles a
small multi-restaurant day plan from the top picks.

Scores are product heuristics built on estimated nutrition. They are not
medical advice, and they never claim nutrition is verified.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.adapters.swiggy.base import SwiggyClient
from app.adapters.swiggy.dto import Address, MenuItem, RestaurantSummary
from app.adapters.swiggy.errors import SwiggyNotFoundError
from app.core.formatting import format_rupees
from app.core.text import normalize_name
from app.domain import MealGoal, NutritionAssessment, ViewerPreferences
from app.services.addressing import load_addresses, pick_address
from app.services.nutrition import NutritionService

BUDGET_WEIGHT = 0.35
PROTEIN_WEIGHT = 0.35
CALORIE_WEIGHT = 0.25
QUALITY_WEIGHT = 0.05

PLAN_MEAL_COUNT = 3
MIN_PLATE_CALORIES_KCAL = 200.0
NON_MEAL_CATEGORY_HINTS = ("drink", "beverage", "dessert")
DEFAULT_RATING = 3.0


@dataclass(frozen=True, slots=True)
class ScorePart:
    """One weighted contribution to an item's score."""

    label: str
    points: int


@dataclass(frozen=True, slots=True)
class ScoredItem:
    """A menu item with its decision score and the reasons behind it."""

    restaurant: RestaurantSummary
    item: MenuItem
    nutrition: NutritionAssessment
    score: int
    breakdown: tuple[ScorePart, ...]
    budget_delta_paise: int
    calorie_delta_kcal: float
    protein_delta_g: float
    reasons: tuple[str, ...]

    @property
    def price_paise(self) -> int:
        return self.item.price_paise

    @property
    def calories_kcal(self) -> float:
        return self.nutrition.facts.calories_kcal

    @property
    def protein_g(self) -> float:
        return self.nutrition.facts.protein_g


@dataclass(frozen=True, slots=True)
class PlanMeal:
    """One numbered meal in the suggested plan."""

    number: int
    pick: ScoredItem


@dataclass(frozen=True, slots=True)
class MealPlan:
    """A small multi-restaurant plan compared with daily goals and budget."""

    meals: list[PlanMeal]
    daily_calorie_target: int
    daily_protein_target: int
    meal_budget_paise: int

    @property
    def total_price_paise(self) -> int:
        return sum(meal.pick.price_paise for meal in self.meals)

    @property
    def total_calories_kcal(self) -> float:
        return sum(meal.pick.calories_kcal for meal in self.meals)

    @property
    def total_protein_g(self) -> float:
        return sum(meal.pick.protein_g for meal in self.meals)

    @property
    def daily_budget_paise(self) -> int:
        return self.meal_budget_paise * PLAN_MEAL_COUNT

    @property
    def calorie_progress_pct(self) -> int:
        return _progress(self.total_calories_kcal, self.daily_calorie_target)

    @property
    def protein_progress_pct(self) -> int:
        return _progress(self.total_protein_g, self.daily_protein_target)

    @property
    def budget_progress_pct(self) -> int:
        return _progress(self.total_price_paise, self.daily_budget_paise)

    @property
    def is_empty(self) -> bool:
        return not self.meals

    @property
    def is_complete(self) -> bool:
        return len(self.meals) >= PLAN_MEAL_COUNT


@dataclass(frozen=True, slots=True)
class DecisionResult:
    """Everything the decision page needs to render."""

    address: Address
    addresses: list[Address]
    picks: list[ScoredItem]
    plan: MealPlan
    goal: MealGoal
    meal_budget_paise: int
    daily_calorie_target: int
    daily_protein_target: int
    considered_items: int
    over_budget_items: int
    light_items: int
    restaurant_count: int

    @property
    def restaurants_without_pick(self) -> int:
        return max(self.restaurant_count - len(self.picks), 0)


class DecisionService:
    """Score menu items and assemble an explainable day plan."""

    def __init__(self, client: SwiggyClient, nutrition: NutritionService) -> None:
        self._client = client
        self._nutrition = nutrition

    async def build(
        self,
        *,
        viewer: ViewerPreferences,
        address_id: str | None = None,
        goal: MealGoal | None = None,
        meal_budget_paise: int | None = None,
        daily_calorie_target: int | None = None,
        daily_protein_target: int | None = None,
    ) -> DecisionResult:
        """Rank the catalog and build a plan for the requested address."""

        active_goal = goal or viewer.meal_goal
        budget = max(
            meal_budget_paise if meal_budget_paise is not None else viewer.meal_budget_paise,
            0,
        )
        calories_target = daily_calorie_target or active_goal.calories_kcal * PLAN_MEAL_COUNT
        protein_target = daily_protein_target or active_goal.protein_g * PLAN_MEAL_COUNT

        addresses = await load_addresses(self._client)
        address = pick_address(addresses, address_id)
        restaurants = await self._client.search_restaurants(
            address.id,
            None,
            veg_only=viewer.prefers_vegetarian,
        )

        picks: list[ScoredItem] = []
        considered_items = 0
        over_budget_items = 0
        light_items = 0

        for restaurant in restaurants:
            try:
                menu = await self._client.get_restaurant_menu(restaurant.id)
            except SwiggyNotFoundError:
                continue

            best: ScoredItem | None = None
            for section in menu.sections:
                for item in section.items:
                    considered_items += 1
                    if not item.available:
                        continue
                    if item.price_paise > budget:
                        over_budget_items += 1
                        continue

                    nutrition = self._nutrition.assess_item(item)
                    if not _is_meal_candidate(item, nutrition):
                        light_items += 1
                        continue

                    scored = _score_item(
                        restaurant,
                        item,
                        nutrition,
                        active_goal,
                        budget,
                    )
                    if best is None or _rank_key(scored) < _rank_key(best):
                        best = scored

            if best is not None:
                picks.append(best)

        picks.sort(key=_rank_key)
        plan = MealPlan(
            meals=[
                PlanMeal(number=index + 1, pick=pick)
                for index, pick in enumerate(picks[:PLAN_MEAL_COUNT])
            ],
            daily_calorie_target=calories_target,
            daily_protein_target=protein_target,
            meal_budget_paise=budget,
        )

        return DecisionResult(
            address=address,
            addresses=addresses,
            picks=picks,
            plan=plan,
            goal=active_goal,
            meal_budget_paise=budget,
            daily_calorie_target=calories_target,
            daily_protein_target=protein_target,
            considered_items=considered_items,
            over_budget_items=over_budget_items,
            light_items=light_items,
            restaurant_count=len(restaurants),
        )


def _is_meal_candidate(item: MenuItem, nutrition: NutritionAssessment) -> bool:
    category = normalize_name(item.category)
    if any(hint in category for hint in NON_MEAL_CATEGORY_HINTS):
        return False
    return nutrition.facts.calories_kcal >= MIN_PLATE_CALORIES_KCAL


def _score_item(
    restaurant: RestaurantSummary,
    item: MenuItem,
    nutrition: NutritionAssessment,
    goal: MealGoal,
    budget_paise: int,
) -> ScoredItem:
    budget_score = _clamp(1 - (item.price_paise / budget_paise) if budget_paise > 0 else 0.0)
    protein_score = (
        _clamp(nutrition.facts.protein_g / goal.protein_g) if goal.protein_g > 0 else 0.0
    )
    calorie_target = max(goal.calories_kcal, 1)
    calorie_score = _clamp(1 - abs(nutrition.facts.calories_kcal - calorie_target) / calorie_target)
    quality_score = _clamp((restaurant.rating or DEFAULT_RATING) / 5)

    breakdown = (
        ScorePart("Budget", round(budget_score * BUDGET_WEIGHT * 100)),
        ScorePart("Protein", round(protein_score * PROTEIN_WEIGHT * 100)),
        ScorePart("Calories", round(calorie_score * CALORIE_WEIGHT * 100)),
        ScorePart("Rating", round(quality_score * QUALITY_WEIGHT * 100)),
    )

    return ScoredItem(
        restaurant=restaurant,
        item=item,
        nutrition=nutrition,
        score=sum(part.points for part in breakdown),
        breakdown=breakdown,
        budget_delta_paise=budget_paise - item.price_paise,
        calorie_delta_kcal=nutrition.facts.calories_kcal - calorie_target,
        protein_delta_g=nutrition.facts.protein_g - goal.protein_g,
        reasons=_reasons(item, nutrition, goal, budget_paise),
    )


def _reasons(
    item: MenuItem,
    nutrition: NutritionAssessment,
    goal: MealGoal,
    budget_paise: int,
) -> tuple[str, ...]:
    reasons: list[str] = []

    delta = budget_paise - item.price_paise
    if delta > 0:
        reasons.append(f"{format_rupees(delta)} under budget")
    else:
        reasons.append("At your budget limit")

    protein_pct = _percent(nutrition.facts.protein_g, goal.protein_g)
    if protein_pct >= 100:
        reasons.append("Meets your protein goal")
    elif protein_pct >= 60:
        reasons.append(f"{protein_pct}% of your protein goal")
    else:
        reasons.append(f"Light on protein ({protein_pct}% of goal)")

    calorie_pct = _percent(nutrition.facts.calories_kcal, goal.calories_kcal)
    if 85 <= calorie_pct <= 115:
        reasons.append("Close to your calorie goal")
    else:
        reasons.append(f"{calorie_pct}% of your calorie goal")

    return tuple(reasons)


def _rank_key(scored: ScoredItem) -> tuple[int, float, int, str]:
    return (
        -scored.score,
        -scored.protein_g,
        scored.price_paise,
        scored.restaurant.name,
    )


def _progress(value: float, target: float) -> int:
    if target <= 0:
        return 0
    return min(round(value / target * 100), 100)


def _percent(value: float, target: float) -> int:
    if target <= 0:
        return 0
    return round(value / target * 100)


def _clamp(value: float) -> float:
    return min(max(value, 0.0), 1.0)
