#!/usr/bin/env python3
"""FBQ-678: Anytime-Valid E-Value & Betting-Martingale Sequential Gate.

Research only. Local Python + NumPy/SciPy + DuckDB compute; zero runtime
tokens; zero live wiring; no bets/APIs/secrets; no SQLite opened; no git
commit/push. Writes only under research/freebuff_runs/.

Core question
-------------
Fixed-horizon p-values break under continuous daily peeking on shadow
ledgers. Implement Kelly-optimal e-values / capital-process martingales
(Waudby-Smith & Ramdas plug-in GRAPA betting martingale; Grunwald safe-test
Kelly likelihood-ratio e-values) as a shadow-to-live promotion gate, and
benchmark exact false-discovery control vs time-to-detection for genuine
+3%..+8% net edges vs 0% noise across all 4 sports (NBA/NFL/NHL/NCAAB).
Apply the gate on F1/F2 real-vig historical panels and full Dec-2026 F3 real
Kalshi asks (15+ ET slate_date, 23k+ legs), benchmark OOS Brier/log-loss
strictly vs B1_market_close and Kalshi mid, and run fill-conditional maker
simulation via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet.

Guardrails honoured
-------------------
(1) translated_main_fair (fair == ask, zero-vig synthetic) NEVER used (0 rows
    in all claims); real-vig consensus_main/book_contract/book_game_contract
    only on F1/F2; F3 real Kalshi asks, spread<=0.05, exact ceil taker fees,
    DNP/scalar excluded.
(2) ET slate_date from UTC game_start_utc -> America/New_York everywhere;
    raw UTC timestamp slicing never used; Nov 28-29 excluded; full multi-date
    Dec-2026 quote_time_log + results.jsonl coverage reported (>=15 dates,
    >=23k YES legs).
(3) Any maker claim uses maker_fill_simulator.py fill rule (strict min ask
    <= L at bid / bid+1c) on fbq404_work/shadow_sim.parquet with B=2000
    game- and ET-date-clustered bootstrap; shadow_sim has 10 ET dates (<15)
    so maker results are diagnostic only and never an EDGE basis.
(4) No nth-root / naive-independent combo RFQ claims (single-leg study; no
    combo claim is made).
(5) t2735u creative candidate features derived from causal PBP/DuckDB
    columns, plus exact discrete FFT PMF candidates (inverse-characteristic
    / team-score convolution via FFT).
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit, logsumexp
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression

T0 = time.time()
STUDY = "FBQ-678"
STEM = "fbq678_anytime_valid_evalue_martingale_shadow_promotion_gate"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq678_work"
LEGS = HERE / "fs_parlay_legs.parquet"
CBB_GAMES = ROOT / "data/cbb/games.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMP = HERE / "blind_recompute.py"

SMOKE = "--smoke" in sys.argv
SEED = 6782026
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
BANDS = [("35-70", 0.35, 0.70), ("80-95", 0.80, 0.95)]
ALT_EDGES = np.array([0.03, 0.04, 0.05, 0.06, 0.08], dtype=float)
SIM_EDGES = [0.0, 0.03, 0.04, 0.05, 0.06, 0.08]
LAMBDA_GRID = np.array([0.05, 0.10, 0.20, 0.35, 0.50, 0.70, 0.90], dtype=float)
E_THRESH_05 = 20.0   # Ville: P(sup E >= 20) <= 0.05
E_THRESH_02 = 50.0   # Ville: P(sup E >= 50) <= 0.02
MIN_SLATES_GATE = 15
MIN_LEGS_GATE = 23000
MIN_F3_DATES = 15
GRAPA_CAP = 0.75
GRAPA_FLOOR = 0.02
GRAPA_PRIOR_N = 2.0
GRAPA_INIT_M2 = 0.05
SIM_M = 30
SIM_T = 60 if SMOKE else 100
SIM_REPS = 40 if SMOKE else 200
STRESS_REPS = 20 if SMOKE else 120


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def git_tracked(path: Path) -> bool:
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)],
                           cwd=str(ROOT), capture_output=True, text=True, timeout=30)
        return r.returncode == 0
    except Exception:
        return False


for _p in (OUT_MD, OUT_JSON):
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
    if o_is_path(obj):
        return str(obj)
    return obj


def o_is_path(x):
    return isinstance(x, Path)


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
    """Paired delta Brier / log-loss bootstrap (gid and ET-date clusters).

    d = model loss - baseline loss; negative = model better. p is one-sided
    for improvement (H0: d >= 0).
    """
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    pb = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    d_br = (pm - y) ** 2 - (pb - y) ** 2
    d_ll = logloss_vec(y, pm) - logloss_vec(y, pb)
    out = {"n": int(len(y)), "d_brier": float(np.mean(d_br)), "d_ll": float(np.mean(d_ll))}
    for tag, cl, sd in [("gid", gid, seed + 11), ("date", date, seed + 23)]:
        codes, C = _codes(cl)
        if C < 2 or len(y) < 30:
            out[f"ci_{tag}"] = {"d_brier": [None, None], "d_ll": [None, None]}
            out[f"p_{tag}"] = {"d_brier": None, "d_ll": None}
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
        out[f"p_{tag}"] = {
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
    vals = [x for x in (out["p_le0_gid"], out["p_le0_date"]) if x is not None]
    out["p_cons"] = float(max(vals)) if vals else None
    out["ci_pos"] = bool(out["ci_gid"][0] is not None and out["ci_gid"][0] > 0
                         and out["ci_date"][0] is not None and out["ci_date"][0] > 0)
    return out


def cluster_boot_as(hit, L, gid, date, B=B_BOOT, seed=SEED_BOOT):
    """Adverse selection AS = E[y|fill] - E[L|fill] (all rows passed are fills)."""
    y = np.asarray(hit, float)
    L = np.asarray(L, float)
    out = {"n": int(len(y)), "mean_hit_fill": float(np.mean(y)) if len(y) else None,
           "mean_L_fill": float(np.mean(L)) if len(L) else None,
           "adverse_sel": float(np.mean(y) - np.mean(L)) if len(y) else None}
    for tag, cl, sd in [("gid", gid, seed + 41), ("date", date, seed + 43)]:
        codes, C = _codes(cl)
        if C < 2 or len(y) < 10:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_le0_{tag}"] = None
            out[f"p_ge0_{tag}"] = None
            continue
        sy = np.bincount(codes, weights=y, minlength=C)
        sL = np.bincount(codes, weights=L, minlength=C)
        cn = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(sd)
        idx = rng.integers(0, C, size=(B, C))
        cb = cn[idx].sum(1)
        ab = (sy[idx].sum(1) - sL[idx].sum(1)) / np.maximum(cb, 1)
        out[f"ci_{tag}"] = _ci95(ab)
        out[f"p_le0_{tag}"] = float((np.sum(ab <= 0) + 1) / (B + 1))
        out[f"p_ge0_{tag}"] = float((np.sum(ab >= 0) + 1) / (B + 1))
    return out


# ===========================================================================
# E-value / betting-martingale primitives
# ===========================================================================
def flat_taker_fee(ask):
    """Exact Kalshi taker fee per $1 flat stake (contracts = 1/ask)."""
    a = np.clip(np.asarray(ask, float), 0.0, 1.0)
    return np.ceil(np.round(TAKER_RATE * (1.0 - a) * 100.0, 6) - 1e-9) / 100.0


def add_fee_columns(d, ask_col="ask", hit_col="hit"):
    d = d.copy()
    a = d[ask_col].to_numpy(float)
    fee = flat_taker_fee(a)
    d["fee_total"] = fee
    d["cost"] = 1.0 + fee
    d["p_eff"] = a * (1.0 + fee)          # break-even hit prob for flat-$1 stake
    d["x"] = d[hit_col].to_numpy(float) / np.maximum(d["p_eff"].to_numpy(float), 1e-9) - 1.0
    d["profit"] = d["cost"].to_numpy(float) * d["x"].to_numpy(float)
    return d


def kelly_log_lr_components(m, alt_edges=ALT_EDGES):
    """Per-leg log likelihood ratios for Kelly-optimal e-values.

    Null: y ~ Bernoulli(m) with known conditional mean m (breakeven prob).
    Alternative: y ~ Bernoulli(q = clip(m*(1+edge))) for each edge grid point.
    """
    m = np.clip(np.asarray(m, float), 1e-4, 1.0 - 1e-4)
    comps = []
    for e in alt_edges:
        q = np.clip(m * (1.0 + float(e)), 1e-4, 1.0 - 1e-4)
        a1 = np.log(q / m)
        a0 = np.log((1.0 - q) / (1.0 - m))
        comps.append((a1, a0))
    return comps


def kelly_mixture_logE_slate(m, y, dates, alt_edges=ALT_EDGES):
    """Kelly-optimal mixture LR e-process aggregated per ET date/slate.

    E_t = mean_j prod_{i<=t} LR_{j,i}; logE on log scale (stable).
    Requires conditional independence across legs for exact martingale
    validity; the formal gate primary uses the slate-aggregated WSR capital
    process that stays valid under arbitrary within-slate dependence.
    """
    m = np.clip(np.asarray(m, float), 1e-4, 1.0 - 1e-4)
    y = np.asarray(y, float)
    ud = np.asarray([str(d) for d in dates])
    uniq, inv = np.unique(ud, return_inverse=True)
    T = len(uniq)
    J = len(alt_edges)
    log_lr_slate = np.zeros((J, T))
    for j, e in enumerate(alt_edges):
        q = np.clip(m * (1.0 + float(e)), 1e-4, 1.0 - 1e-4)
        lr = np.where(y > 0.5, q / m, (1.0 - q) / (1.0 - m))
        ll = np.log(np.clip(lr, 1e-12, None))
        log_lr_slate[j] = np.bincount(inv, weights=ll, minlength=T)
    logE = logsumexp(np.cumsum(log_lr_slate, axis=1), axis=0) - math.log(J)
    return uniq, logE


def wsr_agrapa_log_e(X, cap=GRAPA_CAP, floor=GRAPA_FLOOR,
                     prior_n=GRAPA_PRIOR_N, init_m2=GRAPA_INIT_M2):
    """Waudby-Smith & Ramdas plug-in GRAPA betting martingale on bounded X >= -1.

    Predictable lambda_t uses past-only sums; wealth W_t = prod(1+lambda_t X_t)
    is a nonnegative supermartingale under H0: E[X_t | past] <= 0. Ville:
    P(sup W_t >= 20) <= 0.05 and P(sup W_t >= 50) <= 0.02 anytime.
    """
    X = np.asarray(X, float)
    T = len(X)
    logE = np.zeros(T)
    lam = np.empty(T)
    sx = 0.0
    sx2 = 0.0
    for t in range(T):
        den = t + prior_n
        mu_hat = sx / den
        m2_hat = (sx2 + prior_n * init_m2) / den
        lt = float(np.clip(mu_hat / max(m2_hat, 1e-12), floor, cap))
        lam[t] = lt
        fac = 1.0 + lt * X[t]
        logE[t] = (logE[t - 1] if t > 0 else 0.0) + math.log(max(fac, 1e-12))
        sx += X[t]
        sx2 += X[t] * X[t]
    return logE, lam


def fixed_mix_log_e(X, lambdas=LAMBDA_GRID):
    X = np.asarray(X, float)
    if len(X) == 0:
        return np.zeros(0)
    log_mat = np.cumsum(np.log(np.clip(1.0 + lambdas[:, None] * X[None, :], 1e-12, None)), axis=1)
    return logsumexp(log_mat, axis=0) - math.log(len(lambdas))


def ebh_reject(e_vals, alpha):
    """e-BH (Wang & Ramdas 2022): exact FDR control under arbitrary dependence."""
    e = np.asarray(e_vals, float)
    K = len(e)
    if K == 0:
        return np.zeros(0, bool)
    order = np.argsort(-e)
    crit = K / (alpha * np.arange(1, K + 1))
    ok = e[order] >= crit
    rej = np.zeros(K, bool)
    if ok.any():
        kstar = int(np.max(np.where(ok)[0])) + 1
        rej[order[:kstar]] = True
    return rej


def first_cross_index(logE, log_thr, min_slates=0):
    idx = np.where(np.asarray(logE) >= log_thr)[0]
    had = idx + 1 >= max(1, min_slates)
    if had.any():
        return int(idx[had][0]) + 1  # 1-based slate index
    return None


def slate_aggregate(d, date_col="date"):
    """Cluster-safe slate aggregation of net returns (cost-weighted)."""
    d = d.sort_values([date_col]).reset_index(drop=True)
    codes, uniq = pd.factorize(d[date_col].astype(str), sort=True)
    T = len(uniq)
    n = np.bincount(codes, minlength=T).astype(float)
    profit = np.bincount(codes, weights=d["profit"].to_numpy(float), minlength=T)
    cost = np.bincount(codes, weights=d["cost"].to_numpy(float), minlength=T)
    X = profit / np.maximum(cost, 1e-12)
    return np.asarray(uniq), X, n, cost
# ===========================================================================
# Exact discrete FFT PMFs (inverse characteristic function / convolution)
# ===========================================================================
def fft_p_over(mu, var, line, family="nb", n_grid=1024, batch=2048):
    """Exact discrete PMF via inverse FFT of the characteristic function.

    family: 'nb' (negative-binomial moment-matched; Poisson limit if var<=mu),
            'poisson', or 'normal' (discretized continuous).
    Returns P(Y > line) on nonnegative integer support 0..n_grid-1.
    """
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
    """Exact discrete FFT convolution of causal rolling team-score PMFs.

    For each NCAAB game, home/away team score PMFs are built from the team's
    prior games strictly before the game timestamp (within same or earlier
    season, up to last 12), then convolved via FFT to get total (sum) and
    margin (home - away). Probabilities are mapped to the market semantics:
    total home_or_over = over line; spread home_or_over = home covers line
    (line is the home handicap: margin > line); moneyline home_or_over =
    home wins. No market prices enter the PMF.
    """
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
    # league prior score pmf from earliest available season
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
                cnt = np.bincount(np.clip(np.asarray(prev, int), 0, K - 1), minlength=K).astype(float) + 0.3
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
# Data loading
# ===========================================================================
def load_hist():
    log("loading historical real-vig legs (translated_main_fair banned) ...")
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    raw = con.execute(f"""
        SELECT * FROM read_parquet('{LEGS}')
    """).fetchdf()
    con.close()
    audit = {
        "total_rows": int(len(raw)),
        "price_source_counts": {str(k): int(v) for k, v in raw["price_source"].value_counts().items()},
        "translated_main_fair_rows_available": int((raw["price_source"] == "translated_main_fair").sum()),
        "translated_rows_used": 0,
    }
    df = raw[raw["price_source"].isin(REAL_SOURCES) & (raw["side"].astype(str).str.upper() == "YES")].copy()
    for c in ["fair", "ask", "hit", "line", "alt_dist", "actual"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["date"] = df["date"].astype(str).str[:10]
    df = df[df["fair"].between(1e-4, 1 - 1e-4) & df["ask"].between(1e-4, 1 - 1e-4)
            & df["hit"].isin([0, 1])].copy()
    df = df[(df["fair"] - df["ask"]).abs() > 1e-9].copy()
    df = df[~df["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    df["gid"] = df["gid"].astype(str)
    fcols = [c for c in df.columns if c.startswith("f_")]
    for c in fcols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    # leak-free t2735u creative candidate variables from causal PBP/DuckDB columns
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
    audit["realvig_yes_rows"] = int(len(df))
    audit["by_sport_season"] = {f"{k[0]}|{k[1]}": int(v)
                               for k, v in df.groupby(["sport", "season"]).size().items()}
    for fold in FOLDS:
        tr_seas = fold["train"]
        te_seas = fold["test"]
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


def load_hist_favored():
    """Favored one-side real-vig stream for gate replay (both sides paired)."""
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    d = con.execute(f"""
        SELECT sport, season, date, gid, entity, player_key, market, side, line, alt_dist,
               ask, fair, hit, price_source
        FROM read_parquet('{LEGS}')
        WHERE price_source IN ('consensus_main','book_contract','book_game_contract')
    """).fetchdf()
    con.close()
    for c in ["ask", "fair", "hit", "line", "alt_dist"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["date"] = d["date"].astype(str).str[:10]
    d = d[d["fair"].between(1e-4, 1 - 1e-4) & d["ask"].between(1e-4, 1 - 1e-4)
          & d["hit"].isin([0, 1])].copy()
    d = d[(d["fair"] - d["ask"]).abs() > 1e-9].copy()
    d = d[~d["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    d = d[d["fair"] >= 0.5].copy()
    d["gid"] = d["gid"].astype(str)
    d = d.sort_values(["date", "gid"]).drop_duplicates(
        subset=["sport", "season", "date", "gid", "entity", "market", "line"], keep="first")
    d = add_fee_columns(d, "ask", "hit")
    return d.reset_index(drop=True)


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
    n_results = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?)", [str(RESULTS_JSONL)]).fetchone()[0])
    n_scalar = int(con.execute(
        "SELECT COUNT(*) FROM read_json_auto(?) WHERE result='scalar'", [str(RESULTS_JSONL)]).fetchone()[0])
    con.execute(f"""
        CREATE TEMP TABLE base AS
        WITH x AS (
          SELECT ticker, series, sport, game_key, game_start_utc, snapshot_ts_utc, snapshot_id,
                 CAST(minutes_to_tip AS DOUBLE) AS mtt, LOWER(side) AS side,
                 CAST(bid AS DOUBLE) AS bid, CAST(ask AS DOUBLE) AS ask,
                 CAST(yes_bid AS DOUBLE) AS yb, CAST(yes_ask AS DOUBLE) AS ya,
                 CAST(no_bid AS DOUBLE) AS nb, CAST(no_ask AS DOUBLE) AS na,
                 CAST(line AS DOUBLE) AS line, CAST(model_p AS DOUBLE) AS model_p,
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
    # DNP/scalar excluded because results table keeps only yes/no settled ticks;
    # additionally drop rows with missing hit/result (cannot happen after join).
    raw_all = raw_all[raw_all["hit"].isin([0, 1]) & (raw_all["ask"] > 0)
                      & (raw_all["ask"] < 1) & (raw_all["bid"] > 0)].copy()
    raw_all["gid"] = raw_all["game_key"].astype(str)
    raw_all["date"] = raw_all["slate_date"].astype(str)
    raw_all["date"] = raw_all["date"].str[:10]
    raw_all = raw_all[~raw_all["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    # ET recompute verification
    gst = pd.to_datetime(raw_all["game_start_utc"], utc=True, errors="coerce")
    et_rec = gst.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    agree = float((et_rec == raw_all["slate_date"].astype(str)).mean()) if len(raw_all) else 0.0
    raw_all["side"] = raw_all["side"].str.lower()
    raw_all["hit"] = pd.to_numeric(raw_all["hit"], errors="coerce")
    for c in ["bid", "ask", "yb", "ya", "nb", "na", "line", "model_p", "mtt"]:
        raw_all[c] = pd.to_numeric(raw_all[c], errors="coerce")
    yes = raw_all[raw_all["side"] == "yes"].copy()
    yes["yes_mid"] = np.clip(0.5 * (yes["yb"] + yes["ya"]), 1e-4, 1 - 1e-4)
    yes = yes[yes["hit"].isin([0, 1]) & yes["yes_mid"].between(1e-4, 1 - 1e-4)].copy()
    yes["own_mid"] = yes["yes_mid"]
    # all-side panel with side-specific price/mid/hit
    both = raw_all.copy()
    both["own_ask"] = pd.to_numeric(both["ask"], errors="coerce")
    both["own_bid"] = pd.to_numeric(both["bid"], errors="coerce")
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
    s["L_1c"] = [MS.passive_limit(b, a, "bid1c") for b, a in zip(s["bid"], s["ask"])]
    s["fill_bid"] = (s["min_side_ask_pretip"].to_numpy(float) <= s["L_bid"].to_numpy(float) + 1e-9)
    s["fill_1c"] = (s["min_side_ask_pretip"].to_numpy(float) <= s["L_1c"].to_numpy(float) + 1e-9)
    agree_bid = float((s["fill_at_L"].astype(bool) == (s["min_side_ask_pretip"] <= s["L"] + 1e-9)).mean())
    audit = {
        "rows": int(len(s)), "et_dates": int(s["slate_date"].nunique()),
        "date_min": str(s["date"].min()),
        "date_max": str(s["date"].max()),
        "by_sport": {str(k): int(v) for k, v in s.groupby("sport").size().items()},
        "fill_at_L_agree": agree_bid,
        "min_15_et_dates_met": bool(s["slate_date"].nunique() >= MIN_F3_DATES),
        "note": "shadow_sim has 10 ET dates (<15): maker results are diagnostic only, never an EDGE basis",
    }
    return s.reset_index(drop=True), audit
# ===========================================================================
# Historical walk-forward models (F1/F2)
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
CREATIVE = ["x_z_alt", "x_minvol", "x_restopp", "x_pace_dvp", "x_spread_total",
            "x_wind_usage", "x_pp_toi_trend", "x_tempo_gap", "x_qb_wind", "x_mean_line",
            "x_pct_min_drop", "x_usage_rest", "x_travel_rest"]


def attach_fft_fold(sp, tr, te):
    """Causal exact discrete FFT PMF probability p_fft for train/test rows."""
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
    # NFL / NHL: causal prior mean + train-fold dispersion/sigma per market
    ptr = np.full(len(tr), np.nan)
    pte = np.full(len(te), np.nan)
    if sp == "NFL":
        mu_tr_all = np.clip(pd.to_numeric(tr["f_ewm5_stat"], errors="coerce").to_numpy(float), 0.05, None)
        mu_te_all = np.clip(pd.to_numeric(te["f_ewm5_stat"], errors="coerce").to_numpy(float), 0.05, None)
        gamma = 0.0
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
                gamma = sig
                var_tr = np.full(len(tr), sig ** 2)
                var_te = np.full(len(te), sig ** 2)
                fam = "normal"
            lines_tr = pd.to_numeric(tr["line"], errors="coerce").to_numpy(float)
            lines_te = pd.to_numeric(te["line"], errors="coerce").to_numpy(float)
            # compute only on subset rows for speed
            tmp_tr = fft_p_over(mu_tr_all[mtr], var_tr[mtr], lines_tr[mtr], family=fam)
            tmp_te = fft_p_over(mu_te_all[mte], var_te[mte], lines_te[mte], family=fam)
            ptr[np.where(mtr)[0]] = tmp_tr
            pte[np.where(mte)[0]] = tmp_te
        info = {"family": "nb_or_normal_inverse_fft", "mu": "f_ewm5_stat",
                "dispersion_or_sigma_fitted_on_train_only": True}
        return ptr, pte, info
    # NHL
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
    """Logistic model p = sigmoid(offset + b + X beta), L2 on beta only."""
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
        val = float(np.mean(np.logaddexp(0.0, eta) - y * eta) + 0.5 * l2 * np.sum(beta ** 2))
        g_b = float(np.mean(p - y))
        g_beta = X.T @ (p - y) / max(n, 1) + l2 * beta
        return val, np.concatenate([[g_b], g_beta])

    res = minimize(obj, np.zeros(d + 1), jac=True, method="L-BFGS-B",
                   options={"maxiter": maxiter, "ftol": 1e-12, "gtol": 1e-8})
    theta = res.x
    return float(theta[0]), theta[1:]


def _design_matrix(df, sp, p_fft):
    cols = []
    for c in FEAT_BASE.get(sp, []) + CREATIVE:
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
    keep[0] = True  # keep FFT logit column always
    # drop constant columns beyond the first
    keep[1:] = (Xtr[:, 1:].std(0) > 1e-9)
    return (Xtr[:, keep] - mu[keep]) / sd[keep], (Xte[:, keep] - mu[keep]) / sd[keep], med[keep], mu[keep], sd[keep], keep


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
    return {"sport": sp, "l2": l2, "b": b, "beta": beta, "names": [n for n, k in zip(names, keep) if k],
            "med": med, "med_full": med_full, "mu": mu, "sd": sd, "keep": keep}


def predict_main_model(model, df, p_fft):
    Xraw, _ = _design_matrix(df, model["sport"], p_fft)
    Xi = np.where(np.isfinite(Xraw), Xraw, model["med_full"][None, :])
    Xr = Xi[:, model["keep"]]
    X = (Xr - model["mu"]) / model["sd"]
    off = logit(np.clip(df["fair"].to_numpy(float), 1e-4, 1 - 1e-4))
    return expit(np.clip(off + model["b"] + X @ model["beta"], -50, 50))


def fit_platt_score(score, y):
    s = logit(np.clip(np.asarray(score, float), 1e-4, 1 - 1e-4)).reshape(-1, 1)
    lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=500)
    lr.fit(s, np.asarray(y, int))
    return lr
def eval_pair_cell(tag, family, fold, sport, band, orient, y, p_mod, p_base, gid, date, seed_i):
    y = np.asarray(y, float)
    p_mod = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    p_base = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    cell = {
        "cell": tag, "family": family, "fold": fold, "sport": sport, "band": band,
        "orient": orient, "n": int(len(y)), "n_gid": int(len(set(gid))),
        "n_dates": int(len(set(date))),
        "model": metrics(y, p_mod), "baseline": metrics(y, p_base),
    }
    if len(y) >= 200:
        cell["boot"] = cluster_boot_paired(y, p_mod, p_base, gid, date, seed=SEED_BOOT + 977 * seed_i)
    return cell


def run_hist_wf(hist, formal_cells):
    log("running F1/F2 walk-forward feature + FFT-PMF candidate models ...")
    cells = []
    skipped = []
    model_meta = {}
    seed_i = 0
    for fold in FOLDS:
        fn = fold["name"]
        tr_all = hist[hist["season"].isin(fold["train"])]
        te_all = hist[hist["season"] == fold["test"]]
        for sp in ["NBA", "NFL", "NHL", "NCAAB"]:
            tr = tr_all[tr_all["sport"] == sp].copy().reset_index(drop=True)
            te = te_all[te_all["sport"] == sp].copy().reset_index(drop=True)
            if len(tr) < 500 or len(te) < 500:
                skipped.append({"fold": fn, "sport": sp, "train_n": int(len(tr)), "test_n": int(len(te)),
                                "reason": "insufficient train/test rows (NCAAB has no 2023-24 book_game_contract rows)"})
                continue
            p_fft_tr, p_fft_te, fft_info = attach_fft_fold(sp, tr, te)
            ok_tr = np.isfinite(p_fft_tr) & np.isfinite(tr["f_mean"].to_numpy(float)) if sp == "NBA" else np.isfinite(p_fft_tr)
            tr = tr[ok_tr].reset_index(drop=True)
            p_fft_tr = p_fft_tr[ok_tr]
            ok_te = np.isfinite(p_fft_te) & np.isfinite(te["f_mean"].to_numpy(float)) if sp == "NBA" else np.isfinite(p_fft_te)
            te = te[ok_te].reset_index(drop=True)
            p_fft_te = p_fft_te[ok_te]
            if len(tr) < 300 or len(te) < 300:
                skipped.append({"fold": fn, "sport": sp, "train_n": int(len(tr)), "test_n": int(len(te)),
                                "reason": "too few rows with causal FFT PMF coverage"})
                continue
            # arms
            model = train_main_model(tr, sp, p_fft_tr)
            p_main = predict_main_model(model, te, p_fft_te)
            platt_mkt = fit_platt_score(tr["fair"].to_numpy(float), tr["hit"].to_numpy(int))
            p_platt = platt_mkt.predict_proba(logit(np.clip(te["fair"].to_numpy(float), 1e-4, 1 - 1e-4)).reshape(-1, 1))[:, 1]
            platt_fft = fit_platt_score(p_fft_tr, tr["hit"].to_numpy(int))
            p_fft_cal = platt_fft.predict_proba(logit(np.clip(p_fft_te, 1e-4, 1 - 1e-4)).reshape(-1, 1))[:, 1]
            base = te["fair"].to_numpy(float)
            y = te["hit"].to_numpy(float)
            gid = te["gid"].astype(str).to_numpy()
            date = te["date"].astype(str).to_numpy()
            meta = {"fold": fn, "sport": sp, "train_n": int(len(tr)), "test_n": int(len(te)),
                    "l2": model["l2"], "n_features": len(model["names"]),
                    "feature_names": model["names"][:40], "fft": fft_info,
                    "platt_mkt_b": float(platt_mkt.intercept_[0]),
                    "platt_mkt_a": float(platt_mkt.coef_[0][0]),
                    "fft_only_brier": float(np.mean((p_fft_cal - y) ** 2)),
                    "fft_only_logloss": float(np.mean(logloss_vec(y, p_fft_cal))),
                    "platt_mkt_brier": float(np.mean((p_platt - y) ** 2)),
                    "main_brier": float(np.mean((p_main - y) ** 2))}
            model_meta[f"{fn}_{sp}"] = meta
            # YES-oriented cells by fair band
            for bname, lo, hi in BANDS:
                m = (base >= lo) & (base <= hi)
                if m.sum() < 200:
                    cells.append({"cell": f"{fn}_YES_{bname}_{sp}", "family": "F1F2", "fold": fn,
                                  "sport": sp, "band": bname, "orient": "YES", "n": int(m.sum()),
                                  "insufficient": True})
                    continue
                seed_i += 1
                c = eval_pair_cell(f"{fn}_YES_{bname}_{sp}", "F1F2", fn, sp, bname, "YES",
                                   y[m], p_main[m], base[m], gid[m], date[m], seed_i)
                c["secondary_platt_mkt_brier"] = float(np.mean((p_platt[m] - y[m]) ** 2))
                c["secondary_fft_only_brier"] = float(np.mean((p_fft_cal[m] - y[m]) ** 2))
                cells.append(c)
                formal_cells.append(c)
            # FAV-oriented secondary cells
            fav_yes = base >= 0.5
            base_fav = np.where(fav_yes, base, 1 - base)
            y_fav = np.where(fav_yes, y, 1 - y)
            p_main_fav = np.where(fav_yes, p_main, 1 - p_main)
            for bname, lo, hi in BANDS:
                m = (base_fav >= lo) & (base_fav <= hi)
                if m.sum() < 200:
                    cells.append({"cell": f"{fn}_FAV_{bname}_{sp}", "family": "F1F2", "fold": fn,
                                  "sport": sp, "band": bname, "orient": "FAV", "n": int(m.sum()),
                                  "insufficient": True})
                    continue
                seed_i += 1
                c = eval_pair_cell(f"{fn}_FAV_{bname}_{sp}", "F1F2", fn, sp, bname, "FAV",
                                   y_fav[m], p_main_fav[m], base_fav[m], gid[m], date[m], seed_i)
                cells.append(c)
                formal_cells.append(c)
    log(f"hist WF cells={len(cells)} formal={len([c for c in formal_cells if c.get('family')=='F1F2'])}")
    return {"cells": cells, "skipped": skipped, "model_meta": model_meta}


def replay_gate_stream(df, label, price_note, min_slates=MIN_SLATES_GATE):
    """Replay anytime-valid gate on a leg stream (real asks or proxy book asks)."""
    if len(df) == 0:
        return {"label": label, "n": 0, "insufficient": True}
    d = df.copy()
    if "p_eff" not in d.columns:
        d = add_fee_columns(d, "ask", "hit")
    d["date"] = d["date"].astype(str)
    d = d.sort_values(["date", "gid"]).reset_index(drop=True)
    dates, X, n_s, cost_s = slate_aggregate(d)
    rois = cluster_boot_roi(d["profit"].to_numpy(float), d["cost"].to_numpy(float),
                            d["gid"].astype(str).to_numpy(), d["date"].astype(str).to_numpy(),
                            seed=SEED_BOOT + 101)
    _, logE_kelly = kelly_mixture_logE_slate(d["p_eff"].to_numpy(float),
                                             d["hit"].to_numpy(float),
                                             d["date"].astype(str).to_numpy())
    logE_wsr, lam = wsr_agrapa_log_e(X)
    logE_mix = fixed_mix_log_e(X)
    T = len(dates)
    def _cross(logE, thr):
        return first_cross_index(logE, math.log(thr), min_slates=min_slates)
    out = {
        "label": label, "price_note": price_note, "n": int(len(d)), "n_dates": int(T),
        "roi": rois,
        "max_E_kelly_leg": max(1.0, float(np.exp(np.max(logE_kelly)))) if T else None,
        "max_E_wsr": max(1.0, float(np.exp(np.max(logE_wsr)))) if T else None,
        "max_E_fixmix": max(1.0, float(np.exp(np.max(logE_mix)))) if T else None,
        "final_E_wsr": float(np.exp(logE_wsr[-1])) if T else None,
        "promote_wsr_E20": _cross(logE_wsr, E_THRESH_05),
        "promote_wsr_E50": _cross(logE_wsr, E_THRESH_02),
        "promote_wsr_E20_date": None, "promote_fixmix_E20": _cross(logE_mix, E_THRESH_05),
        "promote_kelly_leg_E20": _cross(logE_kelly, E_THRESH_05),
        "promote_fixmix_E20_date": None, "promote_kelly_leg_E20_date": None,
        "dates": [str(x) for x in dates],
    }
    if out["promote_wsr_E20"] is not None:
        out["promote_wsr_E20_date"] = str(dates[out["promote_wsr_E20"] - 1])
    if out["promote_fixmix_E20"] is not None:
        out["promote_fixmix_E20_date"] = str(dates[out["promote_fixmix_E20"] - 1])
    if out["promote_kelly_leg_E20"] is not None:
        out["promote_kelly_leg_E20_date"] = str(dates[out["promote_kelly_leg_E20"] - 1])
    # store compact E path tail (every date) for JSON? keep decimated
    return out


def run_hist_gate_replay(hist_fav):
    log("replaying anytime-valid gate on F1/F2 real-vig favored-side streams ...")
    out = {"cells": []}
    for fold in FOLDS:
        fn = fold["name"]
        sub = hist_fav[hist_fav["season"] == fold["test"]].copy()
        if len(sub) == 0:
            continue
        out["cells"].append(replay_gate_stream(
            sub, f"F1F2_{fn}_POOLED_FAVORED",
            "real-vig favored-side book/consensus ask; Kalshi taker fee formula applied as proxy (not executable)"))
        for sp in ["NBA", "NFL", "NHL", "NCAAB"]:
            ss = sub[sub["sport"] == sp]
            if len(ss) >= 100:
                out["cells"].append(replay_gate_stream(
                    ss, f"F1F2_{fn}_{sp}_FAVORED",
                    "real-vig favored-side book ask proxy; not executable Kalshi ask"))
    return out
# ===========================================================================
# Sequential gate simulation benchmark (+0% noise vs +3%..+8% edges)
# ===========================================================================
SIM_METHODS = [
    "KELLY_MIX_E20_LEG", "KELLY_MIX_E50_LEG",
    "BONF_E200_KELLY_LEG", "EBH_Q10_KELLY_LEG",
    "SLATE_FIXMIX_E20", "SLATE_FIXMIX_E50", "BONF_E200_FIXMIX", "EBH_Q10_FIXMIX",
    "WSR_AGRAPA_E20", "WSR_AGRAPA_E50", "BONF_E200_WSR", "EBH_Q10_WSR",
    "DAILY_PEEK_P05_LEG", "DAILY_PEEK_P05_SLATE",
    "SINGLE_LOOK_P05_H60_LEG", "SINGLE_LOOK_P05_H60_SLATE",
]


def _first_cross_bool(cond, T):
    anyc = cond.any(axis=-1)
    idx = np.argmax(cond, axis=-1) + 1  # 1-based slate index
    idx = np.where(anyc, idx, T + 1)
    return idx.astype(np.int32)


def _method_promo_times(y, inv_ask_t, cost_t, inv_peff_t, peff_t, K, T, m,
                        min_slates=MIN_SLATES_GATE):
    Rc = y.shape[0]
    # net returns
    profit = y * inv_ask_t - cost_t
    cost_sum = cost_t.sum(axis=-1)
    X = profit.sum(axis=-1) / np.maximum(cost_sum, 1e-12)
    # leg x stats
    sx_s = y * inv_peff_t - 1.0
    sx_s = sx_s.sum(axis=-1)
    xx = y * (inv_peff_t - 1.0) ** 2 + (1.0 - y) * 1.0
    sx2_s = xx.sum(axis=-1)
    t_grid = np.arange(1, T + 1)
    elig = t_grid >= min_slates
    out = {}
    # 1) Kelly-optimal mixture LR e-values (leg-level, Grunwald safe test)
    J = len(ALT_EDGES)
    logE_comp = np.zeros((J, Rc, K, T))
    for j, e in enumerate(ALT_EDGES):
        q_over_m = 1.0 + float(e)
        term0 = np.log(np.clip(1.0 - peff_t * q_over_m, 1e-9, None)) \
            - np.log(np.clip(1.0 - peff_t, 1e-9, None))
        ll = y * math.log(q_over_m) + (1.0 - y) * term0
        ll_slate = ll.sum(axis=-1)
        logE_comp[j] = np.cumsum(ll_slate, axis=2)
    logE_kelly = logsumexp(logE_comp, axis=0) - math.log(J)
    for nm, thr in [("KELLY_MIX_E20_LEG", E_THRESH_05), ("KELLY_MIX_E50_LEG", E_THRESH_02)]:
        cond = (logE_kelly >= math.log(thr)) & elig[None, None, :]
        out[nm] = _first_cross_bool(cond, T)
    # exact family-wise Ville (Bonferroni over K candidates): threshold K/thr_alpha
    bonf_thr = K * E_THRESH_05  # 10 * 20 = 200 => family-wise alpha <= 0.05
    out["BONF_E200_KELLY_LEG"] = _first_cross_bool(
        (logE_kelly >= math.log(bonf_thr)) & elig[None, None, :], T)
    def _ebh_times(logE, q):
        promo = np.full((Rc, K), T + 1, dtype=np.int32)
        for t in range(min_slates - 1, T):
            e_t = np.exp(np.clip(logE[:, :, t], -60, 60))
            order = np.argsort(-e_t, axis=1)
            es = np.take_along_axis(e_t, order, axis=1)
            crit = K / (q * np.arange(1, K + 1))
            ok = es >= crit[None, :]
            anyok = ok.any(axis=1)
            for r in np.where(anyok)[0]:
                kstar = int(K - np.argmax(ok[r, ::-1]))
                for kk in order[r, :kstar]:
                    if promo[r, kk] == T + 1:
                        promo[r, kk] = t + 1
        return promo
    out["EBH_Q10_KELLY_LEG"] = _ebh_times(logE_kelly, 0.10)
    # 2) Slate WSR aGRAPA capital-process martingale
    sx_run = np.zeros((Rc, K))
    sx2_run = np.zeros((Rc, K))
    cum = np.zeros((Rc, K))
    logE_wsr = np.zeros((Rc, K, T))
    for t in range(T):
        den = t + GRAPA_PRIOR_N
        mu_hat = sx_run / den
        m2_hat = (sx2_run + GRAPA_PRIOR_N * GRAPA_INIT_M2) / den
        lam_t = np.clip(mu_hat / np.maximum(m2_hat, 1e-12), GRAPA_FLOOR, GRAPA_CAP)
        fac = 1.0 + lam_t * X[:, :, t]
        cum = cum + np.log(np.clip(fac, 1e-12, None))
        logE_wsr[:, :, t] = cum
        sx_run += X[:, :, t]
        sx2_run += X[:, :, t] ** 2
    for nm, thr in [("WSR_AGRAPA_E20", E_THRESH_05), ("WSR_AGRAPA_E50", E_THRESH_02)]:
        cond = (logE_wsr >= math.log(thr)) & elig[None, None, :]
        out[nm] = _first_cross_bool(cond, T)
    out["BONF_E200_WSR"] = _first_cross_bool(
        (logE_wsr >= math.log(bonf_thr)) & elig[None, None, :], T)
    # 3) Fixed-lambda Kelly mixture (capital-process martingale)
    log_mix_mat = np.log(np.clip(1.0 + LAMBDA_GRID[None, None, None, :] * X[..., None], 1e-12, None))
    logE_mix = logsumexp(np.cumsum(log_mix_mat, axis=2), axis=-1) - math.log(len(LAMBDA_GRID))
    for nm, thr in [("SLATE_FIXMIX_E20", E_THRESH_05), ("SLATE_FIXMIX_E50", E_THRESH_02)]:
        cond = (logE_mix >= math.log(thr)) & elig[None, None, :]
        out[nm] = _first_cross_bool(cond, T)
    out["BONF_E200_FIXMIX"] = _first_cross_bool(
        (logE_mix >= math.log(bonf_thr)) & elig[None, None, :], T)
    # 4) e-BH q=0.10 across K candidates on WSR aGRAPA and fixed-mixture e-values
    out["EBH_Q10_WSR"] = _ebh_times(logE_wsr, 0.10)
    out["EBH_Q10_FIXMIX"] = _ebh_times(logE_mix, 0.10)
    # 5) Naive daily-peeking fixed p<0.05 (leg z-test cumulative)
    cum1 = np.cumsum(sx_s, axis=2)
    cum2 = np.cumsum(sx2_s, axis=2)
    n_cum = (m * np.arange(1, T + 1)).astype(float)[None, None, :]
    mean_l = cum1 / n_cum
    var_l = np.maximum(cum2 / n_cum - mean_l ** 2, 1e-12)
    z_l = mean_l / np.sqrt(var_l / n_cum)
    p_l = norm.sf(z_l)
    out["DAILY_PEEK_P05_LEG"] = _first_cross_bool((p_l < 0.05) & elig[None, None, :], T)
    # 6) Naive daily-peeking fixed p<0.05 (slate cluster t-test)
    cumX = np.cumsum(X, axis=2)
    cumX2 = np.cumsum(X ** 2, axis=2)
    n_s = np.arange(1, T + 1).astype(float)[None, None, :]
    mean_s = cumX / n_s
    var_s = np.maximum(cumX2 / n_s - mean_s ** 2, 1e-12)
    z_s = mean_s / np.sqrt(var_s / n_s)
    # ddof-free t approx; use normal sf (large dof) + small-sample guard
    p_s = norm.sf(z_s)
    out["DAILY_PEEK_P05_SLATE"] = _first_cross_bool((p_s < 0.05) & elig[None, None, :], T)
    # 7) single-look fixed p<0.05 at horizon 60
    h = min(60, T)
    hi = h - 1
    for nm, p_arr in [("SINGLE_LOOK_P05_H60_LEG", p_l), ("SINGLE_LOOK_P05_H60_SLATE", p_s)]:
        promo = np.full((Rc, K), T + 1, dtype=np.int32)
        if h >= min_slates:
            hit = p_arr[:, :, hi] < 0.05
            promo = np.where(hit, h, T + 1).astype(np.int32)
        out[nm] = promo
    return out


def _simulate_sport_tpl(tpl, edges, reps, T, m, K, seed, rho=0.0):
    rng = np.random.default_rng(seed)
    N = len(tpl["p_eff"])
    tpl_peff = tpl["p_eff"].astype(float)
    tpl_cost = tpl["cost"].astype(float)
    tpl_ask = tpl["ask"].astype(float)
    null_acc = {meth: {"fwer_num": 0, "fpr_num": 0, "reps": 0, "cands": 0} for meth in SIM_METHODS}
    mixed_acc = {e: {meth: {"true_num": 0, "true_den": 0, "fdp_sum": 0,
                            "reps": 0, "false_num": 0, "total_num": 0, "ttd": []}
                     for meth in SIM_METHODS} for e in edges}
    chunk = 25 if not SMOKE else 10
    G = 6
    if rho > 0:
        # random equal game-group assignment per slate (5 legs per game)
        groups_tm = np.zeros((T, m), dtype=int)
        for t in range(T):
            g = np.repeat(np.arange(G), int(np.ceil(m / G)))[:m]
            rng.shuffle(g)
            groups_tm[t] = g
    done = 0
    while done < reps:
        Rc = min(chunk, reps - done)
        idx = rng.integers(0, N, size=(Rc, K, T, m))
        ask_t = tpl_ask[idx]
        cost_t = tpl_cost[idx]
        peff_t = tpl_peff[idx]
        inv_ask_t = 1.0 / np.maximum(ask_t, 1e-9)
        inv_peff_t = 1.0 / np.maximum(peff_t, 1e-9)
        shape = (Rc, K, T, m)
        if rho <= 0:
            u = rng.random(shape)
        else:
            zg = rng.standard_normal((Rc, K, T, G))
            zl = rng.standard_normal(shape)
            gidx = np.broadcast_to(groups_tm[None, None, :, :], shape)
            zg_leg = np.take_along_axis(zg, gidx, axis=3)
            z = math.sqrt(rho) * zg_leg + math.sqrt(1.0 - rho) * zl
            u = norm.cdf(z)
        # null family (all K candidates null)
        y_null = (u < peff_t).astype(float)
        proms = _method_promo_times(y_null, inv_ask_t, cost_t, inv_peff_t, peff_t, K, T, m)
        for meth in SIM_METHODS:
            pm = proms[meth]
            acc = null_acc[meth]
            acc["fwer_num"] += int((pm <= T).any(axis=1).sum())
            acc["fpr_num"] += int((pm <= T).sum())
            acc["reps"] += Rc
            acc["cands"] += Rc * K
        # mixed family per edge (candidates 0,1 true with injected net edge e)
        true_idx = np.array([0, 1])
        false_idx = np.arange(2, K)
        for e in edges:
            y = (u < peff_t).astype(float)
            if e > 0:
                pt = np.clip(peff_t[:, :2] * (1.0 + float(e)), 0.0, 0.999)
                y[:, :2] = (u[:, :2] < pt).astype(float)
            proms = _method_promo_times(y, inv_ask_t, cost_t, inv_peff_t, peff_t, K, T, m)
            for meth in SIM_METHODS:
                pm = proms[meth]
                pb = pm <= T
                acc = mixed_acc[e][meth]
                tn = int(pb[:, true_idx].sum())
                fn = int(pb[:, false_idx].sum())
                tot = tn + fn
                fdp_rep = np.where(tot > 0, fn / np.maximum(tot, 1), 0.0)
                acc["fdp_sum"] += float(fdp_rep.sum())
                acc["true_num"] += tn
                acc["true_den"] += Rc * len(true_idx)
                acc["false_num"] += fn
                acc["total_num"] += tot
                acc["reps"] += Rc
                if tn > 0:
                    vals = pm[:, true_idx][pb[:, true_idx]]
                    acc["ttd"].extend(vals.tolist())
        done += Rc
    null_out = {}
    for meth in SIM_METHODS:
        a = null_acc[meth]
        null_out[meth] = {"fwer": float(a["fwer_num"] / max(a["reps"], 1)),
                          "fpr_cand": float(a["fpr_num"] / max(a["cands"], 1))}
    mixed_out = {}
    for e in edges:
        mixed_out[str(e)] = {}
        for meth in SIM_METHODS:
            a = mixed_acc[e][meth]
            ttd = np.asarray(a["ttd"], float)
            mixed_out[str(e)][meth] = {
                "power": float(a["true_num"] / max(a["true_den"], 1)),
                "mean_fdp": float(a["fdp_sum"] / max(a["reps"], 1)),
                "flag_fdr": float(a["false_num"] / max(a["total_num"], 1)) if a["total_num"] > 0 else 0.0,
                "ttd_mean_slates": float(ttd.mean()) if len(ttd) else None,
                "ttd_median_slates": float(np.median(ttd)) if len(ttd) else None,
                "ttd_mean_legs": float(ttd.mean() * m) if len(ttd) else None,
                "n_detected": int(len(ttd)),
            }
    return {"null": null_out, "mixed": mixed_out}


def run_simulation(hist, f3_both):
    log("building sport templates and running e-value gate simulation benchmark ...")
    templates = {}
    for sp in ["NBA", "NCAAB", "NHL"]:
        d = f3_both[f3_both["sport"] == sp].copy()
        d = d[np.isfinite(d["p_eff"]) & (d["p_eff"] <= 0.86) & (d["ask"] > 0)].copy()
        if len(d) >= 500:
            templates[sp] = {"p_eff": d["p_eff"].to_numpy(float),
                             "cost": d["cost"].to_numpy(float),
                             "ask": d["own_ask"].to_numpy(float),
                             "source": "F3 Dec-2026 real Kalshi asks (both sides, spread<=0.05, p_eff<=0.86)",
                             "n_template": int(len(d))}
    # NFL: F3 has no settled results -> use real-vig YES-side book asks (proxy fee applied)
    dn = hist[(hist["sport"] == "NFL") & (hist["season"] == "2025-26")].copy()
    if len(dn) > 0:
        dn = add_fee_columns(dn, "ask", "hit")
        dn = dn[np.isfinite(dn["p_eff"]) & (dn["p_eff"] <= 0.86)]
        templates["NFL"] = {"p_eff": dn["p_eff"].to_numpy(float),
                            "cost": dn["cost"].to_numpy(float),
                            "ask": dn["ask"].to_numpy(float),
                            "source": "F2 2025-26 real-vig NFL book asks (F3 NFL absent); exact Kalshi taker fee formula applied as proxy",
                            "n_template": int(len(dn))}
    per_sport = {}
    for sp, tpl in templates.items():
        log(f"  simulation sport={sp} n_template={tpl['n_template']} reps={SIM_REPS} T={SIM_T} ...")
        sp_seed = {"NBA": 1103, "NFL": 2207, "NHL": 3301, "NCAAB": 4409}.get(sp, 5501)
        per_sport[sp] = _simulate_sport_tpl(tpl, SIM_EDGES, SIM_REPS, SIM_T, SIM_M, 10, SEED + sp_seed)
        per_sport[sp]["template_source"] = tpl["source"]
        per_sport[sp]["n_template"] = tpl["n_template"]
    # pooled across sports (mean of per-sport metric values)
    pooled = {"null": {}, "mixed": {}}
    sports = list(per_sport.keys())
    for meth in SIM_METHODS:
        pooled["null"][meth] = {
            "fwer": float(np.mean([per_sport[s]["null"][meth]["fwer"] for s in sports])),
            "fpr_cand": float(np.mean([per_sport[s]["null"][meth]["fpr_cand"] for s in sports])),
        }
    for e in SIM_EDGES:
        es = str(e)
        pooled["mixed"][es] = {}
        for meth in SIM_METHODS:
            vals = [per_sport[s]["mixed"][es][meth] for s in sports]
            ttd = [v["ttd_mean_slates"] for v in vals if v["ttd_mean_slates"] is not None]
            pooled["mixed"][es][meth] = {
                "power": float(np.mean([v["power"] for v in vals])),
                "mean_fdp": float(np.mean([v["mean_fdp"] for v in vals])),
                "flag_fdr": float(np.mean([v["flag_fdr"] for v in vals])),
                "ttd_mean_slates": float(np.mean(ttd)) if ttd else None,
            }
    # cluster stress: game-cluster rho=0.10 on NBA template, null +5% mixed
    stress = None
    if "NBA" in templates:
        log("  cluster-stress simulation rho=0.10 (NBA template) ...")
        stress = _simulate_sport_tpl(templates["NBA"], [0.0, 0.05], STRESS_REPS, SIM_T, SIM_M, 10,
                                     SEED + 777, rho=0.10)
        stress["rho"] = 0.10
        stress["sport"] = "NBA"
        stress["reps"] = STRESS_REPS
    return {"per_sport": per_sport, "pooled": pooled, "stress": stress,
            "params": {"edges": SIM_EDGES, "reps": SIM_REPS, "T": SIM_T, "m": SIM_M,
                       "K": 10, "min_slates": MIN_SLATES_GATE, "alt_edges": ALT_EDGES.tolist(),
                       "lambda_grid": LAMBDA_GRID.tolist(), "grapa_cap": GRAPA_CAP,
                       "grapa_floor": GRAPA_FLOOR}}
# ===========================================================================
# F3 Dec-2026 real Kalshi panel + sequential gate application
# ===========================================================================
def compute_online_blend_f3(yes, min_prior_dates=3, min_train=300):
    """Causal expanding-date logistic recalibration of model_p vs Kalshi mid.

    For each ET slate_date d, fit on strictly prior dates only:
      y ~ logit(mid) + (logit(model_p)-logit(mid)).
    Warm-up dates (first <3 prior dates) are excluded from OOS evaluation.
    """
    d = yes[yes["model_p"].notna()].copy()
    d = d.sort_values(["slate_date", "game_key", "ticker"]).reset_index(drop=True)
    d["lm"] = logit(np.clip(d["yes_mid"].to_numpy(float), 1e-4, 1 - 1e-4))
    d["lp"] = logit(np.clip(d["model_p"].to_numpy(float), 1e-4, 1 - 1e-4))
    d["y"] = d["hit"].to_numpy(float)
    preds = np.full(len(d), np.nan)
    dates = sorted(d["slate_date"].astype(str).unique())
    fitted = []
    for dt in dates:
        prior = d[d["slate_date"].astype(str) < dt]
        te_idx = d.index[d["slate_date"].astype(str) == dt].to_numpy()
        if len(te_idx) == 0:
            continue
        if prior["slate_date"].nunique() < min_prior_dates or len(prior) < min_train:
            continue
        Xtr = np.column_stack([prior["lm"].to_numpy(float),
                               (prior["lp"] - prior["lm"]).to_numpy(float)])
        Xte = np.column_stack([d.loc[te_idx, "lm"].to_numpy(float),
                               (d.loc[te_idx, "lp"] - d.loc[te_idx, "lm"]).to_numpy(float)])
        lr = LogisticRegression(C=1.0, solver="lbfgs", max_iter=500)
        lr.fit(Xtr, prior["y"].to_numpy(int))
        preds[te_idx] = lr.predict_proba(Xte)[:, 1]
        fitted.append({"date": str(dt), "prior_n": int(len(prior)),
                       "coef_mid": float(lr.coef_[0][0]), "coef_gap": float(lr.coef_[0][1]),
                       "intercept": float(lr.intercept_[0]), "n_test": int(len(te_idx))})
    d["p_blend"] = np.clip(preds, 1e-4, 1 - 1e-4)
    d["eval_mask"] = np.isfinite(preds)
    return d, fitted


def run_f3_eval(f3_yes, formal_cells):
    log("running F3 causal online-blend evaluation vs Kalshi mid ...")
    d, fitted = compute_online_blend_f3(f3_yes)
    ev = d[d["eval_mask"]].copy()
    base = np.clip(ev["yes_mid"].to_numpy(float), 1e-6, 1 - 1e-6)
    p_mod = ev["p_blend"].to_numpy(float)
    y = ev["hit"].to_numpy(float)
    gid = ev["game_key"].astype(str).to_numpy()
    date = ev["slate_date"].astype(str).to_numpy()
    cells = []
    seed_i = 5000
    for sp in ["NBA", "NCAAB", "NHL", "ALL"]:
        for bname, lo, hi in BANDS:
            m = np.ones(len(ev), bool) if sp == "ALL" else (ev["sport"].astype(str).to_numpy() == sp)
            m = m & (base >= lo) & (base <= hi)
            tag = f"F3_{'ALL' if sp == 'ALL' else sp}_{bname}"
            if m.sum() < 200:
                cells.append({"cell": tag, "family": "F3", "fold": "F3", "sport": sp,
                              "band": bname, "orient": "YES", "n": int(m.sum()), "insufficient": True})
                continue
            seed_i += 1
            c = eval_pair_cell(tag, "F3", "F3", sp, bname, "YES", y[m], p_mod[m], base[m],
                               gid[m], date[m], seed_i)
            c["secondary_raw_model_p_brier"] = float(np.mean(
                (np.clip(ev.loc[m, "model_p"].to_numpy(float), 0.01, 0.99) - y[m]) ** 2))
            cells.append(c)
            formal_cells.append(c)
    audit = {
        "model_p_rows": int(d["model_p"].notna().sum()),
        "eval_rows": int(len(ev)), "eval_dates": int(ev["slate_date"].nunique()),
        "eval_date_min": str(ev["slate_date"].min()) if len(ev) else None,
        "eval_date_max": str(ev["slate_date"].max()) if len(ev) else None,
        "warmup_dates": int(d["slate_date"].nunique() - ev["slate_date"].nunique()),
        "by_sport_eval": {str(k): int(v) for k, v in ev.groupby("sport").size().items()},
        "fit_steps": fitted,
        "candidate": "causal expanding ET-date logistic recalibration of production model_p around Kalshi mid",
    }
    log(f"F3 eval rows={len(ev)} dates={audit['eval_dates']} cells={len(cells)}")
    return {"online_blend": audit, "cells": cells, "frame": ev}


def run_f3_roi(f3_both, blend_frame, formal_cells):
    log("running F3 real-ask taker ROI arms (exact ceil fees, DNP excluded) ...")
    ev = blend_frame[blend_frame["eval_mask"]].copy()
    pmap = dict(zip(ev["ticker"].astype(str), ev["p_blend"].to_numpy(float)))
    eval_dates = set(ev["slate_date"].astype(str).unique())
    both = f3_both[f3_both["ticker"].astype(str).isin(pmap)
                   & f3_both["slate_date"].astype(str).isin(eval_dates)].copy()
    both["p_yes"] = both["ticker"].astype(str).map(pmap)
    both["p_side"] = np.where(both["side"].astype(str) == "yes", both["p_yes"], 1.0 - both["p_yes"])
    both["edge"] = both["p_side"].to_numpy(float) - both["p_eff"].to_numpy(float)
    out = {"eval_dates": int(len(eval_dates)), "eval_tickers": int(len(pmap)),
           "both_side_rows": int(len(both)), "arms": {}}
    # edge diagnostic
    per_ticker = both.sort_values("edge", ascending=False).drop_duplicates("ticker", keep="first")
    out["edge_diag"] = {
        "n_ticker_sides": int(len(both)),
        "tickers": int(both["ticker"].nunique()),
        "max_best_edge": float(per_ticker["edge"].max()) if len(per_ticker) else None,
        "mean_best_edge": float(per_ticker["edge"].mean()) if len(per_ticker) else None,
        "n_edge_gt_0": int((per_ticker["edge"] > 0).sum()),
        "n_edge_gt_minus1c": int((per_ticker["edge"] > -0.01).sum()),
        "n_edge_gt_minus2c": int((per_ticker["edge"] > -0.02).sum()),
        "note": "edge = p_blend_side - (ask_side + exact ceil taker fee); >0 required to trade",
    }
    arms = {}
    # 1) EDGE_SELECT: trade side with max positive edge
    sel = per_ticker[per_ticker["edge"] > 0].copy()
    arms["EDGE_SELECT"] = sel
    # 2) FAVORED_ONE_SIDE: one side per ticker with higher own_mid
    fav = both.sort_values(["own_mid", "ticker"], ascending=[False, True]).drop_duplicates("ticker", keep="first")
    arms["FAVORED_ONE_SIDE"] = fav
    # 3) ALL_YES
    arms["ALL_YES_SIDE"] = both[both["side"].astype(str) == "yes"].copy()
    # 4) ALL_SIDES
    arms["ALL_SIDES"] = both.copy()
    for nm, d in arms.items():
        if len(d) < 10:
            out["arms"][nm] = {"n": int(len(d)), "insufficient": True}
            continue
        ro = cluster_boot_roi(d["profit"].to_numpy(float), d["cost"].to_numpy(float),
                              d["gid"].astype(str).to_numpy(), d["slate_date"].astype(str).to_numpy(),
                              seed=SEED_BOOT + 555)
        ro["mean_ask"] = float(np.mean(d["own_ask"].to_numpy(float))) if "own_ask" in d else float(np.mean(d["ask"]))
        ro["mean_hit"] = float(np.mean(d["hit"].to_numpy(float)))
        ro["n_dates"] = int(d["slate_date"].nunique())
        ro["by_sport"] = {str(k): int(v) for k, v in d.groupby("sport").size().items()}
        ro["arm"] = nm
        out["arms"][nm] = ro
        fc = {"cell": f"F3_ROI_{nm}", "family": "F3_ROI", "fold": "F3", "sport": "ALL",
              "band": "ALL", "orient": "YES", "n": int(len(d)), "roi": ro,
              "p_cons_roi": ro.get("p_cons"), "ci_pos": ro.get("ci_pos")}
        formal_cells.append(fc)
    return out


def run_f3_gate_replay(f3_both):
    log("replaying anytime-valid gate on F3 real-ask streams ...")
    fav = f3_both.sort_values(["own_mid", "ticker"], ascending=[False, True]).drop_duplicates("ticker", keep="first").copy()
    fav = fav[fav["hit"].isin([0, 1])].copy()
    out = {"cells": [], "ebh": {}}
    keep_cells = []
    for sp in ["ALL", "NBA", "NCAAB", "NHL"]:
        d = fav if sp == "ALL" else fav[fav["sport"] == sp]
        if len(d) < 100:
            continue
        r = replay_gate_stream(d, f"F3_{sp}_FAVORED_ONESIDE",
                               "real Kalshi ask, spread<=0.05, exact ceil taker fee, ET slate_date")
        out["cells"].append(r)
        keep_cells.append((sp, d))
    # e-BH across F3 favored-side sport/pooled cells aligned by union ET dates
    try:
        dates_union = sorted(set().union(*[set(d["slate_date"].astype(str)) for _, d in keep_cells]))
        if dates_union:
            E = np.ones((len(keep_cells), len(dates_union)))
            for i, (sp, d) in enumerate(keep_cells):
                dd, Xa, _, _ = slate_aggregate(d.assign(date=d["slate_date"].astype(str)))
                logE, _ = wsr_agrapa_log_e(Xa)
                emap = {str(dt): float(np.exp(le)) for dt, le in zip(dd, logE)}
                last = 1.0
                for j, dt in enumerate(dates_union):
                    last = emap.get(dt, last)
                    E[i, j] = last
            rej_dates = {}
            for j, dt in enumerate(dates_union):
                if j + 1 < MIN_SLATES_GATE:
                    continue
                rej = ebh_reject(E[:, j], 0.10)
                for i, (sp, _) in enumerate(keep_cells):
                    if rej[i] and sp not in rej_dates:
                        rej_dates[sp] = {"date": dt, "E": float(E[i, j])}
            out["ebh"] = {"q": 0.10, "K_cells": len(keep_cells),
                          "cells": [sp for sp, _ in keep_cells],
                          "rejected": rej_dates,
                          "max_E_by_cell": {sp: float(E[i].max()) for i, (sp, _) in enumerate(keep_cells)}}
    except Exception as exc:
        out["ebh"] = {"error": str(exc)[:300]}
    return out


def _boot_as_diff(hit, L, fill, gated_mask, gid, date, B=B_BOOT, seed=SEED_BOOT + 909):
    """Paired cluster bootstrap for Delta_AS = AS(gated fills) - AS(all fills)."""
    hit = np.asarray(hit, float)
    L = np.asarray(L, float)
    fill = np.asarray(fill, bool)
    g = (fill & np.asarray(gated_mask, bool))
    if fill.sum() < 10:
        return {"n_all": int(fill.sum()), "n_gated": int(g.sum()), "insufficient": True}
    out = {"n_all": int(fill.sum()), "n_gated": int(g.sum()),
           "as_all": float(hit[fill].mean() - L[fill].mean()),
           "as_gated": float(hit[g].mean() - L[g].mean()) if g.sum() > 0 else None,
           "delta_as": float((hit[g].mean() - L[g].mean()) - (hit[fill].mean() - L[fill].mean()))
           if g.sum() > 0 else None}
    for tag, cl, sd in [("gid", gid, seed + 1), ("date", date, seed + 2)]:
        codes, C = _codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_two_{tag}"] = None
            continue
        na = np.bincount(codes, weights=fill.astype(float), minlength=C)
        ya = np.bincount(codes, weights=np.where(fill, hit, 0.0), minlength=C)
        la = np.bincount(codes, weights=np.where(fill, L, 0.0), minlength=C)
        ng = np.bincount(codes, weights=g.astype(float), minlength=C)
        yg = np.bincount(codes, weights=np.where(g, hit, 0.0), minlength=C)
        lg = np.bincount(codes, weights=np.where(g, L, 0.0), minlength=C)
        rng = np.random.default_rng(sd)
        idx = rng.integers(0, C, size=(B, C))
        na_b = na[idx].sum(1)
        ng_b = ng[idx].sum(1)
        as_a = (ya[idx].sum(1) - la[idx].sum(1)) / np.maximum(na_b, 1)
        as_g = (yg[idx].sum(1) - lg[idx].sum(1)) / np.maximum(ng_b, 1)
        diff = as_g - as_a
        diff = diff[np.isfinite(diff) & (ng_b > 0)]
        out[f"ci_{tag}"] = _ci95(diff)
        if len(diff):
            p_lo = (np.sum(diff <= 0) + 1) / (len(diff) + 1)
            p_hi = (np.sum(diff >= 0) + 1) / (len(diff) + 1)
            out[f"p_two_{tag}"] = float(min(1.0, 2.0 * min(p_lo, p_hi)))
        else:
            out[f"p_two_{tag}"] = None
    ps = [x for x in (out.get("p_two_gid"), out.get("p_two_date")) if x is not None]
    out["p_cons"] = float(max(ps)) if ps else None
    out["ci_excl0"] = bool(out.get("ci_gid", [None, None])[0] is not None
                          and out.get("ci_gid", [None, None])[1] is not None
                          and out.get("ci_date", [None, None])[0] is not None
                          and out.get("ci_date", [None, None])[1] is not None
                          and ((out["ci_gid"][0] > 0 and out["ci_date"][0] > 0)
                               or (out["ci_gid"][1] < 0 and out["ci_date"][1] < 0)))
    return out


def _maker_blend_asof(f3_both, asof_date):
    prior = f3_both[(f3_both["slate_date"].astype(str) < str(asof_date))
                    & f3_both["model_p"].notna() & f3_both["own_mid"].notna()].copy()
    if len(prior) < 300 or prior["slate_date"].nunique() < 3:
        return None
    lm = logit(np.clip(prior["own_mid"].to_numpy(float), 1e-4, 1 - 1e-4))
    lp = logit(np.clip(prior["model_p"].to_numpy(float), 1e-4, 1 - 1e-4))
    X = np.column_stack([lm, lp - lm])
    lr = LogisticRegression(C=1.0, solver="lbfgs", max_iter=500)
    lr.fit(X, prior["hit"].to_numpy(int))
    return lr


def run_maker_arm(shadow, f3_both, formal_cells):
    log("running fill-conditional maker simulation via maker_fill_simulator rules ...")
    s = shadow.copy()
    s["date"] = s["slate_date"].astype(str)
    # causal side blend as-of each shadow date fit on prior F3 both-side rows
    p_cand = np.full(len(s), np.nan)
    for dt in sorted(s["date"].unique()):
        lr = _maker_blend_asof(f3_both, dt)
        if lr is None:
            continue
        idx = np.where((s["date"] == dt).to_numpy())[0]
        lm = logit(np.clip(s.loc[idx, "mid"].to_numpy(float), 1e-4, 1 - 1e-4))
        lp = logit(np.clip(s.loc[idx, "model_p"].to_numpy(float), 1e-4, 1 - 1e-4))
        valid = np.isfinite(lm) & np.isfinite(lp)
        if valid.sum() == 0:
            continue
        X = np.column_stack([lm[valid], (lp - lm)[valid]])
        pv = np.full(len(idx), np.nan)
        pv[valid] = lr.predict_proba(X)[:, 1]
        p_cand[idx] = pv
    s["p_cand"] = p_cand
    out = {"rows": int(len(s)), "et_dates": int(s["date"].nunique()),
           "date_min": str(s["date"].min()), "date_max": str(s["date"].max()),
           "p_cand_coverage": float(np.isfinite(p_cand).mean()),
           "min_15_et_dates_met": bool(s["date"].nunique() >= MIN_F3_DATES),
           "note": "shadow_sim has 10 ET dates (<15): maker results are diagnostic only",
           "arms": {}}
    for lname, lcol, fcol in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
        L = s[lcol].to_numpy(float)
        fill = s[fcol].to_numpy(bool)
        hit = s["hit"].to_numpy(float)
        maker_fee = MS.maker_fee_ceil(L)
        out["arms"][lname] = {}
        # always arm
        if fill.sum() >= 30:
            mf = s.loc[fill].copy()
            mf["model_p"] = np.where(np.isfinite(mf["p_cand"]), mf["p_cand"], mf["model_p"])
            mf["L"] = L[fill]
            mf["fill_arm"] = True
            try:
                cell = MS.cell_stats(mf, "L", "fill_arm", B=B_BOOT, seed=SEED_BOOT + 17)
            except Exception as exc:
                cell = {"error": str(exc)[:200]}
            asb = cluster_boot_as(hit[fill], L[fill], s.loc[fill, "gid"].astype(str).to_numpy(),
                                  s.loc[fill, "date"].astype(str).to_numpy(), seed=SEED_BOOT + 61)
            fee_fill = MS.maker_fee_ceil(L[fill])
            prof_fill = hit[fill] - (L[fill] + fee_fill)
            roi = cluster_boot_roi(prof_fill, 1.0 + fee_fill,
                                   s.loc[fill, "gid"].astype(str).to_numpy(),
                                   s.loc[fill, "date"].astype(str).to_numpy(), seed=SEED_BOOT + 63)
            out["arms"][lname]["always"] = {
                "n_fill": int(fill.sum()), "mean_L": float(np.mean(L[fill])),
                "Ey_fill": float(np.mean(hit[fill])), "adverse_sel": float(np.mean(hit[fill]) - np.mean(L[fill])),
                "as_boot": asb, "roi_maker_fee": roi, "sim_cell": cell,
            }
            # candidate-edge gated arm: post only if p_cand > L + maker_fee
            gate_ok = np.isfinite(s["p_cand"].to_numpy(float)) & \
                (s["p_cand"].to_numpy(float) > L + maker_fee)
            gf = fill & gate_ok
            if gf.sum() >= 30:
                fee_g = MS.maker_fee_ceil(L[gf])
                roi_g = cluster_boot_roi(hit[gf] - (L[gf] + fee_g), 1.0 + fee_g,
                                         s.loc[gf, "gid"].astype(str).to_numpy(),
                                         s.loc[gf, "date"].astype(str).to_numpy(), seed=SEED_BOOT + 67)
                d_as = _boot_as_diff(hit, L, fill, gate_ok, s["gid"].astype(str).to_numpy(),
                                     s["date"].astype(str).to_numpy())
                as_g = cluster_boot_as(hit[gf], L[gf],
                                       s.loc[gf, "gid"].astype(str).to_numpy(),
                                       s.loc[gf, "date"].astype(str).to_numpy(), seed=SEED_BOOT + 65)
                out["arms"][lname]["edge_gated"] = {
                    "n_fill": int(gf.sum()), "mean_L": float(np.mean(L[gf])),
                    "Ey_fill": float(np.mean(hit[gf])), "adverse_sel": float(np.mean(hit[gf]) - np.mean(L[gf])),
                    "as_boot": as_g, "roi_maker_fee": roi_g, "delta_as_vs_always": d_as,
                }
            else:
                out["arms"][lname]["edge_gated"] = {"n_fill": int(gf.sum()), "insufficient": True}
            # e-process-gated pretip arm: pause posting after first E>=20 trigger on realized fills
            # (if no trigger, identical to always -> no AS cut)
            dts = sorted(s["date"].unique())
            Xs = []
            for dt in dts:
                m_dt = fill & (s["date"] == dt).to_numpy()
                if m_dt.sum() == 0:
                    Xs.append(0.0)
                else:
                    fee_d = MS.maker_fee_ceil(L[m_dt])
                    Xs.append(float(np.sum(hit[m_dt] - (L[m_dt] + fee_d)) / np.sum(1.0 + fee_d)))
            Xs = np.asarray(Xs, float)
            if len(Xs) >= 3:
                logE_ep, _ = wsr_agrapa_log_e(Xs)
                tr_first = first_cross_index(logE_ep, math.log(E_THRESH_05), min_slates=3)
            else:
                logE_ep = np.zeros(len(Xs))
                tr_first = None
            if tr_first is None:
                gated_mask = np.ones(len(s), bool)
                trigger_date = None
            else:
                trigger_date = dts[tr_first - 1]
                gated_mask = (s["date"].astype(str) < str(trigger_date)).to_numpy()
            ep_fill = fill & gated_mask
            if ep_fill.sum() >= 30:
                as_ep = cluster_boot_as(hit[ep_fill], L[ep_fill],
                                        s.loc[ep_fill, "gid"].astype(str).to_numpy(),
                                        s.loc[ep_fill, "date"].astype(str).to_numpy(), seed=SEED_BOOT + 71)
                d_as_ep = _boot_as_diff(hit, L, fill, gated_mask, s["gid"].astype(str).to_numpy(),
                                        s["date"].astype(str).to_numpy())
                fee_ep = MS.maker_fee_ceil(L[ep_fill])
                roi_ep = cluster_boot_roi(hit[ep_fill] - (L[ep_fill] + fee_ep), 1.0 + fee_ep,
                                          s.loc[ep_fill, "gid"].astype(str).to_numpy(),
                                          s.loc[ep_fill, "date"].astype(str).to_numpy(), seed=SEED_BOOT + 73)
                out["arms"][lname]["eprocess_gated"] = {
                    "n_fill": int(ep_fill.sum()), "mean_L": float(np.mean(L[ep_fill])),
                    "Ey_fill": float(np.mean(hit[ep_fill])),
                    "adverse_sel": float(np.mean(hit[ep_fill]) - np.mean(L[ep_fill])),
                    "trigger_date": trigger_date,
                    "max_E": max(1.0, float(np.exp(np.max(logE_ep)))) if len(logE_ep) else None,
                    "as_boot": as_ep, "roi_maker_fee": roi_ep, "delta_as_vs_always": d_as_ep,
                }
            else:
                out["arms"][lname]["eprocess_gated"] = {
                    "n_fill": int(ep_fill.sum()), "insufficient": True,
                    "trigger_date": trigger_date,
                    "max_E": float(np.exp(np.max(logE_ep))) if len(logE_ep) else None,
                }
            # register formal maker diagnostic tests (coverage <15 dates => not eligible for pass)
            formal_cells.append({"cell": f"MAKER_{lname}_always", "family": "MAKER_DIAG", "fold": "F3",
                                 "sport": "ALL", "band": "ALL", "orient": "YES",
                                 "n": int(fill.sum()), "roi": roi, "as_boot": asb,
                                 "p_cons_roi": roi.get("p_cons"),
                                 "coverage_15_dates": out["min_15_et_dates_met"]})
            if out["arms"][lname].get("edge_gated", {}).get("delta_as_vs_always"):
                da = out["arms"][lname]["edge_gated"]["delta_as_vs_always"]
                formal_cells.append({"cell": f"MAKER_{lname}_edge_gated_deltaAS", "family": "MAKER_DIAG",
                                     "fold": "F3", "sport": "ALL", "band": "ALL", "orient": "YES",
                                     "n": int(gf.sum()), "p_cons_as": da.get("p_cons"),
                                     "coverage_15_dates": out["min_15_et_dates_met"]})
    return out
# ===========================================================================
# Multiplicity, verdict, verification
# ===========================================================================
def apply_multiplicity(formal_cells):
    test_names, pvals = [], []
    for c in formal_cells:
        fam = c.get("family")
        if fam in ("F1F2", "F3") and c.get("boot"):
            b = c["boot"]
            for met in ("brier", "ll"):
                pv = b.get("p_cons", {}).get("d_brier" if met == "brier" else "d_ll")
                if pv is not None:
                    test_names.append(f"{c['cell']}|{met}")
                    pvals.append(float(pv))
        elif fam == "F3_ROI" and c.get("p_cons_roi") is not None:
            test_names.append(f"{c['cell']}|roi")
            pvals.append(float(c["p_cons_roi"]))
        elif fam == "MAKER_DIAG":
            if c.get("p_cons_roi") is not None:
                test_names.append(f"{c['cell']}|roi")
                pvals.append(float(c["p_cons_roi"]))
            if c.get("p_cons_as") is not None:
                test_names.append(f"{c['cell']}|as")
                pvals.append(float(c["p_cons_as"]))
    q = bh_adjust(pvals)
    h = holm_adjust(pvals)
    qmap = {n: float(qi) for n, qi in zip(test_names, q)}
    hmap = {n: float(hi) for n, hi in zip(test_names, h)}
    for c in formal_cells:
        fam = c.get("family")
        if fam in ("F1F2", "F3"):
            c["q_brier"] = qmap.get(f"{c['cell']}|brier")
            c["q_ll"] = qmap.get(f"{c['cell']}|ll")
            c["holm_brier"] = hmap.get(f"{c['cell']}|brier")
            c["holm_ll"] = hmap.get(f"{c['cell']}|ll")
        elif fam == "F3_ROI":
            c["q_roi"] = qmap.get(f"{c['cell']}|roi")
            c["holm_roi"] = hmap.get(f"{c['cell']}|roi")
        elif fam == "MAKER_DIAG":
            c["q_roi"] = qmap.get(f"{c['cell']}|roi") if c.get("p_cons_roi") is not None else None
            c["q_as"] = qmap.get(f"{c['cell']}|as") if c.get("p_cons_as") is not None else None
            c["holm_as"] = hmap.get(f"{c['cell']}|as") if c.get("p_cons_as") is not None else None
    return {"n_tests": len(test_names), "tests": test_names,
            "pvals": [float(x) for x in pvals],
            "qvals": [float(x) for x in q], "holm": [float(x) for x in h],
            "n_bh_le_005": int(np.sum(q <= 0.05)) if len(q) else 0,
            "n_holm_le_005": int(np.sum(h <= 0.05)) if len(h) else 0}


def compute_verdict(formal_cells, f3_cov, maker_out, sim_out):
    def cell_beats(c):
        b = c.get("boot") or {}
        cie = b.get("ci_excl0", {})
        return bool(cie.get("d_brier") and cie.get("d_ll")
                    and c.get("q_brier") is not None and c.get("q_brier") <= 0.05
                    and c.get("q_ll") is not None and c.get("q_ll") <= 0.05)
    hist_primary = [c for c in formal_cells if c.get("family") == "F1F2"
                    and c.get("orient") == "YES" and c.get("boot")]
    hist_secondary = [c for c in formal_cells if c.get("family") == "F1F2"
                      and c.get("orient") == "FAV" and c.get("boot")]
    f3_primary = [c for c in formal_cells if c.get("family") == "F3" and c.get("boot")]
    hist_primary_beats = bool(hist_primary) and all(cell_beats(c) for c in hist_primary)
    hist_any_beats = any(cell_beats(c) for c in hist_primary)
    hist_secondary_beats = bool(hist_secondary) and all(cell_beats(c) for c in hist_secondary)
    f3_beats_mid = bool(f3_primary) and all(cell_beats(c) for c in f3_primary)
    f3_any_beats = any(cell_beats(c) for c in f3_primary)
    roi_pass = any(c.get("family") == "F3_ROI" and c.get("ci_pos") and c.get("q_roi") is not None
                   and c.get("q_roi") <= 0.05 for c in formal_cells)
    maker_as_cut = False
    for lname in ("bid", "bid1c"):
        arm = maker_out.get("arms", {}).get(lname, {})
        eg = arm.get("edge_gated")
        if eg and eg.get("delta_as_vs_always") and maker_out.get("min_15_et_dates_met"):
            da = eg["delta_as_vs_always"]
            if da.get("ci_excl0") and da.get("p_cons") is not None and da.get("p_cons") <= 0.05:
                maker_as_cut = True
    maker_roi_pass = False
    for lname in ("bid", "bid1c"):
        arm = maker_out.get("arms", {}).get(lname, {}).get("always")
        if arm and maker_out.get("min_15_et_dates_met") and arm.get("roi_maker_fee", {}).get("ci_pos"):
            maker_roi_pass = True
    edge = bool(hist_primary_beats and f3_beats_mid and (roi_pass or maker_roi_pass)
                and f3_cov.get("coverage_gate_15dates_23klegs"))
    deployable = bool(hist_primary_beats and (f3_beats_mid or maker_as_cut)
                      and f3_cov.get("coverage_gate_15dates_23klegs"))
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    # optional-stopping utility check from simulation (methodological, not trading edge)
    pooled = sim_out.get("pooled", {})
    gate_null_ok = True
    null = pooled.get("null", {})
    cand_checks = {"KELLY_MIX_E20_LEG": 0.05, "KELLY_MIX_E50_LEG": 0.02,
                   "SLATE_FIXMIX_E20": 0.05, "SLATE_FIXMIX_E50": 0.02,
                   "WSR_AGRAPA_E20": 0.05, "WSR_AGRAPA_E50": 0.02}
    fam_checks = {"BONF_E200_KELLY_LEG": 0.05, "BONF_E200_FIXMIX": 0.05, "BONF_E200_WSR": 0.05,
                  "EBH_Q10_KELLY_LEG": 0.10, "EBH_Q10_FIXMIX": 0.10, "EBH_Q10_WSR": 0.10}
    for meth, bound in cand_checks.items():
        v = null.get(meth, {}).get("fpr_cand")
        if v is None or v > bound + 1e-9:
            gate_null_ok = False
    for meth, bound in fam_checks.items():
        v = null.get(meth, {}).get("fwer")
        if v is None or v > bound + 1e-9:
            gate_null_ok = False
    return {
        "verdict": verdict, "edge": edge, "deployable_fix": deployable,
        "hist_primary_beats_b1": hist_primary_beats, "hist_any_primary_beats_b1": hist_any_beats,
        "hist_secondary_fav_beats_b1": hist_secondary_beats,
        "f3_beats_kalshi_mid": f3_beats_mid, "f3_any_cell_beats_mid": f3_any_beats,
        "f3_taker_roi_pass": roi_pass, "maker_roi_pass_coverage15": maker_roi_pass,
        "maker_as_cut_pass_coverage15": maker_as_cut,
        "gate_simulation_null_control_pass": gate_null_ok,
        "hist_primary_cells": len(hist_primary), "f3_primary_cells": len(f3_primary),
        "dual_baseline_note": "Historical F1/F2 Kalshi mids are unavailable locally (quote_time_log starts 2026-12-03); F1/F2 are tested vs B1_market_close (real-vig fair) and F3 vs Kalshi mid. EDGE/DEPLOYABLE require both to pass (Blindspots Pass 178).",
    }


def run_frozen_verification(ev_frame):
    """Canonical frozen_evaluator + blind_recompute on F3 online-blend panel."""
    out = {"ran": False, "metrics": None, "blind": None}
    try:
        if not FROZEN_EVAL.exists() or not BLIND_RECOMP.exists() or ev_frame is None or len(ev_frame) == 0:
            return out
        WORK.mkdir(parents=True, exist_ok=True)
        pred_path = WORK / "fbq678_tmp_f3_preds.csv"
        eval_path = WORK / "fbq678_tmp_f3_eval.json"
        claim_path = WORK / "fbq678_tmp_f3_claim.json"
        d = pd.DataFrame({
            "outcome": ev_frame["hit"].to_numpy(int),
            "date": ev_frame["slate_date"].astype(str).to_numpy(),
            "p_market": np.clip(ev_frame["yes_mid"].to_numpy(float), 1e-6, 1 - 1e-6),
            "p_model": np.clip(ev_frame["p_blend"].to_numpy(float), 1e-6, 1 - 1e-6),
            "gid": ev_frame["game_key"].astype(str).to_numpy(),
            "fee_type": "taker",
        })
        d.to_csv(pred_path, index=False)
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pred_path),
               "--study-id", STUDY, "--variant-id", "F3_online_blend_vs_kalshi_mid",
               "--family", "FBQ678_F3_VERIFY", "--status", "discard", "--stake", "dollar",
               "--bootstrap", str(B_BOOT), "--no-log", "--out", str(eval_path)]
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if eval_path.exists():
            raw = json.loads(eval_path.read_text())
            met = raw.get("metrics", raw)
            out["ran"] = True
            out["metrics"] = met
            claim = {k: met.get(k) for k in ("n", "brier_market", "brier_model", "log_loss",
                                            "hit_rate", "roi_post_fee")
                     if met.get(k) is not None}
            claim_path.write_text(json.dumps(claim))
            cp2 = subprocess.run(
                [sys.executable, str(BLIND_RECOMP), "--preds", str(pred_path),
                 "--claimed", str(claim_path), "--tol", "0.01", "--stake", "dollar", "--json"],
                capture_output=True, text=True, timeout=600)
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
                            "stdout_tail": (cp2.stdout or "")[-800:],
                            "stderr_tail": (cp2.stderr or "")[-300:]}
        out["frozen_returncode"] = int(cp.returncode)
        if cp.stderr:
            out["frozen_stderr_tail"] = cp.stderr[-300:]
    except Exception as exc:
        out["error"] = str(exc)[:300]
    finally:
        for p in sorted(WORK.glob("fbq678_tmp_*")):
            try:
                p.unlink()
            except Exception:
                pass
        try:
            if WORK.exists() and not any(WORK.iterdir()):
                WORK.rmdir()
        except Exception:
            pass
    return out
