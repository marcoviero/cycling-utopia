# Scoring spec, milestone 1

Fixed before any real place is scored. [plan.md](plan.md) sets the components, weights and five tests; this file adds the numbers the plan left open. Every value here is a judgment, not a measurement, unless it says otherwise.

**Changing it:** edit this file and `score.py` together, in a commit that says why, and add a line to the change log. A change made after seeing a score is labeled as such.

## Rides

| Setting | Value | From |
| --- | --- | --- |
| Short ride | 1.5 h, weight 0.7 | Plan |
| Long ride | 3.5 h, weight 0.3 | Plan |
| Average speed | 22 km/h, so 33 km and 77 km | Chosen here |
| Quiet | at most 2,000 cars a day (tested 1,000 to 3,000) | Plan |
| Riding along busy roads | at most 805 m (0.5 mile) over the whole ride, out and back | Plan |
| Detour | at most 25% longer than the shortest route by any road (50% also tested) | Plan |
| Short-trip allowance | a detour of up to 500 m always passes | Chosen here |
| Crossing a busy road | costs the same as 100 m of riding | Chosen here |
| Dead-end branch | a part joined to the rest by a single road, with under 5 km of road in it | Chosen here |

## Components

Straight line between the two anchors, clipped to 0 to 1, except quiet reach.

| Component | Weight | Measure | Scores 0 | Scores 1 |
| --- | --- | --- | --- | --- |
| Quiet reach | 45 | km of distinct quiet, paved, public road that fits on a closed ride within the limits above and isn't on a dead-end branch. Logarithmic | 1 ride length (33 or 77 km) | 30 ride lengths (990 or 2,310 km) |
| Climbing, 60% part | 15 | metres climbed per km on those roads | 2 m/km | 12 m/km |
| Climbing, 40% part | | gain of the biggest sustained climb: averages 3% or more, no dip over 10 m | 0 m | 400 m |
| Scenery | 15 | the better of two: tree canopy, or natural land share, within 100 m | 5% canopy, 0% natural | 50% canopy, 80% natural |
| Rideable days | 15 | days a year with under 1 mm of rain, mean temperature above 40°F and maximum below 100°F | 120 days | 300 days |
| Flow | 10 | signals and stop signs per km | 3 per km | 0.2 per km |

- Quiet reach is scored for each ride length, then mixed 0.7 / 0.3.
- The total is a weighted geometric mean with each component floored at 0.05.
- Quiet reach is logarithmic because the tenth different ride adds less than the second.
- The 60/40 climbing split gives a rollers-only place about 0.6, as the plan assumes.

## From doors to a place

- Doors are 30 random residential intersections inside the area's core, drawn with a fixed seed. Never the author's home.
- A place's score is the median of its doors. The spread is reported with it.

## Numbers for the plan's five tests

| Test | Passes when |
| --- | --- |
| 1. Order | Woodside > Atlanta > San Fernando Valley in at least 90% of 1,000 runs. Each run multiplies every weight by a random 0.5 to 1.5 and draws the traffic level (low, middle, high), the quiet cut-off (1,000 to 3,000) and the detour limit (25% or 50%) |
| 2. Reason | With default settings, median quiet reach is higher in Woodside and in Atlanta than in the valley |
| 3. Roads | Connector definition A or B has higher balanced accuracy on the blind labels than OSM road class alone |
| 4. Held out | Pasadena is within 0.10 of Atlanta. Portland is below Woodside and Atlanta, and is below Atlanta on climbing, flow and rideable days |
| 5. Wealth or mapping | State scale. In milestone 1, only: deleting 20% of speed, lane and surface tags at random moves no place by more than 0.05 |

Definition A calls a quiet road a connector if it isn't on a dead-end branch and is in the top quarter of its area's quiet roads for paths between points 2 to 15 km apart. Those paths may use short busy links, with each busy metre counted as 5.

## Measuring real places

Added before any real place was scored.

| Choice | Value |
| --- | --- |
| Core | 4 km around a centre: Woodside 37.445, -122.245; Atlanta 33.775, -84.345; San Fernando Valley 34.195, -118.490 |
| Network | everything within 40 km of the centre |
| Urban | over 500 people per square km within 1 km (GHSL 2020). Decides which half of the traffic table applies |
| Bike paths and service roads | usable as links, but add no quiet-reach km, because the measure is road. Driveways and parking aisles are left out |
| Private | `access` or `vehicle` of private or no, unless bikes are explicitly allowed |
| Unknown surface | treated as paved and reported. Tracks and paths need a paved tag |
| Climbing per km | elevation every 30 m, smoothed over 90 m; total rise and fall divided by two, so direction doesn't matter. Bridges and tunnels are straight lines between their ends |
| Weather | gridMET, 2016 to 2025, averaged over the counted roads |
| Canopy and land cover | NLCD 2024. Natural means water, barren, forest, shrub, grassland and wetland |
| Stops | half a stop for each end of a street at a signal, and half for each stop sign, since most face one direction |
| Components other than quiet reach | measured on the counted roads for each ride length, then mixed 0.7 / 0.3 |

## Known risk, recorded in advance

Quiet reach counts kilometres of road, and dense suburbs have far more road per square km than the hills above Woodside. If the valley's side streets line up across its arterials, the valley could win on quiet reach and fail test 2. The model has only the busy-road limit, crossing cost and detour rule to prevent that. If it happens, it counts as a failure, not a reason to adjust the anchors.

## Version 2: score the rides a rider would choose

Written **after** version 1 ranked Redwood City's flat streets above the Woodside hills, and after the author called that obviously wrong. Woodside therefore no longer tests the model: it helped build this version. Atlanta and the valley had not been run, and Pasadena and Portland stay locked. Where this section disagrees with the ones above, this one applies. Version 1 is the git tag `scoring-v1`.

| Version 1 | Why it was wrong | Version 2 |
| --- | --- | --- |
| Averages climbing, scenery and flow over every reachable street | Riders pick their roads. More dull streets nearby shouldn't lower a place | Ranks reachable roads by the rider's own weights and measures only the best 3 ride lengths (99 and 231 km) |
| Quiet reach is 0 at 1 ride length of road and 1 at 30 | The author said repetition isn't a problem | Rises in a straight line from 0 to full credit at those same 3 ride lengths. "Two or three ways up the hill" felt only slightly limited |
| Any road over 2,000 cars a day counts as busy and uses the half-mile budget | The half mile was for busy roads, not for moderate ones | Up to 2,000 is quiet. From 2,000 to 8,000 is moderate: usable without limit, but each km takes 1 to 5 times the effort, rising with the logarithm of traffic. Over 8,000 is busy: 5 times the effort, and the half-mile budget applies |
| Ignores bike lanes and shoulders | They change how traffic feels | A tagged lane, track or shoulder halves the traffic the rider feels |
| Reach counts all kilometres alike | An easy ride and one full of jogs and crossings aren't equal | Each km is multiplied by the ease of the ride to it: length divided by effort, where a busy crossing adds 100 m of effort |

The ride limits now apply to length, not effort. Weights, component anchors, detour limit and dead-end rule are unchanged. The 8,000 cut-off, the factor of 5, the halving for lanes and the 3 ride lengths are judgments.

When the quiet cut-off is varied, the busy cut-off stays at 4 times it.

**What would show version 2 is wrong:** the valley scoring near Woodside or Atlanta, or the held-out places failing test 4.

## Version 3: score whole rides

Written **after** version 2 gave the San Fernando Valley 0.73, against the author's 3 out of 10 or lower. Woodside and the valley have both shaped these rules, so neither tests them. Atlanta has not been run; Pasadena and Portland stay locked. Where this section disagrees with the ones above, this one applies. Version 2 is the git tag `scoring-v2`.

The author's reasons for the valley's rating: heavy traffic, depressing scenery and stop signs.

| Rule | Value |
| --- | --- |
| Ride | Out from the door to a turning point and back, by the same or another route. Between 70% and 100% of the ride length, with at most 805 m along busy roads |
| What is measured | Every km of the ride, including the dull ones and those ridden twice |
| Which rides | The best 3 by the rider's own weights, for each ride length. At least half of each ride's km must not be on a better one. A missing ride scores 0 |
| Quiet riding (replaces quiet reach, weight 45) | Ease, which is length divided by effort. Scores 0 at 0.5, where the ride feels twice as long as it is, and 1 at 1.0 |
| Crossing a busy road | 100 m of effort at 8,000 cars a day, rising in proportion to traffic, to at most 500 m |
| Climbing | Same anchors. The biggest climb must be on the ride itself |
| Scenery | Same anchors, scored street by street and then averaged over the ride |
| Stops | Counted in the direction of travel: 1 for a signal and 1 for a stop sign, on arriving at the junction |
| Stop signs missing from the map | Estimated at junctions of three or more roads without a signal: 1 where the rider meets a bigger class of road; where all roads are the same class, 0.5 with four or more legs and 0.25 with three; 0 where the rider is on the bigger road |

- The detour limit and dead-end rule no longer apply to scoring, because a poor route now lowers its own score. Definition A still uses the dead-end rule.
- The total is still the weighted geometric mean of the components, averaged over the 3 rides.
- The search doesn't try every possible ride. It tries routes that favor short, easy or appealing roads, so scores are slightly low if anything.
- Weights are unchanged. The estimated stop signs are guesses about American practice, not measurements.

**Prediction, before running:** Woodside stays above 0.85. The valley falls, but may not reach 0.3, because a geometric mean with a 0.05 floor squeezes scores upward and its rides may reach the hills.

## Version 4: poor extra rides don't count

Written **after** seeing version 3 scores for Woodside and the valley, at the author's request: a zigzag around Redwood City streets "should not have any impact on the score". Version 3 averaged the best three rides equally, so a poor third ride lowered a good place. Atlanta has still not been run. Version 3 is the git tag `scoring-v3`.

- For each ride length, a door scores its **best ride**, times a variety factor: 0.90 if no other ride is worth doing, 0.95 with one other, 1.00 with two.
- Another ride is worth doing if it scores **at least 0.70** by itself and at least half its km are not on a better ride. Below that it has no effect at all.
- The factors follow the author's 95 out of 100 for Woodside, where having two or three ways up the hill was the only downside. The 0.70 is a judgment.
- Component scores shown for a place are those of the best rides.
- Finding the rides, the components, anchors and weights are unchanged.

## Traffic from published figures

Written **after** seeing version 4 scores for Woodside and the valley. The reason is accuracy, tested against independent counts, not the scores.

- Where a road has a daily traffic figure in the national HPMS 2024 layer, that figure replaces the estimate. Elsewhere the table and car-shortcut estimate stay as they were.
- HPMS local streets (functional system 7) are ignored, because states fill them with defaults: three quarters of the roughly 99,000 around Atlanta say exactly 2,250.
- Against 1,848 City of Los Angeles counts from 2013 to 2016, HPMS has a median ratio of 0.94 and a typical error of 1.6 times. The old estimates' typical error at the same sites was 1.8 times. Low and high readings are the figure divided and multiplied by 1.6.
- Each side of a divided or one-way road gets half of the two-way traffic. Before, both sides got all of it, so crossing one divided road was charged as two full crossings.
- On 446 Los Angeles residential streets with no HPMS figure, the median count was about 1,200 cars a day against an estimate of 500. The table is unchanged, because cities tend to count streets with a problem and some counts are filed under the wrong street. Quiet streets may still be busier than the model thinks.
- Nothing was fitted to the counts, so no sites had to be held back.

## Version 5: moderate traffic costs nothing up to 5,000 cars a day

Written **after** seeing scores for Woodside, the valley and Atlanta. All three have now shaped the rules, so only Pasadena and Portland still test them.

- The author was asked how Kings Mountain Road and Cañada Road feel next to an empty road, and said about the same. Published figures give part of Kings Mountain about 4,800 cars a day without a bike lane, which version 4 treated as 3.5 times the effort.
- Effort now stays at 1 up to 5,000 cars a day, then rises with the logarithm of traffic to 5 at 8,000, where a road becomes busy. Bike lanes and shoulders still halve the traffic felt.
- "Quiet" still means 2,000 for definition A, the quiet connector.
- This rests on one rider and two roads. The published figure covers only 38% of Kings Mountain Road, and the rest may be quieter.
- The rules before this change are the git tag `locked-for-atlanta`.

## Version 6: ugly and miserable stretches count

Written **after** seeing version 5 scores for all three build places, at the author's request. The aim is the valley, which scored 0.51 against 3 out of 10 or lower. Pasadena and Portland stay locked and are the only remaining test. The rules before this change are the git tag `scoring-v5`.

- **Ugly surroundings.** A street's scenery score is multiplied by one minus the share of land within 100 m that is high-intensity developed (NLCD class 24, at least 80% paved or built): strip malls, parking lots, industry.
- **Miserable km.** A km is miserable if either is true:
  - at least half the land within 100 m is medium or high-intensity developed (NLCD 23 or 24, at least 50% paved or built) and tree canopy there is under 15%
  - the traffic the rider feels is over 5,000 cars a day
- **Penalty.** The first 15% of a ride may be miserable at no cost, since getting out of town is normal. Beyond that, the ride's score is multiplied by one minus the excess share. A ride that is 55% miserable keeps 60% of its score.
- The penalty applies to each ride, on top of the components, and affects which rides are chosen.
- The 100 m, 15% and 50% limits are judgments, chosen before looking at how much of any ride they would mark. Paved land isn't always ugly: a handsome old downtown will be marked too.

**Prediction, before running:** the valley falls below 0.40, Woodside stays above 0.80, and Atlanta moves by less than 0.05.

## Version 7: a lower traffic limit in town

Written **after** test 3 failed. The rules before this change are the git tag `scoring-v6`.

- Traffic feels like an empty road up to **1,500 cars a day in town** and still 5,000 in the country. In town means the urban flag already in use: over 500 people per square km within 1 km. Above the limit, effort rises to 5 at 8,000 as before, and the km counts as miserable.
- The author judged the labeled roads by looks: a yellow center line and parked cars seemed intense, and houses suggested quiet. OSM can't supply those. In the three areas, lane markings are tagged on 1 to 5% of streets and parking on 0 to 9%. Traffic stands in for them.
- The 1,500 came from the first 60 labels, so those can't test it.

**Test 3b, on 30 new roads** (10 per area, mostly in-town streets with moderate traffic), decided before drawing them:

- Quiet connector or not, by balanced accuracy, with "can't tell" left out, as before. The model's three-way rule is unchanged except for the new limit.
- The baseline is now fixed: residential streets are connectors and nothing else is. That was the best road class rule on the first labels.
- It passes if the model scores higher than the baseline. The 90% bootstrap range is reported with it.
- No place is rescored, and nothing is unlocked, until the answer is in.
- The form also asks whether the author sees a center line, parked cars and houses. Those answers are for learning, not for the test.

## Version 8: road type decides in town

Written **after** test 3b failed. All 89 usable labels have been used, so nothing left can test this rule on roads. The rules before this change are the git tag `scoring-v7`. The author approved it, along with freezing the model next.

- In town, residential streets feel easy up to 5,000 cars a day, and bigger streets only up to 1,500. In the country every road keeps the 5,000 limit.
- This is the last rule change before the freeze. If the order Woodside, Atlanta, San Fernando Valley breaks, work stops and the held-out places stay locked.
- The road test is reported as failed whatever the held-out places show.

## Version 9: fast traffic and terrible seasons

Written before any place was scored with it. The author looked at the California ranking, said Twentynine Palms shouldn't lead it, approved the weather change, and asked for fast traffic to count heavily against a road. This ends the freeze at `model-frozen`, so **results for every place from here on are fitted to the author's views, not tests of them.** Desert and grassland still count as scenery, as the author wishes.

**Fast traffic.**

- **Speed of cars:** the mapped speed limit, or the typical one for the road's class where it isn't mapped, but no faster than the road's curves allow at a sideways pull of 2.5 m/s² (a quarter of gravity). Typical limits are the medians of California's mapped ones, in the country / in town: trunk 55/45, primary 55/40, secondary 45/35, tertiary 40/30, unclassified 35/25, the rest 25.
- **Traffic felt** is multiplied by (speed / 35 mph) to the 4th power above 35 mph. On a road without space for bikes, the 5,000 cars a day that feel easy become about 2,900 at 40 mph, 1,800 at 45, 1,200 at 50 and 800 at 55. (Corrected: this first claimed support from the Level of Traffic Stress tables. See the results log, 2026-12-24.)
- With a bike lane or shoulder the power is 2, on top of the halving already in use. The author's words on Cañada Road (posted 50 mph, bike lanes, about 2,900 cars), "about the same as an empty road", ask for that.
- Speed makes a road harder and miserable, up to 5 times the effort. It doesn't make it "busy": only traffic does, so the 805 m limit is unchanged and a quick stretch can still link two good roads.

**Weather.**

- It is measured at home, not along the ride.
- A good day has under 1 mm of rain, a mean above 40°F and a high **below 95°F** (was 100°F).
- The score is the geometric mean of two parts: good days a year (0 at 120, 1 at 300, as before), and the share of good days in the worst three months in a row (0 at none, 1 at two days in three). Wet winters count as much as hot summers.

**What must hold:** the author's order of the five rated places (Woodside, then Atlanta and Pasadena, then Portland, then the San Fernando Valley), and Kings Mountain and Cañada Road staying at an effort near 1. If either breaks, it is reported before anything else is run.

## Version 11: variety counts twice as much

Written before any place was scored with it, at the author's request. They once said Woodside "occasionally felt limited".

- The variety factor at each ride length becomes **0.80** if no other ride is worth doing, **0.90** with one other, 1.00 with two. It was 0.90 and 0.95.
- Everything else about it stays as in version 4, including the 0.70 a ride needs to count, so poor extra rides still have no effect. Doubling is a choice, not a measurement.
- Only the best three rides per length are looked for. So this can lower places with one or two good rides, but can't tell three good rides from ten. It isn't expected to change Woodside, whose homes nearly all have three.
- Rides are found exactly as before, so finished cells are scored again from their saved rides.

**Prediction:** places with middling rides fall by up to a further 11%, and those whose rides are nearly all worth doing hardly move. The order of the five rated places stays the same.

## Statewide search: California

Written before any statewide code was run. The question changes from "how good is this place?" to "where in the state are the best places?". The scoring rules stay exactly as frozen.

**The author agreed to go ahead although test 3 failed and test 4 missed one of five conditions.** The plan asks for tests 1 to 4 to pass first, so this is a departure from it. The reason: this stage compares regions, and doesn't rely on naming individual connector roads.

### Method

- Every road in the state is measured once, with the same measures as before. Roads stop at the state line, because the road file does, so places near Nevada, Oregon and Arizona may score too low.
- The state is divided into hexagons 5 km across (flat side to flat side). A cell is scored if it holds at least 10 connected residential junctions. Others are reported as not scored, not as bad.
- **First pass:** 6 random homes per cell, middle traffic, short and long rides. The cell's score is the median. This uses the real ride search, not a stand-in formula, because it turned out to cost only about 2 seconds per home.
- **Second pass:** the best 300 cells are scored again with 30 new random homes and all three traffic levels. The published ranking uses only the second pass, because the best of many noisy scores are partly lucky.
- **Regions:** neighboring cells that score within the best 300, or the best quarter of the state's cells if that is fewer, join into one region. (The quarter was added after seeing Oregon's scores. California isn't affected.) Each region reports its best cell, its median cell, how many cells it has and how many people live there.

