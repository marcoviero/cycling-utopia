"""Score 5 km cells across a state with the frozen ride search.

Run after state.py:
  uv run python -m cycling_utopia.search california known    check 1, the places already scored
  uv run python -m cycling_utopia.search california first    6 homes in every cell
  uv run python -m cycling_utopia.search california check    150 random cells, scored in full
  uv run python -m cycling_utopia.search california second   the best 450 cells or more, scored in full
  uv run python -m cycling_utopia.search california lived-in the same for the best 300 cells
                                                             with at least 5,000 people

Add -gravel to first, second or lived-in for riders who don't mind gravel. Without it, rides stay
on pavement. Run surface.py first, which says which roads are which.

After a change to how rides are combined, `search california rescore first second` scores the
finished cells of those passes again from their saved rides. Don't name a pass that is running.

Finished cells are kept, so it can be stopped and started again.
"""

import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer
from scipy.spatial import cKDTree

from cycling_utopia.areas import INTERIM, NETWORK_RADIUS_M, RAW, get_area
from cycling_utopia.build import PROCESSED, find_rides
from cycling_utopia.country import REGIONS, UNITED_STATES, Country
from cycling_utopia.hexes import connected
from cycling_utopia.network import Network
from cycling_utopia.rides import N_RIDES, score_doors
from cycling_utopia.score import RIDE_MIX, WEIGHTS, misery_factor, total_scores
from cycling_utopia.state import new_weather, part_of
from cycling_utopia.state_roads import PROJECTION
from cycling_utopia.traffic import LEVELS

CELL_WIDTH_M = 5_000  # flat side to flat side
MIN_JUNCTIONS = 10
FIRST_DOORS, FULL_DOORS = 6, 30
SECOND_PASS_CELLS, CHECK_CELLS = 450, 150
LIVED_IN_HOME_M, LIVED_IN_HOME_PEOPLE = 300, 10  # who must live near a home on a country lane
WIDER_SECOND_PASS = {"pennsylvania": 600}  # where check 2 failed at the usual number
UNLUCKY_HOMES = 2  # of the first pass's six, with no ride at all
LIVED_IN_PEOPLE, LIVED_IN_CELLS = 5_000, 300
TILE_M = 50_000
WORKERS = 8
SAVED_RIDES = {"oregon": 3}  # rides kept per home and length, where it isn't MORE_RIDES
MORE_RIDES = 7  # the score uses three; the rest are to see whether counting more would help
KNOWN = {
    "california": {"woodside": 0.87, "pasadena": 0.60, "san-fernando-valley": 0.34},
    "oregon": {"portland": 0.49},
    "georgia": {"atlanta": 0.53},
}
KNOWN_CORE_M = 4_000
GRAVEL = "-gravel"  # ends the name of a pass that may use gravel roads


def hex_of(x, y, width: float = CELL_WIDTH_M) -> np.ndarray:
    """Axial (q, r) of the pointy-topped hexagon that holds each point."""
    r = np.asarray(y) / (width * np.sqrt(3) / 2)
    q = np.asarray(x) / width - r / 2
    s = -q - r
    rq, rr, rs = np.round(q), np.round(r), np.round(s)
    dq, dr, ds = abs(rq - q), abs(rr - r), abs(rs - s)
    fix_q = (dq > dr) & (dq > ds)
    fix_r = ~fix_q & (dr > ds)
    return np.column_stack([np.where(fix_q, -rr - rs, rq), np.where(fix_r, -rq - rs, rr)]).astype(
        int
    )


def hex_centre(q, r, width: float = CELL_WIDTH_M) -> tuple:
    return (np.asarray(q) + np.asarray(r) / 2) * width, np.asarray(r) * width * np.sqrt(3) / 2


def touching(nodes: pd.DataFrame, streets: pd.DataFrame, kinds: frozenset) -> np.ndarray:
    """Which junctions are on a public street of one of these kinds."""
    chosen = streets["highway"].isin(kinds) & streets["public"]
    result = np.zeros(len(nodes), bool)
    result[streets.loc[chosen, ["u", "v"]].to_numpy().ravel()] = True
    return result


