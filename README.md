# Savor

Savor is a budget- and nutrition-aware meal discovery prototype built for
**Swiggy Food For Thought 2.0**.

The product idea is simple: help a hungry person find a meal that fits their
budget, their nutrition goals, and what Swiggy can actually deliver. Savor is
being built as a modular monolith with thin FastAPI routes, service-layer
business logic, repository-backed persistence, and interchangeable Swiggy
adapters.

> **Prototype status:** Phase 2 (mock discovery) is complete. The app browses
> a local mock Swiggy catalog with address, diet, budget, and sort filters. It
> does not contact Swiggy or place real orders. Nutrition values will always be
> labelled as verified, database-backed, or estimated.

## Stack

- Python 3.13, FastAPI, Pydantic v2, Uvicorn
- Jinja2 + HTMX + Alpine.js + Tailwind CSS 4 + daisyUI 5 + Lucide
- SQLite via SQLAlchemy 2.x async + Alembic
- `uv` for Python, npm for the asset pipeline
- pytest + HTTPX for tests

## Quickstart

```bash
# 1. Install Python dependencies and frontend tooling
make setup

# 2. Start the app
make dev
```

Open <http://localhost:8000>. The health endpoint is at
<http://localhost:8000/healthz>.

What works today:

- `/discover` — address picker, search, diet/budget filters, and sorting over
  the mock catalog.
- `/restaurants/{id}` — menu with per-item budget fit.
- `/healthz` — JSON health snapshot.

The address selection is remembered in a local cookie; the meal budget and diet
defaults come from the seeded user preferences.

If you prefer to run the steps individually:

```bash
uv sync --python 3.13
npm install
npm run build
uv run alembic upgrade head
uv run python -m scripts.seed
uv run uvicorn app.main:app --reload --port 8000
```

## Common commands

| Command | What it does |
| --- | --- |
| `make test` | Run the pytest suite |
| `make lint` | Run Ruff |
| `make migrate` | Apply Alembic migrations |
| `make revision m="message"` | Autogenerate a migration |
| `make seed` | Create the local demo user and preferences |
| `make watch` | Rebuild CSS on template changes |
| `make check` | Lint + tests |

## Configuration

Copy `.env.example` to `.env` and adjust values. All settings use the
`SAVOR_` prefix.

| Variable | Default | Notes |
| --- | --- | --- |
| `SAVOR_DATABASE_URL` | `sqlite+aiosqlite:///./data/savor.db` | Local SQLite |
| `SAVOR_SWIGGY_MODE` | `mock` | `mock` for now; live mode arrives later |
| `SAVOR_MOCK_LATENCY_MS` | `60` | Simulated network delay for mock calls |
| `SAVOR_SECRET_KEY` | development placeholder | Replace outside local development |

Never commit `.env` or real credentials.

## Project layout

```
app/
  api/            # thin FastAPI routes and shared dependencies
  adapters/       # Swiggy + nutrition integrations behind protocols
  core/           # logging, security, cross-cutting helpers
  db/             # SQLAlchemy base, sessions, models
  domain/         # shared enums and domain types
  repositories/   # database access behind small classes
  services/       # business logic (discovery, nutrition, ordering)
  web/            # Jinja templates and static assets
migrations/       # Alembic migrations
scripts/          # asset and developer utilities
tests/            # unit, contract, and integration tests
```

## Roadmap

- **Phase 1 — Foundation (done):** app shell, config, database, migrations,
  mock adapter contract, asset pipeline, tests.
- **Phase 2 — Mock discovery (done):** address picker, restaurant search,
  filters, budget fit, and restaurant menus.
- **Phase 3 — Nutrition (next):** IFCT-backed values, estimator, provenance
  badges.
- **Phase 4 — Decision engine:** budget and nutrition-aware ranking and plans.
- **Phase 5 — Cart and safe ordering:** mock cart, confirmation gate,
  idempotency; no real orders.
- **Phase 6 — Live Swiggy:** OAuth 2.1 + PKCE and MCP tools, gated behind an
  explicit configuration switch.

## Safety and data notes

- Savor does not place orders without an explicit confirmation step.
- Live Swiggy integration is not enabled in this phase.
- Mock data is clearly labelled in the UI.
- Nutrition values are estimates unless they carry a verified source badge.
- Swiggy credentials, if added later, stay server-side and are never committed.
