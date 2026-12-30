"""Export compact point-in-time parquet datasets for Batch 22 NBA main-line prop GPU training.

Strictly excludes all rows on/after 2026-12-28 (holdout untouched).
Never touches protected live DBs.
"""
import os
import duckdb
import numpy as np
import pandas as pd

OUT_DIR = "research/runpod_gpu/batch22_build/data"
os.makedirs(OUT_DIR, exist_ok=True)

con = duckdb.connect()
con.execute("SET memory_limit='1400MB'; SET threads=2;")

print("[1/4] Building multi-book market microstructure from prop_lines_raw...")
con.execute("""
CREATE TEMP TABLE raw_props AS
SELECT *, CAST(slate_date_et AS DATE) AS slate
FROM 'research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet'
WHERE is_pregame AND hours_before_commence >= 0 AND CAST(slate_date_et AS DATE) < DATE '2026-12-28'
""")

con.execute("""
CREATE TEMP TABLE close_book AS
SELECT * FROM raw_props
QUALIFY row_number() OVER (PARTITION BY event_id, book, market, player, line ORDER BY snapshot_ts DESC) = 1
""")

con.execute("""
CREATE TEMP TABLE open_book AS
SELECT * FROM raw_props
QUALIFY row_number() OVER (PARTITION BY event_id, book, market, player, line ORDER BY snapshot_ts ASC) = 1
""")

con.execute("""
CREATE TEMP TABLE snap_counts AS
SELECT event_id, market, player,
       count(DISTINCT snapshot_ts) AS n_snaps,
       max(hours_before_commence) AS open_hours_before,
       min(hours_before_commence) AS close_hours_before
FROM raw_props
GROUP BY 1, 2, 3
""")

con.execute("""
CREATE TEMP TABLE mkt_micro AS
SELECT
  c.event_id, c.market, c.player,
  stddev_samp(c.over_fair_novig) AS p_over_std,
  max(c.over_fair_novig) - min(c.over_fair_novig) AS p_over_range,
  median(c.over_fair_novig) - avg(c.over_fair_novig) AS p_over_skew,
  stddev_samp(c.line) AS line_std,
  max(c.line) - min(c.line) AS line_range,
  count(DISTINCT c.line) AS n_distinct_lines,
  avg(c.vig) AS avg_vig,
  min(c.vig) AS min_vig,
  avg(CASE WHEN c.book IN ('betonlineag', 'fanduel', 'draftkings') THEN c.over_fair_novig END) AS p_over_sharp,
  avg(CASE WHEN c.book IN ('bovada', 'betmgm', 'williamhill_us', 'betrivers') THEN c.over_fair_novig END) AS p_over_soft,
  avg(CASE WHEN c.book = 'fanduel' THEN c.over_fair_novig END) - avg(CASE WHEN c.book = 'draftkings' THEN c.over_fair_novig END) AS p_fd_minus_dk,
  avg(CASE WHEN c.book = 'betonlineag' THEN c.over_fair_novig END) - avg(c.over_fair_novig) AS p_bol_minus_mean,
  avg(c.over_fair_novig - o.over_fair_novig) AS p_move_mean,
  max(abs(c.over_fair_novig - o.over_fair_novig)) AS p_move_max_abs,
  avg(o.line - c.line) AS line_move_mean,
  any_value(s.n_snaps) AS n_snaps,
  any_value(s.open_hours_before) AS open_hours_before,
  any_value(s.close_hours_before) AS close_hours_before
FROM close_book c
LEFT JOIN open_book o USING (event_id, book, market, player, line)
LEFT JOIN snap_counts s USING (event_id, market, player)
GROUP BY 1, 2, 3
""")

