#!/usr/bin/env python3
"""Round 049 builds. argv[1] in ANCH10, ANCH10H, ZERO; argv[2] seed. See PREREG.md. Paper only."""
import sys, numpy as np, pandas as pd, math, collections
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; OUT=H/'out'; OUT.mkdir(exist_ok=True)
MK=sys.argv[1]; SEED=int(sys.argv[2]); LN1000=math.log(1000)
d=pd.read_csv(G/'round_033'/'fills_sides.csv'); d['q']=d['prod']; d['lM']=np.log(d.M); d['nlq']=-np.log(d.q); d['K']=np.maximum(0,d.nlq-LN1000)
X=np.column_stack([np.ones(len(d))]+[d[c].values for c in ['n','maxgame','hasNHL','pairs','nlq','K']]); bK=np.linalg.lstsq(X,d.lM.values,rcond=None)[0]; bK[4]=0.0
s10=d[d.maxgame>=10]; X10=np.column_stack([np.ones(len(s10))]+[s10[c].values for c in ['n','maxgame','nlq','K']]); b10=np.linalg.lstsq(X10,s10.lM.values,rcond=None)[0]
e10=s10.lM.values-X10@b10; se10=np.sqrt((e10**2).sum()/(len(s10)-5))*np.sqrt(np.diag(np.linalg.pinv(X10.T@X10)))
A0=math.log(2.65)
def lnM(n,mg,pr,la):
    if MK=='ANCH10': return A0+b10[1]*(n-33.0)+b10[2]*(mg-3.0)
    if MK=='ANCH10H': return A0+b10[1]*(n-33.0)+(b10[2]+se10[2])*(mg-3.0)
    return bK[0]+bK[1]*n+bK[2]*mg+bK[3]+bK[4]*pr+bK[5]*la+bK[6]*max(0.0,la-LN1000)
BANDS={100:(80,128),250:(200,320),500:(400,640),1000:(800,1280)}
JOBS=[('G3',500),('G4',1000),('G2',100),('G3',100),('G2',250),('G3',250)]
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S
P=S.P[(S.P.date<='2026-12-14')].copy()
POOL={}
for (dt,gid),gg in P.groupby(['date','gid']):
    POOL[(dt,gid)]=dict(ask=gg.no_ask.values.astype(float),y=gg.y.values,tier=gg.tier.values.astype(int),pk=(gg.gid.astype(str)+':'+gg.pn).values)
ALL={dt:sorted(set(gg.gid)) for dt,gg in P.groupby('date')}
rng=np.random.default_rng(SEED)
def build_once(Pq,gix,ng,lo,hi):
    ask=Pq['ask']; tier=Pq['tier']; idx=np.arange(len(tier)); o=np.concatenate([rng.permutation(idx[tier==1]),rng.permutation(idx[tier==2])])
    la=0.0; n=0; cg=np.zeros(ng,int); ch=[]
    for j in o:
        ch.append(j); n+=1; la-=math.log(ask[j]); cg[gix[j]]+=1
        u=la-lnM(n,cg.max(),0,la)
        if u>=math.log(lo): return (np.array(ch),u,int(cg.max())) if u<=math.log(hi) else None
    return None
out=[]; feas=[]
for date in sorted(dt for dt in ALL if len(ALL[dt])>=6):
    for di in range(200):
        gs={b:list(rng.choice(ALL[date],int(b[1:]),replace=False)) for b in ('G2','G3','G4')}; cache={}
        for b,band in JOBS:
            k=int(b[1:])
            if b not in cache:
                parts=[POOL[(date,x)] for x in gs[b]]; cache[b]=({kk:np.concatenate([p[kk] for p in parts]) for kk in parts[0]},np.concatenate([np.full(len(p['ask']),i) for i,p in enumerate(parts)]))
            Pq,gix=cache[b]; lo,hi=BANDS[band]; o=None
            for _ in range(30):
                o=build_once(Pq,gix,k,lo,hi)
                if o is not None: break
            feas.append((SEED,date,di,b,band,o is not None))
            if o is None: continue
            ch,u,mg=o; y=Pq['y'][ch]
            out.append((SEED,date,di,b,band,int(y.all()),len(ch),mg,float(min(math.exp(u),1000.0)),';'.join(Pq['pk'][ch][y==0][:6])))
t=pd.DataFrame(out,columns=['seed','date','draw','build','band','hit','legs','maxgame','pay','bust']); t['pnl']=t.hit*t.pay-1; t['imp']=1/t.pay
t.to_csv(OUT/f'tickets_{MK}_{SEED}.csv',index=False)
pd.DataFrame(feas,columns=['seed','date','draw','build','band','built']).to_csv(OUT/f'feas_{MK}_{SEED}.csv',index=False)
print(MK,SEED,'done',len(t),flush=True)
