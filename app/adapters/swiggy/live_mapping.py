"""Mapping from live Swiggy MCP tool payloads to Savor DTOs.

Phase 6, Stage A0: a pure, fixture-tested translation layer — no transport,
no OAuth, and no network calls. The future live adapter (Stage A1/B) will
call the MCP tools and feed their structured payloads through these parsers,
so services and templates keep consuming the same DTOs the mock provides.

Deliberate mapping decisions (verify against staging on the first live call):

* Tool payloads may arrive bare or wrapped in the ``{success, data, message}``
  envelope; :func:`tool_data` unwraps one level when a ``data`` object exists.
* Live addresses have no city/pincode/coordinates: ``label`` comes from
  ``addressCategory``/``addressTag``, the pincode is extracted from the address
  line when it looks like an Indian PIN, and coordinates stay ``None``.
* ``costForTwo``/``costForTwoMessage`` are display strings (``"₹1,200 for
  two"``); the first number in the string is parsed as rupees. Unknown cost
  maps to 0 until staging confirms a better source.
* Menu item ``price`` follows Swiggy's paise convention when it is an integer
  (``24900`` → ₹249); a decimal float is treated as rupees (``249.0`` →
  ₹249). This assumption MUST be re-verified on the first staging menu call.
* Restaurants whose ``availabilityStatus`` is present and not ``OPEN`` are
  skipped by default, matching Swiggy's guidance to only surface open places.
* Entries without a usable ``id`` (or a restaurant without a name) are skipped
  rather than invented, because follow-up menu/cart calls need real IDs.
* Parsers handle one page each; pagination looping belongs to the transport.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.adapters.swiggy.dto import (
    Address,
    MenuItem,
    MenuSection,
    RestaurantMenu,
    RestaurantSummary,
)

__all__ = [
    "parse_addresses",
    "parse_menu",
    "parse_restaurants",
    "tool_data",
]

_NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
_PINCODE_RE = re.compile(r"\b\d{6}\b")


def tool_data(payload: Mapping[str, Any]) -> Mapping[str, Any]:
    """Return the inner ``data`` object of a tool payload, unwrapping envelopes."""

    data = payload.get("data")
    if isinstance(data, Mapping):
        return data
    return payload


def parse_addresses(payload: Mapping[str, Any]) -> list[Address]:
    """Map a ``get_addresses`` payload to Savor addresses."""

    data = tool_data(payload)
    resolution = data.get("resolution")
    default_id = ""
    if isinstance(resolution, Mapping):
        default_id = _text(resolution.get("defaultAddressId"))

    addresses: list[Address] = []
    for raw in _mapping_list(data.get("addresses")):
        address_id = _text(raw.get("id"))
        if not address_id:
            continue
        line = _text(raw.get("addressLine"))
        label = _text(raw.get("addressCategory")) or _text(raw.get("addressTag")) or "Saved address"
        pincode_match = _PINCODE_RE.search(line)
        addresses.append(
            Address(
                id=address_id,
                label=label,
                line1=line,
                city="",
                pincode=pincode_match.group(0) if pincode_match else "",
                latitude=None,
                longitude=None,
                is_default=address_id == default_id,
            )
        )
    return addresses


def parse_restaurants(
    payload: Mapping[str, Any],
    *,
    include_unavailable: bool = False,
) -> list[RestaurantSummary]:
    """Map a ``search_restaurants`` payload to Savor restaurant summaries."""

    data = tool_data(payload)
    restaurants: list[RestaurantSummary] = []
    for raw in _mapping_list(data.get("restaurants")):
        restaurant_id = _text(raw.get("id"))
        name = _text(raw.get("name"))
        if not restaurant_id or not name:
            continue
        status = _text(raw.get("availabilityStatus")).upper()
        if not include_unavailable and status and status != "OPEN":
            continue
        restaurants.append(
            RestaurantSummary(
                id=restaurant_id,
                name=name,
                cuisines=[_text(cuisine) for cuisine in _list(raw.get("cuisines"))],
                area=_text(raw.get("areaName")),
                city=_text(raw.get("city")),
                rating=_rating(raw.get("avgRating")),
                cost_for_two_paise=_cost_for_two_to_paise(raw.get("costForTwo")),
                veg_only=_as_bool(raw.get("veg"), default=False),
                delivery_time_min=_as_int(raw.get("deliveryTimeMinutes")),
                image_url=_text(raw.get("imageUrl")) or None,
            )
        )
    return restaurants


def parse_menu(
    payload: Mapping[str, Any],
    *,
    restaurant_id: str | None = None,
) -> RestaurantMenu:
    """Map one ``get_restaurant_menu`` page to a Savor menu."""

    data = tool_data(payload)
    raw_restaurant = data.get("restaurant")
    if not isinstance(raw_restaurant, Mapping):
        raw_restaurant = {}

    resolved_id = _text(raw_restaurant.get("id")) or (restaurant_id or "")
    restaurant = RestaurantSummary(
        id=resolved_id,
        name=_text(raw_restaurant.get("name")) or resolved_id or "Restaurant",
        cuisines=[_text(cuisine) for cuisine in _list(raw_restaurant.get("cuisines"))],
        area=_text(raw_restaurant.get("areaName")),
        city=_text(raw_restaurant.get("city")),
        rating=_rating(raw_restaurant.get("avgRating")),
        cost_for_two_paise=_cost_for_two_to_paise(
            raw_restaurant.get("costForTwoMessage") or raw_restaurant.get("costForTwo")
        ),
        veg_only=_as_bool(raw_restaurant.get("veg"), default=False),
        delivery_time_min=_as_int(raw_restaurant.get("deliveryTime")),
        image_url=_text(raw_restaurant.get("imageUrl")) or None,
    )

    sections: list[MenuSection] = []
    for category in _mapping_list(data.get("categories")):
        subcategories = category.get("subcategories")
        if isinstance(subcategories, list):
            parent_title = _text(category.get("title"))
            for subcategory in subcategories:
                if not isinstance(subcategory, Mapping):
                    continue
                sub_title = _text(subcategory.get("title"))
                title = f"{parent_title} · {sub_title}" if parent_title else sub_title
                sections.append(_menu_section(title, subcategory.get("items"), resolved_id))
        else:
            sections.append(
                _menu_section(
                    _text(category.get("title")),
                    category.get("items"),
                    resolved_id,
                )
            )

    return RestaurantMenu(restaurant=restaurant, sections=sections)


def _menu_section(
    title: str,
    raw_items: Any,
    restaurant_id: str,
) -> MenuSection:
    items: list[MenuItem] = []
    for raw in _mapping_list(raw_items):
        item_id = _text(raw.get("id"))
        name = _text(raw.get("name"))
        if not item_id or not name:
            continue
        tags: list[str] = []
        if _as_bool(raw.get("isBestseller"), default=False):
            tags.append("bestseller")
        items.append(
            MenuItem(
                id=item_id,
                restaurant_id=restaurant_id,
                name=name,
                description=_text(raw.get("description")) or None,
                category=title or "Menu",
                price_paise=_price_to_paise(raw.get("price")),
                veg=_as_bool(raw.get("isVeg"), default=False),
                available=_as_bool(raw.get("inStock"), default=True),
                tags=tags,
            )
        )
    return MenuSection(name=title or "Menu", items=items)


def _mapping_list(value: Any) -> list[Mapping[str, Any]]:
    if not isinstance(value, list):
        return []
    return [entry for entry in value if isinstance(entry, Mapping)]


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _as_bool(value: Any, *, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return _text(value).casefold() in {"true", "1", "yes", "open", "in stock", "in_stock"}


def _as_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    text = _text(value)
    return int(text) if text.isdigit() else None


def _rating(value: Any) -> float | None:
    try:
        rating = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return rating if 0 <= rating <= 5 else None


def _cost_for_two_to_paise(value: Any) -> int:
    if value is None or isinstance(value, bool):
        return 0
    if isinstance(value, (int, float)):
        return max(round(float(value) * 100), 0)
    match = _NUMBER_RE.search(str(value))
    if match is None:
        return 0
    rupees = float(match.group(0).replace(",", ""))
    return max(round(rupees * 100), 0)


def _price_to_paise(value: Any) -> int:
    """Convert a live menu price to paise (see module docstring assumptions)."""

    if value is None or isinstance(value, bool):
        return 0
    if isinstance(value, float):
        return max(round(value * 100), 0)
    if isinstance(value, int):
        return max(value, 0)
    text = str(value).replace(",", "").strip()
    try:
        parsed = float(text)
    except ValueError:
        return 0
    if "." in text:
        return max(round(parsed * 100), 0)
    return max(int(parsed), 0)
