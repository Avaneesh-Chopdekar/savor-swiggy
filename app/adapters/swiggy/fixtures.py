"""Locally generated Swiggy fixtures.

MOCK DATA ONLY. These records are hand-written for development and demos. They
are not real restaurants, prices, availability, or delivery estimates.
"""

from __future__ import annotations

from app.adapters.swiggy.dto import (
    Address,
    MenuItem,
    MenuSection,
    RestaurantMenu,
    RestaurantSummary,
)

MOCK_DATA_NOTICE = (
    "Locally generated demo data. Not real Swiggy restaurants, prices, or availability."
)

ADDRESSES: tuple[Address, ...] = (
    Address(
        id="addr_home",
        label="Home",
        line1="12th Main, Indiranagar",
        line2="Near Indiranagar Metro",
        city="Bengaluru",
        pincode="560038",
        latitude=12.9719,
        longitude=77.6412,
        is_default=True,
    ),
    Address(
        id="addr_work",
        label="Work",
        line1="80 Feet Road, Koramangala 4th Block",
        city="Bengaluru",
        pincode="560034",
        latitude=12.9352,
        longitude=77.6245,
    ),
)

RESTAURANTS: tuple[RestaurantSummary, ...] = (
    RestaurantSummary(
        id="rest_dosa_junction",
        name="Dosa Junction",
        cuisines=["South Indian", "Breakfast"],
        area="Indiranagar",
        city="Bengaluru",
        rating=4.4,
        cost_for_two_paise=25_000,
        veg_only=True,
        delivery_time_min=24,
    ),
    RestaurantSummary(
        id="rest_protein_pantry",
        name="Protein Pantry",
        cuisines=["Healthy", "Continental"],
        area="Koramangala",
        city="Bengaluru",
        rating=4.3,
        cost_for_two_paise=40_000,
        veg_only=False,
        delivery_time_min=32,
    ),
    RestaurantSummary(
        id="rest_pocket_pulao",
        name="Pocket Pulao",
        cuisines=["North Indian", "Biryani", "Comfort food"],
        area="Domlur",
        city="Bengaluru",
        rating=4.1,
        cost_for_two_paise=22_000,
        veg_only=True,
        delivery_time_min=28,
    ),
)

_RESTAURANTS_BY_ID = {restaurant.id: restaurant for restaurant in RESTAURANTS}


def _item(
    restaurant_id: str,
    item_id: str,
    name: str,
    category: str,
    price_paise: int,
    *,
    veg: bool,
    description: str | None = None,
    tags: tuple[str, ...] = (),
) -> MenuItem:
    return MenuItem(
        id=item_id,
        restaurant_id=restaurant_id,
        name=name,
        description=description,
        category=category,
        price_paise=price_paise,
        veg=veg,
        available=True,
        tags=list(tags),
    )


MENUS: dict[str, RestaurantMenu] = {
    "rest_dosa_junction": RestaurantMenu(
        restaurant=_RESTAURANTS_BY_ID["rest_dosa_junction"],
        sections=[
            MenuSection(
                name="Dosas",
                items=[
                    _item(
                        "rest_dosa_junction",
                        "item_ghee_podi_dosa",
                        "Ghee Podi Dosa",
                        "Dosas",
                        14_900,
                        veg=True,
                        description="Crisp dosa finished with ghee and house podi.",
                        tags=("bestseller", "budget"),
                    ),
                    _item(
                        "rest_dosa_junction",
                        "item_masala_dosa",
                        "Masala Dosa",
                        "Dosas",
                        12_900,
                        veg=True,
                        description="Classic potato masala with coconut chutney and sambar.",
                        tags=("budget",),
                    ),
                ],
            ),
            MenuSection(
                name="Tiffin",
                items=[
                    _item(
                        "rest_dosa_junction",
                        "item_idli_vada",
                        "Idli Vada Combo",
                        "Tiffin",
                        9_900,
                        veg=True,
                        description="Two idlis, one medu vada, chutney and sambar.",
                        tags=("budget", "light"),
                    )
                ],
            ),
            MenuSection(
                name="Drinks",
                items=[
                    _item(
                        "rest_dosa_junction",
                        "item_filter_coffee",
                        "Filter Coffee",
                        "Drinks",
                        4_900,
                        veg=True,
                        description="Strong South Indian filter coffee.",
                    )
                ],
            ),
        ],
    ),
    "rest_protein_pantry": RestaurantMenu(
        restaurant=_RESTAURANTS_BY_ID["rest_protein_pantry"],
        sections=[
            MenuSection(
                name="Power bowls",
                items=[
                    _item(
                        "rest_protein_pantry",
                        "item_chicken_bowl",
                        "Grilled Chicken Bowl",
                        "Power bowls",
                        29_900,
                        veg=False,
                        description="Grilled chicken, brown rice, greens, and yogurt dressing.",
                        tags=("high-protein", "bestseller"),
                    ),
                    _item(
                        "rest_protein_pantry",
                        "item_paneer_bowl",
                        "Paneer Power Bowl",
                        "Power bowls",
                        26_900,
                        veg=True,
                        description="Tandoori paneer, millet, chickpeas, and mint chutney.",
                        tags=("high-protein", "vegetarian"),
                    ),
                ],
            ),
            MenuSection(
                name="All-day breakfast",
                items=[
                    _item(
                        "rest_protein_pantry",
                        "item_egg_white_scramble",
                        "Egg White Scramble",
                        "All-day breakfast",
                        19_900,
                        veg=False,
                        description="Egg whites, sourdough, cherry tomatoes, and herbs.",
                        tags=("high-protein",),
                    ),
                    _item(
                        "rest_protein_pantry",
                        "item_pb_toast",
                        "Peanut Butter Toast",
                        "All-day breakfast",
                        14_900,
                        veg=True,
                        description="Sourdough, natural peanut butter, and banana.",
                        tags=("quick", "vegetarian"),
                    ),
                ],
            ),
        ],
    ),
    "rest_pocket_pulao": RestaurantMenu(
        restaurant=_RESTAURANTS_BY_ID["rest_pocket_pulao"],
        sections=[
            MenuSection(
                name="Comfort plates",
                items=[
                    _item(
                        "rest_pocket_pulao",
                        "item_rajma_chawal",
                        "Rajma Chawal",
                        "Comfort plates",
                        13_900,
                        veg=True,
                        description="Slow-cooked rajma with steamed rice and onion salad.",
                        tags=("budget", "comfort"),
                    ),
                    _item(
                        "rest_pocket_pulao",
                        "item_veg_pulao",
                        "Veg Pulao",
                        "Comfort plates",
                        14_900,
                        veg=True,
                        description="Fragrant rice with seasonal vegetables and raita.",
                        tags=("budget",),
                    ),
                    _item(
                        "rest_pocket_pulao",
                        "item_jeera_rice_dal",
                        "Jeera Rice + Dal",
                        "Comfort plates",
                        12_900,
                        veg=True,
                        description="Jeera rice with yellow dal and pickle.",
                        tags=("budget", "light"),
                    ),
                ],
            ),
            MenuSection(
                name="Sides",
                items=[
                    _item(
                        "rest_pocket_pulao",
                        "item_curd_rice",
                        "Curd Rice",
                        "Sides",
                        9_900,
                        veg=True,
                        description="Cooling curd rice with tempering.",
                        tags=("light", "budget"),
                    )
                ],
            ),
        ],
    ),
}
