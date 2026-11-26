# Pipeline & schema (Milestone 4, workstream 1)

Loads every pipeline output into a separate Postgres schema, `pharos_ext`, runs the
whole pipeline from Airflow, and logs row counts, placement rates and match rates
on every run.

```
pharos_master (Airflow)
  start_run -> step1_extract -> step2_match -> step3_geocode -> step4_views -> step5_load -> finish_run
```

| File | What it does |
|---|---|
| `schema.yml` | Every table and column, with descriptions. Creates the tables **and** the data dictionary |
| `load.py` | Step 5: checks each file, then loads it into `pharos_ext` in one transaction per table |
| `steps.py` | Checks for steps 1–4 (inputs/outputs exist, row counts, age) and match-rate logging |
| `common.py` | Database connection and the run log (`pipeline_runs`, `run_metrics`) |
| `dictionary.py` | Exports the data dictionary to `docs/data_dictionary.md` and `.csv` |
| `../../dags/pharos_pipeline.py` | Airflow: one DAG per step + `pharos_master` |

## Tables in `pharos_ext`

Full column list: [`docs/data_dictionary.md`](../../docs/data_dictionary.md).

| Table | One row per | Key | Scope |
|---|---|---|---|
| `filing_placement` | filing | `ein, tax_year, form_type` | New England |
| `org_placement` | organization | `ein` | New England |
| `org_ntee` | organization | `ein` | New England |
| `ntee_category_map` | NTEE letter | `ntee_letter` | lookup |
| `org_town` | organization | `ein` | MA |
| `view1_tracts` / `view3_tracts` | census tract | `final_tract_geoid` | MA |
| `view1_towns` / `view3_towns` | town | `town_geoid` | MA |
| `view1_desert_summary_tracts` / `_towns` | nonprofit type | `filter` | MA |
| `view1_filter_definitions` | nonprofit type | `filter` | lookup |
| `pipeline_runs` | pipeline run | `run_id` | run log |
| `run_metrics` | run × step × table × metric × dimension | all five | run log |
| `data_dictionary`, `table_catalog` | column / table | | dictionary |

**Why the filing key includes `form_type`:** two organizations filed both a 990 and a
990-PF for the same tax year, so `ein + tax_year` alone is not unique.

## What every load checks

A table is replaced only if all checks pass; otherwise nothing changes and the run is marked failed.

- no missing or duplicate key values
- values in fixed lists (e.g. `placement_method`) are allowed values
- EINs are 9 digits, tract GEOIDs 11, town GEOIDs 10, ZIPs 5
- every column in `schema.yml` is in the file (extra file columns are logged as `unmapped_columns`)
- cross-checks: View 1 counts match the org tables; NTEE and town files only contain known EINs

Load modes: `filing_placement` replaces only the tax years in the new file (older years
are kept); every other table is replaced in full.

## Run by hand

```bash
source ~/venvs/pharos/bin/activate
export PHAROS_PG_DSN="postgresql://localhost:5432/pharos"
python src/pipeline/load.py                         # all tables
python src/pipeline/load.py --tables org_placement  # one table
python src/pipeline/dictionary.py
python src/pipeline/steps.py log-match-rates        # match rates only
```

## Run with Airflow (local, same as Pharos's setup)

One-time setup:

```bash
source ~/venvs/pharos/bin/activate
PYV=$(python -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')
pip install "apache-airflow==3.1.8" --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.1.8/constraints-$PYV.txt"
pip install -r requirements-pipeline.txt
createdb airflow_meta                     # Airflow's own metadata database
```

Every terminal session (from the repo root):

```bash
export AIRFLOW_HOME=~/airflow-pharos
export AIRFLOW__CORE__DAGS_FOLDER="$(pwd)/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__EXECUTOR=LocalExecutor
export AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION=False
export AIRFLOW__DATABASE__SQL_ALCHEMY_CONN="postgresql+psycopg2://localhost:5432/airflow_meta"
export PHAROS_PG_DSN="postgresql://localhost:5432/pharos"
airflow standalone
```

