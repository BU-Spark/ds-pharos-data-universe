"""View 3: nonprofit mix in high-need vs. low-need areas (Massachusetts).

Script version of view3_nonprofit_mix.ipynb for Airflow: same logic and outputs, no upload cells.
Input and output paths are arguments, so a DAG task can call it directly.

    python view3_nonprofit_mix.py \
        --tracts data/outputs/view1_density_by_type/tracts_by_type.csv \
        --towns  data/outputs/view1_density_by_type/towns_by_type.csv \
        --out-dir data/outputs/view3_nonprofit_mix

CSV outputs need only pandas/numpy. Charts need matplotlib; the map needs geopandas, folium and
internet access to census.gov (or --boundaries pointing to a downloaded tract boundary zip).
Use --skip-charts / --skip-map to produce only the tables (e.g. in a headless pipeline run).
"""
import argparse
import io
import json
import logging
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

log = logging.getLogger("view3")

# ---- Config (same as the notebook and View 1) ----
NEED_VAR = "poverty_rate_pct"        # client's choice
SPLIT = 1 / 4                        # top / bottom quarter
LOW_POP = 500                        # areas under this are left out
STATE_FIPS = "25"
CATEGORIES = ["Human services", "Health", "Education", "Arts & culture", "Environment & animals",
              "Recreation & sports", "Religion", "Community & philanthropy", "Other"]
UNKNOWN = "Unknown (no NTEE code)"
MAP_CATEGORIES = [c for c in CATEGORIES if c != "Other"]
LOWPOP = "Low population (excluded)"
GROUPS = ["High need", "Middle", "Low need"]
NEED_COLORS = {"High need": "#D9822B", "Middle": "#C9C9C9", "Low need": "#2F6690", LOWPOP: "#EDEDED"}


def slug(name: str) -> str:
    """Same as View 1: 'Arts & culture' -> 'arts_culture'."""
    s = "".join(ch if ch.isalnum() else "_" for ch in name.lower())
    while "__" in s:
        s = s.replace("__", "_")
    return s.strip("_")


CAT_COLS = {c: f"n_{slug(c)}" for c in CATEGORIES + [UNKNOWN]}
SHARE_COLS = [f"share_{slug(c)}" for c in CATEGORIES]


# ---- Steps ----
def load(tracts_path: Path, towns_path: Path):
    t = pd.read_csv(tracts_path, dtype={"geoid": str, "county_fips": str})
    t["geoid"] = t.geoid.str.zfill(11)
    w = pd.read_csv(towns_path, dtype={"town_geoid": str})
    w["town_geoid"] = w.town_geoid.str.zfill(10)
    for df, name in [(t, "tracts"), (w, "towns")]:
        miss = [c for c in list(CAT_COLS.values()) + ["n_all_nonprofits", "population", NEED_VAR] if c not in df]
        if miss:
            raise ValueError(f"{name}: missing columns {miss}")
    log.info("%d tracts | %d towns | organizations in tracts: %d", len(t), len(w), int(t.n_all_nonprofits.sum()))
    return t, w


def need_groups(df: pd.DataFrame, unit: str) -> pd.DataFrame:
    ok = (df.population >= LOW_POP) & df[NEED_VAR].notna()
    hi = df.loc[ok, NEED_VAR].quantile(1 - SPLIT)
    lo = df.loc[ok, NEED_VAR].quantile(SPLIT)
    g = np.select([df[NEED_VAR] >= hi, df[NEED_VAR] <= lo], ["High need", "Low need"], "Middle")
    df["need_group"] = np.where(ok, g, LOWPOP)
    log.info("%s: High need = poverty >= %.1f%% | Low need = poverty <= %.1f%% | %s",
             unit, hi, lo, df.need_group.value_counts().to_dict())
    return df


def mix_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for g in GROUPS:
        d = df[df.need_group == g]
        pop, total = d.population.sum(), d.n_all_nonprofits.sum()
        known = sum(d[CAT_COLS[c]].sum() for c in CATEGORIES)
        for c in CATEGORIES + [UNKNOWN]:
            n = d[CAT_COLS[c]].sum()
            rows.append({"need_group": g, "category": c, "organizations": int(n), "residents": int(pop),
                         "per_1k_residents": round(1000 * n / pop, 2),
                         "share_of_known_pct": round(100 * n / known, 1) if c != UNKNOWN else np.nan,
                         "share_of_all_pct": round(100 * n / total, 1)})
    return pd.DataFrame(rows)


