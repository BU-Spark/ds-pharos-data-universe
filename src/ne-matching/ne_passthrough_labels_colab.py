import io
import os
import re

import pandas as pd

PARQUET_DIR = '/content/task3'
OUTPUT_DIR = '/content/drive/MyDrive/ne_matching'
NE = ['CT', 'ME', 'MA', 'NH', 'RI', 'VT']
OVERRIDES = {'812771871': 'daf_sponsor', '473950655': 'direct'}

if not os.path.exists(f'{PARQUET_DIR}/bmf_clean.parquet'):
    from google.colab import auth
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaIoBaseDownload
    auth.authenticate_user()
    svc = build('drive', 'v3')
    res = svc.files().list(q="name = 'bmf_clean.parquet' and trashed = false",
                           fields='files(id, modifiedTime)', corpora='allDrives',
                           includeItemsFromAllDrives=True, supportsAllDrives=True).execute()
    files = sorted(res.get('files', []), key=lambda f: f['modifiedTime'], reverse=True)
    assert files, 'bmf_clean.parquet not found on Drive'
    req = svc.files().get_media(fileId=files[0]['id'], supportsAllDrives=True)
    with io.FileIO(f'{PARQUET_DIR}/bmf_clean.parquet', 'wb') as fh:
        dl, done = MediaIoBaseDownload(fh, req, chunksize=100 * 1024 * 1024), False
        while not done:
            _, done = dl.next_chunk()

bmf = pd.read_parquet(f'{PARQUET_DIR}/bmf_clean.parquet', columns=['EIN', 'NAME', 'SORT_NAME', 'NTEE_CD'])
bmf = bmf.fillna('').astype(str)
bmf['EIN'] = bmf['EIN'].str.strip().str.zfill(9)
bmf = bmf.drop_duplicates('EIN').set_index('EIN')

grants = pd.read_csv(f'{OUTPUT_DIR}/ne_grant_matches.csv', dtype=str, keep_default_na=False)
grants['amount'] = pd.to_numeric(grants['amount'], errors='coerce').fillna(0)
names = pd.read_parquet(f'{PARQUET_DIR}/pf_recipients_matched.parquet',
                        columns=['filer_ein', 'taxyear', 'line_number', 'rcp_name_full'])
names = names.astype(str)
grants = grants.merge(names, on=['filer_ein', 'taxyear', 'line_number'], how='left')

grants['recipient_name_irs'] = grants['recipient_ein'].map(bmf['NAME']).fillna('')
grants['recipient_ntee'] = grants['recipient_ein'].map(bmf['NTEE_CD']).fillna('').str.upper().str.strip()
alias = grants['recipient_ein'].map(bmf['SORT_NAME']).fillna('')
name_text = (grants['recipient_name_irs'] + ' | ' + alias + ' | ' + grants['rcp_name_full'].fillna('')).str.upper()

DAF_SPONSOR = re.compile(
    r'FIDELITY (INVESTMENTS )?CHARITABLE|CHARITABLE GIFT FUND|SCHWAB CHARITABLE|VANGUARD CHARITABLE'
    r'|NATIONAL PHILANTHROPIC TRUST|AMERICAN ENDOWMENT FOUNDATION|RENAISSANCE CHARITABLE'
    r'|T ROWE PRICE (PROGRAM FOR )?CHARITABLE|GOLDMAN SACHS PHILANTHROPY FUND|MORGAN STANLEY GLOBAL IMPACT'
    r'|JEWISH COMMUNAL FUND|BNY MELLON CHARITABLE GIFT|DAFGIVING360|DONOR ADVISED|GIVING FUND\b'
    r'|AYCO CHARITABLE|RAYMOND JAMES CHARITABLE|U ?S CHARITABLE GIFT TRUST|NORTHERN TRUST CHARITABLE GIVING')
COMMUNITY_FDN = re.compile(r'COMMUNITY FOUNDATION|COMMUNITY TRUST|BOSTON FOUNDATION|FOUNDATION FOR PUBLIC GIVING'
                           r'|COMMUNITY FUND\b|CHARITABLE FOUNDATION OF GREATER')
FEDERATED = re.compile(r'UNITED WAY|JEWISH FEDERATION|COMBINED JEWISH PHILANTHROPIES|COMMUNITY CHEST'
                       r'|CATHOLIC CHARITIES APPEAL|UNITED JEWISH APPEAL|\bUJA\b')


