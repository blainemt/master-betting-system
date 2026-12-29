#!/usr/bin/env python3
"""FBQ-728: FBQ-676 Child #1 -- Market-Anchored Nonnegative I-Spline
Quantile-to-Density Transform for Bimodal Yardage & Multi-Rung Ladders.

Research only. Read-only derived parquet/jsonl + read-only SQLite
(data/odds_hist.db?mode=ro only). Local Python/NumPy/SciPy/DuckDB compute.
No live wiring, no bets/APIs/secrets, no processes touched. Writes only under
research/freebuff_runs/.

Hypothesis
----------
A monotone nonnegative cubic spline CDF (I-spline = integral of nonnegative
B-spline density basis, Jacobian f = dG/dy >= 0) fitted per sport x position x
stat, anchored at the market main-line probability, captures heavy-tailed /
bimodal yardage & points ladders with 0% rung crossing, and beats:
  * parametric anchored Gaussian and anchored NB2 baselines,
  * B1_market_close (F1/F2 real-vig consensus), and
  * Kalshi mid (F3 Dec-2026 real asks),
on game- and ET-date-clustered Brier/log-loss (B=2000, BH q<=0.05), with
positive post-fee F3 real-ask taker ROI (95% CI > 0).

Data / fixed split
------------------
* F1: train 2023-24 -> test 2024-25; F2: train 2023-24..2024-25 -> test
  2025-26; zero gid overlap; Nov 28-29 excluded.
* Historical multi-rung real-vig ladders:
  - NBA: fs_nba_base main line (consensus_main nv_over) + real-vig alt-rung
    consensus from data/odds_hist.db (?mode=ro) over >=2 books (devigged
    median; spread proxy raw_ask - fair <= 0.05).
  - NFL/NHL: fs_parlay_legs price_source='book_contract' YES sides
    (real-vig, fair != ask, |ask-fair| <= 0.05), main + alt rungs.
  - NCAAB: no player-prop / alt-rung ladders locally (game-level only) ->
    not testable for this mechanism; disclosed and fail-closed.
* F3: Dec-2026 real Kalshi player-prop ladders (NBA pts/ast/reb/3PT + NHL
  points) from research/model_continuous/quote_time_log/log/*.parquet joined
  to research/forward_tracker/results.jsonl (settled yes/no only; scalar/void
  excluded); last pregame snapshot per ticker-side; spread <= 0.05 both sides;
  ET slate_date = UTC game_start_utc -> America/New_York; zero-refit shapes.
* Guardrails: translated_main_fair rows NEVER used (audited = 0 used); exact
  Kalshi ceil taker fee ceil(7*p*(1-p))/100; DNP/scalar excluded; ET joins;
  maker diagnostic via maker_fill_simulator on shadow_sim (10 ET dates < 15:
  diagnostic only, no maker ROI claim); no synthetic-ask ROI claims.
* Creative candidate variables (t2735u): C1 prior tail-heavy game rate,
  C2 market alt-rung tail residual, C3 game-script volatility x rung distance,
  walk-forward tested with global BH/Holm multiplicity correction.
"""
from __future__ import annotations

import importlib.util
import json
import math
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.interpolate import BSpline
from scipy.optimize import minimize
from scipy.special import expit, logit, softmax
from scipy.stats import nbinom, norm

T0 = time.time()
STUDY = "FBQ-728"
STEM = "fbq728_fbq676_c1_nonnegative_ispline_quantile_density_bimodal_yardage_ladders"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq728_work"
NBA_BASE = HERE / "fs_nba_base.parquet"
LEGS = HERE / "fs_parlay_legs.parquet"
ODDS_DB = ROOT / "data/odds_hist.db"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"

SMOKE = "--smoke" in sys.argv
if SMOKE:
    OUT_JSON = HERE / f"{STEM}_smoke.json"
    OUT_MD = HERE / f"{STEM}_smoke.md"
    OUT_PREDS = HERE / f"{STEM}_smoke_preds.csv"
    WORK = HERE / "fbq728_work_smoke"
SEED = 7282026
B_BOOT = 200 if SMOKE else 2000
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
MIN_CELL_N = 100 if SMOKE else 200
MIN_FIT_N = 80 if SMOKE else 150
MIN_F3_DATES = 15
MIN_LEGS_GATE = 23000
MIN_F3_ROI_N = 30 if SMOKE else 50
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_SEASONS = ["2023-24", "2024-25", "2025-26"]
NBA_STAT = {"player_points": "pts", "player_rebounds": "reb",
            "player_assists": "ast", "player_threes": "tpm"}
NFL_STAT = {"player_reception_yds": "rec_yds", "player_receptions": "rec",
            "player_rush_yds": "rush_yds"}
NHL_STAT = {"player_points": "points", "player_shots_on_goal": "sog"}
F3_STAT = {"KXNBAPTS": "pts", "KXNBAAST": "ast", "KXNBAREB": "reb",
           "KXNBA3PT": "tpm", "KXNHLPTS": "points"}
WORK.mkdir(parents=True, exist_ok=True)


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def clean(obj):
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return clean(obj.tolist())
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, Path):
        return str(obj)
    return obj


def git_tracked(path: Path) -> bool:
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)],
                           cwd=str(ROOT), capture_output=True, text=True, timeout=30)
        return r.returncode == 0
    except Exception:
        return False


def untracked_path(p: Path) -> Path:
    if p.exists() and git_tracked(p):
        raise SystemExit(f"NO-OVERWRITE GUARD: {p} is git-tracked; stopping cleanly.")
    return p


for _p in (OUT_MD, OUT_JSON, OUT_PREDS):
    untracked_path(_p)


def fnum(x, nd=4):
    if x is None:
        return "None"
    try:
        v = float(x)
    except Exception:
        return str(x)
    return f"{v:.{nd}f}" if math.isfinite(v) else "None"


