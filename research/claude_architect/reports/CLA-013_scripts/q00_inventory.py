"""CLA-013 q00: read-only inventory of NHL parquet inputs. No database is opened.

Run from repo root:  python3 -I research/claude_architect/reports/CLA-013_scripts/q00_inventory.py
"""
import glob
import os

import duckdb

ROOT = "/workspace/master-betting"
ODDS = ROOT + "/data/odds_api_historical"
NS = ROOT + "/research/nhl_specialist"

con = duckdb.connect()


def show(title, sql, rows=80):
    print("\n==", title)
    try:
        print(con.sql(sql).df().to_string(index=False, max_rows=rows, max_cols=60, line_width=200))
    except Exception as exc:  # report, keep going
        print("ERR", str(exc)[:400])


show("odds events", f"select count(*) n, min(commence_time) a, max(commence_time) b from read_parquet('{ODDS}/events/sport=nhl/*.parquet')")
show("game snapshots", f"""select count(distinct snapshot_ts) snaps, count(distinct event_id) ev, count(*) n,
  min(snapshot_ts) a, max(snapshot_ts) b from read_parquet('{ODDS}/game_snapshots/sport=nhl/*.parquet', union_by_name=true)""")
if glob.glob(f"{ODDS}/event_odds/sport=nhl/*/*.parquet"):
    ev = f"read_parquet('{ODDS}/event_odds/sport=nhl/*/*.parquet', filename=true, union_by_name=true)"
    show("event odds by kind/market", f"""select regexp_extract(filename,'kind=([a-z_0-9]+)',1) kind, market,
      count(distinct event_id) ev, count(distinct bookmaker) books, count(*) n from {ev} group by 1,2 order by 1,2""")
    show("event odds columns", f"describe select * from {ev}")

for f in ["fs_nhl_dataset.parquet", "fs_nhl_contracts_features.parquet", "ess003_zinb_panel_nhl.parquet"]:
    p = f"{NS}/{f}"
    if os.path.exists(p):
        show(f + " columns", f"select string_agg(column_name||':'||column_type, ', ') c from (describe select * from '{p}')")
        show(f + " count", f"select count(*) n from '{p}'")

print("\n== filename search: evolving-hockey / xgf / gsax / moneypuck")
for base in ["research", "data/raw", "data/ref", "odds_hist", "models"]:
    for dp, dn, fn in os.walk(os.path.join(ROOT, base)):
        dn[:] = [d for d in dn if d not in ("__pycache__",)]
        for n in fn:
            low = n.lower()
            if any(k in low for k in ("evolving", "xgf", "gsax", "moneypuck", "goalie", "games_analysis", "clean/nhl")) and not low.endswith((".pyc", ".out")):
                print(os.path.relpath(os.path.join(dp, n), ROOT), os.path.getsize(os.path.join(dp, n)))
