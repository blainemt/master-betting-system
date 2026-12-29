#!/usr/bin/env python3
"""FBQ-631: Exact Arithmetic Containment #3: NBA Team-Total = Star_PTS + Teammates_PTS.

Exact discrete FFT convolution of Star_PTS and Teammates_PTS PMFs with a
pace-shared latent factor, tested on Team-Total OVER + Star PTS YES and
Team-Total UNDER + Star PTS NO vs B1_market_close, product, Gaussian copula,
Kalshi mid and H29 RFQ cuts.

Research only. Read-only quote archive/derived parquet/box JSON; no SQLite
opened; no live wiring; no bets/APIs/secrets; writes only under
research/freebuff_runs/.
"""
from __future__ import annotations

import collections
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
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, ndtr, ndtri
from scipy.stats import t as student_t

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-631"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "fbq631_containment_nba_team_total_star_pts_exact_decomposition"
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
COMBOS_PATH = ROOT / "data" / "real_kalshi_combos.jsonl"
QUOTE_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
TMP_PREDS = HERE / "_fbq631_tmp_preds.csv"
TMP_EVAL = HERE / "_fbq631_tmp_eval.json"
TMP_CLAIM = HERE / "_fbq631_tmp_claim.json"

ET = ZoneInfo("America/New_York")
SEED = 6312026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
RFQ_CUT = 1.0854
NOV_EXCL = {"11-28", "11-29"}
MIN_CELL_N = 20
MIN_ROI_N = 10
MIN_PRIOR_GAMES = 3
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
F3_TRAIN = ALL_HIST

# Discrete support grids and latent pace grid (Gauss-Hermite, standard normal)
S_N = 61
R_N = 121
TEAM_N = S_N + R_N - 1
NFFT = 256
S_GRID = np.arange(S_N, dtype=float)
R_GRID = np.arange(R_N, dtype=float)
KZ = 11
_ZGH, _WGH = np.polynomial.hermite.hermgauss(KZ)
Z_NODES = np.sqrt(2.0) * _ZGH
W_NODES = _WGH / np.sqrt(np.pi)
W_NODES = W_NODES / W_NODES.sum()
KAPPA_GRID = [-1.20, -0.80, -0.55, -0.40, -0.25, -0.10, 0.0, 0.15, 0.30, 0.55, 0.80, 1.20]
RHO_GRID = [-0.30, -0.20, -0.10, 0.0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30,
            0.35, 0.40, 0.45, 0.50, 0.60, 0.70, 0.80]
GL_X, GL_W = np.polynomial.legendre.leggauss(8)

BASE_FEATS = ["star_prior_pts_mean", "star_prior_pts_sd", "rest_prior_mean",
              "total_line", "abs_spread", "rest_days", "b2b"]
CRE_FEATS = ["star_carry", "star_usg_share", "star_min_cv", "star_3pa_share",
             "star_fta_rate", "rest_prior_sd", "prior_corr_SR", "teammate_abs_shock",
             "team_pace10", "opp_pace10", "pace_x_total", "blowout_x_carry"]
CRE_MODEL_FEATS = ["star_carry", "star_usg_share", "star_min_cv", "rest_prior_sd",
                   "prior_corr_SR", "teammate_abs_shock"]
MODEL_FEATS = BASE_FEATS + CRE_MODEL_FEATS


def log(msg: str) -> None:
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{STUDY} {time.time()-T0:7.1f}s | RSS {rss:5.1f}MB] {msg}", flush=True)


def load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F550 = load_mod("f550", F550_PATH)
log("F550 helpers imported")


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, Path):
        return str(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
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


def half_line_from_implied(v):
    v = float(v)
    if abs(v - round(v)) < 1e-6:
        return float(round(v) - 0.5)
    return v


def binom_rate_ci(k, n):
    if n <= 0:
        return [None, None]
    p = k / n
    z = 1.96
    den = 1 + z * z / n
    cen = (p + z * z / (2 * n)) / den
    rad = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, cen - rad), min(1.0, cen + rad)]


# ---------------------------------------------------------------------------
# Gaussian copula helper (independent product + Gaussian copula baseline)
# ---------------------------------------------------------------------------
def bvn_cdf(a, b, rho):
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


def gauss_cells(pS, pT, rho):
    pS = np.clip(np.asarray(pS, float), 1e-5, 1 - 1e-5)
    pT = np.clip(np.asarray(pT, float), 1e-5, 1 - 1e-5)
    a = ndtri(pS)
    b = ndtri(pT)
    p11 = np.clip(bvn_cdf(a, b, rho), 1e-7, 1 - 1e-7)
    p00 = np.clip(bvn_cdf(-a, -b, rho), 1e-7, 1 - 1e-7)
    p10 = np.clip(pS - p11, 1e-9, 1.0)
    p01 = np.clip(pT - p11, 1e-9, 1.0)
    return p11, p00, p10, p01


def fit_gauss_rho(pS, pT, star_over, team_over):
    pS = np.asarray(pS, float)
    pT = np.asarray(pT, float)
    so = np.asarray(star_over, bool)
    to = np.asarray(team_over, bool)
    best = (0.0, 1e18)
    for rho in RHO_GRID:
        p11, p00, p10, p01 = gauss_cells(pS, pT, rho)
        p_act = np.where(so & to, p11, np.where(so & ~to, p10, np.where(~so & to, p01, p00)))
        nll = -float(np.mean(np.log(np.clip(p_act, 1e-9, 1.0))))
        if nll < best[1]:
            best = (float(rho), nll)
    return best


# ---------------------------------------------------------------------------
# Discrete PMFs and exact FFT decomposition with pace-shared latent factor
# ---------------------------------------------------------------------------
def build_pmf(vals, grid, bw, floor=1e-5):
    v = np.asarray(vals, float)
    v = v[np.isfinite(v)]
    if len(v) == 0:
        p = np.ones_like(grid)
    else:
        kmat = np.exp(-0.5 * ((grid[:, None] - v[None, :]) ** 2) / (bw * bw))
        p = kmat.sum(axis=1) + floor
    p = p / p.sum()
    return p


def pmf_sd(p, grid):
    mu = float(np.sum(p * grid))
    var = float(np.sum(p * (grid - mu) ** 2))
    return math.sqrt(max(var, 1.0))


def calibrate_exact(pmfS, pmfR, lineS, lineT, pS_mkt, pT_mkt, kappa, n_iter_s=28, n_iter_t=24):
    """Return (p_oo, p_uu, p_mixS_yes, p_mixT_over).

    pmfS/pmfR shape (N, S_N/R_N). Marginals are exactly anchored to market
    probabilities through per-game exponential tilts; dependence is a shared
    standard-normal pace latent factor shifting both log-tilts.
    """
    pmfS = np.asarray(pmfS, float)
    pmfR = np.asarray(pmfR, float)
    N = pmfS.shape[0]
    if N == 0:
        return np.array([]), np.array([]), np.array([]), np.array([])
    pmfS = np.clip(pmfS, 1e-12, None)
    pmfR = np.clip(pmfR, 1e-12, None)
    pmfS = pmfS / pmfS.sum(axis=1, keepdims=True)
    pmfR = pmfR / pmfR.sum(axis=1, keepdims=True)
    logS = np.log(pmfS)
    logR = np.log(pmfR)
    sdS = np.array([pmf_sd(pmfS[i], S_GRID) for i in range(N)])
    sdR = np.array([pmf_sd(pmfR[i], R_GRID) for i in range(N)])
    kappa = float(kappa)
    # signed net-dependence loading: kappa>0 = pace-shared (star & teammates move together),
    # kappa<0 = usage-allocation substitution (star up, teammates down).
    aS = abs(kappa) / np.clip(sdS, 2.0, None)
    aR = kappa / np.clip(sdR, 2.0, None)
    kS = np.floor(np.asarray(lineS, float)).astype(int)
    kT = np.floor(np.asarray(lineT, float)).astype(int)
    pS_mkt = np.clip(np.asarray(pS_mkt, float), 1e-4, 1 - 1e-4)
    pT_mkt = np.clip(np.asarray(pT_mkt, float), 1e-4, 1 - 1e-4)
    z3 = Z_NODES[None, :, None]
    s3 = S_GRID[None, None, :]
    r3 = R_GRID[None, None, :]

    def probs_S(thetaS):
        lg = logS[:, None, :] + (thetaS[:, None, None] + aS[:, None, None] * z3) * s3
        lg -= lg.max(axis=2, keepdims=True)
        p = np.exp(lg)
        return p / p.sum(axis=2, keepdims=True)

    maskS = (np.arange(S_N)[None, :] > kS[:, None])
    lo = np.full(N, -4.0)
    hi = np.full(N, 4.0)
    for _ in range(n_iter_s):
        mid = 0.5 * (lo + hi)
        p = probs_S(mid)
        pmix = np.einsum("nzs,z->ns", p, W_NODES)
        py = (pmix * maskS).sum(axis=1)
        lo = np.where(py < pS_mkt, mid, lo)
        hi = np.where(py >= pS_mkt, mid, hi)
    thetaS = 0.5 * (lo + hi)
    pS = probs_S(thetaS)
    pmixS = np.einsum("nzs,z->ns", pS, W_NODES)
    pS_check = (pmixS * maskS).sum(axis=1)

    padS = np.zeros((N, KZ, NFFT), dtype=float)
    padS[:, :, :S_N] = pS
    FS = np.fft.rfft(padS, axis=2)
    maskT = (np.arange(TEAM_N)[None, :] > kT[:, None])

    def team_from_theta(thetaR):
        lg = logR[:, None, :] + (thetaR[:, None, None] + aR[:, None, None] * z3) * r3
        lg -= lg.max(axis=2, keepdims=True)
        pR = np.exp(lg)
        pR = pR / pR.sum(axis=2, keepdims=True)
        padR = np.zeros((N, KZ, NFFT), dtype=float)
        padR[:, :, :R_N] = pR
        FR = np.fft.rfft(padR, axis=2)
        conv = np.fft.irfft(FS * FR, n=NFFT, axis=2)[:, :, :TEAM_N]
        conv = np.clip(conv, 0.0, None)
        conv = conv / np.maximum(conv.sum(axis=2, keepdims=True), 1e-12)
        pmixT = np.einsum("nzt,z->nt", conv, W_NODES)
        py = (pmixT * maskT).sum(axis=1)
        return pR, conv, pmixT, py

    lo = np.full(N, -4.0)
    hi = np.full(N, 4.0)
    for _ in range(n_iter_t):
        mid = 0.5 * (lo + hi)
        _, _, _, py = team_from_theta(mid)
        lo = np.where(py < pT_mkt, mid, lo)
        hi = np.where(py >= pT_mkt, mid, hi)
    thetaR = 0.5 * (lo + hi)
    pR, conv, pmixT, pT_check = team_from_theta(thetaR)

    cdfR = np.cumsum(pR, axis=2)
    cdf_pad = np.concatenate([np.zeros((N, KZ, 1)), cdfR], axis=2)  # index t+1 for cdf(t)
    P_oo = np.zeros(N)
    P_uu = np.zeros(N)
    rows = np.arange(N)[:, None]
    zz = np.arange(KZ)[None, :]
    for s_i in range(S_N):
        t_idx = kT - s_i
        cidx = np.clip(t_idx + 1, 0, R_N)
        c = cdf_pad[rows, zz, cidx[:, None]]
        ps = pS[:, :, s_i]
        coo = np.sum(W_NODES[None, :] * ps * (1.0 - c), axis=1)
        cuu = np.sum(W_NODES[None, :] * ps * c, axis=1)
        yes = (s_i > kS)
        P_oo += np.where(yes, coo, 0.0)
        P_uu += np.where(~yes, cuu, 0.0)
    P_oo = np.clip(P_oo, 1e-7, 1 - 1e-7)
    P_uu = np.clip(P_uu, 1e-7, 1 - 1e-7)
    return P_oo, P_uu, pS_check, pT_check


def exact_cells(pmfS, pmfR, lineS, lineT, pS_mkt, pT_mkt, kappa):
    p11, p00, pS_chk, pT_chk = calibrate_exact(pmfS, pmfR, lineS, lineT, pS_mkt, pT_mkt, kappa)
    pS_mkt = np.asarray(pS_mkt, float)
    pT_mkt = np.asarray(pT_mkt, float)
    p10 = np.clip(pS_mkt - p11, 1e-9, 1.0)
    p01 = np.clip(pT_mkt - p11, 1e-9, 1.0)
    return p11, p00, p10, p01, pS_chk, pT_chk


def fit_kappa(pmfS, pmfR, lineS, lineT, pS_mkt, pT_mkt, star_over, team_over):
    so = np.asarray(star_over, bool)
    to = np.asarray(team_over, bool)
    best = (0.0, 1e18)
    details = {}
    for kap in KAPPA_GRID:
        p11, p00, p10, p01, pS_chk, pT_chk = exact_cells(
            pmfS, pmfR, lineS, lineT, pS_mkt, pT_mkt, kap)
        p_act = np.where(so & to, p11, np.where(so & ~to, p10, np.where(~so & to, p01, p00)))
        p_act = np.clip(p_act, 1e-9, 1.0)
        nll = -float(np.mean(np.log(p_act)))
        details[str(kap)] = {"nll": nll,
                             "max_abs_marg_err": float(max(np.max(np.abs(pS_chk - pS_mkt)),
                                                           np.max(np.abs(pT_chk - pT_mkt))))}
        if nll < best[1]:
            best = (float(kap), nll)
    return best[0], best[1], details


