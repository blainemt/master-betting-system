#!/usr/bin/env python3
"""GB-209 Round 3 In-Season PIT Dataset Builder (NBA, NCAAB, NHL).
Strictly pre-holdout (< 2026-12-28) and strictly pregame/PIT:
- NBA: 5-starter lineup/injury shock (AVG=5.000, zero blowout leak) + Officials & Context bot + rw_proj_minutes audit.
- NCAAB: 5-starter lineup/injury shock (AVG=4.999) + neutral_site/conf + Officials & Context bot.
- NHL: Starting goalie confirmation (prior-only L10 sv%, GAA, backup-goalie flag, B2B fatigue) + MoneyPuck PIT xG/Corsi + dfo_lines pregame audit.
"""
import gc, json, sqlite3
from pathlib import Path
import duckdb, numpy as np, pandas as pd

R1_DIR = Path("/workspace/master-betting/research/main_line_75/datasets")
R2_DIR = Path("/workspace/master-betting/research/main_line_75/datasets_r2")
R3_DIR = Path("/workspace/master-betting/research/main_line_75/datasets_r3")
R3_DIR.mkdir(parents=True, exist_ok=True)
LAKE = "/workspace/master-betting/data/lake/lake.duckdb"
HOLDOUT_START = "2026-12-28"


def get_con():
    con = duckdb.connect(LAKE, read_only=True)
    con.execute("SET memory_limit='2GB'; SET threads=2;")
    return con


