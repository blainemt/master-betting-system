#!/usr/bin/env python3
"""Round 052: rebuild round 050 2-game 50x tickets with chosen legs recorded. argv: markup seed. Paper only."""
import sys, numpy as np, pandas as pd, math
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; OUT=H/'out'
MK=sys.argv[1]; SEED=int(sys.argv[2]); LN1000=math.log(1000)
d=pd.read_csv(G/'round_033'/'fills_sides.csv'); d['nlq']=-np.log(d['prod']); d['K']=np.maximum(0,d.nlq-LN1000); d['lM']=np.log(d.M)
s10=d[d.maxgame>=10]; X10=np.column_stack([np.ones(len(s10))]+[s10[c].values for c in ['n','maxgame','nlq','K']]); b10=np.linalg.lstsq(X10,s10.lM.values,rcond=None)[0]
e10=s10.lM.values-X10@b10; se10=np.sqrt((e10**2).sum()/(len(s10)-5))*np.sqrt(np.diag(np.linalg.pinv(X10.T@X10)))
A0=math.log(2.65); bm=b10[2]+(se10[2] if MK=='ANCH10H' else 0.0)
def lnM(n,mg): return A0+b10[1]*(n-33.0)+bm*(mg-3.0)
LO,HI=40,64
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S
P=S.P[S.P.date<='2026-12-14'].copy()
POOL={}
for (dt,gid),gg in P.groupby(['date','gid']):
    POOL[(dt,gid)]=dict(ask=gg.no_ask.values.astype(float),y=gg.y.values,tier=gg.tier.values.astype(int),pk=(gg.gid.astype(str)+':'+gg.pn).values,
        rk=(gg.series.str.replace('KXNHL','')+' '+gg.k.astype(int).astype(str)).values)
ALL={dt:sorted(set(gg.gid)) for dt,gg in P.groupby('date')}
rng=np.random.default_rng(SEED)
def build_once(Pq,gix,ng):
    ask=Pq['ask']; tier=Pq['tier']; idx=np.arange(len(tier)); o=np.concatenate([rng.permutation(idx[tier==1]),rng.permutation(idx[tier==2])])
    la=0.0; n=0; cg=np.zeros(ng,int); ch=[]
    for j in o:
        ch.append(j); n+=1; la-=math.log(ask[j]); cg[gix[j]]+=1
        u=la-lnM(n,cg.max())
        if u>=math.log(LO): return (np.array(ch),u,int(cg.max())) if u<=math.log(HI) else None
    return None
out=[]; legs=[]
for date in sorted(dt for dt in ALL if len(ALL[dt])>=6):
    for di in range(200):
        gs=list(rng.choice(ALL[date],2,replace=False))
        parts=[POOL[(date,x)] for x in gs]; Pq={kk:np.concatenate([p[kk] for p in parts]) for kk in parts[0]}; gix=np.concatenate([np.full(len(p['ask']),i) for i,p in enumerate(parts)])
        o=None
        for _ in range(30):
            o=build_once(Pq,gix,2)
            if o is not None: break
        if o is None: continue
        ch,u,mg=o; y=Pq['y'][ch]
        tid=len(out)
        out.append((SEED,date,di,int(y.all()),len(ch),mg,float(min(math.exp(u),1000.0))))
        for j in ch: legs.append((tid,date,Pq['pk'][j],Pq['rk'][j],float(Pq['ask'][j]),int(Pq['y'][j])))
t=pd.DataFrame(out,columns=['seed','date','draw','hit','legs','maxgame','pay']); t['pnl']=t.hit*t.pay-1; t['imp']=1/t.pay
ref=pd.read_csv(G/'round_050'/'out'/f'tickets_{MK}_{SEED}.csv')
same=len(ref)==len(t) and np.allclose(ref.pay.values,t.pay.values) and (ref.hit.values==t.hit.values).all() and (ref.draw.values==t.draw.values).all()
t.to_csv(OUT/f'tickets_{MK}_{SEED}.csv',index=False)
pd.DataFrame(legs,columns=['tid','date','pk','rk','ask','y']).to_csv(OUT/f'legs_{MK}_{SEED}.csv',index=False)
print(MK,SEED,'rows',len(t),'identical to round 050:',same,flush=True)
