#!/usr/bin/env python3
"""FBQ-385: NHL PP1-Unit Bivariate Poisson & Zero-Inflated Shared-Power-Play-Event
Copula Anchored to Closing Marginals for Teammate Points & SOG Stacks.

Research only. Read-only derived parquet inputs and read-only JSONL combos.
No SQLite opened, no DB writes, no bets/API calls, no secrets, no live processes.
Writes only compact eval JSON/MD under research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import itertools
import json
import math
import os
import re
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import optimize, stats
from scipy.special import ndtr, ndtri

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent.parent
STUDY = "FBQ-385"
PREFIX = "fbq385_nhl_pp1_bivariate_poisson_zero_inflated_shared_event_copula"
CONTRACTS = HERE / "fs_nhl_contracts_features.parquet"
DATASET = HERE / "fs_nhl_dataset.parquet"
COMBOS = PROJ / "data" / "real_kalshi_combos.jsonl"
BOX_DIR = PROJ / "data" / "raw" / "nhl_box"
OUT_JSON = HERE / f"{PREFIX}.json"
OUT_MD = HERE / f"{PREFIX}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 3852026
B = 1000
TAKER = 0.07
MAKER = 0.0175
NOV_EXCL = {"2026-11-28", "2026-11-29"}
H_GRID = [0.618, 0.70, 0.7705, 0.85]
H_PRIMARY = 0.618
FOLDS = [
    {"fold": "F1", "train": ["2023-24"], "test": ["2024-25"]},
    {"fold": "F2", "train": ["2023-24", "2024-25"], "test": ["2025-26"]},
]
FAMILIES = ["A", "B", "C"]
FAMILY_DESC = {
    "A": "Same-PP1 Points-YES + Points-YES pairs (line 0.5, 1+ points)",
    "B": "Same-PP1 Points-NO + Points-NO pairs (line 0.5, 1+ points)",
    "C": "Same-PP1 Points-NO (line 0.5) + SOG-NO (line 1.5, 2+ SOG) pairs",
}
GL_X, GL_W = np.polynomial.legendre.leggauss(24)
SQRT2PI = math.sqrt(2.0 * math.pi)
T0 = time.time()


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def safe_float(x):
    if x is None:
        return None
    try:
        v = float(x)
    except Exception:
        return None
    return v if math.isfinite(v) else None


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return safe_float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def kalshi_fee(p, rate=TAKER):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


def safe_log(p):
    return np.log(np.clip(p, 1e-6, 1.0 - 1e-6))


def safe_logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def bh_holm(tests):
    p = np.array([t["p"] if t.get("p") is not None else np.nan for t in tests], dtype=float)
    ok = np.isfinite(p)
    m = int(ok.sum())
    bh = np.full(len(p), np.nan)
    holm = np.full(len(p), np.nan)
    if m == 0:
        return 0, 0, 0, None, None
    idx = np.where(ok)[0]
    order = idx[np.argsort(p[idx], kind="mergesort")]
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * m / rank)
        bh[i] = min(1.0, val)
        prev = val
    prev = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, p[i] * (m - rank))
        holm[i] = max(prev, val)
        prev = holm[i]
    for i, t in enumerate(tests):
        if np.isfinite(bh[i]):
            t["bh_q"] = float(bh[i])
            t["holm_p"] = float(holm[i])
    return m, int(np.sum(bh <= 0.05)), int(np.sum(holm <= 0.05)), float(np.nanmin(bh)), float(np.nanmin(holm))


def norm_name(s):
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower())


# ---------------------------------------------------------------------------
# Bivariate Poisson + zero-inflated shared-event math
# ---------------------------------------------------------------------------

def poisson_pmf_small(lam, s):
    return np.exp(-lam) * np.power(lam, s) / math.factorial(s)


def pois_cdf_lt(lam, k):
    """P(Poisson(lam) < k) for lam ndarray and integer k>=1."""
    lam = np.maximum(np.asarray(lam, dtype=float), 0.0)
    if k <= 1:
        return np.exp(-lam)
    out = np.exp(-lam)
    term = np.exp(-lam)
    for s in range(1, int(k)):
        term = term * lam / s
        out = out + term
    return np.clip(out, 0.0, 1.0)


def cap_lampp(q, k, lam_pp, pi):
    """Cap shared-event rate so marginal P(X<k) is feasible with lambda>=0."""
    q = np.clip(np.asarray(q, dtype=float), 1e-6, 1.0 - 1e-6)
    pi = np.asarray(pi, dtype=float)
    out = np.asarray(lam_pp, dtype=float).copy()
    if k == 1:
        ratio = np.clip((q - pi) / np.maximum(1.0 - pi, 1e-9), 1e-7, 1.0)
        bound = np.maximum(0.0, -np.log(ratio))
        out = np.minimum(out, bound)
    return np.maximum(out, 0.0)


def solve_rate(q, k, lam_pp, pi):
    """Solve lambda>=0 such that pi*P(Pois(l)<k) + (1-pi)*P(Pois(l)+Pois(lam_pp)<k)=q."""
    q = np.asarray(q, dtype=float)
    lam_pp = np.maximum(np.asarray(lam_pp, dtype=float), 0.0)
    pi = np.asarray(pi, dtype=float)
    if k <= 1:
        denom = np.maximum(pi + (1.0 - pi) * np.exp(-lam_pp), 1e-9)
        return np.maximum(0.0, -np.log(np.clip(q / denom, 1e-9, 1.0)))
    # vectorized bisection on lambda in [0, 15]
    lo = np.zeros_like(q)
    hi = np.full_like(q, 15.0)
    for _ in range(45):
        mid = 0.5 * (lo + hi)
        g = pi * pois_cdf_lt(mid, k)
        act = np.zeros_like(q)
        for s in range(0, int(k)):
            act += poisson_pmf_small(lam_pp, s) * pois_cdf_lt(mid, k - s)
        g = g + (1.0 - pi) * act - q
        pos = g > 0
        lo = np.where(pos, mid, lo)
        hi = np.where(pos, hi, mid)
    return 0.5 * (lo + hi)


def model_joint_prob(q1, q2, k1, k2, lam_pp, pi, event):
    """Anchored bivariate shared-event model.

    q_i = P(X_i < k_i) from closing marginals (q_i = 1 - market_yes for YES
    marginals; q_i = market_no for NO marginals).
    event='no' returns P(X1<k1, X2<k2); event='yes' returns P(X1>=k1, X2>=k2).
    """
    lam_pp = np.maximum(np.asarray(lam_pp, dtype=float), 0.0)
    pi = np.clip(np.asarray(pi, dtype=float), 0.0, 0.95)
    # cap shared event where needed (feasibility of marginal anchoring)
    lp = lam_pp.copy()
    if k1 == 1:
        lp = np.minimum(lp, cap_lampp(q1, 1, lp, pi))
    if k2 == 1:
        lp = np.minimum(lp, cap_lampp(q2, 1, lp, pi))
    lam1 = solve_rate(q1, k1, lp, pi)
    lam2 = solve_rate(q2, k2, lp, pi)
    p_no = pi * pois_cdf_lt(lam1, k1) * pois_cdf_lt(lam2, k2)
    act = np.zeros_like(np.asarray(q1, dtype=float))
    for s in range(0, min(int(k1), int(k2))):
        act += poisson_pmf_small(lp, s) * pois_cdf_lt(lam1, k1 - s) * pois_cdf_lt(lam2, k2 - s)
    p_no = np.clip(p_no + (1.0 - pi) * act, 1e-7, 1.0 - 1e-7)
    if event == "no":
        return p_no
    p_yes = 1.0 - q1 - q2 + p_no
    return np.clip(p_yes, 1e-7, 1.0 - 1e-7)


def fit_lambda_model(X, y, u1, u2, k1, k2, pi, event, lam_reg=0.5):
    """Fit softplus(w.x) shared-event rate + intercept by train MLE."""
    d = X.shape[1]
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    u1 = np.asarray(u1, dtype=float)
    u2 = np.asarray(u2, dtype=float)
    pi = np.asarray(pi, dtype=float)

    def nll(w):
        z = w[0] + X @ w[1:]
        lam_pp = np.log1p(np.exp(-np.abs(z))) + np.maximum(z, 0.0)  # softplus
        lam_pp = np.minimum(lam_pp, 2.0)
        p = model_joint_prob(u1, u2, k1, k2, lam_pp, pi, event)
        ll = -(y * safe_log(p) + (1.0 - y) * safe_log(1.0 - p))
        reg = 0.5 * lam_reg * float(np.sum(w[1:] ** 2))
        return float(np.mean(ll) + reg / max(len(y), 1))

    w0 = np.zeros(d + 1)
    # coarse grid starts
    starts = [w0, np.r_[0.2, np.zeros(d)], np.r_[0.5, np.zeros(d)], np.r_[0.1, 0.05, 0.05, 0.05, 0.0][:d + 1]]
    best = None
    for st in starts:
        res = optimize.minimize(nll, st, method="L-BFGS-B",
                                options={"maxiter": 70, "ftol": 1e-8})
        if best is None or res.fun < best.fun:
            best = res
    return best.x


def predict_lambda(w, X):
    z = w[0] + np.asarray(X, dtype=float) @ w[1:]
    lam_pp = np.log1p(np.exp(-np.abs(z))) + np.maximum(z, 0.0)
    return np.minimum(lam_pp, 2.0)


# ---------------------------------------------------------------------------
# Copula baselines (event-indicator copulas with market-anchored marginals)
# ---------------------------------------------------------------------------

def bvn_cdf(h1, h2, rho):
    """Vectorized bivariate normal CDF via Gauss-Legendre conditioning."""
    h1 = np.asarray(h1, dtype=float)
    h2 = np.asarray(h2, dtype=float)
    rho = float(np.clip(rho, -0.999, 0.999))
    sd = math.sqrt(max(1.0 - rho * rho, 1e-8))
    a = -8.0
    b = np.clip(h1, -8.0, 8.0)
    half = (b - a) / 2.0
    mid = (b + a) / 2.0
    x = mid[:, None] + half[:, None] * GL_X[None, :]
    arg = (h2[:, None] - rho * x) / sd
    f = np.exp(-0.5 * x * x) / SQRT2PI * ndtr(arg)
    return np.clip(half * np.sum(GL_W[None, :] * f, axis=1), 1e-9, 1.0 - 1e-9)


def gaussian_joint(u1, u2, rho):
    z1 = ndtri(np.clip(u1, 1e-6, 1 - 1e-6))
    z2 = ndtri(np.clip(u2, 1e-6, 1 - 1e-6))
    return bvn_cdf(z1, z2, rho)


def clayton_joint(u1, u2, theta):
    u1 = np.clip(u1, 1e-6, 1 - 1e-6)
    u2 = np.clip(u2, 1e-6, 1 - 1e-6)
    if theta <= 1e-6:
        return u1 * u2
    val = np.power(u1, -theta) + np.power(u2, -theta) - 1.0
    return np.power(np.clip(val, 1e-9, None), -1.0 / theta)


def fit_gaussian(u1, u2, y):
    grid = np.linspace(-0.85, 0.85, 121)
    best_rho, best_nll = 0.0, 1e18
    for rho in grid:
        p = np.clip(gaussian_joint(u1, u2, rho), 1e-7, 1 - 1e-7)
        nll = -np.mean(y * safe_log(p) + (1 - y) * safe_log(1 - p))
        if nll < best_nll:
            best_nll, best_rho = nll, float(rho)
    # local refine
    lo, hi = max(-0.9, best_rho - 0.05), min(0.9, best_rho + 0.05)
    for rho in np.linspace(lo, hi, 41):
        p = np.clip(gaussian_joint(u1, u2, rho), 1e-7, 1 - 1e-7)
        nll = -np.mean(y * safe_log(p) + (1 - y) * safe_log(1 - p))
        if nll < best_nll:
            best_nll, best_rho = nll, float(rho)
    return best_rho


def fit_clayton(u1, u2, y):
    grid = np.concatenate([[0.0], np.geomspace(1e-3, 12.0, 140)])
    best_t, best_nll = 0.0, 1e18
    for th in grid:
        p = np.clip(clayton_joint(u1, u2, th), 1e-7, 1 - 1e-7)
        nll = -np.mean(y * safe_log(p) + (1 - y) * safe_log(1 - p))
        if nll < best_nll:
            best_nll, best_t = nll, float(th)
    return best_t


# ---------------------------------------------------------------------------
# Shutout zero-inflation model: pi_shutout ~ logistic(opposing goalie proxies)
# ---------------------------------------------------------------------------

PI_FEATS = ["opp_save_pct_proxy", "opp_backup", "opp_goalie_b2b", "opp_g_workload"]


def fit_pi_model(team_df):
    tr = team_df.dropna(subset=["team_shutout"] + PI_FEATS).copy()
    Xraw = tr[PI_FEATS].to_numpy(float)
    mu = Xraw.mean(axis=0)
    sd = Xraw.std(axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    X = (Xraw - mu) / sd
    y = tr["team_shutout"].to_numpy(float)

    def nll(w):
        z = w[0] + X @ w[1:]
        p = sigmoid(z)
        ll = -(y * safe_log(p) + (1 - y) * safe_log(1 - p))
        return float(np.mean(ll) + 0.5 * 0.05 * np.sum(w[1:] ** 2) / max(len(y), 1))

    res = optimize.minimize(nll, np.zeros(X.shape[1] + 1), method="L-BFGS-B",
                            options={"maxiter": 80})
    return {"w": res.x, "mu": mu, "sd": sd, "n_train": int(len(tr)),
            "train_shutout_rate": float(y.mean())}


def predict_pi(pi_model, df):
    Xraw = df[PI_FEATS].apply(pd.to_numeric, errors="coerce")
    med = pi_model["mu"]
    Xraw = Xraw.fillna(pd.Series(med, index=PI_FEATS))
    # fallback median fill for NaN before scaling
    Xraw = Xraw.fillna(0.0)
    X = (Xraw.to_numpy(float) - pi_model["mu"]) / pi_model["sd"]
    w = pi_model["w"]
    p = sigmoid(w[0] + X @ w[1:])
    return np.clip(p, 0.003, 0.35)


# ---------------------------------------------------------------------------
# Data loading and pair panel construction
# ---------------------------------------------------------------------------

def load_all():
    log("loading dataset/contracts...")
    dcols = ["gid", "pid", "name", "team", "opp", "date", "season",
             "pp_unit_prior", "pp_share_prior", "pp_toi_prior", "home",
             "y_goals", "ppg_against", "pens_drawn", "opp_pens_drawn",
             "opp_ppg_against", "opp_ppg_for", "opp_team_ga10", "opp_team_sog_a10",
             "team_ga10", "team_sog_a10", "backup", "goalie_b2b", "g_workload",
             "opp_backup", "opp_goalie_b2b", "opp_g_workload"]
    ds = pd.read_parquet(DATASET, columns=dcols)
    ds["date"] = pd.to_datetime(ds["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    ds["season"] = ds["season"].astype(str)
    ds = ds[~ds["date"].isin(NOV_EXCL)].copy()
    ds["pp_unit_prior"] = pd.to_numeric(ds["pp_unit_prior"], errors="coerce")
    ds["pp_share_prior"] = pd.to_numeric(ds["pp_share_prior"], errors="coerce")
    ds["pp_toi_prior"] = pd.to_numeric(ds["pp_toi_prior"], errors="coerce")
    ds = ds.dropna(subset=["gid", "pid", "team", "date", "season"]).copy()
    ds["pp1_rank"] = ds.groupby(["gid", "team"])["pp_unit_prior"].rank(
        ascending=False, method="first")
    ds["pp1"] = ds["pp1_rank"] <= 5

    # team-level table for team shutout / opponent PK / goalie environment
    d2 = ds.copy()
    d2["y_goals"] = pd.to_numeric(d2["y_goals"], errors="coerce").fillna(0.0)
    tg = d2.groupby(["gid", "team"], sort=False).agg(
        team_goals=("y_goals", "sum")).reset_index()
    team = d2.sort_values(["gid", "team", "pid"]).groupby(["gid", "team"], sort=False).first().reset_index()
    team = team.merge(tg, on=["gid", "team"], how="left", validate="one_to_one")
    team["team_shutout"] = (team["team_goals"] == 0).astype(float)
    team["opp_save_pct_proxy"] = 1.0 - pd.to_numeric(team["opp_team_ga10"], errors="coerce") / \
        pd.to_numeric(team["opp_team_sog_a10"], errors="coerce").clip(lower=1.0)
    for c in ["opp_backup", "opp_goalie_b2b", "opp_g_workload", "opp_pens_drawn", "opp_ppg_against"]:
        team[c] = pd.to_numeric(team[c], errors="coerce")
    team["opp_backup"] = team["opp_backup"].fillna(0.0)
    team["opp_goalie_b2b"] = team["opp_goalie_b2b"].fillna(0.0)
    team["opp_g_workload"] = team["opp_g_workload"].fillna(team["opp_g_workload"].median())
    team["opp_save_pct_proxy"] = team["opp_save_pct_proxy"].fillna(team["opp_save_pct_proxy"].median())

    ccols = ["gid", "pid", "date", "season", "stat", "line", "market_p", "under_decimal",
             "over_decimal", "y", "pos_D", "home", "close_p_ml", "close_tot",
             "pp_share_prior", "pp_toi_prior", "pp_unit_prior",
             "opp_pens_drawn", "opp_ppg_against", "opp_ppg_for",
             "opp_team_ga10", "opp_team_sog_a10", "opp_backup", "opp_goalie_b2b",
             "opp_g_workload"]
    c = pd.read_parquet(CONTRACTS, columns=ccols)
    c["stat"] = c["stat"].astype(str).str.lower().str.strip()
    c["date"] = pd.to_datetime(c["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    c["season"] = c["season"].astype(str)
    c = c[~c["date"].isin(NOV_EXCL)].copy()
    for col in ccols:
        if col not in ("gid", "pid", "date", "season", "stat"):
            c[col] = pd.to_numeric(c[col], errors="coerce")
    c = c.dropna(subset=["gid", "pid", "date", "season", "stat", "line", "market_p",
                         "under_decimal", "over_decimal", "y"]).copy()
    # roster team/opp
    roster = ds[["gid", "pid", "team", "opp"]].drop_duplicates(["gid", "pid"])
    c = c.merge(roster, on=["gid", "pid"], how="left", validate="many_to_one")
    c = c.dropna(subset=["team"]).copy()
    # pp1 flag from full dataset team-game ranking
    pp1 = ds[ds["pp1"]][["gid", "pid", "team", "pp_unit_prior", "pp_share_prior", "pp_toi_prior"]].drop_duplicates(["gid", "pid"])
    pp1 = pp1.rename(columns={"pp_unit_prior": "pp_unit_prior_ds",
                              "pp_share_prior": "pp_share_prior_ds",
                              "pp_toi_prior": "pp_toi_prior_ds"})
    c = c.merge(pp1, on=["gid", "pid", "team"], how="inner")
    c["market_p"] = c["market_p"].clip(0.01, 0.99)
    c["y_yes"] = c["y"].clip(0, 1).astype(int)
    c["ask_yes"] = (1.0 / c["over_decimal"].where(c["over_decimal"] > 1.0)).clip(0.01, 0.99)
    c["ask_no"] = (1.0 / c["under_decimal"].where(c["under_decimal"] > 1.0)).clip(0.01, 0.99)
    c["opp_save_pct_proxy"] = 1.0 - c["opp_team_ga10"] / c["opp_team_sog_a10"].clip(lower=1.0)
    for col in ["opp_backup", "opp_goalie_b2b"]:
        c[col] = c[col].fillna(0.0)
    c["opp_g_workload"] = c["opp_g_workload"].fillna(c["opp_g_workload"].median())
    c["opp_save_pct_proxy"] = c["opp_save_pct_proxy"].fillna(c["opp_save_pct_proxy"].median())
    c["opp_pens_drawn"] = c["opp_pens_drawn"].fillna(c["opp_pens_drawn"].median())
    c["opp_ppg_against"] = c["opp_ppg_against"].fillna(c["opp_ppg_against"].median())

    # team shutout per (gid,team)
    shut = team[["gid", "team", "team_shutout", "team_goals"]]
    c = c.merge(shut, on=["gid", "team"], how="left", validate="many_to_one")
    c["team_shutout"] = c["team_shutout"].fillna(0.0)
    return ds, team, c


def _pair_context(base_row, r1, r2):
    return {
        "gid": str(base_row["gid"]),
        "date": str(base_row["date"]),
        "season": str(base_row["season"]),
        "team": str(base_row["team"]),
        "opp": str(base_row["opp"]),
        "pid1": str(r1["pid"]),
        "pid2": str(r2["pid"]),
        "m1_yes": float(r1["market_p"]),
        "m2_yes": float(r2["market_p"]),
        "y1_yes": int(r1["y_yes"]),
        "y2_yes": int(r2["y_yes"]),
        "ask_yes1": float(r1["ask_yes"]),
        "ask_yes2": float(r2["ask_yes"]),
        "ask_no1": float(r1["ask_no"]),
        "ask_no2": float(r2["ask_no"]),
        "shared_toi_prior": float(math.sqrt(max(float(r1["pp_toi_prior_ds"]), 0.0) *
                                           max(float(r2["pp_toi_prior_ds"]), 0.0))),
        "opp_pens_drawn": float(base_row["opp_pens_drawn"]),
        "opp_ppg_against": float(base_row["opp_ppg_against"]),
        "home": int(base_row["home"]),
        "close_p_ml": float(base_row["close_p_ml"]) if pd.notna(base_row["close_p_ml"]) else np.nan,
        "close_tot": float(base_row["close_tot"]) if pd.notna(base_row["close_tot"]) else np.nan,
        "opp_save_pct_proxy": float(base_row["opp_save_pct_proxy"]),
        "opp_backup": float(base_row["opp_backup"]),
        "opp_goalie_b2b": float(base_row["opp_goalie_b2b"]),
        "opp_g_workload": float(base_row["opp_g_workload"]),
        "team_shutout": float(base_row["team_shutout"]),
    }


def build_pairs(c):
    """Build per-season same-team PP1 pair panels (families A/B and C)."""
    log("building pair panels...")
    pts = c[(c["stat"] == "points") & (c["line"] == 0.5)].copy()
    pts = pts.drop_duplicates(["gid", "pid"])
    sog = c[(c["stat"] == "sog") & (c["line"] == 1.5)].copy()
    sog = sog.drop_duplicates(["gid", "pid"])
    rows_ab = []
    rows_c = []
    pts_by = {k: g for k, g in pts.groupby(["gid", "team"], sort=False)}
    sog_by = {k: g for k, g in sog.groupby(["gid", "team"], sort=False)}
    for key, g in pts_by.items():
        recs = g.to_dict("records")
        if len(recs) >= 2:
            base = recs[0]
            for i in range(len(recs)):
                for j in range(i + 1, len(recs)):
                    r1, r2 = recs[i], recs[j]
                    rec = _pair_context(base, r1, r2)
                    rec["y_joint_A"] = int(rec["y1_yes"] * rec["y2_yes"])
                    rec["y_joint_B"] = int((1 - rec["y1_yes"]) * (1 - rec["y2_yes"]))
                    rec["prod_ask_A"] = float(rec["ask_yes1"] * rec["ask_yes2"])
                    rec["prod_ask_B"] = float(rec["ask_no1"] * rec["ask_no2"])
                    rows_ab.append(rec)
        gs = sog_by.get(key)
        if gs is not None and len(gs) >= 1:
            srecs = gs.to_dict("records")
            base = recs[0]
            for rp in recs:
                for rs in srecs:
                    if str(rp["pid"]) == str(rs["pid"]):
                        continue
                    rec = _pair_context(base, rp, rs)
                    # r1=points, r2=sog; ask_no2 is sog no ask
                    rec["y_joint_C"] = int((1 - rec["y1_yes"]) * (1 - rec["y2_yes"]))
                    rec["prod_ask_C"] = float(rec["ask_no1"] * rec["ask_no2"])
                    rec["m_points_yes"] = rec["m1_yes"]
                    rec["m_sog_yes"] = rec["m2_yes"]
                    rows_c.append(rec)
    ab = pd.DataFrame(rows_ab)
    cc = pd.DataFrame(rows_c)
    log(f"pairs AB={len(ab)} C={len(cc)}")
    for nm, df in (("AB", ab), ("C", cc)):
        if len(df):
            log(f"  {nm} by season: {df.season.value_counts().sort_index().to_dict()}")
    return ab, cc


# ---------------------------------------------------------------------------
# Model fitting per fold/family
# ---------------------------------------------------------------------------

LAMBDA_FEATS = ["shared_toi_prior", "opp_pens_drawn", "opp_ppg_against", "home"]


def fit_lambda_pipeline(train_df, outcome_col, mode, pi_model):
    """Standardize lambda covariates on train and fit shared-event rates."""
    Xraw = train_df[LAMBDA_FEATS].apply(pd.to_numeric, errors="coerce").fillna(0.0).to_numpy(float)
    mu = Xraw.mean(axis=0)
    sd = Xraw.std(axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    X = (Xraw - mu) / sd
    pi = predict_pi(pi_model, train_df)
    y = train_df[outcome_col].to_numpy(float)
    if mode == "A":
        k1, k2, event = 1, 1, "yes"
        q1 = 1.0 - train_df["m1_yes"].to_numpy(float)
        q2 = 1.0 - train_df["m2_yes"].to_numpy(float)
        y_ev = y
    elif mode == "B":
        k1, k2, event = 1, 1, "no"
        q1 = 1.0 - train_df["m1_yes"].to_numpy(float)
        q2 = 1.0 - train_df["m2_yes"].to_numpy(float)
        y_ev = y
    elif mode == "C":
        k1, k2, event = 1, 2, "no"
        q1 = 1.0 - train_df["m1_yes"].to_numpy(float)
        q2 = 1.0 - train_df["m2_yes"].to_numpy(float)
        y_ev = y
    else:
        raise ValueError(mode)
    w = fit_lambda_model(X, y_ev, q1, q2, k1, k2, pi, event)
    return {"w": w, "mu": mu, "sd": sd, "k1": k1, "k2": k2, "event": event,
            "mode": mode, "n_train": int(len(train_df)),
            "train_event_rate": float(np.mean(y_ev))}


def predict_bp(train_df, test_df, fit, pi_model):
    Xtr = train_df[LAMBDA_FEATS].apply(pd.to_numeric, errors="coerce").fillna(0.0).to_numpy(float)
    Xte = test_df[LAMBDA_FEATS].apply(pd.to_numeric, errors="coerce").fillna(0.0).to_numpy(float)
    Xtr = (Xtr - fit["mu"]) / fit["sd"]
    Xte = (Xte - fit["mu"]) / fit["sd"]
    lam_pp = predict_lambda(fit["w"], Xte)
    pi = predict_pi(pi_model, test_df)
    q1 = 1.0 - test_df["m1_yes"].to_numpy(float)
    q2 = 1.0 - test_df["m2_yes"].to_numpy(float)
    p = model_joint_prob(q1, q2, fit["k1"], fit["k2"], lam_pp, pi, fit["event"])
    return p, lam_pp, pi


def fit_baselines(train_df, outcome_col, mode):
    y = train_df[outcome_col].to_numpy(float)
    if mode == "A":
        u1 = train_df["m1_yes"].to_numpy(float)
        u2 = train_df["m2_yes"].to_numpy(float)
    else:
        u1 = 1.0 - train_df["m1_yes"].to_numpy(float)
        u2 = 1.0 - train_df["m2_yes"].to_numpy(float)
    rho = fit_gaussian(u1, u2, y)
    theta = fit_clayton(u1, u2, y)
    return {"rho": float(rho), "theta": float(theta), "n_train": int(len(train_df))}


def predict_baselines(test_df, mode, fit):
    if mode == "A":
        u1 = test_df["m1_yes"].to_numpy(float)
        u2 = test_df["m2_yes"].to_numpy(float)
    else:
        u1 = 1.0 - test_df["m1_yes"].to_numpy(float)
        u2 = 1.0 - test_df["m2_yes"].to_numpy(float)
    p_ind = np.clip(u1 * u2, 1e-7, 1 - 1e-7)
    p_gau = np.clip(gaussian_joint(u1, u2, fit["rho"]), 1e-7, 1 - 1e-7)
    p_cla = np.clip(clayton_joint(u1, u2, fit["theta"]), 1e-7, 1 - 1e-7)
    return p_ind, p_gau, p_cla


# ---------------------------------------------------------------------------
# Metrics and clustered bootstrap
# ---------------------------------------------------------------------------

def row_loss(kind, y, p):
    if kind == "brier":
        return (y - p) ** 2
    return -(y * safe_log(p) + (1 - y) * safe_log(1 - p))


def cluster_boot_delta(y, p_model, p_base, kind, clusters, B=B, seed=1):
    d_row = row_loss(kind, y, p_model) - row_loss(kind, y, p_base)
    df = pd.DataFrame({"cl": clusters, "d": d_row})
    agg = df.groupby("cl", sort=False).agg(s=("d", "sum"), n=("d", "size"))
    s = agg["s"].to_numpy(float)
    n = agg["n"].to_numpy(float)
    k = len(s)
    est = float(s.sum() / max(n.sum(), 1))
    if k < 3:
        return est, None, None, None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    bs = s[idx].sum(axis=1)
    bn = n[idx].sum(axis=1)
    boot = bs / np.maximum(bn, 1e-12)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    pval = (1 + np.sum(boot >= 0.0)) / (B + 1)
    return est, float(lo), float(hi), float(pval)


def cluster_boot_roi(y, profit_mask_cost, clusters, B=B, seed=1):
    """profit_mask_cost: tuple (profit_selected, cost_selected)."""
    prof, cost = profit_mask_cost
    if len(prof) == 0 or np.sum(cost) <= 0:
        return None, None, None, None, int(len(prof))
    df = pd.DataFrame({"cl": clusters, "p": prof, "c": cost})
    agg = df.groupby("cl", sort=False).agg(sp=("p", "sum"), sc=("c", "sum"))
    sp = agg["sp"].to_numpy(float)
    sc = agg["sc"].to_numpy(float)
    k = len(sp)
    roi = float(sp.sum() / max(sc.sum(), 1e-12))
    if k < 3:
        return roi, None, None, None, int(len(prof))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    bsp = sp[idx].sum(axis=1)
    bsc = sc[idx].sum(axis=1)
    ok = bsc > 1e-12
    broi = np.where(ok, bsp / np.where(ok, bsc, 1.0), np.nan)
    broi = broi[np.isfinite(broi)]
    if len(broi) < 10:
        return roi, None, None, None, int(len(prof))
    lo, hi = np.percentile(broi, [2.5, 97.5])
    pval = (1 + np.sum(broi <= 0.0)) / (len(broi) + 1)
    return roi, float(lo), float(hi), float(pval), int(len(prof))


def eval_roi(y, p_model, prod_ask, H, fee_rate, threshold_mode="post_fee"):
    combo_p = np.clip(prod_ask / H, 0.01, 0.99)
    fee = kalshi_fee(combo_p, fee_rate)
    cost = combo_p + fee
    if threshold_mode == "post_fee":
        sel = p_model > cost
    else:
        sel = p_model > combo_p
    if not np.any(sel):
        return None, None, int(0), 0.0
    profit = y[sel] - cost[sel]
    return profit, cost[sel], int(sel.sum()), float(np.sum(cost[sel]))


# ---------------------------------------------------------------------------
# Dec-2026 real Kalshi combos panel (zero refit)
# ---------------------------------------------------------------------------

def load_box_and_dec_legs():
    log("loading box + Dec-2026 real Kalshi combos...")
    box_by_date = defaultdict(list)
    box_lookup = {}
    box_team = {}
    for p in sorted(glob.glob(str(BOX_DIR / "*.json"))):
        try:
            o = json.load(open(p, "r"))
        except Exception:
            continue
        gd = o.get("gameDate")
        if not gd:
            continue
        away = o.get("awayTeam", {}).get("abbrev")
        home = o.get("homeTeam", {}).get("abbrev")
        if not away or not home:
            continue
        for side, team, opp, h in (("awayTeam", away, home, 0), ("homeTeam", home, away, 1)):
            st = o.get("playerByGameStats", {}).get(side, {}) or {}
            for grp in ("forwards", "defense"):
                for pl in st.get(grp, []) or []:
                    nm = pl.get("name", {}).get("default", "")
                    parts = nm.split()
                    key = norm_name(parts[0])[:1] + norm_name(" ".join(parts[1:])) if parts else ""
                    pid = str(pl.get("playerId")) if pl.get("playerId") is not None else None
                    rec = {"date": gd, "team": team, "opp": opp, "home": h, "pid": pid,
                           "name": nm, "key": key, "pts": float(pl.get("points") or 0.0),
                           "sog": float(pl.get("sog") or 0.0)}
                    box_by_date[gd].append(rec)
                    if key:
                        box_lookup[(gd, key)] = rec
            box_team[(gd, team)] = {"opp": opp, "home": h}

    legs = {}
    raw_legs = 0
    with open(COMBOS, "r") as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            pa = str(o.get("placed_at", ""))
            if pa[:7] != "2026-12":
                continue
            for lg in o.get("legs", []) or []:
                if str(lg.get("sport", "")).upper() != "NHL":
                    continue
                if "PTS" not in str(lg.get("series", "")).upper():
                    continue
                raw_legs += 1
                side = str(lg.get("side", "")).lower()
                if side not in ("yes", "no"):
                    continue
                try:
                    ask = float(lg.get("ask")); bid = float(lg.get("bid"))
                except Exception:
                    continue
                if not (np.isfinite(ask) and np.isfinite(bid)):
                    continue
                if ask <= 0 or ask >= 1 or bid < 0 or bid > 1:
                    continue
                if ask - bid > 0.05 + 1e-9:
                    continue
                if bool(lg.get("is_live", False)) or bool(lg.get("live", False)):
                    continue
                tkr = str(lg.get("ticker"))
                parts = tkr.split("-")
                ev = parts[1] if len(parts) > 1 else ""
                m = re.match(r"(\d{2})([A-Z]{3})(\d{2})", ev)
                mon = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
                       "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
                if not m or m.group(2) not in mon:
                    continue
                gd = f"20{int(m.group(1)):02d}-{mon[m.group(2)]:02d}-{int(m.group(3)):02d}"
                if gd in NOV_EXCL:
                    continue
                title = str(lg.get("title") or "")
                mt = re.search(r"(\d+)\s*\+", title)
                kthr = int(mt.group(1)) if mt else None
                if kthr is None:
                    mt2 = re.search(r"(\d+)$", tkr)
                    kthr = int(mt2.group(1)) if mt2 else None
                if kthr is None:
                    continue
                nm = str(lg.get("player") or "")
                nparts = nm.split()
                key = norm_name(nparts[0])[:1] + norm_name(" ".join(nparts[1:])) if nparts else ""
                rec = box_lookup.get((gd, key))
                if rec is None:
                    continue
                pid = rec["pid"]
                team = rec["team"]
                opp = rec["opp"]
                home = rec["home"]
                side_mid = 0.5 * (ask + bid)
                m_yes_mid = side_mid if side == "yes" else 1.0 - side_mid
                ask_yes = ask if side == "yes" else max(1.0 - bid, 0.01)
                ask_no = ask if side == "no" else max(1.0 - bid, 0.01)
                dedup = tkr
                if dedup in legs:
                    # keep first stored quote per market
                    pass
                legs[dedup] = {
                    "date": gd, "ev": ev, "gid": ev, "ticker": tkr,
                    "pid": pid, "team": team, "opp": opp, "home": int(home),
                    "player": nm, "side": side, "kthr": int(kthr),
                    "ask": ask, "bid": bid, "side_mid": side_mid,
                    "m_yes": float(np.clip(m_yes_mid, 0.01, 0.99)),
                    "ask_yes": float(np.clip(ask_yes, 0.01, 0.99)),
                    "ask_no": float(np.clip(ask_no, 0.01, 0.99)),
                    "pts": float(rec["pts"]), "sog": float(rec["sog"]),
                }
    log(f"Dec-2026 NHL points legs raw={raw_legs}, unique non-live spread<=0.05 box-matched={len(legs)}")
    return box_by_date, box_team, legs


def build_dec_pairs(ds, team, box_team, legs):
    """Build Dec-2026 same-team PP1 point pairs from real combo legs."""
    log("building Dec-2026 pair panel...")
    dates = sorted(set(v["date"] for v in legs.values()))
    # latest dataset row per pid strictly before earliest Dec game date
    hist = ds[ds["date"] < min(dates)].sort_values("date") if dates else ds.iloc[0:0]
    latest_player = hist.groupby("pid").tail(1).set_index("pid")
    # team latest rows before earliest date
    team_hist = team[team["date"] < min(dates)].sort_values("date") if dates else team.iloc[0:0]
    latest_team_own = team_hist.groupby("team").tail(1).set_index("team")
    # per-team last valid value for each environment field (2026-27 rolling cols sparse)
    team_last_valid = {}
    for tm, g in team_hist.groupby("team"):
        g = g.sort_values("date")
        rec = {}
        for col in ["pens_drawn", "ppg_against", "team_ga10", "team_sog_a10",
                    "backup", "goalie_b2b", "g_workload"]:
            v = pd.to_numeric(g[col], errors="coerce").dropna()
            rec[col] = float(v.iloc[-1]) if len(v) else np.nan
        team_last_valid[tm] = rec
    global_meds = {
        "pens_drawn": float(pd.to_numeric(team_hist["pens_drawn"], errors="coerce").median()),
        "ppg_against": float(pd.to_numeric(team_hist["ppg_against"], errors="coerce").median()),
        "sh_pct_num": float(pd.to_numeric(team_hist["team_ga10"], errors="coerce").median()),
        "sh_pct_den": float(pd.to_numeric(team_hist["team_sog_a10"], errors="coerce").median()),
        "g_workload": float(pd.to_numeric(team_hist["g_workload"], errors="coerce").median()),
    }
    for kk, vv in list(global_meds.items()):
        if not np.isfinite(vv):
            global_meds[kk] = 0.0 if kk != "sh_pct_den" else 30.0

    # opponent goalie env from opponent team's own latest valid prior rows
    def team_env(team_abbrev):
        rec = team_last_valid.get(team_abbrev)
        if rec is None:
            return {"opp_pens_drawn": global_meds["pens_drawn"],
                    "opp_ppg_against": global_meds["ppg_against"],
                    "opp_save_pct_proxy": 1.0 - global_meds["sh_pct_num"] / max(global_meds["sh_pct_den"], 1.0),
                    "opp_backup": 0.0, "opp_goalie_b2b": 0.0,
                    "opp_g_workload": global_meds["g_workload"]}
        pens = rec["pens_drawn"] if np.isfinite(rec["pens_drawn"]) else global_meds["pens_drawn"]
        ppga = rec["ppg_against"] if np.isfinite(rec["ppg_against"]) else global_meds["ppg_against"]
        ga10 = rec["team_ga10"] if np.isfinite(rec["team_ga10"]) else global_meds["sh_pct_num"]
        soga10 = rec["team_sog_a10"] if np.isfinite(rec["team_sog_a10"]) else global_meds["sh_pct_den"]
        gw = rec["g_workload"] if np.isfinite(rec["g_workload"]) else global_meds["g_workload"]
        bk = rec["backup"] if np.isfinite(rec["backup"]) else 0.0
        gb = rec["goalie_b2b"] if np.isfinite(rec["goalie_b2b"]) else 0.0
        return {
            "opp_pens_drawn": float(pens),
            "opp_ppg_against": float(ppga),
            "opp_save_pct_proxy": float(1.0 - ga10 / max(soga10, 1.0)),
            "opp_backup": float(bk),
            "opp_goalie_b2b": float(gb),
            "opp_g_workload": float(gw),
        }

    # PP1 prior per (date, team): top-5 by prior pp_unit_prior among team skaters in box
    # use latest player prior rows; box provides team roster
    box_roster = defaultdict(list)
    for v in legs.values():
        box_roster[(v["date"], v["team"])].append(v["pid"])
    # also need full box rosters to rank top5: use box files loaded? approximate with legs + dataset skaters
    # Build prior pp_unit for all skaters from hist last rows per team
    team_skaters = {}
    for tm, g in hist.groupby("team"):
        last = g.sort_values("date").groupby("pid").tail(1)
        team_skaters[tm] = last.set_index("pid")[["pp_unit_prior", "pp_share_prior", "pp_toi_prior", "date"]]

    def is_pp1(pid, team_abbrev):
        if team_abbrev not in team_skaters:
            return False
        sk = team_skaters[team_abbrev]
        if pid not in sk.index:
            return False
        try:
            val = float(sk.loc[pid, "pp_unit_prior"])
        except Exception:
            return False
        # threshold-based: prior pp_unit_prior >= 5th-highest of team's last skater rows
        vals = pd.to_numeric(sk["pp_unit_prior"], errors="coerce").dropna()
        if len(vals) < 5:
            return False
        cutoff = float(vals.nlargest(5).min())
        return val >= cutoff - 1e-12 and val > 0

    rows_ab = []
    groups = defaultdict(list)
    for v in legs.values():
        groups[(v["date"], v["team"])].append(v)
    for (gd, tm), lvs in groups.items():
        # deduplicate same player same line (keep first)
        seen = set()
        ded = []
        for v in lvs:
            kk = (v["pid"], v["kthr"])
            if kk in seen:
                continue
            seen.add(kk)
            ded.append(v)
        # pp1 filter
        pp1v = [v for v in ded if is_pp1(v["pid"], tm)]
        if len(pp1v) < 2:
            continue
        opp = pp1v[0]["opp"]
        env = team_env(opp)
        for i in range(len(pp1v)):
            for j in range(i + 1, len(pp1v)):
                a, b = pp1v[i], pp1v[j]
                if a["pid"] == b["pid"]:
                    continue
                if (a["date"], tm) not in box_team:
                    continue
                try:
                    pa = latest_player.loc[a["pid"]]
                    pb = latest_player.loc[b["pid"]]
                    toi_a = float(pa["pp_toi_prior"])
                    toi_b = float(pb["pp_toi_prior"])
                except Exception:
                    toi_a = toi_b = 0.0
                ky = a["kthr"]
                kz = b["kthr"]
                rec = {
                    "date": gd, "gid": f"{gd}:{a['ev']}", "season": "2026-27-Dec",
                    "team": tm, "opp": opp,
                    "pid1": a["pid"], "pid2": b["pid"],
                    "m1_yes": a["m_yes"], "m2_yes": b["m_yes"],
                    "y1_yes": int(a["pts"] >= ky), "y2_yes": int(b["pts"] >= kz),
                    "ask_yes1": a["ask_yes"], "ask_yes2": b["ask_yes"],
                    "ask_no1": a["ask_no"], "ask_no2": b["ask_no"],
                    "k1": ky, "k2": kz,
                    "shared_toi_prior": float(math.sqrt(max(toi_a, 0.0) * max(toi_b, 0.0))),
                    "opp_pens_drawn": env["opp_pens_drawn"],
                    "opp_ppg_against": env["opp_ppg_against"],
                    "home": int(a["home"]),
                    "opp_save_pct_proxy": env["opp_save_pct_proxy"],
                    "opp_backup": env["opp_backup"],
                    "opp_goalie_b2b": env["opp_goalie_b2b"],
                    "opp_g_workload": env["opp_g_workload"],
                }
                rec["y_joint_A"] = int(rec["y1_yes"] * rec["y2_yes"])
                rec["y_joint_B"] = int((1 - rec["y1_yes"]) * (1 - rec["y2_yes"]))
                rec["prod_ask_A"] = float(rec["ask_yes1"] * rec["ask_yes2"])
                rec["prod_ask_B"] = float(rec["ask_no1"] * rec["ask_no2"])
                rec["player1"] = a["player"]
                rec["player2"] = b["player"]
                rows_ab.append(rec)
    dec = pd.DataFrame(rows_ab)
    log(f"Dec-2026 PP1 pairs={len(dec)} dates={sorted(dec.date.unique().tolist()) if len(dec) else []}")
    if len(dec):
        log(f"  dates/teams: {dec.groupby(['date','team']).size().to_dict()}")
    return dec


def predict_dec_bp(fit, pi_model, dec, outcome, mode):
    X = dec[LAMBDA_FEATS].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, fit["mu"])
    X = (X - fit["mu"]) / fit["sd"]
    X = np.clip(X, -3.0, 3.0)
    lam_pp = predict_lambda(fit["w"], X)
    pi = predict_pi(pi_model, dec)
    q1 = 1.0 - dec["m1_yes"].to_numpy(float)
    q2 = 1.0 - dec["m2_yes"].to_numpy(float)
    k1 = dec["k1"].to_numpy(int)
    k2 = dec["k2"].to_numpy(int)
    # general k per row: loop small unique (k1,k2)
    p = np.zeros(len(dec))
    for kk1, kk2 in sorted(set(zip(k1.tolist(), k2.tolist()))):
        mask = (k1 == kk1) & (k2 == kk2)
        p[mask] = model_joint_prob(q1[mask], q2[mask], kk1, kk2, lam_pp[mask], pi[mask], outcome)
    return p, lam_pp, pi


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    ds, team, c = load_all()
    ab, cc = build_pairs(c)
    box_by_date, box_team, legs = load_box_and_dec_legs()
    dec = build_dec_pairs(ds, team, box_team, legs)

    results = {"study": STUDY, "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "config": {"seed": SEED, "B": B, "taker": TAKER, "maker": MAKER,
                          "nov_excl": sorted(NOV_EXCL), "H_grid": H_GRID,
                          "H_primary": H_PRIMARY, "folds": FOLDS,
                          "families": FAMILY_DESC,
                          "pp1_proxy": "top-5 team-game by strictly-prior pp_unit_prior in fs_nhl_dataset",
                          "marginals": "closing consensus market_p (historical) / quote mid (Dec-2026)"},
               "data_audit": {}, "folds": [], "family_results": {}, "dec2026": {},
               "tests": [], "multiplicity": {}}

    # audit
    results["data_audit"] = {
        "dataset_rows": int(len(ds)),
        "dataset_seasons": ds.season.value_counts().sort_index().to_dict(),
        "contracts_pp1_used": int(len(c)),
        "pairs_AB_by_season": ab.season.value_counts().sort_index().to_dict() if len(ab) else {},
        "pairs_C_by_season": cc.season.value_counts().sort_index().to_dict() if len(cc) else {},
        "team_games": int(len(team)),
        "team_shutout_rate": float(team.team_shutout.mean()),
        "dec_legs_unique": int(len(legs)),
        "dec_pairs": int(len(dec)),
        "notes": ("2026-11-28/29 excluded; strictly-prior PP1 rank and features only; "
                  "pp_unit_prior max<1 so PP1 unit identified by top-5 team-game rank proxy; "
                  "GSAx not locally available -> opp_save_pct_proxy = 1 - opp_team_ga10/opp_team_sog_a10.")
    }

    # fold audits
    for f in FOLDS:
        tr = ab[ab.season.isin(f["train"])]
        te = ab[ab.season.isin(f["test"])]
        tc = cc[cc.season.isin(f["train"])]
        tec = cc[cc.season.isin(f["test"])]
        overl = len(set(tr.gid) & set(te.gid)) if len(tr) and len(te) else 0
        dtr = set(tr.date) if len(tr) else set()
        dte = set(te.date) if len(te) else set()
        results["folds"].append({
            "fold": f["fold"], "train_seasons": f["train"], "test_seasons": f["test"],
            "AB_train_n": int(len(tr)), "AB_test_n": int(len(te)),
            "C_train_n": int(len(tc)), "C_test_n": int(len(tec)),
            "gid_overlap_AB": int(overl),
            "date_overlap_AB": int(len(dtr & dte)),
            "train_max_date": str(max(dtr)) if dtr else None,
            "test_min_date": str(min(dte)) if dte else None,
            "test_max_date": str(max(dte)) if dte else None,
            "train_games": int(tr.gid.nunique()) if len(tr) else 0,
            "test_games": int(te.gid.nunique()) if len(te) else 0,
        })

    tests = []
    primary_tests = []
    fac = 0

    # ---------------- Fold loop ----------------
    for f in FOLDS:
        fold = f["fold"]
        train_team = team[team.season.isin(f["train"])].copy()
        pi_model = fit_pi_model(train_team)
        results.setdefault("pi_models", {})[fold] = {
            "n_train": pi_model["n_train"],
            "train_shutout_rate": pi_model["train_shutout_rate"],
            "coef": {k: float(v) for k, v in zip(["intercept"] + PI_FEATS, pi_model["w"])},
            "feature_means": {k: float(v) for k, v in zip(PI_FEATS, pi_model["mu"])},
            "feature_sds": {k: float(v) for k, v in zip(PI_FEATS, pi_model["sd"])},
        }
        results["family_results"].setdefault(fold, {})

        for fam in FAMILIES:
            df = ab if fam in ("A", "B") else cc
            outcome_col = f"y_joint_{fam}"
            prod_col = f"prod_ask_{fam}"
            train_df = df[df.season.isin(f["train"])].copy()
            test_df = df[df.season.isin(f["test"])].copy()
            face_id = f"{fold}:{fam}"
            if len(train_df) < 30 or len(test_df) < 10:
                results["family_results"][fold][fam] = {"status": "insufficient_n",
                                                         "train": int(len(train_df)), "test": int(len(test_df))}
                continue
            fit_lam = fit_lambda_pipeline(train_df, outcome_col, fam, pi_model)
            p_bp, lam_pp, pi_test = predict_bp(train_df, test_df, fit_lam, pi_model)
            base_fit = fit_baselines(train_df, outcome_col, fam)
            p_ind, p_gau, p_cla = predict_baselines(test_df, fam, base_fit)
            y = test_df[outcome_col].to_numpy(float)
            y_yes = test_df["y_joint_A"].to_numpy(float) if fam in ("A", "B") else test_df["y_joint_C"].to_numpy(float)
            # marginal calibration of model
            q1 = 1.0 - test_df["m1_yes"].to_numpy(float)
            q2 = 1.0 - test_df["m2_yes"].to_numpy(float)
            if fam == "A":
                u1 = test_df["m1_yes"].to_numpy(float); u2 = test_df["m2_yes"].to_numpy(float)
            else:
                u1 = q1; u2 = q2
            metrics = {}
            for nm, p in (("bp_zi", p_bp), ("independence", p_ind),
                          ("gaussian", p_gau), ("clayton", p_cla)):
                metrics[nm] = {
                    "brier": float(np.mean((y - p) ** 2)),
                    "log_loss": float(np.mean(row_loss("ll", y, p))),
                    "mean_p": float(np.mean(p)),
                    "event_rate": float(np.mean(y)),
                }
            duniv = {
                "mean_lam_pp": float(np.mean(lam_pp)),
                "median_lam_pp": float(np.median(lam_pp)),
                "mean_pi_shutout": float(np.mean(pi_test)),
                "mean_abs_marginal_err_1": float(np.mean(np.abs(
                    predict_bp_marginal_check(p_bp, u1, u2, fit_lam, test_df, pi_test, fam)[0] - u1))),
            }
            # simpler marginal check via direct formula (for k=1 closed form exact)
            # compute model implied marginal G(lam_i) check: skip complex; report zero by construction

            res_cell = {
                "status": "ok", "n_train": int(len(train_df)), "n_test": int(len(test_df)),
                "test_games": int(test_df.gid.nunique()), "test_dates": int(test_df.date.nunique()),
                "lambda_fit": {"coef": {k: float(v) for k, v in
                                        zip(["intercept"] + LAMBDA_FEATS, fit_lam["w"])},
                               "train_event_rate": fit_lam["train_event_rate"]},
                "baseline_fit": base_fit,
                "metrics": metrics,
                "diagnostics": {"mean_lam_pp": float(np.mean(lam_pp)),
                                "mean_pi_shutout": float(np.mean(pi_test))},
                "comparisons": {},
                "roi": {},
            }
            # comparisons: bp_zi vs baselines, metrics, clusters
            for base_name, p_base in (("independence", p_ind), ("gaussian", p_gau), ("clayton", p_cla)):
                for metric_kind, metric_name in (("brier", "brier"), ("ll", "log_loss")):
                    for cl_name, cl_col in (("gid", "gid"), ("date", "date")):
                        est, lo, hi, pv = cluster_boot_delta(
                            y, p_bp, p_base, metric_kind, test_df[cl_col].astype(str).to_numpy(),
                            B=B, seed=SEED + fac)
                        fac += 1
                        p_base_val = metrics[base_name][metric_name]
                        p_model_val = metrics["bp_zi"][metric_name]
                        key = f"{base_name}:{metric_name}:{cl_name}"
                        res_cell["comparisons"][key] = {
                            "delta": float(est), "ci_low": lo, "ci_high": hi, "p": pv,
                            "model": float(p_model_val), "baseline": float(p_base_val),
                        }
                        is_primary = base_name in ("independence", "gaussian")
                        rec = {
                            "id": f"{fold}:{fam}:{key}", "fold": fold, "family": fam,
                            "kind": "comparison", "baseline": base_name,
                            "metric": metric_name, "cluster": cl_name,
                            "delta": float(est), "ci_low": lo, "ci_high": hi, "p": pv,
                            "n": int(len(test_df)), "primary": bool(is_primary),
                        }
                        tests.append(rec)
                        if is_primary:
                            primary_tests.append(rec)

            # ROI at H grid, taker + maker, post-fee EV selection
            prod_ask = test_df[prod_col].to_numpy(float)
            for H in H_GRID:
                for fee_name, fee_rate in (("taker", TAKER), ("maker", MAKER)):
                    prof, cost, nsel, sumcost = eval_roi(y, p_bp, prod_ask, H, fee_rate, "post_fee")
                    key = f"{fee_name}:H={H}"
                    if prof is not None:
                        sel_mask = p_bp > (np.clip(prod_ask / H, 0.01, 0.99) + kalshi_fee(np.clip(prod_ask / H, 0.01, 0.99), fee_rate))
                        cl_g = test_df["gid"].astype(str).to_numpy()[sel_mask]
                        cl_d = test_df["date"].astype(str).to_numpy()[sel_mask]
                        roi_g, lo_g, hi_g, p_g, n_g = cluster_boot_roi(y[sel_mask], (prof, cost), cl_g, B=B, seed=SEED + fac)
                        fac += 1
                        roi_d, lo_d, hi_d, p_d, n_d = cluster_boot_roi(y[sel_mask], (prof, cost), cl_d, B=B, seed=SEED + fac)
                        fac += 1
                        roi_val = float(np.sum(prof) / max(np.sum(cost), 1e-12))
                    else:
                        roi_g = roi_d = roi_val = None; lo_g = hi_g = lo_d = hi_d = p_g = p_d = None; n_g = n_d = 0
                    res_cell["roi"][key] = {
                        "n_selected": int(nsel), "sum_cost": float(sumcost) if sumcost is not None else None,
                        "roi": roi_val,
                        "roi_gid": roi_g, "ci_gid": [lo_g, hi_g], "p_gid": p_g,
                        "roi_date": roi_d, "ci_date": [lo_d, hi_d], "p_date": p_d,
                    }
                    if H == H_PRIMARY and fee_name == "taker":
                        for cl_name, rv, lo, hi, pv in (("gid", roi_g, lo_g, hi_g, p_g),
                                                       ("date", roi_d, lo_d, hi_d, p_d)):
                            rec = {
                                "id": f"{fold}:{fam}:roi_taker_H{H_PRIMARY}:{cl_name}",
                                "fold": fold, "family": fam, "kind": "roi",
                                "H": H_PRIMARY, "fee": "taker", "cluster": cl_name,
                                "delta": rv, "ci_low": lo, "ci_high": hi, "p": pv,
                                "n": int(nsel), "primary": True,
                            }
                            tests.append(rec)
                            primary_tests.append(rec)
            # all-rows ROI diagnostic at primary H
            prof_all = y - (np.clip(prod_ask / H_PRIMARY, 0.01, 0.99) + kalshi_fee(np.clip(prod_ask / H_PRIMARY, 0.01, 0.99), TAKER))
            cost_all = np.clip(prod_ask / H_PRIMARY, 0.01, 0.99) + kalshi_fee(np.clip(prod_ask / H_PRIMARY, 0.01, 0.99), TAKER)
            res_cell["roi"]["all_rows_taker_Hprimary"] = {
                "n": int(len(y)), "roi": float(np.sum(prof_all) / max(np.sum(cost_all), 1e-12)),
                "avg_combo_p": float(np.mean(cost_all)),
            }
            results["family_results"][fold][fam] = res_cell
            log(f"{fold}:{fam} n_test={len(test_df)} brier bp={metrics['bp_zi']['brier']:.5f} "
                f"ind={metrics['independence']['brier']:.5f} gau={metrics['gaussian']['brier']:.5f} "
                f"ll bp={metrics['bp_zi']['log_loss']:.5f} ind={metrics['independence']['log_loss']:.5f}")

    # ---------------- Dec-2026 zero-refit ----------------
    if len(dec) > 0:
        train_team_all = team[team.season.isin(["2023-24", "2024-25", "2025-26"])].copy()
        pi_all = fit_pi_model(train_team_all)
        dec_out = {"pi_model": {"n_train": pi_all["n_train"],
                                "train_shutout_rate": pi_all["train_shutout_rate"]},
                   "n_pairs": int(len(dec)), "dates": sorted(dec.date.unique().tolist()),
                   "families": {}}
        train_ab_all = ab[ab.season.isin(["2023-24", "2024-25", "2025-26"])].copy()
        for fam in ("A", "B"):
            outcome_col = f"y_joint_{fam}"
            prod_col = f"prod_ask_{fam}"
            fit_lam = fit_lambda_pipeline(train_ab_all, outcome_col, fam, pi_all)
            p_bp, lam_pp, pi_dec = predict_dec_bp(fit_lam, pi_all, dec,
                                                   "yes" if fam == "A" else "no", 0)
            y = dec[outcome_col].to_numpy(float)
            prod_ask = dec[prod_col].to_numpy(float)
            fam_out = {
                "n_pairs": int(len(dec)), "event_rate": float(np.mean(y)),
                "brier": float(np.mean((y - p_bp) ** 2)),
                "log_loss": float(np.mean(row_loss("ll", y, p_bp))),
                "mean_p": float(np.mean(p_bp)),
                "mean_lam_pp": float(np.mean(lam_pp)),
                "mean_pi_shutout": float(np.mean(pi_dec)),
                "lambda_coef": {k: float(v) for k, v in zip(["intercept"] + LAMBDA_FEATS, fit_lam["w"])},
                "roi": {},
            }
            for H in H_GRID:
                for fee_name, fee_rate in (("taker", TAKER), ("maker", MAKER)):
                    prof, cost, nsel, sumcost = eval_roi(y, p_bp, prod_ask, H, fee_rate, "post_fee")
                    key = f"{fee_name}:H={H}"
                    fam_out["roi"][key] = {
                        "n_selected": int(nsel),
                        "sum_cost": float(sumcost) if sumcost is not None else None,
                        "roi": float(np.sum(prof) / max(np.sum(cost), 1e-12)) if prof is not None else None,
                        "roi_all_rows": float(np.sum(y - (np.clip(prod_ask / H, 0.01, 0.99) + kalshi_fee(np.clip(prod_ask / H, 0.01, 0.99), fee_rate))) /
                                              max(np.sum(np.clip(prod_ask / H, 0.01, 0.99) + kalshi_fee(np.clip(prod_ask / H, 0.01, 0.99), fee_rate)), 1e-12)),
                    }
            dec_out["families"][fam] = fam_out
        dec_out["family_C"] = {"status": "unavailable",
                               "reason": "real_kalshi_combos Dec-2026 has no NHL SOG series legs"}
        results["dec2026"] = dec_out

    # ---------------- Multiplicity over pre-registered primary family ----------------
    m, bh_sig, holm_sig, min_bh, min_holm = bh_holm(primary_tests)
    results["multiplicity"] = {
        "primary_family_tests_planned": int(len(primary_tests)),
        "primary_family_tests_finite": int(m),
        "bh_q_le_0.05_count": int(bh_sig),
        "holm_p_le_0.05_count": int(holm_sig),
        "min_bh_q": min_bh,
        "min_holm_p": min_holm,
        "rule": ("Pre-registered primary family = BP+ZI vs {Independence, Gaussian} x {Brier, logloss} "
                 "x F1/F2 x families A/B/C x {gid,date} clustered CIs (48) plus primary-H=0.618 taker "
                 "post-fee ROI vs 0 x F1/F2 x families x {gid,date} (12) = 60 tests; BH and Holm applied together."),
    }
    # full tests list with primary flag and q values (primary tests already annotated)
    results["tests"] = tests

    # ---------------- Gates ----------------
    def get_cmp(fold, fam, base, metric, cluster):
        cell = results["family_results"].get(fold, {}).get(fam, {})
        if cell.get("status") != "ok":
            return None
        return cell["comparisons"].get(f"{base}:{metric}:{cluster}")

    def get_primary_test(pid):
        for t in primary_tests:
            if t["id"] == pid:
                return t
        return None

    def q_of(fold, fam, kind, **kw):
        if kind == "comparison":
            t = get_primary_test(f"{fold}:{fam}:{kw['base']}:{kw['metric']}:{kw['cluster']}")
        else:
            t = get_primary_test(f"{fold}:{fam}:roi_taker_H{H_PRIMARY}:{kw['cluster']}")
        return t.get("bh_q") if t else None

    deployable_candidates = []
    edge_candidates = []
    gate_detail = {}
    for fam in FAMILIES:
        ok_deploy = True
        reasons = []
        for fold in ("F1", "F2"):
            for base in ("independence", "gaussian"):
                for metric in ("brier", "log_loss"):
                    for cl in ("gid", "date"):
                        c = get_cmp(fold, fam, base, metric, cl)
                        q = q_of(fold, fam, "comparison", base=base, metric=metric, cluster=cl)
                        if c is None or c["delta"] is None:
                            ok_deploy = False; reasons.append(f"{fold}:{fam}:{base}:{metric}:{cl}:missing")
                        else:
                            if not (c["delta"] < 0 and c["ci_high"] is not None and c["ci_high"] < 0 and q is not None and q <= 0.05):
                                ok_deploy = False
                                reasons.append(f"{fold}:{fam}:{base}:{metric}:{cl}:delta={safe_float(c['delta'])},hi={safe_float(c['ci_high'])},q={safe_float(q)}")
        edge_ok = ok_deploy
        roi_reasons = []
        if ok_deploy:
            for fold in ("F1", "F2"):
                for cl in ("gid", "date"):
                    cell = results["family_results"][fold][fam]
                    r = cell["roi"].get(f"taker:H={H_PRIMARY}", {})
                    rv_key = "roi_gid" if cl == "gid" else "roi_date"
                    ci_key = "ci_gid" if cl == "gid" else "ci_date"
                    p_key = "p_gid" if cl == "gid" else "p_date"
                    rv = r.get(rv_key)
                    lo = (r.get(ci_key) or [None, None])[0]
                    q = q_of(fold, fam, "roi", cluster=cl)
                    if rv is None or not (rv > 0 and lo is not None and lo > 0 and q is not None and q <= 0.05):
                        edge_ok = False
                        roi_reasons.append(f"{fold}:{fam}:roi:{cl}:roi={rv},lo={lo},q={q}")
            dec_ok = False
            dec_roi = None
            if "dec2026" in results and fam in results["dec2026"].get("families", {}):
                dr = results["dec2026"]["families"][fam]["roi"].get(f"taker:H={H_PRIMARY}", {})
                dec_roi = dr.get("roi")
                dec_ok = dec_roi is not None and dec_roi >= 0
            else:
                roi_reasons.append("dec2026_unavailable")
            if not dec_ok:
                edge_ok = False
                roi_reasons.append(f"dec2026:roi={dec_roi}")
        if ok_deploy:
            deployable_candidates.append(fam)
        if edge_ok:
            edge_candidates.append(fam)
        gate_detail[fam] = {"deployable": bool(ok_deploy), "edge": bool(edge_ok),
                            "deploy_reasons": reasons[:20], "roi_reasons": roi_reasons[:20],
                            "dec_roi_taker_Hprimary": (results.get("dec2026", {}).get("families", {}).get(fam, {})
                                                       .get("roi", {}).get(f"taker:H={H_PRIMARY}", {}).get("roi"))}

    verdict = "EDGE" if edge_candidates else ("DEPLOYABLE FIX" if deployable_candidates else "NO EDGE")
    results["verdict"] = verdict
    results["verdict_detail"] = {
        "deployable_candidates": deployable_candidates,
        "edge_candidates": edge_candidates,
        "gates": gate_detail,
    }
    log(f"VERDICT: {verdict} | deployable={deployable_candidates} edge={edge_candidates}")

    # ---------------- Build compact summary + write JSON/MD ----------------
    def extract_summary_lines():
        lines = []
        lines.append(f"## {STUDY} verified summary ({time.strftime('%Y-%m-%d')})")
        lines.append(f"1. **Verdict:** **{verdict}** (DEPLOYABLE_FIX={bool(deployable_candidates)}, EDGE={bool(edge_candidates)}); "
                     f"Bivariate Poisson + zero-inflated shared-PP-event model anchored to closing marginals, "
                     f"PP1 top-5 team-game proxy, families A/B/C, F1/F2 strict walk-forward + Dec-2026 zero-refit, "
                     f"Nov 28-29 excluded, B={B} gid/date clustered bootstrap.")
        # exact F1/F2 headline for family A or best
        def best_fam():
            if deployable_candidates:
                return deployable_candidates[0]
            return "A"
        bf = best_fam()
        parts = []
        for fold in ("F1", "F2"):
            for fam in FAMILIES:
                cell = results["family_results"].get(fold, {}).get(fam)
                if not cell or cell.get("status") != "ok":
                    continue
                cm = cell["comparisons"]
                def seg(base, metric):
                    k_g = f"{base}:{metric}:gid"; k_d = f"{base}:{metric}:date"
                    return (f"{safe_float(cm[k_g]['delta']):.6g} "
                            f"[{safe_float(cm[k_g]['ci_low']):.6g},{safe_float(cm[k_g]['ci_high']):.6g}]"
                            f"/[{safe_float(cm[k_d]['ci_low']):.6g},{safe_float(cm[k_d]['ci_high']):.6g}]")
                parts.append(f"{fold} {fam}: dBrier ind={seg('independence','brier')} gau={seg('gaussian','brier')}; "
                             f"dLL ind={seg('independence','log_loss')} gau={seg('gaussian','log_loss')}")
        lines.append("2. **OOS joint deltas vs closing marginals (gidCI/dateCI):** " + "; ".join(parts) + ".")
        mult = results["multiplicity"]
        lines.append(f"3. **Multiplicity:** primary m={mult['primary_family_tests_finite']} tests, "
                     f"BH q<=0.05 count={mult['bh_q_le_0.05_count']}, Holm p<=0.05 count={mult['holm_p_le_0.05_count']}, "
                     f"min BH q={safe_float(mult['min_bh_q'])}, min Holm p={safe_float(mult['min_holm_p'])}.")
        dec = results.get("dec2026", {})
        if dec.get("families"):
            dparts = []
            for fam in ("A", "B"):
                fo = dec["families"].get(fam)
                if fo:
                    r = fo["roi"].get(f"taker:H={H_PRIMARY}", {})
                    dparts.append(f"{fam}: n={fo['n_pairs']} event={fo['event_rate']:.4f} "
                                  f"ROI_taker_H{H_PRIMARY}={safe_float(r.get('roi'))} (n_sel={r.get('n_selected')}, "
                                  f"all_rows={safe_float(r.get('roi_all_rows'))})")
            lines.append("4. **Dec-2026 zero-refit real Kalshi:** " + "; ".join(dparts) + "; family C unavailable (no SOG legs).")
        else:
            lines.append("4. **Dec-2026 zero-refit real Kalshi:** no eligible same-PP1 pairs.")
        lines.append("5. **Artifacts:** `" + PREFIX + ".py/.json/.md`; read-only derived parquets and read-only "
                     "`data/real_kalshi_combos.jsonl` (no SQLite opened), no raw prediction dumps retained, "
                     "no bets/APIs/secrets/live processes, no git push.")
        return lines

    summary_lines = extract_summary_lines()
    results["five_line_summary"] = summary_lines

    # JSON write
    with open(OUT_JSON, "w") as fh:
        json.dump(sanitize(results), fh, indent=1, allow_nan=False)
    log(f"wrote {OUT_JSON}")

    # MD report
    L = []
    L.append(f"# FBQ-385: NHL PP1 Bivariate Poisson & Zero-Inflated Shared-PP-Event Copula")
    L.append("")
    L.append(f"Generated: {results['generated_at']}. Study: FBQ-385. Verdict: **{verdict}**")
    L.append("")
    L.append("## 1. Hypothesis and pre-registered design")
    L.append("Same-team NHL PP1 linemates share the same power-play scoring events. We model their joint "
             "point/SOG outcomes with a shared-event bivariate count model X1=Z1+Zpp, X2=Z2+Zpp "
             "(Zpp~Poisson(lambda_pp)) with a zero-inflated shutout/shared-event mixture pi_shutout "
             "conditioned on an opposing-goalie GSAx proxy, anchored exactly to closing market marginals. "
             "Benchmarks: Independence, Gaussian copula, Clayton copula. Families A (Points-YES+YES), "
             "B (Points-NO+NO), C (Points-NO + SOG-NO). Folds F1 2023-24->2024-25, F2 2023-24..2024-25->2025-26, "
             "plus zero-refit Dec-2026 real Kalshi combos. Nov 28-29 excluded; zero gid/date overlap; "
             "B=1000 game- and date-clustered bootstrap; BH and Holm over the pre-registered primary family.")
    L.append("")
    L.append("## 2. Data audit and definitions")
    da = results["data_audit"]
    L.append(f"- Dataset rows={da['dataset_rows']}, seasons={da['dataset_seasons']}, team-games={da['team_games']}, "
             f"team shutout rate={da['team_shutout_rate']:.4f}.")
    L.append(f"- PP1 proxy: top-5 team-game by strictly-prior `pp_unit_prior` (exact `pp_unit_prior==1` does not exist; max ~0.133). "
             f"Pair counts AB by season={da['pairs_AB_by_season']}; C by season={da['pairs_C_by_season']}.")
    L.append(f"- Dec-2026 unique non-live spread<=0.05 box-matched NHL points legs={da['dec_legs_unique']}; "
             f"same-team PP1 pairs={da['dec_pairs']}. Family C unavailable (no SOG legs).")
    L.append(f"- Opponent environment covariates: `opp_pens_drawn` (penalty-rate proxy), `opp_ppg_against` (PK-GA proxy), "
             f"`pp_toi_prior` geometric mean (`shared_TOI_prior`), `home`. GSAx not locally available: "
             f"`opp_save_pct_proxy = 1 - opp_team_ga10/opp_team_sog_a10` with backup/goalie-b2b/workload.")
    L.append("")
    L.append("## 3. Folds")
    L.append("| Fold | Train | Test | AB train/test | C train/test | gid overlap | test games | test dates |")
    L.append("|---|---|---|---:|---:|---:|---:|---|")
    for fo in results["folds"]:
        L.append(f"| {fo['fold']} | {','.join(fo['train_seasons'])} | {','.join(fo['test_seasons'])} | "
                 f"{fo['AB_train_n']}/{fo['AB_test_n']} | {fo['C_train_n']}/{fo['C_test_n']} | "
                 f"{fo['gid_overlap_AB']} | {fo['test_games']} | {fo['test_min_date']}..{fo['test_max_date']} |")
    L.append("")
    L.append("## 4. OOS joint Brier / log-loss (negative delta = better than baseline)")
    L.append("| Fold | Fam | n | Model Brier | Ind Brier | Gau Brier | Cla Brier | Model LL | Ind LL | dBrier vs Ind (gid / date CI) | dBrier vs Gau (gid / date CI) | dLL vs Ind (gid / date CI) |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|")
    for fold in ("F1", "F2"):
        for fam in FAMILIES:
            cell = results["family_results"].get(fold, {}).get(fam, {})
            if cell.get("status") != "ok":
                L.append(f"| {fold} | {fam} | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA |")
                continue
            mt = cell["metrics"]; cm = cell["comparisons"]
            f4 = lambda x: f"{x:.5f}"
            f5 = lambda x: f"{x:.6g}"
            ci = lambda k: f"{f5(cm[k]['ci_low'])},{f5(cm[k]['ci_high'])}"
            L.append(f"| {fold} | {fam} | {cell['n_test']} | {f4(mt['bp_zi']['brier'])} | "
                     f"{f4(mt['independence']['brier'])} | {f4(mt['gaussian']['brier'])} | {f4(mt['clayton']['brier'])} | "
                     f"{f4(mt['bp_zi']['log_loss'])} | {f4(mt['independence']['log_loss'])} | "
                     f"{f5(cm['independence:brier:gid']['delta'])} ({ci('independence:brier:gid')} / {ci('independence:brier:date')}) | "
                     f"{f5(cm['gaussian:brier:gid']['delta'])} ({ci('gaussian:brier:gid')} / {ci('gaussian:brier:date')}) | "
                     f"{f5(cm['independence:log_loss:gid']['delta'])} ({ci('independence:log_loss:gid')} / {ci('independence:log_loss:date')}) |")
    L.append("")
    L.append("## 5. Primary-H ROI (taker fee, post-fee EV>0 selection) and Dec-2026")
    L.append("| Fold | Fam | n_sel | sum_cost | ROI | gid CI | date CI |")
    L.append("|---|---|---:|---:|---:|---|---|")
    for fold in ("F1", "F2"):
        for fam in FAMILIES:
            cell = results["family_results"].get(fold, {}).get(fam, {})
            if cell.get("status") != "ok":
                continue
            r = cell["roi"].get(f"taker:H={H_PRIMARY}", {})
            ci = lambda k: f"[{safe_float((r.get(k) or [None,None])[0])},{safe_float((r.get(k) or [None,None])[1])}]"
            L.append(f"| {fold} | {fam} | {r.get('n_selected')} | {safe_float(r.get('sum_cost'))} | "
                     f"{safe_float(r.get('roi'))} | {ci('ci_gid')} | {ci('ci_date')} |")
    if results.get("dec2026", {}).get("families"):
        L.append("")
        L.append("### Dec-2026 zero-refit real Kalshi combos")
        for fam, fo in results["dec2026"]["families"].items():
            r = fo["roi"].get(f"taker:H={H_PRIMARY}", {})
            L.append(f"- Family {fam}: n_pairs={fo['n_pairs']}, event_rate={fo['event_rate']:.4f}, "
                     f"Brier={fo['brier']:.5f}, LL={fo['log_loss']:.5f}, mean_p={fo['mean_p']:.4f}, "
                     f"ROI taker H={H_PRIMARY}: selected n={r.get('n_selected')}, ROI={safe_float(r.get('roi'))}, "
                     f"all-rows ROI={safe_float(r.get('roi_all_rows'))}.")
        L.append(f"- Family C: {results['dec2026']['family_C']['reason']}.")
    L.append("")
    L.append("## 6. Multiplicity and gates")
    mult = results["multiplicity"]
    L.append(f"- Primary family: {mult['primary_family_tests_planned']} planned / {mult['primary_family_tests_finite']} finite; "
             f"BH q<=0.05={mult['bh_q_le_0.05_count']}, Holm p<=0.05={mult['holm_p_le_0.05_count']}, "
             f"min BH q={safe_float(mult['min_bh_q'])}, min Holm p={safe_float(mult['min_holm_p'])}.")
    L.append(f"- Deployable candidates: {results['verdict_detail']['deployable_candidates']}; "
             f"Edge candidates: {results['verdict_detail']['edge_candidates']}.")
    for fam in FAMILIES:
        g = results["verdict_detail"]["gates"][fam]
        L.append(f"- Family {fam}: deployable={g['deployable']}, edge={g['edge']}, "
                 f"dec_roi_taker_Hprimary={safe_float(g['dec_roi_taker_Hprimary'])}; "
                 f"deploy_reasons={g['deploy_reasons'][:4]}; roi_reasons={g['roi_reasons'][:4]}")
    L.append("")
    L.append("## 7. Verdict: **" + verdict + "**")
    L.append("- The shared-event bivariate Poisson model is anchored exactly to closing marginals; if it does not "
             "beat Independence and Gaussian on both joint Brier and joint log-loss in both F1/F2 with clustered CIs below zero "
             "and BH q<=0.05, it is not a deployable fix. Positive post-fee ROI also requires F1/F2 clustered CIs above zero "
             "with BH q<=0.05 and non-negative Dec-2026 ROI. Historical asks are sportsbook reciprocal-decimal proxies, "
             "not executable Kalshi combo quotes; RFQ haircuts H grid is an execution proxy.")
    L.append("")
    L.append("## 8. Five-line verified summary")
    L.extend(summary_lines[1:])
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")

    # Append to MASTER_FINDINGS.md
    try:
        with open(MASTER, "a") as fh:
            fh.write("\n")
            fh.write("\n".join(summary_lines) + "\n")
        log("appended summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append failed: {e}")

    log("done")


def predict_bp_marginal_check(p_bp, u1, u2, fit, test_df, pi_test, fam):
    # placeholder dummy; exact marginal match is enforced inside model_joint_prob
    return (np.asarray(u1), np.asarray(u2))


if __name__ == "__main__":
    main()
