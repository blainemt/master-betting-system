#!/usr/bin/env python3
"""FBQ-582: NHL Power-Play Unit (PP1) Linemate Goal-Assist-SOG Joint Copula
Conditioned on Opponent Penalty-Minutes/PK% vs Kalshi RFQ Combo Tax & Dabble Stacks.

Research only. Zero live wiring, zero bets/API calls, no credential reads.
All new files stay under research/freebuff_runs/. Intermediate prediction dumps
are deleted after frozen_evaluator + blind_recompute.

CoS-064 guardrails:
  1. NO synthetic-ask ROI: translated_main_fair rows are BANNED. F1/F2 use
     real-vig multi-book sportsbook consensus (fs_nhl_contracts_features:
     over/under decimal odds include vig, market_p is de-vigged fair).
     F3 uses real Kalshi asks from quote_time_log (spread <= 0.05, exact
     ceil taker fee, DNP/unmatched excluded). F3 has KXNHLPTS only for player
     props (KXNHLSOG absent); F3 real pair-combo asks are absent on 15+ dates
     so pair-level F3 taker ROI is NOT claimed (calibration only).
  2. ET slate_date joins everywhere (UTC start -> America/New_York), Nov 28-29
     excluded, full Dec-2026 F3 coverage audited from quote_time_log +
     results.jsonl (15+ ET dates, 23k+ ticker-sides).
  3. ANY maker ROI/EDGE claim uses FBQ-400 maker_fill_simulator.py against
     fbq404_work/shadow_sim.parquet (strict min ask <= L; fill-conditional
     E[y | ask_crosses_bid_pretip], B=2000 gid/date clustered). Raw
     shadow_quotes.db is NOT opened (offloaded).
  4. data/odds_hist.db opened strictly read-only (?mode=ro) for audit only.

Compute: local Python + NumPy + SciPy + pandas + DuckDB; compact JSON/MD out.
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
from numpy.polynomial.legendre import leggauss
from scipy.optimize import minimize_scalar
from scipy.special import stdtr
from scipy.stats import norm, t as tdist

warnings.filterwarnings("ignore")
T0 = time.time()


def log(msg):
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{time.time() - T0:7.1f}s | RSS {rss:.0f}MB] {msg}", flush=True)


ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq582_corr_nhl_pp1_linemate_goal_assist_sog_copula_rfq"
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
TMP_PREDS = os.path.join(HERE, "_fbq582_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq582_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq582_tmp_claim.json")

STUDY = "FBQ-582"
SEED = 5822026
B_BOOT = int(os.environ.get("FBQ582_B", "2000"))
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
STATS = ["points", "sog"]
BANDS = [("ALL", 0.0, 1.0), ("LEG_35_65", 0.35, 0.6500001)]
PRIMARY_BAND = "ALL"
COPULAS = ["gauss", "t", "gumbel", "clayton"]
MARG_COPULAS = ["gauss", "t"]

TEAM_ALIAS = {"WIN": "WPG", "WAS": "WSH", "TB": "TBL", "LA": "LAK",
              "SJ": "SJS", "NJ": "NJD", "ARI": "UTA"}
KALSHI_TEAM_TO_BOX = {"NJ": "NJD", "SJ": "SJS", "TB": "TBL", "LA": "LAK",
                      "WSH": "WSH", "WAS": "WSH", "ARI": "UTA"}
BOX_TO_KALSHI_TEAM = {"NJD": "NJ", "SJS": "SJ", "TBL": "TB", "LAK": "LA",
                      "WSH": "WSH", "UTA": "UTA"}

PF_FEATURES = [
    "toi_prior", "pp_share_prior", "pp_toi_prior", "pp_share_r10", "pp_toi_r10",
    "toi_r10", "point_rate60_prior", "point_rate60_prior3", "goal_rate60_prior",
    "goal_rate60_prior3", "assist_rate60_prior", "assist_rate60_prior3",
    "sog_rate60_prior", "sog_rate60_prior3", "pts60_10", "goal60_10",
    "assist60_10", "sog60_10", "player_rest", "pos_D", "home", "n_prior",
    "opp_pim_prior10", "opp_pk_pct_prior10", "opp_ppg_against_prior10",
    "opp_pp_weak_index",
]

# Gauss-Legendre quadrature nodes for bivariate Gaussian / t copula CDFs
_GL_N = 40
_GL_X, _GL_W = leggauss(_GL_N)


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
    n = len(df)
    out_num = np.zeros(n)
    out_den = np.zeros(n)
    out_cnt = np.zeros(n)
    num_arr = pd.to_numeric(df[num], errors="coerce").to_numpy(float) if isinstance(num, str) else np.asarray(num, float)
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
                "opp_pens": np.nan,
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
            "en_gf", "en_ga", "ppg_for", "ppg_against", "pens", "pull_secs", "opp_pens"]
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
    for c in ["gf", "ga", "sog_f", "sog_a", "cf", "ca", "en_gf", "en_ga",
              "ppg_for", "ppg_against", "pens", "pull_secs", "opp_pens",
              "trail2", "lead2"]:
        team_all[c] = pd.to_numeric(team_all[c], errors="coerce")
    team_all = team_all.sort_values(["team", "start_dt", "gid"]).reset_index(drop=True)
    base = team_all[team_all["season"] == "2023-24"]
    L_pens = float(base["pens"].mean()) if len(base) and base["pens"].notna().any() else 4.0
    L_opp_pens = float(base["opp_pens"].mean()) if len(base) and base["opp_pens"].notna().any() else 4.0
    L_ppga = float(base["ppg_against"].mean()) if len(base) and base["ppg_against"].notna().any() else 0.7
    L_ppgf = float(base["ppg_for"].mean()) if len(base) and base["ppg_for"].notna().any() else 0.7

    def eb(col, W, K, base_val):
        sn, sd, cnt = prior_window_stats(team_all, ["team"], col, None, W)
        return (sn + K * base_val) / (cnt + K)

    team_all["team_pens_prior10"] = eb("pens", 10, 5.0, L_pens)
    team_all["team_opp_pens_prior10"] = eb("opp_pens", 10, 5.0, L_opp_pens)
    team_all["team_ppg_against_prior10"] = eb("ppg_against", 10, 5.0, L_ppga)
    team_all["team_ppg_for_prior10"] = eb("ppg_for", 10, 5.0, L_ppgf)
    team_all["team_pk_pct_prior10"] = np.clip(
        1.0 - team_all["team_ppg_against_prior10"] / team_all["team_pens_prior10"].clip(lower=0.5),
        0.30, 1.0)
    team_all["team_pp_pct_prior10"] = np.clip(
        team_all["team_ppg_for_prior10"] / team_all["team_opp_pens_prior10"].clip(lower=0.5),
        0.0, 0.8)
    mu_p = float(team_all["team_pens_prior10"].mean())
    sd_p = max(float(team_all["team_pens_prior10"].std()), 1e-6)
    mu_k = float(team_all["team_pk_pct_prior10"].mean())
    sd_k = max(float(team_all["team_pk_pct_prior10"].std()), 1e-6)
    team_all["opp_weak_norm_pens"] = (team_all["team_pens_prior10"] - mu_p) / sd_p
    team_all["opp_weak_norm_pk"] = (team_all["team_pk_pct_prior10"] - mu_k) / sd_k
    meta = {
        "team_panel_rows": int(len(team_all)),
        "team_games_rows": int(len(tg)),
        "box_team_rows_added": int(len(add)),
        "team_panel_seasons": {str(k): int(v) for k, v in team_all.groupby("season").size().items()},
        "date_min": str(team_all["slate_date"].min()),
        "date_max": str(team_all["slate_date"].max()),
        "league_constants_2023_24": {"pens": L_pens, "opp_pens": L_opp_pens,
                                     "ppg_against": L_ppga, "ppg_for": L_ppgf,
                                     "mu_pens": mu_p, "sd_pens": sd_p,
                                     "mu_pk": mu_k, "sd_pk": sd_k},
    }
    return team_all, meta


def build_player_panel(box_player, team_all):
    ds_cols = [
        "gid", "pid", "name", "team", "opp", "pos", "home", "date", "start",
        "start_dt", "season", "y_goals", "y_assists", "y_points", "y_sog",
        "cur_toi", "cur_pp_toi", "pp_share", "pp_unit", "cur_shifts",
        "pp_unit_seconds", "ppg", "icf", "iff", "on_cf", "on_ca", "rest",
        "player_rest", "toi_prior", "pp_toi_prior", "pp_share_prior",
        "pp_unit_prior", "toi_prior3", "pp_toi_prior3", "pp_share_prior3",
        "toi_trend", "pp_share_trend", "goal_rate60_prior", "goal_rate60_prior3",
        "assist_rate60_prior", "assist_rate60_prior3", "point_rate60_prior",
        "point_rate60_prior3", "sog_rate60_prior", "sog_rate60_prior3",
        "has_pp_history", "pp_unit_share_prior", "n_prior",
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
    nm_map = {(str(r.gid), str(r.pid)): str(r.name) for r in box_player.itertuples(index=False)
              if str(r.name).strip()}
    blanks = pf["name"].isna() | (pf["name"].astype(str).str.strip() == "")
    if blanks.any():
        pf.loc[blanks, "name"] = [nm_map.get((str(g), str(p)), "")
                                  for g, p in zip(pf.loc[blanks, "gid"], pf.loc[blanks, "pid"])]
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["team"] = pf["team"].map(norm_team)
    pf["opp"] = pf["opp"].map(norm_team)
    pf["slate_date"] = pf["slate_date"].astype(str)
    pf["season"] = pf["season"].astype(str)
    pf["home"] = pd.to_numeric(pf["home"], errors="coerce").fillna(0).astype(int)
    pf["pos_D"] = pd.to_numeric(pf["pos_D"], errors="coerce").fillna(0).astype(int)
    pf["start_dt"] = pd.to_datetime(pf["start_dt"], utc=True, errors="coerce")
    pf = pf.sort_values(["pid", "start_dt", "gid"]).reset_index(drop=True)

    # team opponent penalty / PK% / PP% causal priors
    own_cols = ["gid", "team", "team_pens_prior10", "team_pk_pct_prior10",
                "team_pp_pct_prior10", "team_ppg_against_prior10", "team_ppg_for_prior10"]
    opp_map = {
        "team_pens_prior10": "opp_pim_prior10",
        "team_ppg_against_prior10": "opp_ppg_against_prior10",
        "team_pk_pct_prior10": "opp_pk_pct_prior10",
        "team_ppg_for_prior10": "opp_ppg_for_prior10",
    }
    own = team_all[own_cols].rename(columns={c: "own_" + c for c in own_cols[2:]})
    own = own.drop_duplicates(["gid", "team"])
    opp = team_all[["gid", "team"] + list(opp_map.keys())].rename(
        columns={"team": "opp", **opp_map}).drop_duplicates(["gid", "opp"])
    pf = pf.merge(own, on=["gid", "team"], how="left")
    pf = pf.merge(opp, on=["gid", "opp"], how="left")
    pf["opp_pp_weak_index"] = ((pf["opp_pim_prior10"] - pf["opp_pim_prior10"].mean()) /
                               max(pf["opp_pim_prior10"].std(), 1e-6) -
                               (pf["opp_pk_pct_prior10"] - pf["opp_pk_pct_prior10"].mean()) /
                               max(pf["opp_pk_pct_prior10"].std(), 1e-6))
    pf["opp_pp_weak_index"] = pd.to_numeric(pf["opp_pp_weak_index"], errors="coerce").fillna(0.0)
    pf["opp_pp_weak_index"] = -(
        (pf["opp_pim_prior10"].fillna(pf["opp_pim_prior10"].median()) -
         pf["opp_pim_prior10"].fillna(pf["opp_pim_prior10"].median()).mean()) /
        max(pf["opp_pim_prior10"].fillna(pf["opp_pim_prior10"].median()).std(), 1e-6) +
        (pf["opp_pk_pct_prior10"].fillna(pf["opp_pk_pct_prior10"].median()) -
         pf["opp_pk_pct_prior10"].fillna(pf["opp_pk_pct_prior10"].median()).mean()) /
        max(pf["opp_pk_pct_prior10"].fillna(pf["opp_pk_pct_prior10"].median()).std(), 1e-6))
    # NOTE: weak opponent => many penalties taken & low PK% => high index.
    pf["opp_pp_weak_index"] = -(pf["opp_pp_weak_index"])
    pf["opp_pp_weak_index"] = pd.to_numeric(pf["opp_pp_weak_index"], errors="coerce").fillna(0.0)

    # causal rolling windows for player usage & outcomes
    toi_use = pd.to_numeric(pf["cur_toi"], errors="coerce")
    toi_pr = pd.to_numeric(pf["toi_prior"], errors="coerce")
    toi_use = toi_use.fillna(toi_pr)
    sn, sd, cnt = prior_window_stats(pf, ["pid"], toi_use, None, 10)
    pf["toi_r10"] = np.where(cnt > 0, sn / np.maximum(cnt, 1.0), np.nan)
    toi_use = toi_use.fillna(pf["toi_r10"]).fillna(15.0).clip(0.0, 40.0)
    pf["toi_prior"] = toi_pr.fillna(pf["toi_r10"]).fillna(15.0)

    pps = pd.to_numeric(pf["pp_share"], errors="coerce")
    sn, sd, cnt = prior_window_stats(pf, ["pid"], pps, None, 10)
    pf["pp_share_r10"] = np.where(cnt > 0, sn / np.maximum(cnt, 1.0), np.nan)
    pps_pr = pd.to_numeric(pf["pp_share_prior"], errors="coerce")
    pf["pp_share_prior"] = pps_pr.fillna(pf["pp_share_r10"]).fillna(0.20).clip(0.0, 1.0)

    ppts = pd.to_numeric(pf["cur_pp_toi"], errors="coerce")
    sn, sd, cnt = prior_window_stats(pf, ["pid"], ppts, None, 10)
    pf["pp_toi_r10"] = np.where(cnt > 0, sn / np.maximum(cnt, 1.0), np.nan)
    ppts_pr = pd.to_numeric(pf["pp_toi_prior"], errors="coerce")
    pf["pp_toi_prior"] = ppts_pr.fillna(pf["pp_toi_r10"]).fillna(0.0).clip(0.0, 15.0)

    for src, out, fb in [("y_points", "pts60_10", 1.5), ("y_goals", "goal60_10", 0.8),
                         ("y_assists", "assist60_10", 0.8), ("y_sog", "sog60_10", 7.0)]:
        s, d, c = prior_window_stats(pf, ["pid"], src, toi_use, 10)
        pf[out] = np.where(c > 0, 60.0 * s / np.maximum(d, 1e-6), np.nan)
    for src, out, fb in [("y_points", "point_rate60_prior3", 1.5),
                         ("y_goals", "goal_rate60_prior3", 0.8),
                         ("y_assists", "assist_rate60_prior3", 0.8),
                         ("y_sog", "sog_rate60_prior3", 7.0)]:
        s, d, c = prior_window_stats(pf, ["pid"], src, toi_use, 20)
        pf[out] = np.where(c > 0, 60.0 * s / np.maximum(d, 1e-6), np.nan)

    def fill_col(c, fb):
        if c not in pf.columns:
            pf[c] = np.nan
        v = pd.to_numeric(pf[c], errors="coerce")
        pf[c] = v.fillna(fb)

    fill_col("point_rate60_prior", pf["pts60_10"].fillna(1.5))
    fill_col("goal_rate60_prior", pf["goal60_10"].fillna(0.8))
    fill_col("assist_rate60_prior", pf["assist60_10"].fillna(0.8))
    fill_col("sog_rate60_prior", pf["sog60_10"].fillna(7.0))
    fill_col("point_rate60_prior3", pf["point_rate60_prior3"].fillna(pf["point_rate60_prior"]))
    fill_col("goal_rate60_prior3", pf["goal_rate60_prior3"].fillna(pf["goal_rate60_prior"]))
    fill_col("assist_rate60_prior3", pf["assist_rate60_prior3"].fillna(pf["assist_rate60_prior"]))
    fill_col("sog_rate60_prior3", pf["sog_rate60_prior3"].fillna(pf["sog_rate60_prior"]))
    for c in ["pts60_10", "goal60_10", "assist60_10", "sog60_10", "toi_r10",
              "pp_share_r10", "pp_toi_r10", "opp_pim_prior10", "opp_pk_pct_prior10",
              "opp_ppg_against_prior10"]:
        if c not in pf.columns:
            pf[c] = np.nan
        v = pd.to_numeric(pf[c], errors="coerce")
        med = float(v.median()) if v.notna().any() else 0.0
        pf[c] = v.fillna(med)
    pf["n_prior"] = pf.groupby("pid", sort=False).cumcount().astype(float)
    pf["player_rest"] = pd.to_numeric(pf["player_rest"], errors="coerce")
    if pf["player_rest"].isna().all():
        pf["player_rest"] = 2.0
    pf["player_rest"] = pf["player_rest"].fillna(2.0).clip(0.0, 30.0)
    # PP1 proxy: top-3 skaters per team-game by strictly prior PP TOI
    pf["pp_rank"] = pd.to_numeric(pf["pp_toi_prior"], errors="coerce").fillna(0.0)
    pf["pp_rank"] = pf.groupby(["gid", "team"], sort=False)["pp_rank"].rank(
        ascending=False, method="first")
    pf["pp1_top3"] = (pf["pp_rank"] <= 3).astype(float)
    pf = pf.merge(team_all[["gid", "team", "slate_date"]].rename(
        columns={"slate_date": "team_slate_date"}).drop_duplicates(["gid", "team"]),
        on=["gid", "team"], how="left")
    pf["slate_date"] = pf["slate_date"].where(
        pf["slate_date"].astype(str).str.len() >= 10, pf["team_slate_date"].astype(str))
    pf["slate_date"] = pf["slate_date"].astype(str)
    audit = {
        "dataset_rows": int(len(ds)),
        "box_player_rows": int(len(box_player)),
        "box_player_rows_added": int(len(bp_add)),
        "panel_rows": int(len(pf)),
        "season_counts": {str(k): int(v) for k, v in pf.groupby("season").size().items()},
        "pp1_top3_frac": safe(float(pf["pp1_top3"].mean()), 4),
        "date_min": str(pf["slate_date"].min()),
        "date_max": str(pf["slate_date"].max()),
    }
    return pf, audit


def load_hist_legs(pf):
    keep_c = ["event_id", "market", "stat", "player", "line", "k", "gid", "pid",
              "season", "actual", "y", "books", "market_p", "over_decimal",
              "under_decimal", "modal", "join_ok", "outcome_match", "home", "pos_D"]
    c = pd.read_parquet(CONTRACTS_PATH, columns=keep_c)
    c["gid"] = c["gid"].astype(str)
    c["pid"] = c["pid"].astype(str)
    c["stat"] = c["stat"].astype(str)
    c["season"] = c["season"].astype(str)
    n_all = len(c)
    c = c[(c["join_ok"] == True) & (c["outcome_match"] == True)].copy()
    n_modal_excl = int((c["modal"] != True).sum())
    c = c[c["modal"] == True].copy()
    c = c[c["season"].isin(F3_TRAIN_SEASONS)].copy()
    audit = {"contracts_rows_23_27": int(len(c)), "contracts_rows_all": int(n_all),
             "non_modal_excluded": n_modal_excl}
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
    c = c.drop_duplicates(["gid", "pid", "stat"])
    psub = pf[["gid", "pid", "team", "opp", "slate_date", "pp_rank", "pp1_top3"] +
              [f for f in PF_FEATURES if f not in ("pos_D", "home")]].drop_duplicates(["gid", "pid"]).copy()
    psub = psub.rename(columns={"slate_date": "pf_slate_date"})
    c = c.merge(psub, on=["gid", "pid"], how="left")
    if "team" not in c.columns:
        c["team"] = np.nan
    audit["unmatched_panel_rows"] = int(c["team"].isna().sum())
    c = c[c["team"].notna()].copy()
    c["slate_date"] = c["pf_slate_date"].fillna(c["slate_date"]).astype(str)
    c["line"] = pd.to_numeric(c["line"], errors="coerce")
    c["y"] = pd.to_numeric(c["y"], errors="coerce")
    c = c[np.isfinite(c["y"])].copy()
    c["pos_D"] = pd.to_numeric(c["pos_D"], errors="coerce").fillna(0).astype(int)
    c["home"] = pd.to_numeric(c["home"], errors="coerce").fillna(0).astype(int)
    c["pp_rank"] = pd.to_numeric(c["pp_rank"], errors="coerce").fillna(99.0)
    c["band"] = np.select(
        [(c["ask_yes"] >= 0.35) & (c["ask_yes"] <= 0.65)],
        ["35_65"], default="other")
    audit["rows_by_season_stat"] = {
        f"{sea}|{st}": int(len(g)) for (sea, st), g in c.groupby(["season", "stat"])}
    audit["after_filters_rows"] = int(len(c))
    audit["stat_counts"] = {str(k): int(v) for k, v in c["stat"].value_counts().items()}
    audit["pp1_rows"] = int((c["pp_rank"] <= 3).sum())
    log(f"Historical contracts filtered: {len(c):,} rows; pp1={audit['pp1_rows']:,}")
    return c.reset_index(drop=True), audit


def build_pairs(legs, stat):
    d = legs[(legs["stat"] == stat) & (legs["pp_rank"] <= 3)].copy()
    d = d.drop_duplicates(["gid", "pid", "stat"]).sort_values(["gid", "team", "pp_rank"])
    if len(d) == 0:
        return pd.DataFrame()
    fcols = [c for c in PF_FEATURES if c in d.columns]
    rows = []
    for (gid, team), g in d.groupby(["gid", "team"], sort=False):
        if len(g) < 2:
            continue
        recs = g.to_dict("records")
        for i in range(len(recs)):
            for j in range(i + 1, len(recs)):
                a, b = recs[i], recs[j]
                r = {
                    "gid": str(gid), "team": team, "opp": a.get("opp"),
                    "season": str(a.get("season")), "date": str(a.get("slate_date")),
                    "stat": stat,
                    "pid_a": str(a.get("pid")), "pid_b": str(b.get("pid")),
                    "player_a": a.get("player"), "player_b": b.get("player"),
                    "line_a": float(a.get("line")), "line_b": float(b.get("line")),
                    "fair_a": float(a.get("fair_yes")), "fair_b": float(b.get("fair_yes")),
                    "ask_a": float(a.get("ask_yes")), "ask_b": float(b.get("ask_yes")),
                    "y_a": float(a.get("y")), "y_b": float(b.get("y")),
                    "y": float(a.get("y")) * float(b.get("y")),
                    "pp_rank_a": float(a.get("pp_rank")), "pp_rank_b": float(b.get("pp_rank")),
                    "opp_weak": float(a.get("opp_pp_weak_index", 0.0)),
                }
                for f in fcols:
                    r["a_" + f] = a.get(f, np.nan)
                    r["b_" + f] = b.get(f, np.nan)
                rows.append(r)
    if not rows:
        return pd.DataFrame()
    p = pd.DataFrame(rows)
    p["p_market"] = np.clip(p["fair_a"], 1e-4, 1 - 1e-4) * np.clip(p["fair_b"], 1e-4, 1 - 1e-4)
    p["band"] = np.where((p["fair_a"] >= 0.35) & (p["fair_a"] <= 0.65) &
                         (p["fair_b"] >= 0.35) & (p["fair_b"] <= 0.65),
                         "LEG_35_65", "ALL")
    return p.reset_index(drop=True)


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


# ---------------------------------------------------------------------------
# Copula CDFs (vectorized quadrature)
# ---------------------------------------------------------------------------
def _gl_integrate(func, lower, upper, n=_GL_N):
    lo = np.asarray(lower, float)[:, None]
    hi = np.asarray(upper, float)[:, None]
    x = lo + (hi - lo) * (_GL_X[None, :] + 1.0) / 2.0
    w = _GL_W[None, :] * (hi - lo) / 2.0
    return np.sum(func(x) * w, axis=1)


def copula_cdf(u, v, family, theta):
    u = np.clip(np.asarray(u, float), 1e-6, 1 - 1e-6)
    v = np.clip(np.asarray(v, float), 1e-6, 1 - 1e-6)
    if family == "gauss":
        rho = float(np.clip(theta, -0.95, 0.95))
        if abs(rho) < 1e-6:
            return u * v
        a = norm.ppf(u)
        b = norm.ppf(v)
        s = math.sqrt(1.0 - rho * rho)
        lo = np.full(len(u), -8.0)

        def integ(x):
            return norm.pdf(x) * norm.cdf((b[:, None] - rho * x) / s)

        c = _gl_integrate(integ, lo, a)
        return np.clip(c, 1e-9, 1 - 1e-9)
    if family == "t":
        rho = float(np.clip(theta, -0.95, 0.95))
        nu = 4.0
        if abs(rho) < 1e-6:
            return u * v
        a = tdist.ppf(u, nu)
        b = tdist.ppf(v, nu)
        s = math.sqrt(1.0 - rho * rho)
        lo = np.full(len(u), float(tdist.ppf(1e-5, nu)))

        def integ(x):
            denom = np.sqrt((1.0 - rho * rho) * (nu + x * x) / (nu + 1.0))
            return tdist.pdf(x, nu) * stdtr(nu + 1.0, (b[:, None] - rho * x) / denom)

        c = _gl_integrate(integ, lo, a)
        return np.clip(c, 1e-9, 1 - 1e-9)
    if family == "gumbel":
        a = max(float(theta), 1.0 + 1e-4)
        x = (-np.log(u)) ** a
        yv = (-np.log(v)) ** a
        c = np.exp(-((x + yv) ** (1.0 / a)))
        return np.clip(c, 1e-9, 1 - 1e-9)
    if family == "clayton":
        a = max(float(theta), 1e-4)
        c = (u ** (-a) + v ** (-a) - 1.0) ** (-1.0 / a)
        return np.clip(c, 1e-9, 1 - 1e-9)
    raise ValueError(family)


def fit_copula(family, u, v, y, grid):
    u = np.asarray(u, float)
    v = np.asarray(v, float)
    y = np.asarray(y, float)

    def nll(theta):
        c = np.clip(copula_cdf(u, v, family, theta), 1e-7, 1 - 1e-7)
        return -float(np.sum(y * np.log(c) + (1 - y) * np.log(1 - c)))

    best_t, best_v = grid[0], nll(grid[0])
    for th in grid[1:]:
        val = nll(th)
        if val < best_v:
            best_v, best_t = val, th
    step = (grid[-1] - grid[0]) / max(len(grid) - 1, 1)
    lo = max(grid[0], best_t - step)
    hi = min(grid[-1], best_t + step)
    try:
        res = minimize_scalar(nll, bounds=(lo, hi), method="bounded",
                              options={"xatol": 1e-3, "maxiter": 40})
        if res.success and np.isfinite(res.fun) and res.fun < best_v:
            best_t = float(res.x)
    except Exception:
        pass
    return float(best_t)


def theta_grid(family):
    if family in ("gauss", "t"):
        return np.linspace(-0.35, 0.85, 25)
    if family == "gumbel":
        return np.linspace(1.0, 3.0, 25)
    return np.linspace(0.02, 3.0, 25)


def fit_copula_model(family, tr, u_tr=None, v_tr=None):
    if u_tr is None:
        u_tr = tr["u"].to_numpy(float)
    if v_tr is None:
        v_tr = tr["v"].to_numpy(float)
    y = tr["y"].to_numpy(float)
    grid = theta_grid(family)
    static = fit_copula(family, u_tr, v_tr, y, grid)
    w = tr["opp_weak"].to_numpy(float)
    thr = float(np.median(w))
    m_hi = w >= thr
    m_lo = ~m_hi
    if m_hi.sum() >= 10 and m_lo.sum() >= 10:
        th_hi = fit_copula(family, u_tr[m_hi], v_tr[m_hi], y[m_hi], grid)
        th_lo = fit_copula(family, u_tr[m_lo], v_tr[m_lo], y[m_lo], grid)
    else:
        th_hi = th_lo = static
    return {"static": static, "th_hi": th_hi, "th_lo": th_lo, "thr": thr}


def predict_copula_arms(models, family, u, v, weak):
    weak = np.asarray(weak, float)
    static_p = copula_cdf(u, v, family, models["static"])
    m = models
    th = np.where(weak >= m["thr"], m["th_hi"], m["th_lo"])
    # evaluate stratum-wise to keep vectorized theta per row
    cond_p = np.empty(len(u), float)
    high = weak >= m["thr"]
    if high.any():
        cond_p[high] = copula_cdf(np.asarray(u)[high], np.asarray(v)[high], family, m["th_hi"])
    if (~high).any():
        cond_p[~high] = copula_cdf(np.asarray(u)[~high], np.asarray(v)[~high], family, m["th_lo"])
    return static_p, cond_p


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


def eval_roi_f3(d, mask, seed, pcol="p_model"):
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
    pmod = np.clip(d[pcol].to_numpy(float)[mask], 1e-4, 1 - 1e-4)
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


# ---------------------------------------------------------------------------
# Historical F1/F2 pair study
# ---------------------------------------------------------------------------
def stack_legs(pairs, side):
    d = pairs.copy()
    feats = [c for c in PF_FEATURES if ("a_" + c) in d.columns]
    cols = {"y": d["y_" + side].to_numpy(float),
            "fair": d["fair_" + side].to_numpy(float)}
    for f in feats:
        cols[f] = pd.to_numeric(d[side + "_" + f], errors="coerce").to_numpy(float)
    return pd.DataFrame(cols), feats


def fit_marginal_model(tr_pairs, feats):
    la, _ = stack_legs(tr_pairs, "a")
    lb, _ = stack_legs(tr_pairs, "b")
    both = pd.concat([la, lb], ignore_index=True)
    Xtr, _ = prep_transform(both, both, feats)
    beta = fit_offset_logit(Xtr, both["y"].to_numpy(float),
                            logit(both["fair"].to_numpy(float)), lam=20.0)
    return {"beta": beta, "feats": feats}


def predict_marginal_leg(df_leg, marg, fair_col="fair"):
    X, _ = prep_transform(df_leg, df_leg, marg["feats"])
    return predict_prob(marg["beta"], X, logit(df_leg[fair_col].to_numpy(float)))


def pair_feature_frame(d, stat):
    f = pd.DataFrame(index=d.index)
    f["opp_weak"] = pd.to_numeric(d["opp_weak"], errors="coerce").fillna(0.0).to_numpy(float)
    for base in ["pp_toi_prior", "pp_share_prior", "toi_prior", "opp_pim_prior10",
                 "opp_pk_pct_prior10"]:
        ca, cb = "a_" + base, "b_" + base
        if ca in d.columns and cb in d.columns:
            va = pd.to_numeric(d[ca], errors="coerce").fillna(0.0).to_numpy(float)
            vb = pd.to_numeric(d[cb], errors="coerce").fillna(0.0).to_numpy(float)
            f[base + "_sum"] = va + vb
    pref = "point_rate60_prior" if stat == "points" else "sog_rate60_prior"
    ca, cb = "a_" + pref, "b_" + pref
    if ca in d.columns and cb in d.columns:
        va = pd.to_numeric(d[ca], errors="coerce").fillna(0.0).to_numpy(float)
        vb = pd.to_numeric(d[cb], errors="coerce").fillna(0.0).to_numpy(float)
        f["rate_sum"] = va + vb
    return f


def run_hist_pairs(pairs, tests):
    results = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr_all = pairs[pairs["season"].isin(fold["train"])].copy()
        te_all = pairs[pairs["season"] == fold["test"]].copy()
        results[fname] = {}
        for stat in STATS:
            tr_s = tr_all[tr_all["stat"] == stat].copy()
            te_s = te_all[te_all["stat"] == stat].copy()
            if len(tr_s) < 50 or len(te_s) < 10:
                results[fname][stat] = {"_error": f"insufficient rows train={len(tr_s)} test={len(te_s)}"}
                continue
            results[fname][stat] = {}
            u_tr = np.clip(tr_s["fair_a"].to_numpy(float), 0.02, 0.98)
            v_tr = np.clip(tr_s["fair_b"].to_numpy(float), 0.02, 0.98)
            u_te = np.clip(te_s["fair_a"].to_numpy(float), 0.02, 0.98)
            v_te = np.clip(te_s["fair_b"].to_numpy(float), 0.02, 0.98)
            y_tr = tr_s["y"].to_numpy(float)
            y_te = te_s["y"].to_numpy(float)
            gid_te = te_s["gid"].astype(str).to_numpy()
            date_te = te_s["date"].astype(str).to_numpy()
            weak_tr = tr_s["opp_weak"].to_numpy(float)
            weak_te = te_s["opp_weak"].to_numpy(float)
            p_mkt_te = u_te * v_te
            base_rec = eval_pair_hist(y_te, p_mkt_te, p_mkt_te, gid_te, date_te,
                                      seed=SEED + 100 + len(results) * 13)
            results[fname][stat]["B1_market_close"] = base_rec
            tr_fit = pd.DataFrame({"u": u_tr, "v": v_tr, "y": y_tr, "opp_weak": weak_tr})
            models = {}
            for fam in COPULAS:
                models[fam] = fit_copula_model(fam, tr_fit)
            # marginal residual logit
            feats = [c for c in PF_FEATURES if ("a_" + c) in tr_s.columns]
            marg = fit_marginal_model(tr_s, feats)
            la_te, _ = stack_legs(te_s, "a")
            lb_te, _ = stack_legs(te_s, "b")
            p_a_m = predict_marginal_leg(la_te, marg)
            p_b_m = predict_marginal_leg(lb_te, marg)
            p_a_m = np.clip(p_a_m, 0.01, 0.99)
            p_b_m = np.clip(p_b_m, 0.01, 0.99)
            la_tr, _ = stack_legs(tr_s, "a")
            lb_tr, _ = stack_legs(tr_s, "b")
            p_a_tr = np.clip(predict_marginal_leg(la_tr, marg), 0.01, 0.99)
            p_b_tr = np.clip(predict_marginal_leg(lb_tr, marg), 0.01, 0.99)
            tr_m = pd.DataFrame({"u": p_a_tr, "v": p_b_tr, "y": y_tr, "opp_weak": weak_tr})
            models_m = {fam: fit_copula_model(fam, tr_m) for fam in MARG_COPULAS}

            arm_preds = {"B1_market_close": p_mkt_te}
            for fam in COPULAS:
                ps, pc = predict_copula_arms(models[fam], fam, u_te, v_te, weak_te)
                if fam == "gauss":
                    arm_preds["B1_cont_G_STATIC"] = ps
                    results[fname][stat]["B1_cont_G_STATIC"] = eval_pair_hist(
                        y_te, ps, p_mkt_te, gid_te, date_te,
                        seed=SEED + 200 + len(results[fname][stat]) * 17)
                arm_preds[f"STATIC_{fam.upper()}"] = ps
                arm_preds[f"COND_{fam.upper()}"] = pc
                # cond vs static formal
                db_cs = (ps - y_te) ** 2 - (pc - y_te) ** 2
                csg = boot_mean(db_cs, gid_te, seed=SEED + 300 + len(results[fname][stat]) * 19, direction="both")
                csd = boot_mean(db_cs, date_te, seed=SEED + 320 + len(results[fname][stat]) * 19, direction="both")
                add_formal(tests, f"{stat}|{fname}|ALL|COND_vs_STATIC_{fam.upper()}|dBrier",
                           "FBQ582_HIST_COND_VS_STATIC", fname, "dBrier_cond_minus_static",
                           csg["mean"], csg["ci95"], csd["ci95"], csg["p"], csd["p"],
                           len(te_s), None, {"stat": stat, "family": fam,
                                             "n_dates": int(pd.Series(date_te).nunique())})
            for fam in MARG_COPULAS:
                ps, pc = predict_copula_arms(models_m[fam], fam, p_a_m, p_b_m, weak_te)
                arm_preds[f"MARG_STATIC_{fam.upper()}"] = ps
                arm_preds[f"MARG_COND_{fam.upper()}"] = pc
            # Residual logit over logit(B1_market_close) with pair/opp features
            ftr = pair_feature_frame(tr_s, stat)
            fte = pair_feature_frame(te_s, stat)
            base_feats = [c for c in ["opp_weak", "pp_toi_prior_sum", "pp_share_prior_sum",
                                      "toi_prior_sum", "rate_sum", "opp_pim_prior10_sum",
                                      "opp_pk_pct_prior10_sum"] if c in ftr.columns and c in fte.columns]
            if base_feats:
                p_mkt_tr = np.clip(u_tr * v_tr, 1e-4, 1 - 1e-4)
                Xr_tr, Xr_te = prep_transform(ftr, fte, base_feats)
                beta_r = fit_offset_logit(Xr_tr, y_tr, logit(p_mkt_tr), lam=20.0)
                arm_preds["RESID_BASE"] = predict_prob(beta_r, Xr_te, logit(p_mkt_te))
                for fam in ["gauss", "t"]:
                    ps_tr, pc_tr = predict_copula_arms(models[fam], fam, u_tr, v_tr, weak_tr)
                    ps_tf, pc_tf = predict_copula_arms(models[fam], fam, u_te, v_te, weak_te)
                    lift_tr = (logit(np.clip(pc_tr, 0.005, 0.995)) -
                               logit(np.clip(p_mkt_tr, 0.005, 0.995)))
                    lift_te = (logit(np.clip(pc_tf, 0.005, 0.995)) -
                               logit(np.clip(p_mkt_te, 0.005, 0.995)))
                    ftr2 = ftr.copy()
                    fte2 = fte.copy()
                    ftr2["cop_lift"] = lift_tr
                    fte2["cop_lift"] = lift_te
                    feats2 = base_feats + ["cop_lift"]
                    Xr2_tr, Xr2_te = prep_transform(ftr2, fte2, feats2)
                    beta_r2 = fit_offset_logit(Xr2_tr, y_tr, logit(p_mkt_tr), lam=50.0)
                    arm_preds[f"RESID_COP_{fam.upper()}"] = predict_prob(beta_r2, Xr2_te, logit(p_mkt_te))
            # evaluate bands and arms
            band_masks = {
                "ALL": np.ones(len(te_s), bool),
                "LEG_35_65": ((te_s["fair_a"] >= 0.35) & (te_s["fair_a"] <= 0.65) &
                              (te_s["fair_b"] >= 0.35) & (te_s["fair_b"] <= 0.65)).to_numpy(),
            }
            for band, bm in band_masks.items():
                if bm.sum() == 0:
                    results[fname][stat][band] = {"n": 0}
                    continue
                yb = y_te[bm]
                gb = gid_te[bm]
                db = date_te[bm]
                pk_b = p_mkt_te[bm]
                for arm, pred in arm_preds.items():
                    if arm == "B1_market_close":
                        continue
                    rec = eval_pair_hist(yb, pred[bm], pk_b, gb, db,
                                         seed=SEED + 1000 + len(arm) * 31 + len(results[fname][stat]) * 7)
                    results[fname][stat].setdefault(band, {})[arm] = rec
                    if rec["n"] >= MIN_FORMAL_N and band in ("ALL", "LEG_35_65"):
                        pref = f"{stat}|{fname}|{band}|{arm}"
                        add_formal(tests, pref + "|dBrier", "FBQ582_HIST_DBRIER", fname,
                                   "dBrier", rec["dBrier"], rec["dBrier_ci_gid"],
                                   rec["dBrier_ci_date"], rec["dBrier_p_gid"],
                                   rec["dBrier_p_date"], rec["n"], None,
                                   {"band": band, "stat": stat, "model": arm,
                                    "n_dates": int(pd.Series(db).nunique())})
                        add_formal(tests, pref + "|dLogLoss", "FBQ582_HIST_DLL", fname,
                                   "dLogLoss", rec["dLogLoss"], rec["dLogLoss_ci_gid"],
                                   rec["dLogLoss_ci_date"], rec["dLogLoss_p_gid"],
                                   rec["dLogLoss_p_date"], rec["n"], None,
                                   {"band": band, "stat": stat, "model": arm,
                                    "n_dates": int(pd.Series(db).nunique())})
            results[fname][stat]["_fit"] = {
                "static": {fam: models[fam]["static"] for fam in COPULAS},
                "cond": {fam: {"th_hi": models[fam]["th_hi"], "th_lo": models[fam]["th_lo"],
                                "thr": models[fam]["thr"]} for fam in COPULAS},
                "marg_cond": {fam: {"th_hi": models_m[fam]["th_hi"], "th_lo": models_m[fam]["th_lo"],
                                    "thr": models_m[fam]["thr"]} for fam in MARG_COPULAS},
                "train_n": int(len(tr_s)), "test_n": int(len(te_s)),
                "train_hit": safe(y_tr.mean()), "test_hit": safe(y_te.mean()),
                "baseline_hit": safe(p_mkt_te.mean()),
                "marg_beta_absmax": safe(float(np.max(np.abs(marg["beta"][1:]))) if len(marg["beta"]) > 1 else 0.0),
            }
            results[fname][stat]["_marg"] = marg
            log(f"Hist pair fold {fname} stat {stat}: train={len(tr_s)}, test={len(te_s)}, hit={y_te.mean():.3f}, base={p_mkt_te.mean():.3f}")
    return results


def run_raw_pair_mechanism(pf, tests):
    """Empirical PP1 linemate pair tail dependence for points/goals/assists/sog."""
    out = {}
    pp = pf[pf["pp_rank"] <= 3].copy()
    stats_def = [("points", "y_points", 1.0), ("goals", "y_goals", 1.0),
                 ("assists", "y_assists", 1.0), ("sog", "y_sog", 2.0)]
    for label, col, th in stats_def:
        rows = []
        d = pp.sort_values(["gid", "team", "pp_rank"])
        for (gid, team), g in d.groupby(["gid", "team"], sort=False):
            if len(g) < 2:
                continue
            vals = pd.to_numeric(g[col], errors="coerce").to_numpy(float)
            hits = (vals >= th).astype(float)
            if not np.all(np.isfinite(vals)):
                continue
            opp_weak = float(g["opp_pp_weak_index"].iloc[0])
            date = str(g["slate_date"].iloc[0])
            season = str(g["season"].iloc[0])
            for i in range(len(g)):
                for j in range(i + 1, len(g)):
                    rows.append((str(gid), date, season, hits[i], hits[j],
                                 hits[i] * hits[j], opp_weak))
        arr = pd.DataFrame(rows, columns=["gid", "date", "season", "h1", "h2", "joint", "opp_weak"])
        if len(arr) == 0:
            continue
        p1 = float(arr["h1"].mean())
        p2 = float(arr["h2"].mean())
        pj = float(arr["joint"].mean())
        indep = p1 * p2
        # phi correlation
        s1 = float(arr["h1"].std())
        s2 = float(arr["h2"].std())
        phi = float(np.corrcoef(arr["h1"], arr["h2"])[0, 1]) if s1 > 1e-12 and s2 > 1e-12 else 0.0
        thr = float(arr["opp_weak"].median())
        hi = arr[arr["opp_weak"] >= thr]
        lo = arr[arr["opp_weak"] < thr]
        dg = boot_two_group(hi["joint"].to_numpy(float), hi["gid"].astype(str).to_numpy(),
                            lo["joint"].to_numpy(float), lo["gid"].astype(str).to_numpy(),
                            seed=SEED + 20000 + len(out) * 17, direction="both")
        dd = boot_two_group(hi["joint"].to_numpy(float), hi["date"].astype(str).to_numpy(),
                            lo["joint"].to_numpy(float), lo["date"].astype(str).to_numpy(),
                            seed=SEED + 20100 + len(out) * 17, direction="both")
        # descriptive copula fits on pooled raw pair (pseudo-marginals = empirical marginal hits)
        u = np.where(arr["h1"].to_numpy(float) > 0.5, p1, 0.5)
        # fit copula on raw binary pair using constant marginal hit rates
        u0 = np.full(len(arr), np.clip(p1, 0.05, 0.95))
        v0 = np.full(len(arr), np.clip(p2, 0.05, 0.95))
        fit = {}
        for fam in COPULAS:
            th_hat = fit_copula(fam, u0, v0, arr["joint"].to_numpy(float), theta_grid(fam))
            fit[fam] = safe(th_hat, 5)
        out[label] = {
            "n_pairs": int(len(arr)), "n_gids": int(arr["gid"].nunique()),
            "n_dates": int(arr["date"].nunique()),
            "p1": safe(p1, 4), "p2": safe(p2, 4), "joint": safe(pj, 4),
            "indep_product": safe(indep, 4), "excess_joint": safe(pj - indep, 4),
            "phi": safe(phi, 4),
            "opp_weak_high_joint": safe(hi["joint"].mean(), 4),
            "opp_weak_low_joint": safe(lo["joint"].mean(), 4),
            "diff_hi_minus_lo": safe(dg["diff"], 5),
            "diff_ci_gid": dg["ci95"], "diff_ci_date": dd["ci95"],
            "diff_p_gid": dg["p"], "diff_p_date": dd["p"],
            "descriptive_copula_theta": fit,
        }
        if len(hi) >= MIN_FORMAL_N and len(lo) >= MIN_FORMAL_N:
            add_formal(tests, f"RAW|{label}|oppweak_high_minus_low|joint_hit",
                       "FBQ582_RAW_MECH", "POOL", "joint_hit_diff",
                       dg["diff"], dg["ci95"], dd["ci95"], dg["p"], dd["p"],
                       int(len(hi)), int(len(lo)),
                       {"stat": label, "threshold": th, "n_dates": int(arr["date"].nunique())})
    return out


# ---------------------------------------------------------------------------
# F3 (Dec-2026) helpers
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


def audit_real_kalshi_combos_dec():
    p = os.path.join(ROOT, "data", "real_kalshi_combos.jsonl")
    out = {"path": "data/real_kalshi_combos.jsonl", "n_rows_total": 0,
           "dec_et_dates": 0, "dec_dates": [], "nhl_dec_rows": 0,
           "nhl_dec_dates": 0, "nhl_dec_legs_files_present": 0}
    if not os.path.exists(p):
        out["available"] = False
        return out
    out["available"] = True
    dec_dates = set()
    nhl_dates = set()
    with open(p) as fh:
        for line in fh:
            out["n_rows_total"] += 1
            try:
                o = json.loads(line)
            except Exception:
                continue
            ts = o.get("placed_at")
            try:
                dt = pd.to_datetime(ts, utc=True)
                d = dt.tz_convert(ET).strftime("%Y-%m-%d") if pd.notna(dt) else ""
            except Exception:
                d = ""
            if "2026-12-01" <= d <= "2026-12-31":
                dec_dates.add(d)
                if "NHL" in json.dumps(o).upper():
                    out["nhl_dec_rows"] += 1
                    nhl_dates.add(d)
                    lf = o.get("legs_file")
                    if lf and os.path.exists(lf if os.path.isabs(lf) else os.path.join(ROOT, lf)):
                        out["nhl_dec_legs_files_present"] += 1
    out["dec_dates"] = sorted(dec_dates)
    out["dec_et_dates"] = int(len(dec_dates))
    out["nhl_dec_dates"] = int(len(nhl_dates))
    return out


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

    dw = _kalshi_quote_query(["KXNHLGAME"], limit_spot=60)
    yes = dw[dw["side"] == "yes"].copy()
    nos = dw[dw["side"] == "no"][["ticker", "yes_bid", "yes_ask", "no_bid", "no_ask",
                                    "bid", "ask", "spread"]].copy()
    nos.columns = ["ticker", "yes_bid_n", "yes_ask_n", "no_bid_n", "no_ask_n",
                   "bid_n", "ask_n", "spread_n"]
    yes = yes.merge(nos, on="ticker", how="inner")
    yes = yes[pd.to_numeric(yes["spread_n"], errors="coerce") <= SPREAD_MAX + 1e-9].copy()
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
    feat_cols = [x for x in PF_FEATURES if x in pf.columns and x not in ("pos_D", "home", "opp_pp_weak_index")]
    psub = pf[["gid", "pid", "pp_rank", "opp_pp_weak_index"] + feat_cols].drop_duplicates(["gid", "pid"]).copy()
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
    legs["pp_rank"] = pd.to_numeric(legs.get("pp_rank"), errors="coerce").fillna(99.0)
    legs["pp1_top3"] = (legs["pp_rank"] <= 3).astype(float)
    legs["opp_pp_weak_index"] = pd.to_numeric(legs.get("opp_pp_weak_index"), errors="coerce").fillna(0.0)
    for c in PF_FEATURES:
        if c not in legs.columns:
            legs[c] = np.nan
        legs[c] = pd.to_numeric(legs[c], errors="coerce")
    legs["n_prior"] = pd.to_numeric(legs["n_prior"], errors="coerce").fillna(0.0)
    legs["pos_D"] = pd.to_numeric(legs["pos_D"], errors="coerce").fillna(0).astype(int)
    legs["home"] = pd.to_numeric(legs["home"], errors="coerce").fillna(0).astype(int)
    for c in ["toi_prior", "pp_share_prior", "pp_toi_prior", "pp_share_r10", "pp_toi_r10",
              "toi_r10", "point_rate60_prior", "point_rate60_prior3", "goal_rate60_prior",
              "goal_rate60_prior3", "assist_rate60_prior", "assist_rate60_prior3",
              "sog_rate60_prior", "sog_rate60_prior3", "pts60_10", "goal60_10",
              "assist60_10", "sog60_10", "player_rest",
              "opp_pim_prior10", "opp_pk_pct_prior10", "opp_ppg_against_prior10"]:
        if c in legs.columns:
            med = float(pd.to_numeric(legs[c], errors="coerce").median())
            legs[c] = pd.to_numeric(legs[c], errors="coerce").fillna(med if np.isfinite(med) else 0.0)
    audit["legs_after_ask_spread"] = int(len(legs))
    audit["legs_band_counts"] = {str(k): int(v) for k, v in legs["band"].value_counts().items()}
    audit["legs_dates"] = int(legs["date"].nunique())
    audit["legs_pp1"] = int(legs["pp1_top3"].sum())
    log(f"F3 KXNHLPTS matched YES legs: {len(legs):,}; pp1={audit['legs_pp1']}; dates={audit['legs_dates']}")
    return legs.reset_index(drop=True), audit


def build_f3_pairs(f3):
    d = f3[f3["pp1_top3"] == 1].copy().sort_values(["gid", "team", "pp_rank"])
    if len(d) == 0:
        return pd.DataFrame()
    rows = []
    for (gid, team), g in d.groupby(["gid", "team"], sort=False):
        if len(g) < 2:
            continue
        recs = g.to_dict("records")
        for i in range(len(recs)):
            for j in range(i + 1, len(recs)):
                a, b = recs[i], recs[j]
                r = {
                    "gid": str(gid), "team": team, "opp": a.get("opp"),
                    "date": str(a.get("date")), "stat": "points",
                    "pid_a": str(a.get("pid")), "pid_b": str(b.get("pid")),
                    "ticker_a": a.get("ticker"), "ticker_b": b.get("ticker"),
                    "line_a": float(a.get("line")), "line_b": float(b.get("line")),
                    "fair_a": float(a.get("fair")), "fair_b": float(b.get("fair")),
                    "ask_a": float(a.get("ask")), "ask_b": float(b.get("ask")),
                    "y_a": float(a.get("y")), "y_b": float(b.get("y")),
                    "y": float(a.get("y")) * float(b.get("y")),
                    "opp_weak": float(a.get("opp_pp_weak_index", 0.0)),
                }
                for f in PF_FEATURES:
                    r["a_" + f] = a.get(f, np.nan)
                    r["b_" + f] = b.get(f, np.nan)
                rows.append(r)
    if not rows:
        return pd.DataFrame()
    p = pd.DataFrame(rows)
    p["p_market"] = np.clip(p["fair_a"], 1e-4, 1 - 1e-4) * np.clip(p["fair_b"], 1e-4, 1 - 1e-4)
    return p.reset_index(drop=True)


def run_f3_pairs(f3_pairs, hist_pairs, tests):
    if len(f3_pairs) < 10:
        return {"n_pairs": int(len(f3_pairs)), "note": "insufficient F3 PP1 pairs"}
    hp = hist_pairs[(hist_pairs["stat"] == "points") &
                    (hist_pairs["season"].isin(F3_TRAIN_SEASONS))].copy()
    gid_overlap = int(len(set(f3_pairs["gid"].astype(str)) & set(hp["gid"].astype(str))))
    u_tr = np.clip(hp["fair_a"].to_numpy(float), 0.02, 0.98)
    v_tr = np.clip(hp["fair_b"].to_numpy(float), 0.02, 0.98)
    y_tr = hp["y"].to_numpy(float)
    weak_tr = hp["opp_weak"].to_numpy(float)
    tr_fit = pd.DataFrame({"u": u_tr, "v": v_tr, "y": y_tr, "opp_weak": weak_tr})
    u_te = np.clip(f3_pairs["fair_a"].to_numpy(float), 0.02, 0.98)
    v_te = np.clip(f3_pairs["fair_b"].to_numpy(float), 0.02, 0.98)
    y_te = f3_pairs["y"].to_numpy(float)
    weak_te = f3_pairs["opp_weak"].to_numpy(float)
    gid_te = f3_pairs["gid"].astype(str).to_numpy()
    date_te = f3_pairs["date"].astype(str).to_numpy()
    p_mkt = u_te * v_te
    out = {
        "n_pairs": int(len(f3_pairs)), "n_gids": int(f3_pairs["gid"].nunique()),
        "n_dates": int(f3_pairs["date"].nunique()),
        "gid_overlap_with_train": gid_overlap,
        "hit": safe(y_te.mean()), "mean_product_fair": safe(p_mkt.mean()),
        "note": ("F3 real KXNHLPTS pair-combo asks are not present on 15+ Dec ET dates; "
                 "pair results are calibration (Brier/log-loss vs product of real-ask leg mids) only."),
        "models": {},
    }
    base = eval_pair_hist(y_te, p_mkt, p_mkt, gid_te, date_te, seed=SEED + 5000)
    out["B1_market_close_product_fair"] = base
    for fam in COPULAS:
        m = fit_copula_model(fam, tr_fit)
        ps, pc = predict_copula_arms(m, fam, u_te, v_te, weak_te)
        for tag, pred in [(f"STATIC_{fam.upper()}", ps), (f"COND_{fam.upper()}", pc)]:
            rec = eval_pair_hist(y_te, pred, p_mkt, gid_te, date_te,
                                 seed=SEED + 5100 + len(out["models"]) * 17)
            out["models"][tag] = rec
            if rec["n"] >= MIN_FORMAL_N:
                add_formal(tests, f"F3PAIR|points|{tag}|dBrier", "FBQ582_F3_PAIR_DBRIER", "F3",
                           "dBrier", rec["dBrier"], rec["dBrier_ci_gid"], rec["dBrier_ci_date"],
                           rec["dBrier_p_gid"], rec["dBrier_p_date"], rec["n"], None,
                           {"stat": "points", "model": tag,
                            "n_dates": int(f3_pairs["date"].nunique())})
                add_formal(tests, f"F3PAIR|points|{tag}|dLogLoss", "FBQ582_F3_PAIR_DLL", "F3",
                           "dLogLoss", rec["dLogLoss"], rec["dLogLoss_ci_gid"], rec["dLogLoss_ci_date"],
                           rec["dLogLoss_p_gid"], rec["dLogLoss_p_date"], rec["n"], None,
                           {"stat": "points", "model": tag,
                            "n_dates": int(f3_pairs["date"].nunique())})
    return out


def run_f3_single_leg(f3, hist, tests):
    hp = hist[(hist["stat"] == "points") & (hist["season"].isin(F3_TRAIN_SEASONS))].copy()
    f3 = f3.copy()
    feats = [c for c in PF_FEATURES if c in hp.columns and c in f3.columns]
    if len(hp) < 100 or len(f3) == 0:
        return {"error": "insufficient train or F3 rows"}, f3
    Xtr, Xte = prep_transform(hp, f3, feats)
    beta = fit_offset_logit(Xtr, hp["y"].to_numpy(float),
                            logit(hp["fair_yes"].to_numpy(float)), lam=20.0)
    f3["p_model"] = predict_prob(beta, Xte, logit(f3["fair"].to_numpy(float)))
    thr_weak = float(pd.to_numeric(hp["opp_pp_weak_index"], errors="coerce").median())
    f3["opp_weak_high"] = (f3["opp_pp_weak_index"] >= thr_weak).astype(bool)
    f3["mask_pp1"] = f3["pp1_top3"].fillna(0).to_numpy(int) == 1
    f3["mask_oppweak"] = f3["opp_weak_high"].to_numpy(bool)
    f3["mask_pp1_oppweak"] = f3["mask_pp1"] & f3["mask_oppweak"]
    fee = fee_taker_ceil(f3["ask"].to_numpy(float))
    edge = f3["p_model"].to_numpy(float) - f3["ask"].to_numpy(float) - fee
    masks = {
        "ALL_YES": np.ones(len(f3), bool),
        "POS_EDGE": edge > 0,
        "TOP_EDGE_20": edge >= np.quantile(edge, 0.80) if len(f3) >= 5 else np.zeros(len(f3), bool),
        "RULE_PP1": f3["mask_pp1"].to_numpy(bool),
        "RULE_OPPWEAK": f3["mask_oppweak"].to_numpy(bool),
        "RULE_PP1_OPPWEAK": f3["mask_pp1_oppweak"].to_numpy(bool),
    }
    out = {"thresholds": {"opp_weak_high_median_hist_points": thr_weak},
           "beta_absmax": safe(float(np.max(np.abs(beta[1:]))) if len(beta) > 1 else 0.0),
           "models": {}, "arms": {}}
    for band in ["ALL", "35_65"]:
        bd = f3[f3["band"] == band].copy().reset_index(drop=True) if band != "ALL" else f3.reset_index(drop=True)
        out["models"][band] = {"_band_n": int(len(bd)),
                               "_band_dates": int(bd["date"].nunique()) if len(bd) else 0}
        if len(bd) == 0:
            continue
        for arm_name, m0 in masks.items():
            m = masks[arm_name]
            if band != "ALL":
                m = m[f3["band"].to_numpy() == band] if len(m) == len(f3) else m
            if m.sum() == 0:
                out["models"][band][arm_name] = {"n": 0}
                continue
            rec = eval_roi_f3(bd, m, seed=SEED + 8000 + len(out["models"]) * 17 + len(arm_name))
            out["models"][band][arm_name] = rec
            if rec["n"] >= MIN_FORMAL_N:
                pref = f"MARG_PF|F3|{band}|{arm_name}"
                add_formal(tests, pref + "|taker_roi_ceil", "FBQ582_F3_TAKER_ROI", "F3",
                           "taker_roi_ceil", rec["taker_roi_ceil"], rec["roi_ci_gid"],
                           rec["roi_ci_date"], rec["p_le0_gid"], rec["p_le0_date"],
                           rec["n"], None, {"band": band, "arm": arm_name,
                                            "model": "MARG_PF",
                                            "n_dates": rec["n_dates"],
                                            "surface": "KXNHLPTS_single_leg_proxy"})
                add_formal(tests, pref + "|dBrier", "FBQ582_F3_DBRIER", "F3",
                           "dBrier", rec["dBrier"], rec["dBrier_ci_gid"], rec["dBrier_ci_date"],
                           rec["dBrier_p_gid"], rec["dBrier_p_date"], rec["n"], None,
                           {"band": band, "arm": arm_name, "model": "MARG_PF",
                            "n_dates": rec["n_dates"],
                            "surface": "KXNHLPTS_single_leg_proxy"})
                add_formal(tests, pref + "|dLogLoss", "FBQ582_F3_DLL", "F3",
                           "dLogLoss", rec["dLogLoss"], rec["dLogLoss_ci_gid"],
                           rec["dLogLoss_ci_date"], rec["dLogLoss_p_gid"], rec["dLogLoss_p_date"],
                           rec["n"], None, {"band": band, "arm": arm_name, "model": "MARG_PF",
                                            "n_dates": rec["n_dates"],
                                            "surface": "KXNHLPTS_single_leg_proxy"})
    out["f3_band_counts"] = {b: {"n_all_yes": int((f3["band"] == b).sum()),
                                  "n_dates": int(f3.loc[f3["band"] == b, "date"].nunique())}
                             for b in ["35_65"]}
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
        fcols = ["ticker", "p_model", "mask_pp1", "mask_oppweak", "mask_pp1_oppweak"]
        fsub = f3[[c for c in fcols if c in f3.columns]].drop_duplicates("ticker")
        sdf = sdf.merge(fsub, on="ticker", how="left")
        out["panel_shadow_overlap_rows"] = int(sdf["p_model"].notna().sum()) if "p_model" in sdf else 0
    out["available"] = True
    out["n_rows_nhl_pts_yes"] = int(len(sdf))
    out["n_tickers"] = int(sdf["ticker"].nunique()) if len(sdf) else 0
    out["n_gids"] = int(sdf["gid"].nunique()) if len(sdf) else 0
    out["n_dates"] = int(sdf["slate_date"].nunique()) if len(sdf) else 0
    out["dates"] = sorted(sdf["slate_date"].unique().tolist()) if len(sdf) else []
    out["too_short_15d"] = bool(out["n_dates"] < 15)
    out["bands"] = {}
    for band, lo, hi in [("ALL", 0.0, 1.0), ("35_65", 0.35, 0.6500001)]:
        sub = sdf[(sdf["ask"] >= lo) & (sdf["ask"] <= hi)].copy().reset_index(drop=True)
        bcombo = {"n": int(len(sub)), "n_dates": int(sub["slate_date"].nunique()) if len(sub) else 0,
                  "posting": {}}
        if len(sub) == 0:
            out["bands"][band] = bcombo
            continue
        arms = {"ALL_YES": np.ones(len(sub), bool)}
        for nm, col in [("RULE_PP1", "mask_pp1"), ("RULE_OPPWEAK", "mask_oppweak"),
                        ("RULE_PP1_OPPWEAK", "mask_pp1_oppweak")]:
            if col in sub.columns:
                arms[nm] = sub[col].fillna(False).astype(bool).to_numpy()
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
                    add_formal(tests, f"MARG_PF|F3|{band}|{arm_name}|maker_{post}_roi_ceil",
                               "FBQ582_F3_MAKER_ROI", "F3", f"maker_{post}_roi_ceil",
                               rg["roi"], rg["ci95"], rd["ci95"], rg["p_le0"], rd["p_le0"],
                               nf, len(s),
                               {"band": band, "arm": arm_name, "model": "MARG_PF",
                                "posting": post, "n_dates": int(s["slate_date"].nunique()),
                                "n_fill": nf, "surface": "KXNHLPTS_proxy_shadow_sim"})
                if arm_name != "ALL_YES" and nf >= 5:
                    red = boot_as_reduction(sub, arms[arm_name], Fcol, "gid",
                                            seed=SEED + 15000 + len(arm_name) * 5)
                    redd = boot_as_reduction(sub, arms[arm_name], Fcol, "slate_date",
                                             seed=SEED + 15100 + len(arm_name) * 5)
                    rec["as_reduction_gid"] = red.get("est")
                    rec["as_reduction_ci_gid"] = red.get("ci95")
                    rec["as_reduction_ci_date"] = redd.get("ci95")
                    if red.get("est") is not None and red.get("p") is not None:
                        add_formal(tests, f"MARG_PF|F3|{band}|{arm_name}|as_reduction_{post}",
                                   "FBQ582_F3_MAKER_AS", "F3", f"as_reduction_{post}",
                                   red.get("est"), red.get("ci95"), redd.get("ci95"),
                                   red.get("p"), redd.get("p"), int(len(s)), int(nf),
                                   {"band": band, "arm": arm_name, "model": "MARG_PF",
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


def compute_gates(results, tests, f3_pair_real_asks_available=False):
    deploy_hits = []
    as_hits = []
    maker_only = []
    f3_proxy_hits = []
    seen = set()
    for t in tests:
        if t.get("family") not in ("FBQ582_HIST_DBRIER", "FBQ582_HIST_DLL"):
            continue
        parts = t["id"].split("|")
        if len(parts) < 5:
            continue
        stat, fold, band, arm, metric = parts[:5]
        if fold not in ("F1", "F2") or metric not in ("dBrier", "dLogLoss"):
            continue
        t1 = next((x for x in tests if x["id"] == f"{stat}|F1|{band}|{arm}|{metric}"), None)
        t2 = next((x for x in tests if x["id"] == f"{stat}|F2|{band}|{arm}|{metric}"), None)
        if test_pass(t1) and test_pass(t2) and (t1.get("n_a") or 0) >= MIN_FORMAL_N and (t2.get("n_a") or 0) >= MIN_FORMAL_N:
            key = (stat, band, arm, metric)
            if key not in seen:
                seen.add(key)
                deploy_hits.append({
                    "stat": stat, "band": band, "model": arm, "metric": metric,
                    "F1_est": t1["est"], "F2_est": t2["est"],
                    "F1_n": t1["n_a"], "F2_n": t2["n_a"],
                    "F1_q": t1.get("q_bh_p_gid"), "F2_q": t2.get("q_bh_p_gid"),
                })
    for t in tests:
        if t.get("family") == "FBQ582_F3_MAKER_AS" and test_pass(t, require_dates=15):
            if (t.get("n_a") or 0) >= 20:
                as_hits.append({"id": t["id"], "est": t["est"], "n_a": t["n_a"],
                                "n_dates": (t.get("extra") or {}).get("n_dates"),
                                "q_bh_gid": t.get("q_bh_p_gid")})
    for t in tests:
        if t.get("family") == "FBQ582_F3_MAKER_ROI" and test_pass(t, require_dates=15):
            maker_only.append({"id": t["id"], "est": t["est"]})
    for t in tests:
        if t.get("family") == "FBQ582_F3_TAKER_ROI" and test_pass(t, require_dates=15):
            f3_proxy_hits.append({"id": t["id"], "est": t["est"],
                                  "n": t["n_a"],
                                  "n_dates": (t.get("extra") or {}).get("n_dates")})
    f3_gate = bool((results.get("data_coverage", {}) or {}).get("f3_coverage_gate"))
    edge_hits = []
    if f3_pair_real_asks_available:
        edge_hits = [h for h in f3_proxy_hits if "F3PAIR" in h["id"]]
    EDGE = bool(len(edge_hits) > 0 and len(deploy_hits) > 0 and f3_gate)
    DEPLOYABLE_FIX = bool(len(deploy_hits) > 0 or len(as_hits) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "edge_hits": edge_hits, "deployable_hits": deploy_hits,
        "maker_as_hits": as_hits, "maker_roi_hits_15d": maker_only,
        "f3_single_leg_proxy_hits": f3_proxy_hits,
        "f3_coverage_gate": f3_gate,
        "f3_pair_real_asks_available": bool(f3_pair_real_asks_available),
        "note": ("F3 real pair-combo asks are absent on 15+ Dec ET dates (quote_time_log "
                 "has KXNHLPTS single legs only; KXNHLSOG absent; real_kalshi_combos Dec "
                 "NHL dates are <15). F3 pair calibration is reported, single-leg real-ask "
                 "KXNHLPTS taker ROI is reported as a proxy only; no pair-combo taker ROI claim."),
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
               "--study-id", "FBQ582", "--variant-id", variant,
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
    L.append("# FBQ-582 — NHL PP1 Linemate Goal-Assist-SOG Joint Copula Conditioned on Opponent Penalty-Minutes/PK% vs Kalshi RFQ Combo Tax & Dabble Stacks")
    L.append("")
    L.append(f"- Study: **{STUDY}**; generated: {res['generated']}; seed: {SEED}; bootstrap B: {B_BOOT}.")
    L.append(f"- Verdict: **{res['gates']['verdict']}** (EDGE={res['gates']['EDGE']}, DEPLOYABLE_FIX={res['gates']['DEPLOYABLE_FIX']}).")
    L.append("")
    cov = res["data_coverage"]
    L.append("## 1. Data & coverage")
    L.append("")
    L.append(f"- `fs_nhl_base.parquet` is absent in this workspace; canonical inputs: `fs_nhl_dataset.parquet` ({cov['dataset_rows']:,} rows, derived PBP/PP/TOI), `fs_nhl_contracts_features.parquet` (real-vig player closes), `data/raw/nhl_box/*.json` ({cov['box_files_scanned']} files), `team_games.pkl`, `games_analysis.pkl`.")
    L.append(f"- `data/odds_hist.db` opened strictly read-only (`?mode=ro`) for audit only: `{json.dumps(cov.get('odds_hist_readonly_audit', {}))}`.")
    L.append(f"- Historical real-vig consensus legs (2023-24..2026-27): **{cov['hist_rows_after_filters']:,}** after filters; stat counts {cov['hist_stat_counts']}; PP1 rows {cov['hist_pp1_rows']:,}; modal-only; Nov 28-29 excluded={cov['hist_filters']['nov_28_29_excluded']}, books<2 excluded={cov['hist_filters']['books_lt2_excluded']}, ask/vig/fair excluded={cov['hist_filters']['ask_vig_fair_excluded']}; `translated_main_fair` rows used = **0**.")
    L.append(f"- PP1 proxy: top-3 skaters per team-game by strictly prior PP TOI (`pp_toi_prior`); linemate pairs are all unordered pairs of contract-matched PP1 skaters on the same team-game.")
    L.append(f"- PP1 pair counts: `{json.dumps(cov['hist_pair_counts'])}`; raw PP1 pair panel for goals/assists/sog/points mechanism: `{json.dumps(cov['raw_pair_counts'])}`.")
    gf3 = cov["global_f3"]
    L.append(f"- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): global joined Dec rows={gf3['quote_time_log_dec_rows_joined']:,}, ticker-sides={gf3['quote_time_log_dec_ticker_sides']:,}, ET dates={gf3['quote_time_log_dec_et_dates']} ({gf3['quote_time_log_dec_min']}..{gf3['quote_time_log_dec_max']}); results Dec rows={cov['results_dec']['results_dec_rows']:,}, Dec tickers={cov['results_dec']['results_dec_tickers']:,}, Dec ET dates={cov['results_dec']['results_dec_et_dates']}. **Global F3 coverage gate (15+ dates, 23k+ ticker-sides) = {cov['f3_coverage_gate']}**.")
    f3a = cov["f3_nhl_pts"]
    L.append(f"- F3 KXNHLPTS YES legs: paired tickers={f3a['paired_tickers_after_both_sides']}, box-matched={f3a['box_matched_tickers']}, DNP/unmatched excluded={f3a['dnp_or_unmatched_excluded']}, box-vs-result agreement={fmt(f3a['box_outcome_agreement'],4)}, legs after ask/spread={f3a['legs_after_ask_spread']:,} over **{f3a['legs_dates']} ET dates**; bands={f3a['legs_band_counts']}; PP1 legs={f3a.get('legs_pp1')}.")
    ca = cov.get("real_kalshi_combos_dec", {})
    L.append(f"- `data/real_kalshi_combos.jsonl` Dec-2026 audit: total rows={ca.get('n_rows_total')}, Dec ET dates={ca.get('dec_et_dates')}, NHL rows in Dec={ca.get('nhl_dec_rows')} over {ca.get('nhl_dec_dates')} ET dates, legs files present={ca.get('nhl_dec_legs_files_present')} (never used alone; <15 dates).")
    L.append(f"- **KXNHLSOG F3 series rows = {f3a['kxnhl_sog_f3_series_rows']}** (absent); F3 real pair-combo asks are absent on 15+ Dec ET dates -> F3 pair results are calibration only; single-leg KXNHLPTS real-ask taker ROI reported as proxy.")
    L.append(f"- F3 PP1 pairs: n={res.get('f3_pairs', {}).get('n_pairs')}, games={res.get('f3_pairs', {}).get('n_gids')}, ET dates={res.get('f3_pairs', {}).get('n_dates')}, gid overlap with train={res.get('f3_pairs', {}).get('gid_overlap_with_train')}.")
    L.append(f"- F3 KXNHLGAME pre-tip quotes: rows={cov['kalshi_game']['kxnhlgame_quote_rows']}, matched games={cov['kalshi_game']['kxnhlgame_matched_gids']}, ET dates={cov['kalshi_game']['kxnhlgame_et_dates']}.")
    L.append("")
    L.append("## 2. Causal opponent PIM/PK% feature")
    L.append("")
    L.append("- Opponent features are strictly prior 10-game EB-shrunk rolling means (shifted before current game): `opp_pim_prior10` = opponent penalties taken per game; `opp_pk_pct_prior10` = 1 - opponent PP goals allowed / opponent penalties taken; `opp_ppg_against_prior10`; composite `opp_pp_weak_index = z(opp_pim) - z(opp_pk)` (high = undisciplined / weak PK).")
    L.append("- Player usage/outcome priors are strictly prior rolling windows: `pp_toi_prior`, `pp_share_prior`, `pp_share_r10`, `pp_toi_r10`, `toi_r10`, prior 10/20-game points/goals/assists/SOG per-60 rates, rest.")
    L.append("")
    L.append("## 3. Empirical PP1 linemate joint dependence (goals/assists/points/SOG)")
    L.append("")
    raw = res.get("raw_mech", {})
    L.append("| Stat | n pairs | P(hit A) | P(hit B) | P(joint) | P(A)*P(B) | Excess joint | phi | weak-opp joint | other joint | diff | CI(gid) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for lab in ["points", "goals", "assists", "sog"]:
        r = raw.get(lab)
        if not r:
            continue
        L.append(f"| {lab} | {r.get('n_pairs',0)} | {fmt(r.get('p1'),4)} | {fmt(r.get('p2'),4)} | {fmt(r.get('joint'),4)} | {fmt(r.get('indep_product'),4)} | {fmt(r.get('excess_joint'),4)} | {fmt(r.get('phi'),4)} | {fmt(r.get('opp_weak_high_joint'),4)} | {fmt(r.get('opp_weak_low_joint'),4)} | {fmt(r.get('diff_hi_minus_lo'),5)} | {ci_txt(r.get('diff_ci_gid'),5)} |")
    L.append("")
    L.append("- Descriptive copula theta fits (pooled binary pairs): `" + json.dumps({k: v.get("descriptive_copula_theta") for k, v in raw.items()})[:900] + "`")
    L.append("")
    L.append("## 4. F1/F2 OOS joint-pair results vs B1_market_close (real-vig consensus)")
    L.append("")
    L.append("B1_market_close = product of the two legs' de-vigged real-vig closing fair probabilities (`fair_a * fair_b`); dBrier / dLogLoss > 0 means model beats B1_market_close. B=2000 gid/ET-date clustered.")
    L.append("")
    hr = res.get("hist_results", {})
    tests_by_id = res.get("_tests_by_id", {})
    L.append("| Fold | Stat | Band | Model | n | hit | mean B1 | mean model | dBrier | dBrier CI(gid) | dLogLoss | dLL CI(gid) | q_bh dBrier |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---:|")
    for fname in ["F1", "F2"]:
        for stat in STATS:
            fd = hr.get(fname, {}).get(stat, {})
            if not isinstance(fd, dict):
                continue
            for band in ["ALL", "LEG_35_65"]:
                bd = fd.get(band)
                if not isinstance(bd, dict):
                    continue
                for arm in sorted(bd.keys()):
                    rec = bd[arm]
                    if not isinstance(rec, dict) or not rec.get("n"):
                        continue
                    tdb = tests_by_id.get(f"{stat}|{fname}|{band}|{arm}|dBrier", {})
                    L.append(f"| {fname} | {stat} | {band} | {arm} | {rec.get('n',0)} | {fmt(rec.get('hit'))} | {fmt(rec.get('mean_market'))} | {fmt(rec.get('mean_model'))} | {fmt(rec.get('dBrier'),5)} | {ci_txt(rec.get('dBrier_ci_gid'),5)} | {fmt(rec.get('dLogLoss'),5)} | {ci_txt(rec.get('dLogLoss_ci_gid'),5)} | {fmt(tdb.get('q_bh_p_gid'),3)} |")
    L.append("")
    L.append("### Copula parameter fits (train folds)")
    L.append("")
    for fname in ["F1", "F2"]:
        for stat in STATS:
            fit = (hr.get(fname, {}).get(stat, {}) or {}).get("_fit", {})
            if fit:
                L.append(f"- {fname} {stat} (train n={fit.get('train_n')}, test n={fit.get('test_n')}): static `{json.dumps(fit.get('static'))}`; cond `{json.dumps(fit.get('cond'))}`; marg_cond `{json.dumps(fit.get('marg_cond'))}`.")
    L.append("")
    L.append("## 5. F3 Dec-2026 real Kalshi asks (KXNHLPTS single-leg proxy + F3 pair calibration)")
    L.append("")
    f3s = res.get("f3_single", {})
    L.append(f"- Single-leg marginal model thresholds: `{json.dumps(f3s.get('thresholds', {}))}`; band counts: `{json.dumps(f3s.get('f3_band_counts', {}))}`.")
    L.append("")
    L.append("| Band | Arm | n | dates | hit | mean ask | taker ROI ceil | ROI CI(gid) | dBrier | dBrier CI(gid) |")
    L.append("|---|---|---:|---:|---:|---:|---:|---|---:|---|")
    for band in ["35_65", "ALL"]:
        md = (f3s.get("models", {}) or {}).get(band, {})
        for arm_name, rec in md.items():
            if not isinstance(rec, dict) or not rec.get("n"):
                continue
            L.append(f"| {band} | {arm_name} | {rec.get('n',0)} | {rec.get('n_dates',0)} | {fmt(rec.get('hit'))} | {fmt(rec.get('mean_ask'))} | {fmt(rec.get('taker_roi_ceil'),4)} | {ci_txt(rec.get('roi_ci_gid'),4)} | {fmt(rec.get('dBrier'),5)} | {ci_txt(rec.get('dBrier_ci_gid'),5)} |")
    L.append("")
    fp = res.get("f3_pairs", {})
    L.append(f"- F3 PP1 pair calibration: n={fp.get('n_pairs')}, dates={fp.get('n_dates')}, hit={fmt(fp.get('hit'))}, mean product fair={fmt(fp.get('mean_product_fair'))}.")
    if isinstance(fp.get("models"), dict):
        L.append("")
        L.append("| F3 pair model | n | dBrier | dBrier CI(gid) | dLogLoss | dLL CI(gid) |")
        L.append("|---|---:|---:|---|---:|---|")
        for tag, rec in fp["models"].items():
            L.append(f"| {tag} | {rec.get('n',0)} | {fmt(rec.get('dBrier'),5)} | {ci_txt(rec.get('dBrier_ci_gid'),5)} | {fmt(rec.get('dLogLoss'),5)} | {ci_txt(rec.get('dLogLoss_ci_gid'),5)} |")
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
    L.append(f"- **EDGE gate -> {'PASS' if g['EDGE'] else 'FAIL'}**: requires F1 & F2 OOS beat B1_market_close (Brier+log-loss, clustered CI, BH q<=0.05) AND positive net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET dates Dec-2026 F3. F3 real pair-combo asks are absent on 15+ dates; single-leg proxy hits={len(g['f3_single_leg_proxy_hits'])}; edge_hits={len(g['edge_hits'])}.")
    L.append(f"- **DEPLOYABLE FIX gate -> {'PASS' if g['DEPLOYABLE_FIX'] else 'FAIL'}**: strictly beats B1_market_close on F1 & F2 OOS Brier/log-loss or fill-conditional AS reduction with BH q<=0.05; deployable_hits={len(g['deployable_hits'])}, maker_as_hits={len(g['maker_as_hits'])}.")
    if g["deployable_hits"]:
        L.append(f"- Deployable hit keys: `{json.dumps(g['deployable_hits'])[:1200]}`.")
    L.append(f"- **Verdict: {g['verdict']}**.")
    L.append("")
    L.append("## 8. Frozen evaluator + blind recompute")
    L.append("")
    fe = res.get("frozen_evaluator", {})
    L.append(f"- Primary row variant: `{fe.get('variant')}` ({fe.get('preds_rows')} rows, {fe.get('n_dates')} dates) — KXNHLPTS single-leg proxy.")
    L.append(f"- frozen_evaluator: `{json.dumps(fe.get('metrics', {}), default=str)[:800]}`")
    L.append(f"- blind_recompute: `{json.dumps(res.get('blind_recompute'), default=str)[:900]}`")
    L.append("- Temp prediction CSV/JSON files were deleted after the checks; no intermediate prediction dumps remain.")
    L.append("")
    L.append("## 9. Artifacts & guardrails")
    L.append("")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`; metrics JSON: `research/freebuff_runs/{STEM}.json`; report MD: `research/freebuff_runs/{STEM}.md`; 5-line summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.")
    L.append("- Guardrails: zero `translated_main_fair` rows; ET `slate_date` joins everywhere; Nov 28-29 excluded; full Dec-2026 F3 coverage audited from quote_time_log + results.jsonl; maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask<=L); `data/odds_hist.db` opened ?mode=ro audit only (zero writes); no master.db/pm.db/snapshots.db/-wal/-shm; no live wiring, bets, APIs, secrets, or git push.")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L) + "\n")


def append_master(res):
    if os.environ.get("FBQ582_SMOKE"):
        log("SMOKE mode: skipping MASTER_FINDINGS append")
        return
    g = res["gates"]
    cov = res["data_coverage"]
    r65 = ((res.get("f3_single", {}).get("models", {}) or {}).get("35_65", {}) or {}).get("ALL_YES", {})
    lines = [
        f"## FBQ-582 verified summary ({datetime.now(ET).strftime('%Y-%m-%d')})",
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); NHL PP1 linemate (Points/Goals/Assists/SOG) joint copula conditioned on opponent PIM/PK% vs real-vig B1_market_close + F3 Dec-2026 real Kalshi asks; global F3 coverage gate={cov['f3_coverage_gate']} (Dec ET dates={cov['global_f3']['quote_time_log_dec_et_dates']}, ticker-sides={cov['global_f3']['quote_time_log_dec_ticker_sides']:,}); KXNHLSOG F3 rows=0; F3 real pair-combo asks absent on 15+ dates.",
        f"2. **Historical F1/F2 OOS vs B1_market_close (product of real-vig fair leg closes; translated_main_fair used=0):** contract legs={cov['hist_rows_after_filters']:,} (PP1 legs={cov['hist_pp1_rows']:,}); PP1 pairs={json.dumps(cov['hist_pair_counts'])}; formal tests={res['formal_summary']['n_tests']}, BH q<=0.05 gid={res['formal_summary']['n_q_bh_gid_le05']}, date={res['formal_summary']['n_q_bh_date_le05']}, Holm gid={res['formal_summary']['n_holm_gid_le05']}; deployable_hits={len(g['deployable_hits'])}.",
        f"3. **Empirical PP1 pair mechanism:** excess joint hit over independence = points {fmt((res.get('raw_mech',{}).get('points') or {}).get('excess_joint'),4)}, goals {fmt((res.get('raw_mech',{}).get('goals') or {}).get('excess_joint'),4)}, assists {fmt((res.get('raw_mech',{}).get('assists') or {}).get('excess_joint'),4)}, SOG {fmt((res.get('raw_mech',{}).get('sog') or {}).get('excess_joint'),4)}; F3 PP1 pair calibration n={res.get('f3_pairs',{}).get('n_pairs')} dates={res.get('f3_pairs',{}).get('n_dates')}; F3 single-leg KXNHLPTS 35-65c ALL_YES n={r65.get('n',0)} taker ROI={fmt(r65.get('taker_roi_ceil'),4)} CI_gid={ci_txt(r65.get('roi_ci_gid'),4)}.",
        f"4. **Maker sim & guardrails:** maker_fill_simulator.py on fbq404_work/shadow_sim.parquet NHL KXNHLPTS YES rows={res['maker_sim'].get('n_rows_nhl_pts_yes')}, dates={res['maker_sim'].get('n_dates')} (<15 diagnostic) strict min ask<=L fill-conditional AS/ROI priced; zero translated_main_fair rows; ET slate_date everywhere, Nov28-29 excluded; data/odds_hist.db opened ?mode=ro audit only (zero writes); raw shadow_quotes.db not opened; frozen_evaluator+blind_recompute run on primary F3 proxy rows then temp preds deleted.",
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `research/freebuff_runs/{STEM}.json`, `research/freebuff_runs/{STEM}.md`, this 5-line append; no live wiring/API/secrets/bets/git push.",
    ]
    if os.path.exists(MASTER_PATH):
        try:
            txt = open(MASTER_PATH, encoding="utf-8", errors="ignore").read()
            if "## FBQ-582 verified summary" in txt:
                log("MASTER_FINDINGS already has FBQ-582 summary; skip duplicate append")
                return
        except Exception:
            pass
    with open(MASTER_PATH, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("Appended 5-line verified summary to MASTER_FINDINGS.md")


def main():
    log("FBQ-582 start")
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
    log("Building causal team panel (opponent PIM/PK%)...")
    team_all, team_meta = load_team_panel(box_team)
    team_meta["box_files_scanned"] = int(n_box)
    log(f"Team panel rows={len(team_all)}, seasons={team_meta['team_panel_seasons']}")
    log("Building causal player panel...")
    pf, pf_audit = build_player_panel(box_player, team_all)
    log(f"Player panel rows={len(pf)}, box appended={pf_audit['box_player_rows_added']}, pp1_frac={pf_audit['pp1_top3_frac']}")
    log("Loading historical real-vig legs + PP1 pairs...")
    hist, hist_audit = load_hist_legs(pf)
    pair_by_stat = {st: build_pairs(hist, st) for st in STATS}
    pair_counts = {st: int(len(v)) for st, v in pair_by_stat.items()}
    pairs = pd.concat([v for v in pair_by_stat.values() if len(v)], ignore_index=True) if any(len(v) for v in pair_by_stat.values()) else pd.DataFrame()
    pair_season_counts = {}
    for st, v in pair_by_stat.items():
        if len(v):
            pair_season_counts[st] = {str(k): int(n) for k, n in v.groupby("season").size().items()}
    log(f"Hist PP1 pairs: {pair_counts}")

    log("Auditing Dec-2026 F3 coverage + loading Kalshi maps + KXNHLPTS legs...")
    res_map, res_counts = load_results_map()
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y": list(res_map.values())})
    global_cov = global_f3_coverage(res_df)
    res_audit = results_dec_audit()
    combo_audit = audit_real_kalshi_combos_dec()
    kalshi_team_map, kalshi_games, kg_audit = load_kalshi_game_map(box_team)
    f3, f3_audit = load_f3_legs(pf, box_player, kalshi_team_map, res_map, global_cov)
    f3_coverage_gate = bool(
        global_cov["quote_time_log_dec_et_dates"] >= 15 and
        global_cov["quote_time_log_dec_ticker_sides"] >= 23000 and
        res_audit["results_dec_et_dates"] >= 15)
    f3_pair_real_asks_available = False  # real Dec pair-combo asks absent on 15+ dates
    log(f"F3 coverage: global_dec_ticker_sides={global_cov['quote_time_log_dec_ticker_sides']:,}, "
        f"dec_et_dates={global_cov['quote_time_log_dec_et_dates']}, gate={f3_coverage_gate}; "
        f"KXNHLPTS legs={len(f3)}, dates={f3_audit.get('legs_dates')}, pp1={f3_audit.get('legs_pp1')}")

    tests = []
    log("Running raw PP1 pair mechanism (points/goals/assists/sog)...")
    raw_mech = run_raw_pair_mechanism(pf, tests)
    log(f"Raw mechanism done; tests={len(tests)}")
    log("Running F1/F2 walk-forward OOS pair copulas vs B1_market_close...")
    hist_results = run_hist_pairs(pairs, tests)
    log(f"Hist OOS done; tests={len(tests)}")
    log("Running F3 PP1 pair calibration + single-leg KXNHLPTS proxy...")
    f3_pairs_df = build_f3_pairs(f3)
    f3_pairs = run_f3_pairs(f3_pairs_df, pairs, tests)
    f3_single, f3 = run_f3_single_leg(f3, hist, tests)
    log(f"F3 done; tests={len(tests)}; f3 pairs={len(f3_pairs_df)}")
    log("Running shadow_sim maker simulation...")
    maker_sim = run_maker_sim(f3, tests)
    log(f"Maker sim done; tests={len(tests)}")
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
        "pp1_top3_frac": pf_audit["pp1_top3_frac"],
        "hist_rows_after_filters": hist_audit["after_filters_rows"],
        "hist_stat_counts": hist_audit["stat_counts"],
        "hist_pp1_rows": hist_audit["pp1_rows"],
        "hist_pair_counts": pair_counts,
        "hist_pair_season_counts": pair_season_counts,
        "raw_pair_counts": {k: v.get("n_pairs") for k, v in raw_mech.items()},
        "hist_filters": {
            "nov_28_29_excluded": hist_audit["nov_28_29_excluded"],
            "books_lt2_excluded": hist_audit["books_lt2_excluded"],
            "ask_vig_fair_excluded": hist_audit["ask_vig_fair_excluded"],
            "translated_main_fair_rows_used": 0,
            "non_modal_excluded": hist_audit.get("non_modal_excluded"),
        },
        "global_f3": global_cov,
        "results_dec": res_audit,
        "real_kalshi_combos_dec": combo_audit,
        "f3_nhl_pts": f3_audit,
        "kalshi_game": kg_audit,
        "f3_coverage_gate": f3_coverage_gate,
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
            "f3_kxnhl_sog_available": False,
            "f3_pair_real_asks_available": f3_pair_real_asks_available,
            "et_slate_date_joins": True,
            "nov_28_29_excluded": True,
            "maker_sim": "maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask<=L)",
            "sqlite_opened": "data/odds_hist.db read-only (?mode=ro) audit only",
            "odds_hist_readonly_audit": odds_audit,
            "fs_nhl_base_present": False,
            "raw_nhl_pbp_available": False,
            "fs_nhl_panel_substituted": "fs_nhl_dataset.parquet + fs_nhl_contracts_features.parquet + nhl_box/*.json + team_games.pkl + games_analysis.pkl",
        },
        "feature_groups": {"PF_FEATURES": PF_FEATURES, "copulas": COPULAS, "marg_copulas": MARG_COPULAS},
        "data_coverage": data_coverage,
        "raw_mech": raw_mech,
        "hist_results": hist_results,
        "f3_pairs": f3_pairs,
        "f3_single": f3_single,
        "maker_sim": maker_sim,
        "formal_tests": tests,
        "formal_summary": formal_summary,
        "gates": compute_gates({"data_coverage": data_coverage}, tests, f3_pair_real_asks_available),
    }
    # drop non-serializable marginal models from hist_results before dump
    for f in ["F1", "F2"]:
        for st in STATS:
            if isinstance(res["hist_results"].get(f, {}).get(st), dict):
                res["hist_results"][f][st].pop("_marg", None)
    if os.environ.get("FBQ582_SMOKE"):
        log("SMOKE mode: skipping frozen_evaluator + blind_recompute")
        fsum, blind = {"variant": "SMOKE_SKIPPED"}, None
    else:
        log("Running frozen evaluator + blind recompute...")
        fsum, blind = run_frozen_eval(f3, "p_model", "FBQ582_PRIMARY_F3_KXNHLPTS_35_65")
    res["frozen_evaluator"] = fsum
    res["blind_recompute"] = blind
    res_json = to_jsonable(res)
    with open(JSON_PATH, "w") as fh:
        json.dump(res_json, fh, indent=1)
    res["_tests_by_id"] = {t["id"]: t for t in tests}
    write_report(res)
    append_master(res)
    for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
        if os.path.exists(pth):
            try:
                os.remove(pth)
            except Exception:
                pass
    g = res["gates"]
    r65 = ((res.get("f3_single", {}).get("models", {}) or {}).get("35_65", {}) or {}).get("ALL_YES", {})
    # compact completion summary
    top_cells = []
    for t in tests:
        if t.get("family") in ("FBQ582_HIST_DBRIER", "FBQ582_HIST_DLL") and (t.get("q_bh_p_gid") or 1) <= 0.05:
            top_cells.append({"id": t["id"], "est": t["est"], "q": t.get("q_bh_p_gid")})
    print(json.dumps({
        "study": STUDY,
        "verdict": g["verdict"],
        "EDGE": g["EDGE"],
        "DEPLOYABLE_FIX": g["DEPLOYABLE_FIX"],
        "hist_rows": data_coverage["hist_rows_after_filters"],
        "hist_pair_counts": pair_counts,
        "f3_legs": f3_audit.get("legs_after_ask_spread"),
        "f3_dates": f3_audit.get("legs_dates"),
        "f3_pp1_pairs": f3_pairs.get("n_pairs"),
        "f3_coverage_gate": f3_coverage_gate,
        "formal_tests": formal_summary["n_tests"],
        "bh_gid_le05": formal_summary["n_q_bh_gid_le05"],
        "deployable_hits": len(g["deployable_hits"]),
        "edge_hits": len(g["edge_hits"]),
        "f3_proxy_hits": len(g["f3_single_leg_proxy_hits"]),
        "maker_rows": maker_sim.get("n_rows_nhl_pts_yes"),
        "maker_dates": maker_sim.get("n_dates"),
        "f3_proxy_35_65_all_yes_n": r65.get("n"),
        "f3_proxy_35_65_taker_roi": r65.get("taker_roi_ceil"),
        "frozen_metrics": fsum.get("metrics"),
        "blind_result": (blind or {}).get("result"),
        "top_bh_hits_sample": top_cells[:8],
        "json": JSON_PATH,
        "md": MD_PATH,
    }, indent=1))
    log("FBQ-582 done")


if __name__ == "__main__":
    main()