### Version 10: pavement or gravel

Written before any surface was estimated or anything was scored with it. The author asked for a gravel switch, or for gravel to be ruled out if that was too hard. **Pavement only is the main version.** "Gravel is fine" is the other. Nothing else in the scoring changes.

Where a road's surface comes from, first match wins:

1. Its surface tag in OpenStreetMap.
2. The official surface, for roads that run along one in the Forest Service or Bureau of Land Management road files.
3. An estimate of the chance that it is paved, from the kind of road, its name, its other tags, how built-up and populated its surroundings are, and the surfaces of nearby roads. It is fitted per state on roads whose surface is known.

- **Pavement only** uses roads known to be paved, and roads whose estimated chance is above a cut. The cut is the lowest one at which at least 90% of the length called paved, among small country roads (unclassified and residential), really is.
- **Gravel is fine** adds gravel, compacted and plain "unpaved" roads, and every road that is only estimated to be unpaved. Roads known to be dirt, sand, grass, mud or rock stay out, and so do tracks and paths with no surface tag. Gravel costs no extra effort.
- The same homes are used for both, those connected by paved roads, so that the switch compares the same places.

**Rough pavement** (added 2026-12-24, after a rough track tagged as paved put San Fernando 36th in California): a paved road with `smoothness=bad` counts as gravel. Any road tagged `very_bad` or worse counts as neither. This is applied last, so it doesn't change the estimate for other roads.

Checks, on roads the estimate hasn't seen, held out in whole 10 km squares because neighboring roads are alike:

1. At the cut, at least 90% of the small country road length called paved is paved, and at least 60% of what is paved gets called paved. If the second fails, too many good roads are lost, and that has to be shown.
2. **Are tagged roads a fair sample?** On roads without a tag where an agency gives the surface, the share the estimate expects to be paved must be within 10 points of the official share. If it isn't, the estimate is adjusted and the failure recorded.

### Two rankings: where people live, and everywhere

Decided **after** seeing the first-pass scores, with the author's agreement. The scoring rules don't change.

- **Where people live (the main ranking):** only cells with at least 5,000 people, about 230 per square km. That is 1,250 cells holding 37.4 of 40.9 million people. The best 300 by first-pass score are scored in full, with 30 homes and three traffic levels, and ranked by that score.
- **Everywhere:** the ranking described above, from the best 450 cells. Empty country isn't bad, and some people want it, so the map has a switch between the two.
- A small town can fall under 5,000 people in every cell it touches, and then shows only under "everywhere". Solvang and Bodega Bay, both on the author's list, do.
- Check 2 for the main ranking: of the 46 check cells with enough people, all of the best 5 have a first-pass rank of 207 or better, so 300 is enough.
- Check 4 is still judged as it was written, on "everywhere". Its result on the main ranking is reported beside it.

### One change to the traffic estimate

The frozen method draws 400 starting points for car trips across an area 85 km wide. Across a state that would leave small towns out. Here each 25 km square gets up to 100 starting points of its own, with trips reaching at least 35 km. The formula is the same.

### Checks, fixed in advance

1. **Same answer as before.** Woodside, Pasadena and the San Fernando Valley, scored from the statewide roads with their original centres and method, must each come within 0.05 of their official middle scores (0.87, 0.60, 0.34), in the same order. If not, the statewide data is wrong and nothing is ranked.
2. **The first pass doesn't lose good places.** 150 random cells are scored the second-pass way. Of the best tenth among them, at least 9 in 10 must have a first-pass score high enough to reach the second pass, allowing for the 300-cell cut. If this fails, the cut is widened before any ranking is shown.
3. **It isn't just a map of wealth.** Report the rank correlation between cell scores and median household income. Above 0.5 needs explaining before publishing.
4. **The author's expectations.** Places the author expects to rank high and low are recorded before the author sees any ranking. This is a check only and changes no rule.

## France and Italy

Written before any traffic estimate was compared with a European count, and before anything there was scored. [europe-feasibility.md](europe-feasibility.md) has the evidence behind it. The ride search, weights and scoring rules are the ones above, unchanged. Only what describes a country may differ, and it lives in `country.py`.

**Pilot:** Haute-Garonne. **Kept aside:** Isère and Pyrénées-Atlantiques (around Pau). Their counts are used once, after the French settings are fixed. If the settings change after that, they are no longer kept aside, and the results must say so. How many counts each has, and Isère's middle count, were already seen.

### What differs from the US

| | France |
| --- | --- |
| Homes | Junctions on residential streets and living streets, and on unclassified roads where at least 10 people live within 300 m. The author agreed to widen the rule, and to 10 after 50 failed check 7 |
| Roads closed to cars | Also `motor_vehicle` of permit, official, forestry or agricultural |
| Private roads | Also `access` of forestry or agricultural |
| Typical speed limits | Medians of the mapped ones in the pilot, by class, in the country and in town, as was done in California. Until they are measured the run stops |
| Traffic | Starts from the US table. See the first check |
| Weather | E-OBS_EU, with temperature moved to the home's height at 6.5°C per 1,000 m |
| Elevation | IGN bare-ground model, sampled every 10 m |
| Trees, paved land | Copernicus tree cover and imperviousness densities, averaged to 30 m. At least 50% and 80% paved stand for NLCD 23 and 24. Natural land from CORINE 2018 |
| Borders | Rides may cross into Spain. Homes are only in France, and only French cells are ranked |

### Checks and pass marks

The *typical error* of a traffic estimate is the factor that half of the sites stay within, up or down. Its *lean* is the middle ratio of estimate to count. Only the estimate is tested, never a road's own count. The latest count since 2012 is used at each site, and minor roads are tertiary and smaller.

1. **Traffic on minor roads, Haute-Garonne.** Typical error at most 1.8 and lean between 0.75 and 1.33. The US settings are tried first and kept if they pass. If they fail, French ones are fitted, holding out whole 10 km squares in five groups, and must pass on the squares held out.
2. **The same settings in Isère and Pyrénées-Atlantiques.** Typical error at most 2.0 and lean between 0.67 and 1.5 in each. Failing in either means the settings don't travel, and no other region is scored without a new decision.
   - Sites on unclassified and residential roads are reported separately. There are too few to pass or fail.
3. **Surface.** As in version 10: at least 90% of the small country road length called paved is, and at least 60% of what is paved is found, on 10 km squares held out.
4. **Trees and paved land.** 100 random points along roads in the pilot, judged from IGN aerial photos before seeing the layers. The average tree share is within 10 points of the photos', and at least 80% of points get the right answer to "at least half paved?".
5. **Climbing.** On three 10 km squares, metres climbed per km within 5% of what a 5 m bare-ground model gives.
6. **Weather.** Typical error at most 0.06 in the weather score at stations in the pilot with at least 97% of days recorded, and an average difference within 0.03.
7. **Homes.** At least 95% of communes with 200 people or more, and 75% of smaller ones, have three possible homes within 1.5 km of their center.
8. **Missing data.** The build stops above 0.1% of a block's streets, as in the US.
9. **The first pass doesn't lose good places.** The check on 150 random cells, as in the US. The pilot has so few cells that nearly all may be scored in full anyway.
10. **The author's expectations**, in `docs/expected-italy.csv`, are a check only and change no rule. There are none for France yet, and no low ones.

A failed check is recorded and shown to the author before anything is ranked. The marks are judgments. The 1.8 is what the first estimates managed against Los Angeles counts.

### Italy: Liguria

Written on 2026-12-26, before any Italian estimate was compared with a count. Scoring rules, weights and the ride search are unchanged. All of Liguria is scored, about 5,400 km², since that is smaller than Haute-Garonne. The province of Imperia alone is the fallback if it proves too big. Homes are only in Liguria. Rides may cross into France, Piedmont, Emilia-Romagna and Tuscany.

| Part | Liguria |
| --- | --- |
| Homes, closed roads, private roads | As in France |
| Typical speed limits | Middle mapped limits in Liguria itself, measured the way France's were |
| Traffic | The French settings as they are. Nothing is fitted to Italian counts |
| Elevation | TINITALY 1.1, 10 m, bare ground. IGN on the French side |
| Trees, paved and natural land | The same Copernicus layers and CORINE 2018 as in France |
| Weather | E-OBS_EU, moved to the home's height, as in France |

Checks 3, 5, 8 and 9 apply as they are, 7 with Ligurian communes. Check 5 compares with a finer Italian bare-ground model, if an open one is found. Traffic has two checks of its own:

- **11. Tuscan regional roads.** Daily counts, latest full year, expressway left out. Typical error at most 2.0 and lean between 0.67 and 1.5, the marks used for Isère. These are mostly bigger roads.
- **12. Small provincial roads in Imperia.** Observers counted 40 roads in 1990 and 1991, and the province's plan lists cars in the peak hour. The daily count is taken as 12 times the mean of the summer and winter weekday peaks. The 12 comes from the same document: on five state roads counted in 1998 the daily figure is 10 to 15 times the weekday peak. The plan doesn't say where on a road the count was made, so it is compared with the length-weighted middle of the estimate along the road. Same marks as 11.
  - The counts are 35 years old, so this can support the estimates but not prove them. It is also shown with the counts raised by half, for growth.
- If either fails, Liguria isn't ranked before the author has decided.

**Known beforehand:** the 1998 counts on the coast and in the valleys are two to four times higher in spring and summer than in autumn. The model has one figure for the whole year.

**Not checkable with what has been found:** traffic on lanes and residential streets, on small Italian roads, and in Spain; how complete signals and stop signs are; and passes closed in winter.

## Change log

- 2026-12-21: first version, before any real data was downloaded.
- 2026-12-21: definition A may use short busy links at 5 times their length, as the plan intended. Still no real data.
- 2026-12-21: added "Measuring real places". The author accepted the assumptions above. Road data was downloading; nothing had been scored.
- 2026-12-21, **after seeing a first Woodside score**: car trips now fade over 6 km instead of 10 km. The reason is traffic counts, not the score. Against 115 rural Caltrans count matches on surface state highways around Woodside, the typical error was a factor of 2.4 at 6 km, 2.9 at 10 km, and 2.8 at 4 and 2.5 km. State highways are not minor roads, so this is weak evidence for the roads that matter most.
- 2026-12-21, **after seeing Woodside's version 1 score**: version 2, described above.
- 2026-12-21: version 2 results, middle traffic (low, high): Woodside 0.89 (0.94, 0.82), San Fernando Valley 0.73 (0.80, 0.58). The order is right, but the valley is far too high for a place the author rates 3 out of 10 or lower. Atlanta not run. The valley has now been seen too, so any further rule change is also after the fact.
- 2026-12-21, **after seeing version 2 scores for Woodside and the valley**: version 3, described above.
- 2026-12-21: version 3 results, middle traffic (low, high): Woodside 0.77 (0.88, 0.56), San Fernando Valley 0.39 (0.56, 0.25). The valley fell for the author's reasons: quiet riding 0.43, scenery 0.13, flow 0.20. The prediction that Woodside would stay above 0.85 was wrong. Atlanta not run.
- 2026-12-21, **after seeing version 3 scores**: version 4, described above.
- 2026-12-21: version 4 results, middle traffic (low, high): Woodside 0.83 (0.90, 0.56), San Fernando Valley 0.38 (0.55, 0.27). Valley doors nearer the southern hills score higher (correlation of score with distance north: -0.65). Atlanta not run.
- 2026-12-21: fixed the held-out Pasadena area before anything there was scored: the same 4 km core, centred on 34.175, -118.150, which covers Pasadena's northwest side and Altadena. The place stays locked. Portland's centre is still to be chosen.
- 2026-12-21, **after seeing version 4 scores**: published traffic figures replace estimates where they exist.
- 2026-12-21: results with published traffic, middle (low, high): Woodside 0.75 (0.85, 0.49), San Fernando Valley 0.44 (0.53, 0.37). More accurate traffic lowered Woodside and raised the valley. Several favourite hill roads carry 1,500 to 5,000 cars a day, which these rules make 1 to 3.6 times the effort. That penalty may be too steep, but it is left alone until Atlanta has run.
- 2026-12-21: **rules locked for Atlanta**, git tag `locked-for-atlanta`. Prediction: Atlanta scores between Woodside and the valley, near 0.60, held down by stops and short climbs. If it scores at or below the valley, the model is wrong by the plan's test 1.
- 2026-12-21: **Atlanta, first run under the locked rules**: 0.62 (0.74, 0.59), against a prediction near 0.60. Middle scores are Woodside 0.75, Atlanta 0.62, San Fernando Valley 0.44.
  - Test 1 (order) **fails**: the full order holds in 68% of 1,000 runs, not 90%. It holds in every low and middle run and in 2% of high-traffic runs, where Atlanta passes Woodside. Both beat the valley in every run. The quiet cut-off was not varied, and rides were not searched again for each weighting.
  - Test 2 (reason) **passes** with quiet riding in place of quiet reach: Woodside 0.76, Atlanta 0.78, valley 0.55.
- 2026-12-21, **after seeing Atlanta**: version 5, described above.
- 2026-12-21: fixed the held-out Portland area before anything there was scored: the same 4 km core, centred on 45.540, -122.630, in Northeast Portland. The place stays locked.
- 2026-12-21: version 5 results, middle (low, high): Woodside 0.90 (0.91, 0.70), Atlanta 0.69 (0.77, 0.61), San Fernando Valley 0.51 (0.59, 0.43). The full order now holds in all 1,000 runs of test 1, with the same limits as before. This is not independent evidence, because the rule was changed after seeing all three places. The valley moved further from the author's 3 out of 10 or lower.
- 2026-12-21, **after seeing version 5 scores**: version 6, described above.
- 2026-12-21: version 6 results, middle (low, high): Woodside 0.91 (0.91, 0.70), Atlanta 0.68 (0.77, 0.58), San Fernando Valley 0.41 (0.52, 0.28). On the best short rides, 36% of the km are miserable in the valley, 8% in Atlanta and 3% in Woodside. The predictions for Woodside and Atlanta held; the valley narrowly missed (0.41 against below 0.40). The full order holds in all 1,000 runs of test 1, with the same limits as before.
- 2026-12-21: drew the 60 roads for the author's blind labels, `docs/road-labels.csv`: 5 dead ends, 5 busy roads and 10 quiet through roads per area by the model's reckoning, shuffled. Neither the list nor the form says which is which.
- 2026-12-23: the author's blind labels are in. **How test 3 will be scored, written before joining them to anything:**
  - "Can't tell" and blanks are left out. The score is balanced accuracy: the average of the shares of each label that are matched.
  - Main question, two classes: quiet connector or not. Also reported: all three labels.
  - *Model*: dead end if on a dead-end branch; else busy if the traffic felt is over 5,000 cars a day; else quiet connector. Middle traffic. This is what ride scores use.
  - *Definition A*: quiet connector if at most 2,000 cars a day, not on a dead-end branch, and in the top quarter of the area's quiet roads by length for betweenness, estimated from 400 random starting junctions within 14 km of the centre. Two classes only.
  - *Baseline*, OSM road class alone: every way of calling some set of the smallest classes quiet connectors and the rest not, keeping whichever fits the labels best. Choosing it with the labels in hand favors the baseline.
  - Test 3 passes if the model or definition A beats the best baseline on the main question. With 60 roads, a gap under about 0.10 is weak evidence, so a bootstrap range is reported.
  - The roads were drawn to balance the model's own categories, so these scores don't describe typical roads.
- 2026-12-23: **Test 3 fails.** On 59 labeled roads, quiet connector or not: model 0.65, definition A 0.52, best road class rule 0.69 (only residential streets are connectors). The model's lead over road class has a 90% range of -0.19 to +0.09, so the two can't be told apart; definition A is clearly worse. By area the model scores 0.82 in the valley, 0.77 around Woodside and 0.45 in Atlanta.
  - It finds 9 of 10 dead ends. Its main error is 13 of 26 busy roads called quiet connectors, mostly tertiary streets in town with about 1,300 to 3,900 cars a day.
  - Exploratory, after joining: a single cut-off of 1,500 cars a day instead of 5,000 would score 0.77. That was chosen with the labels in hand, so it is a lead to test on new labels, not a result. It also conflicts with the author's view of Kings Mountain Road at about 4,800.
  - The rules are unchanged. Pasadena and Portland stay locked.
- 2026-12-23, **after test 3 failed**: version 7 and test 3b, described above.
- 2026-12-23: on the first 60 roads, which were used to choose it, the version 7 limit scores 0.77 against 0.69 for road class. That is expected and isn't evidence. Drew the 30 new roads for test 3b, `docs/road-labels-2.csv`.
- 2026-12-23: **Test 3b fails.** On 29 new labeled roads the model scores 0.63 and residential-only 0.78, a lead of -0.33 to +0.00 (90% range). Only 5 of the 29 were labeled busy, so this is a small test, but the direction is clear. The older 5,000 limit does no better than chance on these roads (0.50).
  - The model wrongly called 8 of 24 quiet connectors busy, on traffic of about 1,700 to 8,200 cars a day.
  - Looks explain the labels better than traffic does. All 5 busy roads had a yellow center line, against 4 of 24 quiet connectors. The same person judged both at once, so this partly restates the label.
  - Of the 30 roads, 2 of 19 residential streets had a center line and 8 of 11 bigger ones did, which is probably why road class does well.
  - Exploratory: "residential, up to 5,000 cars a day, not a dead end" scores 0.75 on the first labels and 0.78 on the new ones. Both sets have now been used, so neither can test another rule.
  - The rules are unchanged, no place has been rescored under version 7, and Pasadena and Portland stay locked.
- 2026-12-23, **after test 3b failed**: version 8, described above.
- 2026-12-23: version 8 results, middle (low, high): Woodside 0.87 (0.91, 0.73), Atlanta 0.59 (0.73, 0.56), San Fernando Valley 0.34 (0.44, 0.22). The full order holds in all 1,000 runs of test 1, with the same limits as before.
- 2026-12-23: **model frozen**, git tag `model-frozen`. Pasadena and Portland are scored once from that commit. Test 4 as fixed at the start: Pasadena within 0.10 of Atlanta, so 0.49 to 0.69; Portland below Woodside and Atlanta, and below Atlanta on climbing, flow and rideable days.
  - Prediction for Pasadena: 0.50, just inside the range. It has mountains close by, but wide streets, many stops and little shade between.
  - Prediction for Portland: 0.55, below Atlanta. Rideable days will be its weakest part. The climbing condition will probably fail, because the hills west of the river are in reach and are bigger than anything in Atlanta.
- 2026-12-23: **Held-out results**, each scored once from the commit tagged `model-frozen`, middle (low, high): Pasadena 0.60 (0.69, 0.47), Portland 0.49 (0.55, 0.45).
  - Test 4, taken literally, **fails on one of its five conditions**.
    - Pasadena within 0.10 of Atlanta: **pass**, 0.60 against 0.59. Predicted 0.50.
    - Portland below Woodside and Atlanta: **pass**, 0.49 against 0.87 and 0.59, and at every traffic level. Predicted 0.55.
    - Portland below Atlanta on flow: **pass**, 0.28 against 0.44. On rideable days: **pass**, 0.48 against 0.64.
    - Portland below Atlanta on climbing: **fail**, 0.69 against 0.63, as predicted before the run.
  - All five places come out in the author's order: Woodside 0.87 (rated 10), Pasadena 0.60 (8), Atlanta 0.59 (8), Portland 0.49 (7), San Fernando Valley 0.34 (3 or lower). Two held-out places from one rider are weak evidence.
  - The gaps don't match the ratings: places rated 7 and 8 score 0.49 to 0.60. Use the scores to rank, not as marks out of 10.
  - Portland's population tile came from the European Commission's Amazon copy, because its own server was down. The same copy matched the California tile already in use cell for cell.
  - Pasadena and Portland are no longer held out. Any later change to the rules needs new places to test it.
