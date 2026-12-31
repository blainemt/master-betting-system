#!/usr/bin/env python3
"""FBQ-1014 local prep: compact exported research inputs for Agent37 offload (streaming DuckDB, low RAM)."""
import glob, json, os
from pathlib import Path
from datetime import datetime, timezone
import duckdb

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/fbq1014_work'
WORK.mkdir(parents=True, exist_ok=True)
con = duckdb.connect()
con.execute("SET threads=1; SET memory_limit='160MB';")
con.execute(f"SET temp_directory='{WORK}/duck_tmp';")

def copy_q(sql, out):
    con.execute(f"COPY ({sql}) TO '{out}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    print("wrote", out, os.path.getsize(out))

# NHL player_box seasons 2022-2027
copy_q("""
SELECT season, game_id, game_date, team_abbrev AS team, player_id, player_name, sweater_number, position,
       goals, assists, points, shots_on_goal, toi, power_play_goals, blocked_shots, shifts
FROM read_parquet('/workspace/master-betting/data/lake/sport=nhl/table=player_box/season=*/part.parquet', hive_partitioning=1)
WHERE season BETWEEN 2022 AND 2027
""", WORK / 'nhl_player_box.parquet')

# NHL moneypuck team-level all situations
copy_q("""
SELECT season, gameId AS game_id, gameDate AS game_date_int, team, opposingTeam AS opponent,
       xGoalsFor, goalsFor, highDangerShotsFor, reboundsFor, shotsOnGoalFor,
       xGoalsAgainst, highDangerShotsAgainst, goalsAgainst
FROM read_parquet('/workspace/master-betting/data/lake/sport=nhl/table=moneypuck_games/season=*/part.parquet', hive_partitioning=1)
WHERE situation='all' AND position='Team Level' AND season BETWEEN 2022 AND 2027
""", WORK / 'nhl_moneypuck.parquet')

# fs_parlay_legs subset (real-vig book_contract NFL/NHL)
copy_q("""
SELECT sport, season, date, gid, player_key, market, side, line, ask, fair, hit, actual, price_source,
       f_mean, f_sd, f_z, f_prior_over, f_target_share, f_route, f_snap, f_wopr, f_ewm5_stat,
       f_ewm5_usage, f_toi, f_pp_toi, f_prior_miss, f_min_games, f_rest_days, f_b2b
FROM read_parquet('/workspace/master-betting/research/gb200_zero_miss/inputs/fs_parlay_legs.parquet')
WHERE sport IN ('NFL','NHL') AND price_source='book_contract'
""", WORK / 'fs_parlay_legs_subset.parquet')

# NFL opportunity
copy_q("""
SELECT game_id, game_date, season, week, player, team, opponent, position,
       targets, receptions, rec_yards, air_yards, red_zone_targets, carries, rush_yards,
       red_zone_carries, route_participation_proxy, team_pass_oe, team_xpass,
       target_share, air_yard_share, red_zone_share, team_pass_attempts, team_red_zone_plays
FROM read_parquet('/workspace/master-betting/research/feature_mart/pbp/nfl_opportunity.parquet')
WHERE game_date IS NOT NULL
""", WORK / 'nfl_opportunity.parquet')

# NFL plays neutral-script compact
copy_q("""
SELECT game_id, game_date, posteam AS team,
       SUM(CASE WHEN COALESCE(pass_attempt,false) THEN 1 ELSE 0 END) AS passes,
       SUM(CASE WHEN COALESCE(rush_attempt,false) THEN 1 ELSE 0 END) AS rushes
FROM read_parquet('/workspace/master-betting/research/feature_mart/pbp/nfl_plays.parquet')
WHERE posteam IS NOT NULL AND qtr <= 3 AND ABS(score_differential) <= 7
GROUP BY 1,2,3
""", WORK / 'nfl_neutral_plays.parquet')

# F3 KXNHLPTS side rows joined to settled results (ET date conversion mandatory)
ql_files = sorted(glob.glob(str(ROOT / 'research/model_continuous/quote_time_log/log/*.parquet')))
ql_paths = "['" + "','".join(ql_files) + "']"
copy_q(f"""
WITH q AS (
 SELECT snapshot_ts_utc, game_start_utc, game_date_pt, game_id, ticker, event_ticker, player, team, line,
        side, ask, bid, mid, minutes_to_tip, pregame, ask_valid, kalshi_title, yes_sub_title,
        CAST(timezone('America/New_York', game_start_utc::TIMESTAMPTZ) AS DATE) et_date,
        row_number() OVER (
          PARTITION BY ticker, side
          ORDER BY ABS(minutes_to_tip - 30.0) ASC, snapshot_ts_utc DESC
        ) rn
 FROM read_parquet({ql_paths}, union_by_name=true)
 WHERE series='KXNHLPTS' AND pregame=true AND ask_valid=true
   AND minutes_to_tip BETWEEN 5.0 AND 240.0
   AND ask IS NOT NULL AND bid IS NOT NULL AND ask > 0 AND ask < 1
   AND (ask - bid) <= 0.05 + 1e-9
),
r AS (
 SELECT ticker, any_value(result) AS result
 FROM read_json_auto('/workspace/master-betting/research/forward_tracker/results.jsonl')
 WHERE result IN ('yes','no') GROUP BY ticker
)
SELECT q.*, r.result
FROM q JOIN r ON q.ticker = r.ticker
WHERE q.rn = 1
  AND CAST(q.et_date AS VARCHAR) NOT IN ('2026-11-28','2026-11-29')
""", WORK / 'f3_kxnhlpts_side.parquet')

# Census JSON
def q(sql):
    df = con.execute(sql).df()
    return df.to_dict('records')

census = {}
census['nfl_games_seasons'] = q("""
 SELECT season, count(*) n, min(gameday) mn, max(gameday) mx
 FROM read_parquet('/workspace/master-betting/data/lake/sport=nfl/table=games/season=*/part.parquet', hive_partitioning=1)
 WHERE season >= 2022 GROUP BY 1 ORDER BY 1
""")
census['nfl_opportunity'] = q("""
 SELECT min(game_date) mn, max(game_date) mx, count(*) n, count(distinct game_id) games, count(distinct season) seasons
 FROM read_parquet('/workspace/master-betting/research/feature_mart/pbp/nfl_opportunity.parquet')
""")[0]
census['nfl_plays'] = q("""
 SELECT min(game_date) mn, max(game_date) mx, count(*) n, count(distinct game_id) games
 FROM read_parquet('/workspace/master-betting/research/feature_mart/pbp/nfl_plays.parquet')
""")[0]
census['nhl_box'] = q("""
 SELECT season, count(*) n, count(distinct game_id) games, min(game_date) mn, max(game_date) mx
 FROM read_parquet('/workspace/master-betting/data/lake/sport=nhl/table=player_box/season=*/part.parquet', hive_partitioning=1)
 WHERE season BETWEEN 2022 AND 2027 GROUP BY 1 ORDER BY 1
""")
census['nhl_moneypuck'] = q("""
 SELECT season, count(*) n, min(gameDate) mn, max(gameDate) mx
 FROM read_parquet('/workspace/master-betting/data/lake/sport=nhl/table=moneypuck_games/season=*/part.parquet', hive_partitioning=1)
 WHERE season BETWEEN 2022 AND 2027 AND situation='all' GROUP BY 1 ORDER BY 1
""")
census['fs_legs_real_vig'] = q("""
 SELECT sport, market, price_source, count(*) n, count(distinct date) dates, min(date) mn, max(date) mx,
        avg(ask-fair) avg_ask_minus_fair, avg(CASE WHEN ask-fair<=0.05 THEN 1 ELSE 0 END) frac_spread_le_05
 FROM read_parquet('/workspace/master-betting/research/gb200_zero_miss/inputs/fs_parlay_legs.parquet')
 WHERE sport IN ('NFL','NHL') AND price_source='book_contract'
 GROUP BY 1,2,3 ORDER BY 1,2
""")
census['prop_lines'] = q("""
 SELECT sport, count(*) n, count(distinct slate_date_et) dates, min(slate_date_et) mn, max(slate_date_et) mx
 FROM read_parquet('/workspace/master-betting/research/feature_mart/prop_lines/sport=*/part-0.parquet', hive_partitioning=1)
 GROUP BY 1 ORDER BY 1
""")
census['paid_feeds_pit'] = q("""
 SELECT 'evolving_hockey' src, min(as_of_date) mn, max(as_of_date) mx, count(*) n
 FROM read_parquet('/workspace/master-betting/data/lake/layer=gold/paid_feeds/evolving_hockey_pit.parquet')
 UNION ALL
 SELECT 'pff', min(as_of_date), max(as_of_date), count(*)
 FROM read_parquet('/workspace/master-betting/data/lake/layer=gold/paid_feeds/pff_pit.parquet')
""")
f3_audit = q(f"""
WITH q AS (
 SELECT DISTINCT ticker, sport, min(game_start_utc) gsu
 FROM read_parquet({ql_paths}, union_by_name=true) WHERE pregame=true GROUP BY ticker, sport
), j AS (
 SELECT q.ticker, q.sport, r.result,
        CAST(timezone('America/New_York', q.gsu::TIMESTAMPTZ) AS DATE) et_date
 FROM q JOIN read_json_auto('/workspace/master-betting/research/forward_tracker/results.jsonl') r ON q.ticker=r.ticker
 WHERE r.result IN ('yes','no')
)
SELECT count(*) legs, count(distinct et_date) dates, count(distinct sport) sports, min(et_date) mn, max(et_date) mx,
       count(DISTINCT CASE WHEN sport='NFL' THEN et_date END) nfl_dates,
       count(DISTINCT CASE WHEN sport='NHL' THEN et_date END) nhl_dates
FROM j
""")[0]
f3_audit['date_gate_15'] = bool(f3_audit['dates'] >= 15)
f3_audit['leg_gate_23k'] = bool(f3_audit['legs'] >= 23000)
f3_audit['passed'] = bool(f3_audit['date_gate_15'] and f3_audit['leg_gate_23k'])
f3_audit['quote_files'] = len(ql_files)
census['f3_full_coverage'] = f3_audit
# also per-sport F3 settled counts
census['f3_by_sport'] = q(f"""
WITH q AS (
 SELECT DISTINCT ticker, sport, min(game_start_utc) gsu
 FROM read_parquet({ql_paths}, union_by_name=true) WHERE pregame=true GROUP BY ticker, sport
), j AS (
 SELECT q.sport, r.result, CAST(timezone('America/New_York', q.gsu::TIMESTAMPTZ) AS DATE) et_date
 FROM q JOIN read_json_auto('/workspace/master-betting/research/forward_tracker/results.jsonl') r ON q.ticker=r.ticker
 WHERE r.result IN ('yes','no')
)
SELECT sport, count(*) legs, count(distinct et_date) dates FROM j GROUP BY 1 ORDER BY 1
""")
(WORK / 'prep_census.json').write_text(json.dumps(census, indent=2, default=str))
print("prep census keys", list(census.keys()))
print("f3 audit", f3_audit)
print("DONE PREP", WORK)
