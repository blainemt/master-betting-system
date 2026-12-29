#!/usr/bin/env python3
"""Round 036 runner. See PREREG.md. Paper only, read-only inputs."""
import sys, numpy as np, pandas as pd, math, json, collections
from pathlib import Path
from multiprocessing import Pool
H=Path(__file__).resolve().parent; G=H.parent
NB=2000; L=[]; J={}
def pct(x,q):
    x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
# ---------- Part 1
d=pd.read_csv(G/'round_033'/'fills_sides.csv'); d['q']=d['prod']; d['lM']=np.log(d.M); d['nlq']=-np.log(d.q)
d['K']=np.maximum(0,d.nlq-math.log(1000))
fd=np.array(sorted(d.date.unique())); byd={k:np.flatnonzero(d.date.values==k) for k in fd}; rng=np.random.default_rng(3636)
BI=[np.concatenate([byd[k] for k in rng.choice(fd,len(fd))]) for _ in range(NB)]
def fit(cols,mask=None):
    X=np.column_stack([np.ones(len(d))]+[d[c].values for c in cols]); y=d.lM.values
    m=np.ones(len(d),bool) if mask is None else mask
    b=np.linalg.lstsq(X[m],y[m],rcond=None)[0]; B=[]
    for ii in BI:
        ii=ii[m[ii]]; B.append(np.linalg.lstsq(X[ii],y[ii],rcond=None)[0])
    B=np.array(B); return b,np.percentile(B,2.5,0),np.percentile(B,97.5,0)
base=['n','maxgame','hasNHL','pairs']
bS,loS,hiS=fit(base+['nlq']); bK,loK,hiK=fit(base+['nlq','K']); b32,_,_=fit(base); bu,_,_=fit(base,(d.px>0.001001).values)
for lab,(b,lo,hi),names in [('SMOOTH',(bS,loS,hiS),['const']+base+['g(-ln q)']),('SMOOTH+KINK',(bK,loK,hiK),['const']+base+['g(-ln q)','h kink'])]:
    L.append(f'## {lab} (OLS ln M, 236 fills, date-clustered CI)')
    for c_,bb,l_,h_ in zip(names,b,lo,hi): L.append(f'  {c_:9s} {bb:+.4f} [{l_:+.4f}, {h_:+.4f}]')
    J[lab]=dict(b=list(map(float,b)),lo=list(map(float,lo)),hi=list(map(float,hi)))
KINK=bool(loK[-1]>0 or hiK[-1]<0)
L.append(f'Kink at q=0.001: h {bK[-1]:+.3f} [{loK[-1]:+.3f}, {hiK[-1]:+.3f}] -> {"KINK" if KINK else "NO KINK"}')
res=d.lM-np.column_stack([np.ones(len(d))]+[d[c] for c in base+['nlq']])@bS
L.append('Residual mean by q bin (SMOOTH): '+'; '.join(f'{lab_} n{int(m_.sum())} {res[m_].mean():+.3f}' for lab_,m_ in [('q<0.0005',d.q<0.0005),('0.0005-0.001',(d.q>=0.0005)&(d.q<0.001)),('0.001-0.002',(d.q>=0.001)&(d.q<0.002)),('0.002-0.01',(d.q>=0.002)&(d.q<0.01)),('>=0.01',d.q>=0.01)]))
def lnM_S(n,mg,pr,lask,b=bS): return b[0]+b[1]*n+b[2]*mg+b[3]+b[4]*pr+b[5]*lask
def reprice(s,kind):
    n=s.legs.values; mg=s.maxgame.values; pr=s.npairs.values; la=s.lask.values
    if kind=='SMOOTH': lm=lnM_S(n,mg,pr,la)
    elif kind=='SMOOTH+KINK': lm=lnM_S(n,mg,pr,la,bK)+bK[6]*np.maximum(0,la-math.log(1000))
    elif kind=='R032': lm=b32[0]+b32[1]*n+b32[2]*mg+b32[3]+b32[4]*pr
    elif kind=='MECH': lm=bu[0]+bu[1]*n+bu[2]*mg+bu[3]+bu[4]*pr
    p=np.exp(-la+lm)
    if kind=='MECH': p=np.maximum(p,0.001)
    return np.minimum(1/p,1000.0)
