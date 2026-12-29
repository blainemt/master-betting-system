#!/usr/bin/env python3
"""CLA-039 q02: NBA/NHL structure probe (play text formats, box-score layout, date ranges). Read-only."""
import collections
import glob
import gzip
import json
import os

import pyarrow.parquet as pq

ROOT = "/workspace/master-betting/"

fs = sorted(glob.glob(ROOT + "data/nba_factors/summary_slim/*.json"))
dates = []
types = collections.Counter()
subs = []
ej = []
for i, p in enumerate(fs[::25]):
    o = json.load(open(p))
    dates.append(o.get("date"))
    for pl in o["plays"]:
        types[pl.get("t")] += 1
        if pl.get("t") == "Substitution" and len(subs) < 4:
            subs.append(pl)
        if "eject" in str(pl.get("x", "")).lower() and len(ej) < 3:
            ej.append(pl)
print("slim n", len(fs), "date range", min(dates), max(dates))
print(types.most_common(60))
print(subs)
print(ej)
alld = sorted(json.load(open(p)).get("date") for p in fs[::5])
print("slim dates 5pct..95pct", alld[len(alld) // 20], alld[-len(alld) // 20])

fs2 = sorted(glob.glob(ROOT + "data/raw/nba_v2/summary/*.json"))
o = json.load(open(fs2[len(fs2) // 2]))
print("\nv2 keys", list(o.keys()))
bp = o["boxscore"]["players"][0]
st = bp["statistics"][0]
print("stat keys", list(st.keys()), st.get("names") or st.get("labels"))
print("athlete0", json.dumps(st["athletes"][0])[:900])
print("athlete-1", json.dumps(st["athletes"][-1])[:600])
print("plays n", len(o.get("plays", [])), json.dumps(o["plays"][40])[:900])
sp = [pl for pl in o["plays"] if "enters the game" in pl.get("text", "")][:2]
print("sub", json.dumps(sp)[:1200])
print("header", json.dumps(o.get("header", {}).get("competitions", [{}])[0].get("date")), o.get("header", {}).get("season"))
print("inj block", json.dumps(o.get("injuries", [{}])[0].get("injuries", [{}])[:1])[:700])
d2 = sorted(json.load(open(p)).get("header", {}).get("competitions", [{}])[0].get("date", "") for p in fs2[::10])
print("v2 date range", d2[0], d2[-1])

# NBA injuries snapshot sample
ij = sorted(glob.glob(ROOT + "data/raw/nba_v2/injuries/*.json"))
o = json.load(open(ij[len(ij) // 2]))
e = o["injuries"][0]["injuries"][0]
print("\ninj snap", ij[0][-22:], ij[-1][-22:], json.dumps(e)[:1500])
st = collections.Counter()
for t in o["injuries"]:
    for e in t["injuries"]:
        st[(e.get("status"), (e.get("details") or {}).get("fantasyStatus", {}).get("abbreviation") if isinstance((e.get("details") or {}).get("fantasyStatus"), dict) else str((e.get("details") or {}).get("fantasyStatus")))] += 1
print(st)

for p in ["research/freebuff_runs/ext007_work/nba_outcomes.parquet",
          "research/matchup_features/phase5_player_perf/cache/f23_player_game.parquet",
          "research/freebuff_runs/fbq758_work/feat_box_pid_game.parquet",
          "research/matchup_features/cos065_tail_hazard/nba_tail_hazard.parquet"]:
    try:
        f = pq.ParquetFile(ROOT + p)
        print("\n==", p, f.metadata.num_rows)
        print([(n, str(t)) for n, t in zip(f.schema_arrow.names, f.schema_arrow.types)][:45])
    except Exception as ex:
        print(p, ex)

import pandas as pd
t = pd.read_csv(ROOT + "research/matchup_features/scratch_nhl_toi.csv.gz")
print("\nnhl toi rows", len(t), t["gameDate"].min(), t["gameDate"].max(), t["gameId"].nunique(), t["positionCode"].value_counts().to_dict())
b = pd.read_parquet(ROOT + "research/model_researcher/mr89_nba_minutes_floor_gate_2026-12-26/nba_box_minutes.parquet")
print("mr89 box", b["slate_date"].min(), b["slate_date"].max(), b["gid"].nunique(), b.head(3).to_dict("records"))
for d in ["data/raw/nhl_v2/box", "data/raw/nhl_v2/rosters", "data/raw/nhl_v2/complete_stats", "data/raw/lineups/dailyfaceoff", "data/raw/nba_v2/box"]:
    n = sorted(os.listdir(ROOT + d))
    print(d, len(n), n[:3], n[-2:])
