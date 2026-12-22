"""Match published traffic figures to OSM streets."""

import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer

from cycling_utopia.areas import RAW, Area
from cycling_utopia.network import Network
from cycling_utopia.traffic import base_class

MAX_ANGLE = 20  # degrees between the two lines
# Side streets run close beside main roads, so small streets need a closer match.
MAX_GAP_M = {"residential": 10, "living_street": 10, "unclassified": 12}
DEFAULT_GAP_M = 20
FREEWAY, LOCAL = 1, 7  # HPMS functional systems
ONE_WAY = 1  # HPMS facility type
# HPMS and City of Los Angeles counts typically differ by this factor (1,848 sites).
TYPICAL_ERROR = 1.6


def directions(lines: np.ndarray, at: np.ndarray) -> np.ndarray:
    """Compass-free direction in degrees (0 to 180) of each line near a distance along it."""
    total = shapely.length(lines)
    a = shapely.line_interpolate_point(lines, np.maximum(at - 10, 0))
    b = shapely.line_interpolate_point(lines, np.minimum(at + 10, total))
    turn = np.arctan2(shapely.get_y(b) - shapely.get_y(a), shapely.get_x(b) - shapely.get_x(a))
    return np.degrees(turn) % 180


def hpms_traffic(network: Network, area: Area) -> np.ndarray:
    """Cars per day in both directions from HPMS, NaN where there is no match.

    Local streets are left out: states fill in made-up defaults for them, such as 2,250 on tens
    of thousands of streets around Atlanta.
    """
    table = pd.read_parquet(RAW / area.name / "hpms.parquet")
    table = table[table["F_SYSTEM"] < LOCAL]
    lines = shapely.from_wkb(table["geometry"].to_numpy())
    to_metres = Transformer.from_crs(4326, area.utm, always_xy=True)
    lines = shapely.transform(lines, lambda p: np.column_stack(to_metres.transform(*p.T)))
    parts, owner = shapely.get_parts(lines, return_index=True)
    # A one-way road's figure covers one direction. Double it, so all figures mean the same.
    both_ways = np.where(table["FACILITY_TYPE"] == ONE_WAY, 2, 1) * table["AADT"]
    cars = both_ways.to_numpy(float)[owner]
    freeway = table["F_SYSTEM"].to_numpy(int)[owner] == FREEWAY

    s = network.streets
    kind = base_class(s["highway"])
    use = np.flatnonzero(s["is_road"] & s["car_ok"] | kind.eq("motorway"))
    geometry = s["geometry"].to_numpy()[use]
    is_motorway = kind.eq("motorway").to_numpy()[use]
    gap = kind.map(MAX_GAP_M).fillna(DEFAULT_GAP_M).to_numpy()[use]
    found = np.full((len(use), 3), np.nan)
    for is_free in (True, False):
        # Freeways only match freeways, so a road beside one doesn't inherit its traffic.
        choice = np.flatnonzero(freeway == is_free)
        mine = np.flatnonzero(is_motorway) if is_free else np.arange(len(use))
        tree = shapely.STRtree(parts[choice])
        for k, share in enumerate((0.25, 0.5, 0.75)):
            at = shapely.length(geometry[mine]) * share
            points = shapely.line_interpolate_point(geometry[mine], at)
            i, j = tree.query(points, predicate="dwithin", distance=gap[mine])
            line = parts[choice][j]
            along = shapely.line_locate_point(line, points[i])
            turn = np.abs(directions(geometry[mine][i], at[i]) - directions(line, along))
            good = np.minimum(turn, 180 - turn) <= MAX_ANGLE
            pairs = pd.DataFrame(
                {"i": i, "j": j, "gap": shapely.distance(points[i], line)}
            )[good].sort_values("gap").drop_duplicates("i")  # fmt: skip
            rows = mine[pairs["i"]]
            empty = np.isnan(found[rows, k])
            found[rows[empty], k] = cars[choice][pairs["j"].to_numpy()[empty]]
    result = np.full(len(s), np.nan)
    enough = np.isfinite(found).sum(axis=1) >= 2
    result[use[enough]] = np.nanmedian(found[enough], axis=1)
    return result


def use_counts(network: Network, both_ways: np.ndarray) -> None:
    """Replace estimates with published figures, then give each side of a divided road half."""
    s = network.streets
    counted = np.isfinite(both_ways)
    for level, factor in (("low", 1 / TYPICAL_ERROR), ("middle", 1), ("high", TYPICAL_ERROR)):
        cars = np.where(counted, both_ways * factor, s[f"cars_{level}"])
        s[f"cars_{level}"] = np.where(s["oneway"], cars / 2, cars)
    s["counted"] = counted
