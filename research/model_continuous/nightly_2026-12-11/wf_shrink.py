#!/usr/bin/env python3
"""Expanding-window walk-forward of the standard shrink-to-ask calibration q=ask+w*(p-ask) (w grid 0..1, fit on strictly earlier dates, >=3 training dates),
on forward-tracker last-pre-tip rows (spread<=.10 sensitivity). Compares q and served p against same-side ask. Game-cluster bootstrap."""
import json,numpy as np,pandas as pd
D=pd.read_csv('health_rows_last.csv.gz')
import gzip
def ll(y,p):p=np.clip(p,.001,.999);return -y*np.log(p)-(1-y)*np.log1p(-p)
def fitw(d):
    a,p,y=d.ask.to_numpy(),d.p.to_numpy(),d.y.to_numpy();ws=np.linspace(0,1,101);L=[ll(y,a+w*(p-a)).mean() for w in ws];return float(ws[int(np.argmin(L))])
def boot(d,col):
    t=d.groupby('game')[col].agg(['sum','count']);s,n=t['sum'].to_numpy(),t['count'].to_numpy()
    i=np.random.default_rng(20261210).integers(0,len(n),(10000,len(n)));b=s[i].sum(1)/n[i].sum(1);return [round(float(s.sum()/n.sum()),5),np.quantile(b,[.025,.975]).round(5).tolist()]
out={}
for (sp,m),G in D.groupby(['sport','market']):
    dates=sorted(G.date.unique());sc=[];W={}
    for i,dt in enumerate(dates):
        if i<3:continue
        w=fitw(G[G.date<dt]);W[dt]=w;z=G[G.date==dt].copy();z['q']=z.ask+w*(z.p-z.ask);sc.append(z)
    if not sc:continue
    S=pd.concat(sc);S['bq']=(S.q-S.y)**2-(S.ask-S.y)**2;S['bp']=(S.p-S.y)**2-(S.ask-S.y)**2;S['lq']=ll(S.y,S.q)-ll(S.y,S.ask);S['lp']=ll(S.y,S.p)-ll(S.y,S.ask)
    out[f'{sp}|{m}']=dict(n=len(S),games=int(S.game.nunique()),scored_dates=sorted(S.date.unique()),weights=W,brier_q_minus_ask=boot(S,'bq'),brier_p_minus_ask=boot(S,'bp'),ll_q_minus_ask=boot(S,'lq'),ll_p_minus_ask=boot(S,'lp'))
json.dump(out,open('wf_shrink.json','w'),indent=1)
for k,v in out.items():print(k,v['n'],v['games'],len(v['scored_dates']),'w',v['weights'],'Bq',v['brier_q_minus_ask'],'Bp',v['brier_p_minus_ask'],'Lq',v['ll_q_minus_ask'])
