"""Sort roads by how they feel to ride, and find quiet connectors (definition A in the plan).

Definition A: a quiet road that lies on many quiet paths and isn't on a dead-end branch.
Definition B, what one front door offers, became the whole rides in rides.py.
"""

from dataclasses import dataclass

import igraph as ig
import numpy as np

from cycling_utopia.network import Network, Router, dead_ends, make_arcs


@dataclass(frozen=True)
class RideRules:
    """What a rider accepts. docs/scoring-spec.md explains the defaults."""

    quiet_max: float = 2_000  # cars per day
    # Cars per day that feel no worse than an empty road: in general, and on streets in town that
    # are bigger than residential, which tend to have a center line.
    easy_max: float = 5_000
    easy_max_town: float = 1_500
    busy_ratio: float = 4  # a road is busy above this many times quiet_max
    busy_effort: float = 5  # effort of a busy km, in quiet km
    bike_space_factor: float = 0.5  # traffic felt from a bike lane or shoulder
    # Above this speed, traffic feels like (speed / calm_mph) ** power times as much.
    calm_mph: float = 35
    speed_power: float = 4
    speed_power_bike_space: float = 2
    busy_budget_m: float = 805  # riding along busy roads, whole ride
    crossing_m: float = 100  # effort of crossing a road that is only just busy
    crossing_max_m: float = 500
    min_branch_m: float = 5_000


class RidingNetwork:
    """A network with its roads sorted into quiet, moderate, busy and unusable for one traffic estimate."""

    def __init__(self, network: Network, cars_per_day: np.ndarray, rules: RideRules = RideRules()):
        self.network, self.rules = network, rules
        s = network.streets
        rideable = (s["paved"] & s["public"] & s["bike_ok"]).to_numpy(bool)
        self.length = s["length"].to_numpy(float)
        felt = cars_per_day * np.where(s["bike_space"], rules.bike_space_factor, 1.0)
        self.busy_min = busy_min = rules.quiet_max * rules.busy_ratio
        self.quiet = rideable & (felt <= rules.quiet_max)
        self.busy = rideable & (felt > busy_min)
        self.usable = rideable & ~self.busy  # quiet or moderate
        # Effort per metre: 1 up to the easy limit, then rising with the log of traffic until busy.
        # Fast traffic counts for more here, but only the number of cars makes a road busy.
        small = s["highway"].isin(["residential", "living_street", "cycleway"])
        bigger_in_town = (s["urban"].astype(bool) & ~small).to_numpy()
        easy = np.where(bigger_in_town, rules.easy_max_town, rules.easy_max)
        easy = np.minimum(easy, 0.99 * busy_min)
        power = np.where(s["bike_space"], rules.speed_power_bike_space, rules.speed_power)
        fast = np.maximum(s["car_mph"].to_numpy(float) / rules.calm_mph, 1) ** power
        share = np.log(np.maximum(felt * fast, 1) / easy) / np.log(busy_min / easy)
        self.effort = 1 + (rules.busy_effort - 1) * np.clip(share, 0, 1)
        self.dead_end = dead_ends(network, rideable, rules.min_branch_m)

        self.arcs = make_arcs(network, rideable)
        # The traffic to cross at each junction. A bike lane doesn't help anyone cross, and roads
        # closed to bikes still need crossing.
        cars = np.where(s["car_ok"], cars_per_day, 0.0)
        self.busiest_at = np.zeros(network.n_nodes)
        for end in ("u", "v"):
            np.maximum.at(self.busiest_at, s[end].to_numpy(), cars)

    def quiet_betweenness(
        self,
        near_m: float = 2_000,
        far_m: float = 15_000,
        within: np.ndarray | None = None,
        sources: np.ndarray | None = None,
    ) -> np.ndarray:
        """How many quiet paths between points near_m to far_m apart use each quiet street.

        Paths may use moderate and busy roads at their higher effort, so only short links pay.
        On large networks, `within` limits it to some streets and `sources` to some starting nodes.
        """
        rideable = self.usable | self.busy
        rows = np.flatnonzero(rideable if within is None else rideable & within)
        result = np.zeros(len(self.length))
        if len(rows) == 0:
            return result
        if sources is not None:
            chosen = np.zeros(len(self.length), bool)
            chosen[rows] = True
            arcs = make_arcs(self.network, chosen, obey_oneway=False)
            cost = (self.length * self.effort)[arcs.street]
            router = Router(self.network.n_nodes, arcs, cost)
            for source in sources:
                tree = router.tree(source, limit=far_m)
                used, paths = tree.carried(np.isfinite(tree.cost) & (tree.cost > near_m))
                np.add.at(result, arcs.street[used], paths)
            result[~self.quiet] = 0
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
