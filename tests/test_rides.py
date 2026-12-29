"""Every ride must be one a person could follow, and measured correctly."""

import numpy as np
import pytest
from synthetic import Builder, central_door, quiet_mesh

from cycling_utopia.connectors import RidingNetwork
from cycling_utopia.rides import (
    CLIMB_DIP_M,
    CLIMB_GRADE,
    MEASURES,
    REPEAT_DISCOUNT,
    SHORTEST_RIDE,
    RideFinder,
    biggest_climb,
    expected_stops,
)
from cycling_utopia.traffic import table_traffic


def finder_for(network):
    return RideFinder(RidingNetwork(network, table_traffic(network.streets)["middle"].to_numpy()))


def test_rides_are_real_and_different():
    network = quiet_mesh()
    rng = np.random.default_rng(0)
    network.nodes["z"] = z = rng.uniform(0, 60, network.n_nodes)
    change = z[network.streets["v"]] - z[network.streets["u"]]
    network.streets["rise"], network.streets["fall"] = np.maximum(change, 0), np.maximum(-change, 0)
    # A third of streets are one-way, so the way home often differs from the way out.
    network.streets["oneway"] = rng.random(len(network.streets)) < 0.3
    network.streets["natural"] = rng.random(len(network.streets))
    finder, door = finder_for(network), central_door(network)
    riding = finder.riding
    finder.prepare(np.array([door]), 33_000)
    rides = finder.best_rides(door, 33_000)
    assert len(rides) == 3
    seen = set()
    for ride in rides:
        tail, head = riding.arcs.tail[ride.arcs], riding.arcs.head[ride.arcs]
        assert tail[0] == door and head[-1] == door
        assert (head[:-1] == tail[1:]).all()  # no gaps
        streets = riding.arcs.street[ride.arcs]
        wrong_way = network.streets["u"].to_numpy()[streets] != tail
        assert not (network.streets["oneway"].to_numpy()[streets] & wrong_way).any()
        assert SHORTEST_RIDE * 33_000 <= riding.length[streets].sum() <= 33_000
        assert riding.length[streets][riding.busy[streets]].sum() <= riding.rules.busy_budget_m
        climbed = np.maximum(z[head] - z[tail], 0).sum()
        assert ride.raw["climb_per_km"] * ride.raw["ride_km"] == pytest.approx(climbed)
        shared = sum(riding.length[s] for s in streets if s in seen)
        assert shared <= 0.5 * riding.length[streets].sum()
        seen |= set(streets)


def test_biggest_climb_examples():
    km = np.full(4, 1_000.0)
    assert biggest_climb(np.array([0, 50, 100, 150, 200.0]), km) == 200
    assert biggest_climb(np.array([200, 150, 100, 50, 0.0]), km) == 0
    assert biggest_climb(np.array([0, 100, 95, 200, 200.0]), km) == 200  # a 5 m dip is fine
    assert biggest_climb(np.array([0, 100, 60, 160, 160.0]), km) == 100  # 40 m breaks it in two
    assert biggest_climb(np.array([0, 10, 20, 30, 40.0]), km) == 0  # 1% is too gentle
    assert biggest_climb(np.array([0, 10, 20, 120, 220.0]), np.array([5e3, 5e3, 1e3, 1e3])) == 210


def test_biggest_climb_matches_brute_force():
    rng = np.random.default_rng(1)
    for _ in range(300):
        z = np.cumsum(rng.normal(2, 12, 25))
        length = rng.uniform(50, 800, 24)
        along = np.concatenate([[0], np.cumsum(length)])
        best = 0.0
        for a in range(25):
            for b in range(a + 1, 25):
                part = z[a : b + 1]
                dip = (np.maximum.accumulate(part) - part).max()
                steep = z[b] - z[a] >= CLIMB_GRADE * (along[b] - along[a])
                if dip <= CLIMB_DIP_M and part.min() == z[a] and steep:
                    best = max(best, z[b] - z[a])
        assert biggest_climb(z, length) == pytest.approx(best)


