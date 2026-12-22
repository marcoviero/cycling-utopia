"""How often the places keep their order when weights and traffic vary (the plan's test 1).

Run: uv run python -m cycling_utopia.stability

It reuses the rides each build saved, so it doesn't search for new rides under each weighting,
and it doesn't vary the quiet cut-off as the plan also asks.
"""

import numpy as np
import pandas as pd

from cycling_utopia import score
from cycling_utopia.build import N_DOORS, PROCESSED
from cycling_utopia.rides import N_RIDES
from cycling_utopia.traffic import LEVELS

PLACES = ("woodside", "atlanta", "san-fernando-valley")  # expected order, best first
RIDES = sorted(score.RIDE_MIX)
SHARES = np.array([score.RIDE_MIX[ride] for ride in RIDES])
NAMES = list(score.WEIGHTS)


def saved_parts(place: str, level: str) -> tuple[np.ndarray, np.ndarray]:
    """By door, ride length and rank: log component scores, and what the misery penalty leaves.

    NaN where no ride exists.
    """
    rides = pd.read_parquet(PROCESSED / f"{place}-rides.parquet")
    doors = {
        d: i for i, d in enumerate(pd.read_parquet(PROCESSED / f"{place}.parquet").door.unique())
    }
    rides = rides[rides["traffic"] == level]
    parts = np.full((N_DOORS, len(RIDES), N_RIDES, len(NAMES)), np.nan)
    at = rides["door"].map(doors), rides["ride_m"].map(RIDES.index), rides["rank"] - 1
    parts[at] = rides[NAMES].to_numpy()
    kept = np.zeros(parts.shape[:3])
    kept[at] = score.misery_factor(rides["miserable_share"].to_numpy())
    return np.log(np.maximum(parts, score.FLOOR)), kept


def place_score(saved: tuple[np.ndarray, np.ndarray], weights: np.ndarray) -> float:
    parts, kept = saved
    values = np.nan_to_num(np.exp(parts @ (weights / weights.sum())), nan=0.0) * kept
    values = -np.sort(-values, axis=2)
    others = (values[:, :, 1:] >= score.WORTH_RIDING).sum(axis=2)
    return float(np.median((values[:, :, 0] * np.array(score.VARIETY)[others]) @ SHARES))


def main(runs: int = 1_000) -> None:
    parts = {(p, level): saved_parts(p, level) for p in PLACES for level in LEVELS}
    base = np.array(list(score.WEIGHTS.values()), dtype=float)
    rng = np.random.default_rng(0)
    rows = []
    for _ in range(runs):
        weights, level = base * rng.uniform(0.5, 1.5, len(base)), LEVELS[rng.integers(3)]
        rows.append([level, *(place_score(parts[p, level], weights) for p in PLACES)])
    table = pd.DataFrame(rows, columns=["traffic", *PLACES])
    first, second, third = (table[p] for p in PLACES)
    table["full order"] = (first > second) & (second > third)
    table["both beat the last"] = (first > third) & (second > third)
    checks = table[["traffic", "full order", "both beat the last"]]
    print(checks.groupby("traffic").mean().loc[list(LEVELS)].round(2).to_string())
    print("all runs:", checks.drop(columns="traffic").mean().round(3).to_dict())


if __name__ == "__main__":
    main()
