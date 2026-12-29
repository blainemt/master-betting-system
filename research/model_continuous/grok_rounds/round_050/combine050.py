#!/usr/bin/env python3
"""Round 050 scoring per PREREG.md."""
import sys, json, numpy as np, pandas as pd, collections
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; O=H/'out'; O48=G/'round_048'/'out'; O49=G/'round_049'/'out'
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S
from scipy.stats import spearmanr
P=S.P[S.P.date<='2026-12-14'].copy(); NG=P.groupby('date').gid.nunique().to_dict()
SG=S.GF.dropna(subset=['goals']).groupby('date').goals.mean().to_dict()
SPLIT='2026-11-18'; NB=2000; L=[]; RES={}; CALLS={}
def pct(x,q): x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
def radj(s):
    g=s.groupby('date').agg(h=('hit','sum'),i=('imp','sum'))
    if len(g)==0 or g.i.sum()==0: return dict(R=np.nan,lo=np.nan,hi=np.nan,n=len(g),hits=0,hd=0),g
    I=np.random.default_rng(5045).integers(0,len(g),(NB,len(g))); bb=g.h.values[I].sum(1)/g.i.values[I].sum(1)
    return dict(R=float(g.h.sum()/g.i.sum()),lo=pct(bb,2.5),hi=pct(bb,97.5),n=len(g),hits=int(g.h.sum()),hd=int((g.h>0).sum())),g
def cell(t,b,band): return t[(t.build==b)&(t.band==band)]
# T1
L.append('## T1 second-half hit dates vs slate goals (outcome check)')
for band in [100,50]:
    t=pd.read_csv(O48/'tickets_ANCH10_48.csv'); s=cell(t,'G2',band); s=s[s.date>SPLIT]
    g=s.groupby('date').agg(h=('hit','sum'),i=('imp','sum'),n=('hit','size')); g['R']=g.h/g.i; g['goals']=[SG.get(d,np.nan) for d in g.index]; g['games']=g.index.map(NG)
    g=g.sort_values('goals')
    L.append(f"G2@{band}x ANCH10 second half, dates by slate goals: "+'; '.join(f"{d} {r.goals:.2f}g/{int(r.games)}gm: {int(r.h)} hits, R {r.R:.2f}" for d,r in g.iterrows()))
    gg=g.dropna(subset=['goals']); rho=spearmanr(gg.goals,gg.R).statistic
    half=len(gg)//2; low=gg.index[:half]; high=gg.index[-half:]
    rl=radj(s[s.date.isin(low)])[0]; rh=radj(s[s.date.isin(high)])[0]
    ds=[d for d in gg.index if gg.loc[d,'h']>0]
    L.append(f"  Spearman slate goals vs per-date R: {rho:+.3f} ({len(gg)} dates); lowest-scoring half ({', '.join(low)}): R_adj {rl['R']:.2f} [{rl['lo']:.2f}, {rl['hi']:.2f}]; highest-scoring half ({', '.join(high)}): R_adj {rh['R']:.2f} [{rh['lo']:.2f}, {rh['hi']:.2f}]; hit dates goals: "+', '.join(f"{d} {gg.loc[d,'goals']:.2f}" for d in ds))
    RES[f'T1 {band}']=dict(rho=rho,low=rl,high=rh)
    CALLS[f'T1 G2@{band}x']=f"rho {rho:+.2f}; low-scoring half {rl['R']:.2f} vs high-scoring half {rh['R']:.2f}"
