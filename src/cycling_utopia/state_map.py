"""Pack a state's ranked cells and regions into site/state-data-<state>.js for the state map.

Run after search.py:
  uv run python -m cycling_utopia.state_map california rides   find routes to draw, one home a cell
  uv run python -m cycling_utopia.state_map california         write the page's data

Rankings that allow gravel are added once they have routes.
"""

import calendar
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

import numpy as np
import pandas as pd
import shapely

from cycling_utopia import download, europe
from cycling_utopia.areas import INTERIM, ROOT
from cycling_utopia.build import PROCESSED
from cycling_utopia.conditions import seasons
from cycling_utopia.connectors import RidingNetwork
from cycling_utopia.country import REGIONS
from cycling_utopia.hexes import ride_line
from cycling_utopia.map_data import encode
from cycling_utopia.regions import (
    RANKINGS,
    all_cells,
    nearest_town,
    ranking,
    region_table,
    to_plane,
)
from cycling_utopia.rides import N_RIDES, RideFinder
from cycling_utopia.score import RIDE_MIX, WEIGHTS, WORTH_RIDING
from cycling_utopia.search import CELL_WIDTH_M, GRAVEL, MORE_RIDES, SAVED_RIDES, roads_near
from cycling_utopia.state import daily_weather

PARTS = list(WEIGHTS)
VIEWS = {
    "lived-in": ("Where people live", "Only cells with at least 5,000 people. The best quarter, up to 300, are ranked."),
    "second": ("Everywhere", "Every cell with homes, including nearly empty country. The best quarter, up to 300, are ranked."),
}  # fmt: skip
STRENGTHS = {
    "quiet_riding": "quiet roads", "climbing": "climbs", "scenery": "scenery",
    "rideable_days": "good weather", "flow": "few stops",
}  # fmt: skip
STRONG, WEAK = 0.90, 0.70
LINES_PER_FILE, ROUTE_WORKERS = 50_000, 3


def reason(parts: dict, weather: str) -> str:
    """What a region is best at, and what holds it back, in a few words. `weather` describes it."""
    best = [STRENGTHS[k] for k in PARTS if parts[k] >= STRONG][:3]
    text = ", ".join(best).capitalize() if best else "No single strength stands out"
    worst = min(PARTS, key=lambda k: parts[k])
    if parts[worst] >= WEAK:
        return text + ("" if best else ", but nothing is weak")
    limits = {
        "quiet_riding": "traffic is hard to avoid",
        "climbing": "not much climbing",
        "scenery": "less green around the rides",
        "rideable_days": weather,
        "flow": f"about {3 - 2.8 * parts['flow']:.1f} stops per km",
    }
    return text + ", but " + limits[worst]


def weather_text(days: float, share: float, month: int) -> str:
    names = [calendar.month_name[(int(month) + k) % 12 + 1] for k in (0, 2)]
    return (
        f"about {round(days, -1):.0f} good days a year, "
        f"and only {round(100 * share):.0f}% of days are good from {names[0]} to {names[1]}"
    )


def home_heights(state: str, cells: pd.DataFrame) -> np.ndarray:
    """The middle height of each cell's homes."""
    folder = INTERIM / state
    homes = pd.read_parquet(folder / "homes.parquet")
    z = pd.read_parquet(folder / "ready-nodes.parquet", columns=["z"])["z"].to_numpy()
    middle = homes.assign(z=z[homes["node"]]).groupby(["q", "r"])["z"].median()
    return middle.loc[list(zip(cells["q"], cells["r"], strict=True))].to_numpy()