def people_close_by(nodes: pd.DataFrame, rows: np.ndarray) -> np.ndarray:
    """People living near each of some junctions."""
    at, people = nodes[["x", "y"]].to_numpy(), nodes["population"].to_numpy(float)
    lived_in = np.flatnonzero(people > 0)
    near = cKDTree(at[lived_in]).query_ball_point(at[rows], LIVED_IN_HOME_M)
    return np.array([people[lived_in[found]].sum() for found in near])


def possible_homes(
    nodes: pd.DataFrame, streets: pd.DataFrame, country: Country = UNITED_STATES
) -> np.ndarray:
    """Connected junctions of public residential streets: the statewide version of pick_doors."""
    on_residential = touching(nodes, streets, country.home_streets)
    if country.lived_in_home_streets:
        lanes = touching(nodes, streets, country.lived_in_home_streets) & ~on_residential
        lanes = np.flatnonzero(lanes)
        on_residential[lanes[people_close_by(nodes, lanes) >= LIVED_IN_HOME_PEOPLE]] = True
    ends = streets.loc[streets["is_road"], ["u", "v"]].to_numpy().ravel()
    legs = np.bincount(ends, minlength=len(nodes))
    ok = (streets["paved"] & streets["public"] & streets["bike_ok"]).to_numpy(bool)
    two_way = ok & ~streets["oneway"].to_numpy(bool)
    u, v = streets["u"].to_numpy(), streets["v"].to_numpy()
    joined = connected(np.r_[u[ok], v[two_way]], np.r_[v[ok], u[two_way]], len(nodes))
    return np.flatnonzero(on_residential & (legs >= 3) & joined)


def in_region(state: str, nodes: pd.DataFrame) -> np.ndarray:
    """Which junctions are inside the region, where its roads reach further than it does."""
    region = REGIONS[state]
    if region.departments:
        codes = list(region.departments)
        shapes = gpd.read_file(RAW / "france/departments.geojson").set_index("code")
    elif region.provinces:
        codes = list(region.provinces)
        shapes = gpd.read_file(next((RAW / "italy").glob("Com*_WGS84.shp"))).set_index("COD_PROV")
    elif region.spanish_provinces:
        codes = list(region.spanish_provinces)
        shapes = gpd.read_file(RAW / "spain/provinces.geojson").set_index("code")
    elif region.portuguese:
        codes = list(region.portuguese)
        shapes = gpd.read_file(RAW / "portugal/areas.geojson").set_index("code")
    elif region.istat:
        codes = [region.istat]
        shapes = gpd.read_file(next((RAW / "italy").glob("Reg*_WGS84.shp"))).set_index("COD_REG")
    else:
        return np.ones(len(nodes), bool)
    outline = shapes.to_crs(PROJECTION[state]).geometry.loc[codes].union_all()
    shapely.prepare(outline)
    return shapely.contains_xy(outline, nodes["x"].to_numpy(), nodes["y"].to_numpy())


def prepare(state: str) -> None:
    """Split the state's roads into tiles that load quickly, and list the cells."""
    folder = INTERIM / state
    tiles = folder / "tiles"
    if (folder / "cells.parquet").exists():
        return
    tiles.mkdir(exist_ok=True)
    streets = pd.read_parquet(folder / "ready-streets.parquet")
    streets = streets.drop(columns=["geometry", "name"])
    surface = pd.read_parquet(folder / "surface.parquet")
    streets["paved"], streets["gravel"] = surface["paved"], surface["gravel"]
    streets["surface_guessed"] = surface["source"].eq("estimate")
    nodes = pd.read_parquet(folder / "ready-nodes.parquet")
    homes = possible_homes(nodes, streets, REGIONS[state].country)
    homes = homes[in_region(state, nodes.iloc[homes])]
    q, r = hex_of(nodes["x"], nodes["y"]).T
    people = pd.DataFrame({"q": q, "r": r, "people": nodes["population"]})
    people = people.groupby(["q", "r"])["people"].sum()
    count = pd.DataFrame({"q": q[homes], "r": r[homes]}).value_counts().rename("junctions")
    cells = pd.concat([people, count], axis=1).fillna(0).reset_index()
    cells["x"], cells["y"] = hex_centre(cells["q"], cells["r"])
    to_degrees = Transformer.from_crs(PROJECTION[state], 4326, always_xy=True)
    cells["lon"], cells["lat"] = to_degrees.transform(cells["x"], cells["y"])
    pd.DataFrame({"node": homes, "q": q[homes], "r": r[homes]}).to_parquet(folder / "homes.parquet")
    spot = np.floor(streets[["mx", "my"]].to_numpy() / TILE_M).astype(int)
    for (i, j), rows in pd.DataFrame(spot).groupby([0, 1]).indices.items():
        streets.iloc[rows].to_parquet(tiles / f"{i}_{j}.parquet")
    cells.to_parquet(folder / "cells.parquet")


