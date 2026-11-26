"""
Airflow DAGs for the Pharos "Extend the Data Universe" pipeline.

Same pattern as Pharos's own setup: one DAG per step, plus a master DAG that
triggers them in order and waits for each to finish.

    pharos_master
      start_run ─> step1_extract ─> step2_match ─> step3_geocode ─> step4_views ─> step5_load ─> finish_run

Every task logs to pharos_ext.pipeline_runs / run_metrics under the master
run's run_id, so one run = one row in pipeline_runs with all its numbers.
Each step DAG can also be triggered on its own (it then opens its own run).

Setup (local Airflow):
    pip install apache-airflow "psycopg[binary]" pyyaml pandas pyarrow rapidfuzz
    export AIRFLOW__CORE__DAGS_FOLDER=<repo>/dags      (or copy this file into your dags folder
                                                         and set PHAROS_REPO=<repo>)
    export PHAROS_PG_DSN="postgresql://user:pass@localhost:5432/pharos"
        - or create an Airflow connection with id `pharos_postgres` instead
    airflow standalone

Trigger params (master DAG, passed down to the steps):
    rerun_matching   False = use the published matching outputs and log their rates;
                     True  = rerun fuzzy_match.py + match_rate_table.py first
    rerun_geocoding  False = use the published placement files;
                     True  = rerun the New England geocoding scripts (needs Census API access)
    pull_acs         True  = pull ACS 5-year tract data for the six states (needs CENSUS_API_KEY)
    match_sample     sample used by the matching scripts (filer_ma, recipient_ma, all)

Works on Airflow 3.x (tested on 3.1.8) and 2.x.
"""
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

try:  # Airflow 3
    from airflow.sdk import dag, task, Param
    from airflow.providers.standard.operators.bash import BashOperator
    from airflow.providers.standard.operators.trigger_dagrun import TriggerDagRunOperator
except ImportError:  # Airflow 2
    from airflow.decorators import dag, task
    from airflow.models.param import Param
    from airflow.operators.bash import BashOperator
    from airflow.operators.trigger_dagrun import TriggerDagRunOperator

REPO = Path(os.environ.get("PHAROS_REPO", Path(__file__).resolve().parents[1]))
PY = os.environ.get("PHAROS_PYTHON", sys.executable)   # Python with the pipeline's packages
sys.path.insert(0, str(REPO / "src" / "pipeline"))

DEFAULT_ARGS = {"owner": "pharos-ds539", "retries": 0, "retry_delay": timedelta(minutes=5)}
COMMON = dict(start_date=datetime(2026, 1, 1), catchup=False, default_args=DEFAULT_ARGS,
              render_template_as_native_obj=True, tags=["pharos"])
PARAMS = {
    "rerun_matching": Param(False, type="boolean", description="Rerun fuzzy matching + match-rate table"),
    "rerun_geocoding": Param(False, type="boolean", description="Rerun New England geocoding scripts"),
    "pull_acs": Param(False, type="boolean", description="Pull ACS 5-year tract data (needs CENSUS_API_KEY)"),
    "match_sample": Param("filer_ma", enum=["filer_ma", "recipient_ma", "all"], description="Matching sample"),
}
NE_STATE_FIPS = ["09", "23", "25", "33", "44", "50"]  # CT ME MA NH RI VT


def _dsn_env():
    """PHAROS_PG_DSN from the environment, or from the Airflow connection `pharos_postgres`."""
    if not os.environ.get("PHAROS_PG_DSN"):
        try:
            try:
                from airflow.sdk import BaseHook
            except ImportError:
                from airflow.hooks.base import BaseHook
            os.environ["PHAROS_PG_DSN"] = BaseHook.get_connection("pharos_postgres").get_uri() \
                .replace("postgres://", "postgresql://", 1)
        except Exception:
            pass
    return {"PHAROS_PG_DSN": os.environ.get("PHAROS_PG_DSN", "")}


def _bash(task_id, cmd, **kw):
    """Run a repo script with the pipeline's Python, from the repo root."""
    return BashOperator(task_id=task_id, bash_command=f"cd {REPO} && {cmd}",
                        env=_dsn_env(), append_env=True, **kw)


RUN_ID = "{{ ti.xcom_pull(task_ids='resolve_run') }}"


# ---------- tasks shared by every step DAG ----------

