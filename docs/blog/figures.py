"""Draw the blog post's figures. Reads saved data and writes only to the folder it is given.

Run: uv run --no-sync --with matplotlib python docs/blog/figures.py OUTPUT_FOLDER
"""

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shapely
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.patches import Patch

from cycling_utopia import score
from cycling_utopia.areas import ROOT, get_area
from cycling_utopia.build import PROCESSED, ready_network
from cycling_utopia.connectors import RidingNetwork
from cycling_utopia.hexes import ride_line
from cycling_utopia.rides import RideFinder

INK, SOFT, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE, ORANGE, AQUA, YELLOW, MAGENTA = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
NAMES = {
    "quiet_riding": "Quiet riding", "climbing": "Climbing", "scenery": "Scenery",
    "rideable_days": "Good weather", "flow": "Few stops",
}  # fmt: skip
HEXAGON, RIDE_M = 40, 33_000.0

# Median middle-traffic scores from the change log of docs/scoring-spec.md. Version 1 is the
# median of data/processed/woodside-v1.parquet. Versions 7 and 10 were never used on these places.
STEPS = ["1", "2", "3", "4", "4, with\ncounts", "5", "6", "8", "9", "11"]
HISTORY = {
    "Woodside": ([0.60, 0.89, 0.77, 0.83, 0.75, 0.90, 0.91, 0.87, 0.88, 0.88], BLUE),
    "Atlanta": ([None] * 4 + [0.62, 0.69, 0.68, 0.59, 0.60, 0.53], ORANGE),
    "San Fernando Valley": ([None, 0.73, 0.39, 0.38, 0.44, 0.51, 0.41, 0.34, 0.33, 0.29], AQUA),
    "Pasadena": ([None] * 7 + [0.60, 0.49, 0.44], YELLOW),
    "Portland": ([None] * 7 + [0.49, 0.49, 0.44], MAGENTA),
}


def plain(ax, keep=("bottom",)):
    for side, spine in ax.spines.items():
        spine.set_visible(side in keep)
        spine.set_color(AXIS)
    ax.tick_params(colors=SOFT, length=0)


def example_ride(folder: Path) -> None:
    network = ready_network(get_area("woodside"), {})
    s, z = network.streets, network.nodes["z"].to_numpy()
    door = int(pd.read_parquet(PROCESSED / "woodside-hexes.parquet")["door"][HEXAGON])
    finder = RideFinder(RidingNetwork(network, s["cars_middle"].to_numpy()))
    finder.prepare(np.array([door]), RIDE_M)
    ride = finder.best_rides(door, RIDE_M)[0]
    arcs = finder.riding.arcs
    print(round(ride.value, 3), {k: round(float(v), 3) for k, v in (ride.parts | ride.raw).items()})

    shown = ride_line(ride, network, finder)
    x0, y0, x1, y1 = shown.bounds
    pad = 900
    lines = s["geometry"].to_numpy()
    near = shapely.intersects(lines, shapely.box(x0 - pad, y0 - pad, x1 + pad, y1 + pad))
    big = s["highway"].isin(["motorway", "trunk", "primary", "secondary"]).to_numpy()

    fig = plt.figure(figsize=(9, 8.2), dpi=200, facecolor="white")
    grid = fig.add_gridspec(2, 2, height_ratios=(2.6, 1), width_ratios=(1.55, 1),
                            hspace=0.22, wspace=0.42)  # fmt: skip
    ax = fig.add_subplot(grid[0, 0])
    for mask, color, width in ((near & ~big, "#dcdcdc", 0.5), (near & big, "#a8a8a8", 1.2)):
        ax.add_collection(LineCollection([shapely.get_coordinates(g) for g in lines[mask]],
                                         colors=color, linewidths=width))  # fmt: skip
    ax.plot(*shown.xy, color=BLUE, lw=2.6, solid_capstyle="round", solid_joinstyle="round")
    ax.plot(*shown.coords[0], "o", color=INK, ms=9, mec="white", mew=1.5, zorder=3)
    ax.set(
        xlim=(x0 - pad, x1 + pad),
        ylim=(y0 - pad, y1 + pad),
        xticks=[],
        yticks=[],
        aspect="equal",
        anchor="NW",
    )
    plain(ax, keep=())
    ax.plot([x0, x0 + 2_000], [y0 - pad * 0.55] * 2, color=INK, lw=1.5)
    ax.text(x0 + 1_000, y0 - pad * 0.45, "2 km", ha="center", va="bottom", color=INK, fontsize=9)
    ax.set_title("The ride, from the dot and back", loc="left", color=INK, fontsize=11)

    ax = fig.add_subplot(grid[0, 1])
    parts = [ride.parts[k] for k in NAMES]
    at = np.arange(len(parts))[::-1]
    ax.barh(at, parts, height=0.32, color=BLUE)
    for y, value, name in zip(at, parts, NAMES, strict=True):
        ax.text(
            0, y + 0.27, f"{NAMES[name]} (weight {score.WEIGHTS[name]})", color=INK, fontsize=9.5
        )
        ax.text(value + 0.02, y, f"{value:.2f}", va="center", color=INK, fontsize=9.5)
    ax.set(xlim=(0, 1.12), ylim=(-0.4, len(parts) - 0.4), xticks=[], yticks=[])
    plain(ax, keep=("left",))
    ax.set_title(f"Its five scores, {ride.value:.2f} together", loc="left", color=INK, fontsize=11)

    ax = fig.add_subplot(grid[1, :])
    length = finder.riding.length[arcs.street[ride.arcs]]
    along = np.concatenate([[0], np.cumsum(length)])
    height = z[np.append(arcs.tail[ride.arcs], arcs.head[ride.arcs[-1]])]
    ax.fill_between(along / 1000, height, color=BLUE, alpha=0.1, lw=0)
    ax.plot(along / 1000, height, color=BLUE, lw=2)
    ax.set(xlim=(0, along[-1] / 1000), ylim=(0, None), xlabel="km from the door")
    ax.xaxis.label.set_color(SOFT)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    plain(ax)
    ax.set_title("Height above sea level, m", loc="left", color=INK, fontsize=11)
    fig.savefig(folder / "example-ride.png", bbox_inches="tight", facecolor="white")


