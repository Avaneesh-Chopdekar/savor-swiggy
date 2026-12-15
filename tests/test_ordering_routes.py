"""Mock cart, confirmation, and tracking route tests."""

from __future__ import annotations

import re

from fastapi.testclient import TestClient


def _hidden_value(html: str, name: str) -> str:
    match = re.search(rf'name="{name}" value="([^"]+)"', html)
    assert match, f"hidden field {name!r} missing"
    return match.group(1)


def _csrf_token(client: TestClient, path: str = "/cart") -> str:
    return _hidden_value(client.get(path).text, "csrf_token")


def _add_item(
    client: TestClient,
    restaurant_id: str,
    menu_item_id: str,
    quantity: int = 1,
):
    return client.post(
        "/cart/items",
        data={
            "csrf_token": _csrf_token(client, f"/restaurants/{restaurant_id}"),
            "restaurant_id": restaurant_id,
            "menu_item_id": menu_item_id,
            "quantity": quantity,
        },
        follow_redirects=False,
    )


def _preview_form(client: TestClient) -> dict[str, str]:
    cart_page = client.get("/cart")
    assert cart_page.status_code == 200
    return {
        "csrf_token": _hidden_value(cart_page.text, "csrf_token"),
        "cart_id": _hidden_value(cart_page.text, "cart_id"),
        "fingerprint": _hidden_value(cart_page.text, "fingerprint"),
        "idempotency_key": _hidden_value(cart_page.text, "idempotency_key"),
    }


def test_cart_page_shows_empty_state(client: TestClient) -> None:
    response = client.get("/cart")

    assert response.status_code == 200
    assert "Review, then confirm." in response.text
    assert "Your cart is empty." in response.text
    assert "Place mock order" not in response.text


def test_menu_page_has_add_to_cart_forms(client: TestClient) -> None:
    response = client.get("/restaurants/rest_dosa_junction")

    assert response.status_code == 200
    assert 'action="/cart/items"' in response.text
    assert 'name="menu_item_id" value="item_masala_dosa"' in response.text
    assert 'name="csrf_token" value="' in response.text
    assert "Add to cart" in response.text


def test_decision_page_picks_can_be_added_to_cart(client: TestClient) -> None:
    response = client.get("/decide")

    assert response.status_code == 200
    assert 'action="/cart/items"' in response.text
    assert "Add to cart" in response.text


def test_add_item_redirects_to_cart_with_totals(client: TestClient) -> None:
    response = _add_item(client, "rest_dosa_junction", "item_masala_dosa", 2)

    assert response.status_code == 303
    assert response.headers["location"] == "/cart"

    cart_page = client.get("/cart")
    assert cart_page.status_code == 200
    assert "Masala Dosa" in cart_page.text
    assert "₹258" in cart_page.text
    assert "₹299.90" in cart_page.text
    assert "Place mock order" in cart_page.text
    assert "mock order only" in cart_page.text


def test_update_quantities_and_clear_cart(client: TestClient) -> None:
    _add_item(client, "rest_dosa_junction", "item_masala_dosa", 1)
    _add_item(client, "rest_dosa_junction", "item_ghee_podi_dosa", 1)

    updated = client.post(
        "/cart/update",
        data={
            "csrf_token": _csrf_token(client),
            "restaurant_id": "rest_dosa_junction",
            "menu_item_id": ["item_masala_dosa", "item_ghee_podi_dosa"],
            "quantity": ["3", "0"],
        },
        follow_redirects=False,
    )
    assert updated.status_code == 303

    cart_page = client.get("/cart")
    assert 'value="3"' in cart_page.text
    assert "Ghee Podi Dosa" not in cart_page.text

    cleared = client.post(
        "/cart/clear",
        data={"csrf_token": _csrf_token(client)},
        follow_redirects=False,
    )
    assert cleared.status_code == 303
    assert "Your cart is empty." in client.get("/cart").text


