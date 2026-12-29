#!/usr/bin/env python3
"""Build T3 pool: quote-time log NBA prop pregame asks joined to overconf_fwd settled results."""
import json, glob, numpy as np, pandas as pd
from pathlib import Path
H=Path(__file__).resolve().parent; MB=Path('/workspace/master-betting/research')
fs=sorted(glob.glob(str(MB/'model_continuous/quote_time_log/log/snap_*.parquet')))
A=pd.concat([pd.read_parquet(f,columns=['series','ticker','game_key','game_id','game_date_pt','minutes_to_tip','no_ask','side','line','player','snapshot_ts_utc']) for f in fs])
A=A[A.series.isin(['KXNBAPTS','KXNBA3PT','KXNBAAST','KXNBAREB'])&(A.side=='no')&(A.minutes_to_tip>0)&(A.minutes_to_tip<=360)&(A.game_date_pt<='2026-12-14')]
A=A.sort_values('minutes_to_tip').drop_duplicates('ticker')  # last snapshot before tip within 6h
caps={}
for l in open(MB/'codex_manager/builds/2026-12-04_overconf_fwd/forward_captures.jsonl'):
    r=json.loads(l); caps[r['capture_id']]=r['ticker']
res={}
for l in open(MB/'codex_manager/builds/2026-12-04_overconf_fwd/forward_grades.jsonl'):
    g=json.loads(l); t=caps.get(g['capture_id'])
    if t: res[t]=g['venue_result']
A['result']=A.ticker.map(res)
A['k']=pd.to_numeric(A.line,errors='coerce')
miss=A.k.isna(); A.loc[miss,'k']=pd.to_numeric(A.loc[miss,'ticker'].str.rsplit('-',n=1).str[-1],errors='coerce')
A.to_csv(H/'out/t3_pool_all.csv',index=False)
print(len(A), A.result.value_counts(dropna=False).to_dict())
print(A.groupby('series').agg(n=('ticker','size'),graded=('result',lambda s:s.notna().sum()),games=('game_key','nunique')))
print(A[['k','line']].describe())
print(A.minutes_to_tip.describe())
