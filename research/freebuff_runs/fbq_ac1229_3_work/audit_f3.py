#!/usr/bin/env python3
"""FBQ-AC1229-3 F3 coverage audit: quote_time_log + results.jsonl (Dec 2026).

Research only. Read-only: parquet/jsonl in, JSON out.
Checks: 15+ ET dates, 23k+ legs, no 2026-11-28/29 slate dates.
"""
import json
from pathlib import Path
import duckdb
import pandas as pd

ROOT = Path('/workspace/master-betting')
LOG = ROOT / 'research/model_continuous/quote_time_log/log'
RES = ROOT / 'research/forward_tracker/results.jsonl'

con = duckdb.connect()
con.execute("SET memory_limit='300MB'; SET threads=1;")
q = f"""
CREATE TABLE qt AS
SELECT t.ticker, any_value(t.game_start_utc) AS game_start_utc
FROM read_parquet('{LOG}/snap_*.parquet') t
GROUP BY t.ticker
"""
con.execute(q)
r = f"""
CREATE TABLE res AS
SELECT ticker, any_value(result) AS result, any_value(status) AS status
FROM read_json_auto('{RES}')
GROUP BY ticker
"""
con.execute(r)
out = con.execute("""
SELECT qt.ticker, qt.game_start_utc, res.result, res.status
FROM qt JOIN res USING(ticker)
WHERE res.result IN ('yes','no') AND res.status IN ('finalized','determined')
""").fetchdf()
con.close()

df = out.copy()
df['game_start_utc'] = pd.to_datetime(df['game_start_utc'], utc=True, errors='coerce')
df['slate_date'] = df['game_start_utc'].dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
df = df[df['slate_date'].notna()]
df = df[~df['slate_date'].isin(['2026-11-28', '2026-11-29'])]

con = duckdb.connect()
con.execute("SET memory_limit='300MB'; SET threads=1;")
qt_set = set(pd.read_sql_query(f"SELECT DISTINCT ticker FROM read_parquet('{LOG}/snap_*.parquet')", con)['ticker'])
res_set = set(pd.read_sql_query(f"SELECT ticker FROM read_json_auto('{RES}')", con)['ticker'])
con.close()

n = int(len(df))
dates = sorted(df['slate_date'].unique().tolist())
missing = sorted(qt_set - res_set)
bad = [d for d in ['2026-11-28', '2026-11-29'] if d in set(df['slate_date'])]

audit = {
    'source': 'quote_time_log (snap parquet) + forward_tracker results.jsonl',
    'quote_log_tickers': int(len(qt_set)),
    'results_tickers': int(len(res_set)),
    'settled_legs': n,
    'n_dates': len(dates),
    'date_min': dates[0] if dates else None,
    'date_max': dates[-1] if dates else None,
    'dates': dates,
    'gate_15dates_23klegs': bool(len(dates) >= 15 and n >= 23000),
    'excluded_nov28_29': bad,
    'tickers_missing_results': len(missing),
}
print(json.dumps(audit, indent=2))
Path('/workspace/master-betting/research/freebuff_runs/fbq_ac1229_3_work/f3_quote_time_log_audit.json').write_text(json.dumps(audit, indent=2))
