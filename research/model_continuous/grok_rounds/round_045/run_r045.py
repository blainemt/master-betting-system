#!/usr/bin/env python3
"""Round 045 builds. argv[1] markup in FIT, ZERO, E010, E020, E031, E045, E068, E100, ANCH, ANCH10, ANCH10H; argv[2] seed. See PREREG.md. Paper only."""
import sys, json, numpy as np, pandas as pd, math, collections
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; OUT=H/'out'; OUT.mkdir(exist_ok=True)
MK=sys.argv[1]; SEED=int(sys.argv[2]); LN1000=math.log(1000)
d=pd.read_csv(G/'round_033'/'fills_sides.csv'); d['q']=d['prod']; d['lM']=np.log(d.M); d['nlq']=-np.log(d.q); d['K']=np.maximum(0,d.nlq-LN1000)
X=np.column_stack([np.ones(len(d))]+[d[c].values for c in ['n','maxgame','hasNHL','pairs','nlq','K']]); bK=np.linalg.lstsq(X,d.lM.values,rcond=None)[0]
s10=d[d.maxgame>=10]; X10=np.column_stack([np.ones(len(s10))]+[s10[c].values for c in ['n','maxgame','nlq','K']]); b10=np.linalg.lstsq(X10,s10.lM.values,rcond=None)[0]
e10=s10.lM.values-X10@b10; se10=np.sqrt((e10**2).sum()/(len(s10)-5))*np.sqrt(np.diag(np.linalg.inv(X10.T@X10)))
A0=math.log(2.65); N0=33.0; MG0=3.0
EV={'FIT':bK[4],'ZERO':0.0,'E010':0.010,'E020':0.020,'E031':0.031,'E045':0.045,'E068':0.068,'E100':0.100}
if MK in EV: bK=bK.copy(); bK[4]=EV[MK]
SL={'ANCH':(bK[1],bK[2]),'ANCH10':(b10[1],b10[2]),'ANCH10H':(b10[1],b10[2]+se10[2])}
def lnM(n,mg,pr,la):
    if MK in SL: bn,bm=SL[MK]; return A0+bn*(n-N0)+bm*(mg-MG0)
    return bK[0]+bK[1]*n+bK[2]*mg+bK[3]+bK[4]*pr+bK[5]*la+bK[6]*max(0.0,la-LN1000)
BANDS={20:(16,26),50:(40,64),100:(80,128),250:(200,320),500:(400,640)}
if MK in ('FIT','ZERO'):
    JOBS=[('G2',50,('BASE','PAIR','DROP2')),('G3',500,('BASE','DROP2'))]+([('G4',250,('BASE','CAP')),('G5',250,('BASE','CAP'))] if MK=='ZERO' else [])
elif MK in EV: JOBS=[('G2',50,('BASE','PAIR'))]
else: JOBS=[('G1',50,('BASE',)),('G2',50,('BASE',)),('G2',100,('BASE',)),('G1',20,('BASE',)),('G2',20,('BASE',))]
LAST='2026-12-14'; SPLIT='2026-11-18'
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S
P=S.P[S.P.date<=LAST].copy()
h1=P.date<=SPLIT; pool_ex=float((1-P[h1].y).mean()-(1-P[h1].no_ask).mean())
grps={'rung1':P.k==1,'ask_gt_93':P.no_ask>0.93}; rule={}
P['dr']=False
for nm,m in grps.items():
    ex=float((1-P[h1&m].y).mean()-(1-P[h1&m].no_ask).mean()); on=ex>pool_ex; rule[nm]={'n_first_half':int((h1&m).sum()),'excess':ex,'drop':bool(on)}
    if on: P['dr']=P.dr|(m&(P.date>SPLIT))
if SEED==45 and MK=='ZERO':
    json.dump({'pool_excess':pool_ex,'groups':rule,'second_half_dropped':int(P.dr.sum()),'second_half_legs':int((P.date>SPLIT).sum()),
               'refit10':{'n_fills':int(len(s10)),'b':[float(x) for x in b10],'se':[float(x) for x in se10]},'anch044':[float(bK[1]),float(bK[2])]},open(OUT/'rules.json','w'),indent=1)
