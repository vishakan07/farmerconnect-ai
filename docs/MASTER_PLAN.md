# FarmerConnect AI — Master Plan (Milestone 1 Deliverable)

> Status: **Milestone 1 (Product research, requirements & architecture) — drafted**.  
> This document is the source of truth for architecture, data model, API, AI strategy, and execution. It will be updated as milestones are implemented and tested.

---

## 1. Product Architecture

### 1.1 Product summary
FarmerConnect AI is an intelligent agricultural market-discovery and connectivity platform. It turns a harvest listing into a ranked set of selling opportunities by combining buyer compatibility, market price intelligence, demand signals, geospatial distance, transport cost, and reliability signals. Every recommendation is explainable and shows assumptions/uncertainty.

### 1.2 Users & roles
| Role | Primary goal | Key surfaces |
|---|---|---|
| Farmer | Find the best buyer/market for a harvest | Farmer dashboard, Harvest Intelligence Card, Opportunity comparison, inquiries/negotiation |
| Buyer | Source reliable supply that meets requirements | Procurement dashboard, requirement posting, supplier recommendations, offers |
| Admin | Keep platform safe, data quality high, models healthy | Verification/moderation, dataset/model monitoring, analytics, audit logs |

Role-based access control (RBAC) is enforced at API and UI route levels. Contact details are shared only with explicit consent and after verified context (never exposed publicly).

### 1.3 Core product workflows

**Farmer (signature flow)**
1. Farmer creates harvest listing (crop, variety, quantity, quality grade, location, expected price, available date, images).
2. System validates and enriches listing (geo-coding, crop category normalization).
3. Smart Harvest Opportunity Engine runs:
   - matches buyer requirements (compatibility scoring)
   - computes distance/route & transport estimate
   - pulls relevant price/demand intelligence
   - computes estimated net revenue per opportunity
   - ranks opportunities and generates explanations
4. Farmer reviews Harvest Intelligence Card, compares opportunities, contacts/negotiates.
5. Offer → acceptance → order/fulfillment tracking (with consented contact sharing).

**Buyer**
1. Buyer posts procurement requirement (crop, qty, quality, budget, delivery location/date).
2. System recommends compatible farmer listings (same engine, buyer-centric view).
3. Buyer sends offer / negotiates / places order.

**Admin**
1. Verifies users, moderates listings/images/offers/complaints.
2. Manages reference data (crop categories, markets) and datasets.
3. Monitors model runs, metrics, drift indicators, and audit logs.

### 1.4 Feature map (by module)
- **Identity & access:** registration, login, password hashing, JWT (access/refresh), RBAC, profile verification states.
- **Marketplace:** crop listings, buyer requirements, offers, negotiations, orders, reviews/complaints.
- **Smart Harvest Opportunity Engine (signature):** unified ranking + explanation + net-revenue comparison.
- **AI Matching:** content-based + weighted scoring + geo ranking; explainable reasons.
- **Demand intelligence:** historical analytics + forecasting (RF/XGBoost/time-series; LSTM only when data volume justifies).
- **Price intelligence:** historical min/max/modal analytics + forecasting; actual vs predicted separated.
- **Geospatial intelligence:** nearby buyer/market discovery, distance/route comparison, clustering, map visualization (OSM).
- **Profitability:** gross = qty*price; net = gross − transport − other entered expenses; assumptions shown.
- **Crop image intelligence:** upload, preprocess, classify crop category (CNN/transfer learning) with confidence; **no quality/disease claims** unless separately implemented & validated.
- **Notifications:** in-app events (new match, offer, status changes).
- **Admin & observability:** moderation, dataset/model registry, evaluation records, audit logs, system analytics.

### 1.5 Non-functional requirements
- **Security:** RBAC, input validation (Pydantic), rate limiting, secure uploads (type/size/virus-scan hook), secrets via env, protected routes, audit logs, least-privilege DB.
- **Privacy:** explicit consent before sharing contact details; PII minimization; no public exposure of sensitive data.
- **Reliability:** idempotent offer/order actions, transactional writes, graceful errors, background jobs for heavy AI.
- **Performance:** indexed queries, geo indexes (PostGIS), caching (Redis) for hot recommendations/price stats, pagination.
- **Accessibility & inclusion:** WCAG-aware contrast/targets, simple labels, English/Tamil i18n, mobile-first responsive.
- **Integrity:** no fabricated metrics/data; demo data clearly labeled "Demonstration data"; model metrics reported with dataset/limits.

