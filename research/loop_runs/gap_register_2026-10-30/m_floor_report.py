"""Descriptive thresholds on exactly L retained rows; no source rewrites."""
import json
from pathlib import Path
import numpy as np
rng=np.random.default_rng(103030)
OUT=Path(__file__).parent
def stats(rows):
    if not rows: return dict(n=0,games=0,dates=[],rate=None,ci=None,ece=None,reliability=[])
    p=np.array([r['p'] for r in rows]);y=np.array([r['y'] for r in rows]);g=np.array([r['cluster'] for r in rows]);gs=sorted(set(g))
    sums=np.array([y[g==a].sum() for a in gs]);ns=np.array([(g==a).sum() for a in gs]);ix=rng.integers(0,len(gs),(5000,len(gs)))
    rates=sums[ix].sum(1)/ns[ix].sum(1)
    reliability=[];ece=0
    for k in range(10):
        mask=(p>=k/10)&((p<(k+1)/10) if k<9 else (p<=1))
        if mask.any():
            a,b=float(p[mask].mean()),float(y[mask].mean());n=int(mask.sum());ece+=n*abs(a-b)/len(p)
            reliability.append(dict(decile=k,n=n,pred=a,observed=b))
    return dict(n=len(rows),games=len(gs),dates=sorted(set(r['date'] for r in rows)),rate=float(y.mean()),ci=np.quantile(rates,[.025,.975]).tolist(),ece=ece,reliability=reliability,brier=float(((p-y)**2).mean()),logloss=float(-(y*np.log(np.clip(p,1e-12,1-1e-12))+(1-y)*np.log(np.clip(1-p,1e-12,1-1e-12))).mean()))


rows=json.loads((OUT/'L_ROWS.json').read_text());report={}
for label,pool in [('all',rows),('development',[r for r in rows if r['date']<='2026-10-28']),('test',[r for r in rows if r['date']>='2026-10-29'])]:
 report[label]={str(f):stats([r for r in pool if r['p']>=f]) for f in [0,.60,.65,.70]}
 report[label]['both_sides']={s:{str(f):stats([r for r in pool if r['p']>=f and r['side']==s]) for f in [0,.60,.65,.70]} for s in ['over','under']}
(OUT/'M_FLOOR_DESCRIPTIVE.json').write_text(json.dumps(report,indent=2)+'\n')
for label,r in report.items():
 print(label,{k:(v['n'],v['games'],round(v['rate']*100,2)) for k,v in r.items() if k!='both_sides'})