def cell_weather(state: str, best: pd.DataFrame) -> list[str]:
    """Words for the weather in the middle of each cell."""
    lon, lat = to_plane(state).transform(best["x"], best["y"], direction="INVERSE")
    pad = 0.1
    weather = daily_weather(state, (min(lon) - pad, min(lat) - pad, max(lon) + pad, max(lat) + pad))
    grid = weather["pr"]
    row = np.abs(np.subtract.outer(lat, grid["lat"])).argmin(axis=1)
    col = np.abs(np.subtract.outer(lon, grid["lon"])).argmin(axis=1)
    rain, high, low = (weather[v]["values"][:, row, col] for v in ("pr", "tmmx", "tmmn"))
    if "height" in weather:  # move temperatures to where the homes are
        above = home_heights(state, best) - weather["height"][row, col]
        high, low = high - above * europe.COLDER_PER_M, low - above * europe.COLDER_PER_M
    wind = weather["wind"]["values"][:, row, col] if "wind" in weather else None
    found = seasons(rain, high, low, f"{download.YEARS[0]}-01-01", wind)
    known = ~np.isnan(rain).any(axis=0)
    texts = [weather_text(*values) for values in zip(*found, strict=True)]
    return [t if ok else "poor weather for part of the year" for t, ok in zip(texts, known)]


def typical_home(state: str, pass_name: str, q: int, r: int) -> int:
    """The home whose score is nearest the cell's median."""
    scores = pd.read_parquet(PROCESSED / state / pass_name / f"scores-{q}_{r}.parquet")
    middle = scores[scores["traffic"] == "middle"]
    return int(middle.loc[(middle["total"] - middle["total"].median()).abs().idxmin(), "door"])


def good_rides(rides: pd.DataFrame, homes: int) -> float:
    """Different rides worth doing from an average home, short and long, at middle traffic."""
    if homes == 0 or rides.empty:
        return 0.0
    good = rides["value"] >= WORTH_RIDING
    # Some states have more rides saved. Count the same number everywhere.
    good &= (rides["rank"] <= N_RIDES) & (rides["traffic"] == "middle")
    return float(good.sum() / homes)


def cell_good_rides(state: str, pass_name: str, q: int, r: int) -> float:
    folder = PROCESSED / state / pass_name
    homes = pd.read_parquet(folder / f"scores-{q}_{r}.parquet", columns=["door"])["door"].nunique()
    columns = ["value", "traffic", "rank"]
    return good_rides(pd.read_parquet(folder / f"rides-{q}_{r}.parquet", columns=columns), homes)


def split_lines(state: str) -> None:
    """Keep street lines in small files, each covering a run of row numbers."""
    folder = INTERIM / state / "lines"
    if folder.exists():
        return
    lines = pd.read_parquet(INTERIM / state / "ready-streets.parquet", columns=["geometry"])
    lines = lines.reset_index(drop=True)
    partial = folder.with_name("lines-partial")
    partial.mkdir(exist_ok=True)
    for start in range(0, len(lines), LINES_PER_FILE):
        part = lines.iloc[start : start + LINES_PER_FILE]
        part.to_parquet(partial / f"{start // LINES_PER_FILE}.parquet")
    partial.rename(folder)


class Lines:
    """Street lines by position in a network, read only when a ride uses them."""

    def __init__(self, state: str, rows: np.ndarray):
        self.folder, self.rows, self.files = INTERIM / state / "lines", rows, {}

    def __getitem__(self, street: int):
        number, place = divmod(int(self.rows[street]), LINES_PER_FILE)
        if number not in self.files:
            self.files[number] = pd.read_parquet(self.folder / f"{number}.parquet")["geometry"]
        return shapely.from_wkb(self.files[number].iloc[place])


def worth_showing(rides: list) -> list:
    """The first few rides, and any after them that are worth doing. Best first."""
    return rides[:N_RIDES] + [ride for ride in rides[N_RIDES:] if ride.value >= WORTH_RIDING]