def rboot(s,pay,seed):
    dts=np.array(sorted(s.date.unique())); I=np.random.default_rng(seed).integers(0,len(dts),(NB,len(dts)))
    a=pd.DataFrame({'date':s.date.values,'hit':s.hit.values,'imp':1/pay}).groupby('date')[['hit','imp']].sum().reindex(dts).fillna(0).values
    Sm=a[I].sum(1); r=Sm[:,0]/Sm[:,1]; return float(a[:,0].sum()/a[:,1].sum()),pct(r,2.5),pct(r,97.5)
t31=pd.read_csv(G/'round_031'/'tickets.csv')
L.append('## Re-pricing round_031 seed-31 tickets (R_adj [CI]; median paid payout)')
for arm in ['G2@250','G2@500','G2@1000','G3@1000']:
    s=t31[t31.arm==arm]; row=[]
    for kd in ['R032','MECH','SMOOTH','SMOOTH+KINK']:
        pay=reprice(s,kd); R,lo,hi=rboot(s,pay,3637); row.append(f'{kd} {R:.2f} [{lo:.2f}, {hi:.2f}] (pay {np.median(pay):.0f})')
        J.setdefault('reprice',{})[f'{arm}|{kd}']=dict(R=R,ci=[lo,hi],medpay=float(np.median(pay)))
    L.append(f'{arm} (n {len(s)}): '+' || '.join(row))
# ---------- Part 2
def setup():
    sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
    import sig028 as S
    P=S.P.copy(); P['isP']=P.series=='KXNHLPTS'
    POOL={}
    for (dt,gid),gg in P.groupby(['date','gid']):
        POOL[(dt,gid)]=dict(ask=gg.no_ask.values.astype(float),y=gg.y.values,tier=gg.tier.values.astype(int),pk=(gg.gid+':'+gg.pn).values,
            ttl=(gg.title.astype(str)+' ['+gg.no_ask.round(2).astype(str)+'] '+gg.role).values)
    ALL={dt:sorted(set(gg.gid)) for dt,gg in P.groupby('date')}
    return POOL,ALL,S.GF