def versions(folder: Path) -> None:
    fig, ax = plt.subplots(figsize=(9, 5), dpi=200, facecolor="white")
    at = np.arange(len(STEPS))
    for name, (values, color) in HISTORY.items():
        y = np.array(values, float)
        ax.plot(at, y, color=color, lw=2, solid_joinstyle="round", zorder=2)
        ax.plot(at, y, "o", color=color, ms=8, mec="white", mew=1.5, zorder=3, label=name)
    last = len(STEPS) - 1
    for y, text in ((0.88, "Woodside 9\n(I said 10)"), (0.55, "Atlanta 5\n(I said 8)"),
                    (0.43, "Pasadena, Portland 4\n(I said 8 and 7)"),
                    (0.27, "San Fernando Valley 3\n(I said 3 at best)")):  # fmt: skip
        ax.text(
            last + 0.2,
            y,
            text,
            va="center",
            color=INK,
            fontsize=9.5,
            bbox={"color": "white", "pad": 1},
        )
    ax.set_xticks(at, STEPS)
    ax.set(xlim=(-0.3, last + 2.6), ylim=(0, 1), xlabel="Version of the rules")
    ax.xaxis.label.set_color(SOFT)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1], ["0", "2", "4", "6", "8", "10"])
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    plain(ax)
    ax.legend(ncols=5, loc="lower left", bbox_to_anchor=(0, 1), frameon=False, fontsize=9,
              labelcolor=INK, handletextpad=0.2, columnspacing=1.2)  # fmt: skip
    fig.savefig(folder / "versions.png", bbox_inches="tight", facecolor="white")