def label(ein, ntee, text, matched):
    if matched != 'True':
        return 'unmatched'
    if DAF_SPONSOR.search(text):
        return 'daf_sponsor'
    if ntee.startswith('T31') or COMMUNITY_FDN.search(text):
        return 'community_foundation'
    if ntee.startswith('T70') or FEDERATED.search(text):
        return 'federated_giving'
    if ntee.startswith('T30'):
        return 'public_foundation'
    if ntee.startswith('T20') or ntee.startswith('T21') or ntee.startswith('T22'):
        return 'private_foundation'
    return 'direct'


grants['passthrough_type'] = [label(e, n, t, m) for e, n, t, m in
                              zip(grants['recipient_ein'], grants['recipient_ntee'], name_text, grants['is_matched'])]
fix = grants['recipient_ein'].isin(OVERRIDES) & (grants['is_matched'] == 'True')
grants.loc[fix, 'passthrough_type'] = grants.loc[fix, 'recipient_ein'].map(OVERRIDES)
grants['is_passthrough'] = ~grants['passthrough_type'].isin(['direct', 'unmatched'])

ORDER = ['direct', 'daf_sponsor', 'community_foundation', 'federated_giving', 'public_foundation',
         'private_foundation', 'unmatched']


def share_table(df):
    t = df.groupby('passthrough_type').agg(grants=('amount', 'size'), dollars=('amount', 'sum')).reindex(ORDER).fillna(0)
    m = t.drop(index='unmatched')
    t['pct_of_matched_grants'] = (100 * t['grants'] / m['grants'].sum()).round(1)
    t['pct_of_matched_dollars'] = (100 * t['dollars'] / m['dollars'].sum()).round(1)
    t.loc['unmatched', ['pct_of_matched_grants', 'pct_of_matched_dollars']] = None
    return t.reset_index()


ne_filers = grants[grants['filer_state'].isin(NE)]
ma_recipients = grants[grants['recipient_state'] == 'MA']
by_state = (ne_filers[ne_filers['is_matched'] == 'True']
            .groupby('filer_state')
            .apply(lambda d: pd.Series({
                'matched_dollars': d['amount'].sum(),
                'pct_dollars_to_daf_sponsors': round(100 * d.loc[d['passthrough_type'] == 'daf_sponsor', 'amount'].sum() / d['amount'].sum(), 1),
                'pct_dollars_to_all_passthrough': round(100 * d.loc[d['is_passthrough'], 'amount'].sum() / d['amount'].sum(), 1)}),
                   include_groups=False)
            .reset_index())

top = (grants[grants['is_passthrough']]
       .groupby(['passthrough_type', 'recipient_ein', 'recipient_name_irs'])
       .agg(grants=('amount', 'size'), dollars=('amount', 'sum')).reset_index()
       .sort_values('dollars', ascending=False).groupby('passthrough_type').head(8))

keep = ['filer_ein', 'taxyear', 'line_number', 'recipient_ein', 'recipient_ntee', 'passthrough_type', 'is_passthrough']
grants[keep].to_csv(f'{OUTPUT_DIR}/ne_grant_passthrough_labels.csv', index=False)
pd.DataFrame([
    ('ne_grant_passthrough_labels.csv', 'recipient_ntee', 'text', "Recipient's NTEE code from the IRS Business Master File; blank if not in the BMF", ''),
    ('ne_grant_passthrough_labels.csv', 'passthrough_type', 'text',
     'Whether the money passes through to other grantees (DAF sponsor, community foundation, federated giving such as United Way, '
     'public or private foundation) or goes to a direct recipient',
     'direct; daf_sponsor; community_foundation; federated_giving; public_foundation; private_foundation; unmatched'),
    ('ne_grant_passthrough_labels.csv', 'is_passthrough', 'boolean', 'True for every passthrough_type except direct and unmatched', 'true; false'),
], columns=['file', 'column', 'type', 'description', 'allowed_values']).to_csv(f'{OUTPUT_DIR}/ne_passthrough_new_columns.csv', index=False)

pd.set_option('display.width', 220, 'display.max_columns', 20, 'display.max_colwidth', 60)
print('Grants made by New England foundations, by recipient type')
print(share_table(ne_filers).to_string(index=False))
print('\nGrants received by MA recipients (View 2 scope), by recipient type')
print(share_table(ma_recipients).to_string(index=False))
print('\nShare of matched dollars passed through, by filer state')
print(by_state.to_string(index=False))
print('\nLargest pass-through recipients (check these look right)')
print(top.to_string(index=False))
print(f'\nSaved {OUTPUT_DIR}/ne_grant_passthrough_labels.csv and ne_passthrough_new_columns.csv')