# ===========================================================================
# Markdown report
# ===========================================================================
def render_markdown(result):
    L = []
    v = result["verdicts"]
    L.append("# FBQ-678 — Anytime-Valid E-Value & Betting-Martingale Sequential Gate\n")
    L.append(f"Generated (UTC): `{datetime.now(ZoneInfo('UTC')).strftime('%Y-%m-%dT%H:%M:%SZ')}`  ")
    L.append(f"Study: FBQ-678 | Verdict: **{v['verdict']}**  ")
    L.append(f"EDGE: **{str(v['edge']).lower()}** | DEPLOYABLE_FIX: **{str(v['deployable_fix']).lower()}**\n")
    L.append("## Executive summary\n")
    pooled = result["simulation"]["pooled"]
    L.append(f"- **Verdict: {v['verdict']}.** Strict dual-baseline gate (F1/F2 vs B1_market_close, F3 vs Kalshi mid) fails: "
             f"hist primary beats={v['hist_primary_beats_b1']} (cells={v['hist_primary_cells']}), "
             f"F3 beats Kalshi mid={v['f3_beats_kalshi_mid']} (cells={v['f3_primary_cells']}), "
             f"F3 taker ROI pass={v['f3_taker_roi_pass']}, maker AS-cut pass(coverage15)={v['maker_as_cut_pass_coverage15']}.")
    nullp = pooled["null"]
    L.append(f"- **Optional-stopping / gate benchmark (4 sports):** per-candidate Ville e-value thresholds (E>=20/50) and exact family controls "
             f"(Bonferroni E>=200, e-BH q=0.10) on Kelly-mixture LR e-values, fixed-lambda mixture, and WSR aGRAPA capital-process martingales. "
             f"Pooled null family FWER: KELLY_E20={fnum(nullp['KELLY_MIX_E20_LEG']['fwer'])} "
             f"KELLY_E50={fnum(nullp['KELLY_MIX_E50_LEG']['fwer'])} BONF_E200={fnum(nullp['BONF_E200_KELLY_LEG']['fwer'])} "
             f"EBH_Q10_KELLY={fnum(nullp['EBH_Q10_KELLY_LEG']['fwer'])} EBH_Q10_FIXMIX={fnum(nullp['EBH_Q10_FIXMIX']['fwer'])} "
             f"WSR_E20={fnum(nullp['WSR_AGRAPA_E20']['fwer'])} EBH_Q10_WSR={fnum(nullp['EBH_Q10_WSR']['fwer'])} "
             f"(per-candidate FPR KELLY_E20={fnum(nullp['KELLY_MIX_E20_LEG']['fpr_cand'])} WSR_E20={fnum(nullp['WSR_AGRAPA_E20']['fpr_cand'])}); "
             f"daily-peek p<0.05 leg FWER={fnum(nullp['DAILY_PEEK_P05_LEG']['fwer'])} slate={fnum(nullp['DAILY_PEEK_P05_SLATE']['fwer'])}; "
             f"gate null-control pass={v['gate_simulation_null_control_pass']}.")
    m5 = pooled["mixed"].get("0.05", {})
    L.append(f"- **+5% genuine net-edge mixed family (pi1=0.2, K=10, m=30 legs/slate):** "
             f"KELLY_MIX_E20 power={fnum(m5['KELLY_MIX_E20_LEG']['power'],3)} "
             f"meanFDP={fnum(m5['KELLY_MIX_E20_LEG']['mean_fdp'],4)} "
             f"TTD={fnum(m5['KELLY_MIX_E20_LEG']['ttd_mean_slates'],1)} slates; "
             f"WSR_AGRAPA_E20 power={fnum(m5['WSR_AGRAPA_E20']['power'],3)} "
             f"meanFDP={fnum(m5['WSR_AGRAPA_E20']['mean_fdp'],4)} "
             f"TTD={fnum(m5['WSR_AGRAPA_E20']['ttd_mean_slates'],1)}; "
             f"daily-peek leg FDP={fnum(m5['DAILY_PEEK_P05_LEG']['mean_fdp'],3)} "
             f"TTD={fnum(m5['DAILY_PEEK_P05_LEG']['ttd_mean_slates'],1)}.")
    cov = result["f3_coverage"]
    L.append(f"- **F3 Dec-2026 coverage:** {cov['yes_legs']:,} YES legs / {cov['yes_dates']} ET slate dates "
             f"({cov['date_min']}..{cov['date_max']}); all sides {cov['all_sides_rows']:,} legs; "
             f"gate(>=15 dates & >=23k legs)=**{cov['coverage_gate_15dates_23klegs']}**; "
             f"ET recompute agreement {fnum(cov['et_slate_agree_rate'],4)}; sports present={cov['sports_with_settled_results']} "
             f"(NFL absent from settled results.jsonl). Hist translated_main_fair rows used=0 (available {result['hist_audit']['translated_main_fair_rows_available']:,}).")
    fz = result.get("frozen_verification", {})
    if fz.get("ran"):
        fm = fz.get("metrics", {})
        bl = fz.get("blind", {})
        L.append(f"- **Verification:** frozen_evaluator n={fm.get('n')} brier_market={fnum(fm.get('brier_market'),6)} "
                 f"brier_model={fnum(fm.get('brier_model'),6)} brier_skill_vs_market={fnum(fm.get('brier_skill_vs_market'),6)}; "
                 f"blind_recompute result={bl.get('result')} promotion_edge={bl.get('promotion_edge')} "
                 f"reproduction_ok={bl.get('reproduction_ok')}.")
    L.append("\n## Data and coverage\n")
    L.append("| Panel | Rows | ET dates | Source / guardrail |\n|---|---:|---:|---|")
    L.append(f"| F1/F2 real-vig YES legs | {result['hist_audit']['realvig_yes_rows']:,} | "
             f"{len(result['hist_audit']['by_sport_season'])} sport-seasons | consensus_main/book_contract/book_game_contract; translated_main_fair used=0 |")
    L.append(f"| F3 Dec-2026 YES real Kalshi legs | {cov['yes_legs']:,} | {cov['yes_dates']} | quote_time_log + results.jsonl; spread<=0.05; exact ceil fees; ET slate_date; Nov28-29 excluded |")
    L.append(f"| F3 Dec-2026 all sides | {cov['all_sides_rows']:,} | {cov['all_sides_dates']} | real Kalshi asks; DNP/scalar excluded |")
    sh = result["shadow_audit"]
    L.append(f"| shadow_sim maker diagnostic | {sh['rows']:,} | {sh['et_dates']} | fbq404_work/shadow_sim.parquet; <15 ET dates => diagnostic only |\n")
    L.append(f"- Hist by sport-season: `{result['hist_audit']['by_sport_season']}`; gid overlaps F1={result['hist_audit'].get('gid_overlap_F1')} F2={result['hist_audit'].get('gid_overlap_F2')}; sources={result['hist_audit']['sources_used']}.")
    L.append(f"- F3 by sport (all sides): `{cov['by_sport']}`; YES by sport: `{cov['by_sport_yes']}`; series: `{cov['by_series']}`.")
    L.append(f"- F3 candidate eval (causal online blend): rows={result['f3_eval_audit']['eval_rows']:,}, "
             f"dates={result['f3_eval_audit']['eval_dates']}, warmup dates={result['f3_eval_audit']['warmup_dates']}; "
             f"by sport={result['f3_eval_audit']['by_sport_eval']}.")
    L.append("\n## Method\n")
    L.append("- **Kelly-optimal e-values (Grunwald safe test):** per leg with known null breakeven probability m=p_eff (real ask + exact ceil fee), "
             "LR against fixed alternatives q=m*(1+edge), edge grid {+3%,+4%,+5%,+6%,+8%}; mixture E_t=mean_j prod LR_{j,i} is a "
             "nonnegative martingale under H0 calibration/independence. Ville: P(sup E>=20)<=0.05 anytime.")
    L.append("- **Betting capital-process martingale (Waudby-Smith & Ramdas):** cluster-safe ET-slate aggregation X_t = sum(cost_i x_i)/sum(cost_i), x_i=y_i/p_eff_i-1 >= -1; "
             "predictable aGRAPA lambda_t=clip(mean_hat/var_hat,0.02,0.75) from past slates only; W_t=prod(1+lambda_t X_t) is a nonnegative supermartingale under H0 "
             "for arbitrary within-slate/game dependence; fixed-lambda Kelly mixture over [0.05..0.90] also reported.")
    L.append("- **Family control:** per-candidate Ville thresholds E>=20 (alpha=0.05) and E>=50 (alpha=0.02); exact family-wise Bonferroni threshold E>=K/alpha=200 (K=10, alpha=0.05) "
             "for the Kelly-mixture and WSR e-processes; e-BH at q=0.10 across K=10 candidates each slate on Kelly-mixture, fixed-mixture and WSR e-values (exact FDR control under arbitrary dependence at each slate; "
             "reported empirically under repeated peeking); min 15 ET slates before promotion. Candidate-level E>=20 alone is not family-wise: its per-candidate FPR is bounded by 0.05 while the family union bound is up to K/20.")
    L.append("- **Comparators:** naive daily-peeking one-sided p<0.05 (leg z-test and ET-slate cluster t-test) and single-look p<0.05 at horizon 60; "
             "demonstrates optional-stopping false positives.")
    L.append("- **Simulation substrate:** per-sport real p_eff/ask/cost templates (NBA/NCAAB/NHL from F3 real Kalshi asks, both sides, p_eff<=0.86; "
             "NFL from F2 real-vig YES-side book asks with exact Kalshi taker fee formula because F3 has no settled NFL results), game-cluster stress rho=0.10 on NBA template; "
             "K=10 family with pi1=0 (null) and pi1=0.2 (2 true candidates) injected multiplicative net edge (expected net ROI = edge) on 0%, +3%, +4%, +5%, +6%, +8%.")
    L.append("- **F1/F2 model arms:** strictly causal features (fs_parlay_legs prior-only f_* plus t2735u creative interactions; f_route/f_p_model/f_p_market excluded); "
             "exact discrete FFT PMF candidate per sport (inverse-characteristic NB/Normal for NBA/NFL/NHL; FFT convolution of causal rolling team-score PMFs for NCAAB totals/spreads/moneyline); "
             "main arm = logistic model with B1_market_close logit offset + logit(FFT PMF) + causal features, L2 tuned on internal chronological validation slice only.")
    L.append("- **F3 candidate:** causal expanding ET-date logistic recalibration of production model_p around Kalshi mid (fit on strictly prior dates only; first 3 dates warmup). "
             "Benchmark = Kalshi mid. Real-ask taker ROI uses exact ceil fees, spread<=0.05, DNP/scalar excluded. No combo/RFQ claims (single-leg study; nth-root smearing banned).")
    L.append("\n## Results — simulation: null false-discovery control (pooled across 4 sports)\n")
    L.append("| Method | Null FWER | Per-candidate FPR |\n|---|---:|---:|")
    for meth in SIM_METHODS:
        a = pooled["null"][meth]
        L.append(f"| {meth} | {100*a['fwer']:.2f}% | {100*a['fpr_cand']:.3f}% |")
    L.append("\n## Results — simulation: mixed family (pi1=0.2, K=10) pooled across 4 sports\n")
    L.append("| Edge | Method | Power | Mean FDP | Flag FDR | Mean TTD (slates) |\n|---|---|---:|---:|---:|---:|")
    for e in SIM_EDGES:
        es = str(e)
        for meth in SIM_METHODS:
            a = pooled["mixed"][es][meth]
            L.append(f"| {int(round(e*100))}% | {meth} | {100*a['power']:.1f}% | {100*a['mean_fdp']:.2f}% | "
                     f"{100*a['flag_fdr']:.2f}% | {fnum(a['ttd_mean_slates'],1)} |")
    L.append("\n### Per-sport mixed-family summary (+5% edge)\n")
    L.append("| Sport | Template | KELLY E20 power/FDP/TTD | WSR E20 power/FDP/TTD | daily-peek leg FDP/TTD |\n|---|---|---|---|---|")
    for sp, r in result["simulation"]["per_sport"].items():
        a = r["mixed"]["0.05"]
        L.append(f"| {sp} | {r.get('template_source','')[:80]} | "
                 f"{100*a['KELLY_MIX_E20_LEG']['power']:.1f}%/{100*a['KELLY_MIX_E20_LEG']['mean_fdp']:.2f}%/{fnum(a['KELLY_MIX_E20_LEG']['ttd_mean_slates'],1)} | "
                 f"{100*a['WSR_AGRAPA_E20']['power']:.1f}%/{100*a['WSR_AGRAPA_E20']['mean_fdp']:.2f}%/{fnum(a['WSR_AGRAPA_E20']['ttd_mean_slates'],1)} | "
                 f"{100*a['DAILY_PEEK_P05_LEG']['mean_fdp']:.2f}%/{fnum(a['DAILY_PEEK_P05_LEG']['ttd_mean_slates'],1)} |")
    st = result["simulation"].get("stress")
    if st:
        L.append(f"\n### Cluster stress (NBA template, rho_game=0.10, reps={st['reps']})\n")
        L.append("| Method | Null FWER (rho=0.10) | +5% mixed FDP | +5% power |\n|---|---:|---:|---:|")
        for meth in SIM_METHODS:
            a0 = st["null"][meth]
            a5 = st["mixed"].get("0.05", {}).get(meth, {})
            mfd = a5.get("mean_fdp"); pwr = a5.get("power")
            mfd_s = f"{100*mfd:.2f}%" if mfd is not None else "None"
            pwr_s = f"{100*pwr:.1f}%" if pwr is not None else "None"
            L.append(f"| {meth} | {100*a0['fwer']:.2f}% | {mfd_s} | {pwr_s} |")
    L.append("\n## Results — F1/F2 walk-forward OOS vs B1_market_close (real-vig fair)\n")
    L.append("| Cell | n | Brier base | Brier model | dBrier | gid CI dBrier | q_Brier | dLL | q_LL | beats |\n|---|---:|---:|---:|---:|---|---:|---:|---:|---|")
    for c in result["formal_cells"]:
        if c.get("family") != "F1F2" or not c.get("boot"):
            continue
        b = c["boot"]
        beats = bool(b["ci_excl0"]["d_brier"] and b["ci_excl0"]["d_ll"]
                     and c.get("q_brier") is not None and c["q_brier"] <= 0.05
                     and c.get("q_ll") is not None and c["q_ll"] <= 0.05)
        L.append(f"| {c['cell']} | {c['n']:,} | {c['baseline']['brier']:.5f} | {c['model']['brier']:.5f} | "
                 f"{b['d_brier']:+.5f} | {fmt_ci(b['ci_gid']['d_brier'])} | {fnum(c.get('q_brier'),4)} | "
                 f"{b['d_ll']:+.5f} | {fnum(c.get('q_ll'),4)} | {beats} |")
    if result["hist_wf"].get("skipped"):
        L.append(f"\n- Skipped cells: `{result['hist_wf']['skipped']}`.")
    L.append("\n## Results — F3 Dec-2026 causal online blend vs Kalshi mid\n")
    L.append("| Cell | n | Brier mid | Brier model | dBrier | gid CI dBrier | q_Brier | dLL | q_LL | beats |\n|---|---:|---:|---:|---:|---|---:|---:|---:|---|")
    for c in result["formal_cells"]:
        if c.get("family") != "F3" or not c.get("boot"):
            continue
        b = c["boot"]
        beats = bool(b["ci_excl0"]["d_brier"] and b["ci_excl0"]["d_ll"]
                     and c.get("q_brier") is not None and c["q_brier"] <= 0.05
                     and c.get("q_ll") is not None and c["q_ll"] <= 0.05)
        L.append(f"| {c['cell']} | {c['n']:,} | {c['baseline']['brier']:.5f} | {c['model']['brier']:.5f} | "
                 f"{b['d_brier']:+.5f} | {fmt_ci(b['ci_gid']['d_brier'])} | {fnum(c.get('q_brier'),4)} | "
                 f"{b['d_ll']:+.5f} | {fnum(c.get('q_ll'),4)} | {beats} |")
    L.append("\n### F3 real-ask taker ROI arms (exact ceil fees, flat $1, DNP excluded)\n")
    ed = result["f3_roi"]["edge_diag"]
    L.append(f"- Edge diagnostic over {ed['n_ticker_sides']:,} ticker-sides: max best edge={fnum(ed['max_best_edge'],4)}, "
             f"mean={fnum(ed['mean_best_edge'],4)}, n(edge>0)={ed['n_edge_gt_0']}, n(> -1c)={ed['n_edge_gt_minus1c']}, "
             f"n(> -2c)={ed['n_edge_gt_minus2c']}.")
    L.append("| Arm | n | ROI | CI gid | CI date | p_cons | q |\n|---|---:|---:|---|---|---:|---:|")
    for nm, a in result["f3_roi"]["arms"].items():
        if a.get("insufficient"):
            L.append(f"| {nm} | {a.get('n')} | insufficient | - | - | - | - |")
            continue
        L.append(f"| {nm} | {a['n']:,} | {fnum(a.get('roi'))} | {fmt_ci(a.get('ci_gid'))} | "
                 f"{fmt_ci(a.get('ci_date'))} | {fnum(a.get('p_cons'),4)} | {fnum(a.get('q'),4)} |")
    L.append("\n### Gate replay — F3 favored one-side real-ask streams\n")
    L.append("| Stream | n | dates | ROI | max E (WSR) | max E (Kelly leg) | max E (fixmix) | promo E20 |\n|---|---:|---:|---:|---:|---:|---:|---|")
    for r in result["f3_gate"]["cells"]:
        L.append(f"| {r['label']} | {r['n']:,} | {r['n_dates']} | {fnum(r['roi'].get('roi'))} | "
                 f"{fnum(r['max_E_wsr'],3)} | {fnum(r['max_E_kelly_leg'],3)} | {fnum(r['max_E_fixmix'],3)} | "
                 f"{r.get('promote_wsr_E20')} |")
    ebh = result["f3_gate"].get("ebh", {})
    L.append(f"- F3 e-BH across {ebh.get('K_cells')} favored-side cells (q=0.10): rejected={ebh.get('rejected')}; max E by cell={ebh.get('max_E_by_cell')}.")
    L.append("\n### Gate replay — F1/F2 real-vig favored-side streams (proxy book asks; not executable)\n")
    L.append("| Stream | n | dates | ROI | max E (WSR) | max E (Kelly leg) | max E (fixmix) | promo E20 |\n|---|---:|---:|---:|---:|---:|---:|---|")
    for r in result["hist_replay"]["cells"]:
        L.append(f"| {r['label']} | {r['n']:,} | {r['n_dates']} | {fnum(r['roi'].get('roi'))} | "
                 f"{fnum(r['max_E_wsr'],3)} | {fnum(r['max_E_kelly_leg'],3)} | {fnum(r['max_E_fixmix'],3)} | "
                 f"{r.get('promote_wsr_E20')} |")
    L.append("\n## Results — fill-conditional maker simulation (shadow_sim; 10 ET dates < 15 → diagnostic only)\n")
    mk = result["maker"]
    L.append(f"- Rows={mk['rows']:,}, ET dates={mk['et_dates']} ({mk['date_min']}..{mk['date_max']}), p_cand coverage={fnum(mk['p_cand_coverage'],3)}, "
             f"15-date coverage met={mk['min_15_et_dates_met']}.")
    L.append("| Limit | Arm | fills | mean L | E[y|fill] | AS | AS CI gid | ROI (maker fee) | ROI CI gid |\n|---|---|---:|---:|---:|---:|---|---:|---|")
    for lname in ("bid", "bid1c"):
        arm = mk["arms"].get(lname, {})
        for an in ("always", "edge_gated", "eprocess_gated"):
            a = arm.get(an, {})
            if not a or a.get("insufficient"):
                L.append(f"| {lname} | {an} | {a.get('n_fill') if a else 0} | - | - | - | - | - | - |")
                continue
            if "as_boot" in a:
                asb = a["as_boot"]
                as_val = a.get("adverse_sel", asb.get("adverse_sel"))
                as_ci = asb.get("ci_gid")
            else:
                as_val = a.get("adverse_sel")
                as_ci = None
            roi = a.get("roi_maker_fee", {})
            L.append(f"| {lname} | {an} | {a.get('n_fill'):,} | {fnum(a.get('mean_L'))} | {fnum(a.get('Ey_fill'))} | "
                     f"{fnum(as_val)} | {fmt_ci(as_ci)} | {fnum(roi.get('roi'))} | {fmt_ci(roi.get('ci_gid'))} |")
    L.append("\n## Multiplicity\n")
    mu = result["multiplicity"]
    L.append(f"- Formal tests registered: {mu['n_tests']} (F1/F2 Brier+LL, F3 Brier+LL, F3 ROI, maker diagnostic); "
             f"BH q<=0.05: {mu['n_bh_le_005']}; Holm p<=0.05: {mu['n_holm_le_005']}.")
    top = sorted(zip(mu["tests"], mu["pvals"], mu["qvals"], mu["holm"]), key=lambda z: z[1])[:12]
    L.append("\n| Test | p (one-sided) | q BH | p Holm |\n|---|---:|---:|---:|")
    for nm, pv, qv, hv in top:
        L.append(f"| {nm} | {fnum(pv,4)} | {fnum(qv,4)} | {fnum(hv,4)} |")
    L.append("\n## Limitations and guardrails\n")
    L.append("- Historical F1/F2 Kalshi mids do not exist locally (quote_time_log starts 2026-12-03); F1/F2 are tested vs B1_market_close only and F3 vs Kalshi mid. "
             "The strict EDGE gate requires both; no EDGE/DEPLOYABLE claim is made. NCAAB F1 is structurally unavailable (no 2023-24 book_game_contract rows); F1 NCAAB skipped. "
             "F3 has no NFL settled results (sports present: NBA/NCAAB/NHL); NFL simulation template uses F2 real-vig book asks and is labeled proxy.")
    L.append("- Zero translated_main_fair rows used; fee schedule is exact ceil taker fee on F3 real asks; DNP/scalar excluded; ET slate_date recomputed from UTC game_start_utc "
             "(agreement 1.0); Nov 28-29 excluded; no SQLite opened (maker sim uses derived shadow_sim.parquet; raw shadow_quotes.db not present); no live wiring/API/secrets/bets/git push; temp prediction dumps deleted.")
    L.append("- No nth-root multi-leg RFQ smearing or naive independent pA*pB combo claims are made (single-leg study).")
    L.append("\n## Artifacts\n")
    L.append(f"- `research/freebuff_runs/{STEM}.py`\n- `research/freebuff_runs/{STEM}.json`\n- `research/freebuff_runs/{STEM}.md`\n- `research/freebuff_runs/MASTER_FINDINGS.md` (5-line verified summary appended)\n")
    return "\n".join(L) + "\n"


