#!/usr/bin/env python3
"""Round 019: game-stacked (1-3 games) paper tickets. SA high-alt NO vs SM1/SM2 (NHL assists mixed), SX, SL2 (25% low rungs). See PREREG.md."""
import numpy as np, pandas as pd
from pathlib import Path
H=Path(__file__).resolve().parent
d=pd.read_csv(H.parent/'round_017'/'rows_exposed.csv')
d['k']=pd.to_numeric(d.k,errors='coerce')
d=d[(d.no_ask>=.80)&(d.no_ask<=.97)&(d.age_h<=3)].copy()
d['player']=d.ticker.str.rsplit('-',n=1).str[0]
d['dist']=(d.no_ask-.88).abs()
d=d.sort_values(['dist','k'],ascending=[True,False]).drop_duplicates(['series','player'])
d['A']=((d.series=='KXNBAPTS')&(d.k>=20))|((d.series=='KXNBA3PT')&(d.k>=3))|((d.series=='KXNHLPTS')&(d.k>=2))
d['S']=d.series=='KXNHLAST'
d['L']=((d.series=='KXNBAPTS')&(d.k<=15))|((d.series=='KXNBA3PT')&(d.k.isin([1,2])))|((d.series=='KXNHLPTS')&(d.k==1))
rng=np.random.default_rng(19); NDRAW=300; TRIES=30
def build_once(ask,y,f_ask=None,f_y=None):
    prod=1.0; hit=1; n=0; nf=0
    order=rng.permutation(len(ask)); ptr=0
    if f_ask is not None: fo=rng.permutation(len(f_ask)); fp=0
    while True:
        use_f=False
        if f_ask is not None and fp<len(f_ask) and (nf<0.25*(n+1) or ptr>=len(order)): use_f=True
        if use_f: a=f_ask[fo[fp]]; yy=f_y[fo[fp]]; fp+=1; nf+=1
        else:
            if ptr>=len(order): return None
            a=ask[order[ptr]]; yy=y[order[ptr]]; ptr+=1
        n+=1; prod*=a; hit*=int(yy)
        if 1/prod>=10: return None if 1/prod>50 else (hit,prod,n,nf)
def build(*args):
    if len(args[0])==0 and (len(args)<3 or args[2] is None): return None
    for _ in range(TRIES):
        t=build_once(*args)
        if t is not None: return t
    return None
rows=[]
for date,g in d.groupby('date'):
    games=g.gid.unique()
    if len(games)<1: continue
    G={gid:gg for gid,gg in g.groupby('gid')}
    for di in range(NDRAW):
        ng=min(int(rng.integers(1,4)),len(games))
        sel=rng.choice(games,ng,replace=False)
        P=pd.concat([G[x] for x in sel])
        A=P[P.A]; S=P[P.S]; Lw=P[P.L]
        U=pd.concat([A,S])
        res={'SA':build(A.no_ask.values,A.y.values),
             'SM1':build(U.no_ask.values,U.y.values),
             'SM2':build(A.no_ask.values,A.y.values,S.no_ask.values,S.y.values) if len(S) else None,
             'SX':build(P.no_ask.values,P.y.values),
             'SL2':build(A.no_ask.values,A.y.values,Lw.no_ask.values,Lw.y.values) if len(Lw) else None}
        for b,t in res.items():
            if t is None: continue
            rows.append(dict(date=date,draw=di,ngames=ng,nS=len(S),build=b,hit=t[0],imp=t[1],legs=t[2],nforced=t[3]))
t=pd.DataFrame(rows); t.to_csv(H/'tickets.csv',index=False)
L=[f'eligible legs (one rung/player, .80-.97, age<=3h): {len(d)}; A {int(d.A.sum())}, S {int(d.S.sum())}, L {int(d.L.sum())}; slates {d.date.nunique()}; draws {t.groupby(["date","draw"]).ngroups}']
L.append('| build | tickets | slates | legs/ticket | games/ticket | hit | implied | hit/implied [CI] | $1 P&L | hit/imp Oct9-Nov10 | Nov11-Dec14 |')
L.append('|---|---|---|---|---|---|---|---|---|---|---|')
dates=np.array(sorted(t.date.unique()))
def boot_ratio(s):
    agg=s.groupby('date').agg(h=('hit','sum'),i=('imp','sum'))
    agg=agg.reindex(dates).fillna(0).values; v=[]
    for _ in range(4000):
        ix=rng.integers(0,len(dates),len(dates)); a=agg[ix].sum(0)
        if a[1]>0: v.append(a[0]/a[1])
    return np.percentile(v,[2.5,97.5])
