#!/usr/bin/env python3
"""Round 030 runner. See PREREG.md. Paper only, read-only inputs."""
import numpy as np, pandas as pd, math, json, collections
from multiprocessing import Pool
import sig030 as S
r26=S.r26; H=S.H; P=S.P; GF=S.GF
NB=2000; L=[]; J={'h3':{},'tickets':{},'paired':{},'seeds':{},'h2':{}}
def pct(x,q):
    x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
# ---- H3 leg level
ld=np.array(sorted(P.date.unique())); LI=np.random.default_rng(3030).integers(0,len(ld),(NB,len(ld)))
def lagg(s): return s.groupby('date')[['y','no_ask']].sum().reindex(ld).fillna(0).values
def lr(s):
    a=lagg(s); Sm=a[LI].sum(1); return float(a[:,0].sum()/a[:,1].sum()),[pct(Sm[:,0]/Sm[:,1],2.5),pct(Sm[:,0]/Sm[:,1],97.5)],a
def rr(a,b):
    A=a[LI].sum(1); B=b[LI].sum(1); r=(A[:,0]/A[:,1])/(B[:,0]/B[:,1])
    return float((a[:,0].sum()/a[:,1].sum())/(b[:,0].sum()/b[:,1].sum())),[pct(r,2.5),pct(r,97.5)]
L.append('## H3 — leg level, top-2 PTS 2+ players per game')
grp={'top2':P[P.top2],'rest':P[~P.top2],'otherTOP':P[(P.role=='TOP')&~P.top2],'nonTOP':P[P.role!='TOP']}
A={}
for k,s in grp.items():
    v,c,a=lr(s); A[k]=a; J['h3'][k]=dict(n=len(s),R=v,ci=c,win=float(s.y.mean()),ask=float(s.no_ask.mean()))
    L.append(f'{k:8s} n {len(s):5d} NO win {s.y.mean():.3f} ask {s.no_ask.mean():.3f} R {v:.3f} [{c[0]:.3f}, {c[1]:.3f}]')
r1=rr(A['top2'],A['rest']); r2=rr(A['top2'],A['otherTOP'])
SEP=r1[1][1]<1 and r2[1][1]<1
J['h3'].update(top2_rest=r1,top2_otherTOP=r2,separates=SEP)
L.append(f'top2/rest {r1[0]:.3f} [{r1[1][0]:.3f}, {r1[1][1]:.3f}]; top2/otherTOP {r2[0]:.3f} [{r2[1][0]:.3f}, {r2[1][1]:.3f}] -> {"SEPARATES" if SEP else "does NOT separate"}')
for fm in ['PTS k>=3','AST k>=2','PTS k=2']:
    a_=P[P.top2&(P.fam==fm)]; b_=P[~P.top2&(P.fam==fm)]
    if len(a_)>=40: v=rr(lagg(a_),lagg(b_)); L.append(f'  {fm}: top2/rest {v[0]:.3f} [{v[1][0]:.3f}, {v[1][1]:.3f}] n {len(a_)}')
    else: L.append(f'  {fm}: n {len(a_)}')
# ---- tickets
GM=GF.set_index('gid'); POOL={}
for (dt,gid),gg in P.groupby(['date','gid']):
    POOL[(dt,gid)]=dict(ask=gg.no_ask.values.astype(float),y=gg.y.values,tier=gg.tier.values.astype(int),top2=gg.top2.values,
        ttl=(gg.title.astype(str)+' ['+gg.no_ask.round(2).astype(str)+'] '+gg.role+np.where(gg.top2,' TOP2','')).values)
