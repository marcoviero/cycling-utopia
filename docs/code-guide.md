# Code guide

A walk through the code for someone new to it, in reading order. It covers scoring version 11 in the United States, and the same scoring in France, Italy, Spain and Portugal. [scoring-spec.md](scoring-spec.md) is the source of truth for every rule and result; this guide only explains how the code carries them out.

## 0. The one-paragraph idea

Open data about roads, hills, land, weather and traffic goes in. A score from 0 to 1 for living somewhere, as a road cyclist, comes out. The code picks random homes in a place, searches the road network for the best real rides from each door, measures every km of those rides, and turns the measurements into five component scores and one total. A place scores the median of its homes. **It scores rides from a front door, not roads and not towns.** The scoring isn't machine learning: every rule and weight was written down by hand. One input is: for whole states and European regions, `surface.py` trains a small model to guess which roads are paved.

## 1. See it work first

```sh
uv run pytest -q
```

110 tests, about 10 seconds. None needs downloaded data: two that use census files skip themselves without them, and the ones that run the map's JavaScript need Node. The ones to know are in `tests/test_synthetic_networks.py`: made-up towns whose right order is known in advance. A town whose quiet streets carry on across the main roads must beat one whose side streets never line up, and one made of cul-de-sacs.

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

The American ones are logged, with licenses, in `data/README.md`. It has no European ones yet: those are in the note at the top of `europe.py`, in the spec's "France and Italy" section, and in the credits under each map in `site/state.html`. Nothing under `data/` is in git except that README.

- **Roads** come from OpenStreetMap (OSM), the volunteer-made map.
- **Traffic** is published for bigger roads in the US highway agency's HPMS (Highway Performance Monitoring System), and by some departments, regions and cities in Europe. For the rest it is **estimated**, with a low, middle and high reading.
- **Road surface** is often missing from OSM. For whole states it is filled in from Forest Service and Bureau of Land Management road files, and guessed where those are silent too. Europe has no such files, so there it is tags, then a guess.
- **Elevation, tree cover, land cover, weather and population** are grids, sampled along each road. Only population comes from the same source on both continents. European weather includes wind; American weather doesn't, because no wind map there was trusted. So the scores of the two shouldn't be compared yet.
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

Three small objects hold the rules, and most of the rest exists to feed them.

- `RideRules` in `connectors.py`: what a rider puts up with. How many cars feel easy, when a road is busy, what a crossing costs.
- `WEIGHTS` and the scoring functions in `score.py`: what a rider values, and which measurement earns 0 or 1.
- `REGIONS` in `country.py`: every state and region that can be scored. Each `Region` names its map grid, its road files, its outline and its `Country`, which holds what differs by country: typical speed limits, typical traffic, which streets have homes, and which sources to read. The scoring rules are the same everywhere and aren't in it.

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
| `country.py` | `Country`, `Region`, then `REGIONS` | What differs from place to place. The United States is the default |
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
| `regions.py`, `state_map.py` | `ranking` | Joins good cells into regions, checks them, and packs a data file for `site/state.html` |
| `europe.py` | `elevation`, `land`, `weather_at_height` | European heights, land and weather, in the form of the American ones (section 7) |
| `french_counts.py`, `city_counts.py`, `piedmont.py` | `published` in the first two, `matched` in the last | Places published European traffic on the right streets |
| `traffic_check.py`, `italian_counts.py` | `verdict`, `report` | Compare estimated traffic with real counts. They change no score |
| `labels.py`, `check_labels.py`, `stability.py`, `missing_tags.py` | their docstrings | The tests of the model that need real data |

The state path swaps the ends and keeps the middle. In the code, a "state" can also be a European region:

```text
state_roads -> state -> agency_roads -> surface -> search -> regions -> state_map
 (read OSM)  (measure)   (download)     (paved?)   (score)   (group)    (web page)
```

European regions skip `agency_roads`.

`search.py` calls the same `find_rides` and `score_doors` as `build.py`, in passes:

- **`first`** scores 6 homes in every cell, with middle traffic only.
- **`lived-in`** and **`second`** score up to 30 new homes at all three traffic levels, in the best cells with at least 5,000 people (up to 300) and in the best cells anywhere (450; 600 in Pennsylvania). `unlucky` adds cells where two or more of the six homes had no ride but the others did well.
- **A name ending in `-gravel`** lets rides use gravel. The others stay on pavement.
- **`check`** scores 150 random cells in full, to see whether `first` missed any good ones.
- **`rescore`** applies a new way of combining rides to saved ones, without searching again. **`reweather`** does the same with new weather, in Europe only.

