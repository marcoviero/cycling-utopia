"""The places in milestone 1, and a lock for any that are held out.

Pasadena and Portland were held out until 2026-12-23, when each was scored once from the commit
tagged `model-frozen`. They are open now. New test places belong in HELD_OUT until they are used.
"""

import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ROOT = Path(__file__).parents[2]
RAW, INTERIM = ROOT / "data/raw", ROOT / "data/interim"
FROZEN_TAG = "model-frozen"

CORE_RADIUS_M = 4_000
NETWORK_RADIUS_M = 40_000


@dataclass(frozen=True)
class Area:
    name: str
    lat: float
    lon: float
    osm: str  # Geofabrik extract
    utm: int  # EPSG code of the local metric projection
    ghsl_tile: str

    def bbox(self, radius_m: float = NETWORK_RADIUS_M) -> tuple[float, float, float, float]:
        """West, south, east, north in degrees."""
        dlat = radius_m / 110_900
        dlon = radius_m / (111_320 * np.cos(np.radians(self.lat)))
        return self.lon - dlon, self.lat - dlat, self.lon + dlon, self.lat + dlat


_BUILD = {
    a.name: a
    for a in [
        Area("woodside", 37.445, -122.245, "california", 32610, "R5_C8"),
        Area("atlanta", 33.775, -84.345, "georgia", 32616, "R5_C11"),
        Area("san-fernando-valley", 34.195, -118.490, "california", 32611, "R5_C8"),
        Area("pasadena", 34.175, -118.150, "california", 32611, "R5_C8"),
        Area("portland", 45.540, -122.630, "oregon", 32610, "R4_C9"),
    ]
}
HELD_OUT: dict[str, Area] = {}


class HeldOutError(RuntimeError):
    """Raised on any attempt to open a held-out place before the model is frozen."""


def model_is_frozen() -> bool:
    """True only on the tagged commit itself, with no uncommitted changes."""

    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False)

    tag = git("rev-parse", f"{FROZEN_TAG}^{{commit}}")
    head, changes = git("rev-parse", "HEAD"), git("status", "--porcelain")
    return tag.returncode == 0 and tag.stdout == head.stdout and not changes.stdout.strip()


def get_area(name: str) -> Area:
    if name in HELD_OUT:
        if not model_is_frozen():
            raise HeldOutError(f"{name} is held out until the model is tagged {FROZEN_TAG}")
        return HELD_OUT[name]
    return _BUILD[name]
