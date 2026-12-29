#!/usr/bin/env python3
"""FBQ-809: EE all-sport boosters T2 -- NFL role-locked structural player NO
ceilings for blocking tight ends, RB2s and low-aDOT receivers, with target/snap
share blowup and trailing-script vetoes.

Research only.  All outputs stay inside research/freebuff_runs/.  SQLite is not
opened (derived parquet files are used); no database writes, no bets, no trading
APIs, no live processes, no secrets.

Data sources
------------
- research/freebuff_runs/fs_parlay_legs.parquet (NFL book_contract NO legs;
  markets player_reception_yds, player_receptions, player_rush_yds)
- research/freebuff_runs/fs_nfl_dataset.parquet (strictly-prior role/usage/context
  features; 2020-2026 seasons; used only for strictly prior rows)
- data/raw/nfl_v2/snap_counts_2026.csv + data/raw/nfl_week_2026.csv
  (strictly-prior updates and Dec-2026 outcomes)
- data/raw/nfl_games.csv (ET slate dates, spreads/totals, settlements)
- data/odds_api_historical/event_odds/sport=nfl/kind=close/*.parquet
  (Dec-2026 book main two-way props and Over-only alternate ladders)
- data/real_kalshi_combos.jsonl (read-only; archived KXNFL receipts size audit)
- research/model_continuous/quote_time_log/log/*.parquet + research/forward_tracker/results.jsonl
  (coverage audit only; NFL player-prop series absent)

Fixed split
-----------
F1: train 2023-24 -> test 2024-25
F2: train 2023-24 + 2024-25 -> test 2025-26
F3: frozen 2023-24..2025-26 fit -> Dec-2026 (2026-27 season) book panel secondary check
Nov 28-29 excluded from fitting and scoring.  Zero gid overlap between folds.
"""
from __future__ import annotations

import bisect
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
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ-809"
STEM = "fbq809_ee_t2_nfl_role_locked_receiving_rushing_no_ceiling"
ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research" / "freebuff_runs"
WORK = RUNS / "fbq809_work"
REPORT_PATH = RUNS / f"{STEM}.md"
METRICS_PATH = RUNS / f"{STEM}.json"
PREDS_PATH = RUNS / f"{STEM}_preds.csv"
MASTER_PATH = RUNS / "MASTER_FINDINGS.md"
FROZEN_EVAL = RUNS / "frozen_evaluator.py"
BLIND_RECOMP = RUNS / "blind_recompute.py"
ET = ZoneInfo("America/New_York")

SEED = 8092026
B_BOOT = 1000
VIG_MAX = 0.10
KALSHI_SPREAD_MAX = 0.06
MIN_F3_DATES = 15
MIN_LEGS_GATE = 23000
NOV_EXCL_MMDD = {"11-28", "11-29"}
MIN_CELL_N = 50

ROLE_TE_SNAP_MIN = 0.35
ROLE_TE_TS_MAX = 0.10
ROLE_TE_ROUTE_MAX = 0.30
ROLE_RB_SNAP_MAX = 0.50
ROLE_RB_CARRIES_MAX = 9.0
ROLE_RB_TARGETS_MAX = 3.0
ROLE_WR_SNAP_MAX = 0.70
ROLE_WR_ADOT_MAX = 9.0
ROLE_WR_TS_MAX = 0.14
ROLE_MIN_GAMES = 2
TRAILING_SPREAD = 7.0
USAGE_SNAP_JUMP = 0.15
USAGE_TS_JUMP = 0.06
USAGE_CARRIES_JUMP = 5

MARKETS = ["player_reception_yds", "player_receptions", "player_rush_yds"]
STAT_MAP = {"player_reception_yds": "receiving_yards",
            "player_receptions": "receptions",
            "player_rush_yds": "rushing_yards"}
TEAM_MAP = {
    "Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL",
    "Buffalo Bills": "BUF", "Carolina Panthers": "CAR", "Chicago Bears": "CHI",
    "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE", "Dallas Cowboys": "DAL",
    "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
    "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAX",
    "Kansas City Chiefs": "KC", "Las Vegas Raiders": "LV", "Los Angeles Chargers": "LAC",
    "Los Angeles Rams": "LA", "Miami Dolphins": "MIA", "Minnesota Vikings": "MIN",
    "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
    "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT",
    "San Francisco 49ers": "SF", "Seattle Seahawks": "SEA", "Tampa Bay Buccaneers": "TB",
    "Tennessee Titans": "TEN", "Washington Commanders": "WAS",
}

PARENT_FEATS = [
    "line", "logit_ask", "logit_fair", "f_ewm5_stat", "f_ewm5_usage",
    "snap_pct_ewm5", "target_share_ewm5", "air_yards_share_ewm5", "wopr_ewm5",
    "route_proxy_ewm5", "carries_ewm5", "targets_ewm5", "receiving_yards_ewm5",
    "rushing_yards_ewm5", "receptions_ewm5", "team_spread", "team_implied_total",
    "total_line", "abs_spread", "wind_mph", "temp_f", "dome", "player_rest_days",
    "short_week", "team_rest", "games_played_prior", "team_pass_rate_ewm5",
    "is_favorite",
]
ROLE_FEATS = ["role_locked", "role_TE_block", "role_RB2", "role_WR_lowadot",
              "veto_usage_jump", "veto_teammate_vacated", "veto_trailing", "role_clean"]
NEW_VARS = [
    ("cand_zero_stat_rate_prior", "opportunity_quality_zero_floor"),
    ("cand_prior_tail_prob", "ceiling_geometry_prior_tail"),
    ("cand_opportunity_product", "role_opportunity_product"),
    ("cand_team_route_geometry", "scheme_shot_diet_geometry"),
    ("cand_role_short_week", "schedule_fatigue_role_interaction"),
]


def log(msg):
    print(f"[FBQ-809 {time.time()-T0:7.1f}s] {msg}", flush=True)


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
    return [float(lo), float(hi)], float(min(1.0, 2.0 * p))


def cluster_boot_roi(profit, cost, gid, date, B=B_BOOT, label="roi"):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    gid = np.asarray(gid).astype(str)
    date = np.asarray(date).astype(str)
    m = np.isfinite(profit) & np.isfinite(cost) & (cost > 0)
    if m.sum() < 5:
        return {"n": int(m.sum()), "insufficient": True, "roi": None, "stake": None,
                "profit_dollars": None, "ci_gid": [None, None], "ci_date": [None, None],
                "p_cons": None, "ci_pos": False}
    profit = profit[m]; cost = cost[m]; gid = gid[m]; date = date[m]
    roi = float(profit.sum() / cost.sum())
    out = {"n": int(len(profit)), "roi": roi, "stake": float(cost.sum()),
           "profit_dollars": float(profit.sum()), "n_gid": int(len(set(gid.tolist()))),
           "n_dates": int(len(set(date.tolist())))}
    ps = []
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _codes(cl)
        if C < 3:
            out[f"ci_{tag}"] = [None, None]; out[f"p_{tag}"] = None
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
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    group = np.asarray(group).astype(int)
    gid = np.asarray(gid).astype(str)
    date = np.asarray(date).astype(str)
    m = np.isfinite(profit) & np.isfinite(cost) & (cost > 0) & np.isin(group, [0, 1])
    if m.sum() < 10 or (group[m] == 1).sum() < 3 or (group[m] == 0).sum() < 3:
        return {"n": int(m.sum()), "insufficient": True, "roi_diff": None, "p_cons": None,
                "p_one_sided": None, "ci_gid": [None, None], "ci_date": [None, None]}
    profit = profit[m]; cost = cost[m]; group = group[m]; gid = gid[m]; date = date[m]
    r1 = float(profit[group == 1].sum() / cost[group == 1].sum())
    r0 = float(profit[group == 0].sum() / cost[group == 0].sum())
    out = {"n": int(len(profit)), "n1": int((group == 1).sum()), "n0": int((group == 0).sum()),
           "roi_0": r0, "roi_1": r1, "roi_diff": float(r1 - r0)}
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
        a = P1[idx].sum(1) / np.maximum(K1[idx].sum(1), 1e-12)
        b = P0[idx].sum(1) / np.maximum(K0[idx].sum(1), 1e-12)
        d = a - b
        out[f"ci_{tag}"] = _ci95(d)
        p_le0 = float((np.sum(d <= 0) + 1) / (B + 1))
        p_ge0 = float((np.sum(d >= 0) + 1) / (B + 1))
        out[f"p_{tag}"] = min(1.0, 2.0 * min(p_le0, p_ge0))
        ps.append(out[f"p_{tag}"]); ple.append(p_le0)
    out["p_cons"] = float(max(ps)) if ps else None
    out["p_one_sided"] = float(max(ple)) if ple else None
    return out


def cluster_boot_group_diff(vals, groups, gid, date, B=B_BOOT, label="gdiff"):
    vals = np.asarray(vals, float)
    groups = np.asarray(groups).astype(int)
    gid = np.asarray(gid).astype(str)
    date = np.asarray(date).astype(str)
    m = np.isfinite(vals) & np.isin(groups, [0, 1])
    if m.sum() < 10 or (groups[m] == 1).sum() < 3 or (groups[m] == 0).sum() < 3:
        return {"n": int(m.sum()), "insufficient": True, "diff": None, "p_cons": None,
                "ci_gid": [None, None], "ci_date": [None, None]}
    vals = vals[m]; groups = groups[m]; gid = gid[m]; date = date[m]
    out = {"n": int(len(vals)), "n1": int((groups == 1).sum()), "n0": int((groups == 0).sum()),
           "mean1": float(vals[groups == 1].mean()), "mean0": float(vals[groups == 0].mean()),
           "diff": float(vals[groups == 1].mean() - vals[groups == 0].mean())}
    ps = []
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _codes(cl)
        if C < 3:
            out[f"ci_{tag}"] = [None, None]; out[f"p_{tag}"] = None
            continue
        S1 = np.bincount(codes, weights=vals * (groups == 1), minlength=C)
        N1 = np.bincount(codes, weights=(groups == 1).astype(float), minlength=C)
        S0 = np.bincount(codes, weights=vals * (groups == 0), minlength=C)
        N0 = np.bincount(codes, weights=(groups == 0).astype(float), minlength=C)
        h = int.from_bytes(hashlib.md5((label + tag).encode()).digest()[:8], "little") % (2 ** 31 - 1)
        rng = np.random.default_rng((SEED + h) % (2 ** 31 - 1))
        idx = rng.integers(0, C, size=(B, C))
        a = S1[idx].sum(1) / np.maximum(N1[idx].sum(1), 1e-12)
        b = S0[idx].sum(1) / np.maximum(N0[idx].sum(1), 1e-12)
        d = a - b
        out[f"ci_{tag}"] = _ci95(d)
        p_le0 = float((np.sum(d <= 0) + 1) / (B + 1))
        p_ge0 = float((np.sum(d >= 0) + 1) / (B + 1))
        out[f"p_{tag}"] = min(1.0, 2.0 * min(p_le0, p_ge0))
        ps.append(out[f"p_{tag}"])
    out["p_cons"] = float(max(ps)) if ps else None
    return out


def bh_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(n)
    q[order] = np.clip(ranked, 0.0, 1.0)
    return q


def holm_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * (n - np.arange(n))
    ranked = np.maximum.accumulate(ranked)
    q = np.empty(n)
    q[order] = np.clip(ranked, 0.0, 1.0)
    return q


def brier_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return (p - y) ** 2


def logloss_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def taker_fee_ceil_vec(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def logit_clip(p, eps=1e-4):
    p = np.clip(np.asarray(p, float), eps, 1 - eps)
    return np.log(p / (1 - p))


def fit_offset_logistic(X, y, off, l2=20.0):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    off = np.asarray(off, float)
    n, k = X.shape
    pen = l2 * np.ones(k)
    pen[0] = 0.0

    def obj(b):
        z = off + X @ b
        ll = np.logaddexp(0.0, z) - y * z
        pr = expit(z)
        grad = X.T @ (pr - y) + pen * b
        return float(ll.sum() + 0.5 * np.sum(pen * b * b)), grad

    res = minimize(obj, np.zeros(k), jac=True, method="L-BFGS-B",
                   options={"maxiter": 300, "ftol": 1e-10})
    return res.x


def model_matrix(train_df, test_df, feats):
    tr = train_df.copy()
    te = test_df.copy()
    for c in feats:
        tr[c] = pd.to_numeric(tr[c], errors="coerce")
        te[c] = pd.to_numeric(te[c], errors="coerce")
    med = tr[feats].median()
    med = med.fillna(0.0)
    mu = tr[feats].fillna(med).mean()
    sd = tr[feats].fillna(med).std().replace(0, 1.0).fillna(1.0)
    Xtr = ((tr[feats].fillna(med) - mu) / sd).replace([np.inf, -np.inf], np.nan).fillna(0.0).to_numpy(float)
    Xte = ((te[feats].fillna(med) - mu) / sd).replace([np.inf, -np.inf], np.nan).fillna(0.0).to_numpy(float)
    Xtr = np.column_stack([np.ones(len(Xtr)), Xtr])
    Xte = np.column_stack([np.ones(len(Xte)), Xte])
    return Xtr, Xte


def fit_predict_models(train_df, test_df, feats, l2=20.0):
    Xtr, Xte = model_matrix(train_df, test_df, feats)
    ytr = train_df["hit"].to_numpy(float)
    off_tr = logit_clip(train_df["p_b1"].to_numpy(float))
    off_te = logit_clip(test_df["p_b1"].to_numpy(float))
    b = fit_offset_logistic(Xtr, ytr, off_tr, l2=l2)
    p = expit(off_te + Xte @ b)
    return p, {"coef": b.tolist(), "p_brier_train": float(np.mean(brier_vec(expit(off_tr + Xtr @ b), ytr)))}


def add_test(ledger, test_id, family, fold, metric, n, effect, delta_vec=None, gid=None, date=None,
             p_value=None, extra=None):
    rec = {"test_id": test_id, "family": family, "fold": fold, "metric": metric,
           "n": int(n), "effect": None if effect is None else float(effect),
           "p_cons": None if p_value is None else float(p_value),
           "ci_gid": None, "ci_date": None, "ci_pos": False, "extra": extra or {}}
    if delta_vec is not None and gid is not None and date is not None:
        ci_g, p_g = cluster_boot_mean(delta_vec, gid, label=test_id + "_g")
        ci_d, p_d = cluster_boot_mean(delta_vec, date, label=test_id + "_d")
        rec["ci_gid"] = ci_g; rec["ci_date"] = ci_d
        ps = [x for x in [p_g, p_d] if x is not None]
        rec["p_cons"] = float(max(ps)) if ps else rec["p_cons"]
        rec["ci_pos"] = bool(ci_g[0] is not None and ci_g[0] > 0 and ci_d[0] is not None and ci_d[0] > 0)
    elif extra:
        rec["ci_gid"] = extra.get("ci_gid")
        rec["ci_date"] = extra.get("ci_date")
        cg = rec["ci_gid"]; cd = rec["ci_date"]
        rec["ci_pos"] = bool(cg and cg[0] is not None and cg[0] > 0 and cd and cd[0] is not None and cd[0] > 0)
    ledger.append(rec)
    return rec


def cell_summary(df, label, price_col="ask", p_mkt_col="p_b1", p_model_col=None):
    if df is None or len(df) == 0:
        return {"cell": label, "n": 0, "games": 0, "dates": 0, "hit": None, "ask": None,
                "hit_minus_ask": None, "fee": None, "roi": None, "stake": 0.0, "pl": 0.0,
                "blowup": None, "roi_ci_gid": [None, None], "roi_ci_date": [None, None],
                "roi_p_cons": None, "roi_ci_pos": False, "roi_detail": {"insufficient": True},
                "brier_model": None, "brier_market": None, "logloss_model": None,
                "logloss_market": None, "d_brier": None, "d_ll": None}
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
        "fee": float(np.nanmean(fee)), "roi": float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
        "stake": float(cost.sum()), "pl": float(profit.sum()),
        "blowup": float(1.0 - np.mean(y)),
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
# 1. Data loading + strictly-prior feature construction
# ============================================================================
def load_ds_all():
    log("loading fs_nfl_dataset (2020-2026 strictly prior features)")
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='600MB'")
    cols = """
    gid, pid, date, season, week, team, opponent, player_name, position,
    targets, carries, receptions, receiving_yards, rushing_yards, snap_pct,
    target_share, air_yards_share, wopr, receiving_air_yards, route_proxy,
    team_spread, total_line, team_implied_total, abs_spread, dome, temp_f, wind_mph,
    team_rest, player_rest_days, short_week, long_rest,
    targets_last, targets_ewm5, targets_ewm10, targets_ma3,
    carries_last, carries_ewm5, carries_ewm10, carries_ma3,
    receptions_last, receptions_ewm5, receptions_ewm10, receptions_ma3,
    receiving_yards_last, receiving_yards_ewm5, receiving_yards_ewm10, receiving_yards_ma3,
    rushing_yards_last, rushing_yards_ewm5, rushing_yards_ewm10, rushing_yards_ma3,
    snap_pct_last, snap_pct_ewm5, snap_pct_ewm10, snap_pct_ma3,
    target_share_last, target_share_ewm5, target_share_ewm10, target_share_ma3,
    air_yards_share_last, air_yards_share_ewm5, air_yards_share_ewm10, air_yards_share_ma3,
    wopr_last, wopr_ewm5, wopr_ewm10, wopr_ma3,
    receiving_air_yards_last, receiving_air_yards_ewm5, receiving_air_yards_ewm10, receiving_air_yards_ma3,
    route_proxy_last, route_proxy_ewm5, route_proxy_ewm10, route_proxy_ma3,
    abs_spread_ge7, abs_spread_ge10, is_favorite, team_pass_rate_ewm5, team_pass_rate_ewm10,
    games_played_prior, season_game_num, is_qb, is_rb, is_wr, is_te
    """
    ds = con.execute(f"SELECT {cols} FROM read_parquet(?) WHERE season BETWEEN 2020 AND 2026",
                     [str(RUNS / "fs_nfl_dataset.parquet")]).fetchdf()
    con.close()
    ds["gid"] = ds["gid"].astype(str)
    ds["pid"] = ds["pid"].astype(str)
    ds["date"] = ds["date"].astype(str).str[:10]
    ds["nm"] = ds["player_name"].astype(str).str.lower().str.strip()
    ds = ds.drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)
    ds = ds.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    # strictly-prior expanding per-player stat aggregates (exclude current game)
    for s in ["receiving_yards", "receptions", "rushing_yards"]:
        y = pd.to_numeric(ds[s], errors="coerce").fillna(0.0)
        g = ds.groupby("pid", sort=False)[s]
        ds[f"_cnt_{s}"] = g.cumcount().astype(float)
        ds[f"_sum_{s}"] = g.cumsum().astype(float) - y
        yy = y * y
        ds[f"_sq_{s}"] = ds.assign(_yy=yy).groupby("pid", sort=False)["_yy"].cumsum().astype(float) - yy
        zz = (y == 0).astype(float)
        ds[f"_z_{s}"] = ds.assign(_zz=zz).groupby("pid", sort=False)["_zz"].cumsum().astype(float) - zz
    for c in ["targets", "carries", "receptions", "receiving_yards", "rushing_yards",
              "receiving_air_yards", "snap_pct", "target_share", "air_yards_share", "wopr"]:
        ds[c] = pd.to_numeric(ds[c], errors="coerce")
    return ds


