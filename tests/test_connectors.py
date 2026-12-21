"""Small hand-checkable networks, and a comparison with an exact route search."""

import heapq

import numpy as np
import pandas as pd
import pytest
from synthetic import arterial_grid, central_door

from cycling_utopia.connectors import RideRules, RidingNetwork
from cycling_utopia.network import Network, dead_ends, make_arcs, shortest_tree
from cycling_utopia.traffic import table_traffic


def network(n, streets):
    nodes = pd.DataFrame({"x": np.zeros(n), "y": np.zeros(n)})
    return Network(nodes, pd.DataFrame(streets, columns=["u", "v", "length"]))


def test_parallel_streets_use_the_shorter_one():
    net = network(2, [(0, 1, 500), (0, 1, 300)])
    arcs = make_arcs(net, np.array([True, True]))
    lengths = net.streets["length"].to_numpy(float)[arcs.street]
    tree = shortest_tree(2, arcs, lengths, 0)
    assert tree.cost[1] == 300
    assert tree.total(lengths)[1] == 300


def test_oneway_streets_block_the_return():
    net = network(2, [(0, 1, 500)])
    net.streets["oneway"] = True
    riding = RidingNetwork(net, np.array([100.0]), RideRules(min_branch_m=0))
    assert not riding.quiet_reach(0, (10_000,))[10_000].any()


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


def test_busy_budget_covers_the_whole_ride():
    # A quiet loop reached by a busy link, ridden once out and once back.
    loop = [(1, 2, 2000), (2, 3, 2000), (3, 1, 2000)]
    for link, expected in [(400, True), (405, False)]:
        net = network(4, [(0, 1, link), *loop])
        riding = RidingNetwork(net, np.array([9_000.0, 100, 100, 100]))
        assert riding.quiet_reach(0, (30_000,))[30_000][1:].all() == expected


def exact_labels(riding, arcs, door, limit):
    """Every best trade-off between effort and busy metres, by brute force."""
    rules, neighbours = riding.rules, {}
    for t, h, s in zip(arcs.tail.tolist(), arcs.head.tolist(), arcs.street.tolist()):
        crossing = rules.crossing_m if riding.quiet[s] and riding.touches_busy[t] else 0
        busy = riding.length[s] if riding.busy[s] else 0
        neighbours.setdefault(t, []).append((h, riding.length[s] + crossing, busy))
    labels, queue = {}, [(0.0, 0.0, door)]
    while queue:
        effort, busy, node = heapq.heappop(queue)
        if any(b <= busy + 1e-9 for _, b in labels.get(node, [])):
            continue
        labels.setdefault(node, []).append((effort, busy))
        for head, more_effort, more_busy in neighbours.get(node, []):
            if busy + more_busy <= rules.busy_budget_m and effort + more_effort <= limit:
                heapq.heappush(queue, (effort + more_effort, busy + more_busy, head))
    return labels


@pytest.mark.parametrize("seed", range(4))
def test_fast_search_against_exact_search(seed):
    """It must never count an impossible ride, and may miss only a little road."""
    net, ride = arterial_grid(), 12_000
    rng = np.random.default_rng(seed)
    cars = table_traffic(net.streets)["middle"].to_numpy() * rng.choice([1, 10], len(net.streets))
    riding = RidingNetwork(net, cars, RideRules(detour=1e6))
    door = central_door(net)
    found = riding.quiet_reach(door, (ride,))[ride]
    out = exact_labels(riding, riding.arcs, door, ride)
    back = exact_labels(riding, riding.arcs.reversed(), door, ride)
    exact = np.zeros(len(found), bool)
    for t, h, s in zip(riding.arcs.tail, riding.arcs.head, riding.arcs.street):
        if riding.quiet[s] and not riding.dead_end[s]:
            exact[s] |= any(
                a + riding.length[s] + c <= ride and b + d <= riding.rules.busy_budget_m
                for a, b in out.get(t, [])
                for c, d in back.get(h, [])
            )
    assert not (found & ~exact).any()
    assert found @ riding.length >= 0.9 * (exact @ riding.length)
    print(f"found {found @ riding.length:.0f} of {exact @ riding.length:.0f} m")
