#!/usr/bin/env python3
"""Build compact F3 Dec-2026 real-Kalshi per-leg panel (latest pregame snapshot per ticker+side)."""
import json, time
from pathlib import Path
import pandas as pd
import duckdb

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/fbq944_work'
WORK.mkdir(parents=True, exist_ok=True)
QTL = str(ROOT / 'research/model_continuous/quote_time_log/log/*.parquet')
RESULTS = ROOT / 'research/forward_tracker/results.jsonl'
OUT = WORK / 'f3_panel.parquet'

t0 = time.time()
con = duckdb.connect()
con.execute("SET memory_limit='320MB'; SET threads=1; SET enable_progress_bar=false;")
q = f"""
WITH raw AS (
  SELECT snapshot_ts_utc, sport, series, market_type, ticker, line, strike_type,
         game_key, event_ticker, game_id, player, team, game_start_utc, minutes_to_tip,
         pregame, side, bid, ask, ask_valid, mid, model_p,
         main_line_rank, proj_minutes, injury_status, yes_sub_title, kalshi_title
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
print(f'raw latest rows {len(df)} tickers {df.ticker.nunique()} in {time.time()-t0:.1f}s', flush=True)
gs = pd.to_datetime(df['game_start_utc'], utc=True)
df['slate_date'] = gs.dt.tz_convert('America/New_York').dt.date.astype(str)
df['sport'] = df['sport'].astype(str).str.upper()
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
df['settled'] = df['result'].isin(['yes', 'no'])
df = df[df['settled']].copy()
df['hit'] = (df['side'].astype(str).str.lower() == df['result']).astype('int8')
for c in ['ask', 'bid', 'mid', 'minutes_to_tip', 'model_p', 'line', 'main_line_rank', 'proj_minutes']:
    df[c] = pd.to_numeric(df[c], errors='coerce')
df['spread'] = (df['ask'] - df['bid']).clip(lower=0).round(4)
df['side'] = df['side'].astype(str).str.lower()
df['player_n'] = (df['player'].astype(str).str.lower()
                  .str.replace(r"[.'\u2019]", '', regex=True)
                  .str.replace(r'\s+', ' ', regex=True).str.strip())
df['entity'] = df['player_n'].where(df['player_n'].notna() & (df['player_n'] != '') & (df['player_n'] != 'nan'),
                                    df['ticker'])
df['game_key'] = df['game_key'].fillna(df['game_id']).astype(str)
df.to_parquet(OUT, index=False)
print(f'settled rows {len(df)} tickers {df.ticker.nunique()} dates {df.slate_date.nunique()} '
      f'range {df.slate_date.min()}..{df.slate_date.max()}', flush=True)
print('sports', df.sport.value_counts().to_dict(), flush=True)
print('model_p>=0.8', (df.model_p >= 0.8).sum(), 'model_p>=0.8 NBA', ((df.model_p >= 0.8) & (df.sport == 'NBA')).sum(), flush=True)
print('PROT rows', df['series'].astype(str).str.contains('PROT').sum(), flush=True)
print('done in', round(time.time()-t0, 1), 's', flush=True)
