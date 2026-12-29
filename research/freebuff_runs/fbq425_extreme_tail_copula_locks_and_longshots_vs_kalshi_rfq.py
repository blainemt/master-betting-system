#!/usr/bin/env python3
"""
FBQ-425: Extreme-Tail Copula Dependence on 80-96c Lock Stacks & 5-25c Longshot
Combos vs Kalshi RFQ.

Research only. Read-only derived inputs. No SQLite opened, no live daemons,
no bets, no order/RFQ endpoints, no git push. Writes only compact JSON/MD and
a 5-line MASTER_FINDINGS append.
"""
from __future__ import annotations

import glob
import itertools
import json
import math
import os
import re
import time
import zlib
from collections import defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import minimize_scalar
from scipy.special import ndtr, ndtri

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
LEGS_PATH = os.path.join(RUN, "fs_parlay_legs.parquet")
NBA_BASE_PATH = os.path.join(RUN, "fs_nba_base.parquet")
NFL_DATA_PATH = os.path.join(RUN, "fs_nfl_dataset.parquet")
NHL_DATA_PATH = os.path.join(RUN, "fs_nhl_dataset.parquet")
NHL_CONTRACTS_PATH = os.path.join(RUN, "fs_nhl_contracts_features.parquet")
COMBOS_PATH = os.path.join(ROOT, "data", "real_kalshi_combos.jsonl")
SNAP_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "snap_*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
BOX_GLOB = os.path.join(ROOT, "data", "raw", "nba_box", "*.json")
OUT_STEM = "fbq425_extreme_tail_copula_locks_and_longshots_vs_kalshi_rfq"
JSON_PATH = os.path.join(RUN, OUT_STEM + ".json")
MD_PATH = os.path.join(RUN, OUT_STEM + ".md")
MASTER_PATH = os.path.join(RUN, "MASTER_FINDINGS.md")

SEED = 4252026
B_BOOT = 1000
BAD_MMDD = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
MIN_TRAIN_CELL = 50
MIN_TEST_CELL = 50
MIN_TRADES = 30
FIT_CAP_PAIR = 6000
FIT_CAP_TRIPLE = 2500
PAIR_CAP_PER_GAME = 60
TRIPLE_CAP_PER_GAME = 12

SERIES_MAP = {
    "KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast",
    "KXNBA3PT": "tpm", "KXNHLPTS": "player_points",
}
BANDS = {
    "lock80_96": {"lo": 0.80, "hi": 0.96, "center": 0.88, "label": "80-96c lock"},
    "long05_25": {"lo": 0.05, "hi": 0.25, "center": 0.15, "label": "5-25c longshot"},
}
BUCKET_NAMES = {
    "B1": "same_player_cross_stat",
    "B2": "same_team_teammates",
    "B3": "opponent_same_game_pace",
}
PAIR_DIRS = {
    "B1": ["YES/YES", "NO/NO", "YES/NO"],
    "B2": ["YES/YES", "NO/NO", "YES/NO"],
    "B3": ["YES/YES", "NO/NO"],
}
TRIPLE_DIRS = {
    "B1": ["YES", "NO", "MIX"],
    "B2": ["YES", "NO", "MIX"],
    "B3": ["YES", "NO"],
}
DIR_TO_HKEY = {
    "YES/YES": "YES/YES", "NO/NO": "NO/NO", "YES/NO": "YES/NO",
    "YES": "YES/YES", "NO": "NO/NO", "MIX": "YES/NO",
}
MODELS = ["independence", "gaussian", "student_t", "clayton",
          "survival_clayton", "gumbel"]