POOL,ALL,GF=None,None,None
ARMS=['BASE','LOW','T1','PAIR']
LO,HI=800.0,1280.0
def simulate(seed):
    global POOL,ALL,GF
    if POOL is None: POOL,ALL,GF=setup()
    rng=np.random.default_rng(seed); out=[]; feas=[]
    dates_sel=sorted(dt for dt in ALL if len(ALL[dt])>=3)
    def order_for(arm,Pq,gix):
        ask=Pq['ask']; tier=Pq['tier']; pk=Pq['pk']
        if arm=='BASE': return np.concatenate([rng.permutation(np.flatnonzero(tier==1)),rng.permutation(np.flatnonzero(tier==2))])
        if arm=='LOW': return np.argsort(ask+rng.uniform(-0.02,0.02,len(ask)),kind='stable')
        if arm=='T1': return rng.permutation(np.flatnonzero(tier==1))
        if arm=='PAIR':
            cnt=collections.Counter(pk); pl=[p for p in cnt if cnt[p]>=2]
            # tier-1-first player order: players whose best (lowest-tier) leg is tier 1 first
            bt={p:min(tier[pk==p]) for p in pl}; pl=list(rng.permutation(pl)); pl.sort(key=lambda p:bt[p])
            first=[j for p in pl for j in np.flatnonzero(pk==p)]
            rest=set(range(len(ask)))-set(first); rest=np.array(sorted(rest),int)
            r1=rng.permutation(rest[tier[rest]==1]) if len(rest) else rest; r2=rng.permutation(rest[tier[rest]==2]) if len(rest) else rest
            return np.concatenate([np.array(first,int),r1,r2]).astype(int)
    def build_once(arm,Pq,gix,ng):
        ask=Pq['ask']; pk=Pq['pk']; o=order_for(arm,Pq,gix)
        la=0.0; n=0; cg=np.zeros(ng,int); pc=collections.Counter(); pr=0; ch=[]
        for j in o:
            ch.append(j); n+=1; la-=math.log(ask[j]); cg[gix[j]]+=1; pc[pk[j]]+=1
            if pc[pk[j]]==2: pr+=1
            u=la-lnM_S(n,cg.max(),pr,la)
            if u>=math.log(LO): return (np.array(ch),u) if u<=math.log(HI) else None
        return None
    for date in dates_sel:
        for di in range(200):
            g2=list(rng.choice(ALL[date],2,replace=False)); g3=list(rng.choice(ALL[date],3,replace=False))
            for b,sl in [('G2',g2),('G3',g3)]:
                parts=[POOL[(date,x)] for x in sl]; Pq={k:np.concatenate([p[k] for p in parts]) for k in parts[0]}
                gix=np.concatenate([np.full(len(p['ask']),i) for i,p in enumerate(parts)])
                for arm in ARMS:
                    o=None
                    for _ in range(30):
                        o=build_once(arm,Pq,gix,len(sl))
                        if o is not None: break
                    feas.append((seed,date,di,b,arm,o is not None))
                    if o is None: continue
                    ch,u=o; y=Pq['y'][ch]; npair=sum(1 for v in collections.Counter(Pq['pk'][ch]).values() if v>=2)
                    out.append((seed,date,di,b,arm,'|'.join(sl),int(y.all()),float(-np.log(Pq['ask'][ch]).sum()),len(ch),int(np.bincount(gix[ch]).max()),npair,
                        float(Pq['ask'][ch].mean()),int((Pq['tier'][ch]==1).sum()),int((y==0).sum()),'||'.join(Pq['ttl'][ch][y==0]),float(min(math.exp(u),1000.0))))
    t=pd.DataFrame(out,columns=['seed','date','draw','build','arm','gids','hit','lask','legs','maxgame','npairs','meanask','nt1','nbust','bustlegs','pay'])
    t['imp']=1/t.pay; t['pnl']=t.hit*t.pay-1
    F=pd.DataFrame(feas,columns=['seed','date','draw','build','arm','built'])
    return t,F
def paired(t,b,arm):
    x=t[(t.build==b)&(t.arm==arm)].set_index(['date','draw'])[['pnl','hit','pay']]; y=t[(t.build==b)&(t.arm=='BASE')].set_index(['date','draw'])[['pnl','hit','pay']]
    w=x.join(y,lsuffix='_a',rsuffix='_b',how='inner').reset_index(); w['d']=w.pnl_a-w.pnl_b; return w
def cboot(w,col,dates,seed):
    I=np.random.default_rng(seed).integers(0,len(dates),(NB,len(dates)))
    a=w.groupby('date')[col].sum().reindex(dates).fillna(0).values; c=w.groupby('date').size().reindex(dates).fillna(0).values
    Sm=a[I].sum(1)/np.maximum(c[I].sum(1),1); return float(w[col].mean()) if len(w) else float('nan'),pct(Sm,2.5),pct(Sm,97.5)
