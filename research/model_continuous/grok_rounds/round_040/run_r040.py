#!/usr/bin/env python3
"""Round 040 runner (Part A tickets). See PREREG.md. Paper only, read-only inputs."""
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
JOBS=[('G3',500,a) for a in ('BASE','PAIR','PAIRTOP93')]+[('G3',1000,'BASE'),('G3',1000,'PAIR'),('G3Q',500,'PAIR')]
NG={'G2':2,'G3':3,'G4':4}
POOL=None; ALL=None; TQ=None
def setup():
    sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
    import sig028 as S
    P=S.P.copy(); P['trim']=((P.role=='TOP')&(P.no_ask<=0.85))|((P.role=='D_PP')&(P.no_ask<=0.87))
    POOL={}
    for (dt,gid),gg in P.groupby(['date','gid']):
        POOL[(dt,gid)]=dict(ask=gg.no_ask.values.astype(float),y=gg.y.values,tier=gg.tier.values.astype(int),pk=(gg.gid+':'+gg.pn).values,trim=gg.trim.values,role=gg.role.values,
            ttl=(gg.title.astype(str)+' ['+gg.no_ask.round(2).astype(str)+'] '+gg.role).values)
    sys.path.insert(0,str(H)); import tq040
    t=tq040.load(S.GF); tq=dict(zip(t.gid.astype(str),t.TQ))
    return POOL,{dt:sorted(set(gg.gid)) for dt,gg in P.groupby('date')},tq
def simulate(seed):
    global POOL,ALL,TQ
    if POOL is None: POOL,ALL,TQ=setup()
    rng=np.random.default_rng(seed); out=[]; feas=[]
    dates_sel=sorted(dt for dt in ALL if len(ALL[dt])>=4)
    def order_for(arm,Pq):
        tier=Pq['tier']; pk=Pq['pk']; idx=np.arange(len(tier))
        if arm=='PAIRTRIM': idx=idx[~Pq['trim']]
        if arm=='BASE': return np.concatenate([rng.permutation(idx[tier[idx]==1]),rng.permutation(idx[tier[idx]==2])])
        cnt=collections.Counter(pk[idx]); pl=[p for p in cnt if cnt[p]>=2]
        askv=Pq['ask']; rolev=Pq['role']
        if arm=='PAIRLO': pl=[p for p in pl if (askv[idx][pk[idx]==p]<=0.90).all()]
        if arm=='PAIRHI': pl=[p for p in pl if (askv[idx][pk[idx]==p]>0.90).any()]
        if arm=='PAIRTOP93': pl=[p for p in pl if (rolev[idx][pk[idx]==p]=='TOP').all() and (askv[idx][pk[idx]==p]<=0.93).all()]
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
    jobs=JOBS
    for date in dates_sel:
        for di in range(200):
            gs={'G3':list(rng.choice(ALL[date],3,replace=False))}
            wq=[x for x in ALL[date] if str(x) in TQ and np.isfinite(TQ[str(x)])]
            if len(wq)>=3:
                med=np.median([TQ[str(x)] for x in wq]); qq=[x for x in wq if TQ[str(x)]<=med]
                if len(qq)>=3: gs['G3Q']=list(rng.choice(qq,3,replace=False))
            cache={}
            for b,band,arm in jobs:
                if b not in gs: continue
                sl=gs[b]
                if b not in cache:
                    parts=[POOL[(date,x)] for x in sl]; cache[b]=({k:np.concatenate([p[k] for p in parts]) for k in parts[0]},np.concatenate([np.full(len(p['ask']),i) for i,p in enumerate(parts)]))
                Pq,gix=cache[b]; lo,hi=BANDS[band]; o=None
                for _ in range(30):
                    o=build_once(arm,Pq,gix,len(sl),lo,hi,True)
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
PRIM=[('G3',500,'PAIR','BASE'),('G3',1000,'PAIR','BASE'),('G3',500,'PAIRTOP93','BASE')]
SEC=[('G3',500,'PAIRTOP93','PAIR')]
def dboot(w,col,seed):
    dm=w.groupby('date')[col].mean(); v=dm.values; I=np.random.default_rng(seed).integers(0,len(v),(NB,len(v)))
    return float(v.mean()) if len(v) else float('nan'),pct(v[I].mean(1),2.5),pct(v[I].mean(1),97.5),dm
