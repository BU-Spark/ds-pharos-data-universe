import io
import os

import numpy as np
import pandas as pd
import requests
from google.colab import drive

PARQUET_DIR = '/content/task3'
MATCH_DIR = '/content/drive/MyDrive/ne_matching'
VIEW1_DIR = '/content/view1'
SAVE_DIR = '/content/drive/MyDrive/view2_where_money_lands'
NEED_VAR = 'poverty_rate_pct'
SPLIT = 1 / 4
LOW_POP = 500
KEY = ['filer_ein', 'taxyear', 'line_number']
REL_URL = 'https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_tract20_natl.txt'
NEED_GROUPS = ['High need', 'Middle', 'Low need', 'Low population (excluded)']
INCOME_GROUPS = ['Lowest income quarter', 'Second quarter', 'Third quarter', 'Highest income quarter',
                 'Low population (excluded)']

drive.mount('/content/drive')
os.makedirs(VIEW1_DIR, exist_ok=True)
os.makedirs(PARQUET_DIR, exist_ok=True)
os.makedirs(SAVE_DIR, exist_ok=True)
DRIVE_IDS = {
    'tracts_by_type.csv': '1SPkkQZ1rZLUVpZAyJAorWKkoPjCCpNSh',
    'towns_by_type.csv': '1JgX5eEMteL7ABlBNiN8oX-ejg8DD5a82',
    'org_tract_town.csv': '159XGqNw7Pnl558bHQT1C9QNPvMaGFU1p',
    'ne_recipient_placement.csv': '1X0tLvEMeF_rvdy5bTAG6hw27YE3vzADP',
    'pf_recipients_matched.parquet': '1mzmuVPTnqXi2N9Kzh121H1r1oH4zmfnj',
}
_svc = None


def drive_download(name, dest):
    global _svc
    if os.path.exists(dest):
        return
    from googleapiclient.http import MediaIoBaseDownload
    if _svc is None:
        from google.colab import auth
        from googleapiclient.discovery import build
        auth.authenticate_user()
        _svc = build('drive', 'v3')
    print(f'Downloading {name}')
    req = _svc.files().get_media(fileId=DRIVE_IDS[name], supportsAllDrives=True)
    with io.FileIO(dest, 'wb') as fh:
        dl, done = MediaIoBaseDownload(fh, req, chunksize=100 * 1024 * 1024), False
        while not done:
            _, done = dl.next_chunk()


for name in ['tracts_by_type.csv', 'towns_by_type.csv', 'org_tract_town.csv', 'ne_recipient_placement.csv']:
    drive_download(name, f'{VIEW1_DIR}/{name}')
drive_download('pf_recipients_matched.parquet', f'{PARQUET_DIR}/pf_recipients_matched.parquet')
for name in ['ne_grant_matches.csv', 'ne_grant_passthrough_labels.csv']:
    assert os.path.exists(f'{MATCH_DIR}/{name}'), f'{name} not found in {MATCH_DIR}'

tracts = pd.read_csv(f'{VIEW1_DIR}/tracts_by_type.csv', dtype={'geoid': str, 'county_fips': str})
towns = pd.read_csv(f'{VIEW1_DIR}/towns_by_type.csv', dtype={'town_geoid': str})
org = pd.read_csv(f'{VIEW1_DIR}/org_tract_town.csv', dtype=str)
org['ein'] = org['ein'].str.strip().str.zfill(9)
org = org.dropna(subset=['final_tract_geoid']).drop_duplicates('ein')

grants = pd.read_csv(f'{MATCH_DIR}/ne_grant_matches.csv', dtype=str, keep_default_na=False)
grants['amount'] = pd.to_numeric(grants['amount'], errors='coerce').fillna(0)
labels = pd.read_csv(f'{MATCH_DIR}/ne_grant_passthrough_labels.csv', dtype=str, keep_default_na=False)
grants = grants.merge(labels[KEY + ['passthrough_type', 'is_passthrough']], on=KEY, how='left')
zips = pd.read_parquet(f'{PARQUET_DIR}/pf_recipients_matched.parquet', columns=KEY + ['rcp_zip5']).astype(str)
grants = grants.merge(zips, on=KEY, how='left')