print("[2/4] Building player rolling box-score features & minutes training dataset (seasons 2021-2026)...")
con.execute("""
CREATE TEMP TABLE pbox_all AS
SELECT
  CAST(game_id AS VARCHAR) AS game_id,
  CAST(athlete_id AS VARCHAR) AS athlete_id,
  CAST(game_date AS DATE) AS game_date,
  CAST(season AS INT) AS season,
  team_abbreviation AS team_abbr,
  lower(CAST(home_away AS VARCHAR)) AS home_away,
  COALESCE(CAST(starter AS INT), 0) AS starter_int,
  CAST(minutes AS DOUBLE) AS minutes,
  CAST(points AS DOUBLE) AS points,
  CAST(rebounds AS DOUBLE) AS rebounds,
  CAST(assists AS DOUBLE) AS assists,
  CAST(three_point_field_goals_made AS DOUBLE) AS threes,
  CAST(field_goals_made AS DOUBLE) AS fgm,
  CAST(field_goals_attempted AS DOUBLE) AS fga,
  CAST(three_point_field_goals_attempted AS DOUBLE) AS fg3a,
  CAST(free_throws_made AS DOUBLE) AS ftm,
  CAST(free_throws_attempted AS DOUBLE) AS fta,
  CAST(offensive_rebounds AS DOUBLE) AS oreb,
  CAST(defensive_rebounds AS DOUBLE) AS dreb,
  CAST(steals AS DOUBLE) AS steals,
  CAST(blocks AS DOUBLE) AS blocks,
  CAST(turnovers AS DOUBLE) AS tov,
  CAST(fouls AS DOUBLE) AS fouls,
  CAST(plus_minus AS DOUBLE) AS plus_minus,
  COALESCE(athlete_position_abbreviation, 'UNK') AS pos_abbr
FROM read_parquet('data/lake/sport=nba/table=player_box/season=*/part.parquet', hive_partitioning=true)
WHERE season BETWEEN 2020 AND 2026
  AND CAST(game_date AS DATE) < DATE '2026-12-28'
  AND COALESCE(did_not_play, false) = false
  AND COALESCE(minutes, 0) > 0
""")

# Gold team features (strictly pregame lagged, verified games_played_prior=0 -> NaN)
con.execute("""
CREATE TEMP TABLE gteam AS
SELECT
  CAST(game_id AS VARCHAR) AS game_id,
  team_abbr,
  opp_team_abbr,
  CAST(is_home AS INT) AS tf_is_home,
  CAST(rest_days AS DOUBLE) AS tf_rest_days,
  CAST(is_b2b AS INT) AS tf_is_b2b,
  CAST(games_played_prior AS DOUBLE) AS tf_gp_prior,
  CAST(l5_off_rtg AS DOUBLE) AS own_l5_off,
  CAST(l5_def_rtg AS DOUBLE) AS own_l5_def,
  CAST(l5_pace AS DOUBLE) AS own_l5_pace,
  CAST(l5_efg_pct AS DOUBLE) AS own_l5_efg,
  CAST(l5_margin AS DOUBLE) AS own_l5_margin,
  CAST(l10_off_rtg AS DOUBLE) AS own_l10_off,
  CAST(l10_def_rtg AS DOUBLE) AS own_l10_def,
  CAST(l10_pace AS DOUBLE) AS own_l10_pace,
  CAST(l10_efg_pct AS DOUBLE) AS own_l10_efg,
  CAST(l10_fg3a_rate AS DOUBLE) AS own_l10_fg3a_rate,
  CAST(l10_tov_pct AS DOUBLE) AS own_l10_tov_pct,
  CAST(l10_orb_pct AS DOUBLE) AS own_l10_orb_pct,
  CAST(l10_ft_rate AS DOUBLE) AS own_l10_ft_rate,
  CAST(l10_pip AS DOUBLE) AS own_l10_pip,
  CAST(l10_margin AS DOUBLE) AS own_l10_margin,
  CAST(l20_off_rtg AS DOUBLE) AS own_l20_off,
  CAST(l20_def_rtg AS DOUBLE) AS own_l20_def,
  CAST(l20_pace AS DOUBLE) AS own_l20_pace
FROM 'data/lake/layer=gold/sport=nba/table=team_features/part.parquet'
WHERE season BETWEEN 2020 AND 2026
  AND CAST(game_date AS DATE) < DATE '2026-12-28'
""")

