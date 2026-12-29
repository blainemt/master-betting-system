#!/usr/bin/env python3
"""DISC-008 probe: real-vig historical NBA alt-line ask join feasibility."""
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
HERE = ROOT / 'research/freebuff_runs/disc008_work'
DB = ROOT / 'data/odds_hist.db'

def dec(american):
    a = np.asarray(american, dtype=float)
    return np.where(a > 0, 1.0 + a / 100.0, 1.0 - 100.0 / np.where(a == 0, np.nan, a))

con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
ev = pd.read_sql_query("SELECT event_id, commence_time FROM events WHERE sport='basketball_nba'", con)
pl = pd.read_sql_query(
    "SELECT event_id, snapshot_ts, book, market, player, line, over_price, under_price "
    "FROM prop_lines WHERE sport='basketball_nba'", con)
con.close()
pl = pl.merge(ev, on='event_id', how='inner')
ct = pd.to_datetime(pl['commence_time'], utc=True, errors='coerce')
pl['slate_date'] = ct.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
pl['snap'] = pd.to_datetime(pl['snapshot_ts'], utc=True, errors='coerce')
# closing snapshot per event (latest strictly before tip is ideal; use latest overall)
last_snap = pl.groupby('event_id')['snap'].transform('max')
pl = pl[pl['snap'] >= last_snap - pd.Timedelta(minutes=10)].copy()
pl['pk'] = pl['player'].astype(str).str.lower().str.strip()
pl['mkt'] = pl['market'].map({'player_points':'pts','player_rebounds':'reb',
                              'player_assists':'ast','player_threes':'tpm'})
pl['over_dec'] = dec(pl['over_price'])
pl['under_dec'] = dec(pl['under_price'])
agg = (pl.groupby(['slate_date','pk','mkt','line'], as_index=False)
         .agg(over_dec=('over_dec','median'), under_dec=('under_dec','median'),
              n_books=('book','nunique'), n_rows=('book','size')))
agg.to_parquet(HERE / 'odds_hist_nba_closing.parquet', index=False)
print('odds_hist agg', len(agg), 'dates', agg.slate_date.nunique(),
      'range', agg.slate_date.min(), agg.slate_date.max())

d = pd.read_parquet(ROOT / 'research/freebuff_runs/fs_parlay_legs.parquet',
                    columns=['sport','season','date','player_key','market','side','line','alt_dist',
                             'ask','fair','hit','price_source','f_prior_miss','f_pct_min24'])
x = d[(d.sport=='NBA') & (d.season.isin(['2024-25','2025-26'])) &
      (d.price_source=='translated_main_fair')].copy()
x = x[x.alt_dist > 0]
m = x.merge(agg, left_on=['date','player_key','market','line'],
            right_on=['slate_date','pk','mkt','line'], how='left')
m['real_ask'] = np.where(m.side=='YES', m.over_dec, m.under_dec)
print('alt rows', len(x), 'matched', int(m['real_ask'].notna().sum()),
      'rate', round(float(m['real_ask'].notna().mean()), 4))
print(m[m['real_ask'].notna()][['ask','real_ask']].describe().to_string())
print('sample unmatched:')
print(m[m['real_ask'].isna()][['date','player_key','market','line','alt_dist','ask']].head(5).to_string())
