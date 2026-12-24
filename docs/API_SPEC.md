# FarmerConnect AI — API Specification (v1)

Base URL: `/api/v1`  
Format: JSON (`application/json`)  
Auth: `Authorization: Bearer <access_token>` (JWT). Refresh token via secure HttpOnly cookie or `/auth/refresh` (decided in M3; both supported by design).  
Time: ISO-8601 UTC. Money/quantity: decimal numbers (no floats in storage).

## 1. Conventions

### Pagination
- Query: `limit` (default 20, max 100), `offset` (default 0) or `cursor`.
- Response: `{ "items": [...], "total": 123, "limit": 20, "offset": 0 }`.

### Errors (problem style)
```json
{
  "type": "https://farmerconnect.ai/errors/validation",
  "title": "Validation Error",
  "status": 422,
  "detail": "One or more fields are invalid.",
  "errors": [{"field": "quantity_kg", "message": "Must be greater than 0"}]
}
```

### Auth/RBAC
- 401 unauthenticated, 403 forbidden (role/ownership/consent).
- Ownership: farmer owns their listings; buyer owns requirements/offers; admin can moderate.
- Contact fields (`phone`, exact address) redacted unless viewer is owner/admin or consent policy permits.

### Demo labeling
Any demo/seed record includes `"is_demo": true`; UI must display a "Demo data" badge.

---

## 2. Auth

### POST `/auth/register`
Create user + role profile.
```json
{
  "role": "farmer",
  "email": "farmer@example.com",
  "phone": "+91...",
  "password": "StrongPass!123",
  "preferred_language": "en",
  "profile": {
    "full_name": "Ravi Kumar",
    "farm_name": "Ravi Farms",
    "district": "Karur",
    "state": "Tamil Nadu",
    "location": {"latitude": 10.9601, "longitude": 78.0766}
  }
}
```
Response `201`: user summary + profile (no password hash).

### POST `/auth/login`
Request: `{ "email": "...", "password": "..." }`  
Response `200`: `{ "access_token": "...", "token_type": "bearer", "expires_in": 900, "user": {...} }` (+ refresh cookie/token).

### POST `/auth/refresh` / POST `/auth/logout`
Refresh issues new access token; logout revokes refresh.

### GET `/users/me` / PATCH `/users/me`
Profile read/update. PATCH allows `preferred_language`, `contact_consent`, profile fields.

---

## 3. Listings (Farmer)

### POST `/listings` (role: farmer)
```json
{
  "category_id": "uuid",
  "crop_name": "Tomato",
  "variety": "Roma",
  "quantity_kg": 2000,
  "quality_grade": "A",
  "expected_price_per_kg": 20.0,
  "currency": "INR",
  "available_from": "2026-12-20",
  "available_to": "2026-12-30",
  "location": {"latitude": 10.9601, "longitude": 78.0766, "label": "Karur"},
  "description": "Fresh harvest"
}
```
Response `201`: listing.

### GET `/listings`
Filters: `crop`, `category_id`, `district`, `min_qty`, `max_price`, `grade`, `status`, `lat/lng/radius_km`, `is_demo`.
Returns paginated list.

### GET `/listings/{id}` / PATCH `/listings/{id}`
Detail/update. Owner or admin.

### POST `/listings/{id}/images` (multipart)
Fields: `file` (image). Validates MIME/size. Creates image record; triggers classification job.
Response `202/201`: image metadata + classification status.

### GET `/farmers/me/dashboard`
Returns: profile, active listings count, new matches count, inquiries, recent opportunities, activity summary. All counts real.

---

## 4. Requirements (Buyer)

### POST `/requirements` (role: buyer)
```json
{
  "category_id": "uuid",
  "crop_name": "Tomato",
  "quantity_kg": 1500,
  "quality_grade_min": "A",
  "max_price_per_kg": 22.0,
  "delivery_location": {"latitude": 11.0168, "longitude": 76.9558, "label": "Coimbatore"},
  "required_by_date": "2026-12-28",
  "notes": "Need clean sorting"
}
```

### GET `/requirements`, GET `/requirements/{id}`, PATCH `/requirements/{id}`
Standard CRUD/list with filters (`crop,status,district`).

### GET `/buyers/me/dashboard`
Requirements, recommended suppliers, offers, purchase activity.

---

## 5. Smart Harvest Opportunity Engine

### POST `/opportunities/listings/{listing_id}/generate` (farmer owner/admin)
Computes and stores ranked opportunities.
Query/body options: `max_distance_km`, `limit`, `vehicle_type` (for transport estimate).
Response `200`: opportunity set (see shape below).

### GET `/opportunities/listings/{listing_id}`
Returns latest computed opportunities (or 404 with instruction to generate).

### GET `/opportunities/requirements/{requirement_id}` (buyer owner/admin)
Buyer-centric view: ranked farmer listings for a requirement.