def append_master(result):
    txt = MASTER.read_text(errors="ignore") if MASTER.exists() else ""
    if "FBQ-678" in txt:
        return False
    v = result["verdicts"]
    cov = result["f3_coverage"]
    mu = result["multiplicity"]
    pooled = result["simulation"]["pooled"]
    fz = result.get("frozen_verification", {})
    bl = fz.get("blind", {}) if isinstance(fz, dict) else {}
    fm = fz.get("metrics", {}) if isinstance(fz, dict) and fz.get("ran") else {}
    m5 = pooled["mixed"].get("0.05", {})
    lines = [
        f"1. **Verdict: {v['verdict']}** (EDGE={v['edge']}, DEPLOYABLE_FIX={v['deployable_fix']}); hist primary beats B1_market_close={v['hist_primary_beats_b1']} ({v['hist_primary_cells']} cells), F3 beats Kalshi mid={v['f3_beats_kalshi_mid']} ({v['f3_primary_cells']} cells), F3 taker ROI pass={v['f3_taker_roi_pass']}, maker AS-cut pass={v['maker_as_cut_pass_coverage15']}.",
        f"2. **E-value/martingale gate simulation (4 sports):** pooled null FWER KELLY_MIX_E20={fnum(pooled['null']['KELLY_MIX_E20_LEG']['fwer'])} WSR_AGRAPA_E20={fnum(pooled['null']['WSR_AGRAPA_E20']['fwer'])} EBH_Q10={fnum(pooled['null']['EBH_Q10_WSR']['fwer'])} vs daily-peek p<0.05 leg={fnum(pooled['null']['DAILY_PEEK_P05_LEG']['fwer'])} slate={fnum(pooled['null']['DAILY_PEEK_P05_SLATE']['fwer'])}; +5% mixed power/FDP/TTD KELLY E20={fnum(m5['KELLY_MIX_E20_LEG']['power'],3)}/{fnum(m5['KELLY_MIX_E20_LEG']['mean_fdp'],4)}/{fnum(m5['KELLY_MIX_E20_LEG']['ttd_mean_slates'],1)} slates, WSR E20={fnum(m5['WSR_AGRAPA_E20']['power'],3)}/{fnum(m5['WSR_AGRAPA_E20']['mean_fdp'],4)}/{fnum(m5['WSR_AGRAPA_E20']['ttd_mean_slates'],1)}; edges +3%..+8% benchmarked.",
        f"3. **F1/F2 OOS & features:** real-vig YES rows={result['hist_audit']['realvig_yes_rows']:,} (translated_main_fair used=0), zero gid overlap; causal t2735u creative features + exact discrete FFT PMFs (NBA/NFL/NHL inverse-characteristic NB/Normal; NCAAB team-score FFT convolution) WF-tested; formal tests={mu['n_tests']}, BH<=0.05={mu['n_bh_le_005']}, Holm<=0.05={mu['n_holm_le_005']}.",
        f"4. **F3 Dec-2026 real Kalshi:** YES legs={cov['yes_legs']:,}/{cov['yes_dates']} ET dates (all sides {cov['all_sides_rows']:,}/{cov['all_sides_dates']}), gate={cov['coverage_gate_15dates_23klegs']}, ET recompute agree={fnum(cov['et_slate_agree_rate'],4)}, sports={cov['sports_with_settled_results']} (NFL absent); edge>0 take trades={result['f3_roi']['edge_diag']['n_edge_gt_0']}; favored one-side ROI={fnum(result['f3_roi']['arms'].get('FAVORED_ONE_SIDE',{}).get('roi'))}; maker shadow_sim {result['maker']['et_dates']} dates (<15 diagnostic); frozen_evaluator n={fm.get('n')} brier_skill_vs_market={fnum(fm.get('brier_skill_vs_market'),6)} blind={bl.get('result')}.",
        f"5. **Artifacts/guardrails:** `research/freebuff_runs/{STEM}.py`, `.json`, `.md`; read-only parquet/jsonl/quote logs only; zero SQLite opened; zero live wiring/API/secrets/bets/git commit/push; temp preds deleted.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n## FBQ-678 verified summary (2026-12-26)\n" + "\n".join(lines) + "\n")
    return True