con.execute("""
CREATE TEMP TABLE gteam_matchup AS
SELECT
  a.*,
  b.own_l5_off AS opp_l5_off,
  b.own_l5_def AS opp_l5_def,
  b.own_l5_pace AS opp_l5_pace,
  b.own_l5_efg AS opp_l5_efg,
  b.own_l5_margin AS opp_l5_margin,
  b.own_l10_off AS opp_l10_off,
  b.own_l10_def AS opp_l10_def,
  b.own_l10_pace AS opp_l10_pace,
  b.own_l10_efg AS opp_l10_efg,
  b.own_l10_fg3a_rate AS opp_l10_fg3a_rate,
  b.own_l10_tov_pct AS opp_l10_tov_pct,
  b.own_l10_orb_pct AS opp_l10_orb_pct,
  b.own_l10_ft_rate AS opp_l10_ft_rate,
  b.own_l10_pip AS opp_l10_pip,
  b.own_l10_margin AS opp_l10_margin,
  b.own_l20_off AS opp_l20_off,
  b.own_l20_def AS opp_l20_def,
  b.own_l20_pace AS opp_l20_pace,
  b.tf_rest_days AS opp_rest_days,
  b.tf_is_b2b AS opp_is_b2b
FROM gteam a
LEFT JOIN gteam b ON a.game_id = b.game_id AND a.opp_team_abbr = b.team_abbr
""")

# Rolling strictly-prior player stats across all games 2020-2026
con.execute("""
CREATE TEMP TABLE pbox_roll AS
SELECT
  game_id, athlete_id, game_date, season, team_abbr, home_away, starter_int, pos_abbr,
  minutes AS target_minutes,
  points, rebounds, assists, threes,
  -- prior game gaps
  date_diff('day', lag(game_date, 1) OVER wp, game_date) AS days_since_prev,
  lag(minutes, 1) OVER wp AS prev1_min,
  lag(minutes, 2) OVER wp AS prev2_min,
  lag(starter_int, 1) OVER wp AS prev1_starter,
  -- rolling minutes
  avg(minutes) OVER w3 AS r_min3,
  avg(minutes) OVER w5 AS r_min5,
  avg(minutes) OVER w10 AS r_min10,
  avg(minutes) OVER w20 AS r_min20,
  stddev_samp(minutes) OVER w10 AS r_min_sd10,
  min(minutes) OVER w5 AS r_min_floor5,
  max(minutes) OVER w5 AS r_min_ceil5,
  avg(starter_int) OVER w5 AS r_start5,
  avg(starter_int) OVER w20 AS r_start20,
  count(*) OVER w20 AS r_n20,
  count(*) OVER ws AS r_n_season,
  -- rolling stats (5g, 10g, 20g, season-to-date)
  avg(points) OVER w5 AS r_pts5, avg(points) OVER w20 AS r_pts20, avg(points) OVER ws AS r_pts_szn,
  avg(rebounds) OVER w5 AS r_reb5, avg(rebounds) OVER w20 AS r_reb20, avg(rebounds) OVER ws AS r_reb_szn,
  avg(assists) OVER w5 AS r_ast5, avg(assists) OVER w20 AS r_ast20, avg(assists) OVER ws AS r_ast_szn,
  avg(threes) OVER w5 AS r_thr5, avg(threes) OVER w20 AS r_thr20, avg(threes) OVER ws AS r_thr_szn,
  -- per-minute rates (10g & 20g)
  sum(points) OVER w10 / nullif(sum(minutes) OVER w10, 0) AS r_pts_pm10,
  sum(rebounds) OVER w10 / nullif(sum(minutes) OVER w10, 0) AS r_reb_pm10,
  sum(assists) OVER w10 / nullif(sum(minutes) OVER w10, 0) AS r_ast_pm10,
  sum(threes) OVER w10 / nullif(sum(minutes) OVER w10, 0) AS r_thr_pm10,
  sum(points) OVER w20 / nullif(sum(minutes) OVER w20, 0) AS r_pts_pm20,
  sum(rebounds) OVER w20 / nullif(sum(minutes) OVER w20, 0) AS r_reb_pm20,
  sum(assists) OVER w20 / nullif(sum(minutes) OVER w20, 0) AS r_ast_pm20,
  sum(threes) OVER w20 / nullif(sum(minutes) OVER w20, 0) AS r_thr_pm20,
  -- usage, volume, efficiency, fouls
  avg(fga) OVER w10 AS r_fga10,
  avg(fg3a) OVER w10 AS r_fg3a10,
  avg(fta) OVER w10 AS r_fta10,
  avg(oreb) OVER w10 AS r_oreb10,
  avg(dreb) OVER w10 AS r_dreb10,
  avg(tov) OVER w10 AS r_tov10,
  avg(fouls) OVER w10 AS r_fouls10,
  avg(plus_minus) OVER w10 AS r_pm10,
  sum(fga + 0.44 * fta + tov) OVER w10 / nullif(sum(minutes) OVER w10, 0) AS r_usg_pm10,
  sum(fga + 0.44 * fta + tov) OVER w5 / nullif(sum(minutes) OVER w5, 0) AS r_usg_pm5,
  sum(points) OVER w10 / nullif(2.0 * sum(fga + 0.44 * fta) OVER w10, 0) AS r_ts10,
  sum(threes) OVER w10 / nullif(sum(fg3a) OVER w10, 0) AS r_fg3pct10,
  sum(fouls) OVER w10 / nullif(sum(minutes) OVER w10, 0) AS r_fouls_pm10
FROM pbox_all
WINDOW
  wp AS (PARTITION BY athlete_id ORDER BY game_date, game_id),
  w3 AS (PARTITION BY athlete_id ORDER BY game_date, game_id ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING),
  w5 AS (PARTITION BY athlete_id ORDER BY game_date, game_id ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING),
  w10 AS (PARTITION BY athlete_id ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING),
  w20 AS (PARTITION BY athlete_id ORDER BY game_date, game_id ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING),
  ws AS (PARTITION BY athlete_id, season ORDER BY game_date, game_id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)
""")

