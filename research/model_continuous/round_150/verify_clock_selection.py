#!/usr/bin/env python3
"""Independently reconstruct Q1 ID membership and vectorize replay score checks."""
import csv, gzip, json
from pathlib import Path
import numpy as np
import pandas as pd
root=Path('research/model_continuous')
d=pd.read_csv(root/'round_125/live_clock_rows.csv.gz', dtype={'gid':str,'pid':str})
keys=d[['gid','pid']].drop_duplicates()
known=set()
for gid, group in keys.groupby('gid'):
    events=json.loads((Path('data/nba_factors/summary_slim')/f'{gid}.json').read_text())['plays']
    prefix=[]
    for e in events:
        prefix.extend(map(str,e.get('ath') or []))
        if e.get('p') == 1 and e.get('t') == 'End Period': break
    else: raise AssertionError(gid)
    known.update((gid,pid) for pid in set(prefix) & set(group.pid))
mask=np.fromiter(((g,p) in known for g,p in zip(d.gid,d.pid)), dtype=bool, count=len(d))
y=d.y.to_numpy(); a=d.p_ignore.to_numpy(); b=d.p_clock.to_numpy()
def loss(p):
    p=np.clip(p,.001,.999)
    return -y*np.log(p)-(1-y)*np.log1p(-p)
bdiff=(b-y)**2-(a-y)**2
ldiff=loss(b)-loss(a)
expected=json.loads((root/'round_150/clock_selection.json').read_text())
checks={}
for name, select in [('all',np.ones(len(d),dtype=bool)),('q1_id',mask)]:
    subset=d[select]; prior=expected[name]
    stats={'n':int(select.sum()),'games':int(subset.gid.nunique()),'dates':int(subset.date.nunique()),'player_games':len(subset[['gid','pid']].drop_duplicates()),'hits':int(subset.y.sum()),'brier_clock_minus_ignore':float(bdiff[select].mean()),'ll_clock_minus_ignore':float(ldiff[select].mean())}
    for k,v in stats.items(): assert abs(v-prior[k])<1e-12,(name,k,v,prior[k])
    checks[name]=stats
out={'independent_vector_scores':checks,'q1_id_keys':len(known),'checks':'Membership reconstructed with prefix sets; numpy vectorized losses use log1p and compare all figures to 1e-12.'}
(root/'round_150/clock_selection_verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
