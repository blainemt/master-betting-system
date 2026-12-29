#!/usr/bin/env python3
"""FBQ-880 build compact F3 real-Kalshi pregame leg panel (read-only inputs).
Construction reused from FBQ-840 build_panel.py: latest pregame snapshot per ticker+side,
pregame=true, ask_valid=true, minutes_to_tip>0, settled by results.jsonl,
game_start_utc -> America/New_York ET slate_date, cutoff slate_date <= 2026-12-27.
Writes only inside research/freebuff_runs/fbq880_work/.
"""
import json
import numpy as np
import pandas as pd
import duckdb
from pathlib import Path

ROOT = Path('/workspace/master-betting')
RUNS = ROOT / 'research/freebuff_runs'
WORK = RUNS / 'fbq880_work'
WORK.mkdir(parents=True, exist_ok=True)
QTL = str(ROOT / 'research/model_continuous/quote_time_log/log/*.parquet')
RESULTS = ROOT / 'research/forward_tracker/results.jsonl'
CUTOFF = '2026-12-27'
CORE = ['NBA', 'NFL', 'NHL', 'NCAAB', 'NCAAF', 'MLB']

con = duckdb.connect()
con.execute("SET memory_limit='320MB'; SET threads=1;")
q = f"""
WITH raw AS (
  SELECT snapshot_ts_utc, sport, series, market_type, ticker, line, strike_type,
         game_key, event_ticker, game_id, player, team, game_start_utc, game_date_pt,
         minutes_to_tip, pregame, side, bid, ask, ask_valid, mid, volume, open_interest,
         model_p, model_p_raw, main_line_rank, proj_minutes, injury_status, yes_sub_title,
         kalshi_title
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
con.close()
print('F3 latest pregame rows', len(df), 'tickers', df.ticker.nunique())
gs = pd.to_datetime(df['game_start_utc'], utc=True)
df['slate_date'] = gs.dt.tz_convert('America/New_York').dt.date.astype(str)
df = df[df['slate_date'] <= CUTOFF].copy()
df['sport'] = df['sport'].astype(str).str.upper()
df = df[df['sport'].isin(CORE)].copy()
print('after cutoff/core', len(df), 'dates', df.slate_date.nunique(), df.slate_date.min(), df.slate_date.max())

tickers = set(df['ticker'].astype(str))
res = {}
with open(RESULTS) as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        tk = r.get('ticker')
        if tk in tickers:
            res[tk] = r.get('result')
df['result'] = df['ticker'].map(res)
df = df[df['result'].isin(['yes', 'no'])].copy()
df['hit'] = (df['side'].astype(str).str.lower() == df['result']).astype(int)
for c in ['ask', 'bid', 'mid', 'minutes_to_tip', 'model_p', 'line', 'volume', 'open_interest', 'proj_minutes']:
    df[c] = pd.to_numeric(df[c], errors='coerce')
df['spread'] = (df['ask'] - df['bid']).clip(lower=0).round(4)
df['half_spread'] = ((df['ask'] - df['bid']) / 2.0).clip(lower=0)
df.loc[df['ask'] < df['bid'], 'half_spread'] = 0.0
df['side'] = df['side'].astype(str).str.lower()
df['player_n'] = (df['player'].astype(str).str.lower()
                  .str.replace(r"[.'']", '', regex=True)
                  .str.replace(r'\s+', ' ', regex=True).str.strip())
df['entity'] = df['player_n'].where(df['player_n'].notna() & (df['player_n'] != '') & (df['player_n'] != 'nan'), df['ticker'])
df['game_key'] = df['game_key'].fillna(df['game_id']).astype(str)

df.to_parquet(WORK / 'f3_panel.parquet', index=False)
print('settled rows', len(df), 'legs', df.ticker.nunique(), 'dates', df.slate_date.nunique())
print('dates', sorted(df.slate_date.unique().tolist()))
print('sports', df.sport.value_counts().to_dict())
print('series', df.series.value_counts().head(20).to_dict())
print('spread<=.05 ask 0.05..0.99 rows', int(((df.spread <= 0.05) & (df.ask > 0.05) & (df.ask <= 0.99)).sum()))
print('mid band 35-65c rows', int(((df.spread <= 0.05) & (df.ask >= 0.35) & (df.ask < 0.65)).sum()))
print('85-95c rows', int(((df.spread <= 0.05) & (df.ask >= 0.85) & (df.ask <= 0.95)).sum()))
