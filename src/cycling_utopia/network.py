"""A road network as plain arrays, plus the shortest-path helpers the model needs."""

from dataclasses import dataclass

import igraph as ig
import numpy as np
import pandas as pd
from scipy.sparse import csr_array
from scipy.sparse.csgraph import dijkstra

# scipy reads a zero weight as "no edge", so no street may cost less than this.
MIN_COST = 0.01

STREET_DEFAULTS = {
    "highway": "residential",
    "urban": True,
    "lanes": np.nan,
    "speed_mph": np.nan,
    "oneway": False,
    "paved": True,  # False only when known to be unpaved
    "public": True,
    "bike_ok": True,
    "car_ok": True,
}


@dataclass
class Network:
    """Streets between intersections.

    nodes: columns x, y in metres, and optionally population.
    streets: columns u, v (node positions) and length in metres, plus STREET_DEFAULTS.
        One row per physical street, including two-way ones.
    """

    nodes: pd.DataFrame
    streets: pd.DataFrame

    def __post_init__(self):
        self.nodes = self.nodes.reset_index(drop=True)
        self.streets = self.streets.reset_index(drop=True)
        for column, default in STREET_DEFAULTS.items():
            if column not in self.streets:
                self.streets[column] = default

    @property
    def n_nodes(self) -> int:
        return len(self.nodes)


@dataclass
class Arcs:
    """Directed arcs: each two-way street appears once in each direction."""

    tail: np.ndarray
    head: np.ndarray
    street: np.ndarray

    def reversed(self) -> Arcs:
        return Arcs(self.head, self.tail, self.street)


def make_arcs(network: Network, usable: np.ndarray, obey_oneway: bool = True) -> Arcs:
    """Arcs for the streets where `usable` is true."""
    s = network.streets
    forward = np.flatnonzero(usable)
    two_way = usable & ~s["oneway"].to_numpy(bool) if obey_oneway else usable
    backward = np.flatnonzero(two_way)
    u, v = s["u"].to_numpy(), s["v"].to_numpy()
    return Arcs(
        tail=np.concatenate([u[forward], v[backward]]),
        head=np.concatenate([v[forward], u[backward]]),
        street=np.concatenate([forward, backward]),
    )


@dataclass
class Tree:
    """Shortest paths from one node. `arc` is the arc that enters each node, or -1."""

    cost: np.ndarray
    parent: np.ndarray
    arc: np.ndarray

    def total(self, arc_values: np.ndarray) -> np.ndarray:
        """Sum a per-arc value along the path to every node (inf where unreachable)."""
        has_parent = self.arc >= 0
        total = np.where(has_parent, arc_values[self.arc], 0.0)
        ancestor = np.where(has_parent, self.parent, np.arange(len(self.arc)))
        # Pointer doubling: each pass doubles how far up the tree a node has summed.
        while (ancestor != ancestor[ancestor]).any():
            total = total + total[ancestor]
            ancestor = ancestor[ancestor]
        return np.where(np.isfinite(self.cost), total, np.inf)


def shortest_tree(
    n_nodes: int, arcs: Arcs, cost: np.ndarray, source: int, limit: float = np.inf
) -> Tree:
    cost = np.maximum(cost, MIN_COST)
    # Keep the cheapest of parallel arcs, because a sparse matrix would add them up.
    key = arcs.tail.astype(np.int64) * n_nodes + arcs.head
    order = np.lexsort((cost, key))
    keys, first = np.unique(key[order], return_index=True)
    best = order[first]
    graph = csr_array((cost[best], (arcs.tail[best], arcs.head[best])), shape=(n_nodes, n_nodes))
    distance, parent = dijkstra(graph, indices=source, return_predecessors=True, limit=limit)
    arc = np.full(n_nodes, -1)
    reached = np.flatnonzero(parent >= 0)
    wanted = parent[reached].astype(np.int64) * n_nodes + reached
    arc[reached] = best[np.searchsorted(keys, wanted)]
    return Tree(distance, parent, arc)


def dead_ends(network: Network, usable: np.ndarray, min_branch_m: float = 5_000) -> np.ndarray:
    """Streets on a branch joined to the rest by one street, with little road in it.

    This catches cul-de-sacs, and also subdivisions with internal loops but one exit.
    """
    rows = np.flatnonzero(usable)
    s = network.streets
    result = np.zeros(len(s), dtype=bool)
    if len(rows) == 0:
        return result
    length = s["length"].to_numpy(float)[rows]
    pairs = s[["u", "v"]].to_numpy()[rows]
    graph = ig.Graph(n=network.n_nodes, edges=pairs)
    bridges = np.array(graph.bridges(), dtype=int)
    is_bridge = np.zeros(len(rows), dtype=bool)
    is_bridge[bridges] = True

    # Collapse everything between bridges into blocks. Blocks and bridges form a forest.
    rest = ig.Graph(n=network.n_nodes, edges=pairs[~is_bridge])
    block = np.array(rest.connected_components().membership)
    n_blocks = block.max() + 1
    road = np.bincount(block[pairs[~is_bridge, 0]], length[~is_bridge], minlength=n_blocks)
    forest = ig.Graph(n=n_blocks, edges=block[pairs[bridges]] if len(bridges) else [])

    dead_block = np.zeros(n_blocks, dtype=bool)
    dead_bridge = np.zeros(len(bridges), dtype=bool)
    for component in forest.connected_components():
        # Root at the block with most road, so branches hang away from the main network.
        root = max(component, key=lambda b: road[b])
        order, _, parents = forest.bfs(root)
        below = road.copy()
        entry = {}
        for b in reversed(order[1:]):
            entry[b] = forest.get_eid(b, parents[b])
            below[b] += length[bridges[entry[b]]]
            below[parents[b]] += below[b]
        for b in order[1:]:
            if below[b] < min_branch_m:
                dead_block[b] = True
                dead_bridge[entry[b]] = True
    dead = dead_block[block[pairs[:, 0]]] & ~is_bridge
    dead[bridges] = dead_bridge
    result[rows] = dead
    return result
