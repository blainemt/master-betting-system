import duckdb, glob
root = "/workspace/master-betting/research/model_continuous/quote_time_log/log"
files = sorted(glob.glob(root + "/*.parquet"))
con = duckdb.connect()
f = "['" + "','".join(files) + "']"
print(con.execute(f"""
SELECT ticker, series, kalshi_title, yes_sub_title, line, game_key, yes_bid, yes_ask, no_bid, no_ask,
 ask_valid, pregame, minutes_to_tip
 FROM read_parquet({f}, union_by_name=True)
 WHERE series = 'KXNHLTOTAL' AND pregame AND ask_valid LIMIT 10
""").df().to_string())
print(con.execute(f"""
SELECT series, line, count(*) n, count(distinct ticker) t,
 count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) dates
 FROM read_parquet({f}, union_by_name=True)
 WHERE series IN ('KXNHLTOTAL','KXNHLSPREAD') AND pregame AND ask_valid
 GROUP BY 1,2 ORDER BY 1,2
""").df().to_string())
print(con.execute(f"""
SELECT count(distinct ticker) t, count(distinct game_key) g,
 count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) dates
 FROM read_parquet({f}, union_by_name=True)
 WHERE pregame AND ask_valid
""").df().to_string())
