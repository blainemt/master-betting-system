#!/usr/bin/env python3
"""FBQ-834: Right-tail ceiling YES T10 -- cross-sport parametric right-tail model.

Research only.  Read-only SQLite (URI mode=ro), no bets/orders/API calls, no DB writes.
Writes only inside research/freebuff_runs/ (script, JSON, MD, optional compact preds).
"""
from __future__ import annotations

import os
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "2")

import glob
import json
import math
import re
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.sparse import lil_matrix
from scipy.stats import (nbinom, poisson, norm, genpareto, skew, jf_skew_t)
from sklearn.mixture import GaussianMixture
from sklearn.linear_model import LogisticRegression

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
WORK = os.path.join(HERE, "fbq834_work")
STEM = "fbq834_rt_cross_sport_parametric_right_tail_skew_compound_poisson_alt_lines"
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
OUT_PREDS = os.path.join(HERE, STEM + "_preds.csv")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")

ODDS_DB = os.path.join(ROOT, "data", "odds_hist.db")
CLEAN = os.path.join(ROOT, "research", "nfl_specialist", "ns9_cos028",
                     "fs_nfl_contracts_features_clean.parquet")
PBP_DIR = os.path.join(ROOT, "research", "nfl_specialist", "ns9_cos028", "raw")
NBA_BASE = os.path.join(HERE, "fs_nba_base.parquet")
NHL_CONTRACTS = os.path.join(HERE, "fs_nhl_contracts_features.parquet")
NHL_DATASET = os.path.join(HERE, "fs_nhl_dataset.parquet")
CBB_GLOB = os.path.join(ROOT, "data", "cbb", "player_box_*.parquet")
ODDS_EVENT_DIR = os.path.join(ROOT, "data", "odds_api_historical", "event_odds")
QLOG_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")

SEED = 8342026
B_BOOT = 500
FEE_TAKER = 0.07
SPREAD_MAX = 0.05
BAD_MMDD = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
T0 = time.time()

FAMILIES = ["ALL", "FAM_MAIN", "FAM_HIGH_ALT", "FAM_EXT_ALT", "FAM_LONGSHOT"]
COUNT_MODELS = ["M_NB2", "M_PLN", "M_SKEWT", "M_GPD"]


def log(msg):
    print(f"[FBQ-834 {time.time() - T0:7.1f}s] {msg}", flush=True)


def clean_json(o):
    if isinstance(o, dict):
        return {str(k): clean_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_json(x) for x in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return [clean_json(x) for x in o.tolist()]
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


def fee1(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, dtype=float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece10(p, y, bins=10):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    edges = np.linspace(0, 1, bins + 1)
    e = 0.0
    for i in range(bins):
        m = (p >= edges[i]) & (p <= edges[i + 1] if i == bins - 1 else p < edges[i + 1])
        if m.any():
            e += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(e)


def boot_mean(vals, clusters, B=B_BOOT, seed=SEED):
    v = np.asarray(vals, dtype=float)
    cl = pd.factorize(pd.Series(clusters).astype(str).values)[0]
    g = int(cl.max()) + 1 if len(cl) else 0
    if g < 2 or len(v) == 0:
        return {"val": float(v.mean()) if len(v) else None, "ci95": [None, None], "p": None}
    sums = np.bincount(cl, weights=v, minlength=g)
    cnt = np.bincount(cl, minlength=g).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g, size=(B, g))
    bs = sums[idx].sum(axis=1) / np.maximum(cnt[idx].sum(axis=1), 1.0)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p_ge0 = float((np.sum(bs >= 0.0) + 1.0) / (B + 1.0))
    p_two = float(min(1.0, 2.0 * min(p_ge0, 1.0 - p_ge0)))
    return {"val": float(v.mean()), "ci95": [float(lo), float(hi)], "p": p_two}


def boot_ratio(profit, capital, clusters, B=B_BOOT, seed=SEED):
    p = np.asarray(profit, float)
    c = np.asarray(capital, float)
    cl = pd.factorize(pd.Series(clusters).astype(str).values)[0]
    g = int(cl.max()) + 1 if len(cl) else 0
    den = float(c.sum())
    val = float(p.sum() / den) if den > 0 else None
    if g < 2 or den <= 0:
        return {"val": val, "ci95": [None, None], "p_le0": None}
    sp = np.bincount(cl, weights=p, minlength=g)
    sc = np.bincount(cl, weights=c, minlength=g)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g, size=(B, g))
    bd = sc[idx].sum(axis=1)
    bs = np.where(bd > 1e-12, sp[idx].sum(axis=1) / np.maximum(bd, 1e-12), np.nan)
    bs = bs[np.isfinite(bs)]
    lo, hi = np.percentile(bs, [2.5, 97.5]) if len(bs) else (None, None)
    p_le0 = float((np.sum(bs <= 0.0) + 1.0) / (len(bs) + 1.0)) if len(bs) else None
    return {"val": val, "ci95": [float(lo) if lo is not None else None,
                                 float(hi) if hi is not None else None], "p_le0": p_le0}


def bh_adjust(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else float(np.clip(v, 0, 1))
                    for v in pvals], dtype=float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n - 1, -1, -1):
        i = order[rank]
        q[i] = prev = min(prev, p[i] * n / (rank + 1))
    return q.tolist()


def holm_adjust(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else float(np.clip(v, 0, 1))
                    for v in pvals], dtype=float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p)
    q = np.empty(n)
    prev = 0.0
    for rank, i in enumerate(order):
        q[i] = prev = min(1.0, max(prev, p[i] * (n - rank)))
    return q.tolist()


def git_tracked(path):
    r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                        os.path.relpath(path, ROOT)], capture_output=True, text=True)
    return r.returncode == 0


def safe_out(path):
    if os.path.exists(path) and git_tracked(path):
        base, ext = os.path.splitext(path)
        k = 2
        while os.path.exists(f"{base}_v{k}{ext}"):
            k += 1
        return f"{base}_v{k}{ext}"
    return path


def norm_name(s):
    s = str(s).lower().strip()
    s = re.sub(r"[^a-z ]", "", s)
    s = re.sub(r"\s+", " ", s)
    return s


def implied_to_decimal(am):
    a = pd.to_numeric(am, errors="coerce").to_numpy(float)
    out = np.full_like(a, np.nan)
    ok = np.isfinite(a) & (np.abs(a) >= 100.0)
    out[ok] = np.where(a[ok] > 0, 1.0 + a[ok] / 100.0, 1.0 + 100.0 / (-a[ok]))
    return out


# ---------------------------------------------------------------------------
# Causal prior-history features (strictly prior games)
# ---------------------------------------------------------------------------
def add_prior_history(df, group_cols, value_col):
    d = df.sort_values(group_cols + ["date_key", "gid"]).reset_index(drop=True).copy()
    d["_v"] = pd.to_numeric(d[value_col], errors="coerce")
    gb = d.groupby(group_cols, sort=False)
    cnt_prev = gb.cumcount().astype(float)
    sum_prev = gb["_v"].cumsum() - d["_v"]
    d["_sq"] = d["_v"] ** 2
    sq_prev = d.groupby(group_cols, sort=False)["_sq"].cumsum() - d["_sq"]
    mean_prev = sum_prev / cnt_prev.replace(0, np.nan)
    var_prev = ((sq_prev - cnt_prev * mean_prev ** 2) / (cnt_prev - 1).replace(0, np.nan)).clip(lower=0)
    sd_prev = np.sqrt(var_prev)
    z = (d["_v"] - mean_prev) / sd_prev.replace(0, np.nan)
    d["_exc"] = ((z > 1.25).astype(float) - 0.10565).fillna(0.0)
    exc_prev = d.groupby(group_cols, sort=False)["_exc"].cumsum() - d["_exc"]
    d["cand_tail_excess"] = (exc_prev / cnt_prev.replace(0, np.nan)).where(cnt_prev >= 5)
    d["cand_count_fano"] = (var_prev / mean_prev.replace(0, np.nan)).where(cnt_prev >= 5)
    d["prior_mean"] = mean_prev
    d["prior_sd"] = sd_prev
    d["prior_n"] = cnt_prev
    return d.drop(columns=["_v", "_sq", "_exc"])


def enforce_monotone(df, p, pg_col="pg_key", line_col="line"):
    p = np.asarray(p, dtype=float).copy()
    out = df[[pg_col, line_col]].copy()
    out["_p"] = p
    out["_i"] = np.arange(len(out))
    out = out.sort_values([pg_col, line_col, "_i"])
    vals = np.array(out["_p"].to_numpy(float), dtype=float, copy=True)
    for _, idx in out.groupby(pg_col, sort=False).indices.items():
        vals[idx] = np.minimum.accumulate(vals[idx])
    out["_p"] = vals
    return out.sort_values("_i")["_p"].to_numpy(float)


# ---------------------------------------------------------------------------
# Distribution fitting / prediction: NB2, Poisson-lognormal, discretized skew-t, GPD
# ---------------------------------------------------------------------------
_HNODES, _HWEIGHTS = np.polynomial.hermite_e.hermegauss(12)
_HWEIGHTS = _HWEIGHTS / np.sqrt(2.0 * np.pi)
_HZ = _HNODES.astype(float)
_HW = _HWEIGHTS.astype(float)


def _nll_nb2(theta, y, mu):
    c = theta[0]
    alpha = np.exp(theta[1])
    m = np.maximum(c * mu, 1e-4)
    n = 1.0 / alpha
    p = n / (n + m)
    ll = nbinom.logpmf(y, n, p)
    return -float(np.sum(ll))


def fit_nb2(y, mu):
    y = np.asarray(y, float)
    mu = np.asarray(mu, float)
    ok = np.isfinite(y) & np.isfinite(mu) & (y >= 0) & (np.round(y) == y) & (mu > 0)
    y, mu = y[ok], mu[ok]
    if len(y) > 30000:
        rng = np.random.default_rng(SEED)
        ii = rng.choice(len(y), 30000, replace=False)
        y, mu = y[ii], mu[ii]
    best = None
    for init in ([1.0, 0.0], [1.0, 0.5], [0.95, -0.5]):
        try:
            r = minimize(_nll_nb2, np.array(init), args=(y, mu), method="L-BFGS-B",
                         bounds=[(0.5, 1.6), (-5.0, 2.5)])
            if best is None or r.fun < best.fun:
                best = r
        except Exception:
            pass
    if best is None:
        return {"c": 1.0, "alpha": 1.0}
    return {"c": float(best.x[0]), "alpha": float(np.exp(best.x[1]))}


def _nll_pln(theta, y, mu):
    c = theta[0]
    sig = np.exp(theta[1])
    m = np.maximum(c * mu, 1e-4)
    lam = m[:, None] * np.exp(sig * _HZ[None, :] - 0.5 * sig * sig)
    pmf = np.sum(_HW[None, :] * np.exp(poisson.logpmf(y[:, None], lam)), axis=1)
    pmf = np.clip(pmf, 1e-300, None)
    return -float(np.sum(np.log(pmf)))


def fit_pln(y, mu):
    y = np.asarray(y, float)
    mu = np.asarray(mu, float)
    ok = np.isfinite(y) & np.isfinite(mu) & (y >= 0) & (np.round(y) == y) & (mu > 0)
    y, mu = y[ok], mu[ok]
    if len(y) > 12000:
        rng = np.random.default_rng(SEED + 1)
        ii = rng.choice(len(y), 12000, replace=False)
        y, mu = y[ii], mu[ii]
    best = None
    for init in ([1.0, 0.0], [1.0, -0.7], [0.95, 0.5]):
        try:
            r = minimize(_nll_pln, np.array(init), args=(y, mu), method="L-BFGS-B",
                         bounds=[(0.5, 1.6), (-3.5, 1.5)])
            if best is None or r.fun < best.fun:
                best = r
        except Exception:
            pass
    if best is None:
        return {"c": 1.0, "sigma": 0.5}
    return {"c": float(best.x[0]), "sigma": float(np.exp(best.x[1]))}


def _nll_skewt(theta, y, mu):
    c = theta[0]
    a, b, logscale = theta[1], theta[2], theta[3]
    scale = np.exp(logscale)
    m = np.maximum(c * mu, 1e-4)
    s = np.sqrt(m + 0.5)
    z = (y - m) / s
    ll = jf_skew_t.logpdf(z, a, b, loc=0.0, scale=scale)
    return -float(np.sum(ll))


def fit_skewt(y, mu):
    y = np.asarray(y, float)
    mu = np.asarray(mu, float)
    ok = np.isfinite(y) & np.isfinite(mu) & (mu > 0)
    y, mu = y[ok], mu[ok]
    if len(y) > 6000:
        rng = np.random.default_rng(SEED + 2)
        ii = rng.choice(len(y), 6000, replace=False)
        y, mu = y[ii], mu[ii]
    best = None
    for init in ([1.0, 1.0, 1.0, 0.0], [1.0, 1.5, 1.5, 0.2], [1.0, 0.8, 2.0, -0.2]):
        try:
            r = minimize(_nll_skewt, np.array(init), args=(y, mu), method="L-BFGS-B",
                         bounds=[(0.5, 1.6), (-4.0, 4.0), (0.2, 6.0), (-2.0, 2.0)],
                         options={"maxiter": 80})
            if best is None or r.fun < best.fun:
                best = r
        except Exception:
            pass
    if best is None:
        return {"c": 1.0, "a": 1.0, "b": 1.0, "scale": 1.0}
    return {"c": float(best.x[0]), "a": float(best.x[1]), "b": float(best.x[2]),
            "scale": float(np.exp(best.x[3]))}


def fit_gpd(y):
    y = np.asarray(y, float)
    y = y[np.isfinite(y) & (y >= 0)]
    if len(y) < 50:
        return {"u": 0.0, "xi": 0.0, "sigma": 1.0, "p_exceed": 0.0, "train_sorted": y}
    u = float(np.quantile(y, 0.90))
    exc = y[y > u] - u
    p_exc = float(np.mean(y > u))
    if len(exc) >= 20 and np.std(exc) > 1e-6:
        try:
            xi, loc, sig = genpareto.fit(exc, floc=0.0)
            if not (np.isfinite(xi) and np.isfinite(sig) and sig > 0):
                raise ValueError
            xi = float(np.clip(xi, -0.45, 0.8))
            sig = float(sig)
        except Exception:
            xi, sig = 0.1, float(np.std(exc))
    else:
        xi, sig = 0.1, max(float(np.std(exc)), 1e-3)
    return {"u": u, "xi": xi, "sigma": sig, "p_exceed": p_exc,
            "train_sorted": np.sort(y.astype(float))}


def fit_count_models(y, mu):
    return {
        "M_NB2": fit_nb2(y, mu),
        "M_PLN": fit_pln(y, mu),
        "M_SKEWT": fit_skewt(y, mu),
        "M_GPD": fit_gpd(y),
    }


def _chunk_slice(n, size=40000):
    for i in range(0, n, size):
        yield slice(i, min(i + size, n))


