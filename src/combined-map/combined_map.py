#!/usr/bin/env python3
"""
Combined interactive map (Milestone 4, card 6): Views 1-3 in one page.

One HTML file with Massachusetts census tracts and towns. Boundaries are stored once; menus switch the level
(tract / town), the view and the layer, and only the colors change. Colors mean the same thing on every layer:
orange = gap (high need, little support), blue = more support, teal = high need and much support,
gray = other or excluded.

Views:
    1. Nonprofit density vs. need, by nonprofit type (tracts_by_type.csv / towns_by_type.csv from View 1)
    2. Where foundation money lands: grant dollars per resident vs. need (view2_tracts.csv / view2_towns.csv)
    3. Nonprofit mix in high- vs. low-need areas (view3_tracts.csv / view3_towns.csv)

Usage:
    python combined_map.py \\
        --view1-tracts tracts_by_type.csv --view1-towns towns_by_type.csv \\
        --view2-tracts view2_tracts.csv --view2-towns view2_towns.csv \\
        --view3-tracts view3_tracts.csv --view3-towns view3_towns.csv \\
        --out combined_map.html

Add --mobile (and a different --out, e.g. combined_map_mobile.html) for the phone layout: same data and layers,
with the menu in a bottom sheet, tap-for-details instead of hover, and a collapsible legend.

Boundaries are downloaded from the Census Bureau (cartographic boundary files) and cached in --geo-cache.
To skip the download, pass --geojson-dir with tracts.geojson and towns.geojson (each feature needs a "geoid"
property). Python packages: pandas, numpy, requests, geopandas (geopandas and requests only for the download).
"""
import argparse
import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

STATE_FIPS = "25"
LOW_POP_LABEL = "Low population (excluded)"
SMALL_TOWN = 5000

# Same colors as View 1
ORANGE, BLUE, TEAL, GRAY, LIGHT = "#D9822B", "#2F6690", "#4CA394", "#C9C9C9", "#EDEDED"
SEQ = ["#F6F1E1", "#D6E2EE", "#A3BED8", "#6D94BC", "#2F6690"]          # none, then four blues
GAP_EDGES = [-60, -30, -10, 10, 30, 60]
GAP_COLORS = ["#2F6690", "#7FA3C4", "#C8D7E6", "#F4F1EA", "#F2CFA8", "#E8A564", "#D9822B"]
GAP_LABELS = ["-100 to -60", "-60 to -30", "-30 to -10", "-10 to 10", "10 to 30", "30 to 60", "60 to 100"]

FILTERS = [
    ("all_nonprofits", "All nonprofits"),
    ("people_serving_human_services_health", "People-serving (human services + health)"),
    ("human_services", "Human services"),
    ("health", "Health"),
    ("education", "Education"),
    ("arts_culture", "Arts & culture"),
    ("environment_animals", "Environment & animals"),
    ("recreation_sports", "Recreation & sports"),
    ("religion", "Religion"),
    ("community_philanthropy", "Community & philanthropy"),
]

V1_GROUPS = [
    ("Possible nonprofit desert", ORANGE, "Poverty in the top quarter, nonprofits per 1,000 in the bottom quarter"),
    ("Possible over-concentration", BLUE, "Poverty in the bottom quarter, nonprofits per 1,000 in the top quarter"),
    ("High need, many nonprofits", TEAL, "Both in the top quarter"),
    ("Other", GRAY, "Everything else"),
    (LOW_POP_LABEL, LIGHT, "Under 500 residents; not classified"),
]
V2_GROUPS = [
    ("Possible funding gap", ORANGE, "Poverty in the top quarter, grant dollars per resident in the bottom quarter"),
    ("Possible funding concentration", BLUE, "Poverty in the bottom quarter, grant dollars per resident in the top quarter"),
    ("High need, much funding", TEAL, "Poverty and grant dollars per resident both in the top quarter"),
    ("Other", GRAY, "Everything else"),
    (LOW_POP_LABEL, LIGHT, "Under 500 residents; not classified"),
]
# View 3: need is shown in oranges (orange = need on every layer); blue stays for "more nonprofits"
V3_NEED = [
    ("High need", ORANGE, "Poverty rate in the top quarter"),
    ("Middle", "#F2CFA8", "Between the two"),
    ("Low need", "#F6F1E1", "Poverty rate in the bottom quarter"),
    (LOW_POP_LABEL, LIGHT, "Under 500 residents; not classified"),
]
SHARE_EDGES = [10, 20, 30, 40]                      # same bins as View 3's own map
SHARE_LABELS = ["Under 10%", "10% to 20%", "20% to 30%", "30% to 40%", "40% or more"]


def parse_args():
    p = argparse.ArgumentParser(description="Combined interactive map for Views 1-3")
    p.add_argument("--view1-tracts", required=True, help="tracts_by_type.csv from View 1")
    p.add_argument("--view1-towns", required=True, help="towns_by_type.csv from View 1")
    p.add_argument("--view2-tracts", help="view2_tracts.csv (optional)")
    p.add_argument("--view2-towns", help="view2_towns.csv (optional)")
    p.add_argument("--view3-tracts", help="view3_tracts.csv (optional)")
    p.add_argument("--view3-towns", help="view3_towns.csv (optional)")
    p.add_argument("--out", default="combined_map.html", help="output HTML file")
    p.add_argument("--geo-cache", default="geo_cache", help="folder for downloaded Census boundary files")
    p.add_argument("--geojson-dir", help="folder with tracts.geojson and towns.geojson (skips the download)")
    p.add_argument("--simplify", type=float, default=0.0005, help="simplification in degrees (0.0005 is about 50 m)")
    p.add_argument("--mobile", action="store_true",
                   help="phone layout: layer menu in a bottom sheet, tap an area for details, collapsible legend")
    return p.parse_args()


