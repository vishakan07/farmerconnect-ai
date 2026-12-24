"""
Real historical market-price ingestion for FarmerConnect AI.

Source: CEDA Agri-Market Data (Ashoka University), which publishes DMI /
AGMARKNET daily district-level market prices for India.
API: https://agmarknet.ceda.ashoka.edu.in/api/prices

Important data notes:
- Prices from the source API are in INR per quintal (100 kg).
- FarmerConnect stores/show market prices in INR per kg, so values are divided by 100.
- The source API for a district returns district-level aggregated daily prices
  (min / max / modal), not a single mandi price. Labels reflect this.
- CEDA/AGMARKNET data availability lags; the ingest uses all records the API returns.
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from urllib.request import Request, urlopen

from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.entities import MarketPrice

BASE_URL = "https://agmarknet.ceda.ashoka.edu.in"
STATE_ID = 33  # Tamil Nadu
SOURCE = "ceda_agmarknet_dmi"
SOURCE_LABEL = "CEDA Agri-Market Data / AGMARKNET (DMI, Ministry of Agriculture & Farmers Welfare)"
SUPPORTED_CROPS = ("Tomato", "Onion", "Banana")
DISTRICTS = ("Karur", "Coimbatore", "Erode", "Salem", "Madurai", "Tiruchirappalli", "Dindigul")
START_DATE = "2024-11-01"


def _http_json(url: str, payload: dict | None = None, timeout: int = 45):
    data = None
    headers = {
        "Accept": "application/json",
        "User-Agent": "FarmerConnectAI/0.1 (real agricultural market data ingestion)",
    }
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = Request(url, data=data, headers=headers, method="POST" if payload is not None else "GET")
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_reference_data() -> tuple[dict[str, int], dict[str, int]]:
    commodities = _http_json(f"{BASE_URL}/api/commodities").get("data", [])
    districts_resp = _http_json(f"{BASE_URL}/api/districts?state_id={STATE_ID}")
    districts = districts_resp.get("data", districts_resp if isinstance(districts_resp, list) else [])

    crop_ids = {
        c["commodity_disp_name"]: c["commodity_id"]
        for c in commodities
        if c.get("commodity_disp_name") in SUPPORTED_CROPS
    }
    district_ids = {
        d["census_district_name"]: d["census_district_id"]
        for d in districts
        if d.get("census_district_name") in DISTRICTS
    }
    return crop_ids, district_ids


def fetch_prices(crop_name: str, crop_id: int, district_name: str, district_id: int) -> list[dict]:
    payload = {
        "state_id": STATE_ID,
        "commodity_id": crop_id,
        "district_id": district_id,
        "calculation_type": "d",
        "start_date": START_DATE,
        "end_date": date.today().isoformat(),
    }
    body = _http_json(f"{BASE_URL}/api/prices", payload)
    rows = body.get("data", []) or []
    out = []
    for row in rows:
        try:
            d = datetime.strptime(row["t"], "%Y-%m-%d").date()
            # Source is INR/quintal -> store INR/kg (rounded to 2 decimals).
            out.append({
                "crop_name": crop_name,
                "market_name": row.get("district") or district_name,
                "date": d,
                "min_price": round(float(row["p_min"]) / 100.0, 2),
                "max_price": round(float(row["p_max"]) / 100.0, 2),
                "modal_price": round(float(row["p_modal"]) / 100.0, 2),
            })
        except (KeyError, TypeError, ValueError):
            continue
    return out


def ingest_real_market_prices(db: Session) -> dict:
    crop_ids, district_ids = fetch_reference_data()
    missing_crops = [c for c in SUPPORTED_CROPS if c not in crop_ids]
    missing_districts = [d for d in DISTRICTS if d not in district_ids]
    if missing_crops:
        raise RuntimeError(f"Supported crops not found in source API: {missing_crops}")
    if not district_ids:
        raise RuntimeError("No configured districts found in source API")

    fetched_at = datetime.utcnow()
    jobs = [
        (crop, district)
        for crop in SUPPORTED_CROPS
        for district in DISTRICTS
        if district in district_ids
    ]

    def _job(job: tuple[str, str]) -> list[dict]:
        crop, district = job
        try:
            return fetch_prices(crop, crop_ids[crop], district, district_ids[district])
        except Exception as exc:  # noqa: BLE001 - one failing district should not abort the rest
            print(f"Warning: price fetch failed for {crop}/{district}: {exc}")
            return []

    rows: list[dict] = []
    # Bounded concurrency keeps startup fast on a fresh deploy without hammering the source API.
    with ThreadPoolExecutor(max_workers=4) as pool:
        for part in pool.map(_job, jobs):
            rows.extend(part)

    if not rows:
        raise RuntimeError("Source API returned no market price records")

    # Idempotent refresh: replace prior demo + prior CEDA/AGMARKNET imports.
    db.query(MarketPrice).filter(
        MarketPrice.crop_name.in_(SUPPORTED_CROPS),
        MarketPrice.source.in_(("seed_demo", SOURCE)),
    ).delete(synchronize_session=False)

    # De-duplicate on (crop, district, date) in case of overlapping API responses.
    unique = {(r["crop_name"], r["market_name"], r["date"]): r for r in rows}
    objects = [
        MarketPrice(
            crop_name=r["crop_name"],
            market_name=r["market_name"],
            date=r["date"],
            min_price=r["min_price"],
            max_price=r["max_price"],
            modal_price=r["modal_price"],
            source=SOURCE,
            is_demo=False,
        )
        for r in unique.values()
    ]
    db.add_all(objects)
    db.commit()

    dates = [r["date"] for r in unique.values()]
    summary = {
        "source": SOURCE,
        "source_label": SOURCE_LABEL,
        "fetched_at": fetched_at.isoformat() + "Z",
        "rows_inserted": len(objects),
        "crops": list(SUPPORTED_CROPS),
        "districts": sorted({r["market_name"] for r in unique.values()}),
        "date_min": min(dates).isoformat(),
        "date_max": max(dates).isoformat(),
        "unit": "INR/kg",
        "source_unit": "INR/quintal",
        "conversion": "source_value / 100 (quintal -> kg)",
        "missing_crops": missing_crops,
        "missing_districts": missing_districts,
    }
    print(json.dumps(summary, indent=2))
    return summary


def main() -> int:
    db = SessionLocal()
    try:
        ingest_real_market_prices(db)
        return 0
    except Exception as exc:  # noqa: BLE001 - CLI boundary
        print(f"Real-data ingest failed: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
