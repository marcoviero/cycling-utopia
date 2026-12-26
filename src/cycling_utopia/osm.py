"""Read one area's roads out of an OpenStreetMap extract into a Network."""

from itertools import pairwise

import numpy as np
import osmium
import pandas as pd
import shapely
from pyproj import Transformer

from cycling_utopia.areas import INTERIM, NETWORK_RADIUS_M, Area
from cycling_utopia.country import UNITED_STATES, Country
from cycling_utopia.download import osm_path
from cycling_utopia.network import Network

ROADS = {
    "motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential",
    "living_street", "service",
}  # fmt: skip
PATHS = {"cycleway", "track", "path"}
UNPAVED = {
    "unpaved", "gravel", "fine_gravel", "compacted", "dirt", "earth", "ground", "grass", "sand",
    "mud", "pebblestone", "woodchips", "rock", "grass_paver",
}  # fmt: skip
SKIPPED_SERVICE = {"driveway", "parking_aisle", "drive-through", "emergency_access"}
BIKES_ALLOWED = {"yes", "designated", "permissive"}
KEPT_TAGS = (
    "highway", "surface", "access", "vehicle", "motor_vehicle", "bicycle", "oneway",
    "oneway:bicycle", "junction", "service", "lanes", "maxspeed", "bridge", "tunnel", "name", "area",
    "cycleway", "cycleway:both", "cycleway:right", "cycleway:left", "shoulder",
)  # fmt: skip


def read_ways(area: Area) -> tuple[pd.DataFrame, dict[int, str]]:
    """Ways that touch the area, with their node ids and positions, and signal and stop nodes."""
    west, south, east, north = area.bbox()
    wanted = ROADS | {f"{r}_link" for r in ROADS} | PATHS
    controls, ways = {}, []
    source = osmium.FileProcessor(str(osm_path(area))).with_locations()
    for item in source.with_filter(osmium.filter.KeyFilter("highway")):
        kind = item.tags.get("highway")
        if item.is_node():
            if kind in ("traffic_signals", "stop"):
                x, y = item.location.lon, item.location.lat
                if west < x < east and south < y < north:
                    controls[item.id] = kind
        elif item.is_way() and kind in wanted:
            points = [(n.ref, n.lon, n.lat) for n in item.nodes if n.location.valid()]
            if len(points) < 2:
                continue
            if not any(
                west < x < east and south < y < north for _, x, y in points[:: len(points) - 1]
            ):
                continue
            tags = {k: item.tags.get(k) for k in KEPT_TAGS}
            ways.append({"way": item.id, "points": points, **tags})
    return pd.DataFrame(ways), controls


def first_number(text: pd.Series) -> pd.Series:
    return pd.to_numeric(text.str.extract(r"(\d+(?:\.\d+)?)", expand=False))


def interpret(ways: pd.DataFrame, country: Country = UNITED_STATES) -> pd.DataFrame:
    """Turn raw tags into what the model needs to know."""
    w = ways
    kind = w["highway"]
    is_path = kind.isin(PATHS)
    allowed = w["bicycle"].isin(BIKES_ALLOWED)
    known_unpaved = w["surface"].isin(UNPAVED)
    # Cycleways are normally paved. Tracks and paths normally aren't, so they need a tag.
    needs_tag = kind.isin({"track", "path"})
    private = w["access"].isin(country.no_access) | w["vehicle"].isin({"private", "no"})
    motorway = kind.isin({"motorway", "motorway_link"})
    bike_space = w["shoulder"].isin({"yes", "both", "right"})
    for side in ("cycleway", "cycleway:both", "cycleway:right", "cycleway:left"):
        bike_space |= w[side].isin({"lane", "track", "shoulder"})
    speed = first_number(w["maxspeed"])
    kph = w["maxspeed"].notna() & ~w["maxspeed"].fillna("").str.contains("mph")
    oneway = w["oneway"].isin({"yes", "1", "true", "-1"}) | w["junction"].eq("roundabout")
    oneway |= motorway & ~w["oneway"].eq("no")
    result = pd.DataFrame(
        {
            "way": w["way"],
            "highway": kind.where(~is_path, "cycleway"),
            "name": w["name"],
            "surface_known": w["surface"].notna(),
            "lanes": first_number(w["lanes"]),
            "speed_mph": speed.where(~kph, speed * 0.621),
            "oneway": oneway & ~w["oneway:bicycle"].eq("no"),
            "backward": w["oneway"].eq("-1"),
            "paved": ~known_unpaved & (~needs_tag | w["surface"].notna()),
            "public": ~private | allowed,
            "bike_ok": ~w["bicycle"].isin({"no", "dismount"})
            & (~motorway | allowed)
            & (~kind.eq("path") | allowed),
            "car_ok": ~is_path & ~w["motor_vehicle"].isin(country.no_cars) & ~private,
            # Paths and service roads are links between roads, not roads to ride for their own sake.
            "is_road": ~is_path & ~kind.isin({"service", "service_link"}),
            "bike_space": bike_space,
            "level_line": w["bridge"].fillna("no").ne("no") | w["tunnel"].fillna("no").ne("no"),
        }
    )
    keep = ~w["service"].isin(SKIPPED_SERVICE) & ~w["area"].eq("yes")
    return result[keep]


