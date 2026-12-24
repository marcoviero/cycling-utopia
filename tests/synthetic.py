"""Four small made-up places whose right order is known in advance."""

from itertools import pairwise

import numpy as np
import pandas as pd

from cycling_utopia.network import Network

SIZE_M = 12_000


class Builder:
    def __init__(self):
        self.ids, self.points, self.people, self.streets = {}, [], [], []

    def node(self, x, y, people=0):
        key = (round(x), round(y))
        if key not in self.ids:
            self.ids[key] = len(self.points)
            self.points.append((float(x), float(y)))
            self.people.append(people)
        return self.ids[key]

    def street(self, u, v, highway="residential", **tags):
        length = float(np.hypot(*np.subtract(self.points[u], self.points[v])))
        self.streets.append({"u": u, "v": v, "length": length, "highway": highway, **tags})

    def line(self, points, highway="residential", **tags):
        ids = [self.node(*p) for p in points]
        for u, v in pairwise(ids):
            if u != v:
                self.street(u, v, highway, **tags)

    def build(self):
        nodes = pd.DataFrame(self.points, columns=["x", "y"])
        nodes["population"] = self.people
        nodes["z"] = 0.0
        nodes["weather"] = 1.0
        nodes["signal"] = nodes["all_way_stop"] = False
        # The same dull, flat, sunny land everywhere, so only the streets differ.
        flat = {
            "rise": 0.0,
            "fall": 0.0,
            "canopy": 0.2,
            "natural": 0.0,
            "paved_land": 0.0,
            "hard_land": 0.0,
            "rideable_days": 300.0,
        }
        plain = {"stop_u": False, "stop_v": False, "is_road": True}
        return Network(nodes, pd.DataFrame(self.streets).assign(**flat, **plain))


def lattice(b, x0, y0, x1, y1, step, highway=lambda axis, position: "residential", **tags):
    xs, ys = np.arange(x0, x1 + 1, step), np.arange(y0, y1 + 1, step)
    for x in xs:
        b.line([(x, y) for y in ys], highway("x", x), **tags)
    for y in ys:
        b.line([(x, y) for x in xs], highway("y", y), **tags)


def quiet_mesh(step=200, arterial_every=2_400):
    """Quiet streets run on across the arterials instead of stopping at them."""
    b = Builder()
    lattice(b, 0, 0, SIZE_M, SIZE_M, step,
            lambda axis, p: "primary" if p % arterial_every == 0 else "residential")  # fmt: skip
    return b.build()


def arterial_grid(block=800, step=200):
    """Arterials every half mile. Side streets are offset, so none lines up across one."""
    b = Builder()
    n = SIZE_M // block
    inner = np.arange(step, block, step)
    on_line = {("x", i): {0, SIZE_M} for i in range(n + 1)}
    on_line |= {("y", i): {0, SIZE_M} for i in range(n + 1)}
    for i in range(n):
        for j in range(n):
            x0, y0 = i * block, j * block
            shift = 100 * ((i + j) % 2)  # neighbouring blocks differ by 100 m
            xs, ys = x0 + inner - shift, y0 + inner - shift
            for x in xs:
                b.line([(x, y) for y in [y0, *ys, y0 + block]])
                on_line["y", j].add(int(x)), on_line["y", j + 1].add(int(x))
            for y in ys:
                b.line([(x, y) for x in [x0, *xs, x0 + block]])
                on_line["x", i].add(int(y)), on_line["x", i + 1].add(int(y))
    for (axis, i), stops in on_line.items():
        stops |= {k * block for k in range(n + 1)}
        fixed = i * block
        b.line([(fixed, s) if axis == "x" else (s, fixed) for s in sorted(stops)], "primary")
    return b.build()


def cul_de_sacs(block=1_200, step=200):
    """Each block is a tree of quiet streets with a single exit onto an arterial."""
    b = Builder()
    n = SIZE_M // block
    for k in range(n + 1):
        stops = sorted({i * block for i in range(n + 1)} | {i * block + step for i in range(n)})
        b.line([(k * block, s) for s in range(0, SIZE_M + 1, block)], "primary")
        b.line([(s, k * block) for s in stops], "primary")
    for i in range(n):
        for j in range(n):
            x0, y0 = i * block, j * block
            trunk_x = x0 + step
            rungs = np.arange(y0 + step, y0 + block, step)
            b.line([(trunk_x, y) for y in [y0, *rungs]])
            for y in rungs:
                b.line([(x, y) for x in np.arange(trunk_x, x0 + block, step)])
    return b.build()


def towns_on_one_road(road_class="unclassified", people_per_node=60):
    """Four quiet towns, 6 km apart, joined only by a road OSM labels as minor."""
    b = Builder()
    town, gap, step = 1_600, 6_000, 200
    for k in range(4):
        x0 = k * (town + gap)
        lattice(b, x0, 0, x0 + town, town, step, urban=False)
        if k:
            b.line([(x0 - gap, 800), (x0 - gap / 2, 800), (x0, 800)], road_class, urban=False)
    network = b.build()
    in_town = network.nodes["x"] % (town + gap) <= town
    network.nodes["population"] = np.where(in_town, people_per_node, 0)
    return network


def central_door(network, x=SIZE_M / 2 + 300, y=SIZE_M / 2 + 300):
    """The quiet-street node nearest a point, so no door sits on an arterial."""
    s = network.streets
    busy = set(s.loc[s["highway"] == "primary", ["u", "v"]].to_numpy().ravel())
    distance = np.hypot(network.nodes["x"] - x, network.nodes["y"] - y)
    return int(distance.drop(index=list(busy)).idxmin())
