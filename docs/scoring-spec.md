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
