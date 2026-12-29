#!/usr/bin/env python3
"""FBQ-638: NHL Special-Teams Net-xG Differential x Opposing Goalie
High-Danger Rebound-Control Rate -> KXNHLTOTAL & KXNHLSPREAD Alt-Rungs.

Research only. Zero live wiring, zero bets/API calls, no credential reads,
no SQLite opened/written, no live daemons touched. All new files stay under
research/freebuff_runs/. Intermediate prediction dumps are deleted after
frozen_evaluator + blind_recompute.

Hypothesis
----------
Causal team PP xGF/60 (prior season Moneypuck 5on4 team xG/60 + causal in-season
PP GF/PP shot rates) combined with opponent PK xGA/60 (prior season 4on5 team
xG/60 + causal in-season PK GA rate), expected penalty count (causal rolling
penalties taken/drawn per game), and starting-goalie high-danger rebound-
allowance rate (prior season Moneypuck goalie rebounds/HD shots/rebounds-above-
expected, empirical-Bayes shrunk) improve KXNHLTOTAL / KXNHLSPREAD rung
probabilities on 35-70c and 80-90c alt rungs vs B1_market_close and Kalshi mid.

CoS-064 guardrails
------------------
1. NO synthetic-ask ROI: translated_main_fair (fair == ask) zero-vig rows are
   banned. F1/F2 use real-vig closing anchors from research/nhl_factors/
   games_analysis.pkl (close_tot / close_p_over / close_p_ml de-vigged from
   real book decimal odds; audited against close_d_over/under & close_d_ml).
   F3 uses real Kalshi KXNHLTOTAL/KXNHLSPREAD asks from quote_time_log
   (spread <= 0.05, exact ceil taker fee, unmatched/DNP excluded) and Kalshi
   de-vig mid as the market baseline.
2. ET slate_date joins everywhere (UTC timestamps converted to America/New_York);
   Nov 28-29 excluded; full 15+ ET-date Dec-2026 quote_time_log + results.jsonl
   coverage audited. Historical F1/F2 have NO Kalshi bid/ask mid (only real-vig
   close) -> strict dual-baseline (B1_market_close AND Kalshi mid) is flagged
   unverifiable on F1/F2 (gate cannot pass without both).
3. ANY maker ROI/EDGE claim requires maker_fill_simulator.py against
   fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c;
   fill-conditional E[y | ask_crosses_bid_pretip], B=2000 gid/date clustered).
   shadow_sim has zero KXNHLTOTAL/KXNHLSPREAD rows -> no maker claim/gate.

Limitations disclosed in report: prior-season Moneypuck team/goalie aggregates
are season caches (strictly prior season only; 2023-24 has no 2022-23 cache, so
prior-season ST xG / goalie-rebound features are F2/F3-only and F1 relies on
causal in-season rolling PP/PK goal & penalty rates).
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

warnings.filterwarnings("ignore")
T0 = time.time()

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq638_nhl_pp_pk_differential_goalie_rebound_control_totals"
JSON_PATH = os.path.join(HERE, STEM + ".json")
MD_PATH = os.path.join(HERE, STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")
FBQ496_PATH = os.path.join(HERE, "fbq496_nhl_goalie_gsax_backup_shock_alt_totals_spreads.py")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
TEAM_GAMES_PATH = os.path.join(ROOT, "data", "projection_cache", "nhl_situ", "team_games.pkl")
MP_SKATERS_GLOB = os.path.join(HERE, "ext007_work", "cache", "moneypuck_skaters_*.csv")
MP_GOALIES_GLOB = os.path.join(HERE, "ext007_work", "cache", "moneypuck_goalies_*.csv")
TMP_PREDS = os.path.join(HERE, "_fbq638_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq638_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq638_tmp_claim.json")

STUDY = "FBQ-638"
SEED = 6382026
B_BOOT = int(os.environ.get("FBQ638_B", "2000"))
ET = ZoneInfo("America/New_York")
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
BAD_MMDD = {"11-28", "11-29"}
MIN_CELL = 20
LAM_RIDGE = 40.0
POIS_L2 = 30.0
GRID_N = 16
ST_LEAGUE = 7.30

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": ["2024-25"]},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": ["2025-26"]},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
BANDS = [("35_70", 0.35, 0.70), ("80_90", 0.80, 0.90)]
PRIMARY_BAND = "35_70"
TOTAL_LINES = [1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5]
SPREAD_LINES = [1.5, 2.5]
MODELS = ["v638_pmf", "v638_st", "v638_st_goalie", "v638_creative"]
RESID_TAGS = ["v638_st", "v638_st_goalie", "v638_creative"]
ARMS = ["ALL", "YES", "NO", "ST_NET_HIGH", "PEN_HIGH", "REB_HIGH", "EDGE_POS"]
PRIOR_YEAR = {"2023-24": None, "2024-25": 2023, "2025-26": 2024, "2026-27": 2025}

# Feature sets for offset-logit residual models (all features from add_features_638).
FEATURE_SETS = {
    "total": {
        "v638_st": ["f_pmf_edge", "f_st_sum_dev", "f_st_total_xg", "f_pp_opps_total",
                    "f_pens_total", "f_roll_ppg_for_sum", "f_roll_ppg_against_sum",
                    "f_roll_ppg_net_abs"],
        "v638_st_goalie": ["f_pmf_edge", "f_st_sum_dev", "f_st_total_xg", "f_pp_opps_total",
                           "f_pens_total", "f_roll_ppg_for_sum", "f_roll_ppg_against_sum",
                           "f_roll_ppg_net_abs", "f_g_reb_rate_avg", "f_g_hd_reb_allow_avg",
                           "f_g_reb_ctrl_avg", "f_g_hd_xg60_avg", "f_g_reb60_avg",
                           "f_gsax_sum", "f_sv_sum"],
        "v638_creative": ["f_pmf_edge", "f_st_sum_dev", "f_st_total_xg", "f_pp_opps_total",
                          "f_pens_total", "f_roll_ppg_for_sum", "f_roll_ppg_against_sum",
                          "f_roll_ppg_net_abs", "f_g_reb_rate_avg", "f_g_hd_reb_allow_avg",
                          "f_g_reb_ctrl_avg", "f_g_hd_xg60_avg", "f_g_reb60_avg",
                          "f_gsax_sum", "f_sv_sum", "f_cr_st_xg_x_reb", "f_cr_pens_x_reb",
                          "f_cr_pace_x_st_xg", "f_cr_rest_x_pens", "f_cr_b2b_x_pens",
                          "f_cr_goalie_reb_x_close", "f_cr_pp_mismatch",
                          "f_cr_drawn_taken_ratio", "f_cr_hd_xg_x_reb",
                          "f_lam_total_gap"],
    },
    "spread": {
        "v638_st": ["f_pmf_edge", "f_st_net_home", "f_st_net_team", "f_pp_opps_team",
                    "f_disc_team", "f_roll_ppg_net_team", "f_lam_margin_team"],
        "v638_st_goalie": ["f_pmf_edge", "f_st_net_home", "f_st_net_team", "f_pp_opps_team",
                           "f_disc_team", "f_roll_ppg_net_team", "f_lam_margin_team",
                           "f_g_reb_rate_adv", "f_g_hd_reb_allow_adv", "f_g_reb_ctrl_adv",
                           "f_g_hd_xg60_adv", "f_gsax_adv_team", "f_sv_adv_team"],
        "v638_creative": ["f_pmf_edge", "f_st_net_home", "f_st_net_team", "f_pp_opps_team",
                          "f_disc_team", "f_roll_ppg_net_team", "f_lam_margin_team",
                          "f_g_reb_rate_adv", "f_g_hd_reb_allow_adv", "f_g_reb_ctrl_adv",
                          "f_g_hd_xg60_adv", "f_gsax_adv_team", "f_sv_adv_team",
                          "f_cr_st_net_x_reb_adv", "f_cr_pp_x_opp_pens",
                          "f_cr_pp_x_opp_reb", "f_cr_pp_mismatch",
                          "f_cr_rest_x_pens", "f_cr_b2b_x_pens",
                          "f_cr_goalie_reb_x_close", "f_cr_st_xg_x_reb"],
    },
}

# Team-row features for the structural Poisson goal model.
POIS_FEATS = [
    "home", "own_shots_rate", "own_shooting_pct", "own_ppg_for", "own_pace",
    "own_rest", "own_b2b", "own_pp_xgf60", "own_pk_xga60", "own_pens", "own_drawn",
    "own_pp_attack", "own_pp_x_opp_pens", "own_pk_vs_opp_pp",
    "opp_shots_allowed", "opp_save_pct", "opp_ppg_against", "opp_pk_xga60",
    "opp_pp_xgf60", "opp_goalie_sv", "opp_gsax",
    "opp_g_reb_rate", "opp_g_hd_reb_allow", "opp_g_reb_ctrl", "opp_g_hd_xg60",
    "opp_g_reb60", "opp_g_reb_x_own_pp", "goalie_reb_x_close",
    "g_reb_prior_ok", "pp_prior_ok",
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
sim = _load("maker_fill_simulator", SIM_PATH)
safe = m496.safe
fee_taker_ceil = m496.fee_taker_ceil
boot_mean = m496.boot_mean
boot_ratio = m496.boot_ratio
add_formal = m496.add_formal
apply_multiplicity = m496.apply_multiplicity
_json_clean = m496._json_clean
fit_offset_logit = m496.fit_offset_logit
predict_offset_logit = m496.predict_offset_logit
norm_team = m496.norm_team


# ===========================================================================
# Prior-season Moneypuck team special-teams xG and goalie rebound metrics
# ===========================================================================
def load_prior_st_team():
    """Team PP xGF/60 (5on4) and PK xGA/60 (4on5) from prior-season aggregates.

    Rate is computed from player-level OnIce_xGoals / icetime (both scale by the
    number of skaters on ice, so the ratio * 3600 is team xG per 60). Empirical-
    Bayes shrunk toward the file-season league mean with a 60 team-minute prior.
    Returns {(year, team): {...}} and league means.
    """
    rows = []
    OUT = {}
    for p in sorted(glob.glob(MP_SKATERS_GLOB)):
        yr = int(os.path.basename(p).split("_")[-1].split(".")[0])
        d = pd.read_csv(p, usecols=["team", "position", "situation", "games_played", "icetime",
                                    "OnIce_F_xGoals", "OnIce_A_xGoals", "OnIce_F_goals",
                                    "OnIce_A_goals", "OnIce_F_highDangerxGoals",
                                    "OnIce_A_highDangerxGoals", "penalties", "penaltiesDrawn"])
        d["team"] = d["team"].map(norm_team)
        raw = {}
        for team, dt in d.groupby("team"):
            pp = dt[dt["situation"] == "5on4"]
            pk = dt[dt["situation"] == "4on5"]
            al = dt[dt["situation"] == "all"]
            t_pp = max(float(pp["icetime"].sum()) / 300.0, 1.0)   # team PP minutes
            t_pk = max(float(pk["icetime"].sum()) / 300.0, 1.0)   # team PK minutes
            gp = max(float(al["games_played"].max()), 1.0)
            raw[team] = {
                "pp_xgf60": 3600.0 * float(pp["OnIce_F_xGoals"].sum()) / max(float(pp["icetime"].sum()), 1.0),
                "pp_hdxgf60": 3600.0 * float(pp["OnIce_F_highDangerxGoals"].sum()) / max(float(pp["icetime"].sum()), 1.0),
                "pp_goals60": 3600.0 * float(pp["OnIce_F_goals"].sum()) / max(float(pp["icetime"].sum()), 1.0),
                "pk_xga60": 3600.0 * float(pk["OnIce_A_xGoals"].sum()) / max(float(pk["icetime"].sum()), 1.0),
                "pk_hdxga60": 3600.0 * float(pk["OnIce_A_highDangerxGoals"].sum()) / max(float(pk["icetime"].sum()), 1.0),
                "pk_goals60": 3600.0 * float(pk["OnIce_A_goals"].sum()) / max(float(pk["icetime"].sum()), 1.0),
                "pens_pg": float(al["penalties"].sum()) / gp,
                "drawn_pg": float(al["penaltiesDrawn"].sum()) / gp,
                "pp_min": t_pp, "pk_min": t_pk, "gp": gp,
            }
        keys = ["pp_xgf60", "pp_hdxgf60", "pp_goals60", "pk_xga60", "pk_hdxga60",
                "pk_goals60", "pens_pg", "drawn_pg"]
        means = {k: float(np.mean([v[k] for v in raw.values()])) for k in keys}
        for team, v in raw.items():
            wpp = v["pp_min"] / (v["pp_min"] + 60.0)
            wpk = v["pk_min"] / (v["pk_min"] + 60.0)
            wg = v["gp"] / (v["gp"] + 10.0)
            OUT[(yr, team)] = {
                "pp_xgf60": means["pp_xgf60"] + (v["pp_xgf60"] - means["pp_xgf60"]) * wpp,
                "pp_hdxgf60": means["pp_hdxgf60"] + (v["pp_hdxgf60"] - means["pp_hdxgf60"]) * wpp,
                "pp_goals60": means["pp_goals60"] + (v["pp_goals60"] - means["pp_goals60"]) * wpp,
                "pk_xga60": means["pk_xga60"] + (v["pk_xga60"] - means["pk_xga60"]) * wpk,
                "pk_hdxga60": means["pk_hdxga60"] + (v["pk_hdxga60"] - means["pk_hdxga60"]) * wpk,
                "pk_goals60": means["pk_goals60"] + (v["pk_goals60"] - means["pk_goals60"]) * wpk,
                "pens_pg": means["pens_pg"] + (v["pens_pg"] - means["pens_pg"]) * wg,
                "drawn_pg": means["drawn_pg"] + (v["drawn_pg"] - means["drawn_pg"]) * wg,
            }
        rows.append((yr, means))
    mean_by_year = {int(y): m for y, m in rows}
    keys = list(rows[0][1].keys())
    global_mean = {k: float(np.mean([m[k] for _, m in rows])) for k in keys}
    log(f"prior ST team: seasons={sorted(mean_by_year)} team-years={len(OUT)} "
        f"pp_xgf60_mean={global_mean['pp_xgf60']:.2f} pk_xga60_mean={global_mean['pk_xga60']:.2f}")
    return OUT, mean_by_year, global_mean


def load_prior_goalie_reb():
    """Goalie high-danger rebound-allowance proxies from prior-season aggregates.

    Moneypuck goalie season cache (situation='all') lacks shot coordinates, so:
      reb_rate        = rebounds / unblocked_shot_attempts
      hd_share        = highDangerShots / unblocked_shot_attempts
      hd_reb_allow    = reb_rate * hd_share  (rebounds per high-danger shot faced proxy)
      reb_ctrl        = (xRebounds - rebounds) / unblocked_shot_attempts (positive = fewer
                        rebounds than expected = better rebound control)
      hd_xg60         = 3600 * highDangerxGoals / icetime
      reb60           = 3600 * rebounds / icetime
    All rates empir. Bayes shrunk toward file-season league mean with 300 unblocked
    shots prior for rates and 20,000 sec prior for per-60 rates.
    """
    out = {}
    means_rows = []
    for p in sorted(glob.glob(MP_GOALIES_GLOB)):
        yr = int(os.path.basename(p).split("_")[-1].split(".")[0])
        d = pd.read_csv(p, usecols=["playerId", "team", "situation", "icetime",
                                    "unblocked_shot_attempts", "rebounds", "xRebounds",
                                    "highDangerShots", "highDangerxGoals"])
        d = d[d["situation"] == "all"].copy()
        d["playerId"] = d["playerId"].astype(str)
        n = pd.to_numeric(d["unblocked_shot_attempts"], errors="coerce").fillna(0.0).to_numpy(float)
        it = pd.to_numeric(d["icetime"], errors="coerce").fillna(0.0).to_numpy(float)
        reb = pd.to_numeric(d["rebounds"], errors="coerce").fillna(0.0).to_numpy(float)
        xreb = pd.to_numeric(d["xRebounds"], errors="coerce").fillna(0.0).to_numpy(float)
        hds = pd.to_numeric(d["highDangerShots"], errors="coerce").fillna(0.0).to_numpy(float)
        hdxg = pd.to_numeric(d["highDangerxGoals"], errors="coerce").fillna(0.0).to_numpy(float)
        ns = np.clip(n, 1.0, None)
        raw = {
            "reb_rate": reb / ns,
            "hd_share": hds / ns,
            "hd_reb_allow": (reb / ns) * (hds / ns),
            "reb_ctrl": (xreb - reb) / ns,
            "hd_xg60": 3600.0 * hdxg / np.clip(it, 1.0, None),
            "reb60": 3600.0 * reb / np.clip(it, 1.0, None),
        }
        means = {}
        for k, v in raw.items():
            if k in ("hd_xg60", "reb60"):
                # icetime-weighted mean
                wt = np.clip(it, 0, None)
            else:
                wt = np.clip(n, 0, None)
            totw = wt.sum()
            means[k] = float(np.sum(wt * v) / totw) if totw > 0 else float(np.mean(v))
        for i, pid in enumerate(d["playerId"].to_numpy()):
            if n[i] < 200:
                continue
            w_rate = n[i] / (n[i] + 300.0)
            w_time = it[i] / (it[i] + 20000.0)
            out[(yr, pid)] = {
                "reb_rate": means["reb_rate"] + (raw["reb_rate"][i] - means["reb_rate"]) * w_rate,
                "hd_share": means["hd_share"] + (raw["hd_share"][i] - means["hd_share"]) * w_rate,
                "hd_reb_allow": means["hd_reb_allow"] + (raw["hd_reb_allow"][i] - means["hd_reb_allow"]) * w_rate,
                "reb_ctrl": means["reb_ctrl"] + (raw["reb_ctrl"][i] - means["reb_ctrl"]) * w_rate,
                "hd_xg60": means["hd_xg60"] + (raw["hd_xg60"][i] - means["hd_xg60"]) * w_time,
                "reb60": means["reb60"] + (raw["reb60"][i] - means["reb60"]) * w_time,
                "unblocked": float(n[i]),
            }
        means_rows.append((yr, means))
    mean_by_year = {int(y): m for y, m in means_rows}
    keys = list(means_rows[0][1].keys())
    global_mean = {k: float(np.mean([m[k] for _, m in means_rows])) for k in keys}
    log(f"prior goalie rebound: seasons={sorted(mean_by_year)} goalies={len(out)} "
        f"reb_rate={global_mean['reb_rate']:.4f} hd_share={global_mean['hd_share']:.4f} "
        f"hd_reb_allow={global_mean['hd_reb_allow']:.5f} reb_ctrl={global_mean['reb_ctrl']:.4f}")
    return out, mean_by_year, global_mean


# ===========================================================================
# Causal rolling drawn-penalties rate (strictly prior team games)
# ===========================================================================
def rolling_drawn(team_df, window=10):
    x = team_df.copy()
    x["date_dt"] = pd.to_datetime(x["date"], errors="coerce")
    x["gid"] = x["gid"].astype(str)
    x["team"] = x["team"].map(norm_team)
    x = x.sort_values(["season", "team", "date_dt", "gid"]).reset_index(drop=True)
    vals = pd.to_numeric(x["drawn"], errors="coerce").to_numpy(float)
    out = np.full(len(x), np.nan)
    for _, idx in x.groupby(["season", "team"], sort=False).indices.items():
        idx = np.asarray(idx)
        for pos, ii in enumerate(idx):
            sl = idx[max(0, pos - window):pos]
            if len(sl):
                out[ii] = float(np.nanmean(vals[sl])) if np.isfinite(vals[sl]).any() else np.nan
    res = pd.DataFrame({"gid": x["gid"], "team": x["team"], "drawn_rate": out})
    return res.drop_duplicates(["gid", "team"])


def build_st_prior_and_goalie_features(df, st_map, st_gmean, gr_map, gr_gmean):
    """Attach prior-season team ST + goalie rebound features to a game/panel frame."""
    f = df.copy()
    f["team_h"] = f["team_h"].map(norm_team)
    f["team_a"] = f["team_a"].map(norm_team)
    if "season" not in f.columns:
        f["season"] = "2026-27"
    f["season"] = f["season"].astype(str)
    py = f["season"].map(PRIOR_YEAR)
    st_cols = ["pp_xgf60", "pk_xga60", "pp_hdxgf60", "pk_hdxga60",
               "pp_goals60", "pk_goals60", "pens_prior_pg", "drawn_prior_pg"]
    src = {"pp_xgf60": "pp_xgf60", "pk_xga60": "pk_xga60", "pp_hdxgf60": "pp_hdxgf60",
           "pk_hdxga60": "pk_hdxga60", "pp_goals60": "pp_goals60", "pk_goals60": "pk_goals60",
           "pens_prior_pg": "pens_pg", "drawn_prior_pg": "drawn_pg"}
    for c in st_cols:
        sk = src[c]
        for sfx in ("_h", "_a"):
            vals = []
            for yr, tm in zip(py, f["team" + sfx]):
                if yr is None or pd.isna(yr):
                    vals.append(np.nan)
                else:
                    v = st_map.get((int(yr), tm))
                    vals.append(v.get(sk, np.nan) if v else np.nan)
            arr = pd.to_numeric(pd.Series(vals, index=f.index), errors="coerce").to_numpy(float)
            arr = np.where(np.isfinite(arr), arr, st_gmean.get(sk, ST_LEAGUE))
            f[c + sfx] = arr
    for sfx in ("_h", "_a"):
        ok = np.zeros(len(f), dtype=float)
        for i, (yr, tm) in enumerate(zip(py, f["team" + sfx])):
            if yr is not None and not pd.isna(yr) and (int(yr), tm) in st_map:
                ok[i] = 1.0
        f["pp_prior_ok" + sfx] = ok
    f["pp_prior_ok"] = np.maximum(f["pp_prior_ok_h"], f["pp_prior_ok_a"])
    gcol_src = {"g_reb_rate": "reb_rate", "g_hd_share": "hd_share",
                "g_hd_reb_allow": "hd_reb_allow", "g_reb_ctrl": "reb_ctrl",
                "g_hd_xg60": "hd_xg60", "g_reb60": "reb60"}
    for c, sk in gcol_src.items():
        for sfx in ("_h", "_a"):
            ids = f.get("starter" + sfx, pd.Series(["nan"] * len(f), index=f.index)).astype(str).to_numpy()
            vals = []
            for yr, pid in zip(py, ids):
                if yr is None or pd.isna(yr) or pid in ("nan", "None"):
                    vals.append(np.nan)
                else:
                    v = gr_map.get((int(yr), pid))
                    vals.append(v.get(sk, np.nan) if v else np.nan)
            arr = pd.to_numeric(pd.Series(vals, index=f.index), errors="coerce").to_numpy(float)
            arr = np.where(np.isfinite(arr), arr, gr_gmean.get(sk, np.nan))
            f[c + sfx] = arr
    for sfx in ("_h", "_a"):
        ids = f.get("starter" + sfx, pd.Series(["nan"] * len(f), index=f.index)).astype(str).to_numpy()
        ok = np.array([1.0 if (yr is not None and not pd.isna(yr)
                               and (int(yr), pid) in gr_map) else 0.0
                       for yr, pid in zip(py, ids)], float)
        f["g_reb_prior_ok" + sfx] = ok
    f["g_reb_prior_ok"] = np.maximum(f["g_reb_prior_ok_h"], f["g_reb_prior_ok_a"])
    return f


# ===========================================================================
# Build all data (reuse FBQ-496 read-only builders + new ST/goalie features)
# ===========================================================================
def build_all_data():
    log("building causal goalie flags + moneypuck prior GSAx ...")
    flags = m496.build_goalie_flags()
    mp_map, prior = m496.load_gsax_prior()
    log("building historical NHL games panel (2023-24..2025-26) ...")
    hist = m496.build_hist_games(flags, mp_map, prior)
    hist["gid"] = hist["gid"].astype(str)
    hist["date"] = hist["date"].astype(str).str[:10]
    hist["season"] = hist["season"].astype(str)

    log("parsing 2026-27 box scores + F3 Kalshi quote panel ...")
    gm_raw, tg_box = m496.parse_nhl_box()
    qdf, global_cov, _ = m496.build_f3_quote_panel()
    f3, conf, feat_cov = m496.build_f3_panel(qdf, gm_raw, flags, mp_map, prior)
    f3["gid"] = f3["gid"].astype(str)
    f3["date"] = f3["date"].astype(str)
    f3["season"] = "2026-27"

    # drawn-penalty rolling for hist (team_games.opp_pens) and F3 (box tb pens)
    log("building causal rolling drawn-penalty rates ...")
    tg = pd.read_pickle(TEAM_GAMES_PATH)
    tg = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    tg["season"] = tg["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    tg["gid"] = tg["gid"].astype(str)
    tg["date"] = tg["date"].astype(str).str[:10]
    tg["team"] = tg["team"].map(norm_team)
    tg["drawn"] = pd.to_numeric(tg.get("opp_pens", 0.0), errors="coerce").fillna(0.0)
    dr_hist = rolling_drawn(tg)
    for sfx, tc in (("_h", "team_h"), ("_a", "team_a")):
        mp = dr_hist.rename(columns={"team": tc, "drawn_rate": "drawn_rate" + sfx})
        hist = hist.merge(mp, on=["gid", tc], how="left")

    # F3 box: derive drawn = opponent pens per game then rolling
    tb = tg_box.copy()
    tb["gid"] = tb["gid"].astype(str)
    tb["team"] = tb["team"].map(norm_team)
    tb["opp"] = tb["opp"].map(norm_team)
    if "season" not in tb.columns:
        tb["season"] = "2026-27"
    tb["season"] = tb["season"].astype(str)
    tb["date"] = tb["date"].astype(str).str[:10]
    pens_map = {(str(g), str(t)): float(p) for g, t, p in
                zip(tb["gid"], tb["team"], pd.to_numeric(tb.get("pens", 0.0), errors="coerce").fillna(0.0))}
    tb["drawn"] = [pens_map.get((str(g), str(o)), np.nan)
                   for g, o in zip(tb["gid"], tb["opp"])]
    dr_f3 = rolling_drawn(tb)
    for sfx, tc in (("_h", "team_h"), ("_a", "team_a")):
        mp = dr_f3.rename(columns={"team": tc, "drawn_rate": "drawn_rate" + sfx})
        f3 = f3.merge(mp, on=["gid", tc], how="left")

    # prior-season team ST xG + goalie rebound-control features
    log("loading prior-season Moneypuck team ST xG + goalie rebound metrics ...")
    st_map, st_my, st_gmean = load_prior_st_team()
    gr_map, gr_my, gr_gmean = load_prior_goalie_reb()
    hist = build_st_prior_and_goalie_features(hist, st_map, st_gmean, gr_map, gr_gmean)
    f3 = build_st_prior_and_goalie_features(f3, st_map, st_gmean, gr_map, gr_gmean)

    # fill missing rolling drawn with prior drawn rate / league mean
    for df in (hist, f3):
        for sfx in ("_h", "_a"):
            col = "drawn_rate" + sfx
            fill = pd.to_numeric(df.get("drawn_prior_pg" + sfx, 4.0), errors="coerce")
            df[col] = pd.to_numeric(df.get(col), errors="coerce")
            df[col] = df[col].fillna(fill).fillna(4.0)
            df["pens_rate" + sfx] = pd.to_numeric(df.get("pens_rate" + sfx), errors="coerce")
            df["pens_rate" + sfx] = df["pens_rate" + sfx].fillna(
                pd.to_numeric(df.get("pens_prior_pg" + sfx, 4.0), errors="coerce")).fillna(4.0)

    # F3 game-level frame (unique games) for structural model + outcome checks
    f3g = f3.drop_duplicates("gid").copy().reset_index(drop=True)
    log(f"hist={len(hist):,} games seasons={hist['season'].value_counts().to_dict()} "
        f"f3_panel={len(f3):,} f3_games={len(f3g)} dates={f3['date'].nunique()} "
        f"coverage_gate={global_cov.get('full_f3_coverage_gate')}")
    return {"hist": hist, "f3": f3, "f3g": f3g, "flags": flags, "global_cov": global_cov,
            "conf": conf, "feat_cov": feat_cov,
            "st_map": st_map, "st_gmean": st_gmean, "gr_map": gr_map, "gr_gmean": gr_gmean}


# ===========================================================================
# Ticker-level feature engineering
# ===========================================================================
def _num(df, c, default=np.nan):
    if c in df.columns:
        return pd.to_numeric(df[c], errors="coerce").to_numpy(float)
    return np.full(len(df), default, dtype=float)


def add_features_638(df):
    f = df.copy().reset_index(drop=True)
    n = len(f)
    fair = np.clip(_num(f, "fair_b1_yes", 0.5), 0.005, 0.995)
    is_total = (f["market"] == "total").to_numpy()
    home_side = pd.to_numeric(f.get("side_is_home", np.nan), errors="coerce").fillna(1.0).to_numpy(float) >= 0.5

    # team-aligned selectors
    def sel(xh, xa):
        xh = np.asarray(xh, float)
        xa = np.asarray(xa, float)
        return np.where(is_total, 0.5 * (xh + xa), np.where(home_side, xh, xa))

    def sel_o(xh, xa):
        xh = np.asarray(xh, float)
        xa = np.asarray(xa, float)
        return np.where(is_total, 0.5 * (xh + xa), np.where(home_side, xa, xh))

    def pair(base):
        return _num(f, base + "_h"), _num(f, base + "_a")

    ppx_h, ppx_a = pair("pp_xgf60")
    pkx_h, pkx_a = pair("pk_xga60")
    pp_hd_h, pp_hd_a = pair("pp_hdxgf60")
    pk_hd_h, pk_hd_a = pair("pk_hdxga60")
    ppg_h, ppg_a = pair("ppg_for")
    ppga_h, ppga_a = pair("ppg_against")
    pens_h, pens_a = pair("pens_rate")
    drawn_h, drawn_a = pair("drawn_rate")
    rest_h, rest_a = pair("rest_days")
    b2b_h, b2b_a = pair("b2b")
    pace_h, pace_a = pair("pace_mean")
    shots_h, shots_a = pair("shots_rate")
    sa_h, sa_a = pair("shots_allowed")
    shp_h, shp_a = pair("shooting_pct")
    sav_h, sav_a = pair("save_pct")
    close_h, close_a = pair("close_rate")
    gsv_h, gsv_a = pair("g_sv_reg")
    gsax_h, gsax_a = pair("gsax60")
    greb_h, greb_a = pair("g_reb_rate")
    ghds_h, ghds_a = pair("g_hd_share")
    ghdreb_h, ghdreb_a = pair("g_hd_reb_allow")
    grebct_h, grebct_a = pair("g_reb_ctrl")
    ghdxg_h, ghdxg_a = pair("g_hd_xg60")
    greb60_h, greb60_a = pair("g_reb60")
    ok_h, ok_a = pair("g_reb_prior_ok")

    # Special teams: expected PP attack = 0.5*(own PP xGF60 + opp PK xGA60)
    pp_att_h = 0.5 * (ppx_h + pkx_a) - ST_LEAGUE
    pp_att_a = 0.5 * (ppx_a + pkx_h) - ST_LEAGUE
    pp_def_h = 0.5 * (ppx_a + pkx_h) - ST_LEAGUE
    pp_def_a = 0.5 * (ppx_h + pkx_a) - ST_LEAGUE
    f["f_st_sum_dev"] = 0.5 * ((ppx_h + pkx_a) + (ppx_a + pkx_h)) - 2.0 * ST_LEAGUE
    f["f_st_net_home"] = 0.5 * ((ppx_h + pkx_a) - (ppx_a + pkx_h))
    st_net_t = sel(pp_att_h, pp_att_a) - sel_o(pp_att_h, pp_att_a)
    f["f_st_net_team"] = np.where(is_total, 0.0, st_net_t)

    # expected PP opportunities from causal rolling penalties
    pp_opps_home = 0.5 * (drawn_h + pens_a)
    pp_opps_away = 0.5 * (drawn_a + pens_h)
    pp_opps_total = pp_opps_home + pp_opps_away
    pp_opps_team = np.where(is_total, 0.0, np.where(home_side,
                                                     pp_opps_home - pp_opps_away,
                                                     pp_opps_away - pp_opps_home))
    f["f_pp_opps_total"] = pp_opps_total
    f["f_pp_opps_team"] = pp_opps_team
    f["f_pens_total"] = pens_h + pens_a
    disc_h = drawn_h - pens_h
    disc_a = drawn_a - pens_a
    f["f_disc_team"] = np.where(is_total, 0.0,
                                np.where(home_side, disc_h - disc_a, disc_a - disc_h))
    # expected special teams xG contribution (2-min PP per opportunity)
    st_xg = (0.5 * (ppx_h + pkx_a) * pp_opps_home
             + 0.5 * (ppx_a + pkx_h) * pp_opps_away) * (2.0 / 60.0)
    f["f_st_total_xg"] = st_xg
    # rolling goals-based special teams (available all seasons)
    f["f_roll_ppg_for_sum"] = ppg_h + ppg_a
    f["f_roll_ppg_against_sum"] = ppga_h + ppga_a
    f["f_roll_ppg_net_abs"] = np.abs((ppg_h - ppga_h) + (ppg_a - ppga_a))
    f["f_roll_ppg_net_team"] = np.where(is_total, 0.0,
                                        np.where(home_side,
                                                 (ppg_h - ppga_h) - (ppg_a - ppga_a),
                                                 (ppg_a - ppga_a) - (ppg_h - ppga_h)))

    # Goalie rebound control + goalie flags
    f["f_g_reb_rate_avg"] = 0.5 * (greb_h + greb_a)
    f["f_g_reb_rate_adv"] = np.where(is_total, 0.0,
                                     np.where(home_side, greb_a - greb_h, greb_h - greb_a))
    f["f_g_hd_share_avg"] = 0.5 * (ghds_h + ghds_a)
    f["f_g_hd_reb_allow_avg"] = 0.5 * (ghdreb_h + ghdreb_a)
    f["f_g_hd_reb_allow_adv"] = np.where(is_total, 0.0,
                                         np.where(home_side, ghdreb_a - ghdreb_h, ghdreb_h - ghdreb_a))
    f["f_g_reb_ctrl_avg"] = 0.5 * (grebct_h + grebct_a)
    f["f_g_reb_ctrl_adv"] = np.where(is_total, 0.0,
                                     np.where(home_side, grebct_h - grebct_a, grebct_a - grebct_h))
    f["f_g_hd_xg60_avg"] = 0.5 * (ghdxg_h + ghdxg_a)
    f["f_g_hd_xg60_adv"] = np.where(is_total, 0.0,
                                    np.where(home_side, ghdxg_a - ghdxg_h, ghdxg_h - ghdxg_a))
    f["f_g_reb60_avg"] = 0.5 * (greb60_h + greb60_a)
    f["f_gsax_sum"] = gsax_h + gsax_a
    gsaa_h, gsaa_a = pair("gsaa60")
    f["f_gsax_adv_team"] = np.where(is_total, 0.0,
                                    np.where(home_side, gsaa_h - gsaa_a, gsaa_a - gsaa_h))
    f["f_sv_sum"] = gsv_h + gsv_a
    f["f_sv_adv_team"] = np.where(is_total, 0.0,
                                  np.where(home_side, gsv_h - gsv_a, gsv_a - gsv_h))
    f["f_g_reb_prior_ok"] = 0.5 * (ok_h + ok_a)

    # Structural PMF edge + lam features (if present)
    if "p_pmf_yes" in f.columns:
        pmf = np.clip(_num(f, "p_pmf_yes", 0.5), 0.005, 0.995)
    else:
        pmf = fair
    f["f_pmf_edge"] = sp_logit(pmf) - sp_logit(fair)
    lam_h = _num(f, "lam_h", 2.8)
    lam_a = _num(f, "lam_a", 2.8)
    if "close_tot" in f.columns:
        line_tot = _num(f, "close_tot", 6.5)
    elif "main_line" in f.columns:
        line_tot = _num(f, "main_line", 6.5)
    else:
        line_tot = np.full(n, 6.5)
    line_tot = np.where(np.isfinite(line_tot), line_tot, 6.5)
    f["f_lam_total_gap"] = (lam_h + lam_a) - line_tot
    team_lam = np.where(is_total, 0.5 * (lam_h + lam_a),
                        np.where(home_side, lam_h, lam_a))
    opp_lam = np.where(is_total, 0.5 * (lam_h + lam_a),
                       np.where(home_side, lam_a, lam_h))
    f["f_lam_margin_team"] = np.where(is_total, 0.0, team_lam - opp_lam)

    # t2735u creative candidate interactions
    pace = 0.5 * (pace_h + pace_a)
    rest_diff = rest_h - rest_a
    b2b_any = np.maximum(b2b_h, b2b_a)
    close_avg = 0.5 * (close_h + close_a)
    greb_avg = f["f_g_hd_reb_allow_avg"].to_numpy(float)
    f["f_cr_st_xg_x_reb"] = f["f_st_total_xg"] * greb_avg
    f["f_cr_pens_x_reb"] = pp_opps_total * greb_avg
    f["f_cr_pp_x_opp_pens"] = np.where(
        is_total, 0.5 * (pp_att_h + pp_att_a) * 0.5 * pp_opps_total,
        np.where(home_side, pp_att_h * pp_opps_home, pp_att_a * pp_opps_away))
    opp_reb_for_team = np.where(is_total, 0.5 * (ghdreb_h + ghdreb_a),
                                np.where(home_side, ghdreb_a, ghdreb_h))
    own_reb_for_team = np.where(is_total, 0.5 * (ghdreb_h + ghdreb_a),
                                np.where(home_side, ghdreb_h, ghdreb_a))
    own_pp_att_team = np.where(is_total, 0.5 * (pp_att_h + pp_att_a),
                               np.where(home_side, pp_att_h, pp_att_a))
    f["f_cr_pp_x_opp_reb"] = own_pp_att_team * opp_reb_for_team
    f["f_cr_st_net_x_reb_adv"] = f["f_st_net_team"] * f["f_g_hd_reb_allow_adv"]
    f["f_cr_pace_x_st_xg"] = pace * f["f_st_total_xg"]
    f["f_cr_rest_x_pens"] = rest_diff * pp_opps_total
    f["f_cr_b2b_x_pens"] = b2b_any * pp_opps_total
    f["f_cr_goalie_reb_x_close"] = greb_avg * close_avg
    f["f_cr_pp_mismatch"] = np.abs(ppx_h - pkx_a) + np.abs(ppx_a - pkx_h)
    f["f_cr_drawn_taken_ratio"] = (drawn_h + drawn_a + 0.1) / (pens_h + pens_a + 0.1)
    f["f_cr_hd_xg_x_reb"] = 0.5 * (ghdxg_h + ghdxg_a) * greb_avg

    # arm masks (pre-registered)
    f["arm_ST_NET_HIGH"] = np.abs(f["f_st_net_home"]).to_numpy(float) >= 0.75
    f["arm_PEN_HIGH"] = pp_opps_total >= 7.0
    f["arm_REB_HIGH"] = greb_avg >= 0.0036
    f["logit_b1"] = sp_logit(fair)
    f["offset_logit"] = f["logit_b1"]
    return f


# ===========================================================================
# Structural Poisson goal model (special teams xG + goalie rebound control)
# ===========================================================================
def build_team_rows(games):
    """Expand game-level frame to two team rows (home/away) for Poisson fit."""
    g = games.copy()
    if "gf_h_fin" in g.columns and "ga_h_fin" in g.columns:
        gf_h = pd.to_numeric(g["gf_h_fin"], errors="coerce").to_numpy(float)
        gf_a = pd.to_numeric(g["ga_h_fin"], errors="coerce").to_numpy(float)
    elif "home_score_map" in g.columns and "away_score_map" in g.columns:
        gf_h = pd.to_numeric(g["home_score_map"], errors="coerce").to_numpy(float)
        gf_a = pd.to_numeric(g["away_score_map"], errors="coerce").to_numpy(float)
    else:
        tot = pd.to_numeric(g["total"], errors="coerce").to_numpy(float)
        mar = pd.to_numeric(g["margin"], errors="coerce").to_numpy(float)
        gf_h = (tot + mar) / 2.0
        gf_a = (tot - mar) / 2.0

    def num(base, sfx, default=np.nan):
        c = base + sfx
        if c in g.columns:
            a = pd.to_numeric(g[c], errors="coerce").to_numpy(float)
            return np.where(np.isfinite(a), a, default)
        return np.full(len(g), default, dtype=float)

    def build_side(sfx, osfx, home_val, gfv):
        d = {}
        d["gid"] = g["gid"].astype(str).to_numpy()
        d["home"] = np.full(len(g), float(home_val))
        d["gf"] = gfv
        d["own_shots_rate"] = num("shots_rate", sfx, 60.0)
        d["own_shooting_pct"] = num("shooting_pct", sfx, 0.10)
        d["own_ppg_for"] = num("ppg_for", sfx, 0.6)
        d["own_pace"] = num("pace_mean", sfx, 60.0)
        d["own_rest"] = num("rest_days", sfx, 3.0)
        d["own_b2b"] = num("b2b", sfx, 0.0)
        d["own_pp_xgf60"] = num("pp_xgf60", sfx, ST_LEAGUE)
        d["own_pk_xga60"] = num("pk_xga60", sfx, ST_LEAGUE)
        d["own_pens"] = num("pens_rate", sfx, 4.0)
        d["own_drawn"] = num("drawn_rate", sfx, 4.0)
        d["opp_shots_allowed"] = num("shots_allowed", osfx, 60.0)
        d["opp_save_pct"] = num("save_pct", osfx, 0.90)
        d["opp_ppg_against"] = num("ppg_against", osfx, 0.6)
        d["opp_pk_xga60"] = num("pk_xga60", osfx, ST_LEAGUE)
        d["opp_pp_xgf60"] = num("pp_xgf60", osfx, ST_LEAGUE)
        d["opp_goalie_sv"] = num("g_sv_reg", osfx, 0.90)
        d["opp_gsax"] = num("gsax60", osfx, 0.0)
        d["opp_g_reb_rate"] = num("g_reb_rate", osfx, 0.0555)
        d["opp_g_hd_reb_allow"] = num("g_hd_reb_allow", osfx, 0.0030)
        d["opp_g_reb_ctrl"] = num("g_reb_ctrl", osfx, -0.018)
        d["opp_g_hd_xg60"] = num("g_hd_xg60", osfx, 0.94)
        d["opp_g_reb60"] = num("g_reb60", osfx, 3.2)
        d["g_reb_prior_ok"] = num("g_reb_prior_ok", sfx, 0.0)
        d["pp_prior_ok"] = num("pp_prior_ok", sfx, 0.0)
        d["own_pp_attack"] = 0.5 * (d["own_pp_xgf60"] + d["opp_pk_xga60"]) - ST_LEAGUE
        d["own_pp_x_opp_pens"] = d["own_pp_attack"] * 0.5 * (d["own_drawn"] + num("pens_rate", osfx, 4.0))
        d["own_pk_vs_opp_pp"] = 0.5 * (d["opp_pp_xgf60"] + d["own_pk_xga60"]) - ST_LEAGUE
        d["opp_g_reb_x_own_pp"] = d["opp_g_hd_reb_allow"] * d["own_pp_attack"]
        d["goalie_reb_x_close"] = d["opp_g_hd_reb_allow"] * num("close_rate", osfx, 0.30)
        return pd.DataFrame(d)

    rh = build_side("_h", "_a", 1, gf_h)
    ra = build_side("_a", "_h", 0, gf_a)
    out = pd.concat([rh, ra], ignore_index=True)
    return out


def fit_poisson_ridge(team_df, feats, l2=POIS_L2, maxit=60):
    X = team_df[feats].to_numpy(float)
    y = pd.to_numeric(team_df["gf"], errors="coerce").to_numpy(float)
    ok = np.isfinite(y)
    X, y = X[ok], y[ok]
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    mu[~np.isfinite(mu)] = 0.0
    sd[~np.isfinite(sd) | (sd < 1e-9)] = 1.0
    Z = np.nan_to_num((X - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    A = np.column_stack([np.ones(len(Z)), Z])
    w = np.zeros(A.shape[1])
    w[0] = math.log(max(float(np.mean(y)), 0.1))
    reg = np.eye(A.shape[1]) * l2
    reg[0, 0] = 0.0
    for _ in range(maxit):
        eta = np.clip(A @ w, -4.0, 3.0)
        lam = np.exp(eta)
        grad = A.T @ (lam - y) + reg @ w
        W = lam
        H = (A.T * W) @ A + reg + 1e-6 * np.eye(A.shape[1])
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        w = w - step
        if np.max(np.abs(step)) < 1e-7:
            break
    return {"mu": mu, "sd": sd, "w": w, "feats": feats,
            "train_mean_gf": float(np.mean(y)), "n_train": int(len(y))}


def pred_poisson_lam(model, team_df):
    X = team_df[model["feats"]].to_numpy(float)
    Z = np.nan_to_num((X - model["mu"]) / model["sd"], nan=0.0, posinf=0.0, neginf=0.0)
    eta = np.clip(model["w"][0] + Z @ model["w"][1:], -4.0, 3.0)
    return np.exp(eta)


def predict_game_lam(model, games):
    tr = build_team_rows(games)
    tr["gid"] = tr["gid"].astype(str)
    lam = pred_poisson_lam(model, tr)
    tr["lam"] = lam
    h = tr[tr["home"] == 1.0][["gid", "lam"]].rename(columns={"lam": "lam_h"})
    a = tr[tr["home"] == 0.0][["gid", "lam"]].rename(columns={"lam": "lam_a"})
    out = h.merge(a, on="gid", how="outer")
    return out


def pmf_probs_poisson(games, lam_df, lines_total, lines_spread, G=GRID_N):
    gm = games.drop(columns=[c for c in ("lam_h", "lam_a") if c in games.columns]).copy()
    gm["gid"] = gm["gid"].astype(str)
    lam = lam_df.copy()
    lam["gid"] = lam["gid"].astype(str)
    gm = gm.merge(lam, on="gid", how="left")
    lamh = np.clip(pd.to_numeric(gm["lam_h"], errors="coerce").fillna(2.8).to_numpy(float), 0.2, 7.0)
    lama = np.clip(pd.to_numeric(gm["lam_a"], errors="coerce").fillna(2.8).to_numpy(float), 0.2, 7.0)
    from scipy.stats import poisson
    grid = np.arange(G)
    PH = poisson.pmf(grid[None, :], lamh[:, None])
    PA = poisson.pmf(grid[None, :], lama[:, None])
    ii, jj = np.meshgrid(grid, grid, indexing="ij")
    out = {}
    for L in lines_total:
        m = (ii + jj > L).astype(float)
        out[("total", float(L))] = np.sum(PH * (PA @ m.T), axis=1)
    for L in lines_spread:
        mh = (ii - jj > L).astype(float)
        ma = (jj - ii > L).astype(float)
        out[("spread_home", float(L))] = np.sum(PH * (PA @ mh.T), axis=1)
        out[("spread_away", float(L))] = np.sum(PH * (PA @ ma.T), axis=1)
    return out, gm[["gid", "lam_h", "lam_a"]].copy()


# ===========================================================================
# Historical tickers + PMF + B1
# ===========================================================================
def build_hist_tickers(games, b1_pred, prob, lam_map):
    g = games.reset_index(drop=True).copy()
    g["gid"] = g["gid"].astype(str)
    lm = lam_map.set_index("gid")
    g["lam_h"] = g["gid"].map(lm["lam_h"]).to_numpy(float)
    g["lam_a"] = g["gid"].map(lm["lam_a"]).to_numpy(float)
    gf_h = pd.to_numeric(g["gf_h_fin"], errors="coerce").to_numpy(float)
    gf_a = pd.to_numeric(g["ga_h_fin"], errors="coerce").to_numpy(float)
    tot = gf_h + gf_a
    mar = gf_h - gf_a
    rows = []
    base_cols = [c for c in g.columns if c not in ("date_dt",)]
    for L in TOTAL_LINES:
        z = g[base_cols].copy()
        z["market"] = "total"
        z["ticker"] = z["gid"] + "|TOTAL|" + str(L)
        z["line"] = L
        z["ticker_team"] = ""
        z["side_is_home"] = np.nan
        z["y_yes"] = (tot > L).astype(float)
        z["fair_b1_yes"] = np.clip(b1_pred[("total", L)], 0.005, 0.995)
        z["p_pmf_yes"] = np.clip(prob[("total", L)], 0.005, 0.995)
        rows.append(z)
    for L in SPREAD_LINES:
        for side, tag in [("home", "spread_home"), ("away", "spread_away")]:
            z = g[base_cols].copy()
            z["market"] = "spread"
            z["line"] = L
            z["ticker_team"] = np.where(side == "home", z["team_h"], z["team_a"])
            z["side_is_home"] = 1.0 if side == "home" else 0.0
            z["ticker"] = z["gid"] + "|SPREAD|" + side + "|" + str(L)
            z["y_yes"] = (mar > L).astype(float) if side == "home" else (-mar > L).astype(float)
            z["fair_b1_yes"] = np.clip(b1_pred[(tag, L)], 0.005, 0.995)
            z["p_pmf_yes"] = np.clip(prob[(tag, L)], 0.005, 0.995)
            rows.append(z)
    out = pd.concat(rows, ignore_index=True)
    out["gid"] = out["gid"].astype(str)
    out["date"] = out["date"].astype(str)
    out["season"] = out["season"].astype(str)
    out["main_line"] = pd.to_numeric(out.get("close_tot", 6.5), errors="coerce").fillna(6.5)
    return add_features_638(out)


def build_f3_tickers(f3_panel, prob, lam_map):
    out = f3_panel.copy()
    out["gid"] = out["gid"].astype(str)
    lm = lam_map.set_index("gid")
    out["lam_h"] = out["gid"].map(lm["lam_h"]).to_numpy(float)
    out["lam_a"] = out["gid"].map(lm["lam_a"]).to_numpy(float)
    lines_tot = sorted(pd.to_numeric(out.loc[out["market"] == "total", "line"], errors="coerce").dropna().unique().tolist())
    lines_spr = sorted(pd.to_numeric(out.loc[out["market"] == "spread", "line"], errors="coerce").dropna().unique().tolist())
    # pmf map keyed by (gid, market, line, side_is_home)
    gids = lm.index.to_numpy()
    gi = {g: i for i, g in enumerate(gids)}
    pvals = np.full(len(out), np.nan)
    g_arr = out["gid"].to_numpy()
    mkt_arr = out["market"].astype(str).to_numpy()
    line_arr = pd.to_numeric(out["line"], errors="coerce").to_numpy(float)
    sh_arr = pd.to_numeric(out["side_is_home"], errors="coerce").to_numpy(float)
    for i in range(len(out)):
        gi_i = gi.get(str(g_arr[i]))
        if gi_i is None:
            continue
        if mkt_arr[i] == "total":
            arr = prob.get(("total", float(line_arr[i])))
        else:
            key = "spread_home" if (np.isfinite(sh_arr[i]) and sh_arr[i] >= 0.5) else "spread_away"
            arr = prob.get((key, float(line_arr[i])))
        if arr is not None:
            pvals[i] = arr[gi_i]
    out["p_pmf_yes"] = np.clip(pvals, 0.005, 0.995)
    if "close_tot" not in out.columns:
        out["close_tot"] = pd.to_numeric(out.get("main_line", 6.5), errors="coerce").fillna(6.5)
    out["main_line"] = pd.to_numeric(out.get("main_line", 6.5), errors="coerce").fillna(6.5)
    out["date"] = out["date"].astype(str)
    out["season"] = "2026-27"
    return add_features_638(out)


def fair_to_side_legs(df, model_cols=MODELS, is_f3=False):
    rows = []
    for side_yes in [1, 0]:
        z = df.copy()
        z["side_yes"] = side_yes
        z["p_b1_side"] = np.where(side_yes == 1, z["fair_b1_yes"], 1.0 - z["fair_b1_yes"])
        z["y"] = np.where(side_yes == 1, z["y_yes"], 1.0 - z["y_yes"])
        for mc in model_cols:
            if mc in z.columns:
                z["p_" + mc] = np.where(side_yes == 1, z[mc], 1.0 - z[mc])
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


def add_arm_masks_638(legs):
    d = legs.copy()
    d["arm_ALL"] = True
    d["arm_YES"] = d["side_yes"] == 1
    d["arm_NO"] = d["side_yes"] == 0
    d["arm_ST_NET_HIGH"] = d.get("arm_ST_NET_HIGH", pd.Series(False, index=d.index)).fillna(False).astype(bool)
    d["arm_PEN_HIGH"] = d.get("arm_PEN_HIGH", pd.Series(False, index=d.index)).fillna(False).astype(bool)
    d["arm_REB_HIGH"] = d.get("arm_REB_HIGH", pd.Series(False, index=d.index)).fillna(False).astype(bool)
    return d


# ===========================================================================
# Evaluation cells
# ===========================================================================
def eval_hist_cell_638(d, mask, bm, arm, tag, fold, tests, formal=True):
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
        add_formal(tests, pref + "|dBrier", "FBQ638_HIST_DBRIER", fold, "dBrier",
                   float(db.mean()), bg.get("ci95"), bd.get("ci95"),
                   bg.get("p"), bd.get("p"), n, len(d),
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ638_HIST_DLL", fold, "dLogLoss",
                   float(dl.mean()), lg.get("ci95"), ld.get("ci95"),
                   lg.get("p"), ld.get("p"), n, len(d),
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
    return rec


def eval_f3_cell_638(d, mask, bm, arm, tag, tests):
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
        "hit": safe(y.mean()), "bust": safe(1 - y.mean()),
        "mean_ask": safe(ask.mean()), "mean_kalshi_mid": safe(fair.mean()),
        "mean_model": safe(p_s.mean()),
        "hit_minus_ask": safe((y - ask).mean()),
        "hit_minus_ask_ci_gid": ag.get("ci95"), "hit_minus_ask_ci_date": ad.get("ci95"),
        "hit_minus_ask_p_gid": safe(ag.get("p")), "hit_minus_ask_p_date": safe(ad.get("p")),
        "hit_minus_mid": safe((y - fair).mean()),
        "hit_minus_mid_ci_gid": hg.get("ci95"), "hit_minus_mid_ci_date": hd.get("ci95"),
        "hit_minus_mid_p_gid": safe(hg.get("p")), "hit_minus_mid_p_date": safe(hd.get("p")),
        "taker_roi_ceil": safe(rg.get("roi")),
        "roi_ci_gid": rg.get("ci95"), "roi_ci_date": rd.get("ci95"),
        "p_le0_gid": safe(rg.get("p_le0")), "p_le0_date": safe(rd.get("p_le0")),
        "brier_mid": safe(((fair - y) ** 2).mean()),
        "brier_model": safe(((p_s - y) ** 2).mean()),
        "logloss_mid": safe((-(y * np.log(fair) + (1 - y) * np.log(1 - fair))).mean()),
        "logloss_model": safe((-(y * np.log(p_s) + (1 - y) * np.log(1 - p_s))).mean()),
        "dBrier_vs_mid": safe(db.mean()), "dBrier_ci_gid": bg.get("ci95"),
        "dBrier_ci_date": bd.get("ci95"), "p_dBrier_gid": safe(bg.get("p")),
        "p_dBrier_date": safe(bd.get("p")),
        "dLogLoss_vs_mid": safe(dl.mean()), "dLogLoss_ci_gid": lg.get("ci95"),
        "dLogLoss_ci_date": ld.get("ci95"), "p_dLogLoss_gid": safe(lg.get("p")),
        "p_dLogLoss_date": safe(ld.get("p")),
        "n_yes": int((d["side_yes"].to_numpy()[mask] == 1).sum()),
        "n_no": int((d["side_yes"].to_numpy()[mask] == 0).sum()),
    }
    pref = f"{tag}|F3|{bm}|{arm}"
    if n >= MIN_CELL:
        add_formal(tests, pref + "|taker_roi_ceil", "FBQ638_F3_TAKER_ROI", "F3",
                   "taker_roi_ceil", rg.get("roi"), rg.get("ci95"), rd.get("ci95"),
                   rg.get("p_le0"), rd.get("p_le0"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
        add_formal(tests, pref + "|hit_minus_ask", "FBQ638_F3_HIT_MINUS_ASK", "F3",
                   "hit_minus_ask", float((y - ask).mean()), ag.get("ci95"), ad.get("ci95"),
                   ag.get("p"), ad.get("p"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|hit_minus_mid", "FBQ638_F3_HIT_MINUS_MID", "F3",
                   "hit_minus_mid", float((y - fair).mean()), hg.get("ci95"), hd.get("ci95"),
                   hg.get("p"), hd.get("p"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dBrier_vs_mid", "FBQ638_F3_DBRIER_MID", "F3",
                   "dBrier_vs_mid", float(db.mean()), bg.get("ci95"), bd.get("ci95"),
                   bg.get("p"), bd.get("p"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss_vs_mid", "FBQ638_F3_DLL_MID", "F3",
                   "dLogLoss_vs_mid", float(dl.mean()), lg.get("ci95"), ld.get("ci95"),
                   lg.get("p"), ld.get("p"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dBrier", "FBQ638_F3_DBRIER", "F3",
                   "dBrier", float(db.mean()), bg.get("ci95"), bd.get("ci95"),
                   bg.get("p"), bd.get("p"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ638_F3_DLL", "F3",
                   "dLogLoss", float(dl.mean()), lg.get("ci95"), ld.get("ci95"),
                   lg.get("p"), ld.get("p"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
    return rec


# ===========================================================================
# Walk-forward historical study
# ===========================================================================
def run_hist_study(hist, tests):
    out = {"data": {}, "folds": {}, "models": {}, "band_counts": {}}
    oof_ticks = []
    for fold in FOLDS:
        fname = fold["name"]
        tr_g = hist[hist["season"].astype(str).isin(fold["train"])].copy().reset_index(drop=True)
        te_g = hist[hist["season"].astype(str).isin(fold["test"])].copy().reset_index(drop=True)
        gid_overlap = len(set(tr_g["gid"].astype(str)) & set(te_g["gid"].astype(str)))
        out["data"][fname] = {
            "train_seasons": fold["train"], "test_seasons": fold["test"],
            "train_n_games": int(len(tr_g)), "test_n_games": int(len(te_g)),
            "gid_overlap": int(gid_overlap),
            "date_overlap": int(len(set(tr_g["date"]) & set(te_g["date"]))),
        }
        log(f"hist {fname}: train={len(tr_g)} test={len(te_g)} gid_overlap={gid_overlap}")
        # B1 real-vig close anchor
        b1 = m496.fit_b1_market(tr_g)
        b1_tr = m496.b1_predict_games(b1, tr_g)
        b1_te = m496.b1_predict_games(b1, te_g)
        # structural Poisson model (fit on train seasons only)
        tr_rows = build_team_rows(tr_g)
        pm = fit_poisson_ridge(tr_rows, POIS_FEATS)
        lam_tr = predict_game_lam(pm, tr_g)
        lam_te = predict_game_lam(pm, te_g)
        lines_t = sorted(set(TOTAL_LINES + [float(x) for x in tr_g["close_tot"].dropna().unique()[:0]]))
        prob_tr, lam_tr2 = pmf_probs_poisson(tr_g, lam_tr, TOTAL_LINES, SPREAD_LINES)
        prob_te, lam_te2 = pmf_probs_poisson(te_g, lam_te, TOTAL_LINES, SPREAD_LINES)
        out["models"][fname] = {
            "b1": {"bt": [safe(x, 6) for x in b1["bt"]],
                   "bm": [safe(x, 6) for x in b1["bm"]],
                   "res_t_sd": safe(b1["res_t_sd"]), "res_m_sd": safe(b1["res_m_sd"])},
            "poisson": {"n_train_team_rows": int(len(tr_rows)),
                        "train_mean_gf": safe(pm["train_mean_gf"]),
                        "coef_top": sorted([{"feat": f, "coef": safe(c, 6)}
                                            for f, c in zip(POIS_FEATS, pm["w"][1:])],
                                           key=lambda x: abs(x["coef"] or 0), reverse=True)[:12]},
        }
        tr_tick = build_hist_tickers(tr_g, b1_tr, prob_tr, lam_tr2)
        te_tick = build_hist_tickers(te_g, b1_te, prob_te, lam_te2)
        for tag in MODELS:
            te_tick[tag] = np.nan
        for tag in RESID_TAGS:
            for market in ["total", "spread"]:
                feats = FEATURE_SETS[market][tag]
                trm = tr_tick[tr_tick["market"] == market].copy()
                trm = trm[(trm["fair_b1_yes"] >= 0.05) & (trm["fair_b1_yes"] <= 0.95)]
                modl = fit_offset_logit(trm[feats].to_numpy(float),
                                        trm["y_yes"].to_numpy(float),
                                        trm["offset_logit"].to_numpy(float), LAM_RIDGE)
                out["models"][fname].setdefault(tag, {})[market] = {
                    "n_train_tickers": int(len(trm)), "n_feats": int(len(feats)),
                    "w0": safe(modl["w"][0], 6),
                    "coef_top": sorted([{"feat": f, "coef": safe(c, 6)}
                                        for f, c in zip(feats, modl["w"][1:])],
                                       key=lambda x: abs(x["coef"] or 0), reverse=True)[:10],
                }
                m_te = te_tick["market"] == market
                p = predict_offset_logit(modl,
                                         te_tick.loc[m_te, feats].to_numpy(float),
                                         te_tick.loc[m_te, "offset_logit"].to_numpy(float))
                te_tick.loc[m_te, tag] = np.clip(p, 0.005, 0.995)
        te_tick["v638_pmf"] = np.clip(te_tick["p_pmf_yes"].to_numpy(float), 0.005, 0.995)
        te_legs = fair_to_side_legs(te_tick, model_cols=MODELS, is_f3=False)
        te_legs = add_arm_masks_638(te_legs)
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
                        rec_m[tag][arm] = eval_hist_cell_638(
                            bd, mask, bm, arm, tag, fname, tests, formal=True)
                    rec_m[tag]["_band_n"] = int(len(bd))
                fold_res[bm] = rec_m
                out["folds"][fname] = fold_res
        keep_cols = ["gid", "date", "market", "line", "y_yes", "fair_b1_yes",
                     "p_pmf_yes", "offset_logit", "lam_h", "lam_a"] + \
                    list(dict.fromkeys(FEATURE_SETS["total"]["v638_creative"]
                                       + FEATURE_SETS["spread"]["v638_creative"]))
        keep_cols = [c for c in dict.fromkeys(keep_cols) if c in te_tick.columns]
        oof_ticks.append(te_tick[keep_cols].copy())
        out["models"][fname]["n_test_tickers"] = int(len(te_tick))
    oof = pd.concat(oof_ticks, ignore_index=True)
    log(f"hist OOF ticks for final F3 residual fit: {len(oof):,}")
    return out, oof


# ===========================================================================
# F3 real Kalshi ask evaluation
# ===========================================================================
def run_f3_study(data, oof_ticks, tests):
    f3_panel = data["f3"]
    f3g = data["f3g"]
    hist = data["hist"]
    out = {"data": {}, "bands": {}, "models": {}, "band_counts": {}}
    tr_rows = build_team_rows(hist)
    pm = fit_poisson_ridge(tr_rows, POIS_FEATS)
    lam_f3 = predict_game_lam(pm, f3g)
    lines_tot = sorted(pd.to_numeric(f3_panel.loc[f3_panel["market"] == "total", "line"], errors="coerce").dropna().unique().tolist())
    lines_spr = sorted(pd.to_numeric(f3_panel.loc[f3_panel["market"] == "spread", "line"], errors="coerce").dropna().unique().tolist())
    prob_f3, lam_f3b = pmf_probs_poisson(f3g, lam_f3, lines_tot, lines_spr)
    out["final_poisson"] = {
        "n_train_team_rows": int(len(tr_rows)), "train_mean_gf": safe(pm["train_mean_gf"]),
        "coef_top": sorted([{"feat": f, "coef": safe(c, 6)}
                            for f, c in zip(POIS_FEATS, pm["w"][1:])],
                           key=lambda x: abs(x["coef"] or 0), reverse=True)[:12],
    }
    f3_tick = build_f3_tickers(f3_panel, prob_f3, lam_f3b)
    for tag in RESID_TAGS:
        out["models"][tag] = {}
        for market in ["total", "spread"]:
            feats = FEATURE_SETS[market][tag]
            trm = oof_ticks[oof_ticks["market"] == market].copy()
            trm = trm[(trm["fair_b1_yes"] >= 0.05) & (trm["fair_b1_yes"] <= 0.95)]
            modl = fit_offset_logit(trm[feats].to_numpy(float),
                                    trm["y_yes"].to_numpy(float),
                                    trm["offset_logit"].to_numpy(float), LAM_RIDGE)
            out["models"][tag][market] = {
                "n_train_tickers": int(len(trm)), "n_feats": int(len(feats)),
                "w0": safe(modl["w"][0], 6),
                "coef_top": sorted([{"feat": f, "coef": safe(c, 6)}
                                    for f, c in zip(feats, modl["w"][1:])],
                                   key=lambda x: abs(x["coef"] or 0), reverse=True)[:10],
            }
            fm = f3_tick["market"] == market
            p = predict_offset_logit(modl,
                                     f3_tick.loc[fm, feats].to_numpy(float),
                                     f3_tick.loc[fm, "offset_logit"].to_numpy(float))
            f3_tick.loc[fm, tag] = np.clip(p, 0.005, 0.995)
    f3_tick["v638_pmf"] = np.clip(f3_tick["p_pmf_yes"].to_numpy(float), 0.005, 0.995)
    # side legs + arm masks
    legs = fair_to_side_legs(f3_tick, model_cols=MODELS, is_f3=True)
    legs["ask"] = np.clip(legs["ask"].astype(float), 0.01, 0.99)
    legs["p_b1_side"] = np.clip(legs["p_b1_side"].astype(float), 0.005, 0.995)
    legs = add_arm_masks_638(legs)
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
                    rec_m[tag][arm] = eval_f3_cell_638(bd, mask, bm, arm, tag, tests)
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
    return out, f3_tick, legs


# ===========================================================================
# Maker fill-conditional diagnostic
# ===========================================================================
def run_maker_sim_638(f3_tick, legs):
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
# Gates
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


def compute_gates_638(results, tests):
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


# ===========================================================================
# Frozen evaluator + blind recompute on primary F3 taker rows
# ===========================================================================
def run_frozen_eval_638(legs, gates):
    log("running frozen_evaluator + blind_recompute on primary F3 taker rows...")
    fsum = dict(preds_rows=0, variant=None)
    blind_summary = None
    try:
        sub = None
        variant = None
        pcol = "p_v638_creative"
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
                variant = f"FBQ638_F3_{h['model']}_{band}_{market}_{h['arm']}"
                pcol = pcol_h
        if sub is None:
            mask = ((legs["band"] == PRIMARY_BAND) & (legs["arm_ALL"])
                    & legs["v638_creative"].notna())
            sub = legs[mask].copy()
            variant = f"FBQ638_F3_v638_creative_{PRIMARY_BAND}_ALL"
        if len(sub) < 40:
            for b, _lo, _hi in BANDS:
                mask = (legs["band"] == b) & legs["v638_creative"].notna()
                if int(mask.sum()) >= 40:
                    sub = legs[mask].copy()
                    variant = f"FBQ638_F3_v638_creative_{b}_ALL"
                    break
        fsum["variant"] = variant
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
               "--study-id", "FBQ638", "--variant-id", variant,
               "--family", "fbq638_nhl_st_goalie_rebound_totals", "--status", "discard",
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
    L.append("# FBQ-638 — NHL Special-Teams Net-xG Differential × Opposing Goalie "
             "High-Danger Rebound-Control Rate -> KXNHLTOTAL & Team-Total Alt Rungs")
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
    L.append("## 1. Hypothesis & Features")
    L.append("")
    L.append("Causal special-teams and goalie rebound-control features:")
    L.append("")
    L.append("- **PP xGF/60 (prior season):** Moneypuck 5on4 team OnIce_F_xGoals per 60 "
             "(player-level ratio; EB-shrunk toward season mean).")
    L.append("- **PK xGA/60 (prior season):** Moneypuck 4on5 team OnIce_A_xGoals per 60.")
    L.append("- **Expected penalties:** causal rolling (window=10, strictly prior team games) "
             "penalties taken and drawn per game -> expected PP opportunities for each side.")
    L.append("- **Goalie high-danger rebound-allowance:** prior-season Moneypuck goalie "
             "rebounds/unblocked shot, high-danger shot share, hd_reb_allow = reb_rate*hd_share, "
             "(xRebounds-rebounds)/shots rebound control, HD xG/60; EB-shrunk.")
    L.append("- **In-season causal update (all folds):** rolling PP GF / PK GA per game, "
             "penalties taken/drawn, shots, save%, goalie SV%/GSAA/backup flags.")
    L.append("")
    L.append("### t2735u creative candidate variables tested")
    for f in res["t2735u_features"]:
        L.append(f"- {f}")
    L.append("")
    L.append("## 2. Data Coverage & Guardrails")
    L.append("")
    L.append(f"- Historical games = {cov['hist_games']:,} across seasons {cov['hist_seasons']}")
    L.append(f"- F3 tickers = {cov['f3_tickers']:,} | band side legs = {cov['f3_side_legs_band']:,} | "
             f"games = {cov['f3_games']} | ET dates = {cov['f3_dates']} "
             f"({cov['f3_date_min']}..{cov['f3_date_max']})")
    L.append(f"- translated_main_fair rows used = 0 (banned)")
    L.append(f"- Nov 28-29 excluded = {cov['nov28_29_excluded']}")
    L.append(f"- F3 coverage gate = {cov['f3_coverage_gate']}")
    L.append("- F1/F2 baseline: real-vig B1_market_close from games_analysis.pkl "
             "(close_tot/close_p_over/close_p_ml). Historical Kalshi mid does NOT exist "
             "locally -> strict dual-baseline flagged unverifiable on F1/F2.")
    L.append("- F3 baseline: Kalshi de-vig mid (average YES mid and 1-NO mid); execution asks "
             "with spread<=0.05 and exact ceil taker fee.")
    L.append(f"- Global F3 audit: {json.dumps(cov.get('global_f3_audit', {}))[:900]}")
    L.append(f"- Feature coverage: {json.dumps(cov.get('f3_feature_coverage', {}))[:600]}")
    L.append(f"- Settlement validation: {json.dumps(cov.get('settlement_validation', {}))[:500]}")
    L.append("")
    L.append("## 3. Historical F1/F2 OOS Results (vs B1_market_close)")
    L.append("")
    L.append("| Fold | Band/Market | Model | Arm | n | Brier B1 | Brier Model | dBrier | dLogLoss | q_BH gid |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|")
    for r in res["hist_summaries"]["ALL_cells"][:60]:
        L.append(f"| {r['fold']} | {r['band_market']} | {r['model']} | {r['arm']} | {r['n']} | "
                 f"{r['brier_b1']:.5f} | {r['brier_model']:.5f} | {r['dBrier']:+.5f} | "
                 f"{r['dLogLoss']:+.5f} | {r['q_bh_gid']} |")
    L.append("")
    L.append("Best historical cells by dBrier (descriptive, n>=20):")
    best_h = sorted([x for x in res["hist_summaries"]["ALL_cells"]
                     if (x.get("n") or 0) >= MIN_CELL],
                    key=lambda x: (x.get("dBrier") or -9), reverse=True)[:10]
    for r in best_h:
        L.append(f"- {r['fold']} {r['band_market']} {r['model']} {r['arm']} n={r['n']} "
                 f"dBrier={r['dBrier']:+.5f} dLL={r['dLogLoss']:+.5f} q={r['q_bh_gid']}")
    L.append("")
    L.append("## 4. F3 Dec-2026 Real Kalshi Ask Results (vs Kalshi mid + real ask execution)")
    L.append("")
    L.append("| Band/Market | Model | Arm | n | dates | Taker ROI (ceil) | "
             "dBrier vs mid | dLogLoss vs mid | q_BH gid |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|")
    for r in res["f3_summaries"]["ALL_cells"][:60]:
        L.append(f"| {r['band_market']} | {r['model']} | {r['arm']} | {r['n']} | {r['n_dates']} | "
                 f"{r['taker_roi_ceil']:+.5f} | {r['dBrier']:+.5f} | {r['dLogLoss']:+.5f} | "
                 f"{r['q_bh_gid']} |")
    L.append("")
    L.append("Best F3 cells by taker ROI (descriptive, n>=20):")
    best_f3 = sorted([x for x in res["f3_summaries"]["ALL_cells"]
                      if (x.get("n") or 0) >= MIN_CELL],
                     key=lambda x: (x.get("taker_roi_ceil") or -9), reverse=True)[:10]
    for r in best_f3:
        L.append(f"- {r['band_market']} {r['model']} {r['arm']} n={r['n']} "
                 f"dates={r['n_dates']} roi={r['taker_roi_ceil']:+.5f} "
                 f"dBrier={r['dBrier']:+.5f} q={r['q_bh_gid']}")
    L.append("")
    L.append("## 5. Multiplicity & Inference")
    L.append("")
    L.append(f"- Formal cells: {res['formal_summary']}")
    L.append("- B=2000 game-id and ET-date clustered bootstrap 95% CIs; BH and Holm applied "
             "across all formal cells and within family.")
    L.append("")
    L.append("## 6. Maker Fill-Conditional Simulation (CoS-064 Guardrail 3)")
    L.append("")
    L.append(f"- {json.dumps(res['maker_sim'])[:1400]}")
    L.append("")
    L.append("## 7. Frozen Evaluator & Blind Recompute")
    L.append("")
    L.append(f"- frozen_evaluator: {json.dumps(res.get('frozen_evaluator', {}))[:900]}")
    L.append(f"- blind_recompute: {json.dumps(res.get('blind_recompute', {}))[:900]}")
    L.append("")
    L.append("## 8. Guardrails & Limitations")
    L.append("")
    for k, v in res["guardrails"].items():
        L.append(f"- {k}: {v}")
    L.append("")
    for lim in res["limitations"]:
        L.append(f"- {lim}")
    L.append("")
    L.append(f"_Runtime: {res.get('runtime_sec')} s. Temp prediction dumps deleted._")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L) + "\n")


def append_master(res):
    try:
        with open(MASTER_PATH) as fh:
            if "## FBQ-638 verified summary" in fh.read():
                log("MASTER_FINDINGS already has FBQ-638 summary; skipping append")
                return
    except Exception:
        pass
    g = res["gates"]
    cov = res["data_coverage"]
    fs = res["formal_summary"]
    lines = [
        "",
        f"## FBQ-638 verified summary ({datetime.now(ET).strftime('%Y-%m-%d')})",
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); "
        f"NHL special-teams net-xG differential x opposing goalie high-danger rebound-control "
        f"on KXNHLTOTAL/KXNHLSPREAD 35-70c & 80-90c rungs; formal tests={fs['n_tests']}, "
        f"BH<=0.05(gid)={fs['n_q_bh_gid_le05']}, BH<=0.05(date)={fs['n_q_bh_date_le05']}, "
        f"Holm<=0.05={fs['n_holm_gid_le05']}; F3 coverage gate={g['f3_coverage_gate']}.",
        f"2. **Data/guardrails:** hist games={cov['hist_games']} (2023-24..2025-26), "
        f"F3 tickers={cov['f3_tickers']} side legs={cov['f3_side_legs_band']} over "
        f"{cov['f3_dates']} ET dates ({cov['f3_date_min']}..{cov['f3_date_max']}); "
        f"translated_main_fair rows=0, Nov 28-29 excluded; F1/F2 lack Kalshi mid "
        f"(hist_dual_baseline_pass={g['hist_dual_baseline_pass']}); B=2000 gid/ET-date "
        f"clustered bootstrap; maker_fill_simulator run on shadow_sim (0 KXNHLTOTAL/"
        f"KXNHLSPREAD overlap, no maker claim).",
        f"3. **F1/F2 vs B1_market_close:** deployable hits={len(g['deployable_hits'])}; "
        f"hist_b1_pass_any={g['hist_b1_market_close_pass_any']}; "
        f"best hist cell (n>=20)={json.dumps((sorted([x for x in res['hist_summaries']['ALL_cells'] if (x.get('n') or 0) >= MIN_CELL], key=lambda x: (x.get('dBrier') or -9), reverse=True) or [{}])[0])[:260]}.",
        f"4. **F3 real Kalshi asks/mid:** edge hits={len(g['edge_hits'])}; "
        f"best F3 cell (n>=20)={json.dumps((sorted([x for x in res['f3_summaries']['ALL_cells'] if (x.get('n') or 0) >= MIN_CELL], key=lambda x: (x.get('taker_roi_ceil') or -9), reverse=True) or [{}])[0])[:260]}; "
        f"frozen_evaluator roi_post_fee={res.get('frozen_evaluator', {}).get('metrics', {}).get('roi_post_fee')}, "
        f"brier_skill_vs_market={res.get('frozen_evaluator', {}).get('metrics', {}).get('brier_skill_vs_market')}; "
        f"blind={res.get('blind_recompute', {}).get('result')}.",
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py/.json/.md`; read-only inputs only, "
        f"zero SQLite/live wiring/bets/secrets/git push; temp prediction dumps deleted.",
    ]
    with open(MASTER_PATH, "a") as fh:
        fh.write("\n".join(lines) + "\n")


# ===========================================================================
# Main
# ===========================================================================
def main():
    log(f"FBQ-638 start seed={SEED} B={B_BOOT}")
    for pth in (JSON_PATH, MD_PATH):
        if os.path.exists(pth):
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                                os.path.relpath(pth, ROOT)], capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"refusing to overwrite git-tracked report {pth}")
    data = build_all_data()
    hist = data["hist"]
    f3 = data["f3"]
    global_cov = data["global_cov"]
    tests = []
    hist_study, oof_ticks = run_hist_study(hist, tests)
    log(f"historical study done; formal tests so far={len(tests)}")
    f3_study, f3_tick, f3_legs = run_f3_study(data, oof_ticks, tests)
    log(f"F3 study done; formal tests so far={len(tests)}")
    maker = run_maker_sim_638(f3_tick, f3_legs)
    apply_multiplicity(tests)
    formal_summary = {
        "n_tests": len(tests),
        "n_q_bh_gid_le05": int(sum(1 for t in tests if (t.get("q_bh_p_gid") or 1) <= 0.05)),
        "n_q_bh_date_le05": int(sum(1 for t in tests if (t.get("q_bh_p_date") or 1) <= 0.05)),
        "n_holm_gid_le05": int(sum(1 for t in tests if (t.get("p_holm_p_gid") or 1) <= 0.05)),
        "n_holm_date_le05": int(sum(1 for t in tests if (t.get("p_holm_p_date") or 1) <= 0.05)),
        "n_q_fam_gid_le05": int(sum(1 for t in tests if (t.get("q_fam_p_gid") or 1) <= 0.05)),
        "n_sig_any": int(sum(1 for t in tests if ((t.get("q_bh_p_gid") or 1) <= 0.05
                                                  or (t.get("q_bh_p_date") or 1) <= 0.05))),
    }
    data_coverage = {
        "hist_games": int(len(hist)),
        "hist_seasons": sorted(hist["season"].astype(str).unique().tolist()),
        "translated_main_fair_rows_used": 0,
        "f3_tickers": int(f3_tick["ticker"].nunique()),
        "f3_panel_tickers": int(len(f3_tick)),
        "f3_side_legs_band": int(len(f3_legs)),
        "f3_dates": int(f3_legs["date"].nunique()),
        "f3_date_min": str(f3_legs["date"].min()),
        "f3_date_max": str(f3_legs["date"].max()),
        "f3_games": int(f3_legs["gid"].nunique()),
        "f3_feature_coverage": data["feat_cov"],
        "settlement_validation": m496.validate_settlement(f3, m496.parse_nhl_box()[0]),
        "global_f3_audit": global_cov,
        "f3_coverage_gate": bool(global_cov.get("full_f3_coverage_gate")),
        "nov28_29_excluded": True,
        "f3_band_counts": f3_study.get("band_counts_all", {}),
    }
    results = {
        "study": STUDY,
        "title": "NHL Special-Teams Net-xG Differential x Opposing Goalie High-Danger "
                 "Rebound-Control Rate -> KXNHLTOTAL/KXNHLSPREAD 35-70c & 80-90c Alt-Rungs",
        "spec": {
            "hypothesis": "PP xGF/60 + opp PK xGA/60 + expected penalties + goalie HD "
                          "rebound-allowance predict total/spread rung probabilities",
            "folds": FOLDS,
            "f3_window": "Dec-2026 ET slate_date real Kalshi asks + mid",
            "bands": BANDS,
            "arms": ARMS,
            "models": MODELS,
            "feature_sets": FEATURE_SETS,
            "poisson_feats": POIS_FEATS,
            "lam_ridge": LAM_RIDGE,
            "pois_l2": POIS_L2,
            "bootstrap_B": B_BOOT,
            "seed": SEED,
        },
        "generated": datetime.now(ET).isoformat(timespec="seconds"),
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "data_coverage": data_coverage,
        "hist_study": hist_study,
        "f3_study": f3_study,
        "formal_summary": formal_summary,
        "maker_sim": maker,
        "t2735u_features": [
            "f_st_total_xg = expected PP opportunities x matchup PP/PK xG/60",
            "f_st_net_home = (PP xGF60_h + PK xGA60_a) - (PP xGF60_a + PK xGA60_h)",
            "f_pp_opps_total = expected total PP opportunities from rolling penalties drawn/taken",
            "f_pp_opps_team = team net PP opportunities matchup edge",
            "f_disc_team = team net discipline (drawn - taken) edge",
            "f_g_reb_rate_avg / f_g_hd_reb_allow_avg = goalie rebound-control exposure",
            "f_g_reb_ctrl_avg = (xRebounds - rebounds)/shots rebound control",
            "f_cr_st_xg_x_reb = expected ST xG x goalie HD rebound-allowance",
            "f_cr_pens_x_reb = expected penalties x goalie HD rebound-allowance",
            "f_cr_pp_x_opp_reb = team PP attack x opposing goalie HD rebound-allowance",
            "f_cr_st_net_x_reb_adv = ST net edge x goalie rebound-control edge",
            "f_cr_pace_x_st_xg = game pace x expected ST xG",
            "f_cr_rest_x_pens / f_cr_b2b_x_pens = schedule fatigue x expected penalties",
            "f_cr_goalie_reb_x_close = goalie rebound exposure x close-game rate",
            "f_cr_pp_mismatch = |PP xGF60_h - PK xGA60_a| + |PP xGF60_a - PK xGA60_h|",
            "f_cr_drawn_taken_ratio = total penalties drawn / taken ratio",
        ],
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
            "Historical F1/F2 panels have real-vig B1_market_close only; no Kalshi bid/ask "
            "mid exists locally, so strict dual-baseline (B1 AND Kalshi mid) cannot pass on F1/F2.",
            "Prior-season Moneypuck team ST xG / goalie rebound-control aggregates are only "
            "available for 2023-24..2025-26 caches -> F1 (test 2024-25 uses 2023-24 prior) has "
            "them, but F1 training 2023-24 lacks a 2022-23 prior (features filled at league "
            "mean, so F1 learns from causal in-season rolling PP/PK goals & penalty rates); "
            "F2/F3 learn prior-season ST xG and goalie rebound features.",
            "Moneypuck goalie cache lacks shot-level rebound coordinates; hd_reb_allow = "
            "rebound_rate x high-danger shot share is a disclosed proxy.",
            "F3 Kalshi quote panel has 16 ET dates (2026-12-03..2026-12-22) and 1,507 tickers; "
            "shadow_sim.parquet has zero KXNHLTOTAL/KXNHLSPREAD rows so maker claims are impossible.",
        ],
    }
    gates = compute_gates_638(results, tests)
    results["gates"] = gates
    results["formal_tests"] = tests
    hist_top = []
    by_id = {t["id"]: t for t in tests}
    for fold in ["F1", "F2"]:
        for bm in sorted(hist_study.get("folds", {}).get(fold, {}).keys()):
            for tag in MODELS:
                for arm in ARMS:
                    c = hist_study["folds"][fold][bm].get(tag, {}).get(arm, {})
                    if c and c.get("n"):
                        tt = by_id.get(f"{tag}|{fold}|{bm}|{arm}|dBrier", {})
                        hist_top.append({
                            "fold": fold, "band_market": bm, "model": tag, "arm": arm,
                            "n": c.get("n"), "brier_b1": c.get("brier_b1"),
                            "brier_model": c.get("brier_model"),
                            "dBrier": c.get("dBrier"), "dLogLoss": c.get("dLogLoss"),
                            "q_bh_gid": tt.get("q_bh_p_gid"),
                        })
    results["hist_summaries"] = {"ALL_cells": hist_top[:400]}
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
                        "q_bh_gid": tt.get("q_bh_p_gid"),
                    })
    results["f3_summaries"] = {"ALL_cells": f3_top[:250]}
    frozen_sum, blind_sum = run_frozen_eval_638(f3_legs, gates)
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
