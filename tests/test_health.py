"""Health endpoint tests."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_healthz_reports_ok(client: TestClient) -> None:
    response = client.get("/healthz")

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "status": "ok",
        "app": "Savor",
        "version": "0.1.0",
        "environment": "test",
        "swiggy_mode": "mock",
        "database": "ok",
    }


def test_security_headers_are_present(client: TestClient) -> None:
    response = client.get("/")

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
