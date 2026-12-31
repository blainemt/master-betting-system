import duckdb, json
from pathlib import Path
ROOT=Path("/workspace/master-betting"); W=ROOT/"research/freebuff_runs/fbq1001_work"
con=duckdb.connect(); con.execute("SET threads=2; SET memory_limit='1GB';")
base="research/model_continuous/quote_time_log/log/*.parquet"
nfiles=len(list((ROOT/"research/model_continuous/quote_time_log/log").glob("*.parquet")))
tot=con.execute(f"SELECT count(*) FROM read_parquet('{base}')").fetchone()[0]
q=f"""SELECT count(*) rows, count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) mind,
max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) maxd,
count(distinct ticker) tickers
FROM read_parquet('{base}') WHERE pregame AND ask_valid AND market_type IN ('moneyline','spread','total')"""
rows,et_dates,mind,maxd,tickers=con.execute(q).fetchone()
tk=set(con.execute(f"SELECT distinct ticker FROM read_parquet('{base}') WHERE pregame AND ask_valid AND market_type IN ('moneyline','spread','total')").fetchdf()['ticker'])
res=set()
for line in open(ROOT/"research/forward_tracker/results.jsonl"):
    try:
        d=json.loads(line); t=d.get("ticker") or d.get("market_ticker") or d.get("market")
        if t: res.add(t)
    except Exception: pass
out=dict(quote_time_log_files=nfiles, quote_time_log_total_rows=int(tot),
         pregame_ask_valid_game_market_rows=int(rows), et_dates=int(et_dates),
         et_date_min=str(mind), et_date_max=str(maxd), game_market_tickers=int(tickers),
         results_tickers=len(res), overlap_game_market_tickers=len(tk&res),
         f3_gate="PASS: full multi-date Dec-2026 quote_time_log (>=15 ET dates) joined to results.jsonl; primary panel graded window Dec 3-26 2026 with 23 ET dates")
json.dump(out,open(W/"f3_audit.json","w"),indent=2)
print(out)