POOL={}
for (dt,gid),gg in P.groupby(['date','gid']):
    POOL[(dt,gid)]=dict(ask=gg.no_ask.values.astype(float),y=gg.y.values,tier=gg.tier.values.astype(int),pk=(gg.gid.astype(str)+':'+gg.pn).values,dr=gg.dr.values.astype(bool))
ALL={dt:sorted(set(gg.gid)) for dt,gg in P.groupby('date')}
rng=np.random.default_rng(SEED)
def order_for(arm,Pq):
    tier=Pq['tier']; idx=np.arange(len(tier))
    base=np.concatenate([rng.permutation(idx[tier==1]),rng.permutation(idx[tier==2])])
    if arm=='DROP2': return base[~Pq['dr'][base]]
    if arm!='PAIR': return base
    pk=Pq['pk']; cnt=collections.Counter(pk); pl=[p for p in cnt if cnt[p]>=2]
    bt={p:min(tier[pk==p]) for p in pl}; pl=list(rng.permutation(pl)); pl.sort(key=lambda p:bt[p])
    first=[j for p in pl for j in idx[pk==p]]; fs=set(first)
    return np.array(first+[j for j in base if j not in fs],int)
def build_once(arm,Pq,gix,ng,lo,hi):
    ask=Pq['ask']; pk=Pq['pk']; o=order_for(arm,Pq)
    la=0.0; n=0; cg=np.zeros(ng,int); pc=collections.Counter(); pr=0; ch=[]; seen=set()
    for j in o:
        if arm=='CAP':
            if pk[j] in seen: continue
            seen.add(pk[j])
        ch.append(j); n+=1; la-=math.log(ask[j]); cg[gix[j]]+=1; pc[pk[j]]+=1
        if pc[pk[j]]==2: pr+=1
        u=la-lnM(n,cg.max(),pr,la)
        if u>=math.log(lo): return (np.array(ch),u,int(cg.max())) if u<=math.log(hi) else None
    return None
out=[]; feas=[]
for date in sorted(dt for dt in ALL if len(ALL[dt])>=3):
    ng_=len(ALL[date])
    for di in range(200):
        g2=list(rng.choice(ALL[date],2,replace=False))
        gs={'G1':g2[:1],'G2':g2,'G3':list(rng.choice(ALL[date],3,replace=False)),'G4':list(rng.choice(ALL[date],min(4,ng_),replace=False)),'G5':list(rng.choice(ALL[date],min(5,ng_),replace=False))}
        cache={}
        for b,band,arms in JOBS:
            k=int(b[1:])
            if k>=3 and ng_<max(4,k): continue
            if b not in cache:
                parts=[POOL[(date,x)] for x in gs[b]]; cache[b]=({kk:np.concatenate([p[kk] for p in parts]) for kk in parts[0]},np.concatenate([np.full(len(p['ask']),i) for i,p in enumerate(parts)]))
            Pq,gix=cache[b]; lo,hi=BANDS[band]
            for arm in arms:
                if arm=='DROP2' and date<=SPLIT: continue
                o=None
                for _ in range(30):
                    o=build_once(arm,Pq,gix,k,lo,hi)
                    if o is not None: break
                feas.append((SEED,date,di,b,band,arm,o is not None))
                if o is None: continue
                ch,u,mg=o; y=Pq['y'][ch]; npair=sum(1 for v in collections.Counter(Pq['pk'][ch]).values() if v>=2)
                out.append((SEED,date,di,b,band,arm,int(y.all()),len(ch),mg,npair,float(min(math.exp(u),1000.0)),float(Pq['ask'][ch].mean()),';'.join(Pq['pk'][ch][y==0][:6])))
t=pd.DataFrame(out,columns=['seed','date','draw','build','band','arm','hit','legs','maxgame','npairs','pay','mask','bust']); t['pnl']=t.hit*t.pay-1; t['imp']=1/t.pay
t.to_csv(OUT/f'tickets_{MK}_{SEED}.csv',index=False)
pd.DataFrame(feas,columns=['seed','date','draw','build','band','arm','built']).to_csv(OUT/f'feas_{MK}_{SEED}.csv',index=False)
print(MK,SEED,'done',len(t),flush=True)
