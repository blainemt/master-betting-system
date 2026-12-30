#!/usr/bin/env python3
"""Build strictly point-in-time, pre-holdout (< 2026-12-28) main-line datasets for all 6 sports.

Read-only on data/lake/lake.duckdb. Holdout (2026-12-28..2027-02-25) is strictly excluded and asserted.
Outputs compact parquet files under research/main_line_75/datasets/.
"""
import glob
import gzip
import json
import os
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

OUT_DIR = Path("/workspace/master-betting/research/main_line_75/datasets")
OUT_DIR.mkdir(parents=True, exist_ok=True)
LAKE = "/workspace/master-betting/data/lake/lake.duckdb"
HOLDOUT_START = "2026-12-28"

SHARP_BOOKS = ("circa", "betonlineag", "lowvig", "pinnacle", "bookmaker", "heritage")


def am_to_prob(odds):
    o = np.asarray(odds, dtype=np.float64)
    p = np.full_like(o, np.nan)
    pos = o > 0
    neg = o < 0
    p[pos] = 100.0 / (o[pos] + 100.0)
    p[neg] = (-o[neg]) / (-o[neg] + 100.0)
    return p


def devig_pair(p1, p2):
    s = p1 + p2
    valid = (s > 0.5) & (s < 1.6) & np.isfinite(s)
    out = np.full_like(p1, np.nan, dtype=np.float64)
    out[valid] = p1[valid] / s[valid]
    return out


def assert_pre_holdout(df, date_col="game_date", name=""):
    if len(df) == 0:
        return
    mx = str(df[date_col].max())[:10]
    assert mx < HOLDOUT_START, f"HOLDOUT LEAK in {name}: max {date_col} = {mx}"
    print(f"  [{name}] rows={len(df):,}, seasons={sorted(df['season'].dropna().unique().tolist())}, date={str(df[date_col].min())[:10]}..{mx}")


def build_nfl(con):
    print("Building NFL...")
    q = f"""
    WITH g AS (
        SELECT
            game_id, season, week, CAST(gameday AS VARCHAR) AS game_date,
            home_team, away_team, home_score, away_score,
            (home_score - away_score) AS actual_margin,
            (home_score + away_score) AS actual_total,
            CASE WHEN home_score > away_score THEN 1 ELSE 0 END AS home_win,
            spread_line, total_line,
            home_moneyline, away_moneyline,
            home_spread_odds, away_spread_odds,
            over_odds, under_odds,
            home_rest, away_rest, div_game,
            CASE WHEN roof IN ('dome', 'closed') THEN 1 ELSE 0 END AS is_dome,
            CASE WHEN surface = 'grass' THEN 1 ELSE 0 END AS is_grass,
            COALESCE(temp, 68.0) AS temp,
            COALESCE(wind, 5.0) AS wind,
            home_qb_id, away_qb_id, referee
        FROM nfl_games
        WHERE CAST(gameday AS VARCHAR) < '{HOLDOUT_START}'
          AND home_score IS NOT NULL AND away_score IS NOT NULL
          AND season >= 2010
    ),
    SELECT g.* FROM g ORDER BY g.game_date, g.game_id
    """
    df = con.execute(q).df()
    gf = con.execute(f"SELECT * FROM gold_nfl_team_features WHERE CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'").df()
    skip = {'sport','season','week','game_id','game_date','team_abbr','opp_team_abbr','is_home','pts','opp_pts','margin','win','is_holdout','layer','table'}
    fcols = [c for c in gf.columns if c not in skip and pd.api.types.is_numeric_dtype(gf[c])]
    hf = gf[gf['is_home']==1][['game_id'] + fcols].rename(columns={c: f'h_{c}' for c in fcols})
    af = gf[gf['is_home']==0][['game_id'] + fcols].rename(columns={c: f'a_{c}' for c in fcols})
    df = df.merge(hf, on='game_id', how='left').merge(af, on='game_id', how='left')
    # In nflverse nfl_games, spread_line > 0 means home is favored by spread_line (so home covers when actual_margin > spread_line)
    # Verify sign empirically!
    fav_home_win = df.loc[df["spread_line"] > 3, "home_win"].mean()
    fav_away_win = df.loc[df["spread_line"] < -3, "home_win"].mean()
    if fav_home_win < fav_away_win:
        # spread_line is negative when home is favored
        df["home_spread"] = df["spread_line"]
    else:
        # spread_line is positive when home is favored -> convert to standard home_spread (negative = home favored)
        df["home_spread"] = -df["spread_line"]
    df["p_mkt_ml_home"] = devig_pair(am_to_prob(df["home_moneyline"]), am_to_prob(df["away_moneyline"]))
    df["p_mkt_spread_home"] = devig_pair(am_to_prob(df["home_spread_odds"].fillna(-110)), am_to_prob(df["away_spread_odds"].fillna(-110)))
    df["p_mkt_total_over"] = devig_pair(am_to_prob(df["over_odds"].fillna(-110)), am_to_prob(df["under_odds"].fillna(-110)))
    # Targets (excluding exact pushes later in evaluation)
    df["y_spread_home"] = np.where(df["actual_margin"] + df["home_spread"] > 0, 1.0,
                           np.where(df["actual_margin"] + df["home_spread"] < 0, 0.0, np.nan))
    df["y_total_over"] = np.where(df["actual_total"] > df["total_line"], 1.0,
                          np.where(df["actual_total"] < df["total_line"], 0.0, np.nan))
    df["y_ml_home"] = np.where(df["actual_margin"] > 0, 1.0,
                       np.where(df["actual_margin"] < 0, 0.0, np.nan))
    # Engineered PIT diffs
    df["rest_diff"] = df["home_rest"] - df["away_rest"]
    for c in fcols:
        df[f"diff_{c}"] = df[f"h_{c}"] - df[f"a_{c}"]
    if "h_l4_pts_for" in df.columns and "a_l4_pts_against" in df.columns:
        df["exp_total_l4"] = 0.5 * ((df["h_l4_pts_for"] + df["a_l4_pts_against"]) + (df["a_l4_pts_for"] + df["h_l4_pts_against"]))
        df["total_gap_l4"] = df["exp_total_l4"] - df["total_line"]
    df["abs_spread"] = df["home_spread"].abs()
    assert_pre_holdout(df, "game_date", "NFL")
    df.to_parquet(OUT_DIR / "nfl_games_pit.parquet", index=False)


