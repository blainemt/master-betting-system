#!/usr/bin/env python3
"""Build ticket simulation pools from F3 real-Kalshi band panel (no raw prediction dumps kept)."""
import pandas as pd, numpy as np
from pathlib import Path
ROOT=Path('/workspace/master-betting'); WORK=ROOT/'research/freebuff_runs/fbqwin85_work'
d=pd.read_parquet(WORK/'f3_pregame_panel.parquet')
d['model_edge']=d.model_p-d.ask
d=d[(d.ask>=0.80)&(d.ask<=0.96)&(d.spread<=0.05)&(d.slate_date<='2026-12-26')].copy()
d['band']=pd.cut(d.ask,[0.7999,0.85,0.90,0.96],labels=['80-85','85-90','90-96']).astype(str)
d['split']=np.where(d.slate_date<='2026-12-12','train','test')
defs={
 'nba3pt_yes_0.5_85_90': (d.series=='KXNBA3PT')&(d.side=='yes')&(d.line==0.5)&(d.band=='85-90'),
 'nbaast_yes_35_45_85_90': (d.series=='KXNBAAST')&(d.side=='yes')&(d.line>=3.5)&(d.line<=4.5)&(d.band=='85-90'),
 'nbareb_yes_35_45_85_90': (d.series=='KXNBAREB')&(d.side=='yes')&(d.line>=3.5)&(d.line<=4.5)&(d.band=='85-90'),
 'nhlpts_no_1.5_80_85': (d.series=='KXNHLPTS')&(d.side=='no')&(d.line==1.5)&(d.band=='80-85'),
 'ncaab_spread_yes_85_90': (d.series=='KXNCAAMBSPREAD')&(d.side=='yes')&(d.band=='85-90'),
 'ncaab_spread_yes_extreme_90_96': (d.series=='KXNCAAMBSPREAD')&(d.side=='yes')&(d.band=='90-96')&(d.main_line_rank>=10),
 'core_all_band': d.sport.isin(['NBA','NHL']),
 'all_band': pd.Series(True, index=d.index),
}
parts=[]
for name,mask in defs.items():
    x=d[mask].copy()
    x['pool']=name
    x['entity']=x['player'].fillna(x['ticker'])
    parts.append(x[['pool','split','sport','series','side','slate_date','game_key','ticker','entity','ask','hit','band','line']])
out=pd.concat(parts, ignore_index=True)
out.to_parquet(WORK/'ticket_pools.parquet', index=False)
print('pools rows', len(out), 'pools', out.pool.nunique(), 'size_kb', round((WORK/'ticket_pools.parquet').stat().st_size/1024,1))
print(out.groupby(['pool','split']).agg(n=('hit','size'),games=('game_key','nunique'),dates=('slate_date','nunique'),hit=('hit','mean'),ask=('ask','mean')).round(3).to_string())
