import duckdb, glob
qfiles = sorted(glob.glob("/workspace/master-betting/research/model_continuous/quote_time_log/log/*.parquet"))
qf = "['" + "','".join(qfiles) + "']"
con = duckdb.connect()
print(con.execute(f"""
SELECT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd,
 count(*) rows, count(distinct ticker) t, count(distinct game_key) g,
 min(minutes_to_tip) m0, max(minutes_to_tip) m1
 FROM read_parquet({qf}, union_by_name=True)
 WHERE series IN ('KXNHLTOTAL','KXNHLSPREAD') AND pregame AND ask_valid
 GROUP BY 1 ORDER BY 1
""").df().to_string())
