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

## `ntee_category_map`

How NTEE major-group letters are grouped into the nonprofit categories used in the views.

- **One row per:** NTEE major-group letter
- **Key:** `ntee_letter`
- **Source:** `data/outputs/ntee_categories/ntee_category_map.csv` (Workstream 4 - View 1 density (Yeongchan Jang))
- **Scope:** national lookup
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `ntee_letter` | text | yes | NTEE major-group letter (first letter of the NTEE code). |  |
| `category` | text |  | Map category the letter belongs to. | Human services, Health, Education, Arts & culture, Environment & animals, Recreation & sports, Religion, Community & philanthropy, Other |
| `category_description` | text |  | What the category includes, with NTEE letters. |  |

## `org_ntee`

NTEE code and nonprofit category for every New England organization, from the IRS Business Master File.

- **One row per:** organization (EIN)
- **Key:** `ein`
- **Source:** `data/outputs/ntee_categories/ne_org_ntee_categories.csv` (Workstream 4 - View 1 density (Yeongchan Jang))
- **Scope:** CT, MA, ME, NH, RI, VT; same organizations as org_placement
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `ein` | text | yes | Organization EIN, 9 digits with leading zeros. Joins to org_placement. |  |
| `ntee_cd` | text |  | NTEE code from the IRS Business Master File (NTEE_CD). Null if the BMF has none. |  |
| `ntee_letter` | text |  | First letter of ntee_cd (NTEE major group). Joins to ntee_category_map. |  |
| `category` | text |  | Nonprofit type from the NTEE major-group letter (see ntee_category_map); 'Unknown (no NTEE code)' if missing. | Human services, Health, Education, Arts & culture, Environment & animals, Recreation & sports, Religion, Community & philanthropy, Other, Unknown (no NTEE code) |
| `subsection` | text |  | IRS BMF SUBSECTION code (e.g. 03 = 501(c)(3)). |  |
| `foundation_code` | text |  | IRS BMF FOUNDATION code (public charity vs. private foundation type). |  |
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
| `ein` | text | yes | Organization EIN. Joins to org_placement and org_ntee. |  |
| `town_geoid` | text |  | 10-digit town GEOID (Census county subdivision: state + county + county subdivision). |  |
| `town` | text |  | Town (Massachusetts city or town) name from the Census county subdivision file. |  |
| `town_method` | text |  | How the town was assigned: point_in_town = geocoded point inside the town boundary; nearest_town = point just outside any boundary (e.g. shoreline); zip_largest_overlap = ZIP fallback, town covering most of the ZIP; tract_center = ZIP with no ZCTA, center of the assigned tract. | point_in_town, nearest_town, zip_largest_overlap, tract_center |

## `view1_tracts`

View 1 (nonprofit density vs. need) by census tract: population, poverty, income, student measures, nonprofits per 1,000 residents by type, desert classification and gap score.

