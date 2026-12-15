# Deploying Savor (production = Turso + Docker)

## Current status: mock prototype deployment

**Savor has no Swiggy MCP credentials yet — access is being applied for.**
The deployment described here is therefore the current **mock application**
running as a public prototype for the Swiggy Builders Club application and
demo video. It makes no live Swiggy calls: `SAVOR_SWIGGY_MODE=mock` is the
default in the image and pinned in Compose, and selecting `live` still
fail-fasts by design until Phase 6 Stage A1/B (MCP transport + OAuth) are
built after approval. The deployed callback
(`https://<your-domain>/auth/swiggy/callback`) is the redirect URI to put on
the application form for future allowlisting; that route arrives with Stage B.

> One architectural constraint to respect: **run a single worker/process.**
> The mock cart, checkout previews, and placed orders are process-local
> (see `app/services/ordering.py`), matching the in-memory mock adapter.
> The Dockerfile CMD pins `--workers 1` for this reason. Turso itself is
> remotely hosted and fine; the constraint is app state, not the database.
> Practical demo implication: visitors to a public prototype URL share one
> mock cart per process. That is fine for a guided demo/evaluator session;
> use **Clear cart** to reset between runs, and expect per-session carts only
> once real auth exists in Phase 6.

## Where to deploy for free

Our constraints: exactly one process (in-memory mock state), small footprint,
Turso holds the data (ephemeral disks are fine), and an HTTPS URL is needed
for the Swiggy application. Ranked options:

1. **Render (Free web service)** — fastest to a live URL: Docker deploy from
   the repo, managed TLS, env vars in the dashboard, no card. Set the health
   check path to `/healthz`. Limits: 512 MB RAM, spins down after ~15 min
   idle (first hit after idle takes ~1 min to wake — open the URL once before
   recording/sharing), 750 instance-hours/month, 5 GB bandwidth/month.
2. **Google Cloud Run** — generous always-free request tier and only a
   few-seconds cold start, managed HTTPS (`*.run.app`). Requires a billing
   account: set a budget alert and use request-based billing with
   `min-instances=0`, `max-instances=1` (single-process state), 512 MiB–1 GiB.
3. **Oracle Cloud Always Free VM** — truly always-on and $0 (Ampere A1:
   2 OCPU / 12 GB, or AMD micro 1 GB). You operate the VM: Docker Compose +
   Caddy (or any reverse proxy) for HTTPS on your own domain. Caveats: card
   required, ARM capacity is often unavailable, and idle free instances can
   be reclaimed by Oracle.

Avoid Fly.io/Railway (no usable free tier for new accounts) and
Vercel/Netlify (serverless runtimes fight our long-running, stateful process).

## 1. Create the Turso database

```bash
turso auth login
turso db create savor
turso db show --url savor      # prints libsql://<db>-<org>.turso.io
turso db tokens create savor   # prints the auth token (create a new one if lost)
```

## 2. Production environment variables

```dotenv
SAVOR_APP_ENV=prod
SAVOR_DEBUG=false
SAVOR_SECRET_KEY=<output of: openssl rand -hex 32>
SAVOR_DATABASE_URL=libsql://<your-db>-<your-org>.turso.io
SAVOR_TURSO_AUTH_TOKEN=<token from above>
SAVOR_SWIGGY_MODE=mock
SAVOR_SWIGGY_MCP_URL=https://mcp.swiggy.com/food
SAVOR_SWIGGY_REDIRECT_URI=https://<your-domain>/auth/swiggy/callback
SAVOR_LOG_LEVEL=INFO
```

Notes:

- The settings layer accepts the natural `libsql://` URL and translates it to
  the async `sqlite+aiolibsql` dialect; the token goes through connect args,
  never into the URL string. `TURSO_AUTH_TOKEN` (without the `SAVOR_` prefix)
  is also accepted as a fallback.
- `SAVOR_APP_ENV=prod` requires a real `SAVOR_SECRET_KEY` (the dev placeholder
  is rejected) and makes cookies `Secure`.
- Keep `SAVOR_SWIGGY_MODE=mock` for now: live mode still fail-fasts by design
  until Phase 6 Stage A1/B (transport + OAuth) land. When they do, staging is
  `SAVOR_SWIGGY_MCP_URL=https://mcp-staging.swiggy.com/food`.

## 3. Build and run with Docker

```bash
docker build -t savor .
docker run --env-file .env -p 8000:8000 savor
```

or with Compose:

```bash
docker compose up --build -d
docker compose logs -f app
```

On boot the container runs `alembic upgrade head` against Turso automatically,
then starts Uvicorn on `$PORT` (default 8000). Platform health checks can hit
`GET /healthz` (reports `database: ok` when Turso is reachable).

Optional one-time seed (creates the demo user + saved preferences; the app
also works with built-in defaults if you skip it):

```bash
docker compose exec app python -m scripts.seed
# or: docker run --env-file .env --rm savor python -m scripts.seed
```

## 4. Non-Docker platforms (Render / Railway / Fly / VM)

Equivalent setup anywhere Python 3.13 is available:

- Build: `uv sync --frozen --extra turso --no-dev` (the Turso extra is
  required; without it the libsql dialect is missing), plus `npm ci && npm run build`
  for the frontend assets if they are not already built.
- Start: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`
- Set the env vars from section 2 in the platform dashboard (never commit `.env`).

## 5. Verify

```bash
curl https://<your-domain>/healthz
# {"status":"ok",...,"swiggy_mode":"mock","database":"ok",...}
```

Then open the site: home, `/discover`, `/decide`, add to cart, confirm a mock
order — that flow (recorded as your Builders Club demo video) exercises the
deployed stack end to end before any live Swiggy calls exist.

## Troubleshooting

- **`SAVOR_TURSO_AUTH_TOKEN must be set…`** — the variable is missing/empty in
  the deployment environment (check the platform dashboard, not just local `.env`).
- **`No module named sqlalchemy_libsql` / dialect errors** — the Turso extra
  was not installed; rebuild with the Dockerfile or `uv sync --extra turso`.
- **Migrations fail against Turso** — confirm the URL is the `libsql://` form
  from `turso db show --url` and the token was minted for *this* database
  (`turso db tokens create savor`).
- **Cart/order state “disappears”** — the process restarted (mock state is
  in-memory by design) or more than one worker/replica is running.
- **Local fallback:** delete the Turso variables and use
  `SAVOR_DATABASE_URL=sqlite+aiosqlite:///./data/savor.db` — everything else
  (migrations, seed, app) works unchanged.
