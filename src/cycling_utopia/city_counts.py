"""Traffic counts that cities publish without road numbers, and the ones used beside them.

Bordeaux's and Bologna's sensors each count one direction of a street known by its name. Rennes
gives only points, so each goes to the nearest street. Around Bologna, the region's own stations
are added. They know their road's number.

In data/raw/counts (CC BY 4.0 for the city):
  bologna/          spire-2025.parquet, cars in each hour at each sensor, and
                    accuratezza-2025.parquet, how much of each hour the sensor worked
  emilia-romagna/   mts-2025.zip, monthly counts, with anagrafica.csv and coordinate.csv, the
                    roads and places of the stations
"""

import re
import unicodedata
import zipfile

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

from cycling_utopia.areas import RAW
from cycling_utopia.country import REGIONS
from cycling_utopia.french_counts import PANDEMIC, match, route_numbers, spread

BORDEAUX, RENNES = RAW / "france" / "bordeaux", RAW / "france" / "rennes"
YEARS = (2023, 2024, 2025)
NEAR_M = 40
BOLOGNA, EMILIA_ROMAGNA = RAW / "counts/bologna", RAW / "counts/emilia-romagna"
ITALIAN_YEAR = 2025
MAINE_ET_LOIRE, LOIRET = RAW / "counts/maine-et-loire", RAW / "counts/loiret"
ANGERS = RAW / "counts/angers"
MAINE_ET_LOIRE_YEAR = 2025  # the file is for the year before it was last changed
LOIRET_YEARS = (2025, 2023, 2022)
FULL_YEAR = 300  # days that count, for a station or sensor in Italy to be used
WORKING = 95  # percent of a day that a sensor in Bologna worked, for the day to count
LANES_M, SAME_WAY = 10, 10  # sensors this close, and this many degrees apart, are lanes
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
    "via", "viale", "piazza", "piazzale", "strada", "ponte", "porta", "largo", "vicolo", "corso",
    "della", "delle", "dello", "dei", "degli", "del", "san", "santa", "don",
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
    return found.assign(on=clearly_on(shapely.centroid(found.geometry.to_numpy()), streets))


def clearly_on(points: np.ndarray, streets: pd.DataFrame) -> np.ndarray:
    """The nearest street to each point, or -1 if another one is about as near."""
    roads = np.flatnonzero(streets["is_road"] & streets["car_ok"])
    lines = streets["geometry"].to_numpy()[roads]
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
    on = np.full(len(points), -1)
    on[best["sensor"]] = best["road"]
    return on


def bologna_sensors() -> pd.DataFrame:
    """Cars on an average day at each sensor, over the days it worked. Lanes are added up."""
    table = pd.read_parquet(BOLOGNA / f"spire-{ITALIAN_YEAR}.parquet")
    worked = pd.read_parquet(BOLOGNA / f"accuratezza-{ITALIAN_YEAR}.parquet")
    hour = re.compile(r"\d\d_\d\d_\d\d")
    parts = worked[[c for c in worked if hour.match(c)]]
    worked = pd.DataFrame({
        "data": worked["data_2"].astype(str), "codice_spira": worked["codice_spira_2"],
        "worked": parts.apply(lambda c: pd.to_numeric(c.str.rstrip("%"))).mean(axis=1),
    }).drop_duplicates(["data", "codice_spira"])  # fmt: skip
    table = table.assign(
        data=table["data"].astype(str), day=table[[c for c in table if hour.match(c)]].sum(axis=1)
    ).merge(worked, on=["data", "codice_spira"])
    table = table[table["worked"] >= WORKING]
    each = table.groupby("id_uni").agg(
        days=("data", "nunique"), one_way_cars=("day", "mean"), street=("nome_via", "first"),
        start=("nodo_da", "first"), end=("nodo_a", "first"), angle=("angolo", "first"),
        lon=("longitudine", "first"), lat=("latitudine", "first"),
    ).reset_index()  # fmt: skip
    each = each[(each["days"] >= FULL_YEAR) & (each["one_way_cars"] > 0)].reset_index(drop=True)
    at = gpd.points_from_xy(each["lon"], each["lat"], crs=4326)
    each = gpd.GeoDataFrame(each, geometry=at).to_crs(REGIONS["bologna-modena"].projection)
    # Lanes of one road are counted apart: the same way along the same stretch, side by side.
    lane = np.arange(len(each))
    for rows in each.groupby(["start", "end"]).groups.values():
        for n, b in enumerate(rows):
            for a in rows[:n]:
                turn = abs((each["angle"][a] - each["angle"][b] + 180) % 360 - 180)
                if turn <= SAME_WAY and each.geometry[a].distance(each.geometry[b]) <= LANES_M:
                    lane[b] = lane[a]
                    break
    cars = each.groupby(lane)["one_way_cars"].sum()
    return each.groupby(lane).head(1).assign(one_way_cars=cars).reset_index(drop=True)


