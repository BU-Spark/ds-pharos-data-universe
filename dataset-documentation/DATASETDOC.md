# Dataset Documentation: Pharos Intelligence, Extend the Data Universe (Fall 2026)

## Project Information

Project Name

Pharos Intelligence: Extend the Data Universe

GitHub Repository

https://github.com/BU-Spark/ds-pharos-data-universe

Google Drive Folder

Pharos Intelligence: Extend The Data Universe (Spark! shared drive): https://drive.google.com/drive/folders/1TfV2TNIWSBpRAIn40I11R0AYD8RDkERr

Cleaned and generated data is stored in Data/outputs/, with one subfolder per pipeline step. Raw inputs and reference files are stored in Data/raw/.

Project Overview

Pharos Intelligence maintains a national Postgres database built from IRS Form 990, 990-EZ and 990-PF filings. A 990 describes an organization's finances, but it does not describe the community the organization serves. This project extends the Pharos data by joining U.S. Census American Community Survey (ACS) data onto the 990 data. The join is made through location, by geocoding filer addresses to Census tracts with a ZIP code fallback, and through EIN matching, by linking private foundation grant recipients, who are usually reported by name only, to their EINs.

The project had three goals. The first was to build a repeatable pipeline that places nonprofits in Census geography and joins ACS community indicators. The second was to match 990-PF grant recipients to EINs and document the achieved match rates, along with where matching breaks down (individuals, foreign recipients, government entities, and missing or ambiguous names). The third was to produce descriptive views made possible by the joined data: nonprofit density by type compared to community need (View 1), where foundation grant money lands, including donor-advised fund and regranter pass-throughs (View 2), and the mix of nonprofit types across communities (View 3).

The work is descriptive. It does not score or predict the health of individual organizations, which is planned for a follow-on project.

Client

Pharos Intelligence, a social-impact data-as-a-service company that helps media outlets, nonprofits and social-sector leaders use data to strengthen the nonprofit ecosystem.

Client Contacts

Matthew Leger, Co-founder (matt_l@pharosintelligence.org)  
Curt Savoie, Co-founder (curt_s@pharosintelligence.org)  
Kyle Harper (kyle_h@pharosintelligence.org)

Course

DS 539, BU Spark!, Faculty of Computing & Data Sciences, Fall 2026

## Dataset Information

Source Datasets

Pharos IRS 990 extracts, tax years 2024-2025. Client-provided CSV exports of the Pharos Postgres tables. The Form 990 tables used were the header (irs990_f9_p00_t00_header), summary (p01), mission (p03), balance sheet (p10) and Schedule I grants (si_p02_t01_grants_us_orgs_govts). These provided filer names, EINs, addresses, form types and Schedule I grants. They are stored in a client-owned Google Drive folder shared by Curt Savoie, with a shortcut in Data/raw/. Access is granted by the client.

Pharos IRS 990-PF extracts, tax years 2024-2025. The tables used were the header (irs990pf_pf_p00_t00_header), analysis of revenue and expenses (p01), balance sheets (p02), summary of direct charitable activities (p08a) and supplementary information, which contains grants paid (p14_t03). These provided private foundation filers and every grant they reported, including recipient name, address, amount and purpose. They are stored in the same client-owned folder.

IRS Exempt Organizations Business Master File (EO BMF), regional files eo1 through eo4. Used as the reference list of tax-exempt organizations for matching grant recipients to EINs, and as the source of NTEE codes for nonprofit type. Source: https://www.irs.gov/charities-non-profits/exempt-organizations-business-master-file-extract-eo-bmf. A cleaned copy is stored at Data/outputs/pf_recipient_matching/bmf_clean.parquet.

IRS Publication 78 and the Automatic Revocation of Exemption list. Used as additional EIN references for matching and to flag organizations that lost exempt status. Sources: https://apps.irs.gov/pub/epostcard/data-download-pub78.zip and https://apps.irs.gov/pub/epostcard/data-download-revocation.zip.

