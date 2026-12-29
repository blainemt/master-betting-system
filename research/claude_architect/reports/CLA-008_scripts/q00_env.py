"""CLA-008 q00: environment + dataset inventory (read-only)."""
import glob
import os

import duckdb

ROOT = "/workspace/master-betting/data/odds_api_historical"
print("duckdb", duckdb.__version__)
for mod in ("pyarrow", "pandas", "numpy", "scipy"):
    try:
        m = __import__(mod)
        print(mod, m.__version__)
    except Exception as e:  # pragma: no cover
        print(mod, "MISSING", e)

c = duckdb.connect()
for sub in ("events", "game_snapshots", "targets", "event_odds", "_probes"):
    files = glob.glob(os.path.join(ROOT, sub, "**", "*.parquet"), recursive=True)
    print(sub, "files", len(files))
    by = {}
    for f in files:
        rel = os.path.relpath(f, os.path.join(ROOT, sub))
        key = "/".join(rel.split("/")[:-1])
        by[key] = by.get(key, 0) + 1
    for k in sorted(by):
        print("   ", k, by[k])

for sub, pat in (
    ("events", "events/sport=*/events.parquet"),
    ("targets", "targets/sport=*/game_snapshot_targets.parquet"),
    ("game_snapshots", "game_snapshots/sport=*/*.parquet"),
    ("event_odds", "event_odds/sport=*/kind=*/*.parquet"),
):
    p = os.path.join(ROOT, pat)
    print("\n==", sub)
    try:
        print(c.sql(f"DESCRIBE SELECT * FROM read_parquet('{p}', hive_partitioning=true, union_by_name=true)").fetchall())
        print(c.sql(f"SELECT count(*) FROM read_parquet('{p}', hive_partitioning=true, union_by_name=true)").fetchall())
        print(c.sql(f"SELECT * FROM read_parquet('{p}', hive_partitioning=true, union_by_name=true) LIMIT 3").fetchall())
    except Exception as e:
        print("ERR", e)
