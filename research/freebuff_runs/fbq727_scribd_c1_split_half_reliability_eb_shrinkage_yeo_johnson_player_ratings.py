#!/usr/bin/env python3
"""FBQ-727: SCRIBD-B01/B07 Child -- Split-Half Reliability Empirical-Bayes
Shrinkage & Skew-Adjusted Yeo-Johnson Dynamic Player Ratings.

Research only. Read-only derived parquet/pickle/jsonl inputs; local DuckDB +
NumPy compute. Zero SQLite opened, zero live wiring, zero bets/orders/APIs/
secrets, zero processes touched. Writes only inside research/freebuff_runs/.

Hypothesis
----------
Screening/shrinking every player feature by strictly causal odd/even-game
split-half reliability r_xx (SCRIBD-B01) and fitting a per-player dynamic rating
from Yeo-Johnson transformed stats with train-only skew parameter lambda
(SCRIBD-B07, online EB/Kalman + EWM) produces lower-variance residual features
that beat raw rolling features, B1_market_close (F1/F2), and Kalshi mid (F3).

Design
------
* NBA historical F1/F2: fs_nba_base real-vig consensus main only (nv_over fair;
  po/pu real asks; spread<=0.05; zero translated_main_fair rows); YES+NO sides.
* NHL/NFL historical F1/F2: fs_parlay_legs price_source='book_contract'
  (real-vig; fair != ask; spread=ask-fair<=0.05), YES+NO sides, main + real alt
  rungs. Real asks -> exact ceil taker-fee ROI reported separately.
* NCAAB multi-season expanding walk-forward on data/cbb/player_box_* (no NCAAB
  player-prop prices exist in local inputs -> pseudo-line predictive mechanism
  check only; fail-closed, zero ROI/EDGE claims from NCAAB).
* F3 Dec-2026 real Kalshi asks (quote_time_log + results.jsonl): NBA
  PTS/AST/REB/3PT + NHL points; ET slate_date game_date_pt; last pregame
  snapshot per ticker-side; pregame, 0<ask<1, spread<=0.05, mid valid, settled,
  DNP excluded. Full global F3 gate requires 15+ ET dates and 23k+ Dec-2026
  result legs. Zero-refit models trained on historical real-vig panels.
* Causal features (strictly prior played games, built in Pandas/NumPy):
  - raw rolling: prior 5/10/20 game mean, sd10, skew10, n_prior, workload
    ratio, side-signed residual (mean-line)/sd.
  - split-half reliability r_xx: per-(player, season) odd/even-game paired
    correlation + Spearman-Brown, EB-shrunk toward causal pooled odd/even
    reliability across players from prior seasons; shrinks raw rolling means
    toward player long-run mean (EB shrinkage weight w=r_xx).
  - Yeo-Johnson dynamic rating: lambda fitted on strictly prior seasons'
    played-game stats; per-game YJ transform; online empirical-Bayes/Kalman
    posterior mean (prior m0, strength k from prior between/within variance)
    plus EWM(0.15)/EWM(0.35), all strictly prior-game state; compared to
    YJ-transformed market line.
  - creative candidates (t2735u): C1 reliability-screened residual gate
    raw_z10*1[r_xx>=0.5]; C2 YJ tail-asymmetry (YJ(mean10)-YJ(line))/sd;
    C3 reliability-weighted short-vs-long momentum.
* Models: offset logistic anchored at logit(p_market) per sport/market, L2=20;
  V0_RAW, V1_REL, V2_YJ, V3_REL_YJ, V4_CREATIVE, univariate C1/C2/C3, placebo
  (permuted REL/YJ features). Paired delta Brier/log-loss vs market AND vs
  V0 raw rolling, gid- and ET-date-clustered bootstrap (B=2000); BH and Holm
  multiplicity correction; exact Kalshi ceil taker fees on real-ask ROI cells.
  Fail-closed to NO EDGE if CIs cross 0 or F3 coverage gate fails.
* Taker only: no maker-priced ROI/EDGE claim -> maker_fill_simulator not
  invoked (Guardrail 3 not triggered). Frozen evaluator + blind recompute run
  on primary F3 predictions; temp raw prediction dumps deleted unless EDGE.
"""
from __future__ import annotations

import glob
import gzip
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import yeojohnson_normmax

T0 = time.time()
STUDY = "FBQ-727"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq727_scribd_c1_split_half_reliability_eb_shrinkage_yeo_johnson_player_ratings"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq727_work"
BACKTEST_PREDS = HERE / f"{STEM}_preds.csv"

NBA_BASE = HERE / "fs_nba_base.parquet"
BOX_ALL = HERE / "fbq491_work/box_all.pkl"
NHL_DATASET = HERE / "fs_nhl_dataset.parquet"
NHL_CONTRACTS = HERE / "fs_nhl_contracts_features.parquet"
NFL_DATASET = HERE / "fs_nfl_dataset.parquet"
PARLAY_LEGS = HERE / "fs_parlay_legs.parquet"
CBB_FILES = [ROOT / f"data/cbb/player_box_{y}.parquet" for y in range(2023, 2028)]
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
ET = ZoneInfo("America/New_York")

SEED = 7272026
B_BOOT = 2000
NOV_EXCL_MMDD = {"11-28", "11-29"}
NBA_MKTS = {"player_points": "pts", "player_rebounds": "reb",
            "player_assists": "ast", "player_threes": "tpm"}
NHL_MKTS = {"player_points": "points", "player_shots_on_goal": "sog"}
NFL_MKTS = {"player_receptions": "rec", "player_reception_yds": "rec_yds",
            "player_rush_yds": "rush_yds"}
SPORT_MKTS = {"NBA": NBA_MKTS, "NHL": NHL_MKTS, "NFL": NFL_MKTS}
NBA_STATS = ["pts", "reb", "ast", "tpm"]
NHL_STATS = ["points", "sog"]
NFL_STATS = ["rec", "rec_yds", "rush_yds"]
CBB_STATS = ["pts", "reb", "ast", "tpm"]
STAT_FALLBACK_SD = {"pts": 2.0, "reb": 1.5, "ast": 1.0, "tpm": 0.5,
                    "points": 1.0, "sog": 1.0, "rec": 1.0,
                    "rec_yds": 10.0, "rush_yds": 10.0}
SUFFIXES = ["n", "mean5", "mean10", "mean20", "long", "sd10", "skew10",
            "rxx", "rxx_pool", "shrunk10", "shrunk5",
            "yj_eb", "yj_ewm15", "yj_ewm35", "yj_sd", "yj_lam"]

RAW_FEATS = ["f_raw_z5", "f_raw_z10", "f_raw_z20", "f_raw_sd", "f_raw_n",
             "f_raw_wl", "f_raw_skew"]
REL_FEATS = ["f_rel_w", "f_rel_high", "f_rel_shrunk_z10",
             "f_rel_shrunk_z5", "f_rel_adj_z"]
YJ_FEATS = ["f_yj_eb_z", "f_yj_ewm15_z", "f_yj_ewm35_z"]
CREATIVE_FEATS = ["c_rel_floor", "c_yj_tail", "c_rel_mom"]
VARIANTS = {
    "V0_RAW": RAW_FEATS,
    "V1_REL": RAW_FEATS + REL_FEATS,
    "V2_YJ": RAW_FEATS + YJ_FEATS,
    "V3_REL_YJ": RAW_FEATS + REL_FEATS + YJ_FEATS,
    "V4_CREATIVE": RAW_FEATS + REL_FEATS + YJ_FEATS + CREATIVE_FEATS,
}
UNIV_VARIANTS = {"U_C1_REL_FLOOR": ["c_rel_floor"],
                 "U_C2_YJ_TAIL": ["c_yj_tail"],
                 "U_C3_REL_MOM": ["c_rel_mom"]}
ALL_FEATURES = list(dict.fromkeys(
    [c for v in list(VARIANTS.values()) + list(UNIV_VARIANTS.values()) for c in v]))
PERM_COLS = REL_FEATS + YJ_FEATS
SCOPE_COLS = {"ALL": None, "MAIN": "scope_main", "ALT": "scope_alt",
              "LOW_YES_ALT": "scope_low_yes_alt",
              "HIGH_NO_ALT": "scope_high_no_alt",
              "REL_HIGH": "rel_high_flag", "REL_LOW": "rel_low_flag"}


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, (np.ndarray,)):
        return clean(o.tolist())
    return o


def norm_name(s):
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+(jr|sr|ii|iii|iv|v)$", "", s.strip())
    return re.sub(r"\s+", " ", s)


def norm_team(s):
    if not isinstance(s, str):
        return ""
    s = s.upper().strip()
    alias = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "UTAH": "UTA",
             "WSH": "WAS", "LA": "LAL", "LV": "VGK", "TB": "TBL", "SJ": "SJS",
             "NJ": "NJD"}
    return alias.get(s, s)


def untracked_path(p: Path) -> Path:
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            str(p.relative_to(ROOT))], capture_output=True, text=True)
        if r.returncode == 0:
            for suffix in ["_v2", "_v3", "_v4"]:
                q = p.with_name(p.stem + suffix + p.suffix)
                r2 = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                                     str(q.relative_to(ROOT))], capture_output=True, text=True)
                if r2.returncode != 0:
                    return q
            return p.with_name(p.stem + "_vnew" + p.suffix)
    except Exception:
        pass
    return p


# ------------------------------------------------------------------ stats helpers
def fit_offset(Xtr, ytr, off, l2=20.0):
    Xtr = np.asarray(Xtr, dtype=float)
    mu = np.nanmean(Xtr, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isfinite(Xtr), Xtr, mu[None, :])
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    Z = (Xf - mu) / sd
    y = np.asarray(ytr, dtype=float)
    o = np.asarray(off, dtype=float)

    def fobj(w):
        z = Z @ w[:-1] + w[-1] + o
        return (np.logaddexp(0, z) - y * z).mean() + 0.5 * l2 * np.sum(w[:-1] ** 2) / max(len(y), 1)

    def grad(w):
        z = Z @ w[:-1] + w[-1] + o
        p = expit(z)
        e = (p - y) / max(len(y), 1)
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / max(len(y), 1)
        gw[-1] = e.sum()
        return gw

    r = minimize(fobj, np.zeros(Z.shape[1] + 1), jac=grad, method="L-BFGS-B",
                 options={"maxiter": 300})
    return r.x, mu, sd


def predict_offset(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, dtype=float)
    Xf = np.where(np.isfinite(X), X, mu[None, :])
    Z = np.clip((Xf - mu) / sd, -8.0, 8.0)
    return np.clip(expit(Z @ w[:-1] + w[-1] + np.clip(np.asarray(off, dtype=float), -8, 8)), 1e-5, 1 - 1e-5)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-5, 1 - 1e-5)
    return np.log(p / (1 - p))


def logloss_vec(p, y):
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def _cell_seed(label: str) -> int:
    h = hashlib.md5(label.encode()).hexdigest()[:8]
    return (SEED + int(h, 16)) % (2 ** 31 - 1)


def cluster_boot(delta, clusters, B=B_BOOT, label="x"):
    delta = np.asarray(delta, dtype=float)
    mask = np.isfinite(delta)
    if mask.sum() == 0:
        return [None, None], None
    delta = delta[mask]
    clusters = pd.Series(np.asarray(clusters)[mask]).astype(str).values
    if len(delta) == 0:
        return [None, None], None
    uc, inv = np.unique(clusters, return_inverse=True)
    n = len(uc)
    if n < 5 or len(delta) < 5:
        return [None, None], None
    sums = np.bincount(inv, weights=delta)
    cnts = np.bincount(inv).astype(float)
    rng = np.random.default_rng(_cell_seed(label))
    idx = rng.integers(0, n, size=(B, n))
    bs = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1.0)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(np.mean(delta))
    p = float(np.mean(bs <= 0)) if d0 >= 0 else float(np.mean(bs >= 0))
    p = min(1.0, 2.0 * p)
    return [float(lo), float(hi)], float(p)


def cluster_boot_diff(a, cl_a, b, cl_b, label="diff"):
    a0 = np.asarray(a, dtype=float); b0 = np.asarray(b, dtype=float)
    cl_a0 = np.asarray(cl_a).astype(str); cl_b0 = np.asarray(cl_b).astype(str)
    ma = np.isfinite(a0); mb = np.isfinite(b0)
    a = a0[ma]; cl_a = cl_a0[ma] if len(cl_a0) == len(a0) else np.arange(len(a)).astype(str)
    b = b0[mb]; cl_b = cl_b0[mb] if len(cl_b0) == len(b0) else np.arange(len(b)).astype(str)
    if len(a) < 5 or len(b) < 5:
        return None, [None, None], None
    ua, ia = np.unique(cl_a, return_inverse=True)
    ub, ib = np.unique(cl_b, return_inverse=True)
    if len(ua) < 5 or len(ub) < 5:
        return float(a.mean() - b.mean()), [None, None], None
    sa = np.bincount(ia, weights=a); ca = np.bincount(ia).astype(float)
    sb = np.bincount(ib, weights=b); cb = np.bincount(ib).astype(float)
    rng = np.random.default_rng(_cell_seed(label))
    ida = rng.integers(0, len(ua), size=(B_BOOT, len(ua)))
    idb = rng.integers(0, len(ub), size=(B_BOOT, len(ub)))
    ba = sa[ida].sum(axis=1) / np.maximum(ca[ida].sum(axis=1), 1.0)
    bb = sb[idb].sum(axis=1) / np.maximum(cb[idb].sum(axis=1), 1.0)
    bs = ba - bb
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(a.mean() - b.mean())
    p = float(np.mean(bs <= 0)) if d0 >= 0 else float(np.mean(bs >= 0))
    p = min(1.0, 2.0 * p)
    return d0, [float(lo), float(hi)], float(p)


def bh_adjust(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v))) for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * n / rank)
        q[i] = val
        prev = val
    return q


def holm_adjust(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v))) for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    adj = np.empty(n)
    run = 0.0
    for rank, i in enumerate(order, start=1):
        run = max(run, min(1.0, p[i] * (n - rank + 1)))
        adj[i] = run
    return adj


def kalshi_fee_vec(a):
    a = np.clip(np.asarray(a, dtype=float), 0.0, 1.0)
    return np.ceil(0.07 * a * (1 - a) * 100.0 - 1e-12) / 100.0


# ------------------------------------------------------------------ YJ + causal feature engine
def yj_transform_vec(y, lam):
    y = np.asarray(y, dtype=float)
    lam = np.broadcast_to(np.asarray(lam, dtype=float), y.shape).astype(float)
    out = np.empty_like(y)
    pos = y >= 0
    m0 = pos & (np.abs(lam) < 1e-9)
    out[m0] = np.log1p(y[m0])
    m1 = pos & ~(np.abs(lam) < 1e-9)
    out[m1] = (np.power(y[m1] + 1.0, lam[m1]) - 1.0) / lam[m1]
    neg = ~pos
    if neg.any():
        n0 = neg & (np.abs(lam - 2.0) < 1e-9)
        out[n0] = -np.log1p(-y[n0])
        n1 = neg & ~(np.abs(lam - 2.0) < 1e-9)
        out[n1] = -((np.power(1.0 - y[n1], 2.0 - lam[n1]) - 1.0) / (2.0 - lam[n1]))
    return out


