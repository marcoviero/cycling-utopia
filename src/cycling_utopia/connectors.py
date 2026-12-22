"""The two definitions of a quiet connector.

A (road level): a quiet road that lies on many quiet paths and isn't on a dead-end branch.
B (door level): the quiet road that a rider can use on a closed ride from one front door.
"""

from dataclasses import dataclass

import igraph as ig
import numpy as np

from cycling_utopia.network import Network, Router, dead_ends, make_arcs


@dataclass(frozen=True)
class RideRules:
    """What a rider accepts. docs/scoring-spec.md explains the defaults."""

    quiet_max: float = 2_000  # cars per day
    busy_budget_m: float = 805  # riding along busy roads, whole ride
    detour: float = 1.25
    detour_grace_m: float = 500
    crossing_m: float = 100  # riding that one busy crossing is worth
    min_branch_m: float = 5_000


# How much worse than quiet road a busy metre counts when searching for routes. Trying several
# finds both short routes that spend the busy-road budget and longer ones that save it.
BUSY_AVERSION = (1.0, 1.5, 2.5, 5.0, 15.0, 100.0)
BUSY_LINK_COST = 5.0  # definition A only


class RidingNetwork:
    """A network with its roads sorted into quiet, busy and unusable for one traffic estimate."""

    def __init__(self, network: Network, cars_per_day: np.ndarray, rules: RideRules = RideRules()):
        self.network, self.rules = network, rules
        s = network.streets
        rideable = (s["paved"] & s["public"] & s["bike_ok"]).to_numpy(bool)
        self.length = s["length"].to_numpy(float)
        self.quiet = rideable & (cars_per_day <= rules.quiet_max)
        self.busy = rideable & ~self.quiet
        self.dead_end = dead_ends(network, rideable, rules.min_branch_m)

        self.arcs = make_arcs(network, rideable)
        # Any busy road counts as something to cross, even one closed to bikes.
        has_cars = s["car_ok"].to_numpy(bool) & (cars_per_day > rules.quiet_max)
        touches_busy = np.zeros(network.n_nodes, dtype=bool)
        touches_busy[s.loc[has_cars, ["u", "v"]].to_numpy().ravel()] = True
        self.touches_busy = touches_busy

        self._routers: dict = {}  # filled on first use, then shared by every door

    def _prepare(self, back: bool) -> tuple:
        if back not in self._routers:
            arcs = self.arcs.reversed() if back else self.arcs
            length = self.length[arcs.street]
            busy_m = np.where(self.busy[arcs.street], length, 0.0)
            # Charge the crossing on the way out of the junction. The door itself is charged too,
            # which adds the same 100 m to every route from a door on a busy road.
            crossing = self.quiet[arcs.street] & self.touches_busy[arcs.tail]
            effort = length + crossing * self.rules.crossing_m
            routers = [
                Router(self.network.n_nodes, arcs, effort + (aversion - 1) * busy_m)
                for aversion in BUSY_AVERSION
            ]
            self._routers[back] = (length, busy_m, effort, routers)
        return self._routers[back]

    def _labels(self, door: int, back: bool, limit: float) -> tuple[np.ndarray, ...]:
        """Effort, busy metres and length to each node, one row per level of busy aversion.

        Effort is length plus the cost of crossings. With `back`, routes run toward the door.
        """
        length, busy_m, effort, routers = self._prepare(back)
        rows = []
        for aversion, router in zip(BUSY_AVERSION, routers, strict=True):
            tree = router.tree(door, limit + (aversion - 1) * self.rules.busy_budget_m)
            rows.append([tree.total(effort), tree.total(busy_m), tree.total(length)])
        effort_rows, busy_rows, length_rows = np.array(rows).transpose(1, 0, 2)
        return effort_rows, busy_rows, length_rows

    def quiet_reach(self, door: int, ride_lengths_m: tuple[float, ...]) -> dict[float, np.ndarray]:
        """Definition B: for each ride length, which streets count toward quiet reach.

        A street counts if it is quiet, isn't on a dead-end branch, fits on a loop or out-and-back
        within the ride length and busy-road budget, and isn't too much of a detour to get to.
        """
        rules, arcs = self.rules, self.arcs
        longest = max(ride_lengths_m)
        out, out_busy, out_length = self._labels(door, False, longest)
        back, back_busy, _ = self._labels(door, True, longest)

        if "direct" not in self._routers:
            self._routers["direct"] = Router(self.network.n_nodes, arcs, self.length[arcs.street])
        direct = self._routers["direct"].tree(door, longest).cost
        allowed = np.maximum(direct * rules.detour, direct + rules.detour_grace_m)
        quietly = np.where(out_busy <= rules.busy_budget_m, out_length, np.inf).min(axis=0)
        # An unreachable node has inf on both sides, so ask for a finite route as well.
        good_route = np.isfinite(quietly) & (quietly <= allowed)

        candidates = np.flatnonzero(
            self.quiet[arcs.street] & ~self.dead_end[arcs.street] & good_route[arcs.tail]
        )
        tail, head = arcs.tail[candidates], arcs.head[candidates]
        street = arcs.street[candidates]
        best = np.full(len(candidates), np.inf)
        for i in range(len(BUSY_AVERSION)):
            for j in range(len(BUSY_AVERSION)):
                ride = out[i, tail] + self.length[street] + back[j, head]
                fits = out_busy[i, tail] + back_busy[j, head] <= rules.busy_budget_m
                best = np.where(fits, np.minimum(best, ride), best)
        result = {}
        for ride_length in ride_lengths_m:
            counted = np.zeros(len(self.length), dtype=bool)
            counted[street[best <= ride_length]] = True
            result[ride_length] = counted
        return result

    def quiet_betweenness(self, near_m: float = 2_000, far_m: float = 15_000) -> np.ndarray:
        """How many quiet paths between points near_m to far_m apart use each quiet street.

        Paths may use busy roads, but each busy metre counts as BUSY_LINK_COST metres, so only
        short links are worth it.
        """
        rows = np.flatnonzero(self.quiet | self.busy)
        result = np.zeros(len(self.length))
        if len(rows) == 0:
            return result
        pairs = self.network.streets[["u", "v"]].to_numpy()[rows]
        graph = ig.Graph(n=self.network.n_nodes, edges=pairs)
        cost = self.length[rows] * np.where(self.busy[rows], BUSY_LINK_COST, 1.0)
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
