import json,glob,os,math,datetime as dt
import numpy as np, pandas as pd
C='/workspace/master-betting/research/strategy_lab/exp43_cache'
MON=dict(JAN=1,FEB=2,MAR=3,APR=4,MAY=5,JUN=6,JUL=7,AUG=8,SEP=9,OCT=10,NOV=11,DEC=12)
def ev_date(ev):
    s=ev.split('-')[1]; return dt.date(2000+int(s[:2]),MON[s[2:5]],int(s[5:7]))
SER={'nba':['KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNBAPRA','KXNBASTL','KXNBABLK'],'nhl':['KXNHLPTS','KXNHLAST','KXNHLGOAL','KXNHLSAVE']}
mk={}
for lg,ss in SER.items():
    for s in ss:
        for m in json.load(open(f'{C}/mk_{s}.json')): mk[m['ticker']]=(lg,s,m)
sn=json.load(open(f'{C}/snapshots.json'))
rows=[]
for t,v in sn['snaps'].items():
    lg,s,m=mk[t]; c=v['c']
    if c is None or not (v['T']-3600<=c['ts']<=v['T']) or c['bid'] is None or c['ask'] is None: continue
    bid,ask=float(c['bid']),float(c['ask'])
    if not (0<bid<=ask<1): continue
    res=m.get('result'); sv=float(m['settlement_value_dollars']) if m.get('settlement_value_dollars') is not None else None
    yv=1.0 if res=='yes' else 0.0 if res=='no' else sv
    if yv is None: continue
    d=ev_date(m['event_ticker'])
    if not (dt.date(2026,11,6)<=d<=dt.date(2026,11,27)): continue
    for side,a,y in (('yes',ask,yv),('no',round(1-bid,4),1-yv)):
        rows.append(dict(lg=lg,series=s,side=side,a=a,y=y,sp=round(ask-bid,4),day=str(d),gm=lg+':'+m['event_ticker'].split('-')[1],fee=0.07*a*(1-a)))
D=pd.DataFrame(rows); print(len(D),D.gm.nunique(),D.day.nunique())
edges=[0.0,0.05,0.10,0.20,0.35,0.50,0.65,0.80,0.87,0.93,0.99,1.0]
D['band']=pd.cut(D.a,edges,right=False)
D['c']=D.a+D.fee
rng=np.random.default_rng(1)
out=[]
def cell(x,name):
    g=x.groupby('gm')[['y','c','a']].sum(); N=x.groupby('gm').size()
    S=g.values; n=len(S)
    ev=S[:,0].sum()/S[:,1].sum()
    bs=[]
    for _ in range(2000):
        i=rng.integers(0,n,n); bs.append(S[i,0].sum()/S[i,1].sum())
    lo,hi=np.percentile(bs,[2.5,97.5])
    cbar=x.c.sum()/len(x); ybar=x.y.sum()/len(x)
    # phi = -ln(EV)/(-ln(cbar_geo)) ; use mean ln c
    lnc=np.log(x.c).mean()
    f=lambda e: -math.log(e)/(-lnc)
    return dict(cell=name,n=len(x),games=n,mean_ask=round(x.a.mean(),3),hit=round(ybar,4),ev_leg=round(ev,4),ci=[round(lo,4),round(hi,4)],phi=round(f(ev),4),phi_ci=[round(f(min(hi,.9999)),4),round(f(lo),4)] if hi<1 else None,ev100x=round(math.exp(-math.log(100)*f(ev)),3))
for b,x in D.groupby('band',observed=True):
    out.append(cell(x,str(b)))
for r in out: print(r)
json.dump(out,open('/tmp/run40/band_peek.json','w'),indent=1,default=str)
# by league for mid bands
for lg in ('nba','nhl'):
    for b,x in D[D.lg==lg].groupby('band',observed=True): print(lg,cell(x,str(b)))