# Export minutes_train.parquet (seasons 2021-2026, strictly < 2026-12-28)
con.execute(f"""
COPY (
SELECT
  p.game_id, p.athlete_id, p.game_date, p.season, p.team_abbr,
  CASE WHEN p.home_away = 'home' THEN 1 ELSE 0 END AS is_home,
  p.pos_abbr,
  p.target_minutes,
  p.days_since_prev, p.prev1_min, p.prev2_min, p.prev1_starter,
  p.r_min3, p.r_min5, p.r_min10, p.r_min20, p.r_min_sd10, p.r_min_floor5, p.r_min_ceil5,
  p.r_start5, p.r_start20, p.r_n20, p.r_n_season,
  p.r_usg_pm10, p.r_fouls_pm10, p.r_pm10, p.r_fga10,
  g.tf_rest_days, g.tf_is_b2b, g.tf_gp_prior,
  g.own_l10_off, g.own_l10_def, g.own_l10_pace, g.own_l10_margin,
  g.opp_l10_off, g.opp_l10_def, g.opp_l10_pace, g.opp_l10_margin,
  g.opp_rest_days, g.opp_is_b2b,
  (g.own_l10_off - g.own_l10_def) - (g.opp_l10_off - g.opp_l10_def) AS net_rtg_diff,
  abs((g.own_l10_off - g.own_l10_def) - (g.opp_l10_off - g.opp_l10_def)) AS abs_net_rtg_diff
FROM pbox_roll p
LEFT JOIN gteam_matchup g ON p.game_id = g.game_id AND p.team_abbr = g.team_abbr
WHERE p.season BETWEEN 2021 AND 2026 AND p.r_n20 >= 3
) TO '{OUT_DIR}/minutes_train.parquet' (FORMAT PARQUET)
""")
print("minutes_train rows:", con.execute(f"SELECT count(*), min(game_date), max(game_date) FROM '{OUT_DIR}/minutes_train.parquet'").fetchone())

print("[3/4] Joining prior-season shot locations + team injuries + gold team features onto prop_features...")
# Prior-season shot locations (season S-1 -> joined to season S, strictly point-in-time!)
con.execute("""
CREATE TEMP TABLE prior_pshot AS
SELECT
  CAST(season AS INT) + 1 AS target_season,
  lower(regexp_replace(regexp_replace(strip_accents(player_name), '[^A-Za-z ]', '', 'g'), '\b(jr|sr|ii|iii|iv)\b', '', 'g')) AS pname_norm,
  avg(restricted_area_fga) AS ps_ra_fga,
  avg(restricted_area_fg_pct) AS ps_ra_fgp,
  avg(in_the_paint_non_ra_fga) AS ps_paint_fga,
  avg(mid_range_fga) AS ps_mid_fga,
  avg(corner_3_fga) AS ps_c3_fga,
  avg(corner_3_fg_pct) AS ps_c3_fgp,
  avg(above_the_break_3_fga) AS ps_atb3_fga,
  avg(above_the_break_3_fg_pct) AS ps_atb3_fgp
FROM read_parquet('data/lake/sport=nba/table=player_shot_locations/season=*/part.parquet', hive_partitioning=true)
WHERE season BETWEEN 2023 AND 2025 AND per_mode = 'PerGame'
GROUP BY 1, 2
""")

