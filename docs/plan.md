# cycling-utopia plan

## Context

This is a tool for the cycling community, built because its author wished it existed. It helps road cyclists find where they would want to live (first) or visit (later), and shows whether any good places are overlooked. The author's preferences set the defaults; every rider can change them. Finding nothing new is an acceptable result. The repo is only scaffolding today. This plan covers a first milestone on three areas, the tests that could prove the model wrong, and the conditions for scaling up.

In this document, "you" means the author.

## What the interview settled

| Topic | Decision |
| --- | --- |
| Unit | A starting point ("front door"), summarized to towns for display |
| Audience | The cycling community. Adjustable preferences are a core feature |
| Purpose | Places to live first. Places to visit later, from the same components |
| Ride length | 70% short rides (1.5 h), 30% long rides (3.5 h). Adjustable |
| Climbing | Woodside-size climbs earn full credit, with nothing extra for Alpine ones. Rollers cost only a little |
| Busy roads | Crossing is fine. Riding along one is tolerable up to about 0.5 mile in total |
| Rule out for moving | Busy roads just to get out, bad air or smoke, more than 2 months lost to cold or ice |
| Air versus riding | Kept separate. Pasadena can ride as an 8 and still be flagged for air |
| Spoilers | Stop signs and lights, rough or unpaved roads, aggressive drivers, dogs |
| Repetition | Not a problem for you, so loop variety is a diagnostic, not a component |
| Housing, airports, healthcare | Shown beside the score, never in it |
| Combining | Weak spots hurt more than an average would allow |
| Your ride files | Not used |
| Budget | $100 for cloud computing |

**Your ratings, recorded before any model exists:**

| Place | Score | Role |
| --- | --- | --- |
| Woodside / Stanford | 10 | Build |
| Atlanta | 8 | Build |
| San Fernando Valley, flat middle | 3 or lower | Build |
| Pasadena, Rose Bowl | 8 | **Held out** |
| Portland | 7: flat, stoplights, rain | **Held out** |
| Sumiyoshitaisha, Osaka | 8 | Later, non-US test |
| Brampton | 7 twenty years ago, about 5 now | Later, non-US test |
| Toronto | 6 | Later, non-US test |

Seven or eight ratings can expose a bad model, but they can't train one.

## Scoring

### Components

Each is scaled 0 to 1 against fixed anchors written down before the first run, not against the best place in the sample.

| Component | Weight | Computed as | Likely to fail when |
| --- | --- | --- | --- |
| Quiet reach | 45 | km of distinct quiet, paved, public road usable on a closed ride from the door | Traffic estimate is wrong; private roads aren't tagged |
| Climbing | 15 | Biggest sustained climb reachable quietly, plus metres climbed per km. Flattens out at Woodside scale | Bridges, tunnels and noisy elevation |
| Scenery | 15 | Tree canopy and natural land within 100 m of those quiet roads | Open coast, desert and farmland score too low on canopy alone |
| Rideable days | 15 | Share of days that are dry, above 40°F and not extremely hot | Coastal fog and hills inside a 4 km weather cell |
| Flow | 10 | Signals and stop signs per km | Stop signs missing from OSM |

- **Total:** a weighted geometric mean, with each component floored at 0.05. As a check on your answers, a rollers-only place at 0.6 on climbing loses about 7%, and a flat place at 0.1 loses about 29%.
- **Filters, not points:** door exit (more than 0.5 mile along busy road before the first quiet network), air and smoke, winter.
- **Paved surface is a gate:** known unpaved roads leave the network. Unknown surfaces stay in but are counted and reported.
- **Not scored, stated openly:** driver behavior, dogs, sight lines and weekend tourist traffic. I found no usable national data for these. Fatal cyclist crashes are too rare to score a neighborhood, so they are at most a map layer.
- **Radar chart:** used to display a place's profile. Never ranked by area.

### Quiet connector: two definitions to compare

Both start from the same quiet network: paved, public roads with low estimated car traffic, plus busy-road links of up to 0.5 mile in total and penalized crossings.

