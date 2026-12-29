#!/usr/bin/env python3
"""W6-D27: Build entry-timing and ladder panels from pre-Dec-27 real Kalshi snapshots.
Read-only inputs: research/model_continuous/quote_time_log/log/*.parquet (pre-Dec-27),
research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet (subset check),
research/forward_tracker/results.jsonl. Writes only inside research/freebuff_runs/.
"""
import json, duckdb, pandas as pd, numpy as np, sys, datetime
from pathlib import Path

ROOT = Path('/workspace/master-betting')
WORK = ROOT/'research/freebuff_runs/w6_d27_timing_work'
WORK.mkdir(parents=True, exist_ok=True)
QTL = str(ROOT/'research/model_continuous/quote_time_log/log/*.parquet')
B19 = ROOT/'research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet'
RESULTS = ROOT/'research/forward_tracker/results.jsonl'

CORE = "('NBA','NFL','NHL','NCAAB','NCAAF','MLB')"
LADDER_SERIES = "('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS'," \
                "'KXNBASPREAD','KXNBATOTAL','KXNFLSPREAD','KXNFLTOTAL'," \
                "'KXNHLSPREAD','KXNHLTOTAL','KXNCAAMBSPREAD','KXNCAAMBTOTAL')"
WIN_CASE = """CASE WHEN minutes_to_tip >= 1440 THEN '24h+'
                   WHEN minutes_to_tip >= 360  THEN '6-24h'
                   WHEN minutes_to_tip >= 60   THEN '1-6h'
                   ELSE '0-1h' END"""
ET_DATE = "strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')"

con = duckdb.connect()
con.execute("SET memory_limit='400MB'; SET threads=1;")

# ---------------- 1. Timing panel: latest quote in each window per ticker+side ----------------
q = f"""
WITH raw AS (
  SELECT snapshot_id, snapshot_ts_utc, sport, series, market_type, ticker, side, line,
         event_ticker, game_key, game_id, player, team, game_start_utc,
         {ET_DATE} AS slate_date, minutes_to_tip, bid, ask, main_line_rank, model_p,
         {WIN_CASE} AS win
  FROM read_parquet('{QTL}', union_by_name=true)
  WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
    AND snapshot_id < '20261227'
    AND sport IN {CORE}
    AND bid IS NOT NULL AND ask IS NOT NULL AND ask > 0 AND ask < 1
),
ranked AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side, win
              ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC, snapshot_id DESC) rn
  FROM raw
)
SELECT * EXCLUDE(rn) FROM ranked
WHERE rn = 1 AND slate_date <= '2026-12-26'
  AND ask >= 0.80 AND ask <= 0.97
"""
df = con.execute(q).fetchdf()
print('timing panel selected rows', len(df), 'tickers', df.ticker.nunique(), 'dates', df.slate_date.nunique())
if len(df):
    print('date range', df.slate_date.min(), df.slate_date.max())
    print(df.groupby(['win','sport']).size().unstack(fill_value=0).to_string())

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
        t = r.get('ticker')
        v = r.get('result')
        if t and v in ('yes', 'no'):
            res[t] = v

# ---- secondary settlement for NBA/NFL/NHL game markets from batch19 score files ----
B19D = ROOT/'research/runpod_gpu/batch19_build/data'
ALIAS = {
    'NBA': {'GS':'GSW','NO':'NOP','NY':'NYK','SA':'SAS','UTAH':'UTA','WSH':'WAS'},
    'NFL': {'JAX':'JAC','LA':'LAR'},
    'NHL': {'LAK':'LA','NJD':'NJ','SJS':'SJ','TBL':'TB'},
}
games = {}
def add_games(sport, dfg, dcol, acol, hcol, scol_a, scol_h):
    for r in dfg.itertuples(index=False):
        d = str(getattr(r, dcol))[:10]
        if not ('2026-12-03' <= d <= '2026-12-26'):
            continue
        a = str(getattr(r, acol)); h = str(getattr(r, hcol))
        sa = getattr(r, scol_a); sh = getattr(r, scol_h)
        if pd.isna(sa) or pd.isna(sh): continue
        a = ALIAS.get(sport, {}).get(a, a); h = ALIAS.get(sport, {}).get(h, h)
        games[(sport, d, a + h)] = (a, h, float(sa), float(sh))