# T2
L.append('## T2 random 20-draw cap per date, second half (round 049 tickets)')
for b,band in [('G3',500),('G4',1000)]:
    for m in ['ANCH10','ANCH10H']:
        t=pd.read_csv(O49/f'tickets_{m}_49.csv'); s=cell(t,b,band); s=s[s.date>SPLIT]
        un=radj(s)[0]; vals=[]; hits=[]
        for c in range(20):
            rng=np.random.default_rng(7000+c); parts=[g.sample(min(20,len(g)),random_state=int(rng.integers(1e9))) for _,g in s.groupby('date')]
            sc=pd.concat(parts) if parts else s; r=radj(sc)[0]; vals.append(r['R']); hits.append(r['hits'])
        L.append(f"{m} {b}@{band}x H2: uncapped R_adj {un['R']:.2f} [{un['lo']:.2f}, {un['hi']:.2f}] ({un['hits']} hits); random-cap mean {np.nanmean(vals):.2f}, range {np.nanmin(vals):.2f}–{np.nanmax(vals):.2f}, caps with R > 1: {sum(1 for v in vals if v>1)}/20; mean hits per cap {np.mean(hits):.1f}; built tickets per date median {s.groupby('date').size().median():.0f}")
        RES[f'T2 {m} {b}']=dict(unc=un,mean=float(np.nanmean(vals)),lo=float(np.nanmin(vals)),hi=float(np.nanmax(vals)))
# T3
L.append('## T3 2-game 50x on 6+ game slates, second half, fresh seeds')
for m in ['ANCH10','ANCH10H']:
    t=pd.read_csv(O/f'tickets_{m}_50.csv'); f=pd.read_csv(O/f'feas_{m}_50.csv'); br=float(f.built.mean())
    s2=t[t.date>SPLIT]; r,g=radj(s2)
    lo_=[(g.h.sum()-g.h[k])/(g.i.sum()-g.i[k]) for k in g.index if g.i.sum()-g.i[k]>0]; sh=g.h/g.h.sum(); top2=list(sh.sort_values(ascending=False).index[:2]); r2=radj(s2[~s2.date.isin(top2)])[0]
    seeds=[radj(pd.read_csv(O/f'tickets_{m}_{x}.csv').pipe(lambda q:q[q.date>SPLIT]))[0]['R'] for x in [5001,5002,5003,5004,5005]]
    full=radj(t)[0]; h1=radj(t[t.date<=SPLIT])[0]
    wk=pd.to_datetime(s2.date).dt.to_period('W').astype(str); wks=[f"{w[:10]} {gg.hit.sum()/gg.imp.sum():.2f}" for w,gg in s2.groupby(wk)]
    L.append(f"{m} G2@50x H2: R_adj {r['R']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}], {r['hits']} hits on {r['hd']} of {r['n']} dates, build {br:.0%}, legs {s2.legs.median():.0f}; LOSO min {min(lo_):.2f}; top {sh.idxmax()} {sh.max():.0%}; w/o top 2 {top2}: {r2['R']:.2f} [{r2['lo']:.2f}, {r2['hi']:.2f}]; seeds "+','.join(f'{x:.2f}' for x in seeds)+f"; all dates {full['R']:.2f}; first half {h1['R']:.2f}; weeks "+', '.join(wks))
    RES[f'T3 {m}']=dict(r=r,wo2=r2,seeds=seeds,loso=min(lo_),top=float(sh.max()),build=br,h1=h1['R'])
def ok(x): return x['r']['lo']>1
fl=[]
for m in ['ANCH10','ANCH10H']:
    x=RES[f'T3 {m}']
    if x['loso']<=1: fl.append('LOSO')
    if x['top']>0.5: fl.append('top date >50%')
    if not x['wo2']['R']>1: fl.append('without top 2 dates')
    if not all(v>1 for v in x['seeds']): fl.append('seeds')
if RES['T3 ANCH10']['build']<0.10 or RES['T3 ANCH10']['r']['hd']<3: CALLS['T3']='EMPTY'
elif ok(RES['T3 ANCH10']) and ok(RES['T3 ANCH10H']): fl=sorted(set(fl)); CALLS['T3']= 'SUPPORTED above implied (in-sample)' if not fl else 'FRAGILE (fails '+', '.join(fl)+')'
elif RES['T3 ANCH10']['r']['hi']<1 and RES['T3 ANCH10H']['r']['hi']<1: CALLS['T3']='REFUTED (below implied)'
else: CALLS['T3']='INCONCLUSIVE'+(' (CI includes 1; battery flags: '+', '.join(sorted(set(fl)))+')' if fl else ' (CI includes 1)')
# T4
L.append('## T4 2-game vs 3-game at 100x, first half, 6+ game slates (round 049 tickets)')
def paired(t):
    x=cell(t,'G2',100); x=x[x.date<=SPLIT].set_index(['date','draw'])[['pnl','hit']]; y=cell(t,'G3',100); y=y[y.date<=SPLIT].set_index(['date','draw'])[['pnl','hit']]
    w=x.join(y,lsuffix='_a',rsuffix='_b',how='inner').reset_index(); w['d']=w.pnl_a-w.pnl_b; return w
