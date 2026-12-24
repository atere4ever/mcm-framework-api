"""Infrastructure score by state, from published inputs. Context only: it does not set wastage.

The weights and the 0.20 floor are assumptions. An earlier version turned this score into expected wastage.
Measured wastage by state (see wastage.py) did not support that, so the link was removed.
"""
from math import asin, cos, radians, sin, sqrt

CAPITAL = (9.06, 7.49)  # Abuja
WEIGHTS = {"electricity": 0.40, "gdp": 0.25, "urban": 0.20, "distance": 0.15}
GDP_FULL_SCORE = 5000.0
DISTANCE_ZERO_SCORE_KM = 500.0
FLOOR = 0.20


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
    return {
        "reliability_score": round(score, 3),
        "floor_applied": raw < FLOOR,
        "components": {k: round(v, 3) for k, v in parts.items()},
        "inputs": {"electricity": s["electricity"], "gdp_pc": s["gdp_pc"], "urban": s["urban"],
                   "distance_km": round(km)},
        "sources": s["sources"],
    }
