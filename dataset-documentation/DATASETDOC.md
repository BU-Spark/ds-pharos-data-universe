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

All team-created datasets are stored in the Spark! Google Drive under Data/outputs/.

ne_geocoding/ contains New England 990 and 990-PF filer addresses geocoded to tracts, with ZIP fallback placement (ne_placement_org.csv, ne_placement_filing.csv).

acs_kpi1/ contains the Massachusetts tract table with ACS indicators and KPI 1, nonprofits per 1,000 residents (ma_tract_kpi1.csv).

pf_recipient_matching/ contains the cleaned IRS reference files and every 990-PF grant with its EIN match result and method (pf_recipients_matched.parquet, bmf_clean.parquet, reference_name_index.parquet).

fuzzy_matching/ contains fuzzy name matches for grants left unmatched by exact matching, and the match rate tables.

ne_matching/ contains New England grant matches, match rates by filer and recipient state, reasons grants went unmatched, and donor-advised fund and regranter labels.

ne_recipient_placement/ contains grant recipients placed in Census geography.

view1_density_by_type/, view2_where_money_lands/, view3_nonprofit_mix/ and combined_map/ contain the tract- and town-level tables and maps behind the three enrichment views.

milestone2_ma/ contains the earlier Massachusetts-only geocoding and the Milestone 1 data quality checks, kept for reference.

Data Dictionaries

The Pharos client data dictionary (pharos - data_dictionary.csv) covers all 990 and 990-PF tables and fields. It was provided by the client and is stored in the client-owned Drive folder with the extracts.

The team working data dictionary (DS539 pharos_working_data_dictionary.xlsx) covers the tables and fields used in this project. It is stored in Data/raw/reference/.

Columns created by the team are documented with type, description and allowed values in ne_matching_new_columns.csv and ne_passthrough_new_columns.csv (Data/outputs/ne_matching/) and view2_new_columns.csv (Data/outputs/view2_where_money_lands/). Column descriptions for each pipeline step are also included in the README in each src/ folder of the GitHub repository.

ACS variables are defined in the Census variable list: https://api.census.gov/data/2024/acs/acs5/variables.html.

Keywords

Domain of application: entity resolution and record linkage, geocoding and geospatial analysis, data integration (ETL).

Topics: civic tech, nonprofits and philanthropy, Census and demographics, economic need, public finance.

## Motivation

Each source dataset was created for its own purpose. IRS 990 filings exist for tax compliance and public transparency, and Pharos restructures the IRS's monthly XML releases into relational tables so the filings can be analyzed at scale. The IRS BMF, Publication 78 and revocation list are IRS reference lists of which organizations are tax-exempt and eligible to receive deductible donations. The ACS is the Census Bureau's ongoing survey of community social and economic conditions, published as small-area estimates.

The integrated dataset built by the team was created to fill a specific gap. A 990 describes an organization's finances, but it cannot show whether the organization is located where community need is high, or where a foundation's grant money ends up. Two problems stood in the way. First, 990s contain addresses but no Census geography, so joining community data required geocoding filer addresses to tracts, with a fallback for PO boxes and addresses that could not be matched. Second, 990-PF filers list grant recipients by name and address, usually without the recipient's EIN, which makes it difficult to link a grant to the organization that received it. The client expected a match ceiling of about 80 percent.

The task was to make this join usable in production for Pharos, report accurate match rates, and demonstrate descriptive views the join makes possible: nonprofit concentration compared to economic need (nonprofit deserts versus over-concentration), where foundation money lands, and the mix of nonprofit types across communities. The data is intended for aggregate, descriptive analysis and not for scoring the health or risk of individual organizations.

*Composition*

