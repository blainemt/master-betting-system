#!/usr/bin/env python3
import numpy as np, pandas as pd, collections
from pathlib import Path
H=Path(__file__).resolve().parent; OUT=H/'out'; NB=2000; SEEDS=[58,5801,5802,5803,5804,5805]
def pct(x,q): x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
def radj(s,col='imp'):
    g=s.groupby('date').agg(h=('hit','sum'),i=(col,'sum'))
    if len(g)==0 or g.i.sum()==0: return dict(R=np.nan,lo=np.nan,hi=np.nan,n=len(g),hits=0,hd=0)
    I=np.random.default_rng(5145).integers(0,len(g),(NB,len(g))); bb=g.h.values[I].sum(1)/g.i.values[I].sum(1)
    return dict(R=float(g.h.sum()/g.i.sum()),lo=pct(bb,2.5),hi=pct(bb,97.5),n=len(g),hits=int(g.h.sum()),hd=int((g.h>0).sum()))
def gboot(s):
    # ticket-level bootstrap over dates already; report hit rate too
    return s.hit.mean()
T={s:pd.read_csv(OUT/f't1_tickets_{s}.csv') for s in SEEDS}; Fz=pd.read_csv(OUT/'t1_feas_58.csv'); t=T[58]
dates=sorted(t.date.unique()); H1=set([d for d in sorted(Fz.date.unique()) if d<='2026-12-06'])
L=['## T1 NCAAB team-total NO .80-.97, one per team, <=2 per game']
for mk in ['FIT','ADV','NONE']:
    for band in [10,20,50,100,250,500,1000]:
        s=t[(t.markup==mk)&(t.band==band)]
        fz=Fz[(Fz.markup==mk)&(Fz.band==band)]; br=fz.built.astype(str).str.lower().eq('true').mean()
        if len(s)==0: L.append(f"{mk} {band}x: no builds (build {br:.0%})"); continue
        r=radj(s.assign(imp=1/s.pay)); raw=radj(s.assign(imp=s['prod']))
        g=s.groupby('date').hit.sum(); sh=(g/g.sum()).sort_values(ascending=False) if g.sum()>0 else None
        top=f"{sh.index[0]} {sh.iloc[0]:.0%}" if sh is not None else '-'
        t2=list(sh.index[:2]) if sh is not None else []
        w2=radj(s[~s.date.isin(t2)].assign(imp=1/s.pay))['R'] if t2 else np.nan
        loso=min(radj(s[s.date!=dd].assign(imp=1/s.pay))['R'] for dd in s.date.unique()) if s.hit.sum()>0 else np.nan
        h1=radj(s[s.date.isin(H1)].assign(imp=1/s.pay))['R']; h2=radj(s[~s.date.isin(H1)].assign(imp=1/s.pay))['R']
        seeds=[radj(T[x][(T[x].markup==mk)&(T[x].band==band)].assign(imp=lambda z:1/z.pay))['R'] for x in SEEDS]
        per=' '.join(f"{d[5:]}:{gg.hit.mean():.2f}/{(1/gg.pay).mean():.2f}" for d,gg in s.groupby('date'))
        L.append(f"{mk} {band}x: build {br:.0%}, {len(s)} tickets on {s.date.nunique()} dates ({', '.join(d[5:] for d in sorted(s.date.unique()))}), median legs {s.legs.median():.0f}, median games {s.games.median():.0f}; hit rate {s.hit.mean():.3f}, mean 1/pay {(1/s.pay).mean():.3f}; R_raw {raw['R']:.2f}; R_adj {r['R']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}], hits on {r['hd']} of {r['n']} dates; top {top}; w/o top 2 {w2:.2f}; LODO min {loso:.2f}; halves {h1:.2f}/{h2:.2f}; seeds {np.nanmin(seeds):.2f}-{np.nanmax(seeds):.2f}; per date hit/(1/pay) {per}")
L.append('## Who missed (FIT)')
for band in [10,20,50]:
    s=t[(t.markup=='FIT')&(t.band==band)&(t.hit==0)]; k=collections.Counter()
    for bs in s.bust.fillna(''):
        for xx in str(bs).split(';'):
            if xx: k[xx]+=1
    L.append(f"{band}x ({len(s)} losing tickets): "+'; '.join(f"{xx} killed {c}" for xx,c in k.most_common(6)))
txt='\n'.join(L); print(txt); (H/'t1.txt').write_text(txt+'\n')
