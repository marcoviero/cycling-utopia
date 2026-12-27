"""Fetch the raw data for one area. Files already on disk are kept.

Run: uv run python -m cycling_utopia.download woodside
"""

import hashlib
import json
import re
import ssl
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import certifi
import numpy as np
import pandas as pd
import rasterio
import shapely
from rasterio.merge import merge
from rasterio.warp import transform_bounds

from cycling_utopia.areas import RAW, Area, get_area

GEOFABRIK = "https://download.geofabrik.de/north-america/us/{}-latest.osm.pbf"
DEM = (
    "/vsicurl/https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/"
    "{0}/USGS_13_{0}.tif"
)
MRLC = "https://www.mrlc.gov/geoserver/ows?"
GHSL = (
    "https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_POP_GLOBE_R2023A/"
    "GHS_POP_E2020_GLOBE_R2023A_54009_100/V1-0/tiles/GHS_POP_E2020_GLOBE_R2023A_54009_100_V1_0_{}.zip"
)
HPMS = (
    "https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services/"
    "HPMS_National_2024_FullJoin_FHWA/FeatureServer/0/query?"
)
HPMS_FIELDS = ("OBJECTID", "F_SYSTEM", "FACILITY_TYPE", "AADT", "THROUGH_LANES", "URBAN_ID")
GRIDMET = (
    "http://thredds.northwestknowledge.net:8080/thredds/dodsC/agg_met_{}_1979_CurrentYear_CONUS.nc"
)
# variable name, scale, offset: from each file's own metadata
GRIDMET_VARIABLES = {
    "pr": ("precipitation_amount", 0.1, 0.0),
    "tmmx": ("daily_maximum_temperature", 0.1, 220.0),
    "tmmn": ("daily_minimum_temperature", 0.1, 210.0),
}
GRIDMET_LAT0, GRIDMET_LON0, GRIDMET_STEP = 49.4, -124.76666663333334, 1 / 24
YEARS = (2016, 2025)
LAND_YEAR = 2024


# The population server's issuer is missing from some system certificate stores.
CERTIFICATES = ssl.create_default_context(cafile=certifi.where())


def fetch(url: str, path: Path) -> Path:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + ".part")
        with urlopen(url, timeout=60, context=CERTIFICATES) as response, open(part, "wb") as out:
            while chunk := response.read(1 << 20):
                out.write(chunk)
        part.rename(path)
    return path


def osm_path(area: Area) -> Path:
    return RAW / f"osm-{area.osm}" / f"{area.osm}-latest.osm.pbf"


def roads(area: Area) -> Path:
    path, url = osm_path(area), GEOFABRIK.format(area.osm)
    if not path.exists():
        fetch(url, path)
        want = urlopen(url + ".md5", timeout=60, context=CERTIFICATES).read().split()[0].decode()
        with open(path, "rb") as file:
            if hashlib.file_digest(file, "md5").hexdigest() != want:
                path.rename(path.with_name(path.name + ".bad"))
                raise OSError(f"{path.name} doesn't match its published checksum")
    return path


def open_elevation(name: str):
    """One 1-degree tile, or None where USGS has none, such as open sea."""
    try:
        return rasterio.open(DEM.format(name))
    except rasterio.errors.RasterioIOError as error:
        if "404" not in str(error) and "does not exist" not in str(error):
            raise
        print(f"  no elevation tile {name}")
        return None


def elevation(area: Area) -> Path:
    """Only the window needed, read out of the USGS 1-degree tiles."""
    path = RAW / area.name / "elevation.tif"
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    west, south, east, north = area.bbox()
    names = [
        f"n{lat + 1:02d}w{-lon:03d}"
        for lat in range(int(np.floor(south)), int(np.floor(north)) + 1)
        for lon in range(int(np.floor(west)), int(np.floor(east)) + 1)
    ]
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MULTIRANGE="YES"):
        sources = [tile for name in names if (tile := open_elevation(name))]
        data, transform = merge(sources, bounds=(west, south, east, north))
        profile = sources[0].profile | {
            "height": data.shape[1], "width": data.shape[2], "transform": transform,
            "driver": "GTiff", "compress": "deflate", "predictor": 3,
        }  # fmt: skip
    part = path.with_suffix(".part.tif")
    with rasterio.open(part, "w", **profile) as out:
        out.write(data)
    part.rename(path)
    return path


