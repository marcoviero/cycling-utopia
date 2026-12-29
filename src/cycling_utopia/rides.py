"""Find the best whole rides from a front door, and measure every km of them.

A ride goes out to a turning point and comes back. Adding up each measurement along the outward
and homeward routes to every junction gives every candidate ride's totals without tracing it.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

from cycling_utopia import score
from cycling_utopia.connectors import RidingNetwork
from cycling_utopia.network import Router

SHORTEST_RIDE = 0.7  # of the ride length
MAX_SHARED = 0.5  # of a ride's km that may repeat a better ride
N_RIDES = 3
CELL_M = 500  # keep the best candidate per cell of this size
MAX_TRACED = 150

# Loops, for the routes shown. The scores don't use any of this.
REPEAT_DISCOUNT = 0.15  # taken off a ride that is there-and-back all the way
LOOP_TURNS, LOOP_TURN_CELL_M = 40, 2_500  # turning points tried, one per cell of this size
RIDDEN_COST = 4  # how much dearer a road already ridden is on the way home
LOOP_SEARCH = 3  # which of SEARCHES the way home uses
REPEAT_STEP_M, REPEAT_NEAR_M, REPEAT_APART_M = 50, 40, 300

CLIMB_GRADE, CLIMB_DIP_M = 0.03, 10

# Ways to look for routes: how strongly to avoid dull roads, and the extra cost of a busy metre.
SEARCHES = ((None, 2), (0, 2), (0, 20), (3, 2), (3, 20), (10, 20))
MEASURES = ("length", "effort", "busy", "rise", "scenery", "days", "stops", "natural", "misery")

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
    canopy = s["canopy"].to_numpy(float)
    scenery = score.scenery_score(canopy, s["natural"].to_numpy(float))
    scenery = scenery * (1 - s["hard_land"].to_numpy(float))
    bleak = (s["paved_land"].to_numpy(float) >= 0.5) & (canopy < 0.15)
    miserable = bleak | (riding.effort > 1)  # effort is above 1 past the easy limit
    columns = {
        "length": length,
        "effort": length * riding.effort[street] + crossing,
        "busy": np.where(riding.busy[street], length, 0.0),
        "rise": np.where(forward, rise, fall),
        "scenery": length * scenery[street],
        "days": length * s["rideable_days"].to_numpy(float)[street],
        "stops": expected_stops(riding),
        "natural": length * (s["natural"].to_numpy(float)[street] > 0.5),  # reported, not scored
        "misery": length * miserable[street],
    }
    return np.column_stack([columns[name] for name in MEASURES])


def ride_scores(totals: dict[str, np.ndarray], biggest_climb, weather) -> dict[str, np.ndarray]:
    """Component scores from ride totals and the weather score at home.

    Works on one ride or on arrays of them.
    """
    metres = np.maximum(totals["length"], 1)
    return {
        "quiet_riding": score.quiet_riding_score(metres / np.maximum(totals["effort"], 1)),
        "climbing": score.climbing_score(totals["rise"] / metres * 1000, biggest_climb),
        "scenery": totals["scenery"] / metres,
        "rideable_days": weather + 0 * metres,
        "flow": score.flow_score(totals["stops"] / metres * 1000),
    }


def ride_values(totals: dict[str, np.ndarray], parts: dict, weights: dict):
    """One number per ride: its components combined, less the penalty for miserable stretches."""
    share = totals["misery"] / np.maximum(totals["length"], 1)
    return score.total_scores(parts, weights) * score.misery_factor(share)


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
        self.z = riding.network.nodes["z"].to_numpy(float)
        self.weather = riding.network.nodes["weather"].to_numpy(float)
        self.xy = riding.network.nodes[["x", "y"]].to_numpy(float)
        column = dict(zip(MEASURES, self.measures.T, strict=True))
        length = column["length"]
        # Judge each arc alone, spreading its stop over 300 m so short streets aren't ruled out.
        alone = column | {"stops": column["stops"] * length / np.maximum(length, 300)}
        slope = np.where(length > 30, column["rise"] / np.maximum(length, 1) * 1000, 0)
        appeal = ride_values(
            alone, ride_scores(alone, slope * 4, self.weather[riding.arcs.tail]), weights
        )
        self.costs = []
        for dullness, busy in SEARCHES:
            cost = (
                length if dullness is None else column["effort"] + dullness * (1 - appeal) * length
            )
            self.costs.append(cost + busy * column["busy"])
        self.routers: dict = {}

    def prepare(self, doors: np.ndarray, ride_m: float) -> None:
        """Set up the searches for some doors. No ride gets farther away than half its length."""
        riding, n = self.riding, self.riding.network.n_nodes
        middle = self.xy[doors].mean(axis=0)
        spread = np.hypot(*(self.xy[doors] - middle).T).max()
        near = np.hypot(*(self.xy - middle).T) <= ride_m / 2 + spread
        keep = near[riding.arcs.tail] & near[riding.arcs.head]
        self.routers[ride_m] = [
            [Router(n, arcs, cost, keep) for cost in self.costs]
            for arcs in (riding.arcs, riding.arcs.reversed())
        ]

    def best_rides(self, door: int, ride_m: float, most: int = N_RIDES) -> list[Ride]:
        """Up to `most` good rides that are at least half different, best first."""
        rides = self.candidates(door, ride_m)
        return pick_different(sorted(rides, key=lambda r: -r.value), self.riding, most)

    def rides_to_show(self, door: int, ride_m: float, most: int = N_RIDES) -> list[Ride]:
        """Like best_rides, but with more loops to pick from and a discount for repeated roads."""
        rides = self.candidates(door, ride_m) + self.loops(door, ride_m)
        for ride in rides:
            ride.raw["repeated"] = self.repeated(ride.arcs)
        rides.sort(key=lambda r: -r.value * (1 - REPEAT_DISCOUNT * r.raw["repeated"]))
        return pick_different(rides, self.riding, most)

    def candidates(self, door: int, ride_m: float) -> list[Ride]:
        """The most promising rides out by one route and home by the same or another."""
        near = np.flatnonzero(np.hypot(*(self.xy - self.xy[door]).T) <= ride_m / 2)
        out_trees, back_trees = (
            [router.tree(door) for router in routers] for routers in self.routers[ride_m]
        )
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
                    total = {k: v[ok] for k, v in total.items()}
                    parts = ride_scores(total, climb_guess[ok], self.weather[door])
                    value = ride_values(total, parts, self.weights)
                    found.append(pd.DataFrame({"at": near[ok], "i": i, "j": j, "value": value}))
        if not found:
            return []
        table = pd.concat(found, ignore_index=True)
        cell = (self.xy[table["at"]] // CELL_M).astype(int)
        table["cx"], table["cy"] = cell.T
        table = table.sort_values("value", ascending=False, kind="stable")
        table = table.drop_duplicates(["cx", "cy"]).head(MAX_TRACED)
        return [self.trace(out_trees[r.i], back_trees[r.j], r.at) for r in table.itertuples()]

    def loops(self, door: int, ride_m: float) -> list[Ride]:
        """Rides whose way home avoids the roads of the way out, where there is another way."""
        routers, arcs = self.routers[ride_m][0], self.riding.arcs
        near = np.flatnonzero(np.hypot(*(self.xy - self.xy[door]).T) <= ride_m / 2)
        climb_guess = np.maximum(self.z[near] - self.z[door], 0)
        trees, found = [router.tree(door) for router in routers], []
        for i, tree in enumerate(trees):
            # As if there and back. Leave room for a longer way home, which may be less busy.
            total = dict(zip(MEASURES, 2 * tree.total(self.measures)[near].T, strict=True))
            ok = np.flatnonzero(
                (total["length"] <= ride_m)
                & (total["length"] >= 0.5 * ride_m)
                & (total["busy"] <= 2 * self.riding.rules.busy_budget_m)
            )
            if len(ok):
                total = {k: v[ok] for k, v in total.items()}
                parts = ride_scores(total, climb_guess[ok], self.weather[door])
                value = ride_values(total, parts, self.weights)
                found.append(pd.DataFrame({"at": near[ok], "i": i, "value": value}))
        if not found:
            return []
        table = pd.concat(found, ignore_index=True)
        cell = (self.xy[table["at"]] // LOOP_TURN_CELL_M).astype(int)
        table["cx"], table["cy"] = cell.T
        table = table.sort_values("value", ascending=False, kind="stable")
        table = table.drop_duplicates(["cx", "cy"]).head(LOOP_TURNS)
        router, rides = routers[LOOP_SEARCH], []
        street = arcs.street[router.best]
        for row in table.itertuples():
            going = walk(trees[row.i].arc, trees[row.i].parent, row.at)
            ridden = np.isin(street, arcs.street[going])
            graph = router.graph.copy()
            graph.data = graph.data * np.where(ridden, RIDDEN_COST, 1)
            cost, parent = dijkstra(graph, indices=row.at, return_predecessors=True)
            if not np.isfinite(cost[door]):
                continue
            arc = np.full(router.n_nodes, -1)
            reached = np.flatnonzero(parent >= 0)
            wanted = parent[reached].astype(np.int64) * router.n_nodes + reached
            arc[reached] = router.best[np.searchsorted(router.keys, wanted)]
            path = np.concatenate([going, walk(arc, parent, door)])
            length, busy = self.measures[path][:, [0, MEASURES.index("busy")]].sum(axis=0)
            fits = SHORTEST_RIDE * ride_m <= length <= ride_m
            if fits and busy <= self.riding.rules.busy_budget_m:
                rides.append(self.measured(path))
        return rides

    def repeated(self, path: np.ndarray) -> float:
        """Share of a ride within a few metres of another part of it, such as the way out.

        The other side of a divided road counts, and so does a path beside the road. Streets are
        taken as straight between junctions.
        """
        arcs, length = self.riding.arcs, self.riding.length[self.riding.arcs.street[path]]
        along = np.concatenate([[0], np.cumsum(length)])
        at = np.arange(0, along[-1], REPEAT_STEP_M)
        nodes = self.xy[np.append(arcs.tail[path], arcs.head[path[-1]])]
        xy = np.column_stack([np.interp(at, along, nodes[:, k]) for k in (0, 1)])
        a, b = cKDTree(xy).query_pairs(REPEAT_NEAR_M, output_type="ndarray").T
        far = np.abs(at[a] - at[b]) > REPEAT_APART_M
        again = np.zeros(len(at), bool)
        again[a[far]] = again[b[far]] = True
        return float(again.mean())

    def trace(self, out_tree, back_tree, turn: int) -> Ride:
        going, node = [], turn
        while out_tree.arc[node] >= 0:
            going.append(out_tree.arc[node])
            node = out_tree.parent[node]
        coming, node = [], turn
        while back_tree.arc[node] >= 0:
            coming.append(back_tree.arc[node])
            node = back_tree.parent[node]
        return self.measured(np.array(going[::-1] + coming))

    def measured(self, path: np.ndarray) -> Ride:
        """A ride along these arcs, with its scores."""
        arcs = self.riding.arcs
        totals = dict(zip(MEASURES, self.measures[path].sum(axis=0), strict=True))
        z = self.z[np.append(arcs.tail[path], arcs.head[path[-1]])]
        climb = biggest_climb(z, self.riding.length[arcs.street[path]])
        parts = {
            k: float(v)
            for k, v in ride_scores(totals, climb, self.weather[arcs.tail[path[0]]]).items()
        }
        km = totals["length"] / 1000
        turn_door = arcs.tail[path[0]]
        raw = {
            "ride_km": km,
            "ease": totals["length"] / totals["effort"],
            "climb_per_km": totals["rise"] / km,
            "biggest_climb": climb,
            "stops_per_km": totals["stops"] / km,
            "days": totals["days"] / totals["length"],
            "busy_m": totals["busy"],
            "miserable_share": totals["misery"] / totals["length"],
            "natural_share": totals["natural"] / totals["length"],
            "farthest_km": np.hypot(*(self.xy[arcs.head[path]] - self.xy[turn_door]).T).max()
            / 1000,
        }
        return Ride(path, parts, raw, float(ride_values(totals, parts, self.weights)))


def walk(arc: np.ndarray, parent: np.ndarray, end: int) -> np.ndarray:
    """The arcs from a tree's source to a node, in riding order."""
    path, node = [], end
    while arc[node] >= 0:
        path.append(arc[node])
        node = parent[node]
    return np.array(path[::-1], dtype=int)


