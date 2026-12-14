"""
Shared pieces for the pipeline: config (schema.yml), the database connection,
and the run log (pipeline_runs / run_metrics).

Connection: set PHAROS_PG_DSN, e.g.
    export PHAROS_PG_DSN="postgresql://user:password@localhost:5432/pharos"
Never commit the DSN; put it in .env (already in .gitignore).

Schema: comes from schema.yml (irs_analysis). Override with PHAROS_SCHEMA to test
in a scratch schema without touching the real one.
"""
import os
import subprocess
from pathlib import Path

import psycopg
import yaml

PIPELINE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PIPELINE_DIR.parents[1]
SCHEMA_FILE = PIPELINE_DIR / "schema.yml"


# ---------- config ----------

def load_config():
    with open(SCHEMA_FILE) as f:
        cfg = yaml.safe_load(f)
    cfg["schema"] = os.environ.get("PHAROS_SCHEMA", cfg["schema"])
    for name, t in cfg["tables"].items():
        t["name"] = name
        for c in t["columns"]:
            c.setdefault("from", c["name"])
            c.setdefault("nullable", c["name"] not in t["key"])
    return cfg


def allowed_text(c):
    """Allowed values / range as shown in the data dictionary."""
    if "allowed" in c:
        return ", ".join(map(str, c["allowed"]))
    if "range" in c:
        lo, hi = c["range"]
        return f">= {lo}" if hi is None else f"<= {hi}" if lo is None else f"{lo} to {hi}"
    return None


def qualified(cfg, table):
    return f'{cfg["schema"]}.{table}'


# ---------- database ----------

def connect(autocommit=False):
    dsn = os.environ.get("PHAROS_PG_DSN")
    if not dsn:
        raise SystemExit("Set PHAROS_PG_DSN first, e.g. postgresql://user:pass@localhost:5432/pharos")
    return psycopg.connect(dsn, autocommit=autocommit)


META_DDL = """
CREATE SCHEMA IF NOT EXISTS {s};

-- One row per pipeline run (a master-DAG run, or a single step run by hand).
CREATE TABLE IF NOT EXISTS {s}.pipeline_runs (
    run_id         bigserial PRIMARY KEY,
    started_at     timestamptz NOT NULL DEFAULT now(),
    finished_at    timestamptz,
    status         text NOT NULL DEFAULT 'running'
                   CHECK (status IN ('running', 'success', 'failed')),
    triggered_by   text,          -- 'airflow' or 'manual'
    airflow_run_id text,          -- Airflow dag_run.run_id, when run from Airflow
    git_sha        text,          -- code version that ran
    error          text
);

-- Every number we want to track over time: row counts, match rates,
-- placement rates, check failures. One row per (run, step, table, metric, dimension).
CREATE TABLE IF NOT EXISTS {s}.run_metrics (
    run_id      bigint NOT NULL REFERENCES {s}.pipeline_runs(run_id),
    step        text   NOT NULL,      -- e.g. 'load', 'match', 'geocode'
    table_name  text   NOT NULL,      -- '' when not about one table
    metric      text   NOT NULL,      -- e.g. 'rows', 'placed_pct', 'match_rate_rows'
    dimension   text   NOT NULL DEFAULT 'ALL',  -- e.g. a state, a method, or 'ALL'
    value       numeric,
    recorded_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, step, table_name, metric, dimension)
);

-- The data dictionary: generated from schema.yml on every load.
CREATE TABLE IF NOT EXISTS {s}.data_dictionary (
    table_name   text NOT NULL,
    column_name  text NOT NULL,
    position     int  NOT NULL,
    data_type    text NOT NULL,
    is_key       boolean NOT NULL,
    nullable     boolean NOT NULL,
    allowed_values text,
    description  text NOT NULL,
    source_column text,
    PRIMARY KEY (table_name, column_name)
);

-- One row per table: what it is, its grain, key, source and owner.
CREATE TABLE IF NOT EXISTS {s}.table_catalog (
    table_name  text PRIMARY KEY,
    description text NOT NULL,
    grain       text NOT NULL,
    key_columns text NOT NULL,
    source_file text,
    load_mode   text,
    owner       text,
    scope       text,
    last_loaded_run_id bigint,
    last_loaded_at     timestamptz
);
ALTER TABLE {s}.table_catalog ADD COLUMN IF NOT EXISTS notes text;
"""


def ensure_meta(conn, cfg):
    conn.execute(META_DDL.format(s=cfg["schema"]))


# ---------- run log ----------

def git_sha():
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"],
                                       cwd=REPO_ROOT, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return None


def start_run(cfg, triggered_by="manual", airflow_run_id=None):
    """Create a pipeline_runs row and return its run_id."""
    with connect(autocommit=True) as c:
        ensure_meta(c, cfg)
        row = c.execute(
            f"INSERT INTO {cfg['schema']}.pipeline_runs (triggered_by, airflow_run_id, git_sha) "
            "VALUES (%s, %s, %s) RETURNING run_id",
            (triggered_by, airflow_run_id, git_sha())).fetchone()
    return row[0]


def finish_run(cfg, run_id, status, error=None):
    with connect(autocommit=True) as c:
        c.execute(f"UPDATE {cfg['schema']}.pipeline_runs SET finished_at = now(), status = %s, error = %s "
                  "WHERE run_id = %s", (status, error, run_id))


def log_metrics(cfg, run_id, step, table_name, rows):
    """rows: iterable of (metric, dimension, value). Written on its own connection so
    metrics survive even when the load transaction rolls back."""
    rows = [(run_id, step, table_name or "", m, str(d) if d is not None else "ALL",
             None if v is None else float(v)) for m, d, v in rows]
    if not rows:
        return
    with connect(autocommit=True) as c:
        with c.cursor() as cur:
            cur.executemany(
                f"INSERT INTO {cfg['schema']}.run_metrics (run_id, step, table_name, metric, dimension, value) "
                "VALUES (%s, %s, %s, %s, %s, %s) "
                "ON CONFLICT (run_id, step, table_name, metric, dimension) DO UPDATE "
                "SET value = EXCLUDED.value, recorded_at = now()", rows)


