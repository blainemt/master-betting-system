#!/usr/bin/env python3
"""Round 031 runner. See PREREG.md. Paper only, read-only inputs."""
import sys, numpy as np, pandas as pd, math, json, collections
from pathlib import Path
from multiprocessing import Pool
H=Path(__file__).resolve().parent; G=H.parent
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S
r26=S.r26; P=S.P.copy(); GF=S.GF
NB=2000; L=[]; J={'h2':{},'tickets':{},'paired':{},'loso':{},'seeds':{}}
def pct(x,q):
    x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
# ---------- H2 leg-level pairs
P['isP']=P.series=='KXNHLPTS'
pp=P[P.isP][['date','gid','pn','y','no_ask','k','title']].rename(columns={'y':'yP','no_ask':'aP','k':'kP','title':'tP'})
pa=P[~P.isP][['date','gid','pn','y','no_ask','k','title']].rename(columns={'y':'yA','no_ask':'aA','k':'kA','title':'tA'})
pr=pp.merge(pa,on=['date','gid','pn'])
pr=pr.sort_values(['date','gid','pn']).drop_duplicates(['date','gid','pn'])
pr['yy']=pr.yP*pr.yA; pr['aa']=pr.aP*pr.aA
ld=np.array(sorted(pr.date.unique())); LI=np.random.default_rng(3131).integers(0,len(ld),(NB,len(ld)))
def lift_of(s):
    a=s.groupby('date')[['yy','aa','yP','aP','yA','aA']].sum().reindex(ld).fillna(0).values
    def f(x): return (x[...,0]/x[...,1])/((x[...,2]/x[...,3])*(x[...,4]/x[...,5]))
    Sm=a[LI].sum(1)
    with np.errstate(all='ignore'): b=f(Sm)
    return float(f(a.sum(0))),[pct(b,2.5),pct(b,97.5)]
L.append(f'## H2 — same-player PTS + AST NO pairs: {len(pr)} player-games')
v,c=lift_of(pr); SEP=c[1]<1
J['h2']['all']=dict(n=len(pr),lift=v,ci=c,sep=SEP)
bP=1-pr.yP; bA=1-pr.yA
L.append(f'Lift R_pair/(R_PTS*R_AST) {v:.3f} [{c[0]:.3f}, {c[1]:.3f}] -> {"SEPARATES (pairs worse than independent)" if SEP else ("pairs win/bust TOGETHER more than independent (helps all-NO stacks)" if c[0]>1 else "no clear dependence")}')
L.append(f'  P(both bust | >=1 bust) {float(((bP==1)&(bA==1)).sum()/((bP==1)|(bA==1)).sum()):.3f}; P(AST bust | PTS bust) {float(bA[bP==1].mean()):.3f} vs P(AST bust) {float(bA.mean()):.3f}; P(PTS bust | AST bust) {float(bP[bA==1].mean()):.3f} vs P(PTS bust) {float(bP.mean()):.3f}')
L.append(f'  R_PTS {pr.yP.sum()/pr.aP.sum():.3f} R_AST {pr.yA.sum()/pr.aA.sum():.3f} R_pair {pr.yy.sum()/pr.aa.sum():.3f}')
for kp in (2,3):
    for ka in (1,2):
        s=pr[(np.minimum(pr.kP,3)==kp)&(np.minimum(pr.kA,2)==ka)]
        if len(s)>=40:
            v2,c2=lift_of(s); J['h2'][f'P{kp}A{ka}']=dict(n=len(s),lift=v2,ci=c2)
            L.append(f'  PTS {kp}+{"" if kp==2 else " (3+)"} & AST {ka}+: n {len(s)} lift {v2:.3f} [{c2[0]:.3f}, {c2[1]:.3f}]; both-bust {float(((s.yP==0)&(s.yA==0)).mean()):.3f} vs indep-implied {float(((1-s.aP)*(1-s.aA)).mean()):.3f}')
if not SEP: L.append('CAP (one leg per player) NOT run: lift CI does not sit below 1 (preregistered gate).')
# ---------- tickets
gm=GF.set_index('gid'); POOL={}
for (dt,gid),gg in P.groupby(['date','gid']):
    POOL[(dt,gid)]=dict(ask=gg.no_ask.values.astype(float),y=gg.y.values,tier=gg.tier.values.astype(int),pk=(gg.gid+':'+gg.pn).values,isP=gg.isP.values,
        ttl=(gg.title.astype(str)+' ['+gg.no_ask.round(2).astype(str)+'] '+gg.role).values)
