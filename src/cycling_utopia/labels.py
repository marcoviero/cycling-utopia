"""Make the second blind labeling list: 10 roads per area, with nothing about what the model thinks.

Run: uv run python -m cycling_utopia.labels
Writes docs/road-labels-2.csv (the list) and outputs/road-labels-2.html (the form to fill in).
The first list, docs/road-labels.csv, came from the version of this file in commit 3ef9f8c.

The mix is balanced behind the scenes, so that each kind of road is represented, then shuffled.
Neither file says which kind a road was drawn as.
"""

import html
import json

import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer

from cycling_utopia.areas import ROOT, get_area
from cycling_utopia.build import measured_network
from cycling_utopia.connectors import RidingNetwork
from cycling_utopia.counts import hpms_traffic, use_counts

AREAS = {
    "woodside": "Woodside / Redwood City",
    "atlanta": "Atlanta",
    "san-fernando-valley": "San Fernando Valley",
}
RADIUS_M = 10_000
APART_M = 600
# The author has already seen the model's estimates for these.
SEEN = {
    "Cañada Road", "Old La Honda Road", "Kings Mountain Road", "Tunitas Creek Road",
    "Skyline Boulevard", "Alpine Road", "Portola Road", "Sand Hill Road", "Woodside Road",
    "La Honda Road", "Pescadero Creek Road", "Stage Road", "Page Mill Road", "El Camino Real",
    "Mountain Home Road", "Whiskey Hill Road", "Cabrillo Highway", "Edgewood Road",
    "Farm Hill Boulevard", "Jefferson Avenue",
}  # fmt: skip


def pick(name: str, rng: np.random.Generator, seen: set[str]) -> pd.DataFrame:
    area = get_area(name)
    network = measured_network(area, {})
    use_counts(network, hpms_traffic(network, area))
    s = network.streets
    riding = RidingNetwork(network, s["cars_middle"].to_numpy())
    to_metres = Transformer.from_crs(4326, area.utm, always_xy=True)
    x0, y0 = to_metres.transform(area.lon, area.lat)
    middle = shapely.line_interpolate_point(s["geometry"].to_numpy(), 0.5, normalized=True)
    x, y = shapely.get_x(middle), shapely.get_y(middle)
    good = (
        s["is_road"] & s["public"] & s["paved"] & s["name"].notna() & ~s["name"].isin(seen)
        & s["length"].between(80, 1_500) & (np.hypot(x - x0, y - y0) <= RADIUS_M)
        & s["highway"].isin(["residential", "unclassified", "tertiary", "secondary", "primary"])
    ).to_numpy()  # fmt: skip
    felt = s["cars_middle"].to_numpy() * np.where(s["bike_space"], 0.5, 1.0)
    in_town = good & s["urban"].to_numpy(bool) & ~riding.dead_end
    groups = [
        (in_town & (felt > 800) & (felt <= 1_500), 3),
        (in_town & (felt > 1_500) & (felt <= 5_000), 4),
        (in_town & (felt <= 800), 2),
        (good & ~s["urban"].to_numpy(bool) & ~riding.dead_end, 1),
    ]
    ends = pd.concat(s[["name", e]].rename(columns={e: "node"}) for e in ("u", "v")).dropna()
    crossing = ends.groupby("node")["name"].agg(lambda names: sorted(set(names)))
    chosen: list[int] = []
    for mask, count in groups:
        for i in rng.permutation(np.flatnonzero(mask)):
            near = any(np.hypot(x[i] - x[j], y[i] - y[j]) < APART_M for j in chosen)
            if near or s["name"][i] in set(s["name"][chosen]):
                continue
            chosen.append(int(i))
            count -= 1
            if count == 0:
                break
    rng.shuffle(chosen)
    rows = []
    for i in chosen:
        own = s["name"][i]
        cross = [[n for n in crossing.get(s[e][i], []) if n != own] for e in ("u", "v")]
        lon, lat = to_metres.transform(x[i], y[i], direction="INVERSE")
        rows.append(
            {"area": name, "road": own, "from": " / ".join(cross[0]), "to": " / ".join(cross[1]),
             "lat": round(lat, 6), "lon": round(lon, 6), "osm_way": int(s["way"][i])}
        )  # fmt: skip
    return pd.DataFrame(rows)


