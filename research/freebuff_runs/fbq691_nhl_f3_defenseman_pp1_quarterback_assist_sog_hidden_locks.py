#!/usr/bin/env python3
"""FBQ-691: NHL F3 35-70c Hidden Locks - Causal PP1 Quarterback Defenseman
TOI Share x Opponent PK xGA/60 & Minor-Penalty Rate (KXNHLPTS / KXNHLSOG),
with Exact Hurdle-Poisson FFT Convolution + Residual Logistic Arms.

Research only. Zero live wiring, zero bets/API calls, no credential reads.
All new files stay under research/freebuff_runs/; intermediate prediction dumps
are deleted after frozen_evaluator + blind_recompute.

CoS-064 guardrails enforced:
  1. NO synthetic-ask ROI: translated_main_fair (fair == ask) rows are BANNED.
     F1/F2 use real-vig multi-book sportsbook consensus in
     fs_nhl_contracts_features.parquet (over/under decimal odds include vig;
     market_p is proportional de-vig fair; books >= 2). F3 uses real Kalshi
     KXNHLPTS asks from quote_time_log + results.jsonl (spread <= 0.05 both
     sides, exact ceil taker fee, DNP/unmatched excluded). KXNHLSOG has ZERO
     quote/results in the Dec-2026 F3 store (audited and disclosed); F3 is
     therefore KXNHLPTS-only.
  2. ET slate_date joins everywhere (UTC start times converted to
     America/New_York); Nov 28-29 excluded; full multi-date Dec-2026 F3
     coverage audited from quote_time_log + results.jsonl (15+ ET dates,
     23k+ ticker-sides).
  3. ANY maker ROI/EDGE claim uses FBQ-400 maker_fill_simulator.py against
     fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c;
     fill-conditional E[y | ask_crosses_bid_pretip], B=2000 gid/date clustered).
     Raw shadow_quotes.db is NOT opened (offloaded by Backup Bot).

Data note: raw nhl_pbp and nhl_shifts are archived/offloaded and
fs_nhl_base.parquet is absent. Canonical inputs:
fs_nhl_dataset.parquet (derived per-player Corsi/Fenwick/on-ice/PP/TOI),
fs_nhl_contracts_features.parquet (real-vig player SOG/points closes),
data/projection_cache/nhl_situ/team_games.pkl (team-game PBP/trail2/lead2/PP),
data/raw/nhl_box/*.json (2026-27 box scores), quote_time_log + results.jsonl.
Per-player 5v5/PP1 component counts are NOT observed historically, so the exact
decomposition uses latent hurdle-Poisson components anchored to observable
causal PP1 usage, opponent penalty/PK weakness, and trailing-script score
effects, convolved by exact discrete FFT. All heavy work is local Python +
NumPy + pandas + SciPy + DuckDB; compact JSON/MD output only.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import resource
import sqlite3
import subprocess
import time
import unicodedata
import warnings
from datetime import datetime
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln

warnings.filterwarnings("ignore")
T0 = time.time()


def log(msg):
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{time.time() - T0:7.1f}s | RSS {rss:.0f}MB] {msg}", flush=True)


ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq691_nhl_f3_defenseman_pp1_quarterback_assist_sog_hidden_locks"
JSON_PATH = os.path.join(HERE, STEM + ".json")
MD_PATH = os.path.join(HERE, STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")
DATASET_PATH = os.path.join(HERE, "fs_nhl_dataset.parquet")
CONTRACTS_PATH = os.path.join(HERE, "fs_nhl_contracts_features.parquet")
TEAM_GAMES_PATH = os.path.join(ROOT, "data", "projection_cache", "nhl_situ", "team_games.pkl")
BOX_GLOB = os.path.join(ROOT, "data", "raw", "nhl_box", "*.json")
SNAP_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
TMP_PREDS = os.path.join(HERE, "_fbq691_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq691_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq691_tmp_claim.json")

STUDY = "FBQ-691"
SEED = 6912026
B_BOOT = int(os.environ.get("FBQ691_B", "2000"))
MAX_FIT = int(os.environ.get("FBQ691_MAXFIT", "14000"))
FIT_MAXITER = int(os.environ.get("FBQ691_FIT_ITER", "45"))
SMOKE = os.environ.get("FBQ691_SMOKE", "0") == "1"
ET = ZoneInfo("America/New_York")
BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
MIN_FORMAL_N = 20
ROLL_N = 10
TEAM_W = 5.0
A1_SHARE = 0.60
A2_SHARE = 0.40
KMAX = 60
NFFT = 256

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
BANDS = [("ALL", 0.0, 1.0), ("35_70", 0.35, 0.7000001)]
STATS = ["ALL", "points", "sog"]
RESID_ARMS = ["M_CORE", "M_PP1D_OPP", "M_DEC", "M_CREATIVE", "M_FULL"]
ARMS = ["EXACT_PMF"] + RESID_ARMS
F3_ARMS = ["ALL_YES", "POS_EDGE", "TOP_EDGE_20", "TOP_EDGE_10",
           "RULE_PP1D_QB", "RULE_PP1D_OPP_PEN", "RULE_PP1D_OPP_PKWEAK",
           "RULE_PP1D_OPP_BOTH", "RULE_PP1D_HI_PP"]

TEAM_ALIAS = {"WIN": "WPG", "WAS": "WSH", "TB": "TBL", "LA": "LAK",
              "SJ": "SJS", "NJ": "NJD", "ARI": "UTA", "TAM": "TBL"}
KALSHI_TEAM_TO_BOX = {"NJ": "NJD", "SJ": "SJS", "TB": "TBL", "LA": "LAK",
                      "WSH": "WSH", "WAS": "WSH", "ARI": "UTA"}
BOX_TO_KALSHI_TEAM = {"NJD": "NJ", "SJS": "SJ", "TBL": "TB", "LAK": "LA",
                      "WSH": "WSH", "UTA": "UTA"}

TEAM_PRIOR_COLS = [
    "team_sog_f_prior10", "team_sog_a_prior10", "team_cf_prior10", "team_ca_prior10",
    "team_pp_opps_prior10", "team_pens_prior10", "team_ppg_for_prior10",
    "team_ppg_against_prior10", "team_gf_prior10", "team_ga_prior10",
    "team_pp_conv_prior10", "team_trail2_prior10", "team_lead2_prior10",
    "team_trail2_prior20", "team_lead2_prior20", "team_close_prior10",
    "team_pull_prior10", "team_en_gf_prior10", "team_en_ga_prior10",
]
OPP_PRIOR_COLS = [
    "opp_sog_f_prior10", "opp_sog_a_prior10", "opp_cf_prior10", "opp_ca_prior10",
    "opp_pp_opps_prior10", "opp_pens_prior10", "opp_ppg_for_prior10",
    "opp_ppg_against_prior10", "opp_gf_prior10", "opp_ga_prior10",
    "opp_pp_conv_prior10", "opp_trail2_prior10", "opp_lead2_prior10",
    "opp_trail2_prior20", "opp_lead2_prior20", "opp_close_prior10",
    "opp_pull_prior10", "opp_en_gf_prior10", "opp_en_ga_prior10",
]

PRIOR_COLS = [
    "toi_prior", "pp_toi_prior", "pp_share_prior", "ppg_prior", "pp_unit_prior",
    "pp_unit_seconds_prior", "toi_prior3", "pp_toi_prior3", "pp_share_prior3",
    "toi_trend", "pp_share_trend", "goal_rate60_prior", "goal_rate60_prior3",
    "goal_rate60_career", "assist_rate60_prior", "assist_rate60_prior3",
    "assist_rate60_career", "point_rate60_prior", "point_rate60_prior3",
    "point_rate60_career", "sog_rate60_prior", "sog_rate60_prior3",
    "sog_rate60_career", "has_pp_history", "pp_unit_share_prior", "player_rest",
]

CTX = ["line", "pos_D", "home", "n_prior"]
CORE = [
    "toi_prior", "pp_share_prior", "pp_toi_prior", "pp_unit_prior",
    "pp_unit_seconds_prior", "pp_share_prior3", "toi_prior3", "pp_toi_prior3",
    "sog_rate60_prior", "sog_rate60_prior3", "goal_rate60_prior", "goal_rate60_prior3",
    "assist_rate60_prior", "assist_rate60_prior3", "point_rate60_prior",
    "point_rate60_prior3", "sog60_5", "sog60_10", "sog60_20", "goals60_10",
    "assists60_10", "points60_10", "iff60_10", "icf60_10", "oncf60_10",
    "onca60_10", "cf_share_10", "iff_share_10", "toi_trend", "pp_share_trend",
]
SCORE_PP = [
    "team_trail2_prior10", "team_lead2_prior10", "team_trail2_prior20",
    "team_close_prior10", "team_pull_prior10", "opp_trail2_prior10",
    "opp_lead2_prior10", "trail_script", "team_pp_opps_prior10",
    "opp_pens_prior10", "team_ppg_for_prior10", "team_ppg_against_prior10",
    "team_pp_conv_prior10", "team_sog_f_prior10", "team_sog_a_prior10",
    "opp_sog_a_prior10", "team_p_ml", "is_dog", "pp_toi_frac",
    "rate_sog60", "rate_goal60", "rate_assist60", "rate_point60",
]
DECOMP_FEATS = [
    "p_exact", "p_exact_logit", "p_exact_resid", "lam_total", "log_lam_ratio",
    "pi_ev", "pi_pp", "lambda_ev", "lambda_pp",
]
T2735U_NEW = [
    "pp1d_x_opp_pen", "pp1d_x_opp_pk_xga", "pp1d_x_opp_pen_pk",
    "pp1d_x_opp_sog_a", "pp1d_x_opp_ca", "pp1d_x_team_pp_conv",
    "pp1d_x_trail_script", "pp1d_x_close", "pp1d_toi_x_opp_pen",
    "pp1d_toi_x_opp_pk", "d_assist_x_pp1d_opp_pen", "d_point_x_pp1d_opp_pk",
    "d_sog_x_pp1d_opp_pen_pk", "pp1d_qb_x_opp_pen", "pp1d_qb_x_opp_pen_pk",
    "pp1d_pace_weak",
]
PP1D_BASIC = [
    "pp1d_qb", "pp1d_drank", "pp1d_share", "pp1d_toi", "pp1d_toi_frac",
    "pp1d_rel_team", "opp_pk_xga_prior10", "opp_pen_rate_norm", "opp_pk_xga_norm",
]
PP1D_OPP_BLOCK = PP1D_BASIC + [
    "pp1d_x_opp_pen", "pp1d_x_opp_pk_xga", "pp1d_x_opp_pen_pk",
    "pp1d_x_opp_sog_a", "pp1d_x_opp_ca", "pp1d_toi_x_opp_pen",
    "pp1d_toi_x_opp_pk", "pp1d_qb_x_opp_pen", "pp1d_qb_x_opp_pen_pk",
    "pp1d_rebound_proxy", "pp1d_secondary_proxy", "pp1d_pen_streak",
]
ARM_FEATS = {
    "M_CORE": CTX + CORE,
    "M_PP1D_OPP": CTX + PP1D_BASIC + [
        "pp1d_x_opp_pen", "pp1d_x_opp_pk_xga", "pp1d_x_opp_pen_pk",
        "pp1d_x_opp_sog_a", "pp1d_x_opp_ca", "pp1d_toi_x_opp_pen",
        "pp1d_toi_x_opp_pk", "pp1d_qb_x_opp_pen", "pp1d_qb_x_opp_pen_pk",
        "pp1d_pace_weak", "trail_script", "toi_prior", "pp_share_prior",
    ],
    "M_DEC": CTX + CORE + DECOMP_FEATS + [
        "pp1d_qb", "pp1d_share", "pp1d_toi", "opp_pk_xga_prior10",
        "opp_pen_rate_norm", "opp_pk_xga_norm", "pp1d_x_opp_pen",
        "pp1d_x_opp_pk_xga", "pp1d_x_opp_pen_pk",
    ],
    "M_CREATIVE": CTX + CORE + T2735U_NEW,
    "M_FULL": CTX + CORE + SCORE_PP + DECOMP_FEATS + PP1D_OPP_BLOCK + T2735U_NEW,
}
for _k in ARM_FEATS:
    ARM_FEATS[_k] = list(dict.fromkeys(ARM_FEATS[_k]))
ALL_FEATURES = list(dict.fromkeys(
    CTX + CORE + SCORE_PP + DECOMP_FEATS + T2735U_NEW + PP1D_OPP_BLOCK +
    TEAM_PRIOR_COLS + OPP_PRIOR_COLS +
    ["team_p_ml", "close_tot", "close_p_ml", "is_dog", "trail_script", "pp_toi_frac",
     "rate_sog60", "rate_goal60", "rate_assist60", "rate_point60",
     "score_effect_index", "pp_pace_composite", "team_pk_xga_prior10",
     "opp_pk_xga_prior10"]
))


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def safe(x, nd=6):
    try:
        v = float(x)
        if not math.isfinite(v):
            return None
        return round(v, nd)
    except Exception:
        return None


def to_jsonable(o):
    if isinstance(o, dict):
        return {str(k): to_jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [to_jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return safe(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return safe(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


def fee_taker_ceil(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(FEE_TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_maker_ceil(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(FEE_MAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def sigmoid(z):
    z = np.clip(np.asarray(z, float), -35.0, 35.0)
    return 1.0 / (1.0 + np.exp(-z))


def logit(p):
    p = np.clip(np.asarray(p, float), 0.005, 0.995)
    return np.log(p / (1.0 - p))


def norm_team(s):
    if s is None or (isinstance(s, float) and not math.isfinite(s)):
        return ""
    s = str(s).strip().upper()
    return TEAM_ALIAS.get(s, s)


def norm_name(s):
    if s is None or (isinstance(s, float) and not math.isfinite(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().strip().replace("'", "").replace(".", " ").replace("-", " ")
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def name_key(s):
    parts = norm_name(s).split()
    if not parts:
        return ("", "")
    return (parts[-1], parts[0][0] if len(parts) > 1 else "")


def to_et_date(ts_series):
    t = pd.to_datetime(ts_series, utc=True, errors="coerce")
    return t.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def num(df, col, default=np.nan):
    if col in df.columns:
        return pd.to_numeric(df[col], errors="coerce")
    return pd.Series(default, index=df.index, dtype=float)


def _cluster_codes(cl):
    cl = pd.Series(cl).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    return codes.astype(int), len(uniq)


def boot_mean(vals, cl, B=B_BOOT, seed=SEED, direction="gt0"):
    v = np.asarray(vals, dtype=float)
    ok = np.isfinite(v)
    v = v[ok]
    cl = np.asarray(cl, dtype=object)[ok]
    n = len(v)
    if n == 0:
        return {"n": 0, "mean": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    codes, C = _cluster_codes(cl)
    mean = float(v.mean())
    if C < 2:
        return {"n": n, "mean": mean, "ci95": [None, None], "p": None, "n_clusters": C}
    s = np.bincount(codes, weights=v, minlength=C)
    c = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    draws = s[idx].sum(1) / np.maximum(c[idx].sum(1), 1.0)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "gt0":
        p = float((np.sum(draws <= 0.0) + 1) / (B + 1))
    elif direction == "lt0":
        p = float((np.sum(draws >= 0.0) + 1) / (B + 1))
    else:
        p0 = float((np.sum(draws <= 0.0) + 1) / (B + 1))
        p = float(min(1.0, 2.0 * min(p0, 1.0 - p0 + 1.0 / (B + 1))))
    return {"n": n, "mean": mean, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}


def boot_ratio(profit, cost, cl, B=B_BOOT, seed=SEED, direction="gt0"):
    profit = np.asarray(profit, dtype=float)
    cost = np.asarray(cost, dtype=float)
    cl = np.asarray(cl, dtype=object)
    ok = np.isfinite(profit) & np.isfinite(cost)
    profit, cost, cl = profit[ok], cost[ok], cl[ok]
    n = len(profit)
    tot_c = float(cost.sum())
    if n == 0 or tot_c <= 0:
        return {"n": n, "roi": None, "ci95": [None, None], "p_le0": None, "n_clusters": 0}
    codes, C = _cluster_codes(cl)
    roi = float(profit.sum() / tot_c)
    if C < 2:
        return {"n": n, "roi": roi, "ci95": [None, None], "p_le0": None, "n_clusters": C}
    pc = np.bincount(codes, weights=profit, minlength=C)
    cc = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num_ = pc[idx].sum(1)
    den = cc[idx].sum(1)
    draws = np.where(den > 0, num_ / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 2:
        return {"n": n, "roi": roi, "ci95": [None, None], "p_le0": None, "n_clusters": C}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return {"n": n, "roi": roi, "ci95": [float(lo), float(hi)], "p_le0": p_le0, "n_clusters": C}


def boot_as_reduction(df, arm_mask, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    if df is None or len(df) == 0:
        return {"est": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    y = pd.to_numeric(df["hit"], errors="coerce").to_numpy(float)
    f = df[fill_col].to_numpy(bool).astype(float)
    arm = np.asarray(arm_mask, bool)
    base = ~arm
    ok = np.isfinite(y)
    y, f, arm, base = y[ok], f[ok], arm[ok], base[ok]
    cl = df[cluster_col].astype(str).to_numpy()[ok]
    codes, C = _cluster_codes(cl)
    if C < 2 or len(y) == 0:
        return {"est": None, "ci95": [None, None], "p": None, "n_clusters": C}
    def grp(mask):
        n = np.bincount(codes, weights=mask.astype(float), minlength=C)
        fsum = np.bincount(codes, weights=f * mask, minlength=C)
        ysum = np.bincount(codes, weights=y * mask, minlength=C)
        yf = np.bincount(codes, weights=y * f * mask, minlength=C)
        return n, fsum, ysum, yf
    bn, bf, by, byf = grp(base)
    an, af, ay, ayf = grp(arm)
    def as_of(n, fsum, ysum, yf):
        with np.errstate(divide="ignore", invalid="ignore"):
            fillm = np.where(fsum > 0, yf / fsum, np.nan)
            allm = np.where(n > 0, ysum / n, np.nan)
        return fillm - allm
    b_as = as_of(bn, bf, by, byf)
    a_as = as_of(an, af, ay, ayf)
    est = float(np.nanmean(a_as) - np.nanmean(b_as)) if np.isfinite(a_as).any() and np.isfinite(b_as).any() else None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    fsum = af[idx].sum(1); yfsum = ayf[idx].sum(1); n = an[idx].sum(1); ysum = ay[idx].sum(1)
    afsum = bf[idx].sum(1); ayfsum = byf[idx].sum(1); bn_ = bn[idx].sum(1); bysum = by[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        ga = np.where(fsum > 0, yfsum / fsum, np.nan) - np.where(n > 0, ysum / n, np.nan)
        gb = np.where(afsum > 0, ayfsum / afsum, np.nan) - np.where(bn_ > 0, bysum / bn_, np.nan)
    draws = (ga - gb)[np.isfinite(ga - gb)]
    if len(draws) < 2:
        return {"est": est, "ci95": [None, None], "p": None, "n_clusters": C}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return {"est": est, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def add_formal(tests, cid, family, fold, metric, est, ci_gid, ci_date, p_gid, p_date,
               n_a, n_b=None, extra=None):
    tests.append({
        "id": cid, "family": family, "fold": fold, "metric": metric,
        "est": safe(est, 8), "ci_gid": ci_gid, "ci_date": ci_date,
        "p_gid": p_gid, "p_date": p_date, "n_a": int(n_a),
        "n_b": int(n_b) if n_b is not None else None, "extra": extra or {},
    })


def apply_multiplicity(tests):
    if not tests:
        return
    for key in ("p_gid", "p_date"):
        ps = np.array([t.get(key) if t.get(key) is not None else np.nan for t in tests], dtype=float)
        bh = bh_adjust(ps)
        hm = holm_adjust(ps)
        for i, t in enumerate(tests):
            t["q_bh_" + key] = safe(bh[i], 6)
            t["p_holm_" + key] = safe(hm[i], 6)
    for fam in sorted(set(t["family"] for t in tests)):
        idx = [i for i, t in enumerate(tests) if t["family"] == fam]
        for key in ("p_gid", "p_date"):
            ps = np.array([tests[i].get(key) if tests[i].get(key) is not None else np.nan
                           for i in idx], dtype=float)
            bh = bh_adjust(ps)
            hm = holm_adjust(ps)
            for j, i in enumerate(idx):
                tests[i]["q_fam_" + key] = safe(bh[j], 6)
                tests[i]["p_fam_holm_" + key] = safe(hm[j], 6)


def prior_eb_mean(df, col, base, W=10, K=5):
    s = pd.to_numeric(df[col], errors="coerce")
    g = s.groupby(df["team"].astype(str).to_numpy(), sort=False)
    sums = g.transform(lambda x: x.shift(1).rolling(W, min_periods=0).sum())
    cnts = g.transform(lambda x: x.shift(1).notna().rolling(W, min_periods=0).sum())
    return ((sums.fillna(0.0) + K * float(base)) /
            (cnts.fillna(0.0) + K)).to_numpy(float)


# ---------------------------------------------------------------------------
# Box scores (2026-27) -> team and player rows with ET slate_date
# ---------------------------------------------------------------------------
def parse_box_data():
    files = sorted(glob.glob(BOX_GLOB))
    team_rows, player_rows = [], []
    for f in files:
        try:
            o = json.load(open(f))
        except Exception:
            continue
        if o.get("gameState") not in ("OFF", "FINAL"):
            continue
        if not o.get("awayTeam") or not o.get("homeTeam"):
            continue
        gid = str(o.get("id"))
        st = pd.to_datetime(o.get("startTimeUTC"), utc=True, errors="coerce")
        if pd.isna(st):
            continue
        slate = st.tz_convert(ET).strftime("%Y-%m-%d")
        away = norm_team(o["awayTeam"].get("abbrev"))
        home = norm_team(o["homeTeam"].get("abbrev"))
        if not away or not home:
            continue
        pbg = o.get("playerByGameStats") or {}
        team_pim, team_ppg = {}, {}
        for side, team, opp, is_home in [("awayTeam", away, home, 0),
                                         ("homeTeam", home, away, 1)]:
            sd = pbg.get(side) or {}
            pim_sum, ppg_sum = 0.0, 0.0
            for grp in ("forwards", "defense"):
                for p in sd.get(grp, []) or []:
                    if p.get("playerId") is None:
                        continue
                    toi = str(p.get("toi", "00:00"))
                    try:
                        parts = toi.split(":")
                        tmin = float(parts[0]) + float(parts[1]) / 60.0
                    except Exception:
                        tmin = np.nan
                    if not (tmin > 0):
                        continue
                    pim_sum += float(p.get("pim", 0) or 0)
                    ppg_sum += float(p.get("powerPlayGoals", 0) or 0)
                    nm = (p.get("name") or {}).get("default", "")
                    player_rows.append({
                        "gid": gid, "pid": str(p.get("playerId")), "name": nm,
                        "team": team, "opp": opp, "home": is_home,
                        "pos_D": 1 if grp == "defense" else 0,
                        "start_dt": st, "slate_date": slate, "season": "2026-27",
                        "cur_toi": tmin, "cur_pp_toi": np.nan,
                        "y_goals": float(p.get("goals", 0) or 0),
                        "y_assists": float(p.get("assists", 0) or 0),
                        "y_points": float(p.get("points", 0) or 0),
                        "y_sog": float(p.get("sog", 0) or 0),
                        "icf": np.nan, "iff": np.nan, "on_cf": np.nan, "on_ca": np.nan,
                    })
            team_pim[team] = pim_sum / 2.0
            team_ppg[team] = ppg_sum
        for side, team, opp, is_home in [("awayTeam", away, home, 0),
                                         ("homeTeam", home, away, 1)]:
            other = "homeTeam" if side == "awayTeam" else "awayTeam"
            gf = float(o[side].get("score", 0) or 0)
            ga = float(o[other].get("score", 0) or 0)
            team_rows.append({
                "gid": gid, "season": "2026-27", "slate_date": slate, "start_dt": st,
                "team": team, "opp": opp, "home": is_home, "gf": gf, "ga": ga,
                "sog_f": float(o[side].get("sog", 0) or 0),
                "sog_a": float(o[other].get("sog", 0) or 0),
                "pens": team_pim.get(team, np.nan),
                "opp_pens": np.nan, "ppg_for": team_ppg.get(team, np.nan),
                "ppg_against": np.nan,
                "trail2": 1.0 if (ga - gf) >= 2.0 else 0.0,
                "lead2": 1.0 if (gf - ga) >= 2.0 else 0.0,
                "cf": np.nan, "ca": np.nan, "en_gf": 0.0, "en_ga": 0.0,
                "pull_secs": 0.0,
            })
    tr = pd.DataFrame(team_rows).drop_duplicates(["gid", "team"], keep="first")
    if len(tr):
        # swap opponent pens / pp goals within each game
        sw = tr[["gid", "team", "pens", "ppg_for"]].copy()
        sw.columns = ["gid", "opp", "opp_pens_fill", "ppg_against_fill"]
        tr = tr.merge(sw, on=["gid", "opp"], how="left")
        tr["opp_pens"] = tr["opp_pens_fill"]
        tr["ppg_against"] = tr["ppg_against_fill"]
        tr = tr.drop(columns=["opp_pens_fill", "ppg_against_fill"])
    pr = pd.DataFrame(player_rows).drop_duplicates(["gid", "pid"], keep="first")
    return tr, pr, len(files)


def build_team_panel(box_team):
    tg = pd.read_pickle(TEAM_GAMES_PATH)
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg["start_dt"] = pd.to_datetime(tg["start"], utc=True, errors="coerce")
    tg["slate_date"] = to_et_date(tg["start"])
    tg["season"] = tg["season"].astype(int).map(
        {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"})
    cols = ["gid", "season", "slate_date", "start_dt", "team", "opp", "home",
            "gf", "ga", "sog_f", "sog_a", "trail2", "lead2", "cf", "ca",
            "en_gf", "en_ga", "ppg_for", "ppg_against", "pens", "opp_pens",
            "pull_secs"]
    for c in cols:
        if c not in tg.columns:
            tg[c] = np.nan
    tg = tg[cols].copy()
    bt = box_team.copy()
    for c in cols:
        if c not in bt.columns:
            bt[c] = np.nan
    bt = bt[cols].copy()
    have = set(zip(tg["gid"], tg["team"]))
    add = bt[[(g, t) not in have for g, t in zip(bt["gid"], bt["team"])]].copy()
    team_all = pd.concat([tg, add], ignore_index=True)
    team_all["gid"] = team_all["gid"].astype(str)
    team_all["team"] = team_all["team"].map(norm_team)
    team_all["opp"] = team_all["opp"].map(norm_team)
    team_all["slate_date"] = team_all["slate_date"].astype(str)
    team_all["season"] = team_all["season"].astype(str)
    team_all = team_all.sort_values(["team", "start_dt", "gid"]).reset_index(drop=True)

    base = team_all[team_all["season"] == "2023-24"]
    L_SOG = float(base["sog_f"].mean()) if len(base) else 30.0
    L_CA = float(base["ca"].mean()) if len(base) and base["ca"].notna().any() else 60.0
    L_PENS = float(base["pens"].mean()) if len(base) else 3.45
    L_PPG = float(base["ppg_for"].mean()) if len(base) else 0.65
    L_GF = float(base["gf"].mean()) if len(base) else 3.0
    L_PULL = float(base["pull_secs"].mean()) if len(base) else 40.0
    ratio = L_CA / max(L_SOG, 1.0)
    for c in ["gf", "ga", "sog_f", "sog_a", "cf", "ca", "en_gf", "en_ga",
              "ppg_for", "ppg_against", "pens", "opp_pens", "pull_secs",
              "trail2", "lead2"]:
        team_all[c] = pd.to_numeric(team_all[c], errors="coerce")
    team_all["ca"] = team_all["ca"].fillna(ratio * team_all["sog_a"])
    team_all["cf"] = team_all["cf"].fillna(ratio * team_all["sog_f"])
    team_all["close_game"] = (team_all["gf"] - team_all["ga"]).abs().le(1).astype(float)
    # fill missing team stats where box rows lack them
    for c, fb in [("gf", L_GF), ("ga", L_GF), ("sog_f", L_SOG), ("sog_a", L_SOG),
                  ("ppg_for", L_PPG), ("ppg_against", L_PPG), ("pens", L_PENS),
                  ("opp_pens", L_PENS), ("pull_secs", L_PULL), ("en_gf", 0.0),
                  ("en_ga", 0.0), ("cf", ratio * L_SOG), ("ca", ratio * L_SOG)]:
        team_all[c] = team_all[c].fillna(fb)
    L_TRAIL = float(base["trail2"].mean()) if len(base) and base["trail2"].notna().any() else 0.4
    L_LEAD = float(base["lead2"].mean()) if len(base) and base["lead2"].notna().any() else 0.4
    _base_mask = team_all["season"] == "2023-24"
    L_CLOSE = float((((team_all.loc[_base_mask, "gf"] - team_all.loc[_base_mask, "ga"]).abs() <= 1).mean())
                    if _base_mask.any() else 0.35)
    team_all["trail2"] = team_all["trail2"].fillna(L_TRAIL)
    team_all["lead2"] = team_all["lead2"].fillna(L_LEAD)

    def eb(col, base_val, W=ROLL_N, K=TEAM_W):
        return prior_eb_mean(team_all, col, base_val, W, K)

    team_all["team_sog_f_prior10"] = eb("sog_f", L_SOG)
    team_all["team_sog_a_prior10"] = eb("sog_a", L_SOG)
    team_all["team_cf_prior10"] = eb("cf", L_CA)
    team_all["team_ca_prior10"] = eb("ca", L_CA)
    team_all["team_pp_opps_prior10"] = eb("opp_pens", L_PENS)
    team_all["team_pens_prior10"] = eb("pens", L_PENS)
    team_all["team_ppg_for_prior10"] = eb("ppg_for", L_PPG)
    team_all["team_ppg_against_prior10"] = eb("ppg_against", L_PPG)
    team_all["team_gf_prior10"] = eb("gf", L_GF)
    team_all["team_ga_prior10"] = eb("ga", L_GF)
    team_all["team_trail2_prior10"] = eb("trail2", L_TRAIL, 10, TEAM_W)
    team_all["team_lead2_prior10"] = eb("lead2", L_LEAD, 10, TEAM_W)
    team_all["team_trail2_prior20"] = eb("trail2", L_TRAIL, 20, TEAM_W)
    team_all["team_lead2_prior20"] = eb("lead2", L_LEAD, 20, TEAM_W)
    team_all["team_close_prior10"] = eb("close_game", L_CLOSE, 10, TEAM_W)
    team_all["team_pull_prior10"] = eb("pull_secs", L_PULL)
    team_all["team_en_gf_prior10"] = eb("en_gf", 0.0)
    team_all["team_en_ga_prior10"] = eb("en_ga", 0.0)
    team_all["team_pp_conv_prior10"] = (
        team_all["team_ppg_for_prior10"] / team_all["team_gf_prior10"].clip(lower=0.5)
    ).clip(0.0, 0.5)
    meta = {
        "team_panel_rows": int(len(team_all)),
        "box_team_rows_added": int(len(add)),
        "box_files_scanned": int(len(glob.glob(BOX_GLOB))),
        "team_panel_seasons": {str(k): int(v) for k, v in team_all.groupby("season").size().items()},
        "date_min": str(team_all["slate_date"].min()),
        "date_max": str(team_all["slate_date"].max()),
        "league_constants_2023_24": {"sog": L_SOG, "ca": L_CA, "pens": L_PENS,
                                      "ppg_for": L_PPG, "gf": L_GF, "pull": L_PULL,
                                      "trail2": L_TRAIL, "lead2": L_LEAD, "close": L_CLOSE},
    }
    team_all = team_all.drop_duplicates(["gid", "team"], keep="first")
    return team_all, meta, {
        "sog": L_SOG, "ca": L_CA, "pens": L_PENS, "ppg_for": L_PPG,
        "gf": L_GF, "trail2": L_TRAIL, "lead2": L_LEAD, "close": L_CLOSE,
        "pull": L_PULL,
    }


def add_decomp_features(df):
    """Causal PP1-D/opponent-PK/score/usage features (strictly pre-tip)."""
    df = df.copy()
    prior_sog = num(df, "sog_rate60_prior")
    prior_goal = num(df, "goal_rate60_prior")
    prior_assist = num(df, "assist_rate60_prior")
    prior_point = num(df, "point_rate60_prior")
    r_sog = prior_sog.combine_first(num(df, "sog60_10")).fillna(6.0).clip(0.5, 15.0)
    r_goal = prior_goal.combine_first(num(df, "goals60_10")).fillna(0.6).clip(0.0, 5.0)
    r_assist = prior_assist.combine_first(num(df, "assists60_10")).fillna(0.8).clip(0.0, 5.0)
    r_point = prior_point.combine_first(num(df, "points60_10")).fillna(1.5).clip(0.0, 6.0)
    df["rate_sog60"] = r_sog
    df["rate_goal60"] = r_goal
    df["rate_assist60"] = r_assist
    df["rate_point60"] = r_point
    toi = num(df, "toi_prior").combine_first(num(df, "toi_r10")).fillna(15.0).clip(0.5, 35.0)
    pp_toi = num(df, "pp_toi_prior").fillna(0.0).clip(lower=0.0)
    pp_toi = np.minimum(pp_toi, toi)
    df["toi_exp"] = toi
    df["pp_toi_exp"] = pp_toi
    df["ev_toi_exp"] = (toi - pp_toi).clip(lower=0.2)
    df["pp_share"] = num(df, "pp_share_prior").fillna(0.2).clip(0.0, 1.0)
    df["pp_toi_frac"] = (pp_toi / toi.clip(lower=0.5)).clip(0.0, 1.0)
    team_ml = num(df, "team_p_ml").fillna(0.5).clip(0.01, 0.99)
    df["team_p_ml"] = team_ml
    df["is_dog"] = (team_ml < 0.5).astype(float)
    tt2 = num(df, "team_trail2_prior10").fillna(0.4)
    ot2 = num(df, "opp_trail2_prior10").fillna(0.4)
    tl2 = num(df, "team_lead2_prior10").fillna(0.4)
    ol2 = num(df, "opp_lead2_prior10").fillna(0.4)
    df["trail_script"] = (tt2 - ot2) + 0.5 * (tl2 - ol2) * -1.0
    close = num(df, "team_close_prior10").fillna(0.35)
    opp_pen = num(df, "opp_pens_prior10").combine_first(num(df, "team_pp_opps_prior10")).fillna(3.45).clip(0.5, 10.0)
    own_pp = num(df, "team_pp_opps_prior10").combine_first(opp_pen).fillna(3.45).clip(0.5, 10.0)
    opp_ppg_a = num(df, "opp_ppg_against_prior10").fillna(0.65).clip(0.05, 3.0)
    opp_sog_a = num(df, "opp_sog_a_prior10").fillna(30.0).clip(10.0, 50.0)
    opp_ca = num(df, "opp_ca_prior10").fillna(60.0).clip(20.0, 100.0)
    team_pens = num(df, "team_pens_prior10").fillna(3.45).clip(0.5, 10.0)
    team_ppg_a = num(df, "team_ppg_against_prior10").fillna(0.65).clip(0.05, 3.0)
    df["opp_pk_xga_prior10"] = (opp_ppg_a / opp_pen).clip(0.03, 0.80)
    df["team_pk_xga_prior10"] = (team_ppg_a / team_pens).clip(0.03, 0.80)
    df["opp_pen_rate_norm"] = (opp_pen / 3.45).clip(0.10, 3.0)
    df["opp_pk_xga_norm"] = (df["opp_pk_xga_prior10"] / 0.19).clip(0.10, 4.0)
    df["pp1_x_opp_pen"] = df["pp_share"] * opp_pen
    df["pp1_x_pp_opps"] = df["pp_share"] * own_pp
    df["pp1_x_trail_script"] = df["pp_share"] * df["trail_script"]
    df["sog_x_trail_script"] = r_sog * df["trail_script"]
    df["goal_x_pp_share"] = r_goal * df["pp_share"]
    df["assist_x_pp_share"] = r_assist * df["pp_share"]
    df["point_x_pp_share"] = r_point * df["pp_share"]
    df["pp_share_x_close"] = df["pp_share"] * close
    df["toi_x_close"] = toi * close
    df["opp_pen_x_trail"] = opp_pen * df["trail_script"]
    df["pp_unit_x_opp_pen"] = num(df, "pp_unit_prior").fillna(1.0) * opp_pen
    df["pp_share_mom"] = df["pp_share"] - num(df, "pp_share_prior3").fillna(df["pp_share"])
    df["score_effect_index"] = df["trail_script"] * (1.0 + df["pp_share"]) + 0.5 * df["is_dog"]
    df["pp_pace_composite"] = df["pp_share"] * (own_pp + opp_pen) / 2.0
    df["team_pp_conv_x_pp"] = num(df, "team_pp_conv_prior10").fillna(0.2) * df["pp_share"]
    df["trail_x_toi"] = df["trail_script"] * toi
    df["opp_pen_x_pp_toi"] = opp_pen * pp_toi
    df["ev_trail_surge"] = df["ev_toi_exp"] * df["trail_script"]
    df["pp_opp_x_close"] = own_pp * close
    # PP1 defenseman quarterback (rank/qb filled in build_player_panel; primitives here)
    pos_d = num(df, "pos_D").fillna(0).clip(0, 1)
    qb = num(df, "pp1d_qb").fillna(0).clip(0, 1)
    share = pos_d * df["pp_share"]
    ptoi = pos_d * pp_toi
    df["pp1d_share"] = share
    df["pp1d_toi"] = ptoi
    df["pp1d_toi_frac"] = pos_d * df["pp_toi_frac"]
    if "pp1d_qb" not in df.columns:
        df["pp1d_qb"] = qb
    if "pp1d_drank" not in df.columns:
        df["pp1d_drank"] = 99.0
    if "pp1d_rel_team" not in df.columns:
        df["pp1d_rel_team"] = pos_d * df["pp_share"].clip(lower=0.05)
    df["pp1d_x_opp_pen"] = share * opp_pen
    df["pp1d_x_opp_pk_xga"] = share * df["opp_pk_xga_prior10"]
    df["pp1d_x_opp_pen_pk"] = share * opp_pen * df["opp_pk_xga_prior10"]
    df["pp1d_x_opp_sog_a"] = share * opp_sog_a
    df["pp1d_x_opp_ca"] = share * opp_ca
    df["pp1d_x_team_pp_conv"] = share * num(df, "team_pp_conv_prior10").fillna(0.2)
    df["pp1d_x_trail_script"] = share * df["trail_script"]
    df["pp1d_x_close"] = share * close
    df["pp1d_toi_x_opp_pen"] = ptoi * opp_pen
    df["pp1d_toi_x_opp_pk"] = ptoi * df["opp_pk_xga_prior10"]
    df["d_assist_x_pp1d_opp_pen"] = pos_d * r_assist * df["pp_share"] * opp_pen
    df["d_point_x_pp1d_opp_pk"] = pos_d * r_point * df["pp_share"] * df["opp_pk_xga_prior10"]
    df["d_sog_x_pp1d_opp_pen_pk"] = pos_d * r_sog * df["pp_share"] * opp_pen * df["opp_pk_xga_prior10"]
    df["pp1d_qb_x_opp_pen"] = qb * opp_pen
    df["pp1d_qb_x_opp_pen_pk"] = qb * opp_pen * df["opp_pk_xga_prior10"]
    df["pp1d_pace_weak"] = share * df["opp_pen_rate_norm"] * num(df, "team_pp_conv_prior10").fillna(0.2).clip(0.05, 0.5)
    df["pp1d_rebound_proxy"] = share * (opp_sog_a / 30.0) * df["opp_pen_rate_norm"]
    df["pp1d_secondary_proxy"] = pos_d * r_assist * df["pp_share"] * df["opp_pen_rate_norm"]
    df["pp1d_pen_streak"] = share * num(df, "pp_share_trend").fillna(0.0) * df["opp_pen_rate_norm"]
    for c in CORE + SCORE_PP + T2735U_NEW + PP1D_OPP_BLOCK + [
            "pp_share", "toi_exp", "pp_toi_exp", "ev_toi_exp", "trail_script", "is_dog",
            "team_p_ml", "rate_sog60", "rate_goal60", "rate_assist60", "rate_point60",
            "pp1d_qb", "pp1d_drank", "pp1d_rel_team"]:
        df[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else np.nan
    return df


def add_pp1d_derived(df):
    """Recompute PP1-D interactions after team-rank pp1d_qb/rel fields are set."""
    df = df.copy()
    pp_share = num(df, "pp_share").fillna(num(df, "pp_share_prior")).fillna(0.2).clip(0, 1)
    df["pp_share"] = pp_share
    toi = num(df, "toi_exp").fillna(num(df, "toi_prior")).fillna(15.0).clip(0.5, 35.0)
    df["toi_exp"] = toi
    pp_toi = num(df, "pp_toi_exp").fillna(num(df, "pp_toi_prior")).fillna(0.0).clip(lower=0.0)
    df["pp_toi_exp"] = pp_toi
    pp_toi_frac = num(df, "pp_toi_frac").fillna((pp_toi / toi.clip(lower=0.5)).clip(0, 1))
    df["pp_toi_frac"] = pp_toi_frac
    pos_d = num(df, "pos_D").fillna(0).clip(0, 1)
    qb = num(df, "pp1d_qb").fillna(0).clip(0, 1)
    df["pp1d_qb"] = qb
    df["pp1d_share"] = pos_d * pp_share
    df["pp1d_toi"] = pos_d * pp_toi
    df["pp1d_toi_frac"] = pos_d * pp_toi_frac
    opp_pen = num(df, "opp_pens_prior10").fillna(3.45).clip(0.5, 10.0)
    opp_pk = num(df, "opp_pk_xga_prior10")
    if opp_pk.notna().sum() == 0:
        opp_ppg_a = num(df, "opp_ppg_against_prior10").fillna(0.65).clip(0.05, 3.0)
        opp_pk = (opp_ppg_a / opp_pen).clip(0.03, 0.80)
    opp_pk = opp_pk.fillna(0.19).clip(0.03, 0.80)
    df["opp_pk_xga_prior10"] = opp_pk
    df["opp_pen_rate_norm"] = (opp_pen / 3.45).clip(0.10, 3.0)
    df["opp_pk_xga_norm"] = (opp_pk / 0.19).clip(0.10, 4.0)
    share = df["pp1d_share"]
    ptoi = df["pp1d_toi"]
    r_sog = num(df, "rate_sog60").fillna(num(df, "sog_rate60_prior")).fillna(6.0)
    r_assist = num(df, "rate_assist60").fillna(num(df, "assist_rate60_prior")).fillna(0.8)
    r_point = num(df, "rate_point60").fillna(num(df, "point_rate60_prior")).fillna(1.5)
    opp_sog_a = num(df, "opp_sog_a_prior10").fillna(30.0).clip(10.0, 50.0)
    opp_ca = num(df, "opp_ca_prior10").fillna(60.0).clip(20.0, 100.0)
    close = num(df, "team_close_prior10").fillna(0.35)
    trail = num(df, "trail_script").fillna(0.0)
    df["pp1d_qb_x_pp_share"] = qb * pp_share
    df["pp1d_x_opp_pen"] = share * opp_pen
    df["pp1d_x_opp_pk_xga"] = share * opp_pk
    df["pp1d_x_opp_pen_pk"] = share * opp_pen * opp_pk
    df["pp1d_x_opp_sog_a"] = share * opp_sog_a
    df["pp1d_x_opp_ca"] = share * opp_ca
    df["pp1d_x_team_pp_conv"] = share * num(df, "team_pp_conv_prior10").fillna(0.2)
    df["pp1d_x_trail_script"] = share * trail
    df["pp1d_x_close"] = share * close
    df["pp1d_toi_x_opp_pen"] = ptoi * opp_pen
    df["pp1d_toi_x_opp_pk"] = ptoi * opp_pk
    df["d_assist_x_pp1d_opp_pen"] = pos_d * r_assist * pp_share * opp_pen
    df["d_point_x_pp1d_opp_pk"] = pos_d * r_point * pp_share * opp_pk
    df["d_sog_x_pp1d_opp_pen_pk"] = pos_d * r_sog * pp_share * opp_pen * opp_pk
    df["pp1d_qb_x_opp_pen"] = qb * opp_pen
    df["pp1d_qb_x_opp_pen_pk"] = qb * opp_pen * opp_pk
    df["pp1d_pace_weak"] = share * (opp_pen / 3.45).clip(0.10, 3.0) * num(df, "team_pp_conv_prior10").fillna(0.2).clip(0.05, 0.5)
    df["pp1d_rebound_proxy"] = share * (opp_sog_a / 30.0) * (opp_pen / 3.45).clip(0.10, 3.0)
    df["pp1d_secondary_proxy"] = pos_d * r_assist * pp_share * (opp_pen / 3.45).clip(0.10, 3.0)
    df["pp1d_pen_streak"] = share * num(df, "pp_share_trend").fillna(0.0) * (opp_pen / 3.45).clip(0.10, 3.0)
    for c in T2735U_NEW + PP1D_OPP_BLOCK + ["pp1d_qb", "pp1d_drank", "pp1d_rel_team", "opp_pk_xga_prior10", "opp_pen_rate_norm", "opp_pk_xga_norm"]:
        df[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else np.nan
    return df

def build_player_panel(box_player, team_all, base_consts):
    ds = pd.read_parquet(DATASET_PATH)
    keep = ["gid", "pid", "name", "team", "opp", "date", "start_dt", "season", "pos_D",
            "home", "y_goals", "y_assists", "y_points", "y_sog", "cur_toi", "cur_pp_toi",
            "icf", "iff", "on_cf", "on_ca", "close_p_ml", "close_tot"] + \
           [c for c in PRIOR_COLS if c in ds.columns]
    for c in keep:
        if c not in ds.columns:
            ds[c] = np.nan
    ds = ds[keep].copy()
    ds["gid"] = ds["gid"].astype(str)
    ds["pid"] = ds["pid"].astype(str)
    ds["season"] = ds["season"].astype(str)
    ds["team"] = ds["team"].map(norm_team)
    ds["opp"] = ds["opp"].map(norm_team)
    ds["name"] = ds["name"].fillna("").astype(str)
    ds["start_dt"] = pd.to_datetime(ds["start_dt"], utc=True, errors="coerce")
    ds["slate_date"] = to_et_date(ds["start_dt"]).fillna(ds["date"].astype(str))
    ds["home"] = pd.to_numeric(ds["home"], errors="coerce").fillna(0).astype(int)
    ds["pos_D"] = pd.to_numeric(ds["pos_D"], errors="coerce").fillna(0).astype(int)
    ds = ds.drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)

    bp = box_player.copy()
    bp["gid"] = bp["gid"].astype(str)
    bp["pid"] = bp["pid"].astype(str)
    bp["season"] = bp["season"].astype(str)
    bp["team"] = bp["team"].map(norm_team)
    bp["opp"] = bp["opp"].map(norm_team)
    bp["start_dt"] = pd.to_datetime(bp["start_dt"], utc=True, errors="coerce")
    bp["slate_date"] = to_et_date(bp["start_dt"])
    bp["date"] = bp["slate_date"]
    for c in keep:
        if c not in bp.columns:
            bp[c] = np.nan
    bp = bp[keep].copy()
    have = set(zip(ds["gid"], ds["pid"]))
    bp_add = bp[[(g, p) not in have for g, p in zip(bp["gid"], bp["pid"])]].copy()
    pf = pd.concat([ds, bp_add], ignore_index=True)
    pf["name"] = pf["name"].fillna("").astype(str)
    pf["start_dt"] = pd.to_datetime(pf["start_dt"], utc=True, errors="coerce")
    pf["slate_date"] = to_et_date(pf["start_dt"]).fillna(pf["date"].astype(str))
    pf["home"] = pd.to_numeric(pf["home"], errors="coerce").fillna(0).astype(int)
    pf["pos_D"] = pd.to_numeric(pf["pos_D"], errors="coerce").fillna(0).astype(int)
    pf = pf.sort_values(["pid", "start_dt", "gid"]).reset_index(drop=True)

    g = pf.groupby("pid", sort=False)
    for c in PRIOR_COLS:
        pf[c] = pd.to_numeric(pf[c], errors="coerce")
        pf[c] = g[c].ffill()
    pf["n_prior"] = g.cumcount().astype(float)
    pf["_toi"] = pd.to_numeric(pf["cur_toi"], errors="coerce").clip(lower=0).fillna(0.0)
    pf["_goals"] = pd.to_numeric(pf["y_goals"], errors="coerce").fillna(0.0)
    pf["_assists"] = pd.to_numeric(pf["y_assists"], errors="coerce").fillna(0.0)
    pf["_points"] = pd.to_numeric(pf["y_points"], errors="coerce").fillna(0.0)
    pf["_sog"] = pd.to_numeric(pf["y_sog"], errors="coerce").fillna(0.0)
    pf["_pp_toi"] = pd.to_numeric(pf["cur_pp_toi"], errors="coerce").fillna(np.nan)
    for c, src in [("_icf", "icf"), ("_iff", "iff"), ("_on_cf", "on_cf"), ("_on_ca", "on_ca")]:
        pf[c] = pd.to_numeric(pf[src], errors="coerce")
    g = pf.groupby("pid", sort=False)
    base_map = {"icf": "_icf", "iff": "_iff", "sog": "_sog", "goals": "_goals",
                "assists": "_assists", "points": "_points", "on_cf": "_on_cf",
                "on_ca": "_on_ca"}
    for w in (5, 10, 20):
        pf[f"_toi_w{w}"] = g["_toi"].transform(
            lambda s: s.shift(1).rolling(w, min_periods=1).sum())
        for name, src in base_map.items():
            pf[f"_{name}_w{w}"] = g[src].transform(
                lambda s: s.shift(1).rolling(w, min_periods=1).sum())
    name_map = {"icf": "icf60", "iff": "iff60", "sog": "sog60", "goals": "goals60",
                "assists": "assists60", "points": "points60", "on_cf": "oncf60",
                "on_ca": "onca60"}
    toi_w = {w: pf[f"_toi_w{w}"].replace(0.0, np.nan) for w in (5, 10, 20)}
    for w in (5, 10, 20):
        for name in base_map:
            out = f"{name_map[name]}_{w}"
            pf[out] = pd.to_numeric(60.0 * pf[f"_{name}_w{w}"] / toi_w[w], errors="coerce").clip(-5.0, 60.0)
    oncf10 = pd.to_numeric(pf["_on_cf_w10"], errors="coerce")
    onca10 = pd.to_numeric(pf["_on_ca_w10"], errors="coerce")
    denom = oncf10 + onca10
    pf["cf_share_10"] = np.where(denom > 0, oncf10 / denom, np.nan)
    icf10 = pd.to_numeric(pf["_icf_w10"], errors="coerce")
    iff10 = pd.to_numeric(pf["_iff_w10"], errors="coerce")
    pf["iff_share_10"] = np.where(icf10 > 0, np.clip(iff10 / icf10, 0.0, 1.0), np.nan)
    pf["toi_r10"] = pf["_toi_w10"] / 10.0
    pf["toi_trend"] = pd.to_numeric(pf.get("toi_trend"), errors="coerce").combine_first(
        pf["_toi_w5"] / 5.0 - pf["_toi_w20"] / 20.0)
    pf["pp_share_trend"] = pd.to_numeric(pf.get("pp_share_trend"), errors="coerce")

    # team own features + opponent features
    team_keep = ["gid", "team"] + TEAM_PRIOR_COLS
    tf = team_all[team_keep].drop_duplicates(["gid", "team"]).copy()
    pf["gid"] = pf["gid"].astype(str)
    pf = pf.merge(tf, on=["gid", "team"], how="left")
    to = team_all[["gid", "team"] + TEAM_PRIOR_COLS].drop_duplicates(["gid", "team"]).copy()
    to.columns = ["gid", "opp"] + [c.replace("team_", "opp_", 1) for c in TEAM_PRIOR_COLS]
    pf = pf.merge(to, on=["gid", "opp"], how="left")
    # rename opponent pens to expected opponent minor penalties
    if "opp_pens_prior10" in pf.columns:
        pf["opp_pens_prior10"] = pd.to_numeric(pf["opp_pens_prior10"], errors="coerce")
    fallbacks = {
        "team_sog_f_prior10": base_consts["sog"], "team_sog_a_prior10": base_consts["sog"],
        "team_cf_prior10": base_consts["ca"], "team_ca_prior10": base_consts["ca"],
        "team_pp_opps_prior10": base_consts["pens"], "team_pens_prior10": base_consts["pens"],
        "team_ppg_for_prior10": base_consts["ppg_for"], "team_ppg_against_prior10": base_consts["ppg_for"],
        "team_gf_prior10": base_consts["gf"], "team_ga_prior10": base_consts["gf"],
        "team_pp_conv_prior10": 0.2, "team_trail2_prior10": base_consts["trail2"],
        "team_lead2_prior10": base_consts["lead2"], "team_trail2_prior20": base_consts["trail2"],
        "team_lead2_prior20": base_consts["lead2"], "team_close_prior10": base_consts["close"],
        "team_pull_prior10": base_consts["pull"], "team_en_gf_prior10": 0.0,
        "team_en_ga_prior10": 0.0,
        "opp_sog_f_prior10": base_consts["sog"], "opp_sog_a_prior10": base_consts["sog"],
        "opp_cf_prior10": base_consts["ca"], "opp_ca_prior10": base_consts["ca"],
        "opp_pp_opps_prior10": base_consts["pens"], "opp_pens_prior10": base_consts["pens"],
        "opp_ppg_for_prior10": base_consts["ppg_for"], "opp_ppg_against_prior10": base_consts["ppg_for"],
        "opp_gf_prior10": base_consts["gf"], "opp_ga_prior10": base_consts["gf"],
        "opp_pp_conv_prior10": 0.2, "opp_trail2_prior10": base_consts["trail2"],
        "opp_lead2_prior10": base_consts["lead2"], "opp_trail2_prior20": base_consts["trail2"],
        "opp_lead2_prior20": base_consts["lead2"], "opp_close_prior10": base_consts["close"],
        "opp_pull_prior10": base_consts["pull"], "opp_en_gf_prior10": 0.0,
        "opp_en_ga_prior10": 0.0,
    }
    for c, fb in fallbacks.items():
        if c not in pf.columns:
            pf[c] = fb
        pf[c] = pd.to_numeric(pf[c], errors="coerce").fillna(fb)
    pf["team_p_ml"] = pd.to_numeric(pf.get("close_p_ml"), errors="coerce")
    pf["team_p_ml"] = pf["team_p_ml"].fillna(0.5).clip(0.01, 0.99)
    pf["close_tot"] = pd.to_numeric(pf.get("close_tot"), errors="coerce").fillna(6.5)
    pf = add_decomp_features(pf)
    _raw_pp = pd.to_numeric(pf.get("pp_share_prior"), errors="coerce").fillna(0.0)
    _dmask = pd.to_numeric(pf["pos_D"], errors="coerce").fillna(0).astype(int) == 1
    _grp = [pf["gid"].astype(str), pf["team"].astype(str)]
    _dmax = _raw_pp.where(_dmask).groupby(_grp).transform("max").fillna(0.0)
    _drank = _raw_pp.where(_dmask).groupby(_grp).rank(method="min", ascending=False)
    pf["pp1d_drank"] = np.where(_dmask, _drank.fillna(99), 99).astype(int)
    pf["pp1d_qb"] = (_dmask & (pf["pp1d_drank"] <= 1) & (_raw_pp >= 0.30)).astype(float)
    pf["pp1d_rel_team"] = np.where(_dmask, _raw_pp / _dmax.clip(lower=0.05), 0.0).clip(0.0, 2.0)
    pf = add_pp1d_derived(pf)
    audit = {
        "dataset_rows": int(len(ds)),
        "box_player_rows": int(len(box_player)),
        "box_player_rows_added": int(len(bp_add)),
        "panel_rows": int(len(pf)),
        "season_counts": {str(k): int(v) for k, v in pf.groupby("season").size().items()},
    }
    return pf, audit


# ---------------------------------------------------------------------------
# Historical real-vig legs (2023-24..2025-26)
# ---------------------------------------------------------------------------
def load_hist_legs(pf):
    c = pd.read_parquet(CONTRACTS_PATH)
    c["gid"] = c["gid"].astype(str)
    c["pid"] = c["pid"].astype(str)
    c["stat"] = c["stat"].astype(str)
    c = c[(c["join_ok"] == True) & (c["outcome_match"] == True)].copy()
    c = c[c["season"].astype(str).isin(ALL_HIST_SEASONS)].copy()
    audit = {"contracts_rows_23_26": int(len(c))}
    gmap = pf[["gid", "slate_date"]].drop_duplicates("gid")
    c = c.drop(columns=["date"], errors="ignore").merge(gmap, on="gid", how="left")
    c["slate_date"] = c["slate_date"].astype(str)
    mmdd = c["slate_date"].str.slice(5, 10)
    n_nov = int(mmdd.isin(BAD_MMDD).sum())
    c = c[~mmdd.isin(BAD_MMDD)].copy()
    audit["nov_28_29_excluded"] = n_nov
    n_lt2 = int((c["books"] < 2).sum())
    c = c[c["books"] >= 2].copy()
    audit["books_lt2_excluded"] = n_lt2
    c["ask_yes"] = 1.0 / pd.to_numeric(c["over_decimal"], errors="coerce")
    c["ask_no"] = 1.0 / pd.to_numeric(c["under_decimal"], errors="coerce")
    c["fair_yes"] = pd.to_numeric(c["market_p"], errors="coerce")
    c["fair_no"] = 1.0 - c["fair_yes"]
    c["vig"] = c["ask_yes"] + c["ask_no"] - 1.0
    valid = (
        c["ask_yes"].between(0.01, 0.99) & c["ask_no"].between(0.01, 0.99) &
        c["vig"].between(-0.02, 0.12) &
        (c["ask_yes"] - c["fair_yes"]).between(-0.03, 0.08) &
        (c["ask_no"] - c["fair_no"]).between(-0.03, 0.08) &
        c["fair_yes"].between(0.005, 0.995)
    )
    audit["ask_vig_fair_excluded"] = int((~valid).sum())
    audit["translated_main_fair_rows_used"] = 0
    audit["price_source"] = ("real-vig multi-book sportsbook consensus "
                             "(over_decimal/under_decimal include vig; market_p is proportional de-vig fair)")
    c = c[valid].copy()
    pcols = ["gid", "pid", "team", "opp", "pos_D", "home"] + PRIOR_COLS + ALL_FEATURES + ["n_prior", "toi_r10", "pp_share"]
    pcols = [x for x in dict.fromkeys(pcols) if x in pf.columns]
    psub = pf[pcols].drop_duplicates(["gid", "pid"]).copy()
    c = c.merge(psub, on=["gid", "pid"], how="left", suffixes=("", "_pf"))
    c["line"] = pd.to_numeric(c["line"], errors="coerce")
    c["pos_D"] = pd.to_numeric(c["pos_D"], errors="coerce").fillna(0).astype(int)
    c["home"] = pd.to_numeric(c["home"], errors="coerce").fillna(0).astype(int)
    c["y"] = pd.to_numeric(c["y"], errors="coerce")
    c = c[np.isfinite(c["y"])].copy()
    c = add_decomp_features(c)
    c["band"] = "other"
    c.loc[(c["ask_yes"] >= 0.35) & (c["ask_yes"] <= 0.65), "band"] = "35_70"
    c["is_pts"] = (c["stat"] == "points").astype(float)
    audit["rows_by_season_stat_band"] = {}
    for (sea, st), grp in c.groupby(["season", "stat"]):
        audit["rows_by_season_stat_band"][f"{sea}|{st}"] = {
            "n": int(len(grp)),
            "35_70": int((grp["band"] == "35_70").sum()),
        }
    audit["after_filters_rows"] = int(len(c))
    audit["band_counts"] = {str(k): int(v) for k, v in c["band"].value_counts().items()}
    audit["stat_counts"] = {str(k): int(v) for k, v in c["stat"].value_counts().items()}
    log(f"Historical contracts filtered: {len(c):,} rows; bands={audit['band_counts']}")
    return c.reset_index(drop=True), audit


# ---------------------------------------------------------------------------
# F3 Dec-2026 real Kalshi coverage + KXNHLPTS legs
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    rc = {"yes": 0, "no": 0, "other": 0}
    for line in open(RESULTS_PATH):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if not isinstance(r, dict) or not r.get("ticker"):
            continue
        rr = str(r.get("result", "")).lower()
        if rr in ("yes", "no") and str(r.get("status", "")).lower() == "finalized":
            res[str(r["ticker"])] = 1 if rr == "yes" else 0
            rc[rr] += 1
        else:
            rc["other"] += 1
    return res, rc


def audit_odds_hist_readonly():
    out = {"path": "data/odds_hist.db", "opened_mode": "ro", "writes": 0}
    p = os.path.join(ROOT, "data", "odds_hist.db")
    if not os.path.exists(p):
        out["available"] = False
        return out
    try:
        con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        try:
            r = con.execute(
                "SELECT count(*), count(DISTINCT book), min(commence_time), max(commence_time) "
                "FROM prop_lines WHERE sport='icehockey_nhl'").fetchone()
            mk = con.execute(
                "SELECT market, count(*) FROM prop_lines WHERE sport='icehockey_nhl' "
                "GROUP BY 1 ORDER BY 2 DESC").fetchall()
            out.update({
                "available": True,
                "nhl_prop_rows": int(r[0] or 0),
                "nhl_books": int(r[1] or 0),
                "nhl_min_commence_utc": str(r[2]) if r[2] is not None else None,
                "nhl_max_commence_utc": str(r[3]) if r[3] is not None else None,
                "nhl_markets": {str(a): int(b) for a, b in mk},
            })
        finally:
            con.close()
    except Exception as e:
        out["error"] = str(e)
    return out


def global_f3_coverage(res_df):
    con = duckdb.connect()
    con.register("res", res_df)
    q = f"""
      WITH qq AS (
        SELECT q.ticker, q.side, q.sport, q.series,
               CAST(q.game_start_utc AS TIMESTAMPTZ) gst,
               q.pregame, q.ask_valid, q.minutes_to_tip
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true) q
        JOIN res USING(ticker)
        WHERE q.side IN ('yes','no') AND q.pregame AND q.ask_valid
          AND q.minutes_to_tip > 5 AND q.game_start_utc IS NOT NULL
      ), qe AS (
        SELECT *, (gst AT TIME ZONE 'America/New_York')::DATE etd FROM qq
      ), decq AS (
        SELECT * FROM qe WHERE etd BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
           AND strftime(etd, '%m-%d') NOT IN ('11-28','11-29')
      )
      SELECT count(*) rows,
             count(DISTINCT ticker || '|' || side) ticker_sides,
             count(DISTINCT etd) n_dates,
             min(etd) dmin, max(etd) dmax
      FROM decq
    """
    r = con.execute(q).fetchone()
    series = con.execute(f"""
        SELECT q.series, count(*) rows, count(DISTINCT q.ticker) tickers
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true) q
        JOIN res USING(ticker)
        WHERE q.series IN ('KXNHLPTS','KXNHLSOG')
        GROUP BY 1 ORDER BY 2 DESC
    """).fetchall()
    nhl_series = con.execute(f"""
        SELECT q.series, count(*) rows, count(DISTINCT q.ticker) tickers
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true) q
        WHERE q.sport = 'NHL'
        GROUP BY 1 ORDER BY 2 DESC
    """).fetchall()
    con.close()
    return {
        "quote_time_log_dec_rows_joined": int(r[0] or 0),
        "quote_time_log_dec_ticker_sides": int(r[1] or 0),
        "quote_time_log_dec_et_dates": int(r[2] or 0),
        "quote_time_log_dec_min": str(r[3]) if r[3] is not None else None,
        "quote_time_log_dec_max": str(r[4]) if r[4] is not None else None,
        "series_joined_counts": {str(a): {"rows": int(b), "tickers": int(c)} for a, b, c in series},
        "nhl_quote_series": {str(a): {"rows": int(b), "tickers": int(c)} for a, b, c in nhl_series},
    }


def results_dec_audit():
    dates = []
    tickers = set()
    n_dec = 0
    for line in open(RESULTS_PATH):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if not isinstance(r, dict):
            continue
        if str(r.get("result", "")).lower() not in ("yes", "no"):
            continue
        ts = r.get("settled") or r.get("fetched_at")
        try:
            dt = pd.to_datetime(ts, utc=True)
            if pd.isna(dt):
                continue
            d = dt.tz_convert(ET).strftime("%Y-%m-%d")
        except Exception:
            continue
        if d >= "2026-12-01" and d <= "2026-12-31":
            n_dec += 1
            dates.append(d)
            tickers.add(str(r.get("ticker")))
    return {"results_dec_rows": int(n_dec), "results_dec_tickers": int(len(tickers)),
            "results_dec_et_dates": int(len(set(dates))),
            "results_dec_et_min": min(dates) if dates else None,
            "results_dec_et_max": max(dates) if dates else None}


def _kalshi_quote_query(series_list, limit_spot=60):
    con = duckdb.connect()
    sl = ",".join([f"'{s}'" for s in series_list])
    q = f"""
      WITH qq AS (
        SELECT q.ticker, q.series, q.side, q.line, q.player, q.team,
               q.game_key, q.game_id, q.yes_sub_title,
               CAST(q.snapshot_ts_utc AS TIMESTAMPTZ) snap_ts,
               CAST(q.game_start_utc AS TIMESTAMPTZ) gst,
               (CAST(q.game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE etd,
               q.minutes_to_tip, q.yes_bid, q.yes_ask, q.no_bid, q.no_ask,
               q.bid, q.ask, (q.ask - q.bid) AS spread,
               q.pregame, q.ask_valid,
               ROW_NUMBER() OVER (
                 PARTITION BY q.ticker, q.side
                 ORDER BY abs(q.minutes_to_tip - {limit_spot}), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)
               ) rn
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true) q
        WHERE q.series IN ({sl}) AND q.side IN ('yes','no')
          AND q.pregame AND q.ask_valid
          AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
          AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
          AND q.minutes_to_tip > 5 AND q.minutes_to_tip < 400
          AND q.game_start_utc IS NOT NULL
      )
      SELECT * EXCLUDE (rn) FROM qq
      WHERE rn = 1 AND etd BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
        AND strftime(etd, '%m-%d') NOT IN ('11-28','11-29')
    """
    dw = con.execute(q).fetchdf()
    con.close()
    return dw


def load_kalshi_game_map(box_team):
    bg = box_team.copy()
    bg["gid"] = bg["gid"].astype(str)
    bg["team"] = bg["team"].map(norm_team)
    bg["opp"] = bg["opp"].map(norm_team)
    home_rows = bg[pd.to_numeric(bg["home"], errors="coerce") == 1][
        ["gid", "slate_date", "team", "opp", "gf", "ga"]].copy()
    home_rows = home_rows.rename(columns={"team": "home_team", "opp": "away_team",
                                          "gf": "home_score", "ga": "away_score"})
    home_rows = home_rows.drop_duplicates("gid")
    date_code = pd.to_datetime(home_rows["slate_date"], errors="coerce").dt.strftime("%y%b%d").str.upper()
    keys = {}
    for r, dc in zip(home_rows.itertuples(index=False), date_code):
        ha = BOX_TO_KALSHI_TEAM.get(r.home_team, r.home_team)
        aa = BOX_TO_KALSHI_TEAM.get(r.away_team, r.away_team)
        keys[(str(dc), aa + ha)] = r.gid
        keys[(str(dc), ha + aa)] = r.gid
    try:
        dw = _kalshi_quote_query(["KXNHLGAME"], limit_spot=60)
    except Exception:
        dw = pd.DataFrame()
    if len(dw) == 0:
        return pd.DataFrame(columns=["gid", "team", "opp", "home", "slate_date", "team_p_ml_k"])
    yes = dw[dw["side"] == "yes"].copy()
    nos = dw[dw["side"] == "no"][["ticker", "yes_bid", "yes_ask", "no_bid", "no_ask",
                                         "bid", "ask", "spread"]].copy()
    nos.columns = ["ticker", "yes_bid_n", "yes_ask_n", "no_bid_n", "no_ask_n",
                   "bid_n", "ask_n", "spread_n"]
    yes = yes.merge(nos, on="ticker", how="inner")
    yes = yes[(pd.to_numeric(yes["spread_n"], errors="coerce") <= SPREAD_MAX + 1e-9)].copy()
    yes["etd"] = pd.to_datetime(yes["etd"], errors="coerce").dt.strftime("%Y-%m-%d")
    yes["team_code"] = yes["ticker"].astype(str).str.split("-").str[-1].str.upper()
    yes["team_box"] = yes["team_code"].map(lambda x: KALSHI_TEAM_TO_BOX.get(x, x))
    yes["date_code"] = pd.to_datetime(yes["etd"], errors="coerce").dt.strftime("%y%b%d").str.upper()
    yes["seg"] = yes["game_key"].astype(str).str.split("|").str[-1]
    yes["seg_rest"] = yes["seg"].str[7:]
    yes["gid"] = [keys.get((str(dc), str(rest))) for dc, rest in zip(yes["date_code"], yes["seg_rest"])]
    matched = yes[yes["gid"].notna()].copy()
    matched["p_raw"] = (pd.to_numeric(matched["yes_bid"], errors="coerce") +
                        pd.to_numeric(matched["yes_ask"], errors="coerce")) / 2.0
    gsum = matched.groupby(["gid", "game_key"])["p_raw"].transform("sum").clip(lower=1e-6)
    matched["team_p_ml_k"] = matched["p_raw"] / gsum
    matched = matched.merge(home_rows[["gid", "home_team", "away_team"]], on="gid", how="left")
    matched["home"] = (matched["team_box"] == matched["home_team"]).astype(int)
    matched["opp_box"] = np.where(matched["home"] == 1, matched["away_team"], matched["home_team"])
    team_map = matched[["gid", "team_box", "opp_box", "home", "etd", "team_p_ml_k"]].copy()
    team_map = team_map.rename(columns={"team_box": "team", "opp_box": "opp", "etd": "slate_date"})
    return team_map.drop_duplicates(["gid", "team"]).reset_index(drop=True)


def load_f3_legs(pf, box_player, kalshi_team_map, res_map, global_cov, res_audit):
    con = duckdb.connect()
    rd = pd.DataFrame({"ticker": list(res_map.keys()), "y": list(res_map.values())})
    con.register("res", rd)
    q = f"""
      WITH qq AS (
        SELECT q.ticker, q.series, q.side, q.line, q.player, q.team,
               q.game_key, q.game_id,
               CAST(q.snapshot_ts_utc AS TIMESTAMPTZ) snap_ts,
               CAST(q.game_start_utc AS TIMESTAMPTZ) gst,
               (CAST(q.game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE etd,
               q.minutes_to_tip, q.yes_bid, q.yes_ask, q.no_bid, q.no_ask,
               q.bid, q.ask, (q.ask - q.bid) AS spread,
               q.pregame, q.ask_valid, res.y,
               ROW_NUMBER() OVER (
                 PARTITION BY q.ticker, q.side
                 ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)
               ) rn
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true) q
        JOIN res USING(ticker)
        WHERE q.series = 'KXNHLPTS' AND q.side IN ('yes','no')
          AND q.pregame AND q.ask_valid
          AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
          AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
          AND q.minutes_to_tip > 5 AND q.minutes_to_tip < 400
          AND q.game_start_utc IS NOT NULL
      )
      SELECT * EXCLUDE (rn) FROM qq
      WHERE rn = 1 AND etd BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
        AND strftime(etd, '%m-%d') NOT IN ('11-28','11-29')
    """
    dw = con.execute(q).fetchdf()
    con.close()
    audit = {
        "entry_rows_side": int(len(dw)),
        "entry_tickers": int(dw["ticker"].nunique()) if len(dw) else 0,
        "entry_et_dates": int(dw["etd"].nunique()) if len(dw) else 0,
        "kxnhl_sog_f3_series_rows": int((global_cov.get("series_joined_counts", {}).get("KXNHLSOG", {}) or {}).get("rows", 0)),
        "kxnhl_sog_f3_available": bool((global_cov.get("series_joined_counts", {}).get("KXNHLSOG", {}) or {}).get("rows", 0) > 0),
    }
    if len(dw) == 0:
        return pd.DataFrame(), audit
    ydf = dw[dw["side"] == "yes"].copy()
    ndf = dw[dw["side"] == "no"][["ticker", "yes_bid", "yes_ask", "no_bid", "no_ask", "y", "bid", "ask"]].copy()
    ndf.columns = ["ticker", "yes_bid_n", "yes_ask_n", "no_bid_n", "no_ask_n", "y_n", "bid_n", "ask_n"]
    v = ydf.merge(ndf, on="ticker", how="inner")
    v = v.dropna(subset=["yes_bid_n", "yes_ask_n", "no_bid_n", "no_ask_n"]).copy()
    v["yes_bid"] = pd.to_numeric(v["yes_bid_n"], errors="coerce")
    v["yes_ask"] = pd.to_numeric(v["yes_ask_n"], errors="coerce")
    v["no_bid"] = pd.to_numeric(v["no_bid_n"], errors="coerce")
    v["no_ask"] = pd.to_numeric(v["no_ask_n"], errors="coerce")
    v["y"] = pd.to_numeric(v["y"], errors="coerce")
    v = v[np.isfinite(v["y"])].copy()
    v["etd"] = pd.to_datetime(v["etd"], errors="coerce").dt.strftime("%Y-%m-%d")
    audit["paired_tickers_after_both_sides"] = int(len(v))
    audit["paired_dates"] = int(v["etd"].nunique()) if len(v) else 0
    keys = {}
    collisions = 0
    for r in box_player.itertuples(index=False):
        last, ini = name_key(r.name)
        if not last:
            continue
        k = (str(r.slate_date), norm_team(r.team), last, ini)
        if k in keys:
            collisions += 1
            continue
        keys[k] = r
    recs = []
    for r in v.itertuples(index=False):
        last, ini = name_key(r.player)
        rec = keys.get((str(r.etd), norm_team(r.team), last, ini)) if last else None
        recs.append(rec)
    v["box_match"] = [rec is not None for rec in recs]
    v["gid"] = [str(rec.gid) if rec is not None else None for rec in recs]
    v["pid"] = [str(rec.pid) if rec is not None else None for rec in recs]
    v["team_box"] = [norm_team(rec.team) if rec is not None else None for rec in recs]
    v["opp_box"] = [norm_team(rec.opp) if rec is not None else None for rec in recs]
    v["home_box"] = [int(rec.home) if rec is not None else 0 for rec in recs]
    v["pos_D_box"] = [int(rec.pos_D) if rec is not None else 0 for rec in recs]
    v["box_points"] = [float(rec.y_points) if rec is not None else np.nan for rec in recs]
    v["box_toi"] = [float(rec.cur_toi) if rec is not None else np.nan for rec in recs]
    v["y_box_yes"] = (v["box_points"] > pd.to_numeric(v["line"], errors="coerce")).astype(float)
    bin_match = v[v["box_match"]].copy()
    agree = (bin_match["y_box_yes"] == bin_match["y"]).mean() if len(bin_match) else None
    audit["binary_finalized_tickers"] = int(len(v))
    audit["box_matched_tickers"] = int(v["box_match"].sum())
    audit["dnp_or_unmatched_excluded"] = int((~v["box_match"]).sum())
    audit["box_name_key_collisions"] = int(collisions)
    audit["box_outcome_agreement"] = safe(agree)
    audit["settled_dates"] = sorted(v.loc[v["box_match"], "etd"].astype(str).unique().tolist())

    legs = v[v["box_match"]].copy()
    legs["date"] = legs["etd"].astype(str)
    legs["team"] = legs["team_box"]
    legs["opp"] = legs["opp_box"]
    legs["home"] = legs["home_box"]
    legs["pos_D"] = legs["pos_D_box"]
    legs["ask"] = pd.to_numeric(legs["yes_ask"], errors="coerce")
    legs["bid"] = pd.to_numeric(legs["yes_bid"], errors="coerce")
    legs["fair"] = (legs["ask"] + legs["bid"]) / 2.0
    legs["ask_no"] = pd.to_numeric(legs["no_ask"], errors="coerce")
    legs["bid_no"] = pd.to_numeric(legs["no_bid"], errors="coerce")
    legs["spread"] = legs["ask"] - legs["bid"]
    legs["spread_no"] = legs["ask_no"] - legs["bid_no"]
    legs = legs[(legs["ask"] > 0) & (legs["ask"] < 1) & (legs["spread"] <= SPREAD_MAX + 1e-9)]
    legs = legs[(legs["spread_no"] <= SPREAD_MAX + 1e-9) & (legs["spread_no"] >= -1e-9)]
    legs["line"] = pd.to_numeric(legs["line"], errors="coerce")
    legs["stat"] = "points"
    legs["side"] = "YES"
    legs["band"] = "other"
    legs.loc[(legs["ask"] >= 0.35) & (legs["ask"] <= 0.65), "band"] = "35_70"
    pcols = [c for c in pf.columns if c not in ("gid", "pid", "team", "opp", "home", "pos_D",
                                                "name", "date", "start_dt", "slate_date", "season")]
    ps = pf[["gid", "pid"] + pcols].drop_duplicates(["gid", "pid"]).copy()
    legs["gid"] = legs["gid"].astype(str)
    legs["pid"] = legs["pid"].astype(str)
    legs = legs.merge(ps, on=["gid", "pid"], how="left", suffixes=("", "_pf"))
    miss = legs["n_prior"].isna() if "n_prior" in legs else np.ones(len(legs), bool)
    if miss.any():
        pf2 = pf[["pid", "slate_date"] + pcols].copy().sort_values(["pid", "slate_date"])
        for i in legs.index[miss]:
            pid_i = legs.at[i, "pid"]
            d_i = str(legs.at[i, "date"])
            subp = pf2[(pf2["pid"] == pid_i) & (pf2["slate_date"].astype(str) < d_i)]
            if len(subp):
                row = subp.iloc[-1]
                for c in pcols:
                    legs.at[i, c] = row[c]
    legs["gid"] = legs["gid"].astype(str)
    if len(kalshi_team_map):
        km = kalshi_team_map.rename(columns={"team_p_ml_k": "team_p_ml_k"})
        legs = legs.merge(km[["gid", "team", "team_p_ml_k"]].drop_duplicates(["gid", "team"]),
                          on=["gid", "team"], how="left", suffixes=("", "_km"))
        if "team_p_ml_k" in legs.columns:
            legs["team_p_ml"] = pd.to_numeric(legs["team_p_ml_k"], errors="coerce").fillna(
                pd.to_numeric(legs.get("team_p_ml"), errors="coerce")).fillna(0.5)
    legs = add_decomp_features(legs)
    legs["n_prior"] = pd.to_numeric(legs["n_prior"], errors="coerce").fillna(0.0)
    legs["pos_D"] = pd.to_numeric(legs["pos_D"], errors="coerce").fillna(0).astype(int)
    legs["home"] = pd.to_numeric(legs["home"], errors="coerce").fillna(0).astype(int)
    audit["legs_after_ask_spread"] = int(len(legs))
    audit["legs_band_counts"] = {str(k): int(v) for k, v in legs["band"].value_counts().items()}
    audit["legs_dates"] = int(legs["date"].nunique())
    audit["feature_coverage"] = {
        c: safe(pd.to_numeric(legs[c], errors="coerce").notna().mean(), 4)
        for c in ["team_trail2_prior10", "team_pp_opps_prior10", "opp_pens_prior10",
                  "pp_share_prior", "sog60_10", "pp_toi_prior", "trail_script"]
        if c in legs.columns
    }
    log(f"F3 KXNHLPTS matched YES legs: {len(legs):,}; bands={audit['legs_band_counts']}; dates={audit['legs_dates']}")
    return legs.reset_index(drop=True), audit


# ---------------------------------------------------------------------------
# Exact Hurdle-Poisson FFT decomposition
# ---------------------------------------------------------------------------
def _decomp_design(df, stat):
    n = len(df)
    rate_sog = num(df, "rate_sog60").fillna(6.0).to_numpy(float)
    rate_goal = num(df, "rate_goal60").fillna(0.6).to_numpy(float)
    rate_assist = num(df, "rate_assist60").fillna(0.8).to_numpy(float)
    toi_exp = num(df, "toi_exp").fillna(15.0).to_numpy(float)
    pp_toi_exp = num(df, "pp_toi_exp").fillna(0.0).to_numpy(float)
    ev_toi_exp = num(df, "ev_toi_exp").fillna(15.0).to_numpy(float)
    if stat == "sog":
        b_ev = np.clip(rate_sog * ev_toi_exp / 60.0, 1e-3, 20.0)
        b_pp = np.clip(rate_sog * pp_toi_exp / 60.0, 1e-3, 20.0)
        bases = np.column_stack([b_ev, b_pp])
        comp_names = ["sog_5v5", "sog_pp1"]
    else:
        b_g = np.clip(rate_goal * toi_exp / 60.0, 1e-3, 10.0)
        b_a_tot = np.clip(rate_assist * toi_exp / 60.0, 1e-3, 10.0)
        bases = np.column_stack([b_g, b_a_tot * A1_SHARE, b_a_tot * A2_SHARE])
        comp_names = ["pts_g", "pts_a1", "pts_a2"]
    X = np.column_stack([
        num(df, "trail_script").fillna(0.0).to_numpy(float),
        num(df, "opp_pen_rate_norm").fillna(1.0).to_numpy(float),
        num(df, "pp_share").fillna(0.2).to_numpy(float),
        num(df, "is_dog").fillna(0.0).to_numpy(float),
        num(df, "pos_D").fillna(0.0).to_numpy(float),
        num(df, "opp_pk_xga_norm").fillna(1.0).to_numpy(float),
        num(df, "pp1d_x_opp_pen").fillna(0.0).to_numpy(float),
        num(df, "pp1d_x_opp_pk_xga").fillna(0.0).to_numpy(float),
    ])
    return bases, X, comp_names


def _hurdle_pmf_1d(lam, pi):
    lam = np.clip(np.asarray(lam, float), 1e-6, 80.0)
    pi = np.clip(np.asarray(pi, float), 1e-5, 1.0 - 1e-5)
    k = np.arange(KMAX + 1, dtype=float)[None, :]
    logp = -lam[:, None] + k * np.log(lam[:, None]) - gammaln(k + 1.0)
    p = np.exp(logp)
    norm = np.maximum(1.0 - np.exp(-lam), 1e-9)
    p[:, 1:] = p[:, 1:] / norm[:, None]
    p = p * (1.0 - pi[:, None])
    p[:, 0] = pi
    p = np.clip(p, 0.0, None)
    p = p / np.maximum(p.sum(1, keepdims=True), 1e-12)
    return p


def _conv_pmfs(pmfs):
    F = None
    for p in pmfs:
        f = np.fft.rfft(p, n=NFFT, axis=1)
        F = f if F is None else F * f
    out = np.fft.irfft(F, n=NFFT, axis=1)[:, :KMAX + 1]
    out = np.clip(out, 0.0, None)
    out = out / np.maximum(out.sum(1, keepdims=True), 1e-12)
    return out


def _over_from_pmf(pmf, lines):
    lines = np.asarray(lines, float)
    thr = np.floor(lines).astype(int) + 1
    thr = np.clip(thr, 0, KMAX + 1)
    cdf = np.cumsum(pmf, axis=1)
    out = np.ones(len(pmf), dtype=float)
    m = thr >= 1
    idx = np.clip(thr[m] - 1, 0, KMAX)
    out[m] = 1.0 - cdf[np.arange(len(pmf))[m], idx]
    return np.clip(out, 0.001, 0.999)


def decomp_fit(df, stat, seed=SEED):
    bases, X, comp_names = _decomp_design(df, stat)
    y_col = "y_sog" if stat == "sog" else "y_points"
    y = num(df, y_col).to_numpy(float)
    ok = np.isfinite(y) & (y >= 0) & np.isfinite(bases).all(1) & np.isfinite(X).all(1)
    bases, X, y = bases[ok], X[ok], y[ok]
    y = np.clip(y, 0, KMAX).astype(int)
    n_total = len(y)
    if n_total > MAX_FIT:
        rng = np.random.default_rng(seed + (11 if stat == "sog" else 29))
        idx = np.sort(rng.choice(n_total, size=MAX_FIT, replace=False))
        bases, X, y = bases[idx], X[idx], y[idx]
    n, C = bases.shape[0], bases.shape[1]
    P = X.shape[1]
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med[None, :])
    x_mu = Xf.mean(0)
    x_sd = Xf.std(0)
    x_sd = np.where(x_sd > 1e-8, x_sd, 1.0)
    Z = np.clip((Xf - x_mu) / x_sd, -6.0, 6.0)
    logb = np.log(np.clip(bases, 1e-3, 100.0))
    lb_mu = logb.mean(0)
    lb_sd = logb.std(0)
    lb_sd = np.where(lb_sd > 1e-8, lb_sd, 1.0)
    zlb = np.clip((logb - lb_mu[None, :]) / lb_sd[None, :], -6.0, 6.0)
    pp_z = Z[:, 2]
    nW = C * (P + 1)
    nH = C * 3
    y_idx = np.arange(n)

    def nll(theta):
        W = theta[:nW].reshape(C, P + 1)
        H = theta[nW:nW + nH].reshape(C, 3)
        log_lam = logb + W[:, 0][None, :] + Z @ W[:, 1:].T
        log_lam = np.clip(log_lam, -8.0, 4.0)
        lam = np.exp(log_lam)
        pi = sigmoid(H[:, 0][None, :] + H[:, 1][None, :] * zlb + H[:, 2][None, :] * pp_z[:, None])
        pmfs = [_hurdle_pmf_1d(lam[:, c], pi[:, c]) for c in range(C)]
        pmf = _conv_pmfs(pmfs)
        py = np.clip(pmf[y_idx, y], 1e-12, 1.0)
        return float(-np.mean(np.log(py)) + 1e-3 * np.sum(W * W) + 1e-3 * np.sum(H * H))

    x0 = np.zeros(nW + nH, dtype=float)
    x0[nW:nW + nH:3] = -1.0
    bounds = [(-4.0, 4.0)] + [(-3.0, 3.0)] * P
    bounds = bounds * C + [(-6.0, 6.0), (-3.0, 3.0), (-3.0, 3.0)] * C
    try:
        res = minimize(nll, x0, method="L-BFGS-B", bounds=bounds,
                       options={"maxiter": FIT_MAXITER, "ftol": 1e-6, "maxfun": 25000})
        theta = res.x
        opt_ok = bool(res.success or np.isfinite(res.fun))
    except Exception:
        theta = x0
        opt_ok = False
    W = theta[:nW].reshape(C, P + 1)
    H = theta[nW:nW + nH].reshape(C, 3)
    log_lam = np.clip(logb + W[:, 0][None, :] + Z @ W[:, 1:].T, -8.0, 4.0)
    lam = np.exp(log_lam)
    pi = sigmoid(H[:, 0][None, :] + H[:, 1][None, :] * zlb + H[:, 2][None, :] * pp_z[:, None])
    pmfs = [_hurdle_pmf_1d(lam[:, c], pi[:, c]) for c in range(C)]
    pmf = _conv_pmfs(pmfs)
    nll_val = float(-np.mean(np.log(np.clip(pmf[y_idx, y], 1e-12, 1.0))))
    empirical_zero = float(np.mean(y == 0))
    model_zero = float(np.mean(pmf[:, 0]))
    comp_mean = lam.mean(0)
    total_mean = float(comp_mean.sum())
    model = {
        "stat": stat, "components": comp_names, "P": int(P), "C": int(C),
        "W": W, "H": H, "med": med, "x_mu": x_mu, "x_sd": x_sd,
        "lb_mu": lb_mu, "lb_sd": lb_sd, "n_train": int(n),
        "n_pool": int(n_total), "nll": safe(nll_val, 6), "opt_ok": opt_ok,
        "train_empirical_zero_rate": safe(empirical_zero),
        "train_model_zero_rate": safe(model_zero),
        "train_component_mean": {str(k): safe(v) for k, v in zip(comp_names, comp_mean)},
        "train_total_mean": safe(total_mean),
        "train_implied_pp_share": safe(comp_mean[1] / max(total_mean, 1e-6)) if stat == "sog" else None,
        "train_implied_assist_share": safe(comp_mean[1:].sum() / max(total_mean, 1e-6)) if stat == "points" else None,
        "hurdle_pi_mean": {str(k): safe(v) for k, v in zip(comp_names, pi.mean(0))},
    }
    return model


def decomp_predict(model, df):
    bases, X, comp_names = _decomp_design(df, model["stat"])
    n = len(df)
    if n == 0:
        return {k: np.array([]) for k in
                ["p_exact", "lam_total", "log_lam_ratio", "pi_ev", "pi_pp", "lambda_ev", "lambda_pp"]}
    Xf = np.where(np.isfinite(X), X, model["med"][None, :])
    Z = np.clip((Xf - model["x_mu"][None, :]) / model["x_sd"][None, :], -6.0, 6.0)
    logb = np.log(np.clip(bases, 1e-3, 100.0))
    zlb = np.clip((logb - model["lb_mu"][None, :]) / model["lb_sd"][None, :], -6.0, 6.0)
    pp_z = Z[:, 2]
    W, H = model["W"], model["H"]
    C = model["C"]
    log_lam = np.clip(logb + W[:, 0][None, :] + Z @ W[:, 1:].T, -8.0, 4.0)
    lam = np.exp(log_lam)
    pi = sigmoid(H[:, 0][None, :] + H[:, 1][None, :] * zlb + H[:, 2][None, :] * pp_z[:, None])
    pmfs = [_hurdle_pmf_1d(lam[:, c], pi[:, c]) for c in range(C)]
    pmf = _conv_pmfs(pmfs)
    lines = num(df, "line").fillna(1.5).to_numpy(float)
    p_over = _over_from_pmf(pmf, lines)
    lam_total = lam.sum(1)
    if C >= 2:
        lam_lo = lam[:, 0]
        lam_hi = lam[:, 1] if C == 2 else lam[:, 1:].sum(1)
    else:
        lam_lo = lam[:, 0]
        lam_hi = lam[:, 0]
    log_ratio = np.log((lam_hi + 1e-6) / (lam_lo + 1e-6))
    return {
        "p_exact": p_over,
        "lam_total": lam_total,
        "log_lam_ratio": log_ratio,
        "pi_ev": pi[:, 0],
        "pi_pp": pi[:, 1] if C >= 2 else pi[:, 0],
        "lambda_ev": lam_lo,
        "lambda_pp": lam_hi,
        "all_lam": lam,
        "all_pi": pi,
        "pmf": pmf,
    }


def attach_decomp_features(df, model, market_col):
    out = df.copy()
    pr = decomp_predict(model, out)
    out["p_exact"] = np.clip(pr["p_exact"], 1e-4, 1.0 - 1e-4)
    out["p_exact_logit"] = logit(out["p_exact"].to_numpy(float))
    market = np.clip(pd.to_numeric(out[market_col], errors="coerce").to_numpy(float), 0.005, 0.995)
    out["p_exact_resid"] = out["p_exact_logit"].to_numpy(float) - logit(market)
    out["lam_total"] = pr["lam_total"]
    out["log_lam_ratio"] = pr["log_lam_ratio"]
    out["pi_ev"] = pr["pi_ev"]
    out["pi_pp"] = pr["pi_pp"]
    out["lambda_ev"] = pr["lambda_ev"]
    out["lambda_pp"] = pr["lambda_pp"]
    return out


# ---------------------------------------------------------------------------
# Residual logistic model helpers
# ---------------------------------------------------------------------------
def fit_offset_logit(X, y, offset, lam=20.0, max_iter=60):
    Xa = np.column_stack([np.ones(len(X)), X]) if X.shape[1] else np.ones((len(X), 1))
    b = np.zeros(Xa.shape[1])
    pen = np.full(Xa.shape[1], lam)
    pen[0] = 1e-4
    for _ in range(max_iter):
        z = np.clip(offset + Xa @ b, -35.0, 35.0)
        p = 1.0 / (1.0 + np.exp(-z))
        w = np.maximum(p * (1.0 - p), 1e-6)
        grad = Xa.T @ (p - y) + pen * b
        H = (Xa * w[:, None]).T @ Xa + np.diag(pen)
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        b_new = b - step
        if np.max(np.abs(b_new - b)) < 1e-6:
            b = b_new
            break
        b = b_new
    return b


def prep_transform(tr, te, feats):
    med = []
    Xtr_cols = []
    for c in feats:
        a = pd.to_numeric(tr[c], errors="coerce").to_numpy(float) if c in tr.columns else np.full(len(tr), np.nan)
        m = np.nanmedian(a)
        if not np.isfinite(m):
            m = 0.0
        med.append(m)
        Xtr_cols.append(np.where(np.isfinite(a), a, m))
    Xtr = np.column_stack(Xtr_cols) if Xtr_cols else np.zeros((len(tr), 0))
    Xte_cols = []
    for j, c in enumerate(feats):
        a = pd.to_numeric(te[c], errors="coerce").to_numpy(float) if c in te.columns else np.full(len(te), np.nan)
        Xte_cols.append(np.where(np.isfinite(a), a, med[j]))
    Xte = np.column_stack(Xte_cols) if Xte_cols else np.zeros((len(te), 0))
    mu = Xtr.mean(axis=0) if len(feats) else np.array([])
    sd = Xtr.std(axis=0) if len(feats) else np.array([])
    sd = np.where(sd > 1e-8, sd, 1.0)
    Xtr = np.clip((Xtr - mu) / sd, -6.0, 6.0) if len(feats) else Xtr
    Xte = np.clip((Xte - mu) / sd, -6.0, 6.0) if len(feats) else Xte
    return Xtr, Xte


def predict_prob(beta, X, offset):
    Xa = np.column_stack([np.ones(len(X)), X]) if X.shape[1] else np.ones((len(X), 1))
    return np.clip(sigmoid(offset + Xa @ beta), 0.005, 0.995)


def feats_for_arm(arm, stat):
    f = list(ARM_FEATS[arm])
    if stat == "sog":
        f = [c for c in f if c not in DECOMP_FEATS] + ["p_exact", "p_exact_logit", "p_exact_resid",
                                                          "lam_total", "log_lam_ratio", "pi_ev", "pi_pp",
                                                          "lambda_ev", "lambda_pp"] if arm in ("M_DEC", "M_FULL") else f
    return list(dict.fromkeys(f))


# ---------------------------------------------------------------------------
# Evaluation helpers
# ---------------------------------------------------------------------------
def eval_pair_hist(y, p_model, p_mkt, gid, date, seed):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_model, float), 1e-6, 1.0 - 1e-6)
    pk = np.clip(np.asarray(p_mkt, float), 1e-6, 1.0 - 1e-6)
    db = (pk - y) ** 2 - (pm - y) ** 2
    dl = (-(y * np.log(np.clip(pk, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(pk, 1e-6, 1 - 1e-6))) +
          (y * np.log(pm) + (1 - y) * np.log(1 - pm)))
    bg = boot_mean(db, gid, seed=seed + 11, direction="gt0")
    bd = boot_mean(db, date, seed=seed + 23, direction="gt0")
    lg = boot_mean(dl, gid, seed=seed + 31, direction="gt0")
    ld = boot_mean(dl, date, seed=seed + 43, direction="gt0")
    return {
        "n": int(len(y)), "hit": safe(y.mean()),
        "mean_model": safe(pm.mean()), "mean_market": safe(pk.mean()),
        "brier_model": safe(np.mean((pm - y) ** 2)),
        "brier_market": safe(np.mean((pk - y) ** 2)),
        "dBrier": safe(db.mean()), "dBrier_ci_gid": bg["ci95"], "dBrier_ci_date": bd["ci95"],
        "dBrier_p_gid": bg["p"], "dBrier_p_date": bd["p"],
        "logloss_model": safe(np.mean(-(y * np.log(pm) + (1 - y) * np.log(1 - pm)))),
        "logloss_market": safe(np.mean(-(y * np.log(pk) + (1 - y) * np.log(1 - pk)))),
        "dLogLoss": safe(dl.mean()), "dLogLoss_ci_gid": lg["ci95"],
        "dLogLoss_ci_date": ld["ci95"], "dLogLoss_p_gid": lg["p"], "dLogLoss_p_date": ld["p"],
    }


def eval_roi_f3(d, mask, seed):
    y = d["y"].to_numpy(float)[mask]
    ask = np.clip(d["ask"].to_numpy(float)[mask], 0.01, 0.99)
    fee = fee_taker_ceil(ask)
    cost = ask + fee
    profit = y - cost
    gid = d["gid"].astype(str).to_numpy()[mask]
    date = d["date"].astype(str).to_numpy()[mask]
    rg = boot_ratio(profit, cost, gid, seed=seed + 101, direction="gt0")
    rd = boot_ratio(profit, cost, date, seed=seed + 131, direction="gt0")
    fair = np.clip(d["fair"].to_numpy(float)[mask], 1e-4, 1.0 - 1e-4)
    pmod = np.clip(d["p_model"].to_numpy(float)[mask], 1e-4, 1.0 - 1e-4)
    db = (fair - y) ** 2 - (pmod - y) ** 2
    dl = (-(y * np.log(fair) + (1 - y) * np.log(1 - fair)) +
          (y * np.log(pmod) + (1 - y) * np.log(1 - pmod)))
    bg = boot_mean(db, gid, seed=seed + 151, direction="gt0")
    bd = boot_mean(db, date, seed=seed + 161, direction="gt0")
    lg = boot_mean(dl, gid, seed=seed + 171, direction="gt0")
    ld = boot_mean(dl, date, seed=seed + 181, direction="gt0")
    return {
        "n": int(mask.sum()), "n_dates": int(d["date"].astype(str)[mask].nunique()),
        "n_gids": int(d["gid"].astype(str)[mask].nunique()),
        "hit": safe(y.mean()), "mean_ask": safe(ask.mean()),
        "mean_fair": safe(fair.mean()), "mean_model": safe(pmod.mean()),
        "hit_minus_ask": safe((y - ask).mean()),
        "taker_roi_ceil": safe(rg["roi"]), "roi_ci_gid": rg["ci95"], "roi_ci_date": rd["ci95"],
        "p_le0_gid": rg["p_le0"], "p_le0_date": rd["p_le0"],
        "dBrier": safe(db.mean()), "dBrier_ci_gid": bg["ci95"], "dBrier_ci_date": bd["ci95"],
        "dBrier_p_gid": bg["p"], "dBrier_p_date": bd["p"],
        "dLogLoss": safe(dl.mean()), "dLogLoss_ci_gid": lg["ci95"],
        "dLogLoss_ci_date": ld["ci95"], "dLogLoss_p_gid": lg["p"], "dLogLoss_p_date": ld["p"],
        "brier_model": safe(((pmod - y) ** 2).mean()),
        "brier_market": safe(((fair - y) ** 2).mean()),
    }


def _train_quantiles(pf_tr):
    posd = pd.to_numeric(pf_tr.get("pos_D"), errors="coerce").fillna(0) == 1
    dpp = pd.to_numeric(pf_tr.loc[posd, "pp_share_prior"], errors="coerce").dropna()
    opp = pd.to_numeric(pf_tr.get("opp_pens_prior10"), errors="coerce").dropna()
    opp_pk = pd.to_numeric(pf_tr.get("opp_pk_xga_prior10"), errors="coerce").dropna()
    return {
        "q_pp_d60": float(dpp.quantile(0.60)) if len(dpp) else 0.35,
        "q_pp_d50": float(dpp.quantile(0.50)) if len(dpp) else 0.30,
        "q_opp_pen50": float(opp.quantile(0.50)) if len(opp) else 3.45,
        "q_opp_pk50": float(opp_pk.quantile(0.50)) if len(opp_pk) else 0.19,
    }


def run_hist_study(hist, pf, models, tests):
    results = {}
    pred_cache = {}
    creative_summary = {}
    for fold in FOLDS:
        fname = fold["name"]
        pf_tr = pf[pf["season"].isin(fold["train"])].copy()
        qth = _train_quantiles(pf_tr)
        tr_all = hist[hist["season"].isin(fold["train"])].copy()
        te_all = hist[hist["season"] == fold["test"]].copy()
        results[fname] = {"_rule_quantiles": qth}
        per_stat_te = {}
        for stat in ["points", "sog"]:
            tr_s = tr_all[tr_all["stat"] == stat].copy()
            te_s = te_all[te_all["stat"] == stat].copy()
            if len(tr_s) < 50 or len(te_s) < 10:
                results[fname][stat] = {"_error": f"insufficient rows train={len(tr_s)} test={len(te_s)}"}
                continue
            model = models[(fname, stat)]
            tr_s = attach_decomp_features(tr_s, model, "fair_yes")
            te_s = attach_decomp_features(te_s, model, "fair_yes")
            results[fname][stat] = {"decomp_train_nll": model.get("nll")}
            y_tr = tr_s["y"].to_numpy(float)
            off_tr = logit(tr_s["fair_yes"].to_numpy(float))
            off_te = logit(te_s["fair_yes"].to_numpy(float))
            # exact FFT PMF arm
            te_s["p_EXACT_PMF"] = te_s["p_exact"].to_numpy(float)
            for arm in RESID_ARMS:
                feats = feats_for_arm(arm, stat)
                Xtr, Xte = prep_transform(tr_s, te_s, feats)
                beta = fit_offset_logit(Xtr, y_tr, off_tr, lam=20.0)
                te_s[f"p_{arm}"] = predict_prob(beta, Xte, off_te)
            per_stat_te[stat] = te_s
            for arm in ARMS:
                pcol = f"p_{arm}"
                for band, lo, hi in BANDS:
                    m = np.ones(len(te_s), bool) if band == "ALL" else (te_s["band"] == band).to_numpy()
                    if m.sum() == 0:
                        results[fname][stat][f"{band}|{arm}"] = {"n": 0}
                        continue
                    sub = te_s[m]
                    rec = eval_pair_hist(sub["y"], sub[pcol], sub["fair_yes"],
                                         sub["gid"], sub["slate_date"],
                                         seed=SEED + 1000 + len(results[fname][stat]) * 13)
                    results[fname][stat][f"{band}|{arm}"] = rec
                    if rec["n"] >= MIN_FORMAL_N:
                        pref = f"{arm}|{fname}|{band}|{stat}"
                        add_formal(tests, pref + "|dBrier", "FBQ691_HIST_DBRIER", fname,
                                   "dBrier", rec["dBrier"], rec["dBrier_ci_gid"],
                                   rec["dBrier_ci_date"], rec["dBrier_p_gid"],
                                   rec["dBrier_p_date"], rec["n"], None,
                                   {"band": band, "stat": stat, "model": arm})
                        add_formal(tests, pref + "|dLogLoss", "FBQ691_HIST_DLL", fname,
                                   "dLogLoss", rec["dLogLoss"], rec["dLogLoss_ci_gid"],
                                   rec["dLogLoss_ci_date"], rec["dLogLoss_p_gid"],
                                   rec["dLogLoss_p_date"], rec["n"], None,
                                   {"band": band, "stat": stat, "model": arm})
            # targeted causal PP1-D QB x opponent-penalty/PK cells (35-70 band)
            band_m = (te_s["band"] == "35_70").to_numpy()
            pp = num(te_s, "pp_share_prior").fillna(num(te_s, "pp_share")).to_numpy(float)
            qb = num(te_s, "pp1d_qb").fillna(0.0).to_numpy(float)
            opp_pen = num(te_s, "opp_pens_prior10").fillna(0.0).to_numpy(float)
            opp_pk = num(te_s, "opp_pk_xga_prior10").fillna(0.0).to_numpy(float)
            qb_mask = (qb > 0) & (pp >= qth["q_pp_d60"])
            cell_masks = {
                "PP1D_QB": qb_mask,
                "PP1D_QB_OPP_PEN": qb_mask & (opp_pen >= qth["q_opp_pen50"]),
                "PP1D_QB_OPP_PKWEAK": qb_mask & (opp_pk >= qth["q_opp_pk50"]),
                "PP1D_QB_OPP_BOTH": qb_mask & (opp_pen >= qth["q_opp_pen50"]) & (opp_pk >= qth["q_opp_pk50"]),
            }
            results[fname][f"{stat}_cell_counts"] = {
                k: {"band_n": int((v & band_m).sum()),
                    "gids": int(te_s.loc[v & band_m, "gid"].nunique()),
                    "hit": safe(te_s.loc[v & band_m, "y"].mean()) if (v & band_m).sum() else None}
                for k, v in cell_masks.items()
            }
            for cell_name, cm in cell_masks.items():
                m = cm & band_m
                for arm in ("M_PP1D_OPP", "M_FULL"):
                    pcol = f"p_{arm}"
                    if m.sum() == 0:
                        results[fname][stat][f"CELL_{cell_name}|{arm}"] = {"n": 0}
                        continue
                    sub = te_s[m]
                    rec = eval_pair_hist(sub["y"], sub[pcol], sub["fair_yes"],
                                         sub["gid"], sub["slate_date"],
                                         seed=SEED + 2500 + len(results[fname][stat]) * 19)
                    results[fname][stat][f"CELL_{cell_name}|{arm}"] = rec
                    if rec["n"] >= MIN_FORMAL_N:
                        pref = f"{arm}|{fname}|35_70|{stat}|CELL_{cell_name}"
                        add_formal(tests, pref + "|dBrier", "FBQ691_HIST_CELL", fname,
                                   "dBrier", rec["dBrier"], rec["dBrier_ci_gid"],
                                   rec["dBrier_ci_date"], rec["dBrier_p_gid"],
                                   rec["dBrier_p_date"], rec["n"], None,
                                   {"band": "35_70", "stat": stat, "model": arm,
                                    "cell": cell_name})
                        add_formal(tests, pref + "|dLogLoss", "FBQ691_HIST_CELL", fname,
                                   "dLogLoss", rec["dLogLoss"], rec["dLogLoss_ci_gid"],
                                   rec["dLogLoss_ci_date"], rec["dLogLoss_p_gid"],
                                   rec["dLogLoss_p_date"], rec["n"], None,
                                   {"band": "35_70", "stat": stat, "model": arm,
                                    "cell": cell_name})
            # univariate creative candidate WF tests (residual over market + core)
            base_feats = CTX + CORE
            for ci, cand in enumerate(T2735U_NEW):
                if cand not in tr_s.columns or cand not in te_s.columns:
                    continue
                feats = list(dict.fromkeys(base_feats + [cand]))
                Xtr, Xte = prep_transform(tr_s, te_s, feats)
                beta = fit_offset_logit(Xtr, y_tr, off_tr, lam=20.0)
                p_c = predict_prob(beta, Xte, off_te)
                mask_b = (te_s["band"] == "35_70").to_numpy()
                if mask_b.sum() < MIN_FORMAL_N:
                    mask_b = np.ones(len(te_s), bool)
                rec = eval_pair_hist(te_s.loc[mask_b, "y"], p_c[mask_b],
                                     te_s.loc[mask_b, "fair_yes"],
                                     te_s.loc[mask_b, "gid"], te_s.loc[mask_b, "slate_date"],
                                     seed=SEED + 3000 + ci * 17 + (0 if stat == "points" else 500))
                creative_summary.setdefault(cand, {}).setdefault(fname, {})[stat] = {
                    "n": rec["n"], "dBrier": rec["dBrier"], "dLogLoss": rec["dLogLoss"],
                    "ci_gid_dBrier": rec["dBrier_ci_gid"], "ci_date_dBrier": rec["dBrier_ci_date"],
                    "p_gid_dBrier": rec["dBrier_p_gid"], "p_date_dBrier": rec["dBrier_p_date"],
                }
                if rec["n"] >= MIN_FORMAL_N:
                    add_formal(tests, f"CREATIVE_{cand}|{fname}|35_70|{stat}|dBrier",
                               "FBQ691_HIST_CREATIVE", fname, "dBrier", rec["dBrier"],
                               rec["dBrier_ci_gid"], rec["dBrier_ci_date"], rec["dBrier_p_gid"],
                               rec["dBrier_p_date"], rec["n"], None,
                               {"candidate": cand, "stat": stat})
                    add_formal(tests, f"CREATIVE_{cand}|{fname}|35_70|{stat}|dLogLoss",
                               "FBQ691_HIST_CREATIVE", fname, "dLogLoss", rec["dLogLoss"],
                               rec["dLogLoss_ci_gid"], rec["dLogLoss_ci_date"], rec["dLogLoss_p_gid"],
                               rec["dLogLoss_p_date"], rec["n"], None,
                               {"candidate": cand, "stat": stat})
        # combined ALL-stat evaluation per arm
        if "points" in per_stat_te and "sog" in per_stat_te:
            comb = pd.concat([per_stat_te["points"], per_stat_te["sog"]], ignore_index=True)
            results[fname]["ALL"] = {}
            for arm in ARMS:
                pcol = f"p_{arm}"
                for band, lo, hi in BANDS:
                    m = np.ones(len(comb), bool) if band == "ALL" else (comb["band"] == band).to_numpy()
                    if m.sum() == 0:
                        results[fname]["ALL"][f"{band}|{arm}"] = {"n": 0}
                        continue
                    sub = comb[m]
                    rec = eval_pair_hist(sub["y"], sub[pcol], sub["fair_yes"],
                                         sub["gid"], sub["slate_date"],
                                         seed=SEED + 7000 + len(results[fname]["ALL"]) * 11)
                    results[fname]["ALL"][f"{band}|{arm}"] = rec
                    if rec["n"] >= MIN_FORMAL_N:
                        pref = f"{arm}|{fname}|{band}|ALL"
                        add_formal(tests, pref + "|dBrier", "FBQ691_HIST_DBRIER", fname,
                                   "dBrier", rec["dBrier"], rec["dBrier_ci_gid"],
                                   rec["dBrier_ci_date"], rec["dBrier_p_gid"],
                                   rec["dBrier_p_date"], rec["n"], None,
                                   {"band": band, "stat": "ALL", "model": arm})
                        add_formal(tests, pref + "|dLogLoss", "FBQ691_HIST_DLL", fname,
                                   "dLogLoss", rec["dLogLoss"], rec["dLogLoss_ci_gid"],
                                   rec["dLogLoss_ci_date"], rec["dLogLoss_p_gid"],
                                   rec["dLogLoss_p_date"], rec["n"], None,
                                   {"band": band, "stat": "ALL", "model": arm})
            pred_cache[fname] = comb
    return results, pred_cache, creative_summary

def add_rule_features(f3, hist_tr, pf_tr=None):
    if pf_tr is None:
        pf_tr = hist_tr
    qth = _train_quantiles(pf_tr)
    f3 = f3.copy()
    pp = num(f3, "pp_share_prior").combine_first(num(f3, "pp_share")).fillna(0.0).to_numpy(float)
    posd = num(f3, "pos_D").fillna(0.0).to_numpy(float)
    qb = num(f3, "pp1d_qb").fillna(0.0).to_numpy(float)
    opp_pen = num(f3, "opp_pens_prior10").fillna(0.0).to_numpy(float)
    opp_pk = num(f3, "opp_pk_xga_prior10").fillna(0.0).to_numpy(float)
    qb_mask = (qb > 0) & (pp >= qth["q_pp_d60"])
    f3["mask_rule_pp1d_qb"] = qb_mask
    f3["mask_rule_pp1d_hi_pp"] = (posd > 0) & (pp >= qth["q_pp_d60"])
    f3["mask_rule_pp1d_opp_pen"] = qb_mask & (opp_pen >= qth["q_opp_pen50"])
    f3["mask_rule_pp1d_opp_pkweak"] = qb_mask & (opp_pk >= qth["q_opp_pk50"])
    f3["mask_rule_pp1d_opp_both"] = (qb_mask & (opp_pen >= qth["q_opp_pen50"]) &
                                     (opp_pk >= qth["q_opp_pk50"]))
    return f3, qth

def run_f3_study(f3, hist, pf, models, tests):
    hist25 = hist[hist["season"].isin(ALL_HIST_SEASONS)].copy()
    f3 = f3.copy()
    trp = hist25[hist25["stat"] == "points"].copy()
    trp["is_pts"] = 1.0
    f3["is_pts"] = 1.0
    model = models[("F3", "points")]
    trp = attach_decomp_features(trp, model, "fair_yes")
    f3 = attach_decomp_features(f3, model, "fair")
    pf_hist = pf[pf["season"].isin(ALL_HIST_SEASONS)].copy() if pf is not None else None
    f3, rule_q = add_rule_features(f3, hist25, pf_hist)
    y_tr = trp["y"].to_numpy(float)
    off_tr = logit(trp["fair_yes"].to_numpy(float))
    off_f3 = logit(f3["fair"].to_numpy(float))
    f3["p_EXACT_PMF"] = f3["p_exact"].to_numpy(float)
    for arm in RESID_ARMS:
        feats = feats_for_arm(arm, "points")
        Xtr, Xte = prep_transform(trp, f3, feats)
        beta = fit_offset_logit(Xtr, y_tr, off_tr, lam=20.0)
        f3[f"p_{arm}"] = predict_prob(beta, Xte, off_f3)
    out = {"models": {}, "rules": rule_q, "primary_tag": "M_FULL"}
    for tag in ARMS:
        pcol = f"p_{tag}"
        f3["p_model"] = f3[pcol]
        out["models"][tag] = {}
        for band, lo, hi in BANDS:
            bd = (f3.copy() if band == "ALL" else f3[f3["band"] == band].copy()).reset_index(drop=True)
            out["models"][tag][band] = {"_band_n": int(len(bd))}
            if len(bd) == 0:
                continue
            # probability vs Kalshi mid
            recp = eval_pair_hist(bd["y"], bd["p_model"], bd["fair"],
                                  bd["gid"], bd["date"],
                                  seed=SEED + 4000 + len(out["models"]) * 13)
            out["models"][tag][band]["POINTS"] = recp
            if recp["n"] >= MIN_FORMAL_N:
                pref = f"{tag}|F3|{band}|POINTS"
                add_formal(tests, pref + "|dBrier", "FBQ691_F3_MID", "F3", "dBrier",
                           recp["dBrier"], recp["dBrier_ci_gid"], recp["dBrier_ci_date"],
                           recp["dBrier_p_gid"], recp["dBrier_p_date"], recp["n"], None,
                           {"band": band, "model": tag, "n_dates": int(bd["date"].nunique())})
                add_formal(tests, pref + "|dLogLoss", "FBQ691_F3_MID", "F3", "dLogLoss",
                           recp["dLogLoss"], recp["dLogLoss_ci_gid"], recp["dLogLoss_ci_date"],
                           recp["dLogLoss_p_gid"], recp["dLogLoss_p_date"], recp["n"], None,
                           {"band": band, "model": tag, "n_dates": int(bd["date"].nunique())})
            fee = fee_taker_ceil(bd["ask"].to_numpy(float))
            edge = bd["p_model"].to_numpy(float) - bd["ask"].to_numpy(float) - fee
            masks = {
                "ALL_YES": np.ones(len(bd), bool),
                "POS_EDGE": edge > 0,
                "TOP_EDGE_20": edge >= np.quantile(edge, 0.80) if len(bd) >= 5 else np.zeros(len(bd), bool),
                "TOP_EDGE_10": edge >= np.quantile(edge, 0.90) if len(bd) >= 5 else np.zeros(len(bd), bool),
                "RULE_PP1D_QB": bd["mask_rule_pp1d_qb"].to_numpy(bool),
                "RULE_PP1D_OPP_PEN": bd["mask_rule_pp1d_opp_pen"].to_numpy(bool),
                "RULE_PP1D_OPP_PKWEAK": bd["mask_rule_pp1d_opp_pkweak"].to_numpy(bool),
                "RULE_PP1D_OPP_BOTH": bd["mask_rule_pp1d_opp_both"].to_numpy(bool),
                "RULE_PP1D_HI_PP": bd["mask_rule_pp1d_hi_pp"].to_numpy(bool),
            }
            arm_mask_names = (F3_ARMS if tag in ("EXACT_PMF", "M_PP1D_OPP", "M_FULL")
                              else ["ALL_YES", "POS_EDGE", "TOP_EDGE_20", "TOP_EDGE_10"])
            for arm_name in arm_mask_names:
                m = masks[arm_name]
                if m.sum() == 0:
                    out["models"][tag][band][arm_name] = {"n": 0}
                    continue
                rec = eval_roi_f3(bd, m, seed=SEED + 8000 + len(out["models"]) * 17 +
                                  len(bd) * 3 + len(arm_name))
                out["models"][tag][band][arm_name] = rec
                if rec["n"] >= MIN_FORMAL_N:
                    pref = f"{tag}|F3|{band}|{arm_name}"
                    add_formal(tests, pref + "|taker_roi_ceil", "FBQ691_F3_TAKER_ROI", "F3",
                               "taker_roi_ceil", rec["taker_roi_ceil"], rec["roi_ci_gid"],
                               rec["roi_ci_date"], rec["p_le0_gid"], rec["p_le0_date"],
                               rec["n"], None,
                               {"band": band, "arm": arm_name, "model": tag,
                                "n_dates": rec["n_dates"]})
    out["f3_band_counts"] = {band: {"n_all_yes": int(len(f3) if band == "ALL" else (f3["band"] == band).sum()),
                                    "n_dates": int(f3["date"].nunique() if band == "ALL" else f3.loc[f3["band"] == band, "date"].nunique())}
                             for band, _, _ in BANDS}
    return out, f3


def run_maker_sim(f3, tests):
    sim = importlib.util.spec_from_file_location("maker_fill_simulator", SIM_PATH)
    msim = importlib.util.module_from_spec(sim)
    sim.loader.exec_module(msim)
    out = {"available": False, "source": "fbq404_work/shadow_sim.parquet",
           "raw_shadow_quotes_db_used": False}
    try:
        sdf = msim.standardize_shadow_cache(SHADOW_SIM)
    except Exception as e:
        out["error"] = str(e)
        return out
    sdf = sdf[(sdf["sport"].astype(str) == "NHL") &
              (sdf["series"].astype(str) == "KXNHLPTS") &
              (sdf["side"].astype(str) == "yes")].copy()
    sdf["slate_date"] = sdf["slate_date"].astype(str)
    sdf = sdf[~sdf["slate_date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    if "ticker" in f3.columns and len(f3):
        fcols = ["ticker", "p_M_FULL", "p_M_PP1D_OPP", "pp1d_x_opp_pen",
                 "pp1d_x_opp_pen_pk", "opp_pk_xga_prior10", "pp1d_qb",
                 "mask_rule_pp1d_qb", "mask_rule_pp1d_opp_pen",
                 "mask_rule_pp1d_opp_pkweak", "mask_rule_pp1d_opp_both",
                 "mask_rule_pp1d_hi_pp"]
        fsub = f3[[c for c in fcols if c in f3.columns]].drop_duplicates("ticker")
        sdf = sdf.merge(fsub, on="ticker", how="left")
        out["panel_shadow_overlap_rows"] = int(sdf["p_M_FULL"].notna().sum()) if "p_M_FULL" in sdf else 0
    out["available"] = True
    out["n_rows_nhl_pts_yes"] = int(len(sdf))
    out["n_tickers"] = int(sdf["ticker"].nunique()) if len(sdf) else 0
    out["n_gids"] = int(sdf["gid"].nunique()) if len(sdf) else 0
    out["n_dates"] = int(sdf["slate_date"].nunique()) if len(sdf) else 0
    out["dates"] = sorted(sdf["slate_date"].unique().tolist()) if len(sdf) else []
    out["too_short_15d"] = bool(out["n_dates"] < 15)
    out["bands"] = {}
    for band, lo, hi in BANDS:
        sub = sdf[(sdf["ask"] >= lo) & (sdf["ask"] <= hi)].copy().reset_index(drop=True)
        bcombo = {"n": int(len(sub)), "n_dates": int(sub["slate_date"].nunique()) if len(sub) else 0,
                  "posting": {}}
        if len(sub) == 0:
            out["bands"][band] = bcombo
            continue
        arms = {"ALL_YES": np.ones(len(sub), bool)}
        for col, name in [("mask_rule_pp1d_qb", "RULE_PP1D_QB"),
                          ("mask_rule_pp1d_opp_pen", "RULE_PP1D_OPP_PEN"),
                          ("mask_rule_pp1d_opp_pkweak", "RULE_PP1D_OPP_PKWEAK"),
                          ("mask_rule_pp1d_opp_both", "RULE_PP1D_OPP_BOTH"),
                          ("mask_rule_pp1d_hi_pp", "RULE_PP1D_HI_PP")]:
            if col in sub.columns:
                arms[name] = sub[col].fillna(False).to_numpy(bool)
        for post, Lcol, Fcol in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            pout = {}
            for arm_name, amask in arms.items():
                s = sub[amask].copy().reset_index(drop=True)
                if len(s) == 0:
                    pout[arm_name] = {"n": 0}
                    continue
                cs = msim.cell_stats(s, Lcol, Fcol, B=B_BOOT,
                                     seed=SEED + 13000 + len(arm_name) * 7 + len(s) * 3,
                                     rate=FEE_MAKER)
                rec = {
                    "n": int(len(s)),
                    "n_fill": int(cs["point"].get("n_fill", 0)),
                    "fill_rate": safe(cs["point"].get("fill_rate")),
                    "y_all": safe(cs["point"].get("y_all")),
                    "y_fill": safe(cs["point"].get("y_fill")),
                    "adverse_vs_all": safe(cs["point"].get("adverse_vs_all")),
                    "adverse_vs_unfilled": safe(cs["point"].get("adverse_vs_unfilled")),
                    "roi_fill_ceil": safe(cs["point"].get("roi_fill_ceil")),
                    "roi_uncond_ceil": safe(cs["point"].get("roi_uncond_ceil")),
                    "mean_L": safe(cs["point"].get("close_price")),
                    "ci_gid_roi_fill": cs.get("ci_gid", {}).get("roi_fill_ceil"),
                    "ci_date_roi_fill": cs.get("ci_date", {}).get("roi_fill_ceil"),
                    "ci_gid_adverse_vs_all": cs.get("ci_gid", {}).get("adverse_vs_all"),
                    "ci_date_adverse_vs_all": cs.get("ci_date", {}).get("adverse_vs_all"),
                }
                nf = rec["n_fill"]
                if nf >= 5:
                    filled = s[s[Fcol].astype(bool)].copy()
                    Lf = filled[Lcol].to_numpy(float)
                    cost = Lf + fee_maker_ceil(Lf)
                    profit = filled["hit"].to_numpy(float) - cost
                    rg = boot_ratio(profit, cost, filled["gid"].astype(str).to_numpy(),
                                    seed=SEED + 14000 + nf % 97, direction="gt0")
                    rd = boot_ratio(profit, cost, filled["slate_date"].astype(str).to_numpy(),
                                    seed=SEED + 14100 + nf % 97, direction="gt0")
                    rec["maker_roi_fill_ceil"] = safe(rg["roi"])
                    rec["maker_roi_ci_gid"] = rg["ci95"]
                    rec["maker_roi_ci_date"] = rd["ci95"]
                    rec["maker_p_le0_gid"] = rg["p_le0"]
                    rec["maker_p_le0_date"] = rd["p_le0"]
                    add_formal(tests, f"M_FULL|F3|{band}|{arm_name}|maker_{post}_roi_ceil",
                               "FBQ691_F3_MAKER_ROI", "F3", f"maker_{post}_roi_ceil",
                               rg["roi"], rg["ci95"], rd["ci95"], rg["p_le0"], rd["p_le0"],
                               nf, len(s),
                               {"band": band, "arm": arm_name, "model": "M_FULL",
                                "posting": post, "n_dates": int(s["slate_date"].nunique()),
                                "n_fill": nf})
                if arm_name != "ALL_YES":
                    try:
                        red = boot_as_reduction(sub, amask, Fcol, "gid", B=B_BOOT,
                                                seed=SEED + 15000 + len(arm_name) * 11 + nf)
                        rec["as_reduction_gid"] = safe(red["est"])
                        rec["as_reduction_ci_gid"] = red["ci95"]
                        if red["est"] is not None and nf >= 5:
                            add_formal(tests, f"M_FULL|F3|{band}|{arm_name}|maker_{post}_as_reduction",
                                       "FBQ691_F3_MAKER_AS", "F3", f"maker_{post}_as_reduction",
                                       red["est"], red["ci95"], red["ci95"], red["p"], red["p"],
                                       nf, len(s),
                                       {"band": band, "arm": arm_name, "posting": post,
                                        "n_dates": int(s["slate_date"].nunique()), "n_fill": nf})
                    except Exception:
                        pass
                pout[arm_name] = rec
            bcombo["posting"][post] = pout
        out["bands"][band] = bcombo
    return out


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


def compute_gates(results, tests):
    by_id = {t["id"]: t for t in tests}
    hist_b1_pass = []
    hist_cell_pass = []
    f3_mid_pass = []
    f3_roi_pass = []
    maker_as_hits = []
    deploy_diag_b1 = []
    for t in tests:
        if t.get("family") == "FBQ691_HIST_CELL" and test_pass(t):
            hist_cell_pass.append({"id": t["id"], "est": t["est"],
                                   "n_a": t.get("n_a")})
        if t.get("family") == "FBQ691_F3_MAKER_AS" and test_pass(t):
            nd = (t.get("extra") or {}).get("n_dates")
            nf = (t.get("extra") or {}).get("n_fill")
            if (nf or 0) >= 5:
                maker_as_hits.append({"id": t["id"], "est": t["est"],
                                      "n_fill": nf, "n_dates": nd,
                                      "q_bh_gid": t.get("q_bh_p_gid")})
    for arm in ARMS:
        for band, _, _ in BANDS:
            hist_ok = all(
                test_pass(by_id.get(f"{arm}|{fold}|{band}|{stat}|{metric}"))
                and (by_id.get(f"{arm}|{fold}|{band}|{stat}|{metric}", {}).get("n_a") or 0) >= MIN_FORMAL_N
                for fold in ("F1", "F2") for stat in ("points", "sog") for metric in ("dBrier", "dLogLoss")
            )
            mid_ok = all(
                test_pass(by_id.get(f"{arm}|F3|{band}|POINTS|{metric}"))
                and (by_id.get(f"{arm}|F3|{band}|POINTS|{metric}", {}).get("n_a") or 0) >= MIN_FORMAL_N
                for metric in ("dBrier", "dLogLoss")
            )
            if hist_ok:
                hist_b1_pass.append({"model": arm, "band": band})
            if mid_ok:
                f3_mid_pass.append({"model": arm, "band": band})
            roi_tests = [t for t in tests if t.get("family") in
                         ("FBQ691_F3_TAKER_ROI", "FBQ691_F3_MAKER_ROI") and
                         t["id"].startswith(f"{arm}|F3|{band}|")]
            roi_ok = [t for t in roi_tests if test_pass(t, require_dates=15)]
            if roi_ok:
                f3_roi_pass.append({"model": arm, "band": band,
                                    "ids": [t["id"] for t in roi_ok]})
            if hist_ok and (mid_ok or len(maker_as_hits) > 0):
                deploy_diag_b1.append({"model": arm, "band": band,
                                       "F3_mid_pass": bool(mid_ok),
                                       "maker_as_pass": bool(len(maker_as_hits) > 0),
                                       "F3_roi_15d": bool(len(roi_ok) > 0)})
    f3_gate = bool((results.get("data_coverage", {}) or {}).get("f3_coverage_gate"))
    history_has_kalshi_mid = False
    hist_pass_both = bool(hist_b1_pass and history_has_kalshi_mid)
    EDGE = bool(hist_pass_both and bool(f3_mid_pass) and bool(f3_roi_pass) and f3_gate)
    DEPLOYABLE_FIX = bool(hist_pass_both and f3_gate and (bool(f3_mid_pass) or bool(maker_as_hits)))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "hist_b1_pass": hist_b1_pass, "n_hist_b1_pass": len(hist_b1_pass),
        "hist_cell_pass": hist_cell_pass, "n_hist_cell_pass": len(hist_cell_pass),
        "hist_kalshi_mid_baseline_available": history_has_kalshi_mid,
        "hist_both_baselines_pass": hist_pass_both,
        "f3_mid_pass": f3_mid_pass, "n_f3_mid_pass": len(f3_mid_pass),
        "f3_roi_pass": f3_roi_pass, "n_f3_roi_pass": len(f3_roi_pass),
        "maker_as_hits": maker_as_hits, "n_maker_as_hits": len(maker_as_hits),
        "deployable_b1_diagnostic": deploy_diag_b1,
        "f3_coverage_gate": f3_gate,
        "note": ("Strict prompt gate: EDGE requires beating BOTH real-vig B1_market_close AND "
                 "Kalshi mid on F1/F2 OOS dual-metric Brier/log-loss (clustered CI>0, BH q<=0.05) "
                 "AND positive net-fee F3 real-ask/maker fill-conditional ROI on 15+ ET Dec-2026 "
                 "slate_dates. No historical Kalshi mid exists for 2023-26 NHL props (quote_time_log "
                 "starts 2026-12-03), so both-baseline F1/F2 is unverifiable and never certified; "
                 "F1/F2 scores below use real-vig consensus_main B1_market_close only. F3 KXNHLPTS "
                 "covers 14 settled ET dates (<15) and KXNHLSOG has zero quotes/results; strict "
                 "verdict is therefore NO EDGE unless both-baseline and 15-date gates structurally "
                 "pass (they cannot here); actual B1/mid/ROI diagnostics are reported."),
    }

def run_frozen_eval(f3, pcol, variant):
    log("running frozen_evaluator + blind_recompute on primary F3 taker rows ...")
    fsum = {"preds_rows": 0, "variant": variant}
    blind = None
    try:
        sub = f3[f3["band"] == "35_70"].copy()
        if len(sub) < 40:
            sub = f3.copy()
        if len(sub) < 40:
            fsum["error"] = "fewer than 40 primary rows"
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": sub["y"].astype(int).to_numpy(),
            "p_market": np.clip(sub["ask"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(sub[pcol].to_numpy(float), 0.005, 0.995),
            "p_close": np.clip(sub["fair"].to_numpy(float), 0.005, 0.995),
            "date": sub["date"].astype(str).to_numpy(),
            "gid": sub["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        fsum["n_dates"] = int(sub["date"].nunique())
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", TMP_PREDS,
               "--study-id", "FBQ691", "--variant-id", variant,
               "--family", STEM, "--status", "discard",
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
                blind = {k: bj.get(k) for k in
                         ["result", "tol", "n_recomputed", "split", "comparisons",
                          "blocks", "notes"] if k in bj}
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
    return fsum, blind


def pbp_pp_share_audit():
    p = os.path.join(ROOT, "research", "ideas", "data_dig", "clean",
                     "nhl_pbp_2026-10-07_2026-11-30.parquet")
    out = {"path": "research/ideas/data_dig/clean/nhl_pbp_2026-10-07_2026-11-30.parquet"}
    if not os.path.exists(p):
        out["available"] = False
        return out
    try:
        con = duckdb.connect()
        df = con.execute(f"""
            SELECT situation, count(*) n FROM read_parquet('{p}')
            WHERE lower(type) = 'shot-on-goal' GROUP BY 1
        """).fetchdf()
        con.close()
        n5, npp, noth = 0, 0, 0
        for r in df.itertuples(index=False):
            code = str(r.situation).zfill(4)
            try:
                ag, ask = int(code[0]), int(code[1])
                ask2, hg = int(code[2]), int(code[3])
            except Exception:
                continue
            if code == "1551" or (ask == 5 and ask2 == 5 and ag == 1 and hg == 1):
                n5 += int(r.n)
            elif ag == 1 and hg == 1 and ask != ask2:
                npp += int(r.n)
            else:
                noth += int(r.n)
        tot = n5 + npp + noth
        out.update({"available": True, "shot_on_goal_events": int(tot),
                    "five_v_five_events": int(n5), "pp_events": int(npp),
                    "other_events": int(noth),
                    "five_v_five_share": safe(n5 / max(tot, 1), 4),
                    "pp_share": safe(npp / max(tot, 1), 4)})
    except Exception as e:
        out["available"] = False
        out["error"] = str(e)
    return out


def fmt(x, nd=4):
    if x is None:
        return "-"
    try:
        return f"{float(x):.{nd}f}"
    except Exception:
        return str(x)


def ci_txt(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def write_report(res):
    g = res["gates"]
    cov = res["data_coverage"]
    L = []
    L.append("# FBQ-691 — NHL F3 Hidden Locks: Causal PP1-Quarterback Defenseman TOI Share x Opponent PK xGA/60 & Minor-Penalty Rate (KXNHLPTS/KXNHLSOG)")
    L.append("")
    L.append(f"- Study: **FBQ-691**; generated: {res['generated']}; seed: {SEED}; bootstrap B: {B_BOOT}.")
    L.append(f"- Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}).")
    L.append(f"- Study question: causal PP1 quarterback defenseman TOI share x opponent PK weakness (xGA/60 per minor penalty / penalty rate) on 35-70c YES hidden locks in KXNHLPTS/KXNHLSOG, strictly vs B1_market_close (F1/F2) and Kalshi mid (F3).")
    L.append("")
    L.append("## 1. Method")
    L.append("- **Causal PP1-D QB definition (strictly prior):** `pos_D==1`; within each team-game, rank defensemen by prior 10-game PP TOI share (`pp_share_prior`); `pp1d_qb` = top-1 D on team with `pp_share_prior >= 0.30`; training-fold/season `q_pp_d60` = 60th percentile of D `pp_share_prior` (2023-24..2025-26). Features: `pp1d_share=pos_D*pp_share_prior`, `pp1d_toi`, `pp1d_toi_frac`, `pp1d_rel_team`, `pp1d_drank`, `pp1d_qb`, plus opponent `opp_pens_prior10`, `opp_pk_xga_prior10 = opp_ppg_against_prior10 / clip(opp_pens_prior10,0.5)` normalized and 16 composite interactions (e.g. `pp1d_x_opp_pen`, `pp1d_x_opp_pk_xga`, `pp1d_x_opp_pen_pk`, `pp1d_toi_x_opp_pen`, `d_assist_x_pp1d_opp_pen`, `d_point_x_pp1d_opp_pk`, `d_sog_x_pp1d_opp_pen_pk`, `pp1d_pace_weak`).")
    L.append("- **Exact discrete decomposition:** latent Hurdle-Poisson FFT convolution (SOG = SOG_5v5 + SOG_PP1; PTS = G + A1 + A2 with A1:A2 = 60:40), Kmax=60, NFFT=256; component intensities conditioned on prior usage (5v5/PP TOI), PP1 usage, opponent penalty rate, opponent PK xGA/60, trailing-script score effects and PP conversion. Per-player 5v5/PP1 counts are latent (raw PBP/shifts offloaded), anchored to observable strictly-prior covariates and total outcomes.")
    L.append("- **Arms:** `EXACT_PMF` direct FFT probability; residual logistic over market logit (`M_CORE`, `M_PP1D_OPP`, `M_DEC`, `M_CREATIVE`, `M_FULL`) with standardized strictly-prior features; fitted on F1 train 2023-24, F2 train 2023-24..2024-25, F3 train 2023-24..2025-26. F1/F2: vs **B1_market_close** (real-vig multi-book consensus in `fs_nhl_contracts_features`: over/under decimal includes vig, `market_p` de-vig fair, books>=2). F3: vs real Kalshi **mid** (`(yes_bid+yes_ask)/2`) and net-fee real-ask taker ROI from `quote_time_log` + `results.jsonl`, spread<=0.05 both sides, exact ceil taker fees, DNP/unmatched excluded.")
    L.append("- **Multiplicity:** all formal tests use gid- and ET slate_date-clustered B=2000 bootstrap, BH q<=0.05 (primary) and Holm; clustered CI must exclude 0 in both cluster dimensions.")
    L.append("")
    L.append("## 2. Data & coverage")
    L.append(f"- Historical F1/F2 real-vig YES contracts (2023-24..2025-26): **{cov['hist_rows_after_filters']:,}** rows after filters; bands={cov['hist_band_counts']}; by season/stat/band=`{json.dumps(cov['hist_rows_by_season_stat_band'])[:700]}`.")
    L.append(f"- Historical filters: Nov 28-29 excluded={cov['hist_filters']['nov_28_29_excluded']}, books<2 excluded={cov['hist_filters']['books_lt2_excluded']}, ask/vig/fair excluded={cov['hist_filters']['ask_vig_fair_excluded']}; `translated_main_fair` rows used = **0** (banned synthetic-ask); ask is real-vig book decimal odds, fair is de-vigged `market_p`.")
    L.append(f"- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): global joined Dec rows={cov['global_f3']['quote_time_log_dec_rows_joined']:,}, ticker-sides={cov['global_f3']['quote_time_log_dec_ticker_sides']:,}, ET dates={cov['global_f3']['quote_time_log_dec_et_dates']} ({cov['global_f3']['quote_time_log_dec_min']}..{cov['global_f3']['quote_time_log_dec_max']}); results Dec rows={cov['results_dec']['results_dec_rows']:,}, tickers={cov['results_dec']['results_dec_tickers']:,}, ET dates={cov['results_dec']['results_dec_et_dates']}; global F3 coverage gate={cov['f3_coverage_gate']}.")
    L.append(f"- **KXNHLSOG has zero quotes/results in Dec-2026 F3 store** (series audit `{json.dumps(cov['global_f3']['series_joined_counts'])}`; NHL quote series `{json.dumps(cov['global_f3']['nhl_quote_series'])}`); F3 is structurally **KXNHLPTS-only** (SOG hypothesis cannot be tested in F3, disclosed).")
    L.append(f"- F3 KXNHLPTS YES legs: paired tickers={cov['f3_nhl']['paired_tickers_after_both_sides']}, box-matched={cov['f3_nhl']['box_matched_tickers']}, DNP/unmatched excluded={cov['f3_nhl']['dnp_or_unmatched_excluded']}, box-vs-result agreement={fmt(cov['f3_nhl']['box_outcome_agreement'],4)}, legs after ask/spread={cov['f3_nhl']['legs_after_ask_spread']:,} over **{cov['f3_nhl']['legs_dates']} ET dates**; bands={cov['f3_nhl']['legs_band_counts']}. KXNHLPTS has **{cov['f3_nhl']['legs_dates']} settled ET dates (<15)**, so per-cell EDGE 15-date gate cannot be met.")
    L.append(f"- F3 exact ceil taker fee, DNP/unmatched excluded, spread<=0.05 both sides; maker check uses `fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` offloaded, never opened). League PBP PP-shot-share audit (2026-27): `{json.dumps(res.get('pbp_pp_share_audit', {}))}`. `data/odds_hist.db` opened `?mode=ro` audit only: `{json.dumps(cov.get('odds_hist_readonly_audit', {}))}`.")
    L.append(f"- Feature coverage hist/f3: `{json.dumps(res.get('feature_coverage', {}))[:900]}`.")
    L.append("")
    L.append("## 3. Decomposition model audit")
    for key, mod in res.get("decomp_models", {}).items():
        L.append(f"- **{key}**: n_train={mod.get('n_train')}, nll={fmt(mod.get('nll'),4)}, opt_ok={mod.get('opt_ok')}, components={mod.get('components')}, component_mean={mod.get('train_component_mean')}, total_mean={fmt(mod.get('train_total_mean'),4)}, implied_pp_share={fmt(mod.get('train_implied_pp_share'),4)}, implied_assist_share={fmt(mod.get('train_implied_assist_share'),4)}, hurdle_pi_mean={mod.get('hurdle_pi_mean')}, empirical_zero={fmt(mod.get('train_empirical_zero_rate'),4)}, model_zero={fmt(mod.get('train_model_zero_rate'),4)}.")
    L.append("")
    L.append("## 4. F1/F2 OOS probability results (vs B1_market_close; delta>0 = model beats B1)")
    for fold in ("F1", "F2"):
        L.append(f"### {fold}")
        L.append("| Stat | Band | Model | n | Model Brier | Market Brier | dBrier | dBrier CI(gid) | dLogLoss | dLL CI(gid) |")
        L.append("|---|---|---|---:|---:|---:|---:|---|---:|---|")
        for stat in ("ALL", "points", "sog"):
            d = res["hist_results"].get(fold, {}).get(stat, {})
            for band, _, _ in BANDS:
                for arm in ARMS:
                    rec = d.get(f"{band}|{arm}")
                    if not rec or rec.get("n", 0) == 0:
                        continue
                    if band == "35_70" and arm not in ("EXACT_PMF", "M_PP1D_OPP", "M_DEC", "M_FULL"):
                        continue
                    L.append(f"| {stat} | {band} | {arm} | {rec['n']:,} | {fmt(rec['brier_model'],4)} | {fmt(rec['brier_market'],4)} | {fmt(rec['dBrier'],5)} | {ci_txt(rec['dBrier_ci_gid'],4)} | {fmt(rec['dLogLoss'],5)} | {ci_txt(rec['dLogLoss_ci_gid'],4)} |")
        L.append("")
    L.append("### 4b. Targeted PP1-D QB x opponent-penalty/PK cells (35-70 band, 35-70 contract rows)")
    L.append("| Fold | Stat | Cell | Model | n | hit | Model Brier | Market Brier | dBrier | dBrier CI(gid) | dLogLoss | dLL CI(gid) |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|")
    for fold in ("F1", "F2"):
        for stat in ("points", "sog"):
            d = res["hist_results"].get(fold, {}).get(stat, {})
            for cell in ("PP1D_QB", "PP1D_QB_OPP_PEN", "PP1D_QB_OPP_PKWEAK", "PP1D_QB_OPP_BOTH"):
                for arm in ("M_PP1D_OPP", "M_FULL"):
                    rec = d.get(f"CELL_{cell}|{arm}")
                    if not rec or rec.get("n", 0) == 0:
                        continue
                    L.append(f"| {fold} | {stat} | {cell} | {arm} | {rec['n']:,} | {fmt(rec.get('hit'),4)} | {fmt(rec.get('brier_model'),4)} | {fmt(rec.get('brier_market'),4)} | {fmt(rec.get('dBrier'),5)} | {ci_txt(rec.get('dBrier_ci_gid'),4)} | {fmt(rec.get('dLogLoss'),5)} | {ci_txt(rec.get('dLogLoss_ci_gid'),4)} |")
            cc = d.get("cell_counts") if "cell_counts" in d else res["hist_results"].get(fold, {}).get(f"{stat}_cell_counts", {})
            if cc:
                L.append(f"- {fold} {stat} cell coverage: `{json.dumps(cc)[:500]}`")
    L.append("")
    L.append("### 4c. Creative univariate t2735u candidates (35-70 band, F1/F2 OOS)")
    cs = res.get("creative_univariate", {})
    if cs:
        rows_cre = []
        for cand, fd in cs.items():
            vals = []
            for fold in fd.values():
                for st, rec in fold.items():
                    if rec.get("dBrier") is not None:
                        vals.append(rec["dBrier"])
            if vals:
                rows_cre.append((float(np.mean(vals)), cand, len(vals)))
        rows_cre.sort(reverse=True)
        L.append("| Candidate | mean dBrier (35-70 OOS) | n_fold_stats | sample |")
        L.append("|---|---:|---:|---|")
        for m, cand, k in rows_cre[:16]:
            sample = cs[cand]
            L.append(f"| {cand} | {fmt(m,5)} | {k} | `{json.dumps(sample)[:260]}` |")
    L.append("")
    L.append("## 5. F3 Dec-2026 real Kalshi KXNHLPTS YES (vs Kalshi mid + real-ask taker ROI)")
    L.append("| Model | Band | Arm | n | n_dates | hit | mean_ask | mean_model | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier vs mid | dLL vs mid |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for tag in ARMS:
        for band, _, _ in BANDS:
            bd = res["f3_study"]["models"].get(tag, {}).get(band, {})
            for arm_name in F3_ARMS:
                rec = bd.get(arm_name)
                if not rec or rec.get("n", 0) == 0:
                    continue
                if tag not in ("EXACT_PMF", "M_PP1D_OPP", "M_FULL") and arm_name not in ("ALL_YES", "POS_EDGE"):
                    continue
                L.append(f"| {tag} | {band} | {arm_name} | {rec['n']:,} | {rec.get('n_dates',0)} | {fmt(rec.get('hit'),4)} | {fmt(rec.get('mean_ask'),4)} | {fmt(rec.get('mean_model'),4)} | {fmt(rec.get('taker_roi_ceil'),4)} | {ci_txt(rec.get('roi_ci_gid'),4)} | {ci_txt(rec.get('roi_ci_date'),4)} | {fmt(rec.get('dBrier'),5)} | {fmt(rec.get('dLogLoss'),5)} |")
    L.append(f"- F3 band counts: `{json.dumps(res['f3_study'].get('f3_band_counts', {}))}`; rule quantiles: `{json.dumps(res['f3_study'].get('rules', {}))}`.")
    L.append("")
    L.append("## 6. Multiplicity, gates, and verdict")
    fs = res["formal_summary"]
    L.append(f"- Formal tests={fs['n_tests']}; BH q<=0.05 gid={fs['n_q_bh_gid_le05']}, date={fs['n_q_bh_date_le05']}; Holm gid={fs['n_holm_gid_le05']}; by-family: `{json.dumps(fs.get('by_family', {}))[:900]}`.")
    L.append(f"- Historical B1 dual-metric arms/bands passing={len(g['hist_b1_pass'])}: `{json.dumps(g['hist_b1_pass'])[:500]}`; targeted cell passes={len(g['hist_cell_pass'])}; F3 Kalshi-mid passes={len(g['f3_mid_pass'])}: `{json.dumps(g['f3_mid_pass'])[:400]}`; F3 ROI 15+date passes={len(g['f3_roi_pass'])}; maker AS reduction hits={len(g['maker_as_hits'])}.")
    L.append(f"- Historical both-baseline verification unavailable (no 2023-26 Kalshi mid); hist both-baseline pass={g['hist_both_baselines_pass']}. F3 KXNHLPTS 14 settled ET dates (<15) and KXNHLSOG zero quotes/results; f3 coverage gate={g['f3_coverage_gate']}.")
    L.append(f"- Gate note: `{g['note']}`")
    L.append(f"- **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}).")
    L.append("")
    L.append("## 7. Maker adverse-selection simulation (strict min ask<=L at bid, fill-conditional)")
    ms = res.get("maker_sim", {})
    L.append(f"- Source `{ms.get('source')}`; rows={ms.get('n_rows_nhl_pts_yes')}, tickers={ms.get('n_tickers')}, gids={ms.get('n_gids')}, ET dates={ms.get('n_dates')} (<15 => diagnostic only, no maker-ROI claim); `raw_shadow_quotes_db_used=False`.")
    L.append("| Band | Posting | Mask | n | n_fill | fill_rate | y_all | y_fill | adverse_vs_all | maker ROI fill | CI(gid) | CI(date) |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|")
    for band in ("ALL", "35_70"):
        bc = ms.get("bands", {}).get(band, {})
        for post in ("bid", "bid1c"):
            pm = bc.get("posting", {}).get(post, {})
            for arm_name in F3_ARMS:
                p = pm.get(arm_name)
                if not p or p.get("n", 0) == 0:
                    continue
                if post == "bid1c" and arm_name not in ("ALL_YES", "RULE_PP1D_OPP_BOTH"):
                    continue
                L.append(f"| {band} | {post} | {arm_name} | {p.get('n')} | {p.get('n_fill')} | {fmt(p.get('fill_rate'),4)} | {fmt(p.get('y_all'),4)} | {fmt(p.get('y_fill'),4)} | {fmt(p.get('adverse_vs_all'),4)} | {fmt(p.get('maker_roi_fill_ceil'),4)} | {ci_txt(p.get('maker_roi_ci_gid'),4)} | {ci_txt(p.get('maker_roi_ci_date'),4)} |")
    L.append("")
    L.append("## 8. Frozen evaluator / blind recompute")
    fe = res.get("frozen_evaluator", {})
    br = res.get("blind_recompute") or {}
    L.append(f"- Primary F3 rows={fe.get('preds_rows')}, variant={fe.get('variant')}, n_dates={fe.get('n_dates')}, frozen metrics: `{json.dumps(fe.get('metrics', {}))[:700]}`; blind_recompute result={br.get('result')}. Temporary prediction dumps deleted.")
    L.append("")
    L.append("## 9. Guardrails & limitations")
    L.append("- Read-only derived parquet/JSONL only; DBs opened strictly read-only `?mode=ro` for audit only; zero writes/INSERT/UPDATE/VACUUM; zero `translated_main_fair`/synthetic-ask rows; real-vig `consensus_main`/book fair + real Kalshi YES/NO asks; ET slate_date joins; Nov 28-29 excluded; DNP excluded; exact ceil taker fees; B=2000 gid/date clustered bootstrap; BH+Holm multiplicity; zero live wiring/bets/APIs/secrets/git commit/push.")
    L.append("- Structural limits: no historical F1/F2 Kalshi mid (quote_time_log starts 2026-12-03) => strict both-baseline F1/F2 unverifiable; KXNHLSOG absent from F3 store => F3 H1 SOG leg untestable; KXNHLPTS F3 has 14 settled ET dates (<15) => strict 15-date ROI gate fails; raw NHL PBP/shifts archived => 5v5/PP1 components latent.")
    L.append(f"- Artifacts: script `{STEM}.py`, JSON `{STEM}.json`, report `{STEM}.md`, 5-line verified summary appended to `MASTER_FINDINGS.md`.")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"Wrote report {MD_PATH}")

def append_master(res):
    g = res["gates"]
    cov = res["data_coverage"]
    fs = res["formal_summary"]
    f3m = res.get("f3_study", {}).get("models", {})
    mfull_all = f3m.get("M_FULL", {}).get("ALL", {}).get("ALL_YES", {})
    mfull_35 = f3m.get("M_FULL", {}).get("35_70", {}).get("ALL_YES", {})
    mpp_35 = f3m.get("M_PP1D_OPP", {}).get("35_70", {}).get("RULE_PP1D_OPP_PEN", {})
    if os.path.exists(MASTER_PATH):
        try:
            txt = open(MASTER_PATH, encoding="utf-8", errors="ignore").read()
            if "## FBQ-691 verified summary" in txt:
                log("MASTER_FINDINGS already has FBQ-691 summary; skip duplicate append")
                return
        except Exception:
            pass
    lines = [
        f"## FBQ-691 verified summary ({datetime.now(ET).strftime('%Y-%m-%d')})",
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); causal PP1 quarterback defenseman TOI share x opponent minor-penalty rate / PK xGA/60 with exact Hurdle-Poisson FFT components (SOG=SOG_5v5+SOG_PP1; PTS=G+A1+A2) and residual logistic arms; F1/F2 real-vig consensus B1_market_close (translated_main_fair rows used=0), F3 Dec-2026 real Kalshi KXNHLPTS YES asks spread<=0.05 exact ceil fees DNP excluded; KXNHLSOG has zero F3 quotes/results; strict both-baseline F1/F2 unverifiable (no historical Kalshi mid) and F3 KXNHLPTS has 14 settled ET dates (<15), so strict gates not certifiable.",
        f"2. **Coverage/multiplicity:** hist rows={cov['hist_rows_after_filters']:,}, bands={cov['hist_band_counts']}; formal tests={fs['n_tests']}, BH gid<=0.05={fs['n_q_bh_gid_le05']}, date<=0.05={fs['n_q_bh_date_le05']}, Holm gid={fs['n_holm_gid_le05']}; hist B1 dual-metric arms/bands passing={len(g['hist_b1_pass'])}, targeted PP1D cell passes={len(g['hist_cell_pass'])}, F3 Kalshi-mid passes={len(g['f3_mid_pass'])}, F3 ROI 15+date passes={len(g['f3_roi_pass'])}; decomposition component audit in JSON (PBP offloaded; per-player component counts latent).",
        f"3. **F3 KXNHLPTS YES real-ask taker:** M_FULL ALL_YES ALL n={mfull_all.get('n',0)} dates={mfull_all.get('n_dates',0)} ROI={fmt(mfull_all.get('taker_roi_ceil'),4)} CI_gid={ci_txt(mfull_all.get('roi_ci_gid'),4)}; M_FULL 35_70 ALL_YES n={mfull_35.get('n',0)} dates={mfull_35.get('n_dates',0)} ROI={fmt(mfull_35.get('taker_roi_ceil'),4)}; M_PP1D_OPP 35_70 PP1D+opp-pen n={mpp_35.get('n',0)} dates={mpp_35.get('n_dates',0)} ROI={fmt(mpp_35.get('taker_roi_ceil'),4)}; F3 KXNHLPTS-only 14 ET dates.",
        f"4. **Maker sim & guardrails:** maker_fill_simulator.py on fbq404_work/shadow_sim.parquet NHL KXNHLPTS YES rows={res['maker_sim'].get('n_rows_nhl_pts_yes')}, dates={res['maker_sim'].get('n_dates')} (<15 => diagnostic only), strict min ask<=L fill-conditional E[y|ask_crosses_bid_pretip]/ROI priced; zero translated_main_fair rows; ET slate_date joins, Nov 28-29/DNP excluded; data/odds_hist.db ?mode=ro audit only (zero writes); raw shadow_quotes.db not opened; frozen_evaluator+blind_recompute run then temp dumps deleted.",
        f"5. **Artifacts/limits:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this 5-line append; no live wiring/API/secrets/bets/git push; raw NHL PBP/shifts archived so 5v5/PP1 component split is latent and anchored to causal PP1-D/opponent-PK/score usage covariates.",
    ]
    with open(MASTER_PATH, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("Appended 5-line verified summary to MASTER_FINDINGS.md")

def main():
    log("FBQ-691 start")
    for path in (JSON_PATH, MD_PATH):
        if os.path.exists(path):
            rel = os.path.relpath(path, ROOT)
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", rel],
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"NO-OVERWRITE GUARD: {rel} is git-tracked; aborting")
    log("Parsing nhl_box (2026-27)...")
    box_team, box_player, n_box = parse_box_data()
    log(f"Box rows: team={len(box_team)}, player={len(box_player)}, files={n_box}")
    log("Building causal team panel...")
    team_all, team_meta, base_consts = build_team_panel(box_team)
    log(f"Team panel rows={len(team_all)}, seasons={team_meta['team_panel_seasons']}")
    log("Building causal player panel...")
    pf, pf_audit = build_player_panel(box_player, team_all, base_consts)
    log(f"Player panel rows={len(pf)}, box appended={pf_audit['box_player_rows_added']}")
    log("Building historical real-vig legs...")
    hist, hist_audit = load_hist_legs(pf)
    log("Auditing Dec-2026 F3 coverage + loading F3 KXNHLPTS legs...")
    res_map, res_counts = load_results_map()
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y": list(res_map.values())})
    global_cov = global_f3_coverage(res_df)
    res_audit = results_dec_audit()
    kalshi_team_map = load_kalshi_game_map(box_team)
    log(f"Kalshi game map rows={len(kalshi_team_map)}")
    f3, f3_audit = load_f3_legs(pf, box_player, kalshi_team_map, res_map, global_cov, res_audit)
    f3_coverage_gate = bool(
        global_cov["quote_time_log_dec_et_dates"] >= 15 and
        global_cov["quote_time_log_dec_ticker_sides"] >= 23000 and
        res_audit["results_dec_et_dates"] >= 15
    )
    log(f"F3 coverage: global_dec_ticker_sides={global_cov['quote_time_log_dec_ticker_sides']:,}, dec_et_dates={global_cov['quote_time_log_dec_et_dates']}, gate={f3_coverage_gate}; KXNHLPTS legs={len(f3)}, dates={f3_audit.get('legs_dates')}")

    # Fit exact Hurdle-Poisson FFT decomposition models
    models = {}
    model_summary = {}
    fit_specs = [("F1", ["2023-24"], ["points", "sog"]),
                 ("F2", ["2023-24", "2024-25"], ["points", "sog"]),
                 ("F3", ALL_HIST_SEASONS, ["points"])]
    for fname, train_seasons, stats in fit_specs:
        tr_pf = pf[pf["season"].isin(train_seasons)].copy()
        for stat in stats:
            log(f"Fitting exact Hurdle-Poisson FFT model fold={fname} stat={stat} ...")
            mod = decomp_fit(tr_pf, stat, seed=SEED + (0 if fname == "F1" else 1000 if fname == "F2" else 2000))
            models[(fname, stat)] = mod
            model_summary[f"{fname}|{stat}"] = {
                k: safe(v, 6) if isinstance(v, (int, float, np.floating, np.integer)) else v
                for k, v in mod.items() if k not in ("W", "H", "med", "x_mu", "x_sd", "lb_mu", "lb_sd")
            }
            log(f"  {fname}|{stat}: train_n={mod['n_train']}, nll={fmt(mod['nll'],4)}, component_mean={mod['train_component_mean']}, implied_pp_share={mod['train_implied_pp_share']}, implied_assist_share={mod['train_implied_assist_share']}")

    _fcov_cols = ["pp_share_prior", "pp1d_qb", "pp1d_drank", "pp_share_prior",
                  "opp_pens_prior10", "opp_pk_xga_prior10", "team_pp_opps_prior10",
                  "trail_script", "team_trail2_prior10", "team_close_prior10",
                  "sog60_10", "pp_toi_prior", "pp1d_x_opp_pen",
                  "pp1d_x_opp_pen_pk"]
    feature_cov = {
        "hist": {c: safe(pd.to_numeric(hist[c], errors="coerce").notna().mean(), 4)
                 for c in _fcov_cols if c in hist.columns},
        "f3": {c: safe(pd.to_numeric(f3[c], errors="coerce").notna().mean(), 4)
               for c in _fcov_cols if c in f3.columns} if len(f3) else {},
    }

    tests = []
    log("Running F1/F2 walk-forward OOS evaluation vs B1_market_close...")
    hist_results, pred_cache, creative_summary = run_hist_study(hist, pf, models, tests)
    log(f"Hist evaluations done; formal tests so far={len(tests)}")
    log("Running F3 evaluation on real Kalshi KXNHLPTS YES...")
    f3_study, f3 = run_f3_study(f3, hist, pf, models, tests)
    log(f"F3 evaluation done; formal tests so far={len(tests)}")
    log("Running shadow_sim maker simulation...")
    maker_sim = run_maker_sim(f3, tests)
    log(f"Maker sim done; formal tests so far={len(tests)}")
    apply_multiplicity(tests)
    by_family = {}
    for fam in sorted(set(t["family"] for t in tests)):
        by_family[fam] = {
            "n": int(sum(1 for t in tests if t["family"] == fam)),
            "q_bh_gid_le05": int(sum(1 for t in tests if t["family"] == fam and
                                     t.get("q_bh_p_gid") is not None and t["q_bh_p_gid"] <= 0.05)),
            "q_bh_date_le05": int(sum(1 for t in tests if t["family"] == fam and
                                       t.get("q_bh_p_date") is not None and t["q_bh_p_date"] <= 0.05)),
        }
    formal_summary = {
        "n_tests": int(len(tests)),
        "n_q_bh_gid_le05": int(sum(1 for t in tests if t.get("q_bh_p_gid") is not None and t["q_bh_p_gid"] <= 0.05)),
        "n_q_bh_date_le05": int(sum(1 for t in tests if t.get("q_bh_p_date") is not None and t["q_bh_p_date"] <= 0.05)),
        "n_holm_gid_le05": int(sum(1 for t in tests if t.get("p_holm_p_gid") is not None and t["p_holm_p_gid"] <= 0.05)),
        "by_family": by_family,
    }
    data_coverage = {
        "box_files_scanned": int(n_box),
        "dataset_rows": int(pf_audit["dataset_rows"]),
        "player_panel_rows": int(pf_audit["panel_rows"]),
        "box_player_rows_added": int(pf_audit["box_player_rows_added"]),
        "team_panel": team_meta,
        "hist_rows_after_filters": int(hist_audit["after_filters_rows"]),
        "hist_band_counts": hist_audit["band_counts"],
        "hist_rows_by_season_stat_band": hist_audit["rows_by_season_stat_band"],
        "hist_filters": hist_audit,
        "global_f3": global_cov,
        "results_dec": res_audit,
        "f3_nhl": f3_audit,
        "f3_coverage_gate": f3_coverage_gate,
        "odds_hist_readonly_audit": audit_odds_hist_readonly(),
        "translated_main_fair_rows_used": 0,
    }
    gates = compute_gates({"data_coverage": data_coverage}, tests)
    log(f"Gates: verdict={gates['verdict']} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}")
    log("Running frozen evaluator + blind recompute...")
    pcol_primary = "p_M_FULL" if "p_M_FULL" in f3.columns else ("p_EXACT_PMF" if "p_EXACT_PMF" in f3.columns else "fair")
    fsum, blind = run_frozen_eval(f3, pcol_primary, "FBQ691_PRIMARY_F3_OOS_35_70")
    res = {
        "study": STUDY,
        "generated": str(pd.Timestamp.now(tz=ET)),
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "fit_config": {"max_fit": MAX_FIT, "maxiter": FIT_MAXITER, "kmax": KMAX,
                       "nfft": NFFT, "a1_share": A1_SHARE, "a2_share": A2_SHARE},
        "guardrails": {
            "synthetic_ask_roi_banned": True,
            "translated_main_fair_used": 0,
            "f1_f2_price_source": "real-vig multi-book sportsbook consensus (fs_nhl_contracts_features)",
            "f3_real_kalshi": True,
            "et_slate_date_joins": True,
            "nov_28_29_excluded": True,
            "maker_sim": "maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask<=L)",
            "sqlite_opened": "data/odds_hist.db read-only (?mode=ro) audit only",
            "odds_hist_readonly_audit": data_coverage.get("odds_hist_readonly_audit"),
            "fs_nhl_base_present": False,
            "raw_nhl_pbp_available": False,
            "fs_nhl_panel_substituted": "fs_nhl_dataset.parquet + fs_nhl_contracts_features.parquet + nhl_box/*.json + team_games.pkl",
            "component_counts_latent": True,
        },
        "feature_groups": {"CTX": CTX, "CORE": CORE, "SCORE_PP": SCORE_PP,
                           "DECOMP_FEATS": DECOMP_FEATS,
                           "PP1D_BASIC": PP1D_BASIC,
                           "PP1D_OPP_BLOCK": PP1D_OPP_BLOCK,
                           "t2735u_new": T2735U_NEW,
                           "arm_feats": {k: v for k, v in ARM_FEATS.items()}},
        "feature_coverage": feature_cov,
        "decomp_models": model_summary,
        "pbp_pp_share_audit": pbp_pp_share_audit(),
        "creative_univariate": creative_summary,
        "data_coverage": data_coverage,
        "hist_results": hist_results,
        "f3_study": f3_study,
        "maker_sim": maker_sim,
        "formal_tests": tests,
        "formal_summary": formal_summary,
        "gates": gates,
    }
    res["frozen_evaluator"] = fsum
    res["blind_recompute"] = blind
    res = to_jsonable(res)
    if not SMOKE:
        with open(JSON_PATH, "w") as fh:
            json.dump(res, fh, indent=1)
        write_report(res)
        append_master(res)
    for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
        if os.path.exists(pth):
            try:
                os.remove(pth)
            except Exception:
                pass
    print(json.dumps({
        "study": STUDY,
        "verdict": gates["verdict"],
        "EDGE": gates["EDGE"],
        "DEPLOYABLE_FIX": gates["DEPLOYABLE_FIX"],
        "hist_rows": hist_audit["after_filters_rows"],
        "f3_legs": f3_audit.get("legs_after_ask_spread"),
        "f3_dates": f3_audit.get("legs_dates"),
        "f3_coverage_gate": f3_coverage_gate,
        "formal_tests": formal_summary["n_tests"],
        "bh_gid_le05": formal_summary["n_q_bh_gid_le05"],
        "hist_b1_pass": len(gates["hist_b1_pass"]),
        "f3_mid_pass": len(gates["f3_mid_pass"]),
        "f3_roi_pass": len(gates["f3_roi_pass"]),
        "maker_rows": maker_sim.get("n_rows_nhl_pts_yes"),
        "frozen_metrics": fsum.get("metrics"),
        "blind_result": (blind or {}).get("result"),
        "json": JSON_PATH,
        "md": MD_PATH,
    }, indent=1))
    log("FBQ-691 done")


if __name__ == "__main__":
    main()
