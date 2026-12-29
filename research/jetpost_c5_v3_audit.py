#!/usr/bin/env python3
"""Read-only v3 verification counts for C5 and G3.
Strictly NEVER opens master.db, pm.db, snapshots.db, -wal/-shm, or :8787.
Strictly NEVER reads settlement outcomes for game_date_pt >= 2026-12-27.
"""
import glob
import json
import os
import sqlite3
from collections import Counter
import duckdb

ROOT = "/workspace/master-betting"
QTL_DIR = f"{ROOT}/research/model_continuous/quote_time_log/log"
GLOB_P = f"{QTL_DIR}/snap_*.parquet"

con = duckdb.connect()
con.execute("PRAGMA memory_limit='1GB'")
con.execute("PRAGMA threads=2")

snaps = sorted(glob.glob(GLOB_P))
print(f"SNAP FILES: {len(snaps)} ({os.path.basename(snaps[0])} .. {os.path.basename(snaps[-1])})")

cols = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{GLOB_P}', union_by_name=true) LIMIT 0").fetchall()
print("COLUMNS:", [(c[0], c[1]) for c in cols])

tot = con.execute(f"""
SELECT
  COUNT(*) AS rows,
  COUNT(DISTINCT snapshot_id) AS snaps,
  MIN(snapshot_id) AS min_snap,
  MAX(snapshot_id) AS max_snap,
  SUM(CASE WHEN pregame = true THEN 1 ELSE 0 END) AS pregame_rows,
  SUM(CASE WHEN game_date_pt >= '2026-12-27' THEN 1 ELSE 0 END) AS rows_ge_dec27
FROM read_parquet('{GLOB_P}', union_by_name=true)
""").fetchone()
print("TOTALS:", tot)

# Check if any game_date_pt >= 2026-12-27 appears in T-60 [45,75]
t60_ge27 = con.execute(f"""
SELECT COUNT(*), COUNT(DISTINCT game_key), COUNT(DISTINCT game_date_pt)
FROM read_parquet('{GLOB_P}', union_by_name=true)
WHERE game_date_pt >= '2026-12-27' AND minutes_to_tip BETWEEN 45 AND 75
""").fetchone()
print("T-60 [45,75] rows with game_date_pt >= 2026-12-27:", t60_ge27)

# Check start_source breakdown
ss = con.execute(f"""
SELECT sport, start_source, COUNT(*) AS n, COUNT(DISTINCT game_key) AS games
FROM read_parquet('{GLOB_P}', union_by_name=true)
WHERE game_date_pt <= '2026-12-26'
GROUP BY 1, 2 ORDER BY 1, 3 DESC
""").fetchall()
print("\nSTART_SOURCE (game_date_pt <= 2026-12-26):")
for r in ss:
    print(" ", r)

# Check game_start_utc changes across snapshots per (sport, game_key)
gs_changes = con.execute(f"""
WITH g AS (
  SELECT
    sport,
    game_key,
    game_start_utc,
    start_source
  FROM read_parquet('{GLOB_P}', union_by_name=true)
  WHERE game_date_pt <= '2026-12-26'
  GROUP BY 1, 2, 3, 4
),
agg AS (
  SELECT
    sport,
    game_key,
    COUNT(DISTINCT game_start_utc) AS n_distinct_starts,
    COUNT(DISTINCT start_source) AS n_distinct_sources,
    MIN(TRY_CAST(game_start_utc AS TIMESTAMPTZ)) AS min_start,
    MAX(TRY_CAST(game_start_utc AS TIMESTAMPTZ)) AS max_start
  FROM g
  GROUP BY 1, 2
)
SELECT
  sport,
  COUNT(*) AS total_games,
  SUM(CASE WHEN n_distinct_starts > 1 THEN 1 ELSE 0 END) AS games_start_changed,
  SUM(CASE WHEN n_distinct_starts > 1 AND EPOCH(max_start - min_start) > 60 THEN 1 ELSE 0 END) AS changed_gt_1m,
  SUM(CASE WHEN n_distinct_starts > 1 AND EPOCH(max_start - min_start) > 300 THEN 1 ELSE 0 END) AS changed_gt_5m,
  SUM(CASE WHEN n_distinct_starts > 1 AND EPOCH(max_start - min_start) > 900 THEN 1 ELSE 0 END) AS changed_gt_15m,
  SUM(CASE WHEN n_distinct_starts > 1 AND EPOCH(max_start - min_start) > 3600 THEN 1 ELSE 0 END) AS changed_gt_60m,
  SUM(CASE WHEN n_distinct_starts > 1 AND n_distinct_sources = 1 THEN 1 ELSE 0 END) AS changed_same_source
FROM agg
GROUP BY 1 ORDER BY 1
""").fetchall()
print("\nGAME_START_UTC CHANGES (by sport, game_key, <= 2026-12-26):")
for r in gs_changes:
    print(" ", r)

