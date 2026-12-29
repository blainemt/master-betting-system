#!/usr/bin/env python3
"""Fixed joint kicker opportunity research: historical only, no market access."""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent


def holm(p):
    p = np.asarray(p); out = np.empty(len(p)); run = 0.
    for rank, idx in enumerate(np.argsort(p)):
        run = max(run, min(1., (len(p)-rank)*p[idx])); out[idx] = run
    return out


def probabilities(a, b):
    a, b = np.asarray(a), np.asarray(b)
    A = (1+a/4)**-4; B = (1+b/4)**-4; C = (1+(a+b)/4)**-4
    return (1-A)*(1-B), np.maximum(0, 1-A-B+C), 1-A, 1-B


def prepare(df):
    df = df.copy()
    for c in ('season','week','fg_made','fg_missed'):
        df[c] = pd.to_numeric(df[c], errors='coerce')
    keep = df.season_type.eq('REG') & df.position.eq('K')
    for c in ('player_id','game_id','team'):
        keep &= df[c].notna() & df[c].astype(str).str.strip().ne('')
    for c in ('season','week','fg_made','fg_missed'):
        keep &= np.isfinite(df[c]) & (df[c] >= 0) & (df[c] == np.floor(df[c]))
    keep &= df.season.between(2020,2025) & df.week.between(1,18)
    df = df.loc[keep].copy()
    duplicates = df.duplicated(['player_id','game_id'],keep=False) | df.duplicated(['player_id','season','week'],keep=False)
    count = int(duplicates.sum()); df = df.loc[~duplicates].sort_values(['player_id','season','week']).copy()
    for c in ('fg_made','fg_missed'):
        df['prior_'+c] = df.groupby('player_id',sort=False)[c].transform(lambda x: x.shift().rolling(8,min_periods=5).mean())
    df = df.loc[df.season.isin([2024,2025]) & df.prior_fg_made.notna() & df.prior_fg_missed.notna()].copy()
    return df, count


def main():
    paths = [ROOT/'data/raw'/f'nfl_week_{year}.csv' for year in range(2020,2026)]
    cols = ['player_id','game_id','team','position','season_type','season','week','fg_made','fg_missed']
    df, duplicates = prepare(pd.concat([pd.read_csv(p,usecols=cols) for p in paths],ignore_index=True))
    if df.empty: raise ValueError('No eligible observations; do not change the preregistration')
    base, cand, make, miss = probabilities(df.prior_fg_made.to_numpy(),df.prior_fg_missed.to_numpy())
    y = ((df.fg_made>=1)&(df.fg_missed>=1)).to_numpy(dtype=int)
    groups, ids = np.unique(df.game_id.to_numpy(),return_inverse=True); g=len(groups)
    counts = np.bincount(ids,minlength=g); rng=np.random.default_rng(27769)
    comparisons=[]
    for metric in ('brier','log_loss'):
        def losses(p):
            if metric == 'brier': return (p-y)**2
            p=np.clip(p,.001,.999); return -y*np.log(p)-(1-y)*np.log1p(-p)
        lb, lc=losses(base),losses(cand); delta=lc-lb
        sums=np.bincount(ids,weights=delta,minlength=g); samples=[]
        for _ in range(50):
            w=rng.multinomial(g,np.full(g,1/g),size=100)
            samples.extend((w@sums)/(w@counts))
        samples=np.asarray(samples); effect=float(delta.mean())
        p=(1+np.sum(np.abs(samples-effect)>=abs(effect)))/(len(samples)+1)
        comparisons.append({'metric':metric,'baseline':float(lb.mean()),'candidate':float(lc.mean()),'difference':effect,'game_ci_95':np.quantile(samples,[.025,.975]).tolist(),'p_raw':float(p)})
    adj=holm([x.pop('p_raw') for x in comparisons])
    for x,p in zip(comparisons,adj): x['holm_p']=float(p)
    band=(cand>=.7)&(cand<=.9)
    out={'n':len(df),'games':g,'seasons':{str(int(k)):int(v) for k,v in df.season.value_counts().sort_index().items()},'duplicate_rows_removed':duplicates,'event_rate':float(y.mean()),'baseline_mean':float(base.mean()),'candidate_mean':float(cand.mean()),'make_prediction':float(make.mean()),'make_hit':float((df.fg_made>=1).mean()),'miss_prediction':float(miss.mean()),'miss_hit':float((df.fg_missed>=1).mean()),'band_70_90':{'n':int(band.sum()),'mean_prediction':float(cand[band].mean()) if band.any() else None,'hit_rate':float(y[band].mean()) if band.any() else None},'comparisons':comparisons,'source_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
    (OUT/'results.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2))

if __name__=='__main__': main()
