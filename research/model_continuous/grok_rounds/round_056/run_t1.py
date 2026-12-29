#!/usr/bin/env python3
"""T1 NFL receptions/yardage NO parlays, Nov 22 shape. argv seed. Paper only."""
import sys, math, numpy as np, pandas as pd
from pathlib import Path
H=Path(__file__).resolve().parent; MC=H.parent.parent; OUT=H/'out'; SEED=int(sys.argv[1])
x=pd.read_pickle(MC/'nfl_alt_dispersion_2026-12-04'/'holdout_rungs.pkl')
x=x[x.asrc!='none'].copy()
x['no_ask']=1-x.bid
x=x[(x.no_ask>=.80)&(x.no_ask<=.97)]
x['date']=x.start.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
x=x[x.date<='2026-12-14']
x['dist']=(x.no_ask-.94).abs()
x=x.sort_values('dist').drop_duplicates(['gid','pnorm'])
x['win']=(x.actual<x.thr).astype(int)
MK={'FIT':(0.2165,0.00515),'ADV':(0.2165+0.07812,0.00515+0.00255),'NONE':(0.0,0.0)}
BANDS={4:(3,5),10:(8,13),20:(16,26),50:(40,64),100:(80,125),250:(200,320),500:(400,640),1000:(800,1000)}
rng=np.random.default_rng(SEED); out=[]; feas=[]
for date,g in x.groupby('date'):
    g=g.reset_index(drop=True)
    ask=g.no_ask.values; y=g.win.values; gid=g.gid.values
    lab=(g.date+' '+g.player+' '+g.market.str.replace('player_','')+' '+g.thr.astype(str)+'+ NO '+g.no_ask.round(2).astype(str)).values
    for di in range(200):
        o=rng.permutation(len(g)); cnt={}; ch=[]
        for j in o:
            if cnt.get(gid[j],0)>=4: continue
            cnt[gid[j]]=cnt.get(gid[j],0)+1; ch.append(j)
        ch=np.array(ch); la=-np.cumsum(np.log(ask[ch])); nn=np.arange(1,len(ch)+1)
        for mk,(a,b) in MK.items():
            u=la-(a+b*nn)
            for band,(lo,hi) in BANDS.items():
                idx=np.where(u>=math.log(lo))[0]
                ok=len(idx)>0 and u[idx[0]]<=math.log(hi)
                feas.append((SEED,date,di,mk,band,ok))
                if not ok: continue
                j=idx[0]; sel=ch[:j+1]; pay=min(math.exp(u[j]),1000.0)
                bust=[lab[s] for s in sel if y[s]==0]
                out.append((SEED,date,di,mk,band,int(y[sel].all()),len(sel),len(set(gid[sel])),pay,float(np.prod(ask[sel])),';'.join(bust[:6])))
pd.DataFrame(out,columns=['seed','date','draw','markup','band','hit','legs','games','pay','prod','bust']).to_csv(OUT/f't1_tickets_{SEED}.csv',index=False)
pd.DataFrame(feas,columns=['seed','date','draw','markup','band','built']).to_csv(OUT/f't1_feas_{SEED}.csv',index=False)
print(SEED,'done',len(out),'legs',len(x),'dates',x.date.nunique(),'games',x.gid.nunique())
