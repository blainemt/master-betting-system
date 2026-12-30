#!/usr/bin/env python3
"""
Export strictly point-in-time, pre-holdout (< 2026-12-28) datasets from data/lake/lake.duckdb
(read-only) and batch22 prop_dataset.parquet for the GPU Evolutionary Bettor Society (GB-210).

Outputs compact .parquet files in research/bettor_society/data/ with:
  - meta columns: season, era, game_date, game_id
  - target: y (binary 0/1 main-line outcome)
  - market_p: market implied probability of y=1 (0.50 for spreads/totals if vig-free)
  - alt_y_over, alt_y_under: realistic ~0.89-implied side-first alt-line outcomes (1 if alt hits)
  - numeric point-in-time feature columns (prefixed f_)
"""
import json
import os
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
LAKE = ROOT / "data/lake/lake.duckdb"
PROP_PARQUET = ROOT / "research/runpod_gpu/batch22_build/data/prop_dataset.parquet"
OUT_DIR = ROOT / "research/bettor_society/data"
OUT_DIR.mkdir(parents=True, exist_ok=True)

HOLDOUT_DATE = "2026-12-28"

def assert_no_holdout(df: pd.DataFrame, name: str):
    if "game_date" in df.columns:
        mx = pd.to_datetime(df["game_date"]).max()
        assert mx < pd.Timestamp(HOLDOUT_DATE), f"HOLDOUT VIOLATION in {name}: max date {mx}"

def ml_to_prob(ml):
    ml = pd.to_numeric(ml, errors="coerce")
    p = np.where(ml < 0, (-ml) / (-ml + 100.0), 100.0 / (ml + 100.0))
    return np.clip(p, 0.02, 0.98)

def save_market(df: pd.DataFrame, name: str, feature_cols: list[str], meta: dict):
    assert_no_holdout(df, name)
    df = df.dropna(subset=["y"]).copy()
    df["y"] = df["y"].astype(np.float32)
    if "market_p" not in df.columns:
        df["market_p"] = 0.5
    df["market_p"] = df["market_p"].fillna(0.5).clip(0.02, 0.98).astype(np.float32)

    # Keep only valid numeric feature cols with variance
    valid_feats = []
    for c in feature_cols:
        if c not in df.columns:
            continue
        s = pd.to_numeric(df[c], errors="coerce")
        if s.notna().sum() < max(50, int(0.15 * len(df))):
            continue
        if s.std(skipna=True) is None or np.isnan(s.std(skipna=True)) or s.std(skipna=True) < 1e-8:
            continue
        df[c] = s.astype(np.float32)
        valid_feats.append(c)

    keep = ["era", "season", "game_date", "y", "market_p"]
    for extra in ["alt_hit_pos", "alt_hit_neg", "fav_y", "nbooks", "min_floor", "starter_flag"]:
        if extra in df.columns:
            keep.append(extra)
    keep += valid_feats
    out = df[keep].sort_values(["era", "game_date"]).reset_index(drop=True)
    out_path = OUT_DIR / f"{name}.parquet"
    out.to_parquet(out_path, index=False)
    eras = sorted(out["era"].unique().tolist())
    info = {
        "name": name,
        "rows": int(len(out)),
        "n_features": len(valid_feats),
        "features": valid_feats,
        "eras": eras,
        "n_eras": len(eras),
        "base_rate": float(out["y"].mean()),
        "max_date": str(pd.to_datetime(out["game_date"]).max().date()),
        **meta,
    }
    print(f"[EXPORT] {name:18s}: {len(out):6d} rows | {len(valid_feats):3d} feats | {len(eras):2d} eras | max={info['max_date']}")
    return info

def build_team_pair_sql(table: str, cols: list[str], extra_where: str = "") -> str:
    h_sel = ", ".join([f"h.{c} AS f_h_{c}" for c in cols])
    a_sel = ", ".join([f"a.{c} AS f_a_{c}" for c in cols])
    d_sel = ", ".join([f"(h.{c} - a.{c}) AS f_d_{c}" for c in cols])
    w = f"AND {extra_where}" if extra_where else ""
    return f"""
    SELECT
        h.season, h.game_id, h.game_date,
        h.pts AS h_pts, a.pts AS a_pts,
        (h.pts - a.pts) AS margin,
        (h.pts + a.pts) AS total_pts,
        CAST(h.win AS INT) AS h_win,
        {h_sel}, {a_sel}, {d_sel}
    FROM {table} h
    JOIN {table} a ON h.game_id = a.game_id AND h.is_home = TRUE AND a.is_home = FALSE
    WHERE h.is_holdout = FALSE AND a.is_holdout = FALSE
      AND h.game_date < '{HOLDOUT_DATE}'
      {w}
    """

