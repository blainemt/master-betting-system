import duckdb, glob
root = "/workspace/master-betting/research/model_continuous/quote_time_log/log"
files = sorted(glob.glob(root + "/*.parquet"))
con = duckdb.connect()
f = "['" + "','".join(files) + "']"
print(con.execute(f"DESCRIBE SELECT * FROM read_parquet({f}, union_by_name=True)").df().to_string())
print(con.execute(f"""
SELECT series, count(*) n, count(distinct ticker) t, count(distinct game_key) g,
 min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
 max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
 FROM read_parquet({f}, union_by_name=True) WHERE series LIKE 'KXNHL%' GROUP BY 1 ORDER BY n DESC
""").df().to_string())
print(con.execute(f"""
SELECT ticker, series, kalshi_title, yes_sub_title, line, game_key, yes_bid, yes_ask, no_bid, no_ask,
 ask_valid, pregame, minutes_to_tip, snapshot_ts_utc, game_start_utc
 FROM read_parquet({f}, union_by_name=True)
 WHERE series IN ('KXNHLTOTAL','KXNHLSPREAD') AND pregame AND ask_valid LIMIT 12
""").df().to_string())
