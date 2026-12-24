import numpy as np
import pandas as pd
import shapely

from cycling_utopia.areas import Area
from cycling_utopia.osm import KEPT_TAGS, split_ways
from cycling_utopia.state_roads import split

AREA = Area("test", 37.0, -120.0, "california", 32610, "")


def example():
    """A crossing with a signal just short of it, a reversed one-way, a loop and a driveway."""
    at = {i: (-120 + 0.0002 * x, 37 + 0.0002 * y) for i, (x, y) in enumerate(
        [(0, 0), (5, 0), (6, 0), (12, 0), (6, 5), (6, -5), (9, -5), (9, -9), (6, -9), (0, 5)]
    )}  # fmt: skip
    ways = [
        (10, [0, 1, 2, 3], {"highway": "secondary", "maxspeed": "35 mph"}),
        (11, [4, 2, 5], {"highway": "residential", "oneway": "-1"}),
        (12, [5, 6, 7, 8, 5], {"highway": "residential"}),
        (13, [0, 9], {"highway": "service", "service": "driveway"}),
    ]
    table = pd.DataFrame(
        [{"way": w, "points": [(i, *at[i]) for i in refs]} | dict.fromkeys(KEPT_TAGS) | tags
         for w, refs, tags in ways]
    )  # fmt: skip
    return table, {1: "traffic_signals", 6: "stop", 3: "stop"}


def signature(network):
    """Everything about each street that doesn't depend on numbering."""
    n, s = network.nodes, network.streets
    rows = []
    for r in s.itertuples():
        ends = [
            (round(n.x[i]), round(n.y[i]), bool(n.signal[i]), bool(n.all_way_stop[i]))
            for i in (r.u, r.v)
        ]
        line = shapely.get_coordinates(r.geometry).round(1).tolist()
        rows.append((r.way, *ends, r.stop_u, r.stop_v, r.oneway, round(r.length, 3), str(line)))
    return sorted(rows)


def test_state_reader_matches_the_area_reader():
    table, controls = example()
    flat = [p for line in table["points"] for p in line]
    points = {
        "ref": np.array([p[0] for p in flat]),
        "lon": np.array([p[1] for p in flat]),
        "lat": np.array([p[2] for p in flat]),
        "count": np.array([len(line) for line in table["points"]]),
    }
    new = split(table.drop(columns="points"), points, controls, AREA.utm)
    old = split_ways(AREA, table, controls)
    assert len(old.streets) >= 5
    assert signature(new) == signature(old)
