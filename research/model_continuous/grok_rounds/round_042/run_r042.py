#!/usr/bin/env python3
"""Round 042 builds under one markup (argv[1] in FIT, ZERO, CORR, CORRH); argv[2] 'seeds' to also run 4201-4205. See PREREG.md. Paper only."""
import sys, numpy as np, pandas as pd, math, collections
from pathlib import Path
from multiprocessing import Pool
H=Path(__file__).resolve().parent; G=H.parent
MK=sys.argv[1]; DO_SEEDS=len(sys.argv)>2 and sys.argv[2]=='seeds'
d=pd.read_csv(G/'round_033'/'fills_sides.csv'); d['q']=d['prod']; d['lM']=np.log(d.M); d['nlq']=-np.log(d.q); d['K']=np.maximum(0,d.nlq-math.log(1000))
X=np.column_stack([np.ones(len(d))]+[d[c].values for c in ['n','maxgame','hasNHL','pairs','nlq','K']]); bK=np.linalg.lstsq(X,d.lM.values,rcond=None)[0]
E={'FIT':bK[4],'ZERO':0.0,'CORR':math.log(1.070),'CORRH':0.031}[MK]; bK=bK.copy(); bK[4]=E
LN1000=math.log(1000)
def lnM(n,mg,pr,la): return bK[0]+bK[1]*n+bK[2]*mg+bK[3]+bK[4]*pr+bK[5]*la+bK[6]*max(0.0,la-LN1000)
BANDS={50:(40,64),100:(80,128),250:(200,320),500:(400,640),1000:(800,1280)}
JOBS=[('G3',500),('G3',1000),('G2',50),('G2',100),('G2',250)]; ARMS=('BASE','CAP')
POOL=None; ALL=None
def setup():
    sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
    import sig028 as S
    P=S.P; POOL={}
    for (dt,gid),gg in P.groupby(['date','gid']):
        POOL[(dt,gid)]=dict(ask=gg.no_ask.values.astype(float),y=gg.y.values,tier=gg.tier.values.astype(int),pk=(gg.gid+':'+gg.pn).values)
    return POOL,{dt:sorted(set(gg.gid)) for dt,gg in P.groupby('date')}
def simulate(seed):
    global POOL,ALL
    if POOL is None: POOL,ALL=setup()
    rng=np.random.default_rng(seed); out=[]; feas=[]
    def order_for(arm,Pq):
        tier=Pq['tier']; pk=Pq['pk']; idx=np.arange(len(tier))
        return np.concatenate([rng.permutation(idx[tier==1]),rng.permutation(idx[tier==2])])
        cnt=collections.Counter(pk); pl=[p for p in cnt if cnt[p]>=2]
        bt={p:min(tier[pk==p]) for p in pl}; pl=list(rng.permutation(pl)); pl.sort(key=lambda p:bt[p])
        first=[j for p in pl for j in idx[pk==p]]; fs=set(first); rest=np.array([j for j in idx if j not in fs],int)
        r1=rng.permutation(rest[tier[rest]==1]) if len(rest) else rest; r2=rng.permutation(rest[tier[rest]==2]) if len(rest) else rest
        return np.concatenate([np.array(first,int),r1,r2]).astype(int)
    def build_once(arm,Pq,gix,ng,lo,hi):
        ask=Pq['ask']; pk=Pq['pk']; o=order_for(arm,Pq)
        la=0.0; n=0; cg=np.zeros(ng,int); pc=collections.Counter(); pr=0; ch=[]
        seen=set()
        for j in o:
            if arm=='CAP':
                if pk[j] in seen: continue
                seen.add(pk[j])
            ch.append(j); n+=1; la-=math.log(ask[j]); cg[gix[j]]+=1; pc[pk[j]]+=1
            if pc[pk[j]]==2: pr+=1
            u=la-lnM(n,cg.max(),pr,la)
            if u>=math.log(lo): return (np.array(ch),u) if u<=math.log(hi) else None
        return None
    for date in sorted(dt for dt in ALL if len(ALL[dt])>=3):
        ng_=len(ALL[date])
        for di in range(200):
            gs={'G2':list(rng.choice(ALL[date],2,replace=False)),'G3':list(rng.choice(ALL[date],3,replace=False))}
            cache={}
            for b,band in JOBS:
                if b=='G3' and ng_<4: continue
                sl=gs[b]
                if b not in cache:
                    parts=[POOL[(date,x)] for x in sl]; cache[b]=({k:np.concatenate([p[k] for p in parts]) for k in parts[0]},np.concatenate([np.full(len(p['ask']),i) for i,p in enumerate(parts)]))
                Pq,gix=cache[b]; lo,hi=BANDS[band]
                for arm in ARMS:
                    o=None
                    for _ in range(30):
                        o=build_once(arm,Pq,gix,len(sl),lo,hi)
                        if o is not None: break
                    feas.append((seed,date,di,b,band,arm,o is not None))
                    if o is None: continue
                    ch,u=o; y=Pq['y'][ch]; npair=sum(1 for v in collections.Counter(Pq['pk'][ch]).values() if v>=2)
                    out.append((seed,date,di,b,band,arm,int(y.all()),len(ch),npair,float(min(math.exp(u),1000.0))))
    t=pd.DataFrame(out,columns=['seed','date','draw','build','band','arm','hit','legs','npairs','pay']); t['pnl']=t.hit*t.pay-1; t['imp']=1/t.pay
    return t,pd.DataFrame(feas,columns=['seed','date','draw','build','band','arm','built'])
if __name__=='__main__':
    print(MK,'pairs coef',round(E,4),'coefs',np.round(bK,4),flush=True)
    t,F=simulate(42); t.to_csv(H/f'tickets_{MK}.csv',index=False); F.to_csv(H/f'feas_{MK}.csv',index=False); print('main done',len(t),flush=True)
    if DO_SEEDS:
        with Pool(3) as pp_: res=pp_.map(simulate,list(range(4201,4206)))
        pd.concat([x[0] for x in res]).to_csv(H/f'seed_tickets_{MK}.csv',index=False); print('seeds done',flush=True)
