"""Turn measurements into component scores and one total. Numbers match docs/scoring-spec.md."""

from collections.abc import Mapping

import numpy as np

WEIGHTS = {"quiet_riding": 45, "climbing": 15, "scenery": 15, "rideable_days": 15, "flow": 10}
FLOOR = 0.05

SPEED_KMH = 22
RIDE_MIX = {1.5 * SPEED_KMH * 1000: 0.7, 3.5 * SPEED_KMH * 1000: 0.3}  # ride length in m: share


def scale(value, zero: float, one: float):
    """0 at `zero`, 1 at `one`, straight between them and clipped outside."""
    return np.clip((value - zero) / (one - zero), 0, 1)


def quiet_riding_score(ease):
    """Ease is a ride's length divided by its effort."""
    return scale(ease, 0.5, 1.0)


def climbing_score(metres_per_km, biggest_climb_m):
    return 0.6 * scale(metres_per_km, 2, 12) + 0.4 * scale(biggest_climb_m, 0, 400)


def scenery_score(canopy_share, natural_share):
    return np.maximum(scale(canopy_share, 0.05, 0.50), scale(natural_share, 0, 0.80))


def rideable_days_score(days_per_year):
    return scale(days_per_year, 120, 300)


def weather_score(days_per_year, worst_season_share):
    """The year's good days, and the share of good days in its worst three months in a row."""
    return np.sqrt(rideable_days_score(days_per_year) * scale(worst_season_share, 0, 2 / 3))


def flow_score(stops_per_km):
    return scale(stops_per_km, 3.0, 0.2)


WORTH_RIDING = 0.70
VARIETY = (0.90, 0.95, 1.00)  # with 0, 1 or 2 other rides worth doing


def rides_score(values: list[float]) -> float:
    """One door's score at one ride length, from its different rides, best first."""
    if not values:
        return 0.0
    others = sum(value >= WORTH_RIDING for value in values[1:])
    return values[0] * VARIETY[min(others, len(VARIETY) - 1)]


MISERY_ALLOWED = 0.15


def misery_factor(miserable_share):
    """What a ride keeps of its score: all of it while no more than 15% of it is miserable."""
    return 1 - np.maximum(miserable_share - MISERY_ALLOWED, 0)


def total_scores(parts: Mapping[str, np.ndarray], weights: Mapping[str, float] = WEIGHTS):
    """Weighted geometric mean, so one weak component costs more than in an average."""
    if set(parts) != set(weights):
        raise ValueError(f"components {sorted(parts)} don't match weights {sorted(weights)}")
    w = np.array([weights[name] for name in weights], dtype=float)
    logs = [np.log(np.maximum(parts[name], FLOOR)) for name in weights]
    return np.exp(sum(a * b for a, b in zip(w, logs, strict=True)) / w.sum())


def total_score(parts: Mapping[str, float], weights: Mapping[str, float] = WEIGHTS) -> float:
    total = float(total_scores(parts, weights))
    if not np.isfinite(total):
        raise ValueError(f"missing component value: {dict(parts)}")
    return total
