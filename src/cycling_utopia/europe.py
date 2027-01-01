"""European sources, written in the form of the American ones, so the same code measures both.

Fetch once by hand, into data/raw. The spec's "France and Italy" section says why each was chosen.
  eobs/         daily E-OBS_EU and its heights, from the Copernicus Climate Data Store
  copernicus/   tree cover and imperviousness densities 2021, from WEkEO, and CORINE 2018, from
                the French and Spanish mapping agencies, with its raster's class numbers
  counts/       departments' published traffic counts
  italy/        outlines of regions and communes from ISTAT (CC BY 4.0), and communes-7.json, the
                centers of Liguria's communes, in the form of the French communes files
Elevation is fetched block by block, as in the US.
"""

import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import shapely
from affine import Affine
from pyproj import Transformer
from rasterio.crs import CRS
from rasterio.features import rasterize
from rasterio.fill import fillnodata
from rasterio.io import MemoryFile
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject, transform_bounds
from rasterio.windows import from_bounds
from scipy.ndimage import binary_dilation, distance_transform_edt, uniform_filter
from scipy.spatial import cKDTree

from cycling_utopia.areas import RAW
from cycling_utopia.conditions import good_days

IGN = (
    "https://data.geopf.fr/wms-r?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap"
    "&LAYERS=ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES&STYLES=normal&CRS=EPSG:{}"
    "&BBOX={},{},{},{}&WIDTH={}&HEIGHT={}&FORMAT=image/x-bil;bits=32"
)
TINITALY = (
    "https://tinitaly.pi.ingv.it/TINItaly_1_1/wcs?service=WCS&version=2.0.1&request=GetCoverage"
    "&coverageId=TINItaly_1_1__tinitaly_dem&subset=E({},{})&subset=N({},{})&format=image/tiff"
)
TINITALY_EDGE = (312_500, 3_930_000, 1_320_000, 5_222_500)  # west, south, east, north
SPAIN = (
    "https://servicios.idee.es/wcs-inspire/mdt?service=WCS&version=2.0.1&request=GetCoverage"
    "&coverageId=Elevacion25830_5&subset=x({},{})&subset=y({},{})"
    "&format=application/asc&scalefactor=0.5"
)
SWITZERLAND = (
    "https://data.geo.admin.ch/api/stac/v0.9/collections/ch.swisstopo.swissalti3d/items"
    "?bbox={:.5f},{:.5f},{:.5f},{:.5f}&limit=100"
)
SWISS_TILE = "https://data.geo.admin.ch/ch.swisstopo.swissalti3d/{0}/{0}_2_2056_5728.tif"
SWISS_NAME = re.compile(r"swissalti3d_(\d{4})_(\d{4})-(\d{4})")
# Bare ground at 1 m, thinned to 5 m by the server. Land outside the state comes as zeros.
BADEN_WUERTTEMBERG = (
    "https://owsproxy.lgl-bw.de/owsproxy/wcs/WCS_INSP_BW_Hoehe_Coverage_DGM1?SERVICE=WCS"
    "&VERSION=2.0.1&REQUEST=GetCoverage&COVERAGEID=EL.ElevationGridCoverage&FORMAT=image/tiff"
    "&SUBSET=E({},{})&SUBSET=N({},{})&SCALEFACTOR=0.2"
)
BADEN_EDGE = (388_000, 5_264_000, 611_000, 5_520_000)  # west, south, east, north
RHINELAND = "https://geobasis-rlp.de/data/dgm1/current/tif/{}"
RHINELAND_NAME = re.compile(r"dgm1_32_(\d{3})_(\d{4})_1_rp_(\d{4})\.tif")
GERMAN_GRID, GERMAN_SQUARE_M, GERMAN_AT_ONCE = 25832, 4_000, 6
GERMANY_EDGE = (6.0, 47.5)  # nothing German is west or south of this near France, in degrees
SWISS_GRID, SWISS_TILE_M, SWISS_AT_ONCE = 2056, 1_000, 6
FRENCH_GRID, SPANISH_GRID, ITALIAN_GRID, EUROPEAN_GRID = 2154, 25830, 32632, 3035
PORTUGUESE_GRID = 3763
HEIGHT_STEP_M = 10
LAGOON_M = 5  # a gap whose nearest height is below this is taken for water
IGN_TILE, SPANISH_TILE = 4_000, 1_000  # cells a side in one request
NO_HEIGHT = -9_999.0
SPANISH_TRIES = 4
SPAIN_MARGIN_M = 300  # the outline of its provinces is a simplified one
SPAIN_EDGE = (3.4, 43.5)  # nothing Spanish is east or north of this, in degrees
NEAR_ROADS_M = 60
LOWEST_M = -40  # no street is lower: a quarry near Óbidos goes down to -31
BLENDED_CELLS, SMALL_GAP_CELLS = 2, 5
LAND_STEP_M = 30  # as NLCD
# CORINE classes counted as natural: forest, grassland, moor, scrub, bare land, wetland, water.
CORINE_NATURAL = (*range(23, 35), *range(35, 40), *range(40, 45))
CORINE_CLASSES = 44
CORINE_SEA = 44
SEA_KNOWN_M = 250  # how far out Copernicus's paving density goes
ANDORRA = (1.40, 42.42, 1.79, 42.66)  # west, south, east, north
# Regions built on ESA WorldCover while Copernicus's paving density can't be downloaded. Its limits
# were set on Girona and tested on Liguria and Bologna-Modena (docs/scoring-spec.md, 2027-01-01).
WITHOUT_PAVING_MAP = ("rome", "lisbon")
WORLDCOVER = (
    "/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/"
    "ESA_WorldCover_10m_2021_v200_{}_Map.tif"
)
WORLDCOVER_DEGREES, WORLDCOVER_BUILT = 3, 50  # size of a square; the class "built-up"
BUILT_NATURAL, BUILT_PAVED, BUILT_HARD = 1, 75, 93  # percent of a cell, and of 3 x 3 cells
SEALED_SHARE = 1  # percent of a cell's ground, from which it can't be natural
# The NLCD codes that components.py looks for.
HARD, PAVED, NATURAL, OTHER, UNKNOWN = 24, 23, 71, 82, 250
EOBS = {  # name of the American variable: file, name inside it, and what to add
    "pr": ("precipitation_amount", "rr", 0.0),
    "tmmx": ("maximum_temperature", "tx", 273.15),
    "tmmn": ("minimum_temperature", "tn", 273.15),
    "wind": ("wind_speed", "fg", 0.0),
}
COLDER_PER_M = 0.0065
HEIGHT_BANDS_M = 50


