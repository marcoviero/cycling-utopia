"""Group a state's best cells into named regions, and run the checks on them.

Run after search.py: uv run python -m cycling_utopia.regions california
"""

import sys

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from cycling_utopia.areas import INTERIM, RAW, ROOT
from cycling_utopia.build import PROCESSED
from cycling_utopia.country import REGIONS
from cycling_utopia.search import GRAVEL, LIVED_IN_PEOPLE, summary
from cycling_utopia.state_roads import PROJECTION

RANKINGS = {  # pass: fewest people in a cell
    "lived-in": LIVED_IN_PEOPLE, "second": 0,
    "lived-in" + GRAVEL: LIVED_IN_PEOPLE, "second" + GRAVEL: 0,
}  # fmt: skip
SHOWN_CELLS, SHOWN_SHARE = 300, 1 / 4  # the best cells that are ranked, whichever is fewer
NEAR_M = 10_000
STATE_CODE = {
    "california": "06",
    "oregon": "41",
    "georgia": "13",
    "washington": "53",
    "pennsylvania": "42",
}
CENSUS = ROOT / "data/raw/census"
CENSUS_DESIGNATED = 2.0  # how much further away an unincorporated place counts as being


def to_plane(state: str) -> Transformer:
    return Transformer.from_crs(4326, PROJECTION[state], always_xy=True)


