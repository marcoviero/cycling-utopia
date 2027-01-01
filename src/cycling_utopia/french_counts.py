"""Published traffic counts in France: where they are, which road each is on, and how far it holds."""

import heapq
import zipfile

import geopandas as gpd
import numpy as np
import osmium
import pandas as pd
import pyogrio
import shapely

from cycling_utopia.areas import RAW
from cycling_utopia.country import REGIONS
from cycling_utopia.traffic import base_class

NEAR_M, SINCE = 30, 2012
MOST_CARS = 250_000  # no road in Alsace carries more in a day
PANDEMIC = (2020, 2021)
HOLDS_M = 3_000  # how far along its road a count is used, if no junction comes first
BIG = ("motorway", "trunk", "primary", "secondary", "tertiary")


def plain(route: pd.Series) -> pd.Series:
    """'D 626b' and 'D0626B' are the same road."""
    text = route.fillna("").str.upper().str.replace(r"[^A-Z0-9]", "", regex=True)
    return text.str.replace(r"^(R?)([A-Z]+?)0*(\d)", r"\2\3", regex=True)


def haute_garonne() -> pd.DataFrame:
    table = gpd.read_file(RAW / "counts/haute-garonne.geojson")
    place = table["route"] + "_" + table["prd"].astype(str) + "_" + table["abd"].astype(str)
    return table.assign(
        cars=table["tmja_tra"].astype(float), year=table["annee_tra"].astype(float), place=place
    )


def isere() -> pd.DataFrame:
    """The 2022 map gives counts for sections of road. Each is placed at the section's middle."""
    table = gpd.read_file(RAW / "counts/isere.geojson")
    table = table[table["carte_trafic"] == "Carte 2022"].to_crs(REGIONS["isere"].projection)
    longest = [max(shape.geoms, key=lambda line: line.length) for shape in table.geometry]
    return table.assign(
        cars=pd.to_numeric(table["tmja_tv"]), year=pd.to_numeric(table["annee_ref_tv"]),
        place=table["id"].astype(str), geometry=[line.interpolate(0.5, normalized=True) for line in longest],
    )  # fmt: skip


def pyrenees_atlantiques() -> pd.DataFrame:
    table = gpd.read_file(RAW / "counts/pyrenees-atlantiques.geojson")
    return table.rename(columns={"voie": "route"}).assign(
        cars=pd.to_numeric(table["mja"]), year=pd.to_numeric(table["annee"]),
        place=table["voie"] + "_" + table["pr"],
    )  # fmt: skip


def hautes_pyrenees() -> pd.DataFrame:
    table = gpd.read_file(RAW / "counts/hautes-pyrenees.geojson")
    return table.assign(
        cars=pd.to_numeric(table["mja_tv"]), year=pd.to_numeric(table["annee"]),
        place=table["id_pme"], geometry=shapely.get_geometry(table.geometry, 0),
    )  # fmt: skip


def aude() -> pd.DataFrame:
    """Points, and sections of road, each placed at its middle."""
    points = gpd.read_file(RAW / "counts/aude-points.geojson")
    sections = gpd.read_file(RAW / "counts/aude-sections.geojson")
    ends = sections[["prd", "abd", "prf", "abf"]].astype(str).agg("_".join, axis=1)
    sections = sections.to_crs(REGIONS["ariege-aude-tarn"].projection)
    sections["geometry"] = sections.geometry.interpolate(0.5, normalized=True)
    both = pd.concat([
        points.assign(place=points["nom_station"]),
        sections.to_crs(points.crs).assign(place=sections["route"] + "_" + ends),
    ])  # fmt: skip
    return both.assign(
        cars=both["mja"].astype(float), year=both["annee_comptage"].astype(float),
        route=both["route"].str.split().str[-1],
    )  # fmt: skip


def alsace() -> pd.DataFrame:
    """The Grand Est region's yearly files, without 2020. One count of 761,594 cars is a mistake."""
    years = []
    # Some of the files say they are UTF-8 and aren't. Only names of places are affected.
    pyogrio.set_gdal_config_options({"SHAPE_ENCODING": "ISO-8859-1"})
    for year in (2017, 2018, 2019, 2021, 2022, 2023, 2024, 2025):
        path = RAW / f"france/grand-est/{year}.zip"
        name = next(n for n in zipfile.ZipFile(path).namelist() if n.endswith(".shp"))
        table = gpd.read_file(f"zip://{path}!{name}")
        cars = pd.to_numeric(table[f"TMJA{year % 100}"], errors="coerce")
        code = table["INSEE_COM"].astype(str).str.zfill(5).str[:2]
        table = table.assign(
            cars=cars, year=float(year), route=table["ROUTE"],
            place=code + "_" + table["ROUTE"].fillna("") + "_" + table["PR_CPT"].fillna("").astype(str),
        )  # fmt: skip
        years.append(table[code.isin(["67", "68"]) & (cars < MOST_CARS)])
    pyogrio.set_gdal_config_options({"SHAPE_ENCODING": None})
    return pd.concat(years)


def catalonia() -> pd.DataFrame:
    """The government's stations. `any` is the plan's year, and `any_1` when cars were counted."""
    table = pd.read_csv(RAW / "counts/catalonia/imd.csv")
    at = gpd.points_from_xy(table["longitud"], table["latitud"], crs=4326)
    table = gpd.GeoDataFrame(table, geometry=at).assign(
        cars=table["imd"].astype(float), year=table["any_1"].astype(str).str[:4].astype(float),
        route=table["carretera"], place=table["codi"].astype(str),
    )  # fmt: skip
    return table[~table["year"].isin(PANDEMIC)]