rp = pd.read_csv(f'{VIEW1_DIR}/ne_recipient_placement.csv', dtype=str, keep_default_na=False)
rp['recipient_ein'] = rp['recipient_ein'].str.strip().str.zfill(9)
rp = rp.drop_duplicates('recipient_ein')[['recipient_ein', 'state', 'final_tract_geoid', 'placement_method',
                                          'placement_precision']].rename(columns={'state': 'registered_state'})

g = grants[grants['match_tier'] != 'SET_ASIDE'].merge(rp, on='recipient_ein', how='left')
g.loc[g['recipient_ein'] == '', ['registered_state', 'final_tract_geoid', 'placement_method', 'placement_precision']] = np.nan
matched = g['is_matched'] == 'True'
g = g[(matched & (g['registered_state'] == 'MA')) | (~matched & (g['recipient_state'] == 'MA'))].copy()
g = g[g['taxyear'] == g.groupby('filer_ein')['taxyear'].transform('max')]

r = requests.get(REL_URL, timeout=300)
r.raise_for_status()
rel = pd.read_csv(io.StringIO(r.content.decode('utf-8-sig')), sep='|', dtype=str,
                  usecols=['GEOID_ZCTA5_20', 'GEOID_TRACT_20', 'AREALAND_PART']).dropna()
rel = rel[rel['GEOID_TRACT_20'].str.startswith('25')]
rel['AREALAND_PART'] = pd.to_numeric(rel['AREALAND_PART'], errors='coerce').fillna(0)
zip_tract = (rel.sort_values('AREALAND_PART', ascending=False)
             .drop_duplicates('GEOID_ZCTA5_20').set_index('GEOID_ZCTA5_20')['GEOID_TRACT_20'])

unm = ~g['is_matched'].eq('True')
g.loc[unm, 'final_tract_geoid'] = g.loc[unm, 'rcp_zip5'].fillna('').map(zip_tract)
g.loc[unm, 'placement_method'] = np.where(g.loc[unm, 'final_tract_geoid'].notna(), 'grant_zip_fallback', 'unplaced')
g['final_tract_geoid'] = g['final_tract_geoid'].replace('', np.nan)
g.loc[~g['final_tract_geoid'].isin(tracts['geoid']), 'final_tract_geoid'] = np.nan
g.loc[g['final_tract_geoid'].isna(), 'placement_method'] = 'unplaced'
g['placement_precision'] = np.select(
    [g['placement_method'].isin(['tract_direct', 'tract_retry']), g['placement_method'] == 'unplaced'],
    ['tract', 'none'], 'zip_approx')

ein_town = org.dropna(subset=['town_geoid']).set_index('ein')['town_geoid']
tract_town = (org.dropna(subset=['town_geoid']).groupby('final_tract_geoid')['town_geoid']
              .agg(lambda s: s.value_counts().index[0]))
try:
    import geopandas as gpd
    shapes = {}
    for layer in ['tract', 'cousub']:
        for yr in [2024, 2023]:
            resp = requests.get(f'https://www2.census.gov/geo/tiger/GENZ{yr}/shp/cb_{yr}_25_{layer}_500k.zip', timeout=300)
            if resp.ok:
                open(f'/content/ma_{layer}.zip', 'wb').write(resp.content)
                shapes[layer] = gpd.read_file(f'/content/ma_{layer}.zip').to_crs(26986)
                break
    pts = shapes['tract'][['GEOID', 'geometry']].copy()
    pts['geometry'] = pts.representative_point()
    hit = gpd.sjoin(pts, shapes['cousub'][['GEOID', 'geometry']].rename(columns={'GEOID': 'town_geoid'}),
                    how='left', predicate='within')
    tract_town = hit.dropna(subset=['town_geoid']).drop_duplicates('GEOID').set_index('GEOID')['town_geoid']
    print(f'Tract-to-town lookup from Census boundaries: {len(tract_town):,} tracts')
