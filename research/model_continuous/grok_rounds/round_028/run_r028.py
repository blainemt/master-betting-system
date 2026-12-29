#!/usr/bin/env python3
"""Round 028 runner. See PREREG.md. Paper only, read-only inputs."""
import numpy as np, pandas as pd, math, json, collections
from multiprocessing import Pool
import sig028 as S
r26=S.r26; H=S.H; P=S.P; GF=S.GF
NB=2000; L=[]; J={'h1':{},'legR':{},'tickets':{},'paired':{},'seeds':{}}
def pct(x,q):
    x=np.asarray(x); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
g=GF.dropna(subset=['goals']).copy()
def gdiff(col,sub):
    s=sub.dropna(subset=[col]); d=np.array(sorted(s.date.unique()))
    if len(d)==0 or s[col].nunique()<2: return None
    a=s[s[col]==1].groupby('date').goals.agg(['sum','count']).reindex(d).fillna(0).values
    b=s[s[col]==0].groupby('date').goals.agg(['sum','count']).reindex(d).fillna(0).values
    I=np.random.default_rng(2828).integers(0,len(d),(NB,len(d))); A=a[I].sum(1); B=b[I].sum(1)
    with np.errstate(all='ignore'): r=A[:,0]/A[:,1]-B[:,0]/B[:,1]
    return dict(f=float(s[s[col]==1].goals.mean()),nf=int((s[col]==1).sum()),u=float(s[s[col]==0].goals.mean()),nu=int((s[col]==0).sum()),
                diff=float(s[s[col]==1].goals.mean()-s[s[col]==0].goals.mean()),ci=[pct(r,2.5),pct(r,97.5)])
L.append(f'Eligible games {len(GF)}, with final goals {len(g)}; mean goals {g.goals.mean():.2f}')
L.append('## H1 — actual goals, flagged vs not (date-clustered 95% CI)')
for col in ['SEL','BK','BK_PROJ','BK_LAST','BK_SD','B2B']:
    for per,sub in [('all',g),('OctNov',g[g.period=='OctNov']),('Dec',g[g.period=='Dec'])]:
        x=gdiff(col,sub); J['h1'][f'{col}_{per}']=x
        L.append(f'{col:8s} {per:6s} '+('n/a' if x is None else f'{x["f"]:.2f} (n {x["nf"]}) vs {x["u"]:.2f} (n {x["nu"]}) diff {x["diff"]:+.2f} [{x["ci"][0]:+.2f}, {x["ci"][1]:+.2f}]'))
a=J['h1']['SEL_all']; po=[J['h1'][f'SEL_{p}']['diff'] for p in ('OctNov','Dec')]
H1='REPLICATES' if a['ci'][1]<0 and all(v<0 for v in po) else ('FAILS' if a['ci'][0]>0 or (po[0]<0)!=(po[1]<0) else 'INCONCLUSIVE')
J['h1']['call']=H1; L.append(f'H1 (SEL) call: {H1}')
# round 027 leg-derived definition, for reconciliation
P2=P.merge(GF[['gid','SEL','BK','B2B']],on='gid',how='left')
r27=P2.groupby('gid').oppg.apply(lambda s:(s=='BACKUP').any()).rename('bk27').reset_index().merge(g[['gid','goals','BK']],on='gid')
L.append(f'Reconcile: round-027 leg-derived BK flag {int(r27.bk27.sum())} games; agrees with BK on {float((r27.bk27==(r27.BK==1)).mean()):.2f} of games; goals bk27 {r27[r27.bk27].goals.mean():.2f} vs {r27[~r27.bk27].goals.mean():.2f}')
# leg-level R by SEL
ld=np.array(sorted(P2.date.unique())); LI=np.random.default_rng(2829).integers(0,len(ld),(NB,len(ld)))
def lagg(s): return s.groupby('date')[['y','no_ask']].sum().reindex(ld).fillna(0).values
a1=lagg(P2[P2.SEL==1]); a0=lagg(P2[P2.SEL==0]); A=a1[LI].sum(1); B=a0[LI].sum(1)
rr=(A[:,0]/A[:,1])/(B[:,0]/B[:,1]); pt=(a1[:,0].sum()/a1[:,1].sum())/(a0[:,0].sum()/a0[:,1].sum())
J['legR']=dict(r=float(pt),ci=[pct(rr,2.5),pct(rr,97.5)],n1=int((P2.SEL==1).sum()),n0=int((P2.SEL==0).sum()))
L.append(f'Leg R ratio SEL/non-SEL games: {pt:.3f} [{pct(rr,2.5):.3f}, {pct(rr,97.5):.3f}] (legs {J["legR"]["n1"]} / {J["legR"]["n0"]})')
# ---------- tickets
GM=GF.set_index('gid'); POOL={}
for (dt,gid),gg in P2.groupby(['date','gid']):
    POOL[(dt,gid)]=dict(ask=gg.no_ask.values.astype(float),y=gg.y.values,tier=gg.tier.values.astype(int),
        ttl=(gg.title.astype(str)+' ['+gg.no_ask.round(2).astype(str)+'] '+gg.role).values)
