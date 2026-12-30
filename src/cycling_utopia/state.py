"""Measure every road in a state, once, with the same measures as a single area.

Run after state_roads: uv run python -m cycling_utopia.state california
Finished pieces are kept, so it can be stopped and started again.
"""

import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from multiprocessing import get_context
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import shapely
from pyproj import Transformer
from rasterio.features import geometry_window
from rasterio.warp import transform_bounds

from cycling_utopia import download, europe, french_counts
from cycling_utopia.areas import INTERIM, RAW
from cycling_utopia.components import (
    add_built_up,
    add_population,
    add_terrain_and_land,
    add_weather,
)
from cycling_utopia.conditions import car_speed, home_weather
from cycling_utopia.country import REGIONS
from cycling_utopia.counts import hpms_traffic, use_counts
from cycling_utopia.network import Network
from cycling_utopia.state_roads import PROJECTION
from cycling_utopia.traffic import FLOW_RANGE, _load_trips, table_traffic

BLOCK_M = 100_000
MARGIN_M = 3_000
ORIGIN_CELL_M, ORIGINS_PER_CELL, REACH_M = 25_000, 100, 35_000
# Census code, and the latitudes between which some of the extract may be in another country.
BORDER = {"california": ("06", -90, 32.75), "washington": ("53", 48.97, 90)}
BORDER_STRIP_M = 50  # the census outline is a few metres off, and streets run along the fence
MOST_WITHOUT_LAND = 0.001  # of a block's streets, before it counts as a failed download
WORKERS = 6
GLOBAL_POPULATION = (
    "/vsicurl/https://jrc-ghsl.s3.eu-central-1.amazonaws.com/ghs-pop/r2023a/54009/100m/2020/"
    "GHS_POP_E2020_GLOBE_R2023A_54009_100_V1_0.tif"
)
BLOCK_MEASURES = [
    "rise", "fall", "canopy", "natural", "paved_land", "hard_land", "rideable_days", "published",
]  # fmt: skip


@dataclass(frozen=True)
class Box:
    """A rectangle of a state that the single-area code can treat as an Area."""

    name: str  # also its folder under data/raw
    utm: int
    bounds: tuple[float, float, float, float]  # in metres
    ghsl_tile: str = ""

    def bbox(self, _radius_m: float = 0) -> tuple[float, float, float, float]:
        return transform_bounds(self.utm, 4326, *self.bounds)


def part_of(network: Network, rows: np.ndarray) -> Network:
    """Some of a network's streets as a network of their own. Keeps the original numbers."""
    streets = network.streets.iloc[rows].copy()
    used, ends = np.unique(streets[["u", "v"]].to_numpy(), return_inverse=True)
    ends = ends.reshape(-1, 2)
    streets["u"], streets["v"] = ends[:, 0], ends[:, 1]
    streets["street_id"] = rows
    nodes = network.nodes.iloc[used].copy()
    nodes["node_id"] = used
    return Network(nodes, streets)


def load_roads(state: str) -> Network:
    folder = INTERIM / state
    streets = pd.read_parquet(folder / "streets.parquet")
    streets["geometry"] = shapely.from_wkb(streets["geometry"])
    return Network(pd.read_parquet(folder / "nodes.parquet"), streets)


def middles(network: Network) -> np.ndarray:
    """Roughly where each street is: halfway between its ends."""
    xy = network.nodes[["x", "y"]].to_numpy()
    return (xy[network.streets["u"]] + xy[network.streets["v"]]) / 2


def on_the_street(network: Network) -> np.ndarray:
    """The point halfway along each street."""
    lines = network.streets["geometry"].to_numpy()
    point = shapely.line_interpolate_point(lines, 0.5, normalized=True)
    return np.column_stack([shapely.get_x(point), shapely.get_y(point)])


def daily_weather(state: str, bounds) -> dict[str, dict[str, np.ndarray]]:
    """Daily weather from whichever source covers the region."""
    if REGIONS[state].country.european:
        return europe.eobs(bounds, download.YEARS)
    return state_weather(bounds)