### Opportunity object
```json
{
  "id": "uuid",
  "rank": 1,
  "listing_id": "uuid",
  "requirement_id": "uuid",
  "buyer": {"id":"uuid","business_name":"FreshMart","buyer_type":"retailer","verification_status":"verified","is_demo":true},
  "overall_score": 82.5,
  "score_breakdown": {
    "crop": 100.0,
    "quantity": 90.0,
    "quality": 100.0,
    "price": 75.0,
    "distance": 70.0,
    "reliability": 60.0
  },
  "weights": {"crop":0.25,"quantity":0.20,"quality":0.15,"price":0.15,"distance":0.15,"reliability":0.10},
  "reasons": [
    "Crop requirement matches (Tomato).",
    "Available quantity (2000 kg) satisfies required quantity (1500 kg).",
    "Location is within preferred range (18.4 km route estimate).",
    "Offered/budget price is within expected range."
  ],
  "distance_km": 18.4,
  "distance_source": "osrm",
  "transport_cost_estimate": 1200.0,
  "transport_assumptions": {"rate_per_km_inr": 18, "base_fee_inr": 200, "vehicle":"mini_truck", "formula":"base + km*rate"},
  "gross_value": 40000.0,
  "net_revenue_estimate": 38800.0,
  "net_assumptions": {"other_expenses_inr": 0, "note":"Transport is an estimate; actual cost may vary."},
  "demand_signal": {"label":"moderate","source":"forecast:v1","is_demo":true},
  "confidence_notes": ["Route distance from OSRM; traffic not included.", "Buyer reliability based on available platform history."],
  "model_version": "match-rules-v1",
  "computed_at": "2026-12-17T10:00:00Z",
  "is_demo": true
}
```

---

## 6. Offers & Orders

### POST `/offers` (buyer)
```json
{"listing_id":"uuid","requirement_id":"uuid?","offered_price_per_kg":21.0,"quantity_kg":1500,"message":"Can pick up tomorrow"}
```

### PATCH `/offers/{id}`
Actions via body: `{ "status": "countered|accepted|rejected|withdrawn", "counter_price_per_kg": ..., "message": "..." }` (state machine enforced).

### POST `/offers/{id}/accept` (farmer owner)
Transactional: marks offer accepted, creates order, updates listing status as needed. Requires `Idempotency-Key`.

### GET `/orders`, PATCH `/orders/{id}`
Status updates by authorized participant/admin.

---

## 7. Market Intelligence

### GET `/intelligence/prices/history`
Query: `crop_name`, `market_name?`, `from`, `to`, `limit`.
Response: actual historical records (`min/max/modal`, source, date). Clearly labeled source.

### GET `/intelligence/prices/forecast`
Query: `crop_name`, `market_name`, `horizon_days`.
Response:
```json
{
  "crop_name":"Tomato","market_name":"Karur","model":{"name":"xgboost","version":"price-v1"},
  "actuals":[{"date":"2026-12-01","modal_price":18.0}],
  "forecast":[{"date":"2026-12-18","predicted_modal_price":20.5,"lower_bound":18.0,"upper_bound":23.0}],
  "evaluation":{"mae":1.2,"rmse":1.8,"mape":0.07,"backtest_window_days":90},
  "is_demo": true
}
```

### GET `/intelligence/demand/forecast`
Same pattern: actuals context + forecast + interval + evaluation metadata.

---

## 8. Geo & Transport

### GET `/geo/nearby-buyers`
Query: `listing_id` or `lat/lng`, `radius_km`, `crop`.
Returns nearby buyer/requirement candidates with distance.

### POST `/geo/transport-estimate`
```json
{"origin":{"lat":10.96,"lng":78.07},"destination":{"lat":11.01,"lng":76.95},"vehicle_type":"mini_truck"}
```
Response: distance_km, duration_min, cost_estimate, formula/assumptions, source (`osrm` or `straight_line`).

---

## 9. Vision

### POST `/vision/classify` (multipart image)
Response:
```json
{"image_id":"uuid","label":"tomato","confidence":0.94,"model_version":"crop-cls-v1","supported_classes":["tomato","onion","potato"],"status":"completed","is_demo":false,
 "disclaimer":"Crop classification only. Not a quality or disease diagnosis."}
```

---

## 10. Admin

All `/admin/*` require role `admin` and are audit-logged.
- `GET/PATCH /admin/users` (verification)
- `GET /admin/listings` (moderation)
- `GET/PATCH /admin/complaints`
- `GET /admin/models` (model versions + evaluation records)
- `GET /admin/analytics` (real DB counts: users/listings/offers/orders by status; no fabricated impact metrics)
- `GET /admin/audit-logs`

---

## 11. Security controls (API level)
- Pydantic strict validation; max lengths; file size/MIME limits.
- Rate limit: login/register/upload stricter.
- CORS allowlist.
- SQL only via ORM/parameterized queries.
- Object-level authorization on every resource.
- Audit log on admin actions and sensitive state changes.