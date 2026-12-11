"""Recipe templates and heuristic fallbacks for dish-level nutrition.

Two deliberately separate strategies keep provenance honest:

* Recipe templates map a named dish to weighed ingredients from the reference
  table. These produce IFCT-derived estimates with medium/high confidence.
* Heuristic profiles use a coarse macro assumption for an unfamiliar dish. These
  produce clearly-labelled estimates with low confidence and a wide range.

Neither strategy claims lab verification.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.text import contains_phrase, normalize_name
from app.domain import Confidence, NutritionFacts


@dataclass(frozen=True, slots=True)
class RecipeIngredient:
    """One weighed ingredient in a recipe template."""

    food_id: str
    grams: float


@dataclass(frozen=True, slots=True)
class RecipeTemplate:
    """A dish name mapped to a weighed ingredient list."""

    id: str
    label: str
    keywords: tuple[str, ...]
    ingredients: tuple[RecipeIngredient, ...]
    confidence: Confidence
    serving_note: str


@dataclass(frozen=True, slots=True)
class HeuristicProfile:
    """A coarse per-serving macro assumption for an unfamiliar dish."""

    id: str
    label: str
    keywords: tuple[str, ...]
    facts: NutritionFacts
    portion_note: str


def _ingredient(food_id: str, grams: float) -> RecipeIngredient:
    return RecipeIngredient(food_id=food_id, grams=grams)


RECIPE_TEMPLATES: tuple[RecipeTemplate, ...] = (
    RecipeTemplate(
        id="recipe_ghee_podi_dosa",
        label="Ghee podi dosa",
        keywords=("ghee podi dosa", "podi dosa", "ghee dosa", "dosa"),
        ingredients=(
            _ingredient("dosa_plain", 120),
            _ingredient("ghee", 8),
            _ingredient("podi_powder", 6),
        ),
        confidence=Confidence.MEDIUM,
        serving_note="One large dosa with ghee and podi.",
    ),
    RecipeTemplate(
        id="recipe_masala_dosa",
        label="Masala dosa plate",
        keywords=("masala dosa", "dosa"),
        ingredients=(
            _ingredient("dosa_plain", 120),
            _ingredient("potato_boiled", 100),
            _ingredient("coconut_chutney", 40),
            _ingredient("sambar", 100),
        ),
        confidence=Confidence.MEDIUM,
        serving_note="One dosa with potato masala, chutney, and sambar.",
    ),
    RecipeTemplate(
        id="recipe_idli_vada",
        label="Idli vada combo",
        keywords=("idli vada", "idli", "vada"),
        ingredients=(
            _ingredient("idli", 120),
            _ingredient("vada_medu", 50),
            _ingredient("coconut_chutney", 30),
            _ingredient("sambar", 100),
        ),
        confidence=Confidence.MEDIUM,
        serving_note="Two idlis, one vada, chutney, and sambar.",
    ),
    RecipeTemplate(
        id="recipe_filter_coffee",
        label="Filter coffee",
        keywords=("filter coffee", "coffee"),
        ingredients=(_ingredient("coffee_milk_sweetened", 200),),
        confidence=Confidence.HIGH,
        serving_note="One 200 ml cup with milk and sugar.",
    ),
    RecipeTemplate(
        id="recipe_chicken_bowl",
        label="Grilled chicken power bowl",
        keywords=("grilled chicken bowl", "chicken bowl", "chicken"),
        ingredients=(
            _ingredient("chicken_breast_cooked", 150),
            _ingredient("rice_brown_cooked", 150),
            _ingredient("mixed_greens", 80),
            _ingredient("curd", 50),
            _ingredient("sunflower_oil", 5),
        ),
        confidence=Confidence.MEDIUM,
        serving_note="One bowl with chicken, brown rice, greens, and dressing.",
    ),
    RecipeTemplate(
        id="recipe_paneer_bowl",
        label="Paneer power bowl",
        keywords=("paneer power bowl", "paneer bowl", "paneer"),
        ingredients=(
            _ingredient("paneer", 100),
            _ingredient("millet_cooked", 150),
            _ingredient("chickpeas_cooked", 80),
            _ingredient("mint_chutney", 30),
            _ingredient("sunflower_oil", 5),
        ),
        confidence=Confidence.MEDIUM,
        serving_note="One bowl with paneer, millet, chickpeas, and chutney.",
    ),
    RecipeTemplate(
        id="recipe_egg_white_scramble",
        label="Egg white scramble",
        keywords=("egg white scramble", "egg white", "scramble"),
        ingredients=(
            _ingredient("egg_white", 180),
            _ingredient("sourdough", 60),
            _ingredient("cherry_tomato", 50),
            _ingredient("sunflower_oil", 5),
        ),
        confidence=Confidence.MEDIUM,
        serving_note="Egg whites with one slice of sourdough and tomatoes.",
    ),
    RecipeTemplate(
        id="recipe_peanut_butter_toast",
        label="Peanut butter toast",
        keywords=("peanut butter toast", "peanut butter", "pb toast"),
        ingredients=(
            _ingredient("sourdough", 60),
            _ingredient("peanut_butter", 30),
            _ingredient("banana", 80),
        ),
        confidence=Confidence.MEDIUM,
        serving_note="One slice of sourdough with peanut butter and banana.",
    ),
    RecipeTemplate(
        id="recipe_rajma_chawal",
        label="Rajma chawal",
        keywords=("rajma chawal", "rajma"),
        ingredients=(
            _ingredient("rajma_cooked", 150),
            _ingredient("rice_cooked", 200),
            _ingredient("onion", 30),
            _ingredient("sunflower_oil", 5),
        ),
        confidence=Confidence.MEDIUM,
        serving_note="One plate of rajma with steamed rice and onion salad.",
    ),
    RecipeTemplate(
        id="recipe_veg_pulao",
        label="Vegetable pulao",
        keywords=("veg pulao", "vegetable pulao", "pulao"),
        ingredients=(
            _ingredient("rice_cooked", 200),
            _ingredient("mixed_vegetables", 100),
            _ingredient("sunflower_oil", 10),
            _ingredient("curd", 50),
        ),
        confidence=Confidence.MEDIUM,
        serving_note="One plate of pulao with raita.",
    ),
    RecipeTemplate(
        id="recipe_jeera_rice_dal",
        label="Jeera rice with dal",
        keywords=("jeera rice dal", "jeera rice", "dal"),
        ingredients=(
            _ingredient("rice_cooked", 180),
            _ingredient("moong_dal_cooked", 150),
            _ingredient("ghee", 5),
            _ingredient("pickle", 10),
        ),
        confidence=Confidence.MEDIUM,
        serving_note="One plate of jeera rice with dal and pickle.",
    ),
    RecipeTemplate(
        id="recipe_curd_rice",
        label="Curd rice",
        keywords=("curd rice", "curd"),
        ingredients=(
            _ingredient("rice_cooked", 150),
            _ingredient("curd", 100),
            _ingredient("sunflower_oil", 3),
            _ingredient("cumin_seeds", 1),
        ),
        confidence=Confidence.MEDIUM,
        serving_note="One bowl of curd rice with tempering.",
    ),
)


HEURISTIC_PROFILES: tuple[HeuristicProfile, ...] = (
    HeuristicProfile(
        id="heuristic_drink",
        label="Sweetened beverage",
        keywords=("coffee", "tea", "latte", "shake", "juice", "drink", "beverage"),
        facts=NutritionFacts(
            calories_kcal=90,
            protein_g=3.0,
            carbs_g=12.0,
            fat_g=3.0,
            fiber_g=0.0,
        ),
        portion_note="Assumed 200 ml sweetened milk-based drink.",
    ),
    HeuristicProfile(
        id="heuristic_bread",
        label="Bread or sandwich plate",
        keywords=("sandwich", "toast", "burger", "wrap", "roll", "bread"),
        facts=NutritionFacts(
            calories_kcal=320,
            protein_g=12.0,
            carbs_g=40.0,
            fat_g=12.0,
            fiber_g=4.0,
        ),
        portion_note="Assumed one stuffed bread serving.",
    ),
    HeuristicProfile(
        id="heuristic_rice",
        label="Rice plate or thali",
        keywords=("rice", "pulao", "biryani", "chawal", "thali", "combo"),
        facts=NutritionFacts(
            calories_kcal=520,
            protein_g=13.0,
            carbs_g=85.0,
            fat_g=13.0,
            fiber_g=6.0,
        ),
        portion_note="Assumed one full rice plate with a side.",
    ),
    HeuristicProfile(
        id="heuristic_south_indian",
        label="South Indian tiffin plate",
        keywords=("dosa", "idli", "vada", "uttapam", "pongal", "upma"),
        facts=NutritionFacts(
            calories_kcal=380,
            protein_g=10.0,
            carbs_g=58.0,
            fat_g=12.0,
            fiber_g=5.0,
        ),
        portion_note="Assumed one tiffin serving with chutney.",
    ),
    HeuristicProfile(
        id="heuristic_protein_bowl",
        label="Protein bowl or salad",
        keywords=("bowl", "salad", "protein", "grill"),
        facts=NutritionFacts(
            calories_kcal=480,
            protein_g=30.0,
            carbs_g=45.0,
            fat_g=18.0,
            fiber_g=8.0,
        ),
        portion_note="Assumed one grain-and-protein bowl.",
    ),
    HeuristicProfile(
        id="heuristic_curry",
        label="Curry or masala plate",
        keywords=("curry", "masala", "dal", "sabzi", "paneer", "kofta"),
        facts=NutritionFacts(
            calories_kcal=430,
            protein_g=18.0,
            carbs_g=40.0,
            fat_g=22.0,
            fiber_g=8.0,
        ),
        portion_note="Assumed one curry serving with a grain side.",
    ),
)


DEFAULT_HEURISTIC = HeuristicProfile(
    id="heuristic_default",
    label="Typical restaurant portion",
    keywords=(),
    facts=NutritionFacts(
        calories_kcal=450,
        protein_g=16.0,
        carbs_g=55.0,
        fat_g=18.0,
        fiber_g=6.0,
    ),
    portion_note="Assumed typical single-serve restaurant portion.",
)


def _best_match(text: str, entries: tuple[RecipeTemplate, ...] | tuple[HeuristicProfile, ...]):
    best: RecipeTemplate | HeuristicProfile | None = None
    best_score = -1
    for entry in entries:
        for keyword in entry.keywords:
            if contains_phrase(text, keyword):
                score = len(normalize_name(keyword))
                if score > best_score:
                    best = entry
                    best_score = score
    return best


def find_recipe(
    name: str,
    templates: tuple[RecipeTemplate, ...] = RECIPE_TEMPLATES,
) -> RecipeTemplate | None:
    """Return the most specific recipe template matching ``name``."""

    return _best_match(name, templates)


def find_heuristic(name: str, category: str = "") -> HeuristicProfile:
    """Return a heuristic profile, or the default when nothing matches."""

    profile = _best_match(f"{name} {category}", HEURISTIC_PROFILES)
    return profile or DEFAULT_HEURISTIC
