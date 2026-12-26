# France and Italy: feasibility

Step 1, tested 2026-12-26 on small areas. No pipeline code was written and nothing was scored.

**Short answer:** France is feasible. Italy probably is, but its traffic can only be checked on main roads. Two of the obvious replacement sources would have inflated European scores and must not be used as they are.

**Recommended pilot: Haute-Garonne**, with Isère kept aside to test whether the traffic settings transfer.

## Sources

| Need | Use | License | Access | Tested result |
| --- | --- | --- | --- | --- |
| Roads | Geofabrik regions | ODbL | Open | Midi-Pyrénées 367 MB, 1.11 million streets, read in 18 s using 4.3 GB of memory. Rhône-Alpes 536 MB, 1.67 million streets |
| Elevation, France | IGN RGE ALTI, sampled at 10 m | Licence Ouverte 2.0 | Open | Bare ground. The 5 m file for Isère is 505 MB |
| Elevation, Italy | TINITALY 1.1, 10 m | CC BY 4.0 | Open | Bare ground. Pages and license checked, data not yet tested |
| Elevation, anywhere | Copernicus GLO-30 | Free with credit (terms not re-read) | Open | **Not suitable as it is**, see below |
| Trees | Copernicus Tree Cover Density, 10 m | Free with credit | **Account** | Not tested |
| Built-up land | Copernicus Imperviousness Density, 10 m, 2021 | Free with credit | **Account** | Not tested |
| Land cover | ESA WorldCover 2021, 10 m | CC BY 4.0 | Open | **Not suitable as it is**, see below |
| Weather | E-OBS, 0.1 degree, daily | See below | **Account** for the CC BY version | Best of the two tested |
| Weather, France only | Météo-France SIM, 8 km, daily | Licence Ouverte 2.0 | Open, 138 MB a year | Good, slightly worse than E-OBS |
| Population | GHSL, 100 m | Reuse with credit | Open | Already in use, global |

**The E-OBS license, settled.** The Copernicus Climate Data Store distributes two products. E-OBS, all of Europe, is for non-commercial research and education only. E-OBS_EU, which covers the EU, Norway, Switzerland, Iceland and the UK, is CC BY 4.0. Use E-OBS_EU. The tests below read the full E-OBS (version 33), so the EU version still has to be compared with it.

## Two sources that would have flattered Europe

Both were measured on the same US streets as the sources in use now.

**Land cover.** Replacing NLCD with WorldCover, class for class, raises the scenery score everywhere:

| Area | NLCD | WorldCover as it is | Best simple correction tried |
| --- | --- | --- | --- |
| Woodside | 0.19 | 0.44 | 0.25 |
| Atlanta | 0.60 | 0.88 | 0.66 |
| Portland | 0.47 | 0.86 | 0.62 |
| Pasadena | 0.11 | 0.30 | 0.13 |

- These are averages over all streets, not over good rides.
- WorldCover calls a 10 m square "trees" or not, where NLCD gives a percentage, so its tree cover comes out about twice as high. It also counts garden trees and lawns as nature.
- The correction (tree cover times 0.6, nature only away from buildings, no grass) was chosen on these same streets, so it isn't independent evidence. It is still too high in Portland.
- Nothing tried reproduces NLCD's "at least 80% paved" class. WorldCover marks 50 to 56% of land along Woodside's streets, against 12%. That class drives the ugly-surroundings rule.
- Copernicus tree density and imperviousness are percentages, like NLCD's own definitions, which is why the accounts are worth having.

**Elevation.** GLO-30 includes treetops and roofs. It gives 15.0 m of climbing per km around Woodside against 11.7 from USGS, and 21.0 against 16.0 in Atlanta. In three 10 km squares of Isère it gives 18.5, 33.9 and 34.4, against 17.0, 31.9 and 28.5 from IGN at 10 m. IGN at 25 m is nearly as bad in steep terrain, so the 10 m sampling matters.

## Weather in the mountains

Weather score for 2022 to 2024 at 36 Isère stations, 136 to 1,860 m high, against what each station recorded:

