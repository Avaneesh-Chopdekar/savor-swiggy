"""Presentation helpers shared by routes and templates."""

from __future__ import annotations


def format_rupees(paise: int | None) -> str:
    """Format a paise amount as Indian rupees without losing paise when present."""

    if paise is None:
        return "—"
    rupees = paise / 100
    return f"₹{rupees:,.0f}" if paise % 100 == 0 else f"₹{rupees:,.2f}"