# ---------------------------------------------------------------------------
# Boundaries
# ---------------------------------------------------------------------------
def round_coords(c, nd=5):
    if isinstance(c, (list, tuple)) and c and isinstance(c[0], (int, float)):
        return [round(float(x), nd) for x in c]
    return [round_coords(x, nd) for x in c]


def download_boundaries(cache: Path, simplify: float):
    import geopandas as gpd
    import requests

    cache.mkdir(parents=True, exist_ok=True)

    def fetch(urls):
        for url in urls:
            folder = cache / Path(url).stem
            try:
                if not folder.exists():
                    print("  downloading", Path(url).name, "...")
                    r = requests.get(url, timeout=600)
                    r.raise_for_status()
                    zipfile.ZipFile(io.BytesIO(r.content)).extractall(folder)
                print("Boundaries:", url)
                return gpd.read_file(next(folder.glob("*.shp")))
            except Exception as e:
                print("Failed:", url, e)
        raise RuntimeError("Could not download boundaries")

    years = (2024, 2023, 2022, 2020)
    tracts = fetch([f"https://www2.census.gov/geo/tiger/GENZ{y}/shp/cb_{y}_{STATE_FIPS}_tract_500k.zip"
                    for y in years])[["GEOID", "geometry"]]
    towns = fetch([f"https://www2.census.gov/geo/tiger/GENZ{y}/shp/cb_{y}_{STATE_FIPS}_cousub_500k.zip"
                   for y in years])
    towns = towns[towns.ALAND.astype(float) > 0][["GEOID", "geometry"]]
    out = {}
    for level, g in (("tract", tracts), ("town", towns)):
        g = g.to_crs(4326)
        g["geometry"] = g.geometry.simplify(simplify, preserve_topology=True)
        out[level] = {row.GEOID: row.geometry.__geo_interface__ for row in g.itertuples()}
    return out


def read_geojson_dir(folder: Path):
    out = {}
    for level, name in (("tract", "tracts.geojson"), ("town", "towns.geojson")):
        fc = json.loads((folder / name).read_text())
        out[level] = {str(f["properties"]["geoid"]): f["geometry"] for f in fc["features"]}
    return out


# ---------------------------------------------------------------------------
# Color classes
# ---------------------------------------------------------------------------
def fmt_value(v, money):
    if money:
        return f"${v:,.2f}" if v < 10 else f"${v:,.0f}"
    return f"{v:.2f}" if v < 10 else f"{v:.1f}"


def sequential(values: pd.Series, lowpop: pd.Series, money=False):
    """0 = none, 1-4 = quartiles of the positive values, 5 = low population / no value."""
    v = values.astype(float)
    cls = pd.Series(5, index=v.index)
    ok = ~lowpop & v.notna()
    cls[ok & (v == 0)] = 0
    pos = v[ok & (v > 0)]
    edges = []
    if len(pos):
        edges = list(np.quantile(pos, [0.25, 0.5, 0.75]))
        cls[pos.index] = 1 + np.searchsorted(edges, pos.values, side="right")
    lo = [pos.min()] + edges if len(pos) else []
    hi = edges + [pos.max()] if len(pos) else []
    items = [[SEQ[0], "None", ""]] + [[SEQ[k + 1], f"{fmt_value(a, money)} to {fmt_value(b, money)}", ""]
                                       for k, (a, b) in enumerate(zip(lo, hi))]
    items.append([LIGHT, "Under 500 residents or no value", ""])
    return cls.astype(int).tolist(), SEQ + [LIGHT], items


def categorical(labels: pd.Series, groups):
    order = {g[0]: k for k, g in enumerate(groups)}
    cls = labels.map(order).fillna(len(groups) - 1).astype(int)
    return cls.tolist(), [g[1] for g in groups], [[g[1], g[0], g[2]] for g in groups]


def gap_classes(values: pd.Series):
    v = values.astype(float)
    cls = pd.Series(len(GAP_COLORS), index=v.index)
    ok = v.notna()
    cls[ok] = np.searchsorted(GAP_EDGES, v[ok].values, side="right")
    items = [[c, l, ""] for c, l in zip(GAP_COLORS, GAP_LABELS)] + [[LIGHT, "Under 500 residents", ""]]
    return cls.astype(int).tolist(), GAP_COLORS + [LIGHT], items


def funding_groups(need_group: pd.Series, per1k: pd.Series, lowpop: pd.Series):
    """View 2 'funding vs. need': need from View 2's need_group, funding by quarters of dollars per resident."""
    v = per1k.astype(float)
    ok = ~lowpop & v.notna() & need_group.ne(LOW_POP_LABEL)
    q_lo, q_hi = np.quantile(v[ok], [0.25, 0.75])
    low_f, high_f = v <= q_lo, (v >= q_hi) & (v > 0)
    lab = pd.Series("Other", index=v.index)
    lab[(need_group == "High need") & low_f] = "Possible funding gap"
    lab[(need_group == "Low need") & high_f] = "Possible funding concentration"
    lab[(need_group == "High need") & high_f] = "High need, much funding"
    lab[~ok] = LOW_POP_LABEL
    return lab, q_lo / 1000, q_hi / 1000