### 1.6 Design system (product identity)
- **Tone:** modern AgriTech, premium, calm, data-confident (not govt-portal, not generic admin template).
- **Palette (tokens):**
  - `forest-900 #143A2E` (primary/headers), `forest-700 #1F5A43`
  - `agri-500 #3E9B6B` (brand/action), `agri-100 #EAF6F0` (tints)
  - `ivory-50 #FBFAF6` (background), `earth-200 #E7E1D7` (borders)
  - `amber-500 #D89B2B` (restrained accent/alerts only)
  - Semantic: success `#2F8F5B`, warning `#D89B2B`, danger `#C6534C`, info `#3A7D8C`
- **Typography:** Plus Jakarta Sans (headings) + Inter (body/UI), strong scale, tabular numerals for data.
- **Components:** original cards (Harvest Intelligence Card), opportunity comparison table, map+list split, explainability "reason chips", confidence/forecast-interval visuals. Subtle motion (150–200ms), no decorative noise.
- **Data viz:** Recharts with restrained palette; actual vs predicted visually distinct (solid vs dashed) and labeled.

---

## 2. System Architecture

### 2.1 High-level architecture (logical)

```mermaid
flowchart TB
  subgraph Client[Frontend - Next.js/React/TS]
    LP[Landing Page]
    FUI[Farmer App]
    BUI[Buyer App]
    AUI[Admin App]
  end

  subgraph API[Backend - FastAPI]
    Auth[Auth & RBAC]
    Market[Marketplace API]
    Opp[Opportunity Engine API]
    Intel[Market Intelligence API]
    Geo[Geo/Transport API]
    Vision[Crop Image API]
    AdminAPI[Admin/Moderation API]
  end

  subgraph AI[AI/ML Services - Python modules]
    Match[Matching Engine\ncontent-based + weighted + geo rank]
    Demand[Demand Forecast\nRF/XGBoost/TS/LSTM*]
    Price[Price Forecast\nhistorical + model]
    GeoAI[Geo/Route scoring\nOSM/routing]
    VisionAI[Crop Classifier\nCNN/transfer learning]
    Explain[Explainability & scoring rules]
  end

  subgraph Data[Data Layer]
    PG[(PostgreSQL + PostGIS)]
    Redis[(Redis cache)]
    Store[(Object Storage\nimages/models)]
  end

  subgraph External[External Data/Services]
    OSM[OpenStreetMap / Routing API]
    Agmark[AGMARKNET / market datasets]
    Weather[Weather API (optional)]
  end

  Client -->|HTTPS/JSON JWT| API
  API --> Auth
  API --> Market
  API --> Opp
  API --> Intel
  API --> Geo
  API --> Vision
  API --> AdminAPI

  Opp --> Match
  Opp --> GeoAI
  Opp --> Price
  Opp --> Demand
  Opp --> Explain
  Intel --> Demand
  Intel --> Price
  Geo --> GeoAI
  Vision --> VisionAI

  API --> PG
  API --> Redis
  API --> Store
  GeoAI --> OSM
  Price --> Agmark
  Demand --> Agmark
  Demand -. optional .-> Weather
```

### 2.2 Runtime/deployment view

```mermaid
flowchart LR
  U[Users: Farmer/Buyer/Admin] -->|HTTPS| FE[Next.js app]
  FE -->|REST /api/v1| BE[FastAPI]
  BE --> PG[(Postgres+PostGIS)]
  BE --> R[(Redis)]
  BE --> S[(Object storage / volume)]
  BE --> J[Background worker / scheduled jobs]
  J --> PG
  J --> S
  BE --> OSM[OSM Routing]
  BE --> DS[Verified datasets]
```

- **Docker Compose** for local/dev: `frontend`, `backend`, `db (postgis)`, `redis`, (later `worker`).
- **Config:** env-based (`.env`), no secrets in code. Separate `dev/test/prod` settings.
- **Background jobs:** model training/evaluation, forecast refresh, dataset ingestion (scheduled; not blocking requests).

### 2.3 Key design decisions
- **Modular monolith first:** one FastAPI app with clear domain modules (`marketplace`, `matching`, `intelligence`, `geo`, `vision`) + separate `ai/` packages. Extractable to services later; avoids premature complexity.
- **Explainable scoring over black-box ranking:** weighted, documented formula; ML used where it adds value (demand/price/vision) and is evaluated.
- **PostGIS for geo:** distance/nearby queries are first-class.
- **Actual vs predicted separated:** stored and rendered distinctly; forecasts carry model/version and metrics.
- **Demo data labeled:** seed/demo records carry `is_demo=true` and UI labels them; never mixed with real claims.