- 2026-12-23: **How the missing-tags part of test 5 is run**, written before running it. For each of the five places, delete speed, lane and surface tags from a random 20% of roads each, estimate traffic again, and score the same 30 doors with middle traffic. It passes if no place's median moves by more than 0.05. Limits: published traffic figures stay in place, tracks and paths keep their paved tag, and it is one random draw per place. It doesn't cover roads missing from the map altogether, or wealth, which need state scale.
- 2026-12-23: **Missing-tags part of test 5: passes** in all five places, limit 0.05. Changes in the median: Woodside +0.011, Atlanta +0.001, San Fernando Valley 0.000, Pasadena 0.000, Portland -0.002. This is an easy test. Most roads have no speed or lane tag to begin with (in Portland 43% have a speed after the deletion and 28% a lane count), and deleting tags changed how hard a road feels on only 1% of Portland's roads. It shows the scores barely use these tags, not that they survive a badly drawn map. The wealth part of test 5 has not been run.
- 2026-12-23: **Map.** `site/` shows one home per hexagon of about 1.1 square km, scored with the frozen rules. Its place scores differ from the official ones by up to 0.02, enough to swap Atlanta (0.61) and Pasadena (0.58), which are tied for practical purposes. A hexagon scores 0 when its home can't get out within the 805 m limit on busy roads. In one Woodside hexagon that is true of 84% of the homes sampled, in another of only 42%, so a single pale hexagon can be bad luck.
- 2026-12-23: added the statewide search and its checks, described above, before running it.
- 2026-12-23: **The author's expectations for California**, given before any cell was scored, in `docs/expected-california.csv`.
  - High: Palo Alto, Mountain View and Redwood City (named as one area), Malibu, San Luis Obispo, Berkeley, San Diego, Solvang, Morgan Hill.
  - Unsure: Santa Barbara and Santa Cruz. The author suspects too few low-traffic roads through the hills. If that's right, they should score lower on quiet riding than the high places do.
  - No low places were named, so this can show whether the model misses good places, but not whether it wrongly praises bad ones. The San Fernando Valley, rated 3 or lower earlier, is the only low one on record.
  - How it is judged: a place counts as found if any cell centred within 10 km of its centre is among the 300 that reach the second pass. That is generous, so the share of all scored cells that would pass the same way is reported beside it. The median rank of the cells within 10 km is reported too, because San Diego is a large city. The three Peninsula towns count once.
  - The author already knows these places as a rider, and some may be on the list for being well known. This is a check on the model, not proof.
- 2026-12-23: **More expectations from the author**, added to the same file, still before any cell was scored.
  - High: Bodega Bay, from a long ride there, and Marin, from its reputation among cyclists.
  - Low: Orange County, Anaheim, Modesto and Bakersfield. Sacramento is a weaker low: perhaps too hot, with hills too far away.
  - Unsure: Davis, which has a lot of bike infrastructure but perhaps poor road riding around it. Petaluma, Santa Rosa and Healdsburg, where the riding should be superb unless fast traffic dominates the roads.
  - How the low places are judged: the median cell within 10 km of the centre should be in the lower half of all scored cells. Orange County is large and varied, so it is judged around Santa Ana. Whether any cell nearby reaches the top 300 is reported as well.
  - The unsure places are reported with their components, and not counted as right or wrong.
  - The model has no measure of how fast traffic goes, only how much there is. If wine country scores well, fast roads are a known way for that to be wrong.
- 2026-12-23: **Statewide check 1 failed as written.** Middle scores from the statewide roads: Pasadena 0.58 (official 0.60), San Fernando Valley 0.36 (0.34), but Woodside 0.72 (0.87). The order held. No California cell had been scored.
  - Cause: the draw of homes, not the data. The check used new random homes. With the same 30 homes on both datasets, the medians are Woodside 0.868 against 0.873, Pasadena 0.597 against 0.601 and the valley 0.345 against 0.342, and no home differs by more than 0.05.
  - **The check is replaced, after seeing it fail,** by that same-homes comparison, which all three places pass. The original assumed that any gap meant bad data, which was wrong.
  - **Correction to earlier results.** With 180 homes each, the medians are **Woodside 0.78**, Pasadena 0.58 and San Fernando Valley 0.35. Woodside's official 0.87 was a lucky draw: 30 homes there give 0.73 to 0.85 nine times in ten. The other two are steady, within about 0.03. Atlanta and Portland haven't been checked this way. The order of these three doesn't change.
  - Test 1's 1,000 runs varied weights and traffic but always used the same homes, so they understated the uncertainty.
  - The first pass keeps 6 homes per cell. In mixed terrain like Woodside that is rough, about 0.07 either way. Check 2 decides whether the cut has to be widened.
- 2026-12-23: **check 2 fails at 300 cells.** All 4,439 cells and the 150 check cells ran without errors. Of the 15 best check cells, 8 would have reached the 300-cell cut; 14 would reach 444.
  - The check was badly set: 300 cells is 6.8% of all cells, so the best tenth of a random sample could never mostly fit, however good the first pass was. The first pass itself is close: rank correlation 0.988 with the 30-home scores, 9 in 10 cells within 0.035. One good cell was missed by about 0.30.
  - **The cut is widened to 450 cells**, as the rule says. Regions still use the best 300, now by second-pass score, and check 4 uses the same 300.
  - **Seen before the second pass, from first-pass scores:** the top is crowded with nearly empty country. The best 300 cells all score above 0.96, and half of them hold fewer than 300 people. The scoring rules don't ask whether many people live there. The expected places were also compared with first-pass ranks at this point, so anything decided about the ranking from here on is after the fact.
- 2026-12-23: added a ranking for cells with at least 5,000 people and made it the main one, before scoring its cells in full. See "Two rankings" above.
- 2026-12-23: **results for "everywhere"**, from the second pass (450 cells, no errors, 98 regions among the best 300).
  - **Check 3, income: passes.** Rank correlation with tract median household income (ACS 2019 to 2023, first-pass scores): -0.20 over 4,428 cells and -0.02 over the 1,249 with at least 5,000 people. Good weather goes with higher income (0.40), quiet riding and few stops with lower (-0.40, -0.39).
  - **Check 4, high places: 3 of 9 found** (the Peninsula, through cells above Redwood City; Solvang; Bodega Bay). 18% of all cells would pass the same way, so this is weak support. Malibu, San Luis Obispo, Berkeley, Morgan Hill and Marin have no cell in the best 300. San Diego is a clear disagreement: its best cell within 10 km has a first-pass score of 0.41.
  - **Check 4, low places: all 5 right** (Santa Ana, Anaheim, Modesto, Bakersfield, Sacramento), and none has a cell in the best 300 within 10 km.
  - **The hunch about quiet riding is half right.** The median cell near Santa Cruz scores 0.77 and near Santa Barbara 0.92, against 0.85 for the middle one of the nine high places.
- 2026-12-24: **results for the main ranking**, cells with at least 5,000 people: 300 cells scored in full, no errors, 135 regions, scores 0.75 to 0.87 for the middle half and 0.98 at most.
  - **Check 4 on this ranking, beside the official one above. High places: 7 of 8 have a cell in the best 300 within 10 km** (the Peninsula, Malibu, San Luis Obispo, Berkeley, Solvang, Morgan Hill, Marin). San Diego has none, and Bodega Bay has no cell with 5,000 people. This bar is low: half of all these cells would pass. A stricter reading agrees: by first-pass rank, the median cell near each of the seven is in the best 36% (Peninsula towns 30 to 36%, the others 2 to 22%), while San Diego's is at 91%.
  - **Low places: 4 of 5 in the lower half.** Santa Ana 90%, Anaheim 92%, Modesto 72%, Sacramento 51% (barely). **Bakersfield is not**, at 40%, and two cells near it make the best 300.
  - This ranking was chosen after seeing first-pass results, so this is encouraging, not a clean test.
  - Quick and full scores agree less here than in empty country: rank correlation 0.89. One cell near Lake Elsinore fell from 0.79 to 0, because 17 of its 30 homes can't get out without too much busy road.
  - A region's best cell can hide a mixed region: around Los Altos Hills the best is 0.95 and the typical cell 0.75. Both are shown.
- 2026-12-24: **the author questions two results for the main ranking.** No rule has changed yet.
  - **Twentynine Palms ranks first, and shouldn't.** Weather is measured along the ride, which climbs to cooler land, and is capped at 300 good days, so a terrible summer hardly shows. Measuring at home with a 95°F limit only moves it to 4th. In June to August just 19% of its days are dry and under 95°F (2022 to 2024), against 92% for Woodside's cell and 96% for Ojai's. Open desert also counts as fully natural scenery.
  - gridMET's daily wind doesn't show Twentynine Palms as windy (3.3 m/s, median cell 3.7), and a wind limit would push Cloverdale from 12th to 278th. Wind isn't used.
  - **Woodside was described as having few trees.** The words came from the middle cell of its region, which includes San Carlos. They now describe the best cell. The measured tree cover on Kings Mountain, Old La Honda and Skyline is over 50%, which is full marks.
