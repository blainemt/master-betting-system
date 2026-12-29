#!/usr/bin/env python3
"""Round 043: section 2.2 stress battery on round 042 outputs (no rebuild). Adds halves, >=4-game slates for the 2-game shapes, and a support count; LOSO/seeds/date weight/build rate come from round_042/results.json."""
import sys, json, numpy as np, pandas as pd
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; R=G/'round_042'
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S
NG=S.P.groupby('date').gid.nunique().to_dict(); NB=2000; L=[]
def pct(x,q): x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
def paired(t,b,band):
    s=t[(t.build==b)&(t.band==band)]
    x=s[s.arm=='CAP'].set_index(['date','draw'])[['pnl','hit']]; y=s[s.arm=='BASE'].set_index(['date','draw'])[['pnl','hit']]
    w=x.join(y,lsuffix='_a',rsuffix='_b',how='inner').reset_index(); w['d']=w.pnl_a-w.pnl_b; return w
def de(w,seed=4339):
    if len(w)==0: return float('nan'),float('nan'),float('nan'),0
    dm=w.groupby('date').d.mean(); v=dm.values; I=np.random.default_rng(seed).integers(0,len(v),(NB,len(v))); b=v[I].mean(1)
    return float(v.mean()),pct(b,2.5),pct(b,97.5),len(v)
J=json.load(open(R/'results.json'))
L.append('# Round 042 (CAP one leg per player vs tier-1-first) through the section 2.2 battery')
for m in ['FIT','ZERO','CORRH','CORR']:
    t=pd.read_csv(R/f'tickets_{m}.csv')
    for b,band in [('G2',50),('G2',100),('G2',250),('G3',500),('G3',1000)]:
        w=paired(t,b,band)
        if len(w)==0: L.append(f'{m} {b} {band}x: no matched tickets'); continue
        full=de(w); h1=de(w[w.date<='2026-11-18']); h2=de(w[w.date>'2026-11-18'])
        w4=w[w.date.map(NG)>=4]; s4=de(w4)
        hd=len(set(w[w.hit_a==1].date)|set(w[w.hit_b==1].date))
        L.append(f'{m} {b} {band}x: full {full[0]:+.3f} [{full[1]:+.3f}, {full[2]:+.3f}] ({full[3]} dates, {hd} hit dates) | first half (<= Nov 18) {h1[0]:+.3f} [{h1[1]:+.3f}, {h1[2]:+.3f}] ({h1[3]}) | second half {h2[0]:+.3f} [{h2[1]:+.3f}, {h2[2]:+.3f}] ({h2[3]}) | >=4-game slates {s4[0]:+.3f} [{s4[1]:+.3f}, {s4[2]:+.3f}] ({s4[3]})')
fills=pd.read_csv(G/'round_033'/'fills_sides.csv')
L.append(f'Support: real fills with NHL props and zero repeated players: {int(((fills.hasNHL==1)&(fills.pairs==0)).sum())} of {len(fills)}; NHL fills with >=30 legs: {int(((fills.hasNHL==1)&(fills.n>=30)).sum())}; any fill with >=30 legs: {int((fills.n>=30).sum())}; max legs {int(fills.n.max())}')
L.append('Round 042 calls (from results.json): '+'; '.join(f'{k}: {v}' for k,v in J['calls'].items()))
txt='\n'.join(L); print(txt); (H/'stress042.txt').write_text(txt+'\n')
