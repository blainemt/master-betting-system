#!/usr/bin/env python3
"""FBQ-840 feature build for candidate variables (NBA/NHL player props + market microstructure).
Read-only shared inputs; writes only inside research/freebuff_runs/fbq840_work/.
"""
import duckdb
import numpy as np
import pandas as pd
from pathlib import Path

ROOT = Path('/workspace/master-betting')
RUNS = ROOT / 'research/freebuff_runs'
WORK = RUNS / 'fbq840_work'
B19 = ROOT / 'research/runpod_gpu/batch19_build/data'

d = pd.read_parquet(WORK / 'f3_panel.parquet')

# ---- market microstructure: open vs late pregame ask from snapshot parquet ----
ol = pd.read_parquet(WORK / 'snap_open_late.parquet')
ol['side'] = ol['side'].astype(str).str.lower()
d = d.merge(ol[['ticker', 'side', 'ask_open', 'ask_late', 'n_snap', 'max_mtt']],
            on=['ticker', 'side'], how='left')
d['ask_drift'] = d['ask_late'] - d['ask_open']
d['logit_ask'] = np.log(d['ask'] / (1 - d['ask']))

# ---- NBA box player games: rest days, trailing minutes, proj_minus_trailing ----
con = duckdb.connect()
con.execute("SET memory_limit='250MB'; SET threads=1;")
nb = con.execute(f"SELECT date, team, pid, player, dnp, starter, minutes, pts, ast, reb, tpm, team_pts, opp_pts, margin, game_id FROM read_parquet('{B19 / 'nba_box_player_games.parquet'}')").fetchdf()
nb['player_n'] = (nb['player'].astype(str).str.lower().str.replace(r"[.'']", '', regex=True)
                  .str.replace(r'\s+', ' ', regex=True).str.strip())
nb['date'] = pd.to_datetime(nb['date']).dt.date
nb['minutes'] = pd.to_numeric(nb['minutes'], errors='coerce')
gp = nb[~nb['dnp'].fillna(False)].copy()
gp = gp[gp['minutes'].notna() & (gp['minutes'] > 0)].sort_values(['player_n', 'date'])

def player_feats(name, slate):
    g = gp[gp['player_n'] == name]
    g = g[g['date'] < slate]
    if g.empty:
        return pd.Series({'player_rest_days': np.nan, 'player_min_5': np.nan, 'player_min_std5': np.nan})
    last = g['date'].iloc[-1]
    rest = (slate - last).days
    last5 = g.tail(5)['minutes'].values.astype(float)
    return pd.Series({'player_rest_days': float(rest), 'player_min_5': float(last5.mean()),
                      'player_min_std5': float(last5.std(ddof=1)) if len(last5) > 1 else np.nan})

# map unique player/date pairs
pairs = d.loc[d['sport'] == 'NBA', ['player_n', 'slate_date']].drop_duplicates()
pairs['slate_date_d'] = pd.to_datetime(pairs['slate_date']).dt.date
cache = {}
vals = []
for pn, sd in zip(pairs['player_n'], pairs['slate_date_d']):
    key = (pn, sd)
    if key not in cache:
        cache[key] = player_feats(pn, sd)
    vals.append(cache[key])
pf = pd.DataFrame(vals).reset_index(drop=True)
pairs = pd.concat([pairs.reset_index(drop=True), pf], axis=1)
d = d.merge(pairs[['player_n', 'slate_date', 'player_rest_days', 'player_min_5', 'player_min_std5']],
            on=['player_n', 'slate_date'], how='left')
d['proj_minutes'] = pd.to_numeric(d['proj_minutes'], errors='coerce')
d['player_min_trend'] = d['proj_minutes'] - d['player_min_5']
d['player_b2b'] = (d['player_rest_days'] <= 1).astype(float)
d.loc[d['player_rest_days'].isna(), 'player_b2b'] = np.nan

# ---- team blowout risk: trailing 5 game mean |margin| from box team-games ----
tg = nb.groupby(['team', 'date'])['margin'].first().reset_index()
tg['abs_margin'] = tg['margin'].abs()
tg = tg.sort_values(['team', 'date'])
def team_feats(team, slate):
    g = tg[(tg['team'] == team) & (tg['date'] < slate)]
    if g.empty:
        return np.nan, np.nan
    last = g['date'].iloc[-1]
    rest = (slate - last).days
    a5 = g.tail(5)['abs_margin'].mean()
    return float(rest), float(a5)

