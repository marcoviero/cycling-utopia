"""Score one or more areas from the raw files.

Run: uv run python -m cycling_utopia.build woodside
"""

import json
import resource
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from multiprocessing import get_context

import numpy as np
import pandas as pd
from pyproj import Transformer

from cycling_utopia.areas import CORE_RADIUS_M, INTERIM, RAW, ROOT, Area, get_area
from cycling_utopia.components import (
    add_built_up,
    add_population,
    add_terrain_and_land,
    add_weather,
)
from cycling_utopia.conditions import car_speed, home_weather
from cycling_utopia.connectors import RideRules, RidingNetwork
from cycling_utopia.counts import hpms_traffic, use_counts
from cycling_utopia.download import GRIDMET_VARIABLES, YEARS
from cycling_utopia.network import Network
from cycling_utopia.osm import load_network
from cycling_utopia.rides import N_RIDES, RideFinder, rides_from, score_doors
from cycling_utopia.score import RIDE_MIX
from cycling_utopia.traffic import LEVELS, estimate_traffic

PROCESSED = ROOT / "data/processed"
N_DOORS, SEED = 30, 0
WORKERS = 6


@contextmanager
def timed(log: dict, name: str):
    start = time.perf_counter()
    yield
    log[name] = round(time.perf_counter() - start, 1)
    print(f"  {name}: {log[name]} s", flush=True)


def measured_network(area: Area, log: dict) -> Network:
    """The network with every per-street measurement, cached because it doesn't depend on rules."""
    folder = INTERIM / area.name
    streets_file, nodes_file = folder / "measured.parquet", folder / "measured_nodes.parquet"
    with timed(log, "roads"):
        network = load_network(area)
    if streets_file.exists():
        extra = pd.read_parquet(streets_file)
        network.streets[extra.columns] = extra
        network.nodes[["population", "z"]] = pd.read_parquet(nodes_file)[["population", "z"]]
        return network
    before = set(network.streets.columns) - {"urban"}
    with timed(log, "population"):
        add_population(network, area)
    with timed(log, "terrain and land"):
        add_terrain_and_land(network, area)
    with timed(log, "weather"):
        add_weather(network, area)
    with timed(log, "traffic"):
        cars = estimate_traffic(network, workers=WORKERS)
    for level in LEVELS:
        network.streets[f"cars_{level}"] = cars[level]
    network.streets[[c for c in network.streets if c not in before]].to_parquet(streets_file)
    network.nodes.to_parquet(nodes_file)
    return network


def residential_junctions(network: Network) -> np.ndarray:
    """Junctions of residential streets inside the core: everywhere a door may be."""
    s = network.streets
    ends = s.loc[s["highway"].eq("residential") & s["public"], ["u", "v"]].to_numpy().ravel()
    all_ends = s.loc[s["is_road"], ["u", "v"]].to_numpy().ravel()
    count = np.bincount(all_ends, minlength=network.n_nodes)
    # Node positions are metres from the projection's origin, so compare with the area's centre.
    x0, y0 = network.nodes.attrs["centre"]
    inside = np.hypot(network.nodes["x"] - x0, network.nodes["y"] - y0) <= CORE_RADIUS_M
    return np.flatnonzero((count >= 3) & np.isin(np.arange(len(count)), ends) & inside)


def pick_doors(network: Network, n: int = N_DOORS, seed: int = SEED) -> np.ndarray:
    options = residential_junctions(network)
    return np.random.default_rng(seed).choice(options, size=n, replace=False)


def find_rides(
    network: Network, doors: np.ndarray, level: str, ride_m: float, most: int = N_RIDES
) -> pd.DataFrame:
    riding = RidingNetwork(network, network.streets[f"cars_{level}"].to_numpy(), RideRules())
    finder = RideFinder(riding)
    finder.prepare(doors, ride_m)
    return pd.DataFrame(row for d in doors for row in rides_from(finder, d, ride_m, most)).assign(
        traffic=level
    )


def ready_network(area: Area, log: dict) -> Network:
    """The measured network with land cover and published traffic, ready to search for rides."""
    network = measured_network(area, log)
    with timed(log, "built-up land"):
        add_built_up(network, area)
    with timed(log, "traffic counts"):
        use_counts(network, hpms_traffic(network, area))
    with timed(log, "speed and home weather"):
        s, nodes = network.streets, network.nodes
        s["car_mph"] = car_speed(s, s["geometry"].to_numpy())
        files = {v: np.load(RAW / area.name / f"gridmet_{v}.npz") for v in GRIDMET_VARIABLES}
        nodes["weather"] = home_weather(
            nodes["x"], nodes["y"], area.utm, files, f"{YEARS[0]}-01-01"
        )
    to_metres = Transformer.from_crs(4326, area.utm, always_xy=True)
    network.nodes.attrs["centre"] = to_metres.transform(area.lon, area.lat)
    return network


def build(area: Area) -> pd.DataFrame:
    print(area.name)
    log: dict = {}
    network = ready_network(area, log)
    doors = pick_doors(network)
    with timed(log, "doors"):
        # Long rides take most of the time, so start them first and split them.
        parts = {ride_m: 2 if ride_m == max(RIDE_MIX) else 1 for ride_m in RIDE_MIX}
        jobs = [
            (part, level, ride_m)
            for ride_m in sorted(RIDE_MIX, reverse=True)
            for level in LEVELS
            for part in np.array_split(doors, parts[ride_m])
        ]
        with ProcessPoolExecutor(WORKERS, mp_context=get_context("spawn")) as pool:
            tasks = [pool.submit(find_rides, network, *job) for job in jobs]
            rides = pd.concat([t.result() for t in tasks], ignore_index=True)
    result = pd.concat(
        score_doors(rides[rides["traffic"] == level], doors).assign(traffic=level)
        for level in LEVELS
    )
    log["streets"] = len(network.streets)
    log["nodes"] = network.n_nodes
    log["road_km"] = round(network.streets["length"].sum() / 1000)
    # macOS reports peak memory in bytes. This is the largest single process, not the sum.
    own = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    children = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    log["peak_gb_one_process"] = round(max(own, children) / 1e9, 2)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    rides.to_parquet(PROCESSED / f"{area.name}-rides.parquet")
    result.to_parquet(PROCESSED / f"{area.name}.parquet")
    (PROCESSED / f"{area.name}.log.json").write_text(json.dumps(log, indent=2))
    return result


if __name__ == "__main__":
    for place in sys.argv[1:]:
        scores = build(get_area(place))
        table = scores.drop(columns="door").groupby("traffic").median().loc[list(LEVELS)]
        print(table.T.round(2).to_string())
