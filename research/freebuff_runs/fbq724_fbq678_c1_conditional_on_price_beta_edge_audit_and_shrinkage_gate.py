#!/usr/bin/env python3
"""FBQ-724: FBQ-678 Child #1 -- Conditional-on-Price Edge Audit (beta_edge)
and Optimal Market-Shrinkage Promotion Gate.

Research only. Local Python + NumPy/SciPy + DuckDB compute; zero runtime
tokens; no live wiring; no bets/APIs/secrets; no SQLite opened; no git
commit/push. Writes only under research/freebuff_runs/.

Core test
---------
Strictly causal OOS conditional-on-price regression:
    logit(y) ~ offset(logit(p_mid)) + alpha + beta_edge * (p_model - p_mid)
Estimated with game- and ET-date-clustered sandwich SE/CI plus score
bootstrap (B=2000). Anytime-valid Kelly-mixture e-values (mixture over fixed
shrinkage lambda of logistic LR alternatives vs p_mid) are reported per
sport x stat x price-band slice. Optimal OOS market shrinkage:
    p_blend = sigmoid(logit(p_mid) + w*(logit(p_model)-logit(p_mid)))
with w fitted causally on strictly prior seasons (F1/F2 train folds) or
strictly prior ET slate dates (F3), evaluated against the unshrunk model and
the dual market baselines (B1_market_close on F1/F2; Kalshi mid on F3).

Guardrails
----------
(1) translated_main_fair (fair == ask, zero-vig synthetic) NEVER used on
    F1/F2; real-vig consensus_main/book_contract/book_game_contract only.
    F3 real Kalshi asks, spread<=0.05, exact ceil taker fees, DNP/scalar
    excluded (results-only yes/no join).
(2) ET slate_date from UTC game_start_utc -> America/New_York everywhere;
    raw UTC slicing never used; Nov 28-29 excluded; full 15+ ET-date F3
    coverage (23k+ YES legs) verified before any F3 claim.
(3) Maker diagnostic uses maker_fill_simulator.py on
    fbq404_work/shadow_sim.parquet (10 ET dates < 15: diagnostic only, never
    an EDGE basis; no maker ROI claim).
(4) 3 creative candidate variables tested walk-forward on each panel with
    global BH/Holm multiplicity correction.
"""
from __future__ import annotations

import importlib.util
import json
import math
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit, logsumexp
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ-724"
STEM = "fbq724_fbq678_c1_conditional_on_price_beta_edge_audit_and_shrinkage_gate"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq724_work"
LEGS = HERE / "fs_parlay_legs.parquet"
CBB_GAMES = ROOT / "data/cbb/games.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMP = HERE / "blind_recompute.py"

SMOKE = "--smoke" in sys.argv
if SMOKE:
    OUT_JSON = HERE / f"{STEM}_smoke.json"
    OUT_MD = HERE / f"{STEM}_smoke.md"
    OUT_PREDS = HERE / f"{STEM}_smoke_preds.csv"
    WORK = HERE / "fbq724_work_smoke"
SEED = 7242026
B_BOOT = 200 if SMOKE else 2000
SEED_BOOT = SEED
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
REAL_SOURCES = ["consensus_main", "book_contract", "book_game_contract"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
BANDS = [("20-35", 0.20, 0.35), ("35-70", 0.35, 0.70),
         ("70-80", 0.70, 0.80), ("80-95", 0.80, 0.95)]
PRIMARY_BANDS = ["35-70", "80-95"]
MIN_CELL_N = 200
MIN_F3_DATES = 15
MIN_LEGS_GATE = 23000
LAMBDA_GRID = np.array([0.05, 0.10, 0.20, 0.35, 0.50, 0.70, 0.90], dtype=float)
E_THRESH = 20.0
N_PERM = 20 if SMOKE else 100
MIN_SLATES_GATE = 15


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def git_tracked(path: Path) -> bool:
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)],
                           cwd=str(ROOT), capture_output=True, text=True, timeout=30)
        return r.returncode == 0
    except Exception:
        return False


for _p in (OUT_MD, OUT_JSON, OUT_PREDS):
    if _p.exists() and git_tracked(_p):
        raise SystemExit(f"NO-OVERWRITE GUARD: {_p} is git-tracked; stopping cleanly.")

_spec = importlib.util.spec_from_file_location("maker_sim", str(MAKER_SIM))
MS = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MS)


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