tpairs = d.loc[d['sport'] == 'NBA', ['team', 'slate_date']].dropna().drop_duplicates()
tpairs['sd'] = pd.to_datetime(tpairs['slate_date']).dt.date
tcache = {}
tvals = []
for tm, sd in zip(tpairs['team'], tpairs['sd']):
    key = (tm, sd)
    if key not in tcache:
        tcache[key] = team_feats(tm, sd)
    tvals.append(tcache[key])
tf = pd.DataFrame(tvals, columns=['team_rest_days', 'team_abs_margin_5'])
tpairs = pd.concat([tpairs.reset_index(drop=True), tf], axis=1)
d = d.merge(tpairs[['team', 'slate_date', 'team_rest_days', 'team_abs_margin_5']],
            on=['team', 'slate_date'], how='left')

# ---- NHL team rest days from nhl_games ----
ng = con.execute(f"SELECT date, start_utc, away, home FROM read_parquet('{B19 / 'nhl_games.parquet'}') WHERE date >= '2026-10-01'").fetchdf()
ng['date'] = pd.to_datetime(ng['date']).dt.date
rows = []
for _, r in ng.iterrows():
    rows.append((r['home'], r['date']))
    rows.append((r['away'], r['date']))
ngl = pd.DataFrame(rows, columns=['team', 'date']).drop_duplicates().sort_values(['team', 'date'])
# NHL team score margin from nhl box player games (team_score, opp_score)
nh = con.execute(f"SELECT date, team, team_score, opp_score FROM read_parquet('{B19 / 'nhl_box_player_games.parquet'}')").fetchdf()
nh['date'] = pd.to_datetime(nh['date']).dt.date
nh = nh.drop_duplicates(['team', 'date', 'team_score', 'opp_score'])
nh['abs_margin'] = (nh['team_score'] - nh['opp_score']).abs()
nh = nh.sort_values(['team', 'date'])
def nhl_team_feats(team, slate):
    g = ngl[(ngl['team'] == team) & (ngl['date'] < slate)]
    rest = (slate - g['date'].iloc[-1]).days if not g.empty else np.nan
    h = nh[(nh['team'] == team) & (nh['date'] < slate)]
    a5 = h.tail(5)['abs_margin'].mean() if not h.empty else np.nan
    return pd.Series({'nhl_team_rest_days': rest, 'nhl_team_abs_margin_5': a5})
npairs = d.loc[d['sport'] == 'NHL', ['team', 'slate_date']].dropna().drop_duplicates()
npairs['sd'] = pd.to_datetime(npairs['slate_date']).dt.date
ncache = {}
nv = []
for tm, sd in zip(npairs['team'], npairs['sd']):
    key = (tm, sd)
    if key not in ncache:
        ncache[key] = nhl_team_feats(tm, sd)
    nv.append(ncache[key])
nf = pd.DataFrame(nv).reset_index(drop=True)
npairs = pd.concat([npairs.reset_index(drop=True), nf], axis=1)
d = d.merge(npairs[['team', 'slate_date', 'nhl_team_rest_days', 'nhl_team_abs_margin_5']],
            on=['team', 'slate_date'], how='left')

d.to_parquet(WORK / 'panel_features.parquet', index=False)
print('panel with features', d.shape)
for c in ['ask_drift', 'player_rest_days', 'player_b2b', 'player_min_5', 'player_min_trend',
          'player_min_std5', 'team_rest_days', 'team_abs_margin_5', 'nhl_team_rest_days',
          'nhl_team_abs_margin_5']:
    x = pd.to_numeric(d[c], errors='coerce')
    print(f'{c:24s} nonnull={int(x.notna().sum()):6d} mean={x.mean():.3f} med={x.median():.3f} '
          f'p10={x.quantile(.1):.3f} p90={x.quantile(.9):.3f}')
print('ask_drift vs ask_late-ask mismatch', (d['ask_late'] - d['ask']).abs().max(),
      'open-late matched', d['ask_open'].notna().sum())
# band coverage for features
b = d[(d.spread <= 0.05) & (d.ask > 0.85) & (d.ask <= 0.99)]
print('85-99 band feature coverage:')
for c in ['ask_drift', 'player_rest_days', 'player_min_trend', 'team_abs_margin_5', 'nhl_team_rest_days']:
    print(' ', c, int(pd.to_numeric(b[c], errors='coerce').notna().sum()), '/', len(b))