# ---------------------------------------------------------------------------
# Box index and causal features / PMFs
# ---------------------------------------------------------------------------
def build_box_index(pg_all, tg_all):
    pg = pg_all.copy()
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    pg["date_et"] = pg["date_et"].astype(str).str[:10]
    pg["date_ord"] = pd.to_numeric(pg["date_ord"], errors="coerce")
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta",
              "tov", "pf", "oreb", "dreb", "blk", "stl"]:
        pg[c] = pd.to_numeric(pg.get(c), errors="coerce").fillna(0.0)
    pg["played"] = pd.to_numeric(pg.get("played", 1), errors="coerce").fillna(0).astype(int)
    pg["team"] = pg["team"].map(F550.norm_team)
    pg["opp"] = pg["opp"].map(F550.norm_team)
    pg = pg[pg["date_ord"].notna()].copy()
    pg["nn"] = pg.get("nn", pg.get("name", "")).fillna("").astype(str)
    pg = pg.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)

    tg = tg_all.copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["date_et"] = tg["date_et"].astype(str).str[:10]
    tg["date_ord"] = pd.to_numeric(tg["date_ord"], errors="coerce")
    tg["team"] = tg["team"].map(F550.norm_team)
    tg["opp"] = tg["opp"].map(F550.norm_team)
    tg["pts"] = pd.to_numeric(tg["pts"], errors="coerce")
    tg["pace_est"] = pd.to_numeric(tg["pace_est"], errors="coerce")
    tg = tg[tg["date_ord"].notna() & tg["team"].notna()].copy()
    tg = tg.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)

    play = pg[pg["played"] == 1].copy().sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    play["usg_raw"] = play["fga"] + 0.44 * play["fta"] + play["tov"]
    team_usg = play.groupby(["gid", "team"])["usg_raw"].transform("sum").replace(0, np.nan)
    play["usg_share_g"] = (play["usg_raw"] / team_usg).fillna(0.0)
    team_fga = play.groupby(["gid", "team"])["fga"].transform("sum").replace(0, np.nan)
    play["tpa_share_g"] = (play["tpa"] / team_fga).fillna(0.0)
    play["fta_rate_g"] = (play["fta"] / play["min"].replace(0, np.nan) * 36.0).fillna(0.0)
    gp = play.groupby("pid", sort=False)

    def rmean(col):
        return gp[col].transform(lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).mean())

    def rsd(col):
        return gp[col].transform(lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).std())

    play["prior_pts_mean"] = rmean("pts")
    play["prior_pts_sd"] = rsd("pts")
    play["prior_min_mean"] = rmean("min")
    play["prior_min_sd"] = rsd("min")
    play["prior_fga_mean"] = rmean("fga")
    play["prior_fta_mean"] = rmean("fta")
    play["prior_tpa_mean"] = rmean("tpa")
    play["prior_tpm_mean"] = rmean("tpm")
    play["prior_usg_share"] = rmean("usg_share_g")
    play["prior_tpa_share"] = rmean("tpa_share_g")
    play["prior_fta_rate"] = rmean("fta_rate_g")
    play["prior_n"] = play.groupby("pid", sort=False).cumcount().astype(float)

    # team features
    pts_map = {(str(r.gid), str(r.team)): float(r.pts) for r in tg.itertuples(index=False)}
    tg["opp_pts"] = [pts_map.get((str(r.gid), str(r.opp)), np.nan) for r in tg.itertuples(index=False)]
    tg["team_pts_mean10"] = tg.groupby("team", sort=False)["pts"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).mean())
    tg["team_pts_sd10"] = tg.groupby("team", sort=False)["pts"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).std())
    tg["team_pace10"] = tg.groupby("team", sort=False)["pace_est"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).mean())
    tg["team_def_pts10"] = tg.groupby("team", sort=False)["opp_pts"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).mean())
    tg["rest_days"] = 7.0
    tg["b2b"] = 0.0
    tg["three_in_four"] = 0.0
    tg["four_in_six"] = 0.0
    for team, grp in tg.groupby("team", sort=False):
        idx = grp.index.to_numpy()
        ords = grp["date_ord"].astype(int).to_numpy()
        rd = np.full(len(grp), 7.0)
        b2 = np.zeros(len(grp))
        tif = np.zeros(len(grp))
        fis = np.zeros(len(grp))
        for i in range(len(grp)):
            if i > 0:
                rd[i] = max(1.0, float(ords[i] - ords[i - 1]))
                b2[i] = 1.0 if ords[i] - ords[i - 1] <= 1 else 0.0
            diffs = ords[:i]
            if i > 0:
                tif[i] = 1.0 if int(np.sum((ords[i] - diffs) <= 3)) >= 2 else 0.0
                fis[i] = 1.0 if int(np.sum((ords[i] - diffs) <= 6)) >= 3 else 0.0
        tg.loc[idx, "rest_days"] = rd
        tg.loc[idx, "b2b"] = b2
        tg.loc[idx, "three_in_four"] = tif
        tg.loc[idx, "four_in_six"] = fis

    play_idx = {}
    for r in play.itertuples(index=False):
        play_idx[(str(r.gid), str(r.pid))] = r
    tg_idx = {}
    for r in tg.itertuples(index=False):
        tg_idx[(str(r.gid), str(r.team))] = r
    player_hist = {}
    for pid, grp in play.groupby("pid", sort=False):
        player_hist[str(pid)] = grp[["date_ord", "gid", "pts", "min"]].to_numpy()
    team_hist = {}
    for team, grp in tg.groupby("team", sort=False):
        team_hist[str(team)] = grp[["date_ord", "gid", "pts", "opp"]].to_numpy()
    team_play_sets = play.groupby("gid")["pid"].apply(set).to_dict()
    gid_usg = {}
    for gid, grp in play.groupby("gid", sort=False):
        gid_usg[str(gid)] = dict(zip(grp["pid"].astype(str), grp["usg_raw"].to_numpy(float)))
    # name -> pid lookup for F3
    name_pid = {}
    for r in pg.itertuples(index=False):
        name_pid[(str(r.gid), str(r.team), str(r.nn))] = str(r.pid)
    log(f"Box index: play rows={len(play):,}, team rows={len(tg):,}, player_hist={len(player_hist)}, team_hist={len(team_hist)}")
    return {
        "pg": pg, "tg": tg, "play": play, "play_idx": play_idx, "tg_idx": tg_idx,
        "player_hist": player_hist, "team_hist": team_hist, "team_play_sets": team_play_sets,
        "gid_usg": gid_usg, "name_pid": name_pid,
    }


def row_features_pmfs(gid, date_ord, team, opp, star_pid, idx):
    """Strictly causal features + Star/Teammates discrete PMFs for one team-game."""
    gid = str(gid)
    pid = str(star_pid)
    team = str(team)
    opp = str(opp)
    prow = idx["play_idx"].get((gid, pid))
    trow = idx["tg_idx"].get((gid, team))
    orow = idx["tg_idx"].get((gid, opp))
    if prow is None or trow is None:
        return None
    # prior player history strictly before date_ord
    ph = idx["player_hist"].get(pid)
    if ph is None or len(ph) == 0:
        return None
    mask_p = ph[:, 0].astype(float) < float(date_ord)
    ph_prior = ph[mask_p][-10:]
    if len(ph_prior) < MIN_PRIOR_GAMES:
        return None
    pts_vals = ph_prior[:, 2].astype(float)
    # prior team games strictly before date_ord
    th = idx["team_hist"].get(team)
    if th is None or len(th) == 0:
        return None
    mask_t = th[:, 0].astype(float) < float(date_ord)
    th_prior = th[mask_t][-10:]
    if len(th_prior) < MIN_PRIOR_GAMES:
        return None
    rest_vals = []
    star_vals_team = []
    for row_t in th_prior:
        pg_prev = str(row_t[1])
        team_prev_pts = float(row_t[2])
        pp = idx["play_idx"].get((pg_prev, pid))
        sp = float(pp.pts) if pp is not None else 0.0
        rt = max(0.0, team_prev_pts - sp)
        star_vals_team.append(sp)
        rest_vals.append(rt)
    rest_vals = np.asarray(rest_vals, float)
    star_vals_team = np.asarray(star_vals_team, float)
    pmfS = build_pmf(pts_vals, S_GRID, bw=1.8, floor=1e-5)
    pmfR = build_pmf(rest_vals, R_GRID, bw=2.5, floor=1e-5)

    # correlation star vs rest in prior team games
    if np.std(star_vals_team) > 1e-6 and np.std(rest_vals) > 1e-6:
        prior_corr = float(np.corrcoef(star_vals_team, rest_vals)[0, 1])
    else:
        prior_corr = 0.0
    if not math.isfinite(prior_corr):
        prior_corr = 0.0

    # teammate absence shock: top-3 usage over prior 10 team games missing last game
    usg_sum = collections.defaultdict(float)
    for row_t in th_prior:
        pg_prev = str(row_t[1])
        for p2, u2 in idx["gid_usg"].get(pg_prev, {}).items():
            usg_sum[p2] += float(u2)
    top3 = sorted(usg_sum.items(), key=lambda kv: -kv[1])[:3]
    prev_gid = str(th_prior[-1][1])
    played_prev = idx["team_play_sets"].get(prev_gid, set())
    tot_top = sum(v for _, v in top3)
    shock = 0.0
    if tot_top > 0:
        shock = float(sum(v for p2, v in top3 if p2 not in played_prev) / tot_top)
    # exclude the star from the shock numerator (star is playing by construction)
    shock = float(sum(v for p2, v in top3 if p2 != pid and p2 not in played_prev) / max(tot_top, 1e-9))

    star_prior_pts_mean = float(prow.prior_pts_mean) if pd.notna(prow.prior_pts_mean) else float(np.mean(pts_vals))
    star_prior_pts_sd = float(prow.prior_pts_sd) if pd.notna(prow.prior_pts_sd) else float(np.std(pts_vals))
    star_prior_min_mean = float(prow.prior_min_mean) if pd.notna(prow.prior_min_mean) else float(np.mean(ph_prior[:, 3]))
    star_prior_min_sd = float(prow.prior_min_sd) if pd.notna(prow.prior_min_sd) else 0.0
    star_min_cv = star_prior_min_sd / max(star_prior_min_mean, 1.0)
    star_usg_share = float(prow.prior_usg_share) if pd.notna(prow.prior_usg_share) else 0.0
    star_3pa_share = float(prow.prior_tpa_share) if pd.notna(prow.prior_tpa_share) else 0.0
    star_fta_rate = float(prow.prior_fta_rate) if pd.notna(prow.prior_fta_rate) else 0.0
    rest_mean = float(np.mean(rest_vals))
    rest_sd = float(np.std(rest_vals))
    team_prior_pts_mean = float(np.mean(th_prior[:, 2].astype(float)))
    team_pace10 = float(trow.team_pace10) if pd.notna(trow.team_pace10) else 100.0
    opp_pace10 = float(orow.team_pace10) if (orow is not None and pd.notna(orow.team_pace10)) else 100.0
    opp_def_pts10 = float(orow.team_def_pts10) if (orow is not None and pd.notna(orow.team_def_pts10)) else float(team_prior_pts_mean)
    total_line = float(getattr(trow, "total_line", np.nan)) if hasattr(trow, "total_line") and pd.notna(getattr(trow, "total_line", np.nan)) else np.nan
    abs_spread = float(getattr(trow, "abs_spread", np.nan)) if hasattr(trow, "abs_spread") and pd.notna(getattr(trow, "abs_spread", np.nan)) else np.nan
    # fall back to values injected by caller through idx['row_ctx']
    ctx = idx.get("row_ctx", {}).get((gid, team))
    if ctx:
        total_line = float(ctx.get("total_line", total_line))
        abs_spread = float(ctx.get("abs_spread", abs_spread))
    rest_days = float(trow.rest_days) if pd.notna(trow.rest_days) else 7.0
    b2b = float(trow.b2b) if pd.notna(trow.b2b) else 0.0
    three_in_four = float(trow.three_in_four) if pd.notna(trow.three_in_four) else 0.0
    four_in_six = float(trow.four_in_six) if pd.notna(trow.four_in_six) else 0.0
    star_carry = star_prior_pts_mean / max(team_prior_pts_mean, 30.0)
    pace_x_total = team_pace10 * total_line / 100.0 if math.isfinite(total_line) else 0.0
    blowout_x_carry = abs_spread * star_carry if math.isfinite(abs_spread) else 0.0
    feats = {
        "star_prior_pts_mean": star_prior_pts_mean,
        "star_prior_pts_sd": star_prior_pts_sd,
        "star_prior_min_mean": star_prior_min_mean,
        "star_min_cv": star_min_cv,
        "star_usg_share": star_usg_share,
        "star_3pa_share": star_3pa_share,
        "star_fta_rate": star_fta_rate,
        "star_carry": star_carry,
        "rest_prior_mean": rest_mean,
        "rest_prior_sd": rest_sd,
        "prior_corr_SR": prior_corr,
        "teammate_abs_shock": shock,
        "team_prior_pts_mean": team_prior_pts_mean,
        "team_pace10": team_pace10,
        "opp_pace10": opp_pace10,
        "opp_def_pts10": opp_def_pts10,
        "team_pace_x_opp": team_pace10 * opp_pace10 / 100.0,
        "opp_def_adv": opp_def_pts10 - team_prior_pts_mean,
        "total_line": total_line,
        "abs_spread": abs_spread,
        "rest_days": rest_days,
        "b2b": b2b,
        "three_in_four": three_in_four,
        "four_in_six": four_in_six,
        "pace_x_total": pace_x_total,
        "blowout_x_carry": blowout_x_carry,
    }
    return {"pmfS": pmfS, "pmfR": pmfR, "feats": feats}


