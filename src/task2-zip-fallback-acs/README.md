# Task 2: ZIP Fallback, ACS Join and KPI 1 (Milestone 2)

Places every Massachusetts nonprofit in a census tract, joins tract-level ACS data, and computes KPI 1: registered nonprofits per 1,000 residents. Builds on the MA geocoding in `src/task1-ma-geocoding`.

> **Note:** This was the Milestone 2 version for Massachusetts. In Milestone 4 it was replaced by the New England placement in `src/task3-newengland-geocoding`, which adds a ZIP "cluster" rule. View 1 still uses this step's tract ACS values (`ma_tract_kpi1.csv`).

## Method
1. **One row per organization:** filings are collapsed to one row per EIN, keeping a geocoded filing when one exists, then the latest tax year.
2. **ZIP fallback:** organizations without a geocoded tract (mostly PO boxes) are placed by ZIP code, in the MA tract with the largest land overlap with that ZIP (Census 2020 ZCTA-to-tract relationship file). Each row keeps `placement_method` (`geocoded`, `zip_fallback`, `unplaced`).
3. **ACS join:** pulls ACS 5-year data (2020–2024) for all MA tracts from the Census API: population, poverty, median household income, unemployment, education, age, race and ethnicity, and rent burden.
4. **KPI 1:** unique nonprofits per tract divided by population, per 1,000 residents. Tracts with fewer than 500 residents are flagged (`low_population_flag`), since one organization makes their rate jump.
5. **Spot check:** a random sample of 20 placements is written to a map and a sheet for manual review.

## Results (tax years 2024–2025)
- 22,360 unique MA organizations (from 29,258 filing records)
- 16,342 placed by geocoded address, 5,177 by ZIP fallback
- Tract coverage rose from 73.1% to 96.2% of organizations; 841 (3.8%) could not be placed, mostly PO-box-only ZIPs with no Census area
- 1,620 MA tracts joined to ACS; statewide rate 3.05 nonprofits per 1,000 residents

## Inputs
- `ma_geocoded_all.csv`: output of `src/task1-ma-geocoding` (on the team Drive, `Data/outputs/ma_geocoding_result/`)
- The ZCTA-to-tract file and ACS data are downloaded by the script

## How to run
Set a free Census API key as `CENSUS_API_KEY` (environment variable or Colab Secrets; never in code), put `ma_geocoded_all.csv` in the working folder, then:
```bash
python task2_zip_fallback_acs_kpi1.py
```

## Outputs (`task2_outputs/`)
- `ma_org_tract_placement.csv`: one row per organization, with tract, placement method and tract ACS values
- `ma_tract_kpi1.csv`: one row per MA tract, with ACS indicators, nonprofit counts and KPI 1
- `ma_county_kpi1.csv`: county summary
- `acs_ma_tracts_<year>.csv`: the raw ACS pull
- `spot_check_map.html`, `spot_check_sheet.csv`: spot-check sample
- `task2_summary.json`: counts and settings

Keep EIN, ZIP and GEOID columns as text to preserve leading zeros.
