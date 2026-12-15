# Savor

Savor is a budget- and nutrition-aware meal discovery prototype built for
**Swiggy Food For Thought 2.0**.

The product idea is simple: help a hungry person find a meal that fits their
budget, their nutrition goals, and what Swiggy can actually deliver. Savor is
being built as a modular monolith with thin FastAPI routes, service-layer
business logic, repository-backed persistence, and interchangeable Swiggy
adapters.

> **Prototype status:** Phase 6 is in progress (Stage A0 payload mapping done;
> live wiring pending Swiggy staging access). Phase 5 (safe ordering) is
> complete. The app browses a
> local mock Swiggy catalog with address, diet, budget, and sort filters, shows a
> provenance-labelled nutrition estimate on every menu item, and turns the
> catalog into a transparent budget- and goal-aware day plan. Items can be added
> to a mock cart and ordered only after reviewing the cart and ticking an
> explicit confirmation; placement is idempotent, so retries return the same
> mock order. It does not contact Swiggy or place real orders. Verified,
> IFCT-derived, and estimated figures are always distinguished, and decision
> scores are labelled as heuristics.

## Stack

- Python 3.13, FastAPI, Pydantic v2, Uvicorn
- Jinja2 + HTMX + Alpine.js + Tailwind CSS 4 + daisyUI 5 + Lucide; self-hosted
  Manrope font and a Swiggy-orange brand theme (`#fc8019`)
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
- `/decide` — ranked plates and a multi-restaurant day plan based on budget,
  calorie, and protein goals.
- `/restaurants/{id}` — menu with per-item budget fit, provenance-labelled
  nutrition estimates, and add-to-cart controls.
- `/cart` — mock cart review: quantities, totals, estimated cart nutrition, and
  the explicit confirmation gate.
- `/orders/{id}` — mock order confirmation and tracking timeline.
- `/nutrition` — how estimates, confidence ranges, and provenance labels work.
- `/healthz` — JSON health snapshot.

The address selection is remembered in a local cookie; the meal budget, diet,
and nutrition goals default to the seeded user preferences. The day planner lets
you try different goals and budgets for the current request without changing the
saved profile.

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

## Deployment (Turso + Docker)

Production runs from the included `Dockerfile` (single worker — see why in
[DEPLOYMENT.md](DEPLOYMENT.md)) against Turso. The current deployment is the
**mock prototype** for the Swiggy Builders Club application (no MCP
credentials yet; live mode remains unavailable until Phase 6 lands). Set
`SAVOR_DATABASE_URL` to the
`libsql://` URL from `turso db show --url` and `SAVOR_TURSO_AUTH_TOKEN` (or the
fallback `TURSO_AUTH_TOKEN`), and migrations run automatically on boot. Local
development keeps working with the default SQLite URL unchanged.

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
- **Phase 3 — Nutrition (done):** recipe-based estimates, heuristic fallbacks,
  confidence ranges, and provenance badges.
- **Phase 4 — Decision engine (done):** budget- and goal-aware plate scores plus
  a multi-restaurant day plan with visible scoring math.
- **Phase 5 — Cart and safe ordering (done):** mock cart, explicit confirmation
  gate, and idempotent placement; no real orders.
- **Phase 6 — Live Swiggy (in progress):** OAuth 2.1 + PKCE and MCP tools, gated
  behind an explicit configuration switch. Stage A0 (pure payload mapping) is
  done; transport, auth, and staging verification come next.

## Nutrition data

Phase 3 ships a small, hand-curated reference table of per-100 g food values
modelled on IFCT composition tables. `LocalIfctSource` implements the
`NutritionDataSource` protocol, so a USDA or Open Food Facts adapter can replace
it without touching the service or templates.

- A matched **recipe template** produces an `IFCT_DERIVED` estimate from weighed
  ingredients, with medium or high confidence.
- An unknown dish falls back to a dish-type **heuristic** (`ESTIMATED`), with low
  confidence and a ±40% range.