ALL={dt:sorted(set(gg.gid)) for dt,gg in P.groupby('date')}
dates_sel=sorted(dt for dt in ALL if len(ALL[dt])>=4)
BANDS=r26.BANDS; logM=r26.logM; logMc=r26.logMc
NG={'G2':2,'G3':3,'G4':4,'G2D':2}
def simulate(args):
    seed,arms=args; rng=np.random.default_rng(seed); out=[]; feas=[]
    def build_once(ask,groups,lo,hi):
        llo=math.log(lo); lhi=math.log(hi); lp=0.0; n=0
        order=np.concatenate([rng.permutation(x) for x in groups if len(x)])
        for i,j in enumerate(order):
            n+=1; lp-=math.log(ask[j]); u=lp-logM(n)
            if u>=llo: return None if u>lhi else order[:i+1]
        return None
    for date in dates_sel:
        for di in range(200):
            picks={}
            for a in arms:
                if a=='G2D': picks[a]=picks['G2']
                else: picks[a]=list(rng.choice(ALL[date],NG[a],replace=False))
            for b in arms:
                sl=picks[b]; parts=[POOL[(date,x)] for x in sl]; Pq={k:np.concatenate([p[k] for p in parts]) for k in parts[0]}
                gix=np.concatenate([np.full(len(p['ask']),i) for i,p in enumerate(parts)]); ask,tier=Pq['ask'],Pq['tier']
                kp=~Pq['top2'] if b=='G2D' else np.ones(len(ask),bool)
                groups=[np.flatnonzero(kp&(tier==1)),np.flatnonzero(kp&(tier==2))]; avail=np.concatenate(groups)
                for band,(lo,hi) in BANDS.items():
                    o=None
                    if len(avail) and -np.log(ask[avail]).sum()-logM(len(avail))>=math.log(lo):
                        for _ in range(30):
                            o=build_once(ask,groups,lo,hi)
                            if o is not None: break
                    feas.append((seed,date,di,b,band,o is not None))
                    if o is None: continue
                    bust=[i for i in o if Pq['y'][i]==0]
                    bpg=np.bincount(gix[bust],minlength=len(sl)) if bust else np.zeros(len(sl),int)
                    out.append((seed,date,di,b,band,'|'.join(sl),int(Pq['y'][o].all()),float(-np.log(ask[o]).sum()),len(o),int(np.bincount(gix[o]).max()),
                        '||'.join(Pq['ttl'][bust]),';'.join(str(sl[k]) for k in gix[bust]),len(bust),int(bpg.max()),int(Pq['top2'][bust].sum()) if bust else 0,int(Pq['top2'][o].sum())))
    t=pd.DataFrame(out,columns=['seed','date','draw','build','band','gids','hit','lask','legs','maxgame','bustlegs','bustgid','nbust','maxbustgame','ntop2bust','ntop2'])
    t['pay']=np.minimum(np.exp(t.lask-logM(t.legs)),1000.0); t['imp']=1/t.pay; t['pnl']=t.hit*t.pay-1
    t['pay2']=np.minimum(np.exp(t.lask-logMc(t.legs,t.maxgame)),1000.0); t['imp2']=1/t.pay2; t['pnl2']=t.hit*t.pay2-1
    return t,pd.DataFrame(feas,columns=['seed','date','draw','build','band','built'])
dates=np.array(dates_sel); IDX=np.random.default_rng(3031).integers(0,len(dates),(NB,len(dates)))
def dagg(s,cols): return s.groupby('date')[cols].sum().reindex(dates).fillna(0).values
def tratio(s,den='imp'):
    a=dagg(s,['hit',den]); Sm=a[IDX].sum(1)
    with np.errstate(all='ignore'): r=Sm[:,0]/Sm[:,1]
    return float(a[:,0].sum()/a[:,1].sum()),[pct(r,2.5),pct(r,97.5)]
def paired(t,b,ref,band,col='pnl'):
    a_=t[(t.build==b)&(t.band==band)].set_index(['date','draw']); n_=t[(t.build==ref)&(t.band==band)].set_index(['date','draw'])
    w=a_[[col]].join(n_[[col]],lsuffix='_q',rsuffix='_n',how='inner').reset_index()
    if len(w)==0: return 0,float('nan'),[float('nan')]*2
    w['d']=w[col+'_q']-w[col+'_n']; a=w.groupby('date').d.sum().reindex(dates).fillna(0).values; c=w.groupby('date').size().reindex(dates).fillna(0).values
    Sm=a[IDX].sum(1)/np.maximum(c[IDX].sum(1),1); return len(w),float(w.d.mean()),[pct(Sm,2.5),pct(Sm,97.5)]
