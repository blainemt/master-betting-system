#!/usr/bin/env python3
"""FBQ-557: NHL Score-Effects Trailing-Team Shot Surge:
Underdog ML/Spread Loss x Top-Line Skater SOG YES Negative-Correlation Stack.

Research only. Zero live wiring, zero bets/API calls, no credential reads.
All new files stay under research/freebuff_runs/; intermediate prediction dumps
are deleted after frozen_evaluator + blind_recompute.

CoS-064 guardrails enforced:
  1. NO synthetic-ask ROI: translated_main_fair (fair == ask) rows are BANNED.
     F1/F2 use real-vig multi-book sportsbook consensus in
     fs_nhl_contracts_features.parquet (over/under decimal odds include vig;
     market_p is proportional de-vig fair; books >= 2).
     F3 uses real Kalshi asks from quote_time_log (spread <= 0.05 both sides,
     exact ceil taker fee, DNP/unmatched excluded). KXNHLSOG has NO series in
     the Dec-2026 store (audited); F3 real-ask player test is KXNHLPTS-only.
  2. ET slate_date joins everywhere (UTC start times converted to
     America/New_York); Nov 28-29 excluded; full multi-date Dec-2026 F3
     coverage audited from quote_time_log + results.jsonl (15+ ET dates,
     23k+ ticker-sides).
  3. ANY maker ROI/EDGE claim uses FBQ-400 maker_fill_simulator.py against
     fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c;
     fill-conditional E[y | ask_crosses_bid_pretip], B=2000 gid/date clustered).
     Raw shadow_quotes.db is NOT opened (offloaded by Backup Bot).

Data note: fs_nhl_base.parquet does not exist in this workspace and raw
data/raw/nhl_pbp is archived/offloaded. Canonical NHL inputs:
fs_nhl_dataset.parquet (derived per-player Corsi/Fenwick/on-ice/PP/TOI),
fs_nhl_contracts_features.parquet (real-vig player SOG/points closes),
data/projection_cache/nhl_situ/team_games.pkl (team-game PBP/trail2/lead2),
research/nhl_factors/games_analysis.pkl (closing ML/total/spread anchors +
final scores), data/raw/nhl_box/*.json (2026-27 box scores), and
data/odds_hist.db opened strictly read-only (?mode=ro) for a coverage audit.

Compute: local Python + NumPy + pandas + DuckDB only; compact JSON/MD output.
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
import sys
import time
import unicodedata
import warnings
from datetime import datetime
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
T0 = time.time()


def log(msg):
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{time.time() - T0:7.1f}s | RSS {rss:.0f}MB] {msg}", flush=True)


ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq557_nhl_score_effects_trailing_team_shot_surge_sog_copula"
JSON_PATH = os.path.join(HERE, STEM + ".json")
MD_PATH = os.path.join(HERE, STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")
DATASET_PATH = os.path.join(HERE, "fs_nhl_dataset.parquet")
CONTRACTS_PATH = os.path.join(HERE, "fs_nhl_contracts_features.parquet")
TEAM_GAMES_PATH = os.path.join(ROOT, "data", "projection_cache", "nhl_situ", "team_games.pkl")
GAMES_ANALYSIS_PATH = os.path.join(ROOT, "research", "nhl_factors", "games_analysis.pkl")
BOX_GLOB = os.path.join(ROOT, "data", "raw", "nhl_box", "*.json")
SNAP_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
TMP_PREDS = os.path.join(HERE, "_fbq557_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq557_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq557_tmp_claim.json")

STUDY = "FBQ-557"
SEED = 5572026
B_BOOT = int(os.environ.get("FBQ557_B", "2000"))
ET = ZoneInfo("America/New_York")
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
BAD_MMDD = {"11-28", "11-29"}
MIN_FORMAL_N = 20

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
F3_TRAIN_SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]
STATS = ["sog", "points"]
BANDS = [("ALL", 0.0, 1.0), ("35_65", 0.35, 0.6500001)]
PRIMARY_BAND = "35_65"

TEAM_ALIAS = {"WIN": "WPG", "WAS": "WSH", "TB": "TBL", "LA": "LAK",
              "SJ": "SJS", "NJ": "NJD", "ARI": "UTA"}
KALSHI_TEAM_TO_BOX = {"NJ": "NJD", "SJ": "SJS", "TB": "TBL", "LA": "LAK",
                      "WSH": "WSH", "WAS": "WSH", "ARI": "UTA"}
BOX_TO_KALSHI_TEAM = {"NJD": "NJ", "SJS": "SJ", "TBL": "TB", "LAK": "LA",
                      "WSH": "WSH", "UTA": "UTA"}

# Feature groups (all strictly pre-tip)
CTX = ["line", "pos_D", "home", "n_prior"]
CORE = [
    "toi_prior", "pp_share_prior", "pp_toi_prior", "sog_rate60_prior",
    "sog_rate60_prior3", "point_rate60_prior", "goal_rate60_prior",
    "assist_rate60_prior", "toi_trend", "pp_share_trend",
    "sog60_5", "sog60_10", "sog60_20", "toi_r10", "pp_share_r10",
    "icf60_10", "iff60_10", "oncf60_10", "onca60_10",
    "cf_share_10", "iff_share_10", "player_rest",
]
UNDERDOG = [
    "team_p_ml", "is_dog", "is_heavy_dog", "dog_strength", "close_tot",
    "is_home_dog",
]
SCORE = [
    "sog_loss_surge_prior10", "sog_trail_surge_prior10",
    "sog_blowout_surge_prior10", "sog_loss_mean_prior10",
    "sog_win_mean_prior10", "team_sog_f_prior10", "team_sog_a_prior10",
    "opp_sog_a_prior10", "opp_cf_share_prior10", "trail2_rate_prior20",
    "blowout_loss_rate_prior20", "team_sog_trail_surge_prior10",
    "team_sog_blowout_surge_prior10",
]
TOPLINE = [
    "top_line_skater", "top_line_skater3", "top3_fwd_prior",
    "top6_fwd_prior", "pp_top_prior", "exp_sog_prior", "exp_sog_dog",
]
OPP = [
    "opp_sog_a_prior10", "opp_cf_share_prior10", "opp_trail2_rate_prior20",
    "opp_blowout_loss_rate_prior20", "opp_ppg_against_prior10",
    "opp_team_p_ml", "opp_close_tot",
]
CREATIVE_BASE = [
    "dog_x_sog60_10", "dog_x_toi_prior", "dog_x_pp_share_prior",
    "dog_x_team_sog_f10", "dog_x_opp_sog_a10", "dog_x_close_tot",
    "dog_x_loss_surge", "dog_x_trail_surge", "dog_x_blowout_surge",
    "topline_dog", "topline_dog_x_sog", "topline_dog_x_team_sog",
    "topline_dog_x_loss_surge", "topline_dog_x_blowout_surge",
    "topline_dog_x_opp_sog_a10", "topline_dog_x_close_tot",
    "underdog_score_effect_index", "topline_dog_score_index",
    "dog_trail2_rate_x_sog", "dog_x_pp_share_x_sog",
    "fav_topline_x_team_sog", "heavy_dog_x_loss_surge",
    "dog_x_opp_cf_share", "topline_dog_x_pp",
]
T2735U_NEW = CREATIVE_BASE + ["exp_sog_prior", "exp_sog_dog"]
ARM_FEATS = {
    "M_CORE": CTX + CORE,
    "M_DOG": CTX + CORE + UNDERDOG,
    "M_TOPLINE": CTX + CORE + TOPLINE,
    "M_SCORE": CTX + CORE + SCORE,
    "M_FULL": CTX + CORE + UNDERDOG + SCORE + TOPLINE + OPP,
    "M_CREATIVE": CTX + CORE + CREATIVE_BASE,
}
ARMS = ["M_CORE", "M_DOG", "M_TOPLINE", "M_SCORE", "M_FULL", "M_CREATIVE"]
for _k in ARM_FEATS:
    ARM_FEATS[_k] = list(dict.fromkeys(ARM_FEATS[_k]))
F3_ARMS = ["ALL_YES", "POS_EDGE", "TOP_EDGE_20", "RULE_UND_DOG_TOPLINE",
           "RULE_SCORE_SURGE"]
PF_FEATURES = list(dict.fromkeys(
    CTX + CORE + UNDERDOG + SCORE + TOPLINE + OPP + CREATIVE_BASE +
    ["exp_sog_prior", "exp_sog_dog", "team", "opp", "top_line_skater",
     "top_line_skater3", "is_dog", "is_heavy_dog", "dog_strength",
     "team_p_ml", "topline_dog", "topline_dog_score_index",
     "sog_loss_surge_prior10", "sog_blowout_surge_prior10"]
))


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
    num = pc[idx].sum(1)
    den = cc[idx].sum(1)
    draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 2:
        return {"n": n, "roi": roi, "ci95": [None, None], "p_le0": None, "n_clusters": C}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return {"n": n, "roi": roi, "ci95": [float(lo), float(hi)], "p_le0": p_le0, "n_clusters": C}


def boot_two_group(vals_a, cl_a, vals_b, cl_b, B=B_BOOT, seed=SEED, direction="gt0"):
    va = np.asarray(vals_a, dtype=float)
    vb = np.asarray(vals_b, dtype=float)
    ca = np.asarray(cl_a, dtype=object)
    cb = np.asarray(cl_b, dtype=object)
    oka = np.isfinite(va)
    okb = np.isfinite(vb)
    va, ca = va[oka], ca[oka]
    vb, cb = vb[okb], cb[okb]
    if len(va) == 0 or len(vb) == 0:
        return {"n_a": len(va), "n_b": len(vb), "diff": None, "ci95": [None, None], "p": None}
    all_c = np.concatenate([ca, cb]).astype(str)
    _, inv_all = np.unique(all_c, return_inverse=True)
    C = int(inv_all.max()) + 1
    inv_a = inv_all[:len(ca)]
    inv_b = inv_all[len(ca):]
    sa = np.bincount(inv_a, weights=va, minlength=C)
    na = np.bincount(inv_a, minlength=C).astype(float)
    sb = np.bincount(inv_b, weights=vb, minlength=C)
    nb = np.bincount(inv_b, minlength=C).astype(float)
    est = float(va.mean() - vb.mean())
    if C < 2:
        return {"n_a": len(va), "n_b": len(vb), "diff": est, "ci95": [None, None], "p": None}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    da = na[idx].sum(1)
    db = nb[idx].sum(1)
    ma = np.where(da > 0, sa[idx].sum(1) / da, np.nan)
    mb = np.where(db > 0, sb[idx].sum(1) / db, np.nan)
    draws = ma - mb
    draws = draws[np.isfinite(draws)]
    if len(draws) < 2:
        return {"n_a": len(va), "n_b": len(vb), "diff": est, "ci95": [None, None], "p": None}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "gt0":
        p = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    elif direction == "lt0":
        p = float((np.sum(draws >= 0.0) + 1) / (len(draws) + 1))
    else:
        p0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
        p = float(min(1.0, 2.0 * min(p0, 1.0 - p0 + 1.0 / (len(draws) + 1))))
    return {"n_a": len(va), "n_b": len(vb), "diff": est, "ci95": [float(lo), float(hi)], "p": p}


def boot_corr(y, x, cl, B=B_BOOT, seed=SEED, direction="both"):
    y = np.asarray(y, float)
    x = np.asarray(x, float)
    cl = np.asarray(cl, dtype=object)
    ok = np.isfinite(y) & np.isfinite(x)
    y, x, cl = y[ok], x[ok], cl[ok]
    n = len(y)
    if n < 3:
        return {"n": n, "corr": None, "ci95": [None, None], "p": None}
    sx = np.std(x)
    sy = np.std(y)
    if sx <= 1e-12 or sy <= 1e-12:
        return {"n": n, "corr": 0.0, "ci95": [None, None], "p": None}
    est = float(np.corrcoef(y, x)[0, 1])
    codes, C = _cluster_codes(cl)
    if C < 2:
        return {"n": n, "corr": est, "ci95": [None, None], "p": None}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    # flat per-cluster row index for moderate n
    members = [np.where(codes == c)[0] for c in range(C)]
    draws = []
    for b in range(B):
        pick = idx[b]
        rows = np.concatenate([members[c] for c in pick]) if C < 200 else None
        if rows is None or len(rows) < 3:
            continue
        yy, xx = y[rows], x[rows]
        if np.std(yy) <= 1e-12 or np.std(xx) <= 1e-12:
            continue
        draws.append(np.corrcoef(yy, xx)[0, 1])
    draws = np.asarray(draws)
    if len(draws) < 2:
        return {"n": n, "corr": est, "ci95": [None, None], "p": None}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "lt0":
        p = float((np.sum(draws >= 0.0) + 1) / (len(draws) + 1))
    elif direction == "gt0":
        p = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    else:
        p0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
        p = float(min(1.0, 2.0 * min(p0, 1.0 - p0 + 1.0 / (len(draws) + 1))))
    return {"n": n, "corr": est, "ci95": [float(lo), float(hi)], "p": p}


def boot_as_reduction(df, arm_mask, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    if df is None or len(df) == 0:
        return {"est": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    y = pd.to_numeric(df["hit"], errors="coerce").to_numpy(float)
    f = df[fill_col].to_numpy(bool).astype(float)
    arm = np.asarray(arm_mask, bool).astype(float)
    ok = np.isfinite(y)
    y, f, arm = y[ok], f[ok], arm[ok]
    cl = df[cluster_col].astype(str).to_numpy()[ok]
    codes, C = _cluster_codes(cl)
    if C < 2:
        return {"est": None, "ci95": [None, None], "p": None, "n_clusters": C}

    def gaps(yv, fv, av):
        nb = len(yv)
        nbf = fv.sum()
        naf = (av * fv).sum()
        na = av.sum()
        gb = (np.dot(yv, fv) / nbf - yv.mean()) if nbf > 0 and nb > 0 else np.nan
        ga = (np.dot(yv, av * fv) / naf - (np.dot(yv, av) / na)) if naf > 0 and na > 0 else np.nan
        return gb, ga

    gb0, ga0 = gaps(y, f, arm)
    est = float(gb0 - ga0) if np.isfinite(gb0) and np.isfinite(ga0) else None
    if est is None:
        return {"est": None, "ci95": [None, None], "p": None, "n_clusters": C}
    agg = {
        "n": np.bincount(codes, minlength=C).astype(float),
        "f": np.bincount(codes, weights=f, minlength=C),
        "af": np.bincount(codes, weights=arm * f, minlength=C),
        "a": np.bincount(codes, weights=arm, minlength=C),
        "y": np.bincount(codes, weights=y, minlength=C),
        "yf": np.bincount(codes, weights=y * f, minlength=C),
        "yaf": np.bincount(codes, weights=y * arm * f, minlength=C),
        "ya": np.bincount(codes, weights=y * arm, minlength=C),
    }
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n = agg["n"][idx].sum(1)
    fsum = agg["f"][idx].sum(1)
    afsum = agg["af"][idx].sum(1)
    asum = agg["a"][idx].sum(1)
    ysum = agg["y"][idx].sum(1)
    yfsum = agg["yf"][idx].sum(1)
    yafsum = agg["yaf"][idx].sum(1)
    yasum = agg["ya"][idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        gb = np.where(fsum > 0, yfsum / fsum, np.nan) - np.where(n > 0, ysum / n, np.nan)
        ga = np.where(afsum > 0, yafsum / afsum, np.nan) - np.where(asum > 0, yasum / asum, np.nan)
    draws = gb - ga
    draws = draws[np.isfinite(draws)]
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


def prior_window_stats(df, keys, num, den, W):
    """Prior-window (strictly shifted, excludes current row) sums/counts."""
    n = len(df)
    out_num = np.zeros(n)
    out_den = np.zeros(n)
    out_cnt = np.zeros(n)
    if isinstance(num, str):
        num_arr = pd.to_numeric(df[num], errors="coerce").to_numpy(float)
    else:
        num_arr = np.asarray(num, float)
    if den is None:
        den_arr = np.where(np.isfinite(num_arr), 1.0, np.nan)
    elif isinstance(den, str):
        den_arr = pd.to_numeric(df[den], errors="coerce").to_numpy(float)
    else:
        den_arr = np.asarray(den, float)
    for idx in df.groupby(keys, sort=False).indices.values():
        idx = np.asarray(idx)
        vn = num_arr[idx]
        vd = den_arr[idx]
        okn = np.isfinite(vn)
        okd = np.isfinite(vd)
        a = np.where(okn, vn, 0.0)
        d = np.where(okd, vd, 0.0)
        cs_n = np.concatenate([[0.0], np.cumsum(a)])
        cs_d = np.concatenate([[0.0], np.cumsum(d)])
        cs_c = np.concatenate([[0.0], np.cumsum(okd.astype(float))])
        j = np.arange(len(idx))
        lo = np.maximum(0, j - W)
        hi = j
        out_num[idx] = cs_n[hi] - cs_n[lo]
        out_den[idx] = cs_d[hi] - cs_d[lo]
        out_cnt[idx] = cs_c[hi] - cs_c[lo]
    return out_num, out_den, out_cnt


def add_rest_features(df, key):
    n = len(df)
    rest = np.full(n, 7.0)
    b2b = np.zeros(n)
    tif = np.zeros(n)
    dt = pd.to_datetime(df["start_dt"], utc=True, errors="coerce")
    dt_et = dt.dt.tz_convert(ET)
    ordv = dt_et.map(lambda x: x.date().toordinal() if pd.notna(x) else np.nan).to_numpy(float)
    for idx in df.groupby(key, sort=False).indices.values():
        idx = np.asarray(idx)
        for j in range(len(idx)):
            ii = idx[j]
            if j == 0 or not np.isfinite(ordv[ii]) or not np.isfinite(ordv[idx[j - 1]]):
                r = 7.0
            else:
                r = float(np.clip(ordv[ii] - ordv[idx[j - 1]], 0.0, 30.0))
            rest[ii] = r
            b2b[ii] = 1.0 if r <= 1.0 else 0.0
            if j >= 2 and np.isfinite(ordv[ii]) and np.isfinite(ordv[idx[j - 2]]):
                tif[ii] = 1.0 if (ordv[ii] - ordv[idx[j - 2]]) <= 3.0 else 0.0
    return rest, b2b, tif


# ---------------------------------------------------------------------------
# Box scores (2026-27) -> team and player rows with ET slate_date
# ---------------------------------------------------------------------------
def parse_box_data():
    team_rows = []
    player_rows = []
    files = sorted(glob.glob(BOX_GLOB))
    for f in files:
        try:
            o = json.load(open(f))
        except Exception:
            continue
        st_utc = o.get("startTimeUTC")
        ht = o.get("homeTeam") or {}
        at = o.get("awayTeam") or {}
        if not st_utc or ht.get("score") is None or at.get("score") is None:
            continue
        st = pd.to_datetime(st_utc, utc=True, errors="coerce")
        if pd.isna(st):
            continue
        slate = st.tz_convert(ET).strftime("%Y-%m-%d")
        gid = str(o.get("id"))
        home = norm_team(ht.get("abbrev"))
        away = norm_team(at.get("abbrev"))
        if not home or not away:
            continue
        hs = float(ht.get("score") or 0)
        as_ = float(at.get("score") or 0)
        pbg = o.get("playerByGameStats") or {}
        team_player_sog = {home: 0.0, away: 0.0}
        for side, team, opp, is_home in [("awayTeam", away, home, 0),
                                         ("homeTeam", home, away, 1)]:
            sd = pbg.get(side) or {}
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
                    nm = (p.get("name") or {}).get("default", "")
                    sog = float(p.get("sog", 0) or 0)
                    team_player_sog[team] += sog
                    player_rows.append({
                        "gid": gid, "pid": str(p.get("playerId")), "name": nm,
                        "team": team, "opp": opp, "home": is_home,
                        "pos_D": 1 if grp == "defense" else 0,
                        "start_dt": st, "slate_date": slate, "season": "2026-27",
                        "cur_toi": tmin,
                        "y_goals": float(p.get("goals", 0) or 0),
                        "y_assists": float(p.get("assists", 0) or 0),
                        "y_points": float(p.get("points", 0) or 0),
                        "y_sog": sog,
                    })
        for team, opp, is_home, gf, ga in [(away, home, 0, as_, hs), (home, away, 1, hs, as_)]:
            team_rows.append({
                "gid": gid, "season": "2026-27", "slate_date": slate,
                "start_dt": st, "team": team, "opp": opp, "home": is_home,
                "gf": gf, "ga": ga,
                "sog_f": team_player_sog.get(team, 0.0),
                "sog_a": team_player_sog.get(opp, 0.0),
                "trail2": np.nan, "lead2": np.nan, "cf": np.nan, "ca": np.nan,
                "en_gf": np.nan, "en_ga": np.nan, "ppg_for": np.nan,
                "ppg_against": np.nan, "pens": np.nan, "pull_secs": np.nan,
            })
    tr = pd.DataFrame(team_rows).drop_duplicates(["gid", "team"], keep="first")
    pr = pd.DataFrame(player_rows).drop_duplicates(["gid", "pid"], keep="first")
    return tr, pr, len(files)


def load_team_panel(box_team):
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
            "en_gf", "en_ga", "ppg_for", "ppg_against", "pens", "pull_secs"]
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
    ratio = L_CA / max(L_SOG, 1.0)
    for c in ["gf", "ga", "sog_f", "sog_a", "cf", "ca", "en_gf", "en_ga",
              "ppg_for", "ppg_against", "pens", "pull_secs", "trail2", "lead2"]:
        team_all[c] = pd.to_numeric(team_all[c], errors="coerce")
    team_all["ca"] = team_all["ca"].fillna(ratio * team_all["sog_a"])
    team_all["cf"] = team_all["cf"].fillna(ratio * team_all["sog_f"])

    n = len(team_all)
    def eb_mean(col, W, K, base_val):
        sn, sd, cnt = prior_window_stats(team_all, ["team"], col, None, W)
        return (sn + K * base_val) / (cnt + K)

    team_all["team_sog_f_prior10"] = eb_mean("sog_f", 10, 5.0, L_SOG)
    team_all["team_sog_a_prior10"] = eb_mean("sog_a", 10, 5.0, L_SOG)
    team_all["team_cf_prior10"] = eb_mean("cf", 10, 5.0, L_CA)
    team_all["team_ca_prior10"] = eb_mean("ca", 10, 5.0, L_CA)
    team_all["team_cf_share_prior10"] = team_all["team_cf_prior10"] / (
        team_all["team_cf_prior10"] + team_all["team_ca_prior10"]).clip(lower=1e-6)
    team_all["team_ppg_for_prior10"] = eb_mean("ppg_for", 10, 5.0, 0.6)
    team_all["team_ppg_against_prior10"] = eb_mean("ppg_against", 10, 5.0, 0.6)
    team_all["team_pens_prior10"] = eb_mean("pens", 10, 5.0, 3.5)
    team_all["team_pull_prior10"] = eb_mean("pull_secs", 10, 5.0, 120.0)
    team_all["team_en_ga_prior10"] = eb_mean("en_ga", 10, 5.0, 0.1)
    team_all["team_en_gf_prior10"] = eb_mean("en_gf", 10, 5.0, 0.1)

    # prior trail2 / blowout rates and conditional SOG surges (strictly shifted)
    tval = team_all["trail2"].astype(float)
    cond_t = np.where(tval.isna(), np.nan, (tval == 1).astype(float))
    cnt_t = prior_window_stats(team_all, ["team"], np.ones(n), cond_t, 20)[1]
    sum_t = prior_window_stats(team_all, ["team"], np.where(tval == 1, 1.0, np.nan),
                               np.where(tval.notna(), 1.0, np.nan), 20)[0]
    team_all["trail2_rate_prior20"] = (sum_t + 8.0 * 0.40) / (cnt_t + 8.0)
    blow = ((team_all["ga"] - team_all["gf"]) >= 2).astype(float)
    sum_b, _, cnt_b = prior_window_stats(team_all, ["team"], blow, None, 20)
    team_all["blowout_loss_rate_prior20"] = (sum_b + 8.0 * 0.30) / (cnt_b + 8.0)

    for name, cond_a, cond_b in [
        ("trail", tval == 1, tval == 0),
        ("blow", (team_all["ga"] - team_all["gf"]) >= 2,
         (team_all["ga"] - team_all["gf"]) < 2),
    ]:
        num_a = np.where(cond_a, team_all["sog_f"], np.nan)
        den_a = np.where(cond_a, 1.0, np.nan)
        num_b = np.where(cond_b, team_all["sog_f"], np.nan)
        den_b = np.where(cond_b, 1.0, np.nan)
        sa, _, ca_ = prior_window_stats(team_all, ["team"], num_a, den_a, 20)
        sb, _, cb_ = prior_window_stats(team_all, ["team"], num_b, den_b, 20)
        ma = (sa + 3.0 * L_SOG) / (ca_ + 3.0)
        mb = (sb + 3.0 * L_SOG) / (cb_ + 3.0)
        team_all[f"team_sog_{name}_mean_prior"] = ma
        team_all[f"team_sog_{name}_surge_prior10"] = ma - mb

    rest, b2b, tif = add_rest_features(team_all, "team")
    team_all["rest_days"] = rest
    team_all["b2b"] = b2b
    team_all["three_in_four"] = tif
    team_all["n_prior"] = team_all.groupby("team", sort=False).cumcount().astype(float)

    # closing market anchors + outcomes from games_analysis
    ga_df = pd.read_pickle(GAMES_ANALYSIS_PATH)
    ga_df["gid"] = ga_df["gid"].astype(str)
    gcol = ["gid", "team_h", "team_a", "close_p_ml", "close_tot",
            "close_p_pl_fav", "close_d_pl_fav", "close_d_pl_dog",
            "gf_h_fin", "ga_h_fin", "margin"]
    for c in gcol:
        if c not in ga_df.columns:
            ga_df[c] = np.nan
    gm = ga_df[gcol].drop_duplicates("gid").copy()
    gm["team_h"] = gm["team_h"].map(norm_team)
    gm["team_a"] = gm["team_a"].map(norm_team)
    team_all = team_all.merge(gm, on="gid", how="left")
    team_all["close_p_ml_home"] = pd.to_numeric(team_all["close_p_ml"], errors="coerce")
    team_all["close_tot"] = pd.to_numeric(team_all["close_tot"], errors="coerce")
    team_all["team_p_ml"] = np.where(
        team_all["home"].astype(float) == 1.0,
        team_all["close_p_ml_home"], 1.0 - team_all["close_p_ml_home"])
    team_all["team_p_ml"] = np.where(np.isfinite(team_all["team_p_ml"]),
                                     team_all["team_p_ml"], np.nan)
    team_all["is_dog"] = (team_all["team_p_ml"] < 0.5).astype(float)
    team_all["is_heavy_dog"] = (team_all["team_p_ml"] < 0.40).astype(float)
    team_all["is_fav"] = (team_all["team_p_ml"] >= 0.5).astype(float)
    team_all["dog_strength"] = np.clip(0.5 - team_all["team_p_ml"], 0.0, 0.5)
    team_all["is_home_dog"] = team_all["is_dog"] * (team_all["home"].astype(float) == 1.0)
    team_all["close_spread_line"] = np.where(
        team_all["close_p_ml_home"].notna(), 1.5, np.nan)
    meta = {
        "team_panel_rows": int(len(team_all)),
        "team_games_rows": int(len(tg)),
        "box_team_rows_added": int(len(add)),
        "box_files_scanned": int(len(glob.glob(BOX_GLOB))),
        "team_panel_seasons": {str(k): int(v) for k, v in team_all.groupby("season").size().items()},
        "date_min": str(team_all["slate_date"].min()),
        "date_max": str(team_all["slate_date"].max()),
        "league_constants_2023_24": {"sog": L_SOG, "ca": L_CA, "ca_ratio": ratio},
    }
    return team_all, meta


def add_derived_features(df):
    df = df.copy()
    num = lambda c, fb=0.0: pd.to_numeric(df[c], errors="coerce").fillna(fb) if c in df.columns else pd.Series(fb, index=df.index)
    if "team_p_ml" not in df.columns:
        df["team_p_ml"] = np.nan
    df["team_p_ml"] = pd.to_numeric(df["team_p_ml"], errors="coerce")
    df["is_dog"] = (df["team_p_ml"] < 0.5).astype(float)
    df["is_heavy_dog"] = (df["team_p_ml"] < 0.40).astype(float)
    df["dog_strength"] = np.clip(0.5 - df["team_p_ml"], 0.0, 0.5)
    df["is_home_dog"] = df["is_dog"] * (num("home") == 1.0).astype(float)
    for c in ["top_line_skater", "top_line_skater3", "top6_fwd_prior",
              "top3_fwd_prior", "pp_top_prior"]:
        if c not in df.columns:
            df[c] = 0.0
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0).astype(float)
    df["topline_dog"] = df["top_line_skater"] * df["is_dog"]
    df["dog_x_sog60_10"] = df["is_dog"] * num("sog60_10", 7.0)
    df["dog_x_toi_prior"] = df["is_dog"] * num("toi_prior", 15.0)
    df["dog_x_pp_share_prior"] = df["is_dog"] * num("pp_share_prior", 0.25)
    df["dog_x_team_sog_f10"] = df["is_dog"] * num("team_sog_f_prior10", 30.0)
    df["dog_x_opp_sog_a10"] = df["is_dog"] * num("opp_sog_a_prior10", 30.0)
    df["dog_x_close_tot"] = df["is_dog"] * num("close_tot", 6.5)
    df["dog_x_loss_surge"] = df["is_dog"] * num("sog_loss_surge_prior10", 0.0)
    df["dog_x_trail_surge"] = df["is_dog"] * num("sog_trail_surge_prior10", 0.0)
    df["dog_x_blowout_surge"] = df["is_dog"] * num("sog_blowout_surge_prior10", 0.0)
    df["topline_dog_x_sog"] = df["topline_dog"] * num("sog60_10", 7.0)
    df["topline_dog_x_team_sog"] = df["topline_dog"] * num("team_sog_f_prior10", 30.0)
    df["topline_dog_x_loss_surge"] = df["topline_dog"] * num("sog_loss_surge_prior10", 0.0)
    df["topline_dog_x_blowout_surge"] = df["topline_dog"] * num("sog_blowout_surge_prior10", 0.0)
    df["topline_dog_x_opp_sog_a10"] = df["topline_dog"] * num("opp_sog_a_prior10", 30.0)
    df["topline_dog_x_close_tot"] = df["topline_dog"] * num("close_tot", 6.5)
    df["underdog_score_effect_index"] = df["is_dog"] * (
        num("sog_blowout_surge_prior10", 0.0) +
        0.05 * (num("team_sog_f_prior10", 30.0) - 30.0) +
        0.05 * (num("opp_sog_a_prior10", 30.0) - 30.0))
    df["topline_dog_score_index"] = df["top_line_skater"] * df["underdog_score_effect_index"]
    df["dog_trail2_rate_x_sog"] = df["is_dog"] * num("trail2_rate_prior20", 0.4) * num("sog60_10", 7.0)
    df["dog_x_pp_share_x_sog"] = df["dog_x_pp_share_prior"] * num("sog60_10", 7.0)
    df["fav_topline_x_team_sog"] = (1.0 - df["is_dog"]) * df["top_line_skater"] * num("team_sog_f_prior10", 30.0)
    df["heavy_dog_x_loss_surge"] = df["is_heavy_dog"] * num("sog_loss_surge_prior10", 0.0)
    df["dog_x_opp_cf_share"] = df["is_dog"] * num("opp_cf_share_prior10", 0.5)
    df["topline_dog_x_pp"] = df["topline_dog"] * num("pp_share_prior", 0.25)
    df["exp_sog_dog"] = num("exp_sog_prior", 2.0) * df["is_dog"]
    return df


def build_player_panel(box_player, team_all):
    ds_cols = [
        "gid", "pid", "name", "team", "opp", "pos", "home", "date", "start",
        "start_dt", "season", "source", "y_goals", "y_assists", "y_points",
        "y_sog", "cur_toi", "cur_pp_toi", "pp_share", "pp_unit", "cur_shifts",
        "pp_unit_seconds", "ppg", "ev_seconds", "sh_seconds", "five_seconds",
        "icf", "iff", "on_cf", "on_ca", "rest", "b2b", "three_in_four",
        "backup", "close_p_ml", "close_tot", "n_prior", "toi_prior",
        "pp_toi_prior", "pp_share_prior", "ppg_prior", "pp_unit_prior",
        "pp_unit_seconds_prior", "toi_prior3", "pp_toi_prior3",
        "pp_share_prior3", "toi_trend", "pp_share_trend", "goal_rate60_prior",
        "goal_rate60_prior3", "goal_rate60_career", "assist_rate60_prior",
        "assist_rate60_prior3", "assist_rate60_career", "point_rate60_prior",
        "point_rate60_prior3", "point_rate60_career", "sog_rate60_prior",
        "sog_rate60_prior3", "sog_rate60_career", "has_pp_history",
        "pp_unit_share_prior", "player_rest",
    ]
    ds = pd.read_parquet(DATASET_PATH, columns=[c for c in dict.fromkeys(ds_cols)])
    ds["gid"] = ds["gid"].astype(str)
    ds["pid"] = ds["pid"].astype(str)
    ds["team"] = ds["team"].map(norm_team)
    ds["opp"] = ds["opp"].map(norm_team)
    ds["pos_D"] = (ds["pos"].astype(str).str.upper() == "D").astype(int)
    ds["start_dt"] = pd.to_datetime(ds["start_dt"], utc=True, errors="coerce")
    ds["slate_date"] = pd.to_datetime(ds["start"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    miss = ds["slate_date"].isna()
    if miss.any():
        ds.loc[miss, "slate_date"] = ds.loc[miss, "date"].astype(str)
    ds["season"] = ds["season"].astype(str)
    ds["home"] = pd.to_numeric(ds["home"], errors="coerce").fillna(0).astype(int)

    bp = box_player.copy()
    bp["gid"] = bp["gid"].astype(str)
    bp["pid"] = bp["pid"].astype(str)
    bp["team"] = bp["team"].map(norm_team)
    bp["opp"] = bp["opp"].map(norm_team)
    bp["start_dt"] = pd.to_datetime(bp["start_dt"], utc=True, errors="coerce")
    bp["slate_date"] = bp["slate_date"].astype(str)
    bp["season"] = bp["season"].astype(str)
    bp["home"] = pd.to_numeric(bp["home"], errors="coerce").fillna(0).astype(int)
    bp["pos_D"] = pd.to_numeric(bp["pos_D"], errors="coerce").fillna(0).astype(int)
    have = set(zip(ds["gid"], ds["pid"]))
    bp_add = bp[[(g, p) not in have for g, p in zip(bp["gid"], bp["pid"])]].copy()
    for c in ds.columns:
        if c not in bp_add.columns:
            bp_add[c] = np.nan
    bp_add = bp_add[[c for c in ds.columns]].copy()
    pf = pd.concat([ds, bp_add], ignore_index=True)
    pf = pf.drop_duplicates(["gid", "pid"], keep="first").copy()
    # fill display names from box where dataset name is blank
    nm_map = {(str(r.gid), str(r.pid)): str(r.name) for r in box_player.itertuples(index=False)
              if str(r.name).strip()}
    blanks = pf["name"].astype(str).str.strip() == ""
    if blanks.any():
        pf.loc[blanks, "name"] = [nm_map.get((str(g), str(p)), "")
                                  for g, p in zip(pf.loc[blanks, "gid"], pf.loc[blanks, "pid"])]

    own_map = {
        "team_sog_f_prior10": "team_sog_f_prior10", "team_sog_a_prior10": "team_sog_a_prior10",
        "team_cf_share_prior10": "team_cf_share_prior10",
        "team_ppg_for_prior10": "team_ppg_for_prior10",
        "team_ppg_against_prior10": "team_ppg_against_prior10",
        "trail2_rate_prior20": "trail2_rate_prior20",
        "blowout_loss_rate_prior20": "blowout_loss_rate_prior20",
        "team_sog_trail_surge_prior10": "team_sog_trail_surge_prior10",
        "team_sog_blow_surge_prior10": "team_sog_blowout_surge_prior10",
        "team_p_ml": "team_p_ml", "is_dog": "is_dog", "is_heavy_dog": "is_heavy_dog",
        "is_fav": "is_fav", "dog_strength": "dog_strength",
        "is_home_dog": "is_home_dog", "close_tot": "close_tot",
        "rest_days": "rest_days", "b2b": "b2b", "three_in_four": "three_in_four",
        "trail2": "team_trail2", "lead2": "team_lead2", "gf": "team_gf", "ga": "team_ga",
    }
    own = team_all[["gid", "team"] + list(own_map.keys())].rename(columns=own_map)
    own = own.drop_duplicates(["gid", "team"])
    opp_map = {
        "team_sog_a_prior10": "opp_sog_a_prior10",
        "team_cf_share_prior10": "opp_cf_share_prior10",
        "trail2_rate_prior20": "opp_trail2_rate_prior20",
        "blowout_loss_rate_prior20": "opp_blowout_loss_rate_prior20",
        "team_ppg_against_prior10": "opp_ppg_against_prior10",
        "team_p_ml": "opp_team_p_ml", "close_tot": "opp_close_tot",
    }
    opp = team_all[["gid", "team"] + list(opp_map.keys())].rename(
        columns={"team": "opp", **opp_map}).drop_duplicates(["gid", "opp"])
    pf = pf.merge(own, on=["gid", "team"], how="left")
    pf = pf.merge(opp, on=["gid", "opp"], how="left")
    pf["home"] = pd.to_numeric(pf["home"], errors="coerce").fillna(0).astype(int)
    pf["pos_D"] = pd.to_numeric(pf["pos_D"], errors="coerce").fillna(0).astype(int)
    pf = pf.sort_values(["pid", "start_dt", "gid"]).reset_index(drop=True)

    toi_use = pd.to_numeric(pf["cur_toi"], errors="coerce")
    toi_use = toi_use.fillna(pd.to_numeric(pf["toi_prior"], errors="coerce"))
    toi_use = toi_use.fillna(15.0).clip(0.0, 40.0)
    base_sog = float(pd.to_numeric(pf["y_sog"], errors="coerce").mean())
    if not np.isfinite(base_sog):
        base_sog = 1.7

    # basic prior shot/usage rolling windows
    for W in (5, 10, 20):
        sn, sd, cnt = prior_window_stats(pf, ["pid"], "y_sog", toi_use, W)
        pf[f"sog60_{W}"] = np.where(cnt > 0, 60.0 * sn / np.maximum(sd, 1e-6), np.nan)
    sn, sd, cnt = prior_window_stats(pf, ["pid"], toi_use, None, 10)
    pf["toi_r10"] = np.where(cnt > 0, sn / np.maximum(cnt, 1.0), np.nan)
    pps = pd.to_numeric(pf["pp_share"], errors="coerce")
    pps = pps.fillna(pd.to_numeric(pf["pp_share_prior"], errors="coerce"))
    sn, sd, cnt = prior_window_stats(pf, ["pid"], pps, None, 10)
    pf["pp_share_r10"] = np.where(cnt > 0, sn / np.maximum(cnt, 1.0), np.nan)
    ppts = pd.to_numeric(pf["cur_pp_toi"], errors="coerce").fillna(
        pd.to_numeric(pf["pp_toi_prior"], errors="coerce"))
    sn, sd, cnt = prior_window_stats(pf, ["pid"], ppts, None, 10)
    pf["pp_toi_r10"] = np.where(cnt > 0, sn / np.maximum(cnt, 1.0), np.nan)
    for src, out in [("icf", "icf60_10"), ("iff", "iff60_10"),
                     ("on_cf", "oncf60_10"), ("on_ca", "onca60_10")]:
        sn, sd, cnt = prior_window_stats(pf, ["pid"], src, toi_use, 10)
        pf[out] = np.where(cnt > 0, 60.0 * sn / np.maximum(sd, 1e-6), np.nan)
    icf_v = pd.to_numeric(pf["icf"], errors="coerce")
    iff_v = pd.to_numeric(pf["iff"], errors="coerce")
    oncf_v = pd.to_numeric(pf["on_cf"], errors="coerce")
    onca_v = pd.to_numeric(pf["on_ca"], errors="coerce")
    sn_i, _, ci = prior_window_stats(pf, ["pid"], icf_v, None, 10)
    sn_f, _, cf_ = prior_window_stats(pf, ["pid"], iff_v, None, 10)
    sn_cf, _, ccf = prior_window_stats(pf, ["pid"], oncf_v, None, 10)
    sn_ca, _, cca = prior_window_stats(pf, ["pid"], onca_v, None, 10)
    pf["iff_share_10"] = np.where(ci > 0, sn_f / np.maximum(sn_i, 1e-6), np.nan)
    pf["cf_share_10"] = np.where((ccf + cca) > 0, sn_cf / np.maximum(sn_cf + sn_ca, 1e-6), np.nan)
    for src, out in [("y_points", "pts60_10"), ("y_goals", "goal60_10"),
                     ("y_assists", "assist60_10")]:
        sn, sd, cnt = prior_window_stats(pf, ["pid"], src, toi_use, 10)
        pf[out] = np.where(cnt > 0, 60.0 * sn / np.maximum(sd, 1e-6), np.nan)

    # player score-effect sensitivities: prior SOG in team loss/win, trail2, blowout
    y_sog = pd.to_numeric(pf["y_sog"], errors="coerce")
    gf = pd.to_numeric(pf["team_gf"], errors="coerce")
    ga = pd.to_numeric(pf["team_ga"], errors="coerce")
    tr = pd.to_numeric(pf["team_trail2"], errors="coerce")
    conds = {
        "loss": (gf < ga), "win": (gf > ga),
        "trail": (tr == 1.0), "notrail": (tr == 0.0),
        "blow": ((ga - gf) >= 2.0), "nonblow": ((ga - gf) < 2.0),
    }
    means = {}
    for nm, cond in conds.items():
        c_arr = cond.to_numpy(bool) & np.isfinite(gf.to_numpy(float)) & np.isfinite(ga.to_numpy(float))
        if nm in ("trail", "notrail"):
            c_arr = cond.to_numpy(bool) & tr.notna().to_numpy()
        nv = np.where(c_arr, y_sog.to_numpy(float), np.nan)
        dv = np.where(c_arr, 1.0, np.nan)
        sn, _, cnt = prior_window_stats(pf, ["pid"], nv, dv, 10)
        means[nm] = (sn + 3.0 * base_sog) / (cnt + 3.0)
    pf["sog_loss_mean_prior10"] = means["loss"]
    pf["sog_win_mean_prior10"] = means["win"]
    pf["sog_loss_surge_prior10"] = means["loss"] - means["win"]
    pf["sog_trail_mean_prior10"] = means["trail"]
    pf["sog_notrail_mean_prior10"] = means["notrail"]
    pf["sog_trail_surge_prior10"] = means["trail"] - means["notrail"]
    pf["sog_blowout_mean_prior10"] = means["blow"]
    pf["sog_nonblowout_mean_prior10"] = means["nonblow"]
    pf["sog_blowout_surge_prior10"] = means["blow"] - means["nonblow"]

    # fill prior columns for box-appended rows / gaps
    def fill_col(c, fb):
        if c not in pf.columns:
            pf[c] = np.nan
        v = pd.to_numeric(pf[c], errors="coerce")
        pf[c] = v.fillna(pd.to_numeric(fb, errors="coerce").reindex(pf.index)
                         if isinstance(fb, pd.Series) else fb)
    fill_col("toi_prior", pf["toi_r10"].fillna(15.0))
    fill_col("pp_share_prior", pf["pp_share_r10"].fillna(0.25))
    fill_col("pp_toi_prior", pf["pp_toi_r10"].fillna(0.0))
    fill_col("sog_rate60_prior", pf["sog60_10"].fillna(7.0))
    fill_col("sog_rate60_prior3", pf["sog60_20"].fillna(7.0))
    fill_col("sog_rate60_career", pf["sog_rate60_prior"])
    fill_col("point_rate60_prior", pf["pts60_10"].fillna(1.5))
    fill_col("point_rate60_prior3", pf["point_rate60_prior"])
    fill_col("point_rate60_career", pf["point_rate60_prior"])
    fill_col("goal_rate60_prior", pf["goal60_10"].fillna(0.8))
    fill_col("goal_rate60_prior3", pf["goal_rate60_prior"])
    fill_col("goal_rate60_career", pf["goal_rate60_prior"])
    fill_col("assist_rate60_prior", pf["assist60_10"].fillna(0.8))
    fill_col("assist_rate60_prior3", pf["assist_rate60_prior"])
    fill_col("assist_rate60_career", pf["assist_rate60_prior"])
    fill_col("toi_prior3", pf["toi_r10"].fillna(15.0))
    fill_col("pp_toi_prior3", pf["pp_toi_r10"].fillna(0.0))
    fill_col("pp_share_prior3", pf["pp_share_prior"])
    fill_col("toi_trend", 0.0)
    fill_col("pp_share_trend", 0.0)
    fill_col("ppg_prior", pf["point_rate60_prior"] * pf["toi_prior"] / 60.0)
    fill_col("pp_unit_prior", 0.0)
    fill_col("pp_unit_seconds_prior", 0.0)
    fill_col("has_pp_history", 0.0)
    fill_col("pp_unit_share_prior", 0.0)
    fill_col("player_rest", pd.to_numeric(pf["rest_days"], errors="coerce").fillna(2.0))
    fill_col("n_prior", pf.groupby("pid", sort=False).cumcount().astype(float))
    for c in ["sog60_5", "sog60_10", "sog60_20", "toi_r10", "pp_share_r10",
              "icf60_10", "iff60_10", "oncf60_10", "onca60_10",
              "cf_share_10", "iff_share_10"]:
        if c not in pf.columns:
            pf[c] = np.nan
        v = pd.to_numeric(pf[c], errors="coerce")
        med = float(v.median()) if v.notna().any() else 0.0
        pf[c] = v.fillna(med)

    exp_sog = (pd.to_numeric(pf["sog_rate60_prior"], errors="coerce").fillna(7.0) *
               pd.to_numeric(pf["toi_prior"], errors="coerce").fillna(15.0) / 60.0).clip(0.0, 12.0)
    pf["exp_sog_prior"] = exp_sog
    pf["_top_rank"] = np.nan
    fmask = pf["pos_D"].to_numpy() == 0
    pf.loc[fmask, "_top_rank"] = pf.loc[fmask].groupby(["gid", "team"])["exp_sog_prior"].rank(
        ascending=False, method="first")
    pf["top6_fwd_prior"] = ((pf["_top_rank"] <= 6) & fmask).astype(float)
    pf["top3_fwd_prior"] = ((pf["_top_rank"] <= 3) & fmask).astype(float)
    pf["top_line_skater"] = pf["top6_fwd_prior"]
    pf["top_line_skater3"] = pf["top3_fwd_prior"]
    pf["pp_top_prior"] = (pd.to_numeric(pf["pp_share_prior"], errors="coerce").fillna(0.25) >= 0.40).astype(float)
    pf = add_derived_features(pf)
    audit = {
        "dataset_rows": int(len(ds)),
        "box_player_rows": int(len(box_player)),
        "box_player_rows_added": int(len(bp_add)),
        "panel_rows": int(len(pf)),
        "season_counts": {str(k): int(v) for k, v in pf.groupby("season").size().items()},
        "base_sog": float(base_sog),
        "top6_fwd_hist_frac": safe(float(pf.loc[pf["season"].isin(ALL_HIST_SEASONS), "top6_fwd_prior"].mean()), 4),
    }
    return pf, audit


def load_hist_legs(pf):
    keep_c = ["event_id", "market", "stat", "player", "line", "k", "gid", "pid",
              "season", "actual", "y", "books", "market_p", "over_decimal",
              "under_decimal", "join_ok", "outcome_match", "home", "pos_D"]
    c = pd.read_parquet(CONTRACTS_PATH, columns=keep_c)
    c["gid"] = c["gid"].astype(str)
    c["pid"] = c["pid"].astype(str)
    c["stat"] = c["stat"].astype(str)
    c = c[(c["join_ok"] == True) & (c["outcome_match"] == True)].copy()
    c = c[c["season"].astype(str).isin(F3_TRAIN_SEASONS)].copy()
    audit = {"contracts_rows_23_27": int(len(c))}
    gmap = pf[["gid", "slate_date"]].drop_duplicates("gid").copy()
    c = c.merge(gmap, on="gid", how="left")
    c["slate_date"] = c["slate_date"].astype(str)
    mmdd = c["slate_date"].str.slice(5, 10)
    n_nov = int(mmdd.isin(BAD_MMDD).sum())
    c = c[~mmdd.isin(BAD_MMDD)].copy()
    audit["nov_28_29_excluded"] = n_nov
    n_lt2 = int((pd.to_numeric(c["books"], errors="coerce") < 2).sum())
    c = c[pd.to_numeric(c["books"], errors="coerce") >= 2].copy()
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
                             "(over/under decimal odds include vig; market_p is proportional de-vig fair)")
    c = c[valid].copy()
    feat_cols = [x for x in PF_FEATURES if x in pf.columns and x not in
                 ("gid", "pid", "team", "opp", "home", "pos_D")]
    psub = pf[["gid", "pid", "team", "opp"] + feat_cols].drop_duplicates(["gid", "pid"]).copy()
    c = c.merge(psub, on=["gid", "pid"], how="left", suffixes=("", "_pf"))
    miss = c["team"].isna() if "team" in c.columns else np.ones(len(c), bool)
    audit["unmatched_panel_rows"] = int(miss.sum())
    if miss.any():
        pf2 = pf[["pid", "slate_date", "team", "opp"] + feat_cols].copy()
        pf2 = pf2.sort_values(["pid", "slate_date"])
        for i in c.index[miss]:
            pid_i = c.at[i, "pid"]
            d_i = str(c.at[i, "slate_date"])
            subp = pf2[(pf2["pid"] == pid_i) & (pf2["slate_date"].astype(str) < d_i)]
            if len(subp):
                row = subp.iloc[-1]
                for col in ["team", "opp"] + feat_cols:
                    c.at[i, col] = row[col]
    c = c[c["team"].notna()].copy()
    c["line"] = pd.to_numeric(c["line"], errors="coerce")
    c["pos_D"] = pd.to_numeric(c["pos_D"], errors="coerce").fillna(0).astype(int)
    c["home"] = pd.to_numeric(c["home"], errors="coerce").fillna(0).astype(int)
    c["y"] = pd.to_numeric(c["y"], errors="coerce")
    c["n_prior"] = pd.to_numeric(c["n_prior"], errors="coerce").fillna(0.0)
    c = c[np.isfinite(c["y"])].copy()
    c = add_derived_features(c)
    c["band"] = np.select(
        [(c["ask_yes"] >= 0.35) & (c["ask_yes"] <= 0.65)],
        ["35_65"], default="other")
    audit["rows_by_season_stat_band"] = {}
    for (sea, st), g in c.groupby(["season", "stat"]):
        audit["rows_by_season_stat_band"][f"{sea}|{st}"] = {
            "n": int(len(g)),
            "35_65": int((g["band"] == "35_65").sum()),
            "other": int((g["band"] == "other").sum()),
        }
    audit["after_filters_rows"] = int(len(c))
    audit["band_counts"] = {str(k): int(v) for k, v in c["band"].value_counts().items()}
    audit["stat_counts"] = {str(k): int(v) for k, v in c["stat"].value_counts().items()}
    audit["underdog_topline_counts"] = {
        st: int(((g["is_dog"] == 1) & (g["top_line_skater"] == 1)).sum())
        for st, g in c[c["season"].isin(ALL_HIST_SEASONS)].groupby("stat")
    }
    log(f"Historical contracts filtered: {len(c):,} rows; bands={audit['band_counts']}")
    return c.reset_index(drop=True), audit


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
        a = np.where(np.isfinite(a), a, np.nan)
        m = np.nanmedian(a) if np.isfinite(a).any() else 0.0
        if not np.isfinite(m):
            m = 0.0
        med.append(m)
        Xtr_cols.append(np.where(np.isfinite(a), a, m))
    Xtr = np.column_stack(Xtr_cols) if Xtr_cols else np.zeros((len(tr), 0))
    Xte_cols = []
    for j, c in enumerate(feats):
        a = pd.to_numeric(te[c], errors="coerce").to_numpy(float) if c in te.columns else np.full(len(te), np.nan)
        a = np.where(np.isfinite(a), a, np.nan)
        Xte_cols.append(np.where(np.isfinite(a), a, med[j]))
    Xte = np.column_stack(Xte_cols) if Xte_cols else np.zeros((len(te), 0))
    mu = Xtr.mean(axis=0) if len(feats) else np.array([])
    sd = Xtr.std(axis=0) if len(feats) else np.array([])
    sd = np.where(sd > 1e-8, sd, 1.0)
    Xtr = (Xtr - mu) / sd
    Xte = (Xte - mu) / sd
    return Xtr, Xte


def predict_prob(beta, X, offset):
    z = offset + (np.column_stack([np.ones(len(X)), X]) @ beta if X.shape[1] else beta[0])
    return sigmoid(z)


def eval_pair_hist(y, p_model, p_mkt, gid, date, seed):
    y = np.asarray(y, float)
    pm = np.asarray(p_model, float)
    pk = np.asarray(p_mkt, float)
    db = (pk - y) ** 2 - (pm - y) ** 2
    dl = (-(y * np.log(np.clip(pk, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(pk, 1e-6, 1 - 1e-6))) +
          (y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(pm, 1e-6, 1 - 1e-6))))
    bg = boot_mean(db, gid, seed=seed + 11, direction="gt0")
    bd = boot_mean(db, date, seed=seed + 23, direction="gt0")
    lg = boot_mean(dl, gid, seed=seed + 31, direction="gt0")
    ld = boot_mean(dl, date, seed=seed + 43, direction="gt0")
    return {
        "n": int(len(y)), "hit": safe(y.mean()),
        "mean_model": safe(pm.mean()), "mean_market": safe(pk.mean()),
        "brier_model": safe(np.mean((pm - y) ** 2)),
        "brier_market": safe(np.mean((pk - y) ** 2)),
        "log_loss_model": safe(np.mean(-(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) +
                                                   (1 - y) * np.log(1 - np.clip(pm, 1e-6, 1 - 1e-6))))),
        "log_loss_market": safe(np.mean(-(y * np.log(np.clip(pk, 1e-6, 1 - 1e-6)) +
                                                    (1 - y) * np.log(1 - np.clip(pk, 1e-6, 1 - 1e-6))))),
        "dBrier": safe(db.mean()), "dBrier_ci_gid": bg["ci95"],
        "dBrier_ci_date": bd["ci95"], "dBrier_p_gid": bg["p"], "dBrier_p_date": bd["p"],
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
    fair = np.clip(d["fair"].to_numpy(float)[mask], 1e-4, 1 - 1e-4)
    pmod = np.clip(d["p_model"].to_numpy(float)[mask], 1e-4, 1 - 1e-4)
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


def run_hist_study(hist, tests):
    results = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr_all = hist[hist["season"].isin(fold["train"])].copy()
        te_all = hist[hist["season"] == fold["test"]].copy()
        results[fname] = {}
        for stat in STATS:
            tr_s = tr_all[tr_all["stat"] == stat].copy()
            te_s = te_all[te_all["stat"] == stat].copy()
            if len(tr_s) < 50 or len(te_s) < 10:
                results[fname][stat] = {"_error": f"insufficient rows train={len(tr_s)} test={len(te_s)}"}
                continue
            results[fname][stat] = {}
            y_tr = tr_s["y"].to_numpy(float)
            off_tr = logit(tr_s["fair_yes"].to_numpy(float))
            for arm in ARMS:
                feats = ARM_FEATS[arm]
                Xtr, Xte = prep_transform(tr_s, te_s, feats)
                beta = fit_offset_logit(Xtr, y_tr, off_tr, lam=20.0)
                p_te = predict_prob(beta, Xte, logit(te_s["fair_yes"].to_numpy(float)))
                te_s["p_model"] = p_te
                for band, lo, hi in BANDS:
                    m = np.ones(len(te_s), bool) if band == "ALL" else (te_s["band"] == band).to_numpy()
                    if m.sum() == 0:
                        results[fname][stat][f"{band}|{arm}"] = {"n": 0}
                        continue
                    sub = te_s[m]
                    rec = eval_pair_hist(sub["y"], sub["p_model"], sub["fair_yes"],
                                         sub["gid"], sub["slate_date"],
                                         seed=SEED + 1000 + len(results[fname][stat]) * 13)
                    results[fname][stat][f"{band}|{arm}"] = rec
                    if rec["n"] >= MIN_FORMAL_N:
                        pref = f"{arm}|{fname}|{band}|{stat}"
                        add_formal(tests, pref + "|dBrier", "FBQ557_HIST_DBRIER", fname,
                                   "dBrier", rec["dBrier"], rec["dBrier_ci_gid"],
                                   rec["dBrier_ci_date"], rec["dBrier_p_gid"],
                                   rec["dBrier_p_date"], rec["n"], None,
                                   {"band": band, "stat": stat, "model": arm})
                        add_formal(tests, pref + "|dLogLoss", "FBQ557_HIST_DLL", fname,
                                   "dLogLoss", rec["dLogLoss"], rec["dLogLoss_ci_gid"],
                                   rec["dLogLoss_ci_date"], rec["dLogLoss_p_gid"],
                                   rec["dLogLoss_p_date"], rec["n"], None,
                                   {"band": band, "stat": stat, "model": arm})
    return results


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
        SELECT q.series, count(*) rows, count(DISTINCT q.ticker) tickers,
               count(DISTINCT q.ticker || '|' || q.side) tsides,
               count(DISTINCT (CAST(q.game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) dates
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true) q
        JOIN res USING(ticker)
        WHERE q.series IN ('KXNHLPTS','KXNHLSOG','KXNHLGAME','KXNHLSPREAD','KXNHLTOTAL')
        GROUP BY 1 ORDER BY 2 DESC
    """).fetchall()
    con.close()
    return {
        "quote_time_log_dec_rows_joined": int(r[0] or 0),
        "quote_time_log_dec_ticker_sides": int(r[1] or 0),
        "quote_time_log_dec_et_dates": int(r[2] or 0),
        "quote_time_log_dec_min": str(r[3]) if r[3] is not None else None,
        "quote_time_log_dec_max": str(r[4]) if r[4] is not None else None,
        "series_joined_counts": {str(a): {"rows": int(b), "tickers": int(c),
                                           "ticker_sides": int(d), "et_dates": int(e)}
                                  for a, b, c, d, e in series},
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
        if "2026-12-01" <= d <= "2026-12-31":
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
    # box game map: (datecode, awayK+homeK) -> gid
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

    dw = _kalshi_quote_query(["KXNHLGAME"], limit_spot=60)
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
    matched["team_ask_k"] = pd.to_numeric(matched["yes_ask"], errors="coerce")
    matched["team_bid_k"] = pd.to_numeric(matched["yes_bid"], errors="coerce")
    matched = matched.merge(home_rows[["gid", "home_team", "away_team", "home_score", "away_score"]],
                            on="gid", how="left")
    matched["home"] = (matched["team_box"] == matched["home_team"]).astype(int)
    matched["opp_box"] = np.where(matched["home"] == 1, matched["away_team"], matched["home_team"])
    team_map = matched[["gid", "team_box", "opp_box", "home", "etd", "game_key",
                        "team_p_ml_k", "team_ask_k", "team_bid_k"]].copy()
    team_map = team_map.rename(columns={"team_box": "team", "opp_box": "opp", "etd": "slate_date"})
    team_map = team_map.drop_duplicates(["gid", "team"])

    games = matched.sort_values("team_p_ml_k", ascending=False).drop_duplicates("gid").copy()
    games["slate_date"] = games["etd"].astype(str)
    games["fav_team"] = games["team_box"]
    games["dog_team"] = games["opp_box"]
    games["p_fav_k"] = games["team_p_ml_k"]
    games["p_dog_k"] = 1.0 - games["team_p_ml_k"]
    fav_score = np.where(games["fav_team"] == games["home_team"],
                         games["home_score"], games["away_score"])
    dog_score = np.where(games["fav_team"] == games["home_team"],
                         games["away_score"], games["home_score"])
    games["fav_score"] = pd.to_numeric(fav_score, errors="coerce")
    games["dog_score"] = pd.to_numeric(dog_score, errors="coerce")
    games["fav_margin"] = games["fav_score"] - games["dog_score"]
    games["fav_ml_win"] = (games["fav_margin"] > 0).astype(float)
    games["fav_cover1p5"] = (games["fav_margin"] >= 2).astype(float)
    games["fav_cover2p5"] = (games["fav_margin"] >= 3).astype(float)
    games = games[["gid", "game_key", "slate_date", "home_team", "away_team",
                   "fav_team", "dog_team", "p_fav_k", "p_dog_k", "fav_score",
                   "dog_score", "fav_margin", "fav_ml_win", "fav_cover1p5",
                   "fav_cover2p5"]].drop_duplicates("gid")
    audit = {
        "kxnhlgame_quote_rows": int(len(dw)),
        "kxnhlgame_tickers": int(dw["ticker"].nunique()) if len(dw) else 0,
        "kxnhlgame_et_dates": int(dw["etd"].nunique()) if len(dw) else 0,
        "kxnhlgame_matched_gids": int(team_map["gid"].nunique()) if len(team_map) else 0,
        "kxnhlgame_unmatched_tickers": int(yes["gid"].isna().sum()),
        "kxnhlgame_dates": sorted(team_map["slate_date"].astype(str).unique().tolist())[:25],
    }
    return team_map, games, audit


def load_f3_legs(pf, box_player, kalshi_team_map, res_map, global_cov):
    rd = pd.DataFrame({"ticker": list(res_map.keys()), "y": list(res_map.values())})
    con = duckdb.connect()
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
    }
    if len(dw) == 0:
        return pd.DataFrame(), audit
    ydf = dw[dw["side"] == "yes"].copy()
    ndf = dw[dw["side"] == "no"][["ticker", "yes_bid", "yes_ask", "no_bid", "no_ask",
                                          "y", "bid", "ask", "spread"]].copy()
    ndf.columns = ["ticker", "yes_bid_n", "yes_ask_n", "no_bid_n", "no_ask_n",
                   "y_n", "bid_n", "ask_n", "spread_n"]
    v = ydf.merge(ndf, on="ticker", how="inner")
    v = v.dropna(subset=["yes_bid_n", "yes_ask_n", "no_bid_n", "no_ask_n"]).copy()
    v = v[pd.to_numeric(v["spread_n"], errors="coerce") <= SPREAD_MAX + 1e-9].copy()
    v["ask"] = pd.to_numeric(v["yes_ask_n"], errors="coerce")
    v["bid"] = pd.to_numeric(v["yes_bid_n"], errors="coerce")
    v["y"] = pd.to_numeric(v["y"], errors="coerce")
    v = v[np.isfinite(v["y"])].copy()
    v["etd"] = pd.to_datetime(v["etd"], errors="coerce").dt.strftime("%Y-%m-%d")
    v["fair"] = (v["ask"] + v["bid"]) / 2.0
    v["spread"] = v["ask"] - v["bid"]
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
    v["box_sog"] = [float(rec.y_sog) if rec is not None else np.nan for rec in recs]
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
    legs["line"] = pd.to_numeric(legs["line"], errors="coerce")
    legs["stat"] = "points"
    legs["side"] = "YES"
    legs["band"] = np.select(
        [(legs["ask"] >= 0.35) & (legs["ask"] <= 0.65)],
        ["35_65"], default="other")
    feat_cols = [x for x in PF_FEATURES if x in pf.columns and x not in
                 ("gid", "pid", "team", "opp", "home", "pos_D")]
    psub = pf[["gid", "pid"] + feat_cols].drop_duplicates(["gid", "pid"]).copy()
    legs["gid"] = legs["gid"].astype(str)
    legs["pid"] = legs["pid"].astype(str)
    legs = legs.merge(psub, on=["gid", "pid"], how="left", suffixes=("", "_pf"))
    miss = legs["n_prior"].isna() if "n_prior" in legs.columns else np.ones(len(legs), bool)
    if miss.any():
        pf2 = pf[["pid", "slate_date"] + feat_cols].copy().sort_values(["pid", "slate_date"])
        for i in legs.index[miss]:
            pid_i = legs.at[i, "pid"]
            d_i = str(legs.at[i, "date"])
            subp = pf2[(pf2["pid"] == pid_i) & (pf2["slate_date"].astype(str) < d_i)]
            if len(subp):
                row = subp.iloc[-1]
                for col in feat_cols:
                    legs.at[i, col] = row[col]
    km = kalshi_team_map.rename(columns={"team_p_ml_k": "team_p_ml"})
    legs = legs.merge(km[["gid", "team", "team_p_ml"]].drop_duplicates(["gid", "team"]),
                      on=["gid", "team"], how="left", suffixes=("", "_k"))
    # prefer Kalshi pre-tip game probability for F3 underdog status where available
    legs["team_p_ml"] = legs["team_p_ml"].fillna(legs.get("team_p_ml_k"))
    legs = add_derived_features(legs)
    legs["n_prior"] = pd.to_numeric(legs["n_prior"], errors="coerce").fillna(0.0)
    legs["pos_D"] = pd.to_numeric(legs["pos_D"], errors="coerce").fillna(0).astype(int)
    legs["home"] = pd.to_numeric(legs["home"], errors="coerce").fillna(0).astype(int)
    audit["legs_after_ask_spread"] = int(len(legs))
    audit["legs_band_counts"] = {str(k): int(v) for k, v in legs["band"].value_counts().items()}
    audit["legs_dates"] = int(legs["date"].nunique())
    audit["legs_underdog_topline"] = int(((legs["is_dog"] == 1) & (legs["top_line_skater"] == 1)).sum())
    audit["feature_coverage"] = {
        c: safe(pd.to_numeric(legs[c], errors="coerce").notna().mean(), 4)
        for c in ["sog_trail_surge_prior10", "sog_blowout_surge_prior10",
                  "sog_loss_surge_prior10", "team_p_ml", "top_line_skater",
                  "topline_dog_score_index", "sog60_10", "pp_share_prior"]
        if c in legs.columns
    }
    log(f"F3 KXNHLPTS matched YES legs: {len(legs):,}; bands={audit['legs_band_counts']}; dates={audit['legs_dates']}")
    return legs.reset_index(drop=True), audit


