#!/usr/bin/env python3
"""DISC-008 probe: causal feature parity between fs_parlay_legs and box-derived features."""
import numpy as np
import pandas as pd

ROOT = '/workspace/master-betting/research/freebuff_runs'
base = pd.read_parquet(ROOT + '/fs_nba_base.parquet', columns=[
    'date_et','player','stat','line','actual','min','pts','reb','ast','tpm',
    'pct_min24','min_mean','prior_miss_yes_1','alt_line_yes_1','prior_miss_no_1','alt_line_no_1'])
base['pk'] = base['player'].astype(str).str.lower().str.strip()
base['date'] = pd.to_datetime(base['date_et']).dt.strftime('%Y-%m-%d')
box = (base.groupby(['pk','date'], as_index=False)
         .agg(min=('min','first'), pts=('pts','first'), reb=('reb','first'),
              ast=('ast','first'), tpm=('tpm','first')))
box = box.sort_values(['pk','date']).reset_index(drop=True)
# strictly prior rolling last 24 games
g = box.groupby('pk', sort=False)
# vectorized via numpy on shifted rolling arrays
arrs = {}
for c in ['min','pts','reb','ast','tpm']:
    vals = box[c].to_numpy(float)
    out = np.full(len(box), np.nan)
    pk = box['pk'].to_numpy()
    # group boundaries
    starts = np.r_[0, np.flatnonzero(pk[1:] != pk[:-1]) + 1, len(pk)]
    for s, e in zip(starts[:-1], starts[1:]):
        v = vals[s:e]
        for i in range(e - s):
            prior = v[:i][-24:]
            out[s+i] = np.nanmean(prior) if len(prior) else np.nan
    arrs[c] = out
box['min_mean_calc'] = arrs['min']
box['pct_min24_calc'] = g['min'].transform(lambda s: s.shift(1).rolling(24, min_periods=1).apply(
    lambda x: np.mean(x >= 24.0), raw=True))
b2 = box[['pk','date','min_mean_calc','pct_min24_calc']].copy()
m = base.merge(b2, on=['pk','date'], how='left')
ok = m['pct_min24'].notna() & m['pct_min24_calc'].notna()
print('pct_min24 parity: n', int(ok.sum()), 'corr', round(float(m.loc[ok,'pct_min24'].corr(m.loc[ok,'pct_min24_calc'])),4),
      'max_abs_diff', round(float((m.loc[ok,'pct_min24']-m.loc[ok,'pct_min24_calc']).abs().max()),4))
print(m[ok][['pct_min24','pct_min24_calc','min_mean','min_mean_calc']].head(5).to_string())
# prior_miss parity on YES alt 1
ok2 = m['prior_miss_yes_1'].notna() & m['alt_line_yes_1'].notna()
print('prior_miss_yes_1 notna', int(ok2.sum()))
