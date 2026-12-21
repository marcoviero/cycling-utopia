"""Turn measurements into component scores and one total. Numbers match docs/scoring-spec.md."""

from collections.abc import Mapping

import numpy as np

WEIGHTS = {"quiet_reach": 45, "climbing": 15, "scenery": 15, "rideable_days": 15, "flow": 10}
FLOOR = 0.05

SPEED_KMH = 22
RIDE_MIX = {1.5 * SPEED_KMH * 1000: 0.7, 3.5 * SPEED_KMH * 1000: 0.3}  # ride length in m: share
FULL_REACH_RIDES = 30


def scale(value: float, zero: float, one: float) -> float:
    """0 at `zero`, 1 at `one`, straight between them and clipped outside."""
    return float(np.clip((value - zero) / (one - zero), 0, 1))


def quiet_reach_score(reach_m: Mapping[float, float]) -> float:
    """From metres of quiet road counted at each ride length in RIDE_MIX."""
    total = 0.0
    for ride_m, share in RIDE_MIX.items():
        rides = max(reach_m[ride_m] / ride_m, 1e-9)
        total += share * scale(np.log(rides), 0, np.log(FULL_REACH_RIDES))
    return total


def climbing_score(metres_per_km: float, biggest_climb_m: float) -> float:
    return 0.6 * scale(metres_per_km, 2, 12) + 0.4 * scale(biggest_climb_m, 0, 400)


def scenery_score(canopy_share: float, natural_share: float) -> float:
    return max(scale(canopy_share, 0.05, 0.50), scale(natural_share, 0, 0.80))


def rideable_days_score(days_per_year: float) -> float:
    return scale(days_per_year, 120, 300)


def flow_score(stops_per_km: float) -> float:
    return scale(stops_per_km, 3.0, 0.2)


def total_score(components: Mapping[str, float], weights: Mapping[str, float] = WEIGHTS) -> float:
    """Weighted geometric mean, so one weak component costs more than in an average."""
    if set(components) != set(weights):
        raise ValueError(f"components {sorted(components)} don't match weights {sorted(weights)}")
    values = np.maximum([components[name] for name in weights], FLOOR)
    if not np.isfinite(values).all():
        raise ValueError(f"missing component value: {dict(components)}")
    w = np.array([weights[name] for name in weights], dtype=float)
    return float(np.exp(np.sum(w * np.log(values)) / w.sum()))