def multi_corr_stats(y, fav, gid, date, seed, p_indep_rel=None):
    y = np.asarray(y, float)
    fav = np.asarray(fav, float)
    gid = np.asarray(gid, dtype=object)
    date = np.asarray(date, dtype=object)
    ok = np.isfinite(y) & np.isfinite(fav)
    y, fav, gid, date = y[ok], fav[ok], gid[ok], date[ok]
    out = {"n": int(len(y))}
    if len(y) == 0:
        return out
    a = y[fav == 1]
    b = y[fav == 0]
    out["p_yes_favwin"] = safe(a.mean()) if len(a) else None
    out["p_yes_favloss"] = safe(b.mean()) if len(b) else None
    out["n_favwin"] = int(len(a))
    out["n_favloss"] = int(len(b))
    ga, da = gid[fav == 1], date[fav == 1]
    gb, db = gid[fav == 0], date[fav == 0]
    dg = boot_two_group(a, ga, b, gb, seed=seed + 11, direction="both")
    dd = boot_two_group(a, da, b, db, seed=seed + 23, direction="both")
    out.update({
        "diff": safe(dg.get("diff")), "diff_ci_gid": dg.get("ci95"),
        "diff_ci_date": dd.get("ci95"), "diff_p_gid": dg.get("p"),
        "diff_p_date": dd.get("p"),
    })
    cg = boot_corr(y, fav, gid, seed=seed + 31, direction="both")
    cd = boot_corr(y, fav, date, seed=seed + 43, direction="both")
    out.update({
        "corr": safe(cg.get("corr")), "corr_ci_gid": cg.get("ci95"),
        "corr_ci_date": cd.get("ci95"), "corr_p_gid": cg.get("p"),
        "corr_p_date": cd.get("p"),
    })
    if p_indep_rel is not None:
        p_indep_rel = np.asarray(p_indep_rel, float)[ok]
        vals = y * fav - p_indep_rel
        okj = np.isfinite(vals)
        jg = boot_mean(vals[okj], gid[okj], seed=seed + 61, direction="both")
        jd = boot_mean(vals[okj], date[okj], seed=seed + 73, direction="both")
        out.update({
            "joint_n": int(okj.sum()), "joint_resid": safe(jg.get("mean")),
            "joint_ci_gid": jg.get("ci95"), "joint_ci_date": jd.get("ci95"),
            "joint_p_gid": jg.get("p"), "joint_p_date": jd.get("p"),
        })
    return out


