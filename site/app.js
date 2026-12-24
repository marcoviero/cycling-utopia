const data = window.CYCLING, scorer = makeScorer(data), names = scorer.names;
const state = { place: 0, hex: null, level: "middle", weights: { ...data.weights }, long: data.longShare };
let map, ready = false, current;

const score = (p, level = state.level) => scorer.place(p, level, state.weights, state.long);

const hexFeatures = () => ({ type: "FeatureCollection", features:
  data.places[state.place].cells.map((c, i) => ({
    type: "Feature", id: i, geometry: { type: "Polygon", coordinates: [c.ring] },
    properties: { i, has: !!c.rides, fill: current.cells[i] ? color(current.cells[i].score) : "#888",
      picked: i === state.hex },
  })) });

// Lines are saved for the middle traffic estimate only, so rides are always drawn from there.
const drawn = i => scorer.cell(data.places[state.place].cells[i], "middle", state.weights, state.long);

function rideFeatures() {
  const picked = state.hex === null ? null : drawn(state.hex);
  return { type: "FeatureCollection", features: (picked ? picked.best : []).flatMap((b, k) => b ? [{
    type: "Feature", properties: { long: k === 1 },
    geometry: { type: "LineString", coordinates: decode(b.ride.line) } }] : []) };
}

// Zoom out if needed so both rides fit on the map.
function showRides() {
  const points = rideFeatures().features.flatMap(f => f.geometry.coordinates);
  if (!points.length) return;
  const box = new maplibregl.LngLatBounds();
  points.forEach(p => box.extend(p));
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  map.fitBounds(box, { padding: 40, maxZoom: 11.4, duration: calm ? 0 : 600 });
}

function addLayers() {
  map.addSource("hexes", { type: "geojson", data: hexFeatures() });
  map.addSource("rides", { type: "geojson", data: rideFeatures() });
  map.addLayer({ id: "hex-fill", type: "fill", source: "hexes", paint: {
    "fill-color": ["get", "fill"], "fill-opacity": ["case", ["get", "has"], .72, .12] } });
  map.addLayer({ id: "hex-line", type: "line", source: "hexes", paint: {
    "line-color": ["case", ["get", "picked"], css("--ink"), css("--surface")],
    "line-width": ["case", ["get", "picked"], 3, 1.5] } });
  for (const [id, long] of [["ride-long", true], ["ride-short", false]]) {
    const filter = ["==", ["get", "long"], long];
    map.addLayer({ id: id + "-halo", type: "line", source: "rides", filter,
      layout: { "line-join": "round" }, paint: { "line-color": css("--surface"), "line-width": 7 } });
    map.addLayer({ id, type: "line", source: "rides", filter, layout: { "line-join": "round" },
      paint: { "line-color": css("--series-2"), "line-width": 3,
        ...(long ? { "line-dasharray": [2, 1.5] } : {}) } });
  }
  ready = true;
}

function detail() {
  const p = data.places[state.place], hex = state.hex === null ? null : current.cells[state.hex];
  $("title").textContent = hex ? "A hexagon in " + p.name : p.name;
  const range = hex
    ? ["high", "low"].map(l => scorer.cell(p.cells[state.hex], l, state.weights, state.long).score)
    : ["high", "low"].map(l => score(p, l).score);
  $("headline").replaceChildren(make("b", { textContent: two(hex ? hex.score : current.score) }),
    `${two(range[0])} with high traffic, ${two(range[1])} with low`);
  const series = [{ name: p.name, parts: current.parts, color: "--series-1" }];
  if (hex) series.push({ name: "This hexagon", parts: hex.parts, color: "--series-2" });
  $("radar").innerHTML = radar(names, series);
  if (hex) {
    const keys = make("div", { className: "keys" });
    series.forEach(x => { const i = make("i"); i.style.borderColor = `var(${x.color})`;
      keys.append(make("span", {}, i, x.name)); });
    $("radar").append(keys);
  }
  const box = $("rides"); box.replaceChildren();
  if (!hex) { box.append(make("p", { textContent: "Click a hexagon to see its best rides." })); return; }
  drawn(state.hex).best.forEach((b, k) => {
    const i = make("i", { className: k ? "dash" : "" }); i.style.borderColor = "var(--series-2)";
    const what = k ? "Best long ride" : "Best short ride";
    box.append(make("p", {}, make("span", { className: "keys" }, make("span", {}, i, what)),
      b ? `${b.ride.km} km, ${b.ride.climb} m of climbing, about ${b.ride.stops} stops` : "None found.",
      b ? routeLinks(`${p.name} ${k ? "long" : "short"} ride, ${Math.round(b.ride.km)} km`, b.ride.line) : ""));
  });
  if (drawn(state.hex).best.some(b => !b))
    box.append(make("p", { className: "note", textContent: "No ride leaves this home without more than 800 m on busy roads, there and back combined. Homes nearby may do better." }));
  if (state.level !== "middle")
    box.append(make("p", { className: "note", textContent: "Rides are drawn for the middle traffic estimate." }));
  const back = make("button", { textContent: "Back to " + p.name });
  back.onclick = () => { state.hex = null; update(); }; box.append(back);
}