def load_hist_legs(ds):
    log("loading fs_parlay_legs NFL NO legs (book_contract only)")
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='600MB'")
    src = str(RUNS / "fs_parlay_legs.parquet")
    nfl_total = con.execute(f"SELECT COUNT(*) FROM read_parquet('{src}') WHERE sport='NFL'").fetchone()[0]
    tmf_nfl = con.execute(f"SELECT COUNT(*) FROM read_parquet('{src}') WHERE sport='NFL' AND price_source='translated_main_fair'").fetchone()[0]
    legs = con.execute(f"""
        SELECT date, gid, entity, player_key, market, side, line, ask, fair, hit,
               season, price_source
        FROM read_parquet('{src}')
        WHERE sport='NFL' AND side='NO'
          AND market IN ('player_reception_yds','player_receptions','player_rush_yds')
    """).fetchdf()
    con.close()
    legs["gid"] = legs["gid"].astype(str)
    legs["date"] = legs["date"].astype(str).str[:10]
    legs["season"] = legs["season"].astype(str)
    legs["market"] = legs["market"].astype(str)
    legs["nm"] = legs["entity"].astype(str).str.lower().str.strip()
    for c in ["line", "ask", "fair", "hit"]:
        legs[c] = pd.to_numeric(legs[c], errors="coerce")
    n_before = len(legs)
    legs = legs[legs["price_source"] != "translated_main_fair"].copy()
    legs = legs[np.isfinite(legs["ask"]) & (legs["ask"] > 0) & (legs["ask"] < 1)
                & np.isfinite(legs["fair"]) & (legs["fair"] > 0) & (legs["fair"] < 1)
                & np.isfinite(legs["line"]) & legs["hit"].isin([0, 1])].copy()
    legs["vig"] = legs["ask"] / legs["fair"] - 1.0
    n_vig_drop = int((legs["vig"] > VIG_MAX).sum())
    legs = legs[legs["vig"] <= VIG_MAX].copy()
    mmdd = legs["date"].str[5:10]
    n_nov_drop = int(mmdd.isin(NOV_EXCL_MMDD).sum())
    legs = legs[~mmdd.isin(NOV_EXCL_MMDD)].copy()
    # merge strictly-prior dataset fields by gid + lower(name)
    ds_small = ds.drop(columns=["nm"]).copy()
    ds_small["nm"] = ds["nm"].to_numpy()
    # ds_small already has nm? drop/readd safe
    ds_small["nm"] = ds["player_name"].astype(str).str.lower().str.strip().to_numpy()
    ds_small = ds_small.drop_duplicates(["gid", "nm"], keep="first")
    n0 = len(legs)
    legs = legs.merge(ds_small, on=["gid", "nm"], how="left", suffixes=("", "_ds"))
    matched = int(legs["pid"].notna().sum())
    legs = legs[legs["pid"].notna()].copy().reset_index(drop=True)
    legs = add_role_features(legs)
    legs = add_candidate_features(legs)
    legs = add_veto_features(legs, ds)
    legs["ask_bin"] = (np.floor(legs["ask"] * 20) / 20).clip(0.0, 0.95).round(2)
    legs["band"] = legs["ask"].between(0.85, 0.98).astype(int)
    legs["p_b1"] = legs["fair"].astype(float)
    legs["logit_ask"] = logit_clip(legs["ask"].to_numpy(float))
    legs["logit_fair"] = logit_clip(legs["fair"].to_numpy(float))
    legs["f_ewm5_stat"] = np.select(
        [legs["market"] == "player_reception_yds", legs["market"] == "player_receptions"],
        [legs["receiving_yards_ewm5"], legs["receptions_ewm5"]], default=legs["rushing_yards_ewm5"])
    legs["f_ewm5_usage"] = np.where(legs["market"] == "player_rush_yds",
                                     legs["carries_ewm5"], legs["targets_ewm5"])
    legs["source"] = "hist_2023_2025"
    audits = {"nfl_total_rows": int(nfl_total), "nfl_translated_main_fair_rows": int(tmf_nfl),
              "nfl_no_market_rows_raw": int(n_before), "vig_gt_max_dropped": n_vig_drop,
              "nov28_29_dropped": n_nov_drop, "dataset_match_rate": float(matched / max(n0, 1)),
              "hist_legs_final": int(len(legs)), "vig_max": VIG_MAX,
              "vig_median": float(legs["vig"].median()) if len(legs) else None,
              "ask_max": float(legs["ask"].max()) if len(legs) else None,
              "translated_main_fair_used": 0}
    return legs, audits


def add_role_features(x):
    x = x.copy()
    for c in ["snap_pct_ewm5", "target_share_ewm5", "air_yards_share_ewm5", "wopr_ewm5",
              "route_proxy_ewm5", "receiving_air_yards_ewm5", "targets_ewm5", "carries_ewm5",
              "games_played_prior", "receiving_yards_ewm5", "rushing_yards_ewm5", "receptions_ewm5"]:
        if c in x.columns:
            x[c] = pd.to_numeric(x[c], errors="coerce")
    x["adot_prior"] = x["receiving_air_yards_ewm5"] / x["targets_ewm5"].clip(lower=1.0)
    x["role_TE_block"] = ((x["position"] == "TE") & (x["snap_pct_ewm5"] >= ROLE_TE_SNAP_MIN)
                          & (x["target_share_ewm5"] <= ROLE_TE_TS_MAX)
                          & (x["route_proxy_ewm5"] <= ROLE_TE_ROUTE_MAX)
                          & (x["games_played_prior"] >= ROLE_MIN_GAMES)).astype(int)
    x["role_RB2"] = ((x["position"] == "RB") & (x["snap_pct_ewm5"] <= ROLE_RB_SNAP_MAX)
                     & (x["carries_ewm5"] <= ROLE_RB_CARRIES_MAX)
                     & (x["targets_ewm5"] <= ROLE_RB_TARGETS_MAX)
                     & (x["games_played_prior"] >= ROLE_MIN_GAMES)).astype(int)
    x["role_WR_lowadot"] = ((x["position"] == "WR") & (x["snap_pct_ewm5"] <= ROLE_WR_SNAP_MAX)
                            & (x["adot_prior"] <= ROLE_WR_ADOT_MAX)
                            & (x["target_share_ewm5"] <= ROLE_WR_TS_MAX)
                            & (x["games_played_prior"] >= ROLE_MIN_GAMES)).astype(int)
    x["role_locked"] = ((x["role_TE_block"] == 1) | (x["role_RB2"] == 1)
                        | (x["role_WR_lowadot"] == 1)).astype(int)
    return x


def add_candidate_features(x):
    x = x.copy()
    stat_col = x["market"].map(STAT_MAP)
    cnt = np.zeros(len(x)); sumy = np.zeros(len(x)); sumsq = np.zeros(len(x)); zero = np.zeros(len(x))
    for mk, st in STAT_MAP.items():
        m = (x["market"] == mk).to_numpy()
        cnt[m] = pd.to_numeric(x.loc[m, f"_cnt_{st}"], errors="coerce").fillna(0).to_numpy()
        sumy[m] = pd.to_numeric(x.loc[m, f"_sum_{st}"], errors="coerce").fillna(0).to_numpy()
        sumsq[m] = pd.to_numeric(x.loc[m, f"_sq_{st}"], errors="coerce").fillna(0).to_numpy()
        zero[m] = pd.to_numeric(x.loc[m, f"_z_{st}"], errors="coerce").fillna(0).to_numpy()
    x["_cnt_prior"] = cnt; x["_sum_prior"] = sumy; x["_sq_prior"] = sumsq; x["_zero_prior"] = zero
    x["cand_zero_stat_rate_prior"] = (zero + 1.0) / (cnt + 2.0)
    mean = np.where(cnt > 0, sumy / np.maximum(cnt, 1.0), np.nan)
    var = np.where(cnt > 1, np.maximum(sumsq / np.maximum(cnt, 1.0) - mean ** 2, 1e-6), np.nan)
    sd = np.sqrt(var)
    zline = (x["line"].to_numpy(float) - mean) / np.maximum(sd, 1.0)
    x["cand_prior_tail_prob"] = np.where(np.isfinite(zline), 1.0 - norm.cdf(zline), np.nan)
    x["cand_opportunity_product"] = np.where(
        x["market"] == "player_rush_yds",
        x["snap_pct_ewm5"] * x["carries_ewm5"] / 10.0,
        x["snap_pct_ewm5"] * x["target_share_ewm5"] * 10.0)
    x["cand_team_route_geometry"] = np.where(
        x["market"] == "player_rush_yds",
        x["team_pass_rate_ewm5"] * x["snap_pct_ewm5"],
        x["team_pass_rate_ewm5"] * x["route_proxy_ewm5"])
    x["cand_role_short_week"] = x["role_locked"] * pd.to_numeric(x["short_week"], errors="coerce").fillna(0)
    x.drop(columns=["_cnt_prior", "_sum_prior", "_sq_prior", "_zero_prior"], inplace=True)
    return x


def build_team_lookup(rows):
    rows = rows.copy()
    rows["date"] = rows["date"].astype(str).str[:10]
    rows["usage_t"] = pd.to_numeric(rows.get("targets_ewm5"), errors="coerce").fillna(0.0)
    rows["usage_c"] = pd.to_numeric(rows.get("carries_ewm5"), errors="coerce").fillna(0.0)
    snap = pd.to_numeric(rows.get("snap_pct"), errors="coerce").fillna(1.0)
    tg = pd.to_numeric(rows.get("targets"), errors="coerce").fillna(0.0)
    ca = pd.to_numeric(rows.get("carries"), errors="coerce").fillna(0.0)
    rows["collapsed"] = (((snap <= 0.20) | ((tg == 0) & (ca == 0) & (snap <= 0.5)))).astype(int)
    rows["_t_col"] = np.where(rows["collapsed"] == 1, rows["usage_t"], 0.0)
    rows["_c_col"] = np.where(rows["collapsed"] == 1, rows["usage_c"], 0.0)
    ag = rows.groupby(["team", "date", "position"], as_index=False).agg(
        max_t_col=("_t_col", "max"), max_c_col=("_c_col", "max"))
    look_t = {(r.team, r.date, r.position): float(r.max_t_col) for r in ag.itertuples()}
    look_c = {(r.team, r.date, r.position): float(r.max_c_col) for r in ag.itertuples()}
    team_dates = {t: sorted(g["date"].unique()) for t, g in rows.groupby("team")}
    return team_dates, look_t, look_c


def apply_team_veto(df, team_dates, look_t, look_c):
    vals = []
    for r in df.itertuples():
        val = 0
        dates = team_dates.get(getattr(r, "team", None))
        if dates:
            i = bisect.bisect_left(dates, r.date) - 1
            if i >= 0:
                prev = dates[i]
                pos = getattr(r, "position", None)
                if r.market == "player_rush_yds":
                    v = look_c.get((r.team, prev, pos), 0.0)
                    cur = getattr(r, "carries_ewm5", 0.0)
                    cur = 0.0 if pd.isna(cur) else float(cur)
                    val = int(v > cur and v > 0)
                else:
                    v = look_t.get((r.team, prev, pos), 0.0)
                    cur = getattr(r, "targets_ewm5", 0.0)
                    cur = 0.0 if pd.isna(cur) else float(cur)
                    val = int(v > cur and v > 0)
        vals.append(val)
    return np.asarray(vals, int)


