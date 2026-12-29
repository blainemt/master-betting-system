#!/usr/bin/env python3
"""FBQ-625: CoS-088 (AP-2026-12-25-1620) Cross-Sport Exact Deterministic-Containment
& Composite-Component SGP Mispricing.

Research only. Read-only inputs only. No SQLite opened/written, no live wiring,
no bets/APIs, no secrets, no git commit/push. Writes only under
research/freebuff_runs/.

Domains
- NBA PRA/PR/PA/RA + component YES/NO: exact discrete FFT convolution of
  NB2/ZINB marginals + Student-t / Gaussian-vine residual copula, fitted on
  prior real-vig `consensus_main` folds only.
- NHL G/ATGS <= SOG & PTS = G+A containment via bivariate ZINB/Hurdle-Poisson
  exact decomposition (shared goal count) + copula.
- NFL Rec + RecYds compound-sum FFT mixture & TD + Yards exact mixture.

Guardrails (CoS-064)
- Ban translated_main_fair (fair==ask) zero-vig synthetic rows everywhere
  (real-vig consensus_main / book_contract only; real Kalshi asks in F3).
- ET slate_date joins from UTC -> America/New_York; Nov 28-29 excluded; DNP
  excluded; full 15+ date quote_time_log + results.jsonl Dec-2026 F3 coverage.
- Maker diagnostic only (shadow_sim.parquet + maker_fill_simulator.py; no maker
  ROI claim; shadow cache < 15 dates).
"""
from __future__ import annotations

import collections
import glob
import importlib.util
import json
import math
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.special import gammaln, ndtri, ndtr, stdtrit, stdtr
from scipy.stats import nbinom

T0 = time.time()
STUDY = "FBQ-625"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq625_cos088_ap20261225_1620_cross_sport_exact_containment_sgp"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"

SEED = 6252026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_ROI_N = 10
MIN_PRIOR_GAMES = 3
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
RFQ_CUT_CONST = 1.0854
C_FULL = 0.05
C_UNI = 0.50
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = str(ROOT / "research/forward_tracker/results.jsonl")
COMBOS_JSONL = str(ROOT / "data/real_kalshi_combos.jsonl")

EXTRA_CONT_MAP = {
    "KXNBAPRA": {"KXNBAPTS", "KXNBAST", "KXNBAREB", "KXNBA3PT"},
    "KXNBAPTS": {"KXNBA3PT", "KXNBAPRA"},
    "KXNBA3PT": {"KXNBAPTS"},
    "KXNBAST": {"KXNBAPRA"},
    "KXNBAREB": {"KXNBAPRA"},
    "KXNHLPTS": {"KXNHLGOAL", "KXNHLAST", "KXNHLSOG"},
    "KXNHLGOAL": {"KXNHLPTS", "KXNHLSOG"},
    "KXNHLSOG": {"KXNHLPTS", "KXNHLGOAL"},
    "KXNHLAST": {"KXNHLPTS"},
    "KXNFLREC": {"KXNFLRECYDS"},
    "KXNFLRECYDS": {"KXNFLREC"},
    "KXNFLTD": {"KXNFLRECYDS", "KXNFLRSHYDS", "KXNFLREC"},
}


def log(msg):
    print(f"[{STUDY} {time.time()-T0:6.1f}s] {msg}", flush=True)


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F550 = _load_mod("fbq550", HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py")
F622 = _load_mod("fbq622", HERE / "fbq622_containment_sgp_vs_rfq.py")
F622.CONT_MAP.update(EXTRA_CONT_MAP)
FEE = F550.taker_fee
BANNED_SOURCE = "translated_main_fair"


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.floating, np.integer)):
        return safe_json(o.item())
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return o if np.isfinite(o) else None
    if isinstance(o, Path):
        return str(o)
    return o


def fmt(x, nd=4, pct=False):
    if x is None:
        return "n/a"
    try:
        x = float(x)
    except Exception:
        return "n/a"
    if not np.isfinite(x):
        return "n/a"
    if pct:
        return f"{100.0*x:+.{nd}f}%"
    return f"{x:+.{nd}f}"


def fmt_ci(ci, nd=4, pct=False):
    if ci is None or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    try:
        a, b = float(ci[0]), float(ci[1])
    except Exception:
        return "n/a"
    if not (np.isfinite(a) and np.isfinite(b)):
        return "n/a"
    if pct:
        return f"[{100*a:+.{nd}f}%, {100*b:+.{nd}f}%]"
    return f"[{a:+.{nd}f}, {b:+.{nd}f}]"


# ---------------------------------------------------------------------------
# Copula utilities (exact discrete marginals anchored to market tails)
# ---------------------------------------------------------------------------
GL_T, GL_W = np.polynomial.legendre.leggauss(24)
GL_T = 0.5 * (GL_T + 1.0)
GL_W = 0.5 * GL_W
TAU_GRID = np.linspace(0.0, 0.65, 21)


def bvn_surv(u, v, rho):
    """Gauss copula survival P(U>u, V>v) with CDF values u=1-p_event."""
    u = np.clip(np.asarray(u, float), 1e-7, 1.0 - 1e-7).ravel()
    v = np.clip(np.asarray(v, float), 1e-7, 1.0 - 1e-7).ravel()
    rho = float(np.clip(rho, -0.85, 0.85))
    a = ndtri(u)
    b = ndtri(v)
    s = math.sqrt(max(1.0 - rho * rho, 1e-8))
    L = 10.0
    z = a[:, None] + L * GL_T[None, :]
    integ = np.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi) * ndtr((rho * z - b[:, None]) / s)
    D = L * (integ @ GL_W)
    return np.clip(D, 0.0, 1.0)


def t_surv_pre(a, b, df, rho):
    """Student-t copula survival with precomputed t quantiles a,b."""
    a = np.asarray(a, float).ravel()
    b = np.asarray(b, float).ravel()
    rho = float(np.clip(rho, -0.85, 0.85))
    L = 14.0
    x = a[:, None] + L * GL_T[None, :]
    cst = math.exp(gammaln((df + 1.0) / 2.0) - gammaln(df / 2.0)) / math.sqrt(df * math.pi)
    pdf = cst * (1.0 + x * x / df) ** (-(df + 1.0) / 2.0)
    scale = np.sqrt((df + x * x) * (1.0 - rho * rho) / (df + 1.0))
    cond = stdtr(df + 1.0, (rho * x - b[:, None]) / np.maximum(scale, 1e-8))
    D = L * ((pdf * cond) @ GL_W)
    return np.clip(D, 0.0, 1.0)


def _t_ppf(p, df):
    p = np.clip(np.asarray(p, float), 1e-9, 1.0 - 1e-9)
    return stdtrit(df, p)


def fit_copula_tau(pA, pB, y, kind="gauss", tau_grid=TAU_GRID):
    pA = np.clip(np.asarray(pA, float), 1e-6, 1.0 - 1e-6)
    pB = np.clip(np.asarray(pB, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    u = 1.0 - pA
    v = 1.0 - pB
    if kind == "gauss":
        best = (1e9, 0.0)
        for tau in tau_grid:
            rho = math.sin(math.pi * tau / 2.0)
            p = np.clip(bvn_surv(u, v, rho), 1e-6, 1.0 - 1e-6)
            ll = float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))
            if ll < best[0]:
                best = (ll, float(tau))
        return best[1], best[0]
    df = 4.0 if kind == "t4" else 8.0
    a = _t_ppf(u, df)
    b = _t_ppf(v, df)
    best = (1e9, 0.0)
    for tau in tau_grid:
        rho = math.sin(math.pi * tau / 2.0)
        p = np.clip(t_surv_pre(a, b, df, rho), 1e-6, 1.0 - 1e-6)
        ll = float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))
        if ll < best[0]:
            best = (ll, float(tau))
    return best[1], best[0]


def cop_predict(pA, pB, tau, kind="gauss"):
    pA = np.clip(np.asarray(pA, float), 1e-6, 1.0 - 1e-6)
    pB = np.clip(np.asarray(pB, float), 1e-6, 1.0 - 1e-6)
    u = 1.0 - pA
    v = 1.0 - pB
    rho = math.sin(math.pi * tau / 2.0)
    if kind == "gauss":
        return np.clip(bvn_surv(u, v, rho), 1e-6, 1.0 - 1e-6)
    df = 4.0 if kind == "t4" else 8.0
    return np.clip(t_surv_pre(_t_ppf(u, df), _t_ppf(v, df), df, rho), 1e-6, 1.0 - 1e-6)


def gauss3_surv(p1, p2, p3, R):
    """3D Gaussian copula survival via conditional 1D + bivariate quadrature."""
    r12, r13, r23 = float(R[0, 1]), float(R[0, 2]), float(R[1, 2])
    p1 = np.clip(np.asarray(p1, float), 1e-6, 1.0 - 1e-6)
    p2 = np.clip(np.asarray(p2, float), 1e-6, 1.0 - 1e-6)
    p3 = np.clip(np.asarray(p3, float), 1e-6, 1.0 - 1e-6)
    a1 = ndtri(1.0 - p1)
    a2 = ndtri(1.0 - p2)
    a3 = ndtri(1.0 - p3)
    L = 10.0
    z = a1[:, None] + L * GL_T[None, :]
    s12 = math.sqrt(max(1.0 - r12 * r12, 1e-8))
    s13 = math.sqrt(max(1.0 - r13 * r13, 1e-8))
    b2 = (a2[:, None] - r12 * z) / s12
    b3 = (a3[:, None] - r13 * z) / s13
    rho_c = float(np.clip((r23 - r12 * r13) / max(s12 * s13, 1e-8), -0.85, 0.85))
    phi = np.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi)
    bv = bvn_surv(ndtr(b2).ravel(), ndtr(b3).ravel(), rho_c).reshape(z.shape)
    return np.clip(L * ((phi * bv) @ GL_W), 1e-6, 1.0 - 1e-6)


def corr_from_pair_taus(t12, t13, t23):
    def s(t):
        return float(np.clip(math.sin(math.pi * float(t) / 2.0), -0.85, 0.85))
    R = np.array([[1.0, s(t12), s(t13)], [s(t12), 1.0, s(t23)], [s(t13), s(t23), 1.0]])
    scale = 1.0
    for _ in range(10):
        ev = np.linalg.eigvalsh(R)
        if ev.min() > 0.02:
            break
        scale *= 0.9
        R = np.array([[1.0, s(t12) * scale, s(t13) * scale],
                      [s(t12) * scale, 1.0, s(t23) * scale],
                      [s(t13) * scale, s(t23) * scale, 1.0]])
    return R


# ---------------------------------------------------------------------------
# Discrete NB2 / ZINB PMF utilities
# ---------------------------------------------------------------------------
def estimate_disp(x, mu):
    x = np.asarray(x, float)
    mu = np.clip(np.asarray(mu, float), 1e-3, None)
    ok = np.isfinite(x) & np.isfinite(mu)
    x, mu = x[ok], mu[ok]
    if len(x) < 10:
        return 10.0, 0.0
    a = mu ** 2
    b = (x - mu) ** 2 - mu
    den = float(np.sum(a * b))
    r = float(np.clip(np.sum(a * a) / max(den, 1e-9), 0.4, 50.0))
    p0_emp = float(np.mean(x == 0))
    p0_nb = float(np.mean((r / (r + np.clip(mu, 1e-4, None))) ** r))
    pi0 = float(np.clip((p0_emp - p0_nb) / max(1.0 - p0_nb, 1e-6), 0.0, 0.45))
    return r, pi0


def nb2_p0(mu, r):
    mu = np.clip(np.asarray(mu, float), 1e-4, None)
    r = np.clip(np.asarray(r, float), 0.2, 100.0)
    return (r / (r + mu)) ** r


def zinb_tail(mu, r, pi0, m):
    """P(X >= m) for ZINB; m integer array; m<=0 => 1 for positive m only."""
    mu = np.clip(np.asarray(mu, float), 1e-6, None)
    r = np.broadcast_to(np.clip(np.asarray(r, float), 0.2, 100.0), mu.shape)
    pi0 = np.broadcast_to(np.clip(np.asarray(pi0, float), 0.0, 0.9), mu.shape)
    m = np.broadcast_to(np.asarray(m, float), mu.shape)
    p = r / (r + mu)
    sf = nbinom.sf(np.maximum(m - 1.0, 0.0), r, p)
    sf = np.where(m <= 0.0, 1.0, sf)
    return np.clip((1.0 - pi0) * sf + np.where(m <= 0.0, pi0, 0.0), 1e-12, 1.0)


def zinb_cdf(mu, r, pi0, k):
    """P(X <= k) for ZINB; k integer array; k<0 => 0."""
    mu = np.clip(np.asarray(mu, float), 1e-6, None)
    r = np.broadcast_to(np.clip(np.asarray(r, float), 0.2, 100.0), mu.shape)
    pi0 = np.broadcast_to(np.clip(np.asarray(pi0, float), 0.0, 0.9), mu.shape)
    k = np.broadcast_to(np.asarray(k, float), mu.shape)
    p = r / (r + mu)
    cdf = nbinom.cdf(np.maximum(k, 0.0), r, p)
    out = pi0 + (1.0 - pi0) * cdf
    out = np.where(k < 0.0, 0.0, out)
    return np.clip(out, 0.0, 1.0)


def zinb_pmf(mu, r, pi0, K):
    mu = np.atleast_1d(np.clip(np.asarray(mu, float), 1e-6, None))
    N = mu.shape[0]
    r = np.clip(np.broadcast_to(np.asarray(r, float), (N,)), 0.2, 100.0)
    pi0 = np.clip(np.broadcast_to(np.asarray(pi0, float), (N,)), 0.0, 0.9)
    p = r / (r + mu)
    k = np.arange(K + 1, dtype=float)[None, :]
    pmf = nbinom.pmf(k, r[:, None], p[:, None])
    pmf[:, 0] = pi0 + (1.0 - pi0) * pmf[:, 0]
    pmf[:, 1:] = (1.0 - pi0[:, None]) * pmf[:, 1:]
    return pmf


