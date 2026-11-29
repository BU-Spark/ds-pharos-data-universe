import os
import re

import pandas as pd

PARQUET_DIR = '/content/task3'
OUTPUT_DIR = '/content/drive/MyDrive/ne_matching'
NE = ['CT', 'ME', 'MA', 'NH', 'RI', 'VT']
KEY = ['filer_ein', 'taxyear', 'line_number']

grants = pd.read_csv(f'{OUTPUT_DIR}/ne_grant_matches.csv', dtype=str, keep_default_na=False)
grants['amount'] = pd.to_numeric(grants['amount'], errors='coerce').fillna(0)
grants = grants[grants['filer_state'].isin(NE)]

detail_cols = KEY + ['rcp_name_full', 'rcp_name_norm', 'rcp_state_n', 'rcp_zip5', 'rcp_addr1',
                     'class_reason', 'name_maybe_truncated', 'ein_form']
detail = pd.read_parquet(f'{PARQUET_DIR}/pf_recipients_matched.parquet', columns=detail_cols)
for c in detail_cols:
    detail[c] = detail[c].fillna('').astype(str).str.strip()
df = grants.merge(detail, on=KEY, how='left')

fz = pd.read_csv(f'{OUTPUT_DIR}/fuzzy_matches_ne.csv', dtype=str, keep_default_na=False)
best = dict(zip(zip(fz['name_norm'], fz['state'], fz['zip5']), pd.to_numeric(fz['best_trgm_seen'], errors='coerce')))
df['best_similarity'] = [best.get(k) for k in zip(df['rcp_name_norm'], df['rcp_state_n'], df['rcp_zip5'])]

PO_BOX = re.compile(r'\bP\.?\s*O\.?\s*BOX\b|\bPOST OFFICE BOX\b', re.I)
RELIGIOUS = r'\b(CHURCH|PARISH|TEMPLE|SYNAGOGUE|CONGREGATION|MINISTR\w*|MOSQUE|DIOCESE|CHAPEL|SHUL|CHABAD)\b'
SCHOOL = r'\b(SCHOOL|ACADEMY|COLLEGE|UNIVERSITY|UNIV|HIGH SCHOOL|ELEMENTARY|PTA|PTO|SCHOLARSHIP\w*)\b'
CHAPTER = r'\b(CHAPTER|COUNCIL|POST|LODGE|TROOP|BRANCH|LOCAL|AUXILIARY|DISTRICT)\b'
SET_ASIDE_LABELS = {'individual': 'Individual (person, not an organization)',
                    'foreign': 'Foreign recipient (no U.S. EIN)',
                    'unspecified': 'Placeholder text ("SEE ATTACHED", "VARIOUS")',
                    'unidentifiable': 'No name and no EIN'}


def bucket(r):
    t = r['match_tier']
    if r['is_matched'] == 'True':
        return 'Matched'
    if t == 'SET_ASIDE':
        return SET_ASIDE_LABELS.get(r['recipient_class'], 'Set aside: other')
    if r['recipient_class'] == 'government' or t in ('NOT_FUZZY_GOVERNMENT', 'GOV_NAME_REVIEW'):
        return 'Government body (towns, public schools, police)'
    if t == 'AMBIGUOUS':
        return 'Ambiguous (two or more organizations fit equally well)'
    if t == 'NOT_FUZZY_ELIGIBLE':
        return 'Too little to match on (very short name or no state)'
    name = r['rcp_name_norm']
    if r['name_maybe_truncated'] == 'True':
        return 'Organization: name cut off by the filing software'
    if re.search(RELIGIOUS, name):
        return 'Organization: church or religious group (often not required to register with the IRS)'
    if re.search(CHAPTER, name):
        return 'Organization: local chapter or branch filed under a parent EIN'
    if re.search(SCHOOL, name):
        return 'Organization: school or scholarship fund'
    if PO_BOX.search(r['rcp_addr1'] or ''):
        return 'Organization: PO box address (ZIP may not match the IRS address)'
    if pd.notna(r['best_similarity']) and r['best_similarity'] >= 0.70:
        return 'Organization: near miss (close name found, below the 0.85 cutoff)'
    return 'Organization: no close name in IRS lists (small, new, closed or unregistered)'


df['bucket'] = df.apply(bucket, axis=1)
df['group'] = df['bucket'].map(lambda b: 'Matched' if b == 'Matched'
                               else 'Set aside (not in match rate)' if b in SET_ASIDE_LABELS.values()
                               else 'Eligible but unmatched')


def summarize(d):
    t = d.groupby(['group', 'bucket']).agg(rows=('amount', 'size'), dollars=('amount', 'sum')).reset_index()
    t['pct_of_all_rows'] = (100 * t['rows'] / len(d)).round(1)
    elig = d['group'] != 'Set aside (not in match rate)'
    t['pct_of_eligible_rows'] = (100 * t['rows'] / elig.sum()).round(1).where(t['group'] != 'Set aside (not in match rate)')
    t['pct_of_dollars'] = (100 * t['dollars'] / d['amount'].sum()).round(1)
    return t.sort_values(['group', 'rows'], ascending=[True, False])


overall = summarize(df)
by_state = (df[df['group'] == 'Eligible but unmatched']
            .groupby(['filer_state', 'bucket']).size().unstack(fill_value=0).T)
by_state['NE_TOTAL'] = by_state.sum(axis=1)
by_state = by_state.sort_values('NE_TOTAL', ascending=False)

orgs = df[(df['group'] == 'Eligible but unmatched') & (df['recipient_class'] != 'individual')]
top_names = (orgs.groupby('rcp_name_full')
             .agg(grants=('amount', 'size'), dollars=('amount', 'sum'), state=('rcp_state_n', 'first'),
                  reason=('bucket', 'first'))
             .sort_values('grants', ascending=False).head(25).reset_index())
examples = (orgs.sort_values('amount', ascending=False)
            .groupby('bucket').head(3)[['bucket', 'rcp_name_full', 'rcp_state_n', 'amount', 'best_similarity']]
            .sort_values('bucket'))

with pd.ExcelWriter(f'{OUTPUT_DIR}/ne_unmatched_writeup_tables.xlsx') as xw:
    overall.to_excel(xw, sheet_name='NE overall', index=False)
    summarize(df[df['filer_state'] == 'MA']).to_excel(xw, sheet_name='MA only', index=False)
    by_state.to_excel(xw, sheet_name='Unmatched by state')
    top_names.to_excel(xw, sheet_name='Top unmatched names', index=False)
    examples.to_excel(xw, sheet_name='Examples by reason', index=False)

pd.set_option('display.width', 220, 'display.max_columns', 20, 'display.max_colwidth', 70)
print(f'Grants made by New England foundations: {len(df):,} rows, ${df["amount"].sum():,.0f}\n')
print(overall.to_string(index=False))
print('\nMA only')
print(summarize(df[df['filer_state'] == 'MA']).to_string(index=False))
print('\nEligible but unmatched rows by reason and filer state')
print(by_state.to_string())
print('\nMost frequent unmatched organization names')
print(top_names.to_string(index=False))
print('\nLargest unmatched grants per reason (organizations only)')
print(examples.to_string(index=False))
print(f'\nSaved {OUTPUT_DIR}/ne_unmatched_writeup_tables.xlsx')
