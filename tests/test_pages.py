"""HTML page and partial tests."""

from __future__ import annotations

import re

from fastapi.testclient import TestClient


def test_home_renders_the_foundation_shell(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert "Savor" in response.text
    assert "Phase 5 · Safe ordering online" in response.text
    assert "Mock data" in response.text
    assert "Good food." in response.text
    assert "Plan my day" in response.text


def _mobile_nav_class(html: str, label: str) -> str:
    match = re.search(rf'class="([^"]*)"\s+aria-label="{label}"', html)
    assert match, f"mobile nav link {label!r} missing"
    return match.group(1)


def test_mobile_navbar_highlights_only_the_current_page(client: TestClient) -> None:
    decide_page = client.get("/decide")
    assert "btn-primary" in _mobile_nav_class(decide_page.text, "Day plan")
    discover_class = _mobile_nav_class(decide_page.text, "Discover restaurants")
    assert "btn-ghost" in discover_class
    assert "btn-primary" not in discover_class

    discover_page = client.get("/discover")
    assert "btn-primary" in _mobile_nav_class(discover_page.text, "Discover restaurants")
    assert "btn-ghost" in _mobile_nav_class(discover_page.text, "Day plan")

    home_page = client.get("/")
    assert "btn-ghost" in _mobile_nav_class(home_page.text, "Discover restaurants")


def test_nutrition_method_page_explains_provenance(client: TestClient) -> None:
    response = client.get("/nutrition")

    assert response.status_code == 200
    assert "Nutrition you can question." in response.text
    assert "IFCT-derived" in response.text
    assert "Estimated" in response.text
    assert "Verified" in response.text
    assert "not the complete" in response.text
    assert "recipe templates" in response.text
    assert "Active data source" in response.text
    assert "Same menu, different confidence" in response.text
    assert "Masala Dosa" in response.text
    assert "Chef's Seasonal Platter" in response.text or "Seasonal Platter" in response.text
    assert "Heuristic estimate" in response.text


def test_adapter_status_partial_is_mock_labelled(client: TestClient) -> None:
    response = client.get("/partials/adapter-status")

    assert response.status_code == 200
    assert "Mock Swiggy (local fixtures)" in response.text
    assert "No Swiggy account is contacted" in response.text
    assert "restaurant search" in response.text


def test_unknown_page_uses_the_404_template(client: TestClient) -> None:
    response = client.get("/this-page-does-not-exist")

    assert response.status_code == 404
    assert "This plate is empty." in response.text
