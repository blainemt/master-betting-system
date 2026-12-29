#!/usr/bin/env python3
"""Round 027 runner. See PREREG.md. Paper only, read-only inputs."""
import numpy as np, pandas as pd, math, json, collections, sys
from multiprocessing import Pool
import sig027 as S
r26=S.r26; H=S.H
P=S.PF[S.PF.elig].copy(); P['y']=P.y.astype(int)
NB=2000
ldates=np.array(sorted(P.date.unique())); LI=np.random.default_rng(2727).integers(0,len(ldates),(NB,len(ldates)))
def agg(s): return s.groupby('date')[['y','no_ask']].sum().reindex(ldates).fillna(0).values
def pct(x,q): x=x[np.isfinite(x)]; return float(np.percentile(x,q))
def lr(s):
    a=agg(s); Sm=a[LI].sum(1)
    with np.errstate(all='ignore'): r=Sm[:,0]/Sm[:,1]
    return float(a[:,0].sum()/a[:,1].sum()),[pct(r,2.5),pct(r,97.5)],a
def rr(a,b):
    A=a[LI].sum(1); B=b[LI].sum(1)
    with np.errstate(all='ignore'): r=(A[:,0]/A[:,1])/(B[:,0]/B[:,1])
    pt=float((a[:,0].sum()/a[:,1].sum())/(b[:,0].sum()/b[:,1].sum()))
    return pt,[pct(r,2.5),pct(r,97.5)],[pct(r,0.4167),pct(r,99.5833)]
L=[]; J={'stage1':{},'sens':{},'stage2':{},'xp2':{},'autopsy':{}}
L.append(f'Eligible HY NHL legs {len(P)}; dates {ldates[0]}..{ldates[-1]} ({len(ldates)}); overall R {lr(P)[0]:.3f}')
SIG=[('mv','DEMOTED','UNCH','>'),('mv','PROMOTED','UNCH','<'),('b2b','B2B','REST','>'),('oppg','BACKUP','USUAL','<'),('form','COLD','NEUTRAL','>'),('form','HOT','NEUTRAL','<')]
L.append('## Stage 1 — leg level, R by group (date-clustered 95% CI)')
for col in ['mv','b2b','oppb2b','oppg','form']:
    for g,s in P.groupby(col):
        if len(s)<30: continue
        v,cc,_=lr(s); L.append(f'{col:6s} {g:9s} n {len(s):5d} NO win {s.y.mean():.3f} ask {s.no_ask.mean():.3f} R {v:.3f} [{cc[0]:.3f}, {cc[1]:.3f}]')
L.append('## Primary contrasts: ratio [95%] [Bonferroni 99.17%]')
CLEAR=[]
for col,a,b,exp in SIG:
    A=P[P[col]==a]; B=P[P[col]==b]
    pt,c95,cb=rr(agg(A),agg(B)); clear=(cb[0]>1) or (cb[1]<1)
    dirok=(pt>1)==(exp=='>')
    J['stage1'][f'{col}:{a}/{b}']=dict(nA=len(A),nB=len(B),r=pt,ci95=c95,ciB=cb,clear=clear,expected_dir=dirok)
    L.append(f'{col}: {a}/{b} n {len(A)}/{len(B)} ratio {pt:.3f} [{c95[0]:.3f}, {c95[1]:.3f}] [{cb[0]:.3f}, {cb[1]:.3f}] expected {exp}1 dir {"ok" if dirok else "opposite"} -> {"CLEAR" if clear else "not clear"}')
    if clear: CLEAR.append((col,a,b,pt))
L.append('## Secondary')
for col,a,b in [('oppb2b','B2B','REST')]:
    pt,c95,cb=rr(agg(P[P[col]==a]),agg(P[P[col]==b])); J['sens'][f'{col}:{a}/{b}']=dict(r=pt,ci95=c95); L.append(f'{col}: {a}/{b} {pt:.3f} [{c95[0]:.3f}, {c95[1]:.3f}]')
