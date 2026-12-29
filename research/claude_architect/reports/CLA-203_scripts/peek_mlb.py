#!/usr/bin/env python3
"""CLA-203: print column names and a few rows of the MLB starter and game parquet files (read-only)."""
import json

import pandas as pd

B = "/workspace/master-betting/research/freebuff_runs/fbq529_work/"
R = "/workspace/master-betting/research/claude_architect/reports/"
for f in ("box_starters_2025.parquet", "games_2025.parquet"):
    d = pd.read_parquet(B + f)
    print(f, d.shape)
    print(list(d.columns))
    print(d.head(3).to_dict("records"))
for f in ("CLA-086_scripts/mlb_wf_legs.jsonl", "CLA-086_scripts/mlb_wx_clean.jsonl"):
    with open(R + f) as fh:
        for i, l in enumerate(fh):
            if i < 2:
                print(f, l.strip()[:600])
            else:
                break
