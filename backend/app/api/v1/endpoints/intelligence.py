from datetime import timedelta
from statistics import mean

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import BuyerRequirement, CropListing, MarketPrice, Offer, User

router = APIRouter(prefix="/intelligence", tags=["intelligence"])

SOURCE = "ceda_agmarknet_dmi"
SOURCE_LABEL = "CEDA Agri-Market Data / AGMARKNET (DMI, Ministry of Agriculture & Farmers Welfare)"


def _source_meta(rows: list[MarketPrice]) -> dict:
    sources = sorted({r.source for r in rows})
    is_demo = bool(rows) and all(r.is_demo for r in rows)
    dates = [r.date for r in rows]
    latest = max(dates).isoformat() if dates else None
    earliest = min(dates).isoformat() if dates else None
    if not rows:
        note = "No historical price records are available for this crop/market yet."
    elif is_demo:
        note = "This series contains labeled demonstration data (is_demo=true). It is not official market data."
    else:
        note = (
            f"Actual historical prices from {SOURCE_LABEL}. District-level daily aggregates; "
            "source values are INR/quintal and are converted to INR/kg (divide by 100). "
            f"Latest available observation: {latest}."
        )
    return {
        "sources": sources,
        "source_label": SOURCE_LABEL if SOURCE in sources else ", ".join(sources),
        "source_note": note,
        "is_demo": is_demo,
        "unit": "INR/kg",
        "source_unit": "INR/quintal",
        "conversion": "source_value / 100 (quintal -> kg)",
        "earliest_date": earliest,
        "latest_date": latest,
        "record_count": len(rows),
    }


def _baseline_forecast(values: list[float], horizon_days: int) -> tuple[list[float], list[dict]]:
    """Transparent baseline: 4-observation mean + slope, with a ±10% band."""
    if len(values) < 4:
        return [], []
    recent = values[-4:]
    avg = mean(recent)
    trend = (recent[-1] - recent[0]) / max(len(recent) - 1, 1)
    preds = [round(avg + trend * i, 2) for i in range(1, horizon_days + 1)]

    # Backtest the same baseline over the most recent 14 observations.
    errors: list[float] = []
    pct_errors: list[float] = []
    test_window = min(14, max(0, len(values) - 4))
    for idx in range(len(values) - test_window, len(values)):
        hist = values[:idx]
        if len(hist) < 4:
            continue
        r = hist[-4:]
        pred = mean(r) + ((r[-1] - r[0]) / max(len(r) - 1, 1))
        actual = values[idx]
        errors.append(abs(pred - actual))
        if actual:
            pct_errors.append(abs(pred - actual) / abs(actual))

    metrics = {
        "mae": round(mean(errors), 2) if errors else None,
        "rmse": round((sum(e * e for e in errors) / len(errors)) ** 0.5, 2) if errors else None,
        "mape": round(mean(pct_errors), 4) if pct_errors else None,
        "test_observations": len(errors),
        "note": "Rolling baseline backtest on recent observations; not a guarantee of future prices.",
    }
    return preds, metrics


@router.get("/prices/history")
def price_history(crop_name: str, market_name: str = "", db: Session = Depends(get_db)):
    q = db.query(MarketPrice).filter(MarketPrice.crop_name.ilike(crop_name))
    if market_name:
        q = q.filter(MarketPrice.market_name.ilike(market_name))
    rows = q.order_by(MarketPrice.date.asc()).all()
    meta = _source_meta(rows)
    return {
        "crop_name": crop_name,
        "market_name": market_name or "all",
        "series_type": "actual",
        **meta,
        "points": [
            {
                "date": r.date.isoformat(),
                "min": r.min_price,
                "max": r.max_price,
                "modal": r.modal_price,
                "source": r.source,
                "is_demo": r.is_demo,
            }
            for r in rows
        ],
    }


@router.get("/prices/forecast")
def price_forecast(crop_name: str, market_name: str = "Karur", horizon_days: int = 14, db: Session = Depends(get_db)):
    q = db.query(MarketPrice).filter(MarketPrice.crop_name.ilike(crop_name))
    if market_name:
        q = q.filter(MarketPrice.market_name.ilike(market_name))
    rows = q.order_by(MarketPrice.date.asc()).all()
    meta = _source_meta(rows)
    actuals = [
        {"date": r.date.isoformat(), "modal": r.modal_price, "min": r.min_price, "max": r.max_price}
        for r in rows
    ]
    if len(rows) < 4:
        return {
            "crop_name": crop_name,
            "market_name": market_name,
            **meta,
            "actuals": actuals,
            "forecast": [],
            "model": {"name": "insufficient_data", "version": "baseline-v1"},
            "evaluation": {"note": "At least 4 observations are required for the baseline forecast."},
            "limitations": ["Insufficient historical observations for this crop/market."],
        }

    values = [r.modal_price for r in rows]
    preds, metrics = _baseline_forecast(values, horizon_days)
    last_date = rows[-1].date
    forecast = []
    for i, pred in enumerate(preds, start=1):
        forecast.append({
            "date": (last_date + timedelta(days=i)).isoformat(),
            "predicted_modal_price": pred,
            "lower_bound": round(pred * 0.9, 2),
            "upper_bound": round(pred * 1.1, 2),
        })

    limitations = [
        "Simple moving-average + trend baseline, not a production-tuned forecasting model.",
        "Forecast dates follow the latest observed date in this dataset; they are not a live-today quote.",
        "Do not treat the forecast as a guaranteed price.",
    ]
    if meta["is_demo"]:
        limitations.insert(0, "Historical series is labeled demo data, not official market data.")

    return {
        "crop_name": crop_name,
        "market_name": market_name,
        **meta,
        "series_type_actual": "actual",
        "series_type_forecast": "predicted",
        "actuals": actuals,
        "forecast": forecast,
        "model": {"name": "moving_average_trend_baseline", "version": "baseline-v1"},
        "evaluation": metrics,
        "limitations": limitations,
    }


@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    price_rows = db.query(MarketPrice).all()
    price_meta = _source_meta(price_rows)
    return {
        "users": db.query(User).count(),
        "farmers": db.query(User).filter(User.role == "farmer").count(),
        "buyers": db.query(User).filter(User.role == "buyer").count(),
        "active_listings": db.query(CropListing).filter(CropListing.status == "active").count(),
        "open_requirements": db.query(BuyerRequirement).filter(BuyerRequirement.status == "open").count(),
        "offers": db.query(Offer).count(),
        "market_price_rows": price_meta["record_count"],
        "market_price_sources": price_meta["sources"],
        "market_price_latest": price_meta["latest_date"],
        "market_price_is_demo": price_meta["is_demo"],
        "note": "Counts come from the running application database. Market prices are real CEDA/AGMARKNET history when the source is ceda_agmarknet_dmi.",
    }
