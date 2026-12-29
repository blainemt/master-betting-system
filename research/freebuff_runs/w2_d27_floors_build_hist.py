#!/usr/bin/env python3
"""W2-D27: Build compact historical real-vig book panel (fs_parlay_legs) for role/spread checks.
ROI allowed only for price_source in {book_contract, consensus_main}; translated_main_fair is
kept with roi_allowed=0 for outcome/hit-rate replication only."""
import numpy as np, pandas as pd
from pathlib import Path

ROOT = Path('/workspace/master-betting')
WORK = ROOT/'research/freebuff_runs/w2_d27_floors_work'
COLS = ['sport','season','date','gid','player_key','market','side','line','ask','fair','hit','actual',
        'price_source','f_mean','f_sd','f_z','f_prior_over','f_min_mean','f_min_sd','f_pct_min24',
        'f_pct_min20','f_b2b','f_rest_days','f_ewm5_stat','f_ewm5_usage','f_target_share','f_wopr',
        'f_route','f_snap','f_toi','f_pp_toi','f_pp_share','f_shifts','f_backup','f_spread',
        'f_abs_spread','f_implied','f_alt_line','f_n_prior','f_is_qb','f_is_rb','f_is_wr','f_is_te',
        'f_prior_miss','f_line_vs_modal']
df = pd.read_parquet(ROOT/'research/runpod_gpu/payload/fs_parlay_legs.parquet', columns=COLS)
df = df[df['sport'].isin(['NBA','NFL','NHL'])].copy()
df['side'] = df['side'].astype(str).str.upper()
df['slate_date'] = pd.to_datetime(df['date']).dt.date.astype(str)
df = df[df['slate_date'] <= '2026-12-26'].copy()
df['ask'] = pd.to_numeric(df['ask'], errors='coerce')
df['fair'] = pd.to_numeric(df['fair'], errors='coerce')
df['hit'] = pd.to_numeric(df['hit'], errors='coerce')
df['line'] = pd.to_numeric(df['line'], errors='coerce')
df = df[df['hit'].isin([0, 1])].copy()
df['roi_allowed'] = df['price_source'].isin(['book_contract', 'consensus_main']).astype(int)
# real-vig panel: keep 0.80-0.96 band for ROI cells; translated rows: keep all lines/asks<=0.96 for hit-rate replication
rv = df[(df['roi_allowed'] == 1) & (df['side'] == 'YES') & (df['ask'] >= 0.80) & (df['ask'] <= 0.96)].copy()
tr = df[(df['roi_allowed'] == 0) & (df['sport'] == 'NBA') & (df['side'] == 'YES')].copy()
print('historical real-vig YES 0.80-0.96 rows', len(rv))
print(rv.groupby(['sport','price_source','market','f_alt_line']).size().head(25).to_string() if 'f_alt_line' in rv else '')
rv['band'] = pd.cut(rv['ask'], [0.7999,0.85,0.90,0.95,0.96], labels=['80-85','85-90','90-95','95-96']).astype(str)
print('\nreal-vig YES band counts:')
print(rv.groupby(['sport','price_source','market','band']).agg(n=('hit','size'),ask=('ask','mean'),hit=('hit','mean')).round(3).to_string())
print('\ntranslated NBA YES rows for hit-rate replication', len(tr), 'dates', tr.slate_date.nunique())
rv.to_parquet(WORK/'hist_realvig_yes_panel.parquet', index=False)
tr.to_parquet(WORK/'hist_nba_outcome_panel.parquet', index=False)
print('saved hist panels')
