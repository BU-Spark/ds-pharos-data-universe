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
| `pf_recipients_matched.parquet`, `bmf_clean.parquet` | PF recipient EIN matching (`src/pf-recipient-matching/`): grant ZIPs and IRS addresses | Yeongchan Jang |
| ZCTA-to-tract relationship file | Census Bureau, downloaded by the cell | |

View 1's files and the two parquet files are downloaded from the shared Drive by file ID. The two `ne_` files are read from `MyDrive/ne_matching` (the output of `src/ne-matching/`).

## How to run (Google Colab)

1. Run the cells in `src/ne-matching/` first, so `ne_grant_matches.csv` and `ne_grant_passthrough_labels.csv` exist in `MyDrive/ne_matching`.
2. Paste `view2_where_money_lands_colab.py` into one Colab cell and run it. A sign-in pop-up asks for Drive access the first time.
3. Outputs are saved to `MyDrive/view2_where_money_lands`.

Settings at the top of the cell: `NEED_VAR`, `SPLIT` and `LOW_POP`, the same as Views 1 and 3.

## Method

- **Grants:** every 990-PF grant to an MA recipient except individuals, foreign recipients and placeholders. Each foundation's **latest tax year only**, so a foundation that filed for both 2024 and 2025 is not counted twice.
- **Placement:**
  1. **Recipient address:** if the recipient's EIN is in View 1's `org_tract_town.csv`, that tract and town are used.
  2. **ZIP fallback:** otherwise the recipient's IRS ZIP (or the ZIP on the grant) is placed in the tract that covers most of that ZIP, and that tract's town.
  3. **Unplaced:** ZIPs with no Census ZIP area (mostly PO-box-only ZIPs).
- **Need groups:** the same as Views 1 and 3. Areas with 500+ residents are split by poverty rate into the top quarter (high need), bottom quarter (low need) and the rest. Income quarters use median household income the same way.
- **Pass-through toggle:** `grant_dollars_per_1k_excl_passthrough` leaves out dollars to recipients labeled `daf_sponsor`, `community_foundation`, `federated_giving`, `public_foundation` or `private_foundation`.
- **Medians, not averages:** a few downtown tracts with hospital and university headquarters receive most of the money, so the summary uses medians and the share of areas with any grant.

## Outputs (`MyDrive/view2_where_money_lands`)

| File | Contents |
|---|---|
| `view2_tracts.csv` | One row per tract (`final_tract_geoid`), in the shared combined-map format |
| `view2_towns.csv` | One row per city or town (`town_geoid`), in the same format |
| `view2_summary.xlsx` | By need group and income quarter (tracts and towns), how grants were placed, top tracts and towns |
| `view2_new_columns.csv` | Data dictionary rows in the team template |

## Results (latest tax year per foundation)

74,414 grants to MA recipients, $5.16B. 76% of dollars placed by recipient address, 16% by ZIP, 8% unplaced.

- **Concentrated:** the top 10 tracts receive 47% of placed dollars, and Boston and Cambridge 70%.
- **No clear link to need per resident:** rank correlation with poverty 0.03, with income 0.11.
- **Median per resident:** $50 in high-need tracts vs. $34 in low-need tracts, but $33 vs. $31 once college-flagged tracts are left out.
- **No grants at all:** 21.6% of high-need tracts vs. 12.3% of low-need tracts.
- **Pass-through:** 9.3% of placed dollars, over half of it in one downtown Boston tract.

## Limitations

- Money is placed at the recipient's registered address (headquarters), not where it is spent.
- 8% of dollars are unplaced and 16% are placed only by ZIP; geocoding recipient addresses would improve both.
- Grants to recipients with no matched EIN are placed by the ZIP on the grant and cannot be labeled pass-through.

## AI Disclosure

- Menahil Bakhat: mbakhat@bu.edu
- AI-A (AI-assisted): I used Claude to help plan View 2, write the Colab cell (grant placement, per-resident rates, need and income groups, pass-through toggle and summary tables), find the View 1 input files on the team Drive, and draft this README. I ran the code myself on the real data, checked the results (1,620 tracts and 351 towns matching View 1, unique keys, placed dollars adding up, need-group cutoffs matching View 3), reviewed the top tracts and towns for anything unexpected, and decided how to present the results (latest tax year per foundation, medians instead of averages, MA only for the final map).
- Tool: Claude
