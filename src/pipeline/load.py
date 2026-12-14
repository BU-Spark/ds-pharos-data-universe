"""
Step 5: load pipeline outputs into the irs_analysis schema in Postgres.

For each table in schema.yml:
  1. create the table if it doesn't exist (and add any new columns from schema.yml)
  2. copy the source file into a temporary staging table
  3. run checks on staging: missing key values, duplicate keys, values that
     break an `allowed` list or `pattern`, file columns missing or not in schema.yml
  4. if every check passes, replace the target rows in ONE transaction
     (replace_all, or replace only the tax years present in the file);
     if any check fails, nothing is changed and the run is marked failed
  5. log row counts, check results and the table's own metrics to run_metrics

It also rewrites data_dictionary and table_catalog from schema.yml, so the
dictionary in the database always matches the tables.

Run by hand:
    export PHAROS_PG_DSN="postgresql://user:pass@localhost:5432/pharos"
    python src/pipeline/load.py                     # every table
    python src/pipeline/load.py --tables org_placement
Airflow passes --run-id so every step of one master-DAG run logs under one run.
"""
import argparse
import logging
import sys
import time

import pandas as pd
from psycopg import sql

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import (REPO_ROOT, allowed_text, connect, ensure_meta, finish_run,  # noqa: E402
                    load_config, log_metrics, qualified, start_run)

log = logging.getLogger("load")
STEP = "load"
AUDIT_COLS = [("run_id", "bigint"), ("loaded_at", "timestamptz")]


class CheckFailed(Exception):
    pass


# ---------- DDL from schema.yml ----------

def column_ddl(c, key):
    parts = [sql.Identifier(c["name"]), sql.SQL(c["type"])]
    if c["name"] in key or not c["nullable"]:
        parts.append(sql.SQL("NOT NULL"))
    if "allowed" in c:
        parts.append(sql.SQL("CHECK ({} IN ({}))").format(
            sql.Identifier(c["name"]), sql.SQL(", ").join(sql.Literal(str(v)) for v in c["allowed"])))
    if "pattern" in c:
        parts.append(sql.SQL("CHECK ({} ~ {})").format(sql.Identifier(c["name"]), sql.Literal(c["pattern"])))
    lo, hi = c.get("range", [None, None])
    if lo is not None:
        parts.append(sql.SQL("CHECK ({} >= {})").format(sql.Identifier(c["name"]), sql.Literal(lo)))
    if hi is not None:
        parts.append(sql.SQL("CHECK ({} <= {})").format(sql.Identifier(c["name"]), sql.Literal(hi)))
    return sql.SQL(" ").join(parts)



def ensure_table(conn, cfg, t):
    schema, name, key = cfg["schema"], t["name"], t["key"]
    cols = [column_ddl(c, key) for c in t["columns"]]
    cols += [sql.SQL("{} {}").format(sql.Identifier(n), sql.SQL(ty)) for n, ty in AUDIT_COLS]
    conn.execute(sql.SQL("CREATE TABLE IF NOT EXISTS {}.{} ({}, PRIMARY KEY ({}))").format(
        sql.Identifier(schema), sql.Identifier(name), sql.SQL(", ").join(cols),
        sql.SQL(", ").join(sql.Identifier(k) for k in key)))
    # Columns added to schema.yml after the table was created
    existing = {r[0] for r in conn.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_schema = %s AND table_name = %s",
        (schema, name))}
    for c in t["columns"]:
        if c["name"] not in existing:
            log.info("%s: adding new column %s", name, c["name"])
            c2 = dict(c, nullable=True)  # existing rows have no value yet
            conn.execute(sql.SQL("ALTER TABLE {}.{} ADD COLUMN {}").format(
                sql.Identifier(schema), sql.Identifier(name), column_ddl(c2, [])))
    # Comments show up in DBeaver / psql \d+ for anyone browsing the schema
    conn.execute(sql.SQL("COMMENT ON TABLE {}.{} IS {}").format(
        sql.Identifier(schema), sql.Identifier(name),
        sql.Literal(f'{t["description"].strip()} Grain: {t["grain"]}.')))
    for c in t["columns"]:
        conn.execute(sql.SQL("COMMENT ON COLUMN {}.{}.{} IS {}").format(
            sql.Identifier(schema), sql.Identifier(name), sql.Identifier(c["name"]),
            sql.Literal(c["description"])))