if __name__=='__main__':
    t,F=simulate(40); t.to_csv(H/'tickets.csv',index=False)
    dates=np.array(sorted(F.date.unique()))
    L.append(f'## Arms, seed 40, {len(dates)} dates ')
    L.append('| shape | band | arm | built | tickets | legs (max/game) | pairs | hit rate (hits, dates) | median pay | R_adj [CI] | $1 P&L |'); L.append('|---|---|---|---|---|---|---|---|---|---|---|')
    for b,band,arm in JOBS:
        s=sel(t,b,band,arm); f=F[(F.build==b)&(F.band==band)&(F.arm==arm)]; bs=float(f.built.mean())
        if len(s)==0: L.append(f'| {b} | {band} | {arm} | {bs:.2f} | 0 |'); continue
        R,lo,hi=rboot(s,dates,4037)
        J.setdefault('arms',{})[f'{b}|{band}|{arm}']=dict(built=bs,n=len(s),hit=float(s.hit.mean()),hits=int(s.hit.sum()),hitdates=int(s[s.hit==1].date.nunique()),medpay=float(s.pay.median()),R=R,ci=[lo,hi],pnl=float(s.pnl.mean()))
        L.append(f'| {b} | {band} | {arm} | {bs:.2f} | {len(s)} | {s.legs.mean():.1f} ({s.maxgame.mean():.1f}) | {s.npairs.mean():.1f} | {s.hit.mean():.4f} ({int(s.hit.sum())}, {s[s.hit==1].date.nunique()}) | {s.pay.median():.0f} | {R:.2f} [{lo:.2f}, {hi:.2f}] | {s.pnl.mean():+.2f} |')
    L.append('## Primary and secondary paired comparisons (date-equal weight: mean over dates of date-mean $1 diff, both built; date bootstrap 95%)')
    for lab,lst in [('PRIMARY',PRIM),('secondary',SEC)]:
        for b,band,a1,a2 in lst:
            w=paired(t,b,band,a1,a2); m,lo,hi,dm=dboot(w,'d',4039); mh,hl,hh,_=dboot(w,'dh',4040); tm,tl,th=cboot(w,'d',dates,4038)
            call='SUPPORTED' if lo>0 else ('REFUTED' if hi<0 else 'INCONCLUSIVE')
            hd=len(set(w[w.hit_a==1].date)|set(w[w.hit_b==1].date))
            if len(w)<500 or hd<3: call='EMPTY'
            lo_=[float(dm.drop(x).mean()) for x in dm.index]; flips=[x for x,v in zip(dm.index,lo_) if np.sign(v)!=np.sign(m)]
            topd=dm.idxmax() if m>=0 else dm.idxmin(); topsh=float(dm[topd]/dm.sum()) if dm.sum()!=0 else float('nan')
            J.setdefault('cmp',{})[f'{b}|{band}|{a1}-{a2}']=dict(n=len(w),dates=len(dm),diff=m,ci=[lo,hi],call=call,dhit=mh,dhit_ci=[hl,hh],ticket_weighted=[tm,tl,th],loso=[min(lo_),max(lo_)],flips=flips,top_date=str(topd),top_share=topsh)
            L.append(f'{lab} {b}@{band} {a1} − {a2}: n {len(w)} on {len(dm)} dates; date-equal diff {m:+.3f} [{lo:+.3f}, {hi:+.3f}] -> {call}; hit diff {mh:+.4f} [{hl:+.4f}, {hh:+.4f}]; hit dates {hd}; ticket-weighted {tm:+.3f} [{tl:+.3f}, {th:+.3f}]; LOSO [{min(lo_):+.3f}, {max(lo_):+.3f}] flips {flips if flips else "none"}; top date {topd} share {topsh:.2f}')
    q=sel(t,'G3Q',500,'PAIR').groupby('date').pnl.mean(); p_=sel(t,'G3',500,'PAIR').groupby('date').pnl.mean(); bth=q.index.intersection(p_.index)
    v=(q[bth]-p_[bth]).values; I=np.random.default_rng(4042).integers(0,len(v),(NB,len(v)))
    J['QPAIR']=dict(dates=len(v),diff=float(v.mean()),ci=[pct(v[I].mean(1),2.5),pct(v[I].mean(1),97.5)])
    L.append(f'secondary QPAIR (3 games from date\'s lower-half pregame total) − PAIR (random 3), 500x, date-equal: {len(v)} dates, {v.mean():+.3f} [{pct(v[I].mean(1),2.5):+.3f}, {pct(v[I].mean(1),97.5):+.3f}]; QPAIR hits {int(sel(t,"G3Q",500,"PAIR").hit.sum())} on {sel(t,"G3Q",500,"PAIR").query("hit==1").date.nunique()} dates')
    L.append('## Autopsy (top busted legs in misses)')
    for b,band,arm in JOBS:
        mi=sel(t,b,band,arm); mi=mi[mi.hit==0]
        if len(mi)==0: continue
        kc=collections.Counter(x for s_ in mi.bustlegs for x in str(s_).split('||') if x)
        L.append(f'{b}@{band} {arm}: misses {len(mi)}; median busts {mi.nbust.median():.0f}; 1-bust {float((mi.nbust==1).mean()):.3f}; top: '+'; '.join(f'{k} x{v}' for k,v in kc.most_common(4)))
    seeds=list(range(4001,4006))
    with Pool(5) as pp_: res=pp_.map(simulate,seeds)
    T=pd.concat([r[0] for r in res]); T.to_csv(H/'seed_tickets.csv',index=False)
    L.append('## Seeds 4001-4005 (date-equal both-built $1 diff)')
    for b,band,a1,a2 in PRIM+SEC:
        diffs=[float(paired(T[T.seed==sd],b,band,a1,a2).groupby('date').d.mean().mean()) for sd in seeds]; main=J['cmp'][f'{b}|{band}|{a1}-{a2}']['diff']
        ns_=sum(1 for v in diffs if np.sign(v)==np.sign(main)); cl='SIGN-STABLE' if ns_>=4 else 'UNSTABLE'
        pa=T[(T.build==b)&(T.band==band)&(T.arm==a1)]; pb=T[(T.build==b)&(T.band==band)&(T.arm==a2)]
        J.setdefault('seeds',{})[f'{b}|{band}|{a1}-{a2}']=dict(diffs=diffs,call=cl)
        L.append(f'{b}@{band} {a1}−{a2}: '+' '.join(f'{v:+.2f}' for v in diffs)+f' | {cl} | pooled R {pa.hit.sum()/pa.imp.sum():.2f} vs {pb.hit.sum()/pb.imp.sum():.2f}')
    txt='\n'.join(L); print(txt); (H/'results_tickets.txt').write_text(txt+'\n'); (H/'results_tickets.json').write_text(json.dumps(J,indent=1,default=str))