except Exception as e:
    print(f'Census boundary lookup failed ({e}); using the main town of organizations in each tract')
g['town_geoid'] = g['final_tract_geoid'].map(tract_town)
g['town_geoid'] = g['town_geoid'].where(g['town_geoid'].notna(), g['recipient_ein'].map(ein_town))
g.loc[g['final_tract_geoid'].isna(), 'town_geoid'] = np.nan

g['passthrough_amt'] = g['amount'].where(g['is_passthrough'] == 'True', 0)
g['zip_amt'] = g['amount'].where(g['placement_precision'] == 'zip_approx', 0)
g['matched_amt'] = g['amount'].where(g['is_matched'] == 'True', 0)


def groups(values, ok, labels_hi_to_lo):
    q_lo, q_hi = values[ok].quantile(SPLIT), values[ok].quantile(1 - SPLIT)
    return np.select([~ok, values >= q_hi, values <= q_lo], [labels_hi_to_lo[-1], labels_hi_to_lo[0], labels_hi_to_lo[2]],
                     labels_hi_to_lo[1]), q_lo, q_hi


def income_groups(values, ok):
    q = values[ok].quantile([.25, .5, .75]).values
    return np.select([~ok, values <= q[0], values <= q[1], values <= q[2], values > q[2]],
                     INCOME_GROUPS[::-1][:1] + INCOME_GROUPS[:4], INCOME_GROUPS[4])


def build(base, key, unit_col):
    d = g.dropna(subset=[unit_col])
    s = d.groupby(unit_col).agg(
        n_grants=('amount', 'size'),
        n_recipients=('recipient_ein', lambda x: x[x != ''].nunique()),
        grant_dollars=('amount', 'sum'),
        passthrough_dollars=('passthrough_amt', 'sum'),
        dollars_placed_by_zip=('zip_amt', 'sum'),
        dollars_unmatched_recipient=('amount', 'sum'))
    s['dollars_unmatched_recipient'] = s['grant_dollars'] - d.groupby(unit_col)['matched_amt'].sum()
    out = base.merge(s, left_on=key, right_index=True, how='left')
    cnt = ['n_grants', 'n_recipients', 'grant_dollars', 'passthrough_dollars', 'dollars_placed_by_zip',
           'dollars_unmatched_recipient']
    out[cnt] = out[cnt].fillna(0)
    out['grant_dollars_excl_passthrough'] = out['grant_dollars'] - out['passthrough_dollars']
    pop = out['population'].where(out['population'] > 0)
    out['grant_dollars_per_1k'] = (1000 * out['grant_dollars'] / pop).round(0)
    out['grant_dollars_per_1k_excl_passthrough'] = (1000 * out['grant_dollars_excl_passthrough'] / pop).round(0)
    out['grant_dollars_per_resident'] = (out['grant_dollars'] / pop).round(2)
    out['grant_dollars_per_resident_excl_passthrough'] = (out['grant_dollars_excl_passthrough'] / pop).round(2)
    ok = out['population'].fillna(0) >= LOW_POP
    out['need_group'], q_lo, q_hi = groups(out[NEED_VAR], ok, NEED_GROUPS)
    out['income_group'] = income_groups(out['median_household_income'], ok & out['median_household_income'].notna())
    out['low_population_flag'] = ~ok
    print(f'{unit_col}: high need = poverty {q_hi:.1f}%+, low need = {q_lo:.1f}% or less')
    return out


t = build(tracts, 'geoid', 'final_tract_geoid')
w = build(towns, 'town_geoid', 'town_geoid')