add_games('NBA', pd.read_parquet(B19D/'nba_games.parquet'), 'date', 'away', 'home', 'away_score', 'home_score')
add_games('NFL', pd.read_parquet(B19D/'nfl_games.parquet'), 'gameday', 'away_team', 'home_team', 'away_score', 'home_score')
add_games('NHL', pd.read_parquet(B19D/'nhl_games.parquet'), 'date', 'away', 'home', 'away_score', 'home_score')

# distinct tickers in game series from quote_time_log pre-Dec-27
con2 = duckdb.connect(); con2.execute("SET memory_limit='300MB'; SET threads=1;")
gt = con2.execute(f"""
  SELECT DISTINCT ticker, sport, series, line, yes_sub_title
  FROM read_parquet('{QTL}', union_by_name=true)
  WHERE snapshot_id < '20261227'
    AND series IN ('KXNBASPREAD','KXNBATOTAL','KXNBAGAME','KXNFLSPREAD','KXNFLTOTAL','KXNFLGAME',
                   'KXNHLSPREAD','KXNHLTOTAL','KXNHLGAME')
""").fetchdf()
con2.close()
score_settled = 0; score_miss = 0
for row in gt.itertuples(index=False):
    t = row.ticker; sp = str(row.sport).upper(); sr = row.series
    parts = t.split('-')
    if len(parts) < 3: continue
    ev = parts[1]; suf = parts[2]
    if not ev.startswith('26DEC'): continue
    d = datetime.datetime.strptime(ev[:7], '%y%b%d').date().isoformat(); tok = ev[7:]
    gid_key = (sp, d, tok)
    if gid_key not in games:
        score_miss += 1; continue
    a, h, sa, sh = games[gid_key]
    tot = sa + sh
    line = float(row.line) if pd.notna(row.line) else None
    res_v = None
    if 'TOTAL' in sr:
        if line is None: continue
        res_v = 'yes' if tot > line else 'no'
    elif 'SPREAD' in sr:
        team = suf.rstrip('0123456789')
        if line is None: continue
        if team == a: margin = sa - sh
        elif team == h: margin = sh - sa
        else: continue
        res_v = 'yes' if margin > line else 'no'
    elif 'GAME' in sr:
        team = suf
        if team == a: res_v = 'yes' if sa > sh else 'no'
        elif team == h: res_v = 'yes' if sh > sa else 'no'
        else: continue
    if res_v:
        # results.jsonl takes precedence if it has the ticker
        if t not in res:
            res[t] = res_v; score_settled += 1
print('score-settled game tickers added', score_settled, 'unmatched game events', score_miss)

df['result'] = df['ticker'].map(res)
df = df[df['result'].notna()].copy()
df['hit'] = (df['side'].astype(str).str.lower() == df['result']).astype(int)
df['spread'] = (pd.to_numeric(df['ask'], errors='coerce') - pd.to_numeric(df['bid'], errors='coerce')).clip(lower=0).round(4)
df['fee'] = np.ceil(0.07*df['ask']*(1-df['ask'])*100 - 1e-12)/100
df['roi'] = (df['hit'] - df['ask'] - df['fee'])/df['ask']
df['sport'] = df['sport'].str.upper()
df['side'] = df['side'].str.lower()
df['ticker_prefix'] = df['ticker'].str.rsplit('-', n=1).str[0]
df['entity'] = df['player'].fillna(df['ticker_prefix'])
# market group label by sport x market family
def mg(r):
    s = r['series']
    if s in ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS'):
        return 'PROPS'
    if 'SPREAD' in s: return 'SPREAD'
    if 'TOTAL' in s: return 'TOTAL'
    if 'GAME' in s: return 'ML'
    return 'OTHER'
df['mktgrp'] = df.apply(mg, axis=1)
# band
df['band'] = np.where((df['ask'] >= 0.85) & (df['ask'] < 0.90), '85-90',
               np.where((df['ask'] >= 0.90) & (df['ask'] <= 0.95), '90-95', 'other'))
df.to_parquet(WORK/'timing_panel.parquet', index=False)
print('timing panel settled', len(df), 'dates', df.slate_date.nunique(),
      'date range', df.slate_date.min(), df.slate_date.max())