def fetch(url: str) -> bytes:
    """With curl, which knows the certificates that these servers use."""
    command = ["curl", "-sSfg", "--retry", "4", "--retry-all-errors", "-m", "180", url]
    return subprocess.run(command, capture_output=True, check=True).stdout


def saved(path: Path, data: np.ndarray, transform, crs: int, nodata: float) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part.tif")
    with rasterio.open(
        part, "w", driver="GTiff", dtype=data.dtype, count=1, crs=CRS.from_epsg(crs),
        height=data.shape[0], width=data.shape[1], transform=transform, nodata=nodata,
        compress="deflate", tiled=True,
    ) as out:  # fmt: skip
        out.write(data, 1)
    part.rename(path)
    return path


def rounded_out(bounds, step: float) -> tuple[int, int, int, int]:
    west, south, east, north = bounds
    low, high = (
        (lambda v: int(np.floor(v / step) * step)),
        (lambda v: int(np.ceil(v / step) * step)),
    )
    return low(west), low(south), high(east), high(north)


def in_tiles(bounds, fetch_tile) -> np.ndarray:
    """Heights every 10 m, NaN where there are none. Tiles come from `fetch_tile(box, h, w)`."""
    west, south, east, north = bounds
    rows, cols = (north - south) // HEIGHT_STEP_M, (east - west) // HEIGHT_STEP_M
    result = np.empty((rows, cols), "float32")
    for r in range(0, rows, IGN_TILE):
        for c in range(0, cols, IGN_TILE):
            h, w = min(IGN_TILE, rows - r), min(IGN_TILE, cols - c)
            left, top = west + c * HEIGHT_STEP_M, north - r * HEIGHT_STEP_M
            box = left, top - h * HEIGHT_STEP_M, left + w * HEIGHT_STEP_M, top
            result[r : r + h, c : c + w] = fetch_tile(box, h, w)
    return without_blends(result)


def french_heights(bounds, crs: int = FRENCH_GRID) -> np.ndarray:
    """IGN's bare-ground model. It answers on other grids too."""

    def tile(box, h: int, w: int) -> np.ndarray:
        data = np.frombuffer(fetch(IGN.format(crs, *box, w, h)), "<f4")
        if data.size != h * w:
            raise OSError(f"IGN sent {data.size} heights instead of {h * w}")
        return data.reshape(h, w)

    return in_tiles(bounds, tile)


def italian_heights(bounds) -> np.ndarray:
    """TINITALY 1.1, bare ground, on its own 10 m grid. The sea has no heights."""

    def tile(box, h: int, w: int) -> np.ndarray:
        # The server cuts its answer at the edge of its map, or fails beyond it.
        west, south = max(box[0], TINITALY_EDGE[0]), max(box[1], TINITALY_EDGE[1])
        east, north = min(box[2], TINITALY_EDGE[2]), min(box[3], TINITALY_EDGE[3])
        whole = np.full((h, w), NO_HEIGHT, "float32")
        if west >= east or south >= north:
            return whole
        answer = fetch(TINITALY.format(west, east, south, north))
        with MemoryFile(answer) as memory, memory.open() as raster:
            data, corner = raster.read(1), raster.transform
        rows, cols = (north - south) // HEIGHT_STEP_M, (east - west) // HEIGHT_STEP_M
        if data.shape != (rows, cols) or (corner.c, corner.f) != (west, north):
            raise OSError(f"TINITALY sent {data.shape} at {corner.c}, {corner.f}")
        r, c = (box[3] - north) // HEIGHT_STEP_M, (west - box[0]) // HEIGHT_STEP_M
        whole[r : r + rows, c : c + cols] = data
        return whole

    return in_tiles(bounds, tile)


