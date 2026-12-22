"""Find the best whole rides from a front door, and measure every km of them.

A ride goes out to a turning point and comes back. Adding up each measurement along the outward
and homeward routes to every junction gives every candidate ride's totals without tracing it.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from cycling_utopia import score
from cycling_utopia.connectors import RidingNetwork
from cycling_utopia.network import Router

SHORTEST_RIDE = 0.7  # of the ride length
MAX_SHARED = 0.5  # of a ride's km that may repeat a better ride
N_RIDES = 3
CELL_M = 500  # keep the best candidate per cell of this size
MAX_TRACED = 150

CLIMB_GRADE, CLIMB_DIP_M = 0.03, 10

# Ways to look for routes: how strongly to avoid dull roads, and the extra cost of a busy metre.
SEARCHES = ((None, 2), (0, 2), (0, 20), (3, 2), (3, 20), (10, 20))
MEASURES = ("length", "effort", "busy", "rise", "scenery", "days", "stops")

# OSM classes from small to big, for working out who has to stop.
RANK = {
    "living_street": 1, "residential": 1, "unclassified": 2, "tertiary": 3, "secondary": 4,
    "primary": 5, "trunk": 6, "motorway": 7,
}  # fmt: skip


@dataclass
class Ride:
    arcs: np.ndarray  # in riding order
    parts: dict[str, float]  # component scores
    raw: dict[str, float]
    value: float


def expected_stops(riding: RidingNetwork) -> np.ndarray:
    """Stops on arriving at the head of each arc, estimating stop signs that aren't mapped."""
    s, nodes, arcs = riding.network.streets, riding.network.nodes, riding.arcs
    n = riding.network.n_nodes
    is_road = s["is_road"].to_numpy(bool)
    rank = s["highway"].str.removesuffix("_link").map(RANK).fillna(0).to_numpy(int)
    rank = np.where(is_road, rank, 0)
    ends = s[["u", "v"]].to_numpy()
    legs = np.bincount(ends[is_road].ravel(), minlength=n)
    biggest, smallest = np.zeros(n, int), np.full(n, 99)
    for side in (0, 1):
        np.maximum.at(biggest, ends[is_road, side], rank[is_road])
        np.minimum.at(smallest, ends[is_road, side], rank[is_road])

    head, own = arcs.head, rank[arcs.street]
    meets_bigger = own < biggest[head]
    all_equal = biggest[head] == smallest[head]
    guess = np.where(
        meets_bigger, 1.0, np.where(all_equal, np.where(legs[head] >= 4, 0.5, 0.25), 0)
    )
    guess = np.where(legs[head] >= 3, guess, 0.0)

    toward_v = arcs.head == ends[arcs.street, 1]
    tagged = np.where(toward_v, s["stop_v"].to_numpy(bool)[arcs.street],
                      s["stop_u"].to_numpy(bool)[arcs.street])  # fmt: skip
    tagged = tagged | nodes["all_way_stop"].to_numpy(bool)[head]
    signal = nodes["signal"].to_numpy(bool)
    stops = np.where(signal[head] | tagged, 1.0, guess)
    # The short street between two signals of one junction isn't a second stop.
    inside = signal[head] & signal[arcs.tail] & (riding.length[arcs.street] < 40)
    return np.where(inside, 0.0, stops)


