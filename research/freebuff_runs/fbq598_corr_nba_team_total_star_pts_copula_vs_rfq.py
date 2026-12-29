#!/usr/bin/env python3
"""FBQ-598: NBA Same-Game Correlated Script Copula vs H29 RFQ.

Research only. Zero live wiring, zero bets, zero API calls, zero credential reads,
zero SQLite writes. Writes only under research/freebuff_runs/. All databases are
read-only if opened (this script does not open any SQLite DB).

Scripts:
  S1_TT    : Team-Total Alt-OVER (favorite team, +4.5) + Primary-Scorer PTS YES
  S1_GT    : Game-Total Alt-OVER proxy (+4.0) + Primary-Scorer PTS YES
  S2_3L    : Favorite-ML + Under + Big-REB (favorite frontcourt)
  S2_ML_UND, S2_ML_REB, S2_UND_REB : 2-leg sub-cells

Folds: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26;
F3 Dec-2026 real Kalshi asks (17 ET slate dates, 109 games quoted, 104 box-matched).
Zero gid overlap; Nov 28-29 excluded; DNP excluded; real-vig consensus_main only
(translated_main_fair rows banned/audited); Kalshi spread<=0.05, exact ceil taker
fees, RFQ_CUT=1.0854 per extra leg; B=2000 gid/ET-date clustered bootstrap;
BH/Holm across all formal tests; maker_fill_simulator.py diagnostic on
fbq404_work/shadow_sim.parquet; frozen_evaluator.py + blind_recompute.py.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import resource
import subprocess
import sys
import time
import warnings
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import expit, ndtr, ndtri, stdtr
from scipy.stats import t as student_t, chi2 as chi2_dist

warnings.filterwarnings("ignore")
T0 = time.time()
STUDY = "FBQ-598"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "fbq598_corr_nba_team_total_star_pts_copula_vs_rfq"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
BASE_PATH = HERE / "fs_nba_base.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
ESPN_PATH = ROOT / "research" / "model_continuous" / "idea370_nba_spread_sigma_2026-12-17" / "data_raw" / "nba_espn_2023_2026.csv"
QUOTE_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
TMP_PREDS = HERE / "_fbq598_tmp_preds.csv"
TMP_EVAL = HERE / "_fbq598_tmp_eval.json"
TMP_CLAIM = HERE / "_fbq598_tmp_claim.json"

ET = "America/New_York"
SEED = 598001
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
RFQ_CUT = 1.0854
NOV_EXCL = {"11-28", "11-29"}
MIN_CELL_N = 20
MIN_ROI_N = 10
ALT_TEAM = 4.5
ALT_GAME = 4.0
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
    {"name": "F3", "train": ["2023-24", "2024-25", "2025-26"], "test": "2026-27"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
CELLS = ["ALL", "SHOOTOUT", "SLOW_GRIND"]
FORMAL_MODELS = ["CLA_B1", "GUM_B1", "T_B1", "RES_INDEP", "RES_T", "CRE_T"]
SCRIPTS = {
    "S1_TT": {"legs": ["team_total_alt_over", "primary_scorer_pts_yes"]},
    "S1_GT": {"legs": ["game_total_alt_over", "primary_scorer_pts_yes"]},
    "S2_3L": {"legs": ["favorite_ml", "under", "big_reb_yes"]},
    "S2_ML_UND": {"legs": ["favorite_ml", "under"]},
    "S2_ML_REB": {"legs": ["favorite_ml", "big_reb_yes"]},
    "S2_UND_REB": {"legs": ["under", "big_reb_yes"]},
}
LEG_TYPES = ["team_total_alt_over", "game_total_alt_over", "favorite_ml", "under",
             "primary_scorer_pts_yes", "big_reb_yes"]
GAME_FEATS = ["total_line", "abs_spread", "fav_implied_total", "pace_proxy", "rest_days",
              "b2b", "three_in_four", "four_in_six", "opp_rest_days", "opp_b2b", "rest_adv"]
GAME_CRE = ["pace_x_total", "shootout_x_spread", "rest_x_spread", "blowout_x_total",
            "b2b_x_total", "rest_adv_x_total"]
PLAYER_BASE = ["line", "prior_mean", "prior_min", "prior_n", "is_big", "is_guard"]
PLAYER_CRE = ["line_ratio", "prior_min_x_line"]
FEAT_BASE = {
    "team_total_alt_over": GAME_FEATS + ["alt_offset"],
    "game_total_alt_over": GAME_FEATS + ["alt_offset"],
    "favorite_ml": GAME_FEATS,
    "under": GAME_FEATS,
    "primary_scorer_pts_yes": GAME_FEATS + PLAYER_BASE,
    "big_reb_yes": GAME_FEATS + PLAYER_BASE,
}
FEAT_CRE = {
    "team_total_alt_over": FEAT_BASE["team_total_alt_over"] + GAME_CRE,
    "game_total_alt_over": FEAT_BASE["game_total_alt_over"] + GAME_CRE,
    "favorite_ml": FEAT_BASE["favorite_ml"] + GAME_CRE,
    "under": FEAT_BASE["under"] + GAME_CRE,
    "primary_scorer_pts_yes": FEAT_BASE["primary_scorer_pts_yes"] + GAME_CRE + PLAYER_CRE,
    "big_reb_yes": FEAT_BASE["big_reb_yes"] + GAME_CRE + PLAYER_CRE,
}
KALSHI_TEAM = {
    "GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH",
}


def log(msg):
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{STUDY} {time.time()-T0:7.1f}s | RSS {rss:5.1f}MB] {msg}", flush=True)


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F550 = load_mod("fbq550", F550_PATH)
log("F550 helpers imported")


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not np.isfinite(v) else v
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, Path):
        return str(o)
    return o


def fmt(x, nd=4):
    if x is None:
        return "-"
    try:
        v = float(x)
        return "-" if not math.isfinite(v) else f"{v:.{nd}f}"
    except Exception:
        return "-"


def fmt_ci(ci, nd=4):
    if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def fee_ceil(price, rate):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee(price):
    return fee_ceil(price, TAKER)


def logistic(z):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(z, float), -30.0, 30.0)))


def logit_arr(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def clip_prob(p):
    return np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)


def map_team(code):
    c = str(code or "").strip().upper()
    return KALSHI_TEAM.get(c, c)


# ---------------------------------------------------------------------------
# Copulas: Clayton / Gumbel / Student-t on lower-tail miss events
# ---------------------------------------------------------------------------
GL_X, GL_W = np.polynomial.legendre.leggauss(8)
CH_Q = (np.arange(6) + 0.5) / 6.0
T3_U_CACHE = {}
T3_GRID = [(float(r), float(nu)) for r in (0.0, 0.05, 0.10, 0.20, 0.30, 0.45)
           for nu in (3.0, 5.0, 8.0, 15.0)]
T3_D_FIT = 300
T3_D_PRED = 6000


def phi2_vec(a, b, rho):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    if abs(rho) < 1e-12:
        return ndtr(a) * ndtr(b)
    s = 0.5 * rho * (GL_X + 1.0)
    w = 0.5 * rho * GL_W
    aa = a[:, None]
    bb = b[:, None]
    dens = np.exp(-(aa * aa - 2.0 * s[None, :] * aa * bb + bb * bb) /
                  (2.0 * (1.0 - s[None, :] ** 2)))
    dens = dens / (2.0 * np.pi * np.sqrt(1.0 - s[None, :] ** 2))
    return ndtr(a) * ndtr(b) + dens @ w


def t_copula_cdf_pairs(q1, q2, rho, nu, x=None, y=None):
    q1 = np.clip(np.asarray(q1, float), 1e-7, 1 - 1e-7)
    q2 = np.clip(np.asarray(q2, float), 1e-7, 1 - 1e-7)
    if x is None:
        x = student_t.ppf(q1, nu)
    if y is None:
        y = student_t.ppf(q2, nu)
    sks = np.sqrt(chi2_dist.ppf(CH_Q, nu) / nu)
    c = np.zeros_like(x, dtype=float)
    for sk in sks:
        c += phi2_vec(x * sk, y * sk, rho)
    c = c / len(sks)
    return np.clip(c, 0.0, np.minimum(q1, q2))


def copula_u_matrix(k, family, params, D, rng):
    """Draw U from lower-tail copula on miss events; hit if U >= 1-p."""
    if family == "clayton":
        theta = max(float(params.get("theta", 1e-4)), 1e-4)
        if theta < 1e-3:
            return rng.random((D, k))
        V = rng.gamma(1.0 / theta, 1.0, size=D)
        E = rng.exponential(1.0, size=(D, k))
        return np.clip(np.power(1.0 + E / V[:, None], -1.0 / theta), 1e-9, 1 - 1e-9)
    if family == "gumbel":
        theta = max(float(params.get("theta", 1.0)), 1.0)
        if theta < 1.02:
            return rng.random((D, k))
        # Gumbel-Hougaard via Marshall-Olkin frailty (positive stable)
        alpha = 1.0 / theta
        U = np.empty((D, k), dtype=float)
        for i in range(D):
            # positive stable via Chambers-Mallows-Stuck
            t = np.pi * (rng.random() - 0.5)
            v = -np.log(rng.random()) / max(np.cos(t), 1e-12)
            S = (np.sin(alpha * (t + np.pi / 2.0)) / np.cos(t) ** (1.0 / alpha)) * v ** ((1.0 - alpha) / alpha)
            E = rng.exponential(1.0, size=k)
            U[i] = np.exp(-(E / max(S, 1e-12)) ** alpha)
        return np.clip(U, 1e-9, 1 - 1e-9)
    rho, nu = params.get("t", [0.0, 8.0])
    rho = float(np.clip(rho, -0.9, 0.9))
    nu = float(max(nu, 2.5))
    if abs(rho) < 1e-3:
        Z = rng.normal(0.0, 1.0, size=(D, k))
    else:
        Z = (np.sqrt(abs(rho)) * (1.0 if rho >= 0 else -1.0)) * rng.normal(0.0, 1.0, size=(D, 1))
        Z = Z + np.sqrt(1.0 - abs(rho)) * rng.normal(0.0, 1.0, size=(D, k))
    S = rng.chisquare(nu, size=D) / nu
    T = Z / np.sqrt(S[:, None])
    return np.clip(stdtr(nu, T), 1e-9, 1 - 1e-9)


def arch_cdf(q, theta, family):
    q = np.clip(np.asarray(q, float), 1e-7, 1 - 1e-7)
    if q.ndim == 1:
        q = q.reshape(-1, 1)
    m = q.shape[1]
    if m == 0:
        return np.ones(q.shape[0])
    if m == 1:
        return q[:, 0]
    if family == "clayton":
        theta = float(theta)
        if theta < 1e-4:
            return np.prod(q, axis=1)
        base = np.sum(np.power(q, -theta), axis=1) - (m - 1.0)
        return np.power(np.maximum(base, 1e-12), -1.0 / theta)
    theta = max(float(theta), 1.0 + 1e-6)
    if theta <= 1.0 + 1e-5:
        return np.prod(q, axis=1)
    return np.exp(-np.power(np.sum(np.power(-np.log(q), theta), axis=1), 1.0 / theta))


def arch_pattern_probs(p, theta, family):
    p = np.clip(np.asarray(p, float), 1e-7, 1 - 1e-7)
    n, k = p.shape
    q = 1.0 - p
    out = np.zeros((n, 2 ** k), dtype=float)
    for code in range(2 ** k):
        ybits = [(code >> (k - 1 - i)) & 1 for i in range(k)]
        A = [i for i in range(k) if ybits[i] == 0]
        H = [i for i in range(k) if ybits[i] == 1]
        val = np.zeros(n, dtype=float)
        for mask in range(2 ** len(H)):
            B = [H[j] for j in range(len(H)) if (mask >> j) & 1]
            S = A + B
            C = arch_cdf(q[:, S], theta, family) if len(S) > 0 else 1.0
            val += ((-1.0) ** len(B)) * C
        out[:, code] = val
    return np.clip(out, 0.0, 1.0)


def y_codes(y):
    y = np.asarray(y, float)
    if y.ndim == 1:
        y = y.reshape(-1, 1)
    k = y.shape[1]
    code = np.zeros(y.shape[0], dtype=int)
    for i in range(k):
        code = code * 2 + (y[:, i] > 0.5).astype(int)
    return code


def fit_copula_basis(p, y, family):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    y = np.asarray(y, float)
    if y.ndim == 1:
        y = y.reshape(-1, 1)
    n, k = p.shape
    if n < 30 or k < 2:
        if family == "t":
            return {"t": [0.0, 8.0]}
        if family == "gumbel":
            return {"theta": 1.0}
        return {"theta": 1e-4}
    yc = y_codes(y)
    rows = np.arange(n)
    if family in ("clayton", "gumbel"):
        lo, hi = ((1e-4, 15.0) if family == "clayton" else (1.0001, 5.0))

        def nll(theta):
            pr = arch_pattern_probs(p, float(theta), family)
            po = np.clip(pr[rows, yc], 1e-9, 1.0)
            return -float(np.sum(np.log(po)))

        try:
            r = minimize_scalar(nll, bounds=(lo, hi), method="bounded", options={"xatol": 1e-3})
            theta = float(r.x)
        except Exception:
            theta = 1e-4 if family == "clayton" else 1.0
        if family == "gumbel":
            theta = max(theta, 1.0)
        else:
            theta = max(theta, 1e-4)
        return {"theta": theta}
    # Student-t
    if k == 2:
        q0 = np.clip(1.0 - p[:, 0], 1e-6, 1 - 1e-6)
        q1 = np.clip(1.0 - p[:, 1], 1e-6, 1 - 1e-6)
        p0 = 1.0 - q0
        p1 = 1.0 - q1
        best = (0.0, 8.0)
        best_ll = -1e99
        for nu in (3.0, 5.0, 8.0, 15.0):
            x = student_t.ppf(q0, nu)
            yy = student_t.ppf(q1, nu)
            for rho in np.linspace(-0.30, 0.80, 15):
                C = t_copula_cdf_pairs(q0, q1, float(rho), nu, x=x, y=yy)
                p11 = np.clip(1.0 - q0 - q1 + C, 1e-7, 1.0)
                lo = np.maximum(p0 + p1 - 1.0, 0.0) + 1e-7
                hi = np.minimum(p0, p1) - 1e-7
                p11 = np.clip(p11, lo, np.maximum(hi, lo + 1e-7))
                p10 = np.clip(p0 - p11, 1e-7, 1.0)
                p01 = np.clip(p1 - p11, 1e-7, 1.0)
                p00 = np.clip(1.0 - p0 - p1 + p11, 1e-7, 1.0)
                y1, y2 = y[:, 0], y[:, 1]
                ll = float(np.sum(y1 * y2 * np.log(p11) + y1 * (1 - y2) * np.log(p10) +
                                  (1 - y1) * y2 * np.log(p01) + (1 - y1) * (1 - y2) * np.log(p00)))
                if ll > best_ll:
                    best_ll = ll
                    best = (float(rho), float(nu))
        return {"t": [best[0], best[1]]}
    # k == 3: Monte Carlo grid with cached U draws
    for (rho, nu) in T3_GRID:
        if (rho, nu) not in T3_U_CACHE:
            rng = np.random.default_rng(SEED + 9100 + int(round(rho * 100)) * 17 + int(nu))
            T3_U_CACHE[(rho, nu)] = copula_u_matrix(3, "t", {"t": [rho, nu]}, T3_D_FIT, rng)
    best = (0.0, 8.0)
    best_ll = -1e99
    hp = 1.0 - p
    for (rho, nu) in T3_GRID:
        U = T3_U_CACHE[(rho, nu)]
        bits = U[:, None, :] >= hp[None, :, :]
        codes = bits[:, :, 0].astype(int) * 4 + bits[:, :, 1].astype(int) * 2 + bits[:, :, 2].astype(int)
        po = np.clip(np.mean(codes == yc[None, :], axis=0), 1e-9, 1.0)
        ll = float(np.sum(np.log(po)))
        if ll > best_ll:
            best_ll = ll
            best = (float(rho), float(nu))
    return {"t": [best[0], best[1]]}


def predict_copula(p, params, family):
    """P(all legs hit) for each row of p (n,k)."""
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    if p.ndim == 1:
        p = p.reshape(-1, 1)
    n, k = p.shape
    if k == 1:
        return p[:, 0]
    if family in ("clayton", "gumbel"):
        theta = float(params.get("theta", 1e-4 if family == "clayton" else 1.0))
        if k == 2:
            q = 1.0 - p
            C2 = arch_cdf(q, theta, family)
            return clip_prob(1.0 - q[:, 0] - q[:, 1] + C2)
        probs = arch_pattern_probs(p, theta, family)
        return clip_prob(probs[:, -1])
    rho, nu = params.get("t", [0.0, 8.0])
    if k == 2:
        q0 = 1.0 - p[:, 0]
        q1 = 1.0 - p[:, 1]
        C = t_copula_cdf_pairs(q0, q1, float(rho), float(nu))
        return clip_prob(1.0 - q0 - q1 + C)
    rng = np.random.default_rng(SEED + 9500 + int(round(float(rho) * 100)) * 13 + int(nu))
    U = copula_u_matrix(3, "t", {"t": [float(rho), float(nu)]}, T3_D_PRED, rng)
    hp = 1.0 - p
    bits = U[:, None, :] >= hp[None, :, :]
    return clip_prob(np.mean(bits.all(axis=2), axis=0))


def fit_leg_models(legpan, fold, f3_legpan=None):
    legpan = legpan.copy()
    legpan["p_resbase"] = np.nan
    legpan["p_rescre"] = np.nan
    if f3_legpan is not None:
        f3_legpan = f3_legpan.copy()
        f3_legpan["p_resbase"] = np.nan
        f3_legpan["p_rescre"] = np.nan
    meta = {}
    for lt in LEG_TYPES:
        sub = legpan[legpan["leg_type"] == lt].copy()
        if len(sub) == 0:
            continue
        tr = sub[sub["season"].isin(fold["train"])].copy()
        if len(tr) < 50:
            continue
        off_tr = logit_arr(tr["p_market"].to_numpy(float))
        Xb = tr[FEAT_BASE[lt]].to_numpy(float)
        Xc = tr[FEAT_CRE[lt]].to_numpy(float)
        mb = F550.OffsetLogit(C=2.0).fit(Xb, tr["y"].to_numpy(float), off_tr)
        mc = F550.OffsetLogit(C=2.0).fit(Xc, tr["y"].to_numpy(float), off_tr)
        sub_idx = sub.index
        Xb_s = sub[FEAT_BASE[lt]].to_numpy(float)
        Xc_s = sub[FEAT_CRE[lt]].to_numpy(float)
        off_s = logit_arr(sub["p_market"].to_numpy(float))
        legpan.loc[sub_idx, "p_resbase"] = mb.predict(Xb_s, off_s)
        legpan.loc[sub_idx, "p_rescre"] = mc.predict(Xc_s, off_s)
        if f3_legpan is not None:
            fs = f3_legpan[f3_legpan["leg_type"] == lt].copy()
            if len(fs):
                for col in FEAT_CRE[lt]:
                    if col not in fs.columns:
                        fs[col] = np.nan
                off_f = logit_arr(fs["p_market"].to_numpy(float))
                f3_legpan.loc[fs.index, "p_resbase"] = mb.predict(fs[FEAT_BASE[lt]].to_numpy(float), off_f)
                f3_legpan.loc[fs.index, "p_rescre"] = mc.predict(fs[FEAT_CRE[lt]].to_numpy(float), off_f)
        meta[lt] = {
            "n_train": int(len(tr)),
            "base_coef": {k: float(v) for k, v in zip(FEAT_BASE[lt], mb.w)},
            "cre_coef": {k: float(v) for k, v in zip(FEAT_CRE[lt], mc.w)},
        }
    log(f"Leg residual models {fold['name']}: " +
        ", ".join(f"{k}(n={v['n_train']})" for k, v in meta.items()))
    return legpan, f3_legpan, meta


def add_feat_cols(df):
    df = df.copy()
    for c in ["total_line", "abs_spread", "fav_implied_total", "pace_proxy", "rest_days",
              "b2b", "three_in_four", "four_in_six", "opp_rest_days", "opp_b2b", "rest_adv",
              "alt_offset", "line", "prior_mean", "prior_min", "prior_n", "is_big", "is_guard"]:
        if c not in df.columns:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["pace_x_total"] = df["pace_proxy"] * df["total_line"] / 100.0
    df["shootout_x_spread"] = df["total_line"] * df["abs_spread"] / 100.0
    df["rest_x_spread"] = df["rest_days"] * df["abs_spread"]
    df["blowout_x_total"] = df["abs_spread"] * df["total_line"]
    df["b2b_x_total"] = df["b2b"] * df["total_line"] / 100.0
    df["rest_adv_x_total"] = df["rest_adv"] * df["total_line"] / 100.0
    df["line_ratio"] = df["line"] / df["fav_implied_total"].clip(lower=50.0)
    df["prior_min_x_line"] = df["prior_min"] * df["line"] / 100.0
    return df

# === PART 2 ===
def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "other": 0, "total_lines": 0}
    with open(RESULTS_PATH) as fh:
        for line in fh:
            counts["total_lines"] += 1
            try:
                r = json.loads(line)
            except Exception:
                continue
            tk = r.get("ticker")
            if not tk:
                continue
            rr = str(r.get("result", "")).lower()
            if rr in ("yes", "no"):
                counts[rr] += 1
                res[str(tk)] = 1 if rr == "yes" else 0
            else:
                counts["other"] += 1
    return res, counts


def load_hist_data():
    base_cols = [
        "gid", "player", "market", "line", "team", "opp", "date_et", "season", "nv_over",
        "actual", "min_actual", "over", "n_prior", "mean_stat", "med_stat", "sd_stat",
        "min_mean", "pct_min24", "posg_pf", "h", "a", "pace_game", "spread_proxy_home",
        "rest_days", "b2b", "three_in_four", "four_in_six", "opp_rest_days", "opp_b2b",
        "blowout_proxy", "blowout_rate_prior",
    ]
    base = pd.read_parquet(BASE_PATH, columns=base_cols)
    base["gid"] = base["gid"].astype(str)
    base["date_et"] = base["date_et"].astype(str).str[:10]
    legs = pd.read_parquet(LEGS_PATH, columns=[
        "sport", "season", "gid", "entity", "player_key", "market", "side", "line",
        "alt_dist", "ask", "fair", "hit", "price_source"])
    nba = legs[legs["sport"] == "NBA"].copy()
    trans = nba[nba["price_source"] == "translated_main_fair"]
    cm = nba[(nba["price_source"] == "consensus_main") & (nba["side"] == "YES") &
             (nba["alt_dist"] == 0)].copy()
    leg_audit = {
        "nba_rows": int(len(nba)),
        "translated_main_fair_rows": int(len(trans)),
        "translated_fair_eq_ask_rate": float(np.isclose(trans["fair"], trans["ask"]).mean()) if len(trans) else 0.0,
        "consensus_main_yes_main_rows": int(len(cm)),
        "consensus_fair_eq_ask_rate": float(np.isclose(cm["fair"], cm["ask"]).mean()) if len(cm) else 0.0,
        "translated_rows_used": 0,
    }
    base["mk"] = base["market"].map({"player_points": "pts", "player_rebounds": "reb",
                                       "player_assists": "ast", "player_threes": "tpm"})
    base["key"] = (base["gid"] + "|" + base["player"].str.lower().str.strip() + "|" +
                   base["mk"] + "|" + base["line"].astype(str))
    cm["gid"] = cm["gid"].astype(str)
    cm["key"] = (cm["gid"] + "|" + cm["entity"].str.lower().str.strip() + "|" +
                  cm["market"] + "|" + cm["line"].astype(str))
    base = base.merge(cm[["key", "fair", "ask", "hit"]].rename(
        columns={"fair": "fair_cm", "ask": "ask_cm", "hit": "hit_cm"}), on="key", how="left")
    leg_audit.update({
        "base_rows": int(len(base)),
        "base_unmatched_consensus": int(base["fair_cm"].isna().sum()),
        "max_abs_fair_minus_nv_over": float((base["fair_cm"] - base["nv_over"]).abs().max()),
        "hit_matches_over_rate": float((base["hit_cm"] == base["over"]).mean()),
    })
    base = base[base["min_actual"] > 0].copy()
    base = base[~base["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    # historical game lines
    espn = pd.read_csv(ESPN_PATH)
    espn["event_id"] = espn["event_id"].astype(str)
    gids = set(base["gid"].unique())
    games = espn[espn["season"].isin(ALL_HIST)].copy()
    games = games[games["event_id"].isin(gids)].copy()
    games["gid"] = games["event_id"].astype(str)
    games["date"] = games["game_date"].astype(str).str[:10]
    games = games[~games["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    games = games[games["home_spread"].notna() & games["total"].notna() &
                  (games["home_spread"] != 0)].copy()
    games["fav"] = np.where(games["home_spread"] < 0, games["home_team"], games["away_team"])
    games["dog"] = np.where(games["home_spread"] < 0, games["away_team"], games["home_team"])
    games["spread_abs"] = games["home_spread"].abs()
    games["fav_score"] = np.where(games["home_spread"] < 0, games["home_score"], games["away_score"])
    games["dog_score"] = np.where(games["home_spread"] < 0, games["away_score"], games["home_score"])
    games["total_score"] = games["home_score"] + games["away_score"]
    games["fav_margin"] = games["fav_score"] - games["dog_score"]
    games["fav_implied"] = games["total"] / 2.0 + games["spread_abs"] / 2.0
    ctx = base.drop_duplicates(["gid", "team"])[[
        "gid", "team", "rest_days", "b2b", "three_in_four", "four_in_six", "pace_game"]]
    fav_ctx = ctx.rename(columns={"team": "fav", "rest_days": "fav_rest_days", "b2b": "fav_b2b",
                                  "three_in_four": "fav_three_in_four", "four_in_six": "fav_four_in_six",
                                  "pace_game": "fav_pace_game"})
    dog_ctx = ctx.rename(columns={"team": "dog", "rest_days": "dog_rest_days", "b2b": "dog_b2b"})
    games = games.merge(fav_ctx, on=["gid", "fav"], how="left").merge(
        dog_ctx[["gid", "dog", "dog_rest_days", "dog_b2b"]], on=["gid", "dog"], how="left")
    games["total_line"] = pd.to_numeric(games["total"], errors="coerce")
    games["abs_spread"] = pd.to_numeric(games["spread_abs"], errors="coerce")
    games["fav_implied_total"] = pd.to_numeric(games["fav_implied"], errors="coerce")
    games["pace_proxy"] = pd.to_numeric(games["fav_pace_game"], errors="coerce")
    games["rest_days"] = pd.to_numeric(games["fav_rest_days"], errors="coerce")
    games["b2b"] = pd.to_numeric(games["fav_b2b"], errors="coerce")
    games["three_in_four"] = pd.to_numeric(games["fav_three_in_four"], errors="coerce")
    games["four_in_six"] = pd.to_numeric(games["fav_four_in_six"], errors="coerce")
    games["opp_rest_days"] = pd.to_numeric(games["dog_rest_days"], errors="coerce")
    games["opp_b2b"] = pd.to_numeric(games["dog_b2b"], errors="coerce")
    games["rest_adv"] = games["rest_days"] - games["opp_rest_days"]
    games = games.sort_values(["date", "gid"]).reset_index(drop=True)
    # primary scorer and big-reb legs per team-game (pre-tip selection by main line)
    pts = base[base["market"] == "player_points"].copy()
    pts["_ms"] = pd.to_numeric(pts["mean_stat"], errors="coerce").fillna(-1.0)
    pts = pts.sort_values(["gid", "team", "line", "_ms"]).groupby(["gid", "team"]).tail(1).copy()
    star = pts[["gid", "team", "opp", "date_et", "season", "player", "line", "fair_cm",
                "ask_cm", "hit_cm", "mean_stat", "min_mean", "n_prior", "posg_pf"]].copy()
    star = star.rename(columns={"fair_cm": "p_mkt", "ask_cm": "ask", "hit_cm": "y",
                                "mean_stat": "prior_mean", "min_mean": "prior_min",
                                "n_prior": "prior_n", "posg_pf": "posg", "date_et": "date_leg"})
    reb = base[(base["market"] == "player_rebounds") & (base["posg_pf"].isin(["F", "C"]))].copy()
    reb["_ms"] = pd.to_numeric(reb["mean_stat"], errors="coerce").fillna(-1.0)
    reb = reb.sort_values(["gid", "team", "line", "_ms"]).groupby(["gid", "team"]).tail(1).copy()
    big = reb[["gid", "team", "opp", "date_et", "season", "player", "line", "fair_cm",
               "ask_cm", "hit_cm", "mean_stat", "min_mean", "n_prior", "posg_pf"]].copy()
    big = big.rename(columns={"fair_cm": "p_mkt", "ask_cm": "ask", "hit_cm": "y",
                              "mean_stat": "prior_mean", "min_mean": "prior_min",
                              "n_prior": "prior_n", "posg_pf": "posg", "date_et": "date_leg"})
    audit = {
        "leg_audit": leg_audit,
        "games": int(len(games)),
        "games_by_season": games["season"].value_counts().sort_index().to_dict(),
        "star_team_games": int(len(star)),
        "big_reb_team_games": int(len(big)),
        "games_missing_star_fav": int(len(games) - len(star.merge(games[["gid", "fav"]], left_on=["gid", "team"], right_on=["gid", "fav"]))),
        "nov_excl": sorted(NOV_EXCL),
        "dnp_excluded": True,
    }
    log(f"Hist data: games={len(games)} ({audit['games_by_season']}), star legs={len(star)}, big={len(big)}, " +
        f"translated_main_fair used=0 audited={len(trans):,}, consensus fair==ask={leg_audit['consensus_fair_eq_ask_rate']:.4f}")
    return {"games": games, "star": star, "big": big, "audit": audit}


def fit_closing_baselines(games, train_seasons):
    tr = games[games["season"].isin(train_seasons)].copy()
    X = np.column_stack([np.ones(len(tr)), tr["total_line"].to_numpy(float),
                         tr["abs_spread"].to_numpy(float)])
    out = {"train_seasons": list(train_seasons), "train_games": int(len(tr)), "models": {}}
    for key, resid in [
        ("favorite_ml", tr["fav_margin"].to_numpy(float) - tr["abs_spread"].to_numpy(float)),
        ("under", tr["total_score"].to_numpy(float) - tr["total_line"].to_numpy(float)),
        ("team_total_alt_over", tr["fav_score"].to_numpy(float) - tr["fav_implied_total"].to_numpy(float)),
    ]:
        coef = np.linalg.lstsq(X, resid ** 2, rcond=None)[0]
        base_var = float(max(np.mean(resid ** 2), 16.0))
        out["models"][key] = {"coef": [float(v) for v in coef], "base_var": base_var,
                              "train_resid_mean": float(np.mean(resid)),
                              "train_resid_sd": float(np.std(resid))}
    out["models"]["game_total_alt_over"] = {
        "coef": out["models"]["under"]["coef"],
        "base_var": out["models"]["under"]["base_var"],
        "train_resid_mean": out["models"]["under"]["train_resid_mean"],
        "train_resid_sd": out["models"]["under"]["train_resid_sd"],
    }
    return out


def _scale_from_bl(bl_model, total_line, abs_spread):
    coef = np.asarray(bl_model["coef"], float)
    bv = float(bl_model["base_var"])
    X = np.column_stack([np.ones(len(total_line)), total_line, abs_spread])
    var = np.clip(X @ coef, 0.25 * bv, 4.0 * bv)
    return np.sqrt(var / 2.0)  # t(df=4) variance = 2*scale^2


def add_hist_outcomes_and_probs(games, bl):
    g = games.copy()
    g["alt_tt_line"] = g["fav_implied_total"] + ALT_TEAM
    g["alt_gt_line"] = g["total_line"] + ALT_GAME
    g["y_tt"] = (g["fav_score"] > g["alt_tt_line"]).astype(float)
    g["y_gt"] = (g["total_score"] > g["alt_gt_line"]).astype(float)
    g["y_ml"] = (g["fav_margin"] > 0).astype(float)
    g["y_under"] = np.where(g["total_score"] < g["total_line"], 1.0,
                            np.where(g["total_score"] > g["total_line"], 0.0, np.nan))
    tl = g["total_line"].to_numpy(float)
    asp = g["abs_spread"].to_numpy(float)
    sml = _scale_from_bl(bl["models"]["favorite_ml"], tl, asp)
    stot = _scale_from_bl(bl["models"]["under"], tl, asp)
    stt = _scale_from_bl(bl["models"]["team_total_alt_over"], tl, asp)
    g["p_B1_team_total_alt_over"] = student_t.sf(ALT_TEAM / stt, df=4)
    g["p_B1_game_total_alt_over"] = student_t.sf(ALT_GAME / stot, df=4)
    g["p_B1_favorite_ml"] = student_t.cdf(asp / sml, df=4)
    g["p_B1_under"] = 0.5
    return g


def build_hist_legpan(games, star, big, bl):
    g = add_hist_outcomes_and_probs(games, bl)
    feat_cols = GAME_FEATS
    rows = []
    for lt, line_col, p_col, y_col, alt_off in [
        ("team_total_alt_over", "alt_tt_line", "p_B1_team_total_alt_over", "y_tt", ALT_TEAM),
        ("game_total_alt_over", "alt_gt_line", "p_B1_game_total_alt_over", "y_gt", ALT_GAME),
        ("favorite_ml", None, "p_B1_favorite_ml", "y_ml", 0.0),
        ("under", "total_line", "p_B1_under", "y_under", 0.0),
    ]:
        sub = g.copy()
        sub["leg_type"] = lt
        sub["line"] = sub[line_col] if line_col else 0.0
        sub["p_market"] = pd.to_numeric(sub[p_col], errors="coerce")
        sub["y"] = pd.to_numeric(sub[y_col], errors="coerce")
        sub["ask"] = np.nan
        sub["alt_offset"] = alt_off
        sub["team"] = sub["fav"]
        sub["opp"] = sub["dog"]
        sub["prior_mean"] = 0.0
        sub["prior_min"] = 0.0
        sub["prior_n"] = 0.0
        sub["is_big"] = 0.0
        sub["is_guard"] = 0.0
        sub = sub[sub["y"].notna() & sub["p_market"].notna()].copy()
        rows.append(sub[["gid", "date", "season", "team", "opp", "leg_type", "line", "y",
                         "p_market", "ask", "alt_offset", "prior_mean", "prior_min", "prior_n",
                         "is_big", "is_guard"] + feat_cols].copy())
    g_ctx = g[["gid", "fav", "dog", "date", "season"] + feat_cols].rename(columns={"fav": "team", "dog": "opp"})
    for lt, src in [("primary_scorer_pts_yes", star), ("big_reb_yes", big)]:
        s = src.copy()
        s = s.merge(g_ctx, on=["gid", "team"], how="inner", suffixes=("_leg", ""))
        if len(s) == 0:
            continue
        s["leg_type"] = lt
        s["date"] = s["date"].astype(str)
        s["season"] = s["season"].astype(str)
        s["p_market"] = pd.to_numeric(s["p_mkt"], errors="coerce")
        s["y"] = pd.to_numeric(s["y"], errors="coerce")
        s["line"] = pd.to_numeric(s["line"], errors="coerce")
        s["ask"] = pd.to_numeric(s["ask"], errors="coerce")
        s["prior_mean"] = pd.to_numeric(s["prior_mean"], errors="coerce")
        s["prior_min"] = pd.to_numeric(s["prior_min"], errors="coerce")
        s["prior_n"] = pd.to_numeric(s["prior_n"], errors="coerce")
        s["is_guard"] = (s["posg"].astype(str) == "G").astype(float)
        s["is_big"] = (s["posg"].astype(str) == "C").astype(float) if lt == "big_reb_yes" else 0.0
        s["alt_offset"] = 0.0
        s = s[s["y"].notna() & s["p_market"].notna()].copy()
        rows.append(s[["gid", "date", "season", "team", "opp", "leg_type", "line", "y",
                       "p_market", "ask", "alt_offset", "prior_mean", "prior_min", "prior_n",
                       "is_big", "is_guard"] + feat_cols].copy())
    legpan = pd.concat(rows, ignore_index=True)
    legpan = add_feat_cols(legpan)
    legpan = legpan.dropna(subset=["y", "p_market"]).reset_index(drop=True)
    return legpan, g

# === PART 3 ===
def build_f3_data():
    res, res_counts = load_results_map()
    pg_all, tg_all, raw_pg = F550.load_combined_box()
    feat, team_df = F550.build_features(pg_all, tg_all)
    pg = pg_all.copy()
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    pg["date_ord"] = pd.to_numeric(pg["date_ord"], errors="coerce")
    pg = pg[pg["played"].fillna(1).astype(float) == 1].sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    prior = pd.DataFrame({"gid": pg["gid"], "pid": pg["pid"]})
    prior["prior_pts_mean"] = pd.to_numeric(pg["pts"], errors="coerce").groupby(pg["pid"], sort=False).transform(
        lambda x: x.shift(1).rolling(10, min_periods=3).mean()).to_numpy()
    prior["prior_reb_mean"] = pd.to_numeric(pg["reb"], errors="coerce").groupby(pg["pid"], sort=False).transform(
        lambda x: x.shift(1).rolling(10, min_periods=3).mean()).to_numpy()
    prior["prior_min_mean"] = pd.to_numeric(pg["min"], errors="coerce").groupby(pg["pid"], sort=False).transform(
        lambda x: x.shift(1).rolling(10, min_periods=3).mean()).to_numpy()
    prior["prior_n"] = pd.to_numeric(pg["pts"], errors="coerce").groupby(pg["pid"], sort=False).transform(
        lambda x: x.shift(1).expanding().count()).to_numpy()
    pg26 = pg_all[pg_all["season"] == "2026-27"].copy()
    pg26["gid"] = pg26["gid"].astype(str)
    pg26["pid"] = pg26["pid"].astype(str)
    pg26["played"] = pd.to_numeric(pg26.get("played", 0), errors="coerce").fillna(0).astype(int)
    pg26 = pg26.merge(prior.drop_duplicates(["gid", "pid"]), on=["gid", "pid"], how="left")
    tg26 = tg_all[tg_all["season"] == "2026-27"].copy()
    tg26["gid"] = tg26["gid"].astype(str)
    tg26 = tg26[tg26["team"].notna()].copy()
    # team context: rest / b2b / three-in-four / four-in-six / prior pace
    tdf = team_df[team_df["season"] == "2026-27"].copy()
    tdf["gid"] = tdf["gid"].astype(str)
    tctx = tg26[["gid", "team", "opp", "pts", "date_et"]].merge(
        tdf[["gid", "team", "rest_days", "b2b", "team_pace10"]], on=["gid", "team"], how="left")
    td = tg26[["team", "date_et"]].drop_duplicates().copy()
    td["date_ord"] = pd.to_datetime(td["date_et"], errors="coerce").map(lambda d: d.toordinal() if pd.notna(d) else np.nan)
    td = td.dropna(subset=["date_ord"]).sort_values(["team", "date_ord"])
    rest_feats = []
    for team, grp in td.groupby("team", sort=False):
        ords = grp["date_ord"].astype(int).to_numpy()
        for i, (_, row) in enumerate(grp.iterrows()):
            prev = ords[:i]
            diffs = ords[i] - prev
            rest_feats.append({"team": team, "date_et": row["date_et"],
                               "three_in_four": float(np.sum(diffs <= 3) >= 2),
                               "four_in_six": float(np.sum(diffs <= 6) >= 3)})
    rest_df = pd.DataFrame(rest_feats)
    tctx = tctx.merge(rest_df, on=["team", "date_et"], how="left")
    tctx["rest_days"] = pd.to_numeric(tctx["rest_days"], errors="coerce")
    tctx["b2b"] = pd.to_numeric(tctx["b2b"], errors="coerce")
    tctx["team_pace10"] = pd.to_numeric(tctx["team_pace10"], errors="coerce")
    # quote entries (yes side only; no_bid/no_ask carried on the yes snapshot)
    con = duckdb.connect()
    res_df = pd.DataFrame({"ticker": list(res.keys())})
    con.register("res", res_df)
    ent = con.sql(f"""
        WITH q AS (
          SELECT q.ticker, q.side, q.series, q.line, q.player, q.team, q.game_key, q.game_id,
                 q.snapshot_ts_utc, q.game_start_utc, q.minutes_to_tip, q.bid, q.ask,
                 q.yes_bid, q.yes_ask, q.no_bid, q.no_ask,
                 ROW_NUMBER() OVER (PARTITION BY q.ticker, q.side
                    ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
          WHERE q.sport = 'NBA' AND q.side = 'yes' AND q.pregame AND q.ask_valid
            AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
            AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
            AND q.minutes_to_tip > 5 AND q.minutes_to_tip < 400
            AND q.game_start_utc IS NOT NULL
            AND q.series IN ('KXNBAGAME','KXNBATOTAL','KXNBASPREAD','KXNBAPTS','KXNBAREB')
        ) SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """).fetchdf()
    ent["date"] = pd.to_datetime(ent["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    ent = ent[(ent["date"] >= "2026-12-01") & (ent["date"] <= "2026-12-31") &
              ~ent["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    ent["mid"] = 0.5 * (pd.to_numeric(ent["bid"], errors="coerce") + pd.to_numeric(ent["ask"], errors="coerce"))
    # global F3 coverage audit
    cov = {}
    try:
        total_q = int(con.sql(f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchall()[0][0])
        meta = con.sql(f"""
            SELECT q.ticker, any_value(q.sport) sport, any_value(q.series) series,
                   any_value(q.game_start_utc) gst
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
            GROUP BY q.ticker
        """).fetchdf()
        meta["date"] = pd.to_datetime(meta["gst"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        meta = meta[(meta["date"] >= "2026-12-01") & (meta["date"] <= "2026-12-31") &
                    ~meta["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
        valid_sides = con.sql(f"""
            SELECT count(*) n FROM (
              SELECT q.ticker, q.side FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
              WHERE q.side IN ('yes','no') AND q.pregame AND q.ask_valid
                AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
                AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
                AND q.minutes_to_tip > 5 AND q.game_start_utc IS NOT NULL
              GROUP BY q.ticker, q.side
            ) t
        """).fetchall()[0][0]
        series_nba = con.sql(f"""
            SELECT series, count(*) n FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport = 'NBA' GROUP BY 1 ORDER BY 2 DESC
        """).fetchdf()
        cov = {
            "quote_files": int(len(glob.glob(QUOTE_GLOB))), "quote_total_rows": total_q,
            "results_counts": res_counts, "results_settled_tickers": int(len(res)),
            "settled_et_dates_dec": int(meta["date"].nunique()),
            "settled_tickers_dec": int(meta["ticker"].nunique()),
            "settled_valid_ticker_sides_dec": int(valid_sides),
            "nba_series_rows": series_nba.set_index("series")["n"].to_dict(),
            "kx nba teamtotal rows": int(series_nba.loc[series_nba["series"] == "KXNBATEAMTOTAL", "n"].sum()) if (series_nba["series"] == "KXNBATEAMTOTAL").any() else 0,
        }
        cov["multi_date_gate_15plus"] = bool(cov["settled_et_dates_dec"] >= 15 and cov["settled_valid_ticker_sides_dec"] >= 23000)
    except Exception as e:
        cov = {"error": str(e)}
    con.close()
    cov["full_f3_coverage_gate"] = bool(cov.get("multi_date_gate_15plus", False))
    # F3 favorite / moneyline and game total
    game_ent = ent[ent["series"] == "KXNBAGAME"].copy()
    game_ent["code"] = game_ent["ticker"].str.rsplit("-", n=1).str[-1].map(map_team)
    box_scores = {(str(r.gid), str(r.team)): (float(r.pts), str(r.date_et)) for r in tg26.itertuples(index=False)}
    g_rows = []
    for (gk, gid, date), grp in game_ent.groupby(["game_key", "game_id", "date"], sort=False):
        gid = str(gid)
        grp = grp.drop_duplicates("code")
        if len(grp) < 2:
            continue
        grp = grp.sort_values("mid", ascending=False)
        fav = str(grp.iloc[0]["code"])
        dog = str(grp.iloc[1]["code"])
        if (gid, fav) not in box_scores or (gid, dog) not in box_scores:
            continue
        fav_score = box_scores[(gid, fav)][0]
        dog_score = box_scores[(gid, dog)][0]
        g_rows.append({
            "game_key": str(gk), "gid": gid, "date": str(date), "fav": fav, "dog": dog,
            "fav_mid": float(grp.iloc[0]["mid"]), "fav_ask": float(grp.iloc[0]["ask"]),
            "fav_bid": float(grp.iloc[0]["bid"]), "dog_mid": float(grp.iloc[1]["mid"]),
            "fav_score": fav_score, "dog_score": dog_score, "total_score": fav_score + dog_score,
            "game_start_utc": str(grp.iloc[0]["game_start_utc"]),
        })
    f3g = pd.DataFrame(g_rows)
    # totals main line and alt ladder
    tot = ent[ent["series"] == "KXNBATOTAL"].copy()
    tot["d50"] = (tot["mid"] - 0.5).abs()
    tot = tot.sort_values(["game_key", "d50", "line", "ticker"])
    main_tot = tot.groupby("game_key", as_index=False).head(1).copy()
    main_tot = main_tot.rename(columns={"line": "total_line", "mid": "total_mid", "ask": "total_ask",
                                        "bid": "total_bid", "ticker": "total_ticker"})
    main_tot["under_mid"] = 0.5 * (pd.to_numeric(main_tot["no_bid"], errors="coerce") + pd.to_numeric(main_tot["no_ask"], errors="coerce"))
    main_tot["under_ask"] = pd.to_numeric(main_tot["no_ask"], errors="coerce")
    main_tot["under_bid"] = pd.to_numeric(main_tot["no_bid"], errors="coerce")
    main_tot["under_valid"] = ((main_tot["under_bid"] > 0) & (main_tot["under_ask"] > 0) &
                                (main_tot["under_ask"] < 1) &
                                ((main_tot["under_ask"] - main_tot["under_bid"]) >= 0) &
                                ((main_tot["under_ask"] - main_tot["under_bid"]) <= SPREAD_MAX))
    f3g = f3g.merge(main_tot[["game_key", "total_line", "total_mid", "total_ask", "total_bid",
                              "total_ticker", "no_bid", "no_ask", "under_mid", "under_ask", "under_bid", "under_valid"]],
                    on="game_key", how="left")
    # alt game total rung closest to main + 4.0
    alt_rows = []
    for gk, grp in tot.groupby("game_key", sort=False):
        mr = f3g[f3g["game_key"] == gk]
        if len(mr) == 0 or pd.isna(mr.iloc[0]["total_line"]):
            continue
        ml = float(mr.iloc[0]["total_line"])
        cand = grp[grp["line"] >= ml + 1.5].copy()
        if len(cand) == 0:
            continue
        cand["adiff"] = (cand["line"] - (ml + 4.0)).abs()
        cand = cand.sort_values(["adiff", "line"])
        r = cand.iloc[0]
        if float(r["line"]) > ml + 6.5:
            continue
        alt_rows.append({"game_key": gk, "alt_line": float(r["line"]), "alt_mid": float(r["mid"]),
                         "alt_ask": float(r["ask"]), "alt_bid": float(r["bid"]), "alt_ticker": str(r["ticker"])})
    if alt_rows:
        f3g = f3g.merge(pd.DataFrame(alt_rows), on="game_key", how="left")
    else:
        for c in ["alt_line", "alt_mid", "alt_ask", "alt_bid", "alt_ticker"]:
            f3g[c] = np.nan
    f3g["alt_offset"] = f3g["alt_line"] - f3g["total_line"]
    # favorite spread main line
    sp = ent[ent["series"] == "KXNBASPREAD"].copy()
    if len(sp):
        sp["code"] = sp["ticker"].str.extract(r"-([A-Z]+)\d+$")[0].map(map_team)
        sp = sp.dropna(subset=["code"]).copy()
        sp["d50"] = (sp["mid"] - 0.5).abs()
        sp = sp.sort_values(["game_key", "d50", "line", "ticker"])
        sp_main = sp.groupby(["game_key", "code"], as_index=False).head(1)
        sp_main = sp_main[sp_main["line"] > 0]
    else:
        sp_main = pd.DataFrame(columns=["game_key", "code", "line"])
    f3g = f3g.merge(sp_main[["game_key", "code", "line"]].rename(
        columns={"code": "fav", "line": "abs_spread"}), on=["game_key", "fav"], how="left")
    med_spread = float(pd.to_numeric(sp_main["line"], errors="coerce").median()) if len(sp_main) else 6.5
    f3g["abs_spread_missing"] = f3g["abs_spread"].isna()
    f3g["abs_spread"] = pd.to_numeric(f3g["abs_spread"], errors="coerce").fillna(med_spread)
    f3g["fav_implied_total"] = f3g["total_line"] / 2.0 + f3g["abs_spread"] / 2.0
    # game context features
    fctx = tctx.rename(columns={"team": "fav", "opp": "dog", "rest_days": "fav_rest_days",
                                "b2b": "fav_b2b", "three_in_four": "fav_three_in_four",
                                "four_in_six": "fav_four_in_six", "team_pace10": "fav_pace"})
    dctx = tctx.rename(columns={"team": "dog", "rest_days": "dog_rest_days", "b2b": "dog_b2b",
                                "team_pace10": "dog_pace"})
    f3g = f3g.merge(fctx[["gid", "fav", "fav_rest_days", "fav_b2b", "fav_three_in_four",
                          "fav_four_in_six", "fav_pace"]], on=["gid", "fav"], how="left").merge(
        dctx[["gid", "dog", "dog_rest_days", "dog_b2b", "dog_pace"]], on=["gid", "dog"], how="left")
    f3g["pace_proxy"] = 0.5 * (pd.to_numeric(f3g["fav_pace"], errors="coerce") + pd.to_numeric(f3g["dog_pace"], errors="coerce"))
    f3g["rest_days"] = pd.to_numeric(f3g["fav_rest_days"], errors="coerce")
    f3g["b2b"] = pd.to_numeric(f3g["fav_b2b"], errors="coerce")
    f3g["three_in_four"] = pd.to_numeric(f3g["fav_three_in_four"], errors="coerce")
    f3g["four_in_six"] = pd.to_numeric(f3g["fav_four_in_six"], errors="coerce")
    f3g["opp_rest_days"] = pd.to_numeric(f3g["dog_rest_days"], errors="coerce")
    f3g["opp_b2b"] = pd.to_numeric(f3g["dog_b2b"], errors="coerce")
    f3g["rest_adv"] = f3g["rest_days"] - f3g["opp_rest_days"]
    f3g = f3g.dropna(subset=["total_line", "fav_score", "dog_score"]).reset_index(drop=True)
    # props main entries matched to box and prior features
    props = ent[ent["series"].isin(["KXNBAPTS", "KXNBAREB"])].copy()
    props["y"] = props["ticker"].map(res)
    props = props[props["y"].notna()].copy()
    props["team"] = props["team"].map(map_team)
    props["d50"] = (props["mid"] - 0.5).abs()
    props = props.sort_values(["date", "game_key", "series", "player", "team", "d50", "line", "ticker"])
    props["rk"] = props.groupby(["date", "game_key", "series", "player", "team"]).cumcount() + 1
    mainp = props[props["rk"] == 1].copy()
    mainp["nn"] = mainp["player"].fillna("").map(F550.norm_name)
    mainp["game_id"] = mainp["game_id"].astype(str)
    pgm = pg26[["gid", "pid", "nn", "team", "opp", "posg", "played", "prior_pts_mean",
                "prior_reb_mean", "prior_min_mean", "prior_n", "date_et"]].copy()
    pgm = pgm.rename(columns={"team": "box_team"}).drop_duplicates(["gid", "nn"])
    pm = mainp.merge(pgm, left_on=["game_id", "nn"], right_on=["gid", "nn"], how="left")
    n_prop_unmatched = int(pm["played"].isna().sum())
    n_prop_dnp = int((pd.to_numeric(pm["played"], errors="coerce") == 0).sum())
    pm = pm[pm["played"].notna()].copy()
    pm["played"] = pd.to_numeric(pm["played"], errors="coerce").astype(int)
    pm["gid"] = pm["game_id"].astype(str)
    # game legs
    game_feats = ["total_line", "abs_spread", "fav_implied_total", "pace_proxy", "rest_days", "b2b",
                  "three_in_four", "four_in_six", "opp_rest_days", "opp_b2b", "rest_adv"]
    f3_leg_rows = []
    for lt in ["favorite_ml", "under", "game_total_alt_over"]:
        if lt == "favorite_ml":
            sub = f3g.copy()
            sub["y"] = (sub["fav_score"] > sub["dog_score"]).astype(float)
            sub["p_market"] = pd.to_numeric(sub["fav_mid"], errors="coerce")
            sub["ask"] = pd.to_numeric(sub["fav_ask"], errors="coerce")
            sub["line"] = 0.0
            sub["alt_offset"] = 0.0
            sub = sub[sub["p_market"].notna() & sub["ask"].notna()]
        elif lt == "under":
            sub = f3g[f3g["under_valid"]].copy()
            sub = sub[sub["total_score"] != sub["total_line"]].copy()
            sub["y"] = (sub["total_score"] < sub["total_line"]).astype(float)
            sub["p_market"] = pd.to_numeric(sub["under_mid"], errors="coerce")
            sub["ask"] = pd.to_numeric(sub["under_ask"], errors="coerce")
            sub["line"] = pd.to_numeric(sub["total_line"], errors="coerce")
            sub["alt_offset"] = 0.0
            sub = sub[sub["p_market"].notna() & sub["ask"].notna()]
        else:
            sub = f3g[f3g["alt_ask"].notna() & (pd.to_numeric(f3g["alt_ask"], errors="coerce") > 0) &
                      (pd.to_numeric(f3g["alt_ask"], errors="coerce") < 1)].copy()
            sub["y"] = (sub["total_score"] > sub["alt_line"]).astype(float)
            sub["p_market"] = pd.to_numeric(sub["alt_mid"], errors="coerce")
            sub["ask"] = pd.to_numeric(sub["alt_ask"], errors="coerce")
            sub["line"] = pd.to_numeric(sub["alt_line"], errors="coerce")
            sub["alt_offset"] = pd.to_numeric(sub["alt_offset"], errors="coerce")
            sub = sub[sub["p_market"].notna() & sub["ask"].notna()]
        sub["leg_type"] = lt
        sub["team"] = sub["fav"]
        sub["opp"] = sub["dog"]
        sub["season"] = "2026-27"
        sub["prior_mean"] = 0.0
        sub["prior_min"] = 0.0
        sub["prior_n"] = 0.0
        sub["is_big"] = 0.0
        sub["is_guard"] = 0.0
        keep = ["gid", "date", "season", "team", "opp", "leg_type", "line", "y", "p_market",
                "ask", "alt_offset", "prior_mean", "prior_min", "prior_n", "is_big", "is_guard"] + game_feats
        f3_leg_rows.append(sub[keep].copy())
    # player legs: favorite team's top-line scorer and frontcourt rebounder
    pctx = f3g[["gid", "fav", "dog"] + game_feats].rename(columns={"fav": "box_team", "dog": "opp_ctx"})
    pm2 = pm.merge(pctx, on=["gid", "box_team"], how="inner")
    if len(pm2):
        pm2["fav"] = pm2["box_team"]
        pm2["dog"] = pm2["opp_ctx"]
    star_rows, big_rows = [], []
    if len(pm2):
        s = pm2[(pm2["series"] == "KXNBAPTS") & (pm2["box_team"] == pm2["fav"])].copy()
        s["_pm"] = pd.to_numeric(s["prior_pts_mean"], errors="coerce").fillna(-1.0)
        s = s.sort_values(["gid", "line", "_pm"], ascending=[True, False, False]).groupby("gid").head(1)
        s = s[(s["played"] == 1) & s["y"].notna()].copy()
        if len(s):
            s["leg_type"] = "primary_scorer_pts_yes"
            s["season"] = "2026-27"
            s["team"] = s["fav"]
            s["opp"] = s["dog"]
            s["prior_mean"] = pd.to_numeric(s["prior_pts_mean"], errors="coerce")
            s["prior_min"] = pd.to_numeric(s["prior_min_mean"], errors="coerce")
            s["prior_n"] = pd.to_numeric(s["prior_n"], errors="coerce")
            s["is_guard"] = (s["posg"].astype(str) == "G").astype(float)
            s["is_big"] = 0.0
            s["alt_offset"] = 0.0
            s["p_market"] = pd.to_numeric(s["mid"], errors="coerce")
            star_rows.append(s[["gid", "date", "season", "team", "opp", "leg_type", "line", "y",
                                "p_market", "ask", "alt_offset", "prior_mean", "prior_min", "prior_n",
                                "is_big", "is_guard"] + game_feats].copy())
        b = pm2[(pm2["series"] == "KXNBAREB") & (pm2["box_team"] == pm2["fav"]) &
                (pm2["posg"].astype(str).isin(["F", "C"]))].copy()
        b["_pm"] = pd.to_numeric(b["prior_reb_mean"], errors="coerce").fillna(-1.0)
        b = b.sort_values(["gid", "line", "_pm"], ascending=[True, False, False]).groupby("gid").head(1)
        b = b[(b["played"] == 1) & b["y"].notna()].copy()
        if len(b):
            b["leg_type"] = "big_reb_yes"
            b["season"] = "2026-27"
            b["team"] = b["fav"]
            b["opp"] = b["dog"]
            b["prior_mean"] = pd.to_numeric(b["prior_reb_mean"], errors="coerce")
            b["prior_min"] = pd.to_numeric(b["prior_min_mean"], errors="coerce")
            b["prior_n"] = pd.to_numeric(b["prior_n"], errors="coerce")
            b["is_guard"] = 0.0
            b["is_big"] = (b["posg"].astype(str) == "C").astype(float)
            b["alt_offset"] = 0.0
            b["p_market"] = pd.to_numeric(b["mid"], errors="coerce")
            big_rows.append(b[["gid", "date", "season", "team", "opp", "leg_type", "line", "y",
                               "p_market", "ask", "alt_offset", "prior_mean", "prior_min", "prior_n",
                               "is_big", "is_guard"] + game_feats].copy())
    f3_leg_rows += star_rows + big_rows
    f3_legpan = pd.concat(f3_leg_rows, ignore_index=True) if f3_leg_rows else pd.DataFrame()
    if len(f3_legpan):
        f3_legpan = add_feat_cols(f3_legpan)
        f3_legpan = f3_legpan.dropna(subset=["y", "p_market"]).reset_index(drop=True)
    # descriptive S1_TT (no Kalshi team-total asks exist)
    star_y = f3_legpan[f3_legpan["leg_type"] == "primary_scorer_pts_yes"][["gid", "y", "p_market"]]
    star_y = star_y.rename(columns={"y": "y_star", "p_market": "star_mid"})
    desc = f3g.merge(star_y, on="gid", how="inner")
    desc["tt_alt_line"] = desc["fav_implied_total"] + ALT_TEAM
    desc["y_tt"] = (desc["fav_score"] > desc["tt_alt_line"]).astype(float)
    desc["y_joint"] = desc["y_tt"] * desc["y_star"]
    audit = {
        "entries": int(len(ent)),
        "entries_by_series": ent["series"].value_counts().to_dict(),
        "entry_et_dates": int(ent["date"].nunique()),
        "entry_games_kxgame": int(game_ent["game_id"].nunique()),
        "f3_games_box_matched": int(len(f3g)),
        "f3_game_dates": int(f3g["date"].nunique()) if len(f3g) else 0,
        "prop_entries_settled": int(len(props)),
        "prop_main_entries": int(len(mainp)),
        "prop_main_unmatched_box": n_prop_unmatched,
        "prop_main_dnp": n_prop_dnp,
        "f3_prop_legs_star": int(sum(len(x) for x in star_rows)),
        "f3_prop_legs_big": int(sum(len(x) for x in big_rows)),
        "f3_legpan_rows": int(len(f3_legpan)),
        "f3_legpan_by_type": f3_legpan["leg_type"].value_counts().to_dict() if len(f3_legpan) else {},
        "f3_desc_tt_rows": int(len(desc)),
        "f3_desc_tt_dates": int(desc["date"].nunique()) if len(desc) else 0,
        "f3_desc_tt_games": int(desc["gid"].nunique()) if len(desc) else 0,
        "f3_desc_tt_hit_rate": float(desc["y_joint"].mean()) if len(desc) else None,
        "abs_spread_missing_games": int(f3g["abs_spread_missing"].sum()),
        "teamtotal_series_present": bool(cov.get("kx nba teamtotal rows", 0) > 0),
        "teamtotal_quote_rows": int(cov.get("kx nba teamtotal rows", 0)),
    }
    log(f"F3: global gate={cov.get('full_f3_coverage_gate')} dates={cov.get('settled_et_dates_dec')} " +
        f"valid_sides={cov.get('settled_valid_ticker_sides_dec')}; box-matched games={len(f3g)} dates={audit['f3_game_dates']}; " +
        f"legs={audit['f3_legpan_by_type']}; desc_S1_TT={len(desc)} hit={audit['f3_desc_tt_hit_rate']}; " +
        f"KXNBATEAMTOTAL rows={audit['teamtotal_quote_rows']}")
    return {"legpan": f3_legpan, "games": f3g, "desc_tt": desc, "audit": audit, "coverage": cov}

# === PART 4 ===
def assemble_script(legpan, script, threshold):
    leg_types = SCRIPTS[script]["legs"]
    base = None
    for j, lt in enumerate(leg_types):
        sub = legpan[legpan["leg_type"] == lt].drop_duplicates("gid").copy()
        if len(sub) == 0:
            return pd.DataFrame()
        need = ["gid", "date", "season", "team", "opp", "y", "p_market", "p_resbase", "p_rescre",
                "ask", "total_line", "abs_spread"]
        for c in need:
            if c not in sub.columns:
                sub[c] = np.nan
        sub = sub[need].copy()
        sub = sub.rename(columns={c: f"{c}_{j}" for c in need if c != "gid"})
        if base is None:
            base = sub
        else:
            base = base.merge(sub, on="gid", how="inner")
    if base is None or len(base) == 0:
        return pd.DataFrame()
    k = len(leg_types)
    ys = [pd.to_numeric(base[f"y_{j}"], errors="coerce") for j in range(k)]
    ps = [pd.to_numeric(base[f"p_market_{j}"], errors="coerce") for j in range(k)]
    base["y_joint"] = np.prod(np.column_stack([y.to_numpy(float) for y in ys]), axis=1)
    base["p_mkt_joint"] = np.prod(np.column_stack([p.to_numpy(float) for p in ps]), axis=1)
    for j in range(k):
        base[f"p_resbase_{j}"] = pd.to_numeric(base[f"p_resbase_{j}"], errors="coerce")
        base[f"p_rescre_{j}"] = pd.to_numeric(base[f"p_rescre_{j}"], errors="coerce")
        base[f"y_{j}"] = pd.to_numeric(base[f"y_{j}"], errors="coerce")
    for c in ["date", "season", "team", "opp", "total_line", "abs_spread"]:
        base[c] = base[f"{c}_0"]
    base["date"] = base["date"].astype(str)
    base["season"] = base["season"].astype(str)
    base["n_legs"] = k
    base["script"] = script
    base["regime"] = np.where(pd.to_numeric(base["total_line"], errors="coerce") >= threshold,
                              "SHOOTOUT", "SLOW_GRIND")
    base = base[base["y_joint"].notna() & base["p_mkt_joint"].notna()].reset_index(drop=True)
    return base


def add_prob_formal(formal, ev, fold, script, cell, model, baseline, seed_id=0):
    if ev is None or ev.get("n", 0) < MIN_CELL_N:
        return
    for metric in ["d_brier", "d_ll"]:
        if ev.get(metric) is None or not np.isfinite(ev[metric]):
            continue
        cg = ev.get("ci_gid", {}).get(metric, [None, None])
        cd = ev.get("ci_date", {}).get(metric, [None, None])
        if cg[0] is None or cd[0] is None:
            continue
        formal.append({
            "id": f"{fold}|{script}|{cell}|{model}|vs_{baseline}|{metric}",
            "family": "JOINT_PROB", "fold": fold, "script": script, "cell": cell,
            "model": model, "baseline": baseline, "metric": metric, "n": int(ev["n"]),
            "delta": float(ev[metric]), "ci_gid": cg, "ci_date": cd,
            "p_raw": (ev.get("p_cons") or {}).get(metric),
            "brier_model": ev.get("brier_model"), "brier_base": ev.get("brier_market"),
            "logloss_model": ev.get("logloss_model"), "logloss_base": ev.get("logloss_market"),
            "n_games": ev.get("n_games"), "n_dates": ev.get("n_dates"),
        })


def add_roi_formal(formal, script, cell, model, arm, df, profit, cost, seed=0):
    n = len(df)
    if n < MIN_ROI_N:
        return {"n": int(n), "insufficient": True}
    st = F550.boot_roi(np.asarray(profit, float), np.asarray(cost, float),
                       df["gid"].astype(str).to_numpy(), df["date"].astype(str).to_numpy(),
                       seed=seed, B=B_BOOT)
    st["arm"] = arm
    st["mean_cost"] = float(np.mean(cost))
    st["hit_rate"] = float(np.mean(df["y_joint"].to_numpy(float)))
    st["n_games"] = int(df["gid"].nunique())
    st["n_dates"] = int(df["date"].nunique())
    formal.append({
        "id": f"F3|{script}|{cell}|{model}|{arm}|roi", "family": "F3_ROI", "fold": "F3",
        "script": script, "cell": cell, "model": model, "arm": arm, "metric": "roi",
        "baseline": "REAL_KALSHI_ASK_RFQ", "n": int(n), "n_dates": int(st["n_dates"]),
        "n_games": int(st["n_games"]), "delta": st.get("roi"),
        "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"),
        "p_raw": st.get("p_le0_cons"), "mean_cost": st.get("mean_cost"),
        "hit_rate": st.get("hit_rate"),
    })
    return st


def trim_ev(ev):
    out = {k: ev.get(k) for k in ["n", "hit_rate", "mean_model", "mean_market", "brier_model",
                                  "brier_market", "d_brier", "logloss_model", "logloss_market",
                                  "d_ll", "n_games", "n_dates"]}
    out["ci_gid"] = {m: (ev.get("ci_gid") or {}).get(m) for m in ["d_brier", "d_ll"]}
    out["ci_date"] = {m: (ev.get("ci_date") or {}).get(m) for m in ["d_brier", "d_ll"]}
    out["p_cons"] = ev.get("p_cons")
    return out


def evaluate_script_cell(fold_name, script, cell, train_rows, test_rows, baseline_name, formal,
                         prob_store, copula_store, pooled_store, roi_store, f3_model_store,
                         seed_base=0):
    k = int(SCRIPTS[script]["legs"] and len(SCRIPTS[script]["legs"]))
    tr = train_rows if cell == "ALL" else train_rows[train_rows["regime"] == cell]
    te = test_rows if cell == "ALL" else test_rows[test_rows["regime"] == cell]
    if len(te) < MIN_CELL_N or len(tr) < 30:
        prob_store.setdefault(fold_name, {}).setdefault(script, {})[cell] = {
            "n": int(len(te)), "train_n": int(len(tr)), "insufficient": True}
        return None
    pm_cols = [f"p_market_{j}" for j in range(k)]
    rb_cols = [f"p_resbase_{j}" for j in range(k)]
    rc_cols = [f"p_rescre_{j}" for j in range(k)]
    y_cols = [f"y_{j}" for j in range(k)]
    ptr_m = tr[pm_cols].to_numpy(float)
    ptr_rb = tr[rb_cols].to_numpy(float)
    ptr_rc = tr[rc_cols].to_numpy(float)
    ytr = tr[y_cols].to_numpy(float)
    params = {}
    for fam in ["clayton", "gumbel", "t"]:
        params[f"B1_{fam}"] = fit_copula_basis(ptr_m, ytr, fam)
    params["RES_t"] = fit_copula_basis(ptr_rb, ytr, "t")
    params["CRE_t"] = fit_copula_basis(ptr_rc, ytr, "t")
    copula_store.setdefault(fold_name, {}).setdefault(f"{script}|{cell}", params)
    te = te.copy()
    pte_m = te[pm_cols].to_numpy(float)
    pte_rb = te[rb_cols].to_numpy(float)
    pte_rc = te[rc_cols].to_numpy(float)
    preds = {
        "CLA_B1": predict_copula(pte_m, params["B1_clayton"], "clayton"),
        "GUM_B1": predict_copula(pte_m, params["B1_gumbel"], "gumbel"),
        "T_B1": predict_copula(pte_m, params["B1_t"], "t"),
        "RES_INDEP": clip_prob(np.prod(pte_rb, axis=1)),
        "RES_T": predict_copula(pte_rb, params["RES_t"], "t"),
        "CRE_T": predict_copula(pte_rc, params["CRE_t"], "t"),
    }
    for m, v in preds.items():
        te[f"p_{m}"] = pd.to_numeric(v, errors="coerce")
    y = te["y_joint"].to_numpy(float)
    pm = te["p_mkt_joint"].to_numpy(float)
    gid = te["gid"].astype(str).to_numpy()
    date = te["date"].astype(str).to_numpy()
    out = {"n": int(len(te)), "n_games": int(te["gid"].nunique()),
           "n_dates": int(te["date"].nunique()), "hit_rate": float(np.mean(y)),
           "mean_p_market": float(np.mean(pm)),
           "corr_lift": float(np.mean(y) - np.mean(pm)),
           "train_n": int(len(tr)), "models": {}}
    for mi, model in enumerate(FORMAL_MODELS):
        ev = F550.boot_two_metrics(y, te[f"p_{model}"].to_numpy(float), pm, gid, date,
                                   seed=seed_base + mi * 7, B=B_BOOT)
        ev["n_games"] = int(te["gid"].nunique())
        ev["n_dates"] = int(te["date"].nunique())
        out["models"][model] = trim_ev(ev)
        add_prob_formal(formal, ev, fold_name, script, cell, model, baseline_name,
                        seed_id=seed_base + mi)
        if cell == "ALL" and fold_name in ("F1", "F2"):
            pooled_store.setdefault(model, []).append((y.copy(), te[f"p_{model}"].to_numpy(float).copy()))
    if fold_name == "F3":
        te["combo_ask"] = clip_prob(np.prod(te[[f"ask_{j}" for j in range(k)]].to_numpy(float), axis=1) *
                                    (RFQ_CUT ** (k - 1)))
        te["combo_ask"] = np.clip(te["combo_ask"], 0.01, 0.98)
        te["fee"] = taker_fee(te["combo_ask"].to_numpy(float))
        te["cost"] = te["combo_ask"] + te["fee"]
        te["profit"] = y - te["cost"].to_numpy(float)
        roi_meta = {"n": int(len(te)), "n_games": int(te["gid"].nunique()),
                    "n_dates": int(te["date"].nunique()), "mean_cost": float(te["cost"].mean()),
                    "mean_combo_ask": float(te["combo_ask"].mean()),
                    "mean_p_market": float(te["p_mkt_joint"].mean()),
                    "hit_rate": float(te["y_joint"].mean())}
        out["roi_meta"] = roi_meta
        roi_store.setdefault(fold_name, {}).setdefault(script, {})[cell] = {"meta": roi_meta, "models": {}}
        for mi, model in enumerate(FORMAL_MODELS):
            pmod = te[f"p_{model}"].to_numpy(float)
            st_all = add_roi_formal(formal, script, cell, model, "RFQ_ALL", te,
                                    te["profit"].to_numpy(float), te["cost"].to_numpy(float),
                                    seed=seed_base + 500 + mi * 11)
            edge = te[pmod > te["cost"].to_numpy(float)].copy()
            st_edge = {"n": int(len(edge)), "insufficient": True}
            if len(edge) >= MIN_ROI_N:
                st_edge = add_roi_formal(formal, script, cell, model, "RFQ_MODEL_EDGE", edge,
                                         edge["profit"].to_numpy(float), edge["cost"].to_numpy(float),
                                         seed=seed_base + 800 + mi * 11)
            roi_store[fold_name][script][cell]["models"][model] = {
                "RFQ_ALL": {k2: st_all.get(k2) for k2 in ["n", "n_games", "n_dates", "roi",
                                                          "ci_gid", "ci_date", "p_le0_cons", "hit_rate",
                                                          "mean_cost"]} if not st_all.get("insufficient") else st_all,
                "RFQ_MODEL_EDGE": {k2: st_edge.get(k2) for k2 in ["n", "n_games", "n_dates", "roi",
                                                                 "ci_gid", "ci_date", "p_le0_cons", "hit_rate",
                                                                 "mean_cost"]} if not st_edge.get("insufficient") else st_edge,
            }
        if cell == "ALL":
            keep = ["gid", "date", "y_joint", "p_mkt_joint", "combo_ask", "cost", "profit",
                    "regime"] + [f"p_{m}" for m in FORMAL_MODELS]
            f3_model_store[script] = te[keep].copy()
    prob_store.setdefault(fold_name, {}).setdefault(script, {})[cell] = out
    return out

# === PART 5 ===
def run_frozen_eval(df, p_model, label):
    fsum = {"preds_rows": 0, "variant": None, "panel": label}
    blind = None
    try:
        if df is None or p_model is None or len(df) < 40:
            fsum["error"] = "insufficient_primary_panel"
            return fsum, blind
        z = df.copy()
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y_joint"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(z["combo_ask"], errors="coerce").to_numpy(float),
            "p_model": np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        variant = "FBQ598_PRIMARY_F3_OOS"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ598_CORR_COPULA_RFQ", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "roi_post_fee", "p_value_roi_post_fee_le0"]
            fsum["variant"] = variant
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "roi_post_fee", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard",
                    "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in
                         ["result", "tol", "n_recomputed", "split", "comparisons", "blocks", "notes"]
                         if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.unlink(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind


def run_shadow_diag():
    try:
        MS = load_mod("maker_fill_simulator", MAKER_SIM)
        raw = pd.read_parquet(SHADOW_SIM)
        out = {"shadow_cache_rows": int(len(raw)), "maker_claim_allowed": False,
               "note": "shadow_sim.parquet dates < 15 and props-only: diagnostic only; 0 maker ROI/EDGE claim"}
        sh_all = MS.standardize_shadow_cache(SHADOW_SIM)
        sh = sh_all.copy()
        sh["slate_date"] = sh["slate_date"].astype(str)
        sh["gid"] = sh["gid"].astype(str)
        sh["side_l"] = sh["side"].astype(str).str.lower()
        for c in ["spread", "minutes_to_tip", "L_bid", "L_1c", "bid", "ask", "hit"]:
            sh[c] = pd.to_numeric(sh[c], errors="coerce")
        sh = sh[(sh["sport"] == "NBA") & (sh["series"].isin(["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"])) &
                (sh["spread"] <= SPREAD_MAX + 1e-6) & (sh["minutes_to_tip"] > 0) &
                (sh["bid"] > 0) & (sh["ask"] > 0) & (sh["ask"] < 1)].copy()
        out["shadow_filtered_nba_rows"] = int(len(sh))
        out["shadow_dates"] = sorted(sh["slate_date"].dropna().unique().tolist())
        cells = {}
        for name, sub in [("YES_ALL_PROPS", sh[sh["side_l"] == "yes"]),
                          ("NO_ALL_PROPS", sh[sh["side_l"] == "no"]),
                          ("YES_PTS", sh[(sh["side_l"] == "yes") & (sh["series"] == "KXNBAPTS")]),
                          ("YES_REB", sh[(sh["side_l"] == "yes") & (sh["series"] == "KXNBAREB")])]:
            if len(sub) < 5:
                cells[name] = {"n": int(len(sub)), "insufficient": True}
                continue
            co = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                  "n_dates": int(sub["slate_date"].nunique())}
            try:
                st = MS.cell_stats(sub, "L_bid", "fill_bid", B=min(B_BOOT, 1000),
                                   seed=SEED + 8800, rate=MAKER, include_date=True)
                if st is not None:
                    pt = st["point"]
                    co["bid"] = {k: pt.get(k) for k in ["n", "n_fill", "fill_rate", "y_all", "y_fill",
                                                         "adverse_vs_all", "roi_fill_ceil"] if k in pt}
            except Exception as e:
                co["error"] = str(e)
            cells[name] = co
        out["cells"] = cells
        log(f"Shadow maker diagnostic: cache_rows={len(raw)}, filtered NBA rows={len(sh):,}, "
            f"dates={len(out['shadow_dates'])} (<15 diagnostic only, 0 maker claim)")
        return out
    except Exception as e:
        return {"error": str(e)}

# === PART 6 ===
def main():
    results = {
        "study": STUDY, "generated_at": datetime.utcnow().isoformat() + "Z",
        "objective": "NBA same-game correlated script copula (Student-t / Clayton / Gumbel) on F1/F2/F3 "
                     "vs B1_market_close and Kalshi mid, and H29 RFQ real-ask cuts.",
        "config": {
            "folds": FOLDS, "cells": CELLS, "formal_models": FORMAL_MODELS,
            "scripts": SCRIPTS, "bootstrap_B": B_BOOT, "taker_fee": TAKER, "maker_fee": MAKER,
            "spread_max": SPREAD_MAX, "rfq_cut_per_extra_leg": RFQ_CUT,
            "alt_team_total_offset": ALT_TEAM, "alt_game_total_offset": ALT_GAME,
            "nov_excl": sorted(NOV_EXCL), "min_cell_n": MIN_CELL_N, "min_roi_n": MIN_ROI_N,
            "baseline_hist": "B1_market_close = real-vig consensus_main fair for prop legs + "
                             "closing-line-implied Student-t(df=4) probabilities for game legs",
            "baseline_f3": "Kalshi mid (bid+ask)/2 product marginals",
            "roi_f3": "H29 RFQ combo_ask = prod(real yes/no ask) * 1.0854^(n_legs-1), clipped [0.01,0.98], "
                      "+ exact ceil taker fee(0.07*p*(1-p)*100)/100",
        },
        "limitations_known": [
            "KXNBATEAMTOTAL has zero quote_time_log rows; F3 team-total alt-OVER real asks are unavailable.",
            "Historical F1/F2 Kalshi mid unavailable (quote_time_log starts Dec-2026).",
            "F3 B1_market_close unavailable (no historical real-vig game/team-total closes for Dec-2026; "
            "fs_parlay_forward_legs kalshi_ask is synthetic fair==ask and banned).",
        ],
    }
    hist = load_hist_data()
    f3 = build_f3_data()
    results["coverage"] = f3["coverage"]
    results["audit"] = {"historical": hist["audit"], "f3": f3["audit"]}
    h_gids = set(hist["games"]["gid"].astype(str).unique())
    f3_gids = set(f3["games"]["gid"].astype(str).unique())
    g_overlap = {"f3_vs_hist": int(len(h_gids & f3_gids))}
    for fn, fold in zip(["F1", "F2"], FOLDS[:2]):
        tr = set(hist["games"].loc[hist["games"]["season"].isin(fold["train"]), "gid"].astype(str))
        te = set(hist["games"].loc[hist["games"]["season"] == fold["test"], "gid"].astype(str))
        g_overlap[f"{fn}_train_vs_test"] = int(len(tr & te))
    results["audit"]["gid_overlap"] = g_overlap
    coverage_gate = bool(f3["coverage"].get("full_f3_coverage_gate", False))
    results["coverage_gate"] = coverage_gate
    formal, prob_store, copula_store, pooled_store = [], {}, {}, {}
    roi_store, f3_model_store, fold_info, f3_script_counts = {}, {}, {}, {}
    for fi, fold in enumerate(FOLDS):
        fn = fold["name"]
        bl = fit_closing_baselines(hist["games"], fold["train"])
        train_games = hist["games"][hist["games"]["season"].isin(fold["train"])]
        threshold = float(np.nanmedian(train_games["total_line"].to_numpy(float)))
        hleg, _ = build_hist_legpan(hist["games"], hist["star"], hist["big"], bl)
        f3_in = f3["legpan"] if fn == "F3" else None
        hleg, f3_pred, leg_meta = fit_leg_models(hleg, fold, f3_in)
        fold_info[fn] = {"threshold_total": threshold, "closing_baseline": bl, "leg_models": leg_meta,
                         "train_seasons": fold["train"], "test": fold["test"]}
        hist_scripts = {s: assemble_script(hleg, s, threshold) for s in SCRIPTS}
        if fn in ("F1", "F2"):
            for si, s in enumerate(SCRIPTS):
                allrows = hist_scripts[s]
                if len(allrows) == 0:
                    continue
                train_rows = allrows[allrows["season"].isin(fold["train"])].copy()
                test_rows = allrows[allrows["season"] == fold["test"]].copy()
                if len(test_rows) == 0:
                    continue
                for ci, cell in enumerate(CELLS):
                    evaluate_script_cell(fn, s, cell, train_rows, test_rows, "B1_market_close",
                                         formal, prob_store, copula_store, pooled_store, roi_store,
                                         f3_model_store, seed_base=SEED + fi * 100000 + si * 1000 + ci * 100)
        else:
            desc = f3["desc_tt"].copy()
            if len(desc):
                desc["regime"] = np.where(pd.to_numeric(desc["total_line"], errors="coerce") >= threshold,
                                          "SHOOTOUT", "SLOW_GRIND")
                dd = {"threshold": threshold,
                      "note": "KXNBATEAMTOTAL quotes absent; outcome-only descriptive joint rates (no Kalshi mid/ask, no ROI claim)"}
                for cell in ["ALL", "SHOOTOUT", "SLOW_GRIND"]:
                    sub = desc if cell == "ALL" else desc[desc["regime"] == cell]
                    dd[cell] = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                                "n_dates": int(sub["date"].nunique()),
                                "hit_rate_all_legs": float(sub["y_joint"].mean()) if len(sub) else None,
                                "y_tt_mean": float(sub["y_tt"].mean()) if len(sub) else None,
                                "y_star_mean": float(sub["y_star"].mean()) if len(sub) else None}
                results["f3_team_total_descriptive"] = dd
            f3_scripts = {}
            for s in SCRIPTS:
                if s == "S1_TT":
                    continue
                rows = assemble_script(f3_pred, s, threshold)
                if len(rows) == 0:
                    continue
                k = len(SCRIPTS[s]["legs"])
                rows = rows.dropna(subset=[f"ask_{j}" for j in range(k)]).reset_index(drop=True)
                if len(rows):
                    f3_scripts[s] = rows
                    f3_script_counts[s] = {"n": int(len(rows)), "games": int(rows["gid"].nunique()),
                                           "dates": int(rows["date"].nunique()),
                                           "hit_rate": float(rows["y_joint"].mean())}
            results["f3_script_counts"] = f3_script_counts
            for si, (s, test_rows) in enumerate(f3_scripts.items()):
                train_rows = hist_scripts.get(s, pd.DataFrame())
                if len(train_rows) == 0:
                    continue
                for ci, cell in enumerate(CELLS):
                    evaluate_script_cell("F3", s, cell, train_rows, test_rows, "Kalshi_mid",
                                         formal, prob_store, copula_store, pooled_store, roi_store,
                                         f3_model_store, seed_base=SEED + fi * 100000 + si * 1000 + ci * 100)
    log(f"Evaluations complete: formal={len(formal)}, f3_model_store scripts={list(f3_model_store.keys())}")
    results["fold_info"] = fold_info
    results["prob"] = prob_store
    results["copula_params"] = copula_store
    results["roi"] = roi_store
    # multiplicity
    pvals = [r.get("p_raw") for r in formal]
    qbh = F550.bh_adjust(pvals)
    qho = F550.holm_adjust(pvals)
    for r, qb, qh in zip(formal, qbh, qho):
        r["q_bh"] = None if (qb is None or not np.isfinite(qb)) else float(qb)
        r["q_holm"] = None if (qh is None or not np.isfinite(qh)) else float(qh)
    results["formal_tests"] = formal
    results["n_formal_tests"] = len(formal)
    results["multiplicity"] = {
        "n_tests": len(formal),
        "bh_le_005": int(sum(1 for r in formal if r.get("q_bh") is not None and r["q_bh"] <= 0.05)),
        "holm_le_005": int(sum(1 for r in formal if r.get("q_holm") is not None and r["q_holm"] <= 0.05)),
    }
    # winner by pooled F1/F2 ALL-cell log-loss
    winner_scores = {}
    for m in FORMAL_MODELS:
        arrs = pooled_store.get(m, [])
        if arrs:
            y = np.concatenate([a[0] for a in arrs])
            p = np.clip(np.concatenate([a[1] for a in arrs]), 1e-6, 1 - 1e-6)
            winner_scores[m] = {"n": int(len(y)),
                                "logloss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
                                "brier": float(np.mean((p - y) ** 2))}
        else:
            winner_scores[m] = {"n": 0, "logloss": None, "brier": None}
    valid_w = [(v["logloss"], k) for k, v in winner_scores.items() if v["logloss"] is not None]
    winner = min(valid_w)[1] if valid_w else "T_B1"
    results["winner_selection"] = {"winner": winner, "pooled_f1_f2_all_scripts_all_cell": winner_scores}
    results["winner"] = winner

    def find_formal(fold, script, cell, model, baseline, metric, arm=None):
        for r in formal:
            if (r.get("fold") == fold and r.get("script") == script and r.get("cell") == cell and
                    r.get("model") == model and r.get("baseline") == baseline and r.get("metric") == metric):
                if arm is None or r.get("arm") == arm:
                    return r
        return None

    def prob_pass(r):
        if r is None or r.get("metric") not in ("d_brier", "d_ll"):
            return False
        if r.get("delta") is None or not (r["delta"] < 0):
            return False
        cg = r.get("ci_gid") or [None, None]
        cd = r.get("ci_date") or [None, None]
        if cg[1] is None or cd[1] is None:
            return False
        return bool(cg[1] < 0 and cd[1] < 0 and r.get("q_bh") is not None and r["q_bh"] <= 0.05)

    def roi_pass(r, need_dates=False):
        if r is None or r.get("metric") != "roi":
            return False
        if r.get("delta") is None or not (r["delta"] > 0):
            return False
        cg = r.get("ci_gid") or [None, None]
        cd = r.get("ci_date") or [None, None]
        if cg[0] is None or cd[0] is None:
            return False
        ok = bool(cg[0] > 0 and cd[0] > 0 and r.get("q_bh") is not None and r["q_bh"] <= 0.05)
        if need_dates:
            ok = ok and int(r.get("n_dates") or 0) >= 15
        return ok

    hist_prob_passes, f3_prob_passes, f3_roi_passes, f3_roi_passes_nodate = [], [], [], []
    for r in formal:
        if r.get("family") == "JOINT_PROB" and prob_pass(r):
            rec = {"id": r["id"], "fold": r["fold"], "script": r["script"], "cell": r["cell"],
                   "model": r["model"], "baseline": r["baseline"], "metric": r["metric"],
                   "delta": r["delta"], "ci_gid": r["ci_gid"], "ci_date": r["ci_date"],
                   "q_bh": r["q_bh"]}
            if r["fold"] in ("F1", "F2") and r["baseline"] == "B1_market_close":
                hist_prob_passes.append(rec)
            if r["fold"] == "F3" and r["baseline"] == "Kalshi_mid":
                f3_prob_passes.append(rec)
        if r.get("family") == "F3_ROI" and r.get("metric") == "roi":
            if roi_pass(r, need_dates=False):
                rec = {"id": r["id"], "script": r["script"], "cell": r["cell"], "model": r["model"],
                       "arm": r["arm"], "delta": r["delta"], "ci_gid": r["ci_gid"],
                       "ci_date": r["ci_date"], "n_dates": r["n_dates"], "q_bh": r["q_bh"]}
                f3_roi_passes_nodate.append(rec)
                if roi_pass(r, need_dates=True):
                    f3_roi_passes.append(rec)
    results["feasible_passes"] = {
        "hist_prob_B1_f1_f2": hist_prob_passes,
        "f3_prob_Kalshi_mid": f3_prob_passes,
        "f3_roi_real_ask_15plus": f3_roi_passes,
        "f3_roi_real_ask_any_dates": f3_roi_passes_nodate,
    }
    baseline_avail = {
        "F1_F2_Kalshi_mid": False, "F3_B1_market_close": False,
        "F3_KXNBATEAMTOTAL_real_asks": bool(f3["audit"].get("teamtotal_series_present", False)),
        "strict_dual_baseline_gate_possible": False,
        "note": "Strict EDGE/DEPLOYABLE_FIX requires BOTH B1_market_close and Kalshi mid OOS on F1/F2 "
                "and F3; historical Kalshi mid (starts Dec-2026) and F3 B1_market_close/team-total asks "
                "are not available locally. Single-baseline feasible passes are reported separately.",
    }
    EDGE = False
    DEPLOYABLE_FIX = False
    verdict = "NO EDGE"
    results["baseline_availability"] = baseline_avail
    results["gates"] = {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "coverage_gate": coverage_gate,
        "strict_dual_baseline_gate": False,
        "feasible_hist_prob_pass_n": len(hist_prob_passes),
        "feasible_f3_prob_pass_n": len(f3_prob_passes),
        "feasible_f3_roi_pass_n": len(f3_roi_passes),
        "feasible_f3_roi_pass_nodate_n": len(f3_roi_passes_nodate),
    }
    # frozen eval on primary F3 feasible script
    primary_script = None
    for cand in ["S2_3L", "S2_ML_UND", "S2_ML_REB", "S2_UND_REB", "S1_GT"]:
        if cand in f3_model_store and len(f3_model_store[cand]) >= 50:
            primary_script = cand
            break
    if primary_script is None and f3_model_store:
        primary_script = max(f3_model_store, key=lambda s: len(f3_model_store[s]))
    if primary_script is not None:
        dfp = f3_model_store[primary_script]
        fe, blind = run_frozen_eval(dfp, dfp[f"p_{winner}"].to_numpy(float),
                                    f"F3:{primary_script}:ALL:winner={winner}")
    else:
        fe, blind = {"error": "no_f3_panel"}, None
    results["primary_f3_panel"] = primary_script
    results["frozen_eval"] = fe
    results["blind_recompute"] = blind
    results["shadow_diag"] = run_shadow_diag()
    write_outputs(results, hist, f3)
    print(json.dumps(safe_json({
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": coverage_gate, "n_formal_tests": len(formal),
        "bh_le_005": results["multiplicity"]["bh_le_005"],
        "holm_le_005": results["multiplicity"]["holm_le_005"],
        "winner": winner, "winner_logloss": winner_scores.get(winner, {}).get("logloss"),
        "feasible_hist_prob_pass_n": len(hist_prob_passes),
        "feasible_f3_prob_pass_n": len(f3_prob_passes),
        "feasible_f3_roi_pass_n": len(f3_roi_passes),
        "feasible_f3_roi_pass_nodate_n": len(f3_roi_passes_nodate),
        "f3_script_counts": f3_script_counts,
        "f3_team_total_descriptive": results.get("f3_team_total_descriptive"),
        "primary_f3_panel": primary_script,
        "frozen_eval": {k: fe.get(k) for k in ["preds_rows", "variant", "metrics", "error"] if k in fe},
        "blind_recompute": blind.get("result") if isinstance(blind, dict) else None,
        "shadow_diag": {k: results["shadow_diag"].get(k) for k in ["shadow_cache_rows", "shadow_filtered_nba_rows", "shadow_dates", "error"] if k in results["shadow_diag"]},
    }), indent=2))

# === PART 7 ===
def write_outputs(results, hist, f3):
    results["artifacts"] = {"script": str(Path(__file__)), "report": str(OUT_MD), "metrics": str(OUT_JSON),
                            "master_findings": str(MASTER)}
    json.dump(safe_json(results), open(OUT_JSON, "w", encoding="utf-8"), indent=2)
    L = []
    L.append(f"# {STUDY}: NBA Same-Game Correlated Script Copula vs H29 RFQ")
    L.append("")
    L.append(f"Generated: {results['generated_at']} | Verdict: **{results['gates']['verdict']}** "
             f"(EDGE={results['gates']['EDGE']}, DEPLOYABLE_FIX={results['gates']['DEPLOYABLE_FIX']})")
    L.append("")
    L.append("## Scripts and hypotheses")
    L.append("- `S1_TT`: Team-Total Alt-OVER (favorite team, +4.5 above implied closing team total) + Primary-Scorer PTS YES (favorite team top main-line scorer).")
    L.append("- `S1_GT`: Game-Total Alt-OVER proxy (+4.0 above total; F3 uses nearest Kalshi ladder rung to main+4) + Primary-Scorer PTS YES.")
    L.append("- `S2_3L`: Favorite-ML + Under + Big-REB (favorite team frontcourt rebounder main line); plus pairwise sub-cells `S2_ML_UND`, `S2_ML_REB`, `S2_UND_REB`.")
    L.append("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 Dec-2026 real Kalshi asks (17 ET slate dates, 109 games quoted, 104 box-matched).")
    L.append("- Models: `CLA_B1`, `GUM_B1`, `T_B1` (Clayton/Gumbel/Student-t copulas anchored to baseline marginals), `RES_INDEP` (marginal residual logistic product), `RES_T` / `CRE_T` (residual + copula with base / creative `t2735u` feature sets).")
    L.append("")
    cov = results.get("coverage", {})
    ha = results.get("audit", {}).get("historical", {})
    fa = results.get("audit", {}).get("f3", {})
    la = ha.get("leg_audit", {})
    L.append("## Coverage and guardrail audit")
    L.append(f"- Historical games: {ha.get('games')} ({ha.get('games_by_season')}); star legs={ha.get('star_team_games')}, big-reb legs={ha.get('big_reb_team_games')}; 1,297 base gids before Nov 28-29/spread-zero exclusions.")
    L.append(f"- Real-vig audit: consensus_main YES main rows={la.get('consensus_main_yes_main_rows')}; fair==ask rate={la.get('consensus_fair_eq_ask_rate')}; translated_main_fair rows audited={la.get('translated_main_fair_rows')} (fair==ask={la.get('translated_fair_eq_ask_rate')}), used={la.get('translated_rows_used')}; base unmatched={la.get('base_unmatched_consensus')}; max |fair-nv_over|={la.get('max_abs_fair_minus_nv_over')}.")
    L.append(f"- F3 global: quote rows={cov.get('quote_total_rows')}, results settled yes/no={cov.get('results_settled_tickers')}, Dec ET dates={cov.get('settled_et_dates_dec')}, valid ticker-sides={cov.get('settled_valid_ticker_sides_dec')}, full gate={results.get('coverage_gate')}.")
    L.append(f"- F3 NBA local: entries={fa.get('entries')} over {fa.get('entry_et_dates')} ET dates; box-matched games={fa.get('f3_games_box_matched')} over {fa.get('f3_game_dates')} ET dates; props settled={fa.get('prop_entries_settled')}, main={fa.get('prop_main_entries')}, unmatched={fa.get('prop_main_unmatched_box')}, DNP={fa.get('prop_main_dnp')}.")
    L.append(f"- F3 legs: {fa.get('f3_legpan_by_type')}; KXNBATEAMTOTAL quote rows={fa.get('teamtotal_quote_rows')} (present={fa.get('teamtotal_series_present')}); descriptive S1_TT rows={fa.get('f3_desc_tt_rows')}.")
    L.append("- ET slate dates converted from UTC via America/New_York; Nov 28-29 excluded; DNP excluded; exact ceil taker fees; RFQ cut 1.0854 per extra leg; B=2000 gid/ET-date clustered bootstrap; BH/Holm across all formal tests.")
    L.append("")
    L.append("## Regime thresholds (train-fold median closing total)")
    for fn in ["F1", "F2", "F3"]:
        fi = results.get("fold_info", {}).get(fn, {})
        L.append(f"- {fn}: threshold={fmt(fi.get('threshold_total'), 1)}; train={fi.get('train_seasons')}; test={fi.get('test')}")
    L.append("")
    L.append("## OOS F1/F2 joint calibration vs B1_market_close (real-vig props + closing-line-implied game legs)")
    L.append("| fold | script | cell | n | hit | mean_mkt | lift | d_brier T_B1 | d_brier RES_T | d_brier CRE_T |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for fn in ["F1", "F2"]:
        for s in SCRIPTS:
            for cell in CELLS:
                ev = results.get("prob", {}).get(fn, {}).get(s, {}).get(cell)
                if not ev or ev.get("insufficient"):
                    continue
                mm = ev.get("models", {})
                row = [fn, s, cell, str(ev.get("n")), fmt(ev.get("hit_rate")), fmt(ev.get("mean_p_market")),
                       fmt(ev.get("corr_lift")), fmt(mm.get("T_B1", {}).get("d_brier")),
                       fmt(mm.get("RES_T", {}).get("d_brier")), fmt(mm.get("CRE_T", {}).get("d_brier"))]
                L.append("| " + " | ".join(row) + " |")
    L.append("")
    L.append("## F3 Dec-2026 real Kalshi asks: calibration, RFQ tax, and ROI")
    roi_q = {(r.get("script"), r.get("cell"), r.get("model"), r.get("arm")): r
             for r in results.get("formal_tests", []) if r.get("family") == "F3_ROI"}
    L.append("| script | cell | n | dates | hit | mean_mkt | lift | mean_combo_ask | ask/mid | winner | RFQ_ALL ROI | RFQ_ALL CI_date | RFQ_ALL p_le0 | RFQ_ALL q_bh | MODEL_EDGE n | MODEL_EDGE ROI | MODEL_EDGE p_le0 | MODEL_EDGE q_bh |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|")
    win = results.get("winner")
    for s in SCRIPTS:
        if s == "S1_TT":
            continue
        for cell in CELLS:
            ev = results.get("prob", {}).get("F3", {}).get(s, {}).get(cell)
            rstore = results.get("roi", {}).get("F3", {}).get(s, {}).get(cell)
            if not rstore:
                continue
            meta = rstore.get("meta", {})
            rm = rstore.get("models", {}).get(win, {})
            rall = rm.get("RFQ_ALL", {})
            redge = rm.get("RFQ_MODEL_EDGE", {})
            ask_mid = (meta.get("mean_combo_ask") / meta.get("mean_p_market")) if meta.get("mean_p_market") else None
            f_all = roi_q.get((s, cell, win, "RFQ_ALL"), {})
            f_ed = roi_q.get((s, cell, win, "RFQ_MODEL_EDGE"), {})
            row = [s, cell, str(meta.get("n")), str(meta.get("n_dates")), fmt(meta.get("hit_rate")),
                   fmt(meta.get("mean_p_market")),
                   fmt((meta.get("hit_rate") - meta.get("mean_p_market")) if meta else None),
                   fmt(meta.get("mean_combo_ask")), fmt(ask_mid), win,
                   fmt(rall.get("roi")), fmt_ci(rall.get("ci_date")), fmt((rall or {}).get("p_le0_cons")),
                   fmt(f_all.get("q_bh")),
                   str(redge.get("n")), fmt(redge.get("roi")), fmt(redge.get("p_le0_cons")),
                   fmt(f_ed.get("q_bh"))]
            L.append("| " + " | ".join(row) + " |")
    L.append("")
    dd = results.get("f3_team_total_descriptive")
    if dd:
        L.append("## F3 Team-Total Alt-OVER descriptive (no KXNBATEAMTOTAL quotes; no ROI claim)")
        L.append(f"- {dd.get('note')}")
        for cell in ["ALL", "SHOOTOUT", "SLOW_GRIND"]:
            x = dd.get(cell, {})
            L.append(f"- {cell}: n={x.get('n')}, games={x.get('n_games')}, dates={x.get('n_dates')}, "
                     f"joint hit={fmt(x.get('hit_rate_all_legs'))}, TT alt hit={fmt(x.get('y_tt_mean'))}, star pts hit={fmt(x.get('y_star_mean'))}")
        L.append("")
    fi = results.get("fold_info", {})
    L.append("## Creative t2735u feature test and marginal residual models")
    L.append("- Creative features: pace_x_total, shootout_x_spread, rest_x_spread, blowout_x_total, b2b_x_total, rest_adv_x_total, line_ratio, prior_min_x_line; tested WF via `CRE_T` vs `RES_T` in every formal cell above.")
    for fn in ["F2", "F3"]:
        lm = fi.get(fn, {}).get("leg_models", {})
        if lm:
            L.append(f"- {fn} leg residual fit sizes: " + ", ".join(f"{k}:n={v.get('n_train')}" for k, v in lm.items()))
            for lt in ["primary_scorer_pts_yes", "big_reb_yes", "team_total_alt_over", "game_total_alt_over"]:
                co = lm.get(lt, {}).get("cre_coef", {})
                if co:
                    top = sorted(co.items(), key=lambda kv: abs(kv[1]), reverse=True)[:3]
                    L.append(f"- {fn} {lt} top |creative coef|: " + ", ".join(f"{k}={fmt(v,3)}" for k, v in top))
    L.append("")
    L.append("## Gates, multiplicity, verification")
    L.append(f"- Formal tests={results.get('n_formal_tests')}; BH q<=0.05={results['multiplicity']['bh_le_005']}; Holm q<=0.05={results['multiplicity']['holm_le_005']}.")
    L.append(f"- Winner by pooled F1/F2 ALL-cell log-loss: `{win}` (scores: " + ", ".join(f"{k}={fmt(v.get('logloss'))}" for k, v in results.get('winner_selection', {}).get('pooled_f1_f2_all_scripts_all_cell', {}).items()) + ").")
    fp = results.get("feasible_passes", {})
    L.append(f"- Single-baseline feasible passes: hist B1={len(fp.get('hist_prob_B1_f1_f2', []))}, F3 Kalshi mid={len(fp.get('f3_prob_Kalshi_mid', []))}, F3 ROI (15+ dates)={len(fp.get('f3_roi_real_ask_15plus', []))}, F3 ROI (any dates)={len(fp.get('f3_roi_real_ask_any_dates', []))}.")
    L.append(f"- Baseline availability: {results.get('baseline_availability')}")
    L.append(f"- Strict gate: **{results['gates']['verdict']}**; EDGE=False, DEPLOYABLE_FIX=False because strict dual-baseline (BOTH B1_market_close and Kalshi mid on F1/F2/F3) is not estimable locally (historical Kalshi mid absent; F3 B1/team-total closes absent).")
    fe = results.get("frozen_eval", {})
    L.append(f"- Frozen evaluator primary panel={results.get('primary_f3_panel')}: rows={fe.get('preds_rows')}, metrics={fe.get('metrics')}, error={fe.get('error')}; blind_recompute={results.get('blind_recompute', {}).get('result') if isinstance(results.get('blind_recompute'), dict) else None}.")
    sh = results.get("shadow_diag", {})
    L.append(f"- Maker diagnostic: cache_rows={sh.get('shadow_cache_rows')}, filtered NBA rows={sh.get('shadow_filtered_nba_rows')}, dates={len(sh.get('shadow_dates', []))}, maker_claim_allowed={sh.get('maker_claim_allowed')}; {sh.get('note')}.")
    L.append("")
    L.append("## Artifacts and hard limits")
    L.append(f"- Script `{stem_name()}`, report `{OUT_MD.name}`, metrics `{OUT_JSON.name}`, 5-line append to `MASTER_FINDINGS.md`.")
    L.append("- Research only; zero live wiring/bets/API/secrets/SQLite writes/git push; temp prediction dumps deleted after frozen evaluator; no existing tracked report overwritten.")
    L.append("")
    open(OUT_MD, "w", encoding="utf-8").write("\n".join(L) + "\n")
    # 5-line MASTER_FINDINGS append (append-only; never truncate/overwrite)
    try:
        date_s = datetime.utcnow().strftime("%Y-%m-%d")
        marker = f"## FBQ-598 verified summary ({date_s})"
        txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
        if marker not in txt:
            fp = results.get("feasible_passes", {})
            lines = [
                f"1. **FBQ-598 NBA same-game correlated script copula (S1_TT Team-Total Alt-OVER + Primary-Scorer PTS YES; S1_GT Game-Total Alt-OVER proxy; S2 Favorite-ML + Under + Big-REB): verdict={results['gates']['verdict']}** (EDGE=False, DEPLOYABLE_FIX=False; formal={results.get('n_formal_tests')}, BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}; B=2000 gid/ET-date clustered).",
                f"2. **Data/coverage:** hist games={ha.get('games')} (star={ha.get('star_team_games')}, big-reb={ha.get('big_reb_team_games')}), real-vig consensus_main fair==ask={la.get('consensus_fair_eq_ask_rate')}, translated_main_fair used=0 audited={la.get('translated_main_fair_rows')}; F3 quote_time_log+results global ET dates={cov.get('settled_et_dates_dec')}, valid ticker-sides={cov.get('settled_valid_ticker_sides_dec')}, coverage gate={results.get('coverage_gate')}; F3 NBA box-matched games={fa.get('f3_games_box_matched')}/{fa.get('f3_game_dates')} ET dates, props settled={fa.get('prop_entries_settled')} main={fa.get('prop_main_entries')}, DNP={fa.get('prop_main_dnp')}; KXNBATEAMTOTAL quote rows={fa.get('teamtotal_quote_rows')}.",
                f"3. **F1/F2 OOS vs B1_market_close:** feasible single-baseline prob passes={len(fp.get('hist_prob_B1_f1_f2', []))}; winner={win} pooled F1/F2 ALL-cell logloss={fmt(results.get('winner_selection', {}).get('pooled_f1_f2_all_scripts_all_cell', {}).get(win, {}).get('logloss'))}; historical Kalshi mid unavailable -> strict dual-baseline gate=False.",
                f"4. **F3 Dec-2026 real Kalshi asks + H29 RFQ:** feasible prob passes vs Kalshi mid={len(fp.get('f3_prob_Kalshi_mid', []))}; feasible ROI passes (15+ dates)={len(fp.get('f3_roi_real_ask_15plus', []))} (any dates={len(fp.get('f3_roi_real_ask_any_dates', []))}); script counts={results.get('f3_script_counts')}; S1_TT descriptive hit={fa.get('f3_desc_tt_hit_rate')} (no Kalshi mid/ask); frozen_eval primary={results.get('primary_f3_panel')} n={(results.get('frozen_eval') or {}).get('preds_rows')} roi={(results.get('frozen_eval') or {}).get('metrics', {}).get('roi_post_fee')} blind={results.get('blind_recompute', {}).get('result') if isinstance(results.get('blind_recompute'), dict) else None}.",
                f"5. **Artifacts/guardrails:** `{stem_name()}.py/.json/.md` + this 5-line append; ET slate_date from UTC->America/New_York, Nov 28-29 excluded, DNP excluded, real-vig consensus_main + real Kalshi YES/NO asks only, exact ceil fees + RFQ cut 1.0854, temp prediction dumps deleted; maker_fill_simulator.py diagnostic on shadow_sim.parquet rows={(sh.get('shadow_cache_rows'))} dates={len(sh.get('shadow_dates', []))} (<15, 0 maker claim); no SQLite opened/written, no live wiring/API/secrets/bets/git push.",
            ]
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n\n" + marker + "\n" + "\n".join(lines) + "\n")
            log("MASTER_FINDINGS.md 5-line summary appended")
        else:
            log("MASTER_FINDINGS.md marker already present; append skipped")
    except Exception as e:
        log(f"MASTER_FINDINGS append warning: {e}")


def stem_name():
    return STEM


if __name__ == "__main__":
    main()