def new_weather(state: str) -> None:
    """Work out the weather at every junction of a finished European region again."""
    path = INTERIM / state / "ready-nodes.parquet"
    nodes = pd.read_parquet(path)
    x, y = nodes["x"].to_numpy(), nodes["y"].to_numpy()
    lon, lat = Transformer.from_crs(PROJECTION[state], 4326, always_xy=True).transform(x, y)
    pad = 0.1
    bounds = (lon.min() - pad, lat.min() - pad, lon.max() + pad, lat.max() + pad)
    weather = daily_weather(state, bounds)
    nodes["weather"] = europe.weather_at_height(
        x, y, nodes["z"], PROJECTION[state], weather, f"{download.YEARS[0]}-01-01"
    )
    if nodes["weather"].isna().any():
        raise ValueError(f"{nodes['weather'].isna().sum()} junctions have no weather")
    part = path.with_suffix(".part")
    nodes.to_parquet(part)
    part.replace(path)


def state_weather(bounds) -> dict[str, dict[str, np.ndarray]]:
    """Daily weather for a state, from gridMET's yearly files.

    Fetch them first from https://www.northwestknowledge.net/metdata/data/ into data/raw/gridmet.
    The service the single areas use can't take a state's worth of requests.
    """
    west, south, east, north = bounds
    weather = {}
    for variable in download.GRIDMET_VARIABLES:
        years = []
        for year in range(download.YEARS[0], download.YEARS[1] + 1):
            with rasterio.open(RAW / "gridmet" / f"{variable}_{year}.nc") as raster:
                step = raster.transform.a
                col0 = max(int((west - raster.transform.c) / step) - 2, 0)
                row0 = max(int((raster.transform.f - north) / step) - 2, 0)
                window = rasterio.windows.Window(
                    col0,
                    row0,
                    min(int((east - west) / step) + 5, raster.width - col0),
                    min(int((north - south) / step) + 5, raster.height - row0),
                )
                raw = raster.read(window=window).astype("float32")
                values = raw * raster.scales[0] + raster.offsets[0]
                values[(raw < 0) | (raw >= 32767)] = np.nan
                where = raster.window_transform(window)
            days = 366 if year % 4 == 0 else 365
            if len(values) != days:
                raise ValueError(f"{variable} {year} has {len(values)} days")
            years.append(values)
        whole = np.concatenate(years)
        weather[variable] = {
            "values": whole,
            "lat": where.f + (np.arange(whole.shape[1]) + 0.5) * where.e,
            "lon": where.c + (np.arange(whole.shape[2]) + 0.5) * where.a,
        }
    return weather


def save_block_weather(weather: dict, box: Box) -> None:
    """Write one block's part where add_weather looks for it."""
    west, south, east, north = box.bbox()
    folder = RAW / box.name
    folder.mkdir(parents=True, exist_ok=True)
    margin = 0.1  # degrees, so that coasts find a cell over land
    for variable in download.GRIDMET_VARIABLES:
        data = weather[variable]
        path = folder / f"gridmet_{variable}.npz"
        if path.exists():
            continue
        rows = (data["lat"] > south - margin) & (data["lat"] < north + margin)
        cols = (data["lon"] > west - margin) & (data["lon"] < east + margin)
        np.savez_compressed(
            path, values=data["values"][:, rows][:, :, cols], lat=data["lat"][rows],
            lon=data["lon"][cols],
        )  # fmt: skip


def measure_block(box: Box, network: Network, path, node_path) -> str:
    start = time.time()
    european = REGIONS[box.name.split("/")[0]].country.european
    if european:
        europe.elevation(box, network.streets["geometry"].to_numpy())
        europe.land(box)
    else:
        download.download(box, with_roads=False, with_population=False)
    fetched = time.time()
    add_terrain_and_land(network, box)
    add_built_up(network, box)
    add_weather(network, box)
    # French counts are added later, because one can reach into the next block.
    has_counts = not european and len(pd.read_parquet(RAW / box.name / "hpms.parquet")) > 0
    network.streets["published"] = hpms_traffic(network, box) if has_counts else np.nan
    network.nodes[["node_id", "z"]].to_parquet(node_path)
    network.streets[["street_id", *BLOCK_MEASURES]].to_parquet(path)
    return (
        f"{box.name}: {len(network.streets):,} streets, download {fetched - start:.0f} s, "
        f"measure {time.time() - fetched:.0f} s"
    )