COUNTS = {
    "haute-garonne": (haute_garonne,),
    "isere": (isere,),
    "pyrenees-atlantiques": (pyrenees_atlantiques,),
    "hautes-pyrenees-gers": (hautes_pyrenees, haute_garonne, pyrenees_atlantiques),
    "pyrenees-atlantiques-landes": (pyrenees_atlantiques, hautes_pyrenees),
    "ariege-aude-tarn": (aude, haute_garonne),
    "pyrenees-orientales": (aude,),
    "rhone-ain-isere": (isere,),
    "alsace": (alsace,),
    "girona": (catalonia,),
}


def sites(region: str) -> gpd.GeoDataFrame:
    """The latest count since 2012 at each place."""
    if region == "tuscany":
        from cycling_utopia.italian_counts import tuscany  # it needs this module

        readers = (tuscany,)
    else:
        readers = COUNTS[region]
    crs = REGIONS[region].projection
    columns = ["route", "cars", "year", "place", "source", "geometry"]
    table = pd.concat(
        [read().to_crs(crs).assign(source=read.__name__)[columns] for read in readers]
    )
    table = table[(table["cars"] > 0) & (table["year"] >= SINCE)]
    latest = table.sort_values("year").drop_duplicates(["source", "place"], keep="last")
    return latest.reset_index(drop=True)


def route_numbers(region: str) -> pd.Series:
    """The `ref` tag of every way that has one."""
    found = {}
    for extract in REGIONS[region].extracts or (region,):
        path = RAW / f"osm-{extract}" / f"{extract}-latest.osm.pbf"
        source = osmium.FileProcessor(str(path), osmium.osm.WAY)
        for way in source.with_filter(osmium.filter.KeyFilter("highway")):
            if ref := way.tags.get("ref"):
                found[way.id] = ref
    return pd.Series(found)


def match(counts: gpd.GeoDataFrame, streets: pd.DataFrame, refs: pd.Series) -> np.ndarray:
    """The nearest street with the count's own route number, or -1."""
    roads = np.flatnonzero(streets["is_road"] & streets["way"].isin(refs.index))
    names = streets["way"].iloc[roads].map(refs)
    lines = streets["geometry"].to_numpy()[roads]
    points = counts.geometry.to_numpy()
    i, j = shapely.STRtree(lines).query(points, predicate="dwithin", distance=NEAR_M)
    pairs = pd.DataFrame({"site": i, "road": j, "gap": shapely.distance(points[i], lines[j])})
    listed = names.iloc[pairs["road"]].str.split(";").reset_index(drop=True).explode()
    wanted = plain(counts["route"]).iloc[pairs["site"]].reset_index(drop=True)
    same = plain(listed).eq(wanted.reindex(listed.index)).groupby(level=0).any()
    best = pairs[same.to_numpy()].sort_values("gap").drop_duplicates("site")
    result = np.full(len(counts), -1)
    result[best["site"]] = roads[best["road"]]
    return result


def spread(streets: pd.DataFrame, on: np.ndarray, cars: np.ndarray, refs: pd.Series) -> tuple:
    """Counts carried along their own roads to the next big junction: cars, and which count.

    `on` is the street each count is on. NaN and -1 where no count reaches.
    """
    names = streets["way"].map(refs).fillna("").to_numpy(object)
    big = base_class(streets["highway"]).isin(BIG).to_numpy() & streets["car_ok"].to_numpy(bool)
    u, v = streets["u"].to_numpy(), streets["v"].to_numpy()
    length = streets["length"].to_numpy(float)
    use = np.flatnonzero((big & streets["is_road"].to_numpy(bool)) | (names != ""))
    at: dict[int, list[int]] = {}
    for street in use:
        at.setdefault(u[street], []).append(street)
        at.setdefault(v[street], []).append(street)
    # Each name is worked out once, however many streets carry it.
    split = {name: set(plain(pd.Series(name.split(";")))) - {""} for name in set(names[use])}
    numbers = {street: split[names[street]] for street in use}
    best = np.full(len(streets), np.inf)
    owner = np.full(len(streets), -1)
    for site, start in enumerate(on):
        own = numbers[start]
        queue, seen = [(0.0, int(start))], set()
        while queue:
            far, street = heapq.heappop(queue)
            if street in seen:
                continue
            seen.add(street)
            if far < best[street]:
                best[street], owner[street] = far, site
            for node in (u[street], v[street]):
                meets = at[node]
                if any(big[s] and not numbers[s] & own for s in meets):
                    continue
                for other in meets:
                    step = far + (length[street] + length[other]) / 2
                    if other not in seen and numbers[other] & own and step <= HOLDS_M:
                        heapq.heappush(queue, (step, other))
    return np.where(owner >= 0, np.asarray(cars, float)[owner], np.nan), owner


def published(region: str, streets: pd.DataFrame) -> np.ndarray:
    """Cars a day in both directions on streets that a count reaches, NaN elsewhere."""
    from cycling_utopia import city_counts  # it needs this module

    if region in city_counts.CITIES:
        return city_counts.published(region, streets)
    if region not in COUNTS:
        return np.full(len(streets), np.nan)
    counts, refs = sites(region), route_numbers(region)
    on = match(counts, streets, refs)
    cars, _ = spread(streets, on[on >= 0], counts["cars"].to_numpy()[on >= 0], refs)
    return np.where(streets["car_ok"], cars, np.nan)
