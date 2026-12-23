"""Pack the hexagon rides into site/data.js for the interactive map.

Run: uv run python -m cycling_utopia.map_data
"""

import json

import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer

from cycling_utopia import score
from cycling_utopia.areas import ROOT, get_area
from cycling_utopia.build import PROCESSED
from cycling_utopia.hexes import corners
from cycling_utopia.traffic import LEVELS

PLACES = {
    "woodside": "Woodside",
    "pasadena": "Pasadena",
    "atlanta": "Atlanta",
    "portland": "Portland",
    "san-fernando-valley": "San Fernando Valley",
}
RIDES = sorted(score.RIDE_MIX)


def encode(points: np.ndarray) -> str:
    """Google's polyline format: small, and exact to about a metre."""
    steps = np.diff(
        np.round(points[:, ::-1] * 1e5).astype(int), axis=0, prepend=np.zeros((1, 2), int)
    )
    text = []
    for value in steps.ravel().tolist():
        value = ~(value << 1) if value < 0 else value << 1
        while value >= 0x20:
            text.append(chr((0x20 | value & 0x1F) + 63))
            value >>= 5
        text.append(chr(value + 63))
    return "".join(text)


def place_data(name: str) -> dict:
    area = get_area(name)
    hexes = pd.read_parquet(PROCESSED / f"{name}-hexes.parquet")
    rides = pd.read_parquet(PROCESSED / f"{name}-hex-rides.parquet")
    to_degrees = Transformer.from_crs(area.utm, 4326, always_xy=True)
    groups = dict(tuple(rides.sort_values("rank").groupby(["door", "traffic", "ride_m"])))
    cells = []
    for row in hexes.itertuples():
        ring = np.column_stack(to_degrees.transform(*corners(row.x, row.y).T))
        cell = {"ring": ring.round(5).tolist(), "rides": None}
        if row.door >= 0:
            cell["rides"] = {}
            for level in LEVELS:
                cell["rides"][level] = []
                for ride_m in RIDES:
                    group = groups.get((row.door, level, ride_m))
                    packed = []
                    for ride in group.itertuples() if group is not None else []:
                        one = {
                            "parts": [round(getattr(ride, k), 4) for k in score.WEIGHTS],
                            "bad": round(ride.miserable_share, 4),
                            "km": round(ride.ride_km, 1),
                            "climb": round(ride.climb_per_km * ride.ride_km),
                            "stops": round(ride.stops_per_km * ride.ride_km),
                        }
                        if level == "middle":
                            xy = shapely.get_coordinates(shapely.from_wkb(ride.line))
                            one["line"] = encode(np.column_stack(to_degrees.transform(*xy.T)))
                        packed.append(one)
                    cell["rides"][level].append(packed)
        cells.append(cell)
    return {"id": name, "name": PLACES[name], "center": [area.lon, area.lat], "cells": cells}


def main() -> None:
    data = {
        "weights": score.WEIGHTS,
        "longShare": score.RIDE_MIX[max(RIDES)],
        "floor": score.FLOOR,
        "worth": score.WORTH_RIDING,
        "variety": score.VARIETY,
        "allowed": score.MISERY_ALLOWED,
        "places": [place_data(name) for name in PLACES],
    }
    path = ROOT / "site/data.js"
    path.write_text("window.CYCLING = " + json.dumps(data, separators=(",", ":")) + ";\n")
    print(f"{path.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