@task
def resolve_run(**context):
    """Use the master's run_id if triggered by the master; otherwise open a new run."""
    _dsn_env()
    from common import load_config, start_run
    conf = context["dag_run"].conf or {}
    if conf.get("run_id"):
        return int(conf["run_id"])
    return start_run(load_config(), triggered_by="airflow", airflow_run_id=context["dag_run"].run_id)


@task(trigger_rule="all_success")
def close_run_ok(pharos_run_id, **context):
    """Mark the run successful, unless the master owns it (it closes the run itself)."""
    if not (context["dag_run"].conf or {}).get("run_id"):
        _dsn_env()
        from common import finish_run, load_config
        finish_run(load_config(), pharos_run_id, "success")


@task(trigger_rule="one_failed")
def close_run_failed(pharos_run_id, **context):
    if not (context["dag_run"].conf or {}).get("run_id"):
        _dsn_env()
        from common import finish_run, load_config
        finish_run(load_config(), pharos_run_id, "failed", f"{context['dag'].dag_id} failed; see Airflow logs")


def _with_run_log(body):
    """resolve_run >> body tasks >> close_run_ok / close_run_failed"""
    rid = resolve_run()
    first, last = body(rid)
    rid >> first
    last >> [close_run_ok(rid), close_run_failed(rid)]


@task.short_circuit(ignore_downstream_trigger_rules=False)
def flag_is_set(name, **context):
    """Skip the rerun tasks when the flag is False (the checks after them still run)."""
    return bool(context["params"].get(name))


# ---------- step 1: extract ----------

@dag(dag_id="pharos_step1_extract", schedule=None, params=PARAMS, **COMMON,
     doc_md="Check the client's IRS extracts (log which are present and their size). "
            "Optionally pull ACS 5-year tract data for the six New England states.")
def step1_extract():
    def body(rid):
        check = _bash("check_extracts", f"{PY} src/pipeline/steps.py check-extracts --run-id {RUN_ID}")
        gate = flag_is_set.override(task_id="pull_acs_enabled")("pull_acs")
        pulls = [_bash(f"pull_acs_{f}", f"{PY} src/04_acs_pull.py --state {f} --county '*'") for f in NE_STATE_FIPS]
        done = _bash("extract_done", "echo extract step done", trigger_rule="none_failed")
        rid >> check >> gate >> pulls >> done
        check >> done
        return check, done
    _with_run_log(body)


# ---------- step 2: match ----------

@dag(dag_id="pharos_step2_match", schedule=None, params=PARAMS, **COMMON,
     doc_md="PF grant recipients -> EINs. Checks the Task 3 matching outputs, optionally reruns fuzzy "
            "matching and the match-rate table, then logs match rates (rows and dollars, standard and strict, "
            "before/after fuzzy) to run_metrics.")
def step2_match():
    def body(rid):
        # TODO(workstream 2): Task 3 is a Colab notebook (task3_pf_recipient_matching.ipynb).
        # Once it is a script, run it here instead of only checking its outputs.
        check = _bash("check_task3_outputs", f"{PY} src/pipeline/steps.py check-match-inputs --run-id {RUN_ID}")
        gate = flag_is_set.override(task_id="rerun_matching_enabled")("rerun_matching")
        fuzzy = _bash("fuzzy_match", f"{PY} src/fuzzy_matching/fuzzy_match.py --sample {{{{ params.match_sample }}}}",
                      execution_timeout=timedelta(hours=3))
        table = _bash("match_rate_table", f"{PY} src/fuzzy_matching/match_rate_table.py --sample {{{{ params.match_sample }}}}")
        rates = _bash("log_match_rates", f"{PY} src/pipeline/steps.py log-match-rates --sample {{{{ params.match_sample }}}} "
                      f"--run-id {RUN_ID}", trigger_rule="none_failed")
        rid >> check >> gate >> fuzzy >> table >> rates
        check >> rates
        return check, rates
    _with_run_log(body)


# ---------- step 3: geocode ----------

GEOCODE_SCRIPTS = ["01_extract_ne_addresses.py", "02_clean_ne_addresses.py", "03_census_batches.py",
                   "04_submit_census_batches.py", "05_merge_geocode_results.py", "07_apply_retry.py",
                   "08_zip_fallback.py"]


@dag(dag_id="pharos_step3_geocode", schedule=None, params=PARAMS, **COMMON,
     doc_md="Filer address -> census tract (direct geocode, retry, ZIP fallback). Optionally reruns the "
            "New England geocoding scripts; always checks the placement files and logs their size and age.")