- **One row per:** Massachusetts census tract
- **Key:** `final_tract_geoid`
- **Source:** `data/outputs/view1_density_by_type/tracts_by_type.csv` (Workstream 4 - View 1 density (Yeongchan Jang))
- **Scope:** MA only (final map and Demo Day scope); organizations from org_placement
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `final_tract_geoid` | text | yes | 11-digit census tract GEOID (state + county + tract). Joins to org_placement and ACS. |  |
| `tract_name` | text |  | Census tract name, county and state (ACS NAME). |  |
| `county_fips` | text |  | 5-digit county FIPS. |  |
| `population` | integer |  | ACS 2020-2024 5-year total population (B01003). |  |
| `poverty_rate_pct` | numeric |  | Percent of people below the poverty line (ACS B17001: below poverty / poverty universe x 100). |  |
| `median_household_income` | numeric |  | ACS median household income, dollars (B19013). |  |
| `median_age` | numeric |  | ACS median age (B01002). |  |
| `low_population_flag` | boolean |  | True if population is under 500; these areas are left out of the desert classification and gap score. |  |
| `college_area_flag` | boolean |  | True if college/graduate students are at least 30% of people in poverty and population is 500+. Does not mean high poverty; read with poverty_rate_excl_students_pct. |  |
| `college_students` | integer |  | College undergraduate + graduate students, in and out of poverty (ACS B14006). |  |
| `student_share_of_poverty_pct` | numeric |  | College and graduate students as a percent of people below the poverty line (ACS B14006). |  |
| `poverty_rate_excl_students_pct` | numeric |  | Poverty rate after removing college and graduate students from both the poverty count and the population (ACS B14006). |  |
| `college_student_share_pct` | numeric |  | College and graduate students as a percent of the population 3 years and over (ACS B14006). |  |
| `n_all_nonprofits` | integer |  | Number of all nonprofits placed in the area. |  |
| `per1k_all_nonprofits` | numeric |  | n_all_nonprofits per 1,000 residents. |  |
| `n_people_serving_human_services_health` | integer |  | Number of people-serving nonprofits (human services + health) placed in the area. |  |
| `per1k_people_serving_human_services_health` | numeric |  | n_people_serving_human_services_health per 1,000 residents. |  |
| `n_human_services` | integer |  | Number of human services nonprofits placed in the area. |  |
| `per1k_human_services` | numeric |  | n_human_services per 1,000 residents. |  |
| `n_health` | integer |  | Number of health nonprofits placed in the area. |  |
| `per1k_health` | numeric |  | n_health per 1,000 residents. |  |
| `n_education` | integer |  | Number of education nonprofits placed in the area. |  |
| `per1k_education` | numeric |  | n_education per 1,000 residents. |  |
| `n_arts_culture` | integer |  | Number of arts & culture nonprofits placed in the area. |  |
| `per1k_arts_culture` | numeric |  | n_arts_culture per 1,000 residents. |  |
| `n_environment_animals` | integer |  | Number of environment & animals nonprofits placed in the area. |  |
| `per1k_environment_animals` | numeric |  | n_environment_animals per 1,000 residents. |  |
| `n_recreation_sports` | integer |  | Number of recreation & sports nonprofits placed in the area. |  |
| `per1k_recreation_sports` | numeric |  | n_recreation_sports per 1,000 residents. |  |
| `n_religion` | integer |  | Number of religion nonprofits placed in the area. |  |
| `per1k_religion` | numeric |  | n_religion per 1,000 residents. |  |
| `n_community_philanthropy` | integer |  | Number of community & philanthropy nonprofits placed in the area. |  |
| `per1k_community_philanthropy` | numeric |  | n_community_philanthropy per 1,000 residents. |  |
| `n_other` | integer |  | Number of nonprofits in other NTEE groups (Q, R, U, V, Y, Z) placed in the area. |  |
| `per1k_other` | numeric |  | n_other per 1,000 residents. |  |
| `n_unknown_no_ntee_code` | integer |  | Number of nonprofits with no NTEE code placed in the area. |  |
| `per1k_unknown_no_ntee_code` | numeric |  | n_unknown_no_ntee_code per 1,000 residents. |  |
| `group_all_nonprofits` | text |  | Desert classification for all nonprofits: top quarter of poverty rate AND bottom quarter of per1k_all_nonprofits = Possible nonprofit desert; bottom poverty quarter AND top density quarter = Possible over-concentration; top quarter on both = High need, many nonprofits. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_all_nonprofits` | numeric |  | Gap score for all nonprofits: percentile rank of poverty rate minus percentile rank of per1k_all_nonprofits (each 0-100), so -100 to 100. Positive = more need than nonprofits; negative = more nonprofits than need. Null for areas under 500 residents. |  |
| `group_people_serving_human_services_health` | text |  | Desert classification for people-serving nonprofits (human services + health): top quarter of poverty rate AND bottom quarter of per1k_people_serving_human_services_health = Possible nonprofit desert; bottom poverty quarter AND top density quarter = Possible over-concentration; top quarter on both = High need, many nonprofits. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_people_serving_human_services_health` | numeric |  | Gap score for people-serving nonprofits (human services + health): percentile rank of poverty rate minus percentile rank of per1k_people_serving_human_services_health (each 0-100), so -100 to 100. Positive = more need than nonprofits; negative = more nonprofits than need. Null for areas under 500 residents. |  |

## `view1_towns`

View 1 (nonprofit density vs. need) by town: population, poverty, income, student measures, nonprofits per 1,000 residents by type, desert classification and gap score for every type.

