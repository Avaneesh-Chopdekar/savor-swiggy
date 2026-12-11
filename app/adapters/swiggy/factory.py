"""Factory for the active Swiggy adapter."""

from __future__ import annotations

from app.adapters.swiggy.base import SwiggyClient
from app.adapters.swiggy.errors import LiveSwiggyNotConfiguredError
from app.adapters.swiggy.mock import MockSwiggyClient
from app.config import Settings


def build_swiggy_client(settings: Settings) -> SwiggyClient:
    """Return the adapter selected by configuration.

    Live Swiggy support is deliberately deferred until the OAuth + MCP phase.
    Failing fast here is better than silently showing mock data as live data.
    """

    if settings.swiggy_mode == "mock":
        return MockSwiggyClient(latency_ms=settings.mock_latency_ms)

    raise LiveSwiggyNotConfiguredError(
        "Live Swiggy mode is not wired yet. Set SAVOR_SWIGGY_MODE=mock."
    )