def step3_geocode():
    def body(rid):
        gate = flag_is_set.override(task_id="rerun_geocoding_enabled")("rerun_geocoding")
        # 06 / 06b (retry batches) need a manual upload to the Census website, so they are not
        # in the automatic chain; 07 applies whatever retry results are already in the folder.
        prev = gate
        for s in GEOCODE_SCRIPTS:
            t = _bash("geocode_" + s.split("_", 1)[0],
                      f"cd src/task3-newengland-geocoding && {PY} {s}", execution_timeout=timedelta(hours=2))
            prev >> t
            prev = t
        # The check must not be a direct child of the short-circuit gate, or it is skipped with the scripts.
        check = _bash("check_placement_outputs",
                      f"{PY} src/pipeline/steps.py check-geocode-outputs --run-id {RUN_ID}", trigger_rule="none_failed")
        rid >> gate
        rid >> check
        prev >> check
        return gate, check
    _with_run_log(body)


# ---------- step 4: views (ACS join, NTEE, View 1, View 3) ----------

@dag(dag_id="pharos_step4_views", schedule=None, params=PARAMS, **COMMON,
     doc_md="ACS join and the view tables (NTEE categories, View 1 density vs. need, View 3 nonprofit mix). "
            "These are notebooks today, so this step checks their published outputs.")
def step4_views():
    def body(rid):
        # TODO(workstreams 3 & 4): replace with the view scripts once the notebooks are converted.
        check = _bash("check_view_outputs", f"{PY} src/pipeline/steps.py check-view-outputs --run-id {RUN_ID}")
        rid >> check
        return check, check
    _with_run_log(body)


# ---------- step 5: load ----------

@dag(dag_id="pharos_step5_load", schedule=None, params=PARAMS, **COMMON,
     doc_md="Load every table in src/pipeline/schema.yml into the pharos_ext schema (with checks), "
            "refresh the data dictionary, and log row counts, placement rates and cross-checks.")
def step5_load():
    def body(rid):
        load = _bash("load_tables", f"{PY} src/pipeline/load.py --run-id {RUN_ID}")
        dictionary = _bash("export_dictionary", f"{PY} src/pipeline/dictionary.py")
        rid >> load >> dictionary
        return load, dictionary
    _with_run_log(body)


# ---------- master ----------

STEPS = ["pharos_step1_extract", "pharos_step2_match", "pharos_step3_geocode",
         "pharos_step4_views", "pharos_step5_load"]


@task
def start_run(**context):
    _dsn_env()
    from common import load_config, start_run as _start
    return _start(load_config(), triggered_by="airflow", airflow_run_id=context["dag_run"].run_id)


@task(trigger_rule="all_success")
def finish_run_ok(pharos_run_id):
    _dsn_env()
    from common import finish_run, load_config
    finish_run(load_config(), pharos_run_id, "success")


@task(trigger_rule="one_failed")
def finish_run_failed(pharos_run_id):
    _dsn_env()
    from common import finish_run, load_config
    finish_run(load_config(), pharos_run_id, "failed", "a step DAG failed; see Airflow logs")


@dag(dag_id="pharos_master", schedule=None, params=PARAMS, **COMMON,
     doc_md="Runs the five Pharos step DAGs in order (extract, match, geocode, views, load) under one "
            "run_id. Set a monthly schedule to follow the IRS data refresh.")
def master():
    rid = start_run()
    conf = {"run_id": "{{ ti.xcom_pull(task_ids='start_run') }}",
            "rerun_matching": "{{ params.rerun_matching }}", "rerun_geocoding": "{{ params.rerun_geocoding }}",
            "pull_acs": "{{ params.pull_acs }}", "match_sample": "{{ params.match_sample }}"}
    prev = rid
    triggers = []
    for dag_id in STEPS:
        t = TriggerDagRunOperator(task_id=f"run_{dag_id.replace('pharos_', '')}", trigger_dag_id=dag_id,
                                  conf=conf, wait_for_completion=True, poke_interval=10,
                                  allowed_states=["success"], failed_states=["failed"])
        prev >> t
        prev = t
        triggers.append(t)
    prev >> finish_run_ok(rid)
    triggers >> finish_run_failed(rid)


step1_extract()
step2_match()
step3_geocode()
step4_views()
step5_load()
master()
