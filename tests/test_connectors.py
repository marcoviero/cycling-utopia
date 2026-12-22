"""Small hand-checkable networks."""

import numpy as np
import pandas as pd
import pytest

from cycling_utopia.connectors import RidingNetwork
from cycling_utopia.network import Network, Router, dead_ends, make_arcs


def network(n, streets):
    nodes = pd.DataFrame({"x": np.zeros(n), "y": np.zeros(n)})
    return Network(nodes, pd.DataFrame(streets, columns=["u", "v", "length"]))


def test_parallel_streets_use_the_shorter_one():
    net = network(2, [(0, 1, 500), (0, 1, 300)])
    arcs = make_arcs(net, np.array([True, True]))
    lengths = net.streets["length"].to_numpy(float)[arcs.street]
    tree = Router(2, arcs, lengths).tree(0)
    assert tree.cost[1] == 300
    assert tree.total(lengths)[1] == 300


def test_dead_end_includes_a_loop_with_one_exit():
    # Big square 0-1-2-3, a stem 0-4, and a small loop 4-5-6 at the end of it.
    streets = [(0, 1, 5000), (1, 2, 5000), (2, 3, 5000), (3, 0, 5000)]
    streets += [(0, 4, 200), (4, 5, 100), (5, 6, 100), (6, 4, 100)]
    dead = dead_ends(network(7, streets), np.ones(8, bool))
    assert dead.tolist() == [False] * 4 + [True] * 4


def test_road_between_two_large_networks_is_not_a_dead_end():
    left = [(0, 1, 3000), (1, 2, 3000), (2, 0, 3000)]
    right = [(3, 4, 3000), (4, 5, 3000), (5, 3, 3000)]
    dead = dead_ends(network(6, [*left, *right, (2, 3, 1000)]), np.ones(7, bool))
    assert not dead.any()


def test_effort_by_traffic():
    net = network(6, [(0, 1, 100), (1, 2, 100), (2, 3, 100), (3, 4, 100), (4, 5, 100)])
    net.streets["bike_space"] = [False, False, False, False, True]
    riding = RidingNetwork(net, np.array([100, 4_800, 6_500, 20_000, 9_000.0]))
    assert riding.effort[[0, 1, 4]] == pytest.approx(1)
    assert 1 < riding.effort[2] < 5
    assert riding.effort[3] == pytest.approx(5)
    assert riding.busy.tolist() == [False, False, False, True, False]