def without_blends(heights: np.ndarray) -> np.ndarray:
    """Heights with the edge of the data taken off. IGN mixes its -99,999 into the last cells."""
    empty = heights < LOWEST_M
    heights[binary_dilation(empty, np.ones((3, 3)), iterations=BLENDED_CELLS)] = np.nan
    return heights


def close_small_gaps(heights: np.ndarray) -> np.ndarray:
    """Fill what is within 50 m of a known height from its surroundings."""
    known = np.isfinite(heights)
    if known.all() or not known.any():
        return heights
    filled = fillnodata(
        np.where(known, heights, NO_HEIGHT), mask=known, max_search_distance=SMALL_GAP_CELLS
    )
    return np.where(filled == NO_HEIGHT, np.nan, filled).astype("float32")


def fill_lagoons(heights: np.ndarray, wanted: np.ndarray) -> None:
    """Give causeways over lagoons the nearest height, if that is close to the sea's.

    TINITALY leaves the water of the Po delta and Venice empty, with the roads that cross it.
    A gap next to higher ground is left, so that it still stops the build. Changes `heights`.
    """
    empty = np.isnan(heights)
    gaps = np.nonzero(wanted & empty)
    if not len(gaps[0]) or empty.all():
        return
    nearest = distance_transform_edt(empty, return_distances=False, return_indices=True)
    found = heights[tuple(index[gaps] for index in nearest)]
    heights[gaps] = np.where(found < LAGOON_M, found, np.nan)


def read_text_grid(answer: bytes) -> tuple[np.ndarray, float, float, float]:
    """An Esri text grid inside a multipart answer: heights, left, top and step."""
    text = answer.decode("latin-1")
    text = text[re.search(r"ncols", text, re.IGNORECASE).start() :]
    head = {
        k.lower(): float(v)
        for k, v in re.findall(r"^([A-Za-z_]+)\s+(\S+)\s*$", text[:600], re.MULTILINE)
    }
    rows, cols, step = int(head["nrows"]), int(head["ncols"]), head["cellsize"]
    lines = [line for line in text.splitlines() if re.match(r"\s*-?\d", line)][:rows]
    if len(lines) != rows or any(len(line.split()) != cols for line in lines):
        raise OSError(f"Spanish heights are incomplete: {len(lines)} of {rows} rows")
    data = np.array([np.array(line.split(), "float32") for line in lines])
    return data, head["xllcorner"], head["yllcorner"] + rows * step, step


def portuguese_heights(bounds) -> np.ndarray:
    """Portugal's laser survey, bare ground, averaged from 2 m to 10 m. NaN where there is none."""
    west, south, east, north = bounds
    with rasterio.open(RAW / "portugal/heights-10m.tif") as raster:
        if raster.crs.to_epsg() != PORTUGUESE_GRID or raster.res != (HEIGHT_STEP_M, HEIGHT_STEP_M):
            raise ValueError("Portugal's heights are on another grid")
        window = from_bounds(west, south, east, north, raster.transform)
        window = window.round_offsets().round_lengths()
        data = raster.read(1, window=window, boundless=True, fill_value=raster.nodata)
        return np.where(data == raster.nodata, np.nan, data).astype("float32")


def spanish_heights(box) -> tuple[np.ndarray, float, float, float]:
    """One square from the Spanish model. The server sometimes stops halfway, so ask again."""
    for attempt in range(SPANISH_TRIES):
        try:
            return read_text_grid(fetch(SPAIN.format(*box)))
        except OSError:
            if attempt == SPANISH_TRIES - 1:
                raise
    raise AssertionError("not reached")


def in_spain(heights: np.ndarray, transform) -> np.ndarray:
    """Cells on the French grid that are in Spain, or within a few hundred metres of it."""
    provinces = gpd.read_file(RAW / "spain/provinces.geojson").to_crs(FRENCH_GRID)
    outline = shapely.buffer(provinces.geometry.to_numpy(), SPAIN_MARGIN_M)
    return rasterize(outline, heights.shape, transform=transform).astype(bool)


