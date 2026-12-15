# syntax=docker/dockerfile:1

# --- Frontend assets (Tailwind + daisyUI + vendored JS/fonts) ---
FROM node:22-alpine AS frontend
WORKDIR /build
COPY package.json package-lock.json ./
RUN npm ci
COPY app ./app
COPY scripts ./scripts
RUN npm run build

# --- Runtime (Python 3.13; libsql wheels are not available for 3.14) ---
FROM python:3.13-slim AS runtime

# Current deployment is the mock prototype for the Swiggy Builders Club
# application. Live mode still fail-fasts by design until Phase 6 Stage
# A1/B (transport + OAuth) lands, so default to mock; a future live
# deployment overrides this explicitly.
ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH" \
    SAVOR_SWIGGY_MODE=mock

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --extra turso --no-dev

COPY app ./app
COPY migrations ./migrations
COPY alembic.ini ./
COPY scripts ./scripts
COPY --from=frontend /build/app/web/static ./app/web/static

RUN groupadd --system app && useradd --system --gid app --home-dir /app app \
    && mkdir -p /app/data && chown -R app:app /app
USER app

EXPOSE 8000
HEALTHCHECK CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8000')+'/healthz',timeout=3)" || exit 1

# Single worker is intentional for now: the mock cart, checkout previews, and
# placed orders live in process memory (see app/services/ordering.py), so the
# app must run as one process until that state moves server-side (Phase 6+).
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --proxy-headers"]
