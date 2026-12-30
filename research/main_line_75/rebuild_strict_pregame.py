#!/usr/bin/env python3
"""Rebuild NBA, NHL, and NCAAF datasets with STRICT pregame filter (snapshot_ts < commence_time AND book_last_update < commence_time).
Also adds sharp-vs-soft book features and open-to-close line movement."""
from pathlib import Path
import duckdb, numpy as np, pandas as pd

OUT_DIR = Path("/workspace/master-betting/research/main_line_75/datasets")
LAKE = "/workspace/master-betting/data/lake/lake.duckdb"
HOLDOUT_START = "2026-12-28"
SHARP_SQL = "('circa', 'betonlineag', 'lowvig', 'pinnacle', 'bookmaker', 'heritage', 'bovada')"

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

def check_pregame_ml(df, name):
    mx = str(df["game_date"].max())[:10]
    assert mx < HOLDOUT_START, f"Holdout leak in {name}: {mx}"
    print(f"  [{name}] rows={len(df):,}, date={str(df['game_date'].min())[:10]}..{mx}")
    for s, g in df.groupby("season"):
        m = g["p_mkt_ml_home"].notna() & g["y_ml_home"].notna()
        if m.sum() >= 30:
            acc = ((g.loc[m, "p_mkt_ml_home"] >= 0.5) == g.loc[m, "y_ml_home"]).mean()
            print(f"    season {int(s)}: n={m.sum():4d}, pregame_mkt_ml_acc={acc:.4f}")

con = duckdb.connect(LAKE, read_only=True)

# 1. NBA: keep ESPN 2016-2024, rebuild OddsAPI 2025-2027 strictly pregame
print("Rebuilding NBA strictly pregame...")
nba_old = pd.read_parquet(OUT_DIR / "nba_games_pit.parquet")
df_espn = nba_old[nba_old["season"] <= 2024].copy()
df_espn["sharp_spread_diff"] = np.nan
df_espn["sharp_total_diff"] = np.nan
df_espn["ml_prob_move"] = np.nan

