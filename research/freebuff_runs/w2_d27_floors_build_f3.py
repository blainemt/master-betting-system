#!/usr/bin/env python3
"""W2-D27: Build compact real-Kalshi F3 panel (Dec-2026, cutoff <= 2026-12-26)
for player-floor study. Read-only inputs; writes only inside research/freebuff_runs/."""
import json, duckdb, pandas as pd, numpy as np
from pathlib import Path

ROOT = Path('/workspace/master-betting')
WORK = ROOT/'research/freebuff_runs/w2_d27_floors_work'
WORK.mkdir(parents=True, exist_ok=True)
QTL = str(ROOT/'research/model_continuous/quote_time_log/log/*.parquet')
RESULTS = ROOT/'research/forward_tracker/results.jsonl'
B19 = ROOT/'research/runpod_gpu/batch19_build/data'

con = duckdb.connect()
con.execute("SET memory_limit='320MB'; SET threads=1;")
q = f"""
WITH raw AS (
  SELECT snapshot_ts_utc, sport, series, market_type, ticker, line, strike_type,
         game_key, event_ticker, game_id, player, team, game_start_utc, game_date_pt,
         minutes_to_tip, pregame, side, bid, ask, ask_valid, model_p, model_p_raw,
         main_line_rank, proj_minutes, injury_status
  FROM read_parquet('{QTL}', union_by_name=true)
  WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
    AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS')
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
df = df[df['slate_date'] <= '2026-12-26'].copy()
print('after date cutoff', len(df), 'dates', df.slate_date.nunique(), df.slate_date.min(), df.slate_date.max())

# outcomes after cutoff filter (never read/join Dec 27+ outcomes)
res = {}
with open(RESULTS) as f:
    for line in f:
        line = line.strip()
        if not line: continue
        try: r = json.loads(line)
        except Exception: continue
        if r.get('ticker'): res[r['ticker']] = r.get('result')
df['result'] = df['ticker'].map(res)
df = df[df['result'].isin(['yes', 'no'])].copy()
df['hit'] = (df['side'].astype(str).str.lower() == df['result']).astype(int)
df['spread'] = (df['ask'] - df['bid']).clip(lower=0).round(4)
df['sport'] = df['sport'].astype(str).str.upper()
df = df[df['side'] == 'yes'].copy()   # YES floors only
print('YES settled rows', len(df), 'tickers', df.ticker.nunique(), 'dates', df.slate_date.nunique())
print(df.groupby(['sport','series']).size().to_string())

# ---------------- lagged box-score role features ----------------
def norm_name(s):
    return ' '.join(str(s).lower().replace('.', '').replace("'", '').split())

# NBA box
nba_box = pd.read_parquet(B19/'nba_box_player_games.parquet')
nba_box['player_n'] = nba_box['player'].map(norm_name)
nba_box['date'] = pd.to_datetime(nba_box['date']).dt.date.astype(str)
nba_box['starter'] = nba_box['starter'].fillna(False).astype(bool)
nba_box['minutes'] = pd.to_numeric(nba_box['minutes'], errors='coerce').fillna(0.0)
# clean team codes
nba_box['team'] = nba_box['team'].astype(str).str.upper()

def prior_nba(player_n, team, date, stat_col):
    g = nba_box[(nba_box['player_n'] == player_n) & (nba_box['date'] < date)]
    if len(g) == 0:
        return dict(n_prior=0, min_mean=np.nan, min_sd=np.nan, min_cv=np.nan,
                    starter_rate=np.nan, dnp_last=0, stat_mean=np.nan, stat_sd=np.nan,
                    prior_over=np.nan, z=np.nan, prior_over_rate=np.nan)
    g = g.sort_values('date').tail(15)
    mins = g['minutes'].values
    stat = pd.to_numeric(g[stat_col], errors='coerce').fillna(0.0).values
    return dict(
        n_prior=int(len(g)),
        min_mean=float(np.mean(mins)),
        min_sd=float(np.std(mins, ddof=1)) if len(mins) > 1 else 0.0,
        min_cv=float(np.std(mins, ddof=1) / max(np.mean(mins), 1e-6)) if len(mins) > 1 else 9.9,
        starter_rate=float(g['starter'].mean()),
        dnp_last=int(bool(g.iloc[-1].get('dnp', False))),
        stat_mean=float(np.mean(stat)),
        stat_sd=float(np.std(stat, ddof=1)) if len(stat) > 1 else 1.0,
        prior_over_rate=float(np.mean(stat > 0)),  # placeholder replaced below with line-specific
    )

nba_rows = []
df_nba = df[df['sport'] == 'NBA'].copy()
df_nba['player_n'] = df_nba['player'].map(norm_name)
df_nba['team_u'] = df_nba['team'].astype(str).str.upper()
stat_map = {'KXNBAPTS':'pts', 'KXNBAREB':'reb', 'KXNBAAST':'ast', 'KXNBA3PT':'tpm'}
for r in df_nba.itertuples(index=False):
    stat_col = stat_map[r.series]
    d = prior_nba(r.player_n, r.team_u, r.slate_date, stat_col)
    line = float(r.line) if pd.notna(r.line) else np.nan
    z = (line - d['stat_mean']) / d['stat_sd'] if d['n_prior'] > 0 and d['stat_sd'] > 1e-6 else np.nan
    g = nba_box[(nba_box['player_n'] == r.player_n) & (nba_box['date'] < r.slate_date)].sort_values('date').tail(15)
    if len(g) > 0:
        st = pd.to_numeric(g[stat_col], errors='coerce').fillna(0.0).values
        d['prior_over_rate'] = float(np.mean(st > line)) if pd.notna(line) else np.nan
    d['z'] = z
    d['stat_col'] = stat_col
    nba_rows.append(d)
nba_feat = pd.DataFrame(nba_rows, index=df_nba.index)
for c in nba_feat.columns:
    df.loc[df_nba.index, c] = nba_feat[c]

# NHL box
nhl_box = pd.read_parquet(B19/'nhl_box_player_games.parquet')
nhl_box['player_n'] = nhl_box['player'].map(norm_name)
nhl_box['date'] = pd.to_datetime(nhl_box['date']).dt.date.astype(str)
nhl_box['minutes'] = pd.to_numeric(nhl_box['minutes'], errors='coerce').fillna(0.0)
nhl_box['pts'] = pd.to_numeric(nhl_box['pts'], errors='coerce').fillna(0.0)
nhl_box['is_g'] = (nhl_box['position'].astype(str).str.upper() == 'G').astype(int)

df_nhl = df[df['sport'] == 'NHL'].copy()
df_nhl['player_n'] = df_nhl['player'].map(norm_name)
nhl_rows = []
for r in df_nhl.itertuples(index=False):
    g = nhl_box[(nhl_box['player_n'] == r.player_n) & (nhl_box['date'] < r.slate_date)].sort_values('date').tail(15)
    line = float(r.line) if pd.notna(r.line) else np.nan
    if len(g) == 0:
        nhl_rows.append(dict(n_prior=0, min_mean=np.nan, min_sd=np.nan, min_cv=np.nan,
                             starter_rate=np.nan, dnp_last=0, stat_mean=np.nan, stat_sd=np.nan,
                             prior_over_rate=np.nan, z=np.nan, is_g=np.nan))
        continue
    mins = g['minutes'].values
    pts = g['pts'].values
    nhl_rows.append(dict(
        n_prior=int(len(g)),
        min_mean=float(np.mean(mins)),
        min_sd=float(np.std(mins, ddof=1)) if len(mins) > 1 else 0.0,
        min_cv=float(np.std(mins, ddof=1) / max(np.mean(mins), 1e-6)) if len(mins) > 1 else 9.9,
        starter_rate=np.nan,
        dnp_last=0,
        stat_mean=float(np.mean(pts)),
        stat_sd=float(np.std(pts, ddof=1)) if len(pts) > 1 else 1.0,
        prior_over_rate=float(np.mean(pts > line)) if pd.notna(line) else np.nan,
        z=float((line - np.mean(pts)) / max(np.std(pts, ddof=1), 1e-6)) if pd.notna(line) and len(pts) > 1 else np.nan,
        is_g=float(g['is_g'].mean()),
    ))
nhl_feat = pd.DataFrame(nhl_rows, index=df_nhl.index)
for c in nhl_feat.columns:
    df.loc[df_nhl.index, c] = nhl_feat[c]

# ---------------- pregame spread magnitude from real Kalshi spread quotes (same quote_time_log) ----------------
con = duckdb.connect()
con.execute("SET memory_limit='320MB'; SET threads=1;")
qs = f"""
WITH raw AS (
  SELECT snapshot_id, snapshot_ts_utc, sport, series, game_key, ticker, line, bid, ask,
         game_date_pt, game_start_utc, minutes_to_tip, yes_sub_title
  FROM read_parquet('{QTL}', union_by_name=true)
  WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0 AND side = 'yes'
    AND series IN ('KXNBASPREAD','KXNFLSPREAD','KXNHLSPREAD')
),
best_snap AS (
  SELECT game_key, snapshot_id, MIN(minutes_to_tip) AS mt
  FROM raw GROUP BY 1,2
  QUALIFY ROW_NUMBER() OVER (PARTITION BY game_key ORDER BY mt ASC, snapshot_id DESC) = 1
),
sel AS (
  SELECT r.game_key, r.sport, r.line, r.bid, r.ask, r.yes_sub_title, r.game_start_utc
  FROM raw r JOIN best_snap b ON r.game_key = b.game_key AND r.snapshot_id = b.snapshot_id
)
SELECT * FROM sel
"""
sp = con.execute(qs).fetchdf()
con.close()
sp['slate_date'] = pd.to_datetime(sp['game_start_utc'], utc=True).dt.tz_convert('America/New_York').dt.date.astype(str)
sp = sp[sp['slate_date'] <= '2026-12-26'].copy()
sp['team'] = sp['yes_sub_title'].astype(str).str.extract(r'^(.+?) wins by')[0]
sp['mid'] = ((pd.to_numeric(sp['bid'], errors='coerce') + pd.to_numeric(sp['ask'], errors='coerce')) / 2).clip(0, 1)
sp['line_f'] = pd.to_numeric(sp['line'], errors='coerce')
game_spread = {}
for gk, g in sp.groupby('game_key'):
    est = []
    for team, tg in g.groupby('team'):
        tg = tg.dropna(subset=['line_f', 'mid']).sort_values('line_f')
        if len(tg) == 0: continue
        ls = tg['line_f'].values; ms = tg['mid'].values
        # find bracket crossing 0.5 as line increases (mid decreases)
        val = None
        for i in range(len(ls) - 1):
            if ms[i] >= 0.5 and ms[i + 1] <= 0.5 and ms[i] != ms[i + 1]:
                val = ls[i] + (ms[i] - 0.5) / (ms[i] - ms[i + 1]) * (ls[i + 1] - ls[i])
                break
        if val is None:
            val = float(ls[np.argmin(np.abs(ms - 0.5))])
        est.append(val)
    if est:
        game_spread[gk] = float(max(est))
print('kalshi spread games', len(game_spread), 'sample', list(game_spread.items())[:5])
df['game_spread_abs'] = df['game_key'].map(game_spread)
print('spread matched', df['game_spread_abs'].notna().mean(), 'by sport:')
print(df.groupby('sport')['game_spread_abs'].apply(lambda s: s.notna().mean()).round(3).to_string())
print('NFL/NHL game_spread sample', {k: v for k, v in list(game_spread.items())[:10]})

# injury flag
df['inj_out'] = df['injury_status'].astype(str).str.lower().str.contains('out|doubt|question|late|expected', regex=True).astype(int)
df.to_parquet(WORK/'f3_yes_panel.parquet', index=False)
print('saved f3_yes_panel rows', len(df), 'cols', len(df.columns))
print('ask bands:', pd.cut(df.ask, [0.7999,0.85,0.90,0.95,0.96]).value_counts().sort_index().to_dict())
print(df.groupby(['sport','series']).agg(n=('hit','size'),
      b85_90=('ask', lambda s: int(((s>0.85)&(s<=0.90)).sum())),
      b90_95=('ask', lambda s: int(((s>0.90)&(s<=0.95)).sum()))).to_string())
