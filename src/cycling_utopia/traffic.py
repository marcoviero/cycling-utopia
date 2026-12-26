"""Estimated cars per day on roads that nobody has counted.

Two parts, both simple enough to read: a table by road class, and a floor from the road's role
as a car route between places people live. The table values are judgments, not measurements.
Step 3 of milestone 1 checks them against real counts.
"""

from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

import numpy as np
import pandas as pd

from cycling_utopia.country import UNITED_STATES, Country
from cycling_utopia.network import Network, Router, make_arcs

LEVELS = ("low", "middle", "high")

UNKNOWN_CLASS = "unclassified"

DRIVING_MPH = {
    "motorway": 62, "trunk": 50, "primary": 38, "secondary": 34, "tertiary": 30,
    "unclassified": 27, "residential": 20, "living_street": 10, "service": 10,
}  # fmt: skip

TRIP_SCALE_M = 6_000  # trips thin out by a factor of e every 6 km (see docs/scoring-spec.md)
FLOW_RANGE = (0.5, 1.0, 2.0)  # the low, middle and high reading of the estimated flow


def base_class(highway: pd.Series) -> pd.Series:
    """Treat ramps ("primary_link") like the road they join."""
    return highway.str.removesuffix("_link")


def table_traffic(streets: pd.DataFrame, country: Country = UNITED_STATES) -> pd.DataFrame:
    """Traffic by class and setting, nudged within its range by lanes and speed limit."""
    urban = pd.DataFrame(country.town_traffic, index=LEVELS).T
    rural = pd.DataFrame(country.country_traffic, index=LEVELS).T
    kind = base_class(streets["highway"])
    kind = kind.where(kind.isin(urban.index), UNKNOWN_CLASS)
    is_urban = streets["urban"].to_numpy(bool)[:, None]
    values = np.where(is_urban, urban.loc[kind].to_numpy(), rural.loc[kind].to_numpy())

    lanes, speed = streets["lanes"].to_numpy(float), streets["speed_mph"].to_numpy(float)
    factor = np.ones(len(streets))
    factor *= np.where(lanes >= 4, 1.5, 1.0)  # unknown lanes or speed compare false
    factor *= np.where(speed >= 40, 1.3, 1.0)
    factor *= np.where(speed <= 25, 0.8, 1.0)
    return pd.DataFrame(values * factor[:, None], columns=list(LEVELS), index=streets.index)


def shortcut_flow(
    network: Network,
    max_origins: int = 400,
    seed: int = 0,
    workers: int = 1,
    country: Country = UNITED_STATES,
) -> np.ndarray:
    """Cars per day if everyone drives the fastest route to places near and far.

    Each origin sends its trips to other populated nodes, in proportion to their population and
    fading with distance. Large networks use a population-weighted sample of origins.
    """
    s = network.streets
    flow = np.zeros(len(s))
    if "population" not in network.nodes:
        return flow
    population = network.nodes["population"].to_numpy(float)
    origins = np.flatnonzero(population > 0)
    if len(origins) == 0:
        return flow
    trips = population[origins] * country.car_trips_per_person
    if len(origins) > max_origins:
        rng = np.random.default_rng(seed)
        share = trips / trips.sum()
        origins = rng.choice(origins, size=max_origins, p=share)
        trips = np.full(max_origins, trips.sum() / max_origins)

    if workers == 1:
        return _load_trips(network, origins, trips)
    parts = zip(np.array_split(origins, workers), np.array_split(trips, workers), strict=True)
    with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
        tasks = [pool.submit(_load_trips, network, *part) for part in parts]
        return sum((task.result() for task in tasks), flow)


def _load_trips(network: Network, origins: np.ndarray, trips: np.ndarray) -> np.ndarray:
    s = network.streets
    flow = np.zeros(len(s))
    population = network.nodes["population"].to_numpy(float)
    arcs = make_arcs(network, s["car_ok"].to_numpy(bool))
    mph = base_class(s["highway"]).map(DRIVING_MPH).fillna(25).to_numpy(float)
    mph = np.where(s["speed_mph"].notna(), s["speed_mph"], mph).astype(float)
    length = s["length"].to_numpy(float)[arcs.street]
    seconds = length / (mph[arcs.street] * 0.44704)

    router = Router(network.n_nodes, arcs, seconds)
    for origin, n_trips in zip(origins, trips):
        tree = router.tree(origin)
        distance = tree.total(length)
        pull = population * np.exp(-distance / TRIP_SCALE_M)
        pull[origin] = 0
        if pull.sum() == 0:
            continue
        load = n_trips * pull / pull.sum()
        used, cars = tree.carried(load)
        np.add.at(flow, arcs.street[used], cars)
    # `flow` counts trips leaving home. Trips back are already in it, because each person's daily
    # total covers both directions.
    return flow


def estimate_traffic(
    network: Network, country: Country = UNITED_STATES, **flow_options
) -> pd.DataFrame:
    """Low, middle and high cars per day for every street."""
    table = table_traffic(network.streets, country)
    flow = shortcut_flow(network, country=country, **flow_options)[:, None] * np.array(FLOW_RANGE)
    drivable = network.streets["car_ok"].to_numpy(bool)[:, None]
    return pd.DataFrame(
        np.where(drivable, np.maximum(table, flow), 0.0), columns=list(LEVELS), index=table.index
    )