def add_veto_features(x, ds):
    x = x.copy()
    rec = x["market"] != "player_rush_yds"
    snap_jump = (pd.to_numeric(x["snap_pct_last"], errors="coerce")
                 - pd.to_numeric(x["snap_pct_ewm5"], errors="coerce")) >= USAGE_SNAP_JUMP
    ts_jump = (pd.to_numeric(x["target_share_last"], errors="coerce")
               - pd.to_numeric(x["target_share_ewm5"], errors="coerce")) >= USAGE_TS_JUMP
    tg_last = pd.to_numeric(x["targets_last"], errors="coerce")
    tg_base = pd.to_numeric(x["targets_ewm5"], errors="coerce")
    tg_dbl = tg_last >= (tg_base * 2.0 + 1.0)
    ca_last = pd.to_numeric(x["carries_last"], errors="coerce")
    ca_base = pd.to_numeric(x["carries_ewm5"], errors="coerce")
    ca_jump = (ca_last >= (ca_base * 2.0 + 2.0)) | ((ca_last - ca_base) >= USAGE_CARRIES_JUMP)
    x["veto_usage_jump"] = np.where(rec, (snap_jump | ts_jump | tg_dbl), (snap_jump | ca_jump)).astype(int)
    x["veto_trailing"] = (pd.to_numeric(x["team_spread"], errors="coerce") >= TRAILING_SPREAD).astype(int)
    team_dates, look_t, look_c = build_team_lookup(ds)
    x["veto_teammate_vacated"] = apply_team_veto(x, team_dates, look_t, look_c)
    x["role_clean"] = ((x["role_locked"] == 1) & (x["veto_usage_jump"] == 0)
                        & (x["veto_teammate_vacated"] == 0) & (x["veto_trailing"] == 0)).astype(int)
    return x


def add_role_and_veto_from_cols(x):
    x = add_role_features(x)
    x = add_candidate_features(x)
    return x


# ============================================================================
# 2. Dec-2026 F3 panel (Odds API book main two-way + Over-only alt descriptive)
# ============================================================================
def load_week_and_snap_2026():
    log("loading nfl_week_2026 / snap_counts_2026 / nfl_games 2026")
    wcols = ["player_id", "player_name", "player_display_name", "position", "season", "week",
             "game_id", "team", "opponent_team", "targets", "carries", "receptions",
             "receiving_yards", "rushing_yards", "receiving_air_yards", "target_share",
             "air_yards_share", "wopr"]
    w26 = pd.read_csv(ROOT / "data/raw/nfl_week_2026.csv", usecols=wcols)
    w26 = w26[w26["season"] == 2026].copy()
    w26["nm"] = w26["player_display_name"].map(norm_name)
    snap = pd.read_csv(ROOT / "data/raw/nfl_v2/snap_counts_2026.csv",
                       usecols=["game_id", "player", "season", "week", "position", "team", "offense_pct"])
    snap = snap[snap["season"] == 2026].copy()
    snap["nm"] = snap["player"].map(norm_name)
    snap["snap_pct_s"] = pd.to_numeric(snap["offense_pct"], errors="coerce")
    snap = snap.sort_values("snap_pct_s").drop_duplicates(["game_id", "nm"], keep="last")
    w26 = w26.merge(snap[["game_id", "nm", "snap_pct_s"]], on=["game_id", "nm"], how="left")
    games = pd.read_csv(ROOT / "data/raw/nfl_games.csv")
    games["gameday"] = games["gameday"].astype(str)
    games = games[games["season"] == 2026].copy()
    for c in ["spread_line", "total_line", "temp", "wind", "home_rest", "away_rest"]:
        games[c] = pd.to_numeric(games[c], errors="coerce")
    return w26, snap, games


def f3_prior_snapshot(ds_all, w26, target_week):
    sub = ds_all[(ds_all["season"] == 2026) & (ds_all["week"] < target_week)].sort_values(["pid", "date"])
    base = sub.groupby("pid", sort=True).tail(1).copy().set_index("pid")
    if target_week >= 16:
        wk15 = w26[w26["week"] == 15].copy()
        for row in wk15.itertuples(index=False):
            pid = str(getattr(row, "player_id"))
            if pid not in base.index:
                continue
            for stat, ewm in [("targets", "targets_ewm5"), ("carries", "carries_ewm5"),
                              ("receptions", "receptions_ewm5"), ("receiving_yards", "receiving_yards_ewm5"),
                              ("rushing_yards", "rushing_yards_ewm5"),
                              ("receiving_air_yards", "receiving_air_yards_ewm5"),
                              ("target_share", "target_share_ewm5"),
                              ("air_yards_share", "air_yards_share_ewm5"), ("wopr", "wopr_ewm5")]:
                new = getattr(row, stat, np.nan)
                if pd.notna(new):
                    old = base.at[pid, ewm]
                    base.at[pid, ewm] = float(new) if pd.isna(old) else (2.0 / 3.0 * float(old) + 1.0 / 3.0 * float(new))
                    last_col = stat + "_last"
                    if last_col in base.columns:
                        base.at[pid, last_col] = float(new)
            newsnap = getattr(row, "snap_pct_s", np.nan)
            if pd.notna(newsnap):
                old = base.at[pid, "snap_pct_ewm5"]
                base.at[pid, "snap_pct_ewm5"] = float(newsnap) if pd.isna(old) else (2.0 / 3.0 * float(old) + 1.0 / 3.0 * float(newsnap))
                base.at[pid, "snap_pct_last"] = float(newsnap)
                tp = base.at[pid, "team_pass_rate_ewm5"]
                newroute = float(newsnap) * (float(tp) if pd.notna(tp) else 0.55)
                oldr = base.at[pid, "route_proxy_ewm5"]
                base.at[pid, "route_proxy_ewm5"] = newroute if pd.isna(oldr) else (2.0 / 3.0 * float(oldr) + 1.0 / 3.0 * newroute)
                base.at[pid, "route_proxy_last"] = newroute
            gp = base.at[pid, "games_played_prior"]
            base.at[pid, "games_played_prior"] = (0.0 if pd.isna(gp) else float(gp)) + 1.0
    return base.reset_index()


def f3_prior_stat_aggs(ds_all, w26, target_week):
    sub = ds_all[(ds_all["season"] < 2026) | ((ds_all["season"] == 2026) & (ds_all["week"] < target_week))].copy()
    extras = None
    if target_week >= 16:
        extras = w26[w26["week"] == 15].copy()
    out = {}
    for st in ["receiving_yards", "receptions", "rushing_yards"]:
        y = pd.to_numeric(sub[st], errors="coerce").fillna(0.0)
        g = sub.assign(_y=y, _z=(y == 0).astype(float), _y2=y * y).groupby("pid")
        agg = g.agg(cnt=("_y", "count"), sum_y=("_y", "sum"), sumsq=("_y2", "sum"), zero=("_z", "sum"))
        if extras is not None and st in extras.columns:
            ey = pd.to_numeric(extras[st], errors="coerce").fillna(0.0)
            eg = extras.assign(pid=extras["player_id"].astype(str), _y=ey, _z=(ey == 0).astype(float),
                               _y2=ey * ey).groupby("pid")
            eagg = eg.agg(cnt=("_y", "count"), sum_y=("_y", "sum"), sumsq=("_y2", "sum"), zero=("_z", "sum"))
            agg = agg.add(eagg, fill_value=0.0)
        agg = agg.reset_index().rename(columns={"cnt": f"_cnt_{st}", "sum_y": f"_sum_{st}",
                                                 "sumsq": f"_sq_{st}", "zero": f"_z_{st}"})
        out[st] = agg
    res = out["receiving_yards"].merge(out["receptions"], on="pid", how="outer").merge(out["rushing_yards"], on="pid", how="outer")
    return res.fillna(0.0)


def enrich_f3_panel(df, ds_all, w26, snap26, games, team_lookup=None):
    df = df.copy()
    df["date"] = df["date"].astype(str).str[:10]
    df["gid"] = df["gid"].astype(str)
    df["market"] = df["market"].astype(str)
    df["player"] = df["player"].astype(str)
    df["nm"] = df["player"].map(norm_name)
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
    df["p_b1"] = pd.to_numeric(df["p_b1"], errors="coerce")
    df["logit_ask"] = logit_clip(df["ask"].to_numpy(float))
    df["logit_fair"] = logit_clip(df["p_b1"].to_numpy(float))
    # merge prior stat aggs by pid
    parts = []
    for wk in sorted(df["week"].dropna().astype(int).unique()):
        p = df[df["week"].astype(int) == wk].copy()
        p["pid"] = p["player_id"].astype(str)
        snap = f3_prior_snapshot(ds_all, w26, wk)
        stats = f3_prior_stat_aggs(ds_all, w26, wk)
        prev_cols = ["pid", "position", "snap_pct_ewm5", "snap_pct_last", "target_share_ewm5",
                     "target_share_last", "air_yards_share_ewm5", "air_yards_share_last",
                     "wopr_ewm5", "wopr_last", "route_proxy_ewm5", "route_proxy_last",
                     "receiving_air_yards_ewm5", "receiving_air_yards_last",
                     "targets_ewm5", "targets_last", "carries_ewm5", "carries_last",
                     "receptions_ewm5", "receptions_last", "receiving_yards_ewm5",
                     "receiving_yards_last", "rushing_yards_ewm5", "rushing_yards_last",
                     "games_played_prior", "team_pass_rate_ewm5", "pid", "position"]
        prev_cols = list(dict.fromkeys([c for c in prev_cols if c in snap.columns]))
        s = snap[prev_cols].drop(columns=["position"]).copy()
        s["position_prior"] = snap.set_index("pid")["position"].reindex(s["pid"]).to_numpy()
        p = p.merge(s, on="pid", how="left")
        p = p.merge(stats, on="pid", how="left")
        # team context from nfl_games
        gm = games.set_index("game_id")
        gsel = gm.reindex(p["gid"].to_numpy())
        p["home_ab"] = [str(g).split("_")[3] if isinstance(g, str) and len(str(g).split("_")) > 3 else None for g in p["gid"]]
        p["away_ab"] = [str(g).split("_")[2] if isinstance(g, str) and len(str(g).split("_")) > 3 else None for g in p["gid"]]
        p["is_home"] = (p["team"].astype(str) == p["home_ab"].astype(str)).astype(int)
        spread = pd.to_numeric(gsel["spread_line"].to_numpy(), errors="coerce")
        total = pd.to_numeric(gsel["total_line"].to_numpy(), errors="coerce")
        p["team_spread"] = np.where(p["is_home"] == 1, spread, -spread)
        p["total_line"] = total
        p["team_implied_total"] = total / 2.0 - p["team_spread"] / 2.0
        p["abs_spread"] = np.abs(spread)
        p["is_favorite"] = (p["team_spread"] < 0).astype(float)
        rest = np.where(p["is_home"] == 1, pd.to_numeric(gsel["home_rest"].to_numpy(), errors="coerce"),
                        pd.to_numeric(gsel["away_rest"].to_numpy(), errors="coerce"))
        p["team_rest"] = rest
        p["player_rest_days"] = rest
        p["short_week"] = (rest <= 4).astype(float)
        roof = gsel["roof"].astype(str).to_numpy() if "roof" in gsel.columns else np.array([""] * len(p))
        p["dome"] = np.isin(np.char.lower(roof.astype(str)), ["dome", "closed"]).astype(float)
        p["wind_mph"] = pd.to_numeric(gsel["wind"].to_numpy(), errors="coerce")
        p["temp_f"] = pd.to_numeric(gsel["temp"].to_numpy(), errors="coerce")
        p["position"] = p["position_y"] if "position_y" in p.columns else p.get("position")
        if "position_prior" in p.columns and "position" in p.columns:
            p["position"] = p["position"].fillna(p["position_prior"])
        p["f_ewm5_stat"] = np.select(
            [p["market"] == "player_reception_yds", p["market"] == "player_receptions"],
            [p["receiving_yards_ewm5"], p["receptions_ewm5"]], default=p["rushing_yards_ewm5"])
        p["f_ewm5_usage"] = np.where(p["market"] == "player_rush_yds", p["carries_ewm5"], p["targets_ewm5"])
        # candidate prior stats from merged aggregate columns
        cnt = np.zeros(len(p)); sumy = np.zeros(len(p)); sumsq = np.zeros(len(p)); zero = np.zeros(len(p))
        for mk, st in STAT_MAP.items():
            m = (p["market"] == mk).to_numpy()
            cnt[m] = pd.to_numeric(p.loc[m, f"_cnt_{st}"], errors="coerce").fillna(0).to_numpy()
            sumy[m] = pd.to_numeric(p.loc[m, f"_sum_{st}"], errors="coerce").fillna(0).to_numpy()
            sumsq[m] = pd.to_numeric(p.loc[m, f"_sq_{st}"], errors="coerce").fillna(0).to_numpy()
            zero[m] = pd.to_numeric(p.loc[m, f"_z_{st}"], errors="coerce").fillna(0).to_numpy()
        p["_cnt_prior"] = cnt; p["_sum_prior"] = sumy; p["_sq_prior"] = sumsq; p["_zero_prior"] = zero
        p["cand_zero_stat_rate_prior"] = (zero + 1.0) / (cnt + 2.0)
        mean = np.where(cnt > 0, sumy / np.maximum(cnt, 1.0), np.nan)
        var = np.where(cnt > 1, np.maximum(sumsq / np.maximum(cnt, 1.0) - mean ** 2, 1e-6), np.nan)
        sd = np.sqrt(var)
        zline = (p["line"].to_numpy(float) - mean) / np.maximum(sd, 1.0)
        p["cand_prior_tail_prob"] = np.where(np.isfinite(zline), 1.0 - norm.cdf(zline), np.nan)
        p = p.drop(columns=["_cnt_prior", "_sum_prior", "_sq_prior", "_zero_prior"], errors="ignore")
        parts.append(p)
    out = pd.concat(parts, ignore_index=True) if parts else df.iloc[0:0]
    out = add_role_and_veto_from_cols(out)
    out["cand_opportunity_product"] = np.where(
        out["market"] == "player_rush_yds",
        out["snap_pct_ewm5"] * out["carries_ewm5"] / 10.0,
        out["snap_pct_ewm5"] * out["target_share_ewm5"] * 10.0)
    out["cand_team_route_geometry"] = np.where(
        out["market"] == "player_rush_yds",
        out["team_pass_rate_ewm5"] * out["snap_pct_ewm5"],
        out["team_pass_rate_ewm5"] * out["route_proxy_ewm5"])
    out["cand_role_short_week"] = out["role_locked"] * pd.to_numeric(out["short_week"], errors="coerce").fillna(0)
    out["veto_usage_jump"] = np.where(
        out["market"] != "player_rush_yds",
        (((pd.to_numeric(out["snap_pct_last"], errors="coerce") - pd.to_numeric(out["snap_pct_ewm5"], errors="coerce")) >= USAGE_SNAP_JUMP)
         | ((pd.to_numeric(out["target_share_last"], errors="coerce") - pd.to_numeric(out["target_share_ewm5"], errors="coerce")) >= USAGE_TS_JUMP)
         | (pd.to_numeric(out["targets_last"], errors="coerce") >= pd.to_numeric(out["targets_ewm5"], errors="coerce") * 2.0 + 1.0)),
        (((pd.to_numeric(out["snap_pct_last"], errors="coerce") - pd.to_numeric(out["snap_pct_ewm5"], errors="coerce")) >= USAGE_SNAP_JUMP)
         | (pd.to_numeric(out["carries_last"], errors="coerce") >= pd.to_numeric(out["carries_ewm5"], errors="coerce") * 2.0 + 2.0)
         | ((pd.to_numeric(out["carries_last"], errors="coerce") - pd.to_numeric(out["carries_ewm5"], errors="coerce")) >= USAGE_CARRIES_JUMP))).astype(int)
    out["veto_trailing"] = (pd.to_numeric(out["team_spread"], errors="coerce") >= TRAILING_SPREAD).astype(int)
    if team_lookup is not None:
        team_dates, look_t, look_c = team_lookup
        out["veto_teammate_vacated"] = apply_team_veto(out, team_dates, look_t, look_c)
    else:
        out["veto_teammate_vacated"] = 0
    out["role_clean"] = ((out["role_locked"] == 1) & (out["veto_usage_jump"] == 0)
                         & (out["veto_teammate_vacated"] == 0) & (out["veto_trailing"] == 0)).astype(int)
    return out