* What do the instances that comprise the dataset represent (e.g., documents, photos, people, countries)? Are there multiple types of instances (e.g., movies, users, and ratings; people and interactions between them; nodes and edges)? What is the format of the instances (e.g., image data, text data, tabular data, audio data, video data, time series, graph data, geospatial data, multimodal (please specify), etc.)? Please provide a description.   
* How many instances are there in total (of each type, if appropriate)?  
* Does the dataset contain all possible instances or is it a sample (not necessarily random) of instances from a larger set? If the dataset is a sample, then what is the larger set? Is the sample representative of the larger set? If so, please describe how this representativeness was validated/verified. If it is not representative of the larger set, please describe why not (e.g., to cover a more diverse range of instances, because instances were withheld or unavailable).  
* What data does each instance consist of? “Raw” data (e.g., unprocessed text or images) or features? In either case, please provide a description.   
* Is there any information missing from individual instances? If so, please provide a description, explaining why this information is missing (e.g., because it was unavailable). This does not include intentionally removed information, but might include redacted text.   
* Are there recommended data splits (e.g., training, development/validation, testing)? If so, please provide a description of these splits, explaining the rationale behind them  
* Are there any errors, sources of noise, or redundancies in the dataset? If so, please provide a description.   
* Is the dataset self-contained, or does it link to or otherwise rely on external resources (e.g., websites, tweets, other datasets)? If it links to or relies on external resources,   
  * Are there guarantees that they will exist, and remain constant, over time;  
  * Are there official archival versions of the complete dataset (i.e., including the external resources as they existed at the time the dataset was created)?  
  * Are there any restrictions (e.g., licenses, fees) associated with any of the external resources that might apply to a dataset consumer? Please provide descriptions of all external resources and any restrictions associated with them, as well as links or other access points as appropriate.   
* Does the dataset contain data that might be considered confidential (e.g., data that is protected by legal privilege or by doctor-patient confidentiality, data that includes the content of individuals’ non-public communications)? If so, please provide a description.   
* Does the dataset contain data that, if viewed directly, might be offensive, insulting, threatening, or might otherwise cause anxiety? If so, please describe why.   
* Is it possible to identify individuals (i.e., one or more natural persons), either directly or indirectly (i.e., in combination with other data) from the dataset? If so, please describe how.   
* Dataset Snapshot, if there are multiple datasets please include multiple tables for each dataset. 


| Size of dataset |  |
| :---- | :---- |
| Number of instances |  |
| Number of fields  |  |
| Labeled classes |  |
| Number of labels  |  |


  
*Collection Process*

* What mechanisms or procedures were used to collect the data (e.g., API, artificially generated, crowdsourced \- paid, crowdsourced \- volunteer, scraped or crawled, survey, forms, or polls, taken from other existing datasets, provided by the client, etc)? How were these mechanisms or procedures validated?  
* If the dataset is a sample from a larger set, what was the sampling strategy (e.g., deterministic, probabilistic with specific sampling probabilities)?  
* Over what timeframe was the data collected? Does this timeframe match the creation timeframe of the data associated with the instances (e.g., recent crawl of old news articles)? If not, please describe the timeframe in which the data associated with the instances was created. 

## Preprocessing, Cleaning and Labeling

Preprocessing, Cleaning and Labeling Steps

The work had five stages. Each folder in `src/` has a README with full detail.

**1. Checks on the raw client extracts (Milestone 1, `src/01_inventory.py` – `src/05_header_vs_summary_gap.py`)**

- Counted rows and columns in each of the 10 IRS extracts (tax years 2024–2025) and saved 5,000-row samples for exploration.
- Measured the fill rate of every column in the working data dictionary.
- Ran quality checks: duplicate keys, rows per tax year, PO box share, ZIP code formats, and what the recipient EIN columns actually contain.
- Found for the client: 2,379 990-EZ filings (1,988 organizations) that are in the 990 header table but missing from the summary table. 99.8% of them have zero or blank gross receipts.

**2. Nonprofit (filer) addresses to census tracts (`task1-ma-geocoding`, `task3-newengland-geocoding`)**

- Extracted filer addresses from the 990/990-EZ and 990-PF headers for the six New England states: 61,174 filing records.
- Standardized case and spacing, and flagged PO boxes with a regular expression.
- Geocoded street addresses with the Census Batch Geocoder (Benchmark `Public_AR_Current`, Vintage `ACS2024_Current`). 92.9% of submitted addresses matched.
- Retried failed addresses in two rounds after cleaning spelled-out numbers, unit/floor numbers and C/O lines, then adding the city. A retry match was accepted only if ZIP, state, house number, first street word and street type all agreed. 3,144 addresses were retried and 68 were accepted. Every decision is logged in `ne_retry_log.csv`.
- Placed PO boxes and failed addresses by ZIP code:
  - first, the tract where that ZIP's geocoded organizations cluster;
  - if there are none, the tract with the largest land overlap with the ZIP;
  - otherwise, the record is left unplaced.
- Milestone 2 used the land-overlap rule only. The cluster rule was added in Milestone 4 after client feedback and placed 492 more Massachusetts organizations.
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