function table() {
  const head = make("tr", {}, ...["Place", "Score", "Range", ...names.map(k => LABELS[k])]
    .map(t => make("th", { textContent: t, scope: "col" })));
  const rows = data.places.map(p => ({ p, s: score(p), lo: score(p, "high").score, hi: score(p, "low").score }))
    .sort((a, b) => b.s.score - a.s.score)
    .map(({ p, s, lo, hi }) => make("tr", {}, ...[p.name, two(s.score), `${two(lo)} to ${two(hi)}`, ...s.parts.map(two)]
      .map(t => make("td", { textContent: t }))));
  $("table").replaceChildren(make("thead", {}, head), make("tbody", {}, ...rows));
}

const legend = () => $("legend").replaceChildren(...legendSteps(STEPS), "Faint: not enough data");

function update() {
  current = score(data.places[state.place]);
  [...$("places").children].forEach((b, i) => b.setAttribute("aria-pressed", i === state.place));
  if (ready) { map.getSource("hexes").setData(hexFeatures()); map.getSource("rides").setData(rideFeatures()); }
  detail(); table(); legend();
}

function sliders() {
  const box = $("sliders"); box.replaceChildren();
  const add = (label, value, max, show, set) => {
    const out = make("output", { textContent: show(value) });
    const input = make("input", { type: "range", min: 0, max, step: 1, value, ariaLabel: label });
    input.oninput = () => { out.textContent = show(+input.value); set(+input.value); update(); };
    box.append(make("label", { className: "slider" }, make("span", {}, label, out), input));
  };
  names.forEach(k => add(LABELS[k], state.weights[k], 60, String, v => { state.weights[k] = v; }));
  add("Share of long rides", Math.round(state.long * 100), 100, v => v + "%", v => { state.long = v / 100; });
}

data.places.forEach((p, i) => {
  const b = make("button", { textContent: p.name });
  b.onclick = () => { state.place = i; state.hex = null; $("tip").hidden = true; update(); map && map.jumpTo({ center: p.center, zoom: 11.4 }); };
  $("places").append(b);
});
$("level").onchange = e => { state.level = e.target.value; update(); };
$("reset").onclick = () => {
  state.weights = { ...data.weights }; state.long = data.longShare; state.level = $("level").value = "middle";
  sliders(); update();
};
sliders(); update();

if (window.maplibregl) {
  const style = () => "https://tiles.openfreemap.org/styles/" + (dark.matches ? "dark" : "positron");
  map = new maplibregl.Map({ container: "map", style: style(), attributionControl: { compact: true }, center: data.places[0].center, zoom: 11.4 });
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }));
  map.on("style.load", addLayers);
  dark.addEventListener("change", () => { ready = false; map.setStyle(style()); update(); });
  map.on("mousemove", "hex-fill", e => {
    const i = e.features[0].properties.i, c = current.cells[i], tip = $("tip");
    map.getCanvas().style.cursor = c ? "pointer" : "";
    tip.textContent = c ? `Score ${two(c.score)}. Click for its rides.` : "Not enough data: no residential junction here.";
    tip.style.left = e.point.x + "px"; tip.style.top = e.point.y + "px"; tip.hidden = false;
  });
  map.on("mouseleave", "hex-fill", () => { $("tip").hidden = true; map.getCanvas().style.cursor = ""; });
  map.on("click", "hex-fill", e => {
    const i = e.features[0].properties.i;
    if (current.cells[i]) { state.hex = i; update(); showRides(); }
  });
} else $("map").textContent = "The map library couldn't load. The scores and table still work.";
