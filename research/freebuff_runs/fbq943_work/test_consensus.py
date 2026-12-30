import duckdb, time
t0=time.time()
con=duckdb.connect(); con.execute("SET threads=1; SET memory_limit='450MB'; SET temp_directory='/tmp/fbq943_tmp'")
sp='nba'; path='data/odds_api_historical/game_snapshots/sport=nba/*.parquet'
q=f"""
COPY (
WITH raw AS (
  SELECT event_id, snapshot_ts, cast(snapshot_ts AS TIMESTAMPTZ) sts, cast(commence_time AS TIMESTAMPTZ) cts,
         commence_time, home_team, away_team, lower(bookmaker) book, market, outcome, point, price
  FROM read_parquet('/workspace/master-betting/{path}', union_by_name=true)
  WHERE commence_time >= '2024-10-01' AND commence_time < '2026-09-01'
    AND market IN ('h2h','totals')
),
imp AS (
  SELECT *, CASE WHEN price > 0 THEN 100.0/(price+100.0) ELSE -price/(-price+100.0) END imp
  FROM raw WHERE price IS NOT NULL AND price <> 0
),
h2hb AS (
  SELECT event_id, snapshot_ts, sts, cts, commence_time, home_team, away_team, book,
         max(CASE WHEN outcome=home_team THEN imp END) ih,
         max(CASE WHEN outcome=away_team THEN imp END) ia
  FROM imp WHERE market='h2h' GROUP BY 1,2,3,4,5,6,7,8
),
h2h AS (
  SELECT event_id, snapshot_ts, sts, min(cts) cts, any_value(commence_time) commence_time, any_value(home_team) home_team,
         any_value(away_team) away_team,
         median(ih/(ih+ia)) AS home_prob_all, median(CASE WHEN book='pinnacle' THEN ih/(ih+ia) END) AS home_prob_pin,
         count(DISTINCT CASE WHEN ih IS NOT NULL AND ia IS NOT NULL AND ih>0 AND ia>0 THEN book END) nbooks_h2h
  FROM h2hb WHERE ih IS NOT NULL AND ia IS NOT NULL AND ih>0 AND ia>0 GROUP BY 1,2,3
),
totb AS (
  SELECT event_id, snapshot_ts, sts, cts, commence_time, book, point,
         max(CASE WHEN lower(outcome)='over' THEN imp END) io,
         max(CASE WHEN lower(outcome)='under' THEN imp END) iu
  FROM imp WHERE market='totals' GROUP BY 1,2,3,4,5,6,7
),
tot AS (
  SELECT event_id, snapshot_ts, sts, min(cts) cts, any_value(commence_time) commence_time,
         median(point) AS tot_line_all, median(io/(io+iu)) AS over_prob_all,
         median(CASE WHEN book='pinnacle' THEN point END) AS tot_line_pin,
         median(CASE WHEN book='pinnacle' THEN io/(io+iu) END) AS over_prob_pin,
         stddev_samp(io/(io+iu)) AS over_prob_sd_all,
         count(DISTINCT CASE WHEN io IS NOT NULL AND iu IS NOT NULL AND io>0 AND iu>0 THEN book END) nbooks_tot
  FROM totb WHERE io IS NOT NULL AND iu IS NOT NULL AND io>0 AND iu>0 GROUP BY 1,2,3
),
ev AS (SELECT DISTINCT event_id, any_value(commence_time) comm, any_value(home_team) home_team, any_value(away_team) away_team FROM raw GROUP BY 1)
SELECT 'nba' sport, COALESCE(h.event_id,tot.event_id) event_id,
       COALESCE(h.snapshot_ts,tot.snapshot_ts) snapshot_ts, COALESCE(h.sts,tot.sts) sts,
       ev.comm commence_time, ev.home_team, ev.away_team,
       h.home_prob_all, h.home_prob_pin, tot.tot_line_all, tot.over_prob_all, tot.tot_line_pin, tot.over_prob_pin,
       tot.over_prob_sd_all, h.nbooks_h2h, tot.nbooks_tot
FROM h2h h FULL OUTER JOIN tot ON h.event_id=tot.event_id AND h.snapshot_ts=tot.snapshot_ts
LEFT JOIN ev ON ev.event_id=COALESCE(h.event_id,tot.event_id)
) TO '/workspace/master-betting/research/freebuff_runs/fbq943_work/test_consensus_nba.parquet' (FORMAT PARQUET)
"""
con.execute(q)
print('rows', con.execute("select count(*) from read_parquet('/workspace/master-betting/research/freebuff_runs/fbq943_work/test_consensus_nba.parquet')").fetchone(), 'elapsed', time.time()-t0, flush=True)
print(con.execute("select count(distinct event_id), min(sts), max(sts), avg(nbooks_h2h), avg(nbooks_tot) from read_parquet('/workspace/master-betting/research/freebuff_runs/fbq943_work/test_consensus_nba.parquet')").fetchall(), flush=True)