def pick_different(rides: list[Ride], riding: RidingNetwork, most: int = N_RIDES) -> list[Ride]:
    chosen, ridden = [], np.zeros(len(riding.length), bool)
    for ride in rides:
        streets = riding.arcs.street[ride.arcs]
        metres = riding.length[streets]
        if metres[ridden[streets]].sum() <= MAX_SHARED * metres.sum():
            chosen.append(ride)
            ridden[streets] = True
            if len(chosen) == most:
                break
    return chosen


def rides_from(finder: RideFinder, door: int, ride_m: float, most: int = N_RIDES) -> list[dict]:
    """One row per ride."""
    return [
        {"door": int(door), "ride_m": ride_m, "rank": rank, "value": ride.value, **ride.parts}
        | ride.raw
        for rank, ride in enumerate(finder.best_rides(door, ride_m, most), start=1)
    ]


def score_doors(rides: pd.DataFrame, doors, weights: dict = score.WEIGHTS) -> pd.DataFrame:
    """Total and best-ride component scores for each door, from its saved rides."""
    rows = []
    for door in doors:
        row = dict.fromkeys(("total", *weights), 0.0) | {"door": door, "worth_riding": 0}
        for ride_m, share in score.RIDE_MIX.items():
            own = rides[(rides["door"] == door) & (rides["ride_m"] == ride_m)].sort_values("rank")
            if len(own):
                row["total"] += share * score.rides_score(own["value"].tolist())
                row["worth_riding"] += int((own["value"].head(N_RIDES) >= score.WORTH_RIDING).sum())
                for name in weights:
                    row[name] += share * own[name].iloc[0]
        rows.append(row)
    return pd.DataFrame(rows)