def _add_corr_formals(tests, prefix, family, fold, stats_ml, stats_spr, seed_tag, extra):
    for label, stt in [("favmlwin", stats_ml), ("favcover1p5", stats_spr)]:
        if stt is None or stt.get("n", 0) < MIN_FORMAL_N:
            continue
        add_formal(tests, f"{prefix}|{label}_diff", family, fold,
                   f"under_yes_{label}_minus_not", stt.get("diff"),
                   stt.get("diff_ci_gid"), stt.get("diff_ci_date"),
                   stt.get("diff_p_gid"), stt.get("diff_p_date"),
                   stt.get("n", 0), stt.get("n_favloss", 0),
                   {**extra, "n_dates": extra.get("n_dates")})
        add_formal(tests, f"{prefix}|{label}_phi", family, fold,
                   f"phi_under_yes_{label}", stt.get("corr"),
                   stt.get("corr_ci_gid"), stt.get("corr_ci_date"),
                   stt.get("corr_p_gid"), stt.get("corr_p_date"),
                   stt.get("n", 0), None, extra)
        if stt.get("joint_n", 0) >= MIN_FORMAL_N:
            add_formal(tests, f"{prefix}|{label}_joint_resid", family, fold,
                       f"joint_resid_{label}", stt.get("joint_resid"),
                       stt.get("joint_ci_gid"), stt.get("joint_ci_date"),
                       stt.get("joint_p_gid"), stt.get("joint_p_date"),
                       stt.get("joint_n", 0), None, extra)