COLS = ['population', NEED_VAR, 'median_household_income', 'need_group', 'income_group', 'low_population_flag',
        'college_area_flag', 'n_grants', 'n_recipients', 'grant_dollars', 'grant_dollars_per_resident',
        'grant_dollars_per_1k', 'grant_dollars_excl_passthrough', 'grant_dollars_per_resident_excl_passthrough',
        'grant_dollars_per_1k_excl_passthrough', 'passthrough_dollars',
        'dollars_placed_by_zip', 'dollars_unmatched_recipient']
view2_tracts = t.rename(columns={'geoid': 'final_tract_geoid'})[['final_tract_geoid', 'tract_name'] + COLS]
view2_towns = w[['town_geoid', 'town'] + COLS]


def summary(df, by, order):
    rows = []
    for grp in order:
        d = df[df[by] == grp]
        if d.empty:
            continue
        rows.append({by: grp, 'areas': len(d), 'residents': int(d['population'].sum()),
                     'pct_areas_with_any_grant': round(100 * (d['n_grants'] > 0).mean(), 1),
                     'median_dollars_per_resident': d['grant_dollars_per_resident'].median(),
                     'median_dollars_per_resident_excl_passthrough': d['grant_dollars_per_resident_excl_passthrough'].median(),
                     'pooled_dollars_per_resident': round(d['grant_dollars'].sum() / max(d['population'].sum(), 1), 2),
                     'pooled_dollars_per_resident_excl_passthrough':
                         round(d['grant_dollars_excl_passthrough'].sum() / max(d['population'].sum(), 1), 2),
                     'share_of_placed_dollars_pct': round(100 * d['grant_dollars'].sum() / df['grant_dollars'].sum(), 1)})
    return pd.DataFrame(rows)


summaries = {
    'tracts_by_need': summary(view2_tracts, 'need_group', NEED_GROUPS),
    'tracts_by_income': summary(view2_tracts, 'income_group', INCOME_GROUPS),
    'towns_by_need': summary(view2_towns, 'need_group', NEED_GROUPS),
    'towns_by_income': summary(view2_towns, 'income_group', INCOME_GROUPS),
}
placement = g.groupby(['placement_precision', 'placement_method']).agg(grants=('amount', 'size'), dollars=('amount', 'sum'))
placement['pct_dollars'] = (100 * placement['dollars'] / placement['dollars'].sum()).round(1)
top_tracts = view2_tracts.nlargest(10, 'grant_dollars')[['final_tract_geoid', 'tract_name', 'population', 'n_grants',
                                                         'grant_dollars', 'passthrough_dollars']]
top_tracts['share_of_placed_dollars_pct'] = (100 * top_tracts['grant_dollars'] / view2_tracts['grant_dollars'].sum()).round(1)
top_towns = view2_towns.nlargest(10, 'grant_dollars')[['town', 'population', 'n_grants', 'grant_dollars',
                                                       'grant_dollars_per_resident', 'need_group']]

view2_tracts.to_csv(f'{SAVE_DIR}/view2_tracts.csv', index=False)
view2_towns.to_csv(f'{SAVE_DIR}/view2_towns.csv', index=False)
with pd.ExcelWriter(f'{SAVE_DIR}/view2_summary.xlsx') as xw:
    for name, df in summaries.items():
        df.to_excel(xw, sheet_name=name, index=False)
    placement.reset_index().to_excel(xw, sheet_name='placement', index=False)
    top_tracts.to_excel(xw, sheet_name='top_tracts', index=False)
    top_towns.to_excel(xw, sheet_name='top_towns', index=False)

