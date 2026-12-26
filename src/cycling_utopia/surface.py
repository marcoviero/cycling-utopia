"""Work out which roads are paved: from their tags, from the agencies that own them, or by estimate.

Run after state.py and agency_roads.py:
  uv run python -m cycling_utopia.surface oregon check     how good the estimate is
  uv run python -m cycling_utopia.surface oregon           write the surfaces for a state
"""

import sys

import numpy as np
import osmium
import pandas as pd
import shapely
from scipy.spatial import cKDTree
from sklearn.ensemble import HistGradientBoostingClassifier

from cycling_utopia.areas import INTERIM, RAW
from cycling_utopia.country import REGIONS
from cycling_utopia.osm import PATHS, ROADS, UNPAVED

GRAVEL = {"gravel", "fine_gravel", "compacted", "unpaved", "pebblestone"}
AGENCY = {
    "usfs": {
        "paved": ("AC", "BST", "P", "PCC"), "gravel": ("AGG", "IMP"), "dirt": ("NAT", "CSOIL"),
    },
    "blm": {
        "paved": ("SOLID SURFACE",), "gravel": ("AGGREGATE",), "dirt": ("NATURAL",),
    },
}  # fmt: skip
# Pavement this broken is no better than gravel, or can't be ridden at all.
BROKEN = {"bad"}
RUINED = {"very_bad", "horrible", "very_horrible", "impassable"}
ALONG_M, ALONG_SHARE = 20, 0.8  # how close, and for how much of its length, a road runs along one
BLOCK_M, FOLDS = 10_000, 5
NEIGHBORS = 8
WANTED_PURITY = 0.90
SMALL = ["unclassified", "residential"]
GROUPS = ("town", "bigger country road", "small country road")
CROWD_BANDS = (5, 50)  # people in the square km around a road
EXTRA_TAGS = ("surface", "tracktype", "smoothness", "tiger:reviewed", "tiger:cfcc")


def way_tags(state: str) -> pd.DataFrame:
    """Tags that hint at a road's surface, by way."""
    wanted = ROADS | {f"{r}_link" for r in ROADS} | PATHS
    paths = [
        RAW / f"osm-{name}" / f"{name}-latest.osm.pbf"
        for name in REGIONS[state].extracts or (state,)
    ]
    rows = [
        (way.id, *(way.tags.get(k) for k in EXTRA_TAGS))
        for path in paths
        for way in osmium.FileProcessor(str(path), osmium.osm.WAY).with_filter(
            osmium.filter.KeyFilter("highway")
        )
        if way.tags.get("highway") in wanted
    ]
    return pd.DataFrame(rows, columns=["way", *EXTRA_TAGS]).drop_duplicates("way").set_index("way")


