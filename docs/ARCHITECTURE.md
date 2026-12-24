# FarmerConnect AI — System Architecture

## 1. Architecture style
- **Modular monolith** (FastAPI) with domain modules and isolated `ai/` packages.
- **Rationale:** fastest path to a coherent, testable product; clear boundaries allow later extraction (matching/intelligence) if scale requires.
- **Rule:** `services/` own business workflows; `ai/` owns scoring/models; `api/` owns HTTP/validation; `models/` own persistence.

## 2. Component diagram

```mermaid
flowchart TB
  subgraph FE[Next.js Frontend]
    Landing[Landing / Story]
    Farmer[Farmer Experience]
    Buyer[Buyer Experience]
    Admin[Admin Console]
    SharedUI[Shared: Harvest Intelligence Card\nOpportunity Compare\nMaps/Charts]
  end

  subgraph BE[FastAPI Backend]
    APIR[API Router /api/v1]
    AUTH[Auth + RBAC + Consent]
    MKT[Marketplace Service]
    OPP[Opportunity Service]
    INTEL[Market Intelligence Service]
    GEO[Geo/Transport Service]
    VIS[Vision Service]
    ADM[Admin/Audit Service]
  end

  subgraph AIML[AI Modules]
    MATCH[Matching\nweighted+content+geo]
    EXPL[Explanation Builder]
    DEMAND[Demand Forecast]
    PRICE[Price Forecast]
    ROUTE[Distance/Route/Cost]
    IMG[Crop Classifier]
    REG[Model Registry/Eval]
  end

  subgraph STORE[Data Stores]
    DB[(PostgreSQL + PostGIS)]
    CACHE[(Redis)]
    OBJ[(Object Storage / Volume)]
  end

  EXT[OSM Routing / AGMARKNET / Weather?]

  FE -->|REST + JWT| APIR
  APIR --> AUTH
  APIR --> MKT
  APIR --> OPP
  APIR --> INTEL
  APIR --> GEO
  APIR --> VIS
  APIR --> ADM
  OPP --> MATCH --> EXPL
  OPP --> ROUTE
  OPP --> PRICE
  OPP --> DEMAND
  INTEL --> DEMAND
  INTEL --> PRICE
  GEO --> ROUTE
  VIS --> IMG
  MATCH --> DB
  MKT --> DB
  OPP --> DB
  INTEL --> DB
  VIS --> OBJ
  BE --> DB
  BE --> CACHE
  ROUTE --> EXT
  PRICE --> EXT
  DEMAND --> EXT
  REG --> DB
  REG --> OBJ
```

## 3. Smart Harvest Opportunity Engine (sequence)

```mermaid
sequenceDiagram
  autonumber
  participant F as Farmer UI
  participant API as FastAPI
  participant S as OpportunityService
  participant M as Matching/Scoring
  participant G as Geo/Transport
  participant P as Price/Demand Intel
  participant DB as Postgres/PostGIS

  F->>API: POST /opportunities/listings/{id}/generate
  API->>S: authorize owner, load listing
  S->>DB: fetch listing + farmer location + active buyer requirements
  S->>M: hard-filter candidates (crop/status/date)
  M->>G: distance/route estimates (OSM or haversine fallback)
  G-->>M: km, duration, transport cost + assumptions
  M->>P: price/demand context for crop+region (optional)
  P-->>M: context signals (labeled)
  M->>M: compute component scores + weighted overall
  M->>M: generate reasons + confidence notes
  S->>DB: persist recommendations (score_breakdown, reasons, assumptions)
  S-->>API: ranked opportunities
  API-->>F: Harvest Intelligence Card + comparison table
```

## 4. Data flow boundaries
- **PII boundary:** contact details stored in profiles but returned only when authorized and consent policy allows.
- **AI boundary:** model outputs stored with `model_version`, `computed_at`, `is_demo`; never overwrite raw historical actuals with predictions.
- **External boundary:** OSM/AGMARKNET/weather adapters isolated behind interfaces; failures degrade gracefully (fallback labeled).

## 5. Deployment (dev)
- `docker-compose`: frontend (3000), backend (8000), postgres-postgis (5432), redis (6379).
- Volumes for DB data and uploaded images/model artifacts.
- Backend runs Alembic migrations on startup (dev) / CI step (prod).

## 6. Observability & quality
- Structured logs (request id, user id, role).
- Audit logs for admin/model/dataset actions.
- Model evaluation records stored and visible in admin.
- Health checks: `/health` (api), DB connectivity, Redis optional.

## 7. Key tradeoffs
- **Modular monolith vs microservices:** monolith chosen for coherence and lower ops overhead; module boundaries preserved.
- **Route API vs haversine:** route preferred; haversine fallback keeps feature working offline but is labeled as approximation.
- **LSTM vs simpler models:** LSTM only when data volume justifies; baselines required for honest comparison.
- **Real-time vs batch forecasts:** forecasts refreshed by scheduled jobs; matching computed on demand and cached.