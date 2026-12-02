# Data dictionary: `irs_analysis` schema

Generated from `src/pipeline/schema.yml` by `src/pipeline/dictionary.py`. Do not edit by hand; change schema.yml and rerun.

Every load also writes run metrics to `pipeline_runs` and `run_metrics` (see the bottom of this file).

## Tables

- [`filing_placement`](#filing_placement): one row per filing (EIN + tax year + form type)
- [`org_placement`](#org_placement): one row per organization (EIN)
- [`ntee_category_map`](#ntee_category_map): one row per NTEE major-group letter
- [`org_ntee`](#org_ntee): one row per organization (EIN)
- [`org_town`](#org_town): one row per organization (EIN) placed in a Massachusetts tract
- [`view1_tracts`](#view1_tracts): one row per Massachusetts census tract
- [`view1_towns`](#view1_towns): one row per Massachusetts city or town (county subdivision)
- [`view1_desert_summary_tracts`](#view1_desert_summary_tracts): one row per nonprofit type (filter)
- [`view1_desert_summary_towns`](#view1_desert_summary_towns): one row per nonprofit type (filter)
- [`view1_filter_definitions`](#view1_filter_definitions): one row per nonprofit type (filter)
- [`view3_tracts`](#view3_tracts): one row per Massachusetts census tract
- [`view3_towns`](#view3_towns): one row per Massachusetts city or town
- [`grants`](#grants): one row per grant line (foundation EIN + tax year + line number)
- [`grant_passthrough`](#grant_passthrough): one row per grant line (same key as grants)
- [`grants_unmatched_breakdown`](#grants_unmatched_breakdown): one row per foundation state x reason x recipient class
- [`recipient_placement`](#recipient_placement): one row per recipient EIN
- [`view2_tracts`](#view2_tracts): one row per Massachusetts census tract
- [`view2_towns`](#view2_towns): one row per Massachusetts city or town
- [`view3_mix_summary_tracts`](#view3_mix_summary_tracts): one row per need group x nonprofit type
- [`view3_mix_summary_towns`](#view3_mix_summary_towns): one row per need group x nonprofit type
- [`view3_presence_summary_tracts`](#view3_presence_summary_tracts): one row per need group x nonprofit type
- [`view3_presence_summary_towns`](#view3_presence_summary_towns): one row per need group x nonprofit type

## `filing_placement`

Where each New England 990 / 990-EZ / 990-PF filing is located: its census tract, and how that tract was found (direct geocode, retry, or ZIP fallback).

- **One row per:** filing (EIN + tax year + form type)
- **Key:** `ein`, `tax_year`, `form_type`
- **Source:** `data/outputs/ne_geocoding/placement/ne_placement_filing.csv` (Workstream 3 - geocoding (Yunho Choi))
- **Scope:** CT, MA, ME, NH, RI, VT; tax years 2024-2025
- **Load mode:** {'replace_by': ['tax_year']}

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `ein` | text | yes | 9-digit EIN of the filer; keep as text. The org file has one row per EIN. |  |
| `tax_year` | smallint | yes | Tax year of the filing (org file: tax year of the representative filing). |  |
| `form_type` | text | yes | Return type. | 990, 990EZ, 990-PF |
| `record_id` | text |  | Source row ID: f9_<row> (990/990-EZ header) or pf_<row> (990-PF header). Unique per filing; in org_placement, the filing chosen to represent the EIN. |  |
| `org_name` | text |  | Organization name from the filing header. |  |
| `source_file` | text |  | IRS header extract the record came from. |  |
| `street_clean` | text |  | Filing street address, upper-cased and whitespace-cleaned (address lines 1 and 2 joined). |  |
| `city_clean` | text |  | Filing city, upper-cased. |  |
| `state` | text |  | Filing state (two-letter). | MA, CT, RI, NH, VT, ME |
| `zip5` | text |  | 5-digit filing ZIP code; keep as text. |  |
| `is_po_box` | boolean |  | Street address is a PO box (regex). |  |
| `geocode_status` | text |  | Address class before geocoding: eligible_street = sent to Census; po_box = not sent. | eligible_street, po_box |
| `census_match_status` | text |  | Census batch geocoder result for the street address (Public_AR_Current / ACS2024_Current; MA reused from Milestone 2). | Match, No_Match, Tie, Not_Submitted |
| `fallback_reason` | text |  | Why the record needed ZIP fallback; blank if placed at tract level. | po_box, No_Match, Tie, no_house_number |
| `geocode_method` | text |  | How a tract was found from the street address; blank if not geocoded. | tract_direct, tract_retry |
| `latitude` | double precision |  | Census geocoded latitude of the street address; blank if not geocoded. |  |
| `longitude` | double precision |  | Census geocoded longitude of the street address; blank if not geocoded. |  |
| `placement_method` | text |  | How the final tract was assigned. tract_direct/tract_retry = Census geocode; zip_fallback_cluster = tract where the ZIP's geocoded orgs cluster; zip_fallback_area = tract with largest land overlap with the ZIP's ZCTA; unplaced = no tract. | tract_direct, tract_retry, zip_fallback_cluster, zip_fallback_area, unplaced |
| `placement_precision` | text |  | Precision of the final tract. | tract, zip_approx, none |
| `final_tract_geoid` | text |  | 11-digit census tract GEOID (state + county + tract), 2020 tracts; CT uses 2022 planning-region county codes (110-190) to match ACS 2020-2024. Blank if unplaced; keep as text. |  |
| `final_county_fips` | text |  | 5-digit county FIPS (first 5 digits of final_tract_geoid); blank if unplaced. |  |
| `cluster_tract_orgs` | integer |  | ZIP cluster rule: number of geocoded orgs (unique EINs) with this ZIP in the chosen tract; blank if the ZIP has no geocoded orgs. |  |
| `zip_geocoded_orgs` | integer |  | ZIP cluster rule: number of geocoded orgs (unique EINs) with this ZIP in the state. |  |
| `cluster_share` | numeric |  | cluster_tract_orgs / zip_geocoded_orgs. | 0 to 1 |
| `zcta_overlap_share` | numeric |  | Area rule: share of the ZIP's ZCTA land area in the largest-overlap tract; blank if the ZIP is not a ZCTA. | 0 to 1 |
| `n_tracts_in_zcta` | integer |  | Number of tracts the ZIP's ZCTA overlaps. |  |

## `org_placement`

One location per organization, used as the shared organization list for all views. Picks the filing with the best placement, then the latest tax year.

- **One row per:** organization (EIN)
- **Key:** `ein`
- **Source:** `data/outputs/ne_geocoding/placement/ne_placement_org.csv` (Workstream 3 - geocoding (Yunho Choi))
- **Scope:** CT, MA, ME, NH, RI, VT; tax years 2024-2025
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `ein` | text | yes | 9-digit EIN of the filer; keep as text. The org file has one row per EIN. |  |
| `tax_year` | smallint |  | Tax year of the filing (org file: tax year of the representative filing). |  |
| `form_type` | text |  | Return type. | 990, 990EZ, 990-PF |
| `n_filings` | smallint |  | Number of filing records for this EIN in the 2024-2025 extract. |  |
| `record_id` | text |  | Source row ID: f9_<row> (990/990-EZ header) or pf_<row> (990-PF header) of the filing chosen to represent the EIN. |  |
| `org_name` | text |  | Organization name from the filing header. |  |
| `source_file` | text |  | IRS header extract the record came from. |  |
| `street_clean` | text |  | Filing street address, upper-cased and whitespace-cleaned (address lines 1 and 2 joined). |  |
| `city_clean` | text |  | Filing city, upper-cased. |  |
| `state` | text |  | Filing state (two-letter). | MA, CT, RI, NH, VT, ME |
| `zip5` | text |  | 5-digit filing ZIP code; keep as text. |  |
| `is_po_box` | boolean |  | Street address is a PO box (regex). |  |
| `geocode_status` | text |  | Address class before geocoding: eligible_street = sent to Census; po_box = not sent. | eligible_street, po_box |
| `census_match_status` | text |  | Census batch geocoder result for the street address (Public_AR_Current / ACS2024_Current; MA reused from Milestone 2). | Match, No_Match, Tie, Not_Submitted |
| `fallback_reason` | text |  | Why the record needed ZIP fallback; blank if placed at tract level. | po_box, No_Match, Tie, no_house_number |
| `geocode_method` | text |  | How a tract was found from the street address; blank if not geocoded. | tract_direct, tract_retry |
| `latitude` | double precision |  | Census geocoded latitude of the street address; blank if not geocoded. |  |
| `longitude` | double precision |  | Census geocoded longitude of the street address; blank if not geocoded. |  |
| `placement_method` | text |  | How the final tract was assigned. tract_direct/tract_retry = Census geocode; zip_fallback_cluster = tract where the ZIP's geocoded orgs cluster; zip_fallback_area = tract with largest land overlap with the ZIP's ZCTA; unplaced = no tract. | tract_direct, tract_retry, zip_fallback_cluster, zip_fallback_area, unplaced |
| `placement_precision` | text |  | Precision of the final tract. | tract, zip_approx, none |
| `final_tract_geoid` | text |  | 11-digit census tract GEOID (state + county + tract), 2020 tracts; CT uses 2022 planning-region county codes (110-190) to match ACS 2020-2024. Blank if unplaced; keep as text. |  |
| `final_county_fips` | text |  | 5-digit county FIPS (first 5 digits of final_tract_geoid); blank if unplaced. |  |
| `cluster_tract_orgs` | integer |  | ZIP cluster rule: number of geocoded orgs (unique EINs) with this ZIP in the chosen tract; blank if the ZIP has no geocoded orgs. |  |
| `zip_geocoded_orgs` | integer |  | ZIP cluster rule: number of geocoded orgs (unique EINs) with this ZIP in the state. |  |
| `cluster_share` | numeric |  | cluster_tract_orgs / zip_geocoded_orgs. | 0 to 1 |
| `zcta_overlap_share` | numeric |  | Area rule: share of the ZIP's ZCTA land area in the largest-overlap tract; blank if the ZIP is not a ZCTA. | 0 to 1 |
| `n_tracts_in_zcta` | integer |  | Number of tracts the ZIP's ZCTA overlaps. |  |

## `ntee_category_map`

How NTEE major-group letters are grouped into the nonprofit categories used in the views.

- **One row per:** NTEE major-group letter
- **Key:** `ntee_letter`
- **Source:** `data/outputs/ntee_categories/ntee_category_map.csv` (Workstream 4 - View 1 density (Yeongchan Jang))
- **Scope:** national lookup
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `ntee_letter` | text | yes | NTEE major-group letter. One row per letter. |  |
| `category` | text |  | Map category the letter belongs to. | Human services, Health, Education, Arts & culture, Environment & animals, Recreation & sports, Religion, Community & philanthropy, Other |
| `category_description` | text |  | What the category includes. |  |

## `org_ntee`

NTEE code and nonprofit category for every New England organization, from the IRS Business Master File.

- **One row per:** organization (EIN)
- **Key:** `ein`
- **Source:** `data/outputs/ntee_categories/ne_org_ntee_categories.csv` (Workstream 4 - View 1 density (Yeongchan Jang))
- **Scope:** CT, MA, ME, NH, RI, VT; same organizations as org_placement
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `ein` | text | yes | 9-digit EIN with leading zeros; keep as text. |  |
| `ntee_cd` | text |  | NTEE code from the IRS Business Master File (bmf_clean.parquet, NTEE_CD); blank if none. |  |
| `ntee_letter` | text |  | First letter of ntee_cd (NTEE major group); blank if no code. |  |
| `category` | text |  | Nonprofit type from ntee_letter (see ntee_category_map.csv). | Human services, Health, Education, Arts & culture, Environment & animals, Recreation & sports, Religion, Community & philanthropy, Other, Unknown (no NTEE code) |
| `subsection` | text |  | IRS BMF SUBSECTION code (e.g. 03 = 501(c)(3)); keep as text. |  |
| `foundation_code` | text |  | IRS BMF FOUNDATION code; keep as text. |  |
| `in_bmf` | boolean |  | True if the EIN was found in the IRS Business Master File. |  |

## `org_town`

Town (county subdivision) each Massachusetts organization is placed in, for town-level views.

- **One row per:** organization (EIN) placed in a Massachusetts tract
- **Key:** `ein`
- **Source:** `data/outputs/view1_density_by_type/org_tract_town.csv` (Workstream 4 - View 1 density (Yeongchan Jang))
- **Scope:** MA only (final map and Demo Day scope); organizations from org_placement
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `ein` | text | yes | 9-digit EIN with leading zeros; keep as text. |  |
| `town_geoid` | text |  | 10-digit GEOID of the city or town the organization is placed in; keep as text. |  |
| `town` | text |  | Name of that city or town. |  |
| `town_method` | text |  | How the town was assigned: point_in_town = geocoded point inside the town boundary; nearest_town = point just outside any boundary (e.g. shoreline); zip_largest_overlap = ZIP fallback, town covering most of the ZIP area; tract_center = ZIP with no ZCTA, center of the assigned tract. | point_in_town, nearest_town, zip_largest_overlap, tract_center |

## `view1_tracts`

View 1 (nonprofit density vs. need) by census tract: population, poverty, income, student measures, nonprofits per 1,000 residents by type, desert classification and gap score.

- **One row per:** Massachusetts census tract
- **Key:** `final_tract_geoid`
- **Source:** `data/outputs/view1_density_by_type/tracts_by_type.csv` (Workstream 4 - View 1 density (Yeongchan Jang))
- **Scope:** MA only (final map and Demo Day scope); organizations from org_placement
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `final_tract_geoid` | text | yes | 11-digit census tract GEOID (state + county + tract). Primary key; keep as text. |  |
| `tract_name` | text |  | Census tract name (from ma_tract_kpi1.csv). |  |
| `county_fips` | text |  | 5-digit county FIPS code; keep as text. |  |
| `population` | integer |  | ACS 2020-2024 5-year total population; ma_tract_kpi1.csv (ACS B01003). |  |
| `poverty_rate_pct` | numeric |  | Percent of people below the poverty line (ACS B17001: below poverty / poverty universe x 100). | 0 to 100 |
| `median_household_income` | numeric |  | ACS median household income in dollars (B19013); blank if suppressed. |  |
| `median_age` | numeric |  | ACS median age (B01002), from ma_tract_kpi1.csv. |  |
| `low_population_flag` | boolean |  | True if population is under 500; these areas are left out of the desert classification and gap score. |  |
| `college_area_flag` | boolean |  | True if college and graduate students are at least 30% of the people in poverty and population is 500+. Does not mean high poverty; read with poverty_rate_excl_students_pct. |  |
| `college_students` | integer |  | College undergraduate + graduate students, in and out of poverty (ACS B14006). |  |
| `student_share_of_poverty_pct` | numeric |  | College and graduate students as a percent of people below the poverty line (ACS B14006). | 0 to 100 |
| `poverty_rate_excl_students_pct` | numeric |  | Poverty rate after removing college and graduate students from both the poverty count and the population (ACS B14006). | 0 to 100 |
| `college_student_share_pct` | numeric |  | College and graduate students as a percent of the population 3 years and over (ACS B14006). | 0 to 100 |
| `n_all_nonprofits` | integer |  | Number of organizations placed in the area: all placed organizations (including those with no NTEE code). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_all_nonprofits` | numeric |  | n_all_nonprofits per 1,000 residents; blank if population is 0. | >= 0 |
| `n_people_serving_human_services_health` | integer |  | Number of organizations placed in the area: people-serving preset (human services + health). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_people_serving_human_services_health` | numeric |  | n_people_serving_human_services_health per 1,000 residents; blank if population is 0. | >= 0 |
| `n_human_services` | integer |  | Number of organizations placed in the area: human services (NTEE I, J, K, L, M, O, P). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_human_services` | numeric |  | n_human_services per 1,000 residents; blank if population is 0. | >= 0 |
| `n_health` | integer |  | Number of organizations placed in the area: health (NTEE E, F, G, H). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_health` | numeric |  | n_health per 1,000 residents; blank if population is 0. | >= 0 |
| `n_education` | integer |  | Number of organizations placed in the area: education (NTEE B). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_education` | numeric |  | n_education per 1,000 residents; blank if population is 0. | >= 0 |
| `n_arts_culture` | integer |  | Number of organizations placed in the area: arts & culture (NTEE A). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_arts_culture` | numeric |  | n_arts_culture per 1,000 residents; blank if population is 0. | >= 0 |
| `n_environment_animals` | integer |  | Number of organizations placed in the area: environment & animals (NTEE C, D). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_environment_animals` | numeric |  | n_environment_animals per 1,000 residents; blank if population is 0. | >= 0 |
| `n_recreation_sports` | integer |  | Number of organizations placed in the area: recreation & sports (NTEE N). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_recreation_sports` | numeric |  | n_recreation_sports per 1,000 residents; blank if population is 0. | >= 0 |
| `n_religion` | integer |  | Number of organizations placed in the area: religion (NTEE X). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_religion` | numeric |  | n_religion per 1,000 residents; blank if population is 0. | >= 0 |
| `n_community_philanthropy` | integer |  | Number of organizations placed in the area: community & philanthropy (NTEE S, T, W). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_community_philanthropy` | numeric |  | n_community_philanthropy per 1,000 residents; blank if population is 0. | >= 0 |
| `n_other` | integer |  | Number of organizations placed in the area: other (NTEE Q, R, U, V, Y, Z). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_other` | numeric |  | n_other per 1,000 residents; blank if population is 0. | >= 0 |
| `n_unknown_no_ntee_code` | integer |  | Number of organizations placed in the area: organizations with no NTEE code. Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_unknown_no_ntee_code` | numeric |  | n_unknown_no_ntee_code per 1,000 residents; blank if population is 0. | >= 0 |
| `group_all_nonprofits` | text |  | Desert classification for all placed organizations (including those with no NTEE code): quarters of poverty_rate_pct and per1k_all_nonprofits among areas with 500+ residents. Desert = poverty in top quarter and density in bottom quarter; over-concentration = the reverse; high need, many nonprofits = both in top quarter. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_all_nonprofits` | numeric |  | Gap score for all placed organizations (including those with no NTEE code): percentile rank of poverty_rate_pct minus percentile rank of per1k_all_nonprofits (each 0-100). Positive = more need than nonprofits (toward a desert); negative = more nonprofits than need. Blank for areas under 500 residents. | -100 to 100 |
| `group_people_serving_human_services_health` | text |  | Desert classification for people-serving preset (human services + health): quarters of poverty_rate_pct and per1k_people_serving_human_services_health among areas with 500+ residents. Desert = poverty in top quarter and density in bottom quarter; over-concentration = the reverse; high need, many nonprofits = both in top quarter. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_people_serving_human_services_health` | numeric |  | Gap score for people-serving preset (human services + health): percentile rank of poverty_rate_pct minus percentile rank of per1k_people_serving_human_services_health (each 0-100). Positive = more need than nonprofits (toward a desert); negative = more nonprofits than need. Blank for areas under 500 residents. | -100 to 100 |

## `view1_towns`

View 1 (nonprofit density vs. need) by town: population, poverty, income, student measures, nonprofits per 1,000 residents by type, desert classification and gap score for every type.

- **One row per:** Massachusetts city or town (county subdivision)
- **Key:** `town_geoid`
- **Source:** `data/outputs/view1_density_by_type/towns_by_type.csv` (Workstream 4 - View 1 density (Yeongchan Jang))
- **Scope:** MA only (final map and Demo Day scope); organizations from org_placement; 351 cities and towns
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `town_geoid` | text | yes | 10-digit county subdivision (city/town) GEOID. Primary key; keep as text. |  |
| `town` | text |  | City or town name from the Census county subdivision boundary file. |  |
| `population` | integer |  | ACS 2020-2024 5-year total population; ACS B01003 for the county subdivision. |  |
| `poverty_rate_pct` | numeric |  | Percent of people below the poverty line (ACS B17001: below poverty / poverty universe x 100). | 0 to 100 |
| `median_household_income` | numeric |  | ACS median household income in dollars (B19013); blank if suppressed. |  |
| `low_population_flag` | boolean |  | True if population is under 500; these areas are left out of the desert classification and gap score. |  |
| `college_area_flag` | boolean |  | True if college and graduate students are at least 30% of the people in poverty and population is 500+. Does not mean high poverty; read with poverty_rate_excl_students_pct. |  |
| `college_students` | integer |  | College undergraduate + graduate students, in and out of poverty (ACS B14006). |  |
| `student_share_of_poverty_pct` | numeric |  | College and graduate students as a percent of people below the poverty line (ACS B14006). | 0 to 100 |
| `poverty_rate_excl_students_pct` | numeric |  | Poverty rate after removing college and graduate students from both the poverty count and the population (ACS B14006). | 0 to 100 |
| `college_student_share_pct` | numeric |  | College and graduate students as a percent of the population 3 years and over (ACS B14006). | 0 to 100 |
| `n_all_nonprofits` | integer |  | Number of organizations placed in the area: all placed organizations (including those with no NTEE code). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_all_nonprofits` | numeric |  | n_all_nonprofits per 1,000 residents; blank if population is 0. | >= 0 |
| `n_people_serving_human_services_health` | integer |  | Number of organizations placed in the area: people-serving preset (human services + health). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_people_serving_human_services_health` | numeric |  | n_people_serving_human_services_health per 1,000 residents; blank if population is 0. | >= 0 |
| `n_human_services` | integer |  | Number of organizations placed in the area: human services (NTEE I, J, K, L, M, O, P). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_human_services` | numeric |  | n_human_services per 1,000 residents; blank if population is 0. | >= 0 |
| `n_health` | integer |  | Number of organizations placed in the area: health (NTEE E, F, G, H). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_health` | numeric |  | n_health per 1,000 residents; blank if population is 0. | >= 0 |
| `n_education` | integer |  | Number of organizations placed in the area: education (NTEE B). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_education` | numeric |  | n_education per 1,000 residents; blank if population is 0. | >= 0 |
| `n_arts_culture` | integer |  | Number of organizations placed in the area: arts & culture (NTEE A). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_arts_culture` | numeric |  | n_arts_culture per 1,000 residents; blank if population is 0. | >= 0 |
| `n_environment_animals` | integer |  | Number of organizations placed in the area: environment & animals (NTEE C, D). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_environment_animals` | numeric |  | n_environment_animals per 1,000 residents; blank if population is 0. | >= 0 |
| `n_recreation_sports` | integer |  | Number of organizations placed in the area: recreation & sports (NTEE N). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_recreation_sports` | numeric |  | n_recreation_sports per 1,000 residents; blank if population is 0. | >= 0 |
| `n_religion` | integer |  | Number of organizations placed in the area: religion (NTEE X). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_religion` | numeric |  | n_religion per 1,000 residents; blank if population is 0. | >= 0 |
| `n_community_philanthropy` | integer |  | Number of organizations placed in the area: community & philanthropy (NTEE S, T, W). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_community_philanthropy` | numeric |  | n_community_philanthropy per 1,000 residents; blank if population is 0. | >= 0 |
| `n_other` | integer |  | Number of organizations placed in the area: other (NTEE Q, R, U, V, Y, Z). Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_other` | numeric |  | n_other per 1,000 residents; blank if population is 0. | >= 0 |
| `n_unknown_no_ntee_code` | integer |  | Number of organizations placed in the area: organizations with no NTEE code. Counts use ne_placement_org.csv (Massachusetts rows). | >= 0 |
| `per1k_unknown_no_ntee_code` | numeric |  | n_unknown_no_ntee_code per 1,000 residents; blank if population is 0. | >= 0 |
| `group_all_nonprofits` | text |  | Desert classification for all placed organizations (including those with no NTEE code): quarters of poverty_rate_pct and per1k_all_nonprofits among areas with 500+ residents. Desert = poverty in top quarter and density in bottom quarter; over-concentration = the reverse; high need, many nonprofits = both in top quarter. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_all_nonprofits` | numeric |  | Gap score for all placed organizations (including those with no NTEE code): percentile rank of poverty_rate_pct minus percentile rank of per1k_all_nonprofits (each 0-100). Positive = more need than nonprofits (toward a desert); negative = more nonprofits than need. Blank for areas under 500 residents. | -100 to 100 |
| `group_people_serving_human_services_health` | text |  | Desert classification for people-serving preset (human services + health): quarters of poverty_rate_pct and per1k_people_serving_human_services_health among areas with 500+ residents. Desert = poverty in top quarter and density in bottom quarter; over-concentration = the reverse; high need, many nonprofits = both in top quarter. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_people_serving_human_services_health` | numeric |  | Gap score for people-serving preset (human services + health): percentile rank of poverty_rate_pct minus percentile rank of per1k_people_serving_human_services_health (each 0-100). Positive = more need than nonprofits (toward a desert); negative = more nonprofits than need. Blank for areas under 500 residents. | -100 to 100 |
| `group_human_services` | text |  | Desert classification for human services (NTEE I, J, K, L, M, O, P): quarters of poverty_rate_pct and per1k_human_services among areas with 500+ residents. Desert = poverty in top quarter and density in bottom quarter; over-concentration = the reverse; high need, many nonprofits = both in top quarter. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_human_services` | numeric |  | Gap score for human services (NTEE I, J, K, L, M, O, P): percentile rank of poverty_rate_pct minus percentile rank of per1k_human_services (each 0-100). Positive = more need than nonprofits (toward a desert); negative = more nonprofits than need. Blank for areas under 500 residents. | -100 to 100 |
| `group_health` | text |  | Desert classification for health (NTEE E, F, G, H): quarters of poverty_rate_pct and per1k_health among areas with 500+ residents. Desert = poverty in top quarter and density in bottom quarter; over-concentration = the reverse; high need, many nonprofits = both in top quarter. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_health` | numeric |  | Gap score for health (NTEE E, F, G, H): percentile rank of poverty_rate_pct minus percentile rank of per1k_health (each 0-100). Positive = more need than nonprofits (toward a desert); negative = more nonprofits than need. Blank for areas under 500 residents. | -100 to 100 |
| `group_education` | text |  | Desert classification for education (NTEE B): quarters of poverty_rate_pct and per1k_education among areas with 500+ residents. Desert = poverty in top quarter and density in bottom quarter; over-concentration = the reverse; high need, many nonprofits = both in top quarter. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_education` | numeric |  | Gap score for education (NTEE B): percentile rank of poverty_rate_pct minus percentile rank of per1k_education (each 0-100). Positive = more need than nonprofits (toward a desert); negative = more nonprofits than need. Blank for areas under 500 residents. | -100 to 100 |
| `group_arts_culture` | text |  | Desert classification for arts & culture (NTEE A): quarters of poverty_rate_pct and per1k_arts_culture among areas with 500+ residents. Desert = poverty in top quarter and density in bottom quarter; over-concentration = the reverse; high need, many nonprofits = both in top quarter. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_arts_culture` | numeric |  | Gap score for arts & culture (NTEE A): percentile rank of poverty_rate_pct minus percentile rank of per1k_arts_culture (each 0-100). Positive = more need than nonprofits (toward a desert); negative = more nonprofits than need. Blank for areas under 500 residents. | -100 to 100 |
| `group_environment_animals` | text |  | Desert classification for environment & animals (NTEE C, D): quarters of poverty_rate_pct and per1k_environment_animals among areas with 500+ residents. Desert = poverty in top quarter and density in bottom quarter; over-concentration = the reverse; high need, many nonprofits = both in top quarter. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_environment_animals` | numeric |  | Gap score for environment & animals (NTEE C, D): percentile rank of poverty_rate_pct minus percentile rank of per1k_environment_animals (each 0-100). Positive = more need than nonprofits (toward a desert); negative = more nonprofits than need. Blank for areas under 500 residents. | -100 to 100 |
| `group_recreation_sports` | text |  | Desert classification for recreation & sports (NTEE N): quarters of poverty_rate_pct and per1k_recreation_sports among areas with 500+ residents. Desert = poverty in top quarter and density in bottom quarter; over-concentration = the reverse; high need, many nonprofits = both in top quarter. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_recreation_sports` | numeric |  | Gap score for recreation & sports (NTEE N): percentile rank of poverty_rate_pct minus percentile rank of per1k_recreation_sports (each 0-100). Positive = more need than nonprofits (toward a desert); negative = more nonprofits than need. Blank for areas under 500 residents. | -100 to 100 |
| `group_religion` | text |  | Desert classification for religion (NTEE X): quarters of poverty_rate_pct and per1k_religion among areas with 500+ residents. Desert = poverty in top quarter and density in bottom quarter; over-concentration = the reverse; high need, many nonprofits = both in top quarter. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_religion` | numeric |  | Gap score for religion (NTEE X): percentile rank of poverty_rate_pct minus percentile rank of per1k_religion (each 0-100). Positive = more need than nonprofits (toward a desert); negative = more nonprofits than need. Blank for areas under 500 residents. | -100 to 100 |
| `group_community_philanthropy` | text |  | Desert classification for community & philanthropy (NTEE S, T, W): quarters of poverty_rate_pct and per1k_community_philanthropy among areas with 500+ residents. Desert = poverty in top quarter and density in bottom quarter; over-concentration = the reverse; high need, many nonprofits = both in top quarter. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_community_philanthropy` | numeric |  | Gap score for community & philanthropy (NTEE S, T, W): percentile rank of poverty_rate_pct minus percentile rank of per1k_community_philanthropy (each 0-100). Positive = more need than nonprofits (toward a desert); negative = more nonprofits than need. Blank for areas under 500 residents. | -100 to 100 |

## `view1_desert_summary_tracts`

View 1 summary by nonprofit type (tract level): how many tracts and residents are possible deserts or over-concentrated, and the quarter cut-offs used.

- **One row per:** nonprofit type (filter)
- **Key:** `filter`
- **Source:** `data/outputs/view1_density_by_type/desert_summary_tracts.csv` (Workstream 4 - View 1 density (Yeongchan Jang))
- **Scope:** MA only (final map and Demo Day scope); organizations from org_placement
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `filter` | text | yes | Nonprofit type (see view1_filter_definitions). |  |
| `desert_tracts` | integer |  | Number of tracts classed as possible nonprofit deserts. |  |
| `desert_residents` | integer |  | Residents living in those tracts. |  |
| `desert_per_1k` | numeric |  | Nonprofits of this type per 1,000 residents across all desert tracts combined. |  |
| `overconc_tracts` | integer |  | Number of tracts classed as possible over-concentration. |  |
| `overconc_residents` | integer |  | Residents living in those tracts. |  |
| `overconc_per_1k` | numeric |  | Nonprofits of this type per 1,000 residents across all over-concentrated tracts combined. |  |
| `poverty_cutoff_top_pct` | numeric |  | Poverty rate (%) at the top-quarter cut-off (high need). |  |
| `density_cutoff_bottom` | numeric |  | Nonprofits per 1,000 residents at the bottom-quarter cut-off. |  |
| `density_cutoff_top` | numeric |  | Nonprofits per 1,000 residents at the top-quarter cut-off. |  |
| `tracts_with_zero_pct` | numeric |  | Percent of tracts with no nonprofit of this type. |  |
| `desert_tracts_college_flagged` | integer |  | Desert tracts that also have college_area_flag = true. |  |

## `view1_desert_summary_towns`

View 1 summary by nonprofit type (town level): how many towns and residents are possible deserts or over-concentrated, and the quarter cut-offs used.

- **One row per:** nonprofit type (filter)
- **Key:** `filter`
- **Source:** `data/outputs/view1_density_by_type/desert_summary_towns.csv` (Workstream 4 - View 1 density (Yeongchan Jang))
- **Scope:** MA only (final map and Demo Day scope); organizations from org_placement
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `filter` | text | yes | Nonprofit type (see view1_filter_definitions). |  |
| `desert_towns` | integer |  | Number of towns classed as possible nonprofit deserts. |  |
| `desert_residents` | integer |  | Residents living in those towns. |  |
| `desert_per_1k` | numeric |  | Nonprofits of this type per 1,000 residents across all desert towns combined. |  |
| `overconc_towns` | integer |  | Number of towns classed as possible over-concentration. |  |
| `overconc_residents` | integer |  | Residents living in those towns. |  |
| `overconc_per_1k` | numeric |  | Nonprofits of this type per 1,000 residents across all over-concentrated towns combined. |  |
| `poverty_cutoff_top_pct` | numeric |  | Poverty rate (%) at the top-quarter cut-off (high need). |  |
| `density_cutoff_bottom` | numeric |  | Nonprofits per 1,000 residents at the bottom-quarter cut-off. |  |
| `density_cutoff_top` | numeric |  | Nonprofits per 1,000 residents at the top-quarter cut-off. |  |
| `towns_with_zero_pct` | numeric |  | Percent of towns with no nonprofit of this type. |  |
| `desert_towns_college_flagged` | integer |  | Desert towns that also have college_area_flag = true. |  |

## `view1_filter_definitions`

Nonprofit types (filters) used in Views 1 and 3: what each includes and which maps use it.

- **One row per:** nonprofit type (filter)
- **Key:** `filter`
- **Source:** `data/outputs/view1_density_by_type/filter_definitions.csv` (Workstream 4 - View 1 density (Yeongchan Jang))
- **Scope:** lookup
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `filter` | text | yes | Nonprofit type name. |  |
| `includes` | text |  | NTEE groups included. |  |
| `tract_map` | text |  | What the tract map shows for this type. |  |
| `town_map` | text |  | What the town map shows for this type. |  |

## `view3_tracts`

View 3 (nonprofit mix) by census tract: need group, and counts and share of each nonprofit type. One row per area, in the format agreed for the combined map.

- **One row per:** Massachusetts census tract
- **Key:** `final_tract_geoid`
- **Source:** `data/outputs/view3_nonprofit_mix/view3_tracts.csv` (Workstream 3 - View 3 nonprofit mix (Yunho Choi))
- **Scope:** MA only (final map and Demo Day scope); organizations from org_placement
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `final_tract_geoid` | text | yes | 11-digit census tract GEOID. Primary key; keep as text. |  |
| `tract_name` | text |  | Census tract name (from View 1 tracts_by_type). |  |
| `population` | integer |  | ACS 2020-2024 total population (from View 1). |  |
| `poverty_rate_pct` | numeric |  | ACS poverty rate (from View 1); need measure for need_group. | 0 to 100 |
| `median_household_income` | numeric |  | ACS median household income in dollars (from View 1); blank if suppressed. |  |
| `college_area_flag` | boolean |  | College or graduate students are 30%+ of people in poverty (from View 1). Flagged, not excluded. |  |
| `need_group` | text |  | Poverty quarters among areas with 500+ residents (same cut-off as View 1): High need = top quarter, Low need = bottom quarter. | High need, Middle, Low need, Low population (excluded) |
| `n_all_nonprofits` | integer |  | Organizations placed in the area (ne_placement_org via View 1), including those with no NTEE code. |  |
| `n_known` | integer |  | Organizations with an NTEE code (sum of the nine categories). |  |
| `n_human_services` | integer |  | Organizations in the NTEE category Human services (ntee_groups.py, same as View 1). |  |
| `n_health` | integer |  | Organizations in the NTEE category Health (ntee_groups.py, same as View 1). |  |
| `n_education` | integer |  | Organizations in the NTEE category Education (ntee_groups.py, same as View 1). |  |
| `n_arts_culture` | integer |  | Organizations in the NTEE category Arts & culture (ntee_groups.py, same as View 1). |  |
| `n_environment_animals` | integer |  | Organizations in the NTEE category Environment & animals (ntee_groups.py, same as View 1). |  |
| `n_recreation_sports` | integer |  | Organizations in the NTEE category Recreation & sports (ntee_groups.py, same as View 1). |  |
| `n_religion` | integer |  | Organizations in the NTEE category Religion (ntee_groups.py, same as View 1). |  |
| `n_community_philanthropy` | integer |  | Organizations in the NTEE category Community & philanthropy (ntee_groups.py, same as View 1). |  |
| `n_other` | integer |  | Organizations in the NTEE category Other (ntee_groups.py, same as View 1). |  |
| `n_unknown_no_ntee_code` | integer |  | Organizations with no NTEE code. |  |
| `share_human_services` | numeric |  | n_human_services / n_known x 100; blank if n_known = 0. | 0 to 100 |
| `share_health` | numeric |  | n_health / n_known x 100; blank if n_known = 0. | 0 to 100 |
| `share_education` | numeric |  | n_education / n_known x 100; blank if n_known = 0. | 0 to 100 |
| `share_arts_culture` | numeric |  | n_arts_culture / n_known x 100; blank if n_known = 0. | 0 to 100 |
| `share_environment_animals` | numeric |  | n_environment_animals / n_known x 100; blank if n_known = 0. | 0 to 100 |
| `share_recreation_sports` | numeric |  | n_recreation_sports / n_known x 100; blank if n_known = 0. | 0 to 100 |
| `share_religion` | numeric |  | n_religion / n_known x 100; blank if n_known = 0. | 0 to 100 |
| `share_community_philanthropy` | numeric |  | n_community_philanthropy / n_known x 100; blank if n_known = 0. | 0 to 100 |
| `share_other` | numeric |  | n_other / n_known x 100; blank if n_known = 0. | 0 to 100 |

## `view3_towns`

View 3 (nonprofit mix) by town: need group, and counts and share of each nonprofit type. One row per area, in the format agreed for the combined map.

- **One row per:** Massachusetts city or town
- **Key:** `town_geoid`
- **Source:** `data/outputs/view3_nonprofit_mix/view3_towns.csv` (Workstream 3 - View 3 nonprofit mix (Yunho Choi))
- **Scope:** MA only (final map and Demo Day scope); organizations from org_placement
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `town_geoid` | text | yes | 10-digit county subdivision (city/town) GEOID. Primary key; keep as text. |  |
| `town` | text |  | City or town name (from View 1 towns_by_type). |  |
| `population` | integer |  | ACS 2020-2024 total population (from View 1). |  |
| `poverty_rate_pct` | numeric |  | ACS poverty rate (from View 1); need measure for need_group. | 0 to 100 |
| `median_household_income` | numeric |  | ACS median household income in dollars (from View 1); blank if suppressed. |  |
| `college_area_flag` | boolean |  | College or graduate students are 30%+ of people in poverty (from View 1). Flagged, not excluded. |  |
| `need_group` | text |  | Poverty quarters among areas with 500+ residents (same cut-off as View 1): High need = top quarter, Low need = bottom quarter. | High need, Middle, Low need, Low population (excluded) |
| `n_all_nonprofits` | integer |  | Organizations placed in the area (ne_placement_org via View 1), including those with no NTEE code. |  |
| `n_known` | integer |  | Organizations with an NTEE code (sum of the nine categories). |  |
| `n_human_services` | integer |  | Organizations in the NTEE category Human services (ntee_groups.py, same as View 1). |  |
| `n_health` | integer |  | Organizations in the NTEE category Health (ntee_groups.py, same as View 1). |  |
| `n_education` | integer |  | Organizations in the NTEE category Education (ntee_groups.py, same as View 1). |  |
| `n_arts_culture` | integer |  | Organizations in the NTEE category Arts & culture (ntee_groups.py, same as View 1). |  |
| `n_environment_animals` | integer |  | Organizations in the NTEE category Environment & animals (ntee_groups.py, same as View 1). |  |
| `n_recreation_sports` | integer |  | Organizations in the NTEE category Recreation & sports (ntee_groups.py, same as View 1). |  |
| `n_religion` | integer |  | Organizations in the NTEE category Religion (ntee_groups.py, same as View 1). |  |
| `n_community_philanthropy` | integer |  | Organizations in the NTEE category Community & philanthropy (ntee_groups.py, same as View 1). |  |
| `n_other` | integer |  | Organizations in the NTEE category Other (ntee_groups.py, same as View 1). |  |
| `n_unknown_no_ntee_code` | integer |  | Organizations with no NTEE code. |  |
| `share_human_services` | numeric |  | n_human_services / n_known x 100; blank if n_known = 0. | 0 to 100 |
| `share_health` | numeric |  | n_health / n_known x 100; blank if n_known = 0. | 0 to 100 |
| `share_education` | numeric |  | n_education / n_known x 100; blank if n_known = 0. | 0 to 100 |
| `share_arts_culture` | numeric |  | n_arts_culture / n_known x 100; blank if n_known = 0. | 0 to 100 |
| `share_environment_animals` | numeric |  | n_environment_animals / n_known x 100; blank if n_known = 0. | 0 to 100 |
| `share_recreation_sports` | numeric |  | n_recreation_sports / n_known x 100; blank if n_known = 0. | 0 to 100 |
| `share_religion` | numeric |  | n_religion / n_known x 100; blank if n_known = 0. | 0 to 100 |
| `share_community_philanthropy` | numeric |  | n_community_philanthropy / n_known x 100; blank if n_known = 0. | 0 to 100 |
| `share_other` | numeric |  | n_other / n_known x 100; blank if n_known = 0. | 0 to 100 |

## `grants`

Every 990-PF grant made by a New England foundation, or made to a New England recipient, with the recipient EIN found by matching (exact Task 3 match, else fuzzy F1/F2/F3).

- **One row per:** grant line (foundation EIN + tax year + line number)
- **Key:** `filer_ein`, `tax_year`, `line_number`
- **Source:** `data/outputs/ne_matching/ne_grant_matches.csv` (Workstream 2 - matching & View 2 (Menahil Bakhat))
- **Scope:** grants from CT/MA/ME/NH/RI/VT foundations, plus grants to recipients in those states; tax years 2024-2025
- **Load mode:** {'replace_by': ['tax_year']}
- **Notes:** Match rates are computed from this table on every load (eligible = match_tier is not SET_ASIDE). 104 grant rows have negative amounts as filed; they are kept and counted in run_metrics (negative_amount_rows).

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `filer_ein` | text | yes | EIN of the foundation that made the grant (990-PF filer). Keep as text. |  |
| `tax_year` | smallint | yes | Tax year of the 990-PF filing. |  |
| `line_number` | text | yes | Grant line in the filing. filer_ein + tax_year + line_number is the primary key. |  |
| `filer_state` | text |  | Foundation's state from the 990-PF header. |  |
| `recipient_state` | text |  | Recipient state on the grant; if missing, the matched organization's state. |  |
| `recipient_ein` | text |  | Final recipient EIN (Task 3, else fuzzy); blank if unmatched. Keep as text. |  |
| `match_method` | text |  | How the EIN was found: Task 3 method, or fuzzy_f1 / fuzzy_f2 / fuzzy_f3. |  |
| `match_tier` | text |  | Grouped result used for match rates. | T3_VERIFIED, T3_NAME, T3_FLAGGED, MATCHED_F1, MATCHED_F2, MATCHED_F3, AMBIGUOUS, BELOW_THRESHOLD, NO_CANDIDATE, NOT_FUZZY_GOVERNMENT, NOT_FUZZY_ELIGIBLE, GOV_NAME_REVIEW, SET_ASIDE |
| `is_matched` | boolean |  | True if recipient_ein is filled. |  |
| `recipient_class` | text |  | Task 3 recipient class. | organization, government, individual, foreign, unspecified, unidentifiable |
| `amount` | numeric |  | Grant amount paid, in dollars (as filed; a few are negative). |  |

## `grant_passthrough`

Pass-through label for each grant: whether the recipient passes the money on to other grantees (donor-advised fund sponsor, community foundation, federated giving, public or private foundation) or is a direct recipient. Used by the View 2 pass-through toggle.

- **One row per:** grant line (same key as grants)
- **Key:** `filer_ein`, `tax_year`, `line_number`
- **Source:** `data/outputs/ne_matching/ne_grant_passthrough_labels.csv` (Workstream 2 - matching & View 2 (Menahil Bakhat))
- **Scope:** same grants as the grants table
- **Load mode:** {'replace_by': ['tax_year']}

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `filer_ein` | text | yes | EIN of the foundation that made the grant. Joins to grants. |  |
| `tax_year` | smallint | yes | Tax year of the 990-PF filing. Joins to grants. |  |
| `line_number` | text | yes | Grant line in the filing. Joins to grants. |  |
| `recipient_ntee` | text |  | Recipient's NTEE code from the IRS Business Master File; blank if not in the BMF. |  |
| `passthrough_type` | text |  | Whether the money passes through to other grantees (DAF sponsor, community foundation, federated giving such as United Way, public or private foundation) or goes to a direct recipient. | direct, daf_sponsor, community_foundation, federated_giving, public_foundation, private_foundation, unmatched |
| `is_passthrough` | boolean |  | True for every passthrough_type except direct and unmatched. |  |

## `grants_unmatched_breakdown`

Why grants from New England foundations did not get a recipient EIN, by reason and recipient class. Documents the unmatched share for the client.

- **One row per:** foundation state x reason x recipient class
- **Key:** `filer_state`, `category`, `recipient_class`
- **Source:** `data/outputs/ne_matching/ne_unmatched_breakdown.csv` (Workstream 2 - matching & View 2 (Menahil Bakhat))
- **Scope:** foundations in CT/MA/ME/NH/RI/VT
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `filer_state` | text | yes | Foundation state. | CT, MA, ME, NH, RI, VT |
| `category` | text | yes | Reason code (same values as grants.match_tier for unmatched rows, e.g. BELOW_THRESHOLD, NO_CANDIDATE, SET_ASIDE). |  |
| `label` | text |  | Plain-language reason. |  |
| `recipient_class` | text | yes | Task 3 recipient class. | organization, government, individual, foreign, unspecified, unidentifiable |
| `rows` | integer |  | Grant rows with this reason. | >= 0 |
| `dollars` | numeric |  | Grant dollars with this reason. |  |
| `pct_of_eligible_rows` | numeric |  | rows as a percent of the state's eligible grant rows. |  |

## `recipient_placement`

Census tract of every matched grant recipient registered in New England, by its IRS-registered address (reused from org_placement when the recipient files a 990 itself, else its BMF address geocoded, else ZIP fallback). View 2 places grant dollars with this table.

- **One row per:** recipient EIN
- **Key:** `recipient_ein`
- **Source:** `data/outputs/ne_recipient_placement/ne_recipient_placement.csv` (Workstream 3 - geocoding & View 3 (Yunho Choi))
- **Scope:** recipients registered in CT/MA/ME/NH/RI/VT; tax years 2024-2025
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `recipient_ein` | text | yes | 9-digit EIN of the grant recipient. Joins to grants.recipient_ein. |  |
| `state` | text |  | Recipient state: IRS-registered state (filer placement, else BMF); grant-record state only when the EIN has no registered address. | CT, MA, ME, NH, RI, VT |
| `n_grants` | integer |  | Number of matched grants to this recipient from New England foundations (tax years 2024-2025). | >= 0 |
| `total_amount` | numeric |  | Total matched grant dollars to this recipient. |  |
| `placement_method` | text |  | Same values and meaning as ne_placement_*. | tract_direct, tract_retry, zip_fallback_cluster, zip_fallback_area, unplaced |
| `placement_precision` | text |  | Precision of the final tract. | tract, zip_approx, none |
| `final_tract_geoid` | text |  | 11-digit census tract GEOID of the recipient's registered address (same conventions as ne_placement_*); blank if unplaced. |  |
| `final_county_fips` | text |  | 5-digit county FIPS; blank if unplaced. |  |
| `source` | text |  | Where the location came from: filer_placement = reused from ne_placement_org (recipient files a 990); bmf_geocode = BMF street address geocoded by Census; bmf_zip = BMF ZIP fallback; none = no location. | filer_placement, bmf_geocode, bmf_zip, none |
| `unplaced_reason` | text |  | Why the recipient is unplaced; blank if placed. | government_no_bmf, revoked_ein, unlisted_ein, no_address, zip_not_placeable |
| `census_match_status` | text |  | Census result for the BMF street address; blank if not sent (reused or no street address). | Match, No_Match, Tie |
| `latitude` | double precision |  | Census latitude of the BMF address (bmf_geocode rows only). |  |
| `longitude` | double precision |  | Census longitude of the BMF address (bmf_geocode rows only). |  |
| `zip5` | text |  | 5-digit ZIP from the BMF registered address; blank if not in BMF. |  |
| `main_match_method` | text |  | Most common EIN match method among this recipient's grants (from ne_grant_matches.csv). |  |

## `view2_tracts`

View 2 (where foundation money lands) by census tract: foundation grant dollars received per resident, with and without pass-through recipients, next to poverty and income. Money is placed at the recipient's registered address.

- **One row per:** Massachusetts census tract
- **Key:** `final_tract_geoid`
- **Source:** `data/outputs/view2_where_money_lands/view2_tracts.csv` (Workstream 2 - matching & View 2 (Menahil Bakhat))
- **Scope:** MA only (final map and Demo Day scope); latest tax year per foundation
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `final_tract_geoid` | text | yes | 11-digit census tract GEOID (state + county + tract). Primary key; keep as text. |  |
| `tract_name` | text |  | Census tract name, county and state (from View 1). |  |
| `population` | integer |  | ACS 2020-2024 total population (from View 1). | >= 0 |
| `poverty_rate_pct` | numeric |  | ACS poverty rate (from View 1); need measure for need_group. | 0 to 100 |
| `median_household_income` | numeric |  | ACS median household income in dollars (from View 1); blank if suppressed. |  |
| `need_group` | text |  | Poverty-rate group among areas with 500+ residents: top quarter, bottom quarter, the rest. | High need, Middle, Low need, Low population (excluded) |
| `income_group` | text |  | Median household income quarter among areas with 500+ residents. | Lowest income quarter, Second quarter, Third quarter, Highest income quarter, Low population (excluded) |
| `low_population_flag` | boolean |  | True if population is under 500 (from View 1). |  |
| `college_area_flag` | boolean |  | College or graduate students are 30%+ of people in poverty (from View 1). Flagged, not excluded. |  |
| `n_grants` | integer |  | Foundation grants (990-PF) received by recipients placed in this area, latest tax year per foundation. | >= 0 |
| `n_recipients` | integer |  | Distinct matched recipient EINs placed in this area. | >= 0 |
| `grant_dollars` | numeric |  | Foundation grant dollars received in this area, latest tax year per foundation. | >= 0 |
| `grant_dollars_per_resident` | numeric |  | Foundation grant dollars received per resident. | >= 0 |
| `grant_dollars_per_1k` | numeric |  | Foundation grant dollars received per 1,000 residents. | >= 0 |
| `grant_dollars_excl_passthrough` | numeric |  | grant_dollars minus dollars to DAF sponsors, community foundations, federated giving and other foundations. | >= 0 |
| `grant_dollars_per_resident_excl_passthrough` | numeric |  | grant_dollars_excl_passthrough per resident (View 2 toggle). | >= 0 |
| `grant_dollars_per_1k_excl_passthrough` | numeric |  | grant_dollars_excl_passthrough per 1,000 residents (View 2 toggle). | >= 0 |
| `passthrough_dollars` | numeric |  | Dollars to pass-through recipients (see ne_grant_passthrough_labels.csv). | >= 0 |
| `dollars_placed_by_zip` | numeric |  | Dollars placed only approximately by ZIP code (recipient placement zip_fallback_cluster / zip_fallback_area, or the grant ZIP for unmatched recipients). | >= 0 |
| `dollars_unmatched_recipient` | numeric |  | Dollars to recipients with no matched EIN, placed by the ZIP on the grant. | >= 0 |

## `view2_towns`

View 2 (where foundation money lands) by town: foundation grant dollars received per resident, with and without pass-through recipients, next to poverty and income. Money is placed at the recipient's registered address.

- **One row per:** Massachusetts city or town
- **Key:** `town_geoid`
- **Source:** `data/outputs/view2_where_money_lands/view2_towns.csv` (Workstream 2 - matching & View 2 (Menahil Bakhat))
- **Scope:** MA only (final map and Demo Day scope); latest tax year per foundation
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `town_geoid` | text | yes | 10-digit county subdivision (city or town) GEOID. Primary key; keep as text. |  |
| `town` | text |  | Town name (from View 1). |  |
| `population` | integer |  | ACS 2020-2024 total population (from View 1). | >= 0 |
| `poverty_rate_pct` | numeric |  | ACS poverty rate (from View 1); need measure for need_group. | 0 to 100 |
| `median_household_income` | numeric |  | ACS median household income in dollars (from View 1); blank if suppressed. |  |
| `need_group` | text |  | Poverty-rate group among areas with 500+ residents: top quarter, bottom quarter, the rest. | High need, Middle, Low need, Low population (excluded) |
| `income_group` | text |  | Median household income quarter among areas with 500+ residents. | Lowest income quarter, Second quarter, Third quarter, Highest income quarter, Low population (excluded) |
| `low_population_flag` | boolean |  | True if population is under 500 (from View 1). |  |
| `college_area_flag` | boolean |  | College or graduate students are 30%+ of people in poverty (from View 1). Flagged, not excluded. |  |
| `n_grants` | integer |  | Foundation grants (990-PF) received by recipients placed in this area, latest tax year per foundation. | >= 0 |
| `n_recipients` | integer |  | Distinct matched recipient EINs placed in this area. | >= 0 |
| `grant_dollars` | numeric |  | Foundation grant dollars received in this area, latest tax year per foundation. | >= 0 |
| `grant_dollars_per_resident` | numeric |  | Foundation grant dollars received per resident. | >= 0 |
| `grant_dollars_per_1k` | numeric |  | Foundation grant dollars received per 1,000 residents. | >= 0 |
| `grant_dollars_excl_passthrough` | numeric |  | grant_dollars minus dollars to DAF sponsors, community foundations, federated giving and other foundations. | >= 0 |
| `grant_dollars_per_resident_excl_passthrough` | numeric |  | grant_dollars_excl_passthrough per resident (View 2 toggle). | >= 0 |
| `grant_dollars_per_1k_excl_passthrough` | numeric |  | grant_dollars_excl_passthrough per 1,000 residents (View 2 toggle). | >= 0 |
| `passthrough_dollars` | numeric |  | Dollars to pass-through recipients (see ne_grant_passthrough_labels.csv). | >= 0 |
| `dollars_placed_by_zip` | numeric |  | Dollars placed only approximately by ZIP code (recipient placement zip_fallback_cluster / zip_fallback_area, or the grant ZIP for unmatched recipients). | >= 0 |
| `dollars_unmatched_recipient` | numeric |  | Dollars to recipients with no matched EIN, placed by the ZIP on the grant. | >= 0 |

## `view3_mix_summary_tracts`

View 3 summary (tract level): share of each nonprofit type in high-, middle- and low-need areas.

- **One row per:** need group x nonprofit type
- **Key:** `need_group`, `category`
- **Source:** `data/outputs/view3_nonprofit_mix/view3_mix_summary_tracts.csv` (Workstream 3 - geocoding & View 3 (Yunho Choi))
- **Scope:** MA only
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `need_group` | text | yes | Need group. | High need, Middle, Low need |
| `category` | text | yes | NTEE category. | Human services, Health, Education, Arts & culture, Environment & animals, Recreation & sports, Religion, Community & philanthropy, Other, Unknown (no NTEE code) |
| `organizations` | integer |  | Organizations in this need group and category. | >= 0 |
| `residents` | integer |  | Total residents in the need group. | >= 0 |
| `per_1k_residents` | numeric |  | organizations / residents x 1,000 (pooled; pulled up by downtown HQ tracts, so not used for the main chart). | >= 0 |
| `share_of_known_pct` | numeric |  | Share of organizations with an NTEE code in this category; blank for Unknown. | 0 to 100 |
| `share_of_all_pct` | numeric |  | Share of all organizations (including Unknown) in this category. | 0 to 100 |

## `view3_mix_summary_towns`

View 3 summary (town level): share of each nonprofit type in high-, middle- and low-need areas.

- **One row per:** need group x nonprofit type
- **Key:** `need_group`, `category`
- **Source:** `data/outputs/view3_nonprofit_mix/view3_mix_summary_towns.csv` (Workstream 3 - geocoding & View 3 (Yunho Choi))
- **Scope:** MA only
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `need_group` | text | yes | Need group. | High need, Middle, Low need |
| `category` | text | yes | NTEE category. | Human services, Health, Education, Arts & culture, Environment & animals, Recreation & sports, Religion, Community & philanthropy, Other, Unknown (no NTEE code) |
| `organizations` | integer |  | Organizations in this need group and category. | >= 0 |
| `residents` | integer |  | Total residents in the need group. | >= 0 |
| `per_1k_residents` | numeric |  | organizations / residents x 1,000 (pooled; pulled up by downtown HQ tracts, so not used for the main chart). | >= 0 |
| `share_of_known_pct` | numeric |  | Share of organizations with an NTEE code in this category; blank for Unknown. | 0 to 100 |
| `share_of_all_pct` | numeric |  | Share of all organizations (including Unknown) in this category. | 0 to 100 |

## `view3_presence_summary_tracts`

View 3 summary (tract level): share of areas with at least one nonprofit of each type (the main View 3 measure).

- **One row per:** need group x nonprofit type
- **Key:** `need_group`, `category`
- **Source:** `data/outputs/view3_nonprofit_mix/view3_presence_summary_tracts.csv` (Workstream 3 - geocoding & View 3 (Yunho Choi))
- **Scope:** MA only
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `need_group` | text | yes | Need group. | High need, Middle, Low need |
| `category` | text | yes | All nonprofits or an NTEE category. | All nonprofits, Human services, Health, Education, Arts & culture, Environment & animals, Recreation & sports, Religion, Community & philanthropy, Other |
| `areas` | integer |  | Number of tracts (or towns) in the need group. | >= 0 |
| `areas_with_any` | integer |  | Areas with at least one organization of this category. | >= 0 |
| `pct_areas_with_any` | numeric |  | areas_with_any / areas x 100 (main View 3 measure; not affected by downtown HQ clusters). | 0 to 100 |

## `view3_presence_summary_towns`

View 3 summary (town level): share of areas with at least one nonprofit of each type (the main View 3 measure).

- **One row per:** need group x nonprofit type
- **Key:** `need_group`, `category`
- **Source:** `data/outputs/view3_nonprofit_mix/view3_presence_summary_towns.csv` (Workstream 3 - geocoding & View 3 (Yunho Choi))
- **Scope:** MA only
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `need_group` | text | yes | Need group. | High need, Middle, Low need |
| `category` | text | yes | All nonprofits or an NTEE category. | All nonprofits, Human services, Health, Education, Arts & culture, Environment & animals, Recreation & sports, Religion, Community & philanthropy, Other |
| `areas` | integer |  | Number of tracts (or towns) in the need group. | >= 0 |
| `areas_with_any` | integer |  | Areas with at least one organization of this category. | >= 0 |
| `pct_areas_with_any` | numeric |  | areas_with_any / areas x 100 (main View 3 measure; not affected by downtown HQ clusters). | 0 to 100 |

## Run log tables

| Table | One row per | Use |
|---|---|---|
| `pipeline_runs` | pipeline run | When it ran, status, Airflow run ID, code version, error |
| `run_metrics` | run × step × table × metric × dimension | Row counts, check results, placement and match rates per run, so changes between IRS refreshes are visible |
| `data_dictionary` | table × column | This dictionary, inside Postgres |
| `table_catalog` | table | Description, grain, key, source, owner, last load |