def build_nba(con):
    print("Building NBA...")
    # 1. ESPN closing lines (2014-2024) aggregated to consensus + dispersion
    q_espn = f"""
    WITH cl AS (
        SELECT
            game_id, season, CAST(game_date AS VARCHAR) AS game_date,
            MEDIAN(home_spread) AS home_spread,
            STDDEV_SAMP(home_spread) AS spread_std,
            MEDIAN(total) AS total_line,
            STDDEV_SAMP(total) AS total_std,
            MEDIAN(home_ml) AS home_ml,
            MEDIAN(away_ml) AS away_ml,
            MEDIAN(home_spread_odds) AS home_spread_odds,
            MEDIAN(away_spread_odds) AS away_spread_odds,
            MEDIAN(over_odds) AS over_odds,
            MEDIAN(under_odds) AS under_odds,
            COUNT(DISTINCT book) AS n_books
        FROM nba_closing_lines_espn
        WHERE CAST(game_date AS VARCHAR) < '{HOLDOUT_START}' AND season >= 2016
        GROUP BY game_id, season, game_date
    ),
    hf AS (
        SELECT * FROM gold_nba_team_features WHERE is_home = 1 AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
    ),
    af AS (
        SELECT * FROM gold_nba_team_features WHERE is_home = 0 AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
    )
    SELECT
        cl.game_id, cl.season, cl.game_date,
        hf.team_abbr AS home_team, af.team_abbr AS away_team,
        hf.pts AS home_score, af.pts AS away_score,
        (hf.pts - af.pts) AS actual_margin,
        (hf.pts + af.pts) AS actual_total,
        cl.home_spread, COALESCE(cl.spread_std, 0.0) AS spread_std,
        cl.total_line, COALESCE(cl.total_std, 0.0) AS total_std,
        cl.home_ml, cl.away_ml, cl.home_spread_odds, cl.away_spread_odds,
        cl.over_odds, cl.under_odds, cl.n_books,
        hf.rest_days AS h_rest, af.rest_days AS a_rest,
        hf.is_b2b AS h_b2b, af.is_b2b AS a_b2b,
        hf.games_played_prior AS h_gp, af.games_played_prior AS a_gp,
        hf.l5_off_rtg AS h_l5_off, hf.l5_def_rtg AS h_l5_def, hf.l5_pace AS h_l5_pace, hf.l5_efg_pct AS h_l5_efg, hf.l5_margin AS h_l5_m,
        hf.l10_off_rtg AS h_l10_off, hf.l10_def_rtg AS h_l10_def, hf.l10_pace AS h_l10_pace, hf.l10_efg_pct AS h_l10_efg,
        hf.l10_fg3a_rate AS h_l10_3par, hf.l10_tov_pct AS h_l10_tov, hf.l10_orb_pct AS h_l10_orb, hf.l10_ft_rate AS h_l10_ftr, hf.l10_margin AS h_l10_m,
        hf.l20_off_rtg AS h_l20_off, hf.l20_def_rtg AS h_l20_def, hf.l20_pace AS h_l20_pace,
        af.l5_off_rtg AS a_l5_off, af.l5_def_rtg AS a_l5_def, af.l5_pace AS a_l5_pace, af.l5_efg_pct AS a_l5_efg, af.l5_margin AS a_l5_m,
        af.l10_off_rtg AS a_l10_off, af.l10_def_rtg AS a_l10_def, af.l10_pace AS a_l10_pace, af.l10_efg_pct AS a_l10_efg,
        af.l10_fg3a_rate AS a_l10_3par, af.l10_tov_pct AS a_l10_tov, af.l10_orb_pct AS a_l10_orb, af.l10_ft_rate AS a_l10_ftr, af.l10_margin AS a_l10_m,
        af.l20_off_rtg AS a_l20_off, af.l20_def_rtg AS a_l20_def, af.l20_pace AS a_l20_pace
    FROM cl
    INNER JOIN hf ON cl.game_id = hf.game_id
    INNER JOIN af ON cl.game_id = af.game_id
    ORDER BY cl.game_date, cl.game_id
    """
    df_espn = con.execute(q_espn).df()

    # 2. Also add 2025-2026 seasons from oddsapi_nba_game_snapshots joined via schedule team names + date!
    q_oa = f"""
    WITH snaps AS (
        SELECT
            event_id,
            CAST(SUBSTR(commence_time, 1, 10) AS VARCHAR) AS utc_date,
            home_team, away_team, market, outcome, point, price, bookmaker, snapshot_ts,
            ROW_NUMBER() OVER (PARTITION BY event_id, bookmaker, market, outcome ORDER BY snapshot_ts DESC) AS rn_close,
            ROW_NUMBER() OVER (PARTITION BY event_id, bookmaker, market, outcome ORDER BY snapshot_ts ASC) AS rn_open
        FROM oddsapi_nba_game_snapshots
        WHERE commence_time < '{HOLDOUT_START}' AND commence_time >= '2024-10-01'
          AND market IN ('h2h', 'spreads', 'totals')
    ),
    close_ev AS (
        SELECT
            event_id, utc_date, home_team, away_team,
            MEDIAN(CASE WHEN market='spreads' AND outcome=home_team THEN point END) AS home_spread,
            STDDEV_SAMP(CASE WHEN market='spreads' AND outcome=home_team THEN point END) AS spread_std,
            MEDIAN(CASE WHEN market='spreads' AND outcome=home_team THEN price END) AS home_spread_odds,
            MEDIAN(CASE WHEN market='spreads' AND outcome=away_team THEN price END) AS away_spread_odds,
            MEDIAN(CASE WHEN market='totals' AND outcome='Over' THEN point END) AS total_line,
            STDDEV_SAMP(CASE WHEN market='totals' AND outcome='Over' THEN point END) AS total_std,
            MEDIAN(CASE WHEN market='totals' AND outcome='Over' THEN price END) AS over_odds,
            MEDIAN(CASE WHEN market='totals' AND outcome='Under' THEN price END) AS under_odds,
            MEDIAN(CASE WHEN market='h2h' AND outcome=home_team THEN price END) AS home_ml,
            MEDIAN(CASE WHEN market='h2h' AND outcome=away_team THEN price END) AS away_ml,
            COUNT(DISTINCT bookmaker) AS n_books
        FROM snaps WHERE rn_close = 1
        GROUP BY event_id, utc_date, home_team, away_team
    ),
    open_ev AS (
        SELECT
            event_id,
            MEDIAN(CASE WHEN market='spreads' AND outcome=home_team THEN point END) AS open_home_spread,
            MEDIAN(CASE WHEN market='totals' AND outcome='Over' THEN point END) AS open_total_line
        FROM snaps WHERE rn_open = 1
        GROUP BY event_id
    ),
    sched AS (
        SELECT
            id AS game_id, season, CAST(game_date AS VARCHAR) AS game_date,
            home_display_name, away_display_name
        FROM nba_schedule
        WHERE CAST(game_date AS VARCHAR) >= '2024-10-01' AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
    ),
    matched AS (
        SELECT
            s.game_id, s.season, s.game_date,
            c.home_spread, COALESCE(c.spread_std, 0.0) AS spread_std,
            c.total_line, COALESCE(c.total_std, 0.0) AS total_std,
            c.home_ml, c.away_ml, c.home_spread_odds, c.away_spread_odds,
            c.over_odds, c.under_odds, c.n_books,
            (c.home_spread - o.open_home_spread) AS spread_move,
            (c.total_line - o.open_total_line) AS total_move
        FROM close_ev c
        LEFT JOIN open_ev o ON c.event_id = o.event_id
        INNER JOIN sched s
          ON c.home_team = s.home_display_name AND c.away_team = s.away_display_name
         AND ABS(DATE_DIFF('day', CAST(s.game_date AS DATE), CAST(c.utc_date AS DATE))) <= 1
        QUALIFY ROW_NUMBER() OVER (PARTITION BY s.game_id ORDER BY c.n_books DESC) = 1
    ),
    hf AS (SELECT * FROM gold_nba_team_features WHERE is_home = 1 AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'),
    af AS (SELECT * FROM gold_nba_team_features WHERE is_home = 0 AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}')
    SELECT
        m.game_id, m.season, m.game_date,
        hf.team_abbr AS home_team, af.team_abbr AS away_team,
        hf.pts AS home_score, af.pts AS away_score,
        (hf.pts - af.pts) AS actual_margin,
        (hf.pts + af.pts) AS actual_total,
        m.home_spread, m.spread_std, m.total_line, m.total_std,
        m.home_ml, m.away_ml, m.home_spread_odds, m.away_spread_odds,
        m.over_odds, m.under_odds, m.n_books,
        m.spread_move, m.total_move,
        hf.rest_days AS h_rest, af.rest_days AS a_rest,
        hf.is_b2b AS h_b2b, af.is_b2b AS a_b2b,
        hf.games_played_prior AS h_gp, af.games_played_prior AS a_gp,
        hf.l5_off_rtg AS h_l5_off, hf.l5_def_rtg AS h_l5_def, hf.l5_pace AS h_l5_pace, hf.l5_efg_pct AS h_l5_efg, hf.l5_margin AS h_l5_m,
        hf.l10_off_rtg AS h_l10_off, hf.l10_def_rtg AS h_l10_def, hf.l10_pace AS h_l10_pace, hf.l10_efg_pct AS h_l10_efg,
        hf.l10_fg3a_rate AS h_l10_3par, hf.l10_tov_pct AS h_l10_tov, hf.l10_orb_pct AS h_l10_orb, hf.l10_ft_rate AS h_l10_ftr, hf.l10_margin AS h_l10_m,
        hf.l20_off_rtg AS h_l20_off, hf.l20_def_rtg AS h_l20_def, hf.l20_pace AS h_l20_pace,
        af.l5_off_rtg AS a_l5_off, af.l5_def_rtg AS a_l5_def, af.l5_pace AS a_l5_pace, af.l5_efg_pct AS a_l5_efg, af.l5_margin AS a_l5_m,
        af.l10_off_rtg AS a_l10_off, af.l10_def_rtg AS a_l10_def, af.l10_pace AS a_l10_pace, af.l10_efg_pct AS a_l10_efg,
        af.l10_fg3a_rate AS a_l10_3par, af.l10_tov_pct AS a_l10_tov, af.l10_orb_pct AS a_l10_orb, af.l10_ft_rate AS a_l10_ftr, af.l10_margin AS a_l10_m,
        af.l20_off_rtg AS a_l20_off, af.l20_def_rtg AS a_l20_def, af.l20_pace AS a_l20_pace
    FROM matched m
    INNER JOIN hf ON m.game_id = hf.game_id
    INNER JOIN af ON m.game_id = af.game_id
    """
    try:
        df_oa = con.execute(q_oa).df()
        df_espn["spread_move"] = np.nan
        df_espn["total_move"] = np.nan
        df = pd.concat([df_espn, df_oa[~df_oa["game_id"].isin(set(df_espn["game_id"]))]], ignore_index=True)
    except Exception as e:
        print("  NBA oddsapi join note:", e)
        df = df_espn
        df["spread_move"] = np.nan
        df["total_move"] = np.nan

    df["p_mkt_ml_home"] = devig_pair(am_to_prob(df["home_ml"]), am_to_prob(df["away_ml"]))
    df["p_mkt_spread_home"] = devig_pair(am_to_prob(df["home_spread_odds"].fillna(-110)), am_to_prob(df["away_spread_odds"].fillna(-110)))
    df["p_mkt_total_over"] = devig_pair(am_to_prob(df["over_odds"].fillna(-110)), am_to_prob(df["under_odds"].fillna(-110)))
    df["y_spread_home"] = np.where(df["actual_margin"] + df["home_spread"] > 0, 1.0,
                           np.where(df["actual_margin"] + df["home_spread"] < 0, 0.0, np.nan))
    df["y_total_over"] = np.where(df["actual_total"] > df["total_line"], 1.0,
                          np.where(df["actual_total"] < df["total_line"], 0.0, np.nan))
    df["y_ml_home"] = np.where(df["actual_margin"] > 0, 1.0,
                       np.where(df["actual_margin"] < 0, 0.0, np.nan))
    # Engineered PIT diffs
    df["rest_diff"] = df["h_rest"] - df["a_rest"]
    df["b2b_diff"] = df["h_b2b"].astype(float) - df["a_b2b"].astype(float)
    df["h_net_l10"] = df["h_l10_off"] - df["h_l10_def"]
    df["a_net_l10"] = df["a_l10_off"] - df["a_l10_def"]
    df["net_diff_l10"] = df["h_net_l10"] - df["a_net_l10"]
    df["net_diff_l20"] = (df["h_l20_off"] - df["h_l20_def"]) - (df["a_l20_off"] - df["a_l20_def"])
    df["net_diff_l5"] = (df["h_l5_off"] - df["h_l5_def"]) - (df["a_l5_off"] - df["a_l5_def"])
    df["pace_avg_l10"] = 0.5 * (df["h_l10_pace"] + df["a_l10_pace"])
    df["pace_diff_l10"] = df["h_l10_pace"] - df["a_l10_pace"]
    df["exp_total_l10"] = df["pace_avg_l10"] * (df["h_l10_off"] + df["a_l10_def"] + df["a_l10_off"] + df["h_l10_def"]) / 200.0
    df["total_gap_l10"] = df["exp_total_l10"] - df["total_line"]
    df["abs_spread"] = df["home_spread"].abs()
    assert_pre_holdout(df, "game_date", "NBA")
    df.to_parquet(OUT_DIR / "nba_games_pit.parquet", index=False)