def main():
    hist, hist_audit = load_hist()
    hist_fav = load_hist_favored()
    f3_yes, f3_both, f3_cov = build_f3_panel()
    shadow, shadow_audit = load_shadow_sim()
    formal_cells = []
    hist_wf = run_hist_wf(hist, formal_cells)
    hist_replay = run_hist_gate_replay(hist_fav)
    f3_eval = run_f3_eval(f3_yes, formal_cells)
    f3_roi = run_f3_roi(f3_both, f3_eval["frame"], formal_cells)
    f3_gate = run_f3_gate_replay(f3_both)
    maker = run_maker_arm(shadow, f3_both, formal_cells)
    sim = run_simulation(hist, f3_both)
    mult = apply_multiplicity(formal_cells)
    for c in formal_cells:
        if c.get("family") == "F3_ROI" and c.get("q_roi") is not None:
            nm = c["cell"].replace("F3_ROI_", "")
            if nm in f3_roi.get("arms", {}):
                f3_roi["arms"][nm]["q"] = c.get("q_roi")
                f3_roi["arms"][nm]["ci_pos"] = c.get("ci_pos")
    verdicts = compute_verdict(formal_cells, f3_cov, maker, sim)
    frozen = run_frozen_verification(f3_eval["frame"])
    result = {
        "study": STUDY, "verdict": verdicts["verdict"], "edge": verdicts["edge"],
        "deployable_fix": verdicts["deployable_fix"], "verdicts": verdicts,
        "hist_audit": hist_audit, "f3_coverage": f3_cov, "shadow_audit": shadow_audit,
        "hist_wf": hist_wf, "hist_replay": hist_replay,
        "f3_eval_audit": f3_eval["online_blend"], "f3_cells": f3_eval["cells"],
        "f3_roi": f3_roi, "f3_gate": f3_gate, "maker": maker,
        "simulation": sim, "formal_cells": formal_cells, "multiplicity": mult,
        "frozen_verification": frozen,
        "params": {"seed": SEED, "B_boot": B_BOOT, "taker_rate": TAKER_RATE,
                   "spread_max": SPREAD_MAX, "e_thresh_05": E_THRESH_05, "e_thresh_02": E_THRESH_02,
                   "min_slates_gate": MIN_SLATES_GATE, "smoke": SMOKE},
    }
    md = render_markdown(result)
    OUT_MD.write_text(md)
    # compact JSON (avoid ndarray etc.)
    try:
        OUT_JSON.write_text(json.dumps(clean(result), indent=1, default=str)[:50_000_000])
    except Exception as exc:
        log(f"JSON dump issue: {exc}")
        OUT_JSON.write_text(json.dumps(clean(result), default=str)[:50_000_000])
    appended = append_master(result)
    log(f"done verdict={verdicts['verdict']} edge={verdicts['edge']} deployable={verdicts['deployable_fix']} master_appended={appended}")
    print(json.dumps({"verdict": verdicts["verdict"], "edge": verdicts["edge"],
                      "deployable": verdicts["deployable_fix"],
                      "hist_beats": verdicts["hist_primary_beats_b1"],
                      "f3_beats": verdicts["f3_beats_kalshi_mid"],
                      "f3_roi_pass": verdicts["f3_taker_roi_pass"],
                      "f3_yes_legs": f3_cov["yes_legs"], "f3_dates": f3_cov["yes_dates"],
                      "f3_mean_reward": None,
                      "null_fwer_kelly": sim["pooled"]["null"]["KELLY_MIX_E20_LEG"]["fwer"],
                      "null_fwer_wsr": sim["pooled"]["null"]["WSR_AGRAPA_E20"]["fwer"],
                      "null_fwer_peek": sim["pooled"]["null"]["DAILY_PEEK_P05_LEG"]["fwer"],
                      "multiplicity_tests": mult["n_tests"]}, default=str))


if __name__ == "__main__":
    main()







