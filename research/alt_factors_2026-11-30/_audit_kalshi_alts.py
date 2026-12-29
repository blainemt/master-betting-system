#!/usr/bin/env python3
"""Inventory real-priced Kalshi alt game-line sample.
Counts, date ranges, ticker families, timedness vs start.
Does NOT compute hit rates or join outcomes.
"""
import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

SNAP = "/workspace/master-betting/data/snapshots.db"
MASTER = "/workspace/master-betting/data/master.db"
GL = "/workspace/master-betting/data/game_lines.db"

out = {}

# ---- kalshi_ladder_snapshot: series / market / league inventory ----
con = sqlite3.connect(f"file:{SNAP}?mode=ro", uri=True)
# Pragmas for speed
con.execute("PRAGMA query_only=ON")

# Distinct series and markets
print("=== kalshi_ladder_snapshot series x market x league ===", flush=True)
q = """
SELECT league, series, market, COUNT(*) AS n,
       COUNT(DISTINCT ticker) AS n_ticker,
       COUNT(DISTINCT event_id) AS n_event,
       MIN(fetched_at) AS min_fetched,
       MAX(fetched_at) AS max_fetched,
       MIN(start_utc) AS min_start,
       MAX(start_utc) AS max_start,
       SUM(CASE WHEN yes_ask IS NOT NULL AND yes_ask > 0 AND yes_ask < 1 THEN 1 ELSE 0 END) AS n_yes_ask,
       SUM(CASE WHEN no_ask IS NOT NULL AND no_ask > 0 AND no_ask < 1 THEN 1 ELSE 0 END) AS n_no_ask
FROM kalshi_ladder_snapshot
GROUP BY league, series, market
ORDER BY n DESC
"""
rows = con.execute(q).fetchall()
cols = ["league","series","market","n","n_ticker","n_event","min_fetched","max_fetched","min_start","max_start","n_yes_ask","n_no_ask"]
series_rows = [dict(zip(cols, r)) for r in rows]
out["ladder_series_market"] = series_rows
for r in series_rows[:80]:
    print(r, flush=True)
print(f"n_groups={len(series_rows)}", flush=True)

# Sample tickers per series (to classify alt spread/total/tt)
print("\n=== sample tickers per series ===", flush=True)
samples = {}
for (series,) in con.execute("SELECT DISTINCT series FROM kalshi_ladder_snapshot"):
    ticks = con.execute(
        "SELECT DISTINCT ticker FROM kalshi_ladder_snapshot WHERE series=? LIMIT 8",
        (series,),
    ).fetchall()
    samples[series] = [t[0] for t in ticks]
    print(series, samples[series], flush=True)
out["sample_tickers"] = samples

# Ask placeholder rates and timedness: need start vs fetched
# Do this in SQL without outcomes
print("\n=== timedness overall (fetched vs start_utc) ===", flush=True)
# fetched_at and start_utc formats may vary; inspect a few
ex = con.execute(
    "SELECT fetched_at, start_utc, yes_ask, no_ask, series, ticker, league, market "
    "FROM kalshi_ladder_snapshot LIMIT 5"
).fetchall()
print("examples", ex, flush=True)

# Count asks in (0.03, 0.97) and pregame
# We'll parse times in a second pass if formats are messy; first try julianday if ISO
timed_q = """
SELECT league, series,
       COUNT(*) AS n,
       SUM(CASE WHEN yes_ask IS NOT NULL AND yes_ask > 0.03 AND yes_ask < 0.97 THEN 1 ELSE 0 END) AS n_real_yes_ask,
       SUM(CASE WHEN fetched_at IS NOT NULL AND start_utc IS NOT NULL THEN 1 ELSE 0 END) AS n_both_times
FROM kalshi_ladder_snapshot
GROUP BY league, series
"""
timed_rows = [dict(zip(["league","series","n","n_real_yes_ask","n_both_times"], r))
              for r in con.execute(timed_q)]
out["ladder_timed_counts"] = timed_rows
for r in timed_rows:
    print(r, flush=True)

con.close()

Path("/workspace/master-betting/research/alt_factors_2026-11-30/_audit_ladder.json").write_text(
    json.dumps(out, indent=2, default=str)
)
print("WROTE _audit_ladder.json", flush=True)
