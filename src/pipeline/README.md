# Pipeline, schema and handoff guide

Loads the project's outputs into a separate Postgres schema, **`irs_analysis`**, runs the pipeline
from Airflow (one DAG per step plus a master DAG), and logs row counts, match rates and placement
rates on every run. Tested on **Airflow 3.0.3 and 3.1.8**, Python 3.12/3.13, PostgreSQL 16.

```
pharos_master
  start_run ─> step1_extract ─> step2_match ─> step3_geocode ─> step4_views ─> step5_load ─> finish_run
```

| File | What it does |
|---|---|
| `schema.yml` | Every table and column with its description, key and allowed values. Creates the tables **and** the data dictionary |
| `load.py` | Step 5: checks each file, then loads it into `irs_analysis` in one transaction per table |
| `steps.py` | Checks for steps 1–4 (files present, row counts, age) and match-rate logging |
| `common.py` | Database connection and the run log (`pipeline_runs`, `run_metrics`) |
| `dictionary.py` | Exports `docs/data_dictionary.md`, `docs/data_dictionary.csv` and `docs/schema.sql` |
| `../../dags/pharos_pipeline.py` | Airflow: `pharos_step1_extract` … `pharos_step5_load` and `pharos_master` |

---

## 1. Setup (Pharos, existing Airflow)