Open http://localhost:8080 (the login is printed in the terminal), open `pharos_master` and
click **Trigger**. A run takes about a minute when the expensive steps use published outputs.

Instead of `PHAROS_PG_DSN`, you can create an Airflow connection with id `pharos_postgres`.
If the DAG file is copied into another Airflow's dags folder, set `PHAROS_REPO` to the repo path.

### Trigger options

| Param | Default | Effect |
|---|---|---|
| `rerun_matching` | false | true = rerun `fuzzy_match.py` + `match_rate_table.py` before logging match rates |
| `rerun_geocoding` | false | true = rerun the New England geocoding scripts (needs Census geocoder access) |
| `pull_acs` | false | true = pull ACS 5-year tracts for the six states (needs `CENSUS_API_KEY`) |
| `match_sample` | filer_ma | sample used by the matching scripts |

### What each step runs today

| Step | Runs | Status |
|---|---|---|
| 1 Extract | logs which IRS extracts are present and their size; optional ACS pull | scripts |
| 2 Match | checks Task 3 outputs; optional fuzzy rerun; logs match rates | Task 3 is a Colab notebook, so its outputs are checked, not rerun |
| 3 Geocode | optional rerun of scripts 01–05, 07, 08; checks placement files | 06/06b need a manual Census upload, so they're not in the automatic chain. The rerun chain has not been tested end to end yet |
| 4 Views | checks NTEE, View 1 and View 3 outputs | notebooks with upload cells, so outputs are checked, not rerun |
| 5 Load | `load.py` + `dictionary.py` | scripts |

To make a step fully automatic, convert its notebook to a script that takes file paths
as arguments and replace the check task in `dags/pharos_pipeline.py` (marked `TODO`).

## Reading the run log

```sql
-- last runs
SELECT run_id, status, triggered_by, started_at, finished_at - started_at AS took, error
FROM pharos_ext.pipeline_runs ORDER BY run_id DESC LIMIT 5;

-- match and placement rates over time
SELECT r.run_id, r.started_at::date, m.step, m.metric, m.dimension, m.value
FROM pharos_ext.run_metrics m JOIN pharos_ext.pipeline_runs r USING (run_id)
WHERE r.status = 'success'
  AND (m.metric = 'match_rate_rows_pct' OR (m.metric IN ('placed_pct', 'tract_level_pct') AND m.dimension = 'ALL'))
ORDER BY r.run_id, m.step, m.metric, m.dimension;

-- anything that changed size since the previous run
SELECT table_name, value AS rows_change_pct
FROM pharos_ext.run_metrics
WHERE run_id = (SELECT max(run_id) FROM pharos_ext.pipeline_runs WHERE status = 'success')
  AND metric = 'rows_change_pct_vs_last' AND value <> 0;
```

## Adding a column or table (for teammates)

Send the workstream 1 owner, for each new column: file name, column name, type
(text / integer / numeric / boolean), a one-line description, and allowed values if it's a
fixed list. Keep EIN, ZIP and GEOID columns as text. They go into `schema.yml`; the next
load adds the column and updates the dictionary.

## AI use disclosure

<!-- Check this against what you actually did before submitting, and fill in your email. -->
- **Name / email:** Yanaal Niyazi, [email]
- **AI level:** AI-C
- **Tool:** Claude
- **What the AI did:** Claude designed the `pharos_ext` schema and wrote the loader, the
  run log, the data dictionary generator, the step checks and the Airflow DAGs, and tested
  them against a local Postgres and Airflow 3.1.8 with the team's real outputs.
- **What I checked or changed:** I set up Postgres locally, ran the loader on the real New
  England files, and checked the logged placement rates against the geocoding summary
  (67.4% tract-level, 97.4% placed). I made the key and scope decisions with the team.