def fill_from_spain(heights: np.ndarray, transform, wanted: np.ndarray) -> None:
    """Fill the wanted empty cells from the Spanish model, on the French grid. Changes `heights`."""
    row, col = np.nonzero(wanted)
    x, y = transform * (col + 0.5, row + 0.5)
    # The server refuses squares beyond its map, and Spain isn't there anyway.
    lon, lat = Transformer.from_crs(FRENCH_GRID, 4326, always_xy=True).transform(x, y)
    near = (np.asarray(lon) < SPAIN_EDGE[0]) & (np.asarray(lat) < SPAIN_EDGE[1])
    row, col, x, y = (np.asarray(v)[near] for v in (row, col, x, y))
    if len(row) == 0:
        return
    sx, sy = Transformer.from_crs(FRENCH_GRID, SPANISH_GRID, always_xy=True).transform(x, y)
    size = SPANISH_TILE * HEIGHT_STEP_M
    tiles = np.unique(np.floor(np.column_stack([sx, sy]) / size).astype(int), axis=0)
    for i, j in tiles:
        # Slightly wider than the tile, so that neighbors meet.
        box = i * size - 50, (i + 1) * size + 50, j * size - 50, (j + 1) * size + 50
        data, left, top, step = spanish_heights(box)
        data = without_blends(data)
        here = (np.floor(sx / size) == i) & (np.floor(sy / size) == j)
        part = (
            slice(row[here].min(), row[here].max() + 1),
            slice(col[here].min(), col[here].max() + 1),
        )
        piece = np.full(heights[part].shape, np.nan, "float32")
        reproject(
            data, piece, src_transform=from_origin(left, top, step, step),
            src_crs=CRS.from_epsg(SPANISH_GRID),
            dst_transform=transform * Affine.translation(part[1].start, part[0].start),
            dst_crs=CRS.from_epsg(FRENCH_GRID), src_nodata=np.nan, dst_nodata=np.nan,
            resampling=Resampling.bilinear,
        )  # fmt: skip
        target = heights[part]  # a view, so this changes `heights`
        use = np.isnan(target) & np.isfinite(piece)
        target[use] = piece[use]


def swiss_tiles(bounds) -> dict[tuple[int, int], str]:
    """The newest swissALTI3D tile for each square km that touches these degrees."""
    url, found = SWITZERLAND.format(*bounds), {}
    while url:
        page = json.loads(fetch(url))
        for item in page["features"]:
            year, east, north = map(int, SWISS_NAME.fullmatch(item["id"]).groups())
            found[east, north] = max(found.get((east, north), (0, "")), (year, item["id"]))
        url = next((link["href"] for link in page["links"] if link["rel"] == "next"), None)
    return {place: name for place, (_, name) in found.items()}


def swiss_heights(name: str) -> np.ndarray:
    """One square km from the 2 m bare-ground model, averaged to 10 m."""
    with MemoryFile(fetch(SWISS_TILE.format(name))) as memory, memory.open() as raster:
        data = raster.read(1).astype("float32")
        data[(data == raster.nodata) | (data < LOWEST_M)] = np.nan
    if data.shape != (500, 500):
        raise OSError(f"{name} has shape {data.shape}")
    return averaged(data, 5)


def fill_from_switzerland(heights: np.ndarray, transform, wanted: np.ndarray, crs: int) -> None:
    """Fill the wanted empty cells from the Swiss model. Changes `heights`."""
    if not wanted.any():
        return
    row, col = np.nonzero(wanted)
    x, y = transform * (col + 0.5, row + 0.5)
    sx, sy = Transformer.from_crs(crs, SWISS_GRID, always_xy=True).transform(x, y)
    needed = np.unique(np.floor(np.column_stack([sx, sy]) / SWISS_TILE_M).astype(int), axis=0)
    lon, lat = Transformer.from_crs(crs, 4326, always_xy=True).transform(x, y)
    there = swiss_tiles((lon.min(), lat.min(), lon.max(), lat.max()))
    tiles = [(int(e), int(n)) for e, n in needed if (e, n) in there]
    if not tiles:
        return
    west, north = min(e for e, _ in tiles), max(n for _, n in tiles) + 1
    wide = max(e for e, _ in tiles) + 1 - west
    high = north - min(n for _, n in tiles)
    size = SWISS_TILE_M // HEIGHT_STEP_M
    mosaic = np.full((high * size, wide * size), np.nan, "float32")
    names = [there[t] for t in tiles]
    with ThreadPoolExecutor(SWISS_AT_ONCE) as pool:
        for (e, n), data in zip(tiles, pool.map(swiss_heights, names), strict=True):
            r, c = (north - n - 1) * size, (e - west) * size
            mosaic[r : r + size, c : c + size] = data
    piece = np.full(heights.shape, np.nan, "float32")
    corner = from_origin(west * SWISS_TILE_M, north * SWISS_TILE_M, HEIGHT_STEP_M, HEIGHT_STEP_M)
    reproject(
        mosaic, piece, src_transform=corner, src_crs=CRS.from_epsg(SWISS_GRID),
        dst_transform=transform, dst_crs=CRS.from_epsg(crs), src_nodata=np.nan,
        dst_nodata=np.nan, resampling=Resampling.bilinear,
    )  # fmt: skip
    use = wanted & np.isnan(heights) & np.isfinite(piece)
    heights[use] = piece[use]


