#!/usr/bin/env python3
"""CLA-960 probe: Odds API game_snapshots layout for Dec 2026 NBA and the tracker's NBA game-line tickers."""
import glob
import json
import collections

import pandas as pd

B = "/workspace/master-betting/data/odds_api_historical/game_snapshots"
for sp in ("nba", "nhl", "nfl", "ncaab", "ncaaf"):
    fs = sorted(glob.glob(B + "/sport=%s/snap_202612*.parquet" % sp))
    print(sp, "dec files", len(fs), fs[0].split("/")[-1] if fs else None, fs[-1].split("/")[-1] if fs else None)
fs = sorted(glob.glob(B + "/sport=nba/snap_2026121[6-9]*.parquet"))
df = pd.read_parquet(fs[3])
print(list(df.columns), len(df))
print(df["market"].value_counts().to_dict())
print(df["bookmaker"].value_counts().to_dict())
with pd.option_context("display.width", 260, "display.max_columns", 40):
    print(df.head(4).to_string())
    print(df[["event_id", "commence_time", "home_team", "away_team"]].drop_duplicates().to_string())
print("snap", df["snapshot_ts"].iloc[0])

mk = collections.Counter()
ex = {}
with open("/workspace/master-betting/research/claude_architect/reports/CLA-951_scripts/p951.jsonl") as f:
    for ln in f:
        r = json.loads(ln)
        if r["s"] in ("nba", "nhl", "nfl") and r["cls"] not in ("yes_floor", "no_ceiling"):
            k = (r["s"], r["mk"], r["cls"], r["side"], r["d"] >= "2026-12-15")
            mk[k] += 1
            ex.setdefault(k[:4], []).append(r["tk"])
for k, v in sorted(mk.items()):
    print(k, v, ex[k[:4]][:3])