# ---------------------------------------------------------------------------
# Build the page data
# ---------------------------------------------------------------------------
def short_tract_name(s: str) -> str:
    parts = [p.strip() for p in str(s).split(";")]
    return f"{parts[0].replace('Census Tract', 'Tract')}, {parts[1]}" if len(parts) >= 2 else str(s)


def clean(v):
    if isinstance(v, (float, np.floating)):
        return None if np.isnan(v) else round(float(v), 4)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    return v


def build(args):
    geo = read_geojson_dir(Path(args.geojson_dir)) if args.geojson_dir else download_boundaries(
        Path(args.geo_cache), args.simplify)

    v1 = {"tract": pd.read_csv(args.view1_tracts, dtype={"geoid": str}).rename(columns={"geoid": "id"}),
          "town": pd.read_csv(args.view1_towns, dtype={"town_geoid": str}).rename(columns={"town_geoid": "id"})}
    v2 = {}
    if args.view2_tracts and args.view2_towns:
        v2 = {"tract": pd.read_csv(args.view2_tracts, dtype={"final_tract_geoid": str})
                         .rename(columns={"final_tract_geoid": "id"}),
              "town": pd.read_csv(args.view2_towns, dtype={"town_geoid": str}).rename(columns={"town_geoid": "id"})}

    v3 = {}
    if args.view3_tracts and args.view3_towns:
        v3 = {"tract": pd.read_csv(args.view3_tracts, dtype={"final_tract_geoid": str})
                         .rename(columns={"final_tract_geoid": "id"}),
              "town": pd.read_csv(args.view3_towns, dtype={"town_geoid": str}).rename(columns={"town_geoid": "id"})}

    levels, layers = {}, []
    for level in ("tract", "town"):
        d = v1[level].copy()
        d["name"] = d.tract_name.map(short_tract_name) if level == "tract" else d.town
        if v2:
            keep = ["id", "need_group", "n_grants", "n_recipients", "grant_dollars", "grant_dollars_per_1k",
                    "grant_dollars_excl_passthrough", "grant_dollars_per_1k_excl_passthrough", "passthrough_dollars",
                    "dollars_placed_by_zip"]
            per_res = ["grant_dollars_per_resident", "grant_dollars_per_resident_excl_passthrough"]
            keep += [c for c in per_res if c in v2[level]]
            d = d.merge(v2[level][keep], on="id", how="left", validate="1:1")
            # use View 2's per-resident columns when present; otherwise derive them from the per-1,000 columns
            d["dollars_per_resident"] = (d.grant_dollars_per_resident if per_res[0] in d
                                         else d.grant_dollars_per_1k / 1000)
            d["dollars_per_resident_excl"] = (d.grant_dollars_per_resident_excl_passthrough if per_res[1] in d
                                              else d.grant_dollars_per_1k_excl_passthrough / 1000)
            d["pct_by_zip"] = np.where(d.grant_dollars > 0, 100 * d.dollars_placed_by_zip / d.grant_dollars, np.nan)
        if v3:
            share_cols = [c for c in v3[level].columns if c.startswith("share_")]
            d = d.merge(v3[level][["id", "need_group", "n_known"] + share_cols]
                        .rename(columns={"need_group": "need_group_v3"}), on="id", how="left", validate="1:1")
        missing = d[~d.id.isin(geo[level])]
        d = d[d.id.isin(geo[level])].reset_index(drop=True)
        print(f"{level}: {len(d):,} areas on the map ({len(missing)} in the tables have no boundary, "
              f"e.g. water-only tracts)")
        lowpop = d.low_population_flag.astype(str).str.lower().eq("true")
        d["small_town_note"] = np.where((level == "town") & (d.population < SMALL_TOWN) & ~lowpop,
                                        "Small town: zero nonprofits of one type is common here", "")

        # ----- View 1 layers
        base_tip = [["Residents", "population", "int"], ["Poverty rate", "poverty_rate_pct", "pct"],
                    ["Poverty rate excl. students", "poverty_rate_excl_students_pct", "pct"],
                    ["Median household income", "median_household_income", "money"],
                    ["College area", "college_area_flag", "bool"]]
        cols = set()
        for slug, label in FILTERS:
            n_col, r_col, g_col, gap_col = f"n_{slug}", f"per1k_{slug}", f"group_{slug}", f"gap_{slug}"
            count_tip = [[f"{label}: organizations", n_col, "int"], [f"{label}: per 1,000 residents", r_col, "num2"]]
            note = [["", "small_town_note", "note"]] if level == "town" else []
            if g_col in d:
                cls, pal, items = categorical(d[g_col], V1_GROUPS)
                layers.append({"level": level, "view": "v1", "keys": {"type": label, "show": "Desert groups"},
                               "cls": cls, "palette": pal,
                               "legend": {"title": f"{label}: desert groups", "items": items,
                                          "note": "Quarters of poverty rate and nonprofits per 1,000 residents, "
                                                  "among areas with 500+ residents."},
                               "tip": [["Group", g_col, "text"], ["Gap score", gap_col, "num0"]] + count_tip
                                      + base_tip + note})
                cls, pal, items = gap_classes(d[gap_col])
                layers.append({"level": level, "view": "v1", "keys": {"type": label, "show": "Gap score"},
                               "cls": cls, "palette": pal,
                               "legend": {"title": f"{label}: gap score", "items": items,
                                          "note": "Poverty rank minus nonprofit density rank (each 0-100). Orange = "
                                                  "more need than nonprofits; blue = more nonprofits than need. "
                                                  "No cut-off, so near-deserts show too."},
                               "tip": [["Gap score", gap_col, "num0"], ["Group", g_col, "text"]] + count_tip
                                      + base_tip + note})
                cols |= {g_col, gap_col}
            cls, pal, items = sequential(d[r_col], lowpop)
            layers.append({"level": level, "view": "v1", "keys": {"type": label, "show": "Nonprofits per 1,000"},
                           "cls": cls, "palette": pal,
                           "legend": {"title": f"{label}: organizations per 1,000 residents", "items": items,
                                      "note": "Steps are quarters of the areas that have at least one."},
                           "tip": count_tip + base_tip + note})
            cols |= {n_col, r_col}

        # ----- View 2 layers
        if v2:
            for pt_label, rate_col, res_col, dollars_col in (
                    ("Include pass-through", "grant_dollars_per_1k", "dollars_per_resident", "grant_dollars"),
                    ("Exclude pass-through", "grant_dollars_per_1k_excl_passthrough", "dollars_per_resident_excl",
                     "grant_dollars_excl_passthrough")):
                tip = [["Grant dollars", dollars_col, "money"], ["Dollars per resident", res_col, "money2"],
                       ["Grants", "n_grants", "int"], ["Recipients", "n_recipients", "int"],
                       ["Pass-through dollars", "passthrough_dollars", "money"],
                       ["Share of dollars placed by ZIP", "pct_by_zip", "pct"],
                       ["Need group", "need_group", "text"]] + base_tip[:4]
                cls, pal, items = sequential(d[res_col], lowpop, money=True)
                layers.append({"level": level, "view": "v2",
                               "keys": {"measure": "Grant dollars per resident", "passthrough": pt_label},
                               "cls": cls, "palette": pal,
                               "legend": {"title": "Foundation grant dollars per resident", "items": items,
                                          "note": "Grants from foundations, placed at the recipient's location. "
                                                  "Steps are quarters of the areas that received any."},
                               "tip": tip})
                lab, q_lo, q_hi = funding_groups(d.need_group, d[rate_col], lowpop)
                gcol = f"funding_group_{'excl' if 'Exclude' in pt_label else 'all'}"
                d[gcol] = lab
                cls, pal, items = categorical(lab, V2_GROUPS)
                layers.append({"level": level, "view": "v2",
                               "keys": {"measure": "Funding vs. need", "passthrough": pt_label},
                               "cls": cls, "palette": pal,
                               "legend": {"title": "Funding vs. need", "items": items,
                                          "note": f"Need groups from View 2. Bottom quarter = ${q_lo:,.2f} or less "
                                                  f"per resident; top quarter = ${q_hi:,.2f} or more. Money is placed "
                                                  f"at each recipient's registered address, so a low-funded area may "
                                                  f"just have no headquarters even if nearby organizations serve it."},
                               "tip": [["Group", gcol, "text"]] + tip})
                cols |= {rate_col, res_col, dollars_col, gcol}
            cols |= {"n_grants", "n_recipients", "passthrough_dollars", "pct_by_zip", "need_group"}

        # ----- View 3 layers
        if v3:
            v3_tip = [["Need group", "need_group_v3", "text"], ["All organizations", "n_all_nonprofits", "int"],
                      ["With an NTEE code", "n_known", "int"]]
            cls, pal, items = categorical(d.need_group_v3, V3_NEED)
            layers.append({"level": level, "view": "v3", "keys": {"show": "Need group", "type": "All types"},
                           "cls": cls, "palette": pal,
                           "legend": {"title": "Need group (poverty quarters)", "items": items,
                                      "note": "View 3 compares the nonprofit mix in high-need and low-need areas. "
                                              "Pick a type under Show to see it by area."},
                           "tip": v3_tip + base_tip[:4]})
            for slug, label in FILTERS[2:] + [("other", "Other")]:
                n_col, sh_col = f"n_{slug}", f"share_{slug}"
                type_tip = [[f"{label}: organizations", n_col, "int"],
                            [f"{label}: share of those with an NTEE code", sh_col, "pct"]]
                v = d[sh_col].astype(float)
                cls = pd.Series(len(SHARE_LABELS), index=d.index)
                cls[v.notna()] = np.searchsorted(SHARE_EDGES, v[v.notna()].values, side="right")
                layers.append({"level": level, "view": "v3", "keys": {"show": "Share of nonprofits", "type": label},
                               "cls": cls.astype(int).tolist(), "palette": SEQ + [LIGHT],
                               "legend": {"title": f"{label}: share of nonprofits with an NTEE code",
                                          "items": [[c, l, ""] for c, l in zip(SEQ, SHARE_LABELS)]
                                                   + [[LIGHT, "No organizations with an NTEE code", ""]],
                                          "note": "Share of the area's organizations (with an NTEE code) that are "
                                                  "this type. Shares in areas with few organizations jump around."},
                               "tip": type_tip + v3_tip + base_tip[:4]})
                cols |= {n_col, sh_col}
            cols |= {"need_group_v3", "n_known", "n_all_nonprofits"}

        cols |= {"population", "poverty_rate_pct", "poverty_rate_excl_students_pct", "median_household_income",
                 "college_area_flag", "small_town_note"}
        d["college_area_flag"] = d.college_area_flag.astype(str).str.lower().eq("true")
        levels[level] = {
            "label": "Census tracts" if level == "tract" else "Towns",
            "names": d.name.tolist(),
            "cols": {c: [clean(x) for x in d[c].tolist()] for c in sorted(cols)},
            "college": d.index[d.college_area_flag].tolist(),
            "geo": {"type": "FeatureCollection",
                    "features": [{"type": "Feature", "properties": {"i": i},
                                  "geometry": {"type": geo[level][gid]["type"],
                                               "coordinates": round_coords(geo[level][gid]["coordinates"])}}
                                 for i, gid in enumerate(d.id)]},
        }

    views = [{"id": "v1", "label": "1. Nonprofit density vs. need",
              "controls": [["type", "Nonprofit type"], ["show", "Show"]],
              "note": "Tract maps label deserts only for All nonprofits and People-serving; single types show "
                      "density only, because tract counts of one type are mostly zero."}]
    if v2:
        views.append({"id": "v2", "label": "2. Where foundation money lands",
                      "controls": [["measure", "Show"], ["passthrough", "Pass-through recipients (DAFs, regranters)"]],
                      "note": "Pass-through recipients pass money on to others, so excluding them shows where "
                              "money is used more directly."})
    else:
        views.append({"id": "v2", "label": "2. Where foundation money lands (coming soon)", "disabled": True})
    if v3:
        views.append({"id": "v3", "label": "3. Nonprofit mix: high- vs. low-need areas",
                      "controls": [["show", "Show"], ["type", "Nonprofit type"]],
                      "note": "Counts organizations at their filing address. About a quarter have no NTEE code; "
                              "shares use only those with one."})
    else:
        views.append({"id": "v3", "label": "3. Nonprofit mix (coming soon)", "disabled": True})
    return {"levels": levels, "views": views, "layers": layers}


PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nonprofits, need and foundation money in Massachusetts</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  html, body, #map { height: 100%; margin: 0; }
  body { font: 13px/1.4 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
         color: #222; }
  .panel { background: rgba(255,255,255,0.96); padding: 10px 12px; border-radius: 6px;
           box-shadow: 0 1px 4px rgba(0,0,0,0.25); }
  #controls { width: 290px; }
  #controls h1 { font-size: 15px; margin: 0 0 6px; }
  #controls label.row { display: block; margin: 8px 0 2px; font-weight: 600; }
  #controls select { width: 100%; padding: 3px; font-size: 13px; }
  #controls .levels label { margin-right: 12px; }
  #controls .note { color: #555; font-size: 12px; margin-top: 8px; }
  #legend { width: 270px; max-height: 55vh; overflow-y: auto; }
  #legend h2 { font-size: 13px; margin: 0 0 6px; }
  .item { display: flex; align-items: flex-start; margin: 3px 0; }
  .sw { flex: 0 0 14px; height: 14px; margin: 2px 7px 0 0; border: 1px solid #999; }
  .item small { display: block; color: #666; }
  .tip b { display: block; margin-bottom: 3px; }
  .tip td { padding: 0 6px 0 0; vertical-align: top; }
  .tip td.v { font-weight: 600; }
  .tip .noteline { color: #8a5a00; padding-top: 3px; }
</style>
</head>
<body>
<div id="map"></div>
<script>
const CFG = __CFG__;

const map = L.map("map", {preferCanvas: true, zoomSnap: 0.5}).setView([42.15, -71.6], 8.5);
L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
  {attribution: "Tiles &copy; Esri | Data: IRS 990 filings, ACS 2020-2024, BU Spark DS539", maxZoom: 16}).addTo(map);

const state = {level: "town", view: "v1", keys: {}, college: true};
let current = null;

function fmt(v, kind) {
  if (v === null || v === undefined || v === "" || (typeof v === "number" && isNaN(v))) return kind === "note" ? "" : "&ndash;";
  switch (kind) {
    case "int": return Math.round(v).toLocaleString();
    case "num0": return Math.round(v).toString();
    case "num2": return v.toFixed(2);
    case "pct": return v.toFixed(1) + "%";
    case "money": return "$" + Math.round(v).toLocaleString();
    case "money2": return "$" + v.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2});
    case "bool": return v ? "Yes" : "No";
    default: return String(v);
  }
}

function tipHtml(level, i) {
  const L_ = CFG.levels[level];
  let rows = "", note = "";
  for (const [label, col, kind] of current.tip) {
    const v = L_.cols[col] ? L_.cols[col][i] : null;
    if (kind === "note") { if (v) note = `<div class="noteline">${v}</div>`; continue; }
    rows += `<tr><td>${label}</td><td class="v">${fmt(v, kind)}</td></tr>`;
  }
  return `<div class="tip"><b>${L_.names[i]}</b><table>${rows}</table>${note}</div>`;
}

const geoLayers = {}, collegeLayers = {};
for (const level of Object.keys(CFG.levels)) {
  const lv = CFG.levels[level];
  geoLayers[level] = L.geoJSON(lv.geo, {
    style: () => ({weight: level === "tract" ? 0.3 : 0.6, color: "#ffffff", fillOpacity: 0.78}),
    onEachFeature: (f, layer) => {
      layer.bindTooltip(() => tipHtml(level, f.properties.i), {sticky: true});
      layer.on("mouseover", () => layer.setStyle({weight: 2, color: "#333"}));
      layer.on("mouseout", () => layer.setStyle({weight: level === "tract" ? 0.3 : 0.6, color: "#ffffff"}));
    }
  });
  const set = new Set(lv.college);
  collegeLayers[level] = L.geoJSON({type: "FeatureCollection", features: lv.geo.features.filter(f => set.has(f.properties.i))},
    {style: {color: "#111", weight: 1.6, fill: false}, interactive: false});
}

function layersFor(level, view) { return CFG.layers.filter(l => l.level === level && l.view === view); }

function pickLayer() {
  const view = CFG.views.find(v => v.id === state.view);
  let pool = layersFor(state.level, state.view);
  for (const [key] of view.controls) {
    const opts = [...new Set(pool.map(l => l.keys[key]))];
    if (!opts.includes(state.keys[key])) state.keys[key] = opts[0];
    pool = pool.filter(l => l.keys[key] === state.keys[key]);
  }
  return pool[0];
}

function render() {
  current = pickLayer();
  for (const level of Object.keys(geoLayers)) {
    if (level === state.level) {
      geoLayers[level].addTo(map);
      geoLayers[level].setStyle(f => ({fillColor: current.palette[current.cls[f.properties.i]]}));
      if (state.college) collegeLayers[level].addTo(map); else map.removeLayer(collegeLayers[level]);
    } else {
      map.removeLayer(geoLayers[level]);
      map.removeLayer(collegeLayers[level]);
    }
  }
  drawControls();
  drawLegend();
}

const controlBox = L.control({position: "topleft"});
controlBox.onAdd = () => {
  const div = L.DomUtil.create("div", "panel");
  div.id = "controls";
  L.DomEvent.disableClickPropagation(div);
  L.DomEvent.disableScrollPropagation(div);
  return div;
};
controlBox.addTo(map);

function drawControls() {
  const view = CFG.views.find(v => v.id === state.view);
  let html = `<h1>Nonprofits, need and foundation money in Massachusetts</h1>`;
  html += `<label class="row">Level</label><div class="levels">` + Object.keys(CFG.levels).map(k =>
    `<label><input type="radio" name="level" value="${k}" ${k === state.level ? "checked" : ""}> ${CFG.levels[k].label}</label>`).join("") + `</div>`;
  html += `<label class="row" for="view">View</label><select id="view">` + CFG.views.map(v =>
    `<option value="${v.id}" ${v.id === state.view ? "selected" : ""} ${v.disabled ? "disabled" : ""}>${v.label}</option>`).join("") + `</select>`;
  let pool = layersFor(state.level, state.view);
  for (const [key, label] of view.controls) {
    const opts = [...new Set(pool.map(l => l.keys[key]))];
    if (opts.length === 1 && opts[0] === "All types") { pool = pool.filter(l => l.keys[key] === state.keys[key]); continue; }
    html += `<label class="row" for="k_${key}">${label}</label><select id="k_${key}" data-key="${key}">` +
      opts.map(o => `<option ${o === state.keys[key] ? "selected" : ""}>${o}</option>`).join("") + `</select>`;
    pool = pool.filter(l => l.keys[key] === state.keys[key]);
  }
  html += `<label class="row"><input type="checkbox" id="college" ${state.college ? "checked" : ""}> Outline college areas</label>`;
  if (view.note) html += `<div class="note">${view.note}</div>`;
  const div = document.getElementById("controls");
  div.innerHTML = html;
  div.querySelectorAll("input[name=level]").forEach(el => el.onchange = e => { state.level = e.target.value; render(); });
  div.querySelector("#view").onchange = e => { state.view = e.target.value; render(); };
  div.querySelectorAll("select[data-key]").forEach(el => el.onchange = e => { state.keys[e.target.dataset.key] = e.target.value; render(); });
  div.querySelector("#college").onchange = e => { state.college = e.target.checked; render(); };
}

const legendBox = L.control({position: "bottomright"});
legendBox.onAdd = () => {
  const div = L.DomUtil.create("div", "panel");
  div.id = "legend";
  L.DomEvent.disableScrollPropagation(div);
  return div;
};
legendBox.addTo(map);

function drawLegend() {
  const lg = current.legend;
  let html = `<h2>${lg.title}</h2>`;
  for (const [color, label, desc] of lg.items)
    html += `<div class="item"><span class="sw" style="background:${color}"></span><span>${label}${desc ? `<small>${desc}</small>` : ""}</span></div>`;
  if (state.college) html += `<div class="item"><span class="sw" style="background:#fff;border:2px solid #111"></span><span>College area<small>Students are 30%+ of people in poverty</small></span></div>`;
  if (lg.note) html += `<div class="note" style="color:#555;font-size:12px;margin-top:6px">${lg.note}</div>`;
  document.getElementById("legend").innerHTML = html;
}

render();
</script>
</body>
</html>
"""


PAGE_MOBILE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, viewport-fit=cover">
<title>Nonprofits, need and foundation money in Massachusetts</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  html, body { height: 100%; margin: 0; overflow: hidden; }
  body { font: 14px/1.4 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; color: #222; }
  #map { position: absolute; inset: 0; }
  .card { position: absolute; z-index: 1000; background: rgba(255,255,255,0.97); box-shadow: 0 1px 6px rgba(0,0,0,0.25); }
  #topbar { top: 0; left: 0; right: 0; padding: 8px 10px calc(8px) 12px; display: flex; align-items: center; gap: 8px;
            padding-top: calc(8px + env(safe-area-inset-top)); }
  #topbar .t { flex: 1; min-width: 0; }
  #topbar .t b { display: block; font-size: 14px; }
  #topbar .t span { display: block; font-size: 12px; color: #555; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  button { font: inherit; border: 0; border-radius: 18px; padding: 7px 14px; background: #2F6690; color: #fff; font-weight: 600; }
  button.ghost { background: #eef2f6; color: #222; }
  #sheet { left: 0; right: 0; bottom: 0; max-height: 75vh; overflow-y: auto; border-radius: 14px 14px 0 0;
           padding: 12px 14px calc(14px + env(safe-area-inset-bottom)); transform: translateY(105%); transition: transform .2s; }
  #sheet.open { transform: translateY(0); }
  #sheet label.row { display: block; margin: 10px 0 4px; font-weight: 600; font-size: 13px; }
  #sheet select { width: 100%; padding: 8px; font-size: 15px; border-radius: 8px; border: 1px solid #bbb; background: #fff; }
  .seg { display: flex; gap: 6px; }
  .seg button { flex: 1; background: #eef2f6; color: #222; }
  .seg button.on { background: #2F6690; color: #fff; }
  .chk { display: flex; align-items: center; gap: 8px; margin-top: 12px; }
  .chk input { width: 18px; height: 18px; }
  .note { color: #555; font-size: 12px; margin-top: 10px; }
  .sheethead { display: flex; justify-content: space-between; align-items: center; }
  .sheethead b { font-size: 15px; }
  #legend { left: 8px; bottom: calc(8px + env(safe-area-inset-bottom)); max-width: 62vw; border-radius: 10px; padding: 7px 10px; }
  #legend .head { font-weight: 600; font-size: 12px; }
  #legend .body { display: none; margin-top: 6px; max-height: 40vh; overflow-y: auto; }
  #legend.open .body { display: block; }
  .item { display: flex; align-items: flex-start; margin: 3px 0; font-size: 12px; }
  .sw { flex: 0 0 13px; height: 13px; margin: 2px 6px 0 0; border: 1px solid #999; }
  .item small { display: block; color: #666; }
  #info { left: 8px; right: 8px; bottom: calc(8px + env(safe-area-inset-bottom)); border-radius: 12px; padding: 10px 12px; display: none; }
  #info.show { display: block; }
  #info .x { position: absolute; top: 6px; right: 6px; padding: 4px 10px; }
  .tip b { display: block; margin: 0 40px 4px 0; }
  .tip table { width: 100%; font-size: 13px; }
  .tip td { padding: 1px 6px 1px 0; vertical-align: top; }
  .tip td.v { font-weight: 600; text-align: right; }
  .tip .noteline { color: #8a5a00; padding-top: 3px; font-size: 12px; }
  .leaflet-control-attribution { font-size: 9px; }
</style>
</head>
<body>
<div id="map"></div>
<div id="topbar" class="card">
  <div class="t"><b>Nonprofits &amp; need in Massachusetts</b><span id="subtitle"></span></div>
  <button id="openSheet">Layers</button>
</div>
<div id="legend" class="card"><div class="head" id="legendHead">Legend &#9656;</div><div class="body" id="legendBody"></div></div>
<div id="info" class="card"><button class="ghost x" id="closeInfo">&times;</button><div id="infoBody"></div></div>
<div id="sheet" class="card"></div>
<script>
const CFG = __CFG__;
const MA_BOUNDS = [[41.23, -73.51], [42.89, -69.93]];

const map = L.map("map", {preferCanvas: true, zoomControl: false, zoomSnap: 0.25, attributionControl: true});
map.fitBounds(MA_BOUNDS, {padding: [10, 10]});
L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
  {attribution: "Tiles &copy; Esri | IRS 990, ACS 2020-2024, BU Spark DS539", maxZoom: 16}).addTo(map);

const state = {level: "town", view: "v1", keys: {}, college: true};
let current = null, selected = null;

function fmt(v, kind) {
  if (v === null || v === undefined || v === "" || (typeof v === "number" && isNaN(v))) return kind === "note" ? "" : "&ndash;";
  switch (kind) {
    case "int": return Math.round(v).toLocaleString();
    case "num0": return Math.round(v).toString();
    case "num2": return v.toFixed(2);
    case "pct": return v.toFixed(1) + "%";
    case "money": return "$" + Math.round(v).toLocaleString();
    case "money2": return "$" + v.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2});
    case "bool": return v ? "Yes" : "No";
    default: return String(v);
  }
}

function tipHtml(level, i) {
  const L_ = CFG.levels[level];
  let rows = "", note = "";
  for (const [label, col, kind] of current.tip) {
    const v = L_.cols[col] ? L_.cols[col][i] : null;
    if (kind === "note") { if (v) note = `<div class="noteline">${v}</div>`; continue; }
    rows += `<tr><td>${label}</td><td class="v">${fmt(v, kind)}</td></tr>`;
  }
  return `<div class="tip"><b>${L_.names[i]}</b><table>${rows}</table>${note}</div>`;
}

const baseWeight = level => (level === "tract" ? 0.3 : 0.6);
const geoLayers = {}, collegeLayers = {};
for (const level of Object.keys(CFG.levels)) {
  const lv = CFG.levels[level];
  geoLayers[level] = L.geoJSON(lv.geo, {
    style: () => ({weight: baseWeight(level), color: "#ffffff", fillOpacity: 0.8}),
    onEachFeature: (f, layer) => layer.on("click", () => select(level, f.properties.i, layer))
  });
  const set = new Set(lv.college);
  collegeLayers[level] = L.geoJSON({type: "FeatureCollection", features: lv.geo.features.filter(f => set.has(f.properties.i))},
    {style: {color: "#111", weight: 1.4, fill: false}, interactive: false});
}

function select(level, i, layer) {
  if (selected) selected.layer.setStyle({weight: baseWeight(selected.level), color: "#ffffff"});
  selected = {level, i, layer};
  layer.setStyle({weight: 2.5, color: "#222"});
  document.getElementById("infoBody").innerHTML = tipHtml(level, i);
  document.getElementById("info").classList.add("show");
  document.getElementById("legend").style.display = "none";
}

function closeInfo() {
  if (selected) selected.layer.setStyle({weight: baseWeight(selected.level), color: "#ffffff"});
  selected = null;
  document.getElementById("info").classList.remove("show");
  document.getElementById("legend").style.display = "";
}
document.getElementById("closeInfo").onclick = closeInfo;

function layersFor(level, view) { return CFG.layers.filter(l => l.level === level && l.view === view); }

function pickLayer() {
  const view = CFG.views.find(v => v.id === state.view);
  let pool = layersFor(state.level, state.view);
  for (const [key] of view.controls) {
    const opts = [...new Set(pool.map(l => l.keys[key]))];
    if (!opts.includes(state.keys[key])) state.keys[key] = opts[0];
    pool = pool.filter(l => l.keys[key] === state.keys[key]);
  }
  return pool[0];
}

function render() {
  current = pickLayer();
  closeInfo();
  for (const level of Object.keys(geoLayers)) {
    if (level === state.level) {
      geoLayers[level].addTo(map);
      geoLayers[level].setStyle(f => ({fillColor: current.palette[current.cls[f.properties.i]]}));
      if (state.college) collegeLayers[level].addTo(map); else map.removeLayer(collegeLayers[level]);
    } else {
      map.removeLayer(geoLayers[level]);
      map.removeLayer(collegeLayers[level]);
    }
  }
  const view = CFG.views.find(v => v.id === state.view);
  const parts = [CFG.levels[state.level].label, view.label.replace(/^\\d\\.\\s*/, "")]
    .concat(view.controls.map(([k]) => state.keys[k]).filter(v => v && v !== "All types"));
  document.getElementById("subtitle").textContent = parts.join(" \\u00b7 ");
  drawSheet();
  drawLegend();
}

function drawSheet() {
  const view = CFG.views.find(v => v.id === state.view);
  let html = `<div class="sheethead"><b>Map layers</b><button id="closeSheet">Done</button></div>`;
  html += `<label class="row">Level</label><div class="seg">` + Object.keys(CFG.levels).map(k =>
    `<button data-level="${k}" class="${k === state.level ? "on" : ""}">${CFG.levels[k].label}</button>`).join("") + `</div>`;
  html += `<label class="row" for="view">View</label><select id="view">` + CFG.views.map(v =>
    `<option value="${v.id}" ${v.id === state.view ? "selected" : ""} ${v.disabled ? "disabled" : ""}>${v.label}</option>`).join("") + `</select>`;
  let pool = layersFor(state.level, state.view);
  for (const [key, label] of view.controls) {
    const opts = [...new Set(pool.map(l => l.keys[key]))];
    if (opts.length === 1 && opts[0] === "All types") { pool = pool.filter(l => l.keys[key] === state.keys[key]); continue; }
    html += `<label class="row" for="k_${key}">${label}</label><select id="k_${key}" data-key="${key}">` +
      opts.map(o => `<option ${o === state.keys[key] ? "selected" : ""}>${o}</option>`).join("") + `</select>`;
    pool = pool.filter(l => l.keys[key] === state.keys[key]);
  }
  html += `<label class="chk"><input type="checkbox" id="college" ${state.college ? "checked" : ""}> Outline college areas</label>`;
  if (view.note) html += `<div class="note">${view.note}</div>`;
  html += `<div class="note">Tap an area on the map for details. A larger version of this map works best on a computer.</div>`;
  const sheet = document.getElementById("sheet");
  sheet.innerHTML = html;
  sheet.querySelector("#closeSheet").onclick = () => sheet.classList.remove("open");
  sheet.querySelectorAll("button[data-level]").forEach(el => el.onclick = () => { state.level = el.dataset.level; render(); });
  sheet.querySelector("#view").onchange = e => { state.view = e.target.value; render(); };
  sheet.querySelectorAll("select[data-key]").forEach(el => el.onchange = e => { state.keys[e.target.dataset.key] = e.target.value; render(); });
  sheet.querySelector("#college").onchange = e => { state.college = e.target.checked; render(); };
}
document.getElementById("openSheet").onclick = () => document.getElementById("sheet").classList.add("open");

function drawLegend() {
  const lg = current.legend;
  let html = "";
  for (const [color, label, desc] of lg.items)
    html += `<div class="item"><span class="sw" style="background:${color}"></span><span>${label}${desc ? `<small>${desc}</small>` : ""}</span></div>`;
  if (state.college) html += `<div class="item"><span class="sw" style="background:#fff;border:2px solid #111"></span><span>College area</span></div>`;
  if (lg.note) html += `<div class="note">${lg.note}</div>`;
  document.getElementById("legendBody").innerHTML = html;
  const open = document.getElementById("legend").classList.contains("open");
  document.getElementById("legendHead").innerHTML = (open ? "Legend &#9662; " : "Legend &#9656; ") + lg.title;
}
document.getElementById("legendHead").onclick = () => { document.getElementById("legend").classList.toggle("open"); drawLegend(); };

render();
</script>
</body>
</html>
"""


def main():
    args = parse_args()
    cfg = build(args)
    data = json.dumps(cfg, separators=(",", ":"), allow_nan=False).replace("</", "<\\/")
    Path(args.out).write_text((PAGE_MOBILE if args.mobile else PAGE).replace("__CFG__", data), encoding="utf-8")
    print(f"Saved {args.out} ({Path(args.out).stat().st_size / 1e6:.1f} MB, {len(cfg['layers'])} layers)")


if __name__ == "__main__":
    main()