ALL={dt:sorted(set(gg.gid)) for dt,gg in P.groupby('date')}
dates_sel=sorted(dt for dt in ALL if len(ALL[dt])>=3)
BANDS=r26.BANDS; logM=r26.logM; logMc=r26.logMc
def simulate(args):
    seed,cap=args; rng=np.random.default_rng(seed); out=[]; feas=[]
    def build_once(ask,groups,lo,hi,pk=None):
        llo=math.log(lo); lhi=math.log(hi); lp=0.0; n=0; seen=set(); chosen=[]
        order=np.concatenate([rng.permutation(x) for x in groups if len(x)])
        for j in order:
            if pk is not None:
                if pk[j] in seen: continue
                seen.add(pk[j])
            chosen.append(j); n+=1; lp-=math.log(ask[j]); u=lp-logM(n)
            if u>=llo: return None if u>lhi else np.array(chosen)
        return None
    for date in dates_sel:
        for di in range(200):
            g2=list(rng.choice(ALL[date],2,replace=False)); g3=list(rng.choice(ALL[date],3,replace=False))
            jobs=[('G2',g2,[250,500,1000],False),('G3',g3,[1000],False)]+([('CAP',g2,[250,500],True)] if cap else [])
            for b,sl,bands,cp in jobs:
                parts=[POOL[(date,x)] for x in sl]; Pq={k:np.concatenate([p[k] for p in parts]) for k in parts[0]}
                gix=np.concatenate([np.full(len(p['ask']),i) for i,p in enumerate(parts)]); ask,tier=Pq['ask'],Pq['tier']
                groups=[np.flatnonzero(tier==1),np.flatnonzero(tier==2)]; avail=np.concatenate(groups)
                for band in bands:
                    lo,hi=BANDS[band]; o=None
                    if -np.log(ask[avail]).sum()-logM(len(avail))>=math.log(lo):
                        for _ in range(30):
                            o=build_once(ask,groups,lo,hi,Pq['pk'] if cp else None)
                            if o is not None: break
                    feas.append((seed,date,di,b,band,o is not None))
                    if o is None: continue
                    bust=[i for i in o if Pq['y'][i]==0]
                    bpk=collections.Counter(Pq['pk'][bust]); dbl=sum(v for v in bpk.values() if v>=2)
                    bpg=np.bincount(gix[bust],minlength=len(sl)) if bust else np.zeros(len(sl),int)
                    npair=sum(1 for v in collections.Counter(Pq['pk'][o]).values() if v>=2)
                    out.append((seed,date,di,b,band,'|'.join(sl),int(Pq['y'][o].all()),float(-np.log(ask[o]).sum()),len(o),int(np.bincount(gix[o]).max()),
                        '||'.join(Pq['ttl'][bust]),';'.join(str(sl[k]) for k in gix[bust]),len(bust),int(bpg.max()),dbl,npair))
    t=pd.DataFrame(out,columns=['seed','date','draw','build','band','gids','hit','lask','legs','maxgame','bustlegs','bustgid','nbust','maxbustgame','dblbust','npairs'])
    t['pay']=np.minimum(np.exp(t.lask-logM(t.legs)),1000.0); t['imp']=1/t.pay; t['pnl']=t.hit*t.pay-1
    t['pay2']=np.minimum(np.exp(t.lask-logMc(t.legs,t.maxgame)),1000.0); t['imp2']=1/t.pay2; t['pnl2']=t.hit*t.pay2-1
    t['arm']=t.build+'@'+t.band.astype(str)
    F=pd.DataFrame(feas,columns=['seed','date','draw','build','band','built']); F['arm']=F.build+'@'+F.band.astype(str)
    return t,F
dates=np.array(dates_sel); IDX=np.random.default_rng(3132).integers(0,len(dates),(NB,len(dates)))
def dagg(s,cols): return s.groupby('date')[cols].sum().reindex(dates).fillna(0).values
def tratio(s,den='imp'):
    a=dagg(s,['hit',den]); Sm=a[IDX].sum(1)
    with np.errstate(all='ignore'): r=Sm[:,0]/Sm[:,1]
    return float(a[:,0].sum()/a[:,1].sum()),[pct(r,2.5),pct(r,97.5)]
def pairw(t,a,b,col='pnl',F=None):
    x=t[t.arm==a].set_index(['date','draw'])[[col]]; y=t[t.arm==b].set_index(['date','draw'])[[col]]
    if F is None: w=x.join(y,lsuffix='_q',rsuffix='_n',how='inner')
    else:
        idx=F[F.arm==a].set_index(['date','draw']).index.unique()
        w=pd.DataFrame(index=idx).join(x).join(y,lsuffix='_q',rsuffix='_n').fillna(0.0)  # unbuilt = $0
    w=w.reset_index(); w['d']=w[col+'_q']-w[col+'_n']; return w
def boot(w):
    a=w.groupby('date').d.sum().reindex(dates).fillna(0).values; c=w.groupby('date').size().reindex(dates).fillna(0).values
    Sm=a[IDX].sum(1)/np.maximum(c[IDX].sum(1),1); return float(w.d.mean()) if len(w) else float('nan'),[pct(Sm,2.5),pct(Sm,97.5)]