def build_nhl(con):
    print("Building NHL...")
    q = f"""
    WITH snaps AS (
        SELECT
            event_id,
            CAST(SUBSTR(commence_time, 1, 10) AS VARCHAR) AS utc_date,
            home_team, away_team, market, outcome, point, price, bookmaker, snapshot_ts,
            ROW_NUMBER() OVER (PARTITION BY event_id, bookmaker, market, outcome ORDER BY snapshot_ts DESC) AS rn_close,
            ROW_NUMBER() OVER (PARTITION BY event_id, bookmaker, market, outcome ORDER BY snapshot_ts ASC) AS rn_open
        FROM oddsapi_nhl_game_snapshots
        WHERE commence_time < '{HOLDOUT_START}'
          AND market IN ('h2h', 'spreads', 'totals')
    ),
    close_ev AS (
        SELECT
            event_id, utc_date, home_team, away_team,
            MEDIAN(CASE WHEN market='spreads' AND outcome=home_team THEN point END) AS home_spread,
            MEDIAN(CASE WHEN market='spreads' AND outcome=home_team THEN price END) AS home_spread_odds,
            MEDIAN(CASE WHEN market='spreads' AND outcome=away_team THEN price END) AS away_spread_odds,
            MEDIAN(CASE WHEN market='totals' AND outcome='Over' THEN point END) AS total_line,
            STDDEV_SAMP(CASE WHEN market='totals' AND outcome='Over' THEN point END) AS total_std,
            MEDIAN(CASE WHEN market='totals' AND outcome='Over' THEN price END) AS over_odds,
            MEDIAN(CASE WHEN market='totals' AND outcome='Under' THEN price END) AS under_odds,
            MEDIAN(CASE WHEN market='h2h' AND outcome=home_team THEN price END) AS home_ml,
            MEDIAN(CASE WHEN market='h2h' AND outcome=away_team THEN price END) AS away_ml,
            COUNT(DISTINCT bookmaker) AS n_books
        FROM snaps WHERE rn_close = 1
        GROUP BY event_id, utc_date, home_team, away_team
    ),
    open_ev AS (
        SELECT
            event_id,
            MEDIAN(CASE WHEN market='h2h' AND outcome=home_team THEN price END) AS open_home_ml,
            MEDIAN(CASE WHEN market='h2h' AND outcome=away_team THEN price END) AS open_away_ml,
            MEDIAN(CASE WHEN market='totals' AND outcome='Over' THEN point END) AS open_total_line
        FROM snaps WHERE rn_open = 1
        GROUP BY event_id
    ),
    sched AS (
        SELECT game_id, season, CAST(game_date AS VARCHAR) AS game_date,
               home_team_abbr, away_team_abbr, home_team_name, away_team_name,
               home_score, away_score
        FROM nhl_schedule
        WHERE CAST(game_date AS VARCHAR) >= '2024-09-01' AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
          AND home_score IS NOT NULL AND away_score IS NOT NULL
    ),
    matched AS (
        SELECT
            s.game_id, s.season, s.game_date,
            s.home_team_abbr AS home_team, s.away_team_abbr AS away_team,
            s.home_score, s.away_score,
            (s.home_score - s.away_score) AS actual_margin,
            (s.home_score + s.away_score) AS actual_total,
            c.home_spread, c.home_spread_odds, c.away_spread_odds,
            c.total_line, COALESCE(c.total_std, 0.0) AS total_std,
            c.over_odds, c.under_odds, c.home_ml, c.away_ml, c.n_books,
            o.open_home_ml, o.open_away_ml, (c.total_line - o.open_total_line) AS total_move
        FROM close_ev c
        LEFT JOIN open_ev o ON c.event_id = o.event_id
        INNER JOIN sched s
          ON LOWER(REPLACE(c.home_team, 'é', 'e')) = LOWER(REPLACE(s.home_team_name, 'é', 'e'))
         AND LOWER(REPLACE(c.away_team, 'é', 'e')) = LOWER(REPLACE(s.away_team_name, 'é', 'e'))
         AND ABS(DATE_DIFF('day', CAST(s.game_date AS DATE), CAST(c.utc_date AS DATE))) <= 1
        QUALIFY ROW_NUMBER() OVER (PARTITION BY s.game_id ORDER BY c.n_books DESC) = 1
    ),
    hf AS (SELECT * FROM gold_nhl_team_features WHERE is_home = 1 AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'),
    af AS (SELECT * FROM gold_nhl_team_features WHERE is_home = 0 AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}')
    SELECT m.*,
           hf.rest_days AS h_rest, af.rest_days AS a_rest,
           hf.is_b2b AS h_b2b, af.is_b2b AS a_b2b,
           hf.games_played_prior AS h_gp, af.games_played_prior AS a_gp,
           hf.l5_xg_for AS h_l5_xgf, hf.l5_xg_against AS h_l5_xga, hf.l5_xg_pct AS h_l5_xgp, hf.l5_corsi_pct AS h_l5_cfp,
           hf.l10_xg_for AS h_l10_xgf, hf.l10_xg_against AS h_l10_xga, hf.l10_xg_pct AS h_l10_xgp,
           hf.l10_xg_pct_5v5 AS h_l10_xg5, hf.l10_corsi_pct AS h_l10_cfp, hf.l10_fenwick_pct AS h_l10_ffp,
           hf.l10_hd_shots_for AS h_l10_hdf, hf.l10_hd_shots_against AS h_l10_hda, hf.l20_xg_pct AS h_l20_xgp,
           af.l5_xg_for AS a_l5_xgf, af.l5_xg_against AS a_l5_xga, af.l5_xg_pct AS a_l5_xgp, af.l5_corsi_pct AS a_l5_cfp,
           af.l10_xg_for AS a_l10_xgf, af.l10_xg_against AS a_l10_xga, af.l10_xg_pct AS a_l10_xgp,
           af.l10_xg_pct_5v5 AS a_l10_xg5, af.l10_corsi_pct AS a_l10_cfp, af.l10_fenwick_pct AS a_l10_ffp,
           af.l10_hd_shots_for AS a_l10_hdf, af.l10_hd_shots_against AS a_l10_hda, af.l20_xg_pct AS a_l20_xgp
    FROM matched m
    LEFT JOIN hf ON m.game_id = hf.game_id
    LEFT JOIN af ON m.game_id = af.game_id
    ORDER BY m.game_date, m.game_id
    """
    df = con.execute(q).df()
    df["p_mkt_ml_home"] = devig_pair(am_to_prob(df["home_ml"]), am_to_prob(df["away_ml"]))
    df["p_open_ml_home"] = devig_pair(am_to_prob(df["open_home_ml"]), am_to_prob(df["open_away_ml"]))
    df["ml_prob_move"] = df["p_mkt_ml_home"] - df["p_open_ml_home"]
    df["p_mkt_spread_home"] = devig_pair(am_to_prob(df["home_spread_odds"]), am_to_prob(df["away_spread_odds"]))
    df["p_mkt_total_over"] = devig_pair(am_to_prob(df["over_odds"]), am_to_prob(df["under_odds"]))
    df["y_spread_home"] = np.where(df["actual_margin"] + df["home_spread"] > 0, 1.0,
                           np.where(df["actual_margin"] + df["home_spread"] < 0, 0.0, np.nan))
    df["y_total_over"] = np.where(df["actual_total"] > df["total_line"], 1.0,
                          np.where(df["actual_total"] < df["total_line"], 0.0, np.nan))
    df["y_ml_home"] = np.where(df["actual_margin"] > 0, 1.0,
                       np.where(df["actual_margin"] < 0, 0.0, np.nan))
    df["rest_diff"] = df["h_rest"] - df["a_rest"]
    df["xg_diff_l10"] = df["h_l10_xgp"] - df["a_l10_xgp"]
    df["xg5_diff_l10"] = df["h_l10_xg5"] - df["a_l10_xg5"]
    df["xg_diff_l20"] = df["h_l20_xgp"] - df["a_l20_xgp"]
    df["cf_diff_l10"] = df["h_l10_cfp"] - df["a_l10_cfp"]
    df["hd_diff_l10"] = (df["h_l10_hdf"] - df["h_l10_hda"]) - (df["a_l10_hdf"] - df["a_l10_hda"])
    df["exp_total_xg"] = 0.5 * ((df["h_l10_xgf"] + df["a_l10_xga"]) + (df["a_l10_xgf"] + df["h_l10_xga"]))
    df["total_gap_xg"] = df["exp_total_xg"] - df["total_line"]
    assert_pre_holdout(df, "game_date", "NHL")
    df.to_parquet(OUT_DIR / "nhl_games_pit.parquet", index=False)


