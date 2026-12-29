#!/usr/bin/env python3
"""CLA-039 q01: print schemas/samples of candidate non-SQLite inputs. Read-only."""
import glob
import gzip
import json
import os

import pyarrow.parquet as pq

ROOT = "/workspace/master-betting/"


def shape(o, depth=0, maxd=4):
    if depth > maxd:
        return "..."
    if isinstance(o, dict):
        return {k: shape(v, depth + 1, maxd) for k, v in list(o.items())[:28]}
    if isinstance(o, list):
        return [len(o), shape(o[0], depth + 1, maxd)] if o else []
    s = repr(o)
    return s[:50]


for p in [
    "research/model_researcher/mr89_nba_minutes_floor_gate_2026-12-26/nba_box_minutes.parquet",
    "research/matchup_features/cos065_tail_hazard/nhl_tail_hazard.parquet",
    "research/nfl_specialist/ns9_cos028/raw/pbp_participation_2025.parquet",
]:
    f = pq.ParquetFile(ROOT + p)
    print("\n==", p, f.metadata.num_rows)
    print([(n, str(t)) for n, t in zip(f.schema_arrow.names, f.schema_arrow.types)][:60])

for p in [
    "data/raw/nfl_v2/snap_counts_2024.csv",
    "data/raw/nfl_week_2024.csv",
    "research/nfl_specialist/ns5_work/injuries_2026.csv",
    "research/matchup_features/scratch_nhl_toi.csv.gz",
    "data/raw/nfl_v4/roster_weekly_2026.csv",
]:
    op = gzip.open if p.endswith(".gz") else open
    try:
        with op(ROOT + p, "rt") as fh:
            print("\n==", p)
            print(fh.readline()[:1200])
            print(fh.readline()[:500])
    except Exception as e:
        print(p, e)

with gzip.open(ROOT + "research/nfl_specialist/ns9_cos028/raw/play_by_play_2025.csv.gz", "rt") as fh:
    hdr = fh.readline().strip().split(",")
    want = [h for h in hdr if h in ("play_id", "game_id", "old_game_id", "qtr", "game_half", "posteam", "defteam", "season_type", "week", "play_type", "nflverse_game_id")]
    print("\npbp cols n=", len(hdr), want)

for d in [
    "data/raw/nfl_v2", "data/raw/nfl_v4", "data/raw/nba_v2/injuries", "data/raw/nba_injury_pdf",
    "data/raw/nhl_shifts", "data/raw/nhl_v2", "data/raw/nba_box", "data/raw/nfl_box", "data/raw/nhl_pbp",
    "data/raw/nba_v2/box", "data/raw/lineups", "data/nba_factors/athletes", "data/raw/nhl_espn",
    "research/availability/snapshots/2026-12-26", "data/raw/nba_v2/rosters",
]:
    try:
        n = sorted(os.listdir(ROOT + d))
        print("\n", d, len(n), n[:5], n[-3:])
    except Exception as e:
        print(d, e)


def js(pat, maxd=4):
    fs = sorted(glob.glob(ROOT + pat))
    if not fs:
        print("no files", pat)
        return
    p = fs[len(fs) // 2]
    try:
        o = json.load(open(p))
    except Exception as e:
        print(p, e)
        return
    print("\n==", p.replace(ROOT, ""), len(fs), os.path.getsize(p))
    print(json.dumps(shape(o, 0, maxd))[:3500])


js("data/nba_factors/summary_slim/*.json", 5)
js("data/raw/nba_v2/summary/*.json", 3)
js("data/raw/nhl_shifts/*.json", 4)
js("data/raw/nhl_box/*.json", 5)
js("data/raw/nba_v2/injuries/*.json", 5)
js("data/nba_factors/athletes/*.json", 3)
js("research/availability/snapshots/2026-12-26/*.json", 4)
