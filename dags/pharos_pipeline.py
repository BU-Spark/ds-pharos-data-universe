"""
Airflow DAGs for the Pharos "Extend the Data Universe" pipeline.

Same pattern as Pharos's own setup: one DAG per step, plus a master DAG that
triggers them in order and waits for each to finish.

    pharos_master
      start_run ─> step1_extract ─> step2_match ─> step3_geocode ─> step4_views ─> step5_load ─> finish_run

Every task logs to irs_analysis.pipeline_runs / run_metrics under the master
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
    rerun_view1  False = use the published View 1 tables;
                 True  = rerun View 1 from the placement file (needs CENSUS_API_KEY, internet,
                         and data/outputs/view1_inputs/ma_tract_kpi1.csv + ma_bmf_ntee.csv)
    build_map    True  = build the combined interactive map at the end of step 4
                         (downloads Census boundary files on the first run, then cached)

What runs where:
    step 1 extract  checks the client's IRS extracts
    step 2 match    checks the New England matching outputs (Colab, src/ne-matching) and logs
                    the published match rates by state
    step 3 geocode  checks filer and recipient placement (needs a manual Census batch upload)
    step 4 views    runs View 1 (optional) and View 3, checks View 2 (Colab), builds the map (optional)
    step 5 load     loads every table in src/pipeline/schema.yml, recomputes match rates from the
                    grants table and compares them with the published ones, exports the dictionary

Tested on Airflow 3.0.3 and 3.1.8.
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
    "rerun_view1": Param(False, type="boolean",
                         description="Rerun View 1 from the placement file (needs CENSUS_API_KEY and internet)"),
    "build_map": Param(False, type="boolean",
                       description="Build the combined interactive map (downloads Census boundaries the first time)"),
}
OUT = "data/outputs"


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
     doc_md="Check the client's IRS extracts in data/raw (log which are present and their size).")
def step1_extract():
    def body(rid):
        check = _bash("check_extracts", f"{PY} src/pipeline/steps.py check-extracts --run-id {RUN_ID}")
        rid >> check
        return check, check
    _with_run_log(body)


# ---------- step 2: match ----------

@dag(dag_id="pharos_step2_match", schedule=None, params=PARAMS, **COMMON,
     doc_md="PF grant recipients -> EINs for New England. The matching runs in Colab (src/ne-matching); "
            "this step checks its outputs and logs the published match rates by foundation and recipient state.")
def step2_match():
    def body(rid):
        check = _bash("check_match_outputs", f"{PY} src/pipeline/steps.py check-match-outputs --run-id {RUN_ID}")
        rates = _bash("log_published_match_rates", f"{PY} src/pipeline/steps.py log-match-rates --run-id {RUN_ID}")
        rid >> check >> rates
        return check, rates
    _with_run_log(body)


# ---------- step 3: geocode ----------

@dag(dag_id="pharos_step3_geocode", schedule=None, params=PARAMS, **COMMON,
     doc_md="Filer and grant-recipient addresses -> census tracts. Geocoding needs a manual upload to the Census "
            "batch geocoder (src/task3-newengland-geocoding, src/task3-recipient-geocoding); this step checks the "
            "placement files and logs their size and age.")
def step3_geocode():
    def body(rid):
        check = _bash("check_placement_outputs",
                      f"{PY} src/pipeline/steps.py check-geocode-outputs --run-id {RUN_ID}")
        rid >> check
        return check, check
    _with_run_log(body)


# ---------- step 4: views (ACS join, View 1, View 3, View 2 check, combined map) ----------

VIEW1 = (f"{PY} src/view1-density-by-type/view1_density_by_type.py "
         f"--placement {OUT}/ne_geocoding/placement/ne_placement_org.csv "
         f"--tracts {OUT}/view1_inputs/ma_tract_kpi1.csv --ntee {OUT}/view1_inputs/ma_bmf_ntee.csv "
         f"--out {OUT}/view1_density_by_type --geo-cache data/cache/geo --no-maps")
VIEW3 = (f"{PY} src/view3-nonprofit-mix/view3_nonprofit_mix.py "
         f"--tracts {OUT}/view1_density_by_type/tracts_by_type.csv --towns {OUT}/view1_density_by_type/towns_by_type.csv "
         f"--out-dir {OUT}/view3_nonprofit_mix --skip-charts --skip-map")
V2 = f"{OUT}/view2_where_money_lands"
MAP = (f"mkdir -p {OUT}/combined_map && "
       f"V2=''; [ -f {V2}/view2_tracts.csv ] && V2='--view2-tracts {V2}/view2_tracts.csv --view2-towns {V2}/view2_towns.csv'; "
       f"{PY} src/combined-map/combined_map.py "
       f"--view1-tracts {OUT}/view1_density_by_type/tracts_by_type.csv --view1-towns {OUT}/view1_density_by_type/towns_by_type.csv "
       f"$V2 --view3-tracts {OUT}/view3_nonprofit_mix/view3_tracts.csv --view3-towns {OUT}/view3_nonprofit_mix/view3_towns.csv "
       f"--out {OUT}/combined_map/combined_map.html --geo-cache data/cache/geo")


@dag(dag_id="pharos_step4_views", schedule=None, params=PARAMS, **COMMON,
     doc_md="Views: optionally reruns View 1 (density vs. need, joins ACS), always reruns View 3 (nonprofit mix) "
            "from View 1's tables, checks View 2 (Colab) and the other view outputs, and optionally builds the "
            "combined interactive map.")
def step4_views():
    def body(rid):
        gate_v1 = flag_is_set.override(task_id="rerun_view1_enabled")("rerun_view1")
        view1 = _bash("view1_density_by_type", VIEW1, execution_timeout=timedelta(hours=1))
        # Not a direct child of the gate, so it runs whether or not View 1 was rerun.
        view3 = _bash("view3_nonprofit_mix", VIEW3, trigger_rule="none_failed")
        check = _bash("check_view_outputs", f"{PY} src/pipeline/steps.py check-view-outputs --run-id {RUN_ID}")
        gate_map = flag_is_set.override(task_id="build_map_enabled")("build_map")
        build_map = _bash("combined_map", MAP, execution_timeout=timedelta(hours=1))
        done = _bash("views_done", "echo views step done", trigger_rule="none_failed")
        rid >> gate_v1 >> view1 >> view3
        rid >> view3
        view3 >> check >> gate_map >> build_map >> done
        check >> done
        return gate_v1, done
    _with_run_log(body)


# ---------- step 5: load ----------

@dag(dag_id="pharos_step5_load", schedule=None, params=PARAMS, **COMMON,
     doc_md="Load every table in src/pipeline/schema.yml into the irs_analysis schema (with checks), "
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
            "run_id. Set a monthly schedule (e.g. schedule=\"@monthly\") to follow the IRS data refresh.")
def master():
    rid = start_run()
    conf = {"run_id": "{{ ti.xcom_pull(task_ids='start_run') }}",
            "rerun_view1": "{{ params.rerun_view1 }}", "build_map": "{{ params.build_map }}"}
    prev = rid
    triggers = []
    for dag_id in STEPS:
        t = TriggerDagRunOperator(task_id=f"run_{dag_id.replace('pharos_', '')}", trigger_dag_id=dag_id,
                                  conf=conf, wait_for_completion=True, poke_interval=10, deferrable=True,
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
