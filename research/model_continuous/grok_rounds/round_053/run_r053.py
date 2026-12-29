#!/usr/bin/env python3
"""Round 053: NBA points + threes high-alt NO parlays, 2-game vs slate-wide, 10x-1000x. argv: seed. Paper only."""
import sys, numpy as np, pandas as pd, math
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; OUT=H/'out'
SEED=int(sys.argv[1])
f=pd.read_csv(G/'round_033'/'fills_sides.csv'); f=f[f.nNHL==0]
X=np.column_stack([np.ones(len(f)),f.n.values]); b=np.linalg.lstsq(X,np.log(f.M.values),rcond=None)[0]
e=np.log(f.M.values)-X@b; se=np.sqrt((e**2).sum()/(len(f)-2))*np.sqrt(np.diag(np.linalg.pinv(X.T@X)))
MK={'FIT':(b[0],b[1]),'ADV':(b[0]+se[0],b[1]+se[1]),'NONE':(0.0,0.0)}
BANDS={10:(8,13),25:(20,32),50:(40,64),100:(80,125),250:(200,320),500:(400,640),1000:(800,1000)}
d=pd.read_csv(G/'round_017'/'rows_exposed.csv')
d=d[d.series.isin(['KXNBAPTS','KXNBA3PT'])&(d.date<='2026-12-14')&(d.status=='finalized')]
d=d[(d.no_ask>=0.80)&(d.no_ask<=0.97)]
d=d[~(((d.series=='KXNBAPTS')&(d.k<=15))|((d.series=='KXNBA3PT')&(d.k<=2)))]
d=d.drop_duplicates('ticker')
d['player']=d.ticker.str.rsplit('-',n=1).str[0]
POOL={dt:{g:gg for g,gg in gg0.groupby('gid')} for dt,gg0 in d.groupby('date')}
rng=np.random.default_rng(SEED)
out=[]; feas=[]
for dt in sorted(POOL):
    games=[g for g,gg in POOL[dt].items() if gg.player.nunique()>=1]
    if len(games)<4: continue
    for shape in ['G2','GS']:
        for di in range(200):
            gs=list(rng.choice(games,2,replace=False)) if shape=='G2' else games
            legs=pd.concat([POOL[dt][g] for g in gs])
            legs=legs.iloc[rng.permutation(len(legs))].drop_duplicates('player')
            ask=legs.no_ask.values; y=legs.y.values.astype(int); la=-np.cumsum(np.log(ask)); nn=np.arange(1,len(ask)+1)
            for mk,(a,bb) in MK.items():
                lM=a+bb*nn; u=la-lM
                for band,(lo,hi) in BANDS.items():
                    idx=np.where(u>=math.log(lo))[0]
                    if len(idx)==0: feas.append((SEED,dt,shape,di,mk,band,False)); continue
                    j=idx[0]
                    if u[j]>math.log(hi): feas.append((SEED,dt,shape,di,mk,band,False)); continue
                    feas.append((SEED,dt,shape,di,mk,band,True))
                    pay=min(math.exp(u[j]),1000.0)
                    bust=legs.iloc[:j+1][y[:j+1]==0]
                    out.append((SEED,dt,shape,di,mk,band,int(y[:j+1].all()),j+1,pay,float(np.prod(ask[:j+1])),';'.join(f"{g}:{p}:{int(k)}" for g,p,k in zip(bust.gid,bust.player,bust.k))[:400]))
t=pd.DataFrame(out,columns=['seed','date','shape','draw','markup','band','hit','legs','pay','prod','bust']); t['pnl']=t.hit*t.pay-1; t['imp']=1/t.pay
t.to_csv(OUT/f'tickets_{SEED}.csv',index=False)
pd.DataFrame(feas,columns=['seed','date','shape','draw','markup','band','built']).to_csv(OUT/f'feas_{SEED}.csv',index=False)
print(SEED,'done',len(t),'markup non-NHL fills',len(f),'a',round(b[0],4),'b',round(b[1],5),'se',np.round(se,5),flush=True)
