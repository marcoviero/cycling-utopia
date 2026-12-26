"""Read every road in a state's OpenStreetMap extract into one Network.

Does the same job as osm.py, which handles one area at a time, but keeps points in flat arrays
because a state has tens of millions of them.

Run: uv run python -m cycling_utopia.state_roads california
"""

import sys
import time
from array import array

import numpy as np
import osmium
import pandas as pd
import shapely
from pyproj import Transformer

from cycling_utopia.areas import INTERIM, RAW
from cycling_utopia.country import REGIONS, UNITED_STATES, Country
from cycling_utopia.network import Network
from cycling_utopia.osm import KEPT_TAGS, PATHS, ROADS, interpret

PROJECTION = {name: region.projection for name, region in REGIONS.items()}
NEAR_JUNCTION_M = 60  # signals tagged this close to a junction belong to it


def read(path) -> tuple[pd.DataFrame, dict, dict[int, str]]:
    """Way tags, all their points in order, and signal and stop nodes."""
    wanted = ROADS | {f"{r}_link" for r in ROADS} | PATHS
    ref, lon, lat, count = array("q"), array("d"), array("d"), array("q")
    controls, tags = {}, []
    source = osmium.FileProcessor(str(path)).with_locations()
    for item in source.with_filter(osmium.filter.KeyFilter("highway")):
        kind = item.tags.get("highway")
        if item.is_node():
            if kind in ("traffic_signals", "stop"):
                controls[item.id] = kind
        elif item.is_way() and kind in wanted:
            points = [(n.ref, n.lon, n.lat) for n in item.nodes if n.location.valid()]
            if len(points) < 2:
                continue
            for r, x, y in points:
                ref.append(r)
                lon.append(x)
                lat.append(y)
            count.append(len(points))
            tags.append((item.id, *(item.tags.get(k) for k in KEPT_TAGS)))
    ways = pd.DataFrame(tags, columns=["way", *KEPT_TAGS])
    points = {"ref": np.array(ref), "lon": np.array(lon), "lat": np.array(lat)}
    return ways, points | {"count": np.array(count)}, controls


def split(
    ways: pd.DataFrame,
    points: dict,
    controls: dict[int, str],
    crs: int,
    country: Country = UNITED_STATES,
) -> Network:
    """Cut ways at every shared node, so that each street runs between two junctions."""
    tags = interpret(ways, country)
    kept = np.zeros(len(ways), bool)
    kept[tags.index] = True
    way = np.repeat(np.arange(len(ways)), points["count"])
    position = np.arange(len(way)) - np.repeat(
        np.cumsum(points["count"]) - points["count"], points["count"]
    )
    flipped = np.zeros(len(ways), bool)
    flipped[tags.index] = tags["backward"]
    order = np.lexsort((np.where(flipped[way], -position, position), way))
    order = order[kept[way[order]]]
    way, ref = way[order], points["ref"][order]
    to_metres = Transformer.from_crs(4326, crs, always_xy=True)
    xy = np.column_stack(to_metres.transform(points["lon"][order], points["lat"][order]))

    ids, index, uses = np.unique(ref, return_inverse=True, return_counts=True)
    first = np.r_[True, way[1:] != way[:-1]]
    last = np.r_[first[1:], True]
    cut = first | last | (uses[index] > 1)
    # A street starts at every cut that isn't its way's last point, and ends at the next cut.
    cuts = np.flatnonzero(cut)
    starts_here = ~last[cuts]
    a, b = cuts[starts_here], cuts[np.flatnonzero(starts_here) + 1]
    is_node = np.zeros(len(ids), bool)
    is_node[index[cuts]] = True
    number = np.cumsum(is_node) - 1
    u, v = number[index[a]], number[index[b]]
    node_xy = np.zeros((is_node.sum(), 2))
    node_xy[number[index[cuts]]] = xy[cuts]

    size = b - a + 1
    street = np.repeat(np.arange(len(a)), size)
    at = np.arange(size.sum()) - np.repeat(np.cumsum(size) - size, size) + a[street]
    lines = shapely.linestrings(xy[at], indices=street)

    streets = pd.DataFrame({"row": way[a], "u": u, "v": v, "stop_u": False, "stop_v": False})
    signal, all_way = np.zeros(len(node_xy), bool), np.zeros(len(node_xy), bool)
    control_ids = np.array(list(controls), dtype=np.int64)
    is_signal = np.array([kind == "traffic_signals" for kind in controls.values()], dtype=bool)
    where = np.searchsorted(ids, control_ids)
    found = ids[np.minimum(where, len(ids) - 1)] == control_ids
    kind = np.zeros(len(ids), dtype=np.int8)  # 1 signal, 2 stop sign
    kind[where[found]] = np.where(is_signal[found], 1, 2)
    signal[number[(kind == 1) & is_node]] = True
    all_way[number[(kind == 2) & is_node]] = True
    # Signs and signals just short of a junction belong to it. A stop sign there faces riders
    # heading for that end.
    inner = np.flatnonzero((kind[index] > 0) & ~cut)
    k = np.searchsorted(a, inner, side="right") - 1
    to_u = np.hypot(*(xy[inner] - xy[a[k]]).T)
    to_v = np.hypot(*(xy[inner] - xy[b[k]]).T)
    stop, near_u = kind[index[inner]] == 2, to_u <= to_v
    stop_u, stop_v = np.zeros(len(a), bool), np.zeros(len(a), bool)
    stop_u[k[stop & near_u]] = True
    stop_v[k[stop & ~near_u]] = True
    streets["stop_u"], streets["stop_v"] = stop_u, stop_v
    close = ~stop & (np.minimum(to_u, to_v) <= NEAR_JUNCTION_M)
    signal[u[k[close & near_u]]] = True
    signal[v[k[close & ~near_u]]] = True

    streets = streets.join(tags, on="row").drop(columns=["row", "backward"])
    streets["geometry"] = lines
    streets["length"] = shapely.length(lines)
    nodes = pd.DataFrame(node_xy, columns=["x", "y"])
    nodes["signal"], nodes["all_way_stop"] = signal, all_way
    return Network(nodes, streets)


def main(state: str) -> None:
    folder = INTERIM / state
    folder.mkdir(parents=True, exist_ok=True)
    start = time.time()
    raw = read(RAW / f"osm-{state}" / f"{state}-latest.osm.pbf")
    print(f"read {len(raw[0]):,} ways, {time.time() - start:.0f} s", flush=True)
    network = split(*raw, PROJECTION[state], REGIONS[state].country)
    network.nodes.to_parquet(folder / "nodes.parquet")
    saved = network.streets.assign(geometry=shapely.to_wkb(network.streets["geometry"]))
    saved.to_parquet(folder / "streets.parquet")
    print(f"{len(saved):,} streets, {network.n_nodes:,} nodes, {time.time() - start:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1])
