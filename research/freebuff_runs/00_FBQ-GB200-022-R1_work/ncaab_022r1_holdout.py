"""GB200-022-R1 NCAAB F_submarkets refill pass 1: single frozen holdout scoring pass.

Verifies frozen_rules.json SHA-256 before loading is_holdout==1 rows. Applies the
frozen predicates once to is_holdout==1 CBB rows in the 0.80-0.95 band. No rule is
added, removed, or tuned here. Also computes pre-specified matched holdout contrasts.
"""
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import pandas as pd

from ncaab_022r1_defs import (OUT, INP, load_u2, u2_masks)

HOLDOUT_START = '2026-12-28'
RNG = np.random.default_rng(20261230)
B = 2000


def wilson(hits, n, z=1.96):
    if n <= 0:
        return (np.nan, np.nan)
    p = hits / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


# verify frozen manifest hash
sha_expected = (OUT / 'frozen_rules.sha256').read_text().strip()
sha_actual = hashlib.sha256((OUT / 'frozen_rules.json').read_bytes()).hexdigest()
assert sha_expected == sha_actual, 'frozen manifest hash mismatch'

frozen = json.load(open(OUT / 'frozen_rules.json'))
disc = pd.read_csv(OUT / 'discovery_filters_ledger.csv')
dcon = pd.read_csv(OUT / 'discovery_contrasts_ledger.csv')

full = pd.read_parquet(INP / 'real_distinct_legs.parquet')
hold = load_u2(holdout=True, full=full)
assert (hold['is_holdout'] == 1).all()
assert hold['date_s'].min() >= HOLDOUT_START
hm = u2_masks(hold)
hold_idx = hold.reset_index(drop=True)


def hold_stats(mask):
    if mask is None:
        return dict(hold_n=None, hold_hits=None, hold_hit=np.nan, hold_price=np.nan,
                    hold_edge=np.nan, hold_wilson_lo=np.nan, hold_wilson_hi=np.nan)
    d = hold_idx[mask]
    n = int(len(d))
    if n == 0:
        return dict(hold_n=0, hold_hits=0, hold_hit=np.nan, hold_price=np.nan,
                    hold_edge=np.nan, hold_wilson_lo=np.nan, hold_wilson_hi=np.nan)
    hits = int(d['hit'].sum())
    hit = hits / n
    price = float(d['ask'].mean())
    wlo, whi = wilson(hits, n)
    return dict(hold_n=n, hold_hits=hits, hold_hit=hit, hold_price=price,
                hold_edge=hit - price, hold_wilson_lo=wlo, hold_wilson_hi=whi)


out_rows = []
for _, row in disc.iterrows():
    hk = row.get('hold_key')
    hk = None if (pd.isna(hk) or str(hk) in ('', 'None', 'nan')) else str(hk)
    if hk is not None and hk in hm:
        hs = hold_stats(hm[hk])
        mapped = True
    else:
        hs = hold_stats(None)
        mapped = False
    rec = row.to_dict()
    rec.update(hs)
    rec['hold_mapped'] = mapped
    disc_n = int(row['disc_n'])
    disc_edge = float(row['disc_edge']) if pd.notna(row['disc_edge']) else np.nan
    qualified = bool(row['disc_qualified']) if pd.notna(row['disc_qualified']) else False
    if disc_n < 20:
        verdict = 'INCONCLUSIVE'
    elif not qualified:
        verdict = 'NOT CONFIRMED'
    elif (not mapped) or hs['hold_n'] is None or hs['hold_n'] < 20 or not np.isfinite(hs['hold_edge']):
        verdict = 'INCONCLUSIVE'
    else:
        same = ((disc_edge > 0 and hs['hold_edge'] > 0) or
                (disc_edge < 0 and hs['hold_edge'] < 0))
        verdict = 'CONFIRMED' if same else 'NOT CONFIRMED'
    rec['verdict'] = verdict
    out_rows.append(rec)

final = pd.DataFrame(out_rows)

# ---------------- pre-specified holdout contrasts (descriptive) ----------------
vals_hold = hold_idx['hit'].values.astype(float) - hold_idx['ask'].values.astype(float)
hdf = pd.DataFrame({
    'game': hold_idx['cluster_game'].values,
    'date': hold_idx['cluster_date'].values,
    'v': vals_hold,
    'spread': hold_idx['spread_any'].values,
    'total': hold_idx['mtype2_l'].eq('total').values,
    'no': hold_idx['side_l'].eq('no').values,
    'yes': hold_idx['side_l'].eq('yes').values,
})


def hold_matched(a_mask, b_mask):
    d = hdf.copy()
    d['a'] = np.where(a_mask, d['v'], np.nan)
    d['b'] = np.where(b_mask, d['v'], np.nan)
    g = d.groupby('game').agg(a=('a', 'mean'), b=('b', 'mean')).dropna()
    if len(g) == 0:
        return dict(n_games=0, diff=np.nan, p_game=np.nan)
    diff = (g['a'] - g['b']).values
    Gm = len(diff)
    idx = RNG.integers(0, Gm, size=(B, Gm))
    bs = diff[idx].mean(axis=1)
    p = min(1.0, 2 * min(((bs <= 0).sum() + 1) / (B + 1), ((bs >= 0).sum() + 1) / (B + 1)))
    return dict(n_games=int(Gm), diff=float(diff.mean()), p_game=float(p),
                a_mean=float(g['a'].mean()), b_mean=float(g['b'].mean()))


