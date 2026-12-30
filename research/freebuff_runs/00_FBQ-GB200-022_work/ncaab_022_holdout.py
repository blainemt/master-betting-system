"""GB200-022 NCAAB F_submarkets: single frozen holdout scoring pass.

Reads frozen_rules.json (written before holdout rows are loaded) and applies the
frozen predicates once to is_holdout==1 CBB rows in the 0.80-0.95 band.
No rule is added, removed, or tuned here.
"""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd

from ncaab_022_defs import (OUT, load_u2, u1_hold_masks, u2_masks, BAND_LO, BAND_HI)

HOLDOUT_START = '2026-12-28'

frozen = json.load(open(OUT / 'frozen_rules.json'))
hold = load_u2(holdout=True)
disc = load_u2(holdout=False)

# holdout firewall assertions
assert (hold['is_holdout'] == 1).all()
assert hold['placed_date'].min() >= HOLDOUT_START
assert disc['placed_date'].max() < HOLDOUT_START

m_hold = u2_masks(hold)
m_u1_hold = u1_hold_masks(hold)


def wilson(hits, n, z=1.96):
    if n <= 0:
        return (np.nan, np.nan)
    p = hits / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def get_hold_mask(universe, key):
    if key is None:
        return None
    if universe == 'U1':
        m = m_u1_hold.get(key)
    elif universe == 'U2':
        m = m_hold.get(key)
    else:
        return None
    if m is None:
        return None
    return m.reset_index(drop=True).fillna(False).astype(bool).values


def stats(mask):
    if mask is None:
        return dict(n=None, hits=None, hit=np.nan, price=np.nan, edge=np.nan, wlo=np.nan, whi=np.nan)
    d = hold[mask]
    n = len(d)
    if n == 0:
        return dict(n=0, hits=0, hit=np.nan, price=np.nan, edge=np.nan, wlo=np.nan, whi=np.nan)
    hits = int(d['hit'].sum())
    hit = hits / n
    price = float(d['price'].mean())
    wlo, whi = wilson(hits, n)
    return dict(n=n, hits=hits, hit=hit, price=price, edge=hit - price, wlo=wlo, whi=whi)


disc_led = pd.read_csv(OUT / 'gb200_022_discovery_ledger.csv')
disc_by_id = disc_led.set_index('variant_id')

hold_rows = {}
for f in frozen['filters']:
    vid = f['variant_id']
    uni = f['universe']
    hk = f.get('hold_key')
    hk = None if hk in ('', None, 'None') else hk
    mask = get_hold_mask(uni, hk)
    hold_rows[vid] = stats(mask)

for c in frozen['contrasts']:
    vid = c['variant_id']
    uni = c['universe']
    hks = c.get('hold_keys')
    if not hks or uni == 'FS':
        hold_rows[vid] = dict(n=None, hits=None, hit=np.nan, price=np.nan, edge=np.nan, wlo=np.nan, whi=np.nan)
        continue
    ka, kb = hks.split('|')
    ma = get_hold_mask(uni, ka)
    mb = get_hold_mask(uni, kb)
    if ma is None or mb is None:
        hold_rows[vid] = dict(n=None, hits=None, hit=np.nan, price=np.nan, edge=np.nan, wlo=np.nan, whi=np.nan)
    else:
        da, db = hold[ma], hold[mb]
        ea = da['hit'].mean() - da['price'].mean() if len(da) else np.nan
        eb = db['hit'].mean() - db['price'].mean() if len(db) else np.nan
        hold_rows[vid] = dict(n=len(da) + len(db), hits=None, hit=np.nan, price=np.nan,
                              edge=ea - eb if np.isfinite(ea) and np.isfinite(eb) else np.nan,
                              wlo=np.nan, whi=np.nan)

for col in ['holdout_n', 'holdout_hits', 'holdout_hit', 'holdout_price', 'holdout_edge',
            'holdout_wilson_lo', 'holdout_wilson_hi']:
    disc_led[col] = np.nan