**1. Get the code and data.** Clone the repository. The data files are not in git (they're in
`.gitignore`). Download the handoff data package,
[`pharos_handoff_data.zip`](https://drive.google.com/file/d/1fU0IGsxb_kVeCxYJ79YoOxBuOJqdkwPP/view?usp=drive_link) (14 MB), put it in the repo root and run
`unzip pharos_handoff_data.zip`, so the files land in `data/outputs/`
(see [Data files](#4-data-files) for the full list).

**2. Install the pipeline's packages into the Python environment Airflow runs tasks with:**

```bash
pip install -r requirements-pipeline.txt
```

**3. Point the DAGs at the repo.** Either set Airflow's DAGs folder to `<repo>/dags`, or copy (or
symlink) `dags/pharos_pipeline.py` into your existing DAGs folder and set:

```bash
export PHAROS_REPO=/path/to/ds-pharos-data-universe
```

**4. Database connection.** Create an Airflow connection with id **`pharos_postgres`** (Postgres,
your host, port, database, user, password). The DAGs read it automatically. Instead, you can set
`PHAROS_PG_DSN="postgresql://user:pass@host:5432/db"` in the Airflow environment. The user needs
`CREATE` on the database: the first run creates the `irs_analysis` schema and its tables. To review the
tables first, read or run [`docs/schema.sql`](../../docs/schema.sql).

**5. Optional.** `CENSUS_API_KEY` (free from the Census Bureau) is needed only to rerun View 1.

**6. Run it.** In the Airflow UI, unpause the six `pharos_*` DAGs, open **`pharos_master`** and click
**Trigger**. With the default options a run takes about 2 minutes. Then check
[Expected results](#3-expected-results).

To run on a schedule after each IRS refresh, set `schedule="@monthly"` (or your cadence) on
`pharos_master` in `dags/pharos_pipeline.py`. Leave the step DAGs unscheduled; the master triggers them.

### Trigger options

| Option | Default | Effect |
|---|---|---|
| `rerun_view1` | off | Rerun View 1 (density vs. need, including the ACS join) from the placement file. Needs `CENSUS_API_KEY`, internet, and `data/outputs/view1_inputs/ma_tract_kpi1.csv` + `ma_bmf_ntee.csv` |
| `build_map` | off | Build the combined interactive map at `data/outputs/combined_map/combined_map.html` (downloads Census boundary files on the first run, then cached in `data/cache/geo`) |

### Running without Airflow

```bash
export PHAROS_PG_DSN="postgresql://user:pass@host:5432/db"
python src/pipeline/load.py                          # load every table
python src/pipeline/load.py --tables grants          # one table
python src/pipeline/dictionary.py                    # refresh docs/
```

---

## 2. What each step does

| Step | In Airflow | Done outside Airflow today |
|---|---|---|
| 1 Extract | Logs which IRS extracts are in `data/raw` and their size | The extracts come from Pharos's database |
| 2 Match | Checks the matching outputs; logs the published match rates by foundation and recipient state | New England grant-recipient matching runs as Colab cells (`src/ne-matching`) |
| 3 Geocode | Checks filer and recipient placement files | Geocoding needs an upload to the Census batch geocoder (`src/task3-newengland-geocoding`, `src/task3-recipient-geocoding`) |
| 4 Views | **Runs View 3** on every run; **runs View 1** and **builds the combined map** when the options are on; checks View 2 and NTEE outputs | View 2 runs as a Colab cell (`src/view2-where-money-lands`) |
| 5 Load | Loads all 22 tables with checks; **recomputes match rates from `grants` and compares them with the published ones**; exports the dictionary | – |

**Before the next IRS refresh can run end to end in Airflow**, the matching and View 2 Colab cells
need converting to scripts that take file paths (as Views 1 and 3 already were), and geocoding needs
the Census batch API (`04_submit_census_batches.py` does this for the first pass; the retry rounds
are manual). Until then, refresh by rerunning those steps, replacing the files in `data/outputs/`,
and triggering `pharos_master`.

---

## 3. Expected results

From the delivered data (tax years 2024–2025). Your first run should show the same numbers.

```sql
SELECT table_name, value AS rows FROM irs_analysis.run_metrics
WHERE run_id = (SELECT max(run_id) FROM irs_analysis.pipeline_runs WHERE status = 'success')
  AND step = 'load' AND metric = 'rows_in_table' ORDER BY 1;
```

| Table | Rows | | Table | Rows |
|---|---:|---|---|---:|
| `filing_placement` | 61,174 | | `view1_tracts` / `view1_towns` | 1,620 / 351 |
| `org_placement` | 46,287 | | `view2_tracts` / `view2_towns` | 1,620 / 351 |
| `org_ntee` | 46,287 | | `view3_tracts` / `view3_towns` | 1,620 / 351 |
| `org_town` | 22,006 | | `view1_desert_summary_tracts` / `_towns` | 2 / 10 |
| `grants` | 269,760 | | `view3_mix_summary_tracts` / `_towns` | 30 / 30 |
| `grant_passthrough` | 269,760 | | `view3_presence_summary_tracts` / `_towns` | 30 / 30 |
| `recipient_placement` | 20,363 | | `view1_filter_definitions` | 10 |
| `grants_unmatched_breakdown` | 43 | | `ntee_category_map` | 26 |

| Metric (logged in `run_metrics`) | Value |
|---|---:|
| Filings placed in a tract (`filing_placement`, `placed_pct`) | 97.43% |
| … placed at exact tract level (`tract_level_pct`) | 67.37% |
| Organizations with an NTEE code (`org_ntee`, `with_ntee_pct`) | 71.35% |
| New England grant match rate, rows (`grants`, `match_rate_rows_pct`, `filer:NE`) | 80.4% (MA 81.6%) |
| … strict / by dollars | 78.1% / 82.8% |
| Computed vs. published match rate, every state (`match_rate_diff_vs_published_pts`) | 0.0 |
| Recipient grant dollars placed at tract level / by ZIP / unplaced | 76.4% / 22.4% / 1.1% |
| Grant dollars to MA recipients placed in View 2 (tract total = town total) | $4.85B |

---

## 4. Data files

All paths are relative to the repo root. `data/` is not in git.

| Folder | Files | Produced by |
|---|---|---|
| `data/raw/` | Pharos IRS extracts (`irs990_*_2024_2025.csv`, `irs990pf_*_2024_2025.csv`) | Pharos database export |
| `data/outputs/ne_geocoding/placement/` | `ne_placement_filing.csv`, `ne_placement_org.csv` | `src/task3-newengland-geocoding` |
| `data/outputs/ne_recipient_placement/` | `ne_recipient_placement.csv` | `src/task3-recipient-geocoding` |
| `data/outputs/ne_matching/` | `ne_grant_matches.csv`, `ne_grant_passthrough_labels.csv`, `ne_match_rates_by_filer_state.csv`, `ne_match_rates_by_recipient_state.csv`, `ne_unmatched_breakdown.csv` | `src/ne-matching` |
| `data/outputs/ntee_categories/` | `ne_org_ntee_categories.csv`, `ntee_category_map.csv` | NTEE grouping from the IRS Business Master File (View 1 workstream) |
| `data/outputs/view1_density_by_type/` | `tracts_by_type.csv`, `towns_by_type.csv`, `org_tract_town.csv`, `desert_summary_*.csv`, `filter_definitions.csv` | `src/view1-density-by-type` |
| `data/outputs/view1_inputs/` | `ma_tract_kpi1.csv`, `ma_bmf_ntee.csv` (only for the `rerun_view1` option; **not in the handoff package**. The default run still loads the View 1 tables from the package) | `src/task2-zip-fallback-acs`, PF recipient matching |
| `data/outputs/view2_where_money_lands/` | `view2_tracts.csv`, `view2_towns.csv` | `src/view2-where-money-lands` |
| `data/outputs/view3_nonprofit_mix/` | `view3_tracts.csv`, `view3_towns.csv`, `view3_*_summary_*.csv` (rewritten by every run) | `src/view3-nonprofit-mix` |

---

## 5. Tables in `irs_analysis`

Full column list with descriptions and allowed values: [`docs/data_dictionary.md`](../../docs/data_dictionary.md).
The same dictionary is in the database: `irs_analysis.data_dictionary` and `irs_analysis.table_catalog`.

| Table | One row per | Key | Scope |
|---|---|---|---|
| `filing_placement` | filing | `ein, tax_year, form_type` | New England |
| `org_placement` | organization | `ein` | New England |
| `org_ntee` | organization | `ein` | New England |
| `org_town` | organization | `ein` | MA |
| `grants` | grant line | `filer_ein, tax_year, line_number` | NE foundations + grants to NE recipients |
| `grant_passthrough` | grant line | `filer_ein, tax_year, line_number` | same as `grants` |
| `grants_unmatched_breakdown` | state × reason × recipient class | all three | NE foundations |
| `recipient_placement` | grant recipient | `recipient_ein` | recipients registered in New England |
| `view1_tracts`, `view2_tracts`, `view3_tracts` | census tract | `final_tract_geoid` | MA |
| `view1_towns`, `view2_towns`, `view3_towns` | city or town | `town_geoid` | MA |
| `view1_desert_summary_*`, `view3_*_summary_*`, `view1_filter_definitions`, `ntee_category_map` | summary / lookup rows | see dictionary | MA / lookup |
| `pipeline_runs`, `run_metrics` | run; run × step × table × metric × dimension | | run log |

**Keys.** Filings are keyed on `ein + tax_year + form_type`, because a few organizations file both a
990 and a 990-PF for the same year. Grants are keyed on the foundation's `ein + tax_year` plus the grant
line. Area tables are keyed on the 11-digit tract GEOID or the 10-digit town GEOID. EIN, ZIP and GEOID
columns are text, so leading zeros are kept.

**Load modes.** `filing_placement`, `grants` and `grant_passthrough` replace only the tax years present in
the new file, so older years stay. Every other table is replaced in full.

---

## 6. Checks on every load

A table is replaced only if every check passes. Otherwise nothing changes and the run is marked `failed`,
with the reason in `pipeline_runs.error` and `run_metrics` (`check_*` metrics).

- no missing or duplicate key values
- values in fixed lists are allowed (e.g. `placement_method`, `match_tier`, `need_group`)
- formats: EINs 9 digits, tract GEOIDs 11, town GEOIDs 10, ZIPs 5, states 2 letters
- ranges: percentages 0–100, gap scores −100 to 100, counts and dollars ≥ 0 where they should be
- types: numbers and booleans parse before anything is written
- every column in `schema.yml` is in the file (extra file columns are logged as `unmapped_columns`)
- cross-checks: View 1 counts match the organization tables; every EIN in the NTEE, town, pass-through
  and recipient tables exists where it should; View 2 tract and town dollars add up to the same total;
  match rates recomputed from `grants` equal the published rates

---

## 7. Reading the run log

```sql
-- last runs
SELECT run_id, status, triggered_by, started_at, finished_at - started_at AS took, error
FROM irs_analysis.pipeline_runs ORDER BY run_id DESC LIMIT 5;

-- match rates by foundation state, every run
SELECT r.run_id, r.started_at::date, m.dimension, m.value
FROM irs_analysis.run_metrics m JOIN irs_analysis.pipeline_runs r USING (run_id)
WHERE r.status = 'success' AND m.metric = 'match_rate_rows_pct'
ORDER BY r.run_id, m.dimension;

-- tables whose size changed since the previous successful run
SELECT table_name, value AS rows_change_pct
FROM irs_analysis.run_metrics
WHERE run_id = (SELECT max(run_id) FROM irs_analysis.pipeline_runs WHERE status = 'success')
  AND metric = 'rows_change_pct_vs_last' AND value <> 0;
```

---

## 8. Changing things

**Add a column or table.** Add it to `schema.yml` (name, type, description, and `allowed`, `pattern` or
`range` if it applies) and run the load. The column is added to the table and the dictionary updates.
Team members sent new columns in `new_columns_template.csv` format (file, column, type, description,
allowed values).

**Add a state or tax year.** Tax years are not hard-coded. States are: the `allowed` lists for `state`
in `schema.yml` (CT, MA, ME, NH, RI, VT) and the `NE` list in the `grants` metrics need extending.

**Test without touching the real schema.** `PHAROS_SCHEMA=irs_analysis_test python src/pipeline/load.py`.

---

## 9. Known limitations

- Organizations are placed at their filing address and recipients at their IRS-registered address,
  which is often a headquarters, not where services are delivered.
- 22.4% of recipient grant dollars and 30% of filings are placed by ZIP, not exact address
  (`placement_precision = 'zip_approx'`); 1.1% of recipient dollars are unplaced.
- About 20% of eligible grant rows from New England foundations have no recipient EIN; see
  `grants_unmatched_breakdown` for the reasons.
- 104 grant rows have negative amounts as filed. They are loaded as-is and counted in `run_metrics`
  (`negative_amount_rows`).
- The views (1–3, the map) cover Massachusetts; the organization, grant and recipient tables cover all
  six New England states.

---

## AI use disclosure

- **Name / email:** Yanaal Niyazi, yanaal@bu.edu
- **AI level:** AI-C
- **Tool:** Claude
- **What the AI did:** Claude designed the `irs_analysis` schema and wrote the loader, the checks, the
  run log, the data dictionary and SQL exports and the Airflow DAGs, merged the team's data dictionary
  rows into `schema.yml`, and tested the pipeline against a local Postgres and Airflow 3.0.3 and 3.1.8
  with the team's real outputs.
- **What I checked or changed:** I set up Postgres and Airflow locally, ran the pipeline on the real
  files, and checked the logged placement rates against the geocoding summary (67.4% tract-level,
  97.4% placed). I made the key and scope decisions with the team and confirmed the delivery format,
  Airflow version and schema name with the client.
