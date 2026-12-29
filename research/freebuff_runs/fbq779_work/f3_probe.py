#!/usr/bin/env python3
"""FBQ-779 F3 coverage probe: quote_time_log + results.jsonl via DuckDB read-only."""
import duckdb, json

ROOT = '/workspace/master-betting'
QLOG = ROOT + '/research/model_continuous/quote_time_log/log/*.parquet'

con = duckdb.connect()
con.execute("PRAGMA threads=4")
# global pregame valid rows
q = """
WITH q AS (
  SELECT series, sport, ticker, game_start_utc, snapshot_ts_utc, pregame, ask_valid,
         try_cast(snapshot_ts_utc AS TIMESTAMPTZ) AS snap,
         try_cast(game_start_utc AS TIMESTAMPTZ) AS gst
  FROM read_parquet('{qlog}', union_by_name=true)
  WHERE pregame = true
)
SELECT count(*) AS pregame_rows,
       count(DISTINCT ticker) AS unique_tickers,
       count(DISTINCT series) AS n_series,
       min(snap) AS min_snap, max(snap) AS max_snap,
       min(gst) AS min_gst, max(gst) AS max_gst,
       count(*) FILTER (WHERE ask_valid) AS ask_valid_rows
FROM q
""".format(qlog=QLOG)
print(json.dumps(con.execute(q).fetchdf().to_dict('records'), default=str))

# per-series rows pregame ask_valid
q2 = """
SELECT series, count(*) AS rows, count(DISTINCT ticker) AS tickers
FROM read_parquet('{qlog}', union_by_name=true)
WHERE pregame = true AND ask_valid = true
GROUP BY 1 ORDER BY rows DESC
""".format(qlog=QLOG)
df2 = con.execute(q2).fetchdf()
print('series top 30:')
print(df2.head(30).to_string())

# ET dates from best pregame valid snapshot per ticker-side joined to results
q3 = """
WITH q AS (
  SELECT ticker, side, series, sport, game_start_utc,
         try_cast(snapshot_ts_utc AS TIMESTAMPTZ) AS snap,
         try_cast(game_start_utc AS TIMESTAMPTZ) AS gst,
         bid, ask, mid, model_p, ask_valid, pregame,
         row_number() OVER (PARTITION BY ticker, side ORDER BY snapshot_ts_utc DESC) AS rn
  FROM read_parquet('{qlog}', union_by_name=true)
  WHERE pregame = true AND ask_valid = true
)
SELECT q.series, count(*) AS rows,
       count(DISTINCT (gst AT TIME ZONE 'America/New_York')::DATE) AS et_dates,
       count(DISTINCT q.ticker) AS tickers,
       min((gst AT TIME ZONE 'America/New_York')::DATE) AS dmin,
       max((gst AT TIME ZONE 'America/New_York')::DATE) AS dmax
FROM q WHERE rn = 1
GROUP BY 1 ORDER BY rows DESC
""".format(qlog=QLOG)
print('per-series latest pregame quote coverage:')
print(con.execute(q3).fetchdf().head(30).to_string())

# all sports latest pregame
q4 = """
WITH q AS (
  SELECT ticker, side, series, sport, game_start_utc,
         try_cast(snapshot_ts_utc AS TIMESTAMPTZ) AS snap,
         try_cast(game_start_utc AS TIMESTAMPTZ) AS gst,
         bid, ask, mid, model_p, ask_valid, pregame,
         row_number() OVER (PARTITION BY ticker, side ORDER BY snapshot_ts_utc DESC) AS rn
  FROM read_parquet('{qlog}', union_by_name=true)
  WHERE pregame = true AND ask_valid = true
)
SELECT sport, count(*) AS rows,
       count(DISTINCT (gst AT TIME ZONE 'America/New_York')::DATE) AS et_dates,
       count(DISTINCT ticker) AS tickers,
       min((gst AT TIME ZONE 'America/New_York')::DATE) AS dmin,
       max((gst AT TIME ZONE 'America/New_York')::DATE) AS dmax
FROM q WHERE rn = 1
GROUP BY 1 ORDER BY rows DESC
""".format(qlog=QLOG)
print('per-sport latest pregame quote coverage:')
print(con.execute(q4).fetchdf().to_string())
con.close()
