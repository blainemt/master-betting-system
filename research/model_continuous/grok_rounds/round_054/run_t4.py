#!/usr/bin/env python3
"""T4 NCAAB alt spread/total NO: pool + slate-wide parlays. argv seed (0 = pool only)."""
import sys, math, numpy as np, pandas as pd
from pathlib import Path
H=Path(__file__).resolve().parent; OUT=H/'out'; SEED=int(sys.argv[1])
d=pd.read_parquet('/workspace/master-betting/research/ncaab/capture/settled_last_pretip.parquet')
d=d[d.series.isin(['KXNCAAMBSPREAD','KXNCAAMBTOTAL'])].copy()
d['ev']=d.ticker.str.split('-').str[1]; d['date']=pd.to_datetime(d.ev.str[:7],format='%y%b%d').dt.strftime('%Y-%m-%d')
d=d[d.date<='2026-12-14']
d['ymid']=(d.ya+d.yb)/2
main=d.loc[(d.ymid-.5).abs().groupby([d.game_id,d.series]).idxmin(),['game_id','series','strike']].rename(columns={'strike':'main'})
d=d.merge(main,on=['game_id','series'],how='left')
d['alt']=np.where(d.series=='KXNCAAMBSPREAD',d.strike>=d.main+6.5,d.strike>=d.main+10)
d['no_ask']=pd.to_numeric(d.na,errors='coerce'); d['strike']=pd.to_numeric(d.strike); d['main']=pd.to_numeric(d.main); d['y_no']=1-d.outcome
d.to_csv(OUT/'t4_all.csv',index=False)
if SEED==0: print(d.groupby('series').size().to_dict(), 'games', d.game_id.nunique()); raise SystemExit
P=d[d.alt&(d.no_ask>=.80)&(d.no_ask<=.97)].drop_duplicates('ticker')
MK={'FIT':(0.2165,0.00515),'ADV':(0.2165+0.07812,0.00515+0.00255),'NONE':(0.0,0.0)}
BANDS={10:(8,13),20:(16,26),50:(40,64)}
rng=np.random.default_rng(SEED); out=[]; feas=[]
for dt,g in P.groupby('date'):
    if g.game_id.nunique()<4: continue
    for di in range(200):
        gg=g.iloc[rng.permutation(len(g))].drop_duplicates('game_id')
        ask=gg.no_ask.values; y=gg.y_no.values.astype(int)
        la=-np.cumsum(np.log(ask)); nn=np.arange(1,len(gg)+1)
        for mk,(a,b) in MK.items():
            u=la-(a+b*nn)
            for band,(lo,hi) in BANDS.items():
                idx=np.where(u>=math.log(lo))[0]
                ok=len(idx)>0 and u[idx[0]]<=math.log(hi)
                feas.append((SEED,dt,di,mk,band,ok))
                if not ok: continue
                j=idx[0]; sel=gg.iloc[:j+1]; pay=min(math.exp(u[j]),1000.0)
                bust=[f"{r.date} {r.ticker} NO {r.no_ask:.2f}" for r in sel.itertuples() if r.y_no==0]
                out.append((SEED,dt,di,mk,band,int(y[:j+1].all()),j+1,pay,float(np.prod(ask[:j+1])),';'.join(bust[:6])))
t=pd.DataFrame(out,columns=['seed','date','draw','markup','band','hit','legs','pay','prod','bust']); t['imp']=1/t.pay
t.to_csv(OUT/f't4_tickets_{SEED}.csv',index=False)
pd.DataFrame(feas,columns=['seed','date','draw','markup','band','built']).to_csv(OUT/f't4_feas_{SEED}.csv',index=False)
print(SEED,'done',len(t))
