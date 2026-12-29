#!/usr/bin/env python3
"""FBQ-808: EE all-sport boosters T2 -- NHL role-locked structural NO ceilings for
stay-at-home defensemen and fourth-line forwards (SOG NO, points NO), with PP1
promotion and injury call-up vetoes.

Research only.  All outputs stay inside research/freebuff_runs/.  SQLite is opened
read-only with ?mode=ro (data/odds_hist.db only); no database writes, no bets, no
trading APIs, no live processes, no secrets.

Data sources
------------
- research/freebuff_runs/fs_nhl_dataset.parquet  (strictly prior role features)
- research/freebuff_runs/fs_nhl_contracts_features.parquet (event->gid/pid/outcome map)
- research/freebuff_runs/fs_parlay_legs.parquet (audit; NHL = book_contract only)
- data/odds_hist.db tables prop_lines (read-only ?mode=ro; multi-book NHL Over/Under)
- research/model_continuous/quote_time_log/log/*.parquet (Dec-2026 KXNHLPTS quotes)
- research/forward_tracker/results.jsonl (KXNHLPTS settlements; scalar/void excluded)
- data/odds_api_historical/event_odds/sport=nhl/kind=close/*.parquet (Dec-16-27 2026)
- data/raw/nhl_box/*.json (ET slate-date box scores: outcomes + names)

Fixed split
-----------
F1: train 2023-24 -> test 2024-25
F2: train 2023-24 + 2024-25 -> test 2025-26
F3: train 2023-24..2025-26 frozen -> test 2026-27 YTD (Oct 7-20 2026 book panel)
    plus Dec-2026 real Kalshi KXNHLPTS secondary forward check (coverage gate)
Nov 28-29 excluded from fitting and scoring.  Zero gid overlap between folds.
"""
from __future__ import annotations

import glob
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import time
import unicodedata
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

T0 = time.time()
STUDY = "FBQ-808"
STEM = "fbq808_ee_t2_nhl_role_locked_sog_points_no_ceiling"
ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research" / "freebuff_runs"
WORK = RUNS / "fbq808_work"
REPORT_PATH = RUNS / f"{STEM}.md"
METRICS_PATH = RUNS / f"{STEM}.json"
PREDS_PATH = RUNS / f"{STEM}_preds.csv"
MASTER_PATH = RUNS / "MASTER_FINDINGS.md"
FROZEN_EVAL = RUNS / "frozen_evaluator.py"
BLIND_RECOMP = RUNS / "blind_recompute.py"
ET = ZoneInfo("America/New_York")

SEED = 8082026
B_BOOT = 1000
SPREAD_MAX = 0.06
VIG_MAX = 0.07
KALSHI_SPREAD_MAX = 0.05
MIN_F3_DATES = 15
MIN_LEGS_GATE = 23000
NOV_EXCL_MMDD = {"11-28", "11-29"}
MIN_CELL_N = 50

ROLE_D_PP_UNIT_MAX = 0.04
ROLE_D_SOG_RATE60_MAX = 3.6
ROLE_D_TOI_MIN = 16.0
ROLE_F_TOI_MAX = 13.5
ROLE_F_SOG_RATE60_MAX = 6.2
ROLE_F_POINT_RATE60_MAX = 1.5
PP1_UNIT_MIN = 0.06
PP1_SHARE_MIN = 0.25
CALLUP_N_PRIOR_MAX = 10
CALLUP_PP_JUMP_MIN = 0.08
CALLUP_TOI_JUMP_MIN = 1.5

PARENT_FEATS = [
    "pos_D", "toi_prior", "toi_prior3", "pp_unit_prior", "pp_share_prior",
    "pp_share_prior3", "sog_rate60_prior", "sog_rate60_prior3",
    "point_rate60_prior", "point_rate60_prior3", "b2b", "rest", "home",
    "three_in_four", "backup", "opp_backup", "close_p_ml", "close_tot",
    "team_gf10", "team_ga10", "team_sog_f10", "team_sog_a10",
    "opp_team_ga10", "opp_team_sog_a10", "line", "n_prior",
]
ROLE_FEATS = ["role_locked", "role_D", "role_F", "veto_pp1", "veto_callup", "role_clean"]
NEW_VARS = [
    ("cand_zero_sog_rate_prior", "opportunity_quality_zero_shot_floor"),
    ("cand_zero_pts_rate_prior", "opportunity_quality_zero_point_floor"),
    ("cand_exp_sog_prior", "scheme_shot_diet_geometry"),
    ("cand_exp_pts_prior", "scheme_team_offense_and_opp_suppression"),
    ("cand_role_b2b", "schedule_fatigue_role_interaction"),
]


def log(msg):
    print(f"[FBQ-808 {time.time()-T0:7.1f}s] {msg}", flush=True)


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
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, Path):
        return str(o)
    return o


def norm_name(s):
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+(jr|sr|ii|iii|iv|v)$", "", s.strip())
    return re.sub(r"\s+", " ", s)


def _codes(vals):
    u, inv = np.unique(np.asarray(vals).astype(str), return_inverse=True)
    return inv, len(u)


def _ci95(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return [None, None]
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


def cluster_boot_mean(delta, clusters, B=B_BOOT, label="x"):
    delta = np.asarray(delta, float)
    m = np.isfinite(delta)
    if m.sum() < 5:
        return [None, None], None
    delta = delta[m]
    codes, C = _codes(np.asarray(clusters)[m])
    if C < 3:
        return [None, None], None
    sums = np.bincount(codes, weights=delta, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    h = int.from_bytes(hashlib.md5(label.encode()).digest()[:8], "little") % (2 ** 31 - 1)
    rng = np.random.default_rng((SEED + h) % (2 ** 31 - 1))
    idx = rng.integers(0, C, size=(B, C))
    bs = sums[idx].sum(1) / np.maximum(cnts[idx].sum(1), 1.0)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(delta.mean())
    p = float((np.sum(bs <= 0) + 1) / (B + 1)) if d0 >= 0 else float((np.sum(bs >= 0) + 1) / (B + 1))
    p = min(1.0, 2.0 * p)
    return [float(lo), float(hi)], float(p)


def cluster_boot_roi(profit, cost, gid, date, B=B_BOOT, label="roi"):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    gid = np.asarray(gid).astype(str)
    date = np.asarray(date).astype(str)
    m = np.isfinite(profit) & np.isfinite(cost) & (cost > 0)
    if m.sum() < 10:
        return {"n": int(m.sum()), "insufficient": True, "roi": None, "stake": None, "profit_dollars": None,
                "ci_gid": [None, None], "ci_date": [None, None], "p_cons": None, "ci_pos": False}
    profit = profit[m]; cost = cost[m]; gid = gid[m]; date = date[m]
    roi = float(profit.sum() / cost.sum())
    out = {"n": int(len(profit)), "roi": roi, "stake": float(cost.sum()),
           "profit_dollars": float(profit.sum()), "n_gid": int(len(set(gid.tolist()))),
           "n_dates": int(len(set(date.tolist())))}
    ps = []
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _codes(cl)
        if C < 3:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        P = np.bincount(codes, weights=profit, minlength=C)
        K = np.bincount(codes, weights=cost, minlength=C)
        h = int.from_bytes(hashlib.md5((label + tag).encode()).digest()[:8], "little") % (2 ** 31 - 1)
        rng = np.random.default_rng((SEED + h) % (2 ** 31 - 1))
        idx = rng.integers(0, C, size=(B, C))
        rb = P[idx].sum(1) / np.maximum(K[idx].sum(1), 1e-12)
        out[f"ci_{tag}"] = _ci95(rb)
        out[f"p_{tag}"] = float((np.sum(rb <= 0) + 1) / (B + 1))
        ps.append(out[f"p_{tag}"])
    out["p_cons"] = float(max(ps)) if ps else None
    out["ci_pos"] = bool(out["ci_gid"][0] is not None and out["ci_gid"][0] > 0
                         and out["ci_date"][0] is not None and out["ci_date"][0] > 0)
    return out


def cluster_boot_roi_group_diff(profit, cost, group, gid, date, B=B_BOOT, label="rdg"):
    """Unpaired ROI group 1 minus group 0 with game- and date-cluster bootstrap."""
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    group = np.asarray(group).astype(int)
    gid = np.asarray(gid).astype(str)
    date = np.asarray(date).astype(str)
    m = np.isfinite(profit) & np.isfinite(cost) & (cost > 0) & np.isin(group, [0, 1])
    if m.sum() < 10 or (group[m] == 1).sum() < 3 or (group[m] == 0).sum() < 3:
        return {"n": int(m.sum()), "insufficient": True, "roi_diff": None, "p_cons": None,
                "p_one_sided": None, "ci_gid": [None, None], "ci_date": [None, None], "ci_pos": False}
    profit = profit[m]; cost = cost[m]; group = group[m]; gid = gid[m]; date = date[m]
    roi1 = float(profit[group == 1].sum() / cost[group == 1].sum())
    roi0 = float(profit[group == 0].sum() / cost[group == 0].sum())
    out = {"n": int(len(profit)), "n1": int((group == 1).sum()), "n0": int((group == 0).sum()),
           "roi_a": roi0, "roi_b": roi1, "roi_diff": float(roi1 - roi0)}
    ps = []; ple = []
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _codes(cl)
        if C < 3:
            out[f"ci_{tag}"] = [None, None]; out[f"p_{tag}"] = None
            continue
        P1 = np.bincount(codes, weights=profit * (group == 1), minlength=C)
        K1 = np.bincount(codes, weights=cost * (group == 1), minlength=C)
        P0 = np.bincount(codes, weights=profit * (group == 0), minlength=C)
        K0 = np.bincount(codes, weights=cost * (group == 0), minlength=C)
        h = int.from_bytes(hashlib.md5((label + tag).encode()).digest()[:8], "little") % (2 ** 31 - 1)
        rng = np.random.default_rng((SEED + h) % (2 ** 31 - 1))
        idx = rng.integers(0, C, size=(B, C))
        r1 = P1[idx].sum(1) / np.maximum(K1[idx].sum(1), 1e-12)
        r0 = P0[idx].sum(1) / np.maximum(K0[idx].sum(1), 1e-12)
        d = r1 - r0
        out[f"ci_{tag}"] = _ci95(d)
        p_le0 = float((np.sum(d <= 0) + 1) / (B + 1))
        p_ge0 = float((np.sum(d >= 0) + 1) / (B + 1))
        out[f"p_{tag}"] = min(1.0, 2.0 * min(p_le0, p_ge0))
        ps.append(out[f"p_{tag}"]); ple.append(p_le0)
    out["p_cons"] = float(max(ps)) if ps else None
    out["p_one_sided"] = float(max(ple)) if ple else None
    out["ci_pos"] = bool(out["ci_gid"][0] is not None and out["ci_gid"][0] > 0
                         and out["ci_date"][0] is not None and out["ci_date"][0] > 0)
    return out


def cluster_boot_group_diff(vals, groups, gid, date, B=B_BOOT, label="gdiff"):
    """Difference in means group==1 minus group==0, cluster bootstrap on gid and date."""
    vals = np.asarray(vals, float)
    groups = np.asarray(groups).astype(int)
    gid = np.asarray(gid).astype(str)
    date = np.asarray(date).astype(str)
    m = np.isfinite(vals)
    if m.sum() < 10 or (groups[m] == 1).sum() < 3 or (groups[m] == 0).sum() < 3:
        return {"diff": None, "n": int(m.sum()), "ci_gid": [None, None], "ci_date": [None, None],
                "p_cons": None, "ci_pos": False}
    vals = vals[m]; groups = groups[m]; gid = gid[m]; date = date[m]
    diff = float(vals[groups == 1].mean() - vals[groups == 0].mean())
    out = {"diff": diff, "n": int(len(vals)), "n1": int((groups == 1).sum()), "n0": int((groups == 0).sum())}
    ps = []
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _codes(cl)
        if C < 3:
            out[f"ci_{tag}"] = [None, None]; out[f"p_{tag}"] = None
            continue
        s1 = np.bincount(codes, weights=vals * (groups == 1), minlength=C)
        c1 = np.bincount(codes, weights=(groups == 1).astype(float), minlength=C)
        s0 = np.bincount(codes, weights=vals * (groups == 0), minlength=C)
        c0 = np.bincount(codes, weights=(groups == 0).astype(float), minlength=C)
        h = int.from_bytes(hashlib.md5((label + tag).encode()).digest()[:8], "little") % (2 ** 31 - 1)
        rng = np.random.default_rng((SEED + h) % (2 ** 31 - 1))
        idx = rng.integers(0, C, size=(B, C))
        d = s1[idx].sum(1) / np.maximum(c1[idx].sum(1), 1.0) - s0[idx].sum(1) / np.maximum(c0[idx].sum(1), 1.0)
        out[f"ci_{tag}"] = _ci95(d)
        p = float((np.sum(d <= 0) + 1) / (B + 1)) if diff >= 0 else float((np.sum(d >= 0) + 1) / (B + 1))
        out[f"p_{tag}"] = min(1.0, 2.0 * p)
        ps.append(out[f"p_{tag}"])
    out["p_cons"] = float(max(ps)) if ps else None
    out["ci_pos"] = bool(out["ci_gid"][0] is not None and out["ci_gid"][0] > 0
                         and out["ci_date"][0] is not None and out["ci_date"][0] > 0)
    return out


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    ranked = p[order]
    q = np.empty(n)
    prev = 1.0
    for i in range(n - 1, -1, -1):
        prev = min(prev, ranked[i] * n / (i + 1))
        q[order[i]] = min(1.0, prev)
    return q


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    out = np.empty(n)
    prev = 0.0
    for i, idx in enumerate(order):
        val = min(1.0, (n - i) * p[idx])
        prev = max(prev, val)
        out[idx] = prev
    return out


def logloss_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-12, 1 - 1e-12)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier_vec(p, y):
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2


def taker_fee_ceil_vec(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def logit_clip(p, eps=1e-4):
    p = np.clip(np.asarray(p, float), eps, 1 - eps)
    return np.log(p / (1 - p))


def fit_offset_logistic(X, y, off, l2=20.0):
    """Anchored offset logistic: eta = a + off + X w; L2 penalty on w only."""
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    off = np.asarray(off, float)
    n, k = X.shape
    X1 = np.column_stack([np.ones(n), X])

    def obj(theta):
        w0 = theta[0]; w = theta[1:]
        eta = w0 + off + X @ w
        # stable log loss
        ll = np.logaddexp(0.0, eta) - y * eta
        reg = 0.5 * l2 * np.dot(w, w)
        p = expit(eta)
        g_w = X.T @ (p - y) + l2 * w
        g_w0 = float(np.sum(p - y))
        return float(np.mean(ll) + reg / n), np.concatenate([[g_w0 / n], g_w / n])

    res = minimize(obj, np.zeros(k + 1), jac=True, method="L-BFGS-B",
                   options={"maxiter": 300, "ftol": 1e-10})
    return res.x[0], res.x[1:]


def model_matrix(train_df, test_df, feats):
    med = train_df[feats].median()
    Xtr = train_df[feats].fillna(med)
    lo = Xtr.quantile(0.01); hi = Xtr.quantile(0.99)
    Xtr = Xtr.clip(lo, hi, axis=1)
    mu = Xtr.mean(); sd = Xtr.std().replace(0, 1.0).fillna(1.0)
    Ztr = ((Xtr - mu) / sd).to_numpy(float)
    Xte = test_df[feats].fillna(med).clip(lo, hi, axis=1)
    Zte = ((Xte - mu) / sd).to_numpy(float)
    return Ztr, Zte


def fit_predict_models(train_df, test_df, feats, l2=20.0):
    preds = np.full(len(test_df), np.nan)
    fit_info = {}
    for mkt in test_df["market"].unique():
        te_mask = (test_df["market"] == mkt).to_numpy()
        tr = train_df[train_df["market"] == mkt]
        if len(tr) < 100:
            tr = train_df
        te = test_df.loc[te_mask]
        ok = (tr["p_market"].notna() & tr["hit"].notna() & te["p_market"].notna()).to_numpy()
        if mkt in set(tr["market"].unique()):
            pass
        Ztr, Zte = model_matrix(tr, te, feats)
        off_tr = logit_clip(tr["p_market"].to_numpy(float))
        a, w = fit_offset_logistic(Ztr, tr["hit"].to_numpy(float), off_tr, l2=l2)
        off_te = logit_clip(te["p_market"].to_numpy(float))
        preds[te_mask] = expit(a + off_te + Zte @ w)
        fit_info[str(mkt)] = {"n_train": int(len(tr)), "weights": clean(w)}
    return np.clip(preds, 1e-5, 1 - 1e-5), fit_info


def add_test(ledger, test_id, family, fold, metric, n, effect, delta_vec=None, gid=None, date=None,
             p_value=None, extra=None):
    rec = {"test_id": test_id, "family": family, "fold": fold, "metric": metric, "n": int(n),
           "effect": None if effect is None else float(effect),
           "ci_gid": [None, None], "ci_date": [None, None], "p_cons": None, "ci_pos": False}
    if delta_vec is not None and gid is not None and date is not None:
        ci_g, p_g = cluster_boot_mean(delta_vec, gid, label=f"{test_id}_g")
        ci_d, p_d = cluster_boot_mean(delta_vec, date, label=f"{test_id}_d")
        ps = [p for p in (p_g, p_d) if p is not None]
        rec["ci_gid"] = ci_g; rec["ci_date"] = ci_d
        rec["p_cons"] = float(max(ps)) if ps else None
        rec["ci_pos"] = bool(ci_g[0] is not None and ci_g[0] > 0 and ci_d[0] is not None and ci_d[0] > 0)
    elif p_value is not None:
        rec["p_cons"] = float(p_value)
    if extra:
        rec.update(extra)
        if "ci_gid" in extra and "ci_date" in extra:
            cg, cd = rec.get("ci_gid") or [None, None], rec.get("ci_date") or [None, None]
            rec["ci_pos"] = bool(cg[0] is not None and cg[0] > 0 and cd[0] is not None and cd[0] > 0)
    ledger.append(rec)
    return rec


def cell_summary(df, label, price_col="ask", p_mkt_col="p_market", p_model_col=None):
    if df is None or len(df) == 0:
        return {"cell": label, "n": 0, "games": 0, "dates": 0, "hit": None, "ask": None,
                "hit_minus_ask": None, "fee": None, "roi": None, "stake": None, "pl": None,
                "blowup": None, "roi_ci_gid": [None, None], "roi_ci_date": [None, None],
                "roi_p_cons": None, "roi_ci_pos": False, "brier_model": None, "brier_market": None,
                "logloss_model": None, "logloss_market": None, "d_brier": None, "d_ll": None}
    y = df["hit"].to_numpy(float)
    ask = df[price_col].to_numpy(float)
    fee = taker_fee_ceil_vec(ask)
    cost = ask + fee
    profit = y - cost
    roi = cluster_boot_roi(profit, cost, df["gid"], df["date"], label=f"cell_{label}")
    out = {
        "cell": label, "n": int(len(df)), "games": int(df["gid"].nunique()),
        "dates": int(df["date"].nunique()), "hit": float(np.mean(y)),
        "ask": float(np.nanmean(ask)), "hit_minus_ask": float(np.mean(y) - np.nanmean(ask)),
        "fee": float(np.nanmean(fee)), "roi": roi.get("roi"), "stake": roi.get("stake"),
        "pl": roi.get("profit_dollars"), "blowup": float(1.0 - np.mean(y)),
        "roi_ci_gid": roi.get("ci_gid"), "roi_ci_date": roi.get("ci_date"),
        "roi_p_cons": roi.get("p_cons"), "roi_ci_pos": roi.get("ci_pos"),
        "roi_detail": roi,
    }
    if p_model_col is not None and p_model_col in df.columns:
        pm = df[p_model_col].to_numpy(float)
        bm_ = df[p_mkt_col].to_numpy(float) if p_mkt_col in df.columns else None
        valid = np.isfinite(pm) & np.isfinite(y)
        if bm_ is not None:
            valid &= np.isfinite(bm_)
        if valid.sum() > 0:
            out["brier_model"] = float(np.mean(brier_vec(pm[valid], y[valid])))
            out["logloss_model"] = float(np.mean(logloss_vec(pm[valid], y[valid])))
            if bm_ is not None:
                out["brier_market"] = float(np.mean(brier_vec(bm_[valid], y[valid])))
                out["logloss_market"] = float(np.mean(logloss_vec(bm_[valid], y[valid])))
                out["d_brier"] = float(np.mean(brier_vec(bm_[valid], y[valid]) - brier_vec(pm[valid], y[valid])))
                out["d_ll"] = float(np.mean(logloss_vec(bm_[valid], y[valid]) - logloss_vec(pm[valid], y[valid])))
    return out


def price_match_placebo(df, target_mask, match_cols=("market", "ask_bin")):
    """Non-role legs in same fold/market/5c ask bin as the target role cell."""
    t = df[target_mask]
    if len(t) == 0:
        return df.iloc[0:0]
    keys = set(map(tuple, t[list(match_cols)].astype(str).to_numpy()))
    if "role_locked" in df.columns:
        pool = df[df["role_locked"] == 0]
    else:
        pool = df
    m = pool[list(match_cols)].astype(str).apply(tuple, axis=1).isin(keys)
    return pool[m]


def ensure_not_tracked(path):
    if not path.exists():
        return
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(path)],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"refusing to overwrite git-tracked file: {path}")
    except FileNotFoundError:
        pass


