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

*Preprocessing/cleaning/labeling* 

* Was any preprocessing/cleaning/labeling of the data done (e.g., discretization or bucketing, tokenization, part-of-speech tagging, SIFT feature extraction, removal of instances, processing of missing values)? If so, please provide a description. If not, you may skip the remaining questions in this section.   
* Were any transformations applied to the data (e.g., cleaning mismatched values, cleaning missing values, converting data types, data aggregation, dimensionality reduction, joining input sources, redaction or anonymization, etc.)? If so, please provide a description.   
* Was the “raw” data saved in addition to the preprocessed/cleaned/labeled data (e.g., to support unanticipated future uses)? If so, please provide a link or other access point to the “raw” data, this could be a link to a folder in your GitHub Repo, Spark\! owned Google Drive Folder for this project, or a path on the SCC, etc.  
* Is the code that was used to preprocess/clean the data available? If so, please provide a link to it (e.g., EDA notebook/EDA script in the GitHub repository). 

*Uses* 

* What tasks has the dataset been used for so far? Please provide a description.   
* What (other) tasks could the dataset be used for?  
* Is there anything about the composition of the dataset or the way it was collected and preprocessed/cleaned/labeled that might impact future uses?   
* Are there tasks for which the dataset should not be used? If so, please provide a description.

*Distribution*

* Based on discussions with the client, what access type should this dataset be given (eg., Internal (Restricted), External Open Access, Other)?

*Maintenance* 

* If others want to extend/augment/build on/contribute to the dataset, is there a mechanism for them to do so? If so, please provide a description. 

*Other*

* Is there any other additional information that you would like to provide that has not already been covered in other sections?