- **A. Road level.** A quiet road is a connector if it (1) isn't on a dead-end branch, and (2) lies on many quiet paths between points 2 to 15 km apart (betweenness limited to riding distance). This colors the map.
- **B. Door level.** From one door, how much of the surroundings can be reached by quiet roads with a detour of at most 25% over the shortest route by any road? The 25% comes from the low-stress connectivity work by Mekuria, Furth and Nixon; 50% is also tested, since a sport rider minds detours less.

B feeds the score through quiet reach, and A explains it. **Diagnostics only:** the ratio of arterial crossings to distance along arterials, the number of distinct loops, and street-orientation entropy. A grid can be excellent if its streets are quiet, so irregularity shouldn't earn points unless it predicts something.

### Traffic on uncounted roads

This is the hardest part of the project. Start with a transparent table: traffic range by OSM road class, urban or rural, speed and lanes. Then add one feature that matters for connectors, the road's role as a car shortcut (population-weighted driving betweenness).

- Every road gets a **low, middle and high** estimate, and the ranges carry through to the final score.
- "Quiet" defaults to 2,000 cars a day, tested from 1,000 to 3,000. Furth calls his 3,000 cut-off "somewhat arbitrary" and cites Dutch guidance that sharing works well below 2,000.
- Error is reported **only on minor roads**, holding out whole geographic blocks. Accuracy on highways doesn't count.
- A rural main road that is the only link between towns must come out busy. This is a named test.

**Machine learning** has to beat this table on held-out minor-road counts to earn a place. A graph neural network or transformer would learn from those counts, never from your handful of ratings.

## Data

"Confirmed" means I read it on the source's own page this session.

| Need | Source | Status | European equivalent |
| --- | --- | --- | --- |
| Roads | OpenStreetMap via Geofabrik: California 1.2 GB, Georgia 343 MB, Oregon 245 MB, US 11.5 GB | Confirmed, ODbL. Rural tag completeness **not confirmed**: I found no published rate, so milestone 1 measures it | Same |
| Traffic | FHWA HPMS 2024 | Free, but one catalog entry says public and another carries conflicting access labels. FHWA's own pages timed out. Search excerpts of its manual say **local roads and rural minor collectors have no section-level counts** | By country |
| Local counts | Caltrans; LA County; Georgia DOT | Caltrans is **state highways only**. LA County is a search form, mostly unincorporated areas. Georgia's local coverage and terms unconfirmed | By country |
| Elevation | USGS 3DEP, about 10 m | Confirmed, free, no use restrictions | Copernicus GLO-30 (30 m, registration) |
| Tree canopy | USFS / NLCD, 30 m, through 2025 | Confirmed, free | ESA WorldCover 2021, 10 m, CC BY |
| Weather | gridMET, 4 km, daily | Confirmed, CC0 | ERA5-Land, 9 km, CC BY |
| Fine particles | SatPM, 1 km, through 2023 | Confirmed, CC BY | Not checked |
| Ozone | EPA AirData monitors | Files confirmed, terms not found | Not checked |
| Smoke | Stanford ECHO Lab, 10 km daily, 2006 to 2023 | **No license stated.** Ask before publishing derived results | Not checked |
| Population | GHSL, 100 m | Confirmed, reuse with credit | Same |
| Crashes | NHTSA FARS | Site refused automated reading; coordinates and terms unconfirmed | Not checked |
| Housing, airports, hospitals | Not yet checked | Milestone 2 | Not checked |

**Publishing.** A rendered map is probably a "Produced Work" under OSM's guideline, needing credit. A downloadable table of scored roads is probably a derived database that must be shared under ODbL. This is my reading, not legal advice. The simplest answer is to publish scored data under ODbL.

### Popularity: leave it out for now

You wanted popularity as an adjustable signal with commuting filtered out. I can't find a permitted source, so there is no popularity slider yet.

