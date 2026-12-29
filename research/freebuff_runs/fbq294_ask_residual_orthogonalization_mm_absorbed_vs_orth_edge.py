#!/usr/bin/env python3
"""FBQ-294 — Ask-Residual Orthogonalization: Decomposing Model Edge Into
Market-Maker-Absorbed vs Orthogonal Signal.

Research only. Read-only derived parquets via the frozen FBQ-220 panel builder
and the frozen FBQ-283 stage-1 stack cache; writes only under
research/freebuff_runs/.  No SQLite opened, no network, no betting APIs, no
secrets, no git push.

Mechanism (FBQ-283): corr(p_hat - p_book, p_ask - p_book) = +0.5057 on the F3
Dec-2026 real-ask panel with OLS slope 0.5668 on max(0, e_book) — Kalshi's real
ask has already absorbed ~57% of the edge our model perceives over the book
proxy.  Hypothesis: splitting e_book = p_hat - p_book into (a) the part
predictable from the observed ask markup m_ask = p_ask - p_book and (b) a
strictly orthogonal residual e_orth = e_book - beta*m_ask — or conditioning the
model directly on the live ask (init_score = logit(p_ask) plus an explicit
m_ask feature) — filters out public signal already priced by market makers and
recovers positive real-ask ROI.

Models
  A (baseline) : trade iff p_hat > ask + fee_taker(ask)                 [flat stake]
  B (ortho)    : e_orth = e_book - beta*m_ask; trade iff e_orth > tau + fee;
                 beta fitted on the train fold only (chronological OOF inside
                 the train panel for in-train evaluation, full-train OLS for
                 OOS application); tau grid selected on an inner chronological
                 validation block.  (beta=1, tau=0) nests Model A exactly.
  C (anchor)   : LightGBM and L2 offset-logistic with init_score=logit(ask),
                 features logit(ask), m_ask_logit, m_ask_raw, logit(p_hat) and
                 the FBQ-220 BASE+FCOLS block, trained on strictly proper BCE;
                 trade iff p_hat_C > ask + fee + tau; variant and tau chosen on
                 inner validation only.
  D (tox veto) : Model C plus an abstain gate when m_ask exceeds a train markup
                 quantile.  Unconditional train q75/q85 are reported but are
                 degenerate (=0) because 96.7% of historical rows have
                 ask == fair; the operative cells are therefore also built from
                 the positive-markup train q75/q85 (disclosed adaptation).

Book proxy (identical to FBQ-283 raw_arrays): historical `fair`; F3
`p_prior = f_p_model` (raw forward fair == ask on 100% of rows, so no
independent book quote exists).  Folds F1 (2023-24 -> 2024-25) and F2
(2023-24 + 2024-25 -> 2025-26) plus zero-refit F3 Dec-2026 real asks.  Zero gid
overlap, strict chronology, Nov 28-29 excluded, every rolling statistic /
quantile / threshold computed strictly from prior dates t < d.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import time
import warnings

os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
os.environ.setdefault("MKL_NUM_THREADS", "4")

import numpy as np
import pandas as pd
import lightgbm as lgb
from scipy.optimize import minimize
from scipy.special import expit, logit

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import fbq220_multifamily_priorfit_stack_gate as f220

warnings.filterwarnings("ignore")

STUDY = "FBQ-294"
SEED = 2942026
B_BOOT = 1000
FLAT_F = 0.02
TAU_GRID = [-0.03, -0.02, -0.01, -0.005, 0.0, 0.005, 0.01, 0.02, 0.03, 0.05]
K_STRESS = 5
LGB_ROUNDS = 400
LGB_LR = 0.05
LOGIT_LAM = 1.0
BASE_MIN_N = 500

OUT_JSON = os.path.join(HERE, "fbq294_ask_residual_orthogonalization_mm_absorbed_vs_orth_edge.json")
OUT_MD = os.path.join(HERE, "fbq294_ask_residual_orthogonalization_mm_absorbed_vs_orth_edge.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
SRC215 = os.path.join(HERE, "fbq215_real_ask_calibration_bridge.json")
CACHE = os.path.join(HERE, "fbq283_work", "stage1_cache.npz")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]

# frozen stage-1 Brier fingerprints used to prove the cache is row-aligned
STAGE1_BRIER = {"F1": 0.10258676423133956, "F2": 0.10052122504283269,
                "F3": 0.10862586603327791}
STAGE1_OOF_BRIER = {"F1": 0.10643765340752837, "F2": 0.10419401015908131}


def log(*a):
    print(dt.datetime.now().strftime("%H:%M:%S"), *a, flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return float(o) if np.isfinite(o) else None
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, dt.datetime, dt.date)):
        return str(o)
    return o


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(clean(obj), fh, indent=2, allow_nan=False)


def fee_taker(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * a * (1.0 - a) * 100.0, 6) - 1e-9) / 100.0


def fee_maker(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(np.round(0.0175 * a * (1.0 - a) * 100.0, 6) - 1e-9) / 100.0


def book_of(df):
    """FBQ-283 raw_arrays book proxy: p_prior iff f_p_model present else fair."""
    if "f_p_model" in df.columns and "p_prior" in df.columns:
        return pd.to_numeric(df["p_prior"], errors="coerce").to_numpy(float)
    return pd.to_numeric(df["fair"], errors="coerce").to_numpy(float)


def raw_of(df):
    ask = np.clip(pd.to_numeric(df["ask"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    hit = pd.to_numeric(df["hit"], errors="coerce").to_numpy(float)
    book = book_of(df)
    return ask, hit, book


def ols_beta(x, y):
    """Slope of y ~ intercept + x (projection coefficient of y on x)."""
    x = np.asarray(x, float); y = np.asarray(y, float)
    m = np.isfinite(x) & np.isfinite(y)
    x = x[m]; y = y[m]
    if len(x) < 2:
        return 1.0
    vx = float(x.var())
    if vx <= 1e-14:
        return 1.0
    return float(np.cov(x, y, bias=True)[0, 1] / vx)


def expanding_beta(date, x, y, min_n=BASE_MIN_N, fallback=1.0):
    """Chronological OOF beta_j = cov(y,x)/var(x) over rows with date < d_j."""
    date = np.asarray(date, str)
    x = np.nan_to_num(np.asarray(x, float))
    y = np.nan_to_num(np.asarray(y, float))
    ud, inv = np.unique(date, return_inverse=True)
    k = len(ud)
    n = np.bincount(inv, minlength=k).astype(float)
    Sx = np.bincount(inv, weights=x, minlength=k)
    Sy = np.bincount(inv, weights=y, minlength=k)
    Sxx = np.bincount(inv, weights=x ** 2, minlength=k)
    Sxy = np.bincount(inv, weights=x * y, minlength=k)
    cn, cSx = np.cumsum(n), np.cumsum(Sx)
    cSy, cSxx, cSxy = np.cumsum(Sy), np.cumsum(Sxx), np.cumsum(Sxy)
    pn = cn - n
    pSx, pSy, pSxx, pSxy = cSx - Sx, cSy - Sy, cSxx - Sxx, cSxy - Sxy
    with np.errstate(divide="ignore", invalid="ignore"):
        var = pSxx - pSx ** 2 / pn
        cov = pSxy - pSx * pSy / pn
        b = np.where((pn >= min_n) & (var > 1e-14), cov / var, fallback)
    b = np.where(np.isfinite(b), b, fallback)
    return b[inv]


# ------------------------------------------------------------------ panels ---
def build_fold_panels(panel, fwd):
    fold_panels, fold_meta = {}, []
    for f in FOLDS:
        tr = panel[panel["season"].isin(f["train"])].copy().reset_index(drop=True)
        te = panel[panel["season"] == f["test"]].copy().reset_index(drop=True)
        assert len(tr) > 0 and len(te) > 0, f["name"]
        assert set(tr["gid"]).isdisjoint(set(te["gid"])), "gid overlap " + f["name"]
        assert str(tr["date"].max()) < str(te["date"].min()), "lookahead " + f["name"]
        bad = (tr["date"].astype(str).str[5:10].isin(["11-28", "11-29"]) |
               te["date"].astype(str).str[5:10].isin(["11-28", "11-29"]))
        assert not bad.any(), "nov28-29 leak " + f["name"]
        fold_panels[f["name"]] = (tr, te)
        fold_meta.append({
            "name": f["name"], "train_seasons": f["train"], "test_season": f["test"],
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "train_min_date": str(tr["date"].min()), "train_max_date": str(tr["date"].max()),
            "test_min_date": str(te["date"].min()), "test_max_date": str(te["date"].max()),
            "n_test_by_sport": {k: int(v) for k, v in te["sport"].value_counts().items()},
            "gid_overlap": 0, "nov28_29_rows": 0,
        })
    return fold_panels, fold_meta


def inner_split(tr, fn):
    """Strictly chronological inner (fit, val) blocks inside the train fold."""
    seasons = sorted(tr["season"].unique())
    if len(seasons) >= 2:
        fit = tr[tr["season"] != seasons[-1]].copy().reset_index(drop=True)
        val = tr[tr["season"] == seasons[-1]].copy().reset_index(drop=True)
        rule = "inner_fit = all train seasons except the last; inner_val = last train season"
    else:
        dates = np.array(sorted(tr["date"].astype(str).unique()))
        k = max(1, int(round(0.8 * len(dates))))
        k = min(k, len(dates) - 1)
        cut = dates[k]
        fit = tr[tr["date"].astype(str) < cut].copy().reset_index(drop=True)
        val = tr[tr["date"].astype(str) >= cut].copy().reset_index(drop=True)
        rule = (f"inner_fit = first {k}/{len(dates)} train dates; "
                f"inner_val = last {len(dates) - k} train dates (80/20 chronological)")
    assert len(fit) > 0 and len(val) > 0, fn
    assert str(fit["date"].max()) <= str(val["date"].min()), "inner lookahead " + fn
    return fit, val, rule


# ------------------------------------------------------------- model pieces ---
def lgbm_params(seed):
    return {"objective": "binary", "metric": "binary_logloss", "learning_rate": LGB_LR,
            "num_leaves": 31, "min_data_in_leaf": 100, "feature_fraction": 0.8,
            "lambda_l2": 5.0, "seed": seed, "num_threads": 4, "verbosity": -1,
            "deterministic": True}


def fit_lgbm_offset(X, y, offset, seed):
    ds = lgb.Dataset(np.asarray(X, float), label=np.asarray(y, float),
                     init_score=np.asarray(offset, float), free_raw_data=False)
    return lgb.train(lgbm_params(seed), ds, num_boost_round=LGB_ROUNDS)


def pred_lgbm_offset(mz, X, offset):
    raw = np.asarray(mz.predict(np.asarray(X, float)), float)
    return np.clip(expit(np.asarray(offset, float) + raw), 1e-4, 1 - 1e-4)


def fit_offset_logistic(X, y, offset, lam=LOGIT_LAM, maxiter=400):
    X = np.asarray(X, float); y = np.asarray(y, float); offset = np.asarray(offset, float)
    n, d = X.shape

    def fg(w):
        b = w[0]; ww = w[1:]
        z = offset + b + X @ ww
        s = np.clip(expit(np.clip(z, -35, 35)), 1e-12, 1 - 1e-12)
        ll = np.sum(y * np.log(s) + (1.0 - y) * np.log(1.0 - s)) - 0.5 * lam * float(ww @ ww)
        r = s - y
        g = np.empty(d + 1)
        g[0] = r.sum()
        g[1:] = X.T @ r + lam * ww
        return -ll, -g

    res = minimize(fg, np.zeros(d + 1), jac=True, method="L-BFGS-B",
                   options={"maxiter": maxiter, "maxfun": 8000})
    return res.x


def pred_offset_logistic(w, X, offset):
    z = np.asarray(offset, float) + w[0] + np.asarray(X, float) @ w[1:]
    return np.clip(expit(np.clip(z, -35, 35)), 1e-4, 1 - 1e-4)


class Featurizer:
    """Model-C feature matrix + train-median imputation + standardization.

    Ask-dependent derived columns are recomputed from df['ask'] so that the
    ask-gap stress evaluation stays internally consistent.
    """

    def __init__(self, cols):
        self.cols = list(cols)
        self.med = None
        self.mu = None
        self.sd = None

    def state(self):
        return {"med": None if self.med is None else self.med.copy(),
                "mu": None if self.mu is None else self.mu.copy(),
                "sd": None if self.sd is None else self.sd.copy()}

    def set_state(self, st):
        self.med = st["med"]; self.mu = st["mu"]; self.sd = st["sd"]

    def raw(self, df, p_hat):
        out = np.empty((len(df), len(self.cols)), float)
        book = book_of(df)
        ask = np.clip(pd.to_numeric(df["ask"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
        p_hat = np.asarray(p_hat, float)
        if "p_prior" in df.columns:
            prior = pd.to_numeric(df["p_prior"], errors="coerce").to_numpy(float)
        else:
            prior = book
        la = logit(ask)
        lb = logit(np.clip(book, 1e-4, 1 - 1e-4))
        lp = logit(np.clip(prior, 1e-4, 1 - 1e-4))
        derived = {
            "logit_p_hat": logit(np.clip(p_hat, 1e-4, 1 - 1e-4)),
            "logit_ask": la,
            "m_ask_logit": la - lb,
            "m_ask_raw": ask - book,
            "edge_ask_logit": lp - la,
        }
        for j, c in enumerate(self.cols):
            if c in derived:
                out[:, j] = derived[c]
            elif c in df.columns:
                out[:, j] = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
            else:
                out[:, j] = np.nan
        return out

    def fit(self, X):
        X = np.asarray(X, float)
        self.med = np.nanmedian(X, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Z = np.where(np.isfinite(X), X, self.med[None, :])
        self.mu = Z.mean(axis=0)
        sd = Z.std(axis=0)
        self.sd = np.where(sd > 1e-8, sd, 1.0)
        return (Z - self.mu) / self.sd

    def transform(self, X):
        X = np.asarray(X, float)
        Z = np.where(np.isfinite(X), X, self.med[None, :])
        return (Z - self.mu) / self.sd


# ------------------------------------------------------------ gap stressor ----
class GapSampler:
    """Monotone piecewise-linear quantile sampler, FBQ-215 deciles (FBQ-266/283)."""

    def __init__(self, j215):
        dec = sorted(j215["data_audit"]["gap_by_price_decile"], key=lambda x: x["decile"])
        self.dec = dec
        lo = [float(d["proxy_min"]) for d in dec]
        hi = [float(d["proxy_max"]) for d in dec]
        edges = [lo[0]]
        for i in range(len(dec) - 1):
            edges.append(0.5 * (hi[i] + lo[i + 1]))
        edges.append(hi[-1] + 1e-9)
        self.edges = np.asarray(edges, float)
        self.u = np.array([0.0, 0.10, 0.25, 0.50, 0.75, 0.90, 1.0])
        self.qs = np.zeros((len(dec), len(self.u)))
        for i, d in enumerate(dec):
            p25, p50, p75, p90 = (float(d["p25"]), float(d["p50"]), float(d["p75"]), float(d["p90"]))
            q10 = p25 - (p50 - p25)
            q00 = q10 - (p25 - q10) * (0.10 / 0.15)
            q100 = p90 + (p90 - p75) * (0.10 / 0.15)
            q = np.maximum.accumulate(np.array([q00, q10, p25, p50, p75, p90, q100], float))
            self.qs[i] = q

    def decile_index(self, x):
        idx = np.searchsorted(self.edges, np.asarray(x, float), side="right") - 1
        return np.clip(idx, 0, len(self.dec) - 1)

    def sample(self, x, rng):
        x = np.asarray(x, float)
        d = self.decile_index(x)
        u = rng.random(len(x))
        out = np.empty(len(x), float)
        for i in range(len(self.dec)):
            m = d == i
            if m.any():
                out[m] = np.interp(u[m], self.u, self.qs[i])
        return out

    def draws(self, x, K, rng):
        return np.vstack([self.sample(x, rng) for _ in range(K)])


# ------------------------------------------------------------- evaluation ----
def summarize(date, lr, f, profit, act):
    date = np.asarray(date, str)
    u, inv = np.unique(date, return_inverse=True)
    daily = np.bincount(inv, weights=lr, minlength=len(u))
    sharpe = float(daily.mean() / daily.std(ddof=1) * np.sqrt(252.0)) \
        if len(daily) > 1 and daily.std(ddof=1) > 0 else 0.0
    wealth = np.cumprod(1.0 + np.clip(profit, -0.999999, None))
    peak = np.maximum.accumulate(wealth)
    dd = np.where(peak > 0, (peak - wealth) / peak, 0.0)
    act = np.asarray(act, float)
    stake = float(np.sum(f))
    roi = float(np.sum(profit) / stake) if stake > 0 else None
    return {"n_rows": int(len(lr)), "n_bets": int(round(float(np.sum(act)))),
            "bet_frac": float(np.mean(act)),
            "mean_f": float(np.mean(f)),
            "total_log_growth": float(np.sum(lr)),
            "mean_daily_log_growth": float(daily.mean()),
            "sharpe_daily_annualized": sharpe,
            "max_drawdown": float(np.max(dd)) if len(dd) else 0.0,
            "fee_adjusted_roi": roi, "total_stake_fraction": stake}


def maker_roi(f, ask, hit):
    f = np.asarray(f, float)
    if np.sum(f) <= 0:
        return None
    cost_m = np.asarray(ask, float) + fee_maker(ask)
    r_m = (np.asarray(hit, float) - cost_m) / cost_m
    return float(np.sum(f * r_m) / np.sum(f))


def policy_arrays(ask, hit, act):
    act = np.asarray(act, float)
    fee = fee_taker(ask)
    cost = np.asarray(ask, float) + fee
    r = (np.asarray(hit, float) - cost) / cost
    f = act * FLAT_F
    profit = f * r
    lr = np.log1p(np.clip(f * r, -0.999999, None))
    return {"act": act, "f": f, "profit": profit, "lr": lr, "r": r}


def mean_daily_lw(date, lr):
    date = np.asarray(date, str)
    u, inv = np.unique(date, return_inverse=True)
    return float(np.bincount(inv, weights=lr, minlength=len(u)).mean())


def ll_row(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def ols_slope(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    A = np.vstack([np.ones(len(x)), x]).T
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    return float(coef[0]), float(coef[1])


# ------------------------------------------------------------- bootstrap ------
class Cluster:
    def __init__(self, keys, B=B_BOOT, seed=SEED):
        keys = np.asarray([str(k) for k in keys])
        self.uniq, self.inv = np.unique(keys, return_inverse=True)
        self.nc = len(self.uniq); self.B = B
        rng = np.random.default_rng(seed)
        self.W = rng.integers(0, self.nc, size=(B, self.nc), dtype=np.int32)

    def sums(self, vals):
        return np.bincount(self.inv, weights=np.asarray(vals, float), minlength=self.nc)

    def ratio_ci(self, num, den):
        sn = self.sums(num); sd_ = self.sums(den)
        N = self.W @ sn; D = self.W @ sd_
        with np.errstate(divide="ignore", invalid="ignore"):
            d = np.where(D > 0, N / D, np.nan)
        d = d[np.isfinite(d)]
        if len(d) == 0:
            return {"ci95": [None, None], "p_le0": None}
        lo, hi = np.percentile(d, [2.5, 97.5])
        return {"ci95": [float(lo), float(hi)], "p_le0": float((np.sum(d <= 0) + 1) / (len(d) + 1))}

    def mean_ci(self, vals):
        s = self.sums(vals)
        d = (self.W @ s) / self.W.sum(axis=1).astype(float)
        d = d[np.isfinite(d)]
        if len(d) == 0:
            return {"ci95": [None, None], "p_le0": None}
        lo, hi = np.percentile(d, [2.5, 97.5])
        return {"ci95": [float(lo), float(hi)], "p_le0": float((np.sum(d <= 0) + 1) / (len(d) + 1))}

    def paired_ratio_diff_ci(self, n1, d1, n0, d0):
        N1 = self.W @ self.sums(n1); D1 = self.W @ self.sums(d1)
        N0 = self.W @ self.sums(n0); D0 = self.W @ self.sums(d0)
        with np.errstate(divide="ignore", invalid="ignore"):
            a = np.where(D1 > 0, N1 / D1, np.nan)
            b = np.where(D0 > 0, N0 / D0, np.nan)
            dd = a - b
        dd = dd[np.isfinite(dd)]
        if len(dd) == 0:
            return {"ci95": [None, None], "p_le0": None}
        lo, hi = np.percentile(dd, [2.5, 97.5])
        return {"ci95": [float(lo), float(hi)], "p_le0": float((np.sum(dd <= 0) + 1) / (len(dd) + 1))}


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    qh = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q, qh
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    bh = pv[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        bh[i] = min(bh[i], bh[i + 1])
    bh = np.clip(bh, 0, 1)
    holm = np.minimum(1.0, pv[order] * (m - np.arange(m)))
    holm = np.maximum.accumulate(holm)
    ob = np.empty(m); oh = np.empty(m)
    ob[order] = bh; oh[order] = holm
    q[ok] = ob; qh[ok] = oh
    return q, qh


def decomposition_diag(e_book, m_ask, ask, hit, p_hat, book):
    """MM-absorbed vs orthogonal split diagnostics (FBQ-283 forensic replication)."""
    beta = ols_beta(m_ask, e_book)
    e_orth = e_book - beta * m_ask
    fee = fee_taker(ask)
    cost = ask + fee
    out = {
        "n": int(len(e_book)),
        "beta_ebook_on_markup": beta,
        "corr_ebook_markup": float(np.corrcoef(e_book, m_ask)[0, 1]) if np.std(m_ask) > 0 else None,
        "corr_eorth_markup": float(np.corrcoef(e_orth, m_ask)[0, 1]) if np.std(m_ask) > 0 else None,
        "r2_absorbed": float(np.corrcoef(e_book, m_ask)[0, 1] ** 2) if np.std(m_ask) > 0 else None,
        "mean_abs_ebook": float(np.mean(np.abs(e_book))),
        "mean_abs_absorbed": float(np.mean(np.abs(beta * m_ask))),
        "share_abs_absorbed": (float(np.mean(np.abs(beta * m_ask)) / np.mean(np.abs(e_book)))
                               if np.mean(np.abs(e_book)) > 0 else None),
        "ols_gap_on_ebook": {"intercept": ols_slope(e_book, m_ask)[0],
                             "slope": ols_slope(e_book, m_ask)[1]},
        "ols_gap_on_pos_ebook": {"intercept": ols_slope(np.clip(e_book, 0, None), m_ask)[0],
                                 "slope": ols_slope(np.clip(e_book, 0, None), m_ask)[1]},
        "ols_ebook_on_gap": {"intercept": ols_slope(m_ask, e_book)[0],
                             "slope": ols_slope(m_ask, e_book)[1]},
        "mean_p_hat": float(np.mean(p_hat)), "mean_book": float(np.mean(book)),
        "mean_ask": float(np.mean(ask)), "mean_markup": float(np.mean(m_ask)),
        "mean_ebook": float(np.mean(e_book)),
        "flat_roi_all": float(np.mean((hit - cost) / cost)),
        "frac_markup_zero": float(np.mean(np.abs(m_ask) < 1e-12)),
        "std_ebook": float(np.std(e_book)), "std_markup": float(np.std(m_ask)),
    }
    # deciles of apparent edge vs ask (FBQ-283 style)
    e_ask = p_hat - ask
    edges = np.quantile(e_ask, np.linspace(0, 1, 11))
    rows = []
    for i in range(10):
        lo_e, hi_e = edges[i], edges[i + 1]
        m = (e_ask >= lo_e) & (e_ask < hi_e) if i < 9 else (e_ask >= lo_e) & (e_ask <= hi_e)
        if m.sum() == 0:
            continue
        rows.append({"decile": i, "n": int(m.sum()), "hit_rate": float(hit[m].mean()),
                     "mean_p_hat": float(p_hat[m].mean()), "mean_ask": float(ask[m].mean()),
                     "mean_markup": float(m_ask[m].mean()), "mean_ebook": float(e_book[m].mean()),
                     "flat_roi_post_fee": float(np.mean((hit[m] - cost[m]) / cost[m]))})
    out["deciles_by_e_ask"] = rows
    return out


# =============================================================== main =========
def main():
    t_all = time.time()
    j215 = json.load(open(SRC215))
    sampler = GapSampler(j215)

    panel, fwd, verify = f220.build_panels()
    panel = panel.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    fwd = fwd.sort_values(["date", "gid"]).reset_index(drop=True)
    log("panel hist", len(panel), "fwd", len(fwd))
    assert not fwd["date"].astype(str).str[5:10].isin(["11-28", "11-29"]).any()

    fold_panels, fold_meta = build_fold_panels(panel, fwd)
    tr1, te1 = fold_panels["F1"]
    tr2, te2 = fold_panels["F2"]

    # ---------------- frozen stage-1 cache (row alignment proven by Brier) ----
    z = np.load(CACHE)
    stage1 = {k: np.asarray(z[k], float) for k in
              ("p_oof_F1", "p_te_F1", "p_oof_F2", "p_te_F2", "p_fwd")}
    assert len(stage1["p_oof_F1"]) == len(tr1) and len(stage1["p_te_F1"]) == len(te1)
    assert len(stage1["p_oof_F2"]) == len(tr2) and len(stage1["p_te_F2"]) == len(te2)
    assert len(stage1["p_fwd"]) == len(fwd)
    align = {"F1_oof_brier": f220.brier(stage1["p_oof_F1"], tr1["hit"].to_numpy(float)),
             "F1_te_brier": f220.brier(stage1["p_te_F1"], te1["hit"].to_numpy(float)),
             "F2_oof_brier": f220.brier(stage1["p_oof_F2"], tr2["hit"].to_numpy(float)),
             "F2_te_brier": f220.brier(stage1["p_te_F2"], te2["hit"].to_numpy(float)),
             "F3_brier": f220.brier(stage1["p_fwd"], fwd["hit"].to_numpy(float))}
    assert abs(align["F1_te_brier"] - STAGE1_BRIER["F1"]) < 1e-12, "F1 cache misaligned"
    assert abs(align["F2_te_brier"] - STAGE1_BRIER["F2"]) < 1e-12, "F2 cache misaligned"
    assert abs(align["F3_brier"] - STAGE1_BRIER["F3"]) < 1e-12, "F3 cache misaligned"
    assert abs(align["F1_oof_brier"] - STAGE1_OOF_BRIER["F1"]) < 1e-12
    assert abs(align["F2_oof_brier"] - STAGE1_OOF_BRIER["F2"]) < 1e-12
    log("stage1 cache row-alignment verified", align)

    # all-historical p_hat in FBQ-283 order (F1 train, F1 test, F2 test)
    hist_all = pd.concat([tr1, te1, te2], ignore_index=True)
    p_hist_all = np.concatenate([stage1["p_oof_F1"], stage1["p_te_F1"], stage1["p_te_F2"]])
    assert len(hist_all) == len(p_hist_all)
    assert str(hist_all["date"].max()) < str(fwd["date"].min()), "hist/fwd lookahead"

    FEATS_C = list(dict.fromkeys(["logit_p_hat", "logit_ask", "m_ask_logit", "m_ask_raw"]
                                 + list(f220.FEATURES)))
    feat = Featurizer(FEATS_C)

    fold_out, selection, fit_state, feat_state = {}, {}, {}, {}
    tests = []
    stress_metrics, stress_acc = {}, {}

    # ================================================= per-fold pipelines =====
    for fi, f in enumerate(FOLDS):
        fn = f["name"]
        tr, te = fold_panels[fn]
        t0 = time.time()
        log("=== fold", fn, "train", len(tr), "test", len(te))

        p_tr = stage1[f"p_oof_{fn}"]
        p_te = stage1[f"p_te_{fn}"]
        a_tr, y_tr, b_tr = raw_of(tr)
        a_te, y_te, b_te = raw_of(te)
        e_tr = p_tr - b_tr
        m_tr = a_tr - b_tr
        e_te = p_te - b_te
        m_te = a_te - b_te

        # ---- Model B beta -------------------------------------------------
        beta_oof_tr = expanding_beta(tr["date"].to_numpy(str), m_tr, e_tr)
        beta_final = ols_beta(m_tr, e_tr)
        e_orth_te = e_te - beta_final * m_te

        # ---- inner chronological validation --------------------------------
        fit_df, val_df, inner_rule = inner_split(tr, fn)
        key_tr = (tr["date"].astype(str) + "|" + tr["gid"].astype(str) + "|"
                  + tr["leg_id"].astype(str))
        key_fit = set(fit_df["date"].astype(str) + "|" + fit_df["gid"].astype(str) + "|"
                      + fit_df["leg_id"].astype(str))
        is_fit = np.asarray(key_tr.isin(key_fit))
        is_val = ~is_fit
        assert is_fit.sum() == len(fit_df)
        assert str(tr.loc[is_fit, "date"].max()) <= str(tr.loc[is_val, "date"].min())
        log("inner split:", inner_rule, "| fit", int(is_fit.sum()), "val", int(is_val.sum()))

        p_fit, p_val = p_tr[is_fit], p_tr[is_val]
        a_fit, a_val = a_tr[is_fit], a_tr[is_val]
        y_fit, y_val = y_tr[is_fit], y_tr[is_val]
        m_fit, m_val = m_tr[is_fit], m_tr[is_val]
        e_fit, e_val = e_tr[is_fit], e_tr[is_val]
        beta_inner = ols_beta(m_fit, e_fit)
        # chronological OOF beta on the validation block (strictly prior rows only)
        beta_val = expanding_beta(tr.loc[is_val, "date"].to_numpy(str), m_val, e_val)
        e_orth_val = e_val - beta_val * m_val

        def rule_B(e_orth, ask, tau):
            return (e_orth > tau + fee_taker(ask)).astype(float)

        # ---- Model B tau selection ----------------------------------------
        tau_B, tau_B_tab = None, []
        best = None
        for tau in TAU_GRID:
            pol = policy_arrays(a_val, y_val, rule_B(e_orth_val, a_val, tau))
            sc = mean_daily_lw(val_df["date"], pol["lr"])
            row = {"tau": tau, "inner_mean_daily_lw": sc, "n_bets": int(round(pol["act"].sum())),
                   "inner_roi": (float(pol["profit"].sum() / pol["f"].sum())
                                 if pol["f"].sum() > 0 else None)}
            tau_B_tab.append(row)
            key = (sc, -abs(tau))
            if best is None or key > best[0]:
                best = (key, tau)
        tau_B = best[1]

        # ---- Model C: ask-anchored residual probability models -------------
        X_all = feat.raw(tr, p_tr)
        X_fit, X_val = X_all[is_fit], X_all[is_val]
        off_fit = logit(np.clip(a_fit, 1e-4, 1 - 1e-4))
        off_val = logit(np.clip(a_val, 1e-4, 1 - 1e-4))
        Z_fit = feat.fit(X_fit)
        Z_val = feat.transform(X_val)

        mz_in = fit_lgbm_offset(X_fit, y_fit, off_fit, SEED + 10 * fi + 1)
        w_in = fit_offset_logistic(Z_fit, y_fit, off_fit, lam=LOGIT_LAM)
        pv_lgb = pred_lgbm_offset(mz_in, X_val, off_val)
        pv_log = pred_offset_logistic(w_in, Z_val, off_val)
        del mz_in, w_in, Z_fit, Z_val

        ll_lgb = float(np.mean(ll_row(pv_lgb, y_val)))
        ll_log = float(np.mean(ll_row(pv_log, y_val)))
        br_lgb = float(np.mean((pv_lgb - y_val) ** 2))
        br_log = float(np.mean((pv_log - y_val) ** 2))
        c_variant = "lgbm" if ll_lgb <= ll_log else "logit"
        log("inner-val logloss lgbm %.6f logit %.6f -> %s" % (ll_lgb, ll_log, c_variant))

        def pick_tau(prob_val, tag):
            best_t = None; tab = []
            for tau in TAU_GRID:
                act = (prob_val > a_val + fee_taker(a_val) + tau).astype(float)
                pol = policy_arrays(a_val, y_val, act)
                sc = mean_daily_lw(val_df["date"], pol["lr"])
                tab.append({"tau": tau, "inner_mean_daily_lw": sc,
                            "n_bets": int(round(pol["act"].sum())),
                            "inner_roi": (float(pol["profit"].sum() / pol["f"].sum())
                                          if pol["f"].sum() > 0 else None)})
                key = (sc, -abs(tau))
                if best_t is None or key > best_t[0]:
                    best_t = (key, tau)
            return best_t[1], tab

        tau_C_lgb, tab_C_lgb = pick_tau(pv_lgb, "lgbm")
        tau_C_log, tab_C_log = pick_tau(pv_log, "logit")
        tau_C = tau_C_lgb if c_variant == "lgbm" else tau_C_log
        pc_val = pv_lgb if c_variant == "lgbm" else pv_log

        # ---- Model D: ask-markup toxicity veto quantiles -------------------
        q_uncond = {q: float(np.quantile(m_fit, q)) for q in (0.75, 0.85)}
        pos = m_fit[m_fit > 0]
        q_pos = {q: (float(np.quantile(pos, q)) if len(pos) > 50 else float("nan"))
                 for q in (0.75, 0.85)}
        d_specs, seen = [], {}
        for label, qv in (("D_q75", q_uncond[0.75]), ("D_q85", q_uncond[0.85]),
                          ("D_posq75", q_pos[0.75]), ("D_posq85", q_pos[0.85])):
            if not np.isfinite(qv):
                continue
            rk = round(float(qv), 9)
            if rk in seen:
                seen[rk]["aliases"].append(label)
                continue
            spec = {"label": label, "q": float(qv), "aliases": [label],
                    "kind": "unconditional" if label.startswith("D_q") else "positive-markup"}
            seen[rk] = spec
            d_specs.append(spec)

        best_D, d_tab = None, []
        for spec in d_specs:
            act = ((pc_val > a_val + fee_taker(a_val) + tau_C) & (m_val <= spec["q"])).astype(float)
            pol = policy_arrays(a_val, y_val, act)
            sc = mean_daily_lw(val_df["date"], pol["lr"])
            d_tab.append({"label": spec["label"], "q": spec["q"], "aliases": spec["aliases"],
                          "inner_mean_daily_lw": sc, "n_bets": int(round(pol["act"].sum())),
                          "inner_roi": (float(pol["profit"].sum() / pol["f"].sum())
                                        if pol["f"].sum() > 0 else None)})
            key = (sc, -spec["q"])
            if best_D is None or key > best_D[0]:
                best_D = (key, spec)
        d_selected = best_D[1]

        # ---- refit Model C on the full train fold --------------------------
        Z_tr = feat.fit(X_all)
        off_tr = logit(np.clip(a_tr, 1e-4, 1 - 1e-4))
        mz_tr = fit_lgbm_offset(X_all, y_tr, off_tr, SEED + 10 * fi + 2)
        w_tr = fit_offset_logistic(Z_tr, y_tr, off_tr, lam=LOGIT_LAM)
        feat_state[fn] = feat.state()
        del Z_tr, X_all

        X_te = feat.raw(te, p_te)
        Z_te = feat.transform(X_te)
        off_te = logit(np.clip(a_te, 1e-4, 1 - 1e-4))
        pc_lgb_te = pred_lgbm_offset(mz_tr, X_te, off_te)
        pc_log_te = pred_offset_logistic(w_tr, Z_te, off_te)
        pc_te = pc_lgb_te if c_variant == "lgbm" else pc_log_te
        del X_te, Z_te

        # ---- inner-val candidate scores ------------------------------------
        inner_scores = {
            "A_baseline": mean_daily_lw(val_df["date"], policy_arrays(
                a_val, y_val, (p_val > a_val + fee_taker(a_val)).astype(float))["lr"]),
            "B_ortho": mean_daily_lw(val_df["date"], policy_arrays(
                a_val, y_val, rule_B(e_orth_val, a_val, tau_B))["lr"]),
            "C_lgbm": mean_daily_lw(val_df["date"], policy_arrays(
                a_val, y_val, (pv_lgb > a_val + fee_taker(a_val) + tau_C_lgb).astype(float))["lr"]),
            "C_logit": mean_daily_lw(val_df["date"], policy_arrays(
                a_val, y_val, (pv_log > a_val + fee_taker(a_val) + tau_C_log).astype(float))["lr"]),
        }
        for spec in d_specs:
            act = ((pc_val > a_val + fee_taker(a_val) + tau_C) & (m_val <= spec["q"])).astype(float)
            inner_scores[spec["label"]] = mean_daily_lw(val_df["date"],
                                                        policy_arrays(a_val, y_val, act)["lr"])
        cand_keys = [k for k in inner_scores if k != "A_baseline"]
        selected_key = max(cand_keys, key=lambda k: inner_scores[k])
        log("inner scores", {k: round(v, 6) for k, v in inner_scores.items()},
            "-> selected", selected_key)

        # ---------------- assemble OOS policies ------------------------------
        fee_te = fee_taker(a_te)
        models_te = {
            "A_baseline": {"prob": p_te, "act": (p_te > a_te + fee_te).astype(float)},
            "B_ortho": {"prob": p_te, "act": (e_orth_te > tau_B + fee_te).astype(float)},
            "C_lgbm": {"prob": pc_lgb_te,
                       "act": (pc_lgb_te > a_te + fee_te + tau_C_lgb).astype(float)},
            "C_logit": {"prob": pc_log_te,
                        "act": (pc_log_te > a_te + fee_te + tau_C_log).astype(float)},
        }
        for spec in d_specs:
            models_te[spec["label"]] = {
                "prob": pc_te,
                "act": ((pc_te > a_te + fee_te + tau_C) & (m_te <= spec["q"])).astype(float)}
        models_te["selected"] = {"prob": models_te[selected_key]["prob"],
                                 "act": models_te[selected_key]["act"].copy(),
                                 "source": selected_key}

        model_metrics = {}
        for key, mm in models_te.items():
            pol = policy_arrays(a_te, y_te, mm["act"])
            met = summarize(te["date"], pol["lr"], pol["f"], pol["profit"], pol["act"])
            met["roi_maker"] = maker_roi(pol["f"], a_te, y_te)
            met["brier"] = float(np.mean((mm["prob"] - y_te) ** 2))
            met["logloss"] = float(np.mean(ll_row(mm["prob"], y_te)))
            mm["pol"] = pol
            model_metrics[key] = met
            log("  ", fn, key, "bets", met["n_bets"], "roi",
                None if met["fee_adjusted_roi"] is None else round(met["fee_adjusted_roi"], 5))

        fold_out[fn] = {
            "models": models_te, "metrics": model_metrics,
            "beta_diag": {"beta_final_full_train": beta_final,
                          "beta_oof_mean": float(np.mean(beta_oof_tr)),
                          "beta_oof_std": float(np.std(beta_oof_tr)),
                          "beta_oof_first": float(beta_oof_tr[0]),
                          "beta_oof_last": float(beta_oof_tr[-1]),
                          "beta_inner_fit": beta_inner, "beta_val_oof_mean": float(np.mean(beta_val)),
                          "corr_ebook_markup": float(np.corrcoef(e_tr, m_tr)[0, 1]),
                          "frac_train_markup_zero": float(np.mean(np.abs(m_tr) < 1e-12)),
                          "mean_train_markup": float(np.mean(m_tr)),
                          "std_train_markup": float(np.std(m_tr))},
            "decomposition_test": decomposition_diag(e_te, m_te, a_te, y_te, p_te, b_te),
            "tau_B": tau_B, "tau_B_table": tau_B_tab,
            "tau_C": tau_C, "tau_C_lgb": tau_C_lgb, "tau_C_log": tau_C_log,
            "tau_C_table_lgb": tab_C_lgb, "tau_C_table_log": tab_C_log,
            "c_variant": c_variant,
            "c_variant_inner": {"lgbm_logloss": ll_lgb, "logit_logloss": ll_log,
                                "lgbm_brier": br_lgb, "logit_brier": br_log},
            "d_specs": d_specs, "d_table": d_tab, "d_selected": d_selected,
            "inner_rule": inner_rule, "inner_scores": inner_scores,
            "selected_key": selected_key,
            "quantiles": {"uncond_q75": q_uncond[0.75], "uncond_q85": q_uncond[0.85],
                          "pos_q75": q_pos[0.75], "pos_q85": q_pos[0.85],
                          "n_fit_markup_positive": int((m_fit > 0).sum()),
                          "n_fit": int(len(m_fit)),
                          "frac_fit_markup_zero": float(np.mean(np.abs(m_fit) < 1e-12))},
            "n_fit": int(is_fit.sum()), "n_val": int(is_val.sum()),
        }
        fit_state[fn] = {"mz": mz_tr, "w": w_tr, "c_variant": c_variant,
                         "tau_C": tau_C, "tau_C_lgb": tau_C_lgb, "tau_C_log": tau_C_log,
                         "tau_B": tau_B, "beta": beta_final,
                         "d_q": {s["label"]: s["q"] for s in d_specs},
                         "selected_key": selected_key}
        selection[fn] = {"selected_key": selected_key, "tau_B": tau_B, "tau_C": tau_C,
                         "c_variant": c_variant, "d_selected": d_selected["label"],
                         "d_q": d_selected["q"], "inner_scores": inner_scores,
                         "inner_rule": inner_rule}
        del mz_tr, w_tr
        log("fold", fn, "done in", round(time.time() - t0, 1), "s")

    # ============================================ F3 zero-refit real asks =====
    log("=== F3 zero-refit real asks")
    a_f, y_f, b_f = raw_of(fwd)
    p_f = stage1["p_fwd"]
    e_f = p_f - b_f
    m_f = a_f - b_f

    hist_m, hist_e, hist_y, hist_a = [], [], [], []
    for d_, p_ in ((tr1, stage1["p_oof_F1"]), (te1, stage1["p_te_F1"]),
                   (te2, stage1["p_te_F2"])):
        aa, yy, bb = raw_of(d_)
        hist_m.append(aa - bb); hist_e.append(p_ - bb); hist_y.append(yy); hist_a.append(aa)
    m_hist = np.concatenate(hist_m); e_hist = np.concatenate(hist_e)
    y_hist = np.concatenate(hist_y); a_hist = np.concatenate(hist_a)
    beta_f3 = ols_beta(m_hist, e_hist)
    beta_f3_oof = expanding_beta(hist_all["date"].to_numpy(str), m_hist, e_hist)
    e_orth_f = e_f - beta_f3 * m_f

    sel2 = selection["F2"]
    fit2 = fit_state["F2"]
    tau_B_f3, tau_C_f3, cvar_f3 = sel2["tau_B"], sel2["tau_C"], sel2["c_variant"]
    dsel_label = sel2["d_selected"]

    # F3 D thresholds: recomputed on ALL strictly-prior historical markup rows
    pos_hist = m_hist[m_hist > 0]
    q_f3 = {"uncond_q75": float(np.quantile(m_hist, 0.75)),
            "uncond_q85": float(np.quantile(m_hist, 0.85)),
            "pos_q75": float(np.quantile(pos_hist, 0.75)),
            "pos_q85": float(np.quantile(pos_hist, 0.85))}
    q_f3_by_label = {"D_q75": q_f3["uncond_q75"], "D_q85": q_f3["uncond_q85"],
                     "D_posq75": q_f3["pos_q75"], "D_posq85": q_f3["pos_q85"]}
    # F3 D cells reuse the F2-selected label set (thresholds recomputed on all
    # strictly-prior historical markup rows)
    d_specs_f3 = [dict(s) for s in fold_out["F2"]["d_specs"]]
    for s in d_specs_f3:
        s["q"] = float(q_f3_by_label[s["label"]])
        s["aliases_f3"] = [s["label"]]
    d_q_f3_selected = float(q_f3_by_label[dsel_label])

    X_f_hist = feat.raw(hist_all, p_hist_all)
    off_hist = logit(np.clip(a_hist, 1e-4, 1 - 1e-4))
    Z_hist = feat.fit(X_f_hist)
    mz_f3 = fit_lgbm_offset(X_f_hist, y_hist, off_hist, SEED + 777)
    w_f3 = fit_offset_logistic(Z_hist, y_hist, off_hist, lam=LOGIT_LAM)
    feat_state["F3"] = feat.state()
    del Z_hist, X_f_hist

    X_f = feat.raw(fwd, p_f)
    Z_f = feat.transform(X_f)
    off_f = logit(np.clip(a_f, 1e-4, 1 - 1e-4))
    pc_lgb_f = pred_lgbm_offset(mz_f3, X_f, off_f)
    pc_log_f = pred_offset_logistic(w_f3, Z_f, off_f)
    pc_f = pc_lgb_f if cvar_f3 == "lgbm" else pc_log_f
    del X_f, Z_f, mz_f3, w_f3

    fee_f = fee_taker(a_f)
    tau_C_lgb_f3, tau_C_log_f3 = fit2["tau_C_lgb"], fit2["tau_C_log"]
    models_f3 = {
        "A_baseline": {"prob": p_f, "act": (p_f > a_f + fee_f).astype(float)},
        "B_ortho": {"prob": p_f, "act": (e_orth_f > tau_B_f3 + fee_f).astype(float)},
        "C_lgbm": {"prob": pc_lgb_f,
                   "act": (pc_lgb_f > a_f + fee_f + tau_C_lgb_f3).astype(float)},
        "C_logit": {"prob": pc_log_f,
                    "act": (pc_log_f > a_f + fee_f + tau_C_log_f3).astype(float)},
    }
    for spec in d_specs_f3:
        models_f3[spec["label"]] = {
            "prob": pc_f,
            "act": ((pc_f > a_f + fee_f + tau_C_f3) & (m_f <= spec["q"])).astype(float)}
    src_f3 = sel2["selected_key"]
    models_f3["selected"] = {"prob": models_f3[src_f3]["prob"],
                             "act": models_f3[src_f3]["act"].copy(), "source": src_f3}

    f3_metrics = {}
    for key, mm in models_f3.items():
        pol = policy_arrays(a_f, y_f, mm["act"])
        met = summarize(fwd["date"], pol["lr"], pol["f"], pol["profit"], pol["act"])
        met["roi_maker"] = maker_roi(pol["f"], a_f, y_f)
        met["brier"] = float(np.mean((mm["prob"] - y_f) ** 2))
        met["logloss"] = float(np.mean(ll_row(mm["prob"], y_f)))
        mm["pol"] = pol
        f3_metrics[key] = met
        log("  F3", key, "bets", met["n_bets"], "roi",
            None if met["fee_adjusted_roi"] is None else round(met["fee_adjusted_roi"], 5))

    fold_out["F3"] = {
        "models": models_f3, "metrics": f3_metrics,
        "beta_diag": {"beta_f3_full_hist": beta_f3,
                      "beta_f3_oof_mean": float(np.mean(beta_f3_oof)),
                      "beta_f3_oof_std": float(np.std(beta_f3_oof))},
        "decomposition_test": decomposition_diag(e_f, m_f, a_f, y_f, p_f, b_f),
        "tau_B": tau_B_f3, "tau_C": tau_C_f3, "c_variant": cvar_f3,
        "tau_C_lgb": tau_C_lgb_f3, "tau_C_log": tau_C_log_f3,
        "d_specs": d_specs_f3, "d_selected_label": dsel_label,
        "d_q_f3": q_f3, "d_q_f3_selected": d_q_f3_selected, "quantiles": q_f3,
        "selected_key": src_f3, "selection_source": "F2 (strictly prior to F3)",
        "n": int(len(fwd)),
        "by_sport": {k: int(v) for k, v in fwd["sport"].value_counts().items()},
        "stage1_brier": f220.brier(p_f, y_f),
        "C_brier": float(np.mean((pc_f - y_f) ** 2)),
        "stage1_logloss": float(np.mean(ll_row(p_f, y_f))),
        "C_logloss": float(np.mean(ll_row(pc_f, y_f))),
    }

    # =============================================== ask-gap injected stress ==
    log("=== ask-gap injected F1/F2 stress")
    for fi, f in enumerate(FOLDS):
        fn = f["name"]
        _, te = fold_panels[fn]
        st = fit_state[fn]
        feat.set_state(feat_state[fn])
        a_te, y_te, b_te = raw_of(te)
        p_te = stage1[f"p_te_{fn}"]
        rng = np.random.default_rng(SEED + 5000 + fi)
        draws = sampler.draws(b_te, K_STRESS, rng)
        acc = {}
        for k in range(K_STRESS):
            ask_s = np.clip(b_te + draws[k], 0.01, 0.99)
            fee_s = fee_taker(ask_s)
            m_s = ask_s - b_te
            e_s = p_te - b_te
            e_orth_s = e_s - st["beta"] * m_s
            te_s = te.copy()
            te_s["ask"] = ask_s.astype(np.float32)
            Xs = feat.raw(te_s, p_te)
            Zs = feat.transform(Xs)
            off_s = logit(np.clip(ask_s, 1e-4, 1 - 1e-4))
            pc_lgb_s = pred_lgbm_offset(st["mz"], Xs, off_s)
            pc_log_s = pred_offset_logistic(st["w"], Zs, off_s)
            pc_s = pc_lgb_s if st["c_variant"] == "lgbm" else pc_log_s
            del Xs, Zs
            acts = {
                "A_baseline": (p_te > ask_s + fee_s).astype(float),
                "B_ortho": (e_orth_s > st["tau_B"] + fee_s).astype(float),
                "C_lgbm": (pc_lgb_s > ask_s + fee_s + st["tau_C_lgb"]).astype(float),
                "C_logit": (pc_log_s > ask_s + fee_s + st["tau_C_log"]).astype(float),
            }
            for spec_label, q in st["d_q"].items():
                acts[spec_label] = ((pc_s > ask_s + fee_s + st["tau_C"])
                                    & (m_s <= q)).astype(float)
            acts["selected"] = acts[st["selected_key"]].copy()
            for name, act in acts.items():
                pol = policy_arrays(ask_s, y_te, act)
                cost_m = ask_s + fee_maker(ask_s)
                r_m = (y_te - cost_m) / cost_m
                profit_m = act * FLAT_F * r_m
                a_ = acc.setdefault(name, [np.zeros(len(te)), np.zeros(len(te)),
                                           np.zeros(len(te)), np.zeros(len(te)),
                                           np.zeros(len(te))])
                a_[0] += pol["lr"] / K_STRESS
                a_[1] += pol["f"] / K_STRESS
                a_[2] += pol["profit"] / K_STRESS
                a_[3] += pol["act"] / K_STRESS
                a_[4] += profit_m / K_STRESS
        stress_metrics[fn] = {}
        for name, (lr, f_, pr, act, pr_m) in acc.items():
            met = summarize(te["date"], lr, f_, pr, act)
            stake = float(np.sum(f_))
            met["roi_maker"] = (float(np.sum(pr_m) / stake) if stake > 0 else None)
            stress_metrics[fn][name] = met
            stress_acc[(fn, name)] = (lr, f_, pr, act)
            log("  stress", fn, name, "bets", met["n_bets"], "roi",
                None if met["fee_adjusted_roi"] is None else round(met["fee_adjusted_roi"], 5))

    # ================================================= bootstrap tests ========
    log("=== bootstrap tests")
    mode_data = {"F1": fold_panels["F1"][1], "F2": fold_panels["F2"][1], "F3": fwd}
    clusters = {}
    for mi, (mk, df_) in enumerate(mode_data.items()):
        clusters[mk] = {"date": Cluster(df_["date"].to_numpy(str), seed=SEED + 100 + mi),
                        "gid": Cluster(df_["gid"].to_numpy(str), seed=SEED + 200 + mi)}

    model_keys = []
    for mk in ("F1", "F2", "F3"):
        for k in fold_out[mk]["models"]:
            if k not in model_keys:
                model_keys.append(k)
    log("model keys", model_keys)

    def add_single(mk, key):
        mm = fold_out[mk]["models"].get(key)
        if mm is None:
            return
        met = fold_out[mk]["metrics"][key]
        pol = mm["pol"]
        for clname in ("date", "gid"):
            cb = clusters[mk][clname]
            if met["fee_adjusted_roi"] is not None:
                c = cb.ratio_ci(pol["profit"], pol["f"])
                tests.append({"test": f"{key}|{mk}|roi_gt0|{clname}", "policy": key, "mode": mk,
                              "metric": "roi", "cluster": clname,
                              "est": met["fee_adjusted_roi"], "ci95": c["ci95"], "p": c["p_le0"]})
            c2 = cb.mean_ci(pol["lr"])
            tests.append({"test": f"{key}|{mk}|lw_gt0|{clname}", "policy": key, "mode": mk,
                          "metric": "lw", "cluster": clname,
                          "est": met["mean_daily_log_growth"], "ci95": c2["ci95"], "p": c2["p_le0"]})

    for mk in ("F1", "F2", "F3"):
        for key in model_keys:
            add_single(mk, key)

    for mk in ("F1", "F2", "F3"):
        y_m = mode_data[mk]["hit"].to_numpy(float)
        bpol = fold_out[mk]["models"]["A_baseline"]["pol"]
        b_ll = ll_row(fold_out[mk]["models"]["A_baseline"]["prob"], y_m)
        for key in model_keys:
            if key == "A_baseline":
                continue
            mm = fold_out[mk]["models"].get(key)
            if mm is None:
                continue
            met_k = fold_out[mk]["metrics"][key]
            met_a = fold_out[mk]["metrics"]["A_baseline"]
            for clname in ("date", "gid"):
                cb = clusters[mk][clname]
                if met_k["fee_adjusted_roi"] is not None and met_a["fee_adjusted_roi"] is not None:
                    c = cb.paired_ratio_diff_ci(mm["pol"]["profit"], mm["pol"]["f"],
                                                bpol["profit"], bpol["f"])
                    tests.append({"test": f"{key}|{mk}|roi_vs_A|{clname}", "policy": key,
                                  "baseline": "A_baseline", "mode": mk, "metric": "roi",
                                  "cluster": clname,
                                  "est": met_k["fee_adjusted_roi"] - met_a["fee_adjusted_roi"],
                                  "ci95": c["ci95"], "p": c["p_le0"]})
                c2 = cb.mean_ci(mm["pol"]["lr"] - bpol["lr"])
                tests.append({"test": f"{key}|{mk}|lw_vs_A|{clname}", "policy": key,
                              "baseline": "A_baseline", "mode": mk, "metric": "lw",
                              "cluster": clname,
                              "est": met_k["mean_daily_log_growth"] - met_a["mean_daily_log_growth"],
                              "ci95": c2["ci95"], "p": c2["p_le0"]})
                d_ll = b_ll - ll_row(mm["prob"], y_m)
                c3 = cb.mean_ci(d_ll)
                tests.append({"test": f"{key}|{mk}|logloss_vs_A|{clname}", "policy": key,
                              "baseline": "A_baseline", "mode": mk, "metric": "logloss",
                              "cluster": clname, "est": float(np.mean(d_ll)),
                              "ci95": c3["ci95"], "p": c3["p_le0"]})

    stress_clusters = {mk: {"date": Cluster(mode_data[mk]["date"].to_numpy(str),
                                            seed=SEED + 700 + i),
                            "gid": Cluster(mode_data[mk]["gid"].to_numpy(str),
                                           seed=SEED + 800 + i)}
                       for i, mk in enumerate(("F1", "F2"))}
    for mk in ("F1", "F2"):
        for name, met in stress_metrics[mk].items():
            if met["fee_adjusted_roi"] is None:
                continue
            lr, f_, pr, _ = stress_acc[(mk, name)]
            for clname, cb in stress_clusters[mk].items():
                c = cb.ratio_ci(pr, f_)
                tests.append({"test": f"{name}|{mk}_stress|roi_gt0|{clname}", "policy": name,
                              "mode": f"{mk}_stress", "metric": "roi", "cluster": clname,
                              "est": met["fee_adjusted_roi"], "ci95": c["ci95"],
                              "p": c["p_le0"]})

    pvals = [t["p"] if t["p"] is not None else np.nan for t in tests]
    q_bh, q_holm = bh_holm(pvals)
    for t, qb, qh in zip(tests, q_bh, q_holm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    tmap = {t["test"]: t for t in tests}
    mult = {"n_tests": len(tests),
            "min_p": float(np.nanmin(pvals)) if np.isfinite(pvals).any() else None,
            "min_q_bh": float(np.nanmin(q_bh)) if np.isfinite(q_bh).any() else None,
            "min_q_holm": float(np.nanmin(q_holm)) if np.isfinite(q_holm).any() else None,
            "n_bh_sig": int(np.nansum(q_bh <= 0.05)) if np.isfinite(q_bh).any() else 0,
            "n_holm_sig": int(np.nansum(q_holm <= 0.05)) if np.isfinite(q_holm).any() else 0,
            "family": ("FULL logged family, corrected jointly (never subset-local): "
                       "roi/lw > 0 (date+gid) x every policy x F1/F2/F3; paired "
                       "roi/lw/logloss vs Model A (date+gid) x every non-baseline policy x "
                       "F1/F2/F3; stress roi>0 (date+gid) x every stress policy x F1/F2."),
            "tests": tests}
    log("tests", len(tests), "min p", mult["min_p"], "min BH", mult["min_q_bh"],
        "min Holm", mult["min_q_holm"])

    # ======================================================== gates ===========
    def gate_fold(mk, key):
        out = {}
        for metric in ("roi", "lw"):
            for cl in ("date", "gid"):
                tt = tmap.get(f"{key}|{mk}|{metric}_gt0|{cl}")
                out[f"{metric}_{cl}"] = {
                    "est": None if tt is None else tt["est"],
                    "ci95": None if tt is None else tt["ci95"],
                    "q_bh": None if tt is None else tt["q_bh"],
                    "p": None if tt is None else tt["p"],
                    "pass": bool(tt and tt["ci95"][0] is not None and tt["ci95"][0] > 0
                                 and tt["q_bh"] is not None and tt["q_bh"] <= 0.05)}
        out["pass_all"] = all(out[f"{m}_{c}"]["pass"] for m in ("roi", "lw")
                              for c in ("date", "gid"))
        return out

    gates = {}
    for mk in ("F1", "F2", "F3"):
        gates[mk] = gate_fold(mk, "selected")
        gates[mk]["source_policy"] = fold_out[mk]["models"]["selected"].get("source")

    edge_f1f2 = bool(gates["F1"]["pass_all"] and gates["F2"]["pass_all"])
    f3_roi = fold_out["F3"]["metrics"]["selected"]["fee_adjusted_roi"]
    f3_t = tmap.get("selected|F3|roi_gt0|date")
    f3_ci_pos = bool(f3_t and f3_t["ci95"][0] is not None and f3_t["ci95"][0] > 0)
    edge_pass = bool(edge_f1f2 and f3_roi is not None and f3_roi > 0 and f3_ci_pos)

    dep = {}
    for mk in ("F1", "F2", "F3"):
        for metric in ("roi", "logloss"):
            tt = tmap.get(f"selected|{mk}|{metric}_vs_A|date")
            dep[f"{mk}_{metric}"] = {
                "est": None if tt is None else tt["est"],
                "ci95": None if tt is None else tt["ci95"],
                "q_bh": None if tt is None else tt["q_bh"],
                "p": None if tt is None else tt["p"],
                "pass": bool(tt and tt["ci95"][0] is not None and tt["ci95"][0] > 0
                             and tt["q_bh"] is not None and tt["q_bh"] <= 0.05)}
    roi_imp_ok = bool(dep["F1_roi"]["pass"] and dep["F2_roi"]["pass"])
    ll_imp_ok = bool(dep["F1_logloss"]["pass"] and dep["F2_logloss"]["pass"])
    non_degrade = True
    for mk in ("F1", "F2"):
        r_sel = fold_out[mk]["metrics"]["selected"]["fee_adjusted_roi"]
        r_A = fold_out[mk]["metrics"]["A_baseline"]["fee_adjusted_roi"]
        non_degrade = bool(non_degrade and r_sel is not None and r_A is not None
                           and r_sel >= r_A - 1e-9)
    f3_imp = tmap.get("selected|F3|roi_vs_A|date")
    f3_improve_ok = bool(dep["F3_roi"]["pass"])
    deployable = bool((roi_imp_ok or ll_imp_ok) and non_degrade
                      and ((f3_roi is not None and f3_roi >= 0) or f3_improve_ok))
    verdict = "EDGE" if edge_pass else ("DEPLOYABLE FIX" if deployable else "NO EDGE")

    gate = {"selected_policy_source": {mk: fold_out[mk]["models"]["selected"].get("source")
                                       for mk in ("F1", "F2", "F3")},
            "F1": gates["F1"], "F2": gates["F2"], "F3": gates["F3"],
            "edge_f1f2_only": edge_f1f2,
            "f3_selected_roi": f3_roi, "f3_selected_roi_date_test": f3_t,
            "f3_roi_ci_gt0": f3_ci_pos,
            "f3_improvement_test": f3_imp,
            "improvement_vs_A": dep,
            "roi_improvement_both_folds": roi_imp_ok,
            "logloss_improvement_both_folds": ll_imp_ok,
            "no_roi_degradation_f1f2": non_degrade,
            "f3_improvement_pass": f3_improve_ok,
            "EDGE": edge_pass, "DEPLOYABLE_FIX": deployable,
            "edge_gate_note": ("EDGE requires positive post-fee ROI in F1 and F2 with "
                               "date- and gid-clustered 95% CI > 0 and BH q <= 0.05 "
                               "(edge_f1f2_only) AND positive F3 Dec-2026 real-ask ROI with "
                               "date CI > 0, because the FBQ-294 hypothesis is specifically "
                               "about recovering F3 real-ask ROI."),
            "deployable_gate_note": ("DEPLOYABLE FIX requires a statistically significant "
                                     "paired OOS improvement over Model A in BOTH F1 and F2 "
                                     "(BH q <= 0.05, date-clustered) with no ROI degradation, "
                                     "plus F3 ROI >= 0 or a significant F3 improvement.")}

    payload = {
        "study_id": STUDY,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "hypothesis": ("Decomposing model edge e_book = p_hat - p_book into the component "
                       "predictable from the observed ask markup m_ask = p_ask - p_book and a "
                       "strictly orthogonal residual e_orth = e_book - beta*m_ask (and/or an "
                       "ask-anchored residual model with init_score = logit(ask) plus an "
                       "explicit m_ask feature) filters out public signal already priced by "
                       "Kalshi market makers and recovers positive real-ask ROI on F3 "
                       "Dec-2026 and ask-gap-injected F1/F2."),
        "data_note": ("Read-only derived parquets fs_parlay_legs.parquet / "
                      "fs_parlay_forward_legs.parquet via the frozen FBQ-220 builder; frozen "
                      "FBQ-283 stage-1 stack cache (row alignment proven by exact Brier "
                      "fingerprint match); FBQ-215 gap sampler for the injected-ask stress. "
                      "No SQLite opened, no network, no betting APIs, no secrets."),
        "design": {
            "folds": "F1 2023-24 -> 2024-25; F2 2023-24+2024-25 -> 2025-26; F3 zero-refit Dec-2026 real asks",
            "inner_selection": ("strictly chronological block inside each train fold; every "
                                "tau / quantile / variant choice uses inner_val only; F3 reuses "
                                "the F2 selection (strictly prior)"),
            "tau_grid": TAU_GRID, "flat_stake": FLAT_F,
            "taker_fee": "ceil(0.07*p*(1-p)*100)/100",
            "maker_fee": "ceil(0.0175*p*(1-p)*100)/100",
            "bootstrap": f"B={B_BOOT} date- and gid-clustered percentile",
            "multiplicity": "Benjamini-Hochberg + Holm over the FULL logged family",
            "models": {
                "A": "p_hat > ask + fee_taker(ask)",
                "B": "e_orth = e_book - beta*m_ask; e_orth > tau + fee; beta chronological-OOF "
                     "on the train panel for in-train evaluation, full-train OLS applied OOS",
                "C": "LightGBM / L2 offset-logistic, init_score = logit(ask), features "
                     "logit(ask), m_ask_logit, m_ask_raw, logit(p_hat) + FBQ-220 BASE+FCOLS, BCE",
                "D": "C + abstain when m_ask exceeds a train markup quantile"},
            "stress": f"K={K_STRESS} FBQ-215 edge-independent gap draws on F1/F2 test asks",
        },
        "panel": {"historical_rows": int(len(panel)), "forward_rows": int(len(fwd)),
                  "historical_by_sport_season": {f"{k[0]}|{k[1]}": int(v) for k, v in
                                                 panel.groupby(["sport", "season"]).size().items()},
                  "forward_by_sport": {k: int(v) for k, v in fwd["sport"].value_counts().items()},
                  "verify": verify},
        "stage1_alignment": align,
        "folds": fold_meta,
        "book_proxy": ("historical `fair` (ask == fair on 96.7-97.4% of historical rows, "
                       "price_source = translated_main_fair); F3 `p_prior = f_p_model` because "
                       "raw forward fair == ask on 100% of rows — identical to the FBQ-283 "
                       "raw_arrays convention that produced the 0.5057 quoted correlation."),
        "selection": selection,
        "fold_results": {k: {kk: v.get(kk) for kk in
                             ("metrics", "beta_diag", "decomposition_test", "tau_B",
                              "tau_C", "tau_C_lgb", "tau_C_log", "c_variant",
                              "c_variant_inner", "d_specs", "d_table", "d_selected",
                              "quantiles", "inner_rule", "inner_scores", "selected_key",
                              "tau_B_table", "tau_C_table_lgb", "tau_C_table_log",
                              "selection_source", "n", "by_sport", "stage1_brier",
                              "C_brier", "stage1_logloss", "C_logloss", "d_q_f3",
                              "d_q_f3_selected")}
                         for k, v in fold_out.items()},
        "stress": stress_metrics,
        "multiplicity": mult,
        "gate": gate,
        "verdict": verdict,
        "elapsed_min": round((time.time() - t_all) / 60.0, 1),
    }
    write_json(payload, OUT_JSON)
    log("json written", OUT_JSON, "verdict", verdict)

    render_md(payload, fold_out, stress_metrics, mult, gate, verdict, align)
    append_master(payload, fold_out, stress_metrics, mult, gate, verdict)
    log("DONE verdict", verdict, "elapsed_min", round((time.time() - t_all) / 60.0, 1))


# ================================================================= report =====
def render_md(payload, fold_out, stress_metrics, mult, gate, verdict, align):
    def f4(x):
        return "NA" if x is None or not np.isfinite(x) else "%.4f" % x

    def f6(x):
        return "NA" if x is None or not np.isfinite(x) else "%+.6f" % x

    def pct(x):
        return "NA" if x is None or not np.isfinite(x) else "%.2f%%" % (100.0 * x)

    def cistr(c):
        if not c:
            return "NA"
        ci = c.get("ci95", c) if isinstance(c, dict) else c
        if isinstance(ci, (list, tuple)) and len(ci) == 2 and ci[0] is not None:
            return "[%s, %s]" % (f6(ci[0]), f6(ci[1]))
        return "NA"

    L = []
    L.append("# FBQ-294 — Ask-Residual Orthogonalization: MM-Absorbed vs Orthogonal Edge")
    L.append("")
    L.append("Generated: %s. Study: FBQ-294. **Verdict: %s**."
             % (payload["generated_at"], verdict))
    L.append("")
    L.append("## 1. Hypothesis and design")
    L.append("")
    L.append("FBQ-283 measured `corr(p_hat - p_book, p_ask - p_book) = +0.5057` on the F3 "
             "Dec-2026 real-ask panel with OLS slope `0.5668` on `max(0, e_book)`: whenever our "
             "stack sees positive edge over the book proxy, Kalshi's real ask has already "
             "absorbed roughly 57% of it. Hypothesis: split `e_book = p_hat - p_book` into the "
             "component predictable from the observed ask markup `m_ask = p_ask - p_book` and a "
             "strictly orthogonal residual `e_orth = e_book - beta*m_ask`, and/or train an "
             "ask-anchored residual model with `init_score = logit(ask)` plus an explicit "
             "`m_ask` feature, to filter out public signal already priced by market makers and "
             "recover positive real-ask ROI.")
    L.append("")
    L.append("- **Model A (baseline)**: trade iff `p_hat > ask + fee_taker(ask)`; flat stake "
             "f = %.2f." % FLAT_F)
    L.append("- **Model B (linear orthogonalization)**: `e_orth = e_book - beta*m_ask`, trade "
             "iff `e_orth > tau + fee(ask)`. `beta` is fitted on the train fold only "
             "(chronological OOF inside the train panel for in-train evaluation; full-train "
             "OLS applied OOS); `tau` is picked on an inner chronological validation block "
             "from the grid `%s`. `(beta=1, tau=0)` nests Model A exactly." % TAU_GRID)
    L.append("- **Model C (direct ask-anchored residual)**: LightGBM and L2 offset-logistic "
             "with `init_score = logit(ask)`, features `logit(ask)`, `m_ask_logit = "
             "logit(ask)-logit(book)`, `m_ask_raw`, `logit(p_hat)` and the FBQ-220 BASE+FCOLS "
             "block, trained on strictly proper BCE; trade iff `p_hat_C > ask + fee + tau`. "
             "Variant and `tau` chosen on inner validation only (variant by inner-val "
             "log-loss, a proper scoring rule).")
    L.append("- **Model D (two-stage toxicity veto)**: Model C plus abstention when `m_ask` "
             "exceeds a train markup quantile (unconditional q75/q85 and positive-markup "
             "q75/q85 — see §3 for why the unconditional quantiles are degenerate).")
    L.append("- **Ask-gap-injected stress**: K=%d FBQ-215 edge-independent gap draws per F1/F2 "
             "test row (`ask_sim = book + gap_draw`)." % K_STRESS)
    L.append("- Exact taker fee `ceil(0.07*p*(1-p)*100)/100`, maker fee "
             "`ceil(0.0175*p*(1-p)*100)/100`; B=%d date- and gid-clustered percentile bootstrap; "
             "BH + Holm across the **full** logged family (%d tests)." % (B_BOOT, mult["n_tests"]))
    L.append("")
    L.append("## 2. Data and fixed split")
    L.append("")
    L.append("Read-only derived parquets via the frozen FBQ-220 builder; the frozen FBQ-283 "
             "stage-1 stack cache supplies `p_hat` and its row alignment is proven by exact "
             "Brier fingerprint match (%s). Nov 28-29 excluded; zero gid overlap and strict "
             "chronology asserted in-script. Book proxy: historical `fair`; F3 "
             "`p_prior = f_p_model` (raw forward `fair == ask` on 100%% of rows)."
             % ", ".join("%s=%s" % (k, f4(v)) for k, v in align.items()))
    L.append("")
    L.append("| Fold | Train | Test | n_train | n_test | Inner split | Test by sport |")
    L.append("|---|---|---|---|---|---|---|")
    for fm in payload["folds"]:
        fr = fold_out[fm["name"]]
        L.append("| %s | %s | %s | %d | %d | %s | %s |" % (
            fm["name"], ",".join(fm["train_seasons"]), fm["test_season"],
            fm["n_train"], fm["n_test"], fr.get("inner_rule", ""),
            ", ".join("%s=%d" % (k, v) for k, v in fm["n_test_by_sport"].items())))
    L.append("")
    L.append("F3 (zero-refit): %d rows (%s); stage-1 Brier %s, Model-C Brier %s. F3 reuses the "
             "F2 selection (strictly prior): beta/tau/variant/quantile all fit on historical "
             "rows only." % (fold_out["F3"]["n"],
                             ", ".join("%s=%d" % (k, v) for k, v in fold_out["F3"]["by_sport"].items()),
                             f4(fold_out["F3"]["stage1_brier"]), f4(fold_out["F3"]["C_brier"])))
    L.append("")
    L.append("## 3. Absorbed vs orthogonal decomposition (diagnostic)")
    L.append("")
    L.append("`e_book = p_hat - p_book`, `m_ask = p_ask - p_book`, `beta = OLS slope of e_book "
             "on m_ask`. `share_abs` = mean|beta*m_ask| / mean|e_book| — the fraction of "
             "perceived edge the observed markup accounts for.")
    L.append("")
    L.append("| Panel | n | beta | corr(e_book,m_ask) | corr(e_orth,m_ask) | share_abs | "
             "OLS gap~max(0,e_book) | frac m_ask==0 | Flat post-fee ROI |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for mk in ("F1", "F2", "F3"):
        d = fold_out[mk]["decomposition_test"]
        L.append("| %s_test | %d | %s | %s | %s | %s | %s | %s | %s |" % (
            mk, d["n"], f4(d["beta_ebook_on_markup"]), f4(d["corr_ebook_markup"]),
            f4(d["corr_eorth_markup"]), f4(d["share_abs_absorbed"]),
            f4(d["ols_gap_on_pos_ebook"]["slope"]), f4(d["frac_markup_zero"]),
            pct(d["flat_roi_all"])))
    L.append("")
    L.append("Train-fold beta details (chronological OOF, strictly prior dates): " +
             "; ".join("%s beta_final=%s beta_oof(mean±sd)=%s±%s corr=%s markup_zero_frac=%s"
                       % (mk, f4(fold_out[mk]["beta_diag"].get("beta_final_full_train",
                                                               fold_out[mk]["beta_diag"].get("beta_f3_full_hist"))),
                          f4(fold_out[mk]["beta_diag"].get("beta_oof_mean",
                                                          fold_out[mk]["beta_diag"].get("beta_f3_oof_mean"))),
                          f4(fold_out[mk]["beta_diag"].get("beta_oof_std",
                                                          fold_out[mk]["beta_diag"].get("beta_f3_oof_std"))),
                          f4(fold_out[mk]["beta_diag"].get("corr_ebook_markup")),
                          f4(fold_out[mk]["beta_diag"].get("frac_train_markup_zero")))
                       for mk in ("F1", "F2", "F3")) + ".")
    L.append("")
    q1 = fold_out["F1"]["quantiles"]
    L.append("Veto quantiles: unconditional train markup q75/q85 = %s / %s on F1's inner-fit "
             "block (%.1f%% of rows have `m_ask == 0`, price_source `translated_main_fair`), so "
             "the unconditional cells degenerate to `abstain if m_ask > 0`. The positive-markup "
             "train quantiles (q75/q85 = %s / %s over the %d nonzero rows) are therefore also "
             "evaluated as a disclosed adaptation; both cell families enter the multiplicity "
             "family." % (f4(q1["uncond_q75"]), f4(q1["uncond_q85"]),
                          100.0 * q1["frac_fit_markup_zero"], f4(q1["pos_q75"]),
                          f4(q1["pos_q85"]), q1["n_fit_markup_positive"]))
    L.append("")
    L.append("Key F3 deciles by apparent edge `p_hat - p_ask` (flat post-fee ROI):")
    L.append("")
    L.append("| Decile | n | Hit rate | Mean p_hat | Mean p_ask | Mean m_ask | Mean e_book | Flat ROI |")
    L.append("|---|---|---|---|---|---|---|---|")
    for row in fold_out["F3"]["decomposition_test"]["deciles_by_e_ask"]:
        L.append("| %d | %d | %s | %s | %s | %s | %s | %s |" % (
            row["decile"], row["n"], f4(row["hit_rate"]), f4(row["mean_p_hat"]),
            f4(row["mean_ask"]), f6(row["mean_markup"]), f6(row["mean_ebook"]),
            pct(row["flat_roi_post_fee"])))
    L.append("")
    L.append("## 4. Train-only selection (inner chronological validation)")
    L.append("")
    L.append("| Fold | Inner rule | beta (B) | tau (B) | C variant | tau (C) | D selected | D q | Selected candidate |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for mk in ("F1", "F2"):
        s = fold_out[mk]
        L.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            mk, s["inner_rule"], f4(s["beta_diag"]["beta_final_full_train"]), s["tau_B"],
            s["c_variant"], s["tau_C"], s["d_selected"]["label"],
            f6(s["d_selected"]["q"]), s["selected_key"]))
    L.append("| F3 | (no fit; F2 selection reused, strictly prior) | %s | %s | %s | %s | %s | %s | %s |" % (
        f4(fold_out["F3"]["beta_diag"]["beta_f3_full_hist"]), fold_out["F3"]["tau_B"],
        fold_out["F3"]["c_variant"], fold_out["F3"]["tau_C"],
        fold_out["F3"]["d_selected_label"], f6(fold_out["F3"]["d_q_f3_selected"]),
        fold_out["F3"]["selected_key"]))
    L.append("")
    L.append("Inner-val mean daily log-wealth by candidate (selection input):")
    L.append("")
    for mk in ("F1", "F2"):
        sc = fold_out[mk]["inner_scores"]
        L.append("- %s: %s" % (mk, ", ".join("%s=%s" % (k, f6(v))
                                             for k, v in sorted(sc.items()))))
    L.append("")
    L.append("## 5. OOS F1/F2 results")
    L.append("")
    for mk in ("F1", "F2"):
        L.append("### %s test" % mk)
        L.append("")
        L.append("| Policy | n_bets | Bet frac | Mean daily LW | Sharpe (ann.) | Fee-adj ROI | "
                 "Maker ROI | Brier | Log-loss |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for pol in ("A_baseline", "B_ortho", "C_lgbm", "C_logit", "selected"):
            m = fold_out[mk]["metrics"].get(pol)
            if not m:
                continue
            src = fold_out[mk]["models"][pol].get("source", "")
            name = pol + (" (%s)" % src if src else "")
            L.append("| %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (
                name, m["n_bets"], f4(m["bet_frac"]), f6(m["mean_daily_log_growth"]),
                f4(m["sharpe_daily_annualized"]), pct(m["fee_adjusted_roi"]),
                pct(m.get("roi_maker")), f4(m["brier"]), f4(m["logloss"])))
        for key, m in fold_out[mk]["metrics"].items():
            if key.startswith("D_"):
                L.append("| %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (
                    key, m["n_bets"], f4(m["bet_frac"]), f6(m["mean_daily_log_growth"]),
                    f4(m["sharpe_daily_annualized"]), pct(m["fee_adjusted_roi"]),
                    pct(m.get("roi_maker")), f4(m["brier"]), f4(m["logloss"])))
        L.append("")
    L.append("## 6. Ask-gap-injected F1/F2 stress (secondary)")
    L.append("")
    tmap_s = {t["test"]: t for t in mult["tests"]}
    for mk in ("F1", "F2"):
        L.append("### %s_stress (K=%d draws)" % (mk, K_STRESS))
        L.append("")
        L.append("| Policy | n_bets | Mean daily LW | Sharpe (ann.) | Fee-adj ROI | Maker ROI "
                 "| Date 95% CI | Gid 95% CI |")
        L.append("|---|---|---|---|---|---|---|---|")
        for pol in ("A_baseline", "B_ortho", "C_lgbm", "C_logit", "selected"):
            m = stress_metrics[mk].get(pol)
            if not m:
                continue
            td = tmap_s.get(f"{pol}|{mk}_stress|roi_gt0|date")
            tg = tmap_s.get(f"{pol}|{mk}_stress|roi_gt0|gid")
            L.append("| %s | %d | %s | %s | %s | %s | %s | %s |" % (
                pol, m["n_bets"], f6(m["mean_daily_log_growth"]),
                f4(m["sharpe_daily_annualized"]), pct(m["fee_adjusted_roi"]),
                pct(m.get("roi_maker")),
                (cistr(td) + " BHq " + f4(td["q_bh"])) if td else "NA",
                (cistr(tg) + " BHq " + f4(tg["q_bh"])) if tg else "NA"))
        L.append("")
    L.append("## 7. F3 zero-refit Dec-2026 real-ask check (secondary)")
    L.append("")
    L.append("F3 rows %d (%s). All F3 fitting uses historical rows only; selection is the F2 "
             "selection (strictly prior)."
             % (fold_out["F3"]["n"],
                ", ".join("%s=%d" % (k, v) for k, v in fold_out["F3"]["by_sport"].items())))
    L.append("")
    L.append("| Policy | n_bets | Mean daily LW | Total LW | Sharpe (ann.) | Fee-adj ROI | Maker ROI | Brier |")
    L.append("|---|---|---|---|---|---|---|---|")
    for pol in ("A_baseline", "B_ortho", "C_lgbm", "C_logit", "selected"):
        m = fold_out["F3"]["metrics"].get(pol)
        if not m:
            continue
        src = fold_out["F3"]["models"][pol].get("source", "")
        name = pol + (" (%s)" % src if src else "")
        L.append("| %s | %d | %s | %s | %s | %s | %s | %s |" % (
            name, m["n_bets"], f6(m["mean_daily_log_growth"]), f6(m["total_log_growth"]),
            f4(m["sharpe_daily_annualized"]), pct(m["fee_adjusted_roi"]),
            pct(m.get("roi_maker")), f4(m["brier"])))
    for key, m in fold_out["F3"]["metrics"].items():
        if key.startswith("D_"):
            L.append("| %s | %d | %s | %s | %s | %s | %s | %s |" % (
                key, m["n_bets"], f6(m["mean_daily_log_growth"]), f6(m["total_log_growth"]),
                f4(m["sharpe_daily_annualized"]), pct(m["fee_adjusted_roi"]),
                pct(m.get("roi_maker")), f4(m["brier"])))
    L.append("")
    L.append("## 8. Inference and multiplicity")
    L.append("")
    L.append("- Full-family tests logged: %d (roi/lw>0 date+gid for every policy x F1/F2/F3; "
             "paired roi/lw/logloss vs Model A date+gid for every non-baseline policy x "
             "F1/F2/F3; stress roi>0 date+gid for every stress policy x F1/F2). Min p=%s, min BH "
             "q=%s, min Holm q=%s; BH q<=0.05: %d; Holm q<=0.05: %d."
             % (mult["n_tests"], f4(mult["min_p"]), f4(mult["min_q_bh"]),
                f4(mult["min_q_holm"]), mult["n_bh_sig"], mult["n_holm_sig"]))
    for mk in ("F1", "F2", "F3"):
        g = gate[mk]
        L.append("- %s selected (source=%s): ROI %s dateCI %s BHq %s; gidCI %s BHq %s; "
                 "LW %s dateCI %s BHq %s; pass_all=%s."
                 % (mk, g.get("source_policy"), pct(g["roi_date"]["est"]),
                    cistr(g["roi_date"]), f4(g["roi_date"]["q_bh"]),
                    cistr(g["roi_gid"]), f4(g["roi_gid"]["q_bh"]),
                    f6(g["lw_date"]["est"]), cistr(g["lw_date"]), f4(g["lw_date"]["q_bh"]),
                    g["pass_all"]))
    L.append("- Improvement vs Model A (date-clustered): " + "; ".join(
        "%s roi %+0.2f bps CI %s BHq %s pass=%s; logloss %s CI %s BHq %s pass=%s" % (
            mk, 10000.0 * (gate["improvement_vs_A"][f"{mk}_roi"]["est"]
                           if gate["improvement_vs_A"][f"{mk}_roi"]["est"] is not None else 0.0),
            cistr(gate["improvement_vs_A"][f"{mk}_roi"]),
            f4(gate["improvement_vs_A"][f"{mk}_roi"]["q_bh"]),
            gate["improvement_vs_A"][f"{mk}_roi"]["pass"],
            f6(gate["improvement_vs_A"][f"{mk}_logloss"]["est"]),
            cistr(gate["improvement_vs_A"][f"{mk}_logloss"]),
            f4(gate["improvement_vs_A"][f"{mk}_logloss"]["q_bh"]),
            gate["improvement_vs_A"][f"{mk}_logloss"]["pass"])
        for mk in ("F1", "F2")) + ".")
    L.append("- F3 selected ROI %s, date CI %s (CI>0: %s); F3 improvement vs A %+0.2f bps "
             "CI %s BHq %s pass=%s." % (
                 pct(gate["f3_selected_roi"]), cistr(gate["f3_selected_roi_date_test"] or {}),
                 gate["f3_roi_ci_gt0"],
                 10000.0 * (gate["improvement_vs_A"]["F3_roi"]["est"]
                            if gate["improvement_vs_A"]["F3_roi"]["est"] is not None else 0.0),
                 cistr(gate["improvement_vs_A"]["F3_roi"]),
                 f4(gate["improvement_vs_A"]["F3_roi"]["q_bh"]),
                 gate["improvement_vs_A"]["F3_roi"]["pass"]))
    L.append("")
    L.append("## 9. Pass/Fail gate")
    L.append("")
    L.append("- **EDGE**: positive post-fee ROI in F1 and F2 with date- and gid-clustered 95%% "
             "CI > 0 and BH q <= 0.05 (F1/F2-only flag: %s) AND positive F3 real-ask ROI with "
             "date CI > 0 → %s." % (gate["edge_f1f2_only"], gate["EDGE"]))
    L.append("- **DEPLOYABLE FIX**: statistically significant paired OOS improvement over "
             "Model A in both folds (BH q <= 0.05) without ROI degradation, plus F3 ROI >= 0 "
             "or significant F3 improvement → %s (roi_imp=%s, logloss_imp=%s, no_degrade=%s, "
             "f3_improve=%s)." % (gate["DEPLOYABLE_FIX"], gate["roi_improvement_both_folds"],
                                  gate["logloss_improvement_both_folds"],
                                  gate["no_roi_degradation_f1f2"],
                                  gate["f3_improvement_pass"]))
    L.append("- **NO EDGE**: F3 selected ROI %s, Model A F3 ROI %s, Model B F3 ROI %s, "
             "Model C F3 ROI %s." % (
                 pct(gate["f3_selected_roi"]),
                 pct(fold_out["F3"]["metrics"]["A_baseline"]["fee_adjusted_roi"]),
                 pct(fold_out["F3"]["metrics"]["B_ortho"]["fee_adjusted_roi"]),
                 pct(fold_out["F3"]["metrics"]["C_lgbm"]["fee_adjusted_roi"])
                 if "C_lgbm" in fold_out["F3"]["metrics"] else "NA"))
    L.append("- **Verdict: %s**." % verdict)
    L.append("")
    L.append("## 10. Mechanism and caveats")
    L.append("")
    L.append("- Historical `m_ask = ask - fair` is structurally zero on 96.7-97.4% of rows "
             "(price_source `translated_main_fair` makes ask equal fair), so the train-fold "
             "absorption slope beta is estimated from the ~3% of rows with a real markup, and "
             "the unconditional veto quantiles collapse to 0. On F3 the book proxy is the prior "
             "model `f_p_model`, so `m_ask` is nonzero on every row and both `e_book` and "
             "`m_ask` share the `-p_book` term — part of the quoted 0.5057 correlation is "
             "mechanical coupling, not pure adverse selection. The F1/F2 and F3 markups are "
             "therefore not the same statistical object; this is the same book-proxy asymmetry "
             "FBQ-283 flagged and it limits causal reading of beta.")
    L.append("- Model C is asked to extrapolate a markup feature that is ~0 in training but "
             "materially positive on F3; `logit(p_hat)` enters as a feature while "
             "`init_score = logit(ask)` anchors the head, so it can only deviate from the ask "
             "through learned residuals. Forward rows carry only `f_p_model` among the f_* "
             "block, so F3 Model-C predictions rest on ask/book/line/side/sport/market terms.")
    L.append("- F3 is a secondary zero-refit sanity check on %d legs; primary evidence is the "
             "full-season F1/F2 walk-forward. Stage-1 OOF predictions for the F1 inner "
             "validation block are the frozen FBQ-220/283 date-blocked OOF (within-season, "
             "disclosed). Maker ROI is a fee sensitivity only (no fill/adverse-selection "
             "model). No SQLite was opened; no bets, APIs, secrets, or git push." % fold_out["F3"]["n"])
    L.append("")
    L.append("## 11. Artifacts")
    L.append("")
    L.append("- Script: `fbq294_ask_residual_orthogonalization_mm_absorbed_vs_orth_edge.py`; "
             "metrics: `...json`; this report: `...md`. No raw row-level prediction dumps "
             "retained, no SQLite, no bets/APIs/secrets, no git commit/push by this worker.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log("md written", OUT_MD)


def append_master(payload, fold_out, stress_metrics, mult, gate, verdict):
    def f4(x):
        return "NA" if x is None or not np.isfinite(x) else "%.4f" % x

    def pct(x):
        return "NA" if x is None or not np.isfinite(x) else "%.2f%%" % (100.0 * x)

    def ci(c):
        if c and isinstance(c, dict) and c.get("ci95") and c["ci95"][0] is not None:
            return "[%s, %s]" % (c["ci95"][0], c["ci95"][1])
        return "NA"

    sel = gate["selected_policy_source"]
    m = fold_out
    stress_f1 = stress_metrics.get("F1", {}).get("selected", {}).get("fee_adjusted_roi")
    stress_f2 = stress_metrics.get("F2", {}).get("selected", {}).get("fee_adjusted_roi")
    lines = [
        "",
        "## FBQ-294 — Ask-residual orthogonalization (MM-absorbed vs orthogonal edge) "
        "(2026-12-23): verdict=%s" % verdict,
        "1. Verdict **%s**; EDGE=%s (F1/F2-only=%s), DEPLOYABLE_FIX=%s; selected candidate "
        "F1=%s tau_B=%s tau_C=%s, F2=%s, F3=F2-selection; tests=%d BH<=0.05=%d Holm<=0.05=%d "
        "(full-family BH+Holm)." % (
            verdict, gate["EDGE"], gate["edge_f1f2_only"], gate["DEPLOYABLE_FIX"],
            sel["F1"], m["F1"]["tau_B"], m["F1"]["tau_C"], sel["F2"],
            mult["n_tests"], mult["n_bh_sig"], mult["n_holm_sig"]),
        "2. Decomposition: train beta(e_book~m_ask) F1=%s F2=%s F3(all-hist)=%s; "
        "corr(e_book,m_ask) F1=%s F2=%s F3=%s; historical m_ask==0 on %.1f%% of rows "
        "(unconditional veto q75=q85=0, positive-markup q75=%s) vs F3 mean markup %s." % (
            f4(m["F1"]["beta_diag"]["beta_final_full_train"]),
            f4(m["F2"]["beta_diag"]["beta_final_full_train"]),
            f4(m["F3"]["beta_diag"]["beta_f3_full_hist"]),
            f4(m["F1"]["decomposition_test"]["corr_ebook_markup"]),
            f4(m["F2"]["decomposition_test"]["corr_ebook_markup"]),
            f4(m["F3"]["decomposition_test"]["corr_ebook_markup"]),
            100.0 * m["F1"]["quantiles"]["frac_fit_markup_zero"],
            f4(m["F1"]["quantiles"]["pos_q75"]),
            f4(m["F3"]["decomposition_test"]["mean_markup"])),
        "3. OOS fee-adj ROI: F1 A=%s B=%s C_lgbm=%s sel=%s; F2 A=%s B=%s C_lgbm=%s sel=%s "
        "(Brier F1 A=%s C=%s)." % (
            pct(m["F1"]["metrics"]["A_baseline"]["fee_adjusted_roi"]),
            pct(m["F1"]["metrics"]["B_ortho"]["fee_adjusted_roi"]),
            pct(m["F1"]["metrics"]["C_lgbm"]["fee_adjusted_roi"]),
            pct(m["F1"]["metrics"]["selected"]["fee_adjusted_roi"]),
            pct(m["F2"]["metrics"]["A_baseline"]["fee_adjusted_roi"]),
            pct(m["F2"]["metrics"]["B_ortho"]["fee_adjusted_roi"]),
            pct(m["F2"]["metrics"]["C_lgbm"]["fee_adjusted_roi"]),
            pct(m["F2"]["metrics"]["selected"]["fee_adjusted_roi"]),
            f4(m["F1"]["metrics"]["A_baseline"]["brier"]),
            f4(m["F1"]["metrics"]["C_lgbm"]["brier"])),
        "4. F3 zero-refit real asks (n=%d): A=%s B=%s C_lgbm=%s sel=%s (date CI %s, "
        "improvement vs A CI %s); stress F1 sel=%s, F2 sel=%s; artifacts "
        "fbq294_ask_residual_orthogonalization_mm_absorbed_vs_orth_edge.py/.json/.md; "
        "B=1000 date+gid CIs, exact taker/maker fees, no SQLite, no bets/APIs/secrets/commits."
        % (
            m["F3"]["n"],
            pct(m["F3"]["metrics"]["A_baseline"]["fee_adjusted_roi"]),
            pct(m["F3"]["metrics"]["B_ortho"]["fee_adjusted_roi"]),
            pct(m["F3"]["metrics"]["C_lgbm"]["fee_adjusted_roi"]),
            pct(m["F3"]["metrics"]["selected"]["fee_adjusted_roi"]),
            ci(gate["f3_selected_roi_date_test"]),
            ci(gate["improvement_vs_A"]["F3_roi"]),
            pct(stress_f1), pct(stress_f2)),
    ]
    block = "\n".join(lines) + "\n"
    with open(MASTER) as fh:
        cur = fh.read().splitlines(keepends=True)
    hdr = "## FBQ-294 "
    start = next((i for i, l in enumerate(cur) if l.startswith(hdr)), None)
    if start is None:
        cur = cur + [block] if cur and not cur[-1].endswith("\n") else cur + ["\n", block]
    else:
        end = next((j for j in range(start + 1, len(cur)) if cur[j].startswith("## ")),
                   len(cur))
        cur[start:end] = [block, "\n"]
    with open(MASTER, "w") as fh:
        fh.write("".join(cur))
    log("MASTER_FINDINGS updated (FBQ-294 entry)")


if __name__ == "__main__":
    main()
