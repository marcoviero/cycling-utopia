from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from cycling_utopia.country import REGIONS, joined
from cycling_utopia.regions import found_by_chance, group_neighbors, once, region_table
from cycling_utopia.search import hex_centre
from cycling_utopia.state_map import good_rides, reason, weather_text, worth_showing

GOOD = {"quiet_riding": 1.0, "climbing": 0.95, "scenery": 0.85, "rideable_days": 0.9, "flow": 0.9}


def test_cells_that_share_a_side_make_one_region():
    q, r = np.array([0, 1, 1, 5, 4]), np.array([0, 0, -1, 5, 6])
    group = group_neighbors(q, r)
    assert group[0] == group[1] == group[2] != group[3] == group[4]
    x, y = hex_centre(q, r)
    touching = np.hypot(np.subtract.outer(x, x), np.subtract.outer(y, y)) < 5_001
    assert (touching <= np.equal.outer(group, group)).all()


def test_cells_with_no_neighbors_stay_apart():
    assert len(set(group_neighbors(np.array([0, 9]), np.array([0, 0])))) == 2


def test_regions_are_ordered_by_their_best_cell():
    best = pd.DataFrame({
        "region": [0, 0, 1], "town": ["A", "B", "C"], "total": [0.5, 0.9, 0.8],
        "people": [10.0, 20.0, 5.0],
    })  # fmt: skip
    table = region_table(best)
    assert table["towns"].tolist() == [["B", "A"], ["C"]]
    assert table["median"].tolist() == [0.7, 0.8]
    assert table["people"].tolist() == [30, 5]


def test_chance_is_the_share_of_cells_near_a_winner():
    cells = pd.DataFrame({"x": [0.0, 9_000, 50_000, 90_000], "y": 0.0})
    assert found_by_chance(cells, cells.iloc[:1]) == 0.5


def test_a_reason_names_the_weakest_part_only_when_it_is_weak():
    assert reason(GOOD, "wet") == "Quiet roads, climbs, good weather"
    assert reason(GOOD | {"rideable_days": 0.5}, "wet").endswith("but wet")


def test_weather_words_name_the_worst_three_months():
    text = weather_text(203, 0.21, 11)
    assert (
        text
        == "about 200 good days a year, and only 21% of days are good from December to February"
    )


def test_good_rides_are_counted_per_home_at_middle_traffic():
    rides = pd.DataFrame({
        "value": [0.9, 0.7, 0.69, 0.95, 0.8], "rank": [1, 2, 3, 1, 4],  # a 4th ride isn't counted
        "traffic": ["middle", "middle", "middle", "low", "middle"],
    })  # fmt: skip
    assert good_rides(rides, 4) == 0.5
    assert good_rides(rides.iloc[:0], 4) == 0


def test_more_than_three_rides_are_shown_only_when_worth_doing():
    rides = [SimpleNamespace(value=v) for v in (0.9, 0.4, 0.3, 0.2, 0.1)]
    assert worth_showing(rides) == rides[:3]
    rides = [SimpleNamespace(value=v) for v in (0.9, 0.9, 0.8, 0.75, 0.7, 0.69)]
    assert worth_showing(rides) == rides[:5]


def test_a_cell_two_areas_share_keeps_its_higher_score():
    cells = pd.DataFrame(
        {"q": [0, 1, 1], "r": [0, 0, 0], "total": [0.5, 0.6, 0.7], "area": ["a", "a", "b"]}
    )
    kept = once(cells)
    assert list(zip(kept["q"], kept["total"], kept["area"])) == [(0, 0.5, "a"), (1, 0.7, "b")]


def test_joined_maps_only_join_areas_on_one_grid():
    assert REGIONS["pyrenees-east"].departments == ("09", "11", "81", "66")
    with pytest.raises(ValueError):
        joined(REGIONS, "haute-garonne", "liguria")