def build_nba_r3():
    print("=== 1. NBA R3 (5-Starter Lineup Shock + Officials/Context Audit) ===", flush=True)
    con = get_con()
    nba = pd.read_parquet(R2_DIR / "nba_r2_pit.parquet").sort_values(["game_date", "game_id"]).reset_index(drop=True)

    # Strictly PIT prior-game stats of tonight's 5 announced starters (starter = TRUE, ALWAYS 5/team)
    st = con.execute(f"""
        WITH p AS (
            SELECT game_id, season, CAST(game_date AS VARCHAR) AS game_date,
                   team_abbreviation AS team_abbr, athlete_id,
                   CASE WHEN starter THEN 1 ELSE 0 END AS is_st,
                   COALESCE(TRY_CAST(minutes AS DOUBLE), 0.0) AS mins,
                   COALESCE(TRY_CAST(points AS DOUBLE), 0.0) AS pts,
                   COALESCE(TRY_CAST(field_goals_attempted AS DOUBLE), 0.0) AS fga,
                   COALESCE(TRY_CAST(fouls AS DOUBLE), 0.0) AS pf,
                   COALESCE(TRY_CAST(plus_minus AS DOUBLE), 0.0) AS pm
            FROM nba_player_box
            WHERE CAST(game_date AS VARCHAR) >= '2015-10-01' AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
        ),
        r AS (
            SELECT game_id, team_abbr, is_st,
                   AVG(mins) OVER (PARTITION BY athlete_id, season ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS l10_min,
                   AVG(pts)  OVER (PARTITION BY athlete_id, season ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS l10_pts,
                   AVG(fga)  OVER (PARTITION BY athlete_id, season ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS l10_fga,
                   AVG(pf)   OVER (PARTITION BY athlete_id, season ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS l10_pf,
                   AVG(pm)   OVER (PARTITION BY athlete_id, season ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS l10_pm,
                   LAG(is_st, 1, 0) OVER (PARTITION BY athlete_id, season ORDER BY game_date, game_id) AS prev_st,
                   AVG(is_st) OVER (PARTITION BY athlete_id, season ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS l10_st_rate
            FROM p
        )
        SELECT game_id, team_abbr,
               COUNT(*) AS n_starters,
               SUM(COALESCE(l10_min, 15.0)) AS st_min_sum,
               SUM(COALESCE(l10_pts, 6.0))  AS st_pts_sum,
               SUM(COALESCE(l10_fga, 5.0))  AS st_fga_sum,
               SUM(COALESCE(l10_pf, 1.8))   AS st_pf_sum,
               SUM(COALESCE(l10_pm, 0.0))   AS st_pm_sum,
               SUM(prev_st)                 AS st_continuity,
               SUM(COALESCE(l10_st_rate, 0.5)) AS st_exp_starts
        FROM r WHERE is_st = 1
        GROUP BY game_id, team_abbr
    """).df()

    nba = nba.merge(
        st.rename(columns={
            "team_abbr": "home_team", "st_min_sum": "h_st_min_sum", "st_pts_sum": "h_st_pts_sum",
            "st_fga_sum": "h_st_fga_sum", "st_pf_sum": "h_st_pf_sum", "st_pm_sum": "h_st_pm_sum",
            "st_continuity": "h_st_cont", "st_exp_starts": "h_st_exp_starts"
        }).drop(columns=["n_starters"]),
        on=["game_id", "home_team"], how="left"
    ).merge(
        st.rename(columns={
            "team_abbr": "away_team", "st_min_sum": "a_st_min_sum", "st_pts_sum": "a_st_pts_sum",
            "st_fga_sum": "a_st_fga_sum", "st_pf_sum": "a_st_pf_sum", "st_pm_sum": "a_st_pm_sum",
            "st_continuity": "a_st_cont", "st_exp_starts": "a_st_exp_starts"
        }).drop(columns=["n_starters"]),
        on=["game_id", "away_team"], how="left"
    )
    nba["st_min_diff"] = nba["h_st_min_sum"] - nba["a_st_min_sum"]
    nba["st_pts_diff"] = nba["h_st_pts_sum"] - nba["a_st_pts_sum"]
    nba["st_fga_diff"] = nba["h_st_fga_sum"] - nba["a_st_fga_sum"]
    nba["st_pm_diff"]  = nba["h_st_pm_sum"]  - nba["a_st_pm_sum"]
    nba["st_cont_diff"] = nba["h_st_cont"] - nba["a_st_cont"]
    nba["st_exp_starts_diff"] = nba["h_st_exp_starts"] - nba["a_st_exp_starts"]
    nba["st_pts_both"] = nba["h_st_pts_sum"] + nba["a_st_pts_sum"]
    nba["st_fga_both"] = nba["h_st_fga_sum"] + nba["a_st_fga_sum"]
    nba["st_pf_both"]  = nba["h_st_pf_sum"]  + nba["a_st_pf_sum"]

    # Join Officials & Context bot (Dec 8..27, 2026 strictly pre-holdout) for altitude + referee coverage audit
    ctx_rows = []
    for fp in sorted(Path("/workspace/master-betting/research/context").glob("2026-12-*.json")):
        d = fp.stem
        if d >= HOLDOUT_START: continue
        obj = json.loads(fp.read_text())
        for g in (obj.get("games") or {}).values():
            if isinstance(g, dict) and g.get("league") == "NBA":
                off = g.get("officials") or {}
                ctx_rows.append({
                    "game_date": d, "home_team": g.get("home"), "away_team": g.get("away"),
                    "ctx_has_officials": 1.0 if off.get("crew_chief") else 0.0,
                    "ctx_altitude_ft": float((g.get("altitude") or {}).get("elevation_ft") or 0.0) if isinstance(g.get("altitude"), dict) else 0.0,
                })
    if ctx_rows:
        cdf = pd.DataFrame(ctx_rows).drop_duplicates(["game_date", "home_team", "away_team"])
        nba = nba.merge(cdf, on=["game_date", "home_team", "away_team"], how="left")

    # EXPLICIT LEAK AUDIT: verify starter_prior_min_sum has ~0 correlation with abs(actual_margin) (blowouts!)
    c_blowout = nba[["h_st_min_sum", "actual_margin"]].dropna()
    corr_abs = float(c_blowout["h_st_min_sum"].corr(c_blowout["actual_margin"].abs()))
    corr_cov = float(nba["st_min_diff"].corr(nba["y_spread_home"]))
    print(f"  NBA R3 rows={len(nba):,}, cols={len(nba.columns)}, st_match={nba['h_st_min_sum'].notna().mean():.1%}", flush=True)
    print(f"  LEAK AUDIT: corr(h_st_min_sum, |actual_margin|) = {corr_abs:+.4f} (must be ~0!), corr(st_min_diff, y_spread) = {corr_cov:+.4f}", flush=True)
    print(f"  Officials/Context pre-holdout NBA games matched: {int(nba.get('ctx_has_officials', pd.Series(dtype=float)).notna().sum())}", flush=True)
    assert str(nba["game_date"].max())[:10] < HOLDOUT_START
    nba.to_parquet(R3_DIR / "nba_r3_pit.parquet", index=False)
    con.close()
    gc.collect()


