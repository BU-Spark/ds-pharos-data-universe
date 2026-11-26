"""
Checks and metric logging for each pipeline step, used by the Airflow DAGs
(dags/pharos_pipeline.py). Each function can also be run by hand:

    python src/pipeline/steps.py check-extracts
    python src/pipeline/steps.py check-match-inputs
    python src/pipeline/steps.py log-match-rates --sample filer_ma
    python src/pipeline/steps.py check-geocode-outputs
    python src/pipeline/steps.py check-view-outputs

Every function logs to run_metrics under the given run_id (or a new manual run).

Why "check" steps: some steps aren't scripts yet (the PF recipient matching is
a Colab notebook; Views 1 and 3 are notebooks with upload cells; geocoding
retries need a manual upload to the Census website). For those, the DAG checks
that the published output files exist, logs their row counts and age, and the
load step loads them. When a step becomes a script, swap its check for the
script (see the TODOs in the DAG file).
"""
import argparse
import csv
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import REPO_ROOT, finish_run, load_config, log_metrics, start_run  # noqa: E402

sys.path.insert(0, str(REPO_ROOT / "src"))
log = logging.getLogger("steps")

# Published outputs each step must produce (paths relative to the repo root)
MATCH_INPUTS = [
    "data/raw/pf_recipient_matching/pf_recipients_matched.parquet",
    "data/raw/pf_recipient_matching/pf_recipients_for_fuzzy.parquet",
    "data/raw/pf_recipient_matching/reference_name_index.parquet",
]
GEOCODE_OUTPUTS = [
    "data/outputs/ne_geocoding/placement/ne_placement_filing.csv",
    "data/outputs/ne_geocoding/placement/ne_placement_org.csv",
]
VIEW_OUTPUTS = [
    "data/outputs/ntee_categories/ne_org_ntee_categories.csv",
    "data/outputs/ntee_categories/ntee_category_map.csv",
    "data/outputs/view1_density_by_type/tracts_by_type.csv",
    "data/outputs/view1_density_by_type/towns_by_type.csv",
    "data/outputs/view1_density_by_type/org_tract_town.csv",
    "data/outputs/view3_nonprofit_mix/view3_tracts.csv",
    "data/outputs/view3_nonprofit_mix/view3_towns.csv",
]


def count_rows(path):
    if path.suffix == ".parquet":
        import pyarrow.parquet as pq
        return pq.ParquetFile(path).metadata.num_rows
    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        return max(sum(1 for _ in csv.reader(f)) - 1, 0)


def check_files(cfg, run_id, step, files, required=True):
    """Log rows and age (hours) of each file; fail if a required file is missing."""
    missing, metrics = [], []
    for rel in files:
        p = REPO_ROOT / rel
        if not p.exists():
            missing.append(rel)
            continue
        metrics += [("file_rows", p.name, count_rows(p)),
                    ("file_age_hours", p.name, round((time.time() - p.stat().st_mtime) / 3600, 1))]
    metrics.append(("files_missing", "ALL", len(missing)))
    log_metrics(cfg, run_id, step, "", metrics)
    for m, d, v in metrics:
        log.info("%s %s = %s", m, d, v)
    if missing and required:
        raise FileNotFoundError(f"{step}: missing {len(missing)} file(s): {missing}. "
                                "Get them from the team Drive (see each folder's README).")
    return missing


def check_extracts(cfg, run_id):
    """Step 1: the client's IRS extracts. Logs which are present and their size;
    each later step fails on its own if a file it needs is missing."""
    import config  # src/config.py
    found = {Path(p).name: Path(p) for p in config.all_csvs()}
    metrics = []
    for table in config.SELECTED_COLUMNS:
        name = next((n for n in found if table + "_2024_2025" in n), None)
        metrics.append(("extract_present", table, int(name is not None)))
        if name:
            metrics.append(("extract_mb", table, round(found[name].stat().st_size / 1e6, 1)))
    metrics.append(("extracts_present", "ALL", sum(v for m, _, v in metrics if m == "extract_present")))
    log_metrics(cfg, run_id, "extract", "", metrics)
    for m in metrics:
        log.info("%s %s = %s", *m)


def log_match_rates(cfg, run_id, sample="filer_ma"):
    """Step 2: log the PF recipient match rates from match_rate_table.py's output."""
    import config
    path = Path(config.OUTPUT_DIR) / f"match_rate_summary_{sample}.csv"
    if not path.exists():
        raise FileNotFoundError(f"{path} not found; run src/fuzzy_matching/match_rate_table.py --sample {sample}")
    metrics = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            rate = "strict" if r["rate"].startswith("strict") else "standard"
            dim = f"{rate}|{r['stage'].replace(' ', '_')}"
            metrics += [("match_rate_rows_pct", dim, round(100 * float(r["match_rate_rows"]), 2)),
                        ("match_rate_dollars_pct", dim, round(100 * float(r["match_rate_dollars"]), 2)),
                        ("eligible_rows", dim, int(r["eligible_rows"])),
                        ("matched_rows", dim, int(r["matched_rows"])),
                        ("gap_vs_benchmark_pts", dim, float(r["gap_vs_80_pts_rows"]))]
    log_metrics(cfg, run_id, "match", f"pf_grants_{sample}", metrics)
    for m in metrics:
        log.info("%s %s = %s", *m)


COMMANDS = {
    "check-extracts": lambda cfg, rid, a: check_extracts(cfg, rid),
    "check-match-inputs": lambda cfg, rid, a: check_files(cfg, rid, "match", MATCH_INPUTS),
    "log-match-rates": lambda cfg, rid, a: log_match_rates(cfg, rid, a.sample),
    "check-geocode-outputs": lambda cfg, rid, a: check_files(cfg, rid, "geocode", GEOCODE_OUTPUTS),
    "check-view-outputs": lambda cfg, rid, a: check_files(cfg, rid, "views", VIEW_OUTPUTS),
}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=list(COMMANDS))
    ap.add_argument("--run-id", type=int)
    ap.add_argument("--sample", default="filer_ma")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = load_config()
    own = a.run_id is None
    rid = a.run_id or start_run(cfg)
    try:
        COMMANDS[a.command](cfg, rid, a)
    except Exception as e:
        if own:
            finish_run(cfg, rid, "failed", str(e)[:2000])
        raise
    if own:
        finish_run(cfg, rid, "success")


if __name__ == "__main__":
    main()
