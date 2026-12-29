#!/usr/bin/env python3
"""Fixed historical kicker joint study; paper research only."""
from pathlib import Path
import hashlib, json
import numpy as np
import pandas as pd
from scipy.special import ndtri
from scipy.stats import poisson

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent

def holm(p):
    p = np.asarray(p); order = np.argsort(p); ans = np.empty(len(p)); running = 0.
    for rank, idx in enumerate(order):
        running = max(running, min(1., (len(p) - rank) * p[idx])); ans[idx] = running
    return ans

def copula(p, q, rho=-.15):
    p = np.clip(np.asarray(p), 1e-9, 1-1e-9); q = np.clip(np.asarray(q), 1e-9, 1-1e-9)
    x, y = ndtri(p), ndtri(q)
    nodes, weights = np.polynomial.legendre.leggauss(32)
    t = rho * (nodes + 1) / 2
    integrand = np.exp(-(x[:,None]**2 - 2*t*x[:,None]*y[:,None] + y[:,None]**2)/(2*(1-t*t))) / (2*np.pi*np.sqrt(1-t*t))
    return p*q + (rho/2)*(integrand @ weights)

def prepare(df):
    df = df.copy()
    for col in ('season','week','fg_made','pat_made'):
        df[col] = pd.to_numeric(df[col], errors='coerce')
    keep = (df.season_type.eq('REG') & df.position.eq('K') & df.player_id.notna() & df.game_id.notna() & df.team.notna())
    for col in ('season','week','fg_made','pat_made'):
        keep &= np.isfinite(df[col]) & (df[col] >= 0) & (df[col] == np.floor(df[col]))
    df = df.loc[keep].copy()
    dup = df.duplicated(['player_id','game_id'],keep=False) | df.duplicated(['player_id','season','week'],keep=False)
    excluded = int(dup.sum()); df = df.loc[~dup].sort_values(['player_id','season','week']).copy()
    for col in ['fg_made','pat_made']:
        df['prior_'+col] = df.groupby('player_id',sort=False)[col].transform(lambda x: x.shift().rolling(8,min_periods=5).mean())
    df = df.loc[df.season.isin([2024,2025]) & df.prior_fg_made.notna() & df.prior_pat_made.notna()].copy()
    return df, excluded

def main():
    paths = [ROOT / 'data/raw' / f'nfl_week_{year}.csv' for year in range(2020,2026)]
    cols = ['player_id','game_id','team','position','season_type','season','week','fg_made','pat_made']
    df, dup = prepare(pd.concat([pd.read_csv(p,usecols=cols) for p in paths],ignore_index=True))
    if len(df) == 0: raise ValueError('No eligible rows; do not retune')
    p = poisson.sf(0,df.prior_fg_made.to_numpy()); q = poisson.sf(1,df.prior_pat_made.to_numpy())
    base=p*q; cand=copula(p,q); y=((df.fg_made>=1)&(df.pat_made>=2)).to_numpy(dtype=int)
    pairs = []
    for metric in ('brier','log_loss'):
        def losses(prob):
            if metric == 'brier': return (prob-y)**2
            pp=np.clip(prob,.001,.999); return -y*np.log(pp)-(1-y)*np.log1p(-pp)
        lb, lc = losses(base), losses(cand); delta=lc-lb
        groups, ids=np.unique(df.game_id.to_numpy(), return_inverse=True); g=len(groups)
        sums=np.bincount(ids,weights=delta,minlength=g); counts=np.bincount(ids,minlength=g)
        rng=np.random.default_rng(27768); chunks=[]
        for _ in range(50):
            weights=rng.multinomial(g,np.full(g,1/g),size=100)
            chunks.extend((weights@sums)/(weights@counts))
        boots=np.asarray(chunks); effect=delta.mean(); ci=np.quantile(boots,[.025,.975])
        pval=(1+np.sum(np.abs(boots-effect)>=abs(effect)))/(len(boots)+1)
        pairs.append(dict(metric=metric,baseline=float(lb.mean()),candidate=float(lc.mean()),difference=float(effect),game_ci_95=ci.tolist(),p_raw=float(pval)))
    adjusted=holm([x.pop('p_raw') for x in pairs])
    for row,pv in zip(pairs,adjusted): row['holm_p']=float(pv)
    band=(cand>=.7)&(cand<=.9)
    out={'n':len(df),'games':df.game_id.nunique(),'seasons':{str(int(k)):int(v) for k,v in df.season.value_counts().sort_index().items()},'duplicate_rows_removed':dup,'event_rate':float(y.mean()),'baseline_mean':float(base.mean()),'candidate_mean':float(cand.mean()),'fg_probability':float(p.mean()),'fg_hit':float((df.fg_made>=1).mean()),'pat_probability':float(q.mean()),'pat_hit':float((df.pat_made>=2).mean()),'band_70_90':{'n':int(band.sum()),'mean_prediction':float(cand[band].mean()) if band.any() else None,'hit_rate':float(y[band].mean()) if band.any() else None},'comparisons':pairs,'source_sha256':{x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in paths}}
    (OUT/'results.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2))
if __name__=='__main__': main()