- **Strava API:** the June 2026 policy bans using its data for "development, training, evaluation, or operation of any AI Application", including derived and aggregated data. It also bars processing it for analytics.
- **Strava website:** the terms prohibit automated collection.
- **Strava Metro:** aimed at planners and agencies, bans machine-learning use, and requires review before publication.
- **Suunto:** says it doesn't offer API access for personal use, and I found no heatmap API.
- **OSM GPS traces:** the wiki's latest bulk file is from 2013, with bare coordinates and no activity type, so it can't separate cycling.

Using heatmaps would take written permission from Strava or Suunto covering model evaluation and publication. Until then, independent riders' ratings replace popularity as the outside check.

If you later want your own rides included, the Strava account export or original device files are the cleaner route. The API policy says it doesn't limit your right to export. I found no rule against analyzing your own export, but I haven't confirmed there isn't one.

## Validation, decided in advance

The model is **wrong** if any of these happens:

1. **Order:** Woodside > Atlanta > San Fernando Valley fails in more than 10% of runs with varied weights and traffic estimates.
2. **Reason:** quiet reach alone, with climbing, scenery and weather removed, doesn't put both Woodside and Atlanta above the San Fernando Valley. This would sink the central hypothesis.
3. **Roads:** neither connector definition matches your blind labels better than simply using OSM's road class.
4. **Held-out places:** Pasadena doesn't land near Atlanta, or Portland doesn't land below both. Portland should lose points on climbing, flow and rain specifically.
5. **Wealth or mapping:** scores mostly track income, or shift materially when OSM tags are randomly removed to imitate poor mapping. Checked properly at state scale.

- **Blind labels:** you mark about 60 roads (20 per area) as quiet connector, busy or dead end, before seeing any output.
- **Held-out procedure:** Pasadena is inside the California download, so the code refuses to score it until the model is frozen with a git tag. Then both places run once. If we change the model afterwards, they are no longer held out, and the post says so.
- **Limits:** two held-out places are weak evidence, and I already know your ratings. Before any national ranking, 5 to 10 other riders should compare pairs of places blind.
- **Final check:** at least one overlooked candidate is ridden, by you or a local rider.

## Milestones

### 1. Three areas on the laptop

**Areas:** Redwood City and Woodside to the coast; Atlanta's older neighborhoods; and the flat middle of the San Fernando Valley. Each has a buffer wide enough for the long ride. The valley's doors stay in the flat middle, but its rides may reach Mulholland, because yours would too.

1. Save the plan, component anchors, weights and tests to `docs/` and commit them, so they predate the results.
2. Test on four tiny synthetic networks: quiet mesh, wide-arterial grid, cul-de-sac tree, and towns joined by one main road. The mesh must win.
3. Build Woodside end to end, then add the other two.
4. Measure tag completeness by road class. Collect your 60 labels.
5. Run the tests above, then freeze and score Pasadena and Portland.
6. Produce a simple map and radar charts.

**Files:** `src/cycling_utopia/` gets `network.py`, `traffic.py`, `connectors.py`, `components.py`, `score.py` and `areas.py`, with matching tests. `data/README.md` gains a source log. The existing osmnx, igraph, geopandas and duckdb dependencies cover the graph work. A raster reader is needed, and its Python 3.15 support is the first thing to check.

**Move on if** tests 1 to 4 pass. If 2 fails, stop and rethink the hypothesis before adding data. That failure would still make an honest blog post.

**Pace:** I write the code, so this fits your short push. The parts that take real time are downloads, model runs I can't time until Woodside has run, your 60 labels (about an hour at a minute each) and your review.

### 2. One state: California

It has the most contrast and two of your known places. Add housing, airport and healthcare layers, and other riders' ratings.
**Move on if** rankings hold up under reasonable weights, test 5 passes, traffic error on minor roads is acceptable in rural blocks, and local riders find the top 10 credible.

### 3. United States

Score coarsely everywhere, then in detail only where the coarse score is promising.
**Move on if** a second state with different terrain works without retuning, and one overlooked place checks out on the ground.

### 4. Europe

Start with one country with good traffic counts. Osaka, Toronto and Brampton test transfer outside the US first.

## Compute

The laptop (M5, 32 GB, about 950 GB free) is enough for milestone 1. That run logs time, peak memory and storage per front door and per km of road.

