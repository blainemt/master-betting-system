#!/usr/bin/env python3
"""Replay preregistered appearance-proxy calibration, not priced returns."""
import os
for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[name] = '1'
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd
from scipy.special import expit

D = Path(__file__).resolve().parent
prereg = 'research/codex_buckwild_2026-11-17/lanes/book_blindspots/round_134/PREREG.md'
assert subprocess.check_output(['git', 'show', '207c9481b:' + prereg]) == (D / 'PREREG.md').read_bytes()
source = D.parent / 'round_126/features.csv.gz'
old = json.loads((D.parent / 'round_133/results.json').read_text())
sha = hashlib.sha256(source.read_bytes()).hexdigest()
assert sha == old['source_sha256']
df = pd.read_csv(source, dtype={'gid': str, 'pid': str})
seasons = ['2022-23', '2023-24', '2024-25', '2025-26']
assert set(df.season.unique()) <= set(seasons)
assert not df.duplicated(['gid', 'pid']).any()
assert not df[['season', 'date', 'gid', 'pid']].isna().any().any()
assert df.appear.isin([0, 1]).all()
model = next(x for x in old['comparisons'] if x['feature'] == 'concentration')
names = old['baseline_features'] + ['concentration']
assert names == model['features']
x = df[names].to_numpy(float)
assert np.isfinite(x).all()
mu, sd = np.array(model['means']), np.array(model['sd'])
assert (sd > 1e-12).all()
z = np.column_stack([np.ones(len(x)), (x - mu) / sd])
p = np.clip(expit(z @ np.array(model['coefficients'])), .001, .999)
y = df.appear.to_numpy(float)
res = y - p

def grouped(values, dates):
    _, ix = np.unique(dates, return_inverse=True)
    return np.bincount(ix, weights=values), np.bincount(ix)

def ci(values, dates, seed):
    sums, ns = grouped(values, dates)
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(40):
        ix = rng.integers(0, len(sums), (250, len(sums)))
        out.extend(sums[ix].sum(axis=1) / ns[ix].sum(axis=1))
    return np.quantile(out, [.025, .975]).tolist()

def pvalue(values, dates, seed):
    sums, _ = grouped(values, dates)
    rng = np.random.default_rng(seed)
    hits = 0
    for _ in range(80):
        signed = rng.choice([-1, 1], (250, len(sums))) @ sums
        hits += int((np.abs(signed) >= abs(sums.sum()) - 1e-15).sum())
    return (hits + 1) / 20001

def adjust(ps, by):
    m = len(ps)
    order = np.argsort(ps)
    result = np.ones(m)
    q = 1.0
    factor = sum(1/i for i in range(1, m+1)) if by else 1
    for j in range(m-1, -1, -1):
        k = order[j]
        q = min(q, ps[k] * m * factor / (j+1))
        result[k] = q
    return result.tolist()

results = []
ps = []
for i, (lo, hi) in enumerate(((.75, .85), (.85, .95))):
    bucket = (p >= lo) & (p < hi)
    periods = [(s, df.season.eq(s).to_numpy()) for s in seasons[2:]]
    periods.append(('pooled', df.season.isin(seasons[2:]).to_numpy()))
    row = {'bucket': [lo, hi], 'periods': {}}
    for j, (name, season_mask) in enumerate(periods):
        mask = bucket & season_mask
        sub = df.loc[mask]
        if len(sub) == 0:
            row['periods'][name] = {'n': 0, 'games': 0, 'dates': 0}
            continue
        pp, yy = p[mask], y[mask]
        row['periods'][name] = {'n': len(sub), 'games': int(sub.gid.nunique()),
            'dates': int(sub.date.nunique()), 'observed': float(yy.mean()),
            'forecast': float(pp.mean()), 'residual': float(res[mask].mean()),
            'ci95': ci(res[mask], sub.date.to_numpy(), 134100 + 10*i + j),
            'brier': float(np.mean((yy-pp)**2)),
            'log_loss': float(np.mean(-yy*np.log(pp)-(1-yy)*np.log1p(-pp)))}
    mask = bucket & df.season.isin(seasons[2:]).to_numpy()
    ps.append(pvalue(res[mask], df.date.to_numpy()[mask], 134500+i) if mask.any() else 1.)
    row['p_two_sided'] = ps[-1]
    results.append(row)

family = ps + [1.]*5
bh, by = adjust(family, False), adjust(family, True)
for i, row in enumerate(results):
    v = row['periods']
    gate = all(v[s]['n'] >= 100 and v[s]['games'] >= 50 and v[s]['dates'] >= 20 for s in seasons[2:])
    signs = [np.sign(v[s]['residual']) for s in seasons[2:]] if gate else []
    bounds = v['pooled'].get('ci95', [0, 0])
    lead = gate and signs[0] == signs[1] != 0 and (bounds[0] > 0 or bounds[1] < 0) and by[i] < .1
    row['verdict'] = 'LEAD' if lead else 'NULL' if gate else 'UNTESTABLE'
    row['bh_q'], row['by_q'] = bh[i], by[i]

output = {'prereg_commit': '207c9481b', 'source_sha256': sha, 'buckets': results,
          'multiplicity': {'family_p': family, 'bh_q': bh, 'by_q': by,
              'prior_lower_bound': 433541, 'actual_scored': len(ps),
              'cumulative_lower_bound': 433541 + len(ps),
              'count_only_bonferroni': [min(1., x*(433541+len(ps))) for x in ps]}}
(D/'results.json').write_text(json.dumps(output, indent=2, allow_nan=False)+'\n')
print(json.dumps(output, indent=2, allow_nan=False))
