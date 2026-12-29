#!/usr/bin/env python3
"""Round 049 scoring per PREREG.md."""
import sys, json, numpy as np, pandas as pd, collections
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; O=H/'out'; O48=G/'round_048'/'out'
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S
P=S.P[S.P.date<='2026-12-14'].copy()
SPLIT='2026-11-18'; NB=2000; S49=[4901,4902,4903,4904,4905]; L=[]; RES={}; CALLS={}
def pct(x,q): x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
def radj(s):
    g=s.groupby('date').agg(h=('hit','sum'),i=('imp','sum'))
    if len(g)==0 or g.i.sum()==0: return dict(R=np.nan,lo=np.nan,hi=np.nan,n=len(g),hits=0,hd=0),g
    I=np.random.default_rng(4945).integers(0,len(g),(NB,len(g))); bb=g.h.values[I].sum(1)/g.i.values[I].sum(1)
    return dict(R=float(g.h.sum()/g.i.sum()),lo=pct(bb,2.5),hi=pct(bb,97.5),n=len(g),hits=int(g.h.sum()),hd=int((g.h>0).sum())),g
def cell(t,b,band,h2=False):
    s=t[(t.build==b)&(t.band==band)]; return s[s.date>SPLIT] if h2 else s
# ---- T1
L.append('## T1 second-half weekly split (round 048 tickets, 6+ game slates)')
for m in ['ANCH10','ANCH10H']:
    for sd in [48,4801,4802,4803,4804,4805]:
        pass
for band in [100,50]:
    for m in ['ANCH10','ANCH10H']:
        t=pd.read_csv(O48/f'tickets_{m}_48.csv'); s=cell(t,'G2',band,True)
        wk=pd.to_datetime(s.date).dt.to_period('W').astype(str)
        rows=[]
        for w,g in s.groupby(wk): rows.append(f"{w[:10]}: {int(g.hit.sum())} hits, R_adj {g.hit.sum()/g.imp.sum():.2f}, {g.date.nunique()} dates")
        hd=s.groupby('date').hit.sum(); tot=hd.sum(); best2=list(hd.sort_values(ascending=False).index[:2]); share=float(hd[best2].sum()/tot) if tot else float('nan')
        r,g=radj(s); r2=radj(s[~s.date.isin(best2)])[0]
        sd_share=[]
        for x in [4801,4802,4803,4804,4805]:
            sx=cell(pd.read_csv(O48/f'tickets_{m}_{x}.csv'),'G2',band,True); hx=sx.groupby('date').hit.sum(); b2=list(hx.sort_values(ascending=False).index[:2]); sd_share.append(float(hx[b2].sum()/hx.sum()) if hx.sum() else np.nan)
        L.append(f"{m} G2@{band}x second half: R_adj {r['R']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}]; by week: "+'; '.join(rows)+f"; best 2 dates {best2} share {share:.0%}; w/o best 2: {r2['R']:.2f} [{r2['lo']:.2f}, {r2['hi']:.2f}]; seeds best-2 share "+','.join(f'{x:.0%}' for x in sd_share))
        RES[f'T1 {m} {band}']=dict(share=share,wo2=r2,r=r)
    sh=RES[f'T1 ANCH10 {band}']
    CALLS[f'T1 G2@{band}x']=f"{'spread out' if sh['share']<=0.6 and sh['wo2']['R']>1 else 'sits on a few nights'} (best-2 share {sh['share']:.0%}, w/o best 2 {sh['wo2']['R']:.2f})"
# ---- T2
L.append('## T2 upper bands, second half, fresh seeds, per-date cap 20')
T={m:{sd:pd.read_csv(O/f'tickets_{m}_{sd}.csv') for sd in [49]+S49} for m in ['ANCH10','ANCH10H','ZERO']}
F={m:pd.read_csv(O/f'feas_{m}_49.csv') for m in ['ANCH10','ANCH10H','ZERO']}
def cap(s,k=20): return s.sort_values('draw').groupby('date').head(k)
for b,band in [('G3',500),('G4',1000)]:
    for m in ['ANCH10','ANCH10H']:
        f=F[m]; f=f[(f.build==b)&(f.band==band)]; br=float(f.built.mean())
        for lab,fn in [('uncapped',lambda s:s),('capped',cap)]:
            s=fn(cell(T[m][49],b,band,True)); r,g=radj(s)
            hd=s.groupby('date').hit.sum(); top2=list(hd.sort_values(ascending=False).index[:2]); r2=radj(s[~s.date.isin(top2)])[0]
            top_share=float(hd.max()/hd.sum()) if hd.sum() else float('nan')
            sdR=[radj(fn(cell(T[m][x],b,band,True)))[0]['R'] for x in S49]
            L.append(f"{m} {b}@{band}x H2 {lab}: R_adj {r['R']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}], {r['hits']} hits on {r['hd']} of {r['n']} dates, build {br:.0%}; top date share {top_share:.0%}; w/o top 2 {top2}: {r2['R']:.2f}; seeds "+','.join(f'{x:.2f}' for x in sdR))
            RES[f'T2 {m} {b} {band} {lab}']=dict(r=r,wo2=r2['R'],build=br,top=top_share,seeds=sdR)
    a=RES[f'T2 ANCH10 {b} {band} capped']; h=RES[f'T2 ANCH10H {b} {band} capped']
    ok=a['r']['lo']>1 and h['r']['lo']>1
    CALLS[f'T2 {b}@{band}x H2 capped']=f"INCONCLUSIVE; recorded as few-night effect" if (not ok or not (a['wo2']>1)) else 'CI > 1'
