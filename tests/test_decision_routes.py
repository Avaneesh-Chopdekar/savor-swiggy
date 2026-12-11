"""Decision page route tests."""

from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient

from app.config import Settings
from app.db.models import User, UserPreference
from app.db.session import create_db
from app.domain import DietType


def _seed_preferences(settings: Settings, **values: object) -> None:
    async def run() -> None:
        engine, session_factory = create_db(settings)
        try:
            async with session_factory() as session:
                user = User(display_name="Viewer")
                user.preferences = UserPreference(**values)
                session.add(user)
                await session.commit()
        finally:
            await engine.dispose()

    asyncio.run(run())


def test_decide_page_renders_a_ranked_plan(client: TestClient) -> None:
    response = client.get("/decide")

    assert response.status_code == 200
    assert "A plan, not a pile of options." in response.text
    assert "3-meal plan for Home" in response.text
    assert "Rajma Chawal" in response.text
    assert "Paneer Power Bowl" in response.text
    assert "Idli Vada Combo" in response.text
    assert "Score breakdown" in response.text
    assert "How a plate is scored" in response.text
    assert 'href="/decide"' in response.text
    assert response.cookies.get("savor_address_id") == "addr_home"


def test_decide_page_excludes_drinks_and_keeps_recipe_provenance(
    client: TestClient,
) -> None:
    response = client.get("/decide")

    assert response.status_code == 200
    assert "Filter Coffee" not in response.text
    assert "IFCT-derived" in response.text
    assert "not medical or dietary advice" in response.text


def test_high_protein_query_changes_the_protein_pick(client: TestClient) -> None:
    balanced = client.get("/decide")
    assert "Grilled Chicken Bowl" not in balanced.text

    response = client.get("/decide", params={"protein": 140})

    assert response.status_code == 200
    assert "Grilled Chicken Bowl" in response.text
    assert 'value="140"' in response.text


def test_goal_and_budget_overrides_render(client: TestClient) -> None:
    response = client.get(
        "/decide",
        params={"calories": "1600", "protein": "70", "budget": "200"},
    )

    assert response.status_code == 200
    assert 'value="1600"' in response.text
    assert 'value="70"' in response.text
    assert 'value="200"' in response.text
    assert "₹200" in response.text


def test_impossible_budget_shows_an_empty_state(client: TestClient) -> None:
    response = client.get("/decide", params={"budget": 20})

    assert response.status_code == 200
    assert "No plate fits this brief." in response.text
    assert "Try a ₹500 budget" in response.text
    assert "Score breakdown" not in response.text


def test_decide_page_remembers_the_selected_address(client: TestClient) -> None:
    response = client.get("/decide", params={"address": "addr_work"})

    assert response.status_code == 200
    assert response.cookies.get("savor_address_id") == "addr_work"
    assert "plan for Work" in response.text

    follow_up = client.get("/decide")
    assert "plan for Work" in follow_up.text


def test_saved_vegetarian_preference_hides_non_veg_restaurants(
    client: TestClient,
    test_settings: Settings,
) -> None:
    _seed_preferences(test_settings, diet_type=DietType.VEGETARIAN.value)

    response = client.get("/decide")

    assert response.status_code == 200
    assert "Dosa Junction" in response.text
    assert "Pocket Pulao" in response.text
    assert "Protein Pantry" not in response.text


def test_saved_budget_is_used_by_the_planner(
    client: TestClient,
    test_settings: Settings,
) -> None:
    _seed_preferences(test_settings, meal_budget_paise=10_000)

    response = client.get("/decide")

    assert response.status_code == 200
    assert "₹100" in response.text
    assert "Protein Pantry" not in response.text


def test_invalid_goal_override_is_rejected(client: TestClient) -> None:
    response = client.get("/decide", params={"protein": 999})

    assert response.status_code == 422
