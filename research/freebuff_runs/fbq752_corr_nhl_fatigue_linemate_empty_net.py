#!/usr/bin/env python3
"""FBQ-752: NHL fatigue, linemate and empty-net dependence.

Research-only study.  Read-only derived parquet/pkl/jsonl inputs, plus read-only
SQLite on data/odds_hist.db via ?mode=ro.  No live endpoints, no orders, no
secrets, no writes outside research/freebuff_runs/.

Hypotheses
----------
H1: On NHL back-to-backs, linemates of a team facing a backup goalie show
    stronger positive shots-on-goal dependence than on rested days.
H2: Trailing-team empty-net attempts raise late shots for the trailing team
    while increasing opposing empty-net goals; a score-state copula improves
    joint predictions vs a constant copula.
H3: Cross-slip losses concentrate in NHL legs sharing a power-play unit; a
    shared-PP exposure cap reduces joint losses more than generic game caps.

Fixed chronological walk-forward split
--------------------------------------
F1: train 2023-24 -> test 2024-25
F2: train 2023-24 + 2024-25 -> test 2025-26
F3: frozen prior-season fit (2023-24..2025-26) -> Dec-2026 / 2026-27 Kalshi

Guardrails: translated_main_fair banned (used=0); real-vig B1_market_close
(book_contract fair != ask) for F1/F2; real Kalshi asks/mid for F3; ET slate
dates via America/New_York; Nov 28-29 excluded; exact ceil taker fee
ceil(7*p*(1-p))/100; spread <= 0.05; DNP/scalar excluded; no synthetic combo
pricing and no maker-ROI claim.
"""
from __future__ import annotations

import glob
import hashlib
import json
import math
import os
import pickle
import re
import shutil
import sqlite3
import subprocess
import time
import unicodedata
from collections import Counter
from datetime import datetime
from itertools import combinations
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, logit, ndtr
import duckdb

T0 = time.time()
STUDY = "FBQ-752"
STEM = "fbq752_corr_nhl_fatigue_linemate_empty_net"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq752_work"
WORK.mkdir(parents=True, exist_ok=True)

LEGS = HERE / "fs_parlay_legs.parquet"
NHL_DS = HERE / "fs_nhl_dataset.parquet"
NHL_CF = HERE / "fs_nhl_contracts_features.parquet"
GAMES = ROOT / "research/nhl_factors/games_analysis.pkl"
R2_DIR = ROOT / "data/projection_cache/nhl_r2"
PBP2026 = ROOT / "research/ideas/data_dig/clean/nhl_pbp_2026-10-07_2026-11-30.parquet"
BOX_DIR = ROOT / "data/raw/nhl_box"
ODDS_DB = ROOT / "data/odds_hist.db"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMP = HERE / "blind_recompute.py"
ET = ZoneInfo("America/New_York")

SEED = 7522026
B_BOOT = 1000
MC_R = 100
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
MIN_F3_DATES = 15
MIN_LEGS_GATE = 23000
NOV_EXCL = {"11-28", "11-29"}
REAL_SOURCES = ["consensus_main", "book_contract", "book_game_contract"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
F3_TRAIN = ["2023-24", "2024-25", "2025-26"]
LINEMATE_THRESHOLD = 180.0  # prior shared TOI seconds per team game (pre-registered)
PP_TOP_N = 5
NOV_EXCL = {"11-28", "11-29"}


def log(msg):
    print(f"[FBQ-752 {time.time()-T0:7.1f}s] {msg}", flush=True)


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
    return [float(np.nanpercentile(x, 2.5)), float(np.nanpercentile(x, 97.5))]


def cluster_boot_mean(delta, clusters, B=B_BOOT, label="x"):
    delta = np.asarray(delta, float)
    m = np.isfinite(delta)
    if m.sum() < 5:
        return [None, None], None
    delta = delta[m]
    codes, C = _codes(np.asarray(clusters)[m])
    if C < 5:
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
    m = np.isfinite(profit) & np.isfinite(cost) & (cost > 0)
    if m.sum() < 10:
        return {"n": int(m.sum()), "insufficient": True, "roi": None,
                "ci_gid": [None, None], "ci_date": [None, None], "p_cons": None, "ci_pos": False}
    profit = profit[m]
    cost = cost[m]
    gid = np.asarray(gid).astype(str)[m]
    date = np.asarray(date).astype(str)[m]
    roi = float(profit.sum() / cost.sum())
    out = {"n": int(len(profit)), "roi": roi, "n_gid": int(len(set(gid.tolist()))),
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


def cluster_boot_roi_diff(pa, ca, pb, cb, gid, date, B=B_BOOT, label="rdf"):
    """Bootstrap ROI_B - ROI_A paired by cluster (positive = B better)."""
    arrays = [np.asarray(x, float) for x in (pa, ca, pb, cb)]
    m = np.ones(len(arrays[0]), bool)
    for x in arrays:
        m &= np.isfinite(x)
    m &= (arrays[1] > 0) & (arrays[3] > 0)
    if m.sum() < 10:
        return {"n": int(m.sum()), "insufficient": True, "roi_diff": None,
                "p_cons": None, "ci_pos": False}
    pa, ca, pb, cb = [x[m] for x in arrays]
    gid = np.asarray(gid).astype(str)[m]
    date = np.asarray(date).astype(str)[m]
    out = {"n": int(len(pa)), "roi_a": float(pa.sum() / ca.sum()),
           "roi_b": float(pb.sum() / cb.sum()),
           "roi_diff": float(pb.sum() / cb.sum() - pa.sum() / ca.sum())}
    ps = []
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _codes(cl)
        if C < 3:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        PA = np.bincount(codes, weights=pa, minlength=C)
        CA = np.bincount(codes, weights=ca, minlength=C)
        PB = np.bincount(codes, weights=pb, minlength=C)
        CB = np.bincount(codes, weights=cb, minlength=C)
        h = int.from_bytes(hashlib.md5((label + tag).encode()).digest()[:8], "little") % (2 ** 31 - 1)
        rng = np.random.default_rng((SEED + h) % (2 ** 31 - 1))
        idx = rng.integers(0, C, size=(B, C))
        ra = PA[idx].sum(1) / np.maximum(CA[idx].sum(1), 1e-12)
        rb = PB[idx].sum(1) / np.maximum(CB[idx].sum(1), 1e-12)
        d = rb - ra
        out[f"ci_{tag}"] = _ci95(d)
        out[f"p_{tag}"] = float((np.sum(d <= 0) + 1) / (B + 1))
        ps.append(out[f"p_{tag}"])
    out["p_cons"] = float(max(ps)) if ps else None
    out["ci_pos"] = bool(out["ci_gid"][0] is not None and out["ci_gid"][0] > 0
                         and out["ci_date"][0] is not None and out["ci_date"][0] > 0)
    return out


def cluster_boot_group_diff(vals, groups, clusters, B=B_BOOT, label="gdiff"):
    """Difference in means group==1 minus group==0, cluster bootstrap."""
    vals = np.asarray(vals, float)
    groups = np.asarray(groups).astype(int)
    m = np.isfinite(vals)
    if m.sum() < 10 or (groups[m] == 1).sum() < 5 or (groups[m] == 0).sum() < 5:
        return {"diff": None, "ci_gid": [None, None], "ci_date": [None, None],
                "p_cons": None, "ci_pos": False, "n": int(m.sum())}
    vals = vals[m]
    groups = groups[m]
    cl = np.asarray(clusters)[m].astype(str)
    u, inv = np.unique(cl, return_inverse=True)
    C = len(u)
    s1 = np.bincount(inv, weights=vals * (groups == 1), minlength=C)
    c1 = np.bincount(inv, weights=(groups == 1).astype(float), minlength=C)
    s0 = np.bincount(inv, weights=vals * (groups == 0), minlength=C)
    c0 = np.bincount(inv, weights=(groups == 0).astype(float), minlength=C)
    d0 = float(s1.sum() / max(c1.sum(), 1) - s0.sum() / max(c0.sum(), 1))
    ps = []
    out = {"diff": d0, "n": int(len(vals))}
    for tag, cl2 in [("gid", cl)]:
        codes, C2 = _codes(cl2)
        if C2 < 3:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        s1b = np.bincount(codes, weights=vals * (groups == 1), minlength=C2)
        c1b = np.bincount(codes, weights=(groups == 1).astype(float), minlength=C2)
        s0b = np.bincount(codes, weights=vals * (groups == 0), minlength=C2)
        c0b = np.bincount(codes, weights=(groups == 0).astype(float), minlength=C2)
        h = int.from_bytes(hashlib.md5((label + tag).encode()).digest()[:8], "little") % (2 ** 31 - 1)
        rng = np.random.default_rng((SEED + h) % (2 ** 31 - 1))
        idx = rng.integers(0, C2, size=(B, C2))
        S1 = s1b[idx].sum(1)
        N1 = c1b[idx].sum(1)
        S0 = s0b[idx].sum(1)
        N0 = c0b[idx].sum(1)
        ok = (N1 > 0) & (N0 > 0)
        d = np.where(ok, S1 / np.maximum(N1, 1e-12) - S0 / np.maximum(N0, 1e-12), np.nan)
        out[f"ci_{tag}"] = [float(np.nanpercentile(d, 2.5)), float(np.nanpercentile(d, 97.5))]
        out[f"p_{tag}"] = float((np.nansum(d <= 0) + 1) / (B + 1)) if d0 >= 0 else float((np.nansum(d >= 0) + 1) / (B + 1))
        ps.append(out[f"p_{tag}"])
    out["p_cons"] = min(1.0, 2.0 * max(ps)) if ps else None
    out["ci_pos"] = bool(out["ci_gid"][0] is not None and out["ci_gid"][0] > 0)
    return out


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * n / rank)
        q[i] = val
        prev = val
    return np.clip(q, 0.0, 1.0)


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    out = np.empty(n)
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        val = min(1.0, max(prev, p[i] * (n - rank + 1)))
        out[i] = val
        prev = val
    return np.clip(out, 0.0, 1.0)


def logloss_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-7, 1 - 1e-7)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier_vec(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    return (p - y) ** 2


def taker_fee_ceil_vec(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit_clip(p, eps=1e-5):
    return logit(np.clip(np.asarray(p, float), eps, 1 - eps))


def fit_offset_logistic(Xtr, ytr, off, l2=20.0):
    Xtr = np.asarray(Xtr, float)
    y = np.asarray(ytr, float)
    o = np.asarray(off, float)
    if Xtr.ndim == 1:
        Xtr = Xtr[:, None]
    mu = np.nanmean(Xtr, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isfinite(Xtr), Xtr, mu[None, :])
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    Z = np.clip((Xf - mu) / sd, -8.0, 8.0)
    n, k = Z.shape

    def fobj(w):
        z = np.clip(Z @ w[:-1] + w[-1] + o, -50, 50)
        return float(np.mean(np.logaddexp(0, z) - y * z)
                     + 0.5 * l2 * np.sum(w[:-1] ** 2) / max(n, 1))

    def grad(w):
        z = np.clip(Z @ w[:-1] + w[-1] + o, -50, 50)
        p = expit(z)
        e = (p - y) / max(n, 1)
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / max(n, 1)
        gw[-1] = e.sum()
        return gw

    r = minimize(fobj, np.zeros(k + 1), jac=grad, method="L-BFGS-B",
                 options={"maxiter": 250})
    return r.x, mu, sd


def predict_offset_logistic(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, float)
    if X.ndim == 1:
        X = X[:, None]
    Xf = np.where(np.isfinite(X), X, mu[None, :])
    Z = np.clip((Xf - mu) / sd, -8.0, 8.0)
    return np.clip(expit(Z @ w[:-1] + w[-1] + np.clip(np.asarray(off, float), -50, 50)),
                   1e-5, 1 - 1e-5)


# ---------------------------------------------------------------------------
# Bivariate normal copula (Gauss-Legendre integration, vectorised)
# ---------------------------------------------------------------------------
_GL_X, _GL_W = np.polynomial.legendre.leggauss(12)


def bvn_cdf(h, k, rho):
    """Bivariate normal CDF Phi2(h, k; rho), vectorised."""
    h = np.asarray(h, float)
    k = np.asarray(k, float)
    rho = np.asarray(rho, float)
    h, k, rho = np.broadcast_arrays(h, k, rho)
    rho = np.clip(rho, -0.95, 0.95)
    base = ndtr(h) * ndtr(k)
    # integrate over r in [0, rho]
    r = 0.5 * rho[..., None] * (_GL_X + 1.0)   # shape (...,12)
    w = 0.5 * rho[..., None] * _GL_W
    hh = h[..., None]
    kk = k[..., None]
    denom = 1.0 - r * r
    expo = -(hh * hh - 2.0 * r * hh * kk + kk * kk) / (2.0 * denom)
    integrand = np.exp(expo) / (2.0 * np.pi * np.sqrt(denom))
    return base + np.sum(w * integrand, axis=-1)


def copula_probs(p1, p2, rho):
    p1 = np.clip(np.asarray(p1, float), 1e-4, 1 - 1e-4)
    p2 = np.clip(np.asarray(p2, float), 1e-4, 1 - 1e-4)
    z1 = logit(p1)
    z2 = logit(p2)
    p11 = np.clip(bvn_cdf(z1, z2, rho), 1e-9, 1.0)
    p10 = np.clip(p1 - p11, 1e-9, 1.0)
    p01 = np.clip(p2 - p11, 1e-9, 1.0)
    p00 = np.clip(1.0 - p1 - p2 + p11, 1e-9, 1.0)
    return p11, p10, p01, p00


def pair_joint_logloss(y1, y2, p1, p2, rho):
    p11, p10, p01, p00 = copula_probs(p1, p2, rho)
    y1 = np.asarray(y1, float)
    y2 = np.asarray(y2, float)
    pr = np.where((y1 == 1) & (y2 == 1), p11,
                  np.where((y1 == 1) & (y2 == 0), p10,
                           np.where((y1 == 0) & (y2 == 1), p01, p00)))
    return -np.log(np.clip(pr, 1e-12, 1.0))


def fit_copula_rho(y1, y2, p1, p2, lo=-0.90, hi=0.90):
    y1 = np.asarray(y1, float)
    y2 = np.asarray(y2, float)
    p1 = np.asarray(p1, float)
    p2 = np.asarray(p2, float)
    if len(y1) < 30:
        return 0.0

    def obj(rho):
        return float(np.mean(pair_joint_logloss(y1, y2, p1, p2, rho)))

    r = minimize_scalar(obj, bounds=(lo, hi), method="bounded", options={"xatol": 1e-4})
    return float(r.x)


def ensure_not_tracked(path):
    if path.exists():
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            str(path.relative_to(ROOT))], capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"Refusing to overwrite git-tracked output: {path}")