def run_hist_corr(hist, tests):
    gdf = pd.read_pickle(GAMES_ANALYSIS_PATH)
    gdf["gid"] = gdf["gid"].astype(str)
    gcol = ["gid", "team_h", "team_a", "close_p_ml", "close_p_pl_fav",
            "gf_h_fin", "ga_h_fin", "margin"]
    for c in gcol:
        if c not in gdf.columns:
            gdf[c] = np.nan
    g = gdf[gcol].drop_duplicates("gid").copy()
    g["team_h"] = g["team_h"].map(norm_team)
    g["team_a"] = g["team_a"].map(norm_team)
    g["close_p_ml_h"] = pd.to_numeric(g["close_p_ml"], errors="coerce")
    g["h_fav"] = g["close_p_ml_h"] >= 0.5
    g["fav_team"] = np.where(g["h_fav"], g["team_h"], g["team_a"])
    g["dog_team"] = np.where(g["h_fav"], g["team_a"], g["team_h"])
    hs = pd.to_numeric(g["gf_h_fin"], errors="coerce")
    as_ = pd.to_numeric(g["ga_h_fin"], errors="coerce")
    g["fav_score"] = np.where(g["h_fav"], hs, as_)
    g["dog_score"] = np.where(g["h_fav"], as_, hs)
    g["fav_margin"] = g["fav_score"] - g["dog_score"]
    g["fav_ml_win"] = (g["fav_margin"] > 0).astype(float)
    g["fav_cover1p5"] = (g["fav_margin"] >= 2).astype(float)
    g["p_fav_close"] = np.maximum(g["close_p_ml_h"], 1.0 - g["close_p_ml_h"])
    g["p_fav_cover"] = pd.to_numeric(g["close_p_pl_fav"], errors="coerce")
    g = g[["gid", "team_h", "team_a", "fav_team", "dog_team", "fav_ml_win",
           "fav_cover1p5", "fav_margin", "p_fav_close", "p_fav_cover"]]
    h = hist[hist["season"].isin(ALL_HIST_SEASONS)].copy()
    h = h.merge(g, on="gid", how="left")
    sub = h[(h["is_dog"] == 1) & (h["top_line_skater"] == 1) &
            (h["team"] == h["dog_team"]) & h["fav_ml_win"].notna()].copy()
    out = {"n_underdog_topline_legs": int(len(sub))}
    for stat in STATS:
        for band, lo, hi in BANDS:
            for fname, seasons in [("F1", ["2024-25"]), ("F2", ["2025-26"]),
                                   ("POOL", ALL_HIST_SEASONS)]:
                s = sub[(sub["stat"] == stat) & (sub["season"].isin(seasons))].copy()
                if band != "ALL":
                    s = s[s["band"] == band].copy()
                key = f"{fname}|{stat}|{band}"
                if len(s) < MIN_FORMAL_N:
                    out[key] = {"n": int(len(s))}
                    continue
                y = pd.to_numeric(s["y"], errors="coerce").to_numpy(float)
                gidv = s["gid"].astype(str).to_numpy()
                datev = s["slate_date"].astype(str).to_numpy()
                p_ml = (pd.to_numeric(s["p_fav_close"], errors="coerce").to_numpy(float) *
                        pd.to_numeric(s["fair_yes"], errors="coerce").to_numpy(float))
                p_spr = (pd.to_numeric(s["p_fav_cover"], errors="coerce").to_numpy(float) *
                         pd.to_numeric(s["fair_yes"], errors="coerce").to_numpy(float))
                seed = SEED + 2000 + len(out) * 17
                st_ml = multi_corr_stats(y, s["fav_ml_win"].to_numpy(float), gidv, datev,
                                         seed, p_indep_rel=p_ml)
                st_spr = multi_corr_stats(y, s["fav_cover1p5"].to_numpy(float), gidv, datev,
                                          seed + 100, p_indep_rel=p_spr)
                rec = {"n": int(len(s)), "n_dates": int(s["slate_date"].nunique()),
                       "n_gids": int(s["gid"].nunique()),
                       "favmlwin": st_ml, "favcover1p5": st_spr,
                       "mean_fair_yes": safe(s["fair_yes"].mean())}
                out[key] = rec
                extra = {"stat": stat, "band": band, "fold": fname,
                         "n_dates": int(s["slate_date"].nunique())}
                _add_corr_formals(tests, f"{stat}|{fname}|{band}", "FBQ557_HIST_CORR",
                                  fname, st_ml, st_spr, 0, extra)
    return out