def land(area: Area, layer: str, name: str) -> Path:
    """One NLCD layer, fetched in quarters because the server times out on large images."""
    path = RAW / area.name / f"{name}.tif"
    if path.exists():
        return path
    box = transform_bounds("EPSG:4326", "EPSG:5070", *area.bbox())
    west, south = (int(np.floor(v / 30) * 30) for v in box[:2])
    east, north = (int(np.ceil(v / 30) * 30) for v in box[2:])
    middle_x = west + (east - west) // 60 * 30
    middle_y = south + (north - south) // 60 * 30

    def quarter(k: int) -> Path:
        x0, x1 = ((west, middle_x), (middle_x, east))[k % 2]
        x1 += 30  # in the east the server leaves the last column blank, so let quarters overlap
        y0, y1 = ((south, middle_y), (middle_y, north))[k // 2]
        query = {
            "service": "WCS", "version": "1.0.0", "request": "GetCoverage", "format": "geotiff",
            "coverage": f"mrlc_{layer}_conus_year_data:{layer}_conus_year_data",
            "crs": "EPSG:5070", "bbox": f"{x0},{y0},{x1},{y1}",
            "width": (x1 - x0) // 30, "height": (y1 - y0) // 30,
            "time": f"{LAND_YEAR}-01-01T00:00:00.000Z",
        }  # fmt: skip
        part = fetch(MRLC + urlencode(query), path.with_name(f"{name}.{k}.tif"))
        try:
            rasterio.open(part).close()
        except rasterio.errors.RasterioIOError:
            part.rename(part.with_suffix(".error.xml"))  # errors arrive as XML with status 200
            raise
        return part

    with ThreadPoolExecutor(4) as pool:
        parts = list(pool.map(quarter, range(4)))
    merge(parts, dst_path=path.with_suffix(".part.tif"), dst_kwds={"driver": "GTiff"})
    path.with_suffix(".part.tif").rename(path)
    for part in parts:
        part.unlink()
    return path


def population(area: Area) -> Path:
    zipped = fetch(GHSL.format(area.ghsl_tile), RAW / "ghsl" / f"{area.ghsl_tile}.zip")
    tif = zipped.with_suffix(".tif")
    if not tif.exists():
        with zipfile.ZipFile(zipped) as archive:
            member = next(n for n in archive.namelist() if n.endswith(".tif"))
            tif.write_bytes(archive.read(member))
    return tif


def weather(area: Area, variable: str) -> Path:
    """Daily values for the area's cells, saved as day x lat x lon in mm or kelvin."""
    path = RAW / area.name / f"gridmet_{variable}.npz"
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    west, south, east, north = area.bbox()
    rows = [round((GRIDMET_LAT0 - lat) / GRIDMET_STEP) for lat in (north, south)]
    cols = [round((lon - GRIDMET_LON0) / GRIDMET_STEP) for lon in (west, east)]
    start = np.datetime64("1979-01-01")
    days = [
        int((np.datetime64(d) - start).astype(int))
        for d in (f"{YEARS[0]}-01-01", f"{YEARS[1]}-12-31")
    ]
    name, scale, offset = GRIDMET_VARIABLES[variable]
    window = "".join(f"[{a}:1:{b}]" for a, b in (days, rows, cols))
    with urlopen(f"{GRIDMET.format(variable)}.ascii?{name}{window}", timeout=60) as response:
        text = response.read().decode()
    # Data lines look like "[12][3], 281, 283, ...": day and row, then one value per column.
    lines = re.findall(r"^\[\d+\]\[\d+\], (.*)$", text, flags=re.MULTILINE)
    raw = np.array([np.fromstring(line, sep=",") for line in lines])
    shape = (days[1] - days[0] + 1, rows[1] - rows[0] + 1, cols[1] - cols[0] + 1)
    raw = raw.reshape(shape)
    values = np.where((raw < 0) | (raw >= 32767), np.nan, raw * scale + offset)
    np.savez_compressed(
        path,
        values=values.astype("float32"),
        lat=GRIDMET_LAT0 - np.arange(rows[0], rows[1] + 1) * GRIDMET_STEP,
        lon=GRIDMET_LON0 + np.arange(cols[0], cols[1] + 1) * GRIDMET_STEP,
    )
    return path


def traffic_counts(area: Area) -> Path:
    """Roads with a daily traffic figure in the national HPMS layer."""
    path = RAW / area.name / "hpms.parquet"
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    base = {
        "where": "AADT > 0", "geometry": ",".join(f"{v:.4f}" for v in area.bbox()),
        "geometryType": "esriGeometryEnvelope", "inSR": 4326, "outSR": 4326,
    }  # fmt: skip

    def ask(**extra):
        url = HPMS + urlencode(base | extra)
        for wait in (5, 15, 45, 90, None):  # the server fails now and then under load
            try:
                with urlopen(url, timeout=90, context=CERTIFICATES) as response:
                    answer = json.load(response)
                if "error" in answer:
                    raise OSError(answer["error"])
                return answer
            except OSError:
                if wait is None:
                    raise
                time.sleep(wait)

    total = ask(returnCountOnly="true", f="json")["count"]
    page = 2_000

    def one_page(start):
        return ask(
            outFields=",".join(HPMS_FIELDS), orderByFields="OBJECTID", resultOffset=start,
            resultRecordCount=page, geometryPrecision=6, f="geojson",
        )["features"]  # fmt: skip

    with ThreadPoolExecutor(4) as pool:
        features = [f for part in pool.map(one_page, range(0, total, page)) for f in part]
    if len(features) != total:
        raise OSError(f"HPMS returned {len(features)} of {total} roads")
    features = [f for f in features if f["geometry"]]
    table = pd.DataFrame([f["properties"] for f in features])
    table["geometry"] = [shapely.to_wkb(shapely.geometry.shape(f["geometry"])) for f in features]
    table.to_parquet(path)
    return path


def download(area: Area, with_roads: bool = True, with_population: bool = True) -> None:
    jobs = [
        (elevation, area),
        (land, area, "NLCD-Tree-Canopy-Native", "canopy"),
        (land, area, "Land-Cover-Native", "land_cover"),
        (traffic_counts, area),
        *((weather, area, variable) for variable in GRIDMET_VARIABLES),
    ]
    if with_population:
        jobs.append((population, area))
    if with_roads:
        jobs.append((roads, area))
    with ThreadPoolExecutor(len(jobs)) as pool:
        futures = [(job, pool.submit(*job)) for job in jobs]
    failures = []
    for (step, _, *rest), future in futures:
        if error := future.exception():
            failures.append(f"{step.__name__} {rest}: {error!r}")
        else:
            path = future.result()
            print(f"{path.stat().st_size / 1e6:8.1f} MB  {path.name}")
    if failures:
        raise SystemExit("Failed:\n" + "\n".join(failures))


if __name__ == "__main__":
    options = [a for a in sys.argv[1:] if a.startswith("--")]
    for place in sys.argv[1:]:
        if not place.startswith("--"):
            download(get_area(place), with_roads="--no-roads" not in options)
