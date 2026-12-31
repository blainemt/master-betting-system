#!/usr/bin/env python3
"""Prepare compact read-only input bundle for FBQ-AC1230-4 Agent37 study."""
from pathlib import Path
import pandas as pd

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs/fbq_ac1230_4_work/input'
OUT.mkdir(parents=True, exist_ok=True)

dec = pd.read_parquet(ROOT / 'research/freebuff_runs/fbq_ac1230_3_work/dec_legs.parquet')
dec.to_parquet(OUT / 'dec_legs.parquet', index=False)

f3 = pd.read_parquet(ROOT / 'research/freebuff_runs/fbq945_work/f3_dec2026_legs.parquet')
f3.to_parquet(OUT / 'f3_dec2026_legs.parquet', index=False)

inj = pd.read_parquet(ROOT / 'research/freebuff_runs/fbq_ac1228_2_work/inputs/injuries_et.parquet')
inj['game_date'] = inj['game_date'].astype(str).str[:10]
inj = inj[(inj['game_date'] >= '2026-11-01') & (inj['game_date'] <= '2026-12-31')]
inj.to_parquet(OUT / 'injuries_dec.parquet', index=False)

box = pd.read_parquet(ROOT / 'research/creative/work/nba_box.parquet')
box['game_date'] = box['game_date'].astype(str).str[:10]
box = box[(box['game_date'] >= '2026-10-01') & (box['game_date'] <= '2026-12-31')]
box.to_parquet(OUT / 'nba_box_dec.parquet', index=False)

gd = pd.read_parquet(ROOT / 'research/freebuff_runs/fbq_ac1230_3_work/game_drivers.parquet')
gd['game_date'] = gd['game_date'].astype(str).str[:10]
gd = gd[(gd['game_date'] >= '2026-10-01') & (gd['game_date'] <= '2026-12-31')]
gd.to_parquet(OUT / 'game_drivers_dec.parquet', index=False)

for fn in ['series_rules.json', 'series_rules_secondary.json']:
    src = ROOT / 'research/freebuff_runs/fbq_ac1230_4_work' / fn
    (OUT / fn).write_bytes(src.read_bytes())

import os
for p in sorted(OUT.iterdir()):
    print(p.name, round(p.stat().st_size / 1e6, 3), 'MB')