### 2.4 Security architecture
- JWT access (short-lived) + refresh tokens; password hashing (Argon2/bcrypt).
- RBAC dependency per route; object-level checks (owner/admin).
- Rate limiting (Redis) on auth and public endpoints.
- Upload validation: MIME/size limits, random filenames, isolated storage; image processing sandboxed.
- Audit log for admin/moderation/model/dataset actions.
- CORS restricted to known origins; HTTPS in prod; security headers.

---

## 3. Complete Folder Structure

```text
farmerconnect-ai/
  README.md
  docker-compose.yml
  .env.example
  .gitignore
  docs/
    MASTER_PLAN.md
    ROADMAP.md
    API_SPEC.md
    ARCHITECTURE.md
    DB_SCHEMA.md
    AI_STRATEGY.md
    TEST_REPORTS.md
  infra/
    nginx/                 # optional reverse proxy
    env/                   # env templates
  backend/
    pyproject.toml
    Dockerfile
    alembic.ini
    alembic/
      env.py
      versions/
    app/
      main.py              # FastAPI app factory
      core/
        config.py          # settings (env)
        security.py        # hashing, JWT
        rbac.py            # role guards
        logging.py
        rate_limit.py
      db/
        base.py
        session.py
        init_db.py
      models/              # SQLAlchemy models
        user.py
        profile.py
        crop.py
        listing.py
        requirement.py
        offer_order.py
        market.py
        intelligence.py
        geo.py
        notification.py
        audit.py
      schemas/             # Pydantic request/response
        auth.py
        user.py
        listing.py
        requirement.py
        matching.py
        intelligence.py
        geo.py
        vision.py
        admin.py
      api/
        deps.py
        v1/
          router.py
          endpoints/
            auth.py
            users.py
            farmers.py
            buyers.py
            listings.py
            requirements.py
            offers.py
            opportunities.py   # Smart Harvest Opportunity Engine
            intelligence.py    # demand/price
            geo.py
            vision.py
            notifications.py
            admin.py
      services/            # business logic (no ML math here)
        auth_service.py
        listing_service.py
        requirement_service.py
        offer_service.py
        opportunity_service.py
        intelligence_service.py
        geo_service.py
        notification_service.py
      ai/
        matching/
          scorer.py        # weighted scoring (documented)
          recommender.py   # content-based + geo ranking
          explain.py       # reason generation
        demand/
          features.py
          train.py
          predict.py
          evaluate.py
        pricing/
          features.py
          train.py
          predict.py
          evaluate.py
        geo/
          distance.py
          routing.py
          clustering.py
        vision/
          preprocess.py
          model.py
          predict.py
          evaluate.py
        registry/
          model_store.py   # versioned model artifacts/metrics
      tests/
        conftest.py
        unit/
        integration/
        ai/
      seed/
        demo_data.py       # labeled is_demo=true
  frontend/
    package.json
    next.config.ts
    tsconfig.json
    tailwind.config.ts
    Dockerfile
    public/
    src/
      app/
        layout.tsx
        page.tsx                 # landing
        (auth)/login/page.tsx
        (auth)/register/page.tsx
        farmer/
          dashboard/page.tsx
          listings/page.tsx
          listings/new/page.tsx
          opportunities/page.tsx
          messages/page.tsx
        buyer/
          dashboard/page.tsx
          requirements/page.tsx
          requirements/new/page.tsx
          suppliers/page.tsx
          offers/page.tsx
        admin/
          dashboard/page.tsx
          users/page.tsx
          listings/page.tsx
          models/page.tsx
          datasets/page.tsx
      components/
        ui/                      # shadcn/ui primitives
        layout/                  # shell, nav, role guards
        landing/
        farmer/
        buyer/
        admin/
        charts/
        maps/
        shared/                  # HarvestIntelligenceCard, OpportunityTable, ReasonChips
      lib/
        api.ts                   # typed API client
        auth.ts
        i18n/
        utils.ts
        constants.ts
      styles/
        globals.css
      types/
        index.ts
```

