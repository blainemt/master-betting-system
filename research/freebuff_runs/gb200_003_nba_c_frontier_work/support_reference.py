#!/usr/bin/env python3
"""Compact reference tables for GB200-003 report (NBA only, no holdout selection)."""
import json, math
from pathlib import Path
import pandas as pd
import numpy as np

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_003_nba_c_frontier_work")

legs = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
rd = legs[(legs.sport == "nba") & (legs.is_holdout == 0) & (legs.live != True)].copy()
hold = legs[(legs.sport == "nba") & (legs.is_holdout == 1) & (legs.live != True)].copy()
kal = pd.read_csv(BASE / "inputs/kalshi_legs_85_95.csv.gz")
kd = kal[kal.sport == "NBA"].copy()

edges = [0.80, 0.82, 0.85, 0.88, 0.90, 0.92, 0.94, 0.96, 0.98, 1.001]


def band_table(d, pc, hc, label):
    d = d.copy()
    d["band"] = pd.cut(d[pc], edges, right=False)
    rows = []
    for b, g in d.groupby("band", observed=True):
        if len(g) == 0:
            continue
        rows.append({"source": label, "band": str(b), "n": int(len(g)),
                     "hit": round(float(g[hc].mean()), 4),
                     "price": round(float(g[pc].mean()), 4),
                     "edge": round(float(g[hc].mean() - g[pc].mean()), 4),
                     "games": int(g["game_key"].nunique()) if "game_key" in g else int(g["game"].nunique())})
    return rows


rows = []
rows += band_table(rd, "price", "hit", "real_pregame_discovery")
rows += band_table(kd, "ask", "outcome_hit", "kalshi_85_95_universe")
rows += band_table(hold, "price", "hit", "real_pregame_holdout")
pd.DataFrame(rows).to_csv(WORK / "band_baseline.csv", index=False)

# historical fs_parlay_legs NBA reference (no ROI/edge claim from synthetic fair)
fs = pd.read_parquet(BASE / "inputs/fs_parlay_legs.parquet",
                     columns=["sport", "season", "date", "ask", "fair", "hit", "price_source"])
f = fs[fs.sport == "NBA"]
ref = {"nba_rows": int(len(f)), "seasons": f.season.value_counts().to_dict(),
       "date_min": str(f.date.min()), "date_max": str(f.date.max()),
       "price_source": f.price_source.value_counts().to_dict()}
for src in ["consensus_main", "translated_main_fair"]:
    s = f[f.price_source == src]
    ref[src] = {
        "n": int(len(s)),
        "ask_ge_085": int((s.ask >= 0.85).sum()),
        "ask_ge_090": int((s.ask >= 0.90).sum()),
        "ask_ge_095": int((s.ask >= 0.95).sum()),
        "ask_max": round(float(s.ask.max()), 4),
        "hit": round(float(s.hit.mean()), 4),
        "ask_mean": round(float(s.ask.mean()), 4),
    }
with open(WORK / "hist_reference.json", "w") as fh:
    json.dump(ref, fh, indent=1)
print("band rows", len(rows))
print(json.dumps(ref, indent=1))
