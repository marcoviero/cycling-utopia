# Code guide

A walk through the code for someone new to it, in reading order. It covers scoring version 11. [scoring-spec.md](scoring-spec.md) is the source of truth for every rule and result; this guide only explains how the code carries them out.

## 0. The one-paragraph idea

Open data about roads, hills, land, weather and traffic goes in. A score from 0 to 1 for living somewhere, as a road cyclist, comes out. The code picks random homes in a place, searches the road network for the best real rides from each door, measures every km of those rides, and turns the measurements into five component scores and one total. A place scores the median of its homes. **It scores rides from a front door, not roads and not towns.** The scoring isn't machine learning: every rule and weight was written down by hand. One input is: for whole states, `surface.py` trains a small model to guess which roads are paved.

## 1. See it work first

```sh
uv run pytest -q
```

69 tests, about 10 seconds. None needs downloaded data: two that use census files skip themselves without them, and the ones that run the map's JavaScript need Node. The ones to know are in `tests/test_synthetic_networks.py`: made-up towns whose right order is known in advance. A town whose quiet streets carry on across the main roads must beat one whose side streets never line up, and one made of cul-de-sacs.

If `data/processed/` is filled, this turns saved rides into Woodside's scores without searching again:

```python
import pandas as pd
from cycling_utopia.rides import score_doors

rides = pd.read_parquet("data/processed/woodside-rides.parquet")
rides = rides[rides["traffic"] == "middle"]
print(score_doors(rides, rides["door"].unique()).drop(columns="door").median())
```

Expect a `total` of about 0.88, and look for which component is lowest (here scenery). Building a place from raw files (`python -m cycling_utopia.build woodside`) uses six processes, so don't start with it.

## 2. The inputs

All of them are listed, with licenses, in `data/README.md`. Nothing under `data/` is in git except that file.

- **Roads** come from OpenStreetMap (OSM), the volunteer-made map.
- **Traffic** is published for bigger roads in the US highway agency's HPMS (Highway Performance Monitoring System). For the rest it is **estimated**, with a low, middle and high reading.
- **Road surface** is often missing from OSM. For whole states it is filled in from Forest Service and Bureau of Land Management road files, and guessed where those are silent too.
- **Elevation, tree cover, land cover, weather and population** are grids, sampled along each road.
- **The author's opinions** are inputs too: ratings of a few places, blind labels of 88 roads, and expectations per state in `docs/`.

## 3. The top: scoring one place