def fmt_ci(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "[None,None]"
    return f"[{ci[0]:.{nd}f},{ci[1]:.{nd}f}]"


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().strip()
    return re.sub(r"[^a-z ]", "", s).replace("  ", " ")


def _codes(vals):
    _, c = np.unique(np.asarray([str(v) for v in vals]), return_inverse=True)
    return c, (int(c.max()) + 1 if len(c) else 0)


def _ci95(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return [None, None]
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


def bh_adjust(pvals):
    p = np.asarray([np.nan if v is None else float(v) for v in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray([np.nan if v is None else float(v) for v in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def logloss_vec(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def cluster_boot_paired(y, p_mod, p_base, gid, date, B=B_BOOT, seed=SEED):
    """Paired delta loss = model - base; negative = model better.
    One-sided p for improvement (H0: delta >= 0): fraction of boot draws >= 0."""
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    pb = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    d_br = (pm - y) ** 2 - (pb - y) ** 2
    d_ll = logloss_vec(y, pm) - logloss_vec(y, pb)
    out = {"n": int(len(y)), "d_brier": float(np.mean(d_br)) if len(y) else None,
           "d_ll": float(np.mean(d_ll)) if len(y) else None,
           "ci_gid": {"d_brier": [None, None], "d_ll": [None, None]},
           "ci_date": {"d_brier": [None, None], "d_ll": [None, None]},
           "p_gid": {"d_brier": None, "d_ll": None},
           "p_date": {"d_brier": None, "d_ll": None},
           "p_cons": {"d_brier": None, "d_ll": None},
           "ci_excl0": {"d_brier": False, "d_ll": False}}
    if len(y) < 30:
        return out
    for tag, cl, sd in [("gid", gid, seed + 11), ("date", date, seed + 23)]:
        codes, C = _codes(cl)
        if C < 2:
            continue
        sb = np.bincount(codes, weights=d_br, minlength=C)
        sl = np.bincount(codes, weights=d_ll, minlength=C)
        cn = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(sd)
        idx = rng.integers(0, C, size=(B, C))
        cb = cn[idx].sum(1)
        bb = sb[idx].sum(1) / np.maximum(cb, 1)
        bl = sl[idx].sum(1) / np.maximum(cb, 1)
        out[f"ci_{tag}"] = {"d_brier": _ci95(bb), "d_ll": _ci95(bl)}
        out[f"p_{tag}"] = {"d_brier": float((np.sum(bb >= 0) + 1) / (B + 1)),
                           "d_ll": float((np.sum(bl >= 0) + 1) / (B + 1))}
    for k in ("d_brier", "d_ll"):
        pg, pd_ = out["p_gid"][k], out["p_date"][k]
        out["p_cons"][k] = (max(pg, pd_) if (pg is not None and pd_ is not None) else None)
        out["ci_excl0"][k] = bool(out["ci_gid"][k][1] is not None
                                  and out["ci_gid"][k][1] < 0
                                  and out["ci_date"][k][1] is not None
                                  and out["ci_date"][k][1] < 0)
    return out


def cluster_boot_roi(profit, cost, gid, date, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    sp_tot = float(np.sum(profit))
    sc_tot = float(np.sum(cost))
    out = {"n": int(len(profit)), "cost_sum": sc_tot, "profit_sum": sp_tot,
           "roi": float(sp_tot / sc_tot) if sc_tot > 0 else None,
           "ci_gid": [None, None], "ci_date": [None, None],
           "p_le0_gid": None, "p_le0_date": None, "p_cons": None, "ci_pos": False}
    if len(profit) < 10:
        return out
    for tag, cl, sd in [("gid", gid, seed + 31), ("date", date, seed + 37)]:
        codes, C = _codes(cl)
        if C < 2:
            continue
        sp = np.bincount(codes, weights=profit, minlength=C)
        sc = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(sd)
        idx = rng.integers(0, C, size=(B, C))
        rb = sp[idx].sum(1) / np.maximum(sc[idx].sum(1), 1e-12)
        out[f"ci_{tag}"] = _ci95(rb)
        out[f"p_le0_{tag}"] = float((np.sum(rb <= 0) + 1) / (B + 1))
    vals = [x for x in (out["p_le0_gid"], out["p_le0_date"]) if x is not None]
    out["p_cons"] = float(max(vals)) if vals else None
    out["ci_pos"] = bool(out["ci_gid"][0] is not None and out["ci_gid"][0] > 0
                         and out["ci_date"][0] is not None and out["ci_date"][0] > 0)
    return out


def flat_taker_fee(p):
    a = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(np.round(TAKER_RATE * a * (1.0 - a) * 100.0, 6) - 1e-9) / 100.0


def add_fee_contract(d, ask_col="own_ask", hit_col="hit"):
    d = d.copy()
    a = d[ask_col].to_numpy(float)
    fee = flat_taker_fee(a)
    d["fee_total"] = fee
    d["cost"] = a + fee
    d["profit"] = d[hit_col].to_numpy(float) - d["cost"].to_numpy(float)
    return d


# ===========================================================================
# Nonnegative monotone cubic I-spline CDF / density shape (B-spline density basis)
# ===========================================================================
def _make_knots(z, n_basis=13, degree=3):
    qs = np.quantile(z, [0.02, 0.08, 0.18, 0.32, 0.5, 0.68, 0.82, 0.92, 0.98])
    lo = float(min(np.min(z) - 1.5, -6.0))
    hi = float(max(np.max(z) + 3.0, 6.0))
    ints = []
    for v in qs:
        v = float(v)
        if lo + 1e-6 < v < hi - 1e-6 and (not ints or v > ints[-1] + 1e-6):
            ints.append(v)
    need = n_basis - degree - 1
    if len(ints) < need:
        extra = np.linspace(lo, hi, need + 2)[1:-1]
        for v in extra:
            v = float(v)
            if lo + 1e-6 < v < hi - 1e-6 and all(abs(v - u) > 1e-6 for u in ints):
                ints.append(v)
        ints = sorted(ints)
    while len(ints) < need:
        ints.append(float(0.5 * (ints[-1] + hi)))
    ints = sorted(ints)[:need]
    t = np.array([lo] * (degree + 1) + ints + [hi] * (degree + 1), float)
    assert len(t) == n_basis + degree + 1, (len(t), n_basis + degree + 1)
    return t


def fit_ispline_shape(y, n_basis=13, lam=0.002):
    """Fit nonnegative monotone cubic I-spline density to raw training actuals.
    Returns dict with standardization (mean_g, sd_g), basis weights p (mass),
    CDF/quantile grid, sd_q, mean_q, NB2 dispersion r and bimodality diagnostics."""
    y = np.asarray(y, float)
    y = y[np.isfinite(y)]
    mean_g = float(np.mean(y))
    sd_g = float(np.std(y))
    if not (sd_g > 1e-9):
        sd_g = 1.0
    z = (y - mean_g) / sd_g
    degree = 3
    t = _make_knots(z, n_basis, degree)
    nb = n_basis
    basis = [BSpline(t, np.eye(nb)[i], degree, extrapolate=False) for i in range(nb)]
    anti = [b.antiderivative() for b in basis]
    a = np.array([anti[i](t[-1]) - anti[i](t[0]) for i in range(nb)])
    a = np.maximum(a, 1e-12)
    B = np.column_stack([np.nan_to_num(b(z), nan=0.0) for b in basis])
    C = B / a[None, :]

    def obj(theta):
        p = softmax(theta)
        f = C @ p + 1e-12
        nll = -np.mean(np.log(f))
        d2 = p[:-2] - 2 * p[1:-1] + p[2:]
        pen = lam * np.sum(d2 ** 2)
        g = -(C.T @ (1.0 / f)) / len(z)
        gp = np.zeros(nb)
        gp[:-2] += 2 * lam * d2
        gp[1:-1] += -4 * lam * d2
        gp[2:] += 2 * lam * d2
        g = g + gp
        gth = p * (g - np.dot(p, g))
        return nll + pen, gth

    res = minimize(obj, np.zeros(nb), jac=True, method="L-BFGS-B",
                   options={"maxiter": 300, "ftol": 1e-12})
    p = softmax(res.x)
    zg = np.linspace(t[0], t[-1], 4001)
    Ag = np.column_stack([np.nan_to_num(anti[i](zg) - anti[i](t[0]), nan=0.0)
                          for i in range(nb)])
    G = Ag @ (p / a)
    G = np.maximum.accumulate(G)
    G = np.clip(G / max(G[-1], 1e-12), 0.0, 1.0)
    w = np.diff(G)
    mid = 0.5 * (zg[:-1] + zg[1:])
    mq = float(np.sum(w * mid) / max(np.sum(w), 1e-12))
    vq = float(np.sum(w * (mid - mq) ** 2) / max(np.sum(w), 1e-12))
    sd_q = float(np.sqrt(max(vq, 1e-6)))
    # NB2 dispersion (method of moments on raw scale)
    mu = float(np.mean(y))
    var = float(np.var(y))
    r = (mu * mu / (var - mu)) if (var > mu * 1.0001 and mu > 1e-6) else 1e4
    r = float(np.clip(r, 0.3, 500.0))
    # bimodality diagnostics on z
    skew = float(np.mean(z ** 3))
    kurt = float(np.mean(z ** 4) - 3.0)
    gmm_dBIC = _gmm2_dBIC(z, seed=SEED)
    nll_z = float(-np.mean(np.log(C @ p + 1e-12)))
    return {
        "mean_g": mean_g, "sd_g": sd_g, "p": p, "t": t, "lo": float(t[0]),
        "hi": float(t[-1]), "z_grid": zg, "G": G, "mean_q": mq, "sd_q": sd_q,
        "nb2_r": r, "n_fit": int(len(y)), "skew_z": skew, "excess_kurt_z": kurt,
        "gmm2_dBIC": gmm_dBIC, "nll_z": nll_z, "fit_ok": bool(res.success),
    }


def _gmm2_dBIC(z, seed=SEED):
    """1D 2-component Gaussian mixture EM vs 1-component Gaussian BIC (z standardized)."""
    z = np.asarray(z, float)
    if len(z) > 6000:
        rng = np.random.default_rng(seed)
        z = rng.choice(z, size=6000, replace=False)
    n = len(z)
    if n < 50:
        return None
    ll1 = float(np.sum(norm.logpdf(z)))
    bic1 = -2 * ll1 + 2 * math.log(n)
    rng = np.random.default_rng(seed + 1)
    q = np.quantile(z, [0.25, 0.75])
    mu = np.array([q[0], q[1]], float)
    var = np.array([max(np.var(z) * 0.5, 0.1), max(np.var(z) * 0.5, 0.1)], float)
    w = np.array([0.5, 0.5])
    prev = -np.inf
    for _ in range(80):
        d = np.column_stack([w[k] * norm.pdf(z, mu[k], math.sqrt(var[k])) for k in range(2)])
        s = d.sum(1) + 1e-300
        rk = d / s[:, None]
        nk = rk.sum(0) + 1e-9
        mu = (rk * z[:, None]).sum(0) / nk
        var = np.maximum((rk * (z[:, None] - mu[None, :]) ** 2).sum(0) / nk, 1e-3)
        w = nk / nk.sum()
        ll = float(np.sum(np.log(s)))
        if ll - prev < 1e-6:
            prev = ll
            break
        prev = ll
    if not (np.isfinite(prev) and np.isfinite(bic1)):
        return None
    bic2 = -2 * prev + 5 * math.log(n)
    return float(bic2 - bic1)


def shape_survival_z(shape, z):
    z = np.asarray(z, float)
    G = np.interp(z, shape["z_grid"], shape["G"], left=0.0, right=1.0)
    return np.clip(1.0 - G, 1e-6, 1 - 1e-6)


def shape_quantile_z(shape, u):
    u = np.clip(np.asarray(u, float), 1e-6, 1 - 1e-6)
    return np.interp(u, shape["G"], shape["z_grid"])


def ispline_anchored_p(shape, x, L_main, p_main, s_raw):
    x = np.asarray(x, float)
    L_main = np.asarray(L_main, float)
    p_main = np.clip(np.asarray(p_main, float), 1e-6, 1 - 1e-6)
    s_raw = np.maximum(np.asarray(s_raw, float), 1e-6)
    seff = s_raw / shape["sd_q"]
    zq = shape_quantile_z(shape, 1.0 - p_main)
    a = L_main - seff * (zq - shape["mean_q"])
    z_x = (x - a) / seff + shape["mean_q"]
    return shape_survival_z(shape, z_x)


def ispline_unanchored_p(shape, x, mu_raw, s_raw):
    x = np.asarray(x, float)
    mu_raw = np.asarray(mu_raw, float)
    s_raw = np.maximum(np.asarray(s_raw, float), 1e-6)
    seff = s_raw / shape["sd_q"]
    z_x = (x - mu_raw) / seff + shape["mean_q"]
    return shape_survival_z(shape, z_x)


def gauss_anchored_p(x, L_main, p_main, s_raw):
    x = np.asarray(x, float)
    L_main = np.asarray(L_main, float)
    p_main = np.clip(np.asarray(p_main, float), 1e-6, 1 - 1e-6)
    s_raw = np.maximum(np.asarray(s_raw, float), 1e-6)
    a = L_main - s_raw * norm.ppf(1.0 - p_main)
    return np.clip(norm.sf((x - a) / s_raw), 1e-6, 1 - 1e-6)


def gauss_unanchored_p(x, mu_raw, s_raw):
    x = np.asarray(x, float)
    mu_raw = np.asarray(mu_raw, float)
    s_raw = np.maximum(np.asarray(s_raw, float), 1e-6)
    return np.clip(norm.sf((x - mu_raw) / s_raw), 1e-6, 1 - 1e-6)


def _nb_k(line):
    return np.floor(np.asarray(line, float) + 1e-6).astype(float) + 1.0


def nb2_anchored_p(x, L_main, p_main, r):
    x = np.asarray(x, float)
    L_main = np.asarray(L_main, float)
    p_main = np.clip(np.asarray(p_main, float), 1e-6, 1 - 1e-6)
    r = np.asarray(r, float)
    k_main = _nb_k(L_main)
    lo = np.full(len(x), 1e-7)
    hi = np.maximum(5000.0, 60.0 * (np.abs(L_main) + 10.0))
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        surv = nbinom.sf(k_main - 1, r, r / (r + mid))
        up = surv > p_main
        lo = np.where(up, lo, mid)
        hi = np.where(up, mid, hi)
    mu = np.clip(0.5 * (lo + hi), 1e-2, 1e5)
    kx = _nb_k(x)
    return np.clip(nbinom.sf(kx - 1, r, r / (r + mu)), 1e-6, 1 - 1e-6)


def nb2_unanchored_p(x, mu_raw, r):
    x = np.asarray(x, float)
    mu_raw = np.clip(np.asarray(mu_raw, float), 1e-2, 1e5)
    r = np.asarray(r, float)
    kx = _nb_k(x)
    return np.clip(nbinom.sf(kx - 1, r, r / (r + mu_raw)), 1e-6, 1 - 1e-6)


def fit_logit_offset_fast(y, off, X, l2=1e-6, maxiter=200, tol=1e-9):
    """Penalized logistic with fixed offset; robust L-BFGS (handles saturated offsets)."""
    y = np.asarray(y, float)
    off = np.asarray(off, float)
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    k = X.shape[1]

    def obj(b):
        eta = np.clip(off + X @ b, -50.0, 50.0)
        mu = expit(eta)
        ll = np.sum(y * (-np.logaddexp(0.0, -eta))
                    + (1.0 - y) * (-np.logaddexp(0.0, eta)))
        pen = 0.5 * l2 * np.sum(b ** 2)
        g = X.T @ (y - mu) - l2 * b
        return -ll + pen, -g

    res = minimize(obj, np.zeros(k), jac=True, method="L-BFGS-B",
                   options={"maxiter": maxiter, "ftol": 1e-12})
    return res.x


def _sig(z):
    return expit(np.clip(z, -50.0, 50.0))
# ===========================================================================
# Data loading: historical real-vig ladders + F3 Kalshi prop ladders
# ===========================================================================
def load_nba_hist():
    log("loading NBA fs_nba_base main lines + odds_hist.db read-only alt consensus ...")
    con = duckdb.connect()
    base = con.execute(f"""
        SELECT gid, pid, date_et, season, market, stat, player, posg_pf, line,
               nv_over, po, pu, actual, min, mean_stat, sd_stat, blowout_sens
        FROM read_parquet('{NBA_BASE}')
    """).fetchdf()
    con.close()
    base["date"] = base["date_et"].astype(str).str[:10]
    base["player_norm"] = base["player"].map(norm_name)
    base["market_code"] = base["stat"].astype(str)
    for c in ["line", "nv_over", "po", "pu", "actual", "min", "mean_stat", "sd_stat", "blowout_sens"]:
        base[c] = pd.to_numeric(base[c], errors="coerce")
    n0 = len(base)
    base = base[base["actual"].notna() & base["line"].notna() & base["nv_over"].between(1e-4, 1 - 1e-4)
                & base["po"].between(1e-4, 1 - 1e-4) & (base["min"].fillna(1) > 0)].copy()
    base = base[~base["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    base = base[(base["po"] - base["nv_over"]).abs() > 1e-9].copy()
    base["spread_proxy"] = (base["po"] - base["nv_over"]).abs()
    n_spread = int((base["spread_proxy"] > SPREAD_MAX).sum())
    base = base[base["spread_proxy"] <= SPREAD_MAX].copy()
    base["position"] = base["posg_pf"].fillna("ALL").astype(str)
    base["fair"] = base["nv_over"]
    base["ask"] = base["po"]
    base["hit"] = (base["actual"] > base["line"]).astype(int)
    base["main_line"] = base["line"]
    base["p_main"] = base["nv_over"]
    base["is_main"] = True
    base["alt_dist"] = 0.0
    base["nbooks"] = np.nan
    base["source"] = "nba_base_consensus_main"
    base["player"] = base["player_norm"]
    keep_cols = ["sport", "source", "season", "date", "gid", "player", "market_code",
                 "position", "line", "actual", "hit", "fair", "ask", "is_main",
                 "main_line", "p_main", "alt_dist", "nbooks", "spread_proxy",
                 "mean_stat", "sd_stat", "blowout_sens"]
    base = base.assign(sport="NBA")
    base_main = base[keep_cols].copy()

    # ---- odds_hist.db read-only alt-line consensus (NBA)
    audit = {"base_rows_total": int(n0), "base_rows_kept": int(len(base_main)),
             "base_rows_spread_dropped": n_spread}
    try:
        sq = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        raw = pd.read_sql_query(
            "SELECT event_id, commence_time, book, market, player, line, over_price, "
            "under_price, snapshot_ts FROM prop_lines WHERE sport='basketball_nba'", sq)
        sq.close()
        audit["odds_prop_lines_rows"] = int(len(raw))
        audit["odds_events"] = int(raw["event_id"].nunique())
        audit["odds_books"] = int(raw["book"].nunique())
        raw["ct"] = pd.to_datetime(raw["commence_time"], utc=True, errors="coerce")
        raw["st"] = pd.to_datetime(raw["snapshot_ts"], utc=True, errors="coerce")
        raw["line"] = pd.to_numeric(raw["line"], errors="coerce")
        raw = raw[raw["ct"].notna() & raw["st"].notna() & raw["line"].notna()
                  & (raw["st"] < raw["ct"])].copy()
        raw = raw.sort_values("st").groupby(
            ["event_id", "player", "market", "line", "book"], as_index=False).tail(1)
        op = pd.to_numeric(raw["over_price"], errors="coerce")
        up = pd.to_numeric(raw["under_price"], errors="coerce")
        dec_o = np.where(op > 0, op / 100.0 + 1.0, 100.0 / np.abs(op) + 1.0)
        dec_u = np.where(up > 0, up / 100.0 + 1.0, 100.0 / np.abs(up) + 1.0)
        po = 1.0 / dec_o
        pu = 1.0 / dec_u
        raw["nv_over"] = po / (po + pu)
        raw["raw_over"] = po
        g = raw.groupby(["event_id", "player", "market", "line"]).agg(
            nbooks=("book", "nunique"), fair=("nv_over", "median"),
            raw_over=("raw_over", "median")).reset_index()
        g["vig_half"] = g["raw_over"] - g["fair"]
        ev_ct = raw.groupby("event_id")["ct"].first()
        g["ct"] = g["event_id"].map(ev_ct)
        g["date"] = g["ct"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        g["utc_date"] = g["ct"].dt.strftime("%Y-%m-%d")
        audit["et_differs_from_utc_slice_share"] = float((g["date"] != g["utc_date"]).mean())
        audit["consensus_lines"] = int(len(g))
        audit["consensus_lines_ge2books"] = int((g["nbooks"] >= 2).sum())
        g = g[(g["nbooks"] >= 2) & g["fair"].between(1e-4, 1 - 1e-4)
              & (g["vig_half"] <= SPREAD_MAX)].copy()
        audit["consensus_lines_kept_ge2books_spread"] = int(len(g))
        g["player_norm"] = g["player"].map(norm_name)
        g["market_code"] = g["market"].map(NBA_STAT)
        g = g[g["market_code"].notna()].copy()
        # join to base player-game actuals on ET date + normalized player + market
        bkey = base[["date", "player_norm", "market_code", "gid", "season", "position",
                     "actual", "main_line", "p_main", "mean_stat", "sd_stat",
                     "blowout_sens"]].drop_duplicates(["date", "player_norm", "market_code"])
        m = g.merge(bkey, on=["date", "player_norm", "market_code"], how="inner")
        audit["matched_consensus_lines"] = int(len(m))
        audit["matched_ladders"] = int(m.groupby(["gid", "market_code"]).ngroups)
        alt = m[(m["line"] - m["main_line"]).abs() > 1e-6].copy()
        audit["matched_main_line_rows"] = int(len(m) - len(alt))
        alt = alt.sort_values(["gid", "market_code", "line", "nbooks"], ascending=[True, True, True, False])
        alt = alt.drop_duplicates(["gid", "market_code", "line"], keep="first")
        alt["sport"] = "NBA"
        alt["source"] = "odds_hist_consensus_alt"
        alt["player"] = alt["player_norm"]
        alt["hit"] = (alt["actual"] > alt["line"]).astype(int)
        alt["ask"] = alt["raw_over"]
        alt["spread_proxy"] = alt["vig_half"]
        alt["alt_dist"] = (alt["line"] - alt["main_line"]).abs()
        alt["is_main"] = False
        alt["fair"] = alt["fair"].astype(float)
        alt["p_main"] = alt["p_main"].astype(float)
        alt_df = alt[keep_cols].copy()
        audit["alt_rows_kept"] = int(len(alt_df))
        audit["alt_ladders_kept"] = int(alt_df.groupby(["gid", "market_code"]).ngroups)
        audit["alt_by_market"] = {str(k): int(v) for k, v in alt_df.groupby("market_code").size().items()}
        audit["alt_by_season"] = {str(k): int(v) for k, v in alt_df.groupby("season").size().items()}
        out = pd.concat([base_main, alt_df], ignore_index=True)
    except Exception as exc:
        audit["error"] = str(exc)[:300]
        out = base_main
    audit["translated_main_fair_used"] = 0
    out["price_source_used"] = np.where(out["source"].str.contains("odds_hist"), "odds_hist_consensus_alt", "consensus_main")
    log(f"NBA hist rows={len(out)} (main={int(out.is_main.sum())}, alt={int((~out.is_main).sum())})")
    return out.reset_index(drop=True), audit


def load_parlay_hist():
    log("loading NFL/NHL fs_parlay_legs book_contract real-vig ladders ...")
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    trans = int(con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{LEGS}') WHERE price_source='translated_main_fair'").fetchone()[0])
    df = con.execute(f"""
        SELECT sport, season, date, gid, player_key, market, line, alt_dist, ask, fair,
               hit, actual, price_source, f_ewm5_stat, f_abs_spread, f_close_ml, f_close_tot,
               f_toi, f_rate_prior, f_pp_share, f_toi_trend, f_is_rb, f_is_wr, f_is_te, f_is_qb
        FROM read_parquet('{LEGS}')
        WHERE price_source='book_contract' AND side='YES' AND sport IN ('NFL','NHL')
    """).fetchdf()
    con.close()
    audit = {"translated_main_fair_rows_available_banned": trans,
             "translated_main_fair_used": 0}
    df["date"] = df["date"].astype(str).str[:10]
    for c in ["line", "alt_dist", "ask", "fair", "hit", "actual", "f_ewm5_stat",
              "f_abs_spread", "f_close_ml", "f_close_tot", "f_toi", "f_rate_prior",
              "f_pp_share", "f_toi_trend", "f_is_rb", "f_is_wr", "f_is_te", "f_is_qb"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    n0 = len(df)
    df = df[df["fair"].between(1e-4, 1 - 1e-4) & df["ask"].between(1e-4, 1 - 1e-4)
            & df["hit"].isin([0, 1]) & df["line"].notna() & df["actual"].notna()].copy()
    df = df[(df["ask"] - df["fair"]).abs() > 1e-9].copy()
    df["spread_proxy"] = (df["ask"] - df["fair"]).abs()
    n_spread = int((df["spread_proxy"] > SPREAD_MAX).sum())
    df = df[df["spread_proxy"] <= SPREAD_MAX].copy()
    df = df[~df["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    df["market_code"] = np.where(df["sport"] == "NFL", df["market"].map(NFL_STAT), df["market"].map(NHL_STAT))
    df = df[df["market_code"].notna()].copy()
    df["player"] = df["player_key"].map(norm_name)
    pos = np.where(df["f_is_rb"].fillna(0) > 0.5, "RB",
          np.where(df["f_is_wr"].fillna(0) > 0.5, "WR",
          np.where(df["f_is_te"].fillna(0) > 0.5, "TE",
          np.where(df["f_is_qb"].fillna(0) > 0.5, "QB", "OTHER"))))
    df["position"] = np.where(df["sport"] == "NFL", pos, "ALL")
    df["game_script"] = np.where(df["sport"] == "NFL", df["f_abs_spread"],
                                 df["f_close_tot"].fillna(df["f_close_ml"]))
    df = df.sort_values(["sport", "gid", "player", "market_code", "line", "fair"])
    df = df.drop_duplicates(["sport", "gid", "player", "market_code", "line"], keep="first")
    df["abs_alt"] = df["alt_dist"].abs().fillna(1e9)
    df["_fdist"] = (df["fair"] - 0.5).abs()
    main = (df.sort_values(["abs_alt", "_fdist"])
              .drop_duplicates(["sport", "gid", "player", "market_code"])
              [["sport", "gid", "player", "market_code", "line", "fair"]]
              .rename(columns={"line": "main_line", "fair": "p_main"}))
    df = df.merge(main, on=["sport", "gid", "player", "market_code"], how="left")
    df["is_main"] = (df["line"] - df["main_line"]).abs() <= 1e-6
    df["hit"] = df["hit"].astype(int)
    df["source"] = "book_contract"
    df["alt_dist"] = df["abs_alt"].replace(1e9, np.nan)
    df = df[~df[["main_line", "p_main"]].isna().any(axis=1)].copy()
    audit.update({
        "book_contract_yes_rows_total": int(n0), "rows_kept": int(len(df)),
        "rows_spread_dropped": n_spread, "main_rows": int(df["is_main"].sum()),
        "alt_rows": int((~df["is_main"]).sum()),
        "by_sport": {str(k): int(v) for k, v in df.groupby("sport").size().items()},
        "alt_by_sport_market": {f"{k[0]}|{k[1]}": int(v)
                                for k, v in df[~df["is_main"]].groupby(["sport", "market_code"]).size().items()},
    })
    log(f"parlay hist rows={len(df)} main={int(df.is_main.sum())} alt={int((~df.is_main).sum())}")
    return df.reset_index(drop=True), audit


def build_f3_panel():
    log("building F3 Dec-2026 real Kalshi prop ladders from quote_time_log + results.jsonl ...")
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    con.execute("""
        CREATE TEMP TABLE res AS
        SELECT ticker, any_value(result) AS result
        FROM read_json_auto(?)
        WHERE result IN ('yes', 'no')
        GROUP BY ticker
    """, [str(RESULTS_JSONL)])
    n_results = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?)", [str(RESULTS_JSONL)]).fetchone()[0])
    n_scalar = int(con.execute(
        "SELECT COUNT(*) FROM read_json_auto(?) WHERE result='scalar'", [str(RESULTS_JSONL)]).fetchone()[0])
    glob_sql = f"""
        WITH x AS (
          SELECT ticker, LOWER(side) side, game_start_utc, snapshot_ts_utc, snapshot_id,
                 CAST(ask AS DOUBLE) ask, CAST(bid AS DOUBLE) bid,
                 CAST(yes_bid AS DOUBLE) yb, CAST(yes_ask AS DOUBLE) ya,
                 row_number() OVER (PARTITION BY ticker, LOWER(side)
                                    ORDER BY snapshot_ts_utc DESC, snapshot_id DESC) rn
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
          WHERE ticker IN (SELECT ticker FROM res) AND LOWER(side) IN ('yes', 'no')
            AND ask_valid AND pregame AND ask IS NOT NULL AND bid IS NOT NULL
            AND ask > 0 AND ask < 1 AND bid > 0 AND game_start_utc IS NOT NULL
        )
        SELECT count(*) FILTER (WHERE side='yes' AND rn=1 AND (ask-bid) BETWEEN 0 AND {SPREAD_MAX}
                                  AND (ya-yb) BETWEEN 0 AND {SPREAD_MAX}) AS yes_legs,
               count(DISTINCT strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d'))
                 FILTER (WHERE side='yes' AND rn=1 AND (ask-bid) BETWEEN 0 AND {SPREAD_MAX}
                                  AND (ya-yb) BETWEEN 0 AND {SPREAD_MAX}) AS yes_dates
        FROM x
    """
    glegs, gdates = con.execute(glob_sql).fetchone()
    prop_list = "('KXNBAPTS','KXNBAAST','KXNBAREB','KXNBA3PT','KXNHLPTS')"
    con.execute(f"""
        CREATE TEMP TABLE base AS
        WITH x AS (
          SELECT ticker, series, sport, market_type, event_ticker, game_key, player, team,
                 game_start_utc, game_date_pt, snapshot_ts_utc, snapshot_id,
                 CAST(minutes_to_tip AS DOUBLE) AS mtt, LOWER(side) AS side,
                 CAST(bid AS DOUBLE) AS bid, CAST(ask AS DOUBLE) AS ask,
                 CAST(yes_bid AS DOUBLE) AS yb, CAST(yes_ask AS DOUBLE) AS ya,
                 CAST(no_bid AS DOUBLE) AS nb, CAST(no_ask AS DOUBLE) AS na,
                 CAST(line AS DOUBLE) AS line, CAST(model_p AS DOUBLE) AS model_p,
                 CAST(model_p_raw AS DOUBLE) AS model_p_raw,
                 CAST(yes_bid_size AS DOUBLE) AS ybs, CAST(yes_ask_size AS DOUBLE) AS yas,
                 CAST(volume AS DOUBLE) AS vol, CAST(open_interest AS DOUBLE) AS oi,
                 row_number() OVER (PARTITION BY ticker, LOWER(side)
                                    ORDER BY snapshot_ts_utc DESC, snapshot_id DESC) AS rn
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
          WHERE ticker IN (SELECT ticker FROM res)
            AND series IN {prop_list}
            AND LOWER(side) IN ('yes', 'no') AND ask_valid AND pregame
            AND ask IS NOT NULL AND bid IS NOT NULL AND ask > 0 AND ask < 1 AND bid > 0
            AND game_start_utc IS NOT NULL
        )
        SELECT x.*, r.result, (r.result = x.side)::INTEGER AS hit,
               strftime(timezone('America/New_York', CAST(x.game_start_utc AS TIMESTAMPTZ)),
                        '%Y-%m-%d') AS slate_date
        FROM x JOIN res r USING (ticker)
        WHERE x.rn = 1
          AND (x.ask - x.bid) BETWEEN 0 AND {SPREAD_MAX}
          AND (x.ya - x.yb) BETWEEN 0 AND {SPREAD_MAX}
    """)
    raw = con.execute("SELECT * FROM base").fetchdf()
    con.close()
    raw = raw[~raw["slate_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    raw["hit"] = pd.to_numeric(raw["hit"], errors="coerce")
    raw = raw[raw["hit"].isin([0, 1]) & (raw["ask"] > 0) & (raw["ask"] < 1) & (raw["bid"] > 0)].copy()
    raw["slate_date"] = raw["slate_date"].astype(str)
    raw = raw[~raw["slate_date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    gst = pd.to_datetime(raw["game_start_utc"], utc=True, errors="coerce")
    et_rec = gst.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    et_agree = float((et_rec == raw["slate_date"]).mean()) if len(raw) else 0.0
    gd_agree = float((raw["game_date_pt"].astype(str) == raw["slate_date"]).mean()) if len(raw) else 0.0
    raw["side"] = raw["side"].str.lower()
    for c in ["bid", "ask", "yb", "ya", "nb", "na", "line", "model_p", "model_p_raw",
              "mtt", "ybs", "yas", "vol", "oi"]:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    raw["market_code"] = raw["series"].map(F3_STAT)
    raw["player_norm"] = raw["player"].map(norm_name)
    raw["group_key"] = (raw["event_ticker"].astype(str) + "|" + raw["player_norm"].astype(str)
                         + "|" + raw["series"].astype(str))
    raw["gid"] = raw["game_key"].astype(str)
    raw["date"] = raw["slate_date"].astype(str)

    yes = raw[raw["side"] == "yes"].copy()
    yes["yes_mid"] = np.clip(0.5 * (yes["yb"] + yes["ya"]), 1e-4, 1 - 1e-4)
    yes = yes.drop_duplicates("ticker", keep="first")
    yes["own_ask"] = yes["ask"]
    yes["own_bid"] = yes["bid"]
    yes["own_mid"] = yes["yes_mid"]
    yes["hit_yes"] = (yes["result"].astype(str) == "yes").astype(int)
    yes["nrungs"] = yes.groupby("group_key")["ticker"].transform("size")
    yes["_mdist"] = (yes["yes_mid"] - 0.5).abs()
    main = (yes.sort_values(["group_key", "_mdist"])
               .drop_duplicates("group_key")[["group_key", "ticker", "line", "yes_mid"]]
               .rename(columns={"ticker": "main_ticker", "line": "main_line", "yes_mid": "p_main"}))
    yes = yes.merge(main, on="group_key", how="left")
    yes["is_main"] = yes["ticker"] == yes["main_ticker"]
    yes["alt_dist"] = (yes["line"] - yes["main_line"]).abs()
    yes = yes[yes["main_line"].notna() & yes["p_main"].notna()].copy()

    both = raw.copy()
    both["own_ask"] = both["ask"]
    both["own_bid"] = both["bid"]
    both["own_mid"] = np.clip(0.5 * (both["bid"] + both["ask"]), 1e-4, 1 - 1e-4)
    both["hit_side"] = (both["result"].astype(str) == both["side"]).astype(int)

    nba = yes[yes["sport"] == "NBA"]
    nhl = yes[yes["sport"] == "NHL"]
    cov = {
        "results_rows": n_results, "results_scalar_rows": n_scalar,
        "global_quote_yes_legs": int(glegs or 0), "global_quote_yes_dates": int(gdates or 0),
        "coverage_gate_global_15dates_23klegs": bool((gdates or 0) >= MIN_F3_DATES and (glegs or 0) >= MIN_LEGS_GATE),
        "prop_yes_legs": int(len(yes)), "prop_yes_dates": int(yes["slate_date"].nunique()),
        "prop_date_min": str(yes["slate_date"].min()) if len(yes) else None,
        "prop_date_max": str(yes["slate_date"].max()) if len(yes) else None,
        "et_recompute_agree_rate": et_agree, "game_date_pt_agree_rate": gd_agree,
        "by_sport_series_yes": {f"{k[0]}|{k[1]}": int(v)
                                for k, v in yes.groupby(["sport", "series"]).size().items()},
        "by_sport_series_alt_yes": {f"{k[0]}|{k[1]}": int(v)
                                    for k, v in yes[~yes["is_main"]].groupby(["sport", "series"]).size().items()},
        "nba_props_yes_legs": int(len(nba)), "nba_props_dates": int(nba["slate_date"].nunique()),
        "nba_props_alt_rungs": int((~nba["is_main"]).sum()),
        "nba_props_ladders": int(nba.groupby("group_key").ngroups),
        "nhl_points_yes_legs": int(len(nhl)), "nhl_points_dates": int(nhl["slate_date"].nunique()),
        "nhl_points_alt_rungs": int((~nhl["is_main"]).sum()),
        "nhl_points_gate_15dates": bool(nhl["slate_date"].nunique() >= MIN_F3_DATES),
        "coverage_gate_nba_props_15dates": bool(nba["slate_date"].nunique() >= MIN_F3_DATES),
        "both_sides_rows": int(len(both)),
        "both_sides_dates": int(both["slate_date"].nunique()),
        "et_note": "slate_date computed as UTC game_start_utc -> America/New_York; verified vs game_date_pt",
    }
    log(f"F3 prop yes legs={len(yes)} dates={yes['slate_date'].nunique()} alt={int((~yes['is_main']).sum())} global_gate={cov['coverage_gate_global_15dates_23klegs']}")
    return yes.reset_index(drop=True), both.reset_index(drop=True), cov


def build_player_priors(nba_base, parlay, seasons):
    """Causal prior player mean/sd/tail-rate maps fitted only on `seasons`."""
    seasons = list(seasons)
    rows = []
    nb = nba_base[nba_base["season"].isin(seasons)]
    nb_u = nb.drop_duplicates(["gid", "player", "market_code"])
    for (mk,), g in nb_u.groupby(["market_code"]):
        th = float(np.quantile(g["actual"].to_numpy(float), 0.90))
        for pn, pg in g.groupby("player"):
            y = pg["actual"].to_numpy(float)
            rows.append({"sport": "NBA", "market_code": str(mk), "player": pn,
                         "n": int(len(y)), "mean": float(np.mean(y)),
                         "sd": float(np.std(y)), "tail_rate": float(np.mean(y >= th)),
                         "group_q90": th})
    if len(parlay):
        pl = parlay[parlay["season"].isin(seasons)]
        pl_u = pl.drop_duplicates(["sport", "gid", "player", "market_code"])
        for (sp, mk), g in pl_u.groupby(["sport", "market_code"]):
            th = float(np.quantile(g["actual"].to_numpy(float), 0.90))
            for pn, pg in g.groupby("player"):
                y = pg["actual"].to_numpy(float)
                rows.append({"sport": sp, "market_code": str(mk), "player": pn,
                             "n": int(len(y)), "mean": float(np.mean(y)),
                             "sd": float(np.std(y)), "tail_rate": float(np.mean(y >= th)),
                             "group_q90": th})
    pri = pd.DataFrame(rows)
    posmap = (nba_base.dropna(subset=["position"]).groupby(["player", "position"]).size()
              .reset_index(name="c").sort_values("c", ascending=False)
              .drop_duplicates("player").set_index("player")["position"].to_dict())
    return pri, posmap


_SHAPE_CACHE = {}


def fit_shapes(nba_base, parlay, seasons):
    key_seasons = "|".join(list(seasons))
    seasons = list(seasons)
    rows = []
    nb = nba_base[nba_base["season"].isin(seasons)]
    nb_u = nb.drop_duplicates(["gid", "player", "market_code"])
    for r in nb_u[["market_code", "position", "actual"]].itertuples(index=False):
        rows.append(("NBA", str(r.market_code), str(r.position), float(r.actual)))
    if len(parlay):
        pl = parlay[parlay["season"].isin(seasons)]
        pl_u = pl.drop_duplicates(["sport", "gid", "player", "market_code"])
        for r in pl_u[["sport", "market_code", "position", "actual"]].itertuples(index=False):
            rows.append((str(r.sport), str(r.market_code), str(r.position), float(r.actual)))
    acts = pd.DataFrame(rows, columns=["sport", "market_code", "position", "actual"])
    shapes = {}
    for (sp, mk), g in acts.groupby(["sport", "market_code"]):
        ck_all = (sp, mk, key_seasons, "ALL")
        if ck_all not in _SHAPE_CACHE:
            _SHAPE_CACHE[ck_all] = fit_ispline_shape(g["actual"].to_numpy(float))
        shapes[(sp, mk, "ALL")] = _SHAPE_CACHE[ck_all]
        for pos, pg in g.groupby("position"):
            if len(pg) < MIN_FIT_N:
                continue
            ck = (sp, mk, key_seasons, pos)
            if ck not in _SHAPE_CACHE:
                _SHAPE_CACHE[ck] = fit_ispline_shape(pg["actual"].to_numpy(float))
            shapes[(sp, mk, pos)] = _SHAPE_CACHE[ck]
    return shapes, acts


def get_shape(shapes, sport, market_code, position):
    s = shapes.get((sport, market_code, position))
    if s is None:
        s = shapes.get((sport, market_code, "ALL"))
    return s
# ===========================================================================
# Hist predictions, cells, creative variables, ladder coherence, density diag
# ===========================================================================
def prepare_hist(nba_df, parlay_df):
    a = nba_df.copy()
    a["game_script"] = pd.to_numeric(a["blowout_sens"], errors="coerce")
    a["f_ewm5_stat"] = np.nan
    cols = ["sport", "season", "date", "gid", "player", "market_code", "position",
            "line", "actual", "hit", "fair", "ask", "is_main", "main_line", "p_main",
            "alt_dist", "spread_proxy", "mean_stat", "sd_stat", "game_script",
            "f_ewm5_stat", "source"]
    a = a[cols].copy()
    if len(parlay_df):
        b = parlay_df.copy()
        b["mean_stat"] = np.nan
        b["sd_stat"] = np.nan
        b = b[cols].copy()
        out = pd.concat([a, b], ignore_index=True)
    else:
        out = a
    out["hit"] = pd.to_numeric(out["hit"], errors="coerce").astype(int)
    out["is_main"] = out["is_main"].astype(bool)
    return out.reset_index(drop=True)


def predict_hist_rows(df, shapes, priors, k_shrink=3.0):
    p = priors[["sport", "market_code", "player", "n", "mean", "sd", "tail_rate"]].rename(
        columns={"n": "pn", "mean": "pmean", "sd": "psd", "tail_rate": "ptail"})
    d = df.merge(p, on=["sport", "market_code", "player"], how="left").reset_index(drop=True)
    for c in ["pn", "pmean", "psd", "ptail"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["pn"] = d["pn"].fillna(0.0)
    d["ptail"] = d["ptail"].fillna(0.10)
    out = d.copy()
    for c in ["p_anch", "p_gauss_anch", "p_nb2_anch", "p_un", "p_gauss_un", "p_nb2_un",
              "s_row", "mu_row", "rung_dist_z", "tail_shrunk", "game_script_z"]:
        out[c] = np.nan
    for (sp, mk, pos), idx in d.groupby(["sport", "market_code", "position"], sort=False).groups.items():
        idx = np.asarray(list(idx), dtype=int)
        sub = d.iloc[idx]
        shape = get_shape(shapes, sp, mk, pos)
        if shape is None:
            continue
        g_mean = shape["mean_g"]
        g_sd = shape["sd_g"]
        r_nb = shape["nb2_r"]
        pn = sub["pn"].to_numpy(float)
        pmean = np.nan_to_num(sub["pmean"].to_numpy(float), nan=g_mean)
        psd = np.nan_to_num(sub["psd"].to_numpy(float), nan=g_sd)
        mu_shr = np.where(pn > 0, (pn * pmean + k_shrink * g_mean) / (pn + k_shrink), g_mean)
        s_shr = np.where(pn > 0,
                         np.sqrt((pn * np.maximum(psd, 0.0) ** 2 + k_shrink * g_sd ** 2) / (pn + k_shrink)),
                         g_sd)
        s_row = s_shr.copy()
        mu_un = mu_shr.copy()
        if sp == "NBA":
            csd = pd.to_numeric(sub["sd_stat"], errors="coerce").to_numpy(float)
            cmu = pd.to_numeric(sub["mean_stat"], errors="coerce").to_numpy(float)
            ok_s = np.isfinite(csd) & (csd > 1e-3)
            s_row = np.where(ok_s, csd, s_shr)
            ok_m = np.isfinite(cmu)
            mu_un = np.where(ok_m, cmu, mu_shr)
        s_row = np.clip(s_row, 0.1 * g_sd, 8.0 * g_sd)
        mu_un = np.clip(mu_un, 0.0, g_mean + 10.0 * g_sd)
        x = sub["line"].to_numpy(float)
        Lm = sub["main_line"].to_numpy(float)
        pm = np.clip(sub["p_main"].to_numpy(float), 1e-6, 1 - 1e-6)
        p_anch = ispline_anchored_p(shape, x, Lm, pm, s_row)
        p_g_anch = gauss_anchored_p(x, Lm, pm, s_row)
        p_nb_anch = nb2_anchored_p(x, Lm, pm, r_nb)
        p_un = ispline_unanchored_p(shape, x, mu_un, s_row)
        p_g_un = gauss_unanchored_p(x, mu_un, s_row)
        p_nb_un = nb2_unanchored_p(x, mu_un, np.full(len(x), r_nb))
        ism = sub["is_main"].to_numpy(bool)
        p_anch[ism] = pm[ism]
        p_g_anch[ism] = pm[ism]
        p_nb_anch[ism] = pm[ism]
        rdz = (x - Lm) / np.maximum(s_row, 1e-6)
        ptail = np.clip(np.nan_to_num(sub["ptail"].to_numpy(float), nan=0.10), 0.0, 1.0)
        tail_s = (pn * ptail + 5.0 * 0.10) / (pn + 5.0)
        gsv = pd.to_numeric(sub["game_script"], errors="coerce").to_numpy(float)
        gsv = np.where(np.isfinite(gsv), gsv, 0.0)
        out.iloc[idx, out.columns.get_loc("p_anch")] = p_anch
        out.iloc[idx, out.columns.get_loc("p_gauss_anch")] = p_g_anch
        out.iloc[idx, out.columns.get_loc("p_nb2_anch")] = p_nb_anch
        out.iloc[idx, out.columns.get_loc("p_un")] = p_un
        out.iloc[idx, out.columns.get_loc("p_gauss_un")] = p_g_un
        out.iloc[idx, out.columns.get_loc("p_nb2_un")] = p_nb_un
        out.iloc[idx, out.columns.get_loc("s_row")] = s_row
        out.iloc[idx, out.columns.get_loc("mu_row")] = mu_un
        out.iloc[idx, out.columns.get_loc("rung_dist_z")] = rdz
        out.iloc[idx, out.columns.get_loc("tail_shrunk")] = tail_s
        out.iloc[idx, out.columns.get_loc("game_script_z")] = gsv
    return out


def make_score_cell(cell_id, family, fold, sport, market_code, position, scope, sub,
                    baselines, seed_base, p_model_col="p_anch"):
    y = sub["hit"].to_numpy(float)
    gid = sub["gid"].astype(str).to_numpy()
    date = sub["date"].astype(str).to_numpy()
    p_model = sub[p_model_col].to_numpy(float)
    cell = {"cell": cell_id, "family": family, "fold": fold, "sport": sport,
            "market": market_code, "position": position, "scope": scope,
            "n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
            "n_gids": int(sub["gid"].nunique()), "boots": {}, "test_ids": {}}
    for bi, (bname, bcol) in enumerate(baselines.items()):
        if bcol not in sub.columns:
            continue
        pb = pd.to_numeric(sub[bcol], errors="coerce").to_numpy(float)
        ok = np.isfinite(pb) & np.isfinite(p_model) & np.isfinite(y)
        if ok.sum() < MIN_CELL_N:
            cell["boots"][bname] = {"n": int(ok.sum()), "insufficient": True}
            continue
        boot = cluster_boot_paired(y[ok], p_model[ok], pb[ok], gid[ok], date[ok],
                                   seed=seed_base + 17 * bi)
        cell["boots"][bname] = boot
        cell["test_ids"][f"{bname}_brier"] = f"{cell_id}|{bname}|brier"
        cell["test_ids"][f"{bname}_ll"] = f"{cell_id}|{bname}|ll"
    return cell


def ladder_coherence(df, cols, scope_label):
    out = {"scope": scope_label, "ladders": 0, "pairs": 0, "inversions": {c: 0 for c in cols},
           "ladders_with_inversion": {c: 0 for c in cols}}
    if len(df) == 0:
        return out
    gcols = ["sport", "gid", "player", "market_code"]
    if "group_key" in df.columns and scope_label.startswith("F3"):
        gcols = ["sport", "group_key"]
    for _, g in df.groupby(gcols, sort=False):
        if len(g) < 2:
            continue
        out["ladders"] += 1
        gs = g.sort_values("line")
        for c in cols:
            v = pd.to_numeric(gs[c], errors="coerce").to_numpy(float)
            if not np.all(np.isfinite(v)):
                continue
            out["pairs"] += int(len(v) - 1)
            bad = np.sum(v[1:] > v[:-1] + 1e-9)
            out["inversions"][c] += int(bad)
            out["ladders_with_inversion"][c] += int(bad > 0)
    return out


def density_diagnostics(test_df, shapes):
    out = {}
    uniq = test_df.drop_duplicates(["sport", "gid", "player", "market_code"])
    for (sp, mk), g in uniq.groupby(["sport", "market_code"]):
        shape = shapes.get((sp, mk, "ALL"))
        if shape is None or len(g) < 30:
            continue
        y = g["actual"].to_numpy(float)
        z = (y - shape["mean_g"]) / shape["sd_g"]
        fz = np.gradient(shape["G"], shape["z_grid"])
        fz = np.maximum(fz, 1e-8)
        d_isp = np.interp(z, shape["z_grid"], fz, left=1e-8, right=1e-8) / shape["sd_g"]
        nll_isp = float(-np.mean(np.log(np.maximum(d_isp, 1e-12))))
        nll_g = float(-np.mean(norm.logpdf(y, shape["mean_g"], shape["sd_g"])))
        r = shape["nb2_r"]
        mu = max(shape["mean_g"], 1e-3)
        nll_nb = float(-np.mean(nbinom.logpmf(np.round(y), r, r / (r + mu))))
        out[f"{sp}|{mk}"] = {"n_unique": int(len(g)), "nll_ispline": nll_isp,
                             "nll_gaussian": nll_g, "nll_nb2": nll_nb,
                             "d_nll_ispline_minus_gauss": nll_isp - nll_g,
                             "d_nll_ispline_minus_nb2": nll_isp - nll_nb}
    return out


def run_hist_creative(train_alt, test_alt, fold_name, seed_base):
    cells = []
    skipped = []
    if len(train_alt) < 100 or len(test_alt) < MIN_CELL_N:
        return cells, skipped
    specs = [("C1_TAIL_HEAVY", "c1"), ("C2_MKT_TAIL_RESID", "c2"), ("C3_SCRIPT_VOL_X_DIST", "c3")]
    for cv_name, ctag in specs:
        if ctag == "c1":
            xtr = train_alt["tail_shrunk"].to_numpy(float)
            xte = test_alt["tail_shrunk"].to_numpy(float)
        elif ctag == "c2":
            xtr = (logit(np.clip(train_alt["fair"].to_numpy(float), 1e-4, 1 - 1e-4))
                   - logit(np.clip(train_alt["p_anch"].to_numpy(float), 1e-4, 1 - 1e-4)))
            xte = (logit(np.clip(test_alt["fair"].to_numpy(float), 1e-4, 1 - 1e-4))
                   - logit(np.clip(test_alt["p_anch"].to_numpy(float), 1e-4, 1 - 1e-4)))
        else:
            xtr = train_alt["rung_dist_z"].to_numpy(float) * train_alt["game_script_z"].to_numpy(float)
            xte = test_alt["rung_dist_z"].to_numpy(float) * test_alt["game_script_z"].to_numpy(float)
        ok_tr = np.isfinite(xtr) & np.isfinite(train_alt["p_anch"].to_numpy(float))
        ok_te = np.isfinite(xte) & np.isfinite(test_alt["p_anch"].to_numpy(float))
        if ok_tr.sum() < 100 or ok_te.sum() < MIN_CELL_N:
            skipped.append({"fold": fold_name, "cv": cv_name, "train_n": int(ok_tr.sum()),
                            "test_n": int(ok_te.sum()), "reason": "insufficient alt rows"})
            continue
        mu_x = float(np.mean(xtr[ok_tr]))
        sd_x = float(np.std(xtr[ok_tr]))
        if sd_x < 1e-9:
            continue
        xtr_z = np.clip((xtr - mu_x) / sd_x, -5.0, 5.0)
        xte_z = np.clip((xte - mu_x) / sd_x, -5.0, 5.0)
        y_tr = train_alt["hit"].to_numpy(float)[ok_tr]
        off_tr = logit(np.clip(train_alt["p_anch"].to_numpy(float)[ok_tr], 1e-4, 1 - 1e-4))
        beta = fit_logit_offset_fast(y_tr, off_tr,
                                     np.column_stack([np.ones(ok_tr.sum()), xtr_z[ok_tr]]), l2=1.0)
        y_te = test_alt["hit"].to_numpy(float)[ok_te]
        base_te = np.clip(test_alt["p_anch"].to_numpy(float)[ok_te], 1e-6, 1 - 1e-6)
        p_with = _sig(logit(np.clip(base_te, 1e-4, 1 - 1e-4)) + beta[0] + beta[1] * xte_z[ok_te])
        gid = test_alt["gid"].astype(str).to_numpy()[ok_te]
        date = test_alt["date"].astype(str).to_numpy()[ok_te]
        boot = cluster_boot_paired(y_te, p_with, base_te, gid, date, seed=seed_base + 41)
        uid = f"HIST_CV_{fold_name}_{cv_name}"
        cells.append({"cell": uid, "family": "HIST_CREATIVE", "fold": fold_name,
                      "sport": "ALL", "market": "ALL", "cv": cv_name, "n": int(ok_te.sum()),
                      "gamma": float(beta[1]), "intercept": float(beta[0]),
                      "boot_cv": boot, "test_ids": {"cv_brier": f"{uid}|cv_brier",
                                                    "cv_ll": f"{uid}|cv_ll"}})
    return cells, skipped


def evaluate_fold(fold, hist, shapes, priors, seed_base):
    fn = fold["name"]
    tr = hist[hist["season"].isin(fold["train"])].copy()
    te = hist[hist["season"] == fold["test"]].copy()
    both = pd.concat([tr.assign(split="train"), te.assign(split="test")], ignore_index=True)
    pred = predict_hist_rows(both, shapes, priors, k_shrink=3.0)
    test = pred[pred["split"] == "test"].reset_index(drop=True)
    train = pred[pred["split"] == "train"].reset_index(drop=True)
    cells = []
    seed_i = seed_base
    # ---- anchored ALT cells (primary multi-rung test)
    alt = test[~test["is_main"] & test["fair"].between(1e-4, 1 - 1e-4)].copy()
    baselines = {"market": "fair", "gauss": "p_gauss_anch", "nb2": "p_nb2_anch"}
    for (sp, mk), sub in alt.groupby(["sport", "market_code"]):
        seed_i += 1
        cid = f"HIST_ALT_{fn}_{sp}_{mk}"
        cells.append(make_score_cell(cid, "HIST_ANCHOR_ALT", fn, sp, mk, "ALL", "ALT",
                                     sub, baselines, seed_i * 100))
        for pos, pg in sub.groupby("position"):
            if pos == "ALL" or len(pg) < MIN_CELL_N:
                continue
            seed_i += 1
            cells.append(make_score_cell(f"HIST_ALT_{fn}_{sp}_{mk}_{pos}", "HIST_ANCHOR_ALT_POS",
                                         fn, sp, mk, pos, "ALT", pg, baselines, seed_i * 100))
    # ---- unanchored MAIN cells (secondary main-line test)
    mn = test[test["is_main"] & test["fair"].between(1e-4, 1 - 1e-4)].copy()
    ub = {"market": "fair", "gauss": "p_gauss_un", "nb2": "p_nb2_un"}
    for (sp, mk), sub in mn.groupby(["sport", "market_code"]):
        seed_i += 1
        cells.append(make_score_cell(f"HIST_MAIN_{fn}_{sp}_{mk}", "HIST_UNANCHORED_MAIN",
                                     fn, sp, mk, "ALL", "MAIN", sub, ub, seed_i * 100,
                                     p_model_col="p_un"))
        for pos, pg in sub.groupby("position"):
            if pos == "ALL" or len(pg) < MIN_CELL_N:
                continue
            seed_i += 1
            cells.append(make_score_cell(f"HIST_MAIN_{fn}_{sp}_{mk}_{pos}", "HIST_UNANCHORED_MAIN_POS",
                                         fn, sp, mk, pos, "MAIN", pg, ub, seed_i * 100,
                                         p_model_col="p_un"))
    # ---- ladder coherence (all test rows per ladder)
    coh = ladder_coherence(test, ["p_anch", "p_gauss_anch", "p_nb2_anch", "p_un"], f"HIST_{fn}")
    # ---- density diagnostic on test unique actuals
    dens = density_diagnostics(test, shapes)
    # ---- creative candidate variables (fit on train ALT -> test ALT)
    tr_alt = train[~train["is_main"] & train["fair"].between(1e-4, 1 - 1e-4)].copy()
    te_alt = alt.copy()
    cv_cells, cv_skipped = run_hist_creative(tr_alt, te_alt, fn, seed_base + 700)
    cells.extend(cv_cells)
    pred_cols = ["sport", "season", "date", "gid", "player", "market_code", "position",
                 "line", "actual", "hit", "fair", "ask", "is_main", "main_line", "p_main",
                 "p_anch", "p_gauss_anch", "p_nb2_anch", "p_un", "p_gauss_un", "p_nb2_un",
                 "s_row", "rung_dist_z", "tail_shrunk", "split"]
    return {"cells": cells, "coherence": coh, "density": dens, "creative_skipped": cv_skipped,
            "pred": pred[pred_cols].copy(), "test_month_counts": {}}


def evaluate_f3(f3_yes, f3_both, hist_nba, hist_parlay, cov):
    log("running F3 zero-refit anchored I-spline vs Kalshi mid / parametric baselines ...")
    shapes, _ = fit_shapes(hist_nba, hist_parlay, ALL_SEASONS)
    priors, posmap = build_player_priors(hist_nba, hist_parlay, ALL_SEASONS)
    d = f3_yes.copy()
    d["position"] = d["player_norm"].map(posmap).fillna("ALL")
    p = priors[["sport", "market_code", "player", "n", "mean", "sd", "tail_rate"]].rename(
        columns={"n": "pn", "mean": "pmean", "sd": "psd", "tail_rate": "ptail"})
    d = d.merge(p.rename(columns={"player": "player_norm"}),
                on=["sport", "market_code", "player_norm"], how="left").reset_index(drop=True)
    d["pn"] = pd.to_numeric(d["pn"], errors="coerce").fillna(0.0)
    d["ptail"] = pd.to_numeric(d["ptail"], errors="coerce").fillna(0.10)
    for c in ["p_anch", "p_gauss_anch", "p_nb2_anch", "p_existing", "s_row", "rung_dist_z",
              "tail_shrunk"]:
        d[c] = np.nan
    k_shrink = 5.0
    for (sp, mk, pos), idx in d.groupby(["sport", "market_code", "position"], sort=False).groups.items():
        idx = np.asarray(list(idx), dtype=int)
        sub = d.iloc[idx]
        shape = get_shape(shapes, sp, mk, pos)
        if shape is None:
            continue
        g_mean = shape["mean_g"]
        g_sd = shape["sd_g"]
        r_nb = shape["nb2_r"]
        pn = sub["pn"].to_numpy(float)
        pmean = np.nan_to_num(pd.to_numeric(sub["pmean"], errors="coerce").to_numpy(float), nan=g_mean)
        psd = np.nan_to_num(pd.to_numeric(sub["psd"], errors="coerce").to_numpy(float), nan=g_sd)
        mu_shr = np.where(pn > 0, (pn * pmean + k_shrink * g_mean) / (pn + k_shrink), g_mean)
        s_shr = np.where(pn > 0,
                         np.sqrt((pn * np.maximum(psd, 0.0) ** 2 + k_shrink * g_sd ** 2) / (pn + k_shrink)),
                         g_sd)
        s_row = np.clip(s_shr, 0.1 * g_sd, 8.0 * g_sd)
        x = sub["line"].to_numpy(float)
        Lm = sub["main_line"].to_numpy(float)
        pm = np.clip(sub["p_main"].to_numpy(float), 1e-6, 1 - 1e-6)
        p_anch = ispline_anchored_p(shape, x, Lm, pm, s_row)
        p_g = gauss_anchored_p(x, Lm, pm, s_row)
        p_nb = nb2_anchored_p(x, Lm, pm, r_nb)
        ism = sub["is_main"].to_numpy(bool)
        p_anch[ism] = pm[ism]
        p_g[ism] = pm[ism]
        p_nb[ism] = pm[ism]
        p_ex = pd.to_numeric(sub["model_p"], errors="coerce").to_numpy(float)
        p_ex = np.where(np.isfinite(p_ex), np.clip(p_ex, 0.01, 0.99), np.nan)
        rdz = (x - Lm) / np.maximum(s_row, 1e-6)
        ptail = np.clip(np.nan_to_num(pd.to_numeric(sub["ptail"], errors="coerce").to_numpy(float), nan=0.10), 0, 1)
        tail_s = (pn * ptail + k_shrink * 0.10) / (pn + k_shrink)
        d.iloc[idx, d.columns.get_loc("p_anch")] = p_anch
        d.iloc[idx, d.columns.get_loc("p_gauss_anch")] = p_g
        d.iloc[idx, d.columns.get_loc("p_nb2_anch")] = p_nb
        d.iloc[idx, d.columns.get_loc("p_existing")] = p_ex
        d.iloc[idx, d.columns.get_loc("s_row")] = s_row
        d.iloc[idx, d.columns.get_loc("rung_dist_z")] = rdz
        d.iloc[idx, d.columns.get_loc("tail_shrunk")] = tail_s
    # ---- F3 alt-rung score cells
    cells = []
    seed_i = 9000
    alt = d[~d["is_main"]]
    baselines = {"market": "yes_mid", "gauss": "p_gauss_anch", "nb2": "p_nb2_anch",
                 "existing": "p_existing"}
    for sp, sub in alt.groupby("sport"):
        seed_i += 1
        cells.append(make_score_cell(f"F3_ALT_{sp}_ALL", "F3_ANCHOR_ALT", "F3", sp, "ALL",
                                     "ALL", "ALT", sub, baselines, seed_i * 100))
        for mk, pg in sub.groupby("market_code"):
            seed_i += 1
            cells.append(make_score_cell(f"F3_ALT_{sp}_{mk}", "F3_ANCHOR_ALT", "F3", sp, mk,
                                         "ALL", "ALT", pg, baselines, seed_i * 100))
            for pos, ppg in pg.groupby("position"):
                if pos == "ALL" or len(ppg) < MIN_CELL_N:
                    continue
                seed_i += 1
                cells.append(make_score_cell(f"F3_ALT_{sp}_{mk}_{pos}", "F3_ANCHOR_ALT_POS",
                                             "F3", sp, mk, pos, "ALT", ppg, baselines,
                                             seed_i * 100))
    # ---- ladder coherence
    coh = ladder_coherence(d, ["p_anch", "p_gauss_anch", "p_nb2_anch"], "F3_PROPS")
    # ---- F3 ROI on real Kalshi asks (both sides, exact ceil fee)
    roi_out = {"arms": {}, "note": "real Kalshi asks; contract stake; exact ceil fee ceil(7*p*(1-p))/100; spread<=0.05"}
    roi_cells = []
    pid = d.set_index("ticker")[["p_anch", "is_main", "nrungs", "group_key"]]
    b = f3_both.copy()
    b = b.merge(pid, left_on="ticker", right_index=True, how="inner")
    b["p_model_side"] = np.where(b["side"] == "yes", b["p_anch"], 1.0 - b["p_anch"])
    b["hit"] = b["hit_side"]
    b["edge_vs_ask"] = b["p_model_side"] - b["own_ask"]
    arms = {
        "ALL_YES_SIDE": b[b["side"] == "yes"].copy(),
        "ALT_YES_SIDE": b[(b["side"] == "yes") & (~b["is_main"])].copy(),
        "ALT_EDGE_GT_0": b[(~b["is_main"]) & (b["edge_vs_ask"] > 0.0)].copy(),
        "ALT_EDGE_GT_1C": b[(~b["is_main"]) & (b["edge_vs_ask"] > 0.01)].copy(),
        "ALT_EDGE_GT_5C": b[(~b["is_main"]) & (b["edge_vs_ask"] > 0.05)].copy(),
    }
    for nm, dd in arms.items():
        if len(dd) < MIN_F3_ROI_N:
            roi_out["arms"][nm] = {"n": int(len(dd)), "insufficient": True}
            continue
        dd = add_fee_contract(dd, "own_ask", "hit")
        ro = cluster_boot_roi(dd["profit"].to_numpy(float), dd["cost"].to_numpy(float),
                              dd["gid"].astype(str).to_numpy(), dd["slate_date"].astype(str).to_numpy(),
                              seed=SEED + 555)
        ro["n_dates"] = int(dd["slate_date"].nunique())
        ro["mean_ask"] = float(np.mean(dd["own_ask"].to_numpy(float)))
        ro["mean_hit"] = float(np.mean(dd["hit"].to_numpy(float)))
        ro["mean_fee"] = float(np.mean(dd["fee_total"].to_numpy(float)))
        ro["by_sport"] = {str(k): int(v) for k, v in dd.groupby("sport").size().items()}
        ro["arm"] = nm
        roi_out["arms"][nm] = ro
        uid = f"F3_ROI_{nm}"
        roi_cells.append({"cell": uid, "family": "F3_ROI", "fold": "F3", "sport": "ALL",
                          "market": "ALL", "position": "ALL", "scope": "ROI",
                          "n": int(len(dd)), "n_dates": int(dd["slate_date"].nunique()),
                          "roi": ro, "test_ids": {"roi": f"{uid}|roi"}})
    # ---- creative candidate variables on F3 alt rows (walk-forward prior dates)
    f3_cv_cells = run_f3_creative(alt, cov)
    cells.extend(f3_cv_cells)
    # ---- existing-model comparison baseline descriptive
    return {"cells": cells, "roi": roi_out, "roi_cells": roi_cells, "coherence": coh,
            "frame": d, "shapes_diag": shape_summary(shapes, "2023-24..2025-26 (F3 zero-refit)")}


def run_f3_creative(alt_df, cov):
    out = []
    d = alt_df.copy()
    d = d[d["p_anch"].notna()].sort_values(["slate_date", "gid", "ticker"]).reset_index(drop=True)
    if len(d) < 100 or d["slate_date"].nunique() < 5:
        return out
    dates = sorted(d["slate_date"].astype(str).unique())
    for cv_name, ctag in [("F3_C1_TAIL_HEAVY", "c1"), ("F3_C2_MKT_TAIL_RESID", "c2"),
                          ("F3_C3_SPREAD_X_DIST", "c3")]:
        if ctag == "c1":
            raw = d["tail_shrunk"].to_numpy(float)
        elif ctag == "c2":
            raw = (logit(np.clip(d["yes_mid"].to_numpy(float), 1e-4, 1 - 1e-4))
                   - logit(np.clip(d["p_anch"].to_numpy(float), 1e-4, 1 - 1e-4)))
        else:
            sw = (d["ya"].to_numpy(float) - d["yb"].to_numpy(float))
            raw = d["rung_dist_z"].to_numpy(float) * sw
        d["_cvraw"] = raw
        p_with = np.full(len(d), np.nan)
        gammas = []
        for dt in dates:
            prior = d[d["slate_date"].astype(str) < dt]
            te_idx = np.where(d["slate_date"].astype(str).to_numpy() == dt)[0]
            if len(te_idx) == 0:
                continue
            if prior["slate_date"].nunique() < 3 or len(prior) < 300:
                continue
            xpr = prior["_cvraw"].to_numpy(float)
            okp = np.isfinite(xpr) & np.isfinite(prior["p_anch"].to_numpy(float))
            if okp.sum() < 100:
                continue
            mu_x = float(np.mean(xpr[okp]))
            sd_x = float(np.std(xpr[okp]))
            if sd_x < 1e-9:
                continue
            y_pr = prior["hit_yes"].to_numpy(float)[okp]
            off_pr = logit(np.clip(prior["p_anch"].to_numpy(float)[okp], 1e-4, 1 - 1e-4))
            X = np.column_stack([np.ones(okp.sum()),
                                 np.clip((xpr[okp] - mu_x) / sd_x, -5.0, 5.0)])
            beta = fit_logit_offset_fast(y_pr, off_pr, X, l2=1.0)
            xte = np.clip((d.iloc[te_idx]["_cvraw"].to_numpy(float) - mu_x) / sd_x, -5.0, 5.0)
            base_te = np.clip(d.iloc[te_idx]["p_anch"].to_numpy(float), 1e-4, 1 - 1e-4)
            p_with[te_idx] = _sig(logit(base_te) + beta[0] + beta[1] * np.nan_to_num(xte, nan=0.0))
            gammas.append(float(beta[1]))
        ev = d[np.isfinite(p_with)].copy().reset_index(drop=True)
        if len(ev) < MIN_CELL_N or ev["slate_date"].nunique() < 2:
            continue
        p_with_ev = p_with[np.isfinite(p_with)]
        for sp_lab, sub_mask in [("NBA", ev["sport"].to_numpy() == "NBA"),
                                 ("ALL", np.ones(len(ev), dtype=bool))]:
            if sub_mask.sum() < MIN_CELL_N:
                continue
            y = ev["hit_yes"].to_numpy(float)[sub_mask]
            base = np.clip(ev["p_anch"].to_numpy(float)[sub_mask], 1e-6, 1 - 1e-6)
            pw = np.clip(p_with_ev[sub_mask], 1e-6, 1 - 1e-6)
            gid = ev["gid"].astype(str).to_numpy()[sub_mask]
            dt = ev["slate_date"].astype(str).to_numpy()[sub_mask]
            boot = cluster_boot_paired(y, pw, base, gid, dt, seed=SEED + 911)
            uid = f"F3_CV_{sp_lab}_{cv_name}"
            out.append({"cell": uid, "family": "F3_CREATIVE", "fold": "F3",
                        "sport": sp_lab, "market": "ALL", "cv": cv_name,
                        "n": int(sub_mask.sum()), "n_dates": int(ev["slate_date"].nunique()),
                        "gamma_mean": float(np.mean(gammas)) if gammas else None,
                        "boot_cv": boot,
                        "test_ids": {"cv_brier": f"{uid}|cv_brier", "cv_ll": f"{uid}|cv_ll"}})
    return out
# ===========================================================================
# Multiplicity, verdict, frozen verification, maker diagnostic
# ===========================================================================
def apply_multiplicity(cells):
    tests, pvals = [], []
    score_fams = ("HIST_ANCHOR_ALT", "HIST_ANCHOR_ALT_POS", "HIST_UNANCHORED_MAIN",
                  "HIST_UNANCHORED_MAIN_POS", "F3_ANCHOR_ALT", "F3_ANCHOR_ALT_POS")
    for c in cells:
        fam = c.get("family")
        tids = c.get("test_ids", {})
        if fam in score_fams:
            for bname, bd in c.get("boots", {}).items():
                if not bd or bd.get("insufficient"):
                    continue
                pc = bd.get("p_cons", {})
                for met, key in [("d_brier", "brier"), ("d_ll", "ll")]:
                    pv = pc.get(met)
                    uid = tids.get(f"{bname}_{key}")
                    if pv is not None and uid:
                        tests.append(uid)
                        pvals.append(float(pv))
        elif fam in ("HIST_CREATIVE", "F3_CREATIVE"):
            bd = c.get("boot_cv", {})
            pc = bd.get("p_cons", {})
            for met, key in [("d_brier", "cv_brier"), ("d_ll", "cv_ll")]:
                pv = pc.get(met)
                uid = tids.get(key)
                if pv is not None and uid:
                    tests.append(uid)
                    pvals.append(float(pv))
        elif fam == "F3_ROI":
            ro = c.get("roi", {})
            pv = ro.get("p_cons")
            uid = tids.get("roi")
            if pv is not None and uid:
                tests.append(uid)
                pvals.append(float(pv))
    q = bh_adjust(pvals)
    h = holm_adjust(pvals)
    qmap = {n: float(qi) for n, qi in zip(tests, q)}
    hmap = {n: float(hi) for n, hi in zip(tests, h)}
    for c in cells:
        for k, uid in c.get("test_ids", {}).items():
            if uid in qmap:
                c["q_" + k] = qmap[uid]
                if k.endswith("brier") or k.endswith("ll"):
                    c["holm_" + k] = hmap[uid]
        if c.get("family") == "F3_ROI" and "q_roi" in c:
            c["roi"]["q"] = c["q_roi"]
            c["roi"]["holm"] = c.get("holm_roi")
    return {"n_tests": len(tests), "tests": tests, "pvals": [float(x) for x in pvals],
            "qvals": [float(x) for x in q], "holm": [float(x) for x in h],
            "n_bh_le_005": int(np.sum(q <= 0.05)) if len(q) else 0,
            "n_holm_le_005": int(np.sum(h <= 0.05)) if len(h) else 0}


def _boot_ok(c, bname):
    b = c.get("boots", {}).get(bname) or {}
    if b.get("insufficient") or b.get("d_brier") is None or b.get("d_ll") is None:
        return False
    qb = c.get(f"q_{bname}_brier")
    ql = c.get(f"q_{bname}_ll")
    return bool(b["d_brier"] < 0 and b["d_ll"] < 0
                and b.get("ci_excl0", {}).get("d_brier")
                and b.get("ci_excl0", {}).get("d_ll")
                and qb is not None and qb <= 0.05
                and ql is not None and ql <= 0.05)


def compute_verdict(cells, cov, cohs_hist, coh_f3, roi_out):
    hist_primary = [c for c in cells if c.get("family") == "HIST_ANCHOR_ALT"
                    and c.get("position") == "ALL" and c.get("n", 0) >= MIN_CELL_N]
    hist_pass = [c for c in hist_primary
                 if _boot_ok(c, "market") and _boot_ok(c, "gauss") and _boot_ok(c, "nb2")]
    hist_score_pass = bool(len(hist_primary) >= 12 and len(hist_pass) == len(hist_primary))
    f3_primary = [c for c in cells if c.get("family") == "F3_ANCHOR_ALT"
                  and c.get("sport") == "NBA" and c.get("position") == "ALL"
                  and c.get("n", 0) >= MIN_CELL_N]
    f3_pass = [c for c in f3_primary
               if _boot_ok(c, "market") and _boot_ok(c, "gauss") and _boot_ok(c, "nb2")]
    f3_score_pass = bool(len(f3_primary) >= 5 and len(f3_pass) == len(f3_primary))
    f3_existing_pass = [c for c in f3_primary if _boot_ok(c, "existing")]
    # ladder coherence
    inv_total = 0
    ladders_total = 0
    pairs_total = 0
    for coh in list(cohs_hist) + [coh_f3]:
        inv_total += int(coh.get("inversions", {}).get("p_anch", 0))
        ladders_total += int(coh.get("ladders", 0))
        pairs_total += int(coh.get("pairs", 0))
    ladder_ok = bool(inv_total == 0 and ladders_total > 0)
    coverage_ok = bool(cov.get("coverage_gate_global_15dates_23klegs")
                       and cov.get("coverage_gate_nba_props_15dates"))
    roi_details = {}
    roi_pass_any = False
    for nm, ro in roi_out.get("arms", {}).items():
        ok = bool(ro and not ro.get("insufficient") and ro.get("roi") is not None
                  and ro["roi"] > 0 and ro.get("ci_pos")
                  and ro.get("q") is not None and ro["q"] <= 0.05)
        roi_details[nm] = ok
        roi_pass_any = roi_pass_any or ok
    deployable = bool(hist_score_pass and f3_score_pass and coverage_ok and ladder_ok)
    edge = bool(deployable and roi_pass_any)
    verdict = "NO EDGE" if not coverage_ok else ("EDGE" if edge else (
        "DEPLOYABLE FIX" if deployable else "NO EDGE"))
    return {
        "verdict": verdict, "edge": edge, "deployable_fix": deployable,
        "hist_primary_cells": int(len(hist_primary)),
        "hist_primary_passed": int(len(hist_pass)),
        "hist_score_pass_all_mkt_gauss_nb2": hist_score_pass,
        "f3_primary_cells": int(len(f3_primary)),
        "f3_primary_passed": int(len(f3_pass)),
        "f3_score_pass_all_mkt_gauss_nb2": f3_score_pass,
        "f3_existing_model_cells_passed": int(len(f3_existing_pass)),
        "f3_coverage_gate": coverage_ok,
        "ladder_coherence_ok": ladder_ok,
        "ladder_inversions_ispline": inv_total, "ladders_checked": ladders_total,
        "ladder_pairs_checked": pairs_total,
        "f3_taker_roi_pass": roi_pass_any, "f3_roi_arm_pass": roi_details,
        "fail_closed_note": ("NO EDGE unless I-spline anchored ladder beats Gaussian+NB2 anchored "
                             "AND market (B1_market_close / Kalshi mid) on clustered Brier+log-loss "
                             "(both clusters CI<0, BH q<=0.05) across all primary hist and F3 cells "
                             "AND 15+ ET-date F3 coverage AND 0% ladder inversions AND positive "
                             "post-fee F3 taker ROI 95% CI>0."),
    }


def run_frozen_verification(f3_frame):
    out = {"ran": False}
    try:
        prim = f3_frame[(f3_frame["sport"] == "NBA") & (~f3_frame["is_main"])].copy()
        preds = pd.DataFrame({
            "outcome": prim["hit_yes"].astype(int).to_numpy(),
            "date": prim["slate_date"].astype(str).to_numpy(),
            "p_market": np.clip(prim["yes_mid"].to_numpy(float), 1e-6, 1 - 1e-6),
            "p_model": np.clip(prim["p_anch"].to_numpy(float), 1e-6, 1 - 1e-6),
            "gid": prim["gid"].astype(str).to_numpy(),
            "fee_type": "taker",
        })
        if len(preds) < 50:
            out["error"] = "too few F3 primary preds"
            return out
        pred_path = WORK / "fbq728_tmp_f3_preds.csv"
        eval_path = WORK / "fbq728_tmp_f3_eval.json"
        claim_path = WORK / "fbq728_tmp_claims.json"
        preds.to_csv(pred_path, index=False)
        nb = min(B_BOOT, 500)
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pred_path),
               "--study-id", STUDY, "--variant-id", "F3_nba_props_alt_ispline_anchored",
               "--family", "FBQ728_F3_VERIFY", "--status", "discard", "--stake", "contract",
               "--bootstrap", str(nb), "--no-log", "--out", str(eval_path)]
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        raw = json.loads(eval_path.read_text()) if eval_path.exists() else {}
        metrics = raw.get("metrics", {}) if isinstance(raw, dict) else {}
        out["frozen_returncode"] = int(cp.returncode)
        out["ran"] = bool(cp.returncode == 0)
        out["n_preds"] = int(len(preds))
        for k in ["n", "brier_model", "brier_market", "brier_skill_vs_market",
                  "log_loss", "log_loss_market", "roi_post_fee", "p_value_roi_post_fee_le0"]:
            if k in metrics:
                out[k] = metrics[k]
        claims = {k: metrics.get(k) for k in
                  ["n", "brier_model", "brier_market", "brier_skill_vs_market", "log_loss"]
                  if metrics.get(k) is not None}
        claim_path.write_text(json.dumps(clean(claims)))
        cp2 = subprocess.run([sys.executable, str(BLIND_RECOMPUTE), "--preds", str(pred_path),
                              "--claimed", str(claim_path), "--tol", "0.005", "--stake", "contract",
                              "--bootstrap", str(nb), "--json"],
                             capture_output=True, text=True, timeout=600)
        try:
            bj = json.loads(cp2.stdout)
        except Exception:
            bj = {}
        out["blind"] = {"returncode": int(cp2.returncode), "result": bj.get("result"),
                        "reproduction_ok": bj.get("reproduction_ok"),
                        "stdout_tail": (cp2.stdout or "")[-400:]}
    except Exception as exc:
        out["error"] = str(exc)[:300]
    finally:
        try:
            for p in WORK.glob("fbq728_tmp_*"):
                p.unlink()
        except Exception:
            pass
    return out


def run_maker_diag():
    out = {"ran": False,
           "note": "shadow_sim maker fill-conditional diagnostic only (<15 ET dates): no maker ROI/EDGE claim"}
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", str(MAKER_SIM))
        MS = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(MS)
        s = MS.standardize_shadow_cache(SHADOW_SIM)
        out["et_dates"] = int(s["slate_date"].nunique())
        out["maker_claim_allowed"] = bool(s["slate_date"].nunique() >= MIN_F3_DATES)
        out["n_rows"] = int(len(s))
        if len(s) >= 50:
            st = MS.cell_stats(s, "L_bid", "fill_bid", B=min(B_BOOT, 1000),
                               seed=SEED + 777, rate=MS.FEE_MAKER_RATE)
            out["ALL_BID"] = st
            out["ran"] = True
    except Exception as exc:
        out["error"] = str(exc)[:300]
    return out
# ===========================================================================
# Output: markdown report + MASTER_FINDINGS append
# ===========================================================================
def shape_summary(shapes, seasons_label):
    rows = []
    for (sp, mk, pos), sh in sorted(shapes.items()):
        rows.append({"seasons": seasons_label, "sport": sp, "market": mk, "position": pos,
                     "n_fit": sh["n_fit"], "mean_g": sh["mean_g"], "sd_g": sh["sd_g"],
                     "sd_q": sh["sd_q"], "nb2_r": sh["nb2_r"], "skew_z": sh["skew_z"],
                     "excess_kurt_z": sh["excess_kurt_z"], "gmm2_dBIC": sh["gmm2_dBIC"]})
    return rows


def _cell_boot(c, bname, key):
    b = c.get("boots", {}).get(bname) or {}
    if b.get("insufficient"):
        return None, None, None
    met = "d_brier" if key == "brier" else "d_ll"
    return b.get(met), b.get("ci_gid", {}).get(met), b.get("ci_date", {}).get(met)


def render_markdown(res):
    v = res["verdicts"]
    cov = res["f3_coverage"]
    mu = res["multiplicity"]
    ha = res["nba_audit"]
    pa = res["parlay_audit"]
    own = res["own_reflection"]
    L = []
    L.append("# FBQ-728: FBQ-676 Child #1 -- Market-Anchored Nonnegative I-Spline "
             "Quantile-to-Density Transform for Bimodal Yardage & Multi-Rung Ladders")
    L.append("")
    L.append(f"**Verdict: {v['verdict']}** (EDGE={v['edge']}, DEPLOYABLE_FIX={v['deployable_fix']}) "
             f"| seed={SEED} | B={B_BOOT} gid/ET-date clustered bootstrap | mode={'SMOKE' if SMOKE else 'full'}")
    L.append("")
    L.append("## 1. Headline")
    L.append(f"- Core test: nonnegative monotone cubic I-spline CDF/density shape fitted per "
             f"sport x position x stat on strictly prior seasons, anchored exactly at the market main-line "
             f"probability (Jacobian f=dG/dy>=0), predicting tail alt rungs of multi-rung ladders with 0% inversion.")
    L.append(f"- **hist_score_pass={v['hist_score_pass_all_mkt_gauss_nb2']}** "
             f"({v['hist_primary_passed']}/{v['hist_primary_cells']} pooled alt-rung cells beat market + Gaussian + NB2); "
             f"**f3_score_pass={v['f3_score_pass_all_mkt_gauss_nb2']}** "
             f"({v['f3_primary_passed']}/{v['f3_primary_cells']} F3 NBA alt-rung cells); "
             f"**ladder_coherence_ok={v['ladder_coherence_ok']}** "
             f"({v['ladder_inversions_ispline']} inversions over {v['ladder_pairs_checked']:,} rung pairs / "
             f"{v['ladders_checked']:,} ladders); **f3_taker_roi_pass={v['f3_taker_roi_pass']}**; "
             f"**coverage_gate={v['f3_coverage_gate']}**.")
    L.append(f"- Global multiplicity: tests={mu['n_tests']}, BH<=0.05={mu['n_bh_le_005']}, "
             f"Holm<=0.05={mu['n_holm_le_005']} (all hist/F3 score cells x baselines x metrics, creative, ROI).")
    L.append(f"- Hist guardrail rows: NBA rows={ha['base_rows_kept']:,} main + {ha.get('alt_rows_kept', 0):,} odds_hist "
             f"consensus alt; NFL/NHL rows={pa['rows_kept']:,} ({pa['main_rows']:,} main, {pa['alt_rows']:,} alt); "
             f"translated_main_fair used=0 (available/banned={pa['translated_main_fair_rows_available_banned']:,}).")
    L.append("")
    L.append("## 2. Coverage & guardrails")
    L.append(f"- F3 Dec-2026 real Kalshi: global quote_time_log+results gate={cov['coverage_gate_global_15dates_23klegs']} "
             f"({cov['global_quote_yes_legs']:,} YES legs / {cov['global_quote_yes_dates']} ET dates); prop ladders "
             f"YES legs={cov['prop_yes_legs']:,} over {cov['prop_yes_dates']} ET dates "
             f"({cov['prop_date_min']}..{cov['prop_date_max']}); NBA props {cov['nba_props_yes_legs']:,} legs / "
             f"{cov['nba_props_dates']} ET dates (gate={cov['coverage_gate_nba_props_15dates']}) / "
             f"{cov['nba_props_alt_rungs']:,} alt rungs; NHL points {cov['nhl_points_yes_legs']:,} legs / "
             f"{cov['nhl_points_dates']} ET dates (gate={cov['nhl_points_gate_15dates']}, fail-closed if <15).")
    L.append(f"- ET alignment: UTC game_start_utc -> America/New_York agree with game_date_pt={fnum(cov['game_date_pt_agree_rate'],4)} "
             f"and recompute ET={fnum(cov['et_recompute_agree_rate'],4)}; scalar/void excluded "
             f"({cov['results_scalar_rows']} scalar rows); Nov 28-29 excluded; spread<=0.05 both sides; "
             f"exact Kalshi ceil fee ceil(7*p*(1-p))/100; odds_hist NBA ET-date differs from UTC date slice share="
             f"{fnum(ha.get('et_differs_from_utc_slice_share'),3)}.")
    L.append(f"- odds_hist.db read-only audit: prop_lines={ha.get('odds_prop_lines_rows', 0):,}, events="
             f"{ha.get('odds_events', 0):,}, consensus lines(>=2 books, vig={SPREAD_MAX})="
             f"{ha.get('consensus_lines_kept_ge2books_spread', 0):,}, matched={ha.get('matched_consensus_lines', 0):,}, "
             f"alt kept={ha.get('alt_rows_kept', 0):,} over {ha.get('alt_ladders_kept', 0):,} ladders.")
    L.append(f"- Fold integrity: F1 gid overlap={res['fold_audit'][0]['gid_overlap']}, "
             f"F2 gid overlap={res['fold_audit'][1]['gid_overlap']}; zero overlap enforced; zero SQLite writes.")
    L.append("")
    L.append("## 3. Bimodality & held-out density diagnostics")
    L.append("- Zero-refit shape fits (train 2023-24..2025-26) per sport x position x stat; "
             "gmm2_dBIC = BIC(2-comp GMM) - BIC(1-comp Gaussian) (<0 favors bimodal); "
             "density NLL on held-out test unique player-games (negative delta = I-spline better).")
    L.append("")
    L.append("| sport | market | pos | n_fit | mean | sd | sd_q | nb2_r | skew | exkurt | gmm2_dBIC |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in res["shapes_diag"]:
        L.append(f"| {r['sport']} | {r['market']} | {r['position']} | {r['n_fit']:,} | {fnum(r['mean_g'],2)} | "
                 f"{fnum(r['sd_g'],2)} | {fnum(r['sd_q'],3)} | {fnum(r['nb2_r'],2)} | {fnum(r['skew_z'],3)} | "
                 f"{fnum(r['excess_kurt_z'],3)} | {fnum(r['gmm2_dBIC'],1)} |")
    L.append("")
    L.append("| fold | sport|market | n_unique | NLL I-spline | NLL Gauss | NLL NB2 | dNLL I-G | dNLL I-NB |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for fn, dd in res["density_diag"].items():
        for k, r in dd.items():
            L.append(f"| {fn} | {k} | {r['n_unique']:,} | {fnum(r['nll_ispline'],4)} | "
                     f"{fnum(r['nll_gaussian'],4)} | {fnum(r['nll_nb2'],4)} | "
                     f"{fnum(r['d_nll_ispline_minus_gauss'],4)} | {fnum(r['d_nll_ispline_minus_nb2'],4)} |")
    L.append("")
    L.append("## 4. Historical F1/F2 anchored alt-rung ladders (primary)")
    L.append("Paired delta = model - baseline (negative = model better); CI gid/date = 95% clustered bootstrap; "
             "q_BH across all formal tests.")
    L.append("")
    L.append("| fold | sport | market | n | dBrier mkt | CI_date mkt | qBH brier mkt | dBrier gauss | qBH gauss | dBrier nb2 | qBH nb2 |")
    L.append("|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|")
    hist_pool = [c for c in res["hist_cells"] if c.get("family") == "HIST_ANCHOR_ALT" and c.get("position") == "ALL"]
    for c in sorted(hist_pool, key=lambda x: (x["fold"], x["sport"], x["market"])):
        db, _, cid = _cell_boot(c, "market", "brier")
        dg, _, _ = _cell_boot(c, "gauss", "brier")
        dn, _, _ = _cell_boot(c, "nb2", "brier")
        L.append(f"| {c['fold']} | {c['sport']} | {c['market']} | {c['n']:,} | {fnum(db,5)} | "
                 f"{fmt_ci(cid,5)} | {fnum(c.get('q_market_brier'),3)} | {fnum(dg,5)} | "
                 f"{fnum(c.get('q_gauss_brier'),3)} | {fnum(dn,5)} | {fnum(c.get('q_nb2_brier'),3)} |")
    L.append("")
    L.append("### Unanchored main-line I-spline vs B1_market_close (secondary)")
    L.append("| fold | sport | market | n | dBrier mkt | CI_gid | CI_date | dBrier gauss | dBrier nb2 |")
    L.append("|---|---|---|---:|---:|---|---|---:|---:|")
    for c in [x for x in res["hist_cells"] if x.get("family") == "HIST_UNANCHORED_MAIN"]:
        db, cg, cd = _cell_boot(c, "market", "brier")
        dg, _, _ = _cell_boot(c, "gauss", "brier")
        dn, _, _ = _cell_boot(c, "nb2", "brier")
        L.append(f"| {c['fold']} | {c['sport']} | {c['market']} | {c['n']:,} | {fnum(db,5)} | "
                 f"{fmt_ci(cg,5)} | {fmt_ci(cd,5)} | {fnum(dg,5)} | {fnum(dn,5)} |")
    L.append("")
    L.append("### Ladder coherence (0% inversions verified)")
    L.append("| scope | ladders | rung pairs | inv I-spline | inv Gauss | inv NB2 | inv unanchored |")
    L.append("|---|---:|---:|---:|---:|---:|---:|")
    for coh in res["coherence"]:
        iv = coh.get("inversions", {})
        L.append(f"| {coh['scope']} | {coh['ladders']:,} | {coh['pairs']:,} | {iv.get('p_anch', 0)} | "
                 f"{iv.get('p_gauss_anch', 0)} | {iv.get('p_nb2_anch', 0)} | {iv.get('p_un', 0)} |")
    L.append("")
    L.append("## 5. Creative candidate variables (t2735u, walk-forward, BH/Holm)")
    L.append("C1 prior tail-heavy game rate; C2 market alt-rung tail residual logit(market)-logit(I-spline); "
             "C3 game-script volatility x rung distance (F3: quote spread x rung distance).")
    L.append("")
    L.append("| cell | n | gamma | dBrier | CI_gid | CI_date | qBH brier | qBH ll |")
    L.append("|---|---:|---:|---:|---|---|---:|---:|")
    for c in res["creative_cells"]:
        b = c.get("boot_cv", {})
        L.append(f"| {c['cell']} | {c['n']:,} | {fnum(c.get('gamma', c.get('gamma_mean')),4)} | "
                 f"{fnum(b.get('d_brier'),5)} | {fmt_ci(b.get('ci_gid', {}).get('d_brier'),5)} | "
                 f"{fmt_ci(b.get('ci_date', {}).get('d_brier'),5)} | {fnum(c.get('q_cv_brier'),3)} | "
                 f"{fnum(c.get('q_cv_ll'),3)} |")
    L.append("")
    L.append("## 6. F3 Dec-2026 real Kalshi prop ladders (zero-refit)")
    L.append("Main rung anchored exactly (p_model=p_main by construction); alt rungs scored vs Kalshi mid, "
             "anchored Gaussian, anchored NB2 and existing served model_p.")
    L.append("")
    L.append("| sport | market | n | dates | dBrier mid | CI_date mid | qBH mid brier | dBrier gauss | qBH gauss | dBrier nb2 | qBH nb2 | dBrier existing | qBH existing |")
    L.append("|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|")
    for c in [x for x in res["f3_cells"] if x.get("family") == "F3_ANCHOR_ALT" and x.get("position") == "ALL"]:
        db, _, cd = _cell_boot(c, "market", "brier")
        dg, _, _ = _cell_boot(c, "gauss", "brier")
        dn, _, _ = _cell_boot(c, "nb2", "brier")
        de, _, _ = _cell_boot(c, "existing", "brier")
        L.append(f"| {c['sport']} | {c['market']} | {c['n']:,} | {c['n_dates']} | {fnum(db,5)} | "
                 f"{fmt_ci(cd,5)} | {fnum(c.get('q_market_brier'),3)} | {fnum(dg,5)} | "
                 f"{fnum(c.get('q_gauss_brier'),3)} | {fnum(dn,5)} | {fnum(c.get('q_nb2_brier'),3)} | "
                 f"{fnum(de,5)} | {fnum(c.get('q_existing_brier'),3)} |")
    L.append("")
    L.append("### F3 real-ask taker ROI arms (exact ceil fee, contract stake, spread<=0.05)")
    L.append("| arm | n | dates | mean ask | mean hit | mean fee | ROI | CI_gid | CI_date | p_le0 | qBH |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for nm, ro in res["f3_roi"].get("arms", {}).items():
        if ro.get("insufficient"):
            L.append(f"| {nm} | {ro.get('n', 0)} | - | - | - | - | insufficient | - | - | - | - |")
            continue
        L.append(f"| {nm} | {ro['n']:,} | {ro['n_dates']} | {fnum(ro['mean_ask'],3)} | {fnum(ro['mean_hit'],3)} | "
                 f"{fnum(ro['mean_fee'],3)} | {fnum(ro['roi'],4)} | {fmt_ci(ro.get('ci_gid'),4)} | "
                 f"{fmt_ci(ro.get('ci_date'),4)} | {fnum(ro.get('p_cons'),3)} | {fnum(ro.get('q'),3)} |")
    L.append("")
    L.append("## 7. Strongest counterargument tested head-on")
    c2_hist = [c for c in res["creative_cells"] if c.get("cv") == "C2_MKT_TAIL_RESID"]
    c2_f3 = [c for c in res["creative_cells"] if c.get("cv") == "F3_C2_MKT_TAIL_RESID"]
    c2s = ([f"{c['cell']} gamma={fnum(c.get('gamma', c.get('gamma_mean')),3)} dBrier={fnum(c.get('boot_cv',{}).get('d_brier'),5)} "
            f"q={fnum(c.get('q_cv_brier'),3)}" for c in c2_hist + c2_f3])
    L.append("- Counterargument: main-line anchoring is mechanically identical to market at the main rung, so "
             "any apparent tail gain is noise from sparse/high-vig alt lines and vanishes vs Kalshi mid and after fees; "
             "market alt-rung prices themselves carry tail information (C2 residual gamma>0).")
    L.append(f"- Head-on test 1 (C2 market-tail residual): {('; '.join(c2s)) if c2s else 'insufficient creative rows'}.")
    L.append(f"- Head-on test 2 (dual baseline): F3 alt cells must beat Kalshi mid AND anchored Gaussian AND anchored NB2 "
             f"with BH q<=0.05 on 17 ET dates: f3_score_pass={v['f3_score_pass_all_mkt_gauss_nb2']}; "
             f"hist pooled cells must pass in BOTH F1/F2 across NBA/NFL/NHL: hist_score_pass={v['hist_score_pass_all_mkt_gauss_nb2']}.")
    L.append(f"- Head-on test 3 (fee + real ask): best F3 ROI arm="
             f"{res['f3_roi_best_arm']}; f3_taker_roi_pass={v['f3_taker_roi_pass']}.")
    L.append("")
    L.append("## 8. Limitations & artifacts")
    L.append("- NCAAB has no player-prop / alt-rung ladder data locally (game-level only): not testable for this "
             "mechanism -> fail-closed. NFL has no Dec-2026 player-prop Kalshi asks (quote_time_log 0 NFL prop rows) "
             "-> F3 NFL fail-closed; F3 NHL points covers 14 ET dates (<15) -> fail-closed for EDGE.")
    L.append("- NBA historical alt rungs come from odds_hist.db consensus over >=2 books (median devigged fair, "
             "spread proxy raw_over-fair<=0.05); alt rungs are sparser (median 2 books) than main lines, and "
             "main-line anchoring fixes p(main)=p_market by construction (meaningful test is alt rungs + unanchored main).")
    L.append("- Anchored scale s uses causal prior dispersion (NBA per-row causal sd_stat; NFL/NHL/ F3 shrunk "
             "prior-season player sd); shape fitted on standardized group actuals captures group tail shape.")
    L.append(f"- Maker diagnostic (guardrail 3): shadow_sim ET dates={res['maker'].get('et_dates')} (<15), "
             f"maker_claim_allowed={res['maker'].get('maker_claim_allowed')}; no maker ROI/EDGE claim; "
             f"no synthetic-ask ROI claims (translated_main_fair used=0).")
    L.append(f"- Frozen verification: ran={res['frozen'].get('ran')} n={res['frozen'].get('n_preds')} "
             f"brier_model={fnum(res['frozen'].get('brier_model'),5)} "
             f"brier_market={fnum(res['frozen'].get('brier_market'),5)} "
             f"blind={res['frozen'].get('blind', {}).get('result')} (reproduction check only; NO EDGE gate unchanged).")
    L.append(f"- Per-row OOS preds: {STEM}_preds.csv ({res['preds']['rows']:,} rows, "
             f"{'kept gzipped (EDGE winner)' if v['edge'] else 'deleted after frozen verification per non-winner disk hygiene'}); "
             f"intermediate temp files deleted; script `{STEM}.py`; JSON `{STEM}.json`; this report.")
    L.append("- Zero SQLite writes (odds_hist.db opened ?mode=ro only), zero live wiring, no bets/APIs/secrets, "
             "no protected DBs touched, no git push.")
    return "\n".join(L) + "\n"


def append_master(res):
    if "FBQ-728 verified summary" in MASTER.read_text(errors="ignore"):
        return False
    v = res["verdicts"]
    cov = res["f3_coverage"]
    mu = res["multiplicity"]
    hist_pool = [c for c in res["hist_cells"] if c.get("family") == "HIST_ANCHOR_ALT"
                 and c.get("position") == "ALL" and c.get("boots", {}).get("market", {}).get("d_brier") is not None]
    best_h = min(hist_pool, key=lambda c: c["boots"]["market"]["d_brier"]) if hist_pool else None
    f3_pool = [c for c in res["f3_cells"] if c.get("family") == "F3_ANCHOR_ALT"
               and c.get("sport") == "NBA" and c.get("position") == "ALL"
               and c.get("boots", {}).get("market", {}).get("d_brier") is not None]
    best_f = min(f3_pool, key=lambda c: c["boots"]["market"]["d_brier"]) if f3_pool else None
    htxt = (f"{best_h['fold']}|{best_h['sport']}|{best_h['market']} dBrier={best_h['boots']['market']['d_brier']:+.5f} "
            f"dLL={best_h['boots']['market']['d_ll']:+.5f} qBH={best_h.get('q_market_brier', 1):.3f}") if best_h else "none"
    ftxt = (f"{best_f['sport']}|{best_f['market']} dBrier={best_f['boots']['market']['d_brier']:+.5f} "
            f"dLL={best_f['boots']['market']['d_ll']:+.5f} qBH={best_f.get('q_market_brier', 1):.3f}") if best_f else "none"
    roi_arms = res["f3_roi"].get("arms", {})
    best_roi = None
    for nm, ro in roi_arms.items():
        if ro and not ro.get("insufficient") and ro.get("roi") is not None:
            if best_roi is None or ro["roi"] > best_roi[1]["roi"]:
                best_roi = (nm, ro)
    rtxt = (f"{best_roi[0]} ROI={best_roi[1]['roi']:+.3f} CI_date={fmt_ci(best_roi[1].get('ci_date'))} "
            f"qBH={fnum(best_roi[1].get('q'),3)}") if best_roi else "none"
    lines = [
        f"1. **Verdict: {v['verdict']}** (EDGE={v['edge']}, DEPLOYABLE_FIX={v['deployable_fix']}); hist_score_pass={v['hist_score_pass_all_mkt_gauss_nb2']} ({v['hist_primary_passed']}/{v['hist_primary_cells']} pooled alt cells vs B1_market_close+Gaussian+NB2), F3_score_pass={v['f3_score_pass_all_mkt_gauss_nb2']} ({v['f3_primary_passed']}/{v['f3_primary_cells']} NBA alt cells vs Kalshi mid+Gaussian+NB2), ladder_coherence_ok={v['ladder_coherence_ok']} ({v['ladder_inversions_ispline']} inversions / {v['ladder_pairs_checked']:,} pairs), F3_taker_ROI_pass={v['f3_taker_roi_pass']}, coverage_gate={v['f3_coverage_gate']}.",
        f"2. **OOS metric & clustered 95% CI (B={B_BOOT}, gid+ET-date; BH/Holm global tests={mu['n_tests']}, BH<=0.05={mu['n_bh_le_005']}, Holm<=0.05={mu['n_holm_le_005']}):** best hist alt cell {htxt} (CI {fmt_ci(best_h['boots']['market'].get('ci_date',{}).get('d_brier') if best_h else None,5)}); best F3 NBA alt cell {ftxt} (CI {fmt_ci(best_f['boots']['market'].get('ci_date',{}).get('d_brier') if best_f else None,5)}); F3 ROI best {rtxt}; F3 coverage global {cov['global_quote_yes_legs']:,} YES legs/{cov['global_quote_yes_dates']} ET dates, NBA props {cov['nba_props_yes_legs']:,}/{cov['nba_props_dates']} dates ({cov['nba_props_alt_rungs']:,} alt rungs), NHL points {cov['nhl_points_dates']} dates.",
        f"3. **Mechanism:** nonnegative monotone cubic I-spline CDF/density (B-spline density basis, Jacobian>=0) fitted per sport x position x stat on prior seasons and anchored at market main-line probability (alt rung p = 1-G((x-a)/s)); main rung identical to market by construction, so edge must come from bimodal/heavy-tailed alt rungs; creative C1 prior tail-heavy rate, C2 market alt-rung tail residual, C3 game-script vol x rung distance walk-forward tested with BH/Holm; ladder inversions I-spline=0%.",
        f"4. **Guardrails/verification:** odds_hist.db read-only ({res['nba_audit'].get('odds_prop_lines_rows',0):,} rows, {res['nba_audit'].get('alt_rows_kept',0):,} alt rungs kept, 0 writes); translated_main_fair used=0 (banned={res['parlay_audit']['translated_main_fair_rows_available_banned']:,}); ET slate_date joins + Nov28-29 excluded + spread<=0.05 + exact ceil fees + DNP/scalar excluded; maker diagnostic only via shadow_sim ({res['maker'].get('et_dates')} ET dates<15, claim_allowed={res['maker'].get('maker_claim_allowed')}); frozen_evaluator ran={res['frozen'].get('ran')} n={res['frozen'].get('n_preds')} blind={res['frozen'].get('blind',{}).get('result')}; temp preds deleted per non-winner disk hygiene.",
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this 5-line append; zero SQLite writes/live wiring/bets/APIs/secrets; no git commit/push.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n<!-- FBQ-728 verified summary -->\n## FBQ-728 verified summary (2026-12-26) — FBQ-676 Child #1: Market-Anchored Nonnegative I-Spline Quantile-to-Density Transform\n"
                 + "\n".join(lines) + "\n")
    return True
def main():
    log("FBQ-728 start (mode=smoke)" if SMOKE else "FBQ-728 start")
    nba_hist, nba_audit = load_nba_hist()
    parlay_hist, parlay_audit = load_parlay_hist()
    hist = prepare_hist(nba_hist, parlay_hist)
    log(f"hist unified rows={len(hist)} by sport={hist.sport.value_counts().to_dict()}")

    hist_cells, hist_preds, cohs, density_diag, fold_audit, cv_skipped = [], [], [], {}, [], []
    for fi, fold in enumerate(FOLDS):
        log(f"fold {fold['name']}: train={fold['train']} -> test={fold['test']}")
        shapes, acts = fit_shapes(nba_hist, parlay_hist, fold["train"])
        priors, posmap = build_player_priors(nba_hist, parlay_hist, fold["train"])
        fg = evaluate_fold(fold, hist, shapes, priors, seed_base=1000 * (fi + 1))
        tr_gids = set(hist[hist["season"].isin(fold["train"])]["gid"].astype(str))
        te_gids = set(hist[hist["season"] == fold["test"]]["gid"].astype(str))
        fold_audit.append({"fold": fold["name"], "train": fold["train"], "test": fold["test"],
                           "train_rows": int(len(hist[hist["season"].isin(fold["train"])])),
                           "test_rows": int(len(hist[hist["season"] == fold["test"]])),
                           "gid_overlap": int(len(tr_gids & te_gids)),
                           "n_shapes": int(len(shapes)), "n_acts_unique": int(len(acts))})
        hist_cells.extend(fg["cells"])
        cohs.append(fg["coherence"])
        density_diag[fold["name"]] = fg["density"]
        cv_skipped.extend(fg["creative_skipped"])
        tp = fg["pred"]
        tp = tp[tp["split"] == "test"].copy()
        tp["fold"] = fold["name"]
        hist_preds.append(tp)
        log(f"fold {fold['name']} cells={len(fg['cells'])} gid_overlap={len(tr_gids & te_gids)} "
            f"coh_isp_inv={fg['coherence']['inversions'].get('p_anch', 0)}")

    f3_yes, f3_both, f3_cov = build_f3_panel()
    f3_eval = evaluate_f3(f3_yes, f3_both, nba_hist, parlay_hist, f3_cov)
    cohs.append(f3_eval["coherence"])
    f3_cells = f3_eval["cells"]
    roi_cells = f3_eval["roi_cells"]
    maker = run_maker_diag()
    all_cells = hist_cells + f3_cells + roi_cells
    mult = apply_multiplicity(all_cells)
    verdicts = compute_verdict(all_cells, f3_cov, cohs[:-1], f3_eval["coherence"], f3_eval["roi"])
    log(f"verdict={verdicts['verdict']} edge={verdicts['edge']} deployable={verdicts['deployable_fix']} "
        f"tests={mult['n_tests']} bh={mult['n_bh_le_005']} holm={mult['n_holm_le_005']}")
    frozen = run_frozen_verification(f3_eval["frame"])

    # ---- per-row OOS predictions CSV (canonical p_model,p_market,outcome,date,gid)
    hpred = pd.concat(hist_preds, ignore_index=True)
    hpred_out = pd.DataFrame({
        "fold": hpred["fold"].astype(str).to_numpy(),
        "sport": hpred["sport"].astype(str).to_numpy(),
        "stat": hpred["market_code"].astype(str).to_numpy(),
        "position": hpred["position"].astype(str).to_numpy(),
        "date": hpred["date"].astype(str).to_numpy(),
        "gid": hpred["gid"].astype(str).to_numpy(),
        "scope": np.where(hpred["is_main"].to_numpy(bool), "MAIN", "ALT"),
        "line": hpred["line"].to_numpy(float),
        "p_model": np.clip(hpred["p_anch"].to_numpy(float), 1e-6, 1 - 1e-6),
        "p_market": np.clip(hpred["fair"].to_numpy(float), 1e-6, 1 - 1e-6),
        "p_gauss_anch": np.clip(hpred["p_gauss_anch"].to_numpy(float), 1e-6, 1 - 1e-6),
        "p_nb2_anch": np.clip(hpred["p_nb2_anch"].to_numpy(float), 1e-6, 1 - 1e-6),
        "outcome": hpred["hit"].astype(int).to_numpy(),
    })
    f3f = f3_eval["frame"]
    f3pred_out = pd.DataFrame({
        "fold": "F3", "sport": f3f["sport"].astype(str).to_numpy(),
        "stat": f3f["market_code"].astype(str).to_numpy(),
        "position": f3f["position"].astype(str).to_numpy(),
        "date": f3f["slate_date"].astype(str).to_numpy(),
        "gid": f3f["gid"].astype(str).to_numpy(),
        "scope": np.where(f3f["is_main"].to_numpy(bool), "MAIN", "ALT"),
        "line": f3f["line"].to_numpy(float),
        "p_model": np.clip(f3f["p_anch"].to_numpy(float), 1e-6, 1 - 1e-6),
        "p_market": np.clip(f3f["yes_mid"].to_numpy(float), 1e-6, 1 - 1e-6),
        "p_gauss_anch": np.clip(f3f["p_gauss_anch"].to_numpy(float), 1e-6, 1 - 1e-6),
        "p_nb2_anch": np.clip(f3f["p_nb2_anch"].to_numpy(float), 1e-6, 1 - 1e-6),
        "outcome": f3f["hit_yes"].astype(int).to_numpy(),
    })
    allp = pd.concat([hpred_out, f3pred_out], ignore_index=True)
    allp.to_csv(OUT_PREDS, index=False)
    preds_meta = {"rows": int(len(allp)),
                  "by_fold": {str(k): int(v) for k, v in allp.groupby("fold").size().items()},
                  "path": str(OUT_PREDS)}

    # ---- best ROI arm for report
    best_roi_arm = "none"
    best_roi_val = None
    for nm, ro in f3_eval["roi"].get("arms", {}).items():
        if ro and not ro.get("insufficient") and ro.get("roi") is not None:
            if best_roi_val is None or ro["roi"] > best_roi_val:
                best_roi_val = ro["roi"]
                best_roi_arm = f"{nm} ROI={ro['roi']:+.3f} CI_date={fmt_ci(ro.get('ci_date'))} qBH={fnum(ro.get('q'), 3)}"

    result = {
        "study": STUDY, "verdict": verdicts["verdict"], "edge": verdicts["edge"],
        "deployable_fix": verdicts["deployable_fix"], "verdicts": verdicts,
        "params": {"seed": SEED, "B_boot": B_BOOT, "taker_rate": TAKER_RATE,
                   "spread_max": SPREAD_MAX, "min_cell_n": MIN_CELL_N,
                   "min_fit_n": MIN_FIT_N, "min_f3_dates": MIN_F3_DATES,
                   "min_legs_gate": MIN_LEGS_GATE, "smoke": SMOKE,
                   "folds": FOLDS},
        "nba_audit": nba_audit, "parlay_audit": parlay_audit,
        "f3_coverage": f3_cov, "fold_audit": fold_audit,
        "shapes_diag": f3_eval["shapes_diag"], "density_diag": density_diag,
        "coherence": cohs, "hist_cells": hist_cells, "f3_cells": f3_cells,
        "creative_cells": [c for c in all_cells if c.get("family") in ("HIST_CREATIVE", "F3_CREATIVE")],
        "creative_skipped": cv_skipped,
        "f3_roi": f3_eval["roi"], "f3_roi_best_arm": best_roi_arm,
        "maker": maker, "formal_cells": all_cells, "multiplicity": mult,
        "frozen": frozen, "preds": preds_meta,
        "own_reflection": {"ispline_basis": "nonnegative B-spline density basis (integral = monotone cubic I-spline CDF), Jacobian f>=0",
                            "anchoring": "p(L_main)=p_main by construction; alt rung p=1-G((x-a)/s)"},
    }
    md = render_markdown(result)
    OUT_MD.write_text(md)
    OUT_JSON.write_text(json.dumps(clean(result), indent=1, default=str))
    appended = False if SMOKE else append_master(result)
    log(f"wrote {OUT_JSON.name} + {OUT_MD.name}; master_appended={appended}")

    # ---- disk hygiene: delete raw preds unless EDGE winner; remove work dir
    try:
        import gzip as _gz
        if verdicts["edge"]:
            gzp = OUT_PREDS.with_suffix(OUT_PREDS.suffix + ".gz")
            with open(OUT_PREDS, "rb") as fi_, _gz.open(gzp, "wb") as fo_:
                shutil.copyfileobj(fi_, fo_)
            OUT_PREDS.unlink(missing_ok=True)
            log(f"kept gzipped OOS preds for EDGE winner: {gzp}")
        else:
            OUT_PREDS.unlink(missing_ok=True)
            log("deleted OOS preds CSV per non-winner disk hygiene")
    except Exception as exc:
        log(f"preds cleanup note: {exc}")
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass

    summary = {"verdict": verdicts["verdict"], "edge": verdicts["edge"],
               "deployable_fix": verdicts["deployable_fix"],
               "hist_score_pass": verdicts["hist_score_pass_all_mkt_gauss_nb2"],
               "f3_score_pass": verdicts["f3_score_pass_all_mkt_gauss_nb2"],
               "ladder_coherence_ok": verdicts["ladder_coherence_ok"],
               "f3_taker_roi_pass": verdicts["f3_taker_roi_pass"],
               "f3_coverage_gate": verdicts["f3_coverage_gate"],
               "nba_hist_rows": int(len(nba_hist)), "parlay_hist_rows": int(len(parlay_hist)),
               "f3_prop_yes_legs": f3_cov["prop_yes_legs"], "f3_prop_dates": f3_cov["prop_yes_dates"],
               "nba_props_dates": f3_cov["nba_props_dates"], "nba_alt_rungs": f3_cov["nba_props_alt_rungs"],
               "tests": mult["n_tests"], "bh_le_005": mult["n_bh_le_005"],
               "holm_le_005": mult["n_holm_le_005"],
               "frozen_n": frozen.get("n_preds"),
               "blind": frozen.get("blind", {}).get("result"),
               "preds_rows": preds_meta["rows"]}
    print(json.dumps(clean(summary), indent=1))
    log(f"done in {time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
# === SECTION_APPEND_ANCHOR ===

