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
    "car_mph": 25.0,  # how fast cars really go
    "oneway": False,
    "paved": True,  # False only when known to be unpaved
    "public": True,
    "bike_ok": True,
    "car_ok": True,
    "bike_space": False,  # a tagged bike lane, track or shoulder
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
        """Sum per-arc values along the path to every node (inf where unreachable).

        arc_values may have several columns, which are summed separately.
        """
        reached = np.flatnonzero(np.isfinite(self.cost))
        place = np.zeros(len(self.cost), dtype=int)
        place[reached] = np.arange(len(reached))
        arc, here = self.arc[reached], np.arange(len(reached))
        has_parent = arc >= 0
        total = arc_values[arc].astype(float)
        total[~has_parent] = 0
        ancestor = np.where(has_parent, place[np.maximum(self.parent[reached], 0)], here)
        # Pointer doubling: each pass doubles how far up the tree a node has summed.
        while (ancestor != ancestor[ancestor]).any():
            total = total + total[ancestor]
            ancestor = ancestor[ancestor]
        result = np.full((len(self.cost), *arc_values.shape[1:]), np.inf)
        result[reached] = total
        return result

    def carried(self, load: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Send each node's load back to the source. Returns the arcs used and the load on each."""
        load = load.astype(float)
        if not (self.arc >= 0).any():
            return np.zeros(0, dtype=int), np.zeros(0)
        hops = self.total(np.ones(self.arc.max() + 1))
        reached = np.flatnonzero(self.arc >= 0)
        reached = reached[np.argsort(-hops[reached], kind="stable")]
        # One layer of the tree at a time, farthest first.
        for layer in np.split(reached, np.flatnonzero(np.diff(hops[reached])) + 1):
            np.add.at(load, self.parent[layer], load[layer])
        return self.arc[reached], load[reached]


class Router:
    """Shortest paths over fixed arc costs. Setting up is the slow part, so reuse it."""

    def __init__(self, n_nodes: int, arcs: Arcs, cost: np.ndarray, keep: np.ndarray | None = None):
        cost = np.maximum(cost, MIN_COST)
        self.n_nodes = n_nodes
        # Keep the cheapest of parallel arcs, because a sparse matrix would add them up.
        key = arcs.tail.astype(np.int64) * n_nodes + arcs.head
        order = np.lexsort((cost, key))
        if keep is not None:  # leave out arcs that no route can need
            order = order[keep[order]]
        self.keys, first = np.unique(key[order], return_index=True)
        self.best = best = order[first]
        self.graph = csr_array(
            (cost[best], (arcs.tail[best], arcs.head[best])), shape=(n_nodes, n_nodes)
        )

    def tree(self, source: int, limit: float = np.inf) -> Tree:
        distance, parent = dijkstra(
            self.graph, indices=source, return_predecessors=True, limit=limit
        )
        arc = np.full(self.n_nodes, -1)
        reached = np.flatnonzero(parent >= 0)
        wanted = parent[reached].astype(np.int64) * self.n_nodes + reached
        arc[reached] = self.best[np.searchsorted(self.keys, wanted)]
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
    ends = block[pairs[bridges]].reshape(-1, 2)
    forest = ig.Graph(n=n_blocks, edges=ends)

    # Root each tree at its block with most road, so branches hang away from the main network.
    # Tying all the roots to one extra block lets a single pass cover every tree.
    trees = np.array(forest.connected_components().membership)
    by_road = np.lexsort((-road, trees))
    roots = by_road[np.unique(trees[by_road], return_index=True)[1]]
    top = n_blocks
    forest.add_vertices(1)
    forest.add_edges([(top, int(r)) for r in roots])
    order, _, parents = forest.bfs(top)
    parents = np.array(parents)
    # The bridge above each block: the one whose other end is the block's parent.
    entry = np.full(n_blocks, -1)
    for side, other in ((0, 1), (1, 0)):
        child = parents[ends[:, side]] == ends[:, other]
        entry[ends[child, side]] = np.flatnonzero(child)

    below = np.append(road, 0.0)
    below[:n_blocks] += np.where(entry >= 0, length[bridges[entry]] if len(bridges) else 0, 0)
    for b in reversed(order[1:]):
        below[parents[b]] += below[b]
    dead_block = (entry >= 0) & (below[:n_blocks] < min_branch_m)
    dead_bridge = np.zeros(len(bridges), dtype=bool)
    dead_bridge[entry[dead_block]] = True
    dead = dead_block[block[pairs[:, 0]]] & ~is_bridge
    dead[bridges] = dead_bridge
    result[rows] = dead
    return result