def sync_dictionary(conn, cfg):
    s = cfg["schema"]
    conn.execute(f"DELETE FROM {s}.data_dictionary")
    rows = []
    for t in cfg["tables"].values():
        for i, c in enumerate(t["columns"], 1):
            rows.append((t["name"], c["name"], i, c["type"], c["name"] in t["key"], c["nullable"],
                         allowed_text(c),
                         c["description"], c["from"]))
        conn.execute(
            f"""INSERT INTO {s}.table_catalog (table_name, description, grain, key_columns, source_file, load_mode, owner, scope, notes)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (table_name) DO UPDATE SET description = EXCLUDED.description, grain = EXCLUDED.grain,
                  key_columns = EXCLUDED.key_columns, source_file = EXCLUDED.source_file,
                  load_mode = EXCLUDED.load_mode, owner = EXCLUDED.owner, scope = EXCLUDED.scope, notes = EXCLUDED.notes""",
            (t["name"], t["description"].strip(), t["grain"], ", ".join(t["key"]), t.get("source"),
             str(t["load_mode"]), t.get("owner"), t.get("scope"), t.get("notes")))
    with conn.cursor() as cur:
        cur.executemany(f"INSERT INTO {s}.data_dictionary VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)", rows)


# ---------- reading the source file ----------

INT_TYPES = {"smallint", "integer", "bigint"}
_INT_RE = r"^-?[0-9]+$"
_NUM_RE = r"^-?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][-+]?[0-9]+)?$"
TYPE_PATTERNS = {"smallint": _INT_RE, "integer": _INT_RE, "bigint": _INT_RE,
                 "numeric": _NUM_RE, "double precision": _NUM_RE, "boolean": r"^(true|false)$"}


def read_source(t):
    path = REPO_ROOT / t["source"]
    if not path.exists():
        raise FileNotFoundError(f"{t['name']}: source file not found: {path}")
    if path.suffix == ".parquet":
        df = pd.read_parquet(path).astype("string")
    else:
        df = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])

    wanted = {c["from"]: c for c in t["columns"]}
    ignored = set(t.get("ignore_columns", []))
    missing = [f for f in wanted if f not in df.columns]
    unmapped = [f for f in df.columns if f not in wanted and f not in ignored]
    if missing:
        raise CheckFailed(f"{t['name']}: columns in schema.yml but not in the file: {missing}")

    out = pd.DataFrame(index=df.index)
    for src, c in wanted.items():
        s = df[src].astype("string").str.strip().replace("", pd.NA)
        if c["type"] in INT_TYPES:
            s = s.str.replace(r"\.0+$", "", regex=True)       # 3.0 -> 3 (pandas writes ints as floats when NaN present)
        if c["type"] == "boolean":
            s = s.str.lower().map({"true": "true", "false": "false", "1": "true", "0": "false",
                                   "t": "true", "f": "false", "yes": "true", "no": "false"})
        out[c["name"]] = s
    return out, unmapped


# ---------- load one table ----------

