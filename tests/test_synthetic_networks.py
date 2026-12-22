"""Milestone 1, step 2: made-up places whose right order is known. The mesh must win."""

import numpy as np
import pytest
from synthetic import arterial_grid, central_door, cul_de_sacs, quiet_mesh, towns_on_one_road

from cycling_utopia.connectors import RidingNetwork
from cycling_utopia.rides import RideFinder
from cycling_utopia.traffic import estimate_traffic, table_traffic

# These places are too small for a 77 km ride.
RIDE_M = 33_000


def quiet_riding(network, door=None, level="middle"):
    riding = RidingNetwork(network, estimate_traffic(network)[level].to_numpy())
    door = central_door(network) if door is None else door
    finder = RideFinder(riding)
    finder.prepare(np.array([door]), RIDE_M)
    rides = finder.best_rides(door, RIDE_M)
    return rides[0].parts["quiet_riding"] if rides else 0.0


@pytest.mark.parametrize("level", ["low", "middle", "high"])
def test_mesh_wins(level):
    mesh = quiet_riding(quiet_mesh(), level=level)
    others = {
        "offset grid": quiet_riding(arterial_grid(), level=level),
        "cul-de-sacs": quiet_riding(cul_de_sacs(), level=level),
    }
    assert mesh > max(others.values()) + 0.2, others


def test_towns_depend_on_how_busy_the_only_road_between_them_is():
    """Under 5,000 cars a day the road is a fine ride. Above that the towns are cut off."""
    towns = towns_on_one_road()
    link = (towns.streets["highway"] == "unclassified").to_numpy()
    cars, door = estimate_traffic(towns), central_door(towns, 800, 800)
    assert (cars["low"][link] < 5_000).all() and (cars["middle"][link] > 5_000).all()
    assert quiet_riding(towns, door, "low") > 0.9
    for level in ("middle", "high"):
        assert quiet_riding(quiet_mesh(), level=level) > quiet_riding(towns, door, level) + 0.2


def test_arterials_every_half_mile_hurt_even_if_side_streets_line_up():
    assert quiet_riding(quiet_mesh(arterial_every=800)) < quiet_riding(quiet_mesh()) - 0.2


def test_cul_de_sacs_are_dead_ends():
    network = cul_de_sacs()
    riding = RidingNetwork(network, table_traffic(network.streets)["middle"].to_numpy())
    trees = riding.dead_end & riding.quiet
    assert trees.sum() > 0
    assert not riding.connectors()[riding.dead_end].any()
    assert not riding.dead_end[riding.busy].any()


def test_only_road_between_towns_is_busy():
    """The plan's named test: a rural main road tagged as minor must still come out busy."""
    network = towns_on_one_road("unclassified")
    link = (network.streets["highway"] == "unclassified").to_numpy()
    assert (table_traffic(network.streets)["middle"][link] < 1_000).all()  # class alone is fooled
    assert (estimate_traffic(network)["middle"][link] > 2_000).all()


def test_road_between_hamlets_stays_quiet():
    network = towns_on_one_road("unclassified", people_per_node=2)
    link = (network.streets["highway"] == "unclassified").to_numpy()
    assert (estimate_traffic(network)["middle"][link] < 1_000).all()
