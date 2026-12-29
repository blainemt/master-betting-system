#!/usr/bin/env python3
"""T3 single-game NBA all-NO stacks. argv seed. Paper only."""
import sys, math, numpy as np, pandas as pd
from pathlib import Path
H=Path(__file__).resolve().parent; OUT=H/'out'; SEED=int(sys.argv[1])
A=pd.read_csv(OUT/'t3_pool_all.csv')
A=A[A.result.isin(['yes','no'])&(A.no_ask>=.80)&(A.no_ask<=.97)].copy()
A['thr']=A.k+0.5
A=A[~(((A.series=='KXNBAPTS')&(A.thr<=15))|((A.series=='KXNBA3PT')&(A.thr<=2)))]
A['y']=(A.result=='no').astype(int)
A['pk']=A.player.astype(str)
MK={'FIT':(0.2165,0.00515),'ADV':(0.2165+0.07812,0.00515+0.00255),'NONE':(0.0,0.0)}
BANDS={10:(8,13),20:(16,26),50:(40,64)}
rng=np.random.default_rng(SEED); out=[]; feas=[]
for arm,ss in [('MIX',['KXNBAPTS','KXNBA3PT','KXNBAAST','KXNBAREB']),('PT3',['KXNBAPTS','KXNBA3PT'])]:
    P=A[A.series.isin(ss)]
    for gk,g in P.groupby('game_key'):
        if len(g)<8: continue
        ask=g.no_ask.values; y=g.y.values; key=(g.pk+'|'+g.series).values
        lab=(g.game_date_pt.astype(str)+' '+g.series.str.replace('KXNBA','')+' '+g.player.astype(str)+' '+g.thr.astype(str)+' NO '+g.no_ask.round(2).astype(str)).values
        date=g.game_date_pt.iloc[0]
        for di in range(200):
            o=rng.permutation(len(g)); seen=set(); ch=[]
            for j in o:
                if key[j] in seen: continue
                seen.add(key[j]); ch.append(j)
            ch=np.array(ch); la=-np.cumsum(np.log(ask[ch])); nn=np.arange(1,len(ch)+1)
            for mk,(a,b) in MK.items():
                u=la-(a+b*nn)
                for band,(lo,hi) in BANDS.items():
                    idx=np.where(u>=math.log(lo))[0]
                    ok=len(idx)>0 and u[idx[0]]<=math.log(hi)
                    feas.append((SEED,arm,gk,date,di,mk,band,ok))
                    if not ok: continue
                    j=idx[0]; sel=ch[:j+1]; pay=min(math.exp(u[j]),1000.0)
                    bust=[lab[s] for s in sel if y[s]==0]
                    out.append((SEED,arm,gk,date,di,mk,band,int(y[sel].all()),len(sel),pay,float(np.prod(ask[sel])),';'.join(bust[:6])))
pd.DataFrame(out,columns=['seed','arm','game','date','draw','markup','band','hit','legs','pay','prod','bust']).assign(imp=lambda t:1/t.pay).to_csv(OUT/f't3_tickets_{SEED}.csv',index=False)
pd.DataFrame(feas,columns=['seed','arm','game','date','draw','markup','band','built']).to_csv(OUT/f't3_feas_{SEED}.csv',index=False)
print(SEED,'done',len(out))