def run_mech_tests(team_all, pf, tests):
    out = {}
    tm = team_all[team_all["season"].isin(ALL_HIST_SEASONS) & team_all["trail2"].notna()].copy()
    if len(tm) > 20:
        y = pd.to_numeric(tm["sog_f"], errors="coerce").to_numpy(float)
        f = pd.to_numeric(tm["trail2"], errors="coerce").to_numpy(float)
        g = tm["gid"].astype(str).to_numpy()
        d = tm["slate_date"].astype(str).to_numpy()
        a, b = y[f == 1], y[f == 0]
        ga, gb = g[f == 1], g[f == 0]
        da, db = d[f == 1], d[f == 0]
        rg = boot_two_group(a, ga, b, gb, seed=SEED + 3001, direction="gt0")
        rd = boot_two_group(a, da, b, db, seed=SEED + 3011, direction="gt0")
        pct = float(a.mean() / max(b.mean(), 1e-6) - 1.0) if len(a) and len(b) else None
        out["team_sog_trail2"] = {
            "n_trail2": int(len(a)), "n_nontrail": int(len(b)),
            "mean_trail2": safe(a.mean() if len(a) else None),
            "mean_nontrail": safe(b.mean() if len(b) else None),
            "diff": safe(rg["diff"]), "pct_surge": safe(pct),
            "ci_gid": rg["ci95"], "ci_date": rd["ci95"],
        }
        add_formal(tests, "MECH|team_sog_f|trail2_minus_nontrail", "FBQ557_HIST_MECH", "POOL",
                   "team_sog_f_trail2_minus_nontrail", rg["diff"], rg["ci95"], rd["ci95"],
                   rg["p"], rd["p"], int(len(a)), int(len(b)),
                   {"pct_surge": safe(pct)})
        ycf = pd.to_numeric(tm["cf"], errors="coerce").to_numpy(float)
        acf, bcf = ycf[f == 1], ycf[f == 0]
        rgc = boot_two_group(acf, ga, bcf, gb, seed=SEED + 3021, direction="gt0")
        rdc = boot_two_group(acf, da, bcf, db, seed=SEED + 3031, direction="gt0")
        out["team_cf_trail2"] = {
            "mean_trail2": safe(acf.mean() if len(acf) else None),
            "mean_nontrail": safe(bcf.mean() if len(bcf) else None),
            "diff": safe(rgc["diff"]), "ci_gid": rgc["ci95"], "ci_date": rdc["ci95"],
        }
        add_formal(tests, "MECH|team_cf|trail2_minus_nontrail", "FBQ557_HIST_MECH", "POOL",
                   "team_cf_trail2_minus_nontrail", rgc["diff"], rgc["ci95"], rdc["ci95"],
                   rgc["p"], rdc["p"], int(len(acf)), int(len(bcf)), {})
    # player-level top-line underdog score-effect sensitivity (raw y_sog)
    pp = pf[pf["season"].isin(ALL_HIST_SEASONS)].copy()
    pp = pp[(pp["is_dog"] == 1) & (pp["top_line_skater"] == 1)]
    pp["y_sog"] = pd.to_numeric(pp["y_sog"], errors="coerce")
    pp["team_trail2"] = pd.to_numeric(pp["team_trail2"], errors="coerce")
    pp["team_gf"] = pd.to_numeric(pp["team_gf"], errors="coerce")
    pp["team_ga"] = pd.to_numeric(pp["team_ga"], errors="coerce")
    tr = pp[pp["team_trail2"].notna()].copy()
    if len(tr) > 20:
        y = tr["y_sog"].to_numpy(float)
        f = tr["team_trail2"].to_numpy(float)
        g = tr["gid"].astype(str).to_numpy()
        d = tr["slate_date"].astype(str).to_numpy()
        a, b = y[f == 1], y[f == 0]
        ga, gb = g[f == 1], g[f == 0]
        da, db = d[f == 1], d[f == 0]
        rg = boot_two_group(a, ga, b, gb, seed=SEED + 3041, direction="gt0")
        rd = boot_two_group(a, da, b, db, seed=SEED + 3051, direction="gt0")
        pct = float(a.mean() / max(b.mean(), 1e-6) - 1.0) if len(a) and len(b) else None
        out["topline_dog_sog_trail2"] = {
            "n_trail2": int(len(a)), "n_nontrail": int(len(b)),
            "mean_trail2": safe(a.mean() if len(a) else None),
            "mean_nontrail": safe(b.mean() if len(b) else None),
            "diff": safe(rg["diff"]), "pct_surge": safe(pct),
            "ci_gid": rg["ci95"], "ci_date": rd["ci95"],
        }
        add_formal(tests, "MECH|topline_dog_sog|trail2_minus_nontrail", "FBQ557_HIST_MECH", "POOL",
                   "topline_dog_sog_trail2_minus_nontrail", rg["diff"], rg["ci95"], rd["ci95"],
                   rg["p"], rd["p"], int(len(a)), int(len(b)), {"pct_surge": safe(pct)})
    loss = pp[(pp["team_gf"].notna()) & (pp["team_ga"].notna())].copy()
    if len(loss) > 20:
        y = loss["y_sog"].to_numpy(float)
        f = ((loss["team_ga"] - loss["team_gf"]) >= 2).astype(float).to_numpy()
        g = loss["gid"].astype(str).to_numpy()
        d = loss["slate_date"].astype(str).to_numpy()
        a, b = y[f == 1], y[f == 0]
        ga, gb = g[f == 1], g[f == 0]
        da, db = d[f == 1], d[f == 0]
        rg = boot_two_group(a, ga, b, gb, seed=SEED + 3061, direction="gt0")
        rd = boot_two_group(a, da, b, db, seed=SEED + 3071, direction="gt0")
        pct = float(a.mean() / max(b.mean(), 1e-6) - 1.0) if len(a) and len(b) else None
        out["topline_dog_sog_blowout"] = {
            "n_blowout": int(len(a)), "n_nonblowout": int(len(b)),
            "mean_blowout": safe(a.mean() if len(a) else None),
            "mean_nonblowout": safe(b.mean() if len(b) else None),
            "diff": safe(rg["diff"]), "pct_surge": safe(pct),
            "ci_gid": rg["ci95"], "ci_date": rd["ci95"],
        }
        add_formal(tests, "MECH|topline_dog_sog|blowout_minus_nonblow", "FBQ557_HIST_MECH", "POOL",
                   "topline_dog_sog_blowout_minus_nonblow", rg["diff"], rg["ci95"], rd["ci95"],
                   rg["p"], rd["p"], int(len(a)), int(len(b)), {"pct_surge": safe(pct)})
    return out


