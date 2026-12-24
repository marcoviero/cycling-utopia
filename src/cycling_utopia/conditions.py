"""How fast cars go on each street, and how good the weather is at home. See version 9 in the spec."""

import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer

from cycling_utopia import score

MPH = 0.44704  # metres per second
SIDEWAYS_PULL = 2.5  # m/s2 drivers accept in a curve
# Medians of the mapped limits in California, in mph: in the country, in town.
TYPICAL_LIMIT = {
    "motorway": (65, 65), "trunk": (55, 45), "primary": (55, 40), "secondary": (45, 35),
    "tertiary": (40, 30), "unclassified": (35, 25),
}  # fmt: skip
OTHER_LIMIT = 25


def turning(lines: np.ndarray) -> np.ndarray:
    """Radians each line turns through in all, left and right alike."""
    xy, line = shapely.get_coordinates(lines, return_index=True)
    step = np.diff(xy, axis=0)
    inside = (line[1:] == line[:-1]) & (np.hypot(*step.T) > 0)
    heading, owner = np.arctan2(step[inside, 1], step[inside, 0]), line[1:][inside]
    bend = np.abs((np.diff(heading) + np.pi) % (2 * np.pi) - np.pi)
    same = owner[1:] == owner[:-1]
    return np.bincount(owner[1:][same], bend[same], minlength=len(lines))


def car_speed(streets: pd.DataFrame, lines: np.ndarray) -> np.ndarray:
    """Likely mph of cars: the limit, or slower where the road bends."""
    kind = streets["highway"].str.removesuffix("_link")
    country = kind.map({k: v[0] for k, v in TYPICAL_LIMIT.items()}).fillna(OTHER_LIMIT)
    town = kind.map({k: v[1] for k, v in TYPICAL_LIMIT.items()}).fillna(OTHER_LIMIT)
    limit = np.where(streets["urban"].astype(bool), town, country)
    limit = np.where(streets["speed_mph"].notna(), streets["speed_mph"], limit).astype(float)
    radius = streets["length"].to_numpy(float) / np.maximum(turning(lines), 1e-6)
    return np.minimum(limit, np.sqrt(SIDEWAYS_PULL * radius) / MPH)


def seasons(rain: np.ndarray, high: np.ndarray, low: np.ndarray, start: str) -> tuple:
    """Good days a year, the share of good days in the worst three months, and their first month.

    Takes daily values, one row a day. Months count from 0.
    """
    good = (rain < 1) & ((high + low) / 2 > 277.6) & (high < 308.15)  # mm and kelvin
    month = pd.date_range(start, periods=len(good)).month.to_numpy()
    share = np.stack([good[month == m].mean(axis=0) for m in range(1, 13)])
    days = np.array([31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]).reshape(
        -1, *[1] * (share.ndim - 1)
    )
    count = share * days
    season = sum(np.roll(count, -k, axis=0) for k in range(3))
    season = season / sum(np.roll(days, -k, axis=0) for k in range(3))
    return good.mean(axis=0) * 365.25, season.min(axis=0), season.argmin(axis=0)


def good_days(rain: np.ndarray, high: np.ndarray, low: np.ndarray, start: str) -> np.ndarray:
    """Weather score from daily values: the year's good days and its worst season."""
    days, worst, _ = seasons(rain, high, low, start)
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
