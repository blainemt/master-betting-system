import duckdb, pandas as pd, numpy as np, json, math
con = duckdb.connect(); con.execute("PRAGMA memory_limit='1200MB'")
qglob = 'research/model_continuous/quote_time_log/log/*.parquet'
# Load settled ticker results & closing metadata (reuse minimal)
q = f"""
SELECT ticker, game_key gid, CAST(game_id AS VARCHAR) game_id, line, yes_sub_title sub,
 minutes_to_tip, snapshot_ts_utc,
 yes_bid, yes_ask, no_bid, no_ask, (yes_ask-yes_bid) sp_y, (no_ask-no_bid) sp_n,
 CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd
FROM read_parquet('{qglob}', union_by_name=True)
WHERE series='KXNCAAMBSPREAD' AND side='yes' AND pregame AND ask_valid
  AND minutes_to_tip BETWEEN 0.5 AND 240
"""
df = con.execute(q).df()
print('raw rows', len(df))
