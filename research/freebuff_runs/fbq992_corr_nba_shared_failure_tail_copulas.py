#!/usr/bin/env python3
"""FBQ-992: NBA same-player t, Clayton and Gumbel copulas for shared-failure tails.

Research only. Read-only derived parquet inputs; no SQLite opened/written; no bets/APIs/live edits.
Preregistered primary test: state-dependent asymmetric copula vs FBQ-978 pooled pair-direction lift
on OOS joint log-loss across NBA historical expanding walk-forward folds 2024-25 and 2025-26.
Modeling runs are offloaded through the CoS-108 router (Runpod first, Agent37 fallback); the script
also runs locally when not inside an Agent37 sandbox.
"""
from __future__ import annotations
import os, sys, json, math, time, glob, re, unicodedata
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import ndtr, gammaln
from scipy.stats import norm, t as student_t
from scipy.optimize import minimize_scalar, minimize

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
WORK = OUT / "fbq992_work"
STUDY = "FBQ-992"
T0 = time.time()
PREREG_PAIRS = ["pts+reb", "pts+ast", "pts+tpm"]
DIRS = ["over", "under"]
SEASONS = ["2023-24", "2024-25", "2025-26"]
HIST_FOLDS = [("2024-25", ["2023-24"]), ("2025-26", ["2023-24", "2024-25"])]
TAKER_RATE = 0.07
B_BOOT = 2000
SEED = 20261231
BAD_MMDD = {"11-28", "11-29"}
MIN_F3_DATE = "2026-12-03"
MAX_F3_DATE = "2026-12-27"
STATE_VOLS = ["prior_min_std"]
STATE_SPREAD = "abs_spread"

ENV_IN = os.environ.get("AGENT37_INPUT_DIR")
ENV_OUT = os.environ.get("AGENT37_OUTPUT_DIR")
INPUT_DIR = Path(ENV_IN) if ENV_IN else (WORK / "agent37_in")
OUT_DIR = Path(ENV_OUT) if ENV_OUT else (WORK / "local_model_out")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def log(msg):
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def find_input(name):
    cands = [INPUT_DIR / name, INPUT_DIR / "agent37_in" / name, WORK / "agent37_in" / name]
    for c in cands:
        if c.exists():
            return c
    hits = list(INPUT_DIR.glob("**/" + name))
    if hits:
        return hits[0]
    raise FileNotFoundError(name)


def norm_sp(s) -> str:
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"[^a-z ]", " ", s)
    toks = [t for t in s.split() if t not in {"jr", "sr", "ii", "iii", "iv", "v"}]
    return " ".join(toks)


def fee_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0) / 100.0


def sigmoid(x):
    x = np.clip(np.asarray(x, dtype=float), -30, 30)
    return 1.0 / (1.0 + np.exp(-x))


def logit(p, eps=1e-6):
    p = np.clip(np.asarray(p, dtype=float), eps, 1 - eps)
    return np.log(p / (1 - p))


def logloss(y, p):
    p = np.clip(np.asarray(p, float), 1e-12, 1 - 1e-12)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def brier(y, p):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))


def logloss_vec(y, p):
    p = np.clip(np.asarray(p, float), 1e-12, 1 - 1e-12)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier_vec(y, p):
    return (np.asarray(y, float) - np.asarray(p, float)) ** 2


def ece_bins(y, p, nbins=10):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 0, 1)
    bins = np.clip((p * nbins).astype(int), 0, nbins - 1)
    ece = 0.0; n = len(y)
    for b in range(nbins):
        m = bins == b
        if m.sum() > 0:
            ece += (m.sum() / n) * abs(y[m].mean() - p[m].mean())
    return float(ece)


def logistic_fit(y, X, offset, l2=1e-3):
    y = np.asarray(y, float); X = np.asarray(X, float); offset = np.asarray(offset, float)
    if X.ndim == 1:
        X = X.reshape(-1, 1)
    beta = np.zeros(X.shape[1])
    for _ in range(60):
        eta = offset + X @ beta
        p = sigmoid(eta)
        w = p * (1 - p) + 1e-9
        g = X.T @ (y - p) - l2 * beta
        H = -(X.T * w) @ X - l2 * np.eye(X.shape[1])
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        beta -= step
        if np.max(np.abs(step)) < 1e-7:
            break
    return beta


def cluster_sums(vals, clusters):
    codes, uniq = pd.factorize(pd.Series(clusters))
    return np.bincount(codes, weights=np.asarray(vals, float), minlength=len(uniq))


def cluster_boot_delta(y, p_base, p_new, clusters, metric="logloss", B=B_BOOT, seed=SEED):
    y = np.asarray(y, float); p_base = np.asarray(p_base, float); p_new = np.asarray(p_new, float)
    if metric == "logloss":
        d = logloss_vec(y, p_base) - logloss_vec(y, p_new)
        mb, mn = logloss(y, p_base), logloss(y, p_new)
    else:
        d = brier_vec(y, p_base) - brier_vec(y, p_new)
        mb, mn = brier(y, p_base), brier(y, p_new)
    uniq = pd.unique(pd.Series(clusters).dropna())
    ds = cluster_sums(d, clusters)
    k = len(ds)
    if k == 0:
        return dict(delta=float("nan"), ci_lo=float("nan"), ci_hi=float("nan"), p=1.0,
                    base=mb, new=mn, n=int(len(d)), clusters=0)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    out = ds[idx].sum(axis=1) / len(d)
    lo, hi = np.percentile(out, [2.5, 97.5])
    p = float((np.sum(out <= 0) + 1) / (B + 1))
    return dict(delta=float(d.mean()), ci_lo=float(lo), ci_hi=float(hi), p=p,
                base=mb, new=mn, n=int(len(d)), clusters=int(k))