Notes: `ai/` holds ML logic; `services/` orchestrates business rules and calls `ai/`. This keeps AI separate from application business logic (Directive #9).

---

## 4. Database Design

### 4.1 Entity-relationship overview (textual)
- **users** 1—1 **farmer_profiles** | 1—1 **buyer_profiles** (by role)
- **users** 1—N **crop_listings** (farmer) ; **crop_listings** N—1 **crop_categories**
- **crop_listings** 1—N **crop_images**
- **buyer_profiles** 1—N **buyer_requirements** ; **buyer_requirements** N—1 **crop_categories**
- **crop_listings** / **buyer_requirements** 1—N **buyer_recommendations** (scored matches, explainable)
- **buyer_recommendations** / listings / requirements 1—N **purchase_offers** → **orders**
- **market_prices** (by crop/category + market + date) feeds **demand_forecasts** / **price_forecasts**
- **locations** (PostGIS geometry) referenced by profiles/listings/requirements/markets
- **transportation_estimates** stored per opportunity/offer calculation (inputs + result + assumptions)
- **notifications**, **reviews**, **complaints**, **audit_logs**, **model_evaluation_records** support ops/trust

### 4.2 Core tables (key fields)

> Conventions: `id UUID PK`, `created_at timestamptz`, `updated_at timestamptz`; FK constraints; soft-delete only where needed (`deleted_at`). Sensitive PII minimized.

**users**
- `id`, `email (unique, indexed)`, `phone`, `password_hash`, `role` ENUM(`farmer`,`buyer`,`admin`)
- `is_active`, `is_verified`, `preferred_language` ENUM(`en`,`ta`), `last_login_at`

**farmer_profiles**
- `id`, `user_id FK unique`, `full_name`, `farm_name`, `location_id FK`, `address_text`, `district`, `state`
- `contact_consent` BOOL default false, `verification_status` ENUM(`pending`,`verified`,`rejected`)
- `reliability_score` NUMERIC(5,2) nullable (derived, transparent formula)

**buyer_profiles**
- `id`, `user_id FK unique`, `full_name`, `business_name`, `buyer_type` ENUM(`retailer`,`wholesaler`,`processor`,`exporter`,`other`)
- `location_id FK`, `address_text`, `district`, `state`
- `contact_consent` BOOL default false, `verification_status`, `reliability_score` NUMERIC(5,2)

**locations**
- `id`, `label`, `latitude`, `longitude`, `geom GEOGRAPHY(Point,4326)` (PostGIS), `district`, `state`, `pincode`
- Index: GiST on `geom`

**crop_categories**
- `id`, `name_en`, `name_ta`, `parent_id FK nullable`, `slug unique`, `is_active`

**crop_listings**
- `id`, `farmer_id FK`, `category_id FK`, `crop_name`, `variety`, `quantity_kg` NUMERIC(12,2), `available_from` DATE, `available_to` DATE
- `quality_grade` ENUM(`A`,`B`,`C`,`ungraded`), `expected_price_per_kg` NUMERIC(10,2), `currency` default 'INR'
- `location_id FK`, `status` ENUM(`draft`,`active`,`matched`,`sold`,`expired`,`cancelled`)
- `description`, `is_demo` BOOL default false
- Index: (`status`,`category_id`), (`farmer_id`), GiST via location

**crop_images**
- `id`, `listing_id FK`, `storage_key`, `url`, `mime_type`, `size_bytes`
- `classification_label`, `classification_confidence` NUMERIC(5,4), `model_version`, `is_demo`

**buyer_requirements**
- `id`, `buyer_id FK`, `category_id FK`, `crop_name`, `quantity_kg` NUMERIC(12,2)
- `quality_grade_min`, `max_price_per_kg` NUMERIC(10,2), `delivery_location_id FK`
- `required_by_date` DATE, `status` ENUM(`open`,`partially_fulfilled`,`fulfilled`,`cancelled`)
- `notes`, `is_demo`

**buyer_recommendations** (opportunity/match records)
- `id`, `listing_id FK`, `requirement_id FK`, `buyer_id FK`, `farmer_id FK`
- `overall_score` NUMERIC(5,2), `score_breakdown` JSONB (crop/qty/quality/price/distance/reliability components)
- `distance_km` NUMERIC(10,2), `transport_cost_estimate` NUMERIC(12,2), `transport_assumptions` JSONB
- `gross_value` NUMERIC(12,2), `net_revenue_estimate` NUMERIC(12,2), `net_assumptions` JSONB
- `reasons` JSONB (human-readable reason list), `rank` INT, `model_version`, `computed_at`
- `is_demo`
- Index: (`listing_id`,`rank`), (`requirement_id`,`rank`), (`computed_at`)

**purchase_offers**
- `id`, `listing_id FK`, `requirement_id FK nullable`, `buyer_id FK`, `farmer_id FK`
- `offered_price_per_kg` NUMERIC(10,2), `quantity_kg` NUMERIC(12,2), `status` ENUM(`pending`,`countered`,`accepted`,`rejected`,`withdrawn`,`expired`)
- `message`, `expires_at`, `is_demo`

**orders**
- `id`, `offer_id FK unique`, `listing_id FK`, `buyer_id FK`, `farmer_id FK`
- `agreed_price_per_kg`, `quantity_kg`, `status` ENUM(`confirmed`,`in_transit`,`delivered`,`completed`,`cancelled`,`disputed`)
- `fulfillment_notes`, `is_demo`

**market_prices** (historical; source-labeled)
- `id`, `category_id FK`, `crop_name`, `market_name`, `market_location_id FK`
- `date` DATE, `min_price` NUMERIC(10,2), `max_price` NUMERIC(10,2), `modal_price` NUMERIC(10,2)
- `arrival_quantity` NUMERIC(12,2) nullable, `source` (e.g. `agmarknet`,`seed_demo`), `source_ref`
- Unique/index: (`crop_name`,`market_name`,`date`,`source`)

**demand_forecasts**
- `id`, `category_id FK`, `crop_name`, `market_name`, `region`, `horizon_days`
- `forecast_date` DATE, `predicted_demand` NUMERIC(14,2), `lower_bound`, `upper_bound`
- `model_name`, `model_version`, `generated_at`, `is_demo`
- Index: (`crop_name`,`market_name`,`forecast_date`)

**price_forecasts**
- `id`, `category_id FK`, `crop_name`, `market_name`, `forecast_date` DATE
- `predicted_modal_price` NUMERIC(10,2), `lower_bound`, `upper_bound`
- `model_name`, `model_version`, `generated_at`, `is_demo`

**transportation_estimates**
- `id`, `origin_location_id FK`, `destination_location_id FK`
- `distance_km` NUMERIC(10,2), `duration_min` NUMERIC(10,2), `vehicle_type`
- `cost_estimate` NUMERIC(12,2), `cost_formula` JSONB (rate_per_km, base, etc.), `source` (`osrm`,`straight_line`,`manual`)
- `computed_at`

**notifications**
- `id`, `user_id FK`, `type`, `title`, `body`, `data` JSONB, `read_at`, `created_at`

**reviews**
- `id`, `order_id FK`, `reviewer_user_id FK`, `reviewee_user_id FK`, `rating` INT CHECK 1-5, `comment`, `is_demo`

**complaints**
- `id`, `reporter_user_id FK`, `target_type`, `target_id`, `category`, `description`, `status` ENUM(`open`,`investigating`,`resolved`,`dismissed`), `resolution_note`

**model_evaluation_records**
- `id`, `model_name`, `model_version`, `task` ENUM(`matching`,`demand`,`price`,`vision`)
- `dataset_name`, `dataset_version`, `metrics` JSONB (MAE/RMSE/MAPE/precision@k/etc.), `evaluated_at`, `notes`

**audit_logs**
- `id`, `actor_user_id FK nullable`, `action`, `entity_type`, `entity_id`, `before` JSONB, `after` JSONB, `ip`, `created_at`

### 4.3 Integrity & indexing
- FKs on all relations; `ON DELETE RESTRICT` for transactional records, `CASCADE` for child rows like images.
- CHECK constraints: non-negative qty/prices/distances, valid score ranges.
- Unique: user email, one profile per user/role, deduped market price rows.
- Indexes: status/category/date/geo GiST; partial indexes for `active` listings.
- Migrations via Alembic; seeds marked `is_demo=true`.

---

## 5. API Specification (v1)

Base: `/api/v1` (JSON). Auth: Bearer JWT access token; refresh via HttpOnly cookie or token endpoint (finalized in Milestone 3). All write endpoints validate via Pydantic; pagination via `limit/offset` or cursor.

### 5.1 Auth & users
| Method | Path | Role | Purpose |
|---|---|---|---|
| POST | `/auth/register` | public | Register farmer/buyer (role-specific profile) |
| POST | `/auth/login` | public | Login, returns tokens |
| POST | `/auth/refresh` | auth | Refresh access token |
| POST | `/auth/logout` | auth | Revoke refresh |
| GET | `/users/me` | auth | Current user + profile |
| PATCH | `/users/me` | auth | Update profile/language/consent |
| GET | `/users/{id}/public` | auth | Limited public profile (no private contact without consent) |

### 5.2 Farmer / listings
| Method | Path | Role | Purpose |
|---|---|---|---|
| POST | `/listings` | farmer | Create harvest listing |
| GET | `/listings` | auth | List/filter listings (crop, location, qty, grade, price) |
| GET | `/listings/{id}` | auth | Listing detail (contact gated by consent) |
| PATCH | `/listings/{id}` | farmer(owner)/admin | Update listing |
| POST | `/listings/{id}/images` | farmer(owner) | Upload image (triggers classification job) |
| GET | `/farmers/me/dashboard` | farmer | Summary: active listings, matches, inquiries, activity |

### 5.3 Buyer / requirements
| Method | Path | Role | Purpose |
|---|---|---|---|
| POST | `/requirements` | buyer | Create procurement requirement |
| GET | `/requirements` | auth | List/filter requirements |
| GET | `/requirements/{id}` | auth | Requirement detail |
| PATCH | `/requirements/{id}` | buyer(owner)/admin | Update/close |
| GET | `/buyers/me/dashboard` | buyer | Summary: requirements, recommendations, offers |

### 5.4 Smart Harvest Opportunity Engine / matching
| Method | Path | Role | Purpose |
|---|---|---|---|
| POST | `/opportunities/listings/{listing_id}/generate` | farmer(owner)/admin | Compute/rank opportunities for a listing |
| GET | `/opportunities/listings/{listing_id}` | farmer(owner)/admin | Get ranked opportunities (cached, with reasons) |
| GET | `/opportunities/requirements/{requirement_id}` | buyer(owner)/admin | Buyer-centric supplier opportunities |
| GET | `/opportunities/{id}` | authorized | Opportunity detail (score breakdown, assumptions) |

**Opportunity response (shape):**
```json
{
  "listing_id": "...",
  "generated_at": "...",
  "model_version": "match-v1",
  "opportunities": [
    {
      "rank": 1,
      "buyer_requirement_id": "...",
      "buyer": {"id":"...","business_name":"...","verification_status":"verified"},
      "overall_score": 82.5,
      "score_breakdown": {"crop":100,"quantity":90,"quality":100,"price":75,"distance":70,"reliability":60},
      "reasons": ["Crop requirement matches","Quantity available satisfies demand","Offered price meets expectation"],
      "distance_km": 18.4,
      "transport_cost_estimate": 1200.0,
      "transport_assumptions": {"rate_per_km_inr": 18, "vehicle":"mini_truck", "source":"osrm"},
      "gross_value": 40000.0,
      "net_revenue_estimate": 38800.0,
      "net_assumptions": {"other_expenses": 0},
      "confidence_notes": ["Distance based on route estimate; traffic not included"],
      "is_demo": false
    }
  ]
}
```

### 5.5 Offers / orders / negotiation
| Method | Path | Role | Purpose |
|---|---|---|---|
| POST | `/offers` | buyer | Make offer on listing |
| GET | `/offers` | auth (scoped) | List my offers |
| PATCH | `/offers/{id}` | buyer/farmer (participant) | Counter/accept/reject/withdraw |
| POST | `/offers/{id}/accept` | farmer(owner) | Accept -> creates order (transactional) |
| GET | `/orders` | auth (scoped) | My orders |
| PATCH | `/orders/{id}` | participant/admin | Update fulfillment status |

### 5.6 Market intelligence
| Method | Path | Role | Purpose |
|---|---|---|---|
| GET | `/intelligence/prices/history` | auth | Historical min/max/modal prices (filters: crop, market, date range) |
| GET | `/intelligence/prices/forecast` | auth | Price forecast (actual vs predicted separated) |
| GET | `/intelligence/demand/forecast` | auth | Demand forecast + intervals |
| GET | `/intelligence/insights/{crop}` | auth | Combined price/demand/seasonality summary |

### 5.7 Geo / transport
| Method | Path | Role | Purpose |
|---|---|---|---|
| GET | `/geo/nearby-buyers` | farmer | Nearby compatible buyers for a listing |
| POST | `/geo/transport-estimate` | auth | Estimate distance/cost (origin,destination,vehicle) |
| GET | `/geo/markets` | auth | Market points for map |

### 5.8 Crop image intelligence
| Method | Path | Role | Purpose |
|---|---|---|---|
| POST | `/vision/classify` | farmer | Upload image -> crop classification + confidence |
| GET | `/vision/classifications/{image_id}` | auth | Result/status |

### 5.9 Notifications / admin
| Method | Path | Role | Purpose |
|---|---|---|---|
| GET | `/notifications` | auth | My notifications |
| PATCH | `/notifications/{id}/read` | auth | Mark read |
| GET | `/admin/users` | admin | Manage/verify users |
| PATCH | `/admin/users/{id}/verify` | admin | Verify/reject |
| GET | `/admin/listings` | admin | Moderate listings |
| GET | `/admin/complaints` | admin | Complaints queue |
| GET | `/admin/models` | admin | Model versions + evaluation records |
| GET | `/admin/analytics` | admin | System analytics (real counts only) |
| GET | `/admin/audit-logs` | admin | Audit trail |

### 5.10 Cross-cutting API rules
- Errors: RFC 7807-style problem JSON (`type,title,status,detail,errors[]`).
- Validation: 422 with field errors; never trust client scores/prices computed server-side.
- Idempotency: `Idempotency-Key` header for offer acceptance/order creation.
- Rate limits: stricter on auth/upload.
- All list endpoints support filters + pagination; geo queries bounded.

---

## 6. AI Implementation Strategy

### 6.1 Principles (non-negotiable)
- No static/fake predictions. Outputs come from deterministic scoring rules or trained/evaluated models over real/sourced data.
- Every recommendation/forecast shows: inputs used, score/components or interval, model/version, timestamp, and limitations.
- Demo data is labeled `is_demo=true` end-to-end (DB → API → UI).
- No crop quality/disease claims from the image model unless a separate validated model exists.

### 6.2 Engine 1 — Intelligent Buyer Matching (hybrid, explainable)
**Inputs:** listing (crop, qty, grade, price, location, date), buyer requirements (crop, qty, grade min, budget, delivery loc/date), buyer reliability signals.

**Pipeline:**
1. **Hard filters:** crop/category match, status open/active, date feasible.
2. **Content-based compatibility (per component, 0–100):**
   - `crop_score`: exact/variety/category match (100/80/50/0).
   - `quantity_score`: min(available, required)/required scaled (cap 100).
   - `quality_score`: grade meets/exceeds requirement.
   - `price_score`: closeness of offered/budget to expected (bounded).
   - `distance_score`: decay function of route/straight-line km (e.g. 100 at 0km, down to 0 at configured max).
   - `reliability_score`: verified status + completed orders/complaints ratio (transparent formula; "unverified" not treated as verified).
3. **Weighted overall score (documented, configurable):**
   `overall = 0.25*crop + 0.20*quantity + 0.15*quality + 0.15*price + 0.15*distance + 0.10*reliability` (weights stored in config; sum 1.0; shown in UI).
4. **Geospatial ranking:** PostGIS nearby candidates; route distance via OSM routing when available, haversine fallback (labeled).
5. **Explainability:** `explain.py` converts component values to human reasons (template + thresholds). No arbitrary percentages — score is computed from formula.
6. **Evaluation:** Precision@K, Recall@K, NDCG/ranking quality on labeled/simulated relevance sets; report in `model_evaluation_records`.

**Output:** ranked opportunities with `score_breakdown`, reasons, assumptions.

### 6.3 Engine 2 — Demand Intelligence
**Data:** historical market arrivals/sales, crop category, season/month, market/location, weather (optional). Source-labeled (AGMARKNET where available).
**Models:** baseline (seasonal naive/moving average) → Random Forest / XGBoost for tabular features; time-series (SARIMAX/Prophet-equivalent or statsmodels) where appropriate; **LSTM only when data volume/sequence length justifies** (documented threshold).
**Output:** predicted demand, trend, seasonality, lower/upper bounds (quantile or residual-based interval). 
**Eval:** MAE, RMSE, MAPE (only when actuals > 0; report denominator rule). Backtesting with rolling splits.

### 6.4 Engine 3 — Price Intelligence
**Data:** AGMARKNET (where available) historical min/max/modal prices, arrivals, market, date.
**Pipeline:** cleaning, missing-value handling, per-crop-market series; analytics (trend/seasonality) + forecast model (XGBoost/TS baseline).
**Output:** historical charts + forecast; **actual vs predicted separated**; intervals shown.
**Eval:** MAE, RMSE, historical backtesting; MAPE where appropriate.

### 6.5 Engine 4 — Geospatial & Transport
- **Nearby discovery:** PostGIS `ST_DWithin` / KNN on geography.
- **Distance:** OSRM (or compatible routing API) for route distance/duration; haversine fallback clearly labeled.
- **Transport cost:** transparent formula `cost = base_fee + distance_km * rate_per_km(vehicle)`; rates configurable, shown as assumptions. No hidden/guessed fees.
- **Visualization:** Leaflet + OSM tiles; markers for farmers/buyers/markets; no proprietary map lock-in.

### 6.6 Engine 5 — Profitability
- `gross = quantity_kg * offered_price_per_kg`
- `net = gross - transport_cost_estimate - other_entered_expenses`
- All inputs/assumptions displayed; sensitivity via comparing multiple opportunities. Uncertainty noted (transport is estimate).

### 6.7 Engine 6 — Crop Image Intelligence
- **Task:** crop category classification (supported classes listed in model card/UI).
- **Model:** transfer learning (MobileNetV2/ResNet small) via PyTorch; OpenCV/PIL preprocessing (resize, normalize).
- **Output:** top label + confidence + model version. Low confidence => "uncertain" UX.
- **Limits:** not for quality grading or disease detection (stated in UI and docs).
- **Eval:** accuracy, precision, recall, F1, confusion matrix; dataset documented.

### 6.8 MLOps / lifecycle
- Versioned model artifacts in `storage/models/` (or S3-compatible) with metadata.
- `model_evaluation_records` table stores metrics per run.
- Training scripts reproducible (`seed`, config, dataset version).
- Batch/scheduled refresh for forecasts; on-demand matching computed per listing/request and cached.
- Drift/quality monitoring: track input distribution basics and metric trends (admin view).

---

## 7. Development Roadmap

### Milestone 1 — Product research, requirements & architecture (THIS DELIVERABLE)
**Deliver:** master plan, architecture, ERD, API spec, AI strategy, folder structure, roadmap.  
**Exit criteria:** docs reviewed; scope/constraints explicit; no fake-data policy documented.

### Milestone 2 — Database design & backend foundation
**Build:** FastAPI skeleton, config, DB session, SQLAlchemy models, Alembic migrations, PostGIS enablement, seed demo data (labeled), health endpoint.  
**Test:** migration up/down, DB constraints, seed integrity, `/health` passing.  
**Docs:** DB_SCHEMA.md, setup instructions.

### Milestone 3 — Authentication & user roles
**Build:** register/login/refresh/logout, password hashing, JWT, RBAC guards, profile endpoints, consent fields.  
**Test:** auth unit/integration tests, role access tests, rate limit basic check.  
**Docs:** auth flow, env vars.

### Milestone 4 — Farmer marketplace
**Build:** listing CRUD, image upload, farmer dashboard, Harvest Intelligence Card UI (data-driven), listing filters.  
**Test:** API tests, form validation, responsive check.  
**Docs:** listing API examples.

### Milestone 5 — Buyer procurement marketplace
**Build:** requirement CRUD, buyer dashboard, supplier browsing, offer create/counter/accept flow.  
**Test:** offer/order transactional tests, RBAC/ownership tests.  
**Docs:** workflow diagram.

### Milestone 6 — Intelligent buyer recommendation
**Build:** matching scorer + recommender + explainability, opportunity endpoints, opportunity comparison UI, caching.  
**Test:** scoring unit tests (deterministic), Precision@K/Recall@K on fixture dataset, explanation presence.  
**Docs:** scoring formula, evaluation report.

### Milestone 7 — Demand & price intelligence
**Build:** dataset ingestion (AGMARKNET/seed), historical analytics endpoints, baseline + ML forecast pipelines, charts (actual vs predicted).  
**Test:** MAE/RMSE/backtest report; data-source labeling verified.  
**Docs:** model cards, limitations.

### Milestone 8 — Geospatial & transportation intelligence
**Build:** PostGIS nearby queries, OSRM integration + haversine fallback, transport estimator, map views, net-revenue comparison.  
**Test:** distance/cost formula tests, fallback behavior, map/render checks.  
**Docs:** assumptions/rates config.

### Milestone 9 — Crop image classification
**Build:** upload pipeline, preprocessing, transfer-learning classifier, confidence UI, model card.  
**Test:** accuracy/precision/recall/F1 + confusion matrix; low-confidence handling.  
**Docs:** supported classes, limits (no quality/disease).

### Milestone 10 — Admin analytics, testing & deployment
**Build:** admin moderation/verification, model/dataset monitoring, audit logs, analytics (real counts), Docker prod config, CI tests.  
**Test:** end-to-end smoke tests, security checks, performance sanity, responsive/a11y pass.  
**Docs:** test reports, deployment guide, final project report.

### Milestone working rule (applies to every milestone)
- Implement → test → fix → update docs → update progress → verify integration → check responsive design.
- A milestone is **not complete** until functionality is tested and documented.

---

## 8. Risks & mitigations
| Risk | Mitigation |
|---|---|
| Real agri datasets incomplete | Use verified public data where available; seed demo data clearly labeled; design ingestion adapters |
| LSTM overkill / low data | Start with baselines + RF/XGBoost/TS; use LSTM only when justified by data volume |
| Routing API limits | Haversine fallback labeled; cache routes; configurable provider |
| Fake-metric temptation | Block "impact metrics" unless computed from real DB; show "demo" labels |
| Privacy/contact leakage | Consent gating + RBAC + audit logs |
| Model overclaim | Separate "crop classification" from quality/disease; publish evaluation & limits |

---

## 9. Immediate next implementation step
Proceed to **Milestone 2**: scaffold FastAPI backend, Postgres/PostGIS docker compose, SQLAlchemy models + Alembic initial migration, Pydantic schemas, and seed/demo structure — then run tests/migrations to verify foundation.
