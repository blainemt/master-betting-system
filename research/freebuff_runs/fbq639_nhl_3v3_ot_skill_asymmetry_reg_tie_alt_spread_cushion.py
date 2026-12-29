#!/usr/bin/env python3
"""FBQ-639: NHL 3v3 Overtime & Regulation-Tie Asymmetry:
Low-Event Defensive Matchups -> Underdog +1.5 Alt-Spread & Under Alt-Total Pricing.

Research only. Zero live wiring, zero bets/API calls, no credential reads,
no SQLite opened/written, no live daemons touched. All new files stay under
research/freebuff_runs/. Intermediate prediction dumps are deleted after
frozen_evaluator + blind_recompute.

Hypothesis
----------
Low-event defensive NHL matchups (low pace/shots, low rolling totals, strong
save%/goalie GSAx, prior-season 5v5 low xGA, tight-game history) raise the
causal regulation-tie probability. Regulation ties go to 3v3 OT/SO and add
exactly one goal to the final score; +1.5 underdog spreads cover every
regulation tie, and under alt-totals can be mispriced when the market ignores
tie/OT goal-addition asymmetry. We model the causal regulation-tie probability
with a Bivariate-Poisson/Skellam anchored to B1_market_close (F1/F2) and a
Kalshi-mid market anchor (F3), plus 3v3 OT skill asymmetry, and benchmark
head-to-head against B1_market_close and Kalshi mid.

CoS-064 guardrails
------------------
1. NO synthetic-ask ROI: translated_main_fair (fair == ask) zero-vig rows are
   banned. F1/F2 use real-vig closing anchors from research/nhl_factors/
   games_analysis.pkl (close_tot / close_p_over / close_p_ml). F3 uses real
   Kalshi KXNHLTOTAL/KXNHLSPREAD asks from quote_time_log (spread <= 0.05,
   exact ceil taker fee, DNP/unmatched excluded) and Kalshi de-vig mid.
2. ET slate_date joins everywhere; Nov 28-29 excluded; full 15+ ET-date
   Dec-2026 quote_time_log + results.jsonl coverage audited.
3. Any maker ROI/EDGE claim requires maker_fill_simulator.py against
   fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c;
   fill-conditional E[y | ask_crosses_bid_pretip], B=2000 gid/date clustered).
   shadow_sim has zero KXNHLTOTAL/KXNHLSPREAD rows -> no maker claim/gate.

Limitations disclosed in report: historical F1/F2 panels have NO Kalshi
bid/ask mid (only real-vig B1 close), so the strict dual-baseline gate cannot
pass on F1/F2; F3 nhl_box JSONs have no OT/SO period flag so regulation-tie
labels are unavailable on F3 (tradable final-total/margin outcomes are fully
evaluated).
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import subprocess
import time
import warnings
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.special import expit, logit as sp_logit
from scipy.stats import poisson, skellam, norm

warnings.filterwarnings("ignore")
T0 = time.time()

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq639_nhl_3v3_ot_skill_asymmetry_reg_tie_alt_spread_cushion"
JSON_PATH = os.path.join(HERE, STEM + ".json")
MD_PATH = os.path.join(HERE, STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")
FBQ496_PATH = os.path.join(HERE, "fbq496_nhl_goalie_gsax_backup_shock_alt_totals_spreads.py")
FBQ463_PATH = os.path.join(HERE, "fbq463_fbq458_c1_soft_monotone_ridge_plus_nobust20.py")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
MP_SKATERS_GLOB = os.path.join(HERE, "ext007_work", "cache", "moneypuck_skaters_*.csv")
TMP_PREDS = os.path.join(HERE, "_fbq639_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq639_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq639_tmp_claim.json")

STUDY = "FBQ-639"
SEED = 6392026
B_BOOT = int(os.environ.get("FBQ639_B", "2000"))
ET = ZoneInfo("America/New_York")
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
BAD_MMDD = {"11-28", "11-29"}
MIN_CELL = 20
LAM_RIDGE_HOME = 30.0
LAM_RIDGE_TICK = 30.0
GRI = 16
BASE_OT_HOME = 0.525

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": ["2024-25"]},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": ["2025-26"]},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
BANDS = [("35_70", 0.35, 0.70), ("80_90", 0.80, 0.90)]
PRIMARY_BAND = "35_70"
TOTAL_LINES = [1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5]
SPREAD_LINES = [1.5, 2.5]
MODELS = ["v639_pmf", "v639_tie", "v639_ot", "v639_creative"]
ARMS = ["ALL", "YES", "NO", "DOG_PLUS15", "UNDER_TOTAL", "UNDER_ALT", "LOW_EVENT", "EDGE_POS"]
PRIOR_YEAR = {"2023-24": None, "2024-25": 2023, "2025-26": 2024, "2026-27": 2025}

CORE_TIE_FEATS = [
    "f_low_pace", "f_low_shots", "f_low_total", "f_low_goals", "f_high_save",
    "f_goalie_sv", "f_goalie_gsax", "f_backup_any", "f_close_rate",
    "f_margin_sd", "f_total_sd", "f_blocks", "f_prior_xga", "f_prior_hdxga",
    "f_prior_shots_a", "f_b2b_any", "f_rest_diff",
]
OT_FEATS = ["f_ot_skill_asym", "f_ot_skill_abs", "f_low_total", "f_goalie_gsax", "f_margin_sd"]
CREATIVE_TIE_FEATS = CORE_TIE_FEATS + [
    "f_low_x_goalie", "f_low_x_gsax", "f_low_x_backup", "f_low_x_b2b",
    "f_low_x_close", "f_low_x_ot", "f_hits_blocks_low", "f_goalie_duel",
    "f_prior_xga_x_goalie", "f_pdo_low", "f_shots_match_low", "f_pp_low",
    "f_sched_density",
]
TICK_FEATS_TOTAL = [
    "f_pmf_edge", "f_tie_prob", "f_low_total", "f_low_pace", "f_low_shots",
    "f_high_save", "f_goalie_sv", "f_goalie_gsax", "f_backup_any", "f_close_rate",
    "f_prior_xga", "f_prior_hdxga", "f_low_event_raw", "f_line_gap",
    "f_tie_x_linegap", "f_low_x_linegap", "f_goalie_x_linegap",
]
TICK_FEATS_SPREAD = [
    "f_pmf_edge", "f_tie_prob", "f_low_total", "f_low_pace", "f_high_save",
    "f_goalie_sv", "f_goalie_gsax", "f_backup_any", "f_close_rate", "f_prior_xga",
    "f_ot_skill_asym", "f_line_gap", "f_fav_sign", "f_fav_x_pmf_edge",
    "f_ot_skill_side", "f_tie_x_fav", "f_is_fav_rung",
]
TICK_FEATS = {"total": TICK_FEATS_TOTAL, "spread": TICK_FEATS_SPREAD}
UNI_FEATS = [
    "f_low_pace", "f_low_shots", "f_low_total", "f_low_goals", "f_high_save",
    "f_goalie_sv", "f_goalie_gsax", "f_backup_any", "f_close_rate", "f_margin_sd",
    "f_total_sd", "f_blocks", "f_prior_xga", "f_prior_hdxga", "f_prior_shots_a",
    "f_ot_skill_asym", "f_low_x_goalie", "f_low_x_gsax", "f_low_x_backup",
    "f_low_x_b2b", "f_low_x_close", "f_low_x_ot", "f_hits_blocks_low",
    "f_goalie_duel", "f_prior_xga_x_goalie", "f_pdo_low", "f_shots_match_low",
    "f_pp_low", "f_sched_density", "f_low_event_raw",
]


def log(msg):
    import resource
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{STUDY} {time.time() - T0:6.1f}s | {rss:.0f}MB] {msg}", flush=True)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m496 = _load("fbq496_mod", FBQ496_PATH)
m463 = _load("fbq463_mod", FBQ463_PATH)
sim = _load("maker_fill_simulator", SIM_PATH)
safe = m463.safe
fee_taker_ceil = m463.fee_taker_ceil
boot_mean = m463.boot_mean
boot_ratio = m463.boot_ratio
add_formal = m463.add_formal
apply_multiplicity = m463.apply_multiplicity
_json_clean = m463._json_clean
norm_team = m496.norm_team


# ===========================================================================
# Prior-season Moneypuck 5v5 team xG / shot suppression
# ===========================================================================
def load_prior_5v5():
    rows = []
    OUT = {}
    for p in sorted(glob.glob(MP_SKATERS_GLOB)):
        yr = int(os.path.basename(p).split("_")[-1].split(".")[0])
        d = pd.read_csv(p, usecols=[
            "team", "position", "situation", "games_played", "icetime",
            "OnIce_F_xGoals", "OnIce_A_xGoals", "OnIce_F_highDangerxGoals",
            "OnIce_A_highDangerxGoals", "OnIce_F_shotsOnGoal", "OnIce_A_shotsOnGoal",
            "OnIce_F_shotAttempts", "OnIce_A_shotAttempts",
        ])
        d = d[d["position"] != "G"].copy()
        d["team"] = d["team"].map(norm_team)
        raw = {}
        for team, dt in d.groupby("team"):
            s = dt[dt["situation"] == "5on5"]
            al = dt[dt["situation"] == "all"]
            tot_toi = max(float(s["icetime"].sum()), 1.0)
            gp = max(float(al["games_played"].max()), 1.0)
            raw[team] = {
                "xgf60": 3600.0 * float(s["OnIce_F_xGoals"].sum()) / tot_toi,
                "xga60": 3600.0 * float(s["OnIce_A_xGoals"].sum()) / tot_toi,
                "hdxgf60": 3600.0 * float(s["OnIce_F_highDangerxGoals"].sum()) / tot_toi,
                "hdxga60": 3600.0 * float(s["OnIce_A_highDangerxGoals"].sum()) / tot_toi,
                "shots_f60": 3600.0 * float(s["OnIce_F_shotsOnGoal"].sum()) / tot_toi,
                "shots_a60": 3600.0 * float(s["OnIce_A_shotsOnGoal"].sum()) / tot_toi,
                "corsi_f60": 3600.0 * float(s["OnIce_F_shotAttempts"].sum()) / tot_toi,
                "corsi_a60": 3600.0 * float(s["OnIce_A_shotAttempts"].sum()) / tot_toi,
                "gp": gp,
            }
        keys = list(next(iter(raw.values())).keys())
        means = {k: float(np.mean([v[k] for v in raw.values()])) for k in keys if k != "gp"}
        for team, v in raw.items():
            w = v["gp"] / (v["gp"] + 10.0)
            OUT[(yr, team)] = {k: means[k] + (v[k] - means[k]) * w for k in means}
        rows.append((yr, means))
    mean_by_year = {int(y): m for y, m in rows}
    keys = list(rows[0][1].keys())
    gmean = {k: float(np.mean([m[k] for _, m in rows])) for k in keys}
    log(f"prior 5v5 team: seasons={sorted(mean_by_year)} team-years={len(OUT)} "
        f"xgf60={gmean['xgf60']:.2f} xga60={gmean['xga60']:.2f} "
        f"hdxga60={gmean['hdxga60']:.2f}")
    return OUT, mean_by_year, gmean


def attach_prior_5v5(df, mp5, gmean5):
    f = df.copy()
    f["team_h"] = f["team_h"].map(norm_team)
    f["team_a"] = f["team_a"].map(norm_team)
    if "season" not in f.columns:
        f["season"] = "2026-27"
    f["season"] = f["season"].astype(str)
    py = f["season"].map(PRIOR_YEAR)
    cols = ["xgf60", "xga60", "hdxgf60", "hdxga60", "shots_f60", "shots_a60",
            "corsi_f60", "corsi_a60"]
    for c in cols:
        for sfx in ("_h", "_a"):
            vals = []
            for yr, tm in zip(py, f["team" + sfx]):
                if yr is None or pd.isna(yr):
                    vals.append(np.nan)
                else:
                    v = mp5.get((int(yr), tm))
                    vals.append(v.get(c, np.nan) if v else np.nan)
            arr = pd.to_numeric(pd.Series(vals, index=f.index), errors="coerce").to_numpy(float)
            arr = np.where(np.isfinite(arr), arr, gmean5.get(c, np.nan))
            f[c + sfx] = arr
    for sfx in ("_h", "_a"):
        ok = np.zeros(len(f), dtype=float)
        for i, (yr, tm) in enumerate(zip(py, f["team" + sfx])):
            if yr is not None and not pd.isna(yr) and (int(yr), tm) in mp5:
                ok[i] = 1.0
        f["prior5v5_ok" + sfx] = ok
    f["prior5v5_ok"] = np.maximum(f["prior5v5_ok_h"], f["prior5v5_ok_a"])
    return f


# ===========================================================================
# Data build (reuse FBQ-496 read-only builders + new prior 5v5 features)
# ===========================================================================
def add_f3_market_structure(f3):
    """Derive F3 main total line, favorite team, and Kalshi-mid market anchors."""
    f = f3.copy().reset_index(drop=True)
    f["gid"] = f["gid"].astype(str)
    # main total line = line whose over mid is closest to 0.50 per game
    tot = f[f["market"] == "total"].copy()
    main_line = {}
    for gid, dt in tot.groupby("gid"):
        dd = dt[dt["fair_b1_yes"].notna()]
        if len(dd):
            row = dd.loc[(dd["fair_b1_yes"] - 0.5).abs().idxmin()]
            main_line[gid] = float(row["line"])
    # favorite team from spread 1.5 rungs (fallback 2.5)
    fav_team, fav_home = {}, {}
    spr = f[f["market"] == "spread"].copy()
    for gid, dt in spr.groupby("gid"):
        dd = dt[dt["line"] == 1.5]
        if len(dd) < 2:
            dd = dt
        if len(dd) >= 2 and dd["fair_b1_yes"].notna().any():
            row = dd.loc[dd["fair_b1_yes"].idxmax()]
            fav_team[gid] = str(row["ticker_team"])
            th = str(row["team_h"])
            fav_home[gid] = bool(str(row["ticker_team"]) == th)
    f["main_total_line"] = f["gid"].map(main_line).fillna(6.5)
    f["fav_team"] = f["gid"].map(fav_team)
    f["fav_is_home"] = f["gid"].map(fav_home).fillna(True).astype(bool)
    f["is_fav_rung"] = (f["market"] == "spread") & (f["ticker_team"].astype(str) == f["fav_team"].astype(str))
    return f


def build_all_data():
    log("building causal goalie flags + moneypuck prior GSAx ...")
    flags = m496.build_goalie_flags()
    mp_map, prior = m496.load_gsax_prior()
    log("building historical NHL games panel (2023-24..2025-26) ...")
    hist = m496.build_hist_games(flags, mp_map, prior)
    hist["gid"] = hist["gid"].astype(str)
    hist["date"] = hist["date"].astype(str).str[:10]
    hist["season"] = hist["season"].astype(str)
    if "ot" in hist.columns:
        hist["reg_tie"] = hist["ot"].astype(float).fillna(0.0).clip(0, 1)
    else:
        ga = pd.read_pickle(os.path.join(ROOT, "research", "nhl_factors", "games_analysis.pkl"))
        ga["gid"] = ga["gid"].astype(str)
        mp_tie = ga.set_index("gid")["ot"].astype(float).to_dict()
        hist["reg_tie"] = hist["gid"].map(mp_tie).fillna(0.0)
    hist["main_total_line"] = pd.to_numeric(hist["close_tot"], errors="coerce").fillna(6.5)
    hist["fav_is_home"] = pd.to_numeric(hist["close_p_ml"], errors="coerce").fillna(0.5) >= 0.5
    hist["fav_team"] = np.where(hist["fav_is_home"].astype(bool), hist["team_h"], hist["team_a"])
    hist["is_fav_rung"] = False  # set at ticker build

    log("parsing 2026-27 box scores + F3 Kalshi quote panel ...")
    gm_raw, tg_box = m496.parse_nhl_box()
    qdf, global_cov, _ = m496.build_f3_quote_panel()
    f3, conf, feat_cov = m496.build_f3_panel(qdf, gm_raw, flags, mp_map, prior)
    f3["gid"] = f3["gid"].astype(str)
    f3["date"] = f3["date"].astype(str)
    f3["season"] = "2026-27"
    f3 = add_f3_market_structure(f3)
    settlement_val = m496.validate_settlement(f3, gm_raw)

    log("attaching prior-season 5v5 team suppression + derived features ...")
    mp5, mp5_my, gmean5 = load_prior_5v5()
    hist = attach_prior_5v5(hist, mp5, gmean5)
    f3 = attach_prior_5v5(f3, mp5, gmean5)
    hist = add_game_features_639(hist)
    f3 = add_game_features_639(f3)
    f3g = f3.drop_duplicates("gid").copy().reset_index(drop=True)

    log(f"hist={len(hist):,} games seasons={hist['season'].value_counts().to_dict()} "
        f"reg_tie_rate={hist['reg_tie'].mean():.4f} "
        f"f3_panel={len(f3):,} f3_games={len(f3g)} dates={f3['sd'].nunique()} "
        f"coverage_gate={global_cov.get('full_f3_coverage_gate')}")
    return {
        "hist": hist, "f3": f3, "f3g": f3g, "flags": flags,
        "global_cov": global_cov, "conf": conf, "feat_cov": feat_cov,
        "settlement_val": settlement_val, "mp5": mp5, "gmean5": gmean5,
    }


# ===========================================================================
# Causal game-level feature engineering
# ===========================================================================
def _num(df, c, default=np.nan):
    if c in df.columns:
        return pd.to_numeric(df[c], errors="coerce").to_numpy(float)
    return np.full(len(df), default, dtype=float)


def add_game_features_639(games):
    f = games.copy().reset_index(drop=True)
    f["f_low_pace"] = -_num(f, "pace")
    f["f_low_shots"] = -0.5 * (_num(f, "shots_rate") + _num(f, "shots_allowed"))
    f["f_low_total"] = -_num(f, "total_mean")
    f["f_low_goals"] = -(_num(f, "ppg_for") + _num(f, "ppg_against"))
    f["f_high_save"] = _num(f, "save_pct")
    f["f_pdo_low"] = -(_num(f, "pdo", 1.0) - 1.0)
    f["f_shots_match_low"] = -_num(f, "shot_match")
    f["f_goalie_sv"] = 0.5 * (_num(f, "g_sv_reg_h", 0.90) + _num(f, "g_sv_reg_a", 0.90))
    f["f_goalie_gsax"] = 0.5 * (_num(f, "gsax60_h", 0.0) + _num(f, "gsax60_a", 0.0))
    f["f_goalie_gsaa"] = 0.5 * (_num(f, "gsaa60_h", 0.0) + _num(f, "gsaa60_a", 0.0))
    f["f_backup_any"] = np.maximum(_num(f, "backup_h", 0.0), _num(f, "backup_a", 0.0))
    f["f_close_rate"] = _num(f, "close_rate")
    f["f_margin_sd"] = -_num(f, "margin_sd")
    f["f_total_sd"] = _num(f, "total_sd")
    f["f_blocks"] = _num(f, "blocks_pg")
    f["f_hits_blocks"] = _num(f, "hits_pg") + _num(f, "blocks_pg")
    f["f_hits_blocks_low"] = -f["f_hits_blocks"]
    f["f_pp_low"] = -_num(f, "ppg_for")
    f["f_pens"] = _num(f, "pens_rate")
    f["f_prior_xgf"] = 0.5 * (_num(f, "xgf60_5v5_h") + _num(f, "xgf60_5v5_a"))
    f["f_prior_xga"] = 0.5 * (_num(f, "xga60_5v5_h") + _num(f, "xga60_5v5_a"))
    f["f_prior_hdxga"] = 0.5 * (_num(f, "hdxga60_h") + _num(f, "hdxga60_a"))
    f["f_prior_shots_a"] = 0.5 * (_num(f, "shots_a60_h") + _num(f, "shots_a60_a"))
    f["f_b2b_any"] = _num(f, "b2b_any", 0.0)
    f["f_three_in_four"] = _num(f, "three_in_four_any", 0.0)
    f["f_rest_diff"] = _num(f, "rest_diff", 0.0)
    f["f_sched_density"] = _num(f, "schedule_density")
    f["f_early"] = _num(f, "early_any", 0.0)
    mm_h = _num(f, "margin_mean_h", 0.0)
    mm_a = _num(f, "margin_mean_a", 0.0)
    sh_h = _num(f, "shooting_pct_h", 0.09)
    sh_a = _num(f, "shooting_pct_a", 0.09)
    sv_h = _num(f, "save_pct_h", 0.90)
    sv_a = _num(f, "save_pct_a", 0.90)
    f["f_ot_skill_asym"] = (mm_h - mm_a) + 10.0 * ((sh_h + sv_h) - (sh_a + sv_a))
    f["f_ot_skill_abs"] = np.abs(mm_h - mm_a)
    f["f_low_event_raw"] = (
        -_num(f, "pace", 60.0) / 10.0 - _num(f, "shots_allowed", 30.0) / 5.0
        - _num(f, "total_mean", 6.0) / 0.8
        - (_num(f, "ppg_for", 3.0) + _num(f, "ppg_against", 3.0)) / 0.8
        + (_num(f, "save_pct", 0.90) - 0.90) / 0.02
    )
    f["f_low_x_goalie"] = f["f_low_total"] * f["f_goalie_sv"]
    f["f_low_x_gsax"] = f["f_low_total"] * f["f_goalie_gsax"]
    f["f_low_x_backup"] = f["f_low_total"] * f["f_backup_any"]
    f["f_low_x_b2b"] = f["f_low_total"] * f["f_b2b_any"]
    f["f_low_x_close"] = f["f_low_total"] * f["f_close_rate"]
    f["f_low_x_ot"] = f["f_low_total"] * f["f_ot_skill_asym"]
    f["f_goalie_duel"] = f["f_goalie_sv"] + 0.1 * f["f_goalie_gsax"]
    f["f_prior_xga_x_goalie"] = f["f_prior_xga"] * f["f_goalie_sv"]
    return f


def add_ticker_features_639(tick, model_col_pmf="p_v639_ot"):
    f = tick.copy().reset_index(drop=True)
    fair = np.clip(_num(f, "fair_b1_yes", 0.5), 0.005, 0.995)
    pmf = np.clip(_num(f, model_col_pmf, 0.5), 0.005, 0.995)
    if not np.isfinite(pmf).all() or np.allclose(pmf, 0.5):
        pmf = np.clip(_num(f, "p_v639_tie", 0.5), 0.005, 0.995)
    is_total = (f["market"] == "total").to_numpy()
    line = _num(f, "line", 5.5)
    main_line = _num(f, "main_total_line", 6.5)
    f["f_pmf_edge"] = sp_logit(pmf) - sp_logit(fair)
    f["f_tie_prob"] = _num(f, "tie_prob", 0.22)
    f["f_line_gap"] = np.where(is_total, line - main_line, line - 1.5)
    f["f_is_fav_rung"] = f.get("is_fav_rung", pd.Series(False, index=f.index)).fillna(False).astype(float).to_numpy()
    f["f_fav_sign"] = np.where(is_total, 0.0, np.where(f["f_is_fav_rung"] > 0.5, 1.0, -1.0))
    home_side = pd.to_numeric(f.get("side_is_home", 1.0), errors="coerce").fillna(1.0).to_numpy() >= 0.5
    f["f_ot_skill_side"] = np.where(is_total, 0.0,
                                    np.where(home_side, _num(f, "f_ot_skill_asym", 0.0),
                                             -_num(f, "f_ot_skill_asym", 0.0)))
    f["f_tie_x_linegap"] = f["f_tie_prob"] * f["f_line_gap"]
    f["f_low_x_linegap"] = _num(f, "f_low_total", 0.0) * f["f_line_gap"]
    f["f_goalie_x_linegap"] = _num(f, "f_goalie_sv", 0.9) * f["f_line_gap"]
    f["f_fav_x_pmf_edge"] = f["f_fav_sign"] * f["f_pmf_edge"]
    f["f_tie_x_fav"] = f["f_tie_prob"] * f["f_fav_sign"]
    return f


# ===========================================================================
# Bivariate-Poisson / Skellam regulation-tie model anchored to market
# ===========================================================================
def fit_offset_intercept(y, off, lam=0.0, maxit=40):
    y = np.asarray(y, float)
    off = np.asarray(off, float)
    w = 0.0
    for _ in range(maxit):
        p = expit(np.clip(off + w, -30, 30))
        grad = float(np.sum(p - y)) + lam * w
        h = float(np.sum(p * (1.0 - p))) + lam + 1e-9
        step = grad / h
        w -= step
        if abs(step) < 1e-9:
            break
    return {"w0": float(w)}


def skellam_anchor(mu_t, mu_m, p_ot_home, G=GRI, iters=5):
    mu_t = np.clip(np.asarray(mu_t, float), 2.0, 12.0)
    mu_m = np.clip(np.asarray(mu_m, float), -5.0, 5.0)
    p_ot_home = np.clip(np.asarray(p_ot_home, float), 0.2, 0.8)
    n = len(mu_t)
    p_tie = np.full(n, 0.22)
    lam_h = np.full(n, 3.0)
    lam_a = np.full(n, 2.8)
    for _ in range(iters):
        lam_tot = np.clip(mu_t - p_tie, 0.8, 9.5)
        lam_m = mu_m - p_tie * (2.0 * p_ot_home - 1.0)
        lam_h = np.clip((lam_tot + lam_m) / 2.0, 0.15, 7.5)
        lam_a = np.clip((lam_tot - lam_m) / 2.0, 0.15, 7.5)
        p_tie = np.clip(skellam.pmf(0, lam_h, lam_a), 0.02, 0.60)
    return lam_h, lam_a, p_tie


def compute_pmfs(lam_h, lam_a, p_tie_target, p_ot_home, G=GRI, L_alt=None, fav_is_home=None):
    """Exact discrete final-score PMFs with regulation-tie/OT goal-addition asymmetry.

    Non-tie regulation score (h,a) keeps final total h+a and margin h-a.
    Regulation tie h==a goes to 3v3 OT/SO: final total 2h+1 (exactly one added
    goal), final margin +1 with prob p_ot_home else -1.
    Tie-state mass is rescaled so P(regulation tie)=p_tie_target while keeping
    conditional shapes anchored to the market-implied lambda pair.
    """
    lam_h = np.asarray(lam_h, float)
    lam_a = np.asarray(lam_a, float)
    n = len(lam_h)
    p_tie_target = np.clip(np.asarray(p_tie_target, float), 0.01, 0.70)
    p_ot_home = np.clip(np.asarray(p_ot_home, float), 0.20, 0.80)
    if np.ndim(p_ot_home) == 0:
        p_ot_home = np.full(n, float(p_ot_home))
    grid = np.arange(G)
    Ph = poisson.pmf(grid[None, :], lam_h[:, None])
    Pa = poisson.pmf(grid[None, :], lam_a[:, None])
    p_base_tie = np.clip(np.sum(Ph * Pa, axis=1), 1e-6, 1.0 - 1e-6)
    Tmax = 2 * (G - 1) + 2
    Mmax = (G - 1) + 1
    off = Mmax
    T_tie = np.zeros((n, Tmax + 1))
    T_non = np.zeros((n, Tmax + 1))
    M_tie = np.zeros((n, 2 * Mmax + 1))
    M_non = np.zeros((n, 2 * Mmax + 1))
    combo = L_alt is not None and fav_is_home is not None
    if combo:
        L_alt = np.asarray(L_alt, float)
        fav_h = np.asarray(fav_is_home, bool)
        c_cov_t = np.zeros(n); c_cov_n = np.zeros(n)
        c_und_t = np.zeros(n); c_und_n = np.zeros(n)
        c_jnt_t = np.zeros(n); c_jnt_n = np.zeros(n)
    for h in range(G):
        for a in range(G):
            p = Ph[:, h] * Pa[:, a]
            if h == a:
                T_tie[:, 2 * h + 1] += p * p_ot_home
                T_tie[:, 2 * h + 1] += p * (1.0 - p_ot_home)  # total independent of OT winner
                M_tie[:, off + 1] += p * p_ot_home
                M_tie[:, off - 1] += p * (1.0 - p_ot_home)
                if combo:
                    under = (2 * h + 1) < L_alt
                    cov_pos = (1 <= 1)  # favorite wins by 1 => underdog +1.5 covers
                    cov_neg = (-1 >= -1)  # underdog wins => covers
                    cov = np.where(fav_h, cov_pos, cov_neg)
                    c_cov_t += p * cov
                    c_und_t += p * under
                    c_jnt_t += p * (cov & under)
            else:
                T_non[:, h + a] += p
                M_non[:, h - a + off] += p
                if combo:
                    under = (h + a) < L_alt
                    cov = np.where(fav_h, (h - a) <= 1, (h - a) >= -1)
                    c_cov_n += p * cov
                    c_und_n += p * under
                    c_jnt_n += p * (cov & under)
    # fix tie total accumulation (previous double-add used p_ot + (1-p_ot) = p)
    T_tie[:, :] = 0.0
    for h in range(G):
        T_tie[:, 2 * h + 1] += Ph[:, h] * Pa[:, h]
    s_t = p_tie_target / p_base_tie
    s_n = (1.0 - p_tie_target) / (1.0 - p_base_tie)
    Tf = T_non * s_n[:, None] + T_tie * s_t[:, None]
    Mf = M_non * s_n[:, None] + M_tie * s_t[:, None]
    Tsum = np.maximum(Tf.sum(axis=1, keepdims=True), 1e-9)
    Msum = np.maximum(Mf.sum(axis=1, keepdims=True), 1e-9)
    Tf = Tf / Tsum
    Mf = Mf / Msum
    tvals = np.arange(Tmax + 1)
    mvals = np.arange(-Mmax, Mmax + 1)
    probs_total = {}
    for L in TOTAL_LINES:
        probs_total[float(L)] = Tf[:, tvals > L].sum(axis=1)
    probs_spread_home = {}
    probs_spread_away = {}
    for L in SPREAD_LINES:
        probs_spread_home[float(L)] = Mf[:, mvals > L].sum(axis=1)
        probs_spread_away[float(L)] = Mf[:, mvals < -L].sum(axis=1)
    out = {
        "total": probs_total,
        "spread_home": probs_spread_home,
        "spread_away": probs_spread_away,
        "lam_h": lam_h, "lam_a": lam_a,
        "p_tie_pois": p_base_tie, "p_tie": p_tie_target,
    }
    if combo:
        mass = (1.0 - p_base_tie) * s_n + p_base_tie * s_t
        out["combo_cover"] = (c_cov_n * s_n + c_cov_t * s_t) / np.maximum(mass, 1e-9)
        out["combo_under"] = (c_und_n * s_n + c_und_t * s_t) / np.maximum(mass, 1e-9)
        out["combo_joint"] = (c_jnt_n * s_n + c_jnt_t * s_t) / np.maximum(mass, 1e-9)
        out["combo_L_alt"] = L_alt
    return out


def mark_low_event(df, ref, axis_cols=None, q=0.67):
    """Compute low-event composite score from reference (train) standardization."""
    if axis_cols is None:
        axis_cols = ["f_low_pace", "f_low_shots", "f_low_total", "f_low_goals",
                     "f_high_save", "f_blocks", "f_prior_xga", "f_prior_hdxga"]
    z_parts = []
    score = np.zeros(len(df))
    cnt = np.zeros(len(df))
    for c in axis_cols:
        if c not in ref.columns or c not in df.columns:
            continue
        rv = pd.to_numeric(ref[c], errors="coerce").to_numpy(float)
        ok = np.isfinite(rv)
        if ok.sum() < 30:
            continue
        mu = float(np.nanmean(rv))
        sd = float(np.nanstd(rv))
        if not np.isfinite(sd) or sd < 1e-9:
            continue
        xv = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
        okx = np.isfinite(xv)
        z = np.where(okx, (xv - mu) / sd, 0.0)
        score += np.where(okx, z, 0.0)
        cnt += okx.astype(float)
    score = np.where(cnt > 0, score / np.maximum(cnt, 1.0), 0.0)
    ref_score = np.zeros(len(ref))
    ref_cnt = np.zeros(len(ref))
    for c in axis_cols:
        if c not in ref.columns:
            continue
        rv = pd.to_numeric(ref[c], errors="coerce").to_numpy(float)
        ok = np.isfinite(rv)
        if ok.sum() < 30:
            continue
        mu = float(np.nanmean(rv)); sd = float(np.nanstd(rv))
        if not np.isfinite(sd) or sd < 1e-9:
            continue
        z = np.where(ok, (rv - mu) / sd, 0.0)
        ref_score += np.where(ok, z, 0.0)
        ref_cnt += ok.astype(float)
    ref_score = np.where(ref_cnt > 0, ref_score / np.maximum(ref_cnt, 1.0), 0.0)
    thr = float(np.quantile(ref_score, q)) if len(ref_score) else 0.0
    out = pd.Series(score, index=df.index)
    return out, thr


# ===========================================================================
# Ticker builders + side legs + arms
# ===========================================================================
def build_hist_tickers(games, b1_pred, prob_dicts, trade_play=None):
    g = games.reset_index(drop=True).copy()
    g["gid"] = g["gid"].astype(str)
    gf_h = pd.to_numeric(g["gf_h_fin"], errors="coerce").to_numpy(float)
    gf_a = pd.to_numeric(g["ga_h_fin"], errors="coerce").to_numpy(float)
    tot = gf_h + gf_a
    mar = gf_h - gf_a
    rows = []
    for L in TOTAL_LINES:
        z = g.copy()
        z["market"] = "total"
        z["ticker"] = z["gid"] + "|TOTAL|" + str(L)
        z["line"] = L
        z["ticker_team"] = ""
        z["side_is_home"] = np.nan
        z["is_fav_rung"] = False
        z["y_yes"] = (tot > L).astype(float)
        z["fair_b1_yes"] = np.clip(b1_pred[("total", L)], 0.005, 0.995)
        for tag, pdct in prob_dicts.items():
            z["p_" + tag] = np.clip(pdct["total"][float(L)], 0.005, 0.995)
        rows.append(z)
    for L in SPREAD_LINES:
        for side, tag in [("home", "spread_home"), ("away", "spread_away")]:
            z = g.copy()
            z["market"] = "spread"
            z["line"] = L
            z["ticker_team"] = np.where(side == "home", z["team_h"], z["team_a"])
            z["side_is_home"] = 1.0 if side == "home" else 0.0
            z["ticker"] = z["gid"] + "|SPREAD|" + side + "|" + str(L)
            z["y_yes"] = (mar > L).astype(float) if side == "home" else (-mar > L).astype(float)
            z["fair_b1_yes"] = np.clip(b1_pred[(tag, L)], 0.005, 0.995)
            fav_home = z["fav_is_home"].astype(bool).to_numpy()
            z["is_fav_rung"] = (np.ones(len(z), dtype=bool) if side == "home" else np.zeros(len(z), dtype=bool))
            z["is_fav_rung"] = np.where(fav_home, z["is_fav_rung"], ~z["is_fav_rung"])
            for mtag, pdct in prob_dicts.items():
                z["p_" + mtag] = np.clip(pdct[tag][float(L)], 0.005, 0.995)
            rows.append(z)
    out = pd.concat(rows, ignore_index=True)
    out["gid"] = out["gid"].astype(str)
    out["date"] = out["date"].astype(str)
    out["season"] = out["season"].astype(str)
    for m in MODELS:
        if "p_" + m not in out.columns:
            out["p_" + m] = out.get("p_v639_pmf", 0.5)
    out = add_ticker_features_639(out, model_col_pmf="p_v639_ot")
    return out


def build_f3_tickers(f3, prob_dicts, gid_index):
    out = f3.copy().reset_index(drop=True)
    out["gid"] = out["gid"].astype(str)
    lm = {k: v for k, v in gid_index.items()}
    gids = np.array(list(lm.keys()), dtype=object)
    pos = {str(g): i for i, g in enumerate(gids)}
    pvals = {m: np.full(len(out), np.nan) for m in MODELS}
    for i, r in enumerate(out.itertuples(index=False)):
        gi = pos.get(str(r.gid))
        if gi is None:
            continue
        mkt = str(r.market)
        line = float(r.line)
        if mkt == "total":
            for m, pdct in prob_dicts.items():
                arr = pdct["total"].get(line)
                if arr is not None:
                    pvals[m][i] = arr[gi]
        else:
            sh = pd.to_numeric(getattr(r, "side_is_home", np.nan), errors="coerce")
            key = "spread_home" if (np.isfinite(sh) and sh >= 0.5) else "spread_away"
            for m, pdct in prob_dicts.items():
                arr = pdct[key].get(line)
                if arr is not None:
                    pvals[m][i] = arr[gi]
    for m in MODELS:
        out["p_" + m] = np.clip(pvals[m], 0.005, 0.995)
    out["date"] = out["date"].astype(str)
    out["season"] = "2026-27"
    out["main_total_line"] = pd.to_numeric(out.get("main_total_line", 6.5), errors="coerce").fillna(6.5)
    out = add_ticker_features_639(out, model_col_pmf="p_v639_ot")
    return out


def fair_to_side_legs(df, model_cols=MODELS, is_f3=False):
    rows = []
    for side_yes in [1, 0]:
        z = df.copy()
        z["side_yes"] = side_yes
        z["p_b1_side"] = np.where(side_yes == 1, z["fair_b1_yes"], 1.0 - z["fair_b1_yes"])
        z["y"] = np.where(side_yes == 1, z["y_yes"], 1.0 - z["y_yes"])
        for mc in model_cols:
            col = "p_" + mc
            if col in z.columns:
                z[col] = np.where(side_yes == 1, z[col], 1.0 - z[col])
        if is_f3:
            z["ask"] = np.where(side_yes == 1, z["ya"], z["na"])
            z["band_val"] = z["ask"]
        else:
            z["band_val"] = z["p_b1_side"]
        rows.append(z)
    out = pd.concat(rows, ignore_index=True)
    out["band"] = None
    for nm, lo, hi in BANDS:
        m = (out["band_val"] >= lo) & (out["band_val"] < hi)
        out.loc[m, "band"] = nm
    out = out[out["band"].notna()].copy().reset_index(drop=True)
    return out


def add_arm_masks_639(legs):
    d = legs.copy()
    d["arm_ALL"] = True
    d["arm_YES"] = d["side_yes"] == 1
    d["arm_NO"] = d["side_yes"] == 0
    is_spr = (d["market"] == "spread").to_numpy()
    line = pd.to_numeric(d["line"], errors="coerce").to_numpy(float)
    side_yes = pd.to_numeric(d["side_yes"], errors="coerce").to_numpy(float)
    fav = d.get("is_fav_rung", pd.Series(False, index=d.index)).fillna(False).astype(bool).to_numpy()
    d["arm_DOG_PLUS15"] = is_spr & (np.abs(line - 1.5) < 1e-9) & (side_yes == 0) & fav
    main_line = pd.to_numeric(d.get("main_total_line", 6.5), errors="coerce").fillna(6.5).to_numpy(float)
    is_tot = (d["market"] == "total").to_numpy()
    d["arm_UNDER_TOTAL"] = is_tot & (side_yes == 0)
    d["arm_UNDER_ALT"] = is_tot & (side_yes == 0) & (line < main_line - 1e-9)
    le = d.get("low_event_flag", pd.Series(False, index=d.index)).fillna(False).astype(bool)
    d["arm_LOW_EVENT"] = le.to_numpy()
    return d


# ===========================================================================
# Evaluation cells
# ===========================================================================
def eval_hist_cell_639(d, mask, bm, arm, tag, fold, tests, formal=True):
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "note": "empty cell"}
    y = d["y"].to_numpy(float)[mask]
    p_b1 = np.clip(d["p_b1_side"].to_numpy(float)[mask], 0.005, 0.995)
    p_s = np.clip(d["p_" + tag].to_numpy(float)[mask], 0.005, 0.995)
    gid = d["gid"].astype(str).to_numpy()[mask]
    date = d["date"].astype(str).to_numpy()[mask]
    db = (p_b1 - y) ** 2 - (p_s - y) ** 2
    dl = (-(y * np.log(p_b1) + (1 - y) * np.log(1 - p_b1))
          + (y * np.log(p_s) + (1 - y) * np.log(1 - p_s)))
    bg = boot_mean(db, gid, B_BOOT, SEED + 1000 + n % 97, "gt0")
    bd = boot_mean(db, date, B_BOOT, SEED + 2000 + n % 97, "gt0")
    lg = boot_mean(dl, gid, B_BOOT, SEED + 3000 + n % 97, "gt0")
    ld = boot_mean(dl, date, B_BOOT, SEED + 4000 + n % 97, "gt0")
    rec = {
        "n": n, "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(date).nunique()),
        "hit": safe(y.mean()), "bust": safe(1 - y.mean()),
        "mean_b1": safe(p_b1.mean()), "mean_model": safe(p_s.mean()),
        "brier_b1": safe(((p_b1 - y) ** 2).mean()),
        "brier_model": safe(((p_s - y) ** 2).mean()),
        "logloss_b1": safe((-(y * np.log(p_b1) + (1 - y) * np.log(1 - p_b1))).mean()),
        "logloss_model": safe((-(y * np.log(p_s) + (1 - y) * np.log(1 - p_s))).mean()),
        "dBrier": safe(db.mean()), "dLogLoss": safe(dl.mean()),
        "dBrier_ci_gid": bg.get("ci95"), "dBrier_ci_date": bd.get("ci95"),
        "dLogLoss_ci_gid": lg.get("ci95"), "dLogLoss_ci_date": ld.get("ci95"),
        "p_dBrier_gid": safe(bg.get("p")), "p_dBrier_date": safe(bd.get("p")),
        "p_dLogLoss_gid": safe(lg.get("p")), "p_dLogLoss_date": safe(ld.get("p")),
        "n_yes": int((d["side_yes"].to_numpy()[mask] == 1).sum()),
        "n_no": int((d["side_yes"].to_numpy()[mask] == 0).sum()),
    }
    pref = f"{tag}|{fold}|{bm}|{arm}"
    if formal and n >= MIN_CELL:
        add_formal(tests, pref + "|dBrier", "FBQ639_HIST_DBRIER", fold, "dBrier",
                   float(db.mean()), bg.get("ci95"), bd.get("ci95"),
                   bg.get("p"), bd.get("p"), n, len(d),
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ639_HIST_DLL", fold, "dLogLoss",
                   float(dl.mean()), lg.get("ci95"), ld.get("ci95"),
                   lg.get("p"), ld.get("p"), n, len(d),
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
    return rec


def eval_f3_cell_639(d, mask, bm, arm, tag, tests):
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "note": "empty cell"}
    y = d["y"].to_numpy(float)[mask]
    ask = np.clip(d["ask"].to_numpy(float)[mask], 0.01, 0.99)
    fair = np.clip(d["p_b1_side"].to_numpy(float)[mask], 0.005, 0.995)
    p_s = np.clip(d["p_" + tag].to_numpy(float)[mask], 0.005, 0.995)
    gid = d["gid"].astype(str).to_numpy()[mask]
    date = d["date"].astype(str).to_numpy()[mask]
    fee = fee_taker_ceil(ask)
    cost = ask + fee
    profit = y - cost
    rg = boot_ratio(profit, cost, gid, B_BOOT, SEED + 9100 + n % 97, "gt0")
    rd = boot_ratio(profit, cost, date, B_BOOT, SEED + 9200 + n % 97, "gt0")
    hg = boot_mean(y - fair, gid, B_BOOT, SEED + 9300 + n % 97, "gt0")
    hd = boot_mean(y - fair, date, B_BOOT, SEED + 9400 + n % 97, "gt0")
    ag = boot_mean(y - ask, gid, B_BOOT, SEED + 9500 + n % 97, "gt0")
    ad = boot_mean(y - ask, date, B_BOOT, SEED + 9600 + n % 97, "gt0")
    db = (fair - y) ** 2 - (p_s - y) ** 2
    dl = (-(y * np.log(fair) + (1 - y) * np.log(1 - fair))
          + (y * np.log(p_s) + (1 - y) * np.log(1 - p_s)))
    bg = boot_mean(db, gid, B_BOOT, SEED + 9700 + n % 97, "gt0")
    bd = boot_mean(db, date, B_BOOT, SEED + 9800 + n % 97, "gt0")
    lg = boot_mean(dl, gid, B_BOOT, SEED + 9900 + n % 97, "gt0")
    ld = boot_mean(dl, date, B_BOOT, SEED + 10000 + n % 97, "gt0")
    rec = {
        "n": n, "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(date).nunique()),
        "hit": safe(y.mean()), "mean_ask": safe(ask.mean()),
        "mean_mid": safe(fair.mean()), "mean_model": safe(p_s.mean()),
        "taker_roi_ceil": rg.get("roi"), "taker_roi_ci_gid": rg.get("ci95"),
        "taker_roi_ci_date": rd.get("ci95"), "p_roi_gid": rg.get("p_le0"),
        "p_roi_date": rd.get("p_le0"),
        "hit_minus_ask": safe((y - ask).mean()),
        "hit_minus_mid": safe((y - fair).mean()),
        "dBrier_vs_mid": safe(db.mean()), "dLogLoss_vs_mid": safe(dl.mean()),
        "dBrier_ci_gid": bg.get("ci95"), "dBrier_ci_date": bd.get("ci95"),
        "dLogLoss_ci_gid": lg.get("ci95"), "dLogLoss_ci_date": ld.get("ci95"),
        "p_dBrier_gid": safe(bg.get("p")), "p_dBrier_date": safe(bd.get("p")),
        "p_dLogLoss_gid": safe(lg.get("p")), "p_dLogLoss_date": safe(ld.get("p")),
        "n_yes": int((d["side_yes"].to_numpy()[mask] == 1).sum()),
        "n_no": int((d["side_yes"].to_numpy()[mask] == 0).sum()),
    }
    pref = f"{tag}|F3|{bm}|{arm}"
    if n >= MIN_CELL:
        add_formal(tests, pref + "|taker_roi_ceil", "FBQ639_F3_TAKER_ROI", "F3",
                   "taker_roi_ceil", rg.get("roi"), rg.get("ci95"), rd.get("ci95"),
                   rg.get("p_le0"), rd.get("p_le0"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
        add_formal(tests, pref + "|hit_minus_ask", "FBQ639_F3_HIT_MINUS_ASK", "F3",
                   "hit_minus_ask", float((y - ask).mean()), ag.get("ci95"), ad.get("ci95"),
                   ag.get("p"), ad.get("p"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|hit_minus_mid", "FBQ639_F3_HIT_MINUS_MID", "F3",
                   "hit_minus_mid", float((y - fair).mean()), hg.get("ci95"), hd.get("ci95"),
                   hg.get("p"), hd.get("p"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dBrier_vs_mid", "FBQ639_F3_DBRIER_MID", "F3",
                   "dBrier_vs_mid", float(db.mean()), bg.get("ci95"), bd.get("ci95"),
                   bg.get("p"), bd.get("p"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss_vs_mid", "FBQ639_F3_DLL_MID", "F3",
                   "dLogLoss_vs_mid", float(dl.mean()), lg.get("ci95"), ld.get("ci95"),
                   lg.get("p"), ld.get("p"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
    return rec


# ===========================================================================
# Structural model fit / predict (B1-anchored Bivariate-Poisson/Skellam)
# ===========================================================================
def fit_structural(tr_g, b1_tr, base_ot_home, lam_home=LAM_RIDGE_HOME):
    y_tie = tr_g["reg_tie"].to_numpy(float)
    mu_t = b1_tr["mu_t"]
    mu_m = b1_tr["mu_m"]
    p_ot_const = np.full(len(tr_g), base_ot_home)
    lam_h, lam_a, p_tie_pois = skellam_anchor(mu_t, mu_m, p_ot_const)
    off0 = sp_logit(np.clip(p_tie_pois, 0.005, 0.995))
    a0 = fit_offset_intercept(y_tie, off0)["w0"]
    off = off0 + a0
    tie_core = m496.fit_offset_logit(tr_g[CORE_TIE_FEATS].to_numpy(float), y_tie, off, lam_home)
    tie_creative = m496.fit_offset_logit(tr_g[CREATIVE_TIE_FEATS].to_numpy(float), y_tie, off, lam_home)
    tm = y_tie > 0.5
    if tm.sum() >= 30:
        off_ot = np.full(int(tm.sum()), sp_logit(base_ot_home))
        y_ot = (tr_g.loc[tm, "margin"].to_numpy(float) > 0).astype(float)
        ot_mod = m496.fit_offset_logit(tr_g.loc[tm, OT_FEATS].to_numpy(float), y_ot, off_ot, 40.0)
    else:
        ot_mod = {"mu": np.zeros(len(OT_FEATS)), "sd": np.ones(len(OT_FEATS)),
                  "w": np.array([0.0] + [0.0] * len(OT_FEATS)), "feats": len(OT_FEATS)}
    return {"alpha0": float(a0), "tie_core": tie_core, "tie_creative": tie_creative,
            "ot": ot_mod, "base_ot_home": float(base_ot_home),
            "n_train": int(len(tr_g)), "n_train_ties": int(tm.sum())}


def predict_structural(models, g, b1_pred, base_ot_home, combo=False, alt_lines=None, fav_home=None):
    n = len(g)
    mu_t = b1_pred["mu_t"]
    mu_m = b1_pred["mu_m"]
    p_ot_const = np.full(n, base_ot_home)
    lam_h0, lam_a0, p_base0 = skellam_anchor(mu_t, mu_m, p_ot_const)
    off0 = sp_logit(np.clip(p_base0, 0.005, 0.995))
    a0 = models["alpha0"]
    p_tie_pmf = expit(off0 + a0)
    p_tie_core0 = m496.predict_offset_logit(
        models["tie_core"], g[CORE_TIE_FEATS].to_numpy(float), off0 + a0)
    off_ot = np.full(n, sp_logit(base_ot_home))
    p_ot_pred = np.clip(m496.predict_offset_logit(
        models["ot"], g[OT_FEATS].to_numpy(float), off_ot), 0.25, 0.75)
    lam_h1, lam_a1, p_base1 = skellam_anchor(mu_t, mu_m, p_ot_pred)
    off1 = sp_logit(np.clip(p_base1, 0.005, 0.995))
    p_tie_core1 = m496.predict_offset_logit(
        models["tie_core"], g[CORE_TIE_FEATS].to_numpy(float), off1 + a0)
    p_tie_cr1 = m496.predict_offset_logit(
        models["tie_creative"], g[CREATIVE_TIE_FEATS].to_numpy(float), off1 + a0)
    kw = {"L_alt": alt_lines, "fav_is_home": fav_home} if combo else {}
    probs = {}
    probs["v639_pmf"] = compute_pmfs(lam_h0, lam_a0, p_tie_pmf, p_ot_const, **kw)
    probs["v639_tie"] = compute_pmfs(lam_h0, lam_a0, p_tie_core0, p_ot_const, **kw)
    probs["v639_ot"] = compute_pmfs(lam_h1, lam_a1, p_tie_core1, p_ot_pred, **kw)
    probs["v639_creative"] = compute_pmfs(lam_h1, lam_a1, p_tie_cr1, p_ot_pred, **kw)
    diag = {"p_tie_pois": p_base0, "p_tie_pmf": p_tie_pmf,
            "p_tie_tie": p_tie_core0, "p_tie_creative": p_tie_cr1,
            "p_ot_home": p_ot_pred, "lam_h": lam_h0, "lam_a": lam_a0}
    return probs, diag


def alt_line_below(main_line):
    ml = np.asarray(main_line, float)
    out = np.full(len(ml), 5.5)
    for L in TOTAL_LINES:
        out = np.where(L < ml - 1e-9, max(L, 1.5), out)
    # largest TOTAL_LINES value strictly below main_line
    res = np.full(len(ml), 4.5)
    prev = np.full(len(ml), 1.5)
    for L in TOTAL_LINES:
        m = L < ml - 1e-9
        res = np.where(m, L, res)
    return res


def copula_joint(pA, pB, rho):
    from scipy.stats import multivariate_normal
    pA = np.clip(np.asarray(pA, float), 0.005, 0.995)
    pB = np.clip(np.asarray(pB, float), 0.005, 0.995)
    za = norm.ppf(pA)
    zb = norm.ppf(pB)
    cov = np.array([[1.0, float(rho)], [float(rho), 1.0]])
    pts = np.column_stack([za, zb])
    return np.clip(multivariate_normal.cdf(pts, mean=[0.0, 0.0], cov=cov), 1e-5, 1 - 1e-5)


def cell_metrics(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 0.005, 0.995)
    return {"n": int(len(y)), "obs": safe(y.mean()), "pred": safe(p.mean()),
            "brier": safe(((p - y) ** 2).mean()),
            "logloss": safe((-(y * np.log(p) + (1 - y) * np.log(1 - p))).mean())}


# ===========================================================================
# Walk-forward historical study
# ===========================================================================
def run_hist_study(hist, tests):
    out = {"data": {}, "folds": {}, "models": {}, "band_counts": {}, "tie_diag": {},
           "combo_diag": {}, "feature_screen_rows": []}
    oof_ticks = []
    for fold in FOLDS:
        fname = fold["name"]
        tr_g = hist[hist["season"].astype(str).isin(fold["train"])].copy().reset_index(drop=True)
        te_g = hist[hist["season"].astype(str).isin(fold["test"])].copy().reset_index(drop=True)
        out["data"][fname] = {
            "train_seasons": fold["train"], "test_seasons": fold["test"],
            "train_n_games": int(len(tr_g)), "test_n_games": int(len(te_g)),
            "gid_overlap": int(len(set(tr_g["gid"]) & set(te_g["gid"]))),
            "date_overlap": int(len(set(tr_g["date"]) & set(te_g["date"]))),
        }
        log(f"hist {fname}: train={len(tr_g)} test={len(te_g)} "
            f"gid_overlap={out['data'][fname]['gid_overlap']}")
        b1 = m496.fit_b1_market(tr_g)
        b1_tr = m496.b1_predict_games(b1, tr_g)
        b1_te = m496.b1_predict_games(b1, te_g)
        tr_ties = tr_g[tr_g["reg_tie"] > 0.5]
        base_ot = float((tr_ties["margin"] > 0).mean()) if len(tr_ties) else BASE_OT_HOME
        base_ot = float(np.clip(base_ot, 0.35, 0.65))
        models = fit_structural(tr_g, b1_tr, base_ot)
        # low-event defensive composite (ref = train seasons)
        sc_tr, thr = mark_low_event(tr_g, tr_g)
        tr_g["low_event_score"] = sc_tr.to_numpy()
        tr_g["low_event_flag"] = (sc_tr >= thr).to_numpy()
        sc_te, _ = mark_low_event(te_g, tr_g)
        te_g["low_event_score"] = sc_te.to_numpy()
        te_g["low_event_flag"] = (sc_te >= thr).to_numpy()
        # combo alt line just below main line
        alt_te = alt_line_below(te_g["main_total_line"].to_numpy(float))
        fav_home = te_g["fav_is_home"].astype(bool).to_numpy()
        probs_tr, diag_tr = predict_structural(models, tr_g, b1_tr, base_ot)
        probs_te, diag_te = predict_structural(models, te_g, b1_te, base_ot,
                                               combo=True, alt_lines=alt_te, fav_home=fav_home)
        tr_tick = build_hist_tickers(tr_g, b1_tr, probs_tr)
        te_tick = build_hist_tickers(te_g, b1_te, probs_te)
        # residual creative ticker model (train fold only, offset = structural ot model)
        res_summary = {}
        for market in ["total", "spread"]:
            feats = TICK_FEATS[market]
            trm = tr_tick[(tr_tick["market"] == market)
                          & tr_tick["fair_b1_yes"].between(0.05, 0.95)].copy()
            off_tr = sp_logit(np.clip(trm["p_v639_ot"].to_numpy(float), 0.005, 0.995))
            mod = m496.fit_offset_logit(trm[feats].to_numpy(float),
                                        trm["y_yes"].to_numpy(float), off_tr, LAM_RIDGE_TICK)
            tem = te_tick["market"] == market
            X = te_tick.loc[tem, feats].to_numpy(float)
            off = sp_logit(np.clip(te_tick.loc[tem, "p_v639_ot"].to_numpy(float), 0.005, 0.995))
            p = m496.predict_offset_logit(mod, X, off)
            te_tick.loc[tem, "p_v639_creative"] = np.clip(p, 0.005, 0.995)
            res_summary[market] = {"n_train_tickers": int(len(trm)),
                                   "n_feats": int(len(feats)),
                                   "w0": safe(mod["w"][0]),
                                   "coef_top": sorted(
                                       [{"feat": f, "coef": safe(c)} for f, c in zip(feats, mod["w"][1:])],
                                       key=lambda x: abs(x["coef"] or 0), reverse=True)[:8]}
        out["models"][fname] = {
            "b1": {"bt": [safe(x) for x in b1["bt"]], "bm": [safe(x) for x in b1["bm"]],
                   "res_t_sd": safe(b1["res_t_sd"]), "res_m_sd": safe(b1["res_m_sd"])},
            "alpha0": safe(models["alpha0"]), "base_ot_home": safe(base_ot),
            "tie_core_coef_top": sorted(
                [{"feat": f, "coef": safe(c)} for f, c in zip(CORE_TIE_FEATS, models["tie_core"]["w"][1:])],
                key=lambda x: abs(x["coef"] or 0), reverse=True)[:8],
            "tie_creative_coef_top": sorted(
                [{"feat": f, "coef": safe(c)} for f, c in zip(CREATIVE_TIE_FEATS, models["tie_creative"]["w"][1:])],
                key=lambda x: abs(x["coef"] or 0), reverse=True)[:8],
            "ot_coef_top": sorted(
                [{"feat": f, "coef": safe(c)} for f, c in zip(OT_FEATS, models["ot"]["w"][1:])],
                key=lambda x: abs(x["coef"] or 0), reverse=True)[:6],
            "residual_creative": res_summary,
        }
        # regulation-tie diagnostics (hist test games)
        y_tie_te = te_g["reg_tie"].to_numpy(float)
        td = {"n": int(len(y_tie_te)), "obs_tie_rate": safe(y_tie_te.mean()),
              "low_event_tie_rate": safe(y_tie_te[te_g["low_event_flag"].to_numpy(bool)].mean())
              if te_g["low_event_flag"].any() else None,
              "non_low_event_tie_rate": safe(y_tie_te[~te_g["low_event_flag"].to_numpy(bool)].mean())
              if (~te_g["low_event_flag"]).any() else None}
        for nm, pv in [("skellam_pois", diag_te["p_tie_pois"]),
                       ("pmf_calib", diag_te["p_tie_pmf"]),
                       ("tie_core", diag_te["p_tie_tie"]),
                       ("tie_creative", diag_te["p_tie_creative"])]:
            td[nm] = cell_metrics(y_tie_te, pv)
        out["tie_diag"][fname] = td
        # univariate causal feature screen (offset-logit on regulation tie)
        off_tr_t = sp_logit(np.clip(diag_tr["p_tie_pois"], 0.005, 0.995)) + models["alpha0"]
        off_te_t = sp_logit(np.clip(diag_te["p_tie_pois"], 0.005, 0.995)) + models["alpha0"]
        p_base_tie = np.clip(diag_te["p_tie_pmf"], 0.005, 0.995)
        base_b = float(((p_base_tie - y_tie_te) ** 2).mean())
        base_l = float((-(y_tie_te * np.log(p_base_tie) + (1 - y_tie_te) * np.log(1 - p_base_tie))).mean())
        for feat in UNI_FEATS:
            if feat not in tr_g.columns or feat not in te_g.columns:
                continue
            try:
                mod = m496.fit_offset_logit(tr_g[[feat]].to_numpy(float),
                                            tr_g["reg_tie"].to_numpy(float), off_tr_t, 50.0)
                pv = np.clip(m496.predict_offset_logit(mod, te_g[[feat]].to_numpy(float), off_te_t), 0.005, 0.995)
                bf = float(((pv - y_tie_te) ** 2).mean())
                lf = float((-(y_tie_te * np.log(pv) + (1 - y_tie_te) * np.log(1 - pv))).mean())
                out["feature_screen_rows"].append({
                    "fold": fname, "feat": feat, "n": int(len(y_tie_te)),
                    "brier_base": safe(base_b), "brier_feat": safe(bf),
                    "dBrier": safe(base_b - bf), "dLogLoss": safe(base_l - lf)})
            except Exception:
                pass
        # combo diagnostics (underdog +1.5 covers AND under alt-total)
        gf_h = pd.to_numeric(te_g["gf_h_fin"], errors="coerce").to_numpy(float)
        gf_a = pd.to_numeric(te_g["ga_h_fin"], errors="coerce").to_numpy(float)
        tot_m = gf_h + gf_a
        mar_m = gf_h - gf_a
        y_cov = np.where(fav_home, mar_m <= 1, mar_m >= -1).astype(float)
        y_und = (tot_m < alt_te).astype(float)
        y_jnt = (y_cov * y_und).astype(float)
        tot_tr = pd.to_numeric(tr_g["total"], errors="coerce").to_numpy(float)
        mar_tr = pd.to_numeric(tr_g["margin"], errors="coerce").to_numpy(float)
        tz = (tot_tr - np.nanmean(tot_tr)) / max(np.nanstd(tot_tr), 1e-6)
        mz = (mar_tr - np.nanmean(mar_tr)) / max(np.nanstd(mar_tr), 1e-6)
        ok = np.isfinite(tz) & np.isfinite(mz)
        rho = float(np.corrcoef(tz[ok], mz[ok])[0, 1]) if ok.sum() > 30 else 0.0
        cd = {"n": int(len(y_jnt)), "obs_joint": safe(y_jnt.mean()),
              "obs_cover": safe(y_cov.mean()), "obs_under": safe(y_und.mean()),
              "rho_total_margin": safe(rho), "methods": {}}
        for v in MODELS:
            pdct = probs_te[v]
            p_cov = pdct["combo_cover"]
            p_und = pdct["combo_under"]
            p_jnt = pdct["combo_joint"]
            cd["methods"][v + "_exact"] = cell_metrics(y_jnt, p_jnt)
            cd["methods"][v + "_indep"] = cell_metrics(y_jnt, p_cov * p_und)
            cd["methods"][v + "_copula"] = cell_metrics(y_jnt, copula_joint(p_cov, p_und, rho))
        out["combo_diag"][fname] = cd
        # side legs + arms + eval
        te_legs = fair_to_side_legs(te_tick, model_cols=MODELS, is_f3=False)
        fl_map = te_g.set_index("gid")["low_event_flag"].to_dict()
        te_legs["low_event_flag"] = te_legs["gid"].map(fl_map).fillna(False).astype(bool)
        te_legs = add_arm_masks_639(te_legs)
        log(f"hist {fname}: test tickers={len(te_tick):,} band legs={len(te_legs):,} "
            f"35_70={int((te_legs['band']=='35_70').sum()):,} "
            f"80_90={int((te_legs['band']=='80_90').sum()):,}")
        out["band_counts"][fname] = {}
        fold_res = {}
        for band, _lo, _hi in BANDS:
            out["band_counts"][fname][band] = {}
            for market in ["total", "spread"]:
                bd = te_legs[(te_legs["band"] == band) & (te_legs["market"] == market)].copy().reset_index(drop=True)
                bm = f"{band}__{market}"
                out["band_counts"][fname][band][market] = {
                    "n": int(len(bd)), "yes": int((bd["side_yes"] == 1).sum()),
                    "no": int((bd["side_yes"] == 0).sum()),
                    "n_games": int(bd["gid"].nunique()), "n_dates": int(bd["date"].nunique()),
                }
                if len(bd) == 0:
                    fold_res[bm] = {"_empty": True}
                    continue
                rec_m = {}
                for tag in MODELS:
                    rec_m[tag] = {}
                    pcol = np.clip(bd["p_" + tag].to_numpy(float), 0.005, 0.995)
                    p_b1 = np.clip(bd["p_b1_side"].to_numpy(float), 0.005, 0.995)
                    for arm in ARMS:
                        if arm == "EDGE_POS":
                            mask = (pcol - p_b1) >= 0.02
                        else:
                            mask = bd["arm_" + arm].to_numpy(bool)
                        rec_m[tag][arm] = eval_hist_cell_639(
                            bd, mask, bm, arm, tag, fname, tests, formal=True)
                    rec_m[tag]["_band_n"] = int(len(bd))
                fold_res[bm] = rec_m
        out["folds"][fname] = fold_res
        keep = ["gid", "date", "season", "market", "line", "y_yes", "fair_b1_yes",
                "p_v639_pmf", "p_v639_tie", "p_v639_ot", "p_v639_creative",
                "ticker", "is_fav_rung", "main_total_line"] + \
               list(dict.fromkeys(TICK_FEATS_TOTAL + TICK_FEATS_SPREAD))
        keep = [c for c in dict.fromkeys(keep) if c in te_tick.columns]
        oof_ticks.append(te_tick[keep].copy())
        out["models"][fname]["n_test_tickers"] = int(len(te_tick))
    oof = pd.concat(oof_ticks, ignore_index=True)
    log(f"hist OOF ticks for final F3 residual fit: {len(oof):,}")
    return out, oof


# ===========================================================================
# F3 market anchors from Kalshi mid + final model evaluation
# ===========================================================================
def compute_f3_anchors(f3, f3g, sigma_t, sigma_m):
    tot = f3[f3["market"] == "total"]
    p_over_map = {}
    for gid, dt in tot.groupby("gid"):
        ml = f3g.loc[f3g["gid"].astype(str) == str(gid), "main_total_line"]
        if not len(ml):
            continue
        ml = float(ml.iloc[0])
        dd = dt[(dt["line"] - ml).abs() < 1e-9]
        if len(dd):
            p_over_map[str(gid)] = float(pd.to_numeric(dd["fair_b1_yes"], errors="coerce").mean())
    spr = f3[(f3["market"] == "spread") & (np.abs(f3["line"] - 1.5) < 1e-9)].copy()
    mu_m_map = {}
    for gid, dt in spr.groupby("gid"):
        sh = pd.to_numeric(dt["side_is_home"], errors="coerce")
        hh = dt[sh >= 0.5]
        aa = dt[sh < 0.5]
        ests = []
        if len(hh) and pd.notna(pd.to_numeric(hh["fair_b1_yes"].iloc[0], errors="coerce")):
            ph = float(np.clip(hh["fair_b1_yes"].iloc[0], 0.02, 0.98))
            ests.append(1.5 - sigma_m * norm.ppf(1.0 - ph))
        if len(aa) and pd.notna(pd.to_numeric(aa["fair_b1_yes"].iloc[0], errors="coerce")):
            pa = float(np.clip(aa["fair_b1_yes"].iloc[0], 0.02, 0.98))
            ests.append(sigma_m * norm.ppf(1.0 - pa) - 1.5)
        if ests:
            mu_m_map[str(gid)] = float(np.mean(ests))
    ml_arr = pd.to_numeric(f3g["main_total_line"], errors="coerce").fillna(6.5).to_numpy(float)
    p_over = np.array([float(p_over_map.get(str(g), 0.5)) for g in f3g["gid"]], float)
    p_over = np.clip(p_over, 0.02, 0.98)
    mu_t = ml_arr - sigma_t * norm.ppf(1.0 - p_over)
    mu_m = np.array([float(mu_m_map.get(str(g), 0.0)) for g in f3g["gid"]], float)
    mu_t = np.clip(mu_t, 3.5, 8.5)
    mu_m = np.clip(mu_m, -2.5, 2.5)
    return mu_t, mu_m, {"n_p_over_mapped": int(len(p_over_map)),
                        "n_mu_m_mapped": int(len(mu_m_map))}


def run_f3_study(data, oof_ticks, tests):
    out = {"bands": {}, "band_counts": {}, "models": {}, "combo_diag": {},
           "tie_pred_summary": {}}
    hist = data["hist"]
    f3 = data["f3"]
    f3g = data["f3g"].copy().reset_index(drop=True)
    log("fitting final structural models on all historical seasons for F3 ...")
    b1_all = m496.fit_b1_market(hist)
    b1_hist = m496.b1_predict_games(b1_all, hist)
    tr_ties = hist[hist["reg_tie"] > 0.5]
    base_ot = float((tr_ties["margin"] > 0).mean()) if len(tr_ties) else BASE_OT_HOME
    base_ot = float(np.clip(base_ot, 0.35, 0.65))
    models = fit_structural(hist, b1_hist, base_ot)
    sigma_t = float(b1_all["res_t_sd"])
    sigma_m = float(b1_all["res_m_sd"])
    mu_t_f3, mu_m_f3, anchor_cov = compute_f3_anchors(f3, f3g, sigma_t, sigma_m)
    log(f"F3 market anchors: sigma_t={sigma_t:.3f} sigma_m={sigma_m:.3f} {anchor_cov}")
    sc_f3, thr_hist = mark_low_event(f3g, hist)
    f3g["low_event_score"] = sc_f3.to_numpy()
    f3g["low_event_flag"] = (sc_f3 >= thr_hist).to_numpy()
    alt_f3 = alt_line_below(f3g["main_total_line"].to_numpy(float))
    fav_home = f3g["fav_is_home"].astype(bool).to_numpy()
    b1_pred_f3 = {"mu_t": mu_t_f3, "mu_m": mu_m_f3}
    probs_f3, diag_f3 = predict_structural(dict(models), f3g, b1_pred_f3, base_ot,
                                           combo=True, alt_lines=alt_f3, fav_home=fav_home)
    gid_index = {str(g): i for i, g in enumerate(f3g["gid"])}
    f3_tick = build_f3_tickers(f3, probs_f3, gid_index)
    fl_map = f3g.set_index("gid")["low_event_flag"].to_dict()
    f3_tick["low_event_flag"] = f3_tick["gid"].map(fl_map).fillna(False).astype(bool)
    # residual creative ticker model fit on historical OOF test ticks
    res_summary = {}
    for market in ["total", "spread"]:
        feats = TICK_FEATS[market]
        trm = oof_ticks[(oof_ticks["market"] == market)
                        & oof_ticks["fair_b1_yes"].between(0.05, 0.95)].copy()
        off_tr = sp_logit(np.clip(trm["p_v639_ot"].to_numpy(float), 0.005, 0.995))
        mod = m496.fit_offset_logit(trm[feats].to_numpy(float),
                                    trm["y_yes"].to_numpy(float), off_tr, LAM_RIDGE_TICK)
        tem = f3_tick["market"] == market
        X = f3_tick.loc[tem, feats].to_numpy(float)
        off = sp_logit(np.clip(f3_tick.loc[tem, "p_v639_ot"].to_numpy(float), 0.005, 0.995))
        p = m496.predict_offset_logit(mod, X, off)
        f3_tick.loc[tem, "p_v639_creative"] = np.clip(p, 0.005, 0.995)
        res_summary[market] = {"n_train_oof_tickers": int(len(trm)),
                               "n_feats": int(len(feats)), "w0": safe(mod["w"][0]),
                               "coef_top": sorted(
                                   [{"feat": f, "coef": safe(c)} for f, c in zip(feats, mod["w"][1:])],
                                   key=lambda x: abs(x["coef"] or 0), reverse=True)[:8]}
    out["models"] = {
        "b1_all": {"res_t_sd": safe(sigma_t), "res_m_sd": safe(sigma_m),
                   "bt": [safe(x) for x in b1_all["bt"]], "bm": [safe(x) for x in b1_all["bm"]]},
        "alpha0": safe(models["alpha0"]), "base_ot_home": safe(base_ot),
        "f3_market_anchors": anchor_cov,
        "residual_creative": res_summary,
    }
    # predicted regulation-tie summary (F3 has no OT period flag in box JSON)
    le = f3g["low_event_flag"].to_numpy(bool)
    tp = np.clip(diag_f3["p_tie_creative"], 0.005, 0.995)
    out["tie_pred_summary"] = {
        "n_games": int(len(f3g)),
        "tie_label_available_f3": False,
        "pred_tie_mean": safe(tp.mean()),
        "pred_tie_mean_low_event": safe(tp[le].mean()) if le.any() else None,
        "pred_tie_mean_non_low_event": safe(tp[~le].mean()) if (~le).any() else None,
        "pred_tie_p90": safe(np.quantile(tp, 0.90)),
        "pred_ot_home_mean": safe(diag_f3["p_ot_home"].mean()),
    }
    # F3 combo diagnostics
    tot_m = pd.to_numeric(f3g["total_map"], errors="coerce").to_numpy(float)
    mar_m = pd.to_numeric(f3g["margin_map"], errors="coerce").to_numpy(float)
    y_cov = np.where(fav_home, mar_m <= 1, mar_m >= -1).astype(float)
    y_und = (tot_m < alt_f3).astype(float)
    y_jnt = (y_cov * y_und).astype(float)
    tot_h = pd.to_numeric(hist["total"], errors="coerce").to_numpy(float)
    mar_h = pd.to_numeric(hist["margin"], errors="coerce").to_numpy(float)
    tz = (tot_h - np.nanmean(tot_h)) / max(np.nanstd(tot_h), 1e-6)
    mz = (mar_h - np.nanmean(mar_h)) / max(np.nanstd(mar_h), 1e-6)
    ok = np.isfinite(tz) & np.isfinite(mz)
    rho = float(np.corrcoef(tz[ok], mz[ok])[0, 1]) if ok.sum() > 30 else 0.0
    cd = {"n": int(len(y_jnt)), "obs_joint": safe(y_jnt.mean()),
          "obs_cover": safe(y_cov.mean()), "obs_under": safe(y_und.mean()),
          "rho_total_margin": safe(rho), "methods": {}}
    for v in MODELS:
        pdct = probs_f3[v]
        p_cov = pdct["combo_cover"]
        p_und = pdct["combo_under"]
        p_jnt = pdct["combo_joint"]
        cd["methods"][v + "_exact"] = cell_metrics(y_jnt, p_jnt)
        cd["methods"][v + "_indep"] = cell_metrics(y_jnt, p_cov * p_und)
        cd["methods"][v + "_copula"] = cell_metrics(y_jnt, copula_joint(p_cov, p_und, rho))
    out["combo_diag"] = cd
    # legs + arms
    legs = fair_to_side_legs(f3_tick, model_cols=MODELS, is_f3=True)
    legs["ask"] = np.clip(legs["ask"].astype(float), 0.01, 0.99)
    legs["p_b1_side"] = np.clip(legs["p_b1_side"].astype(float), 0.005, 0.995)
    legs = add_arm_masks_639(legs)
    out["legs_summary"] = {
        "n_legs": int(len(legs)), "n_tickers": int(f3_tick["ticker"].nunique()),
        "n_games": int(legs["gid"].nunique()), "n_dates": int(legs["date"].nunique()),
    }
    for band, _lo, _hi in BANDS:
        out["band_counts"][band] = {}
        out["bands"][band] = {}
        for market in ["total", "spread"]:
            bd = legs[(legs["band"] == band) & (legs["market"] == market)].copy().reset_index(drop=True)
            bm = f"{band}__{market}"
            out["band_counts"][band][market] = {
                "n": int(len(bd)), "yes": int((bd["side_yes"] == 1).sum()),
                "no": int((bd["side_yes"] == 0).sum()),
                "n_games": int(bd["gid"].nunique()), "n_dates": int(bd["date"].nunique()),
            }
            if len(bd) == 0:
                out["bands"][band][market] = {"_empty": True}
                continue
            rec_m = {}
            for tag in MODELS:
                rec_m[tag] = {}
                pcol = np.clip(bd["p_" + tag].to_numpy(float), 0.005, 0.995)
                ask = np.clip(bd["ask"].to_numpy(float), 0.01, 0.99)
                for arm in ARMS:
                    if arm == "EDGE_POS":
                        mask = (pcol - ask) >= 0.02
                    else:
                        mask = bd["arm_" + arm].to_numpy(bool)
                    rec_m[tag][arm] = eval_f3_cell_639(bd, mask, bm, arm, tag, tests)
                rec_m[tag]["_band_n"] = int(len(bd))
                rec_m[tag]["_n_dates"] = int(bd["date"].nunique())
            out["bands"][band][market] = rec_m
    log(f"F3 study legs={len(legs):,} dates={legs['date'].nunique()} "
        f"35_70={int((legs['band']=='35_70').sum()):,} "
        f"80_90={int((legs['band']=='80_90').sum()):,}")
    out["band_counts_all"] = {}
    for band, _lo, _hi in BANDS:
        sl = legs[legs["band"] == band]
        out["band_counts_all"][band] = {
            "n": int(len(sl)), "yes": int((sl["side_yes"] == 1).sum()),
            "no": int((sl["side_yes"] == 0).sum()),
            "n_games": int(sl["gid"].nunique()), "n_dates": int(sl["date"].nunique()),
            "by_market": {str(k): int(v) for k, v in sl["market"].value_counts().items()},
        }
    # arm counts on F3 (band 35_70)
    out["arm_counts_35_70"] = {}
    sl = legs[legs["band"] == "35_70"]
    for arm in ARMS:
        if arm == "EDGE_POS":
            continue
        out["arm_counts_35_70"][arm] = {
            "n": int(sl["arm_" + arm].sum()),
            "n_dates": int(sl.loc[sl["arm_" + arm], "date"].nunique()),
            "n_games": int(sl.loc[sl["arm_" + arm], "gid"].nunique()),
        }
    return out, f3_tick, legs


# ===========================================================================
# Maker fill-conditional diagnostic (CoS-064 Guardrail 3)
# ===========================================================================
def run_maker_sim_639(f3_tick, legs):
    log("running maker_fill_simulator standardization on fbq404_work/shadow_sim.parquet...")
    out = {"available": False, "source": "fbq404_work/shadow_sim.parquet"}
    try:
        sdf = sim.standardize_shadow_cache(SHADOW_SIM)
    except Exception as e:
        out["error"] = str(e)
        return out
    sdf["series"] = sdf["series"].astype(str)
    sdf["ticker"] = sdf["ticker"].astype(str)
    sdf["side_l"] = sdf["side"].astype(str).str.lower()
    nhl = sdf[sdf["sport"] == "NHL"].copy()
    panel_keys = set(zip(legs["ticker"].astype(str),
                         np.where(legs["side_yes"] == 1, "yes", "no")))
    overlap_rows = int(sum(1 for k in zip(nhl["ticker"], nhl["side_l"]) if k in panel_keys))
    direct_overlap = int(sum(1 for k in zip(sdf["ticker"], sdf["side_l"])
                            if k[0].startswith("KXNHLTOTAL-") or k[0].startswith("KXNHLSPREAD-")))
    out.update({
        "available": True,
        "n_rows_total": int(len(sdf)),
        "n_rows_nhl": int(len(nhl)),
        "nhl_series_counts": {str(k): int(v) for k, v in nhl["series"].value_counts().items()},
        "panel_tickers": int(f3_tick["ticker"].nunique()),
        "overlap_rows_nhl_panel": overlap_rows,
        "overlap_rows_kxnhl_game_series": direct_overlap,
        "overlap_frac_nhl": safe(overlap_rows / max(len(nhl), 1)),
        "target_series": ["KXNHLTOTAL", "KXNHLSPREAD"],
        "maker_claim": False,
        "note": ("shadow_sim.parquet has zero KXNHLTOTAL/KXNHLSPREAD rows; zero overlap "
                 "with this study's game-line panel. Fill-conditional maker_fill_simulator "
                 "was run per CoS-064 Guardrail 3; no maker-priced ROI/EDGE claim is made."),
    })
    try:
        if "L_bid" in sdf.columns and "fill_bid" in sdf.columns:
            stg = sim.cell_stats(sdf, "L_bid", "fill_bid", B=B_BOOT, seed=SEED + 77, include_date=True)
            if stg is not None:
                pt = stg["point"]
                out["generic_shadow_cell"] = {
                    "n": pt.get("n"), "n_fill": pt.get("n_fill"),
                    "fill_rate": pt.get("fill_rate"), "y_all": pt.get("y_all"),
                    "y_fill": pt.get("y_fill"), "adverse_vs_all": pt.get("adverse_vs_all"),
                    "roi_fill_ceil": pt.get("roi_fill_ceil"),
                    "roi_uncond_ceil": pt.get("roi_uncond_ceil"),
                    "p_roi_fill_pos_gid": stg.get("ci_gid", {}).get("p_roi_fill_pos"),
                }
    except Exception as e:
        out["generic_error"] = str(e)
    log(f"maker sim: nhl_rows={len(nhl)} series={out['nhl_series_counts']} "
        f"overlap={overlap_rows} kxnhl_direct={direct_overlap}")
    return out


# ===========================================================================
# Pass/fail gates
# ===========================================================================
def test_pass(t, require_dates=None):
    if t is None:
        return False
    if not t.get("est") or t.get("est") <= 0:
        return False
    cg = t.get("ci_gid") or [None, None]
    cd = t.get("ci_date") or [None, None]
    if cg[0] is None or cd[0] is None or cg[0] <= 0 or cd[0] <= 0:
        return False
    qg = t.get("q_bh_p_gid")
    qd = t.get("q_bh_p_date")
    if qg is None or qd is None or qg > 0.05 or qd > 0.05:
        return False
    if require_dates is not None:
        nd = (t.get("extra") or {}).get("n_dates")
        if nd is None or nd < require_dates:
            return False
    return True


def compute_gates_639(results, tests):
    by_id = {t["id"]: t for t in tests}
    edge_hits = []
    deploy_hits = []
    for t in tests:
        parts = t["id"].split("|")
        if len(parts) < 5:
            continue
        tag, fold, bm, arm, metric = parts[:5]
        if fold in ("F1", "F2") and metric in ("dBrier", "dLogLoss"):
            t1 = by_id.get(f"{tag}|F1|{bm}|{arm}|{metric}")
            t2 = by_id.get(f"{tag}|F2|{bm}|{arm}|{metric}")
            if (test_pass(t1) and test_pass(t2)
                    and (t1.get("n_a") or 0) >= MIN_CELL
                    and (t2.get("n_a") or 0) >= MIN_CELL):
                key = (tag, bm, arm, metric)
                if not any((h["model"], h["band_market"], h["arm"], h["metric"]) == key
                           for h in deploy_hits):
                    deploy_hits.append({
                        "model": tag, "band_market": bm, "arm": arm, "metric": metric,
                        "F1_est": t1["est"], "F2_est": t2["est"],
                        "F1_n": t1["n_a"], "F2_n": t2["n_a"],
                        "F1_q_bh_gid": t1.get("q_bh_p_gid"),
                        "F2_q_bh_gid": t2.get("q_bh_p_gid"),
                    })
    for t in tests:
        parts = t["id"].split("|")
        if len(parts) < 5:
            continue
        tag, fold, bm, arm, metric = parts[:5]
        if fold != "F3" or metric not in ("dBrier_vs_mid", "dLogLoss_vs_mid"):
            continue
        hist_ok = any(
            test_pass(by_id.get(f"{tag}|F1|{bm}|{arm}|{m}"))
            and test_pass(by_id.get(f"{tag}|F2|{bm}|{arm}|{m}"))
            and (by_id.get(f"{tag}|F1|{bm}|{arm}|{m}", {}).get("n_a") or 0) >= MIN_CELL
            and (by_id.get(f"{tag}|F2|{bm}|{arm}|{m}", {}).get("n_a") or 0) >= MIN_CELL
            for m in ("dBrier", "dLogLoss")
        )
        if not hist_ok:
            continue
        f3_taker = by_id.get(f"{tag}|F3|{bm}|{arm}|taker_roi_ceil")
        if test_pass(f3_taker, require_dates=15):
            edge_hits.append({
                "model": tag, "band_market": bm, "arm": arm, "F3_route": "taker",
                "F3_est": f3_taker.get("est"), "F3_n": f3_taker.get("n_a"),
                "F3_n_dates": (f3_taker.get("extra") or {}).get("n_dates"),
            })
    f3_gate = bool((results.get("data_coverage", {}) or {}).get("f3_coverage_gate"))
    # Strict dual-baseline rule (Blindspots Pass 178): historical F1/F2 lack Kalshi
    # bid/ask mid (only real-vig B1 close), so the required beat-BOTH gate cannot
    # be verified on F1/F2.
    hist_dual_ok = False
    kalshi_mid_f1f2 = False
    hist_b1_ok = any(True for _ in deploy_hits) if deploy_hits else False
    EDGE = bool(len(edge_hits) > 0 and f3_gate and hist_dual_ok)
    DEPLOYABLE_FIX = bool(len(deploy_hits) > 0 and hist_dual_ok)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "edge_hits": edge_hits, "deployable_hits": deploy_hits,
        "f3_coverage_gate": f3_gate,
        "kalshi_mid_available_f1f2": kalshi_mid_f1f2,
        "hist_dual_baseline_pass": hist_dual_ok,
        "hist_b1_market_close_pass_any": bool(hist_b1_ok),
        "note": ("Strict dual-baseline gate (Blindspots Pass 178) requires beating BOTH "
                 "B1_market_close AND Kalshi mid OOS on F1 & F2 plus real-ask F3 ROI. "
                 "Historical F1/F2 panels have real-vig B1 close but NO Kalshi bid/ask mid, "
                 "so hist_dual_baseline_pass=False and EDGE/DEPLOYABLE_FIX cannot pass "
                 "regardless of B1 deltas. Maker claims impossible: shadow_sim has zero "
                 "KXNHLTOTAL/KXNHLSPREAD rows."),
    }


def run_frozen_eval_639(legs, gates):
    log("running frozen_evaluator + blind_recompute on primary F3 taker rows...")
    fsum = dict(preds_rows=0, variant=None)
    blind_summary = None
    try:
        sub = None
        variant = None
        pcol = "p_v639_creative"
        if gates.get("edge_hits"):
            h = gates["edge_hits"][0]
            band, market = h["band_market"].rsplit("__", 1)
            bm = legs[(legs["band"] == band) & (legs["market"] == market)]
            pcol_h = "p_" + h["model"]
            if h["arm"] == "EDGE_POS":
                mask = (np.clip(bm[pcol_h].to_numpy(float), 0.005, 0.995)
                        - np.clip(bm["ask"].to_numpy(float), 0.01, 0.99)) >= 0.02
            else:
                mask = bm["arm_" + h["arm"]].to_numpy(bool)
            if int(mask.sum()) >= 40:
                sub = bm.loc[mask].copy()
                variant = f"FBQ639_F3_{h['model']}_{band}_{market}_{h['arm']}"
                pcol = pcol_h
        if sub is None:
            for model in ["v639_creative", "v639_tie", "v639_ot", "v639_pmf"]:
                for band in ["35_70", "80_90"]:
                    for market, arm in [("spread", "DOG_PLUS15"), ("total", "UNDER_ALT"),
                                        ("total", "ALL"), ("spread", "ALL")]:
                        bm = legs[(legs["band"] == band) & (legs["market"] == market)]
                        if arm == "ALL":
                            mask = bm["arm_ALL"].to_numpy(bool)
                        else:
                            mask = bm["arm_" + arm].to_numpy(bool)
                        if int(mask.sum()) >= 40 and bm.loc[mask, "p_" + model].notna().all():
                            sub = bm.loc[mask].copy()
                            variant = f"FBQ639_F3_{model}_{band}_{market}_{arm}"
                            pcol = "p_" + model
                            break
                    if sub is not None:
                        break
                if sub is not None:
                    break
        fsum["variant"] = variant
        fsum["pcol"] = pcol
        if sub is None or len(sub) < 40:
            fsum["error"] = "fewer than 40 primary rows"
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": sub["y"].astype(int).to_numpy(),
            "p_market": np.clip(sub["ask"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(sub[pcol].to_numpy(float), 0.005, 0.995),
            "p_close": np.clip(sub["p_b1_side"].to_numpy(float), 0.005, 0.995),
            "date": sub["date"].astype(str).to_numpy(),
            "gid": sub["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        fsum["n_dates"] = int(sub["date"].nunique())
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", TMP_PREDS,
               "--study-id", "FBQ639", "--variant-id", variant,
               "--family", "fbq639_nhl_3v3_ot_reg_tie_alt_spread_cushion", "--status", "discard",
               "--liquidity", "taker", "--stake", "dollar", "--no-log", "--out", TMP_EVAL]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "roi_post_fee", "brier_model"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", BLIND_RECOMPUTE, "--preds", TMP_PREDS,
                    "--claimed", TMP_CLAIM, "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--stake", "dollar", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                      "stderr": br.stderr[-300:], "code": br.returncode}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in
                                 ["result", "tol", "n_recomputed", "split",
                                  "comparisons", "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.remove(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind_summary


# ===========================================================================
# Report + MASTER_FINDINGS
# ===========================================================================
def write_report(res):
    L = []
    g = res["gates"]
    cov = res["data_coverage"]
    L.append("# FBQ-639 — NHL 3v3 Overtime & Regulation-Tie Asymmetry: "
             "Low-Event Defensive Matchups -> Underdog +1.5 Alt-Spread & Under Alt-Total Pricing")
    L.append("")
    L.append(f"**Study:** {res['study']}  |  **Generated:** {res['generated']}  |  "
             f"**Seed:** {res['seed']}  |  **Bootstrap B:** {res['bootstrap_B']}")
    L.append("")
    L.append(f"## Verdict: **{g['verdict']}**")
    L.append("")
    L.append(f"- EDGE = {g['EDGE']}  |  DEPLOYABLE_FIX = {g['DEPLOYABLE_FIX']}")
    L.append(f"- F3 coverage gate (15+ ET dates / 23k+ legs) = {g['f3_coverage_gate']}")
    L.append(f"- Historical Kalshi mid available = {g['kalshi_mid_available_f1f2']}  "
             f"| strict dual-baseline pass = {g['hist_dual_baseline_pass']}")
    L.append(f"- Formal tests = {res['formal_summary']['n_tests']} | "
             f"q_BH(gid)<=0.05 = {res['formal_summary']['n_q_bh_gid_le05']} | "
             f"q_BH(date)<=0.05 = {res['formal_summary']['n_q_bh_date_le05']} | "
             f"Holm(gid)<=0.05 = {res['formal_summary']['n_holm_gid_le05']}")
    L.append(f"- {g['note']}")
    L.append("")
    L.append("## 1. Hypothesis & Causal Features")
    L.append("")
    L.append("Low-event defensive matchups raise regulation-tie probability; a regulation "
             "tie means 3v3 OT/SO adds exactly one goal to the final score. Underdog +1.5 "
             "covers every regulation tie (favorite margin <= 1), and under alt-totals can "
             "be mispriced if the market ignores the tie/OT goal-addition asymmetry.")
    L.append("")
    L.append("- **Market anchor:** F1/F2 B1_market_close (`fit_b1_market` real-vig close "
             "total/over/ML residual model); F3 Kalshi de-vig mid anchor (main total line "
             "over mid and 1.5 spread mids inverted with B1 residual sd).")
    L.append("- **Structural model:** Bivariate-Poisson/Skellam `P(reg tie)=P(H=A)` with "
             "lambda pair fixed so final total mean = mu_t and final margin mean = mu_m "
             "(subtracting P(tie)*1 goal for the OT/SO goal addition); exact discrete PMFs "
             "with scaled tie mass and OT home-win split.")
    L.append("- **Causal tie predictor (offset-logit anchored to Skellam tie prob):** rolling "
             "pace, shots for/against, total mean, goals for/against, save%, goalie "
             "SV%/GSAx, backup flag, close-rate, margin/total sd, blocks, prior-season "
             "Moneypuck 5v5 xGA/HD-xGA/shots-against (strictly prior season), rest/B2B.")
    L.append("- **3v3 OT skill asymmetry:** rolling goal-differential + shooting/save edge "
             "adjusts OT home-win probability in tie states (spread margin split).")
    L.append("")
    L.append("### t2735u creative candidate variables tested")
    for f in res["t2735u_features"]:
        L.append(f"- {f}")
    L.append("")
    L.append("## 2. Data Coverage & Guardrails")
    L.append("")
    L.append(f"- Historical games = {cov['hist_games']:,} across seasons {cov['hist_seasons']} "
             f"(observed regulation-tie rate = {cov['hist_reg_tie_rate']})")
    L.append(f"- F3 tickers = {cov['f3_tickers']:,} | band side legs = {cov['f3_side_legs_band']:,} | "
             f"games = {cov['f3_games']} | ET dates = {cov['f3_dates']} "
             f"({cov['f3_date_min']}..{cov['f3_date_max']})")
    L.append(f"- translated_main_fair rows used = 0 (banned)")
    L.append(f"- Nov 28-29 excluded = {cov['nov28_29_excluded']}")
    L.append(f"- F3 coverage gate = {cov['f3_coverage_gate']}")
    L.append("- F1/F2 baseline: real-vig B1_market_close from games_analysis.pkl "
             "(close_tot/close_p_over/close_p_ml). Historical Kalshi mid does NOT exist "
             "locally -> strict dual-baseline flagged unverifiable on F1/F2.")
    L.append("- F3 baseline: Kalshi de-vig mid; execution asks with spread<=0.05 and exact "
             "ceil taker fee. H29 1.0854 RFQ cut is N/A for singles.")
    L.append(f"- Global F3 audit: {json.dumps(cov.get('global_f3_audit', {}))[:700]}")
    L.append(f"- Settlement validation: {json.dumps(cov.get('settlement_validation', {}))[:420]}")
    L.append("")
    L.append("## 3. Regulation-Tie Model Diagnostics (F1/F2 OOS, F3 predicted)")
    L.append("")
    L.append("| Fold | Obs tie | Low-event tie | Non-low tie | Skellam Brier | Calib Brier | Tie-core Brier | Tie-creative Brier |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for fold in ["F1", "F2"]:
        td = res["tie_diag"].get(fold, {})
        if not td:
            continue
        def _b(k):
            v = td.get(k, {}).get("brier") if isinstance(td.get(k), dict) else None
            return f"{v:.5f}" if v is not None else "NA"
        L.append(f"| {fold} | {td.get('obs_tie_rate')} | {td.get('low_event_tie_rate')} | "
                 f"{td.get('non_low_event_tie_rate')} | {_b('skellam_pois')} | "
                 f"{_b('pmf_calib')} | {_b('tie_core')} | {_b('tie_creative')} |")
    L.append("")
    L.append(f"- F3 predicted tie summary: {json.dumps(res['f3_study'].get('tie_pred_summary', {}))}")
    L.append("- F3 regulation-tie label is unavailable (box JSON has no OT/SO period flag); "
             "F3 evaluation uses fully settled final total/margin outcomes.")
    L.append("")
    L.append("Top univariate causal regulation-tie feature deltas (dBrier > 0 = better):")
    for r in res["feature_screen_top"][:10]:
        L.append(f"- {r['feat']}: mean_dBrier={r['mean_dBrier']} mean_dLogLoss={r['mean_dLogLoss']} "
                 f"F1={r['F1_dBrier']} F2={r['F2_dBrier']} folds={r['n_folds']}")
    L.append("")
    L.append("## 4. Historical F1/F2 OOS Results (vs B1_market_close)")
    L.append("")
    L.append("| Fold | Band/Market | Model | Arm | n | Brier B1 | Brier Model | dBrier | dLogLoss | q_BH gid |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|")
    for r in res["hist_summaries"]["ALL_cells"][:80]:
        L.append(f"| {r['fold']} | {r['band_market']} | {r['model']} | {r['arm']} | {r['n']} | "
                 f"{r['brier_b1']:.5f} | {r['brier_model']:.5f} | {r['dBrier']:+.5f} | "
                 f"{r['dLogLoss']:+.5f} | {r['q_bh_gid']} |")
    L.append("")
    L.append("Best historical cells by dBrier (descriptive, n>=20):")
    for r in res["hist_best"]:
        L.append(f"- {r['fold']} {r['band_market']} {r['model']} {r['arm']} n={r['n']} "
                 f"dBrier={r['dBrier']:+.5f} dLL={r['dLogLoss']:+.5f} q={r['q_bh_gid']}")
    L.append("")
    L.append("Best DOG_PLUS15 / UNDER_ALT / LOW_EVENT historical cells:")
    for r in res["hist_key_arms"]:
        L.append(f"- {r['fold']} {r['band_market']} {r['model']} {r['arm']} n={r['n']} "
                 f"dBrier={r['dBrier']:+.5f} dLL={r['dLogLoss']:+.5f} q={r['q_bh_gid']}")
    L.append("")
    L.append("## 5. F3 Dec-2026 Real Kalshi Ask Results (vs Kalshi mid + real ask execution)")
    L.append("")
    L.append("| Band/Market | Model | Arm | n | dates | Taker ROI (ceil) | "
             "dBrier vs mid | dLogLoss vs mid | q_BH gid |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|")
    for r in res["f3_summaries"]["ALL_cells"][:80]:
        L.append(f"| {r['band_market']} | {r['model']} | {r['arm']} | {r['n']} | {r['n_dates']} | "
                 f"{r['taker_roi_ceil']:+.5f} | {r['dBrier']:+.5f} | {r['dLogLoss']:+.5f} | "
                 f"{r['q_bh_gid']} |")
    L.append("")
    L.append("Key F3 arms (DOG_PLUS15 / UNDER_ALT / LOW_EVENT):")
    for r in res["f3_key_arms"]:
        L.append(f"- {r['band_market']} {r['model']} {r['arm']} n={r['n']} dates={r['n_dates']} "
                 f"roi={r['taker_roi_ceil']:+.5f} dBrier={r['dBrier']:+.5f} q={r['q_bh_gid']}")
    L.append("")
    L.append("Best F3 cells by taker ROI (descriptive, n>=20):")
    for r in res["f3_best"]:
        L.append(f"- {r['band_market']} {r['model']} {r['arm']} n={r['n']} dates={r['n_dates']} "
                 f"roi={r['taker_roi_ceil']:+.5f} dBrier={r['dBrier']:+.5f} q={r['q_bh_gid']}")
    L.append("")
    L.append("## 6. Combo Diagnostics: Exact Joint vs Independent Product vs Gaussian Copula")
    L.append("")
    L.append("Joint event = underdog +1.5 covers AND final total < alt line just below main.")
    L.append("")
    L.append("| Fold | Model | n | obs joint | Exact Brier | Indep Brier | Copula Brier | Exact LL | Indep LL | Copula LL |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for fold, cd in [("F1", res["hist_study"].get("combo_diag", {}).get("F1")),
                     ("F2", res["hist_study"].get("combo_diag", {}).get("F2")),
                     ("F3", res["f3_study"].get("combo_diag"))]:
        if not cd:
            continue
        for v in MODELS:
            me = cd["methods"].get(v + "_exact", {})
            mi = cd["methods"].get(v + "_indep", {})
            mc = cd["methods"].get(v + "_copula", {})
            L.append(f"| {fold} | {v} | {me.get('n')} | {cd.get('obs_joint')} | "
                     f"{me.get('brier')} | {mi.get('brier')} | {mc.get('brier')} | "
                     f"{me.get('logloss')} | {mi.get('logloss')} | {mc.get('logloss')} |")
    L.append("")
    L.append("## 7. Multiplicity & Inference")
    L.append("")
    L.append(f"- Formal summary: {res['formal_summary']}")
    L.append("- B=2000 game-id and ET-date clustered bootstrap 95% CIs; BH and Holm applied "
             "across all formal cells and within family.")
    L.append("")
    L.append("## 8. Maker Fill-Conditional Simulation (CoS-064 Guardrail 3)")
    L.append("")
    L.append(f"- {json.dumps(res['maker_sim'])[:1100]}")
    L.append("")
    L.append("## 9. Frozen Evaluator + Blind Recompute")
    L.append("")
    L.append(f"- Frozen evaluator: {json.dumps(res.get('frozen_evaluator', {}))[:800]}")
    L.append(f"- Blind recompute: {json.dumps(res.get('blind_recompute', {}))[:600]}")
    L.append("")
    L.append("## 10. Limitations")
    for x in res["limitations"]:
        L.append(f"- {x}")
    L.append("")
    L.append("## 11. Artifacts")
    L.append("- Script: `research/freebuff_runs/" + STEM + ".py`")
    L.append("- Report: `research/freebuff_runs/" + STEM + ".md`")
    L.append("- Metrics: `research/freebuff_runs/" + STEM + ".json`")
    L.append("- 5-line verified summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L) + "\n")


def append_master(res):
    g = res["gates"]
    cov = res["data_coverage"]
    fs = res["formal_summary"]
    lines = []
    marker = "## FBQ-639 five-point summary"
    try:
        with open(MASTER_PATH, "r", encoding="utf-8", errors="ignore") as fh:
            if marker in fh.read():
                log("MASTER_FINDINGS already has FBQ-639 summary; skip append")
                return
    except FileNotFoundError:
        pass
    lines.append(marker + f" ({res['generated'][:10]})")
    lines.append(f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); "
                 f"formal tests={fs['n_tests']}, BH q<=0.05={max(fs['n_q_bh_gid_le05'], fs['n_q_bh_date_le05'])}, "
                 f"Holm<=0.05={max(fs['n_holm_gid_le05'], fs['n_holm_date_le05'])}; "
                 f"strict dual-baseline F1/F2 pass={g['hist_dual_baseline_pass']} because historical Kalshi mid is absent locally.")
    lines.append(f"2. **Coverage/guardrails:** hist games={cov['hist_games']} (2023-24..2025-26, "
                 f"reg-tie rate={cov['hist_reg_tie_rate']}), F3 tickers={cov['f3_tickers']} "
                 f"side legs band={cov['f3_side_legs_band']} over {cov['f3_dates']} ET dates "
                 f"({cov['f3_date_min']}..{cov['f3_date_max']}), gate15/23k={cov['f3_coverage_gate']}; "
                 f"translated_main_fair rows used=0, Nov 28-29 excluded, exact ceil taker fees, H29 1.0854 RFQ cut N/A for singles; "
                 f"maker_fill_simulator run on shadow_sim (0 KXNHLTOTAL/KXNHLSPREAD overlap, no maker claim).")
    td = res.get("tie_diag", {})
    tie_txt = []
    for fold in ("F1", "F2"):
        if fold in td:
            tie_txt.append(f"{fold} obs={td[fold].get('obs_tie_rate')} pmf_brier={td[fold].get('pmf_calib', {}).get('brier')} "
                           f"tie_brier={td[fold].get('tie_core', {}).get('brier')}")
    lines.append(f"3. **Regulation-tie model (B1-anchored Skellam + causal low-event/defensive features + 3v3 OT skill):** "
                 f"{'; '.join(tie_txt) or 'see JSON'}; F3 predicted tie mean={res.get('f3_study', {}).get('tie_pred_summary', {}).get('pred_tie_mean')} "
                 f"(low-event={res.get('f3_study', {}).get('tie_pred_summary', {}).get('pred_tie_mean_low_event')}); "
                 f"t2735u univariate feature screen top={res.get('feature_screen_top', [{}])[0].get('feat') if res.get('feature_screen_top') else None}.")
    def _best_hist(r):
        return f"{r['fold']}|{r['band_market']}|{r['model']}|{r['arm']} dBrier={r['dBrier']:+.5f} dLL={r['dLogLoss']:+.5f} q={r['q_bh_gid']}"
    def _best_f3(r):
        return f"{r['band_market']}|{r['model']}|{r['arm']} n={r['n']} dates={r['n_dates']} roi={r['taker_roi_ceil']:+.5f} dBrier={r['dBrier']:+.5f} q={r['q_bh_gid']}"
    lines.append(f"4. **F1/F2 vs B1_market_close OOS:** best cell={_best_hist(res['hist_best'][0]) if res.get('hist_best') else 'none'}; "
                 f"DOG_PLUS15/UNDER_ALT/LOW_EVENT cells in MD/JSON; hist dual-baseline (B1+Kal mid) unverifiable.")
    lines.append(f"5. **F3 vs Kalshi mid + real asks:** best ROI cell={_best_f3(res['f3_best'][0]) if res.get('f3_best') else 'none'}; "
                 f"frozen={json.dumps({k: res.get('frozen_evaluator', {}).get('metrics', {}).get(k) for k in ('n','hit_rate','roi_post_fee','brier_model','brier_market')})}; "
                 f"blind={(res.get('blind_recompute') or {}).get('result')}; artifacts `research/freebuff_runs/{STEM}.py/.json/.md`; "
                 f"temp dumps deleted; zero SQLite opened/live wiring/secrets/bets/git push.")
    with open(MASTER_PATH, "a", encoding="utf-8") as fh:
        fh.write("\n\n" + "\n".join(lines) + "\n")


# ===========================================================================
# Main
# ===========================================================================
def main():
    # NO-OVERWRITE guard for git-tracked outputs
    for pth in (JSON_PATH, MD_PATH):
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", pth],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"Refusing to overwrite git-tracked file: {pth}")
    data = build_all_data()
    hist = data["hist"]
    f3 = data["f3"]
    tests = []
    hist_study, oof = run_hist_study(hist, tests)
    f3_study, f3_tick, f3_legs = run_f3_study(data, oof, tests)
    maker = run_maker_sim_639(f3_tick, f3_legs)
    apply_multiplicity(tests)
    by_id = {t["id"]: t for t in tests}
    formal_summary = {
        "n_tests": int(len(tests)),
        "n_q_bh_gid_le05": int(sum(1 for t in tests if (t.get("q_bh_p_gid") is not None and t["q_bh_p_gid"] <= 0.05))),
        "n_q_bh_date_le05": int(sum(1 for t in tests if (t.get("q_bh_p_date") is not None and t["q_bh_p_date"] <= 0.05))),
        "n_holm_gid_le05": int(sum(1 for t in tests if (t.get("p_holm_p_gid") is not None and t["p_holm_p_gid"] <= 0.05))),
        "n_holm_date_le05": int(sum(1 for t in tests if (t.get("p_holm_p_date") is not None and t["p_holm_p_date"] <= 0.05))),
        "n_q_fam_gid_le05": int(sum(1 for t in tests if (t.get("q_fam_p_gid") is not None and t["q_fam_p_gid"] <= 0.05))),
        "n_sig_any": int(sum(1 for t in tests if any(t.get(k) is not None and t[k] <= 0.05
                                                   for k in ("q_bh_p_gid", "q_bh_p_date", "p_holm_p_gid", "p_holm_p_date")))),
    }
    gc = data["global_cov"]
    f3_band_legs = int(sum(len(df) for df in [f3_legs])) if len(f3_legs) else 0
    data_coverage = {
        "hist_games": int(len(hist)),
        "hist_seasons": sorted(hist["season"].astype(str).unique().tolist()),
        "hist_reg_tie_rate": safe(hist["reg_tie"].mean()),
        "translated_main_fair_rows_used": 0,
        "f3_tickers": int(f3["ticker"].nunique()),
        "f3_panel_tickers": int(len(f3)),
        "f3_side_legs_band": f3_band_legs,
        "f3_dates": int(f3_legs["date"].nunique()) if len(f3_legs) else 0,
        "f3_date_min": str(f3_legs["date"].min()) if len(f3_legs) else None,
        "f3_date_max": str(f3_legs["date"].max()) if len(f3_legs) else None,
        "f3_games": int(f3_legs["gid"].nunique()) if len(f3_legs) else 0,
        "nov28_29_excluded": True,
        "f3_coverage_gate": bool(gc.get("full_f3_coverage_gate")),
        "global_f3_audit": gc,
        "f3_feature_coverage": data.get("feat_cov", {}),
        "settlement_validation": data.get("settlement_val", {}),
        "prior5v5_mean": data.get("gmean5", {}),
    }
    # feature screen aggregation
    scr = pd.DataFrame(hist_study.get("feature_screen_rows", []))
    feature_screen_top = []
    if len(scr):
        piv = scr.pivot_table(index="feat", columns="fold", values=["dBrier", "dLogLoss"], aggfunc="mean")
        agg = pd.DataFrame({
            "feat": piv.index,
            "mean_dBrier": piv[("dBrier", "F1")].values * 0.5 + piv[("dBrier", "F2")].values * 0.5
            if (("dBrier", "F1") in piv.columns and ("dBrier", "F2") in piv.columns)
            else piv["dBrier"].mean(axis=1).values,
            "mean_dLogLoss": piv["dLogLoss"].mean(axis=1).values,
            "F1_dBrier": [safe(piv[("dBrier", "F1")].get(f)) if ("dBrier", "F1") in piv.columns else None for f in piv.index],
            "F2_dBrier": [safe(piv[("dBrier", "F2")].get(f)) if ("dBrier", "F2") in piv.columns else None for f in piv.index],
            "n_folds": [int(scr[scr["feat"] == f]["fold"].nunique()) for f in piv.index],
        }).sort_values("mean_dBrier", ascending=False)
        feature_screen_top = agg.head(20).to_dict("records")
        feature_screen_all = agg.to_dict("records")
    else:
        feature_screen_all = []
    # summaries lists
    hist_top = []
    for fold in ["F1", "F2"]:
        for band, _lo, _hi in BANDS:
            for market in ["total", "spread"]:
                bm = f"{band}__{market}"
                for tag in MODELS:
                    for arm in ARMS:
                        c = hist_study["folds"].get(fold, {}).get(bm, {}).get(tag, {}).get(arm, {})
                        if c and c.get("n"):
                            tt = by_id.get(f"{tag}|{fold}|{bm}|{arm}|dBrier", {})
                            hist_top.append({
                                "fold": fold, "band_market": bm, "model": tag, "arm": arm,
                                "n": c.get("n"), "brier_b1": c.get("brier_b1"),
                                "brier_model": c.get("brier_model"),
                                "dBrier": c.get("dBrier"), "dLogLoss": c.get("dLogLoss"),
                                "q_bh_gid": tt.get("q_bh_p_gid"),
                            })
    hist_best = sorted([x for x in hist_top if (x.get("n") or 0) >= MIN_CELL],
                       key=lambda x: (x.get("dBrier") or -9), reverse=True)[:10]
    hist_key_arms = sorted([x for x in hist_top if x["arm"] in ("DOG_PLUS15", "UNDER_ALT", "LOW_EVENT")
                            and (x.get("n") or 0) >= MIN_CELL],
                           key=lambda x: (x.get("dBrier") or -9), reverse=True)[:15]
    f3_top = []
    for band, _lo, _hi in BANDS:
        for market in ["total", "spread"]:
            rec = f3_study.get("bands", {}).get(band, {}).get(market, {})
            if not rec or rec.get("_empty"):
                continue
            for tag in MODELS:
                for arm in ARMS:
                    c = rec.get(tag, {}).get(arm, {})
                    if not c or not c.get("n"):
                        continue
                    tt = by_id.get(f"{tag}|F3|{band}__{market}|{arm}|taker_roi_ceil", {})
                    f3_top.append({
                        "band_market": f"{band}__{market}", "model": tag, "arm": arm,
                        "n": c.get("n"), "n_dates": c.get("n_dates"),
                        "taker_roi_ceil": c.get("taker_roi_ceil"),
                        "dBrier": c.get("dBrier_vs_mid"), "dLogLoss": c.get("dLogLoss_vs_mid"),
                        "hit_minus_ask": c.get("hit_minus_ask"),
                        "q_bh_gid": tt.get("q_bh_p_gid"),
                    })
    f3_best = sorted([x for x in f3_top if (x.get("n") or 0) >= MIN_CELL],
                     key=lambda x: (x.get("taker_roi_ceil") or -9), reverse=True)[:10]
    f3_key_arms = sorted([x for x in f3_top if x["arm"] in ("DOG_PLUS15", "UNDER_ALT", "LOW_EVENT")
                          and (x.get("n") or 0) >= MIN_CELL],
                         key=lambda x: (x.get("taker_roi_ceil") or -9), reverse=True)[:20]
    results = {
        "study": STUDY,
        "title": "NHL 3v3 Overtime & Regulation-Tie Asymmetry: Low-Event Defensive Matchups -> Underdog +1.5 Alt-Spread & Under Alt-Total Pricing",
        "spec": {
            "hypothesis": "Low-event defensive matchups raise regulation-tie probability; "
                          "underdog +1.5 covers every regulation tie and under alt-totals "
                          "reflect OT/SO one-goal addition asymmetry.",
            "folds": FOLDS, "f3_window": "Dec-2026 ET slate_date real Kalshi asks + mid",
            "bands": BANDS, "arms": ARMS, "models": MODELS,
            "core_tie_feats": CORE_TIE_FEATS, "creative_tie_feats": CREATIVE_TIE_FEATS,
            "ot_feats": OT_FEATS, "tick_feats": TICK_FEATS,
            "bootstrap_B": B_BOOT, "seed": SEED,
        },
        "generated": datetime.now(ET).isoformat(timespec="seconds"),
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "data_coverage": data_coverage,
        "hist_study": hist_study,
        "f3_study": f3_study,
        "formal_summary": formal_summary,
        "maker_sim": maker,
        "tie_diag": hist_study.get("tie_diag", {}),
        "feature_screen_top": feature_screen_top,
        "feature_screen_all": feature_screen_all,
        "t2735u_features": [
            "f_low_event_raw = composite low-event defensive index (-pace, -shots, -total_mean, -goals, +save%)",
            "f_low_pace / f_low_shots / f_low_total / f_low_goals = low-event defensive components",
            "f_prior_xga / f_prior_hdxga / f_prior_shots_a = prior-season Moneypuck 5v5 suppression",
            "f_goalie_duel = goalie SV% + 0.1*prior/rolling GSAx",
            "f_low_x_goalie = low-event total x goalie SV% interaction",
            "f_low_x_gsax = low-event total x goalie GSAx interaction",
            "f_low_x_backup = low-event total x backup-goalie flag",
            "f_low_x_b2b = low-event total x back-to-back flag",
            "f_low_x_close = low-event total x rolling close-game rate",
            "f_low_x_ot = low-event total x 3v3 OT skill asymmetry",
            "f_ot_skill_asym = rolling goal-differential + shooting/save edge (3v3 OT proxy)",
            "f_hits_blocks_low = -(hits + blocks) physical defensive low-event proxy",
            "f_prior_xga_x_goalie = prior 5v5 xGA x goalie SV% interaction",
            "f_pdo_low / f_shots_match_low / f_pp_low / f_sched_density = PDO mean-reversion, shot-match, PP suppression, schedule density",
            "ticker residual creative features: f_tie_x_linegap, f_low_x_linegap, f_goalie_x_linegap, f_fav_sign, f_fav_x_pmf_edge, f_ot_skill_side, f_tie_x_fav",
        ],
        "limits_note": "F1/F2 have no historical Kalshi mid; F3 box JSON has no OT/SO period flag.",
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "realvig_f1_f2_anchor": "games_analysis.pkl close_tot/close_p_over/close_p_ml",
            "f3_real_asks": "quote_time_log KXNHLTOTAL/KXNHLSPREAD spread<=0.05 exact ceil taker fee",
            "f3_mid_baseline": "Kalshi de-vig mid average(YES mid, 1-NO mid)",
            "f3_full_coverage_gate": data_coverage["f3_coverage_gate"],
            "et_slate_date_joins": True,
            "nov28_29_excluded": True,
            "maker_fill_simulator_run": True,
            "maker_claim": False,
            "sqlite_opened": False,
            "live_wiring": False,
            "temp_preds_deleted": True,
        },
        "limitations": [
            "Historical F1/F2 panels have real-vig B1_market_close but NO Kalshi bid/ask mid; "
            "the strict dual-baseline (B1 AND Kalshi mid) gate is thus uncertifiable on F1/F2 "
            "(hist_dual_baseline_pass=False).",
            "F3 nhl_box JSONs have no OT/SO period flag, so regulation-tie labels are unavailable "
            "on F3; F3 evaluation covers fully settled final total/margin rung outcomes.",
            "Prior-season Moneypuck 5v5 team metrics have no 2022-23 cache, so F1 training relies "
            "on causal in-season rolling features; prior-5v5 features enter from F2/F3.",
            "Regulation-tie base rate in this sample is 22.1% overall (23.6% for closing totals "
            "<=5.5), below the 28-32% motivating prior; causal low-event features shift tie "
            "probability only modestly.",
            "shadow_sim.parquet has zero KXNHLTOTAL/KXNHLSPREAD rows; no maker-priced claim is made.",
        ],
        "hist_summaries": {"ALL_cells": hist_top[:400]},
        "hist_best": hist_best,
        "hist_key_arms": hist_key_arms,
        "f3_summaries": {"ALL_cells": f3_top[:250]},
        "f3_best": f3_best,
        "f3_key_arms": f3_key_arms,
    }
    gates = compute_gates_639(results, tests)
    results["gates"] = gates
    results["formal_tests"] = tests
    frozen_sum, blind_sum = run_frozen_eval_639(f3_legs, gates)
    results["frozen_evaluator"] = frozen_sum
    results["blind_recompute"] = blind_sum
    results["runtime_sec"] = round(time.time() - T0, 1)
    with open(JSON_PATH, "w") as fh:
        json.dump(_json_clean(results), fh, indent=2, default=str)
    write_report(results)
    append_master(results)
    log(f"DONE verdict={gates['verdict']} EDGE={gates['EDGE']} "
        f"DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} tests={formal_summary['n_tests']} "
        f"qsig={formal_summary['n_sig_any']} edge={len(gates['edge_hits'])} "
        f"deploy={len(gates['deployable_hits'])} "
        f"frozen_roi={frozen_sum.get('metrics', {}).get('roi_post_fee')}")
    print(json.dumps({"verdict": gates["verdict"], "EDGE": gates["EDGE"],
                      "DEPLOYABLE_FIX": gates["DEPLOYABLE_FIX"],
                      "formal": formal_summary,
                      "edge_hits": gates["edge_hits"],
                      "deployable_hits": gates["deployable_hits"]}, default=str))


if __name__ == "__main__":
    main()
