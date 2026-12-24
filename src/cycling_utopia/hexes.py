"""Rides from the middle of every hexagon in an area, for the map.

Run: uv run python -m cycling_utopia.hexes woodside

The model is the frozen one. Only the doors differ: one per hexagon instead of 30 at random.
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from cycling_utopia.areas import CORE_RADIUS_M, Area, get_area
from cycling_utopia.build import PROCESSED, WORKERS, ready_network, residential_junctions
from cycling_utopia.connectors import RidingNetwork
from cycling_utopia.network import Network
from cycling_utopia.rides import Ride, RideFinder
from cycling_utopia.score import RIDE_MIX
from cycling_utopia.traffic import LEVELS

HEX_RADIUS_M = 660  # corner to centre, so each hexagon covers about 1.1 square km
SIMPLIFY_M = 15


def hexagons(x0: float, y0: float) -> pd.DataFrame:
    """Centres of the pointy-topped hexagons that cover the core."""
    wide, tall = np.sqrt(3) * HEX_RADIUS_M, 1.5 * HEX_RADIUS_M
    reach = range(-8, 9)
    rows = [(x0 + (q + r % 2 / 2) * wide, y0 + r * tall) for r in reach for q in reach]
    table = pd.DataFrame(rows, columns=["x", "y"])
    near = np.hypot(table["x"] - x0, table["y"] - y0) <= CORE_RADIUS_M
    return table[near].reset_index(drop=True)


def corners(x: float, y: float) -> np.ndarray:
    angle = np.radians(np.arange(30, 391, 60))
    return np.column_stack([x + HEX_RADIUS_M * np.cos(angle), y + HEX_RADIUS_M * np.sin(angle)])


def connected(tail: np.ndarray, head: np.ndarray, n: int) -> np.ndarray:
    """Which nodes can reach the bulk of the network and get back, one-way streets included."""
    links = coo_matrix((np.ones(len(tail)), (tail, head)), shape=(n, n))
    _, group = connected_components(links, directed=True, connection="strong")
    return group == np.bincount(group).argmax()


def hex_doors(network: Network, table: pd.DataFrame) -> np.ndarray:
    """The connected residential junction nearest each centre, or -1 where there is none."""
    arcs = RidingNetwork(network, network.streets["cars_middle"].to_numpy()).arcs
    options = residential_junctions(network)
    options = options[connected(arcs.tail, arcs.head, network.n_nodes)[options]]
    xy = network.nodes[["x", "y"]].to_numpy()[options]
    doors = []
    for x, y in table[["x", "y"]].to_numpy():
        nearest = int(np.argmin(np.hypot(*(xy - [x, y]).T)))
        inside = shapely.Polygon(corners(x, y)).covers(shapely.Point(xy[nearest]))
        doors.append(int(options[nearest]) if inside else -1)
    return np.array(doors)


def ride_line(ride: Ride, network: Network, finder: RideFinder, lines=None) -> shapely.LineString:
    """A ride drawn on the map. `lines` gives a street's line when the network doesn't hold it."""
    arcs, s = finder.riding.arcs, network.streets
    lines = s["geometry"] if lines is None else lines
    points = []
    for arc in ride.arcs:
        line = shapely.get_coordinates(lines[arcs.street[arc]])
        points.append(line if s["u"][arcs.street[arc]] == arcs.tail[arc] else line[::-1])
    return shapely.LineString(np.vstack(points)).simplify(SIMPLIFY_M)


def search(network: Network, doors: np.ndarray, level: str, ride_m: float) -> pd.DataFrame:
    riding = RidingNetwork(network, network.streets[f"cars_{level}"].to_numpy())
    finder = RideFinder(riding)
    finder.prepare(doors, ride_m)
    rows = []
    for door in doors:
        for rank, ride in enumerate(finder.best_rides(door, ride_m), start=1):
            row = {"door": int(door), "traffic": level, "ride_m": ride_m, "rank": rank}
            row |= {"value": ride.value, **ride.parts, **ride.raw}
            if level == "middle":
                row["line"] = shapely.to_wkb(ride_line(ride, network, finder))
            rows.append(row)
    return pd.DataFrame(rows)


def build(area: Area) -> None:
    network = ready_network(area, {})
    table = hexagons(*network.nodes.attrs["centre"])
    table["door"] = hex_doors(network, table)
    doors = table.loc[table["door"] >= 0, "door"].to_numpy()
    print(f"{area.name}: {len(table)} hexagons, {len(doors)} with a door", flush=True)
    jobs = [
        (part, level, ride_m)
        for ride_m in sorted(RIDE_MIX, reverse=True)
        for level in LEVELS
        for part in np.array_split(doors, 2)
    ]
    with ProcessPoolExecutor(WORKERS, mp_context=get_context("spawn")) as pool:
        tasks = [pool.submit(search, network, *job) for job in jobs]
        rides = pd.concat([task.result() for task in tasks], ignore_index=True)
    to_degrees = Transformer.from_crs(area.utm, 4326, always_xy=True)
    table["lon"], table["lat"] = to_degrees.transform(table["x"], table["y"])
    table.to_parquet(PROCESSED / f"{area.name}-hexes.parquet")
    rides.to_parquet(PROCESSED / f"{area.name}-hex-rides.parquet")


if __name__ == "__main__":
    for place in sys.argv[1:]:
        build(get_area(place))
