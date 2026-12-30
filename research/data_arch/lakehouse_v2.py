#!/usr/bin/env python3
"""Lakehouse v2: Unified Partitioned Bronze/Silver/Gold Lake + PIT Feature Tables + Lineage.
Selected sports strictly separate: NBA, NCAAB, NFL, NHL, NCAAF, MLB.
Strict Point-in-Time (PIT) zero-lookahead on all Gold rolling features (ROWS BETWEEN N PRECEDING AND 1 PRECEDING).
Holdout window 2026-12-28..2027-02-25 tagged is_holdout=1 everywhere.
Never writes master.db / pm.db / snapshots.db.
"""
import datetime as dt, glob, hashlib, json, os, time
import duckdb

ROOT = "/workspace/master-betting"
LAKE = f"{ROOT}/data/lake"
CATALOG = f"{LAKE}/lake.duckdb"
LINEAGE_PATH = f"{LAKE}/lineage.json"
HOLDOUT_START = "2026-12-28"
HOLDOUT_END = "2027-02-25"
NOW_PT = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S PT")
NOW_UTC = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def materialize(con, layer, sport, table, sql, upstream, lineage_entries):
    t0 = time.time()
    out_dir = f"{LAKE}/layer={layer}/sport={sport}/table={table}"
    os.makedirs(out_dir, exist_ok=True)
    out_path = f"{out_dir}/part.parquet"
    tmp_path = out_path + ".tmp"
    con.execute(f"COPY ({sql}) TO '{tmp_path}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    os.replace(tmp_path, out_path)
    cnt = con.execute(f"SELECT COUNT(*) FROM read_parquet('{out_path}')").fetchone()[0]
    cols = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{out_path}')").fetchall()]
    s_min, s_max = (None, None)
    if "season" in cols:
        s_min, s_max = con.execute(f"SELECT MIN(season), MAX(season) FROM read_parquet('{out_path}')").fetchone()
    view_name = f"{layer}_{sport}_{table}"
    con.execute(f"CREATE OR REPLACE VIEW {view_name} AS SELECT * FROM read_parquet('{out_path}')")
    schema_hash = hashlib.sha256(",".join(cols).encode()).hexdigest()[:16]
    entry = {
        "view": view_name,
        "layer": layer,
        "sport": sport,
        "table": table,
        "path": out_path,
        "rows": int(cnt),
        "season_min": int(s_min) if s_min is not None else None,
        "season_max": int(s_max) if s_max is not None else None,
        "columns": len(cols),
        "schema_hash": schema_hash,
        "bytes": os.path.getsize(out_path),
        "sha256": sha256_file(out_path),
        "upstream": upstream,
        "pit_enforced": layer == "gold",
        "built_at_utc": NOW_UTC,
        "build_sec": round(time.time() - t0, 2),
    }
    lineage_entries.append(entry)
    print(f"  [{layer.upper()}] {view_name}: {cnt:,} rows ({s_min}-{s_max}) in {entry['build_sec']}s", flush=True)
    return entry

def register_bronze(con, lineage_entries):
    print("Registering all Bronze views...", flush=True)
    # Discover all sport=*/table=* directories under data/lake
    for sport_dir in sorted(glob.glob(f"{LAKE}/sport=*")):
        sport = os.path.basename(sport_dir).split("=", 1)[1]
        for tbl_dir in sorted(glob.glob(f"{sport_dir}/table=*")):
            table = os.path.basename(tbl_dir).split("=", 1)[1]
            files = sorted(glob.glob(f"{tbl_dir}/**/*.parquet", recursive=True))
            if not files:
                continue
            pat = f"{tbl_dir}/**/*.parquet"
            view_name = f"{sport}_{table}"
            con.execute(f"CREATE OR REPLACE VIEW {view_name} AS SELECT * FROM read_parquet('{pat}', hive_partitioning=true, union_by_name=true)")
            cnt = con.execute(f"SELECT COUNT(*) FROM {view_name}").fetchone()[0]
            cols = [r[0] for r in con.execute(f"DESCRIBE {view_name}").fetchall()]
            s_min, s_max = (None, None)
            if "season" in cols:
                try:
                    s_min, s_max = con.execute(f"SELECT MIN(CAST(season AS INTEGER)), MAX(CAST(season AS INTEGER)) FROM {view_name}").fetchone()
                except Exception:
                    pass
            lineage_entries.append({
                "view": view_name, "layer": "bronze", "sport": sport, "table": table,
                "path": pat, "rows": int(cnt),
                "season_min": int(s_min) if s_min is not None else None,
                "season_max": int(s_max) if s_max is not None else None,
                "columns": len(cols), "schema_hash": hashlib.sha256(",".join(cols).encode()).hexdigest()[:16],
                "bytes": sum(os.path.getsize(f) for f in files),
                "sha256": None, "upstream": ["external_ingest"], "pit_enforced": False,
                "built_at_utc": NOW_UTC, "build_sec": 0.0
            })

def main():
    t_start = time.time()
    con = duckdb.connect(CATALOG)
    lineage = []

    register_bronze(con, lineage)

    # =========================================================================
    # SILVER LAYER: Unified canonical per-sport schemas with PIT & holdout tags
    # =========================================================================
    print("\nBuilding Silver Canonical Layer...", flush=True)

    # 1. NBA Silver Team Games (2003-2027)
    materialize(con, "silver", "nba", "team_games", f"""
        WITH base AS (
            SELECT
                'nba' AS sport,
                CAST(season AS INTEGER) AS season,
                CAST(game_id AS BIGINT) AS game_id,
                CAST(game_date AS DATE) AS game_date,
                CAST(game_date_time AS VARCHAR) AS event_ts,
                CAST(team_id AS BIGINT) AS team_id,
                team_abbreviation AS team_abbr,
                team_display_name AS team_name,
                CASE WHEN LOWER(team_home_away) = 'home' THEN 1 ELSE 0 END AS is_home,
                TRY_CAST(team_score AS DOUBLE) AS pts,
                CASE WHEN team_winner THEN 1 ELSE 0 END AS win,
                TRY_CAST(field_goals_made AS DOUBLE) AS fgm,
                TRY_CAST(field_goals_attempted AS DOUBLE) AS fga,
                TRY_CAST(three_point_field_goals_made AS DOUBLE) AS fg3m,
                TRY_CAST(three_point_field_goals_attempted AS DOUBLE) AS fg3a,
                TRY_CAST(free_throws_made AS DOUBLE) AS ftm,
                TRY_CAST(free_throws_attempted AS DOUBLE) AS fta,
                TRY_CAST(offensive_rebounds AS DOUBLE) AS orb,
                TRY_CAST(defensive_rebounds AS DOUBLE) AS drb,
                TRY_CAST(assists AS DOUBLE) AS ast,
                TRY_CAST(steals AS DOUBLE) AS stl,
                TRY_CAST(blocks AS DOUBLE) AS blk,
                TRY_CAST(total_turnovers AS DOUBLE) AS tov,
                TRY_CAST(points_in_paint AS DOUBLE) AS pip,
                TRY_CAST(fast_break_points AS DOUBLE) AS fbp,
                CASE WHEN CAST(game_date AS VARCHAR) BETWEEN '{HOLDOUT_START}' AND '{HOLDOUT_END}' THEN 1 ELSE 0 END AS is_holdout,
                '{NOW_UTC}' AS ingested_at,
                'nba_team_box' AS source_id
            FROM nba_team_box
            WHERE game_id IS NOT NULL AND team_id IS NOT NULL
        ),
        dedup AS (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY game_id, team_id ORDER BY event_ts DESC) AS rn
            FROM base
        )
        SELECT a.* EXCLUDE (rn),
               b.team_id AS opp_team_id,
               b.team_abbr AS opp_team_abbr,
               b.pts AS opp_pts,
               b.fga AS opp_fga,
               b.orb AS opp_orb,
               b.drb AS opp_drb,
               b.tov AS opp_tov,
               b.fta AS opp_fta
        FROM dedup a
        LEFT JOIN dedup b ON a.game_id = b.game_id AND a.team_id <> b.team_id AND b.rn = 1
        WHERE a.rn = 1
    """, ["nba_team_box"], lineage)

    # 2. NCAAB Silver Team Games (2003-2027)
    materialize(con, "silver", "ncaab", "team_games", f"""
        WITH base AS (
            SELECT
                'ncaab' AS sport,
                CAST(season AS INTEGER) AS season,
                CAST(game_id AS BIGINT) AS game_id,
                CAST(game_date AS DATE) AS game_date,
                CAST(game_date_time AS VARCHAR) AS event_ts,
                CAST(team_id AS BIGINT) AS team_id,
                team_abbreviation AS team_abbr,
                team_display_name AS team_name,
                CASE WHEN LOWER(team_home_away) = 'home' THEN 1 ELSE 0 END AS is_home,
                TRY_CAST(team_score AS DOUBLE) AS pts,
                CASE WHEN team_winner THEN 1 ELSE 0 END AS win,
                TRY_CAST(field_goals_made AS DOUBLE) AS fgm,
                TRY_CAST(field_goals_attempted AS DOUBLE) AS fga,
                TRY_CAST(three_point_field_goals_made AS DOUBLE) AS fg3m,
                TRY_CAST(three_point_field_goals_attempted AS DOUBLE) AS fg3a,
                TRY_CAST(free_throws_made AS DOUBLE) AS ftm,
                TRY_CAST(free_throws_attempted AS DOUBLE) AS fta,
                TRY_CAST(offensive_rebounds AS DOUBLE) AS orb,
                TRY_CAST(defensive_rebounds AS DOUBLE) AS drb,
                TRY_CAST(total_turnovers AS DOUBLE) AS tov,
                CASE WHEN CAST(game_date AS VARCHAR) BETWEEN '{HOLDOUT_START}' AND '{HOLDOUT_END}' THEN 1 ELSE 0 END AS is_holdout,
                '{NOW_UTC}' AS ingested_at,
                'ncaab_team_box' AS source_id
            FROM ncaab_team_box
            WHERE game_id IS NOT NULL AND team_id IS NOT NULL
        ),
        dedup AS (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY game_id, team_id ORDER BY event_ts DESC) AS rn
            FROM base
        )
        SELECT a.* EXCLUDE (rn),
               b.team_id AS opp_team_id,
               b.team_abbr AS opp_team_abbr,
               b.pts AS opp_pts,
               b.fga AS opp_fga,
               b.orb AS opp_orb,
               b.drb AS opp_drb,
               b.tov AS opp_tov,
               b.fta AS opp_fta
        FROM dedup a
        LEFT JOIN dedup b ON a.game_id = b.game_id AND a.team_id <> b.team_id AND b.rn = 1
        WHERE a.rn = 1
    """, ["ncaab_team_box"], lineage)

    # 3. NFL Silver Team Games (1999-2026) — games + closing lines + EPA
    materialize(con, "silver", "nfl", "team_games", f"""
        WITH g_long AS (
            SELECT
                'nfl' AS sport, CAST(season AS INTEGER) AS season, CAST(week AS INTEGER) AS week,
                game_id, CAST(gameday AS DATE) AS game_date,
                home_team AS team_abbr, away_team AS opp_team_abbr, 1 AS is_home,
                TRY_CAST(home_score AS DOUBLE) AS pts, TRY_CAST(away_score AS DOUBLE) AS opp_pts,
                CASE WHEN home_score > away_score THEN 1 ELSE 0 END AS win,
                TRY_CAST(home_rest AS DOUBLE) AS rest_days,
                TRY_CAST(spread_line AS DOUBLE) AS closing_spread,
                TRY_CAST(total_line AS DOUBLE) AS closing_total,
                TRY_CAST(home_moneyline AS DOUBLE) AS closing_ml,
                CASE WHEN CAST(gameday AS VARCHAR) BETWEEN '{HOLDOUT_START}' AND '{HOLDOUT_END}' THEN 1 ELSE 0 END AS is_holdout
            FROM nfl_games WHERE home_score IS NOT NULL
            UNION ALL
            SELECT
                'nfl' AS sport, CAST(season AS INTEGER) AS season, CAST(week AS INTEGER) AS week,
                game_id, CAST(gameday AS DATE) AS game_date,
                away_team AS team_abbr, home_team AS opp_team_abbr, 0 AS is_home,
                TRY_CAST(away_score AS DOUBLE) AS pts, TRY_CAST(home_score AS DOUBLE) AS opp_pts,
                CASE WHEN away_score > home_score THEN 1 ELSE 0 END AS win,
                TRY_CAST(away_rest AS DOUBLE) AS rest_days,
                -TRY_CAST(spread_line AS DOUBLE) AS closing_spread,
                TRY_CAST(total_line AS DOUBLE) AS closing_total,
                TRY_CAST(away_moneyline AS DOUBLE) AS closing_ml,
                CASE WHEN CAST(gameday AS VARCHAR) BETWEEN '{HOLDOUT_START}' AND '{HOLDOUT_END}' THEN 1 ELSE 0 END AS is_holdout
            FROM nfl_games WHERE away_score IS NOT NULL
        ),
        epa AS (
            SELECT CAST(season AS INTEGER) AS season, CAST(week AS INTEGER) AS week, team AS team_abbr,
                   AVG(TRY_CAST(passing_epa AS DOUBLE)) AS passing_epa,
                   AVG(TRY_CAST(rushing_epa AS DOUBLE)) AS rushing_epa,
                   AVG(TRY_CAST(passing_cpoe AS DOUBLE)) AS passing_cpoe,
                   AVG(TRY_CAST(passing_yards AS DOUBLE)) AS passing_yards,
                   AVG(TRY_CAST(rushing_yards AS DOUBLE)) AS rushing_yards
            FROM nfl_team_stats_week
            GROUP BY 1, 2, 3
        )
        SELECT g.*, e.passing_epa, e.rushing_epa, e.passing_cpoe, e.passing_yards, e.rushing_yards,
               '{NOW_UTC}' AS ingested_at, 'nfl_games+nfl_team_stats_week' AS source_id
        FROM g_long g
        LEFT JOIN epa e ON g.season = e.season AND g.week = e.week AND g.team_abbr = e.team_abbr
    """, ["nfl_games", "nfl_team_stats_week"], lineage)

    # 4. NHL Silver Team Games (2008-2026) — MoneyPuck game-by-game (all situations + 5on5 xG)
    materialize(con, "silver", "nhl", "team_games", f"""
        WITH all_sit AS (
            SELECT
                'nhl' AS sport,
                CAST(season AS INTEGER) AS season,
                CAST(gameId AS BIGINT) AS game_id,
                STRPTIME(CAST(gameDate AS VARCHAR), '%Y%m%d')::DATE AS game_date,
                playerTeam AS team_abbr,
                opposingTeam AS opp_team_abbr,
                CASE WHEN UPPER(home_or_away) = 'HOME' THEN 1 ELSE 0 END AS is_home,
                TRY_CAST(goalsFor AS DOUBLE) AS goals_for,
                TRY_CAST(goalsAgainst AS DOUBLE) AS goals_against,
                CASE WHEN TRY_CAST(goalsFor AS DOUBLE) > TRY_CAST(goalsAgainst AS DOUBLE) THEN 1 ELSE 0 END AS win,
                TRY_CAST(xGoalsFor AS DOUBLE) AS xg_for,
                TRY_CAST(xGoalsAgainst AS DOUBLE) AS xg_against,
                TRY_CAST(xGoalsPercentage AS DOUBLE) AS xg_pct,
                TRY_CAST(corsiPercentage AS DOUBLE) AS corsi_pct,
                TRY_CAST(fenwickPercentage AS DOUBLE) AS fenwick_pct,
                TRY_CAST(shotsOnGoalFor AS DOUBLE) AS sog_for,
                TRY_CAST(shotsOnGoalAgainst AS DOUBLE) AS sog_against,
                TRY_CAST(highDangerShotsFor AS DOUBLE) AS hd_shots_for,
                TRY_CAST(highDangerShotsAgainst AS DOUBLE) AS hd_shots_against,
                ROW_NUMBER() OVER (PARTITION BY gameId, playerTeam ORDER BY iceTime DESC) AS rn
            FROM nhl_moneypuck_games
            WHERE situation = 'all'
        ),
        s5 AS (
            SELECT CAST(gameId AS BIGINT) AS game_id, playerTeam AS team_abbr,
                   AVG(TRY_CAST(xGoalsPercentage AS DOUBLE)) AS xg_pct_5v5,
                   AVG(TRY_CAST(corsiPercentage AS DOUBLE)) AS corsi_pct_5v5
            FROM nhl_moneypuck_games WHERE situation = '5on5'
            GROUP BY 1, 2
        )
        SELECT a.* EXCLUDE (rn), s5.xg_pct_5v5, s5.corsi_pct_5v5,
               CASE WHEN CAST(a.game_date AS VARCHAR) BETWEEN '{HOLDOUT_START}' AND '{HOLDOUT_END}' THEN 1 ELSE 0 END AS is_holdout,
               '{NOW_UTC}' AS ingested_at, 'nhl_moneypuck_games' AS source_id
        FROM all_sit a
        LEFT JOIN s5 ON a.game_id = s5.game_id AND a.team_abbr = s5.team_abbr
        WHERE a.rn = 1
    """, ["nhl_moneypuck_games"], lineage)

    # 5. NCAAF Silver Team Games (2001-2026)
    materialize(con, "silver", "ncaaf", "team_games", f"""
        WITH raw_g AS (
            SELECT
                'ncaaf' AS sport, CAST(season AS INTEGER) AS season, CAST(week AS INTEGER) AS week,
                CAST(game_id AS BIGINT) AS game_id, CAST(SUBSTR(CAST(start_date AS VARCHAR), 1, 10) AS DATE) AS game_date,
                CAST(home_id AS BIGINT) AS team_id, home_abbreviation AS team_abbr, home_team AS team_name,
                away_abbreviation AS opp_team_abbr, 1 AS is_home,
                CASE WHEN neutral_site THEN 1 ELSE 0 END AS neutral_site,
                CASE WHEN conference_game THEN 1 ELSE 0 END AS conference_game,
                TRY_CAST(home_points AS DOUBLE) AS pts, TRY_CAST(away_points AS DOUBLE) AS opp_pts,
                CASE WHEN home_winner THEN 1 ELSE 0 END AS win
            FROM ncaaf_schedule WHERE completed AND home_points IS NOT NULL AND away_points IS NOT NULL
            UNION ALL
            SELECT
                'ncaaf' AS sport, CAST(season AS INTEGER) AS season, CAST(week AS INTEGER) AS week,
                CAST(game_id AS BIGINT) AS game_id, CAST(SUBSTR(CAST(start_date AS VARCHAR), 1, 10) AS DATE) AS game_date,
                CAST(away_id AS BIGINT) AS team_id, away_abbreviation AS team_abbr, away_team AS team_name,
                home_abbreviation AS opp_team_abbr, 0 AS is_home,
                CASE WHEN neutral_site THEN 1 ELSE 0 END AS neutral_site,
                CASE WHEN conference_game THEN 1 ELSE 0 END AS conference_game,
                TRY_CAST(away_points AS DOUBLE) AS pts, TRY_CAST(home_points AS DOUBLE) AS opp_pts,
                CASE WHEN away_winner THEN 1 ELSE 0 END AS win
            FROM ncaaf_schedule WHERE completed AND home_points IS NOT NULL AND away_points IS NOT NULL
        ),
        dedup AS (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY game_id, team_id ORDER BY game_date DESC) AS rn FROM raw_g
        )
        SELECT * EXCLUDE (rn),
               CASE WHEN CAST(game_date AS VARCHAR) BETWEEN '{HOLDOUT_START}' AND '{HOLDOUT_END}' THEN 1 ELSE 0 END AS is_holdout,
               '{NOW_UTC}' AS ingested_at, 'ncaaf_schedule' AS source_id
        FROM dedup WHERE rn = 1
    """, ["ncaaf_schedule"], lineage)

    # 6. MLB Silver Team Games (2000-2025) from Retrosheet
    materialize(con, "silver", "mlb", "team_games", f"""
        WITH g_long AS (
            SELECT
                'mlb' AS sport, CAST(season AS INTEGER) AS season,
                CAST(date AS VARCHAR) || '_' || CAST(game_number AS VARCHAR) || '_' || home_team AS game_id,
                STRPTIME(CAST(date AS VARCHAR), '%Y%m%d')::DATE AS game_date,
                home_team AS team_abbr, visiting_team AS opp_team_abbr, 1 AS is_home,
                TRY_CAST(home_score AS DOUBLE) AS runs_for, TRY_CAST(visiting_score AS DOUBLE) AS runs_against,
                CASE WHEN TRY_CAST(home_score AS DOUBLE) > TRY_CAST(visiting_score AS DOUBLE) THEN 1 ELSE 0 END AS win,
                TRY_CAST(length_outs AS DOUBLE) AS length_outs
            FROM mlb_retrosheet_gamelog WHERE home_score IS NOT NULL
            UNION ALL
            SELECT
                'mlb' AS sport, CAST(season AS INTEGER) AS season,
                CAST(date AS VARCHAR) || '_' || CAST(game_number AS VARCHAR) || '_' || home_team AS game_id,
                STRPTIME(CAST(date AS VARCHAR), '%Y%m%d')::DATE AS game_date,
                visiting_team AS team_abbr, home_team AS opp_team_abbr, 0 AS is_home,
                TRY_CAST(visiting_score AS DOUBLE) AS runs_for, TRY_CAST(home_score AS DOUBLE) AS runs_against,
                CASE WHEN TRY_CAST(visiting_score AS DOUBLE) > TRY_CAST(home_score AS DOUBLE) THEN 1 ELSE 0 END AS win,
                TRY_CAST(length_outs AS DOUBLE) AS length_outs
            FROM mlb_retrosheet_gamelog WHERE visiting_score IS NOT NULL
        )
        SELECT *,
               CASE WHEN CAST(game_date AS VARCHAR) BETWEEN '{HOLDOUT_START}' AND '{HOLDOUT_END}' THEN 1 ELSE 0 END AS is_holdout,
               '{NOW_UTC}' AS ingested_at, 'mlb_retrosheet_gamelog' AS source_id
        FROM g_long
    """, ["mlb_retrosheet_gamelog"], lineage)

    # 7. Silver Consensus Closing Lines for NBA (ESPN 2023-2024+ & expanding)
    if glob.glob(f"{LAKE}/sport=nba/table=closing_lines_espn/**/*.parquet", recursive=True):
        materialize(con, "silver", "nba", "closing_lines", f"""
            SELECT 'nba' AS sport, CAST(season AS INTEGER) AS season, CAST(game_id AS BIGINT) AS game_id,
                   CAST(game_date AS DATE) AS game_date,
                   MEDIAN(home_spread) AS consensus_home_spread,
                   MEDIAN(total) AS consensus_total,
                   MEDIAN(home_ml) AS consensus_home_ml,
                   MEDIAN(away_ml) AS consensus_away_ml,
                   COUNT(DISTINCT book) AS n_books,
                   MAX(is_holdout) AS is_holdout,
                   '{NOW_UTC}' AS ingested_at, 'nba_closing_lines_espn' AS source_id
            FROM nba_closing_lines_espn
            GROUP BY 1, 2, 3, 4
        """, ["nba_closing_lines_espn"], lineage)

    # =========================================================================
    # GOLD LAYER: Fast Point-in-Time (PIT) Zero-Lookahead Feature Tables
    # Every rolling window uses ROWS BETWEEN N PRECEDING AND 1 PRECEDING!
    # =========================================================================
    print("\nBuilding Gold Fast PIT Feature Tables (Strict Zero-Lookahead)...", flush=True)

    # 1. Gold NBA Team Features (2003-2027)
    materialize(con, "gold", "nba", "team_features", """
        WITH calc AS (
            SELECT *,
                GREATEST(1.0, COALESCE(fga,0) - COALESCE(orb,0) + COALESCE(tov,0) + 0.44 * COALESCE(fta,0)) AS poss,
                CASE WHEN COALESCE(fga,0) > 0 THEN (COALESCE(fgm,0) + 0.5 * COALESCE(fg3m,0)) / fga ELSE NULL END AS efg_pct,
                CASE WHEN COALESCE(fga,0) > 0 THEN COALESCE(fg3a,0) / fga ELSE NULL END AS fg3a_rate,
                CASE WHEN COALESCE(fga,0) > 0 THEN COALESCE(fta,0) / fga ELSE NULL END AS ft_rate,
                pts - opp_pts AS margin
            FROM silver_nba_team_games
        ),
        rates AS (
            SELECT *,
                100.0 * pts / poss AS off_rtg,
                100.0 * opp_pts / poss AS def_rtg,
                100.0 * tov / poss AS tov_pct,
                CASE WHEN COALESCE(orb,0) + COALESCE(opp_drb,0) > 0 THEN orb / (orb + opp_drb) ELSE NULL END AS orb_pct
            FROM calc
        )
        SELECT
            sport, season, game_id, game_date, team_id, team_abbr, opp_team_id, opp_team_abbr, is_home,
            pts, opp_pts, margin, win, is_holdout,
            DATEDIFF('day', LAG(game_date) OVER w, game_date) AS rest_days,
            CASE WHEN DATEDIFF('day', LAG(game_date) OVER w, game_date) = 1 THEN 1 ELSE 0 END AS is_b2b,
            COUNT(*) OVER (PARTITION BY team_id, season ORDER BY game_date, game_id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS games_played_prior,
            AVG(off_rtg) OVER w5 AS l5_off_rtg,
            AVG(def_rtg) OVER w5 AS l5_def_rtg,
            AVG(poss)    OVER w5 AS l5_pace,
            AVG(efg_pct) OVER w5 AS l5_efg_pct,
            AVG(margin)  OVER w5 AS l5_margin,
            AVG(off_rtg) OVER w10 AS l10_off_rtg,
            AVG(def_rtg) OVER w10 AS l10_def_rtg,
            AVG(poss)    OVER w10 AS l10_pace,
            AVG(efg_pct) OVER w10 AS l10_efg_pct,
            AVG(fg3a_rate) OVER w10 AS l10_fg3a_rate,
            AVG(tov_pct) OVER w10 AS l10_tov_pct,
            AVG(orb_pct) OVER w10 AS l10_orb_pct,
            AVG(ft_rate) OVER w10 AS l10_ft_rate,
            AVG(pip)     OVER w10 AS l10_pip,
            AVG(margin)  OVER w10 AS l10_margin,
            AVG(off_rtg) OVER w20 AS l20_off_rtg,
            AVG(def_rtg) OVER w20 AS l20_def_rtg,
            AVG(poss)    OVER w20 AS l20_pace
        FROM rates
        WINDOW
            w   AS (PARTITION BY team_id, season ORDER BY game_date, game_id),
            w5  AS (PARTITION BY team_id, season ORDER BY game_date, game_id ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING),
            w10 AS (PARTITION BY team_id, season ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING),
            w20 AS (PARTITION BY team_id, season ORDER BY game_date, game_id ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING)
    """, ["silver_nba_team_games"], lineage)

    # 2. Gold NCAAB Team Features (2003-2027) — Four Factors + Tempo + Dec-Jan Seasonality Regimes!
    materialize(con, "gold", "ncaab", "team_features", """
        WITH calc AS (
            SELECT *,
                GREATEST(1.0, COALESCE(fga,0) - COALESCE(orb,0) + COALESCE(tov,0) + 0.44 * COALESCE(fta,0)) AS poss,
                CASE WHEN COALESCE(fga,0) > 0 THEN (COALESCE(fgm,0) + 0.5 * COALESCE(fg3m,0)) / fga ELSE NULL END AS efg_pct,
                CASE WHEN COALESCE(fga,0) > 0 THEN COALESCE(fta,0) / fga ELSE NULL END AS ft_rate,
                pts - opp_pts AS margin,
                pts + opp_pts AS game_total,
                CASE
                    WHEN MONTH(game_date) = 11 THEN 'nov_baseline'
                    WHEN MONTH(game_date) = 12 AND DAY(game_date) BETWEEN 1 AND 7 THEN 'dec1_7_under_cliff'
                    WHEN MONTH(game_date) = 12 AND DAY(game_date) BETWEEN 8 AND 14 THEN 'dec8_14_over_surge'
                    WHEN MONTH(game_date) = 12 THEN 'dec15_31_mid'
                    WHEN MONTH(game_date) = 1 AND DAY(game_date) BETWEEN 1 AND 7 THEN 'jan1_7_fav_act1'
                    WHEN MONTH(game_date) = 1 AND DAY(game_date) BETWEEN 8 AND 14 THEN 'jan8_14_over_act2'
                    WHEN MONTH(game_date) = 1 THEN 'jan15_31_under_act3'
                    WHEN MONTH(game_date) = 2 THEN 'feb_conf'
                    ELSE 'mar_postseason'
                END AS seasonality_regime
            FROM silver_ncaab_team_games
        ),
        rates AS (
            SELECT *,
                100.0 * pts / poss AS off_rtg,
                100.0 * opp_pts / poss AS def_rtg,
                100.0 * tov / poss AS tov_pct,
                CASE WHEN COALESCE(orb,0) + COALESCE(opp_drb,0) > 0 THEN orb / (orb + opp_drb) ELSE NULL END AS orb_pct
            FROM calc
        )
        SELECT
            sport, season, game_id, game_date, team_id, team_abbr, opp_team_id, opp_team_abbr, is_home,
            seasonality_regime, pts, opp_pts, margin, game_total, win, is_holdout,
            DATEDIFF('day', LAG(game_date) OVER w, game_date) AS rest_days,
            COUNT(*) OVER (PARTITION BY team_id, season ORDER BY game_date, game_id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS games_played_prior,
            AVG(off_rtg) OVER w5  AS l5_off_rtg,
            AVG(def_rtg) OVER w5  AS l5_def_rtg,
            AVG(poss)    OVER w5  AS l5_tempo,
            AVG(margin)  OVER w5  AS l5_margin,
            AVG(off_rtg) OVER w10 AS l10_off_rtg,
            AVG(def_rtg) OVER w10 AS l10_def_rtg,
            AVG(poss)    OVER w10 AS l10_tempo,
            AVG(efg_pct) OVER w10 AS l10_efg_pct,
            AVG(tov_pct) OVER w10 AS l10_tov_pct,
            AVG(orb_pct) OVER w10 AS l10_orb_pct,
            AVG(ft_rate) OVER w10 AS l10_ft_rate,
            AVG(poss)    OVER w5 - AVG(poss) OVER ws AS tempo_decay_vs_season
        FROM rates
        WINDOW
            w   AS (PARTITION BY team_id, season ORDER BY game_date, game_id),
            w5  AS (PARTITION BY team_id, season ORDER BY game_date, game_id ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING),
            w10 AS (PARTITION BY team_id, season ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING),
            ws  AS (PARTITION BY team_id, season ORDER BY game_date, game_id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)
    """, ["silver_ncaab_team_games"], lineage)

    # 3. Gold NFL Team Features (1999-2026)
    materialize(con, "gold", "nfl", "team_features", """
        SELECT
            sport, season, week, game_id, game_date, team_abbr, opp_team_abbr, is_home,
            pts, opp_pts, pts - opp_pts AS margin, win, rest_days, closing_spread, closing_total, closing_ml, is_holdout,
            COUNT(*) OVER ws AS games_played_prior,
            AVG(pts) OVER w4 AS l4_pts_for,
            AVG(opp_pts) OVER w4 AS l4_pts_against,
            AVG(pts - opp_pts) OVER w4 AS l4_margin,
            AVG(passing_epa) OVER w4 AS l4_pass_epa,
            AVG(rushing_epa) OVER w4 AS l4_rush_epa,
            AVG(passing_cpoe) OVER w4 AS l4_cpoe,
            AVG(pts - opp_pts) OVER w8 AS l8_margin,
            AVG(passing_epa) OVER w8 AS l8_pass_epa,
            AVG(rushing_epa) OVER w8 AS l8_rush_epa
        FROM silver_nfl_team_games
        WINDOW
            w4 AS (PARTITION BY team_abbr, season ORDER BY game_date, week, game_id ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING),
            w8 AS (PARTITION BY team_abbr, season ORDER BY game_date, week, game_id ROWS BETWEEN 8 PRECEDING AND 1 PRECEDING),
            ws AS (PARTITION BY team_abbr, season ORDER BY game_date, week, game_id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)
    """, ["silver_nfl_team_games"], lineage)

    # 4. Gold NHL Team Features (2008-2026)
    materialize(con, "gold", "nhl", "team_features", """
        SELECT
            sport, season, game_id, game_date, team_abbr, opp_team_abbr, is_home,
            goals_for, goals_against, goals_for - goals_against AS goal_diff, win, is_holdout,
            DATEDIFF('day', LAG(game_date) OVER w, game_date) AS rest_days,
            CASE WHEN DATEDIFF('day', LAG(game_date) OVER w, game_date) = 1 THEN 1 ELSE 0 END AS is_b2b,
            COUNT(*) OVER ws AS games_played_prior,
            AVG(xg_for) OVER w5 AS l5_xg_for,
            AVG(xg_against) OVER w5 AS l5_xg_against,
            AVG(xg_pct) OVER w5 AS l5_xg_pct,
            AVG(corsi_pct) OVER w5 AS l5_corsi_pct,
            AVG(xg_for) OVER w10 AS l10_xg_for,
            AVG(xg_against) OVER w10 AS l10_xg_against,
            AVG(xg_pct) OVER w10 AS l10_xg_pct,
            AVG(xg_pct_5v5) OVER w10 AS l10_xg_pct_5v5,
            AVG(corsi_pct) OVER w10 AS l10_corsi_pct,
            AVG(fenwick_pct) OVER w10 AS l10_fenwick_pct,
            AVG(hd_shots_for) OVER w10 AS l10_hd_shots_for,
            AVG(hd_shots_against) OVER w10 AS l10_hd_shots_against,
            AVG(xg_pct) OVER w20 AS l20_xg_pct
        FROM silver_nhl_team_games
        WINDOW
            w   AS (PARTITION BY team_abbr, season ORDER BY game_date, game_id),
            w5  AS (PARTITION BY team_abbr, season ORDER BY game_date, game_id ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING),
            w10 AS (PARTITION BY team_abbr, season ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING),
            w20 AS (PARTITION BY team_abbr, season ORDER BY game_date, game_id ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING),
            ws  AS (PARTITION BY team_abbr, season ORDER BY game_date, game_id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)
    """, ["silver_nhl_team_games"], lineage)

    # 5. Gold NCAAF Team Features (2001-2026)
    materialize(con, "gold", "ncaaf", "team_features", """
        SELECT
            sport, season, week, game_id, game_date, team_id, team_abbr, opp_team_abbr, is_home,
            neutral_site, conference_game, pts, opp_pts, pts - opp_pts AS margin, win, is_holdout,
            DATEDIFF('day', LAG(game_date) OVER w, game_date) AS rest_days,
            COUNT(*) OVER ws AS games_played_prior,
            AVG(pts) OVER w4 AS l4_pts_for,
            AVG(opp_pts) OVER w4 AS l4_pts_against,
            AVG(pts - opp_pts) OVER w4 AS l4_margin,
            AVG(win) OVER w4 AS l4_win_pct,
            AVG(pts - opp_pts) OVER w8 AS l8_margin,
            AVG(win) OVER ws AS season_win_pct
        FROM silver_ncaaf_team_games
        WINDOW
            w  AS (PARTITION BY team_id, season ORDER BY game_date, game_id),
            w4 AS (PARTITION BY team_id, season ORDER BY game_date, game_id ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING),
            w8 AS (PARTITION BY team_id, season ORDER BY game_date, game_id ROWS BETWEEN 8 PRECEDING AND 1 PRECEDING),
            ws AS (PARTITION BY team_id, season ORDER BY game_date, game_id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)
    """, ["silver_ncaaf_team_games"], lineage)

    # 6. Gold MLB Team Features (2000-2025)
    materialize(con, "gold", "mlb", "team_features", """
        SELECT
            sport, season, game_id, game_date, team_abbr, opp_team_abbr, is_home,
            runs_for, runs_against, runs_for - runs_against AS run_diff, win, is_holdout,
            DATEDIFF('day', LAG(game_date) OVER w, game_date) AS rest_days,
            COUNT(*) OVER ws AS games_played_prior,
            AVG(runs_for) OVER w5 AS l5_runs_for,
            AVG(runs_against) OVER w5 AS l5_runs_against,
            AVG(runs_for - runs_against) OVER w5 AS l5_run_diff,
            AVG(runs_for) OVER w15 AS l15_runs_for,
            AVG(runs_against) OVER w15 AS l15_runs_against,
            AVG(win) OVER w15 AS l15_win_pct,
            AVG(runs_for - runs_against) OVER w30 AS l30_run_diff
        FROM silver_mlb_team_games
        WINDOW
            w   AS (PARTITION BY team_abbr, season ORDER BY game_date, game_id),
            w5  AS (PARTITION BY team_abbr, season ORDER BY game_date, game_id ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING),
            w15 AS (PARTITION BY team_abbr, season ORDER BY game_date, game_id ROWS BETWEEN 15 PRECEDING AND 1 PRECEDING),
            w30 AS (PARTITION BY team_abbr, season ORDER BY game_date, game_id ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING),
            ws  AS (PARTITION BY team_abbr, season ORDER BY game_date, game_id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)
    """, ["silver_mlb_team_games"], lineage)

    # 7. Gold NBA Shot Science (ParlayScience-style Defense-vs-Shot-Zone vulnerability!)
    materialize(con, "gold", "nba", "shot_science_defenses", """
        WITH latest AS (
            SELECT *,
                   ROW_NUMBER() OVER (PARTITION BY season, team_id ORDER BY restricted_area_opp_fga DESC) AS rn
            FROM nba_team_opp_shot_locations
            WHERE season >= 2024
        )
        SELECT
            CAST(season AS INTEGER) AS season,
            CAST(team_id AS BIGINT) AS team_id,
            team_name,
            restricted_area_opp_fga AS ra_opp_fga,
            ROUND(restricted_area_opp_fg_pct, 4) AS ra_opp_fg_pct,
            in_the_paint_non_ra_opp_fga AS paint_opp_fga,
            ROUND(in_the_paint_non_ra_opp_fg_pct, 4) AS paint_opp_fg_pct,
            mid_range_opp_fga AS mid_opp_fga,
            ROUND(mid_range_opp_fg_pct, 4) AS mid_opp_fg_pct,
            (COALESCE(left_corner_3_opp_fga,0) + COALESCE(right_corner_3_opp_fga,0)) AS corner3_opp_fga,
            ROUND(CASE WHEN (COALESCE(left_corner_3_opp_fga,0) + COALESCE(right_corner_3_opp_fga,0)) > 0
                  THEN (COALESCE(left_corner_3_opp_fgm,0) + COALESCE(right_corner_3_opp_fgm,0)) / (COALESCE(left_corner_3_opp_fga,0) + COALESCE(right_corner_3_opp_fga,0))
                  ELSE NULL END, 4) AS corner3_opp_fg_pct,
            above_the_break_3_opp_fga AS atb3_opp_fga,
            ROUND(above_the_break_3_opp_fg_pct, 4) AS atb3_opp_fg_pct,
            RANK() OVER (PARTITION BY season ORDER BY restricted_area_opp_fg_pct DESC) AS ra_torch_rank,
            RANK() OVER (PARTITION BY season ORDER BY in_the_paint_non_ra_opp_fg_pct DESC) AS paint_torch_rank,
            RANK() OVER (PARTITION BY season ORDER BY above_the_break_3_opp_fg_pct DESC) AS atb3_torch_rank
        FROM latest WHERE rn = 1
    """, ["nba_team_opp_shot_locations"], lineage)

    # 8. Gold NBA Prop Trends + Playing-Time Stability (JaredRBlock-style + Blaine's Dec 29 minutes gate!)
    materialize(con, "gold", "nba", "prop_trends", f"""
        WITH recent AS (
            SELECT
                CAST(season AS INTEGER) AS season,
                CAST(game_date AS DATE) AS game_date,
                CAST(game_id AS BIGINT) AS game_id,
                CAST(athlete_id AS BIGINT) AS athlete_id,
                athlete_display_name AS player_name,
                team_short_display_name AS team_name,
                TRY_CAST(minutes AS DOUBLE) AS mins,
                TRY_CAST(points AS DOUBLE) AS pts,
                TRY_CAST(rebounds AS DOUBLE) AS reb,
                TRY_CAST(assists AS DOUBLE) AS ast,
                TRY_CAST(three_point_field_goals_made AS DOUBLE) AS fg3m,
                TRY_CAST(points AS DOUBLE) + TRY_CAST(rebounds AS DOUBLE) + TRY_CAST(assists AS DOUBLE) AS pra,
                ROW_NUMBER() OVER (PARTITION BY athlete_id ORDER BY game_date DESC, game_id DESC) AS rec_rn
            FROM nba_player_box
            WHERE CAST(season AS INTEGER) = (SELECT MAX(CAST(season AS INTEGER)) FROM nba_player_box)
              AND TRY_CAST(minutes AS DOUBLE) > 0
              AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
        )
        SELECT
            MAX(season) AS season,
            athlete_id,
            ANY_VALUE(player_name) AS player_name,
            ANY_VALUE(team_name) AS team_name,
            MAX(game_date) AS last_game_date,
            COUNT(*) FILTER (WHERE rec_rn <= 10) AS l10_games,
            ROUND(AVG(mins) FILTER (WHERE rec_rn <= 10), 1) AS l10_avg_min,
            ROUND(MIN(mins) FILTER (WHERE rec_rn <= 5), 1) AS l5_min_floor,
            ROUND(STDDEV_POP(mins) FILTER (WHERE rec_rn <= 10), 2) AS l10_min_std,
            CASE WHEN AVG(mins) FILTER (WHERE rec_rn <= 10) >= 24 AND MIN(mins) FILTER (WHERE rec_rn <= 5) >= 18 THEN 'SOLID_ROTATION'
                 WHEN AVG(mins) FILTER (WHERE rec_rn <= 10) >= 15 THEN 'BENCH_RISK'
                 ELSE 'MINUTES_RISK' END AS minutes_role_tier,
            ROUND(AVG(pts) FILTER (WHERE rec_rn <= 5), 1) AS l5_pts,
            ROUND(AVG(pts) FILTER (WHERE rec_rn <= 10), 1) AS l10_pts,
            ROUND(AVG(reb) FILTER (WHERE rec_rn <= 10), 1) AS l10_reb,
            ROUND(AVG(ast) FILTER (WHERE rec_rn <= 10), 1) AS l10_ast,
            ROUND(AVG(fg3m) FILTER (WHERE rec_rn <= 10), 1) AS l10_fg3m,
            ROUND(AVG(pra) FILTER (WHERE rec_rn <= 10), 1) AS l10_pra,
            SUM(CASE WHEN pts >= 10 THEN 1 ELSE 0 END) FILTER (WHERE rec_rn <= 10) AS l10_pts_10p_hits,
            SUM(CASE WHEN pts >= 15 THEN 1 ELSE 0 END) FILTER (WHERE rec_rn <= 10) AS l10_pts_15p_hits,
            SUM(CASE WHEN reb >= 4 THEN 1 ELSE 0 END) FILTER (WHERE rec_rn <= 10) AS l10_reb_4p_hits,
            SUM(CASE WHEN ast >= 4 THEN 1 ELSE 0 END) FILTER (WHERE rec_rn <= 10) AS l10_ast_4p_hits,
            SUM(CASE WHEN fg3m >= 2 THEN 1 ELSE 0 END) FILTER (WHERE rec_rn <= 10) AS l10_3pm_2p_hits,
            SUM(CASE WHEN pts < 15 THEN 1 ELSE 0 END) FILTER (WHERE rec_rn <= 10) AS l10_pts_u15_hits,
            SUM(CASE WHEN fg3m < 3 THEN 1 ELSE 0 END) FILTER (WHERE rec_rn <= 10) AS l10_3pm_u3_hits
        FROM recent
        WHERE rec_rn <= 10
        GROUP BY athlete_id
        HAVING COUNT(*) FILTER (WHERE rec_rn <= 10) >= 5
    """, ["nba_player_box"], lineage)

    # Save Lineage Catalog JSON & register meta_lineage view in DuckDB
    lineage_doc = {
        "built_at_pt": NOW_PT,
        "built_at_utc": NOW_UTC,
        "holdout_window": [HOLDOUT_START, HOLDOUT_END],
        "selected_sports": ["nba", "ncaab", "nfl", "nhl", "ncaaf", "mlb"],
        "total_views": len(lineage),
        "tables": lineage,
    }
    with open(LINEAGE_PATH, "w") as f:
        json.dump(lineage_doc, f, indent=2)

    con.execute(f"CREATE OR REPLACE VIEW meta_lineage AS SELECT * FROM read_json_auto('{LINEAGE_PATH}')")
    con.close()
    print(f"\nLakehouse v2 COMPLETE in {time.time()-t_start:.1f}s | {len(lineage)} views registered in {CATALOG}", flush=True)

if __name__ == "__main__":
    main()
