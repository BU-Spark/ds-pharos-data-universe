"""Step R4: combine reuse + Census results, ZIP fallback, and write one row per recipient EIN.

placement_method values match the filer file:
  tract_direct / tract_retry       (reused filer placement, or Census match on the BMF address)
  zip_fallback_cluster / zip_fallback_area   (same ZIP rules as 08_zip_fallback.py)
  unplaced                         (with unplaced_reason)
Recipients with no registered address but a New England state on the grant record are kept
in scope and left unplaced with a reason (client guidance: do not guess a location).

Inputs:  data/outputs/ne_recipient_placement/recipients_all.csv
         data/outputs/ne_recipient_placement/census_results/recipient_batch_01_result.csv
         data/outputs/ne_matching/ne_grant_matches.csv
         data/outputs/ne_geocoding/placement/ne_placement_filing.csv
         data/raw/ (ZCTA-tract file, CT Gazetteer; loaded via task3-newengland-geocoding/08_zip_fallback.py)
Output:  data/outputs/ne_recipient_placement/ne_recipient_placement.csv, ne_recipient_placement_summary.csv
"""
import csv
import importlib.util
import re
import sys
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent
DATA = BASE.parents[1] / "data"
GEO = BASE.parent / "task3-newengland-geocoding"     # reuse its ZIP fallback helpers
OUT = DATA / "outputs" / "ne_recipient_placement"
NE_FIPS = {"MA": "25", "CT": "09", "RI": "44", "NH": "33", "VT": "50", "ME": "23"}

# reuse the ZCTA-tract loader (with CT planning-region conversion) from the filer geocoding
sys.path.insert(0, str(GEO))
spec = importlib.util.spec_from_file_location("zipfb", GEO / "08_zip_fallback.py")
zipfb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(zipfb)

REASON = {"ein_government_likely": "government_no_bmf", "gov_name_review": "government_no_bmf",
          "ein_revoked": "revoked_ein", "ein_unlisted_kept": "unlisted_ein"}


