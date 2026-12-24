"""Cold chain reliability, using the same method as the MCM Allocation Framework model (v2).

The weights, the 0.20 floor and the 5% to 40% wastage range are assumptions, not published values.
"""
from math import asin, cos, radians, sin, sqrt

CAPITAL = (9.06, 7.49)  # Abuja
WEIGHTS = {"electricity": 0.40, "gdp": 0.25, "urban": 0.20, "distance": 0.15}
GDP_FULL_SCORE = 5000.0
DISTANCE_ZERO_SCORE_KM = 500.0
FLOOR = 0.20
WASTAGE_MIN, WASTAGE_MAX = 0.05, 0.40


def distance_km(lat, lon):
    """Straight-line distance to Abuja."""
    a, b, p, q = map(radians, (*CAPITAL, lat, lon))
    h = sin((p - a) / 2) ** 2 + cos(a) * cos(p) * sin((q - b) / 2) ** 2
    return 2 * 6371 * asin(sqrt(h))


def assess_state(s):
    km = distance_km(s["lat"], s["lon"])
    parts = {
        "electricity_contribution": WEIGHTS["electricity"] * s["electricity"] / 100,
        "gdp_contribution": WEIGHTS["gdp"] * min(s["gdp_pc"] / GDP_FULL_SCORE, 1),
        "urban_contribution": WEIGHTS["urban"] * s["urban"] / 100,
        "distance_contribution": WEIGHTS["distance"] * max(0, 1 - km / DISTANCE_ZERO_SCORE_KM),
    }
    raw = sum(parts.values())
    score = max(FLOOR, min(1.0, raw))
    wastage = WASTAGE_MAX - (WASTAGE_MAX - WASTAGE_MIN) * score
    return {
        "reliability_score": round(score, 3),
        "floor_applied": raw < FLOOR,
        "expected_wastage": round(wastage, 3),
        "doses_to_send_per_100_used": round(100 / (1 - wastage)),
        "components": {k: round(v, 3) for k, v in parts.items()},
        "inputs": {"electricity": s["electricity"], "gdp_pc": s["gdp_pc"], "urban": s["urban"],
                   "distance_km": round(km)},
        "sources": s["sources"],
    }
