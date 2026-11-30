# View 2: Where foundation money lands (Milestone 4)

Foundation (990-PF) grant dollars received per 1,000 residents in each Massachusetts census tract and town, compared with poverty and income. Money is placed at the **recipient's** location, not the foundation's office. A pass-through toggle removes dollars that go to DAF sponsors, community foundations, federated giving (such as United Way) and other foundations, since that money is passed on to other grantees.

| File | What it is |
|---|---|
| `view2_where_money_lands_colab.py` | The whole view in one Colab cell. Builds the tract and town tables, the need and income groups, and the summary tables. |

## Inputs

| Input | Where it comes from | By |
|---|---|---|
| `ne_grant_matches.csv` | New England recipient matching (`src/ne-matching/`): one row per grant with the final recipient EIN | Menahil Bakhat |
| `ne_grant_passthrough_labels.csv` | Pass-through labels for each matched grant (`src/ne-matching/`) | Menahil Bakhat |
| `tracts_by_type.csv`, `towns_by_type.csv` | View 1: population, poverty, income and college flag for every MA tract and town | Yeongchan Jang |
| `org_tract_town.csv` | View 1: tract and town for every MA organization, based on `ne_placement_org.csv` | Yeongchan Jang, Yunho Choi |
| `ne_recipient_placement.csv` | Grant recipient geocoding (`src/task3-recipient-geocoding/`): tract for every matched recipient EIN, by its IRS-registered address | Yunho Choi |
| `pf_recipients_matched.parquet` | PF recipient EIN matching (`src/pf-recipient-matching/`): the ZIP on each grant, for unmatched recipients | Yeongchan Jang |
| ZCTA-to-tract relationship file | Census Bureau, downloaded by the cell | |

View 1's files, the recipient placement file and the parquet file are downloaded from the shared Drive by file ID. The two `ne_` files are read from `MyDrive/ne_matching` (the output of `src/ne-matching/`).

## How to run (Google Colab)

1. Run the cells in `src/ne-matching/` first, so `ne_grant_matches.csv` and `ne_grant_passthrough_labels.csv` exist in `MyDrive/ne_matching`.
2. Paste `view2_where_money_lands_colab.py` into one Colab cell and run it. A sign-in pop-up asks for Drive access the first time.
3. Outputs are saved to `MyDrive/view2_where_money_lands`.

Settings at the top of the cell: `NEED_VAR`, `SPLIT` and `LOW_POP`, the same as Views 1 and 3.

## Method

- **Grants:** every 990-PF grant to an MA recipient except individuals, foreign recipients and placeholders. A matched recipient counts as MA when it is **registered** in MA (Yunho's placement file); an unmatched one when the grant lists an MA address. Each foundation's **latest tax year only**, so a foundation that filed for both 2024 and 2025 is not counted twice.
- **Placement:**
  1. **Matched recipients:** joined on `recipient_ein` to `ne_recipient_placement.csv`, which reuses the filer placement or geocodes the recipient's IRS address (`tract_direct`, `tract_retry`), with ZIP fallback for PO boxes and failed addresses (`zip_fallback_cluster`, `zip_fallback_area`).
  2. **Unmatched recipients:** no EIN to join on, so the ZIP on the grant is placed in the tract that covers most of it (`grant_zip_fallback`).
  3. **Town:** the recipient's town from View 1's `org_tract_town.csv`, else the main town of its tract.
  4. `placement_precision` is `tract`, `zip_approx` or `none`; `dollars_placed_by_zip` adds up the `zip_approx` dollars in each area.
- **Need groups:** the same as Views 1 and 3. Areas with 500+ residents are split by poverty rate into the top quarter (high need), bottom quarter (low need) and the rest. Income quarters use median household income the same way.
- **Rates:** `grant_dollars_per_resident` (for the map) and `grant_dollars_per_1k` (same number × 1,000). The pass-through toggle versions, `grant_dollars_per_resident_excl_passthrough` and `grant_dollars_per_1k_excl_passthrough`, leave out dollars to recipients labeled `daf_sponsor`, `community_foundation`, `federated_giving`, `public_foundation` or `private_foundation`.
- **Medians, not averages:** a few downtown tracts with hospital and university headquarters receive most of the money, so the summary uses medians and the share of areas with any grant.

## Outputs (`MyDrive/view2_where_money_lands`)

| File | Contents |
|---|---|
| `view2_tracts.csv` | One row per tract (`final_tract_geoid`), in the shared combined-map format |
| `view2_towns.csv` | One row per city or town (`town_geoid`), in the same format |
| `view2_summary.xlsx` | By need group and income quarter (tracts and towns), how grants were placed, top tracts and towns |
| `view2_new_columns.csv` | Data dictionary rows in the team template |

## Results (latest tax year per foundation)

72,210 grants to MA recipients, $5.14B. 67% of dollars placed at tract level, 27% by ZIP, 6% unplaced. Tract and town totals match ($4.85B placed).

| Tract need group | Tracts | Share with any grant | Median $ per resident | Share of placed dollars |
|---|---:|---:|---:|---:|
| High need | 398 | 84.2% | $63 | 49.7% |
| Middle | 796 | 89.3% | $26 | 38.1% |
| Low need | 398 | 94.0% | $37 | 10.3% |

- **Concentrated:** the top 10 tracts receive 48% of placed dollars, and Boston and Cambridge 70%. These are hospital, university and large-nonprofit headquarters tracts.
- **High-need tracts are more often left out:** 15.8% of high-need tracts receive no foundation grants, vs. 6.0% of low-need tracts.
- **Medians are higher in high-need tracts** because a few high-poverty urban tracts hold large institutions; the gap in *any* funding is the more reliable finding.
- **Towns:** the gap mostly disappears (88% of high-need towns vs. 91% of low-need towns receive grants), since towns are large enough that almost all get something.
- **Pass-through:** one downtown Boston tract receives over $350M in pass-through dollars (DAF sponsors and similar); the toggle removes them.

## Limitations

- Money is placed at the recipient's registered address (headquarters), not where it is spent.
- 27% of dollars are placed only by ZIP (PO boxes, failed addresses, unmatched recipients) and 6% are unplaced; see `dollars_placed_by_zip` and `placement_precision`.
- Grants to recipients with no matched EIN are placed by the ZIP on the grant and cannot be labeled pass-through.

## AI Disclosure

- Menahil Bakhat: mbakhat@bu.edu
- AI-A (AI-assisted): I used Claude to help plan View 2, write the Colab cell (grant placement, per-resident rates, need and income groups, pass-through toggle and summary tables), find the View 1 input files on the team Drive, and draft this README. I ran the code myself on the real data, checked the results (1,620 tracts and 351 towns matching View 1, unique keys, placed dollars adding up, need-group cutoffs matching View 3), reviewed the top tracts and towns for anything unexpected, and decided how to present the results (latest tax year per foundation, medians instead of averages, MA only for the final map).
- Tool: Claude