- 2026-12-24: Oregon's roads and measurements started. Nothing there will be scored before the author's expectations are recorded.
- 2026-12-24: the author's expectations for Oregon, before any scoring there: they don't know the state well, but Grants Pass and Bend "seemed nice". They are recorded in `docs/expected-oregon.csv` and reported with their rank and components. They aren't a pass or fail test.
- 2026-12-24: **version 9 results**, middle traffic (low, high), version 8 in brackets: Woodside 0.88 (0.91, 0.66) [0.87], Atlanta 0.60 (0.74, 0.57) [0.59], Pasadena 0.49 (0.65, 0.37) [0.60], Portland 0.49 (0.55, 0.45) [0.49], San Fernando Valley 0.33 (0.44, 0.22) [0.34].
  - The order holds, but only just: Pasadena is 0.494 and Portland 0.491, which is a tie. The author rates them 8 and 7. Kings Mountain and Cañada Road keep an effort near 1, as required.
  - Pasadena's fall comes from one road. Angeles Crest Highway carries 98% of the extra effort on the short rides that used to be best from 15 homes there. It is posted at 40 mph, has no mapped shoulder and carries about 3,150 cars a day, just past the 2,900 that feel easy at that speed.
  - **Correction: the Level of Traffic Stress comparison in the version 9 rules was wrong.** It was written from memory and gave a limit of about 1,500 cars a day at 40 mph. [Furth's original tables](https://peterfurth.sites.northeastern.edu/files/2014/05/LTS-Tables1.pdf) have no such number. They put all mixed traffic at 35 mph or more in the worst class, however few cars there are, and bike lanes too from 40 mph. A later version exists that wasn't read.
  - So the tables agree that speed matters a lot, but are stricter than version 9, which lets a fast road with few cars, or with bike lanes, feel easy. Version 9 follows the author's own words on Cañada Road there. Its 4th power is a choice, not a published value.
  - Oregon is scored next with these rules. California waits for the author's view of Angeles Crest, since it takes most of a day.
- 2026-12-24: the author says they avoided Angeles Crest because of fast cars. Version 9 stays as written, and Pasadena's lower score stands. This was asked after the result was known, so it supports the rule but doesn't test it. California is re-scored from the first pass on. Its version 8 results are kept.
- 2026-12-24: **Oregon results**, version 9. 1,153 cells, 450 scored in full plus all 164 with at least 5,000 people, no errors.
  - **The cut for regions changed after seeing the scores.** With the best 300 ranked, all 164 populated cells counted as the best, and 58 of them around Portland merged into one region. Now at most a quarter of the cells are ranked: 41 where people live, 288 everywhere. Scores and the order of cells don't change.
  - **Where people live**, best cell of each region: Phoenix, Talent and Ashland 0.83, Madras 0.81, The Dalles 0.81, Bethany and Rockcreek (west of Portland) 0.78, St. Helens 0.77.
  - **Bend:** its best cell scores 0.70 (low traffic 0.76, high 0.61) and ranks 23rd of 164. Its five cells rank from 23rd to 98th. Riding is quiet (0.93 in the best cell) and weather is the weak part (0.34).
  - **Grants Pass:** three cells, 0.66 to 0.67, ranked 35th, 39th and 40th. They are more even than Bend's, but fall to about 0.40 if traffic is at the high end of the estimate.
  - Weather is the weakest part nearly everywhere: the median populated cell gets 0.41. Madras, The Dalles and La Grande rank high in spite of it.
  - **Income check passes:** -0.11 over all cells, -0.05 over those with at least 5,000 people.
  - Check 2 wasn't repeated for Oregon. Every populated cell was scored in full, so the main ranking can't have lost any.
- 2026-12-24: **a serious problem with both statewide rankings: roads with no surface tag count as paved, and in the country many aren't.** Found when the routes near Madras were looked at, after Oregon was scored.
  - In Oregon's "everywhere" ranking, a best ride has on average 71% of its length on roads with no surface tag, and 35% on small ones (unclassified, residential, service). Many are logging, BLM or Forest Service roads. Where people live it is 62% and 29%.
  - Of the small country roads that do have a tag, most are unpaved: named unclassified roads 87% in Oregon and 67% in California, named residential ones 57% and 54%. Even tertiary roads are 37% unpaved in Oregon, against 13% in California. Mappers may tag gravel more often than asphalt, so the true shares for untagged roads could be lower.
  - So the top of "everywhere" in Oregon can't be trusted, and La Grande, Madras, Harbor and Springfield are in doubt where people live. The version 8 California results have the same flaw, by an amount not yet measured.
  - California's re-score was paused in its first pass, because it uses the same assumption. No rule has changed yet.
- 2026-12-24: the author wants a gravel switch, or gravel ruled out if that is too hard. See "Version 10" above.
- 2026-12-24: **surface checks: one failure in each state.** Nothing had been scored yet.
  - The first try used one cut for all roads and found only 25% of Oregon's paved small country roads. Two things changed after seeing that. Each group (town, bigger country roads, small country roads) now has its own cut. And known roads are weighted to resemble the unlabeled ones, which are less remote.
  - **Check 1, small country roads,** where 90% of what is called paved is paved: Oregon finds 40% of the paved ones and **fails** the 60% target. California finds 75% and passes. Bigger country roads: 97% and 99% found. Town roads are all taken to be paved, which is right for 96% and 98%.
  - **Check 2, untagged roads with an official surface:** Oregon passes (19% estimated, 23% official). California **fails** (22% against 39%). Fitting on agency roads as well, the planned adjustment, doesn't change that. These roads use the official surface, so the bias matters only for similar roads outside agency land.
  - Both failures mean the same thing: some good paved country roads are left out. Remote places may score too low on pavement.
  - Small country roads called paved: 14% of their length in Oregon, 38% in California. About half and two thirds of these roads are estimates.
  - The well-known roads around Woodside keep their pavement. Near Madras, Hay Creek Road doesn't.
  - Cells with enough homes on paved roads: Oregon 860 (was 1,153), California 3,642 (was 4,439). Cells with at least 5,000 people stay at 164 and 1,250.
  - Statewide check with the new surfaces: Portland 0.48 (0.49), Pasadena 0.49 (0.49 in version 9), San Fernando Valley 0.35 (0.33), Woodside 0.72, as in the version 8 check, because of the homes drawn.
  - The five single places and the city map still use version 9 or older surfaces.
- 2026-12-24: **version 11, variety counts twice as much**, at the author's request. The five rated places, scored again from their version 9 rides: Woodside 0.88 (was 0.88), Atlanta 0.53 (0.60), Pasadena 0.44 (0.49), Portland 0.44 (0.49), San Fernando Valley 0.29 (0.33). The order holds, and Pasadena and Portland are still tied.
  - Woodside barely moves, as predicted, so this doesn't capture that it "felt limited". That would need more than three rides per length.
  - Atlanta, Pasadena and Portland lose about 11% because few of their rides reach 0.70, not because rides there are all alike. Atlanta falls although the author likes its loops.
  - With the old factors, scoring again from saved rides gives the same scores for 75 Oregon cells tried.
  - **It hardly changes Oregon's order** on pavement: rank correlation 0.999 over the first-pass scores of the 164 cells with at least 5,000 people, and 0.993 over the 450 cells scored in full. Most homes there have few rides that reach 0.70, so nearly every place loses about the same. The cells picked for full scoring still cover the new first-pass top 215.
  - Oregon's pavement passes were run with the old factors, and are scored again from their saved rides before being ranked.
- 2026-12-24: **Oregon results on pavement**, versions 10 and 11 together. 860 cells, 450 scored in full plus all 164 with at least 5,000 people, no errors. 41 cells are ranked where people live, 215 everywhere.
  - **Where people live**, best cell of each region: The Dalles and Chenoweth 0.78, Bethany, Rockcreek and Cedar Mill 0.74, St. Helens 0.71, Medford, Phoenix, Talent and Ashland 0.70, Veneta 0.68.
  - **Everywhere:** Brookings 0.86, Drain 0.84, Spray 0.83, Fossil 0.83, Heppner 0.82.
  - **Grants Pass** ranks 19th, 35th and 52nd of 164, best 0.60, but 0.36 if traffic is at the high end. **Bend** ranks 22nd to 114th, best 0.60.
  - Madras falls from 0.81 (version 9) to 0.63 and 14th. The surface estimate misses many paved country roads, so remote places may score too low.
  - Small country roads with no surface tag are now 7% of a best ride's length where people live and 4% everywhere. All roads with no tag are still 45% and 47%, mostly bigger country roads, where the estimate tested well.
  - **Income check passes:** 0.05 over all cells, 0.12 over those with at least 5,000 people.
- 2026-12-24: **from California on, up to 7 rides per home and length are saved instead of 3**, as the author chose, to see whether counting more than three separates places usefully. The score and the "Good rides" column still use the first three, which come out the same either way. Oregon keeps 3 and is only redone if counting more proves useful.
  - Six homes each around Woodside, Pasadena and Portland, looking for up to 10: 2 to 9 different rides found, at about the same speed. Good ones around Woodside: 0 to 3 short, 3 to 5 long. None around Pasadena or Portland.
- 2026-12-24: **holes in California's land data, found by a review before its new run and repaired.** The map server had sent three pictures with a rectangle left blank, and blank was read as no nature, nothing built and no trees.
  - Land cover was missing around Oxnard, Camarillo, Newbury Park and the western Santa Monica Mountains (37,967 streets), and in the northern Imperial Valley (7,079). Tree cover was missing in southern and western Bakersfield (7,554). In trial cells, filling the gaps moved scores by up to 0.07, in both directions.
  - **The version 8 California results and the stopped version 9 run used these files.** Oregon's have no holes.
  - All three were downloaded again. The pixels that were there before are the same. The build now stops if more than 0.1% of a block's streets have no data.
  - Roads and people just across the Mexican border had been counted: 647 km of roads, and about 433,000 people. They no longer are.
  - Corrected above: the surface estimate never used roads with the same name, although the rules said so.
  - Left as they are: 26 California roads the BLM calls "paved" aren't recognized, and its "natural improved" roads count as dirt. The traffic estimate may also halve one-way roads twice (930 km of uncounted roads in California); the evidence is mixed.
- 2026-12-24: **Oregon with gravel allowed.** Same cells, no errors, 41 ranked where people live and 215 everywhere.
  - **Where people live**, best cell of each region: Ashland, Phoenix and Talent 0.86, Madras 0.84, The Dalles and Chenoweth 0.83, Bethany, Rockcreek, Cedar Mill and Portland 0.82, McMinnville 0.81.
  - No populated cell scores lower than on pavement. The median gain is 0.05. La Grande gains most, from 0.43 to 0.77.
  - Bend's best cell goes from 0.60 to 0.75 (16th) and Grants Pass's from 0.60 to 0.67 (36th).
  - Gravel costs no extra effort in these rules, so many best rides are mostly gravel. From Ashland's best cell, the best short ride has 28 km of it in 32.
- 2026-12-24: California's data was rebuilt with the holes filled and Mexico left out. 3,652 cells have enough homes on paved roads, 1,242 of them with at least 5,000 people. Statewide check under version 11: Woodside 0.67, Pasadena 0.43, San Fernando Valley 0.31, in the expected order. They were 0.72, 0.49 and 0.35 before variety counted for more. Scoring started, with up to 7 rides saved.
- 2026-12-24: **California where people live, on pavement**, versions 10 and 11 together. 1,242 cells with at least 5,000 people, the best 300 scored in full and ranked, no errors.
  - **Best cells:** Woodside 0.93, Magalia 0.92, Mono Vista 0.92, Los Gatos 0.91, Piedmont 0.90, Moraga 0.90, Livermore 0.90, Los Altos Hills 0.89, Sebastopol 0.89, Jackson 0.88. At high traffic, Woodside keeps 0.64, Mono Vista 0.57 and Los Altos Hills 0.60, while Magalia keeps 0.93. The top scores are too close for their exact order to mean much.
  - Twentynine Palms, first in version 8, is 162nd with 0.60. Its weather scores 0.24.
  - **Against the author's list**, by the best first-pass cell within 8 km: Palo Alto, Mountain View, Redwood City, Berkeley, Solvang, Marin and Morgan Hill rank 3rd to 62nd. San Diego (539th), San Luis Obispo (703rd) and Malibu (1,095th) don't fit "high". Bakersfield, Modesto, Santa Ana and Anaheim are 432nd to 987th, as expected of "low".
  - The rides looked at (one in each place) lose on Kanan Dume Road's 55 mph limit in Malibu, on 45 mph roads out of San Luis Obispo, and on traffic, stops and little greenery in San Diego. Not settled whether that is fair.
  - **Income check passes:** 0.00 over all cells, 0.09 over those with at least 5,000 people.
  - **Known mistake: San Fernando (36th, 0.79) rests on May Canyon Road**, a rough track tagged both `surface=paved` and `smoothness=bad`. The rules ignore `smoothness` when a surface is tagged. About 396 of 449,000 km of usable paved road in California are tagged this way, and 39 km in Oregon. 7 of the 300 ranked cells have more than 5 km of it within 10 km.
  - The page now shows up to seven routes per length for California: the best three, and others only if they reach 0.70.
- 2026-12-24: **Georgia, then Washington, are next**, as the author chose. Same rules, with up to 7 rides saved and the rough-pavement rule from the start. California and Oregon get that rule after them, because California is still being scored.
  - Projections: Georgia West (EPSG:26967) and Washington South (EPSG:32149), both stretched by at most about 0.1% inside the state. Canadian roads and people in Washington's extract are left out, as Mexico's are in California.
  - Written before scoring: typical speed limits come from California's mapped roads, and may be wrong elsewhere. There is no list of expected places for either state, so only Atlanta, which the author rated, can be checked.
- 2026-12-24: **California everywhere, on pavement.** 450 cells scored in full, 300 ranked in 102 regions, no errors. Best: Monte Sereno and Scotts Valley 0.99, Woodside and Portola Valley 0.99, Stinson Beach 0.99, Bodfish 0.98, Solvang and Los Olivos 0.97.
  - **Check 2 passes:** of the 15 best of 150 random cells, 14 have a first-pass rank within 450. The other is 482nd and would have been ranked with 0.85.
  - Check 4: 5 of the 9 places expected to be high have one of the best 300 cells within 10 km. San Diego, San Luis Obispo, Malibu and Bodega Bay have none (Palo Alto, Mountain View and Redwood City count as one place). None of those expected to be low has one.
  - May Canyon Road still counts as paved here.
- 2026-12-24: **Georgia built.** 1.94 million streets, 10.97 million people, 3,136 cells, 534 of them with at least 5,000 people. No missing values. Atlanta scores 0.54 statewide against 0.53 on its own.
  - Surfaces: 90% of the small country road length called paved is, and 83% of what is paved is found. Untagged roads with an official surface: 13% estimated, 13% official, though that is only 160 km. There are no BLM roads.
  - Mapped speed limits run about 5 mph above the typical ones used for roads without one: 45 against 40 on tertiary country roads, 45 against 40 on primary and 40 against 35 on secondary roads in town. Speeds may be a little low there.
- 2026-12-24: **Washington built.** 1.46 million streets, 7.82 million people, 1,347 cells, 318 of them with at least 5,000 people. No missing values. No place there was scored before, so nothing can be compared.
  - The first land cover image around Vancouver had a hole (942 streets). The build stopped on it, as intended. A second copy has none, and is otherwise identical.
  - Surfaces: 90% of the small country road length called paved is, and 60% of what is paved is found, right at the limit set beforehand. **Untagged roads with an official surface fail the check:** 14% estimated, 27% official (more than 10 points apart). As in California, that may leave out paved country roads, so remote places may score too low. The BLM file has no roads there.
- 2026-12-25: **Georgia where people live, on pavement.** 534 cells with at least 5,000 people, the best 300 scored in full, 134 ranked in 55 regions, no errors.
  - **Best cell of each region:** Thomaston 0.86, Gray and Macon 0.85, Aldora 0.83, Cairo 0.82, Griffin 0.81, Trion and Summerville 0.81, Hampton 0.80, Dalton 0.80, Chickamauga 0.80, Rome 0.79, Dahlonega 0.79.
  - Thomaston keeps 0.85 at high traffic, and 92% of its best short ride is on roads with a traffic count. Gray falls to 0.75, Hampton to 0.51 and Dalton to 0.55. Over all best rides, 38% of the length has a count.
  - Central Atlanta's fully scored cells get 0.55 to 0.67. By first-pass score, the cells within 9 km of its center rank 60th to 185th of 534.
  - The surface is estimated for about half of the best rides' length. In Cairo and Trion it is estimated for the whole best short ride.
  - **Income check passes:** -0.15 over all cells, -0.30 over those with at least 5,000 people (limit 0.5). The link is stronger than in the other states: quiet roads are in poorer places.
- 2026-12-25: **Georgia everywhere, on pavement.** 450 cells scored in full, 300 ranked in 99 regions, no errors. Best: Shiloh, Pine Mountain and Hamilton 0.91, Dahlonega and Blairsville 0.90, Sparta 0.89, Manchester and Warm Springs 0.88, Lumpkin 0.88.
  - 66% of the best rides' length has a traffic count and 65% a recorded surface.
  - **Check 2 passes:** the 15 best of 150 random cells all have a first-pass rank within 450.
- 2026-12-25: **a gap in the first pass, found by that check and closed.** One random cell scored 0.00 in the first pass and 0.76 in full. A home on a cut-off road scores 0, and with six homes a few of those can pull a good cell's median to 0.
  - **New rule, for every state:** if at least 2 of the 6 homes score 0 and the median of the others reaches the pass's cut, the cell is scored in full too. This only adds cells. The 30-home median still counts homes scoring 0, and decides.
  - It added 43 cells in Georgia, 12 in California and 26 in Oregon. One new cell enters each of three rankings, and one drops out: Greensboro in Georgia (286th everywhere), Columbia City (69th) and Lincoln Beach (97th, with gravel) in Oregon. No ranking of populated places changes.
- 2026-12-25: **Washington where people live, on pavement.** 318 cells with at least 5,000 people, 302 scored in full (2 of them from the second-look rule), 80 ranked in 38 regions, no errors.
  - **Best cell of each region:** Gig Harbor and Canterwood 0.70, Port Angeles 0.68, Sequim 0.66, Asotin and Clarkston 0.64, Oak Harbor 0.63, Bellingham 0.62, Monroe 0.62, Shelton 0.61, Centralia 0.60. The best cell around Seattle, Mercer Island and Kirkland has 0.57.
  - Weather holds scores down: good weather is 0.24 to 0.55 in the 15 best cells. Canterwood falls to 0.41 at high traffic, below Port Angeles (0.58) and Sequim (0.55).
  - The best rides around Port Angeles and Sequim follow the Olympic Discovery Trail, a long car-free path. 41% of the best rides' length has a traffic count and 52% a recorded surface.
  - **Income check passes:** 0.04 over all cells, 0.01 over those with at least 5,000 people.
- 2026-12-25: **Washington everywhere, on pavement.** 457 cells scored in full (7 from the second-look rule), 300 ranked in 91 regions, no errors. Best: Lyle 0.83, Klickitat 0.82, Port Angeles 0.82, Kalama 0.80, Coupeville 0.79, Starbuck 0.79, Freeland 0.79.
  - 55% of the best rides' length has a traffic count and 47% a recorded surface. Around Port Angeles the best cells fall from about 0.80 to 0.56 at high traffic. Lyle and Klickitat don't fall.
  - **Check 2 passes:** the 15 best of 150 random cells were all scored in full. One had a first-pass rank of 875th and was only included because of the second-look rule.
- 2026-12-25: **the rough-pavement rule applied to California where people live.** 474 km of road no longer count as paved. Every cell with such a road within reach of its saved rides was scored again: 2,386 in the first pass and 233 of the 300 scored in full. The old files are kept.
  - **San Fernando is gone.** Its two ranked cells (36th and 89th) now score 0.31 and 0.33 in the first pass, 668th and 635th of 1,242, and no longer reach full scoring.
  - Little else moves: 11 of the 300 cells by more than 0.02, and the 12 best stay the same. Rohnert Park (0.58 to 0.50) and Santa Rosa lose the most, mainly through Sonoma Mountain Road, mapped as paved with `smoothness=bad`.
  - "Everywhere" is still being scored again, so the page shows its old results.
- 2026-12-25: **the rough-pavement rule applied to California everywhere.** 300 ranked in 100 regions, no errors, and the 12 best cells stay the same. 7 cells move by more than 0.02, most of them near Sonoma Mountain Road: Rohnert Park (0.92 to 0.83), Glen Ellen (0.94 to 0.87) and Kenwood (0.85 to 0.77), and Lone Pine (0.85 to 0.79). San Fernando isn't scored in full any more. California's pages now all use the rule.
  - **Check 2 still passes:** 14 of the 15 best of 150 random cells have a first-pass rank within 450.
  - Check 4 comes out the same: 5 of the 9 places expected to be high have one of the best 300 cells within 10 km, and none of those expected to be low has one.
- 2026-12-25: **the rough-pavement rule applied to Oregon**, on pavement and with gravel. No errors, and the best places stay the same in all four rankings.
  - On pavement, 40 km no longer count as paved. Around St. Helens the best cell where people live goes from 0.71 to 0.68, and one nearby cell from 0.79 to 0.70 everywhere.
  - With gravel, 1,293 km of very rough road no longer count at all. Fort Klamath (0.75 to 0.62) and Bonanza (0.72 to 0.63) lose the most, but neither was ranked. Two cells near Rocky Point (181st and 212th) leave the ranking.
  - Every state's results on the page now follow the same rules.
- 2026-12-25: **gravel is paused**, as the author chose: it is an afterthought and doesn't justify the computing time. Oregon keeps its gravel lists. California's rough gravel pass stopped partway, and its finished cells are kept. Georgia and Washington have none.
- 2026-12-26: **what if the easy limit were as strict as Furth's?** The 5,000 cars a day rests on one rider and two roads, and the count behind it covers 38% of Kings Mountain Road. [Version 2.2 of the Level of Traffic Stress tables](https://peterfurth.sites.northeastern.edu/files/2014/05/LTS-Tables-v2.2.pdf), now read, puts a two-lane road with a center line at about 40 mph in the worst class from 1,501 cars a day. Our limit there is about 2,900. Starting from 2,560 instead of 5,000 gives 1,500. A test only: **no rule or published result changes.**
  - The same 60 homes in each rated place, statewide roads, middle traffic, now and stricter: Woodside 0.68 and 0.55, Atlanta 0.55 and 0.53, Portland 0.44 and 0.44, Pasadena 0.43 and 0.41, San Fernando Valley 0.33 and 0.28. The 1,500 limit on bigger streets in town was left alone.
  - The order holds, but Woodside's lead over Atlanta shrinks from 0.13 to 0.01. At high traffic Woodside is slightly behind Atlanta under both limits (0.49 against 0.51, and 0.46 against 0.49).
  - The stricter limit adds effort to Kings Mountain Road (1.00 to 1.74), against the author's view that it feels about like an empty road.
  - Predicted beforehand: Woodside and Pasadena fall most, the valley hardly. Right about Woodside, wrong about the valley, which fell more than Pasadena.
  - The state rankings weren't tested. Places that depend on moderately busy country roads would be expected to fall.
- 2026-12-26: **Malibu and San Luis Obispo, looked at again.** The author now says Malibu is very nice inland, away from the coast and the busy roads, and that San Luis Obispo was a guess from driving through, not a place they have ridden.
  - **Inland, the model agrees.** Three cells in the Santa Monica Mountains are ranked in California everywhere: 210th (0.86), 274th and 280th (0.82). Their rides use Piuma, Stunt, Latigo Canyon, Decker and Yerba Buena roads and Mulholland Highway. Where people live, the best nearby cell is Westlake Village, 79th with 0.69 (0.44 at high traffic).
  - **On the coast it says no:** of the six scored cells along the shore from Malibu to Topanga, four have no ride at all for most homes in the first pass, and a fifth scores 0.15. The sixth, by the lower end of Tuna Canyon Road, scores 0.80 in full, just below the 0.81 needed to be ranked.
  - Malibu counted as a miss because the check looks within 10 km of a point on the coast. The check's published result stays as it is, since this was looked at after the scores were known. San Luis Obispo is weaker evidence than it was taken for. No rule changes.
- 2026-12-26: **San Diego was a guess too.** The author has never ridden there, so its low score isn't a disagreement with experience. The note of 2026-12-23 that the author knows the listed places as a rider was wrong for San Diego and San Luis Obispo. Check 4's published counts stay as they are.
- 2026-12-26: **Pennsylvania is next**, as the author chose, on pavement and with the same rules as Georgia and Washington. Written before any cell is scored.
  - Projection: Pennsylvania South (EPSG:32129), stretched by at most 0.05% anywhere in the state. Roads stop at the state line, so places near Philadelphia, the Delaware River and the southern border may score too low.
  - No place there has been scored or rated before, so there is nothing to compare with unless the author names some first.
- 2026-12-26: **thin gaps in the eastern land pictures, found when Pennsylvania's build stopped.** In Pennsylvania and Georgia the map server leaves the last column of each picture blank (30 m wide), and each block is made of four pictures. Fetching again gives the same gap, so pictures now overlap by one column. In the block tested, no street is without data any more and all other pixels are the same.
  - Georgia keeps its files: 411 of its 1.94 million streets (0.02%) lie on a gap. The western states don't have these gaps.
- 2026-12-27: **Pennsylvania built.** 2.16 million streets, 13.31 million people, 3,521 cells, 561 of them with at least 5,000 people. No missing values.
- 2026-12-27: **check 2 fails for Pennsylvania at 450 cells, so the cut is widened to 600**, as the rule says, before any ranking went on the page. Of the 15 best of 150 random cells, 10 have a first-pass rank within 450 and an 11th was added by the second-look rule. Rough scores there are packed closely together: 0.60 at 450th and 0.57 at 600th.
  - With 603 cells scored in full (3 from the second-look rule), all 15 are reached. The 9 random cells good enough to be ranked had already been scored at 450.
  - Of the 24 random cells with at least 5,000 people, the 5 good enough for that ranking were all scored in full.
- 2026-12-27: **Pennsylvania where people live, on pavement.** 300 cells scored in full, 140 ranked in 53 regions, no errors.
  - **Best cell of each region:** Goldsboro 0.74, Glenmoore 0.74, Birdsboro 0.73, Connellsville 0.70, Avondale 0.70, Red Hill 0.70, Manchester 0.69, Dillsburg 0.68, New Hope 0.67, Sewickley Heights 0.67. At high traffic Goldsboro keeps 0.73 and Birdsboro 0.67, while Avondale falls to 0.54 and New Cumberland (0.74, beside Goldsboro) to 0.57.
  - Weather holds scores down: good weather is 0.18 to 0.30 in the 15 best cells, and quiet riding 0.94 to 1.00.
  - By first-pass score, no cell within 9 km of the center of Philadelphia or Pittsburgh ranks above 419th of 561.
  - **Income check passes:** 0.22 over all cells, 0.24 over those with at least 5,000 people (limit 0.5). Richer areas have better weather (0.48 and 0.43), which is most of it.
- 2026-12-27: **Pennsylvania everywhere, on pavement.** 603 cells scored in full, 300 ranked in 51 regions, no errors. Best: Bendersville and Arendtsville 0.79, Fairfield 0.78, Warfordsburg and York Haven 0.77, Hopewell, Rainsburg and Blain 0.76, Riegelsville 0.75. Bendersville keeps 0.79 at high traffic.
  - 49% of the best rides' length has a traffic count and 42% a recorded surface. Where people live it is 37% and 39%.
  - On the two best rides of each length around the 25 best cells of each ranking, 99.9% of the length has no access restriction and none is tagged as rough. Only 32% has a posted speed on the map. The rest use typical speeds from California, which may not fit Pennsylvania.
- 2026-12-27: **gravel resumes**, as the author chose: California first, keeping its finished cells, then Georgia, Washington and Pennsylvania. Same rules as Oregon's gravel lists. Pennsylvania scores its best 600 cells in full, as on pavement. No random cells are scored with gravel, so check 2 isn't repeated for it.
- 2026-12-28: **gravel is ranked in California, Georgia, Washington and Pennsylvania**, so all five states have it. No errors and no missing values. Scores in brackets are at high traffic. Check 2 wasn't repeated.
  - **California:** where people live, Los Gatos 0.96 (0.95), Magalia 0.94 (0.94), Mono Vista 0.94 (0.85), Woodside 0.93 (0.64), Livermore 0.93 (0.85). Everywhere, Monte Sereno, Tehachapi, Woodside and Timber Cove 0.99. 300 ranked in each.
  - **Georgia:** where people live, Rome 0.88 (0.67), LaFayette, Gray and Thomaston 0.87, 134 ranked. Everywhere, Eton 0.91, then Dahlonega, Hamilton, Pine Mountain and others at 0.90, 300 ranked.
  - **Washington:** where people live, Bellingham 0.82 (0.70), Port Angeles 0.79 (0.60), Sequim, Centralia and Selah 0.78, 80 ranked. Everywhere, Port Townsend 0.87 (0.54) and Lyle 0.87 (0.87), 300 ranked. The best score where people live rises from 0.70 to 0.82, the most of these four states.
  - **Pennsylvania:** where people live, New Cumberland, Glenmoore, Red Hill and Birdsboro 0.74, 140 ranked. Everywhere, Arendtsville 0.80, then Newburg, Needmore and Hyndman 0.79, 300 ranked. Gravel hardly changes the top there.
  - Gravel is 16% to 34% of the listed rides' length where people live and 32% to 48% everywhere. The surface is estimated for 39% to 59% of it, so many of these rides need checking before riding.
- 2026-12-28: **the listed routes now favor loops**, in all five states and all four rankings, after a trial the author found much better. **No score or ranking changes.** Scores still come from the best rides of any shape.
  - **How:** besides the earlier search, each home tries up to 40 turning points and looks for a way home with the streets already ridden made four times as costly. Rides are then put in order with up to 15% taken off, in proportion to how much of the ride lies within 40 m of another part of itself. The other side of a divided road counts as repeated. The 15% is a judgment.
  - A ride is called a loop if less than 30% of it is repeated, there and back if more than 80% is, and partly a loop in between. The score beside it has nothing taken off.
  - **Before,** 84% to 98% of the first-listed rides where people live were there and back, and at most 2% were loops. **Now,** on pavement where people live, loops are 82% in Pennsylvania, 39% in Washington, 38% in Georgia, 23% in Oregon and 17% in California. With gravel everywhere they are 59% to 96%.
  - The first-listed ride scores 2% to 4% less on average, and at most 15% less. In a few places the new search finds a better ride than before, by up to 18%, so the scoring search misses some good rides.
- 2026-12-28: **a test planned: loops counted in the scores.** The author finds loops more desirable than there-and-back rides, and liked a trial in which the listed rides favor them. Written before any of the five rated places is scored this way. A test only.
  - **What changes:** the search also looks for a way home on other roads, and a ride loses up to 15% of its value, in proportion to how much of it lies within 40 m of another part of itself. The other side of a divided road counts as repeated. A ride has to reach 0.70 after this loss to count as one worth doing.
  - The same 60 homes in each place as in the 5,000-car test, statewide roads, middle traffic. Scores then: Woodside 0.68, Atlanta 0.55, Portland 0.44, Pasadena 0.43, San Fernando Valley 0.33.
  - **Predicted:** every place falls. Atlanta falls least, to about 0.53, because it has many streets to choose from. Woodside falls most, to about 0.61, but stays first. Portland about 0.42, Pasadena 0.40, the valley 0.31 and still last.
  - If Woodside isn't first or the valley isn't last, nothing more is run until the author has seen it.
- 2026-12-28: **the loops test: the order holds, but the scores fit the author's ratings no better.** 60 homes in each place, middle traffic, now and with loops counted: Woodside 0.68 and 0.58, Atlanta 0.55 and 0.49, Portland 0.44 and 0.40, Pasadena 0.43 and 0.39, San Fernando Valley 0.33 and 0.28.
  - **Woodside's lead over Atlanta shrinks** from 0.13 to 0.09, though the author rates Woodside well above it. At high traffic Atlanta is ahead either way (0.51 against 0.49 now, 0.45 against 0.42 with loops).
  - Woodside loses twice. Its rides repeat roads, and fewer of them still reach 0.70 after the loss: a typical home goes from 4 rides worth doing to 2. The second effect is small at middle traffic: judging rides against 0.70 before the loss gives 0.58 too.
  - Atlanta gains nothing. Its first-listed short ride is a loop for 43% of homes, but its best loops score lower than its there-and-back rides.
  - **Predictions:** right about the order, about every place falling and about Woodside falling most. Wrong about sizes: Woodside was expected at 0.61 and Atlanta at 0.53, and Atlanta doesn't fall least.
  - Computing time per home is 2.3 times as long. The run without loops gives exactly the scores of 2026-12-26.
  - **No state is scored this way** unless the author decides so. The listed routes keep favoring loops.
- 2026-12-26: **France and Italy, feasibility tested,** in [europe-feasibility.md](europe-feasibility.md). Nothing was scored and no rule changed. ESA WorldCover and Copernicus GLO-30 fail as direct replacements: on the same US streets they raise the scenery score (0.60 to 0.88 in Atlanta) and climbing (by about 30%). The traffic estimate has not been compared with French counts, so that its pass marks can be written first.
- 2026-12-26: **the author agreed to the pilot in Haute-Garonne**, a wider rule for homes in Europe, and rides that cross into Spain. They asked for Pau as a second area kept aside. The checks above were written after that, before any estimate was compared with a count.
  - The author's expectations for Italy: Tuscany "was incredible", and the Castelli Romani outside Rome were "also great but that was 20 years ago (might be busier now)". They were not asked which part of Tuscany yet, so it has no coordinates. No place in France, and no bad place, has been named.
- 2026-12-26: **what differs between countries moved to `country.py`**, with the US as the default. US results are unchanged: Oregon's 716,000 ways and 1.02 million streets give the same tags, table traffic, car speeds and 110,372 possible homes as the old code, and car trips are the same in the three 25 km squares compared. Rides weren't searched again, because that code didn't change.
- 2026-12-26: **Pyrénées-Atlantiques has few counts on minor roads:** 41 of its 278, in 27 squares of 10 km, from 2012 to 2022. Isère has 278 in 70. All 278 points lie within 20 m of a mapped road. Its pass marks stay, but it is the weaker of the two tests, and a 90% bootstrap range is reported with both. Only locations and years were looked at.
- 2026-12-26: **the author accepted the checks and pass marks for France,** still before any estimate was compared with a count, **and named places in France.**
  - They rode a bikepacking trip "around Brittany and down the atlantic coast": "cars were very respectful and it was rolling hills and incredible". Recorded as high in `docs/expected-france.csv`. Drivers' behavior isn't something the model measures.
  - They rode in both Italian places. For Tuscany they remember only "countryside". They don't know Italy well enough to name bad places, so the check can't show whether the model overrates any.
  - Tuscany, Brittany and the Atlantic coast are whole regions, so they can only be compared as regions, not as towns. How is decided before any of them is scored. None is in the pilot.
- 2026-12-26: **how the traffic check matches a count to a road,** decided before running it: the nearest road within 30 m that carries the count's own route number in OpenStreetMap. Sites without one are left out and counted.
- 2026-12-26: **how French traffic settings are fitted if the US ones fail,** written before the check was run.
  - Two kinds of number may change: car trips per person, by one factor for the whole country, and the cars per day in the table, by one factor for each road class in town and in open country. Low, middle and high move together. The formula, the 6 km trip scale and everything in the scoring stay.
  - Trips are chosen from 0.25, 0.35, 0.5, 0.7, 1, 1.4 and 2 times the US figure. For each, the table factors are the ones that make the middle ratio 1, between 0.2 and 5. A group with under 20 sites keeps a factor of 1. The trips with the smallest typical error on minor roads win.
  - All of that is repeated without each fifth of the 10 km squares, and judged on the squares left out.
- 2026-12-26: typical speed limits in France are the middle value over mapped streets, by class, in the country and in town. The same method on California's streets gives the limits used for the US. A class with under 30 mapped streets keeps the value of the class below it.
- 2026-12-26: **the first traffic check in Haute-Garonne fails, with the US settings and, narrowly, with French ones.** Nothing was scored. Isère and Pyrénées-Atlantiques haven't been touched.
  - 2,744 of 2,807 count sites lie on a road with the same number, 1,253 of them on minor roads in 84 squares of 10 km.
  - **US settings, minor roads: typical error 2.27** (90% range 2.18 to 2.39, limit 1.8) **and lean 2.06** (limit 1.33). Estimates are about twice the counts on nearly every class: French D roads are quieter than American roads of the same class.
  - **Settings fitted as written beforehand, on squares held out: typical error 1.87** (1.82 to 1.95), so **it misses the limit**. The lean is 1.00 and passes. Bigger roads go from 1.66 to 1.47.
  - The fit: car trips 0.7 times the US figure. Table factors, country and town: primary 0.74 and 0.42, secondary 0.45 and 0.31, tertiary 0.20 and 0.39, unclassified 1.31 in the country. Tertiary in the country sits at the lowest factor allowed.
  - Looked at afterwards: using one middle count per class instead gives 2.31, so the car-trip model does help. Estimates are pulled toward the middle: about 2.4 times too high below 250 cars a day, and half the count above 5,000.
  - Ignoring speed, the fitted estimates put 93% of the minor sites on the right side of the traffic level that feels easy (5,000 in the country, 1,500 in town), against 89% with US settings. But 20 of the 125 minor sites that are really busier than that are called easy, and so are 130 of 597 on bigger roads, against 24 with US settings.
- 2026-12-26: **the way typical speed limits are measured doesn't seem to transfer.** The rule set beforehand gives, in mph, country and town: primary 50 and 31, secondary 43 and 31, tertiary 31 and 19, unclassified 31 and 19, residential 19 and 19. On country roads the mapped limits are often those of villages, on short streets, while open road at the national limit of 80 km/h tends to go untagged. The values aren't in `country.py`, so a build still stops, until the author decides.
- 2026-12-26: **the author accepted the French traffic settings although they miss their limit** (1.87 on squares held out, limit 1.8), to be tested once, unchanged, in Isère and Pyrénées-Atlantiques with the limits already set. They also accepted that typical limits on French country roads count by length. Both are now in `country.py`, committed before the test was run.
  - Typical limits in mph, country and town: motorway 81 and 56, trunk 68 and 43, primary 50 and 31, secondary 50 and 31, tertiary 50 and 19, unclassified 31 and 19, everything smaller 19.
  - **An oddity to watch:** in open country the table now gives unclassified roads (about 330 cars a day) more than tertiary ones (180), before car trips are added. Only 35 unclassified sites were counted, probably the busier ones, so quiet lanes may be overestimated.
  - Isère's figures are for sections of road, from its 2022 map. Each is compared at the middle of its section. Sections without a figure or a year, or older than 2012, are left out.
- 2026-12-26: **the French traffic settings pass in both departments kept aside.** Used once, unchanged, after commit 70c0f03. Limits: typical error 2.0, lean 0.67 to 1.5.
  - **Isère, 247 minor-road sites in 68 squares of 10 km: typical error 1.75** (90% range 1.63 to 1.88), **lean 0.74.**
  - **Pyrénées-Atlantiques, 41 sites in 27 squares: typical error 1.44** (1.36 to 1.64), **lean 0.77.** The weaker test of the two.
  - Both lean low: estimates are about a quarter under the counts. The settings aren't corrected for it, since that would use up the test.
  - **Busy roads are the weak spot.** Ignoring speed, and taking 5,000 cars a day in the country and 1,500 in town as the most that feels easy, 23 of Isère's 75 busy minor sites are estimated as easy, and 1 of 5 in Pyrénées-Atlantiques. On bigger roads it is 48 of 374 and 34 of 101. Published counts replace the estimate where there are any.
  - **The smallest roads are still untested.** Unclassified and residential roads have 11 sites in Isère and 1 in Pyrénées-Atlantiques. Isère's 6 residential sites give 1.92; the rest are too few to report.
  - Haute-Garonne with the final settings gives 1.80 and a lean of 1.00, but on the counts the settings were fitted to. The fair figure stays 1.87.
- 2026-12-26: **choices the plan for France left open,** written before any of these layers was used.
  - **Natural land** comes from CORINE Land Cover 2018. Like NLCD, it keeps pasture and crops apart from natural grassland. Natural means its forests, natural grassland, moors, scrub, bare land, wetlands and water. Pasture, crops, mixed farmland and city parks don't count. As in NLCD, where a road or a yard makes a cell "developed", a 30 m cell with at least 1% of its ground sealed isn't natural. CORINE misses patches under 25 hectares, so small woods count only through tree cover.
  - Check 4 gets a third part: at the same 100 points, the average share of natural land is within 10 points of the photos'.
  - **Elevation in Spain** comes from the national 5 m bare-ground model (CC BY 4.0), sampled every 10 m like the French one. It is only used where the French one has nothing.
  - **Published counts on French roads** are points, not sections. A count is used along its own road, by route number, up to 3 km away, and no further than the first junction with another tertiary or bigger road. Where two reach a street, the nearer one wins. Only counts since 2012 are used.
  - **Ranked cells** are those with homes in Haute-Garonne. Rides may use every road in the box.
  - The income check isn't run in France. It never changed a score.
- 2026-12-26: **climbing (check 5) passes.** The 10 m heights are within 0.6% of 5 m ones on four squares of 10 km: the plain of Lauragais (0.0%), the hills of Comminges (+0.3%), the Pyrenees at Luchon (+0.1%) and Val d'Aran, mostly in France on that square, with Spain filled in (+0.6%). The limit is 5%.
- 2026-12-26: **counts hold along their roads.** With half of Haute-Garonne's counts carried along their roads, 742 of the others lie on a street they reach. Typical error 1.12, 96% within a factor of 2, no lean. Some pairs are close together, which flatters this. All the counts together reach 2,621 km of road.
- 2026-12-26: **the photo judgments for check 4 are done, before any layer was opened.** Claude judged 100 random points along public roads in Haute-Garonne from IGN aerial photos: 21% trees, 15% natural land and 25% sealed ground on average within 100 m, and at least half sealed at 14 points. They are one reader's estimates by eye. "Paved" is compared as the average sealed share within 100 m. With only 14 paved points, the 80% mark is easy to pass, so how many of those the layer finds is reported too.
- 2026-12-26: for check 6, "typical error" means the average absolute difference, as in the feasibility table.
- 2026-12-26: **trees fail check 4. Paved land passes.** At the 100 points, Copernicus tree cover averages 8.9% against 21.0% judged from photos: 12.1 points too low, limit 10. The two rise together (correlation 0.89). Sealed ground is 20.9% against 24.5%, and "at least half paved" is right at 94% of points (limit 80%), finding 10 of the 14 paved ones. Nothing was changed after seeing this. Next: judge US points the same way, before opening NLCD there, to learn whether the American layer misses trees too.
- 2026-12-26: **weather passes check 6.** E-OBS_EU 34, 2016 to 2025, moved to each station's height: at the 12 stations in Haute-Garonne with at least 97% of days, the average absolute difference is 0.024 (limit 0.06) and the average difference -0.015 (limit 0.03). Over 73 stations in seven departments it is 0.031 and -0.013, worst 0.12. Without the height adjustment Luchon would get 0.47 instead of 0.68; its station gives 0.63. E-OBS is built from station records, probably including some of these.
- 2026-12-26: **the American tree layer misses as many trees as the French one.** Claude judged 96 random roadside points in California, Oregon, Georgia and Washington the same way, before opening NLCD there. NLCD averages 26.1% trees against 38.1% from photos, 12.0 points too low, next to 12.1 in Haute-Garonne.
  - They don't miss the same trees. Where photos show 10 to 20% trees, NLCD gives 9.8% and Copernicus 2.4%. At 20 to 40% it is 19.6% and 11.1%. So hedges, rows and garden trees count for less in France than in the US, which makes French scenery look slightly worse, not better.
  - NLCD's natural land is also 10.1 points below the photos.
  - The check in France still fails as it was written. Whether to use the layer is for the author to decide.
- 2026-12-26: **natural land narrowly fails check 4 as well.** The layer averages 4.1% against 14.6% from photos, 10.5 points too low, limit 10. NLCD in the US was 10.1 points too low against the same reader. CORINE's own natural areas average 5.2% before cells with sealed ground are taken out. The French part came from IGN, because the order at WEkEO hadn't arrived.
  - **Together, scenery comes out too low in both countries, and more so in France:** 0.14 from the layers against 0.36 from photos in Haute-Garonne, 0.53 against 0.64 in the four states. These are averages over random roadside points, not over good rides.
  - The build stops here until the author decides.
- 2026-12-26: **homes fail check 7 with the cut-off of 50 people within 300 m.** 94.9% of Haute-Garonne's 395 communes with 200 people or more have three possible homes (limit 95%), and 57.1% of the 191 smaller ones (limit 75%).
  - Other cut-offs were measured, none adopted. At least 20 people: 98.0% and 75.4%. At least 10: 98.5% and 84.3%, with 290 cells to score instead of 247. No cut-off: 99.0% and 92.7%.
  - The 50 was Claude's judgment, not the author's. The author decides on a new one.
- 2026-12-26: **the author decided both open questions.** The tree and natural-land layers are used as they are for the pilot, although they fail check 4. They need another look before French scores are compared with American ones. The cut-off for homes on lanes is now 10 people within 300 m, which passes in Haute-Garonne (98.5% and 84.3%), where it was chosen, and in Isère (97.4% and 82.1%), where it wasn't.
- 2026-12-26: **CORINE for the pilot is put together from the French and Spanish mapping agencies,** because WEkEO's server fails on that file. It is the same map. France gives its shapes. Spain's is read from the standard colors of its map service, and 60 of 60 point queries gave the same class. Where both cover a cell the French one is used, and gaps of up to 120 m along the border take the nearest class. Andorra isn't in CORINE, so its 106 streets in the box are closed to rides.
- 2026-12-26: **the pilot is built, and surface passes check 3.** Nothing is missing on any of the 1,084,906 streets (check 8). On 10 km squares held out, 96% of the small country road length called paved is (limit 90%), and all of the paved length is found (limit 60%). In town it is 99%, on bigger country roads 95%. The cut is 0 in all three groups: every untagged road is called paved, because nearly every tagged one is. So about 4% of the length of untagged small roads may be gravel. No official surface was found to test this against.
- 2026-12-26: **some heights along the French border were wrong in the first build, and it was built again.** IGN's server blends its "no data" value into the last cells, so one junction was at -105 m. Cells within 20 m of an empty one are now dropped and filled from Spain or their neighbors, and an impossible height stops the build. 31 of 546,035 roads changed by more than 1 m of climbing. Surface gave the same result on the new build, and nothing is missing. This was found by looking at the lowest junction, not by a planned check.
- 2026-12-26: **the pilot is scored.** All 290 cells with homes in Haute-Garonne were scored in full, pavement only: 8 minutes for the first pass, 1 h 46 min for the second and 35 min for the 57 cells with 5,000 people. No rule or weight was changed.
  - **Check 9 passes:** the best tenth of all cells, 29 of 29, were in the best quarter of the first pass. The rank correlation of the two passes is 0.99, and 95% of cells are within 0.05.
  - **Everywhere:** the best cells are in the Pyrenees, at Saint-Aventin by Luchon (0.94), Izaut-de-l'Hôtel (0.92), Fronsac (0.92) and Portet-d'Aspet (0.92). Outside them, Vaudreuille by the Montagne Noire has 0.88.
  - **Where people live:** Gourdan-Polignan (0.83), Revel (0.80), Saint-Gaudens (0.77) and Couladère (0.77). The ranked cells around Toulouse have 0.53 to 0.61.
  - **Traffic matters most.** At the high traffic level the best cell falls from 0.94 to 0.72, and the rank correlation with the middle level is 0.92. Estimates came out a quarter low in the two held-out departments, so the real scores may be lower.
  - **There is no proof of the ranking yet.** The author has named no places in this department, good or bad, so nothing tests it.
- 2026-12-26: **looking at the pilot's rides.** No ride has gravel on record, but surface is an estimate for 60% of the ride distance drawn in the ranking of everywhere, and 46% where people live. The best ride of all goes over the Col du Portillon into Spain, where no traffic could be checked. The best cell is named after Saint-Aventin, but its typical home is beside Saint-Mamet, next to Luchon.
- 2026-12-26: **the author's view of the pilot.** The places and rides look right to them, and some of the roads look excellent in Google Maps. They don't know the area, so this is an impression made after seeing the result, not a test of it. They chose Liguria as the Italian region, instead of Tuscany.
- 2026-12-26: **typical speed limits for Liguria,** measured by the rule written for it, before the traffic checks were run. In mph, country and town: motorway 68 and 56, trunk 43 and 31, primary, secondary and tertiary 31 and 31, everything smaller 19.
  - Only 17% of secondary and 9% of tertiary country streets have a limit mapped. Italian roads without a sign may allow more than 31 mph (50 km/h), so speeds may be too low on the straighter ones.
  - SP1 is left out of the Imperia check. In 1991 it was a mountain road, and today the number belongs to the old Aurelia highway. That leaves 39 roads.
- 2026-12-26: **check 12 fails: the French traffic settings are too high on small roads around Imperia.** On the 36 counted roads that were found, the typical error is 2.21 (limit 2.0) and the lean 1.86 (limits 0.67 to 1.5). With the 1991 counts raised by half it is 2.00 and 1.24. That was only to be shown, so it doesn't turn the failure into a pass.
  - 27 of the 36 are mostly "secondary" on the map, so most of them get the same 1,125 cars a day in open country. The middle count was about 620. In Imperia OpenStreetMap gives that class to small mountain roads too.
  - Three of the 39 roads weren't found under their number.
- 2026-12-26: **check 11 passes: the French settings hold on Tuscan regional roads.** Typical error 1.40 (limit 2.0) and lean 0.92 (0.67 to 1.5) on the 47 stations found on a road with their number, of 57. All but one are "primary" roads, so this says nothing about small ones.
- 2026-12-26: **what the failure of check 12 means.** Looked at after the result, and nothing was changed.
  - Lowering "secondary" roads in open country to about half removes the lean, but on roads held out the typical error stays at 2.06 to 2.10, whichever growth since 1991 is assumed. So no such correction passes either: the class on the map can't tell these roads apart.
  - It should matter little in open country. There a road feels easy up to 5,000 cars a day at up to 35 mph, and both the estimates and the counts are below that on all 36 roads. In towns and villages the limit is 1,500, so there an estimate that is too high can lower a score.
  - Whether to rank Liguria with the French settings as they are is the author's decision.
- 2026-12-26: **two checks for Liguria pass before the build.**
  - **Homes (check 7):** 98.2% of the 222 communes with 200 people or more have three possible homes near their center (limit 95%), and 91.7% of the 12 smaller ones (limit 75%). 230 cells have enough homes to be scored.
  - **Climbing (check 5):** no open 5 m model of Liguria was found to download. Along the French border TINITALY and IGN overlap, and on 86 km of paved roads there TINITALY gives 32.8 m per km and IGN at 5 m 33.4, a difference of -2.0% (limit 5%). That is one strip in the mountains, so it says less about the coast.
  - 207 of 971,429 junctions have no height. The ones looked at are in the port of Genoa.
- 2026-12-26: **the build waits for CORINE in Italy.** WEkEO fails to deliver it in any format, and the server of ISPRA, which publishes the Italian part, is down.
- 2026-12-27: **the author agreed to go on with Liguria after being asked about the failed check 12.** It is scored and ranked with the French traffic settings unchanged, and the failure stays on record as a known weakness: traffic on small roads around Imperia is probably estimated too high.
- 2026-12-27: **CORINE in Italy comes from a copy on Zenodo** of the official Europe-wide shapes (record 11549846), because WEkEO and ISPRA still can't deliver it. A second copy there, the official 100 m raster (record 13931734), gives the same class as the French agency's shapes in 99.5% of the cells around the Alpes-Maritimes.
  - The code can now read one CORINE file per area. Haute-Garonne's land cover was worked out again and no cell changed in any of its nine blocks.
- 2026-12-27: **the first Ligurian build stopped on a false alarm about missing heights.** The check looked halfway between a street's two ends. On winding streets that point can be far from the road, and behind Nice heights were only fetched near roads. On the streets themselves at most 8 of 140,415 lack a height in the flagged block. In Europe the check now looks halfway along the street. The limit is unchanged, and so is the check for American states.
- 2026-12-27: **Liguria is built, and surface passes check 3 at the limit.** Nothing is missing on any of the 1,183,175 streets (check 8). On squares held out, 90% of the small country road length called paved is (limit 90%), and 94% of the paved length is found (limit 60%). In town it is 98%, on bigger country roads 97%. About 15% of untagged small roads may be gravel, against 4% in Haute-Garonne, so here the cut on small roads is 0.67 instead of 0. No official surface was found to test this against.
  - 210 junctions fall where there are no heights, nearly all in ports, and count as sea level. Only 7 streets touching them aren't at sea level, and none has a false climb.
  - CORINE around Liguria agrees with the French agency's shapes in 98.4% of 30 m cells, and every street has a class.
- 2026-12-27: **Liguria is scored,** all 230 cells in full, pavement only: 2 minutes for the first pass, 28 for the second and 10 for the 61 cells with 5,000 people. No rule or weight was changed.
  - **Check 9 passes:** of the best tenth of all cells, 22 of 23 were in the best quarter of the first pass. Every cell was scored in full anyway, so none was lost. The rank correlation of the two passes is 0.96.
  - Best everywhere: Aurigo, Vasia, Testico and Caravonica at 0.99 to 1.00, on roads above Imperia. Best with 5,000 people: Calice Ligure 0.97, Tribogna 0.95, Castellaro 0.94.
  - The best rides are nearly all on "secondary" roads that get the same 1,125 cars a day from the table. No count backs that up on any of them.
- 2026-12-27: **the climbing of rides is overstated, most of all in Liguria.** On 40 of the best long rides, the climbing used is 39% more than on heights averaged over 300 m along the road. The same test gives 19% in Haute-Garonne, 10% in California, 16% in Oregon and 20% in Washington. The likely cause is the 10 m height map: where a road is cut into a steep slope, being a few meters off looks like climbing. Check 5 didn't show this, because its reference was sampled the same way. The average over 300 m isn't the truth either, and may be somewhat low.
  - The effect on scores is small, since climbing is 15% of a score and at its top for most of these rides. With climbing 50% lower, the best rides of the ranked cells lose under 0.01 on average and 0.05 at most. The rides themselves might change slightly too, which wasn't tested.
  - The rule is unchanged, since a change would move American results. The map page says that the figures are too high.
- 2026-12-29: **three new regions, as the author chose: Piedmont, and the departments west and east of Haute-Garonne.** West is Hautes-Pyrénées and Gers, east is Ariège, Aude and Tarn, each side scored as one region. The author is most interested in Turin. Written before any new traffic estimate was compared with anything and before anything there was scored. Scoring rules, weights and the ride search are unchanged.
  - **France, east and west:** everything as in Haute-Garonne: speeds, traffic settings, homes, land and weather. Rides may cross into Spain. Counts used on their own roads now also come from Hautes-Pyrénées (46 places since 2021), Aude (points and sections) and Pyrénées-Atlantiques. None was found for Gers, Ariège and Tarn.
  - **Check 14, the same traffic settings in Hautes-Pyrénées and in Aude:** the marks of check 2, typical error at most 2.0 and lean between 0.67 and 1.5, on all counted roads of each department since 2012. Minor roads are reported separately.
  - **Piedmont:** as in Liguria, with typical speed limits measured in Piedmont itself by the same rule. Rides may cross into France, Switzerland, Liguria, Lombardy, Emilia-Romagna and the Aosta Valley. Swiss heights come from swissALTI3D, 2 m bare ground, averaged to 10 m.
  - **Traffic in Piedmont comes from the region itself where it can.** "Dati SVR 2023" (CC BY 4.0) gives cars a day on 110,000 stretches of road. It is a traffic model corrected by the region's sensors, not a set of counts, and is most reliable near a sensor. It is used directly on the roads it covers, as the American HPMS figures are, which also include estimates. Other roads keep the French settings.
  - **Check 13, the French settings against SVR in Piedmont.** One comparison for each stretch, on roads of the same class as before. Marks: typical error at most 2.0 and lean between 0.67 and 1.5 on minor roads. It says how far to trust the roads that SVR leaves out, and Liguria. It is agreement between two models, so passing isn't proof.
  - **Surface in Piedmont:** the region's road map says "paved" or "not paved" for 525,000 stretches. It is used for roads without a tag in OpenStreetMap only if, by length, it agrees with the tags on at least 90% of roads that have both, and at least 90% of the small country roads it calls paved are tagged so. Otherwise it is left out and the estimate is used, as elsewhere. It doesn't tell gravel from dirt; "not paved" counts as gravel.
  - Checks 3, 5, 7, 8 and 9 apply as they are. Check 5 can only compare where a finer model exists: along the French and Swiss borders.
  - A failed check 13 or 14 is recorded and shown on the page. It doesn't stop the ranking this time, because the regions' own figures are used where they exist.
  - The loops shown follow the rule of 2026-12-28.
- 2026-12-29: **check 14 passes: the traffic settings hold in both new French departments with counts,** unchanged. Limits: typical error 2.0, lean 0.67 to 1.5.
  - **Aude, 1,129 sites: typical error 1.53, lean 1.00.** On its 505 minor-road sites 1.68 (90% range 1.59 to 1.77) and 0.99, better than in Haute-Garonne, where the settings were fitted.
  - **Hautes-Pyrénées, 48 sites: 1.63 and 0.87.** Only one is on a minor road, so this says little about small roads there.
- 2026-12-29: **the region's surface map is left out in Piedmont.** It misses its mark: on small country roads that have both, 89.4% of the length it calls paved is tagged paved (limit 90%), and it finds only 8% of the length tagged unpaved. It seems to call roads paved by default. The estimate is used, as elsewhere.
- 2026-12-29: **typical speed limits for Piedmont,** by the rule, before the traffic check was run. In mph, country and town: motorway 81 and 56, trunk 56 and 43, primary and secondary 43 and 31, tertiary 31 and 31, unclassified 25 and 31, everything smaller 31. The last is the residential figure in town, since one number serves both. Open roads at the national limit of 90 km/h tend to go untagged, so speeds may be too low there.
  - 95% of Piedmont's road length was found on the region's map. It gives cars for 90% of the length of primary roads, 87% of secondary, 64% of tertiary and 6% or less of smaller ones.
- 2026-12-29: **check 13 fails in Piedmont on spread, not on lean.** Against the region's traffic model, the French settings have a typical error of 2.46 on 38,614 minor stretches (limit 2.0) and a lean of 1.05 (0.67 to 1.5). On bigger roads it is 1.93 and 1.30.
  - By class in the country: primary 1.64 and 0.96, secondary 2.07 and 1.17, tertiary 2.15 and 1.12. Residential streets in town come out at a third of the model's figure, but it only covers the busier ones.
  - Two models are compared here, so both add to the spread. Nothing is fitted to it. As written beforehand, the region's figures are used where they exist, and the French settings elsewhere.
- 2026-12-29: **homes: check 7 passes in Piedmont and fails in both new French areas.** Communes with 200 people or more that have three possible homes near their center: Piedmont 99.6%, Hautes-Pyrénées and Gers 92.6%, Ariège, Aude and Tarn 91.0% (limit 95%). Smaller ones: 94.8%, 81.6% and 72.4% (limit 75%).
  - Villages there are often mapped with few residential streets, so some have no homes to score, and their cells may be missing from the map. That leaves places out, but doesn't change the scores of the rest. The rule isn't changed.
  - Cells to score: Piedmont 880, west 390, east 633.
- 2026-12-29: **Piedmont and both new French areas are built and scored.** Pavement only, as in the rest of Europe.
  - **Missing data (check 8) passes:** nothing is missing on any street. Two sources needed care: TINITALY cuts its answers at the edge of its map, and Spain's height server sometimes stops halfway, so incomplete answers are now refused and asked for again.
  - **Surface (check 3) passes, in Piedmont at the limit.** Of the small country road length called paved, 90% is in Piedmont, 96% in the west and 95% in the east (limit 90%). Rounded to a whole percent, all of the paved length is found in each (limit 60%).
  - **Climbing (check 5) passes where it can be compared.** Against 5 m heights: +0.6% to +1.0% on three squares in the west, +0.4% to +3.1% on three in the east, and +0.6% on 273 km of roads along Piedmont's French border (limit 5%). One northern strip there, 39 km, is 16.7% too high. The rest of Piedmont, and its Swiss border, weren't compared this way.
  - **The first pass doesn't lose good places (check 9).** Of the best 15 of 150 random cells, all were within the 450 cells scored in full, in all three.
  - **Climbing of rides is overstated** here too, on 40 of the best long rides each: 17% in Piedmont, 17% in the west, 11% in the east. The page says so.
  - **Where people live:** Piedmont ranks 42 cells, best Borgofranco d'Ivrea, Villanova Mondovì, Castellamonte and Cervasca (all 0.92). The west ranks 3, best Pouzac (0.84). The east ranks 9, best Ferrières-sur-Ariège and Aussillon (0.88).
  - **Everywhere:** Alto (0.98), Ourde (0.91) and Vignevieille (0.96).
  - **Turin:** 0.57 in the center, lower to the south and west, 0.71 to 0.82 in the hills across the Po, and 0.88 to 0.92 at the foot of the Alps. Lanzo Torinese, Almese and Caprie are 5th to 7th among Piedmont's places with 5,000 people or more.
  - Haute-Garonne and Liguria now list loops first too. Their scores are unchanged.
- 2026-12-30: **on to the Atlantic, as the author chose: Pyrénées-Atlantiques and Landes, scored as one area,** with Bayonne and Biarritz. Written before anything there was scored. Everything is as in the other French areas, and rides may cross into Spain. Counts come from Pyrénées-Atlantiques and Hautes-Pyrénées. The first of these already served as a test of the traffic settings (check 2).
  - **Check 15, the traffic settings on Anglet's own counts.** The town, between Bayonne and Biarritz, publishes counts of its streets. Marks as in check 2: typical error at most 2.0 and lean between 0.67 and 1.5, on streets counted since 2012, small ones reported separately. Written before the numbers were opened. The counts are only a check and aren't used in the scores. A failure is shown on the page and doesn't stop the ranking.
  - Checks 3, 5, 7, 8 and 9 apply as they are.
  - **Should the French maps become one, called the Pyrenees?** The author asked whether that makes sense or is too diluted. The four areas share one grid, one set of rules and one set of traffic settings, so their scores can be compared and joined without scoring again. Two ways are compared, each with the usual rule of the best quarter, up to 300:
    1. every cell of the ten departments;
    2. only the cells in the official Pyrenees massif, if an open list of its communes is found.
  - A joined map is **too diluted** if more than half of the cells it ranks come from one of today's four areas, or if any of the four has no place left in the ranking where people live. The author decides; this only says what would be lost.
- 2026-12-30: **check 15 can't be done.** Anglet's open data site no longer exists at its published address, and no copy of the counts was found. So small streets around Bayonne and Biarritz have no check of their own.
- 2026-12-30: **the traffic settings on the counts used for the Atlantic area.** Pyrénées-Atlantiques, 270 sites: typical error 1.52, lean 0.79. Its 41 minor ones: 1.44 and 0.77. Both are within the marks of check 2, and estimates are about 20% lower than the counts. None was found for Landes.
- 2026-12-30: the official list of massif communes was found (DREAL Occitanie, 2016). It has 1,183 in the Pyrenees, in six departments: Pyrénées-Atlantiques, Hautes-Pyrénées, Haute-Garonne, Ariège, Aude and Pyrénées-Orientales. The last hasn't been scored.
- 2026-12-30: **Pyrénées-Orientales too, so the Pyrenees run from coast to coast, and three maps: west, center and east.** The author asked for a compromise between one map and many. Written before Pyrénées-Orientales or the Atlantic area was scored.
  - Pyrénées-Orientales is scored like the other French areas. No counts were found for it, so the only ones used are Aude's near the border. Checks 3, 5, 7, 8 and 9 apply.
  - The proposed maps are **west** (Pyrénées-Atlantiques, Landes), **center** (Hautes-Pyrénées, Gers, Haute-Garonne) and **east** (Ariège, Aude, Tarn, Pyrénées-Orientales). They join finished areas, so nothing is scored again. A cell that two areas share keeps the higher of its two scores, and each map ranks its best quarter, up to 300.
  - The test of dilution above applies to each: no scored area may supply more than half of a map's cells unless it also has more than half of the cells there are, and none may drop out of the ranking where people live. Moving Ariège to the center is tried too, since the mountains, not the department's neighbors, may be what matters. The author decides.
- 2026-12-30: **Pyrénées-Atlantiques with Landes, and Pyrénées-Orientales, are built and scored.** Pavement only, 543 and 142 cells. No rule or weight was changed.
  - **Missing data (check 8) passes** in both. The first build of Pyrénées-Orientales stopped because the CORINE raster ended too far north in Catalonia. It was extended from the same official shapes, and the five affected blocks were done again.
  - **Surface (check 3) passes.** Of the small country road length called paved, 96% is on the Atlantic side and 93% in Pyrénées-Orientales (limit 90%). Rounded to a whole percent, all of the paved length is found (limit 60%).
  - **Climbing (check 5) passes** on five squares each: 0.0% to +1.5% on the Atlantic side, +0.5% to +1.6% in Pyrénées-Orientales, against 5 m heights (limit 5%).
  - **Homes (check 7) fail,** except in the smallest Atlantic communes. With 200 people or more: 91.4% on the Atlantic side, 85.3% in Pyrénées-Orientales (limit 95%). Smaller ones: 84.9% and 60.5% (limit 75%). So some villages are missing from the map, most of all in Pyrénées-Orientales.
  - **The first pass doesn't lose good places (check 9).** On the Atlantic side, the best 15 of 150 random cells were all within the 450 cells scored in full. Pyrénées-Orientales was scored in full everywhere, so nothing could be lost.
  - **Climbing of rides is overstated** by 15% and 11%, on 40 and 36 long rides.
  - **Traffic settings on the counts used for Pyrénées-Orientales:** 1,151 sites, nearly all in Aude. Minor roads: typical error 1.65, lean 0.94. This says nothing direct about Pyrénées-Orientales itself.
  - Best where people live: Jurançon (0.80), Biscarrosse (0.79) and Nay (0.78) on the Atlantic side; Céret (0.95), Ille-sur-Têt (0.94) and Catllar (0.92) in Pyrénées-Orientales. Everywhere: Lées-Athas (0.92) and Caixas (0.99).
  - Known weakness: rideable days don't count wind, and the plain around Perpignan and Aude are known for it. The page says so.
- 2026-12-30: **three Pyrenees maps: west, center and east.** One map for all ten departments is too diluted by the rule: Ariège, Aude and Tarn supplied 83% of its 300 places before the two coastal areas were added, and with them Gers has no place left, and Landes none outside the list where people live.
  - **West passes.** It is a single scored area. By department, Pyrénées-Atlantiques has 82% of the 136 places everywhere (52% of the cells) and 60% of the 10 where people live.
  - **East passes.** Everywhere, 193 places: Aude 40%, Pyrénées-Orientales 31%, Ariège 19%, Tarn 10%. Where people live, 16 places: Pyrénées-Orientales 50%, Aude 12%, Ariège 19% and Tarn 19%.
  - **Center narrowly misses.** Where people live, Hautes-Pyrénées and Gers have 9 of 17 places with 18% of the cells. Everywhere it is balanced within a few places: Hautes-Pyrénées 52%, Haute-Garonne 42%, Gers 6%.
  - Ariège stays in the east. In the center it would take 48% of the places everywhere and leave Gers 1%.
  - The maps replace the separate French ones on the page.
- 2026-12-30: **the author keeps the three Pyrenees maps, and asks for wind.** Written before any wind record or grid was opened. It is tried in the Pyrenees first. American scores stay as they are: gridMET's daily wind was looked at on 2026-12-24 and not trusted.
  - **The rule:** a good day must also have an average wind under 6 m/s (22 km/h) at 10 m above the ground, over the 24 hours. Afternoons are usually windier than the daily average, so this is meant to stand for a fresh breeze (8 m/s, Beaufort 5) while riding. No study was found that sets this number; it is a judgment. 5 and 7 m/s are reported beside it. Everything else in the weather score stays the same, and so does its weight.
  - **Source:** E-OBS daily average wind, on the same grid and for the same years as its rain and temperatures.
  - **Check 16, the grid against Météo-France's stations** in the nine departments, 2016 to 2025, at stations with at least 90% of days. It passes if the share of windy days is within 5 points on average and typically (median error), and if stations where at least 15% of days are windy come out with at least two thirds of their windy days, together.
  - **If it fails,** the share of windy days is estimated from the stations themselves, each left out in turn as the test, with the same marks. If that fails too, wind isn't added to the scores, and the maps only say so in words.
  - Hills and valleys change wind over short distances, and trees shelter roads. Neither is in a 10 km grid, so even a pass only holds for open ground.
  - The search doesn't need to run again. Weather is one number per home, so it changes how rides from different homes compare, not which ride is best from one home. Scores are recomputed from the saved rides.
- 2026-12-30: **check 16 fails for the wind grid, and for the fallback.** At 76 stations, the grid's share of windy days is 3.6 points too low on average and typically 0.8 off (limit 5), but the 16 windiest keep only 53% of their windy days (needed: two thirds). From the five nearest stations it is -0.9, 5.2 and 42%. By the rule, wind isn't added to the scores.
  - The worst misses are capes, summits and passes (Cap Béar, Pic du Midi, Iraty, Socoa). Keeping only the 65 stations within 3 km of a scored cell, a filter thought of afterwards, still gives 60%, a failure.
  - **Looked at afterwards, so not a pass:** the weather score at 71 stations, counting each station's own wind, against E-OBS. Without wind it is 0.065 too high on average, 0.089 off on average. With E-OBS wind, 0.007 and 0.049. At the 31 stations with 5% windy days or more, the typical error falls from 0.122 to 0.033; at the 40 calmer ones it hardly changes (0.022 and 0.024). It is closer by more than 0.005 at 29 stations and farther at 10. These stations probably feed E-OBS, so the true error is larger.
  - **What it would change, at 6 m/s:** only the east, much. There 14 of 16 places where people live stay ranked, and 172 of 193 everywhere. Mosset (0.97) would lead instead of Caixas (0.99 to 0.95). Three of 136 places everywhere change in the west, and none in the center, Liguria or Piedmont. No station was checked in Italy. With 5 or 7 m/s the picture is the same: 155 or 183 of the east's 193 stay.
  - Whether to use the grid all the same is up to the author.
- 2026-12-30: **are scores comparable between Liguria and the Pyrenees?** The formula and its scale are the same, so no adjustment is made. In the best quarter where people live, Liguria's 0.91 against the east's 0.86 comes from scenery (0.81, 0.70) and weather (0.90, 0.82); quiet riding is the same (0.96). Correcting each area's overstated climbing moves these averages by 0.02 at most. Low and high traffic move them more: 0.94 and 0.78 in Liguria, 0.90 and 0.73 in the east.
- 2026-12-30: **the author takes the wind grid all the same, with no half credit for windy days:** "wind is no fun at all". They were told that it fails check 16, that it mostly misses wind and seldom invents it, and how much it changes. So in every European region, now and from here on, a good day must also have an average wind under 6 m/s in E-OBS. American scores leave wind out, so weather can't be compared across the ocean.
  - Lézignan-Corbières, the windiest inland station, is windy on 37 to 50% of days in each of the ten years, and on 50% in July, so it isn't only a winter matter. At Perpignan and Vivès, June and August to October are calmer.
  - A place's own weather score depends a lot on the limit: from Lézignan's records it is 0.51 at 7 m/s, 0.37 at 6 and 0.19 at 5. The order of places hardly does.
  - The seven European areas are scored again from their saved rides. Weather is the same for all rides from one home, so the rides don't change. With the old weather, this step gives the old scores back exactly.
- 2026-12-30: **next, as the author chose: Bordeaux, Rennes, Lyon and Strasbourg.** The areas proposed to them: Gironde; Ille-et-Vilaine; Rhône, Ain and Isère; Bas-Rhin and Haut-Rhin. Bordeaux comes first. Written before any count there was opened and before anything was scored.
  - **Gironde** is scored like the other French areas, on the same grid, with wind. Its box reaches at least 45 km past the department. Checks 3, 5, 7, 8 and 9 apply.
  - **Check 17, the traffic settings on Bordeaux Métropole's counts** (2019 and later, Licence Ouverte), with the marks of check 2: typical error at most 2.0 and lean between 0.67 and 1.5. They are working-day averages, so the average day is taken as 0.93 of them, a rough usual figure that wasn't measured here. Streets smaller than secondary are reported separately. A failure is shown on the page and doesn't stop the ranking.
  - The counts are then used on their own streets, as elsewhere, if a sensor's street can be told reliably.
  - **Wind at Météo-France's stations in Gironde** is compared with E-OBS as in check 16 and reported. It decides nothing, since the author has chosen to use the grid.
- 2026-12-30: **check 17 passes: the traffic settings on Bordeaux's sensors.** 354 of 381 sensors were matched to a street within 40 m whose name shares a word with the sensor's label. Typical error 1.87 (limit 2.0), lean 0.95 (0.67 to 1.5).
  - Streets smaller than secondary, 101 sensors: 2.27 and 0.61, outside the marks. Residential streets are the worst, at a fifth of the count. Sensors are probably put on the busier small streets, so this may say more about them than about small streets in general.
  - Each sensor counts one direction, so its figure is doubled, as every count here is stored for both directions. The first run didn't double it on one-way streets, which was a mistake against that convention. It gave 1.80 for the lean of bigger roads instead of 1.14.
  - The 2023 to 2025 files are the ones that can still be fetched. The counts are used on their own streets, up to the next big junction.
- 2026-12-30: **all seven European areas are scored again with wind,** and their maps are made again. The step was checked by searching two windy cells of the east in full: no home differs by more than 0.01. Only 14 more cells had to be searched, because wind brought them into the best 450.
  - **East:** where people live, Céret (0.95), Catllar and Ille-sur-Têt (0.91); 14 of 16 places stay. Everywhere, Mosset and Conat (0.97), then Taillet and Tarerach (0.96); Caixas goes from 0.99 to 0.95, and 172 of 193 places stay. Pyrénées-Orientales now has 6 of the 16 and 53 of the 193, and the other three departments the rest, with 56% of the cells where people live. The map still passes the test of dilution.
  - Center, Liguria and Piedmont keep all their places, and the west all but 3 of 136.
- 2026-12-30: **Gironde before scoring.** Homes (check 7) fail narrowly for communes of 200 people or more (93.5%, limit 95%) and pass for smaller ones (88.1%, limit 75%). Climbing (check 5) is -0.8% to +0.6% off on three squares (limit 5%). In the flat Médoc it is +6.9%, which is 0.06 m per km.
- 2026-12-30: **Rennes: Ille-et-Vilaine is scored like Gironde,** with wind and a box at least 45 km past the department. Checks 3, 5, 7, 8 and 9 apply. Written before any count's figure was opened.
  - **Check 18, the traffic settings on Rennes Métropole's counts** (ODbL), with the marks of check 2, and minor roads on their own as in check 2. These counts include short campaigns on ordinary streets, so they test small roads better than Bordeaux's sensors.
  - Used: the latest yearly average since 2012 at each station, from at least 0.7 weeks of counting. Both directions together where given, otherwise the two directions added, or twice a single one.
  - Counts carry no road name. Each goes to the nearest street within 15 m that cars may use. It is left out if a street with another name is less than 10 m farther.
  - A failure is shown on the page and doesn't stop the ranking. The counts are used on their own streets, up to the next big junction.
- 2026-12-30: **check 18 passes in Rennes, with little room on small roads.** 1,380 of 1,535 stations have a clear street. On 911 minor-road sites the typical error is 1.98 (90% range 1.89 to 2.05, limit 2.0) and the lean 0.90 (0.67 to 1.5). On 469 bigger roads: 1.54 and 1.05. This is the largest test of small roads so far outside the south, and the settings weren't fitted to it. They were fitted in Haute-Garonne.
  - Unclassified country lanes come out about 60% too high (1.59, 110 sites) and residential streets in town 14% too low (0.86, 256 sites).
- 2026-12-30: one tree-cover square for Rennes (E34N29) describes the same map projection in other words, and the tool that joins squares refused it. Its label was replaced by its neighbor's. Projection, corners, resolution and pixels are the same.
- 2026-12-30: one tree-cover square for Rennes (E34N29) describes the usual map projection in other words, and rasterio's merge refused it. The squares are now put together directly, since they share one grid. On three trial areas the result is identical, pixel for pixel.
- 2026-12-30: **Rennes is dropped,** as the author asked after its build failed twice, on a land file and then on counts on streets without a name. Nothing there was scored. The roads, measurements and check 18 stay on record.
- 2026-12-30: **Lyon: Rhône, Ain and Isère are scored as one area,** like the other French ones, with wind and a box at least 45 km past the three departments. Written before anything there was scored. Rides may cross into Switzerland, where heights come from swissALTI3D as for Piedmont. Checks 3, 5, 7, 8 and 9 apply.
  - Counts come from Isère, whose 247 minor-road sites passed check 2 with a typical error of 1.75 and a lean of 0.74. None was found for Ain or the Rhône department. Greater Lyon's open counts are nearly all of bicycles and people on foot, so they aren't used.
  - So traffic in the city of Lyon has no check of its own.
- 2026-12-30: **Gironde is scored,** with wind. Pavement only, 367 cells built, 366 on the map. No rule or weight was changed.
  - **Surface (check 3) passes:** of the small country road length called paved, 97% is (limit 90%). **Missing data (check 8) passes. The first pass doesn't lose good places (check 9):** the best 15 of 150 random cells were all within the best 220, and nearly every cell was scored in full anyway.
  - Best where people live: Saint-Seurin-sur-l'Isle (0.76), Langon (0.75), La Sauve and Saint-Caprais-de-Bordeaux (0.73), Arcachon (0.72). Everywhere: Carcans and Lacanau (0.85), Porchères (0.82), Birac (0.81).
  - **The climbing of 40 long rides is overstated by 27%** (11.3 m per km against 8.9 on a 300 m average). In the coastal pines it is 7.2 against 4.5, with a biggest climb of about 30 m. That climbing is small dunes, so part of the difference is real. Scored with the 300 m average, a typical coastal ride would lose 9% and an inland one 3%. Leaving out only rises under 5 m, they would lose 3% and 1%.
- 2026-12-31: **Rhône, Ain and Isère are scored,** with wind. Pavement only, 750 cells. No rule or weight was changed, and every check that applies passes.
  - **Surface (check 3):** of the small country road length called paved, 95% is (limit 90%). **Climbing (check 5):** +0.3% to +0.9% on five squares, against 5 m heights (limit 5%). **Homes (check 7):** 98.2% of communes with 200 people or more (limit 95%) and 90.5% of smaller ones (limit 75%). **Missing data (check 8)** passes. **First pass (check 9):** the best 15 of 150 random cells were all within the best 220 of the first pass.
  - The climbing of 40 long rides is overstated by 10% against a 300 m average.
  - Best where people live: Saint-Sauveur and Chatte (0.87), Vinay (0.86), Tullins (0.85), Sassenage (0.83), Saint-Étienne-de-Saint-Geoirs (0.82). Nearest Lyon: Pollionnay (0.80). Everywhere: Rovon (0.90), Villard-Reculas (0.89), Valbonnais (0.88).
  - Not checked: traffic in Ain, Rhône and the city of Lyon, and winter closures of mountain roads.
- 2026-12-31: **Strasbourg: Bas-Rhin and Haut-Rhin are scored as one area,** with wind and a box at least 45 km past the two departments. Written before any count there was opened. Homes are only in Alsace. Rides may cross into Germany and Switzerland, with bare-ground heights from those countries' own surveys. Checks 3, 5, 7, 8 and 9 apply.
  - **Check 19, traffic in Alsace.** The French settings as they are, against the open counts of the Grand Est region, latest year since 2012 at each site, with 2020 left out because of the pandemic. On minor roads the typical error is at most 2.0 and the lean between 0.67 and 1.5. With fewer than 30 minor sites it is reported and neither passes nor fails. Bigger roads are reported too.
- 2026-12-31: **check 19 passes in Alsace, better than anywhere else so far.** 1,861 of 2,530 sites have a clear road. On 778 minor-road sites in 86 squares of 10 km the typical error is 1.62 (90% range 1.56 to 1.67, limit 2.0) and the lean 0.92 (0.67 to 1.5). On 1,083 bigger roads: 1.44 and 0.97. The settings weren't fitted to Alsace.
- 2026-12-31: **IGN also has heights in Germany, but coarse ones,** and the build would have used them unnoticed, since it only asked a neighbor where IGN had none. On 1 square km near Freiburg they were 4.9 m too low in the middle and showed less than half of the slope. Each German state's own bare-ground model is now used on its side (Baden-Württemberg and Rhineland-Palatinate, dl-de/by-2-0), and swissALTI3D in Switzerland. On the same square, the new heights are within 0.5 m on 90% of points.
  - **Rhône, Ain and Isère was built before this.** Near Geneva and St-Cergue IGN's slopes are 8% to 14% gentler than the Swiss ones, so the climbing of its rides into Switzerland is somewhat too low. Homes and nearly all rides are in France, so it isn't built again.
  - Rides from Alsace don't enter Saarland, whose heights have no simple download. It touches only the far northwest.
- 2026-12-31: **the Pyrenees areas have the same flaw in a strip along the Spanish border.** At three places there (Roncesvalles, Vielha, La Jonquera) IGN's coarse heights show 47% to 86% of the slope in Spain's own model. Farther south IGN has none and Spain's were used. Little rides there: 0% to 0.9% of the length of the ranked rides in each area is in Spain, and for 5 of 533 ranked cells the best rides average more than a tenth there. Their climbing is somewhat too low, so those few scores may be too. Nothing was built again. A new build of these areas still needs Spain's heights put first.
- 2026-12-31: **a small strip of Germany was first left with IGN's coarse heights, or none.** The build assumed nothing German lies west of 7.3° E, but Rhineland-Palatinate does, about 80 km from Strasbourg. The build's own check for missing heights stopped it. 974 streets on 54 squares of 1 km now have the German survey's heights, and the two blocks they are in were measured again. Nothing had been scored yet.
- 2026-12-31: **Bas-Rhin and Haut-Rhin are scored,** with wind. Pavement only, 373 cells. No rule or weight was changed, and every check that applies passes.
  - **Surface (check 3):** of the small country road length called paved, 98% is (limit 90%). **Climbing (check 5):** +0.4% to +1.2% on five squares in Alsace against 5 m heights, and +2.5% (Kaiserstuhl) and -2.1% (Black Forest) on two in Germany against Baden-Württemberg's 1 m model averaged to 5 m (limit 5%). **Homes (check 7):** 95.2% of communes with 200 people or more (limit 95%, so with little room) and 94.9% of smaller ones (limit 75%). **Missing data (check 8)** passes. **First pass (check 9):** the best 15 of 150 random cells were all within the best 220 of the first pass.
  - The climbing of 40 long rides is overstated by 8% against a 300 m average.
  - Best where people live: Bitschwiller-lès-Thann (0.82), Rouffach (0.81), Châtenois, Mittelbergheim and Sainte-Croix-aux-Mines (0.79). Everywhere: Gueberschwihr (0.85), Soultzmatt, Riquewihr and Romanswiller (0.83). The city of Strasbourg isn't ranked (0.45 in the first pass): it is flat, and rides from it have less scenery.
  - Weather is the weak part, at about 0.33 where the ranked places near Lyon have 0.50. It is rain and cold winters, not wind: without the wind rule Strasbourg would go from 0.36 to 0.42, and Colmar and Thann not at all.
  - Not checked: traffic in Germany and Switzerland.
- 2026-12-31: **Bologna: the provinces of Bologna and Modena are scored as one area,** as the author asked ("Bologna and surroundings"; the choice of the two provinces is mine). With wind, and a box at least 45 km past them. Written before any count there was opened and before anything was scored. Scoring rules, weights and the ride search are unchanged.
  - Rules as in Liguria and Piedmont, on the UTM 32 grid. Typical speed limits are measured in the two provinces by the same rule as in Piedmont, before the traffic check. Rides may cross into Tuscany, Lombardy, Veneto and the other provinces of Emilia-Romagna. Heights come from TINITALY everywhere. Checks 3, 7, 8 and 9 apply. Check 5 only if a finer open height model can be found.
  - **Check 20, the French traffic settings around Bologna.** They failed on small roads in Liguria and on spread in Piedmont. Two sources, reported separately: the region's own counting stations (average daily traffic), mostly on state and provincial roads, and the city of Bologna's road sensors (CC BY 4.0), latest full year, 2020 and 2021 left out because of the pandemic. Each sensor's figure is doubled if it counts one direction of a two-way street, as every count here is for both directions. Marks as in check 2, on minor roads: typical error at most 2.0 and lean between 0.67 and 1.5. With fewer than 30 minor sites it is reported and neither passes nor fails.
  - A failure is shown on the page and doesn't stop the ranking. Counts are used on their own streets if a sensor's street can be told reliably.
  - If open wind records exist for stations there, the share of windy days is compared with E-OBS and reported. It decides nothing.
- 2026-12-31: **typical speed limits for Bologna and Modena,** by the rule, before the traffic check was run. In mph, country and town: motorway 81 and 56, trunk 43 and 43, primary 43 and 31, secondary, tertiary and unclassified 31 and 31, everything smaller 19. The last is the residential figure in town, where Bologna is mostly a 30 km/h city.
  - How check 20's counts are placed, also settled before any figure was opened. The region's stations: the nearest road within 30 m with the same number, average of 2025 over at least 300 valid days. The city's sensors: the nearest street within 40 m with the same name, average over the days of 2025 on which the sensor worked at least 95% of the time, at least 300 of them. Sensors side by side on the same stretch and direction are lanes and are added up. 124 of 137 stations and 511 of 537 sensors have a street.
- 2026-12-31: **check 20 fails around Bologna, on small streets in the city.** On 256 minor-road sites the typical error is 2.17 (90% range 1.98 to 2.36, limit 2.0) and the lean 0.59 (0.67 to 1.5). 252 of them are the city of Bologna's own sensors (2.19 and 0.58), in 8 squares of 10 km. As in Bordeaux, sensors are probably put on the busier small streets, so this may say more about them than about small streets in general.
  - **The region's stations: 1.35 and 0.96 at 124 places,** the smallest error at any source so far. Primary roads in the country 1.29 and 0.93, secondary 1.43 and 1.11. Only 4 are on minor roads (1.45 and 0.79), so small country roads, where most riding is, are hardly checked here.
  - The first run read "12.020" cars as 12, because these files write thousands with a dot. Only the region's stations were affected, and nothing else was changed after it.
  - The settings aren't changed. The counts are used on their own roads.
- 2026-12-31: **roads over lagoons get the nearest height, if it is below 5 m.** TINITALY leaves the water of the Po delta and the lagoon of Venice empty, and with it 315 streets, mostly causeways and paths along them. All are more than 45 km from the two provinces. The build's check for missing heights stopped it. A gap whose nearest height is 5 m or more is still left empty and still stops the build.
- 2026-12-31: **Bologna and Modena are scored,** with wind. Pavement only, 285 cells. No rule or weight was changed. Every check that applies passes except check 20 (above).
  - **Surface (check 3):** of the small country road length called paved, 90% is, right at the limit (90%), and 86% of the paved length is found (limit 60%). **Homes (check 7):** all 102 communes have three possible homes. **Missing data (check 8)** passes. **First pass (check 9):** all 285 cells were scored in full, so nothing could be missed. The two passes agree (rank correlation 0.99).
  - **The climbing of 40 long rides is overstated by 34%** (35 m per km against 26 on a 300 m average), more than anywhere but Liguria. The heights are TINITALY's there too. In the mountains it hardly matters for the scores, since both figures are far above the 12 m per km that already counts in full. The climbing shown for each ride is too high.
  - Best where people live: Vergato (0.87), Sasso Marconi (0.84), Casalecchio di Reno (0.84), Pavullo nel Frignano (0.83) and Pianoro (0.82). Everywhere: the hills south of Bologna, around Vergato, Castel di Casio, Marzabotto (0.92 to 0.93) and Monzuno. The center of Bologna has 0.66 and isn't ranked, and Modena 0.39.
  - Not checked: climbing against a finer height model (check 5), wind against stations, and traffic on small country roads.
- 2026-12-31: **two new areas: the Loire valley and Girona,** as the author asked ("Angers, Loire valley, and whatever region covers Girona Spain"). Written before any count there was opened and before anything was scored. Scoring rules, weights and the ride search are unchanged. With wind, pavement only.
  - **The Loire valley is four departments scored as one area:** Maine-et-Loire (Angers), Indre-et-Loire (Tours), Loir-et-Cher (Blois) and Loiret (Orléans). The choice is mine: they hold the valley from Angers to Sully-sur-Loire. The box reaches at least 45 km past them. Everything else is as in the other French areas.
  - **Girona is the province of Girona,** in Catalonia. Homes are only there, and rides may cross into France and the provinces of Barcelona and Lleida. It uses the French grid and French rules, as the Pyrenees areas next to it do. Typical speed limits are measured in the province by the same rule as in Piedmont, before the traffic check.
  - **Spain's own heights are used first on Spanish ground,** because IGN's are coarse there and flatten the hills. This is the correction the log asked for under the Pyrenees areas. It applies to new builds only.
  - **Traffic checks.** If open counts are found, the French settings are checked against them with the marks of check 2 on minor roads: typical error at most 2.0 and lean between 0.67 and 1.5. With fewer than 30 minor sites it is reported and neither passes nor fails. The latest count since 2012 is used at each place, without 2020 and 2021 where the year is known. A failure is shown on the page and doesn't stop the ranking.
  - Checks 3, 5, 7, 8 and 9 apply to both.
- 2026-12-31: **Rennes is taken up again,** as the author asked. Its two failures were mistakes in this code, not in the data: joining land files that describe one grid in different words, and counts on streets without a name. Both were corrected before Lyon was built, and the step that failed now runs on Rennes: 706 km of streets get a count. The rules are those already written for Ille-et-Vilaine, unchanged.
- 2026-12-31: **counts for the Loire valley and Girona, and how each is placed.** Settled from the layout of the files, before any figure was opened. Every source is reported separately.
  - **Maine-et-Loire** (Licence Ouverte): 1,885 sections of departmental road, each with a range of cars a day, such as "4 000 à 5 000". The middle of the range is used, and 250 for "under 500". Each goes to the nearest road within 30 m of its middle with the same number. Because these are ranges, errors on the quietest roads are only rough.
  - **Angers Loire Métropole** (ODbL): 1,494 stretches of street, counted for a week at a time. Average of working days times 0.93, as in Bordeaux. Only weeks since 2012, without 2020 and 2021. The middle of the stretch goes to the nearest street by the rule for Rennes. One-way streets are doubled, as everywhere here.
  - **Loiret** (Licence Ouverte): the 2025, 2023 and 2022 files, only places marked as counted, latest count of each, placed like Maine-et-Loire's. No open counts were found for Indre-et-Loire or Loir-et-Cher.
  - **Catalonia** (the government's stations on its own roads, 2017 to 2022): the year the count was really made decides, without 2020 and 2021. Placed by road number within 30 m. All stations in the box count for the check, not only those in Girona.
  - In both areas the counts are used on their own roads, as elsewhere.
- 2026-12-31: **typical speed limits for Girona,** by the rule, before the traffic check was run. In mph, country and town: motorway 62 and 62, trunk 56 and 37, primary 56 and 31, secondary 50 and 25, tertiary 37 and 25, unclassified and everything smaller 19 and 19. Most primary and secondary roads have a mapped limit of their own (87% to 91% in the country), so these fill few gaps there.
- 2026-12-31: **the French traffic settings pass their check in Catalonia.** On 118 minor-road sites in 66 squares of 10 km the typical error is 1.70 (90% range 1.57 to 1.97, limit 2.0) and the lean 0.79 (0.67 to 1.5). On 510 bigger roads: 1.76 and 1.17. In the province of Girona alone: 42 minor sites, 1.57 and 0.78, and 189 sites of all kinds, 1.54 and 0.87. The stations are on the government's own roads, so the smallest country roads, and streets in towns, are hardly checked. The split by province was made after the result.
- 2026-12-31: **the traffic settings pass their check in the Loire valley, but not in the city of Angers.** On 1,980 minor-road sites in 157 squares of 10 km, the most so far, the typical error is 1.81 (90% range 1.75 to 1.85, limit 2.0) and the lean 0.75 (0.67 to 1.5). On 1,432 bigger roads: 1.50 and 0.99. 3,412 of 3,619 counts have a road.
  - By source, minor roads: **Loiret 1.57 and 0.96** (203 sites), **Maine-et-Loire 1.52 and 0.94** (837), **Angers 2.15 and 0.56** (940), which fails alone. Streets in the city are estimated about 45% too low, as in Bordeaux and Bologna.
  - 374 of Maine-et-Loire's minor sections are "under 500", taken as 250. Without them: 1.74 and 0.79. Country roads, mostly departmental ones, do well. The smallest lanes are still hardly checked.
  - The first run stopped while saving, because counters had both numbers and names as labels. Nothing else was changed.
- 2026-12-31: **Rennes, the Loire valley and Girona are built,** and nothing is missing on any street (check 8). Checks made before scoring:
  - **Homes (check 7):** Ille-et-Vilaine 100% of communes of both sizes. The Loire valley 95.2% of the 937 with 200 people or more (limit 95%, so with little room) and 83.5% of the 103 smaller ones (limit 75%). Girona 98.0% of 197 and 95.8% of 24.
  - **Climbing (check 5),** against 5 m heights (limit 5%): 0.0% to +0.8% on three squares near Rennes, and +0.2% to +0.8% on five in the Loire valley. In Girona, against Spain's own 5 m model: -0.5% to +1.6% on four squares (Rocacorba, Garrotxa, Gavarres, Ripollès).
- 2026-12-31: **Ille-et-Vilaine is scored,** with wind. Pavement only, 343 cells. No rule or weight was changed, and every check passes.
  - **Surface (check 3):** of the small country road length called paved, 96% is (limit 90%). **First pass (check 9):** all cells were scored in full, and the two passes agree (rank correlation 0.98).
  - The climbing of 40 long rides is overstated by 22% against a 300 m average (12.0 m per km against 9.9).
  - Best where people live: Thorigné-Fouillard (0.63), Liffré (0.62), Cesson-Sévigné (0.59) and Redon (0.58), the lowest of any area in Europe so far. Everywhere: Paimpont (0.81), Plélan-le-Grand (0.78) and Saint-Just (0.77). Rennes itself has 0.40, Saint-Malo 0.45. Roads are quiet, but there is little climbing and, around the city, little scenery.
- 2026-12-31: **Girona is scored,** with wind. Pavement only, 211 cells. No rule or weight was changed, and every check passes.
  - **Surface (check 3):** of the small country road length called paved, 92% is (limit 90%). **First pass (check 9):** all cells were scored in full, and the two passes agree (rank correlation 0.98). One of the 150 check cells went from 0 to 0.77 and one from 0.39 to 0, because a place with too few rides worth doing scores nothing. The map uses the full scores.
  - The climbing of 40 long rides is overstated by 12% against a 300 m average (22.2 m per km against 19.9).
  - Best where people live: Sant Hilari Sacalm (0.95), Camós (0.92), Porqueres (0.91) and Olot (0.90). Everywhere: Castellfollit de la Roca (0.98), Espinelves (0.98) and La Vall d'en Bas (0.97). The city of Girona has 0.78, Figueres 0.67. Blanes and Lloret de Mar have 0, with too few rides worth doing.
- 2026-12-31: **the Loire valley is scored,** with wind. Pavement only, 1,062 cells, of which the best 450 were scored in full, with the 74 where 5,000 or more people live. No rule or weight was changed.
  - **Surface (check 3):** of the small country road length called paved, 97% is (limit 90%). **First pass (check 9):** all of the best 15 check cells are within its best 220, and the two passes agree (rank correlation 0.99).
  - The climbing of 40 long rides is overstated by 25% against a 300 m average (10.3 m per km against 8.2).
  - **What still fails:** traffic on streets in the city of Angers (about 45% too low). Angers isn't ranked, and more traffic could only lower it. No counts were found for Indre-et-Loire, where most of the best places are, or for Loir-et-Cher.
  - Best where people live: Luynes (0.72), Saint-Règle by Amboise (0.69), Chinon (0.65) and Civray-de-Touraine (0.62). Everywhere: Bourgueil (0.82), La Chapelle-sur-Loire (0.80) and La Breille-les-Pins (0.79). Angers has 0.44, Tours 0.53, Blois 0.54 and Orléans 0.44. Roads are quiet, but climbing, scenery and good days are all about half of full marks.
- 2027-01-01: **Rome: the province of Rome is scored as one area,** as the author asked for "the castelli romani side of rome" (the choice of the whole province, 121 communes and 5,370 km², is mine: it holds all the Castelli and allows comparing them with the rest). With wind, pavement only, and a box at least 45 km past it. Written before any count there was opened and before anything was scored. Scoring rules, weights and the ride search are unchanged.
  - Rules as in Liguria, Piedmont and Bologna, on the UTM 32 grid. Typical speed limits are measured in the province by the same rule, before any traffic check. Homes are only in the province. Rides may cross into the rest of Lazio, Umbria, Abruzzo and Tuscany. Heights come from TINITALY. Checks 3, 7, 8 and 9 apply. Check 5 only if a finer open height model can be found.
  - **Traffic:** if open counts can be found they are checked with the marks of check 2. If not, the French settings are used unchecked, and the map says so. They failed on small streets in Liguria and Bologna, where they were too low.
- 2027-01-01: **no open traffic counts were found for Rome.** The catalogs of the city, the province, Lazio and the national one list none. The province's mobility plan (2022) made counts but shows only where. ANAS publishes yearly averages at its stations, as PDFs, mostly on main roads, but its site didn't answer on that day. Until such counts are had, the French settings are used unchecked there.
- 2027-01-01: **typical speed limits for Rome,** by the rule. In mph, country and town: motorway 81 and 43, trunk 56 and 31, primary 37 and 31, everything smaller 31 and 31. The smallest streets get the residential figure in town, as in Piedmont. Few country lanes have a mapped limit (6% of unclassified ones), so theirs is uncertain.
- 2027-01-01: **Portugal starts with Lisbon,** as the author asked. The area is mine to choose: the district of Lisbon and the nine municipalities of the district of Setúbal that belong to Lisbon's metropolitan area (Alcochete, Almada, Barreiro, Moita, Montijo, Palmela, Seixal, Sesimbra and Setúbal). 171 parishes, 4,280 km² and 3.0 million people, with Sintra, Montejunto and Arrábida. Written before any count there was opened and before anything was scored. Scoring rules, weights and the ride search are unchanged. With wind, pavement only, and a box at least 45 km past it.
  - On Portugal's own grid (EPSG 3763). French road rules and traffic settings, as in Girona, with typical speed limits measured in the area by the same rule before any traffic check. Homes are only in the area.
  - **Heights:** the mapping agency's laser survey (DGT, bare ground at 2 m, CC BY 4.0), averaged to 10 m. It needs a free account. Checks 3, 7, 8 and 9 apply. Check 5 doesn't, unless a better model is found: this one is the finest there is.
  - **Traffic (check 21):** the city of Lisbon's street sensors, if they can be had, with the marks of check 2 on minor roads and every figure as two-way. With fewer than 30 minor sites it is reported and neither passes nor fails.
- 2027-01-01: **typical speed limits for Lisbon,** by the rule, before any traffic check. In mph, country and town: motorway 75 and 62, trunk 56 and 50, primary 43 and 31, secondary and tertiary 31 and 31, unclassified 19 and 31, smaller streets 31. Few small roads have a mapped limit (12% of unclassified ones in the country, 20% of tertiary), so theirs are uncertain.
- 2027-01-01: **Lisbon's heights are in,** before anything is built. 20,371 squares of Portugal's 2 m laser survey, averaged to 10 m. Cruz Alta, Montejunto, Formosinho and Cabo da Roca come out within 2 m of their known heights. The portal refuses 4 squares, 3 of them without streets and one at Cabo Espichel, so 6 of 442,312 junctions in the area have no height. A quarry near Óbidos goes down to -31 m next to a street, so the build now stops below -40 m instead of -20 m; that limit only catches broken data and changes no score.
- 2027-01-01: **a stand-in for the paving map, rules written before any comparison was opened.** Copernicus's paving density for 2021 can't be downloaded: the European service has to sign in at the producer's server, which doesn't answer. Rome and Lisbon wait for it. The stand-in is ESA WorldCover 2021 (10 m, open, CC BY 4.0). In each 30 m cell, the share of 10 m squares it calls built-up replaces the paving density. Its three limits (not natural, paved, fully paved) are set on Girona alone, so that the average street there has the same natural, paved and fully paved land as with the original. They are then tested on Liguria and Bologna-Modena, which had no part in setting them. It passes only if, in both:
  - over public streets, the average share of natural land and of paved land within 100 m each differ by at most 3 points from the original's;
  - with cells scored again in full on the stand-in, and nothing else changed, the average score moves by at most 0.01, 90% of cells by at most 0.03, and the rank correlation is at least 0.98.
  If it fails, Rome and Lisbon wait for the original. If it passes and is used, the maps say so, and both are built again when the original is back.
  - **Limits set on Girona,** before Liguria or Bologna-Modena was opened. Natural: less than 1% built-up, as before (average 0.329 against 0.326). Paved: at least 75% of the 30 m cell. Fully paved: one change was needed, because WorldCover counts town gardens as built-up, so that even cells that are all built-up gave 0.18 instead of 0.14. It is now at least 93% of the 90 m square around the cell. Across streets, the stand-in and the original correlate at 0.997 for natural, 0.98 for paved and 0.87 for fully paved land. The last is the weak point.
- 2027-01-01: **the stand-in for the paving map passes, and Rome and Lisbon are built on it.** Nothing else changed in either test.
  - **Land near public streets:** natural 21.1% became 21.7% in Liguria and 12.0% became 12.4% in Bologna-Modena; paved 26.1% became 25.7%, and 28.7% stayed 28.7% (limit 3 points). Fully paved land had no mark: 11.3% became 10.6% and 10.0% became 11.0%, but single streets can be well off (correlation 0.87 and 0.81).
  - **Scores:** in Liguria 123 cells (61 where people live and 90 drawn from the second pass, which overlap) move by +0.005 on average (limit 0.01), 93.5% by at most 0.03 (limit 90%), rank correlation 0.996 (limit 0.98). In Bologna-Modena 192 cells move by +0.002, all within 0.03, rank correlation 1.00.
  - **Where it is weakest:** Liguria's towns alone move by +0.009, with 90.2% within 0.03, and one hilly seaside town gains 0.07. Such towns in Rome and Lisbon may come out a little too high.
  - The sea more than 250 m out is left blank, as in the original. Measured afterwards on all of Liguria with the final code, the land figures are the same.
- 2027-01-01: **Rome is scored and online.** 236 cells in the first pass, 135 where people live and 59 in the second pass.
  - **Surface (check 3):** of the small country road length called paved, 90% is, right at the limit (90%), and 75% of the paved length is found (limit 60%). **Homes (check 7):** all 121 communes have three possible homes. **Missing data (check 8)** passes. **First pass (check 9):** the best 15 of 150 random cells were all within the best 220, and the passes agree (rank correlation 0.96). Rides' climbing is overstated by 38%.
  - **Not checked:** traffic, for want of counts, and heights, for want of a finer model to compare with.
  - **Traffic decides a lot here.** Around Frascati the score is 0.80, 0.59 or 0.19 with low, middle or high traffic, and at Castel Madama it falls from 0.81 to 0 with high traffic.
  - **Best where people live:** Palombara Sabina 0.86, Subiaco 0.85, Montelibretti and Rocca Priora 0.83. Everywhere: Pisoniano 0.95, Sambuci 0.94. In the Castelli: Rocca Priora 0.83, Monte Porzio Catone 0.81, Monte Compatri 0.78, Frascati and Rocca di Papa 0.59, Castel Gandolfo 0.50, Velletri 0.34. The center of Rome 0.22.
- 2027-01-01: **Lisbon is scored,** not online yet. 194 cells, all scored in full, 77 of them also in the pass where people live. Pavement only, with wind. No rule or weight was changed.
  - **Surface (check 3):** of the small country road length called paved, 90% is, right at the limit (90%), and 67% of the paved length is found (limit 60%). **Homes (check 7):** all 171 parishes have three possible homes. **Missing data (check 8)** passes. **First pass (check 9):** the best 15 of 150 random cells were all within the best 220, and the passes agree (rank correlation 0.97). Rides' climbing is overstated by 18% (20.7 m per km against 17.8).
  - **Not checked:** traffic, for want of counts. Heights have no finer model to compare with; four summits and capes are within 2 m.
  - **Traffic decides a lot in places.** Mafra has 0.79, 0.74 or 0.14 with low, middle or high traffic, and the best cell in Arrábida falls from 0.83 to 0 with high traffic.
  - **Good weather looked wrong around Almada and isn't.** It shows 0.68 in six cells where neighbors have 0.97. About half or more of the homes there have no long ride, which counts for 30% of a home's score, so every part loses 30%. The weather data are normal there.
  - **Best where people live:** Milharado 0.77, Mafra 0.74, Colares 0.73, Sintra 0.69, Ericeira 0.68. Everywhere: Abrigada and Lamas 0.87, Vila Verde dos Francos 0.86, all around Montejunto. Setúbal 0.49, Cascais 0.42, Sesimbra 0.39, Oeiras 0.24. The center of Lisbon shares its cell with Almada, across the Tagus: 0.08.