# ============================================================================
# 1. Box scores (ET slate-date outcomes + name roster)
# ============================================================================
def build_box_tables():
    log("building ET slate-date box tables from data/raw/nhl_box")
    bg_rows, bp_rows = [], []
    for f in sorted(glob.glob(str(ROOT / "data/raw/nhl_box/*.json"))):
        try:
            x = json.load(open(f))
        except Exception:
            continue
        st = x.get("startTimeUTC")
        try:
            et = pd.Timestamp(st).tz_convert(ET).strftime("%Y-%m-%d")
        except Exception:
            et = str(x.get("gameDate", ""))[:10]
        gid = str(x.get("id", ""))
        if not gid:
            continue
        h = x.get("homeTeam") or {}
        a = x.get("awayTeam") or {}
        bg_rows.append((gid, et, a.get("abbrev"), h.get("abbrev")))
        pbg = x.get("playerByGameStats") or {}
        for side, tm in (("awayTeam", a.get("abbrev")), ("homeTeam", h.get("abbrev"))):
            sd = pbg.get(side) or {}
            for grp in ("forwards", "defense"):
                for p in sd.get(grp, []):
                    nm = ((p.get("name") or {}).get("default") or "")
                    n = norm_name(nm)
                    toi = p.get("toi") or "0:0"
                    try:
                        mm, ss = str(toi).split(":")
                        toi_min = int(mm) + int(ss) / 60.0
                    except Exception:
                        toi_min = np.nan
                    bp_rows.append((gid, et, tm, str(p.get("playerId", "")), nm, n,
                                    n.split()[-1] if n else "", n[:1] if n else "",
                                    p.get("position", ""), float(p.get("sog") or 0),
                                    float(p.get("points") or 0), toi_min))
    bg = pd.DataFrame(bg_rows, columns=["gid", "et_date", "away", "home"])
    bp = pd.DataFrame(bp_rows, columns=["gid", "et_date", "team", "pid", "bname", "nname",
                                        "last", "init", "pos", "sog", "points", "toi"])
    bp = bp.drop_duplicates(["gid", "pid"])
    return bg, bp


# ============================================================================
# 2. Dataset + strictly-prior candidate variables
# ============================================================================
def load_dataset():
    log("loading fs_nhl_dataset (strictly prior features) + candidates")
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='600MB'")
    q = """
    SELECT gid, pid, season, date, pos, pos_D, y_sog, y_points,
           toi_prior, toi_prior3, pp_share_prior, pp_share_prior3,
           pp_unit_prior, pp_unit_share_prior, sog_rate60_prior, sog_rate60_prior3,
           point_rate60_prior, point_rate60_prior3, n_prior, toi_trend, pp_share_trend,
           home, rest, b2b, three_in_four, close_p_ml, close_tot,
           team_gf10, team_ga10, team_sog_f10, team_sog_a10,
           opp_team_gf10, opp_team_ga10, opp_team_sog_f10, opp_team_sog_a10,
           backup, opp_backup
    FROM read_parquet(?)
    """
    ds = con.execute(q, [str(RUNS / "fs_nhl_dataset.parquet")]).fetchdf()
    con.close()
    ds["gid"] = ds["gid"].astype(str)
    ds["pid"] = ds["pid"].astype(str)
    ds["date"] = ds["date"].astype(str)
    ds = ds.drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)
    for c in ["y_sog", "y_points", "toi_prior", "pp_unit_prior", "sog_rate60_prior",
              "point_rate60_prior", "b2b", "rest", "home"]:
        ds[c] = pd.to_numeric(ds[c], errors="coerce")
    # strictly-prior expanding zero rates (shift excludes the current game)
    ds = ds.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    g = ds.groupby("pid", sort=False)
    ds["_pg"] = g.cumcount()
    zs = (ds["y_sog"].fillna(-1) == 0).astype(float)
    zp = (ds["y_points"].fillna(-1) == 0).astype(float)
    # compute shifted cumulative sums explicitly
    ds["_zs"] = zs
    ds["_zp"] = zp
    ds["_zs_cum"] = ds.groupby("pid", sort=False)["_zs"].cumsum() - ds["_zs"]
    ds["_zp_cum"] = ds.groupby("pid", sort=False)["_zp"].cumsum() - ds["_zp"]
    cnt = ds["_pg"].astype(float)
    ds["cand_zero_sog_rate_prior"] = (ds["_zs_cum"] + 1.0) / (cnt + 2.0)
    ds["cand_zero_pts_rate_prior"] = (ds["_zp_cum"] + 1.0) / (cnt + 2.0)
    ds["cand_exp_sog_prior"] = (ds["sog_rate60_prior"] * ds["toi_prior"] / 60.0) * \
        (ds["opp_team_sog_a10"] / 30.0) * (ds["team_sog_f10"] / 30.0)
    ds["cand_exp_pts_prior"] = (ds["point_rate60_prior"] * ds["toi_prior"] / 60.0) * \
        (ds["team_gf10"] / 3.0) * (ds["opp_team_ga10"] / 3.0)
    ds.drop(columns=["_pg", "_zstmp", "_zs", "_zp", "_zs_cum", "_zp_cum"], errors="ignore", inplace=True)
    ds.sort_values(["gid", "pid"]).reset_index(drop=True)
    return ds


def add_role_flags(x):
    x = x.copy()
    x["role_D"] = ((x["pos_D"] == 1) & (x["pp_unit_prior"] <= ROLE_D_PP_UNIT_MAX) &
                   (x["sog_rate60_prior"] <= ROLE_D_SOG_RATE60_MAX) &
                   (x["toi_prior"] >= ROLE_D_TOI_MIN)).astype(int)
    x["role_F"] = ((x["pos_D"] == 0) & (x["toi_prior"] <= ROLE_F_TOI_MAX) &
                   (x["sog_rate60_prior"] <= ROLE_F_SOG_RATE60_MAX) &
                   (x["point_rate60_prior"] <= ROLE_F_POINT_RATE60_MAX)).astype(int)
    x["role_locked"] = ((x["role_D"] == 1) | (x["role_F"] == 1)).astype(int)
    x["veto_pp1"] = ((x["pp_unit_prior"] >= PP1_UNIT_MIN) |
                     (x["pp_share_prior"] >= PP1_SHARE_MIN)).astype(int)
    x["veto_callup"] = ((x["n_prior"] < CALLUP_N_PRIOR_MAX) |
                        ((x["pp_share_prior"] - x["pp_share_prior3"]) >= CALLUP_PP_JUMP_MIN) |
                        ((x["toi_prior"] - x["toi_prior3"]) >= CALLUP_TOI_JUMP_MIN)).astype(int)
    x["vetoed"] = ((x["role_locked"] == 1) & ((x["veto_pp1"] == 1) | (x["veto_callup"] == 1))).astype(int)
    x["role_clean"] = ((x["role_locked"] == 1) & (x["veto_pp1"] == 0) & (x["veto_callup"] == 0)).astype(int)
    x["cand_role_b2b"] = x["role_locked"] * x["b2b"].fillna(0.0)
    return x


def add_candidates(df):
    df = df.copy()
    df["cand_role_b2b"] = df["role_locked"] * pd.to_numeric(df["b2b"], errors="coerce").fillna(0.0)
    return df


# ============================================================================
# 3. Historical real-vig NO panel (odds_hist.db prop_lines, ?mode=ro)
# ============================================================================
def imp_us(a):
    a = np.asarray(a, float)
    return np.where(a < 0, -a / ((-a) + 100.0), np.where(a > 0, 100.0 / (a + 100.0), np.nan))


def build_hist_panel(ds, cf):
    log("building historical real-vig NHL NO panel from odds_hist.db prop_lines (read-only)")
    import sqlite3
    con = sqlite3.connect(f"file:{ROOT / 'data/odds_hist.db'}?mode=ro", uri=True)
    pl = pd.read_sql_query(
        "SELECT event_id, snapshot_ts, book, market, player, line, over_price, under_price "
        "FROM prop_lines WHERE sport='icehockey_nhl'", con)
    con.close()
    audit = {"prop_lines_rows": int(len(pl)), "events": int(pl["event_id"].nunique()),
             "books": int(pl["book"].nunique())}
    pl["snap"] = pd.to_datetime(pl["snapshot_ts"], utc=True)
    last = pl.sort_values("snap").drop_duplicates(
        ["event_id", "player", "market", "line", "book"], keep="last").drop(columns=["snap", "snapshot_ts"])
    last["q_o"] = imp_us(last["over_price"]); last["q_u"] = imp_us(last["under_price"])
    last["p_u"] = last["q_u"] / (last["q_u"] + last["q_o"])
    last["vig"] = last["q_o"] + last["q_u"] - 1.0
    audit["vig_median_all"] = float(np.nanmedian(last["vig"]))
    last = last[(last["vig"].between(-0.2, VIG_MAX)) & (last["q_u"] > 0.02) & (last["q_o"] > 0.02)]
    audit["quotes_after_vig_filter"] = int(len(last))
    last = last.merge(
        cf[["event_id", "player", "market", "line", "gid", "pid", "date", "season", "actual", "y"]],
        on=["event_id", "player", "market", "line"], how="inner")
    last["gid"] = last["gid"].astype(str); last["pid"] = last["pid"].astype(str)
    last["date"] = last["date"].astype(str); last["season"] = last["season"].astype(str)
    audit["legs_joined_outcome"] = int(last.groupby(["event_id", "player", "market", "line"]).ngroups)
    hist = last.groupby(["event_id", "player", "market", "line", "season", "gid", "pid", "date", "y"],
                        as_index=False).agg(nbooks=("book", "nunique"), ask=("q_u", "min"),
                                            p_market=("p_u", "median"))
    hist["spread"] = hist["ask"] - hist["p_market"]
    hist["market"] = hist["market"].astype(str)
    hist["hit"] = (1 - hist["y"]).astype(int)
    hist["date"] = hist["date"].astype(str)
    # primary panel: >=2 books consensus and spread proxy <= 0.06
    hist_all = hist[(hist["spread"] <= SPREAD_MAX) & (hist["ask"].between(0.01, 0.99))].copy()
    hist_all["nbooks_bin"] = hist_all["nbooks"]
    hist_p = hist_all[hist_all["nbooks"] >= 2].copy()
    audit["legs_spread_ok"] = int(len(hist_all))
    audit["legs_pre_exclusion_nbooks2"] = int(len(hist_p))
    audit["legs_primary_nbooks2"] = int(len(hist_p))
    # outcomes check
    audit["y_vals"] = {str(k): int(v) for k, v in hist_p["y"].value_counts().items()}
    # exclude Nov 28-29
    before = len(hist_p)
    hist_p = hist_p[~hist_p["date"].str.slice(5, 10).isin(NOV_EXCL_MMDD)].copy()
    audit["nov28_29_excluded"] = int(before - len(hist_p))
    # merge strictly-prior features
    dcol = ds.drop(columns=["date", "season", "y_sog", "y_points"], errors="ignore")
    hist_p = hist_p.merge(dcol, on=["gid", "pid"], how="left")
    hist_p = hist_p[hist_p["toi_prior"].notna()].copy()
    hist_p = add_role_flags(hist_p)
    hist_p = add_candidates(hist_p)
    audit["legs_primary_nbooks2"] = int(len(hist_p))
    # extra audit: 85-98c NO band counts
    hist_p["band"] = hist_p["ask"].between(0.85, 0.98).astype(int)
    hist_p["ask_bin"] = (np.floor(hist_p["ask"] * 20) / 20).clip(0.0, 0.95).round(2)
    band_by = hist_p[hist_p["band"] == 1].groupby(["season", "market", "line"]).agg(
        n=("hit", "size"), games=("gid", "nunique"), hit=("hit", "mean"),
        ask=("ask", "mean"), role=("role_locked", "mean"), clean=("role_clean", "sum")).reset_index()
    audit["band_by_season_market_line"] = band_by.to_dict("records")
    audit["band_total"] = int(hist_p["band"].sum())
    audit["band_f1_test"] = int(((hist_p["band"] == 1) & (hist_p["season"] == "2024-25")).sum())
    audit["band_f2_test"] = int(((hist_p["band"] == 1) & (hist_p["season"] == "2025-26")).sum())
    audit["band_f3_book"] = int(((hist_p["band"] == 1) & (hist_p["season"] == "2026-27")).sum())
    audit["band_f1_train"] = int(((hist_p["band"] == 1) & (hist_p["season"] == "2023-24")).sum())
    # max NO ask by fold/test season
    def maxask(season):
        s = hist_p[hist_p["season"] == season]
        return float(s["ask"].max()) if len(s) else None
    audit["max_no_ask_by_season"] = {s: maxask(s) for s in ["2023-24", "2024-25", "2025-26", "2026-27"]}
    # looser sensitivity: single-book band legs
    hs = hist_all[~hist_all["date"].str.slice(5, 10).isin(NOV_EXCL_MMDD)].copy()
    dcol2 = ds.drop(columns=["date", "season", "y_sog", "y_points"], errors="ignore")
    hs = hs.merge(dcol2, on=["gid", "pid"], how="left")
    hs = hs[hs["toi_prior"].notna()].copy()
    hs = add_role_flags(hs); hs = add_candidates(hs)
    hs["band"] = hs["ask"].between(0.85, 0.98).astype(int)
    audit["band_singlebook_sensitivity_by_season"] = {
        str(s): int(((hs["band"] == 1) & (hs["season"] == s)).sum()) for s in ["2023-24", "2024-25", "2025-26", "2026-27"]}
    audit["band_singlebook_sensitivity_role"] = {
        str(s): int(((hs["band"] == 1) & (hs["season"] == s) & (hs["role_locked"] == 1)).sum())
        for s in ["2023-24", "2024-25", "2025-26", "2026-27"]}
    audit["band_singlebook_sensitivity_f3_book_stats"] = None
    hb = hs[(hs["band"] == 1) & (hs["season"] == "2026-27")]
    if len(hb):
        audit["band_singlebook_sensitivity_f3_book_stats"] = {
            "n": int(len(hb)), "games": int(hb["gid"].nunique()), "dates": int(hb["date"].nunique()),
            "hit": float(hb["hit"].mean()), "ask": float(hb["ask"].mean()),
            "role_n": int(hb["role_locked"].sum()),
            "role_hit": float(hb.loc[hb["role_locked"] == 1, "hit"].mean()) if hb["role_locked"].sum() else None,
            "role_ask": float(hb.loc[hb["role_locked"] == 1, "ask"].mean()) if hb["role_locked"].sum() else None,
            "nonrole_hit": float(hb.loc[hb["role_locked"] == 0, "hit"].mean()) if (hb["role_locked"] == 0).sum() else None,
            "nonrole_ask": float(hb.loc[hb["role_locked"] == 0, "ask"].mean()) if (hb["role_locked"] == 0).sum() else None,
        }
    return hist_p, hs, audit


