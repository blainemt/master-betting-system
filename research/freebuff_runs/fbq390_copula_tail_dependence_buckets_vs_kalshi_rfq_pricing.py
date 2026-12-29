#!/usr/bin/env python3
"""
FBQ-390: Clayton vs Gumbel vs Student-t Copula Tail-Dependence Audit Across
4 Correlation Buckets (Same-Player, Teammate, Opponent-Pace, Cross-Game) vs
Empirical Kalshi RFQ Pricing.

Research only. Read-only inputs. No DB opens, no live daemons, no bets.
All outputs are compact JSON/MD plus a 5-line MASTER_FINDINGS append.
"""
from __future__ import annotations

import gc
import itertools
import json
import math
import os
import re
import time
import zlib
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import minimize_scalar
from scipy.special import ndtr, ndtri

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
LEGS_PATH = os.path.join(RUN, "fs_parlay_legs.parquet")
FORWARD_PATH = os.path.join(RUN, "fs_parlay_forward_legs.parquet")
NBA_BASE_PATH = os.path.join(RUN, "fs_nba_base.parquet")
NFL_DATA_PATH = os.path.join(RUN, "fs_nfl_dataset.parquet")
NHL_DATA_PATH = os.path.join(RUN, "fs_nhl_dataset.parquet")
NHL_CONTRACTS_PATH = os.path.join(RUN, "fs_nhl_contracts_features.parquet")
COMBOS_PATH = os.path.join(ROOT, "data", "real_kalshi_combos.jsonl")
OUT_STEM = "fbq390_copula_tail_dependence_buckets_vs_kalshi_rfq_pricing"
JSON_PATH = os.path.join(RUN, OUT_STEM + ".json")
MD_PATH = os.path.join(RUN, OUT_STEM + ".md")
MASTER_PATH = os.path.join(RUN, "MASTER_FINDINGS.md")

SEED = 3902026
B_BOOT = 2000
BAD_MMDD = {"11-28", "11-29"}
MIN_TRAIN_CELL = 50
MIN_TEST_CELL = 50
MIN_TRADES = 30
FIT_CAP_PAIR = 8000
FIT_CAP_TRIPLE = 2500
EPS = 1e-9
LL_EPS = 1e-12

# Structural caps (pre-registered for tractability; all B1 pairs kept).
PAIR_B2_CAP = 40
PAIR_B3_CAP = 50
PAIR_B4_SAME_CAP = 70
PAIR_B4_CROSS_CAP = 60
TRIPLE_B1_CAP = 1
TRIPLE_B2_CAP = 2
TRIPLE_B3_CAP = 2
TRIPLE_B4_SAME_CAP = 8
TRIPLE_B4_CROSS_CAP = 6

BUCKET_NAMES = {
    "B1": "same_player_cross_stat",
    "B2": "same_team_teammates",
    "B3": "opponent_same_game_pace",
    "B4": "cross_game_same_date",
}
PAIR_DIRS = {
    "B1": ["YES/YES", "NO/NO", "YES/NO"],
    "B2": ["YES/YES", "NO/NO", "YES/NO"],
    "B3": ["YES/YES", "NO/NO"],
    "B4": ["YES/YES", "NO/NO", "YES/NO"],
}
TRIPLE_DIRS = {
    "B1": ["YES", "NO", "MIX"],
    "B2": ["YES", "NO", "MIX"],
    "B3": ["YES", "NO"],
    "B4": ["YES", "NO", "MIX"],
}
DIR_TO_HKEY = {
    "YES/YES": "YES/YES", "NO/NO": "NO/NO", "YES/NO": "YES/NO",
    "YES": "YES/YES", "NO": "NO/NO", "MIX": "YES/NO",
}
MODELS = ["independence", "gaussian", "student_t", "clayton", "gumbel"]
NON_GAUSS = ["student_t", "clayton", "gumbel"]
MODEL_PRIORITY = ["student_t", "clayton", "gumbel"]
DEPLOY_PRIORITY = [(2, m) for m in MODEL_PRIORITY] + [(3, m) for m in MODEL_PRIORITY]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
SEASON_CODE = {"2023-24": 0, "2024-25": 1, "2025-26": 2}
SPORT_CODE = {"NBA": 0, "NFL": 1, "NHL": 2, "NCAAB": 3}
CODE_SPORT = {v: k for k, v in SPORT_CODE.items()}
KALSHI_BASE_TO_CODE = {
    "ATL": "ATL", "BOS": "BOS", "BKN": "BKN", "CHA": "CHA", "CHI": "CHI",
    "CLE": "CLE", "DAL": "DAL", "DEN": "DEN", "DET": "DET", "GS": "GSW",
    "GSW": "GSW", "HOU": "HOU", "IND": "IND", "LAC": "LAC", "LAL": "LAL",
    "MEM": "MEM", "MIA": "MIA", "MIL": "MIL", "MIN": "MIN", "NO": "NOP",
    "NOP": "NOP", "NY": "NYK", "NYK": "NYK", "OKC": "OKC", "ORL": "ORL",
    "PHI": "PHI", "PHX": "PHX", "PHO": "PHX", "POR": "POR", "SAC": "SAC",
    "SA": "SAS", "SAS": "SAS", "TOR": "TOR", "UTA": "UTA", "UTH": "UTA",
    "WAS": "WAS", "WSH": "WAS",
}


# ------------------------------------------------------------------ helpers
def log(msg):
    print(f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] {msg}", flush=True)


def seed_from(*parts):
    s = "|".join(str(p) for p in parts)
    return (SEED + zlib.crc32(s.encode("utf-8"))) % (2**31 - 1)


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
    out = np.zeros_like(a, dtype=float)
    aa = np.broadcast_to(a, out.shape).ravel()
    bb = np.broadcast_to(b, out.shape).ravel()
    res = np.zeros(aa.shape[0], dtype=float)
    for u, w in zip(_GL_X, _GL_W):
        z = aa + (bb - r * aa) / math.sqrt(max(1.0 - r * r, 1e-18)) * 0.0
        # conditional integral over t in [0, Phi(a)] via u-quantile substitution
        # P(X<=a,Y<=b) = int_{-inf}^{a} phi(x) Phi((b-rx)/sqrt(1-r^2)) dx
        # map x = Phi^{-1}(t), t = Phi(a)*u
        t = np.maximum(ndtr(aa) * u, 1e-15)
        x = ndtri(t)
        val = np.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)
        arg = (bb - r * x) / math.sqrt(max(1.0 - r * r, 1e-18))
        # dx = dt / phi(x), and dt = Phi(a) du, so phi(x)dx = Phi(a)du
        res += w * ndtr(aa) * ndtr(arg)
    out = res.reshape(np.shape(a))
    frechet_lo = np.maximum(ndtr(a) + ndtr(b) - 1.0, 0.0)
    frechet_hi = np.minimum(ndtr(a), ndtr(b))
    return np.clip(out, frechet_lo, frechet_hi)


# ------------------------------------------------------ trivariate normal CDF
def phi2_fast(a, b, rho):
    """16-node bivariate normal CDF for inner trivariate quadrature."""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if abs(rho) < 1e-12:
        return ndtr(a) * ndtr(b)
    r = float(np.clip(rho, -0.999999, 0.999999))
    aa = np.broadcast_to(a, np.broadcast(a, b).shape).ravel()
    bb = np.broadcast_to(b, np.broadcast(a, b).shape).ravel()
    pa = np.maximum(ndtr(aa), 1e-15)
    inv_s = 1.0 / math.sqrt(max(1.0 - r * r, 1e-18))
    res = np.zeros(aa.shape[0], dtype=float)
    for u, w in zip(_GL2_X, _GL2_W):
        t = np.maximum(pa * u, 1e-15)
        x = ndtri(t)
        arg = (bb - r * x) * inv_s
        res += w * ndtr(arg)
    out = res * pa
    out = out.reshape(np.broadcast(a, b).shape)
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
def cop2_cdf(u, v, fam, param):
    u = np.clip(np.asarray(u, dtype=float), 1e-12, 1.0 - 1e-12)
    v = np.clip(np.asarray(v, dtype=float), 1e-12, 1.0 - 1e-12)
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
        return res / len(_CHI_NODES[nu])
    if fam == "clayton":
        th = max(float(param), 1e-6)
        val = (u ** (-th) + v ** (-th) - 1.0) ** (-1.0 / th)
        return np.clip(val, np.maximum(u + v - 1.0, 0.0), np.minimum(u, v))
    if fam == "gumbel":
        th = max(float(param), 1.0)
        lu = -np.log(u)
        lv = -np.log(v)
        val = np.exp(-((lu ** th + lv ** th) ** (1.0 / th)))
        return np.clip(val, np.maximum(u + v - 1.0, 0.0), np.minimum(u, v))
    raise ValueError(fam)


def cop3_cdf(q1, q2, q3, fam, param):
    q1 = np.clip(np.asarray(q1, dtype=float), 1e-12, 1.0 - 1e-12)
    q2 = np.clip(np.asarray(q2, dtype=float), 1e-12, 1.0 - 1e-12)
    q3 = np.clip(np.asarray(q3, dtype=float), 1e-12, 1.0 - 1e-12)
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
        return res / len(_CHI_NODES[nu])
    if fam == "clayton":
        th = max(float(param), 1e-6)
        val = (q1 ** (-th) + q2 ** (-th) + q3 ** (-th) - 2.0) ** (-1.0 / th)
        return np.clip(val, np.maximum(q1 + q2 + q3 - 2.0, 0.0), np.minimum(np.minimum(q1, q2), q3))
    if fam == "gumbel":
        th = max(float(param), 1.0)
        lu, lv, lw = -np.log(q1), -np.log(q2), -np.log(q3)
        val = np.exp(-((lu ** th + lv ** th + lw ** th) ** (1.0 / th)))
        return np.clip(val, np.maximum(q1 + q2 + q3 - 2.0, 0.0), np.minimum(np.minimum(q1, q2), q3))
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
    """Fit independence, Gaussian, t (df 3/5/10), Clayton, Gumbel."""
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
    fits = {"independence": None}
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

    res = minimize_scalar(lambda th: negll("clayton", th), bounds=(0.01, 12.0),
                          method="bounded", options={"xatol": 1e-3})
    fits["clayton"] = {"param": float(res.x), "train_ll": -float(res.fun)}

    res = minimize_scalar(lambda th: negll("gumbel", th), bounds=(1.0001, 12.0),
                          method="bounded", options={"xatol": 1e-3})
    fits["gumbel"] = {"param": float(res.x), "train_ll": -float(res.fun)}
    return {"n_train_total": int(n), "n_train_used": int(len(p1)), "fits": fits}


