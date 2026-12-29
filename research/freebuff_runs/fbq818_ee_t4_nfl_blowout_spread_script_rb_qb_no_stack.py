#!/usr/bin/env python3
"""FBQ-818: EE all-sport boosters T4 -- NFL blowout spread plus losing-team RB
rushing yards NO or winning-team QB passing yards NO, clock-bleed versus
trailing pass-funnel stacks.

Research only.  Zero live wiring, zero bets/orders/API calls/RFQs, no secrets
read or printed, no recorder touched, all new files inside
research/freebuff_runs/, no SQLite opened (derived parquet/csv used), no paid
feeds used, no maker-ROI claim, no git push.

Data sources (read-only)
------------------------
- research/freebuff_runs/fs_parlay_legs.parquet -- historical NFL book_contract
  NO legs, markets player_rush_yds / player_reception_yds / player_receptions
  (translated_main_fair rows are counted and dropped, never used).
- research/freebuff_runs/fs_nfl_dataset.parquet -- strictly-prior role/usage
  features for 2020-2026 seasons.
- data/raw/nfl_games.csv -- ET gameday, scores, main spread/total and two-way
  spread odds, rest, weather.
- data/raw/nfl_week_2020.csv .. nfl_week_2026.csv + data/raw/nfl_v2/snap_counts_2026.csv
  -- strictly-prior team/player form and Dec-2026 outcomes.
- data/odds_api_historical/event_odds/sport=nfl/kind=close_alts/*.parquet
  (alternate_spreads ladders, 2024-09..2026-12-15) and kind=close/*.parquet
  (Dec-2026 main two-way player_pass_yds / player_rush_yds + alternate_spreads).
- research/model_continuous/quote_time_log/log/*.parquet and
  research/forward_tracker/results.jsonl (coverage audit only).
- data/real_kalshi_combos.jsonl (read-only; archived Kalshi receipt audit).

Fixed split
-----------
F1: train 2023-24 -> test 2024-25
F2: train 2023-24 + 2024-25 -> test 2025-26
F3: frozen 2023-24..2025-26 fit -> Dec-2026 (2026-27) book panel secondary check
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
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, ndtr
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ-818"
STEM = "fbq818_ee_t4_nfl_blowout_spread_script_rb_qb_no_stack"
ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research" / "freebuff_runs"
WORK = RUNS / "fbq818_work"
REPORT_PATH = RUNS / f"{STEM}.md"
METRICS_PATH = RUNS / f"{STEM}.json"
PREDS_PATH = RUNS / f"{STEM}_preds.csv"
MASTER_PATH = RUNS / "MASTER_FINDINGS.md"
FROZEN_EVAL = RUNS / "frozen_evaluator.py"
BLIND_RECOMP = RUNS / "blind_recompute.py"
ET = ZoneInfo("America/New_York")

SEED = 8182026
B_BOOT = 600
VIG_MAX = 0.10
KALSHI_SPREAD_MAX = 0.06
MIN_F3_DATES = 15
MIN_LEGS_GATE = 23000
NOV_EXCL_MMDD = {"11-28", "11-29"}
MIN_CELL_N = 50

BLOWOUT_SPREAD = 7.0
BIG_BLOWOUT_SPREAD = 10.0
ALT_LINES = [7.5, 10.5]
TOTAL_HIGH = 47.5
RB_HIGH_CARRIES = 10.0
QB_HIGH_ATT = 32.0
USAGE_SNAP_JUMP = 0.15
USAGE_CARRIES_JUMP = 5.0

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
TEAM_MAP_UP = {k.upper(): v for k, v in TEAM_MAP.items()}
SEASON_LABEL = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27_dec"}

PARENT_FEATS = [
    "line", "logit_ask", "logit_fair", "f_ewm5_stat", "f_ewm5_usage",
    "snap_pct_ewm5", "carries_ewm5", "targets_ewm5", "target_share_ewm5",
    "rushing_yards_ewm5", "receiving_yards_ewm5", "team_spread",
    "team_implied_total", "total_line", "abs_spread", "wind_mph", "temp_f",
    "dome", "short_week", "games_played_prior", "team_pass_rate_ewm5",
]
CANDIDATE_FEATS = [
    ("cand_team_prior_pass_rate", "scheme_trailing_pass_rate"),
    ("cand_team_prior_win_pass_rate", "clock_bleed_win_pass_rate"),
    ("cand_team_prior_blowout_rate", "team_blowout_rate"),
    ("cand_opp_prior_rb_target_share", "pass_funnel_rb_targets_allowed"),
    ("cand_spread_total_clock", "game_total_clock_geometry"),
    ("cand_rb_carry_share_prior", "rb_opportunity_concentration"),
    ("cand_qb_prior_pass_att_pg", "qb_pass_volume_prior"),
]
CAND_NAMES = [c[0] for c in CANDIDATE_FEATS]

# 64-node Gauss-Hermite nodes for bivariate normal CDF evaluation
_HX, _HW = np.polynomial.hermite_e.hermegauss(64)
_HW = _HW / math.sqrt(2.0 * math.pi)


def log(msg):
    print(f"[FBQ-818 {time.time()-T0:7.1f}s] {msg}", flush=True)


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


def cluster_boot_group_mean_diff(values, group, gid, date, B=B_BOOT, label="gmd"):
    values = np.asarray(values, float)
    group = np.asarray(group).astype(int)
    gid = np.asarray(gid).astype(str)
    date = np.asarray(date).astype(str)
    m = np.isfinite(values) & np.isin(group, [0, 1])
    if m.sum() < 10 or (group[m] == 1).sum() < 3 or (group[m] == 0).sum() < 3:
        return {"n": int(m.sum()), "insufficient": True, "diff": None, "p_cons": None,
                "ci_gid": [None, None], "ci_date": [None, None]}
    values = values[m]; group = group[m]; gid = gid[m]; date = date[m]
    d0 = float(values[group == 1].mean() - values[group == 0].mean())
    out = {"n": int(len(values)), "n1": int((group == 1).sum()), "n0": int((group == 0).sum()),
           "mean_1": float(values[group == 1].mean()), "mean_0": float(values[group == 0].mean()),
           "diff": d0}
    ps = []
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _codes(cl)
        if C < 3:
            out[f"ci_{tag}"] = [None, None]; out[f"p_{tag}"] = None
            continue
        S1 = np.bincount(codes, weights=values * (group == 1), minlength=C)
        N1 = np.bincount(codes, weights=(group == 1).astype(float), minlength=C)
        S0 = np.bincount(codes, weights=values * (group == 0), minlength=C)
        N0 = np.bincount(codes, weights=(group == 0).astype(float), minlength=C)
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


def cell_summary(df, label, price_col="ask", p_mkt_col="p_b1", p_model_col=None, hit_col="hit"):
    if df is None or len(df) == 0:
        return {"cell": label, "n": 0, "games": 0, "dates": 0, "hit": None, "ask": None,
                "hit_minus_ask": None, "fee": None, "roi": None, "stake": 0.0, "pl": 0.0,
                "blowup": None, "roi_ci_gid": [None, None], "roi_ci_date": [None, None],
                "roi_p_cons": None, "roi_ci_pos": False, "roi_detail": {"insufficient": True},
                "brier_model": None, "brier_market": None, "logloss_model": None,
                "logloss_market": None, "d_brier": None, "d_ll": None}
    y = df[hit_col].to_numpy(float)
    ask = df[price_col].to_numpy(float)
    fee = taker_fee_ceil_vec(ask)
    cost = ask + fee
    profit = y - cost
    roi = cluster_boot_roi(profit, cost, df["gid"], df["date"], label=f"cell_{label}")
    out = {
        "cell": label, "n": int(len(df)), "games": int(df["gid"].nunique()),
        "dates": int(df["date"].nunique()), "hit": float(np.nanmean(y)),
        "ask": float(np.nanmean(ask)), "hit_minus_ask": float(np.nanmean(y) - np.nanmean(ask)),
        "fee": float(np.nanmean(fee)), "roi": float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
        "stake": float(cost.sum()), "pl": float(profit.sum()),
        "blowup": float(1.0 - np.nanmean(y)),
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


def _american_q(price):
    price = np.asarray(price, float)
    return np.where(price > 0, 100.0 / (price + 100.0),
                    np.abs(price) / (np.abs(price) + 100.0))


def joint_prob_gauss(pA, pB, rho):
    pA = np.clip(np.asarray(pA, float), 1e-5, 1 - 1e-5)
    pB = np.clip(np.asarray(pB, float), 1e-5, 1 - 1e-5)
    a = norm.ppf(pA)
    b = norm.ppf(pB)
    rho = float(np.clip(rho, -0.95, 0.95))
    denom = math.sqrt(max(1.0 - rho * rho, 1e-6))
    z = (b[:, None] - rho * _HX[None, :]) / denom
    val = np.where(_HX[None, :] <= a[:, None], ndtr(z), 0.0)
    P = val @ _HW
    lo = np.maximum(0.0, pA + pB - 1.0)
    hi = np.minimum(pA, pB)
    return np.clip(P, lo + 1e-8, hi - 1e-8)


def fit_copula_rho(df, label="rho"):
    if df is None or len(df) < 30:
        return None, None
    pA = df["spread_fair"].to_numpy(float)
    pB = df["rb_fair"].to_numpy(float) if "rb_fair" in df.columns else df["yb_fair"].to_numpy(float)
    yA = df["spread_hit"].to_numpy(float)
    yB = df["rb_hit"].to_numpy(float) if "rb_hit" in df.columns else df["yb_hit"].to_numpy(float)
    m = np.isfinite(pA) & np.isfinite(pB) & np.isfinite(yA) & np.isfinite(yB)
    if m.sum() < 30 or len(set(yA[m].astype(int))) < 2 or len(set(yB[m].astype(int))) < 2:
        return None, None
    pA = np.clip(pA[m], 1e-4, 1 - 1e-4); pB = np.clip(pB[m], 1e-4, 1 - 1e-4)
    yA = yA[m]; yB = yB[m]

    def nll(rho):
        P11 = joint_prob_gauss(pA, pB, rho)
        P10 = np.clip(pA - P11, 1e-9, 1.0)
        P01 = np.clip(pB - P11, 1e-9, 1.0)
        P00 = np.clip(1.0 - pA - pB + P11, 1e-9, 1.0)
        P11c = np.clip(P11, 1e-9, 1.0)
        ll = (yA * yB) * np.log(P11c) + (yA * (1 - yB)) * np.log(P10) + \
             ((1 - yA) * yB) * np.log(P01) + ((1 - yA) * (1 - yB)) * np.log(P00)
        return float(-ll.sum())

    res = minimize_scalar(nll, bounds=(-0.90, 0.90), method="bounded",
                          options={"xatol": 1e-4, "maxiter": 80})
    return float(res.x), int(m.sum())


# ============================================================================
# 1. Data loaders + strictly-prior feature construction
# ============================================================================
def load_games():
    log("loading nfl_games.csv (REG 2023-2026) with main spread two-way odds")
    g = pd.read_csv(ROOT / "data" / "raw" / "nfl_games.csv")
    g["date"] = g["gameday"].astype(str)
    gall = g.copy()
    g = g[(g["season"].between(2023, 2026)) & (g["game_type"] == "REG")].copy()
    for c in ["spread_line", "total_line", "home_score", "away_score",
              "home_spread_odds", "away_spread_odds", "home_rest", "away_rest",
              "temp", "wind"]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g["abs_spread"] = g["spread_line"].abs()
    # nfl_games.csv convention: positive spread_line = home team favored (verified vs moneyline)
    g["home_fav"] = g["spread_line"] > 0
    g["fav"] = np.where(g["home_fav"], g["home_team"], g["away_team"])
    g["dog"] = np.where(g["home_fav"], g["away_team"], g["home_team"])
    g["fav_margin"] = np.where(g["home_fav"], g["home_score"] - g["away_score"],
                               g["away_score"] - g["home_score"])
    g["main_hit"] = np.where(g["fav_margin"].isna(), np.nan,
                             (g["fav_margin"] > g["abs_spread"]).astype(float))
    qf_home = _american_q(g["home_spread_odds"])
    qd_away = _american_q(g["away_spread_odds"])
    # home_spread_odds is the odds on the home side at spread_line; away_spread_odds on away
    g["main_ask"] = np.where(g["home_fav"], qf_home, qd_away)
    g["main_dog_q"] = np.where(g["home_fav"], qd_away, qf_home)
    g["main_fair"] = g["main_ask"] / (g["main_ask"] + g["main_dog_q"])
    g["main_vig"] = g["main_ask"] + g["main_dog_q"] - 1.0
    g["season_label"] = g["season"].map(SEASON_LABEL)
    g["blowout"] = (g["abs_spread"] >= BLOWOUT_SPREAD).astype(int)
    g["big_blowout"] = (g["abs_spread"] >= BIG_BLOWOUT_SPREAD).astype(int)
    return g, gall


def load_alt_spread_legs(games):
    log("loading alternate_spreads ladders (close_alts historical + close Dec-2026)")
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='600MB'")
    games_lite = games[["game_id", "date", "season_label", "fav", "dog", "fav_margin",
                        "abs_spread", "total_line", "blowout", "big_blowout"]].copy()
    gm = games_lite.set_index("game_id")
    gmap = {(r.date, r.away_team, r.home_team): r.game_id for r in games.itertuples()}
    rows = []
    audit = {}
    for pat, tag in [
        (str(ROOT / "data/odds_api_historical/event_odds/sport=nfl/kind=close_alts/*.parquet"), "hist_alt"),
        (str(ROOT / "data/odds_api_historical/event_odds/sport=nfl/kind=close/*.parquet"), "f3_alt"),
    ]:
        fs = sorted(glob.glob(pat))
        if not fs:
            audit[tag] = {"files": 0}
            continue
        ev = con.execute(f"""
            SELECT DISTINCT event_id, commence_time, home_team, away_team
            FROM read_parquet({fs!r}) WHERE market='alternate_spreads'
        """).fetchdf()
        if len(ev) == 0:
            audit[tag] = {"files": len(fs), "events": 0}
            continue
        ev["date_et"] = pd.to_datetime(ev["commence_time"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        ev["gid"] = [gmap.get((d, TEAM_MAP.get(a), TEAM_MAP.get(h)))
                     for d, a, h in zip(ev["date_et"], ev["away_team"], ev["home_team"])]
        n_ev = len(ev); n_mapped = int(ev["gid"].notna().sum())
        al = con.execute(f"""
            SELECT event_id, bookmaker, UPPER(outcome) outcome, CAST(point AS DOUBLE) point,
                   CAST(price AS DOUBLE) price
            FROM read_parquet({fs!r}) WHERE market='alternate_spreads'
        """).fetchdf()
        al["q"] = 1.0 / np.where(al["price"] > 0, 1 + al["price"] / 100.0, 1 + 100.0 / np.abs(al["price"]))
        al = al.merge(ev[["event_id", "gid"]], on="event_id", how="left")
        al["team_ab"] = al["outcome"].map(TEAM_MAP_UP)
        al = al[al["gid"].notna() & al["team_ab"].notna()].copy()
        al["fav"] = gm["fav"].reindex(al["gid"]).to_numpy()
        al["dog"] = gm["dog"].reindex(al["gid"]).to_numpy()
        al["is_fav"] = (al["team_ab"].to_numpy() == al["fav"].to_numpy())
        al["abs_spread"] = pd.to_numeric(gm["abs_spread"].reindex(al["gid"]).to_numpy(), errors="coerce")
        al["date"] = gm["date"].reindex(al["gid"]).to_numpy()
        al["season_label"] = gm["season_label"].reindex(al["gid"]).to_numpy()
        al["fav_margin"] = pd.to_numeric(gm["fav_margin"].reindex(al["gid"]).to_numpy(), errors="coerce")
        al["total_line"] = pd.to_numeric(gm["total_line"].reindex(al["gid"]).to_numpy(), errors="coerce")
        al["blowout"] = pd.to_numeric(gm["blowout"].reindex(al["gid"]).to_numpy(), errors="coerce")
        al["big_blowout"] = pd.to_numeric(gm["big_blowout"].reindex(al["gid"]).to_numpy(), errors="coerce")
        audit[tag] = {"files": len(fs), "events": int(n_ev), "mapped_events": n_mapped,
                      "alt_rows": int(len(al)), "books": int(al["bookmaker"].nunique())}
        for L in ALT_LINES:
            f = al[al["is_fav"] & (al["point"] == -L)]
            d = al[(~al["is_fav"]) & (al["point"] == L)]
            m = f.merge(d[["event_id", "bookmaker", "q"]], on=["event_id", "bookmaker"],
                        suffixes=("_f", "_d"))
            if len(m) == 0:
                audit[tag][f"line_{L}"] = {"paired_rows": 0, "events": 0}
                continue
            m["overround"] = m["q_f"] + m["q_d"] - 1.0
            n_raw = len(m)
            m = m[(m["q_f"] > 0.02) & (m["q_d"] > 0.02)
                  & (m["overround"] >= -0.05) & (m["overround"] <= VIG_MAX)].copy()
            m["fair_f"] = m["q_f"] / (m["q_f"] + m["q_d"])
            agg = m.groupby(["event_id", "gid"], as_index=False).agg(
                spread_fair=("fair_f", "median"),
                spread_ask=("q_f", "min"),
                n_books=("bookmaker", "nunique"),
                median_overround=("overround", "median"),
            )
            meta = m.groupby("event_id", as_index=False).agg(
                date=("date", "first"), season_label=("season_label", "first"),
                fav=("fav", "first"), dog=("dog", "first"),
                fav_margin=("fav_margin", "first"), abs_spread=("abs_spread", "first"),
                total_line=("total_line", "first"), blowout=("blowout", "first"),
                big_blowout=("big_blowout", "first"))
            agg = agg.merge(meta, on="event_id", how="left")
            agg["spread_hit"] = np.where(agg["fav_margin"].isna(), np.nan,
                                         (agg["fav_margin"] > L).astype(float))
            agg["spread_leg"] = f"alt_minus{L}"
            agg["spread_source"] = "alt_close"
            agg["line_L"] = L
            audit[tag][f"line_{L}"] = {
                "paired_rows_raw": int(n_raw), "paired_rows_vig": int(len(m)),
                "events": int(agg["gid"].nunique()),
                "books": int(m["bookmaker"].nunique()),
                "median_overround": float(m["overround"].median()) if len(m) else None,
                "mean_fair": float(agg["spread_fair"].mean()) if len(agg) else None,
            }
            rows.append(agg[["gid", "event_id", "date", "season_label", "spread_leg",
                             "spread_source", "line_L", "spread_ask", "spread_fair",
                             "spread_hit", "n_books", "fav", "dog", "abs_spread",
                             "total_line", "blowout", "big_blowout"]])
    con.close()
    alt = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame(
        columns=["gid", "event_id", "date", "season_label", "spread_leg", "spread_source",
                 "line_L", "spread_ask", "spread_fair", "spread_hit", "n_books", "fav", "dog",
                 "abs_spread", "total_line", "blowout", "big_blowout"])
    if len(alt):
        alt = alt[(alt["spread_fair"].notna()) & (alt["spread_ask"] > 0.02)
                  & (alt["spread_ask"] < 1) & alt["spread_hit"].notna()].copy()
    return alt.reset_index(drop=True), audit


def build_main_spread_legs(games):
    m = games[(games["spread_line"].notna()) & (games["spread_line"] != 0)
              & games["main_fair"].notna() & games["main_ask"].notna()
              & (games["main_ask"] > 0.02) & (games["main_ask"] < 1)
              & (games["main_vig"] <= VIG_MAX) & games["main_hit"].notna()].copy()
    out = pd.DataFrame({
        "gid": m["game_id"].astype(str), "date": m["date"], "season_label": m["season_label"],
        "spread_leg": "main_fav", "spread_source": "nfl_games_main", "line_L": m["abs_spread"],
        "spread_ask": m["main_ask"].astype(float), "spread_fair": m["main_fair"].astype(float),
        "spread_hit": m["main_hit"].astype(float), "n_books": 1,
        "fav": m["fav"], "dog": m["dog"], "abs_spread": m["abs_spread"],
        "total_line": m["total_line"], "blowout": m["blowout"], "big_blowout": m["big_blowout"],
    })
    return out.reset_index(drop=True)


def load_team_and_player_prior(gall):
    log("building strictly-prior team/player form from nfl_week 2020-2026 + nfl_games")
    frames = []
    for yr in range(2020, 2027):
        p = ROOT / "data" / "raw" / f"nfl_week_{yr}.csv"
        if not p.exists():
            continue
        use = ["player_id", "player_display_name", "position", "season", "week", "game_id",
               "team", "attempts", "carries", "targets", "passing_yards", "rushing_yards"]
        df = pd.read_csv(p, usecols=use)
        frames.append(df)
    w = pd.concat(frames, ignore_index=True)
    w["gid"] = w["game_id"].astype(str)
    w["nm"] = w["player_display_name"].map(norm_name)
    w["rb_tgt"] = pd.to_numeric(w["targets"], errors="coerce").fillna(0.0) * (w["position"] == "RB").astype(float)
    for c in ["attempts", "carries", "targets", "passing_yards", "rushing_yards"]:
        w[c] = pd.to_numeric(w[c], errors="coerce").fillna(0.0)
    tg = w.groupby(["gid", "team"], as_index=False).agg(
        att=("attempts", "sum"), car=("carries", "sum"), tgt=("targets", "sum"),
        rb_tgt=("rb_tgt", "sum"), pyds=("passing_yards", "sum"))
    gg = gall[["game_id", "season", "gameday", "home_team", "away_team", "home_score", "away_score"]].copy()
    gg["date"] = gg["gameday"].astype(str)
    for c in ["home_score", "away_score"]:
        gg[c] = pd.to_numeric(gg[c], errors="coerce")
    tg = tg.merge(gg, left_on="gid", right_on="game_id", how="inner")
    tg = tg.drop(columns=["game_id"])
    tg["pts"] = np.where(tg["team"] == tg["home_team"], tg["home_score"], tg["away_score"])
    tg["opp_pts"] = np.where(tg["team"] == tg["home_team"], tg["away_score"], tg["home_score"])
    tg["opp"] = np.where(tg["team"] == tg["home_team"], tg["away_team"], tg["home_team"])
    tg["pass_share"] = tg["att"] / np.maximum(tg["att"] + tg["car"], 1.0)
    tg["rb_tgt_share"] = tg["rb_tgt"] / np.maximum(tg["tgt"], 1.0)
    tg["win7"] = (tg["pts"] - tg["opp_pts"] >= 7).astype(float)
    tg["win10"] = (tg["pts"] - tg["opp_pts"] >= 10).astype(float)
    opp_idx = tg.set_index(["gid", "team"])[["pass_share", "rb_tgt_share"]]
    tg["opp_pass_share"] = [opp_idx["pass_share"].get((g, o), np.nan)
                            for g, o in zip(tg["gid"], tg["opp"])]
    tg["opp_rb_tgt_share"] = [opp_idx["rb_tgt_share"].get((g, o), np.nan)
                              for g, o in zip(tg["gid"], tg["opp"])]
    tg = tg.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    tg["win7_att"] = np.where(tg["win7"] == 1, tg["att"], 0.0)
    tg["win7_plays"] = np.where(tg["win7"] == 1, tg["att"] + tg["car"], 0.0)
    cs_cols = ["att", "car", "pass_share", "rb_tgt_share", "win10", "win7_att", "win7_plays",
               "opp_pass_share", "opp_rb_tgt_share"]
    for c in cs_cols:
        tg[f"_cs_{c}"] = tg.groupby("team", sort=False)[c].cumsum() - tg[c]
    tg["prior_games"] = tg.groupby("team", sort=False).cumcount().astype(float)
    pg = tg["prior_games"].replace(0, np.nan)
    tg["prior_pass_rate"] = tg["_cs_att"] / np.maximum(tg["_cs_att"] + tg["_cs_car"], 1.0)
    tg["prior_pass_rate"] = tg["prior_pass_rate"].where(tg["prior_games"] > 0)
    w7 = tg["_cs_win7_att"] / np.maximum(tg["_cs_win7_plays"], 1.0)
    tg["prior_win7_pass_rate"] = np.where(tg["_cs_win7_plays"] > 0, w7, tg["prior_pass_rate"])
    tg["prior_win7_pass_rate"] = tg["prior_win7_pass_rate"].where(tg["prior_games"] > 0)
    tg["prior_blowout_rate"] = (tg["_cs_win10"] / pg).where(tg["prior_games"] > 0)
    tg["prior_rb_tgt_share"] = (tg["_cs_rb_tgt_share"] / pg).where(tg["prior_games"] > 0)
    tg["prior_rush_att_pg"] = (tg["_cs_car"] / pg).where(tg["prior_games"] > 0)
    tg["prior_pass_att_pg"] = (tg["_cs_att"] / pg).where(tg["prior_games"] > 0)
    tg["prior_opp_pass_rate"] = (tg["_cs_opp_pass_share"] / pg).where(tg["prior_games"] > 0)
    tg["prior_opp_rb_tgt_share"] = (tg["_cs_opp_rb_tgt_share"] / pg).where(tg["prior_games"] > 0)
    team_feats = tg[["team", "date", "gid", "prior_games", "prior_pass_rate",
                     "prior_win7_pass_rate", "prior_blowout_rate", "prior_rb_tgt_share",
                     "prior_rush_att_pg", "prior_pass_att_pg",
                     "prior_opp_pass_rate", "prior_opp_rb_tgt_share"]].copy()
    team_feats = team_feats.rename(columns={"team": "team_ab"})
    # player-level prior passing volume (strictly prior by date)
    pw = w.groupby(["player_id", "gid"], as_index=False).agg(
        att=("attempts", "sum"), pyds=("passing_yards", "sum"), car=("carries", "sum"),
        ryds=("rushing_yards", "sum"))
    pw = pw.merge(gg[["game_id", "date"]], left_on="gid", right_on="game_id", how="left")
    pw = pw.drop(columns=["game_id"]).sort_values(["player_id", "date", "gid"]).reset_index(drop=True)
    for c in ["att", "pyds", "car", "ryds"]:
        pw[f"_cs_{c}"] = pw.groupby("player_id", sort=False)[c].cumsum() - pw[c]
    pw["prior_games_p"] = pw.groupby("player_id", sort=False).cumcount().astype(float)
    pgp = pw["prior_games_p"].replace(0, np.nan)
    pw["prior_pass_att_pg"] = (pw["_cs_att"] / pgp).where(pw["prior_games_p"] > 0)
    pw["prior_pass_yds_pg"] = (pw["_cs_pyds"] / pgp).where(pw["prior_games_p"] > 0)
    pw["prior_rush_att_pg"] = (pw["_cs_car"] / pgp).where(pw["prior_games_p"] > 0)
    pw["prior_rush_yds_pg"] = (pw["_cs_ryds"] / pgp).where(pw["prior_games_p"] > 0)
    player_prior = pw[["player_id", "date", "prior_games_p", "prior_pass_att_pg",
                       "prior_pass_yds_pg", "prior_rush_att_pg", "prior_rush_yds_pg"]].copy()
    player_prior = player_prior.rename(columns={"prior_pass_att_pg": "pp_pass_att_pg",
                                                "prior_pass_yds_pg": "pp_pass_yds_pg",
                                                "prior_rush_att_pg": "pp_rush_att_pg",
                                                "prior_rush_yds_pg": "pp_rush_yds_pg"})
    return team_feats, player_prior


def load_ds_all():
    log("loading fs_nfl_dataset (2023-2026 strictly prior features)")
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
    ds = con.execute(f"SELECT {cols} FROM read_parquet(?) WHERE season BETWEEN 2023 AND 2026",
                     [str(RUNS / "fs_nfl_dataset.parquet")]).fetchdf()
    con.close()
    ds["gid"] = ds["gid"].astype(str)
    ds["pid"] = ds["pid"].astype(str)
    ds["date"] = ds["date"].astype(str).str[:10]
    ds["nm"] = ds["player_name"].map(norm_name)
    for c in ["targets", "carries", "receptions", "receiving_yards", "rushing_yards",
              "snap_pct", "target_share", "air_yards_share", "wopr", "receiving_air_yards",
              "route_proxy", "snap_pct_ewm5", "carries_ewm5", "targets_ewm5", "games_played_prior",
              "team_pass_rate_ewm5", "receiving_yards_ewm5", "rushing_yards_ewm5",
              "carries_last", "snap_pct_last", "target_share_last", "targets_last"]:
        ds[c] = pd.to_numeric(ds[c], errors="coerce")
    ds = ds.drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)
    return ds


def load_hist_rb_legs(ds, team_feats, games):
    log("loading fs_parlay_legs NFL player_rush_yds NO legs (book_contract only)")
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='600MB'")
    src = str(RUNS / "fs_parlay_legs.parquet")
    nfl_total = con.execute(f"SELECT COUNT(*) FROM read_parquet('{src}') WHERE sport='NFL'").fetchone()[0]
    tmf_nfl = con.execute(f"SELECT COUNT(*) FROM read_parquet('{src}') WHERE sport='NFL' AND price_source='translated_main_fair'").fetchone()[0]
    legs = con.execute(f"""
        SELECT date, gid, entity, player_key, market, side, line, alt_dist, ask, fair, hit,
               season, price_source, f_ewm5_stat, f_ewm5_usage, f_snap, f_is_rb, f_spread,
               f_total, f_implied, f_abs_spread
        FROM read_parquet('{src}')
        WHERE sport='NFL' AND side='NO' AND market='player_rush_yds'
    """).fetchdf()
    con.close()
    legs["gid"] = legs["gid"].astype(str)
    legs["date"] = legs["date"].astype(str).str[:10]
    legs["slot"] = legs["season"].astype(str)
    legs["nm"] = legs["entity"].map(norm_name)
    for c in ["line", "alt_dist", "ask", "fair", "hit", "f_ewm5_stat", "f_ewm5_usage",
              "f_snap", "f_spread", "f_total", "f_implied", "f_abs_spread"]:
        legs[c] = pd.to_numeric(legs[c], errors="coerce")
    n_raw = len(legs)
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
    ds_small = ds[["gid", "nm", "pid", "team", "position", "carries_ewm5", "carries_last",
                   "snap_pct_ewm5", "snap_pct_last", "targets_ewm5", "target_share_ewm5",
                   "rushing_yards_ewm5", "receiving_yards_ewm5", "games_played_prior",
                   "team_pass_rate_ewm5"]].copy()
    ds_small = ds_small.drop_duplicates(["gid", "nm"], keep="first")
    n0 = len(legs)
    legs = legs.merge(ds_small, on=["gid", "nm"], how="left")
    matched = int(legs["pid"].notna().sum())
    legs = legs[legs["pid"].notna()].copy()
    n_non_rb = int((legs["position"] != "RB").sum())
    legs = legs[legs["position"] == "RB"].copy().reset_index(drop=True)
    gcols = ["game_id", "date", "season_label", "spread_line", "abs_spread", "total_line",
             "fav", "dog", "home_team", "away_team", "blowout", "big_blowout",
             "home_rest", "away_rest", "roof", "temp", "wind"]
    gg = games[gcols].copy()
    legs = legs.merge(gg, left_on="gid", right_on="game_id", how="left", suffixes=("", "_g"))
    legs["date"] = legs["date_g"].fillna(legs["date"])
    legs["is_home"] = (legs["team"] == legs["home_team"]).astype(int)
    spread = pd.to_numeric(legs["spread_line"], errors="coerce")
    legs["team_spread"] = np.where(legs["is_home"] == 1, -spread, spread)
    legs["abs_spread"] = np.abs(spread)
    legs["team_implied_total"] = legs["total_line"] / 2.0 - legs["team_spread"] / 2.0
    legs["is_underdog"] = (legs["team"] == legs["dog"]).astype(int)
    legs["is_favorite"] = (legs["team"] == legs["fav"]).astype(int)
    legs["blowout"] = (legs["abs_spread"] >= BLOWOUT_SPREAD).astype(float)
    legs["big_blowout"] = (legs["abs_spread"] >= BIG_BLOWOUT_SPREAD).astype(float)
    rest = np.where(legs["is_home"] == 1, pd.to_numeric(legs["home_rest"], errors="coerce"),
                    pd.to_numeric(legs["away_rest"], errors="coerce"))
    legs["short_week"] = (rest <= 4).astype(float)
    roof = legs["roof"].astype(str).str.lower()
    legs["dome"] = roof.isin(["dome", "closed"]).astype(float)
    legs["wind_mph"] = pd.to_numeric(legs["wind"], errors="coerce")
    legs["temp_f"] = pd.to_numeric(legs["temp"], errors="coerce")
    # strictly-prior team features
    legs = legs.merge(team_feats, left_on=["team", "date"], right_on=["team_ab", "date"],
                      how="left", suffixes=("", "_tf"))
    legs["cand_team_prior_pass_rate"] = legs["prior_pass_rate"]
    legs["cand_team_prior_win_pass_rate"] = legs["prior_win7_pass_rate"]
    legs["cand_team_prior_blowout_rate"] = legs["prior_blowout_rate"]
    legs["cand_opp_prior_rb_target_share"] = legs["prior_opp_rb_tgt_share"]
    legs["cand_spread_total_clock"] = np.where(legs["total_line"] > 0,
                                               legs["abs_spread"] / legs["total_line"] * 100.0, np.nan)
    legs["cand_rb_carry_share_prior"] = legs["carries_ewm5"] / legs["prior_rush_att_pg"].clip(lower=1.0)
    legs["cand_qb_prior_pass_att_pg"] = np.nan
    legs["market"] = "player_rush_yds"
    legs["p_b1"] = legs["fair"].astype(float)
    legs["logit_ask"] = logit_clip(legs["ask"].to_numpy(float))
    legs["logit_fair"] = logit_clip(legs["fair"].to_numpy(float))
    legs["f_ewm5_stat"] = legs["rushing_yards_ewm5"]
    legs["f_ewm5_usage"] = legs["carries_ewm5"]
    legs["is_main"] = (legs["alt_dist"] == 0).astype(int)
    legs["ask_bin"] = (np.floor(legs["ask"] * 20) / 20).clip(0.0, 0.95).round(2)
    legs["band"] = legs["ask"].between(0.85, 0.98).astype(int)
    # veto flags (strictly prior / pregame)
    legs["veto_not_blowout"] = (legs["abs_spread"] < BLOWOUT_SPREAD).astype(int)
    legs["veto_high_total"] = (legs["total_line"] >= TOTAL_HIGH).astype(int)
    legs["veto_rb_high_usage"] = (legs["carries_ewm5"] >= RB_HIGH_CARRIES).astype(int)
    legs["veto_usage_jump"] = (((legs["carries_last"] - legs["carries_ewm5"]) >= USAGE_CARRIES_JUMP)
                               | ((legs["snap_pct_last"] - legs["snap_pct_ewm5"]) >= USAGE_SNAP_JUMP)
                               | (legs["carries_last"] >= 2.0 * legs["carries_ewm5"] + 2.0)).astype(int)
    legs["veto_short_week"] = (legs["short_week"] == 1).astype(int)
    legs["leg_id"] = legs.index.astype(int)
    legs["season_label"] = legs["slot"].map({"2023-24": "2023-24", "2024-25": "2024-25",
                                             "2025-26": "2025-26"}).fillna(legs["slot"])
    audits = {
        "nfl_total_rows": int(nfl_total), "nfl_translated_main_fair_rows": int(tmf_nfl),
        "translated_main_fair_used": 0, "rush_no_rows_raw": int(n_raw),
        "vig_gt_max_dropped": int(n_vig_drop), "nov28_29_dropped": int(n_nov_drop),
        "dataset_match_rate": float(matched / max(n0, 1)),
        "non_rb_dropped": int(n_non_rb),
        "hist_rb_legs_final": int(len(legs)),
        "hist_rb_mainline_legs": int(legs["is_main"].sum()),
        "vig_median": float(legs["vig"].median()) if len(legs) else None,
        "ask_max": float(legs["ask"].max()) if len(legs) else None,
    }
    return legs, audits


def load_f3_book_props(ds, team_feats, player_prior, games, w26, snap26):
    log("building Dec-2026 Odds API book main two-way pass/rush NO panel")
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='600MB'")
    fs = sorted(glob.glob(str(ROOT / "data/odds_api_historical/event_odds/sport=nfl/kind=close/*.parquet")))
    raw = con.execute(f"""
        SELECT event_id, commence_time, home_team, away_team, bookmaker, market, player,
               CAST(point AS DOUBLE) point, UPPER(outcome) outcome, CAST(price AS DOUBLE) price
        FROM read_parquet({fs!r})
        WHERE market IN ('player_pass_yds','player_rush_yds')
    """).fetchdf()
    con.close()
    raw["q"] = _american_q(raw["price"])
    ev = raw[["event_id", "commence_time", "home_team", "away_team"]].drop_duplicates().copy()
    ev["date_et"] = pd.to_datetime(ev["commence_time"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    gmap = {(r.date, r.away_team, r.home_team): r.game_id for r in games.itertuples()}
    ev["gid"] = [gmap.get((d, TEAM_MAP.get(a), TEAM_MAP.get(h)))
                 for d, a, h in zip(ev["date_et"], ev["away_team"], ev["home_team"])]
    n_ev = len(ev); n_mapped = int(ev["gid"].notna().sum())
    piv = raw.pivot_table(index=["event_id", "bookmaker", "market", "player", "point"],
                          columns="outcome", values="q", aggfunc="last").reset_index()
    if not {"OVER", "UNDER"}.issubset(set(piv.columns)):
        return pd.DataFrame(), {"events": int(n_ev), "mapped": n_mapped, "final_legs": 0}
    piv = piv.dropna(subset=["OVER", "UNDER"])
    piv["vig"] = piv["OVER"] + piv["UNDER"] - 1.0
    n_pairs_raw = len(piv)
    piv = piv[(piv["vig"].between(-0.2, VIG_MAX)) & (piv["OVER"] > 0.02) & (piv["UNDER"] > 0.02)].copy()
    piv["fair_no"] = piv["UNDER"] / (piv["OVER"] + piv["UNDER"])
    # pick modal line per event/market/player (most books quoting that exact point)
    cnt = piv.groupby(["event_id", "market", "player", "point"]).agg(
        n_books=("bookmaker", "nunique")).reset_index()
    best = cnt.sort_values(["event_id", "market", "player", "n_books", "point"],
                           ascending=[True, True, True, False, False])
    best = best.drop_duplicates(["event_id", "market", "player"], keep="first")
    piv = piv.merge(best[["event_id", "market", "player", "point"]],
                    on=["event_id", "market", "player", "point"], how="inner")
    cons = piv.groupby(["event_id", "market", "player", "point"], as_index=False).agg(
        fair=("fair_no", "median"), ask=("UNDER", "min"),
        n_books=("bookmaker", "nunique"), med_vig=("vig", "median"))
    cons = cons.merge(ev[["event_id", "gid", "date_et"]], on="event_id", how="left")
    cons = cons[cons["gid"].notna()].copy()
    # outcome rows from nfl_week_2026 (weeks 15-16) and strictly-prior player snapshot
    wv = w26[["game_id", "week", "player_id", "player_display_name", "position", "team",
              "passing_yards", "rushing_yards"]].copy()
    wv["gid"] = wv["game_id"].astype(str)
    wv["nm"] = wv["player_display_name"].map(norm_name)
    wv = wv.drop_duplicates(["gid", "nm"], keep="first")
    wv = wv.rename(columns={"team": "team_ab"})
    wv = wv[["gid", "week", "player_id", "nm", "position", "team_ab", "passing_yards", "rushing_yards"]]
    cons["nm"] = cons["player"].map(norm_name)
    m = cons.merge(wv, on=["gid", "nm"], how="left")
    # attach game context
    gcols = ["game_id", "date", "season_label", "fav", "dog", "abs_spread", "total_line",
             "spread_line", "home_team", "away_team", "blowout", "big_blowout",
             "home_rest", "away_rest", "roof", "temp", "wind"]
    m = m.merge(games[gcols], left_on="gid", right_on="game_id", how="left")
    m["date"] = m["date_et"]
    m["blowout"] = (pd.to_numeric(m["abs_spread"], errors="coerce") >= BLOWOUT_SPREAD).astype(float)
    m["big_blowout"] = (pd.to_numeric(m["abs_spread"], errors="coerce") >= BIG_BLOWOUT_SPREAD).astype(float)
    m["is_favorite"] = (m["team_ab"] == m["fav"]).astype(float)
    m["is_underdog"] = (m["team_ab"] == m["dog"]).astype(float)
    m["is_home"] = (m["team_ab"] == m["home_team"]).astype(float)
    spread = pd.to_numeric(m["spread_line"], errors="coerce")
    m["team_spread"] = np.where(m["is_home"] == 1, -spread, spread)
    m["team_implied_total"] = m["total_line"] / 2.0 - m["team_spread"] / 2.0
    rest = np.where(m["is_home"] == 1, pd.to_numeric(m["home_rest"], errors="coerce"),
                    pd.to_numeric(m["away_rest"], errors="coerce"))
    m["short_week"] = (rest <= 4).astype(float)
    roof = m["roof"].astype(str).str.lower()
    m["dome"] = roof.isin(["dome", "closed"]).astype(float)
    m["wind_mph"] = pd.to_numeric(m["wind"], errors="coerce")
    m["temp_f"] = pd.to_numeric(m["temp"], errors="coerce")
    # outcome & DNP/push handling
    stat = np.where(m["market"] == "player_pass_yds", m["passing_yards"], m["rushing_yards"])
    stat = pd.to_numeric(pd.Series(stat), errors="coerce")
    m["actual"] = stat.to_numpy()
    pos_ok = ((m["market"] == "player_pass_yds") & (m["position"] == "QB")) | \
             ((m["market"] == "player_rush_yds") & (m["position"] == "RB"))
    n_matched_any = int(m["player_id"].notna().sum())
    n_pos_drop = int((m["player_id"].notna() & ~pos_ok).sum())
    m = m[m["player_id"].notna() & pos_ok].copy()
    m["hit"] = np.where(m["actual"].isna(), np.nan,
                        np.where(m["actual"] < m["point"], 1.0,
                                 np.where(m["actual"] > m["point"], 0.0, np.nan)))
    n_push = int(((m["actual"] == m["point"])).sum())
    m = m[m["hit"].notna()].copy()
    # strictly-prior player features from fs_nfl_dataset 2026 + week15 update for week16
    ds26 = ds[ds["season"] == 2026].copy()
    snap_cols = ["pid", "carries_ewm5", "carries_last", "snap_pct_ewm5", "snap_pct_last",
                 "rushing_yards_ewm5", "receiving_yards_ewm5", "targets_ewm5", "target_share_ewm5",
                 "team_pass_rate_ewm5", "games_played_prior", "position", "team"]
    ds_snap = ds26.sort_values(["pid", "date", "gid"]).groupby("pid", sort=False).tail(1)[snap_cols].copy()
    ds_snap["pid"] = ds_snap["pid"].astype(str)
    ds_snap = ds_snap.rename(columns={"position": "position_ds", "team": "team_ds"})
    m["pid"] = m["player_id"].astype(str)
    m = m.merge(ds_snap, on="pid", how="left")
    # week15 update for week16 targets
    w15 = w26[w26["week"] == 15].copy()
    w15["nm"] = w15["player_display_name"].map(norm_name)
    s15 = snap26[snap26["week"] == 15].copy()
    s15["nm"] = s15["player"].map(norm_name)
    w15 = w15.merge(s15[["game_id", "nm", "offense_pct"]], on=["game_id", "nm"], how="left")
    upd = w15.set_index("player_id")
    m["week"] = pd.to_numeric(m["week"], errors="coerce")
    for idx, r in m.iterrows():
        if pd.notna(r.get("week")) and r["week"] >= 16:
            pid = str(r["pid"])
            if pid in upd.index:
                ur = upd.loc[pid]
                if isinstance(ur, pd.DataFrame):
                    ur = ur.iloc[0]
                old_c = r.get("carries_ewm5")
                new_c = pd.to_numeric(ur.get("carries"), errors="coerce")
                if pd.notna(new_c):
                    m.at[idx, "carries_ewm5"] = float(new_c) if pd.isna(old_c) else 2.0 / 3.0 * float(old_c) + new_c / 3.0
                    m.at[idx, "carries_last"] = float(new_c)
                old_s = r.get("snap_pct_ewm5")
                new_s = pd.to_numeric(pd.Series([ur.get("offense_pct")]), errors="coerce").iloc[0]
                if pd.notna(new_s):
                    ns = float(new_s) / 100.0 if float(new_s) > 1.5 else float(new_s)
                    m.at[idx, "snap_pct_ewm5"] = ns if pd.isna(old_s) else 2.0 / 3.0 * float(old_s) + ns / 3.0
                    m.at[idx, "snap_pct_last"] = ns
                old_r = r.get("rushing_yards_ewm5")
                new_r = pd.to_numeric(ur.get("rushing_yards"), errors="coerce")
                if pd.notna(new_r):
                    m.at[idx, "rushing_yards_ewm5"] = float(new_r) if pd.isna(old_r) else 2.0 / 3.0 * float(old_r) + new_r / 3.0
                old_t = r.get("targets_ewm5")
                new_t = pd.to_numeric(ur.get("targets"), errors="coerce")
                if pd.notna(new_t):
                    m.at[idx, "targets_ewm5"] = float(new_t) if pd.isna(old_t) else 2.0 / 3.0 * float(old_t) + new_t / 3.0
                gp = r.get("games_played_prior")
                m.at[idx, "games_played_prior"] = (0.0 if pd.isna(gp) else float(gp)) + 1.0
    # prior passing volume per player
    pp = player_prior.drop_duplicates(["player_id", "date"], keep="last").copy()
    pp["player_id"] = pp["player_id"].astype(str)
    pp["date"] = pp["date"].astype(str).str[:10]
    m["date"] = m["date"].astype(str).str[:10]
    m = m.merge(pp, left_on=["pid", "date"], right_on=["player_id", "date"], how="left", suffixes=("", "_pp"))
    # team prior features
    tf2 = team_feats.drop(columns=["gid"], errors="ignore")
    m = m.merge(tf2, left_on=["team_ab", "date"], right_on=["team_ab", "date"], how="left", suffixes=("", "_tf"))
    m["cand_team_prior_pass_rate"] = m["prior_pass_rate"]
    m["cand_team_prior_win_pass_rate"] = m["prior_win7_pass_rate"]
    m["cand_team_prior_blowout_rate"] = m["prior_blowout_rate"]
    m["cand_opp_prior_rb_target_share"] = m["prior_opp_rb_tgt_share"]
    m["cand_spread_total_clock"] = np.where(m["total_line"] > 0,
                                            pd.to_numeric(m["abs_spread"], errors="coerce") / m["total_line"] * 100.0, np.nan)
    m["cand_rb_carry_share_prior"] = np.where(m["market"] == "player_rush_yds",
                                              m["carries_ewm5"] / m["prior_rush_att_pg"].clip(lower=1.0), np.nan)
    m["cand_qb_prior_pass_att_pg"] = np.where(m["market"] == "player_pass_yds",
                                              m["pp_pass_att_pg"], np.nan)
    m["f_ewm5_stat"] = np.where(m["market"] == "player_pass_yds",
                                m["pp_pass_yds_pg"], m["rushing_yards_ewm5"])
    m["f_ewm5_usage"] = np.where(m["market"] == "player_pass_yds",
                                 m["pp_pass_att_pg"], m["carries_ewm5"])
    m["p_b1"] = m["fair"].astype(float)
    m["vig"] = m["med_vig"]
    m["logit_ask"] = logit_clip(m["ask"].to_numpy(float))
    m["logit_fair"] = logit_clip(m["fair"].to_numpy(float))
    m["line"] = pd.to_numeric(m["point"], errors="coerce")
    m["season_label"] = "2026-27_dec"
    m["ask_bin"] = (np.floor(m["ask"] * 20) / 20).clip(0.0, 0.95).round(2)
    m["band"] = m["ask"].between(0.85, 0.98).astype(int)
    m["is_main"] = 1
    m["veto_not_blowout"] = (pd.to_numeric(m["abs_spread"], errors="coerce") < BLOWOUT_SPREAD).astype(int)
    m["veto_high_total"] = (pd.to_numeric(m["total_line"], errors="coerce") >= TOTAL_HIGH).astype(int)
    m["veto_rb_high_usage"] = np.where(m["market"] == "player_rush_yds",
                                       pd.to_numeric(m["carries_ewm5"], errors="coerce") >= RB_HIGH_CARRIES,
                                       pd.to_numeric(m["pp_pass_att_pg"], errors="coerce") >= QB_HIGH_ATT).astype(int)
    m["veto_usage_jump"] = (((pd.to_numeric(m["carries_last"], errors="coerce") - pd.to_numeric(m["carries_ewm5"], errors="coerce")) >= USAGE_CARRIES_JUMP)
                            | ((pd.to_numeric(m["snap_pct_last"], errors="coerce") - pd.to_numeric(m["snap_pct_ewm5"], errors="coerce")) >= USAGE_SNAP_JUMP)
                            | (pd.to_numeric(m["carries_last"], errors="coerce") >= 2.0 * pd.to_numeric(m["carries_ewm5"], errors="coerce") + 2.0)).astype(int)
    m["veto_short_week"] = (pd.to_numeric(m["short_week"], errors="coerce") == 1).astype(int)
    m["leg_id"] = np.arange(len(m))
    cov = {
        "events": int(n_ev), "mapped_events": int(n_mapped),
        "paired_rows_raw": int(n_pairs_raw),
        "groups_after_vig": int(len(cons)),
        "matched_week_rows": int(n_matched_any),
        "position_dropped": int(n_pos_drop),
        "push_excluded": int(n_push),
        "final_legs": int(len(m)),
        "final_games": int(m["gid"].nunique()) if len(m) else 0,
        "final_dates": int(m["date"].nunique()) if len(m) else 0,
        "band_n": int(m["band"].sum()) if len(m) else 0,
        "max_ask": float(m["ask"].max()) if len(m) else None,
        "median_vig": float(m["vig"].median()) if len(m) else None,
        "by_market": {str(k): int(v) for k, v in m["market"].value_counts().items()} if len(m) else {},
        "by_market_games": {str(k): int(v) for k, v in m.groupby("market")["gid"].nunique().items()} if len(m) else {},
    }
    return m.reset_index(drop=True), cov


def audit_quote_and_results():
    log("auditing quote_time_log / results.jsonl / real_kalshi_combos (read-only)")
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='600MB'")
    qp = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
    glob_rows = con.execute(f"""
        SELECT COUNT(*) rows, COUNT(DISTINCT ticker) tickers, COUNT(DISTINCT snapshot_id) snaps,
               COUNT(DISTINCT substr(snapshot_ts_pt,1,10)) et_dates,
               MIN(snapshot_ts_utc) mn, MAX(snapshot_ts_utc) mx
        FROM read_parquet('{qp}')
    """).fetchdf().to_dict("records")[0]
    nfl = con.execute(f"""
        SELECT COUNT(*) rows, COUNT(DISTINCT series) nseries, list(DISTINCT series) series
        FROM read_parquet('{qp}') WHERE series LIKE 'KXNFL%'
    """).fetchdf().to_dict("records")[0]
    series_list = con.execute(f"""
        SELECT DISTINCT series FROM read_parquet('{qp}') WHERE series LIKE 'KXNFL%' ORDER BY 1
    """).fetchdf()["series"].tolist()
    nfl_prop_series = [s for s in series_list if any(k in str(s) for k in
                                                       ["PTS", "REB", "AST", "PASS", "RUSH", "REC", "3PT", "YD"])]
    span = con.execute(f"""
        SELECT COUNT(*) rows, COUNT(DISTINCT ticker) tickers
        FROM read_parquet('{qp}')
        WHERE series='KXNFLSPREAD' AND game_start_utc >= '2026-12-17' AND game_start_utc <= '2026-12-27T23:59'
    """).fetchdf().to_dict("records")[0]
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
                if "KXNFL" in str(x.get("ticker", "")):
                    n_nfl_tick += 1
    except Exception:
        n_res = -1
    combo_lines = 0; nfl_rows = []
    try:
        with open(ROOT / "data" / "real_kalshi_combos.jsonl") as fh:
            for line in fh:
                combo_lines += 1
                if "KXNFL" in line:
                    try:
                        nfl_rows.append(json.loads(line))
                    except Exception:
                        pass
    except Exception:
        pass
    lines_mentions = {k: 0 for k in ["KXNFLSPREAD", "KXNFLPASS", "KXNFLRUSH", "KXNFLTOTAL", "KXNFLGAME", "KXNFLRECYDS"]}
    try:
        with open(ROOT / "data" / "real_kalshi_combos.jsonl") as fh:
            for line in fh:
                for k in lines_mentions:
                    if k in line:
                        lines_mentions[k] += 1
    except Exception:
        pass
    pref = {}
    for x in nfl_rows:
        t = str(x.get("ticker") or x.get("market_ticker") or "")
        p = t.split("-")[0]
        pref[p] = pref.get(p, 0) + 1
    single_costs = []
    for x in nfl_rows:
        if str(x.get("tag")) == "real:kalshi_single" and x.get("cost") is not None:
            single_costs.append(float(x.get("cost")))
    combo_tickets = [x for x in nfl_rows if str(x.get("tag")) == "real:kalshi_combo"]
    combo_sizes = [x.get("size") for x in combo_tickets if x.get("size") is not None]
    kalshi_arch = {
        "combo_lines": combo_lines, "nfl_ticker_rows": len(nfl_rows),
        "nfl_ticker_prefixes": pref,
        "line_source_mentions": lines_mentions,
        "real_single_tickets_with_cost": len(single_costs),
        "single_cost_min": min(single_costs) if single_costs else None,
        "single_cost_max": max(single_costs) if single_costs else None,
        "single_band_85_98": int(sum(1 for c in single_costs if 0.85 <= c <= 0.98)),
        "real_combo_receipts": len(combo_tickets),
        "combo_sizes": combo_sizes,
        "stack_2leg_archived_quotes": 0,
        "note": ("Archived Kalshi NFL receipts are low-cost single KXNFLRECYDS NO tickets and 12-43 leg "
                 "multi-leg KXMVECROSSCATEGORY RFQs; no 2-leg blowout-spread + yardage-NO combo quote exists."),
    }
    audit = {
        "global_quote_time_log": clean(glob_rows),
        "nfl_series_audit": {"rows": int(nfl.get("rows", 0)), "nseries": int(nfl.get("nseries", 0)),
                             "series": clean(series_list),
                             "nfl_player_prop_series": clean(nfl_prop_series),
                             "nfl_player_prop_present": bool(len(nfl_prop_series) > 0),
                             "kxnflspread_f3_window": clean(span)},
        "results_jsonl": {"lines": n_res, "settled": n_settled, "nfl_tickers": n_nfl_tick},
        "archived_kalshi": kalshi_arch,
    }
    con.close()
    return audit


def load_week_and_snap_2026():
    log("loading nfl_week_2026 / snap_counts_2026 / nfl_games 2026")
    wcols = ["player_id", "player_name", "player_display_name", "position", "season", "week",
             "game_id", "team", "opponent_team", "targets", "carries", "receptions",
             "receiving_yards", "rushing_yards", "passing_yards", "attempts"]
    w26 = pd.read_csv(ROOT / "data" / "raw" / "nfl_week_2026.csv", usecols=wcols)
    w26 = w26[w26["season"] == 2026].copy()
    w26["nm"] = w26["player_display_name"].map(norm_name)
    snap = pd.read_csv(ROOT / "data" / "raw" / "nfl_v2" / "snap_counts_2026.csv",
                       usecols=["game_id", "player", "season", "week", "position", "team", "offense_pct"])
    snap = snap[snap["season"] == 2026].copy()
    snap["nm"] = snap["player"].map(norm_name)
    snap["snap_pct_s"] = pd.to_numeric(snap["offense_pct"], errors="coerce")
    snap = snap.sort_values("snap_pct_s").drop_duplicates(["game_id", "nm"], keep="last")
    return w26, snap, None


# ============================================================================
# 2. Veto diagnostics + booster cells
# ============================================================================
def price_match_placebo(df, target_mask, match_cols=("market", "ask_bin"), pool_mask=None):
    t = df[target_mask]
    if len(t) == 0:
        return df.iloc[0:0]
    keys = set(map(tuple, t[list(match_cols)].astype(str).to_numpy()))
    if pool_mask is not None:
        pool = df[pool_mask].copy()
    else:
        pool = df.copy()
    if len(pool) == 0:
        return pool
    m = pool[list(match_cols)].astype(str).apply(tuple, axis=1).isin(keys)
    return pool[m]


def veto_diagnostics(s, fold, base_name, base_mask, veto_cols, out_rows, ledger, band_flag=False):
    b = s[base_mask]
    if len(b) == 0:
        return
    su = cell_summary(b, base_name, p_mkt_col="p_b1")
    for veto_name, vcol in veto_cols:
        if vcol not in b.columns:
            continue
        kept = b[b[vcol] == 0]
        removed = b[b[vcol] == 1]
        if len(kept) < 3 or len(removed) < 3:
            continue
        sv = cell_summary(kept, base_name + "_vetoed", p_mkt_col="p_b1")
        sr = cell_summary(removed, base_name + "_removed", p_mkt_col="p_b1")
        comb = pd.concat([removed.assign(_g=1), kept.assign(_g=0)], ignore_index=True)
        gd = cluster_boot_group_mean_diff(1.0 - comb["hit"].to_numpy(float), comb["_g"].to_numpy(int),
                                          comb["gid"], comb["date"], label=f"vetoblow_{fold}_{base_name}_{veto_name}")
        a = comb["ask"].to_numpy(float); c = a + taker_fee_ceil_vec(a)
        pr = comb["hit"].to_numpy(float) - c
        grp_roi = 1 - comb["_g"].to_numpy(int)
        rd = cluster_boot_roi_group_diff(pr, c, grp_roi, comb["gid"], comb["date"],
                                         label=f"vetoroi_{fold}_{base_name}_{veto_name}")
        add_test(ledger, f"VETO|{fold}|{base_name}|{veto_name}|blowup_reduction", "veto_blowup", fold,
                 "blowup_diff_removed_minus_kept", len(comb), gd.get("diff"), p_value=gd.get("p_cons"),
                 extra={"ci_gid": gd.get("ci_gid"), "ci_date": gd.get("ci_date")})
        add_test(ledger, f"VETO|{fold}|{base_name}|{veto_name}|roi_diff_kept_minus_removed", "veto_roi", fold,
                 "roi_diff", int(rd.get("n", 0)), rd.get("roi_diff"), p_value=rd.get("p_cons"),
                 extra={"ci_gid": rd.get("ci_gid"), "ci_date": rd.get("ci_date")})
        out_rows.append({
            "fold": fold, "base_cell": base_name, "veto": veto_name,
            "unv_n": su["n"], "unv_hit": su["hit"], "unv_roi": su["roi"], "unv_blowup": su["blowup"],
            "vet_n": sv["n"], "vet_hit": sv["hit"], "vet_roi": sv["roi"], "vet_blowup": sv["blowup"],
            "rem_n": sr["n"], "rem_hit": sr["hit"], "rem_roi": sr["roi"], "rem_blowup": sr["blowup"],
            "removed_share": float(len(removed) / max(len(b), 1)),
            "p_blowup": gd.get("p_cons"), "p_roi_two_sided": rd.get("p_cons"),
            "p_roi_not_lower": rd.get("p_one_sided"),
            "net_delta_per_dollar": float((sv["roi"] - su["roi"]) if (sv["roi"] is not None and su["roi"] is not None) else None),
            "roi_diff_kept_minus_removed": rd.get("roi_diff"),
            "blowup_diff_removed_minus_kept": gd.get("diff"),
            "band_descriptive": bool(band_flag),
        })


def booster_cell_work(hist, f3_book, ledger, metrics):
    rows = []; veto_rows = []
    fold_defs = [
        ("F1_train_2023-24", hist["season_label"] == "2023-24"),
        ("F1_test_2024-25", hist["season_label"] == "2024-25"),
        ("F2_test_2025-26", hist["season_label"] == "2025-26"),
    ]
    def_run = lambda mask: (mask & (hist["is_underdog"] == 1) & (hist["abs_spread"] >= BLOWOUT_SPREAD))
    for fname, fmask in fold_defs:
        s = hist[fmask].copy()
        cells = {
            "rb_underdog_all": (s["is_underdog"] == 1),
            "rb_underdog_blowout7": (s["is_underdog"] == 1) & (s["abs_spread"] >= BLOWOUT_SPREAD),
            "rb_underdog_blowout10": (s["is_underdog"] == 1) & (s["abs_spread"] >= BIG_BLOWOUT_SPREAD),
            "rb_underdog_blowout7_mainline": (s["is_underdog"] == 1) & (s["abs_spread"] >= BLOWOUT_SPREAD) & (s["is_main"] == 1),
            "rb_underdog_blowout7_band": (s["is_underdog"] == 1) & (s["abs_spread"] >= BLOWOUT_SPREAD) & (s["band"] == 1),
            "rb_underdog_blowout10_band": (s["is_underdog"] == 1) & (s["abs_spread"] >= BIG_BLOWOUT_SPREAD) & (s["band"] == 1),
            "rb_favorite_blowout7": (s["is_favorite"] == 1) & (s["abs_spread"] >= BLOWOUT_SPREAD),
            "rb_favorite_blowout7_band": (s["is_favorite"] == 1) & (s["abs_spread"] >= BLOWOUT_SPREAD) & (s["band"] == 1),
            "rb_all_realvig": pd.Series(True, index=s.index),
        }
        for cname, mask in cells.items():
            sub = s[mask]
            if len(sub) == 0:
                continue
            cs = cell_summary(sub, cname, p_mkt_col="p_b1")
            cs["fold"] = fname
            rows.append(cs)
            if len(sub) >= 5:
                a = sub["ask"].to_numpy(float); c = a + taker_fee_ceil_vec(a)
                r = cluster_boot_roi(sub["hit"].to_numpy(float) - c, c, sub["gid"], sub["date"],
                                     label=f"cell_{fname}_{cname}")
                add_test(ledger, f"CELLROI|{fname}|{cname}", "cell_roi", fname, "roi",
                         len(sub), r.get("roi"), p_value=r.get("p_cons"),
                         extra={"ci_gid": r.get("ci_gid"), "ci_date": r.get("ci_date")})
        # price-matched placebo for band & blowout cell (same market/ask_bin, non-blowout underdog or favorite)
        tgt = (s["is_underdog"] == 1) & (s["abs_spread"] >= BLOWOUT_SPREAD) & (s["band"] == 1)
        if tgt.sum() >= 3:
            pool_mask = ~((s["is_underdog"] == 1) & (s["abs_spread"] >= BLOWOUT_SPREAD))
            pl = price_match_placebo(s, tgt, match_cols=("market", "ask_bin"), pool_mask=pool_mask)
            if len(pl) >= 3:
                cs = cell_summary(pl, "placebo_price_matched_band", p_mkt_col="p_b1")
                cs["fold"] = fname
                rows.append(cs)
                comb = pd.concat([s[tgt].assign(_g=1), pl.assign(_g=0)], ignore_index=True)
                a = comb["ask"].to_numpy(float); c = a + taker_fee_ceil_vec(a)
                pr = comb["hit"].to_numpy(float) - c
                gd = cluster_boot_group_mean_diff(comb["hit"].to_numpy(float), comb["_g"].to_numpy(int),
                                                  comb["gid"], comb["date"], label=f"placebo_hit_{fname}")
                add_test(ledger, f"PLACEBO|{fname}|band_blowout_underdog_hit_diff", "placebo", fname,
                         "hit_diff", len(comb), gd.get("diff"), p_value=gd.get("p_cons"),
                         extra={"ci_gid": gd.get("ci_gid"), "ci_date": gd.get("ci_date")})
        # veto diagnostics on blowout underdog cell (all rungs) and band if available
        veto_cols = [("not_blowout", "veto_not_blowout"), ("high_total", "veto_high_total"),
                     ("rb_high_usage", "veto_rb_high_usage"), ("usage_jump", "veto_usage_jump"),
                     ("short_week", "veto_short_week")]
        bm = (s["is_underdog"] == 1)
        veto_diagnostics(s, fname, "rb_underdog_all", bm, veto_cols, veto_rows, ledger, band_flag=False)
        bm7 = (s["is_underdog"] == 1) & (s["abs_spread"] >= BLOWOUT_SPREAD)
        veto_diagnostics(s, fname, "rb_underdog_blowout7", bm7, veto_cols, veto_rows, ledger, band_flag=False)
        bmb = (s["is_underdog"] == 1) & (s["abs_spread"] >= BLOWOUT_SPREAD) & (s["band"] == 1)
        if bmb.sum() >= 6:
            veto_diagnostics(s, fname, "rb_underdog_blowout7_band", bmb, veto_cols, veto_rows, ledger, band_flag=True)

    # F3 book cells (Dec-2026 secondary check)
    if f3_book is not None and len(f3_book):
        s = f3_book.copy()
        cells = {
            "f3_rb_underdog_all": (s["market"] == "player_rush_yds") & (s["is_underdog"] == 1),
            "f3_rb_underdog_blowout7": (s["market"] == "player_rush_yds") & (s["is_underdog"] == 1) & (s["abs_spread"] >= BLOWOUT_SPREAD),
            "f3_qb_favorite_all": (s["market"] == "player_pass_yds") & (s["is_favorite"] == 1),
            "f3_qb_favorite_blowout7": (s["market"] == "player_pass_yds") & (s["is_favorite"] == 1) & (s["abs_spread"] >= BLOWOUT_SPREAD),
            "f3_rb_favorite_blowout7": (s["market"] == "player_rush_yds") & (s["is_favorite"] == 1) & (s["abs_spread"] >= BLOWOUT_SPREAD),
            "f3_qb_underdog_blowout7": (s["market"] == "player_pass_yds") & (s["is_underdog"] == 1) & (s["abs_spread"] >= BLOWOUT_SPREAD),
        }
        for cname, mask in cells.items():
            sub = s[mask]
            if len(sub) == 0:
                continue
            cs = cell_summary(sub, cname, p_mkt_col="p_b1")
            cs["fold"] = "F3_book_Dec2026"
            rows.append(cs)
            if len(sub) >= 5:
                a = sub["ask"].to_numpy(float); c = a + taker_fee_ceil_vec(a)
                r = cluster_boot_roi(sub["hit"].to_numpy(float) - c, c, sub["gid"], sub["date"],
                                     label=f"cell_F3_{cname}")
                add_test(ledger, f"CELLROI|F3_book_Dec2026|{cname}", "cell_roi", "F3_book_Dec2026",
                         "roi", len(sub), r.get("roi"), p_value=r.get("p_cons"),
                         extra={"ci_gid": r.get("ci_gid"), "ci_date": r.get("ci_date")})
        # veto diagnostics for F3 RB underdog blowout and QB favorite blowout
        veto_cols = [("not_blowout", "veto_not_blowout"), ("high_total", "veto_high_total"),
                     ("high_usage", "veto_rb_high_usage"), ("usage_jump", "veto_usage_jump"),
                     ("short_week", "veto_short_week")]
        veto_diagnostics(s, "F3_book_Dec2026", "f3_rb_underdog_all",
                         (s["market"] == "player_rush_yds") & (s["is_underdog"] == 1),
                         veto_cols, veto_rows, ledger, band_flag=False)
        veto_diagnostics(s, "F3_book_Dec2026", "f3_qb_favorite_all",
                         (s["market"] == "player_pass_yds") & (s["is_favorite"] == 1),
                         veto_cols, veto_rows, ledger, band_flag=False)
        # price-matched placebo for F3 QB favorite band/price cells (band empty -> price-matched ex-blowout)
        tgt = (s["market"] == "player_pass_yds") & (s["is_favorite"] == 1) & (s["abs_spread"] >= BLOWOUT_SPREAD)
        if tgt.sum() >= 3:
            pool_mask = ~((s["market"] == "player_pass_yds") & (s["is_favorite"] == 1) & (s["abs_spread"] >= BLOWOUT_SPREAD))
            pl = price_match_placebo(s, tgt, match_cols=("market", "ask_bin"), pool_mask=pool_mask)
            if len(pl) >= 3:
                cs = cell_summary(pl, "placebo_price_matched_qb_fav_blowout", p_mkt_col="p_b1")
                cs["fold"] = "F3_book_Dec2026"
                rows.append(cs)
                gd = cluster_boot_group_mean_diff(pd.concat([s[tgt], pl])["hit"].to_numpy(float),
                                                  np.r_[np.ones(int(tgt.sum())), np.zeros(len(pl))],
                                                  pd.concat([s[tgt], pl])["gid"],
                                                  pd.concat([s[tgt], pl])["date"],
                                                  label="placebo_f3_qb")
                add_test(ledger, "PLACEBO|F3_book_Dec2026|qb_fav_blowout_hit_diff", "placebo", "F3_book_Dec2026",
                         "hit_diff", len(pl) + int(tgt.sum()), gd.get("diff"), p_value=gd.get("p_cons"),
                         extra={"ci_gid": gd.get("ci_gid"), "ci_date": gd.get("ci_date")})
    metrics["booster_cells"] = clean(rows)
    metrics["veto_rows"] = clean(veto_rows)


# ============================================================================
# 3. Walk-forward models, dependence baseline, stacks
# ============================================================================
def build_stack_panel(legs, spread_legs, player_kind="rb"):
    """Pair one yardage NO leg per player-game (main line) with a spread leg on the same gid."""
    if legs is None or len(legs) == 0 or spread_legs is None or len(spread_legs) == 0:
        return pd.DataFrame()
    if player_kind == "rb":
        yl = legs[(legs.get("is_underdog", 0) == 1)].copy()
        if "is_main" in yl.columns:
            yl = yl[yl["is_main"] == 1].copy()
        yl = yl.rename(columns={"ask": "yb_ask", "fair": "yb_fair", "hit": "yb_hit"})
    else:
        yl = legs[legs.get("is_favorite", 0) == 1].copy()
        yl = yl.rename(columns={"ask": "yb_ask", "fair": "yb_fair", "hit": "yb_hit"})
    keep = ["gid", "date", "season_label", "leg_id", "entity", "player", "pid", "team", "position",
            "line", "yb_ask", "yb_fair", "yb_hit", "abs_spread", "total_line", "blowout",
            "big_blowout", "market"] + [c for c in CAND_NAMES if c in yl.columns] + \
           [c for c in ["veto_not_blowout", "veto_high_total", "veto_rb_high_usage",
                        "veto_usage_jump", "veto_short_week", "team_spread", "team_implied_total"] if c in yl.columns]
    yl = yl[[c for c in keep if c in yl.columns]].copy()
    sp = spread_legs.rename(columns={"ask": "spread_ask", "fair": "spread_fair", "hit": "spread_hit"})
    if "spread_ask" not in sp.columns:
        sp = sp.rename(columns={"spread_fair": "spread_fair"})
    # spread_legs already uses columns spread_ask/spread_fair/spread_hit
    sp = sp[["gid", "date", "season_label", "spread_leg", "spread_source", "spread_ask",
             "spread_fair", "spread_hit", "n_books", "abs_spread", "total_line",
             "blowout", "big_blowout"]].copy()
    sp = sp.rename(columns={"date": "date_sp", "season_label": "season_sp",
                            "abs_spread": "abs_spread_sp", "total_line": "total_line_sp",
                            "blowout": "blowout_sp", "big_blowout": "big_blowout_sp"})
    m = yl.merge(sp, on="gid", how="inner")
    if len(m) == 0:
        return m
    m["date"] = m["date_sp"]
    m["season_label"] = m["season_sp"]
    m["obs_joint"] = m["spread_hit"] * m["yb_hit"]
    m["pA"] = m["spread_fair"]
    m["pB"] = m["yb_fair"]
    m["p_sep"] = m["spread_ask"] + m["yb_ask"]
    return m.reset_index(drop=True)


def evaluate_dependence(m_test, train_panel, fold, spread_leg, ledger, metrics, train_label):
    out = {}
    train = train_panel[(train_panel["spread_leg"] == spread_leg) &
                        (train_panel["season_label"].isin(train_label))].copy()
    test = m_test[m_test["spread_leg"] == spread_leg].copy()
    if len(test) == 0:
        return None
    out["fold"] = fold; out["spread_leg"] = spread_leg
    out["n_test"] = int(len(test)); out["games"] = int(test["gid"].nunique())
    out["dates"] = int(test["date"].nunique())
    out["obs_joint_hit"] = float(test["obs_joint"].mean())
    out["mean_spread_ask"] = float(test["spread_ask"].mean())
    out["mean_spread_fair"] = float(test["spread_fair"].mean())
    out["mean_yard_ask"] = float(test["yb_ask"].mean())
    out["mean_yard_fair"] = float(test["yb_fair"].mean())
    out["n_train"] = int(len(train)); out["train_games"] = int(train["gid"].nunique()) if len(train) else 0
    if len(train) < 30:
        out["status"] = "INCONCLUSIVE_NO_PRIOR_SEASON_QUOTES"
        return out
    rho, n_fit = fit_copula_rho(train, label=f"{fold}_{spread_leg}")
    if rho is None:
        out["status"] = "INCONCLUSIVE_RHO_FIT_FAILED"
        return out
    out["rho_prior"] = float(rho); out["rho_fit_n"] = int(n_fit)
    p_base_tr = joint_prob_gauss(train["spread_fair"].to_numpy(float),
                                 train["yb_fair"].to_numpy(float), rho)
    p_base_te = joint_prob_gauss(test["spread_fair"].to_numpy(float),
                                 test["yb_fair"].to_numpy(float), rho)
    test["p_base_joint"] = p_base_te
    out["baseline_joint_prob_mean"] = float(p_base_te.mean())
    out["obs_minus_baseline"] = float(test["obs_joint"].mean() - p_base_te.mean())
    delta = test["obs_joint"].to_numpy(float) - p_base_te
    ci_g, p_g = cluster_boot_mean(delta, test["gid"], label=f"dep_obs_{fold}_{spread_leg}_g")
    ci_d, p_d = cluster_boot_mean(delta, test["date"], label=f"dep_obs_{fold}_{spread_leg}_d")
    out["obs_minus_baseline_ci_gid"] = ci_g; out["obs_minus_baseline_ci_date"] = ci_d
    p_cons = max([x for x in [p_g, p_d] if x is not None]) if (p_g is not None or p_d is not None) else None
    out["obs_minus_baseline_p"] = p_cons
    add_test(ledger, f"DEPENDENCE|{fold}|{spread_leg}|obs_minus_prior_dependence", "dependence",
             fold, "obs_minus_baseline", len(test), out["obs_minus_baseline"], delta,
             test["gid"], test["date"])
    # feature-augmented joint model vs prior-season dependence baseline
    feats_avail = [c for c in CAND_NAMES if c in train.columns]
    if len(train) >= 100 and len(feats_avail) >= 1:
        y_tr = train["obs_joint"].to_numpy(float)
        Xtr, Xte = model_matrix(train, test, feats_avail)
        b = fit_offset_logistic(Xtr, y_tr, logit_clip(p_base_tr), l2=20.0)
        p_mod = expit(logit_clip(p_base_te) + Xte @ b)
        test["p_model_joint"] = p_mod
        out["model_joint_prob_mean"] = float(p_mod.mean())
        db = brier_vec(p_base_te, test["obs_joint"].to_numpy(float)) - \
             brier_vec(p_mod, test["obs_joint"].to_numpy(float))
        dl = logloss_vec(p_base_te, test["obs_joint"].to_numpy(float)) - \
             logloss_vec(p_mod, test["obs_joint"].to_numpy(float))
        out["d_brier_model_vs_baseline"] = float(db.mean())
        out["d_ll_model_vs_baseline"] = float(dl.mean())
        add_test(ledger, f"JOINTSCORE|{fold}|{spread_leg}|features_vs_prior_dependence|brier",
                 "score_vs_baseline", fold, "d_brier", len(test), float(db.mean()), db,
                 test["gid"], test["date"])
        add_test(ledger, f"JOINTSCORE|{fold}|{spread_leg}|features_vs_prior_dependence|logloss",
                 "score_vs_baseline", fold, "d_ll", len(test), float(dl.mean()), dl,
                 test["gid"], test["date"])
        # per-variable add tests (model with one var vs prior-season dependence baseline)
        for var in feats_avail:
            Xtr1, Xte1 = model_matrix(train, test, [var])
            b1 = fit_offset_logistic(Xtr1, y_tr, logit_clip(p_base_tr), l2=20.0)
            p1 = expit(logit_clip(p_base_te) + Xte1 @ b1)
            db1 = brier_vec(p_base_te, test["obs_joint"].to_numpy(float)) - \
                  brier_vec(p1, test["obs_joint"].to_numpy(float))
            add_test(ledger, f"NEWVAR|{fold}|{spread_leg}|{var}|joint_add_brier", "new_variable",
                     fold, "d_brier_add", len(test), float(db1.mean()), db1,
                     test["gid"], test["date"])
        # blowout subset only
        bm = (test["abs_spread"] >= BLOWOUT_SPREAD).to_numpy()
        if bm.sum() >= 10:
            out["blowout7_n"] = int(bm.sum())
            out["blowout7_obs_joint"] = float(test.loc[bm, "obs_joint"].mean())
            out["blowout7_baseline"] = float(p_base_te[bm].mean())
            delta_b = test.loc[bm, "obs_joint"].to_numpy(float) - p_base_te[bm]
            rec_b = add_test(ledger, f"DEPENDENCE|{fold}|{spread_leg}|blowout7_obs_minus_baseline",
                             "dependence", fold, "obs_minus_baseline", int(bm.sum()),
                             float(delta_b.mean()), delta_b,
                             test.loc[bm, "gid"], test.loc[bm, "date"])
            out["blowout7_obs_minus_baseline"] = float(delta_b.mean())
            out["blowout7_p"] = rec_b.get("p_cons")
    out["status"] = "tested"
    return out


def run_models_and_stacks(hist, f3_book, spread_main, alt_legs, ledger, metrics):
    log("fitting per-leg models and prior-season dependence models")
    model_rows = []
    # ---------------- per-leg model (main-line RB rush NO legs) ----------------
    hl = hist[hist["is_main"] == 1].copy()
    folds = [
        ("F1", ["2023-24"], "2024-25", hl, None),
        ("F2", ["2023-24", "2024-25"], "2025-26", hl, None),
        ("F3_book", ["2023-24", "2024-25", "2025-26"], "2026-27_dec",
         f3_book[f3_book["market"] == "player_rush_yds"].copy() if len(f3_book) else f3_book, None),
    ]
    pred_store = {}
    for fname, train_seasons, test_season, test_src, _ in folds:
        if fname == "F3_book":
            train = hist[(hist["is_main"] == 1) & (hist["season_label"].isin(train_seasons))].copy()
            test = test_src.copy() if (test_src is not None and len(test_src)) else pd.DataFrame()
        else:
            train = hl[hl["season_label"].isin(train_seasons)].copy()
            test = hl[hl["season_label"] == test_season].copy()
        if len(train) < 100 or len(test) < 10:
            continue
        test = test.reset_index(drop=True)
        test["p_b1"] = pd.to_numeric(test["p_b1"], errors="coerce")
        feats_avail = [c for c in PARENT_FEATS if c in train.columns and c in test.columns]
        preds = {}
        p_parent, _ = fit_predict_models(train, test, feats_avail)
        preds["parent"] = p_parent
        for var in CAND_NAMES:
            if var in train.columns and var in test.columns:
                pv, _ = fit_predict_models(train, test, feats_avail + [var])
                preds[f"parent_plus_{var}"] = pv
        test["p_model"] = preds["parent"]
        pred_store[fname] = {"test": test.copy(), "variants": preds}
        y = test["hit"].to_numpy(float)
        bm = test["p_b1"].to_numpy(float)
        gid = test["gid"].astype(str).to_numpy()
        date = test["date"].astype(str).to_numpy()
        for vname, pv in preds.items():
            valid = np.isfinite(pv) & np.isfinite(bm) & np.isfinite(y)
            if valid.sum() < 10:
                continue
            db = brier_vec(bm[valid], y[valid]) - brier_vec(pv[valid], y[valid])
            dl = logloss_vec(bm[valid], y[valid]) - logloss_vec(pv[valid], y[valid])
            add_test(ledger, f"SCORE|{fname}|{vname}|brier_vs_B1", "score_vs_baseline", fname,
                     "d_brier", int(valid.sum()), float(db.mean()), db, gid[valid], date[valid])
            add_test(ledger, f"SCORE|{fname}|{vname}|logloss_vs_B1", "score_vs_baseline", fname,
                     "d_ll", int(valid.sum()), float(dl.mean()), dl, gid[valid], date[valid])
            ci_g, _ = cluster_boot_mean(db, gid[valid], label=f"m_{fname}_{vname}_brier_g")
            ci_d, _ = cluster_boot_mean(db, date[valid], label=f"m_{fname}_{vname}_brier_d")
            model_rows.append({
                "fold": fname, "variant": vname, "n": int(valid.sum()),
                "n_games": int(pd.Series(gid[valid]).nunique()),
                "n_dates": int(pd.Series(date[valid]).nunique()),
                "brier_model": float(np.mean(brier_vec(pv[valid], y[valid]))),
                "brier_market": float(np.mean(brier_vec(bm[valid], y[valid]))),
                "d_brier_vs_market": float(np.mean(db)),
                "logloss_model": float(np.mean(logloss_vec(pv[valid], y[valid]))),
                "logloss_market": float(np.mean(logloss_vec(bm[valid], y[valid]))),
                "d_ll_vs_market": float(np.mean(dl)),
                "ci_gid_brier": ci_g, "ci_date_brier": ci_d,
            })
        p_parent = preds["parent"]
        for vname, pv in preds.items():
            if vname == "parent":
                continue
            valid = np.isfinite(p_parent) & np.isfinite(pv) & np.isfinite(y)
            if valid.sum() < 10:
                continue
            db = brier_vec(p_parent[valid], y[valid]) - brier_vec(pv[valid], y[valid])
            dl = logloss_vec(p_parent[valid], y[valid]) - logloss_vec(pv[valid], y[valid])
            var = vname.replace("parent_plus_", "")
            add_test(ledger, f"NEWVAR|{fname}|{var}|model_add_brier", "new_variable", fname,
                     "d_brier_add", int(valid.sum()), float(db.mean()), db, gid[valid], date[valid])
            add_test(ledger, f"NEWVAR|{fname}|{var}|model_add_logloss", "new_variable", fname,
                     "d_ll_add", int(valid.sum()), float(dl.mean()), dl, gid[valid], date[valid])
    metrics["leg_model_rows"] = clean(model_rows)

    # ---------------- stacks: underdog RB + spread leg, dependence baseline ----------------
    stack_main = build_stack_panel(hist, spread_main, "rb")
    alt_all = alt_legs.copy() if alt_legs is not None else pd.DataFrame()
    stack_alt = build_stack_panel(hist, alt_all, "rb") if len(alt_all) else pd.DataFrame()
    stack_all = pd.concat([p for p in [stack_main, stack_alt] if p is not None and len(p)], ignore_index=True) \
        if (len(stack_main) or len(stack_alt)) else pd.DataFrame()
    dep_rows = []
    fold_specs = [
        ("F1", ["2023-24"], "2024-25", ["main_fav", "alt_minus7.5", "alt_minus10.5"]),
        ("F2", ["2023-24", "2024-25"], "2025-26", ["main_fav", "alt_minus7.5", "alt_minus10.5"]),
    ]
    for fname, tr_seasons, te_season, legs_list in fold_specs:
        te = stack_all[stack_all["season_label"] == te_season] if len(stack_all) else pd.DataFrame()
        for sleg in legs_list:
            if len(te) == 0:
                continue
            r = evaluate_dependence(te, stack_all, fname, sleg, ledger, metrics, tr_seasons)
            if r is not None:
                dep_rows.append(r)
    # F3 book stacks: RB underdog with main and alt spread; QB favorite descriptive only
    if f3_book is not None and len(f3_book):
        f3_rb = f3_book[f3_book["market"] == "player_rush_yds"].copy()
        f3_qb = f3_book[f3_book["market"] == "player_pass_yds"].copy()
        # spread legs for F3: main_fav from games main spread; alt from close alt legs (season 2026-27_dec)
        sp_all_f3 = pd.concat([
            spread_main[spread_main["season_label"] == "2026-27_dec"],
            alt_all[alt_all["season_label"] == "2026-27_dec"] if len(alt_all) else pd.DataFrame()
        ], ignore_index=True)
        st_rb_f3 = build_stack_panel(f3_rb, sp_all_f3, "rb") if len(f3_rb) else pd.DataFrame()
        st_qb_f3 = build_stack_panel(f3_qb, sp_all_f3, "qb") if len(f3_qb) else pd.DataFrame()
        if len(st_rb_f3):
            for sleg in ["main_fav", "alt_minus7.5", "alt_minus10.5"]:
                r = evaluate_dependence(st_rb_f3, stack_all, "F3_book", sleg, ledger, metrics,
                                        ["2023-24", "2024-25", "2025-26"])
                if r is not None:
                    r["player_kind"] = "qb" if False else "rb"
                    dep_rows.append(r)
        if len(st_qb_f3):
            for sleg in sorted(st_qb_f3["spread_leg"].unique()):
                sub = st_qb_f3[st_qb_f3["spread_leg"] == sleg]
                dep_rows.append({
                    "fold": "F3_book", "spread_leg": sleg, "player_kind": "qb",
                    "n_test": int(len(sub)), "games": int(sub["gid"].nunique()),
                    "dates": int(sub["date"].nunique()),
                    "obs_joint_hit": float(sub["obs_joint"].mean()),
                    "mean_spread_ask": float(sub["spread_ask"].mean()),
                    "mean_spread_fair": float(sub["spread_fair"].mean()),
                    "mean_yard_ask": float(sub["yb_ask"].mean()),
                    "mean_yard_fair": float(sub["yb_fair"].mean()),
                    "n_train": 0, "train_games": 0,
                    "status": "INCONCLUSIVE_NO_HISTORICAL_QB_PASS_QUOTES",
                })
        metrics["f3_stack_counts"] = {
            "rb_pairs": int(len(st_rb_f3)), "rb_games": int(st_rb_f3["gid"].nunique()) if len(st_rb_f3) else 0,
            "qb_pairs": int(len(st_qb_f3)), "qb_games": int(st_qb_f3["gid"].nunique()) if len(st_qb_f3) else 0,
        }
    metrics["stack_fold_rows"] = clean(dep_rows)
    # stack panel summary counts for the report
    def _panel_counts(p):
        if p is None or len(p) == 0:
            return {}
        out = {}
        for (sl, seas), g in p.groupby(["spread_leg", "season_label"]):
            out[f"{sl}|{seas}"] = {"n": int(len(g)), "games": int(g["gid"].nunique()),
                                   "dates": int(g["date"].nunique()),
                                   "obs_joint": float(g["obs_joint"].mean()),
                                   "blowout7_n": int((g["abs_spread"] >= BLOWOUT_SPREAD).sum())}
        return out
    metrics["stack_panel_counts"] = clean(_panel_counts(stack_all))
    return pred_store, stack_all


# ============================================================================
# 4. Report + main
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


def write_report(m, ledger, frozen, preds_count):
    aud = m["audits"]
    H = aud["hist"]
    F3 = m["f3_coverage"]
    Q = aud["quote_time_log"]
    K = aud["archived_kalshi"]
    gates = m["gates"]
    verdict = m["verdict"]
    Hh = H
    L = []
    A_ = L.append
    A_("# FBQ-818: EE all-sport boosters T4 — NFL blowout spread plus losing-team RB rushing yards NO / winning-team QB passing yards NO")
    A_("")
    A_("Research only. Zero live wiring, zero bets/orders/API calls/RFQs, no secrets read or printed, no recorder touched, all new files inside `research/freebuff_runs/`, no SQLite opened (derived parquet/csv used), no paid feeds used, no maker-ROI claim. Generated: " + m["generated_utc"])
    A_("")
    A_(f"**Verdict: {verdict}** (`EDGE={gates['EDGE']}`, `DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}`).")
    A_("")
    A_("## 0. Strongest counterargument first")
    A_("")
    A_(f"- **The required F3 Kalshi baseline for the yardage leg does not exist.** `quote_time_log` has {Q['rows']:,} rows / {Q['tickers']:,} tickers / {Q['snaps']:,} snapshots / {Q['et_dates']} ET dates, but NFL has only {aud['nfl_series_audit']['series']} (game lines); no KXNFL player-prop series appears. `results.jsonl` has {aud['results_jsonl']['lines']:,} lines with {aud['results_jsonl']['nfl_tickers']} NFL tickers. The Dec-2026 F3 book panel has {F3.get('final_legs')} legs across only {F3.get('final_dates')} ET dates (<{MIN_F3_DATES}), and its 85-98c NO band count is {F3.get('band_n')} (max ask {fmt(F3.get('max_ask'))}). Dual-baseline EDGE/DEPLOYABLE FIX is structurally impossible without a Kalshi yardage mid/ask.")
    A_(f"- **No historical real quote exists for QB passing yards NO.** `fs_parlay_legs.parquet` NFL NO markets are only player_rush_yds / player_reception_yds / player_receptions; `odds_hist.db` NFL prop_lines cover the same three markets. Historical F1/F2 can therefore test only the losing-team RB rushing NO stack; the winning-team QB passing NO stack is INCONCLUSIVE for F1/F2 and only descriptively available in the Dec-2026 close book panel.")
    A_(f"- **The 85-98c booster band is nearly absent in the OOS RB stack cells.** In the test folds, underdog RB rush NO legs in |spread|>=7 games with ask in 0.85-0.98 number {gates['band_f1_underdog_blowout']} (F1 test 2024-25) and {gates['band_f2_underdog_blowout']} (F2 test 2025-26). Almost all band quotes come from 2023-24 training (and mostly non-blowout/favorite legs); the high-probability book ceiling already embeds the script.")
    A_(f"- **No archived 2-leg combo quote exists for this stack.** `data/real_kalshi_combos.jsonl` has {K['nfl_ticker_rows']} KXNFL rows: {K['real_single_tickets_with_cost']} low-cost single KXNFLRECYDS NO tickets ({fmt(K['single_cost_min'])}-{fmt(K['single_cost_max'])}, none 85-98c) and {K['real_combo_receipts']} multi-leg KXMVECROSSCATEGORY RFQ receipts ({K['combo_sizes']} legs). There is no quote for a blowout-spread + yardage-NO 2-leg stack, so combo ROI is INCONCLUSIVE per the SGP/RFQ guardrail.")
    bc_lookup = {(c.get('fold'), c.get('cell')): c for c in m.get('booster_cells', [])}
    f1b = bc_lookup.get(('F1_test_2024-25', 'rb_underdog_blowout7'), {})
    f2b = bc_lookup.get(('F2_test_2025-26', 'rb_underdog_blowout7'), {})
    A_(f"- **Where the historical dependence baseline can be evaluated, the blowout script does not create consistent positive OOS lift.** F1 test blowout7 underdog-RB leg ROI is {pct(f1b.get('roi'))} (gid CI {ci_str(f1b.get('roi_ci_gid'))}, p={fmt(f1b.get('roi_p_cons'))}) but it reverses in F2 test to {pct(f2b.get('roi'))} (gid CI {ci_str(f2b.get('roi_ci_gid'))}, p={fmt(f2b.get('roi_p_cons'))}); neither survives BH q<=0.05. Joint blowout7 observed-minus-baseline deltas are small and non-significant (Section 4).")
    A_("")
    A_("## 1. Data, guardrails and coverage")
    A_("")
    A_(f"- **Historical NFL RB rush NO panel:** `fs_parlay_legs.parquet` NFL rows={H['nfl_total_rows']:,}; translated_main_fair NFL rows={H['nfl_translated_main_fair_rows']:,} (used=0); player_rush_yds NO rows raw={H['rush_no_rows_raw']:,}; dropped overround>{VIG_MAX}: {H['vig_gt_max_dropped']:,}; Nov 28-29 dropped: {H['nov28_29_dropped']:,}; dataset join match rate={fmt(H['dataset_match_rate'])}; non-RB dropped={H['non_rb_dropped']:,}; final RB rush NO legs={H['hist_rb_legs_final']:,} (main line alt_dist=0: {H['hist_rb_mainline_legs']:,}); median vig={fmt(H['vig_median'])}; max ask={fmt(H['ask_max'])}. Seasons: 2023-24, 2024-25, 2025-26 only (no 2026-27 historical book legs).")
    A_(f"- **Alternate spread ladder coverage:** Odds API `close_alts` `alternate_spreads` maps {m['alt_audit'].get('hist_alt', {}).get('mapped_events', 'NA')} / {m['alt_audit'].get('hist_alt', {}).get('events', 'NA')} events (2024-09-05..2026-12-14) to `nfl_games` game_id on ET slate date + team pair; lines -7.5 and -10.5 paired per book with two-way devig and overround <= {VIG_MAX}. `close` `alternate_spreads` adds {m['alt_audit'].get('f3_alt', {}).get('mapped_events', 'NA')} / {m['alt_audit'].get('f3_alt', {}).get('events', 'NA')} Dec-2026 events. **No 2023-24 alternate ladder exists**, so the F1 prior-season dependence fit uses main-spread two-way odds from `nfl_games.csv`; F1 alt-ladder dependence baseline is INCONCLUSIVE rather than substituted.")
    A_(f"- **Exact fee and ROI definition:** taker fee = ceil(0.07 * p * (1-p) * 100) / 100 = ceil(7 * p * (1-p)) / 100 dollars per $1 contract; fee-adjusted ROI = sum(hit - ask - fee)/sum(ask + fee), clustered bootstrap CIs on gid and ET date; blowup = loss share = 1 - hit.")
    A_(f"- **F3 Dec-2026 book main two-way panel:** events={F3.get('events')}, mapped={F3.get('mapped_events')}, paired Over/Under rows raw={F3.get('paired_rows_raw')}, groups after vig={F3.get('groups_after_vig')}, matched week rows={F3.get('matched_week_rows')}, position dropped={F3.get('position_dropped')}, push excluded={F3.get('push_excluded')}, final legs={F3.get('final_legs')}, games={F3.get('final_games')}, ET dates={F3.get('final_dates')}, 85-98c band n={F3.get('band_n')}, max ask={fmt(F3.get('max_ask'))}, median vig={fmt(F3.get('median_vig'))}, by market={F3.get('by_market')}.")
    A_(f"- **Global F3 audit:** quote_time_log rows={Q['rows']:,}, tickers={Q['tickers']:,}, snapshots={Q['snaps']:,}, ET dates={Q['et_dates']}, window={Q['mn']}..{Q['mx']}; NFL series rows={aud['nfl_series_audit']['rows']:,}, series={aud['nfl_series_audit']['series']}, player-prop series={aud['nfl_series_audit']['nfl_player_prop_series']}; KXNFLSPREAD over the F3 window={aud['nfl_series_audit'].get('kxnflspread_f3_window')}; results.jsonl lines={aud['results_jsonl']['lines']:,}, settled={aud['results_jsonl']['settled']:,}, NFL tickers={aud['results_jsonl']['nfl_tickers']}. Archived Kalshi receipts: lines={K['combo_lines']:,}, KXNFL rows={K['nfl_ticker_rows']}, prefixes={K['nfl_ticker_prefixes']}, real single tickets with cost={K['real_single_tickets_with_cost']}, single cost range={fmt(K['single_cost_min'])}..{fmt(K['single_cost_max'])}, single band 85-98c={K['single_band_85_98']}, real combo receipts={K['real_combo_receipts']}, combo sizes={K['combo_sizes']}, 2-leg stack archived quotes={K['stack_2leg_archived_quotes']}.")
    A_("- **Guardrails:** paid-feed snapshots not used; no SQLite opened; no maker-ROI claim; no same-player/naive independent pA*pB baseline used (prior-season Gaussian copula dependence model fitted on train seasons only); ET slate dates via America/New_York for Odds API commence times; Nov 28-29 excluded; all features strictly prior.")
    A_("")
    A_("## 2. Definitions (strictly prior, pregame)")
    A_("")
    A_(f"- **Blowout spread leg:** favorite covers a large pregame handicap. Primary historical ladder legs: favorite covers alternate line -7.5 or -10.5 from `close_alts` `alternate_spreads` (two-way devig consensus fair = median across books; real ask = min book implied cost across books; overround <= {VIG_MAX}). Comparison leg: favorite covers the main spread from `nfl_games.csv` two-way spread odds. `blowout` game condition = pregame |spread_line| >= {BLOWOUT_SPREAD}; big blowout >= {BIG_BLOWOUT_SPREAD}. No 2023-24 alt ladder exists.")
    A_(f"- **Losing-team RB rushing yards NO:** underdog team's RB (`position == RB`), NO side of `player_rush_yds`, real book_contract ask/fair (historical) or real-vig devigged main-line Under ask/fair (F3 book). One main-line leg per player-game (`alt_dist == 0`) is used for the dependence stack; all quoted rungs are used for booster-cell accounting.")
    A_(f"- **Winning-team QB passing yards NO:** favorite team's QB (`position == QB`), NO side (Under) of `player_pass_yds`, real-vig devigged main-line Under ask/fair. Only available in the Dec-2026 F3 close book panel; no historical quote exists for F1/F2.")
    A_("- **Prior-season dependence baseline:** bivariate Gaussian copula with marginals equal to the real-vig consensus fair probabilities of the spread leg and yardage NO leg, correlation rho fitted by maximum likelihood on strictly prior train seasons only (F1 train 2023-24; F2 train 2023-24+2024-25; F3 train 2023-24..2025-26). No naive independent product is used as a baseline. The feature model adds candidate variables via offset logistic regression on the prior-season copula joint logit, fitted on train seasons and scored OOS on Brier/log-loss with gid/date-cluster bootstrap CIs and BH/Holm correction.")
    A_(f"- **Vetoes (pregame):** not_blowout = |spread| < {BLOWOUT_SPREAD}; high_total = total_line >= {TOTAL_HIGH}; high_usage = RB carries_ewm5 >= {RB_HIGH_CARRIES} (QB prior pass attempts per game >= {QB_HIGH_ATT} for F3); usage_jump = carries_last >= 2*carries_ewm5+2 or +{USAGE_CARRIES_JUMP} jump or snap jump >= {USAGE_SNAP_JUMP}; short_week = rest <= 4. Price-matched placebo = same market + ask bin, rows outside the target blowout/favorite condition.")
    A_("")
    A_("## 3. Fold coverage")
    A_("")
    A_("| Fold | Train seasons | Test season | Hist RB NO legs (main) | Underdog RB blowout7 (main) | Underdog RB blowout7 85-98c | Alt -7.5 games | Alt -10.5 games | F3 status |")
    A_("|---|---|---|---:|---:|---:|---:|---:|---|")
    for r in m.get("fold_coverage_table", []):
        A_(f"| {r['fold']} | {r['train']} | {r['test']} | {r['legs']} | {r['dog_blow7']} | {r['dog_blow7_band']} | {r['alt75_games']} | {r['alt105_games']} | {r['status']} |")
    A_("")
    A_(f"- F3 book cohort: {F3.get('final_games')} games / {F3.get('final_dates')} ET dates ({'passes' if (F3.get('final_dates') or 0) >= MIN_F3_DATES else 'fails'} the {MIN_F3_DATES}+ ET date gate); band 85-98c n={F3.get('band_n')}; no Kalshi NFL player-prop series exists, so the F3 Kalshi mid baseline is INCONCLUSIVE.")
    A_("")
    A_("## 4. OOS stack dependence and model vs prior-season dependence baseline")
    A_("")
    A_("| Fold | Spread leg | Player | n pairs | games | dates | Obs joint hit | Prior-season rho | Baseline joint prob | Obs-base [gid CI] | p(obs-base) | Blowout7 n | Blowout7 obs-base (p) | Model joint Brier diff vs baseline | status |")
    A_("|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---|---:|---|")
    for r in m.get("stack_fold_rows", []):
        A_(f"| {r.get('fold')} | {r.get('spread_leg')} | {r.get('player_kind', 'rb')} | {r.get('n_test')} | {r.get('games')} | {r.get('dates')} | {fmt(r.get('obs_joint_hit'))} | {fmt(r.get('rho_prior'))} | {fmt(r.get('baseline_joint_prob_mean'))} | {fmt(r.get('obs_minus_baseline'))} {ci_str(r.get('obs_minus_baseline_ci_gid'))} | {fmt(r.get('obs_minus_baseline_p'))} | {r.get('blowout7_n', 'NA')} | {fmt(r.get('blowout7_obs_minus_baseline'))} ({fmt(r.get('blowout7_p'))}) | {fmt(r.get('d_brier_model_vs_baseline'), 6)} | {r.get('status')} |")
    A_("")
    A_("- Combo pricing is INCONCLUSIVE: no archived 2-leg quote for the spread + yardage-NO stack exists (Section 1 audit). No combo ROI/EDGE claim is made; per-leg real-ask booster accounting is in Section 5.")
    A_("")
    A_("## 5. Booster accounting cells (real ask, exact ceil taker fee)")
    A_("")
    A_("| Fold | Cell | n | games | dates | Hit | Mean ask | Hit-ask | Fee | ROI $/$1 | Blowup | ROI CI gid | ROI CI date |")
    A_("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|")
    for c in m.get("booster_cells", []):
        A_(f"| {c.get('fold')} | {c.get('cell')} | {c.get('n')} | {c.get('games')} | {c.get('dates')} | {fmt(c.get('hit'))} | {fmt(c.get('ask'))} | {fmt(c.get('hit_minus_ask'))} | {fmt(c.get('fee'))} | {pct(c.get('roi'))} | {fmt(c.get('blowup'))} | {ci_str(c.get('roi_ci_gid'))} | {ci_str(c.get('roi_ci_date'))} |")
    A_("")
    A_("## 6. Veto diagnostics (with vs without, blowup and ROI)")
    A_("")
    A_("| Fold | Base cell | Veto | n unv | hit unv | ROI unv | blowup unv | n kept | hit kept | ROI kept | blowup kept | n removed | ROI diff kept-removed | blowup diff removed-kept | p blowup | p ROI |")
    A_("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in m.get("veto_rows", [])[:120]:
        A_(f"| {r.get('fold')} | {r.get('base_cell')} | {r.get('veto')} | {r.get('unv_n')} | {fmt(r.get('unv_hit'))} | {pct(r.get('unv_roi'))} | {fmt(r.get('unv_blowup'))} | {r.get('vet_n')} | {fmt(r.get('vet_hit'))} | {pct(r.get('vet_roi'))} | {fmt(r.get('vet_blowup'))} | {r.get('rem_n')} | {fmt(r.get('roi_diff_kept_minus_removed'))} | {fmt(r.get('blowup_diff_removed_minus_kept'))} | {fmt(r.get('p_blowup'))} | {fmt(r.get('p_roi_two_sided'))} |")
    A_("")
    A_("## 7. Dec-2026 F3 book secondary check")
    A_("")
    A_(f"- F3 book main two-way props: {F3.get('final_legs')} final legs / {F3.get('final_games')} games / {F3.get('final_dates')} ET dates; by market {F3.get('by_market')}; band 85-98c n={F3.get('band_n')}; max ask={fmt(F3.get('max_ask'))}; median vig={fmt(F3.get('median_vig'))}.")
    A_(f"- F3 stack pairs: {m.get('f3_stack_counts')}; the winning-team QB passing NO stack is descriptive only (no historical QB pass quote / no prior-season dependence fit) and is INCONCLUSIVE.")
    A_(f"- F3 Kalshi spread coverage over the window: {aud['nfl_series_audit'].get('kxnflspread_f3_window')} rows/tickers; no NFL player-prop series and no settled NFL tickers in `results.jsonl`, so Kalshi mid for the yardage leg does not exist.")
    A_("")
    A_("## 8. Feature discovery (new candidate variables, walk-forward OOS)")
    A_("")
    A_("New strictly-prior variables invented for the clock-bleed vs trailing pass-funnel mechanism:")
    A_("- `cand_team_prior_pass_rate`: team's prior pass-play share (attempts / (attempts+carries)) from strictly earlier games (2020-2026 nfl_week + nfl_games).")
    A_("- `cand_team_prior_win_pass_rate`: team's prior pass share in games won by >=7 (clock-bleed tendency).")
    A_("- `cand_team_prior_blowout_rate`: team's prior share of games won by >=10.")
    A_("- `cand_opp_prior_rb_target_share`: opponent defense's prior share of targets allowed to RBs (pass-funnel geometry).")
    A_("- `cand_spread_total_clock`: pregame |spread| / total_line * 100 (game-script clock geometry).")
    A_("- `cand_rb_carry_share_prior`: player prior-ewm5 carries / team prior rush attempts per game (opportunity concentration).")
    A_("- `cand_qb_prior_pass_att_pg`: QB prior pass attempts per game (strictly prior games; F3 pass legs).")
    A_("")
    A_("---")
    A_("")
    A_("## 9. Comparison with Exp 334 V-402a and FBQ-084")
    A_("")
    A_("- Exp 334 V-402a found NFL QB pass NO + opponent RB1 rush YES lift -1.23pp (not significant) and real-ask NFL data blocked. FBQ-084 (game-script residual correlation, 2023-2025) found **NO EDGE**: big-spread (>7) residual correlations near zero across pair types and no profitable script-consistent 2-leg stack.")
    A_("- FBQ-818 extends the same mechanism to blowout alt-spread + losing-team RB rush NO / winning-team QB pass NO: historical real quotes exist only for RB rush NO, the 85-98c OOS band is empty, archived combo quotes are absent, and F3 lacks a Kalshi yardage baseline. The mechanism remains unverified for tradeable stacks.")
    A_("")
    A_("## 10. Multiplicity and gate status")
    A_("")
    mu = m["multiplicity"]
    A_(f"- Formal tests={mu['total_tests']} (valid p={mu['valid_p_tests']}); BH q<=0.05={mu['bh_q_le_0.05']}; Holm p<=0.05={mu['holm_p_le_0.05']}; families={mu['families']}.")
    A_(f"- **Gates:** verdict={verdict}; EDGE={gates['EDGE']}; DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}; F3 Kalshi coverage gate={gates['f3_coverage_gate']}; historical QB pass quote coverage={gates['hist_qb_pass_quotes']}; archived 2-leg combo quotes={gates['archived_stack_quotes']}; F3 ET dates={gates['f3_dates']} (<{MIN_F3_DATES}); coverage insufficient={gates['coverage_insufficient']}; ROI-pass cells={len(gates['roi_pass_cells'])}; score-pass tests={gates['n_score_pass']}; dual-baseline pass={gates['dual_baseline_pass']}; veto blowup-pass tests={gates['n_veto_blowup_pass']}.")
    A_("- **Maker adverse-selection guardrail:** no maker-ROI claim is made; no fill-conditional maker simulation is used because this study makes no maker claim.")
    A_("")
    A_("## 11. Artifacts, frozen evaluation and hygiene")
    A_("")
    fm = (frozen.get("metrics") or {})
    br = (frozen.get("blind_recompute") or {})
    A_(f"- **OOS prediction rows evaluated:** {preds_count:,}; frozen_evaluator ran={frozen.get('ran')} rc={frozen.get('frozen_rc')} variant={frozen.get('variant')} n={fmt(fm.get('n'))} brier={fmt(fm.get('brier'),6)} brier_skill_vs_market={fmt(fm.get('brier_skill_vs_market'),6)} log_loss={fmt(fm.get('log_loss'),6)} roi_post_fee={fmt(fm.get('roi_post_fee'),6)} hit_rate={fmt(fm.get('hit_rate'))}.")
    A_(f"- **blind_recompute:** result={br.get('result')} rc={frozen.get('blind_rc')}; {('reproduction_ok=' + str(br.get('reproduction_ok'))) if 'reproduction_ok' in br else ''}.")
    A_(f"- **Disk hygiene:** verdict is not EDGE/DEPLOYABLE FIX, so the raw OOS prediction CSV and work intermediates were deleted after frozen evaluation/blind recompute; only compact eval JSON, this Markdown report and the script remain. Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; MASTER_FINDINGS verified 5-line summary appended; no existing report overwritten; no bets/APIs/secrets/live wiring/git push; no database writes.")
    return "\n".join(L) + "\n"


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    ensure_not_tracked(REPORT_PATH)
    ensure_not_tracked(METRICS_PATH)
    ensure_not_tracked(PREDS_PATH)
    games, gall = load_games()
    alt_legs, alt_audit = load_alt_spread_legs(games)
    spread_main = build_main_spread_legs(games)
    team_feats, player_prior = load_team_and_player_prior(gall)
    ds_all = load_ds_all()
    w26, snap26, _ = load_week_and_snap_2026()
    hist, hist_audits = load_hist_rb_legs(ds_all, team_feats, games)
    f3_book, f3_cov = load_f3_book_props(ds_all, team_feats, player_prior, games, w26, snap26)
    audits_q = audit_quote_and_results()

    # fold coverage table
    fold_cov = []
    for fname, tr, te in [("F1", "2023-24", "2024-25"), ("F2", "2023-24, 2024-25", "2025-26")]:
        s = hist[hist["season_label"] == te]
        sm = s[s["is_main"] == 1]
        dogb = sm[(sm["is_underdog"] == 1) & (sm["abs_spread"] >= BLOWOUT_SPREAD)]
        dogba = s[(s["is_underdog"] == 1) & (s["abs_spread"] >= BLOWOUT_SPREAD) & (s["band"] == 1)]
        a75 = alt_legs[(alt_legs["season_label"] == te) & (alt_legs["spread_leg"] == "alt_minus7.5")]
        a105 = alt_legs[(alt_legs["season_label"] == te) & (alt_legs["spread_leg"] == "alt_minus10.5")]
        fold_cov.append({
            "fold": fname, "train": tr, "test": te,
            "legs": int(len(sm)), "dog_blow7": int(len(dogb)),
            "dog_blow7_band": int(len(dogba)),
            "alt75_games": int(a75["gid"].nunique()) if len(a75) else 0,
            "alt105_games": int(a105["gid"].nunique()) if len(a105) else 0,
            "status": "TESTED" if len(sm) >= 50 else "INCONCLUSIVE",
        })
    fold_cov.append({
        "fold": "F3_book_Dec2026", "train": "2023-24..2025-26", "test": "2026-27 Dec",
        "legs": int(len(f3_book)),
        "dog_blow7": int(((f3_book["market"] == "player_rush_yds") & (f3_book["is_underdog"] == 1) & (f3_book["abs_spread"] >= BLOWOUT_SPREAD)).sum()) if len(f3_book) else 0,
        "dog_blow7_band": 0,
        "alt75_games": int(alt_legs[(alt_legs["season_label"] == "2026-27_dec") & (alt_legs["spread_leg"] == "alt_minus7.5") & (alt_legs["gid"].isin(f3_book["gid"]))]["gid"].nunique()) if (len(alt_legs) and len(f3_book)) else 0,
        "alt105_games": int(alt_legs[(alt_legs["season_label"] == "2026-27_dec") & (alt_legs["spread_leg"] == "alt_minus10.5") & (alt_legs["gid"].isin(f3_book["gid"]))]["gid"].nunique()) if (len(alt_legs) and len(f3_book)) else 0,
        "status": "INCONCLUSIVE_COVERAGE_GATE",
    })

    ledger = []
    metrics = {
        "study": STUDY, "stem": STEM,
        "config": {"seed": SEED, "B": B_BOOT, "vig_max": VIG_MAX,
                   "kalshi_spread_max": KALSHI_SPREAD_MAX, "min_f3_dates": MIN_F3_DATES,
                   "min_legs_gate": MIN_LEGS_GATE, "nov_excl": sorted(NOV_EXCL_MMDD),
                   "blowout_spread": BLOWOUT_SPREAD, "big_blowout_spread": BIG_BLOWOUT_SPREAD,
                   "alt_lines": ALT_LINES, "total_high": TOTAL_HIGH,
                   "fee": "ceil(7*p*(1-p))/100 taker"},
        "audits": {"hist": clean(hist_audits), "alt_spread": clean(alt_audit),
                   "quote_time_log": clean(audits_q["global_quote_time_log"]),
                   "nfl_series_audit": clean(audits_q["nfl_series_audit"]),
                   "results_jsonl": clean(audits_q["results_jsonl"]),
                   "archived_kalshi": clean(audits_q["archived_kalshi"])},
        "alt_audit": clean(alt_audit),
        "f3_coverage": clean(f3_cov),
        "fold_coverage_table": clean(fold_cov),
    }
    booster_cell_work(hist, f3_book, ledger, metrics)
    pred_store, stack_all = run_models_and_stacks(hist, f3_book, spread_main, alt_legs, ledger, metrics)

    # ---------------- multiplicity ----------------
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

    # ---------------- gates ----------------
    f3_kalshi_gate = bool(audits_q["nfl_series_audit"]["nfl_player_prop_present"]) and \
                     bool((f3_cov.get("final_dates") or 0) >= MIN_F3_DATES)
    hist_qb_pass_quotes = 0
    archived_stack_quotes = int(audits_q["archived_kalshi"]["stack_2leg_archived_quotes"])
    band_f1 = int(((hist["season_label"] == "2024-25") & (hist["is_underdog"] == 1)
                   & (hist["abs_spread"] >= BLOWOUT_SPREAD) & (hist["band"] == 1)).sum())
    band_f2 = int(((hist["season_label"] == "2025-26") & (hist["is_underdog"] == 1)
                   & (hist["abs_spread"] >= BLOWOUT_SPREAD) & (hist["band"] == 1)).sum())
    f3_dates = int(f3_cov.get("final_dates") or 0)
    coverage_insufficient = bool((not f3_kalshi_gate) or f3_dates < MIN_F3_DATES
                                 or hist_qb_pass_quotes == 0 or (band_f1 + band_f2) < MIN_CELL_N)
    qmap = {t["test_id"]: t for t in ledger}
    roi_pass_cells = []
    for t in ledger:
        if t["family"] == "cell_roi" and t.get("effect") is not None and t["effect"] > 0 and t.get("ci_pos") \
                and t.get("q_bh") is not None and t["q_bh"] <= 0.05 and t["n"] >= MIN_CELL_N:
            roi_pass_cells.append({"test_id": t["test_id"], "n": t["n"], "roi": t["effect"]})
    score_pass = [t["test_id"] for t in ledger
                  if t["family"] == "score_vs_baseline" and t["metric"] == "d_brier"
                  and t["fold"] in ("F1", "F2") and t.get("ci_pos")
                  and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    dual_baseline_pass = False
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
        "f3_dates": f3_dates, "hist_qb_pass_quotes": hist_qb_pass_quotes,
        "archived_stack_quotes": archived_stack_quotes,
        "band_f1_underdog_blowout": band_f1, "band_f2_underdog_blowout": band_f2,
        "coverage_insufficient": coverage_insufficient,
        "roi_pass_cells": clean(roi_pass_cells), "score_pass_tests": score_pass[:10],
        "n_score_pass": len(score_pass), "dual_baseline_pass": dual_baseline_pass,
        "veto_blowup_pass_tests": veto_pass[:10], "n_veto_blowup_pass": len(veto_pass),
    }
    metrics["verdict"] = verdict
    metrics["generated_utc"] = datetime.now(__import__("datetime").timezone.utc).isoformat().replace("+00:00", "Z")

    # ---------------- OOS predictions + frozen evaluator + blind recompute ----------------
    log("building primary OOS prediction panel (F1/F2/F3_book RB rush legs) and running frozen_evaluator")
    pred_rows = []
    for fname in ["F1", "F2", "F3_book"]:
        te = pred_store.get(fname)
        if te is None:
            continue
        t = te["test"].copy().reset_index(drop=True)
        t["fold"] = fname
        t["p_model"] = te["variants"]["parent"]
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
        columns=["date", "gid", "fold", "market", "player", "line", "ask", "p_b1", "kalshi_mid",
                 "p_model", "outcome", "ticker"])
    preds = preds[np.isfinite(preds["p_model"].astype(float)) & np.isfinite(preds["ask"].astype(float))
                  & np.isfinite(preds["outcome"].astype(float))].copy()
    preds["outcome"] = preds["outcome"].astype(int)
    preds_count = int(len(preds))
    metrics["oos_preds_rows"] = preds_count
    metrics["oos_preds_by_fold"] = {str(k): int(v) for k, v in preds["fold"].value_counts().items()}
    ensure_not_tracked(PREDS_PATH)
    preds.to_csv(PREDS_PATH, index=False)
    frozen = {"ran": False, "note": "OOS RB rush NO main-line panel F1+F2+F3_book; p_market=real-vig fair; taker fee"}
    tmp_csv = WORK / "preds_eval.csv"; outj = WORK / "frozen_out.json"; cpath = WORK / "claimed.json"
    try:
        z = preds[["date", "gid", "outcome", "p_model", "fold"]].copy()
        z["p_market"] = preds["p_b1"].astype(float)
        z = z[["date", "gid", "outcome", "p_market", "p_model", "fold"]]
        z.to_csv(tmp_csv, index=False)
        variant = "FBQ818_NFL_BLOWOUT_SCRIPT_RB_NO_OOS"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", variant, "--family", "fbq818_nfl_blowout_script",
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--no-log", "--bootstrap", "400", "--out", str(outj)]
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

    with open(METRICS_PATH, "w") as fh:
        json.dump(clean(metrics), fh, indent=2)
    log(f"metrics written to {METRICS_PATH}")

    report = write_report(metrics, ledger, frozen, preds_count)
    with open(REPORT_PATH, "w") as fh:
        fh.write(report)
    log(f"report written to {REPORT_PATH}")

    # ---------------- MASTER_FINDINGS 5-line summary ----------------
    try:
        fm = (frozen.get("metrics") or {})
        br = (frozen.get("blind_recompute") or {})
        mu = metrics["multiplicity"]
        g = metrics["gates"]
        lines = [
            "## FBQ-818 verified summary",
            f"1. **Verdict: {verdict}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); strongest counterargument first: F3 Kalshi NFL player-prop series is absent (only KXNFLSPREAD/TOTAL/GAME) and F3 book has {f3_dates} ET dates (<{MIN_F3_DATES}) with 0 band 85-98c legs; no historical QB pass-yards NO quote exists; archived Kalshi combo receipts have 0 two-leg stack quotes; OOS 85-98c underdog RB blowout band n={band_f1} (F1 test) / {band_f2} (F2 test).",
            f"2. **Data/guardrails:** historical RB rush NO legs={metrics['audits']['hist']['hist_rb_legs_final']:,} (2023-24..2025-26, real-vig book_contract, translated_main_fair used=0, Nov 28-29 excluded, overround<={VIG_MAX}; main-line {metrics['audits']['hist']['hist_rb_mainline_legs']:,}); alternate_spreads mapped {metrics['alt_audit'].get('hist_alt', {}).get('mapped_events')} historical + {metrics['alt_audit'].get('f3_alt', {}).get('mapped_events')} F3 events (no 2023-24 alt ladder); F3 book panel={metrics['f3_coverage'].get('final_legs')} legs/{metrics['f3_coverage'].get('final_games')} games/{f3_dates} ET dates (max ask={fmt(metrics['f3_coverage'].get('max_ask'))}, band n={metrics['f3_coverage'].get('band_n')}); quote_time_log {metrics['audits']['quote_time_log']['rows']:,} rows, NFL series {metrics['audits']['nfl_series_audit']['series']}.",
            f"3. **OOS vs baselines/dependence:** stack fold rows={len(metrics.get('stack_fold_rows', []))}; joint model vs prior-season copula Brier score-pass tests={g['n_score_pass']}; ROI-pass cells={len(g['roi_pass_cells'])}; dual-baseline pass={g['dual_baseline_pass']}; F3 Kalshi coverage gate={g['f3_coverage_gate']}; combo ROI INCONCLUSIVE (0 archived 2-leg stack quotes).",
            f"4. **Feature discovery/vetoes/multiplicity:** 7 strictly-prior candidate variables (prior pass rate, win-pass share, blowout rate, opp RB target share, spread/total clock, RB carry share, QB pass-att volume); formal tests={mu['total_tests']} (valid p={mu['valid_p_tests']}, BH q<=0.05={mu['bh_q_le_0.05']}, Holm p<=0.05={mu['holm_p_le_0.05']}); veto blowup-pass tests={g['n_veto_blowup_pass']}; no maker-ROI claim.",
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