def run_f3_corr(pf, kalshi_games, f3_legs, tests):
    out = {}
    gcols = ["gid", "fav_team", "dog_team", "p_fav_k", "fav_ml_win",
             "fav_cover1p5", "fav_cover2p5", "fav_margin"]
    gm = kalshi_games[gcols].copy()
    gm["gid"] = gm["gid"].astype(str)
    # Dec box-score SOG outcomes
    dec = pf[pf["slate_date"].astype(str).between("2026-12-01", "2026-12-31")].copy()
    dec["gid"] = dec["gid"].astype(str)
    dec = dec.merge(gm, on="gid", how="inner")
    dec = dec[(dec["team"] == dec["dog_team"]) & (dec["top_line_skater"] == 1)].copy()
    out["f3_box_underdog_topline_rows"] = int(len(dec))
    out["f3_box_games"] = int(dec["gid"].nunique()) if len(dec) else 0
    out["f3_box_dates"] = int(dec["slate_date"].nunique()) if len(dec) else 0
    if len(dec) >= MIN_FORMAL_N:
        gidv = dec["gid"].astype(str).to_numpy()
        datev = dec["slate_date"].astype(str).to_numpy()
        y_sog15 = (pd.to_numeric(dec["y_sog"], errors="coerce") >= 2).astype(float).to_numpy()
        y_sog25 = (pd.to_numeric(dec["y_sog"], errors="coerce") >= 3).astype(float).to_numpy()
        y_pts = (pd.to_numeric(dec["y_points"], errors="coerce") >= 1).astype(float).to_numpy()
        fav_ml = dec["fav_ml_win"].to_numpy(float)
        fav_cov = dec["fav_cover1p5"].to_numpy(float)
        for label, yy, fav, metric_base in [
            ("sog_ge2_favmlwin", y_sog15, fav_ml, "sog_ge2_favmlwin"),
            ("sog_ge3_favmlwin", y_sog25, fav_ml, "sog_ge3_favmlwin"),
            ("points_ge1_favmlwin", y_pts, fav_ml, "points_ge1_favmlwin"),
            ("sog_ge2_favcover1p5", y_sog15, fav_cov, "sog_ge2_favcover1p5"),
            ("sog_ge3_favcover1p5", y_sog25, fav_cov, "sog_ge3_favcover1p5"),
            ("points_ge1_favcover1p5", y_pts, fav_cov, "points_ge1_favcover1p5"),
        ]:
            st = multi_corr_stats(yy, fav, gidv, datev, SEED + 4000 + len(out) * 13)
            out[label] = st
            extra = {"n_dates": out["f3_box_dates"], "n_gids": out["f3_box_games"],
                     "surface": "Dec-2026 box outcome (SOG market absent on Kalshi)"}
            _add_corr_formals(tests, f"F3BOX|{metric_base}", "FBQ557_F3_CORR", "F3",
                              st, None, 0, extra)
    # F3 KXNHLPTS underdog top-line legs (real Kalshi asks + outcomes)
    if len(f3_legs):
        fl = f3_legs.copy()
        fl["gid"] = fl["gid"].astype(str)
        fl = fl.merge(gm, on="gid", how="left")
        ulf = fl[(fl["is_dog"] == 1) & (fl["top_line_skater"] == 1) &
                 (fl["team"] == fl["dog_team"]) & fl["fav_ml_win"].notna()].copy()
        out["f3_pts_underdog_topline_legs"] = int(len(ulf))
        if len(ulf) >= MIN_FORMAL_N:
            gidv = ulf["gid"].astype(str).to_numpy()
            datev = ulf["date"].astype(str).to_numpy()
            yy = pd.to_numeric(ulf["y"], errors="coerce").to_numpy(float)
            p_ml = (pd.to_numeric(ulf["p_fav_k"], errors="coerce").to_numpy(float) *
                    pd.to_numeric(ulf["fair"], errors="coerce").to_numpy(float))
            st_ml = multi_corr_stats(yy, ulf["fav_ml_win"].to_numpy(float), gidv, datev,
                                     SEED + 4501, p_indep_rel=p_ml)
            st_sp = multi_corr_stats(yy, ulf["fav_cover1p5"].to_numpy(float), gidv, datev,
                                     SEED + 4551)
            out["f3_pts_favmlwin"] = st_ml
            out["f3_pts_favcover1p5"] = st_sp
            extra = {"n_dates": int(ulf["date"].nunique()), "n_gids": int(ulf["gid"].nunique()),
                     "surface": "KXNHLPTS real Kalshi ask proxy"}
            _add_corr_formals(tests, "F3PTS|underdog_topline", "FBQ557_F3_CORR", "F3",
                              st_ml, st_sp, 0, extra)
    return out


