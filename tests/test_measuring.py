"""Tag reading and raster averaging on tiny hand-made inputs."""

import numpy as np
import pandas as pd
import pytest

from cycling_utopia.components import disc_mean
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


def test_disc_mean_ignores_missing_cells():
    data = np.ones((9, 9))
    data[4, 4] = np.nan
    assert disc_mean(data, 2) == pytest.approx(np.ones((9, 9)), abs=1e-5)