def cell_routes(state: str, pass_name: str, q: int, r: int, x: float, y: float) -> pd.DataFrame:
    """The best rides of each length from a cell's typical home, with their lines."""
    network = roads_near(state, x, y, pass_name.endswith(GRAVEL))
    lines = Lines(state, network.streets["row"].to_numpy())
    home = typical_home(state, pass_name, q, r)
    door = int(np.flatnonzero(network.nodes["node_id"].to_numpy() == home)[0])
    finder = RideFinder(RidingNetwork(network, network.streets["cars_middle"].to_numpy()))
    rows = []
    for ride_m in RIDE_MIX:
        finder.prepare(np.array([door]), ride_m)
        found = finder.rides_to_show(door, ride_m, SAVED_RIDES.get(state, MORE_RIDES))
        for rank, ride in enumerate(worth_showing(found), start=1):
            line = shapely.to_wkb(ride_line(ride, network, finder, lines))
            used = network.streets.iloc[finder.riding.arcs.street[ride.arcs]]
            surface = {
                f"{k}_km": used.loc[used[k], "length"].sum() / 1000
                for k in ("gravel", "surface_guessed")
            }
            row = {"ride_m": ride_m, "rank": rank, "value": ride.value, **ride.raw, **surface}
            rows.append(row | {"line": line})
    return pd.DataFrame(rows).assign(q=q, r=r, door=home, ranking=pass_name)


def find_routes(state: str, passes: list[str]) -> None:
    """Routes for whole rankings, one file each. Joined maps reuse their areas' routes."""
    areas = REGIONS[state].joins or (state,)
    for area in areas:
        split_lines(area)
    for name in passes:
        cells = ranking(state, name)
        done = pd.DataFrame(columns=["q", "r", "area"])
        if REGIONS[state].joins:
            saved = [PROCESSED / area / f"routes-{name}.parquet" for area in areas]
            done = pd.concat(
                [pd.read_parquet(p).assign(area=a) for a, p in zip(areas, saved) if p.exists()]
            ).merge(cells[["q", "r", "area"]])
        have = set(zip(done["q"], done["r"], strict=True))
        jobs = [
            (c.area, name, c.q, c.r, c.x, c.y) for c in cells.itertuples() if (c.q, c.r) not in have
        ]
        with ProcessPoolExecutor(ROUTE_WORKERS, mp_context=get_context("spawn")) as pool:
            found = list(pool.map(cell_routes, *zip(*jobs, strict=True))) if jobs else []
        if len(done):
            found.append(done.drop(columns="area"))
        found = pd.concat(found, ignore_index=True)
        (PROCESSED / state).mkdir(exist_ok=True)
        found.to_parquet(PROCESSED / state / f"routes-{name}.parquet")
        print(f"{name}: {len(jobs)} cells searched, {len(found)} routes", flush=True)


