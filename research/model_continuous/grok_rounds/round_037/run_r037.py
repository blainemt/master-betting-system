#!/usr/bin/env python3
"""Round 037 runner. See PREREG.md. Paper only, read-only inputs."""
import sys, numpy as np, pandas as pd, math, json, collections
from pathlib import Path
from multiprocessing import Pool
H=Path(__file__).resolve().parent; G=H.parent
NB=2000; L=[]; J={}
def pct(x,q):
    x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
d=pd.read_csv(G/'round_033'/'fills_sides.csv'); d['q']=d['prod']; d['lM']=np.log(d.M); d['nlq']=-np.log(d.q); d['K']=np.maximum(0,d.nlq-math.log(1000))
X=np.column_stack([np.ones(len(d))]+[d[c].values for c in ['n','maxgame','hasNHL','pairs','nlq','K']]); bK=np.linalg.lstsq(X,d.lM.values,rcond=None)[0]
bS=np.array([-0.3798,-0.0015,0.0409,0.1156,-0.0189,0.1158])
L.append('SMOOTH+KINK coefs: '+' '.join(f'{v:+.4f}' for v in bK))
LN1000=math.log(1000)
def lnM(n,mg,pr,la,kink=True):
    if kink: return bK[0]+bK[1]*n+bK[2]*mg+bK[3]+bK[4]*pr+bK[5]*la+bK[6]*max(0.0,la-LN1000)
    return bS[0]+bS[1]*n+bS[2]*mg+bS[3]+bS[4]*pr+bS[5]*la
BANDS={50:(40,64),100:(80,128),250:(200,320),500:(400,640),1000:(800,1280)}
JOBS=[('G2',b,a) for b in (50,100,250,500) for a in ('BASE','PAIR')]+[('G3',1000,a) for a in ('BASE','PAIR','PAIRTRIM')]
POOL=None; ALL=None
def setup():
    sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
    import sig028 as S
    P=S.P.copy(); P['trim']=((P.role=='TOP')&(P.no_ask<=0.85))|((P.role=='D_PP')&(P.no_ask<=0.87))
    POOL={}
    for (dt,gid),gg in P.groupby(['date','gid']):
        POOL[(dt,gid)]=dict(ask=gg.no_ask.values.astype(float),y=gg.y.values,tier=gg.tier.values.astype(int),pk=(gg.gid+':'+gg.pn).values,trim=gg.trim.values,
            ttl=(gg.title.astype(str)+' ['+gg.no_ask.round(2).astype(str)+'] '+gg.role).values)
    return POOL,{dt:sorted(set(gg.gid)) for dt,gg in P.groupby('date')}
def simulate(seed):
    global POOL,ALL
    if POOL is None: POOL,ALL=setup()
    rng=np.random.default_rng(seed); out=[]; feas=[]
    dates_sel=sorted(dt for dt in ALL if len(ALL[dt])>=3)
    def order_for(arm,Pq):
        tier=Pq['tier']; pk=Pq['pk']; idx=np.arange(len(tier))
        if arm=='PAIRTRIM': idx=idx[~Pq['trim']]
        if arm=='BASE': return np.concatenate([rng.permutation(idx[tier[idx]==1]),rng.permutation(idx[tier[idx]==2])])
        cnt=collections.Counter(pk[idx]); pl=[p for p in cnt if cnt[p]>=2]
        bt={p:min(tier[idx][pk[idx]==p]) for p in pl}; pl=list(rng.permutation(pl)); pl.sort(key=lambda p:bt[p])
        first=[j for p in pl for j in idx[pk[idx]==p]]; fs=set(first); rest=np.array([j for j in idx if j not in fs],int)
        r1=rng.permutation(rest[tier[rest]==1]) if len(rest) else rest; r2=rng.permutation(rest[tier[rest]==2]) if len(rest) else rest
        return np.concatenate([np.array(first,int),r1,r2]).astype(int)
    def build_once(arm,Pq,gix,ng,lo,hi,kink):
        ask=Pq['ask']; pk=Pq['pk']; o=order_for(arm,Pq)
        la=0.0; n=0; cg=np.zeros(ng,int); pc=collections.Counter(); pr=0; ch=[]
        for j in o:
            ch.append(j); n+=1; la-=math.log(ask[j]); cg[gix[j]]+=1; pc[pk[j]]+=1
            if pc[pk[j]]==2: pr+=1
            u=la-lnM(n,cg.max(),pr,la,kink)
            if u>=math.log(lo): return (np.array(ch),u) if u<=math.log(hi) else None
        return None
    jobs=JOBS+[('G3S',1000,'BASE'),('G3S',1000,'PAIR')]  # G3S = SMOOTH-banded replication of round 036 (secondary)
    for date in dates_sel:
        for di in range(200):
            g2=list(rng.choice(ALL[date],2,replace=False)); g3=list(rng.choice(ALL[date],3,replace=False))
            cache={}
            for b,band,arm in jobs:
                sl=g2 if b=='G2' else g3
                if b not in cache:
                    parts=[POOL[(date,x)] for x in sl]; cache[b]=({k:np.concatenate([p[k] for p in parts]) for k in parts[0]},np.concatenate([np.full(len(p['ask']),i) for i,p in enumerate(parts)]))
                Pq,gix=cache[b]; lo,hi=BANDS[band]; o=None
                for _ in range(30):
                    o=build_once(arm,Pq,gix,len(sl),lo,hi,b!='G3S')
                    if o is not None: break
                feas.append((seed,date,di,b,band,arm,o is not None))
                if o is None: continue
                ch,u=o; y=Pq['y'][ch]; npair=sum(1 for v in collections.Counter(Pq['pk'][ch]).values() if v>=2)
                out.append((seed,date,di,b,band,arm,int(y.all()),float(-np.log(Pq['ask'][ch]).sum()),len(ch),int(np.bincount(gix[ch]).max()),npair,int((y==0).sum()),'||'.join(Pq['ttl'][ch][y==0]),float(min(math.exp(u),1000.0))))
    t=pd.DataFrame(out,columns=['seed','date','draw','build','band','arm','hit','lask','legs','maxgame','npairs','nbust','bustlegs','pay'])
    t['imp']=1/t.pay; t['pnl']=t.hit*t.pay-1
    return t,pd.DataFrame(feas,columns=['seed','date','draw','build','band','arm','built'])
