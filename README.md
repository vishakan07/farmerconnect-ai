# FarmerConnect AI

**Tagline:** Grow Better. Connect Smarter. Sell With Intelligence.

FarmerConnect AI is an AgriTech decision-support platform that helps farmers discover suitable buyers, compare market opportunities, and make better-informed selling decisions. It combines a marketplace workflow with explainable recommendation rules and real historical market-price intelligence.

## Live demo

- **Public URL:** https://digital-naturally-gsm-third.trycloudflare.com
- The link above is a **Cloudflare Quick Tunnel** to the app running on the local dev machine. It is live while that machine keeps both the FastAPI server and the tunnel process running. Quick-tunnel URLs are temporary; restarting the tunnel produces a new URL. See [Deployment](#deployment) for permanent hosting.

### Demo accounts

All demo accounts use the password **`Demo@123`**.

| Role | Email | What you can do |
|---|---|---|
| Farmer | `farmer@demo.com` | Create harvest listings, view the Harvest Intelligence Card, see ranked buyer opportunities with score breakdowns and net revenue |
| Buyer | `buyer@demo.com` | Post requirements, browse farmer listings, send offers |
| Admin | `admin@demo.com` | View platform counts, users, model evaluation records, market-data status and integrity notes |

### How to log in as admin

1. Open the public URL (or `http://127.0.0.1:8000/` locally).
2. Click **Sign in / Get started**.
3. Enter `admin@demo.com` and `Demo@123`.
4. You land in the **Admin console** with three sections: **Overview** (real counts from the database), **Users**, and **Market/Models** (model evaluation records, data-integrity notes).

Demo users, listings, requirements and offers are flagged `is_demo=true` and labeled **Demo** in the UI. Accounts you register yourself are `is_demo=false`.

## Real market data

Market price history is **real data**, not seeded samples.

- **Source:** CEDA Agri-Market Data (Ashoka University), republishing DMI / AGMARKNET daily district-level prices from the Ministry of Agriculture & Farmers Welfare.
  API: `https://agmarknet.ceda.ashoka.edu.in/api/prices`
- **Coverage ingested:** crops **Tomato, Onion, Banana** across **Karur, Coimbatore, Erode, Salem, Madurai, Tiruchirappalli, Dindigul** (Tamil Nadu).
- **Current dataset:** 6,901 daily observations, `2024-11-01` → `2025-10-30` (the latest date the source API returned at ingest time; DMI data lags).
- **Units:** the source publishes INR per quintal; FarmerConnect converts to **INR/kg** (`source_value / 100`) and states this in the API and UI.
- **Granularity:** district-level daily aggregates (min / max / modal), not a single mandi quote.
- **Provenance:** every row is stored with `source="ceda_agmarknet_dmi"` and `is_demo=false`. The API returns `sources`, `source_label`, `unit`, `source_unit`, `conversion`, `earliest_date`, `latest_date`, `record_count` and `is_demo` derived from the actual rows.

Refresh or re-ingest (idempotent — replaces prior CEDA rows):

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.services.real_data_ingest
```

The app also runs this ingest automatically on startup when the `market_prices` table is empty (for example on a fresh deployment). It takes about 13 seconds.

## Implemented features

- **Auth & RBAC:** register/login, JWT access tokens, roles `farmer` / `buyer` / `admin`.
- **Farmer experience:** create listings; Harvest Intelligence Card; buyer opportunities ranked by an explainable weighted score with per-factor breakdown, reasons, assumptions and estimated net revenue after transport.
- **Buyer experience:** post requirements; browse listings; send offers.
- **Admin experience:** platform overview counts, user list with demo flags, model evaluation records, market-data integrity notes.
- **Market intelligence:** real AGMARKNET price history (latest 8 observations charted with min/max/modal in the API) plus a transparent baseline forecast shown separately from actuals:
  - model `moving_average_trend_baseline` / `baseline-v1`: mean of the last 4 observations plus average slope, ±10% band;
  - backtested on recent observations with MAE, RMSE and MAPE returned in the response;
  - explicitly labeled as a baseline, not a guaranteed or production-tuned forecast.
- **Explainable matching (`match-rules-v1`):** weighted factors crop 25%, quantity 20%, quality 15%, price 15%, distance 15%, reliability 10% — computed from database records, no hardcoded recommendations.
- **Transport estimates:** straight-line haversine distance and a configurable per-vehicle formula (`base_fee + distance_km * rate_per_km`), clearly labeled as estimates; route/traffic not included.

### Planned, not yet implemented

- Route-based distance (OSRM) and maps
- Crop image classification
- PostgreSQL/PostGIS + Redis deployment topology (SQLite is used now)
- Trained ML forecasting models, buyer-reliability history, notifications

## Run locally

Requires Python 3.11+ (tested on 3.13). No Node build step or Docker is needed: FastAPI serves the single-page frontend from `frontend/public/index.html`.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Then open http://127.0.0.1:8000/ (API docs at http://127.0.0.1:8000/docs, health at `/health`).

On first start the app creates `backend/storage/farmerconnect.db`, seeds labeled demo accounts/listings/requirements, and ingests real market prices from CEDA/AGMARKNET.

## API overview

Base prefix: `/api/v1`

| Area | Endpoints |
|---|---|
| Auth | `POST /auth/register`, `POST /auth/login`, `GET /auth/me` |
| Listings/requirements/offers | `market.py` endpoints (see `/docs`) |
| Intelligence | `GET /intelligence/prices/history`, `GET /intelligence/prices/forecast`, `GET /intelligence/stats` |
| Admin | `admin.py` endpoints (see `/docs`) |

Example:

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/api/v1/intelligence/prices/forecast?crop_name=Tomato&market_name=Karur&horizon_days=14"
```

## Deployment

### Option A — Render (permanent URL)

The repo contains `render.yaml` (Render Blueprint) and `backend/requirements.txt`.

1. Push this repo to GitHub (already done — see the repository remote).
2. In Render: **New → Blueprint**, pick the repo, apply. Render uses `render.yaml`: `rootDir: backend`, `pip install -r requirements.txt`, `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health check `/health`, generated `SECRET_KEY`.
3. On first boot the app seeds demo data and ingests real market prices automatically.

Free-tier notes: Render's filesystem is ephemeral, so the SQLite database resets on restart/redeploy and prices are re-ingested (~13 s). Set `DATABASE_URL` to a managed PostgreSQL instance for persistence. Cold starts on free instances can take a moment.

### Option B — Cloudflare Quick Tunnel (temporary URL from this machine)

```powershell
# one command: starts the API if needed, opens a tunnel, prints the public URL
.\infra\start-public.ps1

# or manually, with the local server already running on port 8000
.\infra\cloudflared.exe tunnel --url http://127.0.0.1:8000
```

Use this for instant sharing; it depends on the local machine staying online.

### Docker Compose (reference only)

`docker-compose.yml` describes the target PostgreSQL/PostGIS + Redis + backend topology, but the current MVP runs with SQLite and was validated without Docker. The compose frontend service refers to a Next.js app that is not part of the current static-SPA frontend.

## Repository layout

- `backend/` — FastAPI app (`app/`), SQLAlchemy models, services (matching, geo, real-data ingest), seed data, tests, `requirements.txt`, `Dockerfile`
- `frontend/public/index.html` — complete responsive single-page UI served by FastAPI
- `docs/` — master plan, architecture, API spec, DB schema, AI strategy, roadmap, progress
- `infra/` — local tooling (`cloudflared.exe` is downloaded here and git-ignored)
- `render.yaml` — Render Blueprint for permanent deployment

## Principles and limitations

- **No fabricated AI or metrics:** recommendations are documented rules over real database records; forecasts are a labeled baseline with computed backtest metrics; landing-page preview numbers are marked **Demo data**.
- **Real data provenance is visible:** source label, units, conversion, date range and record counts are returned by the API and displayed in the UI.
- **No guarantee of prices:** historical data reflects the source's latest available records, and forecasts are not trading advice.
- **Demo authentication** uses PBKDF2 hashing and a default dev secret; set a strong `SECRET_KEY` in production.

See `docs/MASTER_PLAN.md`, `docs/ARCHITECTURE.md`, `docs/AI_STRATEGY.md` and `docs/ROADMAP.md` for design detail and progress.