# One hue, light to dark, for scores out of 10.
STEP_COLORS = ["#dbe9fa", "#a9cdf3", "#6aa6e8", "#2f74c4", "#123f7a"]
EDGES = [0.2, 0.4, 0.6, 0.8]
PLANE = {"california": 3310, "oregon": 2992}
CODE = {"california": "06", "oregon": "41"}
# Places to name, each at its best cell, and where the words go (points, alignment).
LABELS = {
    "california": {
        "Where people live": [
            ("Woodside", (-8, -10), "right"), ("Magalia", (8, 6), "left"),
            ("Mono Vista", (8, 4), "left"), ("Santa Barbara", (-8, -10), "right"),
            ("Twentynine Palms", (0, 9), "center"), ("San Diego", (-8, -4), "right"),
        ],
        "Everywhere": [
            ("Monte Sereno", (-8, -10), "right"), ("Stinson Beach", (-8, 0), "right"),
            ("Bodfish", (8, 4), "left"), ("Solvang", (-8, -8), "right"),
        ],
    },
    "oregon": {
        "Where people live": [
            ("The Dalles", (8, 4), "left"), ("Bethany", (-8, 4), "right"),
            ("Medford", (8, -8), "left"), ("Bend", (8, 0), "left"),
            ("Grants Pass", (-6, 8), "right"),
        ],
        "Everywhere": [
            ("Brookings", (8, -3), "left"), ("Drain", (8, 4), "left"),
            ("Spray", (8, 2), "left"), ("Bend", (8, 0), "left"),
        ],
    },
}  # fmt: skip


def state_map(state: str, folder: Path) -> None:
    """Every scored cell, where people live and everywhere, on pavement."""
    text = (ROOT / f"site/state-data-{state}.js").read_text()
    data = json.loads(text.split("=", 1)[1].strip().rstrip(";"))
    rings = gpd.GeoSeries([shapely.Polygon(c["ring"]) for c in data["cells"]], crs=4326)
    corners = [shapely.get_coordinates(g) / 1000 for g in rings.to_crs(PLANE[state])]
    tracts = gpd.read_file(ROOT / f"data/raw/census/tracts{CODE[state]}.zip").to_crs(PLANE[state])
    shape = tracts.geometry[tracts["ALAND"] > 0].buffer(50).union_all().simplify(500)
    outline = gpd.GeoSeries([shapely.affinity.scale(shape, 0.001, 0.001, origin=(0, 0))])
    wide = state == "oregon"
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.9 if wide else 6.6), dpi=200, facecolor="white")
    views = [v for v in data["views"] if not v["gravel"]]
    for ax, view in zip(axes, views, strict=True):
        outline.plot(ax=ax, color="#f4f4f4", edgecolor=AXIS, linewidth=0.8)
        full = {int(i): c["score"] for i, c in view["cells"].items()}
        own = [i for i, c in enumerate(data["cells"]) if c["people"] >= view["people"]]
        scores = np.array([full.get(i, view["quick"][i]) for i in own])
        ax.add_collection(PolyCollection(
            [corners[i] for i in own], edgecolors="none",
            facecolors=[STEP_COLORS[k] for k in np.digitize(scores, EDGES)],
        ))  # fmt: skip
        for name, offset, side in LABELS[state][view["name"]]:
            best = max((i for i in own if data["cells"][i]["town"] == name),
                       key=lambda i: (i in full, full.get(i, view["quick"][i])))  # fmt: skip
            at = corners[best][:-1].mean(axis=0)
            ax.plot(*at, "o", mfc="none", color=ORANGE, ms=8, mew=1.8, zorder=4)
            ax.annotate(
                name, at, offset, textcoords="offset points", ha=side, color=INK, fontsize=9, zorder=5,
                bbox={"color": "white", "alpha": 0.8, "pad": 0.8, "lw": 0},
            )  # fmt: skip
        ax.set(xticks=[], yticks=[], xlabel="", ylabel="", aspect="equal")
        plain(ax, keep=())
        ax.set_title(f"{view['name']} ({len(own):,} hexagons)", loc="left", color=INK, fontsize=11)
    words = ["under 2", "2 to 4", "4 to 6", "6 to 8", "over 8"]
    fig.legend(handles=[Patch(color=c, label=w) for c, w in zip(STEP_COLORS, words, strict=True)],
               title="Score out of 10", ncols=5, loc="lower center", frameon=False, fontsize=9,
               labelcolor=INK, title_fontsize=9)  # fmt: skip
    fig.subplots_adjust(left=0.01, right=0.99, top=0.94, bottom=0.11, wspace=0.03)
    fig.savefig(folder / f"{state}.png", facecolor="white")


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    versions(out)
    for name in PLANE:
        state_map(name, out)
    example_ride(out)
