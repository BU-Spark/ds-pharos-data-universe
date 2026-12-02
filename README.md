<h1 align="center">
  <br>
  <a href="https://www.bu.edu/spark/" target="_blank"><img src="https://www.bu.edu/spark/files/2023/08/logo.png" alt="BUSpark" width="200"></a>
  <br>
  Pharos Intelligence: Extend the Data Universe
  <br>
</h1>

<h4 align="center">Joining Census/ACS data onto Pharos Intelligence's IRS 990 database (BU Spark! DS539, Fall 2026)</h4>

<p align="center">
  <a href="#key-features">Key Features</a> •
  <a href="#how-to-use">How To Use</a> •
  <a href="#project-description">Project Description</a> •
  <a href="#data-locations">Data Locations</a> •
  <a href="#documentation">Documentation</a>
</p>

**Interactive map (phone version):** https://pharos-nonprofit-map.netlify.app/

## Key Features

The code follows the pipeline from raw data to the final views. Each folder has its own README with inputs, method, outputs and how to run it.

**1. Checks on the client data (Milestone 1)**
* `src/01_inventory.py` – `src/05_header_vs_summary_gap.py` - Row counts, fill rates and quality checks on the IRS 990 and 990-PF extracts, plus a test Census/ACS pull (`src/04_acs_pull.py`)

**2. Placing nonprofits in Census geography**
* `src/task1-ma-geocoding/` - Geocodes Massachusetts nonprofit addresses to Census tracts (Milestone 2)
* `src/task2-zip-fallback-acs/` - Places PO boxes and unmatched addresses by ZIP, joins ACS data, and calculates KPI 1 (nonprofits per 1,000 residents) (Milestone 2)
* `src/task3-newengland-geocoding/` - Extends filer geocoding and ZIP placement to all six New England states
* `src/task3-recipient-geocoding/` - Places foundation grant recipients in Census tracts

**3. Matching foundation grant recipients to EINs**
* `src/pf-recipient-matching/` - Matches 990-PF grant recipients to EINs using the IRS Business Master File, Publication 78 and the auto-revocation list
* `src/fuzzy_matching/` - Fuzzy-matches the remaining recipients and builds the match-rate table
* `src/ne-matching/` - New England matching, reasons grants went unmatched, and donor-advised fund / regranter labels

**4. Descriptive views**
* `src/view1-density-by-type/` - View 1: nonprofit density vs. need (poverty), by nonprofit type, for census tracts and towns
* `src/view2-where-money-lands/` - View 2: where foundation grant money lands, in dollars per resident compared with poverty and income
* `src/view3-nonprofit-mix/` - View 3: the mix of nonprofit types in high-need vs. low-need areas
* `src/combined-map/` - All three views in one interactive map (computer and phone versions)

**5. Pipeline**
* `dags/pharos_pipeline.py` and `src/pipeline/` - Airflow pipeline. A master DAG (`pharos_master`) runs five steps in order: extract, match, geocode, views and load. The load step checks every table and writes it to a separate Postgres schema (`irs_analysis`), and every run logs row counts and match rates. Start with `src/pipeline/README.md` (setup and handoff guide).
* `docs/` - Data dictionary for every table (`data_dictionary.md`, `data_dictionary.csv`) and the table definitions (`schema.sql`)

## How To Use

To clone and run this project, you'll need <a href="https://git-scm.com" target="_blank">Git</a> and Python 3.

```bash
# Clone this repository
$ git clone https://github.com/BU-Spark/ds-pharos-data-universe.git
```