# ---- T3
L.append('## T3 NHL concentration markup sources')
for fn in ['round_032/fills_struct.csv','round_033/fills_sides.csv']:
    d=pd.read_csv(G/fn); L.append(f"{fn}: {len(d)} fills; columns {list(d.columns)}; fills with NHL legs {int((d.nNHL>0).sum())}; NHL-only {int((d.nNHL==d.n).sum())}; maxnhlgame nonzero {int((d.maxnhlgame!=0).sum())}")
CALLS['T3 L26']='UNKNOWN: fill files carry no leg-level series, and the fills record NHL max legs/game as 0, so NHL totals/alt-goal combos cannot be identified; ANCH10H stays the adverse case'
# ---- T4
L.append('## T4 2-game vs 3-game, second half, 6+ game slates')
def paired(t,band,h2=True):
    x=cell(t,'G2',band,h2).set_index(['date','draw'])[['pnl','hit']]; y=cell(t,'G3',band,h2).set_index(['date','draw'])[['pnl','hit']]
    w=x.join(y,lsuffix='_a',rsuffix='_b',how='inner').reset_index(); w['d']=w.pnl_a-w.pnl_b; return w
def de(w):
    if len(w)==0: return dict(est=np.nan,lo=np.nan,hi=np.nan,n=0)
    v=w.groupby('date').d.mean().values; I=np.random.default_rng(4946).integers(0,len(v),(NB,len(v))); bb=v[I].mean(1)
    return dict(est=float(v.mean()),lo=pct(bb,2.5),hi=pct(bb,97.5),n=len(v))
for band in [100,250]:
    rs={}
    for m in ['ANCH10','ANCH10H','ZERO']:
        t=T[m][49]; w=paired(t,band); r=de(w)
        dm=w.groupby('date').d.mean(); top2=list(dm.sort_values(ascending=False).index[:2]); r2=de(w[~w.date.isin(top2)])
        top_share=float(dm.max()/dm.sum()) if dm.sum()>0 else float('nan')
        sd=[de(paired(T[m][x],band))['est'] for x in S49]
        r2g=radj(cell(t,'G2',band,True))[0]; r3g=radj(cell(t,'G3',band,True))[0]
        f=F[m]; b2=float(f[(f.build=='G2')&(f.band==band)].built.mean()); b3=float(f[(f.build=='G3')&(f.band==band)].built.mean())
        L.append(f"{m} {band}x H2: 2g − 3g {r['est']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}] {r['n']} dates; R_adj 2g {r2g['R']:.2f} [{r2g['lo']:.2f}, {r2g['hi']:.2f}] vs 3g {r3g['R']:.2f} [{r3g['lo']:.2f}, {r3g['hi']:.2f}]; build {b2:.0%}/{b3:.0%}; top date {top_share:.0%}; w/o top 2 {r2['est']:+.3f} [{r2['lo']:+.3f}, {r2['hi']:+.3f}]; seeds "+','.join(f'{x:+.2f}' for x in sd))
        rs[m]=dict(r=r,wo2=r2,seeds=sd,top=top_share)
    a=rs['ANCH10']['r']
    if a['lo']>0:
        fl=[x for x,ok in [('w/o top 2',rs['ANCH10']['wo2']['est']>0),('seeds',all(v>0 for v in rs['ANCH10']['seeds'])),('top date ≤50%',not rs['ANCH10']['top']>0.5),('ANCH10H',rs['ANCH10H']['r']['lo']>0)] if not ok]
        CALLS[f'T4 2g-3g {band}x']=f"{'SUPPORTED (in-sample)' if not fl else 'FRAGILE (fails '+', '.join(fl)+')'}"
    elif a['hi']<0: CALLS[f'T4 2g-3g {band}x']='REFUTED'
    else: CALLS[f'T4 2g-3g {band}x']='INCONCLUSIVE'
# ---- Who missed
L.append('## Who missed (main seed, ANCH10 + ANCH10H, second half)')
GF=S.GF[['gid','goals']].drop_duplicates('gid')
t=pd.concat([T['ANCH10'][49],T['ANCH10H'][49]]); lost=t[(t.hit==0)&(t.date>SPLIT)]; kills=collections.Counter()
for d_,bs in zip(lost.date,lost.bust.fillna('')):
    for pk in bs.split(';'):
        if pk: kills[(d_,pk)]+=1
P['pk']=P.gid.astype(str)+':'+P.pn
info=P.merge(GF,on='gid',how='left').groupby(['date','pk']).agg(title=('title',lambda x:' / '.join(sorted(set(x)))[:50]),team=('team','first'),opp=('opp','first'),ask=('no_ask','max'),role=('role','first'),goals=('goals','first'))
for (d_,pk),k in kills.most_common(12):
    i=info.loc[(d_,pk)]; L.append(f"{d_} {i.title} ({i.team} vs {i.opp}, {i.role}, ask {i.ask:.2f}, game goals {i.goals}): killed {k}")
hits=t[(t.hit==1)&(t.date>SPLIT)]
L.append('second-half hit dates by cell (ANCH10, hits): '+'; '.join(f"{b}@{band}x: "+', '.join(f"{d} {n}" for d,n in g.groupby('date').size().items()) for (b,band),g in hits[hits.seed==49].groupby(['build','band'])))
L.append('## Calls'); [L.append(f'{k}: {v}') for k,v in CALLS.items()]
txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n')
def clean(o):
    if isinstance(o,dict): return {str(k):clean(v) for k,v in o.items()}
    if isinstance(o,(list,tuple)): return [clean(v) for v in o]
    if isinstance(o,(np.floating,float)): return None if not np.isfinite(o) else float(o)
    if isinstance(o,np.integer): return int(o)
    if isinstance(o,np.bool_): return bool(o)
    return o
json.dump(clean({'calls':CALLS,'res':RES}),open(H/'results.json','w'),indent=1)