Pp=P[P.proj==True]; pt,c95,_=rr(agg(Pp[Pp.mv=='DEMOTED']),agg(Pp[Pp.mv=='UNCH'])); L.append(f'projected-source captures only: DEMOTED/UNCH {pt:.3f} [{c95[0]:.3f}, {c95[1]:.3f}] n {(Pp.mv=="DEMOTED").sum()}'); J['sens']['proj_dem']=dict(r=pt,ci95=c95)
pt,c95,_=rr(agg(Pp[Pp.mv=='PROMOTED']),agg(Pp[Pp.mv=='UNCH'])); L.append(f'projected-source captures only: PROMOTED/UNCH {pt:.3f} [{c95[0]:.3f}, {c95[1]:.3f}] n {(Pp.mv=="PROMOTED").sum()}'); J['sens']['proj_pro']=dict(r=pt,ci95=c95)
Pg=P[P.gproj==True]; pt,c95,_=rr(agg(Pg[Pg.oppg=='BACKUP']),agg(Pg[Pg.oppg=='USUAL'])); L.append(f'projected-source goalie only: BACKUP/USUAL {pt:.3f} [{c95[0]:.3f}, {c95[1]:.3f}] n {(Pg.oppg=="BACKUP").sum()}'); J['sens']['proj_g']=dict(r=pt,ci95=c95)
P['zero5']=np.where(P.form=='UNK','UNK',np.where(P.recent5==0,'ZERO5','OTHER'))
pt,c95,_=rr(agg(P[P.zero5=='ZERO5']),agg(P[P.zero5=='OTHER'])); L.append(f'0 points in last 5 listed vs other: {pt:.3f} [{c95[0]:.3f}, {c95[1]:.3f}] n {(P.zero5=="ZERO5").sum()}'); J['sens']['zero5']=dict(r=pt,ci95=c95)
for col,a,b,_e in SIG:
    row=[]
    for fm in ['PTS k=2','AST k=1','AST k>=2']:
        A=P[(P[col]==a)&(P.fam==fm)]; B=P[(P[col]==b)&(P.fam==fm)]
        if len(A)>=40: pt,c95,_=rr(agg(A),agg(B)); row.append(f'{fm} {pt:.3f} [{c95[0]:.2f},{c95[1]:.2f}] n{len(A)}')
        else: row.append(f'{fm} n{len(A)}')
    L.append(f'  {col} {a}/{b} by family: '+' | '.join(row))
# --------- tickets
P['W']={}
WFLAG={}
for col,a,b,pt in CLEAR:
    worse=a if pt<1 else b; share=float((P[col]==worse).mean()); WFLAG[f'{col}:{worse}']=(col,worse,'drop' if share<=0.35 else 'order')
    L.append(f'Stage 2 armed: {col} worse side {worse} share {share:.2f} -> {WFLAG[f"{col}:{worse}"][2]}')
if not CLEAR: L.append('Stage 2 NOT run: no signal clearly separates (preregistered gate).')
POOL={}
for (dt,g),gg in P.groupby(['date','gid']):
    POOL[(dt,g)]=dict(ask=gg.no_ask.values.astype(float),y=gg.y.values,tier=gg.tier.values.astype(int),role=gg.role.values,
      mv=gg.mv.values,b2b=gg.b2b.values,oppg=gg.oppg.values,form=gg.form.values,
      ttl=(gg.title.astype(str)+' ['+gg.no_ask.round(2).astype(str)+'] '+gg.role+' mv='+gg.mv+' b2b='+gg.b2b+' oppg='+gg.oppg+' form='+gg.form).values)