def sel(t,b,band,arm): return t[(t.build==b)&(t.band==band)&(t.arm==arm)]
def paired(t,b,band,a1,a2):
    x=sel(t,b,band,a1).set_index(['date','draw'])[['pnl','hit','pay']]; y=sel(t,b,band,a2).set_index(['date','draw'])[['pnl','hit','pay']]
    w=x.join(y,lsuffix='_a',rsuffix='_b',how='inner').reset_index(); w['d']=w.pnl_a-w.pnl_b; w['dh']=w.hit_a-w.hit_b; return w
def cboot(w,col,dates,seed):
    I=np.random.default_rng(seed).integers(0,len(dates),(NB,len(dates)))
    a=w.groupby('date')[col].sum().reindex(dates).fillna(0).values; c=w.groupby('date').size().reindex(dates).fillna(0).values
    Sm=a[I].sum(1)/np.maximum(c[I].sum(1),1); return (float(w[col].mean()) if len(w) else float('nan')),pct(Sm,2.5),pct(Sm,97.5)
def rboot(s,dates,seed):
    I=np.random.default_rng(seed).integers(0,len(dates),(NB,len(dates)))
    a=s.groupby('date')[['hit','imp']].sum().reindex(dates).fillna(0).values; Sm=a[I].sum(1)
    with np.errstate(all='ignore'): r=Sm[:,0]/Sm[:,1]
    return float(a[:,0].sum()/max(a[:,1].sum(),1e-12)),pct(r,2.5),pct(r,97.5)