def load_table(cfg, t, run_id):
    schema, name, key = cfg["schema"], t["name"], t["key"]
    target = sql.Identifier(schema, name)
    started = time.time()
    df, unmapped = read_source(t)
    metrics = [("rows_in_file", "ALL", len(df)), ("unmapped_columns", "ALL", len(unmapped))]
    if unmapped:
        log.warning("%s: file columns not in schema.yml (not loaded): %s", name, unmapped)

    cols = [c["name"] for c in t["columns"]]
    col_ids = sql.SQL(", ").join(sql.Identifier(c) for c in cols)

    with connect() as conn:
        ensure_meta(conn, cfg)
        ensure_table(conn, cfg, t)
        sync_dictionary(conn, cfg)

        # Staging: same columns, all text, no constraints, so bad rows land and can be counted
        conn.execute(sql.SQL("CREATE TEMP TABLE stg ({}) ON COMMIT DROP").format(
            sql.SQL(", ").join(sql.SQL("{} text").format(sql.Identifier(c)) for c in cols)))
        with conn.cursor().copy(sql.SQL("COPY stg ({}) FROM STDIN").format(col_ids)) as cp:
            for row in df.itertuples(index=False, name=None):
                cp.write_row([None if pd.isna(v) else v for v in row])

        # ---- checks ----
        checks = {}
        key_null = sql.SQL(" OR ").join(sql.SQL("{} IS NULL").format(sql.Identifier(k)) for k in key)
        checks["null_keys"] = conn.execute(sql.SQL("SELECT count(*) FROM stg WHERE {}").format(key_null)).fetchone()[0]
        key_ids = sql.SQL(", ").join(sql.Identifier(k) for k in key)
        checks["duplicate_keys"] = conn.execute(sql.SQL(
            "SELECT count(*) FROM (SELECT 1 FROM stg GROUP BY {} HAVING count(*) > 1) d").format(key_ids)).fetchone()[0]
        for c in t["columns"]:
            col = sql.Identifier(c["name"])
            if not c["nullable"] and c["name"] not in key:
                n = conn.execute(sql.SQL("SELECT count(*) FROM stg WHERE {} IS NULL").format(col)).fetchone()[0]
                if n:
                    checks[f"null:{c['name']}"] = n
            if "allowed" in c:
                n = conn.execute(sql.SQL("SELECT count(*) FROM stg WHERE {} IS NOT NULL AND {} NOT IN ({})").format(
                    col, col, sql.SQL(", ").join(sql.Literal(str(v)) for v in c["allowed"]))).fetchone()[0]
                if n:
                    checks[f"not_allowed:{c['name']}"] = n
            if "pattern" in c:
                n = conn.execute(sql.SQL("SELECT count(*) FROM stg WHERE {} IS NOT NULL AND {} !~ {}").format(
                    col, col, sql.Literal(c["pattern"]))).fetchone()[0]
                if n:
                    checks[f"bad_pattern:{c['name']}"] = n
            # values that can't be converted to the column's type (clearer than a cast error later)
            type_re = TYPE_PATTERNS.get(c["type"])
            if type_re:
                n = conn.execute(sql.SQL("SELECT count(*) FROM stg WHERE {} IS NOT NULL AND {} !~ {}").format(
                    col, col, sql.Literal(type_re))).fetchone()[0]
                if n:
                    checks[f"bad_type:{c['name']}"] = n
            if "range" in c and not checks.get(f"bad_type:{c['name']}"):
                lo, hi = c["range"]
                conds = []
                if lo is not None:
                    conds.append(sql.SQL("{}::numeric < {}").format(col, sql.Literal(lo)))
                if hi is not None:
                    conds.append(sql.SQL("{}::numeric > {}").format(col, sql.Literal(hi)))
                n = conn.execute(sql.SQL("SELECT count(*) FROM stg WHERE {} IS NOT NULL AND ({})").format(
                    col, sql.SQL(" OR ").join(conds))).fetchone()[0]
                if n:
                    checks[f"out_of_range:{c['name']}"] = n
        metrics += [("check_" + k, "ALL", v) for k, v in checks.items()]
        failed = {k: v for k, v in checks.items() if v}
        if failed:
            log_metrics(cfg, run_id, STEP, name, metrics)
            raise CheckFailed(f"{name}: checks failed, nothing loaded: {failed}")

        # ---- replace ----
        mode = t["load_mode"]
        if mode == "replace_all":
            deleted = conn.execute(sql.SQL("DELETE FROM {}").format(target)).rowcount
        else:
            by = mode["replace_by"]
            by_ids = sql.SQL(", ").join(sql.Identifier(b) for b in by)
            by_cast = sql.SQL(", ").join(
                sql.SQL("{}::{}").format(sql.Identifier(b), sql.SQL(next(c["type"] for c in t["columns"] if c["name"] == b)))
                for b in by)
            deleted = conn.execute(sql.SQL("DELETE FROM {} WHERE ({}) IN (SELECT DISTINCT {} FROM stg)").format(
                target, by_ids, by_cast)).rowcount
        casts = sql.SQL(", ").join(
            sql.SQL("{}::{}").format(sql.Identifier(c["name"]), sql.SQL(c["type"])) for c in t["columns"])
        inserted = conn.execute(sql.SQL("INSERT INTO {} ({}, run_id, loaded_at) SELECT {}, %s, now() FROM stg").format(
            target, col_ids, casts), (run_id,)).rowcount
        conn.execute(f"UPDATE {schema}.table_catalog SET last_loaded_run_id = %s, last_loaded_at = now() "
                     "WHERE table_name = %s", (run_id, name))
        total = conn.execute(sql.SQL("SELECT count(*) FROM {}").format(target)).fetchone()[0]
        metrics += [("rows_deleted", "ALL", deleted), ("rows_inserted", "ALL", inserted), ("rows_in_table", "ALL", total)]

        # ---- table's own metrics (placement rates, match rates, ...) ----
        if t.get("metrics"):
            q = (t["metrics"].replace("{table}", qualified(cfg, name)).replace("{schema}", schema)
                 .replace("{run_id}", str(int(run_id))))
            metrics += [tuple(r) for r in conn.execute(q).fetchall()]

        # ---- change vs. the last successful load of this table ----
        prev = conn.execute(f"""
            SELECT m.value FROM {schema}.run_metrics m JOIN {schema}.pipeline_runs r USING (run_id)
            WHERE m.step = %s AND m.table_name = %s AND m.metric = 'rows_in_table' AND m.dimension = 'ALL'
              AND r.status = 'success' AND m.run_id <> %s
            ORDER BY m.run_id DESC LIMIT 1""", (STEP, name, run_id)).fetchone()
        if prev and prev[0]:
            metrics.append(("rows_change_pct_vs_last", "ALL", round(100.0 * (total - float(prev[0])) / float(prev[0]), 2)))
        conn.commit()

    metrics.append(("seconds", "ALL", round(time.time() - started, 1)))
    log_metrics(cfg, run_id, STEP, name, metrics)
    log.info("%s: %s rows in file, %s replaced, %s inserted, %s in table (%.1fs)",
             name, len(df), deleted, inserted, total, time.time() - started)
    return inserted


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tables", nargs="*", help="tables to load (default: all in schema.yml)")
    ap.add_argument("--run-id", type=int, help="existing pipeline_runs.run_id (set by Airflow)")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    cfg = load_config()
    names = a.tables or list(cfg["tables"])
    unknown = [n for n in names if n not in cfg["tables"]]
    if unknown:
        raise SystemExit(f"Not in schema.yml: {unknown}")

    own_run = a.run_id is None
    run_id = a.run_id or start_run(cfg, triggered_by="manual")
    log.info("run_id %s, schema %s, tables %s", run_id, cfg["schema"], names)
    try:
        for n in names:
            load_table(cfg, cfg["tables"][n], run_id)
    except Exception as e:
        if own_run:
            finish_run(cfg, run_id, "failed", str(e)[:2000])
        raise
    if own_run:
        finish_run(cfg, run_id, "success")
    return run_id


if __name__ == "__main__":
    main()
