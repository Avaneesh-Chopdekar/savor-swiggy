"""Logging configuration for the application and its dependencies."""

from __future__ import annotations

import logging


def configure_logging(level: str = "INFO") -> None:
    """Configure a compact, development-friendly root logger."""

    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
        force=True,
    )
    # Keep dependency chatter out of the app log unless something goes wrong.
    for noisy_logger in ("httpx", "httpcore", "aiosqlite", "mcp"):
        logging.getLogger(noisy_logger).setLevel(logging.WARNING)
