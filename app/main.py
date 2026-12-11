"""FastAPI application factory."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app import __version__
from app.adapters.swiggy import build_swiggy_client
from app.api.dependencies import get_nutrition_service
from app.api.routes import decision, discovery, health, ordering, pages, partials
from app.config import Settings, get_settings
from app.core.formatting import format_rupees
from app.core.logging import configure_logging
from app.db.session import create_db
from app.services.ordering import OrderingService

logger = logging.getLogger(__name__)

WEB_DIR = Path(__file__).resolve().parent / "web"
TEMPLATES_DIR = WEB_DIR / "templates"
STATIC_DIR = WEB_DIR / "static"


def _template_context(request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    return {
        "app_name": settings.app_name,
        "app_version": __version__,
        "app_env": settings.app_env,
        "swiggy_mode": settings.swiggy_mode,
        "current_year": datetime.now(UTC).year,
    }


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create the Savor web application."""

    settings = settings or get_settings()
    configure_logging(settings.log_level)

    templates = Jinja2Templates(
        directory=str(TEMPLATES_DIR),
        context_processors=[_template_context],
    )
    templates.env.filters["rupees"] = format_rupees

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine, session_factory = create_db(settings)
        app.state.engine = engine
        app.state.sessionmaker = session_factory
        try:
            app.state.swiggy_client = build_swiggy_client(settings)
            app.state.ordering_service = OrderingService(
                app.state.swiggy_client,
                get_nutrition_service(),
            )
            logger.info(
                "Savor started env=%s swiggy=%s db=%s",
                settings.app_env,
                settings.swiggy_mode,
                settings.database_url,
            )
            yield
        finally:
            await engine.dispose()

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description="Budget- and nutrition-aware meal discovery.",
        debug=settings.debug,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.templates = templates

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    app.include_router(pages.router)
    app.include_router(discovery.router)
    app.include_router(decision.router)
    app.include_router(ordering.router)
    app.include_router(partials.router)
    app.include_router(health.router)

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next: Any) -> Any:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )
        return response

    @app.exception_handler(404)
    async def not_found(request: Request, _exc: Exception) -> HTMLResponse:
        return templates.TemplateResponse(
            request,
            "pages/not_found.html",
            {"page_title": "Not found · Savor"},
            status_code=404,
        )

    return app


app = create_app()