def predict_count_models(models, mu, lines, chunk=40000):
    mu = np.asarray(mu, float)
    lines = np.asarray(lines, float)
    n = len(mu)
    k = np.floor(lines).astype(float) + 1.0  # P(Y > line) for half-integer line
    out = {m: np.full(n, np.nan) for m in models}
    if "M_NB2" in models:
        pr = models["M_NB2"]
        m = np.maximum(pr["c"] * mu, 1e-4)
        nsz = 1.0 / max(pr["alpha"], 1e-4)
        p = nsz / (nsz + m)
        out["M_NB2"] = nbinom.sf(k - 1.0, nsz, p)
    if "M_PLN" in models:
        pr = models["M_PLN"]
        m = np.maximum(pr["c"] * mu, 1e-4)
        sig = pr["sigma"]
        res = np.empty(n)
        for sl in _chunk_slice(n, chunk):
            mm = m[sl]
            kk = k[sl]
            lam = mm[:, None] * np.exp(sig * _HZ[None, :] - 0.5 * sig * sig)
            res[sl] = np.sum(_HW[None, :] * poisson.sf((kk - 1.0)[:, None], lam), axis=1)
        out["M_PLN"] = res
    if "M_SKEWT" in models:
        pr = models["M_SKEWT"]
        m = np.maximum(pr["c"] * mu, 1e-4)
        s = np.sqrt(m + 0.5)
        x = (k - 0.5 - m) / s
        out["M_SKEWT"] = jf_skew_t.sf(x, pr["a"], pr["b"], loc=0.0, scale=pr["scale"])
    if "M_GPD" in models:
        pr = models["M_GPD"]
        tr = pr["train_sorted"]
        if len(tr):
            emp = (len(tr) - np.searchsorted(tr, lines, side="right")) / len(tr)
        else:
            emp = np.full(n, np.nan)
        g = np.where(lines >= pr["u"],
                     pr["p_exceed"] * genpareto.sf(np.maximum(lines - pr["u"], 0.0),
                                                   c=pr["xi"], loc=0, scale=pr["sigma"]),
                     emp)
        out["M_GPD"] = np.clip(g, 0.0, 1.0)
    for m in out:
        out[m] = np.clip(np.nan_to_num(out[m], nan=0.05, posinf=1.0, neginf=0.0), 1e-5, 1 - 1e-5)
    return out


# ---------------------------------------------------------------------------
# NFL compound-Poisson normal-gain body + explosive-chunk mixture
# ---------------------------------------------------------------------------
def load_pbp_plays(seasons, market):
    parts = []
    for s in seasons:
        p = os.path.join(PBP_DIR, f"play_by_play_{s}.csv.gz")
        if not os.path.exists(p):
            continue
        if market == "player_rush_yds":
            q = f"""SELECT yards_gained FROM read_csv_auto('{p}', sample_size=200)
                    WHERE rush=1 AND rusher_id IS NOT NULL AND yards_gained IS NOT NULL"""
        else:
            q = f"""SELECT yards_gained FROM read_csv_auto('{p}', sample_size=200)
                    WHERE pass=1 AND complete_pass=1 AND receiver_id IS NOT NULL AND yards_gained IS NOT NULL"""
        con = duckdb.connect()
        d = con.execute(q).fetchdf()
        con.close()
        if len(d):
            parts.append(pd.to_numeric(d["yards_gained"], errors="coerce").dropna().to_numpy(float))
    return np.concatenate(parts) if parts else np.array([], float)


def fit_gain_mixture(seasons, market):
    gains = load_pbp_plays(seasons, market)
    gains = gains[np.isfinite(gains)]
    if len(gains) < 200:
        return {"mu_body": 4.0, "sd_body": 4.0, "mu_chunk": 20.0, "sd_chunk": 10.0,
                "w_chunk": 0.12, "n_plays": int(len(gains))}
    gm = GaussianMixture(n_components=2, random_state=SEED, max_iter=150, tol=1e-3)
    gm.fit(gains.reshape(-1, 1))
    means = gm.means_.ravel()
    sds = np.sqrt(gm.covariances_.ravel())
    ws = gm.weights_.ravel()
    order = np.argsort(means)
    b, c = order[0], order[1]
    return {"mu_body": float(means[b]), "sd_body": float(max(sds[b], 0.5)),
            "mu_chunk": float(means[c]), "sd_chunk": float(max(sds[c], 1.0)),
            "w_chunk": float(np.clip(ws[c], 0.01, 0.99)), "n_plays": int(len(gains))}


def cpmix_predict(mix, lam, lines, n_sim=12000, n_bins=50):
    lam = np.asarray(lam, float)
    lines = np.asarray(lines, float)
    n = len(lam)
    out = np.full(n, np.nan)
    lam = np.clip(np.nan_to_num(lam, nan=np.nanmedian(lam) if np.isfinite(lam).any() else 2.0), 0.05, 45.0)
    # quantile bins of lambda
    qs = np.unique(np.quantile(lam, np.linspace(0, 1, min(n_bins, max(4, len(np.unique(lam)))))))
    bins = np.clip(np.searchsorted(qs, lam, side="right") - 1, 0, len(qs) - 1)
    rng = np.random.default_rng(SEED + 31)
    for b in range(len(qs)):
        m = bins == b
        if not m.any():
            continue
        lb = float(np.median(lam[m]))
        draws = rng.poisson(lb, size=n_sim)
        tot = int(draws.sum())
        if tot == 0:
            out[m] = 0.5
            continue
        comp = rng.random(tot) < mix["w_chunk"]
        g = np.empty(tot, float)
        nb = int((~comp).sum())
        nc = int(comp.sum())
        if nb:
            g[~comp] = rng.normal(mix["mu_body"], mix["sd_body"], nb)
        if nc:
            g[comp] = rng.normal(mix["mu_chunk"], mix["sd_chunk"], nc)
        cs = np.concatenate([[0.0], np.cumsum(g)])
        starts = np.concatenate([[0], np.cumsum(draws)[:-1]])
        ends = starts + draws
        sums = cs[ends] - cs[starts]
        sums.sort()
        ln = lines[m]
        out[m] = (n_sim - np.searchsorted(sums, ln, side="right")) / float(n_sim)
    return np.clip(np.nan_to_num(out, nan=0.05), 1e-5, 1 - 1e-5)