def baden_heights(west: int, south: int) -> tuple[np.ndarray, Affine] | None:
    """One square from Baden-Württemberg's model at 5 m, or nothing where it has none."""
    box = west, west + GERMAN_SQUARE_M, south, south + GERMAN_SQUARE_M
    w, s, e, n = BADEN_EDGE
    if box[0] < w or box[1] > e or box[2] < s or box[3] > n:
        return None
    with MemoryFile(fetch(BADEN_WUERTTEMBERG.format(*box))) as memory, memory.open() as raster:
        data, place = raster.read(1).astype("float32"), raster.transform
    outside = binary_dilation(data <= 0, np.ones((3, 3)))
    data[outside] = np.nan
    return None if outside.all() else (data, place)


def rhineland_tiles() -> dict[tuple[int, int], str]:
    """The newest file for each square km of Rhineland-Palatinate."""
    found = {}
    text = (RAW / "germany/rheinland-pfalz-dgm1.meta4").read_text()
    for name in set(re.findall(r"dgm1_32_\d{3}_\d{4}_1_rp_\d{4}\.tif", text)):
        east, north, year = map(int, RHINELAND_NAME.fullmatch(name).groups())
        found[east, north] = max(found.get((east, north), (0, "")), (year, name))
    return {place: name for place, (_, name) in found.items()}


def rhineland_heights(name: str) -> tuple[np.ndarray, Affine]:
    """One square km from the 1 m model, averaged to 5 m."""
    with MemoryFile(fetch(RHINELAND.format(name))) as memory, memory.open() as raster:
        data, place = raster.read(1).astype("float32"), raster.transform
        data[(data == raster.nodata) | (data < LOWEST_M)] = np.nan
    if data.shape != (1000, 1000):
        raise OSError(f"{name} has shape {data.shape}")
    return averaged(data, 5), place * Affine.scale(5)


def fill_from_germany(heights: np.ndarray, transform, wanted: np.ndarray, crs: int) -> None:
    """Fill the wanted empty cells from the two German states along the Rhine."""
    row, col = np.nonzero(wanted)
    x, y = transform * (col + 0.5, row + 0.5)
    lon, lat = Transformer.from_crs(crs, 4326, always_xy=True).transform(x, y)
    near = (np.asarray(lon) > GERMANY_EDGE[0]) & (np.asarray(lat) > GERMANY_EDGE[1])
    if not near.any():
        return
    gx, gy = Transformer.from_crs(crs, GERMAN_GRID, always_xy=True).transform(x[near], y[near])
    places = np.column_stack([gx, gy])

    def put(pieces) -> None:
        for data, place in pieces:
            west, north = place.c, place.f
            south, east = north + place.e * data.shape[0], west + place.a * data.shape[1]
            bounds = transform_bounds(GERMAN_GRID, crs, west, south, east, north)
            spot = from_bounds(*bounds, transform)
            top, left = max(int(spot.row_off), 0), max(int(spot.col_off), 0)
            bottom = min(int(spot.row_off + spot.height) + 2, heights.shape[0])
            right = min(int(spot.col_off + spot.width) + 2, heights.shape[1])
            if top >= bottom or left >= right:
                continue
            part = slice(top, bottom), slice(left, right)
            piece = np.full(heights[part].shape, np.nan, "float32")
            reproject(
                data, piece, src_transform=place, src_crs=CRS.from_epsg(GERMAN_GRID),
                dst_transform=transform * Affine.translation(left, top),
                dst_crs=CRS.from_epsg(crs), src_nodata=np.nan, dst_nodata=np.nan,
                resampling=Resampling.average,
            )  # fmt: skip
            target = heights[part]  # a view, so this changes `heights`
            use = wanted[part] & np.isnan(target) & np.isfinite(piece)
            target[use] = piece[use]

    with ThreadPoolExecutor(GERMAN_AT_ONCE) as pool:
        squares = np.unique(np.floor(places / GERMAN_SQUARE_M).astype(int), axis=0)
        corners = [(int(i) * GERMAN_SQUARE_M, int(j) * GERMAN_SQUARE_M) for i, j in squares]
        put(got for got in pool.map(lambda c: baden_heights(*c), corners) if got is not None)
        missing = np.isnan(heights[row[near], col[near]])
        there = rhineland_tiles()
        tiles = np.unique(np.floor(places[missing] / 1_000).astype(int), axis=0)
        names = [there[int(e), int(n)] for e, n in tiles if (int(e), int(n)) in there]
        put(pool.map(rhineland_heights, names))