q_nba = f"""
WITH snaps AS (
    SELECT
        event_id, CAST(SUBSTR(commence_time, 1, 10) AS VARCHAR) AS utc_date,
        home_team, away_team, market, outcome, point, price, bookmaker, snapshot_ts,
        ROW_NUMBER() OVER (PARTITION BY event_id, bookmaker, market, outcome ORDER BY snapshot_ts DESC) AS rn_close,
        ROW_NUMBER() OVER (PARTITION BY event_id, bookmaker, market, outcome ORDER BY snapshot_ts ASC) AS rn_open
    FROM oddsapi_nba_game_snapshots
    WHERE commence_time < '{HOLDOUT_START}' AND commence_time >= '2024-10-01'
      AND snapshot_ts < commence_time
      AND COALESCE(book_last_update, snapshot_ts) < commence_time
      AND market IN ('h2h', 'spreads', 'totals')
),
close_ev AS (
    SELECT
        event_id, utc_date, home_team, away_team,
        MEDIAN(CASE WHEN market='spreads' AND outcome=home_team THEN point END) AS home_spread,
        STDDEV_SAMP(CASE WHEN market='spreads' AND outcome=home_team THEN point END) AS spread_std,
        MEDIAN(CASE WHEN market='spreads' AND outcome=home_team AND bookmaker IN {SHARP_SQL} THEN point END) AS sharp_home_spread,
        MEDIAN(CASE WHEN market='spreads' AND outcome=home_team THEN price END) AS home_spread_odds,
        MEDIAN(CASE WHEN market='spreads' AND outcome=away_team THEN price END) AS away_spread_odds,
        MEDIAN(CASE WHEN market='totals' AND outcome='Over' THEN point END) AS total_line,
        STDDEV_SAMP(CASE WHEN market='totals' AND outcome='Over' THEN point END) AS total_std,
        MEDIAN(CASE WHEN market='totals' AND outcome='Over' AND bookmaker IN {SHARP_SQL} THEN point END) AS sharp_total_line,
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
        MEDIAN(CASE WHEN market='totals' AND outcome='Over' THEN point END) AS open_total_line,
        MEDIAN(CASE WHEN market='h2h' AND outcome=home_team THEN price END) AS open_home_ml,
        MEDIAN(CASE WHEN market='h2h' AND outcome=away_team THEN price END) AS open_away_ml
    FROM snaps WHERE rn_open = 1
    GROUP BY event_id
),
sched AS (
    SELECT id AS game_id, season, CAST(game_date AS VARCHAR) AS game_date,
           home_display_name, away_display_name
    FROM nba_schedule
    WHERE CAST(game_date AS VARCHAR) >= '2024-10-01' AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
),
matched AS (
    SELECT
        s.game_id, s.season, s.game_date,
        c.home_spread, COALESCE(c.spread_std, 0.0) AS spread_std,
        (c.sharp_home_spread - c.home_spread) AS sharp_spread_diff,
        c.total_line, COALESCE(c.total_std, 0.0) AS total_std,
        (c.sharp_total_line - c.total_line) AS sharp_total_diff,
        c.home_ml, c.away_ml, c.home_spread_odds, c.away_spread_odds,
        c.over_odds, c.under_odds, c.n_books,
        (c.home_spread - o.open_home_spread) AS spread_move,
        (c.total_line - o.open_total_line) AS total_move,
        o.open_home_ml, o.open_away_ml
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
    (hf.pts - af.pts) AS actual_margin, (hf.pts + af.pts) AS actual_total,
    m.home_spread, m.spread_std, m.total_line, m.total_std,
    m.home_ml, m.away_ml, m.home_spread_odds, m.away_spread_odds,
    m.over_odds, m.under_odds, m.n_books,
    m.spread_move, m.total_move, m.sharp_spread_diff, m.sharp_total_diff,
    m.open_home_ml, m.open_away_ml,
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
df_oa = con.execute(q_nba).df()
df_oa["p_mkt_ml_home"] = devig_pair(am_to_prob(df_oa["home_ml"]), am_to_prob(df_oa["away_ml"]))
df_oa["p_open_ml_home"] = devig_pair(am_to_prob(df_oa["open_home_ml"]), am_to_prob(df_oa["open_away_ml"]))
df_oa["ml_prob_move"] = df_oa["p_mkt_ml_home"] - df_oa["p_open_ml_home"]
df_oa = df_oa.drop(columns=["open_home_ml", "open_away_ml", "p_open_ml_home"])
df_oa["p_mkt_spread_home"] = devig_pair(am_to_prob(df_oa["home_spread_odds"].fillna(-110)), am_to_prob(df_oa["away_spread_odds"].fillna(-110)))
df_oa["p_mkt_total_over"] = devig_pair(am_to_prob(df_oa["over_odds"].fillna(-110)), am_to_prob(df_oa["under_odds"].fillna(-110)))
df_oa["y_spread_home"] = np.where(df_oa["actual_margin"] + df_oa["home_spread"] > 0, 1.0, np.where(df_oa["actual_margin"] + df_oa["home_spread"] < 0, 0.0, np.nan))
df_oa["y_total_over"] = np.where(df_oa["actual_total"] > df_oa["total_line"], 1.0, np.where(df_oa["actual_total"] < df_oa["total_line"], 0.0, np.nan))
df_oa["y_ml_home"] = np.where(df_oa["actual_margin"] > 0, 1.0, np.where(df_oa["actual_margin"] < 0, 0.0, np.nan))
df_oa["rest_diff"] = df_oa["h_rest"] - df_oa["a_rest"]
df_oa["b2b_diff"] = df_oa["h_b2b"].astype(float) - df_oa["a_b2b"].astype(float)
df_oa["h_net_l10"] = df_oa["h_l10_off"] - df_oa["h_l10_def"]
df_oa["a_net_l10"] = df_oa["a_l10_off"] - df_oa["a_l10_def"]
df_oa["net_diff_l10"] = df_oa["h_net_l10"] - df_oa["a_net_l10"]
df_oa["net_diff_l20"] = (df_oa["h_l20_off"] - df_oa["h_l20_def"]) - (df_oa["a_l20_off"] - df_oa["a_l20_def"])
df_oa["net_diff_l5"] = (df_oa["h_l5_off"] - df_oa["h_l5_def"]) - (df_oa["a_l5_off"] - df_oa["a_l5_def"])
df_oa["pace_avg_l10"] = 0.5 * (df_oa["h_l10_pace"] + df_oa["a_l10_pace"])
df_oa["pace_diff_l10"] = df_oa["h_l10_pace"] - df_oa["a_l10_pace"]
df_oa["exp_total_l10"] = df_oa["pace_avg_l10"] * (df_oa["h_l10_off"] + df_oa["a_l10_def"] + df_oa["a_l10_off"] + df_oa["h_l10_def"]) / 200.0
df_oa["total_gap_l10"] = df_oa["exp_total_l10"] - df_oa["total_line"]
df_oa["abs_spread"] = df_oa["home_spread"].abs()

nba_new = pd.concat([df_espn, df_oa[~df_oa["game_id"].isin(set(df_espn["game_id"]))]], ignore_index=True)
check_pregame_ml(nba_new, "NBA_pregame")
nba_new.to_parquet(OUT_DIR / "nba_games_pit.parquet", index=False)

# 2. NHL strictly pregame
print("Rebuilding NHL strictly pregame...")
q_nhl = f"""
WITH snaps AS (
    SELECT
        event_id, CAST(SUBSTR(commence_time, 1, 10) AS VARCHAR) AS utc_date,
        home_team, away_team, market, outcome, point, price, bookmaker, snapshot_ts,
        ROW_NUMBER() OVER (PARTITION BY event_id, bookmaker, market, outcome ORDER BY snapshot_ts DESC) AS rn_close,
        ROW_NUMBER() OVER (PARTITION BY event_id, bookmaker, market, outcome ORDER BY snapshot_ts ASC) AS rn_open
    FROM oddsapi_nhl_game_snapshots
    WHERE commence_time < '{HOLDOUT_START}'
      AND snapshot_ts < commence_time
      AND COALESCE(book_last_update, snapshot_ts) < commence_time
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
        MEDIAN(CASE WHEN market='h2h' AND outcome=home_team AND bookmaker IN {SHARP_SQL} THEN price END) AS sharp_home_ml,
        MEDIAN(CASE WHEN market='h2h' AND outcome=away_team AND bookmaker IN {SHARP_SQL} THEN price END) AS sharp_away_ml,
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
        c.over_odds, c.under_odds, c.home_ml, c.away_ml, c.sharp_home_ml, c.sharp_away_ml, c.n_books,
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
nhl = con.execute(q_nhl).df()
nhl["p_mkt_ml_home"] = devig_pair(am_to_prob(nhl["home_ml"]), am_to_prob(nhl["away_ml"]))
nhl["p_sharp_ml_home"] = devig_pair(am_to_prob(nhl["sharp_home_ml"]), am_to_prob(nhl["sharp_away_ml"]))
nhl["sharp_ml_diff"] = nhl["p_sharp_ml_home"] - nhl["p_mkt_ml_home"]
nhl["p_open_ml_home"] = devig_pair(am_to_prob(nhl["open_home_ml"]), am_to_prob(nhl["open_away_ml"]))
nhl["ml_prob_move"] = nhl["p_mkt_ml_home"] - nhl["p_open_ml_home"]
nhl["p_mkt_spread_home"] = devig_pair(am_to_prob(nhl["home_spread_odds"]), am_to_prob(nhl["away_spread_odds"]))
nhl["p_mkt_total_over"] = devig_pair(am_to_prob(nhl["over_odds"]), am_to_prob(nhl["under_odds"]))
nhl["y_spread_home"] = np.where(nhl["actual_margin"] + nhl["home_spread"] > 0, 1.0, np.where(nhl["actual_margin"] + nhl["home_spread"] < 0, 0.0, np.nan))
nhl["y_total_over"] = np.where(nhl["actual_total"] > nhl["total_line"], 1.0, np.where(nhl["actual_total"] < nhl["total_line"], 0.0, np.nan))
nhl["y_ml_home"] = np.where(nhl["actual_margin"] > 0, 1.0, np.where(nhl["actual_margin"] < 0, 0.0, np.nan))
nhl["rest_diff"] = nhl["h_rest"] - nhl["a_rest"]
nhl["xg_diff_l10"] = nhl["h_l10_xgp"] - nhl["a_l10_xgp"]
nhl["xg5_diff_l10"] = nhl["h_l10_xg5"] - nhl["a_l10_xg5"]
nhl["xg_diff_l20"] = nhl["h_l20_xgp"] - nhl["a_l20_xgp"]
nhl["cf_diff_l10"] = nhl["h_l10_cfp"] - nhl["a_l10_cfp"]
nhl["hd_diff_l10"] = (nhl["h_l10_hdf"] - nhl["h_l10_hda"]) - (nhl["a_l10_hdf"] - nhl["a_l10_hda"])
nhl["exp_total_xg"] = 0.5 * ((nhl["h_l10_xgf"] + nhl["a_l10_xga"]) + (nhl["a_l10_xgf"] + nhl["h_l10_xga"]))
nhl["total_gap_xg"] = nhl["exp_total_xg"] - nhl["total_line"]
check_pregame_ml(nhl, "NHL_pregame")
nhl.to_parquet(OUT_DIR / "nhl_games_pit.parquet", index=False)

# 3. NCAAF strictly pregame (keep ESPN 2023-2024, rebuild OddsAPI 2024-2026 strictly pregame)
print("Rebuilding NCAAF strictly pregame...")
ncaaf_old = pd.read_parquet(OUT_DIR / "ncaaf_games_pit.parquet")
ncaaf_espn = ncaaf_old[ncaaf_old["season"] <= 2024].copy()
q_cf = f"""
WITH snaps AS (
    SELECT
        event_id, CAST(SUBSTR(commence_time, 1, 10) AS VARCHAR) AS utc_date,
        home_team, away_team, market, outcome, point, price, bookmaker, snapshot_ts,
        ROW_NUMBER() OVER (PARTITION BY event_id, bookmaker, market, outcome ORDER BY snapshot_ts DESC) AS rn_close
    FROM oddsapi_ncaaf_game_snapshots
    WHERE commence_time < '{HOLDOUT_START}' AND commence_time >= '2024-08-01'
      AND snapshot_ts < commence_time
      AND COALESCE(book_last_update, snapshot_ts) < commence_time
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
hf AS (SELECT * FROM gold_ncaaf_team_features WHERE is_home = 1 AND CAST(game_date AS VARCHAR) >= '2024-08-01' AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'),
af AS (SELECT * FROM gold_ncaaf_team_features WHERE is_home = 0 AND CAST(game_date AS VARCHAR) >= '2024-08-01' AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'),
sc AS (SELECT game_id, home_team AS home_name, away_team AS away_name FROM ncaaf_schedule),
gpair AS (
    SELECT hf.game_id, hf.season, CAST(hf.game_date AS VARCHAR) AS game_date, hf.week,
           hf.team_abbr AS home_team, af.team_abbr AS away_team,
           sc.home_name, sc.away_name,
           hf.neutral_site, hf.conference_game,
           hf.pts AS home_score, af.pts AS away_score,
           (hf.pts - af.pts) AS actual_margin, (hf.pts + af.pts) AS actual_total,
           hf.rest_days AS h_rest, af.rest_days AS a_rest,
           hf.games_played_prior AS h_gp, af.games_played_prior AS a_gp,
           hf.l4_pts_for AS h_l4_pf, hf.l4_pts_against AS h_l4_pa, hf.l4_margin AS h_l4_m, hf.l4_win_pct AS h_l4_wp, hf.l8_margin AS h_l8_m, hf.season_win_pct AS h_s_wp,
           af.l4_pts_for AS a_l4_pf, af.l4_pts_against AS a_l4_pa, af.l4_margin AS a_l4_m, af.l4_win_pct AS a_l4_wp, af.l8_margin AS a_l8_m, af.season_win_pct AS a_s_wp
    FROM hf INNER JOIN af ON hf.game_id = af.game_id INNER JOIN sc ON hf.game_id = sc.game_id
)
SELECT g.* EXCLUDE (home_name, away_name),
       c.home_spread, COALESCE(c.spread_std, 0.0) AS spread_std,
       c.total_line, COALESCE(c.total_std, 0.0) AS total_std,
       c.home_ml, c.away_ml, c.home_spread_odds, c.away_spread_odds,
       c.over_odds, c.under_odds, c.n_books
FROM gpair g
INNER JOIN close_ev c
  ON (LOWER(c.home_team) LIKE LOWER(g.home_name) || '%' OR LOWER(g.home_name) = LOWER(c.home_team))
 AND (LOWER(c.away_team) LIKE LOWER(g.away_name) || '%' OR LOWER(g.away_name) = LOWER(c.away_team))
 AND ABS(DATE_DIFF('day', CAST(g.game_date AS DATE), CAST(c.utc_date AS DATE))) <= 1
QUALIFY ROW_NUMBER() OVER (PARTITION BY g.game_id ORDER BY c.n_books DESC) = 1
"""
cf_oa = con.execute(q_cf).df()
cf_oa["p_mkt_ml_home"] = devig_pair(am_to_prob(cf_oa["home_ml"]), am_to_prob(cf_oa["away_ml"]))
cf_oa["p_mkt_spread_home"] = devig_pair(am_to_prob(cf_oa["home_spread_odds"].fillna(-110)), am_to_prob(cf_oa["away_spread_odds"].fillna(-110)))
cf_oa["p_mkt_total_over"] = devig_pair(am_to_prob(cf_oa["over_odds"].fillna(-110)), am_to_prob(cf_oa["under_odds"].fillna(-110)))
cf_oa["y_spread_home"] = np.where(cf_oa["actual_margin"] + cf_oa["home_spread"] > 0, 1.0, np.where(cf_oa["actual_margin"] + cf_oa["home_spread"] < 0, 0.0, np.nan))
cf_oa["y_total_over"] = np.where(cf_oa["actual_total"] > cf_oa["total_line"], 1.0, np.where(cf_oa["actual_total"] < cf_oa["total_line"], 0.0, np.nan))
cf_oa["y_ml_home"] = np.where(cf_oa["actual_margin"] > 0, 1.0, np.where(cf_oa["actual_margin"] < 0, 0.0, np.nan))
cf_oa["rest_diff"] = cf_oa["h_rest"] - cf_oa["a_rest"]
cf_oa["l4_margin_diff"] = cf_oa["h_l4_m"] - cf_oa["a_l4_m"]
cf_oa["l8_margin_diff"] = cf_oa["h_l8_m"] - cf_oa["a_l8_m"]
cf_oa["s_wp_diff"] = cf_oa["h_s_wp"] - cf_oa["a_s_wp"]
cf_oa["exp_total_l4"] = 0.5 * ((cf_oa["h_l4_pf"] + cf_oa["a_l4_pa"]) + (cf_oa["a_l4_pf"] + cf_oa["h_l4_pa"]))
cf_oa["total_gap_l4"] = cf_oa["exp_total_l4"] - cf_oa["total_line"]
cf_oa["abs_spread"] = cf_oa["home_spread"].abs()
ncaaf_new = pd.concat([ncaaf_espn, cf_oa[~cf_oa["game_id"].isin(set(ncaaf_espn["game_id"]))]], ignore_index=True)
check_pregame_ml(ncaaf_new, "NCAAF_pregame")
ncaaf_new.to_parquet(OUT_DIR / "ncaaf_games_pit.parquet", index=False)
print("STRICT PREGAME REBUILD COMPLETE.")