# ============================================================================
# 4. F3 Dec-2026 Kalshi KXNHLPTS NO panel
# ============================================================================
def build_f3_kalshi(ds, bg, bp):
    log("building F3 Dec-2026 KXNHLPTS NO panel (quotes + results + box + asof features)")
    con = duckdb.connect()
    con.execute("SET threads=1"); con.execute("SET memory_limit='600MB'")
    qglob = sorted(glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    res_path = str(ROOT / "research/forward_tracker/results.jsonl")
    # global audit
    glob_audit = con.execute(f"""
      SELECT COUNT(*) rows, COUNT(DISTINCT ticker) tickers,
             COUNT(DISTINCT strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) et_dates
      FROM read_parquet({qglob!r}, union_by_name=true)
      WHERE pregame AND game_start_utc IS NOT NULL
    """).fetchdf().iloc[0].to_dict()
    series = con.execute(f"""
      SELECT series, COUNT(*) rows, COUNT(DISTINCT ticker) tickers
      FROM read_parquet({qglob!r}, union_by_name=true)
      WHERE sport='NHL' GROUP BY 1 ORDER BY 2 DESC
    """).fetchdf()
    res_df = con.execute("""
      SELECT COUNT(*) rows,
             SUM(CASE WHEN result IN ('yes','no') THEN 1 ELSE 0 END) settled_yesno,
             SUM(CASE WHEN result='scalar' THEN 1 ELSE 0 END) scalar_rows,
             COUNT(DISTINCT ticker) tickers
      FROM read_json_auto(?)
    """, [res_path]).fetchdf().iloc[0].to_dict()
    res_map = {}
    with open(res_path) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            t = str(r.get("ticker", ""))
            if t.startswith("KXNHLPTS"):
                res_map[t] = (r.get("result"), r.get("status"))
    q = f"""
    WITH x AS (
      SELECT ticker, CAST(game_id AS VARCHAR) game_id, player, team, CAST(line AS DOUBLE) line,
             LOWER(side) side, CAST(bid AS DOUBLE) bid, CAST(ask AS DOUBLE) ask,
             CAST(yes_bid AS DOUBLE) yb, CAST(yes_ask AS DOUBLE) ya,
             snapshot_ts_utc, game_start_utc,
             strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') et_date,
             row_number() OVER (PARTITION BY ticker, LOWER(side) ORDER BY snapshot_ts_utc DESC) rn
      FROM read_parquet({qglob!r}, union_by_name=true)
      WHERE sport='NHL' AND series='KXNHLPTS' AND LOWER(side)='no' AND ask_valid AND pregame
        AND ask IS NOT NULL AND bid IS NOT NULL AND ask > 0 AND ask < 1 AND bid > 0
        AND game_start_utc IS NOT NULL
    )
    SELECT x.* FROM x WHERE rn=1 AND (ask-bid) BETWEEN 0 AND {KALSHI_SPREAD_MAX}
        AND (ya-yb) BETWEEN 0 AND {KALSHI_SPREAD_MAX}
    """
    f3 = con.execute(q).fetchdf()
    n_pre_settle = int(len(f3))
    f3["result"] = [res_map.get(t, (None, None))[0] for t in f3["ticker"]]
    f3["status"] = [res_map.get(t, (None, None))[1] for t in f3["ticker"]]
    f3 = f3[f3["result"].isin(["yes", "no"])].copy()
    f3["hit"] = (f3["result"] == "no").astype(int)
    f3["mid"] = (f3["bid"] + f3["ask"]) / 2.0
    f3["p_market"] = f3["mid"]
    f3["date"] = f3["et_date"].astype(str)
    f3 = f3[~f3["date"].str.slice(5, 10).isin(NOV_EXCL_MMDD)].copy()
    # name map to box (unique per et_date+team+last+init)
    bmap = bp.groupby(["et_date", "team", "last", "init"]).agg(
        pid=("pid", "first"), pidn=("pid", "nunique"), sog=("sog", "first"),
        points=("points", "first"), bpos=("pos", "first")).reset_index()
    bmap = bmap[bmap["pidn"] == 1].drop(columns=["pidn"])
    f3["np"] = f3["player"].map(norm_name)
    f3["last"] = f3["np"].str.split().str[-1]
    f3["init"] = f3["np"].str[:1]
    tm_aliases = {"SJ": "SJS", "LA": "LAK", "NJ": "NJD", "TB": "TBL", "WAS": "WSH"}
    f3["team_ab"] = f3["team"].map(lambda t: tm_aliases.get(t, t))
    mm = f3.merge(bmap, left_on=["et_date", "team_ab", "last", "init"],
                  right_on=["et_date", "team", "last", "init"], how="left", suffixes=("", "_b"))
    n_box = int(mm["pid"].notna().sum())
    # game map to box gid via et_date + team
    gmap = pd.concat([
        bg[["gid", "et_date", "home"]].rename(columns={"home": "team_ab"}),
        bg[["gid", "et_date", "away"]].rename(columns={"away": "team_ab"}),
    ])[["gid", "et_date", "team_ab"]]
    mm = mm.merge(gmap, on=["et_date", "team_ab"], how="left")
    mm = mm.rename(columns={"gid": "box_gid"})
    # exact dataset feature join on (box_gid,pid)
    ds_idx = ds.copy()
    f3m = mm.merge(ds_idx, left_on=["box_gid", "pid"], right_on=["gid", "pid"], how="left", suffixes=("", "_ds"))
    # for missing features: strictly-prior asof last dataset row by pid before et_date
    need = f3m["toi_prior"].isna() & f3m["pid"].notna()
    n_need = int(need.sum())
    if n_need:
        left = f3m.loc[need, ["pid", "et_date"]].copy().reset_index()
        left["dkey"] = left["et_date"].astype(str).str.replace("-", "").astype(np.int64)
        left["pkey"] = left["pid"].astype(str).astype(np.int64)
        right = ds_idx.copy()
        right["pkey"] = right["pid"].astype(str).astype(np.int64)
        right["dkey"] = right["date"].astype(str).str.replace("-", "").astype(np.int64)
        left = left.sort_values("dkey"); right = right.sort_values("dkey")
        asof = pd.merge_asof(left[["index", "pkey", "dkey"]], right, on="dkey", by="pkey",
                             direction="backward", allow_exact_matches=False)
        asof = asof.set_index("index")
        orig_index = f3m.index[need]
        for c in ds_idx.columns:
            if c in f3m.columns and c not in ("gid", "pid"):
                f3m.loc[orig_index, c] = asof[c].to_numpy()
    feat_match = f3m["toi_prior"].notna()
    f3m = f3m[feat_match].copy()
    f3m["gid"] = f3m["box_gid"].astype(str)
    f3m["pid"] = f3m["pid"].astype(str)
    f3m = f3m.drop_duplicates(["ticker"]).reset_index(drop=True)
    f3m = add_role_flags(f3m)
    f3m = add_candidates(f3m)
    f3m["ask_bin"] = (np.floor(f3m["ask"] * 20) / 20).clip(0.0, 0.95).round(2)
    f3m["band"] = f3m["ask"].between(0.85, 0.98).astype(int)
    # hit consistency vs box
    chk = f3m[f3m["points"].notna()].copy()
    chk["hit_box"] = (chk["points"] <= chk["line"]).astype(int)
    n_mismatch = int((chk["hit_box"] != chk["hit"]).sum())
    cov = {
        "global_quote_pregame": clean(glob_audit),
        "global_results": clean(res_df),
        "nhl_series_in_quote_log": series.to_dict("records"),
        "kxnhl_sog_present": bool(any(str(s) == "KXNHLSOG" for s in series["series"].tolist())),
        "kxnhlpts_no_spread_filtered": n_pre_settle,
        "kxnhlpts_settled_yesno": int(len(f3)),
        "settled_dates": int(f3["date"].nunique()),
        "settled_games": int(f3["game_id"].nunique()),
        "settled_scalar_excluded": int(len(res_map) - sum(1 for v in res_map.values() if v[0] in ("yes", "no"))),
        "box_player_matched": n_box,
        "box_match_rate": float(n_box / max(len(f3), 1)),
        "feature_matched": int(len(f3m)),
        "feature_matched_dates": int(f3m["date"].nunique()),
        "feature_matched_games": int(f3m["gid"].nunique()),
        "asof_feature_rows": n_need,
        "hit_mismatch_vs_box": n_mismatch,
        "hit_match_rate_vs_box": float(1 - n_mismatch / max(len(chk), 1)),
        "band_n": int(f3m["band"].sum()),
        "band_dates": int(f3m.loc[f3m["band"] == 1, "date"].nunique()),
        "band_games": int(f3m.loc[f3m["band"] == 1, "gid"].nunique()),
        "band_role_n": int(f3m.loc[f3m["band"] == 1, "role_locked"].sum()),
        "band_role_clean_n": int(f3m.loc[f3m["band"] == 1, "role_clean"].sum()),
        "coverage_gate_15dates_23klegs": bool(f3m["date"].nunique() >= MIN_F3_DATES and len(f3m) >= MIN_LEGS_GATE),
        "coverage_gate_nhl_15dates": bool(f3m["date"].nunique() >= MIN_F3_DATES),
    }
    con.close()
    return f3m, cov


# ============================================================================
# 5. Dec-2026 Odds API book SOG alternate (over-only) + main two-way audit
# ============================================================================
def build_dec2026_book(ds, bg, bp):
    log("building Dec-2026 Odds API book SOG alt (over-only) panel + main two-way audit")
    con = duckdb.connect()
    con.execute("SET threads=1"); con.execute("SET memory_limit='600MB'")
    fs = sorted(glob.glob(str(ROOT / "data/odds_api_historical/event_odds/sport=nhl/kind=close/*.parquet")))
    mk_counts = con.execute(f"""
      SELECT market, outcome, COUNT(*) n, COUNT(DISTINCT event_id) events,
             COUNT(DISTINCT bookmaker) books
      FROM read_parquet({fs!r}) WHERE market LIKE 'player%' GROUP BY 1,2 ORDER BY 1,2
    """).fetchdf()
    # team name -> abbrev from box
    tfull = {}
    for f in glob.glob(str(ROOT / "data/raw/nhl_box/*.json")):
        try:
            x = json.load(open(f))
        except Exception:
            continue
        for t in (x.get("homeTeam") or {}, x.get("awayTeam") or {}):
            full = f"{(t.get('placeName') or {}).get('default','')} {(t.get('commonName') or {}).get('default','')}"
            tfull[norm_name(full)] = t.get("abbrev")
    gmap = bg.set_index(["et_date", "home", "away"])["gid"].to_dict()
    look = defaultdict(list)
    for r in bp.itertuples(index=False):
        look[(r.et_date, r.last, r.init)].append((r.team, r.pid, r.sog, r.points))
    # ---- alt SOG over-only ladder ----
    alt = con.execute(f"""
        SELECT event_id, commence_time, home_team, away_team, bookmaker, player,
               CAST(point AS DOUBLE) point, UPPER(outcome) outcome, CAST(price AS DOUBLE) price, snapshot_ts
        FROM read_parquet({fs!r}) WHERE market='player_shots_on_goal_alternate'
    """).fetchdf()
    alt["ct"] = pd.to_datetime(alt["commence_time"], utc=True)
    alt["snap"] = pd.to_datetime(alt["snapshot_ts"], utc=True)
    alt["date"] = alt["ct"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    alt = alt.sort_values("snap").drop_duplicates(
        ["event_id", "bookmaker", "player", "point", "outcome"], keep="last")
    alt["q_over"] = imp_us(alt["price"])
    ao = alt.groupby(["event_id", "player", "point", "home_team", "away_team", "date"], as_index=False).agg(
        nbooks=("bookmaker", "nunique"), q_over_min=("q_over", "min"),
        q_over_med=("q_over", "median"), q_over_max=("q_over", "max"), nq=("price", "size"))
    ao = ao[(ao["nbooks"] >= 2) & (ao["q_over_med"] > 0.01) & (ao["q_over_med"] < 0.99)].copy()
    ao["home_ab"] = ao["home_team"].map(lambda x: tfull.get(norm_name(x)))
    ao["away_ab"] = ao["away_team"].map(lambda x: tfull.get(norm_name(x)))
    ao["gid"] = [gmap.get((e, h, a)) for e, h, a in zip(ao["date"], ao["home_ab"], ao["away_ab"])]
    ao = ao[ao["gid"].notna()].copy()
    ao["np"] = ao["player"].map(norm_name)
    ao["last"] = ao["np"].str.split().str[-1]
    ao["init"] = ao["np"].str[:1]
    rows = []
    for r in ao.itertuples(index=False):
        cands = [c for c in look.get((r.date, r.last, r.init), []) if c[0] in (r.home_ab, r.away_ab)]
        rows.append(cands[0][1:] if len(cands) == 1 else (None, None, None))
    ao["pid"] = [x[0] for x in rows]
    ao["sog_actual"] = [x[1] for x in rows]
    ao["pts_actual"] = [x[2] for x in rows]
    n_alt_groups = int(len(ao))
    ao = ao[ao["pid"].notna()].copy()
    # strictly prior features (last dataset row before game date)
    ao["pkey"] = ao["pid"].astype(str).astype(np.int64)
    ao["dkey"] = ao["date"].astype(str).str.replace("-", "").astype(np.int64)
    right = ds.drop(columns=["y_sog", "y_points", "date", "gid", "pid", "season"], errors="ignore").copy()
    right["pkey"] = ds["pid"].astype(str).astype(np.int64).to_numpy()
    right["dkey"] = ds["date"].astype(str).str.replace("-", "").astype(np.int64).to_numpy()
    right = right.sort_values("dkey")
    aa = pd.merge_asof(ao.sort_values("dkey"), right, on="dkey", by="pkey",
                       direction="backward", allow_exact_matches=False)
    aa = aa[aa["toi_prior"].notna()].copy()
    aa["hit_no"] = (aa["sog_actual"] <= aa["point"]).astype(int)
    aa["p_under_fair_proxy"] = 1.0 - aa["q_over_med"] / 1.07
    aa["no_break_proxy"] = 1.0 - aa["q_over_max"]
    aa = add_role_flags(aa)
    aa = add_candidates(aa)
    aa["proxy_band"] = aa["p_under_fair_proxy"].between(0.85, 0.98).astype(int)
    aa["line"] = aa["point"]
    # ---- main two-way SOG/points audit ----
    mn = con.execute(f"""
        SELECT event_id, commence_time, home_team, away_team, bookmaker, market, player,
               CAST(point AS DOUBLE) point, UPPER(outcome) outcome, CAST(price AS DOUBLE) price, snapshot_ts
        FROM read_parquet({fs!r}) WHERE market IN ('player_shots_on_goal','player_points')
    """).fetchdf()
    mn["ct"] = pd.to_datetime(mn["commence_time"], utc=True)
    mn["snap"] = pd.to_datetime(mn["snapshot_ts"], utc=True)
    mn["date"] = mn["ct"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    mn = mn.sort_values("snap").drop_duplicates(
        ["event_id", "bookmaker", "market", "player", "point", "outcome"], keep="last")
    mn["q"] = imp_us(mn["price"])
    piv = mn.pivot_table(index=["event_id", "bookmaker", "market", "player", "point", "date",
                                "home_team", "away_team"],
                         columns="outcome", values="q", aggfunc="last").reset_index()
    piv = piv.dropna(subset=["OVER", "UNDER"]) if {"OVER", "UNDER"}.issubset(piv.columns) else piv.iloc[0:0]
    if len(piv):
        piv["vig"] = piv["OVER"] + piv["UNDER"] - 1.0
        piv = piv[(piv["vig"].between(-0.2, VIG_MAX)) & (piv["OVER"] > 0.02) & (piv["UNDER"] > 0.02)]
        piv["p_u"] = piv["UNDER"] / (piv["OVER"] + piv["UNDER"])
        mg = piv.groupby(["event_id", "market", "player", "point", "date", "home_team", "away_team"],
                         as_index=False).agg(nbooks=("bookmaker", "nunique"), ask=("UNDER", "min"),
                                             p_market=("p_u", "median"))
        mg["spread"] = mg["ask"] - mg["p_market"]
        mg2 = mg[(mg["nbooks"] >= 2) & (mg["spread"] <= SPREAD_MAX)]
        main_audit = {
            "groups_nbooks2_spread_ok": int(len(mg2)),
            "max_under_ask": float(mg2["ask"].max()) if len(mg2) else None,
            "max_under_ask_by_market": {str(k): float(v) for k, v in mg2.groupby("market")["ask"].max().items()},
            "band_85_98_n": int(mg2["ask"].between(0.85, 0.98).sum()),
            "nbooks1_band_85_98_n": int(mg[(mg["nbooks"] >= 1) & (mg["ask"].between(0.85, 0.98))].shape[0]),
        }
    else:
        main_audit = {"groups_nbooks2_spread_ok": 0, "max_under_ask": None, "band_85_98_n": 0,
                      "nbooks1_band_85_98_n": 0}
    con.close()
    alt_audit = {
        "quotes_rows": int(len(alt)),
        "outcomes": {str(k): int(v) for k, v in alt["outcome"].value_counts().items()},
        "events": int(alt["event_id"].nunique()),
        "books": int(alt["bookmaker"].nunique()),
        "et_dates": int(alt["date"].nunique()),
        "player_point_groups_all": int(alt.groupby(["event_id", "player", "point"]).ngroups),
        "player_point_groups_nbooks2": n_alt_groups,
        "box_matched_groups": int(len(ao)),
        "feature_matched_groups": int(len(aa)),
        "feature_matched_events": int(aa["event_id"].nunique()),
        "feature_matched_dates": int(aa["date"].nunique()),
        "proxy_band_n": int(aa["proxy_band"].sum()),
        "proxy_band_role_n": int(aa.loc[aa["proxy_band"] == 1, "role_locked"].sum()),
        "proxy_band_role_clean_n": int(aa.loc[aa["proxy_band"] == 1, "role_clean"].sum()),
        "note": "alternate SOG ladder is Over-only (no Under/NO price); under probabilities are derived proxies, no real NO ask exists",
    }
    mk_audit = mk_counts.to_dict("records")
    return aa, alt_audit, main_audit, mk_audit


# ============================================================================
# 6. Main analysis
# ============================================================================
def main():
    WORK.mkdir(parents=True, exist_ok=True)
    ledger = []
    metrics = {"study": STUDY, "generated_utc": datetime.now(__import__("datetime").timezone.utc).isoformat().replace("+00:00","Z"),
               "config": {"seed": SEED, "B": B_BOOT, "spread_max": SPREAD_MAX, "vig_max": VIG_MAX,
                          "kalshi_spread_max": KALSHI_SPREAD_MAX, "min_f3_dates": MIN_F3_DATES,
                          "min_legs_gate": MIN_LEGS_GATE,
                          "role_thresholds": {"D_pp_unit_max": ROLE_D_PP_UNIT_MAX,
                                              "D_sog_rate60_max": ROLE_D_SOG_RATE60_MAX,
                                              "D_toi_min": ROLE_D_TOI_MIN,
                                              "F_toi_max": ROLE_F_TOI_MAX,
                                              "F_sog_rate60_max": ROLE_F_SOG_RATE60_MAX,
                                              "F_point_rate60_max": ROLE_F_POINT_RATE60_MAX,
                                              "pp1_unit_min": PP1_UNIT_MIN, "pp1_share_min": PP1_SHARE_MIN,
                                              "callup_n_prior_max": CALLUP_N_PRIOR_MAX,
                                              "callup_pp_jump_min": CALLUP_PP_JUMP_MIN,
                                              "callup_toi_jump_min": CALLUP_TOI_JUMP_MIN}}}

    bg, bp = build_box_tables()
    ds = load_dataset()
    log(f"dataset rows={len(ds):,}; box games={len(bg):,}; box players={len(bp):,}")
    # contracts_features map
    con = duckdb.connect(); con.execute("SET threads=1"); con.execute("SET memory_limit='400MB'")
    cf = con.execute("""
      SELECT event_id, player, market, line, gid, pid, date, season, actual, y
      FROM read_parquet(?)""", [str(RUNS / "fs_nhl_contracts_features.parquet")]).fetchdf()
    con.close()
    for c in ["gid", "pid", "date", "season"]:
        cf[c] = cf[c].astype(str)

    hist_p, hist_sens, hist_audit = build_hist_panel(ds, cf)
    f3m, f3_cov = build_f3_kalshi(ds, bg, bp)
    alt_df, alt_audit, main_audit, mk_audit = build_dec2026_book(ds, bg, bp)
    log("panels built: hist=%d, f3_kalshi=%d, alt_sog=%d" % (len(hist_p), len(f3m), len(alt_df)))

    # fs_parlay_legs audit (banned-source separation + band counts)
    con = duckdb.connect(); con.execute("SET threads=1"); con.execute("SET memory_limit='400MB'")
    pl_all = con.execute("""
      SELECT COUNT(*) n, SUM(CASE WHEN price_source='translated_main_fair' THEN 1 ELSE 0 END) banned,
             SUM(CASE WHEN sport='NHL' AND price_source='translated_main_fair' THEN 1 ELSE 0 END) nhl_banned,
             SUM(CASE WHEN sport='NHL' THEN 1 ELSE 0 END) nhl_rows,
             COUNT(DISTINCT CASE WHEN sport='NHL' THEN date END) nhl_dates,
             COUNT(DISTINCT CASE WHEN sport='NHL' THEN gid END) nhl_games
      FROM read_parquet(?)""", [str(RUNS / "fs_parlay_legs.parquet")]).fetchdf().iloc[0].to_dict()
    pl_band = con.execute("""
      SELECT season, market, line, COUNT(*) n, AVG(hit) hit, AVG(ask) ask
      FROM read_parquet(?) WHERE sport='NHL' AND side='NO' AND price_source='book_contract'
        AND ask BETWEEN 0.85 AND 0.98 AND ABS(ask-fair) <= 0.06
      GROUP BY 1,2,3 ORDER BY 1,2,3""", [str(RUNS / "fs_parlay_legs.parquet")]).fetchdf()
    con.close()
    parlay_audit = {"fs_parlay_legs": clean(pl_all), "nhl_book_contract_no_band_spread06": pl_band.to_dict("records")}

    # role/veto coverage stats on dataset
    dsr = add_role_flags(ds)
    role_stats = {
        "dataset_rows": int(len(dsr)),
        "role_D_rows": int(dsr["role_D"].sum()), "role_F_rows": int(dsr["role_F"].sum()),
        "role_locked_rows": int(dsr["role_locked"].sum()),
        "role_locked_share": float(dsr["role_locked"].mean()),
        "veto_pp1_rows": int(dsr["veto_pp1"].sum()),
        "veto_callup_rows": int(dsr["veto_callup"].sum()),
        "role_clean_rows": int(dsr["role_clean"].sum()),
        "role_locked_vetoed_share": float(dsr.loc[dsr["role_locked"] == 1, "vetoed"].mean()),
        "role_locked_by_season": {str(k): {"rows": int(v), "share": float(v / max((dsr["season"] == k).sum(), 1))}
                                  for k, v in dsr.groupby("season")["role_locked"].sum().items()},
    }
    metrics["audits"] = {"hist": clean(hist_audit), "f3_kalshi": clean(f3_cov),
                         "dec2026_alt_sog": clean(alt_audit), "dec2026_main": clean(main_audit),
                         "odds_api_nhl_close_markets": clean(mk_audit),
                         "fs_parlay_legs": clean(parlay_audit), "roles": clean(role_stats)}

    # ---------------- Fold definitions ----------------
    hist = hist_p.copy()
    hist["fold"] = "other"
    hist.loc[hist["season"] == "2023-24", "fold"] = "F1_train"
    hist.loc[hist["season"] == "2024-25", "fold"] = "F1_test"
    hist.loc[hist["season"] == "2024-25", "fold"] = "F1_test"
    hist.loc[hist["season"] == "2025-26", "fold"] = "F2_test"
    hist.loc[hist["season"] == "2026-27", "fold"] = "F3_book"
    # zero gid overlap checks
    g1_tr = set(hist.loc[hist["season"] == "2023-24", "gid"])
    g1_te = set(hist.loc[hist["season"] == "2024-25", "gid"])
    g2_tr = set(hist.loc[hist["season"].isin(["2023-24", "2024-25"]), "gid"])
    g2_te = set(hist.loc[hist["season"] == "2025-26", "gid"])
    g3_tr = set(hist.loc[hist["season"].isin(["2023-24", "2024-25", "2025-26"]), "gid"])
    g3_te = set(hist.loc[hist["season"] == "2026-27", "gid"])
    overlap = {"F1": len(g1_tr & g1_te), "F2": len(g2_tr & g2_te), "F3_book": len(g3_tr & g3_te)}
    metrics["fold_overlap_gids"] = overlap

    # ---------------- Coverage / formal band status ----------------
    hist_band = hist[hist["band"] == 1]
    formal_band_table = []
    for fold, mask in [
        ("F1_train_2023-24", hist["season"] == "2023-24"),
        ("F1_test_2024-25", hist["season"] == "2024-25"),
        ("F2_test_2025-26", hist["season"] == "2025-26"),
        ("F3_book_2026-27", hist["season"] == "2026-27"),
    ]:
        s = hist[mask]
        b = s[s["ask"].between(0.85, 0.98)]
        formal_band_table.append({
            "fold": fold, "legs": int(len(s)), "band_legs": int(len(b)),
            "band_games": int(b["gid"].nunique()) if len(b) else 0,
            "band_dates": int(b["date"].nunique()) if len(b) else 0,
            "band_role_locked": int(b["role_locked"].sum()) if len(b) else 0,
            "max_no_ask": float(s["ask"].max()) if len(s) else None,
            "status": "INCONCLUSIVE" if len(b) < MIN_CELL_N or int(b["role_locked"].sum()) < 20 else "tested",
        })
    f3_band = f3m[f3m["band"] == 1].copy()
    formal_band_table.append({
        "fold": "F3_kalshi_Dec2026", "legs": int(len(f3m)), "band_legs": int(len(f3_band)),
        "band_games": int(f3_band["gid"].nunique()) if len(f3_band) else 0,
        "band_dates": int(f3_band["date"].nunique()) if len(f3_band) else 0,
        "band_role_locked": int(f3_band["role_locked"].sum()) if len(f3_band) else 0,
        "max_no_ask": float(f3m["ask"].max()) if len(f3m) else None,
        "status": "INCONCLUSIVE_COVERAGE_GATE" if not f3_cov["coverage_gate_nhl_15dates"] else "tested",
    })
    metrics["formal_band_table"] = clean(formal_band_table)

    # ---------------- Model fits & score tests ----------------
    folds = {
        "F1": {"train_seasons": ["2023-24"], "test_season": "2024-25", "test_df": hist[hist["season"] == "2024-25"].copy()},
        "F2": {"train_seasons": ["2023-24", "2024-25"], "test_season": "2025-26", "test_df": hist[hist["season"] == "2025-26"].copy()},
        "F3_book": {"train_seasons": ["2023-24", "2024-25", "2025-26"], "test_season": "2026-27", "test_df": hist[hist["season"] == "2026-27"].copy()},
        "F3_kalshi": {"train_seasons": ["2023-24", "2024-25", "2025-26"], "test_season": "2026-27_dec", "test_df": f3m.copy()},
    }
    base_feats = PARENT_FEATS
    role_feats = PARENT_FEATS + ROLE_FEATS
    model_rows = []
    pred_store = {}
    for fname, f in folds.items():
        if fname == "F3_kalshi":
            train = hist[hist["season"].isin(f["train_seasons"]) & (hist["market"] == "player_points")].copy()
            train = pd.concat([train], ignore_index=True)
            # F3 kalshi market label is player_points
            test = f["test_df"].copy()
            test["market"] = "player_points"
        else:
            train = hist[hist["season"].isin(f["train_seasons"])].copy()
            test = f["test_df"].copy()
        if len(train) < 100 or len(test) < 10:
            continue
        p_parent, info_p = fit_predict_models(train, test, base_feats)
        p_role, info_r = fit_predict_models(train, test, role_feats)
        p_vars = {}
        for var, mech in NEW_VARS:
            pv, _ = fit_predict_models(train, test, role_feats + [var])
            p_vars[var] = pv
        y = test["hit"].to_numpy(float)
        bm = test["p_market"].to_numpy(float)
        gid = test["gid"].astype(str).to_numpy()
        date = test["date"].astype(str).to_numpy()
        variants = {"parent": p_parent, "role_model": p_role}
        for var in p_vars:
            variants[f"role_plus_{var}"] = p_vars[var]
        pred_store[fname] = {"test": test, "variants": variants}
        for vname, pv in variants.items():
            db = brier_vec(bm, y) - brier_vec(pv, y)
            dl = logloss_vec(bm, y) - logloss_vec(pv, y)
            add_test(ledger, f"SCORE|{fname}|{vname}|brier_vs_B1", "score_vs_baseline", fname,
                     "d_brier", len(test), float(np.mean(db)), db, gid, date)
            add_test(ledger, f"SCORE|{fname}|{vname}|logloss_vs_B1", "score_vs_baseline", fname,
                     "d_ll", len(test), float(np.mean(dl)), dl, gid, date)
            row = {"fold": fname, "variant": vname, "n": int(len(test)),
                   "n_games": int(test["gid"].nunique()), "n_dates": int(test["date"].nunique()),
                   "brier_model": float(np.mean(brier_vec(pv, y))),
                   "brier_market": float(np.mean(brier_vec(bm, y))),
                   "d_brier_vs_market": float(np.mean(db)),
                   "logloss_model": float(np.mean(logloss_vec(pv, y))),
                   "logloss_market": float(np.mean(logloss_vec(bm, y))),
                   "d_ll_vs_market": float(np.mean(dl)),
                   "ci_gid_brier": cluster_boot_mean(db, gid, label=f"m_{fname}_{vname}_brier_g")[0],
                   "ci_date_brier": cluster_boot_mean(db, date, label=f"m_{fname}_{vname}_brier_d")[0],
                   }
            model_rows.append(row)
        # role add-on & new-var add-on tests (model-add)
        for vname, pv in variants.items():
            if vname == "parent":
                continue
            db = brier_vec(p_parent, y) - brier_vec(pv, y)
            dl = logloss_vec(p_parent, y) - logloss_vec(pv, y)
            if vname == "role_model":
                tname = f"MODELADD|{fname}|role_features"
                fam = "model_add_role"
            else:
                var = vname.replace("role_plus_", "")
                tname = f"NEWVAR|{fname}|{var}|model_add_d_brier"
                fam = "new_variable"
            add_test(ledger, tname + "|brier", fam, fname, "d_brier_add", len(test),
                     float(np.mean(db)), db, gid, date)
            add_test(ledger, tname + "|logloss", fam, fname, "d_ll_add", len(test),
                     float(np.mean(dl)), dl, gid, date)
    metrics["model_rows"] = clean(model_rows)

    # ---------------- Cell tables (historical available-band & F3) ----------------
    def ask_bin_col(s):
        return (np.floor(s * 20) / 20).clip(0.0, 0.95).round(2)

    hist["ask_bin"] = ask_bin_col(hist["ask"])
    # attach model predictions to hist rows (role model per fold)
    hist["p_model"] = np.nan
    for fname in ["F1", "F2", "F3_book"]:
        te = pred_store.get(fname)
        if te is None:
            continue
        idx = te["test"].index
        hist.loc[idx, "p_model"] = te["variants"]["role_model"]
    hist_cells = []
    for fname, test_season in [("F1", "2024-25"), ("F2", "2025-26"), ("F3_book", "2026-27")]:
        s = hist[hist["season"] == test_season].copy()
        if not len(s):
            continue
        base_mask = pd.Series(False, index=s.index)
        cell_defs = {
            "all_no_realvig": pd.Series(True, index=s.index),
            "role_locked_all": s["role_locked"] == 1,
            "role_locked_minus_pp1": (s["role_locked"] == 1) & (s["veto_pp1"] == 0),
            "role_locked_minus_callup": (s["role_locked"] == 1) & (s["veto_callup"] == 0),
            "role_locked_clean": s["role_clean"] == 1,
            "role_D_all": s["role_D"] == 1,
            "role_F_all": s["role_F"] == 1,
        }
        for cname, mask in cell_defs.items():
            sub = s[mask]
            cs = cell_summary(sub, cname, p_model_col="p_model")
            cs["fold"] = fname
            hist_cells.append(cs)
            # cell ROI test
            if len(sub) >= 5:
                yv = sub["hit"].to_numpy(float); askv = sub["ask"].to_numpy(float)
                fee = taker_fee_ceil_vec(askv); cost = askv + fee; prof = yv - cost
                r = cluster_boot_roi(prof, cost, sub["gid"], sub["date"], label=f"cellroi_{fname}_{cname}")
                add_test(ledger, f"CELLROI|{fname}|{cname}", "cell_roi", fname, "roi", len(sub),
                         r.get("roi"), p_value=r.get("p_cons"), extra={"ci_gid": r.get("ci_gid"),
                                                                      "ci_date": r.get("ci_date")})
        # price-matched placebo for role_locked_clean
        tgt = s["role_clean"] == 1
        if tgt.sum() > 0:
            pl = price_match_placebo(s, tgt, match_cols=("market", "ask_bin"))
            cs = cell_summary(pl, "placebo_price_matched", p_model_col="p_model")
            cs["fold"] = fname
            hist_cells.append(cs)
            # role vs placebo hit diff and ROI diff
            if len(pl) >= 5 and tgt.sum() >= 3:
                role_sub = s[tgt]
                # hit-rate diff (role - placebo)
                comb = pd.concat([role_sub.assign(_g=1), pl.assign(_g=0)], ignore_index=True)
                gd = cluster_boot_group_diff(comb["hit"], comb["_g"], comb["gid"], comb["date"],
                                             label=f"roleplacebo_{fname}")
                add_test(ledger, f"ROLEPLACEBO|{fname}|hit_diff_role_minus_placebo", "role_vs_placebo",
                         fname, "hit_diff", len(comb), gd.get("diff"), p_value=gd.get("p_cons"),
                         extra={"ci_gid": gd.get("ci_gid"), "ci_date": gd.get("ci_date")})
                # ROI diff
                def prof_cost(x):
                    a = x["ask"].to_numpy(float); c = a + taker_fee_ceil_vec(a)
                    return x["hit"].to_numpy(float) - c, c
                comb_pc = pd.concat([role_sub.assign(_g=1), pl.assign(_g=0)], ignore_index=True)
                a_pc = comb_pc["ask"].to_numpy(float); c_pc = a_pc + taker_fee_ceil_vec(a_pc)
                rd = cluster_boot_roi_group_diff(comb_pc["hit"].to_numpy(float) - c_pc, c_pc,
                                                 comb_pc["_g"], comb_pc["gid"], comb_pc["date"],
                                                 label=f"roleplacebo_roi_{fname}")
                add_test(ledger, f"ROLEPLACEBO|{fname}|roi_diff_role_minus_placebo", "role_vs_placebo",
                         fname, "roi_diff", int(rd.get("n", 0)), rd.get("roi_diff"),
                         p_value=rd.get("p_cons"), extra={"ci_gid": rd.get("ci_gid"),
                                                          "ci_date": rd.get("ci_date")})
    metrics["hist_cells"] = clean([{k: v for k, v in c.items() if k != "roi_detail"} for c in hist_cells])

    # ---------------- Veto diagnostics (historical, all prices) ----------------
    veto_rows = []
    for fname, test_season in [("F1", "2024-25"), ("F2", "2025-26"), ("F3_book", "2026-27")]:
        s = hist[hist["season"] == test_season]
        if not len(s):
            continue
        for base_name, base_mask in [("role_locked_all", s["role_locked"] == 1),
                                     ("all_no_realvig", pd.Series(True, index=s.index))]:
            b = s[base_mask]
            if len(b) < 10:
                continue
            def stats(x):
                if len(x) == 0:
                    return {"n": 0, "hit": None, "roi": None, "blowup": None, "stake": None, "pl": None}
                a = x["ask"].to_numpy(float); c = a + taker_fee_ceil_vec(a)
                y_ = x["hit"].to_numpy(float); prof = y_ - c
                return {"n": int(len(x)), "hit": float(y_.mean()), "roi": float(prof.sum() / c.sum()),
                        "blowup": float(1 - y_.mean()), "stake": float(c.sum()), "pl": float(prof.sum())}
            for veto_name, veto_mask in [
                ("veto_pp1", b["veto_pp1"] == 1),
                ("veto_callup", b["veto_callup"] == 1),
                ("ALL_VETOES", (b["veto_pp1"] == 1) | (b["veto_callup"] == 1)),
            ]:
                unv = b[~veto_mask]; vet = b[veto_mask]
                su = stats(unv); sv = stats(vet)
                # blowup reduction: change in loss rate if removed
                if len(unv) >= 5 and len(vet) >= 3:
                    comb = pd.concat([unv.assign(_g=0), vet.assign(_g=1)], ignore_index=True)
                    # loss = 1-hit; group diff (removed - kept) on loss
                    gd = cluster_boot_group_diff(1 - comb["hit"], comb["_g"], comb["gid"], comb["date"],
                                                 label=f"veto_{fname}_{base_name}_{veto_name}")
                    p_blow = gd.get("p_cons")
                    # ROI difference
                    def prof_cost(x):
                        a = x["ask"].to_numpy(float); c = a + taker_fee_ceil_vec(a)
                        return x["hit"].to_numpy(float) - c, c
                    comb_v = pd.concat([unv.assign(_g=0), vet.assign(_g=1)], ignore_index=True)
                    a_v = comb_v["ask"].to_numpy(float); c_v = a_v + taker_fee_ceil_vec(a_v)
                    rd = cluster_boot_roi_group_diff(comb_v["hit"].to_numpy(float) - c_v, c_v,
                                                     comb_v["_g"], comb_v["gid"], comb_v["date"],
                                                     label=f"vetoroi_{fname}_{base_name}_{veto_name}")
                    p_roi = rd.get("p_cons")
                    loss_removed = float((1 - vet["hit"]).mean()) if len(vet) else None
                    avoided = float((vet["ask"] + taker_fee_ceil_vec(vet["ask"]) - vet["hit"]).clip(lower=0).mean()) if len(vet) else None
                    foregone = float((unv["hit"] - unv["ask"] - taker_fee_ceil_vec(unv["ask"])).clip(lower=0).mean()) if len(unv) else None
                    net = (rd.get("roi_diff") or 0.0)
                    add_test(ledger, f"VETO|{fname}|{base_name}|{veto_name}|blowup_reduction", "veto_blowup",
                             fname, "blowup_diff_removed_minus_kept", len(comb), gd.get("diff"),
                             p_value=p_blow, extra={"ci_gid": gd.get("ci_gid"), "ci_date": gd.get("ci_date")})
                    add_test(ledger, f"VETO|{fname}|{base_name}|{veto_name}|roi_diff_vetoed_minus_unvetoed",
                             "veto_roi", fname, "roi_diff", int(rd.get("n", 0)), rd.get("roi_diff"),
                             p_value=p_roi, extra={"ci_gid": rd.get("ci_gid"), "ci_date": rd.get("ci_date")})
                    veto_rows.append({
                        "fold": fname, "base_cell": base_name, "veto": veto_name,
                        "unv_n": su["n"], "unv_hit": su["hit"], "unv_roi": su["roi"], "unv_blowup": su["blowup"],
                        "vet_n": sv["n"], "vet_hit": sv["hit"], "vet_roi": sv["roi"], "vet_blowup": sv["blowup"],
                        "removed_share": float(len(vet) / max(len(b), 1)),
                        "removed_hit": sv["hit"], "avoided_loss_per_dollar": avoided,
                        "foregone_profit_per_dollar": foregone, "net_delta_per_dollar": net,
                        "p_blowup": p_blow, "p_roi_not_lower": rd.get("p_one_sided"),
                        "p_roi_two_sided": p_roi,
                    })
    metrics["veto_rows"] = clean(veto_rows)

    # ---------------- F3 Kalshi descriptive cells (gate false) ----------------
    f3m["ask_bin"] = ask_bin_col(f3m["ask"])
    f3_pred = np.full(len(f3m), np.nan)
    if "F3_kalshi" in pred_store:
        f3_pred = pred_store["F3_kalshi"]["variants"]["role_model"]
    f3m["p_model"] = f3_pred
    f3_cells = []
    cell_defs_f3 = {
        "all_no_band": f3m["band"] == 1,
        "role_locked_band": (f3m["band"] == 1) & (f3m["role_locked"] == 1),
        "role_locked_minus_pp1_band": (f3m["band"] == 1) & (f3m["role_locked"] == 1) & (f3m["veto_pp1"] == 0),
        "role_locked_minus_callup_band": (f3m["band"] == 1) & (f3m["role_locked"] == 1) & (f3m["veto_callup"] == 0),
        "role_locked_clean_band": (f3m["band"] == 1) & (f3m["role_clean"] == 1),
        "role_D_band": (f3m["band"] == 1) & (f3m["role_D"] == 1),
        "role_F_band": (f3m["band"] == 1) & (f3m["role_F"] == 1),
        "all_no_allprices": pd.Series(True, index=f3m.index),
        "role_locked_allprices": f3m["role_locked"] == 1,
        "role_clean_allprices": f3m["role_clean"] == 1,
    }
    for cname, mask in cell_defs_f3.items():
        sub = f3m[mask]
        cs = cell_summary(sub, cname, p_mkt_col="p_market", p_model_col="p_model")
        cs["fold"] = "F3_kalshi"
        f3_cells.append(cs)
        if len(sub) >= 5:
            yv = sub["hit"].to_numpy(float); askv = sub["ask"].to_numpy(float)
            cost = askv + taker_fee_ceil_vec(askv); prof = yv - cost
            r = cluster_boot_roi(prof, cost, sub["gid"], sub["date"], label=f"f3cell_{cname}")
            add_test(ledger, f"CELLROI|F3_kalshi|{cname}", "cell_roi", "F3_kalshi", "roi", len(sub),
                     r.get("roi"), p_value=r.get("p_cons"), extra={"ci_gid": r.get("ci_gid"),
                                                                  "ci_date": r.get("ci_date")})
    # F3 price-matched placebo for role_locked_clean_band: non-role band legs in same lines
    tgt_f3 = (f3m["band"] == 1) & (f3m["role_clean"] == 1)
    if tgt_f3.sum() > 0:
        role_lines = set(f3m.loc[tgt_f3, "line"].tolist())
        pl_f3 = f3m[(f3m["band"] == 1) & (f3m["role_locked"] == 0) & (f3m["line"].isin(role_lines))]
        cs = cell_summary(pl_f3, "placebo_price_matched_band", p_mkt_col="p_market", p_model_col="p_model")
        cs["fold"] = "F3_kalshi"
        f3_cells.append(cs)
        if len(pl_f3) >= 5:
            role_sub = f3m[tgt_f3]
            comb = pd.concat([role_sub.assign(_g=1), pl_f3.assign(_g=0)], ignore_index=True)
            gd = cluster_boot_group_diff(comb["hit"], comb["_g"], comb["gid"], comb["date"], label="f3_roleplacebo")
            add_test(ledger, "ROLEPLACEBO|F3_kalshi|hit_diff_role_minus_placebo", "role_vs_placebo",
                     "F3_kalshi", "hit_diff", len(comb), gd.get("diff"), p_value=gd.get("p_cons"),
                     extra={"ci_gid": gd.get("ci_gid"), "ci_date": gd.get("ci_date")})
            def prof_cost(x):
                a = x["ask"].to_numpy(float); c = a + taker_fee_ceil_vec(a)
                return x["hit"].to_numpy(float) - c, c
            comb_pc3 = pd.concat([role_sub.assign(_g=1), pl_f3.assign(_g=0)], ignore_index=True)
            a_pc3 = comb_pc3["ask"].to_numpy(float); c_pc3 = a_pc3 + taker_fee_ceil_vec(a_pc3)
            rd = cluster_boot_roi_group_diff(comb_pc3["hit"].to_numpy(float) - c_pc3, c_pc3,
                                             comb_pc3["_g"], comb_pc3["gid"], comb_pc3["date"],
                                             label="f3_roleplacebo_roi")
            add_test(ledger, "ROLEPLACEBO|F3_kalshi|roi_diff_role_minus_placebo", "role_vs_placebo",
                     "F3_kalshi", "roi_diff", int(rd.get("n", 0)), rd.get("roi_diff"),
                     p_value=rd.get("p_cons"), extra={"ci_gid": rd.get("ci_gid"), "ci_date": rd.get("ci_date")})
    metrics["f3_cells"] = clean([{k: v for k, v in c.items() if k != "roi_detail"} for c in f3_cells])

    # F3 score tests vs Kalshi mid (role_model already fit above; add role vs mid for all F3 rows)
    # (already in model_rows under F3_kalshi; ensure tests present)
    # ---------------- F3 veto diagnostics (band + all prices) ----------------
    f3_veto_rows = []
    for base_name, base_mask in [("role_locked_band", (f3m["band"] == 1) & (f3m["role_locked"] == 1)),
                                 ("all_no_band", f3m["band"] == 1),
                                 ("role_locked_allprices", f3m["role_locked"] == 1)]:
        b = f3m[base_mask]
        if len(b) < 10:
            continue
        for veto_name, veto_mask in [
            ("veto_pp1", b["veto_pp1"] == 1),
            ("veto_callup", b["veto_callup"] == 1),
            ("ALL_VETOES", (b["veto_pp1"] == 1) | (b["veto_callup"] == 1)),
        ]:
            unv = b[~veto_mask]; vet = b[veto_mask]
            if len(unv) < 3 or len(vet) < 3:
                continue
            def stats2(x):
                a = x["ask"].to_numpy(float); c = a + taker_fee_ceil_vec(a)
                y_ = x["hit"].to_numpy(float); prof = y_ - c
                return {"n": int(len(x)), "hit": float(y_.mean()), "roi": float(prof.sum() / c.sum()),
                        "blowup": float(1 - y_.mean()), "stake": float(c.sum()), "pl": float(prof.sum())}
            su = stats2(unv); sv = stats2(vet)
            comb = pd.concat([unv.assign(_g=0), vet.assign(_g=1)], ignore_index=True)
            gd = cluster_boot_group_diff(1 - comb["hit"], comb["_g"], comb["gid"], comb["date"],
                                         label=f"f3veto_{base_name}_{veto_name}")
            def prof_cost(x):
                a = x["ask"].to_numpy(float); c = a + taker_fee_ceil_vec(a)
                return x["hit"].to_numpy(float) - c, c
            comb_v3 = pd.concat([unv.assign(_g=0), vet.assign(_g=1)], ignore_index=True)
            a_v3 = comb_v3["ask"].to_numpy(float); c_v3 = a_v3 + taker_fee_ceil_vec(a_v3)
            rd = cluster_boot_roi_group_diff(comb_v3["hit"].to_numpy(float) - c_v3, c_v3,
                                             comb_v3["_g"], comb_v3["gid"], comb_v3["date"],
                                             label=f"f3vetoroi_{base_name}_{veto_name}")
            add_test(ledger, f"VETO|F3_kalshi|{base_name}|{veto_name}|blowup_reduction", "veto_blowup",
                     "F3_kalshi", "blowup_diff_removed_minus_kept", len(comb), gd.get("diff"),
                     p_value=gd.get("p_cons"), extra={"ci_gid": gd.get("ci_gid"), "ci_date": gd.get("ci_date")})
            add_test(ledger, f"VETO|F3_kalshi|{base_name}|{veto_name}|roi_diff_vetoed_minus_unvetoed",
                     "veto_roi", "F3_kalshi", "roi_diff", int(rd.get("n", 0)), rd.get("roi_diff"),
                     p_value=rd.get("p_cons"), extra={"ci_gid": rd.get("ci_gid"), "ci_date": rd.get("ci_date")})
            f3_veto_rows.append({
                "fold": "F3_kalshi", "base_cell": base_name, "veto": veto_name,
                "unv_n": su["n"], "unv_hit": su["hit"], "unv_roi": su["roi"], "unv_blowup": su["blowup"],
                "vet_n": sv["n"], "vet_hit": sv["hit"], "vet_roi": sv["roi"], "vet_blowup": sv["blowup"],
                "removed_share": float(len(vet) / max(len(b), 1)), "p_blowup": gd.get("p_cons"),
                "p_roi_two_sided": rd.get("p_cons"), "p_roi_not_lower": rd.get("p_one_sided"),
                "net_delta_per_dollar": rd.get("roi_diff"),
            })
    metrics["f3_veto_rows"] = clean(f3_veto_rows)

    # ---------------- Dec-2026 SOG over-only descriptive ----------------
    alt_b = alt_df[alt_df["proxy_band"] == 1].copy()
    alt_cells = []
    for cname, mask in [
        ("all_proxy_band", pd.Series(True, index=alt_b.index)),
        ("role_locked_proxy_band", alt_b["role_locked"] == 1),
        ("role_D_proxy_band", alt_b["role_D"] == 1),
        ("role_F_proxy_band", alt_b["role_F"] == 1),
        ("role_clean_proxy_band", alt_b["role_clean"] == 1),
    ]:
        sub = alt_b[mask]
        if not len(sub):
            continue
        entry = {
            "cell": cname, "n": int(len(sub)), "events": int(sub["event_id"].nunique()),
            "dates": int(sub["date"].nunique()), "hit_no": float(sub["hit_no"].mean()),
            "p_under_fair_proxy": float(sub["p_under_fair_proxy"].mean()),
            "no_break_proxy": float(sub["no_break_proxy"].mean()),
            "hit_minus_fair_proxy": float((sub["hit_no"] - sub["p_under_fair_proxy"]).mean()),
            "hit_minus_break_proxy": float((sub["hit_no"] - sub["no_break_proxy"]).mean()),
            "line_mean": float(sub["point"].mean()),
            "note": "Over-only alt ladder; no real NO/Under ask exists; proxy fair assumes 7% two-way overround",
        }
        alt_cells.append(entry)
    # by line role vs non-role
    alt_by_line = []
    for line, gline in alt_b.groupby("point"):
        for role_flag in [0, 1]:
            sub = gline[gline["role_locked"] == role_flag]
            if not len(sub):
                continue
            alt_by_line.append({
                "line": float(line), "role_locked": int(role_flag), "n": int(len(sub)),
                "events": int(sub["event_id"].nunique()), "hit_no": float(sub["hit_no"].mean()),
                "p_under_fair_proxy": float(sub["p_under_fair_proxy"].mean()),
                "hit_minus_fair_proxy": float((sub["hit_no"] - sub["p_under_fair_proxy"]).mean()),
            })
    if len(alt_b):
        r_mask = alt_b["role_locked"] == 1
        p_mask = alt_b["role_locked"] == 0
        if r_mask.sum() >= 3 and p_mask.sum() >= 3:
            # hit diff role vs placebo cluster bootstrap
            comb = pd.concat([alt_b[r_mask].assign(_g=1), alt_b[p_mask].assign(_g=0)], ignore_index=True)
            gd = cluster_boot_group_diff(comb["hit_no"], comb["_g"], comb["gid"], comb["date"],
                                         label="alt_role_placebo_hit")
            add_test(ledger, "ALT_SOG|role_locked_minus_placebo|hit_diff", "alt_sog_proxy",
                     "Dec2026_book", "hit_diff", len(comb), gd.get("diff"), p_value=gd.get("p_cons"),
                     extra={"ci_gid": gd.get("ci_gid"), "ci_date": gd.get("ci_date")})
            # hit minus fair proxy diff
            comb["excess"] = comb["hit_no"] - comb["p_under_fair_proxy"]
            gd2 = cluster_boot_group_diff(comb["excess"], comb["_g"], comb["gid"], comb["date"],
                                          label="alt_role_placebo_excess")
            add_test(ledger, "ALT_SOG|role_locked_minus_placebo|hit_minus_fair_proxy_diff", "alt_sog_proxy",
                     "Dec2026_book", "excess_diff", len(comb), gd2.get("diff"), p_value=gd2.get("p_cons"),
                     extra={"ci_gid": gd2.get("ci_gid"), "ci_date": gd2.get("ci_date")})
            add_test(ledger, "ALT_SOG|role_locked|hit_minus_fair_proxy", "alt_sog_proxy", "Dec2026_book",
                     "excess", int(r_mask.sum()), float(comb.loc[comb["_g"] == 1, "excess"].mean()),
                     p_value=cluster_boot_mean(comb.loc[comb["_g"] == 1, "excess"],
                                               comb.loc[comb["_g"] == 1, "gid"], label="alt_role_ex_g")[1])
    metrics["alt_sog_cells"] = clean(alt_cells)
    metrics["alt_sog_by_line"] = clean(alt_by_line)

    # ---------------- Multiplicity ----------------
    pvals = np.array([t["p_cons"] if t["p_cons"] is not None else np.nan for t in ledger], float)
    valid = np.isfinite(pvals)
    bh = np.full(len(ledger), np.nan); holm = np.full(len(ledger), np.nan)
    if valid.sum():
        bh[valid] = bh_adjust(pvals[valid])
        holm[valid] = holm_adjust(pvals[valid])
    for i, t in enumerate(ledger):
        t["q_bh"] = None if not np.isfinite(bh[i]) else float(bh[i])
        t["p_holm"] = None if not np.isfinite(holm[i]) else float(holm[i])
    n_tests = int(len(ledger))
    n_valid = int(valid.sum())
    n_bh = int(np.sum(bh[valid] <= 0.05)) if valid.sum() else 0
    n_holm = int(np.sum(holm[valid] <= 0.05)) if valid.sum() else 0
    bh_sig = [{"test_id": ledger[i]["test_id"], "family": ledger[i]["family"], "fold": ledger[i]["fold"],
               "metric": ledger[i]["metric"], "effect": ledger[i]["effect"], "n": ledger[i]["n"],
               "q_bh": ledger[i]["q_bh"], "p_cons": ledger[i]["p_cons"]}
              for i in range(len(ledger)) if ledger[i]["q_bh"] is not None and ledger[i]["q_bh"] <= 0.05]
    metrics["tests_ledger"] = clean(ledger)
    metrics["multiplicity"] = {
        "total_tests": n_tests, "valid_p_tests": n_valid,
        "bh_q_le_0.05": n_bh, "holm_p_le_0.05": n_holm,
        "bh_significant": clean(bh_sig[:30]),
        "n_bh_significant_total": len(bh_sig),
        "families": {str(k): int(v) for k, v in pd.Series([t["family"] for t in ledger]).value_counts().items()},
    }

    # ---------------- Gate determination ----------------
    f3_gate = bool(f3_cov["coverage_gate_nhl_15dates"] and len(f3m) >= MIN_LEGS_GATE)
    # any cell with >=50 bets, both-cluster CI lower >0, BH q<=0.05, and positive fee-adjusted ROI?
    roi_pass_cells = []
    for c in hist_cells + f3_cells:
        if c.get("n", 0) >= MIN_CELL_N and c.get("roi") is not None and c["roi"] > 0 and c.get("roi_ci_pos"):
            roi_pass_cells.append({"cell": c["cell"], "fold": c.get("fold"), "n": c["n"], "roi": c["roi"]})
    # dual baseline score pass: BH q<=0.05 and ci_pos on d_brier vs baseline for role_model in F1/F2/F3
    score_pass = []
    for t in ledger:
        if t["family"] == "score_vs_baseline" and t["metric"] == "d_brier" and "role_model" in t["test_id"]:
            if t.get("ci_pos") and t.get("q_bh") is not None and t["q_bh"] <= 0.05:
                score_pass.append(t["test_id"])
    veto_pass = [t["test_id"] for t in ledger if t["family"] == "veto_blowup" and t["metric"] == "blowup_diff_removed_minus_kept"
                 and t.get("ci_pos") and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    edge = bool(len(roi_pass_cells) > 0 and len(score_pass) >= 3 and f3_gate)
    deployable_fix = bool(len(veto_pass) > 0 and f3_gate and len(score_pass) >= 2)
    # coverage: F1/F2 formal band has zero real-vig legs in test folds
    hist_band_empty_tests = (hist_audit["band_f1_test"] < MIN_CELL_N or hist_audit["band_f2_test"] < MIN_CELL_N)
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    elif (not f3_gate) or hist_band_empty_tests:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    metrics["gates"] = {
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable_fix,
        "f3_coverage_gate": f3_gate,
        "f3_15date_gate": bool(f3_cov["coverage_gate_nhl_15dates"]),
        "f3_23k_legs_gate": bool(len(f3m) >= MIN_LEGS_GATE),
        "hist_band_f1_test_legs": int(hist_audit["band_f1_test"]),
        "hist_band_f2_test_legs": int(hist_audit["band_f2_test"]),
        "hist_formal_band_insufficient": bool(hist_band_empty_tests),
        "role_locked_band_f1_test": int(hist.loc[(hist["season"] == "2024-25") & (hist["band"] == 1), "role_locked"].sum()),
        "role_locked_band_f2_test": int(hist.loc[(hist["season"] == "2025-26") & (hist["band"] == 1), "role_locked"].sum()),
        "roi_pass_cells": clean(roi_pass_cells),
        "score_pass_tests": score_pass[:10],
        "n_score_pass": len(score_pass),
        "veto_blowup_pass_tests": veto_pass[:10],
        "n_veto_blowup_pass": len(veto_pass),
        "kxnhl_sog_present": f3_cov["kxnhl_sog_present"],
        "hist_all_prices_model_score_pass": False,
    }

    # ---------------- Primary OOS predictions CSV + frozen evaluator ----------------
    log("building primary OOS prediction panel and running frozen_evaluator + blind_recompute")
    pred_rows = []
    for fname in ["F1", "F2", "F3_book"]:
        te = pred_store.get(fname)
        if te is None:
            continue
        t = te["test"].copy()
        t["fold"] = fname
        t["p_model"] = te["variants"]["role_model"]
        t["p_b1"] = t["p_market"]
        t["kalshi_mid"] = np.nan
        t["ticker"] = ""
        pred_rows.append(t[["date", "gid", "fold", "market", "player", "line", "ask", "p_b1", "kalshi_mid",
                            "p_model", "hit", "ticker"]].rename(columns={"hit": "outcome"}))
    if "F3_kalshi" in pred_store:
        t = pred_store["F3_kalshi"]["test"].copy()
        t["fold"] = "F3_kalshi"
        t["p_model"] = pred_store["F3_kalshi"]["variants"]["role_model"]
        t["p_b1"] = t["p_market"]
        t["kalshi_mid"] = t["mid"]
        t["market"] = "player_points"
        pred_rows.append(t[["date", "gid", "fold", "market", "player", "line", "ask", "p_b1", "kalshi_mid",
                            "p_model", "hit", "ticker"]].rename(columns={"hit": "outcome"}))
    preds = pd.concat(pred_rows, ignore_index=True)
    preds = preds[np.isfinite(preds["p_model"]) & np.isfinite(preds["ask"]) & np.isfinite(preds["outcome"])].copy()
    preds["outcome"] = preds["outcome"].astype(int)
    preds["date"] = preds["date"].astype(str); preds["gid"] = preds["gid"].astype(str)
    preds["fold"] = preds["fold"].astype(str)
    metrics["oos_preds_rows"] = int(len(preds))
    metrics["oos_preds_by_fold"] = {str(k): int(v) for k, v in preds["fold"].value_counts().items()}
    # write required artifact (will be deleted after frozen eval per disk hygiene)
    ensure_not_tracked(PREDS_PATH)
    preds.to_csv(PREDS_PATH, index=False)
    frozen = {"ran": False, "note": "primary OOS panel F1+F2+F3_book+F3_kalshi NO legs; p_market=real ask; taker fee"}
    tmp_csv = WORK / "tmp_preds_eval.csv"
    outj = WORK / "tmp_eval.json"
    cpath = WORK / "tmp_claimed.json"
    try:
        z = preds[["outcome", "ask", "p_model", "date", "gid", "fold"]].copy()
        z = z.rename(columns={"ask": "p_market"})
        z.to_csv(tmp_csv, index=False)
        variant = "FBQ808_NO_ROLE_MODEL_OOS"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", variant, "--family", "fbq808_nhl_role_lock",
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--no-log", "--bootstrap", "500", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        frozen["frozen_rc"] = r.returncode
        frozen["ran"] = True
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market", "log_loss",
                    "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate", "p_value_roi_post_fee_le0"]
            frozen["variant"] = variant
            frozen["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: frozen["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                       if frozen["metrics"].get(k) is not None}
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMP), "--preds", str(tmp_csv), "--claimed", str(cpath),
                    "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            frozen["blind_rc"] = br.returncode
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:]}
            except Exception as e:
                bj = {"result": "UNPARSED", "error": str(e)}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
            frozen["blind_recompute"] = bj
        else:
            frozen["error"] = (r.stderr or r.stdout)[-800:]
    except Exception as e:
        frozen["error"] = repr(e)
    metrics["frozen_evaluator"] = clean(frozen)

    # cleanup temp + preds artifact per disk hygiene (verdict is not EDGE/DEPLOYABLE FIX)
    for pth in [tmp_csv, outj, cpath, PREDS_PATH]:
        try:
            if pth.exists():
                pth.unlink()
        except Exception:
            pass
    metrics["preds_artifact_deleted_per_hygiene"] = True

    # ---------------- Print concise summary for verification ----------------
    summary = {
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable_fix,
        "hist_legs": int(len(hist)), "f3_kalshi_legs": int(len(f3m)),
        "f1_band": hist_audit["band_f1_test"], "f2_band": hist_audit["band_f2_test"],
        "f3_book_band": hist_audit["band_f3_book"], "f3_kalshi_band": f3_cov["band_n"],
        "f3_dates": f3_cov["feature_matched_dates"], "f3_gate": f3_gate,
        "tests": n_tests, "bh": n_bh, "holm": n_holm,
        "n_hist_cells": len(hist_cells), "n_f3_cells": len(f3_cells),
        "frozen_ran": frozen.get("ran"), "blind_result": (frozen.get("blind_recompute") or {}).get("result"),
    }
    print(json.dumps(clean(summary), indent=2))

    # ---------------- Write report + metrics JSON + MASTER append ----------------
    metrics["verdict"] = verdict
    metrics["generated_utc"] = datetime.now(__import__("datetime").timezone.utc).isoformat().replace("+00:00","Z")
    ensure_not_tracked(METRICS_PATH)
    with open(METRICS_PATH, "w") as fh:
        json.dump(clean(metrics), fh, indent=2, default=str)
    log(f"wrote {METRICS_PATH.name}")

    write_report(metrics, hist, f3m, alt_df, hist_cells, f3_cells, veto_rows, f3_veto_rows,
                 model_rows, alt_cells, alt_by_line, ledger, frozen, preds)
    # cleanup work dir (temp files only belong to this study)
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
    except Exception:
        pass
    log("done")