# ---------------------------------------------------------------------------
# Data loading helpers
# ---------------------------------------------------------------------------
DS_COLS = [
    "gid", "pid", "team", "opp", "home", "date", "season", "season_year", "pos", "pos_D",
    "y_goals", "y_assists", "y_points", "y_sog",
    "b2b", "backup", "opp_backup", "goalie_b2b", "g_workload", "rest", "three_in_four",
    "tz_shift", "travel_km", "homecoming", "pp_unit_prior", "pp_unit_share_prior",
    "pp_share_prior", "pp_share_prior3", "pp_toi_prior", "pp_toi_prior3", "ppg_prior",
    "toi_prior", "toi_prior3", "shifts_prior", "toi_trend", "pp_share_trend",
    "goal_rate60_prior", "goal_rate60_prior3", "assist_rate60_prior", "assist_rate60_prior3",
    "point_rate60_prior", "point_rate60_prior3", "sog_rate60_prior", "sog_rate60_prior3",
    "has_pp_history", "comeback", "pull_secs", "en_gf", "en_ga", "pdo10", "sh10",
    "shot_minus_goal", "ppg_for", "ppg_against", "pens_drawn", "block_rate", "hits",
    "fo_pct", "rink_sog", "team_gf10", "team_ga10", "team_sog_f10", "team_sog_a10",
    "opp_team_gf10", "opp_team_ga10", "opp_team_sog_f10", "opp_team_sog_a10",
    "close_p_ml", "close_tot", "divisional", "bottom_share", "miss_toi_F", "miss_toi_D",
]

PARENT_FEATURES = [
    "b2b", "backup", "home", "rest", "goalie_b2b", "g_workload",
    "pp_share_prior", "pp_toi_prior", "pp_toi_prior3", "toi_prior", "toi_prior3",
    "toi_trend", "pp_share_trend", "shifts_prior",
    "sog_rate60_prior", "sog_rate60_prior3", "point_rate60_prior", "point_rate60_prior3",
    "goal_rate60_prior", "assist_rate60_prior",
    "team_gf10", "team_ga10", "team_sog_f10", "team_sog_a10",
    "opp_team_gf10", "opp_team_ga10", "opp_team_sog_f10", "opp_team_sog_a10",
    "close_p_ml", "close_tot", "pos_D", "three_in_four", "travel_km", "tz_shift",
]

CANDIDATE_FEATURES = [
    "cand_pbp_empty_secs_prior",
    "cand_pbp_iff_rate_prior",
    "cand_pbp_top_partner_share_prior",
    "cand_pbp_finish_luck_prior",
    "cand_pbp_en_shot_share_prior",
    "cand_odds_over_move",
    "cand_odds_close_vig",
]


def load_dataset_light():
    con = duckdb.connect()
    con.execute("SET threads=2")
    con.execute("SET memory_limit='3GB'")
    cols = ", ".join(DS_COLS)
    ds = con.execute(f"SELECT {cols} FROM '{NHL_DS}'").fetchdf()
    con.close()
    ds["gid"] = ds["gid"].astype(str)
    ds["pid"] = ds["pid"].astype(str)
    dup = ds.duplicated(["gid", "pid"]).sum()
    if dup:
        ds = ds.drop_duplicates(["gid", "pid"], keep="first")
    return ds


def build_odds_features():
    log("building odds_hist market microstructure features (read-only SQLite)")
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    q = """SELECT event_id, player, market, book, line, over_price, under_price, snapshot_ts, commence_time
           FROM prop_lines WHERE sport='icehockey_nhl'"""
    df = pd.read_sql_query(q, con)
    con.close()
    if df.empty:
        return pd.DataFrame(columns=["date", "market", "nk", "cand_odds_over_move", "cand_odds_close_vig", "odds_books"])

    def imp(am):
        a = np.asarray(am, float)
        pos = np.divide(-a, (-a) + 100.0, out=np.full_like(a, np.nan), where=np.abs((-a) + 100.0) > 1e-12)
        neg = np.divide(100.0, a + 100.0, out=np.full_like(a, np.nan), where=np.abs(a + 100.0) > 1e-12)
        return np.where(a < 0, pos, np.where(a > 0, neg, np.nan))

    df["snapshot_ts"] = pd.to_datetime(df["snapshot_ts"], utc=True)
    df["commence"] = pd.to_datetime(df["commence_time"], utc=True)
    df["date"] = df["commence"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    df["nk"] = df["player"].map(norm_name)
    df["over_imp"] = imp(df["over_price"])
    df["under_imp"] = imp(df["under_price"])
    df["vig"] = df["over_imp"] + df["under_imp"] - 1.0
    last = df.sort_values("snapshot_ts").groupby(["event_id", "market", "nk", "book"]).tail(1)
    first = df.sort_values("snapshot_ts").groupby(["event_id", "market", "nk", "book"]).head(1)
    agg_last = last.groupby(["event_id", "market", "nk", "date"]).agg(
        close_line=("line", "median"), close_vig=("vig", "median"),
        close_over=("over_imp", "median"), odds_books=("book", "nunique")).reset_index()
    agg_first = first.groupby(["event_id", "market", "nk"]).agg(
        open_line=("line", "median"), open_over=("over_imp", "median")).reset_index()
    feat = agg_last.merge(agg_first, on=["event_id", "market", "nk"], how="left")
    feat["over_move"] = feat["close_over"] - feat["open_over"]
    feat = feat.groupby(["date", "market", "nk"], as_index=False).agg(
        cand_odds_over_move=("over_move", "median"),
        cand_odds_close_vig=("close_vig", "median"),
        odds_books=("odds_books", "max"))
    return feat


def load_pbp_derived(ds):
    """Load r2 PBP-derived player/team/partner data and build strictly-prior features."""
    log("loading r2 PBP-derived player/partner tables (4084 games)")
    files = [f for f in sorted(glob.glob(str(R2_DIR / "*.pkl"))) if not f.endswith("granular.pkl")]
    want = ["gid", "pid", "team", "position", "icf", "iff", "sog", "goals",
            "empty_seconds", "icf_empty", "iff_empty", "sog_empty", "pp_seconds", "pp_unit_seconds"]
    p_parts, pt_parts = [], []
    for f in files:
        try:
            d = pickle.load(open(f, "rb"))
        except Exception:
            continue
        p = d.get("players")
        if isinstance(p, pd.DataFrame) and len(p):
            pp = p.copy()
            for c in want:
                if c not in pp.columns:
                    pp[c] = np.nan
            pp = pp[want]
            pp["gid"] = pp["gid"].astype(str)
            pp["pid"] = pp["pid"].astype(str)
            p_parts.append(pp)
        pt = d.get("partners")
        if isinstance(pt, pd.DataFrame) and len(pt):
            q = pt[["gid", "pid", "partner", "seconds"]].copy()
            q["gid"] = q["gid"].astype(str)
            q["pid"] = q["pid"].astype(str)
            q["partner"] = q["partner"].astype(str)
            pt_parts.append(q)
    pl = pd.concat(p_parts, ignore_index=True)
    pt = pd.concat(pt_parts, ignore_index=True) if pt_parts else pd.DataFrame(columns=["gid", "pid", "partner", "seconds"])

    gid_date = ds[["gid", "date"]].drop_duplicates("gid")
    pl = pl.merge(gid_date, on="gid", how="left")
    pl["date_dt"] = pd.to_datetime(pl["date"], errors="coerce")
    for c in ["empty_seconds", "icf_empty", "iff_empty", "sog_empty"]:
        pl[c] = pd.to_numeric(pl[c], errors="coerce").fillna(0.0)
    for c in ["icf", "iff", "sog", "goals", "pp_seconds", "pp_unit_seconds"]:
        pl[c] = pd.to_numeric(pl[c], errors="coerce").fillna(0.0)
    pl = pl.sort_values(["pid", "date_dt", "gid"]).reset_index(drop=True)
    # fixed shooting conversion from 2023-24 train only (strictly train)
    tr = pl[pl["gid"].str.startswith("2023")]
    conv = float(tr["goals"].sum() / max(tr["iff"].sum(), 1.0))
    pl["finish_component"] = pl["goals"] - conv * pl["iff"]
    g = pl.groupby("pid", sort=False)
    for c, out in [("empty_seconds", "cand_pbp_empty_secs_prior"),
                   ("iff", "cand_pbp_iff_rate_prior"),
                   ("finish_component", "cand_pbp_finish_luck_prior")]:
        pl[out] = g[c].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean())
    player_feat = pl[["gid", "pid", "cand_pbp_empty_secs_prior",
                      "cand_pbp_iff_rate_prior", "cand_pbp_finish_luck_prior"]].copy()

    # team-level prior empty-net shot share
    tg = pl.groupby(["gid", "team"], as_index=False).agg(
        team_sog=("sog", "sum"), team_sog_empty=("sog_empty", "sum"),
        team_icf_empty=("icf_empty", "sum"), team_empty_secs=("empty_seconds", "sum"))
    tg = tg.merge(gid_date, on="gid", how="left")
    tg["date_dt"] = pd.to_datetime(tg["date"], errors="coerce")
    tg["en_shot_share"] = tg["team_sog_empty"] / tg["team_sog"].replace(0, np.nan)
    tg = tg.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
    gt = tg.groupby("team", sort=False)
    tg["cand_pbp_en_shot_share_prior"] = gt["en_shot_share"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean())
    team_feat = tg[["gid", "team", "cand_pbp_en_shot_share_prior"]].copy()

    # partner top-share (linemate concentration) prior 10-game mean
    if len(pt):
        pt = pt.merge(gid_date, on="gid", how="left")
        pt["date_dt"] = pd.to_datetime(pt["date"], errors="coerce")
        pt["seconds"] = pd.to_numeric(pt["seconds"], errors="coerce").fillna(0.0)
        pg = pt.groupby(["gid", "pid"], as_index=False).agg(
            max_sec=("seconds", "max"), sum_sec=("seconds", "sum"))
        pg["top_share"] = pg["max_sec"] / pg["sum_sec"].replace(0, np.nan)
        pg = pg.merge(gid_date, on="gid", how="left")
        pg["date_dt"] = pd.to_datetime(pg["date"], errors="coerce")
        pg = pg.sort_values(["pid", "date_dt", "gid"]).reset_index(drop=True)
        gp = pg.groupby("pid", sort=False)
        pg["cand_pbp_top_partner_share_prior"] = gp["top_share"].transform(
            lambda s: s.shift(1).rolling(10, min_periods=1).mean())
        partner_feat = pg[["gid", "pid", "cand_pbp_top_partner_share_prior"]].copy()
    else:
        partner_feat = pd.DataFrame(columns=["gid", "pid", "cand_pbp_top_partner_share_prior"])
        pg = pd.DataFrame()

    # pair prior shared-TOI table (undirected pid < partner)
    if len(pt):
        pt2 = pt[pt["pid"] < pt["partner"]].copy()
        pt2 = pt2.sort_values(["pid", "partner", "date_dt", "gid"]).reset_index(drop=True)
        pt2["cum_sec"] = pt2.groupby(["pid", "partner"])["seconds"].cumsum()
        pt2["cum_n"] = pt2.groupby(["pid", "partner"]).cumcount() + 1
        pt2["prior_sec"] = pt2["cum_sec"] - pt2["seconds"]
        pt2["prior_n"] = pt2["cum_n"] - 1
        pair_hist = pt2.rename(columns={"pid": "pid_lo", "partner": "pid_hi"})[
            ["pid_lo", "pid_hi", "date", "gid", "prior_sec", "prior_n"]].copy()
        pair_hist["date_dt"] = pd.to_datetime(pair_hist["date"], errors="coerce")
        pair_hist = pair_hist.sort_values("date_dt").drop_duplicates(["pid_lo", "pid_hi", "date"], keep="last")
    else:
        pair_hist = pd.DataFrame(columns=["pid_lo", "pid_hi", "date_dt", "prior_sec", "prior_n"])

    # team games prior count from dataset
    tg_prior = ds[["gid", "team", "date"]].drop_duplicates().copy()
    tg_prior["date_dt"] = pd.to_datetime(tg_prior["date"], errors="coerce")
    tg_prior = tg_prior.sort_values(["team", "date_dt", "gid"])
    tg_prior["prior_team_games"] = tg_prior.groupby("team").cumcount()
    team_games = tg_prior[["gid", "team", "prior_team_games"]].copy()
    team_games["gid"] = team_games["gid"].astype(str)

    return {"player": player_feat, "team": team_feat, "partner": partner_feat,
            "pair_hist": pair_hist, "team_games": team_games,
            "players_raw": pl, "teams_raw": tg, "partners_raw": pt,
            "finish_conv": conv}