for i, row in disc_led.iterrows():
    h = hold_rows.get(row['variant_id'])
    if h is None:
        continue
    if row['universe'] == 'FS':
        # supporting historical only; never scored on 2026-12-28+ holdout
        continue
    disc_led.at[i, 'holdout_n'] = h['n']
    disc_led.at[i, 'holdout_hits'] = h['hits']
    disc_led.at[i, 'holdout_hit'] = h['hit']
    disc_led.at[i, 'holdout_price'] = h['price']
    disc_led.at[i, 'holdout_edge'] = h['edge']
    disc_led.at[i, 'holdout_wilson_lo'] = h['wlo']
    disc_led.at[i, 'holdout_wilson_hi'] = h['whi']


def verdict(row):
    if row['row_type'] != 'filter':
        return 'N/A (contrast)'
    if row['disc_n'] < 20:
        return 'INCONCLUSIVE'
    disc_ok = bool(row['bh_q10_pass']) and bool(row['fold_stable'])
    if not disc_ok:
        return 'NOT CONFIRMED'
    if row['universe'] == 'FS':
        return 'INCONCLUSIVE'  # historical synthetic-ask support only; no real-ask holdout
    hn = row['holdout_n']
    he = row['holdout_edge']
    if pd.isna(hn) or hn < 20 or not np.isfinite(he):
        return 'INCONCLUSIVE'
    same = (row['disc_edge'] < 0) == (he < 0)
    if same and abs(he) > 1e-12:
        return 'CONFIRMED'
    return 'NOT CONFIRMED'


disc_led['verdict'] = disc_led.apply(verdict, axis=1)
disc_led.to_csv(OUT / 'gb200_022_final_ledger.csv', index=False)

filters = disc_led[disc_led.row_type == 'filter']
summary = dict(
    holdout_universe=dict(
        n=int(len(hold)), dates=int(hold['date'].nunique()), games=int(hold['cluster_game'].nunique()),
        hit=float(hold['hit'].mean()), price=float(hold['price'].mean()),
        edge=float(hold['hit'].mean() - hold['price'].mean()),
    ),
    variant_count_total=int(len(disc_led)),
    filter_count=int((disc_led.row_type == 'filter').sum()),
    contrast_count=int((disc_led.row_type == 'contrast').sum()),
    verdict_counts=filters['verdict'].value_counts().to_dict(),
    bh_q10_pass_filters=int(filters['bh_q10_pass'].sum()),
    bonferroni_05_pass_filters=int(filters['bonferroni_05_pass'].sum()),
    confirmed=list(filters.loc[filters.verdict == 'CONFIRMED', 'variant_id']),
    inconclusive=list(filters.loc[filters.verdict == 'INCONCLUSIVE', 'variant_id']),
    not_confirmed_n=int((filters.verdict == 'NOT CONFIRMED').sum()),
    frozen_candidates_holdout_results=[
        dict(variant_id=r['variant_id'], universe=r['universe'], rule=r['rule'],
             disc_n=int(r['disc_n']), disc_edge=float(r['disc_edge']),
             holdout_n=None if pd.isna(r['holdout_n']) else int(r['holdout_n']),
             holdout_edge=None if pd.isna(r['holdout_edge']) else float(r['holdout_edge']),
             verdict=r['verdict'])
        for _, r in filters[filters.disc_verdict == 'FROZEN_AWAIT_HOLDOUT'].iterrows()
    ],
)
with open(OUT / 'gb200_022_final_summary.json', 'w') as fh:
    json.dump(summary, fh, indent=1)

pd.set_option('display.width', 240)
print(json.dumps(summary, indent=1))
cols = ['variant_id', 'row_type', 'universe', 'rule', 'disc_n', 'disc_hit', 'disc_price',
        'disc_edge', 'fold_stability', 'bh_q10_pass', 'holdout_n', 'holdout_hit',
        'holdout_price', 'holdout_edge', 'verdict']
print(disc_led[cols].round(4).to_string(index=False))