def de(w):
    if len(w)==0: return dict(est=np.nan,lo=np.nan,hi=np.nan,n=0)
    v=w.groupby('date').d.mean().values; I=np.random.default_rng(5046).integers(0,len(v),(NB,len(v))); bb=v[I].mean(1)
    return dict(est=float(v.mean()),lo=pct(bb,2.5),hi=pct(bb,97.5),n=len(v))
for m in ['ANCH10','ANCH10H','ZERO']:
    t=pd.read_csv(O49/f'tickets_{m}_49.csv'); w=paired(t); r=de(w); dm=w.groupby('date').d.mean(); top2=list(dm.sort_values(ascending=False).index[:2]); r2=de(w[~w.date.isin(top2)])
    a=cell(t,'G2',100); a=a[a.date<=SPLIT]; b3=cell(t,'G3',100); b3=b3[b3.date<=SPLIT]
    sd=[]
    for x in [4901,4902,4903,4904,4905]: sd.append(de(paired(pd.read_csv(O49/f'tickets_{m}_{x}.csv')))['est'])
    ra=radj(a)[0]; rb=radj(b3)[0]
    L.append(f"{m} 100x H1: 2g − 3g {r['est']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}] {r['n']} dates, hits {int(w.hit_a.sum())}/{int(w.hit_b.sum())}; R_adj 2g {ra['R']:.2f} [{ra['lo']:.2f}, {ra['hi']:.2f}] vs 3g {rb['R']:.2f} [{rb['lo']:.2f}, {rb['hi']:.2f}]; top date {dm.idxmax()} {(dm.max()/dm.sum()) if dm.sum()>0 else float('nan'):.0%}; w/o top 2 {r2['est']:+.3f} [{r2['lo']:+.3f}, {r2['hi']:+.3f}]; seeds "+','.join(f'{x:+.2f}' for x in sd))
    RES[f'T4 {m}']=dict(r=r,wo2=r2,seeds=sd)
a=RES['T4 ANCH10']['r']
CALLS['T4']=f"INCONCLUSIVE" if not (a['lo']>0 or a['hi']<0) else ('2-game ahead' if a['lo']>0 else '3-game ahead')
# Who missed
L.append('## Who missed (T3 fresh seeds main seed, ANCH10 + ANCH10H, second half; plus round 049 upper bands)')
GF=S.GF[['gid','goals']].drop_duplicates('gid')
t=pd.concat([pd.read_csv(O/f'tickets_{m}_50.csv') for m in ['ANCH10','ANCH10H']]); lost=t[(t.hit==0)&(t.date>SPLIT)]; kills=collections.Counter()
for d_,bs in zip(lost.date,lost.bust.fillna('')):
    for pk in bs.split(';'):
        if pk: kills[(d_,pk)]+=1
P['pk']=P.gid.astype(str)+':'+P.pn
info=P.merge(GF,on='gid',how='left').groupby(['date','pk']).agg(title=('title',lambda x:' / '.join(sorted(set(x)))[:50]),team=('team','first'),opp=('opp','first'),ask=('no_ask','max'),role=('role','first'),goals=('goals','first'))
for (d_,pk),k in kills.most_common(12):
    i=info.loc[(d_,pk)]; L.append(f"{d_} {i.title} ({i.team} vs {i.opp}, {i.role}, ask {i.ask:.2f}, game goals {i.goals}): killed {k}")
L.append('## Calls'); [L.append(f'{k}: {v}') for k,v in CALLS.items()]
txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n')
