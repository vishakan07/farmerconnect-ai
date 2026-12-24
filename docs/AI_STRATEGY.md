# FarmerConnect AI — AI Implementation Strategy

## 1. Purpose
Define how FarmerConnect AI delivers *real, explainable* decision support. This is the product's core. No static demos, no hardcoded recommendations, no fabricated metrics.

## 2. Global rules
- **Real computation:** every score/forecast/classification is produced by code + data at runtime or by a trained model artifact.
- **Explainability:** return score breakdown, reasons, assumptions, model version, timestamp.
- **Labeling:** demo/seed data carries `is_demo=true` through DB/API/UI. Actual vs predicted are separate series.
- **No overclaiming:** image model = crop classification only (no quality/disease) unless separately validated.
- **Evaluation:** every model has an evaluation script and stored metrics; limitations documented.

## 3. Engine 1 — Intelligent Buyer Matching (core)

### Goal
Rank buyer requirements (opportunities) for a farmer listing, and vice versa.

### Inputs
Listing: crop/category, variety, quantity_kg, quality_grade, expected_price_per_kg, location, availability dates.  
Requirement: crop/category, quantity_kg, min quality, max_price_per_kg, delivery location, required_by_date.  
Context: buyer/farmer verification & reliability signals, distance/route, transport cost.

### Hard filters (eligibility)
- Requirement/listing active.
- Crop/category compatible.
- Dates overlap feasible.
- Quantity > 0.

### Scoring components (0-100 each)
| Component | Weight | Rule (documented) |
|---|---:|---|
| Crop compatibility | 0.25 | exact crop/variety=100; same category=70; else 0 (filtered) |
| Quantity fit | 0.20 | `min(available,required)/required * 100` capped at 100 |
| Quality fit | 0.15 | meets/exceeds min grade=100; one below=50; below=0 |
| Price fit | 0.15 | based on distance between expected and offer/budget within tolerance band |
| Distance | 0.15 | decay: 100 at <=5km, linear to 0 at >=max_km (config, default 150km); uses route km when available |
| Reliability | 0.10 | verified=base + history factor; unverified gets low base; never treated as verified |

`overall = Σ(weight_i * component_i)`. Weights are config, versioned (`match-rules-v1`).

### Explainability
`explain.py` maps component thresholds to human reasons, e.g.:
- crop 100 -> "Crop requirement matches (Tomato)."
- qty 90 -> "Available quantity covers 100% of requested quantity (1500 kg)."
- distance 70 -> "Delivery distance is 18.4 km (route estimate)."
- price 75 -> "Price is within the expected range."
Also emits confidence notes (fallback distance, limited history).

### Geo ranking
- Candidate prefilter: PostGIS ST_DWithin.
- Distance: OSRM route API -> `distance_km`, `duration_min`; fallback haversine (labeled `distance_source=straight_line`).

### Evaluation
Offline fixture dataset with labeled relevant matches.
- Precision@K (K=3,5,10)
- Recall@K
- NDCG@K (ranking quality)
Report stored in `model_evaluation_records`.

## 4. Engine 2 — Demand Intelligence

### Data
`market_prices`/arrivals: crop, market, date, arrivals, modal price, source. Optional weather features.

### Feature engineering
- time: month, week-of-year, day-of-week, season
- lag features: last 1/4/8 weeks arrivals/prices
- rolling means/std
- market/crop encoding

### Models (progressive)
1. **Baseline:** seasonal naive / moving average (always computed for comparison).
2. **Tabular ML:** Random Forest, XGBoost.
3. **Time-series:** SARIMAX/statsmodels where series is sufficient.
4. **LSTM:** only if enough sequential data (minimum threshold documented, e.g. >= 2 years daily/weekly points per series). If insufficient, do not use LSTM; report why.

### Output
`predicted_demand`, `lower_bound`, `upper_bound`, `model_name/version`, horizon, `is_demo`.

### Evaluation
Rolling backtest. Metrics: MAE, RMSE, MAPE (only when actual != 0; exclude/flag zeros). Store per model/version.

## 5. Engine 3 — Price Intelligence

### Data
AGMARKNET (where available) + verified CSV imports. Fields: min/max/modal price, arrivals, market, date.

### Approach
- Historical analytics: trend, seasonality, market comparison (no ML).
- Forecast: XGBoost/RandomForest/TS baseline on lagged price/arrival/season features.
- Separate actual and predicted in API response and charts.

### Evaluation
MAE, RMSE, backtesting; MAPE where appropriate.

## 6. Engine 4 — Geospatial & Transport

### Distance
- Primary: OSRM `/route/v1/driving/` (or compatible). Returns route distance/duration.
- Fallback: haversine formula. Response includes `source`.

### Transport cost
Transparent formula:
```
cost = base_fee + (distance_km * rate_per_km[vehicle_type]) + loading_fee(optional)
```
Rates configurable (`config/transport_rates.json` or DB settings). Assumptions returned in every estimate.

### Net revenue
```
gross = quantity_kg * offered_price_per_kg
net = gross - transport_cost_estimate - other_expenses
```
UI shows all inputs and "estimate" label.

## 7. Engine 5 — Crop Image Intelligence

### Task
Crop category classification from uploaded image.

### Pipeline
1. Validate (type, size, dimensions).
2. Preprocess: resize (224x224), normalize, EXIF-safe load (OpenCV/PIL).
3. Model: transfer-learned CNN (MobileNetV2/ResNet18) fine-tuned on supported crop classes.
4. Output: top-1 label, confidence, top-k optional, model version.

### Safety/limits
- Supported classes listed; unknown -> low confidence / "unsupported crop".
- Explicit disclaimer: "Crop classification only. Not quality or disease diagnosis."
- No disease/quality claim without separate validated model + dataset.

### Evaluation
Holdout test set: accuracy, precision, recall, F1, confusion matrix. Stored in `model_evaluation_records`.

## 8. Model registry & lifecycle
- Artifacts: `backend/app/ai/artifacts/<model>/<version>/` (gitignored except small metadata; large files via storage).
- Metadata: training data version, features, hyperparams, metrics, date.
- Loading: lazy singleton with version pinning.
- Retraining: offline script (`ai/*/train.py`) with fixed seed; produces eval report.
- Serving: in-process for scoring/vision; batch job for forecasts.

## 9. Data sources & integrity
- AGMARKNET: used when available; source field = `agmarknet`.
- Seed/demo: small realistic sample for development; source=`seed_demo`, `is_demo=true`.
- No fabricated "official" datasets. Every record carries source.

## 10. Admin model monitoring
Admin can view:
- model name/version/task
- latest evaluation metrics
- dataset/version used
- generated_at / last run
- known limitations

This makes AI behavior auditable and prevents "black box demo" claims.