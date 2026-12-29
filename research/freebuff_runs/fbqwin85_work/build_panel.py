#!/usr/bin/env python3
"""Build compact F3 real-Kalshi pregame panel (latest pregame snapshot per ticker+side).
Read-only inputs; writes only inside research/freebuff_runs/fbqwin85_work/.
"""
import json, duckdb, pandas as pd
from pathlib import Path

ROOT = Path('/workspace/master-betting')
WORK = ROOT/'research/freebuff_runs/fbqwin85_work'
QTL = str(ROOT/'research/model_continuous/quote_time_log/log/*.parquet')
RESULTS = ROOT/'research/forward_tracker/results.jsonl'

con = duckdb.connect()
con.execute("SET memory_limit='400MB'; SET threads=2;")
q = f"""
WITH raw AS (
  SELECT snapshot_ts_utc, sport, series, ticker, line, game_key, game_start_utc,
         minutes_to_tip, pregame, side, bid, ask, ask_valid, model_p, player, team,
         yes_sub_title, game_date_pt, main_line_rank, proj_minutes, injury_status, market_type
  FROM read_parquet('{QTL}', union_by_name=true)
  WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
),
ranked AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rn
  FROM raw
)
SELECT * FROM ranked WHERE rn = 1
"""
df = con.execute(q).fetchdf()
print('latest pregame rows', len(df), 'tickers', df.ticker.nunique(), 'dates raw', df.game_date_pt.min(), df.game_date_pt.max())

# ET slate date from UTC game_start
gs = pd.to_datetime(df['game_start_utc'], utc=True)
df['slate_date'] = gs.dt.tz_convert('America/New_York').dt.date.astype(str)
df = df[df['slate_date'] <= '2026-12-26'].copy()

# results
res = {}
with open(RESULTS) as f:
    for line in f:
        line=line.strip()
        if not line: continue
        try:
            r=json.loads(line)
        except Exception: continue
        if r.get('ticker'): res[r['ticker']] = r.get('result')
df['result'] = df['ticker'].map(res)
df = df[df['result'].isin(['yes','no'])].copy()
df['hit'] = (df['side'].astype(str).str.lower() == df['result']).astype(int)
df['spread'] = (df['ask'] - df['bid']).clip(lower=0).round(4)
df['sport'] = df['sport'].astype(str).str.upper()
df.to_parquet(WORK/'f3_pregame_panel.parquet', index=False)
print('settled rows', len(df), 'legs', df.ticker.nunique(), 'dates', df.slate_date.nunique(), df.slate_date.min(), df.slate_date.max())
print('sports', df.sport.value_counts().to_dict())
print('series', df.series.value_counts().to_dict())
b = df[(df.ask>=0.80)&(df.ask<=0.96)&(df.spread<=0.05)]
print('\nband 0.80-0.96 spread<=0.05 rows', len(b), 'legs', b.ticker.nunique(), 'dates', b.slate_date.nunique())
print(b.groupby(['sport','series','side']).agg(n=('hit','size'),ask=('ask','mean'),hit=('hit','mean')).round(4).to_string())