def build_ncaab(con):
    print("Building NCAAB...")
    q = f"""
    WITH cl AS (
        SELECT
            game_id, season,
            MEDIAN(home_spread) AS home_spread,
            STDDEV_SAMP(home_spread) AS spread_std,
            MEDIAN(total) AS total_line,
            STDDEV_SAMP(total) AS total_std,
            MEDIAN(home_ml) AS home_ml,
            MEDIAN(away_ml) AS away_ml,
            MEDIAN(home_spread_odds) AS home_spread_odds,
            MEDIAN(away_spread_odds) AS away_spread_odds,
            MEDIAN(over_odds) AS over_odds,
            MEDIAN(under_odds) AS under_odds,
            COUNT(DISTINCT book) AS n_books
        FROM ncaab_closing_lines
        GROUP BY game_id, season
    ),
    hf AS (SELECT * FROM gold_ncaab_team_features WHERE is_home = 1 AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'),
    af AS (SELECT * FROM gold_ncaab_team_features WHERE is_home = 0 AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}')
    SELECT
        cl.game_id, cl.season, CAST(hf.game_date AS VARCHAR) AS game_date,
        hf.team_id AS home_team_id, af.team_id AS away_team_id,
        hf.team_abbr AS home_team, af.team_abbr AS away_team,
        hf.pts AS home_score, af.pts AS away_score,
        (hf.pts - af.pts) AS actual_margin,
        (hf.pts + af.pts) AS actual_total,
        cl.home_spread, COALESCE(cl.spread_std, 0.0) AS spread_std,
        cl.total_line, COALESCE(cl.total_std, 0.0) AS total_std,
        cl.home_ml, cl.away_ml, cl.home_spread_odds, cl.away_spread_odds,
        cl.over_odds, cl.under_odds, cl.n_books,
        hf.rest_days AS h_rest, af.rest_days AS a_rest,
        hf.games_played_prior AS h_gp, af.games_played_prior AS a_gp,
        hf.l5_off_rtg AS h_l5_off, hf.l5_def_rtg AS h_l5_def, hf.l5_tempo AS h_l5_tempo, hf.l5_margin AS h_l5_m,
        hf.l10_off_rtg AS h_l10_off, hf.l10_def_rtg AS h_l10_def, hf.l10_tempo AS h_l10_tempo,
        hf.l10_efg_pct AS h_l10_efg, hf.l10_tov_pct AS h_l10_tov, hf.l10_orb_pct AS h_l10_orb, hf.l10_ft_rate AS h_l10_ftr,
        hf.tempo_decay_vs_season AS h_tdecay,
        af.l5_off_rtg AS a_l5_off, af.l5_def_rtg AS a_l5_def, af.l5_tempo AS a_l5_tempo, af.l5_margin AS a_l5_m,
        af.l10_off_rtg AS a_l10_off, af.l10_def_rtg AS a_l10_def, af.l10_tempo AS a_l10_tempo,
        af.l10_efg_pct AS a_l10_efg, af.l10_tov_pct AS a_l10_tov, af.l10_orb_pct AS a_l10_orb, af.l10_ft_rate AS a_l10_ftr,
        af.tempo_decay_vs_season AS a_tdecay
    FROM cl
    INNER JOIN hf ON cl.game_id = hf.game_id
    INNER JOIN af ON cl.game_id = af.game_id
    WHERE CAST(hf.game_date AS VARCHAR) < '{HOLDOUT_START}'
    ORDER BY hf.game_date, cl.game_id
    """
    df = con.execute(q).df()
    # Join SOS-adjusted PIT ratings if available
    adj_path = Path("/workspace/master-betting/research/creative/ncaab_dial/adj_ratings_pit.parquet")
    if adj_path.exists():
        adj = pd.read_parquet(adj_path)
        print("  adj_ratings_pit cols:", list(adj.columns)[:12], "rows:", len(adj))
        if "game_id" in adj.columns and "team_id" in adj.columns:
            num_cols = [c for c in adj.columns if c not in ("game_id", "team_id", "season", "game_date") and pd.api.types.is_numeric_dtype(adj[c])][:8]
            ha = adj[["game_id", "team_id"] + num_cols].rename(columns={c: f"h_adj_{c}" for c in num_cols})
            aa = adj[["game_id", "team_id"] + num_cols].rename(columns={c: f"a_adj_{c}" for c in num_cols})
            df = df.merge(ha, left_on=["game_id", "home_team_id"], right_on=["game_id", "team_id"], how="left").drop(columns=["team_id"], errors="ignore")
            df = df.merge(aa, left_on=["game_id", "away_team_id"], right_on=["game_id", "team_id"], how="left").drop(columns=["team_id"], errors="ignore")

    df["p_mkt_ml_home"] = devig_pair(am_to_prob(df["home_ml"]), am_to_prob(df["away_ml"]))
    df["p_mkt_spread_home"] = devig_pair(am_to_prob(df["home_spread_odds"].fillna(-110)), am_to_prob(df["away_spread_odds"].fillna(-110)))
    df["p_mkt_total_over"] = devig_pair(am_to_prob(df["over_odds"].fillna(-110)), am_to_prob(df["under_odds"].fillna(-110)))
    df["y_spread_home"] = np.where(df["actual_margin"] + df["home_spread"] > 0, 1.0,
                           np.where(df["actual_margin"] + df["home_spread"] < 0, 0.0, np.nan))
    df["y_total_over"] = np.where(df["actual_total"] > df["total_line"], 1.0,
                          np.where(df["actual_total"] < df["total_line"], 0.0, np.nan))
    df["y_ml_home"] = np.where(df["actual_margin"] > 0, 1.0,
                       np.where(df["actual_margin"] < 0, 0.0, np.nan))
    df["rest_diff"] = df["h_rest"] - df["a_rest"]
    df["net_diff_l10"] = (df["h_l10_off"] - df["h_l10_def"]) - (df["a_l10_off"] - df["a_l10_def"])
    df["net_diff_l5"] = (df["h_l5_off"] - df["h_l5_def"]) - (df["a_l5_off"] - df["a_l5_def"])
    df["tempo_avg_l10"] = 0.5 * (df["h_l10_tempo"] + df["a_l10_tempo"])
    df["exp_total_l10"] = df["tempo_avg_l10"] * (df["h_l10_off"] + df["a_l10_def"] + df["a_l10_off"] + df["h_l10_def"]) / 200.0
    df["total_gap_l10"] = df["exp_total_l10"] - df["total_line"]
    df["abs_spread"] = df["home_spread"].abs()
    assert_pre_holdout(df, "game_date", "NCAAB")
    df.to_parquet(OUT_DIR / "ncaab_games_pit.parquet", index=False)