def elevation(box, lines: np.ndarray) -> Path:
    """Heights for a block. The neighboring country is asked only for land near these streets."""
    path = RAW / box.name / "elevation.tif"
    if path.exists():
        return path
    bounds = rounded_out(box.bounds, HEIGHT_STEP_M)
    italian, portuguese = box.utm == ITALIAN_GRID, box.utm == PORTUGUESE_GRID
    if portuguese:
        heights = portuguese_heights(bounds)
    else:
        heights = italian_heights(bounds) if italian else french_heights(bounds)
    transform = from_origin(bounds[0], bounds[3], HEIGHT_STEP_M, HEIGHT_STEP_M)
    near = shapely.buffer(lines, NEAR_ROADS_M, quad_segs=2)
    near = rasterize(near, heights.shape, transform=transform).astype(bool)
    empty = near & np.isnan(heights)
    if italian and empty.any():
        heights = np.where(empty, french_heights(bounds, ITALIAN_GRID), heights)
        fill_from_switzerland(heights, transform, empty & np.isnan(heights), ITALIAN_GRID)
        fill_lagoons(heights, near)
    elif not italian and not portuguese:
        # IGN also has heights abroad, but coarse ones that flatten the hills. Where a neighbor
        # has its own survey, that one is used.
        own = np.full(heights.shape, np.nan, "float32")
        fill_from_germany(own, transform, near, box.utm)
        fill_from_switzerland(own, transform, near & np.isnan(own), box.utm)
        fill_from_spain(own, transform, near & np.isnan(own) & in_spain(heights, transform))
        heights = np.where(np.isfinite(own), own, heights)
        fill_from_spain(heights, transform, near & np.isnan(heights))
    heights = close_small_gaps(heights)
    if np.nanmin(heights) < LOWEST_M:
        raise ValueError(f"{box.name} has a height of {np.nanmin(heights):.0f} m")
    data = np.where(np.isnan(heights), NO_HEIGHT, heights).astype("float32")
    return saved(path, data, transform, box.utm, NO_HEIGHT)


