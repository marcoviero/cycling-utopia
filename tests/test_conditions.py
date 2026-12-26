import numpy as np
import pandas as pd
import pytest
import shapely

from cycling_utopia.conditions import car_speed, good_days, turning, typical_limits
from cycling_utopia.connectors import RidingNetwork
from cycling_utopia.network import Network


def road(*points):
    return shapely.LineString(points)


def test_turning_adds_up_left_and_right():
    zigzag = road((0, 0), (1, 0), (1, 1), (2, 1))
    straight = road((0, 0), (1, 0), (3, 0))
    assert turning(np.array([straight, zigzag, straight])) == pytest.approx([0, np.pi, 0])


def test_turning_takes_the_short_way_round():
    back_and_forth = road((0, 0), (-10, 1), (-20, 0))  # headings either side of due west
    assert turning(np.array([back_and_forth]))[0] == pytest.approx(2 * np.arctan(0.1))


def test_cars_go_at_the_limit_unless_the_road_bends():
    angle = np.linspace(0, np.pi, 500)
    bend = shapely.LineString(np.column_stack([50 * np.cos(angle), 50 * np.sin(angle)]))
    straight = road((0, 0), (1_000, 0))
    streets = pd.DataFrame({
        "highway": ["secondary", "secondary", "secondary_link", "residential"],
        "urban": [False, False, True, False],
        "speed_mph": [55.0, 55.0, np.nan, np.nan],
        "length": [1_000.0, bend.length, 1_000.0, 1_000.0],
    })  # fmt: skip
    speed = car_speed(streets, np.array([straight, bend, straight, straight]))
    assert speed == pytest.approx([55, np.sqrt(2.5 * 50) / 0.44704, 35, 25], rel=0.01)


def effort(cars, mph, bike_space=False, urban=False):
    nodes = pd.DataFrame({"x": [0.0, 1_000], "y": 0.0})
    street = {"u": 0, "v": 1, "length": 1_000.0, "highway": "secondary", "urban": urban}
    streets = pd.DataFrame([street | {"car_mph": float(mph), "bike_space": bike_space}])
    riding = RidingNetwork(Network(nodes, streets), np.array([float(cars)]))
    return riding.effort[0], riding.busy[0]


def test_fast_traffic_is_hard_but_only_traffic_makes_a_road_busy():
    assert effort(4_800, 30) == (1, False)  # Kings Mountain Road
    assert effort(2_938, 50, bike_space=True) == (1, False)  # Cañada Road
    assert effort(1_675, 50)[0] > 3
    assert effort(2_500, 55) == (5, False)
    assert effort(400, 55)[0] == 1  # a fast road is fine when it is nearly empty
    assert effort(9_000, 25)[1]


def test_a_terrible_summer_costs_more_than_the_year_shows():
    days = pd.date_range("2016-01-01", "2025-12-31")
    n = len(days)
    dry, cool = np.zeros((n, 1)), np.full((n, 1), 285.0)
    mild = np.full((n, 1), 298.0)
    assert good_days(dry, mild, cool, "2016-01-01")[0] == pytest.approx(1)
    hot = np.where(days.month.isin([6, 7, 8])[:, None], 312.0, 298.0)
    assert good_days(dry, hot, cool, "2016-01-01")[0] == 0
    spread = np.where(
        (np.arange(n) % 4 == 0)[:, None], 312.0, 298.0
    )  # as many hot days, spread out
    assert good_days(dry, spread, cool, "2016-01-01")[0] > 0.9


def test_limits_by_length_follow_the_open_road_and_not_the_villages():
    # Forty short village streets at 30 mph, and thirty long ones at 50.
    streets = pd.DataFrame({
        "highway": "secondary", "urban": False,
        "speed_mph": [30.0] * 40 + [50.0] * 30, "length": [50.0] * 40 + [500.0] * 30,
    })  # fmt: skip
    assert typical_limits(streets)["secondary"][0] == 30
    assert typical_limits(streets, by_length=True)["secondary"][0] == 50