def nearest_town(state: str, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """The town each point is nearest to, preferring real towns to census-designated ones."""
    region = REGIONS[state]
    if region.country.european:
        if region.departments:
            folder, codes = "france", region.departments
        elif region.spanish_provinces:
            folder, codes = "spain", region.spanish_provinces
        elif region.portuguese:
            folder, codes = "portugal", region.portuguese
        else:
            folder, codes = "italy", (region.istat,)
        lists = [pd.read_json(RAW / f"{folder}/communes-{code}.json") for code in codes]
        towns = pd.concat(lists, ignore_index=True)
        at = np.array([place["coordinates"] for place in towns["centre"]])
        tx, ty = to_plane(state).transform(*at.T)
        distance = np.hypot(np.subtract.outer(x, tx), np.subtract.outer(y, ty))
        return towns["nom"].to_numpy()[distance.argmin(axis=1)]
    towns = pd.read_csv(CENSUS / f"places{STATE_CODE[state]}.txt", sep="\t")
    towns.columns = towns.columns.str.strip()
    county = r"County|(County )?(unified|consolidated) government"
    kind = rf" (city|town|borough|municipality|CDP|{county})( \(balance\))?$"
    names = towns["NAME"].str.replace(kind, "", regex=True).to_numpy()
    tx, ty = to_plane(state).transform(towns["INTPTLONG"], towns["INTPTLAT"])
    far = np.where(towns["NAME"].str.endswith("CDP"), CENSUS_DESIGNATED, 1.0)
    distance = np.hypot(np.subtract.outer(x, tx), np.subtract.outer(y, ty)) * far
    return names[distance.argmin(axis=1)]


def group_neighbors(q: np.ndarray, r: np.ndarray) -> np.ndarray:
    """A region number for each cell. Cells that share a side are in the same region."""
    at = {cell: i for i, cell in enumerate(zip(q.tolist(), r.tolist(), strict=True))}
    pairs = [
        (i, at[a + da, b + db])
        for (a, b), i in at.items()
        for da, db in ((1, 0), (0, 1), (1, -1))
        if (a + da, b + db) in at
    ]
    tail, head = np.array(pairs, int).reshape(-1, 2).T
    links = coo_matrix((np.ones(len(pairs)), (tail, head)), shape=(len(at), len(at)))
    return connected_components(links, directed=False)[1]


def once(cells: pd.DataFrame) -> pd.DataFrame:
    """A cell that two joined areas share keeps the higher of its two scores."""
    if not cells.duplicated(["q", "r"]).any():
        return cells
    best = cells.sort_values("total", ascending=False, kind="stable").drop_duplicates(["q", "r"])
    return best.sort_index(ignore_index=True)


def all_cells(state: str, gravel: bool = False) -> pd.DataFrame:
    """Every scored cell with its first-pass score, and the area it was scored in."""
    found = []
    for area in REGIONS[state].joins or (state,):
        cells = pd.read_parquet(INTERIM / area / "cells.parquet")
        first = summary(area, "first" + GRAVEL * gravel).drop(columns="traffic")
        found.append(cells.merge(first, on=["q", "r"]).assign(area=area))
    return once(pd.concat(found, ignore_index=True))


def fully_scored(area: str, pass_name: str) -> pd.DataFrame:
    """Cells of one area with their score at middle, low and high traffic."""
    scores = summary(area, pass_name)
    middle = scores[scores["traffic"] == "middle"].drop(columns="traffic")
    for level in ("low", "high"):
        other = scores.loc[scores["traffic"] == level, ["q", "r", "total"]]
        middle = middle.merge(other.rename(columns={"total": level}), on=["q", "r"])
    cells = pd.read_parquet(INTERIM / area / "cells.parquet")
    return cells.merge(middle, on=["q", "r"]).assign(area=area)


def ranking(state: str, pass_name: str) -> pd.DataFrame:
    """The best cells by second-pass score, with their regions."""
    areas = REGIONS[state].joins or (state,)
    cells = once(pd.concat([fully_scored(a, pass_name) for a in areas], ignore_index=True))
    scored = (all_cells(state, pass_name.endswith(GRAVEL))["people"] >= RANKINGS[pass_name]).sum()
    shown = min(SHOWN_CELLS, round(scored * SHOWN_SHARE))
    best = cells.nlargest(shown, "total").reset_index(drop=True)
    best["town"] = nearest_town(state, best["x"].to_numpy(), best["y"].to_numpy())
    best["region"] = group_neighbors(best["q"].to_numpy(), best["r"].to_numpy())
    return best


def region_table(best: pd.DataFrame) -> pd.DataFrame:
    """One row per region, best cell first."""
    rows = []
    for number, group in best.groupby("region"):
        group = group.sort_values("total", ascending=False)
        rows.append({
            "region": number, "towns": list(dict.fromkeys(group["town"])),
            "best": group["total"].iloc[0], "median": group["total"].median(),
            "cells": len(group), "people": group["people"].sum(),
        })  # fmt: skip
    return pd.DataFrame(rows).sort_values("best", ascending=False, ignore_index=True)


def cell_income(state: str) -> pd.DataFrame:
    """Median over a cell's homes of the household income of their census tract."""
    code = STATE_CODE[state]
    tracts = pd.read_csv(CENSUS / "b19013.dat", sep="|")
    tracts = tracts[tracts["GEO_ID"].str.startswith("1400000US" + code)]
    income = tracts.set_index(tracts["GEO_ID"].str[9:])["B19013_E001"]
    income = income.where(income > 0)  # large negative numbers mean "not known"
    shapes = gpd.read_file(CENSUS / f"tracts{code}.zip")
    homes = pd.read_parquet(INTERIM / state / "homes.parquet")
    nodes = pd.read_parquet(INTERIM / state / "ready-nodes.parquet", columns=["x", "y"])
    at = nodes.to_numpy()[homes["node"].to_numpy()]
    lon, lat = to_plane(state).transform(at[:, 0], at[:, 1], direction="INVERSE")
    home, tract = shapely.STRtree(shapes.geometry.to_numpy()).query(
        shapely.points(lon, lat), predicate="within"
    )
    found = homes.iloc[home].assign(income=income.reindex(shapes["GEOID"].iloc[tract]).to_numpy())
    return found.groupby(["q", "r"])["income"].median().reset_index()


def income_check(state: str) -> dict:
    cells = all_cells(state).merge(cell_income(state), on=["q", "r"]).dropna(subset="income")
    lived = cells[cells["people"] >= LIVED_IN_PEOPLE]
    parts = ["total", "quiet_riding", "climbing", "scenery", "rideable_days", "flow"]
    return {
        name: {"cells": len(t)} | t[parts].corrwith(t["income"], method="spearman").to_dict()
        for name, t in (("all", cells), ("lived-in", lived))
    }


def expected_places(state: str, cells: pd.DataFrame, best: pd.DataFrame) -> pd.DataFrame:
    """The author's list against a ranking. `cells` holds every cell that could have been in it."""
    path = ROOT / f"docs/expected-{state}.csv"
    if not path.exists():  # no list for this state
        return pd.DataFrame()
    cells = cells.assign(rank=cells["total"].rank(ascending=False))
    top = set(zip(best["q"], best["r"], strict=True))
    listed = pd.read_csv(path)
    x, y = to_plane(state).transform(listed["lon"], listed["lat"])
    rows = []
    for place, px, py in zip(listed.itertuples(), x, y, strict=True):
        near = cells[np.hypot(cells["x"] - px, cells["y"] - py) <= NEAR_M]
        rows.append({
            "place": place.place, "expected": place.expected, "cells": len(near),
            "in_top": sum(c in top for c in zip(near["q"], near["r"], strict=True)),
            "median_rank_share": near["rank"].median() / len(cells),
            "best": near["total"].max(), "quiet": near["quiet_riding"].median(),
        })  # fmt: skip
    return pd.DataFrame(rows)


def found_by_chance(cells: pd.DataFrame, best: pd.DataFrame) -> float:
    """Share of all cells with one of the best within 10 km."""
    at = shapely.points(best["x"], best["y"])
    tree = shapely.STRtree(at)
    hits = tree.query(shapely.points(cells["x"], cells["y"]), predicate="dwithin", distance=NEAR_M)
    return len(np.unique(hits[0])) / len(cells)


def main(state: str) -> None:
    for name, row in (income_check(state) if state in STATE_CODE else {}).items():
        print("income,", name, {k: round(v, 2) for k, v in row.items()})
    for pass_name, people in RANKINGS.items():
        if not (PROCESSED / state / pass_name).exists():
            continue
        everything = all_cells(state, pass_name.endswith(GRAVEL))
        cells = everything[everything["people"] >= people]
        best = ranking(state, pass_name)
        print(f"\n== {pass_name}: {len(cells)} cells, by chance {found_by_chance(cells, best):.2f}")
        table = region_table(best).assign(towns=lambda t: t["towns"].str[:4].str.join(", "))
        print(len(table), "regions\n", table.head(40).round(3).to_string())
        print(expected_places(state, cells, best).round(2).to_string())


if __name__ == "__main__":
    main(*sys.argv[1:])
