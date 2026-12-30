"""How fast cars go on each street, and how good the weather is at home. See version 9 in the spec."""

import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer

from cycling_utopia import score
from cycling_utopia.country import UNITED_STATES, Country

MPH = 0.44704  # metres per second
LIMIT_CLASSES = (
    "motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential",
)  # fmt: skip
FEWEST_LIMITS = 30  # mapped streets needed to name a typical limit
SIDEWAYS_PULL = 2.5  # m/s2 drivers accept in a curve


def turning(lines: np.ndarray) -> np.ndarray:
    """Radians each line turns through in all, left and right alike."""
    xy, line = shapely.get_coordinates(lines, return_index=True)
    step = np.diff(xy, axis=0)
    inside = (line[1:] == line[:-1]) & (np.hypot(*step.T) > 0)
    heading, owner = np.arctan2(step[inside, 1], step[inside, 0]), line[1:][inside]
    bend = np.abs((np.diff(heading) + np.pi) % (2 * np.pi) - np.pi)
    same = owner[1:] == owner[:-1]
    return np.bincount(owner[1:][same], bend[same], minlength=len(lines))


def typical_limits(streets: pd.DataFrame, by_length: bool = False) -> dict[str, tuple[int, int]]:
    """Middle mapped limit in mph by class: in the country, in town. For country.py.

    With `by_length`, country roads count by their length, so that many short streets in villages
    don't outweigh the open road between them.
    """
    mapped = streets[streets["speed_mph"].notna()]
    kind = mapped["highway"].str.removesuffix("_link")
    result, below = {}, (None, None)
    for name in reversed(LIMIT_CLASSES):
        limits = []
        for town, value in zip((False, True), below, strict=True):
            group = mapped[(kind == name) & (mapped["urban"] == town)]
            if len(group) >= FEWEST_LIMITS:
                value = middle(group, by_length and not town)
            limits.append(value)
        below = result[name] = tuple(limits)
    return dict(reversed(result.items()))


def middle(streets: pd.DataFrame, by_length: bool) -> int:
    if not by_length:
        return round(float(streets["speed_mph"].median()))
    streets = streets.sort_values("speed_mph")
    along = streets["length"].cumsum().to_numpy()
    return round(float(streets["speed_mph"].iloc[np.searchsorted(along, along[-1] / 2)]))


def car_speed(
    streets: pd.DataFrame, lines: np.ndarray, country: Country = UNITED_STATES
) -> np.ndarray:
    """Likely mph of cars: the limit, or slower where the road bends."""
    if country.typical_limit is None:
        raise ValueError(f"typical speed limits for {country.name} haven't been measured")
    kind, typical = streets["highway"].str.removesuffix("_link"), country.typical_limit
    outside = kind.map({k: v[0] for k, v in typical.items()}).fillna(country.other_limit)
    town = kind.map({k: v[1] for k, v in typical.items()}).fillna(country.other_limit)
    limit = np.where(streets["urban"].astype(bool), town, outside)
    limit = np.where(streets["speed_mph"].notna(), streets["speed_mph"], limit).astype(float)
    radius = streets["length"].to_numpy(float) / np.maximum(turning(lines), 1e-6)
    return np.minimum(limit, np.sqrt(SIDEWAYS_PULL * radius) / MPH)


WINDY_M_S = 6.0  # the average over 24 hours, 10 m above the ground


def seasons(
    rain: np.ndarray, high: np.ndarray, low: np.ndarray, start: str, wind: np.ndarray | None = None
) -> tuple:
    """Good days a year, the share of good days in the worst three months, and their first month.

    Takes daily values, one row a day. Months count from 0. American scores leave wind out,
    because no wind map there was trusted.
    """
    good = (rain < 1) & ((high + low) / 2 > 277.6) & (high < 308.15)  # mm and kelvin
    if wind is not None:
        good &= wind < WINDY_M_S
    month = pd.date_range(start, periods=len(good)).month.to_numpy()
    share = np.stack([good[month == m].mean(axis=0) for m in range(1, 13)])
    days = np.array([31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]).reshape(
        -1, *[1] * (share.ndim - 1)
    )
    count = share * days
    season = sum(np.roll(count, -k, axis=0) for k in range(3))
    season = season / sum(np.roll(days, -k, axis=0) for k in range(3))
    return good.mean(axis=0) * 365.25, season.min(axis=0), season.argmin(axis=0)


def good_days(
    rain: np.ndarray, high: np.ndarray, low: np.ndarray, start: str, wind: np.ndarray | None = None
) -> np.ndarray:
    """Weather score from daily values: the year's good days and its worst season."""
    days, worst, _ = seasons(rain, high, low, start, wind)
    return np.where(np.isnan(rain).any(axis=0), np.nan, score.weather_score(days, worst))


def home_weather(x, y, crs: int, weather: dict, start: str) -> np.ndarray:
    """Weather score at points, from the nearest grid cell that has data."""
    rain, high, low = (weather[v]["values"] for v in ("pr", "tmmx", "tmmn"))
    grid = good_days(rain, high, low, start)
    lon, lat = np.meshgrid(weather["pr"]["lon"], weather["pr"]["lat"])
    land = np.isfinite(grid)
    to_metres = Transformer.from_crs(4326, crs, always_xy=True)
    cells = shapely.points(*to_metres.transform(lon[land], lat[land]))
    point, cell = shapely.STRtree(cells).query_nearest(shapely.points(x, y), all_matches=False)
    result = np.full(len(x), np.nan)
    result[point] = grid[land][cell]
    return result