hold_contrasts = {
    'CB3_hold_spread_minus_total': hold_matched(hdf['spread'].values, hdf['total'].values),
    'CB2_hold_sideNO_minus_YES_all': hold_matched(hdf['no'].values, hdf['yes'].values),
    'CB2_hold_sideNO_minus_YES_spread': hold_matched(
        (hdf['no'] & hdf['spread']).values, (hdf['yes'] & hdf['spread']).values),
}
with open(OUT / 'holdout_contrasts.json', 'w') as fh:
    json.dump(hold_contrasts, fh, indent=1)

# ---------------- final ledger incl. contrasts ----------------
con_rows = []
for _, row in dcon.iterrows():
    rec = row.to_dict()
    rec.update(dict(hold_n=None, hold_hits=None, hold_hit=np.nan, hold_price=np.nan,
                    hold_edge=np.nan, hold_wilson_lo=np.nan, hold_wilson_hi=np.nan,
                    hold_mapped=False, verdict='N/A (contrast)'))
    con_rows.append(rec)
con_final = pd.DataFrame(con_rows)
final_all = pd.concat([final, con_final], ignore_index=True, sort=False)
final_all.to_csv(OUT / 'final_ledger.csv', index=False)

verdict_counts = final['verdict'].value_counts().to_dict()
confirmed = final[final['verdict'] == 'CONFIRMED'][
    ['variant_id', 'universe', 'rule', 'disc_n', 'disc_hit', 'disc_price', 'disc_edge',
     'fold_stable', 'hold_n', 'hold_hit', 'hold_price', 'hold_edge']].to_dict('records')
inconclusive = final[final['verdict'] == 'INCONCLUSIVE']['variant_id'].tolist()
qualified = final[final['disc_qualified'].astype(bool)]
hold_scorable = final[final['hold_mapped']]
hold_scored_rows = final[final['hold_n'].notna()]

summary = dict(
    holdout_universe=dict(
        n=int(len(hold)), dates=int(hold['date_s'].nunique()), games=int(hold['cluster_game'].nunique()),
        tickets=int(hold['ticket'].nunique()), hit=float(hold['hit'].mean()),
        price=float(hold['ask'].mean()), edge=float((hold['hit'] - hold['ask']).mean()),
        date_min=hold['date_s'].min(), date_max=hold['date_s'].max()),
    variant_count_total=len(frozen['filters']) + len(frozen['contrasts']),
    filter_count=len(frozen['filters']), contrast_count=len(frozen['contrasts']),
    verdict_counts={k: int(v) for k, v in verdict_counts.items()},
    confirmed_count=int((final['verdict'] == 'CONFIRMED').sum()),
    confirmed=confirmed,
    inconclusive=inconclusive,
    qualified_filters=qualified[['variant_id', 'universe', 'rule', 'metric', 'disc_n', 'disc_hit',
                                 'disc_price', 'disc_edge', 'disc_e_ask', 'disc_e_mid',
                                 'fold_stable', 'hold_mapped', 'hold_n', 'hold_hit',
                                 'hold_price', 'hold_edge', 'verdict']].to_dict('records'),
    hold_scorable_filters=int(len(hold_scorable)),
    hold_mapped_results=hold_scored_rows[['variant_id', 'universe', 'rule', 'metric', 'disc_n',
                                          'disc_hit', 'disc_price', 'disc_edge', 'hold_n',
                                          'hold_hit', 'hold_price', 'hold_edge', 'verdict']].to_dict('records'),
    holdout_contrasts=hold_contrasts,
    frozen_sha256=sha_actual,
)
with open(OUT / 'holdout_summary.json', 'w') as fh:
    json.dump(summary, fh, indent=1, default=str)

print('Holdout U2', summary['holdout_universe'])
print('Filters', len(final), 'contrasts', len(con_final), 'verdicts', summary['verdict_counts'])
print('\nQualified filters (frozen -> holdout):')
cols = ['variant_id', 'universe', 'rule', 'metric', 'disc_n', 'disc_hit', 'disc_price', 'disc_edge',
        'hold_mapped', 'hold_n', 'hold_hit', 'hold_price', 'hold_edge', 'verdict']
print(qualified[cols].sort_values(['verdict', 'variant_id']).to_string(
    index=False, float_format=lambda x: f'{x:.4f}'))
print('\nAll holdout-mapped filters (U1 E proxy + U2 direct):')
m = final[final['hold_mapped']]
print(m[['variant_id', 'universe', 'rule', 'disc_n', 'disc_hit', 'disc_price', 'disc_edge',
         'hold_n', 'hold_hit', 'hold_price', 'hold_edge', 'verdict']].to_string(
    index=False, float_format=lambda x: f'{x:.4f}'))
print('\nHeld-out contrasts:', json.dumps(hold_contrasts, indent=1))