def main():
    con = duckdb.connect(str(LAKE), read_only=True)
    manifest = {}

    # ================= 1. NBA (ML, SPREAD, TOTAL) =================
    nba_cols = [
        "rest_days", "is_b2b", "games_played_prior",
        "l5_off_rtg", "l5_def_rtg", "l5_pace", "l5_efg_pct", "l5_margin",
        "l10_off_rtg", "l10_def_rtg", "l10_pace", "l10_efg_pct",
        "l10_fg3a_rate", "l10_tov_pct", "l10_orb_pct", "l10_ft_rate", "l10_pip", "l10_margin",
        "l20_off_rtg", "l20_def_rtg", "l20_pace"
    ]
    nba = con.execute(f"""
        WITH pairs AS ({build_team_pair_sql('gold_nba_team_features', nba_cols)}),
        cl AS (
            SELECT game_id,
                   MEDIAN(home_spread) AS home_spread,
                   MEDIAN(total) AS closing_total,
                   MEDIAN(home_ml) AS home_ml,
                   MEDIAN(away_ml) AS away_ml,
                   COUNT(DISTINCT provider_id) AS nbooks
            FROM nba_closing_lines_espn
            WHERE is_holdout = FALSE AND game_date < '{HOLDOUT_DATE}'
            GROUP BY game_id
        )
        SELECT p.*, cl.home_spread, cl.closing_total, cl.home_ml, cl.away_ml, cl.nbooks
        FROM pairs p LEFT JOIN cl ON p.game_id = cl.game_id
    """).df()
    # Engineered interaction features (point-in-time)
    nba["f_pace_sum"] = nba["f_h_l10_pace"] + nba["f_a_l10_pace"]
    nba["f_off_vs_def_h"] = nba["f_h_l10_off_rtg"] - nba["f_a_l10_def_rtg"]
    nba["f_off_vs_def_a"] = nba["f_a_l10_off_rtg"] - nba["f_h_l10_def_rtg"]
    nba["f_form_accel_h"] = nba["f_h_l5_margin"] - nba["f_h_l10_margin"]
    nba["f_form_accel_a"] = nba["f_a_l5_margin"] - nba["f_a_l10_margin"]
    nba["f_form_accel_d"] = nba["f_form_accel_h"] - nba["f_form_accel_a"]
    nba["f_rest_adv_b2b"] = nba["f_d_rest_days"] - 2.0 * nba["f_d_is_b2b"]
    nba_base_feats = [c for c in nba.columns if c.startswith("f_")]

    # NBA_ML (2008..2026 for deep modern era)
    nba_ml = nba[nba["season"] >= 2008].copy()
    nba_ml["era"] = nba_ml["season"].astype(int)
    nba_ml["y"] = nba_ml["h_win"]
    p_h = ml_to_prob(nba_ml["home_ml"])
    p_a = ml_to_prob(nba_ml["away_ml"])
    nba_ml["market_p"] = np.where(nba_ml["home_ml"].notna() & nba_ml["away_ml"].notna(), p_h / (p_h + p_a), 0.58)
    # Alt line ~0.89 implied for NBA ML: +12.5 alt spread (approx 1.25 SD = ~15.5 pts? Wait: NBA margin SD ~13.5, z=1.22 -> +16.5 pts for 89%!)
    nba_ml["alt_hit_pos"] = (nba_ml["margin"] > -14.5).astype(np.float32)
    nba_ml["alt_hit_neg"] = (nba_ml["margin"] < 14.5).astype(np.float32)
    manifest["NBA_ML"] = save_market(nba_ml, "NBA_ML", nba_base_feats, {"sport": "NBA", "market": "ML"})

    # NBA_SPREAD (2014..2024 with ESPN closing spread)
    nba_sp = nba[nba["home_spread"].notna() & ((nba["margin"] + nba["home_spread"]).abs() > 1e-6)].copy()
    nba_sp["era"] = nba_sp["season"].astype(int)
    nba_sp["f_closing_spread"] = nba_sp["home_spread"]
    nba_sp["f_closing_total"] = nba_sp["closing_total"]
    nba_sp["f_nbooks"] = nba_sp["nbooks"]
    nba_sp["y"] = ((nba_sp["margin"] + nba_sp["home_spread"]) > 0).astype(np.float32)
    nba_sp["market_p"] = 0.5
    # Side-first alt line (~0.89 ask): +14.5 pts cushion from closing spread (NBA ATS margin SD ~12.2 -> +14.5 is ~1.19 SD -> ~88.3%)
    nba_sp["alt_hit_pos"] = ((nba_sp["margin"] + nba_sp["home_spread"]) > -14.5).astype(np.float32)
    nba_sp["alt_hit_neg"] = ((nba_sp["margin"] + nba_sp["home_spread"]) < 14.5).astype(np.float32)
    manifest["NBA_SPREAD"] = save_market(nba_sp, "NBA_SPREAD", nba_base_feats + ["f_closing_spread", "f_closing_total", "f_nbooks"], {"sport": "NBA", "market": "SPREAD"})

    # NBA_TOTAL
    nba_tot = nba[nba["closing_total"].notna() & ((nba["total_pts"] - nba["closing_total"]).abs() > 1e-6)].copy()
    nba_tot["era"] = nba_tot["season"].astype(int)
    nba_tot["f_closing_spread"] = nba_tot["home_spread"]
    nba_tot["f_closing_total"] = nba_tot["closing_total"]
    nba_tot["f_nbooks"] = nba_tot["nbooks"]
    nba_tot["y"] = (nba_tot["total_pts"] > nba_tot["closing_total"]).astype(np.float32)
    nba_tot["market_p"] = 0.5
    # NBA total SD ~18.5 -> 22.5 pt cushion ~1.22 SD -> ~88.8%
    nba_tot["alt_hit_pos"] = ((nba_tot["total_pts"] - nba_tot["closing_total"]) > -22.5).astype(np.float32)
    nba_tot["alt_hit_neg"] = ((nba_tot["total_pts"] - nba_tot["closing_total"]) < 22.5).astype(np.float32)
    manifest["NBA_TOTAL"] = save_market(nba_tot, "NBA_TOTAL", nba_base_feats + ["f_closing_spread", "f_closing_total", "f_nbooks"], {"sport": "NBA", "market": "TOTAL"})

    # ================= 2. NFL (SPREAD, TOTAL, ML — 1999..2026) =================
    nfl_cols = [
        "rest_days", "games_played_prior",
        "l4_pts_for", "l4_pts_against", "l4_margin", "l4_pass_epa", "l4_rush_epa", "l4_cpoe",
        "l8_margin", "l8_pass_epa", "l8_rush_epa"
    ]
    nfl = con.execute(f"""
        SELECT h.season, h.week, h.game_id, h.game_date,
               h.pts AS h_pts, a.pts AS a_pts,
               (h.pts - a.pts) AS margin, (h.pts + a.pts) AS total_pts,
               CAST(h.win AS INT) AS h_win,
               h.closing_spread, h.closing_total, h.closing_ml AS home_ml, a.closing_ml AS away_ml,
               {", ".join([f"h.{c} AS f_h_{c}" for c in nfl_cols])},
               {", ".join([f"a.{c} AS f_a_{c}" for c in nfl_cols])},
               {", ".join([f"(h.{c} - a.{c}) AS f_d_{c}" for c in nfl_cols])}
        FROM gold_nfl_team_features h
        JOIN gold_nfl_team_features a ON h.game_id = a.game_id AND h.is_home = TRUE AND a.is_home = FALSE
        WHERE h.is_holdout = FALSE AND a.is_holdout = FALSE AND h.game_date < '{HOLDOUT_DATE}'
    """).df()
    nfl["f_week"] = nfl["week"]
    nfl["f_closing_spread"] = nfl["closing_spread"]
    nfl["f_closing_total"] = nfl["closing_total"]
    nfl["f_epa_sum_h"] = nfl["f_h_l8_pass_epa"] + nfl["f_h_l8_rush_epa"]
    nfl["f_epa_sum_a"] = nfl["f_a_l8_pass_epa"] + nfl["f_a_l8_rush_epa"]
    nfl["f_epa_diff"] = nfl["f_epa_sum_h"] - nfl["f_epa_sum_a"]
    nfl["f_form_accel_d"] = nfl["f_d_l4_margin"] - nfl["f_d_l8_margin"]
    nfl_feats = [c for c in nfl.columns if c.startswith("f_")]

    # NFL_SPREAD (2004..2026 — 23 seasons!)
    nfl_sp = nfl[(nfl["season"] >= 2004) & nfl["closing_spread"].notna() & ((nfl["margin"] + nfl["closing_spread"]).abs() > 1e-6)].copy()
    # Note: check sign convention of NFL closing_spread in gold_nfl_team_features!
    # In nflverse, spread_line is positive when home is favored; let's check correlation with margin!
    corr_sp = nfl_sp["closing_spread"].corr(nfl_sp["margin"])
    # If corr_sp > 0, closing_spread is home_favored_by (so home covers when margin > closing_spread)
    # If corr_sp < 0, closing_spread is home_spread (so home covers when margin + closing_spread > 0)
    sp_diff = (nfl_sp["margin"] - nfl_sp["closing_spread"]) if corr_sp > 0 else (nfl_sp["margin"] + nfl_sp["closing_spread"])
    nfl_sp = nfl_sp[sp_diff.abs() > 1e-6].copy()
    sp_diff = sp_diff.loc[nfl_sp.index]
    nfl_sp["era"] = nfl_sp["season"].astype(int)
    nfl_sp["y"] = (sp_diff > 0).astype(np.float32)
    nfl_sp["market_p"] = 0.5
    # NFL ATS SD ~13.4 -> +16.5 pt cushion ~1.23 SD -> ~89%
    nfl_sp["alt_hit_pos"] = (sp_diff > -16.5).astype(np.float32)
    nfl_sp["alt_hit_neg"] = (sp_diff < 16.5).astype(np.float32)
    manifest["NFL_SPREAD"] = save_market(nfl_sp, "NFL_SPREAD", nfl_feats, {"sport": "NFL", "market": "SPREAD", "spread_corr": float(corr_sp)})

    # NFL_TOTAL
    nfl_tot = nfl[(nfl["season"] >= 2004) & nfl["closing_total"].notna() & ((nfl["total_pts"] - nfl["closing_total"]).abs() > 1e-6)].copy()
    nfl_tot["era"] = nfl_tot["season"].astype(int)
    nfl_tot["y"] = (nfl_tot["total_pts"] > nfl_tot["closing_total"]).astype(np.float32)
    nfl_tot["market_p"] = 0.5
    nfl_tot["alt_hit_pos"] = ((nfl_tot["total_pts"] - nfl_tot["closing_total"]) > -16.5).astype(np.float32)
    nfl_tot["alt_hit_neg"] = ((nfl_tot["total_pts"] - nfl_tot["closing_total"]) < 16.5).astype(np.float32)
    manifest["NFL_TOTAL"] = save_market(nfl_tot, "NFL_TOTAL", nfl_feats, {"sport": "NFL", "market": "TOTAL"})

    # NFL_ML
    nfl_ml = nfl[nfl["season"] >= 2004].copy()
    nfl_ml["era"] = nfl_ml["season"].astype(int)
    nfl_ml["y"] = nfl_ml["h_win"]
    p_h = ml_to_prob(nfl_ml["home_ml"])
    p_a = ml_to_prob(nfl_ml["away_ml"])
    nfl_ml["market_p"] = np.where(nfl_ml["home_ml"].notna() & nfl_ml["away_ml"].notna(), p_h / (p_h + p_a), 0.56)
    nfl_ml["alt_hit_pos"] = (nfl_ml["margin"] > -16.5).astype(np.float32)
    nfl_ml["alt_hit_neg"] = (nfl_ml["margin"] < 16.5).astype(np.float32)
    manifest["NFL_ML"] = save_market(nfl_ml, "NFL_ML", nfl_feats, {"sport": "NFL", "market": "ML"})

    # ================= 3. NHL (ML, TOTAL — 2009..2026) =================
    nhl_cols = [
        "rest_days", "is_b2b", "games_played_prior",
        "l5_xg_for", "l5_xg_against", "l5_xg_pct", "l5_corsi_pct",
        "l10_xg_for", "l10_xg_against", "l10_xg_pct", "l10_xg_pct_5v5",
        "l10_corsi_pct", "l10_fenwick_pct", "l10_hd_shots_for", "l10_hd_shots_against", "l20_xg_pct"
    ]
    nhl = con.execute(f"""
        SELECT h.season, h.game_id, h.game_date,
               h.goals_for AS h_goals, a.goals_for AS a_goals,
               (h.goals_for - a.goals_for) AS margin,
               (h.goals_for + a.goals_for) AS total_goals,
               CAST(h.win AS INT) AS h_win,
               {", ".join([f"h.{c} AS f_h_{c}" for c in nhl_cols])},
               {", ".join([f"a.{c} AS f_a_{c}" for c in nhl_cols])},
               {", ".join([f"(h.{c} - a.{c}) AS f_d_{c}" for c in nhl_cols])}
        FROM gold_nhl_team_features h
        JOIN gold_nhl_team_features a ON h.game_id = a.game_id AND h.is_home = TRUE AND a.is_home = FALSE
        WHERE h.is_holdout = FALSE AND a.is_holdout = FALSE AND h.game_date < '{HOLDOUT_DATE}'
    """).df()
    nhl["f_xg_sum"] = nhl["f_h_l10_xg_for"] + nhl["f_a_l10_xg_for"] + nhl["f_h_l10_xg_against"] + nhl["f_a_l10_xg_against"]
    nhl["f_hd_diff"] = (nhl["f_h_l10_hd_shots_for"] - nhl["f_h_l10_hd_shots_against"]) - (nhl["f_a_l10_hd_shots_for"] - nhl["f_a_l10_hd_shots_against"])
    nhl["f_xg_accel_d"] = nhl["f_d_l5_xg_pct"] - nhl["f_d_l20_xg_pct"]
    nhl_feats = [c for c in nhl.columns if c.startswith("f_")]

    nhl_ml = nhl[nhl["season"] >= 2010].copy()
    nhl_ml["era"] = nhl_ml["season"].astype(int)
    nhl_ml["y"] = nhl_ml["h_win"]
    nhl_ml["market_p"] = 0.54
    # NHL alt puckline +2.5 goals (~89% hit rate)
    nhl_ml["alt_hit_pos"] = (nhl_ml["margin"] > -2.5).astype(np.float32)
    nhl_ml["alt_hit_neg"] = (nhl_ml["margin"] < 2.5).astype(np.float32)
    manifest["NHL_ML"] = save_market(nhl_ml, "NHL_ML", nhl_feats, {"sport": "NHL", "market": "ML"})

    # NHL_TOTAL (vs standard 5.5/6.0 line: use 5.5 for <=2021, 6.0 for >=2022 excluding pushes)
    nhl_tot = nhl[nhl["season"] >= 2010].copy()
    nhl_tot["std_line"] = np.where(nhl_tot["season"] <= 2021, 5.5, 6.0)
    nhl_tot = nhl_tot[(nhl_tot["total_goals"] - nhl_tot["std_line"]).abs() > 1e-6].copy()
    nhl_tot["era"] = nhl_tot["season"].astype(int)
    nhl_tot["y"] = (nhl_tot["total_goals"] > nhl_tot["std_line"]).astype(np.float32)
    nhl_tot["market_p"] = 0.5
    nhl_tot["alt_hit_pos"] = (nhl_tot["total_goals"] >= 3.5).astype(np.float32)
    nhl_tot["alt_hit_neg"] = (nhl_tot["total_goals"] <= 8.5).astype(np.float32)
    manifest["NHL_TOTAL"] = save_market(nhl_tot, "NHL_TOTAL", nhl_feats, {"sport": "NHL", "market": "TOTAL"})

    # ================= 4. NCAAB (SPREAD, TOTAL, ML) =================
    ncaab_cols = [
        "rest_days", "games_played_prior",
        "l5_off_rtg", "l5_def_rtg", "l5_tempo", "l5_margin",
        "l10_off_rtg", "l10_def_rtg", "l10_tempo", "l10_efg_pct",
        "l10_tov_pct", "l10_orb_pct", "l10_ft_rate", "tempo_decay_vs_season"
    ]
    ncaab = con.execute(f"""
        WITH pairs AS ({build_team_pair_sql('gold_ncaab_team_features', ncaab_cols, "h.season >= 2018")}),
        cl AS (
            SELECT CAST(game_id AS VARCHAR) AS gid,
                   MEDIAN(home_spread) AS home_spread,
                   MEDIAN(total) AS closing_total,
                   MEDIAN(home_ml) AS home_ml,
                   MEDIAN(away_ml) AS away_ml
            FROM ncaab_closing_lines
            GROUP BY 1
        )
        SELECT p.*, cl.home_spread, cl.closing_total, cl.home_ml, cl.away_ml
        FROM pairs p LEFT JOIN cl ON CAST(p.game_id AS VARCHAR) = cl.gid
    """).df()
    ncaab["f_tempo_sum"] = ncaab["f_h_l10_tempo"] + ncaab["f_a_l10_tempo"]
    ncaab["f_off_vs_def_h"] = ncaab["f_h_l10_off_rtg"] - ncaab["f_a_l10_def_rtg"]
    ncaab["f_off_vs_def_a"] = ncaab["f_a_l10_off_rtg"] - ncaab["f_h_l10_def_rtg"]
    ncaab["f_form_accel_d"] = ncaab["f_d_l5_margin"] - (ncaab["f_d_l10_off_rtg"] - ncaab["f_d_l10_def_rtg"])
    ncaab_feats = [c for c in ncaab.columns if c.startswith("f_")]

    # NCAAB_SPREAD (2024..2027 -> split into chronological half-seasons so we have 6-7 eras for walk-forward elections!)
    nc_sp = ncaab[ncaab["home_spread"].notna() & ((ncaab["margin"] + ncaab["home_spread"]).abs() > 1e-6)].copy()
    dt = pd.to_datetime(nc_sp["game_date"])
    # Half-season era: season*2 + (0 if Nov-Jan else 1)
    nc_sp["era"] = nc_sp["season"].astype(int) * 2 + np.where(dt.dt.month.isin([2, 3, 4]), 1, 0)
    nc_sp["f_closing_spread"] = nc_sp["home_spread"]
    nc_sp["f_closing_total"] = nc_sp["closing_total"]
    nc_sp["y"] = ((nc_sp["margin"] + nc_sp["home_spread"]) > 0).astype(np.float32)
    nc_sp["market_p"] = 0.5
    nc_sp["alt_hit_pos"] = ((nc_sp["margin"] + nc_sp["home_spread"]) > -14.5).astype(np.float32)
    nc_sp["alt_hit_neg"] = ((nc_sp["margin"] + nc_sp["home_spread"]) < 14.5).astype(np.float32)
    manifest["NCAAB_SPREAD"] = save_market(nc_sp, "NCAAB_SPREAD", ncaab_feats + ["f_closing_spread", "f_closing_total"], {"sport": "NCAAB", "market": "SPREAD"})

    # NCAAB_TOTAL
    nc_tot = ncaab[ncaab["closing_total"].notna() & ((ncaab["total_pts"] - ncaab["closing_total"]).abs() > 1e-6)].copy()
    dt2 = pd.to_datetime(nc_tot["game_date"])
    nc_tot["era"] = nc_tot["season"].astype(int) * 2 + np.where(dt2.dt.month.isin([2, 3, 4]), 1, 0)
    nc_tot["f_closing_spread"] = nc_tot["home_spread"]
    nc_tot["f_closing_total"] = nc_tot["closing_total"]
    nc_tot["y"] = (nc_tot["total_pts"] > nc_tot["closing_total"]).astype(np.float32)
    nc_tot["market_p"] = 0.5
    nc_tot["alt_hit_pos"] = ((nc_tot["total_pts"] - nc_tot["closing_total"]) > -19.5).astype(np.float32)
    nc_tot["alt_hit_neg"] = ((nc_tot["total_pts"] - nc_tot["closing_total"]) < 19.5).astype(np.float32)
    manifest["NCAAB_TOTAL"] = save_market(nc_tot, "NCAAB_TOTAL", ncaab_feats + ["f_closing_spread", "f_closing_total"], {"sport": "NCAAB", "market": "TOTAL"})

    # NCAAB_ML (2018..2027 — 10 seasons!)
    nc_ml = ncaab.copy()
    nc_ml["era"] = nc_ml["season"].astype(int)
    nc_ml["y"] = nc_ml["h_win"]
    p_h = ml_to_prob(nc_ml["home_ml"])
    p_a = ml_to_prob(nc_ml["away_ml"])
    nc_ml["market_p"] = np.where(nc_ml["home_ml"].notna() & nc_ml["away_ml"].notna(), p_h / (p_h + p_a), 0.65)
    nc_ml["alt_hit_pos"] = (nc_ml["margin"] > -14.5).astype(np.float32)
    nc_ml["alt_hit_neg"] = (nc_ml["margin"] < 14.5).astype(np.float32)
    manifest["NCAAB_ML"] = save_market(nc_ml, "NCAAB_ML", ncaab_feats, {"sport": "NCAAB", "market": "ML"})

    # ================= 5. NCAAF (ML 2010..2026 + SPREAD/TOTAL 2023..2024) =================
    ncaaf_cols = [
        "rest_days", "games_played_prior", "neutral_site", "conference_game",
        "l4_pts_for", "l4_pts_against", "l4_margin", "l4_win_pct", "l8_margin", "season_win_pct"
    ]
    ncaaf = con.execute(f"""
        WITH pairs AS ({build_team_pair_sql('gold_ncaaf_team_features', ncaaf_cols, "h.season >= 2010")}),
        cl AS (
            SELECT CAST(game_id AS VARCHAR) AS gid,
                   MEDIAN(home_spread) AS home_spread,
                   MEDIAN(total) AS closing_total
            FROM ncaaf_closing_lines_espn
            WHERE is_holdout = FALSE AND game_date < '{HOLDOUT_DATE}'
            GROUP BY 1
        )
        SELECT p.*, cl.home_spread, cl.closing_total
        FROM pairs p LEFT JOIN cl ON CAST(p.game_id AS VARCHAR) = cl.gid
    """).df()
    ncaaf["f_form_accel_d"] = ncaaf["f_d_l4_margin"] - ncaaf["f_d_l8_margin"]
    ncaaf["f_pts_sum"] = ncaaf["f_h_l4_pts_for"] + ncaaf["f_a_l4_pts_for"] + ncaaf["f_h_l4_pts_against"] + ncaaf["f_a_l4_pts_against"]
    ncaaf_feats = [c for c in ncaaf.columns if c.startswith("f_")]

    cf_ml = ncaaf.copy()
    cf_ml["era"] = cf_ml["season"].astype(int)
    cf_ml["y"] = cf_ml["h_win"]
    cf_ml["market_p"] = 0.60
    cf_ml["alt_hit_pos"] = (cf_ml["margin"] > -17.5).astype(np.float32)
    cf_ml["alt_hit_neg"] = (cf_ml["margin"] < 17.5).astype(np.float32)
    manifest["NCAAF_ML"] = save_market(cf_ml, "NCAAF_ML", ncaaf_feats, {"sport": "NCAAF", "market": "ML"})

    cf_sp = ncaaf[ncaaf["home_spread"].notna() & ((ncaaf["margin"] + ncaaf["home_spread"]).abs() > 1e-6)].copy()
    dt_cf = pd.to_datetime(cf_sp["game_date"])
    # Split 2023-2024 into 6 chronological monthly eras (Sep/Oct/Nov-Dec per season)
    cf_sp["era"] = cf_sp["season"].astype(int) * 10 + np.clip(dt_cf.dt.month, 9, 11)
    cf_sp["f_closing_spread"] = cf_sp["home_spread"]
    cf_sp["f_closing_total"] = cf_sp["closing_total"]
    cf_sp["y"] = ((cf_sp["margin"] + cf_sp["home_spread"]) > 0).astype(np.float32)
    cf_sp["market_p"] = 0.5
    cf_sp["alt_hit_pos"] = ((cf_sp["margin"] + cf_sp["home_spread"]) > -17.5).astype(np.float32)
    cf_sp["alt_hit_neg"] = ((cf_sp["margin"] + cf_sp["home_spread"]) < 17.5).astype(np.float32)
    manifest["NCAAF_SPREAD"] = save_market(cf_sp, "NCAAF_SPREAD", ncaaf_feats + ["f_closing_spread", "f_closing_total"], {"sport": "NCAAF", "market": "SPREAD"})

    # ================= 6. MLB (ML 2008..2025 — 18 seasons!) =================
    mlb_cols = [
        "rest_days", "games_played_prior",
        "l5_runs_for", "l5_runs_against", "l5_run_diff",
        "l15_runs_for", "l15_runs_against", "l15_win_pct", "l30_run_diff"
    ]
    mlb = con.execute(f"""
        SELECT h.season, h.game_id, h.game_date,
               h.runs_for AS h_runs, a.runs_for AS a_runs,
               (h.runs_for - a.runs_for) AS margin,
               (h.runs_for + a.runs_for) AS total_runs,
               CAST(h.win AS INT) AS h_win,
               {", ".join([f"h.{c} AS f_h_{c}" for c in mlb_cols])},
               {", ".join([f"a.{c} AS f_a_{c}" for c in mlb_cols])},
               {", ".join([f"(h.{c} - a.{c}) AS f_d_{c}" for c in mlb_cols])}
        FROM gold_mlb_team_features h
        JOIN gold_mlb_team_features a ON h.game_id = a.game_id AND h.is_home = TRUE AND a.is_home = FALSE
        WHERE h.is_holdout = FALSE AND a.is_holdout = FALSE AND h.season >= 2008 AND h.game_date < '{HOLDOUT_DATE}'
    """).df()
    mlb["f_run_sum"] = mlb["f_h_l15_runs_for"] + mlb["f_a_l15_runs_for"] + mlb["f_h_l15_runs_against"] + mlb["f_a_l15_runs_against"]
    mlb["f_form_accel_d"] = mlb["f_d_l5_run_diff"] - mlb["f_d_l30_run_diff"]
    mlb_feats = [c for c in mlb.columns if c.startswith("f_")]

    mlb["era"] = mlb["season"].astype(int)
    mlb["y"] = mlb["h_win"]
    mlb["market_p"] = 0.54
    mlb["alt_hit_pos"] = (mlb["margin"] > -3.5).astype(np.float32)
    mlb["alt_hit_neg"] = (mlb["margin"] < 3.5).astype(np.float32)
    manifest["MLB_ML"] = save_market(mlb, "MLB_ML", mlb_feats, {"sport": "MLB", "market": "ML"})

    # ================= 7. NBA PLAYER PROPS (PTS, REB, AST, 3PM — 72,950 props!) =================
    if PROP_PARQUET.exists():
        props = con.execute(f"SELECT * FROM read_parquet('{PROP_PARQUET}') WHERE slate < '{HOLDOUT_DATE}' AND did_not_play = FALSE").df()
        props["game_date"] = pd.to_datetime(props["slate"])
        # Chronological bi-monthly eras (Oct-Nov, Dec-Jan, Feb-Mar, Apr-Jun per season -> ~8 eras!)
        props["era"] = props["game_date"].dt.year * 10 + ((props["game_date"].dt.month - 1) // 2)
        props["y"] = props["over_hit"].astype(np.float32)
        props["market_p"] = props["p_over"].astype(np.float32)
        props["min_floor"] = props["r_min_floor5"].fillna(props["min10"]).fillna(0).astype(np.float32)
        props["starter_flag"] = props["starter_now"].fillna(0).astype(np.float32)

        # Select rich point-in-time feature groups (explicitly excluding outcome/leakage cols!)
        prop_feat_candidates = [
            "line", "p_over", "nbooks", "p_over_open", "p_move", "line_move_down",
            "p_over_std", "p_over_range", "p_over_skew", "avg_vig", "min_vig",
            "p_over_sharp", "p_over_soft", "p_sharp_minus_soft", "p_fd_minus_dk", "p_bol_minus_mean",
            "p_move_mean", "p_move_max_abs", "line_move_mean", "n_snaps",
            "min_ewm10", "prev_min", "vacated_min", "opp_vacated_min", "own_miss", "opp_miss",
            "crew_z", "rest_days", "travel_miles", "tz_shift", "b2b", "rest_adv",
            "t_pace", "ot_pace", "t_net_rtg", "ot_net_rtg", "t_def_rtg", "ot_def_rtg",
            "starter_now", "star", "first_back", "blowout_sens", "home_1", "n_prior",
            "dvp_posg_pts", "dvp_posg_reb", "dvp_posg_ast", "dvp_posg_tpm",
            "min10", "min3", "stat10", "stat_sd",
            "days_since_prev", "prev1_min", "prev2_min", "prev1_starter",
            "r_min5", "r_min20", "r_min_sd10", "r_min_floor5", "r_min_ceil5", "r_start5", "r_start20",
            "r_pts5", "r_pts20", "r_reb5", "r_reb20", "r_ast5", "r_ast20", "r_thr5", "r_thr20",
            "r_pts_pm10", "r_reb_pm10", "r_ast_pm10", "r_thr_pm10",
            "r_fga10", "r_fg3a10", "r_fta10", "r_oreb10", "r_dreb10", "r_tov10", "r_fouls10",
            "r_usg_pm10", "r_usg_pm5", "r_ts10", "r_fg3pct10", "r_fouls_pm10",
            "own_l10_off", "own_l10_def", "own_l10_pace", "own_l10_margin",
            "opp_l10_off", "opp_l10_def", "opp_l10_pace", "opp_l10_margin",
            "opp_rest_days", "opp_is_b2b",
            "ps_ra_fga", "ps_ra_fgp", "ps_paint_fga", "ps_c3_fga", "ps_atb3_fga"
        ]
        # Add engineered features
        props["f_stat_vs_line"] = props["stat10"] - props["line"]
        props["f_stat_z"] = (props["stat10"] - props["line"]) / (props["stat_sd"].clip(lower=0.5))
        props["f_min_trend"] = props["r_min5"] - props["r_min20"]
        props["f_pace_sum"] = props["t_pace"] + props["ot_pace"]
        props["f_net_rtg_diff"] = props["t_net_rtg"] - props["ot_net_rtg"]
        props["f_blowout_abs"] = (props["t_net_rtg"] - props["ot_net_rtg"]).abs()
        props["f_min_cv"] = props["r_min_sd10"] / props["r_min20"].clip(lower=5.0)
        for c in prop_feat_candidates:
            if c in props.columns:
                props[f"f_{c}"] = props[c]
        prop_feats = [c for c in props.columns if c.startswith("f_")]

        # Alt line survival (~0.89 ask): side-first lower YES rung / higher NO rung (~1.2 SD cushion)
        alt_cushion_sd = 1.20
        sd_est = props["stat_sd"].fillna(props["line"] * 0.35).clip(lower=1.0)
        props["alt_hit_pos"] = (props["actual"] >= (props["line"] - alt_cushion_sd * sd_est)).astype(np.float32)
        props["alt_hit_neg"] = (props["actual"] <= (props["line"] + alt_cushion_sd * sd_est)).astype(np.float32)

        for mkt, short in [("player_points", "NBA_PROP_PTS"), ("player_rebounds", "NBA_PROP_REB"),
                           ("player_assists", "NBA_PROP_AST"), ("player_threes", "NBA_PROP_3PM")]:
            sub = props[props["market"] == mkt].copy()
            if len(sub) >= 500:
                manifest[short] = save_market(sub, short, prop_feats, {"sport": "NBA_PROP", "market": short})

    with open(OUT_DIR / "manifest.json", "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"\nDone! Exported {len(manifest)} sport×market societies to {OUT_DIR}")

if __name__ == "__main__":
    main()
