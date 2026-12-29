#!/usr/bin/env python3
"""CLA-023 q00: read-only schema/coverage inspection of the derived parquet inputs.
No SQLite is opened. No writes."""
import sys
import duckdb

RUN = "/workspace/master-betting/research/freebuff_runs"
con = duckdb.connect(":memory:")
for name in sys.argv[1:] or ["fs_nba_base.parquet", "fs_parlay_legs.parquet"]:
    p = name if name.startswith("/") else f"{RUN}/{name}"
    print("=" * 100)
    print(p)
    n = con.execute(f"select count(*) from read_parquet('{p}')").fetchone()[0]
    print("rows:", n)
    for r in con.execute(f"describe select * from read_parquet('{p}')").fetchall():
        print(f"  {r[0]:40s} {r[1]}")
    print(con.execute(f"select * from read_parquet('{p}') limit 2").fetchdf().T.to_string())