DICT = [
    ('final_tract_geoid', 'text', '11-digit census tract GEOID (state + county + tract). Primary key; keep as text', ''),
    ('town_geoid', 'text', '10-digit county subdivision (city or town) GEOID. Primary key; keep as text', ''),
    ('need_group', 'text', 'Poverty-rate group among areas with 500+ residents: top quarter, bottom quarter, the rest',
     '; '.join(NEED_GROUPS)),
    ('income_group', 'text', 'Median household income quarter among areas with 500+ residents', '; '.join(INCOME_GROUPS)),
    ('n_grants', 'integer', 'Foundation grants (990-PF) received by recipients placed in this area, latest tax year per foundation', '>= 0'),
    ('n_recipients', 'integer', 'Distinct matched recipient EINs placed in this area', '>= 0'),
    ('grant_dollars', 'numeric', 'Foundation grant dollars received in this area, latest tax year per foundation', '>= 0'),
    ('grant_dollars_per_resident', 'numeric', 'Foundation grant dollars received per resident', '>= 0'),
    ('grant_dollars_per_1k', 'numeric', 'Foundation grant dollars received per 1,000 residents', '>= 0'),
    ('grant_dollars_excl_passthrough', 'numeric', 'grant_dollars minus dollars to DAF sponsors, community foundations, federated giving and other foundations', '>= 0'),
    ('grant_dollars_per_resident_excl_passthrough', 'numeric', 'grant_dollars_excl_passthrough per resident (View 2 toggle)', '>= 0'),
    ('grant_dollars_per_1k_excl_passthrough', 'numeric', 'grant_dollars_excl_passthrough per 1,000 residents (View 2 toggle)', '>= 0'),
    ('passthrough_dollars', 'numeric', 'Dollars to pass-through recipients (see ne_grant_passthrough_labels.csv)', '>= 0'),
    ('dollars_placed_by_zip', 'numeric', 'Dollars placed only approximately by ZIP code (recipient placement zip_fallback_cluster / zip_fallback_area, or the grant ZIP for unmatched recipients)', '>= 0'),
    ('dollars_unmatched_recipient', 'numeric', 'Dollars to recipients with no matched EIN, placed by the ZIP on the grant', '>= 0'),
]
pd.DataFrame([(f, c, t_, d, v) for f in ['view2_tracts.csv', 'view2_towns.csv'] for c, t_, d, v in DICT
              if not (f == 'view2_tracts.csv' and c == 'town_geoid') and not (f == 'view2_towns.csv' and c == 'final_tract_geoid')],
             columns=['file', 'column', 'type', 'description', 'allowed_values']
             ).to_csv(f'{SAVE_DIR}/view2_new_columns.csv', index=False)

pd.set_option('display.width', 220, 'display.max_columns', 20)
print(f"\nGrants to MA recipients (latest tax year per foundation, set-aside excluded): {len(g):,} grants, ${g['amount'].sum():,.0f}")
print(placement.to_string())
for name, df in summaries.items():
    print(f'\n{name}')
    print(df.to_string(index=False))
print('\nTop 10 tracts by dollars received')
print(top_tracts.to_string(index=False))
print('\nTop 10 towns by dollars received')
print(top_towns.to_string(index=False))
print('\nChecks')
print(f"  tracts: {len(view2_tracts):,} (View 1 has {len(tracts):,}); towns: {len(view2_towns):,} (View 1 has {len(towns):,})")
print(f"  placed grants with no town: {int((g['final_tract_geoid'].notna() & g['town_geoid'].isna()).sum()):,} (should be 0 or close)")
print(f"  tract total ${view2_tracts['grant_dollars'].sum():,.0f} vs town total ${view2_towns['grant_dollars'].sum():,.0f} "
      f"-> {'MATCH' if abs(view2_tracts['grant_dollars'].sum() - view2_towns['grant_dollars'].sum()) < 1 else 'DIFFERENT'}")
print(f"  matched grants placed with Yunho's file: {int((g['is_matched'] == 'True').sum()):,} of {len(g):,}")
print(f"  placed dollars add up: {abs(view2_tracts['grant_dollars'].sum() - g.loc[g['placement_method'] != 'unplaced', 'amount'].sum()) < 1}")
print(f"  tract key unique: {not view2_tracts['final_tract_geoid'].duplicated().any()}; "
      f"town key unique: {not view2_towns['town_geoid'].duplicated().any()}")
print(f'\nSaved view2_tracts.csv, view2_towns.csv, view2_summary.xlsx and view2_new_columns.csv to {SAVE_DIR}')
