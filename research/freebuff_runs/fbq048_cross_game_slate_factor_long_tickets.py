#!/usr/bin/env python3
"""FBQ-048: Cross-game slate (date) latent factor for long multi-game 90%+ tickets.

Research only. Reads derived parquet panels in research/freebuff_runs and writes new
artifacts only in research/freebuff_runs. Never touches any database, recorder, live
model, API or process.

Primary evaluation: strict chronological season-to-season walk-forward OOS with zero gid
overlap between train and test, refit calibration (Beta / Platt) and date random-intercept
probit rho on train seasons only. Same-date multi-game pseudo-tickets (K=5/10/20/40,
distinct games, p_raw>=0.90) compare realized joint hit rates to calibrated independence,
one-factor Gaussian copula (rho_date / rho_sport_date) and Beta-binomial. Secondary:
zero-refit Dec 1-16 2026 real-ask forward panel. Nov 28-29 2026 always excluded.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
import warnings
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import betaln, gammaln, log_ndtr, ndtr, ndtri
from scipy.stats import chi2, norm
from numpy.polynomial.hermite import hermgauss

warnings.filterwarnings("ignore")
HERE = Path("/workspace/master-betting/research/freebuff_runs")
sys.path.insert(0, str(HERE))
import fbq029_calibration_sweep as f29  # noqa: E402

SEED = 20261217
B_BOOT = 1000
T_PER_DATE = 200
KS = (5, 10, 20, 40)
THR_RAW = 0.90
BAD_DATES = {"2026-11-28", "2026-11-29"}
GH_X, GH_W = hermgauss(40)
GH_Z = math.sqrt(2.0) * GH_X
GH_P = GH_W / math.sqrt(math.pi)


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def clip_p(p):
    return np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)


def json_clean(o):
    if isinstance(o, dict):
        return {str(k): json_clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [json_clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not np.isfinite(v) else v
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    return o


# ---------------------------------------------------------------------------
# data loading (same raw-source construction as FBQ-029, plus price_source)
# ---------------------------------------------------------------------------
def load_panel():
    pcols = ["sport", "season", "date", "gid", "market", "side", "line", "ask", "fair",
             "hit", "f_mean", "f_sd", "f_ewm5_stat", "f_toi", "f_rate_prior", "price_source"]
    p = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=pcols)
    p["date"] = p["date"].astype(str).str.slice(0, 10)
    p["gid"] = p["gid"].astype(str)
    p["price_source"] = p["price_source"].astype(str)
    frames = []
    for sport in ("NBA", "NFL", "NHL"):
        d = p[p["sport"] == sport].copy()
        over = np.full(len(d), np.nan)
        for mkt in pd.unique(d["market"]):
            idx = np.where(d["market"].to_numpy() == mkt)[0]
            over[idx] = f29.prior_over_prob(sport, mkt, d.iloc[idx]["line"].to_numpy(float), d.iloc[idx])
        side_prob = np.where(d["side"].to_numpy() == "YES", over, 1.0 - over)
        frames.append(pd.DataFrame({
            "sport": sport, "season": d["season"].astype(str).values, "date": d["date"].values,
            "gid": d["gid"].values, "market": d["market"].astype(str).values,
            "side": d["side"].astype(str).values, "hit": d["hit"].astype(float).values,
            "p_raw": side_prob, "market_fair": d["fair"].astype(float).values,
            "ask": d["ask"].astype(float).values, "price_source": d["price_source"].values,
            "split": "NA",
        }))
    old = pd.read_parquet(HERE / "fs_parlay_scored_ncaab.parquet",
                          columns=["season", "date", "gid", "market", "side", "hit", "p_prior",
                                   "ask", "fair", "price_source"])
    old["date"] = old["date"].astype(str).str.slice(0, 10)
    old["gid"] = old["gid"].astype(str)
    frames.append(pd.DataFrame({
        "sport": "NCAAB", "season": old["season"].astype(str).values, "date": old["date"].values,
        "gid": old["gid"].values, "market": old["market"].astype(str).values,
        "side": old["side"].astype(str).values, "hit": old["hit"].astype(float).values,
        "p_raw": old["p_prior"].astype(float).values, "market_fair": old["fair"].astype(float).values,
        "ask": old["ask"].astype(float).values, "price_source": old["price_source"].astype(str).values,
        "split": "NA",
    }))
    new = pd.read_parquet(HERE / "ncaab_legs.parquet",
                          columns=["split", "game_id", "date", "side", "stat", "y", "p", "a", "ya", "na"])
    new["date"] = new["date"].astype(str).str.slice(0, 10)
    nv_yes = new["ya"].astype(float) / (new["ya"].astype(float) + new["na"].astype(float))
    mfair = np.where(new["side"].astype(str).values == "YES", nv_yes.values, 1.0 - nv_yes.values)
    frames.append(pd.DataFrame({
        "sport": "NCAAB", "season": "2026-27", "date": new["date"].values,
        "gid": new["game_id"].astype(str).values, "market": new["stat"].astype(str).values,
        "side": new["side"].astype(str).values, "hit": new["y"].astype(float).values,
        "p_raw": new["p"].astype(float).values, "market_fair": mfair,
        "ask": new["a"].astype(float).values, "price_source": "ncaab_legs_ask",
        "split": new["split"].astype(str).values,
    }))
    panel = pd.concat(frames, ignore_index=True).replace([np.inf, -np.inf], np.nan)
    panel = panel.dropna(subset=["sport", "season", "date", "gid", "market", "side", "hit",
                                 "p_raw", "market_fair", "ask"]).reset_index(drop=True)
    panel["hit"] = panel["hit"].clip(0, 1)
    panel["p_raw"] = clip_p(panel["p_raw"].to_numpy(float))
    panel["market_fair"] = clip_p(panel["market_fair"].to_numpy(float))
    panel["ask"] = np.clip(panel["ask"].astype(float), 1e-4, 0.9999)
    panel = panel[~panel["date"].isin(BAD_DATES)].reset_index(drop=True)
    log("panel", len(panel), "bad-dates excluded", len(panel[panel.date.isin(BAD_DATES)]))
    return panel


# ---------------------------------------------------------------------------
# rho: random-intercept probit via Laplace-approximated date integral
# ---------------------------------------------------------------------------
def prep_rho(df, pcol, ycol="hit"):
    p = clip_p(df[pcol].to_numpy(float))
    y = df[ycol].to_numpy(float)
    q = ndtri(p)
    codes, uniq = pd.factorize(pd.Series(df["date"].astype(str).to_numpy()), sort=True)
    order = np.argsort(codes, kind="stable")
    codes = codes[order]
    q = q[order]
    y = y[order]
    nd = len(uniq)
    starts = np.searchsorted(codes, np.arange(nd))
    return codes, q, y, starts, nd


def laplace_per_date(rho, codes, q, y, starts, nd):
    if rho <= 1e-9:
        p = ndtr(q)
        ll = np.where(y > 0.5, np.log(p), np.log(1.0 - p))
        return np.add.reduceat(ll, starts)
    a = math.sqrt(rho / max(1.0 - rho, 1e-12))
    s = 1.0 / math.sqrt(max(1.0 - rho, 1e-12))
    z = np.zeros(nd)
    log2pi = math.log(2.0 * math.pi)
    for _ in range(12):
        A = a * z[codes] + s * q
        logg = log_ndtr(A)
        log1g = log_ndtr(-A)
        logphi = -0.5 * A * A - 0.5 * log2pi
        lamA = np.exp(np.clip(logphi - logg, -50, 50))
        lamN = np.exp(np.clip(logphi - log1g, -50, 50))
        y1 = y > 0.5
        d1 = np.where(y1, a * lamA, -a * lamN)
        d2 = np.where(y1, -(a * a) * lamA * (A + lamA),
                      (a * a) * lamN * (A - lamN))
        score = np.add.reduceat(d1, starts) - z
        hess = np.add.reduceat(d2, starts) - 1.0
        z = np.clip(z - score / np.minimum(hess, -1e-6), -8.0, 8.0)
    A = a * z[codes] + s * q
    logg = log_ndtr(A)
    log1g = log_ndtr(-A)
    ll = np.where(y > 0.5, logg, log1g)
    per_date = np.add.reduceat(ll, starts)
    logphi = -0.5 * A * A - 0.5 * log2pi
    lamA = np.exp(np.clip(logphi - logg, -50, 50))
    lamN = np.exp(np.clip(logphi - log1g, -50, 50))
    y1 = y > 0.5
    d2 = np.where(y1, -(a * a) * lamA * (A + lamA),
                  (a * a) * lamN * (A - lamN))
    sumd2 = np.add.reduceat(d2, starts)
    return per_date - 0.5 * z * z - 0.5 * np.log(np.maximum(1.0 - sumd2, 1e-9))


def fit_rho(df, pcol, bootstrap=True, seed=0, label=""):
    out = {"n": int(len(df)), "dates": 0, "rho": 0.0, "lr": 0.0, "p_lr": 1.0,
           "ci_lo": None, "ci_hi": None, "rho_boot_mean": None, "boot_ok": False, "label": label}
    if len(df) < 50 or df["date"].nunique() < 2:
        return out
    codes, q, y, starts, nd = prep_rho(df, pcol)
    out["dates"] = int(nd)
    if nd < 5:
        out["rho"] = 0.0
        return out

    def nll(rho):
        return -float(laplace_per_date(rho, codes, q, y, starts, nd).sum())

    ll0 = -nll(0.0)
    res = minimize_scalar(nll, bounds=(0.0, 0.6), method="bounded", options={"xatol": 1e-5})
    rho = float(max(res.x, 0.0))
    llh = -float(res.fun)
    lr = max(2.0 * (llh - ll0), 0.0)
    out.update({"rho": rho, "lr": float(lr), "p_lr": float(chi2.sf(lr, 1))})
    if bootstrap:
        # grid: fine near 0, coarser up to 0.5
        grid = np.unique(np.concatenate([
            np.arange(0.0, 0.1 + 1e-9, 0.0025),
            np.arange(0.1, 0.5 + 1e-9, 0.01),
        ]))
        PDL = np.empty((nd, len(grid)))
        for j, r in enumerate(grid):
            PDL[:, j] = laplace_per_date(float(r), codes, q, y, starts, nd)
        # bootstrap dates
        rng = np.random.default_rng(SEED + seed)
        rhos = np.empty(B_BOOT)
        for b in range(B_BOOT):
            idx = rng.integers(0, nd, size=nd)
            cnt = np.bincount(idx, minlength=nd).astype(float)
            rhos[b] = grid[int(np.argmax(cnt @ PDL))]
        out["ci_lo"] = float(np.percentile(rhos, 2.5))
        out["ci_hi"] = float(np.percentile(rhos, 97.5))
        out["rho_boot_mean"] = float(np.mean(rhos))
        out["boot_ok"] = True
    return out


# ---------------------------------------------------------------------------
# Gaussian copula joint + beta-binomial
# ---------------------------------------------------------------------------
def copula_joint(p_mat, rho):
    p_mat = np.asarray(p_mat, float)
    if rho <= 1e-9:
        return np.exp(np.log(clip_p(p_mat)).sum(axis=1))
    p_mat = clip_p(p_mat)
    q = ndtri(p_mat)
    a = math.sqrt(rho / (1.0 - rho))
    s = 1.0 / math.sqrt(1.0 - rho)
    out = np.zeros(len(p_mat))
    base = s * q
    for z, w in zip(GH_Z, GH_P):
        out += w * np.prod(ndtr(a * z + base), axis=1)
    return np.clip(out, 1e-15, 1.0)


def fit_betabinom(df):
    g = df.groupby("date")["hit"].agg(["sum", "count"])
    H = g["sum"].to_numpy(float)
    n = g["count"].to_numpy(float)
    m = float(H.sum() / max(n.sum(), 1.0))
    r = H / np.maximum(n, 1.0)
    v = float(np.var(r))
    if v <= 1e-7 or m <= 0 or m >= 1:
        k = 500.0
    else:
        k = max(m * (1 - m) / v - 1.0, 0.2)
    a0 = max(m * k, 0.05)
    b0 = max((1 - m) * k, 0.05)

    def nll(par):
        a = math.exp(float(np.clip(par[0], -12, 12)))
        b = math.exp(float(np.clip(par[1], -12, 12)))
        return -float(np.sum(betaln(H + a, n - H + b) - betaln(a, b)))

    res = minimize(nll, np.log([a0, b0]), method="Nelder-Mead",
                   options={"maxiter": 600, "xatol": 1e-5, "fatol": 1e-6})
    a = math.exp(float(np.clip(res.x[0], -12, 12)))
    b = math.exp(float(np.clip(res.x[1], -12, 12)))
    return float(a), float(b), m, int(len(n))


def bb_joint(a, b, k):
    return float(math.exp(gammaln(a + k) - gammaln(a) + gammaln(a + b) - gammaln(a + b + k)))


# ---------------------------------------------------------------------------
# ticket generation + date-cluster bootstrap metrics
# ---------------------------------------------------------------------------
def build_scope_tickets(df, group_sports, cohort_col, thresh, rho_by_sport_date, rho_default,
                        bb_by_sport, bb_default, label):
    """Returns dict K -> DataFrame of ticket-level arrays (date,y,p_*..., ask, gid)."""
    coh = df[df[cohort_col] >= thresh].copy()
    if not len(coh):
        return {}
    keys = ["sport", "date"] if group_sports else ["date"]
    coh = coh.sort_values(keys + [cohort_col], ascending=[True] * len(keys) + [False])
    coh = coh.drop_duplicates(keys + ["gid"], keep="first").reset_index(drop=True)
    out = {}
    for K in KS:
        t_dates, t_y, t_back = [], [], []
        t_pred = {m: [] for m in ("beta_cop", "beta_ind", "platt_cop", "platt_ind",
                                  "raw_ind", "beta_bb")}
        t_ask, t_gid, t_sport = [], [], []
        for gkey, grp in coh.groupby(keys, sort=True):
            n = len(grp)
            if n < K:
                continue
            date = str(grp["date"].iloc[0])
            sport = str(grp["sport"].iloc[0]) if group_sports else "MIXED"
            seed = SEED + zlib.crc32(f"{label}|{gkey}|{K}|{cohort_col}".encode()) % 1000000
            rng = np.random.default_rng(seed)
            # uniform sample K without replacement per ticket
            ranks = rng.random((T_PER_DATE, n))
            idx = np.argpartition(ranks, K - 1, axis=1)[:, :K]
            hit = grp["hit"].to_numpy(float)[idx]
            pb = grp["p_beta"].to_numpy(float)[idx]
            pp = grp["p_platt"].to_numpy(float)[idx]
            pr = grp["p_raw"].to_numpy(float)[idx]
            ask = grp["ask"].to_numpy(float)[idx]
            y = np.prod(hit, axis=1)
            if group_sports:
                rho = rho_by_sport_date.get(sport, rho_default)
                a_bb, b_bb = bb_by_sport.get(sport, bb_default)
            else:
                rho = rho_default
                a_bb, b_bb = bb_default
            pbc = copula_joint(pb, rho)
            ppc = copula_joint(pp, rho)
            pbb = bb_joint(a_bb, b_bb, K) if a_bb else 0.0
            t_dates.append(np.full(T_PER_DATE, date))
            t_y.append(y)
            t_pred["beta_cop"].append(pbc)
            t_pred["beta_ind"].append(np.prod(pb, axis=1))
            t_pred["platt_cop"].append(ppc)
            t_pred["platt_ind"].append(np.prod(pp, axis=1))
            t_pred["raw_ind"].append(np.prod(pr, axis=1))
            t_pred["beta_bb"].append(np.full(T_PER_DATE, pbb))
            t_ask.append(np.prod(ask, axis=1))
            t_sport.append(np.full(T_PER_DATE, sport))
            gids = grp["gid"].to_numpy()[idx[:, 0]]
            t_gid.append(np.array([f"{date}_{i}_{g}" for i, g in enumerate(gids)]))
        if not t_dates:
            out[K] = None
            continue
        d = {"date": np.concatenate(t_dates), "y": np.concatenate(t_y),
             "ask": np.concatenate(t_ask), "gid": np.concatenate(t_gid),
             "sport": np.concatenate(t_sport)}
        for m in t_pred:
            d[m] = np.concatenate(t_pred[m])
        out[K] = pd.DataFrame(d)
    return out


def ticket_metrics(tdf, seed, B=B_BOOT):
    """Compute ticket metrics and date-clustered bootstrap CIs for one ticket frame."""
    if tdf is None or not len(tdf):
        return None
    dates = tdf["date"].to_numpy()
    codes, uniq = pd.factorize(pd.Series(dates), sort=True)
    nd = len(uniq)
    y = tdf["y"].to_numpy(float)
    n_t = len(tdf)
    pcols = ["beta_ind", "beta_cop", "beta_bb", "raw_ind", "platt_ind", "platt_cop"]
    def pll(p):
        p = clip_p(p)
        return -(y * np.log(p) + (1 - y) * np.log(1 - p))
    per_date = {}
    per_date["n"] = np.bincount(codes, minlength=nd).astype(float)
    per_date["y"] = np.bincount(codes, weights=y, minlength=nd)
    for c in pcols:
        p = tdf[c].to_numpy(float) if c in tdf.columns else None
        if p is None:
            continue
        p = clip_p(p)
        per_date[f"p_{c}"] = np.bincount(codes, weights=p, minlength=nd)
        per_date[f"br_{c}"] = np.bincount(codes, weights=(y - p) ** 2, minlength=nd)
        per_date[f"ll_{c}"] = np.bincount(codes, weights=pll(p), minlength=nd)
    # paired diffs
    pairs = [("beta_cop", "beta_ind"), ("beta_bb", "beta_ind"),
             ("platt_cop", "platt_ind"), ("beta_cop", "raw_ind")]
    for a, b in pairs:
        if a in pcols and b in pcols and a in tdf and b in tdf:
            pa = clip_p(tdf[a].to_numpy(float))
            pb = clip_p(tdf[b].to_numpy(float))
            per_date[f"dbr_{a}_{b}"] = np.bincount(codes, weights=(y - pa) ** 2 - (y - pb) ** 2, minlength=nd)
            per_date[f"dll_{a}_{b}"] = np.bincount(codes, weights=pll(pa) - pll(pb), minlength=nd)
    # bootstrap counts
    M = np.column_stack([per_date[k] for k in per_date])
    names = list(per_date.keys())
    rng_b = np.random.default_rng(seed)
    idx = rng_b.integers(0, nd, size=(B, nd))
    counts = np.zeros((B, nd), dtype=float)
    rows = np.repeat(np.arange(B), nd)
    np.add.at(counts, (rows, idx.ravel()), 1.0)
    BS = counts @ M
    col = {k: BS[:, i] for i, k in enumerate(names)}
    n_b = np.maximum(col["n"], 1e-9)
    y_b = col["y"] / n_b
    out = {"n_tickets": int(n_t), "n_dates": int(nd),
           "realized_joint": float(y.mean()),
           "realized_ci_lo": float(np.percentile(y_b, 2.5)),
           "realized_ci_hi": float(np.percentile(y_b, 97.5))}
    for c in pcols:
        if f"p_{c}" not in col:
            continue
        pred = float(tdf[c].to_numpy(float).mean())
        pred_b = col[f"p_{c}"] / n_b
        real = float(y.mean())
        ratio = pred / real if real > 1e-15 else np.nan
        rb = np.where(y_b > 1e-15, pred_b / np.maximum(y_b, 1e-15), np.nan)
        rb = rb[np.isfinite(rb) & (rb > 0)]
        if len(rb) > 10:
            lo, hi = np.percentile(rb, [2.5, 97.5])
            lr = np.log(rb)
            sd = float(np.std(lr, ddof=1))
            p_ratio = float(2 * norm.sf(abs(math.log(ratio)) / sd)) if ratio > 0 and sd > 1e-15 else np.nan
        else:
            lo = hi = p_ratio = np.nan
        br = float(np.mean((y - clip_p(tdf[c].to_numpy(float))) ** 2))
        br_b = col[f"br_{c}"] / n_b
        ll = float(np.mean(pll(tdf[c].to_numpy(float))))
        ll_b = col[f"ll_{c}"] / n_b
        out[c] = {
            "pred_joint": pred, "ratio_pred_over_realized": float(ratio),
            "ratio_ci_lo": float(lo), "ratio_ci_hi": float(hi),
            "ratio_p": float(p_ratio),
            "brier": br, "brier_ci_lo": float(np.percentile(br_b, 2.5)),
            "brier_ci_hi": float(np.percentile(br_b, 97.5)),
            "logloss": ll, "logloss_ci_lo": float(np.percentile(ll_b, 2.5)),
            "logloss_ci_hi": float(np.percentile(ll_b, 97.5)),
        }
    for a, b in pairs:
        k1, k2 = f"dbr_{a}_{b}", f"dll_{a}_{b}"
        if k1 not in col:
            continue
        for tag, k in (("brier", k1), ("logloss", k2)):
            est = float(np.mean(col[k] / n_b))
            bb = col[k] / n_b
            lo, hi = np.percentile(bb, [2.5, 97.5])
            sd = float(np.std(bb, ddof=1))
            p = float(2 * norm.sf(abs(est) / sd)) if sd > 1e-15 else np.nan
            out.setdefault("diffs", {})[f"{tag}_{a}_vs_{b}"] = {
                "est": est, "ci_lo": float(lo), "ci_hi": float(hi), "p": p}
    return out


# ---------------------------------------------------------------------------
# ROI utilities
# ---------------------------------------------------------------------------
def fee_kalshi(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-12) / 100.0


def eval_roi_selected(p, y, ask, date, gid, seed):
    p = clip_p(p)
    y = np.asarray(y, float)
    ask = np.asarray(ask, float)
    fee = fee_kalshi(ask)
    cost = ask + fee
    mask = (p > cost) & np.isfinite(cost) & (cost > 0) & np.isfinite(y)
    n = int(mask.sum())
    out = {"n": n, "roi_pct": None, "roi_ci_lo_date": None, "roi_ci_hi_date": None,
           "p_roi_date": None, "roi_ci_lo_game": None, "roi_ci_hi_game": None,
           "p_roi_game": None, "dates": 0, "games": 0}
    if n == 0:
        return out
    yy = y[mask]; cc = cost[mask]
    profit = yy - cc
    roi = float(profit.sum() / cc.sum() * 100.0)
    out["roi_pct"] = roi
    dt = np.asarray(date)[mask]
    gg = np.asarray(gid)[mask]
    for tag, vals, sd_seed in (("date", dt, seed), ("game", gg, seed + 7)):
        codes, uniq = pd.factorize(pd.Series(vals), sort=False)
        C = len(uniq)
        out[f"dates" if tag == "date" else "games"] = int(C)
        if C < 2:
            continue
        rng = np.random.default_rng(sd_seed)
        idx = rng.integers(0, C, size=(B_BOOT, C))
        sp = np.bincount(codes, weights=profit, minlength=C)
        sc = np.bincount(codes, weights=cc, minlength=C)
        pb = sp[idx].sum(axis=1)
        cb = sc[idx].sum(axis=1)
        ok = cb > 1e-12
        draw = np.full(len(cb), np.nan)
        draw[ok] = pb[ok] / cb[ok] * 100.0
        dr = draw[np.isfinite(draw)]
        if len(dr) > 10:
            lo, hi = np.percentile(dr, [2.5, 97.5])
            sd = float(np.std(dr, ddof=1))
            pv = float(2 * norm.sf(abs(roi) / sd)) if sd > 1e-15 else np.nan
            out[f"roi_ci_lo_{tag}"] = float(lo)
            out[f"roi_ci_hi_{tag}"] = float(hi)
            out[f"p_roi_{tag}"] = pv
    return out


def ticket_roi(tdf, pcol):
    if tdf is None or not len(tdf):
        return None
    p = clip_p(tdf[pcol].to_numpy(float))
    ask = np.clip(tdf["ask"].to_numpy(float), 1e-6, 0.999999)
    fee = fee_kalshi(ask)
    cost = ask + fee
    mask = p > cost
    n = int(mask.sum())
    out = {"n": n, "roi_pct": None, "roi_ci_lo_date": None, "roi_ci_hi_date": None,
           "p_roi_date": None}
    if n == 0:
        return out
    y = tdf["y"].to_numpy(float)[mask]
    profit = y - cost[mask]
    roi = float(profit.sum() / cost[mask].sum() * 100.0)
    out["roi_pct"] = roi
    codes, uniq = pd.factorize(pd.Series(tdf["date"].to_numpy()[mask]), sort=True)
    C = len(uniq)
    out["dates"] = int(C)
    if C >= 2:
        rng = np.random.default_rng(SEED + 4242)
        idx = rng.integers(0, C, size=(B_BOOT, C))
        sp = np.bincount(codes, weights=profit, minlength=C)
        sc = np.bincount(codes, weights=cost[mask], minlength=C)
        pb = sp[idx].sum(axis=1)
        cb = sc[idx].sum(axis=1)
        ok = cb > 1e-12
        dr = np.full(len(cb), np.nan)
        dr[ok] = pb[ok] / cb[ok] * 100.0
        dr = dr[np.isfinite(dr)]
        if len(dr) > 10:
            lo, hi = np.percentile(dr, [2.5, 97.5])
            sd = float(np.std(dr, ddof=1))
            out["roi_ci_lo_date"] = float(lo)
            out["roi_ci_hi_date"] = float(hi)
            out["p_roi_date"] = float(2 * norm.sf(abs(roi) / sd)) if sd > 1e-15 else None
    return out


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    t0 = time.time()
    panel = load_panel()

    # ---------------- fit fold models ----------------
    # (sport, train_seasons, test_season, test_mode)
    fold_specs = [
        ("NBA", ("2023-24",), "2024-25", "all"),
        ("NBA", ("2023-24", "2024-25"), "2025-26", "all"),
        ("NFL", ("2023-24",), "2024-25", "all"),
        ("NFL", ("2023-24", "2024-25"), "2025-26", "all"),
        ("NHL", ("2023-24",), "2024-25", "all"),
        ("NHL", ("2023-24", "2024-25"), "2025-26", "all"),
        ("NCAAB", ("2024-25",), "2025-26", "all"),
        ("NCAAB", ("2024-25", "2025-26"), "2026-27", "NOV"),
    ]
    fold_meta = []
    test_frames = []
    models = {}
    for fi, (sport, trs, tes, mode) in enumerate(fold_specs):
        tr = panel[(panel["sport"] == sport) & (panel["season"].isin(trs))].reset_index(drop=True)
        te = panel[(panel["sport"] == sport) & (panel["season"] == tes)].copy()
        if mode == "NOV":
            te = te[te["split"] == "NOV"].copy()
        te = te.reset_index(drop=True)
        assert len(tr) > 0 and len(te) > 0
        assert tr["date"].max() < te["date"].min(), (sport, trs, tes, tr.date.max(), te.date.min())
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        assert overlap == 0, f"gid overlap {sport} {trs}->{tes}: {overlap}"
        fb, pbeta = f29.fit_beta(tr["p_raw"].to_numpy(float), tr["hit"].to_numpy(float))
        fp, pplatt = f29.fit_platt(tr["p_raw"].to_numpy(float), tr["hit"].to_numpy(float))
        tr["p_beta"] = clip_p(fb(tr["p_raw"].to_numpy(float)))
        tr["p_platt"] = clip_p(fp(tr["p_raw"].to_numpy(float)))
        te["p_beta"] = clip_p(fb(te["p_raw"].to_numpy(float)))
        te["p_platt"] = clip_p(fp(te["p_raw"].to_numpy(float)))
        te["fold"] = f"{sport}_{'-'.join(trs)}->{tes}"
        # rho on tail cohort (p_raw>=0.90) using calibrated beta probs
        tr_tail = tr[tr["p_raw"] >= THR_RAW]
        rho_tail = fit_rho(tr_tail, "p_beta", bootstrap=True, seed=100 + fi,
                           label=f"train_tail|{sport}|{'-'.join(trs)}")
        rho_all = fit_rho(tr, "p_beta", bootstrap=False, seed=200 + fi,
                          label=f"train_all|{sport}|{'-'.join(trs)}")
        a_bb, b_bb, m_bb, nd_bb = fit_betabinom(tr_tail)
        models[(sport, trs, tes, mode)] = {
            "sport": sport, "train_seasons": list(trs), "test_season": tes, "test_mode": mode,
            "beta": pbeta, "platt": pplatt, "rho_tail": rho_tail, "rho_all": rho_all,
            "bb": {"alpha": a_bb, "beta": b_bb, "mean": m_bb, "dates": nd_bb},
            "train_n": int(len(tr)), "train_tail_n": int(len(tr_tail)),
            "test_n": int(len(te)), "gid_overlap": overlap,
            "train_min_date": str(tr["date"].min()), "train_max_date": str(tr["date"].max()),
            "test_min_date": str(te["date"].min()), "test_max_date": str(te["date"].max()),
        }
        test_frames.append(te)
        fold_meta.append({**models[(sport, trs, tes, mode)]})
        log(f"fold {sport} {trs}->{tes} {mode}: tr={len(tr)} tail={len(tr_tail)} te={len(te)} "
            f"rho_tail={rho_tail['rho']:.4f} [{rho_tail['ci_lo']},{rho_tail['ci_hi']}] "
            f"LR={rho_tail['lr']:.1f} rho_all={rho_all['rho']:.4f} bb=({a_bb:.2f},{b_bb:.2f})")

    test_all = pd.concat(test_frames, ignore_index=True)
    # Keep NCAAB FWD separately for secondary zero-refit check
    fwd_rows = panel[(panel["sport"] == "NCAAB") & (panel["season"] == "2026-27") &
                     (panel["split"] == "FWD")].copy()
    ncaab2 = models[("NCAAB", ("2024-25", "2025-26"), "2026-27", "NOV")]
    _et_fwd = (ncaab2["beta"]["a_logp"] * np.log(clip_p(fwd_rows["p_raw"].to_numpy(float))) +
               ncaab2["beta"]["b_log1mp"] * np.log(1 - clip_p(fwd_rows["p_raw"].to_numpy(float))) +
               ncaab2["beta"]["c"])
    fwd_rows["p_beta"] = clip_p(1.0 / (1.0 + np.exp(-np.clip(_et_fwd, -35, 35))))
    fwd_rows["p_platt"] = clip_p(1.0 / (1.0 + np.exp(-(ncaab2["platt"]["a"] + ncaab2["platt"]["b"] * np.log(clip_p(fwd_rows["p_raw"].to_numpy(float)) / (1 - clip_p(fwd_rows["p_raw"].to_numpy(float))))))))
    fwd_rows["fold"] = "NCAAB_2024-25+2025-26->2026-27-FWD"

    # ---------------- pooled rho_date + beta-binomial per test season ----------------
    # train union used for each test season
    season_sports = {
        "2024-25": [("NBA", ("2023-24",)), ("NFL", ("2023-24",)), ("NHL", ("2023-24",))],
        "2025-26": [("NBA", ("2023-24", "2024-25")), ("NFL", ("2023-24", "2024-25")),
                    ("NHL", ("2023-24", "2024-25")), ("NCAAB", ("2024-25",))],
        "2026-27": [("NCAAB", ("2024-25", "2025-26"))],
    }
    season_pool = {}
    for si, (tes, specs) in enumerate(season_sports.items()):
        tr_parts = []
        for sport, trs in specs:
            m = models[(sport, trs, tes if (sport == "NCAAB" and tes == "2025-26") else tes, "NOV" if tes == "2026-27" else "all")]
            tr = panel[(panel["sport"] == sport) & (panel["season"].isin(trs))].copy()
            _et_tr = (m["beta"]["a_logp"] * np.log(clip_p(tr["p_raw"].to_numpy(float))) +
                      m["beta"]["b_log1mp"] * np.log(1 - clip_p(tr["p_raw"].to_numpy(float))) +
                      m["beta"]["c"])
            tr["p_beta"] = clip_p(1.0 / (1.0 + np.exp(-np.clip(_et_tr, -35, 35))))
            tr_parts.append(tr[tr["p_raw"] >= THR_RAW])
        tr_union = pd.concat(tr_parts, ignore_index=True)
        rho_pool = fit_rho(tr_union, "p_beta", bootstrap=True, seed=300 + si,
                           label=f"pooled_train_tail|{tes}")
        a_bb, b_bb, m_bb, nd_bb = fit_betabinom(tr_union)
        season_pool[tes] = {
            "rho_date_pooled": rho_pool,
            "bb_pooled": {"alpha": a_bb, "beta": b_bb, "mean": m_bb, "dates": nd_bb},
            "train_union_n": int(len(tr_union)),
        }
        log(f"pooled train {tes}: n={len(tr_union)} rho_date={rho_pool['rho']:.4f} "
            f"[{rho_pool['ci_lo']},{rho_pool['ci_hi']}] bb=({a_bb:.2f},{b_bb:.2f})")

    # ---------------- ticket evaluation: pooled-sport per season + pooled OOS ----------------
    # per-season ticket arrays
    season_tickets = {}
    rng_store = SEED
    for tes in ("2024-25", "2025-26", "2026-27"):
        df = test_all[test_all["season"] == tes].reset_index(drop=True)
        pool = season_pool[tes]
        rho_def = pool["rho_date_pooled"]["rho"]
        bb_def = (pool["bb_pooled"]["alpha"], pool["bb_pooled"]["beta"])
        tickets = build_scope_tickets(df, False, "p_raw", THR_RAW, {}, rho_def, {}, bb_def,
                                      label=f"pooled|{tes}")
        season_tickets[tes] = tickets
        log(f"built pooled tickets {tes}: " + ", ".join(
            f"K{K}:{0 if tickets.get(K) is None else len(tickets[K])}" for K in KS))

    # pooled OOS: concatenate season tickets per K (dates are disjoint)
    pooled_tickets = {}
    for K in KS:
        arrs = [season_tickets[s][K] for s in ("2024-25", "2025-26", "2026-27")
                if season_tickets[s].get(K) is not None]
        pooled_tickets[K] = pd.concat(arrs, ignore_index=True) if arrs else None

    # ---------------- per-sport ticket evaluation (pooled across that sport's test seasons) ----------------
    sport_tickets = {}
    sport_meta = {}
    # define per-sport test frames with the right fold rho/bb
    sport_test = {
        "NBA": [("2024-25", ("2023-24",), "2024-25"), ("2025-26", ("2023-24", "2024-25"), "2025-26")],
        "NFL": [("2024-25", ("2023-24",), "2024-25"), ("2025-26", ("2023-24", "2024-25"), "2025-26")],
        "NHL": [("2024-25", ("2023-24",), "2024-25"), ("2025-26", ("2023-24", "2024-25"), "2025-26")],
        "NCAAB": [("2025-26", ("2024-25",), "2025-26"), ("2026-27", ("2024-25", "2025-26"), "2026-27")],
    }
    for sport, specs in sport_test.items():
        parts = []
        rho_by_date = {}
        bb_by_sport = {sport: (0.0, 0.0)}
        for tes, trs, te_key in specs:
            m = models[(sport, trs, tes, "NOV" if tes == "2026-27" else "all")]
            df = test_all[(test_all["sport"] == sport) & (test_all["season"] == tes)].reset_index(drop=True)
            parts.append(df)
            rho_by_date[sport] = m["rho_tail"]["rho"]
            bb_by_sport[sport] = (m["bb"]["alpha"], m["bb"]["beta"])
        df_s = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
        # NOTE: per-sport pooled across two seasons uses latest fold rho/bb for simplicity? We need
        # season-specific rho; tickets are built per season then concatenated below.
        sport_tickets[sport] = {}
        for K in KS:
            arrs = []
            for tes, trs, te_key in specs:
                m = models[(sport, trs, tes, "NOV" if tes == "2026-27" else "all")]
                df_t = test_all[(test_all["sport"] == sport) & (test_all["season"] == tes)].reset_index(drop=True)
                tk = build_scope_tickets(df_t, True, "p_raw", THR_RAW,
                                         {sport: m["rho_tail"]["rho"]}, m["rho_tail"]["rho"],
                                         {sport: (m["bb"]["alpha"], m["bb"]["beta"])},
                                         (m["bb"]["alpha"], m["bb"]["beta"]),
                                         label=f"sport|{sport}|{tes}")
                if tk.get(K) is not None:
                    arrs.append(tk[K])
            sport_tickets[sport][K] = pd.concat(arrs, ignore_index=True) if arrs else None
        log(f"built sport tickets {sport}: " + ", ".join(
            f"K{K}:{0 if sport_tickets[sport].get(K) is None else len(sport_tickets[sport][K])}" for K in KS))

    # ---------------- compute ticket metrics + collect tests ----------------
    tests = []
    ticket_results = {"pooled_OOS": {}, "by_season": {}, "by_sport": {}}
    seed_counter = 1

    MODEL_KEYS = ("beta_ind", "beta_cop", "beta_bb", "raw_ind", "platt_ind", "platt_cop")

    def add_ticket_tests(scope_name, K, met, cals=MODEL_KEYS):
        nonlocal seed_counter
        if met is None:
            return
        seed_counter += 1
        for c in cals:
            if c in met:
                r = met[c]
                tests.append({"family": "ticket_ratio", "scope": scope_name, "K": K,
                              "model": c, "metric": "ratio_pred_over_realized",
                              "estimate": r["ratio_pred_over_realized"], "p": r["ratio_p"]})
        if "diffs" in met:
            for k, v in met["diffs"].items():
                tests.append({"family": "ticket_diff", "scope": scope_name, "K": K,
                              "model": k, "metric": k, "estimate": v["est"], "p": v["p"]})

    # pooled OOS
    for K in KS:
        met = ticket_metrics(pooled_tickets[K], seed=5000 + K)
        if met is not None:
            ticket_results["pooled_OOS"][str(K)] = met
            add_ticket_tests("pooled_OOS", K, met)
    # by season
    for tes in ("2024-25", "2025-26", "2026-27"):
        ticket_results["by_season"][tes] = {}
        for K in KS:
            met = ticket_metrics(season_tickets[tes].get(K), seed=5200 + K + int(tes[-2:]))
            if met is not None:
                ticket_results["by_season"][tes][str(K)] = met
                add_ticket_tests(f"season_{tes}", K, met)
    # by sport
    for sport in ("NBA", "NFL", "NHL", "NCAAB"):
        ticket_results["by_sport"][sport] = {}
        for K in KS:
            met = ticket_metrics(sport_tickets[sport].get(K), seed=5600 + K + zlib.crc32(sport.encode()) % 100)
            if met is not None:
                ticket_results["by_sport"][sport][str(K)] = met
                add_ticket_tests(f"sport_{sport}", K, met)

    log("ticket metrics done", time.time() - t0)

    # ---------------- sensitivity: calibrated p_beta>=0.90 cohort ----------------
    # only beta_ind / beta_cop, pooled OOS
    sens = {}
    pooled_all = test_all.copy()
    # build using p_beta threshold requires cohort_col=p_beta; rho/bb same as by season; use pooled
    # use a single pooled rho? Instead build per season then concat.
    sens_by_K = {K: [] for K in KS}
    for tes in ("2024-25", "2025-26", "2026-27"):
        df = test_all[test_all["season"] == tes].reset_index(drop=True)
        pool = season_pool[tes]
        tk = build_scope_tickets(df, False, "p_beta", THR_RAW, {},
                                 pool["rho_date_pooled"]["rho"], {},
                                 (pool["bb_pooled"]["alpha"], pool["bb_pooled"]["beta"]),
                                 label=f"pooledbeta|{tes}")
        for K in KS:
            if tk.get(K) is not None:
                sens_by_K[K].append(tk[K])
    for K in KS:
        tdf = pd.concat(sens_by_K[K], ignore_index=True) if sens_by_K[K] else None
        met = ticket_metrics(tdf, seed=6000 + K)
        if met is not None:
            sens[str(K)] = met
            for c in ("beta_ind", "beta_cop", "beta_bb", "raw_ind"):
                if c in met:
                    tests.append({"family": "ticket_ratio_sens_beta09", "scope": "pooled_OOS", "K": K,
                                  "model": c, "metric": "ratio_pred_over_realized",
                                  "estimate": met[c]["ratio_pred_over_realized"],
                                  "p": met[c]["ratio_p"]})
            if "diffs" in met:
                for kk, vv in met["diffs"].items():
                    tests.append({"family": "ticket_diff_sens_beta09", "scope": "pooled_OOS", "K": K,
                                  "model": kk, "metric": kk, "estimate": vv["est"], "p": vv["p"]})
    log("sensitivity done", time.time() - t0)

    # ---------------- rho tests (train/test/pooled) + test-season diagnostics ----------------
    rho_report = {"sport_fold_train": [], "season_pooled_train": [], "sport_season_test": [],
                  "season_pooled_test": [], "all_legs_train": []}
    for meta in fold_meta:
        rho_report["sport_fold_train"].append({
            "sport": meta["sport"], "train_seasons": meta["train_seasons"],
            "test_season": meta["test_season"], "test_mode": meta["test_mode"],
            "n": meta["rho_tail"]["n"], "dates": meta["rho_tail"]["dates"],
            "rho": meta["rho_tail"]["rho"], "ci_lo": meta["rho_tail"]["ci_lo"],
            "ci_hi": meta["rho_tail"]["ci_hi"], "lr": meta["rho_tail"]["lr"],
            "p_lr": meta["rho_tail"]["p_lr"], "boot_ok": meta["rho_tail"]["boot_ok"],
        })
        tests.append({"family": "rho_train_tail", "scope": f"{meta['sport']}|{meta['test_season']}",
                      "model": "beta", "metric": "rho>0", "estimate": meta["rho_tail"]["rho"],
                      "p": meta["rho_tail"]["p_lr"]})
        rho_report["all_legs_train"].append({
            "sport": meta["sport"], "train_seasons": meta["train_seasons"],
            "test_season": meta["test_season"], "n": meta["rho_all"]["n"],
            "dates": meta["rho_all"]["dates"], "rho": meta["rho_all"]["rho"],
            "lr": meta["rho_all"]["lr"], "p_lr": meta["rho_all"]["p_lr"]})
    for tes, pool in season_pool.items():
        r = pool["rho_date_pooled"]
        rho_report["season_pooled_train"].append({
            "test_season": tes, "n": r["n"], "dates": r["dates"], "rho": r["rho"],
            "ci_lo": r["ci_lo"], "ci_hi": r["ci_hi"], "lr": r["lr"], "p_lr": r["p_lr"]})
        tests.append({"family": "rho_pooled_train", "scope": tes, "model": "pooled",
                      "metric": "rho>0", "estimate": r["rho"], "p": r["p_lr"]})
    # test-season diagnostic rho per sport and pooled
    for tes in ("2024-25", "2025-26", "2026-27"):
        df = test_all[test_all["season"] == tes]
        for sport in ["NBA", "NFL", "NHL", "NCAAB"]:
            sub = df[df["sport"] == sport]
            if len(sub) < 50:
                continue
            r = fit_rho(sub[sub["p_raw"] >= THR_RAW], "p_beta", bootstrap=True,
                        seed=700 + zlib.crc32(f"{tes}{sport}".encode()) % 1000,
                        label=f"test_tail|{sport}|{tes}")
            rho_report["sport_season_test"].append({
                "sport": sport, "season": tes, **{k: r[k] for k in
                ("n", "dates", "rho", "ci_lo", "ci_hi", "lr", "p_lr")}})
            tests.append({"family": "rho_test_tail", "scope": f"{sport}|{tes}", "model": "beta",
                          "metric": "rho>0", "estimate": r["rho"], "p": r["p_lr"]})
        rp = fit_rho(df[df["p_raw"] >= THR_RAW], "p_beta", bootstrap=True,
                     seed=900 + int(tes[-2:]), label=f"test_pooled_tail|{tes}")
        rho_report["season_pooled_test"].append({
            "season": tes, **{k: rp[k] for k in ("n", "dates", "rho", "ci_lo", "ci_hi", "lr", "p_lr")}})
        tests.append({"family": "rho_test_pooled", "scope": tes, "model": "pooled",
                      "metric": "rho>0", "estimate": rp["rho"], "p": rp["p_lr"]})
    log("rho tests done", time.time() - t0)

    # ---------------- subset/market-type rho test (LOO-season calibrated beta) ----------------
    hist = panel[(panel["season"].isin(["2023-24", "2024-25", "2025-26"]))].copy()
    # leave-one-season-out beta per sport using all available seasons of that sport
    hist_parts = []
    for sport in ["NBA", "NFL", "NHL", "NCAAB"]:
        sd = hist[hist["sport"] == sport]
        seasons = sorted(sd["season"].unique())
        if len(seasons) < 2:
            # fit on all (only one season available) - skip LOO
            fb, _ = f29.fit_beta(sd["p_raw"].to_numpy(float), sd["hit"].to_numpy(float))
            sd = sd.copy()
            sd["p_beta_loo"] = clip_p(fb(sd["p_raw"].to_numpy(float)))
            hist_parts.append(sd)
            continue
        for s in seasons:
            trd = sd[sd["season"] != s]
            ted = sd[sd["season"] == s].copy()
            fb, _ = f29.fit_beta(trd["p_raw"].to_numpy(float), trd["hit"].to_numpy(float))
            ted["p_beta_loo"] = clip_p(fb(ted["p_raw"].to_numpy(float)))
            hist_parts.append(ted)
    hist = pd.concat(hist_parts, ignore_index=True)
    hist_tail = hist[hist["p_raw"] >= THR_RAW].copy()
    hist_tail["market_cat"] = hist_tail["market"].map(
        lambda m: "points" if m in ("pts", "player_points") else
        ("rebounds" if m == "reb" else
         ("assists" if m == "ast" else
          ("threes" if m == "tpm" else
           ("game_total" if m == "total" else
            ("game_spread" if m == "spread" else
             ("game_ml" if m == "moneyline" else "other")))))))
    market_tests = []
    # all
    r_all = fit_rho(hist_tail, "p_beta_loo", bootstrap=True, seed=1100, label="hist_tail_all")
    market_tests.append({"group_type": "all", "group": "ALL", **{k: r_all[k] for k in
                          ("n", "dates", "rho", "ci_lo", "ci_hi", "lr", "p_lr")}})
    tests.append({"family": "rho_market", "scope": "ALL", "model": "beta_loo", "metric": "rho>0",
                  "estimate": r_all["rho"], "p": r_all["p_lr"]})
    for side in ("NO", "YES"):
        sub = hist_tail[hist_tail["side"] == side]
        r = fit_rho(sub, "p_beta_loo", bootstrap=True, seed=1200 + (side == "YES"),
                    label=f"hist_tail_side_{side}")
        market_tests.append({"group_type": "side", "group": side, **{k: r[k] for k in
                              ("n", "dates", "rho", "ci_lo", "ci_hi", "lr", "p_lr")}})
        tests.append({"family": "rho_market", "scope": f"side|{side}", "model": "beta_loo",
                      "metric": "rho>0", "estimate": r["rho"], "p": r["p_lr"]})
    for cat, grp in hist_tail.groupby("market_cat"):
        if len(grp) < 100 or grp["date"].nunique() < 5:
            continue
        r = fit_rho(grp, "p_beta_loo", bootstrap=True,
                    seed=1300 + zlib.crc32(cat.encode()) % 500, label=f"hist_tail_mkt_{cat}")
        market_tests.append({"group_type": "market", "group": cat, **{k: r[k] for k in
                              ("n", "dates", "rho", "ci_lo", "ci_hi", "lr", "p_lr")}})
        tests.append({"family": "rho_market", "scope": f"market|{cat}", "model": "beta_loo",
                      "metric": "rho>0", "estimate": r["rho"], "p": r["p_lr"]})
    log("market rho done", time.time() - t0)

    # ---------------- leg-level calibration tail + ROI ----------------
    leg_tail = test_all[test_all["p_raw"] >= THR_RAW].copy()
    leg_results = {}
    leg_tests = []
    for scope in ["ALL"] + ["NBA", "NFL", "NHL", "NCAAB"]:
        sd = leg_tail if scope == "ALL" else leg_tail[leg_tail["sport"] == scope]
        if len(sd) < 50:
            continue
        entry = {"n": int(len(sd)), "dates": int(sd["date"].nunique()),
                 "games": int(sd["gid"].nunique()), "hit_rate": float(sd["hit"].mean())}
        for method, pcol in (("raw", "p_raw"), ("beta", "p_beta"), ("platt", "p_platt")):
            p = clip_p(sd[pcol].to_numpy(float))
            y = sd["hit"].to_numpy(float)
            br = float(np.mean((p - y) ** 2))
            pl = -(y * np.log(p) + (1 - y) * np.log(1 - p))
            ll = float(np.mean(pl))
            # date-clustered CI on brier/logloss
            codes, uniq = pd.factorize(pd.Series(sd["date"].to_numpy()), sort=True)
            nd = len(uniq)
            rng = np.random.default_rng(SEED + 2000 + zlib.crc32(f"{scope}{method}".encode()) % 1000)
            idx = rng.integers(0, nd, size=(B_BOOT, nd))
            counts = np.zeros((B_BOOT, nd))
            rows = np.repeat(np.arange(B_BOOT), nd)
            np.add.at(counts, (rows, idx.ravel()), 1.0)
            n_c = np.bincount(codes, minlength=nd).astype(float)
            br_c = np.bincount(codes, weights=(p - y) ** 2, minlength=nd)
            ll_c = np.bincount(codes, weights=pl, minlength=nd)
            nb = np.maximum(counts @ n_c, 1.0)
            brb = (counts @ br_c) / nb
            llb = (counts @ ll_c) / nb
            roi = eval_roi_selected(p, y, sd["ask"].to_numpy(float), sd["date"].to_numpy(),
                                    sd["gid"].to_numpy(), SEED + 2500 + zlib.crc32(f"{scope}{method}".encode()) % 1000)
            entry[method] = {
                "mean_p": float(p.mean()), "brier": br,
                "brier_ci_lo": float(np.percentile(brb, 2.5)),
                "brier_ci_hi": float(np.percentile(brb, 97.5)),
                "logloss": ll, "logloss_ci_lo": float(np.percentile(llb, 2.5)),
                "logloss_ci_hi": float(np.percentile(llb, 97.5)),
                "roi": roi,
            }
            if method != "raw":
                est_br = br - entry["raw"]["brier"]
                est_ll = ll - entry["raw"]["logloss"]
                # paired date bootstrap diffs vs raw
                dbr_c = np.bincount(codes, weights=(p - y) ** 2 - (clip_p(sd["p_raw"].to_numpy(float)) - y) ** 2, minlength=nd)
                raw_p = clip_p(sd["p_raw"].to_numpy(float))
                raw_pl = -(y * np.log(raw_p) + (1 - y) * np.log(1 - raw_p))
                dll_c = np.bincount(codes, weights=pl - raw_pl, minlength=nd)
                db = (counts @ dbr_c) / nb
                dl = (counts @ dll_c) / nb
                for tag, est, draw in (("brier", est_br, db), ("logloss", est_ll, dl)):
                    lo, hi = np.percentile(draw, [2.5, 97.5])
                    sdd = float(np.std(draw, ddof=1))
                    pv = float(2 * norm.sf(abs(est) / sdd)) if sdd > 1e-15 else np.nan
                    entry[method][f"{tag}_diff_vs_raw"] = est
                    entry[method][f"{tag}_diff_ci_lo"] = float(lo)
                    entry[method][f"{tag}_diff_ci_hi"] = float(hi)
                    entry[method][f"{tag}_diff_p"] = pv
                    leg_tests.append({"family": f"leg_{tag}_vs_raw", "scope": scope, "model": method,
                                      "metric": tag, "estimate": est, "p": pv})
            if method in ("beta", "platt", "raw") and roi.get("n", 0) > 0:
                leg_tests.append({"family": "leg_roi", "scope": scope, "model": method,
                                  "metric": "roi_post_fee", "estimate": roi["roi_pct"],
                                  "p": roi.get("p_roi_date")})
        leg_results[scope] = entry
    tests.extend(leg_tests)
    log("leg tail + roi done", time.time() - t0)

    # ---------------- secondary: Dec 1-16 2026 zero-refit forward ----------------
    # A) NCAAB FWD with our zero-refit fold-2 beta + rho
    fwd_tests = []
    fwd_res = {}
    tk_fwd = {}
    rho_n = ncaab2["rho_tail"]["rho"]
    bb_n = (ncaab2["bb"]["alpha"], ncaab2["bb"]["beta"])
    # single-sport (only NCAAB in FWD panel); build same-date tickets
    tk_fwd = build_scope_tickets(fwd_rows, True, "p_raw", THR_RAW,
                                 {"NCAAB": rho_n}, rho_n, {"NCAAB": bb_n}, bb_n,
                                 label="fwd_NCAAB")
    fwd_res["NCAAB_FWD"] = {}
    for K in KS:
        met = ticket_metrics(tk_fwd.get(K), seed=8000 + K)
        if met is not None:
            fwd_res["NCAAB_FWD"][str(K)] = met
            for c in MODEL_KEYS:
                if c in met:
                    fwd_tests.append({"family": "fwd_ticket_ratio", "scope": "NCAAB_FWD", "K": K,
                                      "model": c, "metric": "ratio_pred_over_realized",
                                      "estimate": met[c]["ratio_pred_over_realized"], "p": met[c]["ratio_p"]})
            if "diffs" in met:
                for kk, vv in met["diffs"].items():
                    fwd_tests.append({"family": "fwd_ticket_diff", "scope": "NCAAB_FWD", "K": K,
                                      "model": kk, "metric": kk, "estimate": vv["est"], "p": vv["p"]})
            # ticket ROI proxy
            for c in ("beta_ind", "beta_cop"):
                if c in met:
                    roi_t = ticket_roi(tk_fwd.get(K), c)
                    fwd_res["NCAAB_FWD"][str(K)][c]["roi_proxy"] = roi_t
    # leg-level FWD tail + ROI real ask
    fwd_tail = fwd_rows[fwd_rows["p_raw"] >= THR_RAW].copy()
    fwd_leg = {"n": int(len(fwd_tail)), "n_fwd_all": int(len(fwd_rows)),
               "dates": int(fwd_tail["date"].nunique())}
    for method, pcol in (("raw", "p_raw"), ("beta", "p_beta"), ("platt", "p_platt")):
        if not len(fwd_tail):
            continue
        p = clip_p(fwd_tail[pcol].to_numpy(float))
        y = fwd_tail["hit"].to_numpy(float)
        br = float(np.mean((p - y) ** 2))
        ll = float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p))))
        roi = eval_roi_selected(p, y, fwd_tail["ask"].to_numpy(float), fwd_tail["date"].to_numpy(),
                                fwd_tail["gid"].to_numpy(), SEED + 8100 + zlib.crc32(method.encode()) % 100)
        fwd_leg[method] = {"mean_p": float(p.mean()), "brier": br, "logloss": ll, "roi": roi}
    fwd_rho = fit_rho(fwd_tail, "p_beta", bootstrap=True, seed=8200, label="fwd_tail_NCAAB") if len(fwd_tail) >= 50 else None
    fwd_res["leg_tail"] = fwd_leg
    fwd_res["rho_test"] = fwd_rho
    if fwd_rho is not None:
        fwd_tests.append({"family": "fwd_rho", "scope": "NCAAB_FWD", "model": "beta",
                          "metric": "rho>0", "estimate": fwd_rho["rho"], "p": fwd_rho["p_lr"]})

    # B) all-sport Dec 1-16 forward execution sanity from fs_parlay_forward_legs
    try:
        fw = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet")
        fw["date"] = fw["date"].astype(str).str.slice(0, 10)
        fw = fw[(fw["date"] >= "2026-12-01") & (fw["date"] <= "2026-12-16")].copy()
        fw = fw[~fw["date"].isin(BAD_DATES)]
        rho_pool_last = season_pool["2025-26"]["rho_date_pooled"]["rho"]
        bb_pool_last = (season_pool["2025-26"]["bb_pooled"]["alpha"],
                        season_pool["2025-26"]["bb_pooled"]["beta"])
        # build tickets using f_p_model as leg prob, cohort f_p_model>=0.90 (proxy model)
        fw = fw.rename(columns={"f_p_model": "p_fwd"})
        fw["p_raw"] = np.clip(fw["p_fwd"].astype(float), 1e-6, 1 - 1e-6)
        fw["p_beta"] = np.clip(fw["fair"].astype(float), 1e-6, 1 - 1e-6)
        fw["p_platt"] = fw["p_beta"]
        fw["hit"] = fw["hit"].astype(float)
        fw["ask"] = np.clip(fw["ask"].astype(float), 1e-4, 0.9999)
        fw["sport"] = fw["sport"].astype(str)
        fw["gid"] = fw["gid"].astype(str)
        # only rows with price_source kalshi_ask
        fw["price_source"] = fw["price_source"].astype(str)
        fw = fw[fw["price_source"] == "kalshi_ask"].reset_index(drop=True)
        tk_fw = build_scope_tickets(fw, False, "p_raw", THR_RAW, {}, rho_pool_last,
                                    {}, bb_pool_last, label="fwd_allsport")
        fwd_res["allsport_forward"] = {"n_legs": int(len(fw)), "dates": int(fw["date"].nunique()),
                                       "rho_date_used": rho_pool_last,
                                       "source": "fs_parlay_forward_legs kalshi_ask, p=f_p_model(proxy), p_market=fair(proxy for p_platt)"}
        for K in KS:
            met = ticket_metrics(tk_fw.get(K), seed=8500 + K)
            if met is not None:
                fwd_res["allsport_forward"][str(K)] = met
                for c in ("beta_ind", "beta_cop", "raw_ind"):
                    if c in met:
                        fwd_tests.append({"family": "fwd_allsport_ratio", "scope": "ALL_FWD", "K": K,
                                          "model": c, "metric": "ratio_pred_over_realized",
                                          "estimate": met[c]["ratio_pred_over_realized"], "p": met[c]["ratio_p"]})
        fw_tail = fw[fw["p_raw"] >= THR_RAW]
        if len(fw_tail):
            p = clip_p(fw_tail["p_raw"].to_numpy(float)); y = fw_tail["hit"].to_numpy(float)
            roi = eval_roi_selected(p, y, fw_tail["ask"].to_numpy(float), fw_tail["date"].to_numpy(),
                                    fw_tail["gid"].to_numpy(), SEED + 8600)
            fwd_res["allsport_forward"]["leg_tail_fp_model"] = {
                "n": int(len(fw_tail)), "mean_p": float(p.mean()), "hit": float(y.mean()),
                "brier": float(np.mean((p - y) ** 2)), "roi": roi}
    except Exception as e:
        log("allsport forward failed", repr(e))
    tests.extend(fwd_tests)
    log("forward done", time.time() - t0)

    # ---------------- multiplicity (BH + Holm over EVERY test) ----------------
    td = pd.DataFrame(tests)
    td["p"] = pd.to_numeric(td["p"], errors="coerce")
    td = td[np.isfinite(td["p"])].reset_index(drop=True)
    p = td["p"].to_numpy(float)
    m = len(p)
    order = np.argsort(p)
    ranks = np.empty(m)
    ranks[order] = np.arange(1, m + 1)
    q_bh = np.empty(m)
    # BH
    p_sorted = p[order]
    q_sorted = p_sorted * m / np.arange(1, m + 1)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q_bh[order] = np.clip(q_sorted, 0, 1)
    # Holm
    q_holm_sorted = np.minimum(1.0, np.maximum.accumulate(p_sorted * (m - np.arange(1, m + 1) + 1)))
    q_holm = np.empty(m)
    q_holm[order] = np.clip(q_holm_sorted, 0, 1)
    td["q_bh_global"] = q_bh
    td["q_holm_global"] = q_holm
    # family-level too
    td["q_bh_family"] = np.nan
    td["q_holm_family"] = np.nan
    for fam, g in td.groupby("family"):
        pi = g["p"].to_numpy(float)
        o = np.argsort(pi)
        mm = len(pi)
        qs = np.minimum.accumulate((pi[o] * mm / np.arange(1, mm + 1))[::-1])[::-1]
        bh = np.empty(mm); bh[o] = np.clip(qs, 0, 1)
        hs = np.minimum(1.0, np.maximum.accumulate(pi[o] * (mm - np.arange(1, mm + 1) + 1)))
        hh = np.empty(mm); hh[o] = np.clip(hs, 0, 1)
        td.loc[g.index, "q_bh_family"] = bh
        td.loc[g.index, "q_holm_family"] = hh
    tests_list = td.to_dict(orient="records")
    log("multiplicity tests", m)

    # attach q-values to headline ticket results (ratio + diffs) for report convenience
    def attach_q(scope_name, K, met):
        if met is None:
            return
        for c in MODEL_KEYS:
            if c not in met:
                continue
            mask = ((td["family"] == "ticket_ratio") & (td["scope"] == scope_name) &
                    (td["K"] == K) & (td["model"] == c) &
                    (td["metric"] == "ratio_pred_over_realized"))
            if mask.any():
                rr = td[mask].iloc[0]
                met[c]["q_bh"] = float(rr["q_bh_global"]); met[c]["q_holm"] = float(rr["q_holm_global"])
        if "diffs" in met:
            for kk, vv in met["diffs"].items():
                mask = ((td["family"] == "ticket_diff") & (td["scope"] == scope_name) &
                        (td["K"] == K) & (td["model"] == kk))
                if mask.any():
                    rr = td[mask].iloc[0]
                    vv["q_bh"] = float(rr["q_bh_global"]); vv["q_holm"] = float(rr["q_holm_global"])
    for K in KS:
        attach_q("pooled_OOS", K, ticket_results["pooled_OOS"].get(str(K)))
    for tes in ("2024-25", "2025-26", "2026-27"):
        for K in KS:
            attach_q(f"season_{tes}", K, ticket_results["by_season"][tes].get(str(K)))
    for sport in ("NBA", "NFL", "NHL", "NCAAB"):
        for K in KS:
            attach_q(f"sport_{sport}", K, ticket_results["by_sport"][sport].get(str(K)))
    for K in KS:
        attach_q("NCAAB_FWD", K, fwd_res["NCAAB_FWD"].get(str(K)))

    # attach q to rho_report rows by matching tests
    def rho_q(fam, scope_like):
        mask = (td["family"] == fam) & (td["scope"].astype(str).str.contains(scope_like, regex=False))
        if mask.any():
            return float(td[mask].iloc[0]["q_bh_global"]), float(td[mask].iloc[0]["q_holm_global"])
        return None, None
    for row in rho_report["sport_fold_train"]:
        qb, qh = rho_q("rho_train_tail", f"{row['sport']}|{row['test_season']}")
        row["q_bh"], row["q_holm"] = qb, qh
    for row in rho_report["season_pooled_train"]:
        mask = ((td["family"] == "rho_pooled_train") & (td["scope"] == row["test_season"]))
        if mask.any():
            row["q_bh"] = float(td[mask].iloc[0]["q_bh_global"])
            row["q_holm"] = float(td[mask].iloc[0]["q_holm_global"])
    for row in rho_report["sport_season_test"]:
        mask = ((td["family"] == "rho_test_tail") & (td["scope"] == f"{row['sport']}|{row['season']}"))
        if mask.any():
            row["q_bh"] = float(td[mask].iloc[0]["q_bh_global"])
            row["q_holm"] = float(td[mask].iloc[0]["q_holm_global"])
    for row in rho_report["season_pooled_test"]:
        mask = ((td["family"] == "rho_test_pooled") & (td["scope"] == row["season"]))
        if mask.any():
            row["q_bh"] = float(td[mask].iloc[0]["q_bh_global"])
            row["q_holm"] = float(td[mask].iloc[0]["q_holm_global"])
    for row in market_tests:
        sc = row["group"] if row["group_type"] != "market" else f"market|{row['group']}"
        if row["group_type"] == "all":
            sc = "ALL"
        elif row["group_type"] == "side":
            sc = f"side|{row['group']}"
        mask = ((td["family"] == "rho_market") & (td["scope"] == sc))
        if mask.any():
            row["q_bh"] = float(td[mask].iloc[0]["q_bh_global"])
            row["q_holm"] = float(td[mask].iloc[0]["q_holm_global"])

    # ---------------- canonical prediction tables + variant CSVs ----------------
    # Main leg-level canonical file (primary OOS tail cohort, beta model)
    main_leg = leg_tail[["date", "gid", "sport", "season", "hit", "p_raw", "p_beta", "p_platt",
                         "ask", "price_source", "market", "side"]].copy()
    main_leg = main_leg.rename(columns={"hit": "outcome", "ask": "p_market", "p_beta": "p_model"})
    main_leg_path = HERE / "fbq048_cross_game_slate_factor_long_tickets_preds.csv"
    main_leg[["outcome", "date", "gid", "p_market", "p_model", "sport", "season", "price_source",
              "market", "side", "p_raw", "p_platt"]].to_csv(main_leg_path, index=False)

    # ticket-level canonical CSVs per variant (pooled OOS, all K pooled)
    ticket_variants = {}
    for K in KS:
        tdf = pooled_tickets[K]
        if tdf is None:
            continue
        ticket_variants[K] = tdf
    variant_cols = {"beta_ind": "beta_ind", "beta_cop": "beta_cop", "beta_bb": "beta_bb",
                    "raw_ind": "raw_ind", "platt_ind": "platt_ind", "platt_cop": "platt_cop"}
    variant_paths = {}
    for vname, col in variant_cols.items():
        parts = []
        for K, tdf in ticket_variants.items():
            d = pd.DataFrame({
                "outcome": tdf["y"].to_numpy(),
                "date": tdf["date"].to_numpy(),
                "gid": tdf["gid"].astype(str).to_numpy(),
                "p_market": tdf["ask"].to_numpy(),
                "p_model": tdf[col].to_numpy(),
                "k": np.full(len(tdf), K),
            })
            parts.append(d)
        if parts:
            vdf = pd.concat(parts, ignore_index=True)
            path = HERE / f"fbq048_tickets_{vname}_preds.csv"
            vdf.to_csv(path, index=False)
            variant_paths[vname] = str(path)

    # ---------------- assemble JSON ----------------
    summary = {
        "study_id": "FBQ-048",
        "title": "Cross-game slate (date) latent factor for long multi-game 90%+ tickets",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "constants": {"seed": SEED, "B_boot": B_BOOT, "T_per_date": T_PER_DATE,
                      "KS": list(KS), "threshold_raw": THR_RAW,
                      "bad_dates_excluded": sorted(BAD_DATES),
                      "fee_formula": "ceil(7*a*(1-a))/100 per $1 contract (taker)"},
        "data": {"panel_rows": int(len(panel)),
                 "panel_by_sport_season": {f"{k[0]}|{k[1]}": int(v) for k, v in
                                           panel.groupby(["sport", "season"]).size().items()},
                 "test_rows_primary": int(len(test_all)),
                 "test_by_sport_season": {f"{k[0]}|{k[1]}": int(v) for k, v in
                                          test_all.groupby(["sport", "season"]).size().items()},
                 "fwd_rows": int(len(fwd_rows))},
        "folds": fold_meta,
        "season_pool": season_pool,
        "rho_report": rho_report,
        "market_type_rho": market_tests,
        "ticket_results": ticket_results,
        "ticket_sensitivity_beta090": sens,
        "leg_tail_results": leg_results,
        "forward_dec2026": fwd_res,
        "multiplicity": {"n_tests_total": int(m),
                         "n_tests_by_family": {k: int(v) for k, v in td["family"].value_counts().items()},
                         "tests": tests_list},
        "artifacts": {"main_preds_csv": str(main_leg_path), "ticket_variant_csvs": variant_paths},
        "verdict": None,
    }

    # Placeholder verdict computed below after inspecting data; write raw JSON first
    with open(HERE / "fbq048_cross_game_slate_factor_long_tickets.json", "w") as f:
        json.dump(json_clean(summary), f, indent=2)
    log("wrote JSON", time.time() - t0)

    # save tests CSV for audit (small)
    td.to_csv(HERE / "fbq048_cross_game_slate_factor_long_tickets_tests.csv", index=False)
    return summary, td, main_leg_path, variant_paths


if __name__ == "__main__":
    main()