_nodes: dict[str, pd.DataFrame] = {}


def roads_near(
    state: str, x: float, y: float, gravel: bool = False, radius: float = NETWORK_RADIUS_M
) -> Network:
    """The network within a radius of a point, as an area's own network would have it.

    With `gravel`, gravel roads count as rideable too.
    """
    folder = INTERIM / state
    if state not in _nodes:
        _nodes[state] = pd.read_parquet(folder / "ready-nodes.parquet")
    low = np.floor((np.array([x, y]) - radius) / TILE_M).astype(int)
    high = np.floor((np.array([x, y]) + radius) / TILE_M).astype(int)
    files = [
        folder / "tiles" / f"{i}_{j}.parquet"
        for i in range(low[0], high[0] + 1)
        for j in range(low[1], high[1] + 1)
    ]
    # `row` is a street's place in ready-streets.parquet, where its line is kept.
    tiles = [pd.read_parquet(f).rename_axis("row").reset_index() for f in files if f.exists()]
    streets = pd.concat(tiles, ignore_index=True)
    streets = streets[np.hypot(streets["mx"] - x, streets["my"] - y) <= radius]
    if gravel:
        streets = streets.assign(paved=streets["paved"] | streets["gravel"])
    whole = Network.__new__(Network)  # skip copying four million nodes
    whole.nodes, whole.streets = _nodes[state], streets
    return part_of(whole, np.arange(len(streets)))


