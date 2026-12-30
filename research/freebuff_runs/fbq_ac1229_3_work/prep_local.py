import json, sqlite3, time
from pathlib import Path
import duckdb, pandas as pd

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/fbq_ac1229_3_work'
IN = WORK / 'inputs'
T0 = time.time()
def log(m): print(f'[{time.time()-T0:6.1f}s] {m}', flush=True)

# 1) results slim parquet (read-only jsonl -> parquet)
RES = ROOT / 'research/forward_tracker/results.jsonl'
con = duckdb.connect()
con.execute("SET memory_limit='350MB'; SET threads=1;")
con.execute(f"""COPY (
  SELECT ticker, any_value(result) AS result, any_value(status) AS status
  FROM read_json_auto('{RES}') GROUP BY ticker
) TO '{IN}/results_slim.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)""")
log('results_slim written')
con.close()

# 2) lineups.db read-only exports
con = sqlite3.connect(f'file:{ROOT}/data/lineups.db?mode=ro', uri=True)
dfo = pd.read_sql_query("SELECT snapshot_day, captured_at, teamAbbreviation, sourceName, name, injuryStatus, gameTimeDecision FROM dfo_lines", con)
rw = pd.read_sql_query("SELECT snapshot_day, captured_at, sport, team, home, name, minutes FROM rw_proj_minutes", con)
con.close()
dfo.to_parquet(IN / 'dfo_lines.parquet', index=False)
rw.to_parquet(IN / 'rw_proj_minutes.parquet', index=False)
log(f'lineups exports: dfo={len(dfo):,} rw={len(rw):,}')

# 3) per-sport combined historical game snapshots (streaming DuckDB, bounded memory)
SRC = ROOT / 'data/odds_api_historical/game_snapshots'
for sp in ['nba','nfl','nhl','ncaab']:
    files = sorted((SRC / f'sport={sp}').glob('*.parquet'))
    fl = '[' + ','.join(f"'{str(f)}'" for f in files) + ']'
    out = IN / f'hist_snap_{sp}.parquet'
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'; SET threads=1;")
    con.execute(f"""COPY (
      SELECT sport, snapshot_ts, event_id, commence_time, home_team, away_team,
             bookmaker, market, outcome, point, price
      FROM read_parquet({fl})
      WHERE market IN ('h2h','spreads','totals')
        AND price IS NOT NULL AND price <> 0 AND outcome IS NOT NULL
        AND CAST(commence_time AS TIMESTAMP) > CAST(snapshot_ts AS TIMESTAMP)
    ) TO '{out}' (FORMAT PARQUET, COMPRESSION ZSTD)""")
    n = con.execute(f"SELECT count(*) FROM read_parquet('{out}')").fetchone()[0]
    con.close()
    log(f'hist_snap_{sp}: {len(files)} files -> {n:,} rows, {out.stat().st_size/1e6:.1f} MB')

# 4) F3 coverage audit from quotes_compact + results
Q = ROOT / 'research/freebuff_runs/fbq950_work/quotes_compact.parquet'
con = duckdb.connect()
con.execute("SET memory_limit='350MB'; SET threads=1;")
con.execute(f"""
CREATE TEMP TABLE res AS SELECT ticker, any_value(result) result, any_value(status) status FROM read_parquet('{IN}/results_slim.parquet') GROUP BY 1;
CREATE TEMP TABLE qt AS SELECT DISTINCT ticker, side, sport, game_key, et_date FROM read_parquet('{Q}') WHERE side='yes' AND minutes_to_tip>=0;
""")
f3 = con.execute(f"""
WITH tk AS (SELECT qt.*, res.result, res.status FROM qt LEFT JOIN res USING(ticker)),
s AS (SELECT ticker, et_date FROM tk WHERE result IN ('yes','no') AND status IN ('finalized','determined'))
SELECT count(*) AS settled_yes_tickers, count(DISTINCT s.et_date) AS settled_dates,
       min(s.et_date) AS date_min, max(s.et_date) AS date_max,
       count(*) * 2 AS side_legs
FROM s
""").df().iloc[0].to_dict()
dates = con.execute("""SELECT DISTINCT qt.et_date FROM qt JOIN res USING(ticker)
 WHERE res.result IN ('yes','no') AND res.status IN ('finalized','determined') ORDER BY 1""").df()['et_date'].astype(str).tolist()
f3['dates'] = dates
f3['gate_15dates_23klegs'] = bool(f3['settled_dates'] >= 15 and f3['side_legs'] >= 23000)
f3['excluded_nov28_29_present'] = bool(any(d in dates for d in ('2026-11-28','2026-11-29')))
f3['all_quote_dates'] = con.execute(f"SELECT count(DISTINCT et_date) FROM read_parquet('{Q}') WHERE side='yes'").fetchone()[0]
(WORK / 'f3_audit.json').write_text(json.dumps(f3, indent=2, default=str))
log('F3 audit: ' + json.dumps({k:v for k,v in f3.items() if k!='dates'}, default=str))
con.close()
