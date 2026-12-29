#!/usr/bin/env python3
"""FBQ-538: NCAAB Hidden Locks (35-65c): Tempo-Mismatch x Full-Court Turnover-Press
Rate -> Underdog Alt-Spread & Alt-Total Mispricing.

Research only. Zero live wiring; no bets/APIs/secrets; read-only inputs only.
All new files stay under research/freebuff_runs/. Heavy compute is local
Python + NumPy/SciPy + DuckDB; only compact summaries are printed.

Hypothesis
----------
Slow-tempo teams facing high-turnover full-court press opponents produce skewed
blowout/scoring variance regimes that constant-sigma NCAAB alt ladders misprice.
Engineer causal tempo-clash and turnover-press indices (strictly earlier ET-date
team-box priors) and test them head-to-head against B1_market_close / real
Kalshi asks on F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26) and
the full 15+ ET slate_date Dec-2026 F3 real-ask panel
(KXNCAAMBTOTAL + KXNCAAMBSPREAD, 35-65c rungs).

CoS-064 guardrails
------------------
G1: translated_main_fair (fair == ask) zero-vig synthetic rows NEVER used for
    ROI/EDGE claims. NCAAB historical real-vig source audited separately
    (book_game_contract has ask > fair; zero translated/consensus synthetic
    NCAAB rows). F3 ROI uses real Kalshi asks only (spread <= 0.05, exact ceil
    taker fee 0.07, DNP/void excluded).
G2: ET slate_date joins from game_start_utc -> America/New_York (never UTC
    [:10] on box/quote timestamps); full Dec-2026 quote_time_log + results.jsonl
    coverage gate (15+ ET dates, 23k+ legs); Nov 28-29 excluded.
G3: Any maker-ROI claim runs maker_fill_simulator.py fill-conditional
    simulation on fbq404_work/shadow_sim.parquet (raw shadow_quotes.db not
    touched) with strict min ask <= L at bid and bid+1c.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import time
from difflib import SequenceMatcher

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import digamma, gammaln
from scipy.stats import t as tdist

T0 = time.time()
STUDY = "FBQ-538"
STEM = "fbq538_ncaab_conference_tempo_turnover_press_35_65c_locks"
VARIANT = "TEMPO_PRESS_BOTH"
FAMILY = "NCAAB_HIDDEN_TEMPO_TURNOVER_PRESS_35_65C"
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
CBB_DIR = os.path.join(ROOT, "data/cbb")
QUOTE_LOG = os.path.join(ROOT, "research/model_continuous/quote_time_log/log")
RESULTS = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
LEGS_PATH = os.path.join(HERE, "fs_parlay_legs.parquet")
SHADOW_SIM = os.path.join(HERE, "fbq404_work/shadow_sim.parquet")
MAKER_SIM = os.path.join(HERE, "maker_fill_simulator.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
VERIFY_TOOL = os.path.join(HERE, "verify_study_evidence.py")
MASTER_MD = os.path.join(HERE, "MASTER_FINDINGS.md")
M469 = os.path.join(HERE, "fbq469_strat_fbq457_ncaab_sequential_rollover_sizing.py")
OUT_JSON = os.path.join(HERE, f"{STEM}.json")
OUT_MD = os.path.join(HERE, f"{STEM}.md")

SEED = 5382026
B_BOOT = 2000
TAKER_RATE = 0.07
MAKER_RATE = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 20
MIN_ROI_N = 20
NOV_EXCL = {"2026-11-28", "2026-11-29"}
MARKETS = [("total", "y_tot"), ("spread", "y_mar")]
F3_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD"]
BANDS = [("35_65", 0.35, 0.65)]
TRIGGERS = ["slow_x_press", "tempo_press_hi", "tempo_clash_hi", "press_hi", "slow_only"]
SIDES = ["yes", "no"]
PRIMARY_SPEC = "TEMPO_PRESS_BOTH"

DELTA_GRID = {
    "total": np.array([d for d in np.arange(-20.0, 20.01, 2.0) if abs(d) > 0.5]),
    "spread": np.array([d for d in np.arange(-16.0, 16.01, 2.0) if abs(d) > 0.5]),
}

CREATIVE_SINGLE = [
    "pace_x_press_vol", "press_steal_match", "press_top_match", "press_fb_match",
    "tov_pressure_x_slowpace", "press_x_close", "press_x_abs_spread",
    "press_x_total_vs_form", "slow_press_x_abs_spread", "press_x_ot_rate",
    "press_x_mismatch", "tov_pressure_x_mismatch", "slow_press_x_market",
    "pace_mismatch_x_press", "press_paint_match", "tempo_press_vol",
    "press_diff_x_abs_spread", "slow_press_signed_x_close", "slow_press_idx",
    "press_exposure", "slow_opp_press", "slow_pace",
]


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    return o


def taker_fee_ceil(price, rate=TAKER_RATE):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def _cluster_codes(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return codes.astype(int), len(uniq)


def _ci95(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return [None, None]
    return [float(np.nanpercentile(d, 2.5)), float(np.nanpercentile(d, 97.5))]


def bh_adjust(pvals):
    p = np.asarray([np.nan if x is None else float(x) for x in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv, kind="mergesort")
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    res = np.empty(m)
    res[order] = q
    out[ok] = res
    return out


def holm_adjust(pvals):
    p = np.asarray([np.nan if x is None else float(x) for x in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv, kind="mergesort")
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    res = np.empty(m)
    res[order] = adj
    out[ok] = res
    return out


def us_odds_to_p(odds):
    odds = np.asarray(odds, float)
    odds = np.where((~np.isfinite(odds)) | (odds == 0) | (odds == -100) | (odds == 100), -110.0, odds)
    imp = np.where(odds < 0, -odds / (-odds + 100.0), 100.0 / (odds + 100.0))
    imp = np.where(np.isfinite(imp), imp, 0.5)
    return np.clip(imp, 1e-6, 1.0)


def devig_pair(odds_a, odds_b):
    pa = us_odds_to_p(odds_a)
    pb = us_odds_to_p(odds_b)
    p = pa / (pa + pb)
    return np.clip(np.where(np.isfinite(p), p, 0.5), 0.01, 0.99)


def boot_two_metrics(y, p_mod, p_mkt, gid, date, seed=0, B=B_BOOT):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    pk = np.clip(np.asarray(p_mkt, float), 1e-6, 1 - 1e-6)
    br_m = (pm - y) ** 2
    br_k = (pk - y) ** 2
    ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    ll_k = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
    d_br = br_m - br_k
    d_ll = ll_m - ll_k
    out = {
        "n": int(len(y)), "hit_rate": float(np.mean(y)) if len(y) else None,
        "mean_model": float(np.mean(pm)) if len(y) else None,
        "mean_market": float(np.mean(pk)) if len(y) else None,
        "brier_model": float(np.mean(br_m)) if len(y) else None,
        "brier_market": float(np.mean(br_k)) if len(y) else None,
        "d_brier": float(np.mean(d_br)) if len(y) else None,
        "logloss_model": float(np.mean(ll_m)) if len(y) else None,
        "logloss_market": float(np.mean(ll_k)) if len(y) else None,
        "d_ll": float(np.mean(d_ll)) if len(y) else None,
    }
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        out[f"n_clusters_{tag}"] = int(C)
        if C < 2 or len(y) == 0:
            out[f"ci_{tag}"] = {"d_brier": [None, None], "d_ll": [None, None]}
            out[f"p_{tag}"] = {"d_brier": None, "d_ll": None}
            continue
        sums_br = np.bincount(codes, weights=d_br, minlength=C)
        sums_ll = np.bincount(codes, weights=d_ll, minlength=C)
        cnts = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + (11 if tag == "gid" else 23))
        idx = rng.integers(0, C, size=(B, C))
        cb = cnts[idx].sum(axis=1)
        bb = sums_br[idx].sum(axis=1) / np.maximum(cb, 1)
        bl = sums_ll[idx].sum(axis=1) / np.maximum(cb, 1)
        out[f"ci_{tag}"] = {"d_brier": _ci95(bb), "d_ll": _ci95(bl)}
        out[f"p_{tag}"] = {
            "d_brier": float((np.sum(bb >= 0.0) + 1.0) / (B + 1.0)),
            "d_ll": float((np.sum(bl >= 0.0) + 1.0) / (B + 1.0)),
        }
    out["p_cons"] = {
        "d_brier": float(max(out["p_gid"]["d_brier"] or 0.0, out["p_date"]["d_brier"] or 0.0)),
        "d_ll": float(max(out["p_gid"]["d_ll"] or 0.0, out["p_date"]["d_ll"] or 0.0)),
    }
    return out


def boot_roi(profit, capital, gid, date, seed=0, B=B_BOOT):
    profit = np.asarray(profit, float)
    capital = np.asarray(capital, float)
    ok = np.isfinite(profit) & np.isfinite(capital)
    profit, capital = profit[ok], capital[ok]
    gid = np.asarray(gid)[ok]
    date = np.asarray(date)[ok]
    out = {
        "n": int(len(profit)),
        "cost_sum": float(np.sum(capital)) if len(profit) else None,
        "profit_sum": float(np.sum(profit)) if len(profit) else None,
        "roi": float(np.sum(profit) / np.sum(capital)) if len(profit) and np.sum(capital) > 0 else None,
    }
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        out[f"n_clusters_{tag}"] = int(C)
        if C < 2 or len(profit) == 0:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_le0_{tag}"] = None
            continue
        sp = np.bincount(codes, weights=profit, minlength=C)
        sc = np.bincount(codes, weights=capital, minlength=C)
        rng = np.random.default_rng(seed + (31 if tag == "gid" else 37))
        idx = rng.integers(0, C, size=(B, C))
        pb = sp[idx].sum(axis=1)
        cb = sc[idx].sum(axis=1)
        rb = np.where(cb > 0, pb / np.maximum(cb, 1e-12), np.nan)
        out[f"ci_{tag}"] = _ci95(rb)
        out[f"p_le0_{tag}"] = float((np.sum(rb <= 0.0) + 1.0) / (B + 1.0))
    vals = [x for x in [out.get("p_le0_gid"), out.get("p_le0_date")] if x is not None]
    out["p_le0_cons"] = float(max(vals)) if vals else None
    return out


def boot_diff_means(y, flag, gid, date, seed=0, B=B_BOOT):
    y = np.asarray(y, float)
    f = np.asarray(flag, float)
    ok = np.isfinite(y) & np.isfinite(f)
    y, f = y[ok], f[ok]
    gid = np.asarray(gid)[ok]
    date = np.asarray(date)[ok]
    hi = f > 0.5
    lo = ~hi
    out = {"n": int(len(y)), "n_high": int(hi.sum()), "n_low": int(lo.sum()),
           "mean_high": float(np.mean(y[hi])) if hi.any() else None,
           "mean_low": float(np.mean(y[lo])) if lo.any() else None,
           "delta": float(np.mean(y[hi]) - np.mean(y[lo])) if hi.any() and lo.any() else None}
    if not hi.any() or not lo.any():
        for tag in ["gid", "date"]:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = 1.0
            out[f"n_clusters_{tag}"] = 0
        out["p_cons"] = 1.0
        return out
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        out[f"n_clusters_{tag}"] = int(C)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        sh = np.bincount(codes, weights=np.where(hi, y, 0.0), minlength=C)
        sl = np.bincount(codes, weights=np.where(lo, y, 0.0), minlength=C)
        ch = np.bincount(codes, weights=hi.astype(float), minlength=C)
        cl_ = np.bincount(codes, weights=lo.astype(float), minlength=C)
        rng = np.random.default_rng(seed + (41 if tag == "gid" else 43))
        idx = rng.integers(0, C, size=(B, C))
        nh = ch[idx].sum(1); nl = cl_[idx].sum(1)
        bh = np.where(nh > 0, sh[idx].sum(1) / np.maximum(nh, 1), np.nan)
        bl = np.where(nl > 0, sl[idx].sum(1) / np.maximum(nl, 1), np.nan)
        db = bh - bl
        out[f"ci_{tag}"] = _ci95(db)
        out[f"p_{tag}"] = float((np.sum(db <= 0.0) + 1.0) / (B + 1.0))
    vals = [x for x in [out.get("p_gid"), out.get("p_date")] if x is not None]
    out["p_cons"] = float(max(vals)) if vals else None
    return out


# ---------------------------------------------------------------------------
# Student-t location-scale model (anchored on B1_market_close location)
# ---------------------------------------------------------------------------
def fit_t_mle(y, mu=0.0):
    y = np.asarray(y, float)
    y = y[np.isfinite(y)]
    sd0 = float(np.std(y)) if len(y) else 1.0
    sd0 = sd0 if sd0 > 1e-6 else 1.0

    def obj(th):
        ls, ldf = th
        df = 2.0 + np.exp(np.clip(ldf, -4.0, 6.0))
        sig = np.exp(np.clip(ls, -6.0, 4.0))
        z = (y - mu) / sig
        z2 = z * z
        n = len(y)
        return np.sum(ls + 0.5 * (df + 1.0) * np.log1p(z2 / df)) + n * (
            gammaln(df / 2.0) - gammaln((df + 1.0) / 2.0) + 0.5 * math.log(df * math.pi))

    res = minimize(obj, [math.log(sd0), math.log(6.0)], method="Nelder-Mead",
                   options={"maxiter": 1200, "xatol": 1e-4, "fatol": 1e-4})
    return float(math.exp(res.x[0])), float(2.0 + math.exp(np.clip(res.x[1], -4.0, 6.0)))


def fit_scaler(df, cols):
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med[None, :])
    mean = Xf.mean(axis=0)
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    return dict(med=med, mean=mean, sd=sd, cols=list(cols))


def apply_scaler(df, scaler):
    cols = scaler["cols"]
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, scaler["med"][None, :])
    return (X - scaler["mean"][None, :]) / scaler["sd"][None, :]


def _student_t_locscale_fit(X_mu, X_sig, y, l2=0.1, maxiter=300):
    """y ~ Student-t(mu_i, sigma_i, df); mu_i = Xm @ beta (None -> 0);
    log sigma_i = b0 + X_sig @ gamma (constant when X_sig is None)."""
    y = np.asarray(y, float)
    n = len(y)
    km = 0 if X_mu is None else X_mu.shape[1]
    ks = 0 if X_sig is None else X_sig.shape[1]
    Xm = np.column_stack([np.ones(n), X_mu]) if X_mu is not None else None
    sd0 = float(np.std(y))
    sd0 = sd0 if sd0 > 1e-6 else 1.0
    n_par = 1 + ks + (1 + km if X_mu is not None else 0) + 1
    theta0 = np.zeros(n_par)
    theta0[0] = math.log(sd0)
    theta0[-1] = math.log(6.0)
    bounds = [(math.log(0.1), math.log(100.0))]
    bounds += [(-3.0, 3.0)] * ks
    if X_mu is not None:
        bounds += [(-5.0, 5.0)] + [(-3.0, 3.0)] * km
    bounds += [(-1.0, 4.0)]

    def obj(theta):
        b0 = theta[0]
        gamma = theta[1:1 + ks] if ks else np.zeros(0)
        off = 1 + ks
        if X_mu is not None:
            beta = theta[off:off + 1 + km]
            off += 1 + km
            mu_v = Xm @ beta
        else:
            beta = None
            mu_v = 0.0
        log_dfm2 = theta[-1]
        df = 2.0 + math.exp(np.clip(log_dfm2, -3.0, 6.0))
        log_sig = np.clip(b0 + (X_sig @ gamma if ks else 0.0), -7.0, 4.5)
        sig = np.exp(log_sig)
        z = (y - mu_v) / sig
        z2 = z * z
        denom = df + z2
        nll = np.sum(log_sig + 0.5 * (df + 1.0) * np.log1p(z2 / df)) + n * (
            gammaln(df / 2.0) - gammaln((df + 1.0) / 2.0) + 0.5 * math.log(df * math.pi))
        if ks:
            nll += 0.5 * l2 * np.sum(gamma * gamma)
        if X_mu is not None:
            nll += 0.5 * l2 * np.sum(beta[1:] * beta[1:])
        dls = 1.0 - (df + 1.0) * z2 / denom
        grad = np.empty(n_par)
        grad[0] = np.sum(dls)
        if ks:
            grad[1:1 + ks] = X_sig.T @ dls + l2 * gamma
        off = 1 + ks
        if X_mu is not None:
            dmu = -(df + 1.0) * z / (sig * denom)
            gb = Xm.T @ dmu
            gb[1:] += l2 * beta[1:]
            grad[off:off + 1 + km] = gb
            off += 1 + km
        ddf = np.sum(0.5 * digamma((df + 1.0) / 2.0) - 0.5 * digamma(df / 2.0) - 0.5 / df
                     + 0.5 * np.log1p(z2 / df) - 0.5 * (df + 1.0) * (z2 / (df * df)) / (1.0 + z2 / df))
        grad[-1] = ddf * (df - 2.0)
        return float(nll), grad

    res = minimize(obj, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-8, "gtol": 1e-4})
    theta = res.x
    gamma = theta[1:1 + ks] if ks else np.zeros(0)
    off = 1 + ks
    beta = theta[off:off + 1 + km] if X_mu is not None else None
    return dict(b0=float(theta[0]), gamma=gamma, beta=beta,
                df=float(2.0 + math.exp(np.clip(theta[-1], -3.0, 6.0))),
                converged=bool(res.success))


def spec_defs(market):
    if market == "total":
        core_mu = ["slow_pace", "slow_opp_press", "slow_press_idx", "press_exposure",
                   "tov_pressure", "tempo_clash"]
        core_sig = ["slow_pace", "slow_opp_press", "slow_press_idx", "press_exposure",
                    "tov_pressure", "tempo_clash"]
        creative_mu = core_mu + ["pace_x_press_vol", "press_steal_match", "press_top_match",
                                 "tov_pressure_x_slowpace", "press_x_close",
                                 "press_x_abs_spread", "press_x_total_vs_form",
                                 "press_x_ot_rate", "press_x_mismatch",
                                 "tov_pressure_x_mismatch"]
        creative_sig = core_sig + ["pace_x_press_vol", "press_paint_match",
                                   "press_x_mismatch", "press_x_abs_spread"]
    else:
        core_mu = ["press_diff", "pace_diff", "tov_care_diff", "slow_press_signed",
                   "steal_diff", "tov_pressure_diff"]
        core_sig = ["slow_pace", "slow_opp_press", "slow_press_idx", "press_exposure",
                    "tempo_clash", "press_diff_x_abs_spread"]
        creative_mu = core_mu + ["press_diff_x_abs_spread", "slow_press_signed_x_close",
                                 "press_x_abs_spread", "tov_pressure_x_mismatch",
                                 "press_x_close"]
        creative_sig = core_sig + ["pace_x_press_vol", "press_paint_match", "press_x_mismatch"]
    return [
        ("DRIFT_ONLY", [], []),
        ("TEMPO_PRESS_LOC", core_mu, []),
        ("TEMPO_PRESS_SIG", None, core_sig),
        ("TEMPO_PRESS_BOTH", core_mu, core_sig),
        ("T2735U_CREATIVE", creative_mu, creative_sig),
    ]


def fit_spec_train(tr, spec_name, sig_feats, mu_feats, ycol, offset):
    y = pd.to_numeric(tr[ycol], errors="coerce").to_numpy(float)
    off = np.asarray(offset, float)
    ok = np.isfinite(y) & np.isfinite(off)
    tr2 = tr.loc[ok].copy()
    y2 = y[ok]
    off2 = off[ok]
    if sig_feats:
        scaler_sig = fit_scaler(tr2, sig_feats)
        Xs = apply_scaler(tr2, scaler_sig)
    else:
        scaler_sig = None
        Xs = None
    if mu_feats is not None:
        if mu_feats:
            scaler_mu = fit_scaler(tr2, mu_feats)
            Xm = apply_scaler(tr2, scaler_mu)
        else:
            scaler_mu = None
            Xm = np.zeros((len(tr2), 0))
    else:
        scaler_mu = None
        Xm = None
    mod = _student_t_locscale_fit(Xm, Xs, y2 - off2)
    sigma_const = float(math.exp(mod["b0"]))
    return dict(name=spec_name, sig_feats=list(sig_feats),
                mu_feats=None if mu_feats is None else list(mu_feats),
                scaler_sig=scaler_sig, scaler_mu=scaler_mu, model=mod,
                n_train=int(len(y2)), sigma_const=sigma_const, df=float(mod["df"]))


def predict_sig(fitobj, df):
    if fitobj["sig_feats"]:
        X = apply_scaler(df, fitobj["scaler_sig"])
        mod = fitobj["model"]
        log_sig = np.clip(mod["b0"] + X @ mod["gamma"], -7.0, 4.5)
        return np.exp(log_sig)
    return np.full(len(df), fitobj["sigma_const"], dtype=float)


def predict_mu_adj(fitobj, df):
    if fitobj["mu_feats"] is None:
        return np.zeros(len(df), dtype=float)
    mod = fitobj["model"]
    if fitobj["mu_feats"]:
        Xm = apply_scaler(df, fitobj["scaler_mu"])
        return mod["beta"][0] + Xm @ mod["beta"][1:]
    return np.full(len(df), float(mod["beta"][0]), dtype=float)


def t_sf(delta, mu, sigma, df):
    return tdist.sf((np.asarray(delta, float) - np.asarray(mu, float)) / float(sigma), float(df))


# ---------------------------------------------------------------------------
# Data build: causal team tempo/press priors + closing odds + triggers
# ---------------------------------------------------------------------------
def build_tempo_press_features():
    con = duckdb.connect()
    con.execute("SET threads=2")
    tb_files = "[" + ",".join(
        "'" + os.path.join(CBB_DIR, f"team_box_{y}.parquet") + "'" for y in [2024, 2025, 2026, 2027]
    ) + "]"
    tb = con.execute(f"""
        SELECT game_id, season, team_id, opponent_team_id, team_score, opponent_team_score,
               steals, blocks, turnovers AS tov, fouls,
               points_in_paint AS paint, fast_break_points AS fb, turnover_points AS top_pts,
               field_goals_made AS fgm, field_goals_attempted AS fga
        FROM read_parquet({tb_files}, union_by_name=True)
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    games = con.execute(f"""
        SELECT game_id, season, start_utc, game_day, home_id, possessions
        FROM read_parquet('{os.path.join(CBB_DIR, 'games.parquet')}')
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    con.close()
    tb["game_id"] = tb["game_id"].astype(str)
    games["game_id"] = games["game_id"].astype(str)
    games["et"] = pd.to_datetime(games["start_utc"], utc=True, errors="coerce").dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d")
    games["et"] = games["et"].fillna(games["game_day"].astype(str).str[:10])
    tb = tb.merge(games[["game_id", "et", "home_id", "possessions"]], on="game_id", how="left")
    for c in ["season", "team_id", "opponent_team_id", "team_score", "opponent_team_score",
              "steals", "blocks", "tov", "fouls", "paint", "fb", "top_pts", "fgm", "fga", "possessions"]:
        tb[c] = pd.to_numeric(tb[c], errors="coerce")
    opp = tb[["game_id", "team_id", "tov"]].rename(columns={"tov": "opp_tov", "team_id": "opp_id"})
    tb = tb.merge(opp, left_on=["game_id", "opponent_team_id"], right_on=["game_id", "opp_id"], how="left")
    poss = tb["possessions"].to_numpy(float)
    teams = tb["team_score"].to_numpy(float)
    tb["pace_g"] = poss
    tb["press_g"] = np.where(poss > 0, tb["opp_tov"].to_numpy(float) / poss, np.nan)
    tb["steal_g"] = np.where(poss > 0, tb["steals"].to_numpy(float) / poss, np.nan)
    tb["tovcare_g"] = np.where(poss > 0, tb["tov"].to_numpy(float) / poss, np.nan)
    tb["fb_g"] = np.where(teams > 0, tb["fb"].to_numpy(float) / teams, np.nan)
    tb["top_g"] = np.where(teams > 0, tb["top_pts"].to_numpy(float) / teams, np.nan)
    tb["paint_g"] = np.where(teams > 0, tb["paint"].to_numpy(float) / teams, np.nan)
    tb["is_home"] = (tb["team_id"] == tb["home_id"]).astype(int)
    tb["et_ord"] = pd.to_datetime(tb["et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan).to_numpy(float)
    tb = tb.sort_values(["season", "team_id", "et_ord", "game_id"]).reset_index(drop=True)
    feats = ["pace_g", "press_g", "steal_g", "tovcare_g", "fb_g", "top_g", "paint_g"]
    out = {f: np.full(len(tb), np.nan) for f in feats}
    n_prior = np.full(len(tb), np.nan)
    grp = tb.groupby(["season", "team_id"], sort=False).indices
    for _, idx in grp.items():
        idx = np.asarray(idx)
        dates = tb.loc[idx, "et_ord"].to_numpy(float)
        for pos, ii in enumerate(idx):
            if pos == 0 or not np.isfinite(dates[pos]):
                n_prior[ii] = 0.0
                continue
            dcur = dates[pos]
            prior_pos = np.where((dates[:pos] < dcur) & np.isfinite(dates[:pos]))[0]
            sl = prior_pos[-10:]
            n_prior[ii] = float(len(sl))
            for f in feats:
                v = tb.loc[idx[sl], f].to_numpy(float)
                v = v[np.isfinite(v)]
                if len(v):
                    out[f][ii] = float(v.mean())
    for f in feats:
        tb[f] = out[f]
    tb["n_prior_tp"] = n_prior
    cols = ["pace_g", "press_g", "steal_g", "tovcare_g", "fb_g", "top_g", "paint_g", "n_prior_tp"]
    h = tb[tb["is_home"] == 1][["game_id"] + cols].rename(columns={c: "tp_" + c + "_h" for c in cols})
    a = tb[tb["is_home"] == 0][["game_id"] + cols].rename(columns={c: "tp_" + c + "_a" for c in cols})
    tm = h.merge(a, on="game_id", how="outer").drop_duplicates("game_id")
    tm = tm.rename(columns={"game_id": "game_id_s"})
    return tm


def add_tempo_features(df, ref_pace, ref_press):
    df = df.copy()
    pace_h = pd.to_numeric(df["tp_pace_g_h"], errors="coerce").to_numpy(float)
    pace_a = pd.to_numeric(df["tp_pace_g_a"], errors="coerce").to_numpy(float)
    press_h = pd.to_numeric(df["tp_press_g_h"], errors="coerce").to_numpy(float)
    press_a = pd.to_numeric(df["tp_press_g_a"], errors="coerce").to_numpy(float)
    steal_h = pd.to_numeric(df["tp_steal_g_h"], errors="coerce").to_numpy(float)
    steal_a = pd.to_numeric(df["tp_steal_g_a"], errors="coerce").to_numpy(float)
    care_h = pd.to_numeric(df["tp_tovcare_g_h"], errors="coerce").to_numpy(float)
    care_a = pd.to_numeric(df["tp_tovcare_g_a"], errors="coerce").to_numpy(float)
    fb_h = pd.to_numeric(df["tp_fb_g_h"], errors="coerce").to_numpy(float)
    fb_a = pd.to_numeric(df["tp_fb_g_a"], errors="coerce").to_numpy(float)
    top_h = pd.to_numeric(df["tp_top_g_h"], errors="coerce").to_numpy(float)
    top_a = pd.to_numeric(df["tp_top_g_a"], errors="coerce").to_numpy(float)
    paint_h = pd.to_numeric(df["tp_paint_g_h"], errors="coerce").to_numpy(float)
    paint_a = pd.to_numeric(df["tp_paint_g_a"], errors="coerce").to_numpy(float)

    slow_pace = np.fmin(pace_h, pace_a)
    fast_pace = np.fmax(pace_h, pace_a)
    tempo_clash = np.abs(pace_h - pace_a)
    slow_opp_press = np.where(pace_h <= pace_a, press_a, press_h)
    press_exposure = 0.5 * (press_h * care_a + press_a * care_h)
    press_avg = 0.5 * (press_h + press_a)
    press_max = np.fmax(press_h, press_a)
    steal_match = 0.5 * (steal_h * care_a + steal_a * care_h)
    fb_match = 0.5 * (fb_h * press_a + fb_a * press_h)
    top_match = 0.5 * (top_h * press_a + top_a * press_h)
    paint_match = 0.5 * (paint_h * press_a + paint_a * press_h)
    tov_pressure_diff = 0.5 * (press_h * care_a - press_a * care_h)
    slow_press_signed = np.where(pace_h <= pace_a, slow_opp_press, -slow_opp_press)
    press_diff = press_h - press_a
    pace_diff = pace_h - pace_a
    tov_care_diff = care_h - care_a
    steal_diff = steal_h - steal_a

    eps = 1e-9
    slow_press_idx = (ref_pace - slow_pace) / max(ref_pace, eps) + (slow_opp_press - ref_press) / max(ref_press, eps)

    df["slow_pace"] = slow_pace
    df["fast_pace"] = fast_pace
    df["tempo_clash"] = tempo_clash
    df["slow_opp_press"] = slow_opp_press
    df["press_exposure"] = press_exposure
    df["press_avg"] = press_avg
    df["press_max"] = press_max
    df["slow_press_idx"] = slow_press_idx
    df["press_diff"] = press_diff
    df["pace_diff"] = pace_diff
    df["tov_care_diff"] = tov_care_diff
    df["slow_press_signed"] = slow_press_signed
    df["steal_match"] = steal_match
    df["steal_diff"] = steal_diff
    df["tov_pressure_diff"] = tov_pressure_diff

    pace_vol = pd.to_numeric(df.get("pace_vol_5", np.nan), errors="coerce").to_numpy(float)
    tov_pres = pd.to_numeric(df.get("tov_pressure", np.nan), errors="coerce").to_numpy(float)
    close_rate = pd.to_numeric(df.get("close_rate", np.nan), errors="coerce").to_numpy(float)
    abs_spread = pd.to_numeric(df.get("abs_spread", np.nan), errors="coerce").to_numpy(float)
    tvf = pd.to_numeric(df.get("total_vs_form", np.nan), errors="coerce").to_numpy(float)
    ot_rate = pd.to_numeric(df.get("ot_rate", np.nan), errors="coerce").to_numpy(float)

    df["pace_x_press_vol"] = pace_vol * press_exposure
    df["press_steal_match"] = steal_match
    df["press_top_match"] = top_match
    df["press_fb_match"] = fb_match
    df["tov_pressure_x_slowpace"] = tov_pres * slow_pace
    df["press_x_close"] = press_exposure * close_rate
    df["press_x_abs_spread"] = press_exposure * abs_spread
    df["press_x_total_vs_form"] = press_exposure * tvf
    df["slow_press_x_abs_spread"] = slow_press_idx * abs_spread
    df["press_x_ot_rate"] = press_exposure * ot_rate
    df["press_x_mismatch"] = press_exposure * tempo_clash
    df["tov_pressure_x_mismatch"] = tov_pres * tempo_clash
    df["slow_press_x_market"] = slow_press_idx * tvf
    df["pace_mismatch_x_press"] = tempo_clash * press_max
    df["press_paint_match"] = paint_match
    df["tempo_press_vol"] = pace_vol * press_max
    df["press_diff_x_abs_spread"] = press_diff * abs_spread
    df["slow_press_signed_x_close"] = slow_press_signed * close_rate
    return df


def compute_cutoff_ref(df_train):
    """Pre-registered trigger cutoffs fitted on F1 train (2023-24) only."""
    def pctile(col, q):
        v = pd.to_numeric(df_train[col], errors="coerce").dropna().to_numpy(float)
        return float(np.percentile(v, q)) if len(v) else 0.0
    return dict(
        slow_cut=pctile("slow_pace", 40),
        press_cut=pctile("slow_opp_press", 60),
        clash_cut=pctile("tempo_clash", 60),
        press_hi_cut=pctile("press_exposure", 60),
        tp_cut=pctile("slow_press_idx", 60),
    )


def apply_triggers(df, cuts):
    df = df.copy()
    slow = pd.to_numeric(df["slow_pace"], errors="coerce").to_numpy(float)
    sp = pd.to_numeric(df["slow_opp_press"], errors="coerce").to_numpy(float)
    clash = pd.to_numeric(df["tempo_clash"], errors="coerce").to_numpy(float)
    pe = pd.to_numeric(df["press_exposure"], errors="coerce").to_numpy(float)
    tpi = pd.to_numeric(df["slow_press_idx"], errors="coerce").to_numpy(float)
    fin = np.isfinite(slow) & np.isfinite(sp)
    df["slow_x_press"] = fin & (slow <= cuts["slow_cut"]) & (sp >= cuts["press_cut"])
    df["tempo_press_hi"] = np.isfinite(tpi) & (tpi >= cuts["tp_cut"])
    df["tempo_clash_hi"] = np.isfinite(clash) & (clash >= cuts["clash_cut"])
    df["press_hi"] = np.isfinite(pe) & (pe >= cuts["press_hi_cut"])
    df["slow_only"] = np.isfinite(slow) & (slow <= cuts["slow_cut"])
    for t in TRIGGERS:
        df[t] = df[t].fillna(False).astype(bool)
    return df


def build_full_games():
    log("building NCAAB causal dataset: fbq469 base + causal tempo/press priors + closing odds ...")
    spec = importlib.util.spec_from_file_location("m469", M469)
    m469 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m469)
    gm, rv_audit = m469.build_ncaab_dataset()
    gm["game_id_s"] = gm["game_id"].astype(str)
    gm["gid"] = gm["gid"].astype(str)
    gm["date"] = gm["date"].astype(str)
    gm["et"] = pd.to_datetime(gm["start_utc"], utc=True, errors="coerce").dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d")
    gm["et"] = gm["et"].fillna(gm["date"])

    tp = build_tempo_press_features()
    log(f"team tempo/press prior games={len(tp):,}")
    gm = gm.merge(tp, on="game_id_s", how="left")

    # reference constants from 2023-24 (first training season) for slow_press_idx
    s0 = gm[gm["season_label"] == "2023-24"]
    pace_h0 = pd.to_numeric(s0["tp_pace_g_h"], errors="coerce")
    pace_a0 = pd.to_numeric(s0["tp_pace_g_a"], errors="coerce")
    pr_h0 = pd.to_numeric(s0["tp_press_g_h"], errors="coerce")
    pr_a0 = pd.to_numeric(s0["tp_press_g_a"], errors="coerce")
    cr_h0 = pd.to_numeric(s0["tp_tovcare_g_h"], errors="coerce")
    cr_a0 = pd.to_numeric(s0["tp_tovcare_g_a"], errors="coerce")
    ref_pace = float(np.nanmean(np.fmin(pace_h0, pace_a0)))
    pe0 = 0.5 * (pr_h0 * cr_a0 + pr_a0 * cr_h0)
    ref_press = float(np.nanmean(pe0))
    gm = add_tempo_features(gm, ref_pace, ref_press)

    cl = pd.read_parquet(os.path.join(CBB_DIR, "closing_lines.parquet"))
    cl["game_id_s"] = cl["game_id"].astype(str)
    cl["priority"] = pd.to_numeric(cl.get("priority"), errors="coerce")
    cl = cl.sort_values(["game_id_s", "priority"]).drop_duplicates("game_id_s", keep="first")
    gm = gm.merge(cl[["game_id_s", "over_odds", "under_odds", "home_spread_odds",
                      "away_spread_odds", "book"]], on="game_id_s", how="left")
    for c in ["y_tot", "y_mar", "total_line", "spread_line", "over_odds", "under_odds",
              "home_spread_odds", "away_spread_odds"]:
        gm[c] = pd.to_numeric(gm[c], errors="coerce")

    f1tr = gm[gm["season_label"] == "2023-24"]
    cuts = compute_cutoff_ref(f1tr)
    gm = apply_triggers(gm, cuts)
    meta = dict(
        n_games=int(len(gm)),
        seasons=gm["season_label"].value_counts().to_dict(),
        trigger_counts=gm.groupby("season_label")[TRIGGERS].sum().astype(int).to_dict(),
        cutoffs=cuts,
        ref_pace=ref_pace, ref_press=ref_press,
        closing_total_odds_nonnull=float(gm["over_odds"].notna().mean()),
        closing_spread_odds_nonnull=float(gm["home_spread_odds"].notna().mean()),
        date_min=str(gm["et"].min()), date_max=str(gm["et"].max()),
        rv_audit=rv_audit,
    )
    log(f"gm rows={len(gm):,} seasons={meta['seasons']} cutoffs={cuts} triggers={meta['trigger_counts']}")
    return gm, meta


# ---------------------------------------------------------------------------
# Historical F1/F2 OOS evaluation vs B1_market_close
# ---------------------------------------------------------------------------
def devig_prob(df, market):
    if market == "total":
        return devig_pair(df["over_odds"], df["under_odds"])
    return devig_pair(df["home_spread_odds"], df["away_spread_odds"])


def fit_fold_models(tr):
    fits = {}
    for market, ycol in MARKETS:
        y = pd.to_numeric(tr[ycol], errors="coerce").to_numpy(float)
        sigma_b, df_b = fit_t_mle(y, mu=0.0)
        p_mkt = devig_prob(tr, market)
        shift_tr = sigma_b * tdist.ppf(p_mkt, df_b)
        models = {}
        for spec_name, sig_feats, mu_feats in spec_defs(market):
            models[spec_name] = fit_spec_train(tr, spec_name, sig_feats, mu_feats, ycol, shift_tr)
        fits[market] = dict(sigma_b=float(sigma_b), df_b=float(df_b), models=models)
    return fits


def predict_shift(df, market, sigma_b, df_b):
    p_mkt = devig_prob(df, market)
    return sigma_b * tdist.ppf(p_mkt, df_b)


def eval_hist_fold(gm, fold, train_s, test_s, seed_base):
    tr = gm[gm["season_label"].isin(train_s)].copy()
    te = gm[gm["season_label"] == test_s].copy()
    fits = fit_fold_models(tr)
    cells = []
    fold_info = {"fold": fold, "train": train_s, "test": test_s,
                 "n_train": int(len(tr)), "n_test": int(len(te)), "markets": {}}
    for market, ycol in MARKETS:
        b1 = fits[market]
        sigma_b, df_b = b1["sigma_b"], b1["df_b"]
        shift_te = predict_shift(te, market, sigma_b, df_b)
        te_ok = te[pd.to_numeric(te[ycol], errors="coerce").notna()].copy()
        shift_ok = shift_te[pd.to_numeric(te[ycol], errors="coerce").notna().to_numpy()]
        deltas = DELTA_GRID[market]
        k = len(deltas)
        n = len(te_ok)
        dl = np.tile(deltas, n)
        yrep = np.repeat(pd.to_numeric(te_ok[ycol], errors="coerce").to_numpy(float), k)
        ybin = (yrep > dl).astype(float)
        gid = np.repeat(te_ok["gid"].astype(str).to_numpy(), k)
        date = np.repeat(te_ok["et"].astype(str).to_numpy(), k)
        shift_rep = np.repeat(shift_ok, k)
        p_b1 = t_sf(dl, shift_rep, sigma_b, df_b)
        for spec_name, _, _ in spec_defs(market):
            mdl = b1["models"][spec_name]
            mu_adj = predict_mu_adj(mdl, te_ok)
            sig_i = predict_sig(mdl, te_ok)
            mu_rep = np.repeat(mu_adj, k)
            sig_rep = np.repeat(sig_i, k)
            p_mod = t_sf(dl, shift_rep + mu_rep, sig_rep, mdl["df"])
            for ti, trig in enumerate(TRIGGERS):
                trg = te_ok[trig].fillna(False).astype(bool).to_numpy()
                trg_rep = np.repeat(trg, k)
                for bi, (band, lo, hi) in enumerate(BANDS):
                    mk = trg_rep & (p_b1 >= lo - 1e-12) & (p_b1 <= hi + 1e-12)
                    nm = int(mk.sum())
                    rec = {"fold": fold, "market": market, "model": spec_name,
                           "trigger": trig, "band": band, "lo": lo, "hi": hi, "n": nm}
                    if nm >= 10:
                        r = boot_two_metrics(ybin[mk], p_mod[mk], p_b1[mk], gid[mk], date[mk],
                                             seed=seed_base + ti * 17 + bi * 3 + len(cells) * 7 + 1)
                        rec.update(r)
                        rec["n_games"] = int(pd.Series(gid[mk]).nunique())
                        rec["n_dates"] = int(pd.Series(date[mk]).nunique())
                    else:
                        rec.update({"n_games": int(pd.Series(gid[mk]).nunique()) if nm else 0,
                                    "n_dates": int(pd.Series(date[mk]).nunique()) if nm else 0,
                                    "hit_rate": float(np.mean(ybin[mk])) if nm else None,
                                    "brier_model": None, "brier_market": None, "d_brier": None,
                                    "logloss_model": None, "logloss_market": None, "d_ll": None,
                                    "ci_gid": {"d_brier": [None, None], "d_ll": [None, None]},
                                    "ci_date": {"d_brier": [None, None], "d_ll": [None, None]},
                                    "p_gid": {"d_brier": None, "d_ll": None},
                                    "p_date": {"d_brier": None, "d_ll": None},
                                    "p_cons": {"d_brier": None, "d_ll": None}})
                    cells.append(rec)
        fold_info["markets"][market] = dict(
            sigma_b=sigma_b, df_b=df_b,
            models={k2: dict(intercept_adj=float(v["model"]["beta"][0] * 0 + 0.0),
                             sigma_const=v["sigma_const"], df=v["df"],
                             n_train=v["n_train"], converged=v["model"]["converged"],
                             sig_feats=v["sig_feats"], mu_feats=v["mu_feats"])
                    for k2, v in b1["models"].items()},
        )
    log(f"{fold}: train={len(tr):,} test={len(te):,} cells={len(cells)}")
    return cells, fold_info, fits


def formal_from_cells(cells):
    formal = []
    for c in cells:
        for metric in ["d_brier", "d_ll"]:
            p_raw = (c.get("p_cons") or {}).get(metric)
            formal.append({
                "id": f"{c['fold']}|{c['market']}|{c['trigger']}|{c['band']}|{c['model']}|{metric}",
                "fold": c["fold"], "market": c["market"], "trigger": c["trigger"],
                "band": c["band"], "model": c["model"], "metric": metric, "n": c.get("n"),
                "n_games": c.get("n_games"), "n_dates": c.get("n_dates"),
                "delta": c.get(metric),
                "ci_gid": (c.get("ci_gid") or {}).get(metric),
                "ci_date": (c.get("ci_date") or {}).get(metric),
                "p_raw": p_raw if p_raw is not None else 1.0,
            })
    return formal


def run_hist_folds(gm):
    log("running historical expanding-WF F1/F2 vs B1_market_close (total + spread alt-rung grids) ...")
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    all_cells, fit_store = [], {}
    for fi, (fold, tr_s, te_s) in enumerate(folds):
        cells, finfo, fits = eval_hist_fold(gm, fold, tr_s, te_s, seed_base=SEED + 1000 * fi)
        all_cells.extend(cells)
        fit_store[fold] = (finfo, fits)
        for market in ["total", "spread"]:
            b = fits[market]
            log(f"  {fold} {market}: B1 sigma={b['sigma_b']:.3f} df={b['df_b']:.2f}; "
                f"primary={PRIMARY_SPEC} df={b['models'][PRIMARY_SPEC]['df']:.2f}")
    formal = formal_from_cells(all_cells)
    return all_cells, formal, fit_store


def run_hist_creative_univariate(gm):
    log("WF-testing creative t2735u candidate variables (univariate F1/F2, total + spread residual) ...")
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    rows = []
    for market, ycol in MARKETS:
        for fold, tr_s, te_s in folds:
            tr = gm[gm["season_label"].isin(tr_s)]
            te = gm[(gm["season_label"] == te_s) & pd.to_numeric(gm[ycol], errors="coerce").notna()].copy()
            for fidx, feat in enumerate(CREATIVE_SINGLE):
                if feat not in gm.columns:
                    continue
                tv = pd.to_numeric(tr[feat], errors="coerce").to_numpy(float)
                tv = tv[np.isfinite(tv)]
                if len(tv) < 20:
                    continue
                cut = float(np.percentile(tv, 60))
                x = pd.to_numeric(te[feat], errors="coerce").to_numpy(float)
                flag = np.where(np.isfinite(x), (x > cut).astype(float), np.nan)
                nhi = int(np.sum(flag > 0.5)); nlo = int(np.sum(flag <= 0.5))
                if nhi == 0 or nlo == 0:
                    r = {"n": int(np.isfinite(flag).sum()), "n_high": nhi, "n_low": nlo,
                         "mean_high": None, "mean_low": None, "delta": None,
                         "ci_gid": [None, None], "ci_date": [None, None],
                         "p_gid": None, "p_date": None, "p_cons": 1.0}
                else:
                    r = boot_diff_means(
                        pd.to_numeric(te[ycol], errors="coerce").to_numpy(float), flag,
                        te["gid"].astype(str).to_numpy(), te["et"].astype(str).to_numpy(),
                        seed=SEED + 5000 + (0 if fold == "F1" else 1) * 97 + fidx * 7
                             + (0 if market == "total" else 13))
                r.update({"market": market, "fold": fold, "feature": feat, "cut_p60_train": cut})
                rows.append(r)
    pv = [r.get("p_cons") if r.get("delta") is not None else 1.0 for r in rows]
    qb = bh_adjust(pv)
    qh = holm_adjust(pv)
    for r, q1, q2 in zip(rows, qb, qh):
        r["q_bh"] = float(q1) if np.isfinite(q1) else None
        r["q_holm"] = float(q2) if np.isfinite(q2) else None
    return rows


# ---------------------------------------------------------------------------
# F3 Dec-2026 quote_time_log + results.jsonl panel (both series, ET slate_date)
# ---------------------------------------------------------------------------
def load_results_map():
    res_map = {}
    n_res = 0
    ts_list = []
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            tkr = str(o.get("ticker"))
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res_map[tkr] = o.get("result")
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                ts_list.append(str(ts))
    res_dates = []
    if ts_list:
        dts = pd.to_datetime(pd.Series(ts_list), utc=True, errors="coerce").dt.tz_convert(
            "America/New_York").dt.strftime("%Y-%m-%d").dropna()
        res_dates = sorted(dts.unique().tolist())
    return res_map, n_res, res_dates


def load_f3_panel():
    log("loading full Dec-2026 quote_time_log + results.jsonl (both NCAAB series, ET slate_date) ...")
    files = sorted(glob.glob(os.path.join(QUOTE_LOG, "*.parquet")))
    farr = "[" + ",".join("'" + f + "'" for f in files) + "]"
    con = duckdb.connect()
    con.execute("SET threads=2")
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    series_sql = ",".join("'" + s + "'" for s in F3_SERIES)
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key, game_id,
                   main_line_rank, snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   bid, ask, (ask-bid) spread, yes_bid, yes_ask,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd,
                   row_number() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip-30), minutes_to_tip, snapshot_ts_utc) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ({series_sql}) AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240 AND minutes_to_tip > 0
              AND bid > 0 AND ask > 0 AND ask < 1 AND (ask-bid) >= 0 AND (ask-bid) <= {SPREAD_MAX}
              AND game_start_utc IS NOT NULL
              AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) >= DATE '2026-12-01'
        )
        SELECT ticker, side, max(series) series, max(sport) sport, max(kalshi_title) title,
               max(yes_sub_title) sub, max(line) line, max(game_key) game_key,
               max(game_id) game_id, max(main_line_rank) main_line_rank, max(sd) sd,
               max(snapshot_ts_utc) snapshot_ts, max(game_start_utc) game_start_utc,
               max(minutes_to_tip) mtt, max(bid) bid, max(ask) ask, max(spread) spread,
               max(yes_bid) yes_bid, max(yes_ask) yes_ask
        FROM base WHERE rn=1 GROUP BY ticker, side
    """
    raw = con.execute(q).df()
    con.close()
    raw["sd"] = raw["sd"].astype(str)
    raw = raw[~raw["sd"].isin(list(NOV_EXCL))].copy()
    for c in ["line", "main_line_rank", "bid", "ask", "spread", "yes_bid", "yes_ask", "mtt"]:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        full_f3_coverage_gate=full_gate,
        note=("ET slate_date from game_start_utc via America/New_York (no UTC[:10]); "
              "Nov 28-29 excluded; zero translated_main_fair rows used."),
    )
    yy = raw[raw["side"].astype(str).str.lower() == "yes"].copy()
    nn = raw[raw["side"].astype(str).str.lower() == "no"].copy()
    ycols = {"ticker": "ticker", "series": "series", "title": "title", "sub": "sub",
             "line": "line", "game_key": "game_key", "game_id": "game_id",
             "main_line_rank": "main_line_rank", "sd": "sd", "snapshot_ts": "snapshot_ts",
             "game_start_utc": "game_start_utc", "mtt": "mtt", "bid": "yes_bid_side",
             "ask": "yes_ask", "spread": "yes_spread", "yes_bid": "yes_bid",
             "yes_ask": "yes_ask_col"}
    yes = yy[list(ycols.keys())].rename(columns=ycols)
    ncols = {"ticker": "ticker", "bid": "no_bid", "ask": "no_ask", "spread": "no_spread"}
    no = nn[list(ncols.keys())].rename(columns=ncols)
    meta = yes.merge(no, on="ticker", how="inner")
    meta = meta[(meta["yes_spread"] >= -1e-9) & (meta["yes_spread"] <= SPREAD_MAX + 1e-9)
                & (meta["no_spread"] >= -1e-9) & (meta["no_spread"] <= SPREAD_MAX + 1e-9)].copy()
    meta["result"] = meta["ticker"].map(res_map)
    n_pivot = int(len(meta))
    meta = meta[meta["result"].isin(["yes", "no"])].copy()
    coverage["f3_series_panel"] = {
        "total_pivot_tickers": n_pivot,
        "settled_tickers": int(len(meta)),
        "unsettled_or_void_excluded": int(n_pivot - len(meta)),
        "by_series": meta["series"].value_counts().to_dict(),
    }
    meta["hit_yes"] = (meta["result"] == "yes").astype(int)
    meta["hit_no"] = (meta["result"] == "no").astype(int)
    meta["is_alt"] = pd.to_numeric(meta["main_line_rank"], errors="coerce").fillna(0) > 1.0
    meta["gid"] = meta["game_key"].astype(str)
    meta["slate_date"] = meta["sd"].astype(str)
    log(f"F3 coverage gate={full_gate} legs={cov_all['legs']:,} dates={cov_all['et_dates']} "
        f"results={n_res:,}/{len(res_dates)}; settled tickers={len(meta):,} "
        f"games={meta['game_key'].nunique()} dates={meta['sd'].nunique()} "
        f"by_series={coverage['f3_series_panel']['by_series']}")
    return coverage, meta