Start at `src/cycling_utopia/build.py:122`, the function `build`. (The line number will drift; the name won't.) It runs in this order:

```text
load_network -> measured_network -> ready_network -> pick_doors -> find_rides -> score_doors
   (osm.py)      (components.py,      (counts.py,      30 homes     (rides.py)    (rides.py,
                  traffic.py)          conditions.py)                              score.py)
```

1. `measured_network` reads the roads and adds what never depends on the rules: slope, trees, people, estimated traffic. It is slow, so it is cached.
2. `ready_network` adds published traffic, built-up land, car speed and the weather at each junction.
3. `pick_doors` draws 30 random residential junctions within 4 km of the centre.
4. `find_rides` runs for each traffic level and ride length, and returns one row per ride: up to three rides per home.
5. `score_doors` turns those rows into one score per home. The median is the place's score.

## 4. The design map

Two small objects hold the rules, and most of the rest exists to feed them.

- `RideRules` in `connectors.py`: what a rider puts up with. How many cars feel easy, when a road is busy, what a crossing costs.
- `WEIGHTS` and the scoring functions in `score.py`: what a rider values, and which measurement earns 0 or 1.

The data structure everything shares is `Network` in `network.py`: a table of junctions and a table of streets. Each stage adds columns to it and hands it on. Think of a clipboard passed down a line of inspectors.

## 5. The core machine: effort

`RidingNetwork` in `connectors.py` turns traffic into **effort**, how many quiet km a km feels like. An easy road has effort 1 and a busy one 5. In between, effort rises with the logarithm of the traffic felt.

What feeds it: the traffic columns from `traffic.py` and `counts.py`, and `car_mph` from `conditions.py`. What it feeds: `rides.py`, which uses effort both to choose routes and to score them.

Focus on:

- `RidingNetwork.__init__`: the whole traffic rule in about 20 lines. Bike lanes halve the traffic felt, speed above 35 mph multiplies it, and streets bigger than residential get a lower limit in town.
- `Router` and `Tree` in `network.py`: shortest paths from one junction to all the others.

You can skip `dead_ends` and `quiet_betweenness`. They serve the quiet-connector definition, which no longer affects scores.

## 6. The modules, one at a time

Simplest first.

| Module | Read this first | In one line |
| --- | --- | --- |
| `score.py` | `total_scores` | Measurements in, 0-to-1 scores out. No data access |
| `areas.py` | `get_area` | The five places, and the lock that kept two of them unseen until the rules were frozen |
| `conditions.py` | `car_speed`, `good_days` | How fast cars go on each street, and how good the weather is at home |
| `traffic.py` | `estimate_traffic` | A table by road class, raised where many car trips would pass |
| `counts.py` | `use_counts` | Published traffic replaces estimates where a road matches |
| `components.py` | `near_streets` | Samples elevation, trees, land and people along each street |
| `osm.py` | `interpret` | What OSM tags mean for a rider; cuts roads at junctions |
| `download.py` | `download` | Fetches the raw files for one area |
| `hexes.py`, `map_data.py` | `ride_line` | One home per small hexagon, packed for `site/index.html` |
| `state_roads.py`, `state.py` | `measure_blocks` | The same reading and measuring, for a whole state in pieces |
| `agency_roads.py`, `surface.py` | `load`, then `main` | Which of a state's roads are paved: from tags, then agency files, then an estimate |
| `search.py` | `score_cell` | Scores 5 km cells across a state, quickly and then in full |
| `regions.py`, `state_map.py` | `ranking` | Joins good cells into regions, checks them, packs `site/state.html` |
| `labels.py`, `check_labels.py`, `stability.py`, `missing_tags.py` | their docstrings | The tests of the model that need real data |

The state path swaps the ends and keeps the middle:

```text
state_roads -> state -> agency_roads -> surface -> search -> regions -> state_map
 (read OSM)  (measure)   (download)     (paved?)   (score)   (group)    (web page)
```

`search.py` calls the same `find_rides` and `score_doors` as `build.py`, in passes:

- **`first`** scores 6 homes in every cell, with middle traffic only.
- **`lived-in`** and **`second`** score up to 30 new homes at all three traffic levels, in the best cells with at least 5,000 people and in the best cells anywhere. `unlucky` adds cells where two or more of the six homes had no ride but the others did well.
- **A name ending in `-gravel`** lets rides use gravel. The others stay on pavement.
- **`rescore`** applies a new way of combining rides to saved ones, without searching again.

These passes save up to seven rides per home and length (Oregon three), but the score still uses three.

`surface.py` is the one place with a trained model, scikit-learn's gradient-boosted trees. Think of it as a cautious witness: it only calls a road paved above a cut set so that about 90% of what it calls paved really is, so it misses some paved roads. `held_out` tests it on 10 km squares it hasn't seen. The five single places don't use it; there, a road with no surface tag is taken to be paved.

## 7. The hardest part: finding rides

`RideFinder` in `rides.py`. Trying every possible ride is hopeless, so it uses a trick: a ride is a way out to a turning point plus a way back.

1. `RideFinder.__init__` prices every street in six ways (`SEARCHES`), from "shortest" to "avoid dull and busy roads at almost any cost".
2. `best_rides` finds the cheapest route from the door to every junction, and home again, under each price.
3. `Tree.total` adds up length, climbing, stops and the rest along all those routes at once. Every junction is now a candidate turning point with known totals.
4. Candidates of the wrong length, or with over 805 m on busy roads, are dropped. The most promising 150 are traced street by street and scored exactly.
5. `pick_different` keeps up to three that are at least half different.

Skip the details of `Tree.total` at first. The takeaway: **the search only looks at good candidates, so a score can be slightly low, but the ride behind it is always real.**

## 8. From rides to one number

1. `ride_scores` gives each ride five scores: quiet riding, climbing, scenery, rideable days and flow (few stops).
2. `total_scores` combines them with a weighted geometric mean, so one weak part costs more than it would in an average.
3. `misery_factor` takes off for ugly or trafficky stretches beyond 15% of the ride.
4. `rides_score` takes the best ride, less 10% if only one of the others is worth doing (0.70 or more), and 20% if none is.
5. `score_doors` mixes short rides (33 km, 70%) and long ones (77 km, 30%).

## 9. How we know it works, and where it doesn't

- **The unit tests** check the machinery, and `tests/test_map.py` checks that the map's JavaScript scores like Python.
- **The real-world tests** are in the results log of the spec. The important ones to know are the failures: the model spots quiet connector roads no better than road type does, and the first statewide check failed.
- **Four outputs to understand:** the median score, its low and high traffic readings, the five component scores, and how much the median moves with a new draw of homes.
- **How good the surface guess is:** `python -m cycling_utopia.surface oregon check`. It needs the state's data.
- **Don't run together:** `build`, `hexes`, `state`, `search` and `state_map ... rides` each start several processes.

## 10. Suggested reading order

About two hours.

1. `score.py` (78 lines)
2. `tests/synthetic.py` (135 lines), then `tests/test_synthetic_networks.py` (69 lines)
3. `connectors.py`, as far as the effort rule (115 lines)
4. `rides.py` (290 lines), with section 7 beside it
5. `build.py` (161 lines)
6. `traffic.py` (140 lines) and `conditions.py` (76 lines)
7. `search.py` (325 lines)
8. `surface.py` (273 lines), only if you care about whole states

## 11. Where the reasoning is written down

| Question | Where |
| --- | --- |
| Why is this number what it is? | `docs/scoring-spec.md`, by version |
| What happened when it was run? | The change log at the end of the same file |
| What was the original idea? | `docs/plan.md` |
| Where does the data come from? | `data/README.md` |

## 12. Known limits

From the spec: quiet roads are the least counted, many country roads' surfaces are guessed, stop signs are partly guessed, roads end at the state line, driver behavior and weekend traffic aren't measured, and the rules were shaped by one rider's opinions.

## Redundancy review

A list of leads for the maintainers, not a refactoring plan.

| Where | What overlaps | Suggested consolidation | Risk |
| --- | --- | --- | --- |
| `labels.py`, `check_labels.py` against `build.py: ready_network` | **Confirmed.** Both build a network with `measured_network` and `use_counts`, and never set `car_mph`. It falls back to 25 mph, so a rerun would quietly ignore the speed rule added in version 9 | Use `ready_network` in both | Low |
| `missing_tags.py` | **Confirmed.** `ready_network` works out `car_mph` before `delete_tags` removes speed limits, so a rerun would miss the effect of lost speed tags on how fast traffic feels | Work out `car_mph` again after deleting | Low |
| `search.py: KNOWN` | **Confirmed.** Repeats scores from the spec by hand. California's and Portland's are from version 8, Atlanta's from version 11, so the `known` check compares some places with old numbers. It also draws new homes, which the spec replaced with a same-homes comparison | Update the numbers and the method together | Low |
| `state_roads.py: PROJECTION`, `regions.py: STATE_CODE`, `state.py: BORDER`, `site/state.html: STATES` | **Confirmed.** Adding a state means editing several lists in different files. Pennsylvania touched three | One table of states that the rest read | Low |
| `rides.py: score_doors`, `stability.py: place_score`, `site/score.js` | **Confirmed.** Three versions of the same door score. A test covers the JavaScript one, not `stability.py` | Add a test for `place_score` | Low |
| `components.py: add_weather`, `conditions.py: home_weather` | **Confirmed.** Both match streets or junctions to the nearest weather cell. The first still uses 100°F, and its result is only reported now | Drop the older one, or share the lookup | Medium: `rideable_days` is stored in cached files |
| `traffic.py: estimate_traffic`, `state.py: main` | **Confirmed.** The same "table or flow, whichever is higher" rule, written twice | A helper that takes the flow | Low |
| `osm.py: split_ways`, `state_roads.py: split` | **Confirmed**, but deliberate: the second handles a whole state, and a test checks that they agree | Leave | High: both feed every score |
