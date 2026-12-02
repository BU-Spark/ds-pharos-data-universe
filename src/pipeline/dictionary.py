"""
Export the data dictionary from schema.yml to docs/ as CSV and Markdown, and the
table definitions as plain SQL (docs/schema.sql) for review before anything is run.

No database needed: the dictionary is generated from the same file that
creates the tables, so the two can't drift apart. load.py writes the same
content into irs_analysis.data_dictionary and irs_analysis.table_catalog.

    python src/pipeline/dictionary.py
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import META_DDL, REPO_ROOT, allowed_text, load_config  # noqa: E402

OUT_DIR = REPO_ROOT / "docs"


def _lit(v):
    return "'" + str(v).replace("'", "''") + "'"


def schema_sql(cfg):
    """CREATE statements equivalent to what load.py creates (load.py adds the run_id / loaded_at audit columns)."""
    s = cfg["schema"]
    out = [f"-- {s} schema: generated from src/pipeline/schema.yml by src/pipeline/dictionary.py.",
           "-- load.py creates these tables itself; this file is for review.", "",
           META_DDL.format(s=s).strip(), ""]
    for t in cfg["tables"].values():
        cols = []
        for c in t["columns"]:
            parts = [f'"{c["name"]}"', c["type"]]
            if c["name"] in t["key"] or not c["nullable"]:
                parts.append("NOT NULL")
            if "allowed" in c:
                parts.append(f'CHECK ("{c["name"]}" IN ({", ".join(_lit(v) for v in c["allowed"])}))')
            if "pattern" in c:
                parts.append(f'CHECK ("{c["name"]}" ~ {_lit(c["pattern"])})')
            lo, hi = c.get("range", [None, None])
            if lo is not None:
                parts.append(f'CHECK ("{c["name"]}" >= {lo})')
            if hi is not None:
                parts.append(f'CHECK ("{c["name"]}" <= {hi})')
            cols.append("    " + " ".join(parts))
        cols += ["    run_id bigint", "    loaded_at timestamptz",
                 f'    PRIMARY KEY ({", ".join(chr(34) + k + chr(34) for k in t["key"])})']
        out += [f"-- {t['description'].strip()}", f"-- One row per {t['grain'].replace('one row per ', '')}.",
                f"CREATE TABLE IF NOT EXISTS {s}.{t['name']} (", ",\n".join(cols), ");", ""]
    return "\n".join(out)


def main():
    cfg = load_config()
    OUT_DIR.mkdir(exist_ok=True)
    rows = []
    md = [f"# Data dictionary: `{cfg['schema']}` schema", "",
          "Generated from `src/pipeline/schema.yml` by `src/pipeline/dictionary.py`. "
          "Do not edit by hand; change schema.yml and rerun.", "",
          "Every load also writes run metrics to `pipeline_runs` and `run_metrics` (see the bottom of this file).", ""]
    md += ["## Tables", ""] + [f"- [`{t['name']}`](#{t['name']}): {t['grain']}" for t in cfg["tables"].values()] + [""]
    for t in cfg["tables"].values():
        md += [f"## `{t['name']}`", "", t["description"].strip(), "",
               f"- **One row per:** {t['grain'].replace('one row per ', '')}",
               f"- **Key:** {', '.join(f'`{k}`' for k in t['key'])}",
               f"- **Source:** `{t.get('source', '')}` ({t.get('owner', '')})",
               f"- **Scope:** {t.get('scope', '')}",
               f"- **Load mode:** {t['load_mode']}"] + ([f"- **Notes:** {t['notes']}"] if t.get("notes") else []) + ["",
               "| Column | Type | Key | Description | Allowed values |", "|---|---|---|---|---|"]
        for c in t["columns"]:
            allowed = allowed_text(c) or ""
            is_key = "yes" if c["name"] in t["key"] else ""
            md.append(f"| `{c['name']}` | {c['type']} | {is_key} | {c['description']} | {allowed} |")
            rows.append({"table": t["name"], "column": c["name"], "type": c["type"], "is_key": bool(is_key),
                         "nullable": c["nullable"], "description": c["description"], "allowed_values": allowed,
                         "source_column": c["from"], "source_file": t.get("source", ""), "owner": t.get("owner", "")})
        md.append("")
    md += ["## Run log tables", "",
           "| Table | One row per | Use |", "|---|---|---|",
           "| `pipeline_runs` | pipeline run | When it ran, status, Airflow run ID, code version, error |",
           "| `run_metrics` | run × step × table × metric × dimension | Row counts, check results, placement and match rates per run, so changes between IRS refreshes are visible |",
           "| `data_dictionary` | table × column | This dictionary, inside Postgres |",
           "| `table_catalog` | table | Description, grain, key, source, owner, last load |", ""]
    with open(OUT_DIR / "data_dictionary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (OUT_DIR / "data_dictionary.md").write_text("\n".join(md))
    (OUT_DIR / "schema.sql").write_text(schema_sql(cfg))
    print(f"Wrote {len(rows)} columns for {len(cfg['tables'])} tables to {OUT_DIR}/ "
          "(data_dictionary.md, data_dictionary.csv, schema.sql)")


if __name__ == "__main__":
    main()