def on_named_streets(found: gpd.GeoDataFrame, streets: pd.DataFrame) -> np.ndarray:
    """The nearest street within reach whose name says nothing else than the sensor's, or -1."""
    roads = np.flatnonzero(
        streets["is_road"] & streets["car_ok"] & (streets["name"].fillna("") != "")
    )
    lines, points = streets["geometry"].to_numpy()[roads], found.geometry.to_numpy()
    i, j = shapely.STRtree(lines).query(points, predicate="dwithin", distance=NEAR_M)
    pairs = pd.DataFrame({"sensor": i, "road": j, "gap": shapely.distance(points[i], lines[j])})
    label = [words(name) for name in found["street"]]
    own = {name: words(name) for name in set(streets["name"].to_numpy()[roads[j]])}
    own = [own[name] for name in streets["name"].to_numpy()[roads[pairs["road"]]]]
    same = [
        bool(label[a] & b) and (label[a] <= b or b <= label[a])
        for a, b in zip(pairs["sensor"], own, strict=True)
    ]
    best = pairs[same].sort_values("gap").drop_duplicates("sensor")
    on = np.full(len(found), -1)
    on[best["sensor"]] = roads[best["road"]]
    return on


def emilia_romagna() -> gpd.GeoDataFrame:
    """The region's stations on numbered roads: cars a day both ways, over the days counted."""
    with zipfile.ZipFile(EMILIA_ROMAGNA / f"mts-{ITALIAN_YEAR}.zip") as files:
        months = pd.read_csv(
            files.open("RilevazioniPerPostazione.csv"),
            sep=";",
            thousands=".",
            decimal=",",
            encoding="latin1",
        )
    days = pd.to_numeric(months["Giorni Validi"])
    months = months.assign(days=days, passed=pd.to_numeric(months["TGM - Totale"]) * days)
    found = months.groupby("Postazione")[["days", "passed"]].sum()
    found = found[found["days"] >= FULL_YEAR]
    roads = pd.read_csv(EMILIA_ROMAGNA / "anagrafica.csv").drop_duplicates("POSTAZIONE")
    roads = roads.set_index("POSTAZIONE")
    kind = roads["PROPRIETA' STRADA"].map({"Strada statale": "SS", "Strada provinciale": "SP"})
    places = pd.read_csv(EMILIA_ROMAGNA / "coordinate.csv").set_index("NAME")
    # Some lists end the number of a former state road with an R, and others don't.
    number = roads["NUMERO STRADA"].astype(str).str.replace(r" ?R$", "", regex=True)
    found = found.assign(route=kind + number).join(places)
    found = found.dropna(subset=["route", "LONG_WGS84"])
    at = gpd.points_from_xy(found["LONG_WGS84"], found["LAT_WGS84"], crs=4326)
    return gpd.GeoDataFrame(
        found.assign(cars=found["passed"] / found["days"]), geometry=at
    ).reset_index(names="ident")


def bologna(region: str, streets: pd.DataFrame) -> pd.DataFrame:
    """The region's stations and the city's sensors, each with its street, or -1.

    A sensor's cars are doubled, as in Bordeaux.
    """
    stations = emilia_romagna().to_crs(REGIONS[region].projection)
    refs = route_numbers(region).str.replace(r"(?<=\d) ?R(?=;|$)", "", regex=True)
    stations = stations.assign(on=match(stations, streets, refs), source="region's stations")
    sensors = bologna_sensors()
    sensors = sensors.assign(
        on=on_named_streets(sensors, streets), cars=2 * sensors["one_way_cars"],
        ident=sensors["id_uni"], source="city's sensors",
    )  # fmt: skip
    both = pd.concat([stations, sensors], ignore_index=True)
    return both[["ident", "source", "cars", "on", "geometry"]].assign(year=ITALIAN_YEAR)


def middle_of_range(text: str) -> float:
    """'4 000 à 5 000 véh/j' is 4,500 cars, and 'Inférieur à 500 véh/j' is 250."""
    numbers = [float(re.sub(r"\D", "", n)) for n in re.findall(r"\d[\d\s]*", str(text))]
    if len(numbers) == 2:
        return sum(numbers) / 2
    if len(numbers) == 1 and re.match(r"\s*inf", str(text), re.IGNORECASE):
        return numbers[0] / 2
    return np.nan


