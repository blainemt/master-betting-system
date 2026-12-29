#!/usr/bin/env python3
import numpy as np, pandas as pd, collections
from pathlib import Path
H=Path(__file__).resolve().parent; OUT=H/'out'; NB=2000; SEEDS=[54,5401,5402,5403,5404,5405]
def pct(x,q): x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
def radj(s,col='imp',cl='game'):
    g=s.groupby(cl).agg(h=('hit','sum'),i=(col,'sum'))
    if len(g)==0 or g.i.sum()==0: return dict(R=np.nan,lo=np.nan,hi=np.nan,n=len(g),hits=0,hd=0)
    I=np.random.default_rng(5145).integers(0,len(g),(NB,len(g))); bb=g.h.values[I].sum(1)/g.i.values[I].sum(1)
    return dict(R=float(g.h.sum()/g.i.sum()),lo=pct(bb,2.5),hi=pct(bb,97.5),n=len(g),hits=int(g.h.sum()),hd=int((g.h>0).sum()))
L=['## T3 leg level (quote-time log last snapshot within 6 h, joined to settled results)']
A=pd.read_csv(OUT/'t3_pool_all.csv'); A=A[A.result.isin(['yes','no'])&(A.no_ask>=.80)&(A.no_ask<=.97)].copy(); A['thr']=A.k+.5; A['y']=(A.result=='no').astype(int); A['e']=A.y-A.no_ask
def gci(g,cl='game_key'):
    gs=[x.e.values for _,x in g.groupby(cl)]
    if len(gs)<2: return np.nan,np.nan
    rng=np.random.default_rng(54); bs=[np.concatenate([gs[i] for i in rng.integers(0,len(gs),len(gs))]).mean() for _ in range(NB)]
    return np.percentile(bs,2.5)*100,np.percentile(bs,97.5)*100
A['low']=(((A.series=='KXNBAPTS')&(A.thr<=15))|((A.series=='KXNBA3PT')&(A.thr<=2)))
for s,g in A.groupby(['series','low']):
    lo,hi=gci(g); L.append(f"{s[0]} {'low' if s[1] else 'kept'}: n {len(g)}, games {g.game_key.nunique()}, hit {g.y.mean():.3f} vs ask {g.no_ask.mean():.3f}, diff {g.e.mean()*100:+.2f} [{lo:+.2f}, {hi:+.2f}]")
for s in ['KXNBAAST','KXNBAREB']:
    x=A[A.series==s].copy(); x['rb']=pd.cut(x.thr,[0,3,5,7,9,50],labels=['<=3','4-5','6-7','8-9','10+'])
    for b,g in x.groupby('rb',observed=True):
        lo,hi=gci(g); L.append(f"  {s} rung {b}: n {len(g)}, diff {g.e.mean()*100:+.2f} [{lo:+.2f}, {hi:+.2f}]")
L.append(f"pool dates {sorted(A.game_date_pt.unique())}; median minutes to tip {A.minutes_to_tip.median():.1f}")
T={s:pd.read_csv(OUT/f't3_tickets_{s}.csv') for s in SEEDS}; Fz=pd.read_csv(OUT/'t3_feas_54.csv')
t=T[54]
L.append('## T3 tickets (main seed 54)')
for arm in ['MIX','PT3']:
    for mk in ['FIT','ADV','NONE']:
        for band in [10,20,50]:
            s=t[(t.arm==arm)&(t.markup==mk)&(t.band==band)]
            fz=Fz[(Fz.arm==arm)&(Fz.markup==mk)&(Fz.band==band)]; br=fz.built.astype(str).str.lower().eq('true').mean()
            if len(s)==0: L.append(f"{arm} {mk} {band}x: no builds (build {br:.0%})"); continue
            r=radj(s); raw=radj(s.assign(imp=s['prod']))
            g=s.groupby('game').hit.sum(); sh=(g/g.sum()).sort_values(ascending=False) if g.sum()>0 else None
            top=f"{sh.index[0]} {sh.iloc[0]:.0%}" if sh is not None else '-'
            t2=list(sh.index[:2]) if sh is not None else []
            w2=radj(s[~s.game.isin(t2)])['R'] if t2 else np.nan
            logo=min(radj(s[s.game!=gg])['R'] for gg in s.game.unique()) if s.hit.sum()>0 else np.nan
            h1=radj(s[s.date<='2026-12-08'])['R']; h2=radj(s[s.date>'2026-12-08'])['R']
            seeds=[radj(T[x][(T[x].arm==arm)&(T[x].markup==mk)&(T[x].band==band)])['R'] for x in SEEDS]
            L.append(f"{arm} {mk} {band}x: build {br:.0%}, {len(s)} tickets, median legs {s.legs.median():.0f}; R_raw {raw['R']:.2f}; R_adj {r['R']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}], {r['hits']} hits, hits in {r['hd']} of {r['n']} games; top game {top}; w/o top 2 games {w2:.2f}; LOGO min {logo:.2f}; halves {h1:.2f}/{h2:.2f}; seeds {np.nanmin(seeds):.2f}-{np.nanmax(seeds):.2f}")
L.append('## T3 paired MIX - PT3, $1 P&L per game (FIT)')
for band in [10,20,50]:
    a=t[(t.arm=='MIX')&(t.markup=='FIT')&(t.band==band)].assign(p=lambda q:q.hit*q.pay-1).groupby('game').p.mean()
    b=t[(t.arm=='PT3')&(t.markup=='FIT')&(t.band==band)].assign(p=lambda q:q.hit*q.pay-1).groupby('game').p.mean()
    j=pd.concat([a,b],axis=1,keys=['a','b']).dropna()
    if len(j)<3: L.append(f"{band}x: too few games ({len(j)})"); continue
    dd=(j.a-j.b).values; I=np.random.default_rng(7).integers(0,len(dd),(NB,len(dd))); bs=dd[I].mean(1)
    L.append(f"{band}x: MIX - PT3 {dd.mean():+.3f} [{pct(bs,2.5):+.3f}, {pct(bs,97.5):+.3f}] over {len(j)} games")
L.append('## Who missed (T3, FIT, main seed)')
for arm,band in [('MIX',20),('MIX',10),('PT3',10),('MIX',50)]:
    s=t[(t.arm==arm)&(t.markup=='FIT')&(t.band==band)&(t.hit==0)]; k=collections.Counter()
    for bs in s.bust.fillna(''):
        for x in str(bs).split(';'):
            if x: k[x]+=1
    L.append(f"{arm} {band}x ({len(s)} losing): "+'; '.join(f"{x} killed {c}" for x,c in k.most_common(6)))
txt='\n'.join(L); print(txt); (H/'t3.txt').write_text(txt+'\n')