- Project the next stage from those numbers before starting it.
- Use AWS only if the projection exceeds one night for a state or three days for the US, after trying a coarser grid.
- Cost estimate = measured core-hours × the quoted price that day, plus storage. Ask you before any spend, and stop at $70 to stay inside $100.
- No parallel agents unless the measurements show work that splits cleanly.

## Interactive map

**MapLibre on a static page, embedded in the post with an iframe.** Component scores are stored per hexagon and the browser recombines them as you move the sliders, so there is no server and no hosting bill.

- Milestone 1 uses one small GeoJSON file.
- State scale and up uses PMTiles, which works from static storage that supports range requests. Whether GitHub Pages does is unconfirmed, so test it first.
- Show score ranges and "not enough data", not false precision.
- Never mark your home as a front door.

**Hosting:** the repo stays at `marcoviero/cycling-utopia`, where it is more visible on a resume. The blog at `www.correlatednoise.com` is served by `wrapgenius.github.io`. The two connect in one of these ways:

1. **Embed (default).** The map lives at `marcoviero.github.io/cycling-utopia` and the blog post shows it in an iframe. No domain changes needed.
2. **Subdomain.** For example `cycling.correlatednoise.com`, with a DNS CNAME to `marcoviero.github.io`. GitHub's docs don't spell out this cross-account case, and they say verifying a domain stops other GitHub users from using it, so check whether `wrapgenius` has verified the domain and test early.
3. **Path.** `www.correlatednoise.com/cycling-utopia` needs the published site to be in a `wrapgenius` repo. That can be a small repo holding only the built map, with the code staying here.

## Literature

| Source | What I read | Use |
| --- | --- | --- |
| [Furth, level of traffic stress](https://peterfurth.sites.northeastern.edu/level-of-traffic-stress/) | Full page; its tables are images I couldn't read | Weakest link sets a route's stress; volume thresholds |
| [Low-stress network, Denmark](https://arxiv.org/html/2412.06083v1) | Part verbatim, rest summarized | Filling missing OSM speeds and lanes. Validated by 35 public responses, not measurements |
| [Traffic ranges on minor roads, England and Wales](https://arxiv.org/html/2510.18548v1) | Part verbatim, rest summarized | Predict ranges, not single values: 88% of counts fell inside. Weaker in rural areas |
| [Local-road traffic, Pulugurtha and Mathew](https://ideas.repec.org/a/eee/jotrge/v93y2021ics0966692321001241.html) | Abstract | Road density, nearest major-road traffic and land use matter |
| [Low-stress connectivity, Mekuria, Furth and Nixon](https://rosap.ntl.bts.gov/view/dot/24453) | Search excerpt only | The 25% detour rule |
| [Street orientation entropy, Boeing](https://arxiv.org/pdf/1808.00600) | Search excerpt only | Grid versus irregular diagnostic. Read before using |

## Biggest risks

1. **Quiet roads are the least measured.** The central component rests on estimates. Ranges and your labels are the defense.
2. **Too few ratings.** The model could match your taste by luck.
3. **Averages hide timing.** A road that is quiet on Tuesday can be full of tourists on Sunday, Woodside's coast roads included.
4. **Uneven OSM quality** could make poorly mapped rural places, the likeliest overlooked ones, look bad.
5. **Private roads** that aren't tagged as private.

## Open decisions

- Air and smoke cut-offs. I suggest choosing them from the measured values of places you know, before state rankings.
- Whether to ask Strava or Suunto for heatmap permission.
- Which riders will give independent ratings.

## What to cut first

In order: long rides, flow, the filters' display layers, then slider polish. Never cut adjustable weights, the traffic ranges, your blind labels or the held-out test.

## Verification

- `uv run pytest` passes, including the four synthetic networks.
- One documented command rebuilds milestone 1 from raw downloads to map, twice, with identical scores.
- The report lists each of the five tests as pass or fail, with numbers.
- The map opens locally, sliders change the colors, and spot-checked hexagons match the Python scores.
- `git status` shows no data or ride files staged.