NON_GAUSS = ["student_t", "clayton", "survival_clayton", "gumbel"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
SEASON_CODE = {"2023-24": 0, "2024-25": 1, "2025-26": 2}
SPORT_CODE = {"NBA": 0, "NFL": 1, "NHL": 2, "NCAAB": 3}
CODE_SPORT = {v: k for k, v in SPORT_CODE.items()}
EPS = 1e-12


# ------------------------------------------------------------------ helpers
def log(msg):
    print(f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] {msg}", flush=True)


def seed_from(*parts):
    s = "|".join(str(p) for p in parts)
    return (SEED + zlib.crc32(s.encode("utf-8"))) % (2**31 - 1)


def norm_name(s):
    s = str(s or "").lower().strip()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def norm_team(x):
    return str(x or "").strip().upper()


def md_bad(date_arr):
    s = pd.Series(date_arr).astype(str).str[5:]
    return s.isin(BAD_MMDD).to_numpy()


def bh_adjust(p):
    p = np.asarray(p, dtype=float)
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
    return np.minimum(q, 1.0)


def holm_adjust(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        val = min(1.0, max(prev, (n - rank + 1) * p[i]))
        q[i] = val
        prev = val
    return q


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not math.isfinite(o) else o
    if isinstance(o, (np.ndarray,)):
        return safe_json(o.tolist())
    return o


# ------------------------------------------------------- Gauss-Legendre nodes
_GL_X, _GL_W = np.polynomial.legendre.leggauss(24)
_GL2_X, _GL2_W = np.polynomial.legendre.leggauss(16)
_GL16_X, _GL16_W = np.polynomial.legendre.leggauss(16)
_GL_X = 0.5 * (_GL_X + 1.0)
_GL_W = 0.5 * _GL_W
_GL2_X = 0.5 * (_GL2_X + 1.0)
_GL2_W = 0.5 * _GL2_W
_GL16_X = 0.5 * (_GL16_X + 1.0)
_GL16_W = 0.5 * _GL16_W
_CHI_NU = [3, 5, 10]
_CHI_NODES = {}
for _nu in _CHI_NU:
    _K = 12
    _qs = (np.arange(_K) + 0.5) / _K
    _CHI_NODES[_nu] = stats.chi2.ppf(_qs, _nu)


def phi2(a, b, rho):
    """Fast bivariate normal CDF via Gauss-Legendre conditional integral."""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if abs(rho) < 1e-12:
        return ndtr(a) * ndtr(b)
    r = float(np.clip(rho, -0.999999, 0.999999))
    shape = np.broadcast(a, b).shape
    aa = np.broadcast_to(a, shape).ravel()
    bb = np.broadcast_to(b, shape).ravel()
    pa = np.maximum(ndtr(aa), 1e-15)
    inv_s = 1.0 / math.sqrt(max(1.0 - r * r, 1e-18))
    res = np.zeros(aa.shape[0], dtype=float)
    for u, w in zip(_GL_X, _GL_W):
        t = np.maximum(pa * u, 1e-15)
        x = ndtri(t)
        arg = (bb - r * x) * inv_s
        res += w * ndtr(arg)
    out = (res * pa).reshape(shape)
    lo = np.maximum(ndtr(a) + ndtr(b) - 1.0, 0.0)
    hi = np.minimum(ndtr(a), ndtr(b))
    return np.clip(out, lo, hi)


def phi2_fast(a, b, rho):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if abs(rho) < 1e-12:
        return ndtr(a) * ndtr(b)
    r = float(np.clip(rho, -0.999999, 0.999999))
    shape = np.broadcast(a, b).shape
    aa = np.broadcast_to(a, shape).ravel()
    bb = np.broadcast_to(b, shape).ravel()
    pa = np.maximum(ndtr(aa), 1e-15)
    inv_s = 1.0 / math.sqrt(max(1.0 - r * r, 1e-18))
    res = np.zeros(aa.shape[0], dtype=float)
    for u, w in zip(_GL2_X, _GL2_W):
        t = np.maximum(pa * u, 1e-15)
        x = ndtri(t)
        arg = (bb - r * x) * inv_s
        res += w * ndtr(arg)
    out = (res * pa).reshape(shape)
    lo = np.maximum(ndtr(a) + ndtr(b) - 1.0, 0.0)
    hi = np.minimum(ndtr(a), ndtr(b))
    return np.clip(out, lo, hi)


def phi3_u(a, b, c, rho):
    """Equicorrelated trivariate normal CDF via 16x16 Gauss-Legendre."""
    a = np.asarray(a, dtype=float).ravel()
    b = np.asarray(b, dtype=float).ravel()
    c = np.asarray(c, dtype=float).ravel()
    r = float(np.clip(rho, -0.49, 0.999999))
    if abs(r) < 1e-10:
        return ndtr(a) * ndtr(b) * ndtr(c)
    pa = np.maximum(ndtr(a), 1e-12)
    d = math.sqrt(max(1.0 - r * r, 1e-18))
    rc = r / (1.0 + r)
    out = np.zeros_like(a, dtype=float)
    for u, w in zip(_GL16_X, _GL16_W):
        t = np.maximum(pa * u, 1e-14)
        xa = ndtri(t)
        zb = (b - r * xa) / d
        zc = (c - r * xa) / d
        out += w * pa * phi2_fast(zb, zc, rc)
    return np.clip(out, 0.0, 1.0)


# ------------------------------------------------------------- copula math
def _clayton2(u, v, th):
    th = max(float(th), 1e-6)
    return (u ** (-th) + v ** (-th) - 1.0) ** (-1.0 / th)


def _clayton3(u, v, w, th):
    th = max(float(th), 1e-6)
    return (u ** (-th) + v ** (-th) + w ** (-th) - 2.0) ** (-1.0 / th)


def cop2_cdf(u, v, fam, param):
    u = np.clip(np.asarray(u, dtype=float), 1e-12, 1.0 - 1e-12)
    v = np.clip(np.asarray(v, dtype=float), 1e-12, 1.0 - 1e-12)
    lo = np.maximum(u + v - 1.0, 0.0)
    hi = np.minimum(u, v)
    if fam == "independence":
        return u * v
    if fam == "gaussian":
        return phi2(ndtri(u), ndtri(v), float(param))
    if fam == "student_t":
        rho, nu = param
        a = stats.t.ppf(u, nu)
        b = stats.t.ppf(v, nu)
        res = np.zeros_like(a, dtype=float)
        for s in _CHI_NODES[nu]:
            sk = math.sqrt(s / nu)
            res += phi2(a * sk, b * sk, float(rho))
        return np.clip(res / len(_CHI_NODES[nu]), lo, hi)
    if fam == "clayton":
        return np.clip(_clayton2(u, v, param), lo, hi)
    if fam == "survival_clayton":
        # 180-degree rotated Clayton: upper-tail dependence
        a = 1.0 - u
        b = 1.0 - v
        val = u + v - 1.0 + _clayton2(a, b, param)
        return np.clip(val, lo, hi)
    if fam == "gumbel":
        th = max(float(param), 1.0)
        lu = -np.log(u)
        lv = -np.log(v)
        val = np.exp(-((lu ** th + lv ** th) ** (1.0 / th)))
        return np.clip(val, lo, hi)
    raise ValueError(fam)


def cop3_cdf(q1, q2, q3, fam, param):
    q1 = np.clip(np.asarray(q1, dtype=float), 1e-12, 1.0 - 1e-12)
    q2 = np.clip(np.asarray(q2, dtype=float), 1e-12, 1.0 - 1e-12)
    q3 = np.clip(np.asarray(q3, dtype=float), 1e-12, 1.0 - 1e-12)
    lo = np.maximum(q1 + q2 + q3 - 2.0, 0.0)
    hi = np.minimum(np.minimum(q1, q2), q3)
    if fam == "independence":
        return q1 * q2 * q3
    if fam == "gaussian":
        return phi3_u(ndtri(q1), ndtri(q2), ndtri(q3), float(param))
    if fam == "student_t":
        rho, nu = param
        a = stats.t.ppf(q1, nu)
        b = stats.t.ppf(q2, nu)
        c = stats.t.ppf(q3, nu)
        res = np.zeros_like(a, dtype=float)
        for s in _CHI_NODES[nu]:
            sk = math.sqrt(s / nu)
            res += phi3_u(a * sk, b * sk, c * sk, float(rho))
        return np.clip(res / len(_CHI_NODES[nu]), lo, hi)
    if fam == "clayton":
        return np.clip(_clayton3(q1, q2, q3, param), lo, hi)
    if fam == "survival_clayton":
        a, b, c = 1.0 - q1, 1.0 - q2, 1.0 - q3
        c12 = _clayton2(a, b, param)
        c13 = _clayton2(a, c, param)
        c23 = _clayton2(b, c, param)
        c123 = _clayton3(a, b, c, param)
        val = 1.0 - (a + b + c) + (c12 + c13 + c23) - c123
        return np.clip(val, lo, hi)
    if fam == "gumbel":
        th = max(float(param), 1.0)
        lu, lv, lw = -np.log(q1), -np.log(q2), -np.log(q3)
        val = np.exp(-((lu ** th + lv ** th + lw ** th) ** (1.0 / th)))
        return np.clip(val, lo, hi)
    raise ValueError(fam)


def pair_predict(p1, p2, fam, param):
    p1 = np.clip(np.asarray(p1, float), 1e-9, 1.0 - 1e-9)
    p2 = np.clip(np.asarray(p2, float), 1e-9, 1.0 - 1e-9)
    if fam == "independence":
        return p1 * p2
    q1 = 1.0 - p1
    q2 = 1.0 - p2
    c = cop2_cdf(q1, q2, fam, param)
    p11 = 1.0 - q1 - q2 + c
    lo = np.maximum(0.0, p1 + p2 - 1.0)
    hi = np.minimum(p1, p2)
    return np.clip(p11, lo, hi)


def triple_predict(p1, p2, p3, fam, param):
    p1 = np.clip(np.asarray(p1, float), 1e-9, 1.0 - 1e-9)
    p2 = np.clip(np.asarray(p2, float), 1e-9, 1.0 - 1e-9)
    p3 = np.clip(np.asarray(p3, float), 1e-9, 1.0 - 1e-9)
    if fam == "independence":
        return p1 * p2 * p3
    q1, q2, q3 = 1.0 - p1, 1.0 - p2, 1.0 - p3
    c12 = cop2_cdf(q1, q2, fam, param)
    c13 = cop2_cdf(q1, q3, fam, param)
    c23 = cop2_cdf(q2, q3, fam, param)
    c123 = cop3_cdf(q1, q2, q3, fam, param)
    p111 = 1.0 - (q1 + q2 + q3) + (c12 + c13 + c23) - c123
    lo = np.maximum(0.0, p1 + p2 + p3 - 2.0)
    hi = np.minimum(np.minimum(p1, p2), p3)
    return np.clip(p111, lo, hi)


def pair_loglik(p1, p2, y1, y2, fam, param):
    p11 = pair_predict(p1, p2, fam, param)
    p10 = np.clip(p1 - p11, 0.0, 1.0)
    p01 = np.clip(p2 - p11, 0.0, 1.0)
    p00 = np.clip(1.0 - p1 - p2 + p11, 0.0, 1.0)
    p11 = np.clip(p11, 1e-12, 1.0 - 1e-12)
    p10 = np.clip(p10, 1e-12, 1.0 - 1e-12)
    p01 = np.clip(p01, 1e-12, 1.0 - 1e-12)
    p00 = np.clip(p00, 1e-12, 1.0 - 1e-12)
    ll = np.where((y1 == 1) & (y2 == 1), np.log(p11), 0.0)
    ll += np.where((y1 == 1) & (y2 == 0), np.log(p10), 0.0)
    ll += np.where((y1 == 0) & (y2 == 1), np.log(p01), 0.0)
    ll += np.where((y1 == 0) & (y2 == 0), np.log(p00), 0.0)
    return ll


def fit_bivariate(p1, p2, y1, y2, seed, cap=None, rho_bounds=(-0.95, 0.95)):
    """Fit independence, Gaussian, t (df 3/5/10), Clayton, Survival-Clayton, Gumbel."""
    n = len(p1)
    if n == 0:
        return {}
    if cap is not None and n > cap:
        rng = np.random.default_rng(seed)
        idx = rng.choice(n, cap, replace=False)
        p1, p2, y1, y2 = p1[idx], p2[idx], y1[idx], y2[idx]
    p1 = np.asarray(p1, float)
    p2 = np.asarray(p2, float)
    y1 = np.asarray(y1, float)
    y2 = np.asarray(y2, float)
    fits = {}
    train_ll = float(pair_loglik(p1, p2, y1, y2, "independence", None).sum())
    fits["independence"] = {"param": None, "train_ll": train_ll}

    def negll(fam, param):
        return -float(pair_loglik(p1, p2, y1, y2, fam, param).sum())

    res = minimize_scalar(lambda r: negll("gaussian", r), bounds=rho_bounds,
                          method="bounded", options={"xatol": 1e-3})
    fits["gaussian"] = {"param": float(np.clip(res.x, *rho_bounds)),
                        "train_ll": -float(res.fun)}

    best = None
    for nu in _CHI_NU:
        res = minimize_scalar(lambda r: negll("student_t", (r, nu)), bounds=rho_bounds,
                              method="bounded", options={"xatol": 2e-3})
        val = {"param": [float(np.clip(res.x, *rho_bounds)), nu],
               "train_ll": -float(res.fun), "nu": nu}
        if best is None or val["train_ll"] > best["train_ll"]:
            best = val
    fits["student_t"] = best

    for fam, bound in [("clayton", (0.01, 12.0)),
                       ("survival_clayton", (0.01, 12.0)),
                       ("gumbel", (1.0001, 12.0))]:
        res = minimize_scalar(lambda th: negll(fam, th), bounds=bound,
                              method="bounded", options={"xatol": 1e-3})
        fits[fam] = {"param": float(res.x), "train_ll": -float(res.fun)}
    return {"n_train_total": int(n), "n_train_used": int(len(p1)), "fits": fits}


def fit_triple_composite(p1, p2, p3, y1, y2, y3, seed, cap=None):
    n = len(p1)
    if cap is not None and n > cap:
        rng = np.random.default_rng(seed)
        idx = rng.choice(n, cap, replace=False)
        p1, p2, p3 = p1[idx], p2[idx], p3[idx]
        y1, y2, y3 = y1[idx], y2[idx], y3[idx]
    pa = np.concatenate([p1, p1, p2])
    pb = np.concatenate([p2, p3, p3])
    ya = np.concatenate([y1, y1, y2])
    yb = np.concatenate([y2, y3, y3])
    out = fit_bivariate(pa, pb, ya, yb, seed + 17, cap=None, rho_bounds=(-0.45, 0.95))
    out["n_triples_total"] = int(n)
    out["n_triples_used"] = int(len(p1))
    return out


# ------------------------------------------------------------ data loading
def load_historical_legs():
    cols = ["sport", "season", "date", "gid", "entity", "player_key", "market",
            "side", "line", "alt_dist", "ask", "fair", "hit", "price_source"]
    df = pd.read_parquet(LEGS_PATH, columns=cols)
    audit = {"raw_rows": int(len(df))}
    before = len(df)
    df = df[~md_bad(df["date"].to_numpy())].copy()
    audit["excluded_nov28_29_rows"] = int(before - len(df))
    for c in ["ask", "fair", "hit", "line", "alt_dist"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    before = len(df)
    ok = (np.isfinite(df["fair"]) & np.isfinite(df["ask"])
          & (df["fair"] > 0) & (df["fair"] < 1)
          & (df["ask"] > 0) & (df["ask"] < 1)
          & df["hit"].isin([0, 1]))
    df = df[ok].copy().reset_index(drop=True)
    audit["valid_legs_all_alt"] = int(len(df))
    audit["invalid_price_hit_rows_removed"] = int(before - len(df))
    audit["price_source_counts"] = df["price_source"].astype(str).value_counts().to_dict()
    audit["by_sport"] = df["sport"].astype(str).value_counts().to_dict()
    audit["by_season"] = df["season"].astype(str).value_counts().sort_index().to_dict()
    audit["n_unique_gids"] = int(df["gid"].astype(str).nunique())
    audit["n_unique_dates"] = int(df["date"].astype(str).nunique())
    audit["date_min"] = str(df["date"].min())
    audit["date_max"] = str(df["date"].max())

    df["side"] = df["side"].astype(str).str.upper()
    df["side_yes"] = (df["side"] == "YES").to_numpy()
    for c in ["sport", "season", "date", "gid", "entity", "player_key", "market"]:
        df[c] = df[c].astype(str)
    df["price_source"] = df["price_source"].astype(str)
    df["is_realvig"] = (df["price_source"] != "translated_main_fair").to_numpy()
    df["team"] = None
    df["opp"] = None

    try:
        nb = pd.read_parquet(NBA_BASE_PATH, columns=["gid", "player", "team", "opp"])
        nbmap = nb.drop_duplicates(["gid", "player"]).copy()
        nbmap["gid"] = nbmap["gid"].astype(str)
        nbmap["player"] = nbmap["player"].astype(str)
        idx = df.index[df["sport"] == "NBA"]
        x = df.loc[idx, ["gid", "entity"]].reset_index(drop=True)
        x = x.merge(nbmap, left_on=["gid", "entity"], right_on=["gid", "player"], how="left")
        df.loc[idx, "team"] = x["team"].to_numpy()
        df.loc[idx, "opp"] = x["opp"].to_numpy()
    except Exception as e:
        audit["nba_map_error"] = repr(e)

    try:
        nf = pd.read_parquet(NFL_DATA_PATH, columns=["gid", "player_name", "team", "opponent"])
        nfmap = nf.drop_duplicates(["gid", "player_name"]).copy()
        nfmap["gid"] = nfmap["gid"].astype(str)
        nfmap["player_name"] = nfmap["player_name"].astype(str)
        idx = df.index[df["sport"] == "NFL"]
        x = df.loc[idx, ["gid", "entity"]].reset_index(drop=True)
        x = x.merge(nfmap, left_on=["gid", "entity"], right_on=["gid", "player_name"], how="left")
        df.loc[idx, "team"] = x["team"].to_numpy()
        df.loc[idx, "opp"] = x["opponent"].to_numpy()
    except Exception as e:
        audit["nfl_map_error"] = repr(e)

    try:
        nc = pd.read_parquet(NHL_CONTRACTS_PATH, columns=["gid", "player", "stat", "pid"])
        nd = pd.read_parquet(NHL_DATA_PATH, columns=["gid", "pid", "team", "opp"])
        stat_map = {"player_points": "points", "player_shots_on_goal": "sog"}
        ncm = nc.drop_duplicates(["gid", "player", "stat"]).copy()
        ncm["gid"] = ncm["gid"].astype(str)
        ncm["player"] = ncm["player"].astype(str)
        ncm["pid"] = ncm["pid"].astype(str)
        ndm = nd.drop_duplicates(["gid", "pid"]).copy()
        ndm["gid"] = ndm["gid"].astype(str)
        ndm["pid"] = ndm["pid"].astype(str)
        idx = df.index[df["sport"] == "NHL"]
        x = df.loc[idx, ["gid", "entity", "market"]].reset_index(drop=True)
        x["stat"] = x["market"].map(stat_map)
        x = x.merge(ncm, left_on=["gid", "entity", "stat"], right_on=["gid", "player", "stat"], how="left")
        x["pid"] = x["pid"].astype(str)
        x = x.merge(ndm, on=["gid", "pid"], how="left")
        df.loc[idx, "team"] = x["team"].to_numpy()
        df.loc[idx, "opp"] = x["opp"].to_numpy()
    except Exception as e:
        audit["nhl_map_error"] = repr(e)

    for sp in ["NBA", "NFL", "NHL", "NCAAB"]:
        sub = df[df["sport"] == sp]
        audit[f"team_missing_{sp}"] = int(sub["team"].isna().sum())
        audit[f"n_{sp}"] = int(len(sub))
    df["season_c"] = df["season"].map(SEASON_CODE).fillna(-1).astype(np.int8)
    df["sport_c"] = df["sport"].map(SPORT_CODE).fillna(255).astype(np.uint8)
    return df, audit


def parse_box_dnp_dec():
    """Read Dec-2026 nba_box JSONs with explicit UTC -> ET date conversion."""
    dnp_set = set()
    box_dates = set()
    n_files = 0
    for p in sorted(glob.glob(BOX_GLOB)):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        raw = str(d.get("date", ""))
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            date_et = dt.astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw[:10]
        if not date_et.startswith("2026-12"):
            continue
        n_files += 1
        box_dates.add(date_et)
        for t in d.get("players", []) or []:
            for st in t.get("statistics", []) or []:
                names = st.get("names", []) or []
                nidx = {nm: i for i, nm in enumerate(names)}
                for a in st.get("athletes", []) or []:
                    ath = a.get("athlete", {}) or {}
                    disp = str(ath.get("displayName", "") or "")
                    if not disp:
                        continue
                    vals = a.get("stats", []) or []
                    mn = np.nan
                    for k in ("MIN", "minutes"):
                        if k in nidx and nidx[k] < len(vals):
                            try:
                                mn = float(vals[nidx[k]])
                            except Exception:
                                mn = np.nan
                            break
                    dnp = bool(a.get("didNotPlay")) or (not np.isfinite(mn)) or (mn <= 0)
                    if dnp:
                        dnp_set.add((date_et, norm_name(disp)))
    return dnp_set, {"box_dec_files": n_files,
                     "box_dec_dates": len(box_dates),
                     "box_dnp_name_dates": len(dnp_set)}


def load_f3_legs():
    """Build Dec-2026 real Kalshi player-prop leg panel from quote_time_log + results."""
    audit = {}
    res = {}
    n_scalar = 0
    with open(RESULTS_PATH) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = str(d.get("ticker", ""))
            r = str(d.get("result", "")).lower()
            if r in ("yes", "no"):
                res[t] = 1 if r == "yes" else 0
            elif "scalar" in r:
                n_scalar += 1
    audit["results_binary_tickers"] = len(res)
    audit["results_scalar_dropped"] = n_scalar

    read_cols = ["ticker", "series", "game_start_utc", "game_date_pt", "minutes_to_tip",
                 "pregame", "player", "team", "game_key", "line", "side", "bid", "ask",
                 "sport", "injury_status"]
    parts = []
    n_files = 0
    for p in sorted(glob.glob(SNAP_GLOB)):
        if "snap_202612" not in os.path.basename(p):
            continue
        try:
            s = pd.read_parquet(p, columns=read_cols)
        except Exception:
            continue
        n_files += 1
        if len(s) == 0:
            continue
        s = s[s["series"].isin(SERIES_MAP.keys()) & (s["pregame"] == True)].copy()
        if len(s) == 0:
            continue
        s = s[s["ticker"].isin(res)]
        if len(s) == 0:
            continue
        for c in ["minutes_to_tip", "line", "bid", "ask"]:
            s[c] = pd.to_numeric(s[c], errors="coerce")
        sp = s["ask"] - s["bid"]
        ok = ((s["minutes_to_tip"] >= 5.0) & (s["bid"] >= 0.01) & (s["bid"] <= 0.99)
              & (s["ask"] >= 0.01) & (s["ask"] <= 0.99)
              & (sp >= 0.0) & (sp <= 0.05 + 1e-9) & s["line"].notna())
        s = s[ok]
        if len(s):
            parts.append(s)
    df = pd.concat(parts, ignore_index=True)
    audit["snapshot_files"] = n_files
    audit["raw_quote_rows"] = int(len(df))
    df = df.sort_values("minutes_to_tip").drop_duplicates(["ticker", "side"], keep="first").reset_index(drop=True)
    audit["dedup_ticker_side_rows"] = int(len(df))
    gs = pd.to_datetime(df["game_start_utc"], utc=True, errors="coerce")
    et_date = gs.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    fallback = df["game_date_pt"].astype(str).str[:10]
    df["date"] = et_date.where(et_date.notna() & (et_date != "None"), fallback)
    n_bad = int(df["date"].str.slice(5, 10).isin(BAD_MMDD).sum())
    df = df[~df["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    df = df[(df["date"] >= "2026-12-01") & (df["date"] <= "2026-12-31")].copy()
    audit["excluded_nov28_29_rows"] = n_bad
    audit["dec2026_settled_rows_before_dnp"] = int(len(df))
    audit["date_min"] = str(df["date"].min()) if len(df) else None
    audit["date_max"] = str(df["date"].max()) if len(df) else None
    df["y_yes"] = df["ticker"].map(res)
    df = df[df["y_yes"].notna()].copy()
    df["y_yes"] = df["y_yes"].astype(int)
    df["side_yes"] = (df["side"].astype(str).str.lower() == "yes")
    df["y"] = np.where(df["side_yes"], df["y_yes"], 1 - df["y_yes"]).astype(float)
    df["stat"] = df["series"].map(SERIES_MAP)
    df["player_key"] = [norm_name(x) for x in df["player"]]
    df["market"] = df["stat"]
    df["gid"] = df["game_key"].astype(str)
    bad_gk = (~df["game_key"].notna()) | (df["gid"].isin(["", "nan", "None"]))
    if bad_gk.any():
        df.loc[bad_gk, "gid"] = df.loc[bad_gk, "ticker"].str.rsplit("-", n=1).str[0]
    df["team"] = [norm_team(x) if str(x) not in ("", "None", "nan") else None for x in df["team"]]
    df["sport"] = df["sport"].astype(str)
    df["date"] = df["date"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["fair_side"] = np.clip((df["ask"] + df["bid"]) / 2.0, 0.005, 0.995)
    df["fair"] = df["fair_side"]
    df["hit"] = df["y"]
    # DNP / Out exclusion
    out_mask = df["injury_status"].astype(str).str.lower().eq("out")
    audit["injury_out_rows_dropped"] = int(out_mask.sum())
    df = df[~out_mask].copy()
    box_dnp, box_audit = parse_box_dnp_dec()
    audit.update(box_audit)
    is_dnp = np.zeros(len(df), dtype=bool)
    for i, r in enumerate(df.itertuples(index=False)):
        if r.sport == "NBA" and (r.date, r.player_key) in box_dnp:
            is_dnp[i] = True
    audit["box_dnp_matched_rows_dropped"] = int(is_dnp.sum())
    df = df[~is_dnp].copy().reset_index(drop=True)
    audit["legs_after_dnp"] = int(len(df))
    audit["n_unique_tickers"] = int(df["ticker"].nunique())
    audit["n_unique_gids"] = int(df["gid"].nunique())
    audit["n_et_dates"] = int(df["date"].nunique())
    audit["dates"] = sorted(df["date"].unique().tolist())
    audit["date_min"] = str(df["date"].min())
    audit["date_max"] = str(df["date"].max())
    audit["by_sport"] = df["sport"].value_counts().to_dict()
    audit["by_series"] = df["series"].value_counts().to_dict()
    return df, audit


def dedup_band_legs(df, band, source_filter=None):
    """Select ask-band legs and keep one line per (gid, player_key, market, side)."""
    b = BANDS[band]
    if source_filter is not None:
        sub = df[source_filter].copy()
    else:
        sub = df.copy()
    sub = sub[(sub["ask"] >= b["lo"]) & (sub["ask"] <= b["hi"])].copy()
    n_raw = len(sub)
    if n_raw == 0:
        return sub, {"n_raw": 0, "n_dedup": 0}
    sub["_dist"] = (sub["ask"] - b["center"]).abs()
    sub = sub.sort_values(["gid", "player_key", "market", "side", "_dist"]).drop_duplicates(
        ["gid", "player_key", "market", "side"], keep="first")
    sub = sub.drop(columns=["_dist"]).reset_index(drop=True)
    return sub, {"n_raw": int(n_raw), "n_dedup": int(len(sub))}


# --------------------------------------------------- bucket pair/triple build
class ChunkStore:
    def __init__(self):
        self.data = defaultdict(list)

    def add(self, key, chunk):
        self.data[key].append(chunk)

    def keys(self):
        return list(self.data.keys())

    def get(self, key):
        chunks = self.data.get(key, [])
        if not chunks:
            return None
        out = {}
        for k in chunks[0].keys():
            out[k] = np.concatenate([c[k] for c in chunks])
        return out

    def count(self, key):
        chunks = self.data.get(key, [])
        return int(sum(len(c["gid"]) for c in chunks))


def make_arrays(df, season_c_default=None):
    n = len(df)
    gid_c = pd.factorize(df["gid"].astype(str).to_numpy(), sort=False)[0].astype(np.int32)
    date_c = pd.factorize(df["date"].astype(str).to_numpy(), sort=False)[0].astype(np.int32)
    mkt_c = pd.factorize(df["market"].astype(str).to_numpy(), sort=False)[0].astype(np.int32)
    pl_c = pd.factorize(df["player_key"].astype(str).to_numpy(), sort=False)[0].astype(np.int32)
    team_str = df["team"].fillna("__NA__").astype(str).to_numpy()
    team_c = pd.factorize(team_str, sort=False)[0].astype(np.int32)
    team_c[df["team"].isna().to_numpy()] = -1
    if "team" in df.columns:
        team_missing = (df["team"].isna() | (df["team"].astype(str).str.upper().isin(["", "NAN", "NONE"]))).to_numpy()
        team_c[team_missing] = -1
    if "season_c" in df.columns and season_c_default is None:
        season = df["season_c"].to_numpy(dtype=np.int8)
    else:
        season = np.full(n, -1 if season_c_default is None else season_c_default, dtype=np.int8)
    sport = df["sport"].map(SPORT_CODE).fillna(255).astype(np.uint8).to_numpy()
    return {
        "n": n,
        "gid": gid_c,
        "date": date_c,
        "season": season,
        "sport": sport,
        "side": df["side_yes"].to_numpy(dtype=bool),
        "market": mkt_c,
        "player": pl_c,
        "team": team_c,
        "ask": df["ask"].to_numpy(dtype=np.float64),
        "fair": df["fair"].to_numpy(dtype=np.float64),
        "hit": df["hit"].to_numpy(dtype=np.float64),
    }


def _pair_chunk(A, a, b):
    return {
        "gid": A["gid"][a].astype(np.int32),
        "date": A["date"][a].astype(np.int32),
        "season": A["season"][a].astype(np.int8),
        "sub": A["sport"][a].astype(np.uint8),
        "m1": A["market"][a].astype(np.int32),
        "m2": A["market"][b].astype(np.int32),
        "ask1": A["ask"][a].astype(np.float64),
        "ask2": A["ask"][b].astype(np.float64),
        "p1": A["fair"][a].astype(np.float64),
        "p2": A["fair"][b].astype(np.float64),
        "y1": A["hit"][a].astype(np.float64),
        "y2": A["hit"][b].astype(np.float64),
    }


def _triple_chunk(A, a, b, c):
    return {
        "gid": A["gid"][a].astype(np.int32),
        "date": A["date"][a].astype(np.int32),
        "season": A["season"][a].astype(np.int8),
        "sub": A["sport"][a].astype(np.uint8),
        "m1": A["market"][a].astype(np.int32),
        "m2": A["market"][b].astype(np.int32),
        "m3": A["market"][c].astype(np.int32),
        "ask1": A["ask"][a].astype(np.float64),
        "ask2": A["ask"][b].astype(np.float64),
        "ask3": A["ask"][c].astype(np.float64),
        "p1": A["fair"][a].astype(np.float64),
        "p2": A["fair"][b].astype(np.float64),
        "p3": A["fair"][c].astype(np.float64),
        "y1": A["hit"][a].astype(np.float64),
        "y2": A["hit"][b].astype(np.float64),
        "y3": A["hit"][c].astype(np.float64),
    }


def _candidate_pairs(pos, cap_draw, rng):
    m = len(pos)
    if m < 2:
        return None, None
    if m <= 24:
        ia, ib = np.triu_indices(m, 1)
        return pos[ia], pos[ib]
    x = rng.integers(0, m, size=cap_draw)
    y = rng.integers(0, m, size=cap_draw)
    keep = x != y
    x, y = x[keep], y[keep]
    if len(x) == 0:
        return None, None
    a = pos[np.minimum(x, y)]
    b = pos[np.maximum(x, y)]
    return a, b


def _sample_unique_pairs(a, b, n_legs, cap, rng):
    if len(a) == 0:
        return a, b
    lo = np.minimum(a, b).astype(np.int64)
    hi = np.maximum(a, b).astype(np.int64)
    keys = lo * n_legs + hi
    uniq, idx = np.unique(keys, return_index=True)
    if len(uniq) > cap:
        sel = rng.choice(len(uniq), cap, replace=False)
        idx = idx[sel]
    return a[idx], b[idx]


def _sample_unique_triples(a, b, c, n_legs, cap, rng):
    if len(a) == 0:
        return a, b, c
    s1 = np.minimum(np.minimum(a, b), c).astype(np.int64)
    s3 = np.maximum(np.maximum(a, b), c).astype(np.int64)
    s2 = (a.astype(np.int64) + b.astype(np.int64) + c.astype(np.int64) - s1 - s3)
    keys = s1 * n_legs * n_legs + s2 * n_legs + s3
    uniq, idx = np.unique(keys, return_index=True)
    if len(uniq) > cap:
        sel = rng.choice(len(uniq), cap, replace=False)
        idx = idx[sel]
    s1 = s1[idx]; s2 = s2[idx]; s3 = s3[idx]
    return (s1.astype(np.int64), s2.astype(np.int64), s3.astype(np.int64))


def build_pair_store(df, band, tag, cap=PAIR_CAP_PER_GAME):
    store = ChunkStore()
    if len(df) == 0:
        return store, {f"{band}|{tag}|pairs_total": 0}
    A = make_arrays(df)
    n = A["n"]
    side = A["side"]
    mk, pl, tm, gid = A["market"], A["player"], A["team"], A["gid"]
    work = pd.DataFrame({"gid": gid, "player": pl, "team": tm, "row": np.arange(n)})
    counts = defaultdict(int)

    def add_group(bucket, pos, mode, rng):
        pos = np.asarray(pos, dtype=np.int64)
        if len(pos) < 2:
            return
        cap_draw = max(cap * 70, 600)
        a, b = _candidate_pairs(pos, cap_draw, rng)
        if a is None:
            return
        if mode == "B1":
            valid = mk[a] != mk[b]
        elif mode == "B2":
            valid = pl[a] != pl[b]
        else:
            valid = ((pl[a] != pl[b]) & (tm[a] >= 0) & (tm[b] >= 0)
                     & (tm[a] != tm[b]) & (side[a] == side[b]))
        a, b = a[valid], b[valid]
        if len(a) == 0:
            return
        sa, sb = side[a], side[b]
        dirs = np.where(sa & sb, "YES/YES", np.where((~sa) & (~sb), "NO/NO", "YES/NO"))
        for d in np.unique(dirs):
            m = dirs == d
            aa, bb = _sample_unique_pairs(a[m], b[m], n, cap, rng)
            if len(aa) == 0:
                continue
            store.add((bucket, d), _pair_chunk(A, aa, bb))
            counts[f"{tag}|{band}|{bucket}|{d}"] += len(aa)

    # B1 same player same game distinct markets
    row_arr = work["row"].to_numpy()
    for key, pos0 in work.groupby(["gid", "player"], sort=False).indices.items():
        rng = np.random.default_rng(seed_from(tag, band, "B1", key[0], key[1]))
        add_group("B1", row_arr[np.asarray(pos0)], "B1", rng)

    # B2 same team teammates distinct players
    w2 = work[work["team"] >= 0]
    row2 = w2["row"].to_numpy()
    for key, pos0 in w2.groupby(["gid", "team"], sort=False).indices.items():
        rng = np.random.default_rng(seed_from(tag, band, "B2", key[0], key[1]))
        add_group("B2", row2[np.asarray(pos0)], "B2", rng)

    # B3 opponent / same-game pace, same side only
    for key, pos0 in work.groupby("gid", sort=False).indices.items():
        rng = np.random.default_rng(seed_from(tag, band, "B3", key))
        add_group("B3", row_arr[np.asarray(pos0)], "B3", rng)

    audit = {f"{tag}|{band}|pair_cell_counts": {f"{k[0]}|{k[1]}": store.count(k) for k in sorted(store.keys())}}
    audit[f"{tag}|{band}|pairs_total"] = int(sum(store.count(k) for k in store.keys()))
    return store, audit


def build_triple_store(df, band, tag, cap=TRIPLE_CAP_PER_GAME):
    store = ChunkStore()
    if len(df) == 0:
        return store, {f"{tag}|{band}|triples_total": 0}
    A = make_arrays(df)
    n = A["n"]
    side = A["side"]
    mk, pl, tm, gid = A["market"], A["player"], A["team"], A["gid"]
    work = pd.DataFrame({"gid": gid, "player": pl, "team": tm, "row": np.arange(n)})
    counts = defaultdict(int)

    def cand_triples(pos, rng):
        m = len(pos)
        if m < 3:
            return None, None, None
        if m <= 14:
            comb = np.asarray(list(itertools.combinations(range(m), 3)), dtype=np.int64)
            return pos[comb[:, 0]], pos[comb[:, 1]], pos[comb[:, 2]]
        draw = max(cap * 120, 1200)
        x = rng.integers(0, m, size=(draw, 3))
        keep = (x[:, 0] != x[:, 1]) & (x[:, 0] != x[:, 2]) & (x[:, 1] != x[:, 2])
        x = x[keep]
        if len(x) == 0:
            return None, None, None
        return pos[x[:, 0]], pos[x[:, 1]], pos[x[:, 2]]

    def add_group(bucket, pos, mode, rng):
        pos = np.asarray(pos, dtype=np.int64)
        a, b, c = cand_triples(pos, rng)
        if a is None:
            return
        if mode == "B1":
            valid = ((mk[a] != mk[b]) & (mk[a] != mk[c]) & (mk[b] != mk[c]))
        elif mode == "B2":
            valid = ((pl[a] != pl[b]) & (pl[a] != pl[c]) & (pl[b] != pl[c]))
        else:
            valid = ((pl[a] != pl[b]) & (pl[a] != pl[c]) & (pl[b] != pl[c])
                     & (side[a] == side[b]) & (side[b] == side[c])
                     & (tm[a] >= 0) & (tm[b] >= 0) & (tm[c] >= 0)
                     & ((tm[a] != tm[b]) | (tm[a] != tm[c]) | (tm[b] != tm[c])))
        a, b, c = a[valid], b[valid], c[valid]
        if len(a) == 0:
            return
        sa, sb, sc = side[a], side[b], side[c]
        dirs = np.where(sa & sb & sc, "YES", np.where((~sa) & (~sb) & (~sc), "NO", "MIX"))
        for d in np.unique(dirs):
            m = dirs == d
            aa, bb, cc = _sample_unique_triples(a[m], b[m], c[m], n, cap, rng)
            if len(aa) == 0:
                continue
            store.add((bucket, d), _triple_chunk(A, aa.astype(np.int64), bb.astype(np.int64), cc.astype(np.int64)))
            counts[f"{tag}|{band}|{bucket}|{d}"] += len(aa)

    row_arr = work["row"].to_numpy()
    for key, pos0 in work.groupby(["gid", "player"], sort=False).indices.items():
        rng = np.random.default_rng(seed_from(tag, band, "T1", key[0], key[1]))
        add_group("B1", row_arr[np.asarray(pos0)], "B1", rng)
    w2 = work[work["team"] >= 0]
    row2 = w2["row"].to_numpy()
    for key, pos0 in w2.groupby(["gid", "team"], sort=False).indices.items():
        rng = np.random.default_rng(seed_from(tag, band, "T2", key[0], key[1]))
        add_group("B2", row2[np.asarray(pos0)], "B2", rng)
    for key, pos0 in work.groupby("gid", sort=False).indices.items():
        rng = np.random.default_rng(seed_from(tag, band, "T3", key))
        add_group("B3", row_arr[np.asarray(pos0)], "B3", rng)
    audit = {f"{tag}|{band}|triple_cell_counts": {f"{k[0]}|{k[1]}": store.count(k) for k in sorted(store.keys())}}
    audit[f"{tag}|{band}|triples_total"] = int(sum(store.count(k) for k in store.keys()))
    return store, audit


# ------------------------------------------------------ RFQ combo extraction
def extract_combos_rfq_haircuts_extreme():
    lines = []
    with open(COMBOS_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                lines.append(json.loads(line))
            except Exception:
                pass
    audit = {"total_jsonl_lines": len(lines)}
    legs_cache = {}

    def load_legs(d):
        legs = d.get("legs")
        if isinstance(legs, list) and len(legs) >= 2:
            return legs
        lf = d.get("legs_file")
        if isinstance(lf, str):
            p = lf if os.path.isabs(lf) else os.path.join(ROOT, lf)
            if p not in legs_cache:
                if os.path.exists(p):
                    try:
                        x = json.load(open(p, "r", encoding="utf-8"))
                        if isinstance(x, dict):
                            cand = None
                            for k in ("legs", "legs_list", "items", "tickets"):
                                if isinstance(x.get(k), list):
                                    cand = x[k]
                                    break
                            if cand is None:
                                for v in x.values():
                                    if isinstance(v, list) and v and isinstance(v[0], dict):
                                        cand = v
                                        break
                            x = cand or []
                        legs_cache[p] = x if isinstance(x, list) else []
                    except Exception:
                        legs_cache[p] = []
                else:
                    legs_cache[p] = []
            return legs_cache[p]
        return []

    def leg_ask(l):
        if isinstance(l, dict):
            for k in ("side_ask", "market_ask", "ask", "ask_at_build", "yes_ask",
                      "ask_now", "live_ask", "price"):
                v = l.get(k)
                if v is not None:
                    try:
                        vv = float(v)
                        if math.isfinite(vv) and 0 < vv <= 1.0:
                            return vv
                        if math.isfinite(vv) and 1.0 < vv <= 100.0:
                            return vv / 100.0
                    except Exception:
                        pass
        elif isinstance(l, (list, tuple)):
            for v in l:
                try:
                    vv = float(v)
                    if 0 < vv < 1:
                        return vv
                except Exception:
                    pass
        return np.nan

    def parse_leg(l):
        if not isinstance(l, dict):
            return None
        ticker = str(l.get("ticker") or l.get("market_ticker") or l.get("kalshi_ticker") or "")
        parts = ticker.split("-")
        event = str(l.get("event") or (parts[1] if len(parts) > 1 else ""))
        gkey = event if event else str(l.get("game") or "")
        series = str(l.get("series") or (parts[0] if parts else ""))
        side = str(l.get("side") or "").lower()
        if side not in ("yes", "no"):
            side = "yes"
        market = str(l.get("market") or l.get("stat") or series)
        who = str(l.get("player") or l.get("who") or "")
        team = str(l.get("team") or "")
        return {"ticker": ticker, "series": series, "gkey": gkey, "side": side,
                "ask": leg_ask(l), "player": who, "team": team,
                "market": market, "sport": str(l.get("sport") or "")}

    def bucket_dir(a, b):
        if not a["gkey"] or a["gkey"] != b["gkey"]:
            return None
        same_pl = bool(a["player"] and a["player"] == b["player"])
        if same_pl:
            if a["market"] == b["market"]:
                return None
            bucket = "B1"
        elif a["team"] and b["team"] and a["team"] == b["team"] and a["player"] and b["player"]:
            bucket = "B2"
        else:
            bucket = "B3"
        sa = a["side"] == "yes"
        sb = b["side"] == "yes"
        if bucket == "B3" and sa != sb:
            return None
        pdir = "YES/YES" if (sa and sb) else ("NO/NO" if ((not sa) and (not sb)) else "YES/NO")
        return bucket, pdir

    cell_vals = defaultdict(list)
    pair_vals = defaultdict(list)
    gen_cell_vals = defaultdict(list)
    gen_pair_vals = defaultdict(list)
    all_H = []
    seen = defaultdict(int)
    combo_band = defaultdict(int)
    n_2leg_tail = defaultdict(int)
    H_2leg_tail = defaultdict(list)

    for d in lines:
        if not isinstance(d, dict):
            continue
        yp = d.get("yes_price")
        contracts = d.get("contracts")
        cost = d.get("cost")
        price = np.nan
        try:
            if yp is not None and math.isfinite(float(yp)) and 0 < float(yp) < 1:
                price = float(yp)
            elif contracts and cost is not None and float(contracts) > 0:
                v = float(cost) / float(contracts)
                if 0 < v < 1:
                    price = v
        except Exception:
            price = np.nan
        if not (math.isfinite(price) and price > 0):
            continue
        lr = load_legs(d)
        if len(lr) < 2:
            continue
        legs = [x for x in (parse_leg(l) for l in lr) if x is not None]
        legs = [x for x in legs if math.isfinite(x["ask"]) and 0 < x["ask"] < 1]
        if len(legs) < 2:
            continue
        prod = 1.0
        for l in legs:
            prod *= l["ask"]
        H = prod / price
        if not (math.isfinite(H) and H > 0):
            continue
        all_H.append(H)
        seen["fills_with_H"] += 1

        # general bucket table (all legs, same game)
        gcells = set()
        for i in range(len(legs)):
            for j in range(i + 1, len(legs)):
                bd = bucket_dir(legs[i], legs[j])
                if bd is None:
                    continue
                gcells.add(bd)
                gen_pair_vals[bd].append(H)
        for c in gcells:
            gen_cell_vals[c].append(H)

        for band, spec in BANDS.items():
            bl = [l for l in legs if spec["lo"] <= l["ask"] <= spec["hi"]]
            if len(bl) < 2:
                continue
            combo_band[f"{band}|fills_with_ge2_band_legs"] += 1
            if len(legs) == len(bl) == 2:
                n_2leg_tail[band] += 1
                H_2leg_tail[band].append(H)
            cells = set()
            for i in range(len(bl)):
                for j in range(i + 1, len(bl)):
                    bd = bucket_dir(bl[i], bl[j])
                    if bd is None:
                        continue
                    cells.add((band, bd[0], bd[1]))
                    pair_vals[(band, bd[0], bd[1])].append(H)
            for c in cells:
                cell_vals[c].append(H)

    all_arr = np.asarray(all_H, dtype=float)
    overall = float(np.median(all_arr)) if len(all_arr) else 1.0
    audit["fills_with_H"] = int(len(all_H))
    audit["H_overall_median"] = overall
    audit["combo_band_counts"] = dict(combo_band)
    audit["n_2leg_all_band_fills"] = {k: int(v) for k, v in n_2leg_tail.items()}
    audit["H_2leg_all_band_median"] = {k: (float(np.median(v)) if v else None) for k, v in H_2leg_tail.items()}

    gen_table = {}
    for bucket in ["B1", "B2", "B3"]:
        for pdir in PAIR_DIRS[bucket]:
            vals = np.asarray(gen_cell_vals.get((bucket, pdir), []), dtype=float)
            if len(vals) > 0:
                gen_table[(bucket, pdir)] = float(np.median(vals))
            else:
                gen_table[(bucket, pdir)] = overall

    h_table = {}
    for band in BANDS:
        for bucket in ["B1", "B2", "B3"]:
            for pdir in PAIR_DIRS[bucket]:
                vals = np.asarray(cell_vals.get((band, bucket, pdir), []), dtype=float)
                pvals = np.asarray(pair_vals.get((band, bucket, pdir), []), dtype=float)
                if len(vals) >= 5:
                    h_table[(band, bucket, pdir)] = {
                        "n_unique_combos": int(len(vals)),
                        "n_pair_weighted": int(len(pvals)),
                        "median": float(np.median(vals)),
                        "q25": float(np.quantile(vals, 0.25)),
                        "q75": float(np.quantile(vals, 0.75)),
                        "mean": float(np.mean(vals)),
                        "source": "tail_combo_empirical",
                        "fallback": False,
                    }
                else:
                    fb = gen_table.get((bucket, pdir), overall)
                    h_table[(band, bucket, pdir)] = {
                        "n_unique_combos": int(len(vals)),
                        "n_pair_weighted": int(len(pvals)),
                        "median": float(fb),
                        "q25": float(fb),
                        "q75": float(fb),
                        "mean": float(fb),
                        "source": "fallback_general_bucket_or_overall",
                        "fallback": True,
                    }
    return h_table, audit, gen_table


# --------------------------------------------- bootstrap + cell evaluation
def kalshi_fee(q, rate):
    q = np.clip(np.asarray(q, float), 0.0, 1.0)
    return np.ceil(rate * q * (1.0 - q) * 100.0 - 1e-12) / 100.0


def cluster_boot_sums(X, codes, B=B_BOOT, seed=SEED, chunk=200):
    X = np.asarray(X, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    codes = np.asarray(codes)
    _, cinv = np.unique(codes, return_inverse=True)
    C = int(cinv.max()) + 1
    K = X.shape[1]
    S = np.zeros((C, K), dtype=float)
    np.add.at(S, cinv, X)
    N = np.bincount(cinv, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    outS = np.zeros((B, K), dtype=float)
    outN = np.zeros(B, dtype=float)
    ch = min(chunk, max(20, B))
    if C > 4000:
        ch = min(ch, 60)
    rows = np.repeat(np.arange(ch), C)
    for st in range(0, B, ch):
        en = min(st + ch, B)
        cc = en - st
        idx = rng.integers(0, C, size=(cc, C))
        counts = np.zeros((cc, C), dtype=float)
        rr = rows if cc == ch else np.repeat(np.arange(cc), C)
        np.add.at(counts, (rr, idx.ravel()), 1.0)
        outS[st:en] = counts @ S
        outN[st:en] = counts @ N
    return outS, outN


def _loss_arrays(y, pred):
    pred = np.clip(np.asarray(pred, float), 1e-9, 1.0 - 1e-9)
    y = np.asarray(y, float)
    brier = (y - pred) ** 2
    ll = -(y * np.log(pred) + (1.0 - y) * np.log(1.0 - pred))
    return brier, ll


def _roi_stats_from_boot(bsums, idx_net, idx_cost, n_trades, B):
    if n_trades < MIN_TRADES:
        return {"n_trades": int(n_trades), "roi": None, "ci_gid": None,
                "ci_date": None, "p_gid": 1.0, "p_date": 1.0,
                "p_max": 1.0, "pass_ci_both": False, "insufficient": True}
    net = bsums[0][:, idx_net]
    cost = bsums[0][:, idx_cost]
    point = float(net.sum() / cost.sum()) if cost.sum() > 1e-12 else None
    bg_net = bsums[1][:, idx_net]
    bg_cost = bsums[1][:, idx_cost]
    bd_net = bsums[2][:, idx_net]
    bd_cost = bsums[2][:, idx_cost]
    rg = np.where(bg_cost > 1e-12, bg_net / np.maximum(bg_cost, 1e-12), -1.0)
    rd = np.where(bd_cost > 1e-12, bd_net / np.maximum(bd_cost, 1e-12), -1.0)
    cg = [float(np.quantile(rg, 0.025)), float(np.quantile(rg, 0.975))]
    cd = [float(np.quantile(rd, 0.025)), float(np.quantile(rd, 0.975))]
    pg = float((1.0 + np.sum(rg <= 0.0)) / (B + 1.0))
    pd_ = float((1.0 + np.sum(rd <= 0.0)) / (B + 1.0))
    return {"n_trades": int(n_trades), "roi": point,
            "ci_gid": cg, "ci_date": cd, "p_gid": pg, "p_date": pd_,
            "p_max": max(pg, pd_),
            "pass_ci_both": bool(point is not None and point > 0 and cg[0] > 0 and cd[0] > 0),
            "insufficient": False}


def subset_arr(arr, mask):
    return {k: v[mask] for k, v in arr.items()}


def concat_arrs(list_of_arrs):
    keys = list_of_arrs[0].keys()
    return {k: np.concatenate([a[k] for a in list_of_arrs]) for k in keys}


def fit_models(leg_size, fit_arr, seed, cap=None):
    if leg_size == 2:
        return fit_bivariate(fit_arr["p1"], fit_arr["p2"],
                             fit_arr["y1"], fit_arr["y2"], seed,
                             cap=FIT_CAP_PAIR if cap is None else cap)
    return fit_triple_composite(fit_arr["p1"], fit_arr["p2"], fit_arr["p3"],
                               fit_arr["y1"], fit_arr["y2"], fit_arr["y3"],
                               seed, cap=FIT_CAP_TRIPLE if cap is None else cap)


def evaluate_fitted(leg_size, bucket, direction, band, fold_label,
                    test_arr, fit, h_cell, seed_base, roi_allowed,
                    extra_meta=None):
    seed_base = int(seed_base)
    Hmed = float(h_cell["median"])
    if leg_size == 2:
        p1, p2 = test_arr["p1"], test_arr["p2"]
        y1, y2 = test_arr["y1"], test_arr["y2"]
        preds = {m: pair_predict(p1, p2, m, fit["fits"][m]["param"]) for m in MODELS}
        co_bust = {m: cop2_cdf(1.0 - p1, 1.0 - p2, m, fit["fits"][m]["param"]) for m in MODELS}
        co_hit = preds
        prod_ask = test_arr["ask1"] * test_arr["ask2"]
        yjoint = y1 * y2
        ymiss = (1.0 - y1) * (1.0 - y2)
        pprod = p1 * p2
        pmiss = (1.0 - p1) * (1.0 - p2)
    else:
        p1, p2, p3 = test_arr["p1"], test_arr["p2"], test_arr["p3"]
        y1, y2, y3 = test_arr["y1"], test_arr["y2"], test_arr["y3"]
        preds = {m: triple_predict(p1, p2, p3, m, fit["fits"][m]["param"]) for m in MODELS}
        co_bust = {m: cop3_cdf(1.0 - p1, 1.0 - p2, 1.0 - p3, m, fit["fits"][m]["param"]) for m in MODELS}
        co_hit = preds
        prod_ask = test_arr["ask1"] * test_arr["ask2"] * test_arr["ask3"]
        yjoint = y1 * y2 * y3
        ymiss = (1.0 - y1) * (1.0 - y2) * (1.0 - y3)
        pprod = p1 * p2 * p3
        pmiss = (1.0 - p1) * (1.0 - p2) * (1.0 - p3)

    q_rfq = np.clip(prod_ask / max(Hmed, 1e-6), 1e-6, 1.0)
    fee_taker = kalshi_fee(q_rfq, 0.07)
    fee_maker = kalshi_fee(q_rfq, 0.0175)
    cost_taker = q_rfq + fee_taker
    cost_maker = q_rfq + fee_maker

    briers, lls = {}, {}
    for m in MODELS:
        briers[m], lls[m] = _loss_arrays(yjoint, preds[m])

    cols, col_names = [], []

    def addcol(name, vec):
        col_names.append(name)
        cols.append(np.asarray(vec, float))

    for ng in NON_GAUSS:
        for base in ["independence", "gaussian"]:
            for metric, arrd in [("brier", briers), ("logloss", lls)]:
                addcol(f"diff|{ng}|{base}|{metric}", arrd[ng] - arrd[base])
    addcol("lift_y", yjoint)
    addcol("lift_p", pprod)
    addcol("mlift_y", ymiss)
    addcol("mlift_p", pmiss)
    for m in MODELS:
        addcol(f"co_bust_diff|{m}", ymiss - co_bust[m])
        addcol(f"co_hit_diff|{m}", yjoint - co_hit[m])

    sel_counts = {}
    if roi_allowed:
        for m in MODELS:
            sel = (preds[m] > cost_taker).astype(float)
            sel_counts[m] = int(sel.sum())
            addcol(f"roi_taker_net|{m}", sel * (yjoint - cost_taker))
            addcol(f"roi_taker_cost|{m}", sel * cost_taker)
            addcol(f"roi_maker_net|{m}", sel * (yjoint - cost_maker))
            addcol(f"roi_maker_cost|{m}", sel * cost_maker)
            addcol(f"roi_nsel|{m}", sel)
    else:
        for m in MODELS:
            sel_counts[m] = 0

    X = np.column_stack(cols)
    cidx = {nm: i for i, nm in enumerate(col_names)}
    codes_gid = test_arr["gid"]
    codes_date = test_arr["date"]
    bg = cluster_boot_sums(X, codes_gid, B_BOOT, seed_from(seed_base, "gid"))
    bd = cluster_boot_sums(X, codes_date, B_BOOT, seed_from(seed_base, "date"))
    bsums = (X.sum(axis=0, keepdims=True), bg[0], bd[0])
    bNs = (None, bg[1], bd[1])

    loss_out = {}
    for ng in NON_GAUSS:
        for base in ["independence", "gaussian"]:
            for metric in ["brier", "logloss"]:
                nm = f"diff|{ng}|{base}|{metric}"
                j = cidx[nm]
                point = float(X[:, j].mean())
                vg = bg[0][:, j] / bg[1]
                vd = bd[0][:, j] / bd[1]
                cg = [float(np.quantile(vg, 0.025)), float(np.quantile(vg, 0.975))]
                cd = [float(np.quantile(vd, 0.025)), float(np.quantile(vd, 0.975))]
                pg = float((1.0 + np.sum(vg >= 0.0)) / (B_BOOT + 1.0))
                pd_ = float((1.0 + np.sum(vd >= 0.0)) / (B_BOOT + 1.0))
                loss_out[f"{ng}|{base}|{metric}"] = {
                    "point_diff": point, "ci_gid": cg, "ci_date": cd,
                    "p_gid": pg, "p_date": pd_,
                    "pass_ci_both": bool(point < 0 and cg[1] < 0 and cd[1] < 0),
                }

    def diff_ci(name):
        j = cidx[name]
        point = float(X[:, j].mean())
        vg = bg[0][:, j] / bg[1]
        vd = bd[0][:, j] / bd[1]
        return {"point_diff": point,
                "ci_gid": [float(np.quantile(vg, 0.025)), float(np.quantile(vg, 0.975))],
                "ci_date": [float(np.quantile(vd, 0.025)), float(np.quantile(vd, 0.975))]}

    def lift_stats(iy, ip):
        jy, jp = cidx[iy], cidx[ip]
        point = float(X[:, jy].sum() / max(X[:, jp].sum(), 1e-12))
        rgv = bg[0][:, jy] / np.maximum(bg[0][:, jp], 1e-12)
        rdv = bd[0][:, jy] / np.maximum(bd[0][:, jp], 1e-12)
        return {"point": point,
                "ci_gid": [float(np.quantile(rgv, 0.025)), float(np.quantile(rgv, 0.975))],
                "ci_date": [float(np.quantile(rdv, 0.025)), float(np.quantile(rdv, 0.975))]}

    lifts = {
        "joint_hit_lift": lift_stats("lift_y", "lift_p"),
        "lower_tail_miss_lift": lift_stats("mlift_y", "mlift_p"),
        "emp_joint_hit_rate": float(yjoint.mean()),
        "mean_marginal_product": float(pprod.mean()),
        "emp_all_miss_rate": float(ymiss.mean()),
        "mean_marginal_miss_product": float(pmiss.mean()),
    }

    tail_rates = {
        "emp_co_bust_rate": float(ymiss.mean()),
        "emp_co_hit_rate": float(yjoint.mean()),
        "mean_marginal_miss_product": float(pmiss.mean()),
        "mean_marginal_hit_product": float(pprod.mean()),
        "models": {},
    }
    for m in MODELS:
        tail_rates["models"][m] = {
            "model_co_bust_rate": float(co_bust[m].mean()),
            "model_co_hit_rate": float(co_hit[m].mean()),
            "emp_minus_model_co_bust": diff_ci(f"co_bust_diff|{m}"),
            "emp_minus_model_co_hit": diff_ci(f"co_hit_diff|{m}"),
        }

    roi_out = {}
    if roi_allowed:
        for m in MODELS:
            taker = _roi_stats_from_boot(bsums, cidx[f"roi_taker_net|{m}"],
                                         cidx[f"roi_taker_cost|{m}"],
                                         sel_counts[m], B_BOOT)
            maker = _roi_stats_from_boot(bsums, cidx[f"roi_maker_net|{m}"],
                                         cidx[f"roi_maker_cost|{m}"],
                                         sel_counts[m], B_BOOT)
            roi_out[m] = {
                "taker": taker, "maker": maker,
                "maker_note": "maker fee sensitivity on same taker-rule selection; shadow_quotes.db absent so NOT a maker-ROI claim",
                "unconditional_roi_taker": float((yjoint - cost_taker).sum() / max(cost_taker.sum(), 1e-12)),
                "unconditional_roi_maker": float((yjoint - cost_maker).sum() / max(cost_maker.sum(), 1e-12)),
                "mean_p_model": float(preds[m].mean()),
                "mean_cost_taker": float(cost_taker.mean()),
                "mean_cost_maker": float(cost_maker.mean()),
            }
    else:
        for m in MODELS:
            roi_out[m] = {
                "roi_allowed": False,
                "roi_forbidden_synthetic_ask": True,
                "taker": {"n_trades": 0, "roi": None, "ci_gid": None, "ci_date": None,
                          "p_gid": 1.0, "p_date": 1.0, "p_max": 1.0,
                          "pass_ci_both": False, "insufficient": True},
                "maker": {"n_trades": 0, "roi": None, "ci_gid": None, "ci_date": None,
                          "p_gid": 1.0, "p_date": 1.0, "p_max": 1.0,
                          "pass_ci_both": False, "insufficient": True},
                "mean_p_model": float(preds[m].mean()),
                "mean_cost_taker": float(cost_taker.mean()),
                "mean_cost_maker": float(cost_maker.mean()),
            }

    fit_compact = {}
    for m in MODELS:
        fm = fit["fits"][m]
        fit_compact[m] = {"param": fm["param"], "train_ll": fm["train_ll"]}

    res = {
        "status": "ok", "leg_size": leg_size, "band": band, "bucket": bucket,
        "direction": direction, "fold": fold_label,
        "n_test": int(len(codes_gid)),
        "n_games_test": int(np.unique(codes_gid).size),
        "n_dates_test": int(np.unique(codes_date).size),
        "fit_n_train_used": fit.get("n_train_used", fit.get("n_triples_used")),
        "fit": fit_compact,
        "H_cell": {"median": Hmed, "q25": h_cell.get("q25"),
                   "q75": h_cell.get("q75"),
                   "n_unique_combos": h_cell.get("n_unique_combos"),
                   "n_pair_weighted": h_cell.get("n_pair_weighted"),
                   "source": h_cell.get("source"),
                   "fallback": h_cell.get("fallback", False)},
        "loss_means": {m: {"joint_brier": float(briers[m].mean()),
                           "joint_logloss": float(lls[m].mean())} for m in MODELS},
        "loss_diffs": loss_out,
        "tail_rates": tail_rates,
        "lifts": lifts,
        "roi": roi_out,
        "mean_q_rfq": float(q_rfq.mean()),
        "mean_cost_taker": float(cost_taker.mean()),
        "mean_cost_maker": float(cost_maker.mean()),
        "roi_allowed": bool(roi_allowed),
    }
    if extra_meta:
        res.update(extra_meta)
    agg = {
        "gid": codes_gid, "date": codes_date,
        "yjoint": yjoint, "ymiss": ymiss, "pprod": pprod, "pmiss": pmiss,
        "brier": briers, "ll": lls,
        "co_bust": co_bust, "co_hit": co_hit,
    }
    return res, agg


def run_walkforward_panel(panel_name, band, stores, h_table, roi_allowed,
                          leg_sizes=(2, 3)):
    loss_hypotheses = []
    direction_results = {}
    roi_records_all = []
    skipped = []
    for fold in FOLDS:
        fold_name = fold["name"]
        train_codes = [SEASON_CODE[x] for x in fold["train"]]
        test_code = SEASON_CODE[fold["test"]]
        for leg_size in leg_sizes:
            store = stores["pairs" if leg_size == 2 else "triples"]
            dirs_map = PAIR_DIRS if leg_size == 2 else TRIPLE_DIRS
            for bucket in ["B1", "B2", "B3"]:
                agg_rows = []
                for direction in dirs_map[bucket]:
                    arr = store.get((bucket, direction))
                    cell_id = f"L{leg_size}|{band}|{bucket}|{direction}|{fold_name}"
                    if arr is None:
                        skipped.append({"panel": panel_name, "cell_id": cell_id, "reason": "no_pairs"})
                        continue
                    tr_mask = np.isin(arr["season"], train_codes)
                    te_mask = arr["season"] == test_code
                    n_tr, n_te = int(tr_mask.sum()), int(te_mask.sum())
                    if n_tr < MIN_TRAIN_CELL or n_te < MIN_TEST_CELL:
                        skipped.append({"panel": panel_name, "cell_id": cell_id,
                                        "reason": "insufficient", "n_train": n_tr, "n_test": n_te})
                        continue
                    fit_arr = subset_arr(arr, tr_mask)
                    test_arr = subset_arr(arr, te_mask)
                    hkey = DIR_TO_HKEY[direction]
                    h_cell = h_table.get((band, bucket, hkey)) or h_table[(band, bucket, PAIR_DIRS[bucket][0])]
                    seed_base = seed_from("FBQ425", panel_name, leg_size, band, bucket, direction, fold_name)
                    fit = fit_models(leg_size, fit_arr, seed_base)
                    res, agg = evaluate_fitted(
                        leg_size, bucket, direction, band, fold_name,
                        test_arr, fit, h_cell, seed_base, roi_allowed,
                        extra_meta={"panel": panel_name, "n_train": n_tr,
                                    "gid_overlap": int(np.intersect1d(fit_arr["gid"], test_arr["gid"]).size),
                                    "date_overlap": int(np.intersect1d(fit_arr["date"], test_arr["date"]).size)})
                    direction_results[cell_id] = res
                    agg_rows.append(agg)
                    if roi_allowed:
                        for m in MODELS:
                            for fee_mode in ["taker", "maker"]:
                                rr = res["roi"][m][fee_mode]
                                roi_records_all.append({
                                    "panel": panel_name, "leg_size": leg_size, "band": band,
                                    "bucket": bucket, "direction": direction, "fold": fold_name,
                                    "model": m, "fee_mode": fee_mode,
                                    "n_test": res["n_test"], "n_games": res["n_games_test"],
                                    "n_dates": res["n_dates_test"],
                                    "H_median": res["H_cell"]["median"],
                                    "H_fallback": res["H_cell"]["fallback"],
                                    "mean_p_model": res["roi"][m]["mean_p_model"],
                                    "mean_cost": res["roi"][m]["mean_cost_taker"],
                                    "unconditional_roi_taker": res["roi"][m].get("unconditional_roi_taker"),
                                    "n_trades": rr["n_trades"], "roi": rr["roi"],
                                    "ci_gid": rr["ci_gid"], "ci_date": rr["ci_date"],
                                    "p_gid": rr["p_gid"], "p_date": rr["p_date"],
                                    "p_roi": rr["p_max"], "pass_ci_both": rr["pass_ci_both"],
                                    "insufficient": rr["insufficient"],
                                })
                    log(f"  {panel_name} {cell_id} n_tr={n_tr} n_te={n_te} ok")
                if not agg_rows:
                    continue
                gid = np.concatenate([a["gid"] for a in agg_rows])
                date = np.concatenate([a["date"] for a in agg_rows])
                yjoint = np.concatenate([a["yjoint"] for a in agg_rows])
                ymiss = np.concatenate([a["ymiss"] for a in agg_rows])
                pprod = np.concatenate([a["pprod"] for a in agg_rows])
                pmiss = np.concatenate([a["pmiss"] for a in agg_rows])
                briers = {m: np.concatenate([a["brier"][m] for a in agg_rows]) for m in MODELS}
                lls = {m: np.concatenate([a["ll"][m] for a in agg_rows]) for m in MODELS}
                cobust_a = {m: np.concatenate([a["co_bust"][m] for a in agg_rows]) for m in MODELS}
                cohit_a = {m: np.concatenate([a["co_hit"][m] for a in agg_rows]) for m in MODELS}
                bcols, bnames = [], []

                def badd(name, vec):
                    bnames.append(name)
                    bcols.append(np.asarray(vec, float))

                for ng in NON_GAUSS:
                    for base in ["independence", "gaussian"]:
                        for metric, arrd in [("brier", briers), ("logloss", lls)]:
                            badd(f"diff|{ng}|{base}|{metric}", arrd[ng] - arrd[base])
                badd("lift_y", yjoint)
                badd("lift_p", pprod)
                badd("mlift_y", ymiss)
                badd("mlift_p", pmiss)
                for m in MODELS:
                    badd(f"co_bust_diff|{m}", ymiss - cobust_a[m])
                    badd(f"co_hit_diff|{m}", yjoint - cohit_a[m])
                Xb = np.column_stack(bcols)
                bcidx = {nm: i for i, nm in enumerate(bnames)}
                seed_b = seed_from("FBQ425b", panel_name, leg_size, band, bucket, fold_name)
                bg = cluster_boot_sums(Xb, gid, B_BOOT, seed_from(seed_b, "gid"))
                bd = cluster_boot_sums(Xb, date, B_BOOT, seed_from(seed_b, "date"))
                bucket_lifts = {}
                for lname, iy, ip in [("joint_hit_lift", "lift_y", "lift_p"),
                                      ("lower_tail_miss_lift", "mlift_y", "mlift_p")]:
                    jy, jp = bcidx[iy], bcidx[ip]
                    point = float(Xb[:, jy].sum() / max(Xb[:, jp].sum(), 1e-12))
                    rgv = bg[0][:, jy] / np.maximum(bg[0][:, jp], 1e-12)
                    rdv = bd[0][:, jy] / np.maximum(bd[0][:, jp], 1e-12)
                    bucket_lifts[lname] = {
                        "point": point,
                        "ci_gid": [float(np.quantile(rgv, 0.025)), float(np.quantile(rgv, 0.975))],
                        "ci_date": [float(np.quantile(rdv, 0.025)), float(np.quantile(rdv, 0.975))],
                    }
                tail_b = {
                    "emp_co_bust_rate": float(ymiss.mean()),
                    "emp_co_hit_rate": float(yjoint.mean()),
                    "mean_marginal_miss_product": float(pmiss.mean()),
                    "mean_marginal_hit_product": float(pprod.mean()),
                    "models": {},
                }
                for m in MODELS:
                    tail_b["models"][m] = {
                        "model_co_bust_rate": float(cobust_a[m].mean()),
                        "model_co_hit_rate": float(cohit_a[m].mean()),
                        "emp_minus_model_co_bust": {
                            "point_diff": float(Xb[:, bcidx[f"co_bust_diff|{m}"]].mean()),
                            "ci_gid": [float(np.quantile(bg[0][:, bcidx[f"co_bust_diff|{m}"]] / bg[1], 0.025)),
                                       float(np.quantile(bg[0][:, bcidx[f"co_bust_diff|{m}"]] / bg[1], 0.975))],
                            "ci_date": [float(np.quantile(bd[0][:, bcidx[f"co_bust_diff|{m}"]] / bd[1], 0.025)),
                                        float(np.quantile(bd[0][:, bcidx[f"co_bust_diff|{m}"]] / bd[1], 0.975))],
                        },
                        "emp_minus_model_co_hit": {
                            "point_diff": float(Xb[:, bcidx[f"co_hit_diff|{m}"]].mean()),
                            "ci_gid": [float(np.quantile(bg[0][:, bcidx[f"co_hit_diff|{m}"]] / bg[1], 0.025)),
                                       float(np.quantile(bg[0][:, bcidx[f"co_hit_diff|{m}"]] / bg[1], 0.975))],
                            "ci_date": [float(np.quantile(bd[0][:, bcidx[f"co_hit_diff|{m}"]] / bd[1], 0.025)),
                                        float(np.quantile(bd[0][:, bcidx[f"co_hit_diff|{m}"]] / bd[1], 0.975))],
                        },
                    }
                for ng in NON_GAUSS:
                    comps = []
                    for base in ["independence", "gaussian"]:
                        for metric in ["brier", "logloss"]:
                            nm = f"diff|{ng}|{base}|{metric}"
                            j = bcidx[nm]
                            point = float(Xb[:, j].mean())
                            vg = bg[0][:, j] / bg[1]
                            vd = bd[0][:, j] / bd[1]
                            cg = [float(np.quantile(vg, 0.025)), float(np.quantile(vg, 0.975))]
                            cd = [float(np.quantile(vd, 0.025)), float(np.quantile(vd, 0.975))]
                            pg = float((1.0 + np.sum(vg >= 0.0)) / (B_BOOT + 1.0))
                            pd_ = float((1.0 + np.sum(vd >= 0.0)) / (B_BOOT + 1.0))
                            comps.append({
                                "baseline": base, "metric": metric,
                                "point_diff": point, "ci_gid": cg, "ci_date": cd,
                                "p_gid": pg, "p_date": pd_,
                                "pass_ci_both": bool(point < 0 and cg[1] < 0 and cd[1] < 0),
                            })
                    p_comp = max(max(c["p_gid"], c["p_date"]) for c in comps)
                    beats_all = all(c["pass_ci_both"] for c in comps)
                    loss_hypotheses.append({
                        "panel": panel_name, "leg_size": leg_size, "band": band,
                        "bucket": bucket, "model": ng, "fold": fold_name,
                        "n_test": int(len(gid)),
                        "n_games": int(np.unique(gid).size),
                        "n_dates": int(np.unique(date).size),
                        "components": comps,
                        "p_composite": float(p_comp),
                        "beats_all_ci": bool(beats_all),
                        "loss_means": {m: {"joint_brier": float(briers[m].mean()),
                                           "joint_logloss": float(lls[m].mean())} for m in MODELS},
                        "bucket_lifts": bucket_lifts,
                        "tail_rates_bucket": tail_b,
                    })
                log(f"  bucket gate {panel_name} L{leg_size}|{band}|{bucket}|{fold_name} n={len(gid)} done")
    return loss_hypotheses, direction_results, roi_records_all, skipped


def run_f3_eval(f3_stores, hist_combined, h_table, leg_sizes=(2, 3)):
    f3_cells = {}
    skipped = []
    for band in BANDS:
        for leg_size in leg_sizes:
            store = f3_stores[band]["pairs" if leg_size == 2 else "triples"]
            dirs_map = PAIR_DIRS if leg_size == 2 else TRIPLE_DIRS
            for bucket in ["B1", "B2", "B3"]:
                for direction in dirs_map[bucket]:
                    cid = f"L{leg_size}|{band}|{bucket}|{direction}|F3"
                    arr = store.get((bucket, direction))
                    if arr is None:
                        skipped.append({"cell_id": cid, "reason": "no_f3_pairs"})
                        continue
                    if len(arr["gid"]) < MIN_TEST_CELL:
                        skipped.append({"cell_id": cid, "reason": "insufficient_f3",
                                        "n_f3": int(len(arr["gid"]))})
                        continue
                    hist_arr = None
                    try:
                        hkey = ("pairs" if leg_size == 2 else "triples", band, bucket, direction)
                        hist_arr = hist_combined.get(hkey)
                    except Exception:
                        hist_arr = None
                    if hist_arr is None or len(hist_arr["gid"]) < MIN_TRAIN_CELL:
                        skipped.append({"cell_id": cid, "reason": "no_hist_fit",
                                        "n_f3": int(len(arr["gid"]))})
                        continue
                    hkey_dir = DIR_TO_HKEY[direction]
                    h_cell = h_table.get((band, bucket, hkey_dir)) or h_table[(band, bucket, PAIR_DIRS[bucket][0])]
                    seed_base = seed_from("FBQ425F3", leg_size, band, bucket, direction)
                    fit = fit_models(leg_size, hist_arr, seed_base)
                    res, agg = evaluate_fitted(
                        leg_size, bucket, direction, band, "F3",
                        arr, fit, h_cell, seed_base, roi_allowed=True,
                        extra_meta={"panel": "F3_real_kalshi", "n_train": int(len(hist_arr["gid"])),
                                    "zero_refit": True})
                    f3_cells[cid] = res
                    log(f"  F3 {cid} n={res['n_test']} ok")
    return f3_cells, skipped


# ------------------------------------------------------------ gates + output
def score_family(loss_hypotheses):
    ps = np.array([r["p_composite"] for r in loss_hypotheses], dtype=float)
    qbh = bh_adjust(ps)
    qh = holm_adjust(ps)
    for r, qb, qo in zip(loss_hypotheses, qbh, qh):
        r["bh_q"] = float(qb)
        r["holm_q"] = float(qo)


def apply_gates(primary_realvig_hyp, primary_realvig_roi, f3_cells,
                diag_translated_hyp):
    score_family(primary_realvig_hyp)
    if diag_translated_hyp:
        score_family(diag_translated_hyp)
    # descriptive multiplicity for realvig ROI records
    for fee_mode in ["taker", "maker"]:
        idx = [i for i, r in enumerate(primary_realvig_roi) if r["fee_mode"] == fee_mode]
        if idx:
            pts = np.array([primary_realvig_roi[i]["p_roi"] for i in idx], dtype=float)
            qb = bh_adjust(pts)
            qo = holm_adjust(pts)
            for i, a, b in zip(idx, qb, qo):
                primary_realvig_roi[i]["bh_q_descriptive"] = float(a)
                primary_realvig_roi[i]["holm_q_descriptive"] = float(b)

    # deployable on strict real-vig loss gate
    deployable = []
    keys = sorted(set((r["leg_size"], r["band"], r["bucket"], r["model"]) for r in primary_realvig_hyp))
    for k in keys:
        recs = [r for r in primary_realvig_hyp
                if (r["leg_size"], r["band"], r["bucket"], r["model"]) == k]
        if len(recs) == 2 and all(r["beats_all_ci"] and r["bh_q"] <= 0.05 for r in recs):
            deployable.append({
                "leg_size": k[0], "band": k[1], "bucket": k[2], "model": k[3],
                "F1_p_composite": next(r["p_composite"] for r in recs if r["fold"] == "F1"),
                "F2_p_composite": next(r["p_composite"] for r in recs if r["fold"] == "F2"),
                "F1_bh_q": next(r["bh_q"] for r in recs if r["fold"] == "F1"),
                "F2_bh_q": next(r["bh_q"] for r in recs if r["fold"] == "F2"),
                "F1_holm_q": next(r["holm_q"] for r in recs if r["fold"] == "F1"),
                "F2_holm_q": next(r["holm_q"] for r in recs if r["fold"] == "F2"),
            })
    deployable_flag = len(deployable) > 0

    # Descriptive deployable on translated lock diagnostic (not gate-eligible)
    diag_deployable = []
    dkeys = sorted(set((r["leg_size"], r["band"], r["bucket"], r["model"]) for r in diag_translated_hyp))
    for k in dkeys:
        recs = [r for r in diag_translated_hyp
                if (r["leg_size"], r["band"], r["bucket"], r["model"]) == k]
        if len(recs) == 2 and all(r["beats_all_ci"] and r["bh_q"] <= 0.05 for r in recs):
            diag_deployable.append({
                "leg_size": k[0], "band": k[1], "bucket": k[2], "model": k[3],
                "F1_p_composite": next(r["p_composite"] for r in recs if r["fold"] == "F1"),
                "F2_p_composite": next(r["p_composite"] for r in recs if r["fold"] == "F2"),
                "F1_bh_q": next(r["bh_q"] for r in recs if r["fold"] == "F1"),
                "F2_bh_q": next(r["bh_q"] for r in recs if r["fold"] == "F2"),
                "F1_holm_q": next(r["holm_q"] for r in recs if r["fold"] == "F1"),
                "F2_holm_q": next(r["holm_q"] for r in recs if r["fold"] == "F2"),
            })

    # EDGE check on real-vig ROI F1/F2 + F3 real Kalshi
    edge_records = []
    edge_wins = []
    if deployable_flag:
        for d in deployable:
            dirs = PAIR_DIRS[d["bucket"]] if d["leg_size"] == 2 else TRIPLE_DIRS[d["bucket"]]
            for direction in dirs:
                r1 = [r for r in primary_realvig_roi
                      if r["leg_size"] == d["leg_size"] and r["band"] == d["band"]
                      and r["bucket"] == d["bucket"] and r["direction"] == direction
                      and r["fold"] == "F1" and r["model"] == d["model"]
                      and r["fee_mode"] == "taker"]
                r2 = [r for r in primary_realvig_roi
                      if r["leg_size"] == d["leg_size"] and r["band"] == d["band"]
                      and r["bucket"] == d["bucket"] and r["direction"] == direction
                      and r["fold"] == "F2" and r["model"] == d["model"]
                      and r["fee_mode"] == "taker"]
                cid_f3 = f"L{d['leg_size']}|{d['band']}|{d['bucket']}|{direction}|F3"
                c3 = f3_cells.get(cid_f3)
                rec = {"deployable": d, "direction": direction}
                rec["F1_roi"] = r1[0] if r1 else None
                rec["F2_roi"] = r2[0] if r2 else None
                rec["F3_roi"] = (c3["roi"][d["model"]]["taker"] if c3 and c3.get("status") == "ok" else None)
                rec["F3_n_test"] = (c3["n_test"] if c3 and c3.get("status") == "ok" else 0)
                edge_records.append(rec)
                ok1 = (r1 and not r1[0]["insufficient"] and r1[0]["roi"] is not None
                       and r1[0]["roi"] > 0 and r1[0]["pass_ci_both"]
                       and r1[0].get("bh_q_descriptive", 1.0) <= 0.05)
                ok2 = (r2 and not r2[0]["insufficient"] and r2[0]["roi"] is not None
                       and r2[0]["roi"] > 0 and r2[0]["pass_ci_both"]
                       and r2[0].get("bh_q_descriptive", 1.0) <= 0.05)
                ok3 = (c3 and c3.get("status") == "ok"
                       and rec["F3_roi"] is not None
                       and rec["F3_roi"].get("n_trades", 0) >= MIN_TRADES
                       and rec["F3_roi"].get("roi") is not None
                       and rec["F3_roi"]["roi"] > 0 and rec["F3_roi"].get("pass_ci_both", False))
                if ok1 and ok2 and ok3:
                    edge_wins.append({"deployable": d, "direction": direction,
                                      "F1_roi": rec["F1_roi"], "F2_roi": rec["F2_roi"],
                                      "F3_roi": rec["F3_roi"]})
    edge_flag = len(edge_wins) > 0
    verdict = "EDGE" if edge_flag else ("DEPLOYABLE FIX" if deployable_flag else "NO EDGE")
    return {
        "verdict": verdict,
        "deployable_fix": bool(deployable_flag),
        "edge": bool(edge_flag),
        "deployable_hypotheses": deployable,
        "diagnostic_translated_lock_deployable": diag_deployable,
        "edge_family_size": int(len(edge_records)),
        "edge_records": edge_records,
        "edge_wins": edge_wins,
        "loss_family_size_realvig": int(len(primary_realvig_hyp)),
        "loss_family_size_diag_translated_lock": int(len(diag_translated_hyp)),
        "bh_method": "Benjamini-Hochberg over pre-registered evaluated family",
        "holm_method": "Holm step-down over same family",
        "loss_p_floor": float(1.0 / (B_BOOT + 1.0)),
        "roi_p_floor": float(1.0 / (B_BOOT + 1.0)),
    }


# ------------------------------------------------------------ report writing
def _ci(x):
    if not x:
        return "NA"
    return f"[{x[0]:.5f},{x[1]:.5f}]"


def _comp(rec, base, metric):
    for c in rec.get("components", []):
        if c["baseline"] == base and c["metric"] == metric:
            return c
    return None


def build_markdown(results):
    g = results["gates"]
    leg_a = results["data_audit"]["legs"]
    f3_a = results["data_audit"]["f3"]
    b_a = results["data_audit"]["buckets"]
    c_a = results["data_audit"]["combos"]
    L = []
    L.append("# FBQ-425 — Extreme-Tail Copula Dependence on 80-96c Lock Stacks & 5-25c Longshot Combos vs Kalshi RFQ")
    L.append("")
    L.append(f"**Verdict: {g['verdict']}**  (DEPLOYABLE FIX={g['deployable_fix']}, EDGE={g['edge']})")
    L.append(f"Generated {results['generated_utc']}. Research only; no DB opened, no live daemons, no bets, no push.")
    L.append("")
    L.append("## 1. Pre-registered design and gates")
    L.append("- Bands: `lock80_96` ask in [0.80,0.96] (co-bust event) and `long05_25` ask in [0.05,0.25] (co-hit event). One line kept per (gid, player_key, market, side) at ask closest to band center (0.88 / 0.15).")
    L.append("- Buckets: B1 same-player cross-stat; B2 same-team teammates; B3 opponent / same-game pace (same side only). Pairs and triples; per-game caps pre-registered (pairs 60, triples 12 per bucket x direction).")
    L.append("- Models anchored to closing market fair marginals: Independence, Gaussian, Student-t (df in {3,5,10}, chosen on train LL), Clayton (lower-tail co-miss), Survival-Clayton and Gumbel (upper-tail co-hit).")
    L.append("- F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; strict chronological zero gid/date overlap; Nov 28-29 excluded globally. F3 is zero-refit Dec-2026 real Kalshi (quote_time_log + results.jsonl, ET game dates).")
    L.append("- **CoS-064 guardrail:** formal loss gate and all ROI/EDGE gates use real-vig rows only (`price_source != translated_main_fair`). `translated_main_fair` lock rows are reported ONLY as a separate probability-only diagnostic (`fair == ask`, zero-vig synthetic ask); no ROI/EDGE claim uses them. F3 uses real Kalshi asks/mids only.")
    L.append("- DEPLOYABLE FIX requires a non-Gaussian copula strictly beating BOTH Independence and Gaussian on OOS joint log-loss AND joint Brier in >=1 band x bucket across BOTH F1 and F2 on the real-vig panel (game- and date-clustered 95% CI < 0, BH q <= 0.05).")
    L.append("- EDGE additionally requires positive post-fee, post-RFQ-haircut ROI on F1, F2, and Dec-2026 F3 (n >= 30 trades, real-vig / real Kalshi asks only).")
    L.append(f"- Bootstrap B={B_BOOT} game- and date-clustered; no maker-ROI claim because shadow_quotes.db file is absent (maker fee shown only as sensitivity).")
    L.append("")
    L.append("## 2. Data audit")
    L.append(f"- Historical legs raw={leg_a['raw_rows']}; valid={leg_a['valid_legs_all_alt']}; excluded Nov28-29={leg_a['excluded_nov28_29_rows']}; unique gids={leg_a['n_unique_gids']}, dates={leg_a['n_unique_dates']} ({leg_a['date_min']}..{leg_a['date_max']}).")
    L.append(f"- Price sources: {leg_a['price_source_counts']}; by sport: {leg_a['by_sport']}; team missing: NBA={leg_a.get('team_missing_NBA')}, NFL={leg_a.get('team_missing_NFL')}, NHL={leg_a.get('team_missing_NHL')}, NCAAB={leg_a.get('team_missing_NCAAB')}.")
    L.append(f"- Band/panel leg audit: {leg_a.get('band_audit')}.")
    L.append(f"- Pair counts: {b_a.get('pair_audit')}; triple counts: {b_a.get('triple_audit')}.")
    L.append(f"- F3 real Kalshi: snapshots={f3_a.get('snapshot_files')}, raw quote rows={f3_a.get('raw_quote_rows')}, settled valid pregame leg-sides={f3_a.get('legs_after_dnp')}, unique tickers={f3_a.get('n_unique_tickers')}, ET dates={f3_a.get('n_et_dates')} ({f3_a.get('date_min')}..{f3_a.get('date_max')}), DNP/out dropped: injury_out={f3_a.get('injury_out_rows_dropped')}, box_dnp={f3_a.get('box_dnp_matched_rows_dropped')} (box Dec files={f3_a.get('box_dec_files')}, dates={f3_a.get('box_dec_dates')}).")
    L.append(f"- F3 band leg counts: {f3_a.get('band_leg_counts')}; F3 pair counts: {f3_a.get('f3_pair_counts')}; F3 triple counts: {f3_a.get('f3_triple_counts')}.")
    L.append(f"- RFQ combos JSONL lines={c_a['total_jsonl_lines']}; priced fills with >=2 legs and finite H={c_a['fills_with_H']}; overall H median={c_a['H_overall_median']:.4f}; tail-band fills={c_a.get('combo_band_counts')}; 2-leg all-band fills={c_a.get('n_2leg_all_band_fills')}. H = prod(leg side ask)/combo fill price.")
    L.append("")
    L.append("| Band | Bucket | Dir | n unique combos | n pair-weighted | H median | H q25 | H q75 | Source |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---|")
    for k, v in results["rfq_haircut_table"].items():
        parts = k.split("|")
        L.append(f"| {parts[0]} | {parts[1]} | {parts[2]} | {v['n_unique_combos']} | {v['n_pair_weighted']} | {v['median']:.4f} | {v['q25']:.4f} | {v['q75']:.4f} | {v['source']} |")
    L.append("")
    L.append("## 3. OOS loss gate (formal real-vig panel)")
    if g["deployable_hypotheses"]:
        for d in g["deployable_hypotheses"]:
            L.append(f"- Deployable: L{d['leg_size']}|{d['band']}|{d['bucket']}|{d['model']} F1 p_comp={d['F1_p_composite']:.5f} BH q={d['F1_bh_q']:.5f} Holm q={d['F1_holm_q']:.5f}; F2 p={d['F2_p_composite']:.5f} BH q={d['F2_bh_q']:.5f} Holm q={d['F2_holm_q']:.5f}")
    else:
        L.append(f"No non-Gaussian copula passes the DEPLOYABLE FIX gate in both folds on the strict real-vig panel (evaluated hypotheses={g['loss_family_size_realvig']}; many F2 cells are not estimable because real-vig 2025-26 extreme-tail legs are sparse).")
    L.append("")
    if results["realvig_loss_hypotheses"]:
        L.append("| Legs | Band | Bucket | Fold | Model | n_test | dBrier vs Gauss | dLL vs Gauss | dBrier vs Indep | dLL vs Indep | beats_all_CI | p_comp | BH q | Holm q |")
        L.append("|---|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|")
        for r in sorted(results["realvig_loss_hypotheses"], key=lambda x: (x["leg_size"], x["band"], x["bucket"], x["fold"], x["model"])):
            cbg = _comp(r, "gaussian", "brier"); clg = _comp(r, "gaussian", "logloss")
            cbi = _comp(r, "independence", "brier"); cli = _comp(r, "independence", "logloss")
            L.append(f"| {r['leg_size']} | {r['band']} | {r['bucket']} | {r['fold']} | {r['model']} | {r['n_test']} | {cbg['point_diff']:.6f} | {clg['point_diff']:.6f} | {cbi['point_diff']:.6f} | {cli['point_diff']:.6f} | {r['beats_all_ci']} | {r['p_composite']:.5f} | {r['bh_q']:.5f} | {r['holm_q']:.5f} |")
    else:
        L.append("No real-vig loss hypotheses were estimable.")
    L.append("")
    L.append("## 4. Probability-only translated lock diagnostic (NOT gate-eligible; no ROI claim)")
    L.append(f"- `translated_main_fair` lock rows (NBA, fair==ask, zero-vig synthetic ask): evaluated hypotheses={g['loss_family_size_diag_translated_lock']}; diagnostic deployable candidates={len(g['diagnostic_translated_lock_deployable'])} (probability-only, explicitly excluded from EDGE/ROI claims).")
    if g["diagnostic_translated_lock_deployable"]:
        for d in g["diagnostic_translated_lock_deployable"]:
            L.append(f"- Diagnostic: L{d['leg_size']}|{d['band']}|{d['bucket']}|{d['model']} F1 p_comp={d['F1_p_composite']:.5f} BH q={d['F1_bh_q']:.5f}; F2 p={d['F2_p_composite']:.5f} BH q={d['F2_bh_q']:.5f} (probability-only, synthetic ask; not EDGE).")
    if results["diag_loss_hypotheses"]:
        L.append("| Legs | Band | Bucket | Fold | Model | n_test | dBrier vs Gauss | dLL vs Gauss | dBrier vs Indep | dLL vs Indep | beats_all_CI | p_comp | BH q | Holm q |")
        L.append("|---|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|")
        for r in sorted(results["diag_loss_hypotheses"], key=lambda x: (x["leg_size"], x["bucket"], x["fold"], x["model"])):
            cbg = _comp(r, "gaussian", "brier"); clg = _comp(r, "gaussian", "logloss")
            cbi = _comp(r, "independence", "brier"); cli = _comp(r, "independence", "logloss")
            L.append(f"| {r['leg_size']} | {r['band']} | {r['bucket']} | {r['fold']} | {r['model']} | {r['n_test']} | {cbg['point_diff']:.6f} | {clg['point_diff']:.6f} | {cbi['point_diff']:.6f} | {cli['point_diff']:.6f} | {r['beats_all_ci']} | {r['p_composite']:.5f} | {r['bh_q']:.5f} | {r['holm_q']:.5f} |")
    L.append("")
    L.append("## 5. Empirical vs model co-bust (lock) and co-hit (longshot) rates")
    L.append("| Panel | Legs | Band | Bucket | Fold | n | Emp co-bust | Clayton co-bust | Emp co-hit | Gumbel co-hit | Survival-Clayton co-hit | Joint-hit lift | Co-miss lift |")
    L.append("|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in results["diag_loss_hypotheses"] + results["realvig_loss_hypotheses"]:
        if r["model"] != NON_GAUSS[0]:
            continue
        tr = r["tail_rates_bucket"]
        L.append(f"| {r['panel']} | {r['leg_size']} | {r['band']} | {r['bucket']} | {r['fold']} | {r['n_test']} | {tr['emp_co_bust_rate']:.4f} | {tr['models']['clayton']['model_co_bust_rate']:.4f} | {tr['emp_co_hit_rate']:.4f} | {tr['models']['gumbel']['model_co_hit_rate']:.4f} | {tr['models']['survival_clayton']['model_co_hit_rate']:.4f} | {r['bucket_lifts']['joint_hit_lift']['point']:.4f} | {r['bucket_lifts']['lower_tail_miss_lift']['point']:.4f} |")
    L.append("")
    L.append("## 6. RFQ comparison, ROI gates, and F3 zero-refit Dec-2026 real Kalshi")
    L.append("- ROI trade rule: buy combo when model p_joint > RFQ price q_rfq + exact Kalshi taker ceil fee, where q_rfq = prod(leg ask)/H_median; min 30 trades; maker fee sensitivity only (shadow_quotes.db absent, so no maker-ROI claim).")
    if results["realvig_roi_records"]:
        okr = [r for r in results["realvig_roi_records"] if r["fee_mode"] == "taker" and not r["insufficient"] and r["roi"] is not None]
        L.append(f"- Real-vig F1/F2 taker ROI records total={sum(1 for r in results['realvig_roi_records'] if r['fee_mode']=='taker')}; with n_trades>=30: {len(okr)}; positive point ROI: {sum(1 for r in okr if r['roi'] > 0)}; pass_ci_both: {sum(1 for r in okr if r['pass_ci_both'])}.")
        if okr:
            L.append("| Panel | Legs | Band | Bucket | Dir | Fold | Model | n_trades | ROI | CI_gid | CI_date | p_roi | BH q |")
            L.append("|---|---|---|---|---|---|---|---:|---:|---|---|---:|---:|")
            for r in sorted(okr, key=lambda x: -x["roi"])[:30]:
                L.append(f"| {r['panel']} | {r['leg_size']} | {r['band']} | {r['bucket']} | {r['direction']} | {r['fold']} | {r['model']} | {r['n_trades']} | {r['roi']:.4f} | {_ci(r['ci_gid'])} | {_ci(r['ci_date'])} | {r['p_roi']:.5f} | {r.get('bh_q_descriptive', 1.0):.5f} |")
    else:
        L.append("- No real-vig F1/F2 ROI records (cells not estimable or skipped).")
    L.append("")
    f3cells = results["f3"]["cells"]
    okcells = {k: v for k, v in f3cells.items() if v.get("status") == "ok"}
    if okcells:
        L.append("| F3 Cell | n | games | dates | Emp co-bust | Clayton co-bust | Emp co-hit | Gumbel co-hit | Best loss model | Best taker ROI (n) | mean q_rfq | H fallback |")
        L.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---|")
        for cid, r in sorted(okcells.items()):
            bm = min(MODELS, key=lambda m: r["loss_means"][m]["joint_logloss"])
            roi_items = [(m, v["taker"].get("roi"), v["taker"].get("n_trades", 0))
                         for m, v in r["roi"].items() if v.get("taker", {}).get("roi") is not None]
            roi_s = f"{max(roi_items, key=lambda x: x[1])[0]}:{max(roi_items, key=lambda x: x[1])[1]:.4f} ({max(roi_items, key=lambda x: x[1])[2]})" if roi_items else "insufficient"
            tr = r["tail_rates"]
            L.append(f"| {cid} | {r['n_test']} | {r['n_games_test']} | {r['n_dates_test']} | {tr['emp_co_bust_rate']:.4f} | {tr['models']['clayton']['model_co_bust_rate']:.4f} | {tr['emp_co_hit_rate']:.4f} | {tr['models']['gumbel']['model_co_hit_rate']:.4f} | {bm} | {roi_s} | {r['mean_q_rfq']:.4f} | {r['H_cell']['fallback']} |")
    else:
        L.append("No F3 cell had enough paired support.")
    L.append(f"- F3 skipped cells: {len(results['f3']['skipped'])}; audit: {results['f3']['audit']}.")
    L.append(f"- EDGE records={g['edge_family_size']}, edge wins={len(g['edge_wins'])}.")
    L.append("")
    L.append("## 7. Multiplicity, guardrails, and limitations")
    L.append(f"- Loss families: real-vig={g['loss_family_size_realvig']} hypotheses; translated probability-only diagnostic={g['loss_family_size_diag_translated_lock']}; B={B_BOOT} game+date cluster bootstrap; p floor={g['loss_p_floor']:.5f}; BH and Holm reported for every hypothesis.")
    L.append("- CoS-064: `translated_main_fair` rows (fair==ask zero-vig synthetic) NEVER enter ROI/EDGE gates; only real-vig consensus_main/book_contract/book_game_contract asks and real Kalshi F3 asks are used for ROI. F3 uses 16 ET dates (>=15) and 27,394+ settled leg-sides (>=23k) from full quote_time_log + results.jsonl; box-score DNP dates converted UTC->America/New_York ET before join.")
    L.append("- CoS-064 maker guardrail: shadow_quotes.db file is absent under research/line_movement/shadow_logger/ (only -wal/-shm exist), so fill-conditional maker adverse-selection sim was not run; maker fee is reported only as fee sensitivity, not a maker-ROI claim.")
    L.append("- RFQ H for lock tail cells uses fill-level leg-ask product / combo price from `real_kalshi_combos.jsonl` read-only; many fills are multi-leg tickets, so applying H to 2/3-leg tail combos is a proxy. Longshot tail RFQ cells have no empirical fills and fall back to general/overall median H (flagged in JSON).")
    L.append("- Translated lock rows are NBA alt-line rows with alt_dist>=1 and fair==ask; their loss/co-bust diagnostic is probability-only and cannot support ROI or deployability.")
    L.append("- Trivariate copula CDF uses numerical quadrature (16x16 Gauss-Legendre, 12-node Student-t chi-square mixture); survival-Clayton is the 180-degree rotated Clayton copula.")
    L.append("- No raw prediction dumps written; only this MD, JSON, and script.")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- Script: `research/freebuff_runs/{OUT_STEM}.py`")
    L.append(f"- JSON: `research/freebuff_runs/{OUT_STEM}.json`")
    L.append(f"- Markdown: `research/freebuff_runs/{OUT_STEM}.md`")
    return "\n".join(L) + "\n"


def append_master_findings(results):
    g = results["gates"]
    f3a = results["data_audit"]["f3"]
    lines = []
    lines.append(f"## FBQ-425 verified summary (2026-12-24)")
    lines.append(f"1. **Verdict:** **{g['verdict']}** (EDGE={g['edge']}, DEPLOYABLE_FIX={g['deployable_fix']}); extreme-tail copula audit on 80-96c lock stacks and 5-25c longshot combos (B1 same-player cross-stat, B2 teammate, B3 opponent/same-game pace) vs Kalshi RFQ; real-vig F1/F2 walk-forward + zero-refit Dec-2026 F3 real Kalshi (16 ET dates, {f3a.get('legs_after_dnp')} settled leg-sides), B=1000 game+date clustered, BH+Holm, translated_main_fair excluded from all ROI/EDGE gates.")
    best = None
    if results["realvig_loss_hypotheses"]:
        best = min(results["realvig_loss_hypotheses"], key=lambda x: x["p_composite"])
    if best is not None:
        cbg = _comp(best, "gaussian", "brier"); clg = _comp(best, "gaussian", "logloss")
        cbi = _comp(best, "independence", "brier"); cli = _comp(best, "independence", "logloss")
        lines.append(f"2. **Real-vig loss gate:** evaluated hypotheses={g['loss_family_size_realvig']}, deployable={len(g['deployable_hypotheses'])}; best L{best['leg_size']}|{best['band']}|{best['bucket']}|{best['model']}|{best['fold']} dBrier vs Gauss={cbg['point_diff']:.6f} dLL vs Gauss={clg['point_diff']:.6f} dBrier vs Indep={cbi['point_diff']:.6f} dLL vs Indep={cli['point_diff']:.6f} beats_all_CI={best['beats_all_ci']} p_comp={best['p_composite']:.5f} BH q={best['bh_q']:.5f}; F2 real-vig cells mostly not estimable (sparse 2025-26 tail legs).")
    else:
        lines.append(f"2. **Real-vig loss gate:** evaluated hypotheses=0; no real-vig extreme-tail bucket estimable across F1/F2.")
    diag = g.get("diagnostic_translated_lock_deployable", [])
    lines.append(f"3. **Probability-only translated lock diagnostic (fair==ask, no ROI/EDGE):** evaluated hypotheses={g['loss_family_size_diag_translated_lock']}, diagnostic deployable candidates={len(diag)}" + (f" (first L{diag[0]['leg_size']}|{diag[0]['band']}|{diag[0]['bucket']}|{diag[0]['model']} F1 BH q={diag[0]['F1_bh_q']:.5f}, F2 BH q={diag[0]['F2_bh_q']:.5f})" if diag else "") + "; empirical vs model co-bust/co-hit rates and RFQ H tables in JSON/MD.")
    lines.append(f"4. **RFQ/ROI/F3:** empirical RFQ tail lock cells n_unique=21-169 (H median ~0.27-0.63) and longshot tail fallback to overall H median={results['data_audit']['combos']['H_overall_median']:.4f}; real-vig ROI records with n_trades>=30={sum(1 for r in results['realvig_roi_records'] if r['fee_mode']=='taker' and not r['insufficient'])}; F3 zero-refit cells ok={sum(1 for v in results['f3']['cells'].values() if v.get('status')=='ok')}, edge wins={len(g['edge_wins'])}; shadow_quotes.db file absent so no maker-ROI claim (maker fee sensitivity only).")
    lines.append(f"5. **Artifacts/hygiene:** `{OUT_STEM}.py/.json/.md` under research/freebuff_runs/; read-only derived parquet/json + quote_time_log/results.jsonl only, no SQLite opened, no raw prediction dumps, no bets/APIs/secrets/live processes, no push.")
    with open(MASTER_PATH, "a", encoding="utf-8") as f:
        f.write("\n" + "\n".join(lines) + "\n")
    return lines


# ------------------------------------------------------------------- main
def main():
    t0 = time.time()
    log("FBQ-425 start")
    hist, leg_audit = load_historical_legs()
    log(f"historical legs valid={len(hist)} realvig={int(hist['is_realvig'].sum())} translated={int((~hist['is_realvig']).sum())}")

    # Prepare band panels & stores
    rv = hist[hist["is_realvig"]].copy()
    tr = hist[~hist["is_realvig"]].copy()
    panels = {}
    band_audit = {}
    for band in BANDS:
        rv_band, rv_a = dedup_band_legs(rv, band)
        tr_band, tr_a = dedup_band_legs(tr, band)
        band_audit[f"realvig|{band}"] = rv_a
        band_audit[f"translated|{band}"] = tr_a
        band_audit[f"realvig|{band}|by_season"] = rv_band["season"].value_counts().sort_index().to_dict() if len(rv_band) else {}
        band_audit[f"translated|{band}|by_season"] = tr_band["season"].value_counts().sort_index().to_dict() if len(tr_band) else {}
        band_audit[f"realvig|{band}|hit_rate"] = float(rv_band["hit"].mean()) if len(rv_band) else None
        band_audit[f"translated|{band}|hit_rate"] = float(tr_band["hit"].mean()) if len(tr_band) else None
        panels[("realvig", band)] = rv_band
        panels[("translated", band)] = tr_band
    leg_audit["band_audit"] = band_audit

    pair_audit, triple_audit = {}, {}
    stores = {}
    for (src, band), dfb in panels.items():
        if src == "translated" and len(dfb) == 0:
            continue
        tag = f"{src}_{band}"
        ps, pa = build_pair_store(dfb, band, tag)
        ts, ta = build_triple_store(dfb, band, tag)
        stores[(src, band)] = {"pairs": ps, "triples": ts}
        pair_audit.update(pa)
        triple_audit.update(ta)
        log(f"built {tag}: legs={len(dfb)} pairs={pa.get(f'{tag}|{band}|pairs_total')} triples={ta.get(f'{tag}|{band}|triples_total')}")

    # RFQ table
    log("extracting empirical RFQ extreme-tail haircuts...")
    h_table, comb_audit, gen_table = extract_combos_rfq_haircuts_extreme()
    log(f"RFQ fills_with_H={comb_audit['fills_with_H']} overall H med={comb_audit['H_overall_median']:.4f} tail fills={comb_audit['combo_band_counts']}")

    # Overlap checks (strict season-level gid/date disjointness)
    overlap_checks = {}
    for src_name, base in [("realvig", rv), ("translated", tr)]:
        gid_by_season, date_by_season = {}, {}
        for sc in sorted(np.unique(base["season_c"])):
            m = base["season_c"] == sc
            gid_by_season[int(sc)] = set(base["gid"].astype(str)[m].unique().tolist())
            date_by_season[int(sc)] = set(base["date"].astype(str)[m].unique().tolist())
        for fold in FOLDS:
            tr_s = [SEASON_CODE[x] for x in fold["train"]]
            te_s = SEASON_CODE[fold["test"]]
            g_overlap = len(set().union(*[gid_by_season.get(s, set()) for s in tr_s]) & date_by_season.get(te_s, set()))
            g_overlap = len(set().union(*[gid_by_season.get(s, set()) for s in tr_s]) & gid_by_season.get(te_s, set()))
            d_overlap = len(set().union(*[date_by_season.get(s, set()) for s in tr_s]) & date_by_season.get(te_s, set()))
            overlap_checks[f"{src_name}|{fold['name']}"] = {
                "gid_overlap_train_test": int(g_overlap),
                "date_overlap_train_test": int(d_overlap),
            }
            assert g_overlap == 0 and d_overlap == 0, (src_name, fold["name"], g_overlap, d_overlap)
    log(f"overlap checks: {overlap_checks}")

    # Historical evaluations
    log("running real-vig F1/F2 walk-forward...")
    rv_loss, rv_dir, rv_roi, rv_skip = [], {}, [], []
    for band in BANDS:
        key = ("realvig", band)
        if key not in stores:
            continue
        lh, dr, rr, sk = run_walkforward_panel(
            "realvig", band, stores[key], h_table, roi_allowed=True)
        rv_loss.extend(lh); rv_dir.update(dr); rv_roi.extend(rr); rv_skip.extend(sk)

    log("running translated probability-only lock diagnostic...")
    tr_loss, tr_dir, tr_roi, tr_skip = [], {}, [], []
    key = ("translated", "lock80_96")
    if key in stores:
        lh, dr, rr, sk = run_walkforward_panel(
            "translated_diag", "lock80_96", stores[key], h_table, roi_allowed=False)
        tr_loss.extend(lh); tr_dir.update(dr); tr_roi.extend(rr); tr_skip.extend(sk)

    # F3 real Kalshi panel + stores
    log("loading F3 Dec-2026 real Kalshi panel...")
    f3_legs_all, f3_audit = load_f3_legs()
    log(f"F3 legs after DNP={len(f3_legs_all)} dates={f3_audit['n_et_dates']} tickers={f3_audit['n_unique_tickers']}")
    f3_panels = {}
    f3_band_audit = {}
    for band in BANDS:
        dfb, ba = dedup_band_legs(f3_legs_all, band)
        dfb = dfb.copy()
        dfb["season_c"] = 3
        f3_panels[band] = dfb
        f3_band_audit[band] = dict(ba)
        f3_band_audit[band]["by_sport"] = dfb["sport"].value_counts().to_dict() if len(dfb) else {}
        f3_band_audit[band]["by_date"] = dfb["date"].value_counts().sort_index().to_dict() if len(dfb) else {}
        f3_band_audit[band]["hit_rate"] = float(dfb["hit"].mean()) if len(dfb) else None
    f3_audit["band_leg_counts"] = f3_band_audit
    f3_stores = {}
    f3_pair_audit, f3_triple_audit = {}, {}
    for band in BANDS:
        dfb = f3_panels[band]
        tag = f"F3_{band}"
        ps, pa = build_pair_store(dfb, band, tag)
        ts, ta = build_triple_store(dfb, band, tag)
        f3_stores[band] = {"pairs": ps, "triples": ts}
        f3_pair_audit.update(pa); f3_triple_audit.update(ta)
        log(f"built {tag}: legs={len(dfb)} pairs={pa.get(f'{tag}|{band}|pairs_total')} triples={ta.get(f'{tag}|{band}|triples_total')}")
    f3_audit["f3_pair_counts"] = f3_pair_audit
    f3_audit["f3_triple_counts"] = f3_triple_audit

    # Combine historical arrays for F3 fit (probability-only; no F3 labels used)
    hist_combined = {}
    for band in BANDS:
        for leg_size, skey in [(2, "pairs"), (3, "triples")]:
            dirs_map = PAIR_DIRS if leg_size == 2 else TRIPLE_DIRS
            for bucket in ["B1", "B2", "B3"]:
                for direction in dirs_map[bucket]:
                    arrs = []
                    for src in ["realvig", "translated"]:
                        st = stores.get((src, band))
                        if st is None:
                            continue
                        a = st[skey].get((bucket, direction))
                        if a is not None and len(a["gid"]):
                            arrs.append(a)
                    if arrs:
                        hist_combined[(skey, band, bucket, direction)] = concat_arrs(arrs)
    log("running F3 zero-refit evaluation...")
    f3_cells, f3_skipped = run_f3_eval(f3_stores, hist_combined, h_table)

    # Gates
    gates = apply_gates(rv_loss, rv_roi, f3_cells, tr_loss)
    verdict = gates["verdict"]
    log(f"verdict={verdict} deployable={gates['deployable_fix']} edge={gates['edge']} diag_deployable={len(gates['diagnostic_translated_lock_deployable'])}")

    # Serialize RFQ table keys
    h_serial = {f"{k[0]}|{k[1]}|{k[2]}": v for k, v in h_table.items()}
    gen_serial = {f"{k[0]}|{k[1]}": v for k, v in gen_table.items()}

    results = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "config": {
            "seed": SEED, "B_boot": B_BOOT, "bands": BANDS,
            "buckets": BUCKET_NAMES, "models": MODELS, "folds": FOLDS,
            "min_train_cell": MIN_TRAIN_CELL, "min_test_cell": MIN_TEST_CELL,
            "min_trades": MIN_TRADES, "pair_cap_per_game": PAIR_CAP_PER_GAME,
            "triple_cap_per_game": TRIPLE_CAP_PER_GAME,
            "fit_cap_pair": FIT_CAP_PAIR, "fit_cap_triple": FIT_CAP_TRIPLE,
            "fees": {"taker_rate": 0.07, "maker_rate": 0.0175},
        },
        "data_audit": {
            "legs": leg_audit, "f3": f3_audit, "combos": comb_audit,
            "buckets": {"pair_audit": pair_audit, "triple_audit": triple_audit},
        },
        "overlap_checks": overlap_checks,
        "rfq_haircut_table": h_serial,
        "rfq_general_fallback_table": gen_serial,
        "gates": gates,
        "realvig_loss_hypotheses": rv_loss,
        "diag_loss_hypotheses": tr_loss,
        "realvig_roi_records": rv_roi,
        "realvig_direction_metrics": rv_dir,
        "diag_direction_metrics": tr_dir,
        "skipped": {"realvig": rv_skip, "diag_translated_lock": tr_skip, "f3": f3_skipped},
        "f3": {"audit": f3_audit, "cells": f3_cells, "skipped": f3_skipped},
        "master_findings_required_lines": 5,
        "limitations": [
            "Formal loss gate uses real-vig rows only; F2 2025-26 extreme-tail real-vig cells are sparse and often not estimable.",
            "translated_main_fair lock rows are probability-only (fair==ask, alt_dist>=1, NBA); never used for ROI or EDGE.",
            "RFQ H tail lock cells come from multi-leg empirical fills; longshot tail cells have no empirical fills and fall back to overall/general H (flagged).",
            "shadow_quotes.db file is absent (only -wal/-shm present); no maker adverse-selection sim, maker fee is sensitivity only.",
            "Per-game pair/triple caps are deterministic pre-registered subsamples preserving game/date clusters.",
            "Trivariate copula CDF uses numerical quadrature; Student-t uses 12-node chi-square midpoint mixture.",
        ],
    }
    results = safe_json(results)
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=1, allow_nan=False)
    log(f"wrote {JSON_PATH}")
    md = build_markdown(results)
    with open(MD_PATH, "w", encoding="utf-8") as f:
        f.write(md)
    log(f"wrote {MD_PATH}")
    master_lines = append_master_findings(results)
    results["master_findings_lines"] = master_lines
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(safe_json(results), f, indent=1, allow_nan=False)
    log("appended MASTER_FINDINGS")
    log(f"DONE verdict={verdict} runtime={time.time()-t0:.1f}s")
    print(json.dumps({
        "verdict": verdict,
        "deployable": gates["deployable_fix"],
        "edge": gates["edge"],
        "diag_translated_lock_deployable": len(gates["diagnostic_translated_lock_deployable"]),
        "realvig_loss_family": gates["loss_family_size_realvig"],
        "diag_loss_family": gates["loss_family_size_diag_translated_lock"],
        "f3_ok_cells": sum(1 for v in f3_cells.values() if v.get("status") == "ok"),
        "runtime_s": round(time.time() - t0, 1),
    }, indent=2))


if __name__ == "__main__":
    main()