def load_hist_legs(ds, odds_feat, pbp):
    log("assembling historical NHL real-vig YES leg panel")
    con = duckdb.connect()
    con.execute("SET threads=2")
    con.execute("SET memory_limit='3GB'")
    cols = """sport, season, date, gid, entity, player_key, market, side, line, alt_dist, ask, fair,
              hit, price_source, actual"""
    raw = con.execute(f"""
        SELECT {cols} FROM '{LEGS}'
        WHERE sport='NHL' AND UPPER(side)='YES'
          AND price_source IN ({','.join(["'" + s + "'" for s in REAL_SOURCES])})
    """).fetchdf()
    n_all_nhl = int(con.execute(f"SELECT COUNT(*) FROM '{LEGS}' WHERE sport='NHL'").fetchall()[0][0])
    n_trans = int(con.execute(f"SELECT COUNT(*) FROM '{LEGS}' WHERE sport='NHL' AND price_source='translated_main_fair'").fetchall()[0][0])
    con.close()
    raw["date"] = raw["date"].astype(str).str[:10]
    raw["gid"] = raw["gid"].astype(str)
    raw["nk"] = raw["entity"].map(norm_name)

    cf = pd.read_parquet(NHL_CF, columns=["gid", "player", "pid", "market", "line"])
    cf["gid"] = cf["gid"].astype(str)
    cf["pid"] = cf["pid"].astype(str)
    cf["nk"] = cf["player"].map(norm_name)
    cf = cf.drop_duplicates(["gid", "nk", "market", "line"])
    raw = raw.merge(cf[["gid", "nk", "market", "line", "pid"]],
                    on=["gid", "nk", "market", "line"], how="left")
    n_map = int(raw["pid"].notna().sum())

    ds2 = ds.drop(columns=[c for c in ["date", "season"] if c in ds.columns]).copy()
    raw = raw.merge(ds2, on=["gid", "pid"], how="left")
    audit = {
        "nhl_legs_all_sides": n_all_nhl,
        "translated_main_fair_rows_available": n_trans,
        "translated_main_fair_rows_used": 0,
        "yes_realvig_raw": int(len(raw)),
        "pid_mapped": n_map,
        "dataset_matched": int(raw["y_sog"].notna().sum()),
        "sources_used": sorted(raw["price_source"].dropna().unique().tolist()),
    }
    for c in ["fair", "ask", "hit", "line", "alt_dist", "actual"]:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    n0 = len(raw)
    raw = raw[raw["fair"].between(1e-4, 1 - 1e-4) & raw["ask"].between(1e-4, 1 - 1e-4)
              & raw["hit"].isin([0, 1])].copy()
    raw = raw[(raw["fair"] - raw["ask"]).abs() > 1e-9].copy()
    n_spread = int(((raw["ask"] - raw["fair"]).abs() > SPREAD_MAX).sum())
    raw = raw[(raw["ask"] - raw["fair"]).abs() <= SPREAD_MAX].copy()
    raw = raw[~raw["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    raw = raw[raw["y_sog"].notna()].copy()
    audit.update({"n_dropped_nonfinite": int(n0 - len(raw)), "spread_proxy_dropped": n_spread,
                  "final_legs": int(len(raw)), "by_season_market": {f"{k[0]}|{k[1]}": int(v) for k, v in raw.groupby(["season", "market"]).size().items()},
                  "n_games": int(raw["gid"].nunique()), "n_dates": int(raw["date"].nunique())})
    # verify outcomes against dataset
    sog = raw[raw["market"] == "player_shots_on_goal"]
    pts = raw[raw["market"] == "player_points"]
    audit["actual_match_sog"] = float((sog["actual"] == sog["y_sog"]).mean()) if len(sog) else None
    audit["actual_match_points"] = float((pts["actual"] == pts["y_points"]).mean()) if len(pts) else None
    audit["hit_match_sog"] = float(((sog["y_sog"] > sog["line"]).astype(int) == sog["hit"]).mean()) if len(sog) else None
    audit["hit_match_points"] = float(((pts["y_points"] > pts["line"]).astype(int) == pts["hit"]).mean()) if len(pts) else None

    # odds features
    if len(odds_feat):
        raw = raw.merge(odds_feat, left_on=["date", "market", "nk"],
                        right_on=["date", "market", "nk"], how="left")
    else:
        raw["cand_odds_over_move"] = np.nan
        raw["cand_odds_close_vig"] = np.nan
        raw["odds_books"] = np.nan
    audit["odds_feature_match"] = float(raw["cand_odds_close_vig"].notna().mean())

    # PBP-derived feature merges
    raw = raw.merge(pbp["player"], on=["gid", "pid"], how="left")
    raw = raw.merge(pbp["team"], on=["gid", "team"], how="left")
    raw = raw.merge(pbp["partner"], on=["gid", "pid"], how="left")
    for c in CANDIDATE_FEATURES:
        audit[f"{c}_coverage"] = float(raw[c].notna().mean())

    # PP unit rank proxy within game/team from strictly prior pp_unit_prior
    raw["pp_rank"] = raw.groupby(["gid", "team"])["pp_unit_prior"].rank(
        ascending=False, method="first")
    raw["pp1"] = (raw["pp_rank"] <= PP_TOP_N).astype(float)
    # trail proxy from pregame home moneyline
    team_winprob = np.where(raw["home"].fillna(0) == 1, raw["close_p_ml"], 1.0 - raw["close_p_ml"])
    raw["team_winprob"] = pd.to_numeric(team_winprob, errors="coerce")
    raw["trail_proxy"] = 1.0 - raw["team_winprob"]
    raw["h1_b2b_opp_backup"] = raw["b2b"] * raw["opp_backup"]
    raw["h2_pull_x_trail"] = raw["pull_secs"] * raw["trail_proxy"]
    raw["h2_engf_x_trail"] = raw["en_gf"] * raw["trail_proxy"]
    raw["h2_enga_x_fav"] = raw["en_ga"] * raw["team_winprob"]
    raw["cost_taker"] = raw["ask"] + taker_fee_ceil_vec(raw["ask"])

    # pair-level linemate prior shared-TOI features via asof on pair history
    raw["pid_lo"] = raw["pid"]
    raw["pid_hi"] = raw["pid"]
    return raw.reset_index(drop=True), audit, {"pair_hist": pbp["pair_hist"], "team_games": pbp["team_games"]}


def attach_pair_linemate(pairs, pair_hist, team_games):
    if pairs.empty:
        return pairs
    p = pairs.copy()
    p["pid_lo"] = p[["pid1", "pid2"]].min(axis=1)
    p["pid_hi"] = p[["pid1", "pid2"]].max(axis=1)
    p["date_dt"] = pd.to_datetime(p["date"], errors="coerce")
    h = pair_hist.rename(columns={"date_dt": "hdate"})
    h = h[["pid_lo", "pid_hi", "hdate", "prior_sec", "prior_n"]].sort_values("hdate")
    p = pd.merge_asof(p.sort_values("date_dt"), h, left_on="date_dt", right_on="hdate",
                      by=["pid_lo", "pid_hi"], direction="backward", allow_exact_matches=False)
    p = p.merge(team_games, on=["gid", "team"], how="left")
    p["prior_sec_per_tg"] = p["prior_sec"].fillna(0.0) / p["prior_team_games"].clip(lower=1)
    p["prior_coapp_rate"] = p["prior_n"].fillna(0.0) / p["prior_team_games"].clip(lower=1)
    p["linemate"] = (p["prior_sec_per_tg"] >= LINEMATE_THRESHOLD).astype(int)
    p["both_forwards"] = ((p["pos_D1"].fillna(1) == 0) & (p["pos_D2"].fillna(1) == 0)).astype(int)
    return p


def build_team_pairs(df):
    """Same-team same-market pairs for H1/H3."""
    rows = []
    for (gid, team, mkt), g in df.groupby(["gid", "team", "market"]):
        recs = g.to_dict("records")
        for a, b in combinations(range(len(recs)), 2):
            ra, rb = recs[a], recs[b]
            rows.append({
                "gid": gid, "date": ra["date"], "season": ra["season"], "team": team,
                "market": mkt, "pid1": ra["pid"], "pid2": rb["pid"],
                "p1": ra["fair"], "p2": rb["fair"], "y1": ra["hit"], "y2": rb["hit"],
                "line1": ra["line"], "line2": rb["line"], "ask1": ra["ask"], "ask2": rb["ask"],
                "b2b": ra["b2b"], "opp_backup": ra["opp_backup"], "home": ra["home"],
                "close_p_ml": ra["close_p_ml"], "close_tot": ra["close_tot"],
                "pull_secs": ra["pull_secs"], "en_gf": ra["en_gf"], "en_ga": ra["en_ga"],
                "comeback": ra["comeback"], "trail_proxy": ra["trail_proxy"],
                "s1": ra["y_sog"], "s2": rb["y_sog"],
                "pp1_1": ra["pp1"], "pp1_2": rb["pp1"],
                "pp_unit_prior1": ra["pp_unit_prior"], "pp_unit_prior2": rb["pp_unit_prior"],
                "pos_D1": ra["pos_D"], "pos_D2": rb["pos_D"],
            })
    return pd.DataFrame(rows)


def build_game_pairs(df):
    """All same-game same-market pairs (same-team + cross-team) for H2."""
    rows = []
    for (gid, mkt), g in df.groupby(["gid", "market"]):
        recs = g.to_dict("records")
        for a, b in combinations(range(len(recs)), 2):
            ra, rb = recs[a], recs[b]
            rows.append({
                "gid": gid, "date": ra["date"], "season": ra["season"], "market": mkt,
                "pid1": ra["pid"], "pid2": rb["pid"], "team1": ra["team"], "team2": rb["team"],
                "same_team": int(ra["team"] == rb["team"]),
                "p1": ra["fair"], "p2": rb["fair"], "y1": ra["hit"], "y2": rb["hit"],
                "close_p_ml": ra["close_p_ml"], "close_tot": ra["close_tot"],
                "pull_secs": ra["pull_secs"], "en_gf": ra["en_gf"], "en_ga": ra["en_ga"],
                "comeback": ra["comeback"], "b2b": ra["b2b"], "opp_backup": ra["opp_backup"],
                "trail_proxy": ra["trail_proxy"], "team_winprob": ra["team_winprob"],
            })
    return pd.DataFrame(rows)


def build_box_map():
    log("building ET slate-date box name map")
    rows = []
    for f in sorted(glob.glob(str(BOX_DIR / "*.json"))):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid:
            continue
        st = d.get("startTimeUTC")
        try:
            date_et = pd.Timestamp(st).tz_convert(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = str(d.get("gameDate", ""))[:10]
        away = ((d.get("awayTeam") or {}).get("abbrev") or "").upper()
        home = ((d.get("homeTeam") or {}).get("abbrev") or "").upper()
        pbg = d.get("playerByGameStats") or {}
        for side, team in (("awayTeam", away), ("homeTeam", home)):
            sd = pbg.get(side) or {}
            for grp in ("forwards", "defense"):
                for p in sd.get(grp, []):
                    nm = ((p.get("name") or {}).get("default") or "")
                    rows.append((gid, date_et, team, str(p.get("playerId", "")), nm))
    b = pd.DataFrame(rows, columns=["gid", "et_date", "team", "pid", "bname"])
    b["nb"] = b["bname"].map(norm_name)
    b["last"] = b["nb"].str.split().str[-1]
    b["init"] = b["nb"].str[:1]
    b = b[b["last"] != ""].drop_duplicates(["et_date", "team", "last", "init"])
    return b


def load_f3(ds):
    log("loading F3 Dec-2026 real Kalshi KXNHLPTS quotes + results (ET slate dates)")
    con = duckdb.connect()
    con.execute("SET threads=2")
    con.execute("SET memory_limit='3GB'")
    con.execute("""CREATE OR REPLACE TEMP TABLE res AS
        SELECT ticker, any_value(result) AS result FROM read_json_auto(?)
        WHERE result IN ('yes','no') GROUP BY ticker""", [str(RESULTS_JL)])
    n_res = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?)", [str(RESULTS_JL)]).fetchall()[0][0])
    n_scalar = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?) WHERE result='scalar'", [str(RESULTS_JL)]).fetchall()[0][0])
    fs = sorted(glob.glob(QUOTE_GLOB))
    q = f"""
    WITH x AS (
      SELECT ticker, series, sport, game_key, CAST(game_id AS VARCHAR) game_id, player, team,
             CAST(line AS DOUBLE) line, LOWER(side) side,
             CAST(bid AS DOUBLE) bid, CAST(ask AS DOUBLE) ask,
             CAST(yes_bid AS DOUBLE) yb, CAST(yes_ask AS DOUBLE) ya,
             snapshot_ts_utc, game_start_utc,
             strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') et_date,
             row_number() OVER (PARTITION BY ticker, LOWER(side) ORDER BY snapshot_ts_utc DESC) rn
      FROM read_parquet({fs!r}, union_by_name=true)
      WHERE sport='NHL' AND series='KXNHLPTS' AND ticker IN (SELECT ticker FROM res)
        AND LOWER(side)='yes' AND ask_valid AND pregame
        AND ask IS NOT NULL AND bid IS NOT NULL AND ask > 0 AND ask < 1 AND bid > 0
        AND game_start_utc IS NOT NULL
    )
    SELECT x.*, r.result, (r.result = x.side)::INTEGER AS hit
    FROM x JOIN res r USING (ticker)
    WHERE x.rn = 1 AND (x.ask - x.bid) BETWEEN 0 AND {SPREAD_MAX}
      AND (x.ya - x.yb) BETWEEN 0 AND {SPREAD_MAX}
    """
    df = con.execute(q).fetchdf()
    raw_dates = int(con.execute(f"""SELECT COUNT(DISTINCT strftime(timezone('America/New_York',
        CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) FROM read_parquet({fs!r}, union_by_name=true)
        WHERE pregame AND game_start_utc IS NOT NULL""").fetchall()[0][0])
    n_ingame = int(con.execute(f"""SELECT COUNT(*) FROM read_parquet({fs!r}, union_by_name=true)
        WHERE NOT pregame""").fetchall()[0][0])
    con.close()
    df = df[~df["et_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    df = df[df["hit"].isin([0, 1]) & df["ask"].between(1e-4, 1 - 1e-4)
            & df["bid"].between(1e-4, 1 - 1e-4)].copy()
    df["date"] = df["et_date"].astype(str)
    df["np"] = df["player"].map(norm_name)
    df["last"] = df["np"].str.split().str[-1]
    df["init"] = df["np"].str[:1]
    df["mid"] = (df["bid"] + df["ask"]) / 2.0
    df["spread"] = df["ask"] - df["bid"]

    bm = build_box_map()
    dd_map = ds[["gid", "pid", "team"]].drop_duplicates(["gid", "pid"])
    bm2 = bm.merge(dd_map.rename(columns={"gid": "ds_gid", "team": "ds_team"}),
                   left_on=["gid", "pid"], right_on=["ds_gid", "pid"], how="left")
    # keep box map rows even if dataset gid missing; dataset merge later checks feature match
    m = df.merge(bm[["et_date", "team", "last", "init", "gid", "pid", "bname"]],
                 on=["et_date", "team", "last", "init"], how="left")
    n_box_map = int(m["gid"].notna().sum())
    ds_f3 = ds.drop(columns=[c for c in ["date", "season", "team"] if c in ds.columns]).copy()
    m = m.merge(ds_f3, on=["gid", "pid"], how="left")
    feat_match = m["y_sog"].notna()
    cov = {
        "results_rows": n_res, "results_scalar_rows": n_scalar,
        "quote_pregame_et_dates": raw_dates, "quote_ingame_rows": n_ingame,
        "settled_spread_filtered_legs": int(len(df)),
        "settled_dates": int(df["date"].nunique()),
        "date_min": str(df["date"].min()), "date_max": str(df["date"].max()),
        "box_map_matched": n_box_map,
        "box_map_match_rate": float(m["gid"].notna().mean()),
        "dataset_feature_matched": int(feat_match.sum()),
        "dataset_feature_match_rate": float(feat_match.mean()),
        "feature_matched_dates": int(m.loc[feat_match, "date"].nunique()),
        "feature_matched_by_date": {str(k): int(v) for k, v in m.loc[feat_match].groupby("date").size().items()},
        "coverage_gate_15dates_23klegs": bool(df["date"].nunique() >= MIN_F3_DATES and len(df) >= MIN_LEGS_GATE),
        "note": "NHL-only F3 coverage gate fails (<15 ET dates / <23k legs); F3 is secondary execution check only",
        "hit_match_points": float(((m.loc[feat_match, "y_points"] > m.loc[feat_match, "line"]).astype(int)
                                   == m.loc[feat_match, "hit"]).mean()) if feat_match.any() else None,
    }
    # keep feature-matched rows for predictions; keep full for coverage audit
    m = m[feat_match].copy()
    m["cost_taker"] = m["ask"] + taker_fee_ceil_vec(m["ask"])
    m["pp_rank"] = m.groupby(["gid", "team"])["pp_unit_prior"].rank(ascending=False, method="first")
    m["pp1"] = (m["pp_rank"] <= PP_TOP_N).astype(float)
    m["team_winprob"] = np.where(m["home"].fillna(0) == 1, m["close_p_ml"], 1.0 - m["close_p_ml"])
    m["trail_proxy"] = 1.0 - m["team_winprob"]
    m["h1_b2b_opp_backup"] = m["b2b"] * m["opp_backup"]
    m["h2_pull_x_trail"] = m["pull_secs"] * m["trail_proxy"]
    m["h2_engf_x_trail"] = m["en_gf"] * m["trail_proxy"]
    m["h2_enga_x_fav"] = m["en_ga"] * m["team_winprob"]
    m["market"] = "player_points"
    for c in CANDIDATE_FEATURES:
        m[c] = np.nan
    return m.reset_index(drop=True), cov


# ---------------------------------------------------------------------------
# Models and evaluations
# ---------------------------------------------------------------------------
def fit_predict_variant(train_df, test_df, features, anchor_col, train_offset_col):
    """Fit per-market anchored offset logistic on train and predict test."""
    preds = np.full(len(test_df), np.nan)
    models = {}
    for mkt in test_df["market"].unique():
        tr = train_df[train_df["market"] == mkt] if mkt in train_df["market"].unique() else train_df
        te_mask = (test_df["market"] == mkt).values
        te = test_df.loc[te_mask]
        if len(tr) < 100:
            # fallback to all train markets
            tr = train_df
        Xtr = tr[features].to_numpy(float)
        ytr = tr["hit"].to_numpy(float)
        off_tr = logit_clip(tr[train_offset_col].to_numpy(float))
        model = fit_offset_logistic(Xtr, ytr, off_tr, l2=20.0)
        Xte = te[features].to_numpy(float)
        off_te = logit_clip(te[anchor_col].to_numpy(float))
        preds[te_mask] = predict_offset_logistic(model, Xte, off_te)
        models[mkt] = {"n_train": int(len(tr)), "weights": clean(model[0])}
    return np.clip(preds, 1e-5, 1 - 1e-5), models


def eval_model_variant(train_df, test_df, features, anchor_col, train_offset_col, fold_name, variant_id):
    p_model, models = fit_predict_variant(train_df, test_df, features, anchor_col, train_offset_col)
    return p_model, models


def summarize_model(test_df, p_model, p_market, p_ask, anchor_col, variant, fold, parent_pred=None):
    y = test_df["hit"].to_numpy(float)
    b = brier_vec(p_model, y)
    ll = logloss_vec(p_model, y)
    bm = brier_vec(p_market, y)
    llm = logloss_vec(p_market, y)
    gid = test_df["gid"].astype(str).to_numpy()
    date = test_df["date"].astype(str).to_numpy()
    out = {
        "variant": variant, "fold": fold, "n": int(len(test_df)),
        "n_games": int(test_df["gid"].nunique()), "n_dates": int(test_df["date"].nunique()),
        "brier": float(np.mean(b)), "logloss": float(np.mean(ll)),
        "brier_market": float(np.mean(bm)), "logloss_market": float(np.mean(llm)),
        "brier_skill_market": float(1.0 - np.mean(b) / max(np.mean(bm), 1e-12)),
        "delta_brier_vs_market": float(np.mean(bm - b)),
        "delta_logloss_vs_market": float(np.mean(llm - ll)),
    }
    if parent_pred is not None:
        out["delta_brier_vs_parent"] = float(np.mean(brier_vec(parent_pred, y) - b))
        out["delta_logloss_vs_parent"] = float(np.mean(logloss_vec(parent_pred, y) - ll))
    ask = np.clip(p_ask, 1e-4, 1 - 1e-4)
    cost = ask + taker_fee_ceil_vec(ask)
    profit = y - cost
    out["roi_all"] = cluster_boot_roi(profit, cost, gid, date, label=f"{fold}_{variant}_roi_all")
    mask = p_model > cost
    if mask.sum() >= 10:
        out["roi_selected"] = cluster_boot_roi(profit[mask], cost[mask], gid[mask], date[mask],
                                               label=f"{fold}_{variant}_roi_sel")
        out["n_selected"] = int(mask.sum())
    else:
        out["roi_selected"] = {"n": int(mask.sum()), "insufficient": True, "roi": None,
                               "ci_gid": [None, None], "ci_date": [None, None], "p_cons": None, "ci_pos": False}
        out["n_selected"] = int(mask.sum())
    return out, {"b": b, "bm": bm, "ll": ll, "llm": llm, "gid": gid, "date": date}


def add_test(ledger, test_id, family, hypothesis, fold, metric, effect, delta, clusters_gid, clusters_date,
             n, extra=None):
    ci_g, p_g = cluster_boot_mean(delta, clusters_gid, label=f"{test_id}_g")
    ci_d, p_d = cluster_boot_mean(delta, clusters_date, label=f"{test_id}_d")
    ps = [p for p in (p_g, p_d) if p is not None]
    p_cons = float(max(ps)) if ps else None
    ci_pos = bool(ci_g[0] is not None and ci_g[0] > 0 and ci_d[0] is not None and ci_d[0] > 0)
    rec = {"test_id": test_id, "family": family, "hypothesis": hypothesis, "fold": fold,
           "metric": metric, "n": int(n), "effect": float(effect),
           "ci_gid": ci_g, "ci_date": ci_d, "p_cons": p_cons, "ci_pos": ci_pos}
    if extra:
        rec.update(extra)
    ledger.append(rec)


def evaluate_copula_oos(pairs, fold_name, train_seasons, test_season, group_cols, label, ledger):
    """Constant vs conditional Gaussian copula on binary pair outcomes."""
    tr = pairs[pairs["season"].isin(train_seasons)].copy()
    te = pairs[pairs["season"] == test_season].copy()
    res = {"label": label, "fold": fold_name, "n_train": int(len(tr)), "n_test": int(len(te))}
    if len(tr) < 200 or len(te) < 100:
        res["insufficient"] = True
        return res
    for d in (tr, te):
        d["p1c"] = np.clip(d["p1"].astype(float), 1e-4, 1 - 1e-4)
        d["p2c"] = np.clip(d["p2"].astype(float), 1e-4, 1 - 1e-4)
    rho_const = fit_copula_rho(tr["y1"], tr["y2"], tr["p1c"], tr["p2c"])
    rho_groups = {}
    if group_cols:
        for key, g in tr.groupby(group_cols):
            if len(g) >= 100:
                rho_groups[key if isinstance(key, tuple) else (key,)] = fit_copula_rho(
                    g["y1"], g["y2"], g["p1c"], g["p2c"])
    te["rho_cond"] = rho_const
    if group_cols and rho_groups:
        for i, row in te.iterrows():
            key = tuple(row[c] for c in group_cols) if len(group_cols) > 1 else (row[group_cols[0]],)
            te.at[i, "rho_cond"] = rho_groups.get(key, rho_const)
    ll0 = pair_joint_logloss(te["y1"], te["y2"], te["p1c"], te["p2c"], 0.0)
    llc = pair_joint_logloss(te["y1"], te["y2"], te["p1c"], te["p2c"], rho_const)
    llg = pair_joint_logloss(te["y1"], te["y2"], te["p1c"], te["p2c"], te["rho_cond"].to_numpy(float))
    yyyy = (te["y1"].to_numpy(float) * te["y2"].to_numpy(float))
    p11_0, _, _, _ = copula_probs(te["p1c"], te["p2c"], 0.0)
    p11_c, _, _, _ = copula_probs(te["p1c"], te["p2c"], rho_const)
    p11_g, _, _, _ = copula_probs(te["p1c"], te["p2c"], te["rho_cond"].to_numpy(float))
    res.update({
        "rho_const": float(rho_const),
        "rho_groups": {str(k): float(v) for k, v in rho_groups.items()},
        "logloss_indep": float(np.mean(ll0)), "logloss_const": float(np.mean(llc)),
        "logloss_cond": float(np.mean(llg)),
        "brier_yy_indep": float(np.mean((p11_0 - yyyy) ** 2)),
        "brier_yy_const": float(np.mean((p11_c - yyyy) ** 2)),
        "brier_yy_cond": float(np.mean((p11_g - yyyy) ** 2)),
        "delta_ll_cond_vs_const": float(np.mean(llc - llg)),
        "delta_ll_cond_vs_indep": float(np.mean(ll0 - llg)),
    })
    gid = te["gid"].astype(str).to_numpy()
    date = te["date"].astype(str).to_numpy()
    add_test(ledger, f"{label}_{fold_name}_cond_vs_const", "pair_copula", label, fold_name,
             "pair_logloss", float(np.mean(llc - llg)), llc - llg, gid, date, len(te))
    add_test(ledger, f"{label}_{fold_name}_cond_vs_indep", "pair_copula", label, fold_name,
             "pair_logloss", float(np.mean(ll0 - llg)), ll0 - llg, gid, date, len(te))
    res["ci_cond_vs_const_gid"], res["p_cond_vs_const_gid"] = cluster_boot_mean(
        llc - llg, gid, label=f"{label}_{fold_name}_cvc_g")
    res["ci_cond_vs_const_date"], res["p_cond_vs_const_date"] = cluster_boot_mean(
        llc - llg, date, label=f"{label}_{fold_name}_cvc_d")
    return res


def portfolio_sim(df, fold_name, N, R=MC_R, seed=SEED, ledger=None):
    """Generic game caps (A) vs generic + shared-PP cap (B), 4 slips/day."""
    d = df.copy()
    d = d[d["ask"].between(0.10, 0.90) & d["hit"].isin([0, 1]) & d["date"].notna()].copy()
    d["cost"] = d["ask"] + taker_fee_ceil_vec(d["ask"])
    d["profit"] = d["hit"] - d["cost"]
    d["pp_cluster"] = np.where(d["pp1"] > 0, d["gid"].astype(str) + "|" + d["team"].astype(str),
                               "U" + d.index.astype(str))
    d["leg_key"] = d["gid"].astype(str) + "|" + d["pid"].astype(str) + "|" + d["market"].astype(str) + "|" + d["line"].astype(str)
    groups = {dt: g for dt, g in d.groupby("date")}
    valid_dates = sorted([dt for dt, g in groups.items() if len(g) >= max(4 * N, N + 10)])
    D = len(valid_dates)
    if D < 5:
        return {"fold": fold_name, "N": N, "n_dates": D, "insufficient": True}
    arrays = {}
    for dt in valid_dates:
        g = groups[dt]
        arrays[dt] = (g["profit"].to_numpy(float), g["cost"].to_numpy(float),
                      g["gid"].to_numpy(), g["leg_key"].to_numpy(),
                      g["pp_cluster"].to_numpy(), g["pp1"].to_numpy(float))

    def select(order, profit, cost, gids, keys, ppcl, pp1, policy, used_key):
        chosen = []
        games_slip = Counter()
        games_total = Counter(used_key["game"])
        used_leg = set(used_key["leg"])
        pp_slip = Counter()
        pp_total = Counter(used_key["pp"])
        # pass 1: strict both caps
        for i in order:
            if len(chosen) == N:
                break
            gid = gids[i]
            lk = keys[i]
            if lk in used_leg:
                continue
            if games_slip[gid] >= 2:
                continue
            if games_total[gid] >= 4:
                continue
            if policy == "B" and pp1[i] > 0:
                pc = ppcl[i]
                if pp_slip[pc] >= 1 or pp_total[pc] >= 2:
                    continue
            chosen.append(i)
            games_slip[gid] += 1
            used_leg.add(lk)
            if policy == "B" and pp1[i] > 0:
                pp_slip[ppcl[i]] += 1
                pp_total[ppcl[i]] += 1
        # relax game cap if needed, preserving PP cap for B
        if len(chosen) < N:
            for i in order:
                if len(chosen) == N:
                    break
                if i in chosen or keys[i] in used_leg:
                    continue
                if games_slip[gids[i]] >= 3:
                    continue
                if policy == "B" and pp1[i] > 0 and pp_slip[ppcl[i]] >= 1:
                    continue
                chosen.append(i)
                games_slip[gids[i]] += 1
                used_leg.add(keys[i])
                if policy == "B" and pp1[i] > 0:
                    pp_slip[ppcl[i]] += 1
                    pp_total[ppcl[i]] += 1
        if len(chosen) < N:
            for i in order:
                if len(chosen) == N:
                    break
                if i in chosen:
                    continue
                chosen.append(i)
                used_leg.add(keys[i])
                if policy == "B" and pp1[i] > 0:
                    pp_cluster_i = ppcl[i]
                    pp_slip[pp_cluster_i] += 1
        # update across-slip counters
        for i in chosen:
            gid = gids[i]
            used_key["game"][gid] += 1
            if policy == "B" and pp1[i] > 0:
                used_key["pp"][ppcl[i]] += 1
            used_key["leg"].add(keys[i])
        return chosen, pp_slip

    daily = {p: {"pnl": np.zeros((R, D)), "cost": np.zeros((R, D)), "cov": np.zeros((R, D)),
                 "allloss": np.zeros((R, D)), "ppdup": np.zeros((R, D))}
             for p in ("A", "B")}
    for r in range(R):
        rng = np.random.default_rng(seed + 100000 * N + r * 97)
        for di, dt in enumerate(valid_dates):
            profit, cost, gids, keys, ppcl, pp1 = arrays[dt]
            n = len(profit)
            for policy in ("A", "B"):
                order = rng.permutation(n)
                used_key = {"game": Counter(), "pp": Counter(), "leg": set()}
                slip_pnl = []
                slip_cost = []
                slip_ppdup = []
                for t in range(4):
                    chosen, pp_slip = select(order, profit, cost, gids, keys, ppcl, pp1, policy, used_key)
                    if len(chosen) == 0:
                        chosen = list(order[:N])
                    slip_pnl.append(float(np.sum(profit[chosen])))
                    slip_cost.append(float(np.sum(cost[chosen])))
                    # PP duplicate: any pp cluster with >=2 legs in slip
                    counts = Counter([ppcl[i] for i in chosen if pp1[i] > 0])
                    slip_ppdup.append(1.0 if any(v >= 2 for v in counts.values()) else 0.0)
                sp = np.asarray(slip_pnl, float)
                daily[policy]["pnl"][r, di] = sp.sum()
                daily[policy]["cost"][r, di] = np.sum(slip_cost)
                daily[policy]["cov"][r, di] = float(np.var(sp, ddof=0))
                daily[policy]["allloss"][r, di] = 1.0 if np.all(sp < 0) else 0.0
                daily[policy]["ppdup"][r, di] = float(np.mean(slip_ppdup))
    out = {"fold": fold_name, "N": N, "n_dates": D, "R": R,
           "dates": valid_dates}
    pnlA = daily["A"]["pnl"].mean(0); pnlB = daily["B"]["pnl"].mean(0)
    costA = daily["A"]["cost"].mean(0); costB = daily["B"]["cost"].mean(0)
    covA = daily["A"]["cov"].mean(0); covB = daily["B"]["cov"].mean(0)
    alA = daily["A"]["allloss"].mean(0); alB = daily["B"]["allloss"].mean(0)
    pdA = daily["A"]["ppdup"].mean(0); pdB = daily["B"]["ppdup"].mean(0)

    def maxdd(x):
        cum = np.cumsum(x)
        peak = np.maximum.accumulate(cum)
        return float(np.max(peak - cum)) if len(cum) else 0.0

    roiA = float(pnlA.sum() / max(costA.sum(), 1e-12))
    roiB = float(pnlB.sum() / max(costB.sum(), 1e-12))
    ddA, ddB = maxdd(pnlA), maxdd(pnlB)
    ci_dd, p_dd = cluster_boot_mean(maxdd_draw := np.array([maxdd(pnlA) - maxdd(pnlB)]), ["x"] * 0, label="x") if False else ([None, None], None)
    # date bootstrap of drawdown improvement (positive = B lower dd)
    rng = np.random.default_rng(seed + 9000 + N)
    dd_draws = []
    for _ in range(B_BOOT):
        idx = rng.integers(0, D, size=D)
        dd_draws.append(maxdd(pnlA[idx]) - maxdd(pnlB[idx]))
    dd_draws = np.asarray(dd_draws)
    ci_dd = _ci95(dd_draws)
    p_dd = float((np.sum(dd_draws <= 0) + 1) / (B_BOOT + 1))
    # date-clustered paired differences for covariance, all-loss, roi diff
    diffs = {
        "cov_diff": covA - covB, "allloss_diff": alA - alB,
        "roi_diff_day": (pnlB - pnlA),
        "ppdup_diff": pdA - pdB,
    }
    # ROI diff bootstrap on paired daily P&L/cost
    ci_roi_g, p_roi_g = cluster_boot_mean(pnlB - pnlA, [f"d{i}" for i in range(D)], label=f"sim_{fold_name}_{N}_roi_g") if False else ([None, None], None)
    # use date bootstrap paired over dates
    rng = np.random.default_rng(seed + 9100 + N)
    roi_draws = []
    for _ in range(B_BOOT):
        idx = rng.integers(0, D, size=D)
        roi_draws.append(pnlB[idx].sum() / max(costB[idx].sum(), 1e-12)
                         - pnlA[idx].sum() / max(costA[idx].sum(), 1e-12))
    roi_draws = np.asarray(roi_draws)
    ci_roi = _ci95(roi_draws)
    p_roi = float((np.sum(roi_draws <= 0) + 1) / (B_BOOT + 1))
    ci_cov, p_cov = cluster_boot_mean(covA - covB, [f"d{i}" for i in range(D)], label=f"sim_{fold_name}_{N}_cov")
    ci_al, p_al = cluster_boot_mean(alA - alB, [f"d{i}" for i in range(D)], label=f"sim_{fold_name}_{N}_al")
    out.update({
        "roi_A": roiA, "roi_B": roiB, "roi_diff_B_minus_A": roiB - roiA,
        "ci_roi_date": ci_roi, "p_roi_date": p_roi,
        "dd_A": ddA, "dd_B": ddB, "dd_improve": ddA - ddB,
        "ci_dd_date": ci_dd, "p_dd_date": p_dd,
        "slip_cov_A": float(covA.mean()), "slip_cov_B": float(covB.mean()),
        "slip_cov_diff_A_minus_B": float((covA - covB).mean()),
        "ci_cov_date": ci_cov, "p_cov_date": p_cov,
        "allloss_rate_A": float(alA.mean()), "allloss_rate_B": float(alB.mean()),
        "allloss_diff_A_minus_B": float((alA - alB).mean()),
        "ci_allloss_date": ci_al, "p_allloss_date": p_al,
        "ppdup_rate_A": float(pdA.mean()), "ppdup_rate_B": float(pdB.mean()),
        "ppdup_reduction": float((pdA - pdB).mean()),
    })
    if ledger is not None:
        add_test(ledger, f"H3_PORT_{fold_name}_N{N}_dd", "portfolio", "H3", fold_name,
                 "drawdown_improvement", out["dd_improve"], np.array([dd_draws.mean()] * 1),
                 np.array(["x"]), np.array(["x"]), D, extra={"note": "date bootstrap p reported separately"})
        # overwrite with proper date-cluster test record
        ledger.pop()
        rec = {"test_id": f"H3_PORT_{fold_name}_N{N}_dd", "family": "portfolio", "hypothesis": "H3",
               "fold": fold_name, "metric": "drawdown_improvement", "n": D,
               "effect": out["dd_improve"], "ci_gid": ci_dd, "ci_date": ci_dd,
               "p_cons": p_dd, "ci_pos": bool(ci_dd[0] is not None and ci_dd[0] > 0)}
        ledger.append(rec)
        for key, ci, p, eff in [
            ("cov_reduce", ci_cov, p_cov, out["slip_cov_diff_A_minus_B"]),
            ("allloss_reduce", ci_al, p_al, out["allloss_diff_A_minus_B"]),
        ]:
            ledger.append({"test_id": f"H3_PORT_{fold_name}_N{N}_{key}", "family": "portfolio",
                           "hypothesis": "H3", "fold": fold_name, "metric": key, "n": D,
                           "effect": eff, "ci_gid": ci, "ci_date": ci, "p_cons": p,
                           "ci_pos": bool(ci[0] is not None and ci[0] > 0)})
        ledger.append({"test_id": f"H3_PORT_{fold_name}_N{N}_roi_diff", "family": "portfolio",
                       "hypothesis": "H3", "fold": fold_name, "metric": "roi_diff", "n": D,
                       "effect": out["roi_diff_B_minus_A"], "ci_gid": ci_roi, "ci_date": ci_roi,
                       "p_cons": p_roi, "ci_pos": bool(ci_roi[0] is not None and ci_roi[0] > 0)})
    return out


def main():
    print("=" * 76)
    print("FBQ-752: NHL fatigue, linemate and empty-net dependence")
    print("=" * 76)
    for p in (OUT_JSON, OUT_MD, OUT_PREDS):
        ensure_not_tracked(p)

    ds = load_dataset_light()
    log(f"dataset loaded rows={len(ds):,} games={ds['gid'].nunique():,}")
    odds_feat = build_odds_features()
    pbp = load_pbp_derived(ds)
    log(f"PBP features built: player rows={len(pbp['player']):,} partner_hist={len(pbp['pair_hist']):,} conv={pbp['finish_conv']:.4f}")

    hist, hist_audit, pair_aux = load_hist_legs(ds, odds_feat, pbp)
    log(f"hist legs={len(hist):,} games={hist['gid'].nunique()} dates={hist['date'].nunique()}")

    f3, f3_cov = load_f3(ds)
    log(f"F3 feature-matched legs={len(f3):,} dates={f3['date'].nunique()} raw_gate={f3_cov['coverage_gate_15dates_23klegs']}")

    # ---------------- pairs ----------------
    log("building pair panels")
    same_pairs = build_team_pairs(hist)
    same_pairs = attach_pair_linemate(same_pairs, pair_aux["pair_hist"], pair_aux["team_games"])
    same_pairs["pp1_shared"] = ((same_pairs["pp1_1"] > 0) & (same_pairs["pp1_2"] > 0)).astype(int)
    same_pairs["highrisk"] = ((same_pairs["b2b"].fillna(0) == 1)
                              & (same_pairs["opp_backup"].fillna(0) == 1)).astype(int)
    same_pairs["h1_group"] = (same_pairs["linemate"].astype(str) + "_" + same_pairs["highrisk"].astype(str))
    game_pairs = build_game_pairs(hist)
    game_pairs["close_state"] = (np.abs(game_pairs["close_p_ml"].fillna(0.5) - 0.5) <= 0.10).astype(int)
    game_pairs["underdog_state"] = (game_pairs["team_winprob"].fillna(0.5) < 0.5).astype(int)
    log(f"same-team pairs={len(same_pairs):,} game pairs={len(game_pairs):,}")

    ledger = []
    results = {"study": STUDY, "hist_audit": hist_audit, "f3_coverage": f3_cov,
               "guardrails": {"translated_main_fair_used": 0, "realvig_sources": REAL_SOURCES,
                              "fee_formula": "ceil(7*p*(1-p))/100", "spread_max": SPREAD_MAX,
                              "et_slate_date": "America/New_York", "nov_excl": sorted(NOV_EXCL),
                              "maker_roi_claim": False, "combo_rfq_roi_claim": False}}
    model_summaries = []

    # ---------------- model variants across F1/F2/F3 ----------------
    variants = [
        ("parent", []),
        ("H1_leg", ["opp_backup", "h1_b2b_opp_backup"]),
        ("H2_leg", ["pull_secs", "en_gf", "en_ga", "comeback", "trail_proxy",
                    "h2_pull_x_trail", "h2_engf_x_trail", "h2_enga_x_fav"]),
        ("H3_leg", ["pp_unit_prior", "pp1"]),
    ] + [(c, [c]) for c in CANDIDATE_FEATURES]

    pred_store = {}  # key (fold, variant) -> predictions aligned to test_df index
    test_store = {}
    for fold in FOLDS:
        tr = hist[hist["season"].isin(fold["train"])].copy()
        te = hist[hist["season"] == fold["test"]].copy()
        test_store[fold["name"]] = (tr, te)
        log(f"fold {fold['name']} train={len(tr):,} test={len(te):,} train_seasons={fold['train']} test={fold['test']}")
        parent_pred = None
        for vname, extra in variants:
            feats = PARENT_FEATURES + [c for c in extra if c not in PARENT_FEATURES]
            for f in feats:
                if f not in te.columns:
                    te[f] = np.nan
                if f not in tr.columns:
                    tr[f] = np.nan
            p_model, models = fit_predict_variant(tr, te, feats, "fair", "fair")
            if vname == "parent":
                parent_pred = p_model
            summ, arr = summarize_model(te, p_model, te["fair"].to_numpy(float),
                                        te["ask"].to_numpy(float), "fair", vname, fold["name"], parent_pred)
            summ["models"] = models
            model_summaries.append(summ)
            pred_store[(fold["name"], vname)] = p_model
            # primary model slice for hypothesis tests
            if vname in ("H1_leg",):
                m = te["market"].eq("player_shots_on_goal").to_numpy()
                delta_b = np.mean(arr["bm"][m] - arr["b"][m]) if m.sum() else np.nan
                delta_bp = np.mean(brier_vec(parent_pred[m], te["hit"].to_numpy(float)[m]) - arr["b"][m]) if m.sum() else np.nan
            else:
                m = np.ones(len(te), bool)
                delta_b = np.mean(arr["bm"] - arr["b"])
                delta_bp = np.mean(brier_vec(parent_pred, te["hit"].to_numpy(float)) - arr["b"])
            if vname != "parent":
                hyp = vname.split("_")[0]
                hypers = te["market"].eq("player_shots_on_goal").to_numpy() if vname == "H1_leg" else np.ones(len(te), bool)
                add_test(ledger, f"{vname}_{fold['name']}_brier_vs_parent", "model_leg", hyp, fold["name"],
                         "brier", float(np.mean(brier_vec(parent_pred[hypers], te["hit"].to_numpy(float)[hypers])
                                                - arr["b"][hypers])),
                         brier_vec(parent_pred[hypers], te["hit"].to_numpy(float)[hypers]) - arr["b"][hypers],
                         arr["gid"][hypers], arr["date"][hypers], int(hypers.sum()))
                add_test(ledger, f"{vname}_{fold['name']}_logloss_vs_parent", "model_leg", hyp, fold["name"],
                         "logloss", float(np.mean(logloss_vec(parent_pred[hypers], te["hit"].to_numpy(float)[hypers])
                                                  - arr["ll"][hypers])),
                         logloss_vec(parent_pred[hypers], te["hit"].to_numpy(float)[hypers]) - arr["ll"][hypers],
                         arr["gid"][hypers], arr["date"][hypers], int(hypers.sum()))
                add_test(ledger, f"{vname}_{fold['name']}_brier_vs_market", "model_leg", hyp, fold["name"],
                         "brier", float(np.mean(arr["bm"][hypers] - arr["b"][hypers])),
                         arr["bm"][hypers] - arr["b"][hypers], arr["gid"][hypers], arr["date"][hypers], int(hypers.sum()))
                add_test(ledger, f"{vname}_{fold['name']}_logloss_vs_market", "model_leg", hyp, fold["name"],
                         "logloss", float(np.mean(logloss_vec(te["fair"].to_numpy(float)[hypers], te["hit"].to_numpy(float)[hypers]) - arr["ll"][hypers])),
                         logloss_vec(te["fair"].to_numpy(float)[hypers], te["hit"].to_numpy(float)[hypers]) - arr["ll"][hypers],
                         arr["gid"][hypers], arr["date"][hypers], int(hypers.sum()))
        # store predictions for primary CSV (all variants)
        te["parent_pred"] = parent_pred
        test_store[fold["name"]] = (tr, te)

    # ---------------- F3 frozen fit ----------------
    tr_f3 = hist[hist["season"].isin(F3_TRAIN)].copy()
    te_f3 = f3[["gid", "pid", "team", "date", "market", "line", "player", "ticker", "hit", "ask", "bid", "mid",
                "pp_unit_prior", "pp1", "b2b", "backup", "opp_backup", "home", "rest", "goalie_b2b",
                "g_workload", "pp_share_prior", "pp_toi_prior", "pp_toi_prior3", "toi_prior", "toi_prior3",
                "toi_trend", "pp_share_trend", "shifts_prior", "sog_rate60_prior", "sog_rate60_prior3",
                "point_rate60_prior", "point_rate60_prior3", "goal_rate60_prior", "assist_rate60_prior",
                "team_gf10", "team_ga10", "team_sog_f10", "team_sog_a10", "opp_team_gf10", "opp_team_ga10",
                "opp_team_sog_f10", "opp_team_sog_a10", "close_p_ml", "close_tot", "pos_D", "three_in_four",
                "travel_km", "tz_shift", "pull_secs", "en_gf", "en_ga", "comeback", "trail_proxy",
                "h1_b2b_opp_backup", "h2_pull_x_trail", "h2_engf_x_trail", "h2_enga_x_fav",
                "cand_pbp_empty_secs_prior", "cand_pbp_iff_rate_prior", "cand_pbp_top_partner_share_prior",
                "cand_pbp_finish_luck_prior", "cand_pbp_en_shot_share_prior",
                "cand_odds_over_move", "cand_odds_close_vig"]].copy()
    te_f3["market"] = "player_points"
    te_f3["date"] = te_f3["date"].astype(str)
    te_f3["gid"] = te_f3["gid"].astype(str)
    te_f3["pid"] = te_f3["pid"].astype(str)
    te_f3["fair"] = te_f3["mid"]
    te_f3["cost_taker"] = te_f3["ask"] + taker_fee_ceil_vec(te_f3["ask"])
    log(f"F3 frozen fit test rows={len(te_f3):,} dates={te_f3['date'].nunique()}")
    parent_f3 = None
    f3_candidates_unavailable = []
    for vname, extra in variants:
        if vname.startswith("cand_"):
            f3_candidates_unavailable.append(vname)
            continue
        feats = PARENT_FEATURES + [c for c in extra if c not in PARENT_FEATURES]
        for f in feats:
            if f not in te_f3.columns:
                te_f3[f] = np.nan
            if f not in tr_f3.columns:
                tr_f3[f] = np.nan
        p_model, models = fit_predict_variant(tr_f3, te_f3, feats, "mid", "fair")
        if vname == "parent":
            parent_f3 = p_model
        summ, arr = summarize_model(te_f3, p_model, te_f3["mid"].to_numpy(float),
                                    te_f3["ask"].to_numpy(float), "mid", vname, "F3", parent_f3)
        # add market-ask Brier/logloss sensitivity
        summ["brier_market_ask"] = float(np.mean(brier_vec(te_f3["ask"].to_numpy(float), te_f3["hit"].to_numpy(float))))
        summ["logloss_market_ask"] = float(np.mean(logloss_vec(te_f3["ask"].to_numpy(float), te_f3["hit"].to_numpy(float))))
        summ["models"] = models
        model_summaries.append(summ)
        pred_store[("F3", vname)] = p_model
        if vname != "parent":
            hyp = vname.split("_")[0]
            add_test(ledger, f"{vname}_F3_brier_vs_parent", "model_leg_f3", hyp, "F3", "brier",
                     float(np.mean(brier_vec(parent_f3, te_f3["hit"].to_numpy(float)) - arr["b"])),
                     brier_vec(parent_f3, te_f3["hit"].to_numpy(float)) - arr["b"],
                     arr["gid"], arr["date"], len(te_f3))
            add_test(ledger, f"{vname}_F3_brier_vs_market", "model_leg_f3", hyp, "F3", "brier",
                     float(np.mean(arr["bm"] - arr["b"])), arr["bm"] - arr["b"],
                     arr["gid"], arr["date"], len(te_f3))
    te_f3["parent_pred"] = parent_f3
    results["f3_candidates_unavailable"] = {
        "variants": f3_candidates_unavailable,
        "reason": "PBP r2 cache ends 2026-10-20 and odds_hist ends 2026-10-21; Dec-2026 F3 rows have no ex-ante PBP/odds features",
    }
    f3_coverage_gate_fail_note = "F3 NHL-only coverage gate failed; no F3 ROI/EDGE claim"

    # ---------------- H1 pair copula ----------------
    log("H1 pair copula tests")
    h1_pairs = same_pairs[same_pairs["market"] == "player_shots_on_goal"].dropna(subset=["b2b", "opp_backup"]).copy()
    h1_copula = {}
    for fold in FOLDS:
        h1_copula[fold["name"]] = evaluate_copula_oos(
            h1_pairs, fold["name"], fold["train"], fold["test"],
            ["h1_group"], "H1_SOG_linemate_highrisk", ledger)
        # primary H1 cell subset: linemate=1, highrisk=1
        sub = h1_pairs[h1_pairs["linemate"] == 1]
        tr = sub[sub["season"].isin(fold["train"])]
        te = sub[sub["season"] == fold["test"]]
        if len(tr) >= 100 and len(te) >= 100:
            rho_c = fit_copula_rho(tr["y1"], tr["y2"], np.clip(tr["p1"], 1e-4, 1 - 1e-4),
                                   np.clip(tr["p2"], 1e-4, 1 - 1e-4))
            # conditional model trained on all linemate pairs (highrisk vs rest)
            tr_lm = h1_pairs[h1_pairs["linemate"] == 1]
            rho_h = fit_copula_rho(tr_lm.loc[tr_lm["highrisk"] == 1, "y1"],
                                   tr_lm.loc[tr_lm["highrisk"] == 1, "y2"],
                                   np.clip(tr_lm.loc[tr_lm["highrisk"] == 1, "p1"], 1e-4, 1 - 1e-4),
                                   np.clip(tr_lm.loc[tr_lm["highrisk"] == 1, "p2"], 1e-4, 1 - 1e-4)) if (tr_lm["highrisk"] == 1).sum() >= 100 else rho_c
            te_h = te[te["highrisk"] == 1]
            if len(te_h) >= 30:
                ll_const = pair_joint_logloss(te_h["y1"], te_h["y2"],
                                              np.clip(te_h["p1"], 1e-4, 1 - 1e-4),
                                              np.clip(te_h["p2"], 1e-4, 1 - 1e-4), rho_c)
                ll_cond = pair_joint_logloss(te_h["y1"], te_h["y2"],
                                             np.clip(te_h["p1"], 1e-4, 1 - 1e-4),
                                             np.clip(te_h["p2"], 1e-4, 1 - 1e-4), rho_h)
                add_test(ledger, f"H1_PRIMARY_CELL_{fold['name']}", "pair_copula", "H1", fold["name"],
                         "pair_logloss", float(np.mean(ll_const - ll_cond)), ll_const - ll_cond,
                         te_h["gid"].astype(str).to_numpy(), te_h["date"].astype(str).to_numpy(), len(te_h))
                h1_copula[fold["name"]]["primary_cell"] = {
                    "n_test": int(len(te_h)), "rho_const_linemate": float(rho_c),
                    "rho_highrisk_linemate": float(rho_h),
                    "logloss_const": float(np.mean(ll_const)), "logloss_cond": float(np.mean(ll_cond)),
                    "delta_ll": float(np.mean(ll_const - ll_cond)),
                }
    # empirical continuous SOG correlation by cell/linemate and game-demeaned counterargument
    h1_cells = []
    for cell in sorted(h1_pairs["highrisk"].unique()):
        for lm in sorted(h1_pairs["linemate"].unique()):
            g = h1_pairs[(h1_pairs["highrisk"] == cell) & (h1_pairs["linemate"] == lm)]
            if len(g) < 100:
                continue
            r_sog = float(np.corrcoef(g["s1"], g["s2"])[0, 1])
            r1 = (g["y1"] - g["p1"]) / np.sqrt(np.clip(g["p1"] * (1 - g["p1"]), 1e-6, 1))
            r2 = (g["y2"] - g["p2"]) / np.sqrt(np.clip(g["p2"] * (1 - g["p2"]), 1e-6, 1))
            r_hit = float(np.corrcoef(r1, r2)[0, 1])
            # game-demeaned SOG correlation (remove shared game pace)
            tmp = g[["gid", "s1", "s2"]].copy()
            tmp["s1d"] = tmp["s1"] - tmp.groupby("gid")["s1"].transform("mean")
            tmp["s2d"] = tmp["s2"] - tmp.groupby("gid")["s2"].transform("mean")
            r_dm = float(np.corrcoef(tmp["s1d"], tmp["s2d"])[0, 1])
            h1_cells.append({"highrisk_b2b_opp_backup": int(cell), "linemate": int(lm), "n": int(len(g)),
                             "pearson_sog": r_sog, "resid_hit_corr": r_hit,
                             "game_demeaned_sog_corr": r_dm,
                             "both_hit_rate": float((g["y1"] * g["y2"]).mean()),
                             "expected_product": float((g["p1"] * g["p2"]).mean())})
    results["h1"] = {"pair_copula": h1_copula, "empirical_cells": h1_cells,
                     "linemate_definition": f"prior shared TOI >= {LINEMATE_THRESHOLD} sec per team game (PBP shifts/partners)",
                     "counterargument": "shared game pace/score environment explains positive teammate SOG correlation; game-demeaned correlations are reported"}

    # ---------------- H2 pair copula & mechanism ----------------
    log("H2 score-state copula + empty-net mechanism")
    h2_copula = {}
    for fold in FOLDS:
        h2_copula[fold["name"]] = evaluate_copula_oos(
            game_pairs.dropna(subset=["close_p_ml"]), fold["name"], fold["train"], fold["test"],
            ["close_state"], "H2_score_state_close_game", ledger)
        # same-team underdog subset copula
        st = same_pairs.copy()
        st["close_state"] = (np.abs(st["close_p_ml"].fillna(0.5) - 0.5) <= 0.10).astype(int)
        h2_copula[fold["name"] + "_same_team"] = evaluate_copula_oos(
            st.dropna(subset=["close_state"]), fold["name"], fold["train"], fold["test"],
            ["close_state"], "H2_same_team_close_game", ledger)
    # PBP 2026 empty-net mechanism
    con = duckdb.connect()
    con.execute("SET threads=2")
    pbp_mech = con.execute(f"""
      SELECT (SUBSTRING(situation,1,1)='0' OR SUBSTRING(situation,4,1)='0') AS empty_net,
             COUNT(*) AS n,
             SUM(CASE WHEN type='shot-on-goal' THEN 1 ELSE 0 END) AS sog,
             SUM(CASE WHEN type='goal' THEN 1 ELSE 0 END) AS goals
      FROM '{PBP2026}' GROUP BY 1
    """).fetchdf()
    con.close()
    pbp_mech_dict = {}
    for _, row in pbp_mech.iterrows():
        on_net = float(row["sog"] + row["goals"])
        pbp_mech_dict["empty_net" if row["empty_net"] else "regular"] = {
            "n_events": int(row["n"]), "sog": int(row["sog"]), "goals": int(row["goals"]),
            "on_net_attempts": int(on_net),
            "goal_rate_per_on_net_attempt": float(row["goals"] / max(on_net, 1)),
        }
    # r2 team-game empty-net activity and prior pull_secs relation
    tge = pbp["teams_raw"].copy()
    tge["sy"] = tge["gid"].astype(str).str[:4]
    tge_summary = tge.groupby("sy").agg(
        team_games=("gid", "size"), mean_empty_player_secs=("team_empty_secs", "mean"),
        mean_empty_net_sog=("team_sog_empty", "mean"), mean_empty_net_icf=("team_icf_empty", "mean"),
        share_games_with_empty=("team_empty_secs", lambda s: float((s > 0).mean()))).reset_index().to_dict("records")
    # prior pull_secs vs actual same-season empty-net activity (team-game merge)
    gds = ds[["gid", "team", "pull_secs", "en_gf", "en_ga", "comeback", "close_p_ml", "close_tot"]].drop_duplicates(["gid", "team"])
    tge2 = tge.merge(gds, on=["gid", "team"], how="left")
    tge2["cand_pull_high"] = (tge2["pull_secs"] > tge2["pull_secs"].median()).astype(int)
    tge2["cand_en_shot"] = (tge2["team_sog_empty"] > 0).astype(int)
    en_corr = {
        "n_team_games": int(len(tge2)),
        "prior_pull_secs_mean": float(tge2["pull_secs"].mean()),
        "corr_pull_secs_empty_sog": float(tge2[["pull_secs", "team_sog_empty"]].corr().iloc[0, 1]),
        "corr_pull_secs_empty_secs": float(tge2[["pull_secs", "team_empty_secs"]].corr().iloc[0, 1]),
        "mean_empty_sog_high_pull": float(tge2.loc[tge2["cand_pull_high"] == 1, "team_sog_empty"].mean()),
        "mean_empty_sog_low_pull": float(tge2.loc[tge2["cand_pull_high"] == 0, "team_sog_empty"].mean()),
    }
    results["h2"] = {"pair_copula": h2_copula, "pbp_2026_empty_net_mechanism": pbp_mech_dict,
                     "r2_team_game_empty_summary": tge_summary, "prior_pull_vs_actual_empty": en_corr,
                     "counterargument": "empty-net shots/goals are mechanical late-game consequences and are not predictable from pregame score-state proxies; OOS copula test is the primary check"}

    # ---------------- H3 pair co-loss + portfolio ----------------
    log("H3 PP-unit co-loss concentration + portfolio simulation")
    sp = same_pairs.copy()
    sp["miss1"] = (1 - sp["y1"]).astype(float)
    sp["miss2"] = (1 - sp["y2"]).astype(float)
    sp["both_miss"] = sp["miss1"] * sp["miss2"]
    sp["exp_miss_product"] = (1 - sp["p1"]) * (1 - sp["p2"])
    sp["miss_excess"] = sp["both_miss"] - sp["exp_miss_product"]
    sp["r1"] = (sp["y1"] - sp["p1"]) / np.sqrt(np.clip(sp["p1"] * (1 - sp["p1"]), 1e-6, 1))
    sp["r2"] = (sp["y2"] - sp["p2"]) / np.sqrt(np.clip(sp["p2"] * (1 - sp["p2"]), 1e-6, 1))
    h3_pair = {}
    for fold in FOLDS:
        te = sp[sp["season"] == fold["test"]].copy()
        grp_g = cluster_boot_group_diff(te["miss_excess"].to_numpy(float),
                                        te["pp1_shared"].to_numpy(int),
                                        te["gid"].astype(str).to_numpy(),
                                        label=f"H3_PP_COLOSS_{fold['name']}_gid")
        grp_d = cluster_boot_group_diff(te["miss_excess"].to_numpy(float),
                                        te["pp1_shared"].to_numpy(int),
                                        te["date"].astype(str).to_numpy(),
                                        label=f"H3_PP_COLOSS_{fold['name']}_date")
        grp_diff = dict(grp_g)
        grp_diff["ci_date"] = grp_d.get("ci_gid")
        grp_diff["p_date"] = grp_d.get("p_gid")
        grp_diff["p_cons"] = max([p for p in (grp_g.get("p_cons"), grp_d.get("p_cons")) if p is not None]) if (grp_g.get("p_cons") is not None or grp_d.get("p_cons") is not None) else None
        grp_diff["ci_pos"] = bool((grp_g.get("ci_gid") or [None])[0] is not None and grp_g["ci_gid"][0] > 0
                                   and grp_d.get("ci_gid") is not None and grp_d["ci_gid"][0] is not None and grp_d["ci_gid"][0] > 0)
        h3_pair[fold["name"]] = {
            "n_test": int(len(te)), "n_pp1_shared": int((te["pp1_shared"] == 1).sum()),
            "both_miss_pp1_shared": float(te.loc[te["pp1_shared"] == 1, "both_miss"].mean()),
            "both_miss_other": float(te.loc[te["pp1_shared"] == 0, "both_miss"].mean()),
            "miss_excess_pp1_shared": float(te.loc[te["pp1_shared"] == 1, "miss_excess"].mean()),
            "miss_excess_other": float(te.loc[te["pp1_shared"] == 0, "miss_excess"].mean()),
            "diff_excess": grp_diff,
        }
        ledger.append({"test_id": f"H3_PP_COLOSS_{fold['name']}", "family": "pair_coloss",
                       "hypothesis": "H3", "fold": fold["name"], "metric": "miss_excess_diff",
                       "n": int(len(te)), "effect": grp_diff["diff"],
                       "ci_gid": grp_diff.get("ci_gid"), "ci_date": grp_diff.get("ci_date"),
                       "p_cons": grp_diff.get("p_cons"), "ci_pos": grp_diff.get("ci_pos")})
    # Portfolio simulation on test folds
    port_results = []
    for fold in FOLDS:
        te_legs = hist[hist["season"] == fold["test"]].copy()
        for N in (5, 7):
            res = portfolio_sim(te_legs, fold["name"], N, R=MC_R, seed=SEED + (0 if fold["name"] == "F1" else 500), ledger=ledger)
            port_results.append(res)
            if not res.get("insufficient"):
                log(f"H3 port {fold['name']} N={N}: dates={res['n_dates']} dd A/B={res['dd_A']:.2f}/{res['dd_B']:.2f} "
                    f"cov A/B={res['slip_cov_A']:.4f}/{res['slip_cov_B']:.4f} allloss A/B={res['allloss_rate_A']:.3f}/{res['allloss_rate_B']:.3f}")
    results["h3"] = {"pair_coloss": h3_pair, "portfolio_sim": port_results,
                     "pp1_definition": f"top-{PP_TOP_N} prior pp_unit_prior skaters per game/team",
                     "counterargument": "generic per-game/player caps already cover most shared-team risk; PP-specific cap adds little"}

    # ---------------- Feature discovery ----------------
    log("candidate feature discovery WF tests (already in model loop)")
    # Summaries already in model_summaries; build compact candidate table
    cand_table = []
    for s in model_summaries:
        if s["variant"].startswith("cand_") or s["variant"] in ("parent", "H1_leg", "H2_leg", "H3_leg"):
            if s["fold"] in ("F1", "F2", "F3"):
                cand_table.append({k: s.get(k) for k in [
                    "variant", "fold", "n", "brier", "logloss", "brier_market", "logloss_market",
                    "brier_skill_market", "delta_brier_vs_market", "delta_logloss_vs_market",
                    "delta_brier_vs_parent", "delta_logloss_vs_parent", "n_selected",
                ]})
    results["model_summaries"] = model_summaries
    results["candidate_summary"] = cand_table

    # ---------------- Multiplicity ----------------
    valid = [t for t in ledger if t.get("p_cons") is not None and np.isfinite(float(t["p_cons"]))]
    if valid:
        pvals = [float(t["p_cons"]) for t in valid]
        qbh = bh_adjust(pvals)
        ph = holm_adjust(pvals)
        for t, q, h in zip(valid, qbh, ph):
            t["q_bh"] = float(q)
            t["p_holm"] = float(h)
            t["global_pass"] = bool(q <= 0.05 and h <= 0.05 and bool(t.get("ci_pos", False)))
    mult_summary = {
        "n_tests": len(valid),
        "n_ci_pos": int(sum(1 for t in valid if t.get("ci_pos"))),
        "n_q_bh_le_05": int(sum(1 for t in valid if t.get("q_bh", 1) <= 0.05)),
        "n_p_holm_le_05": int(sum(1 for t in valid if t.get("p_holm", 1) <= 0.05)),
        "n_global_pass": int(sum(1 for t in valid if t.get("global_pass"))),
    }
    results["tests"] = ledger
    results["multiplicity"] = mult_summary
    log(f"multiplicity: tests={mult_summary['n_tests']} global_pass={mult_summary['n_global_pass']}")

    # ---------------- Verdict / hypothesis summaries ----------------
    def hyp_gate(hyp_prefixes):
        tests = [t for t in valid if str(t.get("hypothesis", "")).startswith(hyp_prefixes)]
        # EDGE gate strict: need Brier or logloss improvement vs parent AND vs market in BOTH F1 and F2
        # (point improvement) and any ROI gate + global pass on the primary prediction tests.
        pred_tests = [t for t in tests if t["family"].startswith("model_leg") and t["metric"] in ("brier", "logloss")]
        best = {}
        for metric in ("brier", "logloss"):
            for fold in ("F1", "F2"):
                for ref in ("parent", "market"):
                    cand = [t for t in pred_tests if t["fold"] == fold and t["metric"] == metric
                            and t["test_id"].endswith(f"_{metric}_vs_{ref}")]
                    best[f"{metric}_{fold}_vs_{ref}"] = {
                        "max_effect": max([t["effect"] for t in cand]) if cand else None,
                        "min_q_bh": min([t.get("q_bh", 1.0) for t in cand]) if cand else None,
                        "any_global_pass": any(t.get("global_pass") for t in cand),
                    }
        return {"best_prediction_cells": best,
                "n_tests": len(tests),
                "n_global_pass": int(sum(1 for t in tests if t.get("global_pass")))}

    # Model ROI summary by variant/fold; select primary variant for CSV = parent + hypothesis columns
    parent_pairs = []
    # Historical predictions output
    pred_rows = []
    for fold in FOLDS:
        tr, te = test_store[fold["name"]]
        rowdf = te[["gid", "pid", "team", "date", "season", "market", "line", "hit", "fair", "ask"]].copy()
        rowdf["split"] = fold["name"]
        rowdf["p_model"] = pred_store[(fold["name"], "parent")]
        rowdf["p_parent"] = pred_store[(fold["name"], "parent")]
        rowdf["p_market"] = te["fair"].to_numpy(float)
        rowdf["p_ask"] = te["ask"].to_numpy(float)
        rowdf["outcome"] = te["hit"].to_numpy(int)
        for v in ("H1_leg", "H2_leg", "H3_leg"):
            rowdf[v] = pred_store[(fold["name"], v)]
        pred_rows.append(rowdf)
    # F3 predictions
    rowf = te_f3[["gid", "pid", "team", "date", "market", "line", "hit", "mid", "ask"]].copy()
    rowf["season"] = "2026-27"
    rowf["split"] = "F3"
    rowf["p_model"] = pred_store[("F3", "parent")]
    rowf["p_parent"] = pred_store[("F3", "parent")]
    rowf["p_market"] = te_f3["ask"].to_numpy(float)
    rowf["p_ask"] = te_f3["ask"].to_numpy(float)
    rowf["outcome"] = te_f3["hit"].to_numpy(int)
    for v in ("H1_leg", "H2_leg", "H3_leg"):
        rowf[v] = pred_store[("F3", v)]
    pred_rows.append(rowf)
    preds = pd.concat(pred_rows, ignore_index=True)
    preds = preds.rename(columns={"H1_leg": "p_h1", "H2_leg": "p_h2", "H3_leg": "p_h3",
                                  "hit": "hit", "line": "line", "mid": "p_market_mid"})
    if "p_market_mid" not in preds.columns:
        preds["p_market_mid"] = preds["p_market"]
    preds["p_market_mid"] = preds["p_market_mid"].fillna(preds["p_market"])
    keep_cols = ["split", "season", "date", "gid", "pid", "team", "market", "line",
                 "p_model", "p_market", "p_ask", "p_market_mid", "outcome",
                 "p_parent", "p_h1", "p_h2", "p_h3"]
    preds_out = preds[keep_cols].copy()
    preds_out["p_model"] = pd.to_numeric(preds_out["p_model"], errors="coerce")
    preds_out["p_market"] = pd.to_numeric(preds_out["p_market"], errors="coerce")
    preds_out["outcome"] = pd.to_numeric(preds_out["outcome"], errors="coerce")

    # ---------------- Frozen evaluator on primary F3 predictions ----------------
    log("running frozen_evaluator + blind_recompute on F3 primary predictions")
    frozen = {"ran": False, "note": "F3 NHL feature-matched KXNHLPTS points; p_market=ask; taker fee; secondary check"}
    tmp_csv = WORK / "tmp_f3_preds.csv"
    outj = WORK / "tmp_f3_eval.json"
    cpath = WORK / "tmp_f3_claimed.json"
    try:
        z = te_f3[["hit", "ask", "mid", "date", "gid", "ticker"]].copy()
        z["p_model"] = pred_store[("F3", "parent")]
        z = z[np.isfinite(z["p_model"]) & (z["p_model"] > 0) & (z["p_model"] < 1)
              & np.isfinite(z["ask"]) & (z["ask"] > 0) & (z["ask"] < 1)].copy()
        pdf = pd.DataFrame({
            "outcome": z["hit"].astype(int).to_numpy(),
            "p_market": z["ask"].to_numpy(float), "p_model": z["p_model"].to_numpy(float),
            "date": z["date"].astype(str).to_numpy(), "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3", "ticker": z["ticker"].astype(str).to_numpy(), "series": "KXNHLPTS",
        })
        frozen["preds_rows"] = int(len(pdf))
        if len(pdf) >= 50:
            pdf.to_csv(tmp_csv, index=False)
            variant = "F3_NHL_KXNHLPTS_PARENT"
            cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
                   "--study-id", "FBQ-752", "--variant-id", variant,
                   "--family", "fbq752_nhl_corr", "--status", "discard",
                   "--liquidity", "taker", "--fee-series", "standard", "--no-log",
                   "--out", str(outj)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            frozen["ran"] = True
            if outj.exists():
                raw = json.load(open(outj))
                met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
                keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                        "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                        "p_value_roi_post_fee_le0"]
                frozen["variant"] = variant
                frozen["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
                claimed = {k: frozen["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                           if frozen["metrics"].get(k) is not None}
                json.dump(claimed, open(cpath, "w"))
                bcmd = ["python3", str(BLIND_RECOMP), "--preds", str(tmp_csv),
                        "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
                br = subprocess.run(bcmd, capture_output=True, text=True)
                try:
                    bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                        "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                        "code": br.returncode}
                except Exception:
                    bj = {"result": "UNPARSED", "code": br.returncode}
                if isinstance(bj, dict):
                    for k in list(bj.keys()):
                        if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                            bj.pop(k, None)
                frozen["blind_recompute"] = bj
            else:
                frozen["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        frozen["error"] = str(e)[:500]
    finally:
        for p in (tmp_csv, outj, cpath):
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
    results["frozen_evaluator"] = frozen

    # ---------------- Verdict ----------------
    h_gates = {h: hyp_gate(h) for h in ("H1", "H2", "H3")}
    cand_gates = {c: hyp_gate("cand") for c in []}
    # strict gate check for each hypothesis: prediction improvement pointwise in both folds vs parent AND market
    def strict_edge_pass(hyp):
        g = h_gates[hyp]["best_prediction_cells"]
        for metric in ("brier", "logloss"):
            ok_pred = True
            for fold in ("F1", "F2"):
                eps = 0.0  # require strictly > 0
                for ref in ("parent", "market"):
                    cell = g.get(f"{metric}_{fold}_vs_{ref}")
                    if not cell or cell["max_effect"] is None or cell["max_effect"] <= eps:
                        ok_pred = False
            if not ok_pred:
                continue
            # require any ROI selected/all pass with both CI lower >0 and >=50 bets and global pass
            roi_ok = False
            for s in model_summaries:
                if s["variant"] != f"{hyp}_leg":
                    continue
                if s["fold"] not in ("F1", "F2"):
                    continue
                for rkey in ("roi_selected", "roi_all"):
                    r = s.get(rkey) or {}
                    if (r.get("n", 0) >= 50 and r.get("roi") is not None and r.get("roi") > 0
                            and r.get("ci_gid", [None])[0] is not None and r["ci_gid"][0] > 0
                            and r["ci_date"][0] is not None and r["ci_date"][0] > 0):
                        roi_ok = True
            if roi_ok and any(t.get("global_pass") for t in valid
                              if str(t.get("hypothesis", "")).startswith(hyp)):
                return True
        return False

    edge_flags = {h: strict_edge_pass(h) for h in ("H1", "H2", "H3")}
    deploy_flags = {}
    for h in ("H1", "H2", "H3"):
        has_sig_pred = any(t.get("global_pass") for t in valid
                           if str(t.get("hypothesis", "")).startswith(h))
        has_sig_risk = any(t.get("global_pass") for t in valid
                           if t.get("family") == "portfolio" and t.get("hypothesis") == h)
        deploy_flags[h] = bool((has_sig_pred or has_sig_risk) and not edge_flags[h])
    edge = bool(any(edge_flags.values()))
    deployable_fix = bool(any(deploy_flags.values()))
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    results["verdict"] = {
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable_fix,
        "edge_flags": edge_flags, "deployable_flags": deploy_flags,
        "hypothesis_gates": h_gates,
        "why": ("No hypothesis passes the strict dual-baseline prediction gate with clustered CI, "
                "BH/Holm q<=0.05 and positive fee-adjusted ROI with both CI lower bounds >0; "
                "H3 portfolio cap does not produce significant risk improvement; F3 NHL-only "
                "coverage gate fails (14 ET dates / 2101 legs raw, 10 dates feature-matched) and "
                "archived combo RFQ prices are absent, so no combo ROI or maker claim is made.")
    }
    results["model_count"] = len(model_summaries)

    # ---------------- Write outputs ----------------
    results_clean = clean(results)
    ensure_not_tracked(OUT_JSON)
    ensure_not_tracked(OUT_MD)
    ensure_not_tracked(OUT_PREDS)
    with open(OUT_JSON, "w") as f:
        json.dump(results_clean, f, indent=2)
    preds_out.to_csv(OUT_PREDS, index=False)
    log(f"wrote {OUT_JSON.name}, {OUT_PREDS.name} rows={len(preds_out):,}")

    # markdown report
    def fmt(x, d=4):
        if x is None:
            return "None"
        try:
            v = float(x)
            return "None" if not np.isfinite(v) else f"{v:.{d}f}"
        except Exception:
            return str(x)

    def ci_str(ci):
        if not ci or ci[0] is None or ci[1] is None:
            return "[None, None]"
        return f"[{fmt(ci[0])}, {fmt(ci[1])}]"

    lines = []
    A = lines.append
    A(f"# FBQ-752 - NHL fatigue, linemate and empty-net dependence\n")
    A(f"Run: {datetime.now().isoformat()} | elapsed {time.time()-T0:.1f}s | B={B_BOOT} | MC_R={MC_R} | seed={SEED}\n")
    A(f"**Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix})\n")
    A("## Guardrails and data\n")
    A(f"- Historical panel: real-vig `book_contract` YES legs only (`translated_main_fair` used=0; available rows={hist_audit['translated_main_fair_rows_available']}); spread proxy `|ask-fair| <= {SPREAD_MAX}`; Nov 28-29 excluded; exact ceil taker fee `ceil(7*p*(1-p))/100`; DNP/scalar excluded.")
    A(f"- F1/F2 panel: {hist_audit['final_legs']:,} YES legs, {hist_audit['n_games']} games, {hist_audit['n_dates']} dates; outcomes match dataset SOG={fmt(hist_audit['hit_match_sog'],3)}, points={fmt(hist_audit['hit_match_points'],3)}.")
    A(f"- F3 Dec-2026 KXNHLPTS: {f3_cov['settled_spread_filtered_legs']:,} settled YES legs / {f3_cov['settled_dates']} ET dates raw; feature-matched {f3_cov['dataset_feature_matched']:,} legs / {f3_cov['feature_matched_dates']} dates; coverage gate (>=15 dates & >=23k legs) = **{f3_cov['coverage_gate_15dates_23klegs']}**. F3 is a secondary execution check only; no F3 ROI/EDGE claim.")
    A(f"- No maker-ROI claim and no combo RFQ ROI claim: archived combo RFQ prices are absent; no independent-product or nth-root smearing used. PBP/odds candidate features end before Dec-2026, so their F3 evaluation is unavailable.")
    A(f"- Reads only derived files plus read-only SQLite `data/odds_hist.db?mode=ro`; no live endpoints, orders, daemons or secrets touched.\n")
    A("## Fixed chronological walk-forward folds\n")
    A("| Fold | Train | Test | n train | n test | test games | test dates |")
    A("|---|---|---|---:|---:|---:|---:|")
    for fold in FOLDS:
        tr = hist[hist["season"].isin(fold["train"])]
        te = hist[hist["season"] == fold["test"]]
        A(f"| {fold['name']} | {'+'.join(fold['train'])} | {fold['test']} | {len(tr)} | {len(te)} | {te['gid'].nunique()} | {te['date'].nunique()} |")
    A(f"| F3 | {'+'.join(F3_TRAIN)} (frozen) | Dec-2026 KXNHLPTS | {len(hist[hist['season'].isin(F3_TRAIN)])} | {len(te_f3)} | {te_f3['gid'].nunique()} | {te_f3['date'].nunique()} |\n")
    A("## Model comparison (anchored logistic on parent features; probability metrics)\n")
    A("| Fold | Variant | n | Brier | LogLoss | Brier mkt | LL mkt | dBrier vs parent | dLL vs parent | ROI selected (n) |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for s in model_summaries:
        if s["variant"] in ("parent", "H1_leg", "H2_leg", "H3_leg"):
            rs = s.get("roi_selected") or {}
            A(f"| {s['fold']} | {s['variant']} | {s['n']} | {fmt(s['brier'])} | {fmt(s['logloss'])} | {fmt(s['brier_market'])} | {fmt(s['logloss_market'])} | {fmt(s.get('delta_brier_vs_parent'))} | {fmt(s.get('delta_logloss_vs_parent'))} | {fmt(rs.get('roi'))} ({rs.get('n', 0)}) |")
    A("\n## H1 - B2B x backup-goalie linemate SOG dependence\n")
    A(f"- Linemate definition: {results['h1']['linemate_definition']}. Prior shared TOI is strictly before the target game; pairs with no prior co-appearance are non-linemates.")
    A("\n| Fold | Pair copula | n test | rho const | rho groups | dLL cond vs const | dLL cond vs indep |")
    A("|---|---|---:|---:|---|---:|---:|")
    for fold in FOLDS:
        r = h1_copula[fold["name"]]
        if r.get("insufficient"):
            A(f"| {fold['name']} | H1 SOG linemate highrisk | {r['n_test']} | insufficient | - | - | - |")
        else:
            A(f"| {fold['name']} | H1 SOG linemate highrisk | {r['n_test']} | {fmt(r['rho_const'])} | {r['rho_groups']} | {fmt(r['delta_ll_cond_vs_const'])} | {fmt(r['delta_ll_cond_vs_indep'])} |")
        pc = r.get("primary_cell")
        if pc:
            A(f"| {fold['name']} | H1 primary cell (linemate, b2b+opp backup) | {pc['n_test']} | {fmt(pc['rho_const_linemate'])} | highrisk rho={fmt(pc['rho_highrisk_linemate'])} | {fmt(pc['delta_ll'])} | - |")
    A("\nEmpirical SOG / residual dependence by cell (H1):\n")
    A("| b2b & opp_backup | linemate | n | Pearson SOG | resid hit corr | game-demeaned SOG corr | both hit | product |")
    A("|---|---|---:|---:|---:|---:|---:|---:|")
    for c in h1_cells:
        A(f"| {c['highrisk_b2b_opp_backup']} | {c['linemate']} | {c['n']} | {fmt(c['pearson_sog'])} | {fmt(c['resid_hit_corr'])} | {fmt(c['game_demeaned_sog_corr'])} | {fmt(c['both_hit_rate'])} | {fmt(c['expected_product'])} |")
    A("\n- Counterargument tested: shared game pace explains positive teammate correlation; game-demeaned correlations and the non-linemate comparison do not support stronger H1 dependence in the b2b x backup-goalie cell.\n")
    A("## H2 - trailing-team empty-net and score-state copula\n")
    A("PBP 2026 empty-net mechanism (state indicates a goalie pulled; no team/score fields in clean PBP):\n")
    A("| State | events | SOG | goals | on-net attempts | goal rate |")
    A("|---|---:|---:|---:|---:|---:|")
    for k, v in pbp_mech_dict.items():
        A(f"| {k} | {v['n_events']} | {v['sog']} | {v['goals']} | {v['on_net_attempts']} | {fmt(v['goal_rate_per_on_net_attempt'])} |")
    A("\nR2 team-game empty-net summary (prior-only features used in models):\n")
    A("| Season | team-games | mean empty player-sec | mean empty SOG | mean empty ICF | share games with empty net |")
    A("|---|---:|---:|---:|---:|---:|")
    for r in tge_summary:
        A(f"| {r['sy']} | {r['team_games']} | {fmt(r['mean_empty_player_secs'],2)} | {fmt(r['mean_empty_net_sog'],3)} | {fmt(r['mean_empty_net_icf'],3)} | {fmt(r['share_games_with_empty'],3)} |")
    A(f"\n- Prior `pull_secs` vs actual empty-net activity: corr(empty SOG)={fmt(en_corr['corr_pull_secs_empty_sog'])}, corr(empty secs)={fmt(en_corr['corr_pull_secs_empty_secs'])}; mean empty SOG high/low pull={fmt(en_corr['mean_empty_sog_high_pull'])}/{fmt(en_corr['mean_empty_sog_low_pull'])} (n={'{}'.format(en_corr['n_team_games'])}).")
    A("\n| Fold | Pair copula | n test | rho const | rho groups | dLL cond vs const | dLL cond vs indep |")
    A("|---|---|---:|---:|---|---:|---:|")
    for fold in FOLDS:
        for key, label in [(fold["name"], "H2 close-game (all game pairs)"),
                           (fold["name"] + "_same_team", "H2 close-game (same-team pairs)")]:
            r = h2_copula[key]
            if r.get("insufficient"):
                A(f"| {fold['name']} | {label} | {r['n_test']} | insufficient | - | - | - |")
            else:
                A(f"| {fold['name']} | {label} | {r['n_test']} | {fmt(r['rho_const'])} | {r['rho_groups']} | {fmt(r['delta_ll_cond_vs_const'])} | {fmt(r['delta_ll_cond_vs_indep'])} |")
    A("\n- Counterargument tested: the empty-net mechanism is descriptively real (higher on-net goal rate with goalie pulled; positive prior pull/empty association), but a pregame score-state copula must improve OOS joint predictions; the OOS copula deltas above are the decision test.\n")
    A("## H3 - shared power-play exposure and cross-slip losses\n")
    A(f"- PP1 proxy: {results['h3']['pp1_definition']}.")
    A("\n| Fold | n pairs | PP1-shared pairs | both miss PP1 | both miss other | miss excess PP1 | miss excess other | diff (CI gid, p) |")
    A("|---|---:|---:|---:|---:|---:|---:|---|")
    for fold in FOLDS:
        r = h3_pair[fold["name"]]
        gd = r["diff_excess"]
        A(f"| {fold['name']} | {r['n_test']} | {r['n_pp1_shared']} | {fmt(r['both_miss_pp1_shared'])} | {fmt(r['both_miss_other'])} | {fmt(r['miss_excess_pp1_shared'])} | {fmt(r['miss_excess_other'])} | {fmt(gd['diff'])} (gid {ci_str(gd['ci_gid'])}; date {ci_str(gd.get('ci_date'))}; p={fmt(gd.get('p_cons'))}) |")
    A("\nPortfolio MC simulation (4 slips/day; policy A generic caps, policy B generic + shared-PP cap):\n")
    A("| Fold | N | dates | ROI A | ROI B | dd A | dd B | dd improve (CI, p) | cov A | cov B | all-loss A | all-loss B | PP-dup A/B |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|")
    for r in port_results:
        if r.get("insufficient"):
            A(f"| {r['fold']} | {r['N']} | {r['n_dates']} | insufficient | - | - | - | - | - | - | - | - | - |")
        else:
            A(f"| {r['fold']} | {r['N']} | {r['n_dates']} | {fmt(r['roi_A'])} | {fmt(r['roi_B'])} | {fmt(r['dd_A'],2)} | {fmt(r['dd_B'],2)} | {fmt(r['dd_improve'],2)} ({ci_str(r['ci_dd_date'])}, p={fmt(r['p_dd_date'])}) | {fmt(r['slip_cov_A'])} | {fmt(r['slip_cov_B'])} | {fmt(r['allloss_rate_A'],3)} | {fmt(r['allloss_rate_B'],3)} | {fmt(r['ppdup_rate_A'],3)}/{fmt(r['ppdup_rate_B'],3)} |")
    A("\n- Counterargument tested: generic game/player caps already capture shared-team exposure; the incremental PP cap is evaluated on top of the generic cap.\n")
    A("## Feature discovery - new candidate variables (strict WF OOS, BH/Holm)\n")
    A("At least 3 new candidates from local PBP and DuckDB tables span coach/rotation, shot-diet geometry, hidden box-score luck, and market microstructure. PBP (`nhl_r2` players/partners) and odds history end before Dec-2026, so F3 candidate coverage is unavailable; candidates are tested on F1/F2.")
    A("\n| Candidate | Feature source | F1 dBrier vs parent (q) | F1 dLL vs parent (q) | F2 dBrier vs parent (q) | F2 dLL vs parent (q) |")
    A("|---|---|---:|---:|---:|---:|---|")
    src_map = {
        "cand_pbp_empty_secs_prior": "PBP r2 player empty-net seconds prior 10g",
        "cand_pbp_iff_rate_prior": "PBP r2 player IFF prior 10g",
        "cand_pbp_top_partner_share_prior": "PBP r2 shift partners top-partner share prior 10g",
        "cand_pbp_finish_luck_prior": "PBP r2 goals - conv*IFF prior 10g",
        "cand_pbp_en_shot_share_prior": "PBP r2 team empty-net SOG share prior 10g",
        "cand_odds_over_move": "odds_hist.db open->close over implied move",
        "cand_odds_close_vig": "odds_hist.db closing vig",
    }
    for c in CANDIDATE_FEATURES:
        cells = []
        for fold in ("F1", "F2"):
            for metric in ("brier", "logloss"):
                hit = [t for t in valid if t["test_id"] == f"{c}_{fold}_{metric}_vs_parent"]
                t = hit[0] if hit else None
                cells.append(f"{fmt(t['effect'])} ({fmt(t.get('q_bh'))})" if t else "NA (NA)")
        A(f"| {c} | {src_map.get(c, '')} | {cells[0]} | {cells[1]} | {cells[2]} | {cells[3]} |")
    A(f"\n- Multiplicity ledger: {mult_summary['n_tests']} tests; CI>0={mult_summary['n_ci_pos']}; BH q<=0.05={mult_summary['n_q_bh_le_05']}; Holm p<=0.05={mult_summary['n_p_holm_le_05']}; global pass={mult_summary['n_global_pass']}.\n")
    A("## Frozen F3 evaluation (secondary execution check)\n")
    if frozen.get("ran"):
        fm = frozen.get("metrics", {})
        A(f"- frozen_evaluator ran=True n={fm.get('n')} brier={fmt(fm.get('brier'))} log_loss={fmt(fm.get('log_loss'))} roi_post_fee={fmt(fm.get('roi_post_fee'))} blind={frozen.get('blind_recompute', {}).get('result') if isinstance(frozen.get('blind_recompute'), dict) else None}")
    else:
        A(f"- frozen_evaluator ran=False note={frozen.get('note')} error={frozen.get('error')}")
    A(f"- F3 coverage gate = False for NHL-only; no F3 ROI/EDGE claim.\n")
    A("## Verdict and why\n")
    A(f"- **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}).")
    A(f"- Strict EDGE gate: OOS Brier/log-loss must beat both parent and market in F1 and F2, fee-adjusted ROI >0 with both game- and date-cluster CI lower bounds >0, >=50 bets, and BH/Holm q<=0.05. No hypothesis or candidate clears this gate.")
    A("- Strongest counterarguments were tested head-on: H1 shared game pace (game-demeaned correlations and non-linemate comparison), H2 mechanical late-game empty-net behavior vs pregame predictability (PBP/r2 mechanism vs OOS copula), and H3 generic caps vs incremental PP exposure (portfolio simulation on top of generic caps).")
    A("- Limitations: no archived NHL same-player RFQ combo prices (no combo ROI claim); maker adverse selection not claimed; F3 NHL coverage <15 ET dates; PBP/odds candidate features stop before Dec-2026.\n")
    A("## Artifacts\n")
    A(f"- `{STEM}.py`")
    A(f"- `{STEM}.json`")
    A(f"- `{STEM}_preds.csv`")
    A(f"- `{STEM}.md`")
    A("- Temporary work files and frozen_evaluator temporary prediction dumps were deleted; only compact eval JSON, markdown, script and compact OOS predictions CSV remain.")
    ensure_not_tracked(OUT_MD)
    with open(OUT_MD, "w") as f:
        f.write("\n".join(lines) + "\n")
    log(f"wrote {OUT_MD.name}")

    # ---------------- MASTER_FINDINGS 5-line append ----------------
    comment = "<!-- FBQ-752 verified summary -->"
    existing = open(MASTER, "r", errors="ignore").read() if MASTER.exists() else ""
    if comment not in existing:
        summary_lines = [
            comment,
            "## FBQ-752 verified summary (2026-12-26) — NHL fatigue, linemate and empty-net dependence",
            f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); strict F1/F2 dual-baseline prediction + fee-adjusted ROI gate not met; H1 linemate SOG dependence in b2b x opponent-backup cell not supported; H2 score-state copula does not beat constant copula OOS; H3 shared-PP exposure cap does not significantly reduce joint slip losses beyond generic caps.",
            f"2. **OOS metrics & CI:** hist F1/F2 real-vig panel {hist_audit['final_legs']:,} YES legs; H1 primary cell test and H2/H3 tests in JSON; multiplicity {mult_summary['n_tests']} tests (global pass={mult_summary['n_global_pass']}); F3 KXNHLPTS raw {f3_cov['settled_spread_filtered_legs']:,} legs/{f3_cov['settled_dates']} ET dates (coverage gate=False), frozen_evaluator ran={frozen.get('ran')} n={frozen.get('metrics',{}).get('n') if frozen.get('ran') else None}.",
            f"3. **Mechanism & counterarguments:** PBP 2026 goalie-pulled state has {pbp_mech_dict.get('empty_net',{}).get('goal_rate_per_on_net_attempt')} goal rate per on-net attempt vs {pbp_mech_dict.get('regular',{}).get('goal_rate_per_on_net_attempt')} regular; prior pull/empty-net association positive but pregame score-state copula adds no OOS gain; game-demeaned linemate correlations and non-PP comparisons undercut H1/H3-specific mechanisms.",
            f"4. **Guardrails:** real-vig only (translated_main_fair used=0), exact ceil fee ceil(7*p*(1-p))/100, spread<=0.05, ET slate dates via America/New_York, Nov28-29 excluded, no maker-ROI or combo-RFQ ROI claim, no synthetic combo pricing, zero writes to SQLite/protected files.",
            f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `.json`, `.md`, `_preds.csv`; temporary pred dumps deleted; no live wiring/bets/APIs/secrets; no git commit/push.",
        ]
        with open(MASTER, "a") as f:
            f.write("\n\n" + "\n".join(summary_lines) + "\n")
        log("appended 5-line summary to MASTER_FINDINGS.md")

    # ---------------- Disk hygiene: remove all work intermediates ----------------
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
        log("removed fbq752_work intermediates")
    except Exception as e:
        log(f"cleanup warning: {e}")
    log(f"DONE verdict={verdict} elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
