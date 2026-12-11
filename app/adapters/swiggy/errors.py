"""Swiggy adapter error types."""

from __future__ import annotations


class SwiggyError(Exception):
    """Base class for Swiggy adapter failures."""


class SwiggyNotFoundError(SwiggyError):
    """A requested address, restaurant, menu item, or order does not exist."""


class SwiggyValidationError(SwiggyError):
    """The caller sent a request the Swiggy adapter cannot accept."""


class SwiggyUnavailableError(SwiggyError):
    """The Swiggy service or adapter is temporarily unavailable."""


class CartLimitExceededError(SwiggyValidationError):
    """Swiggy's per-cart value limit would be exceeded."""


class LiveSwiggyNotConfiguredError(SwiggyError):
    """Live mode was requested before OAuth and MCP wiring are complete."""