def test_adding_a_second_restaurant_conflicts(client: TestClient) -> None:
    _add_item(client, "rest_dosa_junction", "item_masala_dosa")

    response = _add_item(client, "rest_pocket_pulao", "item_rajma_chawal")

    assert response.status_code == 409
    assert "Clear the cart" in response.text
    assert "Masala Dosa" in response.text


def test_cart_cap_error_is_shown_on_the_cart_page(client: TestClient) -> None:
    response = _add_item(client, "rest_protein_pantry", "item_chicken_bowl", 6)

    assert response.status_code == 400
    assert "exceeds" in response.text
    assert "Your cart is empty." in response.text


def test_place_requires_the_confirmation_checkbox(client: TestClient) -> None:
    _add_item(client, "rest_dosa_junction", "item_masala_dosa")
    form = _preview_form(client)

    response = client.post("/cart/place", data=form, follow_redirects=False)

    assert response.status_code == 400
    assert "confirmation box" in response.text
    assert "Masala Dosa" in client.get("/cart").text


def test_place_mock_order_is_idempotent_and_trackable(client: TestClient) -> None:
    _add_item(client, "rest_dosa_junction", "item_masala_dosa")
    form = _preview_form(client) | {"confirm": "yes"}

    placed = client.post("/cart/place", data=form, follow_redirects=False)
    assert placed.status_code == 303
    assert placed.headers["location"] == "/orders/mock-order-0001"

    tracking = client.get(placed.headers["location"])
    assert tracking.status_code == 200
    assert "Mock order confirmed." in tracking.text
    assert "Dosa Junction" in tracking.text
    assert "Order confirmed" in tracking.text
    assert "no food will be delivered" in tracking.text

    retry = client.post("/cart/place", data=form, follow_redirects=False)
    assert retry.status_code == 303
    assert retry.headers["location"] == "/orders/mock-order-0001"

    assert "Your cart is empty." in client.get("/cart").text


def test_place_rejects_a_cart_changed_after_review(client: TestClient) -> None:
    _add_item(client, "rest_dosa_junction", "item_masala_dosa")
    form = _preview_form(client) | {"confirm": "yes"}

    # Token from the menu page: a /cart GET would mint a fresh preview and
    # turn this scenario into the "stale preview" path instead.
    updated = client.post(
        "/cart/update",
        data={
            "csrf_token": _csrf_token(client, "/restaurants/rest_dosa_junction"),
            "restaurant_id": "rest_dosa_junction",
            "menu_item_id": ["item_masala_dosa"],
            "quantity": ["3"],
        },
        follow_redirects=False,
    )
    assert updated.status_code == 303

    response = client.post("/cart/place", data=form, follow_redirects=False)

    assert response.status_code == 409
    assert "changed since it was reviewed" in response.text
    assert 'value="3"' in client.get("/cart").text


def test_place_with_unknown_preview_is_rejected(client: TestClient) -> None:
    _add_item(client, "rest_dosa_junction", "item_masala_dosa")

    response = client.post(
        "/cart/place",
        data={
            "csrf_token": _csrf_token(client),
            "cart_id": "mock-cart-001",
            "fingerprint": "0" * 64,
            "idempotency_key": "forged-key",
            "confirm": "yes",
        },
        follow_redirects=False,
    )

    assert response.status_code == 409
    assert "stale" in response.text
    assert "Masala Dosa" in client.get("/cart").text


def test_add_item_with_wrong_csrf_token_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/cart/items",
        data={
            "csrf_token": "forged-token",
            "restaurant_id": "rest_dosa_junction",
            "menu_item_id": "item_masala_dosa",
            "quantity": 1,
        },
        follow_redirects=False,
    )

    assert response.status_code == 403
    assert "Your cart is empty." in client.get("/cart").text


def test_unknown_order_uses_the_404_template(client: TestClient) -> None:
    response = client.get("/orders/mock-order-9999")

    assert response.status_code == 404
    assert "This plate is empty." in response.text