# ---------------------------------------------------------------------------
# F3 mapping to cbb 2026-27 games
# ---------------------------------------------------------------------------
def _seq_sim(a, b):
    if not a or not b:
        return 0.0
    a = str(a).upper(); b = str(b).upper()
    if a == b:
        return 1.0
    if a.startswith(b) or b.startswith(a):
        return 0.9
    return SequenceMatcher(None, a, b).ratio() * 0.75


def _norm_team(s):
    s = str(s).lower().replace(" st.", " state").replace(" st ", " state")
    return re.sub(r"[^a-z0-9]", "", s)


def _team_sim(a, b):
    if not a or not b:
        return 0.0
    a = str(a).upper(); b = str(b).upper()
    if a == b:
        return 1.0
    if a.startswith(b) or b.startswith(a):
        return 0.9
    return SequenceMatcher(None, a, b).ratio() * 0.8


def build_gm27_et(gm):
    g27 = gm[gm["season_label"] == "2026-27"].copy()
    g27["game_id_s"] = g27["game_id"].astype(str)
    g27["et"] = g27["et"].astype(str)
    g27["date"] = g27["et"]
    g27["dt"] = pd.to_datetime(g27["date"], errors="coerce")
    g27["dtok"] = "26" + g27["dt"].dt.strftime("%b").str.upper() + g27["dt"].dt.strftime("%d")
    g27["h_n"] = g27["home_name"].map(_norm_team)
    g27["a_n"] = g27["away_name"].map(_norm_team)
    return g27


