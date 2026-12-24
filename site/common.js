// Drawing helpers shared by the city map (app.js) and the state map (state.js).
const LABELS = { quiet_riding: "Quiet riding", climbing: "Climbing", scenery: "Scenery",
  rideable_days: "Good weather", flow: "Few stops" };
const dark = matchMedia("(prefers-color-scheme: dark)");
// One hue, seven steps. Low scores fade toward the background in both themes.
const STEPS = [0, .3, .4, .5, .6, .7, .8];
const BLUES = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"];
const ramp = () => dark.matches ? [...BLUES].reverse() : BLUES;
const color = (v, steps = STEPS) => ramp()[steps.filter(s => v >= s).length - 1];
const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const $ = id => document.getElementById(id);
const make = (tag, props = {}, ...kids) => {
  const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e;
};
const two = v => v === null ? "–" : v.toFixed(2);

// The words and colored steps at the top of a legend.
function legendSteps(steps) {
  const box = make("div", { className: "steps" });
  ramp().forEach((c, i) => { const b = make("i"); b.style.background = c;
    box.append(make("div", {}, b, i ? String(steps[i]).replace(/^0/, "") : "0")); });
  return [dark.matches ? "Score, lighter is better" : "Score, darker is better", box];
}

function decode(text) {
  const out = []; let i = 0, y = 0, x = 0;
  const next = () => {
    let shift = 0, value = 0, b;
    do { b = text.charCodeAt(i++) - 63; value |= (b & 31) << shift; shift += 5; } while (b >= 32);
    return value & 1 ? ~(value >> 1) : value >> 1;
  };
  while (i < text.length) { y += next(); x += next(); out.push([x / 1e5, y / 1e5]); }
  return out;
}

function radar(names, series) {
  const R = 88, cx = 160, cy = 118, n = names.length;
  const at = (k, v) => { const a = 2 * Math.PI * k / n - Math.PI / 2;
    return [cx + R * v * Math.cos(a), cy + R * v * Math.sin(a)]; };
  const ring = v => names.map((_, k) => at(k, v).map(x => x.toFixed(1)).join(",")).join(" ");
  let s = `<svg viewBox="0 0 320 236" role="img" aria-label="${series.map(x => x.name + ": " +
    names.map((k, i) => LABELS[k] + " " + two(x.parts[i])).join(", ")).join("; ")}">`;
  for (const v of [.25, .5, .75, 1])
    s += `<polygon points="${ring(v)}" fill="none" stroke="var(${v === 1 ? "--axis" : "--grid"})"/>`;
  names.forEach((k, i) => {
    const [x, y] = at(i, 1), [tx, ty] = at(i, 1.13), right = tx > cx + 5, left = tx < cx - 5;
    s += `<line x1="${cx}" y1="${cy}" x2="${x}" y2="${y}" stroke="var(--grid)"/>` +
      `<text x="${tx}" y="${ty + (ty > cy ? 9 : 0)}" text-anchor="${right ? "start" : left ? "end" : "middle"}">${LABELS[k]}</text>`;
  });
  series.forEach(x => {
    const pts = x.parts.map((v, k) => at(k, v));
    s += `<polygon points="${pts.map(p => p.map(q => q.toFixed(1)).join(",")).join(" ")}" fill="var(${x.color})" fill-opacity=".12" stroke="var(${x.color})" stroke-width="2"/>`;
    pts.forEach(([a, b], k) => { s += `<circle cx="${a}" cy="${b}" r="4" fill="var(${x.color})" stroke="var(--surface)" stroke-width="2"><title>${x.name}, ${LABELS[names[k]]}: ${two(x.parts[k])}</title></circle>`; });
  });
  return s + "</svg>";
}
