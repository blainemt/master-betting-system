#!/usr/bin/env python3
"""Round 029 runner. See PREREG.md. Paper only, read-only inputs."""
import numpy as np, pandas as pd, math, json, collections
from multiprocessing import Pool
import sig029 as S
r26=S.r26; H=S.H; P=S.P; GF=S.GF
NB=2000; L=[]; J={'h1':{},'tickets':{},'paired':{},'seeds':{}}
def pct(x,q):
    x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
def auc(s,y):
    s=np.asarray(s); y=np.asarray(y); p=s[y==1]; n=s[y==0]
    if len(p)==0 or len(n)==0: return np.nan
    return float(((p[:,None]>n[None,:]).sum()+0.5*(p[:,None]==n[None,:]).sum())/(len(p)*len(n)))
def h1(col,sub):
    s=sub.dropna(subset=[col,'goals']); d=np.array(sorted(s.date.unique())); byd={k:v for k,v in s.groupby('date')}
    rng=np.random.default_rng(2929); A=[];D=[];R=[]
    top=s[col+'_top']==1
    for _ in range(NB):
        b=pd.concat([byd[x] for x in rng.choice(d,len(d))]); A.append(auc(b[col],b.blow))
        t=b[b[col+'_top']==1]; o=b[b[col+'_top']==0]; D.append(t.blow.mean()-o.blow.mean() if len(t) and len(o) else np.nan)
        R.append(b[[col,'goals']].corr('spearman').iloc[0,1])
    return dict(n=len(s),n9=int(s.blow.sum()),auc=auc(s[col],s.blow),auc_ci=[pct(A,2.5),pct(A,97.5)],
                top9=float(s[top].blow.mean()),rest9=float(s[~top].blow.mean()),diff_ci=[pct(D,2.5),pct(D,97.5)],
                rho=float(s[[col,'goals']].corr('spearman').iloc[0,1]),rho_ci=[pct(R,2.5),pct(R,97.5)],topgoals=float(s[top].goals.mean()),restgoals=float(s[~top].goals.mean()))
GF['BXS_top']=np.where(GF.BXS.isna(),np.nan,(GF.BXS>=GF.BXS.quantile(2/3)).astype(float))
L.append(f'Games with goals {GF.goals.notna().sum()}; 9+ goal games {int((GF.goals>=9).sum())}; BX present {GF.BX.notna().sum()}')
L.append('## H1 — 9+ goal games by pregame signal (date-clustered 95% CI)')
for col in ['BX','MM','BXS']:
    for per,sub in [('all',GF),('OctNov',GF[GF.period=='OctNov']),('Dec',GF[GF.period=='Dec'])]:
        x=h1(col,sub); J['h1'][f'{col}_{per}']=x
        L.append(f'{col:3s} {per:6s} n {x["n"]} (9+: {x["n9"]}) AUC {x["auc"]:.3f} [{x["auc_ci"][0]:.3f}, {x["auc_ci"][1]:.3f}] | 9+ rate top third {x["top9"]:.3f} vs rest {x["rest9"]:.3f}, diff [{x["diff_ci"][0]:+.3f}, {x["diff_ci"][1]:+.3f}] | goals {x["topgoals"]:.2f} vs {x["restgoals"]:.2f} | rho {x["rho"]:+.3f} [{x["rho_ci"][0]:+.3f}, {x["rho_ci"][1]:+.3f}]')
a=J['h1']['BX_all']; pa=[J['h1'][f'BX_{p}']['auc'] for p in ('OctNov','Dec')]
call='SEPARATES' if a['auc_ci'][0]>0.5 and all(v>0.5 for v in pa) else ('FAILS' if a['auc_ci'][1]<0.55 or any(v<0.5 for v in pa) else 'INCONCLUSIVE')
J['h1']['call']=call; L.append(f'H1 (BX) call: {call}')
# ---------- tickets
GM=GF.set_index('gid'); POOL={}
for (dt,gid),gg in P.groupby(['date','gid']):
    POOL[(dt,gid)]=dict(ask=gg.no_ask.values.astype(float),y=gg.y.values,tier=gg.tier.values.astype(int),ttl=(gg.title.astype(str)+' ['+gg.no_ask.round(2).astype(str)+'] '+gg.role).values)
ALL={dt:sorted(set(gg.gid)) for dt,gg in P.groupby('date')}
def keep(x,col): return GM.loc[x,col+'_top']!=1
def sel(x): return GM.loc[x,'SEL']==1
POOLS={}
for dt,v in ALL.items():
    POOLS[dt]=dict(NR=v,NRX=[x for x in v if keep(x,'BX')],SS=[x for x in v if sel(x)],SSX=[x for x in v if sel(x) and keep(x,'BX')],
                   NRM=[x for x in v if keep(x,'MM')],SSM=[x for x in v if sel(x) and keep(x,'MM')])