Large data files are not in the repo. Download them from the team Google Drive (`Data/raw/` for inputs, `Data/outputs/` for team outputs). See [Data Locations](#data-locations).

The Census API key is read from the `CENSUS_API_KEY` environment variable. Get a free key from the Census Bureau and never put it in code. In Google Colab, store it in Colab Secrets.

There are three ways to run the code:

* **Notebooks (Google Colab):** open a notebook in `src/`, run the cells from top to bottom, and upload the input files when asked.
* **Scripts:** View 1, View 3 and the combined map have command-line scripts that take file paths as arguments. For example:

```bash
$ export CENSUS_API_KEY=your_key
$ python src/view1-density-by-type/view1_density_by_type.py \
    --placement ne_placement_org.csv --tracts ma_tract_kpi1.csv --ntee ma_bmf_ntee.csv \
    --out view1_density_by_type
$ python src/combined-map/combined_map.py \
    --view1-tracts tracts_by_type.csv --view1-towns towns_by_type.csv \
    --view2-tracts view2_tracts.csv --view2-towns view2_towns.csv \
    --view3-tracts view3_tracts.csv --view3-towns view3_towns.csv \
    --out combined_map.html          # add --mobile for the phone version
```

* **Airflow:** trigger the `pharos_master` DAG to run all pipeline steps in order.

### Contributing

Create a new branch from dev and add your changes there.

```bash
# Create and check out a new branch if it doesn't exist
$ git checkout -b your-branch dev
```

Open a Pull Request to dev and add your PM and TPM as reviewers. At the end of the semester, a final Pull Request goes from dev to main.

## Project Description

Pharos Intelligence maintains a national Postgres database built from IRS 990 filings. A 990 alone can't show what is happening in the community a nonprofit serves. This project joins U.S. Census/ACS data onto the 990 data through location (geocoding addresses to Census tracts) and EIN matching (linking foundation grant recipients to their EINs). It then uses the joined data to build three descriptive views and one interactive map that combines them.

The work is descriptive. It shows where nonprofits and foundation money are compared with community need, and does not score or predict the health of individual organizations.

### Completed Milestones

**Milestone 1: Data Access, Schema Familiarization & Client Engagement**
* Met with the client to confirm scope
* Received the data extracts and data dictionary
* Chose Census/ACS as the main dataset to join

*AI Contribution (AI-C, Claude):* Claude helped explain the project and the IRS 990 data, prepare questions for the first client meeting, build the working data dictionary from samples of the data, and write the test script for pulling Census/ACS data. The team ran the code on the real data, checked the results, and made the final decisions on scope and dataset.

**Milestone 2: Entity-Matching Prototype**
* Geocoded MA nonprofit addresses to Census tracts, using ZIP as a fallback for PO boxes
* Joined ACS data for all MA tracts and calculated KPI 1
* Matched 990-PF grant recipients to EINs, reaching about 81.6% for MA foundation grants (client benchmark: ~80%)
* Documented where matching breaks down (PO boxes, individuals, foreign recipients, missing EINs)

*AI Contribution (AI-C, Claude):* Claude helped plan the Milestone 2 tasks and wrote and debugged the Python/Colab code for recipient matching, ZIP fallback, the ACS join and KPI 1. The team ran the code on the real data, reviewed the outputs, caught and fixed errors, and checked the match rates. More detail is in each task folder's README.

**Milestone 3: Midpoint Check-In & Client Feedback**
* Presented the joins, the match rates and three draft maps to the client: nonprofits per 1,000 residents, nonprofit density vs. need, and grant dollars by recipient location
* Added fuzzy matching for recipients left unmatched by exact matching
* Recorded the client's decisions: quarters as the desert cut-off, poverty rate as the need measure, college areas flagged (not removed), pass-through recipients labeled, and recipient location accepted as a proxy for area of impact
* Agreed on scope and delivery: the six New England states as a regional test, and a separate Postgres schema keyed on EIN + tax year

*AI Contribution (AI-C, Claude):* Claude helped write and debug the Python/Colab code for the draft maps (nonprofit density, density vs. need, and grant dollars by recipient location) and the fuzzy matching of unmatched recipients. The team ran the code on the real data, checked the maps against the source tables, and verified the match rates.

**Milestone 4: Full Pipeline & Schema Build**
* Extended geocoding to the six New England states (61,174 filings, 97.4% placed) and placed 20,363 grant recipients in Census tracts
* Ran New England matching (80.4% of eligible grants) and added reasons for unmatched grants and pass-through labels
* Built the three views at both the tract and town level: nonprofit density by type (with the college-area flag and quarter-based desert groups), where foundation money lands, and the nonprofit mix
* Combined the views into one interactive map, with a phone version for Demo Day
* Built the Airflow pipeline and the Postgres load into a separate schema, with a data dictionary and dataset documentation

*AI Contribution (AI-C, Claude):* Claude helped write and debug the code for the New England geocoding and matching, the three views, the combined interactive map and the command-line scripts for the Airflow pipeline. The team ran the code on the real data, checked that the scripts gave the same outputs as the notebooks, caught and fixed errors, and checked results against earlier steps. More detail is in each folder's README.

## Data Locations

* **Client data (restricted):** IRS 990 and 990-PF extracts (tax years 2024–2025) and the Pharos data dictionary, in a client-owned Google Drive folder shared by Curt Savoie, with a shortcut in `Data/raw/`. Access is granted by the client.
* **Team outputs:** [Pharos Intelligence: Extend The Data Universe](https://drive.google.com/drive/folders/1TfV2TNIWSBpRAIn40I11R0AYD8RDkERr) (Spark! shared drive). Cleaned and generated data is in `Data/outputs/`, with one subfolder per pipeline step. Raw inputs and reference files are in `Data/raw/`.
* **Public sources:**
  - [IRS Exempt Organizations Business Master File, Publication 78 and auto-revocation list](https://www.irs.gov/charities-non-profits/tax-exempt-organization-search-bulk-data-downloads), used for EIN matching and NTEE codes
  - [Census ACS 5-year estimates (2020–2024)](https://api.census.gov/data/2024/acs/acs5), tract- and town-level community data
  - [Census Geocoder](https://geocoding.geo.census.gov/geocoder/) and [Census boundary files](https://www2.census.gov/geo/), used to place addresses and draw maps

## Documentation

* [Dataset documentation](dataset-documentation/DATASETDOC.md): sources, composition, collection, preprocessing, uses, distribution and maintenance
* Data dictionary: `docs/data_dictionary.md`, plus column notes in each `src/` folder's README
* [Interactive map (phone version)](https://pharos-nonprofit-map.netlify.app/)
