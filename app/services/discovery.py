"""Business logic for address-aware restaurant discovery.

The Swiggy adapter supplies raw restaurants and menus. This service adds the
Savor-specific layer: per-person cost estimates, budget fit, ranking, and menu
annotations. Templates stay presentation-only as a result.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.adapters.swiggy.base import SwiggyClient
from app.adapters.swiggy.dto import Address, MenuItem, RestaurantSummary
from app.adapters.swiggy.errors import SwiggyNotFoundError
from app.domain import DEFAULT_MEAL_BUDGET_PAISE, NutritionAssessment, NutritionProvenance
from app.services.nutrition import NutritionService, NutritionSourceInfo

SortOrder = Literal["rating", "fastest", "cheapest"]
DIET_ANY = "any"
DIET_VEG = "veg"
SORT_ORDERS: tuple[SortOrder, ...] = ("rating", "fastest", "cheapest")
DIET_CHOICES: tuple[str, ...] = (DIET_ANY, DIET_VEG)


@dataclass(frozen=True, slots=True)
class RestaurantCard:
    """A restaurant plus the budget math Savor adds on top."""

    restaurant: RestaurantSummary
    estimated_cost_for_one_paise: int
    fits_budget: bool


@dataclass(frozen=True, slots=True)
class DiscoveryResult:
    """Everything the discovery page and results partial need to render."""

    address: Address
    addresses: list[Address]
    cards: list[RestaurantCard]
    query: str
    diet: str
    sort: SortOrder
    meal_budget_paise: int
    max_cost_for_one_paise: int | None
    matched_count: int

    @property
    def veg_only(self) -> bool:
        return self.diet == DIET_VEG

    @property
    def filtered_out_count(self) -> int:
        return max(self.matched_count - len(self.cards), 0)

    @property
    def budget_value(self) -> str:
        """The value the budget select should mark as selected."""

        if self.max_cost_for_one_paise is None:
            return "any"
        if self.max_cost_for_one_paise == self.meal_budget_paise:
            return "mine"
        return str(self.max_cost_for_one_paise)


@dataclass(frozen=True, slots=True)
class MenuItemView:
    item: MenuItem
    fits_budget: bool
    nutrition: NutritionAssessment


@dataclass(frozen=True, slots=True)
class MenuSectionView:
    name: str
    items: list[MenuItemView]


@dataclass(frozen=True, slots=True)
class MenuView:
    restaurant: RestaurantSummary
    sections: list[MenuSectionView]
    item_count: int
    fits_budget_count: int
    meal_budget_paise: int
    nutrition_source: NutritionSourceInfo
    nutrition_ifct_count: int
    nutrition_estimated_count: int


class DiscoveryService:
    """Address resolution, restaurant filtering, and menu preparation."""

    def __init__(self, client: SwiggyClient, nutrition: NutritionService) -> None:
        self._client = client
        self._nutrition = nutrition

    async def _load_addresses(self) -> list[Address]:
        addresses = await self._client.get_addresses()
        if not addresses:
            raise SwiggyNotFoundError("No delivery addresses are configured")
        return addresses

    @staticmethod
    def _pick_address(
        addresses: list[Address],
        requested_id: str | None,
    ) -> Address:
        if requested_id:
            for address in addresses:
                if address.id == requested_id:
                    return address
        for address in addresses:
            if address.is_default:
                return address
        return addresses[0]

    async def discover(
        self,
        *,
        address_id: str | None = None,
        query: str = "",
        veg_only: bool = False,
        max_cost_for_one_paise: int | None = None,
        sort: SortOrder = "rating",
        meal_budget_paise: int = DEFAULT_MEAL_BUDGET_PAISE,
    ) -> DiscoveryResult:
        """Search a delivery address and annotate results with budget fit."""

        addresses = await self._load_addresses()
        address = self._pick_address(addresses, address_id)
        restaurants = await self._client.search_restaurants(
            address.id,
            query or None,
            veg_only=veg_only,
        )

        cards = [
            RestaurantCard(
                restaurant=restaurant,
                estimated_cost_for_one_paise=restaurant.cost_for_two_paise // 2,
                fits_budget=(restaurant.cost_for_two_paise // 2) <= meal_budget_paise,
            )
            for restaurant in restaurants
        ]
        matched_count = len(cards)

        if max_cost_for_one_paise is not None:
            cards = [
                card
                for card in cards
                if card.estimated_cost_for_one_paise <= max_cost_for_one_paise
            ]

        sort_order: SortOrder = sort if sort in SORT_ORDERS else "rating"
        _sort_cards(cards, sort_order)

        return DiscoveryResult(
            address=address,
            addresses=addresses,
            cards=cards,
            query=query,
            diet=DIET_VEG if veg_only else DIET_ANY,
            sort=sort_order,
            meal_budget_paise=meal_budget_paise,
            max_cost_for_one_paise=max_cost_for_one_paise,
            matched_count=matched_count,
        )

    async def get_menu(
        self,
        restaurant_id: str,
        *,
        meal_budget_paise: int = DEFAULT_MEAL_BUDGET_PAISE,
    ) -> MenuView:
        """Load a menu and mark items that fit the viewer's meal budget."""

        menu = await self._client.get_restaurant_menu(restaurant_id)

        sections: list[MenuSectionView] = []
        item_count = 0
        fits_budget_count = 0
        ifct_count = 0
        estimated_count = 0
        for section in menu.sections:
            item_views: list[MenuItemView] = []
            for item in section.items:
                fits_budget = item.price_paise <= meal_budget_paise
                nutrition = self._nutrition.assess_item(item)
                if nutrition.provenance is NutritionProvenance.IFCT_DERIVED:
                    ifct_count += 1
                else:
                    estimated_count += 1
                item_count += 1
                fits_budget_count += int(fits_budget)
                item_views.append(
                    MenuItemView(
                        item=item,
                        fits_budget=fits_budget,
                        nutrition=nutrition,
                    )
                )
            sections.append(MenuSectionView(name=section.name, items=item_views))

        return MenuView(
            restaurant=menu.restaurant,
            sections=sections,
            item_count=item_count,
            fits_budget_count=fits_budget_count,
            meal_budget_paise=meal_budget_paise,
            nutrition_source=self._nutrition.source_info,
            nutrition_ifct_count=ifct_count,
            nutrition_estimated_count=estimated_count,
        )


def _sort_cards(cards: list[RestaurantCard], sort: SortOrder) -> None:
    if sort == "cheapest":
        cards.sort(
            key=lambda card: (
                card.estimated_cost_for_one_paise,
                -(card.restaurant.rating or 0),
                card.restaurant.name,
            )
        )
        return

    if sort == "fastest":
        cards.sort(
            key=lambda card: (
                card.restaurant.delivery_time_min is None,
                card.restaurant.delivery_time_min or 999,
                -(card.restaurant.rating or 0),
                card.restaurant.name,
            )
        )
        return

    cards.sort(
        key=lambda card: (
            -(card.restaurant.rating or 0),
            card.restaurant.delivery_time_min or 999,
            card.restaurant.name,
        )
    )
