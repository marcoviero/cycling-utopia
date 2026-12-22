"""Milestone 1, step 2: made-up places whose right order is known. The mesh must win."""

import numpy as np
import pytest
from synthetic import (
    arterial_grid,
    central_door,
    cul_de_sacs,
    quiet_mesh,
    towns_on_one_road,
)

from cycling_utopia.connectors import RidingNetwork
from cycling_utopia.score import BEST_RIDES, RIDE_MIX, pick_best, quiet_reach_score
from cycling_utopia.traffic import estimate_traffic, table_traffic


def reach_score(network, door=None, level="middle"):
    riding = RidingNetwork(network, estimate_traffic(network)[level].to_numpy())
    door = central_door(network) if door is None else door
    easy = {
        ride: pick_best(ease, riding.length, BEST_RIDES * ride) @ ease
        for ride, ease in riding.ride_ease(door, tuple(RIDE_MIX)).items()
    }
    return quiet_reach_score(easy)


@pytest.mark.parametrize("level", ["low", "middle", "high"])
def test_mesh_wins(level):
    mesh = reach_score(quiet_mesh(), level=level)
    grid = reach_score(arterial_grid(), level=level)
    trees = reach_score(cul_de_sacs(), level=level)
    towns = towns_on_one_road()
    town = reach_score(towns, central_door(towns, 800, 800), level=level)
    assert mesh > grid + 0.2
    assert grid > trees
    assert mesh > town + 0.2


def test_mesh_and_offset_grid_have_the_same_amount_of_road():
    # So the mesh wins on how its streets connect, not on how many there are.
    mesh, grid = quiet_mesh().streets["length"].sum(), arterial_grid().streets["length"].sum()
    assert mesh == pytest.approx(grid, rel=0.01)


def test_grid_whose_side_streets_line_up_scores_like_the_mesh():
    """Records current behavior, not a goal: arterials every half mile barely hurt if quiet
    streets run straight across them. docs/scoring-spec.md lists this as a known risk."""
    assert reach_score(quiet_mesh(arterial_every=800)) > 0.85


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


def test_longer_rides_never_reach_less():
    network = arterial_grid()
    riding = RidingNetwork(network, table_traffic(network.streets)["middle"].to_numpy())
    counted = riding.ride_ease(central_door(network), (4_000, 8_000, 33_000))
    totals = [(ease > 0) @ riding.length for ease in counted.values()]
    assert totals == sorted(totals) and totals[0] < totals[-1]
    assert not np.any([(ease > 0) & riding.busy for ease in counted.values()])