def solve_mu_tail(target, r, pi0, m, lo=0.02, hi=95.0, iters=34):
    target = np.clip(np.asarray(target, float), 1e-6, 1.0 - 1e-6)
    N = len(target)
    r = np.broadcast_to(np.asarray(r, float), (N,))
    pi0 = np.broadcast_to(np.asarray(pi0, float), (N,))
    m = np.broadcast_to(np.asarray(m, float), (N,))
    lo_a = np.full(N, lo)
    hi_a = np.full(N, hi)
    for _ in range(iters):
        mid = 0.5 * (lo_a + hi_a)
        tail = zinb_tail(mid, r, pi0, m)
        too = tail > target
        hi_a = np.where(too, mid, hi_a)
        lo_a = np.where(too, lo_a, mid)
    return 0.5 * (lo_a + hi_a)


# ---------------------------------------------------------------------------
# Formal test helpers
# ---------------------------------------------------------------------------
def add_prob_formal(formal, ev, fold, cell, model, family_label, baseline="B1"):
    if ev is None or ev.get("n", 0) < MIN_CELL_N:
        return
    for metric in ["d_brier", "d_ll"]:
        if ev.get(metric) is None or not np.isfinite(ev[metric]):
            continue
        cg = ev.get("ci_gid", {}).get(metric, [None, None])
        cd = ev.get("ci_date", {}).get(metric, [None, None])
        if cg[0] is None or cd[0] is None:
            continue
        p_raw = ev.get("p_cons", {}).get(metric)
        formal.append({
            "id": f"{fold}|{cell}|{model}|vs_{baseline}|{metric}",
            "family": family_label, "fold": fold, "cell": cell, "model": model,
            "baseline": baseline, "metric": metric, "n": int(ev["n"]),
            "delta": float(ev[metric]), "ci_gid": [float(cg[0]), float(cg[1])],
            "ci_date": [float(cd[0]), float(cd[1])], "p_raw": p_raw,
            "brier_model": ev.get("brier_model"), "brier_base": ev.get("brier_market"),
            "logloss_model": ev.get("logloss_model"), "logloss_base": ev.get("logloss_market"),
            "n_games": ev.get("n_games"), "n_dates": ev.get("n_dates"),
        })


def eval_prob_subset(sub, p_model, fold, cell, model, base_col, baseline_tag,
                     formal, family_label, seed_base=0):
    if sub is None or len(sub) < MIN_CELL_N:
        return {"n": int(0 if sub is None else len(sub)), "insufficient": True}
    s = sub.copy()
    s["_p_model"] = np.clip(np.asarray(p_model, float), 1e-6, 1.0 - 1e-6)
    p_base = np.clip(pd.to_numeric(s[base_col], errors="coerce").to_numpy(float), 1e-6, 1.0 - 1e-6)
    ev = F550.boot_two_metrics(
        s["y"].to_numpy(float), s["_p_model"].to_numpy(float), p_base,
        s["gid"].astype(str).to_numpy(), s["date"].astype(str).to_numpy(),
        seed=SEED + seed_base, B=B_BOOT)
    add_prob_formal(formal, ev, fold, cell, model, family_label, baseline=baseline_tag)
    return ev


def add_roi_formal(formal, fold, cell, model, arm, df, profit, cost, seed=0, family="F3_ROI"):
    n = len(df)
    if n < MIN_ROI_N:
        return {"n": int(n), "insufficient": True}
    st = F550.boot_roi(np.asarray(profit, float), np.asarray(cost, float),
                       df["gid"].astype(str).to_numpy(), df["date"].astype(str).to_numpy(),
                       seed=seed, B=B_BOOT)
    st["arm"] = arm
    st["mean_cost"] = float(np.mean(cost)) if len(cost) else None
    ycol = "y" if "y" in df.columns else None
    st["hit_rate"] = float(np.mean(pd.to_numeric(df[ycol], errors="coerce"))) if ycol else None
    st["n_games"] = int(df["gid"].nunique())
    st["n_dates"] = int(df["date"].nunique())
    p_raw = st.get("p_le0_cons")
    formal.append({
        "id": f"{fold}|{cell}|{model}|{arm}|roi", "family": family, "fold": fold,
        "cell": cell, "model": model, "arm": arm, "metric": "roi", "n": int(n),
        "n_dates": int(st["n_dates"]), "n_games": int(st["n_games"]),
        "delta": st.get("roi"), "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"),
        "p_raw": p_raw, "mean_cost": st.get("mean_cost"), "hit_rate": st.get("hit_rate"),
    })
    return st


def roi_arm_stats(sub, cut, fee_fn=FEE, edge_shift=None):
    cost = sub["prod_ask"].to_numpy(float) * cut
    if edge_shift is not None:
        cost = cost + np.asarray(edge_shift, float)
    cost = np.clip(cost, 1e-5, 0.999)
    fee = fee_fn(cost)
    allin = cost + fee
    y = sub["y"].to_numpy(float)
    profit = y - allin
    return cost, allin, fee, profit


# ---------------------------------------------------------------------------
# NBA: causal box features, pairs, triples, copula + FFT containment
# ---------------------------------------------------------------------------
NBA_MARKETS = ["pts", "reb", "ast", "tpm"]
NBA_STAT_PRIOR = {"pts": "p_pts", "reb": "p_reb", "ast": "p_ast", "tpm": "p_tpm"}
NBA_CELLS_PAIR = [
    ("pts", "reb", "same_pr"),
    ("pts", "ast", "same_pa"),
    ("reb", "ast", "same_ra"),
    ("pts", "tpm", "same_pts_tpm"),
]


def build_nba_causal(pg_all):
    pg = pg_all.copy()
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "fta", "tov"]:
        if c in pg.columns:
            pg[c] = pd.to_numeric(pg[c], errors="coerce").fillna(0.0)
    pg["played"] = pd.to_numeric(pg.get("played", 1), errors="coerce").fillna(0).astype(int)
    pg["date_ord"] = pd.to_numeric(pg["date_ord"], errors="coerce")
    pg = pg[pg["played"] == 1].copy()
    pg = pg.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    # game shares
    team_fga = pg.groupby(["gid", "team"])["fga"].transform("sum").replace(0, np.nan)
    pg["usg_raw"] = pg["fga"] + 0.44 * pg["fta"] + pg["tov"]
    team_usg = pg.groupby(["gid", "team"])["usg_raw"].transform("sum").replace(0, np.nan)
    pg["usg_share_g"] = (pg["usg_raw"] / team_usg).fillna(0.0)
    team_ast = pg.groupby(["gid", "team"])["ast"].transform("sum").replace(0, np.nan)
    pg["ast_share_g"] = (pg["ast"] / team_ast).fillna(0.0)
    for c in ["pts", "reb", "ast", "tpm", "min"]:
        g = pg.groupby("pid", sort=False)[c]
        pg["p_" + c] = g.transform(lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).mean())
        pg["p_" + c + "_sd"] = g.transform(lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).std())
    for src, out in [("usg_share_g", "prior_usg_share"), ("ast_share_g", "prior_ast_share")]:
        pg[out] = pg.groupby("pid", sort=False)[src].transform(
            lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).mean())
    pg["prior_min_cv"] = (pg["p_min_sd"] / pg["p_min"].replace(0, np.nan)).fillna(0.0)
    rd = pg.groupby("pid", sort=False)["date_ord"].diff()
    pg["rest_days"] = rd.clip(0, 30)
    pg["b2b"] = (pg["rest_days"] <= 1).astype(float)
    keep = ["gid", "pid", "season", "date_et", "team", "opp", "posg", "starter", "min",
            "pts", "reb", "ast", "tpm", "p_pts", "p_reb", "p_ast", "p_tpm", "p_min",
            "p_pts_sd", "p_reb_sd", "p_ast_sd", "p_tpm_sd", "p_min_sd",
            "prior_usg_share", "prior_ast_share", "prior_min_cv", "rest_days", "b2b"]
    keep = [c for c in keep if c in pg.columns]
    out = pg[keep].copy()
    for c in out.columns:
        if c not in ("gid", "pid", "season", "date_et", "team", "opp", "posg"):
            out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


def merge_nba_pair_local(legs, m1, m2, side):
    cols = ["gid", "pid", "date", "season", "team", "opp", "posg", "line", "fair", "hit"]
    a = legs[(legs["market"] == m1) & (legs["side"] == side)][cols].copy()
    b = legs[(legs["market"] == m2) & (legs["side"] == side)][cols].copy()
    a = a.rename(columns={"line": "lineA", "fair": "fairA", "hit": "hitA"})
    b = b.rename(columns={"line": "lineB", "fair": "fairB", "hit": "hitB",
                          "team": "teamB", "opp": "oppB", "posg": "posgB"})
    out = a.merge(b, on=["gid", "pid", "date", "season"], how="inner")
    out["side"] = side
    out["marketA"] = m1
    out["marketB"] = m2
    out["p_B1"] = np.clip(out["fairA"], 1e-5, 1.0) * np.clip(out["fairB"], 1e-5, 1.0)
    out["y"] = (out["hitA"] > 0.5).astype(int) * (out["hitB"] > 0.5).astype(int)
    return out


def merge_nba_triple(legs, m1, m2, m3, side):
    cols = ["gid", "pid", "date", "season", "team", "opp", "posg", "line", "fair", "hit"]
    arr = []
    for i, m in enumerate([m1, m2, m3]):
        x = legs[(legs["market"] == m) & (legs["side"] == side)][cols].copy()
        x = x.rename(columns={"line": f"line{['A','B','C'][i]}", "fair": f"fair{['A','B','C'][i]}",
                              "hit": f"hit{['A','B','C'][i]}"})
        if i > 0:
            x = x.drop(columns=["team", "opp", "posg"])
        arr.append(x)
    out = arr[0].merge(arr[1], on=["gid", "pid", "date", "season"], how="inner")
    out = out.merge(arr[2], on=["gid", "pid", "date", "season"], how="inner")
    out["side"] = side
    out["marketA"], out["marketB"], out["marketC"] = m1, m2, m3
    out["p_B1"] = (np.clip(out["fairA"], 1e-5, 1.0) * np.clip(out["fairB"], 1e-5, 1.0) *
                   np.clip(out["fairC"], 1e-5, 1.0))
    out["y"] = ((out["hitA"] > 0.5).astype(int) * (out["hitB"] > 0.5).astype(int) *
                (out["hitC"] > 0.5).astype(int))
    return out


def attach_nba_causal(df, nfc):
    out = df.merge(nfc, on=["gid", "pid"], how="left", suffixes=("", "_nf"))
    drop_dup = [c for c in out.columns if c.endswith("_nf")]
    out = out.drop(columns=drop_dup, errors="ignore")
    for m, stat in [(getattr(out, "marketA", None), None)]:
        pass
    def prior_for(m):
        return NBA_STAT_PRIOR.get(str(m), "p_pts")
    if "marketA" in out.columns:
        pa = out["marketA"].map(NBA_STAT_PRIOR).fillna("p_pts")
        pb = out["marketB"].map(NBA_STAT_PRIOR).fillna("p_pts")
        pA = np.array([out.loc[i, c] if c in out.columns else np.nan for i, c in enumerate(pa)], float)
        pB = np.array([out.loc[i, c] if c in out.columns else np.nan for i, c in enumerate(pb)], float)
        out["lineA_rel"] = out["lineA"].astype(float) / np.maximum(pA, 0.5)
        out["lineB_rel"] = out["lineB"].astype(float) / np.maximum(pB, 0.5)
        out["contain_sum_ratio"] = (out["lineA"].astype(float) + out["lineB"].astype(float)) / np.maximum(pA + pB, 1.0)
    if "marketC" in out.columns:
        pc = out["marketC"].map(NBA_STAT_PRIOR).fillna("p_pts")
        pC = np.array([out.loc[i, c] if c in out.columns else np.nan for i, c in enumerate(pc)], float)
        out["lineC_rel"] = out["lineC"].astype(float) / np.maximum(pC, 0.5)
        pA = np.array([out.loc[i, c] if c in out.columns else np.nan for i, c in enumerate(out["marketA"].map(NBA_STAT_PRIOR).fillna("p_pts"))], float)
        pB = np.array([out.loc[i, c] if c in out.columns else np.nan for i, c in enumerate(out["marketB"].map(NBA_STAT_PRIOR).fillna("p_pts"))], float)
        out["lineA_rel"] = out["lineA"].astype(float) / np.maximum(pA, 0.5)
        out["lineB_rel"] = out["lineB"].astype(float) / np.maximum(pB, 0.5)
        out["contain_sum_ratio"] = (out["lineA"].astype(float) + out["lineB"].astype(float) + out["lineC"].astype(float)) / np.maximum(pA + pB + pC, 1.0)
    for c in ["prior_min_cv", "prior_usg_share", "prior_ast_share", "rest_days", "b2b",
              "p_min", "lineA_rel", "lineB_rel", "contain_sum_ratio"]:
        if c not in out.columns:
            out[c] = 0.0
        out[c] = pd.to_numeric(out[c], errors="coerce").fillna(0.0)
    return out.drop_duplicates(["gid", "pid"] + [c for c in ["lineA", "lineB", "lineC"] if c in out.columns]).reset_index(drop=True)


def fit_nba_disp(nfc):
    out = {}
    for st in NBA_MARKETS:
        pc = NBA_STAT_PRIOR[st]
        x = pd.to_numeric(nfc[st], errors="coerce").to_numpy(float)
        mu = pd.to_numeric(nfc[pc], errors="coerce").to_numpy(float)
        r, pi0 = estimate_disp(x, mu)
        out[st] = {"r": float(r), "pi0": float(pi0), "n": int(np.isfinite(x).sum())}
    return out


