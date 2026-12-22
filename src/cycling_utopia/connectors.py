"""The two definitions of a quiet connector.

A (road level): a quiet road that lies on many quiet paths and isn't on a dead-end branch.
B (door level): the road a rider can use on a closed ride from one front door, and how easily.
"""

from dataclasses import dataclass

import igraph as ig
import numpy as np

from cycling_utopia.network import Network, Router, dead_ends, make_arcs


@dataclass(frozen=True)
class RideRules:
    """What a rider accepts. docs/scoring-spec.md explains the defaults."""

    quiet_max: float = 2_000  # cars per day
    busy_ratio: float = 4  # a road is busy above this many times quiet_max
    busy_effort: float = 5  # effort of a busy km, in quiet km
    bike_space_factor: float = 0.5  # traffic felt from a bike lane or shoulder
    busy_budget_m: float = 805  # riding along busy roads, whole ride
    detour: float = 1.25
    detour_grace_m: float = 500
    crossing_m: float = 100  # riding that one busy crossing is worth
    min_branch_m: float = 5_000


# Ways to search for routes: what to minimize, and the extra cost of each busy metre. No single
# search finds every useful route: the short ones spend the busy-road budget, others save it.
SEARCHES = tuple((base, extra) for base in ("length", "effort") for extra in (0, 2, 20))


