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
  <a href="#final-deliverables">Final Deliverables</a> •
  <a href="#data-locations">Data Locations</a>
</p>

## Key Features

**Pipeline**
* `dags/` - Airflow DAGs, including a master DAG that runs every step in order
* `src/pipeline/` - Pipeline steps from extract to KPIs, plus the load into a separate Postgres schema keyed on EIN + tax year (+ tract)
* `docs/` - Pipeline and schema documentation

**Geocoding and ACS join**
* `src/task1-ma-geocoding/` - Geocodes Massachusetts nonprofit addresses to Census tracts
* `src/task2-zip-fallback-acs/` - Places PO boxes and unmatched addresses by ZIP, joins ACS data, and calculates KPI 1 (nonprofits per 1,000 residents)

**Matching**
* `src/pf-recipient-matching/` - Matches 990-PF grant recipients to EINs using the IRS BMF and Pub 78
* `src/fuzzy_matching/` - Fuzzy-matches the remaining recipients and builds the final match-rate table
* `src/ne-matching/` - Runs exact and fuzzy matching for all six New England states and reports match rates by state

**Views**
* `src/view1-density-by-type/` - View 1: nonprofit density vs. community need, with a nonprofit-type filter
* `src/view2-where-money-lands/` - View 2: foundation grant dollars per resident by tract and town vs. poverty and income, with a pass-through (DAF/regranter) toggle
* `src/<view3-folder>/` - View 3: the mix of nonprofit types in high-need vs. wealthy areas <!-- TODO: replace with the View 3 folder name -->
* `src/combined-map/` - Combines all three views into one interactive map

Each folder has its own README with more detail.

## How To Use

To clone and run this application, you'll need <a href="https://git-scm.com" target="_blank">Git</a> and Python 3.
From your command line:

```bash
# Clone this repository
$ git clone https://github.com/BU-Spark/ds-pharos-data-universe.git
$ cd ds-pharos-data-universe

# Install the pipeline dependencies
$ pip install -r requirements-pipeline.txt
```

Large data files are not in the repo. Download them from the team Google Drive and put them in `data/raw/`. The pipeline outputs (`data/outputs/`) are available as a zip file: [data outputs zip](<!-- TODO: Drive link -->).

See the pipeline README in `src/pipeline/` for how to run the steps and the Airflow DAGs.

### Contributing

Create a new branch from dev, add changes on the new branch you just created.

You will want to look into <a href="https://git-scm.com/docs/git-branch" target="_blank">git branch</a> and <a href="https://git-scm.com/docs/git-checkout" target="_blank">git checkout</a>

```bash
# Create and Checkout a new branch if it doesn't exist
$ git checkout -b your-branch dev
```

Open a Pull Request to dev. Add your PM and TPM as reviewers.

At the end of the semester during project wrap up open a final Pull Request to main from dev branch.

## Project Description

Pharos Intelligence maintains a national Postgres database built from IRS 990 filings. A 990 alone can't show what is happening in the community a nonprofit serves. This project joins U.S. Census/ACS data onto the 990 data using EIN and location matching, then uses the joined data to build three descriptive views: where nonprofits are concentrated compared to community need, where foundation money lands, and which types of nonprofits exist in high-need vs. wealthy areas.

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
* Demoed the join and the match rates to Pharos
* Got the client's decisions on the views and the pipeline:
  - Load the data into a separate Postgres schema and orchestrate the pipeline with Airflow
  - Expand from Massachusetts to all six New England states
  - Define nonprofit "deserts" using quartiles, with poverty rate as the main need measure
  - Flag college tracts instead of dropping them
  - Treat donor-advised funds and regranters as separate categories in the money-flow analysis
* Updated the pipeline plan for Milestone 4 based on this feedback

*AI Contribution (AI-C, Claude):* Claude helped build the match-rate summary for the client demo and organize the client's feedback into the Milestone 4 plan. The team presented to the client and made the final decisions with them.

**Milestone 4: Full Pipeline & Schema Build**
* Built the full ETL pipeline as Airflow DAGs, loading into a separate Postgres schema, with match rates and row counts logged on every run
* Pulled ACS data and geocoded filers for all of New England, and geocoded grant recipient addresses to tracts
* Ran exact and fuzzy matching for all six New England states (80.4% overall; MA 81.6%)
* Labeled matched recipients as direct, DAF sponsor, community foundation, federated giving or foundation, and documented why the remaining grants don't match
* Added the college-tract flag, the quartile desert definition, town-level rollups and NTEE category groupings
* Drafted Views 1–3 and combined them into one interactive map

*AI Contribution (AI-C, Claude):* Claude helped write and debug the code for the pipeline, New England matching, recipient labeling and the views. The team ran the code on the real data, reviewed the outputs, fixed errors and checked the totals and match rates. Each folder's README has its own AI disclosure.

**Milestone 5: Finalization and Documentation**
* Finalized the pipeline, schema and views, and documented the code in each folder's README
* Pushed all code to GitHub and merged `dev` into `main`
* Uploaded the cleaned datasets and the pipeline outputs to Google Drive
* Submitted the final report and presentation, covering methodology, match rates, data limitations and recommended future work (including the spring predictive project)
* Handed the project off to Pharos

*AI Contribution (AI-C, Claude):* Claude helped plan the handoff checklist and draft documentation. The team reviewed and edited all documentation and made the final decisions.

## Final Deliverables

* **Final report:** [link](<!-- TODO: final report link -->)
* **Final presentation:** [link](<!-- TODO: presentation link -->)
* **Interactive map:** [link](<!-- TODO: Netlify link, and note whether it is moving to Pharos -->)
* **Data dictionary and dataset documentation:** `DATASETDOC.md`

## Data Locations

* Google Drive: **BU Spark Data** folder
  - Raw IRS 990 data extracts from the client
* Google Drive: **Pharos Intelligence: Extend The Data Universe** folder
  - Team outputs, cleaned data and the `data/outputs/` zip
* IRS Business Master File and Publication 78
  - Used for EIN matching
* Census ACS 5-year API
  - Tract-level community data for the six New England states