def crossroads(side="residential", **node_tags):
    """An east-west side street crossing a north-south road, with a T at its far end."""
    b = Builder()
    b.line([(-500, 0), (0, 0), (500, 0)], side)
    b.line([(0, -500), (0, 0), (0, 500)], "secondary")
    b.line([(500, -500), (500, 0), (500, 500)], side)
    network = b.build()
    for name, value in node_tags.items():
        network.nodes.loc[b.node(0, 0), name] = value
    riding = finder_for(network).riding
    stops = expected_stops(riding)
    at = {
        (b.points[t], b.points[h]): s for t, h, s in zip(riding.arcs.tail, riding.arcs.head, stops)
    }
    return lambda *way: at[tuple((float(x), float(y)) for x, y in way)]


def test_expected_stops():
    stops = crossroads()
    assert stops((-500, 0), (0, 0)) == 1  # side street meets a bigger road
    assert stops((0, -500), (0, 0)) == 0  # the bigger road doesn't stop
    assert stops((0, 0), (500, 0)) == 0.25  # three equal streets
    assert crossroads("secondary")((-500, 0), (0, 0)) == 0.5  # four equal roads
    assert crossroads(signal=True)((0, -500), (0, 0)) == 1
    assert crossroads(all_way_stop=True)((0, -500), (0, 0)) == 1


def test_measures_have_no_gaps():
    assert np.isfinite(finder_for(quiet_mesh()).measures).all()
    assert finder_for(quiet_mesh()).measures.shape[1] == len(MEASURES)


def test_bleak_surroundings_make_a_street_miserable_and_ugly():
    network = quiet_mesh()
    s = network.streets
    s.loc[0, ["paved_land", "canopy"]] = [0.9, 0.05]  # bleak
    s.loc[1, ["paved_land", "canopy"]] = [0.9, 0.30]  # built up but leafy
    s.loc[2, ["hard_land", "canopy"]] = [0.5, 0.50]  # half of it parking lots
    s.loc[[0, 1, 2], "highway"] = "residential"
    finder = finder_for(network)
    column = dict(zip(MEASURES, finder.measures.T, strict=True))
    arc = [int(np.flatnonzero(finder.riding.arcs.street == k)[0]) for k in range(3)]
    share = column["misery"][arc] / column["length"][arc]
    assert share.tolist() == [1, 0, 0]
    assert (column["scenery"][arc] / column["length"][arc])[2] == pytest.approx(0.5)


def test_a_loop_is_shown_first_when_it_is_about_as_good():
    network = quiet_mesh()
    finder, door = finder_for(network), central_door(network)
    finder.prepare(np.array([door]), 33_000)
    first = finder.rides_to_show(door, 33_000)[0]
    assert first.raw["repeated"] < 0.3
    best = finder.best_rides(door, 33_000)[0]
    assert first.value >= (1 - REPEAT_DISCOUNT) * best.value
    tail, head = finder.riding.arcs.tail[first.arcs], finder.riding.arcs.head[first.arcs]
    assert tail[0] == door and head[-1] == door and (head[:-1] == tail[1:]).all()


def test_repeated_share_counts_the_way_back():
    network = quiet_mesh()
    finder, door = finder_for(network), central_door(network)
    arcs, path, node = finder.riding.arcs, [], door
    for _ in range(8):  # eight streets out and the same eight back
        arc = next(a for a in np.flatnonzero(arcs.tail == node) if arcs.street[a] not in
                   arcs.street[path])  # fmt: skip
        path.append(arc)
        node = arcs.head[arc]
    back = [
        np.flatnonzero((arcs.street == arcs.street[a]) & (arcs.tail == arcs.head[a]))[0]
        for a in path[::-1]
    ]
    assert finder.repeated(np.array(path + back)) > 0.7
