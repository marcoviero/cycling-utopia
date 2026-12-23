"""Does the model spot quiet connectors better than OSM road class does?

Run: uv run python -m cycling_utopia.check_labels      (test 3, the first 60 roads)
     uv run python -m cycling_utopia.check_labels 2    (test 3b, the 30 new roads)
docs/scoring-spec.md fixed each method before its labels were joined to anything.
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

import numpy as np
import pandas as pd
from pyproj import Transformer

from cycling_utopia.areas import ROOT, get_area
from cycling_utopia.build import measured_network
from cycling_utopia.connectors import RidingNetwork
from cycling_utopia.counts import hpms_traffic, use_counts

CONNECTOR, BUSY, DEAD_END = "quiet connector", "busy", "dead end"
CLASSES = ["residential", "unclassified", "tertiary", "secondary", "primary"]
RADIUS_M, N_SOURCES, TOP_SHARE = 14_000, 400, 0.25


def most_between(riding: RidingNetwork, x0: float, y0: float) -> tuple[np.ndarray, np.ndarray]:
    """Definition A's top quarter of quiet roads near the centre, and the betweenness itself."""
    s = riding.network.streets
    near = (
        np.hypot(riding.network.nodes["x"] - x0, riding.network.nodes["y"] - y0).to_numpy()
        <= RADIUS_M
    )
    within = near[s["u"]] & near[s["v"]]
    used = np.unique(s.loc[within & (riding.usable | riding.busy), ["u", "v"]].to_numpy())
    sources = np.random.default_rng(0).choice(used, N_SOURCES, replace=False)
    between = riding.quiet_betweenness(within=within, sources=sources)
    quiet = np.flatnonzero(within & riding.quiet)
    order = quiet[np.argsort(-between[quiet])]
    cut = np.searchsorted(np.cumsum(riding.length[order]), TOP_SHARE * riding.length[quiet].sum())
    top = np.zeros(len(s), bool)
    top[order[: cut + 1]] = True
    return top, between


def judge(name: str, roads: pd.DataFrame, with_a: bool) -> pd.DataFrame:
    """What the model thinks of each labeled road in one area."""
    area = get_area(name)
    network = measured_network(area, {})
    use_counts(network, hpms_traffic(network, area))
    s = network.streets
    riding = RidingNetwork(network, s["cars_middle"].to_numpy())
    to_metres = Transformer.from_crs(4326, area.utm, always_xy=True)
    x0, y0 = to_metres.transform(area.lon, area.lat)
    top, between = np.zeros(len(s), bool), np.zeros(len(s))
    if with_a:
        top, between = most_between(riding, x0, y0)

    rows = []
    x, y = to_metres.transform(roads["lon"].to_numpy(), roads["lat"].to_numpy())
    for i, road in enumerate(roads.itertuples()):
        # The way may be cut into several streets. Take the one whose middle was marked.
        own = s.index[s["way"] == road.osm_way]
        middle = [s["geometry"][k].interpolate(0.5, normalized=True) for k in own]
        gaps = [np.hypot(p.x - x[i], p.y - y[i]) for p in middle]
        k = own[int(np.argmin(gaps))]
        assert min(gaps) < 2, road
        model = DEAD_END if riding.dead_end[k] else BUSY if riding.effort[k] > 1 else CONNECTOR
        a = riding.quiet[k] and not riding.dead_end[k] and top[k] and between[k] > 0
        rows.append(
            {"id": road.id, "class": s["highway"][k], "model": model, "definition_a": bool(a),
             "cars": s["cars_middle"][k], "counted": s["counted"][k],
             "bike_space": s["bike_space"][k]}
        )  # fmt: skip
    return pd.DataFrame(rows)


def balanced(truth: np.ndarray, guess: np.ndarray) -> float:
    return float(np.mean([(guess[truth == t] == t).mean() for t in np.unique(truth)]))