class RidingNetwork:
    """A network with its roads sorted into quiet, moderate, busy and unusable for one traffic estimate."""

    def __init__(self, network: Network, cars_per_day: np.ndarray, rules: RideRules = RideRules()):
        self.network, self.rules = network, rules
        s = network.streets
        rideable = (s["paved"] & s["public"] & s["bike_ok"]).to_numpy(bool)
        self.length = s["length"].to_numpy(float)
        felt = cars_per_day * np.where(s["bike_space"], rules.bike_space_factor, 1.0)
        busy_min = rules.quiet_max * rules.busy_ratio
        self.quiet = rideable & (felt <= rules.quiet_max)
        self.busy = rideable & (felt > busy_min)
        self.usable = rideable & ~self.busy  # quiet or moderate
        # Effort per metre: 1 up to quiet_max, then rising with the log of traffic until busy.
        share = np.log(np.maximum(felt, 1) / rules.quiet_max) / np.log(rules.busy_ratio)
        self.effort = 1 + (rules.busy_effort - 1) * np.clip(share, 0, 1)
        self.dead_end = dead_ends(network, rideable, rules.min_branch_m)

        self.arcs = make_arcs(network, rideable)
        # A bike lane doesn't help anyone cross, and roads closed to bikes still need crossing.
        has_cars = s["car_ok"].to_numpy(bool) & (cars_per_day > busy_min)
        self.touches_busy = np.zeros(network.n_nodes, dtype=bool)
        self.touches_busy[s.loc[has_cars, ["u", "v"]].to_numpy().ravel()] = True
        self._searches: dict = {}  # filled on first use, then shared by every door

    def _prepare(self, back: bool) -> tuple:
        if back not in self._searches:
            arcs = self.arcs.reversed() if back else self.arcs
            length = self.length[arcs.street]
            busy_m = np.where(self.busy[arcs.street], length, 0.0)
            # Charge the crossing on the way out of the junction. The door itself is charged too,
            # which adds the same 100 m to every route from a door on a busy road.
            crossing = self.usable[arcs.street] & self.touches_busy[arcs.tail]
            effort = length * self.effort[arcs.street] + crossing * self.rules.crossing_m
            base = {"length": length, "effort": effort}
            routers = [
                Router(self.network.n_nodes, arcs, base[name] + extra * busy_m)
                for name, extra in SEARCHES
            ]
            self._searches[back] = (length, busy_m, effort, routers)
        return self._searches[back]

    def _labels(self, door: int, back: bool, limit: float) -> tuple[np.ndarray, ...]:
        """Effort, busy metres and length to each node, one row per search.

        With `back`, routes run toward the door.
        """
        length, busy_m, effort, routers = self._prepare(back)
        rows = []
        for (name, extra), router in zip(SEARCHES, routers, strict=True):
            # Routes needing over 2.5 times their length in effort aren't worth finding.
            most = limit * (2.5 if name == "effort" else 1) + extra * self.rules.busy_budget_m
            tree = router.tree(door, most)
            rows.append([tree.total(effort), tree.total(busy_m), tree.total(length)])
        effort_rows, busy_rows, length_rows = np.array(rows).transpose(1, 0, 2)
        return effort_rows, busy_rows, length_rows

    def ride_ease(self, door: int, ride_lengths_m: tuple[float, ...]) -> dict[float, np.ndarray]:
        """Definition B: for each ride length, how easy it is to ride each street from this door.

        Ease is the length of the ride out, along the street and back, divided by its effort. It is
        0 for streets that don't count: busy ones, dead ends, and those that no ride can include
        within its length, the busy-road budget and the detour limit.
        """
        rules, arcs = self.rules, self.arcs
        longest = max(ride_lengths_m)
        out, out_busy, out_length = self._labels(door, False, longest)
        back, back_busy, back_length = self._labels(door, True, longest)

        # The first search minimizes length alone, so it is the shortest route by any road.
        direct = out_length[0]
        allowed = np.maximum(direct * rules.detour, direct + rules.detour_grace_m)
        quietly = np.where(out_busy <= rules.busy_budget_m, out_length, np.inf).min(axis=0)
        # An unreachable node has inf on both sides, so ask for a finite route as well.
        good_route = np.isfinite(quietly) & (quietly <= allowed)

        candidates = np.flatnonzero(
            self.usable[arcs.street] & ~self.dead_end[arcs.street] & good_route[arcs.tail]
        )
        tail, head = arcs.tail[candidates], arcs.head[candidates]
        street = arcs.street[candidates]
        here = self.length[street]
        ease = {ride: np.zeros(len(candidates)) for ride in ride_lengths_m}
        for i in range(len(SEARCHES)):
            for j in range(len(SEARCHES)):
                length = out_length[i, tail] + here + back_length[j, head]
                effort = out[i, tail] + here * self.effort[street] + back[j, head]
                fits = out_busy[i, tail] + back_busy[j, head] <= rules.busy_budget_m
                fits &= length <= longest
                value = np.where(fits, length / np.where(fits, effort, 1.0), 0.0)
                for ride, best in ease.items():
                    np.maximum(best, np.where(length <= ride, value, 0.0), out=best)
        result = {}
        for ride, value in ease.items():
            result[ride] = np.zeros(len(self.length))
            np.maximum.at(result[ride], street, value)
        return result

    def quiet_betweenness(self, near_m: float = 2_000, far_m: float = 15_000) -> np.ndarray:
        """How many quiet paths between points near_m to far_m apart use each quiet street.

        Paths may use moderate and busy roads at their higher effort, so only short links pay.
        """
        rows = np.flatnonzero(self.usable | self.busy)
        result = np.zeros(len(self.length))
        if len(rows) == 0:
            return result
        pairs = self.network.streets[["u", "v"]].to_numpy()[rows]
        graph = ig.Graph(n=self.network.n_nodes, edges=pairs)
        cost = self.length[rows] * self.effort[rows]
        weights = np.maximum(cost, 0.01).tolist()
        far = graph.edge_betweenness(directed=False, cutoff=far_m, weights=weights)
        near = graph.edge_betweenness(directed=False, cutoff=near_m, weights=weights)
        result[rows] = np.array(far) - np.array(near)
        result[~self.quiet] = 0
        return result

    def connectors(self, top_share: float = 0.25) -> np.ndarray:
        """Definition A: the busiest quarter of quiet streets for quiet paths, minus dead ends."""
        between = self.quiet_betweenness()
        if not self.quiet.any():
            return self.quiet.copy()
        cut = np.quantile(between[self.quiet], 1 - top_share)
        return self.quiet & ~self.dead_end & (between >= cut) & (between > 0)
