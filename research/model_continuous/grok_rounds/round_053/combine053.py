#!/usr/bin/env python3
"""Round 053 scoring per PREREG.md."""
import numpy as np, pandas as pd, collections
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; OUT=H/'out'
NB=2000; SEEDS=[53,5301,5302,5303,5304,5305]; SPLIT='2026-11-17'; L=[]
def pct(x,q): x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
def radj(s,col='imp'):
    g=s.groupby('date').agg(h=('hit','sum'),i=(col,'sum'))
    if len(g)==0 or g.i.sum()==0: return dict(R=np.nan,lo=np.nan,hi=np.nan,n=len(g),hits=0,hd=0)
    I=np.random.default_rng(5145).integers(0,len(g),(NB,len(g))); bb=g.h.values[I].sum(1)/g.i.values[I].sum(1)
    return dict(R=float(g.h.sum()/g.i.sum()),lo=pct(bb,2.5),hi=pct(bb,97.5),n=len(g),hits=int(g.h.sum()),hd=int((g.h>0).sum()))
T={s:pd.read_csv(OUT/f'tickets_{s}.csv') for s in SEEDS}; F={s:pd.read_csv(OUT/f'feas_{s}.csv') for s in SEEDS}
d=pd.read_csv(G/'round_017'/'rows_exposed.csv'); d=d[d.series.isin(['KXNBAPTS','KXNBA3PT'])&(d.date<='2026-12-14')]
NG=d.groupby('date').gid.nunique().to_dict()
# leg level
e=d[(d.no_ask>=0.80)&(d.no_ask<=0.97)].drop_duplicates('ticker').copy()
e['low']=(((e.series=='KXNBAPTS')&(e.k<=15))|((e.series=='KXNBA3PT')&(e.k<=2)))
L.append('## Leg level: NO legs ask .80-.97, hit vs ask (pp), exposed Oct 20 - Dec 14')
for (s_,low),g in e.groupby(['series','low']):
    L.append(f"{s_} {'low rung' if low else 'high-alt'}: n {len(g)}, hit {g.y.mean():.3f} vs ask {g.no_ask.mean():.3f}, diff {(g.y.mean()-g.no_ask.mean())*100:+.2f} pp; first half {(g[g.date<=SPLIT].y.mean()-g[g.date<=SPLIT].no_ask.mean())*100:+.2f}, second {(g[g.date>SPLIT].y.mean()-g[g.date>SPLIT].no_ask.mean())*100:+.2f}")
for ab,lo,hi in [('.80-.87',.80,.87),('.87-.93',.87,.93),('.93-.97',.93,.9701)]:
    g=e[(~e.low)&(e.no_ask>=lo)&(e.no_ask<hi)]
    L.append(f"high-alt {ab}: n {len(g)}, hit {g.y.mean():.3f} vs ask {g.no_ask.mean():.3f}, diff {(g.y.mean()-g.no_ask.mean())*100:+.2f} pp")
L.append('## Tickets (main seed 53)')
t=T[53]; fe=F[53]
for mk in ['FIT','ADV','NONE']:
    for shape in ['G2','GS']:
        for band in [10,25,50,100,250,500,1000]:
            s=t[(t.markup==mk)&(t['shape']==shape)&(t.band==band)]
            fz=fe[(fe.markup==mk)&(fe['shape']==shape)&(fe.band==band)]; br=fz.built.astype(str).str.lower().eq('true').mean() if len(fz) else np.nan
            if len(s)==0: L.append(f"{mk} {shape} {band}x: no builds (build rate {br:.0%})"); continue
            r=radj(s); rr=radj(s.assign(imp=s['prod']))
            g=s.groupby('date').hit.sum(); sh=(g/g.sum()).sort_values(ascending=False) if g.sum()>0 else None
            top=f"{sh.index[0]} {sh.iloc[0]:.0%}" if sh is not None else '-'
            top2=list(sh.index[:2]) if sh is not None else []
            w2=radj(s[~s.date.isin(top2)])['R'] if top2 else np.nan
            loso=min(radj(s[s.date!=dd])['R'] for dd in s.date.unique()) if s.hit.sum()>0 else np.nan
            h1=radj(s[s.date<=SPLIT])['R']; h2=radj(s[s.date>SPLIT])['R']
            big=radj(s[s.date.map(NG)>=6])['R']
            de=(s.groupby('date').pnl.mean().mean())
            seeds=[radj(T[x][(T[x].markup==mk)&(T[x]['shape']==shape)&(T[x].band==band)])['R'] for x in SEEDS]
            L.append(f"{mk} {shape} {band}x: built {br:.0%}, {len(s)} tickets, legs median {s.legs.median():.0f}, mean payout {s.pay.mean():.1f}; R_raw {rr['R']:.2f}; R_adj {r['R']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}], {r['hits']} hits on {r['hd']} of {r['n']} dates; top {top}; w/o top 2 {w2:.2f}; LOSO min {loso:.2f}; halves {h1:.2f}/{h2:.2f}; 6+ games {big:.2f}; $/ticket date-equal {de:+.2f}; seeds {np.nanmin(seeds):.2f}-{np.nanmax(seeds):.2f}")
L.append('## Paired G2 vs GS, $1 P&L per date (FIT), main seed')
for band in [10,25,50,100,250,500,1000]:
    a=t[(t.markup=='FIT')&(t['shape']=='G2')&(t.band==band)].groupby('date').pnl.mean(); b=t[(t.markup=='FIT')&(t['shape']=='GS')&(t.band==band)].groupby('date').pnl.mean()
    j=pd.concat([a,b],axis=1,keys=['a','b']).dropna()
    if len(j)<3: L.append(f"{band}x: too few dates"); continue
    dd=(j.a-j.b).values; I=np.random.default_rng(7).integers(0,len(dd),(NB,len(dd))); bs=dd[I].mean(1)
    L.append(f"{band}x: G2 - GS date-equal $1 P&L {dd.mean():+.3f} [{pct(bs,2.5):+.3f}, {pct(bs,97.5):+.3f}] over {len(j)} dates")
L.append('## Who missed (main seed, FIT, losing tickets; top busted legs)')
info=d.drop_duplicates('ticker'); 
for shape,band in [('G2',50),('GS',50),('G2',10),('GS',250),('GS',1000)]:
    s=t[(t.markup=='FIT')&(t['shape']==shape)&(t.band==band)&(t.hit==0)]
    k=collections.Counter()
    for dt,bs in zip(s.date,s.bust.fillna('')):
        for x in str(bs).split(';'):
            if x: k[(dt,x)]+=1
    L.append(f"{shape} {band}x ({len(s)} losing tickets): "+'; '.join(f"{dt} {x} killed {c}" for (dt,x),c in k.most_common(6)))
txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n')
