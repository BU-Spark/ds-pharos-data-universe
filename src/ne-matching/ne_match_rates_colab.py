import io
import os
import subprocess
import sys

import pandas as pd
from google.colab import drive

PARQUET_DIR = '/content/task3'
OUTPUT_DIR = '/content/drive/MyDrive/ne_matching'
REPO = '/content/ds-pharos-data-universe'
NE = ['CT', 'ME', 'MA', 'NH', 'RI', 'VT']
NEEDED = ['pf_recipients_matched.parquet', 'pf_recipients_for_fuzzy.parquet', 'reference_name_index.parquet']
US = set('AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY '
         'NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY PR VI GU AS MP'.split())
MA_CHECK = {'rows': 90_906, 'eligible': 85_010, 'matched_before': 68_889, 'matched_after': 69_358}

drive.mount('/content/drive')
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'rapidfuzz'], check=True)
if not os.path.exists(REPO):
    subprocess.run(['git', 'clone', '-q', '--branch', 'milestone4',
                    'https://github.com/BU-Spark/ds-pharos-data-universe.git', REPO], check=True)

fz_py = f'{REPO}/src/fuzzy_matching/fuzzy_match.py'
src = open(fz_py).read()
if 'sample == "ne"' not in src:
    edits = [
        ('MIN_NAME_LEN = 5     # don\'t fuzzy-match very short names\n',
         'MIN_NAME_LEN = 5     # don\'t fuzzy-match very short names\nNE_STATES = ["CT", "ME", "MA", "NH", "RI", "VT"]\n'),
        ('    elif sample == "recipient_ma":\n        p = p[p["recipient_in_ma"]]\n    return p',
         '    elif sample == "recipient_ma":\n        p = p[p["recipient_in_ma"]]\n'
         '    elif sample == "ne":\n'
         '        filer = p["filer_state"].fillna("").astype(str).str.strip().str.upper()\n'
         '        p = p[filer.isin(NE_STATES) | p["rcp_state_n"].isin(NE_STATES)]\n    return p'),
        ('choices=["filer_ma", "recipient_ma", "all"])\n    ap.add_argument("--t-zip"',
         'choices=["filer_ma", "recipient_ma", "ne", "all"])\n    ap.add_argument("--t-zip"'),
    ]
    for old, new in edits:
        assert old in src, 'fuzzy_match.py has changed on GitHub'
        src = src.replace(old, new)
    open(fz_py, 'w').write(src)

os.makedirs(PARQUET_DIR, exist_ok=True)
if not all(os.path.exists(f'{PARQUET_DIR}/{n}') for n in NEEDED):
    from google.colab import auth
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaIoBaseDownload
    auth.authenticate_user()
    svc = build('drive', 'v3')
    for name in NEEDED:
        if os.path.exists(f'{PARQUET_DIR}/{name}'):
            continue
        res = svc.files().list(q=f"name = '{name}' and trashed = false",
                               fields='files(id, name, size, modifiedTime)', corpora='allDrives',
                               includeItemsFromAllDrives=True, supportsAllDrives=True).execute()
        files = sorted(res.get('files', []), key=lambda f: f['modifiedTime'], reverse=True)
        assert files, f'{name} not found on Drive'
        print(f"Downloading {name} ({int(files[0].get('size', 0)) / 1e6:,.0f} MB)")
        req = svc.files().get_media(fileId=files[0]['id'], supportsAllDrives=True)
        tmp = f'{PARQUET_DIR}/{name}.part'
        with io.FileIO(tmp, 'wb') as fh:
            dl, done = MediaIoBaseDownload(fh, req, chunksize=100 * 1024 * 1024), False
            while not done:
                _, done = dl.next_chunk()
        os.rename(tmp, f'{PARQUET_DIR}/{name}')

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.environ['PHAROS_DATA_DIR'], os.environ['PHAROS_OUTPUT_DIR'] = PARQUET_DIR, OUTPUT_DIR