These passes save up to seven rides per home and length (Oregon three), but the score still uses three.

`surface.py` is the one place with a trained model, scikit-learn's gradient-boosted trees. Think of it as a cautious witness: it only calls a road paved above a cut set so that about 90% of what it calls paved really is, so it misses some paved roads. `held_out` tests it on 10 km squares it hasn't seen. The five single places don't use it; there, a road with no surface tag is taken to be paved.

## 7. Europe: other sources, same machine

Think of `europe.py` as a plug adapter. `state.py: measure_block` asks it for heights and land instead of asking `download.py`, and gets files of the same shape back, so `components.py` measures them without knowing where they came from.

```text
country.py: REGIONS ->  state.py: measure_block  -> components.py -> the same search and score
 (european = True)      | europe.py: elevation, land
                        state.py: main
                        | europe.py: weather_at_height
                        | french_counts.py: published -> city_counts.py: published (for CITIES)
                        | piedmont.py: matched        (Piedmont only)
```

Focus on:

- `elevation`: one national height model per grid, with gaps near roads filled from the neighbors' models. Most of the file is this. Skip the `fill_from_...` functions; each says "ask that country for the missing squares".
- `land`: turns tree cover, paved ground and the CORINE land map into the land-cover codes the US uses. For regions in `WITHOUT_PAVING_MAP` (Rome and Lisbon), `built_up` stands in for the paving map, which couldn't be downloaded.
- `weather_at_height`: daily weather moved to each home's own height. A windy day, averaging 6 m/s or more, isn't a good one.
- `french_counts.py: match` and `spread`: a count is a point with a road number. `match` finds its street, and `spread` carries it along that road to the next big junction, 3 km at most. Despite the name, `published` there is the way in for every European region but Piedmont. Cities that publish no road numbers are in `city_counts.py`, one function each.

A region's roads reach about 45 km past its edge, so rides can leave it. `search.py: in_region` keeps the homes inside. A region with `joins` in `REGIONS`, such as `pyrenees-west`, is only a map: it shows areas already scored, and nothing is searched for it again.

To add a region, start with a `Region` in `country.py`. Its speed limits come from `conditions.py: typical_limits`, and its name and notes go in `site/state.html`. The spec's "France and Italy" section lists the checks it must pass. Several sources must be fetched by hand, and the scripts that fetched them aren't in the repo.

## 8. The hardest part: finding rides

`RideFinder` in `rides.py`. Trying every possible ride is hopeless, so it uses a trick: a ride is a way out to a turning point plus a way back.

1. `RideFinder.__init__` prices every street in six ways (`SEARCHES`), from "shortest" to "avoid dull and busy roads at almost any cost".
2. `best_rides` finds the cheapest route from the door to every junction, and home again, under each price.
3. `Tree.total` adds up length, climbing, stops and the rest along all those routes at once. Every junction is now a candidate turning point with known totals.
4. Candidates of the wrong length, or with over 805 m on busy roads, are dropped. The most promising 150 are traced street by street and scored exactly.
5. `pick_different` keeps up to three that are at least half different.

Skip the details of `Tree.total` at first. The takeaway: **the search only looks at good candidates, so a score can be slightly low, but the ride behind it is always real.**

**The routes on the map are picked differently from the rides in the score.** `state_map.py` calls `rides_to_show` instead of `best_rides`. It adds `loops`, rides whose way home avoids the roads of the way out, and sorts all of them as if riding the same road twice cost up to 15%. The scores use none of this.

## 9. From rides to one number

1. `ride_scores` gives each ride five scores: quiet riding, climbing, scenery, rideable days and flow (few stops).
2. `total_scores` combines them with a weighted geometric mean, so one weak part costs more than it would in an average.
3. `misery_factor` takes off for ugly or trafficky stretches beyond 15% of the ride.
4. `rides_score` takes the best ride, less 10% if only one of the others is worth doing (0.70 or more), and 20% if none is.
5. `score_doors` mixes short rides (33 km, 70%) and long ones (77 km, 30%).

## 10. How we know it works, and where it doesn't