# Breakdown of changed_same_source by source
gs_same = con.execute(f"""
WITH g AS (
  SELECT sport, game_key, game_start_utc, start_source
  FROM read_parquet('{GLOB_P}', union_by_name=true)
  WHERE game_date_pt <= '2026-12-26'
  GROUP BY 1, 2, 3, 4
),
agg AS (
  SELECT sport, game_key,
    COUNT(DISTINCT game_start_utc) AS n_starts,
    COUNT(DISTINCT start_source) AS n_sources,
    STRING_AGG(DISTINCT start_source, ' | ' ORDER BY start_source) AS sources,
    ROUND(EPOCH(MAX(TRY_CAST(game_start_utc AS TIMESTAMPTZ)) - MIN(TRY_CAST(game_start_utc AS TIMESTAMPTZ)))/60.0, 1) AS diff_min
  FROM g
  GROUP BY 1, 2
  HAVING COUNT(DISTINCT game_start_utc) > 1
)
SELECT sport, sources, COUNT(*) AS games, MIN(diff_min), MEDIAN(diff_min), MAX(diff_min)
FROM agg
GROUP BY 1, 2 ORDER BY 1, 3 DESC
""").fetchall()
print("\nGAME_START_UTC CHANGE PATTERNS:")
for r in gs_same:
    print(" ", r)

# Check specifically inside T-60 [45,75] how many games have >1 game_start_utc
t60_gs = con.execute(f"""
WITH agg AS (
  SELECT sport, game_key,
    COUNT(DISTINCT game_start_utc) AS n_starts,
    STRING_AGG(DISTINCT start_source, ' | ' ORDER BY start_source) AS sources
  FROM read_parquet('{GLOB_P}', union_by_name=true)
  WHERE game_date_pt <= '2026-12-26' AND minutes_to_tip BETWEEN 45 AND 75
  GROUP BY 1, 2
)
SELECT sport, COUNT(*) AS t60_games, SUM(CASE WHEN n_starts > 1 THEN 1 ELSE 0 END) AS t60_changed
FROM agg GROUP BY 1 ORDER BY 1
""").fetchall()
print("\nGAME_START_UTC CHANGES INSIDE T-60 [45,75]:")
for r in t60_gs:
    print(" ", r)

# Check manifest.jsonl structure for listing check
print("\n--- MANIFEST.JSONL CHECK ---")
m_keys = set()
m_cnt = 0
last_3_dates = {}
with open(f"{QTL_DIR}/manifest.jsonl") as f:
    for line in f:
        line = line.strip()
        if not line: continue
        d = json.loads(line)
        m_cnt += 1
        m_keys.update(d.keys())
        if isinstance(d.get("notes"), dict):
            m_keys.update(["notes." + k for k in d["notes"].keys()])
print("manifest lines:", m_cnt)
print("manifest keys:", sorted(m_keys))

# Check protected markets / series present in quote_time_log
ser = con.execute(f"""
SELECT sport, series, market_type, COUNT(DISTINCT ticker) AS tickers, COUNT(DISTINCT game_key) AS games
FROM read_parquet('{GLOB_P}', union_by_name=true)
WHERE game_date_pt <= '2026-12-26'
GROUP BY 1, 2, 3 ORDER BY 1, 2
""").fetchall()
print("\nSERIES IN quote_time_log (<= 2026-12-26):")
for r in ser:
    print(" ", r)

# Check Pinnacle in game_lines.db
print("\n--- PINNACLE & DEC 2026 BOOKS IN game_lines.db ---")
gl = sqlite3.connect(f"file:{ROOT}/data/game_lines.db?mode=ro", uri=True)
for r in gl.execute("""
  SELECT sport, book_or_source, market, COUNT(*), MIN(game_date), MAX(game_date), MIN(fetched_at), MAX(fetched_at)
  FROM game_lines
  WHERE lower(book_or_source) LIKE '%pin%'
  GROUP BY 1, 2, 3 ORDER BY 1, 2, 3
""").fetchall():
    print(" PIN:", r)
print("\n--- ALL BOOKS IN game_lines.db (game_date >= 2026-12-01) ---")
for r in gl.execute("""
  SELECT sport, book_or_source, COUNT(*), MIN(game_date), MAX(game_date),
         SUM(CASE WHEN fetched_at IS NOT NULL AND fetched_at != '' THEN 1 ELSE 0 END) AS has_ts
  FROM game_lines
  WHERE game_date >= '2026-12-01'
  GROUP BY 1, 2 ORDER BY 1, 3 DESC
""").fetchall():
    print(" BOOK:", r)
gl.close()

# Check odds_hist.db for Pinnacle too
print("\n--- PINNACLE IN odds_hist.db ---")
oh = sqlite3.connect(f"file:{ROOT}/data/odds_hist.db?mode=ro", uri=True)
for r in oh.execute("""
  SELECT sport, book, COUNT(*), MIN(commence_time), MAX(commence_time), MIN(snapshot_ts), MAX(snapshot_ts)
  FROM prop_lines
  WHERE lower(book) LIKE '%pin%'
  GROUP BY 1, 2 ORDER BY 1, 2
""").fetchall():
    print(" OH_PIN:", r)
for r in oh.execute("""
  SELECT sport, book, COUNT(*), MIN(commence_time), MAX(commence_time)
  FROM prop_lines
  GROUP BY 1, 2 ORDER BY 1, 3 DESC
  LIMIT 20
""").fetchall():
    print(" OH_BOOK:", r)
oh.close()
