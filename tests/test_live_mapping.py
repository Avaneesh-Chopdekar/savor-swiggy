"""Stage A0 live-payload mapping tests (fixtures shaped by official schemas).

These payloads mirror the documented Swiggy Food output schemas for
``get_addresses``, ``search_restaurants``, and ``get_restaurant_menu``. They
exercise the deliberate assumptions in ``live_mapping`` — most importantly
that integer menu prices are paise — which must be re-verified on the first
staging call.
"""

from __future__ import annotations

from app.adapters.swiggy.live_mapping import (
    parse_addresses,
    parse_menu,
    parse_restaurants,
    tool_data,
)

ADDRESSES_PAYLOAD = {
    "addresses": [
        {
            "id": "addr_home_live",
            "addressLine": "12th Main, Indiranagar, Bengaluru 560038",
            "phoneNumber": "+91 90000 00000",
            "addressCategory": "Home",
        },
        {
            "id": "addr_work_live",
            "addressLine": "80 Feet Road, Koramangala",
            "phoneNumber": "+91 90000 00000",
            "addressCategory": "Work",
            "addressTag": "Office",
        },
        {
            "addressLine": "Entry without an id is skipped",
            "addressCategory": "Other",
        },
    ],
    "pagination": {"page": 1, "pageSize": 10, "total": 3, "totalPages": 1, "hasMore": False},
    "resolution": {
        "defaultAddressId": "addr_work_live",
        "resolutionSource": "ranked_saved_address",
        "needsUserClarification": True,
        "candidateAddressIds": ["addr_home_live", "addr_work_live"],
    },
}

RESTAURANTS_PAYLOAD = {
    "restaurants": [
        {
            "id": "rest_open_1",
            "name": "Open Place",
            "cuisines": ["North Indian", "Mughlai"],
            "avgRating": 4.3,
            "costForTwo": "₹1,200 for two",
            "areaName": "Indiranagar",
            "deliveryTimeMinutes": 32,
            "veg": True,
            "imageUrl": "https://example.invalid/open.jpg",
            "availabilityStatus": "OPEN",
        },
        {
            "id": "rest_closed_1",
            "name": "Closed Place",
            "cuisines": ["Pizza"],
            "avgRating": 4.0,
            "costForTwo": "₹600 for two",
            "areaName": "Koramangala",
            "deliveryTimeMinutes": 28,
            "availabilityStatus": "CLOSED",
        },
        {
            "name": "No Identifier",
            "cuisines": [],
            "availabilityStatus": "OPEN",
        },
    ],
    "dishes": [],
}

MENU_PAYLOAD = {
    "restaurant": {
        "id": "rest_open_1",
        "name": "Open Place",
        "city": "Bengaluru",
        "areaName": "Indiranagar",
        "cuisines": ["North Indian", "Mughlai"],
        "avgRating": 4.3,
        "costForTwoMessage": "₹1,200 for two",
        "deliveryTime": 32,
        "imageUrl": "https://example.invalid/open.jpg",
    },
    "categories": [
        {
            "title": "Recommended",
            "items": [
                {
                    "id": "item_paneer_tikka",
                    "name": "Paneer Tikka",
                    "description": "Char-grilled cottage-cheese skewers.",
                    "price": 24900,
                    "inStock": 1,
                    "isVeg": True,
                    "isBestseller": True,
                }
            ],
        },
        {
            "title": "Mains",
            "subcategories": [
                {
                    "title": "Breads",
                    "items": [
                        {
                            "id": "item_naan",
                            "name": "Butter Naan",
                            "price": 4900,
                            "inStock": 0,
                            "isVeg": True,
                        }
                    ],
                },
                {
                    "title": "Rice",
                    "items": [
                        {
                            "id": "item_biryani",
                            "name": "House Biryani",
                            "price": 19950,
                            "isVeg": False,
                        }
                    ],
                },
            ],
        },
    ],
    "totalCategories": 2,
    "page": 1,
    "pageSize": 5,
    "hasMore": False,
}