def run_f3_proxy(f3, hist, tests):
    trp = hist[(hist["stat"] == "points") & (hist["season"].isin(F3_TRAIN_SEASONS))].copy()
    f3 = f3.copy()
    if len(trp) < 100 or len(f3) == 0:
        return {"error": "insufficient train or F3 rows"}, f3
    thresh = {}
    ulf_tr = trp[(trp["is_dog"] == 1) & (trp["top_line_skater"] == 1)]
    v = pd.to_numeric(ulf_tr["topline_dog_score_index"], errors="coerce").to_numpy(float)
    v = v[np.isfinite(v)]
    thresh["topline_dog_score_index_p70"] = float(np.quantile(v, 0.70)) if len(v) else 0.0
    thresh["topline_dog_score_index_med"] = float(np.quantile(v, 0.50)) if len(v) else 0.0
    for arm in ARMS:
        Xtr, Xte = prep_transform(trp, f3, ARM_FEATS[arm])
        beta = fit_offset_logit(Xtr, trp["y"].to_numpy(float),
                                logit(trp["fair_yes"].to_numpy(float)), lam=20.0)
        f3[f"p_{arm}"] = predict_prob(beta, Xte, logit(f3["fair"].to_numpy(float)))
    f3["mask_und_dog_topline"] = ((f3["is_dog"] == 1) & (f3["top_line_skater"] == 1)).astype(bool)
    f3["mask_score_surge"] = (f3["mask_und_dog_topline"] &
                               (pd.to_numeric(f3["topline_dog_score_index"], errors="coerce").fillna(-99) >=
                                thresh["topline_dog_score_index_p70"])).astype(bool)
    out = {"models": {}, "thresholds": thresh, "primary_tag": "M_FULL"}
    for tag in ARMS:
        f3["p_model"] = f3[f"p_{tag}"]
        out["models"][tag] = {}
        for band, lo, hi in BANDS:
            bd = f3[f3["band"] == band].copy() if band != "ALL" else f3.copy()
            bd = bd.reset_index(drop=True)
            out["models"][tag][band] = {"_band_n": int(len(bd)),
                                        "_band_dates": int(bd["date"].nunique()) if len(bd) else 0}
            if len(bd) == 0:
                continue
            fee = fee_taker_ceil(bd["ask"].to_numpy(float))
            edge = bd["p_model"].to_numpy(float) - bd["ask"].to_numpy(float) - fee
            masks = {
                "ALL_YES": np.ones(len(bd), bool),
                "POS_EDGE": edge > 0,
                "TOP_EDGE_20": edge >= np.quantile(edge, 0.80) if len(bd) >= 5 else np.zeros(len(bd), bool),
                "RULE_UND_DOG_TOPLINE": bd["mask_und_dog_topline"].to_numpy(bool),
                "RULE_SCORE_SURGE": bd["mask_score_surge"].to_numpy(bool),
            }
            for arm_name in F3_ARMS:
                m = masks[arm_name]
                if m.sum() == 0:
                    out["models"][tag][band][arm_name] = {"n": 0}
                    continue
                rec = eval_roi_f3(bd, m, seed=SEED + 8000 + len(out["models"]) * 17 +
                                  len(bd) * 3 + len(arm_name))
                out["models"][tag][band][arm_name] = rec
                if rec["n"] >= MIN_FORMAL_N:
                    pref = f"{tag}|F3|{band}|{arm_name}"
                    add_formal(tests, pref + "|taker_roi_ceil", "FBQ557_F3_TAKER_ROI", "F3",
                               "taker_roi_ceil", rec["taker_roi_ceil"], rec["roi_ci_gid"],
                               rec["roi_ci_date"], rec["p_le0_gid"], rec["p_le0_date"],
                               rec["n"], None,
                               {"band": band, "arm": arm_name, "model": tag,
                                "n_dates": rec["n_dates"], "surface": "KXNHLPTS_proxy"})
                    add_formal(tests, pref + "|dBrier", "FBQ557_F3_DBRIER", "F3",
                               "dBrier", rec["dBrier"], rec["dBrier_ci_gid"],
                               rec["dBrier_ci_date"], rec["dBrier_p_gid"],
                               rec["dBrier_p_date"], rec["n"], None,
                               {"band": band, "arm": arm_name, "model": tag,
                                "n_dates": rec["n_dates"], "surface": "KXNHLPTS_proxy"})
                    add_formal(tests, pref + "|dLogLoss", "FBQ557_F3_DLL", "F3",
                               "dLogLoss", rec["dLogLoss"], rec["dLogLoss_ci_gid"],
                               rec["dLogLoss_ci_date"], rec["dLogLoss_p_gid"],
                               rec["dLogLoss_p_date"], rec["n"], None,
                               {"band": band, "arm": arm_name, "model": tag,
                                "n_dates": rec["n_dates"], "surface": "KXNHLPTS_proxy"})
    out["f3_band_counts"] = {band: {"n_all_yes": int((f3["band"] == band).sum()) if band != "ALL" else int(len(f3)),
                                    "n_dates": int(f3.loc[(f3["band"] == band) if band != "ALL" else pd.Series(True, index=f3.index), "date"].nunique())}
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
    if len(f3) and "ticker" in f3.columns:
        fcols = ["ticker", "p_M_FULL", "is_dog", "top_line_skater",
                 "topline_dog_score_index", "mask_und_dog_topline", "mask_score_surge"]
        fsub = f3[[c for c in fcols if c in f3.columns]].drop_duplicates("ticker")
        sdf = sdf.merge(fsub, on="ticker", how="left")
        out["panel_shadow_overlap_rows"] = int(sdf["p_M_FULL"].notna().sum()) if "p_M_FULL" in sdf else 0
        out["panel_shadow_overlap_frac"] = safe(out["panel_shadow_overlap_rows"] / max(len(sdf), 1))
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
        if "mask_und_dog_topline" in sub:
            arms["RULE_UND_DOG_TOPLINE"] = sub["mask_und_dog_topline"].fillna(False).to_numpy(bool)
            arms["RULE_SCORE_SURGE"] = sub["mask_score_surge"].fillna(False).to_numpy(bool)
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
                    add_formal(tests, f"M_FULL|F3|{band}|{arm_name}|maker_{post}_roi_ceil",
                               "FBQ557_F3_MAKER_ROI", "F3", f"maker_{post}_roi_ceil",
                               rg["roi"], rg["ci95"], rd["ci95"], rg["p_le0"], rd["p_le0"],
                               nf, len(s),
                               {"band": band, "arm": arm_name, "model": "M_FULL",
                                "posting": post, "n_dates": int(s["slate_date"].nunique()),
                                "n_fill": nf, "surface": "KXNHLPTS_proxy_shadow_sim"})
                if arm_name != "ALL_YES" and nf >= 5:
                    arm_mask_full = arms[arm_name]
                    red = boot_as_reduction(sub, arm_mask_full, Fcol, "gid",
                                            seed=SEED + 15000 + len(arm_name) * 5)
                    redd = boot_as_reduction(sub, arm_mask_full, Fcol, "slate_date",
                                             seed=SEED + 15100 + len(arm_name) * 5)
                    rec["as_reduction_gid"] = red.get("est")
                    rec["as_reduction_ci_gid"] = red.get("ci95")
                    rec["as_reduction_ci_date"] = redd.get("ci95")
                    if red.get("est") is not None and red.get("p") is not None:
                        add_formal(tests, f"M_FULL|F3|{band}|{arm_name}|as_reduction_{post}",
                                   "FBQ557_F3_MAKER_AS", "F3", f"as_reduction_{post}",
                                   red.get("est"), red.get("ci95"), redd.get("ci95"),
                                   red.get("p"), redd.get("p"), int(len(s)), int(nf),
                                   {"band": band, "arm": arm_name, "model": "M_FULL",
                                    "posting": post, "n_dates": int(s["slate_date"].nunique()),
                                    "n_fill": nf, "surface": "KXNHLPTS_proxy_shadow_sim"})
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


def compute_gates(results, tests, f3_sog_available=False):
    by_id = {t["id"]: t for t in tests}
    deploy_hits = []
    edge_hits = []
    as_hits = []
    maker_only_hits = []
    seen = set()
    for t in tests:
        if t.get("family") not in ("FBQ557_HIST_DBRIER", "FBQ557_HIST_DLL"):
            continue
        parts = t["id"].split("|")
        if len(parts) < 5:
            continue
        arm, fold, band, stat, metric = parts[:5]
        if fold not in ("F1", "F2") or metric not in ("dBrier", "dLogLoss"):
            continue
        t1 = by_id.get(f"{arm}|F1|{band}|{stat}|{metric}")
        t2 = by_id.get(f"{arm}|F2|{band}|{stat}|{metric}")
        if test_pass(t1) and test_pass(t2) and (t1.get("n_a") or 0) >= MIN_FORMAL_N and (t2.get("n_a") or 0) >= MIN_FORMAL_N:
            key = (arm, band, stat, metric)
            if key not in seen:
                seen.add(key)
                deploy_hits.append({
                    "model": arm, "band": band, "stat": stat, "metric": metric,
                    "F1_est": t1["est"], "F2_est": t2["est"],
                    "F1_n": t1["n_a"], "F2_n": t2["n_a"],
                    "F1_q": t1.get("q_bh_p_gid"), "F2_q": t2.get("q_bh_p_gid"),
                })
    for t in tests:
        if t.get("family") == "FBQ557_F3_MAKER_AS" and test_pass(t, require_dates=15):
            if (t.get("n_a") or 0) >= 20:
                as_hits.append({"id": t["id"], "est": t["est"], "n_a": t["n_a"],
                                "n_dates": (t.get("extra") or {}).get("n_dates"),
                                "q_bh_gid": t.get("q_bh_p_gid")})
    for t in tests:
        if t.get("family") == "FBQ557_F3_MAKER_ROI" and test_pass(t, require_dates=15):
            maker_only_hits.append({"id": t["id"], "est": t["est"]})
    # SOG primary EDGE: F3 SOG real Kalshi asks are structurally absent -> no edge_hits
    if f3_sog_available:
        for t in tests:
            if t.get("family") == "FBQ557_F3_TAKER_ROI" and test_pass(t, require_dates=15):
                edge_hits.append({"id": t["id"], "est": t["est"], "route": "taker"})
    f3_gate = bool((results.get("data_coverage", {}) or {}).get("f3_coverage_gate"))
    EDGE = bool(len(edge_hits) > 0 and f3_gate and f3_sog_available)
    DEPLOYABLE_FIX = bool(len(deploy_hits) > 0 or len(as_hits) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "edge_hits": edge_hits, "deployable_hits": deploy_hits,
        "maker_as_hits": as_hits, "maker_roi_hits_15d": maker_only_hits,
        "f3_coverage_gate": f3_gate, "f3_sog_available": bool(f3_sog_available),
        "note": ("F3 SOG real Kalshi asks are structurally absent (KXNHLSOG has zero "
                 "series/quotes/results in the Dec-2026 store); F3 real-ask player "
                 "test is KXNHLPTS-only and is reported as a proxy, not a SOG EDGE."),
    }


def run_frozen_eval(f3, pcol, variant):
    log("running frozen_evaluator + blind_recompute on primary F3 taker rows ...")
    fsum = {"preds_rows": 0, "variant": variant}
    blind = None
    try:
        sub = f3[f3["band"] == "35_65"].copy()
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
               "--study-id", "FBQ557", "--variant-id", variant,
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
    L = []
    L.append("# FBQ-557 — NHL Score-Effects Trailing-Team Shot Surge: Underdog ML/Spread Loss x Top-Line Skater SOG YES Negative-Correlation Stack")
    L.append("")
    L.append(f"- Study: **{STUDY}**; generated: {res['generated']}; seed: {SEED}; bootstrap B: {B_BOOT}.")
    L.append(f"- Verdict: **{res['gates']['verdict']}** (EDGE={res['gates']['EDGE']}, DEPLOYABLE_FIX={res['gates']['DEPLOYABLE_FIX']}).")
    L.append("")
    cov = res["data_coverage"]
    L.append("## 1. Data & coverage")
    L.append("")
    L.append(f"- `fs_nhl_base.parquet` is absent in this workspace and raw `data/raw/nhl_pbp` is archived/offloaded. Canonical panel: `fs_nhl_dataset.parquet` ({cov['dataset_rows']:,} rows; derived PBP Corsi/Fenwick/on-ice/PP/TOI) + `fs_nhl_contracts_features.parquet` (real-vig player closes) + `data/raw/nhl_box/*.json` ({cov['box_files_scanned']} files) + `team_games.pkl` + `games_analysis.pkl`.")
    L.append(f"- `data/odds_hist.db` opened strictly read-only (`?mode=ro`) for auditing only: `{json.dumps(cov.get('odds_hist_readonly_audit', {}))}`.")
    L.append(f"- Historical real-vig consensus YES contracts (2023-24..2026-27): **{cov['hist_rows_after_filters']:,}** rows after filters; bands: {cov['hist_band_counts']}; by season/stat/band: `{json.dumps(cov['hist_rows_by_season_stat_band'])[:600]}`.")
    L.append(f"- Historical filters: Nov 28-29 excluded={cov['hist_filters']['nov_28_29_excluded']}, books<2 excluded={cov['hist_filters']['books_lt2_excluded']}, ask/vig/fair excluded={cov['hist_filters']['ask_vig_fair_excluded']}; `translated_main_fair` rows used = **0**; ask is real-vig book decimal odds (1/over_decimal), fair is de-vigged `market_p`.")
    gf3 = cov["global_f3"]
    L.append(f"- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): global joined Dec rows={gf3['quote_time_log_dec_rows_joined']:,}, ticker-sides={gf3['quote_time_log_dec_ticker_sides']:,}, ET dates={gf3['quote_time_log_dec_et_dates']} ({gf3['quote_time_log_dec_min']}..{gf3['quote_time_log_dec_max']}); results Dec rows={cov['results_dec']['results_dec_rows']:,}, Dec tickers={cov['results_dec']['results_dec_tickers']:,}, Dec ET dates={cov['results_dec']['results_dec_et_dates']}. **Global F3 coverage gate (15+ dates, 23k+ ticker-sides) = {cov['f3_coverage_gate']}**.")
    L.append(f"- **KXNHLSOG has zero quote/results in the Dec-2026 F3 store** (series audit `{json.dumps(gf3['series_joined_counts'])}`); F3 SOG real-ask pricing is structurally unavailable. F3 real-ask player test is **KXNHLPTS-only (proxy)**.")
    f3a = cov["f3_nhl_pts"]
    L.append(f"- F3 KXNHLPTS YES legs: paired tickers={f3a['paired_tickers_after_both_sides']}, box-matched={f3a['box_matched_tickers']}, DNP/unmatched excluded={f3a['dnp_or_unmatched_excluded']}, box-vs-result agreement={fmt(f3a['box_outcome_agreement'],4)}, legs after ask/spread={f3a['legs_after_ask_spread']:,} over **{f3a['legs_dates']} ET dates**; bands={f3a['legs_band_counts']}; underdog top-line legs={f3a.get('legs_underdog_topline')}.")
    kg = cov["kalshi_game"]
    L.append(f"- F3 KXNHLGAME pre-tip real quotes: rows={kg['kxnhlgame_quote_rows']}, tickers={kg['kxnhlgame_tickers']}, ET dates={kg['kxnhlgame_et_dates']}, box-matched games={kg['kxnhlgame_matched_gids']}, unmatched={kg['kxnhlgame_unmatched_tickers']}; KXNHLSPREAD yes/no quotes are also present (audited); used to define pre-tip favorite/underdog and ML/spread outcomes.")
    L.append(f"- F3 DNP/unmatched excluded: {f3a['dnp_or_unmatched_excluded']}; spread<=0.05 both sides; exact ceil taker fee applied to ROI. `fbq404_work/shadow_sim.parquet` used for maker sim (raw `shadow_quotes.db` offloaded/not opened).")
    L.append("")
    L.append("## 2. Pre-tip causal custom features (t2735u creative candidates)")
    L.append("")
    L.append("- Strictly prior rolling player/team windows (shifted before current game, zero same-game leakage): SOG/CF/FF/on-ice per-60 `sog60_5/10/20`, `icf60_10`, `iff60_10`, `oncf60_10`, `onca60_10`, `cf_share_10`, `iff_share_10`, usage `toi_r10`, `pp_share_r10`, `pp_toi_r10`; team prior shots/Corsi and schedule rest.")
    L.append("- **Score-effect sensitivities (player-level)**: prior SOG in team losses vs wins `sog_loss_surge_prior10`, prior SOG in trail2 games vs not `sog_trail_surge_prior10`, prior SOG in blowout-loss games vs not `sog_blowout_surge_prior10`; EB-shrunk conditional means `sog_loss_mean_prior10`, `sog_win_mean_prior10`.")
    L.append("- **Team trailing shot-surge priors**: `team_sog_trail_surge_prior10`, `team_sog_blowout_surge_prior10`, `trail2_rate_prior20`, `blowout_loss_rate_prior20`, `team_sog_f_prior10`, `team_sog_a_prior10`, opponent `opp_sog_a_prior10`, `opp_cf_share_prior10`, `opp_trail2_rate_prior20`.")
    L.append("- **Top-line proxy** (strictly pre-tip): forward rank within team by prior expected SOG (`sog_rate60_prior * toi_prior / 60`); `top_line_skater` = top-6 forwards (top two lines), `top_line_skater3` = top-3 forward sensitivity; `pp_top_prior` = PP share >= 0.40.")
    L.append("- **Underdog/ML-spread context**: closing team ML probability `team_p_ml` (home/away properly oriented), `is_dog`, `is_heavy_dog`, `dog_strength`, `is_home_dog`, closing total `close_tot`.")
    L.append(f"- {len(T2735U_NEW)} t2735u creative candidate variables: `{', '.join(T2735U_NEW)}`.")
    L.append(f"- Feature finite coverage — hist: `{json.dumps(res['feature_coverage']['hist'])}`; F3: `{json.dumps(res['feature_coverage']['f3'])}`.")
    L.append("- Note: raw PBP event files are archived, so in-game P2/P3 trailing splits are proxied by game-level `trail2`/`lead2`/blowout-loss flags from `team_games.pkl` and by strictly prior rolling player/team SOG rates. This limitation is disclosed.")
    L.append("")
    L.append("## 3. Empirical negative correlation & score-effects mechanism")
    L.append("")
    mech = res.get("mech", {})
    L.append(f"- Trailing-team shot surge check (`trail2` vs not, 2023-26): `{json.dumps(mech.get('team_sog_trail2', {}))}`.")
    L.append(f"- Trailing-team Corsi surge check: `{json.dumps(mech.get('team_cf_trail2', {}))}`.")
    L.append(f"- Top-line underdog player raw SOG trailing vs not: `{json.dumps(mech.get('topline_dog_sog_trail2', {}))}`.")
    L.append(f"- Top-line underdog player raw SOG blowout-loss vs not: `{json.dumps(mech.get('topline_dog_sog_blowout', {}))}`.")
    hc = res.get("hist_corr", {})
    L.append(f"- Historical underdog top-line legs: {hc.get('n_underdog_topline_legs', 0)}; empirical correlation between favorite ML/spread win and underdog top-line SOG/points YES (B=2000 gid/date clustered):")
    L.append("")
    L.append("| Fold | Stat | Band | n | P(YES|fav win) | P(YES|fav loss) | diff | diff CI(gid) | corr | joint resid | joint CI(gid) |")
    L.append("|---|---|---|---:|---:|---:|---:|---|---:|---:|---|")
    for key in sorted(hc.keys()):
        if key == "n_underdog_topline_legs" or not isinstance(hc[key], dict):
            continue
        fold, stat, band = key.split("|")
        rec = hc[key]
        st = rec.get("favmlwin") or {}
        L.append(f"| {fold} | {stat} | {band} | {rec.get('n', 0)} | {fmt(st.get('p_yes_favwin'),4)} | {fmt(st.get('p_yes_favloss'),4)} | {fmt(st.get('diff'),5)} | {ci_txt(st.get('diff_ci_gid'),5)} | {fmt(st.get('corr'),4)} | {fmt(st.get('joint_resid'),5)} | {ci_txt(st.get('joint_ci_gid'),5)} |")
    L.append("")
    fc = res.get("f3_corr", {})
    L.append(f"- F3 Dec-2026 box outcome correlation (SOG market absent): box underdog top-line rows={fc.get('f3_box_underdog_topline_rows')}, games={fc.get('f3_box_games')}, ET dates={fc.get('f3_box_dates')}; F3 KXNHLPTS underdog top-line legs={fc.get('f3_pts_underdog_topline_legs')}.")
    L.append("")
    L.append("| F3 Surface | P(YES|fav win) | P(YES|fav loss) | diff | diff CI(gid) | corr | joint resid | joint CI(gid) |")
    L.append("|---|---:|---:|---:|---|---:|---:|---|")
    for k in ["sog_ge2_favmlwin", "sog_ge3_favmlwin", "points_ge1_favmlwin",
              "sog_ge2_favcover1p5", "sog_ge3_favcover1p5",
              "points_ge1_favcover1p5", "f3_pts_favmlwin", "f3_pts_favcover1p5"]:
        st = fc.get(k)
        if not isinstance(st, dict):
            continue
        L.append(f"| {k} | {fmt(st.get('p_yes_favwin'),4)} | {fmt(st.get('p_yes_favloss'),4)} | {fmt(st.get('diff'),5)} | {ci_txt(st.get('diff_ci_gid'),5)} | {fmt(st.get('corr'),4)} | {fmt(st.get('joint_resid'),5)} | {ci_txt(st.get('joint_ci_gid'),5)} |")
    L.append("")
    L.append("## 4. F1/F2 OOS probability results vs B1_market_close (real-vig consensus)")
    L.append("")
    L.append("dBrier / dLogLoss > 0 means model beats B1_market_close (de-vigged closing fair `market_p`). All formal cells n>=20; B=2000 gid/ET-date clustered.")
    L.append("")
    tests_by_id = res.get("_tests_by_id", {})
    L.append("| Fold | Stat | Band | Model | n | hit | mean B1 | mean model | dBrier | dBrier CI(gid) | dLogLoss | dLL CI(gid) | q_bh dBrier |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---:|")
    hr = res.get("hist_results", {})
    for fname in ["F1", "F2"]:
        for stat in STATS:
            for band in ["35_65", "ALL"]:
                for arm in ARMS:
                    rec = (hr.get(fname, {}).get(stat, {}) or {}).get(f"{band}|{arm}")
                    if not isinstance(rec, dict) or not rec.get("n"):
                        continue
                    tdb = tests_by_id.get(f"{arm}|{fname}|{band}|{stat}|dBrier", {})
                    L.append(f"| {fname} | {stat} | {band} | {arm} | {rec.get('n',0)} | {fmt(rec.get('hit'))} | {fmt(rec.get('mean_market'))} | {fmt(rec.get('mean_model'))} | {fmt(rec.get('dBrier'),5)} | {ci_txt(rec.get('dBrier_ci_gid'),5)} | {fmt(rec.get('dLogLoss'),5)} | {ci_txt(rec.get('dLogLoss_ci_gid'),5)} | {fmt(tdb.get('q_bh_p_gid'),3)} |")
    L.append("")
    L.append("## 5. F3 Dec-2026 real Kalshi asks (KXNHLPTS proxy; SOG asks absent)")
    L.append("")
    fs = res.get("f3_study", {})
    L.append(f"- KXNHLPTS thresholds: `{json.dumps(fs.get('thresholds', {}))}`; band counts: `{json.dumps(fs.get('f3_band_counts', {}))}`.")
    L.append("- KXNHLSOG is absent from the F3 store; no SOG taker/maker EDGE claim is possible. KXNHLPTS results below are a real-ask proxy only.")
    L.append("")
    L.append("| Band | Model | Arm | n | dates | hit | mean ask | mean fair | taker ROI ceil | ROI CI(gid) | dBrier | dBrier CI(gid) |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|")
    for band in ["35_65", "ALL"]:
        for tag in ARMS:
            md = (fs.get("models", {}).get(tag, {}) or {}).get(band, {})
            for arm_name in F3_ARMS:
                rec = md.get(arm_name) if isinstance(md, dict) else None
                if not isinstance(rec, dict) or not rec.get("n"):
                    continue
                L.append(f"| {band} | {tag} | {arm_name} | {rec.get('n',0)} | {rec.get('n_dates',0)} | {fmt(rec.get('hit'))} | {fmt(rec.get('mean_ask'))} | {fmt(rec.get('mean_fair'))} | {fmt(rec.get('taker_roi_ceil'),4)} | {ci_txt(rec.get('roi_ci_gid'),4)} | {fmt(rec.get('dBrier'),5)} | {ci_txt(rec.get('dBrier_ci_gid'),5)} |")
    L.append("")
    L.append("## 6. Fill-conditional maker simulation (`shadow_sim.parquet` — diagnostic)")
    L.append("")
    ms = res.get("maker_sim", {})
    L.append(f"- Source `fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` offloaded/not opened): NHL KXNHLPTS YES rows={ms.get('n_rows_nhl_pts_yes')}, tickers={ms.get('n_tickers')}, gids={ms.get('n_gids')}, ET dates={ms.get('n_dates')}; too_short_15d=**{ms.get('too_short_15d')}**. Panel overlap rows={ms.get('panel_shadow_overlap_rows')}.")
    L.append("- Fill rule: strict `min_side_ask_pretip <= L`; maker fee `ceil(0.0175*p*(1-p)*100)/100`; `E[y | fill]` and adverse selection priced.")
    L.append("")
    L.append("| Band | Posting | Arm | n | n_fill | fill rate | y_all | y_fill | AS vs all | AS CI(gid) | maker ROI fill ceil | ROI CI(gid) |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|")
    for band in ["35_65", "ALL"]:
        bc = (ms.get("bands", {}) or {}).get(band, {})
        for post in ["bid", "bid1c"]:
            pout = (bc.get("posting", {}) or {}).get(post, {})
            for arm_name, rec in pout.items():
                if not isinstance(rec, dict) or not rec.get("n"):
                    continue
                L.append(f"| {band} | {post} | {arm_name} | {rec.get('n',0)} | {rec.get('n_fill',0)} | {fmt(rec.get('fill_rate'),3)} | {fmt(rec.get('y_all'),4)} | {fmt(rec.get('y_fill'),4)} | {fmt(rec.get('adverse_vs_all'),4)} | {ci_txt(rec.get('ci_gid_adverse_vs_all'),4)} | {fmt(rec.get('maker_roi_fill_ceil'),4)} | {ci_txt(rec.get('maker_roi_ci_gid'),4)} |")
    L.append("")
    L.append("## 7. Multiplicity, gates & verdict")
    L.append("")
    fsum = res["formal_summary"]
    g = res["gates"]
    L.append(f"- Formal tests={fsum['n_tests']}, BH q<=0.05 (gid)={fsum['n_q_bh_gid_le05']}, BH q<=0.05 (date)={fsum['n_q_bh_date_le05']}, Holm<=0.05 (gid)={fsum['n_holm_gid_le05']}, Holm<=0.05 (date)={fsum['n_holm_date_le05']}; B={B_BOOT} gid/ET-date clustered; families={json.dumps(fsum['families'])}.")
    L.append(f"- **EDGE gate -> FAIL**: requires F1 & F2 OOS beat B1_market_close (Brier+log-loss, clustered CI, BH q<=0.05) AND positive net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET dates Dec-2026 F3. F3 SOG real Kalshi asks are absent, so edge_hits={len(g['edge_hits'])}; global F3 coverage gate={g['f3_coverage_gate']}.")
    L.append(f"- **DEPLOYABLE FIX gate -> {'PASS' if g['DEPLOYABLE_FIX'] else 'FAIL'}**: strictly beats B1_market_close on F1 & F2 OOS Brier/log-loss or fill-conditional AS reduction with BH q<=0.05; deployable_hits={len(g['deployable_hits'])}, maker_as_hits={len(g['maker_as_hits'])}.")
    L.append(f"- **Verdict: {g['verdict']}**.")
    L.append("")
    L.append("## 8. Frozen evaluator + blind recompute")
    L.append("")
    fe = res.get("frozen_evaluator", {})
    L.append(f"- Primary row variant: `{fe.get('variant')}` ({fe.get('preds_rows')} rows, {fe.get('n_dates')} dates) — KXNHLPTS proxy.")
    L.append(f"- frozen_evaluator: `{json.dumps(fe.get('metrics', {}), default=str)[:800]}`")
    L.append(f"- blind_recompute: `{json.dumps(res.get('blind_recompute'), default=str)[:900]}`")
    L.append("- Temp prediction CSV/JSON files were deleted after the checks; no intermediate prediction dumps remain.")
    L.append("")
    L.append("## 9. Artifacts & guardrails")
    L.append("")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`; metrics JSON: `research/freebuff_runs/{STEM}.json`; report MD: `research/freebuff_runs/{STEM}.md`; 5-line summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.")
    L.append("- Guardrails: zero `translated_main_fair` rows; ET `slate_date` joins everywhere; Nov 28-29 excluded; full Dec-2026 F3 coverage audited from quote_time_log + results.jsonl; maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask<=L, 6 ET dates -> diagnostic only); `data/odds_hist.db` opened ?mode=ro audit only (zero writes); no master.db/pm.db/snapshots.db/-wal/-shm; no live wiring, bets, APIs, secrets, or git push.")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L) + "\n")


def append_master(res):
    if os.environ.get("FBQ557_SMOKE"):
        log("SMOKE mode: skipping MASTER_FINDINGS append")
        return
    g = res["gates"]
    cov = res["data_coverage"]
    r65 = ((res.get("f3_study", {}).get("models", {}).get("M_FULL", {}) or {}).get("35_65", {}) or {}).get("ALL_YES", {})
    lines = [
        f"## FBQ-557 verified summary ({datetime.now(ET).strftime('%Y-%m-%d')})",
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); NHL score-effects trailing-team shot surge / underdog ML-spread loss x top-line skater SOG YES negative-correlation stack; F1/F2 real-vig book consensus (translated_main_fair used=0), F3 Dec-2026 real Kalshi asks spread<=0.05 exact ceil fees DNP excluded; global F3 coverage gate={cov['f3_coverage_gate']} (Dec ET dates={cov['global_f3']['quote_time_log_dec_et_dates']}, ticker-sides={cov['global_f3']['quote_time_log_dec_ticker_sides']:,}); KXNHLSOG F3 series=0 quotes/results (F3 real-ask player test KXNHLPTS-only, {cov['f3_nhl_pts']['legs_dates']} ET dates).",
        f"2. **Historical F1/F2 OOS vs B1_market_close:** contracts rows={cov['hist_rows_after_filters']:,}, bands={cov['hist_band_counts']}; formal tests={res['formal_summary']['n_tests']}, BH q<=0.05 gid={res['formal_summary']['n_q_bh_gid_le05']}, date={res['formal_summary']['n_q_bh_date_le05']}, Holm gid={res['formal_summary']['n_holm_gid_le05']}; deployable_hits={len(g['deployable_hits'])}; empirical negative-correlation tests in hist_corr/F3_corr; score-effect trailing surge mech in JSON.",
        f"3. **F3 KXNHLPTS YES proxy real-ask taker (35-65c ALL_YES, M_FULL):** n={r65.get('n',0)} (dates={r65.get('n_dates',0)}) taker ROI={fmt(r65.get('taker_roi_ceil'),4)} CI_gid={ci_txt(r65.get('roi_ci_gid'),4)} CI_date={ci_txt(r65.get('roi_ci_date'),4)}; dBrier={fmt(r65.get('dBrier'),5)}; edge_hits={len(g['edge_hits'])} (SOG F3 absent).",
        f"4. **Maker sim & guardrails:** maker_fill_simulator.py on fbq404_work/shadow_sim.parquet NHL KXNHLPTS YES rows={res['maker_sim'].get('n_rows_nhl_pts_yes')}, dates={res['maker_sim'].get('n_dates')} (<15 diagnostic) strict min ask<=L fill-conditional AS/ROI priced; zero translated_main_fair rows; ET slate_date everywhere, Nov28-29 excluded; data/odds_hist.db opened ?mode=ro audit only (zero writes); raw shadow_quotes.db not opened; frozen_evaluator+blind_recompute run on primary F3 proxy rows then temp preds deleted.",
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `research/freebuff_runs/{STEM}.json`, `research/freebuff_runs/{STEM}.md`, this 5-line append; no live wiring/API/secrets/bets/git push.",
    ]
    if os.path.exists(MASTER_PATH):
        try:
            txt = open(MASTER_PATH, encoding="utf-8", errors="ignore").read()
            if "## FBQ-557 verified summary" in txt:
                log("MASTER_FINDINGS already has FBQ-557 summary; skip duplicate append")
                return
        except Exception:
            pass
    with open(MASTER_PATH, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("Appended 5-line verified summary to MASTER_FINDINGS.md")


def main():
    log("FBQ-557 start")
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
    team_all, team_meta = load_team_panel(box_team)
    log(f"Team panel rows={len(team_all)}, seasons={team_meta['team_panel_seasons']}")
    log("Building causal player panel...")
    pf, pf_audit = build_player_panel(box_player, team_all)
    log(f"Player panel rows={len(pf)}, box appended={pf_audit['box_player_rows_added']}, top6_hist={pf_audit['top6_fwd_hist_frac']}")
    log("Building historical real-vig legs...")
    hist, hist_audit = load_hist_legs(pf)
    log("Auditing Dec-2026 F3 coverage + loading Kalshi maps + KXNHLPTS legs...")
    res_map, res_counts = load_results_map()
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y": list(res_map.values())})
    global_cov = global_f3_coverage(res_df)
    res_audit = results_dec_audit()
    kalshi_team_map, kalshi_games, kg_audit = load_kalshi_game_map(box_team)
    f3, f3_audit = load_f3_legs(pf, box_player, kalshi_team_map, res_map, global_cov)
    f3_coverage_gate = bool(
        global_cov["quote_time_log_dec_et_dates"] >= 15 and
        global_cov["quote_time_log_dec_ticker_sides"] >= 23000 and
        res_audit["results_dec_et_dates"] >= 15
    )
    f3_sog_available = bool((global_cov.get("series_joined_counts", {}).get("KXNHLSOG", {}) or {}).get("rows", 0) > 0)
    log(f"F3 coverage: global_dec_ticker_sides={global_cov['quote_time_log_dec_ticker_sides']:,}, "
        f"dec_et_dates={global_cov['quote_time_log_dec_et_dates']}, gate={f3_coverage_gate}; "
        f"KXNHLSOG_available={f3_sog_available}; KXNHLPTS legs={len(f3)}, dates={f3_audit.get('legs_dates')}")
    feat_cov_cols = [c for c in ["sog_trail_surge_prior10", "sog_blowout_surge_prior10",
                                 "sog_loss_surge_prior10", "team_p_ml", "top_line_skater",
                                 "topline_dog_score_index", "sog60_10", "pp_share_prior"]
                     if c in hist.columns]
    feature_cov = {
        "hist": {c: safe(pd.to_numeric(hist[c], errors="coerce").notna().mean(), 4) for c in feat_cov_cols},
        "f3": {c: safe(pd.to_numeric(f3[c], errors="coerce").notna().mean(), 4)
               for c in feat_cov_cols if c in f3.columns} if len(f3) else {},
    }
    tests = []
    log("Running F1/F2 walk-forward OOS evaluation vs B1_market_close...")
    hist_results = run_hist_study(hist, tests)
    log(f"Hist OOS done; formal tests so far={len(tests)}")
    log("Running historical correlation / score-effect mechanism tests...")
    hist_corr = run_hist_corr(hist, tests)
    mech = run_mech_tests(team_all, pf, tests)
    log(f"Hist corr/mech done; formal tests so far={len(tests)}")
    log("Running F3 correlation + KXNHLPTS proxy evaluation...")
    f3_corr = run_f3_corr(pf, kalshi_games, f3, tests)
    f3_study, f3 = run_f3_proxy(f3, hist, tests)
    log(f"F3 proxy done; formal tests so far={len(tests)}")
    log("Running shadow_sim maker simulation...")
    maker_sim = run_maker_sim(f3, tests)
    log(f"Maker sim done; formal tests={len(tests)}")
    apply_multiplicity(tests)
    formal_summary = {
        "n_tests": int(len(tests)),
        "n_q_bh_gid_le05": int(sum(1 for t in tests if (t.get("q_bh_p_gid") or 1) <= 0.05)),
        "n_q_bh_date_le05": int(sum(1 for t in tests if (t.get("q_bh_p_date") or 1) <= 0.05)),
        "n_holm_gid_le05": int(sum(1 for t in tests if (t.get("p_holm_p_gid") or 1) <= 0.05)),
        "n_holm_date_le05": int(sum(1 for t in tests if (t.get("p_holm_p_date") or 1) <= 0.05)),
        "families": {str(k): int(v) for k, v in pd.Series([t["family"] for t in tests]).value_counts().items()},
    }
    odds_audit = audit_odds_hist_readonly()
    data_coverage = {
        "odds_hist_readonly_audit": odds_audit,
        "dataset_rows": pf_audit["dataset_rows"],
        "box_files_scanned": team_meta["box_files_scanned"],
        "box_player_rows": pf_audit["box_player_rows"],
        "team_panel_rows": team_meta["team_panel_rows"],
        "team_panel_seasons": team_meta["team_panel_seasons"],
        "player_panel_rows": pf_audit["panel_rows"],
        "hist_rows_after_filters": hist_audit["after_filters_rows"],
        "hist_band_counts": hist_audit["band_counts"],
        "hist_stat_counts": hist_audit["stat_counts"],
        "hist_rows_by_season_stat_band": hist_audit["rows_by_season_stat_band"],
        "hist_underdog_topline_counts": hist_audit["underdog_topline_counts"],
        "hist_filters": {
            "nov_28_29_excluded": hist_audit["nov_28_29_excluded"],
            "books_lt2_excluded": hist_audit["books_lt2_excluded"],
            "ask_vig_fair_excluded": hist_audit["ask_vig_fair_excluded"],
            "translated_main_fair_rows_used": 0,
        },
        "global_f3": global_cov,
        "results_dec": res_audit,
        "f3_nhl_pts": f3_audit,
        "kalshi_game": kg_audit,
        "f3_coverage_gate": f3_coverage_gate,
        "f3_sog_available": f3_sog_available,
    }
    res = {
        "study": STUDY,
        "generated": str(datetime.now(ET)),
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "guardrails": {
            "synthetic_ask_roi_banned": True,
            "translated_main_fair_used": 0,
            "f1_f2_price_source": "real-vig multi-book sportsbook consensus (fs_nhl_contracts_features)",
            "f3_real_kalshi": True,
            "f3_kxnhl_sog_available": f3_sog_available,
            "f3_kxnhl_pts_proxy_dates": f3_audit.get("legs_dates"),
            "et_slate_date_joins": True,
            "nov_28_29_excluded": True,
            "maker_sim": "maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask<=L)",
            "sqlite_opened": "data/odds_hist.db read-only (?mode=ro) audit only",
            "odds_hist_readonly_audit": odds_audit,
            "fs_nhl_base_present": False,
            "raw_nhl_pbp_available": False,
            "fs_nhl_panel_substituted": "fs_nhl_dataset.parquet + fs_nhl_contracts_features.parquet + nhl_box/*.json + team_games.pkl + games_analysis.pkl",
        },
        "feature_groups": {"CTX": CTX, "CORE": CORE, "UNDERDOG": UNDERDOG,
                           "SCORE": SCORE, "TOPLINE": TOPLINE, "OPP": OPP,
                           "CREATIVE": CREATIVE_BASE, "t2735u_new": T2735U_NEW,
                           "arm_feats": {k: v for k, v in ARM_FEATS.items()}},
        "feature_coverage": feature_cov,
        "data_coverage": data_coverage,
        "hist_results": hist_results,
        "hist_corr": hist_corr,
        "mech": mech,
        "f3_corr": f3_corr,
        "f3_study": f3_study,
        "maker_sim": maker_sim,
        "formal_tests": tests,
        "formal_summary": formal_summary,
        "gates": compute_gates({"data_coverage": data_coverage}, tests, f3_sog_available),
    }
    if os.environ.get("FBQ557_SMOKE"):
        log("SMOKE mode: skipping frozen_evaluator + blind_recompute")
        fsum, blind = {"variant": "SMOKE_SKIPPED"}, None
    else:
        log("Running frozen evaluator + blind recompute...")
        fsum, blind = run_frozen_eval(f3, "p_M_FULL", "FBQ557_PRIMARY_F3_KXNHLPTS_35_65")
    res["frozen_evaluator"] = fsum
    res["blind_recompute"] = blind
    res["_tests_by_id"] = {t["id"]: t for t in tests}
    res = to_jsonable(res)
    res.pop("_tests_by_id", None)
    with open(JSON_PATH, "w") as fh:
        json.dump(res, fh, indent=1)
    # report needs test q values
    res["_tests_by_id"] = {t["id"]: t for t in tests}
    write_report(res)
    append_master(res)
    res = to_jsonable(res)
    res.pop("_tests_by_id", None)
    with open(JSON_PATH, "w") as fh:
        json.dump(res, fh, indent=1)
    for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
        if os.path.exists(pth):
            try:
                os.remove(pth)
            except Exception:
                pass
    g = res["gates"]
    r65 = ((res.get("f3_study", {}).get("models", {}).get("M_FULL", {}) or {}).get("35_65", {}) or {}).get("ALL_YES", {})
    print(json.dumps({
        "study": STUDY,
        "verdict": g["verdict"],
        "EDGE": g["EDGE"],
        "DEPLOYABLE_FIX": g["DEPLOYABLE_FIX"],
        "hist_rows": data_coverage["hist_rows_after_filters"],
        "f3_legs": f3_audit.get("legs_after_ask_spread"),
        "f3_dates": f3_audit.get("legs_dates"),
        "f3_coverage_gate": f3_coverage_gate,
        "f3_sog_available": f3_sog_available,
        "formal_tests": formal_summary["n_tests"],
        "bh_gid_le05": formal_summary["n_q_bh_gid_le05"],
        "deployable_hits": len(g["deployable_hits"]),
        "edge_hits": len(g["edge_hits"]),
        "maker_rows": maker_sim.get("n_rows_nhl_pts_yes"),
        "maker_dates": maker_sim.get("n_dates"),
        "f3_proxy_35_65_all_yes_n": r65.get("n"),
        "f3_proxy_35_65_taker_roi": r65.get("taker_roi_ceil"),
        "frozen_metrics": fsum.get("metrics"),
        "blind_result": (blind or {}).get("result"),
        "json": JSON_PATH,
        "md": MD_PATH,
    }, indent=1))
    log("FBQ-557 done")


if __name__ == "__main__":
    main()

