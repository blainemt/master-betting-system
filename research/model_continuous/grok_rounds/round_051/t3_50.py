#!/usr/bin/env python3
"""Round 051 T3 for 2-game 50x from round 050 tickets, plus T1 first-half scoring vs excess summary."""
import sys, numpy as np, pandas as pd
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S
from scipy.stats import spearmanr
SG=S.GF.dropna(subset=['goals']).groupby('date').goals.mean().to_dict(); SPLIT='2026-11-18'
L=[]
for m in ['ANCH10','ANCH10H']:
    t=pd.read_csv(G/'round_050'/'out'/f'tickets_{m}_50.csv'); out=[]
    for lab,ss in [('all',t),('H1',t[t.date<=SPLIT]),('H2',t[t.date>SPLIT])]:
        g=ss.groupby('date').agg(h=('hit','sum'),i=('imp','sum')); g['R']=g.h/g.i; g['goals']=[SG.get(d,np.nan) for d in g.index]; g=g.dropna(subset=['goals'])
        rho=spearmanr(g.goals,g.R).statistic if g.R.nunique()>1 else np.nan
        gs=g.sort_values('goals'); half=len(gs)//2
        def R(ds): x=ss[ss.date.isin(ds)]; return x.hit.sum()/x.imp.sum() if len(x) and x.imp.sum()>0 else np.nan
        out.append(f"{lab}: rho {rho:+.2f} ({len(g)} dates, {int(g.h.sum())} hits); lowest-scoring half R {R(gs.index[:half]):.2f}, highest-scoring half R {R(gs.index[-half:]):.2f}")
    L.append(f"G2@50x {m} (round 050 tickets): "+' | '.join(out))
txt='\n'.join(L); print(txt); open(H/'t3_50.txt','w').write(txt+'\n')
