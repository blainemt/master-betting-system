#!/usr/bin/env python3
"""Round 043 builds. argv[1] markup in FIT, ZERO, CORRH, CORR, FLAT265, FLAT331; argv[2] seed (43 main, 4301-4305 extra).
One process = one markup x one seed. See PREREG.md. Paper only: reads in-repo grok_rounds files only, no quotes, no network."""
import sys, json, numpy as np, pandas as pd, math, collections
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; OUT=H/'out'; OUT.mkdir(exist_ok=True)
MK=sys.argv[1]; SEED=int(sys.argv[2])
d=pd.read_csv(G/'round_033'/'fills_sides.csv'); d['q']=d['prod']; d['lM']=np.log(d.M); d['nlq']=-np.log(d.q); d['K']=np.maximum(0,d.nlq-math.log(1000))
X=np.column_stack([np.ones(len(d))]+[d[c].values for c in ['n','maxgame','hasNHL','pairs','nlq','K']]); bK=np.linalg.lstsq(X,d.lM.values,rcond=None)[0]
FLAT={'FLAT265':math.log(2.65),'FLAT331':math.log(2.65*1.25)}.get(MK)
if FLAT is None:
    E={'FIT':bK[4],'ZERO':0.0,'CORR':math.log(1.070),'CORRH':0.031}[MK]; bK=bK.copy(); bK[4]=E
LN1000=math.log(1000)
def lnM(n,mg,pr,la):
    if FLAT is not None: return FLAT
    return bK[0]+bK[1]*n+bK[2]*mg+bK[3]+bK[4]*pr+bK[5]*la+bK[6]*max(0.0,la-LN1000)
BANDS={50:(40,64),100:(80,128),250:(200,320),500:(400,640),1000:(800,1280)}
C1=[('G3',100,('BASE','CAP')),('G4',250,('BASE','CAP')),('G5',500,('BASE','CAP')),('G6',1000,('BASE','CAP'))]
C25=[('G2',50,('BASE','PAIRLO','LOW','AVOID')),('G2',100,('BASE','PAIRLO','LOW','AVOID')),('G2',250,('BASE','AVOID'))]
JOBS={'FIT':C1+C25,'ZERO':C1+C25,'CORRH':C1+C25,'CORR':C1,'FLAT265':[('G2',250,('BASE',))],'FLAT331':[('G2',250,('BASE',))]}[MK]
LAST='2026-12-14'; SPLIT='2026-11-18'
KILL=['Mitch Marner: 2+','Macklin Celebrini: 2+','Robert Thomas: 2+','Jackson LaCombe: 2+','Shayne Gostisbehere: 2+']
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S
P=S.P[S.P.date<=LAST].copy(); P['hm']=(P.team==P.home).astype(int)
# repeat-killer avoidance states learned on first half only (dates <= SPLIT); applied to second-half dates only
F1=P[(P.date<=SPLIT)&P.title.isin(KILL)]; AV=set(); rows=[]
for (tt,s),g in F1.groupby(['title','hm']):
    br=1-g.y.mean(); imp=1-g.no_ask.mean(); bad=len(g)>=2 and br>imp
    rows.append((tt,"home" if s else "away",int(len(g)),round(float(br),3),round(float(imp),3),bool(bad)))
    if bad: AV.add((tt,s))
P['av']=[(t,s) in AV and dt>SPLIT for t,s,dt in zip(P.title,P.hm,P.date)]
if SEED==43 and MK=='ZERO':
    json.dump({'rule_rows':rows,'avoid':[list(x) for x in AV],'home_share':float(P.hm.mean()),'second_half_avoided_legs':int(P.av.sum())},open(OUT/'avoid_rule.json','w'),indent=1)
POOL={}
for (dt,gid),gg in P.groupby(['date','gid']):
    POOL[(dt,gid)]=dict(ask=gg.no_ask.values.astype(float),y=gg.y.values,tier=gg.tier.values.astype(int),pk=(gg.gid.astype(str)+':'+gg.pn).values,av=gg.av.values.astype(bool))
ALL={dt:sorted(set(gg.gid)) for dt,gg in P.groupby('date')}
rng=np.random.default_rng(SEED)
def order_for(arm,Pq):
    tier=Pq['tier']; idx=np.arange(len(tier)); ask=Pq['ask']
    if arm=='LOW': return idx[np.lexsort((rng.random(len(idx)),ask))]
    base=np.concatenate([rng.permutation(idx[tier==1]),rng.permutation(idx[tier==2])])
    if arm=='AVOID': return base[~Pq['av'][base]]
    if arm!='PAIRLO': return base
    pk=Pq['pk']; cnt=collections.Counter(pk)
    pl=[p for p in cnt if cnt[p]>=2 and ask[pk==p].max()<=0.90]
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
        if u>=math.log(lo): return (np.array(ch),u) if u<=math.log(hi) else None
    return None
out=[]; feas=[]
for date in sorted(dt for dt in ALL if len(ALL[dt])>=3):
    ng_=len(ALL[date])
    for di in range(200):
        gs={b:list(rng.choice(ALL[date],min(int(b[1]),ng_),replace=False)) for b in ('G2','G3','G4','G5','G6')}
        cache={}
        for b,band,arms in JOBS:
            k=int(b[1])
            if k>=3 and ng_<max(4,k): continue
            if b not in cache:
                parts=[POOL[(date,x)] for x in gs[b]]; cache[b]=({kk:np.concatenate([p[kk] for p in parts]) for kk in parts[0]},np.concatenate([np.full(len(p['ask']),i) for i,p in enumerate(parts)]))
            Pq,gix=cache[b]; lo,hi=BANDS[band]; anyav=bool(Pq['av'].any())
            for arm in arms:
                if arm=='AVOID' and date<=SPLIT: continue
                o=None
                for _ in range(30):
                    o=build_once(arm,Pq,gix,k,lo,hi)
                    if o is not None: break
                feas.append((SEED,date,di,b,band,arm,o is not None,anyav))
                if o is None: continue
                ch,u=o; y=Pq['y'][ch]; npair=sum(1 for v in collections.Counter(Pq['pk'][ch]).values() if v>=2)
                bust=';'.join(Pq['pk'][ch][y==0][:6])
                out.append((SEED,date,di,b,band,arm,int(y.all()),len(ch),npair,float(min(math.exp(u),1000.0)),float(Pq['ask'][ch].mean()),anyav,bust))
t=pd.DataFrame(out,columns=['seed','date','draw','build','band','arm','hit','legs','npairs','pay','mask','anyav','bust']); t['pnl']=t.hit*t.pay-1; t['imp']=1/t.pay
t.to_csv(OUT/f'tickets_{MK}_{SEED}.csv',index=False)
pd.DataFrame(feas,columns=['seed','date','draw','build','band','arm','built','anyav']).to_csv(OUT/f'feas_{MK}_{SEED}.csv',index=False)
print(MK,SEED,'done',len(t),flush=True)
