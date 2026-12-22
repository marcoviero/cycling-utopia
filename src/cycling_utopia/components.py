"""Measure every street once, then add the measurements up for each front door."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
import rasterio
import shapely
from pyproj import Transformer
from rasterio.features import geometry_window
from scipy.ndimage import uniform_filter1d
from scipy.signal import fftconvolve

from cycling_utopia import score
from cycling_utopia.areas import RAW, Area
from cycling_utopia.connectors import RidingNetwork
from cycling_utopia.network import Network, Router, make_arcs

STEP_M = 30
SMOOTH_STEPS = 3  # 90 m
URBAN_PEOPLE_PER_KM2 = 500
NATURAL = (11, 12, 31, 41, 42, 43, 52, 71, 90, 95)  # NLCD classes
CLIMB_GRADE, CLIMB_DIP_M, CLIMB_MAX_M = 0.03, 10, 25_000


def sample(path, x, y, crs) -> np.ndarray:
    """Raster values at points, bilinear, with NaN for no data."""
    with rasterio.open(path) as raster:
        px, py = Transformer.from_crs(crs, raster.crs, always_xy=True).transform(x, y)
        data = raster.read(1).astype("float32")
        data[data == raster.nodata] = np.nan
        col, row = ~raster.transform * (np.asarray(px), np.asarray(py))
    return bilinear(data, row - 0.5, col - 0.5)


def bilinear(data, row, col) -> np.ndarray:
    row = np.clip(row, 0, data.shape[0] - 1.001)
    col = np.clip(col, 0, data.shape[1] - 1.001)
    r, c = row.astype(int), col.astype(int)
    a, b = row - r, col - c
    return (
        data[r, c] * (1 - a) * (1 - b)
        + data[r + 1, c] * a * (1 - b)
        + data[r, c + 1] * (1 - a) * b
        + data[r + 1, c + 1] * a * b
    )


def disc_mean(data: np.ndarray, radius_cells: float) -> np.ndarray:
    """Mean of the valid cells within a radius of each cell."""
    r = int(np.ceil(radius_cells))
    yy, xx = np.mgrid[-r : r + 1, -r : r + 1]
    disc = (np.hypot(yy, xx) <= radius_cells).astype("float32")
    valid = np.isfinite(data)
    total = fftconvolve(np.where(valid, data, 0).astype("float32"), disc, mode="same")
    count = fftconvolve(valid.astype("float32"), disc, mode="same")
    return np.where(count > 0.5, total / np.maximum(count, 0.5), np.nan)


def add_population(network: Network, area: Area) -> None:
    """People per node (each 100 m cell goes to its nearest car node), and the urban flag."""
    west, south, east, north = area.bbox(45_000)
    with rasterio.open(RAW / "ghsl" / f"{area.ghsl_tile}.tif") as raster:
        to_raster = Transformer.from_crs(4326, raster.crs, always_xy=True)
        box = shapely.box(*to_raster.transform_bounds(west, south, east, north))
        window = geometry_window(raster, [box])
        people = raster.read(1, window=window).astype(float)
        transform, crs = raster.window_transform(window), raster.crs
    people[people < 0] = 0
    rows, cols = np.nonzero(people)
    x, y = transform * (cols + 0.5, rows + 0.5)
    x, y = Transformer.from_crs(crs, area.utm, always_xy=True).transform(x, y)

    s = network.streets
    car_nodes = np.unique(s.loc[s["car_ok"], ["u", "v"]].to_numpy())
    points = shapely.points(network.nodes["x"], network.nodes["y"])
    tree = shapely.STRtree(points[car_nodes])
    (cell, near) = tree.query_nearest(shapely.points(x, y), max_distance=1_000, all_matches=False)
    population = np.zeros(network.n_nodes)
    np.add.at(population, car_nodes[near], people[rows, cols][cell])
    network.nodes["population"] = population

    density = disc_mean(people, 10) * 100  # per 1 ha cell to per square km
    middle = shapely.line_interpolate_point(s["geometry"].to_numpy(), 0.5, normalized=True)
    px, py = Transformer.from_crs(area.utm, crs, always_xy=True).transform(
        shapely.get_x(middle), shapely.get_y(middle)
    )
    col, row = ~transform * (px, py)
    s["urban"] = bilinear(density, row - 0.5, col - 0.5) > URBAN_PEOPLE_PER_KM2


def add_terrain_and_land(network: Network, area: Area) -> None:
    """Rise, fall, canopy and natural land for each street, and each node's elevation."""
    s, folder = network.streets, RAW / area.name
    lines, length = s["geometry"].to_numpy(), s["length"].to_numpy(float)
    n_points = np.maximum(2, np.round(length / STEP_M).astype(int) + 1)
    street = np.repeat(np.arange(len(s)), n_points)
    first = np.concatenate([[0], np.cumsum(n_points)[:-1]])
    share = (np.arange(len(street)) - first[street]) / (n_points - 1)[street]
    points = shapely.line_interpolate_point(lines[street], share * length[street])
    x, y = shapely.get_x(points), shapely.get_y(points)

    z = sample(folder / "elevation.tif", x, y, area.utm)
    z = np.where(np.isfinite(z), z, 0.0)
    node_z = np.zeros(network.n_nodes)
    last = first + n_points - 1
    u, v = s["u"].to_numpy(), s["v"].to_numpy()
    node_z[u], node_z[v] = z[first], z[last]
    rise, fall = np.zeros(len(s)), np.zeros(len(s))
    level = s["level_line"].to_numpy(bool)
    for i in range(len(s)):
        profile = z[first[i] : last[i] + 1]
        if level[i] or len(profile) <= 2:
            step = np.array([profile[-1] - profile[0]])
        else:
            smooth = uniform_filter1d(profile, SMOOTH_STEPS, mode="nearest")
            smooth[0], smooth[-1] = profile[0], profile[-1]  # so that streets join up
            step = np.diff(smooth)
        rise[i], fall[i] = step[step > 0].sum(), -step[step < 0].sum()
    network.nodes["z"] = node_z
    s["rise"], s["fall"] = rise, fall

    for name in ("canopy", "natural"):
        file = folder / ("canopy.tif" if name == "canopy" else "land_cover.tif")
        with rasterio.open(file) as raster:
            data = raster.read(1).astype("float32")
            data[data == raster.nodata] = np.nan
            crs, transform = raster.crs, raster.transform
        if name == "canopy":
            data /= 100
        else:
            data = np.where(np.isfinite(data), np.isin(data, NATURAL), np.nan)
        near = disc_mean(data, 100 / 30)
        px, py = Transformer.from_crs(area.utm, crs, always_xy=True).transform(x, y)
        col, row = ~transform * (np.asarray(px), np.asarray(py))
        values = np.nan_to_num(bilinear(near, row - 0.5, col - 0.5))
        s[name] = np.bincount(street, values, len(s)) / n_points


