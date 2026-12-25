"""Official road surfaces from the Forest Service and the Bureau of Land Management.

uv run python -m cycling_utopia.agency_roads oregon     download both for a state
"""

import json
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import shapely
from pyproj import Transformer

from cycling_utopia.areas import INTERIM, RAW
from cycling_utopia.state_roads import PROJECTION

SOURCES = {
    "usfs": (
        "https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_RoadBasic_01/MapServer/0",
        "objectid", "surface_type",
    ),
    "blm": (
        ("https://services1.arcgis.com/KbxwQRRfWyEYLgp4/arcgis/rest/services/"
         "BLM_Natl_GTLF_Public_Motorized_Roads/FeatureServer/3"),
        "OBJECTID", "OBSRVE_SRFCE_TYPE",
    ),
}  # fmt: skip
BATCH, AT_ONCE = 500, 4


def ask(url: str, **parameters) -> dict:
    data = urllib.parse.urlencode({"f": "json", **parameters}).encode()
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url + "/query", data, timeout=90) as answer:
                found = json.load(answer)
            if "error" not in found:
                return found
            problem = found["error"]
        except (OSError, ValueError) as error:
            problem = error
    raise RuntimeError(f"{url} failed {attempt + 1} times: {problem}")


def state_box(state: str) -> str:
    """West, south, east and north of a state's roads, in degrees."""
    nodes = pd.read_parquet(INTERIM / state / "ready-nodes.parquet", columns=["x", "y"])
    box = nodes["x"].min(), nodes["y"].min(), nodes["x"].max(), nodes["y"].max()
    to_degrees = Transformer.from_crs(PROJECTION[state], 4326, always_xy=True)
    return ",".join(f"{v:.4f}" for v in to_degrees.transform_bounds(*box))


def download(state: str, source: str) -> None:
    path = RAW / "surface" / f"{source}-{state}.parquet"
    if path.exists():
        return
    path.parent.mkdir(exist_ok=True)
    url, key, column = SOURCES[source]
    near = {
        "where": "1=1", "geometry": state_box(state), "geometryType": "esriGeometryEnvelope",
        "inSR": 4326, "spatialRel": "esriSpatialRelIntersects",
    }  # fmt: skip
    ids = sorted(ask(url, **near, returnIdsOnly="true")["objectIds"] or [])  # none in some states
    batches = [ids[i : i + BATCH] for i in range(0, len(ids), BATCH)]

    def fetch(batch):
        found = ask(
            url, objectIds=",".join(map(str, batch)), outFields=f"{key},{column}",
            outSR=PROJECTION[state], geometryPrecision=1, returnGeometry="true",
        )["features"]  # fmt: skip
        return [
            (row["attributes"][key], row["attributes"][column], part)
            for row in found
            for part in row.get("geometry", {}).get("paths", [])
            if len(part) > 1
        ]

    with ThreadPoolExecutor(AT_ONCE) as pool:
        rows = [row for batch in pool.map(fetch, batches) for row in batch]
    table = pd.DataFrame(rows, columns=["id", "surface", "geometry"])
    if table["id"].nunique() < 0.98 * len(ids):
        raise RuntimeError(f"{source}: got {table['id'].nunique()} of {len(ids)} roads")
    table["geometry"] = [shapely.LineString([p[:2] for p in g]).wkb for g in table["geometry"]]
    table.to_parquet(path)
    print(f"{source}: {table['id'].nunique():,} of {len(ids):,} roads", flush=True)


if __name__ == "__main__":
    for name in SOURCES:
        download(sys.argv[1], name)