# Injury report team-level counts on slate date (strictly pregame report)
con.execute("""
CREATE TEMP TABLE inj_dedup AS
SELECT CAST(game_date AS DATE) AS game_date, CAST(pid AS VARCHAR) AS pid, status
FROM 'research/freebuff_runs/fbq795_work/injury_hist.parquet'
WHERE CAST(game_date AS DATE) < DATE '2026-12-28'
QUALIFY row_number() OVER (PARTITION BY game_date, pid ORDER BY report_utc DESC) = 1
""")

con.execute(f"""
COPY (
SELECT
  pf.*,
  -- multi-book market microstructure
  mm.p_over_std, mm.p_over_range, mm.p_over_skew,
  mm.line_std, mm.line_range, mm.n_distinct_lines,
  mm.avg_vig, mm.min_vig,
  mm.p_over_sharp, mm.p_over_soft,
  (mm.p_over_sharp - mm.p_over_soft) AS p_sharp_minus_soft,
  mm.p_fd_minus_dk, mm.p_bol_minus_mean,
  mm.p_move_mean, mm.p_move_max_abs, mm.line_move_mean,
  mm.n_snaps, mm.open_hours_before, mm.close_hours_before,
  -- rolling player box-score features
  pr.pos_abbr, pr.days_since_prev, pr.prev1_min, pr.prev2_min, pr.prev1_starter,
  pr.r_min5, pr.r_min20, pr.r_min_sd10, pr.r_min_floor5, pr.r_min_ceil5,
  pr.r_start5, pr.r_start20, pr.r_n20, pr.r_n_season,
  pr.r_pts5, pr.r_pts20, pr.r_pts_szn,
  pr.r_reb5, pr.r_reb20, pr.r_reb_szn,
  pr.r_ast5, pr.r_ast20, pr.r_ast_szn,
  pr.r_thr5, pr.r_thr20, pr.r_thr_szn,
  pr.r_pts_pm10, pr.r_reb_pm10, pr.r_ast_pm10, pr.r_thr_pm10,
  pr.r_pts_pm20, pr.r_reb_pm20, pr.r_ast_pm20, pr.r_thr_pm20,
  pr.r_fga10, pr.r_fg3a10, pr.r_fta10, pr.r_oreb10, pr.r_dreb10,
  pr.r_tov10, pr.r_fouls10, pr.r_pm10,
  pr.r_usg_pm10, pr.r_usg_pm5, pr.r_ts10, pr.r_fg3pct10, pr.r_fouls_pm10,
  -- gold team matchup features
  gm.opp_team_abbr, gm.tf_gp_prior,
  gm.own_l5_off, gm.own_l5_def, gm.own_l5_pace, gm.own_l5_efg, gm.own_l5_margin,
  gm.own_l10_off, gm.own_l10_def, gm.own_l10_pace, gm.own_l10_efg,
  gm.own_l10_fg3a_rate, gm.own_l10_tov_pct, gm.own_l10_orb_pct, gm.own_l10_ft_rate, gm.own_l10_pip, gm.own_l10_margin,
  gm.own_l20_off, gm.own_l20_def, gm.own_l20_pace,
  gm.opp_l5_off, gm.opp_l5_def, gm.opp_l5_pace, gm.opp_l5_efg, gm.opp_l5_margin,
  gm.opp_l10_off, gm.opp_l10_def, gm.opp_l10_pace, gm.opp_l10_efg,
  gm.opp_l10_fg3a_rate, gm.opp_l10_tov_pct, gm.opp_l10_orb_pct, gm.opp_l10_ft_rate, gm.opp_l10_pip, gm.opp_l10_margin,
  gm.opp_l20_off, gm.opp_l20_def, gm.opp_l20_pace,
  gm.opp_rest_days, gm.opp_is_b2b,
  -- prior-season player shot profile
  ps.ps_ra_fga, ps.ps_ra_fgp, ps.ps_paint_fga, ps.ps_mid_fga,
  ps.ps_c3_fga, ps.ps_c3_fgp, ps.ps_atb3_fga, ps.ps_atb3_fgp
FROM 'research/creative/nba_mainline/prop_features.parquet' pf
LEFT JOIN mkt_micro mm ON pf.event_id = mm.event_id AND pf.market = mm.market AND pf.player = mm.player
LEFT JOIN pbox_roll pr ON CAST(pf.athlete_id AS VARCHAR) = pr.athlete_id AND CAST(pf.game_id AS VARCHAR) = pr.game_id
LEFT JOIN gteam_matchup gm ON CAST(pf.game_id AS VARCHAR) = gm.game_id AND pf.team_abbreviation = gm.team_abbr
LEFT JOIN prior_pshot ps
  ON ps.target_season = CAST(pf.season AS INT)
 AND trim(regexp_replace(ps.pname_norm, '\s+', ' ', 'g')) = trim(regexp_replace(lower(regexp_replace(regexp_replace(strip_accents(pf.player), '[^A-Za-z ]', '', 'g'), '\b(jr|sr|ii|iii|iv)\b', '', 'g')), '\s+', ' ', 'g'))
WHERE CAST(pf.slate AS DATE) < DATE '2026-12-28'
) TO '{OUT_DIR}/prop_dataset.parquet' (FORMAT PARQUET)
""")

