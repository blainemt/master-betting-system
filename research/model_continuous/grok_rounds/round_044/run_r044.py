#!/usr/bin/env python3
"""Round 044 builds. argv[1] markup in FIT, ZERO, CORRH, ANCH, ANCHQ, ANCH125; argv[2] seed (44 main, 4401-4405). See PREREG.md. Paper only."""
import sys, json, numpy as np, pandas as pd, math, collections
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; OUT=H/'out'; OUT.mkdir(exist_ok=True)
MK=sys.argv[1]; SEED=int(sys.argv[2]); LN1000=math.log(1000)
d=pd.read_csv(G/'round_033'/'fills_sides.csv'); d['q']=d['prod']; d['lM']=np.log(d.M); d['nlq']=-np.log(d.q); d['K']=np.maximum(0,d.nlq-LN1000)
X=np.column_stack([np.ones(len(d))]+[d[c].values for c in ['n','maxgame','hasNHL','pairs','nlq','K']]); bK=np.linalg.lstsq(X,d.lM.values,rcond=None)[0]
R4=d[(d.hasNHL==1)&(d.nNHL==d.n)&(d.date=='2026-11-28')]; assert len(R4)==4
N0=R4.n.mean(); MG0=R4.maxgame.mean(); Q0=R4.nlq.mean(); K0=R4.K.mean(); A0=math.log(2.65)
if MK in ('FIT','ZERO','CORRH'):
    bK=bK.copy(); bK[4]={'FIT':bK[4],'ZERO':0.0,'CORRH':0.031}[MK]
def lnM(n,mg,pr,la):
    if MK in ('ANCH','ANCH125','ANCHQ'):
        v=A0+bK[1]*(n-N0)+bK[2]*(mg-MG0)
        if MK=='ANCHQ': v+=bK[5]*(la-Q0)+bK[6]*(max(0.0,la-LN1000)-K0)
        if MK=='ANCH125': v+=math.log(1.25)
        return v
    return bK[0]+bK[1]*n+bK[2]*mg+bK[3]+bK[4]*pr+bK[5]*la+bK[6]*max(0.0,la-LN1000)
BANDS={50:(40,64),100:(80,128),250:(200,320),500:(400,640),1000:(800,1280)}
C2=[('G2',50,('BASE','PAIRLO','PAIRHI','DROP')),('G2',250,('BASE','DROP'))]
C1=[('G2',250,('BASE',)),('G10',50,('S3',)),('G10',100,('S3',)),('G10',250,('S3',))]
JOBS={'FIT':C2+C1[1:],'ZERO':C2+C1[1:]+[('G5',500,('BASE','CAP')),('G6',1000,('BASE','CAP'))],'CORRH':[('G2',50,('BASE','PAIRLO','PAIRHI'))],
      'ANCH':C1,'ANCHQ':C1,'ANCH125':C1}[MK]
LAST='2026-12-14'; SPLIT='2026-11-18'
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S
P=S.P[S.P.date<=LAST].copy()
grp=(P.series=='KXNHLAST')&(P.k==2)&(P.no_ask>=0.84)&(P.no_ask<=0.90)&P.role.isin(['TOP','D_PP'])
h1=P.date<=SPLIT; ex_g=float((1-P[h1&grp].y).mean()-(1-P[h1&grp].no_ask).mean()); ex_p=float((1-P[h1].y).mean()-(1-P[h1].no_ask).mean())
DROPON=ex_g>ex_p
P['dr']=grp&(P.date>SPLIT)&DROPON
if SEED==44 and MK=='ZERO':
    json.dump({'group_first_half_n':int((h1&grp).sum()),'group_excess':ex_g,'pool_excess':ex_p,'drop_on':bool(DROPON),'second_half_dropped_legs':int(P.dr.sum()),
               'anchor':{'n0':float(N0),'mg0':float(MG0),'nlq0':float(Q0),'K0':float(K0),'b_n':float(bK[1]),'b_mg':float(bK[2]),'b_q':float(bK[5]),'b_K':float(bK[6])}},open(OUT/'rules.json','w'),indent=1)
POOL={}
for (dt,gid),gg in P.groupby(['date','gid']):
    POOL[(dt,gid)]=dict(ask=gg.no_ask.values.astype(float),y=gg.y.values,tier=gg.tier.values.astype(int),pk=(gg.gid.astype(str)+':'+gg.pn).values,dr=gg.dr.values.astype(bool))
ALL={dt:sorted(set(gg.gid)) for dt,gg in P.groupby('date')}
rng=np.random.default_rng(SEED)
def order_for(arm,Pq):
    tier=Pq['tier']; idx=np.arange(len(tier)); ask=Pq['ask']
    base=np.concatenate([rng.permutation(idx[tier==1]),rng.permutation(idx[tier==2])])
    if arm=='DROP': return base[~Pq['dr'][base]]
    if arm not in ('PAIRLO','PAIRHI'): return base
    pk=Pq['pk']; cnt=collections.Counter(pk)
    if arm=='PAIRLO': pl=[p for p in cnt if cnt[p]>=2 and ask[pk==p].max()<=0.90]
    else: pl=[p for p in cnt if cnt[p]>=2 and ask[pk==p].max()>0.90]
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
        if arm=='S3' and cg[gix[j]]>=3: continue
        ch.append(j); n+=1; la-=math.log(ask[j]); cg[gix[j]]+=1; pc[pk[j]]+=1
        if pc[pk[j]]==2: pr+=1
        u=la-lnM(n,cg.max(),pr,la)
        if u>=math.log(lo): return (np.array(ch),u,int(cg.max())) if u<=math.log(hi) else None
    return None
out=[]; feas=[]
for date in sorted(dt for dt in ALL if len(ALL[dt])>=3):
    ng_=len(ALL[date])
    for di in range(200):
        gs={b:list(rng.choice(ALL[date],min(int(b[1:]),ng_),replace=False)) for b in ('G2','G5','G6','G10')}
        cache={}
        for b,band,arms in JOBS:
            k=int(b[1:])
            if k>=3 and ng_<max(4,k): continue
            if b not in cache:
                parts=[POOL[(date,x)] for x in gs[b]]; cache[b]=({kk:np.concatenate([p[kk] for p in parts]) for kk in parts[0]},np.concatenate([np.full(len(p['ask']),i) for i,p in enumerate(parts)]))
            Pq,gix=cache[b]; lo,hi=BANDS[band]
            for arm in arms:
                if arm=='DROP' and date<=SPLIT: continue
                o=None
                for _ in range(30):
                    o=build_once(arm,Pq,gix,k,lo,hi)
                    if o is not None: break
                feas.append((SEED,date,di,b,band,arm,o is not None))
                if o is None: continue
                ch,u,mg=o; y=Pq['y'][ch]; npair=sum(1 for v in collections.Counter(Pq['pk'][ch]).values() if v>=2)
                bust=';'.join(Pq['pk'][ch][y==0][:6])
                out.append((SEED,date,di,b,band,arm,int(y.all()),len(ch),mg,npair,float(min(math.exp(u),1000.0)),float(Pq['ask'][ch].mean()),bust))
t=pd.DataFrame(out,columns=['seed','date','draw','build','band','arm','hit','legs','maxgame','npairs','pay','mask','bust']); t['pnl']=t.hit*t.pay-1; t['imp']=1/t.pay
t.to_csv(OUT/f'tickets_{MK}_{SEED}.csv',index=False)
pd.DataFrame(feas,columns=['seed','date','draw','build','band','arm','built']).to_csv(OUT/f'feas_{MK}_{SEED}.csv',index=False)
print(MK,SEED,'done',len(t),flush=True)