def cluster_boot_ratio(num, den, clusters, B=B_BOOT, seed=SEED):
    num = np.asarray(num, float); den = np.asarray(den, float)
    ns = cluster_sums(num, clusters); ds = cluster_sums(den, clusters)
    k = len(ns)
    if k == 0 or np.sum(den) == 0:
        return dict(value=float("nan"), ci_lo=float("nan"), ci_hi=float("nan"), p=1.0, clusters=0)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    dd = ds[idx].sum(axis=1)
    nn = ns[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.where(dd != 0, nn / dd, np.nan)
    out = out[np.isfinite(out)]
    if len(out) == 0:
        return dict(value=float("nan"), ci_lo=float("nan"), ci_hi=float("nan"), p=1.0, clusters=int(k))
    obs = float(np.sum(num) / np.sum(den))
    lo, hi = np.percentile(out, [2.5, 97.5])
    p = float((np.sum(out <= 0) + 1) / (len(out) + 1))
    return dict(value=obs, ci_lo=float(lo), ci_hi=float(hi), p=p, clusters=int(k))


def cluster_boot_mean(vals, clusters, B=B_BOOT, seed=SEED):
    v = np.asarray(vals, float)
    s = cluster_sums(v, clusters); c = cluster_sums(np.ones(len(v)), clusters)
    k = len(s)
    if k == 0:
        return dict(value=float("nan"), ci_lo=float("nan"), ci_hi=float("nan"), p=1.0, clusters=0)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    out = s[idx].sum(axis=1) / np.maximum(c[idx].sum(axis=1), 1e-9)
    lo, hi = np.percentile(out, [2.5, 97.5])
    p = float((np.sum(out <= 0) + 1) / (B + 1))
    return dict(value=float(v.mean()), ci_lo=float(lo), ci_hi=float(hi), p=p, clusters=int(k))


def cluster_boot_diff_by_flag(vals, flag, clusters, B=B_BOOT, seed=SEED):
    v = np.asarray(vals, float); f = np.asarray(flag, bool); cl = pd.Series(clusters)
    codes, uniq = pd.factorize(cl)
    k = len(uniq)
    c = np.bincount(codes, minlength=k).astype(float)
    sf = np.bincount(codes, weights=v * f, minlength=k)
    sn = np.bincount(codes, weights=v * (~f), minlength=k)
    cf = np.bincount(codes, weights=f.astype(float), minlength=k)
    cn = c - cf
    obs_f = v[f].mean() if f.any() else float("nan")
    obs_n = v[~f].mean() if (~f).any() else float("nan")
    obs = obs_f - obs_n
    if k == 0 or not f.any() or not (~f).any():
        return dict(delta=float(obs), ci_lo=float("nan"), ci_hi=float("nan"), p=1.0, clusters=int(k))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    sf_b = sf[idx].sum(axis=1); sn_b = sn[idx].sum(axis=1)
    cf_b = cf[idx].sum(axis=1); cn_b = cn[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.where((cf_b > 0) & (cn_b > 0), sf_b / np.maximum(cf_b, 1e-9) - sn_b / np.maximum(cn_b, 1e-9), np.nan)
    out = out[np.isfinite(out)]
    if len(out) == 0:
        return dict(delta=float(obs), ci_lo=float("nan"), ci_hi=float("nan"), p=1.0, clusters=int(k))
    lo, hi = np.percentile(out, [2.5, 97.5])
    p = float((np.sum(out <= 0) + 1) / (len(out) + 1))
    return dict(delta=float(obs), ci_lo=float(lo), ci_hi=float(hi), p=p, clusters=int(k))


def bh_holm(pvals):
    p = np.asarray(pvals, float); n = len(p)
    order = np.argsort(p)
    q = np.ones(n); prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * n / rank)
        q[i] = val; prev = val
    holm = np.ones(n); prev = 0.0
    for rank in range(1, n + 1):
        i = order[rank - 1]
        val = min(1.0, max(prev, p[i] * (n - rank + 1)))
        holm[i] = val; prev = val
    return q, holm


LEDGER = []


def add_ledger(**row):
    row.setdefault("p_value", 1.0)
    LEDGER.append(row)


# ------------------------------------------------------------------ copulas for binary outcomes
GL_X, GL_W = np.polynomial.legendre.leggauss(36)


def bvn_cdf(h1, h2, rho):
    h1 = np.atleast_1d(np.asarray(h1, float)); h2 = np.atleast_1d(np.asarray(h2, float))
    s = math.sqrt(max(1e-12, 1.0 - rho * rho))
    L = -8.0
    half = 0.5 * (h1 - L); mid = 0.5 * (h1 + L)
    x = mid[:, None] + half[:, None] * GL_X[None, :]
    val = np.exp(-0.5 * x * x) * (1.0 / math.sqrt(2.0 * math.pi)) * ndtr((h2[:, None] - rho * x) / s)
    return np.sum(val * (half[:, None] * GL_W[None, :]), axis=1)


def bt_cdf(h1, h2, rho, nu):
    h1 = np.atleast_1d(np.asarray(h1, float)); h2 = np.atleast_1d(np.asarray(h2, float))
    s2 = max(1e-12, 1.0 - rho * rho)
    L = -12.0
    half = 0.5 * (h1 - L); mid = 0.5 * (h1 + L)
    x = mid[:, None] + half[:, None] * GL_X[None, :]
    c = math.exp(gammaln((nu + 1.0) / 2.0) - gammaln(nu / 2.0)) / math.sqrt(nu * math.pi)
    f = c * (1.0 + x * x / nu) ** (-(nu + 1.0) / 2.0)
    scale = np.sqrt((nu + x * x) * s2 / (nu + 1.0))
    cond = student_t.cdf((h2[:, None] - rho * x) / np.maximum(scale, 1e-9), df=nu + 1.0)
    return np.sum(f * cond * (half[:, None] * GL_W[None, :]), axis=1)


def clayton_C(u1, u2, theta):
    u1 = np.clip(np.asarray(u1, float), 1e-9, 1 - 1e-9)
    u2 = np.clip(np.asarray(u2, float), 1e-9, 1 - 1e-9)
    th = np.clip(theta, 1e-4, 30.0)
    a = np.power(u1, -th) + np.power(u2, -th) - 1.0
    return np.power(np.clip(a, 1e-12, 1e300), -1.0 / th)


def gumbel_C(u1, u2, theta):
    u1 = np.clip(np.asarray(u1, float), 1e-9, 1 - 1e-9)
    u2 = np.clip(np.asarray(u2, float), 1e-9, 1 - 1e-9)
    th = np.clip(theta, 1.0001, 30.0)
    a = np.power(-np.log(u1), th) + np.power(-np.log(u2), th)
    return np.exp(-np.power(np.clip(a, 1e-12, 1e300), 1.0 / th))


def clip_C(C, u1, u2):
    lo = np.maximum(0.0, u1 + u2 - 1.0) + 1e-12
    hi = np.maximum(np.minimum(u1, u2) - 1e-12, lo)
    return np.clip(C, lo, hi)


def cells_from_C(C, u1, u2, y1=None, y2=None):
    C = clip_C(C, u1, u2)
    p11 = C; p10 = u1 - C; p01 = u2 - C; p00 = 1.0 - u1 - u2 + C
    if y1 is None:
        return p11, p10, p01, p00
    y1a = np.asarray(y1, float); y2a = np.asarray(y2, float)
    p = np.where((y1a > 0.5) & (y2a > 0.5), p11,
                 np.where((y1a > 0.5) & (y2a <= 0.5), p10,
                          np.where((y1a <= 0.5) & (y2a > 0.5), p01, p00)))
    return np.clip(p, 1e-12, 1.0)


def nll_C(C, u1, u2, y1, y2):
    p = cells_from_C(C, u1, u2, y1, y2)
    return float(-np.mean(np.log(p)))


def state_z(train_df, apply_df, config=None):
    x = pd.to_numeric(train_df[STATE_VOLS[0]], errors="coerce").to_numpy(float)
    mu_v = float(np.nanmean(x)) if np.isfinite(x).any() else 0.0
    sd_v = float(np.nanstd(x)) if np.isfinite(x).any() else 1.0
    if not np.isfinite(sd_v) or sd_v <= 1e-12:
        sd_v = 1.0
    s = pd.to_numeric(train_df[STATE_SPREAD], errors="coerce").to_numpy(float)
    mu_s = float(np.nanmean(s)) if np.isfinite(s).any() else 0.0
    sd_s = float(np.nanstd(s)) if np.isfinite(s).any() else 1.0
    if not np.isfinite(sd_s) or sd_s <= 1e-12:
        sd_s = 1.0
    cfg = {"mu_v": mu_v, "sd_v": sd_v, "mu_s": mu_s, "sd_s": sd_s} if config is None else config

    def _z(df):
        v = pd.to_numeric(df[STATE_VOLS[0]], errors="coerce").to_numpy(float)
        v = np.where(np.isfinite(v), v, cfg["mu_v"])
        z1 = np.clip((v - cfg["mu_v"]) / cfg["sd_v"], -3, 3)
        sp = pd.to_numeric(df[STATE_SPREAD], errors="coerce").to_numpy(float)
        sp = np.where(np.isfinite(sp), sp, cfg["mu_s"])
        z2 = np.clip((sp - cfg["mu_s"]) / cfg["sd_s"], -3, 3)
        return z1, z2
    return cfg, _z


def fit_static_copula(family, tr):
    u1 = np.clip(tr["u1"].to_numpy(float), 1e-4, 1 - 1e-4)
    u2 = np.clip(tr["u2"].to_numpy(float), 1e-4, 1 - 1e-4)
    y1 = tr["y1"].to_numpy(float); y2 = tr["y2"].to_numpy(float)
    if family == "gaussian":
        h1 = norm.ppf(u1); h2 = norm.ppf(u2)
        def f(rho):
            return nll_C(bvn_cdf(h1, h2, rho), u1, u2, y1, y2)
        res = minimize_scalar(f, bounds=(-0.95, 0.95), method="bounded", options={"xatol": 1e-4})
        return {"family": "gaussian", "params": [float(res.x)], "train_nll": float(res.fun)}
    if family == "t":
        best = None
        for nu in [3, 4, 6, 8, 12, 20, 50]:
            h1 = student_t.ppf(u1, nu); h2 = student_t.ppf(u2, nu)
            def f(rho):
                return nll_C(bt_cdf(h1, h2, rho, nu), u1, u2, y1, y2)
            res = minimize_scalar(f, bounds=(-0.95, 0.95), method="bounded", options={"xatol": 2e-3})
            if best is None or res.fun < best["train_nll"]:
                best = {"family": "t", "params": [float(res.x), int(nu)], "train_nll": float(res.fun)}
        return best
    if family == "clayton":
        def f(p):
            th = math.exp(float(np.clip(p, -6.0, 3.4)))
            return nll_C(clayton_C(u1, u2, th), u1, u2, y1, y2)
        res = minimize_scalar(f, bounds=(-6.0, 3.4), method="bounded", options={"xatol": 1e-4})
        return {"family": "clayton", "params": [float(res.x)], "train_nll": float(res.fun)}
    if family == "gumbel":
        def f(p):
            th = 1.0 + math.exp(float(np.clip(p, -6.0, 3.4)))
            return nll_C(gumbel_C(u1, u2, th), u1, u2, y1, y2)
        res = minimize_scalar(f, bounds=(-6.0, 3.4), method="bounded", options={"xatol": 1e-4})
        return {"family": "gumbel", "params": [float(res.x)], "train_nll": float(res.fun)}
    raise ValueError(family)


def fit_state_copula(family, tr, z1, z2, lam=1.0):
    u1 = np.clip(tr["u1"].to_numpy(float), 1e-4, 1 - 1e-4)
    u2 = np.clip(tr["u2"].to_numpy(float), 1e-4, 1 - 1e-4)
    y1 = tr["y1"].to_numpy(float); y2 = tr["y2"].to_numpy(float)
    stat = fit_static_copula(family, tr)
    if family == "clayton":
        init = float(np.clip(stat["params"][0], -5.0, 3.0))
    else:
        init = float(np.clip(stat["params"][0], -5.0, 3.0))
    def obj(a):
        a0, a1, a2 = a
        lin = np.clip(a0 + a1 * z1 + a2 * z2, -6.0, 3.4)
        if family == "clayton":
            th = np.exp(lin)
            C = clayton_C(u1, u2, th)
        else:
            th = 1.0 + np.exp(lin)
            C = gumbel_C(u1, u2, th)
        nll = nll_C(C, u1, u2, y1, y2)
        return nll + lam * (a1 * a1 + a2 * a2)
    res = minimize(obj, x0=[init, 0.0, 0.0], method="L-BFGS-B",
                   bounds=[(-8.0, 5.0), (-3.0, 3.0), (-3.0, 3.0)])
    a = [float(x) for x in res.x]
    lin = np.clip(a[0] + a[1] * z1 + a[2] * z2, -6.0, 3.4)
    if family == "clayton":
        C_fit = clayton_C(u1, u2, np.exp(lin))
    else:
        C_fit = gumbel_C(u1, u2, 1.0 + np.exp(lin))
    pure = nll_C(C_fit, u1, u2, y1, y2)
    return {"family": "state_" + family, "params": a, "train_nll": pure,
            "train_obj": float(res.fun), "static_nll": stat["train_nll"],
            "static_params": stat["params"], "lam": lam}


def predict_model(model, df, zfun=None):
    family = model["family"]
    u1 = np.clip(df["u1"].to_numpy(float), 1e-4, 1 - 1e-4)
    u2 = np.clip(df["u2"].to_numpy(float), 1e-4, 1 - 1e-4)
    par = model["params"]
    if family == "gaussian":
        C = bvn_cdf(norm.ppf(u1), norm.ppf(u2), float(par[0]))
    elif family == "t":
        rho, nu = float(par[0]), int(par[1])
        C = bt_cdf(student_t.ppf(u1, nu), student_t.ppf(u2, nu), rho, nu)
    elif family == "clayton":
        C = clayton_C(u1, u2, math.exp(float(par[0])))
    elif family == "gumbel":
        C = gumbel_C(u1, u2, 1.0 + math.exp(float(par[0])))
    elif family == "state_clayton":
        z1, z2 = zfun(df)
        th = np.exp(np.clip(par[0] + par[1] * z1 + par[2] * z2, -6.0, 3.4))
        C = clayton_C(u1, u2, th)
    elif family == "state_gumbel":
        z1, z2 = zfun(df)
        th = 1.0 + np.exp(np.clip(par[0] + par[1] * z1 + par[2] * z2, -6.0, 3.4))
        C = gumbel_C(u1, u2, th)
    else:
        raise ValueError(family)
    C = clip_C(C, u1, u2)
    return np.clip(C, 1e-5, 1 - 1e-5)


def fit_cell_models(tr, tr_zfun, fit_families=("gaussian", "t", "clayton", "gumbel", "state_clayton", "state_gumbel")):
    models = {}
    models["pooled"] = {"family": "pooled", "L": float((tr["y"].sum() + 0.5) / (tr["b"].sum() + 0.5))}
    z1, z2 = tr_zfun(tr)
    for fam in fit_families:
        if fam == "state_clayton":
            models[fam] = fit_state_copula("clayton", tr, z1, z2)
        elif fam == "state_gumbel":
            models[fam] = fit_state_copula("gumbel", tr, z1, z2)
        else:
            models[fam] = fit_static_copula(fam, tr)
    if "state_clayton" in models and "state_gumbel" in models:
        pick = "state_clayton" if models["state_clayton"]["train_nll"] <= models["state_gumbel"]["train_nll"] else "state_gumbel"
        models["primary_family"] = pick
        models["primary"] = models[pick]
    return models


def predict_cell(models, df, zfun):
    out = {}
    out["p_ind"] = np.clip(df["b"].to_numpy(float), 1e-5, 1 - 1e-5)
    L = float(models["pooled"]["L"])
    out["p_pooled"] = np.clip(out["p_ind"] * L, 1e-5, 1 - 1e-5)
    for fam in ["gaussian", "t", "clayton", "gumbel", "state_clayton", "state_gumbel"]:
        if fam in models:
            out[f"p_{fam}"] = predict_model(models[fam], df, zfun)
    if "primary_family" in models:
        out["p_primary"] = out[f"p_{models['primary_family']}"]
    return out


def apply_predictions(df, models_by_cell, zfun, add_train=False):
    df = df.copy()
    n = len(df)
    for c in ["p_ind", "p_pooled", "p_gaussian", "p_t", "p_clayton", "p_gumbel",
              "p_state_clayton", "p_state_gumbel", "p_primary"]:
        df[c] = np.nan
    for pair in PREREG_PAIRS:
        for d in DIRS:
            m = (df["pair"] == pair) & (df["dir"] == d)
            if not m.any():
                continue
            sub = df.loc[m]
            models = models_by_cell.get((pair, d))
            if models is None:
                continue
            preds = predict_cell(models, sub, zfun)
            idx = sub.index
            for k, v in preds.items():
                df.loc[idx, k] = v
    return df



def contrast_stats(df, base_col, new_col, metric="logloss", seed=SEED):
    y = df["y"].to_numpy(float)
    pb = df[base_col].to_numpy(float); pn = df[new_col].to_numpy(float)
    g = cluster_boot_delta(y, pb, pn, df["gid"].to_numpy(), metric, seed=seed)
    d = cluster_boot_delta(y, pb, pn, df["date"].astype(str).to_numpy(), metric, seed=seed + 1)
    return {
        "metric": metric, "delta": g["delta"], "base": g["base"], "new": g["new"],
        "ci_game": [g["ci_lo"], g["ci_hi"]], "p_game": g["p"],
        "ci_date": [d["ci_lo"], d["ci_hi"]], "p_date": d["p"],
        "p_cons": max(g["p"], d["p"]), "n": int(len(df)),
        "dates": int(df["date"].astype(str).nunique()), "games": int(df["gid"].astype(str).nunique()),
    }


def calibration_summary(df, pred_cols):
    y = df["y"].to_numpy(float); b = df["b"].to_numpy(float)
    out = {"n": int(len(df)), "joint_hit": float(y.mean()), "mean_p_ind": float(b.mean()),
           "observed_lift_vs_b": float(y.sum() / b.sum()) if b.sum() > 0 else float("nan")}
    for c in pred_cols:
        if c not in df.columns:
            continue
        p = df[c].to_numpy(float)
        if not np.isfinite(p).all():
            continue
        out[c] = {"mean_p": float(p.mean()), "logloss": logloss(y, p), "brier": brier(y, p),
                  "ece_bins": ece_bins(y, p),
                  "lift_vs_ind": float(p.sum() / b.sum()) if b.sum() > 0 else float("nan")}
    return out


# ------------------------------------------------------------------ historical walk-forward
def run_hist(hist):
    oos_frames = []; train_frames = []; fold_info = []; model_params = []
    for test_season, train_seasons in HIST_FOLDS:
        tr = hist[hist["season"].isin(train_seasons)].reset_index(drop=True)
        te = hist[hist["season"] == test_season].reset_index(drop=True)
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        zcfg, zfun = state_z(tr, tr)
        models_by_cell = {}
        cell_info = {}
        for pair in PREREG_PAIRS:
            for d in DIRS:
                trc = tr[(tr["pair"] == pair) & (tr["dir"] == d)].reset_index(drop=True)
                tem = (te["pair"] == pair) & (te["dir"] == d)
                if len(trc) < 50 or int(tem.sum()) == 0:
                    continue
                models = fit_cell_models(trc, zfun)
                models_by_cell[(pair, d)] = models
                ci = {"pair": pair, "dir": d, "n_train": int(len(trc)),
                      "n_test": int(tem.sum()), "pooled_L": float(models["pooled"]["L"]),
                      "primary_family": models.get("primary_family")}
                for fam in ["gaussian", "t", "clayton", "gumbel", "state_clayton", "state_gumbel"]:
                    if fam in models:
                        m = models[fam]
                        ci[fam] = {"params": [float(x) for x in m["params"]],
                                   "train_nll": float(m["train_nll"])}
                        if fam.startswith("state_"):
                            model_params.append({"fold": f"test_{test_season}", "pair": pair,
                                                 "dir": d, "family": fam,
                                                 "a0": float(m["params"][0]),
                                                 "a1": float(m["params"][1]),
                                                 "a2": float(m["params"][2]),
                                                 "train_nll": float(m["train_nll"])})
                cell_info[f"{pair}|{d}"] = ci
        te_pred = apply_predictions(te, models_by_cell, zfun)
        tr_pred = apply_predictions(tr, models_by_cell, zfun)
        te_pred["fold"] = f"test_{test_season}"; te_pred["test_season"] = test_season
        tr_pred["fold"] = f"train_for_{test_season}"; tr_pred["test_season"] = test_season
        oos_frames.append(te_pred); train_frames.append(tr_pred)
        fold_info.append({"test_season": test_season, "train_seasons": train_seasons,
                          "n_train_rows": int(len(tr)), "n_test_rows": int(len(te)),
                          "game_overlap": int(overlap), "cells": cell_info,
                          "state_std": zcfg})
        log(f"hist fold test={test_season} train={train_seasons} n_test={len(te)} overlap={overlap}")
    oos = pd.concat(oos_frames, ignore_index=True)
    train_pred = pd.concat(train_frames, ignore_index=True)
    return oos, train_pred, fold_info, model_params


def hist_analysis(hist, oos, train_pred, fold_info, model_params):
    pred_cols = ["p_ind", "p_pooled", "p_gaussian", "p_t", "p_clayton", "p_gumbel",
                 "p_state_clayton", "p_state_gumbel", "p_primary"]
    cal = calibration_summary(oos, pred_cols)
    contrasts = {}
    # main contrasts
    specs = [
        ("p_pooled", "p_primary", "logloss", "primary_vs_pooled_logloss"),
        ("p_pooled", "p_primary", "brier", "primary_vs_pooled_brier"),
        ("p_ind", "p_primary", "logloss", "primary_vs_ind_logloss"),
        ("p_ind", "p_primary", "brier", "primary_vs_ind_brier"),
    ]
    for fam in ["gaussian", "t", "clayton", "gumbel", "state_clayton", "state_gumbel"]:
        specs.append(("p_pooled", f"p_{fam}", "logloss", f"{fam}_vs_pooled_logloss"))
        specs.append(("p_pooled", f"p_{fam}", "brier", f"{fam}_vs_pooled_brier"))
    specs.append(("p_clayton", "p_state_clayton", "logloss", "state_clayton_vs_static_logloss"))
    specs.append(("p_gumbel", "p_state_gumbel", "logloss", "state_gumbel_vs_static_logloss"))
    for i, (base, new, met, tag) in enumerate(specs):
        st = contrast_stats(oos, base, new, met, seed=SEED + 3000 + i)
        contrasts[tag] = st
        add_ledger(test_type="primary" if tag == "primary_vs_pooled_logloss" else "hist_contrast",
                   panel="hist", fold="pooled", variant=tag, metric=met,
                   value=st["delta"], p_value=st["p_cons"], p_game=st["p_game"], p_date=st["p_date"],
                   ci_game=st["ci_game"], ci_date=st["ci_date"], n=st["n"], dates=st["dates"],
                   games=st["games"], note=f"base={base} new={new}")
    fold_deltas = {}
    for test_season, _ in HIST_FOLDS:
        sub = oos[oos["test_season"] == test_season]
        if len(sub) > 20:
            st = contrast_stats(sub, "p_pooled", "p_primary", "logloss", seed=SEED + 3100 + len(fold_deltas))
            fold_deltas[f"test_{test_season}"] = st
            add_ledger(test_type="hist_fold", panel="hist", fold=f"test_{test_season}",
                       variant="primary_vs_pooled_logloss", metric="logloss", value=st["delta"],
                       p_value=st["p_cons"], p_game=st["p_game"], p_date=st["p_date"],
                       ci_game=st["ci_game"], ci_date=st["ci_date"], n=st["n"], dates=st["dates"],
                       games=st["games"], note="per-fold primary vs pooled")
    dir_deltas = {}
    for d in DIRS:
        sub = oos[oos["dir"] == d]
        if len(sub) > 20:
            st = contrast_stats(sub, "p_pooled", "p_primary", "logloss", seed=SEED + 3200 + (0 if d == "under" else 1))
            dir_deltas[d] = st
            add_ledger(test_type="hist_dir", panel="hist", fold="pooled",
                       variant=f"primary_vs_pooled_logloss_{d}", metric="logloss", value=st["delta"],
                       p_value=st["p_cons"], p_game=st["p_game"], p_date=st["p_date"],
                       ci_game=st["ci_game"], ci_date=st["ci_date"], n=st["n"], dates=st["dates"],
                       games=st["games"], note=f"dir={d} primary vs pooled")
    pair_deltas = {}
    for pair in PREREG_PAIRS:
        sub = oos[oos["pair"] == pair]
        if len(sub) > 20:
            st = contrast_stats(sub, "p_pooled", "p_primary", "logloss", seed=SEED + 3300 + PREREG_PAIRS.index(pair))
            pair_deltas[pair] = st
            add_ledger(test_type="hist_pair", panel="hist", fold="pooled",
                       variant=f"primary_vs_pooled_logloss_{pair}", metric="logloss", value=st["delta"],
                       p_value=st["p_cons"], p_game=st["p_game"], p_date=st["p_date"],
                       ci_game=st["ci_game"], ci_date=st["ci_date"], n=st["n"], dates=st["dates"],
                       games=st["games"], note=f"pair={pair} primary vs pooled")
    # direction-specific state vs static for H2
    h2_state_static = {}
    for d in DIRS:
        sub = oos[oos["dir"] == d]
        for fam in ["clayton", "gumbel"]:
            if len(sub) > 20:
                tag = f"state_{fam}_vs_static_{d}"
                st = contrast_stats(sub, f"p_{fam}", f"p_state_{fam}", "logloss",
                                    seed=SEED + 3400 + (0 if d == "under" else 10) + (0 if fam == "clayton" else 1))
                h2_state_static[tag] = st
                add_ledger(test_type="h2_state_vs_static", panel="hist", fold="pooled",
                           variant=tag, metric="logloss", value=st["delta"], p_value=st["p_cons"],
                           p_game=st["p_game"], p_date=st["p_date"], ci_game=st["ci_game"],
                           ci_date=st["ci_date"], n=st["n"], dates=st["dates"], games=st["games"],
                           note=f"dir={d} state vs static {fam}")
    summary = {
        "n": int(len(oos)), "dates": int(oos["date"].nunique()),
        "games": int(oos["gid"].nunique()), "players": int(oos["pid"].nunique()),
        "joint_hit": float(oos["y"].mean()), "mean_p_ind": float(oos["b"].mean()),
        "observed_lift_vs_b": float(oos["y"].sum() / oos["b"].sum()) if oos["b"].sum() > 0 else float("nan"),
        "calibration": cal, "contrasts": contrasts, "fold_contrasts": fold_deltas,
        "direction_contrasts": dir_deltas, "pair_contrasts": pair_deltas,
        "h2_state_vs_static": h2_state_static, "folds": fold_info,
        "state_coefficients": model_params,
    }
    return summary


# ------------------------------------------------------------------ H2
def h2_analysis(oos, hist, thresholds):
    vol_thr = thresholds["vol_thr"]; sp_thr = thresholds["spread_thr"]
    d = oos.copy()
    d["flagged_vol"] = pd.to_numeric(d["prior_min_std"], errors="coerce") >= vol_thr
    d["flagged_spread"] = pd.to_numeric(d["abs_spread"], errors="coerce") >= sp_thr
    d["flagged_any"] = d["flagged_vol"] | d["flagged_spread"]
    d["p00_ind"] = (1 - d["u1"]) * (1 - d["u2"])
    d["both_fail"] = ((d["y1"] <= 0.5) & (d["y2"] <= 0.5)).astype(float)
    d["fail_resid"] = d["both_fail"] - d["p00_ind"]
    # primary p00 from p_primary
    d["p00_primary"] = 1.0 - d["u1"] - d["u2"] + d["p_primary"]
    out = {"thresholds": thresholds, "groups": {}, "contrasts": {}}
    for scope in ["under", "over", "both"]:
        sub = d if scope == "both" else d[d["dir"] == scope]
        if len(sub) == 0:
            continue
        g = {}
        for flag_col in ["flagged_any", "flagged_vol", "flagged_spread"]:
            f = sub[flag_col].to_numpy(bool)
            row = {}
            for label, m in [("flagged", f), ("unflagged", ~f)]:
                s = sub[m]
                row[label] = {
                    "n": int(len(s)), "dates": int(s["date"].nunique()),
                    "games": int(s["gid"].nunique()),
                    "both_fail_rate": float(s["both_fail"].mean()) if len(s) else float("nan"),
                    "p00_ind_mean": float(s["p00_ind"].mean()) if len(s) else float("nan"),
                    "failure_lift": float(s["both_fail"].mean() / s["p00_ind"].mean()) if len(s) and s["p00_ind"].mean() > 0 else float("nan"),
                    "fail_resid_mean": float(s["fail_resid"].mean()) if len(s) else float("nan"),
                    "p00_primary_mean": float(s["p00_primary"].mean()) if len(s) else float("nan"),
                }
            g[flag_col] = row
            bg = cluster_boot_diff_by_flag(sub["fail_resid"].to_numpy(), f, sub["gid"].to_numpy(), seed=SEED + 4000)
            bd = cluster_boot_diff_by_flag(sub["fail_resid"].to_numpy(), f, sub["date"].to_numpy(), seed=SEED + 4001)
            st = {"delta": bg["delta"], "ci_game": [bg["ci_lo"], bg["ci_hi"]],
                  "ci_date": [bd["ci_lo"], bd["ci_hi"]], "p_cons": max(bg["p"], bd["p"]),
                  "p_game": bg["p"], "p_date": bd["p"], "n": int(len(sub)),
                  "dates": int(sub["date"].nunique()), "games": int(sub["gid"].nunique())}
            out["contrasts"][f"{scope}_{flag_col}_fail_resid_diff"] = st
            add_ledger(test_type="h2", panel="hist", fold="pooled",
                       variant=f"h2_{scope}_{flag_col}_fail_resid_diff", metric="fail_resid_diff",
                       value=st["delta"], p_value=st["p_cons"], p_game=st["p_game"], p_date=st["p_date"],
                       ci_game=st["ci_game"], ci_date=st["ci_date"], n=st["n"], dates=st["dates"],
                       games=st["games"],
                       note=f"scope={scope} flag={flag_col}; residual=both_fail-(1-u1)(1-u2)")
        out["groups"][scope] = g
    # coefficient sign summary
    coefs = {}
    for fam in ["state_clayton", "state_gumbel"]:
        for dname in DIRS:
            rows = [r for r in out.get("_coef_source", [])] if False else []
    return out, d


# ------------------------------------------------------------------ incremental feature tests
def fit_incremental(train_df, feat, base_col="p_primary", min_n=50, l2=1e-3):
    d = train_df[train_df[feat].notna() & train_df[base_col].notna()].copy()
    if len(d) < min_n or d["y"].nunique() < 2:
        return None
    x = pd.to_numeric(d[feat], errors="coerce").to_numpy(float)
    mu = float(np.nanmean(x)); sd = float(np.nanstd(x))
    if not np.isfinite(sd) or sd <= 1e-12:
        return None
    z = np.clip((x - mu) / sd, -5, 5)
    off = logit(d[base_col].to_numpy(float), 1e-5)
    y = d["y"].to_numpy(float)
    b0 = logistic_fit(y, np.ones((len(d), 1)), off, l2=l2)
    X = np.column_stack([np.ones(len(d)), z])
    beta = logistic_fit(y, X, off, l2=l2)
    return {"mu": mu, "sd": sd, "b0": float(b0[0]), "beta": [float(x) for x in beta],
            "n_train": int(len(d)), "base_col": base_col}


def apply_incremental(df, feat, params, base_col="p_primary"):
    x = pd.to_numeric(df[feat], errors="coerce").to_numpy(float)
    valid = np.isfinite(x) & df[base_col].notna().to_numpy()
    x = np.where(valid, x, params["mu"])
    z = np.clip((x - params["mu"]) / params["sd"], -5, 5)
    off = logit(df[base_col].to_numpy(float), 1e-5)
    p_base = sigmoid(off + params["b0"])
    p_new = sigmoid(off + params["beta"][0] + params["beta"][1] * z)
    return p_base, p_new, valid


def eval_feature_test(p_base, p_new, dte, label, panel, note=""):
    y = dte["y"].to_numpy(float)
    d = logloss_vec(y, p_base) - logloss_vec(y, p_new)
    g = cluster_boot_delta(y, p_base, p_new, dte["gid"].astype(str).to_numpy(), "logloss", seed=SEED + 5001)
    dt = cluster_boot_delta(y, p_base, p_new, dte["date"].astype(str).to_numpy(), "logloss", seed=SEED + 5002)
    st = {"delta": float(d.mean()), "ci_game": [g["ci_lo"], g["ci_hi"]],
          "ci_date": [dt["ci_lo"], dt["ci_hi"]], "p_cons": max(g["p"], dt["p"]),
          "p_game": g["p"], "p_date": dt["p"], "n": int(len(dte)),
          "dates": int(dte["date"].astype(str).nunique()), "games": int(dte["gid"].astype(str).nunique())}
    add_ledger(test_type="feature_candidate", panel=panel, fold="pooled", variant=label,
               metric="delta_logloss_vs_primary", value=st["delta"], p_value=st["p_cons"],
               p_game=st["p_game"], p_date=st["p_date"], ci_game=st["ci_game"], ci_date=st["ci_date"],
               n=st["n"], dates=st["dates"], games=st["games"], note=note)
    return st


def wf_feature_test_f3(df, feat, base_col="p_primary", min_train=20, l2=1e-3):
    d = df[df[feat].notna() & df[base_col].notna()].copy()
    if len(d) < 30:
        return None
    d = d.sort_values("date").reset_index(drop=True)
    dates = sorted(d["date"].astype(str).unique().tolist())
    preds = []
    for dt in dates:
        tr = d[d["date"].astype(str) < dt]
        te = d[d["date"].astype(str) == dt]
        if len(tr) < min_train or len(te) == 0 or tr["y"].nunique() < 2:
            continue
        params = fit_incremental(tr, feat, base_col=base_col, min_n=min_train, l2=l2)
        if params is None:
            continue
        pb, pn, valid = apply_incremental(te, feat, params, base_col=base_col)
        z = te.loc[valid].copy()
        if len(z) == 0:
            continue
        z["_p_base_feat"] = pb[valid]; z["_p_new_feat"] = pn[valid]
        preds.append(z)
    if not preds:
        return None
    o = pd.concat(preds, ignore_index=True)
    p_base = o["_p_base_feat"].to_numpy(float); p_new = o["_p_new_feat"].to_numpy(float)
    y = o["y"].to_numpy(float)
    g = cluster_boot_delta(y, p_base, p_new, o["gid"].astype(str).to_numpy(), "logloss", seed=SEED + 5101)
    dt = cluster_boot_delta(y, p_base, p_new, o["date"].astype(str).to_numpy(), "logloss", seed=SEED + 5102)
    return {"delta": float(np.mean(logloss_vec(y, p_base) - logloss_vec(y, p_new))),
            "ci_game": [g["ci_lo"], g["ci_hi"]], "ci_date": [dt["ci_lo"], dt["ci_hi"]],
            "p_cons": max(g["p"], dt["p"]), "p_game": g["p"], "p_date": dt["p"],
            "n": int(len(o)), "dates": int(o["date"].astype(str).nunique()),
            "games": int(o["gid"].astype(str).nunique())}


def feature_discovery(hist_oos, train_pred, f3_oos):
    candidates = [
        ("min_vol_x_spread", "min_vol_x_spread", "hist"),
        ("box_fouls_pm_prior", "prior_fouls_pm_mean", "hist"),
        ("box_fga_pm_prior", "prior_fga_pm_mean", "hist"),
        ("box_3pa_share_prior", "prior_fg3a_share_mean", "hist"),
        ("box_3pm_rate_prior", "prior_fg3m_rate_mean", "hist"),
        ("prop_n_books_avg", "prop_n_books", "hist"),
        ("prop_vig_avg", "prop_vig", "hist"),
        ("prop_line_move", "prop_line_move", "hist"),
        ("pbp_q1_min_share_prior", "pbp_q1_min_share", "pbp"),
        ("pbp_q4_min_share_prior", "pbp_q4_min_share", "pbp"),
        ("pbp_stint_rate_prior", "pbp_stint_rate", "pbp"),
        ("pbp_usage_proxy_prior", "pbp_usage_proxy", "pbp"),
    ]
    results = {}
    # historical fixed-split train-only incremental tests
    for cand, col, kind in candidates:
        st = None
        if col in hist_oos.columns and col in train_pred.columns:
            preds = []
            notes = []
            for test_season, train_seasons in HIST_FOLDS:
                tr = train_pred[train_pred["test_season"] == test_season]
                te = hist_oos[hist_oos["test_season"] == test_season]
                params = fit_incremental(tr, col, base_col="p_primary", min_n=50)
                if params is None:
                    continue
                tb = te[te[col].notna() & te["p_primary"].notna()].reset_index(drop=True)
                if len(tb) == 0:
                    continue
                pb, pn, valid = apply_incremental(tb, col, params, base_col="p_primary")
                tb = tb.loc[valid].reset_index(drop=True)
                if len(tb) == 0:
                    continue
                tb["_p_base_feat"] = pb[valid]; tb["_p_new_feat"] = pn[valid]
                notes.append(params)
                preds.append(tb)
            if preds:
                o = pd.concat(preds, ignore_index=True)
                st = eval_feature_test(o["_p_base_feat"].to_numpy(float), o["_p_new_feat"].to_numpy(float),
                                       o, f"{cand}_hist", "hist",
                                       note=f"fixed-split train-only incremental; col={col}; params={json.dumps(notes)[:400]}")
            else:
                add_ledger(test_type="feature_candidate", panel="hist", fold="pooled",
                           variant=f"{cand}_hist", metric="delta_logloss_vs_primary", value=0.0,
                           p_value=1.0, n=0, dates=0, games=0, note=f"untestable/no coverage col={col}")
        else:
            add_ledger(test_type="feature_candidate", panel="hist", fold="pooled",
                       variant=f"{cand}_hist", metric="delta_logloss_vs_primary", value=0.0,
                       p_value=1.0, n=0, dates=0, games=0, note=f"untestable/no coverage col={col}")
        results[f"{cand}_hist"] = st
        # F3 test
        st_f3 = None
        if col in f3_oos.columns:
            if kind == "pbp":
                r = wf_feature_test_f3(f3_oos, col, base_col="p_primary", min_train=20)
                if r is not None:
                    st_f3 = r
                    add_ledger(test_type="feature_candidate", panel="f3", fold="pooled",
                               variant=f"{cand}_f3", metric="delta_logloss_vs_primary", value=r["delta"],
                               p_value=r["p_cons"], p_game=r["p_game"], p_date=r["p_date"],
                               ci_game=r["ci_game"], ci_date=r["ci_date"], n=r["n"], dates=r["dates"],
                               games=r["games"], note=f"F3 expanding-date WF; col={col}")
            else:
                # fit on historical OOS (strictly prior) and apply to F3 OOS
                params = fit_incremental(hist_oos, col, base_col="p_primary", min_n=50)
                if params is not None:
                    tb = f3_oos[f3_oos[col].notna() & f3_oos["p_primary"].notna()].reset_index(drop=True)
                    if len(tb) > 0:
                        pb, pn, valid = apply_incremental(tb, col, params, base_col="p_primary")
                        tb = tb.loc[valid].reset_index(drop=True)
                        if len(tb) > 0:
                            st_f3 = eval_feature_test(pb[valid], pn[valid], tb, f"{cand}_f3", "f3",
                                                      note=f"fit on historical OOS, apply F3 OOS; col={col}")
        if st_f3 is None:
            add_ledger(test_type="feature_candidate", panel="f3", fold="pooled",
                       variant=f"{cand}_f3", metric="delta_logloss_vs_primary", value=0.0,
                       p_value=1.0, n=0, dates=0, games=0, note=f"untestable/no coverage col={col}")
        results[f"{cand}_f3"] = st_f3
    return results



# ------------------------------------------------------------------ H3
def build_wide(df, thresholds, keys):
    ov = df[df["dir"] == "over"].drop_duplicates(keys).set_index(keys)
    un = df[df["dir"] == "under"].drop_duplicates(keys).set_index(keys)
    common = ov.index.intersection(un.index)
    if len(common) == 0:
        return pd.DataFrame()
    ov = ov.loc[common]; un = un.loc[common]
    w = pd.DataFrame(index=common)
    w["ask_prod_yes"] = ov["ask_prod"].to_numpy(float)
    w["ask_prod_no"] = un["ask_prod"].to_numpy(float)
    w["ask_yes1"] = ov["ask1"].to_numpy(float); w["ask_yes2"] = ov["ask2"].to_numpy(float)
    w["ask_no1"] = un["ask1"].to_numpy(float); w["ask_no2"] = un["ask2"].to_numpy(float)
    w["y_yy"] = ov["y"].to_numpy(float); w["y_nn"] = un["y"].to_numpy(float)
    w["prior_min_std"] = pd.to_numeric(ov["prior_min_std"], errors="coerce").to_numpy(float)
    w["abs_spread"] = pd.to_numeric(ov["abs_spread"], errors="coerce").to_numpy(float)
    w = w.reset_index()
    w["gid"] = w["gid"].astype(str)
    w["date"] = w["date"].astype(str)
    w["flagged_vol"] = w["prior_min_std"] >= thresholds["vol_thr"]
    w["flagged_spread"] = w["abs_spread"] >= thresholds["spread_thr"]
    w["flagged_any"] = w["flagged_vol"] | w["flagged_spread"]
    w["in_band_yes"] = (w["ask_yes1"].between(0.20, 0.80)) & (w["ask_yes2"].between(0.20, 0.80))
    w["in_band_no"] = (w["ask_no1"].between(0.20, 0.80)) & (w["ask_no2"].between(0.20, 0.80))
    w["fragile_yes"] = w["flagged_any"] & w["in_band_yes"]
    w["fragile_yes_no_band"] = w["flagged_any"] & w["in_band_yes"] & w["in_band_no"]
    return w


def h3_boot_subset(sub, label, variant, kind, fragile_col, caliper=True):
    if caliper:
        mask = sub[fragile_col] & ((sub["ask_prod_no"] - sub["ask_prod_yes"]).abs() <= 0.05)
    else:
        mask = sub[fragile_col]
    ds = sub[mask].copy()
    if len(ds) == 0:
        add_ledger(test_type="h3", panel=label, fold="pooled", variant=variant,
                   metric="survival_delta", value=0.0, p_value=1.0, n=0, dates=0, games=0,
                   note=f"kind={kind} fragile={fragile_col} caliper={caliper}; no rows")
        return {"n": 0, "dates": 0, "games": 0, "delta": None, "p_cons": 1.0}
    surv = (ds["y_nn"] - ds["y_yy"]).to_numpy(float)
    bg = cluster_boot_mean(surv, ds["gid"].to_numpy(), seed=SEED + 6001)
    bd = cluster_boot_mean(surv, ds["date"].to_numpy(), seed=SEED + 6002)
    st = {"n": int(len(ds)), "dates": int(ds["date"].nunique()), "games": int(ds["gid"].nunique()),
          "delta": float(surv.mean()), "ci_game": [bg["ci_lo"], bg["ci_hi"]],
          "ci_date": [bd["ci_lo"], bd["ci_hi"]], "p_cons": max(bg["p"], bd["p"]),
          "p_game": bg["p"], "p_date": bd["p"],
          "hit_yy": float(ds["y_yy"].mean()), "hit_nn": float(ds["y_nn"].mean()),
          "mean_ask_yes": float(ds["ask_prod_yes"].mean()),
          "mean_ask_no": float(ds["ask_prod_no"].mean())}
    add_ledger(test_type="h3", panel=label, fold="pooled", variant=variant,
               metric="survival_delta_nono_minus_yesyes", value=st["delta"], p_value=st["p_cons"],
               p_game=st["p_game"], p_date=st["p_date"], ci_game=st["ci_game"], ci_date=st["ci_date"],
               n=st["n"], dates=st["dates"], games=st["games"], note=f"kind={kind} fragile={fragile_col} caliper=0.05")
    # fee-adjusted diagnostic profit delta on single-leg ask products
    fee_y = fee_ceil(ds["ask_prod_yes"].to_numpy(float)); fee_n = fee_ceil(ds["ask_prod_no"].to_numpy(float))
    prof_y = ds["y_yy"].to_numpy(float) - ds["ask_prod_yes"].to_numpy(float) - fee_y
    prof_n = ds["y_nn"].to_numpy(float) - ds["ask_prod_no"].to_numpy(float) - fee_n
    dp = prof_n - prof_y
    bgp = cluster_boot_mean(dp, ds["gid"].to_numpy(), seed=SEED + 6011)
    bdp = cluster_boot_mean(dp, ds["date"].to_numpy(), seed=SEED + 6012)
    st["profit_delta"] = float(dp.mean())
    st["profit_ci_game"] = [bgp["ci_lo"], bgp["ci_hi"]]
    st["profit_ci_date"] = [bdp["ci_lo"], bdp["ci_hi"]]
    st["profit_p_cons"] = max(bgp["p"], bdp["p"])
    st["profit_roi_yy"] = float(prof_y.sum() / np.maximum((ds["ask_prod_yes"] + fee_y).sum(), 1e-9))
    st["profit_roi_nn"] = float(prof_n.sum() / np.maximum((ds["ask_prod_no"] + fee_n).sum(), 1e-9))
    add_ledger(test_type="h3_roi_diag", panel=label, fold="pooled", variant=variant + "_profit_delta",
               metric="fee_adjusted_profit_delta_diag", value=st["profit_delta"],
               p_value=st["profit_p_cons"], ci_game=st["profit_ci_game"], ci_date=st["profit_ci_date"],
               n=st["n"], dates=st["dates"], games=st["games"],
               note="single-leg ask product diagnostic only; not executable combo ROI")
    return st


def h3_decile_match(w, label, fragile_col="fragile_yes"):
    sub = w[w[fragile_col]].copy()
    if len(sub) < 20:
        add_ledger(test_type="h3", panel=label, fold="pooled", variant=f"h3_{label}_decile_match",
                   metric="survival_delta_nono_minus_yesyes", value=0.0, p_value=1.0,
                   n=int(len(sub)), dates=int(sub["date"].nunique()) if len(sub) else 0,
                   games=int(sub["gid"].nunique()) if len(sub) else 0,
                   note="insufficient rows for decile matching")
        return {"n": int(len(sub)), "delta": None, "p_cons": 1.0}
    long = pd.concat([
        pd.DataFrame({"price": sub["ask_prod_yes"].to_numpy(float), "hit": sub["y_yy"].to_numpy(float),
                      "side": 0, "gid": sub["gid"].astype(str).to_numpy(), "date": sub["date"].astype(str).to_numpy()}),
        pd.DataFrame({"price": sub["ask_prod_no"].to_numpy(float), "hit": sub["y_nn"].to_numpy(float),
                      "side": 1, "gid": sub["gid"].astype(str).to_numpy(), "date": sub["date"].astype(str).to_numpy()}),
    ], ignore_index=True)
    long["bin"] = pd.qcut(long["price"].rank(method="first"), 10, labels=False).astype(int)
    codes, uniq = pd.factorize(long["gid"])
    k = len(uniq); nb = int(long["bin"].max()) + 1
    S = np.zeros((k, nb, 2)); C = np.zeros((k, nb, 2))
    np.add.at(S, (codes, long["bin"].to_numpy(), long["side"].to_numpy()), long["hit"].to_numpy(float))
    np.add.at(C, (codes, long["bin"].to_numpy(), long["side"].to_numpy()), 1.0)
    def _stat(Sb, Cb):
        n0 = Cb[:, 0]; n1 = Cb[:, 1]
        m0 = Sb[:, 0] / np.maximum(n0, 1); m1 = Sb[:, 1] / np.maximum(n1, 1)
        wb = n0 + n1; valid = (n0 > 0) & (n1 > 0)
        if valid.sum() == 0 or wb[valid].sum() <= 0:
            return np.nan
        return float(np.sum((m1[valid] - m0[valid]) * wb[valid]) / np.sum(wb[valid]))
    obs = _stat(S.sum(0), C.sum(0))
    rng = np.random.default_rng(SEED + 6100)
    outs = np.empty(B_BOOT)
    for b in range(B_BOOT):
        ii = rng.integers(0, k, k)
        outs[b] = _stat(S[ii].sum(0), C[ii].sum(0))
    outs = outs[np.isfinite(outs)]
    lo, hi = np.percentile(outs, [2.5, 97.5]) if len(outs) else (np.nan, np.nan)
    p = float((np.sum(outs <= 0) + 1) / (len(outs) + 1)) if len(outs) else 1.0
    add_ledger(test_type="h3", panel=label, fold="pooled", variant=f"h3_{label}_decile_match",
               metric="survival_delta_nono_minus_yesyes", value=obs, p_value=p,
               ci_game=[lo, hi], ci_date=[lo, hi], n=int(len(sub)),
               dates=int(sub["date"].nunique()), games=int(sub["gid"].nunique()),
               note="ask-product decile matched weighted survival difference; no caliper")
    return {"n": int(len(sub)), "dates": int(sub["date"].nunique()),
            "games": int(sub["gid"].nunique()), "delta": obs,
            "ci_game": [lo, hi], "ci_date": [lo, hi], "p_cons": p}


def h3_analysis(hist_oos_flagged, f3_oos_flagged, thresholds):
    log("H3 historical wide")
    hi = hist_oos_flagged.copy()
    hi["date"] = hi["date"].astype(str); hi["gid"] = hi["gid"].astype(str); hi["pid"] = hi["pid"].astype(str)
    w_hist = build_wide(hi, thresholds, ["date", "gid", "pid", "pair"])
    h3_hist = {}
    if len(w_hist):
        h3_hist["primary_fragile_matched"] = h3_boot_subset(w_hist, "hist", "h3_hist_fragile_matched",
                                                            "fragile", "fragile_yes", True)
        h3_hist["fragile_unmatched"] = h3_boot_subset(w_hist, "hist", "h3_hist_fragile_unmatched",
                                                      "fragile", "fragile_yes", False)
        h3_hist["fragile_both_band_matched"] = h3_boot_subset(w_hist, "hist", "h3_hist_fragile_both_band_matched",
                                                              "fragile_both_band", "fragile_yes_no_band", True)
        h3_hist["decile_match"] = h3_decile_match(w_hist, "hist", "fragile_yes")
    log("H3 F3 wide")
    fi = f3_oos_flagged.copy()
    fi["date"] = fi["date"].astype(str); fi["gid"] = fi["gid"].astype(str); fi["pid"] = fi["pid"].astype(str)
    w_f3 = build_wide(fi, thresholds, ["date", "gid", "pid", "pair", "snapshot_ts_utc"])
    h3_f3 = {}
    if len(w_f3):
        h3_f3["primary_fragile_matched"] = h3_boot_subset(w_f3, "f3", "h3_f3_fragile_matched",
                                                          "fragile", "fragile_yes", True)
        h3_f3["fragile_unmatched"] = h3_boot_subset(w_f3, "f3", "h3_f3_fragile_unmatched",
                                                    "fragile", "fragile_yes", False)
        h3_f3["fragile_both_band_matched"] = h3_boot_subset(w_f3, "f3", "h3_f3_fragile_both_band_matched",
                                                            "fragile_both_band", "fragile_yes_no_band", True)
        h3_f3["decile_match"] = h3_decile_match(w_f3, "f3", "fragile_yes")
    return {"hist": h3_hist, "f3": h3_f3, "n_wide_hist": int(len(w_hist)), "n_wide_f3": int(len(w_f3))}


# ------------------------------------------------------------------ F3 helpers
def attach_b1(f3, path):
    if not Path(path).exists():
        f3["p_b1_ind"] = np.nan
        return f3, {"available": False, "rows_file": 0, "coverage": 0.0}
    sc = pd.read_parquet(path)
    sc["et_date"] = sc["et_date"].astype(str)
    sc["player_norm"] = sc["player_norm"].map(norm_sp)
    mmap = {"player_points": "pts", "player_rebounds": "reb", "player_assists": "ast", "player_threes": "tpm"}
    sc["mk"] = sc["market"].map(mmap)
    sc["line_r"] = pd.to_numeric(sc["line"], errors="coerce").round(3)
    sc["cons_fair_over"] = pd.to_numeric(sc["cons_fair_over"], errors="coerce")
    sc = sc.dropna(subset=["player_norm", "mk", "line_r", "cons_fair_over"])
    sc = sc.drop_duplicates(["et_date", "player_norm", "mk", "line_r"], keep="first")
    f3 = f3.copy()
    f3["player_norm"] = f3["player"].map(norm_sp)
    f3["line1_r"] = pd.to_numeric(f3["line1"], errors="coerce").round(3)
    f3["line2_r"] = pd.to_numeric(f3["line2"], errors="coerce").round(3)
    for i, mk, ln in [(1, "m1", "line1_r"), (2, "m2", "line2_r")]:
        sfx = sc[["et_date", "player_norm", "mk", "line_r", "cons_fair_over"]].copy()
        sfx = sfx.rename(columns={"mk": mk, "line_r": ln, "cons_fair_over": f"b1_fair_over_{i}"})
        f3 = f3.merge(sfx, on=["et_date", "player_norm", mk, ln], how="left")
    f1 = pd.to_numeric(f3["b1_fair_over_1"], errors="coerce").to_numpy(float)
    f2 = pd.to_numeric(f3["b1_fair_over_2"], errors="coerce").to_numpy(float)
    is_over = f3["dir"].to_numpy() == "over"
    q1 = np.where(is_over, f1, 1.0 - f1); q2 = np.where(is_over, f2, 1.0 - f2)
    f3["p_b1_ind"] = q1 * q2
    f3.loc[~np.isfinite(f3["p_b1_ind"]), "p_b1_ind"] = np.nan
    cov = float(f3["p_b1_ind"].notna().mean()) if len(f3) else 0.0
    audit = {"available": True, "rows_file": int(len(sc)), "date_min": str(sc["et_date"].min()),
             "date_max": str(sc["et_date"].max()), "coverage_all": cov,
             "n_matched": int(f3["p_b1_ind"].notna().sum())}
    return f3, audit


def roi_diag(df, p_col, price_col="ask_prod", label="", select=True):
    if len(df) == 0:
        return {"label": label, "n": 0, "dates": 0, "games": 0, "roi": None, "ci_game": [None, None],
                "ci_date": [None, None], "p_cons": 1.0}
    cost = np.clip(pd.to_numeric(df[price_col], errors="coerce").to_numpy(float), 0, 1)
    fee = fee_ceil(cost); total = cost + fee
    profit = df["y"].to_numpy(float) - total
    sel = (df[p_col].to_numpy(float) > total) if select else np.ones(len(df), dtype=bool)
    ds = df[sel]; ps = profit[sel]; cs = total[sel]
    if len(ds) == 0:
        return {"label": label, "n": 0, "dates": 0, "games": 0, "roi": None,
                "ci_game": [None, None], "ci_date": [None, None], "p_cons": 1.0,
                "mean_cost": None, "hit": None, "sum_profit": 0.0, "sum_cost": 0.0}
    rg = cluster_boot_ratio(ps, cs, ds["gid"].astype(str).to_numpy(), seed=SEED + 41)
    rd = cluster_boot_ratio(ps, cs, ds["date"].astype(str).to_numpy(), seed=SEED + 42)
    return {"label": label, "n": int(len(ds)), "dates": int(ds["date"].nunique()),
            "games": int(ds["gid"].nunique()), "roi": rg["value"],
            "ci_game": [rg["ci_lo"], rg["ci_hi"]], "p_game": rg["p"],
            "ci_date": [rd["ci_lo"], rd["ci_hi"]], "p_date": rd["p"],
            "p_cons": max(rg["p"], rd["p"]), "mean_cost": float(np.mean(cs)),
            "hit": float(ds["y"].mean()), "sum_profit": float(np.sum(ps)),
            "sum_cost": float(np.sum(cs))}


def f3_analysis(f3, hist, split, b1_path):
    f3 = f3.copy()
    f3["et_date"] = f3["et_date"].astype(str); f3["date"] = f3["et_date"]
    f3["gid"] = f3["game_id"].astype(str); f3["pid"] = f3["pid"].astype(str)
    f3["game_id"] = f3["game_id"].astype(str)
    f3 = f3[(f3["et_date"] >= MIN_F3_DATE) & (f3["et_date"] <= MAX_F3_DATE)]
    f3 = f3[~f3["et_date"].str.slice(5, 10).isin(BAD_MMDD)].reset_index(drop=True)
    f3["u1"] = pd.to_numeric(f3["q1"], errors="coerce")
    f3["u2"] = pd.to_numeric(f3["q2"], errors="coerce")
    f3["y1"] = pd.to_numeric(f3["y1"], errors="coerce")
    f3["y2"] = pd.to_numeric(f3["y2"], errors="coerce")
    f3 = f3[(f3["u1"] > 0.01) & (f3["u1"] < 0.99) & (f3["u2"] > 0.01) & (f3["u2"] < 0.99)].reset_index(drop=True)
    f3, b1_audit = attach_b1(f3, b1_path)
    hist_all = hist.reset_index(drop=True)
    oos_frames = []
    refit_info = []
    for f in split["designs"]["B"]["folds"]:
        tr_f3 = f3[(f3["et_date"] >= f["train_start"]) & (f3["et_date"] <= f["train_end"])].reset_index(drop=True)
        te_f3 = f3[(f3["et_date"] >= f["test_start"]) & (f3["et_date"] <= f["test_end"])].reset_index(drop=True)
        if len(te_f3) == 0:
            continue
        refit_train = pd.concat([hist_all, tr_f3], ignore_index=True)
        zcfg, zfun = state_z(refit_train, refit_train)
        models_by_cell = {}
        fam_pick = {}
        for pair in PREREG_PAIRS:
            for d in DIRS:
                trc = refit_train[(refit_train["pair"] == pair) & (refit_train["dir"] == d)].reset_index(drop=True)
                if len(trc) < 50:
                    continue
                models = fit_cell_models(trc, zfun, fit_families=("clayton", "gumbel", "state_clayton", "state_gumbel"))
                models_by_cell[(pair, d)] = models
                fam_pick[f"{pair}|{d}"] = models.get("primary_family")
        te_pred = apply_predictions(te_f3, models_by_cell, zfun)
        te_pred["fold"] = f"fold{f['fold']}"
        te_pred["fold_num"] = int(f["fold"])
        oos_frames.append(te_pred)
        refit_info.append({"fold": f"fold{f['fold']}", "train_start": f["train_start"],
                           "train_end": f["train_end"], "test_start": f["test_start"],
                           "test_end": f["test_end"], "n_f3_train": int(len(tr_f3)),
                           "n_test": int(len(te_f3)), "primary_family": fam_pick})
        log(f"F3 refit fold{f['fold']} train_rows_f3={len(tr_f3)} test_rows={len(te_f3)}")
    f3_oos = pd.concat(oos_frames, ignore_index=True)
    # frozen historical model
    zcfg_f, zfun_f = state_z(hist_all, hist_all)
    frozen = {}
    for pair in PREREG_PAIRS:
        for d in DIRS:
            trc = hist_all[(hist_all["pair"] == pair) & (hist_all["dir"] == d)].reset_index(drop=True)
            if len(trc) >= 50:
                frozen[(pair, d)] = fit_cell_models(trc, zfun_f, fit_families=("clayton", "gumbel", "state_clayton", "state_gumbel"))
    f3_oos["p_primary_frozen"] = apply_predictions(f3_oos, frozen, zfun_f)["p_primary"]
    fb = f3_oos[f3_oos["in_band"].astype(bool)].copy().reset_index(drop=True)
    pred_cols = ["p_ind", "p_pooled", "p_clayton", "p_gumbel", "p_state_clayton",
                 "p_state_gumbel", "p_primary", "p_primary_frozen", "p_b1_ind"]
    cal = calibration_summary(fb, pred_cols)
    contrasts = {}
    specs = [
        ("p_pooled", "p_primary", "logloss", "primary_vs_pooled_logloss"),
        ("p_pooled", "p_primary", "brier", "primary_vs_pooled_brier"),
        ("p_ind", "p_primary", "logloss", "primary_vs_kalshi_mid_logloss"),
        ("p_ind", "p_primary", "brier", "primary_vs_kalshi_mid_brier"),
        ("p_ind", "p_primary_frozen", "logloss", "frozen_vs_kalshi_mid_logloss"),
        ("p_ind", "p_primary_frozen", "brier", "frozen_vs_kalshi_mid_brier"),
    ]
    for i, (base, new, met, tag) in enumerate(specs):
        st = contrast_stats(fb, base, new, met, seed=SEED + 7000 + i)
        contrasts[tag] = st
        add_ledger(test_type="f3_contrast", panel="f3", fold="pooled", variant=tag, metric=met,
                   value=st["delta"], p_value=st["p_cons"], p_game=st["p_game"], p_date=st["p_date"],
                   ci_game=st["ci_game"], ci_date=st["ci_date"], n=st["n"], dates=st["dates"],
                   games=st["games"], note=f"primary-band F3 canonical Design B; base={base} new={new}")
    fold_deltas = {}
    for fold in sorted(fb["fold"].dropna().unique().tolist()):
        sub = fb[fb["fold"] == fold]
        if len(sub) > 20:
            st = contrast_stats(sub, "p_pooled", "p_primary", "logloss", seed=SEED + 7100 + len(fold_deltas))
            fold_deltas[fold] = st
            add_ledger(test_type="f3_fold", panel="f3", fold=fold, variant="primary_vs_pooled_logloss",
                       metric="logloss", value=st["delta"], p_value=st["p_cons"], p_game=st["p_game"],
                       p_date=st["p_date"], ci_game=st["ci_game"], ci_date=st["ci_date"],
                       n=st["n"], dates=st["dates"], games=st["games"], note="F3 fold primary vs pooled")
    # B1 subset
    b1 = {}
    b1_sub = fb[fb["p_b1_ind"].notna()].copy()
    if len(b1_sub) >= 20:
        for met in ["logloss", "brier"]:
            st = contrast_stats(b1_sub, "p_b1_ind", "p_primary", met, seed=SEED + 7200 + (0 if met == "logloss" else 1))
            b1[f"primary_vs_b1_{met}"] = st
            add_ledger(test_type="f3_b1", panel="f3", fold="pooled", variant=f"primary_vs_b1_{met}",
                       metric=met, value=st["delta"], p_value=st["p_cons"], p_game=st["p_game"],
                       p_date=st["p_date"], ci_game=st["ci_game"], ci_date=st["ci_date"],
                       n=st["n"], dates=st["dates"], games=st["games"], note="B1 close subset")
        for met in ["logloss", "brier"]:
            st = contrast_stats(b1_sub, "p_b1_ind", "p_primary_frozen", met, seed=SEED + 7210 + (0 if met == "logloss" else 1))
            b1[f"frozen_vs_b1_{met}"] = st
            add_ledger(test_type="f3_b1", panel="f3", fold="pooled", variant=f"frozen_vs_b1_{met}",
                       metric=met, value=st["delta"], p_value=st["p_cons"], p_game=st["p_game"],
                       p_date=st["p_date"], ci_game=st["ci_game"], ci_date=st["ci_date"],
                       n=st["n"], dates=st["dates"], games=st["games"], note="B1 close subset frozen")
    b1_cov_all = float(f3["p_b1_ind"].notna().mean()) if len(f3) else 0.0
    b1_cov_fb = float(fb["p_b1_ind"].notna().mean()) if len(fb) else 0.0
    # ROI diagnostics
    roi = {}
    for pcol, tag in [("p_primary", "primary_selected"), ("p_pooled", "pooled_selected"),
                      ("p_primary_frozen", "frozen_selected")]:
        r = roi_diag(fb, pcol, label=tag, select=True)
        roi[tag] = r
        add_ledger(test_type="roi_diag", panel="f3", fold="pooled", variant=f"roi_diag_{tag}",
                   metric="fee_adjusted_roi_product_of_asks_diag", value=r["roi"] if r["roi"] is not None else 0.0,
                   p_value=r["p_cons"], ci_game=r["ci_game"], ci_date=r["ci_date"],
                   n=r["n"], dates=r["dates"], games=r["games"],
                   note="product-of-single-leg-asks diagnostic only; NOT executable combo ROI")
    r_all = roi_diag(fb, "p_primary", label="all_band", select=False)
    roi["all_band"] = r_all
    add_ledger(test_type="roi_diag", panel="f3", fold="pooled", variant="roi_diag_all_band",
               metric="fee_adjusted_roi_product_of_asks_diag", value=r_all["roi"] if r_all["roi"] is not None else 0.0,
               p_value=r_all["p_cons"], ci_game=r_all["ci_game"], ci_date=r_all["ci_date"],
               n=r_all["n"], dates=r_all["dates"], games=r_all["games"],
               note="product-of-single-leg-asks diagnostic only; NOT executable combo ROI")
    # price-matched placebo (permute lift within fold x ask-product decile)
    fb_p = fb.reset_index(drop=True).copy()
    rng = np.random.default_rng(SEED + 77)
    fb_p["_lift"] = np.clip(fb_p["p_primary"].to_numpy(float) / np.maximum(fb_p["b"].to_numpy(float), 1e-9), 1e-6, 1e6)
    fb_p["_bin"] = fb_p.groupby("fold")["ask_prod"].transform(lambda s: pd.qcut(s.rank(method="first"), 10, labels=False))
    perm = fb_p["_lift"].to_numpy(float).copy()
    for (fold, bn), grp in fb_p.groupby(["fold", "_bin"]):
        ii = grp.index.to_numpy()
        perm[ii] = rng.permutation(grp["_lift"].to_numpy(float))
    fb_p["p_placebo"] = np.clip(fb_p["b"].to_numpy(float) * perm, 1e-5, 1 - 1e-5)
    placebo = {}
    for met in ["logloss", "brier"]:
        st = contrast_stats(fb_p, "p_placebo", "p_primary", met, seed=SEED + 7400 + (0 if met == "logloss" else 1))
        placebo[f"placebo_vs_primary_{met}"] = st
        add_ledger(test_type="placebo", panel="f3", fold="pooled", variant=f"placebo_vs_primary_{met}",
                   metric=met, value=st["delta"], p_value=st["p_cons"], p_game=st["p_game"],
                   p_date=st["p_date"], ci_game=st["ci_game"], ci_date=st["ci_date"],
                   n=st["n"], dates=st["dates"], games=st["games"], note="price-matched placebo")
    r_pla = roi_diag(fb_p, "p_placebo", label="placebo_selected", select=True)
    placebo["roi_placebo_selected"] = r_pla
    add_ledger(test_type="placebo", panel="f3", fold="pooled", variant="roi_diag_placebo_selected",
               metric="fee_adjusted_roi_product_of_asks_diag",
               value=r_pla["roi"] if r_pla["roi"] is not None else 0.0,
               p_value=r_pla["p_cons"], ci_game=r_pla["ci_game"], ci_date=r_pla["ci_date"],
               n=r_pla["n"], dates=r_pla["dates"], games=r_pla["games"],
               note="price-matched placebo; diagnostic only")
    # gate checks
    dates_in_band_test = int(fb["date"].nunique())
    gc_log = contrasts["primary_vs_kalshi_mid_logloss"]
    gc_bri = contrasts["primary_vs_kalshi_mid_brier"]
    gate = {
        "n_ge_50": bool(len(fb) >= 50),
        "dates_ge_15_primary_band": bool(dates_in_band_test >= 15),
        "f3_coverage_15plus_dates_23k_legs": None,
        "real_combo_quote_panel_available": False,
        "executable_combo_roi_testable": False,
        "product_of_asks_is_diagnostic_only": True,
        "model_beats_kalshi_mid_logloss": bool(gc_log["delta"] > 0),
        "model_beats_kalshi_mid_brier": bool(gc_bri["delta"] > 0),
        "b1_coverage_ge_50": bool(b1_cov_fb >= 0.50),
        "model_beats_b1_logloss": bool(b1.get("primary_vs_b1_logloss", {}).get("delta", -1) > 0),
        "model_beats_b1_brier": bool(b1.get("primary_vs_b1_brier", {}).get("delta", -1) > 0),
        "roi_primary_selected_gt0": bool(roi["primary_selected"]["roi"] is not None and roi["primary_selected"]["roi"] > 0),
        "roi_ci_both_lower_gt0": bool(roi["primary_selected"]["ci_game"][0] is not None and
                                     roi["primary_selected"]["ci_game"][0] > 0 and
                                     roi["primary_selected"]["ci_date"][0] > 0),
        "placebo_beaten_logloss": bool(placebo["placebo_vs_primary_logloss"]["delta"] > 0),
    }
    summary = {
        "n_oos_all": int(len(f3_oos)), "n_primary_band": int(len(fb)),
        "dates_primary_band": dates_in_band_test, "games_primary_band": int(fb["gid"].nunique()),
        "dates_all_oos": int(f3_oos["date"].nunique()),
        "calibration": cal, "contrasts": contrasts, "fold_contrasts": fold_deltas,
        "b1": {"audit": b1_audit, "coverage_all": b1_cov_all, "coverage_primary_band": b1_cov_fb,
               "contrasts": b1}, "roi_diagnostic": roi, "placebo": placebo,
        "refit": refit_info, "gate_checks": gate,
        "primary_band_definition": "chosen-side ask in [0.20,0.80] both legs; spread<=0.05; DNP/void excluded; exact box settlement consistency",
    }
    return summary, f3_oos, fb, b1_audit


def json_safe(o):
    if isinstance(o, dict):
        return {str(k): json_safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [json_safe(v) for v in o]
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
        return None
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return o



def main():
    log("loading compact prepared panels")
    hist = pd.read_parquet(find_input("hist_pairs.parquet"))
    f3 = pd.read_parquet(find_input("f3_pairs.parquet"))
    prep = json.load(open(find_input("prep_audit.json")))
    split = json.load(open(find_input("fbq911_canonical_dec2026_split.json")))
    hist["date"] = hist["date"].astype(str); hist["gid"] = hist["gid"].astype(str)
    hist["pid"] = hist["pid"].astype(str); hist["season"] = hist["season"].astype(str)
    hist = hist[~hist["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    hist = hist[(hist["u1"] > 0.02) & (hist["u1"] < 0.98) &
                (hist["u2"] > 0.02) & (hist["u2"] < 0.98)].copy()
    hist = hist[(hist["y1"].isin([0, 1])) & (hist["y2"].isin([0, 1]))].reset_index(drop=True)
    log(f"hist rows={len(hist)} dates={hist['date'].nunique()} games={hist['gid'].nunique()} seasons={hist.groupby('season').size().to_dict()}")
    tr24 = hist[hist["season"] == "2023-24"]
    thresholds = {
        "vol_thr": float(pd.to_numeric(tr24["prior_min_std"], errors="coerce").quantile(0.67)),
        "spread_thr": float(pd.to_numeric(tr24["abs_spread"], errors="coerce").quantile(0.67)),
    }
    log(f"H2 thresholds from 2023-24: {thresholds}")
    log("running historical copula walk-forward")
    hist_oos, train_pred, fold_info, model_params = run_hist(hist)
    log("historical contrasts and ledger")
    hist_summary = hist_analysis(hist, hist_oos, train_pred, fold_info, model_params)
    log("H2 tail conditioning")
    h2_out, hist_oos_flagged = h2_analysis(hist_oos, hist, thresholds)
    coef_summary = {}
    for fam in ["state_clayton", "state_gumbel"]:
        for dname in DIRS:
            rows = [r for r in model_params if r["family"] == fam and r["dir"] == dname]
            coef_summary[f"{fam}_{dname}"] = {
                "n_fits": len(rows),
                "mean_a1_vol": float(np.mean([r["a1"] for r in rows])) if rows else None,
                "frac_a1_pos": float(np.mean([r["a1"] > 0 for r in rows])) if rows else None,
                "mean_a2_spread": float(np.mean([r["a2"] for r in rows])) if rows else None,
                "frac_a2_pos": float(np.mean([r["a2"] > 0 for r in rows])) if rows else None,
            }
    h2_out["coefficient_summary"] = coef_summary
    log("F3 Dec-2026 canonical Design B evaluation")
    f3_summary, f3_oos, fb, b1_audit = f3_analysis(f3, hist, split, find_input("sharp_cons_f3.parquet"))
    f3_summary["gate_checks"]["f3_coverage_15plus_dates_23k_legs"] = bool(prep["f3_coverage"]["gate_15_dates_23k_legs"])
    f3_oos_flagged = f3_oos.copy()
    f3_oos_flagged["flagged_vol"] = pd.to_numeric(f3_oos_flagged["prior_min_std"], errors="coerce") >= thresholds["vol_thr"]
    f3_oos_flagged["flagged_spread"] = pd.to_numeric(f3_oos_flagged["abs_spread"], errors="coerce") >= thresholds["spread_thr"]
    f3_oos_flagged["flagged_any"] = f3_oos_flagged["flagged_vol"] | f3_oos_flagged["flagged_spread"]
    log("H3 fragile YES/YES to NO/NO switch analysis")
    h3_out = h3_analysis(hist_oos_flagged, f3_oos_flagged, thresholds)
    log("mandatory autonomous feature discovery")
    feat = feature_discovery(hist_oos, train_pred, fb)
    log(f"feature discovery done; ledger rows={len(LEDGER)}")
    # -------------------- multiple testing
    ledger_df = pd.DataFrame(LEDGER)
    ledger_df["p_value"] = pd.to_numeric(ledger_df["p_value"], errors="coerce").clip(0, 1).fillna(1.0)
    q, holm = bh_holm(ledger_df["p_value"].to_numpy())
    ledger_df["bh_q"] = q; ledger_df["holm_p"] = holm
    ledger_df.to_csv(OUT_DIR / "fbq992_multiple_testing_ledger.csv", index=False)
    prim_idxs = [i for i, r in enumerate(LEDGER) if r.get("test_type") == "primary"]
    prim_i = prim_idxs[0]
    pr_row = ledger_df.iloc[prim_i].to_dict()
    pr_entry = LEDGER[prim_i]
    pd_delta = float(pr_row["value"])
    pd_ci_g = list(pr_entry.get("ci_game", [None, None]))
    pd_ci_d = list(pr_entry.get("ci_date", [None, None]))
    pd_bh = float(pr_row["bh_q"]); pd_holm = float(pr_row["holm_p"])
    fold_cons = all(v["delta"] > 0 for v in hist_summary["fold_contrasts"].values()) and len(hist_summary["fold_contrasts"]) >= 2
    dir_cons = all(v["delta"] > 0 for v in hist_summary["direction_contrasts"].values()) and len(hist_summary["direction_contrasts"]) >= 2
    primary_sig = bool(pd_delta > 0 and pd_ci_g[0] is not None and pd_ci_g[0] > 0 and
                       pd_ci_d[0] is not None and pd_ci_d[0] > 0 and pd_bh <= 0.05 and pd_holm <= 0.05)
    deployable = bool(primary_sig and fold_cons and dir_cons)
    edge = False  # no real synchronized same-player 2-stat combo quote panel; single-leg ask products are diagnostic only
    verdict = "DEPLOYABLE FIX" if deployable else "NO EDGE"
    if not primary_sig and hist_summary["n"] < 100:
        verdict = "INCONCLUSIVE"
    primary_out = {
        "contrast": "state-dependent asymmetric copula vs FBQ-978 pooled pair-direction lift",
        "metric": "mean(logloss_pooled - logloss_primary); positive = copula better",
        "delta_logloss": pd_delta, "ci_game": pd_ci_g, "ci_date": pd_ci_d,
        "p_cons": float(pr_row["p_value"]), "bh_q": pd_bh, "holm_p": pd_holm,
        "n": int(pr_row["n"]), "dates": int(pr_row["dates"]), "games": int(pr_row["games"]),
        "fold_consistent": bool(fold_cons), "direction_consistent": bool(dir_cons),
        "pass": primary_sig, "deployable_rule": deployable,
    }
    ledger_summary = {
        "n_rows": int(len(ledger_df)),
        "by_test_type": {str(k): int(v) for k, v in ledger_df.groupby("test_type").size().items()},
        "bh_q_le_005_rows": int((ledger_df["bh_q"] <= 0.05).sum()),
        "holm_le_005_rows": int((ledger_df["holm_p"] <= 0.05).sum()),
        "note": "global BH/Holm across all ledger rows including all feature candidates and F3/ROI diagnostics",
    }
    metrics = {
        "study": STUDY,
        "title": "NBA same-player t, Clayton and Gumbel copulas for shared-failure tails",
        "verdict": verdict, "edge": bool(edge), "deployable_fix": bool(deployable),
        "confidence": "moderate-high" if primary_sig else "moderate",
        "primary": primary_out,
        "historical_nba": hist_summary,
        "h2_tail_conditioning": h2_out,
        "h3_switch_yesyes_to_nono": h3_out,
        "f3_dec2026": f3_summary,
        "f3_gate_checks": f3_summary["gate_checks"],
        "feature_discovery": feat,
        "multiple_testing": ledger_summary,
        "prep_audit": prep,
        "real_combo_scan": prep.get("real_combo_scan"),
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "real_vig_historical": "consensus_main only",
            "fee_formula": "ceil(0.07*p*(1-p)*100)/100",
            "spread_max": 0.05,
            "et_date_join": "UTC game_start_utc -> America/New_York ET slate_date; DNP/void excluded",
            "no_fit_nov28_29": True,
            "holdout_dates_untouched": ["2026-12-28", "2026-12-29"],
            "real_combo_quote_panel_available": False,
            "product_of_asks_is_diagnostic_only": True,
            "maker_roi_claim": False,
            "sqlite_opens": 0,
            "no_bets_or_trading_apis": True,
            "compute_offload": "prep bounded local (DuckDB single-thread <=350MB); modeling via CoS-108 router (Runpod first, Agent37 fallback)",
        },
        "next_branches": [
            "Collect >=15 ET dates of synchronized real same-player two-stat combo/RFQ asks (including NO/NO sides) and test fee-adjusted break-even directly against the pooled-lift/copula joint probabilities.",
            "Extend multi-season PBP/stint/lineup and shot-diet coverage beyond the 6 cached Dec-20..26 ET dates so rotation and shared-failure tail candidates can be tested on full-season samples.",
        ],
        "artifacts": {
            "report": "research/freebuff_runs/fbq992_corr_nba_shared_failure_tail_copulas.md",
            "metrics": "research/freebuff_runs/fbq992_corr_nba_shared_failure_tail_copulas.json",
            "script": "research/freebuff_runs/fbq992_corr_nba_shared_failure_tail_copulas.py",
            "preregistration": "research/freebuff_runs/fbq992_work/preregistration.json",
            "ledger": "research/freebuff_runs/fbq992_work/multiple_testing_ledger.csv",
        },
    }
    metrics = json_safe(metrics)
    with open(OUT_DIR / "fbq992_model_results.json", "w") as fh:
        json.dump(metrics, fh, indent=1)
    # OOS predictions (retained by the findings owner only if EDGE or DEPLOYABLE FIX)
    hist_out = hist_oos[["fold", "test_season", "date", "gid", "pair", "dir", "p_primary", "p_pooled",
                         "p_ind", "p_gaussian", "p_t", "p_clayton", "p_gumbel", "p_state_clayton",
                         "p_state_gumbel", "ask_prod", "y"]].copy()
    hist_out = hist_out.rename(columns={"date": "et_date", "gid": "game_id", "p_primary": "p_model",
                                        "p_ind": "p_market", "ask_prod": "ask", "y": "outcome"})
    hist_out.insert(0, "study", STUDY)
    hist_out.to_csv(OUT_DIR / "fbq992_hist_preds.csv", index=False)
    f3_out = fb[["fold", "date", "gid", "pair", "dir", "p_primary", "p_pooled", "p_ind",
                 "p_clayton", "p_gumbel", "p_state_clayton", "p_state_gumbel", "p_primary_frozen",
                 "p_b1_ind", "ask_prod", "y"]].copy()
    f3_out = f3_out.rename(columns={"date": "et_date", "gid": "game_id", "p_primary": "p_model",
                                    "p_ind": "p_market", "ask_prod": "ask", "y": "outcome"})
    f3_out.insert(0, "study", STUDY)
    f3_out.to_csv(OUT_DIR / "fbq992_f3_preds.csv", index=False)
    log(f"VERDICT={verdict} EDGE={edge} primary_delta={pd_delta:.6f} ci_game={pd_ci_g} ci_date={pd_ci_d} bh={pd_bh} holm={pd_holm}")
    log(f"wrote {OUT_DIR/'fbq992_model_results.json'} and preds/ledger")


if __name__ == "__main__":
    main()