def arc_measures(riding: RidingNetwork) -> np.ndarray:
    """One row per arc, one column per entry of MEASURES. Each adds up along a route."""
    s, arcs, rules = riding.network.streets, riding.arcs, riding.rules
    street = arcs.street
    length = riding.length[street]
    crossing = np.minimum(
        rules.crossing_m * riding.busiest_at[arcs.tail] / riding.busy_min, rules.crossing_max_m
    ) * (riding.usable[street] & (riding.busiest_at[arcs.tail] > riding.busy_min))
    forward = s["u"].to_numpy()[street] == arcs.tail
    rise, fall = s["rise"].to_numpy(float)[street], s["fall"].to_numpy(float)[street]
    scenery = score.scenery_score(s["canopy"].to_numpy(float), s["natural"].to_numpy(float))
    columns = {
        "length": length,
        "effort": length * riding.effort[street] + crossing,
        "busy": np.where(riding.busy[street], length, 0.0),
        "rise": np.where(forward, rise, fall),
        "scenery": length * scenery[street],
        "days": length * s["rideable_days"].to_numpy(float)[street],
        "stops": expected_stops(riding),
    }
    return np.column_stack([columns[name] for name in MEASURES])


def ride_scores(totals: dict[str, np.ndarray], biggest_climb) -> dict[str, np.ndarray]:
    """Component scores from ride totals. Works on one ride or on arrays of them."""
    metres = np.maximum(totals["length"], 1)
    return {
        "quiet_riding": score.quiet_riding_score(metres / np.maximum(totals["effort"], 1)),
        "climbing": score.climbing_score(totals["rise"] / metres * 1000, biggest_climb),
        "scenery": totals["scenery"] / metres,
        "rideable_days": score.rideable_days_score(totals["days"] / metres),
        "flow": score.flow_score(totals["stops"] / metres * 1000),
    }


def biggest_climb(z: np.ndarray, length: np.ndarray) -> float:
    """Most height gained in one go: 3% or more on average, never dropping over 10 m.

    z has one more entry than length: the height at each junction along the ride.
    """
    best, along = 0.0, np.concatenate([[0], np.cumsum(length)])
    highest_ahead = np.maximum.accumulate(z[::-1])[::-1]
    for start in range(len(z) - 1):
        if highest_ahead[start] - z[start] <= best:
            continue
        if start and z[start] - z[start - 1] >= CLIMB_GRADE * (along[start] - along[start - 1]) > 0:
            continue  # starting one junction earlier gives a bigger climb that is steep enough
        peak = z[start]
        for end in range(start + 1, len(z)):
            peak = max(peak, z[end])
            if z[end] < peak - CLIMB_DIP_M or z[end] < z[start]:
                break
            gain = z[end] - z[start]
            if gain > best and gain >= CLIMB_GRADE * (along[end] - along[start]):
                best = gain
    return float(best)