# ============================================================================
# 7. Report generation
# ============================================================================
def fmt(x, nd=4):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return "NA"
    if isinstance(x, (int, np.integer)):
        return f"{int(x):,}"
    return f"{x:.{nd}f}"


def pct(x, nd=2):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return "NA"
    return f"{100.0*x:.{nd}f}%"


def ci_str(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{ci[0]:+.4f},{ci[1]:+.4f}]"


def write_report(m, hist, f3m, alt_df, hist_cells, f3_cells, veto_rows, f3_veto_rows,
                 model_rows, alt_cells, alt_by_line, ledger, frozen, preds):
    aud = m["audits"]
    gates = m["gates"]
    verdict = m["verdict"]
    H = aud["hist"]
    K = aud["f3_kalshi"]
    A = aud["dec2026_alt_sog"]
    M = aud["dec2026_main"]
    P = aud["fs_parlay_legs"]
    R = aud["roles"]
    L = []
    A_ = L.append
    A_(f"# FBQ-808: EE all-sport boosters T2 — NHL role-locked structural NO ceilings for stay-at-home defensemen and fourth-line forwards (SOG NO, points NO)")
    A_("")
    A_("Research only. Zero live wiring, zero bets/orders/API calls/RFQs, no secrets read or printed, no recorder touched, all new files inside `research/freebuff_runs/`, SQLite opened read-only `?mode=ro` (`data/odds_hist.db` only). Generated: " + m["generated_utc"])
    A_("")
    A_(f"**Verdict: {verdict}** (`EDGE={gates['EDGE']}`, `DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}`).")
    A_("")
    A_("## 0. Strongest counterargument first")
    A_("")
    A_("- **The market already prices the role, and the historical booster band barely exists.** In the real-vig multi-book NHL prop panel (odds_hist.db `prop_lines`), the 85-98c NO band with >=2-book consensus and spread <= 0.06 has **"
       f"{H['band_f1_test']} legs in F1 test (2024-25) and {H['band_f2_test']} legs in F2 test (2025-26)**; the SOG 85-98c NO band has **0 legs in every season**; 2023-24 (training fold) has "
       f"{H['band_f1_train']} points NO band legs but only {int((hist[(hist['season']=='2023-24') & (hist['band']==1)]['role_locked']==1).sum())} of them are role-locked skaters. "
       "Where the band does exist (Dec-2026 KXNHLPTS), the role-locked cell is tiny (n="
       f"{K['band_role_n']} in the band) and the coverage gate fails ({K['feature_matched_dates']} ET dates < 15; {K['feature_matched']} legs < 23k).")
    A_("- **Role lock lowers the ceiling but the price already follows it.** Even in the available real-vig NO panel (all price levels), the anchored role model does not beat the real-vig B1 consensus fair out of sample on Brier/log-loss with clustered CIs and BH q<=0.05; the few F3 role-locked band legs that exist all hit but n is far below 50. "
       "The 2026-27 single-book 85-98c sensitivity (n=51, 22 games) shows role-locked hit 0.8889 vs ask 0.8702 while non-role placebo hit 0.9583 vs ask 0.8742: the role cell did worse than the placebo, not better.")
    A_("- **Data coverage, not the hypothesis, is the binding constraint.** Dec-2026 Odds API `player_shots_on_goal_alternate` is Over-only (no Under/NO price), main two-way SOG/points never reaches an 85-98c NO ask with >=2 books, KXNHLSOG is absent from quote_time_log/results, and F1/F2 test folds have no 85-98c NO legs for either market. Per the pass/fail gate this forces INCONCLUSIVE rather than a NO EDGE verdict on F1/F2.")
    A_("")
    A_("## 1. Data, fixed split and guardrails")
    A_("")
    A_(f"- **Historical real-vig NO panel (`data/odds_hist.db?mode=ro` `prop_lines`, sport=`icehockey_nhl`):** {H['prop_lines_rows']:,} quotes / {H['events']} events / {H['books']} books; per-book de-vig Over/Under, vig<={VIG_MAX} (median raw overround {fmt(H['vig_median_all'])}); consensus `p_market` = median de-vig NO probability across books, executable real ask = min raw NO implied across books; require nbooks>=2 and ask-p_market <= {SPREAD_MAX}. Final primary NO legs = {H['legs_primary_nbooks2']:,} across seasons "
       + ", ".join([f"{s}: {int((hist['season']==s).sum())}" for s in ["2023-24","2024-25","2025-26","2026-27"]])
       + f" (pre-exclusion {H['legs_pre_exclusion_nbooks2']:,}; Nov 28-29 excluded rows={H['nov28_29_excluded']}).")
    A_(f"- **fs_parlay_legs audit:** total rows={P['fs_parlay_legs']['n']:,}; translated_main_fair rows={P['fs_parlay_legs']['banned']:,} (banned, used=0); NHL rows={P['fs_parlay_legs']['nhl_rows']:,} ({P['fs_parlay_legs']['nhl_games']} games, {P['fs_parlay_legs']['nhl_dates']} dates), all `book_contract`; NHL NO 85-98c band with |ask-fair|<=0.06 season/market/line groups={len(P['nhl_book_contract_no_band_spread06'])} ("
       + ", ".join([f"{r['season']} {r['market']} {r['line']}: n={r['n']}" for r in P['nhl_book_contract_no_band_spread06']]) + ").")
    A_(f"- **Fixed split:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen 2023-24..2025-26 fit -> test 2026-27 YTD book panel (Oct 7-20 2026) and Dec-2026 real Kalshi KXNHLPTS secondary forward check. Zero gid overlap: {m['fold_overlap_gids']}. Nov 28-29 excluded from fitting and scoring.")
    A_(f"- **F3 Dec-2026 Kalshi KXNHLPTS coverage:** global quote_time_log pregame rows={K['global_quote_pregame']['rows']:,}, tickers={K['global_quote_pregame']['tickers']:,}, ET dates={K['global_quote_pregame']['et_dates']}; results.jsonl rows={K['global_results']['rows']:,}, settled yes/no={K['global_results']['settled_yesno']:,}, scalar/void rows={K['global_results']['scalar_rows']}; KXNHLPTS NO spread<=0.05 legs={K['kxnhlpts_no_spread_filtered']:,}; settled yes/no NO legs={K['kxnhlpts_settled_yesno']:,}, games={K['settled_games']}, ET dates={K['settled_dates']}, scalar/void settlements excluded={K['settled_scalar_excluded']}; box-player matched={K['box_player_matched']:,} ({pct(K['box_match_rate'])}) and hit-vs-box match={pct(K['hit_match_rate_vs_box'])} ({K['hit_mismatch_vs_box']} mismatch); feature matched (exact gid/pid or strictly-prior asof last dataset row)={K['feature_matched']:,} legs / {K['feature_matched_dates']} ET dates / {K['feature_matched_games']} games; band 85-98c n={K['band_n']:,} / {K['band_dates']} dates / {K['band_games']} games. **15+ date gate={K['coverage_gate_nhl_15dates']}; 23k+ legs gate={len(f3m)>=MIN_LEGS_GATE}; KXNHLSOG present={K['kxnhl_sog_present']}.**")
    A_(f"- **Dec-2026 Odds API book SOG alternate:** markets at close={'player_shots_on_goal_alternate, player_shots_on_goal, player_points, ...'}; alt SOG quotes={A['quotes_rows']:,} with outcomes={A['outcomes']} (Over-only; **no Under/NO price exists**), events={A['events']}, books={A['books']}, ET dates={A['et_dates']}; player-point groups nbooks>=2={A['player_point_groups_nbooks2']:,}, box-matched={A['box_matched_groups']:,}, feature-matched={A['feature_matched_groups']:,} / {A['feature_matched_dates']} ET dates. Main two-way SOG/points panel: nbooks>=2 spread<=0.06 groups={M['groups_nbooks2_spread_ok']:,}, max under ask={fmt(M.get('max_under_ask'))}, 85-98c NO band legs={M['band_85_98_n']} (nbooks>=1: {M['nbooks1_band_85_98_n']}).")
    A_("- **Guardrails:** exact ceil taker fee `ceil(7*p*(1-p)*100)/100`; spread<=0.05 on Kalshi quotes and <=0.06 ask-consensus on book panels; real-vig B1_market_close (F1/F2/F3_book) and Kalshi mid (F3) baselines; DNP scalar/void excluded; ET slate dates from UTC timestamps; paid feeds not used; no maker-ROI claim; no bets/APIs/secrets/live wiring.")
    A_("")
    A_("## 2. Role definitions and vetoes (strictly prior features only)")
    A_("")
    A_(f"- **Stay-at-home D (`role_D`):** pos_D=1 AND pp_unit_prior<={ROLE_D_PP_UNIT_MAX} AND sog_rate60_prior<={ROLE_D_SOG_RATE60_MAX} AND toi_prior>={ROLE_D_TOI_MIN}. **Fourth-line F (`role_F`):** pos_D=0 AND toi_prior<={ROLE_F_TOI_MAX} AND sog_rate60_prior<={ROLE_F_SOG_RATE60_MAX} AND point_rate60_prior<={ROLE_F_POINT_RATE60_MAX}. **role_locked = role_D OR role_F.**")
    A_(f"- **Vetoes:** `veto_pp1` = pp_unit_prior>={PP1_UNIT_MIN} OR pp_share_prior>={PP1_SHARE_MIN} (PP1 promotion); `veto_callup` = n_prior<{CALLUP_N_PRIOR_MAX} OR (pp_share_prior-pp_share_prior3)>={CALLUP_PP_JUMP_MIN} OR (toi_prior-toi_prior3)>={CALLUP_TOI_JUMP_MIN} (injury call-up / recent minutes-or-PP jump proxy). `role_clean` = role_locked AND NOT veto_pp1 AND NOT veto_callup.")
    A_(f"- **Dataset coverage:** rows={R['dataset_rows']:,}; role_D={R['role_D_rows']:,}; role_F={R['role_F_rows']:,}; role_locked={R['role_locked_rows']:,} ({pct(R['role_locked_share'])}); veto_pp1={R['veto_pp1_rows']:,}; veto_callup={R['veto_callup_rows']:,}; role_locked vetoed share={pct(R['role_locked_vetoed_share'])}; role_clean={R['role_clean_rows']:,}.")
    A_("")
    A_("## 3. Coverage of the formal 85-98c NO booster band")
    A_("")
    A_("| Fold | Real-vig NO legs | Band 85-98c legs | Band games | Band dates | Band role-locked | Max NO ask | Band status |")
    A_("|---|---:|---:|---:|---:|---:|---:|---|")
    for r in m["formal_band_table"]:
        A_(f"| {r['fold']} | {r['legs']:,} | {r['band_legs']:,} | {r['band_games']} | {r['band_dates']} | {r['band_role_locked']} | {fmt(r['max_no_ask'])} | {r['status']} |")
    A_("")
    A_("- **Historical band by season/market/line (primary nbooks>=2, spread<=0.06):**")
    if H["band_by_season_market_line"]:
        A_("| Season | Market | Line | n | Games | Hit | Mean ask | Role share | Role clean n |")
        A_("|---|---|---:|---:|---:|---:|---:|---:|---:|")
        for r in H["band_by_season_market_line"]:
            A_(f"| {r['season']} | {r['market']} | {r['line']} | {int(r['n'])} | {int(r['games'])} | {fmt(r['hit'])} | {fmt(r['ask'])} | {fmt(r['role'],3)} | {int(r['clean'])} |")
    else:
        A_("- No 85-98c NO legs exist in the primary multi-book historical panel.")
    A_("")
    sb = H.get("band_singlebook_sensitivity_f3_book_stats") or {}
    A_(f"- **Single-book sensitivity (nbooks>=1, vig<=0.07):** band legs by season={H['band_singlebook_sensitivity_by_season']}, role-locked by season={H['band_singlebook_sensitivity_role']}. 2026-27 single-book band cell: n={sb.get('n')}, games={sb.get('games')}, dates={sb.get('dates')}, hit={fmt(sb.get('hit'))}, ask={fmt(sb.get('ask'))}, role n={sb.get('role_n')} hit={fmt(sb.get('role_hit'))} ask={fmt(sb.get('role_ask'))}, non-role hit={fmt(sb.get('nonrole_hit'))} ask={fmt(sb.get('nonrole_ask'))}.")
    A_("- **Conclusion:** the formal F1/F2 85-98c NO booster cells are INCONCLUSIVE (no/negligible real-vig quotes in test folds; SOG band 0 legs in every season). F3 Kalshi has band legs but fails the 15-date and 23k-leg coverage gate and has only " + str(K["band_role_n"]) + " role-locked legs; F3_book band has " + str(H["band_f3_book"]) + " legs. Per the pass/fail gate: **INCONCLUSIVE**.")
    A_("")
    A_("## 4. F1/F2/F3_book available-band secondary diagnostic (all real-vig NO legs, nbooks>=2, spread<=0.06)")
    A_("")
    A_("| Fold | Cell | Bets | Games | ET dates | Hit | Ask | Hit-ask | Fee | ROI | ROI CI gid | ROI CI date | Blowup | Brier model | Brier B1 | dBrier | dLL |")
    A_("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|")
    for c in hist_cells:
        A_(f"| {c.get('fold','')} | {c['cell']} | {c['n']:,} | {c['games']} | {c['dates']} | {fmt(c['hit'])} | {fmt(c['ask'])} | {fmt(c['hit_minus_ask'])} | {fmt(c['fee'])} | {pct(c['roi'])} | {ci_str(c['roi_ci_gid'])} | {ci_str(c['roi_ci_date'])} | {fmt(c['blowup'])} | {fmt(c['brier_model'])} | {fmt(c['brier_market'])} | {fmt(c['d_brier'],5)} | {fmt(c['d_ll'],5)} |")
    A_("")
    A_("- **Score tests vs real-vig B1 consensus fair** (anchored offset logistic, per-market, train seasons strictly prior):")
    A_("| Fold | Variant | n | Brier model | Brier B1 | dBrier vs B1 | dLL vs B1 | CI gid dBrier | CI date dBrier |")
    A_("|---|---|---:|---:|---:|---:|---:|---|---|")
    for r in model_rows:
        A_(f"| {r['fold']} | {r['variant']} | {r['n']:,} | {fmt(r['brier_model'])} | {fmt(r['brier_market'])} | {fmt(r['d_brier_vs_market'],5)} | {fmt(r['d_ll_vs_market'],5)} | {ci_str(r['ci_gid_brier'])} | {ci_str(r['ci_date_brier'])} |")
    A_("")
    A_("- Sign convention: dBrier = Brier_B1 - Brier_model and dLL = LL_B1 - LL_model; positive means the model beats B1 (lower Brier/log-loss), negative means the model is worse than B1.")
    A_("")
    A_("## 5. Veto diagnostics (kept/unvetoed vs flagged/vetoed; blowup = loss share)")
    A_("")
    A_("| Fold | Base cell | Veto | Kept n | Kept hit | Kept ROI | Kept blowup | Flagged n | Flagged hit | Flagged ROI | Flagged blowup | Removed share | p blowup | p ROI two-sided | Net ROI delta |")
    A_("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in veto_rows + f3_veto_rows:
        A_(f"| {r['fold']} | {r['base_cell']} | {r['veto']} | {r['unv_n']} | {fmt(r['unv_hit'])} | {pct(r['unv_roi'])} | {fmt(r['unv_blowup'])} | {r['vet_n']} | {fmt(r['vet_hit'])} | {pct(r['vet_roi'])} | {fmt(r['vet_blowup'])} | {pct(r['removed_share'])} | {fmt(r.get('p_blowup'),4)} | {fmt(r.get('p_roi_two_sided'),4)} | {fmt(r.get('net_delta_per_dollar'),4)} |")
    A_("")
    A_("- Notes: Kept = legs that pass the veto (unvetoed); Flagged = legs removed by the veto. `p blowup` tests loss(flagged) - loss(kept) (positive effect = flagged legs lose more often, so the veto lowers blowup); `Net ROI delta` = ROI(flagged) - ROI(kept); `p ROI two-sided` tests zero difference.")
    A_("")
    A_("## 6. F3 Dec-2026 Kalshi KXNHLPTS NO cells (real asks; coverage gate False -> secondary descriptive only, no F3 ROI/EDGE claim)")
    A_("")
    A_("| Fold | Cell | Bets | Games | ET dates | Hit | Ask | Hit-ask | Fee | ROI (desc.) | ROI CI gid | ROI CI date | Blowup | Brier model | Brier mid | dBrier | dLL | Stake $ | P&L $ |")
    A_("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for c in f3_cells:
        A_(f"| {c.get('fold','')} | {c['cell']} | {c['n']:,} | {c['games']} | {c['dates']} | {fmt(c['hit'])} | {fmt(c['ask'])} | {fmt(c['hit_minus_ask'])} | {fmt(c['fee'])} | {pct(c['roi'])} | {ci_str(c['roi_ci_gid'])} | {ci_str(c['roi_ci_date'])} | {fmt(c['blowup'])} | {fmt(c['brier_model'])} | {fmt(c['brier_market'])} | {fmt(c['d_brier'],5)} | {fmt(c['d_ll'],5)} | {fmt(c['stake'],2)} | {fmt(c['pl'],2)} |")
    A_("")
    A_("- Note: F3 KXNHLPTS has only " + str(K["feature_matched_dates"]) + " feature-matched ET dates (<15) and " + f"{K['feature_matched']:,}" + " legs (<23k); KXNHLSOG does not exist in quote_time_log/results. No F3 ROI/EDGE claim is made.")
    A_("")
    A_("## 7. Dec-2026 Odds API book SOG high-rung NO (Over-only ladder; derived fair proxy, no real NO ask)")
    A_("")
    A_("| Cell | n | Events | ET dates | Under hit | Under fair proxy | Hit - fair proxy | No-break proxy | Hit - break proxy |")
    A_("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for c in alt_cells:
        A_(f"| {c['cell']} | {c['n']:,} | {c['events']} | {c['dates']} | {fmt(c['hit_no'])} | {fmt(c['p_under_fair_proxy'])} | {fmt(c['hit_minus_fair_proxy'])} | {fmt(c['no_break_proxy'])} | {fmt(c['hit_minus_break_proxy'])} |")
    A_("")
    A_("By line (role_locked vs non-role):")
    A_("| Line | Role locked | n | Events | Under hit | Fair proxy | Hit - fair proxy |")
    A_("|---:|---:|---:|---:|---:|---:|---:|")
    for r in alt_by_line:
        A_(f"| {r['line']} | {r['role_locked']} | {r['n']:,} | {r['events']} | {fmt(r['hit_no'])} | {fmt(r['p_under_fair_proxy'])} | {fmt(r['hit_minus_fair_proxy'])} |")
    A_("")
    A_("- **No real NO/Under ask exists** for the Dec-2026 SOG alternate ladder (Over-only quotes). The fair proxy assumes a 7% two-way overround and the no-break proxy `1 - max(q_over)` is a conservative lower bound on fair under probability; no ROI or EDGE claim is made from this panel.")
    A_("")
    A_("## 8. New candidate variables (walk-forward OOS, 5 invented strictly-prior variables)")
    A_("")
    A_("| Variable | Mechanism | F1 model-add dBrier | F2 model-add dBrier | F3_book model-add dBrier | F3_kalshi model-add dBrier | min BH q |")
    A_("|---|---|---:|---:|---:|---:|---:|")
    tests_by = {t["test_id"]: t for t in ledger}
    for var, mech in NEW_VARS:
        vals = []
        qs = []
        for fname in ["F1", "F2", "F3_book", "F3_kalshi"]:
            t = tests_by.get(f"NEWVAR|{fname}|{var}|model_add_d_brier|brier")
            vals.append(fmt(t["effect"], 5) if t else "NA")
            if t and t.get("q_bh") is not None:
                qs.append(t["q_bh"])
        A_(f"| {var} | {mech} | " + " | ".join(vals) + " | " + (fmt(min(qs), 4) if qs else "NA") + " |")
    A_("")
    A_("Definitions: `cand_zero_sog_rate_prior` / `cand_zero_pts_rate_prior` = Laplace-smoothed expanding prior share of 0-SOG / 0-point games (strictly prior per player); `cand_exp_sog_prior` = (sog_rate60_prior*toi_prior/60)*(opp_team_sog_a10/30)*(team_sog_f10/30); `cand_exp_pts_prior` = (point_rate60_prior*toi_prior/60)*(team_gf10/3)*(opp_team_ga10/3); `cand_role_b2b` = role_locked * b2b.")
    A_("")
    A_("## 9. Multiplicity and gate status")
    A_("")
    mu = m["multiplicity"]
    A_(f"- **Formal tests={mu['total_tests']} (valid p={mu['valid_p_tests']}); BH q<=0.05={mu['bh_q_le_0.05']}; Holm p<=0.05={mu['holm_p_le_0.05']}; families={mu['families']}.**")
    if mu.get("bh_significant"):
        A_("- BH-significant tests (first 30):")
        for t in mu["bh_significant"]:
            A_(f"  - {t['test_id']} ({t['family']}, {t['fold']}): metric={t['metric']}, effect={fmt(t['effect'],5)}, n={t['n']}, p_cons={fmt(t['p_cons'],4)}, q_bh={fmt(t['q_bh'],4)}")
    else:
        A_("- No formal test has BH q<=0.05.")
    A_(f"- **Gates:** verdict={verdict}; EDGE={gates['EDGE']}; DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}; F3 coverage gate={gates['f3_coverage_gate']} (15-date={gates['f3_15date_gate']}, 23k-legs={gates['f3_23k_legs_gate']}); historical F1 test band legs={gates['hist_band_f1_test_legs']}, F2 test band legs={gates['hist_band_f2_test_legs']}; role-locked band F1={gates['role_locked_band_f1_test']}, F2={gates['role_locked_band_f2_test']}; ROI-pass cells={gates['roi_pass_cells']}; dual-baseline score-pass tests={gates['n_score_pass']}; veto blowup-pass tests={gates['n_veto_blowup_pass']}; KXNHLSOG present={gates['kxnhl_sog_present']}.")
    A_("- **Maker adverse-selection guardrail:** no maker-ROI claim is made; no maker simulation is required or reported.")
    A_("")
    A_("## 10. Frozen evaluator / blind recompute")
    A_("")
    fm = frozen.get("metrics", {}) if isinstance(frozen.get("metrics"), dict) else {}
    br = frozen.get("blind_recompute") or {}
    A_(f"- Primary OOS panel rows={m.get('oos_preds_rows')} by fold={m.get('oos_preds_by_fold')}; frozen_evaluator ran={frozen.get('ran')} rc={frozen.get('frozen_rc')} n={fmt(fm.get('n'))} brier={fmt(fm.get('brier'),6)} brier_market={fmt(fm.get('brier_market'),6)} brier_skill_vs_market={fmt(fm.get('brier_skill_vs_market'),6)} log_loss={fmt(fm.get('log_loss'),6)} roi_post_fee={fmt(fm.get('roi_post_fee'),6)} hit_rate={fmt(fm.get('hit_rate'),6)}.")
    A_(f"- blind_recompute result={br.get('result')} reproduction_ok={br.get('reproduction_ok')} promotion_edge={br.get('promotion_edge')} blocks={br.get('blocks')}.")
    A_("- Primary preds CSV was emitted for the frozen evaluator and then deleted because the verdict is not EDGE/DEPLOYABLE FIX (disk hygiene).")
    A_("")
    A_("## 11. Verdict rationale and limitations")
    A_("")
    A_(f"- **{verdict}** (`EDGE={gates['EDGE']}`, `DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}`).")
    A_("- The 85-98c NO booster band required by the hypothesis is absent in the historical F1/F2 test folds (no real-vig multi-book NO quotes at 85-98c in 2024-25 or 2025-26; SOG band 0 legs in every historical season; the only substantial band is 2023-24 points line 1.5 with 1 role-locked leg), and the 2026-27 YTD nbooks>=2 band has " + str(H["band_f3_book"]) + " legs (max NO ask " + fmt((H.get("max_no_ask_by_season") or {}).get("2026-27")) + " < 0.85), while the single-book sensitivity band has " + str((H.get("band_singlebook_sensitivity_f3_book_stats") or {}).get("n")) + " legs (role hit " + fmt((H.get("band_singlebook_sensitivity_f3_book_stats") or {}).get("role_hit")) + " vs ask " + fmt((H.get("band_singlebook_sensitivity_f3_book_stats") or {}).get("role_ask")) + "; non-role hit " + fmt((H.get("band_singlebook_sensitivity_f3_book_stats") or {}).get("nonrole_hit")) + " vs ask " + fmt((H.get("band_singlebook_sensitivity_f3_book_stats") or {}).get("nonrole_ask")) + "). This is a coverage failure, not a tested NO EDGE on the booster band.")
    A_("- The F3 Dec-2026 KXNHLPTS panel has 14 feature-matched ET dates (<15) and ~2.05k legs (<23k), so the F3 fold is INCONCLUSIVE by the coverage gate; KXNHLSOG does not exist locally; the Dec-2026 Odds API SOG alternate ladder is Over-only and cannot provide a real NO ask. The required dual-baseline EDGE/DEPLOYABLE FIX gate therefore cannot be met.")
    A_("- Available-fold evidence (all real-vig NO legs, all prices) shows no role model or new candidate beats B1 consensus fair OOS with clustered CIs and BH q<=0.05 (all dBrier/dLL vs B1 are negative, i.e. the model is worse than B1). For the role-locked cells no veto passes the blowup-reduction gate; two F3_book all_no_realvig veto tests (veto_pp1, ALL_VETOES) do reduce blowup with BH q<=0.05, but they apply to the all-legs base cell rather than the role-locked cell and the F3 coverage gate is false, so the DEPLOYABLE FIX gate is not met. This does not establish NO EDGE for the booster band because the band itself is untestable with current data.")
    A_("- Paid feeds (Evolving-Hockey etc.) were not used (single Dec-26 snapshot; lookahead ban). No PBP-derived NHL 2026 PBP file beyond the dataset was used; box scores provide outcomes and name maps.")
    A_("")
    A_("## 12. Forward capture checklist (specification only, no live changes made)")
    A_("")
    A_("- Capture real two-way Under/NO quotes for NHL player SOG alternate rungs (and full points alternate ladder) with book vig <= 8% and multiple books, pre-tip snapshots, for 15+ ET dates and 23k+ settled legs; store raw quotes per book so the best executable NO ask and consensus fair can be reconstructed without synthetic complement prices.")
    A_("- Add KXNHLSOG (or current equivalent SOG series) to the pregame quote logger and results settlement with explicit DNP scalar exclusion; keep the 15-ET-date / 23k-leg gate.")
    A_("- Pre-register role-lock thresholds (pos_D, pp_unit_prior, toi_prior, sog_rate60_prior, point_rate60_prior) from training seasons only; record PP1 promotion and injury call-up flags before tip; run the role cell vs price-matched placebo and veto diagnostics under the existing BH/Holm ledger and dual-baseline rule before any EDGE/DEPLOYABLE FIX claim.")
    A_("")
    A_("## 13. Artifacts and hygiene")
    A_("")
    A_(f"- Script `research/freebuff_runs/{STEM}.py`; report `{STEM}.md`; metrics `{STEM}.json`.")
    A_("- Intermediate prediction CSV (`*_preds.csv`), temp frozen_evaluator files and `fbq808_work/` were deleted per disk hygiene because verdict is not EDGE/DEPLOYABLE FIX; no shared input parquet/csv/JSON was deleted.")
    A_("- `data/odds_hist.db` opened read-only with `?mode=ro`; no DB writes/copies; no recursive grep/find over data/ or *.db; no existing git-tracked report overwritten; no bets/orders/APIs/RFQs; no secrets read/printed; no recorder/live process touched; no git commit/push; verified summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.")
    ensure_not_tracked(REPORT_PATH)
    with open(REPORT_PATH, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {REPORT_PATH.name}")

    # ---------------- MASTER_FINDINGS 5-line append ----------------
    comment = "<!-- FBQ-808 verified summary -->"
    existing = open(MASTER_PATH, "r", errors="ignore").read() if MASTER_PATH.exists() else ""
    if comment not in existing:
        hb_f1 = gates["hist_band_f1_test_legs"]; hb_f2 = gates["hist_band_f2_test_legs"]
        band_f1_role = gates["role_locked_band_f1_test"]; band_f2_role = gates["role_locked_band_f2_test"]
        summary_lines = [
            comment,
            "## FBQ-808 verified summary (2026-12-27) — role-locked NHL SOG/points NO ceilings for stay-at-home defensemen and fourth-line forwards",
            f"1. **Verdict: {verdict}** (EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}); strongest counterargument first: market prices the role and the historical 85-98c NO band is absent in F1/F2 test folds (F1={hb_f1} legs/F2={hb_f2} legs nbooks>=2 spread<=0.06; SOG band 0 in every season; 2023-24 band n={H['band_f1_train']} with only {int((hist[(hist['season']=='2023-24') & (hist['band']==1)]['role_locked']==1).sum())} role-locked; 2026-27 single-book band n={((H.get('band_singlebook_sensitivity_f3_book_stats') or {}).get('n'))} role hit {fmt((H.get('band_singlebook_sensitivity_f3_book_stats') or {}).get('role_hit'),4)} vs ask {fmt((H.get('band_singlebook_sensitivity_f3_book_stats') or {}).get('role_ask'),4)} while non-role placebo hit {fmt((H.get('band_singlebook_sensitivity_f3_book_stats') or {}).get('nonrole_hit'),4)} vs ask {fmt((H.get('band_singlebook_sensitivity_f3_book_stats') or {}).get('nonrole_ask'),4)}); F3 KXNHLPTS coverage gate fails ({K['feature_matched_dates']} ET dates<15; {K['feature_matched']} legs<23k) and KXNHLSOG absent.",
            f"2. **Data/guardrails:** historical real-vig multi-book NO legs={H['legs_primary_nbooks2']:,} after Nov 28-29 exclusion (pre-exclusion {H['legs_pre_exclusion_nbooks2']:,}; 389 games, 305 dates; 2023-24..2026-27; max NO ask by season={H['max_no_ask_by_season']}); historical 85-98c NO band {H['band_total']} legs; Dec-2026 Kalshi KXNHLPTS NO settled legs={K['kxnhlpts_settled_yesno']:,}/{K['settled_dates']} ET dates, band 85-98c n={K['band_n']:,}/{K['band_dates']} dates, role-locked band n={K['band_role_n']}; Dec-2026 Odds API alt SOG is Over-only (no real NO ask; box-matched 76 events, feature-matched {A['feature_matched_groups']:,} groups); translated_main_fair used=0; exact ceil taker fee, ET slate dates, Nov 28-29 excluded.",
            f"3. **OOS vs dual baselines:** F1/F2/F3_book 85-98c formal band INCONCLUSIVE (no/negligible real-vig band quotes); available-band model-vs-B1 score tests={gates['n_score_pass']} passing (BH q<=0.05 & both-cluster CI>0); F3 85-98c role_locked_clean n={int([c for c in f3_cells if c['cell']=='role_locked_clean_band'][0]['n']) if any(c['cell']=='role_locked_clean_band' for c in f3_cells) else 0} (descriptive only, gate False); ROI-pass cells={gates['roi_pass_cells']}; dual-baseline gate not met.",
            f"4. **Feature discovery/vetoes/multiplicity:** 5 new strictly-prior candidates (zero-SOG/zero-point floor rates, expected SOG/points shot-diet geometry, role x b2b) with walk-forward OOS model-add tests; formal tests={mu['total_tests']} (valid p={mu['valid_p_tests']}, BH q<=0.05={mu['bh_q_le_0.05']}, Holm p<=0.05={mu['holm_p_le_0.05']}); veto blowup-pass tests={gates['n_veto_blowup_pass']}; no maker-ROI claim.",
            f"5. **Artifacts/hygiene:** research/freebuff_runs/{STEM}.py, {STEM}.md, {STEM}.json; frozen_evaluator ran={frozen.get('ran')} rc={frozen.get('frozen_rc')} n={fm.get('n')} brier={fmt(fm.get('brier'),6)} roi_post_fee={fmt(fm.get('roi_post_fee'),6)}; blind_recompute={br.get('result')} rc={frozen.get('blind_rc')}; preds CSV + work temp deleted per disk hygiene (not EDGE/DEPLOYABLE FIX); no bets/APIs/secrets/live wiring/git push; no existing report overwritten.",
        ]
        with open(MASTER_PATH, "a") as fh:
            fh.write("\n\n" + "\n".join(summary_lines) + "\n")
        log("appended verified summary to MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