def measure_blocks(state: str, network: Network) -> None:
    """Terrain, land, weather and published traffic, a few blocks at a time."""
    folder = INTERIM / state / "blocks"
    folder.mkdir(exist_ok=True)
    block = np.floor(middles(network) / BLOCK_M).astype(int)
    groups = pd.DataFrame(block, columns=["i", "j"]).groupby(["i", "j"]).indices
    todo = {}
    for (i, j), rows in groups.items():
        path = folder / f"{i}_{j}.parquet"
        if path.exists():
            continue
        part = part_of(network, rows)
        west, south, east, north = shapely.total_bounds(part.streets["geometry"].to_numpy())
        bounds = (west - MARGIN_M, south - MARGIN_M, east + MARGIN_M, north + MARGIN_M)
        box = Box(f"{state}/{i}_{j}", PROJECTION[state], bounds)
        todo[box] = (part, path, folder / f"nodes-{i}_{j}.parquet")
    print(f"{len(groups)} blocks, {len(todo)} to do", flush=True)
    if todo:
        corners = np.array([box.bbox() for box in todo])
        weather = daily_weather(state, (*corners[:, :2].min(axis=0), *corners[:, 2:].max(axis=0)))
        for box in todo:
            save_block_weather(weather, box)
        del weather
    failed = []
    # Two at a time, to go easy on the public servers.
    with ProcessPoolExecutor(2, mp_context=get_context("spawn")) as pool:
        tasks = {pool.submit(measure_block, box, *rest): box for box, rest in todo.items()}
        for task in as_completed(tasks):
            if error := task.exception():
                failed.append(tasks[task].name)
                print(f"FAILED {tasks[task].name}: {error!r}", flush=True)
            else:
                print(task.result(), flush=True)
    if failed:
        raise SystemExit(f"{len(failed)} blocks failed; run again to retry")


