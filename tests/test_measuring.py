"""Tag reading and climb finding on tiny hand-made inputs."""

import numpy as np
import pandas as pd
import pytest

from cycling_utopia.components import disc_mean, find_climbs
from cycling_utopia.connectors import RideRules, RidingNetwork
from cycling_utopia.network import Network
from cycling_utopia.osm import KEPT_TAGS, interpret


def way(**tags):
    row = dict.fromkeys(KEPT_TAGS) | {"way": 1} | {k.replace("__", ":"): v for k, v in tags.items()}
    # One untouched row keeps every column's type as text, as in real data.
    return interpret(pd.DataFrame([row, dict.fromkeys(KEPT_TAGS, "x") | {"way": 2}])).iloc[0]


def test_tags():
    assert way(highway="residential").paved and not way(highway="residential").surface_known
    assert not way(highway="residential", surface="gravel").paved
    assert not way(highway="track").paved
    assert not way(highway="residential", access="private").public
    assert way(highway="residential", access="private", bicycle="yes").public
    assert not way(highway="motorway").bike_ok
    assert way(highway="residential", oneway="yes").oneway
    assert not way(highway="residential", oneway="yes", oneway__bicycle="no").oneway
    assert way(highway="primary", maxspeed="45 mph").speed_mph == 45
    assert way(highway="primary", maxspeed="50").speed_mph == pytest.approx(31, abs=0.1)
    assert not way(highway="cycleway").is_road and not way(highway="cycleway").car_ok


def ramp(heights, spacing):
    n = len(heights)
    nodes = pd.DataFrame({"x": np.arange(n) * spacing, "y": 0.0, "z": heights})
    change = np.diff(heights)
    streets = pd.DataFrame(
        {"u": range(n - 1), "v": range(1, n), "length": float(spacing),
         "rise": np.maximum(change, 0), "fall": np.maximum(-change, 0)}
    )  # fmt: skip
    return RidingNetwork(Network(nodes, streets), np.full(n - 1, 100.0), RideRules(min_branch_m=0))


def best_climb(heights, spacing=1_000):
    climbs = find_climbs(ramp(np.array(heights, float), spacing))
    return climbs[0].gain if climbs else 0


def test_climbs():
    assert best_climb([0, 50, 100, 150, 200]) == 200
    assert best_climb([200, 150, 100, 50, 0]) == 200  # same hill, streets drawn downhill
    assert best_climb([0, 100, 95, 200]) == 200  # a 5 m dip is fine
    assert best_climb([0, 100, 60, 160]) == 100  # a 40 m dip breaks it in two
    assert best_climb([0, 10, 20, 30, 40]) == 0  # 1% is too gentle


def test_disc_mean_ignores_missing_cells():
    data = np.ones((9, 9))
    data[4, 4] = np.nan
    assert disc_mean(data, 2) == pytest.approx(np.ones((9, 9)), abs=1e-5)