def presence_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for g in GROUPS:
        d = df[df.need_group == g]
        for c in ["All nonprofits"] + CATEGORIES:
            col = "n_all_nonprofits" if c == "All nonprofits" else CAT_COLS[c]
            rows.append({"need_group": g, "category": c, "areas": len(d),
                         "areas_with_any": int((d[col] > 0).sum()),
                         "pct_areas_with_any": round(100 * (d[col] > 0).mean(), 1)})
    return pd.DataFrame(rows)


def add_shares(df: pd.DataFrame) -> pd.DataFrame:
    df["n_known"] = df[[CAT_COLS[c] for c in CATEGORIES]].sum(axis=1)
    for c in CATEGORIES:
        df[f"share_{slug(c)}"] = np.where(df.n_known > 0, (100 * df[CAT_COLS[c]] / df.n_known).round(1), np.nan)
    return df


def college_check(t: pd.DataFrame) -> pd.DataFrame:
    college = t.college_area_flag.astype(str).str.lower().eq("true")
    log.info("College-area tracts in High need: %d", int((college & (t.need_group == "High need")).sum()))
    return mix_summary(t[~college])


def write_tables(t, w, tract_mix, town_mix, tract_presence, town_presence, out: Path):
    base = ["population", NEED_VAR, "median_household_income", "college_area_flag", "need_group",
            "n_all_nonprofits", "n_known"] + list(CAT_COLS.values()) + SHARE_COLS
    t.rename(columns={"geoid": "final_tract_geoid"})[["final_tract_geoid", "tract_name"] + base].to_csv(
        out / "view3_tracts.csv", index=False)
    w[["town_geoid", "town"] + base].to_csv(out / "view3_towns.csv", index=False)
    tract_mix.to_csv(out / "view3_mix_summary_tracts.csv", index=False)
    town_mix.to_csv(out / "view3_mix_summary_towns.csv", index=False)
    tract_presence.to_csv(out / "view3_presence_summary_tracts.csv", index=False)
    town_presence.to_csv(out / "view3_presence_summary_towns.csv", index=False)


