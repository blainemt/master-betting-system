#!/usr/bin/env python3
"""FBQ-766: Hierarchical calibration for high-probability legs.

Research only.  All outputs stay under research/freebuff_runs/.  SQLite is opened
read-only with URI mode=ro.  No live processes, recorders, APIs, bets, secrets,
or git actions are touched.

Hypotheses tested separately:
  H1-FBQ723: coherent alternate-rung outcomes from box scores + multinomial
             ladder calibration reduce ladder inversions / improve OOS scoring.
  H2-FBQ723: Venn-Abers interval widths identify high-prob legs where abstaining
             improves fee-adjusted ROI.
  H1-DISC006: beta calibration partially pooled across sport and market improves
              90%+ leg calibration over global temperature scaling.
  H2-DISC006: temperature scaling conditioned on quote liquidity and time to tip
              reduces overconfidence in thin markets.
Feature discovery (t2735u): PBP and DuckDB candidate variables tested with strict
walk-forward OOS and BH/Holm correction.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import pickle
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm
from sklearn.isotonic import IsotonicRegression

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
STEM = "fbq766_ml_hierarchical_tail_calibration"
REPORT = OUT / f"{STEM}.md"
METRICS = OUT / f"{STEM}.json"
PREDS = OUT / f"{STEM}_preds.csv"
WORK = OUT / "fbq766_work"
HIST = OUT / "fs_parlay_legs.parquet"
FWD = OUT / "fs_parlay_forward_legs.parquet"
NBA_BASE = OUT / "fs_nba_base.parquet"
BOX = OUT / "fbq491_work/box_all.pkl"
SNAPS = ROOT / "research/model_continuous/quote_time_log/log/*.parquet"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_DB = ROOT / "data/odds_hist.db"
SHADOW = OUT / "fbq404_work/shadow_sim.parquet"
MAKER = OUT / "maker_fill_simulator.py"
FROZEN_EVAL = OUT / "frozen_evaluator.py"
BLIND_RECOMP = OUT / "blind_recompute.py"
VERIFY = OUT / "verify_study_evidence.py"
PBP_SLIM_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
PBP_RAW_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")

SEED = 20261226
B_BOOT = 2000
ASK_MIN = 0.90
CLIP_LO, CLIP_HI = 1e-4, 1.0 - 1e-4
FEE_RATE = 0.07
BAD_DATES = {"2026-11-28", "2026-11-29"}
MIN_F3_DATES = 15
MIN_F3_ROWS = 23000


def log(msg: str) -> None:
    print(f"[fbq766 {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def nk_norm(s: pd.Series) -> pd.Series:
    return s.fillna("").astype(str).str.lower().str.replace(r"[^a-z0-9]", "", regex=True)


def clip_p(p):
    return np.clip(np.asarray(p, dtype=float), CLIP_LO, CLIP_HI)


def logit(p):
    p = clip_p(p)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -40.0, 40.0)))


def fee_vec(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logloss_vec(y, p):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def metrics(y, p):
    y = np.asarray(y, dtype=float)
    p = clip_p(p)
    return {
        "n": int(len(y)),
        "brier": float(np.mean((y - p) ** 2)),
        "logloss": float(np.mean(logloss_vec(y, p))),
        "ece": float(ece_high(y, p)),
        "mean_p": float(np.mean(p)),
        "hit_rate": float(np.mean(y)),
    }


def ece_high(y, p):
    edges = np.array([0.0, 0.50, 0.80, 0.85, 0.90, 0.92, 0.94, 0.96, 0.98, 1.0000001])
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    idx = np.digitize(p, edges[1:-1], right=False)
    n = max(len(y), 1)
    total = 0.0
    for b in np.unique(idx):
        m = idx == b
        if m.sum():
            total += (m.sum() / n) * abs(float(p[m].mean() - y[m].mean()))
    return float(total)


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    ranked = p[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.clip(ranked, 0.0, 1.0)
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    adj_sorted = np.empty(m)
    prev = 0.0
    for i, idx in enumerate(order):
        val = min(1.0, p[idx] * (m - i))
        prev = max(prev, val)
        adj_sorted[i] = prev
    out = np.empty(m)
    out[order] = adj_sorted
    return out


class ClusterBoot:
    """Cluster bootstrap with cached multinomial resampling weights."""

    def __init__(self, cluster_values, B=B_BOOT, seed=SEED):
        codes, uniq = pd.factorize(pd.Series(cluster_values).astype(str), sort=True)
        self.codes = codes
        self.G = len(uniq)
        self.B = B
        rng = np.random.default_rng(seed)
        if self.G <= 0:
            self.W = np.zeros((1, 1))
        else:
            self.W = rng.multinomial(self.G, np.full(self.G, 1.0 / self.G), size=B).astype(float)

    def delta(self, diff):
        diff = np.asarray(diff, dtype=float)
        G = self.G
        s = np.bincount(self.codes, weights=diff, minlength=G)
        n = np.bincount(self.codes, minlength=G).astype(float)
        denom = np.maximum(self.W @ n, 1e-12)
        boot = (self.W @ s) / denom
        point = float(diff.mean()) if len(diff) else 0.0
        lo, hi = np.percentile(boot, [2.5, 97.5]) if len(boot) else (point, point)
        p2 = 2.0 * min(float(np.mean(boot <= 0.0)), float(np.mean(boot >= 0.0)))
        if np.mean(boot <= 0.0) == 0.0 or np.mean(boot >= 0.0) == 0.0:
            p2 = min(p2, 1.0 / max(len(boot), 1))
        return {"point": point, "ci": [float(lo), float(hi)], "p_two": float(min(1.0, p2))}

    def roi(self, profit, cost):
        profit = np.asarray(profit, dtype=float)
        cost = np.asarray(cost, dtype=float)
        G = self.G
        sp = np.bincount(self.codes, weights=profit, minlength=G)
        sc = np.bincount(self.codes, weights=cost, minlength=G)
        den = self.W @ sc
        boot = np.where(den > 1e-12, (self.W @ sp) / np.maximum(den, 1e-12), 0.0)
        tot_cost = float(cost.sum())
        point = float(profit.sum() / tot_cost) if tot_cost > 0 else 0.0
        lo, hi = np.percentile(boot, [2.5, 97.5])
        p_one = float(np.mean(boot <= 0.0))
        p_two = 2.0 * min(float(np.mean(boot <= 0.0)), float(np.mean(boot >= 0.0)))
        return {"point": point, "ci": [float(lo), float(hi)], "p_one": float(min(1.0, p_one)),
                "p_two": float(min(1.0, p_two)), "stake": tot_cost,
                "profit": float(profit.sum())}


def clean_json(obj):
    if isinstance(obj, dict):
        return {str(k): clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_json(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    return obj


# ---------------- calibration models ----------------
def fit_temperature(p, y):
    x = logit(p)
    y = np.asarray(y, dtype=float)

    def obj_grad(z):
        s = math.exp(np.clip(z[0], -10, 10))
        eta = s * x
        q = sigmoid(eta)
        ll = float(np.mean(np.logaddexp(0, eta) - y * eta) + 1e-8 * z[0] ** 2)
        g = float(np.mean((q - y) * x * s) + 2e-8 * z[0])
        return ll, np.array([g])

    r = minimize(obj_grad, np.array([0.0]), jac=True, method="L-BFGS-B")
    return {"s": float(math.exp(np.clip(r.x[0], -10, 10))), "z": float(r.x[0])}


def apply_temperature(p, prm):
    return clip_p(sigmoid(prm["s"] * logit(p)))


def fit_platt(p, y):
    x = logit(p)
    y = np.asarray(y, dtype=float)

    def obj_grad(theta):
        eta = theta[0] + theta[1] * x
        q = sigmoid(eta)
        ll = float(np.mean(np.logaddexp(0, eta) - y * eta) + 1e-8 * np.sum(theta ** 2))
        r = (q - y) / len(y)
        g = np.array([float(r.sum()), float(np.dot(r, x))]) + 2e-8 * theta
        return ll, g

    r = minimize(obj_grad, np.array([0.0, 1.0]), jac=True, method="L-BFGS-B")
    return {"a": float(r.x[0]), "b": float(r.x[1])}


def apply_platt(p, prm):
    return clip_p(sigmoid(prm["a"] + prm["b"] * logit(p)))


def fit_beta(p, y):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    lp, lq = np.log(p), np.log(1.0 - p)

    def obj_grad(theta):
        a, b, c = theta
        eta = a * lp - b * lq + c
        q = sigmoid(eta)
        ll = float(np.mean(np.logaddexp(0, eta) - y * eta) + 1e-6 * np.sum(theta ** 2))
        r = (q - y) / len(y)
        g = np.array([float(np.dot(r, lp)), float(-np.dot(r, lq)), float(r.sum())]) + 2e-6 * theta
        return ll, g

    r = minimize(obj_grad, np.array([1.0, 1.0, 0.0]), jac=True, method="L-BFGS-B",
                 bounds=[(0, None), (0, None), (None, None)])
    return {"a": float(r.x[0]), "b": float(r.x[1]), "c": float(r.x[2])}


def apply_beta(p, prm):
    p = clip_p(p)
    return clip_p(sigmoid(prm["a"] * np.log(p) - prm["b"] * np.log(1.0 - p) + prm["c"]))


def _beta_hier_fit_core(p, y, codes, G, lam):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    F = np.column_stack([np.log(p), -np.log(1.0 - p), np.ones(len(p))])

    def obj_grad(theta):
        th = theta[:3]
        delta = theta[3:].reshape(G, 3)
        eta = F @ th + np.sum(F * delta[codes], axis=1)
        q = sigmoid(eta)
        ll = float(np.mean(np.logaddexp(0, eta) - y * eta) + lam * np.sum(delta ** 2) / max(G, 1))
        r = (q - y) / len(y)
        g_th = F.T @ r
        dmat = np.zeros((G, 3))
        np.add.at(dmat, codes, F * r[:, None])
        g_del = dmat + (2.0 * lam / max(G, 1)) * delta
        return ll, np.concatenate([g_th, g_del.ravel()])

    x0 = np.zeros(3 + 3 * G)
    x0[:3] = [1.0, 1.0, 0.0]
    r = minimize(obj_grad, x0, jac=True, method="L-BFGS-B", options={"maxiter": 400})
    x = r.x
    return {"theta": x[:3], "delta": x[3:].reshape(G, 3)}


def fit_beta_hier(p, y, groups, lam=0.01):
    groups = pd.Series(groups).astype(str).to_numpy()
    uniq = sorted(set(groups))
    gmap = {g: i for i, g in enumerate(uniq)}
    codes = np.array([gmap[g] for g in groups], dtype=int)
    prm = _beta_hier_fit_core(p, y, codes, len(uniq), lam)
    prm["groups"] = uniq
    prm["lam"] = float(lam)
    return prm


def apply_beta_hier(p, prm, groups):
    p = clip_p(p)
    groups = pd.Series(groups).astype(str).to_numpy()
    gmap = {g: i for i, g in enumerate(prm["groups"])}
    delta = prm["delta"]
    th = prm["theta"]
    F = np.column_stack([np.log(p), -np.log(1.0 - p), np.ones(len(p))])
    eta = F @ th
    for g, i in gmap.items():
        m = groups == g
        if m.any():
            eta[m] += F[m] @ delta[i]
    return clip_p(sigmoid(eta))


def fit_beta_hier_selected(p, y, groups, dates, lambdas=(0.001, 0.01, 0.1, 1.0)):
    dates = pd.to_datetime(pd.Series(dates)).astype(str).to_numpy()
    uniq = np.sort(np.unique(dates))
    if len(uniq) >= 6:
        cut = uniq[int(len(uniq) * 0.70)]
        tr = dates < cut
        va = ~tr
        if tr.sum() >= 100 and va.sum() >= 50:
            best = (None, float("inf"))
            for lam in lambdas:
                try:
                    prm = fit_beta_hier(np.asarray(p)[tr], np.asarray(y)[tr], np.asarray(groups)[tr], lam)
                    pred = apply_beta_hier(np.asarray(p)[va], prm, np.asarray(groups)[va])
                    ll = float(np.mean(logloss_vec(np.asarray(y)[va], pred)))
                    if ll < best[1]:
                        best = (lam, ll)
                except Exception:
                    continue
            if best[0] is not None:
                return fit_beta_hier(p, y, groups, best[0]), {"selected_lam": float(best[0]),
                                                               "inner_val_logloss": float(best[1])}
    prm = fit_beta_hier(p, y, groups, 0.01)
    return prm, {"selected_lam": 0.01, "inner_val_logloss": None}


def fit_temp_features(p, y, Z, ridge=1e-4):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    x = logit(p)
    Z = np.asarray(Z, dtype=float)
    if Z.ndim == 1:
        Z = Z[:, None]

    def obj_grad(theta):
        s = np.exp(np.clip(theta[0] + Z @ theta[1:], -10, 10))
        eta = s * x
        q = sigmoid(eta)
        ll = float(np.mean(np.logaddexp(0, eta) - y * eta) + ridge * np.sum(theta[1:] ** 2))
        r = (q - y) / len(y)
        w = r * x * s
        g0 = float(w.sum())
        gz = Z.T @ w + 2.0 * ridge * theta[1:]
        return ll, np.concatenate([[g0], gz])

    x0 = np.zeros(1 + Z.shape[1])
    r = minimize(obj_grad, x0, jac=True, method="L-BFGS-B", options={"maxiter": 300})
    return {"g0": float(r.x[0]), "g": r.x[1:].astype(float)}


def apply_temp_features(p, Z, prm):
    Z = np.asarray(Z, dtype=float)
    if Z.ndim == 1:
        Z = Z[:, None]
    s = np.exp(np.clip(prm["g0"] + Z @ prm["g"], -10, 10))
    return clip_p(sigmoid(s * logit(p)))


def rank_z(x):
    s = pd.Series(np.asarray(x, dtype=float))
    return (s.rank(pct=True) * 2.0 - 1.0).to_numpy()


def standardize(train_x, test_x):
    tr = np.asarray(train_x, dtype=float)
    te = np.asarray(test_x, dtype=float)
    mu = float(np.nanmean(tr))
    sd = float(np.nanstd(tr))
    if not math.isfinite(sd) or sd < 1e-12:
        sd = 1.0
    return (tr - mu) / sd, (te - mu) / sd


def venn_abers(train_p, train_y, test_p, grid=3):
    """Inductive Venn-Abers interval for isotonic regression on a rounded grid."""
    train_p = clip_p(train_p)
    test_p = clip_p(test_p)
    tdf = pd.DataFrame({"x": np.round(train_p, grid), "y": np.asarray(train_y, dtype=float)})
    agg = tdf.groupby("x", as_index=False).agg(s=("y", "sum"), n=("y", "size"))
    xs = agg.x.to_numpy(float)
    sums = agg.s.to_numpy(float)
    cnts = agg.n.to_numpy(float)
    means = sums / cnts
    cache = {}
    qs = np.unique(np.round(test_p, grid))
    for q in qs:
        idx = np.where(np.isclose(xs, q, atol=1e-9))[0]
        if len(idx):
            i = idx[0]
            base_x = xs.copy()
            base_w = cnts.copy()
            base_s = sums.copy()
            base_w[i] = cnts[i] + 1.0
            lo_s = base_s.copy(); lo_s[i] = sums[i] + 0.0
            hi_s = base_s.copy(); hi_s[i] = sums[i] + 1.0
            lo_y = lo_s / base_w
            hi_y = hi_s / base_w
            xa, wa = base_x, base_w
        else:
            xa = np.append(xs, q)
            wa = np.append(cnts, 1.0)
            lo_y = np.append(means, 0.0)
            hi_y = np.append(means, 1.0)
        iso0 = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip")
        iso0.fit(xa, lo_y, sample_weight=wa)
        iso1 = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip")
        iso1.fit(xa, hi_y, sample_weight=wa)
        lo = float(iso0.predict([q])[0])
        hi = float(iso1.predict([q])[0])
        if hi < lo:
            lo, hi = hi, lo
        cache[float(q)] = (lo, hi)
    qr = np.round(test_p, grid)
    lo = np.array([cache[float(q)][0] for q in qr])
    hi = np.array([cache[float(q)][1] for q in qr])
    return lo, hi


def ladder_market_params(lines, p_mkt):
    """Fit normal (mu, log_sigma) to monotone market over probabilities."""
    L = np.asarray(lines, dtype=float)
    p = clip_p(p_mkt)
    if len(L) < 2:
        return None
    iso = IsotonicRegression(increasing=False, y_min=CLIP_LO, y_max=CLIP_HI, out_of_bounds="clip")
    try:
        p_mono = iso.fit_transform(L, p)
    except Exception:
        p_mono = np.minimum.accumulate(p)
    z = norm.ppf(np.clip(p_mono, 1e-4, 1.0 - 1e-4))
    if not np.all(np.isfinite(z)):
        return None
    slope, intercept = np.polyfit(L, z, 1)
    if not math.isfinite(slope) or slope >= -1e-6:
        return None
    sigma = -1.0 / slope
    mu = -intercept / slope
    if not (math.isfinite(mu) and math.isfinite(sigma)) or sigma <= 0 or sigma > 500:
        return None
    return mu, math.log(sigma), p_mono


def fit_multinomial_ladder(train_lad: pd.DataFrame, centers: dict = None, lam=1e-3):
    """Fit per-market location-scale normal ladder recalibration on rung rows."""
    if centers is None:
        centers = {}
        for m, g in train_lad.groupby("market"):
            centers[m] = {
                "mu": float(np.median(g["mu_mkt"])),
                "ls": float(np.median(g["ls_mkt"])),
            }
    params = {}
    for m, g in train_lad.groupby("market"):
        c = centers[m]
        L = g["line"].to_numpy(float)
        y = g["y"].to_numpy(float)
        mu = g["mu_mkt"].to_numpy(float)
        ls = g["ls_mkt"].to_numpy(float)
        cmu, cls = c["mu"], c["ls"]

        def obj(theta):
            a, b, cc, q, r = theta
            mu_out = cmu + a + b * (mu - cmu) + cc * (ls - cls)
            ls_out = cls + q + r * (ls - cls)
            sig = np.exp(np.clip(ls_out, -5, 5))
            pr = clip_p(norm.cdf((mu_out - L) / sig))
            ll = float(np.mean(-(y * np.log(pr) + (1.0 - y) * np.log(1.0 - pr))))
            pen = lam * (a * a + (b - 1.0) ** 2 + cc * cc + q * q + (r - 1.0) ** 2)
            return ll + pen

        r0 = minimize(obj, np.array([0.0, 1.0, 0.0, 0.0, 1.0]), method="Nelder-Mead",
                      options={"maxiter": 600, "fatol": 1e-7, "xatol": 1e-5})
        params[m] = [float(v) for v in r0.x]
    return {"centers": centers, "params": params, "lam": float(lam)}


def predict_multinomial_ladder(lad: pd.DataFrame, model: dict):
    prm = model["params"]
    centers = model["centers"]
    out = np.empty(len(lad), dtype=float)
    for m, idx in lad.groupby("market").groups.items():
        g = lad.loc[idx]
        if m not in prm:
            mu = g["mu_mkt"].to_numpy(float)
            sig = np.exp(g["ls_mkt"].to_numpy(float))
        else:
            c = centers[m]
            a, b, cc, q, r = prm[m]
            cmu, cls = c["mu"], c["ls"]
            mu = cmu + a + b * (g["mu_mkt"].to_numpy(float) - cmu) + cc * (g["ls_mkt"].to_numpy(float) - cls)
            ls_out = cls + q + r * (g["ls_mkt"].to_numpy(float) - cls)
            sig = np.exp(np.clip(ls_out, -5, 5))
        out[lad.index.get_indexer(idx)] = clip_p(norm.cdf((mu - g["line"].to_numpy(float)) / sig))
    return out


# ---------------- data loading ----------------
def load_duck_micro():
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    try:
        pl = pd.read_sql("""select event_id, commence_time, snapshot_ts, book, market, player, line, over_price, under_price
                           from prop_lines where sport='basketball_nba'""", con)
    finally:
        con.close()
    pl["commence"] = pd.to_datetime(pl["commence_time"], utc=True, errors="coerce")
    pl["snap"] = pd.to_datetime(pl["snapshot_ts"], utc=True, errors="coerce")
    pl["date"] = pl["commence"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    pl["nk"] = nk_norm(pl["player"])
    mm = {"player_points": "pts", "player_rebounds": "reb", "player_assists": "ast", "player_threes": "tpm"}
    pl["market2"] = pl["market"].map(mm)
    pl = pl[pl["market2"].notna() & pl["line"].notna()].copy()
    pl["lead_min"] = (pl["commence"] - pl["snap"]).dt.total_seconds() / 60.0
    key = ["event_id", "nk", "market2", "book"]
    pl = pl.sort_values(key + ["snap"])
    last = pl.groupby(key, as_index=False).tail(1).copy()
    first = pl.groupby(key, as_index=False).head(1)[key + ["line", "snap", "lead_min"]].rename(
        columns={"line": "line0", "snap": "snap0", "lead_min": "lead0"})
    last = last.merge(first, on=key, how="left")

    def am2p(x):
        x = pd.to_numeric(x, errors="coerce")
        return np.where(x > 0, 100.0 / (x + 100.0), -x / (-x + 100.0))

    last["over_p"] = am2p(last["over_price"])
    last["move"] = (last["line"] - last["line0"]).abs()
    agg = last.groupby(["date", "nk", "market2"]).agg(
        duck_nbooks=("book", "nunique"),
        duck_line_std=("line", "std"),
        duck_over_p_std=("over_p", "std"),
        duck_line_move=("move", "median"),
        duck_quote_lead_min=("lead_min", "median"),
        duck_n_snapshots=("snap", "nunique"),
    ).reset_index().rename(columns={"market2": "market"})
    agg["duck_line_std"] = agg["duck_line_std"].fillna(0.0)
    agg["duck_over_p_std"] = agg["duck_over_p_std"].fillna(0.0)
    agg["duck_line_move"] = agg["duck_line_move"].fillna(0.0)
    return agg


def parse_pbp_features():
    box = pickle.load(open(BOX, "rb"))
    box["gid"] = box["gid"].astype(str)
    box["pid"] = box["pid"].astype(str)
    gmap = box.drop_duplicates("gid")[["gid", "date_et", "season_label"]].copy()
    gmap["date_et"] = gmap["date_et"].astype(str)
    ginfo = {r.gid: (r.date_et, str(r.season_label)) for r in gmap.itertuples(index=False)}
    b26 = box[box["season_label"].astype(str) == "2026-27"].dropna(subset=["name"]).copy()
    b26["nk"] = nk_norm(b26["name"])
    map26 = {(r.gid, r.pid): r.nk for r in b26.itertuples(index=False)}
    base_map_df = pd.read_parquet(NBA_BASE, columns=["gid", "pid", "player"])
    base_map_df["gid"] = base_map_df["gid"].astype(str)
    base_map_df["pid"] = base_map_df["pid"].astype(str)
    base_map_df["nk"] = nk_norm(base_map_df["player"])
    base_map_df = base_map_df.drop_duplicates(["gid", "pid"])
    mapbase = {(r.gid, r.pid): r.nk for r in base_map_df.itertuples(index=False)}

    def is_shot(tl):
        if "free throw" in tl:
            return False
        if any(k in tl for k in ["rebound", "turnover", "foul", "substitution", "timeout", "violation",
                                 "jumpball", "steal", "block", "injury", "review", "delay", "ejection",
                                 "technical", "end "]):
            return False
        return any(k in tl for k in ["shot", "layup", "dunk", "hook", "tip", "fade", "floater"])

    def is_three(txt):
        t = txt.lower()
        return ("three" in t) or ("3-point" in t) or ("3pt" in t) or ("3 point" in t)

    acc = {}
    files = [(p, "slim") for p in sorted(glob.glob(PBP_SLIM_GLOB))]
    files += [(p, "raw") for p in sorted(glob.glob(PBP_RAW_GLOB))]
    for path, kind in files:
        try:
            d = json.load(open(path))
        except Exception:
            continue
        if kind == "slim":
            gid = str(d.get("id", ""))
            plays = d.get("plays") or []
        else:
            gid = str((d.get("header") or {}).get("id", ""))
            plays = d.get("plays") or []
        if not gid or gid not in ginfo or not plays:
            continue
        for pl in plays:
            if kind == "slim":
                typ = str(pl.get("t") or "")
                tm = str(pl.get("tm") or "")
                ath = pl.get("ath") or []
                pid = str(ath[0]) if len(ath) > 0 and ath[0] is not None else ""
                txt = str(pl.get("x") or "")
            else:
                t_obj = pl.get("type")
                typ = str(t_obj.get("text", "")) if isinstance(t_obj, dict) else str(t_obj or "")
                tm_obj = pl.get("team")
                tm = str(tm_obj.get("id", "")) if isinstance(tm_obj, dict) else str(tm_obj or "")
                parts = pl.get("participants") or []
                pid = ""
                if parts and isinstance(parts[0], dict):
                    pid = str((parts[0].get("athlete") or {}).get("id", ""))
                txt = str(pl.get("text") or pl.get("shortDescription") or "")
            if not pid:
                continue
            tl = typ.lower()
            if not is_shot(tl):
                continue
            key = (gid, pid)
            rec = acc.get(key)
            if rec is None:
                rec = [tm, 0, 0]
                acc[key] = rec
            rec[1] += 1
            if is_three(txt):
                rec[2] += 1
    rows = []
    for (gid, pid), (tm, fga, tpa) in acc.items():
        date_et, season = ginfo[gid]
        nk = map26.get((gid, pid)) if season == "2026-27" else mapbase.get((gid, pid))
        if not nk:
            nk = mapbase.get((gid, pid)) or map26.get((gid, pid))
        if not nk:
            continue
        rows.append((gid, pid, nk, date_et, season, tm, fga, tpa))
    if not rows:
        return pd.DataFrame(columns=["gid", "nk", "date_et", "season_label"])
    df = pd.DataFrame(rows, columns=["gid", "pid", "nk", "date_et", "season_label", "team_key", "fga", "tpa"])
    df["team_fga"] = df.groupby(["gid", "team_key"])["fga"].transform("sum")
    df = df.sort_values(["date_et", "gid", "pid"]).drop_duplicates(["gid", "pid"])
    df["shot_share"] = df["fga"] / df["team_fga"].replace(0, np.nan)
    df["three_share"] = np.where(df["fga"] > 0, df["tpa"] / df["fga"].replace(0, np.nan), np.nan)
    g = df.groupby("pid", sort=False)
    df["pbp_fga_vol_prior10"] = g["fga"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).std())
    df["pbp_3pa_share_prior10"] = g["three_share"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    df["pbp_shot_share_prior10"] = g["shot_share"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    df["pbp_team_fga_prior10"] = g["team_fga"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    df["n_pbp_games_prior"] = g.cumcount()
    out = df.groupby(["gid", "nk"], as_index=False).agg(
        date_et=("date_et", "first"),
        season_label=("season_label", "first"),
        pbp_fga_vol_prior10=("pbp_fga_vol_prior10", "mean"),
        pbp_3pa_share_prior10=("pbp_3pa_share_prior10", "mean"),
        pbp_shot_share_prior10=("pbp_shot_share_prior10", "mean"),
        pbp_team_fga_prior10=("pbp_team_fga_prior10", "mean"),
        n_pbp_games_prior=("n_pbp_games_prior", "max"),
    )
    return out


def load_hist_panels(duck_agg):
    cols = ["sport", "season", "date", "gid", "entity", "player_key", "market", "side", "line", "alt_dist",
            "ask", "fair", "hit", "price_source", "actual", "f_mean", "f_sd", "f_z", "f_prior_over",
            "f_rest_days", "f_b2b", "f_blowout", "f_pace", "f_alt_line", "f_p_model"]
    raw = pd.read_parquet(HIST, columns=cols)
    raw["gid"] = raw["gid"].astype(str)
    raw["nk"] = nk_norm(raw["player_key"])
    raw["date"] = raw["date"].astype(str)
    box = pickle.load(open(BOX, "rb"))
    box = box.drop(columns=["name", "nk"], errors="ignore")
    box["gid"] = box["gid"].astype(str)
    box["pid"] = box["pid"].astype(str)
    base_map = pd.read_parquet(NBA_BASE, columns=["gid", "pid", "player"])
    base_map["gid"] = base_map["gid"].astype(str)
    base_map["pid"] = base_map["pid"].astype(str)
    base_map["nk"] = nk_norm(base_map["player"])
    base_map = base_map.drop_duplicates(["gid", "pid"])
    bx = box[box["season_label"].astype(str) != "2026-27"].merge(base_map, on=["gid", "pid"], how="left")
    bx = bx[bx["nk"].notna() & (bx["nk"] != "")].drop_duplicates(["gid", "nk"])
    bx = bx[["gid", "nk", "pts", "reb", "ast", "tpm", "dnp", "min", "date_et", "season_label"]]
    bx = bx.drop_duplicates(["gid", "nk"])
    tx = raw[raw["sport"] == "NBA"].copy()
    tx = tx.merge(bx, on=["gid", "nk"], how="left", suffixes=("", "_box"))
    tx["boxstat"] = np.select([tx["market"] == "pts", tx["market"] == "reb", tx["market"] == "ast"],
                              [tx["pts"], tx["reb"], tx["ast"]], default=tx["tpm"])
    tx["box_matched"] = tx["boxstat"].notna()
    tx["push"] = tx["box_matched"] & (np.isclose(tx["boxstat"], tx["line"]))
    tx["y_box"] = np.where(tx["side"].astype(str).str.upper() == "YES",
                           (tx["boxstat"] > tx["line"]).astype(float),
                           (tx["boxstat"] < tx["line"]).astype(float))
    tx.loc[~tx["box_matched"] | tx["push"], "y_box"] = np.nan
    tx["agree_box_hit"] = (tx["y_box"] == tx["hit"].astype(float))
    tx_nba_all = tx[(tx["price_source"] == "translated_main_fair") & tx["box_matched"] &
                    ~tx["push"] & tx["agree_box_hit"]].copy()
    # coherence audit (over outcomes non-increasing; under non-decreasing)
    coh_bad = 0
    coh_tot = 0
    for (side, _), gs in tx_nba_all.groupby(["side", "market"]):
        pass
    for key, g in tx_nba_all.groupby(["season", "gid", "nk", "market", "side"]):
        if len(g) < 2:
            continue
        coh_tot += 1
        yv = g.sort_values("line")["y_box"].to_numpy()
        if key[-1].upper() == "YES":
            bad = np.any(np.diff(yv) > 1e-9)
        else:
            bad = np.any(np.diff(yv) < -1e-9)
        if bad:
            coh_bad += 1
    p_over = 1.0 - norm.cdf((tx_nba_all["line"] - tx_nba_all["f_mean"]) /
                            tx_nba_all["f_sd"].replace(0, np.nan))
    tx_nba_all["p_parent"] = np.where(tx_nba_all["side"].astype(str).str.upper() == "YES", p_over, 1.0 - p_over)
    tx_nba_all["p_parent"] = clip_p(tx_nba_all["p_parent"].fillna(0.5))
    tx_nba_all["p_market"] = clip_p(tx_nba_all["ask"])
    tx_nba_all["outcome"] = tx_nba_all["y_box"].astype(int)
    tx_nba_all["sport"] = "NBA"
    hi = tx_nba_all[(tx_nba_all["ask"] >= ASK_MIN) & tx_nba_all["f_mean"].notna() &
                    tx_nba_all["f_sd"].notna()].copy()
    # base main-line microstructure
    bcols = ["gid", "player", "stat", "nbooks_all", "lead_min", "has_move", "move", "max_span", "open_lead"]
    bm = pd.read_parquet(NBA_BASE, columns=bcols)
    bm["gid"] = bm["gid"].astype(str)
    bm["nk"] = nk_norm(bm["player"])
    bm = bm.drop_duplicates(["gid", "nk", "stat"])
    bm = bm.rename(columns={"nbooks_all": "base_nbooks", "lead_min": "base_lead_min",
                            "has_move": "base_has_move", "move": "base_move",
                            "max_span": "base_max_span", "open_lead": "base_open_lead"})
    hi = hi.merge(bm[["gid", "nk", "stat", "base_nbooks", "base_lead_min", "base_has_move",
                      "base_move", "base_max_span", "base_open_lead"]],
                  left_on=["gid", "nk", "market"], right_on=["gid", "nk", "stat"], how="left")
    hi = hi.merge(duck_agg, on=["date", "nk", "market"], how="left")
    # NCAAB real-vig high-prob book_game_contract
    nc = raw[(raw["sport"] == "NCAAB") & (raw["price_source"] == "book_game_contract") &
             (raw["ask"] >= ASK_MIN) & raw["hit"].notna() & raw["f_p_model"].notna()].copy()
    nc["sport"] = "NCAAB"
    nc["market"] = "moneyline"
    nc["outcome"] = nc["hit"].astype(int)
    nc["p_market"] = clip_p(nc["ask"])
    nc["p_parent"] = clip_p(nc["f_p_model"])
    nc["box_matched"] = False
    nc["alt_dist"] = 0.0
    nc["buy_no"] = (nc["side"].astype(str).str.upper() == "NO")
    # real-vig NBA high-prob audit count
    cons = raw[(raw["sport"] == "NBA") & (raw["price_source"] == "consensus_main") &
               (raw["ask"] >= ASK_MIN)]
    audit = {
        "nba_proxy_all_rows": int(len(tx_nba_all)),
        "nba_proxy_hi_rows": int(len(hi)),
        "nba_proxy_hi_dates": int(hi["date"].nunique()),
        "nba_proxy_hi_games": int(hi["gid"].nunique()),
        "nba_proxy_box_matched_share": float(tx["box_matched"].mean()) if len(tx) else 0.0,
        "nba_proxy_box_hit_agree_share": float(tx.loc[tx["box_matched"], "agree_box_hit"].mean()),
        "nba_proxy_push_rows": int(tx["push"].sum()),
        "nba_proxy_ladders_checked": int(coh_tot),
        "nba_proxy_ladders_incoherent": int(coh_bad),
        "ncaab_book_hi_rows": int(len(nc)),
        "ncaab_book_hi_dates": int(nc["date"].nunique()),
        "ncaab_book_hi_games": int(nc["gid"].nunique()),
        "nba_consensus_main_hi_rows": int(len(cons)),
        "nba_consensus_main_hi_dates": int(cons["date"].nunique()),
        "translated_main_fair_rows_available": int((raw["price_source"] == "translated_main_fair").sum()),
        "translated_main_fair_used_for_roi_claims": 0,
        "ncaab_book_used_for_roi_claims": 0,
    }
    return hi, tx_nba_all, nc, audit


def load_f3_panel():
    res = {}
    with open(RESULTS) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("ticker") and r.get("result") in ("yes", "no"):
                res[r["ticker"]] = r["result"]
    rd = pd.DataFrame({"ticker": list(res), "result": list(res.values())})
    files = glob.glob(str(SNAPS))
    con = duckdb.connect()
    con.register("results", rd)
    q = """select q.ticker, q.side, q.series, q.sport, q.game_key, q.game_id, q.game_start_utc,
                q.snapshot_ts_utc, q.minutes_to_tip, q.bid, q.ask, q.model_p, q.yes_bid_size,
                q.yes_ask_size, q.volume, q.open_interest, q.player, q.line, q.market_type, r.result
         from read_parquet(?) q join results r using(ticker)
         where q.pregame and q.ask_valid and q.side in ('yes','no') and q.bid > 0 and q.ask > 0
           and q.ask < 1 and q.ask - q.bid between 0 and 0.05 and q.model_p is not null
           and q.minutes_to_tip > 0"""
    df = con.execute(q, [files]).fetchdf()
    con.close()
    df["start"] = pd.to_datetime(df["game_start_utc"], utc=True, errors="coerce")
    df["date"] = df["start"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df["outcome"] = (df["result"] == df["side"]).astype(int)
    df["dist"] = (df["minutes_to_tip"] - 30.0).abs()
    df = df.sort_values(["ticker", "side", "dist", "snapshot_ts_utc"]).drop_duplicates(["ticker", "side"])
    df = df[~df["date"].isin(BAD_DATES)].copy()
    df["spread"] = df["ask"] - df["bid"]
    df["mid"] = (df["bid"] + df["ask"]) / 2.0
    df["p_market"] = clip_p(df["ask"])
    df["p_market_mid"] = clip_p(df["mid"])
    df["p_parent"] = clip_p(df["model_p"])
    series_map = {
        "KXNBAPTS": ("pts", "NBA"), "KXNBAREB": ("reb", "NBA"), "KXNBAAST": ("ast", "NBA"),
        "KXNBA3PT": ("tpm", "NBA"), "KXNCAAMBGAME": ("moneyline", "NCAAB"),
        "KXNCAAMBSPREAD": ("spread", "NCAAB"), "KXNCAAMBTOTAL": ("total", "NCAAB"),
        "KXNHLGAME": ("moneyline", "NHL"), "KXNHLPTS": ("points", "NHL"),
        "KXNHLTOTAL": ("total", "NHL"), "KXNHLSPREAD": ("spread", "NHL"),
    }
    df["market"] = [series_map.get(str(s), (str(s), str(sp)))[0] for s, sp in zip(df["series"], df["sport"])]
    df["gid"] = df["game_key"].astype(str)
    df["game_id"] = df["game_id"].astype(str)
    df["nk"] = nk_norm(df["player"])
    # attach 2026-27 box stats for NBA (names exist in box_all 2026-27)
    box = pickle.load(open(BOX, "rb"))
    box["gid"] = box["gid"].astype(str)
    b26 = box[box["season_label"].astype(str) == "2026-27"].dropna(subset=["name"]).copy()
    b26["nk"] = nk_norm(b26["name"])
    b26 = b26[["gid", "nk", "pts", "reb", "ast", "tpm", "dnp", "min"]].drop_duplicates(["gid", "nk"])
    df = df.merge(b26, left_on=["game_id", "nk"], right_on=["gid", "nk"], how="left", suffixes=("", "_box"))
    df["boxstat"] = np.select([df["sport"] == "NBA", df["market"] == "pts", df["market"] == "reb",
                               df["market"] == "ast"], [df["tpm"], df["pts"], df["reb"], df["ast"]],
                              default=np.nan)
    # fix boxstat for NBA markets explicitly
    bx = np.full(len(df), np.nan)
    m = df["sport"] == "NBA"
    bx[m & (df["market"] == "pts")] = df.loc[m & (df["market"] == "pts"), "pts"].to_numpy()
    bx[m & (df["market"] == "reb")] = df.loc[m & (df["market"] == "reb"), "reb"].to_numpy()
    bx[m & (df["market"] == "ast")] = df.loc[m & (df["market"] == "ast"), "ast"].to_numpy()
    bx[m & (df["market"] == "tpm")] = df.loc[m & (df["market"] == "tpm"), "tpm"].to_numpy()
    df["boxstat"] = bx
    df["box_matched"] = (df["sport"] == "NBA") & df["boxstat"].notna()
    ybx = np.where(df["side"].astype(str).str.lower() == "yes",
                   (df["boxstat"] > df["line"]).astype(float),
                   (df["boxstat"] < df["line"]).astype(float))
    df["y_box"] = np.where(df["box_matched"], ybx, np.nan)
    nba_match = df[df["sport"] == "NBA"]
    box_agree = float((nba_match.loc[nba_match["box_matched"], "y_box"] == nba_match.loc[nba_match["box_matched"], "outcome"]).mean()) if nba_match["box_matched"].any() else None
    dnp_remove = (df["sport"] == "NBA") & (df["dnp"].fillna(0) == 1)
    df_clean = df[~dnp_remove].copy()
    full = df_clean
    hi = df_clean[df_clean["ask"] >= ASK_MIN].copy()
    coverage = {
        "f3_full_rows": int(len(full)), "f3_full_dates": int(full["date"].nunique()),
        "f3_full_games": int(full["gid"].nunique()),
        "f3_full_sports": {str(k): int(v) for k, v in full["sport"].value_counts().to_dict().items()},
        "f3_hi_rows": int(len(hi)), "f3_hi_dates": int(hi["date"].nunique()),
        "f3_hi_games": int(hi["gid"].nunique()),
        "f3_hi_sports": {str(k): int(v) for k, v in hi["sport"].value_counts().to_dict().items()},
        "f3_nba_box_match_share": float(nba_match["box_matched"].mean()) if len(nba_match) else 0.0,
        "f3_nba_box_outcome_agree": box_agree,
        "f3_dnp_removed": int(dnp_remove.sum()),
        "gate_required_dates": MIN_F3_DATES, "gate_required_rows": MIN_F3_ROWS,
        "gate_pass": bool(full["date"].nunique() >= MIN_F3_DATES and len(full) >= MIN_F3_ROWS),
        "timezone": "America/New_York", "sources": ["quote_time_log", "results.jsonl"],
        "bad_dates_excluded": sorted(BAD_DATES),
    }
    return full, hi, coverage


# ---------------- feature attachment ----------------
def attach_features(nba_hi, ncaab, f3_full, f3_hi, pbp):
    pbp_cols = ["gid", "nk", "pbp_fga_vol_prior10", "pbp_3pa_share_prior10",
                "pbp_shot_share_prior10", "pbp_team_fga_prior10", "n_pbp_games_prior"]
    pb = pbp[pbp_cols].drop_duplicates(["gid", "nk"]).copy()
    pb["gid"] = pb["gid"].astype(str)
    nba = nba_hi.copy()
    nba["gid"] = nba["gid"].astype(str)
    nba["nk"] = nba["nk"].astype(str)
    nba = nba.merge(pb, on=["gid", "nk"], how="left")
    nba["thin_raw"] = -nba["duck_nbooks"].astype(float)
    nba["late_raw"] = -nba["duck_quote_lead_min"].astype(float)
    nba["group"] = "NBA_" + nba["market"].astype(str)
    nca = ncaab.copy()
    nca["gid"] = nca["gid"].astype(str)
    for c in ["duck_nbooks", "duck_line_std", "duck_quote_lead_min", "duck_line_move",
              "thin_raw", "late_raw", "pbp_fga_vol_prior10", "pbp_3pa_share_prior10",
              "pbp_shot_share_prior10", "pbp_team_fga_prior10", "n_pbp_games_prior",
              "base_nbooks", "base_lead_min"]:
        if c not in nca.columns:
            nca[c] = np.nan
    nca["group"] = "NCAAB_" + nca["market"].astype(str)
    f3 = f3_hi.copy()
    f3["game_id"] = f3["game_id"].astype(str)
    f3["gid"] = f3["gid"].astype(str)
    f3["nk"] = f3["nk"].astype(str)
    pb2 = pb.rename(columns={"gid": "box_gid_join"})
    f3 = f3.merge(pb2, left_on=["game_id", "nk"], right_on=["box_gid_join", "nk"], how="left")
    f3.drop(columns=["box_gid_join"], inplace=True, errors="ignore")
    f3["thin_raw"] = f3["spread"].astype(float)
    f3["late_raw"] = -f3["minutes_to_tip"].astype(float)
    f3["group"] = f3["sport"].astype(str) + "_" + f3["market"].astype(str)
    return nba, nca, f3


def build_ladder_rungs(df_in, id_cols, pm_col="p_market", y_col="y_box", keep_mid=None):
    rows = []
    n_ladders = 0
    bad_raw = 0
    n_mono_bad = 0
    for key, g in df_in.groupby(id_cols + ["market"], sort=False):
        g = g.sort_values("line")
        if len(g) < 2:
            continue
        lines = g["line"].to_numpy(float)
        pm = clip_p(g[pm_col].to_numpy(float))
        yv = g[y_col].to_numpy(float)
        if not np.all(np.isfinite(yv)):
            continue
        lp = ladder_market_params(lines, pm)
        if lp is None:
            continue
        mu, ls, p_mono = lp
        # raw ladder inversion audit (over probabilities should be non-increasing)
        raw_inv = bool(np.any(np.diff(pm) > 1e-6))
        if raw_inv:
            bad_raw += 1
        # outcome coherence (over outcomes non-increasing)
        if np.any(np.diff(yv) > 1e-9):
            n_mono_bad += 1
            continue
        n_ladders += 1
        lid = "|".join(str(x) for x in key)
        ask_arr = g["ask"].to_numpy(float) if "ask" in g.columns else pm
        mid_arr = g[keep_mid].to_numpy(float) if (keep_mid and keep_mid in g.columns) else None
        for i in range(len(g)):
            rec = {
                "ladder_id": lid, "market": key[-1], "line": float(lines[i]),
                "y": float(yv[i]), "p_market": float(pm[i]), "ask": float(ask_arr[i]),
                "mu_mkt": float(mu), "ls_mkt": float(ls),
                "n_rungs": int(len(g)),
                "raw_inv_ladder": int(raw_inv),
            }
            if mid_arr is not None:
                rec["p_mid"] = float(mid_arr[i])
            for c, v in zip(id_cols, key[:-1]):
                rec[c] = v
            rows.append(rec)
    out = pd.DataFrame(rows)
    stat = {"ladders": int(n_ladders), "raw_inversion_ladders": int(bad_raw),
            "outcome_incoherent_ladders": int(n_mono_bad)}
    return out, stat


def ladder_metrics(lad_test, pred_cal, pred_temp):
    res = {}
    for label, p in [("raw_market", lad_test["p_market"].to_numpy(float)),
                     ("temp_rung", pred_temp), ("multinomial", pred_cal)]:
        p = clip_p(p)
        y = lad_test["y"].to_numpy(float)
        hi = lad_test["ask"].to_numpy(float) >= ASK_MIN
        m_all = metrics(y, p)
        m_hi = metrics(y[hi], p[hi]) if hi.any() else {"n": 0}
        # inversion audit at ladder level for predicted over probs
        inv = 0
        tot = 0
        for _, g in lad_test.assign(_p=p).groupby("ladder_id"):
            if len(g) < 2:
                continue
            tot += 1
            pv = g.sort_values("line")["_p"].to_numpy(float)
            if np.any(np.diff(pv) > 1e-6):
                inv += 1
        res[label] = {"all": m_all, "high_prob_ask_ge_090": m_hi,
                      "ladders": int(tot), "inversion_ladders": int(inv),
                      "inversion_rate": float(inv / tot) if tot else 0.0}
    return res


# ---------------- model fitting / evaluation ----------------
def fit_predict_arms(train_df, test_df):
    tr = train_df.copy()
    te = test_df.copy()
    for c in ["p_market", "outcome"]:
        tr = tr[np.isfinite(tr[c].astype(float))]
    ytr = tr["outcome"].to_numpy(float)
    ptr = clip_p(tr["p_market"].to_numpy(float))
    yte = te["outcome"].to_numpy(float)
    pte = clip_p(te["p_market"].to_numpy(float))
    preds = {"raw_market": pte}
    fits = {}
    preds["parent_model"] = clip_p(te["p_parent"].to_numpy(float))
    tg = fit_temperature(ptr, ytr)
    preds["temp_global"] = apply_temperature(pte, tg)
    fits["temp_global"] = tg
    pl = fit_platt(ptr, ytr)
    preds["platt_global"] = apply_platt(pte, pl)
    fits["platt_global"] = pl
    bg = fit_beta(ptr, ytr)
    preds["beta_global"] = apply_beta(pte, bg)
    fits["beta_global"] = bg
    try:
        bh, hmeta = fit_beta_hier_selected(ptr, ytr, tr["group"].astype(str).to_numpy(), tr["date"].astype(str).to_numpy())
        preds["beta_hier"] = apply_beta_hier(pte, bh, te["group"].astype(str).to_numpy())
        fits["beta_hier"] = {"lam": float(bh["lam"]), "groups": bh["groups"], "meta": hmeta}
    except Exception as exc:
        log(f"beta_hier failed: {exc}")
        preds["beta_hier"] = preds["beta_global"].copy()
        fits["beta_hier"] = {"error": str(exc)}
    # liquidity/time conditioned temperature scaling
    preds["temp_liq"] = np.full(len(te), np.nan)
    fits["temp_liq"] = {"fitted": False}
    if "thin_raw" in tr.columns and "late_raw" in tr.columns:
        mtr = tr["thin_raw"].notna() & tr["late_raw"].notna()
        mte = te["thin_raw"].notna() & te["late_raw"].notna()
        if mtr.sum() >= 200 and mte.any():
            zthin_tr = rank_z(tr.loc[mtr, "thin_raw"].to_numpy(float))
            zlate_tr = rank_z(tr.loc[mtr, "late_raw"].to_numpy(float))
            Ztr = np.column_stack([zthin_tr, zlate_tr])
            zthin_te = rank_z(te.loc[mte, "thin_raw"].to_numpy(float))
            zlate_te = rank_z(te.loc[mte, "late_raw"].to_numpy(float))
            Zte = np.column_stack([zthin_te, zlate_te])
            prm = fit_temp_features(ptr[mtr.to_numpy()], ytr[mtr.to_numpy()], Ztr)
            preds["temp_liq"][mte.to_numpy()] = apply_temp_features(pte[mte.to_numpy()], Zte, prm)
            fits["temp_liq"] = {"fitted": True, "g0": prm["g0"],
                                 "g_thin": float(prm["g"][0]), "g_late": float(prm["g"][1]),
                                 "n_train": int(mtr.sum()), "n_test": int(mte.sum())}
    return preds, fits


def eval_with_boot(df, preds, baseline_arms=("raw_market", "parent_model", "temp_global", "beta_global")):
    y = df["outcome"].to_numpy(float)
    bg = ClusterBoot(df["gid"].astype(str).to_numpy(), seed=SEED + 11)
    bd = ClusterBoot(df["date"].astype(str).to_numpy(), seed=SEED + 17)
    out = {"metrics": {}, "deltas": {}}
    for arm, p in preds.items():
        p = np.asarray(p, dtype=float)
        mask = np.isfinite(p)
        if mask.sum() == 0:
            continue
        mm = metrics(y[mask], p[mask])
        mm["n_eval"] = int(mask.sum())
        out["metrics"][arm] = mm
        if mask.all():
            for base in baseline_arms:
                pb = np.asarray(preds[base], dtype=float)
                if not np.all(np.isfinite(pb)):
                    continue
                diff = (y - p) ** 2 - (y - pb) ** 2
                dg = bg.delta(diff)
                dt = bd.delta(diff)
                out["deltas"][f"{arm}_vs_{base}"] = {
                    "delta_brier": float(np.mean(diff)),
                    "ci_gid": dg["ci"], "ci_date": dt["ci"],
                    "p_gid": dg["p_two"], "p_date": dt["p_two"],
                    "p_used": float(max(dg["p_two"], dt["p_two"])),
                    "both_ci_neg": bool(dg["ci"][1] < 0 and dt["ci"][1] < 0),
                }
                dll = logloss_vec(y, p) - logloss_vec(y, pb)
                out["deltas"][f"{arm}_vs_{base}_logloss"] = {
                    "delta_logloss": float(np.mean(dll)),
                    "ci_gid": bg.delta(dll)["ci"], "ci_date": bd.delta(dll)["ci"],
                    "p_used": float(max(bg.delta(dll)["p_two"], bd.delta(dll)["p_two"])),
                }
    # temp_liq vs temp_global on rows where temp_liq exists
    if "temp_liq" in preds and np.isfinite(preds["temp_liq"]).any():
        p = np.asarray(preds["temp_liq"], dtype=float)
        mask = np.isfinite(p)
        base = np.asarray(preds["temp_global"], dtype=float)
        sub = df.loc[mask]
        bg2 = ClusterBoot(sub["gid"].astype(str).to_numpy(), seed=SEED + 23)
        bd2 = ClusterBoot(sub["date"].astype(str).to_numpy(), seed=SEED + 29)
        diff = (y[mask] - p[mask]) ** 2 - (y[mask] - base[mask]) ** 2
        dg = bg2.delta(diff); dt = bd2.delta(diff)
        out["deltas"]["temp_liq_vs_temp_global_subset"] = {
            "n": int(mask.sum()), "delta_brier": float(np.mean(diff)),
            "ci_gid": dg["ci"], "ci_date": dt["ci"],
            "p_gid": dg["p_two"], "p_date": dt["p_two"],
            "p_used": float(max(dg["p_two"], dt["p_two"])),
            "both_ci_neg": bool(dg["ci"][1] < 0 and dt["ci"][1] < 0),
        }
        dll = logloss_vec(y[mask], p[mask]) - logloss_vec(y[mask], base[mask])
        out["deltas"]["temp_liq_vs_temp_global_subset_logloss"] = {
            "delta_logloss": float(np.mean(dll)),
            "ci_gid": bg2.delta(dll)["ci"], "ci_date": bd2.delta(dll)["ci"],
            "p_used": float(max(bg2.delta(dll)["p_two"], bd2.delta(dll)["p_two"])),
        }
    return out


def roi_rule(df, p_model, rule_name, cost_override=None):
    y = df["outcome"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    cost = ask + fee_vec(ask)
    if cost_override is not None:
        cost = np.asarray(cost_override, dtype=float)
    if isinstance(rule_name, str):
        if rule_name == "all_hi":
            mask = np.ones(len(df), dtype=bool)
        elif rule_name == "model_gt_cost":
            mask = np.asarray(p_model, dtype=float) > cost
        else:
            mask = np.ones(len(df), dtype=bool)
    else:
        mask = np.asarray(rule_name, dtype=bool)
    n = int(mask.sum())
    if n == 0:
        return {"rule": str(rule_name) if isinstance(rule_name, str) else "custom", "n_bets": 0,
                "stake_dollars": 0.0, "profit_dollars": 0.0, "roi": None,
                "ci_gid": None, "ci_date": None, "p_one_gid": None, "p_one_date": None,
                "p_used": 1.0}
    profit = y[mask] - cost[mask]
    sub = df.loc[mask]
    bg = ClusterBoot(sub["gid"].astype(str).to_numpy(), seed=SEED + 31)
    bd = ClusterBoot(sub["date"].astype(str).to_numpy(), seed=SEED + 37)
    rg = bg.roi(profit, cost[mask])
    rd = bd.roi(profit, cost[mask])
    return {"rule": str(rule_name) if isinstance(rule_name, str) else "custom", "n_bets": n,
            "stake_dollars": float(cost[mask].sum()), "profit_dollars": float(profit.sum()),
            "roi": rg["point"], "ci_gid": rg["ci"], "ci_date": rd["ci"],
            "p_one_gid": rg["p_one"], "p_one_date": rd["p_one"],
            "p_used": float(max(rg["p_one"], rd["p_one"])),
            "both_ci_pos": bool(rg["ci"][0] > 0 and rd["ci"][0] > 0)}


# ---------------- Venn-Abers, feature tests, ladders, verification ----------------
def va_fit_predict(train_df, test_df):
    lo = np.full(len(test_df), np.nan)
    hi = np.full(len(test_df), np.nan)
    thresholds = {}
    cache = {}
    for sp in test_df["sport"].astype(str).unique():
        tr_sp = train_df[train_df["sport"].astype(str) == sp]
        use_sp = len(tr_sp) >= 200
        tr_use = tr_sp if use_sp else train_df
        key = sp if use_sp else "__global__"
        if key not in cache:
            p_tr = clip_p(tr_use["p_market"].to_numpy(float))
            y_tr = tr_use["outcome"].to_numpy(float)
            lo_tr, hi_tr = venn_abers(p_tr, y_tr, p_tr)
            w_tr = hi_tr - lo_tr
            cache[key] = {"tr_use": tr_use, "p_tr": p_tr, "y_tr": y_tr,
                          "w_tr": w_tr, "w_med": float(np.median(w_tr))}
        c = cache[key]
        m = (test_df["sport"].astype(str) == sp).to_numpy()
        p_te = clip_p(test_df.loc[m, "p_market"].to_numpy(float))
        lo[m], hi[m] = venn_abers(c["p_tr"], c["y_tr"], p_te)
        thresholds[sp] = c["w_med"]
    return lo, hi, thresholds


def va_diag(df, lo, hi, p_other=None):
    y = df["outcome"].to_numpy(float)
    p = clip_p(df["p_market"].to_numpy(float))
    ask = df["ask"].to_numpy(float)
    mid = (lo + hi) / 2.0
    width = hi - lo
    mask = np.isfinite(lo) & np.isfinite(hi)
    out = {"n": int(mask.sum()), "mean_width": float(np.mean(width[mask])),
           "median_width": float(np.median(width[mask])),
           "width_q10": float(np.quantile(width[mask], 0.1)),
           "width_q90": float(np.quantile(width[mask], 0.9)),
           "brier_va_mid": float(np.mean((y[mask] - mid[mask]) ** 2)),
           "brier_raw": float(np.mean((y[mask] - p[mask]) ** 2)),
           "logloss_va_mid": float(np.mean(logloss_vec(y[mask], mid[mask]))),
           "logloss_raw": float(np.mean(logloss_vec(y[mask], p[mask]))),
           "corr_width_abs_err": None, "corr_width_overpricing": None}
    if mask.sum() > 2 and np.std(width[mask]) > 1e-12:
        ae = np.abs(y[mask] - p[mask])
        ov = ask[mask] - y[mask]
        out["corr_width_abs_err"] = float(np.corrcoef(width[mask], ae)[0, 1])
        out["corr_width_overpricing"] = float(np.corrcoef(width[mask], ov)[0, 1])
    if p_other is not None:
        po = np.asarray(p_other)[mask]
        out["brier_other"] = float(np.mean((y[mask] - po) ** 2))
    return out


def feature_test_record(train_df, test_df, col, fold_label, panel_label):
    tr = train_df[train_df[col].notna()].copy()
    te = test_df[test_df[col].notna()].copy()
    base = {"fold": fold_label, "panel": panel_label, "feature": col,
            "n_train": int(len(tr)), "n_test": int(len(te))}
    if len(tr) < 200 or len(te) < 50:
        base.update({"skipped": True, "note": "insufficient coverage"})
        return base
    tr_x = tr[col].to_numpy(float)
    te_x = te[col].to_numpy(float)
    mu = float(np.nanmean(tr_x)); sd = float(np.nanstd(tr_x))
    if not math.isfinite(sd) or sd < 1e-12:
        base.update({"skipped": True, "note": "zero variance"})
        return base
    ztr = (tr_x - mu) / sd
    zte = (te_x - mu) / sd
    ytr = tr["outcome"].to_numpy(float); yte = te["outcome"].to_numpy(float)
    ptr = clip_p(tr["p_market"].to_numpy(float)); pte = clip_p(te["p_market"].to_numpy(float))
    tg = fit_temperature(ptr, ytr)
    p_tg = apply_temperature(pte, tg)
    prm = fit_temp_features(ptr, ytr, ztr[:, None])
    p_ft = apply_temp_features(pte, zte[:, None], prm)
    diff = (yte - p_ft) ** 2 - (yte - p_tg) ** 2
    bg = ClusterBoot(te["gid"].astype(str).to_numpy(), seed=SEED + 41)
    bd = ClusterBoot(te["date"].astype(str).to_numpy(), seed=SEED + 43)
    dg = bg.delta(diff); dt = bd.delta(diff)
    dll = logloss_vec(yte, p_ft) - logloss_vec(yte, p_tg)
    base.update({
        "skipped": False,
        "date_train_min": str(tr["date"].min()), "date_train_max": str(tr["date"].max()),
        "date_test_min": str(te["date"].min()), "date_test_max": str(te["date"].max()),
        "brier_temp_global": float(np.mean((yte - p_tg) ** 2)),
        "brier_feature_temp": float(np.mean((yte - p_ft) ** 2)),
        "delta_brier_feat_minus_temp": float(np.mean(diff)),
        "delta_logloss_feat_minus_temp": float(np.mean(dll)),
        "ci_gid": dg["ci"], "ci_date": dt["ci"],
        "p_gid": dg["p_two"], "p_date": dt["p_two"],
        "p_used": float(max(dg["p_two"], dt["p_two"])),
        "both_ci_neg": bool(dg["ci"][1] < 0 and dt["ci"][1] < 0),
        "g1_standardized": float(prm["g"][0]),
    })
    return base


def multinomial_eval_fold(train_lad, test_lad, label):
    model = fit_multinomial_ladder(train_lad)
    pred_cal = predict_multinomial_ladder(test_lad, model)
    prm = fit_temperature(train_lad["p_market"].to_numpy(float), train_lad["y"].to_numpy(float))
    pred_temp = apply_temperature(test_lad["p_market"].to_numpy(float), prm)
    lm = ladder_metrics(test_lad, pred_cal, pred_temp)
    diffs = {}
    for nm, cand, base in [("multinomial_vs_raw", pred_cal, test_lad["p_market"].to_numpy(float)),
                           ("multinomial_vs_temp_rung", pred_cal, pred_temp),
                           ("temp_rung_vs_raw", pred_temp, test_lad["p_market"].to_numpy(float))]:
        y = test_lad["y"].to_numpy(float)
        hi = test_lad["ask"].to_numpy(float) >= ASK_MIN
        m = hi if hi.sum() >= 50 else np.ones(len(test_lad), dtype=bool)
        sub = test_lad.loc[m]
        diff = (y[m] - clip_p(cand[m])) ** 2 - (y[m] - clip_p(base[m])) ** 2
        bg = ClusterBoot(sub["gid"].astype(str).to_numpy(), seed=SEED + 47)
        bd = ClusterBoot(sub["date"].astype(str).to_numpy(), seed=SEED + 53)
        dg = bg.delta(diff); dt = bd.delta(diff)
        diffs[nm] = {"n": int(m.sum()), "delta_brier": float(np.mean(diff)),
                     "ci_gid": dg["ci"], "ci_date": dt["ci"],
                     "p_gid": dg["p_two"], "p_date": dt["p_two"],
                     "p_used": float(max(dg["p_two"], dt["p_two"])),
                     "both_ci_neg": bool(dg["ci"][1] < 0 and dt["ci"][1] < 0)}
    return {"label": label, "train_ladders": int(train_lad["ladder_id"].nunique()),
            "test_ladders": int(test_lad["ladder_id"].nunique()),
            "train_rows": int(len(train_lad)), "test_rows": int(len(test_lad)),
            "model_centers": model["centers"], "model_params": model["params"],
            "metrics": lm, "deltas": diffs}


def audit_maker():
    try:
        spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        d = mod.standardize_shadow_cache(SHADOW)
        d = d[(d.spread <= 0.05) & d.hit.notna()].copy()
        cells = {}
        for label, lim, fill_col in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            cells[label] = mod.cell_stats(d, lim, fill_col, B=1000, seed=SEED, include_date=True)
        bid = cells["bid"]["point"]
        return {"available": True, "rows": int(len(d)), "dates": int(d["slate_date"].nunique()),
                "filled": int(bid.get("n_fill", 0)),
                "adverse_selection_pp": float(100 * bid.get("adverse_vs_all", 0.0)),
                "fill_conditional_roi": float(bid.get("roi_fill_ceil", 0.0)),
                "maker_claim_allowed": bool(d["slate_date"].nunique() >= MIN_F3_DATES),
                "note": "shadow_sim cache <15 dates: diagnostic only; no maker-ROI claim"}
    except Exception as exc:
        return {"available": False, "error": str(exc), "maker_claim_allowed": False}


def run_frozen_verification(pred_f3: pd.DataFrame):
    out = {"ran": False}
    try:
        WORK.mkdir(parents=True, exist_ok=True)
        pred_path = WORK / "f3_preds_tmp.csv"
        eval_path = WORK / "f3_eval_tmp.json"
        claim_path = WORK / "f3_claim_tmp.json"
        cols = ["outcome", "date", "p_market", "p_model", "gid"]
        pred_f3[cols].to_csv(pred_path, index=False)
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pred_path),
               "--study-id", "FBQ-766", "--variant-id", "F3_BETA_HIER_PRIMARY",
               "--family", "fbq766_hier_tail", "--status", "discard", "--stake", "dollar",
               "--liquidity", "taker", "--fee-series", "standard", "--bootstrap", "1000",
               "--no-log", "--out", str(eval_path)]
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        out["frozen_returncode"] = int(cp.returncode)
        if eval_path.exists():
            rawj = json.loads(eval_path.read_text())
            met = rawj.get("metrics", rawj)
            out["ran"] = True
            out["metrics"] = met
            claim = {k: met.get(k) for k in ("n", "brier", "log_loss", "roi_post_fee",
                                             "brier_model", "brier_market") if met.get(k) is not None}
            claim_path.write_text(json.dumps(claim))
            cp2 = subprocess.run(
                [sys.executable, str(BLIND_RECOMP), "--preds", str(pred_path), "--claimed",
                 str(claim_path), "--tol", "0.02", "--min-n", "40", "--stake", "dollar",
                 "--liquidity", "taker", "--fee-series", "standard", "--json"],
                capture_output=True, text=True, timeout=900)
            bj = {}
            if cp2.stdout.strip():
                try:
                    bj = json.loads(cp2.stdout)
                except Exception:
                    try:
                        bj = json.loads(cp2.stdout.strip().splitlines()[-1])
                    except Exception:
                        bj = {}
            out["blind"] = {"returncode": int(cp2.returncode), "result": bj.get("result"),
                            "reproduction_ok": bj.get("reproduction_ok")}
    except Exception as exc:
        out["error"] = str(exc)
    finally:
        if WORK.exists():
            shutil.rmtree(WORK, ignore_errors=True)
        out["tmp_deleted"] = not WORK.exists()
    return out


def main():
    for path in (REPORT, METRICS, PREDS):
        tracked = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)], cwd=ROOT,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
        if tracked:
            raise RuntimeError(f"refusing to overwrite git-tracked artifact: {path}")
    t0 = time.time()
    log("loading DuckDB microstructure (read-only)")
    duck = load_duck_micro()
    log("parsing PBP summaries")
    pbp = parse_pbp_features()
    log("loading historical panels")
    nba_hi, nba_all, ncaab, audit_hist = load_hist_panels(duck)
    log("loading F3 panel")
    f3_full, f3_hi, cov = load_f3_panel()
    log("attaching feature panels")
    nba_hi, ncaab, f3_hi = attach_features(nba_hi, ncaab, f3_full, f3_hi, pbp)
    for d in (nba_hi, ncaab, f3_hi, f3_full, nba_all):
        d["date"] = d["date"].astype(str)
        d["gid"] = d["gid"].astype(str)
    audit_hist["nba_proxy_duck_match"] = float(nba_hi["duck_nbooks"].notna().mean())
    audit_hist["nba_proxy_pbp_match_by_season"] = {
        str(k): float(v) for k, v in nba_hi.groupby("season")["pbp_fga_vol_prior10"]
        .apply(lambda x: x.notna().mean()).items()}
    cov["f3_nba_pbp_match"] = float(f3_hi.loc[f3_hi["sport"] == "NBA", "pbp_fga_vol_prior10"].notna().mean())
    log(f"panels ready in {time.time()-t0:.1f}s")

    nba_hi = nba_hi.copy(); ncaab = ncaab.copy(); f3_hi = f3_hi.copy()
    nba_hi["season"] = nba_hi["season"].astype(str)
    ncaab["season"] = ncaab["season"].astype(str)
    f3_hi["season"] = "2026-27"
    f3_full["season"] = "2026-27"
    fold_defs = {
        "F1": (nba_hi[nba_hi["season"] == "2023-24"].copy(),
               pd.concat([nba_hi[nba_hi["season"] == "2024-25"],
                          ncaab[ncaab["season"] == "2024-25"]], ignore_index=True, sort=False)),
        "F2": (pd.concat([nba_hi[nba_hi["season"].isin(["2023-24", "2024-25"])],
                          ncaab[ncaab["season"] == "2024-25"]], ignore_index=True, sort=False),
               pd.concat([nba_hi[nba_hi["season"] == "2025-26"],
                          ncaab[ncaab["season"] == "2025-26"]], ignore_index=True, sort=False)),
        "F3": (pd.concat([nba_hi[nba_hi["season"] == "2025-26"],
                          ncaab[ncaab["season"] == "2025-26"]], ignore_index=True, sort=False),
               f3_hi.copy()),
    }
    all_results = {}
    primary_rows = []
    preds_store = {}
    for fold, (tr, te) in fold_defs.items():
        log(f"fitting {fold}: train={len(tr)} test={len(te)}")
        preds, fits = fit_predict_arms(tr, te)
        ev = eval_with_boot(te, preds)
        by_sport = {}
        for sp in sorted(te["sport"].astype(str).unique()):
            m = (te["sport"].astype(str) == sp).to_numpy()
            if m.sum() >= 50:
                sub_preds = {k: np.asarray(v, dtype=float)[m] for k, v in preds.items()}
                by_sport[sp] = eval_with_boot(te.loc[m].reset_index(drop=True), sub_preds)
        lo, hi, thr = va_fit_predict(tr, te)
        va_d = va_diag(te, lo, hi, p_other=preds["beta_hier"])
        all_results[fold] = {
            "train_rows": int(len(tr)), "test_rows": int(len(te)),
            "train_dates": int(tr["date"].nunique()), "test_dates": int(te["date"].nunique()),
            "test_games": int(te["gid"].nunique()),
            "split_clean": bool(str(tr["date"].max()) < str(te["date"].min())),
            "fits": fits, "overall": ev, "by_sport": by_sport, "venn_abers": va_d,
        }
        preds_store[fold] = (te, preds, lo, hi, thr)
        tmp = pd.DataFrame({
            "fold": fold, "sport": te["sport"].astype(str).to_numpy(),
            "market": te["market"].astype(str).to_numpy(),
            "side": te["side"].astype(str).to_numpy(),
            "p_model": clip_p(preds["beta_hier"]),
            "p_market": clip_p(te["p_market"].to_numpy(float)),
            "p_temp_global": clip_p(preds["temp_global"]),
            "p_parent": clip_p(preds["parent_model"]),
            "outcome": te["outcome"].to_numpy(int),
            "date": te["date"].astype(str).to_numpy(),
            "gid": te["gid"].astype(str).to_numpy(),
        })
        primary_rows.append(tmp)
        log(f"{fold} done in {time.time()-t0:.1f}s")

    # ---- F3 real-ask ROI rules ----
    log("F3 ROI and Venn-Abers gates")
    f3_te, f3_preds, f3_va_lo, f3_va_hi, f3_thr = preds_store["F3"]
    f3_cost = f3_te["ask"].to_numpy(float) + fee_vec(f3_te["ask"].to_numpy(float))
    f3_width = f3_va_hi - f3_va_lo
    wthr = np.array([f3_thr.get(str(sp), np.nan) for sp in f3_te["sport"].astype(str)])
    narrow = np.isfinite(wthr) & (f3_width <= wthr)
    lo_cost = f3_va_lo > f3_cost
    roi_rules = []
    rec = roi_rule(f3_te, np.ones(len(f3_te)), "all_hi"); rec["rule"] = "all_hi"
    roi_rules.append(rec)
    for arm in ["parent_model", "temp_global", "beta_hier", "temp_liq"]:
        if arm in f3_preds:
            p = np.asarray(f3_preds[arm], dtype=float)
            if np.isfinite(p).any():
                rec = roi_rule(f3_te, p, "model_gt_cost")
                rec["rule"] = f"{arm}_gt_cost"
                roi_rules.append(rec)
    for label, mask in [
        ("va_lo_gt_cost", lo_cost),
        ("va_narrow_all", narrow),
        ("va_wide_all", ~narrow),
        ("va_narrow_and_lo_gt_cost", lo_cost & narrow),
        ("beta_hier_gt_cost_and_narrow", (np.asarray(f3_preds["beta_hier"], float) > f3_cost) & narrow),
    ]:
        rec = roi_rule(f3_te, np.ones(len(f3_te)), mask.astype(bool))
        rec["rule"] = label
        roi_rules.append(rec)
    narrow_wide = {}
    for label, m in [("narrow", narrow), ("wide", ~narrow)]:
        if m.sum():
            yy = f3_te["outcome"].to_numpy(float)[m]
            pp = clip_p(f3_te["p_market"].to_numpy(float)[m])
            aa = f3_te["ask"].to_numpy(float)[m]
            narrow_wide[label] = {
                "n": int(m.sum()), "hit_rate": float(yy.mean()),
                "mean_ask": float(aa.mean()), "overpricing_ask_minus_hit": float(aa.mean() - yy.mean()),
                "brier_raw": float(np.mean((yy - pp) ** 2)),
                "brier_va_mid": float(np.mean((yy - ((f3_va_lo + f3_va_hi) / 2.0)[m]) ** 2)),
                "roi_all_bets": float(np.mean(yy - aa - fee_vec(aa)) / np.mean(aa + fee_vec(aa))),
            }
    roi_summary = {"rules": roi_rules, "narrow_vs_wide": narrow_wide}

    # NCAAB 2025-26 real-vig diagnostic ROI (no claim: spread unavailable / not consensus or Kalshi)
    f2_te, f2_preds, _, _, _ = preds_store["F2"]
    m_nc = (f2_te["sport"].astype(str) == "NCAAB").to_numpy()
    ncaab_roi = {"note": "real-vig book_game_contract diagnostic only; spread unavailable; no ROI/EDGE claim"}
    if m_nc.any():
        sub_nc = f2_te.loc[m_nc].reset_index(drop=True)
        p_nc = np.asarray(f2_preds["beta_hier"], dtype=float)[m_nc]
        r1 = roi_rule(sub_nc, np.ones(len(sub_nc)), "all_hi"); r1["rule"] = "all_hi"
        r2 = roi_rule(sub_nc, p_nc, "model_gt_cost"); r2["rule"] = "beta_hier_gt_cost"
        ncaab_roi.update({"all_hi": r1, "beta_hier_gt_cost": r2})

    # ---- Multinomial ladders ----
    log("multinomial alternate-rung ladders")
    hist_lad_src = nba_all[nba_all["side"].astype(str).str.upper() == "YES"].copy()
    hist_lad, hist_lad_stat = build_ladder_rungs(
        hist_lad_src, ["season", "gid", "date", "nk"], pm_col="p_market", y_col="y_box")
    f3_lad_src = f3_full[(f3_full["sport"] == "NBA") &
                         (f3_full["side"].astype(str).str.lower() == "yes") &
                         f3_full["box_matched"] & f3_full["y_box"].notna()].copy()
    f3_lad_src["season"] = "2026-27"
    f3_lad, f3_lad_stat = build_ladder_rungs(
        f3_lad_src, ["season", "gid", "date", "nk"], pm_col="p_market", y_col="y_box", keep_mid="mid")
    f3_lad_agree = float((f3_lad_src["y_box"] == f3_lad_src["outcome"]).mean()) if len(f3_lad_src) else None
    lad_results = {}
    for name, trs, tes in [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]:
        tr_l = hist_lad[hist_lad["season"].isin(trs)]
        te_l = hist_lad[hist_lad["season"] == tes]
        lad_results[name] = multinomial_eval_fold(tr_l, te_l, name)
    lad_results["F3"] = multinomial_eval_fold(hist_lad[hist_lad["season"] == "2025-26"], f3_lad, "F3")

    # ---- Feature discovery (t2735u) ----
    log("feature discovery tests")
    feat_tests = []
    for fold, trs, tes in [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]:
        tr_n = nba_hi[nba_hi["season"].isin(trs)]
        te_n = nba_hi[nba_hi["season"] == tes]
        for col in ["duck_nbooks", "duck_line_std", "duck_quote_lead_min"]:
            feat_tests.append(feature_test_record(tr_n, te_n, col, fold, "duck_nba_hist"))
    cut = "2026-02-01"
    tr_n = nba_hi[(nba_hi["season"] == "2025-26") & (nba_hi["date"] < cut)]
    te_n = nba_hi[(nba_hi["season"] == "2025-26") & (nba_hi["date"] >= cut)]
    for col in ["pbp_fga_vol_prior10", "pbp_3pa_share_prior10", "pbp_shot_share_prior10"]:
        feat_tests.append(feature_test_record(tr_n, te_n, col, "F2_within_2025_26", "pbp_nba"))
    tr_n = nba_hi[nba_hi["season"] == "2025-26"]
    te_n = f3_hi[f3_hi["sport"] == "NBA"]
    for col in ["pbp_fga_vol_prior10", "pbp_3pa_share_prior10", "pbp_shot_share_prior10"]:
        feat_tests.append(feature_test_record(tr_n, te_n, col, "F3", "pbp_nba_frozen_2025_26"))
    ps = [r.get("p_used", 1.0) if not r.get("skipped") else 1.0 for r in feat_tests]
    qbh = bh_adjust(ps); qholm = holm_adjust(ps)
    for r, qb, qh in zip(feat_tests, qbh, qholm):
        r["q_bh"] = float(qb); r["q_holm"] = float(qh)
    feat_sig_good = 0
    feat_sig_bad = 0
    for r in feat_tests:
        if r.get("skipped"):
            continue
        if r.get("q_bh", 1.0) <= 0.05:
            if r.get("delta_brier_feat_minus_temp", 0) < 0 and r.get("both_ci_neg"):
                feat_sig_good += 1
            elif r.get("delta_brier_feat_minus_temp", 0) > 0:
                feat_sig_bad += 1
    feat_summary = {
        "n_tests": int(len(feat_tests)),
        "n_significant_bh_005": int(np.sum(qbh <= 0.05)),
        "n_significant_holm_005": int(np.sum(qholm <= 0.05)),
        "n_significant_bh_improve": int(feat_sig_good),
        "n_significant_bh_worsen": int(feat_sig_bad),
        "tests": feat_tests,
    }

    # ---- Primary test multiplicity ----
    primary_tests = []
    for fold in ["F1", "F2", "F3"]:
        ev = all_results[fold]["overall"]["deltas"]
        for key in ["beta_hier_vs_temp_global", "beta_hier_vs_beta_global",
                    "beta_hier_vs_raw_market", "beta_hier_vs_parent_model",
                    "temp_liq_vs_temp_global_subset"]:
            if key in ev:
                d = ev[key]
                primary_tests.append({"family": "calibration", "fold": fold, "test": key,
                                      "n": int(d.get("n", all_results[fold]["test_rows"])),
                                      "delta_brier": d.get("delta_brier"),
                                      "both_ci_neg": d.get("both_ci_neg"),
                                      "p_used": d.get("p_used", 1.0)})
        lm = lad_results[fold]["deltas"]
        for key in ["multinomial_vs_raw", "multinomial_vs_temp_rung"]:
            if key in lm:
                d = lm[key]
                primary_tests.append({"family": "multinomial", "fold": fold, "test": key,
                                      "n": d.get("n"), "delta_brier": d.get("delta_brier"),
                                      "both_ci_neg": d.get("both_ci_neg"),
                                      "p_used": d.get("p_used", 1.0)})
    for r in roi_rules:
        primary_tests.append({"family": "roi_f3", "fold": "F3", "test": r["rule"],
                              "n": r.get("n_bets", 0), "delta_brier": None,
                              "both_ci_pos": r.get("both_ci_pos", False),
                              "roi": r.get("roi"), "p_used": r.get("p_used", 1.0)})
    pt_p = [t["p_used"] if t["p_used"] is not None else 1.0 for t in primary_tests]
    pt_bh = bh_adjust(pt_p); pt_holm = holm_adjust(pt_p)
    for t, qb, qh in zip(primary_tests, pt_bh, pt_holm):
        t["q_bh"] = float(qb); t["q_holm"] = float(qh)
    primary_mult = {"n_tests": int(len(primary_tests)),
                    "n_bh_005": int(np.sum(pt_bh <= 0.05)),
                    "n_holm_005": int(np.sum(pt_holm <= 0.05)),
                    "tests": primary_tests}

    # ---- verdict / hypotheses ----
    def better(ev, key):
        d = ev.get(key)
        return bool(d and d.get("delta_brier", 1.0) < 0 and d.get("both_ci_neg", False))

    f1ev = all_results["F1"]["overall"]["deltas"]
    f2ev = all_results["F2"]["overall"]["deltas"]
    f3ev = all_results["F3"]["overall"]["deltas"]
    q_lookup = {(t["fold"], t["test"]): t["q_bh"] for t in primary_tests}
    beta_keys = ["beta_hier_vs_raw_market", "beta_hier_vs_parent_model",
                 "beta_hier_vs_temp_global", "beta_hier_vs_beta_global"]
    beta_f1 = all(better(f1ev, k) for k in beta_keys)
    beta_f2 = all(better(f2ev, k) for k in beta_keys)
    beta_q = any(q_lookup.get((f, k), 1.0) <= 0.05 for f in ["F1", "F2"] for k in beta_keys)
    beta_inc_f1 = better(f1ev, "beta_hier_vs_beta_global")
    beta_inc_f2 = better(f2ev, "beta_hier_vs_beta_global")
    temp_f1 = bool(f1ev.get("temp_liq_vs_temp_global_subset", {}).get("both_ci_neg", False))
    temp_f2 = bool(f2ev.get("temp_liq_vs_temp_global_subset", {}).get("both_ci_neg", False))
    deployable = bool((beta_f1 and beta_f2 and beta_q) or (temp_f1 and temp_f2 and beta_q))
    roi_pass = any((r.get("n_bets", 0) >= 50 and r.get("roi") is not None and r["roi"] > 0
                    and r.get("both_ci_pos", False) and r.get("p_used", 1.0) <= 0.05)
                   for r in roi_rules)
    edge = False  # real-vig F1/F2 high-prob ROI coverage insufficient; zero-vig proxy banned for ROI
    if not cov["gate_pass"] or cov["f3_hi_dates"] < MIN_F3_DATES:
        verdict = "INCONCLUSIVE"
    elif deployable:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    hypotheses = {
        "H1_FBQ723_multinomial": {
            "inversion_baseline_zero": bool(hist_lad_stat["raw_inversion_ladders"] == 0 and f3_lad_stat["raw_inversion_ladders"] == 0),
            "hist_ladder_audit": hist_lad_stat, "f3_ladder_audit": f3_lad_stat,
            "f3_box_results_agree": f3_lad_agree,
            "results": lad_results,
            "pass_inversion_reduction": False if (hist_lad_stat["raw_inversion_ladders"] == 0 and f3_lad_stat["raw_inversion_ladders"] == 0) else None,
        },
        "H2_FBQ723_venn_abers": {
            "f3_roi": roi_summary, "ncaab_roi_diagnostic": ncaab_roi,
            "pass_profitable_roi": bool(roi_pass and edge),
        },
        "H1_DISC006_beta_hier": {
            "f1_beats_market_parent_temp_hier_vs_beta": beta_f1,
            "f2_beats_market_parent_temp_hier_vs_beta": beta_f2,
            "f1_partial_pooling_increment_vs_beta_global": beta_inc_f1,
            "f2_partial_pooling_increment_vs_beta_global": beta_inc_f2,
            "f3_delta_vs_raw": f3ev.get("beta_hier_vs_raw_market"),
            "f3_delta_vs_temp_global": f3ev.get("beta_hier_vs_temp_global"),
            "f3_delta_vs_beta_global": f3ev.get("beta_hier_vs_beta_global"),
            "pass_deployable": bool(beta_f1 and beta_f2 and beta_q),
        },
        "H2_DISC006_temp_liquidity_time": {
            "f1_temp_liq_vs_temp_global": f1ev.get("temp_liq_vs_temp_global_subset"),
            "f2_temp_liq_vs_temp_global": f2ev.get("temp_liq_vs_temp_global_subset"),
            "f3_temp_liq_vs_temp_global": f3ev.get("temp_liq_vs_temp_global_subset"),
            "pass_deployable": bool(temp_f1 and temp_f2 and beta_q),
        },
    }
    maker = audit_maker()

    # ---- primary F3 frozen verification ----
    primary_pred_df = pd.concat(primary_rows, ignore_index=True)
    f3_primary = primary_pred_df[primary_pred_df["fold"] == "F3"].copy()
    log("running frozen_evaluator + blind_recompute on F3 primary preds")
    frozen = run_frozen_verification(f3_primary)

    out = {
        "study": "FBQ-766",
        "title": "Hierarchical calibration for high-probability legs",
        "verdict": verdict,
        "edge": bool(edge),
        "deployable_fix": bool(verdict == "DEPLOYABLE FIX"),
        "roi_pass_f3": bool(roi_pass),
        "edge_block_reason": "Real-vig F1/F2 90%+ coverage is insufficient for a fee-adjusted ROI claim: NBA real-vig consensus_main has 15 rows at ask>=0.90; translated_main_fair (fair==ask, zero-vig) is calibration-shape only and banned from ROI claims; NCAAB real-vig book_game_contract has no 2023-24 season and no bid/spread field. F3 real Kalshi is the only executable ROI panel.",
        "coverage": cov, "audit": audit_hist,
        "folds": all_results, "hypotheses": hypotheses,
        "primary_tests": primary_mult, "feature_discovery": feat_summary,
        "roi_f3": roi_summary, "maker_diagnostic": maker,
        "frozen_verification": frozen,
        "artifacts": {"report": f"research/freebuff_runs/{STEM}.md",
                      "metrics": f"research/freebuff_runs/{STEM}.json",
                      "preds": f"research/freebuff_runs/{STEM}_preds.csv",
                      "script": f"research/freebuff_runs/{STEM}.py"},
        "runtime_seconds": float(time.time() - t0),
    }
    out = clean_json(out)
    write_outputs(out, primary_pred_df, hypotheses, roi_summary, feat_summary, cov, audit_hist, frozen, maker)
    log(f"all done in {time.time()-t0:.1f}s verdict={verdict}")


def fmt(x, d=4):
    if x is None:
        return "n/a"
    if isinstance(x, float):
        return f"{x:.{d}f}"
    return str(x)


def ci_txt(v):
    if not v:
        return "n/a"
    return f"[{fmt(v[0], 4)}, {fmt(v[1], 4)}]"


def write_outputs(out, pred_df, hypotheses, roi_summary, feat_summary, cov, audit_hist, frozen, maker):
    METRICS.write_text(json.dumps(out, indent=2, sort_keys=True, allow_nan=False) + "\n")
    pred_df = pred_df.copy()
    for c in ["p_model", "p_market", "p_temp_global", "p_parent"]:
        pred_df[c] = clip_p(pred_df[c].to_numpy(float))
    pred_df.to_csv(PREDS, index=False)
    qlook = {}
    for t in out["primary_tests"]["tests"]:
        qlook[(t["fold"], t["test"])] = t.get("q_bh")
    lines = []
    lines.append("# FBQ-766: Hierarchical Calibration for High-Probability Legs\n")
    lines.append(f"## Verdict\n\n**{out['verdict']}** (EDGE={out['edge']}, DEPLOYABLE_FIX={out['deployable_fix']}, F3_ROI_PASS={out['roi_pass_f3']}).\n")
    lines.append(f"- Edge block reason: {out['edge_block_reason']}\n")
    lines.append("- Research-only output. No bets, no trading APIs, no live records/daemons touched, no git commit or push.\n")
    lines.append("## Coverage and guardrails\n")
    lines.append(f"- Historical NBA 90%+ zero-vig calibration proxy (translated_main_fair, ask>=0.90): {audit_hist.get('nba_proxy_hi_rows')} rows, {audit_hist.get('nba_proxy_hi_dates')} ET dates, {audit_hist.get('nba_proxy_hi_games')} games; `translated_main_fair` used only for calibration shape, used for ROI claims=0.")
    lines.append(f"- Historical NBA real-vig `consensus_main` at ask>=0.90: {audit_hist.get('nba_consensus_main_hi_rows')} rows / {audit_hist.get('nba_consensus_main_hi_dates')} dates (insufficient for F1/F2 real-vig 90%+ ROI).")
    lines.append(f"- Historical NCAAB real-vig `book_game_contract` at ask>=0.90: {audit_hist.get('ncaab_book_hi_rows')} rows, {audit_hist.get('ncaab_book_hi_dates')} dates, {audit_hist.get('ncaab_book_hi_games')} games (2024-25 and 2025-26 only; no 2023-24; no bid/spread field; diagnostic only, no ROI claim).")
    lines.append(f"- Box-score ladder reconstruction: box match share={fmt(audit_hist.get('nba_proxy_box_matched_share'), 4)}, box-vs-hit agreement={fmt(audit_hist.get('nba_proxy_box_hit_agree_share'), 4)}, pushes={audit_hist.get('nba_proxy_push_rows')}, ladders checked={audit_hist.get('nba_proxy_ladders_checked')}, incoherent={audit_hist.get('nba_proxy_ladders_incoherent')}; F3 box-vs-results agreement={fmt(hypotheses['H1_FBQ723_multinomial'].get('f3_box_results_agree'), 4)}.")
    lines.append(f"- New variables: DuckDB odds_hist `prop_lines` read-only aggregation (duck_nbooks, duck_line_std, duck_quote_lead_min; coverage={fmt(audit_hist.get('nba_proxy_duck_match'), 4)}); PBP summary JSON lagged prior-game features (season coverage={audit_hist.get('nba_proxy_pbp_match_by_season')}; F3 NBA PBP match={fmt(cov.get('f3_nba_pbp_match'), 4)}).")
    lines.append(f"- F3 Dec-2026 real Kalshi panel from `quote_time_log` + `results.jsonl`: full rows={cov['f3_full_rows']}, ET dates={cov['f3_full_dates']}, games={cov['f3_full_games']}, gate_pass={cov['gate_pass']} (required >=15 dates and >=23,000 legs); high-prob ask>=0.90 rows={cov['f3_hi_rows']}, dates={cov['f3_hi_dates']}, games={cov['f3_hi_games']}, sports={cov['f3_hi_sports']}.")
    lines.append(f"- ET slate dates converted from UTC via America/New_York; Nov 28-29 excluded; DNP removed={cov.get('f3_dnp_removed')} and NCAAB finalized binary results exclude DNP/voids; spread<=0.05 filter applied to F3; exact ceil fee `ceil(7*p*(1-p))/100`; no maker-ROI claim (shared shadow_sim cache dates={maker.get('dates')} <15, diagnostic only).")
    lines.append("- SQLite opened read-only only on `data/odds_hist.db?mode=ro`; no WAL/SHM touched; no database writes/checkpoints; intermediate prediction dumps deleted after frozen verification; required compact OOS predictions CSV kept.\n")
    lines.append("## Walk-forward OOS results (F1: 2023-24 -> 2024-25; F2: 2023-24+2024-25 -> 2025-26; F3 frozen 2025-26 -> Dec-2026)\n")
    lines.append("| Fold | Sport | Arm | n | Brier | Log-loss | ECE |")
    lines.append("|---|---|---|---:|---:|---:|---:|")
    for fold in ["F1", "F2", "F3"]:
        fr = out["folds"][fold]
        arms = [("ALL", fr["overall"]["metrics"])]
        for sp, sv in fr["by_sport"].items():
            arms.append((sp, sv["metrics"]))
        for sp, mets in arms:
            for arm in ["raw_market", "parent_model", "temp_global", "beta_hier", "temp_liq"]:
                mm = mets.get(arm)
                if not mm:
                    continue
                lines.append(f"| {fold} | {sp} | {arm} | {mm['n']} | {fmt(mm['brier'])} | {fmt(mm['logloss'])} | {fmt(mm['ece'])} |")
    lines.append("\n### Key deltas (negative delta = candidate better than baseline)\n")
    lines.append("| Fold | Test | n | delta Brier | CI game | CI date | p_used | q_BH | both CI neg |")
    lines.append("|---|---|---:|---:|---|---|---:|---:|---|")
    for fold in ["F1", "F2", "F3"]:
        ev = out["folds"][fold]["overall"]["deltas"]
        for key in ["beta_hier_vs_temp_global", "beta_hier_vs_beta_global",
                    "beta_hier_vs_raw_market", "beta_hier_vs_parent_model",
                    "temp_liq_vs_temp_global_subset"]:
            d = ev.get(key)
            if not d:
                continue
            lines.append(f"| {fold} | {key} | {d.get('n', out['folds'][fold]['test_rows'])} | {fmt(d.get('delta_brier'))} | {ci_txt(d.get('ci_gid'))} | {ci_txt(d.get('ci_date'))} | {fmt(d.get('p_used'))} | {fmt(qlook.get((fold, key)), 4)} | {d.get('both_ci_neg')} |")
    lines.append("\n## Hypothesis tests separately\n")
    h1m = hypotheses["H1_FBQ723_multinomial"]
    lines.append("### H1-FBQ723: coherent alternate-rung multinomial calibration\n")
    lines.append(f"- Ladder audit historical: {h1m['hist_ladder_audit']}; F3 NBA ladder audit: {h1m['f3_ladder_audit']}; F3 box/results agreement={fmt(h1m.get('f3_box_results_agree'), 4)}.")
    lines.append(f"- Raw market inversion baseline zero -> inversion-reduction claim cannot pass (inversion reduction possible={h1m.get('pass_inversion_reduction')}); multinomial preserves zero inversions by construction. OOS Brier/log-loss and inversion rates by fold:")
    lines.append("| Fold | Arm | n_all | Brier_all | Logloss_all | n_hi | Brier_hi | Logloss_hi | inversion_rate |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for fold in ["F1", "F2", "F3"]:
        lm = h1m["results"][fold]["metrics"]
        for arm in ["raw_market", "temp_rung", "multinomial"]:
            a = lm[arm]
            al = a["all"]; hh = a["high_prob_ask_ge_090"]
            lines.append(f"| {fold} | {arm} | {al.get('n')} | {fmt(al.get('brier'))} | {fmt(al.get('logloss'))} | {hh.get('n')} | {fmt(hh.get('brier'))} | {fmt(hh.get('logloss'))} | {fmt(a.get('inversion_rate'), 4)} |")
    lines.append("\n### H2-FBQ723: Venn-Abers intervals and abstention ROI\n")
    lines.append("- Venn-Abers diagnostics (OOS by fold):")
    lines.append("| Fold | n | mean width | median width | Brier VA mid | Brier raw | corr(width, abs err) | corr(width, overpricing) |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for fold in ["F1", "F2", "F3"]:
        vd = out["folds"][fold]["venn_abers"]
        lines.append(f"| {fold} | {vd.get('n')} | {fmt(vd.get('mean_width'))} | {fmt(vd.get('median_width'))} | {fmt(vd.get('brier_va_mid'))} | {fmt(vd.get('brier_raw'))} | {fmt(vd.get('corr_width_abs_err'))} | {fmt(vd.get('corr_width_overpricing'))} |")
    lines.append("- F3 real-ask ROI rules (dollar stakes, $1 per contract, exact fee, real Kalshi asks):")
    lines.append("| Rule | n_bets | stake | P/L | ROI | CI game | CI date | p_used | both CI pos |")
    lines.append("|---|---:|---:|---:|---:|---|---|---:|---|")
    for r in roi_summary["rules"]:
        lines.append(f"| {r['rule']} | {r.get('n_bets')} | {fmt(r.get('stake_dollars'), 2)} | {fmt(r.get('profit_dollars'), 2)} | {fmt(r.get('roi'))} | {ci_txt(r.get('ci_gid'))} | {ci_txt(r.get('ci_date'))} | {fmt(r.get('p_used'))} | {r.get('both_ci_pos', False)} |")
    lines.append(f"- F3 narrow vs wide diagnostic: {roi_summary.get('narrow_vs_wide')}")
    lines.append(f"- NCAAB 2025-26 diagnostic ROI (no claim): {hypotheses['H2_FBQ723_venn_abers'].get('ncaab_roi_diagnostic')}")
    lines.append("\n### H1-DISC006: beta calibration partially pooled across sport and market vs global temperature scaling\n")
    h1d = hypotheses["H1_DISC006_beta_hier"]
    lines.append(f"- F1 beta_hier beats raw market, parent, temp_global and global beta: {h1d.get('f1_beats_market_parent_temp_hier_vs_beta')}; F2: {h1d.get('f2_beats_market_parent_temp_hier_vs_beta')}; partial-pooling increment vs beta_global F1={h1d.get('f1_partial_pooling_increment_vs_beta_global')}, F2={h1d.get('f2_partial_pooling_increment_vs_beta_global')}; pass_deployable={h1d['pass_deployable']}.")
    lines.append(f"- F3 beta_hier vs raw market: {h1d.get('f3_delta_vs_raw')}; vs temp_global: {h1d.get('f3_delta_vs_temp_global')}; vs beta_global: {h1d.get('f3_delta_vs_beta_global')}.")
    lines.append("- Fitted beta_hier parameters: see JSON `folds.*.fits.beta_hier` (lambda selected on training folds only; unseen sport/market groups fall back to global parameters).")
    lines.append("\n### H2-DISC006: temperature scaling conditioned on quote liquidity and time to tip\n")
    h2d = hypotheses["H2_DISC006_temp_liquidity_time"]
    for fold in ["F1", "F2", "F3"]:
        d = h2d.get(f"{fold.lower()}_temp_liq_vs_temp_global")
        lines.append(f"- {fold} temp_liq vs temp_global (thin/late rank-conditioned): {d}")
    lines.append(f"- pass_deployable={h2d['pass_deployable']}.")
    lines.append("\n## Feature discovery (t2735u): PBP and DuckDB candidate variables\n")
    lines.append(f"- Tests={feat_summary['n_tests']}, BH<=0.05={feat_summary['n_significant_bh_005']}, Holm<=0.05={feat_summary['n_significant_holm_005']}, BH-significant improvements={feat_summary.get('n_significant_bh_improve', 0)}, BH-significant worsenings={feat_summary.get('n_significant_bh_worsen', 0)} (strict walk-forward OOS; PBP lagged prior games; DuckDB prop_lines ET-date join).")
    lines.append("| Fold | Panel | Feature | n_train | n_test | delta Brier vs temp | CI game | CI date | p_used | q_BH | q_Holm | both CI neg |")
    lines.append("|---|---|---|---:|---:|---:|---|---|---:|---:|---:|---|")
    for r in feat_summary["tests"]:
        lines.append(f"| {r.get('fold')} | {r.get('panel')} | {r.get('feature')} | {r.get('n_train')} | {r.get('n_test')} | {fmt(r.get('delta_brier_feat_minus_temp'))} | {ci_txt(r.get('ci_gid'))} | {ci_txt(r.get('ci_date'))} | {fmt(r.get('p_used'))} | {fmt(r.get('q_bh'))} | {fmt(r.get('q_holm'))} | {r.get('both_ci_neg')} |")
    lines.append("\n## Strongest counterargument and verdict rationale\n")
    lines.append("- Counterargument: the raw market price is already highly well calibrated and coherent at 90%+ (raw ladder inversion rate is 0% historical and 0% on F3 NBA ladders), so a monotone calibration map cannot remove inversions; global temperature/Platt scaling absorbs most first-order overconfidence, and any small beta/hierarchical or liquidity-conditioned gain must survive clustered CIs, BH/Holm, and exact fees.")
    lines.append("- Fee-adjusted taker ROI at 90%+ prices is structurally hard: the exact Kalshi fee is 1 cent per contract around p=0.94 and the ask already includes vig, so a model must beat ask plus fee on at least 50 legs with both game- and date-clustered CIs above zero. The F3 rules above show whether any model clears that gate; the verdict is fail-closed.")
    lines.append(f"- Formal primary-test multiplicity: {out['primary_tests']['n_tests']} tests, BH<=0.05={out['primary_tests']['n_bh_005']}, Holm<=0.05={out['primary_tests']['n_holm_005']}.")
    lines.append("\n## Verification and artifacts\n")
    lines.append(f"- Frozen evaluator + blind recompute on F3 primary predictions: ran={frozen.get('ran')}, returncode={frozen.get('frozen_returncode')}, blind={frozen.get('blind')}, tmp_deleted={frozen.get('tmp_deleted')}.")
    lines.append(f"- Maker diagnostic only (no maker-ROI claim): {maker}.")
    lines.append(f"- Required artifacts: `research/freebuff_runs/{STEM}.md`, `research/freebuff_runs/{STEM}.json`, `research/freebuff_runs/{STEM}_preds.csv`, `research/freebuff_runs/{STEM}.py`.\n")
    REPORT.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()