PRIM=['NR','NRX','SS','SSX']
dates_sel=sorted(dt for dt in ALL if all(len(POOLS[dt][a])>=2 for a in PRIM))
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
            picks={a:(list(rng.choice(POOLS[date][a],2,replace=False)) if len(POOLS[date][a])>=2 else None) for a in arms}
            for b in arms:
                sl=picks[b]
                if sl is None: continue
                parts=[POOL[(date,x)] for x in sl]; Pq={k:np.concatenate([p[k] for p in parts]) for k in parts[0]}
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
                    out.append((seed,date,di,b,band,'|'.join(sl),int(Pq['y'][o].all()),float(-np.log(ask[o]).sum()),len(o),int(np.bincount(gix[o]).max()),
                                '||'.join(Pq['ttl'][bust]),';'.join(str(sl[k]) for k in gix[bust]),len(bust)))
    t=pd.DataFrame(out,columns=['seed','date','draw','build','band','gids','hit','lask','legs','maxgame','bustlegs','bustgid','nbust'])
    t['pay']=np.minimum(np.exp(t.lask-logM(t.legs)),1000.0); t['imp']=1/t.pay; t['pnl']=t.hit*t.pay-1
    t['pay2']=np.minimum(np.exp(t.lask-logMc(t.legs,t.maxgame)),1000.0); t['imp2']=1/t.pay2; t['pnl2']=t.hit*t.pay2-1
    return t,pd.DataFrame(feas,columns=['seed','date','draw','build','band','built'])
