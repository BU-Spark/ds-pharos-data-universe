# Grant Recipient Geocoding (Milestone 4, Task 3.1)

Places foundation grant recipients in census tracts so View 2 can show where grant dollars land. Location is the recipient's **IRS-registered address** (by EIN), the same basis View 2 used before.

## Method
1. **Recipients** (`r01`): one row per matched recipient EIN from `ne_grant_matches.csv` (New England grant matching). Scope: recipients registered in the six New England states.
2. **Reuse** (`r01`): a recipient that files a 990 itself is already in the filer placement (`ne_placement_org.csv`); its tract and `placement_method` are reused as-is.
3. **New geocoding** (`r01` → Census → `r02`): other recipients use their IRS Business Master File (BMF) street address. One Census batch, Benchmark `Public_AR_Current`, Vintage `ACS2024_Current`. A match in a different state than the recipient's goes to ZIP fallback.
4. **ZIP fallback** (`r02`): PO boxes and failed addresses use the same rules as the filer placement (`zip_fallback_cluster`, then `zip_fallback_area`).
5. **Unplaced** (`r02`): recipients with no registered address are kept (by the state on the grant record) and left unplaced with a reason, following the client's guidance not to guess a location.

## Results (tax years 2024–2025)
20,363 New England recipients, $7.26B in matched grants.

| State | Recipients | Dollars | Tract-level | ZIP (approx.) | Unplaced |
|---|---:|---:|---:|---:|---:|
| MA | 9,103 | $4,887M | 80.8% | 18.2% | 1.0% |
| CT | 4,491 | $1,054M | 73.1% | 25.6% | 1.2% |
| ME | 2,335 | $490M | 67.0% | 31.5% | 1.5% |
| NH | 1,643 | $235M | 72.0% | 25.3% | 2.7% |
| RI | 1,272 | $323M | 58.1% | 39.6% | 2.3% |
| VT | 1,519 | $273M | 52.4% | 47.2% | 0.4% |
| **Total** | **20,363** | **$7,262M** | **76.4%** | **22.4%** | **1.1%** |

(percentages are shares of dollars)

- 14,483 recipients (93% of in-scope dollars) were already in the filer placement, so only 3,700 addresses needed Census geocoding (93.8% matched).
- Unplaced (934): ZIP not placeable 426, government agencies with no BMF listing 288, revoked EINs 200, unlisted EINs 10, no address 10.
- 1,438 recipients ($378M) are on New England grant records but registered elsewhere (mostly national organizations in NY, CA); by the registered-address rule they are outside New England.

## Inputs
| File | Where |
|---|---|
| `ne_grant_matches.csv` | `data/outputs/ne_matching/` (grant matching) |
| `bmf_clean.parquet` | `data/outputs/pf_recipient_matching/` (PF recipient EIN matching) |
| `ne_placement_org.csv`, `ne_placement_filing.csv` | `data/outputs/ne_geocoding/placement/` (`src/task3-newengland-geocoding`) |
| ZCTA-tract file, CT Gazetteer | `data/raw/` (see `src/task3-newengland-geocoding`) |

## How to run
```bash
cd src/task3-recipient-geocoding
python r01_build_recipients.py
# upload data/outputs/ne_recipient_placement/census_batches/recipient_batch_01.csv to the Census batch geocoder
# (Public_AR_Current / ACS2024_Current), save as census_results/recipient_batch_01_result.csv
python r02_place_recipients.py
```

## Outputs (`data/outputs/ne_recipient_placement/`, on the team Drive)
- `ne_recipient_placement.csv`: one row per recipient EIN. Join to grants on `recipient_ein`.
  Key columns: `final_tract_geoid`, `placement_method`, `placement_precision` (tract / zip_approx / none), `source` (filer_placement / bmf_geocode / bmf_zip / none), `unplaced_reason`, `total_amount`
- `ne_recipient_placement_summary.csv`: the table above

## Notes
- A recipient's registered address may be its headquarters, not where the grant is used.
- Pass-through recipients (donor-advised funds, community foundations) are placed at their own address; View 2 has a toggle to exclude them.

### AI Usage
- AI-C: Used Claude to help write the scripts and check the outputs. I ran the Census batch, reviewed the results and decided how to handle recipients with no address.
