#!/usr/bin/env python3
"""Extract compact NFL-only inputs for GB200-028 D_correlation (read-only)."""
import json, os, time
from pathlib import Path
import pyarrow.parquet as pq
import pyarrow as pa
import pandas as pd

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/gb200_028_work'
TMP = WORK / 'tmp'
TMP.mkdir(parents=True, exist_ok=True)

t0 = time.time()
# 1) fs_parlay_legs NFL
cols = ['sport','season','date','gid','player_key','market','side','line','alt_dist',
        'ask','fair','hit','f_is_qb','f_is_rb','f_is_wr','f_is_te','f_snap','f_route',
        'f_target_share','f_wopr','f_ewm5_usage','f_ewm5_stat','f_rest','f_abs_spread',
        'f_total','f_wind','f_temp']
t = pq.read_table(ROOT/'research/gb200_zero_miss/inputs/fs_parlay_legs.parquet',
                  columns=cols, filters=[('sport','=','NFL')])
t.to_pandas().to_parquet(TMP/'nfl_hist.parquet', index=False)
print('hist', t.num_rows, round(time.time()-t0,1), flush=True)

# 2) kalshi_legs_85_95 NFL
k = pd.read_csv(ROOT/'research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz')
k = k[k.sport == 'NFL'].copy()
k.to_parquet(TMP/'nfl_kalshi.parquet', index=False)
print('kalshi', len(k), round(time.time()-t0,1), flush=True)

# 3) real_distinct_legs NFL
d = pq.read_table(ROOT/'research/gb200_zero_miss/inputs/real_distinct_legs.parquet',
                  filters=[('sport','=','nfl')]).to_pandas()
d.to_parquet(TMP/'nfl_real.parquet', index=False)
print('real', len(d), round(time.time()-t0,1), flush=True)