dates=np.array(dates_sel); IDX=np.random.default_rng(2930).integers(0,len(dates),(NB,len(dates)))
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
CMP=[('NRX','NR'),('SSX','SS'),('NRM','NR'),('SSM','SS')]
if __name__=='__main__':
    ARMS=['NR','NRX','SS','SSX','NRM','SSM']
    t,F=simulate((29,ARMS)); t.to_csv(H/'tickets.csv',index=False)
    L.append(f'## Tickets, main seed 29; {len(dates_sel)} dates ({dates_sel[0]}..{dates_sel[-1]}); games/date median NR {np.median([len(POOLS[d]["NR"]) for d in dates_sel]):.0f} NRX {np.median([len(POOLS[d]["NRX"]) for d in dates_sel]):.0f} SS {np.median([len(POOLS[d]["SS"]) for d in dates_sel]):.0f} SSX {np.median([len(POOLS[d]["SSX"]) for d in dates_sel]):.0f}')
    L.append('| arm | band | built | tickets | legs (maxgame) | hits (slates) | R_adj [CI] | $1 P&L | R_adj conc [CI] |'); L.append('|---|---|---|---|---|---|---|---|---|')
    for b in ARMS:
        for band in BANDS:
            s=t[(t.build==b)&(t.band==band)]; m=(F.build==b)&(F.band==band); bs=float(F[m].built.mean()) if m.any() else 0
            if len(s)==0: L.append(f'| {b} | {band}x | {bs:.2f} | 0 |'); continue
            Rv,rc=tratio(s); R2,rc2=tratio(s,'imp2'); sh=int(s.groupby('date').hit.max().sum())
            J['tickets'][f'{b}_{band}']=dict(n=len(s),built=bs,hits=int(s.hit.sum()),slates=sh,R=Rv,R_ci=rc,R2=R2,R2_ci=rc2,pnl=float(s.pnl.mean()),hitdates=sorted(s[s.hit==1].date.unique().tolist()))
            L.append(f'| {b} | {band}x | {bs:.2f} | {len(s)} | {s.legs.mean():.1f} ({s.maxgame.mean():.1f}) | {int(s.hit.sum())} ({sh}) | {Rv:.2f} [{rc[0]:.2f}, {rc[1]:.2f}] | {s.pnl.mean():+.2f} | {R2:.2f} [{rc2[0]:.2f}, {rc2[1]:.2f}] |')
    L.append('## Paired screened vs unscreened (same date and draw, both built): $1 P&L diff [95%]; conc-markup diff')
    for b,ref in CMP:
        for band in BANDS:
            n,dm,c=paired(t,b,ref,band); n2,dm2,c2=paired(t,b,ref,band,'pnl2')
            fb=F[(F.build==b)&(F.band==band)].built.mean()-F[(F.build==ref)&(F.band==band)].built.mean()
            J['paired'][f'{b}-{ref}_{band}']=dict(n=n,diff=dm,ci=c,conc=dm2,conc_ci=c2,built_diff=float(fb),call=callf(c) if n else 'NA')
            L.append(f'{b}-{ref} {band}x: pairs {n} diff {dm:+.2f} [{c[0]:+.2f}, {c[1]:+.2f}] conc {dm2:+.2f} [{c2[0]:+.2f}, {c2[1]:+.2f}] built diff {fb:+.2f} -> {callf(c) if n else "NA"}'+(' PRIMARY' if band==250 and b in ('NRX','SSX') else ''))
    t['period']=np.where(t.date<'2026-12-01','OctNov','Dec')
    L.append('## By period (250x/500x: hits (slates) R_adj)')
    for per in ('OctNov','Dec'):
        for b in PRIM:
            row=[]
            for band in (250,500,1000):
                s=t[(t.build==b)&(t.band==band)&(t.period==per)]
                row.append(f'{band}x n{len(s)} hits {int(s.hit.sum())} ({s[s.hit==1].date.nunique()}) R {s.hit.sum()/max(s.imp.sum(),1e-9):.2f}')
            L.append(f'{per} {b}: '+' | '.join(row))
    L.append('## Autopsy')
    def lab(x):
        r=GM.loc[x]; return f'{r.away}@{r.home} {r.goals:.0f}g BX {r.BX:.2f} MM {r.MM:.2f} SEL {r.SEL}'
    g9=GF[GF.goals>=9]
    L.append(f'9+ goal games with BX: {g9.BX.notna().sum()}; screened out by BX top third {int((g9.BX_top==1).sum())}, kept {int((g9.BX_top==0).sum())}; by MM top third {int((g9.MM_top==1).sum())}')
    L.append('   kept 9+ games (BX, MM, SEL): '+'; '.join(f'{r.date} {r.away}@{r.home} {r.goals:.0f}g BX {r.BX:.2f} MM {r.MM:.2f}' for r in g9[g9.BX_top==0].sort_values('goals',ascending=False).head(10).itertuples()))
    for b in ('SSX','NRX'):
        for band in (250,500):
            s=t[(t.build==b)&(t.band==band)]; mi=s[s.hit==0]
            if len(mi)==0: continue
            L.append(f'{b} {band}x misses {len(mi)}: median busts {mi.nbust.median():.0f}; 1-bust {float((mi.nbust==1).mean()):.3f}; <=2 {float((mi.nbust<=2).mean()):.3f}')
            one=mi[mi.nbust==1].drop_duplicates(['date','gids'])
            for k,v in collections.Counter(zip(one.bustlegs,one.bustgid)).most_common(8): L.append(f'   killer {k[0]} | {lab(k[1])} x{v}')
            bg=collections.Counter(x for v in mi.bustgid for x in str(v).split(';') if x); gl=collections.Counter(); [gl.update(v.split('|')) for v in mi.gids]
            worst=sorted(gl,key=lambda x:-bg[x]/max(gl[x],1))[:6]
            L.append('   most-busting games: '+'; '.join(f'{GM.loc[x,"date"]} {lab(x)} {bg[x]/gl[x]:.1f}' for x in worst))
            hit=s[s.hit==1].drop_duplicates(['date','gids'])
            L.append('   cashed pairs: '+'; '.join(f'{r.date} '+' + '.join(lab(x) for x in r.gids.split('|')) for r in hit.head(6).itertuples()))
    seeds=list(range(2901,2906))
    with Pool(5) as pp: res=pp.map(simulate,[(sd,PRIM) for sd in seeds])
    T=pd.concat([r[0] for r in res]); T.to_csv(H/'seed_tickets.csv',index=False)
    L.append('## Seeds 2901-2905')
    for b,ref in CMP[:2]:
        for band in BANDS:
            diffs=[paired(T[T.seed==sd],b,ref,band)[1] for sd in seeds]; s=T[T.band==band]
            PQ,pq=tratio(s[s.build==b]); PN,pn=tratio(s[s.build==ref])
            npos=int(np.nansum(np.array(diffs)>0)); cl='SIGN-STABLE' if npos>=4 and PQ>PN else ('SIGN-STABLE-NEG' if npos<=1 and PQ<PN else 'UNSTABLE')
            J['seeds'][f'{b}-{ref}_{band}']=dict(diffs=diffs,Q=PQ,Q_ci=pq,N=PN,N_ci=pn,call=cl)
            L.append(f'{b}-{ref} {band}x diffs '+' '.join(f'{v:+.2f}' for v in diffs)+f' | pooled {b} {PQ:.2f} [{pq[0]:.2f}, {pq[1]:.2f}] {ref} {PN:.2f} [{pn[0]:.2f}, {pn[1]:.2f}] | {cl}')
    txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n'); (H/'results.json').write_text(json.dumps(J,indent=1,default=str))