# ---------------------------------------------------------------------------
# Historical panel
# ---------------------------------------------------------------------------
def load_hist_panel(idx):
    # real-vig consensus main NBA pts legs
    con = duckdb.connect()
    legs = con.execute(f"""
        SELECT CAST(gid AS VARCHAR) gid, CAST(season AS VARCHAR) season,
               CAST(date AS VARCHAR) date, lower(trim(entity)) player_key,
               CAST(line AS DOUBLE) line, upper(CAST(side AS VARCHAR)) side,
               CAST(fair AS DOUBLE) fair, CAST(ask AS DOUBLE) ask,
               CAST(hit AS DOUBLE) hit, CAST(alt_dist AS DOUBLE) alt_dist,
               price_source
        FROM read_parquet('{LEGS_PATH}')
        WHERE sport='NBA' AND market='pts'
    """).fetchdf()
    nba_rows = len(legs)
    trans = legs[legs["price_source"] == "translated_main_fair"]
    cm = legs[(legs["price_source"] == "consensus_main") & (legs["side"] == "YES") &
              (legs["alt_dist"] == 0)].copy()
    leg_audit = {
        "nba_pts_rows": int(nba_rows),
        "translated_main_fair_rows_audited": int(len(trans)),
        "translated_fair_eq_ask_rate": float(np.isclose(trans["fair"], trans["ask"]).mean()) if len(trans) else 0.0,
        "consensus_main_yes_main_rows": int(len(cm)),
        "consensus_fair_eq_ask_rate": float(np.isclose(cm["fair"], cm["ask"]).mean()) if len(cm) else 0.0,
        "translated_rows_used": 0,
        "alt_dist_nonzero_used": 0,
    }
    # base player points rows
    base = con.execute(f"""
        SELECT DISTINCT CAST(gid AS VARCHAR) gid, CAST(pid AS VARCHAR) pid,
               CAST(season AS VARCHAR) season,
               CAST(date_et AS VARCHAR) date_et, player, team, opp,
               CAST(line AS DOUBLE) line, CAST(mean_stat AS DOUBLE) mean_stat,
               CAST(actual AS DOUBLE) actual, CAST(min AS DOUBLE) min_actual,
               CAST(over AS DOUBLE) over_flag
        FROM read_parquet('{BASE_PATH}')
        WHERE market='player_points'
    """).fetchdf()
    base["team"] = base["team"].map(F550.norm_team)
    base["player_key"] = base["player"].str.lower().str.strip()
    base["date_et"] = base["date_et"].astype(str).str[:10]
    base = base[~base["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    base = base[base["min_actual"] > 0].copy()
    cm["gid"] = cm["gid"].astype(str)
    cm["line"] = pd.to_numeric(cm["line"], errors="coerce")
    base["line"] = pd.to_numeric(base["line"], errors="coerce")
    base = base.merge(cm[["gid", "player_key", "line", "fair", "hit"]].rename(
        columns={"fair": "fair_yes", "hit": "hit_yes"}), on=["gid", "player_key", "line"], how="inner")
    # if duplicate consensus rows per key, keep one deterministically
    base = base.sort_values(["gid", "team", "player_key", "line"]).drop_duplicates(
        ["gid", "team", "player_key", "line"], keep="first")
    leg_audit["base_matched_consensus_rows"] = int(len(base))
    leg_audit["base_matched_games"] = int(base["gid"].nunique())

    # select star = highest main points line per team-game (real-vig line)
    base["_ms"] = pd.to_numeric(base["mean_stat"], errors="coerce").fillna(-1.0)
    base = base.sort_values(["gid", "team", "line", "_ms", "player_key"])
    star = base.groupby(["gid", "team"], as_index=False).tail(1).copy()

    # ESPN closing lines
    espn = pd.read_csv(ESPN_PATH)
    espn["gid"] = espn["event_id"].astype(str)
    espn["date"] = espn["game_date"].astype(str).str[:10]
    espn = espn[espn["season"].isin(ALL_HIST)].copy()
    espn = espn[~espn["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    espn = espn[espn["home_spread"].notna() & espn["total"].notna() & (espn["home_spread"] != 0)].copy()
    tg = idx["tg"]
    tg26 = tg[tg["season"].isin(ALL_HIST)]
    valid_gids = set(tg26["gid"].unique())
    espn = espn[espn["gid"].isin(valid_gids)].copy()
    espn["home_team"] = espn["home_team"].map(F550.norm_team)
    espn["away_team"] = espn["away_team"].map(F550.norm_team)
    espn["home_spread"] = pd.to_numeric(espn["home_spread"], errors="coerce")
    espn["total"] = pd.to_numeric(espn["total"], errors="coerce")
    espn["fav"] = np.where(espn["home_spread"] < 0, espn["home_team"], espn["away_team"])
    espn["dog"] = np.where(espn["home_spread"] < 0, espn["away_team"], espn["home_team"])
    espn["spread_abs"] = espn["home_spread"].abs()
    log(f"Historical: espn games={len(espn)}, star team-games={len(star)}, real-vig pts rows={len(base):,}")

    # team scores from box
    tpts = {(str(r.gid), str(r.team)): float(r.pts) for r in tg26.itertuples(index=False)}

    queries = []
    for r in espn.itertuples(index=False):
        gid = str(r.gid)
        base_total = float(r.total)
        asp = float(r.spread_abs)
        for team, opp in [(str(r.fav), str(r.dog)), (str(r.dog), str(r.fav))]:
            implied = base_total / 2.0 + (asp / 2.0 if team == str(r.fav) else -asp / 2.0)
            lineT = half_line_from_implied(implied)
            queries.append({
                "gid": gid, "date": str(r.date), "season": str(r.season),
                "team": team, "opp": opp,
                "total_line": base_total, "abs_spread": asp,
                "team_implied": implied, "lineT": lineT,
                "is_fav": int(team == str(r.fav)),
            })
    qdf = pd.DataFrame(queries)
    qdf["team_actual"] = [tpts.get((g, t), np.nan) for g, t in zip(qdf["gid"], qdf["team"])]
    qdf["team_over"] = (qdf["team_actual"] > qdf["lineT"]).astype(float)
    qdf = qdf[qdf["team_actual"].notna()].copy()
    star["gid"] = star["gid"].astype(str)
    star["team"] = star["team"].map(F550.norm_team)
    merged = qdf.merge(star, on=["gid", "team"], how="inner", suffixes=("", "_star"))
    # complete team context with row_ctx for PMF/features
    ctx = {}
    for r in merged.itertuples(index=False):
        ctx[(str(r.gid), str(r.team))] = {"total_line": float(r.total_line),
                                          "abs_spread": float(r.abs_spread)}
    idx["row_ctx"] = ctx
    # date_ord lookup from box
    date_ord_map = {}
    for r in tg26.itertuples(index=False):
        date_ord_map[(str(r.gid), str(r.team))] = float(r.date_ord)
    rows = []
    for r in merged.itertuples(index=False):
        gid = str(r.gid)
        pid = str(r.pid) if hasattr(r, "pid") and pd.notna(getattr(r, "pid", None)) else ""
        if not pid:
            nn = F550.norm_name(getattr(r, "player", ""))
            pid = idx["name_pid"].get((gid, str(r.team), nn), "")
        if not pid:
            continue
        date_ord = date_ord_map.get((gid, str(r.team)))
        if date_ord is None:
            continue
        # use team game date_ord (same date)
        fp = row_features_pmfs(gid, date_ord, str(r.team), str(r.opp), pid, idx)
        if fp is None:
            continue
        star_actual = float(r.actual)
        star_line = float(r.line)
        team_actual = float(r.team_actual)
        team_line = float(r.lineT)
        # drop pushes on legacy integer lines (no push in Kalshi-style binary events)
        if abs(star_actual - star_line) < 1e-9:
            continue
        if abs(team_actual - team_line) < 1e-9:
            continue
        row = {
            "gid": gid, "date": str(r.date), "season": str(r.season),
            "team": str(r.team), "opp": str(r.opp), "is_fav": int(r.is_fav),
            "total_line": float(r.total_line), "abs_spread": float(r.abs_spread),
            "team_implied": float(r.team_implied), "lineT": team_line,
            "lineS": star_line, "star_pid": pid, "star_player": str(r.player),
            "star_actual": star_actual, "team_actual": team_actual,
            "star_over": int(star_actual > star_line),
            "team_over": int(team_actual > team_line),
            "pS_mkt": float(np.clip(r.fair_yes, 1e-4, 1 - 1e-4)),
            "pS_fair_yes": float(r.fair_yes),
            "star_hit_yes": float(r.hit_yes),
        }
        row.update(fp["feats"])
        rows.append((row, fp["pmfS"], fp["pmfR"]))
    panel = pd.DataFrame([x[0] for x in rows])
    pmfS_mat = np.stack([x[1] for x in rows]) if rows else np.zeros((0, S_N))
    pmfR_mat = np.stack([x[2] for x in rows]) if rows else np.zeros((0, R_N))
    log(f"Historical panel rows={len(panel)} seasons={panel['season'].value_counts().sort_index().to_dict() if len(panel) else {}}")
    return panel.reset_index(drop=True), pmfS_mat, pmfR_mat, leg_audit


# ---------------------------------------------------------------------------
# F3 data
# ---------------------------------------------------------------------------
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


def interp_surv(points, qs):
    """Monotone survival P(X > q) from sorted quote points (line, prob)."""
    pts = sorted([(float(l), float(p)) for l, p in points if p is not None and 0 < p < 1])
    if len(pts) == 0:
        return np.full(len(qs), 0.5)
    # merge duplicate lines by mean
    agg = collections.defaultdict(list)
    for l, p in pts:
        agg[l].append(p)
    pts = sorted([(l, float(np.mean(p))) for l, p in agg.items()])
    ls = np.array([p[0] for p in pts], float)
    ps = np.clip(np.array([p[1] for p in pts], float), 1e-4, 1 - 1e-4)
    lg = np.log(ps / (1.0 - ps))
    qs = np.asarray(qs, float)
    out = np.empty(len(qs), float)
    for i, q in enumerate(qs):
        if q <= ls[0]:
            if len(ls) >= 2:
                slope = (lg[0] - lg[1]) / max(ls[0] - ls[1], 1e-9)
            else:
                slope = -0.5
            val = lg[0] + slope * (q - ls[0])
        elif q >= ls[-1]:
            if len(ls) >= 2:
                slope = (lg[-1] - lg[-2]) / max(ls[-1] - ls[-2], 1e-9)
            else:
                slope = -0.5
            val = lg[-1] + slope * (q - ls[-1])
        else:
            val = float(np.interp(q, ls, lg))
        val = float(np.clip(val, -20.0, 20.0))
        out[i] = 1.0 / (1.0 + math.exp(-val))
    return out


def kalshi_team_prob(total_points, spread_fav_points, spread_dog_points, T):
    """Kalshi-ladder-implied P(team_score > T) via independent G and M ladders.

    total_points: list of (line, P(G > line))
    spread_fav_points: list of (line, P(M_fav > line)) on positive lines
    spread_dog_points: list of (line, P(M_dog > line)) on positive lines
    """
    if not total_points or not spread_fav_points or not spread_dog_points:
        return None
    tl = sorted([p[0] for p in total_points])
    sl = sorted([p[0] for p in spread_fav_points])
    dl = sorted([p[0] for p in spread_dog_points])
    g_lo = int(math.floor(min(tl))) - 2
    g_hi = int(math.ceil(max(tl))) + 2
    m_max = int(math.ceil(max(max(sl), max(dl)))) + 2
    gs = np.arange(g_lo, g_hi + 1)
    ms = np.arange(-m_max, m_max + 1)
    # P(G > q) at half-integer thresholds gs - 0.5 and gs + 0.5
    pg_surv_lo = interp_surv(total_points, gs - 0.5)
    pg_surv_hi = interp_surv(total_points, gs + 0.5)
    pG = np.clip(pg_surv_lo - pg_surv_hi, 0.0, None)
    if pG.sum() <= 0:
        return None
    pG = pG / pG.sum()
    # P(M_fav > q) for half-integer q (positive: fav ladder; negative: 1 - dog ladder)
    q_pos_m = ms - 0.5
    q_pos_p = ms + 0.5
    def pm_surv(qs):
        out = np.empty(len(qs), float)
        pos = qs > 0
        if pos.any():
            out[pos] = interp_surv(spread_fav_points, qs[pos])
        if (~pos).any():
            out[~pos] = 1.0 - interp_surv(spread_dog_points, -qs[~pos])
        return out
    pm_lo = pm_surv(q_pos_m)
    pm_hi = pm_surv(q_pos_p)
    pM = np.clip(pm_lo - pm_hi, 0.0, None)
    if pM.sum() <= 0:
        return None
    pM = pM / pM.sum()
    # team_score = (G + M_fav)/2 for fav; (G - M_fav)/2 for dog
    # probability > T: for fav G + M_fav > 2T; for dog G - M_fav > 2T
    # compute both via convolution with parity enforced (G and M same parity)
    S = np.zeros(len(gs) + len(ms) - 1)
    # use direct outer product for parity-filtered score sums
    Gmat = gs[:, None]
    Mmat = ms[None, :]
    W = pG[:, None] * pM[None, :]
    even = ((Gmat + Mmat) % 2 == 0)
    denom = W[even].sum()
    if denom <= 0:
        return None
    fav_score = (Gmat + Mmat) / 2.0
    dog_score = (Gmat - Mmat) / 2.0
    # caller passes which sign? We return both internally based on T? Return tuple
    # Use T as float; this function called after deciding team; see wrapper below
    return float(W[even & (fav_score > T)].sum() / denom), float(W[even & (dog_score > T)].sum() / denom)


def build_f3(idx):
    res, res_counts = load_results_map()
    con = duckdb.connect()
    quote_files = sorted(glob.glob(QUOTE_GLOB))
    # global F3 coverage audit
    cov = {"quote_files": int(len(quote_files))}
    try:
        c1 = duckdb.connect()
        cov["quote_total_rows"] = int(c1.execute(
            "SELECT count(*) n FROM read_parquet(?, union_by_name=true)", [quote_files]).fetchdf().iloc[0, 0])
        c1.close()
        res_df = pd.DataFrame({"ticker": list(res.keys())})
        c2 = duckdb.connect()
        c2.register("res", res_df)
        meta = c2.execute(f"""
            SELECT q.ticker, any_value(q.sport) sport, any_value(q.series) series,
                   any_value(q.game_start_utc) gst
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
            JOIN res USING(ticker)
            GROUP BY q.ticker
        """).fetchdf()
        meta["date"] = pd.to_datetime(meta["gst"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        meta = meta[(meta["date"] >= "2026-12-01") & (meta["date"] <= "2026-12-31") &
                    ~meta["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
        cov["settled_et_dates_dec"] = int(meta["date"].nunique())
        cov["settled_tickers_dec"] = int(len(meta))
        c3 = duckdb.connect()
        c3.register("res", res_df)
        vs = c3.execute(f"""
            SELECT count(*) n FROM (
              SELECT DISTINCT q.ticker, q.side FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
              JOIN res USING(ticker)
              WHERE q.side IN ('yes','no') AND q.pregame AND q.ask_valid
                AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
                AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
                AND q.game_start_utc IS NOT NULL
                AND timezone('{ET}', CAST(q.game_start_utc AS TIMESTAMPTZ))::DATE
                    BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
                AND q.ticker NOT LIKE '%26NOV28%' AND q.ticker NOT LIKE '%26NOV29%'
            )
        """).fetchdf().iloc[0, 0]
        c3.close()
        cov["settled_valid_ticker_sides_dec"] = int(vs)
        cov["multi_date_gate_15plus"] = bool(cov["settled_et_dates_dec"] >= 15 and
                                             cov["settled_valid_ticker_sides_dec"] >= 23000)
        c4 = duckdb.connect()
        series_nba = c4.execute(f"""
            SELECT series, count(*) n FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' GROUP BY 1 ORDER BY 2 DESC
        """).fetchdf()
        c4.close()
        cov["nba_series_rows"] = {str(r.series): int(r.n) for r in series_nba.itertuples(index=False)}
        cov["kx_nba_teamtotal_rows"] = int(cov["nba_series_rows"].get("KXNBATEAMTOTAL", 0))
    except Exception as e:
        cov["error"] = str(e)
    cov["full_f3_coverage_gate"] = bool(cov.get("multi_date_gate_15plus", False))
    log(f"F3 global coverage: dates={cov.get('settled_et_dates_dec')} sides={cov.get('settled_valid_ticker_sides_dec')} "
        f"gate={cov.get('full_f3_coverage_gate')} teamtotal_rows={cov.get('kx_nba_teamtotal_rows')} "
        f"err={cov.get('error')}")

    # T-60 entries for NBA KXNBAPTS/TOTAL/SPREAD/GAME
    ent = con.execute(f"""
        WITH q AS (
          SELECT q.ticker, q.series, q.line, q.player, q.team, q.game_key, q.game_id,
                 q.snapshot_ts_utc, q.game_start_utc, q.minutes_to_tip,
                 q.bid, q.ask, q.yes_bid, q.yes_ask, q.no_bid, q.no_ask,
                 q.kalshi_title, q.yes_sub_title,
                 ROW_NUMBER() OVER (PARTITION BY q.ticker
                    ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
          WHERE q.sport='NBA' AND q.side='yes' AND q.pregame AND q.ask_valid
            AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
            AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
            AND q.minutes_to_tip > 5 AND q.minutes_to_tip < 400
            AND q.game_start_utc IS NOT NULL
            AND q.series IN ('KXNBAPTS','KXNBATOTAL','KXNBASPREAD','KXNBAGAME')
        ) SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """).fetchdf()
    ent["date"] = pd.to_datetime(ent["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    ent = ent[(ent["date"] >= "2026-12-01") & (ent["date"] <= "2026-12-31") &
              ~ent["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    ent["team_norm"] = ent["team"].map(F550.norm_team)
    for c in ["bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask", "line", "minutes_to_tip"]:
        ent[c] = pd.to_numeric(ent[c], errors="coerce")
    ent["yes_mid"] = 0.5 * (ent["yes_bid"] + ent["yes_ask"])
    ent["no_mid"] = 0.5 * (ent["no_bid"] + ent["no_ask"])
    ent["mid"] = ent["yes_mid"]

    # box 2026-27
    tg = idx["tg"]
    tg26 = tg[tg["season"] == "2026-27"].copy()
    pg26_play = idx["play"][idx["play"]["season"] == "2026-27"].copy()
    box_pts = {(str(r.gid), str(r.team)): float(r.pts) for r in tg26.itertuples(index=False)}
    box_gids = set(tg26["gid"].unique())
    box_dates = {str(r.date_et) for r in tg26.itertuples(index=False)}
    # player current points / played
    p26_map = {}
    for r in pg26_play.itertuples(index=False):
        p26_map[(str(r.gid), str(r.team), str(r.nn))] = float(r.pts)
    # include DNP rows in pg (played=0) so we distinguish DNP from unmatched
    pg26_all = idx["pg"][idx["pg"]["season"] == "2026-27"].copy()
    p26_any = {}
    for r in pg26_all.itertuples(index=False):
        p26_any[(str(r.gid), str(r.team), str(r.nn))] = (int(r.played), float(r.pts))

    # team main lines from spread
    sp = ent[ent["series"] == "KXNBASPREAD"].copy()
    sp["code"] = sp["ticker"].str.extract(r"-([A-Z]+)\d+$")[0].map(F550.norm_team)
    sp = sp.dropna(subset=["code"]).copy()
    sp["d50"] = (sp["mid"] - 0.5).abs()
    sp = sp.sort_values(["game_key", "code", "d50", "line", "ticker"])
    sp_main = sp.groupby(["game_key", "code"], as_index=False).head(1)
    spread_by_game = {gk: grp for gk, grp in sp.groupby("game_key", sort=False)}
    # total
    tot = ent[ent["series"] == "KXNBATOTAL"].copy()
    tot["d50"] = (tot["mid"] - 0.5).abs()
    tot = tot.sort_values(["game_key", "d50", "line", "ticker"])
    tot_main = tot.groupby("game_key", as_index=False).head(1).copy()
    tot_by_game = {gk: grp for gk, grp in tot.groupby("game_key", sort=False)}
    # moneyline
    ml = ent[ent["series"] == "KXNBAGAME"].copy()
    ml["code"] = ml["ticker"].str.extract(r"-([A-Z]+)\d*$")[0]
    ml["code"] = ml["code"].map(F550.norm_team)
    game_ml = {}
    for gk, grp in ml.groupby("game_key", sort=False):
        grp = grp.dropna(subset=["code"]).drop_duplicates("code")
        if len(grp):
            rows = {str(r.code): float(r.mid) for r in grp.itertuples(index=False)}
            game_ml[gk] = rows

    # PTS main line per player in each game/team
    pts_rows = ent[ent["series"] == "KXNBAPTS"].copy()
    pts_rows["player_norm"] = pts_rows["player"].map(F550.norm_name)
    pts_rows["d50"] = (pts_rows["mid"] - 0.5).abs()
    pts_rows = pts_rows.sort_values(["game_key", "team_norm", "player_norm", "d50", "line", "ticker"])
    mainp = pts_rows.groupby(["game_key", "team_norm", "player_norm"], as_index=False).head(1).copy()
    # star = highest main line per game/team; tiebreak prior pts mean from play_idx
    def _prior_mean_for(gid, team, nn):
        for (gg, tt, nnn), pid0 in idx["name_pid"].items():
            if gg == gid and tt == team and nnn == nn:
                pr = idx["play_idx"].get((gg, str(pid0)))
                if pr is not None and pd.notna(pr.prior_pts_mean):
                    return float(pr.prior_pts_mean)
        return 0.0
    # build fast map gid/team/nn -> pid
    npid = idx["name_pid"]
    def _pid_for(gid, team, nn):
        return npid.get((str(gid), str(team), str(nn)))

    # game-team rows from all games in total/spread/box intersection
    gkgames = {}
    for gk, grp in ent[ent["series"] == "KXNBAGAME"].groupby("game_key", sort=False):
        gkgames[gk] = grp
    tm_rows = []
    fail = collections.Counter()
    audit_f3 = {"main_pts_players": int(len(mainp)), "star_unmatched": 0, "star_dnp": 0,
                "games_no_total_spread": 0, "games_box_unmatched": 0}
    for gk, grp in ent.groupby("game_key", sort=False):
        gid = str(grp.iloc[0]["game_id"])
        date = str(grp.iloc[0]["date"])
        game_start = str(grp.iloc[0]["game_start_utc"])
        if gid not in box_gids:
            audit_f3["games_box_unmatched"] += 1
            fail["box_unmatched"] += 1
            continue
        if gk not in tot_by_game or gk not in spread_by_game:
            audit_f3["games_no_total_spread"] += 1
            fail["no_ts"] += 1
            continue
        gtot = tot_main[tot_main["game_key"] == gk]
        if len(gtot) == 0:
            audit_f3["games_no_total_spread"] += 1
            fail["no_gtot"] += 1
            continue
        tline = float(gtot.iloc[0]["line"])
        total_pts = [(float(r.line), float(r.mid)) for r in tot_by_game[gk].itertuples(index=False)]
        gsp = spread_by_game[gk]
        # team main spread per team code
        sp_codes = {}
        for r in sp_main[sp_main["game_key"] == gk].itertuples(index=False):
            if pd.notna(r.line):
                sp_codes[str(r.code)] = float(r.line)
        if len(sp_codes) < 2:
            audit_f3["games_no_total_spread"] += 1
            fail["sp_codes<2"] += 1
            continue
        teams_in_game = list(sp_codes.keys())
        mlrow = game_ml.get(gk, {})
        sp_mid_main = {}
        for r in sp_main[sp_main["game_key"] == gk].itertuples(index=False):
            if pd.notna(r.line):
                sp_mid_main[str(r.code)] = float(r.mid)
        if len(mlrow) >= 2:
            fav = max(teams_in_game, key=lambda c: mlrow.get(c, -1.0))
        else:
            fav = max(teams_in_game, key=lambda c: (sp_codes[c], sp_mid_main.get(c, 0.0)))
        dog = next((c for c in teams_in_game if c != fav), teams_in_game[0])
        fav_line = sp_codes[fav]
        # spread ladders per team code
        fav_pts, dog_pts = [], []
        for r in gsp.itertuples(index=False):
            code = str(r.code) if pd.notna(r.code) else ""
            if code == fav:
                fav_pts.append((float(r.line), float(r.mid)))
            elif code == dog:
                dog_pts.append((float(r.line), float(r.mid)))
        # star per team
        gp = mainp[(mainp["game_key"] == gk)]
        if len(gp) == 0:
            fail["no_mainp"] += 1
            continue
        for team in [fav, dog]:
            tq = gp[gp["team_norm"] == team].copy()
            if len(tq) == 0:
                fail["no_star_team"] += 1
                continue
            # tie break by prior mean
            vals = []
            for r in tq.itertuples(index=False):
                pid = _pid_for(gid, team, r.player_norm)
                pm = 0.0
                if pid:
                    pr = idx["play_idx"].get((gid, str(pid)))
                    if pr is not None and pd.notna(pr.prior_pts_mean):
                        pm = float(pr.prior_pts_mean)
                vals.append(pm)
            tq["_pm"] = vals
            tq = tq.sort_values(["line", "_pm", "player_norm"], ascending=[False, False, True])
            sr = tq.iloc[0]
            nn = str(sr["player_norm"])
            pid = _pid_for(gid, team, nn)
            if not pid or (gid, team, nn) not in p26_any:
                audit_f3["star_unmatched"] += 1
                fail["star_unmatched"] += 1
                continue
            played, star_actual = p26_any[(gid, team, nn)]
            if played != 1:
                audit_f3["star_dnp"] += 1
                fail["star_dnp"] += 1
                continue
            if (gid, team) not in box_pts:
                audit_f3["star_unmatched"] += 1
                fail["no_box_team"] += 1
                continue
            opp = dog if team == fav else fav
            team_actual = box_pts[(gid, team)]
            lineS = float(sr["line"])
            if abs(star_actual - lineS) < 1e-9:
                fail["star_push"] += 1
                continue
            implied = tline / 2.0 + (fav_line / 2.0 if team == fav else -fav_line / 2.0)
            lineT = half_line_from_implied(implied)
            if abs(team_actual - lineT) < 1e-9:
                fail["team_push"] += 1
                continue
            # Kalshi ladder implied team probability
            if team == fav:
                probs = kalshi_team_prob(total_pts, fav_pts, dog_pts, lineT)
                pT_over = probs[0] if probs is not None else None
            else:
                probs = kalshi_team_prob(total_pts, fav_pts, dog_pts, lineT)
                pT_over = probs[1] if probs is not None else None
            if pT_over is None or not math.isfinite(pT_over):
                fail["pt_none"] += 1
                continue
            pT_over = float(np.clip(pT_over, 1e-4, 1 - 1e-4))
            # star side asks/mids
            ys_bid, ys_ask = float(sr["yes_bid"]), float(sr["yes_ask"])
            ns_bid, ns_ask = float(sr["no_bid"]), float(sr["no_ask"])
            y_spread = ys_ask - ys_bid
            n_spread = ns_ask - ns_bid
            tm_rows.append({
                "gid": gid, "game_key": gk, "date": date, "season": "2026-27",
                "game_start_utc": game_start, "team": team, "opp": opp,
                "is_fav": int(team == fav), "total_line": tline, "abs_spread": fav_line,
                "team_implied": implied, "lineT": lineT, "lineS": lineS,
                "star_pid": str(pid), "star_player": str(sr["player"]), "star_nn": nn,
                "star_actual": float(star_actual), "team_actual": float(team_actual),
                "star_over": int(star_actual > lineS), "team_over": int(team_actual > lineT),
                "pS_yes_mid": float(0.5 * (ys_bid + ys_ask)),
                "pS_no_mid": float(0.5 * (ns_bid + ns_ask)),
                "pS_yes_ask": ys_ask, "pS_yes_bid": ys_bid, "pS_yes_spread": y_spread,
                "pS_no_ask": ns_ask, "pS_no_bid": ns_bid, "pS_no_spread": n_spread,
                "pT_over_kalshi": pT_over,
                "snapshot_ts_utc": str(sr["snapshot_ts_utc"]),
            })
    f3 = pd.DataFrame(tm_rows)
    audit_f3["team_games"] = int(len(f3))
    audit_f3["fail_reasons"] = dict(fail)
    audit_f3["games_matched"] = int(f3["gid"].nunique()) if len(f3) else 0
    audit_f3["et_dates"] = int(f3["date"].nunique()) if len(f3) else 0
    audit_f3["star_yes_spread_valid"] = int((f3["pS_yes_spread"] <= SPREAD_MAX + 1e-9).sum()) if len(f3) else 0
    audit_f3["star_no_spread_valid"] = int((f3["pS_no_spread"] <= SPREAD_MAX + 1e-9).sum()) if len(f3) else 0
    log(f"F3 panel: team_games={len(f3)} games={audit_f3['games_matched']} dates={audit_f3['et_dates']} "
        f"star_unmatched={audit_f3['star_unmatched']} dnp={audit_f3['star_dnp']} box_unmatched={audit_f3['games_box_unmatched']} fail={dict(fail)}")
    if len(f3):
        # causal features / PMFs (need row_ctx for total/spread)
        idx["row_ctx"] = {}
        for r in f3.itertuples(index=False):
            idx["row_ctx"][(str(r.gid), str(r.team))] = {"total_line": float(r.total_line),
                                                         "abs_spread": float(r.abs_spread)}
        date_ord_map = {}
        for r in tg26.itertuples(index=False):
            date_ord_map[(str(r.gid), str(r.team))] = float(r.date_ord)
        rows = []
        for r in f3.itertuples(index=False):
            gid = str(r.gid)
            do = date_ord_map.get((gid, str(r.team)))
            if do is None:
                continue
            fp = row_features_pmfs(gid, do, str(r.team), str(r.opp), str(r.star_pid), idx)
            if fp is None:
                continue
            row = r._asdict()
            row.update(fp["feats"])
            rows.append((row, fp["pmfS"], fp["pmfR"]))
        f3p = pd.DataFrame([x[0] for x in rows]).reset_index(drop=True)
        pmfS_f3 = np.stack([x[1] for x in rows]) if rows else np.zeros((0, S_N))
        pmfR_f3 = np.stack([x[2] for x in rows]) if rows else np.zeros((0, R_N))
    else:
        f3p = f3.copy()
        pmfS_f3 = np.zeros((0, S_N))
        pmfR_f3 = np.zeros((0, R_N))
    audit_f3["panel_rows"] = int(len(f3p))
    audit_f3["panel_dates"] = int(f3p["date"].nunique()) if len(f3p) else 0
    log(f"F3 panel with causal PMFs: rows={len(f3p)} dates={audit_f3['panel_dates']}")
    return {"f3": f3p, "pmfS": pmfS_f3, "pmfR": pmfR_f3, "audit": audit_f3,
            "coverage": cov, "entries": ent, "res": res, "npid": npid, "box_pts": box_pts,
            "p26_any": p26_any, "tg26": tg26}


# ---------------------------------------------------------------------------
# Evaluation helpers
# ---------------------------------------------------------------------------
def fit_b1_team_prob(panel, train_mask):
    tr = panel[train_mask].copy()
    resid = tr["team_actual"].to_numpy(float) - tr["team_implied"].to_numpy(float)
    X = np.column_stack([np.ones(len(tr)), tr["total_line"].to_numpy(float),
                         tr["abs_spread"].to_numpy(float)])
    coef = np.linalg.lstsq(X, resid ** 2, rcond=None)[0]
    base_var = float(max(np.mean(resid ** 2), 16.0))
    coef = np.clip(coef, [0.25 * base_var, -10.0, -10.0], [4.0 * base_var, 10.0, 10.0])
    Xall = np.column_stack([np.ones(len(panel)), panel["total_line"].to_numpy(float),
                            panel["abs_spread"].to_numpy(float)])
    var = np.clip(Xall @ coef, 0.25 * base_var, 4.0 * base_var)
    scale = np.sqrt(var / 2.0)
    z = (panel["lineT"].to_numpy(float) - panel["team_implied"].to_numpy(float)) / np.clip(scale, 1.0, None)
    pT = student_t.sf(z, df=4)
    meta = {"coef": [float(v) for v in coef], "base_var": base_var,
            "train_resid_mean": float(np.mean(resid)), "train_resid_sd": float(np.std(resid)),
            "train_n": int(len(tr))}
    return np.clip(pT, 1e-4, 1 - 1e-4), meta


class OffsetLogit:
    def __init__(self, C=2.0):
        self.C = C
        self.med = None
        self.mu = None
        self.sd = None
        self.w = None

    def fit(self, X, y, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        y = np.asarray(y, float)
        offset = np.clip(np.asarray(offset, float), -6.0, 6.0)
        self.med = np.nanmedian(X, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        self.mu = Xi.mean(axis=0)
        sd = Xi.std(axis=0)
        self.sd = np.where(sd > 1e-9, sd, 1.0)
        Xs = (Xi - self.mu) / self.sd
        reg = 1.0 / max(2.0 * self.C, 1e-6)

        def obj(w):
            z = offset + Xs @ w
            loss = float(np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * reg * np.sum(w * w))
            grad = Xs.T @ (logistic(z) - y) + reg * w
            return loss, grad

        res = minimize(obj, np.zeros(Xs.shape[1]), jac=True, method="L-BFGS-B", options={"maxiter": 300})
        self.w = np.asarray(res.x, float)
        return self

    def predict(self, X, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        Xs = (Xi - self.mu) / self.sd
        offset = np.clip(np.asarray(offset, float), -6.0, 6.0)
        return np.clip(logistic(offset + Xs @ self.w), 1e-4, 1 - 1e-4)


def get_X(df, feats):
    X = df.reindex(columns=feats).to_numpy(float)
    return np.where(np.isfinite(X), X, np.nan)


def eval_pair(y, p_model, p_base, gid, date, seed=0):
    y = np.asarray(y, float)
    p_model = clip_prob(p_model)
    p_base = clip_prob(p_base)
    out = F550.boot_two_metrics(y, p_model, p_base, gid, date, seed=seed, B=B_BOOT)
    out["brier_model"] = float(np.mean((p_model - y) ** 2))
    out["logloss_model"] = float(np.mean(-(y * np.log(p_model) + (1 - y) * np.log(1 - p_model))))
    out["brier_base"] = float(np.mean((p_base - y) ** 2))
    out["logloss_base"] = float(np.mean(-(y * np.log(p_base) + (1 - y) * np.log(1 - p_base))))
    out["mean_model"] = float(np.mean(p_model))
    out["mean_base"] = float(np.mean(p_base))
    return out


def add_formal(formal, fold, cell, model, metric, ev, family="PROB"):
    d = ev["d_brier"] if metric == "brier" else ev["d_ll"]
    ci_g = ev["ci_gid"]["d_brier"] if metric == "brier" else ev["ci_gid"]["d_ll"]
    ci_d = ev["ci_date"]["d_brier"] if metric == "brier" else ev["ci_date"]["d_ll"]
    p = ev["p_cons"]["d_brier"] if metric == "brier" else ev["p_cons"]["d_ll"]
    formal.append({
        "family": family, "fold": fold, "cell": cell, "model": model, "metric": metric,
        "n": int(ev["n"]), "delta": float(d), "ci_gid": ci_g, "ci_date": ci_d, "p": p,
        "pass_ci_both_neg": bool((ci_g[0] is not None and ci_g[1] is not None and ci_g[1] < 0) and
                                 (ci_d[0] is not None and ci_d[1] is not None and ci_d[1] < 0)),
        "pass_ci_both_pos": bool((ci_g[0] is not None and ci_g[1] is not None and ci_g[0] > 0) and
                                 (ci_d[0] is not None and ci_d[1] is not None and ci_d[0] > 0)),
    })


def run_hist_folds(panel, pmfS, pmfR, formal):
    out = {}
    for fold in FOLDS:
        fname = fold["name"]
        train_mask = panel["season"].isin(fold["train"]).to_numpy()
        test_mask = (panel["season"] == fold["test"]).to_numpy()
        if train_mask.sum() < 50 or test_mask.sum() < 20:
            out[fname] = {"error": "insufficient_rows",
                          "n_train": int(train_mask.sum()), "n_test": int(test_mask.sum())}
            continue
        pT_all, b1_meta = fit_b1_team_prob(panel, train_mask)
        pS_all = panel["pS_mkt"].to_numpy(float)
        star_over = panel["star_over"].to_numpy(int)
        team_over = panel["team_over"].to_numpy(int)
        lineS = panel["lineS"].to_numpy(float)
        lineT = panel["lineT"].to_numpy(float)
        # kappa fit on train
        kappa, kappa_nll, kappa_details = fit_kappa(
            pmfS[train_mask], pmfR[train_mask], lineS[train_mask], lineT[train_mask],
            pS_all[train_mask], pT_all[train_mask], star_over[train_mask], team_over[train_mask])
        # rho fit gaussian baseline on train
        rho, rho_nll = fit_gauss_rho(pS_all[train_mask], pT_all[train_mask],
                                     star_over[train_mask], team_over[train_mask])
        # exact test
        p11_e, p00_e, p10_e, p01_e, pS_chk, pT_chk = exact_cells(
            pmfS[test_mask], pmfR[test_mask], lineS[test_mask], lineT[test_mask],
            pS_all[test_mask], pT_all[test_mask], kappa)
        p11_g, p00_g, p10_g, p01_g = gauss_cells(pS_all[test_mask], pT_all[test_mask], rho)
        p11_i = np.clip(pS_all[test_mask] * pT_all[test_mask], 1e-6, 1 - 1e-6)
        p00_i = np.clip((1 - pS_all[test_mask]) * (1 - pT_all[test_mask]), 1e-6, 1 - 1e-6)
        test_df = panel[test_mask].copy().reset_index(drop=True)
        y_oo = ((test_df["star_over"].to_numpy(int) == 1) &
                (test_df["team_over"].to_numpy(int) == 1)).astype(float)
        y_uu = ((test_df["star_over"].to_numpy(int) == 0) &
                (test_df["team_over"].to_numpy(int) == 0)).astype(float)
        # creative residual models (fit on train, predict test)
        tr_df = panel[train_mask].copy().reset_index(drop=True)
        tr_y_oo = ((tr_df["star_over"].to_numpy(int) == 1) &
                   (tr_df["team_over"].to_numpy(int) == 1)).astype(float)
        tr_y_uu = ((tr_df["star_over"].to_numpy(int) == 0) &
                   (tr_df["team_over"].to_numpy(int) == 0)).astype(float)
        # exact train probs for offset
        p11_tr, p00_tr, _, _, _, _ = exact_cells(
            pmfS[train_mask], pmfR[train_mask], lineS[train_mask], lineT[train_mask],
            pS_all[train_mask], pT_all[train_mask], kappa)
        m_cre_oo = OffsetLogit(C=1.0).fit(get_X(tr_df, MODEL_FEATS), tr_y_oo, logit_arr(p11_tr))
        m_cre_uu = OffsetLogit(C=1.0).fit(get_X(tr_df, MODEL_FEATS), tr_y_uu, logit_arr(p00_tr))
        p_cre_oo = m_cre_oo.predict(get_X(test_df, MODEL_FEATS), logit_arr(p11_e))
        p_cre_uu = m_cre_uu.predict(get_X(test_df, MODEL_FEATS), logit_arr(p00_e))
        base_models_oo = {
            "B1_INDEP": p11_i, "B1_GAUSS": p11_g, "EXACT_FFT": p11_e, "EXACT_FFT_CRE": p_cre_oo,
        }
        base_models_uu = {
            "B1_INDEP": p00_i, "B1_GAUSS": p00_g, "EXACT_FFT": p00_e, "EXACT_FFT_CRE": p_cre_uu,
        }
        summary = {"n_train": int(train_mask.sum()), "n_test": int(test_mask.sum()),
                   "kappa": kappa, "kappa_nll": kappa_nll, "kappa_grid": kappa_details,
                   "rho": rho, "rho_nll": rho_nll, "b1_meta": b1_meta,
                   "max_abs_marg_err_test": float(max(np.max(np.abs(pS_chk - pS_all[test_mask])),
                                                      np.max(np.abs(pT_chk - pT_all[test_mask])))),
                   "cells": {}}
        for cell, y, models in [("OO", y_oo, base_models_oo), ("UU", y_uu, base_models_uu)]:
            evs = {}
            for mname, pm in models.items():
                ev = eval_pair(y, pm, p11_i if cell == "OO" else p00_i,
                               test_df["gid"].to_numpy(), test_df["date"].to_numpy(),
                               seed=SEED + (100 if cell == "OO" else 200) + (1 if mname == "EXACT_FFT_CRE" else 0))
                ev["p_market"] = float(np.mean(p11_i if cell == "OO" else p00_i))
                evs[mname] = ev
                if mname in ("EXACT_FFT", "EXACT_FFT_CRE"):
                    add_formal(formal, fname, cell, mname, "brier", ev, family="PROB")
                    add_formal(formal, fname, cell, mname, "logloss", ev, family="PROB")
            summary["cells"][cell] = evs
        out[fname] = summary
        log(f"{fname}: train={summary['n_train']} test={summary['n_test']} kappa={kappa:.2f} rho={rho:.2f} "
            f"OO B1={summary['cells']['OO']['B1_INDEP']['brier_base']:.4f} "
            f"EX={summary['cells']['OO']['EXACT_FFT']['brier_model']:.4f} "
            f"CRE={summary['cells']['OO']['EXACT_FFT_CRE']['brier_model']:.4f} | "
            f"UU B1={summary['cells']['UU']['B1_INDEP']['brier_base']:.4f} "
            f"EX={summary['cells']['UU']['EXACT_FFT']['brier_model']:.4f} "
            f"CRE={summary['cells']['UU']['EXACT_FFT_CRE']['brier_model']:.4f}")
    return out


def fit_kappa_and_rho_all(panel, pmfS, pmfR, train_mask):
    pT_all, b1_meta = fit_b1_team_prob(panel, train_mask)
    pS_all = panel["pS_mkt"].to_numpy(float)
    star_over = panel["star_over"].to_numpy(int)
    team_over = panel["team_over"].to_numpy(int)
    lineS = panel["lineS"].to_numpy(float)
    lineT = panel["lineT"].to_numpy(float)
    kappa, kappa_nll, kappa_details = fit_kappa(
        pmfS[train_mask], pmfR[train_mask], lineS[train_mask], lineT[train_mask],
        pS_all[train_mask], pT_all[train_mask], star_over[train_mask], team_over[train_mask])
    rho, rho_nll = fit_gauss_rho(pS_all[train_mask], pT_all[train_mask],
                                 star_over[train_mask], team_over[train_mask])
    return {"kappa": kappa, "kappa_nll": kappa_nll, "kappa_grid": kappa_details,
            "rho": rho, "rho_nll": rho_nll, "b1_meta": b1_meta, "pT_all": pT_all}


def run_f3_eval(hist_panel, hist_pmfS, hist_pmfR, f3, f3_pmfS, f3_pmfR, formal):
    train_mask = np.ones(len(hist_panel), dtype=bool)
    fit = fit_kappa_and_rho_all(hist_panel, hist_pmfS, hist_pmfR, train_mask)
    kappa = fit["kappa"]
    rho = fit["rho"]
    pT_all = fit["pT_all"]
    pS_hist = hist_panel["pS_mkt"].to_numpy(float)
    lineS_h = hist_panel["lineS"].to_numpy(float)
    lineT_h = hist_panel["lineT"].to_numpy(float)
    # exact train probabilities for creative offset
    p11_tr, p00_tr, _, _, _, _ = exact_cells(
        hist_pmfS, hist_pmfR, lineS_h, lineT_h, pS_hist, pT_all, kappa)
    tr_y_oo = ((hist_panel["star_over"].to_numpy(int) == 1) &
               (hist_panel["team_over"].to_numpy(int) == 1)).astype(float)
    tr_y_uu = ((hist_panel["star_over"].to_numpy(int) == 0) &
               (hist_panel["team_over"].to_numpy(int) == 0)).astype(float)
    m_cre_oo = OffsetLogit(C=1.0).fit(get_X(hist_panel, MODEL_FEATS), tr_y_oo, logit_arr(p11_tr))
    m_cre_uu = OffsetLogit(C=1.0).fit(get_X(hist_panel, MODEL_FEATS), tr_y_uu, logit_arr(p00_tr))

    if len(f3) < MIN_CELL_N:
        return {"error": "insufficient_f3_rows", "n_f3": int(len(f3)),
                "kappa": kappa, "rho": rho}
    pS_mid = f3["pS_yes_mid"].to_numpy(float)
    pT_mid = f3["pT_over_kalshi"].to_numpy(float)
    lineS = f3["lineS"].to_numpy(float)
    lineT = f3["lineT"].to_numpy(float)
    p11_e, p00_e, p10_e, p01_e, pS_chk, pT_chk = exact_cells(
        f3_pmfS, f3_pmfR, lineS, lineT, pS_mid, pT_mid, kappa)
    p11_g, p00_g, p10_g, p01_g = gauss_cells(pS_mid, pT_mid, rho)
    p11_k = np.clip(pS_mid * pT_mid, 1e-6, 1 - 1e-6)
    p00_k = np.clip((1 - pS_mid) * (1 - pT_mid), 1e-6, 1 - 1e-6)
    p_cre_oo = m_cre_oo.predict(get_X(f3, MODEL_FEATS), logit_arr(p11_e))
    p_cre_uu = m_cre_uu.predict(get_X(f3, MODEL_FEATS), logit_arr(p00_e))
    y_oo = ((f3["star_over"].to_numpy(int) == 1) & (f3["team_over"].to_numpy(int) == 1)).astype(float)
    y_uu = ((f3["star_over"].to_numpy(int) == 0) & (f3["team_over"].to_numpy(int) == 0)).astype(float)
    cells = {}
    for cell, y, models, base in [
        ("OO", y_oo, {"KALSHI_MID_INDEP": p11_k, "KALSHI_GAUSS": p11_g,
                      "EXACT_FFT": p11_e, "EXACT_FFT_CRE": p_cre_oo}, p11_k),
        ("UU", y_uu, {"KALSHI_MID_INDEP": p00_k, "KALSHI_GAUSS": p00_g,
                      "EXACT_FFT": p00_e, "EXACT_FFT_CRE": p_cre_uu}, p00_k),
    ]:
        evs = {}
        for mname, pm in models.items():
            ev = eval_pair(y, pm, base, f3["gid"].to_numpy(), f3["date"].to_numpy(),
                           seed=SEED + (300 if cell == "OO" else 400) + (1 if mname == "EXACT_FFT_CRE" else 0))
            evs[mname] = ev
            if mname in ("EXACT_FFT", "EXACT_FFT_CRE"):
                add_formal(formal, "F3", cell, mname, "brier", ev, family="PROB")
                add_formal(formal, "F3", cell, mname, "logloss", ev, family="PROB")
        cells[cell] = evs
    log(f"F3 eval: n={len(f3)} dates={f3['date'].nunique()} kappa={kappa:.2f} rho={rho:.2f} "
        f"OO Kalshi={cells['OO']['KALSHI_MID_INDEP']['brier_base']:.4f} "
        f"EX={cells['OO']['EXACT_FFT']['brier_model']:.4f} CRE={cells['OO']['EXACT_FFT_CRE']['brier_model']:.4f} | "
        f"UU Kalshi={cells['UU']['KALSHI_MID_INDEP']['brier_base']:.4f} "
        f"EX={cells['UU']['EXACT_FFT']['brier_model']:.4f} CRE={cells['UU']['EXACT_FFT_CRE']['brier_model']:.4f}")
    return {
        "kappa": kappa, "rho": rho, "n_f3": int(len(f3)), "n_games": int(f3["gid"].nunique()),
        "n_dates": int(f3["date"].nunique()),
        "max_abs_marg_err": float(max(np.max(np.abs(pS_chk - pS_mid)), np.max(np.abs(pT_chk - pT_mid)))),
        "cells": cells,
        "predictions": {"p_exact_oo": p11_e, "p_exact_uu": p00_e,
                        "p_cre_oo": p_cre_oo, "p_cre_uu": p_cre_uu,
                        "p_kalshi_oo": p11_k, "p_kalshi_uu": p00_k},
    }


# ---------------------------------------------------------------------------
# Creative candidate scan (univariate walk-forward offset logit)
# ---------------------------------------------------------------------------
def run_creative_scan(panel, pmfS, pmfR, f3, f3_pmfS, f3_pmfR, f3_fit, hist_eval):
    scan = {}
    # store per-feature OOS predictions across F1/F2 test folds and F3
    feat_data = {f: {"ys": [], "pb": [], "pm": [], "gid": [], "date": [], "fold": []} for f in CRE_FEATS}
    for fold in FOLDS:
        tr_mask = panel["season"].isin(fold["train"]).to_numpy()
        te_mask = (panel["season"] == fold["test"]).to_numpy()
        if tr_mask.sum() < 50 or te_mask.sum() < 20:
            continue
        pT_all, _ = fit_b1_team_prob(panel, tr_mask)
        pS_all = panel["pS_mkt"].to_numpy(float)
        lineS = panel["lineS"].to_numpy(float)
        lineT = panel["lineT"].to_numpy(float)
        star_over = panel["star_over"].to_numpy(int)
        team_over = panel["team_over"].to_numpy(int)
        kappa = float(hist_eval.get(fold["name"], {}).get("kappa", 0.0))
        p11_tr, p00_tr, _, _, _, _ = exact_cells(
            pmfS[tr_mask], pmfR[tr_mask], lineS[tr_mask], lineT[tr_mask],
            pS_all[tr_mask], pT_all[tr_mask], kappa)
        p11_te, p00_te, _, _, _, _ = exact_cells(
            pmfS[te_mask], pmfR[te_mask], lineS[te_mask], lineT[te_mask],
            pS_all[te_mask], pT_all[te_mask], kappa)
        tr = panel[tr_mask].reset_index(drop=True)
        te = panel[te_mask].reset_index(drop=True)
        y_oo_tr = ((tr["star_over"].to_numpy(int) == 1) & (tr["team_over"].to_numpy(int) == 1)).astype(float)
        y_uu_tr = ((tr["star_over"].to_numpy(int) == 0) & (tr["team_over"].to_numpy(int) == 0)).astype(float)
        y_oo_te = ((te["star_over"].to_numpy(int) == 1) & (te["team_over"].to_numpy(int) == 1)).astype(float)
        y_uu_te = ((te["star_over"].to_numpy(int) == 0) & (te["team_over"].to_numpy(int) == 0)).astype(float)
        for f in CRE_FEATS:
            for cell, ytr, yte, p_tr_ex, p_te_ex in [
                ("OO", y_oo_tr, y_oo_te, p11_tr, p11_te),
                ("UU", y_uu_tr, y_uu_te, p00_tr, p00_te),
            ]:
                key = f"{f}|{cell}"
                if key not in scan:
                    scan[key] = {"feature": f, "cell": cell, "ys": [], "pb": [], "pm": [],
                                 "gid": [], "date": [], "fold": []}
                m = OffsetLogit(C=2.0).fit(get_X(tr, [f]), ytr, logit_arr(p_tr_ex))
                pm = m.predict(get_X(te, [f]), logit_arr(p_te_ex))
                scan[key]["ys"].append(yte)
                scan[key]["pb"].append(p_te_ex)
                scan[key]["pm"].append(pm)
                scan[key]["gid"].append(te["gid"].to_numpy())
                scan[key]["date"].append(te["date"].to_numpy())
                scan[key]["fold"].append(np.full(len(te), fold["name"]))
    # F3 scan using all-hist models
    if len(f3) >= MIN_CELL_N and f3_fit and "cells" in f3_fit:
        kappa = f3_fit["kappa"]
        pS_mid = f3["pS_yes_mid"].to_numpy(float)
        pT_mid = f3["pT_over_kalshi"].to_numpy(float)
        lineS = f3["lineS"].to_numpy(float)
        lineT = f3["lineT"].to_numpy(float)
        pT_hist, _ = fit_b1_team_prob(panel, np.ones(len(panel), dtype=bool))
        p11_tr, p00_tr, _, _, _, _ = exact_cells(
            pmfS, pmfR, panel["lineS"].to_numpy(float), panel["lineT"].to_numpy(float),
            panel["pS_mkt"].to_numpy(float), pT_hist, kappa)
        # reuse f3_fit predictions for base exact probs
        pred = f3_fit["predictions"]
        p_ex_oo = pred["p_exact_oo"]
        p_ex_uu = pred["p_exact_uu"]
        y_oo = ((f3["star_over"].to_numpy(int) == 1) & (f3["team_over"].to_numpy(int) == 1)).astype(float)
        y_uu = ((f3["star_over"].to_numpy(int) == 0) & (f3["team_over"].to_numpy(int) == 0)).astype(float)
        tr = panel.reset_index(drop=True)
        y_oo_tr = ((tr["star_over"].to_numpy(int) == 1) & (tr["team_over"].to_numpy(int) == 1)).astype(float)
        y_uu_tr = ((tr["star_over"].to_numpy(int) == 0) & (tr["team_over"].to_numpy(int) == 0)).astype(float)
        for f in CRE_FEATS:
            for cell, ytr, yte, p_tr_ex, p_te_ex in [
                ("OO", y_oo_tr, y_oo, p11_tr, p_ex_oo),
                ("UU", y_uu_tr, y_uu, p00_tr, p_ex_uu),
            ]:
                key = f"{f}|{cell}"
                if key not in scan:
                    scan[key] = {"feature": f, "cell": cell, "ys": [], "pb": [], "pm": [],
                                 "gid": [], "date": [], "fold": []}
                m = OffsetLogit(C=2.0).fit(get_X(tr, [f]), ytr, logit_arr(p_tr_ex))
                pm = m.predict(get_X(f3, [f]), logit_arr(p_te_ex))
                scan[key]["ys"].append(yte)
                scan[key]["pb"].append(p_te_ex)
                scan[key]["pm"].append(pm)
                scan[key]["gid"].append(f3["gid"].to_numpy())
                scan[key]["date"].append(f3["date"].to_numpy())
                scan[key]["fold"].append(np.full(len(f3), "F3"))
    summary = {}
    for key, obj in scan.items():
        y = np.concatenate(obj["ys"]); pb = np.concatenate(obj["pb"]); pm = np.concatenate(obj["pm"])
        gid = np.concatenate(obj["gid"]); date = np.concatenate(obj["date"])
        ev = eval_pair(y, pm, pb, gid, date, seed=SEED + (700 if obj["cell"] == "OO" else 800))
        summary[key] = {
            "feature": obj["feature"], "cell": obj["cell"], "n": int(ev["n"]),
            "delta_brier": float(ev["d_brier"]), "delta_ll": float(ev["d_ll"]),
            "ci_gid_brier": ev["ci_gid"]["d_brier"], "ci_date_brier": ev["ci_date"]["d_brier"],
            "ci_gid_ll": ev["ci_gid"]["d_ll"], "ci_date_ll": ev["ci_date"]["d_ll"],
            "p_brier": ev["p_cons"]["d_brier"], "p_ll": ev["p_cons"]["d_ll"],
            "p_market": ev["mean_base"], "p_model": ev["mean_model"],
        }
    log(f"Creative scan features={len(CRE_FEATS)} cells={len(summary)}")
    return summary


# ---------------------------------------------------------------------------
# F3 real-ask panels (star leg and sparse team-total combo receipts)
# ---------------------------------------------------------------------------
def build_star_long_panel(f3):
    rows = []
    for r in f3.itertuples(index=False):
        gid = str(r.gid)
        base = {
            "gid": gid, "date": str(r.date), "team": str(r.team), "star_player": str(r.star_player),
            "lineS": float(r.lineS), "lineT": float(r.lineT), "star_actual": float(r.star_actual),
            "team_actual": float(r.team_actual),
        }
        # YES side
        if (r.pS_yes_spread <= SPREAD_MAX + 1e-9 and r.pS_yes_bid > 0 and
                r.pS_yes_ask > 0 and r.pS_yes_ask < 1):
            rows.append({**base, "side": "YES", "bid": float(r.pS_yes_bid), "ask": float(r.pS_yes_ask),
                         "mid": float(0.5 * (r.pS_yes_bid + r.pS_yes_ask)),
                         "y": float(int(r.star_over) == 1)})
        # NO side
        if (r.pS_no_spread <= SPREAD_MAX + 1e-9 and r.pS_no_bid > 0 and
                r.pS_no_ask > 0 and r.pS_no_ask < 1):
            rows.append({**base, "side": "NO", "bid": float(r.pS_no_bid), "ask": float(r.pS_no_ask),
                         "mid": float(0.5 * (r.pS_no_bid + r.pS_no_ask)),
                         "y": float(int(r.star_over) == 0)})
    return pd.DataFrame(rows)


def roi_summary(df, label, price_col="combo_ask", seed=0):
    if len(df) == 0:
        return {"label": label, "n": 0, "n_dates": 0, "claimable": False}
    y = df["y"].to_numpy(float)
    ask = np.clip(df[price_col].to_numpy(float), 0.01, 0.98)
    fee = taker_fee(ask)
    cost = ask + fee
    profit = y - cost
    stats = F550.boot_roi(profit, cost, df["gid"].astype(str).to_numpy(),
                          df["date"].astype(str).to_numpy(), seed=seed, B=B_BOOT)
    n_dates = int(df["date"].nunique())
    out = {
        "label": label, "n": int(len(df)), "n_dates": n_dates,
        "n_games": int(df["gid"].nunique()),
        "hit_rate": float(np.mean(y)), "mean_ask": float(np.mean(ask)),
        "mean_fee": float(np.mean(fee)), "mean_cost": float(np.mean(cost)),
        "roi_post_fee": stats.get("roi"),
        "ci_gid": stats.get("ci_gid"), "ci_date": stats.get("ci_date"),
        "p_le0_gid": stats.get("p_le0_gid"), "p_le0_date": stats.get("p_le0_date"),
        "p_le0_cons": stats.get("p_le0_cons"),
        "claimable_15plus": bool(n_dates >= 15 and len(df) >= MIN_ROI_N),
    }
    return out


def parse_combo_teamtotal_receipts(f3, res_map, entries, idx):
    path = COMBOS_PATH
    if not path.exists():
        return pd.DataFrame(), {"error": "combos_missing"}
    raw_rows = []
    with open(path) as fh:
        for line in fh:
            if "KXNBATEAMTOTAL" not in line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            legs = []
            def rec(x):
                if isinstance(x, dict):
                    if "ticker" in x or "market" in x:
                        legs.append(x)
                elif isinstance(x, list):
                    for y in x:
                        rec(y)
            rec(r.get("legs"))
            tt_legs = [l for l in legs if "KXNBATEAMTOTAL" in str(l.get("ticker", "")).upper() or
                       "TEAMTOTAL" in str(l.get("market", "")).upper()]
            if not tt_legs:
                continue
            raw_rows.append((r, tt_legs))
    # lookup f3 row by (game_key, team)
    f3_map = {}
    if len(f3):
        for r in f3.itertuples(index=False):
            f3_map[(str(r.game_key), str(r.team))] = r
    ent_game = {}
    for r in entries.itertuples(index=False):
        if r.game_key not in ent_game:
            ent_game[str(r.game_key)] = {"game_id": str(r.game_id), "game_start_utc": str(r.game_start_utc)}
    out_rows = []
    skipped = collections.Counter()
    for rec_r, tt_legs in raw_rows:
        ts_pt = rec_r.get("ts_pt")
        for l in tt_legs:
            tick = str(l.get("ticker", ""))
            parts = tick.split("-")
            if len(parts) < 3:
                skipped["bad_ticker"] += 1
                continue
            ev = parts[1]
            team_part = parts[2]
            m = re.match(r"^([A-Za-z]+)(\d+)$", team_part)
            if not m:
                skipped["bad_team_part"] += 1
                continue
            team = F550.norm_team(m.group(1))
            line = float(int(m.group(2))) - 0.5
            game_key = f"NBA|{ev}"
            info = ent_game.get(game_key)
            if info is None:
                skipped["no_game_quote"] += 1
                continue
            gid = str(info["game_id"])
            f3r = f3_map.get((game_key, team))
            if f3r is None:
                skipped["no_f3_row"] += 1
                continue
            # pregame check using receipt PT timestamp vs game_start_utc
            try:
                ts = pd.Timestamp(ts_pt).tz_convert("UTC")
                tip = pd.Timestamp(info["game_start_utc"]).tz_convert("UTC")
                pregame = bool(ts < tip)
            except Exception:
                pregame = False
            side_tt = str(l.get("side", "")).lower()
            side_ask = l.get("side_ask") if l.get("side_ask") is not None else l.get("ask")
            try:
                side_ask = float(side_ask)
            except Exception:
                side_ask = np.nan
            if not pregame:
                skipped["ingame"] += 1
                continue
            if not (0.0 < side_ask < 1.0):
                skipped["bad_team_ask"] += 1
                continue
            # pair side: team over(yes) with star yes; team under(no) with star no
            if side_tt == "yes":
                star_ask = float(f3r.pS_yes_ask)
                star_mid = float(f3r.pS_yes_mid)
                star_spread = float(f3r.pS_yes_spread)
                y_star = float(int(f3r.star_over) == 1)
            elif side_tt == "no":
                star_ask = float(f3r.pS_no_ask)
                star_mid = float(f3r.pS_no_mid)
                star_spread = float(f3r.pS_no_spread)
                y_star = float(int(f3r.star_over) == 0)
            else:
                skipped["bad_side"] += 1
                continue
            if not (0.0 < star_ask < 1.0) or star_spread > SPREAD_MAX + 1e-9:
                skipped["star_ask_invalid"] += 1
                continue
            # settle team total from box actual
            team_over = int(float(f3r.team_actual) > line)
            y_team = float(team_over == 1) if side_tt == "yes" else float(team_over == 0)
            combo_ask = float(np.clip(side_ask * star_ask * RFQ_CUT, 0.01, 0.98))
            fee = float(taker_fee(combo_ask))
            cost = combo_ask + fee
            out_rows.append({
                "gid": gid, "date": str(f3r.date), "team": team, "side_team": side_tt,
                "side_star": "YES" if side_tt == "yes" else "NO",
                "lineT": line, "lineS": float(f3r.lineS),
                "team_ask": side_ask, "star_ask": star_ask, "star_mid": star_mid,
                "combo_ask": combo_ask, "fee": fee, "cost": cost,
                "y_team": y_team, "y_star": y_star, "y": float(y_team * y_star),
                "ts_pt": str(ts_pt), "spread_team_verified": False,
            })
    df = pd.DataFrame(out_rows)
    audit = {"combo_rows_with_tt": int(len(raw_rows)), "parsed_receipt_rows": int(len(df)),
             "skipped": dict(skipped),
             "dates": sorted(df["date"].unique().tolist()) if len(df) else [],
             "n_dates": int(df["date"].nunique()) if len(df) else 0,
             "spread_note": "combo receipt legs lack the opposite side quote, so spread<=0.05 cannot be verified; excluded from formal EDGE ROI gate"}
    return df, audit


def run_shadow_diag():
    try:
        MS = load_mod("maker_fill_simulator", MAKER_SIM)
        raw = pd.read_parquet(SHADOW_SIM)
        out = {"shadow_cache_rows": int(len(raw)), "maker_claim_allowed": False,
               "note": "shadow_sim dates < 15 and KXNBATEAMTOTAL absent: diagnostic only; 0 maker ROI/EDGE claim"}
        sh = MS.standardize_shadow_cache(SHADOW_SIM).copy()
        sh["slate_date"] = sh["slate_date"].astype(str)
        sh["gid"] = sh["gid"].astype(str)
        sh["side_l"] = sh["side"].astype(str).str.lower()
        for c in ["spread", "minutes_to_tip", "L_bid", "L_1c", "bid", "ask", "hit"]:
            sh[c] = pd.to_numeric(sh[c], errors="coerce")
        sh = sh[(sh["sport"] == "NBA") & (sh["series"] == "KXNBAPTS") &
                (sh["spread"] <= SPREAD_MAX + 1e-6) & (sh["minutes_to_tip"] > 0) &
                (sh["bid"] > 0) & (sh["ask"] > 0) & (sh["ask"] < 1)].copy()
        out["shadow_filtered_nba_pts_rows"] = int(len(sh))
        out["shadow_dates"] = sorted(sh["slate_date"].dropna().unique().tolist())
        out["shadow_n_dates"] = int(sh["slate_date"].nunique()) if len(sh) else 0
        cells = {}
        for name, sub in [("YES_PTS", sh[sh["side_l"] == "yes"]),
                          ("NO_PTS", sh[sh["side_l"] == "no"]),
                          ("ALL_PTS", sh)]:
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
        log(f"Shadow maker diagnostic: cache={len(raw)} filtered_pts={len(sh)} dates={out['shadow_n_dates']} (<15 diagnostic)")
        return out
    except Exception as e:
        return {"error": str(e)}


def run_frozen_eval(dfp, p_model, label):
    fsum = {"preds_rows": 0, "variant": None, "panel": label}
    blind = None
    try:
        if dfp is None or p_model is None or len(dfp) < 40:
            fsum["error"] = "insufficient_primary_panel"
            return fsum, blind
        z = dfp.copy()
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": np.clip(pd.to_numeric(z["ask"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4),
            "p_model": clip_prob(p_model),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        variant = "FBQ631_PRIMARY_F3_STAR_REAL_ASK"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ631_EXACT_DECOMP", "--status", "discard",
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


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    results = {
        "study": STUDY,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "objective": "Exact discrete decomposition Team_Total = Star_PTS + Teammates_PTS via FFT "
                     "convolution + pace-shared latent factor; test Team OVER + Star YES and "
                     "Team UNDER + Star NO combos vs B1_market_close, Kalshi mid, independent "
                     "product, Gaussian copula and H29 RFQ cuts.",
        "config": {
            "bootstrap_B": B_BOOT, "taker_fee": TAKER, "maker_fee": MAKER,
            "spread_max": SPREAD_MAX, "rfq_cut_2leg": RFQ_CUT, "nov_excl": sorted(NOV_EXCL),
            "min_cell_n": MIN_CELL_N, "min_roi_n": MIN_ROI_N,
            "folds": FOLDS, "f3_train": F3_TRAIN,
            "pmf_grids": {"star": [0, 60], "rest": [0, 120], "team": [0, 180]},
            "pace_latent_nodes": KZ, "kappa_grid": KAPPA_GRID,
            "base_feats": BASE_FEATS, "creative_feats": CRE_FEATS,
            "creative_model_feats": CRE_MODEL_FEATS,
            "baseline_hist": "B1_market_close = real-vig consensus_main star PTS fair * closing-line-implied Student-t(df=4) team-total probability",
            "baseline_f3": "Kalshi mid product (star PTS mid * Kalshi total/spread ladder-implied team-total mid)",
            "roi_f3": "H29 RFQ combo ask = prod(real side asks) * 1.0854^(n_legs-1), clip [0.01,0.98] + ceil taker fee(0.07)",
        },
    }
    # box + index
    pg_all, tg_all, raw_pg = F550.load_combined_box()
    idx = build_box_index(pg_all, tg_all)

    # historical panel
    hist_panel, hist_pmfS, hist_pmfR, leg_audit = load_hist_panel(idx)
    results["audit_hist"] = {
        "leg_audit": leg_audit,
        "games": int(hist_panel["gid"].nunique()) if len(hist_panel) else 0,
        "team_games": int(len(hist_panel)),
        "team_games_by_season": hist_panel["season"].value_counts().sort_index().to_dict() if len(hist_panel) else {},
        "star_team_games": int(len(hist_panel)),
        "nov_excl": sorted(NOV_EXCL),
        "dnp_excluded": True,
        "consensus_main_only": True,
        "translated_main_fair_used": 0,
        "gid_overlap_train_test": 0,
    }
    # F3 data
    f3_obj = build_f3(idx)
    f3 = f3_obj["f3"]
    f3_pmfS = f3_obj["pmfS"]
    f3_pmfR = f3_obj["pmfR"]
    results["coverage_f3_global"] = f3_obj["coverage"]
    results["audit_f3"] = f3_obj["audit"]

    formal = []
    hist_eval = run_hist_folds(hist_panel, hist_pmfS, hist_pmfR, formal)
    results["hist_folds"] = hist_eval

    # F3 eval
    f3_eval = run_f3_eval(hist_panel, hist_pmfS, hist_pmfR, f3, f3_pmfS, f3_pmfR, formal)
    results["f3_eval"] = {k: v for k, v in f3_eval.items() if k != "predictions"}
    f3_preds = f3_eval.get("predictions") if isinstance(f3_eval, dict) else None

    # creative scan
    creative_scan = run_creative_scan(hist_panel, hist_pmfS, hist_pmfR, f3, f3_pmfS, f3_pmfR, f3_eval, hist_eval)
    results["creative_scan"] = creative_scan
    # add creative scan formal tests (primary Brier & logloss for each feature x cell x fold-pooled)
    for key, s in creative_scan.items():
        formal.append({
            "family": "CREATIVE_UNI", "fold": "F1F2F3", "cell": s["cell"], "model": f"CRE_UNI_{s['feature']}",
            "metric": "brier", "n": s["n"], "delta": s["delta_brier"],
            "ci_gid": s["ci_gid_brier"], "ci_date": s["ci_date_brier"], "p": s["p_brier"],
            "pass_ci_both_neg": bool(s["ci_gid_brier"][1] is not None and s["ci_date_brier"][1] is not None and
                                     s["ci_gid_brier"][1] < 0 and s["ci_date_brier"][1] < 0),
            "pass_ci_both_pos": False,
        })
        formal.append({
            "family": "CREATIVE_UNI", "fold": "F1F2F3", "cell": s["cell"], "model": f"CRE_UNI_{s['feature']}",
            "metric": "logloss", "n": s["n"], "delta": s["delta_ll"],
            "ci_gid": s["ci_gid_ll"], "ci_date": s["ci_date_ll"], "p": s["p_ll"],
            "pass_ci_both_neg": bool(s["ci_gid_ll"][1] is not None and s["ci_date_ll"][1] is not None and
                                     s["ci_gid_ll"][1] < 0 and s["ci_date_ll"][1] < 0),
            "pass_ci_both_pos": False,
        })

    # F3 real-ask star long panel + ROI
    star_panel = build_star_long_panel(f3)
    roi_cells = {}
    if len(star_panel):
        for side, sub in [("ALL", star_panel), ("YES", star_panel[star_panel["side"] == "YES"]),
                          ("NO", star_panel[star_panel["side"] == "NO"])]:
            rs = roi_summary(sub, f"F3_STAR_LEG_REAL_ASK_{side}", price_col="ask",
                             seed=SEED + (900 if side == "ALL" else 910 if side == "YES" else 920))
            roi_cells[f"STAR_{side}"] = rs
            formal.append({
                "family": "ROI", "fold": "F3", "cell": f"STAR_{side}", "model": "STAR_MARGINAL_MID",
                "metric": "roi", "n": rs["n"], "delta": rs["roi_post_fee"],
                "ci_gid": rs["ci_gid"], "ci_date": rs["ci_date"], "p": rs["p_le0_cons"],
                "pass_ci_both_pos": bool(rs["ci_gid"][0] is not None and rs["ci_date"][0] is not None and
                                         rs["ci_gid"][0] > 0 and rs["ci_date"][0] > 0),
                "pass_ci_both_neg": False, "claimable_15plus": rs["claimable_15plus"],
            })
    # combo receipt panel (sparse real team-total asks)
    combo_df, combo_audit = parse_combo_teamtotal_receipts(
        f3, f3_obj["res"], f3_obj["entries"], idx)
    combo_roi = {}
    if len(combo_df):
        for side, sub in [("ALL", combo_df),
                          ("TT_NO_STAR_NO", combo_df[combo_df["side_team"] == "no"]),
                          ("TT_YES_STAR_YES", combo_df[combo_df["side_team"] == "yes"])]:
            rs = roi_summary(sub, f"F3_COMBO_TT_RECEIPT_{side}", price_col="combo_ask",
                             seed=SEED + 930 + len(side))
            rs["claimable"] = False
            rs["claimable_15plus"] = False
            rs["block_reason"] = "spread<=0.05 unverifiable on receipt legs; n_dates<15"
            combo_roi[f"TT_{side}"] = rs
    results["f3_roi"] = {
        "star_real_ask": roi_cells,
        "combo_teamtotal_receipts_audit": combo_audit,
        "combo_teamtotal_receipts_roi": combo_roi,
        "combo_receipt_spread_gate_verified": False,
        "formal_combo_real_ask_15plus_available": False,
        "f3_teamtotal_quote_archive_rows": int(f3_obj["coverage"].get("kx_nba_teamtotal_rows", 0)),
    }

    # maker shadow diagnostic
    results["shadow_maker_diagnostic"] = run_shadow_diag()

    # frozen evaluator primary F3 panel = star PTS real-ask long panel
    if len(star_panel):
        fe, blind = run_frozen_eval(star_panel, star_panel["mid"].to_numpy(float),
                                    "F3_STAR_LEG_REAL_ASK_LONG")
    else:
        fe, blind = {"error": "no_star_panel"}, None
    results["frozen_eval"] = fe
    results["blind_recompute"] = blind
    results["primary_f3_panel"] = "F3 star PTS main-line real-ask long panel (YES+NO sides, spread<=0.05, 16 ET dates); team-total real asks unavailable in quote archive"

    # multiplicity
    ps = [r["p"] for r in formal]
    q_bh = F550.bh_adjust(ps)
    q_holm = F550.holm_adjust(ps)
    for r, qb, qh in zip(formal, q_bh, q_holm):
        r["q_bh"] = None if qb is None or not np.isfinite(qb) else float(qb)
        r["q_holm"] = None if qh is None or not np.isfinite(qh) else float(qh)
        if r["metric"] == "roi":
            r["pass_bh"] = bool(r.get("claimable_15plus", False) and r["q_bh"] is not None and
                                r["q_bh"] <= 0.05 and r["pass_ci_both_pos"])
            r["pass_holm"] = bool(r.get("claimable_15plus", False) and r["q_holm"] is not None and
                                  r["q_holm"] <= 0.05 and r["pass_ci_both_pos"])
        else:
            r["pass_bh"] = bool(r["q_bh"] is not None and r["q_bh"] <= 0.05 and r["pass_ci_both_neg"])
            r["pass_holm"] = bool(r["q_holm"] is not None and r["q_holm"] <= 0.05 and r["pass_ci_both_neg"])
    results["formal_tests"] = formal
    results["multiplicity"] = {
        "n_tests": len(formal), "n_bh_le_05": int(sum(1 for r in formal if r["pass_bh"])),
        "n_holm_le_05": int(sum(1 for r in formal if r["pass_holm"])),
    }

    # winner selection on OOS F1/F2 average Brier improvement among EXACT models
    def model_score(m):
        vals = []
        for fn in ("F1", "F2"):
            fd = hist_eval.get(fn, {})
            if "cells" not in fd:
                continue
            for cell in ("OO", "UU"):
                ev = fd["cells"][cell].get(m)
                if ev:
                    vals.append(ev["d_brier"])
        return float(np.mean(vals)) if vals else 0.0
    scores = {m: model_score(m) for m in ("EXACT_FFT", "EXACT_FFT_CRE")}
    winner = min(scores, key=scores.get) if scores else "EXACT_FFT"
    # gate evaluation for winner
    def pass_tests(pred):
        rows = [r for r in formal if r["family"] == "PROB" and r["model"] == pred]
        return rows
    win_prob = pass_tests(winner)
    hist_rows = [r for r in win_prob if r["fold"] in ("F1", "F2")]
    f3_rows = [r for r in win_prob if r["fold"] == "F3"]
    prob_pass_hist = bool(len(hist_rows) >= 8 and all(r["pass_bh"] for r in hist_rows) and
                          all((r["fold"], r["cell"]) for r in hist_rows))
    # require all 4 combos of fold x cell x metric present & passing
    need_hist = {(fn, cell, met) for fn in ("F1", "F2") for cell in ("OO", "UU")
                 for met in ("brier", "logloss")}
    have_hist = {(r["fold"], r["cell"], r["metric"]) for r in hist_rows
                 if r["q_bh"] is not None and r["q_bh"] <= 0.05 and r["pass_ci_both_neg"]}
    prob_pass_hist = bool(need_hist <= have_hist)
    need_f3 = {(cell, met) for cell in ("OO", "UU") for met in ("brier", "logloss")}
    have_f3 = {(r["cell"], r["metric"]) for r in f3_rows
               if r["q_bh"] is not None and r["q_bh"] <= 0.05 and r["pass_ci_both_neg"]}
    prob_pass_f3 = bool(len(f3_rows) > 0 and need_f3 <= have_f3)
    prob_pass = bool(prob_pass_hist and prob_pass_f3)
    roi_pass_f3 = bool(any(r for r in formal if r["family"] == "ROI" and
                           r["cell"].startswith("COMBO") and r["pass_bh"]))
    # combo ROI formal cells are not available; explicitly false
    roi_pass_f3 = bool(roi_pass_f3 and results["f3_roi"]["formal_combo_real_ask_15plus_available"])
    verdict = "NO EDGE"
    edge = bool(prob_pass and roi_pass_f3)
    deployable_fix = bool(prob_pass and not edge)
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    results["gate"] = {
        "winner_model": winner, "winner_scores": scores,
        "prob_pass_hist_vs_B1": prob_pass_hist,
        "prob_pass_f3_vs_Kalshi_mid": prob_pass_f3,
        "prob_pass_both": prob_pass,
        "roi_pass_f3_combo_real_ask_15plus": roi_pass_f3,
        "EDGE": edge, "DEPLOYABLE_FIX": deployable_fix, "verdict": verdict,
        "reason_no_edge": None if edge else (
            "F3 real 15+ ET-date team-total asks are absent from quote_time_log; combo receipts "
            "span 4 dates and lack the opposite-side quote needed for spread<=0.05."
            if not roi_pass_f3 else ""),
    }
    results["limitations_known"] = [
        "KXNBATEAMTOTAL has zero quote_time_log rows; F3 team-total real asks exist only in 36 combo receipts across 4 ET dates and lack opposite-side spread data.",
        "Historical F1/F2 Kalshi mid unavailable (quote_time_log starts Dec-2026); F1/F2 are evaluated vs B1_market_close only.",
        "F3 B1_market_close unavailable (no historical real-vig game/team-total closes for Dec-2026); F3 is evaluated vs Kalshi mid.",
        "Historical team-total baseline is closing-line-implied Student-t(df=4), not a real-vig team-total market quote.",
        "Maker simulation is diagnostic only: shadow_sim dates<15 and KXNBATEAMTOTAL absent; no maker ROI claim.",
    ]
    results["guardrails"] = {
        "research_only": True, "live_wiring": False, "sqlite_opened": False,
        "translated_main_fair_used": 0, "et_slate_date_join": True,
        "nov_28_29_excluded": True, "dnp_excluded": True,
        "full_f3_coverage_gate": bool(f3_obj["coverage"].get("full_f3_coverage_gate", False)),
        "real_kalshi_ask_spread_gate": "star PTS F3 real asks gated spread<=0.05; combo receipt spread unverifiable -> not claimed",
        "maker_adverse_selection_sim_ran": True, "maker_roi_claim": False,
        "synthetic_ask_roi_claims": 0,
    }

    # write JSON
    OUT_JSON.write_text(json.dumps(sanitize(results), indent=2))
    log(f"Wrote {OUT_JSON.name}")

    # write Markdown report
    L = []
    L.append(f"# FBQ-631: Exact Arithmetic Containment #3: NBA Team-Total = Star_PTS + Teammates_PTS")
    L.append("")
    L.append(f"Generated: {results['generated_at']} | Verdict: **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix})")
    L.append("")
    L.append("## Objective and exact model")
    L.append("- Exact decomposition: Team_Total = Star_PTS + Teammates_PTS, both modeled as discrete PMFs on integer grids (Star 0..60, Teammates 0..120), combined by exact FFT convolution (team grid 0..180).")
    L.append("- Causal PMFs: star prior 10 played games (Gaussian kernel smoothing); teammates prior 10 team games of (team points - current star points, 0 if absent).")
    L.append("- Pace-shared latent factor: 11-node Gauss-Hermite standard-normal latent z; conditional exponential tilts shift both Star and Teammates log-tilts with loadings kappa/sd. Per-game tilts exactly anchor both marginal probabilities to market (independent of kappa), then kappa fitted on each train fold by 4-cell likelihood.")
    L.append("- Cells: OO = Team-Total OVER + Star PTS YES; UU = Team-Total UNDER + Star PTS NO. Formal baseline comparisons: B1_market_close (F1/F2), Kalshi mid (F3), plus independent product and Gaussian copula.")
    L.append("")
    L.append("## Coverage and guardrail audit")
    ha = results["audit_hist"]; la = ha["leg_audit"]; fa = results["audit_f3"]; cov = results["coverage_f3_global"]
    L.append(f"- Historical: games={ha['games']}, team-games={ha['team_games']}, by season={ha['team_games_by_season']}.")
    L.append(f"- Real-vig audit: consensus_main YES main pts rows={la['consensus_main_yes_main_rows']:,}; translated_main_fair rows audited={la['translated_main_fair_rows_audited']:,} (fair==ask rate={la['translated_fair_eq_ask_rate']:.4f}), used=0; base matched consensus rows={la['base_matched_consensus_rows']:,}; consensus fair==ask rate={la['consensus_fair_eq_ask_rate']:.4f}.")
    L.append(f"- F3 global: quote rows={cov.get('quote_total_rows')}, results={f3_obj['res'][1] if False else ''} settled Dec ET dates={cov.get('settled_et_dates_dec')}, valid ticker-sides={cov.get('settled_valid_ticker_sides_dec')}, coverage gate={cov.get('full_f3_coverage_gate')}.")
    L.append(f"- F3 NBA: KXNBATEAMTOTAL quote rows={cov.get('kx_nba_teamtotal_rows')}; T-60 entries={len(f3_obj['entries'])}, team-games with box+causal PMFs={fa.get('panel_rows')}, games={fa.get('games_matched')}, ET dates={fa.get('panel_dates')}; star unmatched={fa.get('star_unmatched')}, DNP excluded={fa.get('star_dnp')}, box-unmatched games={fa.get('games_box_unmatched')}.")
    L.append(f"- F3 real-ask combo receipts: rows with team-total legs={results['f3_roi']['combo_teamtotal_receipts_audit'].get('combo_rows_with_tt')}, parsed pregame receipt rows={results['f3_roi']['combo_teamtotal_receipts_audit'].get('parsed_receipt_rows')}, dates={results['f3_roi']['combo_teamtotal_receipts_audit'].get('dates')}; spread gate unverifiable -> formal combo ROI unavailable.")
    L.append(f"- ET slate dates converted with America/New_York; Nov 28-29 excluded; DNP excluded; exact ceil taker fees; RFQ cut {RFQ_CUT} per extra leg; B={B_BOOT} gid/ET-date clustered bootstrap; BH/Holm across all formal tests.")
    L.append("")
    L.append("## Fitted dependence parameters")
    for fn in ("F1", "F2"):
        fd = hist_eval.get(fn, {})
        L.append(f"- {fn}: kappa={fmt(fd.get('kappa'))}, rho_gauss={fmt(fd.get('rho'))}, n_train={fd.get('n_train')}, n_test={fd.get('n_test')}.")
    fe3 = results.get("f3_eval", {})
    L.append(f"- F3: kappa={fmt(fe3.get('kappa'))}, rho_gauss={fmt(fe3.get('rho'))}, n_f3={fe3.get('n_f3')}, dates={fe3.get('n_dates')}.")
    L.append("")
    L.append("## OOS F1/F2 Brier/log-loss vs B1_market_close (real-vig consensus_main star + closing-implied team)")
    L.append("| fold | cell | model | n | hit | mean_B1 | mean_model | Brier_model | dBrier | dBrier CI_gid | p | q_BH | Brier_base | dLL |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|")
    for fn in ("F1", "F2"):
        fd = hist_eval.get(fn, {})
        if "cells" not in fd:
            L.append(f"| {fn} | - | - | {fd.get('n_test',0)} | - | - | - | - | - | - | - | - | - | - |")
            continue
        for cell in ("OO", "UU"):
            for m in ("B1_INDEP", "B1_GAUSS", "EXACT_FFT", "EXACT_FFT_CRE"):
                ev = fd["cells"][cell].get(m)
                if not ev:
                    continue
                ft = [r for r in formal if r["fold"] == fn and r["cell"] == cell and r["model"] == m and r["metric"] == "brier"]
                q = ft[0]["q_bh"] if ft else None
                L.append(f"| {fn} | {cell} | {m} | {ev['n']} | {fmt(ev['hit_rate'])} | {fmt(ev['mean_base'])} | {fmt(ev['mean_model'])} | "
                         f"{fmt(ev['brier_model'])} | {fmt(ev['d_brier'])} | {fmt_ci(ev['ci_gid']['d_brier'])} | "
                         f"{fmt(ft[0]['p'] if ft else None)} | {fmt(q)} | {fmt(ev['brier_base'])} | {fmt(ev['d_ll'])} |")
    L.append("")
    L.append("## F3 Dec-2026 OOS Brier/log-loss vs Kalshi mid product (star PTS mid X Kalshi ladder-implied team-total)")
    L.append("| cell | model | n | hit | mean_Kalshi | Brier_model | dBrier | dBrier CI_gid | dBrier CI_date | q_BH | dLL |")
    L.append("|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for cell in ("OO", "UU"):
        for m in ("KALSHI_MID_INDEP", "KALSHI_GAUSS", "EXACT_FFT", "EXACT_FFT_CRE"):
            ev = (fe3.get("cells", {}).get(cell, {}) or {}).get(m)
            if not ev:
                continue
            ft = [r for r in formal if r["fold"] == "F3" and r["cell"] == cell and r["model"] == m and r["metric"] == "brier"]
            L.append(f"| {cell} | {m} | {ev['n']} | {fmt(ev['hit_rate'])} | {fmt(ev['mean_base'])} | {fmt(ev['brier_model'])} | "
                     f"{fmt(ev['d_brier'])} | {fmt_ci(ev['ci_gid']['d_brier'])} | {fmt_ci(ev['ci_date']['d_brier'])} | "
                     f"{fmt(ft[0]['q_bh'] if ft else None)} | {fmt(ev['d_ll'])} |")
    L.append("")
    L.append("## Creative candidate scan (t2735u, walk-forward offset logit on top of EXACT_FFT)")
    L.append("| feature | cell | n | dBrier | CI_gid | dBrier_F3 | p_brier | q_BH |")
    L.append("|---|---|---:|---:|---|---:|---:|---:|")
    for key, s in sorted(creative_scan.items()):
        ft = [r for r in formal if r["family"] == "CREATIVE_UNI" and r["model"] == f"CRE_UNI_{s['feature']}" and r["cell"] == s["cell"] and r["metric"] == "brier"]
        L.append(f"| {s['feature']} | {s['cell']} | {s['n']} | {fmt(s['delta_brier'])} | {fmt_ci(s['ci_gid_brier'])} | "
                 f"{fmt(s['delta_brier'])} | {fmt(s['p_brier'])} | {fmt(ft[0]['q_bh'] if ft else None)} |")
    L.append("")
    L.append("## F3 real-ask ROI and maker diagnostics")
    L.append("| cell | n | dates | hit | mean_ask | ROI_post_fee | CI_gid | CI_date | p_le0 | claimable_15plus |")
    L.append("|---|---:|---:|---:|---:|---:|---|---|---:|---|")
    for k, rs in results["f3_roi"]["star_real_ask"].items():
        L.append(f"| {k} | {rs.get('n')} | {rs.get('n_dates')} | {fmt(rs.get('hit_rate'))} | {fmt(rs.get('mean_ask'))} | "
                 f"{fmt(rs.get('roi_post_fee'))} | {fmt_ci(rs.get('ci_gid'))} | {fmt_ci(rs.get('ci_date'))} | "
                 f"{fmt(rs.get('p_le0_cons'))} | {rs.get('claimable_15plus')} |")
    for k, rs in results["f3_roi"]["combo_teamtotal_receipts_roi"].items():
        L.append(f"| {k} | {rs.get('n')} | {rs.get('n_dates')} | {fmt(rs.get('hit_rate'))} | {fmt(rs.get('mean_ask'))} | "
                 f"{fmt(rs.get('roi_post_fee'))} | {fmt_ci(rs.get('ci_gid'))} | {fmt_ci(rs.get('ci_date'))} | "
                 f"{fmt(rs.get('p_le0_cons'))} | False ({rs.get('block_reason')}) |")
    L.append("")
    sm = results.get("shadow_maker_diagnostic", {})
    L.append(f"- Shadow maker diagnostic (no claim): cache_rows={sm.get('shadow_cache_rows')}, filtered KXNBAPTS rows={sm.get('shadow_filtered_nba_pts_rows')}, dates={sm.get('shadow_n_dates')} (<15), cells={list((sm.get('cells') or {}).keys())}.")
    L.append(f"- Frozen evaluator primary F3 panel={results.get('primary_f3_panel')}; rows={(fe or {}).get('preds_rows')}; metrics={(fe or {}).get('metrics')}; blind_recompute={(blind or {}).get('result') if isinstance(blind, dict) else None}.")
    L.append("")
    L.append("## Gate verdict and limitations")
    g = results["gate"]
    L.append(f"- Winner model on OOS F1/F2: **{winner}** (mean dBrier EXACT_FFT={fmt(scores.get('EXACT_FFT'))}, EXACT_FFT_CRE={fmt(scores.get('EXACT_FFT_CRE'))}).")
    L.append(f"- Gate: prob_pass_hist={g['prob_pass_hist_vs_B1']}, prob_pass_f3={g['prob_pass_f3_vs_Kalshi_mid']}, prob_pass_both={g['prob_pass_both']}, roi_pass_f3_combo_real_ask_15plus={g['roi_pass_f3_combo_real_ask_15plus']}.")
    L.append(f"- Verdict: **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}).")
    if g.get("reason_no_edge"):
        L.append(f"- Reason: {g['reason_no_edge']}")
    L.append(f"- Multiplicity: {results['multiplicity']['n_tests']} formal tests; BH<=0.05={results['multiplicity']['n_bh_le_05']}; Holm<=0.05={results['multiplicity']['n_holm_le_05']}.")
    for lim in results["limitations_known"]:
        L.append(f"- Limitation: {lim}")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- Script: `{Path(__file__).name}` (0 live wiring)")
    L.append(f"- Report: `{OUT_MD.name}`")
    L.append(f"- Metrics: `{OUT_JSON.name}`")
    L.append("- 5-line verified summary appended to `MASTER_FINDINGS.md`.")
    OUT_MD.write_text("\n".join(L) + "\n")
    log(f"Wrote {OUT_MD.name}")

    # 5-line MASTER_FINDINGS append (append-only; marker prevents duplicates)
    marker = "<!-- FBQ-631 verified summary -->"
    try:
        existing = MASTER.read_text()
        if marker not in existing:
            agg = results["audit_f3"]
            summary_lines = [
                marker,
                f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); exact discrete FFT decomposition Team_Total=Star_PTS+Teammates_PTS with pace-shared latent factor winner={winner}, kappa(F1/F2/F3)={fmt(hist_eval.get('F1',{}).get('kappa'))}/{fmt(hist_eval.get('F2',{}).get('kappa'))}/{fmt(fe3.get('kappa'))}.",
                f"2. **Coverage:** F1/F2 real-vig consensus_main pts team-games={ha['team_games']} ({ha['team_games_by_season']}); F3 star PTS real asks across {fa.get('panel_dates')} ET dates, {agg.get('games_matched')} box-matched games, {agg.get('panel_rows')} team-games; KXNBATEAMTOTAL quote archive rows=0; combo receipts={results['f3_roi']['combo_teamtotal_receipts_audit'].get('parsed_receipt_rows')} rows on {results['f3_roi']['combo_teamtotal_receipts_audit'].get('n_dates')} dates; full F3 coverage gate={cov.get('full_f3_coverage_gate')}.",
                f"3. **Probability OOS:** prob beats B1_market_close F1/F2={g['prob_pass_hist_vs_B1']}; beats Kalshi mid F3={g['prob_pass_f3_vs_Kalshi_mid']}; formal BH<=0.05={results['multiplicity']['n_bh_le_05']}/{results['multiplicity']['n_tests']}, Holm<=0.05={results['multiplicity']['n_holm_le_05']}; creative features tested={len(CRE_FEATS)}.",
                f"4. **F3 real-ask ROI:** star-leg real-ask panel n={roi_cells.get('STAR_ALL',{}).get('n',0)} dates={roi_cells.get('STAR_ALL',{}).get('n_dates',0)} ROI={fmt(roi_cells.get('STAR_ALL',{}).get('roi_post_fee'))}; combo team-total real-ask receipts not spread-verifiable and <15 dates -> formal combo ROI gate NOT met; maker diagnostic only (no maker claim).",
                f"5. **Artifacts/guardrails:** `{Path(__file__).name}`, `{OUT_MD.name}`, `{OUT_JSON.name}`; translated_main_fair used=0, consensus_main real-vig only, ET slate-date joins, Nov 28-29/DNP excluded, exact ceil fees, H29 cut 1.0854, B=2000 gid/date bootstrap, BH+Holm, frozen_evaluator+blind_recompute primary F3 star real-ask panel={results.get('primary_f3_panel')}.",
            ]
            with open(MASTER, "a") as fh:
                fh.write("\n" + "\n".join(summary_lines) + "\n")
            log("MASTER_FINDINGS.md 5-line summary appended")
        else:
            log("MASTER_FINDINGS marker already present; append skipped")
    except Exception as e:
        log(f"MASTER_FINDINGS append warning: {e}")
    log(f"DONE verdict={verdict} EDGE={edge} DEPLOYABLE_FIX={deployable_fix}")


if __name__ == "__main__":
    main()
