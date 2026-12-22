import numpy as np
import pandas as pd
import pytest
import shapely

from cycling_utopia import counts
from cycling_utopia.areas import get_area
from cycling_utopia.network import Network


def test_hpms_matching(tmp_path, monkeypatch):
    area = get_area("woodside")
    monkeypatch.setattr(counts, "RAW", tmp_path)
    from pyproj import Transformer

    to_degrees = Transformer.from_crs(area.utm, 4326, always_xy=True)
    x0, y0 = Transformer.from_crs(4326, area.utm, always_xy=True).transform(area.lon, area.lat)

    def published(points, **fields):
        line = shapely.LineString([to_degrees.transform(x0 + x, y0 + y) for x, y in points])
        return {"FACILITY_TYPE": 2, "geometry": shapely.to_wkb(line), **fields}

    (tmp_path / area.name).mkdir()
    pd.DataFrame(
        [
            published([(0, 0), (1000, 0)], F_SYSTEM=4, AADT=9000),
            published([(0, 500), (1000, 500)], F_SYSTEM=7, AADT=2250),
            published([(0, 900), (1000, 900)], F_SYSTEM=5, AADT=3000, FACILITY_TYPE=1),
        ]
    ).to_parquet(tmp_path / area.name / "hpms.parquet")
    lines = {
        "same road": ([(100, 8), (300, 8)], "secondary"),
        "side street close beside it": ([(100, 15), (300, 15)], "residential"),
        "crossing street": ([(500, -10), (500, 10)], "secondary"),
        "local street with a default": ([(100, 500), (300, 500)], "residential"),
        "one-way road": ([(100, 900), (300, 900)], "tertiary"),
    }
    streets = pd.DataFrame(
        {"u": 0, "v": 1, "length": 200.0, "is_road": True, "highway": kind,
         "geometry": shapely.LineString([(x0 + x, y0 + y) for x, y in points])}
        for points, kind in lines.values()
    )  # fmt: skip
    streets["oneway"] = [False, False, False, False, True]
    network = Network(pd.DataFrame({"x": [0, 1], "y": [0, 1]}), streets)
    found = counts.hpms_traffic(network, area)
    assert found[[0, 4]].tolist() == [9000, 6000]
    assert np.isnan(found[1:4]).all()

    for level in ("low", "middle", "high"):
        network.streets[f"cars_{level}"] = 500.0
    counts.use_counts(network, found)
    assert network.streets["cars_middle"].tolist() == [9000, 500, 500, 500, 3000]
    assert network.streets["cars_high"][0] == pytest.approx(14_400)
