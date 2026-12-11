"""Response models for the HTTP API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    app: str
    version: str
    environment: str
    swiggy_mode: str
    database: Literal["ok", "error"]