print('band counts', df.band.value_counts().to_dict())
print(df.groupby(['win','band']).size().unstack(fill_value=0).to_string())
print(df.groupby(['sport','mktgrp','series']).size().to_string())

# ---------------- 2. Ladder snapshot panel: latest game snapshot per window ----------------
ql = f"""
WITH raw AS (
  SELECT snapshot_id, snapshot_ts_utc, sport, series, market_type, ticker, side, line,
         event_ticker, game_key, player, team, game_start_utc,
         {ET_DATE} AS slate_date, minutes_to_tip, bid, ask, main_line_rank, model_p,
         {WIN_CASE} AS win
  FROM read_parquet('{QTL}', union_by_name=true)
  WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
    AND snapshot_id < '20261227'
    AND sport IN {CORE}
    AND series IN {LADDER_SERIES}
    AND bid IS NOT NULL AND ask IS NOT NULL AND ask > 0 AND ask < 1
),
grank AS (
  SELECT game_key, win, snapshot_id,
         ROW_NUMBER() OVER (PARTITION BY game_key, win
              ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC, snapshot_id DESC) rn
  FROM raw
),
sel AS (
  SELECT DISTINCT game_key, win, snapshot_id FROM grank WHERE rn = 1
)
SELECT r.snapshot_id, r.snapshot_ts_utc, r.sport, r.series, r.market_type, r.ticker,
       r.ticker_prefix, r.side, r.line, r.event_ticker, r.game_key, r.player, r.team,
       r.slate_date, r.minutes_to_tip, r.bid, r.ask, r.main_line_rank, r.model_p, r.win
FROM (
  SELECT snapshot_id, snapshot_ts_utc, sport, series, market_type, ticker,
         rtrim(ticker, '0123456789-') AS ticker_prefix, side, line, event_ticker,
         game_key, player, team, game_start_utc, {ET_DATE} AS slate_date,
         minutes_to_tip, bid, ask, main_line_rank, model_p, {WIN_CASE} AS win
  FROM read_parquet('{QTL}', union_by_name=true)
  WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
    AND snapshot_id < '20261227'
    AND sport IN {CORE}
    AND series IN {LADDER_SERIES}
    AND bid IS NOT NULL AND ask IS NOT NULL AND ask > 0 AND ask < 1
) r
JOIN sel s ON r.game_key = s.game_key AND r.win = s.win AND r.snapshot_id = s.snapshot_id
WHERE r.slate_date <= '2026-12-26'
"""
ldf = con.execute(ql).fetchdf()
con.close()
print('ladder snapshot rows', len(ldf), 'games', ldf.groupby(['game_key','win']).ngroups,
      'dates', ldf.slate_date.nunique())
ldf['result'] = ldf['ticker'].map(res)
ldf = ldf[ldf['result'].notna()].copy()
ldf['hit'] = (ldf['side'].astype(str).str.lower() == ldf['result']).astype(int)
ldf['spread'] = (pd.to_numeric(ldf['ask'], errors='coerce') - pd.to_numeric(ldf['bid'], errors='coerce')).clip(lower=0).round(4)
ldf['fee'] = np.ceil(0.07*ldf['ask']*(1-ldf['ask'])*100 - 1e-12)/100
ldf['roi'] = (ldf['hit'] - ldf['ask'] - ldf['fee'])/ldf['ask']
ldf['sport'] = ldf['sport'].str.upper()
ldf['side'] = ldf['side'].str.lower()
# ladder id = series + ticker_prefix
ldf['ladder_id'] = ldf['series'] + '|' + ldf['ticker_prefix']
def mg2(s):
    if s in ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS'): return 'PROPS'
    if 'SPREAD' in s: return 'SPREAD'
    if 'TOTAL' in s: return 'TOTAL'
    return 'OTHER'
ldf['mktgrp'] = ldf['series'].map(mg2)
# safety rank within ladder+side: YES safer = lower line; NO safer = higher line
ldf['line_f'] = pd.to_numeric(ldf['line'], errors='coerce')
ldf.to_parquet(WORK/'ladder_snapshots.parquet', index=False)
print('ladder settled rows', len(ldf), 'ladders', ldf.ladder_id.nunique())
print(ldf.groupby(['win']).agg(rows=('hit','size'),
      ladders=('ladder_id','nunique')).to_string())
