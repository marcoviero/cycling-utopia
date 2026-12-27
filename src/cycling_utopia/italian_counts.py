"""Traffic counts in Italy, used only to check estimates. See "Italy: Liguria" in the spec.

In data/raw/counts:
  tuscany/            daily files of the regional roads' stations, and where the stations are, from
                      dati.toscana.it (CC BY-SA)
  imperia-1991.csv    cars in the peak hour on small provincial roads, copied from the roads
                      chapter of the province's plan (its page 412): road, summer and winter

Run after state_roads.py for each region:
  uv run python -m cycling_utopia.traffic_check tuscany      the Tuscan stations
  uv run python -m cycling_utopia.italian_counts             the roads around Imperia
"""

import re

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

from cycling_utopia.areas import RAW
from cycling_utopia.country import REGIONS
from cycling_utopia.french_counts import plain, route_numbers
from cycling_utopia.state import add_people_and_trips, load_roads, middles
from cycling_utopia.traffic import FLOW_RANGE, LEVELS, base_class, table_traffic
from cycling_utopia.traffic_check import verdict

IMPERIA = 8  # its number among the provinces
FULL_YEAR = 300  # days with cars counted in both directions
DAY_PER_PEAK_HOUR = 12  # from five state roads counted in the same province in 1998
RENUMBERED = "SP01"  # today that is the old Aurelia highway, which it was not in 1991
FILE_NAME = re.compile(r"(sr\w+?)-p(\d+)-km-?\d+.*_(\d{4})_\w+\.csv")


def yearly(table: pd.DataFrame) -> tuple[int, float]:
    """How many days count both directions, and the mean of those days."""
    ways = [pd.to_numeric(table[f"Totale_{way}"]) for way in ("ascendente", "discendente")]
    both = (ways[0] > 0) & (ways[1] > 0)
    return int(both.sum()), float((ways[0] + ways[1])[both].mean())


def tuscany() -> gpd.GeoDataFrame:
    """Each station's latest full year. The expressway's stations are left out."""
    folder, rows = RAW / "counts/tuscany", []
    for path in sorted(folder.glob("sr*.csv")):
        route, post, year = FILE_NAME.fullmatch(path.name).groups()
        days, cars = yearly(pd.read_csv(path, sep=";", low_memory=False))
        if days >= FULL_YEAR:
            rows.append({"post": int(post), "route": route, "year": int(year), "cars": cars})
    latest = pd.DataFrame(rows).sort_values("year").drop_duplicates("post", keep="last")
    places = gpd.read_file(folder / "Smi_ListaSiti_SR.shp")
    places = places.assign(post=places["Numero"].astype(int))[["post", "SR", "geometry"]]
    found = places.merge(latest, on="post")
    same = "sr" + found["SR"].astype(str).str.lower() == found["route"]
    if not same.all():
        raise ValueError(f"stations on another road than listed: {found[~same]}")
    return found.assign(route=found["route"].str.upper(), place=found["post"].astype(str))


def imperia() -> pd.Series:
    """Cars a day on small roads around Imperia in 1991, by road number."""
    table = pd.read_csv(RAW / "counts/imperia-1991.csv", index_col="road").drop(RENUMBERED)
    return table[["summer", "winter"]].mean(axis=1) * DAY_PER_PEAK_HOUR


def along(estimate: np.ndarray, length: np.ndarray) -> float:
    """The estimate that half of a road's length stays under."""
    order = np.argsort(estimate)
    share = np.cumsum(length[order]) / length.sum()
    return float(estimate[order][np.searchsorted(share, 0.5)])


def compare_imperia() -> pd.DataFrame:
    """One row per counted road: cars a day in 1991, and the middle of today's estimate."""
    region = "liguria"
    network = load_roads(region)
    add_people_and_trips(region, network)
    s = network.streets
    communes = gpd.read_file(next((RAW / "italy").glob("Com*_WGS84.shp")))
    province = communes[communes["COD_PROV"] == IMPERIA].to_crs(REGIONS[region].projection)
    outline = shapely.union_all(province.geometry.to_numpy())
    shapely.prepare(outline)
    refs = s["way"].map(route_numbers(region))
    use = (
        s["is_road"]
        & s["car_ok"]
        & refs.notna()
        & shapely.contains_xy(outline, *middles(network).T)
    )
    s = s[use].assign(road=refs[use].str.split(";")).explode("road", ignore_index=True)
    s["road"] = plain(s["road"])
    table = table_traffic(s, REGIONS[region].country)["middle"]
    s["estimate"] = np.maximum(table, s["flow"] * FLOW_RANGE[LEVELS.index("middle")])
    rows = {}
    for road, cars in zip(plain(imperia().index.to_series()), imperia(), strict=True):
        part = s[s["road"] == road]
        if len(part):
            length = part["length"].to_numpy(float)
            kinds = part.groupby(base_class(part["highway"]))["length"].sum()
            rows[road] = {
                "cars": cars, "estimate": along(part["estimate"].to_numpy(float), length),
                "km": length.sum() / 1000, "kind": kinds.idxmax(),
            }  # fmt: skip
    return pd.DataFrame(rows).T.infer_objects()


if __name__ == "__main__":
    found = compare_imperia()
    print(found.sort_values("cars").round(0).to_string())
    for name, growth in {"as counted": 1, "raised by half": 1.5}.items():
        result = verdict(found["estimate"].to_numpy(float), found["cars"].to_numpy(float) * growth)
        print(name, {k: round(float(v), 2) for k, v in result.items()})
