#!/usr/bin/env python3
"""CLA-169 probe: confirm the runner can execute Python and read the per-start parquet (read-only)."""
import sys
import pandas as pd

W = '/workspace/master-betting/research/freebuff_runs/fbq529_work'
for y in (2023, 2024, 2025, 2026):
    pg = pd.read_parquet(f'{W}/sc_agg/pg_{y}.parquet')
    bx = pd.read_parquet(f'{W}/box_starters_{y}.parquet')
    gm = pd.read_parquet(f'{W}/games_{y}.parquet')
    print(y, 'pg', pg.shape, 'velo_fb notnull', int(pg.velo_fb.notna().sum()),
          'mean', round(float(pg.velo_fb.mean()), 3), 'box', bx.shape, 'games', gm.shape, flush=True)
print(pg.head(3).to_string())
print(bx.head(3).to_string())
print(gm.drop(columns=['home_lineup', 'away_lineup', 'line_score'], errors='ignore').head(2).to_string())
kq = pd.read_parquet(f'{W}/kalshi_k_quotes.parquet')
print('kq', kq.shape)
print(kq.head(3).to_string())
print(sys.version)