- `VERIFIED` is reserved for restaurant- or lab-supplied values and is not used
  for the mock catalog.

The bundled table is **not** the complete or licensed IFCT database, and dish
values are not lab-verified. The `/nutrition` page explains this in-app.

## Decision engine

`DecisionService` keeps the ranking intentionally simple and inspectable. Each
eligible plate is scored out of 100 with fixed weights:

| Signal | Weight | What it measures |
| --- | --- | --- |
| Budget | 35% | How far under the per-meal budget the item lands; over-budget items are excluded. |
| Protein | 35% | Coverage of the per-meal protein goal, capped at 100%. |
| Calories | 25% | Closeness to the per-meal calorie goal. |
| Rating | 5% | A small restaurant-quality tie-breaker. |

The engine ignores drinks, desserts, unavailable items, and portions below
200 kcal so a coffee does not win "best plate". It keeps the highest-scoring
plate at each restaurant, then builds a three-meal plan from the top picks while
showing total calories, protein, and spend against daily targets.

Scores are a product heuristic built on estimated nutrition. They are not
medical or dietary advice, and the plan is a suggestion rather than an order.

## Safe ordering

Phase 5 adds a mock cart and a confirmation-gated placement flow on top of the
existing `SwiggyClient` contract (`get_cart`, `update_food_cart`,
`flush_cart`, `place_food_order`, `track_order`):

1. Add items from a menu (`Add to cart`) or from a decision pick. The cart
   holds items from one restaurant only — clear it before switching.
2. Review quantities, bill details, estimated cart nutrition, and the delivery
   address on `/cart`. Exceeding the saved meal budget shows a warning, not a
   block; the mock adapter still enforces Swiggy's ₹1,000 cart cap.
3. Confirm explicitly: the confirmation box must be ticked, and the submit
   carries a server-issued idempotency key plus a fingerprint of the exact
   cart that was reviewed. If the cart changed after review, placement is
   rejected and the cart must be reviewed again.
4. Placement is idempotent — re-submitting the same reviewed cart (double
   click, retry, back-button resubmit) returns the same mock order instead of
   creating a duplicate. The order lands on a tracking page at
   `/orders/{id}`.

Checkout previews and placed orders are remembered process-locally by
`OrderingService`, matching the in-memory mock adapter, so restarting the app
clears the mock cart, previews, and orders. A live adapter would persist them
server-side behind the same protocol. These are local mock confirmations only:
no Swiggy account is contacted, nothing is charged, and no food is delivered.

## Live Swiggy (Phase 6, in progress)

Swiggy MCP uses OAuth 2.1 with PKCE and Dynamic Client Registration — there is
no pre-issued `client_secret` to obtain; the user signs in to their own Swiggy
account in the browser (phone + OTP) and the resulting tokens are stored
server-side only. Staging access requires Swiggy to allowlist the exact
redirect URI (`http://localhost:8000/auth/swiggy/callback` for local dev) via
the Builders Club application.

Delivered so far:

- **Stage A0 (done):** `app/adapters/swiggy/live_mapping.py` — pure parsers
  from live `get_addresses` / `search_restaurants` / `get_restaurant_menu`
  payloads to Savor DTOs, fixture-tested. Documented assumptions to re-verify
  on the first staging call include integer menu prices being paise and
  `costForTwo` arriving as a display string. `Address` coordinates/pincode are
  now optional because live addresses don't carry them.
- Live mode still fail-fasts in the adapter factory; no transport or auth code
  exists yet, and the app defaults to mock mode.

## Safety and data notes

- Savor places mock orders only after an explicit confirmation step, and
  placement is idempotent for a reviewed cart.
- Live Swiggy integration is not enabled in this phase.
- Mock data is clearly labelled in the UI.
- Nutrition values are estimates unless they carry a verified source badge; the
  current mock catalog has no verified values.
- Decision scores are heuristics over those estimates, not medical advice.
- Swiggy credentials, if added later, stay server-side and are never committed.