ALL={dt:sorted(set(gg.gid)) for dt,gg in P2.groupby('date')}
SELG={dt:[x for x in v if GM.loc[x,'SEL']==1] for dt,v in ALL.items()}
BKG={dt:[x for x in v if GM.loc[x,'BK']==1] for dt,v in ALL.items()}
dates_sel=sorted(dt for dt in ALL if len(SELG[dt])>=2)
BANDS=r26.BANDS; logM=r26.logM; logMc=r26.logMc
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
            picks={'NR':list(rng.choice(ALL[date],2,replace=False)),'SS':list(rng.choice(SELG[date],2,replace=False))}
            if 'BKS' in arms: picks['BKS']=list(rng.choice(BKG[date],2,replace=False)) if len(BKG[date])>=2 else None
            if 'S1' in arms:
                a_=rng.choice(SELG[date]); rest=[x for x in ALL[date] if x!=a_]; picks['S1']=[a_,rng.choice(rest)]
            for b in arms:
                sel=picks.get(b)
                if sel is None: continue
                parts=[POOL[(date,x)] for x in sel]; Pq={k:np.concatenate([p[k] for p in parts]) for k in parts[0]}
                gix=np.concatenate([np.full(len(p['ask']),i) for i,p in enumerate(parts)]); ask,tier=Pq['ask'],Pq['tier']
                groups=[np.flatnonzero(tier==1),np.flatnonzero(tier==2)]; avail=np.concatenate(groups)
                for band,(lo,hi) in BANDS.items():
                    o=None
                    if -np.log(ask[avail]).sum()-logM(len(avail))>=math.log(lo):
                        for _ in range(30):
                            o=build_once(ask,groups,lo,hi)
                            if o is not None: break
                    feas.append((seed,date,di,b,band,o is not None))
                    if o is None: continue
                    bust=[i for i in o if Pq['y'][i]==0]
                    out.append((seed,date,di,b,band,'|'.join(sel),int(Pq['y'][o].all()),float(-np.log(ask[o]).sum()),len(o),int(np.bincount(gix[o]).max()),
                                '||'.join(Pq['ttl'][bust]),';'.join(str(sel[k]) for k in gix[bust]),len(bust)))
    t=pd.DataFrame(out,columns=['seed','date','draw','build','band','gids','hit','lask','legs','maxgame','bustlegs','bustgid','nbust'])
    t['pay']=np.minimum(np.exp(t.lask-logM(t.legs)),1000.0); t['imp']=1/t.pay; t['pnl']=t.hit*t.pay-1
    t['pay2']=np.minimum(np.exp(t.lask-logMc(t.legs,t.maxgame)),1000.0); t['imp2']=1/t.pay2; t['pnl2']=t.hit*t.pay2-1
    return t,pd.DataFrame(feas,columns=['seed','date','draw','build','band','built'])