class RideFinder:
    """Rides over one network for one rider and traffic estimate. Reuse it for many doors."""

    def __init__(self, riding: RidingNetwork, weights: dict = score.WEIGHTS):
        self.riding, self.weights = riding, weights
        self.measures = arc_measures(riding)
        n = riding.network.n_nodes
        self.z = riding.network.nodes["z"].to_numpy(float)
        self.xy = riding.network.nodes[["x", "y"]].to_numpy(float)
        column = dict(zip(MEASURES, self.measures.T, strict=True))
        length = column["length"]
        # Judge each arc alone, spreading its stop over 300 m so short streets aren't ruled out.
        alone = column | {"stops": column["stops"] * length / np.maximum(length, 300)}
        slope = np.where(length > 30, column["rise"] / np.maximum(length, 1) * 1000, 0)
        appeal = score.total_scores(ride_scores(alone, slope * 4), weights)
        self.out_routers, self.back_routers = [], []
        for dullness, busy in SEARCHES:
            cost = (
                length if dullness is None else column["effort"] + dullness * (1 - appeal) * length
            )
            cost = cost + busy * column["busy"]
            self.out_routers.append(Router(n, riding.arcs, cost))
            self.back_routers.append(Router(n, riding.arcs.reversed(), cost))

    def best_rides(self, door: int, ride_m: float) -> list[Ride]:
        """Up to N_RIDES good rides that are at least half different, best first."""
        near = np.flatnonzero(np.hypot(*(self.xy - self.xy[door]).T) <= ride_m / 2)
        out_trees = [router.tree(door) for router in self.out_routers]
        back_trees = [router.tree(door) for router in self.back_routers]
        out = [tree.total(self.measures)[near] for tree in out_trees]
        back = [tree.total(self.measures)[near] for tree in back_trees]
        found = []
        climb_guess = np.maximum(self.z[near] - self.z[door], 0)
        for i, going in enumerate(out):
            for j, coming in enumerate(back):
                total = dict(zip(MEASURES, (going + coming).T, strict=True))
                ok = np.flatnonzero(
                    (total["length"] <= ride_m)
                    & (total["length"] >= SHORTEST_RIDE * ride_m)
                    & (total["busy"] <= self.riding.rules.busy_budget_m)
                )
                if len(ok):
                    parts = ride_scores({k: v[ok] for k, v in total.items()}, climb_guess[ok])
                    value = score.total_scores(parts, self.weights)
                    found.append(pd.DataFrame({"at": near[ok], "i": i, "j": j, "value": value}))
        if not found:
            return []
        table = pd.concat(found, ignore_index=True)
        cell = (self.xy[table["at"]] // CELL_M).astype(int)
        table["cx"], table["cy"] = cell.T
        table = table.sort_values("value", ascending=False, kind="stable")
        table = table.drop_duplicates(["cx", "cy"]).head(MAX_TRACED)
        rides = [self.trace(out_trees[r.i], back_trees[r.j], r.at) for r in table.itertuples()]
        return pick_different(sorted(rides, key=lambda r: -r.value), self.riding)

    def trace(self, out_tree, back_tree, turn: int) -> Ride:
        going, node = [], turn
        while out_tree.arc[node] >= 0:
            going.append(out_tree.arc[node])
            node = out_tree.parent[node]
        coming, node = [], turn
        while back_tree.arc[node] >= 0:
            coming.append(back_tree.arc[node])
            node = back_tree.parent[node]
        path = np.array(going[::-1] + coming)
        arcs = self.riding.arcs
        totals = dict(zip(MEASURES, self.measures[path].sum(axis=0), strict=True))
        z = self.z[np.append(arcs.tail[path], arcs.head[path[-1]])]
        climb = biggest_climb(z, self.riding.length[arcs.street[path]])
        parts = {k: float(v) for k, v in ride_scores(totals, climb).items()}
        km = totals["length"] / 1000
        raw = {
            "ride_km": km,
            "ease": totals["length"] / totals["effort"],
            "climb_per_km": totals["rise"] / km,
            "biggest_climb": climb,
            "stops_per_km": totals["stops"] / km,
            "days": totals["days"] / totals["length"],
            "busy_m": totals["busy"],
        }
        return Ride(path, parts, raw, score.total_score(parts, self.weights))


def pick_different(rides: list[Ride], riding: RidingNetwork) -> list[Ride]:
    chosen, ridden = [], np.zeros(len(riding.length), bool)
    for ride in rides:
        streets = riding.arcs.street[ride.arcs]
        metres = riding.length[streets]
        if metres[ridden[streets]].sum() <= MAX_SHARED * metres.sum():
            chosen.append(ride)
            ridden[streets] = True
            if len(chosen) == N_RIDES:
                break
    return chosen


def measure_door(finder: RideFinder, door: int) -> dict[str, float]:
    """Component scores and total for one door. A ride that can't be found scores 0."""
    parts, raw = dict.fromkeys(finder.weights, 0.0), {}
    for ride_m, share in score.RIDE_MIX.items():
        rides = finder.best_rides(door, ride_m)
        raw["rides_found"] = raw.get("rides_found", 0) + len(rides)
        for ride in rides:
            for name, value in ride.parts.items():
                parts[name] += share * value / N_RIDES
            for name, value in ride.raw.items():
                raw[name] = raw.get(name, 0.0) + share * value / N_RIDES
    return {
        "total": score.total_score(parts, finder.weights),
        **{f"score_{name}": value for name, value in parts.items()},
        **raw,
    }
