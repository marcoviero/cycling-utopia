"""Piedmont's own road map: cars a day and surface, by stretch of road. See "Piedmont" in the spec.

In data/raw/piedmont-svr: "Dati SVR 2023 su elemento stradale BDTRE", Regione Piemonte (CC BY 4.0).
Cars a day come from a traffic model corrected by the region's sensors, and cover 110,000 of the
525,000 stretches. Paved or not is given for all of them.

Run after state_roads.py:
  uv run python -m cycling_utopia.piedmont        how the French traffic settings compare with it
"""

import numpy as np
import pandas as pd
import pyogrio
import shapely

from cycling_utopia.areas import INTERIM, RAW
from cycling_utopia.country import REGIONS
from cycling_utopia.state import add_people_and_trips, load_roads
from cycling_utopia.traffic import FLOW_RANGE, LEVELS, base_class, table_traffic
from cycling_utopia.traffic_check import MINOR, report

REGION = "piedmont"
NEAR_M, SAME_WAY = 15, np.cos(np.radians(30))
AT = (0.2, 0.5, 0.8)  # where along a street its stretch is looked for


def stretches() -> pd.DataFrame:
    """Every stretch on the region's map: its line, cars a day, one-way or not, and surface."""
    path = next((RAW / "piedmont-svr").glob("*.gpkg"))
    wanted = ["cod_el_str_fon", "mfwl_dir_a", "mfwl_dir_b", "mfw_sum"]
    table = pyogrio.read_dataframe(path, columns=wanted)
    return pd.DataFrame({
        "geometry": table.geometry.to_numpy(), "cars": table["mfw_sum"],
        "one_way": table["mfwl_dir_a"].isna() ^ table["mfwl_dir_b"].isna(),
        "paved": table["cod_el_str_fon"] == "01",
    })  # fmt: skip


def heading(lines: np.ndarray, along: np.ndarray) -> np.ndarray:
    """The direction of each line around a point on it, given as a distance along it."""
    length = shapely.length(lines)
    a = shapely.line_interpolate_point(lines, np.maximum(along - 5, 0))
    b = shapely.line_interpolate_point(lines, np.minimum(along + 5, length))
    way = np.column_stack(
        [shapely.get_x(b) - shapely.get_x(a), shapely.get_y(b) - shapely.get_y(a)]
    )
    return way / np.maximum(np.hypot(*way.T), 1e-9)[:, None]


def same_road(lines: np.ndarray, others: np.ndarray) -> np.ndarray:
    """For each street, the stretch that most of it runs along, or -1.

    The nearest stretch of any kind counts, so that a side street isn't given the main road's cars.
    """
    street = np.repeat(np.arange(len(lines)), len(AT))
    along = np.tile(AT, len(lines)) * shapely.length(lines)[street]
    points = shapely.line_interpolate_point(lines[street], along)
    i, j = shapely.STRtree(others).query_nearest(points, max_distance=NEAR_M, all_matches=False)
    where = shapely.line_locate_point(others[j], points[i])
    turn = (heading(lines[street[i]], along[i]) * heading(others[j], where)).sum(axis=1)
    fits = np.abs(turn) >= SAME_WAY
    votes = pd.DataFrame({"street": street[i[fits]], "stretch": j[fits]}).value_counts()
    # At least two of the three places must lie along a stretch. Take the most common one.
    votes = votes.reset_index()
    total = votes.groupby("street")["count"].sum()
    best = votes.drop_duplicates("street").set_index("street")["stretch"]
    result = np.full(len(lines), -1)
    result[best.index] = np.where(total.reindex(best.index) >= 2, best, -1)
    return result


def matched(streets: pd.DataFrame) -> pd.DataFrame:
    """Cars a day in both directions, and "paved" or "gravel", for each street. NaN if unknown."""
    path = INTERIM / REGION / "own-map.parquet"
    if path.exists():
        return pd.read_parquet(path)
    lines = streets["geometry"].to_numpy()
    if len(lines) and isinstance(lines[0], bytes):
        lines = shapely.from_wkb(lines)
    table, road = stretches(), streets["is_road"].to_numpy(bool)
    on = np.full(len(streets), -1)
    on[road] = same_road(lines[road], table["geometry"].to_numpy())
    found = on >= 0
    cars = np.where(found, table["cars"].to_numpy(float)[on], np.nan)
    # Each side of a divided road is a stretch of its own, with its own cars.
    half = table["one_way"].to_numpy(bool)[on] & streets["oneway"].to_numpy(bool)
    paved = table["paved"].to_numpy(bool)[on]
    result = pd.DataFrame({
        "cars": np.where(half, 2 * cars, cars),
        "surface": np.where(found, np.where(paved, "paved", "gravel"), None), "stretch": on,
    })  # fmt: skip
    result.to_parquet(path)
    return result


def main() -> None:
    network = load_roads(REGION)
    add_people_and_trips(REGION, network)
    s = network.streets
    own = matched(s)
    table = table_traffic(s, REGIONS[REGION].country)["middle"].to_numpy()
    trips = s["flow"].to_numpy() * FLOW_RANGE[LEVELS.index("middle")]
    found = pd.DataFrame({
        "stretch": own["stretch"], "cars": own["cars"], "kind": base_class(s["highway"]),
        "town": s["urban"].astype(bool), "length": s["length"],
        "estimate": np.maximum(table, trips),
    })[s["car_ok"].to_numpy(bool) & own["cars"].gt(0).to_numpy()]  # fmt: skip
    minor = found["kind"].isin(MINOR)
    print(f"{found['length'].sum() / 1000:,.0f} km of streets have cars from the region's map, "
          f"{found.loc[minor, 'length'].sum() / 1000:,.0f} km of them minor")  # fmt: skip
    # The longest street speaks for each stretch.
    one = found.sort_values("length").drop_duplicates("stretch", keep="last")
    print(report(one).round(2).to_string())


if __name__ == "__main__":
    main()
