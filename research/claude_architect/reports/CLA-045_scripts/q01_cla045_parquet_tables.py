#!/usr/bin/env python3
"""CLA-045 parquet tables I, X, L for the Odds API NCAAF harvest.

UNTESTED: written in a session where python3 was refused. It has never run.

Read-only. In-memory DuckDB over parquet; opens no database file. Writes
cla045_I.csv, cla045_X.csv, cla045_L.csv beside this script.

Column names come from research/odds_api_backfill/harvest_historical_odds.py
(lines 342-343 for game snapshots, 423-425 for event odds). Timestamp columns
are assumed to be ISO-8601 strings; TRY_CAST returns NULL if they are not.

Known gaps, see report section 10:
  - no freshness filter on book_last_update and no stale_share feature yet
  - teams are keyed by name, but the two home/away swaps CLA-029 found are
    not otherwise repaired
  - tables C and R (join to ESPN closes and final scores) are not implemented
  - prices are treated as American when abs(price) >= 100, else as decimal
"""
import pathlib

import duckdb

ROOT = pathlib.Path("/workspace/master-betting/data/odds_api_historical")
OUT = pathlib.Path(__file__).resolve().parent
SNAP = f"read_parquet('{ROOT}/game_snapshots/sport=ncaaf/*.parquet', union_by_name=true)"
EV = f"read_parquet('{ROOT}/event_odds/sport=ncaaf/kind=close/*.parquet', union_by_name=true)"

IMP = """CASE WHEN abs(price) >= 100
              THEN CASE WHEN price < 0 THEN -price / (-price + 100.0) ELSE 100.0 / (price + 100.0) END
              ELSE 1.0 / price END"""

con = duckdb.connect(":memory:")

con.execute(f"""
CREATE TEMP VIEW s AS
SELECT *,
       TRY_CAST(snapshot_ts AS TIMESTAMPTZ)   AS ts,
       TRY_CAST(commence_time AS TIMESTAMPTZ) AS ko,
       {IMP} AS imp
FROM {SNAP}
""")

# Table I: inventory
con.sql("""
SELECT count(DISTINCT event_id)  AS events,
       count(DISTINCT bookmaker) AS books,
       count(DISTINCT market)    AS markets,
       count(DISTINCT snapshot_ts) AS snapshots,
       count(*) AS n_rows,
       avg(CASE WHEN ts >= ko THEN 1 ELSE 0 END) AS share_rows_after_kickoff,
       sum(CASE WHEN ts IS NULL OR ko IS NULL THEN 1 ELSE 0 END) AS rows_bad_timestamp
FROM s
""").write_csv(str(OUT / "cla045_I.csv"))

# Table X: dispersion at the last snapshot at least 60 minutes before the
# row's own kickoff. The reference team is the alphabetically first name.
con.sql("""
WITH pre AS (SELECT * FROM s WHERE ts <= ko - INTERVAL 60 MINUTE),
last AS (SELECT event_id, max(ts) AS ts_close FROM pre GROUP BY 1),
team AS (SELECT event_id, least(min(home_team), min(away_team)) AS t0 FROM s GROUP BY 1),
q AS (
  SELECT p.*, t.t0
  FROM pre p
  JOIN last l ON p.event_id = l.event_id AND p.ts = l.ts_close
  JOIN team t ON p.event_id = t.event_id
),
sp AS (
  SELECT event_id, any_value(t0) AS team, any_value(ts) AS ts_close, min(ko) AS kickoff,
         count(DISTINCT bookmaker) AS n_books_spread,
         median(point)       AS spread_median,
         stddev_samp(point)  AS disp_spread_sd,
         max(point) - min(point) AS disp_spread_range
  FROM q WHERE market = 'spreads' AND outcome = t0
  GROUP BY 1
),
mlb AS (
  SELECT event_id, bookmaker,
         max(CASE WHEN outcome = t0 THEN imp END)  AS q0,
         max(CASE WHEN outcome <> t0 THEN imp END) AS q1
  FROM q WHERE market = 'h2h'
  GROUP BY 1, 2
),
ml AS (
  SELECT event_id,
         count(*) AS n_books_ml,
         median(q0 / (q0 + q1))      AS nv_ml_median,
         stddev_samp(q0 / (q0 + q1)) AS disp_ml_sd,
         avg(q0 + q1 - 1)            AS ml_overround_mean
  FROM mlb WHERE q0 IS NOT NULL AND q1 IS NOT NULL
  GROUP BY 1
)
SELECT sp.*, ml.n_books_ml, ml.nv_ml_median, ml.disp_ml_sd, ml.ml_overround_mean
FROM sp LEFT JOIN ml USING (event_id)
ORDER BY kickoff
""").write_csv(str(OUT / "cla045_X.csv"))

# Table L: alternate ladder rungs by no-vig band
con.sql(f"""
WITH e AS (
  SELECT event_id, bookmaker, market, snapshot_ts, outcome, point, {IMP} AS imp
  FROM {EV}
  WHERE market IN ('alternate_spreads', 'alternate_totals')
),
pair AS (
  SELECT a.market, a.imp AS q, b.imp AS q_opp
  FROM e a
  LEFT JOIN e b
    ON  a.event_id = b.event_id AND a.bookmaker = b.bookmaker
    AND a.market = b.market AND a.snapshot_ts = b.snapshot_ts
    AND a.outcome <> b.outcome
    AND ((a.market = 'alternate_spreads' AND b.point = -a.point)
      OR (a.market = 'alternate_totals'  AND b.point = a.point))
),
nv AS (
  SELECT *, CASE WHEN q_opp IS NULL THEN q ELSE q / (q + q_opp) END AS p
  FROM pair
)
SELECT market,
       CASE WHEN p < 0.70 THEN '<0.70' WHEN p < 0.80 THEN '0.70-0.80'
            WHEN p < 0.90 THEN '0.80-0.90' WHEN p < 0.98 THEN '0.90-0.98'
            ELSE '0.98+' END AS band,
       count(*) AS rungs,
       avg(CASE WHEN q_opp IS NULL THEN 1 ELSE 0 END) AS share_one_sided,
       avg(q + q_opp - 1) AS overround_two_sided
FROM nv
GROUP BY 1, 2
ORDER BY 1, 2
""").write_csv(str(OUT / "cla045_L.csv"))

print("wrote cla045_I.csv, cla045_X.csv, cla045_L.csv to", OUT)