| Source | Average difference | Typical error | Worst |
| --- | --- | --- | --- |
| SIM | -0.07 | 0.08 | 0.29 |
| SIM, temperature adjusted for height | -0.03 | 0.06 | 0.23 |
| E-OBS | -0.04 | 0.07 | 0.24 |
| **E-OBS, temperature adjusted for height** | 0.00 | 0.05 | 0.24 |

- Without the adjustment, a valley home gets the weather of the mountains around it. The adjustment is 6.5°C per 1,000 m.
- Both products are built from station records, probably including some of these, so the true error is larger.
- gridMET has never been tested this way in the US.

## Traffic counts

**France is much better than expected.** No national file was found, but many departments publish their own.

| | Haute-Garonne | Isère |
| --- | --- | --- |
| License | Licence Ouverte 2.0 | Licence Ouverte 2.0 |
| What it is | Points, 2005 to 2025 | Road sections, yearly maps 2009 to 2022 |
| Sites used here | 2,807 counted since 2012 | 812 on the 2022 map |
| Matched to a road within 20 m | 2,802 | 809 |
| **On minor roads** (tertiary and smaller) | **1,306, in 84 squares of 10 km** | 278, in 70 squares |
| On unclassified or residential streets | 73 | 29 |
| Middle count | about 1,900 a day | about 5,100 a day (all years) |

- More than half of Haute-Garonne's records are one-off counts, so sites may have been picked for a reason.
- Very small lanes are almost uncounted in both, as in the US.
- Gard, Hautes-Pyrénées and Aude also have usable open files, and Aude's are monthly. Drôme, Côtes-d'Armor, Finistère, Calvados, Mayenne and Alpes-de-Haute-Provence publish too, not opened here.
- **The error of our traffic estimate was deliberately not computed.** The pass marks have to be written first.

**Italy has real counts, but on main roads.**

| Source | What it has | License |
| --- | --- | --- |
| Tuscany | 132 stations on 24 regional roads (46 of them on one expressway), daily, 110 of them with 2025 data | CC BY-SA |
| Trentino | 76 stations, daily for 2015: 53 on state roads, 23 on provincial ones. 10 are under 2,000 cars a day | CC BY 4.0 |
| Emilia-Romagna | 283 stations by its own description. No bulk download found | Not confirmed |
| Bergamo province | 98 points in 2025, from a search result, not opened | Not confirmed |
| South Tyrol | 107 station locations. The figures sit behind another site | CC0 for locations |

So French settings can be tested on Italian main roads. **Traffic on small Italian roads can't be checked with anything found so far.** Tuscany's daily counts would also show weekend and summer traffic.

## OpenStreetMap

Share of road length with a tag, in percent:

| Road class | Surface: H-Garonne, Isère, central Italy | Speed limit: same order |
| --- | --- | --- |
| Primary | 89, 93, 100 | 81, 82, 54 |
| Secondary | 66, 71, 100 | 42, 61, 31 |
| Tertiary | 52, 53, 93 | 19, 32, 22 |
| Unclassified | 33, 35, 43 | 8, 9, 6 |
| Residential | 61, 43, 37 | 36, 21, 9 |

- **Surface looks easier than in the US.** Only about 1% of the length of small French country roads is tagged unpaved, about 3% of what is tagged. In central Italy it is 13%, about 30% of what is tagged. There is no official surface to check against yet.
- **Speed words are harmless.** "FR:rural", "IT:urban" and the like appear on 28 streets in the two departments and 89 ways in central Italy. The code reads them as unknown and uses the typical limit. Values in km/h are read correctly.
- **Typical speed limits must be per country.** Most small roads have no tag, so they would get California's.
- **Car bans are missed.** `motor_vehicle=permit`, `destination`, `forestry` and `agricultural` count as open to all cars. Haute-Garonne has 4,549 streets tagged `permit`. `access=agricultural` and `forestry` count as public roads.
- **Limited-traffic zones** mostly don't matter for bikes. No tag specific to them was examined.
- **Signals and stops:** 1,970 signals and 6,501 stop signs in Isère, 1,565 and 4,074 in Haute-Garonne, 6,773 and 28,531 in central Italy. How complete they are is unknown. Priority-to-the-right junctions aren't tagged.
- **Cobbles:** central Italy has about 1,030 km of cobbles, setts and paving stones, all counted as smooth pavement.

