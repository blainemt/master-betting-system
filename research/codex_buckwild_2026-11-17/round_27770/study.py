#!/usr/bin/env python3
"""Preregistered long FG count comparison; local historical data only."""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LONG = ['fg_made_40_49', 'fg_made_50_59', 'fg_made_60_']

def holm(p):
    p = np.asarray(p); out = np.empty(len(p)); value = 0.
    for rank, i in enumerate(np.argsort(p)):
        value = max(value, min(1., (len(p)-rank)*p[i])); out[i] = value
    return out

def prepare(df):
    df = df.copy()
    for c in ['season', 'week'] + LONG:
        df[c] = pd.to_numeric(df[c], errors='coerce')
    ok = df.season_type.eq('REG') & df.position.eq('K')
    for c in ['player_id', 'game_id', 'team']:
        ok &= df[c].notna() & df[c].astype(str).str.strip().ne('')
    for c in ['season', 'week'] + LONG:
        ok &= np.isfinite(df[c]) & (df[c] >= 0) & (df[c] == np.floor(df[c]))
    ok &= df.season.between(2020, 2025) & df.week.between(1, 18)
    initial = int(ok.sum()); df = df.loc[ok].copy()
    duplicate = df.duplicated(['player_id','game_id'], keep=False) | df.duplicated(['player_id','season','week'], keep=False)
    duplicates = int(duplicate.sum()); df = df.loc[~duplicate].sort_values(['player_id','season','week']).copy()
    df['long_made'] = df[LONG].sum(axis=1)
    df['mu'] = df.groupby('player_id',sort=False).long_made.transform(lambda x: x.shift().rolling(8,min_periods=5).mean())
    return df.loc[df.season.isin([2024,2025]) & df.mu.notna()].copy(), {'source_rows':len(ok), 'eligible_rows_before_duplicates':initial, 'duplicate_rows_removed':duplicates}

def probs(mu, threshold):
    mu=np.asarray(mu,dtype=float); size=1/.15
    return poisson.sf(threshold-1,mu), nbinom.sf(threshold-1,size,size/(size+mu))

def main():
    paths=[ROOT/'data/raw'/f'nfl_week_{y}.csv' for y in range(2020,2026)]
    cols=['player_id','game_id','team','position','season_type','season','week']+LONG
    df,exclusions=prepare(pd.concat([pd.read_csv(p,usecols=cols) for p in paths],ignore_index=True))
    if df.empty: raise RuntimeError('No eligible observations; stop without changing protocol')
    group,ids=np.unique(df.game_id.to_numpy(),return_inverse=True); g=len(group)
    counts=np.bincount(ids,minlength=g); rng=np.random.default_rng(27770); comparisons=[]; calibration={}
    for threshold in (1,2):
        base,cand=probs(df.mu.to_numpy(),threshold); y=(df.long_made.to_numpy()>=threshold).astype(int)
        band=(cand>=.70)&(cand<=.90)
        calibration[str(threshold)]={'n':int(band.sum()),'mean_prediction':float(cand[band].mean()) if band.any() else None,'hit_rate':float(y[band].mean()) if band.any() else None,'overall_prediction':float(cand.mean()),'overall_hit_rate':float(y.mean())}
        for metric in ('brier','log_loss'):
            def loss(p):
                if metric=='brier': return (p-y)**2
                p=np.clip(p,.001,.999); return -y*np.log(p)-(1-y)*np.log1p(-p)
            lb,lc=loss(base),loss(cand); delta=lc-lb; effect=float(delta.mean())
            sums=np.bincount(ids,weights=delta,minlength=g); samples=[]
            for _ in range(50):
                weights=rng.multinomial(g,np.full(g,1/g),size=100)
                samples.extend((weights@sums)/(weights@counts))
            samples=np.asarray(samples)
            p=(1+np.sum(np.abs(samples-effect)>=abs(effect)))/(len(samples)+1)
            comparisons.append({'threshold':threshold,'metric':metric,'baseline':float(lb.mean()),'candidate':float(lc.mean()),'difference':effect,'game_ci_95':np.quantile(samples,[.025,.975]).tolist(),'raw_p':float(p)})
    for c,p in zip(comparisons,holm([c.pop('raw_p') for c in comparisons])): c['holm_p']=float(p)
    result={'n':len(df),'games':g,'seasons':{str(int(k)):int(v) for k,v in df.season.value_counts().sort_index().items()},'counts':exclusions,'calibration':calibration,'comparisons':comparisons,'source_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
    (OUT/'results.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps(result,indent=2))
if __name__=='__main__': main()