def best_by_class(kind: np.ndarray, truth: np.ndarray) -> tuple[float, int]:
    rank = np.array([CLASSES.index(k) for k in kind])
    return max((balanced(truth, rank < n), n) for n in range(len(CLASSES) + 1))


def load(which: str, with_a: bool) -> pd.DataFrame:
    roads = pd.read_csv(ROOT / f"docs/road-labels{which}.csv")
    labels = pd.read_csv(ROOT / f"docs/road-labels{which}-done.csv")
    parts = list(roads.groupby("area", sort=False))
    with ProcessPoolExecutor(len(parts), mp_context=get_context("spawn")) as pool:
        judged = pd.concat(
            pool.map(judge, *zip(*parts, strict=True), [with_a] * len(parts)), ignore_index=True
        )
    table = roads.merge(labels, on="id").merge(judged, on="id")
    table.to_csv(ROOT / f"outputs/labels{which}-checked.csv", index=False)
    return table[table["label"].isin([CONNECTOR, BUSY, DEAD_END])].reset_index(drop=True)


def second() -> None:
    table = load("-2", with_a=False)
    truth = (table["label"] == CONNECTOR).to_numpy()
    model = (table["model"] == CONNECTOR).to_numpy()
    base = (table["class"] == "residential").to_numpy()
    rng, gaps = np.random.default_rng(0), []
    while len(gaps) < 2_000:
        i = rng.integers(len(table), size=len(table))
        if 0 < truth[i].sum() < len(i):
            gaps.append(balanced(truth[i], model[i]) - balanced(truth[i], base[i]))
    low, high = np.percentile(gaps, [5, 95])
    print(f"{len(table)} new roads. Quiet connector or not, balanced accuracy:")
    print(f"  model {balanced(truth, model):.2f}, residential only {balanced(truth, base):.2f}, "
          f"lead {low:+.2f} to {high:+.2f} (90% range)")  # fmt: skip
    print(pd.crosstab(table["label"], table["model"]).to_string())
    sights = ["center_line", "parked_cars", "houses"]
    print(table.groupby("label")[[*sights, "cars"]].agg("mean").round(2).to_string())


def main() -> None:
    table = load("", with_a=True)
    truth = (table["label"] == CONNECTOR).to_numpy()
    model = (table["model"] == CONNECTOR).to_numpy()
    a, kind = table["definition_a"].to_numpy(), table["class"].to_numpy()
    base, n = best_by_class(kind, truth)
    print(f"{len(table)} roads. Quiet connector or not, balanced accuracy:")
    print(f"  model {balanced(truth, model):.2f}, definition A {balanced(truth, a):.2f}, "
          f"best road class rule {base:.2f} (connector if {CLASSES[:n]})")  # fmt: skip
    rng, gaps = np.random.default_rng(0), []
    while len(gaps) < 2_000:
        i = rng.integers(len(table), size=len(table))
        if 0 < truth[i].sum() < len(i):
            b = best_by_class(kind[i], truth[i])[0]
            gaps.append([balanced(truth[i], model[i]) - b, balanced(truth[i], a[i]) - b])
    low, high = np.percentile(gaps, [5, 95], axis=0)
    print(f"  lead over road class, 90% range: model {low[0]:+.2f} to {high[0]:+.2f}, "
          f"definition A {low[1]:+.2f} to {high[1]:+.2f}")  # fmt: skip
    label, guess = table["label"].to_numpy(), table["model"].to_numpy()
    print(f"All three labels: model {balanced(label, guess):.2f} (chance is 0.33)")
    print(pd.crosstab(table["label"], table["model"]).to_string())
    for name, group in table.groupby("area"):
        t, g = (group[c].to_numpy() == CONNECTOR for c in ("label", "model"))
        print(f"  {name}: model {balanced(t, g):.2f}, {len(group)} roads")


if __name__ == "__main__":
    second() if "2" in sys.argv[1:] else main()
