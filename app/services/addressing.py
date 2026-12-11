"""Address resolution shared by discovery and the decision engine."""

from __future__ import annotations

from app.adapters.swiggy.base import SwiggyClient
from app.adapters.swiggy.dto import Address
from app.adapters.swiggy.errors import SwiggyNotFoundError


async def load_addresses(client: SwiggyClient) -> list[Address]:
    """Return configured delivery addresses, failing loudly when there are none."""

    addresses = await client.get_addresses()
    if not addresses:
        raise SwiggyNotFoundError("No delivery addresses are configured")
    return addresses


def pick_address(addresses: list[Address], requested_id: str | None) -> Address:
    """Pick the requested address, else the default, else the first."""

    if requested_id:
        for address in addresses:
            if address.id == requested_id:
                return address
    for address in addresses:
        if address.is_default:
            return address
    return addresses[0]
