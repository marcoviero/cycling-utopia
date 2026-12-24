# data

Everything here except this file is ignored by git, because it is large, separately licensed, or personal.

- `raw/`: downloads, unmodified
- `interim/`: intermediate results
- `processed/`: model-ready tables
- `personal/`: ride history; never publish this or anything that reveals a home location

For each source added, record its URL, download date, license, and any limits on redistribution or machine learning use.

## Source log

All fetched 2026-12-21. `uv run python -m cycling_utopia.download <area>` fetches everything except the Caltrans counts.

| Source | What | License or terms |
| --- | --- | --- |
| [Geofabrik](https://download.geofabrik.de/north-america/us/california.html) | OpenStreetMap, California, 2026-12-20 extract, 1.3 GB, checksum verified | ODbL. Credit OpenStreetMap contributors; share derived databases under ODbL |
| [USGS 3DEP](https://prd-tnm.s3.amazonaws.com/index.html?prefix=StagedProducts/Elevation/13/TIFF/current/) | Elevation, 1/3 arc-second, window only | No use restrictions |
| [MRLC NLCD](https://www.mrlc.gov/) | Tree canopy and land cover, 2024, 30 m, window only | Free |
| [GHSL](https://human-settlement.emergency.copernicus.eu/) | Population 2020, 100 m, R2023A, tile R5_C8 | Reuse with credit |
| [gridMET](https://www.climatologylab.org/gridmet.html) | Daily rain and temperature, 2016 to 2025, 4 km, window only | CC0 |
| [Caltrans](https://caltrans-gis.dot.ca.gov/arcgis/rest/services/CHhighway/Traffic_AADT/FeatureServer) | Traffic counts, state highways only, around Woodside. Fetched by hand | Terms not checked yet |
| [FHWA HPMS 2024](https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services/HPMS_National_2024_FullJoin_FHWA/FeatureServer) | Daily traffic by road, window only. Published by a US DOT account | No license stated on the layer; terms not confirmed |
| [City of Los Angeles](https://data.lacity.org/d/94wu-3ps3) | Street counts, mostly 2013 to 2016, used only as a check. Fetched by hand | CC0 |
| [Geofabrik](https://download.geofabrik.de/north-america/us/georgia.html) | OpenStreetMap, Georgia, checksum verified | ODbL, as above |
| [Geofabrik](https://download.geofabrik.de/north-america/us/oregon.html) | OpenStreetMap, Oregon, 2026-12-23, checksum verified | ODbL, as above |
| [GHSL on AWS](https://registry.opendata.aws/ghs-pop/) | Population 2020, tile R4_C9, cut from the global file while the main server was down. Fetched by hand | Reuse with credit |
| Same USGS, NLCD, HPMS and gridMET sources as above | California in 68 blocks, `data/raw/california/`, 2026-12-23, by `state.py` | As above |
| [US Census Bureau](https://www2.census.gov/programs-surveys/acs/summary_file/2023/table-based-SF/) | California: household income by tract (ACS 2019 to 2023, B19013), tract outlines and town locations (2023). Fetched by hand into `data/raw/census/` | Public domain |