PRIM=[('G2',50,'PAIR','BASE'),('G2',100,'PAIR','BASE'),('G2',250,'PAIR','BASE'),('G2',500,'PAIR','BASE'),('G3',1000,'PAIRTRIM','PAIR'),('G3',1000,'PAIRTRIM','BASE')]
SEC=[('G3',1000,'PAIR','BASE'),('G3S',1000,'PAIR','BASE')]
if __name__=='__main__':
    t,F=simulate(37); t.to_csv(H/'tickets.csv',index=False)
    dates=np.array(sorted(F.date.unique()))
    L.append(f'## Arms, seed 37, {len(dates)} dates (G3S = SMOOTH-banded, round-036 replication)')
    L.append('| shape | band | arm | built | tickets | legs (max/game) | pairs | hit rate (hits, dates) | median pay | R_adj [CI] | $1 P&L |'); L.append('|---|---|---|---|---|---|---|---|---|---|---|')
    for b,band,arm in JOBS+[('G3S',1000,'BASE'),('G3S',1000,'PAIR')]:
        s=sel(t,b,band,arm); f=F[(F.build==b)&(F.band==band)&(F.arm==arm)]; bs=float(f.built.mean())
        if len(s)==0: L.append(f'| {b} | {band} | {arm} | {bs:.2f} | 0 |'); continue
        R,lo,hi=rboot(s,dates,3738)
        J.setdefault('arms',{})[f'{b}|{band}|{arm}']=dict(built=bs,n=len(s),hit=float(s.hit.mean()),hits=int(s.hit.sum()),hitdates=int(s[s.hit==1].date.nunique()),medpay=float(s.pay.median()),R=R,ci=[lo,hi],pnl=float(s.pnl.mean()))
        L.append(f'| {b} | {band} | {arm} | {bs:.2f} | {len(s)} | {s.legs.mean():.1f} ({s.maxgame.mean():.1f}) | {s.npairs.mean():.1f} | {s.hit.mean():.4f} ({int(s.hit.sum())}, {s[s.hit==1].date.nunique()}) | {s.pay.median():.0f} | {R:.2f} [{lo:.2f}, {hi:.2f}] | {s.pnl.mean():+.2f} |')
    L.append('## Primary and secondary paired comparisons ($1 P&L, both built, date-clustered 95%; LOSO)')
    for lab,lst in [('PRIMARY',PRIM),('secondary',SEC)]:
        for b,band,a1,a2 in lst:
            w=paired(t,b,band,a1,a2); m,lo,hi=cboot(w,'d',dates,3739); mh,hl,hh=cboot(w,'dh',dates,3740)
            call='SUPPORTED' if lo>0 else ('REFUTED' if hi<0 else 'INCONCLUSIVE')
            ds=w.groupby('date').d.sum(); lo_=[float(w[w.date!=x].d.mean()) for x in ds.index]
            flips=[x for x,v in zip(ds.index,lo_) if np.sign(v)!=np.sign(m)]
            topsh=float(ds.max()/ds.sum()) if ds.sum()>0 else float(ds.min()/ds.sum()) if ds.sum()<0 else float('nan')
            J.setdefault('cmp',{})[f'{b}|{band}|{a1}-{a2}']=dict(n=len(w),diff=m,ci=[lo,hi],call=call,dhit=mh,dhit_ci=[hl,hh],loso=[min(lo_) if lo_ else None,max(lo_) if lo_ else None],flips=flips,top_date=str(ds.idxmax() if m>=0 else ds.idxmin()) if len(ds) else None,top_share=topsh)
            L.append(f'{lab} {b}@{band} {a1} − {a2}: n {len(w)} diff {m:+.3f} [{lo:+.3f}, {hi:+.3f}] -> {call}; hit diff {mh:+.4f} [{hl:+.4f}, {hh:+.4f}]; LOSO [{min(lo_):+.3f}, {max(lo_):+.3f}] flips {flips if flips else "none"}; top date {J["cmp"][f"{b}|{band}|{a1}-{a2}"]["top_date"]} share {topsh:.2f}')
    L.append('## Rollover (descriptive): $1 rolled into the same arm on the next slate date')
    for band in (50,100):
        for arm in ('BASE','PAIR'):
            s=sel(t,'G2',band,arm); g=s.groupby('date').agg(h=('hit','mean'),p=('pay','median')).reindex(dates)
            h=g.h.values; p=g.p.values; ok=np.isfinite(h[:-1])&np.isfinite(h[1:])
            num=(h[:-1]*h[1:])[ok].sum(); den=(1/(p[:-1]*p[1:]))[ok].sum(); both=int(((h[:-1]>0)&(h[1:]>0))[ok].sum())
            J.setdefault('rollover',{})[f'{band}|{arm}']=dict(R=float(num/den),pairs=int(ok.sum()),bothhit=both)
            L.append(f'G2@{band} {arm}: consecutive date pairs {int(ok.sum())}, pairs with hits on both days {both}, rollover R {num/den:.2f}, median 2-step payout {np.nanmedian(p[:-1]*p[1:]):.0f}')
    L.append('## Autopsy (top busted legs in misses)')
    for b,band,arm in JOBS:
        mi=sel(t,b,band,arm); mi=mi[mi.hit==0]
        if len(mi)==0: continue
        kc=collections.Counter(x for s_ in mi.bustlegs for x in str(s_).split('||') if x)
        L.append(f'{b}@{band} {arm}: misses {len(mi)}; median busts {mi.nbust.median():.0f}; 1-bust {float((mi.nbust==1).mean()):.3f}; top: '+'; '.join(f'{k} x{v}' for k,v in kc.most_common(4)))
    seeds=list(range(3701,3706))
    with Pool(5) as pp_: res=pp_.map(simulate,seeds)
    T=pd.concat([r[0] for r in res]); T.to_csv(H/'seed_tickets.csv',index=False)
    L.append('## Seeds 3701-3705 (both-built $1 diff)')
    for b,band,a1,a2 in PRIM+SEC:
        diffs=[float(paired(T[T.seed==sd],b,band,a1,a2).d.mean()) for sd in seeds]; main=J['cmp'][f'{b}|{band}|{a1}-{a2}']['diff']
        ns_=sum(1 for v in diffs if np.sign(v)==np.sign(main)); cl='SIGN-STABLE' if ns_>=4 else 'UNSTABLE'
        pa=T[(T.build==b)&(T.band==band)&(T.arm==a1)]; pb=T[(T.build==b)&(T.band==band)&(T.arm==a2)]
        J.setdefault('seeds',{})[f'{b}|{band}|{a1}-{a2}']=dict(diffs=diffs,call=cl)
        L.append(f'{b}@{band} {a1}−{a2}: '+' '.join(f'{v:+.2f}' for v in diffs)+f' | {cl} | pooled R {pa.hit.sum()/pa.imp.sum():.2f} vs {pb.hit.sum()/pb.imp.sum():.2f}')
    txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n'); (H/'results.json').write_text(json.dumps(J,indent=1,default=str))
