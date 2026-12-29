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
    lg,s_,m=mk[t]; c=v['c']
    if c is None or not (v['T']-3600<=c['ts']<=v['T']) or c['bid'] is None or c['ask'] is None: continue
    bid,ask=float(c['bid']),float(c['ask'])
    if not (0<bid<=ask<1): continue
    res=m.get('result'); sv=float(m['settlement_value_dollars']) if m.get('settlement_value_dollars') is not None else None
    yv=1.0 if res=='yes' else 0.0 if res=='no' else sv
    if yv is None: continue
    d=ev_date(m['event_ticker'])
    if not (dt.date(2026,11,6)<=d<=dt.date(2026,11,27)): continue
    rows.append(dict(lg=lg,series=s_,t=t,bid=bid,ask=ask,y=yv,scalar=res not in('yes','no'),gm=lg+':'+m['event_ticker'].split('-')[1],day=str(d)))
D=pd.DataFrame(rows)
print(len(D), D.scalar.sum(), D.scalar.mean())
edges=[0,0.05,0.10,0.20,0.35,0.5,0.65,0.8,0.9,1.0]
D['band']=pd.cut(D.ask,edges,right=False)
print('YES side: all rows by ask band; scalar share; mean(y-ask) for scalar rows vs binary rows')
for b,x in D.groupby('band',observed=True):
    sc=x[x.scalar]; bi=x[~x.scalar]
    print(b,len(x),'scalar n',len(sc),round(100*len(sc)/len(x),2),'%','| scalar: mean ask',round(sc.ask.mean(),3) if len(sc) else None,'mean y',round(sc.y.mean(),3) if len(sc) else None,'y-ask',round((sc.y-sc.ask).mean(),3) if len(sc) else None,'| binary y-ask',round((bi.y-bi.ask).mean(),4),'| all y-ask',round((x.y-x.ask).mean(),4))
print('YES pooled scalar y-ask pts*n contribution:', ((D[D.scalar].y-D[D.scalar].ask).sum())/len(D))