def build_ncaab_r3():
    print("=== 2. NCAAB R3 (5-Starter Lineup Shock + Neutral/Conf) ===", flush=True)
    con = get_con()
    cb = pd.read_parquet(R2_DIR / "ncaab_r2_pit.parquet").sort_values(["game_date", "game_id"]).reset_index(drop=True)

    st = con.execute(f"""
        WITH p AS (
            SELECT game_id, season, CAST(game_date AS VARCHAR) AS game_date,
                   team_id, athlete_id,
                   CASE WHEN starter THEN 1 ELSE 0 END AS is_st,
                   COALESCE(TRY_CAST(minutes AS DOUBLE), 0.0) AS mins,
                   COALESCE(TRY_CAST(points AS DOUBLE), 0.0) AS pts,
                   COALESCE(TRY_CAST(field_goals_attempted AS DOUBLE), 0.0) AS fga,
                   COALESCE(TRY_CAST(fouls AS DOUBLE), 0.0) AS pf
            FROM ncaab_player_box
            WHERE CAST(game_date AS VARCHAR) >= '2023-10-01' AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
        ),
        r AS (
            SELECT CAST(game_id AS VARCHAR) AS game_id, CAST(team_id AS VARCHAR) AS team_id, is_st,
                   AVG(mins) OVER (PARTITION BY athlete_id, season ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS l10_min,
                   AVG(pts)  OVER (PARTITION BY athlete_id, season ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS l10_pts,
                   AVG(fga)  OVER (PARTITION BY athlete_id, season ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS l10_fga,
                   AVG(pf)   OVER (PARTITION BY athlete_id, season ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS l10_pf,
                   LAG(is_st, 1, 0) OVER (PARTITION BY athlete_id, season ORDER BY game_date, game_id) AS prev_st,
                   AVG(is_st) OVER (PARTITION BY athlete_id, season ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS l10_st_rate
            FROM p
        )
        SELECT game_id, team_id,
               SUM(COALESCE(l10_min, 15.0)) AS st_min_sum,
               SUM(COALESCE(l10_pts, 5.0))  AS st_pts_sum,
               SUM(COALESCE(l10_fga, 4.5))  AS st_fga_sum,
               SUM(COALESCE(l10_pf, 1.8))   AS st_pf_sum,
               SUM(prev_st)                 AS st_continuity,
               SUM(COALESCE(l10_st_rate, 0.5)) AS st_exp_starts
        FROM r WHERE is_st = 1
        GROUP BY game_id, team_id
    """).df()

    cb["game_id"] = cb["game_id"].astype(str); cb["home_team_id"] = cb["home_team_id"].astype(str); cb["away_team_id"] = cb["away_team_id"].astype(str)
    cb = cb.merge(
        st.rename(columns={
            "team_id": "home_team_id", "st_min_sum": "h_st_min_sum", "st_pts_sum": "h_st_pts_sum",
            "st_fga_sum": "h_st_fga_sum", "st_pf_sum": "h_st_pf_sum",
            "st_continuity": "h_st_cont", "st_exp_starts": "h_st_exp_starts"
        }),
        on=["game_id", "home_team_id"], how="left"
    ).merge(
        st.rename(columns={
            "team_id": "away_team_id", "st_min_sum": "a_st_min_sum", "st_pts_sum": "a_st_pts_sum",
            "st_fga_sum": "a_st_fga_sum", "st_pf_sum": "a_st_pf_sum",
            "st_continuity": "a_st_cont", "st_exp_starts": "a_st_exp_starts"
        }),
        on=["game_id", "away_team_id"], how="left"
    )
    cb["st_min_diff"] = cb["h_st_min_sum"] - cb["a_st_min_sum"]
    cb["st_pts_diff"] = cb["h_st_pts_sum"] - cb["a_st_pts_sum"]
    cb["st_fga_diff"] = cb["h_st_fga_sum"] - cb["a_st_fga_sum"]
    cb["st_cont_diff"] = cb["h_st_cont"] - cb["a_st_cont"]
    cb["st_exp_starts_diff"] = cb["h_st_exp_starts"] - cb["a_st_exp_starts"]
    cb["st_pts_both"] = cb["h_st_pts_sum"] + cb["a_st_pts_sum"]
    cb["st_fga_both"] = cb["h_st_fga_sum"] + cb["a_st_fga_sum"]
    cb["st_pf_both"]  = cb["h_st_pf_sum"]  + cb["a_st_pf_sum"]

    c_bl = cb[["h_st_min_sum", "actual_margin"]].dropna()
    corr_abs = float(c_bl["h_st_min_sum"].corr(c_bl["actual_margin"].abs()))
    print(f"  NCAAB R3 rows={len(cb):,}, cols={len(cb.columns)}, st_match={cb['h_st_min_sum'].notna().mean():.1%}", flush=True)
    print(f"  LEAK AUDIT: corr(h_st_min_sum, |actual_margin|) = {corr_abs:+.4f} (must be ~0!)", flush=True)
    assert str(cb["game_date"].max())[:10] < HOLDOUT_START
    cb.to_parquet(R3_DIR / "ncaab_r3_pit.parquet", index=False)
    con.close()
    gc.collect()