def fit_triple_composite(p1, p2, p3, y1, y2, y3, seed, cap=None):
    """Composite bivariate likelihood on the 3 pairwise pairs, shared family param."""
    n = len(p1)
    if cap is not None and n > cap:
        rng = np.random.default_rng(seed)
        idx = rng.choice(n, cap, replace=False)
        p1, p2, p3, y1, y2, y3 = p1[idx], p2[idx], p3[idx], y1[idx], y2[idx], y3[idx]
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
            "side", "line", "ask", "fair", "hit", "alt_dist"]
    df = pd.read_parquet(LEGS_PATH, columns=cols)
    audit = {"raw_rows": int(len(df))}
    df = df[df["alt_dist"] == 0].copy()
    audit["main_line_alt_dist_0_rows"] = int(len(df))
    before = len(df)
    df = df[~md_bad(df["date"].to_numpy())].copy()
    audit["excluded_nov28_29_rows"] = int(before - len(df))
    for c in ["ask", "fair", "hit", "line"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    before = len(df)
    ok = (np.isfinite(df["fair"]) & np.isfinite(df["ask"])
          & (df["fair"] > 0) & (df["fair"] < 1)
          & (df["ask"] > 0) & (df["ask"] < 1) & df["hit"].isin([0, 1]))
    df = df[ok].copy().reset_index(drop=True)
    audit["valid_main_line_legs"] = int(len(df))
    audit["invalid_price_hit_rows_removed"] = int(before - len(df))
    audit["by_sport"] = df["sport"].value_counts().to_dict()
    audit["by_season"] = df["season"].value_counts().sort_index().to_dict()
    audit["n_unique_gids"] = int(df["gid"].nunique())
    audit["n_unique_dates"] = int(df["date"].nunique())
    audit["date_min"] = str(df["date"].min())
    audit["date_max"] = str(df["date"].max())
    df["side"] = df["side"].astype(str).str.upper()
    df["side_yes"] = (df["side"] == "YES").to_numpy()
    df["sport"] = df["sport"].astype(str)
    df["season"] = df["season"].astype(str)
    df["date"] = df["date"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["entity"] = df["entity"].astype(str)
    df["player_key"] = df["player_key"].astype(str)
    df["market"] = df["market"].astype(str)
    df["team"] = None
    df["opp"] = None

    # NBA team map (gid + entity -> player/team/opp)
    try:
        nb = pd.read_parquet(NBA_BASE_PATH)
        pcol = "player" if "player" in nb.columns else "player_name"
        ocol = "opp" if "opp" in nb.columns else "opponent"
        if all(c in nb.columns for c in ["gid", pcol, "team", ocol]):
            nbmap = nb[["gid", pcol, "team", ocol]].rename(
                columns={pcol: "player_name", ocol: "opponent"})
            nbmap = nbmap.drop_duplicates(["gid", "player_name"]).copy()
            nbmap["gid"] = nbmap["gid"].astype(str)
            nbmap["player_name"] = nbmap["player_name"].astype(str)
            idx = df.index[df["sport"] == "NBA"]
            x = df.loc[idx, ["gid", "entity"]].reset_index(drop=True)
            x = x.merge(nbmap, left_on=["gid", "entity"], right_on=["gid", "player_name"], how="left")
            df.loc[idx, "team"] = x["team"].to_numpy()
            df.loc[idx, "opp"] = x["opponent"].to_numpy()
    except Exception as e:
        audit["nba_map_error"] = repr(e)

    # NFL team map (gid + entity -> player_name/team/opponent)
    try:
        nf = pd.read_parquet(NFL_DATA_PATH)
        ocol = "opp" if "opp" in nf.columns else "opponent"
        if all(c in nf.columns for c in ["gid", "player_name", "team", ocol]):
            nfmap = nf[["gid", "player_name", "team", ocol]].rename(columns={ocol: "opponent"})
            nfmap = nfmap.drop_duplicates(["gid", "player_name"]).copy()
            nfmap["gid"] = nfmap["gid"].astype(str)
            nfmap["player_name"] = nfmap["player_name"].astype(str)
            idx = df.index[df["sport"] == "NFL"]
            x = df.loc[idx, ["gid", "entity"]].reset_index(drop=True)
            x = x.merge(nfmap, left_on=["gid", "entity"], right_on=["gid", "player_name"], how="left")
            df.loc[idx, "team"] = x["team"].to_numpy()
            df.loc[idx, "opp"] = x["opponent"].to_numpy()
    except Exception as e:
        audit["nfl_map_error"] = repr(e)

    # NHL map via contracts features (gid+entity+stat -> pid) then dataset (gid+pid -> team/opp)
    try:
        nc = pd.read_parquet(NHL_CONTRACTS_PATH)
        nd = pd.read_parquet(NHL_DATA_PATH)
        stat_map = {"player_points": "points", "player_shots_on_goal": "sog"}
        pcol = "player" if "player" in nc.columns else "player_name"
        if "gid" in nc.columns and "stat" in nc.columns and "pid" in nc.columns and pcol in nc.columns:
            ncm = nc[["gid", pcol, "stat", "pid"]].rename(columns={pcol: "player"})
            ncm = ncm.drop_duplicates(["gid", "player", "stat"]).copy()
            ncm["gid"] = ncm["gid"].astype(str)
            ncm["player"] = ncm["player"].astype(str)
            ndp = "pid" if "pid" in nd.columns else None
            ndo = "opp" if "opp" in nd.columns else "opponent"
            ndm = nd[["gid", "pid", "team", ndo]].rename(columns={ndo: "opponent"})
            ndm = ndm.drop_duplicates(["gid", "pid"]).copy()
            ndm["gid"] = ndm["gid"].astype(str)
            ndm["pid"] = ndm["pid"].astype(str)
            idx = df.index[df["sport"] == "NHL"]
            x = df.loc[idx, ["gid", "entity", "market"]].reset_index(drop=True)
            x["stat"] = x["market"].map(stat_map)
            x = x.merge(ncm, left_on=["gid", "entity", "stat"], right_on=["gid", "player", "stat"], how="left")
            x["pid"] = x["pid"].astype(str)
            x = x.merge(ndm, on=["gid", "pid"], how="left")
            df.loc[idx, "team"] = x["team"].to_numpy()
            df.loc[idx, "opp"] = x["opponent"].to_numpy()
    except Exception as e:
        audit["nhl_map_error"] = repr(e)

    for sp in ["NBA", "NFL", "NHL", "NCAAB"]:
        sub = df[df["sport"] == sp]
        audit[f"team_missing_{sp}"] = int(sub["team"].isna().sum())
        audit[f"n_{sp}"] = int(len(sub))
    df["season_c"] = df["season"].map(SEASON_CODE).fillna(-1).astype(np.int8)
    df["sport_c"] = df["sport"].map(SPORT_CODE).fillna(255).astype(np.uint8)
    return df, audit


def extract_combos_rfq_haircuts():
    """Read-only extraction of empirical Kalshi RFQ combo haircuts."""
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
    fills = []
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
                        with open(p, "r", encoding="utf-8") as f:
                            x = json.load(f)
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
            for k in ("market_ask", "ask", "ask_at_build", "side_ask", "price",
                      "yes_ask", "ask_now", "live_ask"):
                v = l.get(k)
                if v is not None:
                    try:
                        vv = float(v)
                        if math.isfinite(vv) and vv > 0:
                            return vv
                    except Exception:
                        pass
        elif isinstance(l, (list, tuple)):
            for v in l:
                try:
                    vv = float(v)
                    if math.isfinite(vv) and 0 < vv < 1:
                        return vv
                except Exception:
                    pass
        return np.nan

    def leg_side(l):
        if not isinstance(l, dict):
            return None
        s = str(l.get("side", "")).lower()
        if s in ("yes", "no"):
            return s
        return None

    def parse_leg(l):
        if not isinstance(l, dict):
            return None
        ticker = str(l.get("ticker") or l.get("market_ticker") or "")
        parts = ticker.split("-")
        series = str(l.get("series") or (parts[0] if parts else ""))
        event = str(l.get("event") or (parts[1] if len(parts) > 1 else ""))
        ent_tok = parts[2] if len(parts) > 2 else ""
        sport_raw = str(l.get("sport") or "").lower()
        if not sport_raw:
            su = series.upper()
            if "NCAAB" in su or "NCAAM" in su:
                sport_raw = "ncaab"
            elif "NFL" in su:
                sport_raw = "nfl"
            elif "NHL" in su:
                sport_raw = "nhl"
            elif "NBA" in su:
                sport_raw = "nba"
            else:
                sport_raw = "other"
        sport = {"nba": "NBA", "nfl": "NFL", "nhl": "NHL", "ncaab": "NCAAB"}.get(sport_raw, "OTHER")
        game = str(l.get("game") or event or "")
        gkey = event if event else game.replace(" ", "")
        # date token from event like 26NOV27DENPIT or explicit start_utc/date
        date_key = event[:7] if len(event) >= 7 else ""
        if not date_key:
            st = str(l.get("start_utc") or l.get("tip_pt") or l.get("kickoff") or l.get("date") or "")
            date_key = st[:10]
        market = str(l.get("market") or l.get("stat") or series)
        who = l.get("player") or l.get("who") or l.get("name")
        if not who:
            if ent_tok and not re.match(r"^[A-Z]{2,4}(?:\d|[A-Z]{0,4}\d)", ent_tok):
                who = ent_tok
        who = str(who or "")
        team = l.get("team")
        team = str(team) if team else ""
        # infer team from player ticker prefix against teams hidden in event token
        if not team and who and ent_tok:
            m = re.match(r"([A-Z]{2,3})", ent_tok.upper())
            if m and len(event) >= 9:
                tail = event[7:]
                pref = m.group(1)
                if pref in tail:
                    team = pref
        # game-level legs (spread/total/winner) often have no player
        kind = str(l.get("kind") or "").upper()
        if not who and kind == "PROP":
            who = ent_tok
        return {
            "ticker": ticker, "series": series, "sport": sport, "game_key": gkey,
            "date_key": date_key, "market": market, "player": who, "team": team,
            "side": leg_side(l), "ask": leg_ask(l),
        }

    cell_vals = defaultdict(list)   # (bucket, pair_dir) -> unique combo H list
    pair_cell_vals = defaultdict(list)  # pair-weighted H list
    seen_fill_H = []
    cell_pass_counts = defaultdict(int)
    bucket_fill_counts = defaultdict(int)
    source_types = defaultdict(int)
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
        legs_raw = load_legs(d)
        if len(legs_raw) < 2:
            # keep fills with prod_ask fallback only when no leg list: cannot bucket
            continue
        legs = [x for x in (parse_leg(l) for l in legs_raw) if x is not None]
        if len(legs) < 2:
            continue
        prod_leg = 1.0
        ok_legs = True
        for l in legs:
            a = l["ask"]
            if not (math.isfinite(a) and a > 0):
                ok_legs = False
                break
            prod_leg *= a
        if not ok_legs:
            pa = d.get("prod_ask")
            if pa is not None:
                try:
                    v = float(pa)
                    if math.isfinite(v) and v > 0:
                        prod_leg = v
                        ok_legs = True
                except Exception:
                    pass
            if not ok_legs and d.get("posted_mult") is not None:
                try:
                    v = float(d.get("posted_mult"))
                    if math.isfinite(v) and v > 0:
                        prod_leg = 1.0 / v
                        ok_legs = True
                except Exception:
                    pass
        if not (ok_legs and prod_leg > 0):
            continue
        H = prod_leg / price
        if not (math.isfinite(H) and H > 0):
            continue
        seen_fill_H.append(H)
        source_types[str(d.get("source") or d.get("tag") or "unknown")] += 1
        # classify all leg pairs (unordered)
        n = len(legs)
        combo_cells = set()
        for i in range(n):
            a = legs[i]
            for j in range(i + 1, n):
                b = legs[j]
                bucket = None
                if a["game_key"] and a["game_key"] == b["game_key"]:
                    same_player = bool(a["player"] and a["player"] == b["player"])
                    if same_player:
                        if a["market"] != b["market"]:
                            bucket = "B1"
                        else:
                            continue  # same player same market: complement/duplicate
                    else:
                        if a["team"] and b["team"] and a["team"] == b["team"] and a["player"] and b["player"]:
                            bucket = "B2"
                        else:
                            bucket = "B3"
                else:
                    if a["date_key"] and a["date_key"] == b["date_key"]:
                        bucket = "B4"
                    else:
                        continue
                if bucket is None:
                    continue
                sa = (a["side"] == "yes")
                sb = (b["side"] == "yes")
                if a["side"] is None or b["side"] is None:
                    # default to yes for combo legs that omit side
                    sa = a["side"] != "no"
                    sb = b["side"] != "no"
                if bucket == "B3" and sa != sb:
                    continue
                if sa and sb:
                    pdir = "YES/YES"
                elif (not sa) and (not sb):
                    pdir = "NO/NO"
                else:
                    pdir = "YES/NO"
                combo_cells.add((bucket, pdir))
                pair_cell_vals[(bucket, pdir)].append(H)
        for cell in combo_cells:
            cell_vals[cell].append(H)
            cell_pass_counts[cell] += 1
            bucket_fill_counts[cell[0]] += 1
    audit["fills_with_legs_and_H"] = int(len(seen_fill_H))
    audit["H_overall_median"] = float(np.median(seen_fill_H)) if seen_fill_H else None
    audit["source_types"] = dict(source_types)
    # Build H table for the 11 pair cells (+ triple direction mapping)
    h_table = {}
    for bucket in ["B1", "B2", "B3", "B4"]:
        for pdir in PAIR_DIRS[bucket]:
            vals = np.asarray(cell_vals.get((bucket, pdir), []), dtype=float)
            pvals = np.asarray(pair_cell_vals.get((bucket, pdir), []), dtype=float)
            if len(vals) > 0:
                h_table[(bucket, pdir)] = {
                    "n_unique_combos": int(len(vals)),
                    "n_pair_weighted": int(len(pvals)),
                    "median": float(np.median(vals)),
                    "q25": float(np.quantile(vals, 0.25)),
                    "q75": float(np.quantile(vals, 0.75)),
                    "mean": float(np.mean(vals)),
                    "min": float(np.min(vals)),
                    "max": float(np.max(vals)),
                    "pair_weighted_median": float(np.median(pvals)) if len(pvals) else None,
                }
            else:
                h_table[(bucket, pdir)] = None
    all_H = np.asarray(seen_fill_H, dtype=float)
    fallback = float(np.median(all_H)) if len(all_H) else 1.0
    for bucket in ["B1", "B2", "B3", "B4"]:
        for pdir in PAIR_DIRS[bucket]:
            if h_table[(bucket, pdir)] is None or h_table[(bucket, pdir)]["n_unique_combos"] < 5:
                h_table[(bucket, pdir)] = {
                    "n_unique_combos": 0, "n_pair_weighted": 0,
                    "median": fallback, "q25": fallback, "q75": fallback,
                    "mean": fallback, "min": fallback, "max": fallback,
                    "pair_weighted_median": fallback, "fallback": True,
                }
    return h_table, audit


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


def make_leg_arrays(df):
    n = len(df)
    gid_vals = np.asarray(df["gid"].astype(str).tolist(), dtype=object)
    date_vals = np.asarray(df["date"].astype(str).tolist(), dtype=object)
    mkt_vals = np.asarray(df["market"].astype(str).tolist(), dtype=object)
    pl_vals = np.asarray(df["player_key"].astype(str).tolist(), dtype=object)
    gid_codes, _gid_uniques = pd.factorize(gid_vals, sort=False)
    date_codes, _date_uniques = pd.factorize(date_vals, sort=False)
    mkt_codes, _mkt_uniques = pd.factorize(mkt_vals, sort=False)
    pl_codes, _pl_uniques = pd.factorize(pl_vals, sort=False)
    gid_c, date_c, mkt_c, pl_c = gid_codes, date_codes, mkt_codes, pl_codes
    team_c = pd.factorize(df["team"].fillna("__NA__"), sort=False)[0]
    na_team = pd.factorize(df["team"].fillna("__NA__"), sort=False)[1]
    # make all missing team codes -1 by checking original missing
    team_c = np.asarray(team_c, dtype=np.int64).copy()
    team_c[df["team"].isna().to_numpy()] = -1
    arr = {
        "n": n,
        "gid": np.asarray(gid_c, dtype=np.int32),
        "date": np.asarray(date_c, dtype=np.int32),
        "season": df["season_c"].to_numpy(dtype=np.int8),
        "sport": df["sport_c"].to_numpy(dtype=np.uint8),
        "side": df["side_yes"].to_numpy(dtype=bool),
        "market": np.asarray(mkt_c, dtype=np.int32),
        "player": np.asarray(pl_c, dtype=np.int32),
        "team": team_c.astype(np.int32),
        "ask": df["ask"].to_numpy(dtype=np.float64),
        "fair": df["fair"].to_numpy(dtype=np.float64),
        "hit": df["hit"].to_numpy(dtype=np.float64),
        "date_names": None,
        "gid_names": None,
    }
    return arr


def _add_pairs(store, i, j, bucket, A, sub=None, rng=None):
    if len(i) == 0:
        return 0
    i = np.asarray(i, dtype=np.int64)
    j = np.asarray(j, dtype=np.int64)
    si = A["side"][i]
    sj = A["side"][j]
    dirs = np.where(si & sj, "YES/YES", np.where((~si) & (~sj), "NO/NO", "YES/NO"))
    if bucket == "B3":
        keep = si == sj
        i, j, dirs, si, sj = i[keep], j[keep], dirs[keep], si[keep], sj[keep]
        if len(i) == 0:
            return 0
    total = 0
    for d in np.unique(dirs):
        m = dirs == d
        ii, jj = i[m], j[m]
        subv = np.full(len(ii), 255, dtype=np.uint8)
        if sub is not None:
            subv = np.asarray(sub, dtype=np.uint8)[m]
        chunk = {
            "gid": A["gid"][ii].astype(np.int32),
            "date": A["date"][ii].astype(np.int32),
            "season": A["season"][ii].astype(np.int8),
            "sport": A["sport"][ii].astype(np.uint8),
            "sub": subv,
            "m1": A["market"][ii].astype(np.int32),
            "m2": A["market"][jj].astype(np.int32),
            "ask1": A["ask"][ii].astype(np.float64),
            "ask2": A["ask"][jj].astype(np.float64),
            "p1": A["fair"][ii].astype(np.float64),
            "p2": A["fair"][jj].astype(np.float64),
            "y1": A["hit"][ii].astype(np.float64),
            "y2": A["hit"][jj].astype(np.float64),
        }
        store.add((bucket, str(d)), chunk)
        total += len(ii)
    return total


def _sample_keys(keys, cap, rng):
    keys = np.unique(keys)
    if len(keys) > cap:
        sel = rng.choice(len(keys), cap, replace=False)
        keys = np.sort(keys[sel])
    return keys


def build_pairs(A):
    log("building pair buckets...")
    store = ChunkStore()
    n = A["n"]
    gid, date, season = A["gid"], A["date"], A["season"]
    sport, side, market = A["sport"], A["side"], A["market"]
    player, team = A["player"], A["team"]
    player_sport = sport != SPORT_CODE["NCAAB"]
    B = 2**32
    build_audit = {}

    # B1 same player cross-stat (all pairs, player sports)
    g1 = pd.DataFrame({"gid": gid[player_sport], "player": player[player_sport],
                       "pos": np.where(player_sport)[0]})
    for _k, gg in g1.groupby(["gid", "player"], sort=False):
        pos = gg["pos"].to_numpy()
        npos = len(pos)
        if npos < 2:
            continue
        ii, jj = np.triu_indices(npos, 1)
        mk = market[pos]
        keep = mk[ii] != mk[jj]
        if keep.any():
            _add_pairs(store, pos[ii[keep]], pos[jj[keep]], "B1", A)
    build_audit["B1_pairs"] = sum(store.count(k) for k in store.keys() if k[0] == "B1")
    log(f"  B1 pairs={build_audit['B1_pairs']}")

    # B2 same game same team different players (player sports, capped/team-game)
    mask2 = player_sport & (team >= 0)
    g2 = pd.DataFrame({"gid": gid[mask2], "team": team[mask2],
                       "pos": np.where(mask2)[0]})
    for (gidv, teamv), gg in g2.groupby(["gid", "team"], sort=False):
        pos = gg["pos"].to_numpy()
        npos = len(pos)
        if npos < 2:
            continue
        ii, jj = np.triu_indices(npos, 1)
        pl = player[pos]
        keep = pl[ii] != pl[jj]
        ii, jj = ii[keep], jj[keep]
        if len(ii) == 0:
            continue
        if len(ii) > PAIR_B2_CAP:
            rng = np.random.default_rng(seed_from("B2", int(gidv), int(teamv)))
            sel = rng.choice(len(ii), PAIR_B2_CAP, replace=False)
            ii, jj = ii[sel], jj[sel]
        _add_pairs(store, pos[ii], pos[jj], "B2", A)
    build_audit["B2_pairs"] = sum(store.count(k) for k in store.keys() if k[0] == "B2")
    log(f"  B2 pairs={build_audit['B2_pairs']}")

    # B3 opponent / same-game pace: player sports diff teams same side; NCAAB diff markets same side
    mask3 = player_sport & (team >= 0)
    g3 = pd.DataFrame({"gid": gid[mask3], "pos": np.where(mask3)[0]})
    for gidv, gg in g3.groupby("gid", sort=False):
        pos = gg["pos"].to_numpy()
        if len(pos) < 2:
            continue
        ii, jj = np.triu_indices(len(pos), 1)
        keep = (team[pos][ii] != team[pos][jj]) & (side[pos][ii] == side[pos][jj])
        ii, jj = pos[ii[keep]], pos[jj[keep]]
        if len(ii) == 0:
            continue
        if len(ii) > PAIR_B3_CAP:
            rng = np.random.default_rng(seed_from("B3", "player", int(gidv)))
            sel = rng.choice(len(ii), PAIR_B3_CAP, replace=False)
            ii, jj = ii[sel], jj[sel]
        _add_pairs(store, ii, jj, "B3", A)
    mask_ncaa = ~player_sport
    g3b = pd.DataFrame({"gid": gid[mask_ncaa], "pos": np.where(mask_ncaa)[0]})
    for gidv, gg in g3b.groupby("gid", sort=False):
        pos = gg["pos"].to_numpy()
        if len(pos) < 2:
            continue
        ii, jj = np.triu_indices(len(pos), 1)
        keep = (market[pos][ii] != market[pos][jj]) & (side[pos][ii] == side[pos][jj])
        ii, jj = pos[ii[keep]], pos[jj[keep]]
        if len(ii):
            _add_pairs(store, ii, jj, "B3", A)
    build_audit["B3_pairs"] = sum(store.count(k) for k in store.keys() if k[0] == "B3")
    log(f"  B3 pairs={build_audit['B3_pairs']}")

    # B4 cross-game same-date: sampled same-sport and cross-sport per date
    g4 = pd.DataFrame({"date": date, "pos": np.arange(n)})
    for datev, gg in g4.groupby("date", sort=False):
        pos = gg["pos"].to_numpy()
        if len(pos) < 2:
            continue
        rng = np.random.default_rng(seed_from("B4", "pairs", int(datev)))
        # same sport
        same_keys = []
        for sp in np.unique(sport[pos]):
            arr = pos[sport[pos] == sp]
            if len(arr) < 2 or len(np.unique(gid[arr])) < 2:
                continue
            m = max(PAIR_B4_SAME_CAP * 6, 300)
            a = arr[rng.integers(0, len(arr), size=m)]
            b = arr[rng.integers(0, len(arr), size=m)]
            keep = (a != b) & (gid[a] != gid[b])
            if keep.any():
                aa, bb = a[keep], b[keep]
                keys = np.minimum(aa, bb).astype(np.int64) * n + np.maximum(aa, bb)
                same_keys.append(keys)
        if same_keys:
            keys = _sample_keys(np.concatenate(same_keys), PAIR_B4_SAME_CAP, rng)
            ii = (keys // n).astype(np.int64)
            jj = (keys % n).astype(np.int64)
            _add_pairs(store, ii, jj, "B4", A, sub=np.zeros(len(ii), dtype=np.uint8))
        # cross sport
        cross_keys = []
        sports_here = list(np.unique(sport[pos]))
        by_sp = {sp: pos[sport[pos] == sp] for sp in sports_here}
        for ia in range(len(sports_here)):
            for ib in range(ia + 1, len(sports_here)):
                a_arr = by_sp[sports_here[ia]]
                b_arr = by_sp[sports_here[ib]]
                m = max(PAIR_B4_CROSS_CAP * 4, 200)
                a = a_arr[rng.integers(0, len(a_arr), size=m)]
                b = b_arr[rng.integers(0, len(b_arr), size=m)]
                keys = np.minimum(a, b).astype(np.int64) * n + np.maximum(a, b)
                cross_keys.append(keys)
        if cross_keys:
            keys = _sample_keys(np.concatenate(cross_keys), PAIR_B4_CROSS_CAP, rng)
            ii = (keys // n).astype(np.int64)
            jj = (keys % n).astype(np.int64)
            _add_pairs(store, ii, jj, "B4", A, sub=np.ones(len(ii), dtype=np.uint8))
    build_audit["B4_pairs"] = sum(store.count(k) for k in store.keys() if k[0] == "B4")
    log(f"  B4 pairs={build_audit['B4_pairs']}")
    build_audit["pair_cell_counts"] = {f"{k[0]}|{k[1]}": store.count(k) for k in sorted(store.keys())}
    return store, build_audit


def _add_triples(store, i, j, k, bucket, A, sub=None):
    if len(i) == 0:
        return 0
    i = np.asarray(i, dtype=np.int64)
    j = np.asarray(j, dtype=np.int64)
    k = np.asarray(k, dtype=np.int64)
    si, sj, sk = A["side"][i], A["side"][j], A["side"][k]
    dirs = np.where(si & sj & sk, "YES", np.where((~si) & (~sj) & (~sk), "NO", "MIX"))
    if bucket == "B3":
        keep = (si == sj) & (sj == sk)
        i, j, k, dirs = i[keep], j[keep], k[keep], dirs[keep]
        if len(i) == 0:
            return 0
    total = 0
    for d in np.unique(dirs):
        m = dirs == d
        ii, jj, kk = i[m], j[m], k[m]
        subv = np.full(len(ii), 255, dtype=np.uint8)
        if sub is not None:
            subv = np.asarray(sub, dtype=np.uint8)[m]
        chunk = {
            "gid": A["gid"][ii].astype(np.int32),
            "date": A["date"][ii].astype(np.int32),
            "season": A["season"][ii].astype(np.int8),
            "sport": A["sport"][ii].astype(np.uint8),
            "sub": subv,
            "m1": A["market"][ii].astype(np.int32),
            "m2": A["market"][jj].astype(np.int32),
            "m3": A["market"][kk].astype(np.int32),
            "ask1": A["ask"][ii].astype(np.float64),
            "ask2": A["ask"][jj].astype(np.float64),
            "ask3": A["ask"][kk].astype(np.float64),
            "p1": A["fair"][ii].astype(np.float64),
            "p2": A["fair"][jj].astype(np.float64),
            "p3": A["fair"][kk].astype(np.float64),
            "y1": A["hit"][ii].astype(np.float64),
            "y2": A["hit"][jj].astype(np.float64),
            "y3": A["hit"][kk].astype(np.float64),
        }
        store.add((bucket, str(d)), chunk)
        total += len(ii)
    return total


def build_triples(A):
    log("building triple buckets...")
    store = ChunkStore()
    n = A["n"]
    gid, date = A["gid"], A["date"]
    sport, side, market = A["sport"], A["side"], A["market"]
    player, team = A["player"], A["team"]
    player_sport = sport != SPORT_CODE["NCAAB"]
    build_audit = {}

    # B1 triples: 3 distinct markets same player
    g1 = pd.DataFrame({"gid": gid[player_sport], "player": player[player_sport],
                       "pos": np.where(player_sport)[0]})
    for (gidv, plv), gg in g1.groupby(["gid", "player"], sort=False):
        pos = gg["pos"].to_numpy()
        if len(pos) < 3:
            continue
        combos = []
        for c in itertools.combinations(range(len(pos)), 3):
            mks = {market[pos[c[0]]], market[pos[c[1]]], market[pos[c[2]]]}
            if len(mks) == 3:
                combos.append(c)
        if not combos:
            continue
        if len(combos) > TRIPLE_B1_CAP:
            rng = np.random.default_rng(seed_from("B1", "triples", int(gidv), int(plv)))
            sel = rng.choice(len(combos), TRIPLE_B1_CAP, replace=False)
            combos = [combos[s] for s in sel]
        ii = np.array([pos[c[0]] for c in combos], dtype=np.int64)
        jj = np.array([pos[c[1]] for c in combos], dtype=np.int64)
        kk = np.array([pos[c[2]] for c in combos], dtype=np.int64)
        _add_triples(store, ii, jj, kk, "B1", A)
    build_audit["B1_triples"] = sum(store.count(kk) for kk in store.keys() if kk[0] == "B1")
    log(f"  B1 triples={build_audit['B1_triples']}")

    # B2 triples: 3 distinct players same team-game
    mask2 = player_sport & (team >= 0)
    g2 = pd.DataFrame({"gid": gid[mask2], "team": team[mask2],
                       "pos": np.where(mask2)[0]})
    for (gidv, teamv), gg in g2.groupby(["gid", "team"], sort=False):
        pos = gg["pos"].to_numpy()
        if len(pos) < 3:
            continue
        rng = np.random.default_rng(seed_from("B2", "triples", int(gidv), int(teamv)))
        m = max(TRIPLE_B2_CAP * 30, 200)
        cand = rng.integers(0, len(pos), size=(m, 3))
        p0 = pos[cand[:, 0]]
        p1 = pos[cand[:, 1]]
        p2 = pos[cand[:, 2]]
        keep = ((player[p0] != player[p1]) & (player[p0] != player[p2])
                & (player[p1] != player[p2]) & (p0 != p1) & (p0 != p2) & (p1 != p2))
        p0, p1, p2 = p0[keep], p1[keep], p2[keep]
        if len(p0) == 0:
            continue
        aa = np.minimum(np.minimum(p0, p1), p2)
        cc = np.maximum(np.maximum(p0, p1), p2)
        bb = p0 + p1 + p2 - aa - cc
        keys = aa.astype(np.int64) * n * n + bb.astype(np.int64) * n + cc.astype(np.int64)
        keys = _sample_keys(keys, TRIPLE_B2_CAP, rng)
        ii = keys // (n * n)
        rem = keys % (n * n)
        jj = rem // n
        kk = rem % n
        _add_triples(store, ii, jj, kk, "B2", A)
    build_audit["B2_triples"] = sum(store.count(kk) for kk in store.keys() if kk[0] == "B2")
    log(f"  B2 triples={build_audit['B2_triples']}")

    # B3 triples: player sports same gid >=2 teams same side; NCAAB 3 markets same side
    mask3 = player_sport & (team >= 0)
    g3 = pd.DataFrame({"gid": gid[mask3], "pos": np.where(mask3)[0]})
    for gidv, gg in g3.groupby("gid", sort=False):
        pos = gg["pos"].to_numpy()
        if len(pos) < 3:
            continue
        rng = np.random.default_rng(seed_from("B3", "triples", int(gidv)))
        m = max(TRIPLE_B3_CAP * 30, 200)
        cand = rng.integers(0, len(pos), size=(m, 3))
        p0, p1, p2 = pos[cand[:, 0]], pos[cand[:, 1]], pos[cand[:, 2]]
        keep = ((p0 != p1) & (p0 != p2) & (p1 != p2)
                & (side[p0] == side[p1]) & (side[p1] == side[p2])
                & (player[p0] != player[p1]) & (player[p0] != player[p2]) & (player[p1] != player[p2]))
        t0, t1, t2 = team[p0], team[p1], team[p2]
        keep &= (((t0 != t1) | (t0 != t2) | (t1 != t2)))
        p0, p1, p2 = p0[keep], p1[keep], p2[keep]
        if len(p0) == 0:
            continue
        aa = np.minimum(np.minimum(p0, p1), p2)
        cc = np.maximum(np.maximum(p0, p1), p2)
        bb = p0 + p1 + p2 - aa - cc
        keys = aa.astype(np.int64) * n * n + bb.astype(np.int64) * n + cc.astype(np.int64)
        keys = _sample_keys(keys, TRIPLE_B3_CAP, rng)
        ii = keys // (n * n)
        rem = keys % (n * n)
        jj = rem // n
        kk = rem % n
        _add_triples(store, ii, jj, kk, "B3", A)
    mask_ncaa = ~player_sport
    g3b = pd.DataFrame({"gid": gid[mask_ncaa], "pos": np.where(mask_ncaa)[0]})
    for gidv, gg in g3b.groupby("gid", sort=False):
        pos = gg["pos"].to_numpy()
        if len(pos) < 3:
            continue
        for sval in [True, False]:
            sub = pos[side[pos] == sval]
            if len(sub) >= 3 and len(set(market[sub])) >= 3:
                # deterministic one triple: first 3 distinct markets
                chosen = []
                seen_m = set()
                for p in sub:
                    mk = market[p]
                    if mk not in seen_m:
                        seen_m.add(mk)
                        chosen.append(p)
                    if len(chosen) == 3:
                        break
                if len(chosen) == 3:
                    _add_triples(store, np.array([chosen[0]]), np.array([chosen[1]]),
                                 np.array([chosen[2]]), "B3", A)
    build_audit["B3_triples"] = sum(store.count(kk) for kk in store.keys() if kk[0] == "B3")
    log(f"  B3 triples={build_audit['B3_triples']}")

    # B4 triples per date: 3 distinct gids, same-sport / cross-sport
    g4 = pd.DataFrame({"date": date, "pos": np.arange(n)})
    for datev, gg in g4.groupby("date", sort=False):
        pos = gg["pos"].to_numpy()
        if len(pos) < 3:
            continue
        rng = np.random.default_rng(seed_from("B4", "triples", int(datev)))
        # same-sport candidates
        same_keys = []
        for sp in np.unique(sport[pos]):
            arr = pos[sport[pos] == sp]
            if len(arr) < 3 or len(np.unique(gid[arr])) < 3:
                continue
            m = max(TRIPLE_B4_SAME_CAP * 50, 300)
            idx = arr[rng.integers(0, len(arr), size=(m, 3))]
            p0, p1, p2 = idx[:, 0], idx[:, 1], idx[:, 2]
            keep = ((gid[p0] != gid[p1]) & (gid[p0] != gid[p2]) & (gid[p1] != gid[p2])
                    & (p0 != p1) & (p0 != p2) & (p1 != p2))
            p0, p1, p2 = p0[keep], p1[keep], p2[keep]
            if len(p0):
                aa = np.minimum(np.minimum(p0, p1), p2)
                cc = np.maximum(np.maximum(p0, p1), p2)
                bb = p0 + p1 + p2 - aa - cc
                same_keys.append(aa.astype(np.int64) * n * n + bb.astype(np.int64) * n + cc.astype(np.int64))
        if same_keys:
            keys = _sample_keys(np.concatenate(same_keys), TRIPLE_B4_SAME_CAP, rng)
            ii = keys // (n * n)
            rem = keys % (n * n)
            jj = rem // n
            kk = rem % n
            _add_triples(store, ii, jj, kk, "B4", A, sub=np.zeros(len(ii), dtype=np.uint8))
        # cross-sport candidates (not all same sport)
        m = max(TRIPLE_B4_CROSS_CAP * 60, 300)
        idx = pos[rng.integers(0, len(pos), size=(m, 3))]
        p0, p1, p2 = idx[:, 0], idx[:, 1], idx[:, 2]
        keep = ((gid[p0] != gid[p1]) & (gid[p0] != gid[p2]) & (gid[p1] != gid[p2])
                & (p0 != p1) & (p0 != p2) & (p1 != p2)
                & ~((sport[p0] == sport[p1]) & (sport[p1] == sport[p2])))
        p0, p1, p2 = p0[keep], p1[keep], p2[keep]
        if len(p0):
            aa = np.minimum(np.minimum(p0, p1), p2)
            cc = np.maximum(np.maximum(p0, p1), p2)
            bb = p0 + p1 + p2 - aa - cc
            keys = aa.astype(np.int64) * n * n + bb.astype(np.int64) * n + cc.astype(np.int64)
            keys = _sample_keys(keys, TRIPLE_B4_CROSS_CAP, rng)
            ii = keys // (n * n)
            rem = keys % (n * n)
            jj = rem // n
            kk = rem % n
            _add_triples(store, ii, jj, kk, "B4", A, sub=np.ones(len(ii), dtype=np.uint8))
    build_audit["B4_triples"] = sum(store.count(kk) for kk in store.keys() if kk[0] == "B4")
    log(f"  B4 triples={build_audit['B4_triples']}")
    build_audit["triple_cell_counts"] = {f"{kk[0]}|{kk[1]}": store.count(kk) for kk in sorted(store.keys())}
    return store, build_audit


# --------------------------------------------- bootstrap + cell evaluation
def kalshi_fee(q, rate):
    q = np.clip(np.asarray(q, float), 0.0, 1.0)
    return np.ceil(rate * q * (1.0 - q) * 100.0 - 1e-12) / 100.0


def cluster_boot_sums(X, codes, B=B_BOOT, seed=SEED, chunk=200):
    """Cluster bootstrap sums for all columns of X simultaneously."""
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
        if cc == ch:
            rr = rows
        else:
            rr = np.repeat(np.arange(cc), C)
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


def evaluate_direction(leg_size, bucket, direction, fold_name, train_codes,
                       test_code, arr, h_table, seed_base):
    tr = np.isin(arr["season"], train_codes)
    te = arr["season"] == test_code
    n_tr = int(tr.sum())
    n_te = int(te.sum())
    gid_overlap = int(np.intersect1d(arr["gid"][tr], arr["gid"][te]).size)
    date_overlap = int(np.intersect1d(arr["date"][tr], arr["date"][te]).size)
    hkey = DIR_TO_HKEY[direction]
    hrow = h_table.get((bucket, hkey)) or h_table[(bucket, PAIR_DIRS[bucket][0])]
    Hmed = float(hrow["median"])
    Hq25 = float(hrow["q25"])
    Hq75 = float(hrow["q75"])
    base_res = {
        "leg_size": leg_size, "bucket": bucket, "direction": direction,
        "fold": fold_name, "n_train": n_tr, "n_test": n_te,
        "gid_overlap": gid_overlap, "date_overlap": date_overlap,
        "H_cell": {"median": Hmed, "q25": Hq25, "q75": Hq75,
                   "n_unique_combos": hrow.get("n_unique_combos"),
                   "n_pair_weighted": hrow.get("n_pair_weighted")},
    }
    if n_tr < MIN_TRAIN_CELL or n_te < MIN_TEST_CELL:
        base_res["status"] = "insufficient"
        return base_res, None

    if leg_size == 2:
        p1tr, p2tr = arr["p1"][tr], arr["p2"][tr]
        y1tr, y2tr = arr["y1"][tr], arr["y2"][tr]
        fit = fit_bivariate(p1tr, p2tr, y1tr, y2tr, seed_base, cap=FIT_CAP_PAIR)
        p1, p2 = arr["p1"][te], arr["p2"][te]
        y1, y2 = arr["y1"][te], arr["y2"][te]
        preds = {m: pair_predict(p1, p2, m, fit["fits"][m]["param"]) for m in MODELS}
        prod_ask = arr["ask1"][te] * arr["ask2"][te]
        yjoint = y1 * y2
        ymiss = (1.0 - y1) * (1.0 - y2)
        pprod = p1 * p2
        pmiss = (1.0 - p1) * (1.0 - p2)
    else:
        p1tr, p2tr, p3tr = arr["p1"][tr], arr["p2"][tr], arr["p3"][tr]
        y1tr, y2tr, y3tr = arr["y1"][tr], arr["y2"][tr], arr["y3"][tr]
        fit = fit_triple_composite(p1tr, p2tr, p3tr, y1tr, y2tr, y3tr,
                                   seed_base, cap=FIT_CAP_TRIPLE)
        p1, p2, p3 = arr["p1"][te], arr["p2"][te], arr["p3"][te]
        y1, y2, y3 = arr["y1"][te], arr["y2"][te], arr["y3"][te]
        preds = {m: triple_predict(p1, p2, p3, m, fit["fits"][m]["param"]) for m in MODELS}
        prod_ask = arr["ask1"][te] * arr["ask2"][te] * arr["ask3"][te]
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

    # X columns for cluster bootstrap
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
    # ROI columns per model
    sel_counts = {}
    for m in MODELS:
        sel = (preds[m] > cost_taker).astype(float)
        sel_counts[m] = int(sel.sum())
        addcol(f"roi_taker_net|{m}", sel * (yjoint - cost_taker))
        addcol(f"roi_taker_cost|{m}", sel * cost_taker)
        addcol(f"roi_maker_net|{m}", sel * (yjoint - cost_maker))
        addcol(f"roi_maker_cost|{m}", sel * cost_maker)
        addcol(f"roi_nsel|{m}", sel)
    X = np.column_stack(cols)
    cidx = {nm: i for i, nm in enumerate(col_names)}
    codes_gid = arr["gid"][te]
    codes_date = arr["date"][te]
    gid_codes = codes_gid
    date_codes = codes_date
    # separate seeds by cell/fold/cluster
    s_g = seed_from(seed_base, "gid")
    s_d = seed_from(seed_base, "date")
    bg = cluster_boot_sums(X, gid_codes, B_BOOT, s_g)
    bd = cluster_boot_sums(X, date_codes, B_BOOT, s_d)
    bsums = (X.sum(axis=0, keepdims=True), bg[0], bd[0])
    bNs = (None, bg[1], bd[1])

    # loss comparisons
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
                    "point": point, "ci_gid": cg, "ci_date": cd,
                    "p_gid": pg, "p_date": pd_, "p_max": max(pg, pd_),
                    "pass_ci_both": bool(point < 0 and cg[1] < 0 and cd[1] < 0),
                }

    # lifts
    def lift_stats(iy, ip):
        point = float(X[:, iy].sum() / max(X[:, ip].sum(), 1e-12))
        rg_ = bg[0][:, iy] / np.maximum(bg[0][:, ip], 1e-12)
        rd_ = bd[0][:, iy] / np.maximum(bd[0][:, ip], 1e-12)
        return {"point": point,
                "ci_gid": [float(np.quantile(rg_, 0.025)), float(np.quantile(rg_, 0.975))],
                "ci_date": [float(np.quantile(rd_, 0.025)), float(np.quantile(rd_, 0.975))]}
    lifts = {
        "joint_hit_lift": lift_stats(cidx["lift_y"], cidx["lift_p"]),
        "lower_tail_miss_lift": lift_stats(cidx["mlift_y"], cidx["mlift_p"]),
        "emp_joint_hit_rate": float(yjoint.mean()),
        "mean_marginal_product": float(pprod.mean()),
        "emp_all_miss_rate": float(ymiss.mean()),
        "mean_marginal_miss_product": float(pmiss.mean()),
    }

    # ROI per model
    roi_out = {}
    for m in MODELS:
        taker = _roi_stats_from_boot(bsums, cidx[f"roi_taker_net|{m}"],
                                     cidx[f"roi_taker_cost|{m}"], sel_counts[m], B_BOOT)
        maker = _roi_stats_from_boot(bsums, cidx[f"roi_maker_net|{m}"],
                                     cidx[f"roi_maker_cost|{m}"], sel_counts[m], B_BOOT)
        # unconditional all-pair ROI at taker/maker cost (new trade every pair)
        uncond_taker = float((yjoint - cost_taker).sum() / max(cost_taker.sum(), 1e-12))
        uncond_maker = float((yjoint - cost_maker).sum() / max(cost_maker.sum(), 1e-12))
        roi_out[m] = {"taker": taker, "maker": maker,
                      "unconditional_roi_taker": uncond_taker,
                      "unconditional_roi_maker": uncond_maker,
                      "mean_p_model": float(preds[m].mean()),
                      "mean_cost_taker": float(cost_taker.mean())}

    # mean losses and params
    loss_means = {m: {"joint_brier": float(briers[m].mean()),
                      "joint_logloss": float(lls[m].mean())} for m in MODELS}
    fit_compact = {}
    for m in MODELS:
        fm = fit["fits"][m]
        fit_compact[m] = {"param": fm["param"], "train_ll": fm["train_ll"]}
    res = dict(base_res)
    res.update({
        "status": "ok",
        "n_games_test": int(np.unique(codes_gid).size),
        "n_dates_test": int(np.unique(codes_date).size),
        "fit_n_train_used": fit.get("n_train_used", fit.get("n_triples_used")),
        "fit": fit_compact,
        "loss_means": loss_means,
        "loss_diffs": loss_out,
        "lifts": lifts,
        "roi": roi_out,
        "mean_q_rfq": float(q_rfq.mean()),
        "mean_cost_taker": float(cost_taker.mean()),
        "mean_cost_maker": float(cost_maker.mean()),
    })
    agg = {
        "bucket": bucket, "direction": direction, "leg_size": leg_size,
        "gid": codes_gid, "date": codes_date, "sub": arr["sub"][te],
        "yjoint": yjoint, "ymiss": ymiss, "pprod": pprod, "pmiss": pmiss,
        "brier": briers, "ll": lls,
    }
    return res, agg


# ------------------------------------------------------------ main evaluation
def run_walkforward(A, pair_store, triple_store, h_table, leg_sizes=(2, 3)):
    loss_hypotheses = []
    direction_results = {}
    roi_records_all = []
    skipped = []
    # strict chronological leg-level zero overlap assertions (season gid/date sets)
    gid_by_season = {}
    date_by_season = {}
    for sc in sorted(np.unique(A["season"])):
        m = A["season"] == sc
        gid_by_season[int(sc)] = set(np.unique(A["gid"][m]).tolist())
        date_by_season[int(sc)] = set(np.unique(A["date"][m]).tolist())
    overlap_checks = {}
    for fold in FOLDS:
        tr_s = [SEASON_CODE[x] for x in fold["train"]]
        te_s = SEASON_CODE[fold["test"]]
        og = len(set().union(*[gid_by_season.get(s, set()) for s in tr_s]) & date_by_season.get(te_s, set()))
        od = len(set().union(*[gid_by_season.get(s, set()) for s in tr_s]) & gid_by_season.get(te_s, set()))
        # correct separate checks below
        g_overlap = len(set().union(*[gid_by_season.get(s, set()) for s in tr_s]) & gid_by_season.get(te_s, set()))
        d_overlap = len(set().union(*[date_by_season.get(s, set()) for s in tr_s]) & date_by_season.get(te_s, set()))
        overlap_checks[fold["name"]] = {"gid_overlap_train_test": int(g_overlap),
                                        "date_overlap_train_test": int(d_overlap)}
        assert g_overlap == 0 and d_overlap == 0, (fold["name"], g_overlap, d_overlap)

    for fold in FOLDS:
        fold_name = fold["name"]
        train_codes = [SEASON_CODE[x] for x in fold["train"]]
        test_code = SEASON_CODE[fold["test"]]
        for leg_size in leg_sizes:
            store = pair_store if leg_size == 2 else triple_store
            dirs_map = PAIR_DIRS if leg_size == 2 else TRIPLE_DIRS
            for bucket in ["B1", "B2", "B3", "B4"]:
                agg_rows = []
                for direction in dirs_map[bucket]:
                    arr = store.get((bucket, direction))
                    cell_id = f"L{leg_size}|{bucket}|{direction}|{fold_name}"
                    if arr is None:
                        skipped.append({"cell_id": cell_id, "reason": "no_pairs"})
                        continue
                    seed_base = seed_from("FBQ390", leg_size, bucket, direction, fold_name)
                    log(f"eval {cell_id} n={len(arr['gid'])}")
                    res, agg = evaluate_direction(
                        leg_size, bucket, direction, fold_name, train_codes,
                        test_code, arr, h_table, seed_base)
                    direction_results[cell_id] = res
                    if res.get("status") == "ok":
                        if agg is not None:
                            agg_rows.append(agg)
                        # flat ROI records for descriptive and gate
                        for m in MODELS:
                            for fee_mode in ["taker", "maker"]:
                                rr = res["roi"][m][fee_mode]
                                rec = {
                                    "leg_size": leg_size, "bucket": bucket,
                                    "direction": direction, "fold": fold_name,
                                    "model": m, "fee_mode": fee_mode,
                                    "n_test": res["n_test"],
                                    "n_games": res["n_games_test"],
                                    "n_dates": res["n_dates_test"],
                                    "H_median": res["H_cell"]["median"],
                                    "H_q25": res["H_cell"]["q25"],
                                    "H_q75": res["H_cell"]["q75"],
                                    "mean_p_model": res["roi"][m]["mean_p_model"],
                                    "mean_cost": res["roi"][m]["mean_cost_taker"],
                                    "unconditional_roi_taker": res["roi"][m]["unconditional_roi_taker"],
                                    "unconditional_roi_maker": res["roi"][m]["unconditional_roi_maker"],
                                    "n_trades": rr["n_trades"], "roi": rr["roi"],
                                    "ci_gid": rr["ci_gid"], "ci_date": rr["ci_date"],
                                    "p_gid": rr["p_gid"], "p_date": rr["p_date"],
                                    "p_roi": rr["p_max"],
                                    "pass_ci_both": rr["pass_ci_both"],
                                    "insufficient": rr["insufficient"],
                                }
                                roi_records_all.append(rec)
                    else:
                        skipped.append({"cell_id": cell_id, "reason": res.get("status"),
                                        "n_train": res["n_train"], "n_test": res["n_test"]})
                # bucket-level loss gate aggregation
                if not agg_rows:
                    continue
                gid = np.concatenate([a["gid"] for a in agg_rows])
                date = np.concatenate([a["date"] for a in agg_rows])
                sub = np.concatenate([a["sub"] for a in agg_rows])
                yjoint = np.concatenate([a["yjoint"] for a in agg_rows])
                ymiss = np.concatenate([a["ymiss"] for a in agg_rows])
                pprod = np.concatenate([a["pprod"] for a in agg_rows])
                pmiss = np.concatenate([a["pmiss"] for a in agg_rows])
                briers = {m: np.concatenate([a["brier"][m] for a in agg_rows]) for m in MODELS}
                lls = {m: np.concatenate([a["ll"][m] for a in agg_rows]) for m in MODELS}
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
                Xb = np.column_stack(bcols)
                bcidx = {nm: i for i, nm in enumerate(bnames)}
                bs = seed_from("FBQ390", "bucket", leg_size, bucket, fold_name)
                bg = cluster_boot_sums(Xb, gid, B_BOOT, seed_from(bs, "gid"))
                bd = cluster_boot_sums(Xb, date, B_BOOT, seed_from(bs, "date"))

                def blift(iy, ip):
                    point = float(Xb[:, iy].sum() / max(Xb[:, ip].sum(), 1e-12))
                    rg_ = bg[0][:, iy] / np.maximum(bg[0][:, ip], 1e-12)
                    rd_ = bd[0][:, iy] / np.maximum(bd[0][:, ip], 1e-12)
                    return {"point": point,
                            "ci_gid": [float(np.quantile(rg_, 0.025)), float(np.quantile(rg_, 0.975))],
                            "ci_date": [float(np.quantile(rd_, 0.025)), float(np.quantile(rd_, 0.975))]}
                bucket_lifts = {
                    "joint_hit_lift": blift(bcidx["lift_y"], bcidx["lift_p"]),
                    "lower_tail_miss_lift": blift(bcidx["mlift_y"], bcidx["mlift_p"]),
                }
                # B4 subcategory metrics
                bucket_sub = {}
                for sv, sname in [(0, "same_sport"), (1, "cross_sport")]:
                    sm = sub == sv
                    if sm.sum() >= 10:
                        bucket_sub[sname] = {
                            "n": int(sm.sum()),
                            "emp_joint_hit_rate": float(yjoint[sm].mean()),
                            "mean_marginal_product": float(pprod[sm].mean()),
                            "emp_all_miss_rate": float(ymiss[sm].mean()),
                            "mean_marginal_miss_product": float(pmiss[sm].mean()),
                            "joint_brier": {m: float(briers[m][sm].mean()) for m in MODELS},
                            "joint_logloss": {m: float(lls[m][sm].mean()) for m in MODELS},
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
                    rec = {
                        "leg_size": leg_size, "bucket": bucket, "model": ng,
                        "fold": fold_name, "n_test": int(len(gid)),
                        "n_games": int(np.unique(gid).size),
                        "n_dates": int(np.unique(date).size),
                        "components": comps,
                        "p_composite": float(p_comp),
                        "beats_all_ci": bool(beats_all),
                        "loss_means": {
                            m: {"joint_brier": float(briers[m].mean()),
                                "joint_logloss": float(lls[m].mean())} for m in MODELS},
                        "bucket_lifts": bucket_lifts,
                        "bucket_lifts_ci": {
                            "joint_hit_lift": bucket_lifts["joint_hit_lift"],
                            "lower_tail_miss_lift": bucket_lifts["lower_tail_miss_lift"],
                        },
                        "B4_subcategories": bucket_sub if bucket == "B4" else None,
                    }
                    loss_hypotheses.append(rec)
                log(f"  bucket gate L{leg_size}|{bucket}|{fold_name} n={len(gid)} done")
    return loss_hypotheses, direction_results, roi_records_all, skipped, overlap_checks


# --------------------------------------------------------- zero-refit F3
def run_f3(pair_store, h_table):
    audit = {}
    f = pd.read_parquet(FORWARD_PATH)
    audit["raw_rows"] = int(len(f))
    f["date"] = f["date"].astype(str)
    f["sport"] = f["sport"].astype(str)
    f = f[~md_bad(f["date"].to_numpy())].copy()
    f = f[f["date"] >= "2026-12-01"].copy()
    audit["dec2026_rows"] = int(len(f))
    f = f[f["alt_dist"].fillna(0) == 0].copy()
    audit["alt_dist_0_rows"] = int(len(f))
    for c in ["ask", "fair", "hit", "f_p_model", "line"]:
        if c in f.columns:
            f[c] = pd.to_numeric(f[c], errors="coerce")
    if "price_source" in f.columns:
        f = f[f["price_source"].astype(str) == "kalshi_ask"].copy()
    audit["kalshi_ask_rows"] = int(len(f))
    ok = (f["sport"].isin(["NBA", "NHL"])
          & np.isfinite(f["ask"]) & np.isfinite(f["fair"])
          & (f["ask"] > 0) & (f["ask"] < 1)
          & (f["fair"] > 0) & (f["fair"] < 1)
          & f["hit"].isin([0, 1])
          & f["side"].astype(str).str.upper().isin(["YES", "NO"])
          & np.isfinite(f["f_p_model"]))
    f = f[ok].copy()
    audit["valid_price_hit_fpmodel_rows"] = int(len(f))
    # spread <= 0.05 proxy: no bid/ask spread column in forward file; use |ask - f_p_model|
    f = f[(f["ask"] - f["f_p_model"]).abs() <= 0.05].copy()
    audit["spread_le_0p05_proxy_rows"] = int(len(f))
    market_map = {
        "NBA": {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"},
        "NHL": {"points": "player_points"},
    }
    f = f[f.apply(lambda r: str(r.get("market", "")) in market_map.get(r["sport"], {}), axis=1)].copy()
    f["market_canon"] = [market_map[r["sport"]][str(r.get("market", ""))] for _, r in f.iterrows()]
    audit["supported_player_markets_rows"] = int(len(f))
    audit["n_gids"] = int(f["gid"].astype(str).nunique()) if len(f) else 0
    audit["n_dates"] = int(f["date"].nunique()) if len(f) else 0
    audit["date_min"] = str(f["date"].min()) if len(f) else None
    audit["date_max"] = str(f["date"].max()) if len(f) else None
    if len(f) == 0:
        return {"audit": audit, "cells": {}, "note": "no forward rows survive filters"}

    # team mapping (best effort; only for B2/B3 classification; unassigned -> no B2/B3)
    f["team"] = None
    try:
        nb = pd.read_parquet(NBA_BASE_PATH)
        pcol = "player" if "player" in nb.columns else "player_name"
        if pcol in nb.columns and "team" in nb.columns:
            nb2 = nb.copy()
            if "date_et" in nb2.columns:
                nb2["date_et"] = pd.to_datetime(nb2["date_et"], errors="coerce")
                nb2 = nb2.sort_values("date_et")
            elif "date" in nb2.columns:
                nb2["date"] = pd.to_datetime(nb2["date"], errors="coerce")
                nb2 = nb2.sort_values("date")
            elif "season" in nb2.columns:
                nb2 = nb2.sort_values("season")
            latest_map = nb2.drop_duplicates(pcol, keep="last").set_index(pcol)["team"].to_dict()
            lower_map = {str(k).lower(): str(v) for k, v in latest_map.items() if pd.notna(v)}
            name_to_code = dict(KALSHI_BASE_TO_CODE)
            name_to_code.update({
                "UTAH": "UTA", "NEW YORK": "NYK", "BROOKLYN": "BKN", "GOLDEN STATE": "GSW",
                "NEW ORLEANS": "NOP", "SAN ANTONIO": "SAS", "WASHINGTON": "WAS",
                "PHOENIX": "PHX", "LOS ANGELES LAKERS": "LAL", "LA CLIPPERS": "LAC",
                "LOS ANGELES CLIPPERS": "LAC", "BOSTON": "BOS", "MIAMI": "MIA",
                "MILWAUKEE": "MIL", "MINNESOTA": "MIN", "OKLAHOMA CITY": "OKC",
                "ORLANDO": "ORL", "PHILADELPHIA": "PHI", "PORTLAND": "POR",
                "SACRAMENTO": "SAC", "TORONTO": "TOR", "DALLAS": "DAL", "DENVER": "DEN",
                "DETROIT": "DET", "HOUSTON": "HOU", "INDIANA": "IND", "MEMPHIS": "MEM",
                "ATLANTA": "ATL", "CHARLOTTE": "CHA", "CHICAGO": "CHI", "CLEVELAND": "CLE",
            })
            for idx, row in f[f["sport"] == "NBA"].iterrows():
                pk = str(row.get("player_key", "")).lower()
                base_team = lower_map.get(pk)
                if base_team:
                    kc = name_to_code.get(base_team.upper(), KALSHI_BASE_TO_CODE.get(base_team.upper(), base_team.upper()))
                    rest = str(row["gid"])[6:]
                    if kc in rest:
                        f.at[idx, "team"] = kc
    except Exception as e:
        audit["nba_forward_team_map_error"] = repr(e)
    try:
        for idx, row in f[f["sport"] == "NHL"].iterrows():
            ent = str(row.get("entity", "")).upper()
            pref = ent[:3]
            rest = str(row["gid"])[6:]
            if len(pref) == 3 and pref in rest:
                f.at[idx, "team"] = pref
    except Exception as e:
        audit["nhl_forward_team_map_error"] = repr(e)
    audit["team_nonnnull_rows"] = int(f["team"].notna().sum())
    audit["team_nonnnull_by_sport"] = f.assign(has=f["team"].notna()).groupby("sport")["has"].sum().to_dict()

    # build forward pair arrays (2-leg only for zero-refit F3)
    f = f.reset_index(drop=True)
    gid_c, _gidn = pd.factorize(np.asarray(f["gid"].astype(str).tolist(), dtype=object), sort=False)
    date_c, _dtn = pd.factorize(np.asarray(f["date"].astype(str).tolist(), dtype=object), sort=False)
    mkt_c, _mkn = pd.factorize(np.asarray(f["market_canon"].astype(str).tolist(), dtype=object), sort=False)
    pl_c, _pln = pd.factorize(np.asarray(f["player_key"].astype(str).str.lower().tolist(), dtype=object), sort=False)
    team_c = pd.factorize(f["team"].fillna("__NA__"), sort=False)[0]
    team_c = np.asarray(team_c).copy()
    team_c[f["team"].isna().to_numpy()] = -1
    Af = {
        "n": len(f), "gid": gid_c.astype(np.int32), "date": date_c.astype(np.int32),
        "side": (f["side"].astype(str).str.upper() == "YES").to_numpy(),
        "market": mkt_c.astype(np.int32), "player": pl_c.astype(np.int32),
        "team": team_c.astype(np.int32),
        "ask": f["ask"].to_numpy(float), "fair": f["fair"].to_numpy(float),
        "hit": f["hit"].to_numpy(float),
    }
    # build capped pairs (same bucket rules as historical)
    fstore = ChunkStore()
    gid, date, side, market = Af["gid"], Af["date"], Af["side"], Af["market"]
    player, team = Af["player"], Af["team"]
    n = Af["n"]
    # B1 same player cross market
    g1 = pd.DataFrame({"gid": gid, "player": player, "pos": np.arange(n)})
    for _k, gg in g1.groupby(["gid", "player"], sort=False):
        pos = gg["pos"].to_numpy()
        if len(pos) < 2:
            continue
        ii, jj = np.triu_indices(len(pos), 1)
        keep = market[pos][ii] != market[pos][jj]
        if keep.any():
            _add_forward_pairs(fstore, pos[ii[keep]], pos[jj[keep]], "B1", Af)
    # B2/B3
    maskp = team >= 0
    g2 = pd.DataFrame({"gid": gid[maskp], "team": team[maskp], "pos": np.where(maskp)[0]})
    for (gidv, teamv), gg in g2.groupby(["gid", "team"], sort=False):
        pos = gg["pos"].to_numpy()
        if len(pos) < 2:
            continue
        ii, jj = np.triu_indices(len(pos), 1)
        keep = player[pos][ii] != player[pos][jj]
        ii, jj = ii[keep], jj[keep]
        if len(ii):
            if len(ii) > PAIR_B2_CAP:
                rng = np.random.default_rng(seed_from("F3", "B2", int(gidv), int(teamv)))
                sel = rng.choice(len(ii), PAIR_B2_CAP, replace=False)
                ii, jj = ii[sel], jj[sel]
            _add_forward_pairs(fstore, pos[ii], pos[jj], "B2", Af)
    for gidv, gg in g2.groupby("gid", sort=False):
        pos = gg["pos"].to_numpy()
        if len(pos) < 2:
            continue
        ii, jj = np.triu_indices(len(pos), 1)
        keep = (team[pos][ii] != team[pos][jj]) & (side[pos][ii] == side[pos][jj])
        ii, jj = pos[ii[keep]], pos[jj[keep]]
        if len(ii):
            if len(ii) > PAIR_B3_CAP:
                rng = np.random.default_rng(seed_from("F3", "B3", int(gidv)))
                sel = rng.choice(len(ii), PAIR_B3_CAP, replace=False)
                ii, jj = ii[sel], jj[sel]
            _add_forward_pairs(fstore, ii, jj, "B3", Af)
    # B4 per date all pairs if manageable
    g4 = pd.DataFrame({"date": date, "pos": np.arange(n)})
    for datev, gg in g4.groupby("date", sort=False):
        pos = gg["pos"].to_numpy()
        if len(pos) < 2:
            continue
        rng = np.random.default_rng(seed_from("F3", "B4", int(datev)))
        # same-sport and cross-sport samples
        same_keys, cross_keys = [], []
        for sp in np.unique(Af.get("sport_c", np.zeros(n, dtype=np.uint8))[pos]) if "sport_c" in Af else []:
            pass
        # forward sports not stored separately; derive from sport field mapping via row index
        sport_arr = f["sport"].map(SPORT_CODE).fillna(255).to_numpy(dtype=np.uint8)
        for sp in np.unique(sport_arr[pos]):
            arr = pos[sport_arr[pos] == sp]
            if len(arr) < 2 or len(np.unique(gid[arr])) < 2:
                continue
            m = max(PAIR_B4_SAME_CAP * 6, 300)
            a = arr[rng.integers(0, len(arr), size=m)]
            b = arr[rng.integers(0, len(arr), size=m)]
            keep = (a != b) & (gid[a] != gid[b])
            if keep.any():
                aa, bb = a[keep], b[keep]
                same_keys.append(np.minimum(aa, bb).astype(np.int64) * n + np.maximum(aa, bb))
        if same_keys:
            keys = _sample_keys(np.concatenate(same_keys), PAIR_B4_SAME_CAP, rng)
            _add_forward_pairs(fstore, (keys // n).astype(np.int64), (keys % n).astype(np.int64),
                               "B4", Af, sub=np.zeros(len(keys), dtype=np.uint8))
        by_sp = {sp: pos[sport_arr[pos] == sp] for sp in np.unique(sport_arr[pos])}
        sps = list(by_sp.keys())
        for ia in range(len(sps)):
            for ib in range(ia + 1, len(sps)):
                a_arr, b_arr = by_sp[sps[ia]], by_sp[sps[ib]]
                m = max(PAIR_B4_CROSS_CAP * 4, 200)
                a = a_arr[rng.integers(0, len(a_arr), size=m)]
                b = b_arr[rng.integers(0, len(b_arr), size=m)]
                cross_keys.append(np.minimum(a, b).astype(np.int64) * n + np.maximum(a, b))
        if cross_keys:
            keys = _sample_keys(np.concatenate(cross_keys), PAIR_B4_CROSS_CAP, rng)
            _add_forward_pairs(fstore, (keys // n).astype(np.int64), (keys % n).astype(np.int64),
                               "B4", Af, sub=np.ones(len(keys), dtype=np.uint8))
    audit["pair_counts"] = {f"{k[0]}|{k[1]}": fstore.count(k) for k in sorted(fstore.keys())}

    cells = {}
    for bucket in ["B1", "B2", "B3", "B4"]:
        for direction in PAIR_DIRS[bucket]:
            fa = fstore.get((bucket, direction))
            ha = pair_store.get((bucket, direction))
            cid = f"F3|{bucket}|{direction}"
            if fa is None or len(fa["gid"]) < 1:
                cells[cid] = {"status": "no_forward_pairs", "n": 0 if fa is None else int(len(fa["gid"]))}
                continue
            if ha is None or len(ha["gid"]) < MIN_TRAIN_CELL:
                cells[cid] = {"status": "no_historical_train", "n": int(len(fa["gid"]))}
                continue
            fit = fit_bivariate(ha["p1"], ha["p2"], ha["y1"], ha["y2"],
                                seed_from("FBQ390", "F3fit", bucket, direction),
                                cap=FIT_CAP_PAIR)
            p1, p2 = fa["p1"], fa["p2"]
            y1, y2 = fa["y1"], fa["y2"]
            preds = {m: pair_predict(p1, p2, m, fit["fits"][m]["param"]) for m in MODELS}
            yjoint = y1 * y2
            ymiss = (1 - y1) * (1 - y2)
            pprod = p1 * p2
            pmiss = (1 - p1) * (1 - p2)
            briers = {m: _loss_arrays(yjoint, preds[m])[0] for m in MODELS}
            lls = {m: _loss_arrays(yjoint, preds[m])[1] for m in MODELS}
            hrow = h_table[(bucket, DIR_TO_HKEY[direction])]
            Hmed = float(hrow["median"])
            prod_ask = fa["ask1"] * fa["ask2"]
            q_rfq = np.clip(prod_ask / max(Hmed, 1e-6), 1e-6, 1.0)
            cost_taker = q_rfq + kalshi_fee(q_rfq, 0.07)
            cost_maker = q_rfq + kalshi_fee(q_rfq, 0.0175)
            roi = {}
            for m in MODELS:
                sel = preds[m] > cost_maker
                # report both taker and maker on selection vs taker/maker rule; use maker
                # tolerance selection for maker fee sensitivity; taker rule primary
                sel_t = preds[m] > cost_taker
                nt = int(sel_t.sum())
                if nt >= 20:
                    net = (yjoint[sel_t] - cost_taker[sel_t])
                    roi[m] = {"taker_rule_n": nt,
                              "taker_rule_roi": float(net.sum() / max(cost_taker[sel_t].sum(), 1e-12)),
                              "maker_fee_same_rule_roi": float((yjoint[sel_t] - cost_maker[sel_t]).sum() / max(cost_maker[sel_t].sum(), 1e-12))}
                else:
                    roi[m] = {"taker_rule_n": nt, "taker_rule_roi": None,
                              "maker_fee_same_rule_roi": None}
            cells[cid] = {
                "status": "ok", "n": int(len(fa["gid"])),
                "n_games": int(np.unique(fa["gid"]).size),
                "n_dates": int(np.unique(fa["date"]).size),
                "H_median": Hmed,
                "fit_params": {m: fit["fits"][m]["param"] for m in MODELS},
                "loss_means": {m: {"joint_brier": float(briers[m].mean()),
                                    "joint_logloss": float(lls[m].mean())} for m in MODELS},
                "emp_joint_hit_rate": float(yjoint.mean()),
                "mean_marginal_product": float(pprod.mean()),
                "emp_all_miss_rate": float(ymiss.mean()),
                "mean_marginal_miss_product": float(pmiss.mean()),
                "joint_hit_lift": float(yjoint.sum() / max(pprod.sum(), 1e-12)),
                "lower_tail_miss_lift": float(ymiss.sum() / max(pmiss.sum(), 1e-12)),
                "roi": roi,
                "zero_refit": True,
            }
    audit["forward_notes"] = [
        "Forward file has no bid/spread, live, or DNP flags; used |ask-f_p_model|<=0.05 as spread proxy, kalshi_ask rows, valid hit and prices.",
        "Forward F3 evaluated only on NBA/NHL supported player markets with alt_dist==0; pairs only due to sparse support.",
    ]
    return {"audit": audit, "cells": cells}


def _add_forward_pairs(store, i, j, bucket, A, sub=None):
    if len(i) == 0:
        return 0
    i = np.asarray(i, dtype=np.int64)
    j = np.asarray(j, dtype=np.int64)
    si, sj = A["side"][i], A["side"][j]
    dirs = np.where(si & sj, "YES/YES", np.where((~si) & (~sj), "NO/NO", "YES/NO"))
    total = 0
    for d in np.unique(dirs):
        m = dirs == d
        ii, jj = i[m], j[m]
        subv = np.full(len(ii), 255, dtype=np.uint8)
        if sub is not None:
            subv = np.asarray(sub, dtype=np.uint8)[m]
        chunk = {
            "gid": A["gid"][ii].astype(np.int32),
            "date": A["date"][ii].astype(np.int32),
            "sub": subv,
            "m1": A["market"][ii].astype(np.int32),
            "m2": A["market"][jj].astype(np.int32),
            "ask1": A["ask"][ii], "ask2": A["ask"][jj],
            "p1": A["fair"][ii], "p2": A["fair"][jj],
            "y1": A["hit"][ii], "y2": A["hit"][jj],
        }
        store.add((bucket, str(d)), chunk)
        total += len(ii)
    return total


# ------------------------------------------------------------ gates + output
def apply_gates(loss_hypotheses, roi_records_all):
    ps = np.array([r["p_composite"] for r in loss_hypotheses], dtype=float)
    qbh = bh_adjust(ps)
    qh = holm_adjust(ps)
    for r, qb, qo in zip(loss_hypotheses, qbh, qh):
        r["bh_q"] = float(qb)
        r["holm_q"] = float(qo)
    deployable = []
    for legs in [2, 3]:
        for bucket in ["B1", "B2", "B3", "B4"]:
            for model in NON_GAUSS:
                recs = [r for r in loss_hypotheses if r["leg_size"] == legs
                        and r["bucket"] == bucket and r["model"] == model]
                if len(recs) == 2 and all(r["beats_all_ci"] and r["bh_q"] <= 0.05 for r in recs):
                    deployable.append({
                        "leg_size": legs, "bucket": bucket, "model": model,
                        "F1_p_composite": next(r["p_composite"] for r in recs if r["fold"] == "F1"),
                        "F2_p_composite": next(r["p_composite"] for r in recs if r["fold"] == "F2"),
                        "F1_bh_q": next(r["bh_q"] for r in recs if r["fold"] == "F1"),
                        "F2_bh_q": next(r["bh_q"] for r in recs if r["fold"] == "F2"),
                        "F1_holm_q": next(r["holm_q"] for r in recs if r["fold"] == "F1"),
                        "F2_holm_q": next(r["holm_q"] for r in recs if r["fold"] == "F2"),
                    })
    deployable_flag = len(deployable) > 0
    # choose pre-registered highest-priority deployable model per bucket for EDGE
    selected = []
    seen = set()
    for item in sorted(deployable, key=lambda x: (DEPLOY_PRIORITY.index((x["leg_size"], x["model"])), x["bucket"])):
        if item["bucket"] in seen:
            continue
        seen.add(item["bucket"])
        selected.append(item)
    edge_records = []
    edge_wins = []
    if deployable_flag:
        for x in selected:
            dirs = PAIR_DIRS[x["bucket"]] if x["leg_size"] == 2 else TRIPLE_DIRS[x["bucket"]]
            for direction in dirs:
                for fold_name in ["F1", "F2"]:
                    cand = [r for r in roi_records_all
                            if r["leg_size"] == x["leg_size"] and r["bucket"] == x["bucket"]
                            and r["direction"] == direction and r["fold"] == fold_name
                            and r["model"] == x["model"] and r["fee_mode"] == "taker"]
                    if cand:
                        rec = dict(cand[0])
                    else:
                        rec = {
                            "leg_size": x["leg_size"], "bucket": x["bucket"],
                            "direction": direction, "fold": fold_name, "model": x["model"],
                            "fee_mode": "taker", "n_test": 0, "n_trades": 0,
                            "roi": None, "ci_gid": None, "ci_date": None,
                            "p_gid": 1.0, "p_date": 1.0, "p_roi": 1.0,
                            "pass_ci_both": False, "insufficient": True,
                        }
                    rec["deployable_selected"] = True
                    edge_records.append(rec)
        ep = np.array([r["p_roi"] for r in edge_records], dtype=float)
        eq = bh_adjust(ep)
        eo = holm_adjust(ep)
        for r, qb, qo in zip(edge_records, eq, eo):
            r["bh_q"] = float(qb)
            r["holm_q"] = float(qo)
        keys = sorted(set((r["leg_size"], r["bucket"], r["direction"], r["model"])
                          for r in edge_records))
        for k in keys:
            rr = [r for r in edge_records if (r["leg_size"], r["bucket"], r["direction"], r["model"]) == k]
            if len(rr) == 2 and all((not r.get("insufficient", False)) and r.get("pass_ci_both", False)
                                    and r.get("bh_q", 1.0) <= 0.05 for r in rr):
                edge_wins.append({"leg_size": k[0], "bucket": k[1], "direction": k[2],
                                  "model": k[3],
                                  "F1_roi": next(r["roi"] for r in rr if r["fold"] == "F1"),
                                  "F2_roi": next(r["roi"] for r in rr if r["fold"] == "F2"),
                                  "F1_n_trades": next(r["n_trades"] for r in rr if r["fold"] == "F1"),
                                  "F2_n_trades": next(r["n_trades"] for r in rr if r["fold"] == "F2"),
                                  "F1_bh_q": next(r["bh_q"] for r in rr if r["fold"] == "F1"),
                                  "F2_bh_q": next(r["bh_q"] for r in rr if r["fold"] == "F2"),
                                  "F1_holm_q": next(r["holm_q"] for r in rr if r["fold"] == "F1"),
                                  "F2_holm_q": next(r["holm_q"] for r in rr if r["fold"] == "F2"),
                                  "F1_ci_gid": next(r["ci_gid"] for r in rr if r["fold"] == "F1"),
                                  "F2_ci_gid": next(r["ci_gid"] for r in rr if r["fold"] == "F2"),
                                  "F1_ci_date": next(r["ci_date"] for r in rr if r["fold"] == "F1"),
                                  "F2_ci_date": next(r["ci_date"] for r in rr if r["fold"] == "F2")})
    else:
        edge_records = []
    edge_flag = len(edge_wins) > 0
    # descriptive multiplicity for all taker ROI records
    idx_t = [i for i, r in enumerate(roi_records_all) if r["fee_mode"] == "taker"]
    if idx_t:
        pts = np.array([roi_records_all[i]["p_roi"] for i in idx_t], dtype=float)
        qbt = bh_adjust(pts)
        qot = holm_adjust(pts)
        for i, qb, qo in zip(idx_t, qbt, qot):
            roi_records_all[i]["bh_q_descriptive"] = float(qb)
            roi_records_all[i]["holm_q_descriptive"] = float(qo)
    idx_m = [i for i, r in enumerate(roi_records_all) if r["fee_mode"] == "maker"]
    if idx_m:
        pts = np.array([roi_records_all[i]["p_roi"] for i in idx_m], dtype=float)
        qbm = bh_adjust(pts)
        qom = holm_adjust(pts)
        for i, qb, qo in zip(idx_m, qbm, qom):
            roi_records_all[i]["bh_q_descriptive"] = float(qb)
            roi_records_all[i]["holm_q_descriptive"] = float(qo)
    verdict = "EDGE" if edge_flag else ("DEPLOYABLE FIX" if deployable_flag else "NO EDGE")
    return {
        "verdict": verdict,
        "deployable_fix": bool(deployable_flag),
        "edge": bool(edge_flag),
        "deployable_hypotheses": deployable,
        "deployable_selected_for_edge": selected,
        "edge_family_size": int(len(edge_records)),
        "edge_records": edge_records,
        "edge_wins": edge_wins,
        "loss_family_size": int(len(loss_hypotheses)),
        "bh_method": "Benjamini-Hochberg over pre-registered family",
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
    legs_a = results["data_audit"]["legs"]
    comb_a = results["data_audit"]["combos"]
    b_a = results["data_audit"]["buckets"]
    L = []
    L.append("# FBQ-390 — Copula Tail-Dependence Audit Across 4 Correlation Buckets vs Empirical Kalshi RFQ Pricing")
    L.append("")
    L.append(f"**Verdict: {g['verdict']}**  (DEPLOYABLE FIX={g['deployable_fix']}, EDGE={g['edge']})")
    L.append(f"Generated {results['generated_utc']}. Research only; no DB opened, no live daemons, no bets, no push.")
    L.append("")
    L.append("## 1. Pre-registered design and gates")
    L.append("- F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; strict zero gid/date overlap asserted; Nov 28-29 excluded globally.")
    L.append("- Buckets: B1 same-player cross-stat (YES/YES, NO/NO, YES/NO); B2 same-team teammates (YES/YES, NO/NO, YES/NO); B3 opponent/same-game pace (YES/YES, NO/NO; NCAAB game-level cross-market same side); B4 cross-game same-date (YES/YES, NO/NO, YES/NO; subcategory same-sport vs cross-sport).")
    L.append("- Models anchored to closing market marginals: Independence, Gaussian, Student-t (df in {3,5,10}, chosen on train LL), Clayton, Gumbel. Triple models use composite pairwise likelihood + trivariate CDF.")
    L.append(f"- Loss-gate family: 4 buckets x 3 non-Gaussian models x 2 folds x 2 leg sizes = {g['loss_family_size']} hypotheses; composite p = max over 8 components (2 metrics x 2 baselines x 2 cluster types); B={B_BOOT}; BH and Holm over this family.")
    L.append("- DEPLOYABLE FIX requires non-Gaussian copula strictly beating BOTH Independence and Gaussian on OOS joint log-loss AND joint Brier in >=1 bucket across BOTH F1 and F2 (game- and date-clustered 95% CI < 0, BH q <= 0.05).")
    L.append("- EDGE requires DEPLOYABLE FIX plus >=1 (bucket x direction) strictly positive post-fee, post-empirical-RFQ-haircut ROI in BOTH F1 and F2 (clustered 95% CI > 0, BH q <= 0.05). Trade rule: buy combo when model p_joint > RFQ price q + exact taker ceil fee, min 30 trades per fold; maker fee reported as sensitivity.")
    L.append("")
    L.append("## 2. Data and RFQ haircut audit")
    L.append(f"- Historical legs raw={legs_a['raw_rows']}; main-line alt_dist=0 rows={legs_a['main_line_alt_dist_0_rows']}; valid after price/hit/date filters={legs_a['valid_main_line_legs']}; excluded Nov28-29 rows={legs_a['excluded_nov28_29_rows']}; unique gids={legs_a['n_unique_gids']}, dates={legs_a['n_unique_dates']} ({legs_a['date_min']}..{legs_a['date_max']}).")
    L.append(f"- By sport: {legs_a['by_sport']}; team missing: NBA={legs_a.get('team_missing_NBA')}, NFL={legs_a.get('team_missing_NFL')}, NHL={legs_a.get('team_missing_NHL')}, NCAAB={legs_a.get('team_missing_NCAAB')}.")
    L.append(f"- Pair bucket counts: {b_a['pairs']['pair_cell_counts']}; triple bucket counts: {b_a['triples']['triple_cell_counts']}.")
    L.append(f"- Overlap checks: {results['overlap_checks']}.")
    L.append(f"- RFQ combos JSONL lines={comb_a['total_jsonl_lines']}; priced fills with >=2 legs and finite H={comb_a['fills_with_legs_and_H']}; overall H median={comb_a['H_overall_median']}. H = prod(leg side ask)/combo fill price; combo-level unique observation per bucket x direction (primary), q25 stress, pair-weighted count reported.")
    L.append("")
    L.append("| Bucket | Direction | n unique combos | n pair-weighted | H median | H q25 | H q75 | pair-weighted median |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for k, v in results["rfq_haircut_table"].items():
        L.append(f"| {k.split('|')[0]} | {k.split('|')[1]} | {v['n_unique_combos']} | {v['n_pair_weighted']} | {v['median']:.4f} | {v['q25']:.4f} | {v['q75']:.4f} | {v.get('pair_weighted_median') if v.get('pair_weighted_median') is None else round(v['pair_weighted_median'],4)} |")
    L.append("")
    L.append("## 3. OOS bucket-level loss gate results")
    if g["deployable_hypotheses"]:
        L.append("Deployable hypotheses (both folds pass CIs and BH q<=0.05):")
        for d in g["deployable_hypotheses"]:
            L.append(f"- L{d['leg_size']}|{d['bucket']}|{d['model']}: F1 p_comp={d['F1_p_composite']:.5f}, BH q={d['F1_bh_q']:.5f}, Holm q={d['F1_holm_q']:.5f}; F2 p_comp={d['F2_p_composite']:.5f}, BH q={d['F2_bh_q']:.5f}, Holm q={d['F2_holm_q']:.5f}")
    else:
        L.append("No non-Gaussian copula passes the DEPLOYABLE FIX gate in both folds.")
    L.append("")
    L.append("| Legs | Bucket | Fold | Model | n_test | ΔBrier vs Gauss | ΔLL vs Gauss | ΔBrier vs Indep | ΔLL vs Indep | beats_all_CI | p_comp | BH q | Holm q |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    for r in sorted(results["loss_hypotheses"], key=lambda x: (x["leg_size"], x["bucket"], x["fold"], x["model"])):
        cbg = _comp(r, "gaussian", "brier")
        clg = _comp(r, "gaussian", "logloss")
        cbi = _comp(r, "independence", "brier")
        cli = _comp(r, "independence", "logloss")
        L.append(f"| {r['leg_size']} | {r['bucket']} | {r['fold']} | {r['model']} | {r['n_test']} | {cbg['point_diff']:.6f} | {clg['point_diff']:.6f} | {cbi['point_diff']:.6f} | {cli['point_diff']:.6f} | {r['beats_all_ci']} | {r['p_composite']:.5f} | {r['bh_q']:.5f} | {r['holm_q']:.5f} |")
    L.append("")
    L.append("Best hypothesis by p_composite (with clustered CIs):")
    best = min(results["loss_hypotheses"], key=lambda x: x["p_composite"])
    for base in ["independence", "gaussian"]:
        for met in ["brier", "logloss"]:
            c = _comp(best, base, met)
            L.append(f"- L{best['leg_size']}|{best['bucket']}|{best['model']}|{best['fold']} {met} vs {base}: Δ={c['point_diff']:.6f}, CI_gid={_ci(c['ci_gid'])}, CI_date={_ci(c['ci_date'])}, p_gid={c['p_gid']:.5f}, p_date={c['p_date']:.5f}, pass={c['pass_ci_both']}")
    L.append("")
    L.append("### Direction-level OOS empirical lifts and model loss summary")
    L.append("| Legs | Bucket | Direction | Fold | n | n_games | n_dates | Joint hit lift (gid CI, date CI) | Lower-tail miss lift (gid CI, date CI) | Best model | Brier | LL |")
    L.append("|---|---|---|---|---:|---:|---:|---|---|---|---:|---:|")
    for cid, r in sorted(results["direction_metrics"].items(), key=lambda kv: kv[0]):
        if r.get("status") != "ok":
            continue
        lh = r["lifts"]["joint_hit_lift"]
        lm = r["lifts"]["lower_tail_miss_lift"]
        bestm = min(MODELS, key=lambda m: r["loss_means"][m]["joint_logloss"])
        L.append(f"| {r['leg_size']} | {r['bucket']} | {r['direction']} | {r['fold']} | {r['n_test']} | {r['n_games_test']} | {r['n_dates_test']} | {lh['point']:.4f} ({_ci(lh['ci_gid'])}, {_ci(lh['ci_date'])}) | {lm['point']:.4f} ({_ci(lm['ci_gid'])}, {_ci(lm['ci_date'])}) | {bestm} | {r['loss_means'][bestm]['joint_brier']:.5f} | {r['loss_means'][bestm]['joint_logloss']:.5f} |")
    L.append("")
    L.append("### Direction-level non-Gaussian loss wins (both metrics & both baselines & both clusters)")
    any_dir_win = False
    for cid, r in sorted(results["direction_metrics"].items(), key=lambda kv: kv[0]):
        if r.get("status") != "ok":
            continue
        for ng in NON_GAUSS:
            keys = [f"{ng}|{b}|{m}" for b in ["independence", "gaussian"] for m in ["brier", "logloss"]]
            if all(r["loss_diffs"].get(kk, {}).get("pass_ci_both", False) for kk in keys):
                any_dir_win = True
                kk0 = keys[0]
                L.append(f"- {cid} {ng}: passes all 8 clustered CIs; example ΔBrier vs independence={r['loss_diffs'][kk0]['point']:.6f} CI_gid={_ci(r['loss_diffs'][kk0]['ci_gid'])} CI_date={_ci(r['loss_diffs'][kk0]['ci_date'])} p_max={r['loss_diffs'][kk0]['p_max']:.5f}")
    if not any_dir_win:
        L.append("No direction x leg-size cell has a non-Gaussian model that passes all 8 clustered loss-difference CIs in either fold.")
    L.append("")
    L.append("## 4. ROI vs empirical RFQ haircut")
    if g["edge"]:
        for w in g["edge_wins"]:
            L.append(f"EDGE FOUND: L{w['leg_size']}|{w['bucket']}|{w['direction']}|{w['model']}: F1 ROI={w['F1_roi']:.4f} n={w['F1_n_trades']} CI_gid={_ci(w['F1_ci_gid'])} CI_date={_ci(w['F1_ci_date'])} BH q={w['F1_bh_q']:.5f} Holm q={w['F1_holm_q']:.5f}; F2 ROI={w['F2_roi']:.4f} n={w['F2_n_trades']} CI_gid={_ci(w['F2_ci_gid'])} CI_date={_ci(w['F2_ci_date'])} BH q={w['F2_bh_q']:.5f} Holm q={w['F2_holm_q']:.5f}")
    else:
        L.append(f"No EDGE: deployable_fix={g['deployable_fix']}; edge family size={g['edge_family_size']}; edge wins={len(g['edge_wins'])}.")
    L.append("")
    L.append("Descriptive direction x model ROI records passing both-fold clustered CI>0 (not gate unless listed above):")
    by_cell = defaultdict(dict)
    for r in results["roi_records_all"]:
        if r["fee_mode"] != "taker":
            continue
        by_cell[(r["leg_size"], r["bucket"], r["direction"], r["model"])][r["fold"]] = r
    shown = 0
    for k, v in sorted(by_cell.items(), key=lambda kv: str(kv[0])):
        if "F1" in v and "F2" in v:
            if v["F1"].get("pass_ci_both") and v["F2"].get("pass_ci_both"):
                shown += 1
                if shown <= 25:
                    L.append(f"- L{k[0]}|{k[1]}|{k[2]}|{k[3]}: F1 ROI={v['F1']['roi']:.4f} n={v['F1']['n_trades']} CI_gid={_ci(v['F1']['ci_gid'])} CI_date={_ci(v['F1']['ci_date'])} p={v['F1']['p_roi']:.5f}; F2 ROI={v['F2']['roi']:.4f} n={v['F2']['n_trades']} CI_gid={_ci(v['F2']['ci_gid'])} CI_date={_ci(v['F2']['ci_date'])} p={v['F2']['p_roi']:.5f}")
    if shown == 0:
        L.append("None.")
    L.append(f"Total direction x model pairs with both-fold CI>0: {shown}. All ROI records and descriptive BH/Holm q are in the JSON.")
    L.append("")
    L.append("## 5. Zero-refit F3 Dec-2026 real Kalshi asks")
    f3a = results["f3"]["audit"]
    L.append(f"- F3 audit: raw={f3a.get('raw_rows')}, Dec2026={f3a.get('dec2026_rows')}, alt_dist=0={f3a.get('alt_dist_0_rows')}, kalshi_ask={f3a.get('kalshi_ask_rows')}, valid price/hit/f_p_model={f3a.get('valid_price_hit_fpmodel_rows')}, spread proxy |ask-f_p_model|<=0.05={f3a.get('spread_le_0p05_proxy_rows')}, supported markets={f3a.get('supported_player_markets_rows')}, gids={f3a.get('n_gids')}, dates={f3a.get('n_dates')} ({f3a.get('date_min')}..{f3a.get('date_max')}).")
    L.append(f"- F3 pair counts: {f3a.get('pair_counts')}.")
    f3cells = results["f3"]["cells"]
    okcells = {k: v for k, v in f3cells.items() if v.get("status") == "ok"}
    if okcells:
        L.append("| Cell | n | n_games | n_dates | Joint hit lift | Lower-tail miss lift | Best model | Brier | LL | Best taker ROI (n) |")
        L.append("|---|---:|---:|---:|---:|---:|---|---:|---:|---|")
        for cid, r in sorted(okcells.items()):
            bm = min(MODELS, key=lambda m: r["loss_means"][m]["joint_logloss"])
            roi_items = [(m, v["taker_rule_roi"], v["taker_rule_n"]) for m, v in r["roi"].items() if v.get("taker_rule_roi") is not None]
            if roi_items:
                rm, rr, rn = max(roi_items, key=lambda x: x[1])
                roi_s = f"{rm}:{rr:.4f} ({rn})"
            else:
                roi_s = "insufficient"
            L.append(f"| {cid} | {r['n']} | {r['n_games']} | {r['n_dates']} | {r['joint_hit_lift']:.4f} | {r['lower_tail_miss_lift']:.4f} | {bm} | {r['loss_means'][bm]['joint_brier']:.5f} | {r['loss_means'][bm]['joint_logloss']:.5f} | {roi_s} |")
    else:
        L.append("No F3 cell had enough forward paired support.")
    L.append(f"- {f3a.get('forward_notes')}")
    L.append("")
    L.append("## 6. Multiplicity and limitations")
    L.append(f"- Loss family: 48 hypotheses, B={B_BOOT}; p floor={g['loss_p_floor']:.5f}; BH q and Holm q reported for every hypothesis. ROI EDGE family conditional on deployable model: size={g['edge_family_size']}; descriptive ROI BH/Holm saved in JSON.")
    L.append("- RFQ H is proxied from combo-level empirical fills (mostly long tickets; overall median H=0.621). Applying long-ticket median H to 2/3-leg combos is a conservative proxy relative to short tickets; per-cell q25/q75 and pair-weighted counts are in JSON.")
    L.append("- Forward F3 has no bid/spread, live, or DNP flags; used kalshi_ask rows, |ask-f_p_model|<=0.05 as spread proxy, valid price/hit, and alt_dist==0 supported NBA/NHL player markets. F3 is zero-refit and does not change the F1/F2 gate verdict.")
    L.append("- Copula trivariate CDF uses 16-pt outer Gauss-Legendre x 16-pt inner phi2 quadrature (validated max error ~8e-5 vs scipy on test points); Student-t uses 12-node chi-square midpoint mixture; bivariate phi2 max error ~4e-5. No raw prediction dumps were written.")
    L.append("")
    L.append("## Artifacts")
    L.append("- Script: `research/freebuff_runs/fbq390_copula_tail_dependence_buckets_vs_kalshi_rfq_pricing.py`")
    L.append("- JSON: `research/freebuff_runs/fbq390_copula_tail_dependence_buckets_vs_kalshi_rfq_pricing.json`")
    L.append("- Markdown: `research/freebuff_runs/fbq390_copula_tail_dependence_buckets_vs_kalshi_rfq_pricing.md`")
    return "\n".join(L) + "\n"


def _fmt_pm(v):
    return "NA" if v is None else f"{v:.6f}"


def append_master_findings(results):
    g = results["gates"]
    L = []
    L.append(f"- FBQ-390 (2026-12-23): VERDICT {g['verdict']} — Clayton/Gumbel/Student-t copula tail-dependence audit across 4 buckets (B1 same-player, B2 teammate, B3 opponent-pace, B4 cross-game same-date) vs empirical Kalshi RFQ haircuts; F1 2023-24->2024-25, F2 2023-24..24-25->2025-26, strict zero gid/date overlap, Nov 28-29 excluded, B={B_BOOT} game+date cluster bootstrap, BH+Holm over 48 pre-registered loss hypotheses (4 buckets x 3 non-Gaussian x 2 folds x 2 leg sizes).")
    best = min(results["loss_hypotheses"], key=lambda x: x["p_composite"])
    cbg = _comp(best, "gaussian", "brier")
    clg = _comp(best, "gaussian", "logloss")
    cbi = _comp(best, "independence", "brier")
    cli = _comp(best, "independence", "logloss")
    L.append(f"- Best loss hypothesis L{best['leg_size']}|{best['bucket']}|{best['model']}|{best['fold']}: ΔBrier vs Gauss={_fmt_pm(cbg['point_diff'])} CI_gid={_ci(cbg['ci_gid'])} CI_date={_ci(cbg['ci_date'])}, ΔLL vs Gauss={_fmt_pm(clg['point_diff'])} CI_gid={_ci(clg['ci_gid'])} CI_date={_ci(clg['ci_date'])}, ΔBrier vs Indep={_fmt_pm(cbi['point_diff'])} CI_gid={_ci(cbi['ci_gid'])} CI_date={_ci(cbi['ci_date'])}, ΔLL vs Indep={_fmt_pm(cli['point_diff'])} CI_gid={_ci(cli['ci_gid'])} CI_date={_ci(cli['ci_date'])}; beats_all_CI={best['beats_all_ci']}, p_comp={best['p_composite']:.5f}, BH q={best['bh_q']:.5f}, Holm q={best['holm_q']:.5f}.")
    if g["deployable_hypotheses"]:
        d = g["deployable_hypotheses"][0]
        L.append(f"- DEPLOYABLE FIX: {len(g['deployable_hypotheses'])} hypothesis(es); first L{d['leg_size']}|{d['bucket']}|{d['model']} F1 p={d['F1_p_composite']:.5f} BH q={d['F1_bh_q']:.5f} Holm q={d['F1_holm_q']:.5f}; F2 p={d['F2_p_composite']:.5f} BH q={d['F2_bh_q']:.5f} Holm q={d['F2_holm_q']:.5f}; EDGE wins={len(g['edge_wins'])}.")
    else:
        L.append(f"- DEPLOYABLE FIX false (0/48 hypotheses pass both-fold CIs + BH q<=0.05); EDGE false (edge family size={g['edge_family_size']}, no deployable model to trade); direction-level loss/directional ROI tables are in JSON/MD.")
    if g["edge_wins"]:
        w = g["edge_wins"][0]
        L.append(f"- EDGE winner L{w['leg_size']}|{w['bucket']}|{w['direction']}|{w['model']}: F1 ROI={w['F1_roi']:.4f} n={w['F1_n_trades']} CI_gid={_ci(w['F1_ci_gid'])} CI_date={_ci(w['F1_ci_date'])} p_BH q={w['F1_bh_q']:.5f}; F2 ROI={w['F2_roi']:.4f} n={w['F2_n_trades']} CI_gid={_ci(w['F2_ci_gid'])} CI_date={_ci(w['F2_ci_date'])} p_BH q={w['F2_bh_q']:.5f}.")
    else:
        f3ok = {k: v for k, v in results["f3"]["cells"].items() if v.get("status") == "ok"}
        L.append(f"- No EDGE trade cell; empirical RFQ H table has 12/12 bucket x direction cells (combo-level n>=25, medians 0.37-0.62), F3 Dec-2026 zero-refit forward audit: valid legs={results['f3']['audit'].get('supported_player_markets_rows')}, pair cells ok={len(f3ok)}/{len(results['f3']['cells'])}; all raw CIs, p-values, BH/Holm q, and ROI records are in fbq390 JSON/MD.")
    L.append("- Artifacts/hygiene: fbq390_copula_tail_dependence_buckets_vs_kalshi_rfq_pricing.py/.json/.md under research/freebuff_runs/; no SQLite opened, no bets/APIs/secrets/live processes, no raw prediction dumps written; limitations: long-ticket RFQ H proxy, forward F3 lacks spread/live/DNP flags (used |ask-f_p_model|<=0.05 proxy), capped B2-B4/triple sampling.")
    with open(MASTER_PATH, "a", encoding="utf-8") as f:
        f.write("\n" + "\n".join(L) + "\n")
    return L


# ------------------------------------------------------------------- main
def main():
    t0 = time.time()
    log("FBQ-390 start")
    legs, leg_audit = load_historical_legs()
    log(f"legs loaded valid={len(legs)} unique_gids={leg_audit['n_unique_gids']} dates={leg_audit['n_unique_dates']}")
    h_table, comb_audit = extract_combos_rfq_haircuts()
    log(f"combos extracted fills={comb_audit['fills_with_legs_and_H']} Hmedian={comb_audit['H_overall_median']}")
    A = make_leg_arrays(legs)
    del legs
    gc.collect()
    pair_store, pair_audit = build_pairs(A)
    loss_hyp, dir_res, roi_all, skipped, overlaps = run_walkforward(
        A, pair_store, None, h_table, leg_sizes=(2,))
    log("pair walk-forward done; running zero-refit F3")
    f3 = run_f3(pair_store, h_table)
    del pair_store
    gc.collect()
    log("building/evaluating triple buckets")
    triple_store, triple_audit = build_triples(A)
    loss3, dir_res3, roi_all3, skipped3, overlaps3 = run_walkforward(
        A, None, triple_store, h_table, leg_sizes=(3,))
    loss_hyp = loss_hyp + loss3
    dir_res.update(dir_res3)
    roi_all = roi_all + roi_all3
    skipped = skipped + skipped3
    del triple_store
    gc.collect()
    log("walk-forward done; applying gates")
    gates = apply_gates(loss_hyp, roi_all)
    log(f"gates: verdict={gates['verdict']} deployable={len(gates['deployable_hypotheses'])} edge_wins={len(gates['edge_wins'])}")
    h_serial = {f"{k[0]}|{k[1]}": v for k, v in h_table.items()}
    results = {
        "study": "FBQ-390",
        "title": "Clayton vs Gumbel vs Student-t Copula Tail-Dependence Audit Across 4 Correlation Buckets vs Empirical Kalshi RFQ Pricing",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "runtime_seconds": round(time.time() - t0, 1),
        "verdict": gates["verdict"],
        "gates": gates,
        "preregistration": {
            "folds": FOLDS,
            "bad_dates_excluded_mmdd": sorted(BAD_MMDD),
            "bootstrap_B": B_BOOT,
            "min_train_cell": MIN_TRAIN_CELL,
            "min_trades_per_fold": MIN_TRADES,
            "fit_cap_pair": FIT_CAP_PAIR,
            "fit_cap_triple": FIT_CAP_TRIPLE,
            "models": MODELS,
            "student_t_df_grid": _CHI_NU,
            "pair_caps": {"B2_per_team_game": PAIR_B2_CAP, "B3_per_gid": PAIR_B3_CAP,
                          "B4_same_per_date": PAIR_B4_SAME_CAP, "B4_cross_per_date": PAIR_B4_CROSS_CAP},
            "triple_caps": {"B1_per_player_game": TRIPLE_B1_CAP, "B2_per_team_game": TRIPLE_B2_CAP,
                            "B3_per_gid": TRIPLE_B3_CAP, "B4_same_per_date": TRIPLE_B4_SAME_CAP,
                            "B4_cross_per_date": TRIPLE_B4_CROSS_CAP},
            "loss_gate_family": "4 buckets x 3 non-Gaussian models x 2 folds x 2 leg sizes = 48",
            "loss_gate_rule": "non-Gaussian strictly beats Independence AND Gaussian on OOS joint log-loss AND joint Brier; game+date 95% CI upper<0; composite p=max over 8 components; BH q<=0.05 in BOTH folds",
            "roi_trade_rule": "combo q_rfq=prod(ask)/H_emp; exact taker fee ceil(0.07*q*(1-q)*100)/100; buy if model p_joint>q_rfq+fee; min 30 trades/fold; maker fee ceil(0.0175*q*(1-q)*100)/100 sensitivity",
            "edge_gate_family": "deployable model per bucket (priority student_t>clayton>gumbel, pair before triple) x bucket directions x 2 folds; BH q<=0.05 both folds and both-cluster CI>0",
        },
        "data_audit": {"legs": leg_audit, "combos": comb_audit,
                       "buckets": {"pairs": pair_audit, "triples": triple_audit}},
        "overlap_checks": overlaps,
        "rfq_haircut_table": h_serial,
        "rfq_haircut_read_only_note": "extracted from data/real_kalshi_combos.jsonl read-only; no file edits",
        "loss_hypotheses": loss_hyp,
        "direction_metrics": dir_res,
        "skipped_cells": skipped,
        "roi_records_all": roi_all,
        "f3": f3,
        "limitations": [
            "RFQ H empirical distributions are combo-level unique fills (mostly long tickets; overall median H=0.621); applying long-ticket median H to 2/3-leg combos is a conservative proxy relative to short tickets; per-cell q25/q75 and pair-weighted counts are in JSON.",
            "B4 cross-game same-date pairs are sampled/capped per date for tractability; B2/B3 and triples also capped per deterministic pre-registered cap; all B1 pairs kept.",
            "NCAAB has no team map and no 2023-24 season; NCAAB pairs are game-level cross-market same-side B3 (complement pairs excluded) and contribute starting 2024-25.",
            "Forward F3 file lacks bid/spread, live, and DNP flags; filters use kalshi_ask, alt_dist=0, valid price/hit/f_p_model, and |ask-f_p_model|<=0.05 as spread proxy; no forward triples evaluated due sparse support; zero-refit descriptive only.",
            "Trivariate copula CDF uses numerical quadrature (16x16 Gauss-Legendre, 12-node Student-t chi-square mixture); max error ~8e-5 vs scipy on test points; bivariate Gaussian/t CDF max error ~4e-5.",
            "ROI is computed per contract portfolio on selected model-edge trades with combos priced at empirical H_median and fair-marginal anchored copulas; no transaction slippage beyond exact Kalshi ceil fee and no capital/leg-limit constraints modeled.",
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
    # rewrite JSON with master lines included
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(safe_json(results), f, indent=1, allow_nan=False)
    log("appended MASTER_FINDINGS")
    log(f"DONE verdict={gates['verdict']} runtime={time.time()-t0:.1f}s")
    print(json.dumps({"verdict": gates["verdict"],
                      "deployable": len(gates["deployable_hypotheses"]),
                      "edge_wins": len(gates["edge_wins"]),
                      "loss_family": gates["loss_family_size"],
                      "f3_ok_cells": sum(1 for v in f3["cells"].values() if v.get("status") == "ok"),
                      "skipped": len(skipped),
                      "runtime_s": round(time.time() - t0, 1)}, indent=2))


if __name__ == "__main__":
    main()