def callf(c): return 'SUPPORTED' if c[0]>0 else ('REFUTED' if c[1]<0 else 'INCONCLUSIVE')
if __name__=='__main__':
    ARMS=['G2','G3','G4']+(['G2D'] if SEP else [])
    if not SEP: L.append('G2D (drop top2) NOT run: top-2 flag does not separate (preregistered gate).')
    t,F=simulate((30,ARMS)); t.to_csv(H/'tickets.csv',index=False)
    L.append(f'## H1 — tickets, main seed 30; {len(dates_sel)} dates with >=4 eligible games ({dates_sel[0]}..{dates_sel[-1]})')
    L.append('| arm | band | built | tickets | legs (max in one game) | hits (slates) | R_adj [CI] | $1 P&L | R_adj conc [CI] |'); L.append('|---|---|---|---|---|---|---|---|---|')
    for b in ARMS:
        for band in BANDS:
            s=t[(t.build==b)&(t.band==band)]; bs=float(F[(F.build==b)&(F.band==band)].built.mean())
            if len(s)==0: L.append(f'| {b} | {band}x | {bs:.2f} | 0 |'); J['tickets'][f'{b}_{band}']=dict(n=0,built=bs); continue
            Rv,rc=tratio(s); R2,rc2=tratio(s,'imp2'); sh=int(s.groupby('date').hit.max().sum())
            J['tickets'][f'{b}_{band}']=dict(n=len(s),built=bs,legs=float(s.legs.mean()),maxgame=float(s.maxgame.mean()),hits=int(s.hit.sum()),slates=sh,R=Rv,R_ci=rc,R2=R2,R2_ci=rc2,pnl=float(s.pnl.mean()),hitdates=sorted(s[s.hit==1].date.unique().tolist()))
            L.append(f'| {b} | {band}x | {bs:.2f} | {len(s)} | {s.legs.mean():.1f} ({s.maxgame.mean():.1f}) | {int(s.hit.sum())} ({sh}) | {Rv:.2f} [{rc[0]:.2f}, {rc[1]:.2f}] | {s.pnl.mean():+.2f} | {R2:.2f} [{rc2[0]:.2f}, {rc2[1]:.2f}] |')
    L.append('## Paired vs G2 (same date and draw, both built): $1 P&L diff [95%]; conc diff; built-share diff')
    for b in ARMS[1:]:
        for band in BANDS:
            n,dm,c=paired(t,b,'G2',band); n2,dm2,c2=paired(t,b,'G2',band,'pnl2')
            fb=F[(F.build==b)&(F.band==band)].built.mean()-F[(F.build=='G2')&(F.band==band)].built.mean()
            J['paired'][f'{b}_{band}']=dict(n=n,diff=dm,ci=c,conc=dm2,conc_ci=c2,built_diff=float(fb),call=callf(c) if n else 'NA')
            L.append(f'{b}-G2 {band}x: pairs {n} diff {dm:+.2f} [{c[0]:+.2f}, {c[1]:+.2f}] conc {dm2:+.2f} [{c2[0]:+.2f}, {c2[1]:+.2f}] built diff {fb:+.2f} -> {callf(c) if n else "NA"}'+(' PRIMARY' if (b,band)==('G3',250) else ''))
    t['period']=np.where(t.date<'2026-12-01','OctNov','Dec')
    L.append('## By period: hits (slates) R_adj')
    for per in ('OctNov','Dec'):
        for b in ARMS:
            row=[]
            for band in BANDS:
                s=t[(t.build==b)&(t.band==band)&(t.period==per)]
                row.append(f'{band}x n{len(s)} hits {int(s.hit.sum())} ({s[s.hit==1].date.nunique()}) R {s.hit.sum()/max(s.imp.sum(),1e-9):.2f}')
            L.append(f'{per} {b}: '+' | '.join(row))
    # ---- H2 classification of G2 misses
    gm=GF.set_index('gid')
    def gl(x): return gm.loc[x,'goals'] if x in gm.index else np.nan
    L.append('## H2 — G2 misses: BLOWUP (a game with >=5 busts) / STAR-QUIET (<=2 busts, all in games with <=5 goals) / OTHER')
    for b in ARMS:
        for band in (250,500):
            mi=t[(t.build==b)&(t.band==band)&(t.hit==0)].copy()
            if len(mi)==0: continue
            def cls(r):
                if r.maxbustgame>=5: return 'BLOWUP'
                gs=[gl(x) for x in str(r.bustgid).split(';') if x]
                if r.nbust<=2 and all(pd.notna(g_) and g_<=5 for g_ in gs): return 'STAR-QUIET'
                return 'OTHER'
            mi['cls']=mi.apply(cls,axis=1); vc=mi.cls.value_counts()
            J['h2'][f'{b}_{band}']={k:int(v) for k,v in vc.items()}
            L.append(f'{b} {band}x misses {len(mi)}: '+', '.join(f'{k} {int(vc.get(k,0))} ({vc.get(k,0)/len(mi):.3f})' for k in ['BLOWUP','STAR-QUIET','OTHER'])+f'; median busts {mi.nbust.median():.0f}; 1-bust {float((mi.nbust==1).mean()):.3f}')
            if b=='G2':
                sq=mi[mi.cls=='STAR-QUIET']
                if len(sq): L.append(f'   STAR-QUIET busting legs that are top2: {sq.ntop2bust.sum()}/{sq.nbust.sum()} ({sq.ntop2bust.sum()/sq.nbust.sum():.3f}) vs top2 share of legs on those tickets {sq.ntop2.sum()/sq.legs.sum():.3f}')
                kc=collections.Counter(); 
                for r in sq.drop_duplicates(['date','gids']).itertuples():
                    for leg,gid in zip(str(r.bustlegs).split('||'),str(r.bustgid).split(';')): kc[(leg,gid)]+=1
                for (leg,gid),v in kc.most_common(10):
                    rr_=gm.loc[gid]; L.append(f'   star-quiet killer {leg} | {r_ if False else ""}{rr_.date} {rr_.away}@{rr_.home} {rr_.goals:.0f}g x{v}')
                bl=mi[mi.cls=='BLOWUP']; bgc=collections.Counter()
                for r in bl.itertuples():
                    c_=collections.Counter(str(r.bustgid).split(';')); g_,n_=c_.most_common(1)[0]; bgc[g_]+=1
                L.append('   top blowup games (tickets killed): '+'; '.join(f'{gm.loc[g_,"date"]} {gm.loc[g_,"away"]}@{gm.loc[g_,"home"]} {gm.loc[g_,"goals"]:.0f}g x{v}' for g_,v in bgc.most_common(8)))
    L.append('## Autopsy — single-leg killers and cashed sets (G3/G4)')
    for b in ('G3','G4'):
        for band in (250,500):
            s=t[(t.build==b)&(t.band==band)]; mi=s[s.hit==0]
            one=mi[mi.nbust==1].drop_duplicates(['date','gids'])
            kc=collections.Counter(zip(one.bustlegs,one.bustgid))
            L.append(f'{b} {band}x 1-bust killers: '+'; '.join(f'{k[0]} ({gm.loc[k[1],"away"]}@{gm.loc[k[1],"home"]} {gm.loc[k[1],"goals"]:.0f}g) x{v}' for k,v in kc.most_common(6)))
            hit=s[s.hit==1].drop_duplicates(['date','gids'])
            L.append(f'   cashed: '+'; '.join(f'{r.date} '+' + '.join(f'{gm.loc[x,"away"]}@{gm.loc[x,"home"]} {gm.loc[x,"goals"]:.0f}g' for x in r.gids.split('|')) for r in hit.head(5).itertuples()))
    seeds=list(range(3001,3006)); SB=['G2','G3','G4']+(['G2D'] if SEP else [])
    with Pool(5) as pp: res=pp.map(simulate,[(sd,SB) for sd in seeds])
    T=pd.concat([r[0] for r in res]); T.to_csv(H/'seed_tickets.csv',index=False)
    Fs=pd.concat([r[1] for r in res])
    L.append('## Seeds 3001-3005')
    for b in SB[1:]:
        for band in BANDS:
            diffs=[paired(T[T.seed==sd],b,'G2',band)[1] for sd in seeds]; s=T[T.band==band]
            PQ,pq=tratio(s[s.build==b]) if (s.build==b).any() else (float('nan'),[float('nan')]*2); PN,pn=tratio(s[s.build=='G2'])
            npos=int(np.nansum(np.array(diffs)>0)); cl='SIGN-STABLE' if npos>=4 and PQ>PN else ('SIGN-STABLE-NEG' if npos<=1 and PQ<PN else 'UNSTABLE')
            bs=Fs[(Fs.build==b)&(Fs.band==band)].built.mean(); bn=Fs[(Fs.build=='G2')&(Fs.band==band)].built.mean()
            J['seeds'][f'{b}_{band}']=dict(diffs=diffs,Q=PQ,Q_ci=pq,N=PN,N_ci=pn,call=cl,built=float(bs),builtG2=float(bn))
            L.append(f'{b}-G2 {band}x diffs '+' '.join(f'{v:+.2f}' for v in diffs)+f' | pooled {b} {PQ:.2f} [{pq[0]:.2f}, {pq[1]:.2f}] G2 {PN:.2f} [{pn[0]:.2f}, {pn[1]:.2f}] | built {bs:.2f} vs {bn:.2f} | {cl}')
    txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n'); (H/'results.json').write_text(json.dumps(J,indent=1,default=str))