def callf(c): return 'SUPPORTED' if c[0]>0 else ('REFUTED' if c[1]<0 else 'INCONCLUSIVE')
if __name__=='__main__':
    t,F=simulate((31,SEP)); t.to_csv(H/'tickets.csv',index=False)
    ARMS=['G2@250','G2@500','G2@1000','G3@1000']+(['CAP@250','CAP@500'] if SEP else [])
    L.append(f'## H1 — tickets, main seed 31; {len(dates_sel)} dates with >=3 eligible games ({dates_sel[0]}..{dates_sel[-1]})')
    L.append('| arm | built | tickets | legs (max in one game) | hits (slates) | R_adj [CI] | $1 P&L | R_adj conc [CI] |'); L.append('|---|---|---|---|---|---|---|---|')
    for a in ARMS:
        s=t[t.arm==a]; bs=float(F[F.arm==a].built.mean())
        if len(s)==0: L.append(f'| {a} | {bs:.2f} | 0 |'); continue
        Rv,rc=tratio(s); R2,rc2=tratio(s,'imp2'); sh=int(s.groupby('date').hit.max().sum())
        J['tickets'][a]=dict(n=len(s),built=bs,legs=float(s.legs.mean()),hits=int(s.hit.sum()),slates=sh,R=Rv,R_ci=rc,R2=R2,R2_ci=rc2,pnl=float(s.pnl.mean()),hitdates=sorted(s[s.hit==1].date.unique().tolist()))
        L.append(f'| {a} | {bs:.2f} | {len(s)} | {s.legs.mean():.1f} ({s.maxgame.mean():.1f}) | {int(s.hit.sum())} ({sh}) | {Rv:.2f} [{rc[0]:.2f}, {rc[1]:.2f}] | {s.pnl.mean():+.2f} | {R2:.2f} [{rc2[0]:.2f}, {rc2[1]:.2f}] |')
        L.append(f'   hits by date: '+', '.join(f'{d_} {int(n_)}' for d_,n_ in s[s.hit==1].groupby('date').size().items()))
    L.append('## Paired comparisons ($1 P&L diff, date-clustered 95%)')
    comps=[('G3@1000','G2@500','both built','pnl',False),('G3@1000','G2@500','both built, conc markup','pnl2',False),
           ('G3@1000','G2@500','equal stake per attempt (unbuilt=$0)','pnl',True),('G3@1000','G2@500','per attempt, conc','pnl2',True),
           ('G3@1000','G2@1000','both built','pnl',False),('G3@1000','G2@1000','both built, conc','pnl2',False)]
    if SEP: comps+= [('CAP@250','G2@250','both built','pnl',False),('CAP@500','G2@500','both built','pnl',False)]
    for a,b,lab,col,pa in comps:
        w=pairw(t,a,b,col,F if pa else None); m,c=boot(w)
        J['paired'][f'{a}-{b} {lab}']=dict(n=len(w),diff=m,ci=c,call=callf(c))
        L.append(f'{a} - {b} [{lab}]: n {len(w)} diff {m:+.3f} [{c[0]:+.3f}, {c[1]:+.3f}] -> {callf(c)}'+(' PRIMARY' if (a,b,lab)==('G3@1000','G2@500','both built') else ''))
    # LOSO on primary
    w=pairw(t,'G3@1000','G2@500'); base=float(w.d.mean()); lo=[]
    for d_ in dates:
        ww=w[w.date!=d_]; lo.append((d_,float(ww.d.mean())))
    vals=np.array([x[1] for x in lo]); flips=[d_ for d_,v_ in lo if np.sign(v_)!=np.sign(base)]
    J['loso']=dict(base=base,min=float(vals.min()),max=float(vals.max()),flips=flips,minday=lo[int(vals.argmin())][0],maxday=lo[int(vals.argmax())][0])
    L.append(f'LOSO primary: base {base:+.3f}; min {vals.min():+.3f} (drop {lo[int(vals.argmin())][0]}), max {vals.max():+.3f} (drop {lo[int(vals.argmax())][0]}); sign flips when dropping: {flips if flips else "none"}')
    w2=pairw(t,'G3@1000','G2@500',F=F); base2=float(w2.d.mean()); vals2=np.array([float(w2[w2.date!=d_].d.mean()) for d_ in dates]); fl2=[d_ for d_,v_ in zip(dates,vals2) if np.sign(v_)!=np.sign(base2)]
    J['loso_attempt']=dict(base=base2,min=float(vals2.min()),max=float(vals2.max()),flips=fl2)
    L.append(f'LOSO per-attempt: base {base2:+.3f}; min {vals2.min():+.3f}, max {vals2.max():+.3f}; sign flips: {fl2 if fl2 else "none"}')
    t['period']=np.where(t.date<'2026-12-01','OctNov','Dec')
    for per in ('OctNov','Dec'):
        L.append(f'{per}: '+' | '.join(f'{a} n{len(s)} hits {int(s.hit.sum())} ({s[s.hit==1].date.nunique()}) R {s.hit.sum()/max(s.imp.sum(),1e-9):.2f}' for a in ARMS for s in [t[(t.arm==a)&(t.period==per)]]))
    # autopsy
    L.append('## Autopsy')
    for a in ['G3@1000','G2@500']:
        s=t[t.arm==a]; mi=s[s.hit==0]
        L.append(f'{a} misses {len(mi)}: median busts {mi.nbust.median():.0f}; 1-bust {float((mi.nbust==1).mean()):.3f}; <=2 {float((mi.nbust<=2).mean()):.3f}; blowup (a game 5+ busts) {float((mi.maxbustgame>=5).mean()):.3f}; same-player double busts {mi.dblbust.sum()}/{mi.nbust.sum()} busted legs ({mi.dblbust.sum()/mi.nbust.sum():.3f}); tickets with a same-player pair {float((s.npairs>0).mean()):.2f}, mean pairs/ticket {s.npairs.mean():.1f}')
        one=mi[mi.nbust==1].drop_duplicates(['date','gids'])
        kc=collections.Counter(zip(one.bustlegs,one.bustgid))
        L.append('   1-bust killers: '+'; '.join(f'{k[0]} ({gm.loc[k[1],"date"]} {gm.loc[k[1],"away"]}@{gm.loc[k[1],"home"]} {gm.loc[k[1],"goals"]:.0f}g) x{v}' for k,v in kc.most_common(8)))
        two=mi[mi.nbust==2].drop_duplicates(['date','gids']); kc2=collections.Counter(zip(two.bustlegs,two.bustgid))
        L.append('   2-bust near misses: '+'; '.join(f'{k[0]} ({gm.loc[k[1].split(";")[0],"away"]}@{gm.loc[k[1].split(";")[0],"home"]}) x{v}' for k,v in kc2.most_common(5)))
        bg=collections.Counter(); 
        for r in mi[mi.maxbustgame>=5].itertuples():
            g_,n_=collections.Counter(str(r.bustgid).split(';')).most_common(1)[0]; bg[g_]+=1
        L.append('   blowup games: '+'; '.join(f'{gm.loc[g_,"date"]} {gm.loc[g_,"away"]}@{gm.loc[g_,"home"]} {gm.loc[g_,"goals"]:.0f}g x{v}' for g_,v in bg.most_common(6)))
        hit=s[s.hit==1].drop_duplicates(['date','gids'])
        L.append('   cashed: '+'; '.join(f'{r.date} '+' + '.join(f'{gm.loc[x,"away"]}@{gm.loc[x,"home"]} {gm.loc[x,"goals"]:.0f}g' for x in r.gids.split('|')) for r in hit.head(8).itertuples()))
    # seeds
    seeds=list(range(3101,3106))
    with Pool(5) as pp_: res=pp_.map(simulate,[(sd,SEP) for sd in seeds])
    T=pd.concat([r[0] for r in res]); FS=pd.concat([r[1] for r in res]); T.to_csv(H/'seed_tickets.csv',index=False)
    L.append('## Seeds 3101-3105')
    for a,b in [('G3@1000','G2@500'),('G3@1000','G2@1000')]:
        diffs=[float(pairw(T[T.seed==sd],a,b).d.mean()) for sd in seeds]
        dpa=[float(pairw(T[T.seed==sd],a,b,F=FS[FS.seed==sd]).d.mean()) for sd in seeds]
        PQ,pq=tratio(T[T.arm==a]); PN,pn=tratio(T[T.arm==b])
        npos=int(np.nansum(np.array(diffs)>0)); cl='SIGN-STABLE' if npos>=4 and PQ>PN else ('SIGN-STABLE-NEG' if npos<=1 and PQ<PN else 'UNSTABLE')
        J['seeds'][f'{a}-{b}']=dict(diffs=diffs,per_attempt=dpa,Q=PQ,Q_ci=pq,N=PN,N_ci=pn,call=cl)
        L.append(f'{a}-{b}: both-built diffs '+' '.join(f'{v:+.2f}' for v in diffs)+' | per-attempt '+' '.join(f'{v:+.2f}' for v in dpa)+f' | pooled {a} {PQ:.2f} [{pq[0]:.2f}, {pq[1]:.2f}] {b} {PN:.2f} [{pn[0]:.2f}, {pn[1]:.2f}] | {cl}')
    txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n'); (H/'results.json').write_text(json.dumps(J,indent=1,default=str))