def split_ways(area: Area, ways: pd.DataFrame, controls: dict[int, str]) -> Network:
    """Cut ways at every shared node, so that each street runs between two junctions."""
    tags = interpret(ways)
    points = ways.loc[tags.index, "points"]
    uses = pd.Series([ref for line in points for ref, _, _ in line]).value_counts()
    shared = set(uses.index[uses > 1])
    to_metres = Transformer.from_crs(4326, area.utm, always_xy=True)
    centre = to_metres.transform(area.lon, area.lat)

    node_id, position, rows, lines = {}, [], [], []
    signals, all_way = set(), set()  # node positions
    for index, backward, line in zip(tags.index, tags["backward"], points, strict=True):
        refs = [p[0] for p in line]
        xy = np.column_stack(to_metres.transform([p[1] for p in line], [p[2] for p in line]))
        if backward:
            refs, xy = refs[::-1], xy[::-1]
        cuts = [0, *(i for i in range(1, len(refs) - 1) if refs[i] in shared), len(refs) - 1]
        for a, b in pairwise(cuts):
            if np.hypot(*(xy[a] - centre)) > NETWORK_RADIUS_M:
                continue
            for end in (a, b):
                if refs[end] not in node_id:
                    node_id[refs[end]] = len(position)
                    position.append(xy[end])
            u, v = node_id[refs[a]], node_id[refs[b]]
            for end, node in ((a, u), (b, v)):
                if kind := controls.get(refs[end]):
                    (signals if kind == "traffic_signals" else all_way).add(node)
            # Signs and signals tagged just short of a junction belong to it. A stop sign there
            # faces riders heading for that end.
            stop_u = stop_v = False
            for k in range(a + 1, b):
                if kind := controls.get(refs[k]):
                    to_u, to_v = np.hypot(*(xy[k] - xy[a])), np.hypot(*(xy[k] - xy[b]))
                    if kind == "stop":
                        stop_u, stop_v = stop_u or to_u <= to_v, stop_v or to_v < to_u
                    elif min(to_u, to_v) <= 60:
                        signals.add(u if to_u <= to_v else v)
            rows.append((index, u, v, stop_u, stop_v))
            lines.append(xy[a : b + 1])

    streets = pd.DataFrame(rows, columns=["row", "u", "v", "stop_u", "stop_v"])
    streets = streets.join(tags, on="row").drop(columns=["row", "backward"])
    streets["geometry"] = [shapely.LineString(line) for line in lines]
    streets["length"] = shapely.length(streets["geometry"].to_numpy())
    nodes = pd.DataFrame(position, columns=["x", "y"])
    nodes["signal"] = nodes.index.isin(signals)
    nodes["all_way_stop"] = nodes.index.isin(all_way)
    return Network(nodes, streets)


def load_network(area: Area) -> Network:
    """The area's network, from the extract the first time and from a saved copy afterwards."""
    folder = INTERIM / area.name
    nodes_file, streets_file = folder / "nodes.parquet", folder / "streets.parquet"
    if not streets_file.exists():
        network = split_ways(area, *read_ways(area))
        folder.mkdir(parents=True, exist_ok=True)
        network.nodes.to_parquet(nodes_file)
        saved = network.streets.assign(geometry=shapely.to_wkb(network.streets["geometry"]))
        saved.to_parquet(streets_file)
    streets = pd.read_parquet(streets_file)
    streets["geometry"] = shapely.from_wkb(streets["geometry"])
    return Network(pd.read_parquet(nodes_file), streets)