def averaged(data: np.ndarray, times: int) -> np.ndarray:
    """Mean of each block of cells, NaN where any part is unknown."""
    rows, cols = (n // times for n in data.shape)
    return data.reshape(rows, times, cols, times).mean(axis=(1, 3))


def joined_squares(files: list, bounds, step: int = 10) -> np.ndarray:
    """Copernicus squares put together. They share one grid, so nothing is resampled.

    rasterio's own merge refuses squares whose files describe that grid in different words.
    """
    left, bottom, right, top = bounds
    data = np.full((round((top - bottom) / step), round((right - left) / step)), 255, "uint8")
    for path in files:
        with rasterio.open(path) as raster:
            box, grid = raster.bounds, raster.transform
            west, east = max(left, box.left), min(right, box.right)
            south, north = max(bottom, box.bottom), min(top, box.top)
            if west >= east or south >= north:
                continue
            aligned = (left - box.left) % step == 0 and (top - box.top) % step == 0
            if (
                grid.a != step
                or grid.e != -step
                or not aligned
                or "LAEA" not in raster.crs.to_wkt()
            ):
                raise ValueError(f"{path} isn't on the European {step} m grid")
            window = rasterio.windows.from_bounds(west, south, east, north, grid)
            part = raster.read(1, window=window.round_offsets().round_lengths())
        row, col = round((top - north) / step), round((west - left) / step)
        data[row : row + part.shape[0], col : col + part.shape[1]] = part
    return data


def density(folder: str, bounds) -> np.ndarray:
    """A Copernicus density in percent, averaged to 30 m. Codes above 100 mean "unknown"."""
    data = joined_squares(sorted((RAW / "copernicus" / folder).glob("*.tif")), bounds)
    data = data.astype("float32")
    data[data > 100] = np.nan
    return averaged(data, LAND_STEP_M // 10)


def corine_files() -> list:
    """The CORINE rasters, one per area. Each has the class number, and 0 outside its area."""
    files = sorted((RAW / "copernicus/corine").rglob("*CLC2018*.tif"))
    if not files:
        raise FileNotFoundError("no CORINE raster in copernicus/corine")
    return files


def corine(bounds, shape: tuple, wanted: tuple = CORINE_NATURAL) -> np.ndarray:
    """Which 30 m cells are natural, or `wanted`: 1, 0, or NaN where CORINE has nothing."""
    left, _, _, top = bounds
    classes = np.zeros(shape, "int16")
    for path in corine_files():
        into = np.zeros(shape, "int16")
        with rasterio.open(path) as raster:
            reproject(
                rasterio.band(raster, 1), into, dst_crs=CRS.from_epsg(EUROPEAN_GRID),
                dst_transform=from_origin(left, top, LAND_STEP_M, LAND_STEP_M),
                src_crs=CRS.from_epsg(EUROPEAN_GRID), dst_nodata=0,
                resampling=Resampling.nearest,
            )  # fmt: skip
        classes = np.where(classes == 0, into, classes)
    known = (classes >= 1) & (classes <= CORINE_CLASSES)
    return np.where(known, np.isin(classes, wanted), np.nan)


def in_andorra(x: np.ndarray, y: np.ndarray, crs: int) -> np.ndarray:
    """Points in Andorra: near it, and where CORINE has nothing, since it leaves Andorra out.

    A gap in CORINE anywhere else isn't Andorra, and still stops the build.
    """
    lon, lat = Transformer.from_crs(crs, 4326, always_xy=True).transform(x, y)
    west, south, east, north = ANDORRA
    result = (lon > west) & (lon < east) & (lat > south) & (lat < north)
    if result.any():
        near = Transformer.from_crs(crs, EUROPEAN_GRID, always_xy=True)
        points = list(zip(*near.transform(x[result], y[result]), strict=True))
        empty = np.ones(len(points), bool)
        for path in corine_files():
            with rasterio.open(path) as raster:
                classes = np.array([value[0] for value in raster.sample(points)])
            empty &= (classes < 1) | (classes > CORINE_CLASSES)
        result[result] = empty
    return result


def land_codes(sealed: np.ndarray, natural: np.ndarray) -> np.ndarray:
    """The NLCD code that means the same thing for each cell."""
    codes = np.select(
        [np.isnan(sealed) | np.isnan(natural), sealed >= 80, sealed >= 50,
         (natural == 1) & (sealed < SEALED_SHARE)],
        [UNKNOWN, HARD, PAVED, NATURAL], OTHER,
    )  # fmt: skip
    return codes.astype("uint8")


def worldcover_squares(west: float, south: float, east: float, north: float) -> list[str]:
    """Names of the WorldCover squares that touch a box in degrees."""
    step = WORLDCOVER_DEGREES
    return [
        f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}{'E' if lon >= 0 else 'W'}{abs(lon):03d}"
        for lat in range(int(south // step) * step, int(np.ceil(north)), step)
        for lon in range(int(west // step) * step, int(np.ceil(east)), step)
    ]


def built_up(bounds, shape: tuple) -> np.ndarray:
    """Percent of each 30 m cell that WorldCover calls built-up. Open sea has no square: 0."""
    left, _, _, top = bounds
    here = transform_bounds(EUROPEAN_GRID, 4326, *bounds, densify_pts=50)
    share = np.zeros(shape, "float32")
    options = {
        "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
        "GDAL_HTTP_MAX_RETRY": "5",
        "GDAL_HTTP_RETRY_DELAY": "3",
    }
    with rasterio.Env(**options):
        for name in worldcover_squares(*here):
            try:
                raster = rasterio.open(WORLDCOVER.format(name))
            except rasterio.errors.RasterioIOError as error:
                if "404" in str(error):
                    continue
                raise
            with raster:
                box = raster.bounds
                west, east = max(here[0], box.left), min(here[2], box.right)
                south, north = max(here[1], box.bottom), min(here[3], box.top)
                if west >= east or south >= north:
                    continue
                window = from_bounds(west, south, east, north, raster.transform)
                window = window.round_offsets().round_lengths()
                classes = raster.read(1, window=window)
                transform = raster.window_transform(window)
            into = np.zeros(shape, "float32")
            reproject(
                np.where(classes == WORLDCOVER_BUILT, 100, 0).astype("float32"), into,
                src_transform=transform, src_crs=CRS.from_epsg(4326),
                dst_transform=from_origin(left, top, LAND_STEP_M, LAND_STEP_M),
                dst_crs=CRS.from_epsg(EUROPEAN_GRID), src_nodata=-1, dst_nodata=-1,
                resampling=Resampling.average,
            )  # fmt: skip
            share = np.maximum(share, into)
    return share


def built_up_codes(built: np.ndarray, natural: np.ndarray) -> np.ndarray:
    """The same codes as `land_codes`, from the built-up share."""
    codes = np.select(
        [np.isnan(natural), uniform_filter(built, 3) >= BUILT_HARD, built >= BUILT_PAVED,
         (natural == 1) & (built < BUILT_NATURAL)],
        [UNKNOWN, HARD, PAVED, NATURAL], OTHER,
    )  # fmt: skip
    return codes.astype("uint8")


def land(box) -> None:
    """Tree cover, and land cover in NLCD's codes."""
    folder = RAW / box.name
    if (folder / "land_cover.tif").exists() and (folder / "canopy.tif").exists():
        return
    wide = transform_bounds(box.utm, EUROPEAN_GRID, *box.bounds)
    bounds = rounded_out(wide, LAND_STEP_M)
    transform = from_origin(bounds[0], bounds[3], LAND_STEP_M, LAND_STEP_M)
    trees = density("tcd", bounds)
    saved(folder / "canopy.tif", np.where(np.isnan(trees), 255, trees).astype("float32"),
          transform, EUROPEAN_GRID, 255)  # fmt: skip
    natural = corine(bounds, trees.shape)
    if box.name.split("/")[0] in WITHOUT_PAVING_MAP:
        sea = corine(bounds, trees.shape, (CORINE_SEA,)) == 1
        natural[distance_transform_edt(sea) * LAND_STEP_M > SEA_KNOWN_M] = np.nan
        codes = built_up_codes(built_up(bounds, trees.shape), natural)
    else:
        codes = land_codes(density("imp", bounds), natural)
    saved(folder / "land_cover.tif", codes, transform, EUROPEAN_GRID, UNKNOWN)


def eobs(bounds, years: tuple[int, int]) -> dict[str, dict[str, np.ndarray]]:
    """Daily weather in the form state.state_weather gives it, plus the height of each cell."""
    west, south, east, north = bounds
    result = {}
    first, last = (pd.Timestamp(d) for d in (f"{years[0]}-01-01", f"{years[1]}-12-31"))
    for variable, (name, inside, add) in EOBS.items():
        path = next((RAW / "eobs").glob(f"{inside}_*.nc"))
        with rasterio.open(path) as raster:
            step, grid = raster.transform.a, raster.transform
            col0, row0 = int((west - grid.c) / step), int((grid.f - north) / step)
            col1 = int(np.ceil((east - grid.c) / step))
            row1 = int(np.ceil((grid.f - south) / step))
            window = rasterio.windows.Window(col0, row0, col1 - col0, row1 - row0)
            days = np.array(
                json.loads("[" + raster.tags()["NETCDF_DIM_time_VALUES"].strip("{}") + "]")
            )
            dates = pd.Timestamp("1950-01-01") + pd.to_timedelta(days, unit="D")
            bands = np.flatnonzero((dates >= first) & (dates <= last))
            if len(bands) != (last - first).days + 1:
                raise ValueError(f"{name} has {len(bands)} of the {(last - first).days + 1} days")
            raw = raster.read((bands + 1).tolist(), window=window).astype("float32")
            values = np.where(raw == raster.nodata, np.nan, raw * raster.scales[0] + add)
            where = raster.window_transform(window)
        result[variable] = {
            "values": values,
            "lat": where.f + (np.arange(values.shape[1]) + 0.5) * where.e,
            "lon": where.c + (np.arange(values.shape[2]) + 0.5) * where.a,
        }
    with rasterio.open(next((RAW / "eobs").glob("elev_*.nc"))) as raster:
        lon, lat = np.meshgrid(result["pr"]["lon"], result["pr"]["lat"])
        col, row = ~raster.transform @ (lon.ravel(), lat.ravel())
        heights = raster.read(1)[np.asarray(row, int), np.asarray(col, int)].reshape(lon.shape)
        result["height"] = np.where(heights == raster.nodata, np.nan, heights)
    return result


def weather_at_height(x, y, z, crs: int, weather: dict, start: str) -> np.ndarray:
    """Weather score at points, each at its own height, from the nearest cell that has data."""
    rain, high, low, wind = (weather[v]["values"] for v in ("pr", "tmmx", "tmmn", "wind"))
    lon, lat = np.meshgrid(weather["pr"]["lon"], weather["pr"]["lat"])
    known = np.isfinite(weather["height"]) & ~np.isnan(rain).any(axis=0)
    known &= ~np.isnan(high).any(axis=0) & ~np.isnan(low).any(axis=0)
    known &= ~np.isnan(wind).any(axis=0)
    to_metres = Transformer.from_crs(4326, crs, always_xy=True)
    cells = np.column_stack(to_metres.transform(lon[known], lat[known]))
    _, cell = cKDTree(cells).query(np.column_stack([x, y]))
    rain, high, low, wind = (v[:, known] for v in (rain, high, low, wind))
    above = np.asarray(z, float) - weather["height"][known][cell]
    # The score at steps of 50 m, and a straight line between them.
    bottom = np.floor(np.nanmin(above) / HEIGHT_BANDS_M) * HEIGHT_BANDS_M
    steps = np.arange(bottom, np.nanmax(above) + 2 * HEIGHT_BANDS_M, HEIGHT_BANDS_M)
    table = np.array(
        [
            good_days(rain, high - h * COLDER_PER_M, low - h * COLDER_PER_M, start, wind)
            for h in steps
        ]
    )
    place = np.nan_to_num((above - bottom) / HEIGHT_BANDS_M)
    k = np.clip(place.astype(int), 0, len(steps) - 2)
    part = place - k
    score = table[k, cell] * (1 - part) + table[k + 1, cell] * part
    return np.where(np.isfinite(above), score, np.nan)