def add_weather(network: Network, area: Area) -> None:
    """Rideable days a year in the nearest weather cell that has data."""
    folder = RAW / area.name
    data = {v: np.load(folder / f"gridmet_{v}.npz") for v in ("pr", "tmmx", "tmmn")}
    rain, high, low = (data[v]["values"] for v in ("pr", "tmmx", "tmmn"))
    good = (rain < 1) & ((high + low) / 2 > 277.6) & (high < 310.93)
    days = good.mean(axis=0) * 365.25
    days[np.isnan(rain).any(axis=0)] = np.nan
    lon, lat = np.meshgrid(data["pr"]["lon"], data["pr"]["lat"])
    land = np.isfinite(days)
    to_metres = Transformer.from_crs(4326, area.utm, always_xy=True)
    cells = shapely.points(*to_metres.transform(lon[land], lat[land]))
    middle = shapely.line_interpolate_point(
        network.streets["geometry"].to_numpy(), 0.5, normalized=True
    )
    street, cell = shapely.STRtree(cells).query_nearest(middle, all_matches=False)
    result = np.full(len(network.streets), np.nan)
    result[street] = days[land][cell]
    network.streets["rideable_days"] = result


@dataclass
class Climb:
    gain: float
    streets: np.ndarray


def find_climbs(riding: RidingNetwork, cell_m: float = 1_000) -> list[Climb]:
    """The biggest sustained climb to the top of each square km, along quiet or moderate roads.

    A climb averages 3% or more and loses under 10 m on the way. The search follows shortest
    paths downhill from each top, so it can miss a climb that needs a detour.
    """
    network = riding.network
    nodes, s = network.nodes, network.streets
    arcs = make_arcs(network, riding.usable & ~riding.dead_end)
    if len(arcs.tail) == 0:
        return []
    downhill = arcs.reversed()  # walk from the top against the direction of riding
    forward = s["u"].to_numpy()[arcs.street] == arcs.tail
    rise, fall = s["rise"].to_numpy(), s["fall"].to_numpy()
    lost = np.where(forward, fall[arcs.street], rise[arcs.street])  # going up, tail to head
    length = riding.length[arcs.street]
    z = nodes["z"].to_numpy()
    used = np.unique(arcs.tail)
    cells = pd.DataFrame(
        {"node": used, "z": z[used], "cx": nodes["x"].to_numpy()[used] // cell_m,
         "cy": nodes["y"].to_numpy()[used] // cell_m}
    )  # fmt: skip
    tops = cells.loc[cells.groupby(["cx", "cy"])["z"].idxmax(), "node"]
    # Losing height costs a lot, so the search prefers roads that only go down from the top.
    router = Router(network.n_nodes, downhill, length + 200 * lost)
    lowest = z[used].min()
    climbs = []
    for top in tops:
        if z[top] - lowest < 20:
            continue
        # No 3% climb to this top can be longer than its height allows.
        longest = min(CLIMB_MAX_M, (z[top] - lowest) / CLIMB_GRADE)
        tree = router.tree(top, limit=longest + 200 * CLIMB_DIP_M)
        far, dip = tree.total(length), tree.total(lost)
        gain = np.where(np.isfinite(far), z[top] - z, -np.inf)
        ok = (dip <= CLIMB_DIP_M) & (gain >= CLIMB_GRADE * far)
        if not ok.any():
            continue
        bottom = int(np.argmax(np.where(ok, gain, -np.inf)))
        path = []
        node = bottom
        while tree.arc[node] >= 0:
            path.append(arcs.street[tree.arc[node]])
            node = tree.parent[node]
        if gain[bottom] > 10:
            climbs.append(Climb(float(gain[bottom]), np.array(path)))
    return sorted(climbs, key=lambda c: -c.gain)


def street_parts(riding: RidingNetwork) -> dict[str, np.ndarray]:
    """Component scores of each street on its own, used only to rank streets."""
    s = riding.network.streets
    km = np.maximum(riding.length, 1) / 1000
    per_km = (s["rise"] + s["fall"]).to_numpy() / 2 / km
    # Spread each stop over at least 500 m, so a short street isn't ruled out by one signal.
    stops = s["stops"].to_numpy() / np.maximum(km, 0.5)
    return {
        "climbing": np.clip((per_km - 2) / 10, 0, 1),
        "scenery": np.maximum(np.clip((s["canopy"] - 0.05) / 0.45, 0, 1), s["natural"] / 0.8),
        "rideable_days": np.clip((s["rideable_days"].to_numpy() - 120) / 180, 0, 1),
        "flow": np.clip((3 - stops) / 2.8, 0, 1),
    }


def measure_door(
    riding: RidingNetwork, climbs: list[Climb], door: int, weights: dict = score.WEIGHTS
) -> dict[str, float]:
    """Raw measurements and component scores for one door, over the best roads it can reach."""
    s, length = riding.network.streets, riding.length
    is_road = s["is_road"].to_numpy(bool)
    street = {name: np.asarray(v, dtype=float) for name, v in street_parts(riding).items()}
    names = ("climb_per_km", "biggest_climb", "canopy", "natural", "rideable_days", "stops_per_km",
             "ease", "urban", "reachable_km", "picked_km")  # fmt: skip
    raw = dict.fromkeys(names, 0.0)
    parts = dict.fromkeys(("climbing", "scenery", "rideable_days", "flow"), 0.0)
    easy = {}
    for (ride, ease), share in zip(
        riding.ride_ease(door, tuple(score.RIDE_MIX)).items(), score.RIDE_MIX.values(), strict=True
    ):
        ease = ease * is_road
        reachable = ease > 0
        value = score.street_values({**street, "quiet_reach": ease}, weights) * reachable
        metres = score.pick_best(value, length, score.BEST_RIDES * ride)
        easy[ride] = float(metres @ ease)
        if metres.sum() == 0:
            continue  # nothing to ride: these parts stay 0

        def mean(column, metres=metres):
            return float(np.average(s[column].to_numpy(float), weights=metres))

        km = metres.sum() / 1000
        used = metres / np.maximum(length, 0.01)
        in_reach = (c.gain for c in climbs if length[c.streets] @ reachable[c.streets]
                    >= 0.95 * length[c.streets].sum())  # fmt: skip
        one = {
            "climb_per_km": (s["rise"] + s["fall"]).to_numpy() @ used / 2 / km,
            "biggest_climb": next(in_reach, 0.0),
            "canopy": mean("canopy"),
            "natural": mean("natural"),
            "rideable_days": mean("rideable_days"),
            "stops_per_km": s["stops"].to_numpy() @ used / km,
            "ease": easy[ride] / metres.sum(),
            "urban": mean("urban"),
            "reachable_km": length[reachable].sum() / 1000,
            "picked_km": km,
        }
        for name in names:
            raw[name] += share * one[name]
        parts["climbing"] += share * score.climbing_score(one["climb_per_km"], one["biggest_climb"])
        parts["scenery"] += share * score.scenery_score(one["canopy"], one["natural"])
        parts["rideable_days"] += share * score.rideable_days_score(one["rideable_days"])
        parts["flow"] += share * score.flow_score(one["stops_per_km"])
    parts["quiet_reach"] = score.quiet_reach_score(easy)
    return {
        "total": score.total_score(parts, weights),
        **{f"score_{name}": value for name, value in parts.items()},
        **raw,
    }