def agency_surface(state: str, lines: np.ndarray) -> np.ndarray:
    """'paved', 'gravel' or 'dirt' for roads that run along an agency's road, else None."""
    result = np.full(len(lines), None, object)
    along = shapely.line_interpolate_point(
        np.repeat(lines, 5), np.tile([0.1, 0.3, 0.5, 0.7, 0.9], len(lines)), normalized=True
    )
    if REGIONS[state].country.european:  # nobody publishes one that has been found
        return result
    for source, kinds in AGENCY.items():
        roads = pd.read_parquet(RAW / "surface" / f"{source}-{state}.parquet")
        code = roads["surface"].fillna("").str.upper()
        kind = np.full(len(roads), None, object)
        for name, starts in kinds.items():
            kind[code.str.startswith(starts)] = name
        roads, kind = roads[kind != None], kind[kind != None]
        tree = shapely.STRtree(shapely.from_wkb(roads["geometry"].to_numpy()))
        point, road = tree.query_nearest(along, max_distance=ALONG_M, all_matches=False)
        votes = pd.DataFrame({"street": point // 5, "kind": kind[road]}).value_counts()
        votes = votes[votes >= ALONG_SHARE * 5].reset_index()
        rows = votes["street"].to_numpy()
        new = result[rows] == None
        result[rows[new]] = votes["kind"].to_numpy()[new]
    return result


def nearby(at: np.ndarray, way: np.ndarray, known: np.ndarray, paved: np.ndarray, rows) -> tuple:
    """Share paved among the nearest roads in `known`, leaving out a road's own way, and how far."""
    source = np.flatnonzero(known)
    distance, found = cKDTree(at[source]).query(at[rows], k=4 * NEIGHBORS, workers=4)
    other = way[source[found]] != way[rows][:, None]
    weight = other * (np.cumsum(other, axis=1) <= NEIGHBORS) / (distance + 100)
    total = weight.sum(axis=1)
    share = (weight * paved[source[found]]).sum(axis=1) / np.maximum(total, 1e-12)
    nearest = np.where(other, distance, np.inf).min(axis=1)
    return np.where(total > 0, share, np.nan), np.where(np.isfinite(nearest), nearest, np.nan)


def described(s: pd.DataFrame, nodes: pd.DataFrame, tags: pd.DataFrame) -> pd.DataFrame:
    """What can be known about each road's surroundings and class, without its surface."""
    name = s["name"].fillna("")
    order = ["motorway", "trunk", "primary", "secondary", "tertiary", "unclassified",
             "residential", "living_street", "service", "cycleway"]  # fmt: skip
    kind = s["highway"].str.removesuffix("_link")
    people = nodes["population"].to_numpy(float)
    legs = np.bincount(s[["u", "v"]].to_numpy().ravel(), minlength=len(nodes))
    # People within 1 km, from the junctions.
    xy = nodes[["x", "y"]].to_numpy()
    square = np.floor(xy / 1_000).astype(int)
    crowd = pd.Series(people).groupby([square[:, 0], square[:, 1]]).sum()
    here = np.floor(s[["mx", "my"]].to_numpy() / 1_000).astype(int)
    crowd = crowd.reindex(pd.MultiIndex.from_arrays(here.T)).fillna(0).to_numpy()
    grade = tags["tracktype"].str.extract(r"grade(\d)")[0].astype(float)
    smooth = tags["smoothness"].map({
        "excellent": 0, "good": 1, "intermediate": 2, "bad": 3, "very_bad": 4, "horrible": 5,
        "very_horrible": 6, "impassable": 7,
    })  # fmt: skip
    agency_name = name.str.contains(
        r"(?i)forest|bureau of land|\bblm\b|\bn[fs]\b|\bfs\b|\d+-\d+|^\d+[a-z]?$|spur|logging|weyerh"
    )
    street_name = name.str.contains(
        r"(?i)\b(?:street|avenue|court|place|way|circle|terrace|boulevard)$"
    )
    county_name = name.str.contains(r"(?i)\b(?:road|highway)$")
    return pd.DataFrame({
        "class": kind.map({k: i for i, k in enumerate(order)}).fillna(len(order)),
        "urban": s["urban"].astype(float), "has_name": (name != "").astype(float),
        "agency_name": agency_name.astype(float), "street_name": street_name.astype(float),
        "county_name": county_name.astype(float),
        "lanes": s["lanes"].fillna(0), "speed": s["speed_mph"].fillna(0),
        "bike_space": s["bike_space"].astype(float), "length": s["length"],
        "legs": np.minimum(legs[s["u"]], legs[s["v"]]), "crowd": np.log1p(crowd),
        "canopy": s["canopy"], "natural": s["natural"], "hard_land": s["hard_land"],
        "paved_land": s["paved_land"], "public": s["public"].astype(float),
        "slope": (s["rise"] + s["fall"]) / s["length"].clip(lower=1),
        "cars": np.log1p(s["cars_middle"]), "counted": s["counted"].astype(float),
        "grade": grade.to_numpy(), "smooth": smooth.to_numpy(),
        "reviewed": tags["tiger:reviewed"].map({"no": 0.0, "yes": 1.0}).to_numpy(),
        "tiger": tags["tiger:cfcc"].notna().to_numpy(float),
    }).astype(np.float32)  # fmt: skip


def load(state: str) -> dict:
    s = pd.read_parquet(INTERIM / state / "ready-streets.parquet")
    nodes = pd.read_parquet(
        INTERIM / state / "ready-nodes.parquet", columns=["x", "y", "population"]
    )
    tags = way_tags(state).reindex(s["way"])
    agency = agency_surface(state, shapely.from_wkb(s.pop("geometry").to_numpy()))
    surface = tags["surface"].to_numpy(object)
    tagged = s["surface_known"].to_numpy(bool)
    unpaved = pd.Series(surface).isin(UNPAVED | {"dirt/sand"}).to_numpy()
    official = np.array([a is not None for a in agency])
    return {
        "streets": s, "tagged": tagged, "agency": agency, "official": official,
        "smoothness": tags["smoothness"].to_numpy(object), "known": tagged | official, "paved": np.where(tagged, ~unpaved, agency == "paved"),
        "gravel": np.where(tagged, pd.Series(surface).isin(GRAVEL), agency == "gravel"),
        "about": described(s, nodes, tags), "at": s[["mx", "my"]].to_numpy(),
        # Paths are judged by their tags alone, as before.
        "road": (s["highway"] != "cycleway").to_numpy(),
    }  # fmt: skip


def wear(paved: np.ndarray, gravel: np.ndarray, smoothness) -> tuple[np.ndarray, np.ndarray]:
    """Paved and gravel again, after counting how rough each road is said to be."""
    smoothness = pd.Series(smoothness)
    broken, ruined = (smoothness.isin(kinds).to_numpy() for kinds in (BROKEN, RUINED))
    return paved & ~broken & ~ruined, (gravel | (paved & broken)) & ~ruined


def with_neighbors(d: dict, known: np.ndarray, rows: np.ndarray) -> pd.DataFrame:
    share, far = nearby(d["at"], d["streets"]["way"].to_numpy(), known, d["paved"], rows)
    return d["about"].iloc[rows].assign(near_share=share, near_m=np.log1p(far))


def fit(d: dict, train: np.ndarray, rows: np.ndarray) -> np.ndarray:
    """Chance that each of `rows` is paved, from the roads in `train` (a mask)."""
    use = np.flatnonzero(train)
    model = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.08, random_state=0)
    weight = np.sqrt(d["streets"]["length"].to_numpy()[use])
    model.fit(with_neighbors(d, train, use), d["paved"][use], sample_weight=weight)
    return model.predict_proba(with_neighbors(d, train, rows))[:, 1]


def held_out(d: dict, usable: np.ndarray) -> np.ndarray:
    """Chance paved for every usable road, each from a fit without its 10 km square."""
    square = np.floor(d["at"] / BLOCK_M).astype(int)
    _, block = np.unique(square, axis=0, return_inverse=True)
    fold = np.random.default_rng(0).integers(0, FOLDS, block.max() + 1)[block.ravel()]
    chance = np.full(len(fold), np.nan)
    for f in range(FOLDS):
        rows = np.flatnonzero(usable & (fold == f))
        chance[rows] = fit(d, usable & (fold != f), rows)
    return chance


def lowest_cut(chance: np.ndarray, paved: np.ndarray, weight: np.ndarray) -> float:
    """The lowest chance above which enough of the length really is paved."""
    order = np.argsort(-chance)
    purity = np.cumsum((weight * paved)[order]) / np.cumsum(weight[order])
    good = np.flatnonzero(purity >= WANTED_PURITY)
    if len(good) == 0:
        return 1.0
    return 0.0 if good[-1] == len(order) - 1 else float(chance[order[good[-1]]])


def groups(s: pd.DataFrame) -> np.ndarray:
    """0 in town, 1 a bigger country road, 2 a small country road."""
    return np.where(s["urban"].astype(bool), 0, np.where(s["highway"].isin(SMALL), 2, 1))


def like_unknown(d: dict) -> np.ndarray:
    """Length of each known road, weighted so that they resemble the unknown ones.

    Roads with a known surface are mostly remote. Those without are more often near homes.
    """
    length = d["streets"]["length"].to_numpy()
    band = np.digitize(np.expm1(d["about"]["crowd"].to_numpy()), CROWD_BANDS)
    kind = groups(d["streets"]) * (len(CROWD_BANDS) + 1) + band
    size = 3 * (len(CROWD_BANDS) + 1)
    of = lambda m: np.bincount(kind[m], length[m], size)
    ratio = of(d["road"] & ~d["known"]) / np.maximum(of(d["road"] & d["known"]), 1)
    return length * ratio[kind]


def cuts(d: dict, chance: np.ndarray, weight: np.ndarray) -> list[float]:
    """One cut for each group of roads."""
    group, known = groups(d["streets"]), d["known"] & d["road"]
    masks = [known & (group == g) for g in range(3)]
    return [lowest_cut(chance[m], d["paved"][m], weight[m]) for m in masks]


def check(state: str) -> None:
    d = load(state)
    length, group = d["streets"]["length"].to_numpy(), groups(d["streets"])
    known, paved = d["known"] & d["road"], d["paved"]
    both = d["tagged"] & d["official"] & d["road"]
    agree = paved == (d["agency"] == "paved")
    if both.any():
        print(f"agency and tag agree on {np.average(agree[both], weights=length[both]):.2f}")
    chance, weight = held_out(d, known), like_unknown(d)
    for g, cut in enumerate(cuts(d, chance, weight)):
        m = known & (group == g)
        said = m & (chance >= cut)
        print(f"{GROUPS[g]}: cut {cut:.2f}, {length[m].sum() / 1000:,.0f} km known, "
              f"{np.average(paved[m], weights=weight[m]):.2f} paved if like the unknown; "
              f"of what is called paved {np.average(paved[said], weights=weight[said]):.2f} is; "
              f"{weight[said & paved].sum() / weight[m & paved].sum():.2f} of the paved is found")  # fmt: skip
    # Is the sample fair? Fit on tags alone, then predict untagged roads an agency knows.
    rows = np.flatnonzero(d["official"] & ~d["tagged"] & d["road"])
    if len(rows) == 0:
        return
    guess, truth = fit(d, d["tagged"] & d["road"], rows), d["agency"][rows] == "paved"
    print(f"untagged with an official surface: {length[rows].sum() / 1000:,.0f} km, "
          f"estimate {np.average(guess, weights=length[rows]):.2f} paved, "
          f"official {np.average(truth, weights=length[rows]):.2f}")  # fmt: skip


def main(state: str) -> None:
    d = load(state)
    s, length, group = d["streets"], d["streets"]["length"].to_numpy(), groups(d["streets"])
    known = d["known"] & d["road"]
    cut = np.array(cuts(d, held_out(d, known), like_unknown(d)))
    guess = np.flatnonzero(d["road"] & ~d["known"])
    paved, gravel = d["paved"].copy(), d["gravel"].copy()
    # A path with no surface tag keeps the old rule.
    path = ~d["road"] & ~d["known"]
    paved[path] = s["paved"].to_numpy(bool)[path]
    likely = fit(d, known, guess) >= cut[group[guess]]
    paved[guess], gravel[guess] = likely, ~likely
    gravel &= ~paved
    paved, gravel = wear(paved, gravel, d["smoothness"])
    source = np.select([d["tagged"], d["official"]], ["tag", "agency"], "estimate")
    table = pd.DataFrame({"paved": paved, "gravel": gravel, "source": source})
    table.to_parquet(INTERIM / state / "surface.parquet")
    print("cuts", cut.round(2))
    for g, name in enumerate(GROUPS):
        m = d["road"] & (group == g)
        share = lambda x, m=m: length[m & x].sum() / length[m].sum()
        print(f"{name}: {length[m].sum() / 1000:,.0f} km, {share(paved):.2f} paved, "
              f"{share(gravel):.2f} gravel, {share(source == 'estimate'):.2f} estimated")  # fmt: skip


if __name__ == "__main__":
    check(sys.argv[1]) if sys.argv[2:] == ["check"] else main(sys.argv[1])
