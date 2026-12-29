#!/usr/bin/env python3
"""Frozen clock test's market splits, on a previously exposed unpriced replay."""
import hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd

source=Path('research/model_continuous/round_158/corrected_rows.csv.gz')
out=Path('research/model_continuous/round_165/clock_markets.json')
d=pd.read_csv(source,dtype={'gid':str,'pid':str})
assert set(d.market)=={'pts','reb','ast','tpm','pra'}
assert set(d.bucket)=={'Q1','Q2','Q3','Q4_last6'}
assert 'ask' not in d.columns and d.y.isin([0,1]).all()
assert not d.duplicated(['gid','pid','market','bucket']).any()
assert d.p_clock.between(0,1).all() and d.p_ignore.between(0,1).all()
d['brier']=(d.p_clock-d.y)**2-(d.p_ignore-d.y)**2
pc=d.p_clock.clip(.001,.999); pi=d.p_ignore.clip(.001,.999)
d['ll']=-(d.y*np.log(pc)+(1-d.y)*np.log1p(-pc))+(d.y*np.log(pi)+(1-d.y)*np.log1p(-pi))
games=sorted(d.gid.unique()); ids={g:i for i,g in enumerate(games)}
draws=np.random.default_rng(165).integers(0,len(games),size=(10000,len(games)))
weights=np.array([np.bincount(x,minlength=len(games)) for x in draws])
result={}
for name,sub in d.groupby('market',sort=True):
 counts=np.zeros(len(games)); b=np.zeros(len(games)); l=np.zeros(len(games))
 for gid,g in sub.groupby('gid'):
  i=ids[gid]; counts[i]=len(g); b[i]=g.brier.sum(); l[i]=g.ll.sum()
 den=weights@counts
 assert (den>0).all()
 result[name]={'n':len(sub),'records':len(sub.drop_duplicates(['gid','pid','market'])),'games':sub.gid.nunique(),'hits':int(sub.y.sum()),'mean_p_clock':sub.p_clock.mean(),'mean_p_ignore':sub.p_ignore.mean(),'brier_clock_minus_ignore':sub.brier.mean(),'brier_ci':np.quantile((weights@b)/den,[.025,.975]).tolist(),'ll_clock_minus_ignore':sub.ll.mean(),'ll_ci':np.quantile((weights@l)/den,[.025,.975]).tolist()}
record={'source':str(source),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'n_total':len(d),'games_total':len(games),'n_ask':0,'seed':165,'draws':10000,'method':'Game resampling, snapshot weighted; exposed selected historical replay without authenticated asks.','markets':result}
out.write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record,indent=2))
