"""Measure every street once: people nearby, terrain, scenery and weather."""

import numpy as np
import rasterio
import shapely
from pyproj import Transformer
from rasterio.features import geometry_window
from scipy.ndimage import uniform_filter1d
from scipy.signal import fftconvolve

from cycling_utopia.areas import RAW, Area
from cycling_utopia.network import Network

STEP_M = 30
SMOOTH_STEPS = 3  # 90 m
URBAN_PEOPLE_PER_KM2 = 500
NATURAL = (11, 12, 31, 41, 42, 43, 52, 71, 90, 95)  # NLCD classes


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


def street_points(network: Network):
    """Points every 30 m along every street: x, y, street, first point and number of points."""
    s = network.streets
    lines, length = s["geometry"].to_numpy(), s["length"].to_numpy(float)
    n_points = np.maximum(2, np.round(length / STEP_M).astype(int) + 1)
    street = np.repeat(np.arange(len(s)), n_points)
    first = np.concatenate([[0], np.cumsum(n_points)[:-1]])
    share = (np.arange(len(street)) - first[street]) / (n_points - 1)[street]
    points = shapely.line_interpolate_point(lines[street], share * length[street])
    return shapely.get_x(points), shapely.get_y(points), street, first, n_points


def near_streets(network: Network, area: Area, layer: str, measure) -> np.ndarray:
    """Mean of measure(land layer) within 100 m of each street."""
    x, y, street, _, n_points = street_points(network)
    with rasterio.open(RAW / area.name / f"{layer}.tif") as raster:
        data = raster.read(1).astype("float32")
        data[data == raster.nodata] = np.nan
        if layer == "canopy":
            data[data > 100] = np.nan  # 254 means "not processed"
        crs, transform = raster.crs, raster.transform
    near = disc_mean(np.where(np.isfinite(data), measure(data), np.nan), 100 / 30)
    px, py = Transformer.from_crs(area.utm, crs, always_xy=True).transform(x, y)
    col, row = ~transform * (np.asarray(px), np.asarray(py))
    values = np.nan_to_num(bilinear(near, row - 0.5, col - 0.5))
    return np.bincount(street, values, len(network.streets)) / n_points


def add_terrain_and_land(network: Network, area: Area) -> None:
    """Rise, fall, canopy and natural land for each street, and each node's elevation."""
    s, folder = network.streets, RAW / area.name
    x, y, _, first, n_points = street_points(network)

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

    s["canopy"] = near_streets(network, area, "canopy", lambda percent: percent / 100)
    s["natural"] = near_streets(network, area, "land_cover", lambda c: np.isin(c, NATURAL))


def add_built_up(network: Network, area: Area) -> None:
    """Share of nearby land that is at least 50% (paved) or at least 80% (hard) built over."""
    s = network.streets
    s["paved_land"] = near_streets(network, area, "land_cover", lambda c: np.isin(c, (23, 24)))
    s["hard_land"] = near_streets(network, area, "land_cover", lambda c: c == 24)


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
