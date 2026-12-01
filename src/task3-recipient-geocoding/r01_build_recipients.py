"""Step R1-R2: build the grant recipient list, reuse filer placements, and prepare one Census batch.

Recipient location = the recipient's IRS-registered address (by EIN), the same basis View 2 used.
  1. reuse_filer_placement: recipient EIN already placed in ne_placement_org.csv (it files a 990 itself)
  2. bmf_geocode:           otherwise, the BMF street address goes to the Census batch geocoder
  3. bmf_po_box:            BMF address is a PO box -> ZIP fallback later
  4. no_address:            EIN not in BMF and not in the filer placement
Scope: recipients registered in the six New England states.

Inputs:  data/outputs/ne_matching/ne_grant_matches.csv (grant matching)
         data/outputs/pf_recipient_matching/bmf_clean.parquet (IRS BMF)
         data/outputs/ne_geocoding/placement/ne_placement_org.csv (filer placement, task3-newengland-geocoding)
Outputs: data/outputs/ne_recipient_placement/recipients_all.csv, census_batches/recipient_batch_01.csv
"""
import re
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent
DATA = BASE.parents[1] / "data"
GRANTS = DATA / "outputs" / "ne_matching" / "ne_grant_matches.csv"
BMF = DATA / "outputs" / "pf_recipient_matching" / "bmf_clean.parquet"
PLACEMENT = DATA / "outputs" / "ne_geocoding" / "placement" / "ne_placement_org.csv"
OUT = DATA / "outputs" / "ne_recipient_placement"
BATCH_DIR = OUT / "census_batches"
NE = {"MA", "CT", "RI", "NH", "VT", "ME"}
BATCH_SIZE = 10_000

# Same PO box rules as the filer geocoding (02_clean + missed "BOX ###" patterns from 06_retry)
PO_BOX = re.compile(r"\b(?:P\s*\.?\s*O\s*\.?\s*BOX|POST\s+OFFICE\s+BOX|P\s*\.?\s*O\s*\.?\s*B\.?(?=\s*\d))\s*#?\s*\w+"
                    r"|^\s*(?:B[O0]\s+)?BOX\s*#?\s*\d+\s*$", re.IGNORECASE)


def clean_text(v):
    return re.sub(r"\s+", " ", v or "").strip().upper()


def zip5(v):
    v = (v or "").strip()
    m = re.match(r"^(\d{5})(?:-?\d{4})?$", v)
    return m.group(1) if m else ""


def main():
    BATCH_DIR.mkdir(parents=True, exist_ok=True)  # also creates OUT
    g = pd.read_csv(GRANTS, dtype=str, keep_default_na=False)
    g["amount"] = pd.to_numeric(g["amount"], errors="coerce").fillna(0)
    m = g[g["is_matched"] == "True"]
    r = (m.groupby("recipient_ein")
          .agg(n_grants=("amount", "size"), total_amount=("amount", "sum"),
               grant_recipient_state=("recipient_state", lambda s: s.mode().iat[0] if len(s.mode()) else ""),
               recipient_class=("recipient_class", lambda s: s.mode().iat[0]))
          .reset_index().rename(columns={"recipient_ein": "ein"}))

    p = pd.read_csv(PLACEMENT, dtype=str, keep_default_na=False)
    p = p[["ein", "state_clean", "placement_method", "placement_precision", "final_tract_geoid"]].rename(
        columns={"state_clean": "filer_state"})
    b = pd.read_parquet(BMF, columns=["EIN", "NAME", "STREET", "CITY", "STATE", "ZIP"])
    b["EIN"] = b["EIN"].astype(str).str.zfill(9)
    b = b.rename(columns={"EIN": "ein", "NAME": "bmf_name", "STREET": "bmf_street", "CITY": "bmf_city",
                          "STATE": "bmf_state", "ZIP": "bmf_zip"})

    r = r.merge(p, on="ein", how="left").merge(b, on="ein", how="left").fillna("")
    r["in_filer_placement"] = r["placement_method"] != ""
    r["in_bmf"] = r["bmf_name"] != ""
    r["street_clean"] = r["bmf_street"].map(clean_text)
    r["city_clean"] = r["bmf_city"].map(clean_text)
    r["state_clean"] = r["bmf_state"].map(clean_text)
    r["zip5"] = r["bmf_zip"].map(zip5)
    # registered state: filer placement first, then BMF
    r["registered_state"] = r["filer_state"].where(r["filer_state"] != "", r["state_clean"])
    r["in_scope"] = r["registered_state"].isin(NE)

    reuse = r["in_filer_placement"] & (r["placement_method"] != "unplaced")
    has_addr = r["in_bmf"] & (r["street_clean"] != "") & (r["city_clean"] != "") & (r["zip5"] != "")
    po = r["street_clean"].str.contains(PO_BOX)
    r["action"] = "no_address"
    r.loc[r["in_bmf"] & (r["zip5"] != ""), "action"] = "bmf_po_box"      # ZIP known, street not usable
    r.loc[has_addr & ~po, "action"] = "bmf_geocode"
    r.loc[reuse, "action"] = "reuse_filer_placement"
    r.to_csv(OUT / "recipients_all.csv", index=False)

    s = r[r["in_scope"]]
    batch = s[s["action"] == "bmf_geocode"]
    for old in BATCH_DIR.glob("recipient_batch_*.csv"):
        old.unlink()
    for i in range(0, len(batch), BATCH_SIZE):
        part = batch.iloc[i:i + BATCH_SIZE]
        part.assign(rid="r" + part["ein"])[["rid", "street_clean", "city_clean", "state_clean", "zip5"]].to_csv(
            BATCH_DIR / f"recipient_batch_{i // BATCH_SIZE + 1:02d}.csv", index=False, header=False)

    tot = r["total_amount"].sum()
    print(f"Matched recipients: {len(r):,} EINs, ${tot / 1e9:.2f}B")
    print(f"  registered in New England (in scope): {len(s):,} EINs, ${s.total_amount.sum() / 1e9:.2f}B "
          f"({s.total_amount.sum() / tot * 100:.1f}% of matched dollars)")
    print(f"  registered outside New England: {(~r.in_scope).sum():,} EINs (out of scope)")
    print("\nIn scope, by action:")
    t = s.groupby("action").agg(recipients=("ein", "size"), dollars=("total_amount", "sum"))
    t["pct_dollars"] = (t.dollars / s.total_amount.sum() * 100).round(1)
    t["dollars"] = (t.dollars / 1e6).round(1).astype(str) + "M"
    print(t.to_string())
    print("\nIn scope, by state (recipients / action):")
    print(pd.crosstab(s["registered_state"], s["action"], margins=True).to_string())
    print(f"\nCensus batch rows: {len(batch):,} -> {sorted(p.name for p in BATCH_DIR.glob('*.csv'))}")


if __name__ == "__main__":
    main()
