import math

VEHICLE_RATES = {
    "mini_truck": {"base_fee": 200.0, "rate_per_km": 18.0},
    "truck": {"base_fee": 400.0, "rate_per_km": 28.0},
    "bike": {"base_fee": 50.0, "rate_per_km": 8.0},
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    # Straight-line distance (fallback). Labeled as estimate when used.
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 2)


def estimate_transport(distance_km: float, vehicle_type: str = "mini_truck") -> dict:
    rates = VEHICLE_RATES.get(vehicle_type, VEHICLE_RATES["mini_truck"])
    cost = round(rates["base_fee"] + distance_km * rates["rate_per_km"], 2)
    return {
        "distance_km": distance_km,
        "vehicle_type": vehicle_type,
        "cost_estimate_inr": cost,
        "assumptions": {
            "source": "straight_line_haversine",
            "base_fee_inr": rates["base_fee"],
            "rate_per_km_inr": rates["rate_per_km"],
            "formula": "base_fee + distance_km * rate_per_km",
            "note": "Estimate only. Actual route/traffic/tolls may vary.",
        },
    }