U.S. Census Bureau ACS 5-year estimates, 2020-2024 release, tract level. Pulled from the Census Data API (https://api.census.gov/data/2024/acs/acs5) by src/04_acs_pull.py and src/task2-zip-fallback-acs/. Variables include population, median household income, poverty, unemployment, educational attainment, age, race and ethnicity, and rent burden.

U.S. Census Geocoder, batch address service (benchmark Public_AR_Current, vintage ACS2024_Current). Used to convert filer and grant recipient addresses to Census tracts. Source: https://geocoding.geo.census.gov/geocoder/.

2020 ZCTA-to-tract relationship file and 2024 Connecticut tract Gazetteer. Used for the ZIP code fallback for PO boxes and addresses the geocoder could not match. Source: https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_tract20_natl.txt.

Census cartographic boundary and TIGER/Line shapefiles for tracts, county subdivisions (towns) and ZCTAs. Used for map boundaries in the views. Source: https://www2.census.gov/geo/tiger/.

Datasets Created by the Team

All team-created datasets are stored on the Spark! Google Drive. The final outputs are packaged in Data/pharos_handoff_data.zip, which unzips to the data/outputs/ layout the code in this repository expects:

- ne_geocoding/placement/ contains New England 990 and 990-PF filers placed in census tracts, one row per filing and one per organization (ne_placement_filing.csv, ne_placement_org.csv).
- ne_matching/ contains New England grant matches, match rates by filer and recipient state, reasons grants went unmatched, and donor-advised fund and regranter labels.
- ne_recipient_placement/ contains grant recipients placed in census tracts (ne_recipient_placement.csv).
- ntee_categories/ contains the NTEE category for each New England organization and the category map.
- view1_density_by_type/, view2_where_money_lands/ and view3_nonprofit_mix/ contain the tract- and town-level tables behind the three views.
- combined_map/ contains the interactive map (combined_map.html).
- dictionary_rows/ contains data dictionary rows for team-created columns.

Additional files are kept in Data/outputs/ on the Drive:

- ne_geocoding_result/raw/ and ne_recipient_placement/raw/ contain the raw Census Geocoder results and retry logs.
- pf_recipient_matching/ contains the cleaned IRS Business Master File (bmf_clean.parquet).
- ma_geocoding_result/ contains the earlier Massachusetts-only geocoding (Milestone 2), kept for reference.
- missing_summary_filings.xlsx is the Milestone 1 data quality check of the 990 header and summary tables.

Data Dictionaries

The Pharos client data dictionary (pharos - data_dictionary.csv) covers all 990 and 990-PF tables and fields. It was provided by the client and is stored in the client-owned Drive folder with the extracts.

The team working data dictionary (DS539 pharos_working_data_dictionary.xlsx) covers the tables and fields used in this project. It is stored in Data/reference/.

Columns created by the team are documented with type, description and allowed values in two places. The Postgres data dictionary (docs/data_dictionary.md and docs/data_dictionary.csv, generated from src/pipeline/schema.yml) covers every column loaded into the irs_analysis schema. Each step also has its own file: ne_matching_new_columns.csv and ne_passthrough_new_columns.csv (ne_matching/), view2_new_columns.csv (view2_where_money_lands/), view1_new_columns.csv (dictionary_rows/), and ne_geocoding_new_columns.csv, ne_recipient_placement_new_columns.csv and view3_new_columns.csv (in the matching Data/outputs/ folders on the Drive). Column descriptions for each step are also in the README in each src/ folder.

ACS variables are defined in the Census variable list: https://api.census.gov/data/2024/acs/acs5/variables.html.

Keywords

Domain of application: entity resolution and record linkage, geocoding and geospatial analysis, data integration (ETL).

Topics: civic tech, nonprofits and philanthropy, Census and demographics, economic need, public finance.

## Motivation

Each source dataset was created for its own purpose. IRS 990 filings exist for tax compliance and public transparency, and Pharos restructures the IRS's monthly XML releases into relational tables so the filings can be analyzed at scale. The IRS BMF, Publication 78 and revocation list are IRS reference lists of which organizations are tax-exempt and eligible to receive deductible donations. The ACS is the Census Bureau's ongoing survey of community social and economic conditions, published as small-area estimates.

The integrated dataset built by the team was created to fill a specific gap. A 990 describes an organization's finances, but it cannot show whether the organization is located where community need is high, or where a foundation's grant money ends up. Two problems stood in the way. First, 990s contain addresses but no Census geography, so joining community data required geocoding filer addresses to tracts, with a fallback for PO boxes and addresses that could not be matched. Second, 990-PF filers list grant recipients by name and address, usually without the recipient's EIN, which makes it difficult to link a grant to the organization that received it. The client expected a match ceiling of about 80 percent.

The task was to make this join usable in production for Pharos, report accurate match rates, and demonstrate descriptive views the join makes possible: nonprofit concentration compared to economic need (nonprofit deserts versus over-concentration), where foundation money lands, and the mix of nonprofit types across communities. The data is intended for aggregate, descriptive analysis and not for scoring the health or risk of individual organizations.

## Composition

Instances

There are six types of instances. All are tabular (CSV and Parquet) with a geographic component: Census tract GEOIDs, latitude and longitude from geocoding, and Census boundary files for the maps.

1. **Filings and organizations.** One row per IRS 990, 990-EZ or 990-PF filing (key: EIN + tax_year + form_type), and one row per organization (EIN), each placed in a Census tract.
2. **Foundation grants.** One row per grant reported on Form 990-PF Part XIV (key: filer_ein + taxyear + line_number), with the recipient's name, address, amount and purpose, plus the team's match result (recipient EIN, method, tier).
3. **Grant recipients.** One row per matched recipient EIN, placed in a Census tract using its IRS-registered address.
4. **Reference organizations.** A name index built from the IRS Business Master File, Publication 78, the auto-revocation list and Pharos 990/990-PF filers (one row per known name per EIN).
5. **Geographic areas.** One row per Massachusetts Census tract or city/town, with ACS indicators, nonprofit counts and view outputs (density, grant dollars, nonprofit mix).
6. **Database tables.** The team's outputs are loaded into 22 tables in a separate Postgres schema, `irs_analysis`, with the same keys. Every column is described in `docs/data_dictionary.md` in the GitHub repository.

Text fields (organization names, mission statements, grant purpose) are stored as raw text next to the normalized versions used for matching. The final views are also delivered as interactive HTML maps.

Number of Instances

- **990-PF grant rows (national, tax years 2024–2025):** 2,224,978 grants from 97,143 foundations
- **990/990-EZ header (national):** 766,551 filings, 581,496 EINs. **990-PF header:** 190,674 filings, 126,428 EINs
- **New England filings:** 61,174 (MA 29,258; CT 12,839; RI 3,890; NH 5,946; VT 3,740; ME 5,501) from 46,287 organizations; 97.4% placed in a Census tract
- **Grants made by Massachusetts foundations:** 90,906 rows, of which 85,010 are eligible for matching
- **New England grant recipients:** 20,363 recipients ($7.26B in matched grants); 934 could not be placed
- **View 2 grants to Massachusetts recipients (latest tax year per foundation):** 72,210 grants, $5.14B
- **Reference name index:** about 4.3 million names (the BMF alone has about 1.98 million organizations)
- **Geographic areas:** 1,620 Massachusetts Census tracts and 351 cities and towns (22,006 organizations placed in Massachusetts tracts are used in the views)

Completeness and Sampling

The dataset is a deterministic subset, not a random sample. The larger set is every 990, 990-EZ and 990-PF filing in the Pharos database. We used tax years 2024–2025 only, as provided in the client extract. EIN matching ran on all 2,224,978 grants nationally, because grants cross state lines and the IRS reference lists are national. Geocoding and tract placement cover the six New England states, which the client approved at the Nov 13 meeting as a regional test case. The enrichment views cover Massachusetts only.

The subset is not representative of the U.S. as a whole. New England is wealthier and more urban than the national average and has a high concentration of universities, hospitals and foundations, which makes it a useful test region but not a stand-in for other regions. The source data also leaves some organizations out: organizations that file only the 990-N e-Postcard, and most churches, do not file a 990, so very small and religious organizations are under-counted.

Instance Contents

Each instance combines raw fields with features the team derived:

- **Raw (from Pharos and the IRS):** EIN, tax year, form type, organization name, street, city, state, ZIP and mission text; for grants, the recipient name (two lines plus a person-name field), the recipient EIN as typed, address, amount and purpose.
- **Derived by the team:** cleaned and normalized names, ZIPs and EINs; recipient class; match method, match tier, matched EIN and candidate EINs; Census tract GEOID with placement method and precision; NTEE category group; pass-through label; and area-level features (nonprofits per 1,000 residents, grant dollars per resident, need group, desert or over-concentration group, college-area flag).
- **ACS (tract and town level, 2020–2024 5-year estimates):** population, median household income, poverty rate, unemployment rate, bachelor's degree or higher, median age and share under 18, race and ethnicity shares, rent burden, and poverty status by school enrollment.

Missing Information

- **Recipient EINs on 990-PF grants:** across 2.2M grants, the recipient EIN is blank in 19.4% of rows and holds a word such as "INDIVIDUAL" (5.8%), "FOREIGN" (1.4%) or "GOVERNMENT" (1.0%) in others. Only 72.4% hold a real 9-digit EIN, because foundations are not required to report recipient EINs. After matching, about 18% of eligible grants from Massachusetts foundations (15,652 of 85,010) still have no EIN, mostly because no close name exists in the IRS reference lists.
- **Street addresses:** 26% of nonprofit addresses and 23% of foundation addresses are PO boxes, which cannot be geocoded to a tract and are placed approximately by ZIP. About 2.6% of New England filings, and 934 of the 20,363 recipients, could not be placed at all (PO-box-only ZIPs with no Census area, government agencies not listed in the BMF, revoked EINs, or no address).
- **NTEE codes:** about 26% of Massachusetts organizations have no NTEE code in the BMF, so they count toward "all nonprofits" but not toward any type.
- **Short-form filers:** about 40% of filings are 990-EZ, which leaves out details such as staff and volunteer counts. Volunteer count is filled in for only 42.5% of filings.
- **ACS values:** some tracts have suppressed or missing estimates. In the Suffolk County test pull, median household income was missing for 18 of 235 tracts and the poverty rate for 9.
- **Truncated names:** some recipient names are cut off at 35 or 75 characters on the form. These rows are flagged (`name_maybe_truncated`).

Data Splits

None. The dataset is built for descriptive analysis, not model training, so there are no training, validation or test splits. The only held-out data was a set of about 3,000 Schedule I recipient names with known EINs, used to measure fuzzy-matching precision and choose the 0.85 similarity cutoff. It validates the matching method; it is not a split of the dataset.

Errors, Noise and Redundancies

- **Matching errors:** fuzzy matches had about 91% EIN-level precision on the held-out Schedule I test. In a hand check of 150 fuzzy matches, 146 were correct, 2 were wrong (look-alike organizations, e.g. a school matched to a scholarship fund for that school) and 2 were unclear. Several exact-match categories are kept but flagged as lower confidence (`ein_name_disagrees`, `ein_government_likely`, `ein_revoked`, `ein_unlisted_kept`). A small number of reported EINs contain typos.
- **Approximate placement:** ZIP-based placement gets the town right but not always the tract (in a hand check, 10 of 10 ZIP-placed organizations were in the correct town and about 6 of 10 in the most likely tract). Every row carries `placement_precision` (`tract`, `zip_approx`, `none`).
- **Filing address vs. service area:** addresses are headquarters or mailing locations, not where services are delivered. Many foundations register at law or trust offices; for example, one downtown Boston tract (701.04) has 731 registered organizations, 440 of them foundations.
- **ACS noise:** ACS values are survey estimates with margins of error, which are large for small tracts. Tracts with fewer than 500 residents are left out of rate calculations. College-area tracts have high poverty rates driven by off-campus students and are flagged.
- **Skewed dollar values:** a few very large grants dominate dollar totals (e.g. pharmaceutical patient-assistance foundations reporting billions in donated drugs as single grants), so row-based rates are reported first.
- **Redundancies:** organizations can appear in both tax years and as both filer and recipient. EIN + tax_year is not fully unique (2 organizations filed both a 990 and a 990-PF in the same year). The reference name index deliberately keeps several names per EIN. The 990 summary table has about 2,400 fewer filings than the header table. View 2 keeps only each foundation's latest tax year to avoid double counting.

External Resources

The dataset relies on external resources:

- **Pharos IRS 990 database** (client-owned; extracts shared through the client's Google Drive): needed to rebuild everything.
- **IRS EO Business Master File, Publication 78 and auto-revocation list:** https://www.irs.gov/charities-non-profits/tax-exempt-organization-search-bulk-data-downloads
- **Census Data API, ACS 5-year 2020–2024:** https://api.census.gov/data/2024/acs/acs5 (requires a free API key)
- **Census Geocoder (batch):** https://geocoding.geo.census.gov/geocoder/
- **Census ZCTA-to-tract relationship file, Gazetteer, and TIGER/cartographic boundary files:** https://www2.census.gov/geo/
- **Map display:** the combined HTML map loads Leaflet and an Esri basemap from the web, so it needs an internet connection to display.

These resources are not guaranteed to stay the same over time. The IRS republishes the BMF monthly and removes organizations that lose exempt status, so a later download will differ from ours (which is why the revocation list was added). Pharos refreshes its database monthly from IRS XML, and the Census Geocoder's address ranges are updated over time. Published ACS vintages and Census relationship files do not change once released, but newer vintages replace them.

There is no official archive of the external resources as of our pull. To make the work reproducible, the team saved the downloaded IRS reference files (with download dates in `download_log.json`; BMF posted 2026-10-13), the Census Geocoder batch results and all intermediate outputs to the project Google Drive (Data/raw/ and Data/outputs/). The ACS values used in the views are saved in the View 1 tract and town tables (tracts_by_type.csv, towns_by_type.csv).

The IRS and Census datasets are free U.S. government public data. The Census API requires a free key and is subject to the Census Bureau's API terms of service. The Pharos database and extracts are the client's property; access is granted by Pharos and they should not be redistributed without its permission. The Esri basemap is subject to Esri's terms of use. No paid or third-party data sources were used, at the client's request.

Confidential Data

No legally privileged or confidential data. All 990, 990-EZ and 990-PF filings are public records under federal law, and the IRS and Census data are public. However, the Pharos database is a proprietary compilation owned by the client, so the raw extracts should be treated as restricted.

Sensitive or Offensive Content

No offensive content. However, area labels such as "nonprofit desert", "possible funding gap" or "high need" could stigmatize communities if taken out of context, and ACS race and ethnicity indicators sit next to poverty measures. These labels describe counts and survey estimates for an area. They say nothing about the quality of any organization or the people who live there.

Identifying Individuals

Individuals can be identified in the raw grant data. Foundations report grants to individuals (e.g. scholarships and assistance), and the grant table can contain those people's names and cities (159,533 rows nationally are classified as individuals). Small family foundations may also file from a home address. This information is public on the 990-PF, but the team limited its exposure: grants to individuals are set aside from matching and are never listed by name in any output, all views aggregate to tracts or towns, and tracts with fewer than 500 residents are left out of rates.

Dataset Snapshot

| Dataset | File | Size | Instances | Fields |
| --- | --- | --- | --- | --- |
| Grant-level matching (national) | `pf_recipients_matched.parquet` | 294.6 MB | 2,224,978 grant rows (97,143 foundations) | 54 |
| New England grant matches | `ne_grant_matches.csv` | 22.1 MB | 269,760 grant rows (grants where the foundation or the recipient is in New England; includes all 90,906 grants by MA foundations) | 11 |
| Filer placement, one row per filing | `ne_placement_filing.csv` | 17.0 MB | 61,174 filings (EIN + tax_year + form_type), six New England states | 26 |
| Filer placement, one row per organization | `ne_placement_org.csv` | 12.9 MB | 46,287 organizations (EIN) | 27 |
| Recipient placement | `ne_recipient_placement.csv` | 2.2 MB | 20,363 grant recipients (EIN) registered in New England | 15 |
| View 1 tract table | `tracts_by_type.csv` | 0.5 MB | 1,620 Massachusetts Census tracts | 41 |
| View 1 town table | `towns_by_type.csv` | 0.2 MB | 351 Massachusetts cities and towns | 55 |
| Reference name index | `reference_name_index.parquet` | 118.6 MB | 4,327,571 names (one row per known name per EIN) | 6 |

| Dataset | Labeled classes | Number of labels |
| --- | --- | --- |
| Grant-level matching (national) | `recipient_class` (organization, individual, government, foreign, unspecified, unidentifiable); `match_method` (ein_verified, ein_name_disagrees, ein_government_likely, ein_revoked, ein_unlisted_kept, ein_self_grant, ein_corrected_name_zip, ein_corrected_name_city, ein_no_name, name_zip, name_city, gov_name_review, ambiguous, unmatched, set_aside) | 6 recipient classes; 15 match methods |
| New England grant matches | `match_tier` (T3_VERIFIED, T3_NAME, T3_FLAGGED; fuzzy MATCHED_F1 same ZIP, MATCHED_F2 same 3-digit ZIP, MATCHED_F3 same state; AMBIGUOUS, BELOW_THRESHOLD, NO_CANDIDATE, NOT_FUZZY_GOVERNMENT, NOT_FUZZY_ELIGIBLE, GOV_NAME_REVIEW, SET_ASIDE); `is_matched`; `recipient_class`. Pass-through labels in `ne_grant_passthrough_labels.csv`: direct, daf_sponsor, community_foundation, federated_giving, public_foundation, private_foundation (plus unmatched) | 13 match tiers (3 fuzzy); 6 pass-through labels |
| Filer placement (filing and organization) | `placement_method` (tract_direct, tract_retry, zip_fallback_cluster, zip_fallback_area, unplaced); `placement_precision` (tract, zip_approx, none) | 5 methods; 3 precision levels |
| Recipient placement | `placement_precision` (tract, zip_approx, none); `source` (filer_placement, bmf_geocode, bmf_zip, none) | 3 precision levels; 4 sources |
| View 1 tract and town tables | Desert group (possible nonprofit desert, possible over-concentration, high need and many nonprofits, other, low population excluded); college-area flag; low-population flag; NTEE category groups (9, plus no code). Tracts classify all nonprofits and people-serving only; towns classify every type | 5 desert groups; 9 NTEE groups |
| Reference name index | `source`: bmf (1,975,891), pub78 (1,428,424), 990 (440,536), bmf_sort_name (401,383), 990pf (57,569), 990_dba (23,768) | 6 sources |

## Collection Process

Collection Mechanisms and Validation

- **Provided by the client:** Pharos shared CSV extracts of its Postgres tables (990, 990-EZ and 990-PF, tax years 2024–2025) through a client-owned Google Drive folder. Pharos builds these tables from the IRS's monthly e-file XML releases. Validation: we narrowed the client's data dictionary (157 tables, 3,442 columns) to the 69 columns this project needs, checked the fill rate of each column on every row (`src/02_fill_rates.py`, `src/03_full_file_checks.py`), investigated the 2,400-filing gap between the header and summary tables (`src/05_header_vs_summary_gap.py`), and confirmed open questions with the client (how `rcpnt_ein` was produced, how amended returns are handled).
- **Taken from existing public datasets:** the IRS EO Business Master File (regional files eo1–eo4), Publication 78 and the auto-revocation list were downloaded from irs.gov, with download dates logged. Census ZCTA-to-tract relationship files, the Connecticut tract Gazetteer and TIGER/cartographic boundary files were downloaded from census.gov.
- **API:** ACS 5-year estimates were pulled from the Census Data API (`src/04_acs_pull.py`, the ZIP-fallback/ACS step, and View 1). Validation: a test pull on Suffolk County (235 tracts, 785,121 residents) checked missing values, ranges and whether indicators moved together as expected (lower-income tracts had higher poverty, unemployment and rent burden).
- **Census Geocoder batch service** (Benchmark `Public_AR_Current`, Vintage `ACS2024_Current`): converted filer and recipient street addresses to tracts. Validation: an automatic check found 97.8% of geocoded points fall inside their assigned tract; a hand check on a map placed 10 of 10 geocoded organizations in the exact tract; retry matches were accepted only when ZIP, state, house number, first street word and street type all agreed.
- **Generated by the team:** EIN matches, recipient classes, placements and area labels were produced by the team's code. Validation: a spot check of 20 random rows per match method (288 rows; `ein_verified` was 20 of 20 correct), a 150-row hand check of fuzzy matches (146 correct), a held-out Schedule I test (~91% precision at the 0.85 cutoff), and reproduction checks in which each later step re-derives earlier counts (e.g. 90,906 rows, 85,010 eligible and 68,889 matched for MA foundations). The Postgres load re-checks every table (keys, allowed values, formats and ranges) and recomputes the New England match rates from the grant rows on every run; they equal the published rates in every state.

No data was scraped, crowdsourced or purchased, and no third-party aggregators were used, at the client's request.

Sampling Strategy

Deterministic, with no random sampling. Records were selected by tax year (2024–2025, as provided by the client) and by geography: EIN matching ran on all grants nationally; tract placement covers the six New England states (MA, CT, RI, NH, VT, ME), the regional test case the client approved; and the views cover Massachusetts. Milestone 1 used Suffolk County as a test county for the ACS pull. Random samples were drawn only for validation (the spot checks and hand checks above).

Timeframe

The team collected and processed the data between September and December 2026: client extracts and the Suffolk ACS test pull in Milestone 1, Massachusetts geocoding and matching in October, and New England geocoding, matching and the views in November–December. The IRS reference files were downloaded in October 2026 (the BMF snapshot was posted 2026-10-13).

The collection timeframe does not match when the underlying data was created:

- **990 filings** cover tax years 2024–2025 and are filed months after a fiscal year ends, so they describe organizations' finances 1–2 years before our pull.
- **ACS 5-year estimates** (2020–2024) describe conditions averaged over a five-year period, not a single point in time.
- **The BMF** is a current snapshot (October 2026), newer than the grants. Organizations that lost exempt status after receiving a grant are missing from it, which is why the auto-revocation list was added.
- **Tract geography** is based on 2020 Census tracts. Connecticut uses the 2022 planning-region county codes that ACS adopted from 2022 onward.

## Preprocessing, Cleaning and Labeling

Preprocessing, Cleaning and Labeling Steps

The work had five stages. Each folder in `src/` has a README with full detail.

**1. Checks on the raw client extracts (Milestone 1, `src/01_inventory.py` – `src/05_header_vs_summary_gap.py`)**

- Counted rows and columns in each of the 10 IRS extracts (tax years 2024–2025) and saved 5,000-row samples for exploration.
- Measured the fill rate of every column in the working data dictionary.
- Ran quality checks: duplicate keys, rows per tax year, PO box share, ZIP code formats, and what the recipient EIN columns actually contain.
- Found: 2,379 990-EZ filings (1,988 organizations) that are in the 990 header table but missing from the summary table. 99.8% of them have zero or blank gross receipts.

**2. Nonprofit (filer) addresses to census tracts (`task1-ma-geocoding`, `task3-newengland-geocoding`)**

- Extracted filer addresses from the 990/990-EZ and 990-PF headers for the six New England states: 61,174 filing records.
- Standardized case and spacing, and flagged PO boxes with a regular expression.
- Geocoded street addresses with the Census Batch Geocoder (Benchmark `Public_AR_Current`, Vintage `ACS2024_Current`). 92.9% of submitted addresses matched.
- Retried failed addresses in two rounds after cleaning spelled-out numbers, unit/floor numbers and C/O lines, then adding the city. A retry match was accepted only if ZIP, state, house number, first street word and street type all agreed. 3,144 addresses were retried and 68 were accepted. Every decision is logged in `ne_retry_log.csv`.
- Placed PO boxes and failed addresses by ZIP code:
  - first, the tract where that ZIP's geocoded organizations cluster;
  - if there are none, the tract with the largest land overlap with the ZIP;
  - otherwise, the record is left unplaced.
- Milestone 2 used the land-overlap rule only. The cluster rule was added in Milestone 4 after client feedback and placed 487 more Massachusetts organizations (21,519 to 22,006).
- Result: 97.4% of filings placed, 67.4% at tract level.

**3. Grant recipients to EINs (`pf-recipient-matching`, `fuzzy_matching`, `ne-matching`)**

- Matching ran on all 2,224,978 990-PF grant rows nationwide, because many grants cross state lines.
- Normalized names: removed accents, C/O and ATTN, punctuation, a leading THE and legal suffixes (INC, CORP, LLC); changed & to AND; joined the two name lines, which are often cut off at 35 characters.
- Normalized cities (ST/MT/FT to SAINT/MOUNT/FORT) and ZIP codes (first 5 digits, with dropped leading zeros restored).
- Cleaned reported EINs: removed hyphens, padded 8-digit values, and marked words (INDIVIDUAL, FOREIGN, GOVERNMENT) and placeholders (000000000, 123456789).
- Checked reported EINs against the IRS Business Master File (BMF), Publication 78, the auto-revocation list and Pharos's own filers.
- Filled missing EINs by exact name match (name + ZIP, then name + city), then by fuzzy name match using the client's tiers (same ZIP ≥ 0.85, same 3-digit ZIP ≥ 0.85, same state ≥ 0.90). Near-ties are left unmatched rather than guessed.
- Result: 81.6% of eligible grant rows from Massachusetts foundations matched, and 80.4% for New England, against the client's ~80% benchmark.

**4. Grant recipients to census tracts (`task3-recipient-geocoding`)**

- Recipients that file a 990 themselves reuse the filer placement (14,483 recipients).
- The rest were geocoded from their BMF address: 3,700 addresses, 93.8% matched. The same ZIP-code rules were used as a fallback.
- Recipients with no registered address are left unplaced with a reason. Following client guidance, they are not placed at the foundation's address.

**5. Labels added to the data**

| Label | Values | Where it is made |
| --- | --- | --- |
| `recipient_class` | organization, individual, government, foreign, unspecified, unidentifiable | `pf-recipient-matching` |
| `match_method`, `match_tier`, `is_matched` | how each grant's recipient EIN was found (e.g. `ein_verified`, `name_zip`, fuzzy F1–F3) | `pf-recipient-matching`, `fuzzy_matching` |
| Pass-through label | direct, daf_sponsor, community_foundation, federated_giving, public_foundation, private_foundation | `ne-matching` |
| Unmatched reason | plain-language reason for each unmatched grant (keyword rules, approximate) | `ne-matching` |
| `placement_method`, `placement_precision`, `unplaced_reason` | tract_direct, tract_retry, zip_fallback_cluster, zip_fallback_area, unplaced / tract, zip_approx, none | `task3-newengland-geocoding`, `task3-recipient-geocoding` |
| NTEE category | 9 groups by first NTEE letter, plus a People-serving preset (human services + health) | `view1-density-by-type/ntee_groups.py` |
| Need group | high / middle / low need by poverty-rate quarter, among areas with 500+ residents | Views 1–3 |
| Desert / over-concentration, gap score | quarter-based groups and a poverty-rank minus density-rank score | View 1 |
| College-area flag | students are 30% or more of the people in poverty | View 1 |
| Low-population flag | under 500 residents (kept, but not classified) | Task 2, Views 1–3 | 

Transformations

The main transformations are listed below.

**1. Data types and formats**

- Input files are read as text, so EINs, ZIP codes and Census GEOIDs keep their leading zeros. EINs are stored as 9-digit strings and ZIP codes as 5-digit strings; tract GEOIDs are 11-digit strings.
- ACS values are converted to numbers. The Census API's negative placeholder codes for missing estimates (for example -666666666) are set to missing rather than treated as values.
- Census columns in View 1 are chosen by their labels, not by typed codes, and the code stops if a label does not match, so the wrong column cannot be used by mistake.

**2. Geography conversions**

- Connecticut switched to 2022 planning-region county codes in ACS 2022 and later. The 2020 ZCTA-to-tract relationship file still uses the old county codes, so its Connecticut tracts were converted to the new GEOIDs with the 2024 Connecticut Gazetteer, using the 6-digit tract code (unique statewide). Water-only tracts (codes starting with 99) were dropped.
- Geocoding used Vintage `ACS2024_Current` so that tract codes line up with the ACS 2020–2024 release.

**3. Joining input sources**

| Join | Key |
| --- | --- |
| Census geocoder results back to filer records | `record_id` (Milestone 2 Massachusetts results reused by the same `record_id`) |
| Filer placement to ACS | 11-digit tract GEOID (`final_tract_geoid`) |
| Grants to matched recipients | `filer_ein` + `taxyear` + `line_number` (the unique grant key) to `recipient_ein` |
| Recipient placement to grants | `recipient_ein` |
| Organizations to NTEE codes | EIN to the IRS BMF |
| Organizations to towns | address point inside the town boundary; ZIP-fallback organizations to the town covering most of their ZIP area |
| Town ACS values | county subdivision GEOID (`town_geoid`), pulled directly from the ACS rather than summed from tracts |

**4. Aggregation and de-duplication**

- Filings to organizations: `ne_placement_filing.csv` has one row per filing (EIN + tax year + form type; EIN + tax year alone is not unique, because 2 organizations filed both a 990 and a 990-PF in the same year). `ne_placement_org.csv` keeps one row per EIN, preferring a tract-level placement and then the latest tax year.
- Grant recipients: one row per recipient EIN, with total grant dollars.
- Organizations and grant dollars are counted by tract and by town, then divided by population to give nonprofits per 1,000 residents and grant dollars per resident.
- View 2 keeps each foundation's latest tax year only, so a foundation that filed for both 2024 and 2025 is not counted twice.
- Derived ACS measures are computed from counts: poverty rate, unemployment rate, share with a bachelor's degree or higher, share under 18, rent burden, and the poverty rate excluding college and graduate students (ACS table B14006).

**5. Redaction and privacy**

- Team outputs are at the organization, tract or town level. Grants to individuals are set aside during matching and are never listed by name in the unmatched-reason tables.
- `org_tract_town.csv` (View 1) contains EINs, categories and locations but no organization names.

Raw Data

Raw inputs are kept unchanged and separate from team outputs, and no step in the pipeline overwrites them.

- IRS 990 and 990-PF extracts (tax years 2024–2025): the original client CSVs stay in the client-owned Google Drive folder shared by Curt Savoie. Access is granted by the client.
- IRS reference files: the BMF, Publication 78 and the revocation list are public IRS downloads. The matching notebook logs their download dates in download_log.json (the BMF used here was posted 2026-10-13), and the cleaned BMF is saved as Data/outputs/pf_recipient_matching/bmf_clean.parquet. The IRS updates the BMF monthly, so downloading it again gives a newer snapshot.
- Original grant fields: pf_recipients_matched.parquet keeps every original grant field (recipient name lines, reported EIN, address, amount) next to the cleaned versions, so each cleaned value can be traced back to what the foundation reported.
- Census Geocoder responses: Data/outputs/ne_geocoding_result/raw/ holds the files returned by the Census Batch Geocoder (census_results/), both retry rounds with the log of every accepted or rejected retry (retry/), and the filer addresses as extracted, before cleaning (ne_addresses_raw.csv). Data/outputs/ne_recipient_placement/raw/ holds the Census results for grant recipient addresses. The Census Geocoder's address database changes over time, so these files are the only record of the results used here. They link to the placement files by record_id for filers and by EIN for recipients.
- Census reference files: the 2020 ZCTA-to-tract relationship file and the 2024 Connecticut Gazetteer are fixed Census files, available at the links under Source Datasets.
- ACS: values are pulled from the Census Data API when the code runs. The 2020–2024 5-year release is fixed, so a re-run returns the same values, and the values used in the views are also saved in the View 1 tables (tracts_by_type.csv, towns_by_type.csv).

Code

All code is in the src/ folder of the GitHub repository (dev branch). Each folder has a README with its inputs, method, outputs and how to run it. Data files are not stored in the repository; they are downloaded from the shared Google Drive. The Census API key is read from the CENSUS_API_KEY environment variable and is never stored in code.

| Step | Code |
| --- | --- |
| Milestone 1 checks on the client extracts and test ACS pull | [src/](https://github.com/BU-Spark/ds-pharos-data-universe/tree/dev/src) (01_inventory.py to 05_header_vs_summary_gap.py, config.py) |
| Massachusetts filer geocoding (Milestone 2) | [src/task1-ma-geocoding/](https://github.com/BU-Spark/ds-pharos-data-universe/tree/dev/src/task1-ma-geocoding) |
| ZIP code fallback, ACS join and KPI 1 (Milestone 2) | [src/task2-zip-fallback-acs/](https://github.com/BU-Spark/ds-pharos-data-universe/tree/dev/src/task2-zip-fallback-acs) |
| 990-PF grant recipient EIN matching | [src/pf-recipient-matching/](https://github.com/BU-Spark/ds-pharos-data-universe/tree/dev/src/pf-recipient-matching) |
| Fuzzy matching and match-rate table | [src/fuzzy_matching/](https://github.com/BU-Spark/ds-pharos-data-universe/tree/dev/src/fuzzy_matching) |
| New England matching, unmatched reasons and pass-through labels | [src/ne-matching/](https://github.com/BU-Spark/ds-pharos-data-universe/tree/dev/src/ne-matching) |
| New England filer geocoding and ZIP code placement | [src/task3-newengland-geocoding/](https://github.com/BU-Spark/ds-pharos-data-universe/tree/dev/src/task3-newengland-geocoding) |
| Grant recipient geocoding | [src/task3-recipient-geocoding/](https://github.com/BU-Spark/ds-pharos-data-universe/tree/dev/src/task3-recipient-geocoding) |
| View 1: nonprofit density vs. need, by type | [src/view1-density-by-type/](https://github.com/BU-Spark/ds-pharos-data-universe/tree/dev/src/view1-density-by-type) |
| View 2: where foundation money lands | [src/view2-where-money-lands/](https://github.com/BU-Spark/ds-pharos-data-universe/tree/dev/src/view2-where-money-lands) |
| View 3: nonprofit mix in high- vs. low-need areas | [src/view3-nonprofit-mix/](https://github.com/BU-Spark/ds-pharos-data-universe/tree/dev/src/view3-nonprofit-mix) |
| Combined interactive map | [src/combined-map/](https://github.com/BU-Spark/ds-pharos-data-universe/tree/dev/src/combined-map) |
| Airflow pipeline: master DAG `pharos_master` and five step DAGs (extract, match, geocode, views, load) | [dags/pharos_pipeline.py](https://github.com/BU-Spark/ds-pharos-data-universe/blob/dev/dags/pharos_pipeline.py) |
| Pipeline step code: loader, checks and run log, plus the setup and handoff guide | [src/pipeline/](https://github.com/BU-Spark/ds-pharos-data-universe/tree/dev/src/pipeline) (README.md) |
| Postgres schema `irs_analysis`: table definitions and data dictionary | [src/pipeline/schema.yml](https://github.com/BU-Spark/ds-pharos-data-universe/blob/dev/src/pipeline/schema.yml), [docs/](https://github.com/BU-Spark/ds-pharos-data-universe/tree/dev/docs) (schema.sql, data_dictionary.md, data_dictionary.csv) |

The whole pipeline runs from the Airflow DAG above; install its packages with `pip install -r requirements-pipeline.txt`. View 1, View 3 and the combined map also have command-line scripts that take file paths as arguments, so each can run on its own.

## Uses

Uses So Far

**1. Measuring how well external data joins to the 990 base.** The first use was to find out what match and placement rates can be achieved, and where they break down:
- Filer placement: 97.4% of New England filings placed in a Census tract, 67.4% at tract level and the rest by ZIP code.
- Grant recipient EINs: 81.6% of eligible grants from Massachusetts foundations and 80.4% for New England matched to an EIN, against the client's benchmark of about 80%.
- Grant recipient placement: 76.4% of New England grant dollars placed at tract level, 22.4% by ZIP code and 1.1% unplaced.

**2. KPI 1 and the Milestone 3 mockups.** Nonprofits per 1,000 residents (KPI 1) were computed for every Massachusetts tract. In Milestone 3, three map views were proposed to the client: nonprofit density, density vs. poverty, and grant dollars by recipient ZIP code. The client's feedback on these mockups set the final method: quarters for the desert cut-off, poverty rate as the need measure, college areas flagged rather than removed, a breakdown by nonprofit type, and results by town as well as tract.

**3. Three descriptive views of Massachusetts.**
- View 1, nonprofit density vs. need by type: for all nonprofits, 136 tracts are possible nonprofit deserts (top quarter for poverty, bottom quarter for nonprofits per 1,000 residents), and 28 towns, mostly older industrial cities such as Lowell, Brockton, Lynn, New Bedford and Fall River.
- View 2, where foundation money lands: 72,210 grants ($5.14B) to Massachusetts recipients, placed at the recipient's location. 15.8% of high-need tracts receive no foundation grants, compared with 6.0% of low-need tracts.
- View 3, nonprofit mix: in high-need tracts a larger share of nonprofits are human services (26.4% vs. 17.7% in low-need tracts), but high-need tracts are less likely to have any nonprofit of most types.

**4. A combined interactive map.** All three views are on one map at tract and town level. A phone version is public for Demo Day: https://pharos-nonprofit-map.netlify.app/

**5. Data quality findings.** The team found 2,379 990-EZ filings that are in the header table but missing from the summary table, and found that the recipient EIN field on 990-PF grants is filled in 80.6% of rows but holds a usable 9-digit EIN in only 72.3%.

Other Possible Uses

- **Tracking change over time:** re-running the pipeline each month (IRS refresh) and each year (new ACS release) shows how nonprofit density and foundation funding change in each area.
- **More timely signals:** the IRS Business Master File is updated monthly, so new registrations and revoked organizations can be mapped by tract months before their 990s are filed. This helps with the 1+ year lag in 990 data.
- **Funding flow analysis:** grants linked to recipient EINs connect foundations to the organizations they fund, so Pharos can follow money across areas, find organizations that depend on a few funders, and separate pass-through dollars (DAFs, community foundations) from direct support.
- **Context for the follow-on predictive project:** the tract-level community indicators, placement and grant links can serve as inputs for the planned spring project on nonprofit health, as long as results stay at the area level or are reviewed carefully (see below).
- **Gap analysis for funders and journalists:** the area-level tables show where high need meets few nonprofits or little foundation money, as a starting point for local reporting or grantmaking.

Things That Affect Future Use

- **Snapshot dates:** the data reflects tax years 2024–2025, the BMF posted 2026-10-13 and ACS 2020–2024. Connecticut uses 2022 planning-region county codes, so Connecticut tracts will not join to ACS releases before 2022 without conversion.
- **Keys and types:** read EIN, ZIP and GEOID columns as text to keep leading zeros. The grant key is filer_ein + taxyear + line_number; EIN + tax year alone is not unique. ne_placement_org.csv keeps one row per EIN (tract-level placement first, then the latest tax year).
- **Confidence flags:** use placement_precision to separate tract-level placements from ZIP-based ones, and match_method / match_tier to drop lower-confidence EIN matches if needed (ein_revoked is the weakest; fuzzy matches are about 91% precise).
- **Different counting bases:** rates are reported per filing, per organization, per grant row or per dollar, and these give different numbers. For example, recipient placement is 76.4% of dollars at tract level, but View 2 shows 67% because it also includes unmatched grants placed by the ZIP code on the grant. View 2 also keeps only each foundation's latest tax year.
- **Geographic scope:** placement covers the six New England states, but the views and ACS tables cover Massachusetts only. Recipients registered outside New England (1,438 recipients, $378M) are not placed, even if their grants came from New England foundations.

Uses to Avoid

- **Judging individual organizations:** the data should not be used to rate, rank or flag any single nonprofit or foundation as failing, at risk or underperforming, or to decide funding for a specific organization. Filing data is 1+ years old, many organizations are placed only by ZIP code, and some EIN matches are uncertain.
- **Identifying individuals:** the raw 990-PF grant lines include names of people who received grants (such as scholarships), and some small foundations file from a home address. The data should not be used to look up, profile or contact individuals.
- **Labeling communities:** "nonprofit desert", "funding gap" and "high need" describe counts and survey estimates for an area. They should not be presented as proof that a community is underserved without local context, since organizations based nearby may serve it.
- **Causal claims:** the views are descriptive. They do not show that nonprofits or grants cause changes in poverty or other community outcomes.
- **Precise location decisions or other regions:** ZIP-based placements should not be treated as exact tract locations, and Massachusetts results should not be generalized to other states or the whole country without re-running the pipeline for those areas.

## Distribution

Internal (Restricted) for the full dataset, with the aggregated outputs suitable for open access.

- **Internal (Restricted):** the organization- and grant-level tables, built from IRS filing extracts that Pharos Intelligence provided. The 990-PF grant lines these come from include recipient names, and some recipients are individuals. Our outputs set grants to individuals aside (see Redaction and privacy), but the grant-level source data should stay restricted. These tables are meant to load into a separate schema (irs_analysis) in Pharos's Postgres database, keyed on EIN + tax year (and tract), as agreed with the client.
- **Open access possible:** the area-level outputs (one row per census tract or town: nonprofit counts and density by type, desert groups, grant dollars per resident, nonprofit mix). They combine public sources (IRS 990 data, IRS Business Master File, Census ACS) and contain no individual-level information. The phone version of the combined map is already public for Demo Day: https://pharos-nonprofit-map.netlify.app/

We did not set a formal access level with the client, so the final decision rests with Pharos Intelligence.

## Maintenance

- **Re-running the pipeline:** The pipeline runs in Airflow from `dags/pharos_pipeline.py`. A master DAG (`pharos_master`) triggers five step DAGs in order: `pharos_step1_extract`, `pharos_step2_match`, `pharos_step3_geocode`, `pharos_step4_views` and `pharos_step5_load`. The step code is in `src/pipeline/`, and each step can also run on its own. Each view has its own script and README under `src/`: View 1 (`view1_density_by_type.py`), View 2 (`view2_where_money_lands_colab.py`) and View 3 (`view3_nonprofit_mix.py`), plus the combined map (`combined_map.py`). Settings such as the desert cut-off (quarters), the 500-resident minimum and the college-area threshold sit in a Config section at the top of each script.
- **Keeping data current:** Re-run when the IRS data refreshes (monthly in Pharos's database) and when the Census Bureau releases new ACS 5-year estimates (yearly). Each run logs row counts and match rates.
- **Extending the scope:** The placement file (`ne_placement_org.csv`) already covers all six New England states, so the views can extend beyond Massachusetts by changing the state settings and pulling ACS data for those states. National coverage is possible, but runs would take much longer.
- **Contributing code:** Work goes on a branch created from `dev` in the GitHub repository (BU-Spark/ds-pharos-data-universe) and merges through a pull request. Each folder under `src/` has a README with inputs, how to run and outputs.
- **Documentation:** New columns are added to `src/pipeline/schema.yml` (name, type, description, and allowed values or ranges); the next load adds them to the database and regenerates the data dictionary (`docs/data_dictionary.md`, `docs/data_dictionary.csv`, `docs/schema.sql`). EIN, ZIP and GEOID columns stay as text to keep leading zeros.
- **Updating the map:** After new outputs, rebuild the map with `combined_map.py` (add `--mobile` for the phone version) and upload the new `index.html` to the Netlify site with "Drop new files". The address and the poster's QR code stay the same.

## Other

- **Location is a proxy for area of impact.** Organizations and grant recipients are placed at their filing or registered address, which is often a headquarters, not where services are delivered. A low-density or low-funded area may be served by organizations based nearby. Program-level service areas would improve this (future work).
- **Coverage gaps:** About 26% of organizations have no NTEE code, so they count in "All nonprofits" but not in any type. Small nonprofits that file only a 990-N, and most churches, do not file a 990 and are not included. About 18% of eligible grants from Massachusetts foundations (15,652 of 85,010) still have no recipient EIN after matching, mostly because no close name exists in the IRS reference lists. Grants to individuals are set aside before matching.
- **ACS estimates have margins of error,** especially for small tracts. Town-level results are more stable, which is why the views show both levels.
- **Cut-offs:** Desert groups use quarters, so areas just outside a cut-off land in "Other". The gap score layer shows those near-deserts without a cut-off. College areas (students are 30%+ of people in poverty) are flagged, not removed.
- **Descriptive only:** The outputs describe where nonprofits and funding are relative to need. They should not be used to judge the health or performance of any single organization.
- **Future work:** extending to all six New England states, then nationally; a master table of known recipients without an EIN (for example the City of Boston or the United Nations), suggested by the client; and program-level data to better estimate where services reach.