print("[4/4] Exporting player game-log history (2023-2026) for PyTorch Transformer sequences...")
# Export compact player_box_seq.parquet (only players appearing in prop_dataset, seasons 2023-2026, strictly < 2026-12-28)
con.execute(f"""
COPY (
SELECT
  p.athlete_id, p.game_id, p.game_date, p.season,
  CASE WHEN p.home_away = 'home' THEN 1 ELSE 0 END AS is_home,
  p.starter_int AS starter,
  p.minutes, p.points, p.rebounds, p.assists, p.threes,
  p.fga, p.fg3a, p.fta, p.oreb, p.dreb, p.tov, p.fouls, p.plus_minus,
  COALESCE(gm.own_l10_pace, 99.0) AS own_pace,
  COALESCE(gm.opp_l10_def, 113.0) AS opp_def,
  COALESCE(gm.opp_l10_pace, 99.0) AS opp_pace
FROM pbox_all p
LEFT JOIN gteam_matchup gm ON p.game_id = gm.game_id AND p.team_abbr = gm.team_abbr
WHERE p.season BETWEEN 2023 AND 2026
  AND p.athlete_id IN (SELECT DISTINCT CAST(athlete_id AS VARCHAR) FROM '{OUT_DIR}/prop_dataset.parquet')
ORDER BY p.athlete_id, p.game_date, p.game_id
) TO '{OUT_DIR}/player_box_seq.parquet' (FORMAT PARQUET)
""")

# Verification assertions
df_check = con.execute(f"""
SELECT
  season,
  count(*) AS n_all,
  sum((coalesce(n10, 0) >= 5)::int) AS n_eval,
  min(slate) AS min_slate,
  max(slate) AS max_slate,
  round(avg(CASE WHEN coalesce(n10,0)>=5 THEN fav_hit::int END), 4) AS fav_acc,
  round(avg((p_over_std IS NOT NULL)::int), 3) AS mm_cov,
  round(avg((own_l10_off IS NOT NULL)::int), 3) AS gold_cov,
  round(avg((r_usg_pm10 IS NOT NULL)::int), 3) AS roll_cov,
  round(avg((ps_atb3_fga IS NOT NULL)::int), 3) AS shot_cov
FROM '{OUT_DIR}/prop_dataset.parquet'
GROUP BY 1 ORDER BY 1
""").df()
print("\n=== EXPORT VERIFICATION ===")
print(df_check.to_string(index=False))

max_d = con.execute(f"SELECT max(CAST(slate AS DATE)) FROM '{OUT_DIR}/prop_dataset.parquet'").fetchone()[0]
assert str(max_d) < "2026-12-28", f"HOLDOUT LEAK: max_slate={max_d}"
seq_cnt = con.execute(f"SELECT count(*), max(game_date) FROM '{OUT_DIR}/player_box_seq.parquet'").fetchone()
assert str(seq_cnt[1]) < "2026-12-28", f"HOLDOUT LEAK in seq: {seq_cnt[1]}"
print(f"player_box_seq: {seq_cnt[0]:,} rows, max_date={seq_cnt[1]}")

for fn in ["prop_dataset.parquet", "minutes_train.parquet", "player_box_seq.parquet"]:
    sz = os.path.getsize(f"{OUT_DIR}/{fn}") / (1024 * 1024)
    print(f"  {fn}: {sz:.2f} MB")
print("ALL EXPORTS VERIFIED CLEAN.")