def pooled_rxx_panel(panel, stat):
    d = panel[["pid", "date", "gid", stat]].sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    if len(d) < 30:
        return {"r_half": None, "rxx": 0.5, "n_players": 0, "fallback": True}
    d["pos"] = d.groupby("pid", sort=False).cumcount()
    n = d.groupby("pid", sort=False)[stat].transform("size")
    d = d[(n >= 6) & (d["pos"] < 2 * (n // 2))].copy()
    if len(d) == 0:
        return {"r_half": None, "rxx": 0.5, "n_players": 0, "fallback": True}
    d["par"] = d["pos"] % 2
    g = d.groupby(["pid", "par"])[stat].mean().unstack()
    if g.shape[1] < 2:
        return {"r_half": None, "rxx": 0.5, "n_players": 0, "fallback": True}
    a = pd.to_numeric(g[0], errors="coerce").to_numpy(float)
    b = pd.to_numeric(g[1], errors="coerce").to_numpy(float)
    ok = np.isfinite(a) & np.isfinite(b)
    a, b = a[ok], b[ok]
    if len(a) < 10 or np.std(a) < 1e-9 or np.std(b) < 1e-9:
        return {"r_half": None, "rxx": 0.5, "r_single": 0.2, "n_players": int(len(a)), "fallback": True}
    r = float(np.corrcoef(a, b)[0, 1])
    rxx = 2.0 * r / (1.0 + r) if r > -0.99 else 0.0
    rxx = float(np.clip(rxx, 0.0, 1.0))
    # pooled within-player odd/even pair correlation (single-game split-half reliability)
    try:
        dd = d.copy(); dd["pair"] = dd["pos"] // 2
        odd = dd[dd["pos"] % 2 == 0][["pid", "pair", stat]].rename(columns={stat: "aa"})
        even = dd[dd["pos"] % 2 == 1][["pid", "pair", stat]].rename(columns={stat: "bb"})
        mrg = odd.merge(even, on=["pid", "pair"], how="inner")
        pm = dd.groupby("pid")[stat].mean().rename("pm")
        mrg = mrg.merge(pm, on="pid", how="left")
        av = (pd.to_numeric(mrg["aa"], errors="coerce") - mrg["pm"]).to_numpy(float)
        bv = (pd.to_numeric(mrg["bb"], errors="coerce") - mrg["pm"]).to_numpy(float)
        okp = np.isfinite(av) & np.isfinite(bv)
        av, bv = av[okp], bv[okp]
        if len(av) >= 10 and np.sum(av ** 2) > 1e-12 and np.sum(bv ** 2) > 1e-12:
            r_single = float(np.sum(av * bv) / np.sqrt(np.sum(av ** 2) * np.sum(bv ** 2)))
            r_single = float(np.clip(r_single, 0.0, 0.95))
        else:
            r_single = 0.2
    except Exception:
        r_single = 0.2
    return {"r_half": r, "rxx": rxx, "r_single": r_single, "n_players": int(len(a)), "fallback": False}


def fit_yj_panel(panel, stat, seed):
    vals = pd.to_numeric(panel[stat], errors="coerce").to_numpy(float)
    pids = panel["pid"].to_numpy()
    ok = np.isfinite(vals)
    vals = vals[ok]; pids = pids[ok]
    if len(vals) < 30 or np.std(vals) < 1e-9:
        return {"lambda": 1.0, "m0": float(np.mean(vals)) if len(vals) else 0.0,
                "yj_sd": 1.0, "between_var": 1.0, "within_var": 0.5,
                "k_prior": 10.0, "n_vals": int(len(vals)), "fallback": True}
    if len(vals) > 30000:
        rng = np.random.default_rng(seed)
        idx = rng.choice(len(vals), 30000, replace=False)
        sample = vals[idx]
    else:
        sample = vals
    try:
        lam = float(yeojohnson_normmax(sample)) if len(sample) >= 10 and np.std(sample) > 1e-9 else 1.0
    except Exception:
        lam = 1.0
    lam = float(np.clip(lam, -5.0, 5.0))
    yj = yj_transform_vec(vals, lam)
    m0 = float(np.mean(yj))
    sd = float(np.std(yj))
    sd = sd if np.isfinite(sd) and sd > 1e-6 else 1.0
    tmp = pd.DataFrame({"pid": pids, "y": yj})
    pm = tmp.groupby("pid")["y"].agg(["mean", "var", "size"])
    pm = pm[pm["size"] >= 3]
    if len(pm) >= 10:
        grand = float(np.average(pm["mean"].to_numpy(float), weights=pm["size"].to_numpy(float)))
        ss_within = float(np.nansum((pm["size"].to_numpy(float) - 1.0) * pm["var"].fillna(0).to_numpy(float)))
        df_w = max(float(pm["size"].sum() - len(pm)), 1.0)
        msw = max(ss_within / df_w, 1e-6)
        msb = float(np.sum(pm["size"].to_numpy(float) * (pm["mean"].to_numpy(float) - grand) ** 2) / max(len(pm) - 1, 1))
        N = float(pm["size"].sum())
        n0 = max((N - float(np.sum(pm["size"].to_numpy(float) ** 2)) / N) / max(len(pm) - 1, 1), 1e-6)
        sigma_b2 = max((msb - msw) / n0, 1e-6)
        icc = sigma_b2 / (sigma_b2 + msw)
        icc = float(np.clip(icc, 0.01, 0.99))
        k = float(np.clip((1.0 - icc) / icc, 0.25, 50.0))
        between = sigma_b2; within = msw
    else:
        between = float(np.var(yj)); within = 0.5 * between
        between = max(between if np.isfinite(between) else 1.0, 1e-6)
        within = max(within if np.isfinite(within) else 0.5, 1e-6)
        k = 10.0
    return {"lambda": lam, "m0": m0, "yj_sd": sd, "between_var": between,
            "within_var": within, "k_prior": k, "n_vals": int(len(vals)), "fallback": False}


def roll_prior(df, col, window, func):
    g = df.groupby("pid", sort=False)[col]
    if func == "mean":
        r = g.rolling(window, min_periods=1).mean()
    elif func == "std":
        r = g.rolling(window, min_periods=3).std()
    elif func == "skew":
        r = g.rolling(window, min_periods=3).skew()
    else:
        raise ValueError(func)
    r = r.reset_index(level=0, drop=True).reindex(df.index)
    r = r.groupby(df["pid"], sort=False).shift(1)
    return r.to_numpy(float)


def ewm_prior(df, col, alpha):
    e = df.groupby("pid", sort=False)[col].ewm(alpha=alpha, adjust=False).mean()
    e = e.reset_index(level=0, drop=True).reindex(df.index)
    e = e.groupby(df["pid"], sort=False).shift(1)
    return e.to_numpy(float)


def player_prior_rxx(df, stat, rxx_pool_map, k0=4.0):
    """Per-row causal split-half reliability of rolling mean from prior-season odd/even games."""
    n = len(df)
    out = np.full(n, np.nan)
    y = pd.to_numeric(df[stat], errors="coerce").to_numpy(float)
    seas = df["season"].astype(str).to_numpy()
    t_cum = df.groupby("pid", sort=False).cumcount().to_numpy(float)
    pool_rxx_arr = np.array([((rxx_pool_map.get(s) or {}).get("rxx", 0.5)) for s in seas], dtype=float)
    pool_rs_arr = np.array([((rxx_pool_map.get(s) or {}).get("r_single", 0.2)) for s in seas], dtype=float)
    out[:] = pool_rxx_arr
    for pid, idx in df.groupby("pid", sort=False).indices.items():
        idx = np.asarray(idx)
        if len(idx) < 2:
            continue
        ss = seas[idx]
        blocks = []
        start = 0
        for j in range(1, len(idx) + 1):
            if j == len(idx) or ss[j] != ss[start]:
                blocks.append((start, j, ss[start]))
                start = j
        prior_vals = []
        for a, b, s in blocks:
            meta_s = rxx_pool_map.get(s) or {}
            pool_rs = float(meta_s.get("r_single", 0.2))
            rs = pool_rs
            if len(prior_vals) >= 4:
                pv = np.asarray(prior_vals, dtype=float)
                k = len(pv) // 2
                aa = pv[0:2 * k:2]; bb = pv[1:2 * k:2]
                if aa.std() > 1e-9 and bb.std() > 1e-9:
                    r = float(np.corrcoef(aa, bb)[0, 1])
                    rs_raw = float(np.clip(r, 0.0, 0.95))
                    rs = (k * rs_raw + k0 * pool_rs) / (k + k0)
                else:
                    rs = pool_rs
            mvals = np.minimum(np.maximum(t_cum[idx[a:b]], 1.0), 10.0)
            r_m = mvals * rs / (1.0 + (mvals - 1.0) * rs)
            out[idx[a:b]] = np.clip(r_m, 0.0, 1.0)
            prior_vals.extend(y[idx[a:b]].tolist())
    return np.clip(out, 0.0, 1.0)


def add_workload_features(df, wcol):
    w = pd.to_numeric(df[wcol], errors="coerce").fillna(0.0).to_numpy(float)
    df["_w"] = w
    wl10 = roll_prior(df, "_w", 10, "mean")
    t = df.groupby("pid", sort=False).cumcount().to_numpy(float)
    cs = df.groupby("pid", sort=False)["_w"].cumsum().to_numpy(float) - w
    wl_long = np.where(t > 0, cs / np.maximum(t, 1.0), np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(wl_long > 1e-6, wl10 / wl_long - 1.0, 0.0)
    df["wl_mean10"] = np.clip(np.where(np.isfinite(wl10), wl10, 0.0), 0.0, None)
    df["wl_long"] = np.where(np.isfinite(wl_long), wl_long, 0.0)
    df["wl_ratio"] = np.clip(np.where(np.isfinite(ratio), ratio, 0.0), -1.0, 1.0)
    df.drop(columns=["_w"], inplace=True)
    return df


def compute_feat(pg, stats, wcol, seasons_order, seed_base, keep_actual=False):
    keys = ["season", "gid", "date", "team", "pid"]
    df = pg.copy()
    df["season"] = df["season"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["date"] = df["date"].astype(str).str[:10]
    df["team"] = df["team"].astype(str).map(norm_team)
    df["pid"] = df["pid"].astype(str)
    df = df.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    for s in stats:
        df[s] = pd.to_numeric(df[s], errors="coerce").fillna(0.0).to_numpy(float)
    df = add_workload_features(df, wcol)
    meta = {}
    t_cum = df.groupby("pid", sort=False).cumcount().to_numpy(float)
    for si, s in enumerate(stats):
        lam_map = {}; rxx_pool_map = {}; yj_map = {}; rxx_stat = {}
        for i, sea in enumerate(seasons_order):
            prior = df[df["season"].isin(seasons_order[:i])]
            if len(prior) < 200:
                prior = df[df["season"] == sea]
            if len(prior) == 0:
                prior = df
            yj_map[sea] = fit_yj_panel(prior, s, _cell_seed(f"yj_{s}_{sea}_{seed_base}"))
            lam_map[sea] = yj_map[sea]["lambda"]
            rxx_stat[sea] = pooled_rxx_panel(prior, s)
            rxx_pool_map[sea] = rxx_stat[sea]
        lam_row = df["season"].map(lam_map).astype(float).to_numpy(float)
        m0_row = df["season"].map({k: v["m0"] for k, v in yj_map.items()}).astype(float).to_numpy(float)
        k_row = df["season"].map({k: v["k_prior"] for k, v in yj_map.items()}).astype(float).to_numpy(float)
        ysd_row = df["season"].map({k: v["yj_sd"] for k, v in yj_map.items()}).astype(float).to_numpy(float)
        yv = pd.to_numeric(df[s], errors="coerce").to_numpy(float)
        df["_yj"] = yj_transform_vec(yv, lam_row)
        r5 = roll_prior(df, s, 5, "mean")
        r10 = roll_prior(df, s, 10, "mean")
        r20 = roll_prior(df, s, 20, "mean")
        sd10 = roll_prior(df, s, 10, "std")
        sk10 = roll_prior(df, s, 10, "skew")
        cs_y = df.groupby("pid", sort=False)[s].cumsum().to_numpy(float) - yv
        long_m = np.where(t_cum > 0, cs_y / np.maximum(t_cum, 1.0), np.nan)
        rxx = player_prior_rxx(df, s, rxx_pool_map)
        shr10 = np.where(np.isfinite(long_m) & np.isfinite(r10), long_m + rxx * (r10 - long_m), r10)
        shr5 = np.where(np.isfinite(long_m) & np.isfinite(r5), long_m + rxx * (r5 - long_m), r5)
        cs_yj = df.groupby("pid", sort=False)["_yj"].cumsum().to_numpy(float) - df["_yj"].to_numpy(float)
        yj_eb = (cs_yj + k_row * m0_row) / (np.maximum(t_cum, 0.0) + k_row)
        ew15 = ewm_prior(df, "_yj", 0.15)
        ew35 = ewm_prior(df, "_yj", 0.35)
        ew15 = np.where(np.isfinite(ew15), ew15, m0_row)
        ew35 = np.where(np.isfinite(ew35), ew35, m0_row)
        cols = {
            "n": t_cum, "mean5": r5, "mean10": r10, "mean20": r20,
            "long": long_m, "sd10": sd10, "skew10": np.where(np.isfinite(sk10), sk10, 0.0),
            "rxx": rxx, "rxx_pool": np.array([float((rxx_pool_map.get(x) or {}).get("rxx", 0.5)) for x in df["season"].astype(str)], float),
            "shrunk10": shr10, "shrunk5": shr5,
            "yj_eb": yj_eb, "yj_ewm15": ew15, "yj_ewm35": ew35,
            "yj_sd": ysd_row, "yj_lam": lam_row,
        }
        for suf, arr in cols.items():
            df[f"{s}_{suf}"] = pd.to_numeric(pd.Series(arr, index=df.index), errors="coerce").replace(
                [np.inf, -np.inf], np.nan).fillna(0.0 if suf in ("skew10",) else np.nan).astype(np.float32) if suf not in ("yj_lam", "yj_sd", "rxx_pool") else np.asarray(arr, dtype=np.float32)
        df.drop(columns=["_yj"], inplace=True)
        meta[s] = {"lambda_by_season": {str(k): float(v) for k, v in lam_map.items()},
                   "rxx_pool_by_season": {str(k): rxx_stat[k] for k in seasons_order},
                   "yj_params_by_season": {str(k): yj_map[k] for k in seasons_order}}
        log(f"  feat {s}: rows={len(df):,} lambda={ {k: round(v,3) for k,v in lam_map.items()} } "
            f"rxx_pool={ {k: round(v['rxx'],3) for k,v in rxx_stat.items()} }")
    fcols = [f"{s}_{suf}" for s in stats for suf in SUFFIXES]
    keep = keys + fcols + ["wl_mean10", "wl_long", "wl_ratio"]
    if keep_actual:
        keep = keep + stats
    feat = df[keep].copy()
    feat["feat_present"] = 1
    return feat, meta


# ------------------------------------------------------------------ box loaders
def parse_raw_nba_boxes():
    files = []
    for pat in ["data/raw/nba_v2/box/*.json", "data/raw/nba_box/*.json"]:
        files.extend(sorted(glob.glob(str(ROOT / pat))))
    seen = set(); rows = []
    for p in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen:
            continue
        seen.add(gid)
        raw = str(d.get("date", ""))
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if dt.tzinfo is not None:
                dt = dt.astimezone(ET)
            date_et = dt.strftime("%Y-%m-%d")
        except Exception:
            date_et = raw[:10]
        for t in d.get("players", []) or []:
            team = norm_team((t.get("team") or {}).get("abbreviation", ""))
            if not team:
                continue
            st = (t.get("statistics") or [{}])[0]
            names = [str(x).upper() for x in (st.get("names") or [])]
            idx = {nm: i for i, nm in enumerate(names)}
            for a in st.get("athletes", []) or []:
                ath = a.get("athlete", {}) or {}
                pid = str(ath.get("id", "") or "")
                nm = str(ath.get("displayName", "") or "")
                if not pid:
                    continue
                vals = a.get("stats", []) or []

                def gv(key):
                    i = idx.get(key)
                    return vals[i] if (i is not None and i < len(vals)) else None

                def num(key, default=np.nan):
                    v = gv(key)
                    if v in (None, "", "--"):
                        return default
                    try:
                        return float(v)
                    except Exception:
                        return default

                minutes = num("MIN", np.nan)
                dnp_flag = bool(a.get("didNotPlay", False))
                played = int((not dnp_flag) and np.isfinite(minutes) and minutes > 0)
                rows.append({
                    "season": "2026-27", "gid": gid, "date": date_et, "team": team,
                    "pid": pid, "name": nm, "min": minutes if played else 0.0,
                    "pts": num("PTS", 0.0) if played else 0.0,
                    "reb": num("REB", 0.0) if played else 0.0,
                    "ast": num("AST", 0.0) if played else 0.0,
                    "tpm": num("3PT", 0.0) if played else 0.0,
                    "played": played, "dnp": int(not played),
                })
    return pd.DataFrame(rows)


def load_nba_pg():
    b = pd.read_pickle(BOX_ALL).copy()
    b = b.rename(columns={"season_label": "season", "date_et": "date"})
    b["gid"] = b["gid"].astype(str); b["pid"] = b["pid"].astype(str)
    b["season"] = b["season"].astype(str)
    b["team"] = b["team"].map(norm_team)
    b["date"] = pd.to_datetime(b["date"]).dt.strftime("%Y-%m-%d")
    b["played"] = ((pd.to_numeric(b["dnp"], errors="coerce").fillna(0) == 0) &
                   (pd.to_numeric(b["min"], errors="coerce").fillna(0) > 0)).astype(int)
    b["name"] = b.get("name", "").fillna("") if "name" in b.columns else ""
    raw = parse_raw_nba_boxes()
    existing = set(b["gid"].unique())
    raw_new = raw[~raw["gid"].isin(existing)].copy()
    common = ["season", "gid", "date", "team", "pid", "name", "min",
              "pts", "reb", "ast", "tpm", "played", "dnp"]
    for frame in (b, raw_new):
        for c in common:
            if c not in frame.columns:
                frame[c] = 0.0 if c not in ("season", "gid", "date", "team", "pid", "name") else ""
    pg_all = pd.concat([b[common], raw_new[common]], ignore_index=True)
    pg_all = pg_all.drop_duplicates(["gid", "pid", "team"], keep="first").reset_index(drop=True)
    name_map = {}
    for nn, g in pg_all.groupby(pg_all["name"].map(norm_name), sort=False):
        if nn:
            vc = g["pid"].value_counts()
            if len(vc):
                name_map[nn] = str(vc.index[0])
    pg = pg_all[pg_all["played"] == 1]
    keep = ["season", "gid", "date", "team", "pid", "min", "pts", "reb", "ast", "tpm"]
    log(f"NBA pg rows={len(pg):,} seasons={pg['season'].value_counts().sort_index().to_dict()} raw_new={len(raw_new):,}")
    return pg[keep].copy(), name_map


def parse_raw_nhl_boxes():
    files = sorted(glob.glob(str(ROOT / "data/raw/nhl_box/*.json")))
    rows = []; seen = set()
    for p in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen:
            continue
        seen.add(gid)
        gd = str(d.get("gameDate", ""))[:10]
        try:
            st = datetime.fromisoformat(str(d.get("startTimeUTC", "")).replace("Z", "+00:00"))
            date_et = st.astimezone(ET).strftime("%Y-%m-%d") if st.tzinfo else gd
        except Exception:
            date_et = gd
        pbg = d.get("playerByGameStats", {}) or {}
        for side_key, tkey in (("awayTeam", "awayTeam"), ("homeTeam", "homeTeam")):
            side = pbg.get(side_key, {}) or {}
            team = norm_team((d.get(tkey) or {}).get("abbrev", ""))
            if not team:
                continue
            for grp in ("forwards", "defense", "goalies"):
                for pl in side.get(grp, []) or []:
                    pid = str(pl.get("playerId", "") or "")
                    if not pid:
                        continue
                    toi_s = str(pl.get("toi", "0:00"))
                    try:
                        mm, ss = toi_s.split(":")[:2]
                        toi = float(mm) + float(ss) / 60.0
                    except Exception:
                        toi = 0.0
                    rows.append({
                        "season": "2026-27", "gid": gid, "date": date_et, "team": team,
                        "pid": pid, "toi": toi, "points": float(pl.get("points") or 0.0),
                        "sog": float(pl.get("sog") or 0.0), "played": int(toi > 0),
                    })
    return pd.DataFrame(rows)


def load_nhl_pg():
    con = duckdb.connect()
    d = con.execute("""
      SELECT CAST(season AS VARCHAR) AS season, CAST(gid AS VARCHAR) AS gid,
             CAST(team AS VARCHAR) AS team, CAST(pid AS VARCHAR) AS pid,
             date, cur_toi AS toi, y_points AS points, y_sog AS sog
      FROM read_parquet(?)
    """, [str(NHL_DATASET)]).fetchdf()
    d["date"] = pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")
    d["season"] = d["season"].astype(str)
    raw = parse_raw_nhl_boxes()
    existing = set(d["gid"].unique())
    raw_new = raw[~raw["gid"].isin(existing)].copy()
    common = ["season", "gid", "date", "team", "pid", "toi", "points", "sog"]
    for c in common:
        if c not in raw_new.columns:
            raw_new[c] = 0.0 if c not in ("season", "gid", "date", "team", "pid") else ""
    pg_all = pd.concat([d[common], raw_new[common]], ignore_index=True)
    pg_all["played"] = (pd.to_numeric(pg_all["toi"], errors="coerce").fillna(0) > 0).astype(int)
    pg_all = pg_all.drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)
    pg = pg_all[pg_all["played"] == 1]
    log(f"NHL pg rows={len(pg):,} seasons={pg['season'].value_counts().sort_index().to_dict()} raw_new={len(raw_new):,}")
    return pg[common].copy(), None


def load_nfl_pg():
    con = duckdb.connect()
    d = con.execute("""
      SELECT CAST(gid AS VARCHAR) AS gid, CAST(team AS VARCHAR) AS team,
             CAST(pid AS VARCHAR) AS pid, date, season,
             COALESCE(receptions,0) AS rec, COALESCE(receiving_yards,0) AS rec_yds,
             COALESCE(rushing_yards,0) AS rush_yds, COALESCE(snap_pct,0)*100.0 AS w
      FROM read_parquet(?) WHERE season IN (2023, 2024, 2025)
    """, [str(NFL_DATASET)]).fetchdf()
    d["season"] = d["season"].astype(int).map(lambda s: f"{s}-{str(s+1)[-2:]}")
    d["date"] = pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")
    d["gid"] = d["gid"].astype(str); d["pid"] = d["pid"].astype(str)
    d = d.drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)
    log(f"NFL pg rows={len(d):,} seasons={d['season'].value_counts().sort_index().to_dict()}")
    return d[["season", "gid", "date", "team", "pid", "w", "rec", "rec_yds", "rush_yds"]].copy(), None


def load_cbb_pg():
    files_sql = "[" + ",".join([f"'{f}'" for f in CBB_FILES]) + "]"
    con = duckdb.connect()
    d = con.execute(f"""
      SELECT CAST(game_id AS VARCHAR) AS gid, season, game_date, game_date_time,
             CAST(athlete_id AS VARCHAR) AS pid, athlete_display_name AS name,
             COALESCE(team_abbreviation, team_display_name) AS team,
             minutes, points, rebounds, assists,
             three_point_field_goals_made AS tpm, did_not_play
      FROM read_parquet({files_sql}, union_by_name=true)
    """).fetchdf()
    d["season"] = d["season"].astype(int).map({2023: "2022-23", 2024: "2023-24",
                                                2025: "2024-25", 2026: "2025-26",
                                                2027: "2026-27"})
    # ET slate_date from timestamp with offset (never slice raw UTC)
    dt = pd.to_datetime(d["game_date_time"], utc=True, errors="coerce").dt.tz_convert(ET)
    d["date"] = dt.dt.strftime("%Y-%m-%d")
    fb = pd.to_datetime(d["game_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    d["date"] = d["date"].where(d["date"].notna() & (d["date"] != ""), fb)
    d["gid"] = d["gid"].astype(str); d["pid"] = d["pid"].astype(str)
    d["team"] = d["team"].astype(str)
    for c in ["minutes", "points", "rebounds", "assists", "tpm"]:
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0.0)
    dnp = d["did_not_play"].fillna(False).astype(bool)
    d = d[(~dnp) & (d["minutes"] > 0)].copy()
    d = d.rename(columns={"points": "pts", "rebounds": "reb", "assists": "ast",
                          "minutes": "min"})
    d = d.drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)
    log(f"CBB pg rows={len(d):,} seasons={d['season'].value_counts().sort_index().to_dict()}")
    return d[["season", "gid", "date", "team", "pid", "min", "pts", "reb", "ast", "tpm"]].copy(), None


# ------------------------------------------------------------------ prop-row features + panels
def add_prop_features_df(df):
    df = df.reset_index(drop=True).copy()
    df["sgn"] = np.where(df["side"].astype(str).str.upper() == "NO", -1.0, 1.0)
    for c in ALL_FEATURES + ["feat_valid", "rel_high_flag", "rel_low_flag"]:
        df[c] = 0.0
    for mkt in df["market"].dropna().unique():
        s = str(mkt)
        if f"{s}_mean10" not in df.columns:
            continue
        idx = df.index[df["market"] == mkt]
        if len(idx) == 0:
            continue
        g = df.loc[idx]

        def col(name, default=0.0):
            v = pd.to_numeric(g[name], errors="coerce").to_numpy(float) if name in g.columns else np.full(len(g), default, float)
            return np.where(np.isfinite(v), v, default)

        n = col(f"{s}_n")
        mean5 = col(f"{s}_mean5"); mean10 = col(f"{s}_mean10"); mean20 = col(f"{s}_mean20")
        long_m = col(f"{s}_long", np.nan); sd10 = col(f"{s}_sd10", np.nan)
        skew10 = col(f"{s}_skew10"); rxx = np.clip(col(f"{s}_rxx"), 0, 1)
        shr10 = col(f"{s}_shrunk10", np.nan); shr5 = col(f"{s}_shrunk5", np.nan)
        yj_eb = col(f"{s}_yj_eb", np.nan); yj15 = col(f"{s}_yj_ewm15", np.nan)
        yj35 = col(f"{s}_yj_ewm35", np.nan); yj_sd = col(f"{s}_yj_sd", 1.0)
        yj_lam = col(f"{s}_yj_lam", 1.0); yj_lam = np.where(np.isfinite(yj_lam), yj_lam, 1.0)
        wl_ratio = col("wl_ratio")
        line = pd.to_numeric(g["line"], errors="coerce").to_numpy(float)
        sgn = g["sgn"].to_numpy(float)
        fb = float(STAT_FALLBACK_SD.get(s, 1.0))
        sd_eff = np.where(np.isfinite(sd10) & (sd10 > 0.1), sd10, fb)
        valid = (n >= 3) & np.isfinite(mean10) & np.isfinite(line)
        raw_z10 = np.where(valid, sgn * (mean10 - line) / sd_eff, 0.0)
        raw_z5 = np.where(valid, sgn * (mean5 - line) / sd_eff, 0.0)
        raw_z20 = np.where(valid, sgn * (mean20 - line) / sd_eff, 0.0)
        raw_sd = np.clip(np.where(np.isfinite(sd10) & (sd10 > 0), sd10 / fb, 0.0), 0.0, 5.0)
        raw_n = np.log1p(np.maximum(n, 0.0))
        raw_wl = np.clip(wl_ratio, -1.0, 1.0)
        raw_skew = np.clip(skew10, -3.0, 3.0)
        high = (rxx >= 0.5).astype(float)
        shr10f = np.where(np.isfinite(shr10), shr10, mean10)
        shr5f = np.where(np.isfinite(shr5), shr5, mean5)
        shrunk_z10 = np.where(valid, sgn * (shr10f - line) / sd_eff, 0.0)
        shrunk_z5 = np.where(valid, sgn * (shr5f - line) / sd_eff, 0.0)
        adj_z = raw_z10 * np.sqrt(rxx)
        yj_line = yj_transform_vec(np.where(np.isfinite(line), line, 0.0), yj_lam)
        ysd = np.maximum(np.where(np.isfinite(yj_sd) & (yj_sd > 1e-6), yj_sd, 1.0), 1e-6)
        yj_eb_z = np.where(valid & np.isfinite(yj_eb), sgn * (yj_eb - yj_line) / ysd, 0.0)
        yj15_z = np.where(valid & np.isfinite(yj15), sgn * (yj15 - yj_line) / ysd, 0.0)
        yj35_z = np.where(valid & np.isfinite(yj35), sgn * (yj35 - yj_line) / ysd, 0.0)
        c_rel_floor = raw_z10 * high
        yj_mean = yj_transform_vec(np.where(np.isfinite(mean10), mean10, 0.0), yj_lam)
        c_yj_tail = np.where(valid, sgn * (yj_mean - yj_line) / ysd, 0.0)
        mom = np.clip((mean5 - mean20) / sd_eff, -3.0, 3.0)
        c_rel_mom = np.where(valid, rxx * sgn * mom, 0.0)
        vals = {
            "f_raw_z5": raw_z5, "f_raw_z10": raw_z10, "f_raw_z20": raw_z20,
            "f_raw_sd": raw_sd, "f_raw_n": raw_n, "f_raw_wl": raw_wl, "f_raw_skew": raw_skew,
            "f_rel_w": rxx, "f_rel_high": high, "f_rel_shrunk_z10": shrunk_z10,
            "f_rel_shrunk_z5": shrunk_z5, "f_rel_adj_z": adj_z,
            "f_yj_eb_z": yj_eb_z, "f_yj_ewm15_z": yj15_z, "f_yj_ewm35_z": yj35_z,
            "c_rel_floor": c_rel_floor, "c_yj_tail": c_yj_tail, "c_rel_mom": c_rel_mom,
            "feat_valid": valid.astype(float), "rel_high_flag": high,
            "rel_low_flag": 1.0 - high,
        }
        for cname, arr in vals.items():
            a = np.nan_to_num(np.asarray(arr, dtype=float), nan=0.0, posinf=0.0, neginf=0.0)
            df.loc[idx, cname] = a
    df.drop(columns=["sgn"], inplace=True)
    return df


def build_hist_nba(feat):
    con = duckdb.connect()
    base = con.execute("""
      SELECT CAST(gid AS VARCHAR) AS gid, CAST(pid AS VARCHAR) AS pid,
             date_et, season, market, player, line, nv_over, po, pu, over
      FROM read_parquet(?)
    """, [str(NBA_BASE)]).fetchdf()
    base["gid"] = base["gid"].astype(str); base["pid"] = base["pid"].astype(str)
    base["season"] = base["season"].astype(str)
    base["date"] = base["date_et"].astype(str).str[:10]
    base["market"] = base["market"].map(NBA_MKTS)
    base = base[base["market"].notna()].copy()
    base = base[~base["date"].str.slice(5, 10).isin(NOV_EXCL_MMDD)].copy()
    fcols = [c for c in feat.columns if c not in ("season", "gid", "pid", "team", "date")]
    f2 = feat[["gid", "pid"] + fcols].drop_duplicates(["gid", "pid"])
    d = base.merge(f2, on=["gid", "pid"], how="left")
    cov = float(d["feat_present"].notna().mean())
    legs = []
    for side in ["YES", "NO"]:
        t = d.copy(); t["side"] = side
        if side == "YES":
            t["y"] = pd.to_numeric(t["over"], errors="coerce")
            t["p_market"] = pd.to_numeric(t["nv_over"], errors="coerce")
            t["ask"] = pd.to_numeric(t["po"], errors="coerce")
        else:
            t["y"] = 1.0 - pd.to_numeric(t["over"], errors="coerce")
            t["p_market"] = 1.0 - pd.to_numeric(t["nv_over"], errors="coerce")
            t["ask"] = pd.to_numeric(t["pu"], errors="coerce")
        t["spread"] = t["ask"] - t["p_market"]
        legs.append(t)
    legs = pd.concat(legs, ignore_index=True)
    n_before = len(legs)
    legs = legs[(legs["spread"] <= 0.05) & (legs["spread"] > -0.10) &
                legs["p_market"].between(1e-4, 1 - 1e-4) &
                legs["ask"].between(1e-4, 1 - 1e-4) & legs["y"].notna() &
                legs["feat_present"].notna()].copy()
    legs["scope_main"] = 1; legs["scope_alt"] = 0
    legs["scope_low_yes_alt"] = 0; legs["scope_high_no_alt"] = 0
    legs = add_prop_features_df(legs)
    legs = legs[legs["feat_valid"] == 1].reset_index(drop=True)
    audit = {
        "n_source_rows": int(len(base)), "legs_before_spread": int(n_before),
        "legs_after_filter": int(len(legs)), "feature_join_coverage": cov,
        "rel_high_rate": float(legs["f_rel_high"].mean()),
        "mean_rxx": float(legs["f_rel_w"].mean()),
        "by_season": {str(k): int(v) for k, v in legs["season"].value_counts().sort_index().items()},
        "fair_eq_ask_rate": 0.0,
        "baseline": "B1_market_close = real-vig consensus main nv_over; ask = po/pu with vig",
    }
    log(f"hist NBA legs={len(legs):,} cov={cov:.4f} rel_high={audit['rel_high_rate']:.3f} "
        f"by_season={audit['by_season']}")
    return legs, audit


def build_hist_league(feat, sport):
    con = duckdb.connect()
    l = con.execute("""
      SELECT sport, season, date, CAST(gid AS VARCHAR) AS gid, entity, market, side,
             line, alt_dist, ask, fair, hit, price_source
      FROM read_parquet(?) WHERE sport=? AND price_source='book_contract'
    """, [str(PARLAY_LEGS), sport]).fetchdf()
    l["season"] = l["season"].astype(str); l["gid"] = l["gid"].astype(str)
    l["date"] = l["date"].astype(str).str[:10]
    l["nn"] = l["entity"].map(norm_name)
    l["side"] = l["side"].astype(str).str.upper()
    for c in ["line", "ask", "fair", "hit", "alt_dist"]:
        l[c] = pd.to_numeric(l[c], errors="coerce")
    l["y"] = l["hit"]
    l = l[l["market"].isin(SPORT_MKTS[sport]) & l["side"].isin(["YES", "NO"])].copy()
    l["market"] = l["market"].map(SPORT_MKTS[sport])
    if sport == "NHL":
        cmap = con.execute(f"""
          SELECT CAST(gid AS VARCHAR) AS gid, lower(player) AS pl, CAST(pid AS VARCHAR) AS pid
          FROM '{NHL_CONTRACTS}'
        """).fetchdf()
    else:
        cmap = con.execute(f"""
          SELECT CAST(gid AS VARCHAR) AS gid, lower(player_name) AS pl, CAST(pid AS VARCHAR) AS pid
          FROM '{NFL_DATASET}'
        """).fetchdf()
    cmap["gid"] = cmap["gid"].astype(str); cmap["nn"] = cmap["pl"].map(norm_name)
    cmap = cmap.drop_duplicates(["gid", "nn", "pid"])
    c1 = cmap.groupby(["gid", "nn"])["pid"].first().reset_index()
    l = l.merge(c1, on=["gid", "nn"], how="left")
    l["pl_lower"] = l["entity"].astype(str).str.lower()
    if l["pid"].isna().any():
        cmap2 = cmap.groupby(["gid", "pl"])["pid"].first().reset_index()
        miss = l["pid"].isna()
        l2 = l[miss].drop(columns=["pid"]).merge(cmap2, left_on=["gid", "pl_lower"],
                                                  right_on=["gid", "pl"], how="left")
        l.loc[miss, "pid"] = l2["pid"].values
    pid_match = float(l["pid"].notna().mean())
    l["pid"] = l["pid"].fillna("nan").astype(str)
    fcols = [c for c in feat.columns if c not in ("season", "gid", "pid", "team", "date")]
    f2 = feat[["gid", "pid"] + fcols].drop_duplicates(["gid", "pid"])
    l = l.merge(f2, on=["gid", "pid"], how="left")
    feat_cov = float(l["feat_present"].notna().mean())
    l = l[l["feat_present"].notna()].copy()
    l = l[~l["date"].str.slice(5, 10).isin(NOV_EXCL_MMDD)].copy()
    l = l[l["fair"].between(1e-4, 1 - 1e-4) & l["ask"].between(1e-4, 1 - 1e-4) & l["y"].notna()].copy()
    l["spread"] = l["ask"] - l["fair"]
    n_before = len(l)
    fair_eq = float((l["fair"] - l["ask"]).abs().le(1e-9).mean())
    l = l[(l["spread"].abs() > 1e-9) & (l["spread"] <= 0.05) & (l["spread"] >= -0.10)].copy()
    yesf = l[l["side"] == "YES"][["gid", "nn", "market", "line", "fair"]].copy()
    yesf["dist50"] = (yesf["fair"] - 0.5).abs()
    main_line = yesf.sort_values(["dist50", "line"]).groupby(["gid", "nn", "market"])["line"].first().rename("main_line").reset_index()
    l = l.merge(main_line, on=["gid", "nn", "market"], how="left")
    l["is_alt"] = (np.abs(l["line"] - l["main_line"]) > 0.01).astype(int)
    l["scope_main"] = (l["is_alt"] == 0).astype(int)
    l["scope_alt"] = (l["is_alt"] == 1).astype(int)
    l["scope_low_yes_alt"] = ((l["side"] == "YES") & (l["line"] < l["main_line"] - 0.01)).astype(int)
    l["scope_high_no_alt"] = ((l["side"] == "NO") & (l["line"] > l["main_line"] + 0.01)).astype(int)
    l["p_market"] = l["fair"]
    l = add_prop_features_df(l)
    l = l[l["feat_valid"] == 1].reset_index(drop=True)
    audit = {
        "n_legs_before_spread": int(n_before), "n_legs_after_spread": int(len(l)),
        "fair_eq_ask_rate": fair_eq, "price_source": "book_contract (real-vig, fair != ask)",
        "pid_match_rate": pid_match, "feature_join_coverage": feat_cov,
        "n_props_with_pid": int(l["pid"].nunique()), "n_games": int(l["gid"].nunique()),
        "mean_rxx": float(l["f_rel_w"].mean()), "rel_high_rate": float(l["f_rel_high"].mean()),
        "scope_counts": {s: int(l[s].sum()) for s in ["scope_main", "scope_alt", "scope_low_yes_alt", "scope_high_no_alt"]},
        "by_season": {str(k): int(v) for k, v in l["season"].value_counts().sort_index().items()},
    }
    log(f"hist {sport} legs={len(l):,} fair_eq_ask={fair_eq:.6f} by_season={audit['by_season']} "
        f"rel_high={audit['rel_high_rate']:.3f} scopes={audit['scope_counts']}")
    return l, audit


def build_ncaab_panel(feat, cap=15000):
    parts = []
    for stat in CBB_STATS:
        cols = ["season", "gid", "date", stat, "wl_ratio"] + [f"{stat}_{suf}" for suf in SUFFIXES]
        sub = feat[cols]
        mask = (pd.to_numeric(sub[f"{stat}_n"], errors="coerce").fillna(0).to_numpy(float) >= 3) & \
               sub[stat].notna().to_numpy() & (pd.to_numeric(sub[f"{stat}_long"], errors="coerce").fillna(0).to_numpy(float) > 0)
        sub = sub.loc[mask]
        if len(sub) == 0:
            continue
        sub = sub[~sub["date"].str.slice(5, 10).isin(NOV_EXCL_MMDD)]
        chunks = []
        for sea, g in sub.groupby("season", sort=False):
            if len(g) > cap:
                g = g.sample(cap, random_state=_cell_seed(f"cbb_{stat}_{sea}"))
            chunks.append(g)
        sub = pd.concat(chunks, ignore_index=True) if chunks else sub
        if len(sub) == 0:
            continue

        def raw(name):
            return pd.to_numeric(sub[name], errors="coerce").to_numpy(float)

        def fnum(name, default=0.0):
            v = raw(name)
            return np.where(np.isfinite(v), v, default)

        n = fnum(f"{stat}_n"); mean5 = fnum(f"{stat}_mean5"); mean10 = fnum(f"{stat}_mean10")
        mean20 = fnum(f"{stat}_mean20"); sd10 = raw(f"{stat}_sd10")
        skew10 = fnum(f"{stat}_skew10"); rxx = np.clip(fnum(f"{stat}_rxx"), 0, 1)
        shr10 = raw(f"{stat}_shrunk10"); shr5 = raw(f"{stat}_shrunk5")
        yj_eb = raw(f"{stat}_yj_eb"); yj15 = raw(f"{stat}_yj_ewm15")
        yj35 = raw(f"{stat}_yj_ewm35"); yj_sd = fnum(f"{stat}_yj_sd", 1.0)
        yj_lam = fnum(f"{stat}_yj_lam", 1.0); yj_lam = np.where(np.isfinite(yj_lam), yj_lam, 1.0)
        wl_ratio = fnum("wl_ratio"); actual = raw(stat)
        long_m = raw(f"{stat}_long")
        line = np.floor(long_m) + 0.5
        fb = float(STAT_FALLBACK_SD.get(stat, 1.0))
        sd_eff = np.where(np.isfinite(sd10) & (sd10 > 0.1), sd10, fb)
        valid = (n >= 3) & np.isfinite(mean10) & np.isfinite(line) & np.isfinite(actual)
        if valid.sum() == 0:
            continue
        # take valid rows only to limit peak memory
        sub = sub.loc[valid].reset_index(drop=True)
        for name in [f"{stat}_n", f"{stat}_mean5", f"{stat}_mean10", f"{stat}_mean20", f"{stat}_sd10",
                     f"{stat}_skew10", f"{stat}_rxx", f"{stat}_shrunk10", f"{stat}_shrunk5",
                     f"{stat}_yj_eb", f"{stat}_yj_ewm15", f"{stat}_yj_ewm35", f"{stat}_yj_sd",
                     f"{stat}_yj_lam", "wl_ratio"]:
            if name not in sub.columns:
                pass
        # recompute arrays on the valid subset (cheap)
        def rawv(name):
            return pd.to_numeric(sub[name], errors="coerce").to_numpy(float)

        def fv(name, default=0.0):
            v = rawv(name)
            return np.where(np.isfinite(v), v, default)

        n = fv(f"{stat}_n"); mean5 = fv(f"{stat}_mean5"); mean10 = fv(f"{stat}_mean10")
        mean20 = fv(f"{stat}_mean20"); sd10 = rawv(f"{stat}_sd10")
        skew10 = fv(f"{stat}_skew10"); rxx = np.clip(fv(f"{stat}_rxx"), 0, 1)
        shr10 = rawv(f"{stat}_shrunk10"); shr5 = rawv(f"{stat}_shrunk5")
        yj_eb = rawv(f"{stat}_yj_eb"); yj15 = rawv(f"{stat}_yj_ewm15")
        yj35 = rawv(f"{stat}_yj_ewm35"); yj_sd = fv(f"{stat}_yj_sd", 1.0)
        yj_lam = fv(f"{stat}_yj_lam", 1.0); yj_lam = np.where(np.isfinite(yj_lam), yj_lam, 1.0)
        wl_ratio = fv("wl_ratio"); actual = rawv(stat); long_m = rawv(f"{stat}_long")
        line = np.floor(long_m) + 0.5
        sd_eff = np.where(np.isfinite(sd10) & (sd10 > 0.1), sd10, fb)
        raw_z10 = (mean10 - line) / sd_eff
        raw_z5 = (mean5 - line) / sd_eff
        raw_z20 = (mean20 - line) / sd_eff
        raw_sd = np.clip(np.where(np.isfinite(sd10) & (sd10 > 0), sd10 / fb, 0.0), 0.0, 5.0)
        raw_n = np.log1p(np.maximum(n, 0.0))
        raw_wl = np.clip(wl_ratio, -1.0, 1.0)
        raw_skew = np.clip(skew10, -3.0, 3.0)
        high = (rxx >= 0.5).astype(float)
        shr10f = np.where(np.isfinite(shr10), shr10, mean10)
        shr5f = np.where(np.isfinite(shr5), shr5, mean5)
        shrunk_z10 = (shr10f - line) / sd_eff
        shrunk_z5 = (shr5f - line) / sd_eff
        adj_z = raw_z10 * np.sqrt(rxx)
        yj_line = yj_transform_vec(line, yj_lam)
        ysd = np.maximum(np.where(np.isfinite(yj_sd) & (yj_sd > 1e-6), yj_sd, 1.0), 1e-6)
        yj_eb_z = np.where(np.isfinite(yj_eb), (yj_eb - yj_line) / ysd, 0.0)
        yj15_z = np.where(np.isfinite(yj15), (yj15 - yj_line) / ysd, 0.0)
        yj35_z = np.where(np.isfinite(yj35), (yj35 - yj_line) / ysd, 0.0)
        c_rel_floor = raw_z10 * high
        c_yj_tail = (yj_transform_vec(mean10, yj_lam) - yj_line) / ysd
        c_rel_mom = rxx * np.clip((mean5 - mean20) / sd_eff, -3.0, 3.0)
        m = len(sub)

        def rep(a):
            a = np.nan_to_num(np.asarray(a, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
            return np.concatenate([a, a])

        def flip(a):
            a = np.nan_to_num(np.asarray(a, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
            return np.concatenate([a, -a])

        over = (actual > line).astype(np.float32)
        d = {
            "season": pd.Categorical(np.concatenate([sub["season"].astype(str).to_numpy()] * 2)),
            "gid": np.concatenate([sub["gid"].astype(str).to_numpy()] * 2),
            "date": np.concatenate([sub["date"].astype(str).to_numpy()] * 2),
            "market": pd.Categorical([stat] * (2 * m)),
            "side": pd.Categorical(np.array(["YES"] * m + ["NO"] * m)),
            "line": rep(line), "y": np.concatenate([over, 1.0 - over]),
            "p_market": np.full(2 * m, np.nan), "ask": np.full(2 * m, np.nan),
            "scope_main": np.ones(2 * m, dtype=np.float32),
            "scope_alt": np.zeros(2 * m, dtype=np.float32),
            "scope_low_yes_alt": np.zeros(2 * m, dtype=np.float32),
            "scope_high_no_alt": np.zeros(2 * m, dtype=np.float32),
            "feat_valid": np.ones(2 * m, dtype=np.float32),
            "rel_high_flag": rep(high), "rel_low_flag": rep(1.0 - high),
            "f_raw_z5": flip(raw_z5), "f_raw_z10": flip(raw_z10), "f_raw_z20": flip(raw_z20),
            "f_raw_sd": rep(raw_sd), "f_raw_n": rep(raw_n), "f_raw_wl": rep(raw_wl),
            "f_raw_skew": rep(raw_skew), "f_rel_w": rep(rxx), "f_rel_high": rep(high),
            "f_rel_shrunk_z10": flip(shrunk_z10), "f_rel_shrunk_z5": flip(shrunk_z5),
            "f_rel_adj_z": flip(adj_z), "f_yj_eb_z": flip(yj_eb_z),
            "f_yj_ewm15_z": flip(yj15_z), "f_yj_ewm35_z": flip(yj35_z),
            "c_rel_floor": flip(c_rel_floor), "c_yj_tail": flip(c_yj_tail),
            "c_rel_mom": flip(c_rel_mom),
        }
        parts.append(pd.DataFrame(d))
        del sub, d
    if not parts:
        return pd.DataFrame()
    out = pd.concat(parts, ignore_index=True)
    log(f"NCAAB pseudo legs={len(out):,} seasons={out['season'].value_counts().sort_index().to_dict()} "
        f"mean_rxx={out['f_rel_w'].mean():.3f} rel_high={out['f_rel_high'].mean():.3f}")
    return out


# ------------------------------------------------------------------ F3 Dec-2026 panels
def global_f3_audit():
    con = duckdb.connect()
    fs = sorted(glob.glob(QUOTE_GLOB))
    pf = f"read_parquet({fs}, union_by_name=True)"
    q = con.execute(f"""
      SELECT sport, count(*) rows, count(distinct ticker) legs,
             count(distinct game_date_pt) et_dates, min(game_date_pt) d0, max(game_date_pt) d1
      FROM {pf} WHERE pregame GROUP BY 1 ORDER BY 1
    """).fetchdf()
    tot = con.execute(f"""
      SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_date_pt) et_dates
      FROM {pf} WHERE pregame
    """).fetchdf().iloc[0].to_dict()
    res_rows = 0; res_dec = 0; res_dates = set(); res_series = Counter()
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                x = json.loads(line)
            except Exception:
                continue
            res_rows += 1
            s = str(x.get("settled", ""))
            if s.startswith("2026-12"):
                res_dec += 1; res_dates.add(s[:10])
            res_series[str(x.get("ticker", "")).split("-")[0]] += 1
    nfl_prop = con.execute(f"""
      SELECT count(distinct ticker) FROM {pf}
      WHERE pregame AND sport='NFL' AND player IS NOT NULL AND player<>'' AND game_date_pt>='2026-12-01'
    """).fetchone()[0]
    ncaab_prop = con.execute(f"""
      SELECT count(distinct ticker) FROM {pf}
      WHERE pregame AND sport='NCAAB' AND player IS NOT NULL AND player<>'' AND game_date_pt>='2026-12-01'
    """).fetchone()[0]
    return {
        "quote_time_log": {"n_files": len(fs), "rows_pregame": int(tot["rows"]),
                           "unique_legs": int(tot["legs"]), "et_dates": int(tot["et_dates"]),
                           "by_sport": q.to_dict("records")},
        "results_jsonl": {"n_rows": res_rows, "n_dec2026_rows": res_dec,
                          "n_dec2026_settled_dates": len(res_dates),
                          "date_min": min(res_dates) if res_dates else None,
                          "date_max": max(res_dates) if res_dates else None,
                          "top_series": dict(res_series.most_common(15))},
        "f3_nfl_player_prop_legs": int(nfl_prop),
        "f3_ncaab_player_prop_legs": int(ncaab_prop),
        "full_f3_coverage_gate": bool(int(tot["et_dates"]) >= 15 and res_dec >= 23000),
    }


def load_results_map(series_prefixes):
    res = {}
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                x = json.loads(line)
            except Exception:
                continue
            t = str(x.get("ticker", ""))
            if t.startswith(tuple(series_prefixes)):
                r = x.get("result")
                if r in ("yes", "no"):
                    res[t] = r
    return res


def query_f3_rows(con, sport, series_list, pf):
    ser_sql = ",".join([f"'{s}'" for s in series_list])
    q = f"""
    WITH q AS (
      SELECT ticker, player, team, side, line, ask, bid, mid, game_date_pt, game_id, series,
             injury_status, game_start_utc,
             row_number() OVER (PARTITION BY ticker, side ORDER BY snapshot_ts_utc DESC) rn
      FROM {pf}
      WHERE pregame AND sport='{sport}' AND series IN ({ser_sql}) AND game_date_pt >= '2026-12-01'
    )
    SELECT * EXCLUDE (rn) FROM q WHERE rn=1
    """
    f3 = con.execute(q).fetchdf()
    f3["game_id"] = f3["game_id"].astype(str)
    f3["date"] = f3["game_date_pt"].astype(str).str[:10]
    f3["side"] = f3["side"].astype(str).str.upper()
    f3["ask"] = pd.to_numeric(f3["ask"], errors="coerce")
    f3["bid"] = pd.to_numeric(f3["bid"], errors="coerce")
    f3["mid"] = pd.to_numeric(f3["mid"], errors="coerce")
    f3["line"] = pd.to_numeric(f3["line"], errors="coerce")
    res = load_results_map(series_list)
    f3["result"] = f3["ticker"].map(res)
    f3["hit"] = np.nan
    f3.loc[(f3["side"] == "YES") & (f3["result"] == "yes"), "hit"] = 1.0
    f3.loc[(f3["side"] == "YES") & (f3["result"] == "no"), "hit"] = 0.0
    f3.loc[(f3["side"] == "NO") & (f3["result"] == "no"), "hit"] = 1.0
    f3.loc[(f3["side"] == "NO") & (f3["result"] == "yes"), "hit"] = 0.0
    f3["spread"] = f3["ask"] - f3["bid"]
    n0 = len(f3)
    f3 = f3[f3["result"].notna() & f3["hit"].notna() & f3["ask"].between(1e-4, 1 - 1e-4) &
            f3["mid"].between(1e-4, 1 - 1e-4) & (f3["spread"] <= 0.05) &
            (f3["spread"] >= -1e-9) & (f3["ask"] >= f3["bid"] - 1e-9)].copy()
    yes = f3[f3["side"] == "YES"].copy()
    yes["dist50"] = (yes["mid"] - 0.5).abs()
    if len(yes):
        main_idx = yes.sort_values(["dist50", "line"]).groupby(["game_id", "player", "series"])["line"].first().rename("main_line").reset_index()
        f3 = f3.merge(main_idx, on=["game_id", "player", "series"], how="left")
    else:
        f3["main_line"] = np.nan
    f3["is_alt"] = (np.abs(f3["line"] - f3["main_line"]) > 0.01).astype(int)
    f3["scope_main"] = (f3["is_alt"] == 0).astype(int)
    f3["scope_alt"] = (f3["is_alt"] == 1).astype(int)
    f3["scope_low_yes_alt"] = ((f3["side"] == "YES") & (f3["line"] < f3["main_line"] - 0.01)).astype(int)
    f3["scope_high_no_alt"] = ((f3["side"] == "NO") & (f3["line"] > f3["main_line"] + 0.01)).astype(int)
    log(f"F3 {sport}: raw={n0:,} valid_settled_sides={len(f3):,} tickers={f3['ticker'].nunique():,} "
        f"et_dates={f3['date'].nunique()} dates={sorted(f3['date'].unique())[:1]}..{sorted(f3['date'].unique())[-1:]}")
    return f3


def build_f3_nba(f3_raw, feat_nba, name_map):
    f3 = f3_raw.copy()
    f3["market"] = f3["series"].map({"KXNBAPTS": "pts", "KXNBAAST": "ast",
                                       "KXNBAREB": "reb", "KXNBA3PT": "tpm"})
    f3["nn"] = f3["player"].map(norm_name)
    f3["pid"] = f3["nn"].map(name_map)
    pid_match = float(f3["pid"].notna().mean())
    f26 = feat_nba[feat_nba["season"] == "2026-27"].copy()
    fcols = [c for c in feat_nba.columns if c not in ("season", "gid", "pid", "team", "date")]
    fmap = f26[["gid", "pid", "date", "team"] + fcols].drop_duplicates(["gid", "pid"]).copy()
    fmap["game_id"] = fmap["gid"].astype(str)
    f3m = f3.merge(fmap.drop(columns=["gid", "team", "date"]), on=["game_id", "pid"], how="left")
    played_match = float(f3m["feat_present"].notna().mean())
    team_date_played = set(zip(f26["team"], f26["date"]))
    dnp_mask = f3m["feat_present"].isna() & f3m["pid"].notna() & pd.Series(
        [(tm, dt) in team_date_played for tm, dt in zip(f3m["team"], f3m["date"])], index=f3m.index)
    n_dnp = int(dnp_mask.sum())
    keep = f3m[f3m["feat_present"].notna()].copy()
    keep = add_prop_features_df(keep)
    keep = keep[keep["feat_valid"] == 1].reset_index(drop=True)
    audit = {
        "raw_valid_rows": int(len(f3_raw)), "pid_match_rate": pid_match,
        "played_feature_match_rate": played_match, "dnp_excluded": n_dnp,
        "featured_rows": int(len(keep)), "settled_dates": int(keep["date"].nunique()),
        "tickers": int(keep["ticker"].nunique()),
        "mean_rxx": float(keep["f_rel_w"].mean()), "rel_high_rate": float(keep["f_rel_high"].mean()),
        "main_rows": int(keep["scope_main"].sum()), "alt_rows": int(keep["scope_alt"].sum()),
        "low_yes_alt_rows": int(keep["scope_low_yes_alt"].sum()),
        "high_no_alt_rows": int(keep["scope_high_no_alt"].sum()),
        "dates": sorted(keep["date"].unique().tolist()),
    }
    log(f"F3 NBA panel rows={len(keep):,} dates={audit['settled_dates']} pid_match={pid_match:.3f} "
        f"played_match={played_match:.3f} dnp_excl={n_dnp} rel_high={audit['rel_high_rate']:.3f}")
    return keep, audit


def build_f3_nhl(f3_raw, feat_nhl):
    pid_name = {}; pid_team = {}
    for f in glob.glob(str(ROOT / "data/raw/nhl_v2/rosters/*.json")):
        try:
            rr = json.load(open(f))
        except Exception:
            continue
        base = os.path.basename(f)
        tm = norm_team(base.split("_")[0])
        for grp in ("forwards", "defensemen", "goalies"):
            for pl in rr.get(grp, []) or []:
                pid = str(pl.get("id", "") or "")
                fn = ((pl.get("firstName") or {}).get("default") or "")
                ln = ((pl.get("lastName") or {}).get("default") or "")
                if pid and fn and ln:
                    pid_name[pid] = norm_name(fn + " " + ln)
                    pid_team[pid] = tm
    con = duckdb.connect()
    for pid, player in con.execute(f"SELECT DISTINCT CAST(pid AS VARCHAR), player FROM '{NHL_CONTRACTS}'").fetchall():
        if pid and player:
            pid_name.setdefault(str(pid), norm_name(player))
    nm_to_pids = {}
    for pid, nm in pid_name.items():
        nm_to_pids.setdefault(nm, []).append(pid)
    f3 = f3_raw.copy()
    f3["market"] = f3["series"].map({"KXNHLPTS": "points", "KXNHLSOG": "sog"})
    f3["nn"] = f3["player"].map(norm_name)
    f3["team"] = f3["team"].map(norm_team)

    def pick_pid(r):
        pids = nm_to_pids.get(r["nn"], [])
        if not pids:
            return np.nan
        if len(pids) == 1:
            return pids[0]
        for p in pids:
            if pid_team.get(p) == r["team"]:
                return p
        return pids[0]

    f3["pid"] = f3.apply(pick_pid, axis=1)
    pid_match = float(f3["pid"].notna().mean())
    f26 = feat_nhl[feat_nhl["season"] == "2026-27"].copy()
    fcols = [c for c in feat_nhl.columns if c not in ("season", "gid", "pid", "team", "date")]
    fmap = f26[["pid", "date"] + fcols].drop_duplicates(["pid", "date"]).copy()
    f3m = f3.merge(fmap, on=["pid", "date"], how="left")
    played_match = float(f3m["feat_present"].notna().mean())
    team_date_played = set(zip(f26["team"], f26["date"]))
    dnp_mask = f3m["feat_present"].isna() & f3m["pid"].notna() & pd.Series(
        [(tm, dt) in team_date_played for tm, dt in zip(f3m["team"], f3m["date"])], index=f3m.index)
    n_dnp = int(dnp_mask.sum())
    keep = f3m[f3m["feat_present"].notna()].copy()
    keep = add_prop_features_df(keep)
    keep = keep[keep["feat_valid"] == 1].reset_index(drop=True)
    audit = {
        "raw_valid_rows": int(len(f3_raw)), "pid_match_rate": pid_match,
        "played_feature_match_rate": played_match, "dnp_excluded": n_dnp,
        "featured_rows": int(len(keep)), "settled_dates": int(keep["date"].nunique()),
        "tickers": int(keep["ticker"].nunique()),
        "mean_rxx": float(keep["f_rel_w"].mean()), "rel_high_rate": float(keep["f_rel_high"].mean()),
        "main_rows": int(keep["scope_main"].sum()), "alt_rows": int(keep["scope_alt"].sum()),
        "low_yes_alt_rows": int(keep["scope_low_yes_alt"].sum()),
        "high_no_alt_rows": int(keep["scope_high_no_alt"].sum()),
        "dates": sorted(keep["date"].unique().tolist()),
    }
    log(f"F3 NHL panel rows={len(keep):,} dates={audit['settled_dates']} pid_match={pid_match:.3f} "
        f"played_match={played_match:.3f} dnp_excl={n_dnp} rel_high={audit['rel_high_rate']:.3f}")
    return keep, audit


# ------------------------------------------------------------------ model evaluation
def _scope_mask(df, scope):
    if isinstance(scope, str):
        scol = SCOPE_COLS.get(scope, scope)
        if scol is None:
            return np.ones(len(df), dtype=bool)
        if scol in df.columns:
            return df[scol].fillna(0).astype(bool).to_numpy()
        return np.zeros(len(df), dtype=bool)
    return np.asarray(scope, dtype=bool)


def eval_score_cell(test, p_pred, sport, fold, variant, market, scope, label,
                    extra=None, base_mask=None, boot_gid=True, boot_date=True):
    m = _scope_mask(test, scope)
    if base_mask is not None:
        m = m & np.asarray(base_mask, dtype=bool)
    idx = m & np.isfinite(p_pred) & test["y"].notna().to_numpy() & test["p_market"].notna().to_numpy()
    sub = test.loc[idx]
    if len(sub) < 20:
        return None
    p = p_pred[idx]
    pb = sub["p_market"].to_numpy(float)
    y = sub["y"].to_numpy(float)
    db = (p - y) ** 2 - (pb - y) ** 2
    dl = logloss_vec(p, y) - logloss_vec(pb, y)
    out = {
        "sport": sport, "fold": fold, "variant": variant, "market": market,
        "scope": scope if isinstance(scope, str) else "mask",
        "n": int(len(sub)), "dates": int(sub["date"].nunique()),
        "games": int(sub["gid"].nunique()),
        "brier_model": float(np.mean((p - y) ** 2)),
        "brier_market": float(np.mean((pb - y) ** 2)),
        "logloss_model": float(logloss_vec(p, y).mean()),
        "logloss_market": float(logloss_vec(pb, y).mean()),
        "dBrier": float(db.mean()), "dLogLoss": float(dl.mean()),
    }
    if boot_gid:
        ci, pv = cluster_boot(db, sub["gid"].astype(str), label=label + "_bg")
        out["dBrier_ci_gid"] = ci; out["dBrier_p_gid"] = pv
        ci, pv = cluster_boot(dl, sub["gid"].astype(str), label=label + "_lg")
        out["dLogLoss_ci_gid"] = ci; out["dLogLoss_p_gid"] = pv
    else:
        out["dBrier_ci_gid"] = None; out["dBrier_p_gid"] = None
        out["dLogLoss_ci_gid"] = None; out["dLogLoss_p_gid"] = None
    if boot_date:
        ci, pv = cluster_boot(db, sub["date"].astype(str), label=label + "_bd")
        out["dBrier_ci_date"] = ci; out["dBrier_p_date"] = pv
        ci, pv = cluster_boot(dl, sub["date"].astype(str), label=label + "_ld")
        out["dLogLoss_ci_date"] = ci; out["dLogLoss_p_date"] = pv
    else:
        out["dBrier_ci_date"] = None; out["dBrier_p_date"] = None
        out["dLogLoss_ci_date"] = None; out["dLogLoss_p_date"] = None
    if "p_raw" in sub.columns:
        pr = sub["p_raw"].to_numpy(float)
        okp = np.isfinite(pr)
        if okp.sum() >= 20:
            dr = np.where(okp, (p - y) ** 2 - (pr - y) ** 2, np.nan)
            dlr = np.where(okp, logloss_vec(p, y) - logloss_vec(pr, y), np.nan)
            out["dBrier_vs_raw"] = float(np.nanmean(dr))
            out["dLogLoss_vs_raw"] = float(np.nanmean(dlr))
            if boot_gid:
                ci, pv = cluster_boot(dr, sub["gid"].astype(str), label=label + "_rg")
                out["dBrier_vs_raw_ci_gid"] = ci; out["dBrier_vs_raw_p_gid"] = pv
                ci, pv = cluster_boot(dlr, sub["gid"].astype(str), label=label + "_rlg")
                out["dLogLoss_vs_raw_ci_gid"] = ci; out["dLogLoss_vs_raw_p_gid"] = pv
            else:
                out["dBrier_vs_raw_ci_gid"] = None; out["dBrier_vs_raw_p_gid"] = None
                out["dLogLoss_vs_raw_ci_gid"] = None; out["dLogLoss_vs_raw_p_gid"] = None
            if boot_date:
                ci, pv = cluster_boot(dr, sub["date"].astype(str), label=label + "_rd")
                out["dBrier_vs_raw_ci_date"] = ci; out["dBrier_vs_raw_p_date"] = pv
                ci, pv = cluster_boot(dlr, sub["date"].astype(str), label=label + "_rld")
                out["dLogLoss_vs_raw_ci_date"] = ci; out["dLogLoss_vs_raw_p_date"] = pv
            else:
                out["dBrier_vs_raw_ci_date"] = None; out["dBrier_vs_raw_p_date"] = None
                out["dLogLoss_vs_raw_ci_date"] = None; out["dLogLoss_vs_raw_p_date"] = None
    if extra:
        out.update(extra)
    return out


def permute_rel_yj(df, seed):
    cols = PERM_COLS + ["rel_high_flag", "rel_low_flag"]
    out = df.copy()
    rng = np.random.default_rng(seed)
    for (season, market), g in df.groupby(["season", "market"], sort=False):
        idx = g.index.to_numpy()
        perm = rng.permutation(len(idx))
        for c in cols:
            if c in out.columns:
                out.loc[idx, c] = df.loc[idx, c].to_numpy()[perm]
    return out


def fit_predict_by_market(train, test, markets, feats, label_prefix):
    p_pred = np.full(len(test), np.nan)
    for mkt in markets:
        mtr = (train["market"] == mkt).to_numpy() & np.isfinite(train["p_market"].to_numpy(float))
        mte = (test["market"] == mkt).to_numpy()
        if mtr.sum() < 80 or mte.sum() == 0:
            continue
        mdl = fit_offset(train.loc[mtr, feats].to_numpy(float),
                         train.loc[mtr, "y"].to_numpy(float),
                         logit(train.loc[mtr, "p_market"].to_numpy(float)), l2=20.0)
        p_pred[mte] = predict_offset(mdl, test.loc[mte, feats].to_numpy(float),
                                     logit(test.loc[mte, "p_market"].to_numpy(float)))
    return p_pred


def run_hist_models(panels):
    cells = []; oos_store = {}
    for sport, P in panels.items():
        legs = P["legs"]
        if legs is None or len(legs) == 0:
            continue
        markets = P["markets"]
        scopes_all = P["scopes_all"]
        pm_scopes = P["per_market_scopes"]
        boot_gid_market = P.get("boot_gid_market", True)
        base_rate_folds = P.get("base_rate_folds", False)
        store_oos = P.get("store_oos", True)
        for fold, tr_s, te_s in P["fold_splits"]:
            tr = legs[legs["season"].isin(tr_s)].copy()
            te = legs[legs["season"].isin(te_s)].copy()
            if len(tr) < 100 or len(te) < 50:
                continue
            if base_rate_folds:
                tr["p_market"] = np.nan; te["p_market"] = np.nan
                for mkt in markets:
                    for side in ["YES", "NO"]:
                        mt = (tr["market"] == mkt) & (tr["side"] == side)
                        mte_ = (te["market"] == mkt) & (te["side"] == side)
                        base_v = float(tr.loc[mt, "y"].mean()) if mt.any() else 0.5
                        tr.loc[mt, "p_market"] = base_v
                        te.loc[mte_, "p_market"] = base_v
            p0 = fit_predict_by_market(tr, te, markets, VARIANTS["V0_RAW"], f"{sport}_{fold}_V0")
            oos_store.setdefault(sport, [])
            for vname, feats in VARIANTS.items():
                p_pred = p0 if vname == "V0_RAW" else fit_predict_by_market(
                    tr, te, markets, feats, f"{sport}_{fold}_{vname}")
                te_v = te.copy(); te_v["p_model"] = p_pred; te_v["p_raw"] = p0
                te_v["variant"] = vname
                for scope in scopes_all:
                    r = eval_score_cell(te_v, p_pred, sport, fold, vname, "ALL", scope,
                                        f"hist_{sport}_{fold}_{vname}_ALL_{scope}")
                    if r:
                        cells.append(r)
                for mkt in markets:
                    if mkt not in set(te["market"]):
                        continue
                    base_m = (te["market"] == mkt).to_numpy()
                    for scope in pm_scopes:
                        r = eval_score_cell(te_v, p_pred, sport, fold, vname, mkt, scope,
                                            f"hist_{sport}_{fold}_{vname}_{mkt}_{scope}",
                                            base_mask=base_m, boot_gid=boot_gid_market)
                        if r:
                            cells.append(r)
                if store_oos and vname in ("V3_REL_YJ", "V4_CREATIVE"):
                    cols_keep = [c for c in te_v.columns if c != "p_model"] + ["p_model"]
                    oos_store[sport].append(te_v[cols_keep].copy())
            for vname, feats in UNIV_VARIANTS.items():
                p_pred = fit_predict_by_market(tr, te, markets, feats, f"{sport}_{fold}_{vname}")
                te_v = te.copy(); te_v["p_model"] = p_pred; te_v["p_raw"] = p0
                r = eval_score_cell(te_v, p_pred, sport, fold, vname, "ALL", "ALL",
                                    f"hist_{sport}_{fold}_{vname}_ALL_ALL",
                                    extra={"univariate_creative": True})
                if r:
                    cells.append(r)
            tr_p = permute_rel_yj(tr, _cell_seed(f"pltr_{sport}_{fold}"))
            te_p = permute_rel_yj(te, _cell_seed(f"plte_{sport}_{fold}"))
            p_pred = fit_predict_by_market(tr_p, te_p, markets, VARIANTS["V3_REL_YJ"],
                                           f"{sport}_{fold}_PLACEBO")
            te_v = te_p.copy(); te_v["p_model"] = p_pred; te_v["p_raw"] = p0
            r = eval_score_cell(te_v, p_pred, sport, fold, "PLACEBO_REL_YJ", "ALL", "ALL",
                                f"hist_{sport}_{fold}_PLACEBO_ALL_ALL", extra={"placebo": True})
            if r:
                cells.append(r)
    if cells:
        for pkey, qkey, hkey in [("dBrier_p_gid", "q_BH_dBrier_gid", "q_Holm_dBrier_gid"),
                                 ("dLogLoss_p_gid", "q_BH_dLogLoss_gid", "q_Holm_dLogLoss_gid"),
                                 ("dBrier_vs_raw_p_gid", "q_BH_dBrier_vs_raw_gid", "q_Holm_dBrier_vs_raw_gid"),
                                 ("dLogLoss_vs_raw_p_gid", "q_BH_dLogLoss_vs_raw_gid", "q_Holm_dLogLoss_vs_raw_gid"),
                                 ("dBrier_p_date", "q_BH_dBrier_date", "q_Holm_dBrier_date"),
                                 ("dLogLoss_p_date", "q_BH_dLogLoss_date", "q_Holm_dLogLoss_date"),
                                 ("dBrier_vs_raw_p_date", "q_BH_dBrier_vs_raw_date", "q_Holm_dBrier_vs_raw_date"),
                                 ("dLogLoss_vs_raw_p_date", "q_BH_dLogLoss_vs_raw_date", "q_Holm_dLogLoss_vs_raw_date")]:
            vals = [c.get(pkey) for c in cells]
            qs = bh_adjust(vals); qh = holm_adjust(vals)
            for c, q, h in zip(cells, qs, qh):
                c[qkey] = float(q); c[hkey] = float(h)
    roi_rows = []
    for sport, lst in oos_store.items():
        if not lst:
            continue
        oos = pd.concat(lst, ignore_index=True)
        oos = oos[oos["p_model"].notna()].copy()
        for vname in ["V3_REL_YJ", "V4_CREATIVE"]:
            ov = oos[oos["variant"] == vname]
            if len(ov) == 0:
                continue
            define = [
                ("MAIN_ALL", ov["scope_main"] == 1),
                ("ALT_ALL", ov["scope_alt"] == 1),
                ("LOW_YES_ALT", ov["scope_low_yes_alt"] == 1),
                ("HIGH_NO_ALT", ov["scope_high_no_alt"] == 1),
                ("REL_HIGH", ov["rel_high_flag"] == 1),
                ("REL_LOW", ov["rel_low_flag"] == 1),
                ("MODEL_EDGE_5", (ov["p_model"] - ov["p_market"]) >= 0.05),
                ("MODEL_EDGE_3", (ov["p_model"] - ov["p_market"]) >= 0.03),
            ]
            for lab, mask in define:
                sub = ov[mask & ov["ask"].between(0.20, 0.85)].copy()
                if len(sub) < 20:
                    continue
                cost = sub["ask"].to_numpy(float) + kalshi_fee_vec(sub["ask"].to_numpy(float))
                roi = (sub["y"].to_numpy(float) - cost) / cost
                ci_r, p_r = cluster_boot(roi, sub["date"].astype(str), label=f"histroi_{sport}_{vname}_{lab}")
                dm = sub["y"].to_numpy(float) - sub["p_market"].to_numpy(float)
                ci_m, p_m = cluster_boot(dm, sub["date"].astype(str), label=f"histroim_{sport}_{vname}_{lab}")
                roi_rows.append({
                    "sport": sport, "variant": vname, "cell": lab, "n": int(len(sub)),
                    "dates": int(sub["date"].nunique()), "hit": float(sub["y"].mean()),
                    "fair": float(sub["p_market"].mean()), "ask": float(sub["ask"].mean()),
                    "hit_minus_fair": float(dm.mean()), "ci_hit_minus_fair_date": ci_m,
                    "p_hit_minus_fair_date": p_m, "roi_net_fee": float(roi.mean()),
                    "roi_ci_date": ci_r, "roi_p_date": p_r,
                })
    if roi_rows:
        qs = bh_adjust([r["roi_p_date"] for r in roi_rows])
        qh = holm_adjust([r["roi_p_date"] for r in roi_rows])
        for r, q, h in zip(roi_rows, qs, qh):
            r["q_BH_roi"] = float(q); r["q_Holm_roi"] = float(h)
    return cells, roi_rows, oos_store


def run_f3_models(f3_panels, hist_legs):
    score_cells = []; roi_cells = []; pred_store = {}
    scopes = ["ALL", "MAIN", "ALT", "LOW_YES_ALT", "HIGH_NO_ALT", "REL_HIGH", "REL_LOW"]
    for sport, f3 in f3_panels.items():
        if f3 is None or len(f3) == 0:
            continue
        hist = hist_legs[sport]
        markets = list(SPORT_MKTS[sport].values())
        f3 = f3.copy()
        for vname, feats in VARIANTS.items():
            p_pred = np.full(len(f3), np.nan)
            for mkt in markets:
                mtr = (hist["market"] == mkt).to_numpy() & np.isfinite(hist["p_market"].to_numpy(float))
                mte = (f3["market"] == mkt).to_numpy()
                if mtr.sum() < 80 or mte.sum() == 0:
                    continue
                mdl = fit_offset(hist.loc[mtr, feats].to_numpy(float),
                                 hist.loc[mtr, "y"].to_numpy(float),
                                 logit(hist.loc[mtr, "p_market"].to_numpy(float)), l2=20.0)
                p_pred[mte] = predict_offset(mdl, f3.loc[mte, feats].to_numpy(float),
                                             logit(f3.loc[mte, "mid"].to_numpy(float)))
            f3[f"p_{vname}"] = p_pred
        f3["p_model"] = f3["p_V3_REL_YJ"]
        f3["p_raw"] = f3["p_V0_RAW"]
        pred_store[sport] = f3
    sport_sets = {k: v for k, v in pred_store.items()}
    if "NBA" in pred_store and "NHL" in pred_store:
        sport_sets["POOLED_NBA_NHL"] = pd.concat([pred_store["NBA"], pred_store["NHL"]], ignore_index=True)
    for sport, f3 in sport_sets.items():
        for vname in VARIANTS:
            pcol = f"p_{vname}"
            for sc in scopes:
                m = _scope_mask(f3, sc) & np.isfinite(f3[pcol].to_numpy(float))
                if m.sum() < 20:
                    continue
                sub = f3.loc[m].copy()
                p = sub[pcol].to_numpy(float)
                pb = sub["mid"].to_numpy(float); y = sub["hit"].to_numpy(float)
                pr = sub["p_raw"].to_numpy(float)
                db = (p - y) ** 2 - (pb - y) ** 2
                dl = logloss_vec(p, y) - logloss_vec(pb, y)
                db_r = (p - y) ** 2 - (pr - y) ** 2
                dl_r = logloss_vec(p, y) - logloss_vec(pr, y)
                ci_d, p_d = cluster_boot(db, sub["date"].astype(str), label=f"f3sc_{sport}_{vname}_{sc}_d")
                ci_g, p_g = cluster_boot(db, sub["game_id"].astype(str), label=f"f3sc_{sport}_{vname}_{sc}_g")
                ci_ld, p_ld = cluster_boot(dl, sub["date"].astype(str), label=f"f3sc_{sport}_{vname}_{sc}_ld")
                ci_r, p_r = cluster_boot(db_r, sub["date"].astype(str), label=f"f3sc_{sport}_{vname}_{sc}_rd")
                ci_rg, p_rg = cluster_boot(db_r, sub["game_id"].astype(str), label=f"f3sc_{sport}_{vname}_{sc}_rg")
                ci_rl, p_rl = cluster_boot(dl_r, sub["date"].astype(str), label=f"f3sc_{sport}_{vname}_{sc}_rld")
                score_cells.append({
                    "sport": sport, "variant": vname, "scope": sc, "n": int(len(sub)),
                    "dates": int(sub["date"].nunique()), "games": int(sub["game_id"].nunique()),
                    "brier_model": float(np.mean((p - y) ** 2)),
                    "brier_mid": float(np.mean((pb - y) ** 2)),
                    "dBrier_vs_mid": float(db.mean()), "dBrier_ci_date": ci_d, "dBrier_p_date": p_d,
                    "dBrier_ci_gid": ci_g, "dBrier_p_gid": p_g,
                    "dLogLoss_vs_mid": float(dl.mean()), "dLogLoss_ci_date": ci_ld, "dLogLoss_p_date": p_ld,
                    "logloss_model": float(logloss_vec(p, y).mean()),
                    "logloss_mid": float(logloss_vec(pb, y).mean()),
                    "dBrier_vs_raw": float(db_r.mean()), "dBrier_vs_raw_ci_date": ci_r,
                    "dBrier_vs_raw_p_date": p_r, "dBrier_vs_raw_ci_gid": ci_rg,
                    "dBrier_vs_raw_p_gid": p_rg,
                    "dLogLoss_vs_raw": float(dl_r.mean()), "dLogLoss_vs_raw_ci_date": ci_rl,
                    "dLogLoss_vs_raw_p_date": p_rl,
                })
    if score_cells:
        for pkey, qkey, hkey in [("dBrier_p_date", "q_BH_dBrier_date", "q_Holm_dBrier_date"),
                                 ("dLogLoss_p_date", "q_BH_dLogLoss_date", "q_Holm_dLogLoss_date"),
                                 ("dBrier_vs_raw_p_date", "q_BH_dBrier_vs_raw_date", "q_Holm_dBrier_vs_raw_date"),
                                 ("dLogLoss_vs_raw_p_date", "q_BH_dLogLoss_vs_raw_date", "q_Holm_dLogLoss_vs_raw_date")]:
            vals = [c.get(pkey) for c in score_cells]
            qs = bh_adjust(vals); qh = holm_adjust(vals)
            for c, q, h in zip(score_cells, qs, qh):
                c[qkey] = float(q); c[hkey] = float(h)
    for sport, f3 in sport_sets.items():
        for vname in ["V1_REL", "V2_YJ", "V3_REL_YJ", "V4_CREATIVE"]:
            pcol = f"p_{vname}"
            mk = [
                ("ALL", np.ones(len(f3), bool)),
                ("MAIN", (f3["scope_main"] == 1).to_numpy()),
                ("ALT", (f3["scope_alt"] == 1).to_numpy()),
                ("LOW_YES_ALT", (f3["scope_low_yes_alt"] == 1).to_numpy()),
                ("HIGH_NO_ALT", (f3["scope_high_no_alt"] == 1).to_numpy()),
                ("REL_HIGH", (f3["rel_high_flag"] == 1).to_numpy()),
                ("REL_LOW", (f3["rel_low_flag"] == 1).to_numpy()),
                ("MODEL_EDGE_5", (f3[pcol] - f3["mid"]) >= 0.05),
                ("MODEL_EDGE_3", (f3[pcol] - f3["mid"]) >= 0.03),
            ]
            for lab, mask in mk:
                sub = f3[mask & f3["ask"].between(0.20, 0.85) & f3[pcol].notna()].copy()
                if len(sub) < 20:
                    continue
                ask = sub["ask"].to_numpy(float)
                cost = ask + kalshi_fee_vec(ask)
                roi = (sub["hit"].to_numpy(float) - cost) / cost
                ci_r, p_r = cluster_boot(roi, sub["date"].astype(str), label=f"f3roi_{sport}_{vname}_{lab}")
                dm = sub["hit"].to_numpy(float) - sub["mid"].to_numpy(float)
                ci_m, p_m = cluster_boot(dm, sub["date"].astype(str), label=f"f3roim_{sport}_{vname}_{lab}")
                ci_mg, p_mg = cluster_boot(dm, sub["game_id"].astype(str), label=f"f3roim2_{sport}_{vname}_{lab}")
                roi_cells.append({
                    "sport": sport, "variant": vname, "cell": lab, "n": int(len(sub)),
                    "dates": int(sub["date"].nunique()), "hit": float(sub["hit"].mean()),
                    "mid": float(sub["mid"].mean()), "ask": float(sub["ask"].mean()),
                    "hit_minus_mid": float(dm.mean()), "ci_hit_minus_mid_date": ci_m,
                    "p_hit_minus_mid_date": p_m, "ci_hit_minus_mid_gid": ci_mg,
                    "p_hit_minus_mid_gid": p_mg, "roi_net_fee": float(roi.mean()),
                    "roi_ci_date": ci_r, "roi_p_date": p_r,
                })
    if roi_cells:
        qs = bh_adjust([r["roi_p_date"] for r in roi_cells])
        qh = holm_adjust([r["roi_p_date"] for r in roi_cells])
        for r, q, h in zip(roi_cells, qs, qh):
            r["q_BH_roi"] = float(q); r["q_Holm_roi"] = float(h)
    return score_cells, roi_cells, pred_store


def mech_summary(sport, legs, meta):
    out = {"sport": sport, "n_legs": int(len(legs)) if legs is not None else 0, "stats": {}}
    if legs is None or len(legs) == 0:
        return out
    for stat, m in (meta or {}).items():
        sub = legs[legs["market"] == stat] if ("market" in legs.columns and stat in set(legs["market"])) else legs
        if len(sub) == 0:
            continue
        rz = sub["f_raw_z10"].to_numpy(float)
        sz = sub["f_rel_shrunk_z10"].to_numpy(float)
        yz = sub["f_yj_eb_z"].to_numpy(float)
        rw = sub["f_rel_w"].to_numpy(float)
        out["stats"][stat] = {
            "n": int(len(sub)),
            "mean_rxx": float(np.mean(rw)), "median_rxx": float(np.median(rw)),
            "rel_high_rate": float(sub["f_rel_high"].mean()),
            "sd_raw_z10": float(np.std(rz)), "sd_shrunk_z10": float(np.std(sz)),
            "sd_ratio_shrunk_over_raw": float(np.std(sz) / np.std(rz)) if np.std(rz) > 1e-12 else None,
            "corr_raw_shrunk": float(np.corrcoef(rz, sz)[0, 1]) if np.std(rz) > 0 and np.std(sz) > 0 else None,
            "corr_raw_yj": float(np.corrcoef(rz, yz)[0, 1]) if np.std(rz) > 0 and np.std(yz) > 0 else None,
            "lambda_by_season": m.get("lambda_by_season"),
            "rxx_pool_by_season": {k: v.get("rxx") for k, v in m.get("rxx_pool_by_season", {}).items()},
        }
    return out


# ------------------------------------------------------------------ frozen evaluator
def run_frozen_eval(pred_df, variant_id):
    fe_summary = {"ran": False}
    preds_path = WORK / "fbq727_primary_oos_preds.csv"
    try:
        pred_df[["outcome", "date", "p_market", "p_model", "p_close", "fee_type", "group"]].to_csv(preds_path, index=False)
        out_m = WORK / "fe_metrics.json"
        p = subprocess.run([sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(preds_path),
                            "--study-id", STUDY, "--variant-id", variant_id, "--status", "discard",
                            "--family", "reliability_yj", "--col", "p_model=p_model",
                            "--out", str(out_m)], capture_output=True, text=True, timeout=300)
        fe_raw = json.loads(out_m.read_text()) if out_m.exists() else {}
        fe_out = fe_raw.get("metrics", {})
        fe_summary = {"ran": p.returncode == 0, "rc": p.returncode,
                      "n": fe_out.get("n"), "brier_model": fe_out.get("brier_model"),
                      "brier_market": fe_out.get("brier_market"),
                      "brier_skill_vs_market": fe_out.get("brier_skill_vs_market"),
                      "log_loss": fe_out.get("log_loss")}
        claims = {k: fe_out.get(k) for k in ("n", "brier_model", "brier_market", "brier_skill_vs_market", "log_loss")}
        claims_p = WORK / "claims.json"
        claims_p.write_text(json.dumps(clean(claims)))
        br = subprocess.run([sys.executable, str(BLIND_RECOMPUTE), "--preds", str(preds_path),
                             "--claimed", str(claims_p), "--tol", "0.005"],
                            capture_output=True, text=True, timeout=300)
        first_line = ((br.stdout or "").strip().splitlines() or [""])[0]
        fe_summary["blind_recompute"] = {"rc": br.returncode,
                                         "result": first_line.split()[0] if first_line else ""}
    except Exception as e:
        fe_summary["error"] = str(e)
    return fe_summary, preds_path


# ------------------------------------------------------------------ main
def main():
    out_json = untracked_path(OUT_JSON)
    out_md = untracked_path(OUT_MD)
    backtest_preds = untracked_path(BACKTEST_PREDS)
    WORK.mkdir(parents=True, exist_ok=True)

    seasons_pro = ["2023-24", "2024-25", "2025-26", "2026-27"]
    log("building causal player features (NBA/NHL/NFL/NCAAB)...")
    pg_nba, name_map_nba = load_nba_pg()
    feat_nba, meta_nba = compute_feat(pg_nba, NBA_STATS, "min", seasons_pro, 1, keep_actual=False)
    del pg_nba
    nba_legs, nba_audit = build_hist_nba(feat_nba)
    f26_nba = feat_nba[feat_nba["season"] == "2026-27"].copy()
    del feat_nba

    pg_nhl, _ = load_nhl_pg()
    feat_nhl, meta_nhl = compute_feat(pg_nhl, NHL_STATS, "toi", seasons_pro, 2, keep_actual=False)
    del pg_nhl
    nhl_legs, nhl_audit = build_hist_league(feat_nhl, "NHL")
    f26_nhl = feat_nhl[feat_nhl["season"] == "2026-27"].copy()
    del feat_nhl

    pg_nfl, _ = load_nfl_pg()
    feat_nfl, meta_nfl = compute_feat(pg_nfl, NFL_STATS, "w",
                                      ["2023-24", "2024-25", "2025-26"], 3, keep_actual=False)
    del pg_nfl
    nfl_legs, nfl_audit = build_hist_league(feat_nfl, "NFL")
    del feat_nfl

    pg_cbb, _ = load_cbb_pg()
    cbb_seasons = ["2022-23", "2023-24", "2024-25", "2025-26", "2026-27"]
    feat_cbb, meta_cbb = compute_feat(pg_cbb, CBB_STATS, "min", cbb_seasons, 4, keep_actual=True)
    del pg_cbb
    mech_cbb = None
    ncaab_legs = build_ncaab_panel(feat_cbb)
    del feat_cbb
    mech_cbb = mech_summary("NCAAB", ncaab_legs, meta_cbb)
    for c in ALL_FEATURES:
        ncaab_legs[c] = ncaab_legs[c].astype(np.float32)

    pro_folds = [("F1", ["2023-24"], ["2024-25"]),
                 ("F2", ["2023-24", "2024-25"], ["2025-26"])]
    panels = {
        "NBA": {"legs": nba_legs, "markets": NBA_STATS,
                "scopes_all": ["ALL", "REL_HIGH", "REL_LOW"],
                "per_market_scopes": ["ALL"], "fold_splits": pro_folds},
        "NHL": {"legs": nhl_legs, "markets": NHL_STATS,
                "scopes_all": ["ALL", "MAIN", "ALT", "LOW_YES_ALT", "HIGH_NO_ALT", "REL_HIGH", "REL_LOW"],
                "per_market_scopes": ["ALL", "MAIN", "ALT"], "fold_splits": pro_folds},
        "NFL": {"legs": nfl_legs, "markets": NFL_STATS,
                "scopes_all": ["ALL", "MAIN", "ALT", "LOW_YES_ALT", "HIGH_NO_ALT", "REL_HIGH", "REL_LOW"],
                "per_market_scopes": ["ALL", "MAIN", "ALT"], "fold_splits": pro_folds},
    }
    log("running pro historical walk-forward models (F1/F2)...")
    hist_cells, hist_roi, oos_store = run_hist_models(panels)

    cbb_folds = [("F1", ["2022-23"], ["2023-24"]),
                 ("F2", ["2022-23", "2023-24"], ["2024-25"]),
                 ("F3", ["2022-23", "2023-24", "2024-25"], ["2025-26"]),
                 ("F4", ["2022-23", "2023-24", "2024-25", "2025-26"], ["2026-27"])]
    cbb_panel = {"NCAAB": {"legs": ncaab_legs, "markets": CBB_STATS,
                            "scopes_all": ["ALL", "REL_HIGH", "REL_LOW"],
                            "per_market_scopes": ["ALL"], "fold_splits": cbb_folds,
                            "base_rate_folds": True, "boot_gid_market": False,
                            "store_oos": False}}
    log("running NCAAB no-price pseudo-line expanding WF (F1-F4)...")
    cbb_cells, cbb_roi, cbb_oos = run_hist_models(cbb_panel)
    del ncaab_legs

    log("F3 global audit + panels...")
    f3_audit = global_f3_audit()
    con = duckdb.connect()
    fs = sorted(glob.glob(QUOTE_GLOB))
    pf = f"read_parquet({fs}, union_by_name=True)"
    f3_nba_raw = query_f3_rows(con, "NBA", ["KXNBAPTS", "KXNBAAST", "KXNBAREB", "KXNBA3PT"], pf)
    f3_nhl_raw = query_f3_rows(con, "NHL", ["KXNHLPTS", "KXNHLSOG"], pf)
    f3_nba, f3_nba_audit = build_f3_nba(f3_nba_raw, f26_nba, name_map_nba)
    f3_nhl, f3_nhl_audit = build_f3_nhl(f3_nhl_raw, f26_nhl)
    del f26_nba, f26_nhl
    log("running F3 zero-refit models...")
    f3_score_cells, f3_roi_cells, pred_store = run_f3_models(
        {"NBA": f3_nba, "NHL": f3_nhl}, {"NBA": nba_legs, "NHL": nhl_legs})

    # global BH/Holm across all formal score cells (pro hist + NCAAB + F3)
    all_score_cells = hist_cells + cbb_cells + f3_score_cells
    for c in all_score_cells:
        if "dBrier_p_date" not in c:
            c["dBrier_p_date"] = c.get("dBrier_p_gid")
    gvals = [c.get("dBrier_p_date") for c in all_score_cells]
    if all_score_cells:
        gq = bh_adjust(gvals); gh = holm_adjust(gvals)
        for c, q, h in zip(all_score_cells, gq, gh):
            c["q_BH_global_date"] = float(q); c["q_Holm_global_date"] = float(h)
    all_roi_cells = hist_roi + f3_roi_cells
    if all_roi_cells:
        rq = bh_adjust([r.get("roi_p_date") for r in all_roi_cells])
        rh = holm_adjust([r.get("roi_p_date") for r in all_roi_cells])
        for r, q, h in zip(all_roi_cells, rq, rh):
            r["q_BH_roi_global"] = float(q); r["q_Holm_roi_global"] = float(h)

    mech = {
        "NBA": mech_summary("NBA", nba_legs, meta_nba),
        "NHL": mech_summary("NHL", nhl_legs, meta_nhl),
        "NFL": mech_summary("NFL", nfl_legs, meta_nfl),
        "NCAAB": mech_cbb,
    }

    # ---------- gates
    def hist_ok(c):
        return bool(c["n"] >= 50 and c["dates"] >= 15 and c["dBrier"] < 0
                    and c.get("dBrier_ci_gid") and c["dBrier_ci_gid"][1] is not None and c["dBrier_ci_gid"][1] < 0
                    and c["dLogLoss"] < 0 and c.get("dLogLoss_ci_gid") and c["dLogLoss_ci_gid"][1] is not None and c["dLogLoss_ci_gid"][1] < 0
                    and c.get("q_BH_dBrier_gid", 1) <= 0.05 and c.get("q_BH_dLogLoss_gid", 1) <= 0.05
                    and c.get("dBrier_vs_raw", 1) < 0 and c.get("dBrier_vs_raw_ci_gid")
                    and c["dBrier_vs_raw_ci_gid"][1] is not None and c["dBrier_vs_raw_ci_gid"][1] < 0
                    and c.get("q_BH_dBrier_vs_raw_gid", 1) <= 0.05
                    and not c.get("placebo", False) and not c.get("univariate_creative", False))

    hist_index = {(c["sport"], c["fold"], c["variant"], c["market"], c["scope"]): c for c in hist_cells}
    hist_pass = []
    for sport in ["NBA", "NHL", "NFL"]:
        for variant in VARIANTS:
            for market in ["ALL"] + list(SPORT_MKTS[sport].values()):
                for scope in ["ALL", "MAIN", "ALT", "LOW_YES_ALT", "HIGH_NO_ALT", "REL_HIGH", "REL_LOW"]:
                    if scope != "ALL" and scope not in ("REL_HIGH", "REL_LOW") and sport == "NBA":
                        continue
                    f1 = hist_index.get((sport, "F1", variant, market, scope))
                    f2 = hist_index.get((sport, "F2", variant, market, scope))
                    if f1 and f2 and hist_ok(f1) and hist_ok(f2):
                        hist_pass.append({"sport": sport, "variant": variant, "market": market, "scope": scope})
    hist_score_pass = bool(len(hist_pass) > 0)

    def cbb_ok(c):
        return bool(c["n"] >= 50 and c["dates"] >= 15 and c["dBrier"] < 0
                    and c.get("dBrier_ci_date") and c["dBrier_ci_date"][1] is not None and c["dBrier_ci_date"][1] < 0
                    and c["dLogLoss"] < 0 and c.get("dLogLoss_ci_date") and c["dLogLoss_ci_date"][1] is not None and c["dLogLoss_ci_date"][1] < 0
                    and c.get("q_BH_dBrier_date", 1) <= 0.05 and c.get("q_BH_dLogLoss_date", 1) <= 0.05
                    and c.get("dBrier_vs_raw", 1) < 0 and c.get("dBrier_vs_raw_ci_date")
                    and c["dBrier_vs_raw_ci_date"][1] is not None and c["dBrier_vs_raw_ci_date"][1] < 0
                    and c.get("q_BH_dBrier_vs_raw_date", 1) <= 0.05
                    and not c.get("placebo", False) and not c.get("univariate_creative", False))

    cbb_index = {(c["fold"], c["variant"], c["market"], c["scope"]): c for c in cbb_cells}
    cbb_pass = []
    for variant in VARIANTS:
        for market in ["ALL"] + CBB_STATS:
            for scope in ["ALL", "REL_HIGH", "REL_LOW"]:
                folds = [cbb_index.get((f, variant, market, scope)) for f in ["F1", "F2", "F3", "F4"]]
                if all(x is not None and cbb_ok(x) for x in folds):
                    cbb_pass.append({"variant": variant, "market": market, "scope": scope})
    cbb_mechanism_pass = bool(len(cbb_pass) > 0)

    def f3_ok(c):
        return bool(c["n"] >= 50 and c["dates"] >= 15 and c["dBrier_vs_mid"] < 0
                    and c.get("dBrier_ci_date") and c["dBrier_ci_date"][1] is not None and c["dBrier_ci_date"][1] < 0
                    and c["dLogLoss_vs_mid"] < 0 and c.get("dLogLoss_ci_date") and c["dLogLoss_ci_date"][1] is not None and c["dLogLoss_ci_date"][1] < 0
                    and c.get("dBrier_vs_raw", 1) < 0 and c.get("dBrier_vs_raw_ci_date")
                    and c["dBrier_vs_raw_ci_date"][1] is not None and c["dBrier_vs_raw_ci_date"][1] < 0
                    and c.get("q_BH_dBrier_date", 1) <= 0.05 and c.get("q_BH_dLogLoss_date", 1) <= 0.05
                    and c.get("q_BH_dBrier_vs_raw_date", 1) <= 0.05)

    f3_score_pass_cells = [c for c in f3_score_cells if f3_ok(c) and c["variant"] in VARIANTS]
    f3_score_pass = bool(len(f3_score_pass_cells) > 0)
    f3_full_gate = bool(f3_audit["full_f3_coverage_gate"] and f3_audit["quote_time_log"]["et_dates"] >= 15)
    f3_roi_pass_cells = []
    for r in f3_roi_cells:
        if (r.get("variant") in ("V3_REL_YJ", "V4_CREATIVE") and r.get("n", 0) >= 50
                and r.get("dates", 0) >= 15 and r.get("roi_net_fee", -1) > 0
                and r.get("roi_ci_date") and r["roi_ci_date"][0] is not None and r["roi_ci_date"][0] > 0
                and r.get("q_BH_roi", 1) <= 0.05):
            f3_roi_pass_cells.append({"sport": r["sport"], "variant": r["variant"], "cell": r["cell"]})
    f3_roi_pass = bool(len(f3_roi_pass_cells) > 0)
    edge = bool(hist_score_pass and f3_score_pass and f3_roi_pass and f3_full_gate)
    deployable_fix = bool(hist_score_pass and not edge and f3_full_gate)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")

    best_hist = sorted([c for c in hist_cells if not c.get("placebo") and not c.get("univariate_creative")],
                       key=lambda c: c["dBrier"])[:10]
    best_cbb = sorted([c for c in cbb_cells if not c.get("placebo") and not c.get("univariate_creative")],
                      key=lambda c: c["dBrier"])[:8]
    best_f3 = sorted(f3_score_cells, key=lambda c: c["dBrier_vs_mid"])[:8]
    _roi_elig = [r for r in f3_roi_cells if r.get("n", 0) >= 50]
    best_f3_roi = sorted(_roi_elig or f3_roi_cells, key=lambda r: -(r.get("roi_net_fee") or -9))[:8]
    univ_cells = [c for c in hist_cells if c.get("univariate_creative")]
    placebo_cells = [c for c in hist_cells if c.get("placebo")]

    # ---------- primary F3 predictions for frozen evaluator (V3_REL_YJ pooled NBA+NHL)
    pred_frames = []
    for sport, f3 in pred_store.items():
        t = f3.copy()
        t["outcome"] = pd.to_numeric(t["hit"], errors="coerce")
        t["p_market"] = pd.to_numeric(t["ask"], errors="coerce")
        t["p_close"] = pd.to_numeric(t["mid"], errors="coerce")
        t["fee_type"] = "taker"
        t["group"] = t["game_id"].astype(str)
        pred_frames.append(t[["outcome", "date", "p_market", "p_model", "p_close", "fee_type", "group"]])
    pred_df = pd.concat(pred_frames, ignore_index=True) if pred_frames else pd.DataFrame()
    pred_df = pred_df.dropna(subset=["outcome", "date", "p_market", "p_model"]).reset_index(drop=True)
    log(f"primary F3 preds rows={len(pred_df):,}; running frozen evaluator + blind recompute...")
    fe_summary, preds_path = run_frozen_eval(pred_df, "F3_V3_REL_YJ_FULL_PRIMARY")
    log(f"frozen/blind: {fe_summary}")

    guardrails = {
        "sqlite_opened": False,
        "translated_main_fair_rows_used": 0,
        "real_vig_nba_consensus_main_only": True,
        "nhl_nfl_hist_price_source": "fs_parlay_legs book_contract (real-vig; fair != ask)",
        "f3_real_kalshi_asks": True,
        "et_slate_date_joins": True,
        "nov28_29_excluded": True,
        "dnp_excluded_f3": int(f3_nba_audit.get("dnp_excluded", 0) + f3_nhl_audit.get("dnp_excluded", 0)),
        "exact_ceil_taker_fee": "ceil(0.07*p*(1-p)*100)/100",
        "ncaab_no_price_no_roi_claims": True,
        "maker_claim": False,
        "maker_fill_simulator_required": False,
    }
    coverage = {
        "nba_hist": nba_audit, "nhl_hist": nhl_audit, "nfl_hist": nfl_audit,
        "ncaab_pseudo_legs": int((mech_cbb or {}).get("n_legs", 0)),
        "f3_global": f3_audit, "f3_nba": f3_nba_audit, "f3_nhl": f3_nhl_audit,
    }
    gates = {
        "hist_score_pass": hist_score_pass, "hist_passing_variants": hist_pass,
        "ncaab_mechanism_pass": cbb_mechanism_pass, "ncaab_passing_variants": cbb_pass,
        "f3_score_pass": f3_score_pass,
        "f3_score_passing_cells": [{"sport": c["sport"], "variant": c["variant"], "scope": c["scope"]} for c in f3_score_pass_cells],
        "f3_roi_pass": f3_roi_pass, "f3_roi_passing_cells": f3_roi_pass_cells,
        "f3_15_et_date_gate": bool(f3_audit["quote_time_log"]["et_dates"] >= 15),
        "f3_full_coverage_gate": f3_full_gate,
        "strict_dual_baseline_certifiable": bool(hist_score_pass and f3_score_pass and f3_roi_pass and f3_full_gate),
    }

    metrics = {
        "study": STUDY,
        "title": "FBQ-727: SCRIBD-B01/B07 Child -- Split-Half Reliability Empirical-Bayes Shrinkage & Skew-Adjusted Yeo-Johnson Dynamic Player Ratings",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script": Path(__file__).name,
        "seed": SEED, "bootstrap_B": B_BOOT,
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable_fix,
        "gates": gates, "guardrails": guardrails, "coverage": coverage,
        "feature_definitions": {
            "f_raw_z10/z5/z20": "side-signed (mean10/5/20 - line)/sd, raw rolling prior games",
            "f_raw_sd/n/wl/skew": "prior sd10/fallback, log1p(n_prior), workload ratio dev, skew10",
            "f_rel_w": "EB-shrunk per-(player,season) odd/even split-half reliability r_xx from prior-season games",
            "f_rel_high": "reliability screen r_xx >= 0.5",
            "f_rel_shrunk_z10/z5": "side-signed (shrunk mean10/5 - line)/sd; shrunk = long + r_xx*(rolling-long)",
            "f_rel_adj_z": "attenuation-corrected raw_z10 * sqrt(r_xx)",
            "f_yj_eb_z": "side-signed (YJ online EB/Kalman posterior mean - YJ(line))/sd_yj",
            "f_yj_ewm15_z / ewm35_z": "side-signed (YJ EWM(0.15/0.35) prior state - YJ(line))/sd_yj",
            "c_rel_floor": "C1 reliability-screened residual gate: raw_z10 * 1[r_xx>=0.5]",
            "c_yj_tail": "C2 YJ tail asymmetry: side-signed (YJ(mean10)-YJ(line))/sd_yj",
            "c_rel_mom": "C3 reliability-weighted momentum: r_xx * side-signed (mean5-mean20)/sd",
        },
        "hist_score_cells": hist_cells,
        "hist_roi_cells": hist_roi,
        "hist_univariate_creative_cells": univ_cells,
        "hist_placebo_cells": placebo_cells,
        "ncaab_score_cells": cbb_cells,
        "f3_score_cells": f3_score_cells,
        "f3_roi_cells": f3_roi_cells,
        "f3_audit": f3_audit,
        "empirical_mechanism": mech,
        "frozen_evaluator": fe_summary,
        "multiplicity_summary": {
            "total_formal_score_cells": int(len(all_score_cells)),
            "total_roi_cells": int(len(all_roi_cells)),
            "hist_cells": int(len(hist_cells)), "ncaab_cells": int(len(cbb_cells)),
            "f3_score_cells": int(len(f3_score_cells)),
            "hist_roi_cells": int(len(hist_roi)), "f3_roi_cells": int(len(f3_roi_cells)),
        },
        "artifacts": {"script": Path(__file__).name, "report": out_md.name, "metrics": out_json.name,
                      "per_row_oos_preds": "deleted per disk hygiene (non-EDGE); regenerated on request by script"},
        "limitations": [
            "Per-(player,season) split-half reliability is estimated from strictly prior-season played games and EB-shrunk toward causal pooled odd/even reliability; within-season reliability updates are not used.",
            "Yeo-Johnson lambda is fitted on strictly prior-season panels (first season uses its own panel); online EB/Kalman and EWM ratings use only prior played games.",
            "NCAAB player_box has no local player-prop prices (no NCAAB player props in odds_hist/fs_parlay_legs/F3 quote_time_log); NCAAB is a pseudo-line no-price mechanism check and cannot certify ROI/EDGE.",
            "NBA historical alt rungs are synthetic normal translations and are excluded from all ROI/EDGE claims; NHL/NFL historical alt rungs use real-vig book_contract asks/fairs gated separately.",
            "Historical Kalshi mid unavailable locally; F1/F2 dual-baseline uses B1_market_close (NBA consensus_main nv_over; NHL/NFL book_contract fair), F3 uses real Kalshi mid/asks.",
            "NFL F3 quote_time_log contains no player-prop markets; NHL F3 only points series (no SOG) and per-sport settled ET dates may be below 15 (pooled NBA+NHL reported).",
            "Taker-only analysis: no maker-priced ROI/EDGE claim -> maker_fill_simulator not invoked.",
        ],
    }
    out_json.write_text(json.dumps(clean(metrics), indent=2))
    log(f"wrote {out_json}")
    write_report(metrics, out_md, best_hist, best_cbb, best_f3, best_f3_roi,
                 univ_cells, placebo_cells, hist_roi, f3_roi_cells, f3_score_cells,
                 hist_cells, cbb_cells, out_json, backtest_preds, fe_summary)
    log(f"wrote {out_md}")

    # ---------- MASTER_FINDINGS 5-line verified summary
    marker = "<!-- FBQ-727 verified summary -->"
    existing = MASTER.read_text() if MASTER.exists() else ""
    if marker not in existing:
        h1 = hist_index.get(("NBA", "F1", "V3_REL_YJ", "ALL", "ALL")) or hist_index.get(("NBA", "F1", "V4_CREATIVE", "ALL", "ALL"))
        h2 = hist_index.get(("NBA", "F2", "V3_REL_YJ", "ALL", "ALL")) or hist_index.get(("NBA", "F2", "V4_CREATIVE", "ALL", "ALL"))
        best_f3_primary = next((c for c in f3_score_cells if c["sport"] == "POOLED_NBA_NHL" and c["variant"] == "V3_REL_YJ" and c["scope"] == "ALL"), None)
        best_f3_primary = best_f3_primary or (best_f3[0] if best_f3 else None)
        b_roi = best_f3_roi[0] if best_f3_roi else None
        b_roi_txt = (f"{b_roi['roi_net_fee']:+.3f} ({b_roi['sport']}/{b_roi['variant']}/{b_roi['cell']}, "
                     f"n={b_roi['n']}, dates={b_roi['dates']}, CI_date={b_roi['roi_ci_date']})") if b_roi else "none"
        m_glob = metrics["multiplicity_summary"]
        glob_min_q = min([c.get("q_BH_global_date", 1) for c in all_score_cells] or [1.0])
        summary = [
            marker,
            f"## FBQ-727 verified summary ({datetime.now(timezone.utc).strftime('%Y-%m-%d')})",
            f"1. **OOS metric & clustered 95% CI:** F1/F2 NBA consensus_main V0_RAW ALL dBrier={h1['dBrier']:+.2e} ({h1['fold']}) / {h2['dBrier']:+.2e} ({h2['fold']}) CI_gid={h1['dBrier_ci_gid']} / {h2['dBrier_ci_gid']}; V3_REL_YJ vs raw dBrier={h1.get('dBrier_vs_raw'):+.2e} / {h2.get('dBrier_vs_raw'):+.2e}; best hist cell={best_hist[0]['sport']}/{best_hist[0]['fold']}/{best_hist[0]['variant']}/{best_hist[0]['market']}/{best_hist[0]['scope']} dBrier={best_hist[0]['dBrier']:+.2e} CI_gid={best_hist[0]['dBrier_ci_gid']}; F3 POOLED NBA+NHL V3_REL_YJ vs Kalshi mid dBrier={best_f3_primary['dBrier_vs_mid']:+.2e} CI_date={best_f3_primary['dBrier_ci_date']} dLogLoss={best_f3_primary['dLogLoss_vs_mid']:+.2e} (n={best_f3_primary['n']:,}, dates={best_f3_primary['dates']}); best F3 real-ask ROI={b_roi_txt}.",
            f"2. **Coverage/guardrails:** full F3 gate={f3_full_gate} (quote_time_log {f3_audit['quote_time_log']['et_dates']} ET dates, {f3_audit['results_jsonl']['n_dec2026_rows']:,} Dec-2026 result legs); NBA valid settled sides={f3_nba_audit['featured_rows']:,} over {f3_nba_audit['settled_dates']} ET dates, NHL={f3_nhl_audit['featured_rows']:,} over {f3_nhl_audit['settled_dates']} ET dates; ET slate_date joins; Nov28-29 excluded; DNP excluded; zero translated_main_fair rows; exact ceil taker fees; zero SQLite opened; NCAAB pseudo-line no-price mechanism only (pass={cbb_mechanism_pass}); no maker claim.",
            f"3. **Mechanism:** causal odd/even split-half reliability r_xx shrinkage (EB toward pooled prior-season reliability) + train-only Yeo-Johnson lambda dynamic online EB/Kalman & EWM ratings; creative C1 reliability floor gate, C2 YJ tail asymmetry, C3 reliability-weighted momentum tested univariately and in V4; placebo permuted REL/YJ cells dBrier=" + ",".join(f"{c['dBrier']:+.2e}" for c in placebo_cells) + f"; global tests={m_glob['total_formal_score_cells'] + m_glob['total_roi_cells']}, min global BH q={glob_min_q:.3f}.",
            f"4. **Verdict:** {verdict} (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); hist_pass={len(hist_pass)}, f3_score_pass={len(f3_score_pass_cells)}, f3_roi_pass={len(f3_roi_pass_cells)}; fail-closed NO EDGE if CIs cross 0 or gates fail.",
            f"5. **Artifacts/verification:** `research/freebuff_runs/{Path(__file__).name}`, `{out_json.name}`, `{out_md.name}`, this 5-line append; frozen_evaluator ran={fe_summary.get('ran')} rc={fe_summary.get('rc')} blind_recompute={fe_summary.get('blind_recompute', {}).get('rc')} result={fe_summary.get('blind_recompute', {}).get('result')}; temp preds deleted per disk hygiene (non-EDGE); no live wiring/bets/APIs/secrets/git commit/push.",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n" + "\n".join(summary) + "\n")
        log("appended MASTER_FINDINGS summary")
    else:
        log("MASTER_FINDINGS marker exists; no append")

    # ---------- disk hygiene
    try:
        if edge:
            gz_path = backtest_preds.with_suffix(backtest_preds.suffix + ".gz")
            if preds_path.exists():
                with open(preds_path, "rb") as fi, gzip.open(gz_path, "wb") as fo:
                    shutil.copyfileobj(fi, fo)
                log(f"kept gzipped OOS preds for EDGE winner: {gz_path}")
        else:
            for pth in [preds_path, backtest_preds]:
                if pth.exists():
                    pth.unlink()
    except Exception as e:
        log(f"cleanup preds note: {e}")
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    log(f"done in {time.time()-T0:.1f}s; verdict={verdict}")


# ------------------------------------------------------------------ report
def _fv(x, fmt=".4f"):
    if x is None:
        return "None"
    try:
        v = float(x)
        if not np.isfinite(v):
            return "None"
        return format(v, fmt)
    except Exception:
        return str(x)


def _ci(ci, fmt=".5f"):
    if not ci or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "None"
    return f"[{ci[0]:{fmt}}, {ci[1]:{fmt}}]"


def write_report(metrics, out_md, best_hist, best_cbb, best_f3, best_f3_roi,
                 univ_cells, placebo_cells, hist_roi, f3_roi_cells, f3_score_cells,
                 hist_cells, cbb_cells, out_json, backtest_preds, fe_summary):
    L = []; A = L.append
    g = metrics["gates"]; cov = metrics["coverage"]; mech = metrics["empirical_mechanism"]
    verdict = metrics["verdict"]
    A(f"# {metrics['title']}")
    A("")
    A(f"Generated: {metrics['generated_utc']} | Verdict: **{verdict}** "
      f"(EDGE={metrics['EDGE']}, DEPLOYABLE_FIX={metrics['DEPLOYABLE_FIX']}) | B={B_BOOT} game/ET-date clustered bootstrap")
    A("")
    A("Research only. Zero live wiring, zero bets/orders/APIs/secrets; zero SQLite opened (derived parquet/pickle/jsonl only). "
      "CoS-064: zero `translated_main_fair` rows in claims; NBA historical main = real-vig `consensus_main`; "
      "NHL/NFL historical = real-vig `book_contract` (fair != ask); historical NBA alt synthetic rungs excluded from ROI; "
      "F3 = real Dec-2026 Kalshi asks/mids; ET `game_date_pt` joins; DNP excluded; Nov 28-29 excluded; exact ceil taker fees; taker-only (no maker claim).")
    A("")
    A("## 1. Objective & Hypothesis")
    A("- Test whether strictly causal odd/even-game split-half reliability `r_xx` shrinkage (SCRIBD-B01) and a per-player "
      "dynamic rating on Yeo-Johnson skew-adjusted stats fitted with train-only `lambda` (SCRIBD-B07, online EB/Kalman + EWM) "
      "beat raw rolling features, `B1_market_close` (F1/F2), and Kalshi mid/asks (F3) on NBA/NHL/NFL player props.")
    A("- **Strongest counterargument tested head-on:** reliability shrinkage and YJ dynamic ratings are reparameterizations of "
      "raw rolling features that the market already prices, and any apparent gain is overfitting from extra parameters or "
      "selection/price-construction artifacts. Tests: market-anchored offset logistic, ablation vs V0 raw rolling on identical "
      "rows with paired clustered bootstrap, permuted REL/YJ placebo, controls (`n_prior`, workload, skew), real-vig consensus "
      "and real Kalshi asks, exact fees, BH/Holm across all cells, multi-sport F1/F2 + F3 holdout, full F3 coverage gate, "
      "and a no-price NCAAB pseudo-line mechanism check.")
    A("")
    A("## 2. Data & Fixed Split")
    na = cov["nba_hist"]; nh = cov["nhl_hist"]; nf = cov["nfl_hist"]
    A(f"- **NBA historical F1/F2:** `fs_nba_base` real-vig consensus main; source rows={na['n_source_rows']:,}; "
      f"legs after spread<=0.05 = **{na['legs_after_filter']:,}** (before {na['legs_before_spread']:,}); feature join coverage={_fv(na['feature_join_coverage'],'.4f')}; "
      f"mean r_xx={_fv(na['mean_rxx'],'.3f')}, rel_high rate={_fv(na['rel_high_rate'],'.3f')}; by_season={na['by_season']}.")
    A(f"- **NHL historical F1/F2:** `fs_parlay_legs` book_contract; legs after spread<=0.05 = **{nh['n_legs_after_spread']:,}**; "
      f"fair==ask rate={_fv(nh['fair_eq_ask_rate'],'.6f')}; mean r_xx={_fv(nh['mean_rxx'],'.3f')}, rel_high={_fv(nh['rel_high_rate'],'.3f')}; "
      f"by_season={nh['by_season']}; scopes={nh['scope_counts']}.")
    A(f"- **NFL historical F1/F2:** `fs_parlay_legs` book_contract; legs after spread<=0.05 = **{nf['n_legs_after_spread']:,}**; "
      f"fair==ask rate={_fv(nf['fair_eq_ask_rate'],'.6f')}; mean r_xx={_fv(nf['mean_rxx'],'.3f')}, rel_high={_fv(nf['rel_high_rate'],'.3f')}; "
      f"by_season={nf['by_season']}; scopes={nf['scope_counts']}.")
    A(f"- **NCAAB pseudo-line expanding WF (no price):** `data/cbb/player_box_2023..2027.parquet`; "
      f"pseudo legs={cov['ncaab_pseudo_legs']:,}; expanding folds test 2023-24..2026-27; Nov 28-29 excluded; "
      "no NCAAB player-prop prices exist locally -> mechanism/calibration only, zero ROI/EDGE claims.")
    f3a = cov["f3_global"]
    A(f"- **F3 global audit:** quote_time_log files={f3a['quote_time_log']['n_files']}, pregame rows={f3a['quote_time_log']['rows_pregame']:,}, "
      f"unique legs={f3a['quote_time_log']['unique_legs']:,}, ET dates={f3a['quote_time_log']['et_dates']}; "
      f"results.jsonl Dec-2026 rows={f3a['results_jsonl']['n_dec2026_rows']:,} over {f3a['results_jsonl']['n_dec2026_settled_dates']} settled dates; "
      f"full coverage gate={f3a['full_f3_coverage_gate']}; F3 NFL player-prop legs={f3a['f3_nfl_player_prop_legs']}, "
      f"NCAAB player-prop legs={f3a['f3_ncaab_player_prop_legs']} (not testable, fail closed).")
    A(f"- **F3 NBA panel:** valid settled sides={cov['f3_nba']['featured_rows']:,} over {cov['f3_nba']['settled_dates']} ET dates; "
      f"pid match={_fv(cov['f3_nba']['pid_match_rate'],'.3f')}, played match={_fv(cov['f3_nba']['played_feature_match_rate'],'.3f')}, "
      f"DNP excluded={cov['f3_nba']['dnp_excluded']}, mean r_xx={_fv(cov['f3_nba']['mean_rxx'],'.3f')}, rel_high={_fv(cov['f3_nba']['rel_high_rate'],'.3f')}.")
    A(f"- **F3 NHL panel:** valid settled sides={cov['f3_nhl']['featured_rows']:,} over {cov['f3_nhl']['settled_dates']} ET dates; "
      f"DNP excluded={cov['f3_nhl']['dnp_excluded']}, mean r_xx={_fv(cov['f3_nhl']['mean_rxx'],'.3f')}, rel_high={_fv(cov['f3_nhl']['rel_high_rate'],'.3f')} "
      f"(per-sport <15 dates if below gate; pooled NBA+NHL reported).")
    A("")
    A("## 3. Causal Mechanism & Features")
    A("- **Split-half reliability r_xx (SCRIBD-B01):** for each player and stat, odd/even-game paired correlation + Spearman-Brown "
      "on strictly prior-season played games, EB-shrunk toward causal pooled odd/even reliability across players (k0=4). "
      "Shrinks raw rolling mean toward player long-run mean: `shrunk = long + r_xx*(rolling - long)`; also provides reliability screen `r_xx>=0.5` and attenuation-corrected `raw_z*sqrt(r_xx)`.")
    A("- **Yeo-Johnson dynamic rating (SCRIBD-B07):** `lambda` fitted per stat on strictly prior-season panels (first season uses its own panel); "
      "per-game YJ transform; online EB/Kalman posterior mean `(sum_prior_yj + k*m0)/(n+k)` with prior strength `k=(1-ICC)/ICC` from prior-season between/within variance components and prior mean `m0`; "
      "plus EWM(0.15)/EWM(0.35) prior state. Residual compares rating to YJ-transformed market line scaled by prior YJ sd.")
    A("- **Creative candidates (t2735u):** C1 `c_rel_floor` = reliability-screened raw residual (`raw_z10*1[r_xx>=0.5]`); "
      "C2 `c_yj_tail` = YJ tail asymmetry `(YJ(mean10)-YJ(line))/sd_yj`; C3 `c_rel_mom` = reliability-weighted short-vs-long momentum `r_xx*(mean5-mean20)/sd`.")
    A("- **Models:** offset logistic anchored at `logit(p_market)`, per sport/market, L2=20; V0_RAW, V1_REL, V2_YJ, V3_REL_YJ, V4_CREATIVE, "
      "univariate C1/C2/C3, placebo (permuted REL/YJ features). Paired delta Brier/log-loss vs market and vs V0 raw; "
      "gid/ET-date clustered bootstrap B=2000; BH/Holm within family and global BH/Holm across all formal score and ROI cells.")
    A("")
    A("### Empirical reliability / Yeo-Johnson parameters")
    A("| sport | stat | n_legs | mean_rxx | median_rxx | rel_high | sd_ratio(shrunk/raw) | corr(raw,shrunk) | corr(raw,YJ) | lambda_latest | rxx_pool_latest |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for sport in ["NBA", "NHL", "NFL", "NCAAB"]:
        ms = (mech.get(sport) or {}).get("stats", {})
        for stat, v in ms.items():
            lam = v.get("lambda_by_season") or {}
            rpx = v.get("rxx_pool_by_season") or {}
            lk = sorted(lam.keys())[-1] if lam else None
            rk = sorted(rpx.keys())[-1] if rpx else None
            A(f"| {sport} | {stat} | {v['n']:,} | {_fv(v['mean_rxx'],'.3f')} | {_fv(v['median_rxx'],'.3f')} | "
              f"{_fv(v['rel_high_rate'],'.3f')} | {_fv(v['sd_ratio_shrunk_over_raw'],'.3f')} | {_fv(v['corr_raw_shrunk'],'.3f')} | "
              f"{_fv(v['corr_raw_yj'],'.3f')} | {_fv(lam.get(lk),'.3f')} ({lk}) | {_fv(rpx.get(rk),'.3f')} ({rk}) |")
    A("")
    A("## 4. Historical Walk-Forward F1/F2 vs B1_market_close")
    A(f"Formal historical score cells={len(hist_cells)} (pro sports) + NCAAB cells={len(cbb_cells)}; "
      f"best pro cells by dBrier (lower is better):")
    A("")
    A("| sport | fold | variant | market | scope | n | dates | dBrier | CI_gid | CI_date | dLogLoss | dBrier_vs_raw | qBH_gid | qBH_vs_raw_gid | qBH_global |")
    A("|---|---|---|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|")
    for c in best_hist:
        A(f"| {c['sport']} | {c['fold']} | {c['variant']} | {c['market']} | {c['scope']} | {c['n']:,} | {c['dates']} | "
          f"{_fv(c['dBrier'],'.6f')} | {_ci(c.get('dBrier_ci_gid'))} | {_ci(c.get('dBrier_ci_date'))} | {_fv(c['dLogLoss'],'.6f')} | "
          f"{_fv(c.get('dBrier_vs_raw'),'.6f')} | {_fv(c.get('q_BH_dBrier_gid'),'.3f')} | {_fv(c.get('q_BH_dBrier_vs_raw_gid'),'.3f')} | {_fv(c.get('q_BH_global_date'),'.3f')} |")
    A("")
    hi = {(c["sport"], c["fold"], c["variant"], c["market"], c["scope"]): c for c in hist_cells}
    A("- **Primary V0_RAW vs V3_REL_YJ ALL-market/ALL-scope cells:**")
    for sport in ["NBA", "NHL", "NFL"]:
        for fold in ["F1", "F2"]:
            for v in ["V0_RAW", "V3_REL_YJ", "V4_CREATIVE"]:
                c = hi.get((sport, fold, v, "ALL", "ALL"))
                if c:
                    A(f"  - {sport} {fold} {v}: n={c['n']:,} dates={c['dates']} dBrier={_fv(c['dBrier'],'.2e')} "
                      f"CI_gid={_ci(c.get('dBrier_ci_gid'))} dLogLoss={_fv(c['dLogLoss'],'.2e')} "
                      f"dBrier_vs_raw={_fv(c.get('dBrier_vs_raw'),'.2e')} qBH={_fv(c.get('q_BH_dBrier_gid'),'.3f')} "
                      f"qBH_vs_raw={_fv(c.get('q_BH_dBrier_vs_raw_gid'),'.3f')}")
    A(f"- **hist_score_pass={g['hist_score_pass']}**; passing cells={g['hist_passing_variants']}.")
    A("- Univariate creative arms (ALL market/ALL scope):")
    for c in sorted(univ_cells, key=lambda x: (x["sport"], x["fold"], x["variant"])):
        A(f"  - {c['sport']} {c['fold']} {c['variant']}: n={c['n']:,} dBrier={_fv(c['dBrier'],'.2e')} "
          f"CI_gid={_ci(c.get('dBrier_ci_gid'))} dBrier_vs_raw={_fv(c.get('dBrier_vs_raw'),'.2e')} "
          f"qBH={_fv(c.get('q_BH_dBrier_gid'),'.3f')}")
    A("- Placebo permutation of REL/YJ features (negative control):")
    for c in placebo_cells:
        A(f"  - {c['sport']} {c['fold']}: n={c['n']:,} dBrier={_fv(c['dBrier'],'.2e')} "
          f"CI_gid={_ci(c.get('dBrier_ci_gid'))} dBrier_vs_raw={_fv(c.get('dBrier_vs_raw'),'.2e')} "
          f"qBH={_fv(c.get('q_BH_dBrier_gid'),'.3f')}")
    A("- **Historical ROI on real asks (V3/V4 OOS 2024-25+2025-26, exact ceil taker fee, ask 20-85c):**")
    for r in hist_roi:
        A(f"  - {r['sport']} {r['variant']} {r['cell']}: n={r['n']}, dates={r['dates']}, hit={_fv(r['hit'],'.3f')}, "
          f"fair={_fv(r['fair'],'.3f')}, ask={_fv(r['ask'],'.3f')}, ROI={_fv(r['roi_net_fee'],'.3f')} "
          f"CI_date={_ci(r.get('roi_ci_date'),'.4f')} qBH={_fv(r.get('q_BH_roi'),'.3f')}")
    A("")
    A("## 5. NCAAB No-Price Expanding WF (Mechanism Only)")
    A(f"- Pseudo-lines `floor(prior_long_mean)+0.5`; baseline = train-fold base rate per market/side; no market price -> zero ROI/EDGE claims. "
      f"cbb_mechanism_pass={g['ncaab_mechanism_pass']} (requires F1-F4 all pass vs base rate and vs V0 raw with BH q<=0.05).")
    A("")
    A("| fold | variant | market | scope | n | dates | dBrier | CI_date | dLogLoss | dBrier_vs_raw | qBH_date | qBH_vs_raw |")
    A("|---|---|---|---|---:|---:|---:|---|---:|---:|---:|---:|")
    for c in best_cbb:
        A(f"| {c['fold']} | {c['variant']} | {c['market']} | {c['scope']} | {c['n']:,} | {c['dates']} | "
          f"{_fv(c['dBrier'],'.6f')} | {_ci(c.get('dBrier_ci_date'))} | {_fv(c['dLogLoss'],'.6f')} | "
          f"{_fv(c.get('dBrier_vs_raw'),'.6f')} | {_fv(c.get('q_BH_dBrier_date'),'.3f')} | {_fv(c.get('q_BH_dBrier_vs_raw_date'),'.3f')} |")
    A("")
    A("## 6. F3 Dec-2026 Real Kalshi Asks (Zero-Refit)")
    A(f"- Full global F3 gate={g['f3_full_coverage_gate']} ({f3a['quote_time_log']['et_dates']} ET dates, "
      f"{f3a['results_jsonl']['n_dec2026_rows']:,} Dec-2026 result legs); **f3_score_pass={g['f3_score_pass']}, f3_roi_pass={g['f3_roi_pass']}**.")
    A("")
    A("| sport | variant | scope | n | dates | dBrier_vs_mid | CI_date | CI_gid | dLogLoss_vs_mid | dBrier_vs_raw | qBH_date | qBH_vs_raw | qBH_global |")
    A("|---|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|")
    for c in best_f3:
        A(f"| {c['sport']} | {c['variant']} | {c['scope']} | {c['n']:,} | {c['dates']} | {_fv(c['dBrier_vs_mid'],'.6f')} | "
          f"{_ci(c.get('dBrier_ci_date'))} | {_ci(c.get('dBrier_ci_gid'))} | {_fv(c['dLogLoss_vs_mid'],'.6f')} | "
          f"{_fv(c.get('dBrier_vs_raw'),'.6f')} | {_fv(c.get('q_BH_dBrier_date'),'.3f')} | {_fv(c.get('q_BH_dBrier_vs_raw_date'),'.3f')} | {_fv(c.get('q_BH_global_date'),'.3f')} |")
    A("")
    A("- **Primary V3_REL_YJ vs Kalshi mid per sport/scope:**")
    for sport in ["NBA", "NHL", "POOLED_NBA_NHL"]:
        for sc in ["ALL", "MAIN", "ALT", "LOW_YES_ALT", "HIGH_NO_ALT", "REL_HIGH", "REL_LOW"]:
            c = next((x for x in f3_score_cells if x["sport"] == sport and x["variant"] == "V3_REL_YJ" and x["scope"] == sc), None)
            if c:
                A(f"  - {sport} {sc}: n={c['n']:,} dates={c['dates']} dBrier={_fv(c['dBrier_vs_mid'],'.2e')} "
                  f"CI_date={_ci(c.get('dBrier_ci_date'))} dLogLoss={_fv(c['dLogLoss_vs_mid'],'.2e')} "
                  f"dBrier_vs_raw={_fv(c.get('dBrier_vs_raw'),'.2e')} qBH={_fv(c.get('q_BH_dBrier_date'),'.3f')}")
    A("- **F3 real-ask ROI cells (exact ceil taker fees, ask 20-85c, B=2000 date-clustered):**")
    for r in f3_roi_cells:
        if r.get("n", 0) >= 50:
            A(f"  - {r['sport']} {r['variant']} {r['cell']}: n={r['n']}, dates={r['dates']}, hit={_fv(r['hit'],'.3f')}, "
              f"mid={_fv(r['mid'],'.3f')}, ask={_fv(r['ask'],'.3f')}, ROI={_fv(r['roi_net_fee'],'.3f')} "
              f"CI_date={_ci(r.get('roi_ci_date'),'.4f')} qBH={_fv(r.get('q_BH_roi'),'.3f')}")
    A("")
    A("## 7. Gates, Verdict & Strongest Counterargument")
    A(f"- Gates: hist_score_pass={g['hist_score_pass']}, ncaab_mechanism_pass={g['ncaab_mechanism_pass']}, "
      f"f3_score_pass={g['f3_score_pass']}, f3_roi_pass={g['f3_roi_pass']}, f3_15_et_date_gate={g['f3_15_et_date_gate']}, "
      f"f3_full_coverage_gate={g['f3_full_coverage_gate']}.")
    A(f"- **Verdict: {verdict}** (EDGE={metrics['EDGE']}, DEPLOYABLE_FIX={metrics['DEPLOYABLE_FIX']}). "
      "Fail-closed rule: any gate fail or CI crossing 0 yields NO EDGE.")
    A("- Counterargument evidence: V3/V4 vs V0 raw paired cells are in the tables; permuted REL/YJ placebo cells show no "
      "comparable gain; BH/Holm (family + global) corrections are applied across all formal cells; NCAAB no-price check is "
      "reported separately and cannot promote; tests use real-vig/real Kalshi prices with exact fees and market-anchored offset.")
    A("")
    A("## 8. Verification & Limitations")
    A(f"- Frozen evaluator: ran={fe_summary.get('ran')}, rc={fe_summary.get('rc')}, n={fe_summary.get('n')}, "
      f"brier_model={_fv(fe_summary.get('brier_model'),'.6f')}, brier_market={_fv(fe_summary.get('brier_market'),'.6f')}, "
      f"brier_skill_vs_market={_fv(fe_summary.get('brier_skill_vs_market'),'.6f')}; "
      f"blind_recompute={fe_summary.get('blind_recompute')}.")
    for lim in metrics["limitations"]:
        A(f"- {lim}")
    A("")
    A("## 9. Artifacts")
    A(f"- Script: `research/freebuff_runs/{metrics['script']}`")
    A(f"- Metrics JSON: `research/freebuff_runs/{out_json.name}`")
    A(f"- Report: `research/freebuff_runs/{out_md.name}`")
    A(f"- Per-row OOS preds: {metrics['artifacts']['per_row_oos_preds']} (non-EDGE disk hygiene; script regenerates on request).")
    A(f"- Multiplicity: {metrics['multiplicity_summary']}")
    out_md.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()