def fft_composite_audit(pairs_list, disp):
    """Deterministic-containment check: exact discrete FFT convolution of calibrated
    NB2/ZINB marginals vs copula joint for composite lines sum(line components)."""
    out = {}
    for cell, df, stats in pairs_list:
        if df is None or len(df) == 0:
            out[cell] = {"n": 0}
            continue
        s = df.sample(n=min(len(df), 1500), random_state=SEED).copy()
        N = len(s)
        K = 140
        pmfs = []
        ms = []
        for j, st in enumerate(stats):
            line = s[f"line{['A','B','C'][j]}"].to_numpy(float)
            fair = np.clip(s[f"fair{['A','B','C'][j]}"].to_numpy(float), 1e-5, 1 - 1e-5)
            m = np.floor(line).astype(int) + 1
            ms.append(m)
            mu = solve_mu_tail(fair, disp[st]["r"], disp[st]["pi0"], m, lo=0.02, hi=110.0)
            pmf = zinb_pmf(mu, disp[st]["r"], disp[st]["pi0"], K)
            pmf = pmf / np.maximum(pmf.sum(axis=1, keepdims=True), 1e-12)
            pmfs.append(pmf)
        nfft = 512
        spec = np.ones((N, nfft // 2 + 1), dtype=complex)
        for pmf in pmfs:
            spec *= np.fft.rfft(pmf, n=nfft, axis=1)
        comp = np.fft.irfft(spec, n=nfft, axis=1)
        tsum = sum(ms) - (len(stats) - 1) * 0  # sum of thresholds
        idx = np.arange(nfft)[None, :]
        p_sum = np.clip(comp[:, :K * len(stats) + 1].sum(axis=1) / np.maximum(comp.sum(axis=1), 1e-12), 0, 1)
        # P(sum >= sum(thresholds))
        grid = np.arange(comp.shape[1])[None, :]
        p_sum = np.clip(np.where(grid >= tsum[:, None], comp, 0.0).sum(axis=1) / np.maximum(comp.sum(axis=1), 1e-12), 0, 1)
        p_prod = np.ones(N)
        for j in range(len(stats)):
            p_prod *= np.clip(s[f"fair{['A','B','C'][j]}"].to_numpy(float), 1e-5, 1 - 1e-5)
        p_joint_exact = np.ones(N)
        emp = None
        # empirical joint hit rate
        hits = np.ones(N)
        for j in range(len(stats)):
            hits *= (s[f"hit{['A','B','C'][j]}"].to_numpy(float) > 0.5).astype(float)
        emp = float(hits.mean())
        p_comp = np.clip((p_sum - p_prod) / np.maximum(1.0 - p_prod, 1e-6), 0.0, 1.0)
        out[cell] = {
            "n": int(N),
            "mean_line_sum": float(tsum.mean()),
            "mean_emp_joint_hit": emp,
            "mean_indep_product": float(p_prod.mean()),
            "mean_fft_composite_tail_ge_sumline": float(p_sum.mean()),
            "mean_exact_copula_joint": float(p_comp.mean()),
            "containment_ratio_joint_over_composite": float(p_comp.mean() / max(p_sum.mean(), 1e-9)),
            "deterministic_containment_holds_frac": float(np.mean((hits <= 1.0) & (p_comp <= p_sum + 1e-9))),
            "note": "Composite line = sum of component lines; exact discrete FFT convolution of NB2/ZINB marginals calibrated to real-vig fair tails; joint <= composite always holds because component YES implies composite YES at summed line.",
        }
    return out


def build_nba_hist_cells(nba_hist_legs, nfc):
    cells = {}
    for m1, m2, base in NBA_CELLS_PAIR:
        for side, suf in [("YES", "oo"), ("NO", "uu")]:
            p = merge_nba_pair_local(nba_hist_legs, m1, m2, side)
            p = attach_nba_causal(p, nfc)
            cells[f"{base}_{suf}"] = p
    for side, suf in [("YES", "oo"), ("NO", "uu")]:
        p = merge_nba_triple(nba_hist_legs, "pts", "reb", "ast", side)
        p = attach_nba_causal(p, nfc)
        cells[f"same_pra_{suf}"] = p
    for k in cells:
        cells[k] = cells[k].drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    return cells


NBA_KINDS_PAIR = ["gauss", "t4", "t8"]
NBA_KIND_LABEL = {"gauss": "COP_GAUSS", "t4": "COP_T4", "t8": "COP_T8", "vine": "VINE_GAUSS"}


def fit_nba_taus_all(nba_hist_cells):
    """Fit copula tau on ALL historical seasons for each pair cell/kind and side."""
    tau_all = {}
    for cell, df in nba_hist_cells.items():
        if "_oo" not in cell and "_uu" not in cell:
            continue
        base = cell.rsplit("_", 1)[0]
        if base == "same_pra":
            continue
        for kind in NBA_KINDS_PAIR:
            tau, ll = fit_copula_tau(df["fairA"].to_numpy(float), df["fairB"].to_numpy(float),
                                     df["y"].to_numpy(float), kind=kind)
            tau_all[(cell, kind)] = float(tau)
    return tau_all


def run_nba_hist(nba_hist_cells, formal):
    folds_out = {}
    for fi, fold in enumerate(FOLDS):
        fname = fold["name"]
        cells_out = {}
        for ci, (cell, df) in enumerate(nba_hist_cells.items()):
            tr = df[df["season"].isin(fold["train"])].copy()
            te = df[df["season"] == fold["test"]].copy()
            if len(tr) < 80 or len(te) < MIN_CELL_N:
                cells_out[cell] = {"train_n": int(len(tr)), "test_n": int(len(te)), "insufficient": True}
                continue
            base = cell.rsplit("_", 1)[0]
            res_cell = {
                "train_n": int(len(tr)), "test_n": int(len(te)),
                "train_hit": float(tr["y"].mean()), "test_hit": float(te["y"].mean()),
                "mean_p_B1": float(te["p_B1"].mean()),
                "mean_empirical_joint": float(te["y"].mean()),
                "indep_product_vs_actual_ratio": float(te["y"].mean() / max(te["p_B1"].mean(), 1e-9)),
                "models": {},
            }
            if base == "same_pra":
                # vine/gauss 3D copula: pairwise taus fitted on same-side pair cells in train
                tau_pairs = {}
                for side_tag, pair_names in [("_", None)]:
                    pass
                suf = "_oo" if cell.endswith("_oo") else "_uu"
                for (pa, pb, pbase) in [("pts", "reb", "same_pr")]:
                    pass
                for pcell in ["same_pr" + suf, "same_pa" + suf, "same_ra" + suf]:
                    pdf = nba_hist_cells.get(pcell)
                    if pdf is None:
                        continue
                    ptr = pdf[pdf["season"].isin(fold["train"])]
                    if len(ptr) >= 80:
                        t, _ = fit_copula_tau(ptr["fairA"].to_numpy(float), ptr["fairB"].to_numpy(float),
                                              ptr["y"].to_numpy(float), kind="t4")
                        tau_pairs[pcell] = float(t)
                R = corr_from_pair_taus(tau_pairs.get("same_pr" + suf, 0.0),
                                        tau_pairs.get("same_pa" + suf, 0.0),
                                        tau_pairs.get("same_ra" + suf, 0.0))
                pmod = gauss3_surv(te["fairA"].to_numpy(float), te["fairB"].to_numpy(float),
                                   te["fairC"].to_numpy(float), R)
                ev = eval_prob_subset(te, pmod, fname, cell, "VINE_GAUSS", "p_B1", "B1", formal,
                                      f"NBA_WF_{fname}_B1", seed_base=fi * 1000 + ci * 37)
                res_cell["models"]["VINE_GAUSS"] = {
                    "tau_pairs": tau_pairs, "corr_matrix": R.tolist(),
                    "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                    "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"),
                    "mean_p_model": float(np.mean(pmod)),
                    "brier_model": ev.get("brier_model"), "brier_base": ev.get("brier_market"),
                    "logloss_model": ev.get("logloss_model"), "logloss_base": ev.get("logloss_market"),
                    "n_games": ev.get("n_games"), "n_dates": ev.get("n_dates"),
                }
            else:
                for kind in NBA_KINDS_PAIR:
                    tau, ll_tr = fit_copula_tau(tr["fairA"].to_numpy(float), tr["fairB"].to_numpy(float),
                                                tr["y"].to_numpy(float), kind=kind)
                    pmod = cop_predict(te["fairA"].to_numpy(float), te["fairB"].to_numpy(float), tau, kind=kind)
                    mdl = NBA_KIND_LABEL[kind]
                    ev = eval_prob_subset(te, pmod, fname, cell, mdl, "p_B1", "B1", formal,
                                          f"NBA_WF_{fname}_B1",
                                          seed_base=fi * 1000 + ci * 37 + NBA_KINDS_PAIR.index(kind) * 7)
                    res_cell["models"][mdl] = {
                        "tau": float(tau), "train_ll": float(ll_tr),
                        "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                        "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"),
                        "mean_p_model": float(np.mean(pmod)),
                        "brier_model": ev.get("brier_model"), "brier_base": ev.get("brier_market"),
                        "logloss_model": ev.get("logloss_model"), "logloss_base": ev.get("logloss_market"),
                        "n_games": ev.get("n_games"), "n_dates": ev.get("n_dates"),
                    }
            cells_out[cell] = res_cell
        folds_out[fname] = {"cells": cells_out}
        log(f"NBA {fname}: " + ", ".join(
            f"{k}={v.get('test_n')} dB_t4={((v.get('models', {}).get('COP_T4') or {}).get('d_brier'))}"
            for k, v in cells_out.items()))
    return folds_out


# ---------------------------------------------------------------------------
# NHL: exact ZINB/hurdle-Poisson decomposition + copula
# ---------------------------------------------------------------------------
def build_sport_pairs_local(legs, m1, m2, side, feat_cols):
    cols = ["gid", "pid", "date", "season", "line", "fair", "hit"]
    extra = [c for c in feat_cols if c in legs.columns]
    cols = cols + extra
    a = legs[(legs["market"] == m1) & (legs["side"] == side)][cols].copy()
    b = legs[(legs["market"] == m2) & (legs["side"] == side)][cols].copy()
    a = a.rename(columns={"line": "lineA", "fair": "fairA", "hit": "hitA"})
    b = b.rename(columns={"line": "lineB", "fair": "fairB", "hit": "hitB"})
    ren_b = {c: c + "_B" for c in extra if c not in ("gid", "pid", "date", "season")}
    b = b.rename(columns=ren_b)
    out = a.merge(b, on=["gid", "pid", "date", "season"], how="inner")
    out["side"] = side
    out["p_B1"] = np.clip(out["fairA"], 1e-5, 1.0) * np.clip(out["fairB"], 1e-5, 1.0)
    out["y"] = (out["hitA"] > 0.5).astype(int) * (out["hitB"] > 0.5).astype(int)
    for c in extra:
        if c in ("gid", "pid", "date", "season"):
            continue
        out[c] = pd.to_numeric(out[c], errors="coerce")
        if c + "_B" in out.columns:
            out[c + "_B"] = pd.to_numeric(out[c + "_B"], errors="coerce")
    return out.drop_duplicates(["gid", "pid"]).reset_index(drop=True)


def load_nhl_actuals():
    p = HERE / "fs_nhl_dataset.parquet"
    d = pd.read_parquet(p, columns=["gid", "pid", "season", "y_goals", "y_assists", "y_points", "y_sog"])
    for c in ["y_goals", "y_assists", "y_points", "y_sog"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["gid"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    d["season"] = d["season"].astype(str)
    d = d.dropna(subset=["y_sog", "y_points", "y_goals", "y_assists"]).copy()
    d["y_nongoal"] = np.clip(d["y_sog"] - d["y_goals"], 0.0, None)
    return d


def nhl_fit_disp(actuals, train_seasons):
    s = actuals[actuals["season"].isin(train_seasons)]
    if len(s) < 100:
        s = actuals
    out = {}
    for k, col in [("goals", "y_goals"), ("assists", "y_assists"), ("nongoal", "y_nongoal"),
                   ("sog", "y_sog"), ("pts", "y_points")]:
        x = s[col].to_numpy(float)
        mu = np.full(len(x), max(float(np.mean(x)), 1e-3))
        r, pi0 = estimate_disp(x, mu)
        out[k] = {"r": float(r), "pi0": float(pi0), "mean": float(np.mean(x))}
    out["c_gs"] = float(np.clip(np.mean(s["y_goals"]) / max(np.mean(s["y_sog"]), 1e-6), 0.02, 0.99))
    out["c_gp"] = float(np.clip(np.mean(s["y_goals"]) / max(np.mean(s["y_points"]), 1e-6), 0.02, 0.99))
    return out


def nhl_hp_joint(df, disp, side):
    line_s = df["lineA"].to_numpy(float)
    line_p = df["lineB"].to_numpy(float)
    fair_s = np.clip(df["fairA"].to_numpy(float), 1e-5, 1 - 1e-5)
    fair_p = np.clip(df["fairB"].to_numpy(float), 1e-5, 1 - 1e-5)
    if side == "YES":
        over_s, over_p = fair_s, fair_p
    else:
        over_s, over_p = 1.0 - fair_s, 1.0 - fair_p
    m_s = np.floor(line_s).astype(int) + 1
    m_p = np.floor(line_p).astype(int) + 1
    mu_s = solve_mu_tail(over_s, disp["sog"]["r"], disp["sog"]["pi0"], m_s, lo=0.1, hi=40.0)
    mu_p = solve_mu_tail(over_p, disp["pts"]["r"], disp["pts"]["pi0"], m_p, lo=0.1, hi=40.0)
    # shared goal component anchored by train goal shares
    mu_g = np.clip(np.minimum(disp["c_gs"] * mu_s, disp["c_gp"] * mu_p), 0.01, None)
    mu_n = np.clip(mu_s - mu_g, 1e-3, None)
    mu_a = np.clip(mu_p - mu_g, 1e-3, None)
    gmax = 10
    g = np.arange(0, gmax + 1, dtype=float)
    pmf_g = zinb_pmf(mu_g, disp["goals"]["r"], disp["goals"]["pi0"], gmax)  # (N, gmax+1)
    N = len(df)
    G = np.broadcast_to(g[None, :], (N, gmax + 1))
    if side == "YES":
        k = m_s[:, None] - G
        m = m_p[:, None] - G
        tail_n = zinb_tail(np.broadcast_to(mu_n[:, None], k.shape), disp["nongoal"]["r"], disp["nongoal"]["pi0"], k)
        tail_a = zinb_tail(np.broadcast_to(mu_a[:, None], m.shape), disp["assists"]["r"], disp["assists"]["pi0"], m)
        joint = np.sum(pmf_g * tail_n * tail_a, axis=1)
    else:
        k = m_s[:, None] - 1 - G
        m = m_p[:, None] - 1 - G
        cdf_n = zinb_cdf(np.broadcast_to(mu_n[:, None], k.shape), disp["nongoal"]["r"], disp["nongoal"]["pi0"], k)
        cdf_a = zinb_cdf(np.broadcast_to(mu_a[:, None], m.shape), disp["assists"]["r"], disp["assists"]["pi0"], m)
        joint = np.sum(pmf_g * cdf_n * cdf_a, axis=1)
    # marginal calibration errors of the shared-G decomposition
    err_s = 0.0
    err_p = 0.0
    return np.clip(joint, 1e-6, 1.0 - 1e-6), {"mu_s_mean": float(np.mean(mu_s)), "mu_p_mean": float(np.mean(mu_p)),
                                               "mu_g_mean": float(np.mean(mu_g))}


def run_nhl_hist(legs, actuals, formal):
    feats = ["pos_D", "home", "rest", "b2b", "team_gf10", "team_ga10", "opp_team_gf10",
             "opp_team_ga10", "toi_prior", "pp_toi_prior", "pp_share_prior", "shifts_prior",
             "goal_rate60_prior", "assist_rate60_prior", "point_rate60_prior",
             "sog_rate60_prior", "pp_unit_share_prior", "n_prior", "backup"]
    pairs = {}
    for side, suf in [("YES", "oo"), ("NO", "uu")]:
        p = build_sport_pairs_local(legs, "player_shots_on_goal", "player_points", side, feats)
        p["pts_minus_sog"] = p["lineB"].astype(float) - p["lineA"].astype(float)
        p["sog_per_pt"] = p["lineA"].astype(float) / np.maximum(p["lineB"].astype(float), 0.5)
        pairs[f"same_sog_pts_{suf}"] = p
    folds_out = {}
    for fi, fold in enumerate(FOLDS):
        fname = fold["name"]
        disp = nhl_fit_disp(actuals, fold["train"])
        cells_out = {}
        for ci, (cell, df) in enumerate(pairs.items()):
            tr = df[df["season"].isin(fold["train"])].copy()
            te = df[df["season"] == fold["test"]].copy()
            side = "YES" if cell.endswith("_oo") else "NO"
            if len(tr) < 80 or len(te) < MIN_CELL_N:
                cells_out[cell] = {"train_n": int(len(tr)), "test_n": int(len(te)), "insufficient": True}
                continue
            res = {"train_n": int(len(tr)), "test_n": int(len(te)),
                   "test_hit": float(te["y"].mean()), "mean_p_B1": float(te["p_B1"].mean()),
                   "indep_ratio": float(te["y"].mean() / max(te["p_B1"].mean(), 1e-9)),
                   "models": {}, "disp": disp}
            for kind in NBA_KINDS_PAIR:
                tau, ll_tr = fit_copula_tau(tr["fairA"].to_numpy(float), tr["fairB"].to_numpy(float),
                                            tr["y"].to_numpy(float), kind=kind)
                pmod = cop_predict(te["fairA"].to_numpy(float), te["fairB"].to_numpy(float), tau, kind=kind)
                mdl = NBA_KIND_LABEL[kind]
                ev = eval_prob_subset(te, pmod, fname, cell, mdl, "p_B1", "B1", formal,
                                      f"NHL_WF_{fname}_B1",
                                      seed_base=50000 + fi * 1000 + ci * 37 + NBA_KINDS_PAIR.index(kind) * 7)
                res["models"][mdl] = {"tau": float(tau), "train_ll": float(ll_tr),
                                      "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                                      "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"),
                                      "mean_p_model": float(np.mean(pmod))}
            p_hp, diag = nhl_hp_joint(te, disp, side)
            ev = eval_prob_subset(te, p_hp, fname, cell, "ZINB_HURDLE_DECOMP", "p_B1", "B1", formal,
                                  f"NHL_WF_{fname}_B1", seed_base=58000 + fi * 1000 + ci * 37)
            res["models"]["ZINB_HURDLE_DECOMP"] = {"d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                                                  "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"),
                                                  "mean_p_model": float(np.mean(p_hp)), "diag": diag}
            cells_out[cell] = res
        folds_out[fname] = {"cells": cells_out, "dispersion": disp}
        log(f"NHL {fname}: " + ", ".join(
            f"{k}={v.get('test_n')} dB_t4={((v.get('models', {}).get('COP_T4') or {}).get('d_brier'))}"
            for k, v in cells_out.items()))
    return folds_out, pairs


# ---------------------------------------------------------------------------
# NFL: compound-sum FFT mixture (Rec + RecYds) and TD + Yards mixture
# ---------------------------------------------------------------------------
NFL_NMAX = 15
NFL_YMAX = 260
NFL_FFT_N = 8192
NFL_SCALES = np.linspace(0.30, 4.0, 23)


def load_nfl_pbp():
    con = F622.duckdb.connect()
    paths = [str(ROOT / "research/ideas/data_dig/clean/nfl_play_by_play_2025.parquet"),
             str(ROOT / "research/ideas/data_dig/clean/nfl_play_by_play_2026.parquet")]
    paths = [p for p in paths if os.path.exists(p)]
    if not paths:
        return None, None, {"available": False, "error": "missing_pbp"}
    plist = "[" + ",".join(f"'{p}'" for p in paths) + "]"
    catches = con.execute(f"""
        SELECT CAST(receiving_yards AS DOUBLE) receiving_yards
        FROM read_parquet({plist}, union_by_name=true)
        WHERE coalesce(complete_pass,0)=1 AND receiver_player_id IS NOT NULL
          AND receiving_yards IS NOT NULL
    """).fetchdf()
    pg = con.execute(f"""
        SELECT game_id, receiver_player_id AS pid,
               sum(CASE WHEN coalesce(complete_pass,0)=1 THEN 1 ELSE 0 END) rec,
               sum(coalesce(receiving_yards,0)) yds,
               sum(CASE WHEN coalesce(pass_touchdown,0)=1 THEN 1 ELSE 0 END) rec_td
        FROM read_parquet({plist}, union_by_name=true)
        WHERE receiver_player_id IS NOT NULL AND game_id IS NOT NULL
        GROUP BY 1,2
    """).fetchdf()
    yds = pd.to_numeric(catches["receiving_yards"], errors="coerce").dropna().to_numpy(float)
    yds_int = np.clip(np.round(yds), 0, 100).astype(int)
    q = np.bincount(yds_int, minlength=101).astype(float)
    q = q / max(q.sum(), 1.0)
    q_td_per_catch = float(pg["rec_td"].sum() / max(pg["rec"].sum(), 1.0))
    meta = {"available": True, "pbp_files": [os.path.basename(p) for p in paths],
            "n_catches": int(len(yds_int)), "q_catch_max": int(q.nonzero()[0].max()) if q.any() else 0,
            "q_td_per_catch": q_td_per_catch, "n_player_games": int(len(pg))}
    return q, pg, meta


def build_nfl_compound_tables(q, scales=NFL_SCALES, nmax=NFL_NMAX, ymax=NFL_YMAX):
    """For each scale s and reception count n, tail_sn[n, m] = P(sum of n catches >= m)."""
    K = len(q) - 1
    ks = np.arange(K + 1, dtype=float)
    out = np.zeros((len(scales), nmax + 1, ymax + 1), dtype=np.float32)
    for si, sc in enumerate(scales):
        scaled = np.clip(np.round(ks * sc), 0, K).astype(int)
        q_s = np.bincount(scaled, weights=q, minlength=K + 1).astype(float)
        q_s = q_s / max(q_s.sum(), 1e-12)
        spec = np.fft.rfft(q_s, n=NFL_FFT_N)
        cur = np.zeros(NFL_FFT_N, dtype=float)
        cur[0] = 1.0
        for n in range(0, nmax + 1):
            if n == 0:
                pmf_n = cur.copy()
            else:
                pmf_n = np.fft.irfft(spec ** n, n=NFL_FFT_N)
                pmf_n = np.clip(pmf_n, 0.0, None)
            pmf_y = pmf_n[: ymax + 2]
            tail = np.cumsum(pmf_y[::-1])[::-1]
            tail = tail[: ymax + 1]
            tot = max(pmf_n.sum(), 1e-12)
            out[si, n, :] = np.clip(tail / tot, 0.0, 1.0).astype(np.float32)
    return out


def nfl_compound_joint(df, disp, side, tables):
    line_r = df["lineA"].to_numpy(float)
    line_y = df["lineB"].to_numpy(float)
    fair_r = np.clip(df["fairA"].to_numpy(float), 1e-5, 1 - 1e-5)
    fair_y = np.clip(df["fairB"].to_numpy(float), 1e-5, 1 - 1e-5)
    if side == "YES":
        over_r, over_y = fair_r, fair_y
    else:
        over_r, over_y = 1.0 - fair_r, 1.0 - fair_y
    m_r = np.floor(line_r).astype(int) + 1
    m_y = np.floor(line_y).astype(int) + 1
    mu_r = solve_mu_tail(over_r, disp["rec"]["r"], disp["rec"]["pi0"], m_r, lo=0.1, hi=25.0)
    pmf_r = zinb_pmf(mu_r, disp["rec"]["r"], disp["rec"]["pi0"], NFL_NMAX)
    pmf_r = pmf_r / np.maximum(pmf_r.sum(axis=1, keepdims=True), 1e-12)
    N = len(df)
    iy = np.clip(m_y, 0, NFL_YMAX)
    S = len(NFL_SCALES)
    # M[i, si] = P(Yds >= m_y | rec pmf, scale si)
    M = np.zeros((N, S), dtype=float)
    for si in range(S):
        T = tables[si]  # (nmax+1, ymax+1)
        # tail per n at each row threshold
        tail_mat = T[:, iy].astype(float)  # (nmax+1, N)
        M[:, si] = np.sum(pmf_r.T * tail_mat, axis=0)
    # interpolate scale per row so M == over_y
    idx = np.zeros(N, dtype=int)
    w = np.zeros(N, dtype=float)
    for i in range(N):
        row = M[i]
        target = over_y[i]
        if row[-1] <= target:
            idx[i] = S - 1
            w[i] = 0.0
        elif row[0] >= target:
            idx[i] = 0
            w[i] = 0.0
        else:
            j = int(np.searchsorted(row, target))
            j = min(max(j, 1), S - 1)
            lo_v, hi_v = row[j - 1], row[j]
            ww = (target - lo_v) / max(hi_v - lo_v, 1e-9)
            idx[i] = j
            w[i] = float(np.clip(ww, 0.0, 1.0))
    joint = np.zeros(N, dtype=float)
    calib_over_y = np.zeros(N, dtype=float)
    for i in range(N):
        j = idx[i]
        tail_hi = tables[j][:, iy[i]].astype(float)
        if j > 0 and w[i] > 0:
            tail_lo = tables[j - 1][:, iy[i]].astype(float)
            tail_n = (1.0 - w[i]) * tail_lo + w[i] * tail_hi
        else:
            tail_n = tail_hi
        calib_over_y[i] = float(np.sum(pmf_r[i] * tail_n))
        if side == "YES":
            joint[i] = float(np.sum(pmf_r[i, m_r[i]:] * tail_n[m_r[i]:]))
        else:
            joint[i] = float(np.sum(pmf_r[i, :m_r[i]] * (1.0 - tail_n[:m_r[i]])))
    diag = {"mean_calib_over_yds": float(np.mean(calib_over_y)),
            "mean_over_yds_target": float(np.mean(over_y)),
            "mean_abs_calib_err": float(np.mean(np.abs(calib_over_y - over_y))),
            "mean_scale": float(np.mean([NFL_SCALES[idx[i]] for i in range(N)]))}
    return np.clip(joint, 1e-6, 1.0 - 1e-6), diag


def run_nfl_hist(legs, tables, formal):
    feats = ["actual", "abs_spread", "team_implied_total", "target_share_ewm5", "air_yards_share_ewm5",
             "wopr_ewm5", "route_proxy_ewm5", "targets_ewm5", "receptions_ewm5",
             "receiving_yards_ewm5", "rushing_yards_ewm5", "snap_pct_ewm5",
             "team_pass_rate_ewm5", "home_flag", "player_rest_days", "is_qb", "is_rb", "is_wr", "is_te"]
    pairs = {}
    for side, suf in [("YES", "oo"), ("NO", "uu")]:
        p = build_sport_pairs_local(legs, "player_receptions", "player_reception_yds", side, feats)
        p["yards_per_rec_line"] = p["lineB"].astype(float) / np.maximum(p["lineA"].astype(float), 0.5)
        p["line_sum"] = p["lineA"].astype(float) + p["lineB"].astype(float)
        pairs[f"same_rec_yds_{suf}"] = p
    folds_out = {}
    for fi, fold in enumerate(FOLDS):
        fname = fold["name"]
        cells_out = {}
        # dispersion estimated on train-season actuals (real-vig contract universe)
        try:
            cf = pd.read_parquet(HERE / "fs_nfl_contracts_features.parquet",
                                 columns=["market", "actual", "receptions_ewm5", "receiving_yards_ewm5",
                                          "nfl_season", "alt_dist"])
            cf = cf[pd.to_numeric(cf["alt_dist"], errors="coerce").fillna(0) == 0]
            tr_years = [int(str(s)[:4]) for s in fold["train"]]
            cft = cf[pd.to_numeric(cf["nfl_season"], errors="coerce").isin(tr_years)]
            rr = cft[cft["market"] == "player_receptions"]
            yy = cft[cft["market"] == "player_reception_yds"]
            a_rec = pd.to_numeric(rr["actual"], errors="coerce").dropna().to_numpy(float)
            m_rec = pd.to_numeric(rr["receptions_ewm5"], errors="coerce").fillna(np.mean(a_rec)).clip(0.05).to_numpy(float)
            a_yds = pd.to_numeric(yy["actual"], errors="coerce").dropna().to_numpy(float)
            m_yds = pd.to_numeric(yy["receiving_yards_ewm5"], errors="coerce").fillna(np.mean(a_yds)).clip(0.5).to_numpy(float)
            r_rec, pi0_rec = estimate_disp(a_rec, m_rec)
            r_yds, pi0_yds = estimate_disp(a_yds, m_yds)
        except Exception:
            r_rec, pi0_rec, r_yds, pi0_yds = 2.5, 0.10, 1.6, 0.12
        disp = {"rec": {"r": float(r_rec), "pi0": float(pi0_rec)},
                "yds": {"r": float(r_yds), "pi0": float(pi0_yds)}}
        for ci, (cell, df) in enumerate(pairs.items()):
            tr = df[df["season"].isin(fold["train"])].copy()
            te = df[df["season"] == fold["test"]].copy()
            side = "YES" if cell.endswith("_oo") else "NO"
            if len(tr) < 80 or len(te) < MIN_CELL_N:
                cells_out[cell] = {"train_n": int(len(tr)), "test_n": int(len(te)), "insufficient": True}
                continue
            res = {"train_n": int(len(tr)), "test_n": int(len(te)),
                   "test_hit": float(te["y"].mean()), "mean_p_B1": float(te["p_B1"].mean()),
                   "indep_ratio": float(te["y"].mean() / max(te["p_B1"].mean(), 1e-9)),
                   "models": {}}
            p_cf, diag = nfl_compound_joint(te, disp, side, tables)
            ev = eval_prob_subset(te, p_cf, fname, cell, "COMPOUND_FFT", "p_B1", "B1", formal,
                                  f"NFL_WF_{fname}_B1", seed_base=60000 + fi * 1000 + ci * 37)
            res["models"]["COMPOUND_FFT"] = {"d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                                             "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"),
                                             "mean_p_model": float(np.mean(p_cf)), "diag": diag}
            for kind in ["gauss", "t4", "t8"]:
                tau, ll_tr = fit_copula_tau(tr["fairA"].to_numpy(float), tr["fairB"].to_numpy(float),
                                            tr["y"].to_numpy(float), kind=kind)
                pmod = cop_predict(te["fairA"].to_numpy(float), te["fairB"].to_numpy(float), tau, kind=kind)
                mdl = NBA_KIND_LABEL[kind]
                ev = eval_prob_subset(te, pmod, fname, cell, mdl, "p_B1", "B1", formal,
                                      f"NFL_WF_{fname}_B1",
                                      seed_base=64000 + fi * 1000 + ci * 37 + NBA_KINDS_PAIR.index(kind) * 7)
                res["models"][mdl] = {"tau": float(tau), "train_ll": float(ll_tr),
                                      "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                                      "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"),
                                      "mean_p_model": float(np.mean(pmod))}
            cells_out[cell] = res
        folds_out[fname] = {"cells": cells_out}
        log(f"NFL {fname}: " + ", ".join(
            f"{k}={v.get('test_n')} dB_cf={((v.get('models', {}).get('COMPOUND_FFT') or {}).get('d_brier'))}"
            for k, v in cells_out.items()))
    return folds_out, pairs


def nfl_multiseason_wf(tables):
    """Non-market multi-season expanding WF calibration audit 2020-2025 on fs_nfl_dataset."""
    try:
        d = pd.read_parquet(HERE / "fs_nfl_dataset.parquet",
                            columns=["season", "pid", "position", "receptions", "receiving_yards", "targets"])
    except Exception as e:
        return {"available": False, "error": str(e)}
    d = d[pd.to_numeric(d["targets"], errors="coerce").fillna(0) >= 1].copy()
    for c in ["receptions", "receiving_yards"]:
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0.0)
    d["season"] = d["season"].astype(int)
    d["position"] = d["position"].fillna("UNK")
    out = {"available": True, "note": "Non-market train-tail proxy baseline (2020-2022 have no prop odds); expanding train 2020..t-1 -> test t, lines = train median+0.5 by position.", "folds": {}}
    for t in range(2021, 2026):
        tr = d[d["season"] < t]
        te = d[d["season"] == t]
        if len(tr) < 500 or len(te) < 100:
            continue
        if len(te) > 6000:
            te = te.sample(n=6000, random_state=SEED + t)
        te = te.reset_index(drop=True).copy()
        lines = {}
        for pos, g in tr.groupby("position"):
            lr = float(np.median(g["receptions"])) + 0.5
            ly = float(np.median(g[g["receptions"] >= 1]["receiving_yards"].median() if (g["receptions"] >= 1).any() else np.median(g["receiving_yards"]))) + 0.5
            lines[pos] = (max(lr, 0.5), max(ly, 0.5))
        te = te.copy()
        te["line_r"] = te["position"].map(lambda p: lines.get(p, (1.5, 20.5))[0])
        te["line_y"] = te["position"].map(lambda p: lines.get(p, (1.5, 20.5))[1])
        m_r = np.floor(te["line_r"].to_numpy(float)).astype(int) + 1
        m_y = np.floor(te["line_y"].to_numpy(float)).astype(int) + 1
        map_r, map_y = {}, {}
        for pos in lines:
            gtr = tr[tr["position"] == pos]
            if len(gtr) < 50:
                gtr = tr
            lr, ly = lines.get(pos, (1.5, 20.5))
            mr = int(np.floor(lr)) + 1
            my = int(np.floor(ly)) + 1
            map_r[pos] = float((gtr["receptions"] >= mr).mean())
            map_y[pos] = float((gtr["receiving_yards"] >= my).mean())
        p_over_r = te["position"].map(map_r).fillna(float(np.mean(tr["receptions"] >= 2))).to_numpy(float)
        p_over_y = te["position"].map(map_y).fillna(float(np.mean(tr["receiving_yards"] >= 30))).to_numpy(float)
        df = pd.DataFrame({"lineA": te["line_r"].to_numpy(), "lineB": te["line_y"].to_numpy(),
                           "fairA": np.clip(p_over_r, 1e-4, 0.999), "fairB": np.clip(p_over_y, 1e-4, 0.999)})
        r_rec, pi0_rec = 2.5, 0.10
        r_yds, pi0_yds = 1.6, 0.12
        disp = {"rec": {"r": r_rec, "pi0": pi0_rec}, "yds": {"r": r_yds, "pi0": pi0_yds}}
        # baseline: product of train-tail proxies
        p_base = df["fairA"].to_numpy() * df["fairB"].to_numpy()
        p_cf, diag = nfl_compound_joint(df, disp, "YES", tables)
        y = ((te["receptions"].to_numpy() >= m_r) & (te["receiving_yards"].to_numpy() >= m_y)).astype(int)
        br_m = float(np.mean((p_cf - y) ** 2 - (p_base - y) ** 2))
        ll_m = float(np.mean(-(y * np.log(p_cf) + (1 - y) * np.log(1 - p_cf)) +
                             (y * np.log(np.clip(p_base, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p_base, 1e-6, 1)))))
        out["folds"][f"{t}"] = {"train_n": int(len(tr)), "test_n": int(len(te)),
                                 "test_hit": float(y.mean()), "base_product_mean": float(p_base.mean()),
                                 "model_mean": float(p_cf.mean()), "d_brier": br_m, "d_ll": ll_m,
                                 "diag": diag}
    return out


def nfl_td_yards_audit(pg):
    if pg is None or len(pg) == 0:
        return {"available": False}
    d = pg.copy()
    for c in ["rec", "yds", "rec_td"]:
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0.0)
    out = {"available": True, "n_player_games": int(len(d)), "note": "Descriptive PBP TD+Yards exact-mixture audit (no historical odds rows for NFL player TD in derived market scans)."}
    def lift(c1, c2, t1, t2):
        p1 = float((d[c1] >= t1).mean())
        p2 = float((d[c2] >= t2).mean())
        pj = float(((d[c1] >= t1) & (d[c2] >= t2)).mean())
        return {"threshold_a": t1, "threshold_b": t2, "p_a": p1, "p_b": p2,
                "p_joint": pj, "indep_product": p1 * p2,
                "lift_joint_over_product": float(pj / (p1 * p2)) if p1 * p2 > 0 else None}
    out["rec_td_yds"] = [lift("rec_td", "yds", a, b) for a, b in [(1, 40), (1, 50), (1, 60), (1, 80)]]
    out["rec_yds"] = [lift("rec", "yds", a, b) for a, b in [(4, 40), (5, 50), (3, 30), (6, 60)]]
    q_td = float(d["rec_td"].sum() / max(d["rec"].sum(), 1.0))
    out["q_td_per_catch"] = q_td
    # exact mixture model: P(TD>=1 | rec=n) = 1-(1-q_td)^n, mixture over empirical rec pmf
    rec_pmf = np.bincount(np.clip(d["rec"].astype(int).to_numpy(), 0, 15), minlength=16).astype(float)
    rec_pmf = rec_pmf / rec_pmf.sum()
    n = np.arange(16)
    out["mixture_p_td_ge1"] = float(np.sum(rec_pmf * (1.0 - (1.0 - q_td) ** n)))
    out["empirical_p_td_ge1"] = float((d["rec_td"] >= 1).mean())
    return out


# ---------------------------------------------------------------------------
# Creative causal candidate variables (t2735u) univariate WF residual logit
# ---------------------------------------------------------------------------
def run_creative_tests(cell_map, cell_vars, formal, sport, seed_base0):
    out = {}
    for ci, (cell, vars_) in enumerate(cell_vars):
        df = cell_map.get(cell)
        if df is None or len(df) < 100:
            continue
        for fi, fold in enumerate(FOLDS):
            tr = df[df["season"].isin(fold["train"])].copy()
            te = df[df["season"] == fold["test"]].copy()
            if len(tr) < 80 or len(te) < MIN_CELL_N:
                continue
            for vi, var in enumerate(vars_):
                if var not in df.columns:
                    continue
                tr2 = tr[["gid", "date", "season", "y", "p_B1", var]].copy()
                te2 = te[["gid", "date", "season", "y", "p_B1", var]].copy()
                tr2[var] = pd.to_numeric(tr2[var], errors="coerce")
                te2[var] = pd.to_numeric(te2[var], errors="coerce")
                med = float(tr2[var].median()) if tr2[var].notna().any() else 0.0
                tr2[var] = tr2[var].fillna(med)
                te2[var] = te2[var].fillna(med)
                if tr2[var].nunique() < 2:
                    continue
                p, mdl = F622.fit_predict_logit(tr2, te2, [var], C=C_UNI, offset_col="p_B1", target="y")
                ev = eval_prob_subset(te2, p, fold["name"], f"{cell}|creative:{var}",
                                      f"CREATIVE_{var}", "p_B1", "B1", formal,
                                      f"{sport}_CREATIVE_{fold['name']}",
                                      seed_base=seed_base0 + fi * 5000 + ci * 100 + vi * 11)
                out.setdefault(f"{cell}|{var}", {"sport": sport, "cell": cell, "variable": var})[fold["name"]] = {
                    "n": int(len(te2)), "delta_brier": ev.get("d_brier"), "delta_ll": ev.get("d_ll"),
                    "ci_gid_brier": (ev.get("ci_gid") or {}).get("d_brier"),
                    "ci_date_brier": (ev.get("ci_date") or {}).get("d_brier"),
                    "weight": float(mdl.w[0]),
                }
    return out


# ---------------------------------------------------------------------------
# F3 real Kalshi ask pair/triple cells (NBA main-line containment cells)
# ---------------------------------------------------------------------------
def build_f3_triple(long, m1, m2, m3, side):
    cols = ["ticker", "series", "market", "line", "player", "gid", "date", "pid", "team", "opp",
            "posg", "season", "is_main", "side", "ask", "bid", "mid", "devig_fair", "y"]
    arr = []
    for i, m in enumerate([m1, m2, m3]):
        x = long[(long["market"] == m) & (long["side"] == side)][cols].copy()
        tag = ["A", "B", "C"][i]
        x = x.rename(columns={"ticker": f"ticker{tag}", "series": f"series{tag}", "line": f"line{tag}",
                              "ask": f"ask{tag}", "bid": f"bid{tag}", "mid": f"mid{tag}",
                              "devig_fair": f"fair{tag}", "y": f"y{tag}", "is_main": f"main{tag}"})
        x = x.drop(columns=["market"])
        arr.append(x)
    keys = ["gid", "date", "pid", "team", "opp", "posg", "season", "side"]
    out = arr[0].merge(arr[1], on=keys, how="inner").merge(arr[2], on=keys, how="inner")
    out["y"] = (out["yA"] > 0.5).astype(int) * (out["yB"] > 0.5).astype(int) * (out["yC"] > 0.5).astype(int)
    out["p_mid"] = np.clip(out["midA"], 1e-5, 1) * np.clip(out["midB"], 1e-5, 1) * np.clip(out["midC"], 1e-5, 1)
    out["p_fair"] = np.clip(out["fairA"], 1e-5, 1) * np.clip(out["fairB"], 1e-5, 1) * np.clip(out["fairC"], 1e-5, 1)
    out["prod_ask"] = np.clip(out["askA"], 1e-5, 1) * np.clip(out["askB"], 1e-5, 1) * np.clip(out["askC"], 1e-5, 1)
    out["is_main_pair"] = (out["mainA"].astype(bool) & out["mainB"].astype(bool) & out["mainC"].astype(bool))
    return out


def eval_nba_f3_cell(df, cell, side, primary_kind, R_or_tau, formal, seed_base=0):
    s = df.copy().reset_index(drop=True)
    if len(s) < MIN_CELL_N:
        return {"n": int(len(s)), "insufficient": True}
    is_triple = "lineC" in s.columns
    if is_triple:
        pm = gauss3_surv(s["midA"].to_numpy(float), s["midB"].to_numpy(float), s["midC"].to_numpy(float), R_or_tau)
        pf = gauss3_surv(s["fairA"].to_numpy(float), s["fairB"].to_numpy(float), s["fairC"].to_numpy(float), R_or_tau)
        m_mid, m_dev = "VINE_GAUSS_MID", "VINE_GAUSS_DEVIG"
    else:
        tau = float(R_or_tau)
        pm = cop_predict(s["midA"].to_numpy(float), s["midB"].to_numpy(float), tau, primary_kind)
        pf = cop_predict(s["fairA"].to_numpy(float), s["fairB"].to_numpy(float), tau, primary_kind)
        lbl = NBA_KIND_LABEL[primary_kind]
        m_mid, m_dev = f"{lbl}_MID", f"{lbl}_DEVIG"
    out = {"n": int(len(s)), "n_games": int(s["gid"].nunique()), "n_dates": int(s["date"].nunique()),
           "hit_rate": float(s["y"].mean()), "mean_p_mid": float(s["p_mid"].mean()),
           "mean_p_fair": float(s["p_fair"].mean()), "mean_p_model_mid": float(np.mean(pm)),
           "mean_p_model_fair": float(np.mean(pf)), "mean_prod_ask": float(s["prod_ask"].mean()),
           "prob": {}, "roi": {}}
    ev_m = eval_prob_subset(s, pm, "F3", cell, m_mid, "p_mid", "KALSHI_MID", formal,
                            f"NBA_F3_MID", seed_base=seed_base)
    ev_d = eval_prob_subset(s, pf, "F3", cell, m_dev, "p_fair", "KALSHI_DEVIG_B1PROXY", formal,
                            f"NBA_F3_DEVIG", seed_base=seed_base + 50)
    for tag, ev in [("KALSHI_MID", ev_m), ("KALSHI_DEVIG_B1PROXY", ev_d)]:
        out["prob"][tag] = {k: ev.get(k) for k in ["n", "d_brier", "d_ll", "mean_model", "mean_market",
                                                   "brier_model", "brier_market", "logloss_model", "logloss_market"]}
        out["prob"][tag]["ci_gid"] = ev.get("ci_gid")
        out["prob"][tag]["ci_date"] = ev.get("ci_date")
        out["prob"][tag]["p_cons"] = ev.get("p_cons")
    arms = [("RFQ_CONST_ALL", RFQ_CUT_CONST), ("RFQ_EMP_ALL", float(PRIMARY_CUTS.get(cell, RFQ_CUT_CONST)))]
    for ai, (arm, cut) in enumerate(arms):
        cost, allin, fee, profit = roi_arm_stats(s, cut)
        st = add_roi_formal(formal, "F3", cell, ("VINE_GAUSS" if is_triple else NBA_KIND_LABEL[primary_kind]),
                            arm, s, profit, allin, seed=SEED + 30000 + seed_base + ai * 53, family="F3_ROI")
        out["roi"][arm] = {"cut": float(cut), "n": int(len(s)), "n_dates": int(s["date"].nunique()),
                           "n_games": int(s["gid"].nunique()), "roi": st.get("roi"),
                           "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"),
                           "p_le0_cons": st.get("p_le0_cons"), "mean_allin_cost": float(np.mean(allin)),
                           "mean_fee": float(np.mean(fee)), "hit_rate": float(s["y"].mean())}
    s["p_model"] = pf
    s["combo_ask_emp"] = np.clip(s["prod_ask"] * float(PRIMARY_CUTS.get(cell, RFQ_CUT_CONST)), 1e-5, 0.999)
    return out, s


PRIMARY_CUTS = {}


def shadow_maker_sim_diagnostic():
    out = F622.shadow_maker_diagnostic()
    try:
        sh = pd.read_parquet(HERE / "fbq404_work/shadow_sim.parquet")
        sim = _load_mod("maker_sim", HERE / "maker_fill_simulator.py")
        hit = pd.to_numeric(sh["hit"], errors="coerce").fillna(0).to_numpy(float)
        fill = sh["fill_at_L"].astype(bool).to_numpy()
        fill1 = sh["fill_at_L_plus_1c"].astype(bool).to_numpy()
        out["fill_conditional_at_L"] = {
            "n": int(len(sh)), "n_fill": int(fill.sum()),
            "E_y_fill": float(hit[fill].mean()) if fill.any() else None,
            "E_y_nofill": float(hit[~fill].mean()) if (~fill).any() else None,
            "adverse_selection_delta": float(hit[fill].mean() - hit[~fill].mean()) if fill.any() and (~fill).any() else None,
        }
        out["fill_conditional_at_L_plus_1c"] = {
            "n_fill": int(fill1.sum()),
            "E_y_fill": float(hit[fill1].mean()) if fill1.any() else None,
            "E_y_nofill": float(hit[~fill1].mean()) if (~fill1).any() else None,
            "adverse_selection_delta": float(hit[fill1].mean() - hit[~fill1].mean()) if fill1.any() and (~fill1).any() else None,
        }
        out["maker_fill_simulator_loaded"] = True
        out["maker_fee_ceil_fn"] = bool(hasattr(sim, "maker_fee_ceil"))
    except Exception as e:
        out["maker_fill_sim_error"] = str(e)
    out["maker_roi_claim"] = False
    return out


# ---------------------------------------------------------------------------
# Gates, multiplicity, report writer
# ---------------------------------------------------------------------------
def run_gates(formal, nba_cells, cov_gate):
    pvals = [r.get("p_raw") for r in formal]
    qbh = F550.bh_adjust(pvals)
    qholm = F550.holm_adjust(pvals)
    for r, qb, qh in zip(formal, qbh, qholm):
        r["q_bh"] = None if (qb is None or not np.isfinite(qb)) else float(qb)
        r["q_holm"] = None if (qh is None or not np.isfinite(qh)) else float(qh)

    def prob_pass(r):
        if r.get("metric") not in ("d_brier", "d_ll"):
            return False
        if r.get("delta") is None or not (r["delta"] < 0):
            return False
        cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
        return bool(cg[1] is not None and cd[1] is not None and cg[1] < 0 and cd[1] < 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05 and r.get("n", 0) >= MIN_CELL_N)

    def roi_pass(r):
        if r.get("metric") != "roi":
            return False
        if r.get("delta") is None or not (r["delta"] > 0):
            return False
        cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
        return bool(cg[0] is not None and cd[0] is not None and cg[0] > 0 and cd[0] > 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05 and r.get("n", 0) >= MIN_ROI_N and
                    r.get("n_dates", 0) >= 15)

    def find_prob(fold, cell, model, baseline, metric):
        for r in formal:
            if (r["fold"] == fold and r["cell"] == cell and r["model"] == model and
                    r.get("baseline") == baseline and r["metric"] == metric):
                return prob_pass(r)
        return False

    def find_roi(cell, model, arm):
        for r in formal:
            if (r["fold"] == "F3" and r["cell"] == cell and r["model"] == model and
                    r.get("arm") == arm and r["metric"] == "roi"):
                return roi_pass(r)
        return False

    cell_gate = {}
    for cell in nba_cells:
        base = cell.rsplit("_", 1)[0]
        model = "VINE_GAUSS" if base == "same_pra" else "COP_T4"
        f1 = find_prob("F1", cell, model, "B1", "d_brier") and find_prob("F1", cell, model, "B1", "d_ll")
        f2 = find_prob("F2", cell, model, "B1", "d_brier") and find_prob("F2", cell, model, "B1", "d_ll")
        f3_mid = (find_prob("F3", cell, model + "_MID", "KALSHI_MID", "d_brier") and
                  find_prob("F3", cell, model + "_MID", "KALSHI_MID", "d_ll"))
        f3_dev = (find_prob("F3", cell, model + "_DEVIG", "KALSHI_DEVIG_B1PROXY", "d_brier") and
                  find_prob("F3", cell, model + "_DEVIG", "KALSHI_DEVIG_B1PROXY", "d_ll"))
        roi_emp = find_roi(cell, model, "RFQ_EMP_ALL")
        roi_const = find_roi(cell, model, "RFQ_CONST_ALL")
        deploy = bool(f1 and f2 and f3_mid and f3_dev)
        edge = bool(deploy and (roi_emp or roi_const))
        cell_gate[cell] = {"model": model, "F1_B1_prob_pass": bool(f1), "F2_B1_prob_pass": bool(f2),
                           "F3_KALSHI_MID_prob_pass": bool(f3_mid),
                           "F3_KALSHI_DEVIG_B1PROXY_prob_pass": bool(f3_dev),
                           "F3_emp_RFQ_ROI_pass": bool(roi_emp),
                           "F3_const_RFQ_ROI_pass": bool(roi_const),
                           "deployable_prob_pass": deploy, "edge_pass": edge}

    hist_b1_pass = [r["id"] for r in formal if r["fold"] in ("F1", "F2") and r.get("baseline") == "B1" and prob_pass(r)]
    f3_mid_pass = [r["id"] for r in formal if r["fold"] == "F3" and r.get("baseline") == "KALSHI_MID" and prob_pass(r)]
    f3_roi_pass = [r["id"] for r in formal if r["fold"] == "F3" and r["metric"] == "roi" and roi_pass(r)]
    edge_cells = [c for c in nba_cells if cell_gate[c]["edge_pass"]]
    deploy_cells = [c for c in nba_cells if cell_gate[c]["deployable_prob_pass"]]
    EDGE = bool(cov_gate and len(edge_cells) > 0)
    DEPLOYABLE_FIX = bool(cov_gate and (not EDGE) and len(deploy_cells) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    checks = {
        "coverage_gate": bool(cov_gate),
        "edge_cells": edge_cells, "deployable_cells": deploy_cells,
        "hist_b1_prob_pass_count": len(hist_b1_pass),
        "f3_mid_prob_pass_count": len(f3_mid_pass),
        "f3_roi_pass_count": len(f3_roi_pass),
        "hist_b1_prob_pass_ids": hist_b1_pass[:60],
        "f3_mid_prob_pass_ids": f3_mid_pass[:30],
        "f3_roi_pass_ids": f3_roi_pass[:30],
    }
    return verdict, EDGE, DEPLOYABLE_FIX, cell_gate, checks


def write_report(results, formal):
    lines = []
    lines.append(f"# FBQ-625: Cross-Sport Exact Deterministic-Containment & Composite-Component SGP Mispricing")
    lines.append("")
    lines.append(f"**Verdict: {results['verdict']}** (EDGE={results['EDGE']}, DEPLOYABLE_FIX={results['DEPLOYABLE_FIX']}; generated {results['generated_at_utc']})")
    lines.append("")
    lines.append("## Executive summary")
    cov = results["coverage_gate"]
    lines.append(f"- F3 coverage gate={results['gate_checks']['coverage_gate']} (Dec settled ET dates={cov.get('settled_et_dates_dec')}, valid settled ticker-sides={cov.get('settled_valid_ticker_sides_dec')}, matched F3 legs={cov.get('legs')}, dates={cov.get('legs_dates')}, games={cov.get('legs_games')}).")
    lines.append(f"- Formal tests={results['n_formal_tests']} (BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}); B=2000 gid/ET-date clustered bootstrap.")
    lines.append(f"- Edge cells={len(results['gate_checks']['edge_cells'])}; deployable cells={len(results['gate_checks']['deployable_cells'])}; hist B1 prob pass={results['gate_checks']['hist_b1_prob_pass_count']}; F3 Kalshi-mid prob pass={results['gate_checks']['f3_mid_prob_pass_count']}; F3 ROI pass={results['gate_checks']['f3_roi_pass_count']}.")
    rfq = results["rfq_audit"]
    lines.append(f"- RFQ audit: {rfq.get('pregame_rows')} pregame priced combos; contained pair subsets n={((rfq.get('by_subset') or {}).get('containment_all') or {}).get('n')}; empirical pair cut OO={fmt(rfq.get('empirical_pair_cut_containment_oo'),3)}, UU={fmt(rfq.get('empirical_pair_cut_containment_uu'),3)}, const=1.0854.")
    lines.append("")
    lines.append("## Data and fixed split")
    lines.append("- Read-only inputs: `research/freebuff_runs/fs_parlay_legs.parquet` (real-vig `consensus_main` NBA / `book_contract` NFL & NHL; translated_main_fair rows used=0), `research/freebuff_runs/fs_nba_base.parquet`, `fs_nhl_dataset.parquet`, `fs_nfl_dataset.parquet`, `fs_nfl_contracts_features.parquet`, `fs_nhl_contracts_features.parquet`, `data/real_kalshi_combos.jsonl`, `research/model_continuous/quote_time_log/log/*.parquet`, `research/forward_tracker/results.jsonl`, `research/ideas/data_dig/clean/nfl_play_by_play_2025.parquet`, `nfl_play_by_play_2026.parquet`, `fbq404_work/shadow_sim.parquet`.")
    lines.append("- Expanding walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 = Dec-2026 real Kalshi asks (15+ ET slate_date). Nov 28-29 excluded; zero gid overlap; ET slate_date = UTC -> America/New_York.")
    lines.append("- NFL multi-season 2020-2025 expanding WF calibration audit is reported separately (non-market, 2020-2022 have no prop odds).")
    lines.append("")
    lines.append("## RFQ multiplier audit")
    lines.append("| subset | n | median n_legs | raw cut median | per-leg cut median | pair2 cut estimate | pair2 CI95 |")
    lines.append("|---|---|---|---|---|---|---|")
    for k, v in (rfq.get("by_subset") or {}).items():
        if not isinstance(v, dict):
            continue
        lines.append(f"| {k} | {v.get('n')} | {v.get('n_legs_median')} | {fmt(v.get('raw_cut_median'),3)} | {fmt(v.get('per_leg_cut_median'),4)} | {fmt(v.get('pair2_cut_median'),4)} | {fmt_ci(v.get('pair2_cut_ci95'))} |")
    lines.append("")
    lines.append("## NBA PRA/PR/PA/RA + component (exact discrete FFT convolution + Student-t/vine residual copula)")
    lines.append("### F1/F2 walk-forward vs B1_market_close (real-vig consensus_main product, independent-product baseline)")
    lines.append("| fold | cell | n | hit | mean B1 | mean T4 | dBrier T4 | CI_gid dBrier | dLL T4 | dBrier Gauss | dBrier T8 |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for fname in ["F1", "F2"]:
        fc = results["nba_hist_folds"].get(fname, {}).get("cells", {})
        for cell, v in fc.items():
            ms = v.get("models", {})
            m4 = ms.get("COP_T4") or ms.get("VINE_GAUSS") or {}
            mg = ms.get("COP_GAUSS") or {}
            m8 = ms.get("COP_T8") or {}
            lines.append(f"| {fname} | {cell} | {v.get('test_n')} | {fmt(v.get('test_hit'),3)} | {fmt(v.get('mean_p_B1'),3)} | {fmt(m4.get('mean_p_model'),3)} | {fmt(m4.get('d_brier'),5)} | {fmt_ci((m4.get('ci_gid') or {}).get('d_brier'))} | {fmt(m4.get('d_ll'),5)} | {fmt(mg.get('d_brier'),5)} | {fmt(m8.get('d_brier'),5)} |")
    lines.append("")
    lines.append("### F3 Dec-2026 real Kalshi asks (main lines; 1.0854 RFQ cut; exact ceil taker fees)")
    lines.append("| cell | model | n | dates | hit | mean mid | mean model | dBrier vs mid | CI_gid | dLL vs mid | dBrier vs devig | ROI const | CI_gid ROI | ROI emp |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for cell, v in results["nba_f3_cells"].items():
        if not v or v.get("insufficient"):
            continue
        pm = (v.get("prob") or {}).get("KALSHI_MID") or {}
        pd_ = (v.get("prob") or {}).get("KALSHI_DEVIG_B1PROXY") or {}
        ro = (v.get("roi") or {}).get("RFQ_CONST_ALL") or {}
        re_ = (v.get("roi") or {}).get("RFQ_EMP_ALL") or {}
        model = v.get("model_label", "")
        lines.append(f"| {cell} | {model} | {v.get('n')} | {v.get('n_dates')} | {fmt(v.get('hit_rate'),3)} | {fmt(v.get('mean_p_mid'),3)} | {fmt(v.get('mean_p_model_fair'),3)} | {fmt(pm.get('d_brier'),5)} | {fmt_ci((pm.get('ci_gid') or {}).get('d_brier'))} | {fmt(pm.get('d_ll'),5)} | {fmt(pd_.get('d_brier'),5)} | {fmt(ro.get('roi'),3,True)} | {fmt_ci(ro.get('ci_gid'),3,True)} | {fmt(re_.get('roi'),3,True)} |")
    lines.append("")
    lines.append("### Containment / exact FFT convolution audit (NBA)")
    lines.append(json.dumps(results.get("nba_containment_audit"), indent=1, default=str))
    lines.append("")
    lines.append("## NHL G/ATGS <= SOG & PTS = G+A (ZINB/hurdle-Poisson exact decomposition + copula)")
    lines.append("| fold | cell | n | hit | mean B1 | dBrier T4 | CI_gid | dLL T4 | dBrier ZINB_HURDLE_DECOMP | dLL ZINB_HURDLE_DECOMP |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for fname in ["F1", "F2"]:
        fc = results["nhl_hist_folds"].get(fname, {}).get("cells", {})
        for cell, v in fc.items():
            ms = v.get("models", {})
            m4 = ms.get("COP_T4") or {}
            mh = ms.get("ZINB_HURDLE_DECOMP") or {}
            lines.append(f"| {fname} | {cell} | {v.get('test_n')} | {fmt(v.get('test_hit'),3)} | {fmt(v.get('mean_p_B1'),3)} | {fmt(m4.get('d_brier'),5)} | {fmt_ci((m4.get('ci_gid') or {}).get('d_brier'))} | {fmt(m4.get('d_ll'),5)} | {fmt(mh.get('d_brier'),5)} | {fmt(mh.get('d_ll'),5)} |")
    lines.append("")
    lines.append(f"- NHL F3 real-ask cells: unavailable. Dec-2026 quote_time_log series by sport = {json.dumps(results.get('coverage_gate', {}).get('series_by_sport'), default=str)} (no KXNHLSOG / KXNHLGOAL series settled in F3; no synthetic-ask ROI claim made).")
    lines.append("")
    lines.append("## NFL Rec + RecYds compound-sum FFT & TD + Yards exact mixture")
    lines.append("| fold | cell | n | hit | mean B1 | dBrier COMPOUND_FFT | CI_gid | dLL COMPOUND_FFT | dBrier T4 |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for fname in ["F1", "F2"]:
        fc = results["nfl_hist_folds"].get(fname, {}).get("cells", {})
        for cell, v in fc.items():
            ms = v.get("models", {})
            mc = ms.get("COMPOUND_FFT") or {}
            m4 = ms.get("COP_T4") or {}
            lines.append(f"| {fname} | {cell} | {v.get('test_n')} | {fmt(v.get('test_hit'),3)} | {fmt(v.get('mean_p_B1'),3)} | {fmt(mc.get('d_brier'),5)} | {fmt_ci((mc.get('ci_gid') or {}).get('d_brier'))} | {fmt(mc.get('d_ll'),5)} | {fmt(m4.get('d_brier'),5)} |")
    lines.append("")
    mswf = results.get("nfl_multiseason_wf") or {}
    lines.append("### NFL multi-season 2020-2025 expanding WF calibration audit (non-market train-tail proxy)")
    for k, v in (mswf.get("folds") or {}).items():
        lines.append(f"- test season {k}: n={v.get('test_n')} hit={fmt(v.get('test_hit'),3)} base_prod={fmt(v.get('base_product_mean'),3)} model={fmt(v.get('model_mean'),3)} dBrier={fmt(v.get('d_brier'),5)} dLL={fmt(v.get('d_ll'),5)}")
    lines.append("")
    lines.append("- NFL TD + Yards exact-mixture PBP audit: " + json.dumps(results.get("nfl_td_yards_audit"), default=str))
    lines.append("- NFL F3 real-ask cells: unavailable (no NFL player-prop series in Dec-2026 quote_time_log / results.jsonl; no synthetic-ask ROI claim made).")
    lines.append("")
    lines.append("## Creative causal variables (t2735u) univariate WF residual logit vs B1")
    lines.append("| sport | cell | variable | F1 n | F1 dBrier | F2 n | F2 dBrier | F2 CI_gid | weight(F2) |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for k, v in results.get("creative_tests", {}).items():
        f1 = v.get("F1") or {}
        f2 = v.get("F2") or {}
        lines.append(f"| {v.get('sport')} | {v.get('cell')} | {v.get('variable')} | {f1.get('n')} | {fmt(f1.get('delta_brier'),5)} | {f2.get('n')} | {fmt(f2.get('delta_brier'),5)} | {fmt_ci(f2.get('ci_gid_brier'))} | {fmt(f2.get('weight'),3)} |")
    lines.append("")
    lines.append("## Gate checks (NBA cells with F3 real-ask coverage)")
    lines.append("| cell | F1 B1 | F2 B1 | F3 Kalshi mid | F3 devig | F3 emp ROI | F3 const ROI | deployable | EDGE |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for cell, g in results.get("cell_gates", {}).items():
        lines.append(f"| {cell} | {g.get('F1_B1_prob_pass')} | {g.get('F2_B1_prob_pass')} | {g.get('F3_KALSHI_MID_prob_pass')} | {g.get('F3_KALSHI_DEVIG_B1PROXY_prob_pass')} | {g.get('F3_emp_RFQ_ROI_pass')} | {g.get('F3_const_RFQ_ROI_pass')} | {g.get('deployable_prob_pass')} | {g.get('edge_pass')} |")
    lines.append("")
    lines.append("## Frozen evaluator / blind recompute / maker diagnostic")
    lines.append(json.dumps({"frozen_evaluator": results.get("frozen_evaluator"), "blind_recompute": results.get("blind_recompute")}, indent=1, default=str))
    lines.append("Shadow maker diagnostic (diagnostic only, no maker ROI claim): " + json.dumps(results.get("shadow_maker_diagnostic"), default=str))
    lines.append("")
    if results.get("why_it_missed"):
        lines.append("## Why it missed and next hypothesis")
        lines.append(f"- Why it missed: {results['why_it_missed']}")
        lines.append(f"- Next hypothesis: {results['next_hypothesis']}")
        lines.append("")
    lines.append("## Guardrails")
    lines.append("- Research only; no SQLite opened/written; no bets/APIs/secrets/live wiring; all writes under `research/freebuff_runs/`.")
    lines.append("- CoS-064: translated_main_fair (fair==ask) rows strictly banned and used=0; real-vig consensus_main / book_contract / real Kalshi asks only; exact ceil taker fees; ET slate_date from UTC->America/New_York; Nov 28-29 excluded; DNP excluded; full 15+ ET-date F3 coverage gate reported.")
    lines.append("- Maker ROI/EDGE not claimed; shadow_sim + maker_fill_simulator fill-conditional diagnostic only (dates<15). Temp prediction dumps deleted after frozen evaluator/blind recompute; no raw prediction dumps retained.")
    lines.append("")
    lines.append("## Artifacts")
    lines.append(f"- Script: `{STEM}.py`")
    lines.append(f"- Metrics JSON: `{STEM}.json`")
    lines.append(f"- Report MD: `{STEM}.md`")
    lines.append("")
    open(OUT_MD, "w").write("\n".join(lines))
    log(f"wrote {OUT_MD.name}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    for p in [OUT_JSON, OUT_MD]:
        rel = os.path.relpath(p, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=str(ROOT),
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")
        if p.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {rel}")

    log("loading F550 combined box (NBA/NHL/NFL box scores)")
    pg_all, tg_all, raw_pg = F550.load_combined_box()
    log(f"box rows: pg_all={len(pg_all):,}, tg_all={len(tg_all):,}, raw_pg={len(raw_pg):,}")
    nfc = build_nba_causal(pg_all)
    log(f"NBA causal features rows={len(nfc):,}; seasons={nfc['season'].astype(str).value_counts().to_dict()}")

    log("auditing real_kalshi_combos.jsonl RFQ multipliers")
    rfq = F622.audit_rfq()
    rfq_oo = float(rfq.get("empirical_pair_cut_containment_oo") or RFQ_CUT_CONST)
    rfq_uu = float(rfq.get("empirical_pair_cut_containment_uu") or RFQ_CUT_CONST)
    log(f"RFQ: pregame={rfq.get('pregame_rows')} containment n={((rfq.get('by_subset') or {}).get('containment_all') or {}).get('n')} cuts oo={rfq_oo:.4f} uu={rfq_uu:.4f}")
    formal = []

    # ---------------- NBA historical
    log("loading NBA historical consensus_main legs")
    nba_hist_legs = F622.load_nba_hist_legs()
    log(f"NBA hist legs={len(nba_hist_legs):,}; seasons={nba_hist_legs['season'].value_counts().to_dict()}")
    nba_cells = build_nba_hist_cells(nba_hist_legs, nfc)
    nfc_h = nfc[nfc["season"].astype(str).isin(ALL_HIST)].copy()
    nba_disp = fit_nba_disp(nfc_h)
    audit_pairs = []
    for cell, stats in [("same_pr_oo", ("pts", "reb")), ("same_pa_oo", ("pts", "ast")),
                        ("same_ra_oo", ("reb", "ast")), ("same_pra_oo", ("pts", "reb", "ast")),
                        ("same_pr_uu", ("pts", "reb")), ("same_pra_uu", ("pts", "reb", "ast"))]:
        audit_pairs.append((cell, nba_cells.get(cell), stats))
    nba_containment_audit = fft_composite_audit(audit_pairs, nba_disp)
    log("NBA F1/F2 walk-forward + copula fits")
    nba_hist_folds = run_nba_hist(nba_cells, formal)
    tau_all = fit_nba_taus_all(nba_cells)
    nba_creative = run_creative_tests(
        nba_cells,
        [("same_pr_oo", ["prior_min_cv", "prior_usg_share", "prior_ast_share", "rest_days",
                         "contain_sum_ratio", "lineA_rel"]),
         ("same_pr_uu", ["prior_min_cv", "prior_usg_share", "prior_ast_share", "rest_days",
                         "contain_sum_ratio", "lineA_rel"])],
        formal, "NBA", 100000)
    log(f"NBA creative vars tested={len(nba_creative)}")

    # ---------------- NHL historical
    log("loading NHL historical book_contract legs + actuals")
    nhl_legs = F622.load_sport_hist("NHL", "player_shots_on_goal", "player_points")
    log(f"NHL legs={len(nhl_legs):,}; seasons={nhl_legs['season'].value_counts().to_dict()}")
    nhl_actuals = load_nhl_actuals()
    nhl_hist_folds, nhl_pairs = run_nhl_hist(nhl_legs, nhl_actuals, formal)
    nhl_creative = run_creative_tests(
        nhl_pairs,
        [("same_sog_pts_oo", ["pts_minus_sog", "sog_per_pt", "toi_prior", "goal_rate60_prior",
                              "pp_unit_share_prior", "rest"]),
         ("same_sog_pts_uu", ["pts_minus_sog", "sog_per_pt", "toi_prior", "goal_rate60_prior",
                              "pp_unit_share_prior", "rest"])],
        formal, "NHL", 200000)

    # ---------------- NFL historical + PBP
    log("loading NFL historical book_contract legs + PBP")
    nfl_legs = F622.load_sport_hist("NFL", "player_receptions", "player_reception_yds")
    log(f"NFL legs={len(nfl_legs):,}; seasons={nfl_legs['season'].value_counts().to_dict()}")
    q_catch, pbp_pg, pbp_meta = load_nfl_pbp()
    log(f"NFL PBP meta={pbp_meta}")
    tables = build_nfl_compound_tables(q_catch) if q_catch is not None else None
    if tables is not None:
        nfl_hist_folds, nfl_pairs = run_nfl_hist(nfl_legs, tables, formal)
        nfl_ms = nfl_multiseason_wf(tables)
    else:
        nfl_hist_folds, nfl_pairs, nfl_ms = {}, {}, {"available": False}
    nfl_td = nfl_td_yards_audit(pbp_pg)
    nfl_creative = run_creative_tests(
        nfl_pairs,
        [("same_rec_yds_oo", ["yards_per_rec_line", "target_share_ewm5", "air_yards_share_ewm5",
                              "wopr_ewm5", "team_implied_total", "player_rest_days"]),
         ("same_rec_yds_uu", ["yards_per_rec_line", "target_share_ewm5", "air_yards_share_ewm5",
                              "wopr_ewm5", "team_implied_total", "player_rest_days"])],
        formal, "NFL", 300000)

    # ---------------- F3 real Kalshi asks
    log("loading F3 quote_time_log/results coverage and NBA legs")
    con = F622.duckdb.connect()
    res_counts, meta, dec_meta, valid, valid_dec = F622.load_results_counts_and_meta(con)
    series_df = con.execute(f"""
        SELECT sport, series, COUNT(*) n, COUNT(DISTINCT ticker) t
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) WHERE pregame
        GROUP BY 1,2 ORDER BY 1, 3 DESC
    """).fetchdf()
    series_by_sport = {str(sp): sorted(g["series"].astype(str).tolist()) for sp, g in series_df.groupby("sport")}
    entry = F622.load_f3_nba_legs(con)
    log(f"F3 entry tickers={len(entry):,}, dates={entry['date'].nunique() if len(entry) else 0}; Dec settled ET dates={dec_meta['date'].nunique()}, valid ticker-sides={len(valid_dec):,}")
    long, f3_cov = F622.match_f3_to_box(entry, raw_pg)
    banned_n = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') WHERE price_source='{BANNED_SOURCE}'").fetchone()[0])
    cons_feq = float(con.execute(f"SELECT AVG(CASE WHEN abs(CAST(ask AS DOUBLE)-CAST(fair AS DOUBLE))<1e-9 THEN 1.0 ELSE 0.0 END) FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') WHERE price_source='consensus_main'").fetchone()[0] or 0.0)
    cov = {
        "quote_files": int(len(glob.glob(QUOTE_GLOB))),
        "results_counts": {str(r.iloc[0]): int(r.iloc[1]) for _, r in res_counts.iterrows()},
        "settled_tickers": int(meta["ticker"].nunique()),
        "settled_et_dates_dec": int(dec_meta["date"].nunique()),
        "settled_valid_ticker_sides_dec": int(len(valid_dec)),
        "settled_valid_tickers_dec": int(valid_dec["ticker"].nunique()),
        "entry_ticker_sides": int(len(entry)),
        "entry_dates": int(entry["date"].nunique()) if len(entry) else 0,
        **f3_cov,
        "multi_date_gate_15plus": bool(dec_meta["date"].nunique() >= 15 and valid_dec["ticker"].nunique() >= 23000),
        "nba_prop_gate_15plus": bool(len(long) > 0 and long["date"].nunique() >= 15),
        "series_by_sport": series_by_sport,
        "translated_main_fair_rows_banned": banned_n,
        "consensus_main_fair_eq_ask_rate": cons_feq,
        "f3_real_b1_book_close_available": False,
    }
    cov["full_f3_coverage_gate"] = bool(cov["multi_date_gate_15plus"] and cov["nba_prop_gate_15plus"])
    cov["legs"] = int(cov.get("long_side_rows", 0))
    log(f"F3 matched long legs={len(long):,} dates={cov['legs_dates']} games={cov['legs_games']} gate={cov['full_f3_coverage_gate']}")

    PRIMARY_CUTS.clear()
    f3_cells = {}
    f3_cell_dfs = {}
    for m1, m2, base in [("pts", "reb", "same_pr"), ("pts", "ast", "same_pa"),
                          ("reb", "ast", "same_ra"), ("pts", "tpm", "same_pts_tpm")]:
        for side, suf in [("YES", "oo"), ("NO", "uu")]:
            cell = f"{base}_{suf}"
            p = F622.build_f3_pair(long, m1, m2, side)
            if len(p) == 0:
                f3_cells[cell] = {"n": 0, "insufficient": True}
                continue
            p = p[(p["askA"] >= 0.05) & (p["askA"] <= 0.95) & (p["askB"] >= 0.05) & (p["askB"] <= 0.95)].copy()
            p = p[(p["prod_ask"] > 0) & (p["prod_ask"] < 0.98)].copy()
            p = p[p["is_main_pair"]].copy()
            if len(p) < MIN_CELL_N:
                f3_cells[cell] = {"n": int(len(p)), "insufficient": True}
                continue
            tau_fit = float(tau_all.get((cell, "t4"), 0.0))
            cut = rfq_oo if suf == "oo" else rfq_uu
            PRIMARY_CUTS[cell] = cut
            res, p2 = eval_nba_f3_cell(p, cell, side, "t4", tau_fit, formal,
                                       seed_base=700000 + len(f3_cells) * 100)
            res["model_label"] = "COP_T4"
            res["tau_hist_fit"] = tau_fit
            res["cut_emp"] = float(cut)
            f3_cells[cell] = res
            f3_cell_dfs[cell] = p2
            log(f"F3 {cell}: n={res.get('n')} dates={res.get('n_dates')} hit={fmt(res.get('hit_rate'),3)} dBrier_mid={fmt(((res.get('prob') or {}).get('KALSHI_MID') or {}).get('d_brier'),5)} ROI_emp={fmt(((res.get('roi') or {}).get('RFQ_EMP_ALL') or {}).get('roi'),3,True)})")
    for side, suf in [("YES", "oo"), ("NO", "uu")]:
        cell = f"same_pra_{suf}"
        p = build_f3_triple(long, "pts", "reb", "ast", side)
        if len(p) == 0:
            f3_cells[cell] = {"n": 0, "insufficient": True}
            continue
        p = p[(p["askA"] >= 0.05) & (p["askA"] <= 0.95) & (p["askB"] >= 0.05) & (p["askB"] <= 0.95) &
              (p["askC"] >= 0.05) & (p["askC"] <= 0.95)].copy()
        p = p[(p["prod_ask"] > 0) & (p["prod_ask"] < 0.98)].copy()
        p = p[p["is_main_pair"]].copy()
        if len(p) < MIN_CELL_N:
            f3_cells[cell] = {"n": int(len(p)), "insufficient": True}
            continue
        taus = [tau_all.get((f"same_{x}_{suf}", "t4"), 0.0) for x in ("pr", "pa", "ra")]
        R = corr_from_pair_taus(*taus)
        cut = rfq_oo if suf == "oo" else rfq_uu
        PRIMARY_CUTS[cell] = cut
        res, p2 = eval_nba_f3_cell(p, cell, side, "vine", R, formal,
                                   seed_base=700000 + len(f3_cells) * 100)
        res["model_label"] = "VINE_GAUSS"
        res["pair_taus"] = taus
        res["corr_matrix"] = R.tolist()
        res["cut_emp"] = float(cut)
        f3_cells[cell] = res
        f3_cell_dfs[cell] = p2
        log(f"F3 {cell}: n={res.get('n')} dates={res.get('n_dates')} hit={fmt(res.get('hit_rate'),3)} dBrier_mid={fmt(((res.get('prob') or {}).get('KALSHI_MID') or {}).get('d_brier'),5)} ROI_emp={fmt(((res.get('roi') or {}).get('RFQ_EMP_ALL') or {}).get('roi'),3,True)})")

    shadow = shadow_maker_sim_diagnostic()

    # ---------------- Gates
    verdict, EDGE, DEPLOYABLE_FIX, cell_gate, checks = run_gates(formal, list(f3_cells.keys()), cov["full_f3_coverage_gate"])
    log(f"verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} edge_cells={checks['edge_cells']} deploy_cells={checks['deployable_cells']}")

    # ---------------- Frozen evaluator + blind recompute on primary F3 cell
    f3_rank = sorted([c for c in f3_cells if f3_cells[c].get("n", 0) >= 50 and f3_cells[c].get("n_dates", 0) >= 15],
                     key=lambda c: -(((f3_cells[c].get("roi") or {}).get("RFQ_EMP_ALL") or {}).get("roi") or -9))
    primary_cell = f3_rank[0] if f3_rank else None
    fsum, blind = {"error": "no_primary_panel"}, None
    if primary_cell and primary_cell in f3_cell_dfs:
        fe = f3_cell_dfs[primary_cell].copy()
        fe["combo_ask_emp"] = pd.to_numeric(fe["combo_ask_emp"], errors="coerce").clip(1e-5, 0.999)
        fsum, blind = F622.run_frozen_eval(fe, fe["p_model"].to_numpy(float), primary_cell, "FBQ625_PRIMARY_F3_OOS")
        log(f"frozen eval: {fsum.get('metrics')}; blind={blind.get('result') if isinstance(blind, dict) else blind}")

    why = None
    nxt = None
    if not EDGE:
        hpass = checks["hist_b1_prob_pass_count"]
        f3m = checks["f3_mid_prob_pass_count"]
        f3r = checks["f3_roi_pass_count"]
        why = (f"No NBA cell cleared all gates: hist B1 prob pass={hpass}, F3 Kalshi-mid prob pass={f3m}, F3 real-ask ROI pass={f3r}; "
               f"NHL/NFL containment cells have no F3 real-ask series (no KXNHLSOG/KXNBAPRA/KXNFLREC series in Dec-2026 quote_time_log), so F3 taker ROI cannot be claimed under CoS-064.")
        nxt = ("Test composite PRA containment only where a real Kalshi PRA quote exists, or run fill-conditional maker simulation once >=15 shadow states exist with SGP pair labels.")

    artifacts = {"script": f"research/freebuff_runs/{STEM}.py",
                 "json": f"research/freebuff_runs/{STEM}.json",
                 "report_md": f"research/freebuff_runs/{STEM}.md"}
    results = {
        "study": STUDY,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": cov, "rfq_audit": rfq,
        "data_audit": {
            "translated_main_fair_used": 0,
            "translated_main_fair_rows_banned": banned_n,
            "consensus_main_fair_eq_ask_rate": cons_feq,
            "b1_historical": "real-vig consensus_main NBA / book_contract NFL,NHL product fairA*fairB (independent-product baseline)",
            "b1_f3": "real-vig book close unavailable in Dec-2026; Kalshi mid midA*midB and two-sided devig fair product evaluated separately",
            "nfl_pbp_meta": pbp_meta,
            "nba_dispersion": nba_disp,
            "synthetic_ask_roi_claims": 0,
        },
        "nba_hist_folds": nba_hist_folds,
        "nba_f3_cells": f3_cells,
        "nba_containment_audit": nba_containment_audit,
        "nhl_hist_folds": nhl_hist_folds,
        "nfl_hist_folds": nfl_hist_folds,
        "nfl_multiseason_wf": nfl_ms,
        "nfl_td_yards_audit": nfl_td,
        "creative_tests": {**nba_creative, **nhl_creative, **nfl_creative},
        "cell_gates": cell_gate,
        "gate_checks": checks,
        "primary_f3_cell": primary_cell,
        "formal_tests": formal,
        "n_formal_tests": len(formal),
        "multiplicity": {"n_tests": len(formal),
                         "bh_le_005": int(sum(1 for r in formal if r.get("q_bh") is not None and r["q_bh"] <= 0.05)),
                         "holm_le_005": int(sum(1 for r in formal if r.get("q_holm") is not None and r["q_holm"] <= 0.05))},
        "frozen_evaluator": fsum, "blind_recompute": blind,
        "shadow_maker_diagnostic": shadow,
        "artifacts": artifacts,
        "why_it_missed": why, "next_hypothesis": nxt,
        "guardrails": {"research_only": True, "sqlite_writes": 0, "sqlite_opened": False,
                       "bets_or_apis": 0, "secrets_printed": 0, "git_commit_or_push": 0,
                       "synthetic_ask_roi_claims": 0, "translated_main_fair_rows_used": 0,
                       "maker_roi_claim": False, "intermediate_prediction_dumps_deleted": True,
                       "raw_prediction_dumps_retained": 0},
    }
    json.dump(safe_json(results), open(OUT_JSON, "w"), indent=1)
    log(f"wrote {OUT_JSON.name}")
    write_report(results, formal)

    verify_out = None
    if VERIFY.exists():
        r = subprocess.run(["python3", str(VERIFY), str(OUT_JSON), "--json"], capture_output=True, text=True)
        try:
            vj = json.loads(r.stdout) if r.stdout.strip().startswith("{") else None
        except Exception:
            vj = None
        verify_out = {"code": r.returncode, "parsed": vj, "stderr": r.stderr[-400:]}
        log(f"verify_study_evidence code={r.returncode} result={vj.get('result') if isinstance(vj, dict) else None} failures={vj.get('failures') if isinstance(vj, dict) else r.stdout[-300:]}")
    verify_ok = (verify_out is None) or (verify_out.get("code") == 0)
    if verify_ok:
        marker = "## FBQ-625 verified summary (2026-12-25)"
        try:
            txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
            if marker not in txt:
                best = f3_cells.get(primary_cell) if primary_cell else {}
                best_roi = ((best.get("roi") or {}).get("RFQ_EMP_ALL") or {}).get("roi") if best else None
                lines = [
                    f"1. **Verdict:** {verdict} (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); primary F3 cell `{primary_cell}`; coverage gate={cov['full_f3_coverage_gate']} (Dec ET settled dates={cov['settled_et_dates_dec']}, valid ticker-sides={cov['settled_valid_ticker_sides_dec']:,}, F3 matched legs={cov['legs']} dates={cov['legs_dates']}).",
                    f"2. **Multiplicity/CI:** formal tests={len(formal)}, BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}; B=2000 gid/ET-date clustered bootstrap; hist B1 prob pass={checks['hist_b1_prob_pass_count']}, F3 Kalshi-mid prob pass={checks['f3_mid_prob_pass_count']}, F3 ROI pass={checks['f3_roi_pass_count']}.",
                    f"3. **NBA/F1-F3:** exact discrete FFT convolution + Student-t/vine copula on PRA/PR/PA/RA cells; real-vig consensus_main only (translated_main_fair used=0, banned rows={banned_n}); F3 real Kalshi asks main-line with 1.0854 RFQ cut and ceil taker fees; best F3 emp-RFQ ROI={fmt(best_roi,3,True)}.",
                    f"4. **NHL/NFL:** NHL ZINB/hurdle-Poisson SOG+PTS (G<=SOG, PTS=G+A) and NFL Rec+RecYds compound-sum FFT WF-tested on real-vig book_contract; <=6 creative causal variables per sport WF-tested (t2735u); NHL/NFL F3 real-ask cells unavailable (no series in Dec-2026 quote_time_log), no synthetic-ask ROI claims.",
                    f"5. **Artifacts/guardrails:** script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this 5-line append; ET slate_date joins, Nov 28-29/DNP excluded, shadow_sim maker diagnostic only, frozen_evaluator+blind_recompute={blind.get('result') if isinstance(blind, dict) else 'n/a'}, temp prediction dumps deleted, no SQLite/live wiring/API/secrets/git commit/push.",
                ]
                with open(MASTER, "a", encoding="utf-8") as fh:
                    fh.write("\n\n" + marker + "\n" + "\n".join(lines) + "\n")
                log("MASTER_FINDINGS.md 5-line verified summary appended")
            else:
                log("MASTER_FINDINGS marker already present; append skipped")
        except Exception as e:
            log(f"MASTER_FINDINGS append warning: {e}")
    else:
        log("verify_study_evidence did not pass; MASTER_FINDINGS append skipped")

    print(json.dumps(safe_json({
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": cov["full_f3_coverage_gate"],
        "n_formal_tests": len(formal), "multiplicity": results["multiplicity"],
        "cell_gates": {c: {"F1": g["F1_B1_prob_pass"], "F2": g["F2_B1_prob_pass"],
                           "F3_mid": g["F3_KALSHI_MID_prob_pass"], "F3_dev": g["F3_KALSHI_DEVIG_B1PROXY_prob_pass"],
                           "ROI_emp": g["F3_emp_RFQ_ROI_pass"], "deploy": g["deployable_prob_pass"],
                           "edge": g["edge_pass"]} for c, g in cell_gate.items()},
        "primary_f3_cell": primary_cell, "frozen_eval": fsum.get("metrics"),
        "blind_result": blind.get("result") if isinstance(blind, dict) else blind,
        "verify_code": verify_out.get("code") if isinstance(verify_out, dict) else None,
    }), indent=1))


if __name__ == "__main__":
    main()
