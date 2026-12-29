#!/usr/bin/env python3
"""FBQ-476 quick exploration: PBP coverage, bands, box data."""
import json, glob, os, pickle, time
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
T0 = time.time()

# 1. PBP coverage
for label, pat in [
    ("summary_slim", os.path.join(ROOT, "data/nba_factors/summary_slim/*.json")),
    ("nba_v2_summary", os.path.join(ROOT, "data/raw/nba_v2/summary/*.json")),
]:
    fs = sorted(glob.glob(pat))
    n_sub = 0; n_pl = 0; n_ok = 0; dates = set(); gids = []
    for f in fs[:5]:
        d = json.load(open(f))
        pl = d.get("plays") or []
        n_pl += len(pl)
        n_sub += sum(1 for p in pl if "sub" in str(p.get("t", p.get("type", {}).get("text", ""))).lower())
    print(label, "files", len(fs), "first5 plays", n_pl, "subs", n_sub)

# 2. Player features seasons / box coverage
pf = pickle.load(open(os.path.join(ROOT, "data/nba_factors/player_features.pkl"), "rb"))
print("pf seasons", pf["season"].value_counts().to_dict(), "cols", pf.shape)

# 3. historical consensus_main band counts
d = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/fs_parlay_legs.parquet"),
                    columns=["sport", "season", "date", "gid", "market", "side", "line", "ask", "fair", "hit", "price_source"])
n = d[(d.sport == "NBA") & (d.price_source == "consensus_main")].copy()
n["date"] = n["date"].astype(str).str[:10]
n = n[~n["date"].str.slice(5, 10).isin({"11-28", "11-29"})]
for col in ["ask", "fair"]:
    v = n[col]
    print("hist consensus", col, "75_92", int(((v >= 0.75) & (v <= 0.92)).sum()),
          "35_65", int(((v >= 0.35) & (v <= 0.65)).sum()), "n", len(n))
print("hist consensus YES 75_92 ask", int((((n["side"].str.upper() == "YES") & (n["ask"] >= 0.75) & (n["ask"] <= 0.92))).sum()))
print("hist seasons", n.groupby("season").size().to_dict())
print("elapsed", round(time.time() - T0, 1))