GD={dt:sorted(set(gg.gid)) for dt,gg in P.groupby('date')}
dates_sel=sorted(dt for dt,g in GD.items() if len(g)>=2)
BANDS=r26.BANDS; logM=r26.logM; logMc=r26.logMc
def simulate(args):
    seed,builds=args; rng=np.random.default_rng(seed); out=[]; feas=[]
    def build_once(ask,groups,lo,hi):
        llo=math.log(lo); lhi=math.log(hi); lp=0.0; n=0
        order=np.concatenate([rng.permutation(gidx) for gidx in groups if len(gidx)])
        for i,j in enumerate(order):
            n+=1; lp-=math.log(ask[j]); u=lp-logM(n)
            if u>=llo: return None if u>lhi else order[:i+1]
        return None
    for date in dates_sel:
        gids=GD[date]
        for di in range(200):
            sel=list(rng.choice(gids,2,replace=False)); parts=[POOL[(date,x)] for x in sel]
            Pq={k:np.concatenate([p[k] for p in parts]) for k in parts[0]}
            gix=np.concatenate([np.full(len(p['ask']),i) for i,p in enumerate(parts)])
            ask,tier=Pq['ask'],Pq['tier']
            for b in builds:
                if b=='NR': keep=np.ones(len(ask),bool); first=None
                elif b=='XP2': keep=Pq['role']!='F_PP2'; first=None
                else:
                    col,worse,mode=WFLAG[b]; isW=Pq[col]==worse
                    if mode=='drop': keep=~isW; first=None
                    else: keep=np.ones(len(ask),bool); first=~isW
                if first is None: groups=[np.flatnonzero(keep&(tier==1)),np.flatnonzero(keep&(tier==2))]
                else: groups=[np.flatnonzero(first&(tier==1)),np.flatnonzero(first&(tier==2)),np.flatnonzero(~first&(tier==1)),np.flatnonzero(~first&(tier==2))]
                avail=np.concatenate(groups)
                for band,(lo,hi) in BANDS.items():
                    o=None
                    if len(avail) and -np.log(ask[avail]).sum()-logM(len(avail))>=math.log(lo):
                        for _ in range(30):
                            o=build_once(ask,groups,lo,hi)
                            if o is not None: break
                    feas.append((seed,date,di,b,band,o is not None))
                    if o is None: continue
                    y=Pq['y'][o]; bust=[i for i in o if Pq['y'][i]==0]
                    out.append((seed,date,di,b,band,'|'.join(sel),int(y.all()),float(-np.log(ask[o]).sum()),len(o),int(np.bincount(gix[o]).max()),
                        ';'.join(Pq['mv'][bust]),';'.join(Pq['b2b'][bust]),';'.join(Pq['oppg'][bust]),';'.join(Pq['form'][bust]),';'.join(Pq['role'][bust]),'||'.join(Pq['ttl'][bust]),len(bust),
                        ';'.join(Pq['mv'][o]),';'.join(Pq['oppg'][o]),';'.join(Pq['form'][o]),';'.join(Pq['b2b'][o])))
    t=pd.DataFrame(out,columns=['seed','date','draw','build','band','gids','hit','lask','legs','maxgame','bmv','bb2b','boppg','bform','brole','bustlegs','nbust','amv','aoppg','aform','ab2b'])
    t['pay']=np.minimum(np.exp(t.lask-logM(t.legs)),1000.0); t['imp']=1/t.pay; t['pnl']=t.hit*t.pay-1
    t['pay2']=np.minimum(np.exp(t.lask-logMc(t.legs,t.maxgame)),1000.0); t['imp2']=1/t.pay2
    return t,pd.DataFrame(feas,columns=['seed','date','draw','build','band','built'])
dates=np.array(dates_sel); IDX=np.random.default_rng(2626).integers(0,len(dates),(NB,len(dates)))
def dagg(s,cols): return s.groupby('date')[cols].sum().reindex(dates).fillna(0).values
def tratio(s,den='imp'):
    a=dagg(s,['hit',den]); Sm=a[IDX].sum(1)
    with np.errstate(all='ignore'): r=Sm[:,0]/Sm[:,1]
    return float(a[:,0].sum()/a[:,1].sum()),[pct(r,2.5),pct(r,97.5)]
def paired(t,b,band):
    a_=t[(t.build==b)&(t.band==band)].set_index(['date','draw']); n_=t[(t.build=='NR')&(t.band==band)].set_index(['date','draw'])
    w=a_[['pnl']].join(n_[['pnl']],lsuffix='_q',rsuffix='_n',how='inner').reset_index()
    if len(w)==0: return 0,float('nan'),[float('nan')]*2
    w['d']=w.pnl_q-w.pnl_n; a=w.groupby('date')[['d']].sum().reindex(dates).fillna(0).values[:,0]; c=w.groupby('date').size().reindex(dates).fillna(0).values
    Sm=a[IDX].sum(1)/np.maximum(c[IDX].sum(1),1)
    return len(w),float(w.d.mean()),[pct(Sm,2.5),pct(Sm,97.5)]
