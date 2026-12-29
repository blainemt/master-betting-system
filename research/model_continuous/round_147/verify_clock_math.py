#!/usr/bin/env python3
"""Independently recalculate the preregistered Poisson probabilities and scores."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import gammainc

root = Path('research/model_continuous')
source = root / 'round_125/live_clock_rows.csv.gz'
summary = {'rows': 0, 'games': set(), 'dates': set(), 'threshold_reached': 0,
           'ignore_failures_1e-9': 0, 'clock_failures_1e-9': 0,
           'ignore_max_abs_difference': 0., 'clock_max_abs_difference': 0.,
           'brier_delta_sum': 0., 'logloss_delta_sum': 0.}

def tail(k, mu):
    result = np.ones_like(mu, dtype=float)
    positive = k > 0
    result[positive] = gammainc(k[positive], mu[positive])
    return result

for r in pd.read_csv(source, chunksize=50000):
    mu = r.pregame_mean.to_numpy(dtype=float)
    current = r.current.to_numpy(dtype=int)
    k = r.threshold.to_numpy(dtype=int)
    remaining = r.remaining.to_numpy(dtype=float)
    assert np.all(mu > 0) and np.all(current >= 0) and np.all((remaining >= 0) & (remaining <= 48))
    reached = current >= k
    den = tail(current, mu)
    assert np.all(den > 0)
    pi = np.where(reached, 1., np.minimum(1., tail(k, mu) / den))
    pc = np.where(reached, 1., tail(k - current, mu * remaining / 48.))
    di = np.abs(pi - r.p_ignore.to_numpy()); dc = np.abs(pc - r.p_clock.to_numpy())
    y = r.y.to_numpy(dtype=float)
    assert np.isin(y, [0, 1]).all()
    pci = np.clip(pc, .001, .999); pii = np.clip(pi, .001, .999)
    summary['rows'] += len(r); summary['games'].update(r.gid.astype(str)); summary['dates'].update(r.date.astype(str))
    summary['threshold_reached'] += int(reached.sum())
    summary['ignore_failures_1e-9'] += int((di > 1e-9).sum()); summary['clock_failures_1e-9'] += int((dc > 1e-9).sum())
    summary['ignore_max_abs_difference'] = max(summary['ignore_max_abs_difference'], float(di.max()))
    summary['clock_max_abs_difference'] = max(summary['clock_max_abs_difference'], float(dc.max()))
    summary['brier_delta_sum'] += float(np.sum((pc-y)**2 - (pi-y)**2))
    summary['logloss_delta_sum'] += float(np.sum(-y*np.log(pci)-(1-y)*np.log1p(-pci)+y*np.log(pii)+(1-y)*np.log1p(-pii)))
n = summary['rows']
summary['games'] = len(summary['games']); summary['dates'] = len(summary['dates'])
summary['brier_clock_minus_ignore'] = summary.pop('brier_delta_sum') / n
summary['logloss_clock_minus_ignore'] = summary.pop('logloss_delta_sum') / n
summary['method'] = 'Poisson survival via regularized incomplete gamma, using saved rows; log loss clipped to [0.001,0.999]. No new observations or prices.'
(root / 'round_147/clock_math_verification.json').write_text(json.dumps(summary, indent=2)+'\n')
print(json.dumps(summary, indent=2))
