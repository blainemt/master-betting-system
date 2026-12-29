#!/usr/bin/env python3
"""R131 prespecified receiver row-presence check on the R130 historical cohort."""
from pathlib import Path
import hashlib,json
import numpy as np
import pandas as pd
D=Path(__file__).resolve().parent
p=D.parent/'round_130/cohort.csv'
df=pd.read_csv(p)
assert df.season.between(2021,2025).all() and not df.duplicated(['season','game','team']).any()
assert df['rn'].notna().all() and (df['rn']>=0).all()
assert df['share'].between(0,1).all() and ((df['share']<.5).astype(int)==df['short']).all()
df['outcome']=(df['rn']!=1).astype(int)
rng=np.random.default_rng(1312026)
def metrics(d):
    gr=[]
    for v in (1,0):
        a=d[d.short==v]
        gr.append(dict(n=len(a),games=int(a.game.nunique()),missing=int(a.outcome.sum()),zero=int((a.rn==0).sum()),multiple=int((a.rn>1).sum()),rate=float(a.outcome.mean()) if len(a) else None))
    if not all(g['n'] for g in gr): return dict(low=gr[0],high=gr[1],diff=None,ci95=None,p=None,invalid_draws=10000)
    point=gr[0]['rate']-gr[1]['rate']
    ids,ix=np.unique(d.game,return_inverse=True); e=d.short.to_numpy(); y=d.outcome.to_numpy(); n=len(ids)
    a=np.bincount(ix,weights=e,minlength=n); b=np.bincount(ix,weights=1-e,minlength=n)
    x=np.bincount(ix,weights=e*y,minlength=n); z=np.bincount(ix,weights=(1-e)*y,minlength=n)
    sample=rng.integers(0,n,size=(10000,n)); na=a[sample].sum(axis=1); nb=b[sample].sum(axis=1); valid=(na>0)&(nb>0)
    vals=x[sample[valid]].sum(axis=1)/na[valid]-z[sample[valid]].sum(axis=1)/nb[valid]
    return dict(low=gr[0],high=gr[1],diff=point,ci95=list(map(float,np.quantile(vals,[.025,.975]))) if len(vals) else None,p=(1+int((np.abs(vals-point)>=abs(point)).sum()))/(1+len(vals)) if len(vals) else None,invalid_draws=int((~valid).sum()))
r={str(y):metrics(df[df.season==y]) for y in (2023,2024,2025)}
r['validation']=metrics(df[df.season.isin([2024,2025])]);v=r['validation'];pval=v['p']
bh=min(1,3*pval) if pval is not None else None;by=min(1,5.5*pval) if pval is not None else None
signs=[np.sign(r[str(y)]['diff']) if r[str(y)]['diff'] is not None else 0 for y in (2023,2024,2025)]
lead=bool(pval is not None and all(g['n']>=100 and g['games']>=50 for g in (v['low'],v['high'])) and signs[0]!=0 and len(set(signs))==1 and (v['ci95'][0]>0 or v['ci95'][1]<0) and by<=.1)
out=dict(prereg_sha256=hashlib.sha256((D/'PREREG.md').read_bytes()).hexdigest(),cohort_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),n_all=len(df),results=r,historical_tests=1,economic_tests=0,planned_slots=3,bh_q=bh,by_q=by,developmental_lead=lead)
(D/'results.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