def callf(c): return 'SUPPORTED' if c[0]>0 else ('REFUTED' if c[1]<0 else 'INCONCLUSIVE')
if __name__=='__main__':
    BL=['NR','XP2']+list(WFLAG)
    t,F=simulate((27,BL)); t.to_csv(H/'tickets.csv',index=False)
    L.append('## Tickets, main seed 27 (R_adj = hits / sum(1/payout), round-021 markup; conc = round-025 concentration markup)')
    L.append('| build | band | built | tickets | legs (maxgame) | hits (slates) | R_adj [CI] | $1 P&L | R_adj conc [CI] |'); L.append('|---|---|---|---|---|---|---|---|---|')
    for b in BL:
        for band in BANDS:
            s=t[(t.build==b)&(t.band==band)]; bs=float(F[(F.build==b)&(F.band==band)].built.mean())
            if len(s)==0: L.append(f'| {b} | {band}x | {bs:.2f} | 0 |'); continue
            Rv,rc=tratio(s); R2,rc2=tratio(s,'imp2'); sh=int(s.groupby('date').hit.max().sum())
            J['stage2' if b not in ('NR','XP2') else 'xp2'][f'{b}_{band}']=dict(n=len(s),built=bs,hits=int(s.hit.sum()),slates=sh,R=Rv,R_ci=rc,R2=R2,R2_ci=rc2,pnl=float(s.pnl.mean()))
            L.append(f'| {b} | {band}x | {bs:.2f} | {len(s)} | {s.legs.mean():.1f} ({s.maxgame.mean():.1f}) | {int(s.hit.sum())} ({sh}) | {Rv:.2f} [{rc[0]:.2f}, {rc[1]:.2f}] | {s.pnl.mean():+.2f} | {R2:.2f} [{rc2[0]:.2f}, {rc2[1]:.2f}] |')
    L.append('## Paired vs NR (same pair, both built): $1 P&L diff [95% date-clustered]')
    for b in BL[1:]:
        for band in BANDS:
            n,dm,c=paired(t,b,band); bsd=float(F[(F.build==b)&(F.band==band)].built.mean()-F[(F.build=='NR')&(F.band==band)].built.mean())
            J['xp2' if b=='XP2' else 'stage2'][f'paired_{b}_{band}']=dict(n=n,diff=dm,ci=c,built_diff=bsd,call=callf(c) if n else 'NA')
            L.append(f'{b} {band}x: pairs {n} diff {dm:+.2f} [{c[0]:+.2f}, {c[1]:+.2f}] built-share diff {bsd:+.2f} -> {callf(c) if n else "NA"}'+(' (exploratory)' if b=='XP2' else ''))
    # autopsy NR misses, 250x and 500x
    L.append('## Autopsy — NR misses: busted-leg share by signal group vs leg share on the same tickets')
    for band in (250,500):
        s=t[(t.build=='NR')&(t.band==band)]; mi=s[s.hit==0]
        for bc,ac in [('bmv','amv'),('boppg','aoppg'),('bform','aform'),('bb2b','ab2b')]:
            bcn=collections.Counter(x for v in mi[bc] for x in str(v).split(';') if x); acn=collections.Counter(x for v in mi[ac] for x in str(v).split(';') if x)
            tb=sum(bcn.values()); ta=sum(acn.values())
            L.append(f'{band}x {bc[1:]}: '+' | '.join(f'{k} {bcn[k]/tb:.3f} of busts vs {acn[k]/ta:.3f} of legs' for k in sorted(acn,key=lambda k:-acn[k])))
        L.append(f'{band}x misses {len(mi)}: median busts {mi.nbust.median():.0f}; 1-bust {float((mi.nbust==1).mean()):.3f}; <=2 {float((mi.nbust<=2).mean()):.3f}')
        one=mi[mi.nbust==1].drop_duplicates(['date','gids'])
        kc=collections.Counter(one.bustlegs)
        L.append(f'{band}x single-leg killers (unique date/pair):'); [L.append(f'   {k} x{v}') for k,v in kc.most_common(12)]
    # seeds
    seeds=list(range(2701,2706)); SB=['NR','XP2']+list(WFLAG)
    with Pool(5) as pp: res=pp.map(simulate,[(sd,SB) for sd in seeds])
    T=pd.concat([r[0] for r in res]); T.to_csv(H/'seed_tickets.csv',index=False)
    L.append('## Seeds 2701-2705')
    for b in SB[1:]:
        for band in BANDS:
            diffs=[]
            for sd in seeds: n,dm,c=paired(T[T.seed==sd],b,band); diffs.append(dm)
            s=T[T.band==band]; qb=s[s.build==b]; nb=s[s.build=='NR']
            PQ,pq=tratio(qb) if len(qb) else (float('nan'),[float('nan')]*2); PN,pn=tratio(nb)
            npos=int(np.nansum(np.array(diffs)>0)); cl='SIGN-STABLE' if npos>=4 and PQ>PN else ('SIGN-STABLE-NEG' if npos<=1 and PQ<PN else 'UNSTABLE')
            J['xp2' if b=='XP2' else 'stage2'][f'seeds_{b}_{band}']=dict(diffs=diffs,pooledQ=PQ,pooledQ_ci=pq,pooledN=PN,pooledN_ci=pn,call=cl)
            L.append(f'{b} {band}x diffs '+' '.join(f'{v:+.2f}' for v in diffs)+f' | pooled {b} {PQ:.2f} [{pq[0]:.2f}, {pq[1]:.2f}] NR {PN:.2f} [{pn[0]:.2f}, {pn[1]:.2f}] | {cl}')
    txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n'); (H/'results.json').write_text(json.dumps(J,indent=1,default=str))