def score_homes(
    state, x, y, homes: np.ndarray, levels, gravel: bool = False, most: int = N_RIDES
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Rides and scores for some homes, given as statewide node numbers."""
    network = roads_near(state, x, y, gravel)
    own = pd.Series(np.arange(network.n_nodes), index=network.nodes["node_id"])
    doors = own.loc[homes].to_numpy()
    rides = pd.concat(
        [
            find_rides(network, doors, level, ride_m, most)
            for level in levels
            for ride_m in RIDE_MIX
        ],
        ignore_index=True,
    )
    if "door" not in rides:  # no home found any ride at all
        rides = pd.DataFrame(columns=["door", "ride_m", "rank", "value", "traffic"])
    scores = pd.concat(
        [score_doors(rides[rides["traffic"] == level], doors).assign(traffic=level)
         for level in levels]
    )  # fmt: skip
    number = network.nodes["node_id"].to_numpy()
    for table in (rides, scores):
        table["door"] = number[table["door"].astype(int)]
    return rides, scores


def score_cell(state: str, q: int, r: int, x: float, y: float, pass_name: str) -> None:
    homes = pd.read_parquet(
        INTERIM / state / "homes.parquet", filters=[("q", "==", q), ("r", "==", r)]
    )["node"].to_numpy()
    step, gravel = pass_name.removesuffix(GRAVEL), pass_name.endswith(GRAVEL)
    n, salt = (FIRST_DOORS, 1) if step == "first" else (FULL_DOORS, 2)
    rng = np.random.default_rng([salt, q + 10_000, r + 10_000])
    chosen = rng.choice(homes, min(n, len(homes)), replace=False)
    levels = ("middle",) if step in ("first", "check") else LEVELS
    rides, scores = score_homes(
        state, x, y, chosen, levels, gravel, SAVED_RIDES.get(state, MORE_RIDES)
    )
    folder = PROCESSED / state / pass_name
    rides.assign(q=q, r=r).to_parquet(folder / f"rides-{q}_{r}.parquet")
    scores.assign(q=q, r=r).to_parquet(folder / f"scores-{q}_{r}.parquet")


def rescore_cell(scores_file: Path) -> None:
    """Score a finished cell's homes again from their saved rides."""
    old = pd.read_parquet(scores_file)
    rides = pd.read_parquet(scores_file.with_name(scores_file.name.replace("scores", "rides", 1)))
    new = pd.concat(
        [score_doors(rides[rides["traffic"] == level], own["door"]).assign(traffic=level)
         for level, own in old.groupby("traffic", sort=False)]
    )  # fmt: skip
    new = new.assign(q=old["q"].iloc[0], r=old["r"].iloc[0])[list(old.columns)]
    part = scores_file.with_suffix(".part")
    new.to_parquet(part)
    part.replace(scores_file)


def with_weather(rides: pd.DataFrame, weather: pd.Series) -> pd.DataFrame:
    """Saved rides with the weather their home has now. It is the same for every ride of a home,
    so the order of a home's rides can't change."""
    if rides.empty:
        return rides
    rides = rides.assign(rideable_days=weather.loc[rides["door"]].to_numpy())
    parts = {name: rides[name].to_numpy(float) for name in WEIGHTS}
    return rides.assign(value=total_scores(parts) * misery_factor(rides["miserable_share"]))


def reweather(state: str, passes: list[str]) -> None:
    """Put new weather into a finished region's rides and scores, without searching again."""
    new_weather(state)
    # A home's number is its row among the junctions.
    weather = pd.read_parquet(INTERIM / state / "ready-nodes.parquet", columns=["weather"])[
        "weather"
    ].reset_index(drop=True)
    for name in passes:
        for path in sorted((PROCESSED / state / name).glob("rides-*.parquet")):
            part = path.with_suffix(".part")
            with_weather(pd.read_parquet(path), weather).to_parquet(part)
            part.replace(path)
    rescore(state, passes)


def rescore(state: str, passes: list[str]) -> None:
    files = [f for p in passes for f in sorted((PROCESSED / state / p).glob("scores-*.parquet"))]
    with ProcessPoolExecutor(WORKERS, mp_context=get_context("spawn")) as pool:
        list(pool.map(rescore_cell, files, chunksize=20))
    print(f"{len(files)} cells scored again")


def home_scores(state: str, pass_name: str) -> pd.DataFrame:
    """One row per home and traffic level."""
    files = sorted((PROCESSED / state / pass_name).glob("scores-*.parquet"))
    return pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)


def summary(state: str, pass_name: str) -> pd.DataFrame:
    """Median score and components per cell and traffic level."""
    table = home_scores(state, pass_name)
    return table.drop(columns="door").groupby(["q", "r", "traffic"]).median().reset_index()


def choose_cells(state: str, pass_name: str) -> pd.DataFrame:
    cells = pd.read_parquet(INTERIM / state / "cells.parquet")
    cells = cells[cells["junctions"] >= MIN_JUNCTIONS]
    step = pass_name.removesuffix(GRAVEL)
    if step == "check":
        return cells.sample(min(CHECK_CELLS, len(cells)), random_state=1)
    if step == "first":
        return cells
    first_name = pass_name.replace(step, "first")
    cells = cells.merge(summary(state, first_name)[["q", "r", "total"]])
    if step == "second":
        chosen = cells.nlargest(WIDER_SECOND_PASS.get(state, SECOND_PASS_CELLS), "total")
    elif step == "lived-in":
        cells = cells[cells["people"] >= LIVED_IN_PEOPLE]
        chosen = lived_in(cells)
    else:
        raise ValueError(f"unknown pass: {pass_name}")
    homes = home_scores(state, first_name).merge(cells[["q", "r"]])
    extra = unlucky(homes, chosen["total"].min()).merge(cells, on=["q", "r"])
    return pd.concat([chosen, extra]).drop_duplicates(["q", "r"]).drop(columns="total")