dates=np.array(dates_sel); IDX=np.random.default_rng(2830).integers(0,len(dates),(NB,len(dates)))
def dagg(s,cols): return s.groupby('date')[cols].sum().reindex(dates).fillna(0).values
def tratio(s,den='imp'):
    a=dagg(s,['hit',den]); Sm=a[IDX].sum(1)
    with np.errstate(all='ignore'): r=Sm[:,0]/Sm[:,1]
    return float(a[:,0].sum()/a[:,1].sum()),[pct(r,2.5),pct(r,97.5)]
def paired(t,b,band,col='pnl'):
    a_=t[(t.build==b)&(t.band==band)].set_index(['date','draw']); n_=t[(t.build=='NR')&(t.band==band)].set_index(['date','draw'])
    w=a_[[col]].join(n_[[col]],lsuffix='_q',rsuffix='_n',how='inner').reset_index()
    if len(w)==0: return 0,float('nan'),[float('nan')]*2
    w['d']=w[col+'_q']-w[col+'_n']; a=w.groupby('date').d.sum().reindex(dates).fillna(0).values; c=w.groupby('date').size().reindex(dates).fillna(0).values
    Sm=a[IDX].sum(1)/np.maximum(c[IDX].sum(1),1); return len(w),float(w.d.mean()),[pct(Sm,2.5),pct(Sm,97.5)]
