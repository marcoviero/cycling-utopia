"""The map page rescoring in JavaScript must agree with the Python model."""

import json
import shutil
import subprocess

import numpy as np
import pandas as pd
import pytest

from cycling_utopia import score
from cycling_utopia.areas import ROOT
from cycling_utopia.map_data import encode
from cycling_utopia.rides import score_doors

RIDES = sorted(score.RIDE_MIX)


def test_polyline_matches_the_published_example():
    points = np.array([[-120.2, 38.5], [-120.95, 40.7], [-126.453, 43.252]])
    assert encode(points) == "_p~iF~ps|U_ulLnnqC_mqNvxq`@"


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")
@pytest.mark.parametrize("weights", [score.WEIGHTS, dict(zip(score.WEIGHTS, (10, 40, 0, 5, 30)))])
def test_page_scores_match_python(weights):
    rng = np.random.default_rng(1)
    rows, cells = [], []
    for door in range(40):
        lists = []
        for ride_m in RIDES:
            found = []
            for _ in range(rng.integers(0, 4)):
                parts = dict(zip(score.WEIGHTS, rng.random(5) ** 0.4, strict=True))
                bad = float(rng.random() * 0.5)
                value = score.total_score(parts, weights) * float(score.misery_factor(bad))
                found.append({"door": door, "ride_m": ride_m, "value": value, "bad": bad} | parts)
            found.sort(key=lambda r: -r["value"])
            rows += [r | {"rank": i} for i, r in enumerate(found, start=1)]
            # Hand the page its rides in the wrong order: it has to rank them itself.
            lists.append(
                [{"parts": [r[k] for k in score.WEIGHTS], "bad": r["bad"]} for r in found[::-1]]
            )
        cells.append({"rides": {"middle": lists}})
    expected = score_doors(pd.DataFrame(rows), range(40), weights)
    data = {
        "weights": score.WEIGHTS,
        "floor": score.FLOOR,
        "worth": score.WORTH_RIDING,
        "variety": score.VARIETY,
        "allowed": score.MISERY_ALLOWED,
    }
    script = """
    const {data, cells, weights, long} = JSON.parse(require("fs").readFileSync(0));
    const s = require(process.argv[1])(data);
    console.log(JSON.stringify(s.place({cells}, "middle", weights, long)));
    """
    run = subprocess.run(
        ["node", "-e", script, str(ROOT / "site/score.js")],
        input=json.dumps(
            {"data": data, "cells": cells, "weights": weights, "long": score.RIDE_MIX[RIDES[-1]]}
        ),
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    got = json.loads(run.stdout)
    assert [c["score"] for c in got["cells"]] == pytest.approx(expected["total"].tolist())
    assert got["score"] == pytest.approx(expected["total"].median())
    parts = np.array([c["parts"] for c in got["cells"]])
    assert parts == pytest.approx(expected[list(score.WEIGHTS)].to_numpy())