def map_f3_games(meta, gm27):
    log("mapping F3 Kalshi game_keys to cbb 2026-27 games (direct game_id hint + ET date fuzzy) ...")
    cg = gm27.copy()
    id_set = set(cg["game_id_s"])
    hints = (meta.dropna(subset=["game_id"])
             .assign(game_id=lambda d: d["game_id"].astype(str))
             .groupby("game_key")["game_id"].first().to_dict())
    bytok = {k: v for k, v in cg.groupby("dtok", sort=False)}
    title_by_gid = meta.groupby("game_key")["title"].first().to_dict()
    side_by_gid = meta.groupby("game_key")["series"].first().to_dict()

    def split_score(rest, a, h):
        best = 0.0
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            best = max(best, _seq_sim(l, a) + _seq_sim(r, h), _seq_sim(l, h) + _seq_sim(r, a))
        return best

    rows = []
    for gid in sorted(set(str(x) for x in meta["game_key"])):
        hint = hints.get(gid)
        if hint is not None and hint in id_set:
            rows.append((gid, hint, 1.0, "direct"))
            continue
        mt = gid.split("|")[1] if "|" in gid else gid
        tok = mt[:7].upper()
        rest = mt[7:]
        cand_dates = []
        try:
            d0 = pd.to_datetime("20" + tok, format="%Y%b%d")
            cand_dates = [d0.strftime("%Y-%m-%d"), (d0 - pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
                          (d0 + pd.Timedelta(days=1)).strftime("%Y-%m-%d")]
        except Exception:
            cand_dates = []
        toks = []
        for ds in cand_dates:
            try:
                dt = pd.Timestamp(ds)
                toks.append("26" + dt.strftime("%b").str.upper() + dt.strftime("%d"))
            except Exception:
                pass
        cands = [bytok[t] for t in toks if t in bytok]
        if not cands:
            rows.append((gid, None, 0.0, "unmapped"))
            continue
        cand_df = pd.concat(cands, ignore_index=True).drop_duplicates("game_id_s")
        title = str(title_by_gid.get(gid, ""))
        is_spread = str(side_by_gid.get(gid, "")) == "KXNCAAMBSPREAD"
        team_title = None
        if is_spread and " wins by over" in title:
            team_title = _norm_team(title.split(" wins by over")[0])
        best_sc, best_id = 0.0, None
        for r in cand_df.itertuples(index=False):
            sc = split_score(rest, str(r.away_abbr), str(r.home_abbr))
            if team_title:
                sc += 1.2 * max(_team_sim(team_title, str(r.h_n)),
                                _team_sim(team_title, str(r.a_n)))
            if sc > best_sc:
                best_sc, best_id = sc, str(r.game_id_s)
        if best_id is not None and best_sc >= 1.3:
            rows.append((gid, best_id, float(best_sc), "fuzzy"))
        else:
            rows.append((gid, None, float(best_sc), "unmapped"))
    mp = pd.DataFrame(rows, columns=["game_key", "mapped_game_id", "match_score", "method"])
    return mp


def build_f3_eval_panel(meta, gm27, cuts, fits_hist):
    mp = map_f3_games(meta, gm27)
    mapping_counts = {str(k): int(v) for k, v in mp["method"].value_counts().to_dict().items()}
    m2 = meta.merge(mp, on="game_key", how="left")
    gcols = list(dict.fromkeys([
        "game_id_s", "home_abbr", "away_abbr", "home_name", "away_name", "home_score",
        "away_score", "total_line", "spread_line", "et", "over_odds", "under_odds",
        "home_spread_odds", "away_spread_odds", "slow_pace", "slow_opp_press", "slow_press_idx",
        "tempo_clash", "press_exposure", "press_max", "press_diff", "pace_diff", "tov_care_diff",
        "slow_press_signed", "steal_match", "steal_diff", "tov_pressure_diff", "tov_pressure",
        "pace_vol_5", "close_rate", "abs_spread", "total_vs_form", "ot_rate", "pace_mismatch",
        "pace_x_press_vol", "press_steal_match", "press_top_match", "tov_pressure_x_slowpace",
        "press_x_close", "press_x_abs_spread", "press_x_total_vs_form", "slow_press_x_abs_spread",
        "press_x_ot_rate", "press_x_mismatch", "tov_pressure_x_mismatch", "press_x_mismatch",
        "slow_press_x_market", "pace_mismatch_x_press", "press_paint_match", "tempo_press_vol",
        "press_diff_x_abs_spread", "slow_press_signed_x_close", "slow_press_signed_x_close",
    ]))
    gcols = [c for c in gcols if c in gm27.columns]
    m2 = m2.merge(gm27[gcols].drop_duplicates("game_id_s"), on="mapped_game_id", how="left") \
        if "mapped_game_id" in m2.columns else m2
    # rename mapped_game_id -> game_id_s in case merge kept it
    if "game_id_s" not in m2.columns and "mapped_game_id" in m2.columns:
        m2["game_id_s"] = m2["mapped_game_id"]
    if "game_id_s" not in m2.columns:
        m2["game_id_s"] = m2.get("mapped_game_id")
    if "game_id_s" in m2.columns and "mapped_game_id" in m2.columns and "game_id_s" != "mapped_game_id":
        m2["game_id_s"] = m2["game_id_s"].fillna(m2["mapped_game_id"])
    m2["game_id_s"] = m2["game_id_s"].astype(str)
    m2.loc[m2["game_id_s"].isin(["None", "nan"]), "game_id_s"] = None
    mapped = m2["game_id_s"].notna()
    m2 = apply_triggers(m2, cuts)

    # derive is_home / market / delta / outcome agreement
    m2["is_total"] = m2["series"] == "KXNCAAMBTOTAL"
    h_n = m2["home_name"].map(_norm_team)
    a_n = m2["away_name"].map(_norm_team)
    t_title = m2["title"].astype(str).str.split(" wins by over").str[0].map(_norm_team)
    sh = np.array([_team_sim(a, b) for a, b in zip(t_title, h_n)])
    sa = np.array([_team_sim(a, b) for a, b in zip(t_title, a_n)])
    is_home = np.where(m2["series"] == "KXNCAAMBSPREAD", sh >= sa, False)
    tie = (m2["series"] == "KXNCAAMBSPREAD") & (sh == sa)
    if tie.any():
        tc = m2.loc[tie, "ticker"].astype(str).str.split("-").str[-1].str.replace(r"\d+$", "", regex=True)
        hb = m2.loc[tie, "home_abbr"].astype(str)
        ab = m2.loc[tie, "away_abbr"].astype(str)
        is_home[tie.to_numpy()] = [(_seq_sim(t, h) >= _seq_sim(t, a)) for t, h, a in zip(tc, hb, ab)]
    m2["is_home"] = is_home
    line = pd.to_numeric(m2["line"], errors="coerce")
    tot_line = pd.to_numeric(m2["total_line"], errors="coerce")
    spr_line = pd.to_numeric(m2["spread_line"], errors="coerce")
    m2["delta"] = np.where(m2["is_total"], line - tot_line,
                           np.where(m2["is_home"], line + spr_line, line - spr_line))
    hs = pd.to_numeric(m2["home_score"], errors="coerce")
    as_ = pd.to_numeric(m2["away_score"], errors="coerce")
    val_yes = np.where(m2["is_total"], (hs + as_) > line,
                       np.where(m2["is_home"], (hs - as_) > line, (as_ - hs) > line))
    agree = (val_yes == (m2["result"] == "yes"))
    agree_all = float(agree.mean()) if len(m2) else None
    m2 = m2[agree].copy()
    m2["y_yes"] = (m2["result"] == "yes").astype(float)
    m2["is_alt"] = m2["is_alt"].to_numpy(bool) | (pd.Series(np.abs(m2["delta"].to_numpy(float))).to_numpy() >= 1.5)
    # second alt definition from |delta| used as fallback where main_line_rank missing
    mlr_fin = pd.to_numeric(m2["main_line_rank"], errors="coerce").notna().to_numpy()
    alt_delta = (np.abs(pd.to_numeric(m2["delta"], errors="coerce").to_numpy(float)) >= 1.5)
    m2["is_alt"] = np.where(mlr_fin,
                            pd.to_numeric(m2["main_line_rank"], errors="coerce").fillna(0).to_numpy() > 1.0,
                            alt_delta)
    m2["date_match"] = (m2["sd"].astype(str) == m2["et"].astype(str))
    m2 = m2[m2["game_id_s"].notna()].copy()
    mapped = m2["game_id_s"].notna()

    # final models on all historical seasons 2023-24..2025-26
    for market, ycol in MARKETS:
        mask = (m2["is_total"] if market == "total" else ~m2["is_total"]).to_numpy(bool)
        if not mask.any():
            continue
        zm = m2.loc[mask].copy()
        b1 = fits_hist[market]
        sigma_b, df_b = b1["sigma_b"], b1["df_b"]
        shift_b1 = predict_shift(zm, market, sigma_b, df_b)
        p_b1 = np.empty(len(zm), float)
        p_mod = np.empty(len(zm), float)
        mdl = b1["models"][PRIMARY_SPEC]
        mu_adj = predict_mu_adj(mdl, zm)
        sig_i = predict_sig(mdl, zm)
        dl = pd.to_numeric(zm["delta"], errors="coerce").to_numpy(float)
        if market == "total":
            p_b1[:] = t_sf(dl, shift_b1, sigma_b, df_b)
            p_mod[:] = t_sf(dl, shift_b1 + mu_adj, sig_i, mdl["df"])
        else:
            ih = zm["is_home"].to_numpy(bool)
            sgn = np.where(ih, 1.0, -1.0)
            p_b1[:] = t_sf(dl, sgn * shift_b1, sigma_b, df_b)
            p_mod[:] = t_sf(dl, sgn * (shift_b1 + mu_adj), sig_i, mdl["df"])
        m2.loc[mask, "p_b1_yes"] = np.clip(p_b1, 1e-6, 1 - 1e-6)
        m2.loc[mask, "p_model_yes"] = np.clip(p_mod, 1e-6, 1 - 1e-6)
    m2["pred_market"] = np.where(m2["is_total"], pd.to_numeric(m2["yes_ask"], errors="coerce"),
                                 pd.to_numeric(m2["yes_ask"], errors="coerce"))
    summary = {
        "total_settled_tickers": int(len(meta)),
        "total_game_keys": int(meta["game_key"].nunique()),
        "mapping_counts_game_keys": mapping_counts,
        "mapped_tickers": int(len(m2)),
        "mapped_games": int(m2["game_id_s"].dropna().nunique()),
        "mapped_dates": int(m2.loc[m2["game_id_s"].notna(), "sd"].nunique()),
        "outcome_agreement_all": agree_all,
        "date_match_frac": float(m2["date_match"].mean()) if len(m2) else None,
        "alt_tickers": int(m2["is_alt"].sum()),
        "by_series": m2["series"].value_counts().to_dict(),
        "trigger_mapped_game_counts": {t: int(m2.loc[m2[t], "game_id_s"].nunique()) for t in TRIGGERS},
        "trigger_mapped_date_counts": {t: int(m2.loc[m2[t], "sd"].nunique()) for t in TRIGGERS},
        "b1_sigma": {mk: float(fits_hist[mk]["sigma_b"]) for mk in ["total", "spread"]},
        "b1_df": {mk: float(fits_hist[mk]["df_b"]) for mk in ["total", "spread"]},
        "primary_spec": PRIMARY_SPEC,
        "primary_df": {mk: float(fits_hist[mk]["models"][PRIMARY_SPEC]["df"]) for mk in ["total", "spread"]},
    }
    log(f"F3 mapped tickers={len(m2):,}/{len(meta):,} games={summary['mapped_games']} "
        f"dates={summary['mapped_dates']} map={mapping_counts} alt={summary['alt_tickers']:,} "
        f"agree={agree_all}")
    return m2, summary


def run_f3_eval(m2, coverage):
    log("evaluating F3 Dec-2026 real Kalshi asks (35-65c alt rungs, exact ceil fee) ...")
    cells = {}
    formal = []
    for trig in TRIGGERS:
        for market in ["total", "spread"]:
            for side in SIDES:
                mk_market = (m2["is_total"] if market == "total" else ~m2["is_total"]).to_numpy(bool)
                ask_col = "yes_ask" if side == "yes" else "no_ask"
                hit_col = "hit_yes" if side == "yes" else "hit_no"
                ask = pd.to_numeric(m2[ask_col], errors="coerce").to_numpy(float)
                mask = (mk_market & m2["is_alt"].fillna(False).to_numpy(bool)
                        & m2[trig].fillna(False).to_numpy(bool)
                        & np.isfinite(ask) & (ask >= 0.35 - 1e-12) & (ask <= 0.65 + 1e-12)
                        & m2["game_id_s"].notna().to_numpy())
                sub = m2[mask].copy()
                key = f"{trig}|{market}|{side}"
                if len(sub) == 0:
                    rec = {"trigger": trig, "market": market, "side": side, "band": [0.35, 0.65],
                           "n": 0, "n_games": 0, "n_dates": 0, "insufficient": True}
                    cells[key] = rec
                    formal.append({"id": f"F3|{market}|{trig}|{side}|roi", "fold": "F3",
                                   "market": market, "trigger": trig, "band": "35_65",
                                   "model": PRIMARY_SPEC, "metric": "roi", "n": 0,
                                   "n_games": 0, "n_dates": 0, "delta": None,
                                   "ci_gid": [None, None], "ci_date": [None, None], "p_raw": 1.0})
                    continue
                a = sub[ask_col].to_numpy(float)
                y = sub[hit_col].to_numpy(float)
                fee = taker_fee_ceil(a)
                profit = y - a - fee
                cap = a + fee
                r = boot_roi(profit, cap, sub["game_id_s"].astype(str).to_numpy(),
                             sub["sd"].astype(str).to_numpy(),
                             seed=SEED + 9000 + len(formal) * 19)
                p_raw = r.get("p_le0_cons")
                rec = {"trigger": trig, "market": market, "side": side, "band": [0.35, 0.65],
                       "n": int(len(sub)), "n_games": int(sub["game_id_s"].nunique()),
                       "n_dates": int(sub["sd"].nunique()), "mean_ask": float(np.mean(a)),
                       "hit_rate": float(np.mean(y)), "roi": r["roi"],
                       "ci_gid": r["ci_gid"], "ci_date": r["ci_date"],
                       "p_le0_gid": r["p_le0_gid"], "p_le0_date": r["p_le0_date"],
                       "p_le0_cons": p_raw}
                cells[key] = rec
                formal.append({"id": f"F3|{market}|{trig}|{side}|roi", "fold": "F3",
                               "market": market, "trigger": trig, "band": "35_65",
                               "model": PRIMARY_SPEC, "metric": "roi", "n": rec["n"],
                               "n_games": rec["n_games"], "n_dates": rec["n_dates"],
                               "delta": rec["roi"], "ci_gid": rec["ci_gid"],
                               "ci_date": rec["ci_date"],
                               "p_raw": p_raw if p_raw is not None else 1.0})
    # probability diagnostics vs real ask
    prob_diag = {}
    prim = m2[m2["is_alt"].fillna(False) & m2["p_model_yes"].notna()
              & pd.to_numeric(m2["yes_ask"], errors="coerce").notna()].copy()
    for tag, fmask in [
        ("all_mapped_alt_yes", np.ones(len(prim), dtype=bool)),
        ("trigger_union_alt_yes_35_65", (prim["slow_x_press"] | prim["tempo_press_hi"]
                                          | prim["tempo_clash_hi"] | prim["press_hi"]).to_numpy(bool)
         & pd.to_numeric(prim["yes_ask"], errors="coerce").between(0.35, 0.65).to_numpy(bool)),
    ]:
        sb = prim[fmask]
        if len(sb) >= 10:
            r = boot_two_metrics(sb["y_yes"].to_numpy(float),
                                 sb["p_model_yes"].to_numpy(float),
                                 pd.to_numeric(sb["yes_ask"], errors="coerce").to_numpy(float),
                                 sb["game_id_s"].astype(str).to_numpy(),
                                 sb["sd"].astype(str).to_numpy(), seed=SEED + 12000 + len(prob_diag) * 3)
            r["n_games"] = int(sb["game_id_s"].nunique())
            r["n_dates"] = int(sb["sd"].nunique())
            prob_diag[tag] = r
        else:
            prob_diag[tag] = {"n": int(len(sb))}
    summary = {
        "prob_diag": prob_diag,
        "primary_panel_rows": int(len(prim)),
        "primary_panel_dates": int(prim["sd"].nunique()) if len(prim) else 0,
        "primary_panel_games": int(prim["game_id_s"].nunique()) if len(prim) else 0,
        "band35_65_counts_alt": {
            k: int(v.get("n", 0)) for k, v in cells.items()
        },
    }
    log(f"F3 taker arms={len(formal)}; primary panel rows={len(prim):,} "
        f"(games={summary['primary_panel_games']}, dates={summary['primary_panel_dates']})")
    return cells, formal, summary, prim


# ---------------------------------------------------------------------------
# Maker fill-conditional simulation (shadow_sim via maker_fill_simulator)
# ---------------------------------------------------------------------------
def run_shadow_maker(gm27, meta, cuts):
    log("maker fill-conditional simulation via maker_fill_simulator.py on shadow_sim.parquet ...")
    out = {"shadow_dates": [], "cells": {}, "note": (
        "Diagnostic maker sim; shadow_sim has 10 NCAAB dates (<15), so no maker ROI/EDGE claim. "
        "Fill-conditional adverse selection priced via strict min ask <= L at bid and bid+1c.")}
    try:
        sys.path.insert(0, HERE)
        import maker_fill_simulator as MS
        sh = MS.standardize_shadow_cache(SHADOW_SIM)
        sh["spread"] = pd.to_numeric(sh["spread"], errors="coerce")
        sh["minutes_to_tip"] = pd.to_numeric(sh["minutes_to_tip"], errors="coerce")
        sh["hit"] = pd.to_numeric(sh["hit"], errors="coerce").fillna(0).astype(int)
        sh["slate_date"] = sh["slate_date"].astype(str)
        sh["gid_sh"] = sh["gid"].astype(str)
        nca = sh[(sh["sport"].astype(str).str.upper() == "NCAAB")
                 & (sh["series"].astype(str).isin(F3_SERIES))
                 & (sh["spread"] <= SPREAD_MAX + 1e-6)
                 & (sh["minutes_to_tip"] > 0)].copy()
        out["shadow_ncaab_rows"] = int(len(nca))
        if len(nca) == 0:
            return out
        out["shadow_dates"] = sorted(nca["slate_date"].unique().tolist())
        out["shadow_games"] = int(nca["gid_sh"].nunique())
        files = sorted(glob.glob(os.path.join(QUOTE_LOG, "*.parquet")))
        farr = "[" + ",".join("'" + f + "'" for f in files) + "]"
        tks = sorted(nca["ticker"].astype(str).unique().tolist())
        con = duckdb.connect()
        con.execute("SET threads=2")
        tdf = con.execute(f"""
            SELECT ticker, max(line) line, max(game_key) game_key, max(game_id) game_id,
                   max(main_line_rank) main_line_rank,
                   max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) sd
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ('KXNCAAMBTOTAL','KXNCAAMBSPREAD')
              AND ticker IN (SELECT unnest(?::VARCHAR[]))
            GROUP BY ticker
        """, [tks]).df()
        con.close()
        meta_tk = meta[["ticker", "game_key", "game_id", "main_line_rank", "sd", "line", "series"]] \
            .drop_duplicates("ticker")
        nca = nca.merge(tdf.drop(columns=["game_key", "game_id", "sd", "line", "main_line_rank"],
                                 errors="ignore"), on="ticker", how="left")
        nca = nca.merge(meta_tk, on="ticker", how="left", suffixes=("", "_m"))
        if "line" not in nca.columns or nca["line"].isna().all():
            nca["line"] = pd.to_numeric(nca["ticker"].astype(str).str.split("-").str[-1],
                                        errors="coerce") - 0.5
        nca["line"] = pd.to_numeric(nca["line"], errors="coerce")
        nca["main_line_rank"] = pd.to_numeric(nca.get("main_line_rank"), errors="coerce")
        nca["is_alt"] = nca["main_line_rank"] > 1.0
        nca["is_total"] = nca["series"] == "KXNCAAMBTOTAL"
        # map gid_sh -> cbb 2026-27 game_id via hints from panel ticker meta
        hints = (meta.dropna(subset=["game_id"])
                 .assign(game_id=lambda d: d["game_id"].astype(str))
                 .groupby("game_key")["game_id"].first().to_dict())
        fake_meta = pd.DataFrame({
            "game_key": sorted(nca["gid_sh"].unique()),
        })
        fake_meta["game_id"] = fake_meta["game_key"].map(hints)
        mp = map_f3_games(fake_meta, gm27).rename(columns={"game_key": "gid_sh"})
        nca = nca.merge(mp, on="gid_sh", how="left")
        gcols = [c for c in ["game_id_s", "et", "spread_line", "total_line", "slow_pace",
                             "slow_opp_press", "slow_press_idx", "tempo_clash", "press_exposure",
                             "press_max", "press_diff", "pace_diff", "tov_care_diff",
                             "slow_press_signed", "steal_match", "steal_diff", "tov_pressure_diff",
                             "tov_pressure", "pace_vol_5", "close_rate", "abs_spread",
                             "total_vs_form", "ot_rate", "pace_x_press_vol", "press_steal_match",
                             "press_top_match", "tov_pressure_x_slowpace", "press_x_close",
                             "press_x_abs_spread", "press_x_total_vs_form",
                             "slow_press_x_abs_spread", "press_x_ot_rate", "press_x_mismatch",
                             "tov_pressure_x_mismatch", "press_paint_match", "tempo_press_vol",
                             "press_diff_x_abs_spread", "slow_press_signed_x_close",
                             "home_name", "away_name", "home_abbr", "away_abbr", "main_line_rank"]
                 if c in gm27.columns]
        nca = nca.merge(gm27[gcols].drop_duplicates("game_id_s"),
                        left_on="mapped_game_id", right_on="game_id_s", how="left", suffixes=("", "_g27"))
        if "game_id_s" not in nca.columns and "mapped_game_id" in nca.columns:
            nca["game_id_s"] = nca["mapped_game_id"]
        if "mapped_game_id" in nca.columns:
            nca["game_id_s"] = nca.get("game_id_s", nca["mapped_game_id"]).fillna(nca["mapped_game_id"])
        nca = apply_triggers(nca, cuts)
        nca["gid"] = nca["game_id_s"].fillna(nca["gid_sh"]).astype(str)
        out["shadow_mapped_rows"] = int(nca["mapped_game_id"].notna().sum()) \
            if "mapped_game_id" in nca.columns else 0
        out["shadow_mapping_counts"] = {str(k): int(v) for k, v in mp["method"].value_counts().to_dict().items()}
        for trig in TRIGGERS:
            for market in ["total", "spread"]:
                for side in SIDES:
                    mk_market = (nca["is_total"] if market == "total" else ~nca["is_total"]).to_numpy(bool)
                    askarr = pd.to_numeric(nca["ask"], errors="coerce").to_numpy(float)
                    mask = (mk_market & nca["is_alt"].fillna(False).to_numpy(bool)
                            & nca[trig].fillna(False).to_numpy(bool)
                            & (nca["side"].astype(str).str.lower() == side).to_numpy(bool)
                            & np.isfinite(askarr) & (askarr >= 0.35 - 1e-12) & (askarr <= 0.65 + 1e-12))
                    sub = nca[mask].copy()
                    key = f"{trig}|{market}|{side}"
                    if len(sub) == 0:
                        out["cells"][key] = {"n": 0, "insufficient": True}
                        continue
                    co = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                          "n_dates": int(sub["slate_date"].nunique()),
                          "n_fills_bid": int(pd.to_numeric(sub["fill_bid"], errors="coerce").fillna(0).sum()),
                          "n_fills_1c": int(pd.to_numeric(sub["fill_1c"], errors="coerce").fillna(0).sum())}
                    for tag, lim, fill in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
                        try:
                            st = MS.cell_stats(sub, lim, fill, B=B_BOOT,
                                               seed=SEED + 15000 + len(out["cells"]) * 11 + (0 if tag == "bid" else 1),
                                               include_date=True)
                        except Exception as e:
                            co[tag] = {"error": str(e)}
                            continue
                        if st is None:
                            continue
                        pt = st["point"]
                        co[tag] = {
                            "point": {kk: pt.get(kk) for kk in
                                      ["n", "n_fill", "fill_rate", "y_all", "y_fill",
                                       "adverse_vs_all", "roi_fill_ceil", "tail_bust_rate"]},
                            "ci_gid": {kk: (st.get("ci_gid") or {}).get(kk) for kk in
                                       ["roi_fill_ceil", "adverse_vs_all", "y_fill"]},
                            "ci_date": {kk: (st.get("ci_date") or {}).get(kk) for kk in
                                        ["roi_fill_ceil", "adverse_vs_all", "y_fill"]},
                            "p_roi_fill_pos_gid": (st.get("ci_gid") or {}).get("p_roi_fill_pos"),
                            "p_roi_fill_pos_date": (st.get("ci_date") or {}).get("p_roi_fill_pos"),
                        }
                    out["cells"][key] = co
        log(f"shadow NCAAB rows={len(nca)} mapped={out.get('shadow_mapped_rows')} "
            f"dates={len(out['shadow_dates'])} active={sum(1 for c in out['cells'].values() if c.get('n', 0) > 0)}")
        return out
    except Exception as e:
        out["error"] = str(e)
        return out


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute
# ---------------------------------------------------------------------------
def run_frozen_eval(prim):
    fsum = {"preds_rows": 0, "variant": VARIANT}
    blind_summary = None
    tmp_csv = os.path.join(HERE, f"_fbq538_tmp_preds.csv")
    tmp_eval = os.path.join(HERE, f"_fbq538_tmp_eval.json")
    tmp_claim = os.path.join(HERE, f"_fbq538_tmp_claim.json")
    try:
        if prim is None or len(prim) < 40:
            fsum["error"] = f"primary rows {0 if prim is None else len(prim)} < 40"
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(prim["hit_yes"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(prim["yes_ask"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(prim["p_model_yes"], errors="coerce").clip(1e-6, 1 - 1e-6).to_numpy(float),
            "date": prim["sd"].astype(str).to_numpy(),
            "gid": prim["game_id_s"].astype(str).to_numpy(),
            "split": "F3_WF_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", tmp_csv,
               "--study-id", STUDY, "--variant-id", VARIANT,
               "--family", FAMILY, "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
               "--no-log", "--out", tmp_eval]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(tmp_eval):
            raw = json.load(open(tmp_eval))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss_market", "roi_post_fee",
                    "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0", "n_clusters"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(tmp_claim, "w"))
            bcmd = ["python3", BLIND_RECOMPUTE, "--preds", tmp_csv,
                    "--claimed", tmp_claim, "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in
                                 ["result", "tol", "n_recomputed", "split", "comparisons",
                                  "blocks", "notes"] if k in bj}
            fsum["blind_result"] = (blind_summary or {}).get("result")
            fsum["blind_n"] = (blind_summary or {}).get("n_recomputed")
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (tmp_csv, tmp_eval, tmp_claim):
            try:
                if os.path.exists(pth):
                    os.unlink(pth)
            except Exception:
                pass
        log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------
def finalize_formal(formal):
    pvals = [r.get("p_raw") for r in formal]
    qb = bh_adjust(pvals)
    qh = holm_adjust(pvals)
    for r, a, b in zip(formal, qb, qh):
        r["q_bh"] = None if not np.isfinite(a) else float(a)
        r["q_holm"] = None if not np.isfinite(b) else float(b)
    return formal


def compute_gates(hist_formal, f3_formal, cov, f3_out, shadow):
    combined = finalize_formal(hist_formal + f3_formal)
    n_hist = len(hist_formal)
    by_id = {r["id"]: r for r in combined}
    cov_gate = bool(cov.get("full_f3_coverage_gate", False))

    def prob_pass(fold, market, trig, band, metric, model=PRIMARY_SPEC):
        r = by_id.get(f"{fold}|{market}|{trig}|{band}|{model}|{metric}")
        if r is None:
            return False
        ci_g = r.get("ci_gid") or [None, None]
        ci_d = r.get("ci_date") or [None, None]
        return bool(r.get("delta") is not None and r["delta"] < 0
                    and ci_g[0] is not None and ci_g[1] is not None and ci_g[1] < 0
                    and ci_d[0] is not None and ci_d[1] is not None and ci_d[1] < 0
                    and r.get("q_bh") is not None and r["q_bh"] <= 0.05)

    def f3_arm_pass(trig, market, side):
        c = (f3_out.get("cells") or {}).get(f"{trig}|{market}|{side}", {})
        if len(c) == 0 or c.get("insufficient"):
            return False
        r = by_id.get(f"F3|{market}|{trig}|{side}|roi")
        if r is None:
            return False
        ci_g = r.get("ci_gid") or [None, None]
        ci_d = r.get("ci_date") or [None, None]
        return bool(r.get("delta") is not None and r["delta"] > 0
                    and ci_g[0] is not None and ci_g[0] > 0
                    and ci_d[0] is not None and ci_d[0] > 0
                    and r.get("q_bh") is not None and r["q_bh"] <= 0.05
                    and (r.get("n") or 0) >= MIN_ROI_N
                    and (r.get("n_dates") or 0) >= 15)

    maker_tests = []
    for key, c in (shadow.get("cells") or {}).items():
        if c.get("n", 0) == 0:
            continue
        for tag in ["bid", "bid1c"]:
            blk = c.get(tag) or {}
            pg = blk.get("p_roi_fill_pos_gid")
            pd_ = blk.get("p_roi_fill_pos_date")
            vals = [x for x in [pg, pd_] if x is not None]
            p_raw = float(max(vals)) if vals else 1.0
            pt = blk.get("point") or {}
            maker_tests.append({"cell": key, "tag": tag, "n": c.get("n"),
                                "n_games": c.get("n_games"), "n_dates": c.get("n_dates"),
                                "n_fill": pt.get("n_fill"), "p_raw": p_raw,
                                "ci_gid": (blk.get("ci_gid") or {}).get("roi_fill_ceil"),
                                "ci_date": (blk.get("ci_date") or {}).get("roi_fill_ceil"),
                                "roi_fill_ceil": pt.get("roi_fill_ceil"),
                                "adverse_vs_all": pt.get("adverse_vs_all")})
    qm = bh_adjust([m["p_raw"] for m in maker_tests]) if maker_tests else []
    for m, q in zip(maker_tests, qm):
        m["q_bh"] = None if not np.isfinite(q) else float(q)
    maker_roi_pass = False
    for m in maker_tests:
        cg = m.get("ci_gid") or [None, None]
        cd = m.get("ci_date") or [None, None]
        if (m.get("roi_fill_ceil") is not None and m["roi_fill_ceil"] > 0
                and cg[0] is not None and cg[0] > 0 and cd[0] is not None and cd[0] > 0
                and m.get("q_bh") is not None and m["q_bh"] <= 0.05
                and (m.get("n_dates") or 0) >= 15 and (m.get("n_fill") or 0) >= MIN_ROI_N):
            maker_roi_pass = True
    as_pass = bool(maker_roi_pass and any(
        (m.get("adverse_vs_all") is not None and abs(m["adverse_vs_all"]) < 0.01)
        for m in maker_tests))

    deploy_cells, edge_cells, cell_detail = [], [], {}
    for market in ["total", "spread"]:
        for trig in TRIGGERS:
            for band, lo, hi in BANDS:
                ok_f1_b = prob_pass("F1", market, trig, band, "d_brier")
                ok_f1_l = prob_pass("F1", market, trig, band, "d_ll")
                ok_f2_b = prob_pass("F2", market, trig, band, "d_brier")
                ok_f2_l = prob_pass("F2", market, trig, band, "d_ll")
                ok_prob = bool(ok_f1_b and ok_f1_l and ok_f2_b and ok_f2_l)
                ok_f3 = any(f3_arm_pass(trig, market, s) for s in SIDES) if cov_gate else False
                key = f"{market}|{trig}|{band}"
                if ok_prob:
                    deploy_cells.append(key)
                if ok_prob and ok_f3:
                    edge_cells.append(key)
                cell_detail[key] = {"F1_d_brier": ok_f1_b, "F1_d_ll": ok_f1_l,
                                    "F2_d_brier": ok_f2_b, "F2_d_ll": ok_f2_l,
                                    "prob_pass": ok_prob, "F3_taker_pass": ok_f3,
                                    "F3_arms_pass": [s for s in SIDES if f3_arm_pass(trig, market, s)]}
    EDGE = bool(len(edge_cells) > 0 and cov_gate)
    DEPLOYABLE_FIX = bool(len(deploy_cells) > 0 or as_pass)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    gate = {
        "coverage_gate": cov_gate,
        "EDGE": EDGE,
        "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "verdict": verdict,
        "deploy_cells": deploy_cells,
        "edge_cells": edge_cells,
        "cell_detail": cell_detail,
        "maker_roi_pass": bool(maker_roi_pass),
        "maker_as_pass": bool(as_pass),
        "n_formal_tests": int(len(combined)),
        "n_formal_hist": int(n_hist),
        "n_formal_f3": int(len(f3_formal)),
        "bh_le_005": int(sum(1 for r in combined if (r.get("q_bh") or 1.0) <= 0.05)),
        "holm_le_005": int(sum(1 for r in combined if (r.get("q_holm") or 1.0) <= 0.05)),
        "maker_tests": maker_tests,
    }
    return gate, combined


# ---------------------------------------------------------------------------
# Report writers
# ---------------------------------------------------------------------------
def fmt(x, nd=4):
    if x is None:
        return "-"
    try:
        xv = float(x)
        if not math.isfinite(xv):
            return "-"
        return f"{xv:.{nd}f}"
    except Exception:
        return str(x)


def pct(x, nd=2):
    if x is None:
        return "-"
    try:
        xv = float(x)
        if not math.isfinite(xv):
            return "-"
        return f"{100.0 * xv:+.{nd}f}%"
    except Exception:
        return str(x)


def fmt_ci(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def pct_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{pct(ci[0])}, {pct(ci[1])}]"


def write_reports(result):
    js = sanitize(result)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(js, fh, indent=2, allow_nan=False)
    meta = result["hist_meta"]
    cov = result["coverage"]
    f3s = result["f3"]["summary"]
    gate = result["gate"]
    hist_cells = result["hist_cells"]
    creative = result["creative_wf"]
    realask = result["hist_realask"]
    shadow = result["shadow"]
    frozen = result["frozen"]
    by_id = {r["id"]: r for r in result["formal"]}
    L = []
    L.append("# FBQ-538: NCAAB Hidden Locks (35-65c) - Tempo-Mismatch x Full-Court Turnover-Press Rate")
    L.append("")
    L.append("## Verdict")
    L.append(f"- **verdict: {gate['verdict']}** (research only; zero live wiring; no bets).")
    L.append(f"- EDGE flag: {gate['EDGE']}; DEPLOYABLE_FIX flag: {gate['DEPLOYABLE_FIX']}; "
             f"coverage gate: {gate['coverage_gate']}; formal tests: {gate['n_formal_tests']} "
             f"(hist {gate['n_formal_hist']}, F3 {gate['n_formal_f3']}); BH q<=0.05: {gate['bh_le_005']}; "
             f"Holm q<=0.05: {gate['holm_le_005']}.")
    L.append("")
    L.append("## Hypothesis")
    L.append("Slow-tempo teams facing high-turnover full-court press opponents produce skewed "
             "blowout/scoring variance regimes that constant-sigma NCAAB alt ladders misprice. "
             "Causal tempo-clash and turnover-press indices (strictly earlier ET-date team-box priors) "
             "tested on KXNCAAMBTOTAL + KXNCAAMBSPREAD 35-65c alt rungs vs B1_market_close / real Kalshi asks.")
    L.append("")
    L.append("## Data, split and guardrails")
    L.append(f"- Historical causal dataset: {meta['n_games']:,} NCAAB games with closing lines; seasons "
             f"{meta['seasons']}; ET dates {meta['date_min']}..{meta['date_max']}; closing totals odds "
             f"nonnull={fmt(meta['closing_total_odds_nonnull'], 3)}, spread odds nonnull="
             f"{fmt(meta['closing_spread_odds_nonnull'], 3)}.")
    L.append(f"- F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; "
             f"pre-registered trigger cutoffs fitted on F1 train (2023-24): {meta['cutoffs']}; "
             f"reference constants ref_pace={fmt(meta['ref_pace'], 2)}, ref_press={fmt(meta['ref_press'], 4)}.")
    L.append(f"- F3 Dec-2026 real Kalshi asks (ET slate_date via America/New_York; Nov 28-29 excluded; "
             f"spread <= {SPREAD_MAX}; exact ceil taker fee {TAKER_RATE}; DNP/void excluded; zero "
             f"translated_main_fair rows).")
    L.append(f"- F3 coverage: quote_time_log files={cov['quote_time_log']['n_files']}, "
             f"rows={cov['quote_time_log']['rows']:,}, unique legs={cov['quote_time_log']['unique_legs']:,}, "
             f"unique games={cov['quote_time_log']['unique_games']:,}, ET dates={cov['quote_time_log']['et_dates']} "
             f"({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results.jsonl "
             f"rows={cov['results_jsonl']['n_rows']:,} over {cov['results_jsonl']['unique_settled_dates']} "
             f"settled ET dates; full_f3_coverage_gate={cov['full_f3_coverage_gate']}.")
    L.append(f"- F3 settled tickers (both series)={f3s['total_settled_tickers']:,}, game_keys={f3s['total_game_keys']}, "
             f"mapped tickers={f3s['mapped_tickers']:,}, mapped games={f3s['mapped_games']}, mapped dates="
             f"{f3s['mapped_dates']}, alt tickers={f3s['alt_tickers']:,}, mapping={f3s['mapping_counts_game_keys']}, "
             f"outcome_agreement={fmt(f3s['outcome_agreement_all'], 4)}, date_match_frac={fmt(f3s['date_match_frac'], 3)}; "
             f"panel={cov.get('f3_series_panel', {})} (unsettled/void/DNP excluded).")
    L.append(f"- F3 mapped trigger game/date counts (alt settled): games={f3s['trigger_mapped_game_counts']}, "
             f"dates={f3s['trigger_mapped_date_counts']}.")
    L.append("")
    L.append("## Models and B1_market_close baseline")
    L.append("- B1_market_close: closing total/spread line + closing American-odds de-vig shift + constant "
             "Student-t scale/df fitted on train fold only (anchored location). Primary model = "
             "TEMPO_PRESS_BOTH (anchored location + tempo-clash/turnover-press location and scale adjustment).")
    for fold in ["F1", "F2"]:
        fm = result["hist_fits"][fold]["fold_info"]["markets"]
        L.append(f"- {fold}: total B1 sigma={fmt(fm['total']['sigma_b'], 3)} df={fmt(fm['total']['df_b'], 2)}; "
                 f"spread B1 sigma={fmt(fm['spread']['sigma_b'], 3)} df={fmt(fm['spread']['df_b'], 2)}.")
    fm3 = result["hist_fits"]["F1"]["fold_info"]["markets"]
    L.append(f"- F3 final fit (2023-24..2025-26): total B1 sigma={fmt(f3s['b1_sigma']['total'], 3)} "
             f"df={fmt(f3s['b1_df']['total'], 2)}, primary df={fmt(f3s['primary_df']['total'], 2)}; "
             f"spread B1 sigma={fmt(f3s['b1_sigma']['spread'], 3)} df={fmt(f3s['b1_df']['spread'], 2)}, "
             f"primary df={fmt(f3s['primary_df']['spread'], 2)}.")
    L.append("- Pre-registered ablations: DRIFT_ONLY (intercept-only vs B1), TEMPO_PRESS_LOC (location only), "
             "TEMPO_PRESS_SIG (scale only), TEMPO_PRESS_BOTH (primary), T2735U_CREATIVE (creative PBP/DuckDB "
             "candidate variables + invented interactions).")
    L.append("")
    L.append("## Historical OOS F1/F2 vs B1_market_close (primary TEMPO_PRESS_BOTH, 35-65c cells)")
    L.append("| fold | market | trigger | band | n | d_brier | CI_gid | CI_date | q_bh | d_ll | q_bh_ll |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for fold in ["F1", "F2"]:
        for market in ["total", "spread"]:
            for trig in TRIGGERS:
                for band, _, _ in BANDS:
                    c = next((x for x in hist_cells if x["fold"] == fold and x["model"] == PRIMARY_SPEC
                              and x["market"] == market and x["trigger"] == trig and x["band"] == band), None)
                    if c is None:
                        continue
                    rb = by_id.get(f"{fold}|{market}|{trig}|{band}|{PRIMARY_SPEC}|d_brier", {})
                    rl = by_id.get(f"{fold}|{market}|{trig}|{band}|{PRIMARY_SPEC}|d_ll", {})
                    L.append(f"| {fold} | {market} | {trig} | {band} | {c.get('n')} | "
                             f"{fmt(c.get('d_brier'), 6)} | {fmt_ci((c.get('ci_gid') or {}).get('d_brier'), 6)} | "
                             f"{fmt_ci((c.get('ci_date') or {}).get('d_brier'), 6)} | {fmt(rb.get('q_bh'), 4)} | "
                             f"{fmt(c.get('d_ll'), 6)} | {fmt(rl.get('q_bh'), 4)} |")
    L.append("")
    L.append("### Ablations (F1/F2, 35-65c, all triggers/markets)")
    L.append("| model | fold | market | trigger | n | d_brier | CI_gid | q_bh | d_ll | q_bh_ll |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for model in ["DRIFT_ONLY", "TEMPO_PRESS_LOC", "TEMPO_PRESS_SIG", "T2735U_CREATIVE"]:
        for c in hist_cells:
            if c["model"] != model:
                continue
            rb = by_id.get(f"{c['fold']}|{c['market']}|{c['trigger']}|{c['band']}|{c['model']}|d_brier", {})
            rl = by_id.get(f"{c['fold']}|{c['market']}|{c['trigger']}|{c['band']}|{c['model']}|d_ll", {})
            L.append(f"| {model} | {c['fold']} | {c['market']} | {c['trigger']} | {c.get('n')} | "
                     f"{fmt(c.get('d_brier'), 6)} | {fmt_ci((c.get('ci_gid') or {}).get('d_brier'), 6)} | "
                     f"{fmt(rb.get('q_bh'), 4)} | {fmt(c.get('d_ll'), 6)} | {fmt(rl.get('q_bh'), 4)} |")
    L.append("")
    L.append("### Creative t2735u candidate variables (WF univariate, top by p)")
    cred = sorted(creative, key=lambda r: (r.get("p_cons") if r.get("p_cons") is not None else 1.0))
    L.append("| market | fold | feature | n_high | n_low | delta | CI_gid | CI_date | p | q_bh |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for r in cred[:16]:
        L.append(f"| {r.get('market')} | {r.get('fold')} | {r.get('feature')} | {r.get('n_high')} | "
                 f"{r.get('n_low')} | {fmt(r.get('delta'), 3)} | {fmt_ci(r.get('ci_gid'), 3)} | "
                 f"{fmt_ci(r.get('ci_date'), 3)} | {fmt(r.get('p_cons'), 4)} | {fmt(r.get('q_bh'), 4)} |")
    L.append("")
    L.append("### Historical real-ask sensitivity (main-line book_game_contract ask, 2024-25/2025-26)")
    ra_a = realask.get("audit", {})
    L.append(f"- price_source={ra_a.get('price_source')}; translated_main_fair rows={ra_a.get('translated_main_fair_rows')}; "
             f"consensus_main rows={ra_a.get('consensus_main_rows')}; book_game_contract rows={ra_a.get('ncaab_total_rows')}; "
             f"median ask-fair={fmt(ra_a.get('ask_minus_fair_median'), 4)}; alt_dist values={ra_a.get('alt_dist_values')}; "
             f"note: {ra_a.get('note')}.")
    L.append("| season | side | trigger | n | mean_ask | hit_rate | ROI | CI_gid | CI_date | p_le0 |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for c in realask.get("cells", []):
        if c.get("n", 0) == 0:
            continue
        L.append(f"| {c['season']} | {c['side']} | {c['trigger']} | {c['n']} | {fmt(c.get('mean_ask'), 3)} | "
                 f"{fmt(c.get('hit_rate'), 3)} | {pct(c.get('roi'))} | {pct_ci(c.get('ci_gid'))} | "
                 f"{pct_ci(c.get('ci_date'))} | {fmt(c.get('p_le0_cons'), 4)} |")
    L.append("")
    L.append("## F3 Dec-2026 real Kalshi ask taker arms (35-65c alt rungs, net of exact ceil fee)")
    L.append("| trigger | market | side | n | games | dates | mean_ask | hit_rate | ROI | CI_gid | CI_date | p_le0 | q_bh |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for trig in TRIGGERS:
        for market in ["total", "spread"]:
            for side in SIDES:
                c = (result["f3"]["cells"]).get(f"{trig}|{market}|{side}", {})
                r = by_id.get(f"F3|{market}|{trig}|{side}|roi", {})
                if c.get("n", 0) == 0:
                    L.append(f"| {trig} | {market} | {side} | 0 | 0 | 0 | - | - | - | - | - | - | - |")
                    continue
                L.append(f"| {trig} | {market} | {side} | {c['n']} | {c['n_games']} | {c['n_dates']} | "
                         f"{fmt(c.get('mean_ask'), 3)} | {fmt(c.get('hit_rate'), 3)} | {pct(c.get('roi'))} | "
                         f"{pct_ci(c.get('ci_gid'))} | {pct_ci(c.get('ci_date'))} | "
                         f"{fmt(c.get('p_le0_cons'), 4)} | {fmt(r.get('q_bh'), 4)} |")
    L.append(f"- F3 probability diagnostics vs real ask: {f3s['prob_diag']}.")
    fm_ = frozen.get("metrics", {})
    L.append(f"- Frozen evaluator primary F3 alt panel: rows={frozen.get('preds_rows')}, variant={frozen.get('variant')}, "
             f"n={fm_.get('n')}, hit_rate={fmt(fm_.get('hit_rate'), 4)}, brier_model={fmt(fm_.get('brier_model'), 5)}, "
             f"brier_market={fmt(fm_.get('brier_market'), 5)}, log_loss={fmt(fm_.get('log_loss'), 5)}, "
             f"roi_post_fee={pct(fm_.get('roi_post_fee'))}, "
             f"roi_ci_cluster={pct_ci(fm_.get('roi_post_fee_boot95_cluster'))}; "
             f"blind_result={frozen.get('blind_result')}, blind_n={frozen.get('blind_n')}.")
    L.append("")
    L.append("## Maker fill-conditional simulation (shadow_sim.parquet)")
    L.append(f"- shadow NCAAB both-series rows={shadow.get('shadow_ncaab_rows')}, "
             f"dates={len(shadow.get('shadow_dates', []))}, games={shadow.get('shadow_games')}, "
             f"mapped rows={shadow.get('shadow_mapped_rows')}, mapping={shadow.get('shadow_mapping_counts')}; "
             f"maker ROI pass={gate['maker_roi_pass']}, maker AS pass={gate['maker_as_pass']}; note: {shadow.get('note')}.")
    active_mk = [(k, v) for k, v in (shadow.get("cells") or {}).items() if v.get("n", 0) > 0]
    if active_mk:
        mx_n = max(v.get("n", 0) for _, v in active_mk)
        mx_fill = max(max(v.get("n_fills_bid", 0), v.get("n_fills_1c", 0)) for _, v in active_mk)
        mx_dates = max(v.get("n_dates", 0) for _, v in active_mk)
        L.append(f"- Active maker diagnostic cells are tiny (max n={mx_n}, max fills={mx_fill}, max dates={mx_dates}): "
                 f"fill-conditional adverse selection (`adverse_vs_all`) and ROI CIs are wide/undefined; all cells "
                 f"fail the required 15-ET-date and n_fill>=20 gate, so no maker ROI/EDGE claim is made even where "
                 f"a diagnostic bootstrap p-value is small.")
        L.append("| cell | n | dates | n_fill_bid | roi_fill_bid | CI_gid | CI_date | adverse_vs_all |")
        L.append("|---|---|---|---|---|---|---|---|")
        for k, v in active_mk[:20]:
            blk = v.get("bid") or {}
            pt = blk.get("point") or {}
            L.append(f"| {k} | {v.get('n')} | {v.get('n_dates')} | {v.get('n_fills_bid')} | "
                     f"{pct(pt.get('roi_fill_ceil'))} | {pct_ci((blk.get('ci_gid') or {}).get('roi_fill_ceil'))} | "
                     f"{pct_ci((blk.get('ci_date') or {}).get('roi_fill_ceil'))} | {fmt(pt.get('adverse_vs_all'), 4)} |")
    else:
        L.append("- No active maker cells with trigger overlap in shadow cache (zero filled rows).")
    L.append("")
    L.append("## Gate detail")
    L.append(f"- Market x trigger x band primary prob pass: {gate['deploy_cells'] or 'none'}; edge cells: "
             f"{gate['edge_cells'] or 'none'}.")
    L.append(f"- Per-cell pass flags: {gate['cell_detail']}.")
    L.append(f"- Maker tests (BH within maker diagnostic family): {gate['maker_tests']}.")
    L.append("")
    L.append("## Artifacts")
    L.append("- Script: `research/freebuff_runs/fbq538_ncaab_conference_tempo_turnover_press_35_65c_locks.py`")
    L.append("- Metrics: `research/freebuff_runs/fbq538_ncaab_conference_tempo_turnover_press_35_65c_locks.json`")
    L.append("- Report: `research/freebuff_runs/fbq538_ncaab_conference_tempo_turnover_press_35_65c_locks.md`")
    L.append("- Shared tools/inputs: `fbq469_strat_fbq457_ncaab_sequential_rollover_sizing.py`, "
             "`maker_fill_simulator.py`, `frozen_evaluator.py`, `blind_recompute.py`, "
             "`verify_study_evidence.py`, `fs_parlay_legs.parquet`, `fbq404_work/shadow_sim.parquet`.")
    L.append("- Read-only SQLite not opened; raw prediction temp dumps deleted after frozen/blind evals; "
             "no bets/APIs/secrets/live wiring/git commit/push.")
    L.append("")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))
    log(f"wrote {OUT_JSON} and {OUT_MD}")


def append_master_summary(result):
    gate = result["gate"]
    cov = result["coverage"]
    f3s = result["f3"]["summary"]
    frozen = result["frozen"]
    fmt_ = frozen.get("metrics", {})
    title = "## FBQ-538 verified summary (2026-12-25)"
    try:
        old = open(MASTER_MD, encoding="utf-8").read()
    except Exception:
        old = ""
    if title in old:
        log("MASTER_FINDINGS already contains FBQ-538 verified summary; skip duplicate append")
        return False
    best_roi = None
    for k, c in (result["f3"]["cells"] or {}).items():
        if c.get("roi") is not None and (best_roi is None or c["roi"] > best_roi[1]):
            best_roi = (k, c["roi"])
    lines = [
        title,
        (f"1. **Verdict:** **{gate['verdict']}** (EDGE={gate['EDGE']}, DEPLOYABLE_FIX={gate['DEPLOYABLE_FIX']}); "
         f"NCAAB tempo-mismatch x full-court turnover-press -> KXNCAAMBTOTAL + KXNCAAMBSPREAD 35-65c alt rungs; "
         f"formal tests={gate['n_formal_tests']} (hist={gate['n_formal_hist']}, F3={gate['n_formal_f3']}), "
         f"BH q<=0.05={gate['bh_le_005']}, Holm q<=0.05={gate['holm_le_005']}; B=2000 gid/ET-date clustered bootstrap."),
        (f"2. **Coverage/guardrails:** F1/F2 real closing lines + de-vig odds vs B1_market_close (zero "
         f"translated_main_fair; book_game_contract sensitivity translated_main_fair="
         f"{result['hist_realask'].get('audit', {}).get('translated_main_fair_rows')}); F3 quote_time_log "
         f"legs={cov['quote_time_log']['unique_legs']:,} over {cov['quote_time_log']['et_dates']} ET dates "
         f"(results={cov['results_jsonl']['n_rows']:,}), gate={cov['full_f3_coverage_gate']}; F3 settled mapped "
         f"tickers={f3s['mapped_tickers']:,}/{f3s['total_settled_tickers']:,}, games={f3s['mapped_games']}, "
         f"dates={f3s['mapped_dates']}, alt tickers={f3s['alt_tickers']:,}; Nov 28-29 excluded."),
        (f"3. **F1/F2 OOS vs B1_market_close:** primary TEMPO_PRESS_BOTH market x trigger x band cells passing "
         f"both metrics both folds (clustered 95% CI + BH q<=0.05)={len(gate['deploy_cells'])}; ablations "
         f"DRIFT_ONLY/TEMPO_PRESS_LOC/TEMPO_PRESS_SIG/T2735U_CREATIVE tested; creative t2735u features WF-tested; "
         f"best F3 taker arm={best_roi[0] if best_roi else 'none'} ROI={pct(best_roi[1]) if best_roi else '-'}."),
        (f"4. **F3 Dec-2026 real Kalshi asks:** spread<=0.05, exact ceil taker fee 0.07, DNP/void excluded; "
         f"taker arms passing both gid/date clusters + 15-date gate="
         f"{sum(1 for c in gate['cell_detail'].values() if c.get('F3_taker_pass'))}; maker sim via "
         f"maker_fill_simulator.py on fbq404_work/shadow_sim.parquet "
         f"(NCAAB rows={result['shadow'].get('shadow_ncaab_rows')}, dates={len(result['shadow'].get('shadow_dates', []))}<15, "
         f"maker pass={gate['maker_roi_pass']}, AS pass={gate['maker_as_pass']}); frozen_evaluator primary F3 alt "
         f"rows={frozen.get('preds_rows')}, blind={frozen.get('blind_result')}, roi_post_fee="
         f"{pct(fmt_.get('roi_post_fee'))}; temp prediction dumps deleted."),
        ("5. **Artifacts:** `research/freebuff_runs/fbq538_ncaab_conference_tempo_turnover_press_35_65c_locks.py`, "
         "`research/freebuff_runs/fbq538_ncaab_conference_tempo_turnover_press_35_65c_locks.json`, "
         "`research/freebuff_runs/fbq538_ncaab_conference_tempo_turnover_press_35_65c_locks.md`, this 5-line append; "
         "read-only research only; no SQLite writes/live wiring/API/secrets/bets/git push."),
    ]
    with open(MASTER_MD, "a", encoding="utf-8") as fh:
        if old and not old.endswith("\n"):
            fh.write("\n")
        fh.write("\n".join(lines) + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")
    return True


def guard_no_overwrite():
    rels = [os.path.relpath(OUT_MD, ROOT), os.path.relpath(OUT_JSON, ROOT)]
    try:
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch"] + rels,
                           capture_output=True, text=True)
        if r.returncode == 0:
            print("NO_OVERWRITE_GUARD: target report JSON/MD is git-tracked; aborting.", flush=True)
            return False
    except Exception:
        pass
    return True


def main():
    import warnings
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    if not guard_no_overwrite():
        return 1
    gm, hist_meta = build_full_games()
    hist_cells, hist_formal, fit_store = run_hist_folds(gm)
    creative_wf = run_hist_creative_univariate(gm)
    coverage, meta = load_f3_panel()
    gm27 = build_gm27_et(gm)
    # final fits on all hist seasons 2023-24..2025-26 for F3
    hist_all = gm[gm["season_label"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    fits_hist = fit_fold_models(hist_all)
    for market in ["total", "spread"]:
        log(f"final {market}: B1 sigma={fits_hist[market]['sigma_b']:.3f} "
            f"df={fits_hist[market]['df_b']:.2f}; primary df="
            f"{fits_hist[market]['models'][PRIMARY_SPEC]['df']:.2f}")
    f3_panel, f3_summary = build_f3_eval_panel(meta, gm27, hist_meta["cutoffs"], fits_hist)
    f3_cells, f3_formal, f3_diag, prim = run_f3_eval(f3_panel, coverage)
    f3_summary.update(f3_diag)
    shadow = run_shadow_maker(gm27, meta, hist_meta["cutoffs"])
    frozen, blind = run_frozen_eval(prim)
    hist_realask = run_hist_realask_sensitivity(gm)
    gate, formal_all = compute_gates(hist_formal, f3_formal, coverage, {"cells": f3_cells}, shadow)
    result = {
        "study": STUDY, "variant": VARIANT, "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "verdict": gate["verdict"],
        "hist_meta": hist_meta,
        "hist_fits": {fold: {"fold_info": fi["fold_info"]} for fold, (fi, _) in fit_store.items()},
        "hist_cells": hist_cells,
        "creative_wf": creative_wf,
        "hist_realask": hist_realask,
        "coverage": coverage,
        "f3": {"summary": f3_summary, "cells": f3_cells},
        "shadow": shadow,
        "frozen": frozen,
        "blind": blind,
        "gate": gate,
        "formal": formal_all,
    }
    write_reports(result)
    v = subprocess.run(["python3", VERIFY_TOOL, OUT_JSON, "--min-n", "50"],
                       capture_output=True, text=True)
    log("verify_study_evidence exit=%d: %s" % (v.returncode, (v.stdout or v.stderr).strip()[:400]))
    if v.returncode == 0:
        append_master_summary(result)
    print(json.dumps(sanitize({
        "verdict": gate["verdict"], "EDGE": gate["EDGE"], "DEPLOYABLE_FIX": gate["DEPLOYABLE_FIX"],
        "coverage_gate": gate["coverage_gate"], "n_formal": gate["n_formal_tests"],
        "bh_le_005": gate["bh_le_005"], "holm_le_005": gate["holm_le_005"],
        "deploy_cells": gate["deploy_cells"], "edge_cells": gate["edge_cells"],
        "f3_mapped_tickers": f3_summary["mapped_tickers"],
        "f3_mapped_dates": f3_summary["mapped_dates"],
        "f3_alt_tickers": f3_summary["alt_tickers"],
        "primary_panel_rows": f3_summary["primary_panel_rows"],
        "frozen_blind": frozen.get("blind_result"),
        "shadow_rows": shadow.get("shadow_ncaab_rows"),
        "verify_exit": v.returncode,
    }), indent=2))
    return 0


# ---------------------------------------------------------------------------
# Historical real-ask sensitivity (main-line book_game_contract, non-claim)
# ---------------------------------------------------------------------------
def run_hist_realask_sensitivity(gm):
    log("historical real-ask sensitivity: fs_parlay_legs NCAAB book_game_contract main lines ...")
    audit = {"price_source": "book_game_contract", "translated_main_fair_rows": 0,
             "consensus_main_rows": 0,
             "note": "main-line book contract ask (alt_dist=0); sensitivity only, not alt rungs; not an EDGE claim"}
    try:
        legs = pd.read_parquet(LEGS_PATH)
        ncaab = legs[legs["sport"].astype(str).str.upper() == "NCAAB"].copy()
        ps = ncaab["price_source"].astype(str).value_counts().to_dict()
        audit["price_source_counts"] = {str(k): int(v) for k, v in ps.items()}
        audit["translated_main_fair_rows"] = int(ps.get("translated_main_fair", 0))
        audit["consensus_main_rows"] = int(ps.get("consensus_main", 0))
        t = ncaab[ncaab["price_source"].astype(str) == "book_game_contract"].copy()
        audit["ncaab_rows"] = int(len(t))
        if len(t) == 0:
            return {"audit": audit, "cells": []}
        for c in ["ask", "fair", "hit", "line", "alt_dist"]:
            if c in t.columns:
                t[c] = pd.to_numeric(t[c], errors="coerce")
        audit["ask_minus_fair_median"] = float((t["ask"] - t["fair"]).median())
        audit["alt_dist_values"] = {str(k): int(v) for k, v in t["alt_dist"].value_counts().head(5).items()}
        t["gid"] = t["gid"].astype(str)
        gmt = gm[["gid", "et", "season_label"] + TRIGGERS].drop_duplicates("gid").copy()
        t = t.merge(gmt, on="gid", how="left", suffixes=("", "_gm"))
        audit["matched_rows"] = int(t["season_label"].notna().sum())
        audit["date_match_frac"] = float(np.mean(
            t.loc[t["season_label"].notna(), "date"].astype(str)
            == t.loc[t["season_label"].notna(), "et"].astype(str)
        )) if t["season_label"].notna().any() else None
        cells = []
        for season in ["2024-25", "2025-26"]:
            sub_s = t[t["season_label"] == season]
            for side_lbl in ["YES", "NO"]:
                sub = sub_s[sub_s["side"].astype(str).str.upper() == side_lbl]
                for trig in TRIGGERS:
                    m = sub[trig].fillna(False).astype(bool) & (sub["ask"] >= 0.35) & (sub["ask"] <= 0.65)
                    sb = sub[m].copy()
                    if len(sb) == 0:
                        cells.append({"season": season, "side": side_lbl, "trigger": trig, "n": 0})
                        continue
                    ask = sb["ask"].to_numpy(float)
                    y = sb["hit"].to_numpy(float)
                    fee = taker_fee_ceil(ask)
                    profit = y - ask - fee
                    cap = ask + fee
                    r = boot_roi(profit, cap, sb["gid"].astype(str).to_numpy(),
                                 sb["date_gm"].astype(str).to_numpy(),
                                 seed=SEED + 7000 + len(cells) * 13)
                    r.update({"season": season, "side": side_lbl, "trigger": trig,
                              "mean_ask": float(np.mean(ask)), "hit_rate": float(np.mean(y)),
                              "n_games": int(sb["gid"].nunique()),
                              "n_dates": int(sb["date_gm"].nunique())})
                    cells.append(r)
        return {"audit": audit, "cells": cells}
    except Exception as e:
        audit["error"] = str(e)
        return {"audit": audit, "cells": []}


if __name__ == "__main__":
    sys.exit(main())
