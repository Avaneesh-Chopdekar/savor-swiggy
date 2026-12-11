"""Small text helpers shared by nutrition matching."""

from __future__ import annotations

import re

_NON_ALPHANUMERIC = re.compile(r"[^a-z0-9]+")


def normalize_name(value: str) -> str:
    """Normalize names for forgiving, deterministic lookups."""

    return " ".join(_NON_ALPHANUMERIC.sub(" ", value.casefold()).split())


def contains_phrase(text: str, phrase: str) -> bool:
    """Return whether ``phrase`` appears as whole words inside ``text``."""

    normalized_phrase = normalize_name(phrase)
    if not normalized_phrase:
        return False
    return f" {normalized_phrase} " in f" {normalize_name(text)} "