def unlucky(homes: pd.DataFrame, cut: float) -> pd.DataFrame:
    """Cells where several homes had no ride at all, but the others reach the cut.

    With six homes, three on cut-off roads can hide a good cell. Thirty homes will tell.
    """
    stuck = homes["total"] == 0
    many = homes.assign(stuck=stuck).groupby(["q", "r"])["stuck"].sum() >= UNLUCKY_HOMES
    others = homes[~stuck].groupby(["q", "r"])["total"].median() >= cut
    both = many & others.reindex(many.index, fill_value=False)
    return both[both].reset_index()[["q", "r"]]


def lived_in(cells: pd.DataFrame) -> pd.DataFrame:
    """The best cells among those where enough people live."""
    return cells[cells["people"] >= LIVED_IN_PEOPLE].nlargest(LIVED_IN_CELLS, "total")


def run_pass(state: str, pass_name: str) -> None:
    folder = PROCESSED / state / pass_name
    folder.mkdir(parents=True, exist_ok=True)
    cells = choose_cells(state, pass_name)
    todo = [
        c
        for c in cells.sort_values(["y", "x"]).itertuples()
        if not (folder / f"scores-{c.q}_{c.r}.parquet").exists()
    ]
    print(f"{pass_name}: {len(cells)} cells, {len(todo)} to do", flush=True)
    start, failed = time.time(), []
    with ProcessPoolExecutor(WORKERS, mp_context=get_context("spawn")) as pool:
        tasks = {
            pool.submit(score_cell, state, c.q, c.r, c.x, c.y, pass_name): (c.q, c.r) for c in todo
        }
        for done, task in enumerate(as_completed(tasks), 1):
            if error := task.exception():
                failed.append(tasks[task])
                print(f"FAILED {tasks[task]}: {error!r}", flush=True)
            if done % 50 == 0 or done == len(todo):
                spent = time.time() - start
                left = spent / done * (len(todo) - done) / 60
                print(f"  {done}/{len(todo)}, {spent:.0f} s, {left:.0f} min left", flush=True)
    if failed:
        raise SystemExit(f"{len(failed)} cells failed; run again to retry")


def score_known(state: str, name: str) -> float:
    """A place already scored, again, from the statewide roads."""
    area = get_area(name)
    x, y = Transformer.from_crs(4326, PROJECTION[state], always_xy=True).transform(
        area.lon, area.lat
    )
    nodes = pd.read_parquet(INTERIM / state / "ready-nodes.parquet", columns=["x", "y"])
    homes = pd.read_parquet(INTERIM / state / "homes.parquet")["node"].to_numpy()
    at = nodes.to_numpy()[homes]
    homes = homes[np.hypot(at[:, 0] - x, at[:, 1] - y) <= KNOWN_CORE_M]
    chosen = np.random.default_rng(0).choice(homes, FULL_DOORS, replace=False)
    _, scores = score_homes(state, x, y, chosen, ("middle",))
    return scores["total"].median()


def check_known(state: str) -> None:
    known = KNOWN[state]
    with ProcessPoolExecutor(3, mp_context=get_context("spawn")) as pool:
        found = list(pool.map(score_known, [state] * len(known), known))
    for (name, official), new in zip(known.items(), found, strict=True):
        close = "ok" if abs(new - official) <= 0.05 else "TOO FAR"
        print(f"{name}: official {official:.2f}, statewide {new:.3f}  {close}")
    print("same order:", list(np.argsort(found)[::-1]) == list(range(len(known))))


if __name__ == "__main__":
    state_name, step, *passes = sys.argv[1:]
    if step == "rescore":
        rescore(state_name, passes)
    elif step == "reweather":
        reweather(state_name, passes)
    else:
        prepare(state_name)
        check_known(state_name) if step == "known" else run_pass(state_name, step)