if __name__=='__main__':
    t,F=simulate(36); t.to_csv(H/'tickets.csv',index=False)
    dates=np.array(sorted(F.date.unique()))
    L.append(f'## Part 2 — 1000x builds, seed 36, {len(dates)} dates, banded and paid with SMOOTH markup')
    L.append('| shape | arm | built | tickets | legs (max/game) | mean ask | pairs | hit rate | median pay | R_adj [CI] | $1 P&L |'); L.append('|---|---|---|---|---|---|---|---|---|---|---|')
    for b in ['G2','G3']:
        for arm in ARMS:
            s=t[(t.build==b)&(t.arm==arm)]; bs=float(F[(F.build==b)&(F.arm==arm)].built.mean())
            if len(s)==0: L.append(f'| {b} | {arm} | {bs:.2f} | 0 |'); continue
            R,lo,hi=rboot(s,s.pay.values,3638)
            J.setdefault('arms',{})[f'{b}|{arm}']=dict(built=bs,n=len(s),legs=float(s.legs.mean()),hit=float(s.hit.mean()),medpay=float(s.pay.median()),R=R,ci=[lo,hi],pnl=float(s.pnl.mean()),hitdates=int(s[s.hit==1].date.nunique()))
            L.append(f'| {b} | {arm} | {bs:.2f} | {len(s)} | {s.legs.mean():.1f} ({s.maxgame.mean():.1f}) | {s.meanask.mean():.3f} | {s.npairs.mean():.1f} | {s.hit.mean():.4f} ({int(s.hit.sum())} hits, {s[s.hit==1].date.nunique()} dates) | {s.pay.median():.0f} | {R:.2f} [{lo:.2f}, {hi:.2f}] | {s.pnl.mean():+.2f} |')
    L.append('## Primary: paired $1 P&L arm − BASE, both built (date-clustered 95%)')
    for b in ['G2','G3']:
        for arm in ['LOW','T1','PAIR']:
            w=paired(t,b,arm); m,lo,hi=cboot(w,'d',dates,3639)
            w['dh']=w.hit_a-w.hit_b; mh,hl,hh=cboot(w,'dh',dates,3640)
            call='SUPPORTED' if lo>0 else ('REFUTED' if hi<0 else 'INCONCLUSIVE')
            J.setdefault('primary',{})[f'{b}|{arm}']=dict(n=len(w),diff=m,ci=[lo,hi],call=call,dhit=mh,dhit_ci=[hl,hh],dpay=float((w.pay_a-w.pay_b).median()))
            L.append(f'{b}@1000 {arm} − BASE: n {len(w)} $1 diff {m:+.3f} [{lo:+.3f}, {hi:+.3f}] -> {call}; hit-rate diff {mh:+.4f} [{hl:+.4f}, {hh:+.4f}]; median payout diff {float((w.pay_a-w.pay_b).median()):+.0f}')
    # autopsy of misses per arm: busted legs
    L.append('## Autopsy (G2/G3 1000x misses)')
    for b in ['G2','G3']:
        for arm in ARMS:
            mi=t[(t.build==b)&(t.arm==arm)&(t.hit==0)]
            if len(mi)==0: continue
            kc=collections.Counter(x for s_ in mi.bustlegs for x in str(s_).split('||') if x)
            L.append(f'{b} {arm}: misses {len(mi)}; median busts {mi.nbust.median():.0f}; 1-bust {float((mi.nbust==1).mean()):.3f}; top busted legs: '+'; '.join(f'{k} x{v}' for k,v in kc.most_common(4)))
    seeds=list(range(3601,3606))
    with Pool(5) as pp_: res=pp_.map(simulate,seeds)
    T=pd.concat([r[0] for r in res]); T.to_csv(H/'seed_tickets.csv',index=False)
    L.append('## Seeds 3601-3605 (both-built $1 diff vs BASE)')
    for b in ['G2','G3']:
        for arm in ['LOW','T1','PAIR']:
            diffs=[float(paired(T[T.seed==sd],b,arm).d.mean()) for sd in seeds]; main=J['primary'][f'{b}|{arm}']['diff']
            ns_=sum(1 for v in diffs if np.sign(v)==np.sign(main)); cl='SIGN-STABLE' if ns_>=4 else 'UNSTABLE'
            pooled=T[(T.build==b)&(T.arm==arm)]; R=pooled.hit.sum()/pooled.imp.sum(); pb=T[(T.build==b)&(T.arm=='BASE')]; RB=pb.hit.sum()/pb.imp.sum()
            J.setdefault('seeds',{})[f'{b}|{arm}']=dict(diffs=diffs,call=cl,R=float(R),R_base=float(RB))
            L.append(f'{b} {arm}: '+' '.join(f'{v:+.2f}' for v in diffs)+f' | {cl} | pooled R {R:.2f} vs BASE {RB:.2f}')
    txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n'); (H/'results.json').write_text(json.dumps(J,indent=1,default=str))