def test_tool_data_unwraps_envelope_and_passes_bare_payloads() -> None:
    assert tool_data(MENU_PAYLOAD) is MENU_PAYLOAD
    wrapped = {"success": True, "data": MENU_PAYLOAD, "message": "ok"}
    assert tool_data(wrapped) is MENU_PAYLOAD


def test_parse_addresses_maps_category_resolution_and_pincode() -> None:
    addresses = parse_addresses(ADDRESSES_PAYLOAD)

    assert [address.id for address in addresses] == ["addr_home_live", "addr_work_live"]
    home, work = addresses
    assert home.label == "Home"
    assert home.is_default is False
    assert home.pincode == "560038"
    assert home.latitude is None and home.longitude is None
    assert work.is_default is True
    assert work.pincode == ""


def test_parse_addresses_accepts_the_envelope_shape() -> None:
    wrapped = {"success": True, "data": ADDRESSES_PAYLOAD}
    assert [a.id for a in parse_addresses(wrapped)] == [
        "addr_home_live",
        "addr_work_live",
    ]


def test_parse_restaurants_skips_closed_and_idless_entries_by_default() -> None:
    restaurants = parse_restaurants(RESTAURANTS_PAYLOAD)

    assert [r.id for r in restaurants] == ["rest_open_1"]
    restaurant = restaurants[0]
    assert restaurant.name == "Open Place"
    assert restaurant.rating == 4.3
    assert restaurant.cost_for_two_paise == 120_000
    assert restaurant.area == "Indiranagar"
    assert restaurant.city == ""
    assert restaurant.veg_only is True
    assert restaurant.delivery_time_min == 32


def test_parse_restaurants_can_include_unavailable_when_asked() -> None:
    restaurants = parse_restaurants(RESTAURANTS_PAYLOAD, include_unavailable=True)

    assert [r.id for r in restaurants] == ["rest_open_1", "rest_closed_1"]
    assert restaurants[1].cost_for_two_paise == 60_000


def test_parse_menu_maps_restaurant_and_flat_category() -> None:
    menu = parse_menu(MENU_PAYLOAD)

    assert menu.restaurant.id == "rest_open_1"
    assert menu.restaurant.cost_for_two_paise == 120_000
    assert menu.restaurant.delivery_time_min == 32
    assert [section.name for section in menu.sections] == [
        "Recommended",
        "Mains · Breads",
        "Mains · Rice",
    ]

    tikka = menu.sections[0].items[0]
    assert tikka.id == "item_paneer_tikka"
    assert tikka.restaurant_id == "rest_open_1"
    assert tikka.category == "Recommended"
    assert tikka.price_paise == 24_900
    assert tikka.veg is True
    assert tikka.available is True
    assert tikka.tags == ["bestseller"]


def test_parse_menu_flattens_nested_categories_and_stock_flags() -> None:
    menu = parse_menu(MENU_PAYLOAD)

    naan = menu.sections[1].items[0]
    assert naan.name == "Butter Naan"
    assert naan.available is False  # inStock: 0
    assert naan.category == "Mains · Breads"

    biryani = menu.sections[2].items[0]
    assert biryani.price_paise == 19_950
    assert biryani.veg is False
    assert biryani.available is True  # inStock absent defaults to available


def test_parse_menu_accepts_envelope_and_requested_restaurant_id() -> None:
    payload = {"success": True, "data": MENU_PAYLOAD}
    menu = parse_menu(payload, restaurant_id="rest_open_1")

    assert menu.restaurant.id == "rest_open_1"
    assert menu.item_count == 3


def test_decimal_menu_price_is_treated_as_rupees() -> None:
    payload = {
        "restaurant": {"id": "r1", "name": "Place"},
        "categories": [
            {
                "title": "Mains",
                "items": [{"id": "i1", "name": "Dish", "price": 249.0}],
            }
        ],
    }

    menu = parse_menu(payload)

    assert menu.sections[0].items[0].price_paise == 24_900
