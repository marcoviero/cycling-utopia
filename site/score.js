// The scoring rules from src/cycling_utopia/score.py, so the sliders can recombine saved rides.
// tests/test_map.py checks that both give the same numbers.
(function (root) {
  const median = list => {
    const s = [...list].sort((a, b) => a - b), n = s.length;
    return n ? (s[(n - 1) >> 1] + s[n >> 1]) / 2 : null;
  };

  function make(data) {
    const names = Object.keys(data.weights);

    function rideValue(ride, weights) {
      const sum = names.reduce((t, k) => t + weights[k], 0);
      if (!sum) return 0;
      const log = names.reduce(
        (t, k, i) => t + weights[k] * Math.log(Math.max(ride.parts[i], data.floor)), 0);
      return Math.exp(log / sum) * (1 - Math.max(ride.bad - data.allowed, 0));
    }

    // Rides of one length, best first for this rider.
    const ranked = (rides, weights) => rides
      .map(ride => ({ ride, value: rideValue(ride, weights) }))
      .sort((a, b) => b.value - a.value);

    function lengthScore(list) {
      if (!list.length) return 0;
      const others = list.slice(1).filter(r => r.value >= data.worth).length;
      return list[0].value * data.variety[Math.min(others, data.variety.length - 1)];
    }

    // One hexagon: its score, its best short and long ride, and that pair's component scores.
    function cell(c, level, weights, longShare) {
      if (!c.rides) return null;
      const share = [1 - longShare, longShare];
      const lists = c.rides[level].map(rides => ranked(rides, weights));
      return {
        score: lists.reduce((t, list, i) => t + share[i] * lengthScore(list), 0),
        best: lists.map(list => list[0] || null),
        parts: names.map((_, k) => lists.reduce(
          (t, list, i) => t + (list[0] ? share[i] * list[0].ride.parts[k] : 0), 0)),
      };
    }

    function place(p, level, weights, longShare) {
      const cells = p.cells.map(c => cell(c, level, weights, longShare));
      const good = cells.filter(Boolean);
      return {
        cells,
        score: median(good.map(c => c.score)),
        parts: names.map((_, k) => median(good.map(c => c.parts[k]))),
      };
    }
    return { names, cell, place };
  }
  if (typeof module !== "undefined") module.exports = make; else root.makeScorer = make;
})(this);