fz_csv = f'{OUTPUT_DIR}/fuzzy_matches_ne.csv'
if not os.path.exists(fz_csv):
    p = subprocess.Popen([sys.executable, fz_py, '--sample', 'ne'],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in p.stdout:
        print(line, end='')
    assert p.wait() == 0, 'fuzzy_match.py failed'

sys.path[:0] = [f'{REPO}/src', f'{REPO}/src/fuzzy_matching']
from match_rate_table import KEY, LABELS, MATCHED_BEFORE, MATCHED_FUZZY, TASK3_MAP  # noqa: E402

LABELS = {**LABELS,
          'NOT_FUZZY_GOVERNMENT': 'No match: government recipient, not fuzzy matched by design',
          'NOT_FUZZY_ELIGIBLE': 'No match: placeholder, very short name or no state, not fuzzy matched'}
UNMATCHED = ['AMBIGUOUS', 'BELOW_THRESHOLD', 'NO_CANDIDATE', 'NOT_FUZZY_GOVERNMENT', 'NOT_FUZZY_ELIGIBLE',
             'GOV_NAME_REVIEW']

cols = KEY + ['amount', 'match_method', 'matched_ein', 'filer_state', 'recipient_class',
              'rcp_name_norm', 'rcp_state_n', 'rcp_zip5', 'matched_state']
g = pd.read_parquet(f'{PARQUET_DIR}/pf_recipients_matched.parquet', columns=cols)
for c in cols:
    if c != 'amount':
        g[c] = g[c].fillna('').astype(str).str.strip()
g['filer_state'] = g['filer_state'].str.upper()
g['amt'] = pd.to_numeric(g['amount'], errors='coerce').fillna(0)
reported = g['rcp_state_n'].where(g['rcp_state_n'].isin(US), '')
g['recipient_state'] = reported.where(reported != '', g['matched_state'].str.upper())
g = g[g['filer_state'].isin(NE) | g['recipient_state'].isin(NE)].reset_index(drop=True)

fz = pd.read_csv(fz_csv, dtype=str, keep_default_na=False)
if 'matched_ein' not in fz:
    fz['matched_ein'] = ''
fz['final'] = [f"MATCHED_{t.split('_')[0]}" if s == 'MATCHED' else s
               for s, t in zip(fz['match_status'], fz['match_tier'])]
lut = {k: (f, e) for k, f, e in zip(zip(fz['name_norm'], fz['state'], fz['zip5']), fz['final'], fz['matched_ein'])}

unknown = set(g['match_method']) - set(TASK3_MAP)
assert not unknown, f'unknown match_method values: {unknown}'
g['category'] = g['match_method'].map(TASK3_MAP)
g['recipient_ein'] = g['matched_ein']
to_fz = g['category'] == 'TO_FUZZY'
hits = [lut.get(k) for k in zip(g.loc[to_fz, 'rcp_name_norm'], g.loc[to_fz, 'rcp_state_n'], g.loc[to_fz, 'rcp_zip5'])]
skipped = ['NOT_FUZZY_GOVERNMENT' if cls == 'government' else 'NOT_FUZZY_ELIGIBLE'
           for cls in g.loc[to_fz, 'recipient_class']]
g.loc[to_fz, 'category'] = [h[0] if h else s for h, s in zip(hits, skipped)]
g.loc[to_fz, 'recipient_ein'] = [h[1] if h and h[0].startswith('MATCHED') else '' for h in hits]
g['is_matched'] = g['category'].isin(MATCHED_BEFORE + MATCHED_FUZZY)
g.loc[~g['is_matched'], 'recipient_ein'] = ''
g['match_method_final'] = g['match_method'].where(~g['category'].isin(MATCHED_FUZZY),
                                                  'fuzzy_' + g['category'].str[-2:].str.lower())


def pct(num, den):
    return round(100 * num / den, 1) if den else None


def rates(df, state):
    e = df[df['category'] != 'SET_ASIDE']
    after = MATCHED_BEFORE + MATCHED_FUZZY
    strict = [c for c in after if c != 'T3_FLAGGED']
    return {
        'state': state,
        'grant_rows': len(df),
        'grant_dollars': round(df['amt'].sum()),
        'eligible_rows': len(e),
        'matched_rows': int(e['category'].isin(after).sum()),
        'fuzzy_added_rows': int(e['category'].isin(MATCHED_FUZZY).sum()),
        'pct_rows_matched_before_fuzzy': pct(e['category'].isin(MATCHED_BEFORE).sum(), len(e)),
        'pct_rows_matched': pct(e['category'].isin(after).sum(), len(e)),
        'pct_rows_matched_strict': pct(e['category'].isin(strict).sum(), len(e)),
        'pct_dollars_matched': pct(e.loc[e['category'].isin(after), 'amt'].sum(), e['amt'].sum()),
    }


def rate_table(by):
    return pd.DataFrame([rates(g[g[by] == s], s) for s in NE] + [rates(g[g[by].isin(NE)], 'NE_TOTAL')])


by_filer = rate_table('filer_state')
by_recipient = rate_table('recipient_state')

ne_filers = g[g['filer_state'].isin(NE)]
unmatched = (ne_filers[ne_filers['category'].isin(UNMATCHED)]
             .groupby(['filer_state', 'category', 'recipient_class'])
             .agg(rows=('amt', 'size'), dollars=('amt', 'sum')).reset_index())
eligible = ne_filers[ne_filers['category'] != 'SET_ASIDE'].groupby('filer_state').size()
unmatched['pct_of_eligible_rows'] = (100 * unmatched['rows'] / unmatched['filer_state'].map(eligible)).round(2)
unmatched.insert(2, 'label', unmatched['category'].map(LABELS))
unmatched = unmatched.sort_values(['filer_state', 'rows'], ascending=[True, False])

export = (g[KEY + ['filer_state', 'recipient_state', 'recipient_ein', 'match_method_final', 'category',
                   'is_matched', 'recipient_class', 'amt']]
          .rename(columns={'match_method_final': 'match_method', 'category': 'match_tier', 'amt': 'amount'}))

dictionary = pd.DataFrame([
    ('filer_ein', 'text', 'EIN of the foundation that made the grant (990-PF filer). Keep as text', ''),
    ('taxyear', 'text', 'Tax year of the 990-PF filing', '2024; 2025'),
    ('line_number', 'text', 'Grant line in the filing. filer_ein + taxyear + line_number is the primary key', ''),
    ('filer_state', 'text', "Foundation's state from the 990-PF header", '2-letter state code'),
    ('recipient_state', 'text', "Recipient state on the grant; if missing, the matched organization's state",
     '2-letter state code'),
    ('recipient_ein', 'text', 'Final recipient EIN (Task 3, else fuzzy); blank if unmatched. Keep as text', ''),
    ('match_method', 'text', 'How the EIN was found: Task 3 method, or fuzzy_f1 / fuzzy_f2 / fuzzy_f3', ''),
    ('match_tier', 'text', 'Grouped result used for match rates',
     'T3_VERIFIED; T3_NAME; T3_FLAGGED; MATCHED_F1; MATCHED_F2; MATCHED_F3; AMBIGUOUS; BELOW_THRESHOLD; '
     'NO_CANDIDATE; NOT_FUZZY_GOVERNMENT; NOT_FUZZY_ELIGIBLE; GOV_NAME_REVIEW; SET_ASIDE'),
    ('is_matched', 'boolean', 'True if recipient_ein is filled', 'true; false'),
    ('recipient_class', 'text', 'Task 3 recipient class',
     'organization; government; individual; foreign; unspecified; unidentifiable'),
    ('amount', 'numeric', 'Grant amount paid, in dollars', '>= 0'),
], columns=['column', 'type', 'description', 'allowed_values'])
dictionary.insert(0, 'file', 'ne_grant_matches.csv')

by_filer.to_csv(f'{OUTPUT_DIR}/ne_match_rates_by_filer_state.csv', index=False)
by_recipient.to_csv(f'{OUTPUT_DIR}/ne_match_rates_by_recipient_state.csv', index=False)
unmatched.to_csv(f'{OUTPUT_DIR}/ne_unmatched_breakdown.csv', index=False)
export.to_csv(f'{OUTPUT_DIR}/ne_grant_matches.csv', index=False)
dictionary.to_csv(f'{OUTPUT_DIR}/ne_matching_new_columns.csv', index=False)

pd.set_option('display.width', 220, 'display.max_columns', 30)
print('\nGrants made by foundations in each state')
print(by_filer.to_string(index=False))
print('\nGrants received in each state')
print(by_recipient.to_string(index=False))
print('\nTop reasons still unmatched (filer state)')
print(unmatched.head(25).to_string(index=False))

ma = g[g['filer_state'] == 'MA']
ma_e = ma[ma['category'] != 'SET_ASIDE']
got = {'rows': len(ma), 'eligible': len(ma_e),
       'matched_before': int(ma_e['category'].isin(MATCHED_BEFORE).sum()),
       'matched_after': int(ma_e['is_matched'].sum())}
print('\nChecks')
print(f"  government rows not fuzzy matched (by design): {(g['category'] == 'NOT_FUZZY_GOVERNMENT').sum():,}")
print(f"  other rows not eligible for fuzzy matching: {(g['category'] == 'NOT_FUZZY_ELIGIBLE').sum():,}")
print(f"  grant key unique: {not export.duplicated(KEY).any()}")
for k, want in MA_CHECK.items():
    print(f"  MA filers {k}: {got[k]:,} vs Milestone 2/3 {want:,} -> {'OK' if got[k] == want else 'MISMATCH'}")
print(f'\nSaved 5 files to {OUTPUT_DIR}')