* Was the “raw” data saved in addition to the preprocessed/cleaned/labeled data (e.g., to support unanticipated future uses)? If so, please provide a link or other access point to the “raw” data, this could be a link to a folder in your GitHub Repo, Spark\! owned Google Drive Folder for this project, or a path on the SCC, etc.  
* Is the code that was used to preprocess/clean the data available? If so, please provide a link to it (e.g., EDA notebook/EDA script in the GitHub repository). 

*Uses* 

* What tasks has the dataset been used for so far? Please provide a description.   
* What (other) tasks could the dataset be used for?  
* Is there anything about the composition of the dataset or the way it was collected and preprocessed/cleaned/labeled that might impact future uses?   
* Are there tasks for which the dataset should not be used? If so, please provide a description.

*Distribution*

**Based on discussions with the client, what access type should this dataset be given (e.g., Internal (Restricted), External Open Access, Other)?**

Internal (Restricted) for the full dataset, with the aggregated outputs suitable for open access.

- **Internal (Restricted):** the organization- and grant-level tables, built from IRS filing extracts that Pharos Intelligence provided, and the matching outputs, which include grant recipient names. Some 990-PF grants go to individuals, so recipient-level files can contain names of private persons. These tables are meant to load into a separate schema in Pharos's Postgres database, keyed on EIN + tax year (and tract), as agreed with the client.
- **Open access possible:** the area-level outputs (one row per census tract or town: nonprofit counts and density by type, desert groups, grant dollars per resident, nonprofit mix). They combine public sources (IRS 990 data, IRS Business Master File, Census ACS) and contain no individual-level information. The phone version of the combined map is already public for Demo Day: https://pharos-nonprofit-map.netlify.app/

We did not set a formal access level with the client, so the final decision rests with Pharos Intelligence.

*Maintenance*

**If others want to extend/augment/build on/contribute to the dataset, is there a mechanism for them to do so? If so, please provide a description.**

Yes.

- **Re-running the pipeline:** Each step (extract, clean and match, geocode, ACS join, views, load) is a Python script that takes input and output file paths as arguments, so it can run on its own or as an Airflow task in a master DAG. View 1 (`view1_density_by_type.py`), View 3 (`view3_nonprofit_mix.py`) and the combined map (`combined_map.py`) produce the same outputs as their notebooks. Settings such as the desert cut-off (quarters), the 500-resident minimum and the college-area threshold sit in a Config section at the top of each script.
- **Keeping data current:** Re-run when the IRS data refreshes (monthly in Pharos's database) and when the Census Bureau releases new ACS 5-year estimates (yearly). Each run logs row counts and match rates.
- **Extending the scope:** The placement file (`ne_placement_org.csv`) already covers all six New England states, so the views can extend beyond Massachusetts by changing the state settings and pulling ACS data for those states. National coverage is possible, but runs would take much longer.
- **Contributing code:** Work goes on a branch created from `dev` in the GitHub repository (BU-Spark/ds-pharos-data-universe) and merges through a pull request. Each folder under `src/` has a README with inputs, how to run and outputs.
- **Documentation:** New columns go in the shared data dictionary (file, column, type, description, allowed values). EIN, ZIP and GEOID columns stay as text to keep leading zeros.
- **Updating the map:** After new outputs, rebuild the map with `combined_map.py` (add `--mobile` for the phone version) and upload the new `index.html` to the Netlify site with "Drop new files". The address and the poster's QR code stay the same.

*Other*

**Is there any other additional information that you would like to provide that has not already been covered in other sections?**

- **Location is a proxy for area of impact.** Organizations and grant recipients are placed at their filing or registered address, which is often a headquarters, not where services are delivered. A low-density or low-funded area may be served by organizations based nearby. Program-level service areas would improve this (future work).
- **Coverage gaps:** About 26% of organizations have no NTEE code, so they count in "All nonprofits" but not in any type. Small nonprofits that file only a 990-N, and most churches, do not file a 990 and are not included. About 18% of foundation grants could not be matched to a recipient EIN, mostly governments, individuals and foreign entities.
- **ACS estimates have margins of error,** especially for small tracts. Town-level results are more stable, which is why the views show both levels.
- **Cut-offs:** Desert groups use quarters, so areas just outside a cut-off land in "Other". The gap score layer shows those near-deserts without a cut-off. College areas (students are 30%+ of people in poverty) are flagged, not removed.
- **Descriptive only:** The outputs describe where nonprofits and funding are relative to need. They should not be used to judge the health or performance of any single organization.
- **Future work:** extending to all six New England states, then nationally; a master table of known recipients without an EIN (for example the City of Boston or the United Nations), suggested by the client; and program-level data to better estimate where services reach.

