#!/usr/bin/env python3
"""Round 030 leg flags: top-2 players per game by PTS 2+ YES price (lowest NO ask). Read-only. Paper only."""
import sys, numpy as np, pandas as pd
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S28
r26=S28.r26; P=S28.P.copy(); GF=S28.GF.copy()
d0=r26.d0
k2=d0[(d0.series=='KXNHLPTS')&(d0.k==2)].copy(); k2['gid']=k2.gid.astype(str)
k2['pn']=k2.title.str.split(':').str[0].map(r26.nm)
# last pre-tip ask per player/game (smallest age_h), then rank by NO ask ascending within game
k2=k2.sort_values('age_h').drop_duplicates(['date','gid','pn'])
k2['rk']=k2.groupby(['date','gid']).no_ask.rank(method='first')
top=k2[k2.rk<=2][['date','gid','pn','no_ask']].rename(columns={'no_ask':'k2ask'})
P=P.merge(top,on=['date','gid','pn'],how='left'); P['top2']=P.k2ask.notna()