def outline(state: str, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Cell corners in degrees, one closed ring a row."""
    angle = np.radians(np.arange(30, 391, 60))
    radius = CELL_WIDTH_M / np.sqrt(3)
    cx = np.add.outer(x, radius * np.cos(angle))
    cy = np.add.outer(y, radius * np.sin(angle))
    lon, lat = to_plane(state).transform(cx.ravel(), cy.ravel(), direction="INVERSE")
    return np.column_stack([lon, lat]).round(4).reshape(len(x), -1, 2)


def region_name(towns: list[str]) -> str:
    return " and ".join(towns) if len(towns) < 3 else ", ".join(towns[:3])


def packed_route(row, state: str) -> dict:
    xy = shapely.get_coordinates(shapely.from_wkb(row.line))
    degrees = np.column_stack(to_plane(state).transform(*xy.T, direction="INVERSE"))
    return {
        "score": round(row.value, 2), "km": round(row.ride_km, 1), "climb": round(row.climb_per_km * row.ride_km),
        "stops": round(row.stops_per_km * row.ride_km), "line": encode(degrees),
        "repeated": round(row.repeated, 2), "gravel": round(row.gravel_km), "guessed": round(100 * row.surface_guessed_km / row.ride_km),
    }  # fmt: skip


def view_data(state: str, pass_name: str, number: dict, rings: np.ndarray) -> dict:
    routes = pd.read_parquet(PROCESSED / state / f"routes-{pass_name}.parquet")
    best = ranking(state, pass_name)
    for area, group in best.groupby("area"):
        best.loc[group.index, "weather"] = cell_weather(area, group)
    best["good_rides"] = [cell_good_rides(c.area, pass_name, c.q, c.r) for c in best.itertuples()]
    best["i"] = [number[c] for c in zip(best["q"], best["r"], strict=True)]
    drawn: dict = {}
    for row in routes.sort_values("rank").itertuples():
        drawn.setdefault((row.q, row.r, row.ride_m), []).append(packed_route(row, state))
    cells, regions = {}, []
    for place, region in enumerate(region_table(best).itertuples()):
        group = best[best["region"] == region.region].sort_values("total", ascending=False)
        for c in group.itertuples():
            cells[c.i] = {
                "score": round(c.total, 3), "low": round(c.low, 3), "high": round(c.high, 3),
                "parts": [round(getattr(c, k), 3) for k in PARTS], "region": place,
                "goodRides": round(c.good_rides, 1),
                "rides": [drawn.get((c.q, c.r, ride_m), []) for ride_m in sorted(RIDE_MIX)],
            }  # fmt: skip
        parts = group[PARTS].median()
        shape = shapely.unary_union(shapely.polygons(rings[group["i"]]), grid_size=1e-4)
        regions.append({
            "name": region_name(region.towns), "best": round(region.best, 3),
            "median": round(region.median, 3), "people": round(region.people),
            "low": round(group["low"].median(), 3), "high": round(group["high"].median(), 3),
            "parts": parts.round(3).tolist(), "goodRides": round(group["good_rides"].median(), 1),
            # Its best cell, so that a wooded town isn't described by its neighbors.
            "reason": reason(group.iloc[0][PARTS].to_dict(), group.iloc[0]["weather"]),
            "cells": group["i"].tolist(), "outline": shapely.geometry.mapping(shape),
        })  # fmt: skip
    name, about = VIEWS[pass_name.removesuffix(GRAVEL)]
    gravel = pass_name.endswith(GRAVEL)
    rough = all_cells(state, gravel)
    order = [number[c] for c in zip(rough["q"], rough["r"], strict=True)]
    rough = rough.assign(i=order).set_index("i").sort_index()
    return {
        "name": name, "about": about, "people": RANKINGS[pass_name], "gravel": gravel,
        "quick": rough["total"].round(3).tolist(), "quickParts": rough[PARTS].round(2).values.tolist(),
        "cells": cells, "regions": regions,
    }  # fmt: skip


def main(state: str) -> None:
    cells = all_cells(state)
    x, y = cells["x"].to_numpy(), cells["y"].to_numpy()
    rings, towns = outline(state, x, y), nearest_town(state, x, y)
    number = {c: i for i, c in enumerate(zip(cells["q"], cells["r"], strict=True))}
    data = {
        "names": PARTS,
        "box": [rings.min(axis=(0, 1)).tolist(), rings.max(axis=(0, 1)).tolist()],
        "cells": [
            {"ring": ring.tolist(), "town": town, "people": round(c.people)}
            for c, ring, town in zip(cells.itertuples(), rings, towns, strict=True)
        ],
        "views": [
            view_data(state, name, number, rings)
            for name in RANKINGS
            if (PROCESSED / state / f"routes-{name}.parquet").exists()
        ],
    }  # fmt: skip
    path = ROOT / f"site/state-data-{state}.js"
    path.write_text("window.CYCLING_STATE = " + json.dumps(data, separators=(",", ":")) + ";\n")
    print(f"{path.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    if sys.argv[2:3] == ["rides"]:
        find_routes(sys.argv[1], sys.argv[3:] or list(VIEWS))
    else:
        main(sys.argv[1])