def charts(tract_mix, town_mix, tract_presence, out: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def bar_chart(mix, value, xlabel, title, fname):
        p = mix[mix.category != UNKNOWN].pivot(index="category", columns="need_group", values=value).reindex(CATEGORIES)
        fig, ax = plt.subplots(figsize=(10, 6))
        y, h = np.arange(len(p)), 0.38
        ax.barh(y - h / 2, p["High need"], h, color=NEED_COLORS["High need"], label="High need (top quarter poverty)")
        ax.barh(y + h / 2, p["Low need"], h, color=NEED_COLORS["Low need"], label="Low need (bottom quarter poverty)")
        ax.set_yticks(y, p.index)
        ax.invert_yaxis()
        ax.set_xlabel(xlabel)
        ax.set_title(title, fontsize=13)
        ax.legend(frameon=False, loc="lower right")
        for s in ["top", "right"]:
            ax.spines[s].set_visible(False)
        fig.text(0.01, -0.03, "Nonprofits are placed at their filing address. About a quarter have no NTEE code "
                 "and are not in any category.", fontsize=9, color="#555555")
        fig.savefig(out / fname, dpi=200, bbox_inches="tight")
        plt.close(fig)

    bar_chart(tract_mix, "share_of_known_pct", "Share of nonprofits with an NTEE code (%)",
              "Nonprofit mix: high-need vs. low-need tracts, Massachusetts", "view3_mix_share_tracts.png")
    bar_chart(tract_presence[tract_presence.category != "All nonprofits"], "pct_areas_with_any",
              "Tracts with at least one nonprofit of this type (%)",
              "Which nonprofit types are present: high-need vs. low-need tracts", "view3_presence_tracts.png")
    bar_chart(town_mix, "share_of_known_pct", "Share of nonprofits with an NTEE code (%)",
              "Nonprofit mix: high-need vs. low-need towns, Massachusetts", "view3_mix_share_towns.png")


def load_tract_boundaries(boundaries: Path | None, cache: Path):
    import geopandas as gpd
    if boundaries:
        return gpd.read_file(boundaries)[["GEOID", "geometry"]]
    import requests
    cache.mkdir(parents=True, exist_ok=True)
    for y in (2024, 2023, 2022, 2020):
        url = f"https://www2.census.gov/geo/tiger/GENZ{y}/shp/cb_{y}_{STATE_FIPS}_tract_500k.zip"
        folder = cache / Path(url).stem
        try:
            if not folder.exists():
                r = requests.get(url, timeout=600)
                r.raise_for_status()
                zipfile.ZipFile(io.BytesIO(r.content)).extractall(folder)
            return gpd.read_file(next(folder.glob("*.shp")))[["GEOID", "geometry"]]
        except Exception as e:  # try the next year
            log.warning("Boundary download failed: %s (%s)", url, e)
    raise RuntimeError("Could not download tract boundaries; pass --boundaries")


def interactive_map(t: pd.DataFrame, tracts, out: Path):
    import folium
    tiles = "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"
    attr = "Tiles &copy; Esri &mdash; Esri, HERE, Garmin, OpenStreetMap contributors"
    share_edges = [10, 20, 30, 40]
    share_colors = ["#F6F1E1", "#D6E2EE", "#A3BED8", "#6D94BC", "#2F6690"]   # View 1 blue scale

    gt = tracts.merge(t, left_on="GEOID", right_on="geoid", how="inner")
    gt["geometry"] = gt.geometry.simplify(0.0003)
    tip_fields = ["tract_name", "population", NEED_VAR, "need_group", "n_all_nonprofits", "n_known",
                  "share_human_services", "share_health", "share_education", "share_arts_culture"]
    tip_alias = ["Tract", "Residents", "Poverty rate (%)", "Need group", "All nonprofits", "With NTEE code",
                 "Human services (%)", "Health (%)", "Education (%)", "Arts & culture (%)"]
    gj = gt[tip_fields + ["geometry"]].copy()
    m = folium.Map(location=[42.25, -71.8], zoom_start=8, tiles=tiles, attr=attr)

    def add_layer(name, colors, show):
        g = gj.assign(color=colors)
        fg = folium.FeatureGroup(name=name, overlay=False, show=show)
        folium.GeoJson(g.to_json(), style_function=lambda f: {"fillColor": f["properties"]["color"],
                       "color": "#FFFFFF", "weight": 0.2, "fillOpacity": 0.8},
                       tooltip=folium.GeoJsonTooltip(fields=tip_fields, aliases=tip_alias)).add_to(fg)
        fg.add_to(m)

    add_layer("Need group (poverty quarters)", gt.need_group.map(NEED_COLORS).values, True)
    for c in MAP_CATEGORIES:
        v = gt[f"share_{slug(c)}"]
        col = np.where(v.isna(), NEED_COLORS[LOWPOP],
                       np.array(share_colors)[np.searchsorted(share_edges, v.fillna(0))])
        add_layer(f"Share: {c}", col, False)
    folium.LayerControl(collapsed=False).add_to(m)
    m.save(str(out / "view3_tracts.html"))


def run(tracts_path, towns_path, out_dir, skip_charts=False, skip_map=False, boundaries=None, cache=None) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    t, w = load(Path(tracts_path), Path(towns_path))
    t, w = need_groups(t, "Tracts"), need_groups(w, "Towns")
    tract_mix, town_mix = mix_summary(t), mix_summary(w)
    tract_presence, town_presence = presence_summary(t), presence_summary(w)
    college_check(t)
    t, w = add_shares(t), add_shares(w)
    write_tables(t, w, tract_mix, town_mix, tract_presence, town_presence, out)
    if not skip_charts:
        charts(tract_mix, town_mix, tract_presence, out)
    if not skip_map:
        interactive_map(t, load_tract_boundaries(boundaries, Path(cache or out / "geo_cache")), out)

    # run log (row counts and key results) for the pipeline
    pv = tract_presence.pivot(index="category", columns="need_group", values="pct_areas_with_any")
    summary = {"tracts": len(t), "towns": len(w), "organizations": int(t.n_all_nonprofits.sum()),
               "tract_need_groups": t.need_group.value_counts().to_dict(),
               "town_need_groups": w.need_group.value_counts().to_dict(),
               "pct_tracts_with_human_services": {g: float(pv.loc["Human services", g]) for g in ["High need", "Low need"]},
               "outputs": sorted(p.name for p in out.iterdir() if p.is_file())}
    (out / "view3_run_summary.json").write_text(json.dumps(summary, indent=2))
    log.info("Wrote %d files to %s", len(summary["outputs"]), out)
    return summary


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--tracts", required=True, help="View 1 tracts_by_type.csv")
    ap.add_argument("--towns", required=True, help="View 1 towns_by_type.csv")
    ap.add_argument("--out-dir", required=True, help="output folder")
    ap.add_argument("--skip-charts", action="store_true", help="do not make PNG charts")
    ap.add_argument("--skip-map", action="store_true", help="do not make the HTML map (no census.gov download)")
    ap.add_argument("--boundaries", help="local MA tract boundary file (.zip or .shp) instead of downloading")
    ap.add_argument("--cache", help="folder for downloaded boundaries (default: <out-dir>/geo_cache)")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run(a.tracts, a.towns, a.out_dir, a.skip_charts, a.skip_map, a.boundaries, a.cache)


if __name__ == "__main__":
    sys.exit(main())
