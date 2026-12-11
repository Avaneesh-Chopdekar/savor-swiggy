"""Swiggy integration adapters."""

from app.adapters.swiggy.base import SwiggyClient
from app.adapters.swiggy.errors import (
    CartLimitExceededError,
    LiveSwiggyNotConfiguredError,
    SwiggyError,
    SwiggyNotFoundError,
    SwiggyValidationError,
)
from app.adapters.swiggy.factory import build_swiggy_client
from app.adapters.swiggy.mock import MockSwiggyClient

__all__ = [
    "CartLimitExceededError",
    "LiveSwiggyNotConfiguredError",
    "MockSwiggyClient",
    "SwiggyClient",
    "SwiggyError",
    "SwiggyNotFoundError",
    "SwiggyValidationError",
    "build_swiggy_client",
]
