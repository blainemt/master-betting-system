#!/usr/bin/env python3
"""T1 NBA points 21+ NO, single-game (G1) and slate-wide (GS). argv seed. Paper only."""
import sys, math, numpy as np, pandas as pd
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; OUT=H/'out'; SEED=int(sys.argv[1])
d=pd.read_csv(G/'round_017'/'rows_exposed.csv')
d=d[(d.series=='KXNBAPTS')&(d.date<='2026-12-14')&(d.status=='finalized')].drop_duplicates('ticker')
d=d[(d.no_ask>=.80)&(d.no_ask<=.97)&(d.k>=21)].copy()
d['player']=d.ticker.astype(str).str.rsplit('-',n=1).str[0]
MK={'FIT':(0.2165,0.00515),'ADV':(0.2165+0.07812,0.00515+0.00255),'NONE':(0.0,0.0)}
BANDS={10:(8,13),20:(16,26),50:(40,64),100:(80,125),250:(200,320),500:(400,640),1000:(800,1000)}
rng=np.random.default_rng(SEED); out=[]; feas=[]
units=[]
for gid,g in d.groupby('gid'):
    if g.player.nunique()>=6: units.append(('G1',str(gid),g.date.iloc[0],g))
for dt,g in d.groupby('date'):
    if g.gid.nunique()>=4: units.append(('GS',dt,dt,g))
for shape,uid,date,g in units:
    ask=g.no_ask.values; y=g.y.values.astype(int); pl=g.player.values
    lab=(g.date+' '+g.title.astype(str)+' NO '+g.no_ask.round(2).astype(str)+' gid '+g.gid.astype(str)).values
    for di in range(200):
        o=rng.permutation(len(g)); seen=set(); ch=[]
        for j in o:
            if pl[j] in seen: continue
            seen.add(pl[j]); ch.append(j)
        ch=np.array(ch); la=-np.cumsum(np.log(ask[ch])); nn=np.arange(1,len(ch)+1)
        for mk,(a,b) in MK.items():
            u=la-(a+b*nn)
            for band,(lo,hi) in BANDS.items():
                idx=np.where(u>=math.log(lo))[0]
                ok=len(idx)>0 and u[idx[0]]<=math.log(hi)
                feas.append((SEED,shape,uid,date,di,mk,band,ok))
                if not ok: continue
                j=idx[0]; sel=ch[:j+1]; pay=min(math.exp(u[j]),1000.0)
                bust=[lab[s] for s in sel if y[s]==0]
                out.append((SEED,shape,uid,date,di,mk,band,int(y[sel].all()),len(sel),pay,float(np.prod(ask[sel])),';'.join(bust[:6])))
t=pd.DataFrame(out,columns=['seed','shape','unit','date','draw','markup','band','hit','legs','pay','prod','bust']); t['imp']=1/t.pay
t.to_csv(OUT/f't1_tickets_{SEED}.csv',index=False)
pd.DataFrame(feas,columns=['seed','shape','unit','date','draw','markup','band','built']).to_csv(OUT/f't1_feas_{SEED}.csv',index=False)
print(SEED,'done',len(t),'legs',len(d),'games',d.gid.nunique(),'dates',d.date.nunique())
