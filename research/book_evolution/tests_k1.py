"""PREREG v2 K1 (exploratory) + E9. -> results/k1_e9.json"""
import json, math, numpy as np, pandas as pd
from common_be import load, era
K=pd.read_parquet('data/pin_panel.parquet'); K=K.dropna(subset=['nv_Bovada']); K=K[(K.no_ask>0)&(K.no_ask<0.99)&(K.yes_ask>0)&(K.yes_ask<0.99)]
K['split']=np.where(K.day<='2026-11-10','DISC','OOS')
def fee(P): return np.ceil(0.07*P*(1-P)*100-1e-9)/100
K['p_no']=(1-K.y)-K.no_ask-fee(K.no_ask); K['p_yes']=K.y-K.yes_ask-fee(K.yes_ask); K['mid']=(K.yes_bid+K.yes_ask)/2
def cl(df,col):
    t=df.groupby('event_id')[col].agg(['sum','size']); mu=t['sum'].sum()/t['size'].sum(); G=len(t)
    se=math.sqrt(((t['sum']-mu*t['size'])**2).sum()*G/(G-1))/t['size'].sum(); return dict(n=len(df),games=G,ev=round(mu,4),lcb90=round(mu-1.645*se,4),z=round(mu/se,2))
R={}
for sp in ['DISC','OOS','ALL']:
    d=K if sp=='ALL' else K[K.split==sp]
    R[sp]=dict(hit_yes=round(d.y.mean(),4),mean_mid=round(d.mid.mean(),4),NO=cl(d,'p_no'),YES=cl(d,'p_yes'))
    for lo,hi in [(0,.4),(.4,.6),(.6,1)]:
        dd=d[(d.mid>=lo)&(d.mid<hi)]; R[sp][f'NO_mid_{lo}_{hi}']=cl(dd,'p_no') if len(dd)>30 else len(dd)
# E9 NFL home ATS
d=load('nfl'); d=d.dropna(subset=['spread']); res=d.margin+d.spread; w=np.where(res==0,np.nan,(res>0).astype(float))
d['w']=w; e9={}
for e,g in d.groupby(d.season.map(era)):
    x=g.w.dropna(); r=x.mean(); n=len(x); e9[e]=dict(n=n,home_ats=round(r,4),roi=round((r*100/110-(1-r)),4),z=round((r-.5)/math.sqrt(.25/n),2))
R['E9']=e9
json.dump(R,open('results/k1_e9.json','w'),indent=1); print(json.dumps(R,indent=1))
