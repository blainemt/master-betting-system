# post-scoring descriptive extras (labelled post hoc): main-line over calibration in 2026 vs train years; pooled ASK_ONLY; Kalshi-rung vs synthetic reconciliation
import sys,json; sys.path.insert(0,'.'); sys.path.insert(0,'research/model_continuous/nfl_alt_dispersion_2026-12-04')
import numpy as np,pandas as pd
D='research/model_continuous/nfl_alt_dispersion_2026-12-04/'
exec(open(D+'score.py').read().split("RES={'F1'")[0])  # reuse helpers (arm_sf, cluster_stat, ...)
out={}
A=pd.read_pickle(D+'holdout_anchors.pkl')
q=pd.read_pickle('data/engine/quotes_nfl.pkl'); q=q[q.modal]
for mk in MKS:
    a=A[(A.market==mk)&A.actual.notna()].copy(); a['y']=(a.actual>a.line).astype(int)
    for nm,x in [('2026_box',a[a.asrc=='box']),('2026_box+dnp0',a)]:
        x=x.assign(e=x.y-x.p,one=1.0); s=cluster_stat(x,'e','one'); out[f'{mk}|main_over|{nm}']=dict(n=len(x),games=int(x.gid.nunique()),p=float(x.p.mean()),hit=float(x.y.mean()),gap=s['pt'],lo=s['lo'],hi=s['hi'])
    t=q[q.market==mk].groupby(['gid','pid']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
    t['y']=(t.actual>t.line).astype(int)
    for ssn in (2023,2024,2025):
        x=t[t.season==ssn]; x=x.assign(e=x.y-x.p,one=1.0,gid=x.gid); s=cluster_stat(x,'e','one'); out[f'{mk}|main_over|{ssn}']=dict(n=len(x),games=int(x.gid.nunique()),p=float(x.p.mean()),hit=float(x.y.mean()),gap=s['pt'],lo=s['lo'],hi=s['hi'])
for vn,Aa in [('primary',A[A.asrc=='box']),('S-DNP',A[A.asrc.isin(['box','dnp0'])])]:
    R=pd.read_pickle(D+'holdout_rungs.pkl'); R=R[R.actual.notna()].copy()
    if vn=='primary': R=R[R.asrc=='box']
    R['y']=(R.actual>=R.thr).astype(int)
    d=R[(R.ask>=.825)&(R.ask<.99)].copy(); d['R']=d.y-d.ask-FEE(d.ask); d['one']=1.0; d['ea']=d.y-d.ask
    s=cluster_stat(d,'R','one'); s['hit']=float(d.y.mean()); s['mean_ask']=float(d.ask.mean()); s['n']=len(d); s['games']=int(d.gid.nunique()); s['hit_minus_ask']=cluster_stat(d,'ea','one')
    out[f'ASK_ONLY_ALL|{vn}']=s
    for lo,hi in [(.825,.875),(.875,.925),(.925,.99)]:
        z=d[(d.ask>=lo)&(d.ask<hi)]
        if len(z): out[f'ASK_ONLY_ALL|{vn}|ask{lo}-{hi}']=dict(n=len(z),hit=float(z.y.mean()),ask=float(z.ask.mean()),**{k:v for k,v in cluster_stat(z.assign(ea=z.y-z.ask,one=1.0),'ea','one').items() if k in('pt','lo','hi')})
json.dump(out,open(D+'extras.json','w'),indent=1,default=float)
for k,v in out.items(): print(k,{a:(round(b,4) if isinstance(b,float) else b) for a,b in v.items() if not isinstance(b,dict)}, (cs:=v.get('hit_minus_ask')) and {a:round(b,4) for a,b in cs.items() if a in('pt','lo','hi')})