# ---------------------------------------------------------------------------
# Panel builders
# ---------------------------------------------------------------------------
def build_nfl_panel():
    path = os.path.join(WORK, "nfl_panel.parquet")
    if os.path.exists(path):
        return pd.read_parquet(path)
    cols = ["event_id", "market", "player", "line", "gid", "pid", "date", "actual", "y",
            "books", "market_p", "over_decimal", "under_decimal", "modal_line", "alt_dir",
            "source", "position", "carries_ewm5", "targets_ewm5", "receptions_ewm5",
            "rushing_yards_ewm5", "receiving_yards_ewm5"]
    d = pd.read_parquet(CLEAN, columns=cols)
    d = d[(d["source"] == "book_2023_2025") &
          (d["market"].isin(["player_rush_yds", "player_reception_yds"]))].copy()
    for c in ["line", "actual", "market_p", "over_decimal", "under_decimal", "modal_line",
              "carries_ewm5", "targets_ewm5", "receptions_ewm5"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["date"] = pd.to_datetime(d["date"], errors="coerce")
    d["slate_date"] = d["date"].dt.strftime("%Y-%m-%d")
    d["mmdd"] = d["date"].dt.strftime("%m-%d")
    d["ask"] = 1.0 / d["over_decimal"].replace(0, np.nan)
    d["fair"] = d["market_p"]
    d["spread"] = d["ask"] - d["fair"]
    d["modal_line"] = d["modal_line"].fillna(d.groupby(["gid", "pid", "market"])["line"].transform("median"))
    d = d[d["actual"].notna() & (d["line"] > 0) & (d["line"] % 1 != 0) &
          (d["ask"] > 0) & d["fair"].between(1e-6, 1 - 1e-6) &
          (d["spread"] <= SPREAD_MAX) & (~d["mmdd"].isin(BAD_MMDD))].copy()
    d["y"] = (d["actual"] > d["line"]).astype(float)
    d["sport"] = "NFL"
    # season mapping from dates: 2023-09..2024-01 -> 2023-24; etc.
    yr = d["date"].dt.year
    mo = d["date"].dt.month
    start_yr = pd.Series(np.where(mo >= 7, yr, yr - 1), index=d.index)
    d["season"] = start_yr.astype(str) + "-" + (start_yr + 1).astype(str).str[-2:]
    d["pg_key"] = d["gid"].astype(str) + "|" + d["pid"].astype(str) + "|" + d["market"]
    d["FAM_MAIN"] = (np.abs(d["line"] - d["modal_line"]) < 1e-9).astype(int)
    d["FAM_HIGH_ALT"] = (d["line"] > d["modal_line"] + 1e-9).astype(int)
    d["FAM_EXT_ALT"] = ((d["FAM_HIGH_ALT"] == 1) & (d["fair"] <= 0.15)).astype(int)
    d["FAM_LONGSHOT"] = (d["ask"] >= 0.70).astype(int)
    d["lam"] = np.where(d["market"] == "player_rush_yds", d["carries_ewm5"],
                        d["receptions_ewm5"]).astype(float)
    d["lam"] = d["lam"].clip(lower=0.05)
    # PBP-derived candidate features (strictly prior games)
    pbp_path = os.path.join(WORK, "nfl_pbp_hist.parquet")
    if not os.path.exists(pbp_path):
        rows = []
        for s in [2023, 2024, 2025]:
            p = os.path.join(PBP_DIR, f"play_by_play_{s}.csv.gz")
            con = duckdb.connect()
            q1 = f"""SELECT game_id AS gid, rusher_id AS pid, 'player_rush_yds' AS market,
                      MIN(CAST(game_date AS VARCHAR)) AS date_key, COUNT(*) AS count_val,
                      AVG(CASE WHEN yards_gained >= 15 THEN 1.0 ELSE 0.0 END) AS chunk_val
                      FROM read_csv_auto('{p}', sample_size=200)
                      WHERE rush=1 AND rusher_id IS NOT NULL AND yards_gained IS NOT NULL
                      GROUP BY 1,2,3"""
            q2 = f"""SELECT game_id AS gid, receiver_id AS pid, 'player_reception_yds' AS market,
                      MIN(CAST(game_date AS VARCHAR)) AS date_key, COUNT(*) AS count_val,
                      AVG(CASE WHEN yards_gained >= 20 THEN 1.0 ELSE 0.0 END) AS chunk_val
                      FROM read_csv_auto('{p}', sample_size=200)
                      WHERE pass=1 AND complete_pass=1 AND receiver_id IS NOT NULL AND yards_gained IS NOT NULL
                      GROUP BY 1,2,3"""
            rows.append(con.execute(q1).fetchdf())
            rows.append(con.execute(q2).fetchdf())
            con.close()
        h = pd.concat(rows, ignore_index=True)
        h["date_key"] = pd.to_datetime(h["date_key"], errors="coerce")
        h["chunk_val"] = pd.to_numeric(h["chunk_val"], errors="coerce")
        h["count_val"] = pd.to_numeric(h["count_val"], errors="coerce")
        h1 = add_prior_history(h.rename(columns={"chunk_val": "val"}), ["pid", "market"], "val")
        h1 = h1.rename(columns={"prior_mean": "pbp_prior_chunk", "cand_tail_excess": "pbp_cand_tail"})
        h2 = add_prior_history(h.rename(columns={"count_val": "val"}), ["pid", "market"], "val")
        h2 = h2.rename(columns={"cand_count_fano": "pbp_count_fano", "prior_mean": "pbp_prior_count"})
        h = h1[["gid", "pid", "market", "pbp_prior_chunk", "pbp_cand_tail"]].merge(
            h2[["gid", "pid", "market", "pbp_count_fano", "pbp_prior_count"]],
            on=["gid", "pid", "market"], how="outer")
        h["gid"] = h["gid"].astype(str)
        h["pid"] = h["pid"].astype(str)
        h.to_parquet(pbp_path, index=False)
    h = pd.read_parquet(pbp_path)
    d["gid"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    d = d.merge(h, on=["gid", "pid", "market"], how="left")
    d["cand_tail_excess"] = d["pbp_cand_tail"]
    d["cand_count_fano"] = d["pbp_count_fano"]
    d.to_parquet(path, index=False)
    return d


def _read_odds_ladders(sport_db, markets):
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    mlist = ",".join("'" + m + "'" for m in markets)
    q = f"""
    WITH ranked AS (
      SELECT event_id, player, market, book, line, over_price, under_price,
             commence_time, snapshot_ts,
             ROW_NUMBER() OVER (PARTITION BY event_id, player, market, book
                                ORDER BY snapshot_ts DESC) rn
      FROM prop_lines
      WHERE sport='{sport_db}' AND market IN ({mlist})
        AND snapshot_ts < commence_time
    )
    SELECT event_id, player, market, book, line, over_price, under_price,
           commence_time, snapshot_ts
    FROM ranked WHERE rn=1
    """
    d = pd.read_sql(q, con)
    con.close()
    return d


def _aggregate_ladder(d):
    d = d.copy()
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d["over_price"] = pd.to_numeric(d["over_price"], errors="coerce")
    d["under_price"] = pd.to_numeric(d["under_price"], errors="coerce")
    d = d[d["line"].notna() & (d["line"] > 0) & (d["line"] % 1 != 0)].copy()
    do = implied_to_decimal(d["over_price"])
    du = implied_to_decimal(d["under_price"])
    d["po"] = 1.0 / do
    d["pu"] = 1.0 / du
    d = d[np.isfinite(d["po"]) & np.isfinite(d["pu"])].copy()
    d["fair_book"] = d["po"] / (d["po"] + d["pu"])
    d["ask_book"] = d["po"]
    g = d.groupby(["event_id", "player", "market", "line"], as_index=False).agg(
        nbooks=("book", "nunique"),
        fair=("fair_book", "median"),
        ask=("ask_book", "median"),
        commence_time=("commence_time", "first"),
    )
    g["spread"] = g["ask"] - g["fair"]
    g = g[g["spread"] <= SPREAD_MAX].copy()
    # modal/main line: most books, tie closest to 0.5
    g["_tie"] = (g["fair"] - 0.5).abs()
    g = g.sort_values(["event_id", "player", "market", "nbooks", "_tie"],
                      ascending=[True, True, True, False, True])
    g["_rank"] = g.groupby(["event_id", "player", "market"]).cumcount()
    main = g[g["_rank"] == 0][["event_id", "player", "market", "line"]].rename(
        columns={"line": "modal_line"})
    g = g.merge(main, on=["event_id", "player", "market"], how="left")
    g["ct"] = pd.to_datetime(g["commence_time"], utc=True, errors="coerce")
    g["slate_date"] = g["ct"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    g["mmdd"] = g["ct"].dt.tz_convert(ET).dt.strftime("%m-%d")
    g["FAM_MAIN"] = (np.abs(g["line"] - g["modal_line"]) < 1e-9).astype(int)
    g["FAM_HIGH_ALT"] = (g["line"] > g["modal_line"] + 1e-9).astype(int)
    g["FAM_EXT_ALT"] = ((g["FAM_HIGH_ALT"] == 1) & (g["fair"] <= 0.15)).astype(int)
    g["FAM_LONGSHOT"] = (g["ask"] >= 0.70).astype(int)
    return g.drop(columns=["_tie", "_rank"])


def build_nba_ladder():
    path = os.path.join(WORK, "nba_ladder.parquet")
    if os.path.exists(path):
        return pd.read_parquet(path)
    markets = ["player_points", "player_rebounds", "player_assists", "player_threes"]
    raw = _read_odds_ladders("basketball_nba", markets)
    g = _aggregate_ladder(raw)
    g = g[~g["mmdd"].isin(BAD_MMDD)].copy()
    # main outcome/priors from fs_nba_base
    b = pd.read_parquet(NBA_BASE, columns=[
        "event_id", "gid", "pid", "date_et", "season", "market", "player",
        "line", "actual", "mean_stat", "sd_stat", "n_prior", "min_actual"])
    b = b.drop_duplicates(["event_id", "player", "market"]).copy()
    b = b.rename(columns={"line": "base_line"})
    g = g.merge(b, on=["event_id", "player", "market"], how="left")
    # ET date from commence_time vs base date_et (audit)
    g["date_match"] = (g["slate_date"] == g["date_et"]).astype(float)
    g["y"] = np.where(g["actual"].notna() & (g["line"] > 0),
                      (g["actual"] > g["line"]).astype(float), np.nan)
    g["pg_key"] = g["gid"].astype(str) + "|" + g["pid"].astype(str) + "|" + g["market"]
    g["prior_mu"] = pd.to_numeric(g["mean_stat"], errors="coerce")
    g["prior_sd"] = pd.to_numeric(g["sd_stat"], errors="coerce")
    # candidate features from strictly-prior main-line outcome history
    hist_path = os.path.join(WORK, "nba_hist_feats.parquet")
    if not os.path.exists(hist_path):
        hb = b.copy()
        hb["date_key"] = pd.to_datetime(hb["date_et"], errors="coerce")
        hb["gid"] = hb["gid"].astype(str)
        hb["player"] = hb["player"].astype(str)
        hb["val"] = pd.to_numeric(hb["actual"], errors="coerce")
        hb = hb[hb["val"].notna()].copy()
        h = add_prior_history(hb, ["player", "market"], "val")
        h[["event_id", "player", "market", "cand_tail_excess", "cand_count_fano"]].to_parquet(
            hist_path, index=False)
    h = pd.read_parquet(hist_path)
    g = g.merge(h, on=["event_id", "player", "market"], how="left")
    g["sport"] = "NBA"
    g = g[g["y"].notna() & g["prior_mu"].notna() & (g["prior_mu"] > 0)].copy()
    # fill small missing prior_mu (already dropped above) - keep coverage note
    g.to_parquet(path, index=False)
    return g


def build_nhl_ladder():
    path = os.path.join(WORK, "nhl_ladder.parquet")
    if os.path.exists(path):
        return pd.read_parquet(path)
    markets = ["player_points", "player_shots_on_goal"]
    raw = _read_odds_ladders("icehockey_nhl", markets)
    g = _aggregate_ladder(raw)
    g = g[~g["mmdd"].isin(BAD_MMDD)].copy()
    c = pd.read_parquet(NHL_CONTRACTS, columns=[
        "event_id", "market", "player", "gid", "pid", "date", "season", "actual", "line"])
    c = c.drop_duplicates(["event_id", "market", "player"]).copy()
    c = c.rename(columns={"line": "base_line", "date": "contract_date"})
    g = g.merge(c, on=["event_id", "market", "player"], how="left")
    g["date_match"] = (g["slate_date"] == g["contract_date"]).astype(float)
    g["y"] = np.where(g["actual"].notna() & (g["line"] > 0),
                      (g["actual"] > g["line"]).astype(float), np.nan)
    g["pg_key"] = g["gid"].astype(str) + "|" + g["pid"].astype(str) + "|" + g["market"]
    # prior features from fs_nhl_dataset outcomes (strictly prior player games)
    hist_path = os.path.join(WORK, "nhl_hist_feats.parquet")
    if not os.path.exists(hist_path):
        ds = pd.read_parquet(NHL_DATASET, columns=["gid", "pid", "name", "date", "y_points", "y_sog"])
        ds["gid"] = ds["gid"].astype(str)
        ds["pid"] = ds["pid"].astype(str)
        ds["date_key"] = pd.to_datetime(ds["date"], errors="coerce")
        outs = []
        for mkt, col in [("player_points", "y_points"), ("player_shots_on_goal", "y_sog")]:
            t = ds[["gid", "pid", "date_key", col]].rename(columns={col: "val"})
            t["market"] = mkt
            t = t[t["val"].notna()].copy()
            hh = add_prior_history(t, ["pid", "market"], "val")
            outs.append(hh[["gid", "pid", "market", "prior_mean", "prior_sd",
                            "cand_tail_excess", "cand_count_fano"]])
        pd.concat(outs, ignore_index=True).to_parquet(hist_path, index=False)
    h = pd.read_parquet(hist_path)
    h["gid"] = h["gid"].astype(str)
    h["pid"] = h["pid"].astype(str)
    g["gid"] = g["gid"].astype(str)
    g["pid"] = g["pid"].astype(str)
    g = g.merge(h, on=["gid", "pid", "market"], how="left")
    g["sport"] = "NHL"
    g["prior_mu"] = pd.to_numeric(g["prior_mean"], errors="coerce")
    g = g[g["y"].notna() & (g["prior_mu"] > 0)].copy()
    g.to_parquet(path, index=False)
    return g


def build_ncaab_panel():
    path = os.path.join(WORK, "ncaab_panel.parquet")
    if os.path.exists(path):
        return pd.read_parquet(path)
    files = sorted(glob.glob(CBB_GLOB))
    d = duckdb.connect().execute(f"""
      SELECT season, game_id, CAST(game_date AS VARCHAR) AS game_date,
             strftime(timezone('America/New_York', CAST(game_date_time AS TIMESTAMPTZ)),'%Y-%m-%d') AS slate_date,
             athlete_id, athlete_display_name, team_short_display_name, minutes,
             points, rebounds, assists, did_not_play, season_type
      FROM read_parquet({files}, union_by_name=true)
      WHERE season_type = 2
    """).fetchdf()
    d["did_not_play"] = d["did_not_play"].astype(bool)
    d = d[(~d["did_not_play"]) & (pd.to_numeric(d["minutes"], errors="coerce").fillna(0) > 0)].copy()
    d["slate_date"] = d["slate_date"].fillna(d["game_date"])
    d["gid"] = d["game_id"].astype(str)
    d["date_key"] = pd.to_datetime(d["slate_date"], errors="coerce")
    d["season_label"] = d["season"].map({2024: "2023-24", 2025: "2024-25",
                                          2026: "2025-26", 2027: "2026-27"})
    d = d[d["season_label"].notna()].copy()
    d["name_key"] = d["athlete_display_name"].map(norm_name)
    outs = []
    for stat, col in [("points", "points"), ("rebounds", "rebounds"), ("assists", "assists")]:
        t = d[["gid", "slate_date", "date_key", "season_label", "athlete_id",
               "athlete_display_name", "name_key", "team_short_display_name", col]].copy()
        t = t.rename(columns={col: "value"})
        t["market"] = stat
        t["value"] = pd.to_numeric(t["value"], errors="coerce")
        t = t[t["value"].notna()].copy()
        t["pid"] = t["athlete_id"].astype(str)
        t["pg_key"] = t["gid"] + "|" + t["pid"] + "|" + stat
        t = add_prior_history(t, ["athlete_id", "market"], "value")
        outs.append(t)
    out = pd.concat(outs, ignore_index=True)
    out.to_parquet(path, index=False)
    return out


def build_kalshi_props():
    path = os.path.join(WORK, "kalshi_props.parquet")
    if os.path.exists(path):
        return pd.read_parquet(path)
    fs = "['" + "','".join(glob.glob(QLOG_GLOB)) + "']"
    res = RESULTS_PATH.replace("'", "''")
    con = duckdb.connect()
    q = f"""
    WITH q AS (
      SELECT ticker, series, game_date_pt, game_start_utc, snapshot_ts_utc,
             minutes_to_tip, line, player, yes_bid, yes_ask, no_bid, no_ask, mid,
             ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY snapshot_ts_utc DESC) rn
      FROM read_parquet({fs})
      WHERE series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS')
        AND side='yes' AND pregame=TRUE
    )
    SELECT q.ticker, q.series, q.game_date_pt, q.game_start_utc, q.line, q.player,
           q.yes_bid, q.yes_ask, q.no_bid, q.no_ask, q.mid, q.snapshot_ts_utc,
           strftime(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)),'%Y-%m-%d') AS slate_date,
           r.result, r.status
    FROM q LEFT JOIN read_json_auto('{res}') r ON q.ticker=r.ticker
    WHERE q.rn=1
    """
    d = con.execute(q).fetchdf()
    con.close()
    d = d[d["result"].isin(["yes", "no"])].copy()
    d["y"] = (d["result"] == "yes").astype(float)
    d["mid"] = pd.to_numeric(d["mid"], errors="coerce")
    d["ask"] = pd.to_numeric(d["yes_ask"], errors="coerce")
    d["bid"] = pd.to_numeric(d["yes_bid"], errors="coerce")
    d["spread"] = d["ask"] - d["bid"]
    d = d[d["ask"].notna() & (d["ask"] > 0) & (d["spread"] <= SPREAD_MAX)].copy()
    d["mmdd"] = pd.to_datetime(d["slate_date"], errors="coerce").dt.strftime("%m-%d")
    d = d[~d["mmdd"].isin(BAD_MMDD)].copy()
    smap = {"KXNBAPTS": ("NBA", "player_points"), "KXNBAREB": ("NBA", "player_rebounds"),
            "KXNBAAST": ("NBA", "player_assists"), "KXNBA3PT": ("NBA", "player_threes"),
            "KXNHLPTS": ("NHL", "player_points")}
    d["sport"] = d["series"].map(lambda s: smap[s][0])
    d["market"] = d["series"].map(lambda s: smap[s][1])
    # ticker base (event + player) for ladder grouping
    d["base_ticker"] = d["ticker"].str.rsplit("-", n=1).str[0]
    d["pg_key"] = d["base_ticker"] + "|" + d["sport"]
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    # main line per player-game: rung whose mid is closest to 0.5
    d["_tie"] = (d["mid"] - 0.5).abs()
    d = d.sort_values(["pg_key", "_tie", "line"])
    d["_rank"] = d.groupby("pg_key").cumcount()
    main = d[d["_rank"] == 0][["pg_key", "line"]].rename(columns={"line": "modal_line"})
    d = d.merge(main, on="pg_key", how="left")
    d["FAM_MAIN"] = (np.abs(d["line"] - d["modal_line"]) < 1e-9).astype(int)
    d["FAM_HIGH_ALT"] = (d["line"] > d["modal_line"] + 1e-9).astype(int)
    d["FAM_EXT_ALT"] = ((d["FAM_HIGH_ALT"] == 1) & (d["mid"] <= 0.15)).astype(int)
    d["FAM_LONGSHOT"] = (d["ask"] >= 0.70).astype(int)
    d.to_parquet(path, index=False)
    return d


def build_ncaab_f3_book():
    path = os.path.join(WORK, "ncaab_f3_book.parquet")
    if os.path.exists(path):
        return pd.read_parquet(path)
    fs = os.path.join(ODDS_EVENT_DIR, "sport=ncaab", "kind=close", "*.parquet")
    con = duckdb.connect()
    d = con.execute(f"""
      SELECT event_id, player, market, point, outcome, price, bookmaker, commence_time,
             strftime(timezone('America/New_York', CAST(commence_time AS TIMESTAMPTZ)),'%Y-%m-%d') AS slate_date
      FROM read_parquet('{fs}', union_by_name=true)
      WHERE market IN ('player_points','player_rebounds','player_assists')
        AND outcome IN ('Over','Under')
    """).fetchdf()
    con.close()
    d["line"] = pd.to_numeric(d["point"], errors="coerce")
    d["price"] = pd.to_numeric(d["price"], errors="coerce")
    d = d[d["line"].notna() & (d["line"] > 0) & (d["line"] % 1 != 0)].copy()
    d["dec"] = implied_to_decimal(d["price"])
    d = d[np.isfinite(d["dec"])].copy()
    d["imp"] = 1.0 / d["dec"]
    piv = d.pivot_table(index=["event_id", "player", "market", "line", "bookmaker"],
                        columns="outcome", values="imp", aggfunc="median").reset_index()
    piv = piv.dropna(subset=["Over", "Under"]).copy()
    piv["fair_book"] = piv["Over"] / (piv["Over"] + piv["Under"])
    piv["ask_book"] = piv["Over"]
    g = d.groupby(["event_id", "player", "market", "line"], as_index=False).agg(
        slate_date=("slate_date", "first"), commence_time=("commence_time", "first"))
    agg = piv.groupby(["event_id", "player", "market", "line"], as_index=False).agg(
        nbooks=("bookmaker", "nunique"), fair=("fair_book", "median"),
        ask=("ask_book", "median"))
    g = g.merge(agg, on=["event_id", "player", "market", "line"], how="left")
    g["spread"] = g["ask"] - g["fair"]
    g = g[g["spread"] <= SPREAD_MAX].copy()
    g["_tie"] = (g["fair"] - 0.5).abs()
    g = g.sort_values(["event_id", "player", "market", "nbooks", "_tie"],
                      ascending=[True, True, True, False, True])
    g["_rank"] = g.groupby(["event_id", "player", "market"]).cumcount()
    main = g[g["_rank"] == 0][["event_id", "player", "market", "line"]].rename(
        columns={"line": "modal_line"})
    g = g.merge(main, on=["event_id", "player", "market"], how="left")
    g["FAM_MAIN"] = (np.abs(g["line"] - g["modal_line"]) < 1e-9).astype(int)
    g["FAM_HIGH_ALT"] = (g["line"] > g["modal_line"] + 1e-9).astype(int)
    g["FAM_EXT_ALT"] = ((g["FAM_HIGH_ALT"] == 1) & (g["fair"] <= 0.15)).astype(int)
    g["FAM_LONGSHOT"] = (g["ask"] >= 0.70).astype(int)
    g = g[~g["slate_date"].astype(str).str[5:].isin(BAD_MMDD)].copy()
    g["market_stat"] = g["market"].map({"player_points": "points",
                                        "player_rebounds": "rebounds",
                                        "player_assists": "assists"})
    g["name_key"] = g["player"].map(norm_name)
    g.to_parquet(path, index=False)
    return g


# ---------------------------------------------------------------------------
# Fit and evaluate
# ---------------------------------------------------------------------------
def tail_calibration(sub, p_model):
    p = np.asarray(p_model, float)
    y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
    ok = np.isfinite(p) & np.isfinite(y)
    p, y = p[ok], y[ok]
    if len(p) < 10:
        return {}
    hi = p >= np.quantile(p, 0.80)
    slope = None
    if hi.sum() >= 10 and np.std(p[hi]) > 1e-6:
        slope = float(np.cov(p[hi], y[hi])[0, 1] / np.var(p[hi]))
    return {
        "slope_top20pct": slope,
        "calib_ratio_all": float(y.mean() / max(p.mean(), 1e-6)),
        "calib_ratio_top20pct": float(y[hi].mean() / max(p[hi].mean(), 1e-6)) if hi.any() else None,
        "calib_gap_top20pct": float((p[hi] - y[hi]).mean()) if hi.any() else None,
    }


def eval_cell(sub, p_model, fold, sport, market, model_name, family,
              b1_col="fair", ask_col="ask", date_col="slate_date", min_n=2):
    if len(sub) < min_n:
        return None
    y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
    b1 = pd.to_numeric(sub[b1_col], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(sub[ask_col], errors="coerce").to_numpy(float)
    p = np.asarray(p_model, float)
    ok = np.isfinite(y) & np.isfinite(b1) & np.isfinite(p) & np.isfinite(ask) & (ask > 0)
    if ok.sum() < min_n:
        return None
    y, b1, p, ask = y[ok], b1[ok], p[ok], ask[ok]
    s = sub.iloc[np.where(ok)[0]]
    db = (p - y) ** 2 - (b1 - y) ** 2
    dl = (-(y * np.log(np.clip(p, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1)))
          + (y * np.log(np.clip(b1, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - b1, 1e-6, 1))))
    gid = s["gid"].astype(str).to_numpy() if "gid" in s.columns else s["pg_key"].astype(str).to_numpy()
    date = s[date_col].astype(str).to_numpy()
    bg = boot_mean(db, gid, seed=SEED + 11)
    bd = boot_mean(db, date, seed=SEED + 12)
    lg = boot_mean(dl, gid, seed=SEED + 13)
    ld = boot_mean(dl, date, seed=SEED + 14)
    fee = fee1(ask)
    cap = ask + fee
    roi_all = float(np.sum(y - cap) / max(np.sum(cap), 1e-12))
    profit_all = float(np.sum(y - cap))
    staked_all = float(np.sum(cap))
    sel = p >= cap
    n_sel = int(sel.sum())
    roi_sel, roi_ci, roi_p = None, [None, None], None
    if n_sel >= 2:
        br = boot_ratio((y - cap)[sel], cap[sel], gid[sel], seed=SEED + 21)
        roi_sel, roi_ci, roi_p = br["val"], br["ci95"], br["p_le0"]
    tc = tail_calibration(s, p)
    # empirical skew of unique player-games outcomes
    pg_cols = [c for c in ["gid", "pid", "player", "base_ticker"] if c in s.columns]
    emp_skew = None
    try:
        if "actual" in s.columns:
            u = s.drop_duplicates([c for c in ["gid", "pid"] if c in s.columns])["actual"].astype(float)
        else:
            u = s.drop_duplicates("pg_key")["value"].astype(float)
        u = u[np.isfinite(u)]
        if len(u) >= 20:
            emp_skew = float(skew(u, bias=False))
    except Exception:
        pass
    return {
        "fold": fold, "sport": sport, "market": market, "model": model_name, "family": family,
        "n": int(len(y)), "player_games": int(s["pg_key"].nunique()) if "pg_key" in s.columns else None,
        "games": int(pd.Series(gid).nunique()), "et_dates": int(s[date_col].nunique()),
        "hit_rate": float(y.mean()),
        "mean_b1": float(b1.mean()), "mean_ask": float(np.nanmean(ask)),
        "mean_p_model": float(p.mean()),
        "hit_minus_ask": float(y.mean() - np.nanmean(ask)),
        "mean_taker_fee": float(fee.mean()),
        "roi_post_fee_all": roi_all,
        "profit_all_dollars": profit_all, "staked_all_dollars": staked_all,
        "n_selected": n_sel, "roi_post_fee_selected": roi_sel,
        "roi_selected_ci_gid": roi_ci, "roi_selected_p_gid": roi_p,
        "brier_market": brier(b1, y), "brier_model": brier(p, y),
        "logloss_market": logloss(b1, y), "logloss_model": logloss(p, y),
        "ece_model": ece10(p, y), "ece_market": ece10(b1, y),
        "dBrier": bg["val"], "dBrier_ci_gid": bg["ci95"], "dBrier_ci_date": bd["ci95"],
        "dBrier_p_gid": bg["p"], "dBrier_p_date": bd["p"],
        "dLogLoss": lg["val"], "dLogLoss_ci_gid": lg["ci95"], "dLogLoss_ci_date": ld["ci95"],
        "dLogLoss_p_gid": lg["p"], "dLogLoss_p_date": ld["p"],
        "empirical_skew": emp_skew,
        **tc,
    }


def placebo_cell(sub, p_model, family, b1_col="fair", ask_col="ask", seed=SEED + 99):
    if family == "ALL":
        return None
    base = sub[sub[family] == 0]
    tgt = sub[sub[family] == 1]
    if len(base) < 50 or len(tgt) < 10:
        return None
    p = np.asarray(p_model, float)
    mask_t = sub[family].to_numpy() == 1
    if len(p) != len(sub):
        return None
    tgt_p = p[mask_t]
    base_p = p[~mask_t]
    ask = pd.to_numeric(sub[ask_col], errors="coerce").to_numpy(float)
    bins = np.linspace(0, 1, 21)
    tb = np.clip(np.digitize(ask[mask_t], bins) - 1, 0, 19)
    bb = np.clip(np.digitize(ask[~mask_t], bins) - 1, 0, 19)
    rng = np.random.default_rng(seed)
    picks = []
    for b in np.unique(tb):
        need = int((tb == b).sum())
        pool = np.where(bb == b)[0]
        if len(pool) == 0:
            continue
        picks.append(rng.choice(pool, size=need, replace=True))
    if not picks:
        return None
    idx = np.concatenate(picks)
    pl = base.iloc[idx].reset_index(drop=True)
    pp = base_p[idx]
    y = pd.to_numeric(pl["y"], errors="coerce").to_numpy(float)
    b1 = pd.to_numeric(pl[b1_col], errors="coerce").to_numpy(float)
    ak = pd.to_numeric(pl[ask_col], errors="coerce").to_numpy(float)
    db = (pp - y) ** 2 - (b1 - y) ** 2
    dl = (-(y * np.log(np.clip(pp, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - pp, 1e-6, 1)))
          + (y * np.log(np.clip(b1, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - b1, 1e-6, 1))))
    fee = fee1(ak)
    cap = ak + fee
    return {
        "family": family, "n": int(len(pl)),
        "dBrier_placebo": float(db.mean()), "dLogLoss_placebo": float(dl.mean()),
        "roi_post_fee_all_placebo": float(np.sum(y - cap) / max(np.sum(cap), 1e-12)),
        "hit_rate_placebo": float(y.mean()), "mean_ask_placebo": float(ak.mean()),
    }


def fit_market_curve(panel_sub, model_name, mu_col, line_col="line", b1_col="fair"):
    """Fit a count distribution family to quoted market rung probabilities."""
    if len(panel_sub) < 80:
        return None
    d = panel_sub.dropna(subset=[mu_col, line_col, b1_col]).copy()
    if len(d) > 12000:
        d = d.sample(12000, random_state=SEED)
    mu = np.asarray(d[mu_col], float)
    lines = np.asarray(d[line_col], float)
    tgt = np.asarray(d[b1_col], float)
    tgt = np.clip(tgt, 1e-4, 1 - 1e-4)
    k = np.floor(lines) + 1.0
    if model_name == "M_NB2":
        def loss(th):
            c, alpha = th[0], np.exp(th[1])
            m = np.maximum(c * mu, 1e-4)
            n = 1.0 / alpha
            p = np.clip(nbinom.sf(k - 1.0, n, n / (n + m)), 1e-4, 1 - 1e-4)
            return float(np.mean((logit(p) - logit(tgt)) ** 2))
        r = minimize(loss, np.array([1.0, 0.0]), method="L-BFGS-B", bounds=[(0.5, 1.6), (-5, 2.5)])
        return {"model": "M_NB2", "c": float(r.x[0]), "alpha": float(np.exp(r.x[1])),
                "loss": float(r.fun), "n": int(len(d))}
    if model_name == "M_PLN":
        def loss(th):
            c, sig = th[0], np.exp(th[1])
            m = np.maximum(c * mu, 1e-4)
            lam = m[:, None] * np.exp(sig * _HZ[None, :] - 0.5 * sig * sig)
            p = np.sum(_HW[None, :] * poisson.sf((k - 1.0)[:, None], lam), axis=1)
            p = np.clip(p, 1e-4, 1 - 1e-4)
            return float(np.mean((logit(p) - logit(tgt)) ** 2))
        r = minimize(loss, np.array([1.0, -0.5]), method="L-BFGS-B",
                     bounds=[(0.5, 1.6), (-4, 1.5)])
        return {"model": "M_PLN", "c": float(r.x[0]), "sigma": float(np.exp(r.x[1])),
                "loss": float(r.fun), "n": int(len(d))}
    if model_name == "M_SKEWT":
        def loss(th):
            c, a, b, ls = th
            m = np.maximum(c * mu, 1e-4)
            s = np.sqrt(m + 0.5)
            x = (k - 0.5 - m) / s
            p = jf_skew_t.sf(x, a, b, loc=0.0, scale=np.exp(ls))
            p = np.clip(p, 1e-4, 1 - 1e-4)
            return float(np.mean((logit(p) - logit(tgt)) ** 2))
        r = minimize(loss, np.array([1.0, 1.5, 1.5, 0.0]), method="L-BFGS-B",
                     bounds=[(0.5, 1.6), (-4, 4), (0.2, 6), (-2, 2)], options={"maxiter": 60})
        return {"model": "M_SKEWT", "c": float(r.x[0]), "a": float(r.x[1]), "b": float(r.x[2]),
                "scale": float(np.exp(r.x[3])), "loss": float(r.fun), "n": int(len(d))}
    return None


def implied_skew_from_params(model_name, params, mu_ref):
    rng = np.random.default_rng(SEED + 77)
    if model_name == "M_NB2":
        m = max(params["c"] * mu_ref, 1e-4)
        n = 1.0 / max(params["alpha"], 1e-4)
        p = n / (n + m)
        x = nbinom.rvs(n, p, size=20000, random_state=rng)
    elif model_name == "M_PLN":
        m = max(params["c"] * mu_ref, 1e-4)
        sig = params["sigma"]
        lam = m * np.exp(sig * rng.standard_normal(20000) - 0.5 * sig * sig)
        x = poisson.rvs(np.maximum(lam, 1e-6), random_state=rng)
    else:
        m = max(params["c"] * mu_ref, 1e-4)
        s = np.sqrt(m + 0.5)
        x = jf_skew_t.rvs(params["a"], params["b"], loc=0.0, scale=params["scale"],
                          size=20000, random_state=rng)
        x = m + s * x
    return float(skew(x, bias=False))


def monotonicity_audit(panel, p_model=None, pg_col="pg_key", line_col="line", fair_col="fair"):
    """Count ladder rungs and monotonicity breaks (higher line must not have higher P)."""
    if len(panel) == 0:
        return {}
    d = panel[[pg_col, line_col, fair_col]].copy()
    d["_fair"] = pd.to_numeric(d[fair_col], errors="coerce")
    if p_model is not None:
        d["_p"] = np.asarray(p_model, float)
    d = d.sort_values([pg_col, line_col])
    groups = d.groupby(pg_col, sort=False)
    multi = groups.size()
    multi_g = multi[multi >= 2].index
    breaks_mkt = 0
    breaks_model = 0
    n_g = 0
    for pg, g in groups:
        if len(g) < 2:
            continue
        n_g += 1
        f = g["_fair"].to_numpy(float)
        if np.any(np.diff(f) > 1e-6):
            breaks_mkt += 1
        if p_model is not None:
            p = g["_p"].to_numpy(float)
            if np.any(np.diff(p) > 1e-6):
                breaks_model += 1
    return {
        "ladders": int(n_g), "ladders_multi_rung": int(len(multi_g)),
        "market_break_ladders": int(breaks_mkt),
        "market_break_rate": float(breaks_mkt / n_g) if n_g else None,
        "model_break_ladders_raw": int(breaks_model) if p_model is not None else None,
        "model_break_rate_raw": float(breaks_model / n_g) if (p_model is not None and n_g) else None,
    }


def feature_tests(panel, tr_seasons, te_season, fold, sport, market, family,
                  cand_cols=("cand_tail_excess", "cand_count_fano"), eval_col="fair"):
    """Walk-forward logistic test: does candidate improve OOS Brier/log-loss over market logit?"""
    out = []
    d = panel[panel["y"].notna() & panel[eval_col].notna()].copy()
    if family != "ALL":
        d = d[d[family] == 1].copy()
    tr = d[d["season"].isin(tr_seasons)].copy()
    te = d[d["season"] == te_season].copy()
    if len(tr) < 100 or len(te) < 50:
        return out
    ytr = tr["y"].to_numpy(float)
    yte = te["y"].to_numpy(float)
    b_tr = logit(tr[eval_col].to_numpy(float))
    b_te = logit(te[eval_col].to_numpy(float))
    for cand in cand_cols:
        if cand not in tr.columns or cand not in te.columns:
            continue
        ctr = pd.to_numeric(tr[cand], errors="coerce").to_numpy(float)
        cte = pd.to_numeric(te[cand], errors="coerce").to_numpy(float)
        ok_tr = np.isfinite(ctr) & np.isfinite(b_tr)
        ok_te = np.isfinite(cte) & np.isfinite(b_te)
        if ok_tr.sum() < 100 or ok_te.sum() < 50:
            continue
        mus, sds = float(np.mean(ctr[ok_tr])), float(np.std(ctr[ok_tr]))
        if sds < 1e-8:
            continue
        Xtr0 = b_tr[ok_tr][:, None]
        Xtr1 = np.column_stack([b_tr[ok_tr], (ctr[ok_tr] - mus) / sds])
        Xte0 = b_te[ok_te][:, None]
        Xte1 = np.column_stack([b_te[ok_te], (cte[ok_te] - mus) / sds])
        try:
            m0 = LogisticRegression(C=100.0, max_iter=400, solver="lbfgs")
            m0.fit(Xtr0, ytr[ok_tr])
            p0 = m0.predict_proba(Xte0)[:, 1]
            m1 = LogisticRegression(C=100.0, max_iter=400, solver="lbfgs")
            m1.fit(Xtr1, ytr[ok_tr])
            p1 = m1.predict_proba(Xte1)[:, 1]
        except Exception:
            continue
        db = (p1 - yte[ok_te]) ** 2 - (p0 - yte[ok_te]) ** 2
        dl = (-(yte[ok_te] * np.log(np.clip(p1, 1e-6, 1)) + (1 - yte[ok_te]) * np.log(np.clip(1 - p1, 1e-6, 1)))
              + (yte[ok_te] * np.log(np.clip(p0, 1e-6, 1)) + (1 - yte[ok_te]) * np.log(np.clip(1 - p0, 1e-6, 1))))
        gid = te.iloc[np.where(ok_te)[0]]["gid"].astype(str).to_numpy()
        bt = boot_mean(db, gid, seed=SEED + 61)
        out.append({
            "fold": fold, "sport": sport, "market": market, "family": family,
            "candidate": cand, "n_train": int(ok_tr.sum()), "n_test": int(ok_te.sum()),
            "coef_market": float(m1.coef_[0, 0]), "coef_candidate": float(m1.coef_[0, 1]),
            "dBrier_oos": float(db.mean()), "dLogLoss_oos": float(dl.mean()),
            "dBrier_ci_gid": bt["ci95"], "dBrier_p_gid": bt["p"],
            "brier_base": brier(p0, yte[ok_te]), "brier_cand": brier(p1, yte[ok_te]),
        })
    return out


def main():
    os.makedirs(WORK, exist_ok=True)
    res = {"study": "FBQ-834", "generated_utc": datetime.now(timezone.utc).isoformat()}
    log("building panels")
    nfl = build_nfl_panel()
    log(f"NFL ladder panel rows={len(nfl)} pg={nfl['pg_key'].nunique()} seasons={nfl['season'].value_counts().to_dict()}")
    nba = build_nba_ladder()
    log(f"NBA ladder panel rows={len(nba)} pg={nba['pg_key'].nunique()} seasons={nba['season'].value_counts().to_dict()}")
    nhl = build_nhl_ladder()
    log(f"NHL ladder panel rows={len(nhl)} pg={nhl['pg_key'].nunique()} seasons={nhl['season'].value_counts().to_dict()}")
    kal = build_kalshi_props()
    log(f"Kalshi props rows={len(kal)} settled={int(kal['y'].notna().sum())} series={kal['series'].value_counts().to_dict()}")
    ncaab = build_ncaab_panel()
    log(f"NCAAB panel rows={len(ncaab)} seasons={ncaab['season_label'].value_counts().to_dict()}")
    ncaab_book = build_ncaab_f3_book()
    log(f"NCAAB Dec2026 book rows={len(ncaab_book)}")

    # coverage and guardrails
    cov = {
        "NFL_book_ladder": {
            "rows": int(len(nfl)), "player_games": int(nfl["pg_key"].nunique()),
            "games": int(nfl["gid"].nunique()), "et_dates": int(nfl["slate_date"].nunique()),
            "by_market": nfl["market"].value_counts().to_dict(),
            "rung_families": {f: int(nfl[f].sum()) for f in FAMILIES if f != "ALL"},
            "mean_ask": float(nfl["ask"].mean()), "mean_b1": float(nfl["fair"].mean()),
            "mean_spread": float(nfl["spread"].mean()),
            "translated_main_fair_used": 0,
        },
        "NBA_book_ladder": {
            "rows": int(len(nba)), "player_games": int(nba["pg_key"].nunique()),
            "games": int(nba["gid"].nunique()), "et_dates": int(nba["slate_date"].nunique()),
            "by_market": nba["market"].value_counts().to_dict(),
            "rung_families": {f: int(nba[f].sum()) for f in FAMILIES if f != "ALL"},
            "mean_ask": float(nba["ask"].mean()), "mean_b1": float(nba["fair"].mean()),
            "mean_spread": float(nba["spread"].mean()),
            "et_date_match_rate": float(nba["date_match"].mean()),
            "prior_mu_coverage": float(nba["prior_mu"].notna().mean()),
            "translated_main_fair_used": 0,
        },
        "NHL_book_ladder": {
            "rows": int(len(nhl)), "player_games": int(nhl["pg_key"].nunique()),
            "games": int(nhl["gid"].nunique()), "et_dates": int(nhl["slate_date"].nunique()),
            "by_market": nhl["market"].value_counts().to_dict(),
            "rung_families": {f: int(nhl[f].sum()) for f in FAMILIES if f != "ALL"},
            "mean_ask": float(nhl["ask"].mean()), "mean_b1": float(nhl["fair"].mean()),
            "mean_spread": float(nhl["spread"].mean()),
            "et_date_match_rate": float(nhl["date_match"].mean()),
            "translated_main_fair_used": 0,
        },
        "Kalshi_props_Dec2026": {
            "rows": int(len(kal)), "player_games": int(kal["pg_key"].nunique()),
            "by_series": kal["series"].value_counts().to_dict(),
            "settled_et_dates_by_series": {
                str(s): int(kal[kal["series"] == s]["slate_date"].nunique())
                for s in kal["series"].unique()},
            "mean_ask": float(kal["ask"].mean()), "mean_mid": float(kal["mid"].mean()),
            "mean_spread": float(kal["spread"].mean()),
        },
        "NCAAB_outcomes": {
            "rows": int(len(ncaab)), "seasons": ncaab["season_label"].value_counts().to_dict(),
            "players": int(ncaab["athlete_id"].nunique()),
        },
        "NCAAB_Dec2026_book_props": {
            "rows": int(len(ncaab_book)), "events": int(ncaab_book["event_id"].nunique()),
            "et_dates": int(ncaab_book["slate_date"].nunique()),
            "by_market": ncaab_book["market"].value_counts().to_dict(),
        },
        "splits": {
            "F1": {"train": ["2023-24"], "test": "2024-25"},
            "F2": {"train": ["2023-24", "2024-25"], "test": "2025-26"},
            "F3": {"train": ["2023-24", "2024-25", "2025-26"], "test": "2026-27 YTD frozen fit"},
            "nov28_29_excluded": True,
        },
    }
    res["coverage"] = clean_json(cov)

    # monotonicity overview
    res["monotonicity"] = {
        "NFL_book_raw_market": monotonicity_audit(nfl[nfl["season"].isin(["2023-24", "2024-25", "2025-26"])]),
        "NBA_book_raw_market": monotonicity_audit(nba[nba["season"].isin(["2023-24", "2024-25", "2025-26"])]),
        "NHL_book_raw_market": monotonicity_audit(nhl[nhl["season"].isin(["2023-24", "2024-25", "2025-26"])]),
        "Kalshi_raw_market": monotonicity_audit(kal, fair_col="mid"),
    }

    cells = []
    formal = []
    placebos = []
    market_curves = []
    features = []
    pred_rows = []
    nfl_mix_params = {}
    frozen_models = {}

    # ------------------------------------------------------------------
    # NFL walk-forward F1/F2
    # ------------------------------------------------------------------
    log("NFL folds")
    nfl_folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    for fold, tr_s, te_s in nfl_folds:
        for market in ["player_rush_yds", "player_reception_yds"]:
            tr = nfl[nfl["season"].isin(tr_s) & (nfl["market"] == market)].copy()
            te = nfl[nfl["season"] == te_s].copy() if False else nfl[(nfl["season"] == te_s) & (nfl["market"] == market)].copy()
            if len(tr) < 20 or len(te) < 20:
                continue
            mix = fit_gain_mixture([int(s.split("-")[0]) for s in tr_s], market)
            nfl_mix_params[f"{fold}|{market}"] = mix
            # expected yards for market curve
            gain_mean = (1 - mix["w_chunk"]) * mix["mu_body"] + mix["w_chunk"] * mix["mu_chunk"]
            tr["exp_yards"] = tr["lam"] * gain_mean
            te["exp_yards"] = te["lam"] * gain_mean
            p_te = cpmix_predict(mix, te["lam"].to_numpy(float), te["line"].to_numpy(float))
            p_te = enforce_monotone(te, p_te, pg_col="pg_key", line_col="line")
            p_tr = cpmix_predict(mix, tr["lam"].to_numpy(float), tr["line"].to_numpy(float))
            tr["_p_cpmix"] = p_tr
            te["_p_cpmix"] = p_te
            log(f"NFL {fold} {market}: train={len(tr)} test={len(te)} mix={mix}")
            for fam in FAMILIES:
                sub = te if fam == "ALL" else te[te[fam] == 1]
                if len(sub) < 2:
                    continue
                idx = te.index.get_indexer(sub.index)
                rec = eval_cell(sub, p_te[idx], fold, "NFL", market, "M_CPMIX", fam)
                if rec:
                    cells.append(rec)
                    formal.append({"fold": fold, "sport": "NFL", "market": market,
                                   "model": "M_CPMIX", "family": fam, "metric": "dBrier",
                                   "val": rec["dBrier"], "ci_lo": rec["dBrier_ci_gid"][0],
                                   "p": rec["dBrier_p_gid"]})
                    formal.append({"fold": fold, "sport": "NFL", "market": market,
                                   "model": "M_CPMIX", "family": fam, "metric": "dLogLoss",
                                   "val": rec["dLogLoss"], "ci_lo": rec["dLogLoss_ci_gid"][0],
                                   "p": rec["dLogLoss_p_gid"]})
                    if rec["n_selected"] >= 50:
                        formal.append({"fold": fold, "sport": "NFL", "market": market,
                                       "model": "M_CPMIX", "family": fam, "metric": "ROI_sel",
                                       "val": rec["roi_post_fee_selected"],
                                       "ci_lo": rec["roi_selected_ci_gid"][0],
                                       "p": rec["roi_selected_p_gid"]})
                    if fam in ("FAM_HIGH_ALT", "FAM_EXT_ALT"):
                        pl = placebo_cell(sub.reset_index(drop=True),
                                          p_te[idx], fam)
                        if pl:
                            placebos.append(dict(pl, fold=fold, sport="NFL", market=market,
                                                 model="M_CPMIX"))
            # market-implied family fit on rungs
            for fm in ["M_NB2", "M_PLN", "M_SKEWT"]:
                mc = fit_market_curve(tr, fm, mu_col="exp_yards", b1_col="fair")
                if mc:
                    mu_ref = float(np.nanmedian(te["exp_yards"]))
                    mc.update({"fold": fold, "sport": "NFL", "market": market,
                               "implied_skew": implied_skew_from_params(fm, mc, mu_ref)})
                    market_curves.append(mc)
            # feature tests (PBP candidates)
            features += feature_tests(nfl, tr_s, te_s, fold, "NFL", market, "ALL")
            features += feature_tests(nfl, tr_s, te_s, fold, "NFL", market, "FAM_HIGH_ALT")
            # pred rows
            pr = te[["slate_date", "gid", "pg_key", "player", "line", "fair", "ask", "y",
                     "FAM_MAIN", "FAM_HIGH_ALT", "FAM_EXT_ALT", "FAM_LONGSHOT"]].copy()
            pr["sport"] = "NFL"; pr["market"] = market; pr["fold"] = fold
            pr["p_model"] = p_te; pr["p_market"] = pr["fair"]; pr["p_b1"] = pr["fair"]
            pr["kalshi_mid"] = np.nan; pr["outcome"] = pr["y"]; pr["date"] = pr["slate_date"]
            pred_rows.append(pr)
    res["nfl_mixture_params"] = clean_json(nfl_mix_params)

    # ------------------------------------------------------------------
    # NBA / NHL count models walk-forward F1/F2 + F3 frozen fit
    # ------------------------------------------------------------------
    for sport, panel in [("NBA", nba), ("NHL", nhl)]:
        markets = sorted(panel["market"].unique())
        folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26"),
                 ("F3", ["2023-24", "2024-25", "2025-26"], "2026-27")]
        for market in markets:
            pm = panel[panel["market"] == market].copy()
            for fold, tr_s, te_s in folds:
                tr_all = pm[pm["season"].isin(tr_s)].copy()
                tr_pg = tr_all.drop_duplicates("pg_key")[["pg_key", "prior_mu", "actual", "cand_tail_excess", "cand_count_fano"]].copy()
                tr_pg = tr_pg[tr_pg["prior_mu"].notna() & (tr_pg["prior_mu"] > 0) & tr_pg["actual"].notna()]
                if len(tr_pg) < 100:
                    continue
                models = fit_count_models(tr_pg["actual"].to_numpy(float), tr_pg["prior_mu"].to_numpy(float))
                if fold == "F3":
                    frozen_models[(sport, market)] = models
                te = pm[pm["season"] == te_s].copy()
                if len(te) < 10:
                    continue
                # fill missing prior_mu (for non-NHL) using train median
                med_mu = float(np.nanmedian(tr_pg["prior_mu"]))
                te["prior_mu"] = te["prior_mu"].fillna(med_mu)
                mu_te = te["prior_mu"].to_numpy(float)
                preds = predict_count_models(models, mu_te, te["line"].to_numpy(float))
                for mname in preds:
                    preds[mname] = enforce_monotone(te, preds[mname], pg_col="pg_key", line_col="line")
                log(f"{sport} {fold} {market}: train_pg={len(tr_pg)} test={len(te)} models={models}")
                for mname, pp in preds.items():
                    for fam in FAMILIES:
                        sub = te if fam == "ALL" else te[te[fam] == 1]
                        if len(sub) < 2:
                            continue
                        idx = te.index.get_indexer(sub.index)
                        rec = eval_cell(sub, pp[idx], fold, sport, market, mname, fam)
                        if rec:
                            cells.append(rec)
                            formal.append({"fold": fold, "sport": sport, "market": market,
                                           "model": mname, "family": fam, "metric": "dBrier",
                                           "val": rec["dBrier"], "ci_lo": rec["dBrier_ci_gid"][0],
                                           "p": rec["dBrier_p_gid"]})
                            formal.append({"fold": fold, "sport": sport, "market": market,
                                           "model": mname, "family": fam, "metric": "dLogLoss",
                                           "val": rec["dLogLoss"], "ci_lo": rec["dLogLoss_ci_gid"][0],
                                           "p": rec["dLogLoss_p_gid"]})
                            if rec["n_selected"] >= 50:
                                formal.append({"fold": fold, "sport": sport, "market": market,
                                               "model": mname, "family": fam, "metric": "ROI_sel",
                                               "val": rec["roi_post_fee_selected"],
                                               "ci_lo": rec["roi_selected_ci_gid"][0],
                                               "p": rec["roi_selected_p_gid"]})
                            if fam in ("FAM_HIGH_ALT", "FAM_EXT_ALT"):
                                pl = placebo_cell(sub.reset_index(drop=True), pp[idx], fam)
                                if pl:
                                    placebos.append(dict(pl, fold=fold, sport=sport,
                                                         market=market, model=mname))
                # market curve fits on train rungs (dedupe player-game line rows)
                for fm in ["M_NB2", "M_PLN", "M_SKEWT"]:
                    mc = fit_market_curve(tr_all, fm, mu_col="prior_mu", b1_col="fair")
                    if mc:
                        mu_ref = float(np.nanmedian(te["prior_mu"])) if len(te) else float(np.nanmedian(tr_pg["prior_mu"]))
                        mc.update({"fold": fold, "sport": sport, "market": market,
                                   "implied_skew": implied_skew_from_params(fm, mc, mu_ref)})
                        market_curves.append(mc)
                # feature tests
                for fml in ("ALL", "FAM_HIGH_ALT"):
                    features += feature_tests(pm, tr_s, te_s, fold, sport, market, fml)
                # pred rows for primary model (NB2) or ensemble? use best primary = M_NB2
                pr = te[["slate_date", "gid", "pg_key", "player", "line", "fair", "ask", "y",
                         "FAM_MAIN", "FAM_HIGH_ALT", "FAM_EXT_ALT", "FAM_LONGSHOT"]].copy()
                pr["sport"] = sport; pr["market"] = market; pr["fold"] = fold
                pr["p_model"] = preds["M_NB2"]; pr["p_market"] = pr["fair"]; pr["p_b1"] = pr["fair"]
                pr["kalshi_mid"] = np.nan; pr["outcome"] = pr["y"]; pr["date"] = pr["slate_date"]
                pred_rows.append(pr)

    # ------------------------------------------------------------------
    # F3 Kalshi prop ladders (Dec 2026)
    # ------------------------------------------------------------------
    log("Kalshi F3 evaluation")
    # prior-season player means and last-20 feature state from 2025-26 main histories
    prior_mu_map = {}
    # NBA 2025-26 player means from fs_nba_base
    b = pd.read_parquet(NBA_BASE, columns=["gid", "pid", "player", "date_et", "season", "market", "actual"])
    b = b[b["season"] == "2025-26"].copy()
    b["date_key"] = pd.to_datetime(b["date_et"], errors="coerce")
    b["gid"] = b["gid"].astype(str)
    b["player"] = b["player"].astype(str)
    b["val"] = pd.to_numeric(b["actual"], errors="coerce")
    b = b[b["val"].notna()].copy()
    bh = add_prior_history(b, ["player", "market"], "val")
    for (pl, mk), g in bh.groupby(["player", "market"], sort=False):
        g = g.sort_values(["date_key", "gid"])
        k = (norm_name(pl), mk)
        last = g.iloc[-1]
        prior_mu_map[("NBA",) + k] = {
            "mu": float(g["val"].mean()),
            "cand_tail_excess": float(last["cand_tail_excess"]) if pd.notna(last["cand_tail_excess"]) else np.nan,
            "cand_count_fano": float(last["cand_count_fano"]) if pd.notna(last["cand_count_fano"]) else np.nan,
        }
    # NHL 2025-26 player means from contracts main rows
    hc = pd.read_parquet(NHL_CONTRACTS, columns=["pid", "player", "date", "season", "market", "actual"])
    hc = hc[(hc["season"] == "2025-26") & hc["actual"].notna()].copy()
    hc["date_key"] = pd.to_datetime(hc["date"], errors="coerce")
    hc["gid"] = hc["pid"].astype(str)
    hc["val"] = pd.to_numeric(hc["actual"], errors="coerce")
    hc = hc[hc["val"].notna()].copy()
    hh = add_prior_history(hc, ["player", "market"], "val")
    for (pl, mk), g in hh.groupby(["player", "market"], sort=False):
        g = g.sort_values(["date_key", "gid"])
        last = g.iloc[-1]
        prior_mu_map[("NHL", norm_name(pl), mk)] = {
            "mu": float(g["val"].mean()),
            "cand_tail_excess": float(last["cand_tail_excess"]) if pd.notna(last["cand_tail_excess"]) else np.nan,
            "cand_count_fano": float(last["cand_count_fano"]) if pd.notna(last["cand_count_fano"]) else np.nan,
        }
    kal["name_key"] = kal["player"].map(norm_name)
    kal["prior_mu"] = [prior_mu_map.get((sp, nk, mk), {}).get("mu", np.nan)
                       for sp, nk, mk in zip(kal["sport"], kal["name_key"], kal["market"])]
    kal["cand_tail_excess"] = [prior_mu_map.get((sp, nk, mk), {}).get("cand_tail_excess", np.nan)
                               for sp, nk, mk in zip(kal["sport"], kal["name_key"], kal["market"])]
    kal["cand_count_fano"] = [prior_mu_map.get((sp, nk, mk), {}).get("cand_count_fano", np.nan)
                              for sp, nk, mk in zip(kal["sport"], kal["name_key"], kal["market"])]
    res["coverage"]["Kalshi_props_Dec2026"]["model_prior_mu_match"] = {
        f"{sp}|{mk}": {
            "rows": int(len(g)),
            "matched_rows": int(g["prior_mu"].notna().sum()),
            "matched_pg": int(g[g["prior_mu"].notna()]["pg_key"].nunique()),
        }
        for (sp, mk), g in kal.groupby(["sport", "market"])
    }
    kalshi_gate = {}
    for (sport, market), g in kal.groupby(["sport", "market"]):
        g = g.copy()
        models = frozen_models.get((sport, market))
        dates = int(g["slate_date"].nunique())
        kalshi_gate[f"{sport}|{market}"] = {
            "settled_rows": int(len(g)), "settled_et_dates": dates,
            "gate_15plus_et_dates": bool(dates >= 15),
            "gate_status": "EVALUABLE" if dates >= 15 else "INCONCLUSIVE (<15 ET dates)",
        }
        if models is None:
            continue
        gm = g[g["prior_mu"].notna()].copy()
        if len(gm) < 10:
            continue
        preds = predict_count_models(models, gm["prior_mu"].to_numpy(float),
                                     gm["line"].to_numpy(float))
        for mname in preds:
            preds[mname] = enforce_monotone(gm, preds[mname], pg_col="pg_key", line_col="line")
        for mname, pp in preds.items():
            for fam in FAMILIES:
                sub = gm if fam == "ALL" else gm[gm[fam] == 1]
                if len(sub) < 2:
                    continue
                idx = gm.index.get_indexer(sub.index)
                rec = eval_cell(sub, pp[idx], "F3_KALSHI", sport, market, mname, fam,
                                b1_col="mid", ask_col="ask")
                if rec:
                    rec["kalshi_gate"] = "EVALUABLE" if dates >= 15 else "INCONCLUSIVE (<15 ET dates)"
                    cells.append(rec)
                    formal.append({"fold": "F3_KALSHI", "sport": sport, "market": market,
                                   "model": mname, "family": fam, "metric": "dBrier",
                                   "val": rec["dBrier"], "ci_lo": rec["dBrier_ci_gid"][0],
                                   "p": rec["dBrier_p_gid"]})
                    formal.append({"fold": "F3_KALSHI", "sport": sport, "market": market,
                                   "model": mname, "family": fam, "metric": "dLogLoss",
                                   "val": rec["dLogLoss"], "ci_lo": rec["dLogLoss_ci_gid"][0],
                                   "p": rec["dLogLoss_p_gid"]})
                    if rec["n_selected"] >= 50:
                        formal.append({"fold": "F3_KALSHI", "sport": sport, "market": market,
                                       "model": mname, "family": fam, "metric": "ROI_sel",
                                       "val": rec["roi_post_fee_selected"],
                                       "ci_lo": rec["roi_selected_ci_gid"][0],
                                       "p": rec["roi_selected_p_gid"]})
        # market curve fit on Kalshi ladder mid
        for fm in ["M_NB2", "M_PLN", "M_SKEWT"]:
            mc = fit_market_curve(gm, fm, mu_col="prior_mu", b1_col="mid")
            if mc:
                mu_ref = float(np.nanmedian(gm["prior_mu"]))
                mc.update({"fold": "F3_KALSHI", "sport": sport, "market": market,
                           "implied_skew": implied_skew_from_params(fm, mc, mu_ref)})
                market_curves.append(mc)
        # pred rows (Kalshi)
        pr = gm[["slate_date", "base_ticker", "pg_key", "player", "line", "mid", "ask", "y",
                 "FAM_MAIN", "FAM_HIGH_ALT", "FAM_EXT_ALT", "FAM_LONGSHOT"]].copy()
        pr["sport"] = sport; pr["market"] = market; pr["fold"] = "F3_KALSHI"
        pr["gid"] = pr["base_ticker"]
        pr["p_model"] = preds["M_NB2"]; pr["p_market"] = pr["mid"]; pr["p_b1"] = pr["mid"]
        pr["kalshi_mid"] = pr["mid"]; pr["outcome"] = pr["y"]; pr["date"] = pr["slate_date"]
        pred_rows.append(pr)
        # Kalshi monotonicity audit
        res["monotonicity"][f"Kalshi_{sport}_{market}_raw_market"] = monotonicity_audit(
            gm, p_model=preds["M_NB2"], fair_col="mid")
    res["kalshi_gate"] = kalshi_gate

    # ------------------------------------------------------------------
    # NCAAB outcome-distribution calibration (F1/F2 synthetic rungs, no historical prices)
    # ------------------------------------------------------------------
    log("NCAAB distribution calibration")
    ncaab_cal = []
    ncaab_frozen = {}
    for stat in ["points", "rebounds", "assists"]:
        pm = ncaab[ncaab["market"] == stat].copy()
        for fold, tr_s, te_s in [("F1", ["2023-24"], "2024-25"),
                                 ("F2", ["2023-24", "2024-25"], "2025-26"),
                                 ("F3", ["2023-24", "2024-25", "2025-26"], "2026-27")]:
            tr = pm[pm["season_label"].isin(tr_s)].dropna(subset=["prior_mean", "prior_n"])
            tr = tr[(tr["prior_mean"] > 0) & (tr["prior_n"] >= 3)]
            if len(tr) > 60000:
                tr = tr.sample(60000, random_state=SEED)
            if len(tr) < 100:
                continue
            models = fit_count_models(tr["value"].to_numpy(float), tr["prior_mean"].to_numpy(float))
            if fold == "F3":
                ncaab_frozen[stat] = models
            te = pm[(pm["season_label"] == te_s) & (pm["prior_n"] >= 3) & (pm["prior_sd"] > 0)].copy()
            if len(te) < 100:
                continue
            if len(te) > 15000:
                te = te.sample(15000, random_state=SEED + 5)
            mu = te["prior_mean"].to_numpy(float)
            sd = te["prior_sd"].to_numpy(float)
            val = te["value"].to_numpy(float)
            rungs = {
                "SYN_MAIN": (np.floor(mu) + 0.5, mu),
                "SYN_HIGH": (np.floor(mu + sd) + 0.5, mu + sd),
                "SYN_EXT": (np.floor(mu + 2 * sd) + 0.5, mu + 2 * sd),
            }
            for rname, (line_arr, mu_arr) in rungs.items():
                preds = predict_count_models(models, mu_arr, line_arr)
                y = (val > line_arr).astype(float)
                for mname, pp in preds.items():
                    ncaab_cal.append({
                        "fold": fold, "stat": stat, "rung": rname, "model": mname,
                        "n": int(len(y)), "hit_rate": float(y.mean()),
                        "mean_p_model": float(np.mean(pp)),
                        "brier_model": brier(pp, y), "logloss_model": logloss(pp, y),
                        "calib_ratio": float(y.mean() / max(np.mean(pp), 1e-6)),
                        "brier_skill_vs_base": None,
                    })
            # empirical skew on full test season
            ncaab_cal.append({
                "fold": fold, "stat": stat, "rung": "EMPIRICAL_SKEW",
                "model": "OUTCOME", "n": int(len(val)),
                "empirical_skew": float(skew(val, bias=False)) if len(val) > 20 else None,
                "empirical_mean": float(np.mean(val)), "empirical_sd": float(np.std(val)),
            })
    res["ncaab_outcome_calibration"] = clean_json(ncaab_cal)
    # attach GPD tail params for NCAAB
    res["ncaab_gpd_params"] = clean_json({
        stat: {k: (v if k != "train_sorted" else None) for k, v in mods["M_GPD"].items()}
        for stat, mods in ncaab_frozen.items()
    })

    # NCAAB F3 Dec 2026 book player props (secondary forward check; book only, 9 ET dates)
    log("NCAAB Dec2026 book check")
    box = ncaab[ncaab["season_label"] == "2026-27"][[
        "gid", "slate_date", "name_key", "market", "value", "prior_mean", "prior_sd",
        "prior_n", "cand_tail_excess", "cand_count_fano", "athlete_id"
    ]].rename(columns={"gid": "game_key"})
    box_map = box.drop_duplicates(["slate_date", "name_key", "market"])
    nb = ncaab_book.copy()
    nb = nb.merge(box_map, left_on=["slate_date", "name_key", "market_stat"],
                  right_on=["slate_date", "name_key", "market"], how="left",
                  suffixes=("", "_box"))
    nb["actual"] = nb["value"]
    nb["y"] = np.where(nb["actual"].notna(), (nb["actual"] > nb["line"]).astype(float), np.nan)
    nb["pg_key"] = nb["event_id"].astype(str) + "|" + nb["name_key"] + "|" + nb["market"]
    nb["gid"] = nb["event_id"].astype(str)
    nb["pid"] = nb["athlete_id"].astype(str)
    nb["player"] = nb["player"]
    nb["cand_tail_excess"] = nb["cand_tail_excess_box"] if "cand_tail_excess_box" in nb.columns else nb.get("cand_tail_excess")
    nb = nb[nb["y"].notna() & (nb["prior_mean"] > 0)].copy()
    res["coverage"]["NCAAB_Dec2026_book_props"]["matched_rows"] = int(len(nb))
    res["coverage"]["NCAAB_Dec2026_book_props"]["matched_dates"] = int(nb["slate_date"].nunique()) if len(nb) else 0
    res["coverage"]["NCAAB_Dec2026_book_props"]["prior_mu_coverage"] = 1.0 if len(nb) else 0.0
    if len(nb) >= 20:
        for stat in ["points", "rebounds", "assists"]:
            gs = nb[nb["market_stat"] == stat].copy()
            models = ncaab_frozen.get(stat)
            if models is None or len(gs) < 10:
                continue
            preds = predict_count_models(models, gs["prior_mean"].to_numpy(float),
                                         gs["line"].to_numpy(float))
            for mname in preds:
                preds[mname] = enforce_monotone(gs, preds[mname], pg_col="pg_key", line_col="line")
            for mname, pp in preds.items():
                for fam in FAMILIES:
                    sub = gs if fam == "ALL" else gs[gs[fam] == 1]
                    if len(sub) < 2:
                        continue
                    idx = gs.index.get_indexer(sub.index)
                    rec = eval_cell(sub, pp[idx], "F3_BOOK", "NCAAB", stat, mname, fam,
                                    b1_col="fair", ask_col="ask")
                    if rec:
                        rec["kalshi_gate"] = "INCONCLUSIVE (no Kalshi NCAAB player props)"
                        cells.append(rec)
                        formal.append({"fold": "F3_BOOK", "sport": "NCAAB", "market": stat,
                                       "model": mname, "family": fam, "metric": "dBrier",
                                       "val": rec["dBrier"], "ci_lo": rec["dBrier_ci_gid"][0],
                                       "p": rec["dBrier_p_gid"]})
            pr = gs[["slate_date", "gid", "pg_key", "player", "line", "fair", "ask", "y",
                     "FAM_MAIN", "FAM_HIGH_ALT", "FAM_EXT_ALT", "FAM_LONGSHOT"]].copy()
            pr["sport"] = "NCAAB"; pr["market"] = stat; pr["fold"] = "F3_BOOK"
            pr["p_model"] = preds["M_NB2"]; pr["p_market"] = pr["fair"]; pr["p_b1"] = pr["fair"]
            pr["kalshi_mid"] = np.nan; pr["outcome"] = pr["y"]; pr["date"] = pr["slate_date"]
            pred_rows.append(pr)

    # ------------------------------------------------------------------
    # Rung-family right-tail accounting (pooled market/realized summary)
    # ------------------------------------------------------------------
    log("rung accounting / multiplicity")
    rung_accounting = []
    panels_for_acct = [
        ("NFL", "F1", nfl[nfl["season"] == "2024-25"]),
        ("NFL", "F2", nfl[nfl["season"] == "2025-26"]),
        ("NBA", "F1", nba[nba["season"] == "2024-25"]),
        ("NBA", "F2", nba[nba["season"] == "2025-26"]),
        ("NHL", "F1", nhl[nhl["season"] == "2024-25"]),
        ("NHL", "F2", nhl[nhl["season"] == "2025-26"]),
        ("NHL", "F3_BOOK", nhl[nhl["season"] == "2026-27"]),
        ("NBA", "F3_KALSHI", kal[kal["sport"] == "NBA"]),
        ("NHL", "F3_KALSHI", kal[kal["sport"] == "NHL"]),
        ("NCAAB", "F3_BOOK", nb if len(nb) else nb),
    ]
    for sport, fold, pnl in panels_for_acct:
        if len(pnl) == 0:
            continue
        for market in sorted(pnl["market"].unique()):
            pm = pnl[pnl["market"] == market]
            b1c = "mid" if fold == "F3_KALSHI" else "fair"
            for fam in FAMILIES:
                sub = pm if fam == "ALL" else pm[pm[fam] == 1]
                if len(sub) < 2:
                    continue
                y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
                b1 = pd.to_numeric(sub[b1c], errors="coerce").to_numpy(float)
                ask = pd.to_numeric(sub["ask"], errors="coerce").to_numpy(float)
                ok = np.isfinite(y) & np.isfinite(b1) & np.isfinite(ask) & (ask > 0)
                if ok.sum() < 2:
                    continue
                sub2 = sub.iloc[np.where(ok)[0]]
                y, b1, ask = y[ok], b1[ok], ask[ok]
                fee = fee1(ask)
                cap = ask + fee
                tc = tail_calibration(sub2, b1)
                emp_sk = None
                if "actual" in sub2.columns:
                    u = sub2.drop_duplicates([c for c in ["gid", "pid"] if c in sub2.columns])["actual"].astype(float)
                elif "value" in sub2.columns:
                    u = sub2.drop_duplicates("pg_key")["value"].astype(float)
                else:
                    u = pd.Series(dtype=float)
                u = u[np.isfinite(u)]
                if len(u) >= 20:
                    emp_sk = float(skew(u, bias=False))
                rung_accounting.append({
                    "sport": sport, "fold": fold, "market": market, "family": fam,
                    "n": int(len(y)),
                    "player_games": int(sub2["pg_key"].nunique()),
                    "games": int(pd.Series(sub2["gid"].astype(str) if "gid" in sub2.columns else sub2["pg_key"]).nunique()),
                    "et_dates": int(sub2["slate_date"].nunique()),
                    "hit_rate": float(y.mean()),
                    "mean_yes_price": float(ask.mean()),
                    "mean_b1": float(b1.mean()),
                    "hit_minus_price": float(y.mean() - ask.mean()),
                    "mean_taker_fee": float(fee.mean()),
                    "roi_post_fee_all": float(np.sum(y - cap) / max(np.sum(cap), 1e-12)),
                    "profit_dollars": float(np.sum(y - cap)),
                    "staked_dollars": float(np.sum(cap)),
                    "brier_b1": brier(b1, y), "logloss_b1": logloss(b1, y),
                    "calib_ratio_all": tc.get("calib_ratio_all"),
                    "calib_gap_top20pct": tc.get("calib_gap_top20pct"),
                    "slope_top20pct": tc.get("slope_top20pct"),
                    "empirical_skew": emp_sk,
                    "exceedance_ratio_hit_over_b1": float(y.mean() / max(b1.mean(), 1e-6)),
                })
    res["rung_accounting"] = clean_json(rung_accounting)

    # multiplicity across all formal tests
    pvals = [f["p"] for f in formal]
    qbh = bh_adjust(pvals)
    qholm = holm_adjust(pvals)
    for f, qb, qh in zip(formal, qbh, qholm):
        f["q_BH"] = qb
        f["q_Holm"] = qh
    # best/top significant records
    sig = [f for f in formal if f["p"] is not None and f["p"] <= 0.05]
    res["multiplicity"] = {
        "n_tests": len(formal), "n_p_nonnull": int(sum(f["p"] is not None for f in formal)),
        "n_BH_q_le_005": int(sum((f["q_BH"] or 1) <= 0.05 for f in formal)),
        "n_Holm_q_le_005": int(sum((f["q_Holm"] or 1) <= 0.05 for f in formal)),
        "n_raw_p_le_005": len(sig),
        "top_sig_BH": sorted(
            [f for f in formal if (f["q_BH"] or 1) <= 0.05],
            key=lambda x: x["q_BH"])[:25],
    }
    res["cells"] = clean_json(cells)
    res["formal_tests"] = clean_json(formal)
    res["placebos"] = clean_json(placebos)
    res["market_tail_curves"] = clean_json(market_curves)
    res["feature_discovery"] = clean_json(features)

    # verdict
    def better_cell(fold, sport, market, model, family, metric, require_bh=True):
        for c in cells:
            if (c["fold"] == fold and c["sport"] == sport and c["market"] == market and
                    c["model"] == model and c["family"] == family):
                key = metric
                if key == "dBrier":
                    val = c["dBrier"]; ci = c["dBrier_ci_gid"]; p = c["dBrier_p_gid"]
                elif key == "dLogLoss":
                    val = c["dLogLoss"]; ci = c["dLogLoss_ci_gid"]; p = c["dLogLoss_p_gid"]
                else:
                    continue
                return bool(val < 0 and ci[1] is not None and ci[1] < 0)
        return False

    # check if any candidate beats both F1/F2 and F3 Kalshi (dual baseline) significantly
    edgelike = []
    keys = sorted({(c["sport"], c["market"], c["model"], c["family"]) for c in cells})
    for sport, market, model, family in keys:
        m_brier_12 = better_cell("F1", sport, market, model, family, "dBrier") and \
                     better_cell("F2", sport, market, model, family, "dBrier")
        m_ll_12 = better_cell("F1", sport, market, model, family, "dLogLoss") and \
                  better_cell("F2", sport, market, model, family, "dLogLoss")
        m_f3 = better_cell("F3_KALSHI", sport, market, model, family, "dBrier") or \
               better_cell("F3_KALSHI", sport, market, model, family, "dLogLoss")
        roi_cells = [c for c in cells if (c["sport"], c["market"], c["model"], c["family"]) ==
                     (sport, market, model, family) and c["fold"] in ("F1", "F2", "F3_KALSHI")
                     and c["n_selected"] >= 50 and c["roi_post_fee_selected"] is not None
                     and c["roi_selected_ci_gid"][0] is not None and c["roi_selected_ci_gid"][0] > 0]
        if (m_brier_12 or m_ll_12) and m_f3:
            edgelike.append((sport, market, model, family, m_brier_12, m_ll_12, m_f3,
                             len(roi_cells) >= 2))
    verdict = "NO EDGE" if not edgelike else "INCONCLUSIVE"
    if edgelike:
        if any(e[-1] for e in edgelike):
            verdict = "EDGE"
        else:
            verdict = "DEPLOYABLE FIX"
    dual_gate = {
        "F1_F2_book_ladder_available_for": ["NFL", "NBA", "NHL"],
        "F3_Kalshi_prop_gate": kalshi_gate,
        "F3_NFL": "INCONCLUSIVE: no Kalshi NFL prop quotes/settled outcomes locally; "
                  "2026 Kalshi NFL prop snapshot rows unsettled (actual NaN)",
        "F3_NCAAB": "INCONCLUSIVE: no Kalshi NCAAB player prop quotes; Dec-2026 book "
                    "player props cover 9 ET dates (<15) and are Over/Under book closes only",
        "F3_NHL": "INCONCLUSIVE (<15 settled ET dates)",
        "F3_NBA": "EVALUABLE (17 settled ET dates >=15 for all four KXNBA prop series)",
        "maker_roi_claim": "none (no fill-conditional maker simulation claimed; "
                           "no maker-ROI claim made)",
        "dual_baseline_hits": clean_json(edgelike),
    }
    res["dual_baseline_gate"] = dual_gate
    res["verdict"] = {
        "verdict": verdict,
        "EDGE": verdict == "EDGE",
        "DEPLOYABLE_FIX": verdict == "DEPLOYABLE FIX",
        "counterargument_first": (
            "Book alt ladders are built by traders who know right skew; favourite-longshot "
            "bias usually overprices longshot YES, and parent studies FBQ-071/FBQ-079/FBQ-545 "
            "found overdispersion/skew already priced or unstable. If market ladders already "
            "imply fatter tails than realized, an explicit heavy-tailed model cannot beat them."),
        "summary": (
            f"Cross-sport parametric right-tail walk-forward: {len(cells)} cells, "
            f"{len(formal)} formal tests, BH q<=0.05={res['multiplicity']['n_BH_q_le_005']}, "
            f"Holm q<=0.05={res['multiplicity']['n_Holm_q_le_005']}; "
            f"dual-baseline candidates={len(edgelike)}."),
    }

    # artifacts
    res["artifacts"] = {
        "script": os.path.relpath(__file__, ROOT),
        "json": os.path.relpath(OUT_JSON, ROOT),
        "md": os.path.relpath(OUT_MD, ROOT),
        "preds": os.path.relpath(OUT_PREDS, ROOT),
    }
    # write preds panel (will be removed below if non-EDGE per FBQ-667 hygiene)
    if pred_rows:
        pred = pd.concat(pred_rows, ignore_index=True)
        keep_cols = ["fold", "sport", "market", "date", "gid", "pg_key", "line",
                     "p_model", "p_market", "p_b1", "kalshi_mid", "ask", "outcome",
                     "FAM_MAIN", "FAM_HIGH_ALT", "FAM_EXT_ALT", "FAM_LONGSHOT"]
        for c in keep_cols:
            if c not in pred.columns:
                pred[c] = np.nan
        pred[keep_cols].to_csv(OUT_PREDS, index=False)
    res["prediction_panel_rows"] = int(sum(len(x) for x in pred_rows))

    # disk hygiene: do not retain non-EDGE raw prediction dumps (FBQ-667)
    if verdict not in ("EDGE", "DEPLOYABLE FIX"):
        if os.path.exists(OUT_PREDS):
            os.remove(OUT_PREDS)
        res["artifacts"]["preds"] = "deleted per FBQ-667 hygiene (verdict " + verdict + ")"

    res = clean_json(res)
    outp = safe_out(OUT_JSON)
    with open(outp, "w") as f:
        json.dump(res, f, indent=1)
    log(f"wrote {outp} ({os.path.getsize(outp)/1e6:.2f} MB)")

    # markdown report
    write_md(res)
    append_master(res)
    log("done")


def _fmt(v, nd=4):
    if v is None:
        return "n/a"
    if isinstance(v, float):
        return f"{v:.{nd}f}"
    return str(v)


def write_md(res):
    L = []
    A = L.append
    v = res["verdict"]
    A("# FBQ-834: Right-tail ceiling YES T10 -- cross-sport parametric right-tail skew, "
      "compound-Poisson and alt lines")
    A("")
    A("Research only. Zero live wiring; no bets/RFQs/API calls; no SQLite writes; "
      "read-only SQLite via `?mode=ro` only.")
    A(f"Generated: {res['generated_utc']}")
    A("")
    A(f"**Verdict: {v['verdict']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']})")
    A(f"- Strongest counterargument first: {v['counterargument_first']}")
    A(f"- {v['summary']}")
    A("- Kalshi-mid OOS gate: NBA KXNBAPTS/REB/AST/3PT has 17 settled ET dates (EVALUABLE); "
      "NHL KXNHLPTS has 14 settled ET dates (<15, INCONCLUSIVE); NFL/NCAAB have no Kalshi "
      "player prop quotes locally (INCONCLUSIVE / forward-shadow pending). "
      "No deployable edge claim is made from book prices alone.")
    A("")
    A("## 1. Coverage and guardrails")
    cov = res["coverage"]
    A(f"- NFL book ladder: {cov['NFL_book_ladder']['rows']} rungs / "
      f"{cov['NFL_book_ladder']['player_games']} player-games / "
      f"{cov['NFL_book_ladder']['games']} games / {cov['NFL_book_ladder']['et_dates']} ET dates; "
      f"markets={cov['NFL_book_ladder']['by_market']}; rung families={cov['NFL_book_ladder']['rung_families']}; "
      f"mean ask={_fmt(cov['NFL_book_ladder']['mean_ask'])}, mean spread={_fmt(cov['NFL_book_ladder']['mean_spread'])}.")
    A(f"- NBA book ladder (odds_hist two-sided books): {cov['NBA_book_ladder']['rows']} rungs / "
      f"{cov['NBA_book_ladder']['player_games']} player-games / "
      f"{cov['NBA_book_ladder']['games']} games / {cov['NBA_book_ladder']['et_dates']} ET dates; "
      f"markets={cov['NBA_book_ladder']['by_market']}; rung families={cov['NBA_book_ladder']['rung_families']}; "
      f"ET-date match={_fmt(cov['NBA_book_ladder']['et_date_match_rate'],3)}, "
      f"prior-mu coverage={_fmt(cov['NBA_book_ladder']['prior_mu_coverage'],3)}.")
    A(f"- NHL book ladder (odds_hist two-sided books): {cov['NHL_book_ladder']['rows']} rungs / "
      f"{cov['NHL_book_ladder']['player_games']} player-games / "
      f"{cov['NHL_book_ladder']['games']} games / {cov['NHL_book_ladder']['et_dates']} ET dates; "
      f"markets={cov['NHL_book_ladder']['by_market']}; rung families={cov['NHL_book_ladder']['rung_families']}; "
      f"ET-date match={_fmt(cov['NHL_book_ladder']['et_date_match_rate'],3)}.")
    A(f"- Kalshi Dec-2026 props: {cov['Kalshi_props_Dec2026']['rows']} settled rungs / "
      f"{cov['Kalshi_props_Dec2026']['player_games']} player-games; series="
      f"{cov['Kalshi_props_Dec2026']['by_series']}; settled ET dates="
      f"{cov['Kalshi_props_Dec2026']['settled_et_dates_by_series']}.")
    A(f"- Kalshi model prior-season player match: {cov['Kalshi_props_Dec2026']['model_prior_mu_match']}.")
    A(f"- NCAAB outcomes: {cov['NCAAB_outcomes']['rows']} player-stat rows, seasons="
      f"{cov['NCAAB_outcomes']['seasons']}; no historical prop prices (prices only Dec-2026).")
    A(f"- NCAAB Dec-2026 book props: {cov['NCAAB_Dec2026_book_props']['rows']} rungs / "
      f"{cov['NCAAB_Dec2026_book_props']['events']} events / "
      f"{cov['NCAAB_Dec2026_book_props']['et_dates']} ET dates; markets="
      f"{cov['NCAAB_Dec2026_book_props']['by_market']}.")
    A("- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test "
      "2025-26; F3 frozen prior-season fit (train through 2025-26) -> 2026-27 YTD / Dec-2026 "
      "Kalshi forward check. Zero gid overlap by construction; Nov 28-29 excluded.")
    A("- CoS-064 Guardrail 1: real-vig book consensus closes/alternate rungs from two-sided "
      "over/under prices (devig median) for F1/F2 and real Kalshi YES bid/ask for F3; "
      "translated_main_fair rows used=0; exact taker fee ceil(7*p*(1-p))/100; spread<=0.05; "
      "DNP excluded from NCAAB and Kalshi scalar/unsettled rows excluded.")
    A("- CoS-064 Guardrail 2: raw UTC timestamps converted to America/New_York ET `slate_date` "
      "before joins (NBA/NHL odds_hist commence_time, Kalshi game_start_utc, NCAAB player_box "
      "game_date_time); ET-date match rates reported above.")
    A("- CoS-064 Guardrail 3: no maker-ROI claim; no fill-conditional maker simulation claimed. "
      "Paid-feed snapshots unused. No live models/recorders/port 8787 touched; no secrets printed.")
    A("")
    A("## 2. Distribution families and market-implied tail curves")
    A("- NFL yardage: compound-Poisson carry/reception count with 2-component normal-gain body "
      "plus explosive-chunk mixture fitted on training-season PBP plays only. "
      f"NFL mixture params: `{json.dumps(res.get('nfl_mixture_params', {}))[:1200]}`.")
    A("- NBA/NHL/NCAAB counts: NB2, Poisson-lognormal (Gauss-Hermite 12-node), discretized "
      "Jones-Faddy skew-t (continuity-corrected CDF), and generalized Pareto peaks-over-threshold "
      "for the extreme tail (90th percentile threshold).")
    A("- Market-implied tail curves: same NB2 / Poisson-lognormal / skew-t families fitted to "
      "real-vig quoted rung probabilities (F1/F2 book ladders) and Kalshi mid (F3). "
      f"Fits={len(res.get('market_tail_curves', []))}:")
    for mc in res.get("market_tail_curves", [])[:24]:
        A(f"  - {mc.get('sport')} {mc.get('fold')} {mc.get('market')} {mc.get('model')}: "
          f"c={_fmt(mc.get('c'),3)}, extra={ {k: round(v,3) for k,v in mc.items() if k in ('alpha','sigma','scale','b')} }, "
          f"implied_skew={_fmt(mc.get('implied_skew'))}, fit_loss={_fmt(mc.get('loss'),4)}, n={mc.get('n')}")
    A("")
    A("## 3. Monotonicity audit")
    for k, m in res.get("monotonicity", {}).items():
        if not m:
            continue
        A(f"- {k}: ladders(multi-rung)={m.get('ladders_multi_rung')}, "
          f"market break rate={_fmt(m.get('market_break_rate'),4)} "
          f"({m.get('market_break_ladders')}/{m.get('ladders')}), "
          f"model raw break rate={_fmt(m.get('model_break_rate_raw'),4)}; "
          "model predictions were monotone-enforced (cummin over increasing line) before scoring.")
    A("")
    A("## 4. OOS evaluation by sport, stat and rung family (key cells)")
    A("| fold | sport | market | model | family | n | hit | mean ask | hit-ask | fee | ROI all | profit $ | staked $ | Brier mkt | Brier mod | dBrier [gid CI] | dLogLoss [gid CI] | slope | cal ratio | emp skew |")
    A("|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|")
    # pick key cells: all families for primary models, prioritize HIGH_ALT/EXT_ALT and ALL
    show = [c for c in res["cells"]
            if c["family"] in ("ALL", "FAM_MAIN", "FAM_HIGH_ALT", "FAM_EXT_ALT")
            and c["model"] in ("M_CPMIX", "M_NB2", "M_PLN", "M_SKEWT", "M_GPD")]
    # limit to most relevant: sort and show up to 120
    show = show[:120]
    for c in show:
        A(f"| {c['fold']} | {c['sport']} | {c['market']} | {c['model']} | {c['family']} | "
          f"{c['n']} | {_fmt(c['hit_rate'])} | {_fmt(c['mean_ask'])} | {_fmt(c['hit_minus_ask'])} | "
          f"{_fmt(c['mean_taker_fee'])} | {c['roi_post_fee_all']*100:+.2f}% | "
          f"{c['profit_all_dollars']:+.2f} | {c['staked_all_dollars']:.2f} | "
          f"{_fmt(c['brier_market'],5)} | {_fmt(c['brier_model'],5)} | "
          f"{c['dBrier']:+.5f} [{_fmt(c['dBrier_ci_gid'][0],5)},{_fmt(c['dBrier_ci_gid'][1],5)}] | "
          f"{c['dLogLoss']:+.5f} [{_fmt(c['dLogLoss_ci_gid'][0],5)},{_fmt(c['dLogLoss_ci_gid'][1],5)}] | "
          f"{_fmt(c.get('slope_top20pct'))} | {_fmt(c.get('calib_ratio_all'))} | "
          f"{_fmt(c.get('empirical_skew'))} |")
    A("")
    A("## 5. Right-tail accounting by rung family (pooled market vs realized)")
    A("| sport | fold | market | family | n | pg | games | dates | hit | mean price | mean B1 | hit-price | fee | ROI all | profit $ | staked $ | Brier B1 | LL B1 | cal gap top20 | exceed ratio hit/B1 | emp skew |")
    A("|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in res.get("rung_accounting", []):
        A(f"| {r['sport']} | {r['fold']} | {r['market']} | {r['family']} | {r['n']} | "
          f"{r['player_games']} | {r['games']} | {r['et_dates']} | {_fmt(r['hit_rate'])} | "
          f"{_fmt(r['mean_yes_price'])} | {_fmt(r['mean_b1'])} | {_fmt(r['hit_minus_price'])} | "
          f"{_fmt(r['mean_taker_fee'])} | {r['roi_post_fee_all']*100:+.2f}% | "
          f"{r['profit_dollars']:+.2f} | {r['staked_dollars']:.2f} | "
          f"{_fmt(r['brier_b1'],5)} | {_fmt(r['logloss_b1'],5)} | "
          f"{_fmt(r.get('calib_gap_top20pct'))} | {_fmt(r.get('exceedance_ratio_hit_over_b1'))} | "
          f"{_fmt(r.get('empirical_skew'))} |")
    A("")
    A("## 6. NCAAB outcome-distribution calibration (no historical prices)")
    A("- Synthetic rungs: main=floor(prior_mean)+0.5, high=floor(prior_mean+1sd)+0.5, "
      "ext=floor(prior_mean+2sd)+0.5; deterministic 15k player-game subsample per test season. "
      "Market/ROI comparison is INCONCLUSIVE for NCAAB F1/F2 (no historical prop prices).")
    A("| fold | stat | rung | model | n | hit | mean p | Brier | LogLoss | cal ratio |")
    A("|---|---|---|---|---:|---:|---:|---:|---:|---:|")
    for r in res.get("ncaab_outcome_calibration", []):
        if r.get("rung") == "EMPIRICAL_SKEW":
            A(f"| {r['fold']} | {r['stat']} | empirical | outcome | {r['n']} | n/a | n/a | n/a | n/a | "
              f"skew={_fmt(r.get('empirical_skew'))}, mean={_fmt(r.get('empirical_mean'),2)}, sd={_fmt(r.get('empirical_sd'),2)} |")
        else:
            A(f"| {r['fold']} | {r['stat']} | {r['rung']} | {r['model']} | {r['n']} | "
              f"{_fmt(r['hit_rate'])} | {_fmt(r['mean_p_model'])} | {_fmt(r['brier_model'],5)} | "
              f"{_fmt(r['logloss_model'],5)} | {_fmt(r.get('calib_ratio'))} |")
    A("")
    A("## 7. Feature discovery (new candidate variables, strict walk-forward OOS)")
    A("- Candidate 1 `cand_tail_excess`: expanding prior tail-excess of player z>1.25 exceedances "
      "minus Gaussian 0.10565 (NBA/NHL/NCAAB from local box/derived outcome histories; NFL from "
      "PBP prior explosive-chunk rate, >=15 rush / >=20 receiving yards per play).")
    A("- Candidate 2 `cand_count_fano`: expanding prior variance/mean (Fano) of player-game counts "
      "(PBP carries/receptions for NFL; box stats for NBA/NHL/NCAAB).")
    A("- Test: within each fold/sport/market/rung family, logistic model on train with "
      "logit(market close) + candidate vs logit(market close) only; scored OOS on the test season; "
      "game-clustered bootstrap p for delta Brier. All p-values enter the global BH/Holm ledger.")
    if res.get("feature_discovery"):
        A("| fold | sport | market | family | candidate | n train | n test | coef market | coef cand | dBrier OOS | dLogLoss OOS | p (gid) |")
        A("|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
        for r in res["feature_discovery"][:80]:
            A(f"| {r['fold']} | {r['sport']} | {r['market']} | {r['family']} | {r['candidate']} | "
              f"{r['n_train']} | {r['n_test']} | {_fmt(r['coef_market'],3)} | "
              f"{_fmt(r['coef_candidate'],3)} | {_fmt(r['dBrier_oos'],5)} | "
              f"{_fmt(r['dLogLoss_oos'],5)} | {_fmt(r['dBrier_p_gid'])} |")
    else:
        A("- No candidate feature test had sufficient finite coverage; report INCONCLUSIVE for feature sweep.")
    A("")
    A("## 8. Placebo, multiplicity and verdict")
    A(f"- Multiplicity: {res['multiplicity']['n_tests']} formal tests; "
      f"raw p<=0.05={res['multiplicity']['n_raw_p_le_005']}; "
      f"BH q<=0.05={res['multiplicity']['n_BH_q_le_005']}; "
      f"Holm q<=0.05={res['multiplicity']['n_Holm_q_le_005']} (game- and ET-date-clustered "
      f"bootstrap B={B_BOOT}).")
    if res.get("placebos"):
        A(f"- Price-matched placebo cells computed: {len(res['placebos'])} "
          f"(sample rows: `{json.dumps(res['placebos'][:3])[:900]}`).")
    A(f"- Dual-baseline gate: `{json.dumps(res['dual_baseline_gate'])}`.")
    A(f"- **Verdict: {res['verdict']['verdict']}**. {res['verdict']['summary']}")
    if res["verdict"]["verdict"] not in ("EDGE", "DEPLOYABLE FIX"):
        A("- FBQ-667 hygiene: compact OOS prediction panel was written during evaluation and then "
          "deleted because the verdict is not EDGE/DEPLOYABLE FIX; compact eval JSON, report "
          "and script remain. FBQ-545 mixture-gamma NFL chunk yardage comparison: no finished "
          "parent artifact was present locally beyond FBQ-825/826 high-alt results, so comparison "
          "uses FBQ-071/FBQ-079/FBQ-545 context from the brief and the FBQ-825/826 NO EDGE reference.")
    A("")
    A("## 9. Artifacts and compliance")
    A(f"- Script: `{res['artifacts']['script']}`")
    A(f"- Metrics JSON: `{res['artifacts']['json']}`")
    A(f"- Report: `{res['artifacts']['md']}`")
    A(f"- OOS predictions: `{res['artifacts']['preds']}`")
    A("- Read-only inputs: `data/odds_hist.db` (`?mode=ro`), `fs_nfl_contracts_features_clean.parquet`, "
      "NFL PBP 2023-2026 `play_by_play_*.csv.gz`, `fs_nba_base.parquet`, "
      "`fs_nhl_contracts_features.parquet`, `fs_nhl_dataset.parquet`, `data/cbb/player_box_*.parquet`, "
      "Dec-2026 `quote_time_log` + `results.jsonl`, Dec-2026 Odds API NCAAB close parquet.")
    A("- No DB writes, no live/API/secrets, no git commit/push, no bets/RFQs; all new files inside "
      "`research/freebuff_runs/`; intermediate work panels under `fbq834_work/` are derived cache only.")
    outp = safe_out(OUT_MD)
    with open(outp, "w") as f:
        f.write("\n".join(L) + "\n")
    log(f"wrote {outp}")


def append_master(res):
    with open(MASTER, "rb") as f:
        prev = f.read()
    if b"<!-- FBQ-834 verified summary" in prev:
        log("MASTER_FINDINGS already contains FBQ-834 verified summary; skipping duplicate append")
        return
    v = res["verdict"]["verdict"]
    cov = res["coverage"]
    # key F2 high-alt nb2 cell for summary
    key = [c for c in res["cells"] if c["fold"] == "F2" and c["family"] == "FAM_HIGH_ALT" and c["model"] in ("M_CPMIX", "M_NB2")]
    kstr = ""
    if key:
        c = key[0]
        kstr = (f"F2 high-alt lead {c['sport']} {c['market']} {c['model']}: "
                f"dBrier={c['dBrier']:+.5f}, dLogLoss={c['dLogLoss']:+.5f}, "
                f"ROI_all={c['roi_post_fee_all']*100:+.2f}%")
    s = [
        "",
        "<!-- FBQ-834 verified summary -->",
        "## FBQ-834 verified summary (2026-12-26) -- cross-sport parametric right-tail skew and alt lines",
        f"1. **Verdict: {v}** (EDGE={res['verdict']['EDGE']}, DEPLOYABLE_FIX={res['verdict']['DEPLOYABLE_FIX']}); "
        f"{res['verdict']['summary']} Counterargument first: book ladders are built by skew-aware traders and "
        "favourite-longshot bias usually overprices longshot YES; no deployable edge claim is made from book prices alone.",
        f"2. **Coverage/guardrails:** NFL book ladder {cov['NFL_book_ladder']['rows']} rungs/{cov['NFL_book_ladder']['player_games']} pg/{cov['NFL_book_ladder']['et_dates']} ET dates; "
        f"NBA book ladder {cov['NBA_book_ladder']['rows']}/{cov['NBA_book_ladder']['player_games']}/{cov['NBA_book_ladder']['et_dates']}; "
        f"NHL book ladder {cov['NHL_book_ladder']['rows']}/{cov['NHL_book_ladder']['player_games']}/{cov['NHL_book_ladder']['et_dates']}; "
        f"Kalshi Dec-2026 props {cov['Kalshi_props_Dec2026']['rows']} settled rows; translated_main_fair used=0; ET slate_date, "
        "Nov28-29 excluded, spread<=0.05, exact ceil fee, DNP/scalar excluded; no maker-ROI claim.",
        f"3. **OOS metrics:** {len(res['cells'])} cells / {len(res['formal_tests'])} formal tests; "
        f"BH q<=0.05={res['multiplicity']['n_BH_q_le_005']}, Holm q<=0.05={res['multiplicity']['n_Holm_q_le_005']}; "
        f"{kstr}; F3 Kalshi gate: NBA 17 ET dates EVALUABLE, NHL 14 INCONCLUSIVE, NFL/NCAAB INCONCLUSIVE.",
        f"4. **Tail accounting/model:** NFL compound-Poisson normal-gain+explosive mixture fitted on training PBP; "
        f"NBA/NHL/NCAAB NB2/PLN/skew-t/GPD; market-implied tail curve fits={len(res.get('market_tail_curves', []))}; "
        f"rung-accounting rows={len(res.get('rung_accounting', []))}; feature candidates tested={len(res.get('feature_discovery', []))} "
        "(prior tail excess + prior count Fano, PBP/box derived, strict walk-forward).",
        "5. **Artifacts:** `research/freebuff_runs/fbq834_rt_cross_sport_parametric_right_tail_skew_compound_poisson_alt_lines.py`, "
        "`.json`, `.md`; non-EDGE preds dump deleted per FBQ-667 hygiene; research only, no DB writes/bets/API/secrets, no git commit/push.",
    ]
    with open(MASTER, "a") as f:
        f.write("\n".join(s) + "\n")
    log("appended FBQ-834 verified summary to MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