- **One row per:** Massachusetts city or town (county subdivision)
- **Key:** `town_geoid`
- **Source:** `data/outputs/view1_density_by_type/towns_by_type.csv` (Workstream 4 - View 1 density (Yeongchan Jang))
- **Scope:** MA only (final map and Demo Day scope); organizations from org_placement; 351 cities and towns
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `town_geoid` | text | yes | 10-digit town GEOID (Census county subdivision: state + county + county subdivision). |  |
| `town` | text |  | Town (Massachusetts city or town) name. |  |
| `population` | integer |  | ACS 2020-2024 5-year total population (B01003, county subdivision). |  |
| `poverty_rate_pct` | numeric |  | Percent of people below the poverty line (ACS B17001: below poverty / poverty universe x 100). |  |
| `median_household_income` | numeric |  | ACS median household income, dollars (B19013). |  |
| `low_population_flag` | boolean |  | True if population is under 500; these areas are left out of the desert classification and gap score. |  |
| `college_area_flag` | boolean |  | True if college/graduate students are at least 30% of people in poverty and population is 500+. Does not mean high poverty; read with poverty_rate_excl_students_pct. |  |
| `college_students` | integer |  | College undergraduate + graduate students, in and out of poverty (ACS B14006). |  |
| `student_share_of_poverty_pct` | numeric |  | College and graduate students as a percent of people below the poverty line (ACS B14006). |  |
| `poverty_rate_excl_students_pct` | numeric |  | Poverty rate after removing college and graduate students from both the poverty count and the population (ACS B14006). |  |
| `college_student_share_pct` | numeric |  | College and graduate students as a percent of the population 3 years and over (ACS B14006). |  |
| `n_all_nonprofits` | integer |  | Number of all nonprofits placed in the area. |  |
| `per1k_all_nonprofits` | numeric |  | n_all_nonprofits per 1,000 residents. |  |
| `n_people_serving_human_services_health` | integer |  | Number of people-serving nonprofits (human services + health) placed in the area. |  |
| `per1k_people_serving_human_services_health` | numeric |  | n_people_serving_human_services_health per 1,000 residents. |  |
| `n_human_services` | integer |  | Number of human services nonprofits placed in the area. |  |
| `per1k_human_services` | numeric |  | n_human_services per 1,000 residents. |  |
| `n_health` | integer |  | Number of health nonprofits placed in the area. |  |
| `per1k_health` | numeric |  | n_health per 1,000 residents. |  |
| `n_education` | integer |  | Number of education nonprofits placed in the area. |  |
| `per1k_education` | numeric |  | n_education per 1,000 residents. |  |
| `n_arts_culture` | integer |  | Number of arts & culture nonprofits placed in the area. |  |
| `per1k_arts_culture` | numeric |  | n_arts_culture per 1,000 residents. |  |
| `n_environment_animals` | integer |  | Number of environment & animals nonprofits placed in the area. |  |
| `per1k_environment_animals` | numeric |  | n_environment_animals per 1,000 residents. |  |
| `n_recreation_sports` | integer |  | Number of recreation & sports nonprofits placed in the area. |  |
| `per1k_recreation_sports` | numeric |  | n_recreation_sports per 1,000 residents. |  |
| `n_religion` | integer |  | Number of religion nonprofits placed in the area. |  |
| `per1k_religion` | numeric |  | n_religion per 1,000 residents. |  |
| `n_community_philanthropy` | integer |  | Number of community & philanthropy nonprofits placed in the area. |  |
| `per1k_community_philanthropy` | numeric |  | n_community_philanthropy per 1,000 residents. |  |
| `n_other` | integer |  | Number of nonprofits in other NTEE groups (Q, R, U, V, Y, Z) placed in the area. |  |
| `per1k_other` | numeric |  | n_other per 1,000 residents. |  |
| `n_unknown_no_ntee_code` | integer |  | Number of nonprofits with no NTEE code placed in the area. |  |
| `per1k_unknown_no_ntee_code` | numeric |  | n_unknown_no_ntee_code per 1,000 residents. |  |
| `group_all_nonprofits` | text |  | Desert classification for all nonprofits: top quarter of poverty rate AND bottom quarter of per1k_all_nonprofits = Possible nonprofit desert; bottom poverty quarter AND top density quarter = Possible over-concentration; top quarter on both = High need, many nonprofits. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_all_nonprofits` | numeric |  | Gap score for all nonprofits: percentile rank of poverty rate minus percentile rank of per1k_all_nonprofits (each 0-100), so -100 to 100. Positive = more need than nonprofits; negative = more nonprofits than need. Null for areas under 500 residents. |  |
| `group_people_serving_human_services_health` | text |  | Desert classification for people-serving nonprofits (human services + health): top quarter of poverty rate AND bottom quarter of per1k_people_serving_human_services_health = Possible nonprofit desert; bottom poverty quarter AND top density quarter = Possible over-concentration; top quarter on both = High need, many nonprofits. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_people_serving_human_services_health` | numeric |  | Gap score for people-serving nonprofits (human services + health): percentile rank of poverty rate minus percentile rank of per1k_people_serving_human_services_health (each 0-100), so -100 to 100. Positive = more need than nonprofits; negative = more nonprofits than need. Null for areas under 500 residents. |  |
| `group_human_services` | text |  | Desert classification for human services nonprofits: top quarter of poverty rate AND bottom quarter of per1k_human_services = Possible nonprofit desert; bottom poverty quarter AND top density quarter = Possible over-concentration; top quarter on both = High need, many nonprofits. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_human_services` | numeric |  | Gap score for human services nonprofits: percentile rank of poverty rate minus percentile rank of per1k_human_services (each 0-100), so -100 to 100. Positive = more need than nonprofits; negative = more nonprofits than need. Null for areas under 500 residents. |  |
| `group_health` | text |  | Desert classification for health nonprofits: top quarter of poverty rate AND bottom quarter of per1k_health = Possible nonprofit desert; bottom poverty quarter AND top density quarter = Possible over-concentration; top quarter on both = High need, many nonprofits. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_health` | numeric |  | Gap score for health nonprofits: percentile rank of poverty rate minus percentile rank of per1k_health (each 0-100), so -100 to 100. Positive = more need than nonprofits; negative = more nonprofits than need. Null for areas under 500 residents. |  |
| `group_education` | text |  | Desert classification for education nonprofits: top quarter of poverty rate AND bottom quarter of per1k_education = Possible nonprofit desert; bottom poverty quarter AND top density quarter = Possible over-concentration; top quarter on both = High need, many nonprofits. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_education` | numeric |  | Gap score for education nonprofits: percentile rank of poverty rate minus percentile rank of per1k_education (each 0-100), so -100 to 100. Positive = more need than nonprofits; negative = more nonprofits than need. Null for areas under 500 residents. |  |
| `group_arts_culture` | text |  | Desert classification for arts & culture nonprofits: top quarter of poverty rate AND bottom quarter of per1k_arts_culture = Possible nonprofit desert; bottom poverty quarter AND top density quarter = Possible over-concentration; top quarter on both = High need, many nonprofits. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_arts_culture` | numeric |  | Gap score for arts & culture nonprofits: percentile rank of poverty rate minus percentile rank of per1k_arts_culture (each 0-100), so -100 to 100. Positive = more need than nonprofits; negative = more nonprofits than need. Null for areas under 500 residents. |  |
| `group_environment_animals` | text |  | Desert classification for environment & animals nonprofits: top quarter of poverty rate AND bottom quarter of per1k_environment_animals = Possible nonprofit desert; bottom poverty quarter AND top density quarter = Possible over-concentration; top quarter on both = High need, many nonprofits. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_environment_animals` | numeric |  | Gap score for environment & animals nonprofits: percentile rank of poverty rate minus percentile rank of per1k_environment_animals (each 0-100), so -100 to 100. Positive = more need than nonprofits; negative = more nonprofits than need. Null for areas under 500 residents. |  |
| `group_recreation_sports` | text |  | Desert classification for recreation & sports nonprofits: top quarter of poverty rate AND bottom quarter of per1k_recreation_sports = Possible nonprofit desert; bottom poverty quarter AND top density quarter = Possible over-concentration; top quarter on both = High need, many nonprofits. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_recreation_sports` | numeric |  | Gap score for recreation & sports nonprofits: percentile rank of poverty rate minus percentile rank of per1k_recreation_sports (each 0-100), so -100 to 100. Positive = more need than nonprofits; negative = more nonprofits than need. Null for areas under 500 residents. |  |
| `group_religion` | text |  | Desert classification for religion nonprofits: top quarter of poverty rate AND bottom quarter of per1k_religion = Possible nonprofit desert; bottom poverty quarter AND top density quarter = Possible over-concentration; top quarter on both = High need, many nonprofits. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_religion` | numeric |  | Gap score for religion nonprofits: percentile rank of poverty rate minus percentile rank of per1k_religion (each 0-100), so -100 to 100. Positive = more need than nonprofits; negative = more nonprofits than need. Null for areas under 500 residents. |  |
| `group_community_philanthropy` | text |  | Desert classification for community & philanthropy nonprofits: top quarter of poverty rate AND bottom quarter of per1k_community_philanthropy = Possible nonprofit desert; bottom poverty quarter AND top density quarter = Possible over-concentration; top quarter on both = High need, many nonprofits. | Possible nonprofit desert, Possible over-concentration, High need, many nonprofits, Other, Low population (excluded) |
| `gap_community_philanthropy` | numeric |  | Gap score for community & philanthropy nonprofits: percentile rank of poverty rate minus percentile rank of per1k_community_philanthropy (each 0-100), so -100 to 100. Positive = more need than nonprofits; negative = more nonprofits than need. Null for areas under 500 residents. |  |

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
| `final_tract_geoid` | text | yes | 11-digit census tract GEOID (state + county + tract). Joins to org_placement and ACS. |  |
| `tract_name` | text |  | Census tract name, county and state. |  |
| `population` | integer |  | ACS 2020-2024 5-year total population (B01003). |  |
| `poverty_rate_pct` | numeric |  | Percent of people below the poverty line (ACS B17001: below poverty / poverty universe x 100). |  |
| `median_household_income` | numeric |  | ACS median household income, dollars (B19013). |  |
| `college_area_flag` | boolean |  | Same as View 1 (see view1_tracts). |  |
| `need_group` | text |  | Poverty-rate group for areas with 500+ residents: High need = top quarter of poverty rate (tracts 14.2%+), Low need = bottom quarter (tracts 4.3% or less), Middle = the rest. Same cut-off as View 1. | High need, Middle, Low need, Low population (excluded) |
| `n_all_nonprofits` | integer |  | All nonprofits placed in the area (same count as View 1). |  |
| `n_known` | integer |  | Nonprofits with an NTEE code (denominator for the share_* columns). |  |
| `n_human_services` | integer |  | Number of human services nonprofits in the area. |  |
| `n_health` | integer |  | Number of health nonprofits in the area. |  |
| `n_education` | integer |  | Number of education nonprofits in the area. |  |
| `n_arts_culture` | integer |  | Number of arts & culture nonprofits in the area. |  |
| `n_environment_animals` | integer |  | Number of environment & animals nonprofits in the area. |  |
| `n_recreation_sports` | integer |  | Number of recreation & sports nonprofits in the area. |  |
| `n_religion` | integer |  | Number of religion nonprofits in the area. |  |
| `n_community_philanthropy` | integer |  | Number of community & philanthropy nonprofits in the area. |  |
| `n_other` | integer |  | Number of nonprofits in other NTEE groups (Q, R, U, V, Y, Z) in the area. |  |
| `n_unknown_no_ntee_code` | integer |  | Number of nonprofits with no NTEE code in the area. |  |
| `share_human_services` | numeric |  | Human services nonprofits as a percent of n_known (nonprofit mix). |  |
| `share_health` | numeric |  | Health nonprofits as a percent of n_known (nonprofit mix). |  |
| `share_education` | numeric |  | Education nonprofits as a percent of n_known (nonprofit mix). |  |
| `share_arts_culture` | numeric |  | Arts & culture nonprofits as a percent of n_known (nonprofit mix). |  |
| `share_environment_animals` | numeric |  | Environment & animals nonprofits as a percent of n_known (nonprofit mix). |  |
| `share_recreation_sports` | numeric |  | Recreation & sports nonprofits as a percent of n_known (nonprofit mix). |  |
| `share_religion` | numeric |  | Religion nonprofits as a percent of n_known (nonprofit mix). |  |
| `share_community_philanthropy` | numeric |  | Community & philanthropy nonprofits as a percent of n_known (nonprofit mix). |  |
| `share_other` | numeric |  | Nonprofits in other ntee groups (q, r, u, v, y, z) as a percent of n_known (nonprofit mix). |  |

## `view3_towns`

View 3 (nonprofit mix) by town: need group, and counts and share of each nonprofit type. One row per area, in the format agreed for the combined map.

- **One row per:** Massachusetts city or town
- **Key:** `town_geoid`
- **Source:** `data/outputs/view3_nonprofit_mix/view3_towns.csv` (Workstream 3 - View 3 nonprofit mix (Yunho Choi))
- **Scope:** MA only (final map and Demo Day scope); organizations from org_placement
- **Load mode:** replace_all

| Column | Type | Key | Description | Allowed values |
|---|---|---|---|---|
| `town_geoid` | text | yes | 10-digit town GEOID (Census county subdivision: state + county + county subdivision). |  |
| `town` | text |  | Town name. |  |
| `population` | integer |  | ACS 2020-2024 5-year total population (B01003, county subdivision). |  |
| `poverty_rate_pct` | numeric |  | Percent of people below the poverty line (ACS B17001: below poverty / poverty universe x 100). |  |
| `median_household_income` | numeric |  | ACS median household income, dollars (B19013). |  |
| `college_area_flag` | boolean |  | Same as View 1 (see view1_tracts). |  |
| `need_group` | text |  | Poverty-rate group for areas with 500+ residents: High need = top quarter of poverty rate (tracts 14.2%+), Low need = bottom quarter (tracts 4.3% or less), Middle = the rest. Same cut-off as View 1. | High need, Middle, Low need, Low population (excluded) |
| `n_all_nonprofits` | integer |  | All nonprofits placed in the area (same count as View 1). |  |
| `n_known` | integer |  | Nonprofits with an NTEE code (denominator for the share_* columns). |  |
| `n_human_services` | integer |  | Number of human services nonprofits in the area. |  |
| `n_health` | integer |  | Number of health nonprofits in the area. |  |
| `n_education` | integer |  | Number of education nonprofits in the area. |  |
| `n_arts_culture` | integer |  | Number of arts & culture nonprofits in the area. |  |
| `n_environment_animals` | integer |  | Number of environment & animals nonprofits in the area. |  |
| `n_recreation_sports` | integer |  | Number of recreation & sports nonprofits in the area. |  |
| `n_religion` | integer |  | Number of religion nonprofits in the area. |  |
| `n_community_philanthropy` | integer |  | Number of community & philanthropy nonprofits in the area. |  |
| `n_other` | integer |  | Number of nonprofits in other NTEE groups (Q, R, U, V, Y, Z) in the area. |  |
| `n_unknown_no_ntee_code` | integer |  | Number of nonprofits with no NTEE code in the area. |  |
| `share_human_services` | numeric |  | Human services nonprofits as a percent of n_known (nonprofit mix). |  |
| `share_health` | numeric |  | Health nonprofits as a percent of n_known (nonprofit mix). |  |
| `share_education` | numeric |  | Education nonprofits as a percent of n_known (nonprofit mix). |  |
| `share_arts_culture` | numeric |  | Arts & culture nonprofits as a percent of n_known (nonprofit mix). |  |
| `share_environment_animals` | numeric |  | Environment & animals nonprofits as a percent of n_known (nonprofit mix). |  |
| `share_recreation_sports` | numeric |  | Recreation & sports nonprofits as a percent of n_known (nonprofit mix). |  |
| `share_religion` | numeric |  | Religion nonprofits as a percent of n_known (nonprofit mix). |  |
| `share_community_philanthropy` | numeric |  | Community & philanthropy nonprofits as a percent of n_known (nonprofit mix). |  |
| `share_other` | numeric |  | Nonprofits in other ntee groups (q, r, u, v, y, z) as a percent of n_known (nonprofit mix). |  |

## Run log tables

| Table | One row per | Use |
|---|---|---|
| `pipeline_runs` | pipeline run | When it ran, status, Airflow run ID, code version, error |
| `run_metrics` | run × step × table × metric × dimension | Row counts, check results, placement and match rates per run, so changes between IRS refreshes are visible |
| `data_dictionary` | table × column | This dictionary, inside Postgres |
| `table_catalog` | table | Description, grain, key, source, owner, last load |