def abroad(state: str, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Which points are in Mexico, Canada or Andorra. Road extracts run past the border."""
    if REGIONS[state].country.european:
        return europe.in_andorra(x, y, PROJECTION[state])
    if state not in BORDER:
        return np.zeros(len(x), bool)
    code, south, north = BORDER[state]
    lat = Transformer.from_crs(PROJECTION[state], 4326, always_xy=True).transform(x, y)[1]
    tracts = gpd.read_file(RAW / "census" / f"tracts{code}.zip").to_crs(PROJECTION[state])
    outline = shapely.union_all(tracts.geometry.to_numpy()).buffer(-BORDER_STRIP_M)
    shapely.prepare(outline)
    result = (np.asarray(lat) > south) & (np.asarray(lat) < north)
    result[result] = ~shapely.contains_xy(outline, np.asarray(x)[result], np.asarray(y)[result])
    return result


def without_data(path: Path, x: np.ndarray, y: np.ndarray, crs: int) -> int:
    """How many points fall on a pixel of a raster that has no data."""
    with rasterio.open(path) as raster:
        px, py = Transformer.from_crs(crs, raster.crs, always_xy=True).transform(x, y)
        col, row = ~raster.transform * (np.asarray(px), np.asarray(py))
        data = raster.read(1)
        row = np.clip(row.astype(int), 0, data.shape[0] - 1)
        col = np.clip(col.astype(int), 0, data.shape[1] - 1)
        found = data[row, col]
        return int((~np.isfinite(found) | (found == raster.nodata)).sum())


def check_land(state: str, network: Network, outside: np.ndarray) -> None:
    """Stop if a land layer has a hole. The server sometimes sends a picture with parts blank."""
    at = middles(network)
    block = np.floor(at / BLOCK_M).astype(int)
    if REGIONS[state].country.european:
        # Abroad, heights are only fetched near roads, and the point halfway between
        # the ends of a winding street can be far from it.
        at = on_the_street(network)
    jobs = []
    for (i, j), rows in pd.DataFrame(block).groupby([0, 1]).indices.items():
        rows = rows[~outside[rows]]
        for layer in ("canopy", "land_cover", "elevation"):
            jobs.append((RAW / state / f"{i}_{j}" / f"{layer}.tif", rows))
    with ThreadPoolExecutor(3) as pool:
        missing = pool.map(lambda job: without_data(job[0], *at[job[1]].T, PROJECTION[state]), jobs)
        holes = [
            f"{path}: {n:,} of {len(rows):,} streets have no data"
            for (path, rows), n in zip(jobs, missing, strict=True)
            if n > max(MOST_WITHOUT_LAND * len(rows), 5)
        ]
    if holes:
        raise SystemExit("Holes in the land data. Fetch these again:\n" + "\n".join(holes))


def state_population(state: str, bounds) -> Box:
    """Cut the state out of the global population grid."""
    path = RAW / "ghsl" / f"{state}.tif"
    box = Box(state, PROJECTION[state], bounds, state)
    if not path.exists():
        with (
            rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"),
            rasterio.open(GLOBAL_POPULATION) as raster,
        ):
            wide = transform_bounds(4326, raster.crs, *box.bbox())
            pad = 5_000
            shape = shapely.box(wide[0] - pad, wide[1] - pad, wide[2] + pad, wide[3] + pad)
            window = geometry_window(raster, [shape])
            people = raster.read(1, window=window).astype("float32")
            profile = {
                "driver": "GTiff", "dtype": "float32", "count": 1, "crs": raster.crs,
                "height": people.shape[0], "width": people.shape[1], "nodata": -200,
                "transform": raster.window_transform(window), "compress": "deflate",
                "tiled": True,
            }  # fmt: skip
        part = path.with_suffix(".part.tif")
        with rasterio.open(part, "w", **profile) as out:
            out.write(people, 1)
        part.rename(path)
    return box


_shared: dict = {}


def _share(network: Network, trips_per_person: float) -> None:
    _shared["trips"] = trips_per_person
    _shared["network"] = network
    _shared["at"] = middles(network)


def _cell_flow(i: int, j: int) -> tuple[np.ndarray, np.ndarray]:
    """Traffic from trips that start in one cell."""
    network, at = _shared["network"], _shared["at"]
    west, south = i * ORIGIN_CELL_M, j * ORIGIN_CELL_M
    low = np.array([west, south]) - REACH_M
    high = np.array([west, south]) + ORIGIN_CELL_M + REACH_M
    part = part_of(network, np.flatnonzero(((at >= low) & (at < high)).all(axis=1)))
    xy = part.nodes[["x", "y"]].to_numpy()
    here = (np.floor(xy / ORIGIN_CELL_M).astype(int) == [i, j]).all(axis=1)
    people = part.nodes["population"].to_numpy(float)
    origins = np.flatnonzero(here & (people > 0))
    trips = people[origins] * _shared["trips"]
    if len(origins) > ORIGINS_PER_CELL:
        rng = np.random.default_rng([i + 10_000, j + 10_000])
        total = trips.sum()
        origins = rng.choice(origins, ORIGINS_PER_CELL, p=trips / total, replace=False)
        trips = np.full(ORIGINS_PER_CELL, total / ORIGINS_PER_CELL)
    flow = _load_trips(part, origins, trips)
    used = np.flatnonzero(flow)
    return part.streets["street_id"].to_numpy()[used], flow[used]


def state_flow(network: Network, trips_per_person: float) -> np.ndarray:
    """Cars per day if everyone drives the fastest route, for the whole state."""
    s = network.streets
    cars = np.flatnonzero(s["car_ok"])
    columns = ["u", "v", "length", "highway", "speed_mph", "oneway", "car_ok"]
    slim = Network(network.nodes[["x", "y", "population"]], s.iloc[cars][columns])
    lived_in = network.nodes.loc[network.nodes["population"] > 0, ["x", "y"]].to_numpy()
    cells = np.unique(np.floor(lived_in / ORIGIN_CELL_M).astype(int), axis=0)
    flow = np.zeros(len(s))
    start = time.time()
    with ProcessPoolExecutor(
        WORKERS, get_context("spawn"), _share, (slim, trips_per_person)
    ) as pool:
        tasks = [pool.submit(_cell_flow, int(i), int(j)) for i, j in cells]
        for done, task in enumerate(as_completed(tasks), 1):
            rows, extra = task.result()
            np.add.at(flow, cars[rows], extra)
            if done % 100 == 0:
                print(f"  {done}/{len(cells)} cells, {time.time() - start:.0f} s", flush=True)
    return flow


def add_people_and_trips(state: str, network: Network) -> Box:
    """People per junction, the urban flag, and car trips. Saved, so it can be read again."""
    folder, country = INTERIM / state, REGIONS[state].country
    s, nodes = network.streets, network.nodes
    x, y = nodes["x"], nodes["y"]
    box = state_population(state, (x.min(), y.min(), x.max(), y.max()))
    flow_file = folder / "flow.parquet"
    if flow_file.exists():
        saved = pd.read_parquet(flow_file)
        s["flow"], s["urban"] = saved["flow"], saved["urban"]
        nodes["population"] = pd.read_parquet(folder / "population.parquet")["population"]
    else:
        add_population(network, box)
        nodes.loc[abroad(state, x.to_numpy(), y.to_numpy()), "population"] = 0
        print(f"{nodes['population'].sum():,.0f} people on the network", flush=True)
        s["flow"] = state_flow(network, country.car_trips_per_person)
        nodes[["population"]].to_parquet(folder / "population.parquet")
        s[["flow", "urban"]].to_parquet(flow_file)
    return box


def main(state: str) -> None:
    folder, country = INTERIM / state, REGIONS[state].country
    network = load_roads(state)
    s, nodes = network.streets, network.nodes
    print(f"{len(s):,} streets, {len(nodes):,} nodes", flush=True)
    outside = abroad(state, *middles(network).T)
    measure_blocks(state, network)
    check_land(state, network, outside)
    s.loc[outside, ["public", "bike_ok"]] = False

    box = add_people_and_trips(state, network)
    x, y = nodes["x"], nodes["y"]

    files = sorted((folder / "blocks").glob("[!n]*.parquet"))
    measured = pd.concat([pd.read_parquet(f) for f in files]).set_index("street_id").sort_index()
    if len(measured) != len(s):
        raise ValueError(f"measured {len(measured)} of {len(s)} streets")
    s[BLOCK_MEASURES] = measured
    if country.european:
        if state == "piedmont":
            from cycling_utopia import piedmont  # it needs this module

            s["published"] = np.where(s["car_ok"], piedmont.matched(s)["cars"], np.nan)
        else:
            s["published"] = french_counts.published(state, s)
    heights = pd.concat(
        [pd.read_parquet(f) for f in sorted((folder / "blocks").glob("nodes-*.parquet"))]
    )
    nodes["z"] = heights.groupby("node_id")["z"].mean()

    s["car_mph"] = car_speed(s, s["geometry"].to_numpy(), country)
    # A little wider than the state, so that coasts find a cell over land.
    west, south, east, north = box.bbox()
    weather = daily_weather(state, (west - 0.1, south - 0.1, east + 0.1, north + 0.1))
    first_day = f"{download.YEARS[0]}-01-01"
    if country.european:
        nodes["weather"] = europe.weather_at_height(
            x, y, nodes["z"], PROJECTION[state], weather, first_day
        )
    else:
        nodes["weather"] = home_weather(x, y, PROJECTION[state], weather, first_day)
    del weather

    cars = np.maximum(table_traffic(s, country), s[["flow"]].to_numpy() * np.array(FLOW_RANGE))
    for level in cars:
        s[f"cars_{level}"] = np.where(s["car_ok"], cars[level], 0.0)
    use_counts(network, s["published"].to_numpy())
    at = middles(network)
    s["mx"], s["my"] = at.T
    saved = s.drop(columns=["published", "flow"])
    saved["geometry"] = shapely.to_wkb(saved["geometry"])
    saved.to_parquet(folder / "ready-streets.parquet")
    nodes.to_parquet(folder / "ready-nodes.parquet")
    missing = s[["rise", "canopy", "rideable_days", "cars_middle"]].isna().sum()
    print("missing values:", missing.to_dict(), "nodes without height:", nodes["z"].isna().sum())
    print("nodes without weather:", nodes["weather"].isna().sum())


if __name__ == "__main__":
    main(sys.argv[1])
