"""
Checks and metric logging for each pipeline step, used by the Airflow DAGs
(dags/pharos_pipeline.py). Each function can also be run by hand:

    python src/pipeline/steps.py check-extracts
    python src/pipeline/steps.py check-match-outputs
    python src/pipeline/steps.py log-match-rates
    python src/pipeline/steps.py check-geocode-outputs
    python src/pipeline/steps.py check-view-outputs

Every function logs to run_metrics under the given run_id (or a new manual run).

Why "check" steps: some steps run outside Airflow today. PF recipient matching
and View 2 are Colab cells that read from the team Drive, and geocoding needs
a manual upload to the Census batch geocoder. For those, the DAG checks that
the published output files exist, logs their row counts and age, and the load
step loads them. Views 1 and 3 and the combined map are scripts, so the DAG
runs them directly.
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
MATCH_OUTPUTS = [
    "data/outputs/ne_matching/ne_grant_matches.csv",
    "data/outputs/ne_matching/ne_grant_passthrough_labels.csv",
    "data/outputs/ne_matching/ne_match_rates_by_filer_state.csv",
    "data/outputs/ne_matching/ne_match_rates_by_recipient_state.csv",
    "data/outputs/ne_matching/ne_unmatched_breakdown.csv",
]
GEOCODE_OUTPUTS = [
    "data/outputs/ne_geocoding/placement/ne_placement_filing.csv",
    "data/outputs/ne_geocoding/placement/ne_placement_org.csv",
    "data/outputs/ne_recipient_placement/ne_recipient_placement.csv",
]
VIEW_OUTPUTS = [
    "data/outputs/ntee_categories/ne_org_ntee_categories.csv",
    "data/outputs/ntee_categories/ntee_category_map.csv",
    "data/outputs/view1_density_by_type/tracts_by_type.csv",
    "data/outputs/view1_density_by_type/towns_by_type.csv",
    "data/outputs/view1_density_by_type/org_tract_town.csv",
    "data/outputs/view2_where_money_lands/view2_tracts.csv",
    "data/outputs/view2_where_money_lands/view2_towns.csv",
    "data/outputs/view3_nonprofit_mix/view3_tracts.csv",
    "data/outputs/view3_nonprofit_mix/view3_towns.csv",
]
MATCH_RATE_FILES = {"filer": "data/outputs/ne_matching/ne_match_rates_by_filer_state.csv",
                    "recipient": "data/outputs/ne_matching/ne_match_rates_by_recipient_state.csv"}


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


def log_match_rates(cfg, run_id):
    """Step 2: log the published New England match rates (by foundation state and by recipient state).
    The load step recomputes the foundation-state rates from the grants table and logs the difference."""
    metrics = []
    for side, rel in MATCH_RATE_FILES.items():
        path = REPO_ROOT / rel
        if not path.exists():
            raise FileNotFoundError(f"{path} not found; it is written by src/ne-matching/ne_match_rates_colab.py")
        with open(path, newline="") as f:
            for r in csv.DictReader(f):
                dim = f"{side}:{'NE' if r['state'] == 'NE_TOTAL' else r['state']}"
                metrics += [("published_match_rate_rows_pct", dim, float(r["pct_rows_matched"])),
                            ("published_match_rate_before_fuzzy_pct", dim, float(r["pct_rows_matched_before_fuzzy"])),
                            ("published_match_rate_strict_pct", dim, float(r["pct_rows_matched_strict"])),
                            ("published_match_rate_dollars_pct", dim, float(r["pct_dollars_matched"])),
                            ("published_eligible_rows", dim, int(r["eligible_rows"])),
                            ("published_matched_rows", dim, int(r["matched_rows"]))]
    log_metrics(cfg, run_id, "match", "grants", metrics)
    for m in metrics:
        log.info("%s %s = %s", *m)


COMMANDS = {
    "check-extracts": lambda cfg, rid, a: check_extracts(cfg, rid),
    "check-match-outputs": lambda cfg, rid, a: check_files(cfg, rid, "match", MATCH_OUTPUTS),
    "log-match-rates": lambda cfg, rid, a: log_match_rates(cfg, rid),
    "check-geocode-outputs": lambda cfg, rid, a: check_files(cfg, rid, "geocode", GEOCODE_OUTPUTS),
    "check-view-outputs": lambda cfg, rid, a: check_files(cfg, rid, "views", VIEW_OUTPUTS),
}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=list(COMMANDS))
    ap.add_argument("--run-id", type=int)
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