PAGE = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Road labels</title>
<style>
:root{color-scheme:light dark}
body{font:16px/1.5 system-ui,sans-serif;max-width:46rem;margin:auto;padding:1rem 1rem 6rem}
fieldset{border:0;border-top:1px solid #8886;margin:0;padding:1rem 0}
legend{float:left;width:100%;font-weight:600}
.where{clear:both;opacity:.8} label{display:inline-block;margin:.35rem 1rem .35rem 0}
a{margin-right:1rem} fieldset.done{opacity:.55}
footer{position:fixed;inset:auto 0 0;padding:.75rem 1rem;background:Canvas;border-top:1px solid #8886}
button{font:inherit;padding:.4rem 1rem}
</style>
<h1>Road labels</h1>
<p>Label the stretch at the marked point, as you'd find it on a road bike on an ordinary day.
Please open street view for each one, even if you know the road, so they're all judged alike.</p>
<ul>
<li><b>Quiet connector:</b> little or easy traffic, and it helps you get somewhere.</li>
<li><b>Busy:</b> traffic you'd rather not ride with.</li>
<li><b>Dead end:</b> quiet, but it leads nowhere useful, including a subdivision with one exit.</li>
<li><b>Can't tell:</b> better than a guess.</li>
</ul>
<main></main>
<footer><span id="count"></span> <button id="save">Download labels</button></footer>
<script>
const roads = __ROADS__, choices = ["quiet connector", "busy", "dead end", "can't tell"];
const sights = ["yellow center line", "parked cars", "mostly houses"];
const key = "cycling-utopia-labels-2";
let saved = {};
try { saved = JSON.parse(localStorage.getItem(key)) || {}; } catch (e) {}
const main = document.querySelector("main");
let area = "";
const show = () => {
  document.getElementById("count").textContent =
    roads.filter(r => saved[r.id]).length + " of " + roads.length + " labeled ";
};
const add = (parent, tag, text) => {
  const e = document.createElement(tag); if (text) e.textContent = text;
  parent.append(e); return e;
};
roads.forEach((r, i) => {
  if (r.area_name !== area) { area = r.area_name; add(main, "h2", area); }
  const f = add(main, "fieldset"), at = r.lat + "," + r.lon;
  add(f, "legend", (i + 1) + ". " + r.road);
  const ends = [r.from, r.to].filter(Boolean);
  add(f, "div", ends.length === 2 ? "Between " + ends[0] + " and " + ends[1]
      : ends.length ? "Near " + ends[0] : "").className = "where";
  const links = add(f, "div");
  for (const [text, url] of [
    ["Map", "https://www.google.com/maps/search/?api=1&query=" + at],
    ["Street view", "https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=" + at]]) {
    const a = add(links, "a", text); a.href = url; a.target = "_blank"; a.rel = "noopener";
  }
  for (const c of choices) {
    const l = add(f, "label"), b = document.createElement("input");
    b.type = "radio"; b.name = "r" + i; b.checked = saved[r.id] === c;
    b.onchange = () => {
      saved[r.id] = c; f.className = "done"; show();
      try { localStorage.setItem(key, JSON.stringify(saved)); } catch (e) {}
    };
    l.append(b, " " + c);
  }
  add(f, "div", "What do you see there?").className = "where";
  sights.forEach(sight => {
    const l = add(f, "label"), b = document.createElement("input"), k = r.id + "|" + sight;
    b.type = "checkbox"; b.checked = !!saved[k];
    b.onchange = () => {
      if (b.checked) saved[k] = 1; else delete saved[k];
      try { localStorage.setItem(key, JSON.stringify(saved)); } catch (e) {}
    };
    l.append(b, " " + sight);
  });
  if (saved[r.id]) f.className = "done";
});
show();
document.getElementById("save").onclick = () => {
  const lines = ["id,label,center_line,parked_cars,houses", ...roads.map(r =>
    [r.id, saved[r.id] || "", ...sights.map(k => saved[r.id + "|" + k] ? 1 : 0)].join(","))];
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([lines.join("\\n") + "\\n"], {type: "text/csv"}));
  a.download = "road-labels-2-done.csv"; a.click();
};
</script></html>
"""


def main() -> None:
    rng = np.random.default_rng(30)
    first = pd.read_csv(ROOT / "docs/road-labels.csv")
    seen = SEEN | set(first["road"])
    table = pd.concat([pick(name, rng, seen) for name in AREAS], ignore_index=True).fillna("")
    table.insert(0, "id", [f"s{i:02d}" for i in range(1, len(table) + 1)])
    table.to_csv(ROOT / "docs/road-labels-2.csv", index=False)
    roads = table.assign(area_name=table["area"].map(AREAS)).to_dict("records")
    # "</" inside a script would end it early.
    data = json.dumps(roads, ensure_ascii=False).replace("</", "<\\/")
    page = ROOT / "outputs/road-labels-2.html"
    page.parent.mkdir(exist_ok=True)
    page.write_text(PAGE.replace("__ROADS__", data))
    print(f"{len(table)} roads. Open {html.escape(str(page))}")


if __name__ == "__main__":
    main()
