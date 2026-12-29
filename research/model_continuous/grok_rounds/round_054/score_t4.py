#!/usr/bin/env python3
import numpy as np, pandas as pd, collections
from pathlib import Path
H=Path(__file__).resolve().parent; OUT=H/'out'; NB=2000; SEEDS=[54,5401,5402,5403,5404,5405]
def pct(x,q): x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
def radj(s,col='imp',cl='date'):
    g=s.groupby(cl).agg(h=('hit','sum'),i=(col,'sum'))
    if len(g)==0 or g.i.sum()==0: return dict(R=np.nan,lo=np.nan,hi=np.nan,n=len(g),hits=0,hd=0)
    I=np.random.default_rng(5145).integers(0,len(g),(NB,len(g))); bb=g.h.values[I].sum(1)/g.i.values[I].sum(1)
    return dict(R=float(g.h.sum()/g.i.sum()),lo=pct(bb,2.5),hi=pct(bb,97.5),n=len(g),hits=int(g.h.sum()),hd=int((g.h>0).sum()))
L=['## T4 NCAAB leg level, NO ask .80-.97, last pre-tip quote, Dec 1-14']
a=pd.read_csv(OUT/'t4_all.csv'); a=a[(a.no_ask>=.80)&(a.no_ask<=.97)].copy(); a['e']=a.y_no-a.no_ask
def gci(g):
    gs=[x.e.values for _,x in g.groupby('game_id')]
    rng=np.random.default_rng(54); bs=[np.concatenate([gs[i] for i in rng.integers(0,len(gs),len(gs))]).mean() for _ in range(NB)]
    return np.percentile(bs,2.5)*100,np.percentile(bs,97.5)*100
for (s,alt),g in a.groupby(['series','alt']):
    lo,hi=gci(g); h1=g[g.date<='2026-12-07']; h2=g[g.date>'2026-12-07']
    L.append(f"{s} {'alt' if alt else 'near main'}: n {len(g)}, games {g.game_id.nunique()}, NO hit {g.y_no.mean():.3f} vs ask {g.no_ask.mean():.3f}, diff {g.e.mean()*100:+.2f} [{lo:+.2f}, {hi:+.2f}]; halves {h1.e.mean()*100:+.2f} / {h2.e.mean()*100:+.2f}")
T={s:pd.read_csv(OUT/f't4_tickets_{s}.csv') for s in SEEDS}; Fz=pd.read_csv(OUT/'t4_feas_54.csv'); t=T[54]
L.append('## T4 slate-wide NCAAB alt NO parlays (main seed 54)')
for mk in ['FIT','ADV','NONE']:
    for band in [10,20,50]:
        s=t[(t.markup==mk)&(t.band==band)]; fz=Fz[(Fz.markup==mk)&(Fz.band==band)]; br=fz.built.astype(str).str.lower().eq('true').mean()
        if len(s)==0: L.append(f"{mk} {band}x: no builds ({br:.0%})"); continue
        r=radj(s); raw=radj(s.assign(imp=s['prod']))
        g=s.groupby('date').hit.sum(); sh=(g/g.sum()).sort_values(ascending=False) if g.sum()>0 else None
        top=f"{sh.index[0]} {sh.iloc[0]:.0%}" if sh is not None else '-'
        t2=list(sh.index[:2]) if sh is not None else []
        w2=radj(s[~s.date.isin(t2)])['R'] if t2 else np.nan
        h1=radj(s[s.date<='2026-12-07'])['R']; h2=radj(s[s.date>'2026-12-07'])['R']
        seeds=[radj(T[x][(T[x].markup==mk)&(T[x].band==band)])['R'] for x in SEEDS]
        L.append(f"{mk} {band}x: build {br:.0%}, {len(s)} tickets, median legs {s.legs.median():.0f}; R_raw {raw['R']:.2f}; R_adj {r['R']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}], {r['hits']} hits on {r['hd']} of {r['n']} dates; top {top}; w/o top 2 {w2:.2f}; halves {h1:.2f}/{h2:.2f}; seeds {np.nanmin(seeds):.2f}-{np.nanmax(seeds):.2f}")
L.append('## Who missed (T4 FIT)')
for band in [10,20,50]:
    s=t[(t.markup=='FIT')&(t.band==band)&(t.hit==0)]; k=collections.Counter()
    for bs in s.bust.fillna(''):
        for x in str(bs).split(';'):
            if x: k[x]+=1
    L.append(f"{band}x: "+'; '.join(f"{x} killed {c}" for x,c in k.most_common(6)))
txt='\n'.join(L); print(txt); (H/'t4.txt').write_text(txt+'\n')
