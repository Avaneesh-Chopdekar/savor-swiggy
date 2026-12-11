"""Discovery page, HTMX partial, and menu route tests."""

from __future__ import annotations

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


def test_unknown_restaurant_uses_the_404_template(client: TestClient) -> None:
    response = client.get("/restaurants/rest_missing")

    assert response.status_code == 404
    assert "This plate is empty." in response.text