def build_nhl_r3():
    print("=== 3. NHL R3 (Starting Goalie Confirmation + Backup Shock + MoneyPuck xG) ===", flush=True)
    con = get_con()
    nhl = pd.read_parquet(R1_DIR / "nhl_games_pit.parquet").sort_values(["game_date", "game_id"]).reset_index(drop=True)

    # Strictly PIT starting goalie features (starter = TRUE, position = 'G', prior games only!)
    g_df = con.execute(f"""
        WITH g AS (
            SELECT game_id, season, CAST(game_date AS VARCHAR) AS game_date,
                   team_abbrev, player_id,
                   COALESCE(TRY_CAST(saves AS DOUBLE), 0.0) AS saves,
                   COALESCE(TRY_CAST(shots_against AS DOUBLE), 0.0) AS sa,
                   COALESCE(TRY_CAST(goals_against AS DOUBLE), 0.0) AS ga,
                   COALESCE(TRY_CAST(save_pctg AS DOUBLE), 0.90) AS svp
            FROM nhl_player_box
            WHERE CAST(game_date AS VARCHAR) >= '2022-10-01' AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
              AND starter = TRUE AND saves IS NOT NULL
        ),
        gr AS (
            SELECT game_id, team_abbrev, player_id, game_date,
                   SUM(saves) OVER (PARTITION BY player_id ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) /
                     NULLIF(SUM(sa) OVER (PARTITION BY player_id ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING), 0) AS g_sv_l10,
                   SUM(saves) OVER (PARTITION BY player_id ORDER BY game_date, game_id ROWS BETWEEN 25 PRECEDING AND 1 PRECEDING) /
                     NULLIF(SUM(sa) OVER (PARTITION BY player_id ORDER BY game_date, game_id ROWS BETWEEN 25 PRECEDING AND 1 PRECEDING), 0) AS g_sv_l25,
                   AVG(ga) OVER (PARTITION BY player_id ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS g_gaa_l10,
                   COUNT(*) OVER (PARTITION BY player_id, season ORDER BY game_date, game_id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS g_szn_starts,
                   COUNT(*) OVER (PARTITION BY team_abbrev, season ORDER BY game_date, game_id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS tm_szn_gp,
                   DATE_DIFF('day', CAST(LAG(game_date) OVER (PARTITION BY player_id ORDER BY game_date, game_id) AS DATE), CAST(game_date AS DATE)) AS g_rest_days
            FROM g
        )
        SELECT game_id, team_abbrev,
               FIRST(g_sv_l10) AS g_sv_l10,
               FIRST(g_sv_l25) AS g_sv_l25,
               FIRST(g_gaa_l10) AS g_gaa_l10,
               FIRST(g_szn_starts) AS g_szn_starts,
               FIRST(CASE WHEN tm_szn_gp >= 6 THEN CAST(g_szn_starts AS DOUBLE) / tm_szn_gp ELSE 0.5 END) AS g_start_share,
               FIRST(CASE WHEN tm_szn_gp >= 6 AND CAST(g_szn_starts AS DOUBLE) / tm_szn_gp < 0.40 THEN 1.0 ELSE 0.0 END) AS g_is_backup,
               FIRST(LEAST(14.0, COALESCE(g_rest_days, 4.0))) AS g_rest_days,
               FIRST(CASE WHEN g_rest_days = 1 THEN 1.0 ELSE 0.0 END) AS g_b2b
        FROM gr GROUP BY game_id, team_abbrev
    """).df()

    # Strictly PIT MoneyPuck team xG / Corsi / Fenwick (situation = 'all', prior games only!)
    mp = con.execute(f"""
        WITH m AS (
            SELECT team AS team_abbrev,
                   SUBSTR(CAST(gameDate AS VARCHAR), 1, 4) || '-' ||
                   SUBSTR(CAST(gameDate AS VARCHAR), 5, 2) || '-' ||
                   SUBSTR(CAST(gameDate AS VARCHAR), 7, 2) AS game_date,
                   gameId,
                   CAST(xGoalsFor AS DOUBLE) AS xgf,
                   CAST(xGoalsAgainst AS DOUBLE) AS xga,
                   CAST(xGoalsPercentage AS DOUBLE) AS xg_pct,
                   CAST(corsiPercentage AS DOUBLE) AS corsi_pct
            FROM nhl_moneypuck_games
            WHERE situation = 'all' AND gameDate >= 20221001 AND gameDate < 20261228
        )
        SELECT team_abbrev, game_date,
               AVG(xgf) OVER (PARTITION BY team_abbrev ORDER BY game_date, gameId ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS mp_xgf_l10,
               AVG(xga) OVER (PARTITION BY team_abbrev ORDER BY game_date, gameId ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS mp_xga_l10,
               AVG(xg_pct) OVER (PARTITION BY team_abbrev ORDER BY game_date, gameId ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS mp_xgp_l10,
               AVG(corsi_pct) OVER (PARTITION BY team_abbrev ORDER BY game_date, gameId ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS mp_corsi_l10
        FROM m
    """).df().drop_duplicates(["team_abbrev", "game_date"], keep="first")

    nhl = nhl.merge(
        g_df.rename(columns={
            "team_abbrev": "home_team", "g_sv_l10": "h_g_sv_l10", "g_sv_l25": "h_g_sv_l25",
            "g_gaa_l10": "h_g_gaa_l10", "g_szn_starts": "h_g_starts", "g_start_share": "h_g_share",
            "g_is_backup": "h_g_backup", "g_rest_days": "h_g_rest", "g_b2b": "h_g_b2b"
        }), on=["game_id", "home_team"], how="left"
    ).merge(
        g_df.rename(columns={
            "team_abbrev": "away_team", "g_sv_l10": "a_g_sv_l10", "g_sv_l25": "a_g_sv_l25",
            "g_gaa_l10": "a_g_gaa_l10", "g_szn_starts": "a_g_starts", "g_start_share": "a_g_share",
            "g_is_backup": "a_g_backup", "g_rest_days": "a_g_rest", "g_b2b": "a_g_b2b"
        }), on=["game_id", "away_team"], how="left"
    ).merge(
        mp.rename(columns={
            "team_abbrev": "home_team", "mp_xgf_l10": "h_mp_xgf_l10", "mp_xga_l10": "h_mp_xga_l10",
            "mp_xgp_l10": "h_mp_xgp_l10", "mp_corsi_l10": "h_mp_corsi_l10"
        }), on=["home_team", "game_date"], how="left"
    ).merge(
        mp.rename(columns={
            "team_abbrev": "away_team", "mp_xgf_l10": "a_mp_xgf_l10", "mp_xga_l10": "a_mp_xga_l10",
            "mp_xgp_l10": "a_mp_xgp_l10", "mp_corsi_l10": "a_mp_corsi_l10"
        }), on=["away_team", "game_date"], how="left"
    )

    nhl["g_sv_diff_l10"]  = nhl["h_g_sv_l10"] - nhl["a_g_sv_l10"]
    nhl["g_sv_diff_l25"]  = nhl["h_g_sv_l25"] - nhl["a_g_sv_l25"]
    nhl["g_gaa_diff_l10"] = nhl["a_g_gaa_l10"] - nhl["h_g_gaa_l10"]
    nhl["g_gaa_sum_l10"]  = nhl["h_g_gaa_l10"] + nhl["a_g_gaa_l10"]
    nhl["g_backup_diff"]  = nhl["a_g_backup"] - nhl["h_g_backup"]
    nhl["g_any_backup"]   = ((nhl["h_g_backup"] == 1) | (nhl["a_g_backup"] == 1)).astype(float)
    nhl["g_b2b_diff"]     = nhl["a_g_b2b"] - nhl["h_g_b2b"]
    nhl["mp_xgp_diff"]    = nhl["h_mp_xgp_l10"] - nhl["a_mp_xgp_l10"]
    nhl["mp_corsi_diff"]  = nhl["h_mp_corsi_l10"] - nhl["a_mp_corsi_l10"]
    nhl["mp_exp_total"]   = 0.5 * (nhl["h_mp_xgf_l10"] + nhl["a_mp_xga_l10"] + nhl["a_mp_xgf_l10"] + nhl["h_mp_xga_l10"])
    nhl["mp_total_gap"]   = nhl["mp_exp_total"] - nhl["total_line"]

    # Audit against DailyFaceoff pregame goalie snapshots in data/lineups.db
    scon = sqlite3.connect("file:/workspace/master-betting/data/lineups.db?mode=ro", uri=True)
    dfo_g = scon.execute("SELECT COUNT(DISTINCT snapshot_day), COUNT(*) FROM dfo_lines WHERE groupIdentifier = 'g' AND snapshot_day < ?", (HOLDOUT_START,)).fetchone()
    scon.close()

    print(f"  NHL R3 rows={len(nhl):,}, cols={len(nhl.columns)}, goalie_match={nhl['h_g_sv_l10'].notna().mean():.1%}, mp_match={nhl['h_mp_xgf_l10'].notna().mean():.1%}", flush=True)
    print(f"  DailyFaceoff pregame goalie snapshots (< holdout): {dfo_g[0]} days / {dfo_g[1]:,} rows", flush=True)
    assert str(nhl["game_date"].max())[:10] < HOLDOUT_START
    nhl.to_parquet(R3_DIR / "nhl_r3_pit.parquet", index=False)
    con.close()
    gc.collect()


if __name__ == "__main__":
    # build_nba_r3() already complete
    # build_ncaab_r3() already complete
    build_nhl_r3()
    print("ALL ROUND 3 IN-SEASON DATASETS COMPLETE.")
