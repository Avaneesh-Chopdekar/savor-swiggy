"""Discovery page, HTMX partial, and menu route tests."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


def test_discover_page_renders_mock_restaurants(client: TestClient) -> None:
    response = client.get("/discover")

    assert response.status_code == 200
    assert "Find a meal that fits." in response.text
    assert "Dosa Junction" in response.text
    assert "Protein Pantry" in response.text
    assert "Pocket Pulao" in response.text
    assert "Mock data only" in response.text
    assert "Fits ₹300" in response.text
    assert response.cookies.get("savor_address_id") == "addr_home"


def test_diet_filter_hides_non_veg_restaurants(client: TestClient) -> None:
    response = client.get("/discover", params={"diet": "veg"})

    assert response.status_code == 200
    assert "Dosa Junction" in response.text
    assert "Pocket Pulao" in response.text
    assert "Protein Pantry" not in response.text


def test_budget_filter_hides_expensive_restaurants(client: TestClient) -> None:
    response = client.get("/discover", params={"budget": "15000"})

    assert response.status_code == 200
    assert "Dosa Junction" in response.text
    assert "Pocket Pulao" in response.text
    assert "Protein Pantry" not in response.text
    assert "hidden by budget" in response.text


def test_search_query_narrows_results(client: TestClient) -> None:
    response = client.get("/discover", params={"q": "pulao"})

    assert response.status_code == 200
    assert "Pocket Pulao" in response.text
    assert "Dosa Junction" not in response.text


def test_results_partial_is_a_fragment(client: TestClient) -> None:
    response = client.get("/discover/results", params={"diet": "veg"})

    assert response.status_code == 200
    assert "<html" not in response.text.lower()
    assert "Dosa Junction" in response.text
    assert "Protein Pantry" not in response.text


def test_address_selection_is_remembered_in_a_cookie(client: TestClient) -> None:
    response = client.get("/discover", params={"address": "addr_work"})

    assert response.status_code == 200
    assert response.cookies.get("savor_address_id") == "addr_work"
    assert "Results for Work" in response.text

    follow_up = client.get("/discover")
    assert "Results for Work" in follow_up.text


def test_unknown_address_falls_back_to_default(client: TestClient) -> None:
    response = client.get("/discover", params={"address": "addr_missing"})

    assert response.status_code == 200
    assert response.cookies.get("savor_address_id") == "addr_home"
    assert "Results for Home" in response.text


def test_menu_page_renders_items_with_budget_badges(client: TestClient) -> None:
    response = client.get("/restaurants/rest_dosa_junction")

    assert response.status_code == 200
    assert "Dosa Junction" in response.text
    assert "Ghee Podi Dosa" in response.text
    assert "Masala Dosa" in response.text
    assert "Within budget" in response.text
    assert "Mock menu" in response.text


def test_menu_page_shows_nutrition_with_provenance(client: TestClient) -> None:
    response = client.get("/restaurants/rest_dosa_junction")

    assert response.status_code == 200
    assert "kcal" in response.text
    assert "g protein" in response.text
    assert "IFCT-derived" in response.text
    assert "Estimate details" in response.text
    assert "Recipe template" in response.text
    assert "Nutrition is estimated and labelled as such." in response.text
    assert "4 recipe-based and 0 heuristic estimates" in response.text
    assert "How estimates work" in response.text


def test_menu_page_uses_heuristic_for_an_unmatched_item(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.adapters.swiggy import fixtures

    menu = fixtures.MENUS["rest_dosa_junction"].model_copy(deep=True)
    menu.sections[0].items[0] = (
        menu.sections[0].items[0].model_copy(update={"name": "Chef Special Platter"})
    )

    async def fake_get_restaurant_menu(restaurant_id: str):
        return menu

    monkeypatch.setattr(
        client.app.state.swiggy_client,
        "get_restaurant_menu",
        fake_get_restaurant_menu,
    )

    response = client.get("/restaurants/rest_dosa_junction")

    assert response.status_code == 200
    assert "Chef Special Platter" in response.text
    assert "Estimated" in response.text
    assert "Heuristic estimate" in response.text


def test_unknown_restaurant_uses_the_404_template(client: TestClient) -> None:
    response = client.get("/restaurants/rest_missing")

    assert response.status_code == 404
    assert "This plate is empty." in response.text
