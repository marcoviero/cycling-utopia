"""Compare estimated traffic with a region's real counts. See "France and Italy" in the spec.

Run after state_roads.py:
  uv run python -m cycling_utopia.traffic_check haute-garonne        how good the estimate is
  uv run python -m cycling_utopia.traffic_check haute-garonne fit    factors on the current settings
"""

import sys

import geopandas as gpd
import numpy as np
import osmium
import pandas as pd
import shapely

from cycling_utopia.areas import INTERIM, RAW
from cycling_utopia.country import REGIONS
from cycling_utopia.state import add_people_and_trips, load_roads
from cycling_utopia.traffic import FLOW_RANGE, LEVELS, base_class, table_traffic

NEAR_M, SINCE = 30, 2012
MINOR = ("tertiary", "unclassified", "residential")
SQUARE_M, FOLDS = 10_000, 5
TRIP_FACTORS = (0.25, 0.35, 0.5, 0.7, 1, 1.4, 2)
TABLE_FACTORS = np.geomspace(0.2, 5, 97)
FEWEST_SITES = 20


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


COUNTS = {
    "haute-garonne": haute_garonne,
    "isere": isere,
    "pyrenees-atlantiques": pyrenees_atlantiques,
}


def sites(region: str) -> gpd.GeoDataFrame:
    """The latest count since 2012 at each place."""
    table = COUNTS[region]().to_crs(REGIONS[region].projection)
    table = table[(table["cars"] > 0) & (table["year"] >= SINCE)]
    latest = table.sort_values("year").drop_duplicates("place", keep="last")
    return latest.reset_index(drop=True)[["route", "cars", "year", "place", "geometry"]]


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


def verdict(estimate: np.ndarray, cars: np.ndarray) -> dict:
    """Typical error: the factor half the sites stay within. Lean: the middle ratio."""
    ratio = np.log(np.maximum(estimate, 1) / cars)
    draws = np.random.default_rng(0).integers(0, len(ratio), (2_000, len(ratio)))
    error = np.exp(np.median(np.abs(ratio)))
    low, high = np.exp(np.quantile(np.median(np.abs(ratio[draws]), axis=1), [0.05, 0.95]))
    return {
        "sites": len(ratio), "error": error, "from": low, "to": high,
        "lean": np.exp(np.median(ratio)), "count": np.median(cars),
        "estimate": np.median(estimate),
    }  # fmt: skip


def compare(region: str) -> pd.DataFrame:
    """One row per matched site: its count and the parts of its estimate."""
    network = load_roads(region)
    add_people_and_trips(region, network)
    s, counts = network.streets, sites(region)
    row = match(counts, s, route_numbers(region))
    print(f"{len(counts):,} sites, {(row >= 0).sum():,} on a road with the same number")
    counts, road = counts[row >= 0], s.iloc[row[row >= 0]].reset_index(drop=True)
    table = table_traffic(road, REGIONS[region].country)
    at = shapely.get_coordinates(counts.geometry.to_numpy())
    return pd.DataFrame({
        "place": counts["place"].to_numpy(), "cars": counts["cars"].to_numpy(),
        "year": counts["year"].to_numpy(), "kind": base_class(road["highway"]).to_numpy(),
        "town": road["urban"].to_numpy(bool), "table": table["middle"].to_numpy(),
        "flow": road["flow"].to_numpy(), "x": at[:, 0], "y": at[:, 1],
        "estimate": np.maximum(table["middle"], road["flow"] * FLOW_RANGE[LEVELS.index("middle")]),
    })  # fmt: skip


def report(found: pd.DataFrame, column: str = "estimate") -> pd.DataFrame:
    """The check on minor roads first, then what lies behind it."""
    minor = found["kind"].isin(MINOR)
    groups = {"minor roads": minor, "bigger roads": ~minor}
    for town in (False, True):
        for kind in ("primary", "secondary", *MINOR):
            where = "town" if town else "country"
            groups[f"{kind}, {where}"] = (found["kind"] == kind) & (found["town"] == town)
    rows = {
        name: verdict(found.loc[m, column].to_numpy(), found.loc[m, "cars"].to_numpy())
        for name, m in groups.items()
        if m.sum() >= 5
    }
    return pd.DataFrame(rows).T


def adjusted(found: pd.DataFrame, trips: float, table: dict) -> np.ndarray:
    """The estimate with other settings. `table` has a factor for each (class, in town)."""
    factor = [table.get(group, 1.0) for group in zip(found["kind"], found["town"], strict=True)]
    return np.maximum(found["table"] * factor, found["flow"] * trips).to_numpy()


def table_factors(found: pd.DataFrame, trips: float) -> dict:
    """For each group of roads, the factor that puts the middle ratio closest to 1."""
    result = {}
    for group, rows in found.groupby(["kind", "town"]):
        if len(rows) < FEWEST_SITES:
            continue
        lean = [
            np.median(np.log(np.maximum(rows["table"] * f, rows["flow"] * trips) / rows["cars"]))
            for f in TABLE_FACTORS
        ]
        result[group] = float(TABLE_FACTORS[np.argmin(np.abs(lean))])
    return result


def fit(found: pd.DataFrame) -> tuple[float, dict]:
    """Trips and table factors with the smallest typical error on minor roads."""
    minor, best = found["kind"].isin(MINOR).to_numpy(), None
    for trips in TRIP_FACTORS:
        table = table_factors(found, trips)
        ratio = np.log(adjusted(found, trips, table) / found["cars"].to_numpy())[minor]
        error = np.median(np.abs(ratio))
        if best is None or error < best[0]:
            best = error, trips, table
    return best[1:]


def held_out(found: pd.DataFrame) -> np.ndarray:
    """Estimates for each site from settings fitted without its 10 km square."""
    squares = np.floor(found[["x", "y"]].to_numpy() / SQUARE_M)
    _, square = np.unique(squares, axis=0, return_inverse=True)
    fold = np.random.default_rng(0).integers(0, FOLDS, square.max() + 1)[square.ravel()]
    result = np.full(len(found), np.nan)
    for f in range(FOLDS):
        result[fold == f] = adjusted(found[fold == f], *fit(found[fold != f]))
    return result


def show_fit(region: str) -> None:
    found = pd.read_parquet(INTERIM / region / "traffic-check.parquet")
    trips, table = fit(found)
    print(f"trips x{trips}, table:", {k: round(v, 2) for k, v in table.items()})
    print("on squares held out:")
    print(report(found.assign(held_out=held_out(found)), "held_out").round(2).to_string())


def main(region: str) -> None:
    found = compare(region)
    found.to_parquet(INTERIM / region / "traffic-check.parquet")
    table = report(found)
    print(table.round(2).to_string())
    minor = found["kind"].isin(MINOR)
    squares = np.floor(found.loc[minor, ["x", "y"]] / SQUARE_M).drop_duplicates()
    print(f"minor roads lie in {len(squares)} squares of 10 km")


if __name__ == "__main__":
    show_fit(sys.argv[1]) if sys.argv[2:] == ["fit"] else main(sys.argv[1])
