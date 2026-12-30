import numpy as np
import pandas as pd
import pytest

from cycling_utopia import search
from cycling_utopia.network import Network
from cycling_utopia.rides import score_doors
from cycling_utopia.score import RIDE_MIX, VARIETY, WEIGHTS
from cycling_utopia.search import CELL_WIDTH_M, hex_centre, hex_of, lived_in, possible_homes
from cycling_utopia.state import part_of


def test_each_point_goes_to_its_nearest_hexagon():
    rng = np.random.default_rng(0)
    points = rng.uniform(-30_000, 30_000, (2_000, 2))
    q, r = np.meshgrid(np.arange(-20, 21), np.arange(-20, 21))
    q, r = q.ravel(), r.ravel()
    centres = np.column_stack(hex_centre(q, r))
    nearest = np.hypot(*(points[:, None] - centres[None]).transpose(2, 0, 1)).argmin(axis=1)
    assert (hex_of(*points.T) == np.column_stack([q, r])[nearest]).all()


def test_neighboring_hexagons_are_one_width_apart():
    x, y = hex_centre([0, 1, 0], [0, 0, 1])
    assert np.allclose(np.hypot(x[1:] - x[0], y[1:] - y[0]), CELL_WIDTH_M)


def test_part_of_a_network_keeps_its_ends_and_numbers():
    nodes = pd.DataFrame({"x": [0.0, 1, 2, 3], "y": 0.0})
    whole = Network(nodes, pd.DataFrame({"u": [0, 1, 2], "v": [1, 2, 3], "length": [1.0, 2, 3]}))
    part = part_of(whole, np.array([1, 2]))
    assert part.streets["street_id"].tolist() == [1, 2]
    assert part.nodes["node_id"].tolist() == [1, 2, 3]
    ends = part.nodes["x"].to_numpy()[part.streets[["u", "v"]]]
    assert ends.tolist() == [[1, 2], [2, 3]]


def test_homes_need_a_residential_junction_that_is_connected():
    # Node 1 joins three residential streets. Node 5 does too, but is cut off from the rest.
    pairs = [(0, 1), (1, 2), (1, 3), (0, 2), (4, 5), (5, 6)]
    streets = pd.DataFrame(pairs, columns=["u", "v"]).assign(
        highway="residential", public=True, paved=True, bike_ok=True, is_road=True, oneway=False
    )
    streets.loc[len(streets)] = [5, 5, "residential", True, True, True, True, False]
    nodes = pd.DataFrame({"x": np.arange(7.0), "y": 0.0})
    assert possible_homes(nodes, streets).tolist() == [1]


def test_lived_in_cells_need_enough_people_and_come_best_first():
    cells = pd.DataFrame({"people": [4_999.0, 5_000, 80_000], "total": [0.99, 0.4, 0.7]})
    assert lived_in(cells)["total"].tolist() == [0.7, 0.4]


def test_gravel_passes_choose_cells_from_their_own_first_pass(monkeypatch, tmp_path):
    cells = pd.DataFrame({"q": [0, 1], "r": 0, "junctions": 20, "people": 9_000.0})
    (tmp_path / "x").mkdir()
    cells.to_parquet(tmp_path / "x/cells.parquet")
    asked = []

    def summary(state, name):
        asked.append(name)
        return pd.DataFrame({"q": [0, 1], "r": 0, "total": [0.2, 0.8]})

    monkeypatch.setattr(search, "INTERIM", tmp_path)
    monkeypatch.setattr(search, "summary", summary)
    homes = pd.DataFrame({"q": [0, 1], "r": 0, "total": [0.2, 0.8]})
    monkeypatch.setattr(search, "home_scores", lambda state, name: homes)
    for name in ("second", "second-gravel", "lived-in-gravel"):
        assert len(search.choose_cells("x", name)) == 2
    assert asked == ["first", "first-gravel", "first-gravel"]


def test_rescoring_a_cell_uses_its_saved_rides(tmp_path):
    parts = dict.fromkeys(WEIGHTS, 0.8)
    ride = {"door": 5, "traffic": "middle", **parts}
    rides = [
        ride | {"ride_m": ride_m, "rank": rank, "value": value}
        for ride_m in RIDE_MIX
        for rank, value in ((1, 0.9), (2, 0.8))
    ]
    pd.DataFrame(rides).to_parquet(tmp_path / "rides-1_-2.parquet")
    old = {"total": 0.1, **parts, "worth_riding": 0, "traffic": "middle", "q": 1, "r": -2}
    homes = pd.DataFrame([old | {"door": 5}, old | {"door": 6}])  # home 6 found no ride
    homes.to_parquet(tmp_path / "scores-1_-2.parquet")
    search.rescore_cell(tmp_path / "scores-1_-2.parquet")
    new = pd.read_parquet(tmp_path / "scores-1_-2.parquet")
    assert list(new.columns) == list(homes.columns)
    assert new["total"].tolist() == pytest.approx([0.9 * VARIETY[1], 0])
    assert new["worth_riding"].tolist() == [4, 0]


def test_only_the_first_three_rides_count():
    parts = dict.fromkeys(WEIGHTS, 0.8)
    rides = pd.DataFrame(
        {"door": 5, "ride_m": ride_m, "rank": rank, "value": 1 - rank / 50, **parts}
        for ride_m in RIDE_MIX
        for rank in range(1, 8)
    )
    three = score_doors(rides[rides["rank"] <= 3], [5])
    pd.testing.assert_frame_equal(score_doors(rides, [5]), three)
    assert three["worth_riding"].item() == 6


def test_a_cell_with_several_stuck_homes_gets_a_second_look():
    def cell(q, scores):
        return pd.DataFrame({"q": q, "r": 0, "total": scores})

    homes = pd.concat([
        cell(1, [0, 0, 0, 0, 0.9, 0.8]),  # the others reach the cut
        cell(2, [0, 0, 0, 0, 0.5, 0.4]),  # they don't
        cell(3, [0, 0.8, 0.8, 0.8, 0.8, 0.8]),  # one stuck home barely moves the median
        cell(4, [0, 0, 0, 0, 0, 0]),  # no rides at all
    ])  # fmt: skip
    assert search.unlucky(homes, 0.7)["q"].tolist() == [1]


def test_new_weather_reaches_every_ride_of_a_home():
    parts = dict.fromkeys(WEIGHTS, 0.8)
    rides = pd.DataFrame(
        [{"door": 5, "value": 0.72, "miserable_share": 0.25, **parts},
         {"door": 9, "value": 0.80, "miserable_share": 0.0, **parts}]
    )  # fmt: skip
    same = search.with_weather(rides, pd.Series({5: 0.8, 9: 0.8}))
    assert same["value"].tolist() == pytest.approx(rides["value"].tolist())
    windy = search.with_weather(rides, pd.Series({5: 0.2, 9: 0.8}))
    assert windy["value"].tolist() == pytest.approx([0.9 * 0.8**0.85 * 0.2**0.15, 0.8])
