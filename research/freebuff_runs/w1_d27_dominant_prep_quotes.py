#!/usr/bin/env python3
"""W1-D27: build unified real-Kalshi pregame game-market leg table + NFL availability."""
import os, json, glob, re
from collections import Counter
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

ROOT = '/workspace/master-betting/'
WORK = ROOT + 'research/freebuff_runs/w1_d27_dominant_work/'
MRW = ROOT + 'research/freebuff_runs/matchup_rating_work/'
ET = ZoneInfo('America/New_York')
pd.set_option('display.width', 240)

NFL_NAME_TO_KALSHI = {
 'Arizona Cardinals':'ARI','Atlanta Falcons':'ATL','Baltimore Ravens':'BAL','Buffalo Bills':'BUF',
 'Carolina Panthers':'CAR','Chicago Bears':'CHI','Cincinnati Bengals':'CIN','Cleveland Browns':'CLE',
 'Dallas Cowboys':'DAL','Denver Broncos':'DEN','Detroit Lions':'DET','Green Bay Packers':'GB',
 'Houston Texans':'HOU','Indianapolis Colts':'IND','Jacksonville Jaguars':'JAC','Kansas City Chiefs':'KC',
 'Las Vegas Raiders':'LV','Los Angeles Chargers':'LAC','Los Angeles Rams':'LAR','Miami Dolphins':'MIA',
 'Minnesota Vikings':'MIN','New England Patriots':'NE','New Orleans Saints':'NO','New York Giants':'NYG',
 'New York Jets':'NYJ','Philadelphia Eagles':'PHI','Pittsburgh Steelers':'PIT','San Francisco 49ers':'SF',
 'Seattle Seahawks':'SEA','Tampa Bay Buccaneers':'TB','Tennessee Titans':'TEN','Washington Commanders':'WAS'}

def build_nfl_availability():
    rows = []
    for f in sorted(glob.glob(ROOT + 'research/availability/snapshots/*/nfl_inj_*.json')):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        ts = o.get('timestamp')
        for t in o.get('injuries', []):
            code = NFL_NAME_TO_KALSHI.get(t.get('displayName'))
            if not code:
                continue
            injs = t.get('injuries', []) or []
            n_out = 0; n_q = 0
            for p in injs:
                st = str(p.get('status') or '')
                if any(k in st for k in ['Out', 'Injured Reserve', 'Doubtful', 'Suspended', 'PUP']):
                    n_out += 1
                elif 'Questionable' in st:
                    n_q += 1
            rows.append(dict(snapshot_ts_utc=ts, team=code, n_injured=len(injs), n_out=n_out, n_q=n_q,
                             n_avail=sum(1 for p in injs if str(p.get('status') or '') == 'Active')))
    df = pd.DataFrame(rows)
    if len(df):
        df['snapshot_ts_utc'] = pd.to_datetime(df['snapshot_ts_utc'], utc=True)
        df['snapshot_et_date'] = df['snapshot_ts_utc'].dt.tz_convert(ET).dt.date.astype(str)
        df = df.sort_values(['snapshot_ts_utc','team']).drop_duplicates(['snapshot_ts_utc','team'], keep='last')
    df.to_parquet(WORK + 'w1_d27_dominant_nfl_availability.parquet', index=False)
    print('NFL availability rows', len(df), 'dates', df['snapshot_et_date'].min() if len(df) else None,
          df['snapshot_et_date'].max() if len(df) else None)