def build_ncaaf(con):
    print("Building NCAAF...")
    q_espn = f"""
    WITH cl AS (
        SELECT
            game_id, season, CAST(game_date AS VARCHAR) AS game_date,
            MEDIAN(home_spread) AS home_spread,
            STDDEV_SAMP(home_spread) AS spread_std,
            MEDIAN(total) AS total_line,
            STDDEV_SAMP(total) AS total_std,
            MEDIAN(home_ml) AS home_ml,
            MEDIAN(away_ml) AS away_ml,
            MEDIAN(home_spread_odds) AS home_spread_odds,
            MEDIAN(away_spread_odds) AS away_spread_odds,
            MEDIAN(over_odds) AS over_odds,
            MEDIAN(under_odds) AS under_odds,
            COUNT(DISTINCT book) AS n_books
        FROM ncaaf_closing_lines_espn
        WHERE CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
        GROUP BY game_id, season, game_date
    ),
    hf AS (SELECT * FROM gold_ncaaf_team_features WHERE is_home = 1 AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'),
    af AS (SELECT * FROM gold_ncaaf_team_features WHERE is_home = 0 AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}')
    SELECT
        cl.game_id, cl.season, cl.game_date, hf.week,
        hf.team_abbr AS home_team, af.team_abbr AS away_team,
        hf.neutral_site, hf.conference_game,
        hf.pts AS home_score, af.pts AS away_score,
        (hf.pts - af.pts) AS actual_margin,
        (hf.pts + af.pts) AS actual_total,
        cl.home_spread, COALESCE(cl.spread_std, 0.0) AS spread_std,
        cl.total_line, COALESCE(cl.total_std, 0.0) AS total_std,
        cl.home_ml, cl.away_ml, cl.home_spread_odds, cl.away_spread_odds,
        cl.over_odds, cl.under_odds, cl.n_books,
        hf.rest_days AS h_rest, af.rest_days AS a_rest,
        hf.games_played_prior AS h_gp, af.games_played_prior AS a_gp,
        hf.l4_pts_for AS h_l4_pf, hf.l4_pts_against AS h_l4_pa, hf.l4_margin AS h_l4_m, hf.l4_win_pct AS h_l4_wp, hf.l8_margin AS h_l8_m, hf.season_win_pct AS h_s_wp,
        af.l4_pts_for AS a_l4_pf, af.l4_pts_against AS a_l4_pa, af.l4_margin AS a_l4_m, af.l4_win_pct AS a_l4_wp, af.l8_margin AS a_l8_m, af.season_win_pct AS a_s_wp
    FROM cl
    INNER JOIN hf ON cl.game_id = hf.game_id
    INNER JOIN af ON cl.game_id = af.game_id
    ORDER BY cl.game_date, cl.game_id
    """
    df_espn = con.execute(q_espn).df()

    # Also add 2025-2026 from oddsapi_ncaaf_game_snapshots joined to ncaaf_schedule!
    q_oa = f"""
    WITH snaps AS (
        SELECT
            event_id,
            CAST(SUBSTR(commence_time, 1, 10) AS VARCHAR) AS utc_date,
            home_team, away_team, market, outcome, point, price, bookmaker, snapshot_ts,
            ROW_NUMBER() OVER (PARTITION BY event_id, bookmaker, market, outcome ORDER BY snapshot_ts DESC) AS rn_close
        FROM oddsapi_ncaaf_game_snapshots
        WHERE commence_time < '{HOLDOUT_START}' AND commence_time >= '2024-08-01'
          AND market IN ('h2h', 'spreads', 'totals')
    ),
    close_ev AS (
        SELECT
            event_id, utc_date, home_team, away_team,
            MEDIAN(CASE WHEN market='spreads' AND outcome=home_team THEN point END) AS home_spread,
            STDDEV_SAMP(CASE WHEN market='spreads' AND outcome=home_team THEN point END) AS spread_std,
            MEDIAN(CASE WHEN market='spreads' AND outcome=home_team THEN price END) AS home_spread_odds,
            MEDIAN(CASE WHEN market='spreads' AND outcome=away_team THEN price END) AS away_spread_odds,
            MEDIAN(CASE WHEN market='totals' AND outcome='Over' THEN point END) AS total_line,
            STDDEV_SAMP(CASE WHEN market='totals' AND outcome='Over' THEN point END) AS total_std,
            MEDIAN(CASE WHEN market='totals' AND outcome='Over' THEN price END) AS over_odds,
            MEDIAN(CASE WHEN market='totals' AND outcome='Under' THEN price END) AS under_odds,
            MEDIAN(CASE WHEN market='h2h' AND outcome=home_team THEN price END) AS home_ml,
            MEDIAN(CASE WHEN market='h2h' AND outcome=away_team THEN price END) AS away_ml,
            COUNT(DISTINCT bookmaker) AS n_books
        FROM snaps WHERE rn_close = 1
        GROUP BY event_id, utc_date, home_team, away_team
    ),
    sched AS (
        SELECT id AS game_id, season, CAST(game_date AS VARCHAR) AS game_date,
               home_display_name, away_display_name
        FROM ncaaf_schedule
        WHERE CAST(game_date AS VARCHAR) >= '2024-08-01' AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
    ),
    matched AS (
        SELECT
            s.game_id, s.season, s.game_date,
            c.home_spread, COALESCE(c.spread_std, 0.0) AS spread_std,
            c.total_line, COALESCE(c.total_std, 0.0) AS total_std,
            c.home_ml, c.away_ml, c.home_spread_odds, c.away_spread_odds,
            c.over_odds, c.under_odds, c.n_books
        FROM close_ev c
        INNER JOIN sched s
          ON LOWER(c.home_team) = LOWER(s.home_display_name)
         AND LOWER(c.away_team) = LOWER(s.away_display_name)
         AND ABS(DATE_DIFF('day', CAST(s.game_date AS DATE), CAST(c.utc_date AS DATE))) <= 1
        QUALIFY ROW_NUMBER() OVER (PARTITION BY s.game_id ORDER BY c.n_books DESC) = 1
    ),
    hf AS (SELECT * FROM gold_ncaaf_team_features WHERE is_home = 1 AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'),
    af AS (SELECT * FROM gold_ncaaf_team_features WHERE is_home = 0 AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}')
    SELECT
        m.game_id, m.season, m.game_date, hf.week,
        hf.team_abbr AS home_team, af.team_abbr AS away_team,
        hf.neutral_site, hf.conference_game,
        hf.pts AS home_score, af.pts AS away_score,
        (hf.pts - af.pts) AS actual_margin,
        (hf.pts + af.pts) AS actual_total,
        m.home_spread, m.spread_std, m.total_line, m.total_std,
        m.home_ml, m.away_ml, m.home_spread_odds, m.away_spread_odds,
        m.over_odds, m.under_odds, m.n_books,
        hf.rest_days AS h_rest, af.rest_days AS a_rest,
        hf.games_played_prior AS h_gp, af.games_played_prior AS a_gp,
        hf.l4_pts_for AS h_l4_pf, hf.l4_pts_against AS h_l4_pa, hf.l4_margin AS h_l4_m, hf.l4_win_pct AS h_l4_wp, hf.l8_margin AS h_l8_m, hf.season_win_pct AS h_s_wp,
        af.l4_pts_for AS a_l4_pf, af.l4_pts_against AS a_l4_pa, af.l4_margin AS a_l4_m, af.l4_win_pct AS a_l4_wp, af.l8_margin AS a_l8_m, af.season_win_pct AS a_s_wp
    FROM matched m
    INNER JOIN hf ON m.game_id = hf.game_id
    INNER JOIN af ON m.game_id = af.game_id
    """
    try:
        df_oa = con.execute(q_oa).df()
        df = pd.concat([df_espn, df_oa[~df_oa["game_id"].isin(set(df_espn["game_id"]))]], ignore_index=True)
    except Exception as e:
        print("  NCAAF oddsapi join note:", e)
        df = df_espn

    df["p_mkt_ml_home"] = devig_pair(am_to_prob(df["home_ml"]), am_to_prob(df["away_ml"]))
    df["p_mkt_spread_home"] = devig_pair(am_to_prob(df["home_spread_odds"].fillna(-110)), am_to_prob(df["away_spread_odds"].fillna(-110)))
    df["p_mkt_total_over"] = devig_pair(am_to_prob(df["over_odds"].fillna(-110)), am_to_prob(df["under_odds"].fillna(-110)))
    df["y_spread_home"] = np.where(df["actual_margin"] + df["home_spread"] > 0, 1.0,
                           np.where(df["actual_margin"] + df["home_spread"] < 0, 0.0, np.nan))
    df["y_total_over"] = np.where(df["actual_total"] > df["total_line"], 1.0,
                          np.where(df["actual_total"] < df["total_line"], 0.0, np.nan))
    df["y_ml_home"] = np.where(df["actual_margin"] > 0, 1.0,
                       np.where(df["actual_margin"] < 0, 0.0, np.nan))
    df["rest_diff"] = df["h_rest"] - df["a_rest"]
    df["l4_margin_diff"] = df["h_l4_m"] - df["a_l4_m"]
    df["l8_margin_diff"] = df["h_l8_m"] - df["a_l8_m"]
    df["s_wp_diff"] = df["h_s_wp"] - df["a_s_wp"]
    df["exp_total_l4"] = 0.5 * ((df["h_l4_pf"] + df["a_l4_pa"]) + (df["a_l4_pf"] + df["h_l4_pa"]))
    df["total_gap_l4"] = df["exp_total_l4"] - df["total_line"]
    df["abs_spread"] = df["home_spread"].abs()
    assert_pre_holdout(df, "game_date", "NCAAF")
    df.to_parquet(OUT_DIR / "ncaaf_games_pit.parquet", index=False)