## Homes in villages

A home is a junction on a "residential" street. Share of communes with at least 3 such junctions within 1.5 km of their center:

| People in the commune | H-Garonne now | H-Garonne, wider rule | Isère now | Isère, wider rule |
| --- | --- | --- | --- | --- |
| Under 200 | 53% | 93% | 71% | 84% |
| 200 to 500 | 80% | 99% | 87% | 91% |
| 500 to 2,000 | 98% | 99% | 91% | 98% |
| Over 2,000 | 96% | 99% | 99% | 99% |

The wider rule also accepts "unclassified" and "living_street". **The current rule misses many small villages.** The wider one probably also accepts empty lanes.

Cells to score: 232 in Haute-Garonne and 299 in Isère with the current rule, 299 and 333 with the wider one. With the current rule that is about 80% of all the cells in each department, against about 45% in Georgia. So France will have far more cells for its size than a US state.

## Why Haute-Garonne

- Nearly five times as many counts on minor roads as Isère, which is the weakest part of the model.
- It runs from Toulouse through farmland to the high Pyrenees, so city, plain and mountain are all tested.
- Its neighbors Hautes-Pyrénées and Aude also publish counts.
- Isère is then untouched, and a fair test of whether the settings travel to the Alps.
- Against it: only its southern end is mountainous, and it borders Spain.

## Plan

1. **Write the pass marks** (step 2) before comparing any estimate with a count. Proposed, to be agreed:
   - Traffic on minor roads, holding out whole 10 km squares: typical error at most 1.8 times, which is what the old estimates managed in Los Angeles, and average bias within 25%. Reported separately for lanes, where there are few counts.
   - The same settings on Isère, untouched until then: typical error at most 2 times.
   - Surface: the spec's existing marks, at least 90% right and 60% found.
   - Land: on US streets, the average scenery score from any replacement that also exists there within 0.05 of NLCD's. Copernicus densities don't exist in the US, so they are checked against aerial photos of a random sample.
   - Climbing: within 5% of a 5 m elevation model.
   - Weather: typical error at most 0.06 at stations.
   - Missing data: the build stops above 0.1% of streets, as now.
   - The first pass: the existing random-area check, unchanged.
2. **Make the country parts swappable**, with a test that US inputs give identical results.
3. **Build Haute-Garonne** with at least 40 km of roads around it, since a 77 km ride reaches that far. This needs Languedoc-Roussillon and a piece of Spain.
4. **Score it and stop** for review of the map and best rides.

Expected size of the pilot: a few GB on disk and under 10 GB of memory. At the 2 seconds a home measured in California, the first pass takes minutes and full scoring a few hours. Denser roads may make it slower.

## Decisions for the author

1. Haute-Garonne as the pilot, with Isère kept aside?
2. Free accounts at WEkEO (trees and imperviousness) and the Copernicus Climate Data Store (E-OBS_EU).
3. May homes in Europe also be on living streets, and on unclassified roads where people live close by? US rules would stay as they are.
4. May rides cross into Spain? Proposed: yes, with homes only in France.
5. Expected places in France and Italy, good and bad, before scoring.

## Update, 2026-12-26: the account sources work

- **E-OBS_EU** (version 34, CC BY 4.0) downloads from the Climate Data Store. Only its height grid was fetched so far. Luchon's cell averages 1,448 m, far above the town in its valley, so the height adjustment matters.
- **Tree Cover Density and Imperviousness Density**, 10 m, 2021, download from WEkEO as squares of 100 km, 14 to 29 MB each. The center of Toulouse is 98% paved with no trees, and Bouconne forest is 86% trees and 0% paved.
- WEkEO reported a limit of 500 requests. The period it covers wasn't stated. The pilot needs a handful, whole countries need a few hundred.
- Neither file declares a "no data" value, so the check for holes has to know their codes. As they are, a hole would pass unnoticed.
