"""Do scores hold up where the map is poorly tagged? (The plan's test 5, the part for milestone 1.)

Run: uv run python -m cycling_utopia.missing_tags woodside atlanta

Deletes the speed, lane and surface tags of a random 20% of roads each, then scores the same doors
again with middle traffic.
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

import numpy as np
import pandas as pd

from cycling_utopia.areas import Area, get_area
from cycling_utopia.build import PROCESSED, find_rides, pick_doors, ready_network
from cycling_utopia.counts import hpms_traffic, use_counts
from cycling_utopia.network import Network
from cycling_utopia.rides import score_doors
from cycling_utopia.score import RIDE_MIX
from cycling_utopia.traffic import LEVELS, estimate_traffic

SHARE, MOST_CHANGE = 0.20, 0.05
WORKERS = 4


def delete_tags(network: Network, rng: np.random.Generator) -> dict[str, int]:
    """Remove each kind of tag from a random share of OSM ways. Returns how many streets lost one."""
    s = network.streets
    ways = s["way"].unique()
    lost = {}
    for tag in ("speed_mph", "lanes", "surface"):
        hit = s["way"].isin(rng.choice(ways, int(SHARE * len(ways)), replace=False))
        if tag == "surface":
            # A road with no surface tag is taken to be paved.
            hit &= s["surface_known"]
            s.loc[hit & s["is_road"], "paved"] = True
            s.loc[hit, "surface_known"] = False
        else:
            hit &= s[tag].notna()
            s.loc[hit, tag] = np.nan
        lost[tag] = int(hit.sum())
    return lost


def check(area: Area) -> dict:
    network = ready_network(area, {})
    doors = pick_doors(network)
    lost = delete_tags(network, np.random.default_rng(5))
    cars = estimate_traffic(network, workers=WORKERS)
    for level in LEVELS:
        network.streets[f"cars_{level}"] = cars[level]
    use_counts(network, hpms_traffic(network, area))
    jobs = [(part, "middle", ride_m) for ride_m in RIDE_MIX for part in np.array_split(doors, 2)]
    with ProcessPoolExecutor(WORKERS, mp_context=get_context("spawn")) as pool:
        tasks = [pool.submit(find_rides, network, *job) for job in jobs]
        rides = pd.concat([task.result() for task in tasks], ignore_index=True)
    after = score_doors(rides, doors)["total"]
    saved = pd.read_parquet(PROCESSED / f"{area.name}.parquet")
    before = saved.loc[saved["traffic"] == "middle"].set_index("door")["total"].loc[doors]
    change = after.median() - before.median()
    return {
        "place": area.name, "before": before.median(), "after": after.median(), "change": change,
        "typical door change": np.median(np.abs(after.to_numpy() - before.to_numpy())),
        "passes": abs(change) <= MOST_CHANGE, **{f"lost {k}": v for k, v in lost.items()},
    }  # fmt: skip


if __name__ == "__main__":
    for place in sys.argv[1:]:
        result = check(get_area(place))
        print(
            {k: round(float(v), 3) if isinstance(v, float) else v for k, v in result.items()},
            flush=True,
        )
