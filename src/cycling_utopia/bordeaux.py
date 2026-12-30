"""Bordeaux Métropole's traffic sensors. Each counts one direction of a street known by its name."""

import re
import unicodedata

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

from cycling_utopia.areas import RAW
from cycling_utopia.country import REGIONS
from cycling_utopia.french_counts import spread

FOLDER = RAW / "france" / "bordeaux"
YEARS = (2023, 2024, 2025)
NEAR_M = 40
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
        pd.read_csv(FOLDER / f"comptage-du-trafic-{year}-bordeaux-metropole.csv", sep=";").assign(
            year=year
        )
        for year in YEARS
    ]
    table = pd.concat(tables).dropna(subset=["MJO_VAL", "NOM_VOIE"])
    table = table[table["MJO_VAL"] > 0].sort_values("year").drop_duplicates("IDENT", keep="last")
    places = gpd.read_file(FOLDER / "pc_capte_p.geojson")[["ident", "commune", "geometry"]]
    found = places.merge(table, left_on="ident", right_on="IDENT")
    return found.assign(one_way_cars=found["MJO_VAL"].astype(float) * ALL_DAYS)


def matched(region: str, streets: pd.DataFrame) -> pd.DataFrame:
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


def published(region: str, streets: pd.DataFrame) -> np.ndarray:
    """Cars a day in both directions on streets that a sensor reaches, NaN elsewhere."""
    found = matched(region, streets)
    found = found[found["on"] >= 0]
    names = streets.drop_duplicates("way").set_index("way")["name"].fillna("")
    cars, _ = spread(streets, found["on"].to_numpy(), found["cars"].to_numpy(), names)
    return np.where(streets["car_ok"], cars, np.nan)