def metrics(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return {
        "n": int(len(y)),
        "hit_rate": float(np.mean(y)) if len(y) else None,
        "mean_p": float(np.mean(p)) if len(y) else None,
        "cal_gap": float(np.mean(p) - np.mean(y)) if len(y) else None,
        "brier": float(np.mean((p - y) ** 2)) if len(y) else None,
        "log_loss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))) if len(y) else None,
    }


def logloss_vec(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def cluster_boot_paired(y, p_mod, p_base, gid, date, B=B_BOOT, seed=SEED_BOOT):
    """Paired delta Brier/log-loss bootstrap (gid and ET-date clusters).

    d = loss(model) - loss(base); negative = model better. p is one-sided for
    improvement (H0: d >= 0).
    """
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    pb = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    d_br = (pm - y) ** 2 - (pb - y) ** 2
    d_ll = logloss_vec(y, pm) - logloss_vec(y, pb)
    out = {"n": int(len(y)), "d_brier": float(np.mean(d_br)), "d_ll": float(np.mean(d_ll))}
    N = max(len(y), 1)
    for tag, cl, sd in [("gid", gid, seed + 11), ("date", date, seed + 23)]:
        codes, C = _codes(cl)
        if C < 2 or len(y) < 30:
            out[f"ci_{tag}"] = {"d_brier": [None, None], "d_ll": [None, None]}
            out[f"p_{tag}"] = {"d_brier": None, "d_ll": None}
            out[f"p_boot_{tag}"] = {"d_brier": None, "d_ll": None}
            continue
        sb = np.bincount(codes, weights=d_br, minlength=C)
        sl = np.bincount(codes, weights=d_ll, minlength=C)
        cn = np.bincount(codes, minlength=C).astype(float)
        # analytic cluster-robust one-sided p (H0: d >= 0, improvement d < 0)
        p_an = {}
        for key, s_cl, dbar in [("d_brier", sb, float(np.mean(d_br))),
                                ("d_ll", sl, float(np.mean(d_ll)))]:
            Dg = s_cl - dbar * cn
            V = float(np.sum(Dg ** 2) / (N ** 2) * (C / max(C - 1, 1)))
            se = math.sqrt(max(V, 0.0))
            z = dbar / se if se > 1e-15 else (0.0 if abs(dbar) < 1e-15 else (-1e9 if dbar < 0 else 1e9))
            p_an[key] = float(norm.cdf(z))
        rng = np.random.default_rng(sd)
        idx = rng.integers(0, C, size=(B, C))
        cb = cn[idx].sum(1)
        bb = sb[idx].sum(1) / np.maximum(cb, 1)
        bl = sl[idx].sum(1) / np.maximum(cb, 1)
        out[f"ci_{tag}"] = {"d_brier": _ci95(bb), "d_ll": _ci95(bl)}
        out[f"p_{tag}"] = p_an
        out[f"p_boot_{tag}"] = {
            "d_brier": float((np.sum(bb >= 0) + 1) / (B + 1)),
            "d_ll": float((np.sum(bl >= 0) + 1) / (B + 1)),
        }
    out["p_cons"] = {
        k: (max(out["p_gid"][k], out["p_date"][k])
            if (out["p_gid"][k] is not None and out["p_date"][k] is not None) else None)
        for k in ("d_brier", "d_ll")
    }
    out["ci_excl0"] = {
        k: bool(out["ci_gid"][k][1] is not None and out["ci_gid"][k][1] < 0
                and out["ci_date"][k][1] is not None and out["ci_date"][k][1] < 0)
        for k in ("d_brier", "d_ll")
    }
    return out


def cluster_boot_roi(profit, cost, gid, date, B=B_BOOT, seed=SEED_BOOT):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    sp_tot = float(np.sum(profit))
    sc_tot = float(np.sum(cost))
    out = {"n": int(len(profit)), "cost_sum": sc_tot, "profit_sum": sp_tot,
           "roi": float(sp_tot / sc_tot) if sc_tot > 0 else None}
    for tag, cl, sd in [("gid", gid, seed + 31), ("date", date, seed + 37)]:
        codes, C = _codes(cl)
        if C < 2 or len(profit) < 10:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_le0_{tag}"] = None
            continue
        sp = np.bincount(codes, weights=profit, minlength=C)
        sc = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(sd)
        idx = rng.integers(0, C, size=(B, C))
        rb = sp[idx].sum(1) / np.maximum(sc[idx].sum(1), 1e-12)
        out[f"ci_{tag}"] = _ci95(rb)
        out[f"p_le0_{tag}"] = float((np.sum(rb <= 0) + 1) / (B + 1))
    # Analytic cluster-robust ratio test (H0 ROI<=0, H1 ROI>0)
    if sc_tot > 0:
        R = sp_tot / sc_tot
        for tag, cl in [("gid", gid), ("date", date)]:
            codes, C = _codes(cl)
            if C < 2 or len(profit) < 10:
                out[f"p_roi_{tag}"] = None
                continue
            Pg = np.bincount(codes, weights=profit, minlength=C)
            Cg = np.bincount(codes, weights=cost, minlength=C)
            Dg = (Pg - R * Cg) / sc_tot
            V = float(np.sum(Dg ** 2) * (C / max(C - 1, 1)))
            se = math.sqrt(max(V, 0.0))
            z = R / se if se > 1e-15 else (0.0 if abs(R) < 1e-15 else (1e9 if R > 0 else -1e9))
            out[f"p_roi_{tag}"] = float(1.0 - norm.cdf(z))
        vals_an = [x for x in (out.get("p_roi_gid"), out.get("p_roi_date")) if x is not None]
        out["p_cons"] = float(max(vals_an)) if vals_an else None
    else:
        out["p_cons"] = None
    out["ci_pos"] = bool(out["ci_gid"][0] is not None and out["ci_gid"][0] > 0
                         and out["ci_date"][0] is not None and out["ci_date"][0] > 0)
    return out


# ===========================================================================
# Fees, e-values, shrinkage and beta_edge estimation
# ===========================================================================
def flat_taker_fee(ask):
    a = np.clip(np.asarray(ask, float), 0.0, 1.0)
    return np.ceil(np.round(TAKER_RATE * (1.0 - a) * 100.0, 6) - 1e-9) / 100.0


def add_fee_columns(d, ask_col="ask", hit_col="hit"):
    d = d.copy()
    a = d[ask_col].to_numpy(float)
    fee = flat_taker_fee(a)
    d["fee_total"] = fee
    d["cost"] = 1.0 + fee
    d["p_eff"] = a * (1.0 + fee)
    d["x"] = d[hit_col].to_numpy(float) / np.maximum(d["p_eff"].to_numpy(float), 1e-9) - 1.0
    d["profit"] = d["cost"].to_numpy(float) * d["x"].to_numpy(float)
    return d


def _sig(z):
    return expit(np.clip(z, -50.0, 50.0))


def fit_logit_offset_fast(y, off, X, l2=1e-6, maxiter=60, tol=1e-9):
    """Newton IRLS for logistic with fixed offset; X includes intercept."""
    y = np.asarray(y, float)
    off = np.asarray(off, float)
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    n, k = X.shape
    beta = np.zeros(k)
    for _ in range(maxiter):
        eta = np.clip(off + X @ beta, -50.0, 50.0)
        mu = expit(eta)
        w = np.clip(mu * (1.0 - mu), 1e-8, 1.0)
        g = X.T @ (y - mu) - l2 * beta
        H = (X * w[:, None]).T @ X + l2 * np.eye(k)
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        beta = beta + step
        if np.max(np.abs(step)) < tol:
            break
    eta = np.clip(off + X @ beta, -50.0, 50.0)
    mu = expit(eta)
    return beta, mu


def fit_shrink_w(y, mid, p_model, l2=1e-6):
    """Causal optimal shrinkage w for sigmoid(logit(mid)+w*(logit(p)-logit(mid)))."""
    y = np.asarray(y, float)
    lm = logit(np.clip(np.asarray(mid, float), 1e-4, 1 - 1e-4))
    lp = logit(np.clip(np.asarray(p_model, float), 1e-4, 1 - 1e-4))
    x = lp - lm
    if len(y) < 50 or np.nanstd(x) < 1e-9:
        return 0.0
    beta, _ = fit_logit_offset_fast(y, lm, x[:, None], l2=l2)
    return float(np.clip(beta[0], -2.0, 3.0))


def beta_edge_stats(y, mid, p_model, gid, date, x_mode="prob",
                    B=B_BOOT, seed=0, bootstrap=True):
    """logit(y) ~ offset(logit(mid)) + alpha + beta*(p_model - mid).

    Returns clustered sandwich SE/CI and score-bootstrap CI (gid + ET date).
    """
    y = np.asarray(y, float)
    mid = np.clip(np.asarray(mid, float), 1e-4, 1 - 1e-4)
    pm = np.clip(np.asarray(p_model, float), 1e-4, 1 - 1e-4)
    n = len(y)
    if n < 30 or np.std(y) < 1e-9:
        return {"n": int(n), "insufficient": True, "p_cons": None,
                "ci_pos_cons": False, "beta_ci_pos_conservative": False}
    off = logit(mid)
    x = pm - mid if x_mode == "prob" else logit(pm) - logit(mid)
    X = np.column_stack([np.ones(n), x])
    beta, mu = fit_logit_offset_fast(y, off, X, l2=1e-6)
    out = {"n": int(n), "beta": float(beta[1]), "intercept": float(beta[0]),
           "x_mode": x_mode, "mean_x": float(np.mean(x)), "sd_x": float(np.std(x))}
    pv = []
    for tag, cl, sd in [("gid", gid, seed + 101), ("date", date, seed + 203)]:
        codes, C = _codes(cl)
        if C < 2 or n < 30:
            out[f"se_{tag}"] = None
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            out[f"ci_boot_{tag}"] = [None, None]
            out[f"p_boot_{tag}"] = None
            continue
        w = np.clip(mu * (1.0 - mu), 1e-8, 1.0)
        H = (X * w[:, None]).T @ X + 1e-6 * np.eye(2)
        Hinv = np.linalg.inv(H)
        scores = X * (y - mu)[:, None]
        S = np.zeros((C, 2))
        S[:, 0] = np.bincount(codes, weights=scores[:, 0], minlength=C)
        S[:, 1] = np.bincount(codes, weights=scores[:, 1], minlength=C)
        V = Hinv @ (S.T @ S) @ Hinv * (C / max(C - 1, 1)) * (n / max(n - 2, 1))
        se = float(np.sqrt(max(V[1, 1], 0.0)))
        out[f"se_{tag}"] = se
        out[f"ci_{tag}"] = [float(beta[1] - 1.96 * se), float(beta[1] + 1.96 * se)]
        out[f"p_{tag}"] = (float(1.0 - norm.cdf(beta[1] / se)) if se > 1e-12
                           else (0.0 if beta[1] > 0 else 1.0))
        pv.append(out[f"p_{tag}"])
        if bootstrap:
            rng = np.random.default_rng(sd)
            idx = rng.integers(0, C, size=(B, C))
            Sb = S[idx].sum(1)                 # B x 2 sum of resampled cluster scores
            dbeta = Sb @ Hinv.T                # perturbation bootstrap
            bb = beta[None, :] + dbeta
            out[f"ci_boot_{tag}"] = [float(np.percentile(bb[:, 1], 2.5)),
                                     float(np.percentile(bb[:, 1], 97.5))]
            out[f"p_boot_{tag}"] = float((np.sum(bb[:, 1] <= 0) + 1) / (B + 1))
    out["p_cons"] = float(max([v for v in pv if v is not None])) if pv else None
    out["ci_pos_cons"] = bool(all(out.get(f"ci_{t}", [None, None])[0] is not None
                                  and out[f"ci_{t}"][0] > 0 for t in ("gid", "date")))
    out["ci_boot_pos_cons"] = bool(all(out.get(f"ci_boot_{t}", [None, None])[0] is not None
                                       and out[f"ci_boot_{t}"][0] > 0 for t in ("gid", "date")))
    out["beta_ci_pos_conservative"] = bool(out["ci_pos_cons"] and out["ci_boot_pos_cons"])
    # secondary logit-difference slope (same scale as shrinkage w)
    out["beta_logit"] = None
    try:
        xl = logit(pm) - logit(mid)
        Xl = np.column_stack([np.ones(n), xl])
        bl, _ = fit_logit_offset_fast(y, off, Xl, l2=1e-6)
        out["beta_logit"] = float(bl[1])
    except Exception:
        pass
    return out


def evalue_mixture(y, mid, p_model, lam_grid=LAMBDA_GRID):
    """Anytime-valid Kelly-mixture e-value for H0: p_model has no orthogonal signal.

    Null p0 = p_mid. Alternative p1_lambda = sigmoid(logit(mid) + lambda *
    (logit(p_model)-logit(mid))). Mixture (uniform over fixed lambda grid) LR
    is a valid e-value under H0; p_e = min(1, 1/E).
    """
    y = np.asarray(y, float)
    m0 = np.clip(np.asarray(mid, float), 1e-4, 1 - 1e-4)
    pm = np.clip(np.asarray(p_model, float), 1e-4, 1 - 1e-4)
    lm = logit(m0)
    lp = logit(pm)
    ll0 = y * np.log(m0) + (1.0 - y) * np.log(1.0 - m0)
    logE = []
    for lam in lam_grid:
        p1 = _sig(lm + float(lam) * (lp - lm))
        ll1 = y * np.log(p1) + (1.0 - y) * np.log(1.0 - p1)
        logE.append(float(np.sum(ll1 - ll0)))
    logE = np.asarray(logE, float)
    mx = float(np.max(logE))
    log_mix = mx + math.log(float(np.mean(np.exp(logE - mx))))
    log_mix = float(np.clip(log_mix, -700.0, 700.0))
    E = float(math.exp(log_mix))
    p_e = float(min(1.0, math.exp(-max(log_mix, 0.0))))
    return {"logE": log_mix, "E": E, "p_evalue": p_e,
            "reject_E20": bool(log_mix >= math.log(E_THRESH)),
            "n": int(len(y)), "n_lambda": int(len(lam_grid))}


# ===========================================================================
# Causal inverse-FFT PMFs (price-free signal feature for the frozen model)
# ===========================================================================
def fft_p_over(mu, var, line, family="nb", n_grid=1024, batch=2048):
    mu = np.asarray(mu, float)
    var = np.asarray(var, float)
    line = np.asarray(line, float)
    n = len(mu)
    out = np.full(n, 0.5)
    theta = 2.0 * np.pi * np.arange(n_grid) / n_grid
    e = np.exp(1j * theta)[None, :]
    th = theta[None, :]
    for st in range(0, n, batch):
        en = min(n, st + batch)
        m = np.clip(np.where(np.isfinite(mu[st:en]), mu[st:en], 0.0), 1e-4, 1e5)
        v = np.maximum(np.where(np.isfinite(var[st:en]), var[st:en], m), 1e-4)
        if family == "normal":
            phi = np.exp(1j * m[:, None] * th - 0.5 * v[:, None] * (th ** 2))
        elif family == "poisson":
            phi = np.exp(m[:, None] * (e - 1.0))
        else:
            ok = v > m + 1e-6
            r = np.where(ok, m ** 2 / np.maximum(v - m, 1e-6), 1e6)
            p = r / (r + m)
            phi = (p[:, None] / (1.0 - (1.0 - p[:, None]) * e)) ** r[:, None]
        pmf = np.real(np.fft.ifft(phi, axis=1))
        pmf = np.maximum(pmf, 0.0)
        pmf = pmf / np.maximum(pmf.sum(1, keepdims=True), 1e-12)
        cdf = np.cumsum(pmf, axis=1)
        idx = np.floor(line[st:en]).astype(int)
        po = np.ones(en - st)
        for i in range(en - st):
            k = idx[i]
            if k < 0:
                po[i] = 1.0
            elif k >= n_grid - 1:
                po[i] = 0.0
            else:
                po[i] = 1.0 - cdf[i, k]
        out[st:en] = po
    return np.clip(out, 1e-4, 1.0 - 1e-4)


def _fft_p_over_array(cdf_mat, idxs):
    out = np.ones(len(idxs))
    for j, k in enumerate(idxs):
        if k < 0:
            out[j] = 1.0
        elif k >= cdf_mat.shape[1] - 1:
            out[j] = 0.0
        else:
            out[j] = 1.0 - cdf_mat[j, k]
    return np.clip(out, 1e-4, 1.0 - 1e-4)


def compute_ncaab_fft_p(raw_ncaab, games_df):
    out = np.full(len(raw_ncaab), np.nan)
    if len(raw_ncaab) == 0 or games_df is None or len(games_df) == 0:
        return out
    games = games_df.copy()
    games["ts"] = pd.to_datetime(games["start_utc"], utc=True, errors="coerce")
    games = games[games["ts"].notna() & games["final"].fillna(False)
                  & games["home_score"].notna() & games["away_score"].notna()].copy()
    games = games.sort_values("ts").reset_index(drop=True)
    if len(games) == 0:
        return out
    K = 140
    early = games[games["season"] == games["season"].min()]
    vals = pd.concat([early["home_score"], early["away_score"]]).astype(int).to_numpy()
    vals = vals[(vals >= 0) & (vals < K)]
    lg = np.bincount(vals, minlength=K).astype(float) + 0.5
    lg = lg / lg.sum()
    home_pmf = np.zeros((len(games), K))
    away_pmf = np.zeros((len(games), K))
    hist = {}
    for i, r in enumerate(games.itertuples(index=False)):
        for side, team in [("h", r.home_abbr), ("a", r.away_abbr)]:
            prev = [s for ts, s in hist.get(team, []) if ts < r.ts][-12:]
            if len(prev) >= 3:
                cnt = np.bincount(np.clip(np.asarray(prev, int), 0, K - 1),
                                  minlength=K).astype(float) + 0.3
                pm = cnt / cnt.sum()
            else:
                pm = lg.copy()
            if side == "h":
                home_pmf[i] = pm
            else:
                away_pmf[i] = pm
        hist.setdefault(r.home_abbr, []).append((r.ts, int(r.home_score)))
        hist.setdefault(r.away_abbr, []).append((r.ts, int(r.away_score)))
    n = 2 * K + 1
    Fh = np.fft.rfft(home_pmf, n=n)
    Fa = np.fft.rfft(away_pmf, n=n)
    tot_pmf = np.maximum(np.fft.irfft(Fh * Fa, n=n), 0.0)
    tot_pmf /= tot_pmf.sum(1, keepdims=True)
    Fa_rev = np.fft.rfft(away_pmf[:, ::-1], n=n)
    marg_pmf = np.maximum(np.fft.irfft(Fh * Fa_rev, n=n), 0.0)
    marg_pmf /= marg_pmf.sum(1, keepdims=True)
    tot_cdf = np.cumsum(tot_pmf, axis=1)
    marg_cdf = np.cumsum(marg_pmf, axis=1)
    gmap = pd.Series(np.arange(len(games)), index=games["game_id"].astype(int))
    gid_i = pd.to_numeric(raw_ncaab["gid"], errors="coerce")
    pos = gid_i.astype("Int64").map(gmap)
    ok = pos.notna().to_numpy()
    if ok.sum() == 0:
        return out
    gi = pos[ok].astype(int).to_numpy()
    sub = raw_ncaab.loc[ok].reset_index(drop=True)
    line = pd.to_numeric(sub["line"], errors="coerce").to_numpy(float)
    suf = sub["entity"].astype(str).str.split("|").str[-1].to_numpy()
    mk = sub["market"].astype(str).to_numpy()
    p_yes = np.zeros(len(sub))
    for j in range(len(sub)):
        g = gi[j]
        if mk[j] == "total":
            p_over = _fft_p_over_array(tot_cdf[g:g + 1], np.array([int(np.floor(line[j]))]))[0]
            p_yes[j] = p_over if suf[j] == "home_or_over" else (1.0 - p_over)
        elif mk[j] == "spread":
            k = K + int(np.floor(line[j]))
            if k < 0:
                p_home = 1.0
            elif k >= marg_cdf.shape[1] - 1:
                p_home = 0.0
            else:
                p_home = 1.0 - marg_cdf[g, k]
            p_yes[j] = p_home if suf[j] == "home_or_over" else (1.0 - p_home)
        else:
            p_home = 1.0 - marg_cdf[g, K]
            p_yes[j] = p_home if suf[j] == "home_or_over" else (1.0 - p_home)
    out[np.where(ok)[0]] = np.clip(p_yes, 1e-4, 1.0 - 1e-4)
    return out


# ===========================================================================
# Frozen F1/F2 model family (FBQ-678 main model: FFT + causal features)
# ===========================================================================
FEAT_BASE = {
    "NBA": ["f_mean", "f_sd", "f_z", "f_min_mean", "f_min_sd", "f_pct_min24", "f_pct_min20",
            "f_prior_over", "f_rest_days", "f_b2b", "f_three_in_four", "f_travel", "f_tz",
            "f_opp_b2b", "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate",
            "f_n_prior", "alt_dist"],
    "NFL": ["line", "alt_dist", "f_line_vs_modal", "f_ewm5_stat", "f_ewm5_usage",
            "f_target_share", "f_wopr", "f_snap", "f_spread", "f_total", "f_implied",
            "f_abs_spread", "f_rest", "f_wind", "f_temp", "f_is_qb", "f_is_rb",
            "f_is_wr", "f_is_te"],
    "NHL": ["line", "alt_dist", "f_toi", "f_pp_toi", "f_pp_share", "f_shifts",
            "f_rate_prior", "f_rate_prior3", "f_toi_trend", "f_rest", "f_b2b", "f_backup",
            "f_opp_b2b", "f_close_ml", "f_close_tot", "f_team_gf10", "f_team_ga10",
            "f_opp_team_gf10", "f_opp_team_ga10", "f_prior_over", "f_n_prior"],
    "NCAAB": ["line", "alt_dist", "f_early", "f_min_games", "f_tempo", "f_pred_tempo",
              "f_neutral", "f_is_conf", "f_home_games", "f_away_games", "f_home_cont",
              "f_away_cont", "f_n_prior"],
}
CREATIVE_MODEL_FEATS = ["x_z_alt", "x_minvol", "x_restopp", "x_pace_dvp", "x_spread_total",
                        "x_wind_usage", "x_pp_toi_trend", "x_tempo_gap", "x_qb_wind",
                        "x_mean_line", "x_pct_min_drop", "x_usage_rest", "x_travel_rest"]
CV_HIST = ["cv_prior_gap", "cv_role_vol", "cv_rest_adv"]
CV_F3 = ["cv_quote_depth", "cv_quote_timing", "cv_spread_width"]


def attach_fft_fold(sp, tr, te):
    info = {}
    if sp == "NCAAB":
        ptr = tr["p_fft_ncaab"].to_numpy(float) if "p_fft_ncaab" in tr else np.full(len(tr), np.nan)
        pte = te["p_fft_ncaab"].to_numpy(float) if "p_fft_ncaab" in te else np.full(len(te), np.nan)
        info["family"] = "ncaab_team_total_spread_fft_convolution"
        info["train_rows_with_pmf"] = int(np.isfinite(ptr).sum())
        info["test_rows_with_pmf"] = int(np.isfinite(pte).sum())
        return ptr, pte, info
    if sp == "NBA":
        mu_tr = pd.to_numeric(tr["f_mean"], errors="coerce").to_numpy(float)
        sd_tr = pd.to_numeric(tr["f_sd"], errors="coerce").to_numpy(float)
        mu_te = pd.to_numeric(te["f_mean"], errors="coerce").to_numpy(float)
        sd_te = pd.to_numeric(te["f_sd"], errors="coerce").to_numpy(float)
        ptr = fft_p_over(mu_tr, np.maximum(sd_tr, 1e-3) ** 2,
                         pd.to_numeric(tr["line"], errors="coerce").to_numpy(float), family="nb")
        pte = fft_p_over(mu_te, np.maximum(sd_te, 1e-3) ** 2,
                         pd.to_numeric(te["line"], errors="coerce").to_numpy(float), family="nb")
        info = {"family": "nb_moment_matched_inverse_fft", "mu": "f_mean", "var": "f_sd^2"}
        return ptr, pte, info
    ptr = np.full(len(tr), np.nan)
    pte = np.full(len(te), np.nan)
    if sp == "NFL":
        mu_tr_all = np.clip(pd.to_numeric(tr["f_ewm5_stat"], errors="coerce").to_numpy(float), 0.05, None)
        mu_te_all = np.clip(pd.to_numeric(te["f_ewm5_stat"], errors="coerce").to_numpy(float), 0.05, None)
        for mk in te["market"].astype(str).unique():
            mtr = (tr["market"].astype(str).to_numpy() == mk)
            mte = (te["market"].astype(str).to_numpy() == mk)
            if mtr.sum() < 100 or mte.sum() == 0:
                continue
            act = pd.to_numeric(tr.loc[mtr, "actual"], errors="coerce").to_numpy(float)
            mu = mu_tr_all[mtr]
            ok = np.isfinite(act) & np.isfinite(mu)
            resid = act[ok] - mu[ok]
            if "reception" in mk and "yds" not in mk:
                phi = max(float(np.mean(resid ** 2 - mu[ok]) / max(np.mean(mu[ok] ** 2), 1e-6)), 0.0)
                var_tr = np.clip(mu_tr_all, 1e-4, None) + phi * np.clip(mu_tr_all, 1e-4, None) ** 2
                var_te = np.clip(mu_te_all, 1e-4, None) + phi * np.clip(mu_te_all, 1e-4, None) ** 2
                fam = "nb"
            else:
                sig = max(float(np.std(resid)), 0.5)
                var_tr = np.full(len(tr), sig ** 2)
                var_te = np.full(len(te), sig ** 2)
                fam = "normal"
            lines_tr = pd.to_numeric(tr["line"], errors="coerce").to_numpy(float)
            lines_te = pd.to_numeric(te["line"], errors="coerce").to_numpy(float)
            tmp_tr = fft_p_over(mu_tr_all[mtr], var_tr[mtr], lines_tr[mtr], family=fam)
            tmp_te = fft_p_over(mu_te_all[mte], var_te[mte], lines_te[mte], family=fam)
            ptr[np.where(mtr)[0]] = tmp_tr
            pte[np.where(mte)[0]] = tmp_te
        info = {"family": "nb_or_normal_inverse_fft", "mu": "f_ewm5_stat",
                "dispersion_or_sigma_fitted_on_train_only": True}
        return ptr, pte, info
    mu_tr_all = np.clip(pd.to_numeric(tr["f_rate_prior"], errors="coerce").to_numpy(float)
                        * pd.to_numeric(tr["f_toi"], errors="coerce").to_numpy(float) / 60.0, 0.02, None)
    mu_te_all = np.clip(pd.to_numeric(te["f_rate_prior"], errors="coerce").to_numpy(float)
                        * pd.to_numeric(te["f_toi"], errors="coerce").to_numpy(float) / 60.0, 0.02, None)
    for mk in te["market"].astype(str).unique():
        mtr = (tr["market"].astype(str).to_numpy() == mk)
        mte = (te["market"].astype(str).to_numpy() == mk)
        if mtr.sum() < 100 or mte.sum() == 0:
            continue
        act = pd.to_numeric(tr.loc[mtr, "actual"], errors="coerce").to_numpy(float)
        mu = mu_tr_all[mtr]
        ok = np.isfinite(act) & np.isfinite(mu)
        resid = act[ok] - mu[ok]
        phi = max(float(np.mean(resid ** 2 - mu[ok]) / max(np.mean(mu[ok] ** 2), 1e-6)), 0.0)
        var_tr = np.clip(mu_tr_all, 1e-4, None) + phi * np.clip(mu_tr_all, 1e-4, None) ** 2
        var_te = np.clip(mu_te_all, 1e-4, None) + phi * np.clip(mu_te_all, 1e-4, None) ** 2
        tmp_tr = fft_p_over(mu_tr_all[mtr], var_tr[mtr],
                            pd.to_numeric(tr["line"], errors="coerce").to_numpy(float)[mtr], family="nb")
        tmp_te = fft_p_over(mu_te_all[mte], var_te[mte],
                            pd.to_numeric(te["line"], errors="coerce").to_numpy(float)[mte], family="nb")
        ptr[np.where(mtr)[0]] = tmp_tr
        pte[np.where(mte)[0]] = tmp_te
    info = {"family": "nb_inverse_fft", "mu": "f_rate_prior*f_toi/60",
            "dispersion_fitted_on_train_only": True}
    return ptr, pte, info


def fit_offset_logit(offset, X, y, l2=0.01, maxiter=300):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    off = np.asarray(offset, float)
    n, d = X.shape
    if d == 0:
        return 0.0, np.zeros(0)

    def obj(theta):
        b = theta[0]
        beta = theta[1:]
        eta = np.clip(off + b + X @ beta, -50, 50)
        p = expit(eta)
        val = float(np.mean(np.logaddexp(0.0, eta) - y * eta)
                    + 0.5 * l2 * np.sum(beta ** 2))
        g_b = float(np.mean(p - y))
        g_beta = X.T @ (p - y) / max(n, 1) + l2 * beta
        return val, np.concatenate([[g_b], g_beta])

    res = minimize(obj, np.zeros(d + 1), jac=True, method="L-BFGS-B",
                   options={"maxiter": maxiter, "ftol": 1e-12, "gtol": 1e-8})
    theta = res.x
    return float(theta[0]), theta[1:]


def _design_matrix(df, sp, p_fft):
    cols = []
    for c in FEAT_BASE.get(sp, []) + CREATIVE_MODEL_FEATS:
        if c in df.columns:
            cols.append(c)
    X = np.column_stack([logit(np.clip(p_fft, 1e-4, 1 - 1e-4))]
                        + [pd.to_numeric(df[c], errors="coerce").to_numpy(float) for c in cols])
    return X, ["logit_p_fft"] + cols


def _prep_design(Xtr, Xte):
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isfinite(Xtr), Xtr, med)
    Xte = np.where(np.isfinite(Xte), Xte, med)
    mu = Xtr.mean(0)
    sd = Xtr.std(0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    keep = np.ones(Xtr.shape[1], bool)
    keep[0] = True
    keep[1:] = (Xtr[:, 1:].std(0) > 1e-9)
    return (Xtr[:, keep] - mu[keep]) / sd[keep], (Xte[:, keep] - mu[keep]) / sd[keep], \
        med[keep], mu[keep], sd[keep], keep


def train_main_model(tr, sp, p_fft_tr):
    Xraw, names = _design_matrix(tr, sp, p_fft_tr)
    y = tr["hit"].to_numpy(float)
    off = logit(np.clip(tr["fair"].to_numpy(float), 1e-4, 1 - 1e-4))
    dates = tr["date"].astype(str).to_numpy()
    ud = np.sort(np.unique(dates))
    cut = ud[int(0.8 * len(ud)) - 1] if len(ud) >= 5 else ud[-1]
    tr_m = dates <= cut
    va_m = dates > cut
    l2_grid = [0.0001, 0.001, 0.01, 0.1]
    best = (None, None)
    if va_m.sum() >= 100 and tr_m.sum() >= 200:
        for l2 in l2_grid:
            X1, X2, *_ = _prep_design(Xraw[tr_m], Xraw[va_m])
            b, beta = fit_offset_logit(off[tr_m], X1, y[tr_m], l2=l2)
            pv = expit(np.clip(off[va_m] + b + X2 @ beta, -50, 50))
            ll = float(np.mean(logloss_vec(y[va_m], pv)))
            if best[0] is None or ll < best[0]:
                best = (ll, l2)
    l2 = best[1] if best[1] is not None else 0.01
    Xtr, _, med, mu, sd, keep = _prep_design(Xraw, Xraw[:1])
    med_full = np.nanmedian(Xraw, axis=0)
    med_full = np.where(np.isfinite(med_full), med_full, 0.0)
    b, beta = fit_offset_logit(off, Xtr, y, l2=l2)
    return {"sport": sp, "l2": l2, "b": b, "beta": beta,
            "names": [n for n, k in zip(names, keep) if k],
            "med": med, "med_full": med_full, "mu": mu, "sd": sd, "keep": keep}


def predict_main_model(model, df, p_fft):
    Xraw, _ = _design_matrix(df, model["sport"], p_fft)
    Xi = np.where(np.isfinite(Xraw), Xraw, model["med_full"][None, :])
    Xr = Xi[:, model["keep"]]
    X = (Xr - model["mu"]) / model["sd"]
    off = logit(np.clip(df["fair"].to_numpy(float), 1e-4, 1 - 1e-4))
    return expit(np.clip(off + model["b"] + X @ model["beta"], -50, 50))


# ===========================================================================
# Data loading
# ===========================================================================
def load_hist():
    log("loading historical real-vig legs (translated_main_fair banned) ...")
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    raw = con.execute(f"SELECT * FROM read_parquet('{LEGS}')").fetchdf()
    con.close()
    audit = {
        "total_rows": int(len(raw)),
        "price_source_counts": {str(k): int(v) for k, v in raw["price_source"].value_counts().items()},
        "translated_main_fair_rows_available": int((raw["price_source"] == "translated_main_fair").sum()),
        "translated_rows_used": 0,
    }
    df = raw[raw["price_source"].isin(REAL_SOURCES)
             & (raw["side"].astype(str).str.upper() == "YES")].copy()
    for c in ["fair", "ask", "hit", "line", "alt_dist", "actual"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["date"] = df["date"].astype(str).str[:10]
    n_before = len(df)
    df = df[df["fair"].between(1e-4, 1 - 1e-4) & df["ask"].between(1e-4, 1 - 1e-4)
            & df["hit"].isin([0, 1])].copy()
    df = df[(df["fair"] - df["ask"]).abs() > 1e-9].copy()
    # spread <= 0.05 gate using ask - fair (consensus vig-adjusted width proxy)
    df["spread_proxy"] = (df["ask"] - df["fair"]).abs()
    n_spread_drop = int((df["spread_proxy"] > SPREAD_MAX).sum())
    df = df[df["spread_proxy"] <= SPREAD_MAX].copy()
    df = df[~df["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    df["gid"] = df["gid"].astype(str)
    fcols = [c for c in df.columns if c.startswith("f_")]
    for c in fcols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    # leak-free t2735u creative candidate variables from causal PBP columns
    df["x_z_alt"] = df["f_z"] * df["alt_dist"]
    df["x_minvol"] = df["f_pct_min24"] * df["f_sd"]
    df["x_restopp"] = df["f_opp_b2b"] - df["f_b2b"]
    df["x_pace_dvp"] = df["f_pace"] * df["f_dvp"]
    df["x_spread_total"] = df["f_abs_spread"] * df["f_total"]
    df["x_wind_usage"] = df["f_wind"] * df["f_ewm5_usage"]
    df["x_pp_toi_trend"] = df["f_pp_share"] * df["f_toi_trend"]
    df["x_tempo_gap"] = df["f_tempo"] - df["f_pred_tempo"]
    df["x_qb_wind"] = df["f_is_qb"] * df["f_wind"]
    df["x_mean_line"] = df["f_mean"] - df["line"]
    df["x_pct_min_drop"] = df["f_pct_min24"] - df["f_pct_min20"]
    df["x_usage_rest"] = df["f_ewm5_usage"] * df["f_rest"]
    df["x_travel_rest"] = df["f_travel"] * df["f_rest_days"]
    # creative candidate variables for conditional-on-price audit (causal PBP)
    n = len(df)
    sp = df["sport"].astype(str).to_numpy()
    cv1 = np.full(n, np.nan)
    cv2 = np.full(n, np.nan)
    cv3 = np.full(n, np.nan)
    arb = lambda col: pd.to_numeric(df[col], errors="coerce").to_numpy(float)

    def _fill(mask, vals):
        vv = np.where(np.isfinite(vals), vals, np.nan)
        return vv

    m = sp == "NBA"
    cv1[m] = (arb("line")[m] - arb("f_mean")[m]) / np.maximum(arb("f_sd")[m], 1.0)
    cv2[m] = arb("f_sd")[m] / np.maximum(arb("f_mean")[m], 1.0)
    cv3[m] = arb("f_rest_days")[m] - arb("f_opp_b2b")[m]
    m = sp == "NFL"
    em = np.maximum(np.abs(arb("f_ewm5_stat")), 1.0)
    cv1[m] = (arb("line")[m] - arb("f_ewm5_stat")[m]) / em[m]
    cv2[m] = arb("f_ewm5_usage")[m]
    cv3[m] = arb("f_rest")[m] - arb("f_b2b")[m]
    m = sp == "NHL"
    mu_nhl = arb("f_rate_prior") * arb("f_toi") / 60.0
    cv1[m] = (arb("line")[m] - mu_nhl[m]) / np.maximum(mu_nhl[m], 0.1)
    cv2[m] = arb("f_pp_share")[m] * arb("f_toi_trend")[m]
    cv3[m] = arb("f_rest")[m] - arb("f_b2b")[m]
    m = sp == "NCAAB"
    cv1[m] = arb("f_pred_tempo")[m] - arb("f_tempo")[m]
    cv2[m] = arb("f_early")[m]
    cv3[m] = arb("f_neutral")[m]
    df["cv_prior_gap"] = cv1
    df["cv_role_vol"] = cv2
    df["cv_rest_adv"] = cv3
    audit["realvig_yes_rows"] = int(len(df))
    audit["rows_dropped_nonfinite_or_zero_vig"] = int(n_before - len(df))
    audit["spread_proxy_max"] = SPREAD_MAX
    audit["spread_proxy_dropped"] = n_spread_drop
    audit["by_sport_season"] = {f"{k[0]}|{k[1]}": int(v)
                                for k, v in df.groupby(["sport", "season"]).size().items()}
    for fold in FOLDS:
        tr_seas, te_seas = fold["train"], fold["test"]
        audit[f"gid_overlap_{fold['name']}"] = int(
            len(set(df[df["season"] == te_seas]["gid"]) &
                set(df[df["season"].isin(tr_seas)]["gid"])))
    audit["sources_used"] = sorted(df["price_source"].unique().tolist())
    # NCAAB exact FFT team-score PMF (causal rolling box scores)
    ncaab_mask = df["sport"].eq("NCAAB").to_numpy()
    try:
        games_df = pd.read_parquet(CBB_GAMES)
        p_fft_ncaab = compute_ncaab_fft_p(df.loc[ncaab_mask].reset_index(drop=True), games_df)
        df["p_fft_ncaab"] = np.nan
        df.loc[ncaab_mask, "p_fft_ncaab"] = p_fft_ncaab
        audit["ncaab_fft_pmf"] = {
            "rows_total": int(ncaab_mask.sum()),
            "rows_with_pmf": int(np.isfinite(p_fft_ncaab).sum()),
            "method": "exact discrete FFT convolution of causal rolling team score PMFs (last 12 prior games)",
        }
    except Exception as exc:
        df["p_fft_ncaab"] = np.nan
        audit["ncaab_fft_pmf"] = {"error": str(exc)[:300]}
    log(f"hist YES real-vig rows={len(df)} sports={df.sport.value_counts().to_dict()}")
    return df.reset_index(drop=True), audit


def build_f3_panel():
    log("building F3 Dec-2026 real Kalshi panel from quote_time_log + results.jsonl ...")
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    con.execute("""
        CREATE TEMP TABLE res AS
        SELECT ticker, any_value(result) AS result
        FROM read_json_auto(?)
        WHERE result IN ('yes', 'no')
        GROUP BY ticker
    """, [str(RESULTS_JSONL)])
    n_results = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?)",
                                [str(RESULTS_JSONL)]).fetchone()[0])
    n_scalar = int(con.execute(
        "SELECT COUNT(*) FROM read_json_auto(?) WHERE result='scalar'",
        [str(RESULTS_JSONL)]).fetchone()[0])
    con.execute(f"""
        CREATE TEMP TABLE base AS
        WITH x AS (
          SELECT ticker, series, sport, game_key, game_start_utc, snapshot_ts_utc, snapshot_id,
                 CAST(minutes_to_tip AS DOUBLE) AS mtt, LOWER(side) AS side,
                 CAST(bid AS DOUBLE) AS bid, CAST(ask AS DOUBLE) AS ask,
                 CAST(yes_bid AS DOUBLE) AS yb, CAST(yes_ask AS DOUBLE) AS ya,
                 CAST(no_bid AS DOUBLE) AS nb, CAST(no_ask AS DOUBLE) AS na,
                 CAST(line AS DOUBLE) AS line, CAST(model_p AS DOUBLE) AS model_p,
                 CAST(yes_bid_size AS DOUBLE) AS ybs, CAST(yes_ask_size AS DOUBLE) AS yas,
                 CAST(volume AS DOUBLE) AS vol, CAST(open_interest AS DOUBLE) AS oi,
                 CAST(main_line_rank AS DOUBLE) AS mlr,
                 row_number() OVER (PARTITION BY ticker, LOWER(side)
                                    ORDER BY snapshot_ts_utc DESC, snapshot_id DESC) AS rn
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
          WHERE ticker IN (SELECT ticker FROM res)
            AND LOWER(side) IN ('yes', 'no')
            AND ask_valid AND pregame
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
    raw_all = con.execute("SELECT * FROM base").fetchdf()
    con.close()
    raw_all = raw_all[~raw_all["slate_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    raw_all = raw_all[raw_all["hit"].isin([0, 1]) & (raw_all["ask"] > 0)
                      & (raw_all["ask"] < 1) & (raw_all["bid"] > 0)].copy()
    raw_all["gid"] = raw_all["game_key"].astype(str)
    raw_all["date"] = raw_all["slate_date"].astype(str)
    raw_all = raw_all[~raw_all["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    gst = pd.to_datetime(raw_all["game_start_utc"], utc=True, errors="coerce")
    et_rec = gst.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    agree = float((et_rec == raw_all["slate_date"].astype(str)).mean()) if len(raw_all) else 0.0
    raw_all["side"] = raw_all["side"].str.lower()
    raw_all["hit"] = pd.to_numeric(raw_all["hit"], errors="coerce")
    for c in ["bid", "ask", "yb", "ya", "nb", "na", "line", "model_p", "mtt",
              "ybs", "yas", "vol", "oi", "mlr"]:
        raw_all[c] = pd.to_numeric(raw_all[c], errors="coerce")
    yes = raw_all[raw_all["side"] == "yes"].copy()
    yes["yes_mid"] = np.clip(0.5 * (yes["yb"] + yes["ya"]), 1e-4, 1 - 1e-4)
    yes = yes[yes["hit"].isin([0, 1]) & yes["yes_mid"].between(1e-4, 1 - 1e-4)].copy()
    yes["own_mid"] = yes["yes_mid"]
    # creative candidate variables (causal snapshot fields)
    yes["cv_quote_depth"] = np.log1p(yes["ybs"].fillna(0.0) + yes["yas"].fillna(0.0))
    yes["cv_quote_timing"] = yes["mtt"]
    yes["cv_spread_width"] = (yes["ask"] - yes["bid"]).clip(lower=0.0)
    both = raw_all.copy()
    both["own_ask"] = both["ask"]
    both["own_bid"] = both["bid"]
    both["own_mid"] = np.clip(0.5 * (both["own_bid"] + both["own_ask"]), 1e-4, 1 - 1e-4)
    both = add_fee_columns(both, "own_ask", "hit")
    cov = {
        "results_rows": n_results, "results_scalar_rows": n_scalar,
        "all_sides_rows": int(len(raw_all)), "all_sides_dates": int(raw_all["slate_date"].nunique()),
        "all_sides_tickers": int(raw_all["ticker"].nunique()),
        "date_min": str(raw_all["slate_date"].min()), "date_max": str(raw_all["slate_date"].max()),
        "et_slate_agree_rate": agree,
        "yes_legs": int(len(yes)), "yes_dates": int(yes["slate_date"].nunique()),
        "by_sport": {str(k): int(v) for k, v in raw_all.groupby("sport").size().items()},
        "by_sport_yes": {str(k): int(v) for k, v in yes.groupby("sport").size().items()},
        "by_series": {str(k): int(v) for k, v in yes["series"].value_counts().items()},
        "coverage_gate_15dates_23klegs": bool(yes["slate_date"].nunique() >= MIN_F3_DATES
                                             and len(yes) >= MIN_LEGS_GATE),
        "sports_with_settled_results": sorted(yes["sport"].dropna().unique().tolist()),
        "sports_absent": [s for s in ["NBA", "NFL", "NHL", "NCAAB"]
                          if s not in set(yes["sport"].dropna().unique())],
        "nov2830_rows": int(raw_all["date"].str.slice(5, 10).isin(NOV_EXCL).sum()),
        "price_source": "real Kalshi asks (quote_time_log) joined to results.jsonl; spread<=0.05",
    }
    log(f"F3 YES legs={len(yes)} dates={yes['slate_date'].nunique()} gate={cov['coverage_gate_15dates_23klegs']}")
    return yes.reset_index(drop=True), both.reset_index(drop=True), cov


def load_shadow_sim():
    log("loading fbq404_work/shadow_sim.parquet (maker diagnostic) ...")
    s = pd.read_parquet(SHADOW_SIM)
    s["date"] = s["slate_date"].astype(str)
    for c in ["bid", "ask", "L", "spread", "hit", "model_p", "min_side_ask_pretip", "minutes_to_tip"]:
        if c in s.columns:
            s[c] = pd.to_numeric(s[c], errors="coerce")
    s["mid"] = np.clip(0.5 * (s["bid"] + s["ask"]), 1e-4, 1 - 1e-4)
    s["L_bid"] = [MS.passive_limit(b, a, "bid") for b, a in zip(s["bid"], s["ask"])]
    s["fill_bid"] = (s["min_side_ask_pretip"].to_numpy(float) <= s["L_bid"].to_numpy(float) + 1e-9)
    audit = {
        "rows": int(len(s)), "et_dates": int(s["slate_date"].nunique()),
        "date_min": str(s["date"].min()), "date_max": str(s["date"].max()),
        "by_sport": {str(k): int(v) for k, v in s.groupby("sport").size().items()},
        "min_15_et_dates_met": bool(s["slate_date"].nunique() >= MIN_F3_DATES),
        "note": "shadow_sim has 10 ET dates (<15): maker results are diagnostic only, never an EDGE basis",
    }
    return s.reset_index(drop=True), audit


# ===========================================================================
# Cell builders
# ===========================================================================
def make_cell(tag, family, fold, sport, stat, band, m, y, p_model, p_mid, p_blend,
              gid, date, seed_i, do_model_vs_mid=True):
    y = np.asarray(y, float)[m]
    p_model = np.clip(np.asarray(p_model, float), 0.01, 0.99)[m]
    p_mid = np.clip(np.asarray(p_mid, float), 1e-6, 1 - 1e-6)[m]
    p_blend = np.clip(np.asarray(p_blend, float), 1e-6, 1 - 1e-6)[m]
    g = np.asarray(gid)[m]
    dt = np.asarray(date)[m]
    n = int(len(y))
    cell = {"cell": tag, "family": family, "fold": fold, "sport": sport, "stat": stat,
            "band": band, "n": n, "n_gid": int(len(set(g.tolist()))),
            "n_dates": int(len(set(dt.tolist()))),
            "model": metrics(y, p_model), "mid": metrics(y, p_mid),
            "blend": metrics(y, p_blend)}
    if n < MIN_CELL_N:
        cell["insufficient"] = True
        return cell
    cell["boot_shrink"] = cluster_boot_paired(y, p_blend, p_model, g, dt,
                                              seed=SEED_BOOT + 977 * seed_i)
    cell["boot_vs_mid"] = cluster_boot_paired(y, p_blend, p_mid, g, dt,
                                              seed=SEED_BOOT + 977 * seed_i + 5)
    if do_model_vs_mid:
        cell["boot_model_vs_mid"] = cluster_boot_paired(y, p_model, p_mid, g, dt,
                                                        seed=SEED_BOOT + 977 * seed_i + 9)
    cell["beta_edge"] = beta_edge_stats(y, p_mid, p_model, g, dt, x_mode="prob",
                                        seed=SEED_BOOT + 977 * seed_i + 13)
    cell["evalue"] = evalue_mixture(y, p_mid, p_model)
    tids = {
        "beta": f"{tag}|beta", "beta_e": f"{tag}|beta_e",
        "shrink_brier": f"{tag}|shrink_brier", "shrink_ll": f"{tag}|shrink_ll",
        "mid_brier": f"{tag}|mid_brier", "mid_ll": f"{tag}|mid_ll",
    }
    if do_model_vs_mid:
        tids["raw_mid_brier"] = f"{tag}|raw_mid_brier"
        tids["raw_mid_ll"] = f"{tag}|raw_mid_ll"
    cell["test_ids"] = tids
    return cell


def run_hist_wf(hist):
    log("running strictly causal F1/F2 walk-forward models + beta_edge audit ...")
    cells, skipped, model_meta = [], [], {}
    creative_cells = []
    all_test_frames = []
    seed_i = 0
    for fold in FOLDS:
        fn = fold["name"]
        tr_all = hist[hist["season"].isin(fold["train"])]
        te_all = hist[hist["season"] == fold["test"]]
        fold_test_rows = []
        fold_arrays = {k: [] for k in ["y", "p_model", "p_mid", "p_blend", "gid", "date"]}
        for sp in ["NBA", "NFL", "NHL", "NCAAB"]:
            tr = tr_all[tr_all["sport"] == sp].copy().reset_index(drop=True)
            te = te_all[te_all["sport"] == sp].copy().reset_index(drop=True)
            if len(tr) < 500 or len(te) < 500:
                skipped.append({"fold": fn, "sport": sp, "train_n": int(len(tr)),
                                "test_n": int(len(te)),
                                "reason": "insufficient train/test rows (NCAAB has no 2023-24 real-vig rows)"})
                continue
            p_fft_tr, p_fft_te, fft_info = attach_fft_fold(sp, tr, te)
            ok_tr = (np.isfinite(p_fft_tr) & np.isfinite(tr["f_mean"].to_numpy(float))
                     if sp == "NBA" else np.isfinite(p_fft_tr))
            tr = tr[ok_tr].reset_index(drop=True)
            p_fft_tr = p_fft_tr[ok_tr]
            ok_te = (np.isfinite(p_fft_te) & np.isfinite(te["f_mean"].to_numpy(float))
                     if sp == "NBA" else np.isfinite(p_fft_te))
            te = te[ok_te].reset_index(drop=True)
            p_fft_te = p_fft_te[ok_te]
            if len(tr) < 300 or len(te) < 300:
                skipped.append({"fold": fn, "sport": sp, "train_n": int(len(tr)),
                                "test_n": int(len(te)),
                                "reason": "too few rows with causal FFT PMF coverage"})
                continue
            model = train_main_model(tr, sp, p_fft_tr)
            p_main_tr = predict_main_model(model, tr, p_fft_tr)
            p_main_te = predict_main_model(model, te, p_fft_te)
            fair_tr = tr["fair"].to_numpy(float)
            fair_te = te["fair"].to_numpy(float)
            y_tr = tr["hit"].to_numpy(float)
            y_te = te["hit"].to_numpy(float)
            # causal optimal shrinkage w* fitted on training fold only
            w_tr = fit_shrink_w(y_tr, fair_tr, p_main_tr)
            lm_tr = logit(np.clip(fair_tr, 1e-4, 1 - 1e-4))
            lm_te = logit(np.clip(fair_te, 1e-4, 1 - 1e-4))
            lp_tr = logit(np.clip(p_main_tr, 1e-4, 1 - 1e-4))
            lp_te = logit(np.clip(p_main_te, 1e-4, 1 - 1e-4))
            p_blend_te = _sig(lm_te + w_tr * (lp_te - lm_te))
            # diagnostic optimal w on test (OOS) for audit
            w_te = fit_shrink_w(y_te, fair_te, p_main_te)
            model_meta[f"{fn}_{sp}"] = {
                "fold": fn, "sport": sp, "train_n": int(len(tr)), "test_n": int(len(te)),
                "l2": model["l2"], "n_features": len(model["names"]),
                "fft": fft_info, "w_star_train": w_tr, "w_star_test_diag": w_te,
                "main_brier_test": float(np.mean((np.clip(p_main_te, 0.01, 0.99) - y_te) ** 2)),
                "mid_brier_test": float(np.mean((fair_te - y_te) ** 2)),
                "blend_brier_test": float(np.mean((p_blend_te - y_te) ** 2)),
            }
            gid_te = te["gid"].astype(str).to_numpy()
            date_te = te["date"].astype(str).to_numpy()
            # collect test rows for preds artifact
            fold_test_rows.append(pd.DataFrame({
                "fold": fn, "sport": sp, "stat": te["market"].astype(str).to_numpy(),
                "date": date_te, "gid": gid_te,
                "p_model": np.clip(p_main_te, 0.01, 0.99),
                "p_market": np.clip(fair_te, 1e-6, 1 - 1e-6),
                "p_blend": p_blend_te, "outcome": y_te.astype(int),
            }))
            fold_arrays["y"].append(y_te)
            fold_arrays["p_model"].append(p_main_te)
            fold_arrays["p_mid"].append(fair_te)
            fold_arrays["p_blend"].append(p_blend_te)
            fold_arrays["gid"].append(gid_te)
            fold_arrays["date"].append(date_te)
            # sport x band cells
            for band_name, lo, hi in BANDS:
                m = (fair_te >= lo) & (fair_te <= hi)
                seed_i += 1
                cell = make_cell(f"{fn}_{sp}_{band_name}", "HIST", fn, sp,
                                 "ALL", band_name, m, y_te, p_main_te, fair_te,
                                 p_blend_te, gid_te, date_te, seed_i)
                cell["w_star_train"] = w_tr
                cells.append(cell)
            # stat x band slice cells (n>=200)
            for mk in sorted(pd.Series(te["market"].astype(str)).unique()):
                mm = (te["market"].astype(str).to_numpy() == mk)
                for band_name, lo, hi in BANDS:
                    if band_name not in PRIMARY_BANDS:
                        continue
                    m = mm & (fair_te >= lo) & (fair_te <= hi)
                    if m.sum() < MIN_CELL_N:
                        continue
                    seed_i += 1
                    cell = make_cell(f"{fn}_{sp}_{mk}_{band_name}", "HIST_STAT", fn, sp,
                                     mk, band_name, m, y_te, p_main_te, fair_te,
                                     p_blend_te, gid_te, date_te, seed_i)
                    cells.append(cell)
            # creative candidate variables tested walk-forward (train fit -> test eval)
            for cv in CV_HIST:
                cv_tr = pd.to_numeric(tr[cv], errors="coerce").to_numpy(float)
                cv_te = pd.to_numeric(te[cv], errors="coerce").to_numpy(float)
                med = float(np.nanmedian(cv_tr)) if np.isfinite(cv_tr).any() else 0.0
                cv_tr = np.where(np.isfinite(cv_tr), cv_tr, med)
                cv_te = np.where(np.isfinite(cv_te), cv_te, med)
                if np.std(cv_tr) < 1e-9:
                    continue
                a_cv = np.polyfit(lm_tr, cv_tr, 1)
                r_tr = cv_tr - (a_cv[0] * lm_tr + a_cv[1])
                r_te = cv_te - (a_cv[0] * lm_te + a_cv[1])
                sd_r = float(np.std(r_tr))
                if sd_r < 1e-9:
                    continue
                r_tr = r_tr / sd_r
                r_te = r_te / sd_r
                x_tr = p_main_tr - fair_tr
                x_te = p_main_te - fair_te
                b_wo, _ = fit_logit_offset_fast(y_tr, lm_tr,
                                                np.column_stack([np.ones(len(tr)), x_tr]))
                b_w, _ = fit_logit_offset_fast(y_tr, lm_tr,
                                                np.column_stack([np.ones(len(tr)), x_tr, r_tr]))
                p_wo = _sig(lm_te + b_wo[0] + b_wo[1] * x_te)
                p_w = _sig(lm_te + b_w[0] + b_w[1] * x_te + b_w[2] * r_te)
                for band_name, lo, hi in BANDS:
                    if band_name not in PRIMARY_BANDS:
                        continue
                    m = (fair_te >= lo) & (fair_te <= hi)
                    if m.sum() < MIN_CELL_N:
                        continue
                    seed_i += 1
                    boot = cluster_boot_paired(y_te[m], p_w[m], p_wo[m], gid_te[m], date_te[m],
                                               seed=SEED_BOOT + 977 * seed_i + 3)
                    uid = f"{fn}_{sp}_{cv}_{band_name}"
                    cc = {"cell": uid, "family": "HIST_CV", "fold": fn, "sport": sp,
                          "cv": cv, "band": band_name, "n": int(m.sum()),
                          "gamma_train": float(b_w[2]), "boot_brier": boot,
                          "p_cons_brier": boot["p_cons"]["d_brier"],
                          "test_ids": {"cv_brier": f"{uid}|cv_brier"}}
                    creative_cells.append(cc)
                    cells.append(cc)
        all_test_frames.extend(fold_test_rows)
        # pooled sport='ALL' x band cells across sports for this fold
        if fold_arrays["y"]:
            fy = np.concatenate(fold_arrays["y"])
            fpm = np.concatenate(fold_arrays["p_model"])
            fmid = np.concatenate(fold_arrays["p_mid"])
            fpbl = np.concatenate(fold_arrays["p_blend"])
            fgid = np.concatenate(fold_arrays["gid"])
            fdate = np.concatenate(fold_arrays["date"])
            for band_name, lo, hi in BANDS:
                m = (fmid >= lo) & (fmid <= hi)
                seed_i += 1
                cell = make_cell(f"{fn}_ALL_{band_name}", "HIST", fn, "ALL",
                                 "ALL", band_name, m, fy, fpm, fmid,
                                 fpbl, fgid, fdate, seed_i)
                cells.append(cell)
    log(f"hist WF cells={len(cells)} skipped={len(skipped)}")
    return {"cells": cells, "skipped": skipped, "model_meta": model_meta,
            "creative_cells": creative_cells, "test_frames": all_test_frames}


def run_f3_eval(f3_yes):
    log("running F3 causal online shrinkage + beta_edge audit vs Kalshi mid ...")
    d = f3_yes[f3_yes["model_p"].notna()].copy().reset_index(drop=True)
    for c in ["yes_mid", "model_p", "hit", "mtt", "yb", "ya", "ask", "bid"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["model_raw"] = np.clip(d["model_p"].to_numpy(float), 0.01, 0.99)
    d["lm"] = logit(np.clip(d["yes_mid"].to_numpy(float), 1e-4, 1 - 1e-4))
    d["lpm"] = logit(np.clip(d["model_raw"].to_numpy(float), 1e-4, 1 - 1e-4))
    d["y"] = d["hit"].to_numpy(float)
    d = d.sort_values(["slate_date", "game_key", "ticker"]).reset_index(drop=True)
    dates = sorted(d["slate_date"].astype(str).unique())
    w_pred = np.full(len(d), np.nan)
    steps = []
    for dt in dates:
        prior = d[d["slate_date"].astype(str) < dt]
        te_idx = d.index[d["slate_date"].astype(str) == dt].to_numpy()
        if len(te_idx) == 0:
            continue
        if prior["slate_date"].nunique() < 3 or len(prior) < 300:
            continue
        w_hat = fit_shrink_w(prior["y"].to_numpy(float),
                             prior["yes_mid"].to_numpy(float),
                             prior["model_raw"].to_numpy(float))
        w_pred[te_idx] = w_hat
        try:
            bs = beta_edge_stats(prior["y"].to_numpy(float),
                                 prior["yes_mid"].to_numpy(float),
                                 prior["model_raw"].to_numpy(float),
                                 prior["game_key"].astype(str).to_numpy(),
                                 prior["slate_date"].astype(str).to_numpy(),
                                 x_mode="prob", bootstrap=False)
        except Exception:
            bs = {}
        steps.append({"date": str(dt), "prior_n": int(len(prior)),
                      "prior_dates": int(prior["slate_date"].nunique()),
                      "w_star_prior": float(w_hat),
                      "beta_prior": bs.get("beta"),
                      "beta_p_prior": bs.get("p_cons"),
                      "n_test": int(len(te_idx))})
    d["w_prior"] = w_pred
    d["eval_mask"] = np.isfinite(w_pred)
    d["p_blend"] = np.where(d["eval_mask"],
                            _sig(d["lm"].to_numpy(float)
                                 + np.nan_to_num(w_pred, nan=0.0)
                                 * (d["lpm"].to_numpy(float) - d["lm"].to_numpy(float))),
                            np.nan)
    ev = d[d["eval_mask"]].copy().reset_index(drop=True)
    cells = []
    seed_i = 5000
    y = ev["y"].to_numpy(float)
    p_mid = ev["yes_mid"].to_numpy(float)
    p_model = ev["model_raw"].to_numpy(float)
    p_blend = ev["p_blend"].to_numpy(float)
    gid = ev["game_key"].astype(str).to_numpy()
    date = ev["slate_date"].astype(str).to_numpy()
    sp_arr = ev["sport"].astype(str).to_numpy()
    ser_arr = ev["series"].astype(str).to_numpy()
    for sp_lab in ["ALL", "NBA", "NCAAB", "NHL"]:
        for band_name, lo, hi in BANDS:
            m = (p_mid >= lo) & (p_mid <= hi)
            if sp_lab != "ALL":
                m = m & (sp_arr == sp_lab)
            seed_i += 1
            cell = make_cell(f"F3_{sp_lab}_{band_name}", "F3", "F3", sp_lab, "ALL",
                             band_name, m, y, p_model, p_mid, p_blend, gid, date, seed_i)
            if not cell.get("insufficient"):
                cell["mean_w_prior"] = float(np.mean(ev.loc[m, "w_prior"].to_numpy(float)))
            cells.append(cell)
    # series x band slices
    for ser in sorted(pd.Series(ser_arr).unique()):
        for band_name, lo, hi in BANDS:
            if band_name not in PRIMARY_BANDS:
                continue
            m = (ser_arr == ser) & (p_mid >= lo) & (p_mid <= hi)
            if m.sum() < MIN_CELL_N:
                continue
            seed_i += 1
            cell = make_cell(f"F3_{ser}_{band_name}", "F3_SERIES", "F3", "ALL", ser,
                             band_name, m, y, p_model, p_mid, p_blend, gid, date, seed_i)
            cells.append(cell)
    # creative variables: causal expanding-date residualized logistic additions
    creative_cells = run_f3_creative(ev, seed_i + 700)
    for cc in creative_cells:
        cells.append(cc)
    audit = {
        "model_p_rows": int(len(d)), "eval_rows": int(len(ev)),
        "eval_dates": int(ev["slate_date"].nunique()),
        "eval_date_min": str(ev["slate_date"].min()) if len(ev) else None,
        "eval_date_max": str(ev["slate_date"].max()) if len(ev) else None,
        "warmup_dates": int(d["slate_date"].nunique() - ev["slate_date"].nunique()),
        "by_sport_eval": {str(k): int(v) for k, v in ev.groupby("sport").size().items()},
        "fit_steps": steps,
        "causal_shrinkage": "w* fitted by logistic MLE with offset logit(yes_mid) on strictly prior ET dates (min 3 dates, 300 rows)",
        "w_all_diag": fit_shrink_w(y, p_mid, p_model),
    }
    log(f"F3 eval rows={len(ev)} dates={audit['eval_dates']} cells={len(cells)}")
    return {"cells": cells, "frame": ev, "audit": audit, "creative_cells": creative_cells}


def run_f3_creative(ev, seed_start):
    """Walk-forward creative CV tests on F3 eval rows (causal prior-date fit)."""
    log("running F3 walk-forward creative candidate variable tests ...")
    out = []
    d = ev.sort_values(["slate_date", "game_key", "ticker"]).reset_index(drop=True)
    dates = sorted(d["slate_date"].astype(str).unique())
    y = d["y"].to_numpy(float)
    lm = logit(np.clip(d["yes_mid"].to_numpy(float), 1e-4, 1 - 1e-4))
    x = d["model_raw"].to_numpy(float) - d["yes_mid"].to_numpy(float)
    gid = d["game_key"].astype(str).to_numpy()
    dt = d["slate_date"].astype(str).to_numpy()
    sp_arr = d["sport"].astype(str).to_numpy()
    mid = d["yes_mid"].to_numpy(float)
    seed_i = seed_start
    for cv in CV_F3:
        raw = pd.to_numeric(d[cv], errors="coerce").to_numpy(float)
        p_with = np.full(len(d), np.nan)
        p_wo = np.full(len(d), np.nan)
        gammas = []
        for day in dates:
            prior_m = dt < day
            te_m = dt == day
            if prior_m.sum() < 300 or len(set(dt[prior_m])) < 3 or te_m.sum() == 0:
                continue
            cvp = raw[prior_m]
            med = float(np.nanmedian(cvp)) if np.isfinite(cvp).any() else 0.0
            cvp = np.where(np.isfinite(cvp), cvp, med)
            cvt = raw[te_m]
            cvt = np.where(np.isfinite(cvt), cvt, med)
            if np.std(cvp) < 1e-9:
                continue
            a_cv = np.polyfit(lm[prior_m], cvp, 1)
            rp = cvp - (a_cv[0] * lm[prior_m] + a_cv[1])
            rt = cvt - (a_cv[0] * lm[te_m] + a_cv[1])
            sd = float(np.std(rp))
            if sd < 1e-9:
                continue
            rp = rp / sd
            rt = rt / sd
            Xwo = np.column_stack([np.ones(int(prior_m.sum())), x[prior_m]])
            Xw = np.column_stack([np.ones(int(prior_m.sum())), x[prior_m], rp])
            bwo, _ = fit_logit_offset_fast(y[prior_m], lm[prior_m], Xwo)
            bw, _ = fit_logit_offset_fast(y[prior_m], lm[prior_m], Xw)
            p_wo[te_m] = _sig(lm[te_m] + bwo[0] + bwo[1] * x[te_m])
            p_with[te_m] = _sig(lm[te_m] + bw[0] + bw[1] * x[te_m] + bw[2] * rt)
            gammas.append(float(bw[2]))
        ok = np.isfinite(p_with) & np.isfinite(p_wo)
        if ok.sum() < 500:
            continue
        for sp_lab in ["ALL", "NBA", "NCAAB", "NHL"]:
            for band_name, lo, hi in BANDS:
                if band_name not in PRIMARY_BANDS:
                    continue
                m = ok & (mid >= lo) & (mid <= hi)
                if sp_lab != "ALL":
                    m = m & (sp_arr == sp_lab)
                if m.sum() < MIN_CELL_N:
                    continue
                seed_i += 1
                boot = cluster_boot_paired(y[m], p_with[m], p_wo[m], gid[m], dt[m],
                                           seed=SEED_BOOT + 977 * seed_i + 7)
                uid = f"F3_{sp_lab}_{cv}_{band_name}"
                cc = {"cell": uid, "family": "F3_CV", "fold": "F3", "sport": sp_lab,
                      "cv": cv, "band": band_name, "n": int(m.sum()),
                      "gamma_avg": float(np.mean(gammas)) if gammas else None,
                      "boot_brier": boot,
                      "p_cons_brier": boot["p_cons"]["d_brier"],
                      "test_ids": {"cv_brier": f"{uid}|cv_brier"}}
                out.append(cc)
    log(f"F3 creative cells={len(out)}")
    return out


# ===========================================================================
# F3 ROI and maker diagnostic
# ===========================================================================
def run_f3_roi(f3_both, ev):
    log("running F3 real-ask taker ROI arms (exact ceil fees, DNP excluded) ...")
    pmap = dict(zip(ev["ticker"].astype(str), ev["p_blend"].to_numpy(float)))
    eval_dates = set(ev["slate_date"].astype(str).unique())
    both = f3_both[f3_both["ticker"].astype(str).isin(pmap)
                   & f3_both["slate_date"].astype(str).isin(eval_dates)].copy()
    both["p_yes"] = both["ticker"].astype(str).map(pmap)
    both["p_side"] = np.where(both["side"].astype(str) == "yes",
                              both["p_yes"], 1.0 - both["p_yes"])
    both["edge"] = both["p_side"].to_numpy(float) - both["p_eff"].to_numpy(float)
    out = {"eval_dates": int(len(eval_dates)), "eval_tickers": int(len(pmap)),
           "both_side_rows": int(len(both)), "arms": {}}
    per_ticker = both.sort_values("edge", ascending=False).drop_duplicates("ticker", keep="first")
    out["edge_diag"] = {
        "n_ticker_sides": int(len(both)),
        "tickers": int(both["ticker"].nunique()),
        "max_best_edge": float(per_ticker["edge"].max()) if len(per_ticker) else None,
        "mean_best_edge": float(per_ticker["edge"].mean()) if len(per_ticker) else None,
        "n_edge_gt_0": int((per_ticker["edge"] > 0).sum()),
        "n_edge_gt_minus1c": int((per_ticker["edge"] > -0.01).sum()),
        "note": "edge = p_blend_side - (ask_side + exact ceil taker fee); >0 required to trade",
    }
    arms = {
        "EDGE_SELECT": per_ticker[per_ticker["edge"] > 0].copy(),
        "FAVORED_ONE_SIDE": both.sort_values(["own_mid", "ticker"], ascending=[False, True])
        .drop_duplicates("ticker", keep="first"),
        "ALL_YES_SIDE": both[both["side"].astype(str) == "yes"].copy(),
        "ALL_SIDES": both.copy(),
    }
    formal = []
    for nm, dd in arms.items():
        if len(dd) < 10:
            out["arms"][nm] = {"n": int(len(dd)), "insufficient": True}
            continue
        ro = cluster_boot_roi(dd["profit"].to_numpy(float), dd["cost"].to_numpy(float),
                              dd["gid"].astype(str).to_numpy(),
                              dd["slate_date"].astype(str).to_numpy(),
                              seed=SEED_BOOT + 555)
        ro["mean_ask"] = float(np.mean(dd["own_ask"].to_numpy(float)))
        ro["mean_hit"] = float(np.mean(dd["hit"].to_numpy(float)))
        ro["n_dates"] = int(dd["slate_date"].nunique())
        ro["by_sport"] = {str(k): int(v) for k, v in dd.groupby("sport").size().items()}
        ro["arm"] = nm
        out["arms"][nm] = ro
        formal.append({"cell": f"F3_ROI_{nm}", "family": "F3_ROI", "fold": "F3",
                       "sport": "ALL", "stat": "ALL", "band": "ALL", "n": int(len(dd)),
                       "roi": ro, "test_ids": {"roi": f"F3_ROI_{nm}|roi"}})
    return out, formal


def run_maker_diag(shadow, w_global):
    log("running maker fill-conditional diagnostic on shadow_sim (10 ET dates) ...")
    s = shadow.copy()
    s["model_p"] = pd.to_numeric(s["model_p"], errors="coerce").clip(0.01, 0.99)
    s = s[s["model_p"].notna()].copy()
    lm = logit(np.clip(s["mid"].to_numpy(float), 1e-4, 1 - 1e-4))
    lp = logit(np.clip(s["model_p"].to_numpy(float), 1e-4, 1 - 1e-4))
    s["p_shrunk"] = _sig(lm + w_global * (lp - lm))
    out = {"et_dates": int(s["slate_date"].nunique()),
           "maker_claim_allowed": bool(s["slate_date"].nunique() >= MIN_F3_DATES),
           "w_global_applied": float(w_global),
           "note": "shadow_sim has 10 ET dates (<15): diagnostic only, no maker ROI/EDGE claim",
           "arms": {}}
    # all-row diagnostic + shrinkage-gated subset (shrunk model still prefers this side)
    gate = (s["p_shrunk"].to_numpy(float) - s["mid"].to_numpy(float)) > 0.01
    for nm, dd in [("ALL", s), ("SHRINK_DELTA_GT_1C", s[gate].copy())]:
        if len(dd) < 50:
            out["arms"][nm] = {"n": int(len(dd)), "insufficient": True}
            continue
        try:
            st = MS.cell_stats(dd, "L_bid", "fill_bid", B=min(B_BOOT, 2000),
                               seed=SEED_BOOT + 777, rate=MS.FEE_MAKER_RATE)
            out["arms"][nm] = st
        except Exception as exc:
            out["arms"][nm] = {"error": str(exc)[:300]}
    return out


# ===========================================================================
# Multiplicity, FDP control, verdict
# ===========================================================================
def apply_multiplicity(cells):
    tests, pvals = [], []
    for c in cells:
        tids = c.get("test_ids", {})
        if c.get("family") in ("HIST", "HIST_STAT", "F3", "F3_SERIES"):
            if c.get("insufficient"):
                continue
            be = c.get("beta_edge", {})
            if be.get("p_cons") is not None:
                tests.append(tids.get("beta", c["cell"] + "|beta"))
                pvals.append(float(be["p_cons"]))
            evl = c.get("evalue", {})
            if evl.get("p_evalue") is not None:
                tests.append(tids.get("beta_e", c["cell"] + "|beta_e"))
                pvals.append(float(evl["p_evalue"]))
            for key, bk, met in [("shrink_brier", "boot_shrink", "d_brier"),
                                 ("shrink_ll", "boot_shrink", "d_ll"),
                                 ("mid_brier", "boot_vs_mid", "d_brier"),
                                 ("mid_ll", "boot_vs_mid", "d_ll"),
                                 ("raw_mid_brier", "boot_model_vs_mid", "d_brier"),
                                 ("raw_mid_ll", "boot_model_vs_mid", "d_ll")]:
                bb = c.get(bk)
                if bb and bb.get("p_cons", {}).get(met) is not None:
                    tests.append(tids.get(key, c["cell"] + "|" + key))
                    pvals.append(float(bb["p_cons"][met]))
        elif c.get("family") in ("HIST_CV", "F3_CV"):
            if c.get("p_cons_brier") is not None:
                tests.append(tids.get("cv_brier", c["cell"] + "|cv_brier"))
                pvals.append(float(c["p_cons_brier"]))
        elif c.get("family") == "F3_ROI":
            ro = c.get("roi", {})
            if ro.get("p_cons") is not None:
                tests.append(tids.get("roi", c["cell"] + "|roi"))
                pvals.append(float(ro["p_cons"]))
    q = bh_adjust(pvals)
    h = holm_adjust(pvals)
    qmap = {n: float(qi) for n, qi in zip(tests, q)}
    hmap = {n: float(hi) for n, hi in zip(tests, h)}
    for c in cells:
        tids = c.get("test_ids", {})
        for k, uid in tids.items():
            if uid in qmap:
                c["q_" + k] = qmap[uid]
                if k in ("shrink_brier", "shrink_ll", "mid_brier", "mid_ll",
                         "raw_mid_brier", "raw_mid_ll", "cv_brier"):
                    c["holm_" + k] = hmap[uid]
        if c.get("family") == "F3_ROI" and "q_roi" in c:
            c["roi"]["q"] = c["q_roi"]
            c["roi"]["ci_pos"] = c["roi"].get("ci_pos")
    return {"n_tests": len(tests), "tests": tests,
            "pvals": [float(x) for x in pvals],
            "qvals": [float(x) for x in q], "holm": [float(x) for x in h],
            "n_bh_le_005": int(np.sum(q <= 0.05)) if len(q) else 0,
            "n_holm_le_005": int(np.sum(h <= 0.05)) if len(h) else 0}


def run_fdp_control(ev, cells):
    """False-promotion FDP: outcome-permutation null + cross-fold consistency."""
    log("running false-promotion FDP controls ...")
    # Null permutation on F3 primary sport x band cells (bands 35-70, 80-95)
    y0 = ev["y"].to_numpy(float).copy()
    mid = ev["yes_mid"].to_numpy(float)
    pm = ev["model_raw"].to_numpy(float)
    gid = ev["game_key"].astype(str).to_numpy()
    dt = ev["slate_date"].astype(str).to_numpy()
    sp = ev["sport"].astype(str).to_numpy()
    cells_def = []
    for sp_lab in ["ALL", "NBA", "NCAAB", "NHL"]:
        for band_name, lo, hi in BANDS:
            if band_name not in PRIMARY_BANDS:
                continue
            m = (mid >= lo) & (mid <= hi)
            if sp_lab != "ALL":
                m = m & (sp == sp_lab)
            if m.sum() >= MIN_CELL_N:
                cells_def.append((f"{sp_lab}_{band_name}", m))
    rng = np.random.default_rng(SEED + 9001)
    # group codes for within sport-date permutation
    grp = pd.Series([f"{a}|{b}" for a, b in zip(sp, dt)])
    gcodes, gC = _codes(grp.to_numpy())
    fdp_vals, r_vals, v_vals, unc_fpr = [], [], [], []
    unc_rej, unc_tot = 0, 0
    for b in range(N_PERM):
        yp = y0.copy()
        for cc in range(gC):
            idx = np.where(gcodes == cc)[0]
            if len(idx) > 1:
                yp[idx] = yp[rng.permutation(idx)]
        pcs, bets = [], []
        for nm, m in cells_def:
            try:
                bs = beta_edge_stats(yp[m], mid[m], pm[m], gid[m], dt[m],
                                     x_mode="prob", bootstrap=False)
                p = bs.get("p_cons")
                bt = bs.get("beta")
            except Exception:
                p, bt = None, None
            if p is not None:
                pcs.append(float(p))
                bets.append(bt)
                unc_tot += 1
                if p <= 0.05:
                    unc_rej += 1
        if not pcs:
            continue
        q = bh_adjust(pcs)
        rej = (q <= 0.05) & (np.asarray(bets, float) > 0)
        R = int(rej.sum())
        r_vals.append(R)
        v_vals.append(R)  # all discoveries are false under permutation null
        fdp_vals.append(R / max(R, 1))
    out = {
        "n_perm": int(N_PERM),
        "n_cells": int(len(cells_def)),
        "null_mean_fdp_v_over_max_r1": float(np.mean(fdp_vals)) if fdp_vals else 0.0,
        "null_prob_any_promotion": float(np.mean(np.asarray(r_vals) > 0)) if r_vals else 0.0,
        "null_mean_promotions_per_perm": float(np.mean(r_vals)) if r_vals else 0.0,
        "null_uncorrected_p_le_005_rate": float(unc_rej / max(unc_tot, 1)) if unc_tot else None,
        "note": "permutation null: y shuffled within sport x ET date; BH q<=0.05 & beta>0 promotion gate; all null discoveries are false",
    }
    # cross-fold FDP: hist promoted cells (F1/F2) not confirmed in F3
    def promoted(c):
        be = c.get("beta_edge", {})
        return bool((not c.get("insufficient")) and be.get("beta")
                    and be.get("beta_ci_pos_conservative")
                    and c.get("q_beta") is not None and c["q_beta"] <= 0.05)
    hist_pr = [c for c in cells if c.get("family") == "HIST" and c.get("sport") != "ALL"
               and promoted(c)]
    f3_map = {(c.get("sport"), c.get("band")): c for c in cells
              if c.get("family") == "F3" and not c.get("insufficient")}
    if hist_pr:
        conf = 0
        details = []
        for c in hist_pr:
            f3c = f3_map.get((c["sport"], c["band"]))
            ok = bool(f3c is not None and promoted(f3c))
            conf += int(ok)
            details.append({"hist_cell": c["cell"], "f3_cell": f3c["cell"] if f3c else None,
                            "f3_confirmed": ok})
        out["crossfold_hist_promoted"] = int(len(hist_pr))
        out["crossfold_f3_confirmed"] = int(conf)
        out["crossfold_fdp"] = float(1.0 - conf / len(hist_pr))
        out["crossfold_details"] = details
    else:
        out["crossfold_hist_promoted"] = 0
        out["crossfold_f3_confirmed"] = 0
        out["crossfold_fdp"] = 0.0
        out["crossfold_details"] = []
    out["fdp_pass_le_5pct"] = bool(out["null_mean_fdp_v_over_max_r1"] <= 0.05
                                   and out["crossfold_fdp"] <= 0.05)
    return out


def compute_verdict(cells, f3_cov, fdp, f3_roi):
    def cell_by(family, sport, band, fold=None, stat="ALL"):
        for c in cells:
            if (c.get("family") == family and c.get("sport") == sport
                    and c.get("band") == band and c.get("stat") == stat
                    and (fold is None or c.get("fold") == fold)):
                return c
        return None

    def beta_ok(c):
        if not c or c.get("insufficient"):
            return False
        be = c.get("beta_edge", {})
        return bool(be.get("beta_ci_pos_conservative")
                    and c.get("q_beta") is not None and c["q_beta"] <= 0.05)

    def shrink_ok(c):
        if not c or c.get("insufficient"):
            return False
        bs = c.get("boot_shrink")
        if not bs:
            return False
        return bool(bs.get("ci_excl0", {}).get("d_brier")
                    and bs.get("ci_excl0", {}).get("d_ll")
                    and c.get("q_shrink_brier") is not None and c["q_shrink_brier"] <= 0.05
                    and c.get("q_shrink_ll") is not None and c["q_shrink_ll"] <= 0.05)

    def mid_ok(c):
        if not c or c.get("insufficient"):
            return False
        bs = c.get("boot_vs_mid")
        if not bs:
            return False
        return bool(bs.get("ci_excl0", {}).get("d_brier")
                    and bs.get("ci_excl0", {}).get("d_ll")
                    and c.get("q_mid_brier") is not None and c["q_mid_brier"] <= 0.05
                    and c.get("q_mid_ll") is not None and c["q_mid_ll"] <= 0.05)

    f3_beta_cells = [cell_by("F3", "ALL", b, fold="F3") for b in PRIMARY_BANDS]
    f3_beta_ok = bool(f3_beta_cells and all(c is not None for c in f3_beta_cells)
                      and all(beta_ok(c) for c in f3_beta_cells))
    hist_f1 = [c for c in cells if c.get("family") == "HIST" and c.get("fold") == "F1"
               and c.get("sport") == "ALL" and c.get("band") in PRIMARY_BANDS
               and not c.get("insufficient")]
    hist_f2 = [c for c in cells if c.get("family") == "HIST" and c.get("fold") == "F2"
               and c.get("sport") == "ALL" and c.get("band") in PRIMARY_BANDS
               and not c.get("insufficient")]
    hist_beta_ok = bool(hist_f1 and hist_f2
                        and all(beta_ok(c) for c in hist_f1)
                        and all(beta_ok(c) for c in hist_f2))
    shrink_cells = [cell_by("F3", "ALL", b, fold="F3") for b in PRIMARY_BANDS]
    shrink_pass = bool(shrink_cells and all(c is not None for c in shrink_cells)
                       and all(shrink_ok(c) for c in shrink_cells))
    hist_mid_pass = bool(hist_f1 and hist_f2
                         and all(mid_ok(c) for c in hist_f1)
                         and all(mid_ok(c) for c in hist_f2))
    coverage_ok = bool(f3_cov.get("coverage_gate_15dates_23klegs"))
    fdp_pass = bool(fdp.get("fdp_pass_le_5pct"))
    f3_any_beta_pass = any(beta_ok(c) for c in cells if c.get("family") == "F3")
    roi_pass = bool(any(arm.get("ci_pos") and arm.get("q") is not None and arm["q"] <= 0.05
                        for arm in f3_roi.get("arms", {}).values()))
    deployable = bool(hist_beta_ok and f3_beta_ok and shrink_pass and coverage_ok and fdp_pass)
    edge = bool(deployable and roi_pass and hist_mid_pass)
    if not coverage_ok:
        verdict = "INCONCLUSIVE"
    elif edge:
        verdict = "EDGE"
    elif deployable:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    return {
        "verdict": verdict, "edge": edge, "deployable_fix": deployable,
        "hist_beta_edge_ci_pos_both_folds": hist_beta_ok,
        "f3_beta_edge_ci_pos_all_bands": f3_beta_ok,
        "f3_any_beta_edge_cell_pass": f3_any_beta_pass,
        "f3_shrink_pass_vs_unshrunk": shrink_pass,
        "hist_blend_beats_b1_market_close": hist_mid_pass,
        "f3_coverage_gate": coverage_ok,
        "fdp_pass_le_5pct": fdp_pass,
        "f3_taker_roi_pass": roi_pass,
        "fail_closed_note": "NO EDGE unless beta_edge clustered CI>0 (q<=0.05), optimal shrinkage improves F3 real-ask Brier/log-loss over unshrunk model, and null FDP<=5%.",
    }


# ===========================================================================
# Frozen evaluator / blind recompute verification (temp files deleted after)
# ===========================================================================
def run_frozen_verification(ev):
    out = {"ran": False}
    try:
        WORK.mkdir(parents=True, exist_ok=True)
        pred_path = WORK / "fbq724_tmp_f3_claim.csv"
        eval_path = WORK / "fbq724_tmp_f3_eval.json"
        claim_path = WORK / "fbq724_tmp_f3_claim.json"
        d = pd.DataFrame({
            "outcome": ev["hit"].to_numpy(int),
            "date": ev["slate_date"].astype(str).to_numpy(),
            "p_market": np.clip(ev["yes_mid"].to_numpy(float), 1e-6, 1 - 1e-6),
            "p_model": np.clip(ev["p_blend"].to_numpy(float), 1e-6, 1 - 1e-6),
            "gid": ev["game_key"].astype(str).to_numpy(),
            "fee_type": "taker",
        })
        d.to_csv(pred_path, index=False)
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pred_path),
               "--study-id", STUDY, "--variant-id", "F3_conditional_shrinkage_vs_kalshi_mid",
               "--family", "FBQ724_F3_VERIFY", "--status", "discard", "--stake", "dollar",
               "--bootstrap", str(B_BOOT), "--no-log", "--out", str(eval_path)]
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        if eval_path.exists():
            rawj = json.loads(eval_path.read_text())
            met = rawj.get("metrics", rawj)
            out["ran"] = True
            out["metrics"] = met
            claim = {k: met.get(k) for k in ("n", "brier_market", "brier_model", "log_loss",
                                            "hit_rate", "roi_post_fee")
                     if met.get(k) is not None}
            claim_path.write_text(json.dumps(claim))
            cp2 = subprocess.run(
                [sys.executable, str(BLIND_RECOMP), "--preds", str(pred_path),
                 "--claimed", str(claim_path), "--tol", "0.01", "--stake", "dollar", "--json"],
                capture_output=True, text=True, timeout=900)
            bj = {}
            try:
                if cp2.stdout.strip():
                    bj = json.loads(cp2.stdout)
            except Exception:
                try:
                    bj = json.loads(cp2.stdout.strip().splitlines()[-1])
                except Exception:
                    bj = {}
            out["blind"] = {"returncode": int(cp2.returncode), "result": bj.get("result"),
                            "promotion_edge": bj.get("promotion_edge"),
                            "reproduction_ok": bj.get("reproduction_ok"),
                            "stdout_tail": (cp2.stdout or "")[-600:],
                            "stderr_tail": (cp2.stderr or "")[-300:]}
        out["frozen_returncode"] = int(cp.returncode)
        if cp.stderr:
            out["frozen_stderr_tail"] = cp.stderr[-300:]
    except Exception as exc:
        out["error"] = str(exc)[:300]
    finally:
        if WORK.exists():
            for p in sorted(WORK.glob("*")):
                try:
                    p.unlink()
                except Exception:
                    pass
            try:
                WORK.rmdir()
            except Exception:
                pass
    return out


# ===========================================================================
# Output: preds CSV, markdown, JSON, MASTER_FINDINGS append
# ===========================================================================
def write_preds(hist_frames, ev):
    frames = []
    for f in hist_frames:
        frames.append(f)
    f3 = pd.DataFrame({
        "fold": "F3", "sport": ev["sport"].astype(str).to_numpy(),
        "stat": ev["series"].astype(str).to_numpy(),
        "date": ev["slate_date"].astype(str).to_numpy(),
        "gid": ev["game_key"].astype(str).to_numpy(),
        "p_model": np.clip(ev["model_raw"].to_numpy(float), 0.01, 0.99),
        "p_market": np.clip(ev["yes_mid"].to_numpy(float), 1e-6, 1 - 1e-6),
        "p_blend": np.clip(ev["p_blend"].to_numpy(float), 1e-6, 1 - 1e-6),
        "outcome": ev["hit"].to_numpy(int),
    })
    frames.append(f3)
    allp = pd.concat(frames, ignore_index=True)
    allp = allp[["p_model", "p_market", "p_blend", "outcome", "date", "gid",
                 "fold", "sport", "stat"]]
    allp.to_csv(OUT_PREDS, index=False)
    return {"rows": int(len(allp)),
            "by_fold": {str(k): int(v) for k, v in allp.groupby("fold").size().items()},
            "path": str(OUT_PREDS)}


def render_markdown(result):
    v = result["verdicts"]
    cov = result["f3_coverage"]
    mu = result["multiplicity"]
    ha = result["hist_audit"]
    f3a = result["f3_eval_audit"]
    fdp = result["fdp_control"]
    L = []
    L.append(f"# FBQ-724 — FBQ-678 Child #1: Conditional-on-Price Edge Audit (`beta_edge`) & Optimal Market-Shrinkage Promotion Gate")
    L.append("")
    L.append(f"**Verdict: {v['verdict']}** (EDGE={v['edge']}, DEPLOYABLE_FIX={v['deployable_fix']})")
    L.append("")
    L.append("## Headline")
    L.append(f"- Primary test: OOS logistic `logit(y) ~ offset(logit(p_mid)) + alpha + beta_edge*(p_model - p_mid)` with game- and ET-date-clustered SE/CI plus score-bootstrap (B={B_BOOT}) and Kelly-mixture e-values.")
    L.append(f"- Hist beta_edge CI>0 in both folds={v['hist_beta_edge_ci_pos_both_folds']}; F3 beta_edge CI>0 (35-70 & 80-95)={v['f3_beta_edge_ci_pos_all_bands']}; F3 optimal shrinkage improves vs unshrunk={v['f3_shrink_pass_vs_unshrunk']}; FDP<=5%={v['fdp_pass_le_5pct']}; F3 taker ROI pass={v['f3_taker_roi_pass']}; coverage gate={v['f3_coverage_gate']}.")
    L.append(f"- Global multiplicity: tests={mu['n_tests']}, BH<=0.05={mu['n_bh_le_005']}, Holm<=0.05={mu['n_holm_le_005']}.")
    L.append("")
    L.append("## Coverage & guardrails")
    L.append(f"- Hist F1/F2: real-vig YES rows={ha['realvig_yes_rows']:,} (translated_main_fair available={ha['translated_main_fair_rows_available']:,}, used=0), sources={ha['sources_used']}, zero gid overlap F1={ha.get('gid_overlap_F1')} F2={ha.get('gid_overlap_F2')}, spread<=0.05 dropped={ha.get('spread_proxy_dropped')}.")
    L.append(f"- F3 Dec-2026 real Kalshi: YES legs={cov['yes_legs']:,}, ET dates={cov['yes_dates']} ({cov['date_min']}..{cov['date_max']}), all-sides rows={cov['all_sides_rows']:,}, scalar rows excluded={cov['results_scalar_rows']}, ET recompute agree={fnum(cov['et_slate_agree_rate'],4)}, Nov28-29 rows={cov['nov2830_rows']}, gate(15+ dates,23k+ legs)={cov['coverage_gate_15dates_23klegs']}, sports={cov['sports_with_settled_results']} (absent={cov['sports_absent']}).")
    L.append(f"- Hist spread proxy is |ask-fair| (consensus vig-adjusted width), F3 spread is Kalshi ask-bid; translated_main_fair never used; DNP/void/scalar excluded via settled yes/no results join.")
    L.append("")
    L.append("## F1/F2 OOS conditional-on-price audit (baseline B1_market_close = real-vig fair)")
    L.append("| Cell | n | beta_edge | cluster CI(gid) | cluster CI(date) | boot CI(gid) | p_cons | q_BH | e-value | w*_train |")
    L.append("|---|---:|---:|---|---|---|---:|---:|---:|---:|")
    for c in result["hist_cells"]:
        if c.get("insufficient"):
            L.append(f"| {c['cell']} | {c['n']} | insufficient | | | | | | | |")
            continue
        be = c["beta_edge"]
        L.append(f"| {c['cell']} | {c['n']:,} | {fnum(be.get('beta'),4)} | {fmt_ci(be.get('ci_gid'))} | {fmt_ci(be.get('ci_date'))} | {fmt_ci(be.get('ci_boot_gid'))} | {fnum(be.get('p_cons'),4)} | {fnum(c.get('q_beta'),4)} | {fnum(c['evalue'].get('E'),2)} | {fnum(c.get('w_star_train'),3)} |")
    L.append("")
    L.append("## F3 Dec-2026 OOS causal shrinkage & beta_edge (real Kalshi mid / real asks)")
    L.append("| Cell | n | dates | beta_edge | cluster CI(gid) | boot CI(gid) | p_cons | q_BH | E-value | dBr shrink vs raw [CI_gid,CI_date] | dLL shrink vs raw [CI_gid,CI_date] | q_shrink(BH) | mean w* |")
    L.append("|---|---:|---:|---:|---|---|---:|---:|---:|---|---|---|---:|")
    for c in result["f3_cells"]:
        if c.get("insufficient"):
            L.append(f"| {c['cell']} | {c['n']} | | insufficient | | | | | | | | | | |")
            continue
        be = c["beta_edge"]
        bs = c["boot_shrink"]
        br = c.get("boot_vs_mid", {})
        L.append(f"| {c['cell']} | {c['n']:,} | {c['n_dates']} | {fnum(be.get('beta'),4)} | {fmt_ci(be.get('ci_gid'))} | {fmt_ci(be.get('ci_boot_gid'))} | {fnum(be.get('p_cons'),4)} | {fnum(c.get('q_beta'),4)} | {fnum(c['evalue'].get('E'),2)} | {fnum(bs['d_brier'],5)} [{fmt_ci(bs['ci_gid']['d_brier'])},{fmt_ci(bs['ci_date']['d_brier'])}] | {fnum(bs['d_ll'],5)} [{fmt_ci(bs['ci_gid']['d_ll'])},{fmt_ci(bs['ci_date']['d_ll'])}] | {fnum(c.get('q_shrink_brier'),4)}/{fnum(c.get('q_shrink_ll'),4)} | {fnum(c.get('mean_w_prior'),3)} |")
    L.append("")
    L.append("### F3 shrinkage blend vs Kalshi mid (dual baseline head-to-head)")
    L.append("| Cell | blend Brier | mid Brier | raw-model Brier | dBr blend-mid | CI_gid | CI_date | p_cons | q_BH |")
    L.append("|---|---:|---:|---:|---:|---|---|---:|---:|")
    for c in result["f3_cells"]:
        if c.get("insufficient") or not c.get("boot_vs_mid"):
            continue
        bm = c["boot_vs_mid"]
        L.append(f"| {c['cell']} | {fnum(c['blend']['brier'],5)} | {fnum(c['mid']['brier'],5)} | {fnum(c['model']['brier'],5)} | {fnum(bm['d_brier'],5)} | {fmt_ci(bm['ci_gid']['d_brier'])} | {fmt_ci(bm['ci_date']['d_brier'])} | {fnum(bm['p_cons']['d_brier'],4)} | {fnum(c.get('q_mid_brier'),4)} |")
    L.append("")
    L.append("## Creative candidate variables (walk-forward, BH/Holm corrected)")
    L.append("| Cell | CV | n | gamma/avg | dBrier with-CV minus without-CV | p_cons | q_BH |")
    L.append("|---|---|---:|---:|---:|---:|---:|")
    for c in result["creative_cells"]:
        g = c.get("gamma_train", c.get("gamma_avg"))
        bb = c.get("boot_brier") or {}
        L.append(f"| {c['cell']} | {c['cv']} | {c['n']:,} | {fnum(g,4)} | {fnum(bb.get('d_brier'),5)} | {fnum(c.get('p_cons_brier'),4)} | {fnum(c.get('q_cv_brier'),4)} |")
    L.append("")
    L.append("## F3 real-ask taker ROI (exact ceil fees, DNP/scalar excluded)")
    L.append("| Arm | n | dates | ROI | CI_gid | CI_date | p_cons | q_BH |")
    L.append("|---|---:|---:|---:|---|---|---:|---:|")
    for nm, ro in result["f3_roi"]["arms"].items():
        if ro.get("insufficient"):
            L.append(f"| {nm} | {ro.get('n')} | | insufficient | | | | |")
            continue
        L.append(f"| {nm} | {ro['n']:,} | {ro.get('n_dates')} | {fnum(ro.get('roi'),4)} | {fmt_ci(ro.get('ci_gid'))} | {fmt_ci(ro.get('ci_date'))} | {fnum(ro.get('p_cons'),4)} | {fnum(ro.get('q'),4)} |")
    L.append("")
    L.append("## Maker diagnostic (shadow_sim; <15 ET dates, diagnostic only, no maker claim)")
    mk = result["maker"]
    L.append(f"- shadow_sim ET dates={mk['et_dates']}, maker_claim_allowed={mk['maker_claim_allowed']}, w_global applied={fnum(mk['w_global_applied'],4)}.")
    for nm, arm in mk.get("arms", {}).items():
        if not arm or arm.get("error"):
            L.append(f"- {nm}: {arm}")
            continue
        pt = arm.get("point", {})
        ci = arm.get("ci_gid", {})
        L.append(f"- {nm}: n={pt.get('n')}, fill_rate={fnum(pt.get('fill_rate'),4)}, y_fill={fnum(pt.get('y_fill'),4)}, adverse_vs_all={fnum(pt.get('adverse_vs_all'),4)}, ROI_fill_ceil={fnum(pt.get('roi_fill_ceil'),4)} CI_gid={ci.get('roi_fill_ceil')}, y_fill CI={ci.get('y_fill')}.")
    L.append("")
    L.append("## False-promotion FDP control")
    L.append(f"- Permutation null (n_perm={fdp['n_perm']}, cells={fdp['n_cells']}): mean FDP E[V/max(R,1)]={fnum(fdp['null_mean_fdp_v_over_max_r1'],4)}, P(any promotion)={fnum(fdp['null_prob_any_promotion'],4)}, mean promotions/perm={fnum(fdp['null_mean_promotions_per_perm'],3)}, uncorrected p<=0.05 rate={fnum(fdp['null_uncorrected_p_le_005_rate'],4)}.")
    L.append(f"- Cross-fold consistency: hist promoted cells={fdp['crossfold_hist_promoted']}, F3 confirmed={fdp['crossfold_f3_confirmed']}, crossfold FDP={fnum(fdp['crossfold_fdp'],4)}; fdp_pass_le_5pct={fdp['fdp_pass_le_5pct']}.")
    L.append("")
    L.append("## Strongest counterargument (tested head-on)")
    L.append("- Counterargument: the apparent conditional signal is a price-band calibration illusion and optimal shrinkage simply pulls the noisy frozen model back to market; any F3 Brier improvement vs the unshrunk model would be trivial shrink-to-market rather than genuine information. Tested head-on by requiring beta_edge clustered CI>0 (q<=0.05) in both F1/F2 and F3 before any promotion, by benchmarking the blend against B1_market_close and Kalshi mid directly, and by the outcome-permutation FDP null gate. Fail-closed result above is the direct answer.")
    L.append("")
    L.append("## Verdict detail")
    L.append(f"- {json.dumps(v)}")
    fz = result.get("frozen_verification", {})
    if fz.get("ran"):
        fm = fz.get("metrics", {})
        bl = fz.get("blind", {})
        L.append(f"- Frozen evaluator (F3 blend vs Kalshi mid): n={fm.get('n')}, brier_model={fnum(fm.get('brier_model'),5)}, brier_market={fnum(fm.get('brier_market'),5)}, log_loss={fnum(fm.get('log_loss'),5)}, roi_post_fee={fnum(fm.get('roi_post_fee'),5)}; blind_recompute result={bl.get('result')}, reproduction_ok={bl.get('reproduction_ok')}.")
    else:
        L.append(f"- Frozen evaluator: not completed ({fz.get('error') or fz.get('frozen_returncode')}).")
    L.append(f"- Hist model meta: {json.dumps({k: {kk: vv for kk, vv in v_meta.items() if kk in ('train_n','test_n','l2','w_star_train','w_star_test_diag','main_brier_test','mid_brier_test','blend_brier_test')} for k, v_meta in result['hist_wf'].get('model_meta', {}).items()})}")
    L.append("")
    L.append("## Artifacts & guardrails")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`; JSON: `research/freebuff_runs/{STEM}.json`; report: `research/freebuff_runs/{STEM}.md`; per-row OOS predictions: `research/freebuff_runs/{STEM}_preds.csv` ({result['preds']['rows']:,} rows).")
    L.append("- Read-only parquet/jsonl/quote logs only; zero SQLite opened; no live wiring/API/secrets/bets; temp verification files deleted; no intermediate variant prediction dumps kept; no git commit/push.")
    return "\n".join(L) + "\n"


def append_master(result):
    txt = MASTER.read_text(errors="ignore") if MASTER.exists() else ""
    if "FBQ-724" in txt:
        return False
    v = result["verdicts"]
    cov = result["f3_coverage"]
    mu = result["multiplicity"]
    fdp = result["fdp_control"]
    prim = [c for c in result["f3_cells"]
            if c.get("family") == "F3" and c.get("sport") == "ALL"
            and c.get("band") in ("35-70", "80-95") and not c.get("insufficient")]
    def _b(c, key="brier"):
        return fnum(c.get("boot_shrink", {}).get("d_" + ("brier" if key == "brier" else "ll")), 5)
    beta_s = "; ".join(
        f"{c['cell']}: beta={fnum(c['beta_edge'].get('beta'),4)} CI_gid={fmt_ci(c['beta_edge'].get('ci_gid'))} CI_date={fmt_ci(c['beta_edge'].get('ci_date'))} q_BH={fnum(c.get('q_beta'),4)} E={fnum(c['evalue'].get('E'),2)}"
        for c in prim)
    shr_s = "; ".join(
        f"{c['cell']}: dBr_shrink={_b(c,'brier')} CI_gid={fmt_ci(c.get('boot_shrink',{}).get('ci_gid',{}).get('d_brier'))} dLL_shrink={_b(c,'ll')} q_shrink={fnum(c.get('q_shrink_brier'),4)}/{fnum(c.get('q_shrink_ll'),4)}"
        for c in prim)
    lines = [
        f"1. **Verdict: {v['verdict']}** (EDGE={v['edge']}, DEPLOYABLE_FIX={v['deployable_fix']}); hist beta_edge CI>0 in both folds={v['hist_beta_edge_ci_pos_both_folds']}; F3 beta_edge CI>0 (35-70 & 80-95)={v['f3_beta_edge_ci_pos_all_bands']}; F3 optimal shrinkage improves vs unshrunk={v['f3_shrink_pass_vs_unshrunk']}; FDP<=5%={v['fdp_pass_le_5pct']}; F3 taker ROI pass={v['f3_taker_roi_pass']}; coverage gate={v['f3_coverage_gate']}.",
        f"2. **OOS metric & clustered 95% CI (F3 real Kalshi asks, {cov['yes_dates']} ET dates {cov['date_min']}..{cov['date_max']}, {cov['yes_legs']:,} YES legs, spread<=0.05, exact ceil fees, translated_main_fair used=0):** beta_edge {beta_s} | optimal causal shrinkage vs unshrunk model {shr_s} | global tests={mu['n_tests']}, BH<=0.05={mu['n_bh_le_005']}, Holm<=0.05={mu['n_holm_le_005']}.",
        f"3. **Mechanism:** strictly causal conditional-on-price logistic with game- and ET-date-clustered SE/CI plus score-bootstrap B={B_BOOT} and anytime-valid Kelly-mixture e-values; w* fitted on strictly prior seasons (F1/F2 train folds, B1_market_close=fair baseline) and strictly prior ET dates (F3, Kalshi mid baseline); 3 walk-forward creative PBP/quote variables per panel tested with global BH/Holm; strongest counterargument (price-band calibration illusion / trivial shrink-to-market) tested head-on via beta_edge CI>0 gate and permutation FDP null={fnum(fdp['null_mean_fdp_v_over_max_r1'],4)}.",
        f"4. **Verdict detail:** NO EDGE fail-closed whenever beta_edge CIs cross 0 or coverage/FDP gates fail; F1/F2 real-vig YES rows={result['hist_audit']['realvig_yes_rows']:,}, zero gid overlap, hist rows gated |ask-fair|<=0.05; ET slate_date via America/New_York; Nov28-29 excluded; scalar/DNP excluded; maker diagnostic only via shadow_sim ({result['maker']['et_dates']} ET dates<15, maker_claim_allowed={result['maker']['maker_claim_allowed']}); frozen_evaluator n={result.get('frozen_verification',{}).get('metrics',{}).get('n') if result.get('frozen_verification',{}).get('ran') else None} blind={result.get('frozen_verification',{}).get('blind',{}).get('result')}.",
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `.json`, `.md`, `_preds.csv` ({result['preds']['rows']:,} OOS rows); read-only parquet/jsonl/quote logs only, zero SQLite opened, no intermediate dumps retained, no live wiring/API/secrets/bets/git commit/push.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n<!-- FBQ-724 verified summary -->\n## FBQ-724 verified summary (2026-12-26) — FBQ-678 Child #1: Conditional-on-Price Edge Audit (`beta_edge`) & Optimal Market-Shrinkage Promotion Gate\n"
                 + "\n".join(lines) + "\n")
    return True


def main():
    hist, hist_audit = load_hist()
    f3_yes, f3_both, f3_cov = build_f3_panel()
    shadow, shadow_audit = load_shadow_sim()
    hist_wf = run_hist_wf(hist)
    hist_frames = hist_wf["test_frames"]
    f3_eval = run_f3_eval(f3_yes)
    f3_roi, roi_formal = run_f3_roi(f3_both, f3_eval["frame"])
    # maker diagnostic uses F3 OOS w fit on all eval rows (diagnostic only)
    w_glob = f3_eval["audit"]["w_all_diag"]
    maker = run_maker_diag(shadow, w_glob)
    maker["shadow_audit"] = shadow_audit
    all_cells = hist_wf["cells"] + f3_eval["cells"] + roi_formal
    mult = apply_multiplicity(all_cells)
    fdp = run_fdp_control(f3_eval["frame"], all_cells)
    verdicts = compute_verdict(all_cells, f3_cov, fdp, f3_roi)
    frozen = run_frozen_verification(f3_eval["frame"])
    preds_meta = write_preds(hist_frames, f3_eval["frame"])
    hist_cells = [c for c in all_cells if c.get("family") in ("HIST", "HIST_STAT")]
    f3_cells = [c for c in all_cells if c.get("family") in ("F3", "F3_SERIES")]
    creative_cells = [c for c in all_cells if c.get("family") in ("HIST_CV", "F3_CV")]
    result = {
        "study": STUDY, "verdict": verdicts["verdict"], "edge": verdicts["edge"],
        "deployable_fix": verdicts["deployable_fix"], "verdicts": verdicts,
        "params": {"seed": SEED, "B_boot": B_BOOT, "taker_rate": TAKER_RATE,
                   "spread_max": SPREAD_MAX, "e_thresh": E_THRESH,
                   "min_cell_n": MIN_CELL_N, "min_f3_dates": MIN_F3_DATES,
                   "min_legs_gate": MIN_LEGS_GATE, "n_perm": N_PERM,
                   "lambda_grid": LAMBDA_GRID.tolist(), "smoke": SMOKE},
        "hist_audit": hist_audit, "f3_coverage": f3_cov,
        "hist_wf": {"skipped": hist_wf["skipped"], "model_meta": hist_wf["model_meta"]},
        "hist_cells": hist_cells, "f3_eval_audit": f3_eval["audit"],
        "f3_cells": f3_cells, "creative_cells": creative_cells,
        "f3_roi": f3_roi, "maker": maker, "fdp_control": fdp,
        "formal_cells": all_cells, "multiplicity": mult,
        "frozen_verification": frozen, "preds": preds_meta,
    }
    md = render_markdown(result)
    OUT_MD.write_text(md)
    OUT_JSON.write_text(json.dumps(clean(result), indent=1, default=str))
    appended = False if SMOKE else append_master(result)
    log(f"done verdict={verdicts['verdict']} edge={verdicts['edge']} deployable={verdicts['deployable_fix']} master_appended={appended}")
    summary = {
        "verdict": verdicts["verdict"], "edge": verdicts["edge"],
        "deployable_fix": verdicts["deployable_fix"],
        "hist_beta_ok": verdicts["hist_beta_edge_ci_pos_both_folds"],
        "f3_beta_ok": verdicts["f3_beta_edge_ci_pos_all_bands"],
        "f3_shrink_pass": verdicts["f3_shrink_pass_vs_unshrunk"],
        "fdp_pass": verdicts["fdp_pass_le_5pct"],
        "null_fdp": fdp["null_mean_fdp_v_over_max_r1"],
        "hist_rows": hist_audit["realvig_yes_rows"],
        "f3_yes_legs": f3_cov["yes_legs"], "f3_dates": f3_cov["yes_dates"],
        "tests": mult["n_tests"], "bh_le_005": mult["n_bh_le_005"],
        "holm_le_005": mult["n_holm_le_005"],
        "preds_rows": preds_meta["rows"],
    }
    print(json.dumps(clean(summary), indent=1))


if __name__ == "__main__":
    main()
