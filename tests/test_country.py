"""Other countries may differ from the United States. The United States must not change."""

import hashlib
from dataclasses import replace
from itertools import product

import numpy as np
import pandas as pd
import pytest
import shapely

from cycling_utopia.conditions import car_speed
from cycling_utopia.country import FRANCE, REGIONS, UNITED_STATES
from cycling_utopia.osm import KEPT_TAGS, interpret
from cycling_utopia.search import possible_homes
from cycling_utopia.traffic import table_traffic

CLASSES = [
    "motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential",
    "living_street", "service", "cycleway", "primary_link",
]  # fmt: skip

# Taken from the code as it was at commit 0d53b81, before country.py existed.
PINNED = {
    "traffic": "05b37ac1413c2bbc",
    "speed": "6fc62a55cd8b977d",
    "tags": "d1a8b7eba67c13c2",
}


def fingerprint(table) -> str:
    return hashlib.sha256(pd.util.hash_pandas_object(table).to_numpy().tobytes()).hexdigest()[:16]


def every_street() -> pd.DataFrame:
    rows = product(CLASSES, [True, False], [np.nan, 2, 4], [np.nan, 25, 45])
    streets = pd.DataFrame(rows, columns=["highway", "urban", "lanes", "speed_mph"])
    return streets.assign(length=1_000.0)


def every_tag() -> pd.DataFrame:
    access = [None, "yes", "private", "no", "customers", "delivery", "forestry", "agricultural"]
    motor = [None, "yes", "no", "private", "permit", "destination", "forestry"]
    rows = list(product(["tertiary", "residential", "track"], access, motor, [None, "yes"]))
    tags = pd.DataFrame(rows, columns=["highway", "access", "motor_vehicle", "bicycle"])
    tags = tags.reindex(columns=["way", *KEPT_TAGS]).astype(object)
    return tags.where(tags.notna(), None).assign(way=range(len(rows)))


def american_results() -> dict[str, str]:
    streets, straight = every_street(), shapely.LineString([(0, 0), (1_000, 0)])
    speed = car_speed(streets, np.full(len(streets), straight))
    return {
        "traffic": fingerprint(table_traffic(streets)),
        "speed": fingerprint(pd.Series(speed)),
        "tags": fingerprint(interpret(every_tag())),
    }


def test_the_united_states_is_as_it_was_before_countries_were_added():
    assert american_results() == PINNED
    states = ("california", "oregon", "georgia", "washington")
    assert [REGIONS[s].projection for s in states] == [3310, 2991, 26967, 32149]
    assert all(REGIONS[s].country is UNITED_STATES for s in states)


def test_french_roads_that_need_a_permit_carry_no_cars():
    tags = every_tag()
    before, after = interpret(tags), interpret(tags, FRANCE)
    changed = tags[before["car_ok"] & ~after["car_ok"]]
    assert set(changed["motor_vehicle"].dropna()) >= {"permit", "forestry"}
    ordinary = tags["motor_vehicle"].isna() & tags["access"].isna()
    assert (before["car_ok"] == after["car_ok"])[ordinary].all()


def test_french_traffic_is_lower_and_leaves_the_american_table_alone():
    kinds = {"highway": ["primary", "tertiary", "unclassified", "motorway"]}
    streets = pd.DataFrame(kinds).assign(urban=False, lanes=np.nan, speed_mph=np.nan)
    assert table_traffic(streets, FRANCE)["middle"].tolist() == [4_440, 180, 328, 35_000]
    assert table_traffic(streets)["middle"].tolist() == [6_000, 900, 250, 35_000]


def test_unmeasured_speed_limits_stop_the_run():
    streets = every_street()
    with pytest.raises(ValueError, match="France"):
        car_speed(streets, np.full(len(streets), None), replace(FRANCE, typical_limit=None))


@pytest.mark.parametrize(("people", "found"), [(60, True), (10, False)])
def test_a_french_lane_has_homes_only_where_people_live(people, found):
    around = [(100, 0), (0, 100), (-100, 0)]
    nodes = pd.DataFrame([(0, 0), *around], columns=["x", "y"]).assign(population=[0, people, 0, 0])
    streets = pd.DataFrame({"u": 0, "v": [1, 2, 3], "highway": "unclassified"}).assign(
        public=True, is_road=True, paved=True, bike_ok=True, oneway=False
    )
    assert (0 in possible_homes(nodes, streets, FRANCE)) == found
    assert len(possible_homes(nodes, streets)) == 0
