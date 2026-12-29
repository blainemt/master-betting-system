#!/usr/bin/env python3
"""Round 047 builds. argv[1] in ANCH10, ANCH10H, FIT, FLAT265, ANCH10PH, ZERO, ZEROB; argv[2] seed. See PREREG.md. Paper only."""
import sys, numpy as np, pandas as pd, math, collections
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; OUT=H/'out'; OUT.mkdir(exist_ok=True)
MK=sys.argv[1]; SEED=int(sys.argv[2]); LN1000=math.log(1000)
d=pd.read_csv(G/'round_033'/'fills_sides.csv'); d['q']=d['prod']; d['lM']=np.log(d.M); d['nlq']=-np.log(d.q); d['K']=np.maximum(0,d.nlq-LN1000)
X=np.column_stack([np.ones(len(d))]+[d[c].values for c in ['n','maxgame','hasNHL','pairs','nlq','K']]); bK=np.linalg.lstsq(X,d.lM.values,rcond=None)[0]
s10=d[d.maxgame>=10]; X10=np.column_stack([np.ones(len(s10))]+[s10[c].values for c in ['n','maxgame','nlq','K']]); b10=np.linalg.lstsq(X10,s10.lM.values,rcond=None)[0]
e10=s10.lM.values-X10@b10; se10=np.sqrt((e10**2).sum()/(len(s10)-5))*np.sqrt(np.diag(np.linalg.inv(X10.T@X10)))
A0=math.log(2.65)
if MK in ('ZERO','ZEROB'): bK=bK.copy(); bK[4]=0.0
BUCKET=MK in ('ANCH10PH','ZEROB')
def lnM(n,mg,pr,la,pch):
    if MK in ('ANCH10','ANCH10PH'): v=A0+b10[1]*(n-33.0)+b10[2]*(mg-3.0)
    elif MK=='ANCH10H': v=A0+b10[1]*(n-33.0)+(b10[2]+se10[2])*(mg-3.0)
    elif MK=='FLAT265': v=A0
    else: v=bK[0]+bK[1]*n+bK[2]*mg+bK[3]+bK[4]*pr+bK[5]*la+bK[6]*max(0.0,la-LN1000)
    return v+(pch if BUCKET else 0.0)
BANDS={5:(4,6.5),50:(40,64),100:(80,128)}
JOBS={'ANCH10':[('G1',5,('BASE','PAIR')),('G2',5,('BASE',)),('G1',50,('BASE',)),('G1',100,('BASE',))],
      'ANCH10H':[('G1',5,('BASE',)),('G2',5,('BASE',))],
      'FIT':[('G1',5,('BASE',)),('G2',5,('BASE',)),('G1',50,('BASE',)),('G1',100,('BASE',))],
      'FLAT265':[('G1',5,('BASE',)),('G2',5,('BASE',)),('G1',50,('BASE',)),('G1',100,('BASE',))],
      'ANCH10PH':[('G1',5,('BASE','PAIR'))],
      'ZERO':[('G2',50,('BASE','PAIR'))],'ZEROB':[('G2',50,('BASE','PAIR'))]}[MK]
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S
P=S.P[S.P.date<='2026-12-14'].copy()
POOL={}
for (dt,gid),gg in P.groupby(['date','gid']):
    POOL[(dt,gid)]=dict(ask=gg.no_ask.values.astype(float),y=gg.y.values,tier=gg.tier.values.astype(int),pk=(gg.gid.astype(str)+':'+gg.pn).values)
ALL={dt:sorted(set(gg.gid)) for dt,gg in P.groupby('date')}
rng=np.random.default_rng(SEED)
def order_for(arm,Pq):
    tier=Pq['tier']; idx=np.arange(len(tier))
    base=np.concatenate([rng.permutation(idx[tier==1]),rng.permutation(idx[tier==2])])
    if arm!='PAIR': return base
    pk=Pq['pk']; cnt=collections.Counter(pk); pl=[p for p in cnt if cnt[p]>=2]
    bt={p:min(tier[pk==p]) for p in pl}; pl=list(rng.permutation(pl)); pl.sort(key=lambda p:bt[p])
    first=[j for p in pl for j in idx[pk==p]]; fs=set(first)
    return np.array(first+[j for j in base if j not in fs],int)
def build_once(arm,Pq,gix,ng,lo,hi):
    ask=Pq['ask']; pk=Pq['pk']; o=order_for(arm,Pq)
    la=0.0; n=0; cg=np.zeros(ng,int); pc=collections.Counter(); pmax={}; pr=0; pch=0.0; ch=[]
    for j in o:
        ch.append(j); n+=1; la-=math.log(ask[j]); cg[gix[j]]+=1; pc[pk[j]]+=1; pmax[pk[j]]=max(pmax.get(pk[j],0.0),ask[j])
        if pc[pk[j]]==2: pr+=1; pch+=0.063 if pmax[pk[j]]<=0.90 else 0.031
        u=la-lnM(n,cg.max(),pr,la,pch)
        if u>=math.log(lo): return (np.array(ch),u,int(cg.max())) if u<=math.log(hi) else None
    return None
out=[]; feas=[]
for date in sorted(dt for dt in ALL if len(ALL[dt])>=3):
    for di in range(200):
        g2=list(rng.choice(ALL[date],2,replace=False)); gs={'G1':g2[:1],'G2':g2}; cache={}
        for b,band,arms in JOBS:
            k=int(b[1:])
            if b not in cache:
                parts=[POOL[(date,x)] for x in gs[b]]; cache[b]=({kk:np.concatenate([p[kk] for p in parts]) for kk in parts[0]},np.concatenate([np.full(len(p['ask']),i) for i,p in enumerate(parts)]))
            Pq,gix=cache[b]; lo,hi=BANDS[band]
            for arm in arms:
                o=None
                for _ in range(30):
                    o=build_once(arm,Pq,gix,k,lo,hi)
                    if o is not None: break
                feas.append((SEED,date,di,b,band,arm,o is not None))
                if o is None: continue
                ch,u,mg=o; y=Pq['y'][ch]; c=collections.Counter(Pq['pk'][ch])
                out.append((SEED,date,di,b,band,arm,int(y.all()),len(ch),mg,len([1 for v in c.values() if v>=2]),float(min(math.exp(u),1000.0)),';'.join(Pq['pk'][ch][y==0][:6]),str(gs[b][0])))
t=pd.DataFrame(out,columns=['seed','date','draw','build','band','arm','hit','legs','maxgame','npairs','pay','bust','gid0']); t['pnl']=t.hit*t.pay-1; t['imp']=1/t.pay
t.to_csv(OUT/f'tickets_{MK}_{SEED}.csv',index=False)
pd.DataFrame(feas,columns=['seed','date','draw','build','band','arm','built']).to_csv(OUT/f'feas_{MK}_{SEED}.csv',index=False)
print(MK,SEED,'done',len(t),flush=True)