def maine_et_loire() -> gpd.GeoDataFrame:
    """Ranges of cars a day on sections of departmental road, each at the section's middle."""
    table = gpd.read_file(MAINE_ET_LOIRE / "sections.geojson").to_crs(2154)
    table = table.dropna(subset=["axe"]).reset_index(drop=True)
    table = table.assign(
        cars=[middle_of_range(text) for text in table["niveau_trafic"]], ident=table.index,
        route=table["axe"].str.replace(r"^\d+ ", "", regex=True), year=MAINE_ET_LOIRE_YEAR,
        geometry=shapely.line_interpolate_point(longest(table.geometry), 0.5, normalized=True),
    )  # fmt: skip
    return table[table["cars"] > 0].reset_index(drop=True)


def longest(shapes) -> np.ndarray:
    """The longest line of each shape."""
    return np.array([max(getattr(s, "geoms", [s]), key=lambda line: line.length) for s in shapes])


def loiret() -> gpd.GeoDataFrame:
    """The latest count at each place that the department really counted."""
    tables = []
    for year in LOIRET_YEARS:
        table = gpd.read_file(f"zip://{LOIRET}/points-{year}.zip!TRAFIC_POINT_{year}.shp")
        tables.append(table.rename(columns=str.lower).to_crs(2154))
    table = pd.concat(tables, ignore_index=True)
    table = table.assign(
        cars=table["mja_tv"].astype(float), year=table["cptge_year"].astype(int),
        route=table["route"].str.replace(r"^\d+ ", "", regex=True),
        ident=table["nom_site"].str.split("_").str[:2].str.join("_"),
    )  # fmt: skip
    use = table["value_type"].eq("Comptée") & (table["cars"] > 0) & (table["year"] >= SINCE)
    table = table[use & ~table["year"].isin(PANDEMIC)]
    return table.sort_values("year").drop_duplicates("ident", keep="last").reset_index(drop=True)


def angers() -> gpd.GeoDataFrame:
    """Weeks of counting in the city, as cars on an average day, at the middle of each stretch."""
    table = gpd.read_file(ANGERS / "latest.geojson").to_crs(2154)
    one_way = table["sens_uniq"].eq("OUI")
    table = table.assign(
        cars=table["tmjo_tv_2_sens"].astype(float) * ALL_DAYS * np.where(one_way, 2, 1),
        year=pd.to_numeric(table["s1_annee"], errors="coerce"), ident=table["cptr_alm"],
        geometry=shapely.line_interpolate_point(longest(table.geometry), 0.5, normalized=True),
    )  # fmt: skip
    use = (table["cars"] > 0) & (table["year"] >= SINCE) & ~table["year"].isin(PANDEMIC)
    return table[use].reset_index(drop=True)


def loire(region: str, streets: pd.DataFrame) -> pd.DataFrame:
    """Two departments' counts and the city of Angers', each with its street, or -1."""
    refs = route_numbers(region)
    parts = [
        table.assign(on=match(table, streets, refs), source=source)
        for table, source in ((maine_et_loire(), "Maine-et-Loire"), (loiret(), "Loiret"))
    ]
    city = angers()
    parts.append(city.assign(on=clearly_on(city.geometry.to_numpy(), streets), source="Angers"))
    both = pd.concat(parts, ignore_index=True)
    both["ident"] = both["source"] + " " + both["ident"].astype(str)
    return both[["ident", "source", "cars", "on", "year", "geometry"]]


CITIES = {
    "gironde": bordeaux,
    "ille-et-vilaine": rennes,
    "bologna-modena": bologna,
    "loire-valley": loire,
}
# Here some counts are on numbered roads, often without a name.
NUMBERED = ("bologna-modena", "loire-valley")


def published(region: str, streets: pd.DataFrame) -> np.ndarray:
    """Cars a day in both directions on streets that a sensor reaches, NaN elsewhere."""
    found = CITIES[region](region, streets)
    found = found[found["on"] >= 0]
    names = streets.drop_duplicates("way").set_index("way")["name"].fillna("")
    if region in NUMBERED:
        numbers = names.index.map(route_numbers(region)).fillna("")
        names = (names + ";" + numbers).str.strip(";")
    # A counted street without a name goes by its way, so its count stays on that way.
    counted = names.index.isin(streets["way"].to_numpy()[found["on"]]) & (names == "")
    names = names.mask(counted, "way " + names.index.astype(str))
    cars, _ = spread(streets, found["on"].to_numpy(), found["cars"].to_numpy(), names)
    return np.where(streets["car_ok"], cars, np.nan)
