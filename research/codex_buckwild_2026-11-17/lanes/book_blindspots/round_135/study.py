#!/usr/bin/env python3
"""Preregistered historical proxy test; no executable or held-out data."""
import os
for var in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[var] = '1'
import hashlib
import json
import subprocess
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

D = Path(__file__).resolve().parent
PR = 'research/codex_buckwild_2026-11-17/lanes/book_blindspots/round_135/PREREG.md'
assert subprocess.check_output(['git', 'show', 'b7810eebb:' + PR]) == (D / 'PREREG.md').read_bytes()
src = D.parent / 'round_126/features.csv.gz'
old = json.loads((D.parent / 'round_133/results.json').read_text())
sha = hashlib.sha256(src.read_bytes()).hexdigest()
assert sha == old['source_sha256']
f = pd.read_csv(src, dtype={'gid': str, 'pid': str})
seasons = ['2022-23', '2023-24', '2024-25', '2025-26']
assert set(f.season.unique()) <= set(seasons)
assert not f.duplicated(['gid', 'pid']).any()
assert not f[['season', 'date', 'gid', 'pid']].isna().any().any()
assert f.appear.isin([0, 1]).all()
m = next(x for x in old['comparisons'] if x['feature'] == 'concentration')
names = old['baseline_features'] + ['concentration']
assert m['features'] == names
x = f[names].to_numpy(float)
assert np.isfinite(x).all()
mu, sd = np.array(m['means']), np.array(m['sd'])
assert (sd > 1e-12).all()
z = np.column_stack([np.ones(len(x)), (x - mu) / sd]) @ np.array(m['coefficients'])
y = f.appear.to_numpy(float)
train = f.season.isin(seasons[:2]).to_numpy()
bp = np.clip(expit(z), .001, .999)
def ll(p): return -(y*np.log(p) + (1-y)*np.log1p(-p))
def group(values, dates):
    _, ix = np.unique(dates, return_inverse=True)
    return np.bincount(ix, weights=values), np.bincount(ix)
def ci(values, dates, seed):
    s, n = group(values, dates)
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(40):
        ix = rng.integers(0, len(s), (250, len(s)))
        out.extend(s[ix].sum(axis=1)/n[ix].sum(axis=1))
    return np.quantile(out, [.025, .975]).tolist()
def pval(values, dates, seed):
    s, _ = group(values, dates)
    rng = np.random.default_rng(seed)
    hits = 0
    for _ in range(80):
        signed = rng.choice([-1, 1], (250, len(s))) @ s
        hits += int((np.abs(signed) >= abs(s.sum())-1e-15).sum())
    return (hits+1)/20001
def adjust(ps, by):
    m = len(ps); order = np.argsort(ps); result = np.ones(m); q = 1.
    factor = sum(1/i for i in range(1,m+1)) if by else 1
    for j in range(m-1, -1, -1):
        k = order[j]; q = min(q, ps[k]*m*factor/(j+1)); result[k] = q
    return result.tolist()
interactions = [((f.lastminutes-f.meanminutes)*(1-f.recentappearance)).to_numpy(float),
                ((f.lastpoints-f.meanpoints)*(1-f.recentappearance)).to_numpy(float)]
out = {'prereg_commit':'b7810eebb', 'source_sha256':sha, 'training_rows':int(train.sum()), 'tests':[]}
ps = []
for i, feature in enumerate(interactions):
    assert np.isfinite(feature).all()
    mn, sd_f = feature[train].mean(), feature[train].std()
    assert sd_f > 1e-12
    v = (feature-mn)/sd_f
    def obj(b):
        zz = z[train] + b[0] + b[1]*v[train]
        err = expit(zz)-y[train]
        return (np.mean(np.logaddexp(0,zz)-y[train]*zz)+.0001*b[1]**2,
                np.array([err.mean(), np.mean(err*v[train])+.0002*b[1]]))
    fit = minimize(obj, np.zeros(2), jac=True, method='BFGS', options={'gtol':1e-8,'maxiter':2000})
    assert np.max(np.abs(obj(fit.x)[1])) < 1e-6
    cp = np.clip(expit(z+fit.x[0]+fit.x[1]*v),.001,.999)
    delta = ll(bp)-ll(cp)
    result = {'id':f'B135-{i+1}', 'mean':float(mn), 'sd':float(sd_f), 'coefficients':fit.x.tolist(), 'gradient_max':float(np.max(np.abs(obj(fit.x)[1]))), 'periods':{}}
    periods = [(s,f.season.eq(s).to_numpy()) for s in seasons[2:]] + [('pooled',f.season.isin(seasons[2:]).to_numpy())]
    for j,(name,mask) in enumerate(periods):
        g=f.loc[mask]; yy=y[mask]; a=bp[mask]; b=cp[mask]
        result['periods'][name]={'rows':len(g),'games':int(g.gid.nunique()),'dates':int(g.date.nunique()),'observed':float(yy.mean()), 'baseline_ll':float(ll(bp)[mask].mean()),'challenger_ll':float(ll(cp)[mask].mean()), 'baseline_brier':float(np.mean((yy-a)**2)), 'challenger_brier':float(np.mean((yy-b)**2)), 'baseline_calibration':float(a.mean()-yy.mean()),'challenger_calibration':float(b.mean()-yy.mean()),'gain':float(delta[mask].mean()),'date_ci95':ci(delta[mask],g.date.to_numpy(),135100+10*i+j)}
    mask=f.season.isin(seasons[2:]).to_numpy()
    result['p_two_sided'] = pval(delta[mask],f.date.to_numpy()[mask],135500+i)
    ps.append(result['p_two_sided']); out['tests'].append(result)
family=ps+[1.]*5
bh,by=adjust(family,False),adjust(family,True)
for i,r in enumerate(out['tests']):
    d=r['periods']; good=all(d[s]['rows']>=1000 and d[s]['games']>=100 and d[s]['dates']>=30 for s in seasons[2:]); lo,hi=d['pooled']['date_ci95']
    pos=good and all(d[s]['gain']>0 for s in seasons[2:]) and lo>0 and by[i]<.1
    neg=good and all(d[s]['gain']<0 for s in seasons[2:]) and hi<0 and by[i]<.1
    r['bh_q']=bh[i];r['by_q']=by[i];r['verdict']='LEAD challenger' if pos else 'LEAD baseline' if neg else 'NULL' if good else 'UNTESTABLE'
out['multiplicity']={'family_p':family,'bh_q':bh,'by_q':by,'prior_lower_bound':433543,'actual_scored':len(ps),'cumulative_lower_bound':433543+len(ps),'count_only_bonferroni':[min(1,p*(433543+len(ps))) for p in ps]}
(D/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,allow_nan=False))