def build_mlb(con):
    print("Building MLB...")
    # Parse MLB historical odds from afl18_unseen (prefer close, then delayed, then early)
    mlb_files = sorted(glob.glob("/workspace/master-betting/data/odds_api_historical/afl18_unseen/MLB_*_close.json.gz"))
    rows = []
    for fp in mlb_files:
        try:
            with gzip.open(fp, "rt") as f:
                d = json.load(f)
        except Exception:
            continue
        gdate = d.get("game_date", os.path.basename(fp).split("_")[1])
        if gdate >= HOLDOUT_START:
            continue
        for ev in d.get("events", []):
            ht = ev.get("home_team")
            at = ev.get("away_team")
            ct = (ev.get("commence_time") or "")[:10]
            if not ht or not at:
                continue
            sp_pts, sp_ho, sp_ao = [], [], []
            tot_pts, tot_oo, tot_uo = [], [], []
            ml_ho, ml_ao = [], []
            bms = ev.get("bookmakers", [])
            for bm in bms:
                for m in bm.get("markets", []):
                    mk = m.get("key")
                    outs = m.get("outcomes", [])
                    if mk == "spreads":
                        for o in outs:
                            if o.get("name") == ht and o.get("point") is not None:
                                sp_pts.append(float(o["point"]))
                                if o.get("price") is not None: sp_ho.append(float(o["price"]))
                            elif o.get("name") == at and o.get("price") is not None:
                                sp_ao.append(float(o["price"]))
                    elif mk == "totals":
                        for o in outs:
                            if o.get("name") == "Over" and o.get("point") is not None:
                                tot_pts.append(float(o["point"]))
                                if o.get("price") is not None: tot_oo.append(float(o["price"]))
                            elif o.get("name") == "Under" and o.get("price") is not None:
                                tot_uo.append(float(o["price"]))
                    elif mk == "h2h":
                        for o in outs:
                            if o.get("name") == ht and o.get("price") is not None:
                                ml_ho.append(float(o["price"]))
                            elif o.get("name") == at and o.get("price") is not None:
                                ml_ao.append(float(o["price"]))
            if not sp_pts and not tot_pts and not ml_ho:
                continue
            rows.append({
                "odds_date": gdate,
                "utc_date": ct or gdate,
                "home_team_name": ht,
                "away_team_name": at,
                "home_spread": float(np.median(sp_pts)) if sp_pts else np.nan,
                "home_spread_odds": float(np.median(sp_ho)) if sp_ho else np.nan,
                "away_spread_odds": float(np.median(sp_ao)) if sp_ao else np.nan,
                "total_line": float(np.median(tot_pts)) if tot_pts else np.nan,
                "total_std": float(np.std(tot_pts)) if len(tot_pts) > 1 else 0.0,
                "over_odds": float(np.median(tot_oo)) if tot_oo else np.nan,
                "under_odds": float(np.median(tot_uo)) if tot_uo else np.nan,
                "home_ml": float(np.median(ml_ho)) if ml_ho else np.nan,
                "away_ml": float(np.median(ml_ao)) if ml_ao else np.nan,
                "n_books": len(bms),
            })
    odds_df = pd.DataFrame(rows)
    print(f"  Parsed {len(odds_df):,} MLB close odds events")
    if len(odds_df) > 0:
        con.register("mlb_odds_tmp", odds_df)
        q = f"""
        WITH sched AS (
            SELECT
                game_pk, season, CAST(game_date AS VARCHAR) AS game_date,
                home_team_name, away_team_name, home_score, away_score
            FROM mlb_schedule
            WHERE CAST(game_date AS VARCHAR) >= '2022-01-01' AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
              AND home_score IS NOT NULL AND away_score IS NOT NULL
              AND game_type = 'R'
        ),
        matched AS (
            SELECT
                s.game_pk AS game_id, s.season, s.game_date,
                s.home_team_name AS home_team, s.away_team_name AS away_team,
                s.home_score, s.away_score,
                (s.home_score - s.away_score) AS actual_margin,
                (s.home_score + s.away_score) AS actual_total,
                o.home_spread, o.home_spread_odds, o.away_spread_odds,
                o.total_line, o.total_std, o.over_odds, o.under_odds,
                o.home_ml, o.away_ml, o.n_books
            FROM mlb_odds_tmp o
            INNER JOIN sched s
              ON LOWER(o.home_team_name) = LOWER(s.home_team_name)
             AND LOWER(o.away_team_name) = LOWER(s.away_team_name)
             AND ABS(DATE_DIFF('day', CAST(s.game_date AS DATE), CAST(o.odds_date AS DATE))) <= 1
            QUALIFY ROW_NUMBER() OVER (PARTITION BY s.game_pk ORDER BY o.n_books DESC) = 1
        )
        SELECT * FROM matched ORDER BY game_date, game_id
        """
        df = con.execute(q).df()
        # Add rolling PIT team features directly from mlb_schedule (strictly prior games!)
        sched_all = con.execute(f"""
            SELECT game_pk AS game_id, season, CAST(game_date AS VARCHAR) AS game_date,
                   home_team_name, away_team_name, home_score, away_score
            FROM mlb_schedule
            WHERE CAST(game_date AS VARCHAR) >= '2021-01-01' AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
              AND home_score IS NOT NULL AND away_score IS NOT NULL AND game_type = 'R'
            ORDER BY game_date, game_pk
        """).df()
        # Build strictly prior L10/L30 runs_for, runs_against, win_pct per team
        trows = []
        for _, r in sched_all.iterrows():
            trows.append((r["game_id"], r["season"], r["game_date"], r["home_team_name"], r["home_score"], r["away_score"], 1 if r["home_score"] > r["away_score"] else 0))
            trows.append((r["game_id"], r["season"], r["game_date"], r["away_team_name"], r["away_score"], r["home_score"], 1 if r["away_score"] > r["home_score"] else 0))
        tdf = pd.DataFrame(trows, columns=["game_id", "season", "game_date", "team", "rf", "ra", "win"]).sort_values(["team", "game_date", "game_id"])
        g = tdf.groupby(["team", "season"], sort=False)
        tdf["l10_rf"] = g["rf"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
        tdf["l10_ra"] = g["ra"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
        tdf["l10_wp"] = g["win"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
        tdf["l30_rf"] = g["rf"].transform(lambda s: s.shift(1).rolling(30, min_periods=5).mean())
        tdf["l30_ra"] = g["ra"].transform(lambda s: s.shift(1).rolling(30, min_periods=5).mean())
        tdf["l30_wp"] = g["win"].transform(lambda s: s.shift(1).rolling(30, min_periods=5).mean())
        tdf["gp"] = g.cumcount()
        hf = tdf[["game_id", "team", "gp", "l10_rf", "l10_ra", "l10_wp", "l30_rf", "l30_ra", "l30_wp"]].rename(
            columns={"team": "home_team", "gp": "h_gp", "l10_rf": "h_l10_rf", "l10_ra": "h_l10_ra", "l10_wp": "h_l10_wp", "l30_rf": "h_l30_rf", "l30_ra": "h_l30_ra", "l30_wp": "h_l30_wp"}
        )
        af = tdf[["game_id", "team", "gp", "l10_rf", "l10_ra", "l10_wp", "l30_rf", "l30_ra", "l30_wp"]].rename(
            columns={"team": "away_team", "gp": "a_gp", "l10_rf": "a_l10_rf", "l10_ra": "a_l10_ra", "l10_wp": "a_l10_wp", "l30_rf": "a_l30_rf", "l30_ra": "a_l30_ra", "l30_wp": "a_l30_wp"}
        )
        df = df.merge(hf, on=["game_id", "home_team"], how="left").merge(af, on=["game_id", "away_team"], how="left")
        df["p_mkt_spread_home"] = devig_pair(am_to_prob(df["home_spread_odds"]), am_to_prob(df["away_spread_odds"]))
        df["p_mkt_total_over"] = devig_pair(am_to_prob(df["over_odds"]), am_to_prob(df["under_odds"]))
        df["p_mkt_ml_home"] = devig_pair(am_to_prob(df["home_ml"]), am_to_prob(df["away_ml"]))
        df["y_spread_home"] = np.where(df["actual_margin"] + df["home_spread"] > 0, 1.0,
                               np.where(df["actual_margin"] + df["home_spread"] < 0, 0.0, np.nan))
        df["y_total_over"] = np.where(df["actual_total"] > df["total_line"], 1.0,
                              np.where(df["actual_total"] < df["total_line"], 0.0, np.nan))
        df["y_ml_home"] = np.where(df["actual_margin"] > 0, 1.0,
                           np.where(df["actual_margin"] < 0, 0.0, np.nan))
        df["rd_diff_l10"] = (df["h_l10_rf"] - df["h_l10_ra"]) - (df["a_l10_rf"] - df["a_l10_ra"])
        df["rd_diff_l30"] = (df["h_l30_rf"] - df["h_l30_ra"]) - (df["a_l30_rf"] - df["a_l30_ra"])
        df["wp_diff_l30"] = df["h_l30_wp"] - df["a_l30_wp"]
        df["exp_total_l30"] = 0.5 * ((df["h_l30_rf"] + df["a_l30_ra"]) + (df["a_l30_rf"] + df["h_l30_ra"]))
        df["total_gap_l30"] = df["exp_total_l30"] - df["total_line"]
        assert_pre_holdout(df, "game_date", "MLB")
        df.to_parquet(OUT_DIR / "mlb_games_pit.parquet", index=False)


def main():
    con = duckdb.connect(LAKE, read_only=True)
    build_nfl(con)
    build_nba(con)
    build_nhl(con)
    build_ncaab(con)
    build_ncaaf(con)
    build_mlb(con)
    print("ALL 6 SPORT DATASETS BUILT SUCCESSFULLY.")


if __name__ == "__main__":
    main()
