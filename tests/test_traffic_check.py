import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
import shapely

from cycling_utopia.french_counts import match, plain
from cycling_utopia.state_roads import inside, join
from cycling_utopia.traffic_check import fit, held_out, verdict


def test_route_numbers_are_compared_without_their_spelling():
    names = pd.Series(["D 626b", "D0626B", "RD626B", "N 20", None])
    assert plain(names).tolist() == ["D626B", "D626B", "D626B", "N20", ""]


def test_a_count_goes_to_the_road_with_its_number_not_the_nearest():
    lines = [shapely.LineString([(0, y), (100, y)]) for y in (2, 10, 200)]
    streets = pd.DataFrame({"way": [1, 2, 3], "geometry": lines, "is_road": True})
    refs = pd.Series({1: "D 1", 2: "D 2;D 7", 3: "D 9"})
    points = [shapely.Point(50, 0)] * 2
    counts = gpd.GeoDataFrame({"route": ["D0007", "D0009"]}, geometry=points)
    assert match(counts, streets, refs).tolist() == [1, -1]  # D9 is too far away


def test_typical_error_and_lean():
    cars = np.full(5, 1_000.0)
    found = verdict(np.array([500.0, 500, 500, 1_000, 2_000]), cars)
    assert found["error"] == pytest.approx(2) and found["lean"] == pytest.approx(0.5)


def test_a_road_in_two_extracts_is_kept_once_and_whole():
    def extract(ways, sizes):
        n = sum(sizes)
        points = {"ref": np.arange(n), "lon": np.zeros(n), "lat": np.zeros(n)}
        return pd.DataFrame({"way": ways}), points | {"count": np.array(sizes)}, {ways[0]: "stop"}

    ways, points, controls = join([extract([1, 2], [2, 3]), extract([2, 3], [5, 2])])
    assert ways["way"].tolist() == [1, 2, 3]
    assert points["count"].tolist() == [2, 5, 2] and len(points["ref"]) == 9
    assert controls == {1: "stop", 2: "stop"}


def test_ways_are_kept_if_any_point_is_in_the_box():
    points = {"lon": np.array([3.0, 3.5, 9]), "lat": np.array([46.5, 46.5, 46.5])}
    box = (690_000, 6_590_000, 710_000, 6_610_000)  # around 3 east, 46.5 north
    assert inside(points | {"count": np.array([2, 1])}, box, 2154).tolist() == [True, False]


def made_up_sites(trips: float, factor: float) -> pd.DataFrame:
    rng = np.random.default_rng(0)
    n = 400
    found = pd.DataFrame({
        "kind": "tertiary", "town": rng.random(n) < 0.5, "table": 900.0,
        "flow": rng.lognormal(7, 1.5, n), "x": rng.uniform(0, 1e5, n), "y": rng.uniform(0, 1e5, n),
    })  # fmt: skip
    noise = rng.lognormal(0, 0.1, n)
    return found.assign(cars=np.maximum(900 * factor, found["flow"] * trips) * noise)


def test_the_fit_finds_the_settings_that_made_the_counts():
    found = made_up_sites(trips=0.5, factor=0.4)
    trips, table = fit(found)
    assert trips == 0.5
    assert [table["tertiary", town] for town in (False, True)] == pytest.approx([0.4] * 2, rel=0.1)
    assert verdict(held_out(found), found["cars"].to_numpy())["error"] < 1.15
