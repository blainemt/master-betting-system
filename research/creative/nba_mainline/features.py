"""Attach pregame features to NBA prop main-line groups."""
import duckdb
con = duckdb.connect(); con.execute("SET memory_limit='1200MB'; SET threads=2;")
con.execute("""
CREATE TABLE pf AS SELECT * FROM 'research/creative/nba_mainline/pf_slim.parquet'
""")
con.execute("""
CREATE TABLE box AS
SELECT CAST(game_id AS VARCHAR) game_id, CAST(athlete_id AS VARCHAR) athlete_id, CAST(game_date AS DATE) game_date,
       minutes, points, rebounds, assists, three_point_field_goals_made threes, season
FROM read_parquet('data/lake/sport=nba/table=player_box/season=*/part.parquet', hive_partitioning=true)
WHERE season BETWEEN 2023 AND 2026 AND coalesce(minutes,0) > 0
""")
# rolling prior form, strictly before the game
con.execute("""
CREATE TABLE form AS
SELECT game_id, athlete_id,
  avg(points) OVER w10 AS pts10, avg(rebounds) OVER w10 AS reb10, avg(assists) OVER w10 AS ast10, avg(threes) OVER w10 AS thr10,
  stddev_samp(points) OVER w10 AS pts_sd, stddev_samp(rebounds) OVER w10 AS reb_sd, stddev_samp(assists) OVER w10 AS ast_sd, stddev_samp(threes) OVER w10 AS thr_sd,
  avg(minutes) OVER w10 AS min10,
  avg(minutes) OVER w3 AS min3,
  count(*) OVER w10 AS n10
FROM box
WINDOW w10 AS (PARTITION BY athlete_id ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING),
       w3 AS (PARTITION BY athlete_id ORDER BY game_date, game_id ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING)
""")
con.execute("""
CREATE TABLE inj AS
SELECT CAST(game_date AS DATE) game_date, CAST(pid AS VARCHAR) pid, status
FROM 'research/freebuff_runs/fbq795_work/injury_hist.parquet'
QUALIFY row_number() OVER (PARTITION BY game_date, pid ORDER BY report_utc DESC) = 1
""")
con.execute("""
COPY (
SELECT g.*,
  pf.min_ewm10, pf.prev_min, pf.vacated_min, pf.opp_vacated_min, pf.own_miss, pf.opp_miss,
  pf.crew_z, pf.rest_days, pf.travel_miles, pf.tz_shift, pf.b2b, pf.rest_adv,
  pf.t_pace, pf.ot_pace, pf.t_net_rtg, pf.ot_net_rtg, pf.t_def_rtg, pf.ot_def_rtg,
  pf.starter_now, pf.star, pf.first_back, pf.blowout_sens, pf.home, pf.n_prior,
  pf.dvp_posg_pts, pf.dvp_posg_reb, pf.dvp_posg_ast, pf.dvp_posg_tpm,
  f.pts10, f.reb10, f.ast10, f.thr10, f.pts_sd, f.reb_sd, f.ast_sd, f.thr_sd, f.min10, f.min3, f.n10,
  inj.status AS inj_status,
  (g.line_open - g.line) AS line_move_down,   -- positive if line dropped
  (g.p_over - g.p_over_open) AS p_move,
  CASE g.market WHEN 'player_points' THEN f.pts10 WHEN 'player_rebounds' THEN f.reb10
       WHEN 'player_assists' THEN f.ast10 WHEN 'player_threes' THEN f.thr10 END AS stat10,
  CASE g.market WHEN 'player_points' THEN f.pts_sd WHEN 'player_rebounds' THEN f.reb_sd
       WHEN 'player_assists' THEN f.ast_sd WHEN 'player_threes' THEN f.thr_sd END AS stat_sd
FROM 'research/creative/nba_mainline/prop_groups.parquet' g
LEFT JOIN pf ON CAST(pf.pid AS VARCHAR) = CAST(g.athlete_id AS VARCHAR) AND CAST(pf.gid AS VARCHAR) = CAST(g.game_id AS VARCHAR)
LEFT JOIN form f ON f.athlete_id = CAST(g.athlete_id AS VARCHAR) AND f.game_id = CAST(g.game_id AS VARCHAR)
LEFT JOIN inj ON inj.pid = CAST(g.athlete_id AS VARCHAR) AND inj.game_date = CAST(g.slate AS DATE)
) TO 'research/creative/nba_mainline/prop_features.parquet' (FORMAT PARQUET)
""")
print(con.execute("""
SELECT season, count(*) n,
 round(avg((min_ewm10 IS NOT NULL)::int),3) feat,
 round(avg((stat10 IS NOT NULL)::int),3) form,
 round(avg((inj_status IS NOT NULL)::int),3) inj,
 round(avg(fav_hit::int),4) acc
FROM 'research/creative/nba_mainline/prop_features.parquet' GROUP BY 1 ORDER BY 1
""").df().to_string())
print(con.execute("select inj_status, count(*) from 'research/creative/nba_mainline/prop_features.parquet' group by 1").df().to_string())
