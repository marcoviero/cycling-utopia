"""Traffic counts that cities publish without road numbers.

Bordeaux's sensors each count one direction of a street known by its name. Rennes gives only
points, so each goes to the nearest street.
"""

import re
import unicodedata

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

from cycling_utopia.areas import RAW
from cycling_utopia.country import REGIONS
from cycling_utopia.french_counts import spread

BORDEAUX, RENNES = RAW / "france" / "bordeaux", RAW / "france" / "rennes"
YEARS = (2023, 2024, 2025)
NEAR_M = 40
SINCE, FEWEST_WEEKS = 2012, 0.7  # for Rennes, as are the next two
ON_STREET_M, OTHER_STREET_M = 15, 10
ALL_DAYS = (
    0.93  # an average day, as a share of an average working day: a usual figure, not measured
)
# Words that don't tell streets apart.
COMMON = {
    "rue", "avenue", "av", "ave", "cours", "crs", "boulevard", "blvd", "bld", "bd", "quai",
    "quais", "place", "pl", "pont", "pt", "allee", "allees", "chemin", "route", "rte",
    "impasse", "barriere", "barr", "de", "du", "des", "la", "le", "les", "l", "d", "et", "en",
    "a", "apres", "avant", "vers", "sens", "entre", "bordeaux", "rocade", "giratoire",
    "general", "gal", "marechal", "mal", "docteur", "dr", "president", "pdt",
}  # fmt: skip


def words(name: str) -> set[str]:
    """The words of a street's name that tell it from others."""
    text = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    return {w for w in re.split(r"[^a-z0-9]+", text) if len(w) > 2 and w not in COMMON}


def own_street(label: str) -> set[str]:
    """What a sensor's label says before "avant" or "après", which name the next crossing."""
    return words(
        re.split(r"\b(?:avant|apr[eè]s|av\.? la|entre|vers)\b", str(label), flags=re.IGNORECASE)[0]
    )


def sensors() -> gpd.GeoDataFrame:
    """The latest yearly count of each sensor: cars on an average day in its direction."""
    tables = [
        pd.read_csv(BORDEAUX / f"comptage-du-trafic-{year}-bordeaux-metropole.csv", sep=";").assign(
            year=year
        )
        for year in YEARS
    ]
    table = pd.concat(tables).dropna(subset=["MJO_VAL", "NOM_VOIE"])
    table = table[table["MJO_VAL"] > 0].sort_values("year").drop_duplicates("IDENT", keep="last")
    places = gpd.read_file(BORDEAUX / "pc_capte_p.geojson")[["ident", "commune", "geometry"]]
    found = places.merge(table, left_on="ident", right_on="IDENT")
    return found.assign(one_way_cars=found["MJO_VAL"].astype(float) * ALL_DAYS)


def bordeaux(region: str, streets: pd.DataFrame) -> pd.DataFrame:
    """Each sensor with the nearest street that shares a word with its label, or -1.

    Cars are twice the sensor's count, on one-way streets too: every count in this project is
    stored for both directions, and one-way streets get half of it later (see counts.py).
    """
    found = sensors().to_crs(REGIONS[region].projection)
    roads = np.flatnonzero(
        streets["is_road"] & streets["car_ok"] & (streets["name"].fillna("") != "")
    )
    lines = streets["geometry"].to_numpy()[roads]
    points = found.geometry.to_numpy()
    i, j = shapely.STRtree(lines).query(points, predicate="dwithin", distance=NEAR_M)
    pairs = pd.DataFrame({"sensor": i, "road": j, "gap": shapely.distance(points[i], lines[j])})
    label = [own_street(t) - words(c) for t, c in zip(found["NOM_VOIE"], found["commune"])]
    own = [words(name) for name in streets["name"].to_numpy()[roads]]
    same = [bool(label[a] & own[b]) for a, b in zip(pairs["sensor"], pairs["road"])]
    best = pairs[same].sort_values("gap").drop_duplicates("sensor")
    on = np.full(len(found), -1)
    on[best["sensor"]] = roads[best["road"]]
    return found.assign(on=on, cars=2 * found["one_way_cars"])


def two_way(table: pd.DataFrame) -> pd.Series:
    """Cars a day in both directions at each station in its year, from up to three rows."""
    both = table["sens"].eq("Sens cumulés")
    total = table[both].groupby("code_rm")["tmja_tv"].first()
    parts = table[~both].groupby("code_rm")["tmja_tv"].agg(["sum", "size"])
    added = parts["sum"] * np.where(parts["size"] == 1, 2, 1)
    return total.combine_first(added)


def rennes(region: str, streets: pd.DataFrame) -> pd.DataFrame:
    """Each station's latest count, with the street it is on, or -1 if that isn't clear."""
    table = gpd.read_file(RENNES / "comptages-routiers-station.geojson")
    table["year"] = pd.to_numeric(table["annee"].astype(str).str[:4])
    table = table[(table["year"] >= SINCE) & (table["nb_semaines"].astype(float) >= FEWEST_WEEKS)]
    table = table[table["year"] == table.groupby("code_rm")["year"].transform("max")]
    cars = two_way(table.assign(tmja_tv=table["tmja_tv"].astype(float)))
    found = table.drop_duplicates("code_rm").set_index("code_rm")
    found = found.assign(cars=cars, ident=found.index).reset_index(drop=True)
    found = found[found["cars"] > 0].to_crs(REGIONS[region].projection).reset_index(drop=True)
    roads = np.flatnonzero(streets["is_road"] & streets["car_ok"])
    lines = streets["geometry"].to_numpy()[roads]
    points = shapely.centroid(found.geometry.to_numpy())
    i, j = shapely.STRtree(lines).query(
        points, predicate="dwithin", distance=ON_STREET_M + OTHER_STREET_M
    )
    pairs = pd.DataFrame(
        {"sensor": i, "road": roads[j], "gap": shapely.distance(points[i], lines[j])}
    )
    # Streets without a name count as different from each other if they are different ways.
    name = streets["name"].fillna("").to_numpy()[pairs["road"]]
    way = streets["way"].astype(str).to_numpy()[pairs["road"]]
    pairs["name"] = np.where(name == "", way, name)
    pairs = pairs.sort_values("gap")
    first = pairs.groupby("sensor").transform("first")
    rival = (pairs["name"] != first["name"]) & (pairs["gap"] < first["gap"] + OTHER_STREET_M)
    clear = ~rival.groupby(pairs["sensor"]).any()
    best = pairs.drop_duplicates("sensor")
    best = best[(best["gap"] <= ON_STREET_M) & best["sensor"].map(clear)]
    on = np.full(len(found), -1)
    on[best["sensor"]] = best["road"]
    return found.assign(on=on)


CITIES = {"gironde": bordeaux, "ille-et-vilaine": rennes}


def published(region: str, streets: pd.DataFrame) -> np.ndarray:
    """Cars a day in both directions on streets that a sensor reaches, NaN elsewhere."""
    found = CITIES[region](region, streets)
    found = found[found["on"] >= 0]
    names = streets.drop_duplicates("way").set_index("way")["name"].fillna("")
    # A counted street without a name goes by its way, so its count stays on that way.
    counted = names.index.isin(streets["way"].to_numpy()[found["on"]]) & (names == "")
    names = names.mask(counted, "way " + names.index.astype(str))
    cars, _ = spread(streets, found["on"].to_numpy(), found["cars"].to_numpy(), names)
    return np.where(streets["car_ok"], cars, np.nan)
