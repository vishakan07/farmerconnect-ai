# FarmerConnect AI — Database Schema (PostgreSQL + PostGIS)

## 1. Conventions
- Primary keys: UUID (`gen_random_uuid()`).
- Timestamps: `created_at`, `updated_at` (`timestamptz`, default now()).
- Soft delete only where auditably needed: `deleted_at` nullable.
- Money/quantity: `NUMERIC` (never float).
- Enums: Postgres enums or constrained text (finalized in migration).
- Demo data: `is_demo BOOLEAN NOT NULL DEFAULT FALSE` on business-facing/generated records.
- Geo: `locations.geom GEOGRAPHY(Point,4326)` + GiST index.

## 2. ER diagram

```mermaid
erDiagram
  USERS ||--o| FARMER_PROFILES : has
  USERS ||--o| BUYER_PROFILES : has
  USERS ||--o{ NOTIFICATIONS : receives
  USERS ||--o{ AUDIT_LOGS : acts

  FARMER_PROFILES ||--o{ CROP_LISTINGS : owns
  BUYER_PROFILES ||--o{ BUYER_REQUIREMENTS : owns
  CROP_CATEGORIES ||--o{ CROP_LISTINGS : categorizes
  CROP_CATEGORIES ||--o{ BUYER_REQUIREMENTS : categorizes
  CROP_LISTINGS ||--o{ CROP_IMAGES : has
  CROP_LISTINGS ||--o{ BUYER_RECOMMENDATIONS : generates
  BUYER_REQUIREMENTS ||--o{ BUYER_RECOMMENDATIONS : receives

  BUYER_RECOMMENDATIONS ||--o{ PURCHASE_OFFERS : informs
  CROP_LISTINGS ||--o{ PURCHASE_OFFERS : receives
  BUYER_REQUIREMENTS ||--o{ PURCHASE_OFFERS : relates
  PURCHASE_OFFERS ||--o| ORDERS : becomes

  CROP_CATEGORIES ||--o{ MARKET_PRICES : priced
  CROP_CATEGORIES ||--o{ DEMAND_FORECASTS : forecasted
  CROP_CATEGORIES ||--o{ PRICE_FORECASTS : forecasted

  LOCATIONS ||--o{ FARMER_PROFILES : locates
  LOCATIONS ||--o{ BUYER_PROFILES : locates
  LOCATIONS ||--o{ CROP_LISTINGS : locates
  LOCATIONS ||--o{ BUYER_REQUIREMENTS : delivery
  LOCATIONS ||--o{ MARKET_PRICES : market
  LOCATIONS ||--o{ TRANSPORTATION_ESTIMATES : origin
  LOCATIONS ||--o{ TRANSPORTATION_ESTIMATES : destination

  ORDERS ||--o{ REVIEWS : has
  USERS ||--o{ COMPLAINTS : reports
```

## 3. Table definitions (implementation-ready)

### users
| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| email | citext/text | UNIQUE NOT NULL, indexed |
| phone | text | nullable, indexed |
| password_hash | text | NOT NULL |
| role | enum | NOT NULL (`farmer`,`buyer`,`admin`) |
| is_active | bool | default true |
| is_verified | bool | default false |
| preferred_language | enum | default `en` (`en`,`ta`) |
| last_login_at | timestamptz | nullable |
| created_at/updated_at | timestamptz | NOT NULL |

### farmer_profiles
| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| user_id | uuid | FK users.id UNIQUE NOT NULL |
| full_name | text | NOT NULL |
| farm_name | text | nullable |
| location_id | uuid | FK locations.id |
| address_text | text | nullable |
| district/state | text | nullable |
| contact_consent | bool | default false |
| verification_status | enum | default `pending` |
| reliability_score | numeric(5,2) | nullable, 0-100 |

### buyer_profiles
| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| user_id | uuid | FK users.id UNIQUE NOT NULL |
| full_name | text | NOT NULL |
| business_name | text | nullable |
| buyer_type | enum | retailer/wholesaler/processor/exporter/other |
| location_id | uuid | FK locations.id |
| address_text/district/state | text | nullable |
| contact_consent | bool | default false |
| verification_status | enum | default `pending` |
| reliability_score | numeric(5,2) | nullable |

### locations
| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| label | text | nullable |
| latitude/longitude | numeric(9,6) | NOT NULL |
| geom | geography(Point,4326) | NOT NULL, GiST index |
| district/state/pincode | text | nullable |

### crop_categories
| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| name_en | text | NOT NULL |
| name_ta | text | nullable |
| slug | text | UNIQUE NOT NULL |
| parent_id | uuid | FK crop_categories.id nullable |
| is_active | bool | default true |