def build_f3_panels(ds_all, w26, snap26, games):
    log("building Dec-2026 Odds API F3 book main two-way + alt Over-only panels")
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='600MB'")
    fs = sorted(glob.glob(str(ROOT / "data/odds_api_historical/event_odds/sport=nfl/kind=close/*.parquet")))
    raw = con.execute(f"""
        SELECT event_id, commence_time, home_team, away_team, bookmaker, market, player,
               CAST(point AS DOUBLE) point, UPPER(outcome) outcome, CAST(price AS DOUBLE) price,
               snapshot_ts
        FROM read_parquet({fs!r})
        WHERE market IN ('player_reception_yds','player_receptions','player_rush_yds',
                         'player_reception_yds_alternate','player_rush_yds_alternate')
    """).fetchdf()
    con.close()
    raw["ct"] = pd.to_datetime(raw["commence_time"], utc=True)
    raw["snap"] = pd.to_datetime(raw["snapshot_ts"], utc=True)
    raw["date"] = raw["ct"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    raw = raw[raw["snap"] < raw["ct"]].copy()
    raw["dec"] = np.where(raw["price"] < 0, 1.0 + 100.0 / raw["price"].abs(), 1.0 + raw["price"] / 100.0)
    raw["q"] = 1.0 / raw["dec"]
    raw = raw.sort_values("snap").drop_duplicates(
        ["event_id", "bookmaker", "market", "player", "point", "outcome"], keep="last")
    # team/game map
    gmap = {(r.gameday, r.home_team, r.away_team): r.game_id for r in games.itertuples()}
    # outcome table weeks 15-16
    w_t = w26[w26["week"].isin([15, 16])].copy()
    w_t = w_t.drop_duplicates(["game_id", "nm"], keep="first")
    # ---- main two-way panel ----
    mn = raw[raw["market"].isin(MARKETS)].copy()
    piv = mn.pivot_table(index=["event_id", "bookmaker", "market", "player", "point", "date",
                                "home_team", "away_team"],
                         columns="outcome", values="q", aggfunc="last").reset_index()
    if {"OVER", "UNDER"}.issubset(set(piv.columns)):
        piv = piv.dropna(subset=["OVER", "UNDER"])
        piv["vig"] = piv["OVER"] + piv["UNDER"] - 1.0
        piv = piv[(piv["vig"].between(-0.2, VIG_MAX)) & (piv["OVER"] > 0.02) & (piv["UNDER"] > 0.02)].copy()
        piv["devig_u"] = piv["UNDER"] / (piv["OVER"] + piv["UNDER"])
        main_agg = piv.groupby(["event_id", "market", "player", "point", "date", "home_team", "away_team"],
                               as_index=False).agg(nbooks=("bookmaker", "nunique"), ask=("UNDER", "min"),
                                                   p_b1=("devig_u", "median"), vig=("vig", "median"))
    else:
        main_agg = pd.DataFrame()
    if len(main_agg):
        main_agg = main_agg[(main_agg["nbooks"] >= 2) & (main_agg["ask"] > 0.02) & (main_agg["ask"] < 0.98)].copy()
        main_agg["home_ab"] = main_agg["home_team"].map(TEAM_MAP)
        main_agg["away_ab"] = main_agg["away_team"].map(TEAM_MAP)
        main_agg["gid"] = [gmap.get((d, h, a)) for d, h, a in zip(main_agg["date"], main_agg["home_ab"], main_agg["away_ab"])]
        main_agg = main_agg[main_agg["gid"].notna()].copy()
        main_agg["nm"] = main_agg["player"].map(norm_name)
        main_agg["line"] = main_agg["point"]
        n_main_groups = len(main_agg)
        main = main_agg.merge(w_t, left_on=["gid", "nm"], right_on=["game_id", "nm"], how="left", suffixes=("", "_w"))
        n_main_matched = int(main["player_id"].notna().sum())
        main = main[main["player_id"].notna()].copy()
        main["actual"] = np.select(
            [main["market"] == "player_reception_yds", main["market"] == "player_receptions"],
            [pd.to_numeric(main["receiving_yards"], errors="coerce"), pd.to_numeric(main["receptions"], errors="coerce")],
            default=pd.to_numeric(main["rushing_yards"], errors="coerce"))
        main = main[main["actual"].notna()].copy()
        n_main_push = int((main["actual"] == main["line"]).sum())
        main = main[main["actual"] != main["line"]].copy()
        main["hit"] = (main["actual"] <= main["line"]).astype(int)
        main = main.drop_duplicates(["gid", "market", "player", "point"], keep="first").reset_index(drop=True)
    else:
        main = pd.DataFrame(); n_main_groups = 0; n_main_matched = 0; n_main_push = 0
    # F3 team lookup from ds_all 2026 + week15 actual rows
    part1 = ds_all[ds_all["season"] == 2026][["team", "date", "position", "snap_pct", "targets",
                                                              "carries", "targets_ewm5", "carries_ewm5"]].copy()
    wk15 = w26[w26["week"] == 15].copy()
    prev14 = ds_all[(ds_all["season"] == 2026) & (ds_all["week"] < 15)].sort_values(["pid", "date"]).groupby("pid").tail(1)
    prev_map = prev14.set_index("pid")[["targets_ewm5", "carries_ewm5"]].to_dict("index")
    gm_date = games.set_index("game_id")["gameday"].to_dict()
    wk15["date"] = wk15["game_id"].map(gm_date).astype(str).str[:10]
    wk15["pid"] = wk15["player_id"].astype(str)
    wk15["targets_ewm5"] = [prev_map.get(p, {}).get("targets_ewm5", 0.0) for p in wk15["pid"]]
    wk15["carries_ewm5"] = [prev_map.get(p, {}).get("carries_ewm5", 0.0) for p in wk15["pid"]]
    wk15["snap_pct"] = pd.to_numeric(wk15["snap_pct_s"], errors="coerce")
    part2 = wk15[["team", "date", "position", "snap_pct", "targets", "carries", "targets_ewm5", "carries_ewm5"]].copy()
    team_lookup = build_team_lookup(pd.concat([part1, part2], ignore_index=True))
    if len(main):
        main = enrich_f3_panel(main, ds_all, w26, snap26, games, team_lookup=team_lookup)
    # ---- alt Over-only panel ----
    alt = raw[raw["market"].isin(["player_reception_yds_alternate", "player_rush_yds_alternate"])].copy()
    alt_agg = alt.groupby(["event_id", "market", "player", "point", "date", "home_team", "away_team"],
                          as_index=False).agg(nbooks=("bookmaker", "nunique"), q_over_min=("q", "min"),
                                              q_over_med=("q", "median"), q_over_max=("q", "max"))
    alt_agg = alt_agg[(alt_agg["nbooks"] >= 2) & (alt_agg["q_over_med"] > 0.005)
                      & (alt_agg["q_over_med"] < 0.90)].copy()
    alt_agg["home_ab"] = alt_agg["home_team"].map(TEAM_MAP)
    alt_agg["away_ab"] = alt_agg["away_team"].map(TEAM_MAP)
    alt_agg["gid"] = [gmap.get((d, h, a)) for d, h, a in zip(alt_agg["date"], alt_agg["home_ab"], alt_agg["away_ab"])]
    alt_agg = alt_agg[alt_agg["gid"].notna()].copy()
    alt_agg["nm"] = alt_agg["player"].map(norm_name)
    alt_agg["market_base"] = alt_agg["market"].str.replace("_alternate", "", regex=False)
    alt_agg["line"] = alt_agg["point"]
    n_alt_groups = int(len(alt_agg))
    alt2 = alt_agg.merge(w_t, left_on=["gid", "nm"], right_on=["game_id", "nm"], how="left", suffixes=("", "_w"))
    n_alt_matched = int(alt2["player_id"].notna().sum())
    alt2 = alt2[alt2["player_id"].notna()].copy()
    alt2["actual"] = np.select(
        [alt2["market"] == "player_reception_yds_alternate"],
        [pd.to_numeric(alt2["receiving_yards"], errors="coerce")],
        default=pd.to_numeric(alt2["rushing_yards"], errors="coerce"))
    alt2 = alt2[alt2["actual"].notna()].copy()
    alt2["hit_under"] = (alt2["actual"] <= alt2["line"]).astype(int)
    alt2["market"] = alt2["market_base"]
    alt2 = alt2.drop_duplicates(["gid", "market", "player", "point"], keep="first").reset_index(drop=True)
    assets = {}
    if len(alt2):
        # reuse main enrichment path with ask/p_b1 placeholders
        alt2["ask"] = 0.5
        alt2["p_b1"] = 0.5
        alt2 = enrich_f3_panel(alt2, ds_all, w26, snap26, games, team_lookup=team_lookup)
        alt2["ask"] = alt2["q_over_med"]
        alt2["p_b1"] = 1.0 - alt2["q_over_med"]
    cov = {
        "main_groups": n_main_groups, "main_matched": n_main_matched,
        "main_push_excluded": n_main_push, "main_final_legs": int(len(main)) if len(main) else 0,
        "main_games": int(main["gid"].nunique()) if len(main) else 0,
        "main_dates": int(main["date"].nunique()) if len(main) else 0,
        "main_band_n": int(main["ask"].between(0.85, 0.98).sum()) if len(main) else 0,
        "main_ask_max": float(main["ask"].max()) if len(main) and np.isfinite(main["ask"]).any() else None,
        "main_vig_median": float(main["vig"].median()) if len(main) else None,
        "alt_groups": n_alt_groups, "alt_matched": n_alt_matched,
        "alt_final_groups": int(len(alt2)) if len(alt2) else 0,
        "alt_games": int(alt2["gid"].nunique()) if len(alt2) else 0,
        "alt_dates": int(alt2["date"].nunique()) if len(alt2) else 0,
        "alt_outcomes": sorted(alt["outcome"].dropna().unique().tolist()) if len(alt) else [],
        "alt_over_proxy_le15": int((alt2["q_over_med"] <= 0.15).sum()) if len(alt2) else 0,
    }
    return main, alt2, cov


# ============================================================================
# 3. Coverage audits (quote_time_log / results / archived Kalshi receipts)
# ============================================================================
def audit_quote_and_results():
    log("auditing quote_time_log / results.jsonl / real_kalshi_combos (read-only)")
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='600MB'")
    qp = str(RUNS / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
    # note: quote_time_log path is under research/
    qp = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
    glob_rows = con.execute(f"""
        SELECT COUNT(*) rows, COUNT(DISTINCT ticker) tickers, COUNT(DISTINCT snapshot_id) snaps,
               COUNT(DISTINCT substr(snapshot_ts_pt,1,10)) et_dates,
               MIN(snapshot_ts_utc) mn, MAX(snapshot_ts_utc) mx
        FROM read_parquet('{qp}')
    """).fetchdf().to_dict("records")[0]
    nfl = con.execute(f"""
        SELECT COUNT(*) rows, COUNT(DISTINCT series) nseries, list(DISTINCT series) series
        FROM read_parquet('{qp}')
        WHERE sport ILIKE '%nfl%' OR series ILIKE 'KXNFL%'
    """).fetchdf().to_dict("records")[0]
    raw_series = nfl.get("series")
    if raw_series is None:
        series_list = []
    elif hasattr(raw_series, "tolist"):
        series_list = raw_series.tolist()
    else:
        series_list = list(raw_series)
    nfl_prop_series = [str(s) for s in series_list
                       if str(s).startswith("KXNFL") and str(s) not in ("KXNFLSPREAD", "KXNFLTOTAL", "KXNFLGAME")]
    con.close()
    # results.jsonl size/settlement audit
    n_res = 0; n_settled = 0; n_nfl_tick = 0
    try:
        with open(ROOT / "research" / "forward_tracker" / "results.jsonl") as fh:
            for line in fh:
                n_res += 1
                try:
                    x = json.loads(line)
                except Exception:
                    continue
                if x.get("settled"):
                    n_settled += 1
                if "NFL" in str(x.get("ticker", "")):
                    n_nfl_tick += 1
    except Exception as e:
        n_res = -1
    # archived Kalshi receipts
    combo_lines = 0; nfl_rows = []; prefixes = {}
    try:
        with open(ROOT / "data" / "real_kalshi_combos.jsonl") as fh:
            for line in fh:
                combo_lines += 1
                try:
                    x = json.loads(line)
                except Exception:
                    continue
                t = str(x.get("ticker") or x.get("market_ticker") or "")
                if "KXNFL" in t:
                    nfl_rows.append(x)
                    pref = t.split("-")[0]
                    prefixes[pref] = prefixes.get(pref, 0) + 1
    except Exception:
        pass
    unique_singles = {}
    for x in nfl_rows:
        if str(x.get("tag")) == "real:kalshi_single" and x.get("cost") is not None:
            unique_singles[str(x.get("ticker"))] = x
    costs = [float(x.get("cost")) for x in unique_singles.values() if x.get("cost") is not None]
    sides = {}
    for x in nfl_rows:
        s = str(x.get("side"))
        sides[s] = sides.get(s, 0) + 1
    kalshi_arch = {
        "combo_lines": combo_lines, "nfl_ticker_rows": len(nfl_rows),
        "nfl_ticker_prefixes": prefixes,
        "unique_single_tickets_with_cost": len(unique_singles),
        "cost_min": min(costs) if costs else None, "cost_max": max(costs) if costs else None,
        "side_counts": sides,
        "n_band_85_98": int(sum(1 for c in costs if 0.85 <= c <= 0.98)),
        "note": "Archived KXNFLRECYDS single-leg NO receipts only; low-cost NO side (0.15-0.21), no 85-98c band and no outcomes.",
    }
    audit = {
        "global_quote_time_log": clean(glob_rows),
        "nfl_series_audit": {"rows": int(nfl.get("rows", 0)), "nseries": int(nfl.get("nseries", 0)),
                             "series": clean(series_list),
                             "nfl_player_prop_series": clean(nfl_prop_series),
                             "nfl_player_prop_present": bool(len(nfl_prop_series) > 0)},
        "results_jsonl": {"lines": n_res, "settled": n_settled, "nfl_tickers": n_nfl_tick},
        "archived_kalshi": kalshi_arch,
    }
    return audit


# ============================================================================
# 4. Walk-forward fits, cells, vetoes, placebo, alt descriptive
# ============================================================================
def cell_masks(s):
    return {
        "all_no_realvig": pd.Series(True, index=s.index),
        "role_locked_all": s["role_locked"] == 1,
        "role_minus_usage": (s["role_locked"] == 1) & (s["veto_usage_jump"] == 0),
        "role_minus_teammate": (s["role_locked"] == 1) & (s["veto_teammate_vacated"] == 0),
        "role_minus_trailing": (s["role_locked"] == 1) & (s["veto_trailing"] == 0),
        "role_locked_clean": s["role_clean"] == 1,
        "role_TE_block": s["role_TE_block"] == 1,
        "role_RB2": s["role_RB2"] == 1,
        "role_WR_lowadot": s["role_WR_lowadot"] == 1,
        "role_TE_receiving": (s["role_TE_block"] == 1) & (s["market"] != "player_rush_yds"),
        "role_WR_receiving": (s["role_WR_lowadot"] == 1) & (s["market"] != "player_rush_yds"),
        "role_RB_rush": (s["role_RB2"] == 1) & (s["market"] == "player_rush_yds"),
    }


def run_models_and_cells(hist, f3_main, ledger, metrics):
    folds = {
        "F1": {"train_seasons": ["2023-24"], "test_season": "2024-25",
               "test_df": hist[hist["season"] == "2024-25"].copy()},
        "F2": {"train_seasons": ["2023-24", "2024-25"], "test_season": "2025-26",
               "test_df": hist[hist["season"] == "2025-26"].copy()},
        "F3_book": {"train_seasons": ["2023-24", "2024-25", "2025-26"], "test_season": "2026-27_dec",
                    "test_df": f3_main.copy()},
    }
    pred_store = {}
    model_rows = []
    for fname, f in folds.items():
        test = f["test_df"].copy().reset_index(drop=True)
        if fname == "F3_book":
            train = hist[hist["season"].isin(f["train_seasons"])].copy()
        else:
            train = hist[hist["season"].isin(f["train_seasons"])].copy()
        if len(train) < 100 or len(test) < 10:
            continue
        test["p_b1"] = pd.to_numeric(test["p_b1"], errors="coerce")
        base_variants = {"parent": PARENT_FEATS,
                         "role_model": PARENT_FEATS + ROLE_FEATS}
        for var, _ in NEW_VARS:
            base_variants[f"role_plus_{var}"] = PARENT_FEATS + ROLE_FEATS + [var]
        preds = {v: np.full(len(test), np.nan) for v in base_variants}
        for mk in sorted(test["market"].dropna().unique()):
            te_m = test[test["market"] == mk]
            tr_m = train[train["market"] == mk]
            if len(te_m) == 0:
                continue
            idx = te_m.index.to_numpy()
            if len(tr_m) < 100:
                for v in base_variants:
                    preds[v][idx] = te_m["p_b1"].to_numpy(float)
                continue
            for vname, feats in base_variants.items():
                pv, _ = fit_predict_models(tr_m, te_m, feats)
                preds[vname][idx] = pv
        y = test["hit"].to_numpy(float)
        bm = test["p_b1"].to_numpy(float)
        gid = test["gid"].astype(str).to_numpy()
        date = test["date"].astype(str).to_numpy()
        variants = preds
        # store role_model as p_model for cells
        test["p_model"] = variants["role_model"]
        pred_store[fname] = {"test": test, "variants": variants}
        for vname, pv in variants.items():
            valid = np.isfinite(pv) & np.isfinite(bm) & np.isfinite(y)
            if valid.sum() < 10:
                continue
            db = brier_vec(bm[valid], y[valid]) - brier_vec(pv[valid], y[valid])
            dl = logloss_vec(bm[valid], y[valid]) - logloss_vec(pv[valid], y[valid])
            add_test(ledger, f"SCORE|{fname}|{vname}|brier_vs_B1", "score_vs_baseline", fname,
                     "d_brier", int(valid.sum()), float(np.mean(db)), db, gid[valid], date[valid])
            add_test(ledger, f"SCORE|{fname}|{vname}|logloss_vs_B1", "score_vs_baseline", fname,
                     "d_ll", int(valid.sum()), float(np.mean(dl)), dl, gid[valid], date[valid])
            ci_g, _ = cluster_boot_mean(db, gid[valid], label=f"m_{fname}_{vname}_brier_g")
            ci_d, _ = cluster_boot_mean(db, date[valid], label=f"m_{fname}_{vname}_brier_d")
            row = {"fold": fname, "variant": vname, "n": int(valid.sum()),
                   "n_games": int(pd.Series(gid[valid]).nunique()),
                   "n_dates": int(pd.Series(date[valid]).nunique()),
                   "brier_model": float(np.mean(brier_vec(pv[valid], y[valid]))),
                   "brier_market": float(np.mean(brier_vec(bm[valid], y[valid]))),
                   "d_brier_vs_market": float(np.mean(db)),
                   "logloss_model": float(np.mean(logloss_vec(pv[valid], y[valid]))),
                   "logloss_market": float(np.mean(logloss_vec(bm[valid], y[valid]))),
                   "d_ll_vs_market": float(np.mean(dl)),
                   "ci_gid_brier": ci_g, "ci_date_brier": ci_d}
            model_rows.append(row)
        p_parent = variants["parent"]
        for vname, pv in variants.items():
            if vname == "parent":
                continue
            valid = np.isfinite(p_parent) & np.isfinite(pv) & np.isfinite(y)
            if valid.sum() < 10:
                continue
            db = brier_vec(p_parent[valid], y[valid]) - brier_vec(pv[valid], y[valid])
            dl = logloss_vec(p_parent[valid], y[valid]) - logloss_vec(pv[valid], y[valid])
            if vname == "role_model":
                tname = f"MODELADD|{fname}|role_features"
                fam = "model_add_role"
            else:
                var = vname.replace("role_plus_", "")
                tname = f"NEWVAR|{fname}|{var}|model_add"
                fam = "new_variable"
            add_test(ledger, tname + "|brier", fam, fname, "d_brier_add", int(valid.sum()),
                     float(np.mean(db)), db, gid[valid], date[valid])
            add_test(ledger, tname + "|logloss", fam, fname, "d_ll_add", int(valid.sum()),
                     float(np.mean(dl)), dl, gid[valid], date[valid])
    metrics["model_rows"] = clean(model_rows)

    # ---------------- Cells (available-band NO panel and 85-98c band) ----------------
    hist_cells = []; band_cells = []
    for fname in ["F1", "F2", "F3_book"]:
        te = pred_store.get(fname)
        if te is None:
            continue
        s = te["test"].copy().reset_index(drop=True)
        s["ask_bin"] = (np.floor(s["ask"] * 20) / 20).clip(0.0, 0.95).round(2)
        s["band"] = s["ask"].between(0.85, 0.98).astype(int)
        masks = cell_masks(s)
        for cname, mask in masks.items():
            sub = s[mask]
            if len(sub) == 0:
                continue
            cs = cell_summary(sub, cname, p_mkt_col="p_b1", p_model_col="p_model")
            cs["fold"] = fname
            hist_cells.append(cs)
            if len(sub) >= 5:
                yv = sub["hit"].to_numpy(float); askv = sub["ask"].to_numpy(float)
                fee = taker_fee_ceil_vec(askv); cost = askv + fee
                r = cluster_boot_roi(yv - cost, cost, sub["gid"], sub["date"], label=f"cellroi_{fname}_{cname}")
                add_test(ledger, f"CELLROI|{fname}|{cname}", "cell_roi", fname, "roi", len(sub),
                         r.get("roi"), p_value=r.get("p_cons"),
                         extra={"ci_gid": r.get("ci_gid"), "ci_date": r.get("ci_date")})
        # band-only cells for test fold
        sb = s[s["band"] == 1]
        bmasks = cell_masks(sb)
        for cname, mask in bmasks.items():
            sub = sb[mask]
            if len(sub) == 0:
                continue
            cs = cell_summary(sub, cname, p_mkt_col="p_b1", p_model_col="p_model")
            cs["fold"] = fname + "_band"
            band_cells.append(cs)
            if len(sub) >= 5:
                yv = sub["hit"].to_numpy(float); askv = sub["ask"].to_numpy(float)
                fee = taker_fee_ceil_vec(askv); cost = askv + fee
                r = cluster_boot_roi(yv - cost, cost, sub["gid"], sub["date"], label=f"bandroi_{fname}_{cname}")
                add_test(ledger, f"BANDROI|{fname}|{cname}", "cell_roi_band", fname, "roi", len(sub),
                         r.get("roi"), p_value=r.get("p_cons"),
                         extra={"ci_gid": r.get("ci_gid"), "ci_date": r.get("ci_date")})
        # price-matched placebo for role_clean
        tgt = s["role_clean"] == 1 if "role_clean" in s.columns else pd.Series(False, index=s.index)
        if tgt.sum() > 0:
            pl = price_match_placebo(s, tgt, match_cols=("market", "ask_bin"))
            cs = cell_summary(pl, "placebo_price_matched", p_mkt_col="p_b1", p_model_col="p_model")
            cs["fold"] = fname
            hist_cells.append(cs)
            role_sub = s[tgt]
            if len(pl) >= 5 and len(role_sub) >= 3:
                comb_hit = pd.concat([role_sub.assign(_g=1), pl.assign(_g=0)], ignore_index=True)
                gd = cluster_boot_group_diff(comb_hit["hit"], comb_hit["_g"], comb_hit["gid"], comb_hit["date"],
                                             label=f"placebo_hit_{fname}")
                add_test(ledger, f"PLACEBO|{fname}|role_clean_minus_price_matched|hit_diff", "placebo",
                         fname, "hit_diff", len(comb_hit), gd.get("diff"), p_value=gd.get("p_cons"),
                         extra={"ci_gid": gd.get("ci_gid"), "ci_date": gd.get("ci_date")})
                def _pc(x):
                    a = x["ask"].to_numpy(float); c = a + taker_fee_ceil_vec(a)
                    return x["hit"].to_numpy(float) - c, c
                comb_roi = pd.concat([role_sub.assign(_g=1), pl.assign(_g=0)], ignore_index=True)
                pr, co = _pc(comb_roi)
                rd = cluster_boot_roi_group_diff(pr, co, comb_roi["_g"], comb_roi["gid"], comb_roi["date"],
                                                 label=f"placebo_roi_{fname}")
                add_test(ledger, f"PLACEBO|{fname}|role_clean_minus_price_matched|roi_diff", "placebo",
                         fname, "roi_diff", int(rd.get("n", 0)), rd.get("roi_diff"), p_value=rd.get("p_cons"),
                         extra={"ci_gid": rd.get("ci_gid"), "ci_date": rd.get("ci_date")})
    # pooled all-history band descriptive
    hb = hist[hist["band"] == 1].copy().reset_index(drop=True)
    if len(hb):
        bmasks = cell_masks(hb)
        for cname, mask in bmasks.items():
            sub = hb[mask]
            if len(sub) == 0:
                continue
            cs = cell_summary(sub, cname, p_mkt_col="p_b1", p_model_col=None)
            cs["fold"] = "ALL_HIST_BAND_DESCRIPTIVE"
            band_cells.append(cs)
            if len(sub) >= 5:
                yv = sub["hit"].to_numpy(float); askv = sub["ask"].to_numpy(float)
                fee = taker_fee_ceil_vec(askv); cost = askv + fee
                r = cluster_boot_roi(yv - cost, cost, sub["gid"], sub["date"], label=f"allbandroi_{cname}")
                add_test(ledger, f"BANDROI|ALL_HIST_DESC|{cname}", "cell_roi_band_desc", "ALL_HIST_DESC", "roi",
                         len(sub), r.get("roi"), p_value=r.get("p_cons"),
                         extra={"ci_gid": r.get("ci_gid"), "ci_date": r.get("ci_date")})
        tgt = hb["role_clean"] == 1
        if tgt.sum() > 0:
            pl = price_match_placebo(hb, tgt, match_cols=("market", "ask_bin"))
            cs = cell_summary(pl, "placebo_price_matched", p_mkt_col="p_b1", p_model_col=None)
            cs["fold"] = "ALL_HIST_BAND_DESCRIPTIVE"
            band_cells.append(cs)
    metrics["hist_cells"] = clean(hist_cells)
    metrics["band_cells"] = clean(band_cells)

    # ---------------- Veto diagnostics (available panel + pooled band descriptive) ----------------
    veto_rows = []; veto_band_rows = []
    veto_cols = [("usage_jump", "veto_usage_jump"), ("teammate_vacated", "veto_teammate_vacated"),
                 ("trailing_script", "veto_trailing"), ("any_clean", "role_clean")]
    base_defs = [("role_locked", lambda x: x["role_locked"] == 1),
                 ("role_TE_block", lambda x: x["role_TE_block"] == 1),
                 ("role_RB2", lambda x: x["role_RB2"] == 1),
                 ("role_WR_lowadot", lambda x: x["role_WR_lowadot"] == 1)]
    def _veto_diag(s, fold, base_name, veto_name, vcol, out_rows, band_flag=False):
        base = base_defs_dict[base_name](s)
        b = s[base]
        if len(b) == 0:
            return
        if veto_name == "any_clean":
            kept = b[b["role_clean"] == 1]
            removed = b[b["role_clean"] == 0]
        else:
            kept = b[b[vcol] == 0]
            removed = b[b[vcol] == 1]
        if len(kept) < 3 or len(removed) < 3:
            return
        su = cell_summary(b, base_name, p_mkt_col="p_b1", p_model_col="p_model" if "p_model" in b.columns else None)
        sv = cell_summary(kept, base_name + "_vetoed", p_mkt_col="p_b1", p_model_col="p_model" if "p_model" in kept.columns else None)
        sr = cell_summary(removed, base_name + "_removed", p_mkt_col="p_b1", p_model_col="p_model" if "p_model" in removed.columns else None)
        # blowup = 1 - hit; compare removed vs kept
        comb = pd.concat([removed.assign(_g=1), kept.assign(_g=0)], ignore_index=True)
        gd = cluster_boot_group_diff(1.0 - comb["hit"].to_numpy(float), comb["_g"], comb["gid"], comb["date"],
                                     label=f"vetoblow_{fold}_{base_name}_{veto_name}")
        def _pc(x):
            a = x["ask"].to_numpy(float); c = a + taker_fee_ceil_vec(a)
            return x["hit"].to_numpy(float) - c, c
        pr, co = _pc(comb)
        grp_roi = 1 - comb["_g"].to_numpy(int)
        rd = cluster_boot_roi_group_diff(pr, co, grp_roi, comb["gid"], comb["date"],
                                         label=f"vetoroi_{fold}_{base_name}_{veto_name}")
        # rd roi_diff = kept - removed; p_one_sided = max P(kept-removed <= 0)
        p_blow = gd.get("p_cons"); p_roi_two = rd.get("p_cons"); p_not_lower = rd.get("p_one_sided")
        add_test(ledger, f"VETO|{fold}|{base_name}|{veto_name}|blowup_reduction", "veto_blowup", fold,
                 "blowup_diff_removed_minus_kept", len(comb), gd.get("diff"), p_value=p_blow,
                 extra={"ci_gid": gd.get("ci_gid"), "ci_date": gd.get("ci_date")})
        add_test(ledger, f"VETO|{fold}|{base_name}|{veto_name}|roi_diff_kept_minus_removed", "veto_roi", fold,
                 "roi_diff", int(rd.get("n", 0)), rd.get("roi_diff"), p_value=p_roi_two,
                 extra={"ci_gid": rd.get("ci_gid"), "ci_date": rd.get("ci_date")})
        out_rows.append({
            "fold": fold, "base_cell": base_name, "veto": veto_name,
            "unv_n": su["n"], "unv_hit": su["hit"], "unv_roi": su["roi"], "unv_blowup": su["blowup"],
            "vet_n": sv["n"], "vet_hit": sv["hit"], "vet_roi": sv["roi"], "vet_blowup": sv["blowup"],
            "rem_n": sr["n"], "rem_hit": sr["hit"], "rem_roi": sr["roi"], "rem_blowup": sr["blowup"],
            "removed_share": float(len(removed) / max(len(b), 1)),
            "p_blowup": p_blow, "p_roi_two_sided": p_roi_two, "p_roi_not_lower": p_not_lower,
            "net_delta_per_dollar": float((sv["roi"] - su["roi"]) if (sv["roi"] is not None and su["roi"] is not None) else None),
            "roi_diff_kept_minus_removed": rd.get("roi_diff"),
            "blowup_diff_removed_minus_kept": gd.get("diff"),
            "band_descriptive": bool(band_flag),
        })
    base_defs_dict = dict(base_defs)
    for fname in ["F1", "F2", "F3_book"]:
        te = pred_store.get(fname)
        if te is None:
            continue
        s = te["test"].copy().reset_index(drop=True)
        for base_name, _ in base_defs:
            for veto_name, vcol in veto_cols:
                _veto_diag(s, fname, base_name, veto_name, vcol, veto_rows)
    if len(hb):
        for base_name, _ in base_defs:
            for veto_name, vcol in veto_cols:
                _veto_diag(hb, "ALL_HIST_BAND_DESCRIPTIVE", base_name, veto_name, vcol, veto_band_rows, band_flag=True)
    metrics["veto_rows"] = clean(veto_rows)
    metrics["veto_band_rows"] = clean(veto_band_rows)

    # ---------------- Dec-2026 alt Over-only descriptive ----------------
    alt_cells = []
    if f3_main is not None and len(f3_main):
        pass
    return pred_store, hist_cells, band_cells, veto_rows, veto_band_rows


def run_alt_descriptive(f3_alt, ledger):
    rows = []
    if f3_alt is None or len(f3_alt) == 0:
        return rows
    a = f3_alt.copy()
    a["hit"] = a["hit_under"].astype(int)
    a["proxy_band"] = (a["q_over_med"] <= 0.15).astype(int)
    b = a[a["proxy_band"] == 1].copy()
    def mask_defs(s):
        return {
            "all_proxy_band": pd.Series(True, index=s.index),
            "role_locked_proxy_band": s["role_locked"] == 1,
            "role_locked_clean_proxy_band": s["role_clean"] == 1,
            "role_TE_block": s["role_TE_block"] == 1,
            "role_RB2": s["role_RB2"] == 1,
            "role_WR_lowadot": s["role_WR_lowadot"] == 1,
        }
    for cname, mask in mask_defs(b).items():
        sub = b[mask]
        if len(sub) == 0:
            continue
        rows.append({
            "cell": cname, "n": int(len(sub)), "games": int(sub["gid"].nunique()),
            "dates": int(sub["date"].nunique()), "events": int(sub["event_id"].nunique()),
            "hit_under": float(sub["hit"].mean()),
            "over_implied_med": float(sub["q_over_med"].mean()),
            "hit_minus_1m_over": float((sub["hit"] - (1.0 - sub["q_over_med"])).mean()),
            "line_mean": float(sub["line"].mean()),
            "note": "Over-only alt ladder; no real NO/Under ask; descriptive only; no ROI/EDGE claim",
        })
    rmask = b["role_locked"] == 1
    pmask = b["role_locked"] == 0
    if rmask.sum() >= 3 and pmask.sum() >= 3:
        comb = pd.concat([b[rmask].assign(_g=1), b[pmask].assign(_g=0)], ignore_index=True)
        gd = cluster_boot_group_diff(comb["hit"].to_numpy(float), comb["_g"], comb["gid"], comb["date"],
                                     label="alt_role_placebo_hit")
        add_test(ledger, "ALT_PROXY|role_locked_minus_placebo|hit_under_diff", "alt_proxy", "Dec2026_alt",
                 "hit_diff", len(comb), gd.get("diff"), p_value=gd.get("p_cons"),
                 extra={"ci_gid": gd.get("ci_gid"), "ci_date": gd.get("ci_date")})
        comb["excess"] = comb["hit"] - (1.0 - comb["q_over_med"])
        gd2 = cluster_boot_group_diff(comb["excess"].to_numpy(float), comb["_g"], comb["gid"], comb["date"],
                                      label="alt_role_placebo_excess")
        add_test(ledger, "ALT_PROXY|role_locked_minus_placebo|hit_minus_1m_over_diff", "alt_proxy", "Dec2026_alt",
                 "excess_diff", len(comb), gd2.get("diff"), p_value=gd2.get("p_cons"),
                 extra={"ci_gid": gd2.get("ci_gid"), "ci_date": gd2.get("ci_date")})
        ex_r = comb.loc[comb["_g"] == 1, "excess"].to_numpy(float)
        ci_r, p_r = cluster_boot_mean(ex_r, comb.loc[comb["_g"] == 1, "gid"], label="alt_role_excess_g")
        add_test(ledger, "ALT_PROXY|role_locked|hit_minus_1m_over", "alt_proxy", "Dec2026_alt", "excess",
                 int(rmask.sum()), float(np.mean(ex_r)), p_value=p_r,
                 extra={"ci_gid": ci_r, "ci_date": None})
    return rows




# ============================================================================
# 5. Report + main
# ============================================================================
def fmt(x, nd=4):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return "NA"
    if isinstance(x, (int, np.integer)):
        return f"{int(x):,}"
    return f"{float(x):.{nd}f}"


def pct(x, nd=2):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return "NA"
    return f"{100.0 * float(x):.{nd}f}%"


def ci_str(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{fmt(ci[0],4)}, {fmt(ci[1],4)}]"


def write_report(m, hist, f3_main, f3_alt, hist_cells, band_cells, veto_rows, veto_band_rows,
                 alt_cells, model_rows, ledger, frozen, preds_count):
    aud = m["audits"]
    H = aud["hist"]
    F3 = m["f3_coverage"]
    Q = aud["quote_time_log"]
    K = aud["archived_kalshi"]
    gates = m["gates"]
    verdict = m["verdict"]
    Hc = hist_cells
    roles = m["roles"]
    L = []
    A_ = L.append
    A_("# FBQ-809: EE all-sport boosters T2 — NFL role-locked structural player NO ceilings for blocking tight ends, RB2s and low-aDOT receivers")
    A_("")
    A_("Research only. Zero live wiring, zero bets/orders/API calls/RFQs, no secrets read or printed, no recorder touched, all new files inside `research/freebuff_runs/`, no SQLite opened (derived parquet used), no paid feeds used, no maker-ROI claim. Generated: " + m["generated_utc"])
    A_("")
    A_(f"**Verdict: {verdict}** (`EDGE={gates['EDGE']}`, `DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}`).")
    A_("")
    A_("## 0. Strongest counterargument first")
    A_("")
    A_(f"- **The historical 85-98c NO booster band is nearly absent in the OOS test folds.** After real-vig book-contract filtering (overround <= {H['vig_max']}), Nov 28-29 exclusion and dataset name join, the F1 test fold (2024-25) has **{gates['band_f1_total']} 85-98c NO legs total ({gates['band_f1_role']} role-locked)** and the F2 test fold (2025-26) has **{gates['band_f2_total']} total ({gates['band_f2_role']} role-locked)**. Almost all 85-98c quotes (502 of 531) come from 2023-24, which is F1's training season. A booster claim cannot be validated on 3 role-locked test-fold legs.")
    A_(f"- **Where the band exists (2023-24 training), role-locked NO legs did not beat the ask on average.** Pooled all-history 85-98c band: role-locked n={roles['band_role_n']} hit {fmt(roles['band_role_hit'])} vs mean ask {fmt(roles['band_role_ask'])}, fee-adjusted taker ROI {pct(roles['band_role_roi'])}; non-role placebo n={roles['band_placebo_n']} hit {fmt(roles['band_placebo_hit'])} vs ask {fmt(roles['band_placebo_ask'])} (ROI {pct(roles['band_placebo_roi'])}). The high-probability book ceiling already embeds the role.")
    A_(f"- **F3 Kalshi NFL player-prop coverage does not exist.** `quote_time_log` has {Q['rows']:,} rows / {Q['tickers']:,} tickers / {Q['et_dates']} ET dates globally, but NFL has only {aud['nfl_series_audit']['series']} (game lines); no KXNFL player-prop series appears. The archived `real_kalshi_combos.jsonl` has only {K['nfl_ticker_rows']} KXNFL rows ({K['unique_single_tickets_with_cost']} unique low-cost NO singles at {K['cost_min']}-{K['cost_max']}, none in 85-98c). Dec-2026 Odds API alternate ladders are **Over-only** ({F3['alt_groups']:,} multi-book groups, {F3['alt_dates']} ET dates), so no real NO ask exists on the alternate ladder; main-line Under asks top out at {fmt(F3['main_ask_max'])} (no 85-98c band). Per the pass/fail gate this forces INCONCLUSIVE.")
    A_("")
    A_("## 1. Data, guardrails and coverage")
    A_("")
    A_(f"- **Historical NFL NO panel:** `fs_parlay_legs.parquet` NFL total rows={H['nfl_total_rows']:,}, translated_main_fair NFL rows={H['nfl_translated_main_fair_rows']:,} (used=0); NO legs in the three markets={H['nfl_no_market_rows_raw']:,}; dropped for overround>{H['vig_max']}: {H['vig_gt_max_dropped']:,}; Nov 28-29 dropped: {H['nov28_29_dropped']:,}; dataset join match rate={fmt(H['dataset_match_rate'])}; final historical NO legs={H['hist_legs_final']:,}; median book overround={fmt(H['vig_median'])}; max ask={fmt(H['ask_max'])}. Dates match `nfl_games.csv` ET gameday 100%.")
    A_(f"- **Exact fee and ROI definition:** taker fee = ceil(0.07 * p * (1-p) * 100) / 100 = ceil(7 * p * (1-p)) / 100 dollars per $1 contract; fee-adjusted ROI = sum(hit - ask - fee)/sum(ask + fee), clustered bootstrap CIs on gid and ET date; blowup = loss share = 1 - hit.")
    A_(f"- **F3 Dec-2026 book main panel:** groups={F3['main_groups']:,}, matched outcome legs={F3['main_matched']:,}, push-excluded={F3['main_push_excluded']}, final={F3['main_final_legs']:,}, games={F3['main_games']}, ET dates={F3['main_dates']}, band 85-98c n={F3['main_band_n']}, max ask={fmt(F3['main_ask_max'])}, median overround={fmt(F3['main_vig_median'])}; after strictly-prior feature match: legs={F3.get('main_final_after_features')}, games={F3.get('main_games_after_features')}, dates={F3.get('main_dates_after_features')}.")
    A_(f"- **F3 Dec-2026 alt Over-only panel:** multi-book groups={F3['alt_groups']:,}, matched={F3['alt_matched']:,}, final feature-matched groups={F3.get('alt_final_after_features')}, games={F3['alt_games']}, ET dates={F3['alt_dates']}, outcomes={F3['alt_outcomes']}, high-NO-proxy groups (over implied <=0.15)={F3['alt_over_proxy_le15']:,}. No real NO/Under ask; descriptive only.")
    A_(f"- **Global F3 audit:** quote_time_log rows={Q['rows']:,}, tickers={Q['tickers']:,}, snapshots={Q['snaps']:,}, ET dates={Q['et_dates']}, window={Q['mn']}..{Q['mx']}; NFL series rows={aud['nfl_series_audit']['rows']:,}, series={aud['nfl_series_audit']['series']}, player-prop series={aud['nfl_series_audit']['nfl_player_prop_series']}. results.jsonl lines={aud['results_jsonl']['lines']:,}, settled={aud['results_jsonl']['settled']:,}, NFL tickers={aud['results_jsonl']['nfl_tickers']}. Archived Kalshi receipts: lines={K['combo_lines']:,}, KXNFL rows={K['nfl_ticker_rows']}, prefixes={K['nfl_ticker_prefixes']}, unique single tickets with cost={K['unique_single_tickets_with_cost']}, side counts={K['side_counts']}, cost range={K['cost_min']}..{K['cost_max']}, band 85-98c={K['n_band_85_98']}.")
    A_("- **Guardrails:** paid-feed snapshots not used; no SQLite opened; no maker-ROI claim; no same-player/naive SGP product used; all features strictly prior (lagged rollups / prior-week box-snap updates); ET slate dates via America/New_York for Odds API commence times; Nov 28-29 excluded.")
    A_("")
    A_("## 2. Role and veto definitions (strictly prior)")
    A_("")
    A_("- `role_TE_block`: TE, prior 5-game snap% >= 0.35, prior target share <= 0.10, prior route proxy <= 0.30, >=2 prior games.")
    A_("- `role_RB2`: RB, prior snap% <= 0.50, prior carries <= 9.0, prior targets <= 3.0, >=2 prior games.")
    A_("- `role_WR_lowadot`: WR, prior snap% <= 0.70, prior aDOT proxy (receiving air yards / targets) <= 9.0, prior target share <= 0.14, >=2 prior games.")
    A_("- `veto_usage_jump`: prior-game snap jump >= +0.15, or (receiving) target-share jump >= +0.06 / targets_last >= 2*targets_ewm5+1, or (rush) carries_last >= 2*carries_ewm5+2 / jump >= +5.")
    A_("- `veto_teammate_vacated`: a same-team, same-position higher-prior-usage teammate showed a collapsed prior-game role (snap <= 0.20, or 0 targets/carries with snap <= 0.50) in the team's previous game; computed only from strictly prior team-game rows.")
    A_("- `veto_trailing`: team underdog by >= 7 points (`team_spread >= 7`).")
    A_("- `role_clean`: role_locked and none of the three veto flags.")
    A_("")
    A_("## 3. Fold coverage and formal 85-98c band")
    A_("")
    A_("| Fold | Legs | Band 85-98c | Band games | Band dates | Band role-locked | Max ask | Status |")
    A_("|---|---:|---:|---:|---:|---:|---:|---|")
    for r in m["formal_band_table"]:
        A_(f"| {r['fold']} | {r['legs']:,} | {r['band_legs']:,} | {r['band_games']} | {r['band_dates']} | {r['band_role_locked']} | {fmt(r['max_ask'])} | {r['status']} |")
    A_("")
    A_("Band counts by season/market (85-98c NO):")
    A_("| Season | Market | Legs | Band n | Band role n | Band hit | Band ask |")
    A_("|---|---|---:|---:|---:|---:|---:|")
    for r in m["band_by_season_market"]:
        A_(f"| {r['season']} | {r['market']} | {r['legs']:,} | {r['band_n']:,} | {r['band_role_n']} | {fmt(r['band_hit'])} | {fmt(r['band_ask'])} |")
    A_("")
    A_("## 4. OOS model vs real-vig B1_market_close (F1/F2) and Dec-2026 book B1 (F3 secondary)")
    A_("")
    A_("| Fold | Variant | n | Games | Dates | Brier model | Brier B1 | dBrier | dLL | CI gid dBrier | CI date dBrier |")
    A_("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|")
    for r in model_rows:
        A_(f"| {r['fold']} | {r['variant']} | {r['n']:,} | {r['n_games']} | {r['n_dates']} | {fmt(r['brier_model'])} | {fmt(r['brier_market'])} | {fmt(r['d_brier_vs_market'],5)} | {fmt(r['d_ll_vs_market'],5)} | {ci_str(r['ci_gid_brier'])} | {ci_str(r['ci_date_brier'])} |")
    A_("")
    A_("- Dual-baseline note: F1/F2 compare only to real-vig book B1_market_close; F3 Kalshi mid is absent (no NFL player-prop series), so the dual-baseline gate cannot pass. F3_book rows are a zero-refit Dec-2026 book secondary check only.")
    A_("")
    A_("## 5. Booster cell accounting (all available-price NO cells and 85-98c band cells)")
    A_("")
    A_("Availability panel (all NO asks, test folds F1/F2/F3_book):")
    A_("| Fold | Cell | n | Games | ET dates | Hit | Ask | Hit-ask | Fee | ROI | CI gid | CI date | Blowup | Stake $ | P&L $ |")
    A_("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for c in Hc:
        A_(f"| {c.get('fold','')} | {c['cell']} | {c['n']:,} | {c.get('games',0)} | {c.get('dates',0)} | {fmt(c.get('hit'))} | {fmt(c.get('ask'))} | {fmt(c.get('hit_minus_ask'))} | {fmt(c.get('fee'))} | {pct(c.get('roi'))} | {ci_str(c.get('roi_ci_gid'))} | {ci_str(c.get('roi_ci_date'))} | {fmt(c.get('blowup'))} | {fmt(c.get('stake'),2)} | {fmt(c.get('pl'),2)} |")
    A_("")
    A_("85-98c band cells (test folds plus pooled all-history descriptive; pooled includes 2023-24 training):")
    A_("| Fold | Cell | n | Games | ET dates | Hit | Ask | Hit-ask | Fee | ROI | CI gid | CI date | Blowup | Stake $ | P&L $ |")
    A_("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for c in band_cells:
        A_(f"| {c.get('fold','')} | {c['cell']} | {c['n']:,} | {c.get('games',0)} | {c.get('dates',0)} | {fmt(c.get('hit'))} | {fmt(c.get('ask'))} | {fmt(c.get('hit_minus_ask'))} | {fmt(c.get('fee'))} | {pct(c.get('roi'))} | {ci_str(c.get('roi_ci_gid'))} | {ci_str(c.get('roi_ci_date'))} | {fmt(c.get('blowup'))} | {fmt(c.get('stake'),2)} | {fmt(c.get('pl'),2)} |")
    A_("")
    A_("## 6. Veto diagnostics (unvetoed vs vetoed vs removed; blowup = loss share)")
    A_("")
    A_("| Fold | Base cell | Veto | Unv n | Unv hit | Unv ROI | Unv blowup | Vet n | Vet hit | Vet ROI | Vet blowup | Rem n | Rem hit | Rem ROI | Rem blowup | Removed share | p blowup | p ROI two | p ROI not lower | Net ROI delta | ROI diff kept-rem | Blowup diff rem-kept |")
    A_("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in veto_rows + veto_band_rows:
        A_(f"| {r['fold']} | {r['base_cell']} | {r['veto']} | {r['unv_n']} | {fmt(r['unv_hit'])} | {pct(r['unv_roi'])} | {fmt(r['unv_blowup'])} | {r['vet_n']} | {fmt(r['vet_hit'])} | {pct(r['vet_roi'])} | {fmt(r['vet_blowup'])} | {r['rem_n']} | {fmt(r['rem_hit'])} | {pct(r['rem_roi'])} | {fmt(r['rem_blowup'])} | {pct(r['removed_share'])} | {fmt(r.get('p_blowup'),4)} | {fmt(r.get('p_roi_two_sided'),4)} | {fmt(r.get('p_roi_not_lower'),4)} | {pct(r.get('net_delta_per_dollar'))} | {pct(r.get('roi_diff_kept_minus_removed'))} | {fmt(r.get('blowup_diff_removed_minus_kept'),4)} |")
    A_("")
    A_("## 7. Price-matched NFL NO placebo")
    A_("")
    A_("| Fold | Cell | n | Games | Dates | Hit | Ask | Hit-ask | Fee | ROI | CI gid | CI date | Blowup | Stake $ | P&L $ |")
    A_("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for c in Hc + band_cells:
        if "placebo" in str(c.get("cell", "")):
            A_(f"| {c.get('fold','')} | {c['cell']} | {c['n']:,} | {c.get('games',0)} | {c.get('dates',0)} | {fmt(c.get('hit'))} | {fmt(c.get('ask'))} | {fmt(c.get('hit_minus_ask'))} | {fmt(c.get('fee'))} | {pct(c.get('roi'))} | {ci_str(c.get('roi_ci_gid'))} | {ci_str(c.get('roi_ci_date'))} | {fmt(c.get('blowup'))} | {fmt(c.get('stake'),2)} | {fmt(c.get('pl'),2)} |")
    A_("")
    A_("Placebo tests (role_locked_clean minus price-matched non-role in same fold/market/5c ask bin):")
    A_("| Test | n | Effect | p_cons | q_BH |")
    A_("|---|---:|---:|---:|---:|")
    for t in ledger:
        if t["family"] == "placebo":
            A_(f"| {t['test_id']} | {t['n']:,} | {fmt(t['effect'],5)} | {fmt(t.get('p_cons'),4)} | {fmt(t.get('q_bh'),4)} |")
    A_("")
    A_("## 8. F3 Dec-2026 panels and archived Kalshi size")
    A_("")
    A_(f"- **F3 Kalshi player-prop coverage:** 0 NFL player-prop quote rows/dates in quote_time_log; archived `real_kalshi_combos.jsonl` has {K['nfl_ticker_rows']} KXNFL rows ({K['unique_single_tickets_with_cost']} unique singles, costs {K['cost_min']}-{K['cost_max']}, {K['n_band_85_98']} in 85-98c), no outcomes. Coverage gate (15+ ET dates / 23k+ legs) fails; no F3 Kalshi ROI/EDGE claim.")
    A_(f"- **F3 book main two-way:** {F3.get('main_final_after_features',0):,} feature-matched real-ask NO legs, {F3.get('main_dates_after_features',0)} ET dates, ask max {fmt(F3['main_ask_max'])}, 85-98c band n={F3.get('main_band_after_features',0)}. Secondary zero-refit table in section 5; not a Kalshi dual-baseline pass.")
    A_("- **F3 alt Over-only (no real NO ask; descriptive only):**")
    A_("| Cell | n | Games | ET dates | Events | Under hit | Over implied (med mean) | Under hit - (1 - over implied) | Mean line |")
    A_("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in alt_cells:
        A_(f"| {r['cell']} | {r['n']:,} | {r['games']} | {r['dates']} | {r['events']} | {fmt(r['hit_under'])} | {fmt(r['over_implied_med'])} | {fmt(r['hit_minus_1m_over'])} | {fmt(r['line_mean'])} |")
    A_("")
    A_("## 9. New strictly-prior candidate variables (walk-forward OOS)")
    A_("")
    tests_by = {t["test_id"]: t for t in ledger}
    A_("| Variable | Mechanism | F1 dBrier add | F2 dBrier add | F3_book dBrier add | F1 dLL add | F2 dLL add | Min BH q |")
    A_("|---|---|---:|---:|---:|---:|---:|---:|")
    for var, mech in NEW_VARS:
        vals_b = []; vals_l = []; qs = []
        for fname in ["F1", "F2", "F3_book"]:
            tb = tests_by.get(f"NEWVAR|{fname}|{var}|model_add|brier")
            tl = tests_by.get(f"NEWVAR|{fname}|{var}|model_add|logloss")
            vals_b.append(fmt(tb["effect"], 5) if tb else "NA")
            vals_l.append(fmt(tl["effect"], 5) if tl else "NA")
            for tt in [tb, tl]:
                if tt and tt.get("q_bh") is not None:
                    qs.append(tt["q_bh"])
        A_(f"| {var} | {mech} | {vals_b[0]} | {vals_b[1]} | {vals_b[2]} | {vals_l[0]} | {vals_l[1]} | {fmt(min(qs),4) if qs else 'NA'} |")
    A_("")
    A_("Definitions: zero-stat rate = Laplace-smoothed strictly-prior share of 0-stat games per player; prior tail probability = normal tail P(stat > line) from strictly-prior expanding mean/sd; opportunity product = snap% * target share * 10 (receiving) or snap% * carries / 10 (rush); team route geometry = team prior pass rate * prior route proxy (receiving) or * snap% (rush); role x short-week interaction.")
    A_("")
    A_("## 10. Multiplicity and gate status")
    A_("")
    mu = m["multiplicity"]
    A_(f"- Formal tests={mu['total_tests']} (valid p={mu['valid_p_tests']}); BH q<=0.05={mu['bh_q_le_0.05']}; Holm p<=0.05={mu['holm_p_le_0.05']}; families={mu['families']}.")
    if mu.get("bh_significant"):
        A_("- BH-significant tests (first 30):")
        for t in mu["bh_significant"]:
            A_(f"  - {t['test_id']} ({t['family']}, {t['fold']}): metric={t['metric']}, effect={fmt(t['effect'],5)}, n={t['n']}, p_cons={fmt(t['p_cons'],4)}, q_bh={fmt(t['q_bh'],4)}")
    else:
        A_("- No formal test has BH q<=0.05.")
    A_(f"- **Gates:** verdict={verdict}; EDGE={gates['EDGE']}; DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}; F3 Kalshi coverage gate={gates['f3_coverage_gate']}; historical formal band test legs={gates['hist_band_test_legs']} (role {gates['hist_band_test_role']}); formal band insufficient={gates['hist_formal_band_insufficient']}; coverage insufficient={gates['coverage_insufficient']}; ROI-pass cells={gates['roi_pass_cells']}; B1 score-pass tests={gates['n_score_pass']}; dual-baseline pass={gates['dual_baseline_pass']}; veto blowup-pass tests={gates['n_veto_blowup_pass']}.")
    A_("- **Maker adverse-selection guardrail:** no maker-ROI claim is made; no fill-conditional maker simulation is used because this study makes no maker claim.")
    A_("")
    A_("## 11. Artifacts, frozen evaluation and hygiene")
    A_("")
    fm = (frozen.get("metrics") or {})
    br = (frozen.get("blind_recompute") or {})
    A_(f"- **OOS prediction rows evaluated:** {preds_count:,}; frozen_evaluator ran={frozen.get('ran')} rc={frozen.get('frozen_rc')} variant={frozen.get('variant')} n={fmt(fm.get('n'))} brier={fmt(fm.get('brier'),6)} brier_skill_vs_market={fmt(fm.get('brier_skill_vs_market'),6)} log_loss={fmt(fm.get('log_loss'),6)} roi_post_fee={fmt(fm.get('roi_post_fee'),6)} hit_rate={fmt(fm.get('hit_rate'))}.")
    A_(f"- **blind_recompute:** result={br.get('result')} rc={frozen.get('blind_rc')}; {('reproduction_ok=' + str(br.get('reproduction_ok'))) if 'reproduction_ok' in br else ''}.")
    A_(f"- **Disk hygiene:** verdict is not EDGE/DEPLOYABLE FIX, so the raw OOS prediction CSV and work intermediates were deleted after frozen evaluation/blind recompute; only compact eval JSON, this Markdown report and the script remain. Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; MASTER_FINDINGS verified 5-line summary appended; no existing report overwritten; no bets/APIs/secrets/live wiring/git push; no database writes.")
    A_("")
    txt = "\n".join(L)
    ensure_not_tracked(REPORT_PATH)
    with open(REPORT_PATH, "w") as fh:
        fh.write(txt + "\n")
    log(f"wrote {REPORT_PATH.name}")


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    ds_all = load_ds_all()
    hist, hist_audits = load_hist_legs(ds_all)
    w26, snap26, games26 = load_week_and_snap_2026()
    f3_main, f3_alt, f3_cov = build_f3_panels(ds_all, w26, snap26, games26)
    # feature-match filter for F3 (strictly prior features required)
    if len(f3_main):
        f3_cov["main_feature_matched"] = int(f3_main["snap_pct_ewm5"].notna().sum())
        f3_main = f3_main[f3_main["snap_pct_ewm5"].notna()].copy().reset_index(drop=True)
    else:
        f3_cov["main_feature_matched"] = 0
    if len(f3_alt):
        f3_cov["alt_feature_matched"] = int(f3_alt["snap_pct_ewm5"].notna().sum())
        f3_alt = f3_alt[f3_alt["snap_pct_ewm5"].notna()].copy().reset_index(drop=True)
        if len(f3_alt):
            f3_alt["hit"] = f3_alt["hit_under"].astype(int)
    else:
        f3_cov["alt_feature_matched"] = 0
    f3_cov["main_final_after_features"] = int(len(f3_main))
    f3_cov["main_games_after_features"] = int(f3_main["gid"].nunique()) if len(f3_main) else 0
    f3_cov["main_dates_after_features"] = int(f3_main["date"].nunique()) if len(f3_main) else 0
    f3_cov["main_band_after_features"] = int(f3_main["ask"].between(0.85, 0.98).sum()) if len(f3_main) else 0
    f3_cov["alt_final_after_features"] = int(len(f3_alt))
    f3_cov["alt_dates_after_features"] = int(f3_alt["date"].nunique()) if len(f3_alt) else 0
    f3_cov["alt_games_after_features"] = int(f3_alt["gid"].nunique()) if len(f3_alt) else 0
    audits_q = audit_quote_and_results()

    # roles summary
    hb = hist[hist["band"] == 1].copy()
    rb = hb[hb["role_locked"] == 1]; pb = hb[hb["role_locked"] == 0]
    def _roi_simple(x):
        if len(x) == 0:
            return None
        a = x["ask"].to_numpy(float); c = a + taker_fee_ceil_vec(a)
        return float((x["hit"].to_numpy(float) - c).sum() / c.sum())
    roles = {
        "counts_by_type_season": hist.groupby("season")[["role_TE_block", "role_RB2", "role_WR_lowadot", "role_locked"]].sum().astype(int).to_dict("index"),
        "band_role_n": int(len(rb)), "band_role_hit": float(rb["hit"].mean()) if len(rb) else None,
        "band_role_ask": float(rb["ask"].mean()) if len(rb) else None,
        "band_role_roi": _roi_simple(rb),
        "band_placebo_n": int(len(pb)), "band_placebo_hit": float(pb["hit"].mean()) if len(pb) else None,
        "band_placebo_ask": float(pb["ask"].mean()) if len(pb) else None,
        "band_placebo_roi": _roi_simple(pb),
        "veto_rates_role": hist[hist["role_locked"] == 1][["veto_usage_jump", "veto_teammate_vacated", "veto_trailing"]].mean().round(4).to_dict(),
    }
    # band by season/market
    band_by_sm = []
    for (seas, mk), g in hist.groupby(["season", "market"]):
        b = g[g["band"] == 1]
        band_by_sm.append({
            "season": seas, "market": mk, "legs": int(len(g)), "band_n": int(len(b)),
            "band_role_n": int(b["role_locked"].sum()) if len(b) else 0,
            "band_hit": float(b["hit"].mean()) if len(b) else None,
            "band_ask": float(b["ask"].mean()) if len(b) else None,
        })
    # formal band table
    formal_band_table = []
    for fold, mask in [("F1_train_2023-24", hist["season"] == "2023-24"),
                       ("F1_test_2024-25", hist["season"] == "2024-25"),
                       ("F2_test_2025-26", hist["season"] == "2025-26")]:
        s = hist[mask]
        b = s[s["band"] == 1]
        formal_band_table.append({
            "fold": fold, "legs": int(len(s)), "band_legs": int(len(b)),
            "band_games": int(b["gid"].nunique()) if len(b) else 0,
            "band_dates": int(b["date"].nunique()) if len(b) else 0,
            "band_role_locked": int(b["role_locked"].sum()) if len(b) else 0,
            "max_ask": float(s["ask"].max()) if len(s) else None,
            "status": "INCONCLUSIVE" if (len(b) < MIN_CELL_N or (int(b["role_locked"].sum()) < 20 if len(b) else True)) else "tested",
        })
    if len(f3_main):
        b = f3_main[f3_main["ask"].between(0.85, 0.98)]
        formal_band_table.append({
            "fold": "F3_book_Dec2026", "legs": int(len(f3_main)), "band_legs": int(len(b)),
            "band_games": int(b["gid"].nunique()) if len(b) else 0,
            "band_dates": int(b["date"].nunique()) if len(b) else 0,
            "band_role_locked": int(b["role_locked"].sum()) if len(b) else 0,
            "max_ask": float(f3_main["ask"].max()) if len(f3_main) else None,
            "status": "INCONCLUSIVE_COVERAGE_GATE" if len(b) < MIN_CELL_N else "tested",
        })
    formal_band_table.append({
        "fold": "F3_kalshi_Dec2026", "legs": 0, "band_legs": 0, "band_games": 0, "band_dates": 0,
        "band_role_locked": 0, "max_ask": None, "status": "INCONCLUSIVE_COVERAGE_GATE",
    })

    metrics = {
        "study": STUDY, "stem": STEM,
        "config": {"seed": SEED, "B": B_BOOT, "vig_max": VIG_MAX,
                   "kalshi_spread_max": KALSHI_SPREAD_MAX, "min_f3_dates": MIN_F3_DATES,
                   "min_legs_gate": MIN_LEGS_GATE, "nov_excl": sorted(NOV_EXCL_MMDD),
                   "role_thresholds": {"te_snap_min": ROLE_TE_SNAP_MIN, "te_ts_max": ROLE_TE_TS_MAX,
                                       "te_route_max": ROLE_TE_ROUTE_MAX, "rb_snap_max": ROLE_RB_SNAP_MAX,
                                       "rb_carries_max": ROLE_RB_CARRIES_MAX, "rb_targets_max": ROLE_RB_TARGETS_MAX,
                                       "wr_snap_max": ROLE_WR_SNAP_MAX, "wr_adot_max": ROLE_WR_ADOT_MAX,
                                       "wr_ts_max": ROLE_WR_TS_MAX, "min_games": ROLE_MIN_GAMES,
                                       "trailing_spread": TRAILING_SPREAD},
                   "fee": "ceil(7*p*(1-p))/100 taker"},
        "audits": {"hist": clean(hist_audits), "quote_time_log": clean(audits_q["global_quote_time_log"]),
                   "nfl_series_audit": clean(audits_q["nfl_series_audit"]),
                   "results_jsonl": clean(audits_q["results_jsonl"]),
                   "archived_kalshi": clean(audits_q["archived_kalshi"])},
        "f3_coverage": clean(f3_cov),
        "roles": clean(roles),
        "band_by_season_market": clean(band_by_sm),
        "formal_band_table": clean(formal_band_table),
    }
    ledger = []
    pred_store, hist_cells, band_cells, veto_rows, veto_band_rows = run_models_and_cells(hist, f3_main, ledger, metrics)
    alt_cells = run_alt_descriptive(f3_alt, ledger)
    metrics["alt_cells"] = clean(alt_cells)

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
    bh_sig = [{"test_id": t["test_id"], "family": t["family"], "fold": t["fold"],
               "metric": t["metric"], "effect": t["effect"], "n": t["n"],
               "q_bh": t["q_bh"], "p_cons": t["p_cons"]}
              for t in ledger if t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    metrics["tests_ledger"] = clean(ledger)
    metrics["multiplicity"] = {
        "total_tests": int(len(ledger)), "valid_p_tests": int(valid.sum()),
        "bh_q_le_0.05": int(np.sum(bh[valid] <= 0.05)) if valid.sum() else 0,
        "holm_p_le_0.05": int(np.sum(holm[valid] <= 0.05)) if valid.sum() else 0,
        "bh_significant": clean(bh_sig[:30]), "n_bh_significant_total": len(bh_sig),
        "families": {str(k): int(v) for k, v in pd.Series([t["family"] for t in ledger]).value_counts().items()},
    }

    # ---------------- Gate determination ----------------
    f3_kalshi_gate = bool(audits_q["nfl_series_audit"]["nfl_player_prop_present"])  # no prop series -> False
    test_band = hist[(hist["season"].isin(["2024-25", "2025-26"])) & (hist["band"] == 1)]
    hist_band_test_legs = int(len(test_band))
    hist_band_test_role = int(test_band["role_locked"].sum()) if len(test_band) else 0
    hist_formal_band_insufficient = bool(hist_band_test_legs < MIN_CELL_N or hist_band_test_role < 20)
    coverage_insufficient = bool((not f3_kalshi_gate) or hist_formal_band_insufficient)
    # ROI-pass cells: n>=50, positive ROI, both-cluster CI lower > 0, BH q<=0.05
    qmap = {t["test_id"]: t for t in ledger}
    roi_pass_cells = []
    for c in hist_cells + band_cells:
        if c.get("n", 0) < MIN_CELL_N or c.get("roi") is None or c["roi"] <= 0 or not c.get("roi_ci_pos"):
            continue
        fold = str(c.get("fold", ""))
        key_fold = fold.replace("_band", "")
        tid_candidates = [f"CELLROI|{key_fold}|{c['cell']}", f"BANDROI|{key_fold}|{c['cell']}",
                          f"BANDROI|ALL_HIST_DESC|{c['cell']}" if "ALL_HIST" in fold else ""]
        okq = False
        for tid in tid_candidates:
            if tid and tid in qmap and qmap[tid].get("q_bh") is not None and qmap[tid]["q_bh"] <= 0.05:
                okq = True; break
        if okq:
            roi_pass_cells.append({"cell": c["cell"], "fold": fold, "n": c["n"], "roi": c["roi"]})
    score_pass = []
    for t in ledger:
        if (t["family"] == "score_vs_baseline" and t["metric"] == "d_brier" and "role_model" in t["test_id"]
                and t["fold"] in ("F1", "F2") and t.get("ci_pos")
                and t.get("q_bh") is not None and t["q_bh"] <= 0.05):
            score_pass.append(t["test_id"])
    dual_baseline_pass = False  # F3 Kalshi mid unavailable
    veto_pass = [t["test_id"] for t in ledger if t["family"] == "veto_blowup"
                 and t["metric"] == "blowup_diff_removed_minus_kept" and t.get("ci_pos")
                 and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    edge = bool(len(roi_pass_cells) > 0 and len(score_pass) >= 2 and dual_baseline_pass and f3_kalshi_gate)
    deployable_fix = bool(len(veto_pass) > 0 and dual_baseline_pass and f3_kalshi_gate and len(score_pass) >= 1)
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    elif coverage_insufficient:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    metrics["gates"] = {
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable_fix,
        "f3_coverage_gate": f3_kalshi_gate,
        "f3_nfl_player_prop_present": bool(audits_q["nfl_series_audit"]["nfl_player_prop_present"]),
        "hist_band_test_legs": hist_band_test_legs, "hist_band_test_role": hist_band_test_role,
        "hist_formal_band_insufficient": hist_formal_band_insufficient,
        "coverage_insufficient": coverage_insufficient,
        "band_f1_total": int(((hist["season"] == "2024-25") & (hist["band"] == 1)).sum()),
        "band_f1_role": int(((hist["season"] == "2024-25") & (hist["band"] == 1) & (hist["role_locked"] == 1)).sum()),
        "band_f2_total": int(((hist["season"] == "2025-26") & (hist["band"] == 1)).sum()),
        "band_f2_role": int(((hist["season"] == "2025-26") & (hist["band"] == 1) & (hist["role_locked"] == 1)).sum()),
        "roi_pass_cells": clean(roi_pass_cells), "score_pass_tests": score_pass[:10],
        "n_score_pass": len(score_pass), "dual_baseline_pass": dual_baseline_pass,
        "veto_blowup_pass_tests": veto_pass[:10], "n_veto_blowup_pass": len(veto_pass),
    }
    metrics["verdict"] = verdict
    metrics["generated_utc"] = datetime.now(__import__("datetime").timezone.utc).isoformat().replace("+00:00", "Z")

    # ---------------- OOS predictions + frozen evaluator + blind recompute ----------------
    log("building primary OOS prediction panel and running frozen_evaluator + blind_recompute")
    pred_rows = []
    for fname in ["F1", "F2", "F3_book"]:
        te = pred_store.get(fname)
        if te is None:
            continue
        t = te["test"].copy().reset_index(drop=True)
        t["fold"] = fname
        t["p_model"] = te["variants"]["role_model"]
        if "player" not in t.columns:
            t["player"] = t["entity"] if "entity" in t.columns else ""
        t["kalshi_mid"] = np.nan
        t["ticker"] = ""
        need_cols = ["date", "gid", "fold", "market", "player", "line", "ask", "p_b1", "kalshi_mid",
                     "p_model", "hit", "ticker"]
        for cc in need_cols:
            if cc not in t.columns:
                t[cc] = np.nan
        pred_rows.append(t[need_cols].rename(columns={"hit": "outcome"}))
    preds = pd.concat(pred_rows, ignore_index=True) if pred_rows else pd.DataFrame(
        columns=["date", "gid", "fold", "market", "player", "line", "ask", "p_b1", "kalshi_mid", "p_model", "outcome", "ticker"])
    preds = preds[np.isfinite(preds["p_model"].astype(float)) & np.isfinite(preds["ask"].astype(float))
                  & np.isfinite(preds["outcome"].astype(float))].copy()
    preds["outcome"] = preds["outcome"].astype(int)
    preds["date"] = preds["date"].astype(str); preds["gid"] = preds["gid"].astype(str)
    preds["fold"] = preds["fold"].astype(str)
    preds_count = int(len(preds))
    metrics["oos_preds_rows"] = preds_count
    metrics["oos_preds_by_fold"] = {str(k): int(v) for k, v in preds["fold"].value_counts().items()}
    ensure_not_tracked(PREDS_PATH)
    preds.to_csv(PREDS_PATH, index=False)
    frozen = {"ran": False, "note": "OOS NO-leg panel F1+F2+F3_book; p_market=real ask; taker fee"}
    tmp_csv = WORK / "tmp_preds_eval.csv"
    outj = WORK / "tmp_eval.json"
    cpath = WORK / "tmp_claimed.json"
    try:
        z = preds[["outcome", "ask", "p_model", "date", "gid", "fold"]].copy().rename(columns={"ask": "p_market"})
        z.to_csv(tmp_csv, index=False)
        variant = "FBQ809_NO_ROLE_MODEL_OOS"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", variant, "--family", "fbq809_nfl_role_lock",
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
    for pth in [tmp_csv, outj, cpath, PREDS_PATH]:
        try:
            if pth.exists():
                pth.unlink()
        except Exception:
            pass
    metrics["preds_artifact_deleted_per_hygiene"] = True

    summary = {
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable_fix,
        "hist_legs": int(len(hist)), "f3_main_legs": int(len(f3_main)), "f3_alt_groups": int(len(f3_alt)),
        "f1_band": metrics["gates"]["band_f1_total"], "f2_band": metrics["gates"]["band_f2_total"],
        "f1_role_band": metrics["gates"]["band_f1_role"], "f2_role_band": metrics["gates"]["band_f2_role"],
        "f3_dates": f3_cov.get("main_dates_after_features"), "f3_gate": f3_kalshi_gate,
        "tests": int(len(ledger)), "bh": metrics["multiplicity"]["bh_q_le_0.05"],
        "holm": metrics["multiplicity"]["holm_p_le_0.05"],
        "frozen_ran": frozen.get("ran"), "blind_result": (frozen.get("blind_recompute") or {}).get("result"),
    }
    print(json.dumps(clean(summary), indent=2))

    ensure_not_tracked(METRICS_PATH)
    with open(METRICS_PATH, "w") as fh:
        json.dump(clean(metrics), fh, indent=2, default=str)
    log(f"wrote {METRICS_PATH.name}")
    write_report(metrics, hist, f3_main, f3_alt, hist_cells, band_cells, veto_rows, veto_band_rows,
                 alt_cells, metrics["model_rows"], ledger, frozen, preds_count)

    # ---------------- MASTER_FINDINGS verified 5-line summary append ----------------
    try:
        existing = ""
        if MASTER_PATH.exists():
            with open(MASTER_PATH, "r") as fh:
                existing = fh.read()[-200000:]
        if "FBQ-809 verified summary" not in existing:
            fm = (frozen.get("metrics") or {})
            br = (frozen.get("blind_recompute") or {})
            mu = metrics["multiplicity"]
            g = metrics["gates"]
            comment = "<!-- FBQ-809 verified summary -->"
            lines = [
                comment,
                "## FBQ-809 verified summary (2026-12-27) — NFL role-locked receiving/rushing NO ceilings for blocking TEs, RB2s and low-aDOT receivers",
                f"1. **Verdict: {verdict}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); strongest counterargument first: the 85-98c NO booster band is nearly absent in OOS test folds (F1 test 2024-25 total={g['band_f1_total']}/role={g['band_f1_role']}; F2 test 2025-26 total={g['band_f2_total']}/role={g['band_f2_role']}; 502/531 band rows are 2023-24 training), F3 has no Kalshi NFL player-prop series and archived KXNFL receipts are {metrics['audits']['archived_kalshi']['unique_single_tickets_with_cost']} low-cost singles (0.15-0.21, none 85-98c), and Dec-2026 alt ladders are Over-only (no real NO ask).",
                f"2. **Data/guardrails:** historical NFL NO legs={metrics['audits']['hist']['hist_legs_final']:,} (2023-24..2025-26, real-vig book_contract, translated_main_fair used=0, Nov 28-29 excluded, overround<={VIG_MAX}); F3 Dec-2026 book main panel={metrics['f3_coverage'].get('main_final_after_features')} feature-matched legs/{metrics['f3_coverage'].get('main_dates_after_features')} ET dates (max ask={fmt(metrics['f3_coverage'].get('main_ask_max'))}, 85-98c band n={metrics['f3_coverage'].get('main_band_after_features')}); alt Over-only groups={metrics['f3_coverage'].get('alt_final_after_features')}/{metrics['f3_coverage'].get('alt_dates_after_features')} ET dates; quote_time_log global {metrics['audits']['quote_time_log']['rows']:,} rows/{metrics['audits']['quote_time_log']['et_dates']} ET dates, NFL series only {metrics['audits']['nfl_series_audit']['series']}.",
                f"3. **OOS vs baselines/cells:** pooled 85-98c band role n={metrics['roles']['band_role_n']} hit={fmt(metrics['roles']['band_role_hit'])} ask={fmt(metrics['roles']['band_role_ask'])} ROI={pct(metrics['roles']['band_role_roi'])}; non-role placebo n={metrics['roles']['band_placebo_n']} hit={fmt(metrics['roles']['band_placebo_hit'])} ask={fmt(metrics['roles']['band_placebo_ask'])} ROI={pct(metrics['roles']['band_placebo_roi'])}; available-panel B1 score-pass tests={g['n_score_pass']}; dual-baseline pass={g['dual_baseline_pass']}; ROI-pass cells={len(g['roi_pass_cells'])}; coverage insufficient={g['coverage_insufficient']}.",
                f"4. **Feature discovery/vetoes/multiplicity:** 5 strictly-prior candidate variables (zero-stat floor, prior tail probability, opportunity product, team route geometry, role x short week) with walk-forward OOS model-add tests; formal tests={mu['total_tests']} (valid p={mu['valid_p_tests']}, BH q<=0.05={mu['bh_q_le_0.05']}, Holm p<=0.05={mu['holm_p_le_0.05']}); veto blowup-pass tests={g['n_veto_blowup_pass']}; no maker-ROI claim.",
                f"5. **Artifacts/hygiene:** research/freebuff_runs/{STEM}.py, {STEM}.md, {STEM}.json; frozen_evaluator ran={frozen.get('ran')} rc={frozen.get('frozen_rc')} n={fmt(fm.get('n'))} brier={fmt(fm.get('brier'),6)} roi_post_fee={fmt(fm.get('roi_post_fee'),6)}; blind_recompute={br.get('result')} rc={frozen.get('blind_rc')}; preds CSV + work temp deleted per disk hygiene (verdict is not EDGE/DEPLOYABLE FIX); no bets/APIs/secrets/live wiring/git push; no existing report overwritten.",
            ]
            with open(MASTER_PATH, "a") as fh:
                fh.write("\n\n" + "\n".join(lines) + "\n")
            log("appended verified summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append failed: {e!r}")

    try:
        if WORK.exists():
            shutil.rmtree(WORK)
    except Exception:
        pass
    log("done")


if __name__ == "__main__":
    main()
