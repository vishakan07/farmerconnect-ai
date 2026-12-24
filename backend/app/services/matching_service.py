from app.services.geo_service import haversine_km, estimate_transport

WEIGHTS = {
    "crop": 0.25,
    "quantity": 0.20,
    "quality": 0.15,
    "price": 0.15,
    "distance": 0.15,
    "reliability": 0.10,
}
GRADE_RANK = {"A": 3, "B": 2, "C": 1, "ungraded": 0}


def _crop_score(listing_crop: str, req_crop: str) -> float:
    l, r = listing_crop.strip().lower(), req_crop.strip().lower()
    if l == r:
        return 100.0
    if l in r or r in l:
        return 70.0
    return 0.0


def _quantity_score(available: float, required: float) -> float:
    if required <= 0:
        return 0.0
    return round(min(available, required) / required * 100, 2)


def _quality_score(listing_grade: str, min_grade: str) -> float:
    lg = GRADE_RANK.get(listing_grade, 0)
    mg = GRADE_RANK.get(min_grade, 0)
    if lg >= mg:
        return 100.0
    if lg == mg - 1:
        return 50.0
    return 0.0


def _price_score(expected: float, max_price: float) -> float:
    if max_price <= 0:
        return 50.0
    if expected <= max_price:
        # closer to budget but within is good; full score when <= max
        ratio = expected / max_price
        return round(70 + (1 - ratio) * 30, 2)  # 70..100
    # over budget: penalize proportionally
    over = (expected - max_price) / max_price
    return round(max(0.0, 70 - over * 100), 2)


def _distance_score(distance_km: float, max_km: float = 150.0) -> float:
    if distance_km <= 5:
        return 100.0
    if distance_km >= max_km:
        return 0.0
    return round(100 * (1 - (distance_km - 5) / (max_km - 5)), 2)


def _reliability_score(is_verified: bool) -> float:
    # Transparent: verified users get baseline 80, unverified 40. No fake history.
    return 80.0 if is_verified else 40.0


def score_opportunity(listing: dict, requirement: dict, buyer_verified: bool = False) -> dict | None:
    crop = _crop_score(listing["crop_name"], requirement["crop_name"])
    if crop == 0:
        return None
    quantity = _quantity_score(listing["quantity_kg"], requirement["quantity_kg"])
    quality = _quality_score(listing.get("quality_grade", "ungraded"), requirement.get("quality_grade_min", "C"))
    price = _price_score(listing["expected_price_per_kg"], requirement["max_price_per_kg"])
    distance_km = haversine_km(listing.get("lat", 0), listing.get("lng", 0), requirement.get("lat", 0), requirement.get("lng", 0))
    distance = _distance_score(distance_km)
    reliability = _reliability_score(buyer_verified)

    breakdown = {
        "crop": crop,
        "quantity": quantity,
        "quality": quality,
        "price": price,
        "distance": distance,
        "reliability": reliability,
    }
    overall = round(sum(breakdown[k] * WEIGHTS[k] for k in WEIGHTS), 2)

    transport = estimate_transport(distance_km)
    gross = round(min(listing["quantity_kg"], requirement["quantity_kg"]) * requirement["max_price_per_kg"], 2)
    net = round(gross - transport["cost_estimate_inr"], 2)

    reasons = []
    if crop == 100:
        reasons.append(f"Crop matches exactly ({listing['crop_name']}).")
    else:
        reasons.append(f"Crop is related ({listing['crop_name']} ~ {requirement['crop_name']}).")
    reasons.append(f"Quantity fit: {quantity}% of requested {requirement['quantity_kg']} kg is available.")
    reasons.append("Quality meets requirement." if quality == 100 else "Quality is below requested grade." if quality == 0 else "Quality is close to requested grade.")
    reasons.append("Price is within buyer budget." if price >= 70 else "Price is above buyer budget.")
    reasons.append(f"Estimated distance: {distance_km} km (straight-line estimate).")
    reasons.append("Buyer is verified on platform." if buyer_verified else "Buyer is not verified yet (reliability limited).")

    return {
        "requirement_id": requirement["id"],
        "buyer_id": requirement["buyer_id"],
        "buyer_name": requirement.get("buyer_name", "Buyer"),
        "buyer_business": requirement.get("buyer_business", ""),
        "buyer_verified": buyer_verified,
        "required_quantity_kg": requirement["quantity_kg"],
        "buyer_max_price_per_kg": requirement["max_price_per_kg"],
        "overall_score": overall,
        "score_breakdown": breakdown,
        "weights": WEIGHTS,
        "reasons": reasons,
        "distance_km": distance_km,
        "distance_source": "straight_line_haversine",
        "transport_cost_estimate_inr": transport["cost_estimate_inr"],
        "transport_assumptions": transport["assumptions"],
        "gross_value_inr": gross,
        "net_revenue_estimate_inr": net,
        "net_assumptions": {"other_expenses_inr": 0, "note": "Net = gross - transport estimate. Other expenses not included."},
        "confidence_notes": [
            "Distance uses haversine straight-line fallback (no live routing configured).",
            "Reliability is based on verification status only; no transaction history model in local demo.",
        ],
        "model_version": "match-rules-v1",
    }