### crop_listings
| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| farmer_id | uuid | FK farmer_profiles.id NOT NULL |
| category_id | uuid | FK crop_categories.id NOT NULL |
| crop_name | text | NOT NULL |
| variety | text | nullable |
| quantity_kg | numeric(12,2) | NOT NULL CHECK > 0 |
| available_from/to | date | nullable |
| quality_grade | enum | A/B/C/ungraded |
| expected_price_per_kg | numeric(10,2) | NOT NULL CHECK >= 0 |
| currency | text | default 'INR' |
| location_id | uuid | FK locations.id |
| status | enum | draft/active/matched/sold/expired/cancelled |
| description | text | nullable |
| is_demo | bool | default false |

Indexes: `(status, category_id)`, `(farmer_id)`, `(is_demo)`.

### crop_images
| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| listing_id | uuid | FK crop_listings.id ON DELETE CASCADE |
| storage_key | text | NOT NULL |
| url | text | nullable |
| mime_type | text | NOT NULL |
| size_bytes | int | NOT NULL |
| classification_label | text | nullable |
| classification_confidence | numeric(5,4) | nullable 0-1 |
| model_version | text | nullable |
| is_demo | bool | default false |

### buyer_requirements
| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| buyer_id | uuid | FK buyer_profiles.id |
| category_id | uuid | FK crop_categories.id |
| crop_name | text | NOT NULL |
| quantity_kg | numeric(12,2) | NOT NULL CHECK > 0 |
| quality_grade_min | enum | nullable |
| max_price_per_kg | numeric(10,2) | nullable |
| delivery_location_id | uuid | FK locations.id |
| required_by_date | date | nullable |
| status | enum | open/partially_fulfilled/fulfilled/cancelled |
| notes | text | nullable |
| is_demo | bool | default false |

### buyer_recommendations
| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| listing_id | uuid | FK crop_listings.id |
| requirement_id | uuid | FK buyer_requirements.id |
| buyer_id | uuid | FK buyer_profiles.id |
| farmer_id | uuid | FK farmer_profiles.id |
| overall_score | numeric(5,2) | 0-100 |
| score_breakdown | jsonb | NOT NULL (component scores) |
| distance_km | numeric(10,2) | nullable |
| transport_cost_estimate | numeric(12,2) | nullable |
| transport_assumptions | jsonb | nullable |
| gross_value | numeric(12,2) | nullable |
| net_revenue_estimate | numeric(12,2) | nullable |
| net_assumptions | jsonb | nullable |
| reasons | jsonb | NOT NULL (string array) |
| rank | int | NOT NULL |
| model_version | text | NOT NULL |
| computed_at | timestamptz | NOT NULL |
| is_demo | bool | default false |

Indexes: `(listing_id, rank)`, `(requirement_id, rank)`, `(computed_at)`.

### purchase_offers
| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| listing_id | uuid | FK crop_listings.id |
| requirement_id | uuid | FK buyer_requirements.id nullable |
| buyer_id/farmer_id | uuid | FKs |
| offered_price_per_kg | numeric(10,2) | NOT NULL |
| quantity_kg | numeric(12,2) | NOT NULL |
| status | enum | pending/countered/accepted/rejected/withdrawn/expired |
| message | text | nullable |
| expires_at | timestamptz | nullable |
| is_demo | bool | default false |

### orders
| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| offer_id | uuid | FK purchase_offers.id UNIQUE |
| listing_id/buyer_id/farmer_id | uuid | FKs |
| agreed_price_per_kg | numeric(10,2) | NOT NULL |
| quantity_kg | numeric(12,2) | NOT NULL |
| status | enum | confirmed/in_transit/delivered/completed/cancelled/disputed |
| fulfillment_notes | text | nullable |
| is_demo | bool | default false |

### market_prices
| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| category_id | uuid | FK crop_categories.id nullable |
| crop_name | text | NOT NULL |
| market_name | text | NOT NULL |
| market_location_id | uuid | FK locations.id nullable |
| date | date | NOT NULL |
| min_price/max_price/modal_price | numeric(10,2) | NOT NULL |
| arrival_quantity | numeric(12,2) | nullable |
| source | text | NOT NULL (e.g. agmarknet/seed_demo) |
| source_ref | text | nullable |

Unique: `(crop_name, market_name, date, source)`.

### demand_forecasts / price_forecasts
Both store: crop/category/market/region, `forecast_date`, predicted value, `lower_bound`, `upper_bound`, `model_name`, `model_version`, `generated_at`, `is_demo`.

### transportation_estimates
Origin/destination location FKs, `distance_km`, `duration_min`, `vehicle_type`, `cost_estimate`, `cost_formula` JSONB, `source` (`osrm|straight_line|manual`), `computed_at`.

### notifications / reviews / complaints / model_evaluation_records / audit_logs
As specified in MASTER_PLAN; all include timestamps and appropriate FKs. `model_evaluation_records.metrics` is JSONB for MAE/RMSE/MAPE/Precision@K/Recall@K/F1/confusion matrix etc.

## 4. Data integrity rules
- No contact details returned without consent + authorization.
- `buyer_recommendations` are immutable snapshots per computation (new row per run) for auditability.
- Orders created transactionally from accepted offers (idempotent).
- Forecast rows never overwrite actual market_prices.
- Admin-only writes to verification status and model/dataset records (audited).