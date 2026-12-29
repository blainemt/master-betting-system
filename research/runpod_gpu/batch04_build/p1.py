#!/usr/bin/env python3
"""Runpod GPU Batch 04: Teammate-injury / vacated-usage + blowout-minutes / pace-mismatch
GPU regime modeling, plus a 10M-trial CUDA Kalshi 5x4 Floor-Test Grid & portfolio
correlation optimizer.  Research only.

Reads ONLY safe exported research files (parquet / jsonl) from --data-dir. Never touches
production databases or live models. Core 6 sports only (NBA, NFL, NHL, NCAAB [shadow-only],
NCAAF, MLB).

Stage A  Leak-free regime features (blowout risk, favorite/underdog, total-vs-spread, usage /
         starter proxies, alt-line distance from prior mean, rest / b2b / schedule density,
         teammate-absence / vacated-usage proxies from prior lineup shifts), expanding monthly
         walk-forward: GPU XGBoost, GPU CatBoost, CPU LightGBM (never probes LightGBM CUDA),
         PyTorch residual net (learns correction to market logit; cosine LR + dropout).
         Evaluation by blowout regime x favorite/underdog x YES/NO x PROT/non-PROT on
         walk-forward OOS and the 2026-27 forward holdout; game- & date-clustered t-stats,
         Brier / log-loss deltas vs market ask, EV deltas, hardened promotion gate.
Stage B  10,000,000 CUDA trials: 5 targets (50/100/250/500/1000x) x 5 model floors
         (70/75/80/85/90%) x Batch 03 empirical correlation regimes x Student-t df
         (3, 5, 8, inf) x calibration-mispricing stress (0, -2, -4, -6 pp) x leg-probability
         heterogeneity; ticket sizing, max legs per game, sport-mix diversification,
         drawdown and time-to-hit over 30- and 180-day horizons.
Stage C  batch04_blowout_usage_parlay_opt_report.json / .md
"""
import argparse, json, math, os, sys, time, warnings, traceback, glob
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

T0 = time.time()

def rss():
    try:
        for l in open("/proc/self/status"):
            if l.startswith("VmRSS"): return int(l.split()[1]) // 1024
    except Exception:
        return -1

def log(*a):
    print(f"[{time.time()-T0:8.1f}s] [rss {rss()}MB]", *a, flush=True)

CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
SHADOW = {"NCAAB"}
MARKET_NORM = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"}
PROP_MARKETS = {"pts", "reb", "ast", "tpm", "points", "rebounds", "assists", "threes", "steals", "blocks",
                "steals_blocks", "player_reception_yds", "player_receptions", "player_rush_yds",
                "player_points", "player_shots_on_goal", "goals"}
FEE_K = 0.07

def clip(p, lo=1e-4, hi=1 - 1e-4):
    return np.clip(np.asarray(p, dtype=np.float64), lo, hi)

def logit(p):
    p = clip(p); return np.log(p / (1 - p))

def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.asarray(x, float)))

def brier(y, p):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))

def logloss(y, p):
    p = clip(p); y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def fee_of(ask):
    a = np.asarray(ask, float); return FEE_K * a * (1 - a)

def clustered_t(v, groups):
    """t-stat of mean(v) with cluster-robust SE (cluster sums of residuals)."""
    v = np.asarray(v, float); groups = np.asarray(groups)
    ok = np.isfinite(v)
    v, groups = v[ok], groups[ok]
    n = len(v)
    if n < 3:
        return {"n": int(n), "clusters": 0, "mean": None, "t": None, "p_one": None}
    m = v.mean()
    s = pd.Series(v - m).groupby(pd.Series(groups).astype(str).values).sum().values
    G = len(s)
    if G < 2:
        return {"n": int(n), "clusters": int(G), "mean": round(float(m), 5), "t": None, "p_one": None}
    var = (s ** 2).sum() * (G / (G - 1.0)) / (n ** 2)
    se = math.sqrt(var) if var > 0 else float("nan")
    t = m / se if se and np.isfinite(se) and se > 0 else float("nan")
    from scipy.stats import t as tdist
    p_one = float(tdist.sf(t, G - 1)) if np.isfinite(t) else None
    return {"n": int(n), "clusters": int(G), "mean": round(float(m), 5),
            "se": round(float(se), 5) if np.isfinite(se) else None,
            "t": round(float(t), 3) if np.isfinite(t) else None,
            "p_one": p_one}

def _jd(o):
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.bool_,)): return bool(o)
    if isinstance(o, (pd.Timestamp,)): return str(o)
    if isinstance(o, float) and not np.isfinite(o): return None
    if isinstance(o, np.ndarray): return o.tolist()
    return str(o)

def jdump(obj, path):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, default=_jd)
    os.replace(tmp, path)

def bh_qvalues(p):
    p = np.asarray(p, float); n = len(p)
    q = np.full(n, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0: return q
    idx = np.where(ok)[0]; pp = p[idx]; m = len(pp)
    order = np.argsort(pp)
    ranked = pp[order] * m / (np.arange(m) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m); out[order] = np.minimum(ranked, 1.0)
    q[idx] = out
    return q
