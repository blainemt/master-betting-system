#!/usr/bin/env python3
"""T1 team-total NO parlays. argv seed. Paper only."""
import sys, math, numpy as np, pandas as pd, glob
from pathlib import Path
H=Path(__file__).resolve().parent; R=H.parents[2]; OUT=H/'out'; SEED=int(sys.argv[1])
d=pd.read_parquet(R/'ncaab/capture/settled_last_pretip.parquet')
t=d[d.series=='KXNCAAMBTEAMTOTAL'].copy()
for c in ['na','strike']: t[c]=pd.to_numeric(t[c],errors='coerce')
t['no_ask']=t.na; t['win']=(1-t.outcome).astype(int)
t['date']=pd.to_datetime(t.observed_at,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
# date from ticker code is the game date; use it
MON={'DEC':12}
t['gd']=t.ticker.str.split('-').str[1].str[:7]
t['date']='2026-12-'+t.gd.str[5:7]
t=t[t.date<='2026-12-14']
t=t[(t.no_ask>=.80)&(t.no_ask<=.97)].copy()
t['team']=t.ticker.str.rsplit('-',n=1).str[1].str.replace(r'[\d.]+$','',regex=True)
t['dist']=(t.no_ask-.90).abs()
t=t.sort_values('dist').drop_duplicates(['game_id','team'])
MK={'FIT':(0.2165,0.00515),'ADV':(0.2165+0.07812,0.00515+0.00255),'NONE':(0.0,0.0)}
BANDS={10:(8,13),20:(16,26),50:(40,64),100:(80,125),250:(200,320),500:(400,640),1000:(800,1000)}
rng=np.random.default_rng(SEED); out=[]; feas=[]
for date,g in t.groupby('date'):
    g=g.reset_index(drop=True)
    ask=g.no_ask.values; y=g.win.values; gid=g.game_id.values
    lab=(g.date+' '+g.team+' over '+g.strike.astype(str)+' NO '+g.no_ask.round(2).astype(str)).values
    for di in range(200):
        o=rng.permutation(len(g)); cnt={}; ch=[]
        for j in o:
            if cnt.get(gid[j],0)>=2: continue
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
t.to_csv(OUT/'pool_ncaab_tt.csv',index=False)
print(SEED,'done',len(out),'legs',len(t),'dates',t.date.nunique(),'games',t.game_id.nunique())