- **The unit tests** check the machinery, and `tests/test_map.py` checks that the map's JavaScript scores like Python.
- **The real-world tests** are in the results log of the spec. The important ones to know are the failures: the model spots quiet connector roads no better than road type does, and the first statewide check failed.
- **Four outputs to understand:** the median score, its low and high traffic readings, the five component scores, and how much the median moves with a new draw of homes.
- **How good European traffic is:** `python -m cycling_utopia.traffic_check girona`. It needs the region's data, and a region with counts. In the result, `error` is the factor that half the counted roads stay within, and `lean` is above 1 if estimates are too high. Rome, Lisbon and some others have no counts to check against.
- **How good the surface guess is:** `python -m cycling_utopia.surface oregon check`. It needs the state's data.
- **Don't run together:** `build`, `hexes`, `state`, `search` and `state_map ... rides` each start several processes.

## 11. Suggested reading order

About two and a half hours.

1. `score.py` (78 lines)
2. `tests/synthetic.py` (135 lines), then `tests/test_synthetic_networks.py` (69 lines)
3. `connectors.py`, as far as the effort rule (115 lines)
4. `rides.py` (387 lines; leave `loops` and `repeated` for later), with section 8 beside it
5. `build.py` (161 lines)
6. `traffic.py` (122 lines), `conditions.py` (117 lines), and the first half of `country.py` (409 lines, mostly tables)
7. `state.py: measure_block` and `main`, then `search.py` (404 lines)
8. `surface.py` (284 lines), only if you care how roads without a surface tag are handled
9. `europe.py` (715 lines), with section 7 beside it, only if you care about Europe

## 12. Where the reasoning is written down

| Question | Where |
| --- | --- |
| Why is this number what it is? | `docs/scoring-spec.md`, by version |
| What happened when it was run? | The change log at the end of the same file |
| Why these European sources and checks? | "France and Italy" in the same file, and `docs/europe-feasibility.md` |
| What was the original idea? | `docs/plan.md` |
| Where does the data come from? | `data/README.md` |

## 13. Known limits

From the spec: quiet roads are the least counted, many country roads' surfaces are guessed, stop signs are partly guessed, roads end at the state line (in the US), driver behavior and weekend traffic aren't measured, and the rules were shaped by one rider's opinions. In Europe, traffic settings were fitted in one French department and reused everywhere. They came out too low on small streets in some cities, and aren't checked where no counts were found.

## Redundancy review

A list of leads for the maintainers, not a refactoring plan.

| Where | What overlaps | Suggested consolidation | Risk |
| --- | --- | --- | --- |
| `traffic.py: estimate_traffic`, `state.py: main`, `traffic_check.py: compare`, `piedmont.py: main`, `italian_counts.py: compare_imperia` | **Confirmed.** The same "table or trips, whichever is higher" rule, written five times. If one changed alone, the checks would test another estimate than the scores use | One helper that takes the trips | Low |
| `check_labels.py: judge` against `build.py: ready_network` | **Confirmed.** It builds a network with `measured_network` and `use_counts`, and never sets `car_mph`. That falls back to 25 mph, so a rerun would quietly ignore the speed rule added in version 9 | Use `ready_network` | Low |
| `missing_tags.py` | **Confirmed.** `ready_network` works out `car_mph` before `delete_tags` removes speed limits, so a rerun would miss the effect of lost speed tags on how fast traffic feels | Work out `car_mph` again after deleting | Low |
| `search.py: KNOWN` | **Confirmed.** Repeats scores from the spec by hand. California's and Portland's are from version 8, Atlanta's from version 11, so the `known` check compares some places with old numbers | Update the numbers and the method together | Low |
| `search.py: in_region`, `regions.py: nearest_town` | **Confirmed.** Both choose files by country, with the same chain of questions. Each new country has to be added to both, and has its own field in `Region` | One `Region` field for the folder and the codes | Low |
| `french_counts.py: match`, `city_counts.py: bordeaux`, `on_named_streets`, `clearly_on` | **Confirmed.** Four versions of "the nearest street within reach that fits". Only the test of what fits differs | One search that takes that test | Medium: `counted` roads feed finished scores |
| `rides.py: score_doors`, `stability.py: place_score`, `site/score.js` | **Confirmed.** Three versions of the same door score. A test covers the JavaScript one, not `stability.py` | Add a test for `place_score` | Low |
| `components.py: add_weather`, `conditions.py: home_weather` | **Confirmed.** Both match streets or junctions to the nearest weather cell. The first still uses 100°F and no wind, and its result is only reported now | Drop the older one, or share the lookup | Medium: `rideable_days` is stored in cached files |
