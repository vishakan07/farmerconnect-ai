# FarmerConnect AI — Roadmap & Progress

## Milestone tracker

| Milestone | Scope | Status | Notes |
|---|---|---:|---|
| M1 | Product research, requirements, architecture | DONE | Master plan, API spec, DB schema, AI strategy, roadmap, architecture docs created. |
| M2 | Database design & backend foundation | DONE (MVP) | FastAPI + SQLAlchemy + SQLite working; Alembic/PostGIS compose not used in MVP. |
| M3 | Authentication & user roles | DONE (MVP) | JWT auth, PBKDF2 hashing, RBAC farmer/buyer/admin, demo + registered accounts. |
| M4 | Farmer marketplace | DONE (MVP) | Listings CRUD, Harvest Intelligence Card, farmer dashboard. Image upload not implemented. |
| M5 | Buyer procurement marketplace | DONE (MVP) | Requirements, browsing, offers. |
| M6 | Intelligent buyer recommendation | DONE (MVP) | Weighted explainable scoring (`match-rules-v1`), breakdown/reasons/net revenue; no learned ranker yet. |
| M7 | Demand & price intelligence | DONE (MVP) | Real CEDA/AGMARKNET ingestion, price history API/UI, baseline forecast with backtest metrics. Trained ML models pending. |
| M8 | Geospatial & transportation intelligence | PARTIAL | Haversine distance + configurable transport-cost formula labeled as estimates; OSRM routing/maps pending. |
| M9 | Crop image classification | TODO | Planned; not implemented. |
| M10 | Admin analytics, testing, deployment | PARTIAL | Admin overview/users/models, health tests, smoke verification, Render blueprint, live Quick Tunnel deployment. CI and expanded test suite pending. |

## Real data status

- Source: CEDA Agri-Market Data (Ashoka University) republishing DMI / AGMARKNET daily district prices.
- Crops: Tomato, Onion, Banana; districts: Karur, Coimbatore, Erode, Salem, Madurai, Tiruchirappalli, Dindigul (Tamil Nadu).
- 6,901 observations, 2024-11-01 to 2025-10-30 (latest available from source API at ingest), stored in INR/kg (converted from INR/quintal).
- Stored with `source="ceda_agmarknet_dmi"`, `is_demo=false`; API/UI derive source labels and demo status from rows.
- Demo accounts, listings, requirements, offers remain labeled `is_demo=true`.

## Definition of done (every milestone)
- [x] Functionality implemented (MVP scope per table above)
- [ ] Tests added and passing (unit/integration/AI as applicable) — only health test exists
- [x] Errors fixed
- [x] Docs updated (API/architecture/notes)
- [x] Progress updated in this file
- [x] API integration verified (frontend <-> backend)
- [x] Responsive design checked (where UI exists)

## Progress log
- 2026-12-17: Created project workspace and Milestone 1 planning documents (master plan, architecture, DB schema, API spec, AI strategy, roadmap).
- 2026-12-18: Built working MVP: FastAPI + SQLite backend, static SPA frontend, auth/RBAC, listings, requirements, offers, explainable matching, admin views. Replaced seeded demo prices with real CEDA/AGMARKNET ingestion (6,901 rows). Updated market-intel API/UI to show real source attribution, units, dates and backtest metrics. Verified end-to-end locally and through a Cloudflare Quick Tunnel. Added `render.yaml` and `backend/requirements.txt` for permanent deployment. Pushed repo to GitHub.
