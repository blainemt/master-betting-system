#!/usr/bin/env python3
"""Score the descriptive ask-shift (T1 add-on)."""
import numpy as np, pandas as pd
from pathlib import Path
H=Path(__file__).resolve().parent; OUT=H/'out'; SPLIT='2026-11-18'; NB=2000
def ci(g,col):
    I=np.random.default_rng(5145).integers(0,len(g),(NB,len(g))); b=g.h.values[I].sum(1)/g[col].values[I].sum(1); return np.percentile(b,2.5),np.percentile(b,97.5)
L=[]
for m in ['ANCH10','ANCH10H']:
    ts=[pd.read_csv(OUT/f'shift_tickets_{m}_{s}.csv') for s in [50,5001,5002,5003,5004,5005]]
    for lab,f in [('first half',lambda t:t[t.date<=SPLIT]),('second half',lambda t:t[t.date>SPLIT]),('all',lambda t:t)]:
        rr=[]
        for t in ts:
            s=f(t); g=s.groupby('date').agg(h=('hit','sum'),r=('imp_raw','sum'),a=('imp_adj','sum'))
            rr.append((g.h.sum()/g.r.sum(),g.h.sum()/g.a.sum()))
        s=f(ts[0]); g=s.groupby('date').agg(h=('hit','sum'),r=('imp_raw','sum'),a=('imp_adj','sum'))
        lo,hi=ci(g,'a'); lo2,hi2=ci(g,'r')
        L.append(f"{m} {lab}: main seed raw R_adj {rr[0][0]:.2f} [{lo2:.2f}, {hi2:.2f}] → shifted {rr[0][1]:.2f} [{lo:.2f}, {hi:.2f}]; seeds raw {min(x[0] for x in rr):.2f}–{max(x[0] for x in rr):.2f}, shifted {min(x[1] for x in rr):.2f}–{max(x[1] for x in rr):.2f}; {int(g.h.sum())} hits on {len(g)} dates")
txt='\n'.join(L); print(txt); (H/'shift_results.txt').write_text(txt+'\n')