def main():
    r = pd.read_csv(OUT / "recipients_all.csv", dtype=str, keep_default_na=False)
    r["total_amount"] = pd.to_numeric(r["total_amount"])
    # grant-record state is used only when the EIN has no registered address at all
    # (in BMF with a blank state = registered abroad -> out of scope)
    no_reg = (r["registered_state"] == "") & (r["in_bmf"] == "False")
    r["scope_state"] = r["registered_state"].where(~no_reg, r["grant_recipient_state"])
    r = r[r["scope_state"].isin(NE_FIPS)].copy()
    r["scope_fips"] = r["scope_state"].map(NE_FIPS)

    # most common match_method per recipient -> reason if unplaced
    g = pd.read_csv(DATA / "outputs" / "ne_matching" / "ne_grant_matches.csv", dtype=str, keep_default_na=False,
                    usecols=["recipient_ein", "match_method", "is_matched"])
    mm = g[g.is_matched == "True"].groupby("recipient_ein")["match_method"].agg(lambda s: s.mode().iat[0])
    r["main_match_method"] = r["ein"].map(mm).fillna("")

    # Census results
    res = {}
    with (OUT / "census_results" / "recipient_batch_01_result.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.reader(f):
            if not row:
                continue
            ein, status = row[0][1:], row[2]
            d = {"census_match_status": status, "latitude": "", "longitude": "", "census_tract_geoid": ""}
            if status == "Match" and len(row) >= 12:
                lon, lat = [v.strip() for v in row[5].split(",")]
                st, co, tr = [v.strip() for v in row[8:11]]
                if re.fullmatch(r"\d{2}", st) and re.fullmatch(r"\d{3}", co) and re.fullmatch(r"\d{6}", tr):
                    d.update(latitude=lat, longitude=lon, census_tract_geoid=st + co + tr)
            res[ein] = d
    with (OUT / "census_batches" / "recipient_batch_01.csv").open(newline="") as f:
        sent = {row[0][1:] for row in csv.reader(f) if row}
    if set(r.loc[r["action"] == "bmf_geocode", "ein"]) != sent:
        raise ValueError("In-scope bmf_geocode recipients differ from the Census batch")
    if not sent <= set(res):
        raise ValueError(f"{len(sent - set(res))} batch recipients missing from Census results")
    cr = pd.DataFrame.from_dict(res, orient="index").rename_axis("ein").reset_index()
    r = r.merge(cr, on="ein", how="left").fillna("")

    # ZIP rules, same as the filer placement
    f = pd.read_csv(DATA / "outputs" / "ne_geocoding" / "placement" / "ne_placement_filing.csv", dtype=str, keep_default_na=False)
    f = f[f["placement_method"].isin(["tract_direct", "tract_retry"])]
    f["state_fips"] = f["final_tract_geoid"].str[:2]
    cl = (f.drop_duplicates(["zip5", "state_fips", "final_tract_geoid", "ein"])
           .groupby(["zip5", "state_fips", "final_tract_geoid"]).size().rename("n").reset_index()
           .sort_values(["zip5", "state_fips", "n", "final_tract_geoid"], ascending=[True, True, False, True])
           .drop_duplicates(["zip5", "state_fips"])
           .rename(columns={"final_tract_geoid": "cluster_tract"})[["zip5", "state_fips", "cluster_tract"]])
    rel = zipfb.load_zcta_tract()
    ar = (rel.sort_values(["zip5", "state_fips", "AREALAND_PART"], ascending=[True, True, False])
             .drop_duplicates(["zip5", "state_fips"]).rename(columns={"tract": "area_tract"})
             [["zip5", "state_fips", "area_tract"]])
    r = (r.merge(cl, left_on=["zip5", "scope_fips"], right_on=["zip5", "state_fips"], how="left").drop(columns="state_fips")
          .merge(ar, left_on=["zip5", "scope_fips"], right_on=["zip5", "state_fips"], how="left").drop(columns="state_fips")
          .fillna(""))

    out = []
    for x in r.itertuples(index=False):
        reuse = x.action == "reuse_filer_placement"
        census_ok = x.census_tract_geoid != "" and x.census_tract_geoid[:2] == x.scope_fips
        if reuse:
            method, tract, source = x.placement_method, x.final_tract_geoid, "filer_placement"
        elif census_ok:
            method, tract, source = "tract_direct", x.census_tract_geoid, "bmf_geocode"
        elif x.cluster_tract:
            method, tract, source = "zip_fallback_cluster", x.cluster_tract, "bmf_zip"
        elif x.area_tract:
            method, tract, source = "zip_fallback_area", x.area_tract, "bmf_zip"
        else:
            method, tract, source = "unplaced", "", "none"
        reason = ""
        if method == "unplaced":
            reason = (REASON.get(x.main_match_method, "no_address") if x.action == "no_address"
                      else "zip_not_placeable")
        out.append({"recipient_ein": x.ein, "state": x.scope_state, "n_grants": int(x.n_grants),
                    "total_amount": x.total_amount, "placement_method": method,
                    "placement_precision": {"tract_direct": "tract", "tract_retry": "tract", "unplaced": "none"}
                                           .get(method, "zip_approx"),
                    "final_tract_geoid": tract, "final_county_fips": tract[:5], "source": source,
                    "unplaced_reason": reason, "census_match_status": x.census_match_status,
                    "latitude": x.latitude if census_ok and not reuse else "",
                    "longitude": x.longitude if census_ok and not reuse else "",
                    "zip5": x.zip5, "main_match_method": x.main_match_method})
    o = pd.DataFrame(out)
    o.to_csv(OUT / "ne_recipient_placement.csv", index=False)

    order = ["tract_direct", "tract_retry", "zip_fallback_cluster", "zip_fallback_area", "unplaced"]
    cnt = pd.crosstab(o.state, o.placement_method).reindex(columns=order, fill_value=0)
    dol = o.pivot_table(index="state", columns="placement_method", values="total_amount", aggfunc="sum",
                        fill_value=0).reindex(columns=order, fill_value=0)
    s = pd.DataFrame({"recipients": cnt.sum(axis=1), "dollars_m": (dol.sum(axis=1) / 1e6).round(1),
                      "tract_level_dollars_pct": ((dol.tract_direct + dol.tract_retry) / dol.sum(axis=1) * 100).round(1),
                      "zip_dollars_pct": ((dol.zip_fallback_cluster + dol.zip_fallback_area) / dol.sum(axis=1) * 100).round(1),
                      "unplaced_dollars_pct": (dol.unplaced / dol.sum(axis=1) * 100).round(1)})
    tot = o.groupby("placement_method").total_amount.sum().reindex(order, fill_value=0)
    s.loc["TOTAL"] = [len(o), round(o.total_amount.sum() / 1e6, 1),
                      round((tot.tract_direct + tot.tract_retry) / tot.sum() * 100, 1),
                      round((tot.zip_fallback_cluster + tot.zip_fallback_area) / tot.sum() * 100, 1),
                      round(tot.unplaced / tot.sum() * 100, 1)]
    s.reset_index().to_csv(OUT / "ne_recipient_placement_summary.csv", index=False)
    pd.set_option("display.width", 200)
    print("Recipients by method:\n", pd.concat([cnt, cnt.sum().to_frame("TOTAL").T]).to_string())
    print("\nDollars:\n", s.to_string())
    print("\nSource:", o.source.value_counts().to_dict())
    print("Unplaced reasons:", o.unplaced_reason.replace("", pd.NA).dropna().value_counts().to_dict())


if __name__ == "__main__":
    main()
