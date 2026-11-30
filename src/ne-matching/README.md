# Milestone 4 · Workstream 2: New England matching, unmatched reasons and pass-through labels

Pharos Intelligence: Extend the Data Universe (DS539, Fall 2026)

## What this does

Reports 990-PF grant-recipient match rates for all six New England states (CT, ME, MA, NH, RI, VT), by the
foundation's state and by the recipient's state. It also writes one row per grant with the final recipient EIN,
which goes into Postgres.

No new exact matching is needed. Task 3 (`src/pf-recipient-matching`) already matched every grant row in the
country. Task 4's fuzzy matching was run for MA foundations only, so it is run once more for New England.

## How to run it

Paste `ne_match_rates_colab.py` into one Colab cell and run it. It:

1. downloads Task 3's three parquet files (`pf_recipients_matched`, `pf_recipients_for_fuzzy`,
   `reference_name_index`) from the shared Drive folder `Data/outputs/pf_recipient_matching` by name, so no
   Drive shortcut is needed (a sign-in pop-up asks for Drive access the first time);
2. clones this repo and adds a `--sample ne` option to `src/fuzzy_matching/fuzzy_match.py`;
3. runs fuzzy matching for every grant where the foundation **or** the recipient is in New England
   (skipped on later runs if `fuzzy_matches_ne.csv` already exists in the output folder);
4. builds the tables below and saves them to `MyDrive/ne_matching`.

The fuzzy step compares names state by state against Task 3's reference list, so the result for a given
recipient is the same as in the MA-only Milestone 2 run.

## Results (grants made by foundations in each state)

| State | Matched before fuzzy | After fuzzy | Dollars matched |
| --- | --- | --- | --- |
| CT | 78.6% | 79.3% | 81.3% |
| ME | 79.4% | 80.1% | 81.1% |
| MA | 81.0% | 81.6% | 83.6% |
| NH | 74.5% | 75.1% | 79.9% |
| RI | 80.4% | 80.8% | 84.5% |
| VT | 76.9% | 77.4% | 84.9% |
| New England | 79.8% | 80.4% | 82.8% |

## Definitions

Same as Tasks 3 and 4, so the MA numbers line up with Milestones 2 and 3:

- **Eligible rows:** all rows except `set_aside` (individuals, foreign, "SEE ATTACHED", no name). Government
  recipients stay in the denominator.
- **Matched (standard):** Task 3 matched (verified EIN, exact name, flagged EIN) plus fuzzy F1/F2/F3.
- **Matched (strict):** standard minus Task 3's flagged EIN buckets.
- **Recipient state:** the state on the grant row; if missing or non-US, the matched organization's state.

## Outputs (`outputs/`)

| File | Contents |
| --- | --- |
| `fuzzy_matches_ne.csv` | Fuzzy result per unique recipient (from `fuzzy_match.py`) |
| `ne_match_rates_by_filer_state.csv` | Rows, eligible rows, matched rows, % matched before/after fuzzy, strict %, dollar % for each state + NE total |
| `ne_match_rates_by_recipient_state.csv` | Same table by recipient state |
| `ne_unmatched_breakdown.csv` | Unmatched rows by reason and recipient class, by filer state (input to the 2.4 write-up). Government recipients and placeholder / very short / no-state names are not fuzzy matched by design (`NOT_FUZZY_GOVERNMENT`, `NOT_FUZZY_ELIGIBLE`) |
| `ne_grant_matches.csv` | One row per grant: `filer_ein, taxyear, line_number, filer_state, recipient_state, recipient_ein, match_method, match_tier, is_matched, recipient_class, amount` |
| `ne_matching_new_columns.csv` | Data dictionary rows in the team template |

## Checks

The script prints these at the end:

- how many rows were skipped by the fuzzy step (government recipients, and placeholder / very short / no-state names)
- `filer_ein + taxyear + line_number` is unique
- every matched row has a 9-digit `recipient_ein`
- MA foundations reproduce Milestone 2/3: 90,906 rows, 85,010 eligible, 68,889 matched before fuzzy,
  69,358 after (81.6%)

## Files

Run in this order, each as one Colab cell in the same session:

- `ne_match_rates_colab.py` (2.1): downloads Task 3's outputs, runs fuzzy matching for New England and builds the match rates by state and the grant-level file (reuses `src/fuzzy_matching/match_rate_table.py`)
- `ne_unmatched_reasons_colab.py` (2.4): gives every unmatched or set-aside grant a plain-language reason and writes `ne_unmatched_writeup_tables.xlsx` (overall, MA only, by state, most frequent unmatched names, largest unmatched grants per reason). Reasons come from keyword rules checked in a fixed order, so they are approximate. Grants to individuals are counted but never listed by name
- `ne_passthrough_labels_colab.py` (2.3): labels each matched grant's recipient as `direct`, `daf_sponsor`, `community_foundation`, `federated_giving`, `public_foundation` or `private_foundation`, using the recipient's IRS name and NTEE code (`bmf_clean.parquet`, downloaded from the same Drive folder) plus a short list of manual corrections (`OVERRIDES`). Writes `ne_grant_passthrough_labels.csv` and its data dictionary rows (`ne_passthrough_new_columns.csv`). These labels feed the pass-through toggle in View 2

AI Disclosure

- AI-A (AI-assisted): I used Claude to help plan the New England matching, read the existing Task 3 and Task 4 code on GitHub, write the three Colab cells (New England fuzzy matching and match rates, reasons for unmatched grants, pass-through labels) and draft this README. I ran all the code myself on the real data and checked the results: the MA rows reproduce Milestones 2 and 3 exactly (90,906 grants, 85,010 eligible, 69,358 matched), the grant key is unique, and every matched row has a 9-digit EIN. I reviewed the largest pass-through recipients and corrected two labels (CharityVest and Cohen Veterans Network), looked into the rows the fuzzy step skipped and confirmed they were government recipients and placeholders, and decided how to report the results (row rates as the headline, government recipients kept in the denominator, as in Milestone 2).
- Tool: Claude