def callf(c): return 'SUPPORTED' if c[0]>0 else ('REFUTED' if c[1]<0 else 'INCONCLUSIVE')
if __name__=='__main__':
    ARMS=['NR','SS','BKS','S1']
    t,F=simulate((28,ARMS)); t.to_csv(H/'tickets.csv',index=False)
    L.append(f'## Tickets, main seed 28; {len(dates_sel)} dates with >=2 SEL games ({dates_sel[0]}..{dates_sel[-1]})')
    L.append('| arm | band | built | tickets | legs (maxgame) | hits (slates) | R_adj [CI] | $1 P&L | R_adj conc [CI] |'); L.append('|---|---|---|---|---|---|---|---|---|')
    for b in ARMS:
        for band in BANDS:
            s=t[(t.build==b)&(t.band==band)]; bs=float(F[(F.build==b)&(F.band==band)].built.mean()) if ((F.build==b)&(F.band==band)).any() else 0
            if len(s)==0: L.append(f'| {b} | {band}x | {bs:.2f} | 0 |'); continue
            Rv,rc=tratio(s); R2,rc2=tratio(s,'imp2'); sh=int(s.groupby('date').hit.max().sum())
            J['tickets'][f'{b}_{band}']=dict(n=len(s),built=bs,hits=int(s.hit.sum()),slates=sh,R=Rv,R_ci=rc,R2=R2,R2_ci=rc2,pnl=float(s.pnl.mean()),hitdates=sorted(s[s.hit==1].date.unique().tolist()))
            L.append(f'| {b} | {band}x | {bs:.2f} | {len(s)} | {s.legs.mean():.1f} ({s.maxgame.mean():.1f}) | {int(s.hit.sum())} ({sh}) | {Rv:.2f} [{rc[0]:.2f}, {rc[1]:.2f}] | {s.pnl.mean():+.2f} | {R2:.2f} [{rc2[0]:.2f}, {rc2[1]:.2f}] |')
    L.append('## Paired vs NR (same date and draw, both built): $1 P&L diff [95%]; conc-markup diff')
    for b in ARMS[1:]:
        for band in BANDS:
            n,dm,c=paired(t,b,band); n2,dm2,c2=paired(t,b,band,'pnl2')
            fb=F[(F.build==b)&(F.band==band)].built.mean()-F[(F.build=='NR')&(F.band==band)].built.mean()
            J['paired'][f'{b}_{band}']=dict(n=n,diff=dm,ci=c,conc=dm2,conc_ci=c2,built_diff=float(fb),call=callf(c) if n else 'NA')
            L.append(f'{b} {band}x: pairs {n} diff {dm:+.2f} [{c[0]:+.2f}, {c[1]:+.2f}] conc {dm2:+.2f} [{c2[0]:+.2f}, {c2[1]:+.2f}] built diff {fb:+.2f} -> {callf(c) if n else "NA"}'+(' PRIMARY' if (b,band)==('SS',250) else ''))
    L.append('## By period (R_adj, hits/slates)')
    t['period']=np.where(t.date<'2026-12-01','OctNov','Dec')
    for per in ('OctNov','Dec'):
        for b in ('NR','SS'):
            row=[]
            for band in BANDS:
                s=t[(t.build==b)&(t.band==band)&(t.period==per)]
                row.append(f'{band}x n{len(s)} hits {int(s.hit.sum())} ({s[s.hit==1].date.nunique()}) R {s.hit.sum()/s.imp.sum():.2f}' if len(s) else f'{band}x n0')
            L.append(f'{per} {b}: '+' | '.join(row))
    L.append('## Autopsy')
    gm=GF.set_index('gid')
    def lab(x): 
        r=gm.loc[x]; return f'{r.away}@{r.home} {r.goals:.0f}g BK{r.BK} B2B{r.B2B}'
    for b in ('SS','NR'):
        for band in (250,500):
            s=t[(t.build==b)&(t.band==band)]; mi=s[s.hit==0]
            if len(mi)==0: continue
            L.append(f'{b} {band}x misses {len(mi)}: median busts {mi.nbust.median():.0f}; 1-bust {float((mi.nbust==1).mean()):.3f}; <=2 {float((mi.nbust<=2).mean()):.3f}')
            one=mi[mi.nbust==1].drop_duplicates(['date','gids'])
            for k,v in collections.Counter(zip(one.bustlegs,one.bustgid)).most_common(8): L.append(f'   killer {k[0]} | {lab(k[1])} x{v}')
            bg=collections.Counter(x for v in mi.bustgid for x in str(v).split(';') if x)
            gl=collections.Counter(); [gl.update(v.split('|')) for v in mi.gids]
            worst=sorted(gl,key=lambda x:-bg[x]/max(gl[x],1))[:6]
            L.append('   most-busting games (busts per ticket containing it): '+'; '.join(f'{s_.date if False else ""}{lab(x)} {bg[x]/gl[x]:.1f}' for x in worst))
            hit=s[s.hit==1].drop_duplicates(['date','gids'])
            L.append('   cashed pairs: '+'; '.join(f'{r.date} '+' + '.join(lab(x) for x in r.gids.split('|')) for r in hit.head(8).itertuples()))
    seeds=list(range(2801,2806))
    with Pool(5) as pp: res=pp.map(simulate,[(sd,['NR','SS']) for sd in seeds])
    T=pd.concat([r[0] for r in res]); T.to_csv(H/'seed_tickets.csv',index=False)
    L.append('## Seeds 2801-2805: SS vs NR')
    for band in BANDS:
        diffs=[paired(T[T.seed==sd],'SS',band)[1] for sd in seeds]; s=T[T.band==band]
        PQ,pq=tratio(s[s.build=='SS']); PN,pn=tratio(s[s.build=='NR'])
        npos=int(np.nansum(np.array(diffs)>0)); cl='SIGN-STABLE' if npos>=4 and PQ>PN else ('SIGN-STABLE-NEG' if npos<=1 and PQ<PN else 'UNSTABLE')
        J['seeds'][str(band)]=dict(diffs=diffs,SS=PQ,SS_ci=pq,NR=PN,NR_ci=pn,call=cl)
        L.append(f'{band}x diffs '+' '.join(f'{v:+.2f}' for v in diffs)+f' | pooled SS {PQ:.2f} [{pq[0]:.2f}, {pq[1]:.2f}] NR {PN:.2f} [{pn[0]:.2f}, {pn[1]:.2f}] | {cl}')
    txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n'); (H/'results.json').write_text(json.dumps(J,indent=1,default=str))
