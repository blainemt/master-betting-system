"""CLA-030 inventory: NHL raw caches and parquet schemas. Read-only; opens no SQLite DB."""
import collections
import glob
import json
import os

import duckdb

ROOT = "/workspace/master-betting"
for d in ["nhl_pbp", "nhl_box", "nhl_shifts", "nhl_rightrail", "nhl_v2", "nhl_espn", "odds_hist"]:
    p = f"{ROOT}/data/raw/{d}"
    fs = os.listdir(p)
    ext = collections.Counter(f.split(".", 1)[-1] for f in fs)
    seasons = collections.Counter(f[:6] for f in fs if f[:4].isdigit())
    print(d, len(fs), dict(ext.most_common(5)), dict(sorted(seasons.items())[:20]), sorted(fs)[:4], sorted(fs)[-3:])

c = duckdb.connect()
for f in [
    "research/ideas/data_dig/clean/nhl_pbp_2026-10-07_2026-11-30.parquet",
    "research/freebuff_runs/ppa004_cache/nhl_features.parquet",
    "research/freebuff_runs/ppa001_cache/player_shot.parquet",
    "research/matchup_features/cos061_tactical/nhl_tactical_features.parquet",
    "research/matchup_features/cos065_tail_hazard/nhl_tail_hazard.parquet",
    "research/freebuff_runs/fs_nhl_dataset.parquet",
    "research/freebuff_runs/fbq013/nhl_legs.parquet",
    "data/odds_api_historical/targets/sport=nhl/game_snapshot_targets.parquet",
]:
    try:
        src = f"'{ROOT}/{f}'"
        n = c.execute(f"select count(*) from {src}").fetchone()[0]
        cols = c.execute(f"describe select * from {src}").fetchall()
        print("\n==", f, n)
        print(", ".join(f"{x[0]}:{x[1][:6]}" for x in cols)[:1500])
    except Exception as e:  # noqa: BLE001
        print(f, repr(e)[:200])

for sub in ["game_snapshots/sport=nhl", "event_odds", "events"]:
    fs = glob.glob(f"{ROOT}/data/odds_api_historical/{sub}/**/*", recursive=True)
    fs = [x for x in fs if os.path.isfile(x)]
    nhl = [x for x in fs if "nhl" in x]
    print("\n", sub, len(fs), "nhl:", len(nhl), sorted(nhl)[:3], sorted(nhl)[-3:])
m = json.load(open(f"{ROOT}/data/odds_api_historical/manifest.json"))
print(json.dumps(m, default=str)[:1500])