def main():
    build_nfl_availability()
    cg = pd.read_parquet(MRW + 'consensus_games.parquet')
    cg = cg[cg['et_date'] <= '2026-12-26'].copy()
    cg = cg.sort_values('n_books', ascending=False)
    cg_key = {}
    for r in cg.itertuples():
        if pd.isna(r.home_code) or pd.isna(r.away_code):
            continue
        k = (r.sport, r.et_date, frozenset([r.home_code, r.away_code]))
        if k not in cg_key:
            cg_key[k] = r

    base_cols = ['sport','et_date','game_key','ticker','market','side','ask','bid','leg_team','opp_leg_team',
                 'handicap','line','hit','fav_team','dog_team','fav_spread_abs','home_code','away_code',
                 'commence_time','snapshot_ts_utc','minutes_to_tip','close_home_spread','open_home_spread',
                 'spread_move','close_total','open_total','total_move','close_p_home','open_p_home','p_move_home',
                 'canon_outcome','source']

    # ---- panel Dec 3-26 (real Kalshi quote_time_log) ----
    pl = pd.read_parquet(MRW + 'panel_legs.parquet')
    pl = pl[pl['market'].isin(['GAME','SPREAD'])].copy()
    pl['source'] = 'panel_dec_quote_time_log'
    # derive canon_outcome (panel already has it) and home/away codes
    # panel_legs home_team/away_team from consensus; fall back to game_team_a/b
    pl['home_code'] = pl['home_team']
    pl['away_code'] = pl['away_team']
    pl['commence_time'] = pd.Series([None] * len(pl), dtype='object')
    for i, r in pl.iterrows():
        k = (r['sport'], r['et_date'], frozenset([r['game_team_a'], r['game_team_b']]))
        c = cg_key.get(k)
        if c is None and pd.notna(r['home_code']) and pd.notna(r['away_code']):
            k = (r['sport'], r['et_date'], frozenset([r['home_code'], r['away_code']]))
            c = cg_key.get(k)
        if c is not None:
            if pd.isna(r['home_code']) or pd.isna(r['away_code']):
                pl.at[i, 'home_code'] = c.home_code; pl.at[i, 'away_code'] = c.away_code
            pl.at[i, 'commence_time'] = str(c.commence_time)
            for col in ['close_home_spread','open_home_spread','spread_move','close_total','open_total',
                        'total_move','close_p_home','open_p_home','p_move_home']:
                if pd.isna(pl.at[i, col]): pl.at[i, col] = getattr(c, col)
    # panel_legs has snapshot_dt; create snapshot_ts_utc
    if 'snapshot_dt' in pl.columns:
        pl['snapshot_ts_utc'] = pl['snapshot_dt'].astype(str)
    elif 'snapshot_ts_utc' not in pl.columns:
        pl['snapshot_ts_utc'] = np.nan
    for c in base_cols:
        if c not in pl.columns: pl[c] = np.nan
    p_out = pl[base_cols].copy()

    # ---- historical candlestick cache pre-Dec ----
    hq = pd.read_parquet(WORK + 'w1_d27_dominant_hist_quotes.parquet')
    for c in base_cols:
        if c not in hq.columns: hq[c] = np.nan
    h_out = hq[base_cols].copy()

    df = pd.concat([p_out, h_out], ignore_index=True, sort=False)
    df = df[df['hit'].notna() & df['ask'].notna()].copy()
    df['et_date'] = df['et_date'].astype(str)
    df['ask'] = pd.to_numeric(df['ask'], errors='coerce')
    df['bid'] = pd.to_numeric(df['bid'], errors='coerce')
    df['hit'] = pd.to_numeric(df['hit'], errors='coerce')
    df['handicap'] = pd.to_numeric(df['handicap'], errors='coerce')
    df['fav_spread_abs'] = pd.to_numeric(df['fav_spread_abs'], errors='coerce')
    df = df[(df['ask'] > 0) & (df['ask'] < 1)].copy()
    # ensure fav/dog present; fill from close_home_spread if missing
    miss_fav = df['fav_team'].isna()
    if miss_fav.any():
        hs = pd.to_numeric(df.loc[miss_fav, 'close_home_spread'], errors='coerce')
        df.loc[miss_fav, 'fav_team'] = np.where(hs < 0, df.loc[miss_fav, 'home_code'], df.loc[miss_fav, 'away_code'])
        df.loc[miss_fav, 'dog_team'] = np.where(hs < 0, df.loc[miss_fav, 'away_code'], df.loc[miss_fav, 'home_code'])
        df.loc[miss_fav, 'fav_spread_abs'] = hs.abs()
    # canonical dedupe
    df['canon_outcome'] = np.where(df['market'] == 'GAME', df['leg_team'].astype(str),
                                   df['leg_team'].astype(str) + ':' + df['handicap'].astype(str))
    df = df.sort_values(['source','ask'])
    # prefer panel (panel_dec) over hist if duplicates
    df['src_pri'] = np.where(df['source'].astype(str).str.startswith('panel'), 0, 1)
    df = df.sort_values(['src_pri','ask'])
    n0 = len(df)
    df = df.drop_duplicates(['game_key','market','canon_outcome'], keep='first').copy()
    print('unified legs after dedupe', n0, '->', len(df))
    # arm flags
    df['is_fav_ml'] = (df['market'] == 'GAME') & (df['leg_team'] == df['fav_team'])
    df['is_fav_spread_minus'] = (df['market'] == 'SPREAD') & (df['leg_team'] == df['fav_team']) & (df['handicap'].isin([-1.5, -2.5]))
    df['is_fav_spread_plus'] = (df['market'] == 'SPREAD') & (df['leg_team'] == df['fav_team']) & (df['handicap'] == 1.5)
    df['is_fav_alt'] = df['is_fav_spread_minus'] | df['is_fav_spread_plus']
    df['is_dog_spread'] = (df['market'] == 'SPREAD') & (df['leg_team'] == df['dog_team'])
    cushion_thr = np.where(df['sport'].isin(['NBA','NFL']), 10.5, 2.5)
    df['is_dog_cushion_broad'] = df['is_dog_spread'] & (df['handicap'] >= cushion_thr)
    exact_thr = np.where(df['sport'].isin(['NBA','NFL']), 12.5, 2.5)
    df['is_dog_cushion_exact'] = df['is_dog_spread'] & (np.abs(df['handicap'] - exact_thr) < 1e-6)
    df['band'] = pd.cut(df['ask'], [0, 0.80, 0.85, 0.90, 0.95, 1.0],
                        labels=['lt80','80_85','85_90','90_95','95_plus'], right=False).astype(str)
    df['split'] = np.where(df['et_date'] <= '2026-12-12', 'train', 'test')
    print('unified rows', len(df), 'dates', df['et_date'].min(), df['et_date'].max(), 'ndates', df['et_date'].nunique())
    print(df.groupby(['sport','market','source']).size().to_string())
    for bn in ['85_90','90_95']:
        x = df[df['band'] == bn]
        print('=== BAND', bn, 'n', len(x), 'dates', x['et_date'].nunique(), 'games', x['game_key'].nunique())
        for arm in ['is_fav_ml','is_fav_alt','is_fav_spread_minus','is_fav_spread_plus','is_dog_cushion_broad','is_dog_spread']:
            y = x[x[arm]]
            if len(y):
                print(' ', arm, y.groupby('sport').agg(n=('hit','size'),games=('game_key','nunique'),
                                                       dates=('et_date','nunique'),hit=('hit','mean'),ask=('ask','mean')).round(3).to_dict('index'))
    df.to_parquet(WORK + 'w1_d27_dominant_unified_legs.parquet', index=False)
    print('saved unified', df.shape)

if __name__ == '__main__':
    main()