for b in ['SA','SM1','SM2','SX','SL2']:
    s=t[t.build==b]; lo,hi=boot_ratio(s)
    e=s[s.date<='2026-11-10']; l=s[s.date>'2026-11-10']
    L.append(f'| {b} | {len(s)} | {s.date.nunique()} | {s.legs.mean():.1f} | {s.ngames.mean():.2f} | {s.hit.mean():.4f} | {s.imp.mean():.4f} | {s.hit.sum()/s.imp.sum():.3f} [{lo:.3f}, {hi:.3f}] | {(s.hit/s.imp-1).mean():+.3f} | {e.hit.sum()/e.imp.sum():.3f} | {l.hit.sum()/l.imp.sum():.3f} |')
for b in ['SM2','SL2']:
    s=t[t.build==b]; L.append(f'{b} forced legs/ticket {s.nforced.mean():.2f} of {s.legs.mean():.2f}')
W=t.pivot_table(index=['date','draw','nS'],columns='build',values='hit').reset_index()
WI=t.pivot_table(index=['date','draw','nS'],columns='build',values='imp').reset_index()
def paired(b2,h,mask=None):
    w=W if mask is None else W[mask(W)]
    w=w.dropna(subset=['SA',b2]); wi=WI.loc[w.index]
    w=w.assign(dd=w.SA-w[b2])
    agg=w.groupby('date').agg(s=('dd','sum'),n=('dd','size')).reindex(dates).fillna(0).values
    v=[]
    for _ in range(4000):
        ix=rng.integers(0,len(dates),len(dates)); a=agg[ix].sum(0)
        if a[1]>0: v.append(a[0]/a[1])
    lo,hi=np.percentile(v,[2.5,97.5]); pt=w.dd.mean()
    e=w[w.date<='2026-11-10'].dd.mean(); l=w[w.date>'2026-11-10'].dd.mean()
    verdict='SUPPORTED' if lo>0 else ('FALSIFIED' if hi<0 else 'INCONCLUSIVE')
    L.append(f'{h}: hit(SA) {w.SA.mean():.4f} - hit({b2}) {w[b2].mean():.4f} = {pt*100:+.2f}pp [{lo*100:+.2f}, {hi*100:+.2f}] n_pairs={len(w)} slates={w.date.nunique()}; implied SA {wi.SA.mean():.4f} vs {wi[b2].mean():.4f}; halves {e*100:+.2f} / {l*100:+.2f} -> {verdict}')
paired('SM1','H1',lambda w: w.nS>0)
paired('SM2','H2')
paired('SL2','H3')
paired('SX','context SA-SX')
# H4 leg level
bands=[(.80,.85),(.85,.90),(.90,.93),(.93,.971)]
d['band']=pd.cut(d.no_ask,[b[0] for b in bands]+[.971],right=False,labels=False)
d['r']=d.y-d.no_ask
def h4(df):
    num=0; wt=0
    for bi in range(4):
        a=df[(df.A)&(df.band==bi)].r; l=df[(df.L)&(df.band==bi)].r
        if len(a)==0 or len(l)==0: continue
        num+=len(l)*(l.mean()-a.mean()); wt+=len(l)
    return num/wt if wt else np.nan
pt=h4(d)
gids=d.gid.unique(); gg={x:v for x,v in d.groupby('gid')}; v=[]
for _ in range(2000):
    sel=rng.choice(gids,len(gids)); v.append(h4(pd.concat([gg[x] for x in sel])))
lo,hi=np.nanpercentile(v,[2.5,97.5])
verdict='SUPPORTED (low rungs worse)' if hi<0 else ('FALSIFIED' if lo>0 else 'INCONCLUSIVE')
L.append(f'H4: stratified y-ask(L) - y-ask(A) = {pt*100:+.2f}pp [{lo*100:+.2f}, {hi*100:+.2f}] game-clustered ({len(gids)} games) -> {verdict}')
for nm,m in [('A',d.A),('L',d.L),('S',d.S),('mid NBA pts 16-19',~(d.A|d.L|d.S))]:
    s=d[m]; L.append(f'  {nm}: n={len(s)} y-ask {s.r.mean()*100:+.2f}pp mean ask {s.no_ask.mean():.3f}')
for ser in ['KXNBAPTS','KXNBA3PT','KXNHLPTS']:
    s=d[(d.series==ser)&d.L]; a=d[(d.series==ser)&d.A]
    L.append(f'  {ser}: L n={len(s)} y-ask {s.r.mean()*100:+.2f}pp | A n={len(a)} y-ask {a.r.mean()*100:+.2f}pp')
# by ngames for SA
for ng in [1,2,3]:
    s=t[(t.build=='SA')&(t.ngames==ng)]
    if len(s): L.append(f'SA {ng}-game stacks: n={len(s)} hit {s.hit.mean():.4f} hit/imp {s.hit.sum()/s.imp.sum():.3f} legs {s.legs.mean():.1f}')
txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n')
