# Data dictionary: `pharos_ext` schema

Generated from `src/pipeline/schema.yml` by `src/pipeline/dictionary.py`. Do not edit by hand; change schema.yml and rerun.

Every load also writes run metrics to `pipeline_runs` and `run_metrics` (see the bottom of this file).

## `filing_placement`

Where each New England 990 / 990-EZ / 990-PF filing is located: its census tract, and how that tract was found (direct geocode, retry, or ZIP fallback).

- **One row per:** filing (EIN + tax year + form type)
- **Key:** `ein`, `tax_year`, `form_type`
- **Source:** `data/outputs/ne_geocoding/placement/ne_placement_filing.csv` (Workstream 3 - geocoding (Yunho Choi))
- **Scope:** CT, MA, ME, NH, RI, VT; tax years 2024-2025
- **Load mode:** {'replace_by': ['tax_year']}

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `ein` | text | yes | Filer EIN, 9 digits with leading zeros. |  |
| `tax_year` | smallint | yes | Tax year of the filing. |  |
| `form_type` | text | yes | IRS form filed. Part of the key because a few organizations file both a 990 and a 990-PF in the same year. | 990, 990EZ, 990-PF |
| `record_id` | text |  | Pipeline ID of the address record (f9_* = 990/990-EZ header, pf_* = 990-PF header). Unique per row. |  |
| `org_name` | text |  | Organization name as filed. |  |
| `source_file` | text |  | IRS extract the filing came from. |  |
| `street_clean` | text |  | Cleaned street address line used for geocoding. |  |
| `city_clean` | text |  | Cleaned city. |  |
| `state` | text |  | Two-letter state of the filing address. | CT, MA, ME, NH, RI, VT |
| `zip5` | text |  | 5-digit ZIP of the filing address. |  |
| `is_po_box` | boolean |  | True if the street line is a PO box (cannot be geocoded to a tract; placed by ZIP). |  |
| `geocode_status` | text |  | Whether the address was eligible for street geocoding. | eligible_street, po_box |
| `census_match_status` | text |  | Result from the Census batch geocoder. Not_Submitted = PO box, never sent. | Match, No_Match, Tie, Not_Submitted |
| `fallback_reason` | text |  | Why the filing needed ZIP fallback (po_box, No_Match, Tie, no_house_number). Empty when geocoded directly. |  |
| `geocode_method` | text |  | How a street address got its tract: first Census pass or the cleaned-address retry. Empty if not geocoded. | tract_direct, tract_retry |
| `latitude` | double precision |  | Census geocoder latitude (street matches only). |  |
| `longitude` | double precision |  | Census geocoder longitude (street matches only). |  |
| `placement_method` | text |  | How the final tract was chosen. zip_fallback_cluster = tract where the ZIP's geocoded organizations cluster; zip_fallback_area = tract with the largest land overlap with the ZIP; unplaced = no tract. | tract_direct, tract_retry, zip_fallback_cluster, zip_fallback_area, unplaced |
| `placement_precision` | text |  | tract = exact geocode; zip_approx = estimated from ZIP; none = unplaced. Use to filter or flag tract-level maps. | tract, zip_approx, none |
| `final_tract_geoid` | text |  | 11-digit census tract GEOID (state+county+tract), 2020 tracts, CT on 2022 planning-region codes. Join key to ACS. Null when unplaced. |  |
| `final_county_fips` | text |  | 5-digit county FIPS (first 5 digits of the tract GEOID). Null when unplaced. |  |
| `cluster_tract_orgs` | integer |  | ZIP fallback (cluster rule): directly geocoded organizations in the chosen tract for this ZIP. |  |
| `zip_geocoded_orgs` | integer |  | ZIP fallback (cluster rule): directly geocoded organizations in this ZIP overall. |  |
| `cluster_share` | numeric |  | cluster_tract_orgs / zip_geocoded_orgs. Higher = more confident ZIP placement. |  |
| `zcta_overlap_share` | numeric |  | ZIP fallback (area rule): share of the ZIP's land area that falls in the largest-overlap tract. |  |
| `n_tracts_in_zcta` | integer |  | Number of census tracts the ZIP (ZCTA) overlaps. |  |

## `org_placement`

One location per organization, used as the shared organization list for all views. Picks the filing with the best placement, then the latest tax year.

- **One row per:** organization (EIN)
- **Key:** `ein`
- **Source:** `data/outputs/ne_geocoding/placement/ne_placement_org.csv` (Workstream 3 - geocoding (Yunho Choi))
- **Scope:** CT, MA, ME, NH, RI, VT; tax years 2024-2025
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `ein` | text | yes | Organization EIN, 9 digits with leading zeros. |  |
| `tax_year` | smallint |  | Tax year of the filing this location comes from. Join to filing_placement on (ein, tax_year, form_type) for that filing. |  |
| `form_type` | text |  | Form of the filing this location comes from. | 990, 990EZ, 990-PF |
| `n_filings` | smallint |  | Number of New England filings this EIN has in the data (2024-2025). |  |
| `record_id` | text |  | record_id of the chosen filing. |  |
| `org_name` | text |  | Organization name as filed. |  |
| `source_file` | text |  | IRS extract the chosen filing came from. |  |
| `street_clean` | text |  | Cleaned street address line. |  |
| `city_clean` | text |  | Cleaned city. |  |
| `state` | text |  | Two-letter state. | CT, MA, ME, NH, RI, VT |
| `zip5` | text |  | 5-digit ZIP. |  |
| `is_po_box` | boolean |  | True if the address is a PO box. |  |
| `geocode_status` | text |  | See filing_placement. | eligible_street, po_box |
| `census_match_status` | text |  | See filing_placement. | Match, No_Match, Tie, Not_Submitted |
| `fallback_reason` | text |  | See filing_placement. |  |
| `geocode_method` | text |  | See filing_placement. | tract_direct, tract_retry |
| `latitude` | double precision |  | Census geocoder latitude (street matches only). |  |
| `longitude` | double precision |  | Census geocoder longitude (street matches only). |  |
| `placement_method` | text |  | See filing_placement. | tract_direct, tract_retry, zip_fallback_cluster, zip_fallback_area, unplaced |
| `placement_precision` | text |  | See filing_placement. | tract, zip_approx, none |
| `final_tract_geoid` | text |  | 11-digit census tract GEOID. Join key to ACS and to the view tables. |  |
| `final_county_fips` | text |  | 5-digit county FIPS. |  |
| `cluster_tract_orgs` | integer |  | See filing_placement. |  |
| `zip_geocoded_orgs` | integer |  | See filing_placement. |  |
| `cluster_share` | numeric |  | See filing_placement. |  |
| `zcta_overlap_share` | numeric |  | See filing_placement. |  |
| `n_tracts_in_zcta` | integer |  | See filing_placement. |  |

## Run log tables

| Table | One row per | Use |
|---|---|---|
| `pipeline_runs` | pipeline run | When it ran, status, Airflow run ID, code version, error |
| `run_metrics` | run × step × table × metric × dimension | Row counts, check results, placement and match rates per run, so changes between IRS refreshes are visible |
| `data_dictionary` | table × column | This dictionary, inside Postgres |
| `table_catalog` | table | Description, grain, key, source, owner, last load |
