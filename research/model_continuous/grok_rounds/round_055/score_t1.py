#!/usr/bin/env python3
import numpy as np, pandas as pd, collections
from pathlib import Path
H=Path(__file__).resolve().parent; OUT=H/'out'; NB=2000; SEEDS=[55,5501,5502,5503,5504,5505]; SPLIT='2026-11-17'
def pct(x,q): x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
def radj(s,col='imp'):
    g=s.groupby('date').agg(h=('hit','sum'),i=(col,'sum'))
    if len(g)==0 or g.i.sum()==0: return dict(R=np.nan,lo=np.nan,hi=np.nan,n=len(g),hits=0,hd=0)
    I=np.random.default_rng(5145).integers(0,len(g),(NB,len(g))); bb=g.h.values[I].sum(1)/g.i.values[I].sum(1)
    return dict(R=float(g.h.sum()/g.i.sum()),lo=pct(bb,2.5),hi=pct(bb,97.5),n=len(g),hits=int(g.h.sum()),hd=int((g.h>0).sum()))
T={s:pd.read_csv(OUT/f't1_tickets_{s}.csv') for s in SEEDS}; Fz=pd.read_csv(OUT/'t1_feas_55.csv',dtype={'unit':str}); t=T[55]
L=['## T1 NBA points 21+ NO']
for shape in ['G1','GS']:
    for mk in ['FIT','ADV','NONE']:
        for band in [10,20,50,100,250,500,1000]:
            s=t[(t['shape']==shape)&(t.markup==mk)&(t.band==band)]
            fz=Fz[(Fz['shape']==shape)&(Fz.markup==mk)&(Fz.band==band)]; br=fz.built.astype(str).str.lower().eq('true').mean() if len(fz) else np.nan
            if len(s)==0: L.append(f"{shape} {mk} {band}x: no builds (build {br:.0%})"); continue
            r=radj(s); raw=radj(s.assign(imp=s['prod']))
            g=s.groupby('date').hit.sum(); sh=(g/g.sum()).sort_values(ascending=False) if g.sum()>0 else None
            top=f"{sh.index[0]} {sh.iloc[0]:.0%}" if sh is not None else '-'
            t2=list(sh.index[:2]) if sh is not None else []
            w2=radj(s[~s.date.isin(t2)])['R'] if t2 else np.nan
            loso=min(radj(s[s.date!=dd])['R'] for dd in s.date.unique()) if s.hit.sum()>0 else np.nan
            h1=radj(s[s.date<=SPLIT])['R']; h2=radj(s[s.date>SPLIT])['R']
            seeds=[radj(T[x][(T[x]['shape']==shape)&(T[x].markup==mk)&(T[x].band==band)])['R'] for x in SEEDS]
            L.append(f"{shape} {mk} {band}x: build {br:.0%}, {len(s)} tickets on {s.date.nunique()} dates, median legs {s.legs.median():.0f}; R_raw {raw['R']:.2f}; R_adj {r['R']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}], {r['hits']} hits on {r['hd']} of {r['n']} dates; top {top}; w/o top 2 {w2:.2f}; LOSO min {loso:.2f}; halves {h1:.2f}/{h2:.2f}; seeds {np.nanmin(seeds):.2f}-{np.nanmax(seeds):.2f}")
L.append('## Who missed (T1 GS FIT)')
for band in [10,50,100]:
    s=t[(t['shape']=='GS')&(t.markup=='FIT')&(t.band==band)&(t.hit==0)]; k=collections.Counter()
    for bs in s.bust.fillna(''):
        for x in str(bs).split(';'):
            if x: k[x]+=1
    L.append(f"{band}x: "+'; '.join(f"{x} killed {c}" for x,c in k.most_common(6)))
txt='\n'.join(L); print(txt); (H/'t1.txt').write_text(txt+'\n')
