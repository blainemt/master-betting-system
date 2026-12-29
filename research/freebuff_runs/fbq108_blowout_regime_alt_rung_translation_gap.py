#!/usr/bin/env python3
"""FBQ-108: Does the ZINB-vs-translated-fair gap on NBA 80-98% alt rungs grow in
expected-blowout games (blowout_rate_prior, |spread_proxy_home| deciles) where
starters' minutes tails get cut?

Read-only on shared parquets; writes only under research/freebuff_runs/.
"""
import json
import math
import os
import subprocess
import sys
import time
import warnings

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import betainc, digamma, expit, gammaln

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = "FBQ-108"
PREFIX = "fbq108_blowout_regime_alt_rung_translation_gap"
WORK = os.path.join(HERE, "fbq108_work")
VARIANT_DIR = os.path.join(WORK, "variant_preds")
EVAL_DIR = os.path.join(WORK, "eval")
os.makedirs(WORK, exist_ok=True)
os.makedirs(VARIANT_DIR, exist_ok=True)
os.makedirs(EVAL_DIR, exist_ok=True)
SEED = 20261217
B_BOOT = 1000
EXCLUDED_DATES = {"2026-11-28", "2026-11-29"}
T0 = time.time()


def log(msg):
    print("[%5.1fs] %s" % (time.time() - T0, msg), flush=True)


# ----------------------------------------------------------------------------- statistical helpers
def nb2_sf(k, mu, alpha):
    k = np.asarray(k, dtype=float)
    mu = np.clip(np.asarray(mu, dtype=float), 1e-8, 1e8)
    alpha = np.clip(np.asarray(alpha, dtype=float), 1e-6, 50.0)
    r = 1.0 / alpha
    x = np.clip(mu / (mu + r), 1e-12, 1.0 - 1e-12)
    out = betainc(k, r, x)
    out = np.where(k <= 0, 1.0, out)
    return np.clip(out, 0.0, 1.0)


def solve_mu_nb2(k, target, alpha, iters=34, lo=0.005, hi=4000.0):
    k = np.asarray(k, dtype=float)
    target = np.clip(np.asarray(target, dtype=float), 1e-5, 1.0 - 1e-5)
    alpha = np.asarray(alpha, dtype=float)
    shape = np.broadcast(k, target, alpha).shape
    k = np.broadcast_to(k, shape).astype(float)
    target = np.broadcast_to(target, shape).astype(float)
    alpha = np.broadcast_to(alpha, shape).astype(float)
    llo = np.full(shape, math.log(lo), dtype=float)
    lhi = np.full(shape, math.log(hi), dtype=float)
    for _ in range(iters):
        mid = 0.5 * (llo + lhi)
        mu = np.exp(mid)
        val = nb2_sf(k, mu, alpha)
        low = val < target
        llo = np.where(low, mid, llo)
        lhi = np.where(low, lhi, mid)
    return np.exp(0.5 * (llo + lhi))


def nb2_nll(alpha, y, mu):
    a = float(np.clip(alpha, 1e-5, 20.0))
    r = 1.0 / a
    mu = float(max(mu, 1e-8))
    y = np.asarray(y, dtype=float)
    ll = (gammaln(y + r) - gammaln(r) - gammaln(y + 1.0)
          + r * np.log(r / (r + mu)) + y * np.log(max(mu / (r + mu), 1e-300)))
    return -float(np.mean(ll))


def fit_alpha_mle(y, mu):
    res = minimize_scalar(lambda z: nb2_nll(math.exp(z), y, mu),
                          bounds=(math.log(0.003), math.log(5.0)), method="bounded",
                          options={"xatol": 1e-3})
    return float(np.clip(math.exp(res.x), 0.005, 5.0))


def se_log_alpha(n, mean, alpha):
    return math.sqrt(2.0 / max(n - 1, 1)) * (1.0 / max(mean, 1e-6) + alpha) / max(alpha, 1e-6)


def kalshi_fee(a):
    a = np.clip(np.asarray(a, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(7.0 * a * (1.0 - a), 6) - 1e-9) / 100.0


def brier(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def prep_cluster(codes, B=B_BOOT, seed=SEED):
    codes = np.asarray(codes).astype(str)
    uniq, inv = np.unique(codes, return_inverse=True)
    m = len(uniq)
    rng = np.random.default_rng(seed)
    w = rng.multinomial(m, np.full(m, 1.0 / m), size=B).astype(float)
    cnts = np.bincount(inv, minlength=m).astype(float)
    return inv, m, w, cnts


def boot_mean_vals(vals, cl):
    inv, m, w, cnts = cl
    vals = np.asarray(vals, dtype=float)
    ok = np.isfinite(vals)
    if ok.sum() == 0:
        return None, [None, None], None
    v = vals[ok]
    inv_ok = inv[ok]
    s = np.bincount(inv_ok, weights=v, minlength=m)
    c = np.bincount(inv_ok, minlength=m).astype(float)
    den = w @ c
    draws = (w @ s) / np.clip(den, 1e-9, None)
    point = float(v.mean())
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = 2.0 * min(float((draws <= 0).mean()), float((draws >= 0).mean()))
    p = float(np.clip(p, 1.0 / (B_BOOT + 1.0), 1.0))
    return point, [float(lo), float(hi)], p


def boot_ratio_vals(num, den, cl):
    inv, m, w, _ = cl
    n = np.bincount(inv, weights=np.asarray(num, float), minlength=m)
    d = np.bincount(inv, weights=np.asarray(den, float), minlength=m)
    draws = (w @ n) / np.clip(w @ d, 1e-9, None)
    point = float(np.sum(num) / max(np.sum(den), 1e-9))
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = 2.0 * min(float((draws <= 0).mean()), float((draws >= 0).mean()))
    p = float(np.clip(p, 1.0 / (B_BOOT + 1.0), 1.0))
    return point, [float(lo), float(hi)], p


def _slope_point_and_draws(vals, x, inv, m, w, mask=None):
    vals = np.asarray(vals, dtype=float)
    x = np.asarray(x, dtype=float)
    ok = np.isfinite(vals) & np.isfinite(x)
    if mask is not None:
        ok = ok & np.asarray(mask, dtype=bool)
    if ok.sum() < 3:
        return None, None
    v = vals[ok]
    xx = x[ok]
    iv = inv[ok]
    n_c = np.bincount(iv, minlength=m).astype(float)
    sx = np.bincount(iv, weights=xx, minlength=m)
    sy = np.bincount(iv, weights=v, minlength=m)
    sxy = np.bincount(iv, weights=xx * v, minlength=m)
    sxx = np.bincount(iv, weights=xx * xx, minlength=m)
    N = n_c.sum()
    Sx = sx.sum()
    Sy = sy.sum()
    Sxy = sxy.sum()
    Sxx = sxx.sum()
    den0 = N * Sxx - Sx * Sx
    if abs(den0) < 1e-12:
        return None, None
    point = (N * Sxy - Sx * Sy) / den0
    Nd = w @ n_c
    Sxd = w @ sx
    Syd = w @ sy
    Sxyd = w @ sxy
    Sxxd = w @ sxx
    den = Nd * Sxxd - Sxd * Sxd
    draws = (Nd * Sxyd - Sxd * Syd) / np.clip(den, 1e-12, None)
    draws = draws[np.isfinite(draws)]
    return float(point), draws


def boot_slope(vals, x, cl):
    inv, m, w, _ = cl
    point, draws = _slope_point_and_draws(vals, x, inv, m, w)
    if point is None or draws is None or len(draws) == 0:
        return None, [None, None], None
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = 2.0 * min(float((draws <= 0).mean()), float((draws >= 0).mean()))
    p = float(np.clip(p, 1.0 / (B_BOOT + 1.0), 1.0))
    return point, [float(lo), float(hi)], p


def boot_slope_diff(vals, x, is_starter, cl):
    inv, m, w, _ = cl
    ps, ds = _slope_point_and_draws(vals, x, inv, m, w, mask=is_starter)
    pb, db = _slope_point_and_draws(vals, x, inv, m, w, mask=~np.asarray(is_starter, dtype=bool))
    if ps is None or pb is None or ds is None or db is None or len(ds) == 0 or len(db) == 0:
        return None, [None, None], None
    n = min(len(ds), len(db))
    diff = ds[:n] - db[:n]
    point = ps - pb
    lo, hi = np.percentile(diff, [2.5, 97.5])
    p = 2.0 * min(float((diff <= 0).mean()), float((diff >= 0).mean()))
    p = float(np.clip(p, 1.0 / (B_BOOT + 1.0), 1.0))
    return point, [float(lo), float(hi)], p


def boot_diff_means(vals, top_mask, bot_mask, cl):
    inv, m, w, _ = cl
    vals = np.asarray(vals, dtype=float)
    top = np.asarray(top_mask, dtype=bool)
    bot = np.asarray(bot_mask, dtype=bool)
    ok = np.isfinite(vals)
    top = top & ok
    bot = bot & ok
    if top.sum() == 0 or bot.sum() == 0:
        return None, [None, None], None
    tn = np.bincount(inv, weights=top.astype(float), minlength=m)
    ts = np.bincount(inv, weights=vals * top, minlength=m)
    bn = np.bincount(inv, weights=bot.astype(float), minlength=m)
    bs = np.bincount(inv, weights=vals * bot, minlength=m)
    point = float(ts.sum() / tn.sum() - bs.sum() / bn.sum())
    draws = (w @ ts) / np.clip(w @ tn, 1e-9, None) - (w @ bs) / np.clip(w @ bn, 1e-9, None)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return None, [None, None], None
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = 2.0 * min(float((draws <= 0).mean()), float((draws >= 0).mean()))
    p = float(np.clip(p, 1.0 / (B_BOOT + 1.0), 1.0))
    return point, [float(lo), float(hi)], p


def bh_holm(pvals):
    p = np.asarray([np.nan if v is None else v for v in pvals], dtype=float)
    m = len(p)
    q = np.full(m, np.nan)
    holm = np.full(m, np.nan)
    ok = np.where(np.isfinite(p))[0]
    if len(ok) == 0:
        return q, holm
    order = ok[np.argsort(p[ok], kind="mergesort")]
    mm = len(ok)
    prev = 1.0
    for rank in range(mm, 0, -1):
        i = order[rank - 1]
        v = min(prev, p[i] * mm / rank)
        q[i] = min(1.0, v)
        prev = v
    prev = 0.0
    for rank in range(1, mm + 1):
        i = order[rank - 1]
        v = max(prev, p[i] * (mm - rank + 1))
        holm[i] = min(1.0, v)
        prev = v
    return q, holm


# ----------------------------------------------------------------------------- alpha model (FBQ-071)
def estimate_alphas(base, train_seasons, min_n=15):
    d = base[base.season.isin(train_seasons)].copy()
    recs = []
    for (key, stat, pos), sub in d.groupby(["key", "stat", "posg"], sort=False):
        y = sub.actual.to_numpy(dtype=float)
        n = len(y)
        if n < 2:
            continue
        mean = float(y.mean())
        var = float(y.var(ddof=1))
        if mean <= 1e-6:
            continue
        a_mom = float(np.clip((var - mean) / (mean ** 2), 0.005, 5.0))
        a_mle = fit_alpha_mle(y, mean) if n >= min_n else np.nan
        recs.append({"key": key, "stat": stat, "posg": pos, "n": n, "mean": mean, "var": var,
                     "alpha_mom": a_mom, "alpha_mle": a_mle})
    rec = pd.DataFrame(recs)
    rec["se_log_mle"] = [se_log_alpha(n, mean, a) if np.isfinite(a) else np.nan
                         for n, mean, a in zip(rec.n, rec["mean"], rec.alpha_mle)]
    rec["se_log_mom"] = [se_log_alpha(n, mean, a) for n, mean, a in zip(rec.n, rec["mean"], rec.alpha_mom)]
    stat_summary = {}
    for stat, sub in d.groupby("stat", sort=False):
        y = sub.actual.to_numpy(dtype=float)
        mean = float(y.mean())
        var = float(y.var(ddof=1))
        a_mom = float(np.clip((var - mean) / (mean ** 2), 0.005, 5.0))
        a_mle = fit_alpha_mle(y, mean) if len(y) >= min_n else a_mom
        z0 = float(np.clip((sub.actual == 0).mean(), 0.0, 1.0))
        z_nb = (1.0 + a_mle * mean) ** (-1.0 / a_mle)
        pi = float(np.clip((z0 - z_nb) / max(1.0 - z_nb, 1e-6), 0.0, 0.7))
        stat_summary[stat] = {"alpha_mle": a_mle, "alpha_mom": a_mom, "mean": mean,
                              "zero_frac": z0, "pi": pi, "n": int(len(y))}
    priors = {}
    for (stat, pos), sub in rec.groupby(["stat", "posg"], sort=False):
        for method in ["mle", "mom"]:
            col = "alpha_" + method
            sec = "se_log_" + method
            s = sub[np.isfinite(sub[col]) & (sub.n >= min_n)].copy()
            if len(s) >= 3:
                z = np.log(s[col].values.astype(float))
                se2 = s[sec].values.astype(float) ** 2
                tau2 = float(max(np.var(z, ddof=1) - np.mean(se2), 0.01))
                w_mean = 1.0 / np.clip(se2 + tau2, 1e-6, None)
                mu_c = float(np.sum(w_mean * z) / np.sum(w_mean))
            else:
                mu_c = float(np.log(stat_summary[stat]["alpha_" + method]))
                tau2 = 0.25
            priors[(stat, pos, method)] = {"mu": mu_c, "tau2": tau2,
                                            "alpha_prior": float(np.exp(mu_c)),
                                            "n_players": int(len(s))}
    eb_mle = np.empty(len(rec))
    eb_mom = np.empty(len(rec))
    prior_mle = np.empty(len(rec))
    for i, row in enumerate(rec.itertuples(index=False)):
        for method, out_arr, prior_arr in (("mle", eb_mle, prior_mle), ("mom", eb_mom, prior_mle)):
            pr = priors.get((row.stat, row.posg, method),
                            {"mu": float(np.log(stat_summary[row.stat]["alpha_" + method])),
                             "tau2": 0.25, "alpha_prior": stat_summary[row.stat]["alpha_" + method]})
            prior_arr[i] = pr["alpha_prior"]
            raw = getattr(row, "alpha_" + method)
            if (not np.isfinite(raw)) or (row.n < min_n):
                out_arr[i] = pr["alpha_prior"]
                continue
            z = math.log(max(raw, 1e-5))
            se2 = (se_log_alpha(row.n, row.mean, max(raw, 1e-5)) ** 2)
            tau2 = pr["tau2"]
            post = (z / max(se2, 1e-8) + pr["mu"] / tau2) / (1.0 / max(se2, 1e-8) + 1.0 / tau2)
            out_arr[i] = float(np.exp(np.clip(post, math.log(0.005), math.log(5.0))))
    rec["alpha_eb_mle"] = eb_mle
    rec["alpha_eb_mom"] = eb_mom
    rec["alpha_prior_mle"] = prior_mle
    return rec, stat_summary, priors


# ----------------------------------------------------------------------------- ZINB GLM baseline (FBQ-071/093)
NBA_GLM_FEATS = ["mean_stat", "sd_stat", "min_mean", "min_sd", "cv", "n_prior", "rest_days",
                 "b2b", "pace_game", "t_pace", "dvp_stat", "p_pf36", "spread_proxy_home",
                 "blowout_proxy", "starter_pf"]
STATS = ["pts", "reb", "ast", "tpm"]


def design_matrix(df, stats_ref=None, stats_col="stat"):
    X = pd.DataFrame(index=df.index)
    for c in NBA_GLM_FEATS:
        X[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else np.nan
    pos = df["posg"].astype(str)
    X["pos_F"] = (pos == "F").astype(float)
    X["pos_C"] = (pos == "C").astype(float)
    if stats_ref is None:
        stats_ref = list(pd.unique(df[stats_col]))
    for s in sorted(stats_ref):
        X["stat_" + s] = (df[stats_col].astype(str) == s).astype(float)
    return X


def prep_std(tr, te, cols):
    trm = tr.reindex(columns=cols).apply(pd.to_numeric, errors="coerce").astype(float)
    tem = te.reindex(columns=cols).apply(pd.to_numeric, errors="coerce").astype(float)
    med = trm.median()
    trm = trm.fillna(med).fillna(0.0)
    tem = tem.fillna(med).fillna(0.0)
    mu = trm.mean(axis=0)
    sd = trm.std(axis=0).replace(0, 1.0).fillna(1.0)
    return ((trm - mu) / sd).values, ((tem - mu) / sd).values


def fit_nb2_glm(y, log_anchor, Xb, Xz, L2=1.0, L2z=1.0, maxiter=55, gamma_init=-2.0):
    n = len(y)
    Xb1 = np.column_stack([np.ones(n), Xb])
    Xz1 = np.column_stack([np.ones(n), Xz])
    p_b = Xb1.shape[1]
    init = np.zeros(p_b + Xz1.shape[1])
    init[p_b] = gamma_init
    y = np.asarray(y, dtype=float)
    log_anchor = np.asarray(log_anchor, dtype=float)

    def obj(params):
        beta = params[:p_b]
        gamma = params[p_b:]
        eta = np.clip(Xb1 @ beta, -2.5, 2.5)
        mu = np.exp(np.clip(log_anchor + eta, -8.0, 6.0))
        loga = np.clip(Xz1 @ gamma, -7.0, 1.5)
        a = np.exp(loga)
        r = 1.0 / a
        ll = (gammaln(y + r) - gammaln(r) - gammaln(y + 1.0)
              + r * np.log(r / (r + mu)) + y * np.log(np.clip(mu / (r + mu), 1e-300, None)))
        dl_deta = (y - mu) / (1.0 + a * mu)
        dl_dr = digamma(y + r) - digamma(r) + np.log(r / (r + mu)) + (mu - y) / (r + mu)
        dl_dloga = -r * dl_dr
        nll = (-ll.sum() + 0.5 * L2 * np.sum(beta[1:] ** 2)
               + 0.5 * L2z * np.sum(gamma[1:] ** 2))
        gb = -(Xb1.T @ dl_deta)
        gb[1:] += L2 * beta[1:]
        gg = -(Xz1.T @ dl_dloga)
        gg[1:] += L2z * gamma[1:]
        return nll, np.concatenate([gb, gg])

    res = minimize(obj, init, jac=True, method="L-BFGS-B",
                   options={"maxiter": maxiter, "ftol": 1e-7})
    return res.x


def fit_zero_zinb(y, f0, Xz, L2=0.5, maxiter=45):
    n = len(y)
    Xz1 = np.column_stack([np.ones(n), Xz])
    y = np.asarray(y, dtype=float)
    y0 = (y == 0)

    def obj(delta):
        eta = np.clip(Xz1 @ delta, -20.0, 20.0)
        p = expit(eta)
        p0 = np.clip(p + (1.0 - p) * f0, 1e-9, 1.0)
        nll = (-np.sum(np.where(y0, np.log(p0), np.log(np.clip(1.0 - p, 1e-9, 1.0))))
               + 0.5 * L2 * np.sum(delta[1:] ** 2) + 0.5 * 0.1 * L2 * delta[0] ** 2)
        g = np.where(y0, -(1.0 - f0) * p * (1.0 - p) / p0, p)
        grad = Xz1.T @ g
        grad[1:] += L2 * delta[1:]
        grad[0] += 0.1 * L2 * delta[0]
        return nll, grad

    res = minimize(obj, np.zeros(Xz1.shape[1]), jac=True, method="L-BFGS-B",
                   options={"maxiter": maxiter, "ftol": 1e-7})
    return res.x


def fit_predict_zinb_glm(train_props, test_props, alpha_global):
    tr = train_props.copy()
    te = test_props.copy()
    tr["k_main"] = np.ceil(tr.line.astype(float)).astype(int)
    te["k_main"] = np.ceil(te.line.astype(float)).astype(int)
    tr["mu0"] = solve_mu_nb2(tr.k_main.values, np.clip(tr.nv_over.values, 1e-4, 1 - 1e-4),
                             tr.stat.map(lambda s: alpha_global[s]["alpha_mle"]).values.astype(float))
    te["mu0"] = solve_mu_nb2(te.k_main.values, np.clip(te.nv_over.values, 1e-4, 1 - 1e-4),
                             te.stat.map(lambda s: alpha_global[s]["alpha_mle"]).values.astype(float))
    Xtr_all = design_matrix(tr, stats_ref=STATS)
    Xte_all = design_matrix(te, stats_ref=STATS)
    num_cols = [c for c in Xtr_all.columns if not c.startswith("stat_")]
    Xb_tr_num, Xb_te_num = prep_std(Xtr_all, Xte_all, num_cols)
    stat_tr = Xtr_all[[c for c in Xtr_all.columns if c.startswith("stat_")]].values.astype(float)
    stat_te = Xte_all[[c for c in Xte_all.columns if c.startswith("stat_")]].values.astype(float)
    Xb_tr = np.column_stack([Xb_tr_num, stat_tr])
    Xb_te = np.column_stack([Xb_te_num, stat_te])
    Ztr_num, Zte_num = prep_std(Xtr_all, Xte_all, ["cv", "min_sd"])
    Xz_tr = np.column_stack([Ztr_num, stat_tr])
    Xz_te = np.column_stack([Zte_num, stat_te])
    y = tr.actual.to_numpy(dtype=float)
    log_anchor = np.log(np.clip(tr.mu0.values.astype(float), 0.02, 200.0))
    params = fit_nb2_glm(y, log_anchor, Xb_tr, Xz_tr, L2=1.0, L2z=1.0, maxiter=55)
    p_b = Xb_tr.shape[1] + 1
    beta = params[:p_b]
    gamma = params[p_b:]
    eta_tr = np.clip(np.column_stack([np.ones(len(tr)), Xb_tr]) @ beta, -2.5, 2.5)
    mu_tr = np.exp(np.clip(log_anchor + eta_tr, -8.0, 6.0))
    a_tr = np.exp(np.clip(np.column_stack([np.ones(len(tr)), Xz_tr]) @ gamma, -7.0, 1.5))
    r = 1.0 / np.clip(a_tr, 1e-6, 5.0)
    f0_tr = np.exp(-r * np.log1p(a_tr * mu_tr))
    delta = fit_zero_zinb(y, f0_tr, Xz_tr, L2=0.5, maxiter=45)
    log_anchor_te = np.log(np.clip(te.mu0.values.astype(float), 0.02, 200.0))
    eta_te = np.clip(np.column_stack([np.ones(len(te)), Xb_te]) @ beta, -2.5, 2.5)
    mu_te = np.exp(np.clip(log_anchor_te + eta_te, -8.0, 6.0))
    a_te = np.exp(np.clip(np.column_stack([np.ones(len(te)), Xz_te]) @ gamma, -7.0, 1.5))
    pi_te = expit(np.clip(np.column_stack([np.ones(len(te)), Xz_te]) @ delta, -20.0, 20.0))
    return mu_te, a_te, pi_te, {"n_train": int(len(tr)), "n_test": int(len(te))}


# ----------------------------------------------------------------------------- data loading
def load_base():
    log("loading fs_nba_base.parquet")
    b = pd.read_parquet(os.path.join(HERE, "fs_nba_base.parquet"))
    b["date"] = b.date_et.astype(str).str[:10]
    b = b[~b.date.isin(EXCLUDED_DATES)].copy()
    b["key"] = b.player.astype(str).str.lower().str.strip()
    b["gid_s"] = b.gid.astype(str)
    b["posg"] = b.posg_pf.astype(str)
    b["actual"] = pd.to_numeric(b.actual, errors="coerce")
    b["line"] = pd.to_numeric(b.line, errors="coerce")
    b["nv_over"] = pd.to_numeric(b.nv_over, errors="coerce")
    b["season"] = b.season.astype(str)
    b = b[b.actual.notna() & b.line.notna() & b.nv_over.between(0.001, 0.999)].copy()
    b["k_main"] = np.ceil(b.line.astype(float)).astype(int)
    for c in NBA_GLM_FEATS + ["pct_min24", "blowout_rate_prior", "spread_proxy_home"]:
        if c in b.columns:
            b[c] = pd.to_numeric(b[c], errors="coerce")
    b["abs_spread"] = b.spread_proxy_home.abs()
    return b


def load_alt():
    log("loading fs_parlay_legs.parquet (NBA translated-fair alt rungs)")
    l = pd.read_parquet(os.path.join(HERE, "fs_parlay_legs.parquet"))
    n = l[l.sport == "NBA"].copy()
    n["date"] = n.date.astype(str).str[:10]
    n = n[~n.date.isin(EXCLUDED_DATES)].copy()
    n["key"] = n.player_key.astype(str).str.lower().str.strip()
    n["gid_s"] = n.gid.astype(str)
    n["stat"] = n.market.astype(str)
    n["season"] = n.season.astype(str)
    n["line"] = pd.to_numeric(n.line, errors="coerce")
    n["ask"] = np.clip(pd.to_numeric(n.ask, errors="coerce"), 0.002, 0.998)
    n["fair"] = np.clip(pd.to_numeric(n.fair, errors="coerce"), 0.002, 0.998)
    n["hit"] = pd.to_numeric(n.hit, errors="coerce")
    n["is_yes"] = (n.side.astype(str).str.upper() == "YES").values
    n = n[n.hit.notna() & n.line.notna()].copy()
    n["k_leg"] = np.ceil(n.line.astype(float)).astype(int)
    alt = n[n.price_source == "translated_main_fair"].copy()
    return alt[["date", "gid_s", "season", "key", "stat", "side", "is_yes", "line", "k_leg",
                "alt_dist", "ask", "fair", "hit", "price_source"]].copy()


def load_forward():
    log("loading fs_parlay_forward_legs.parquet (NBA kalshi_ask)")
    f = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"))
    fn = f[f.sport == "NBA"].copy()
    fn["date"] = fn.date.astype(str).str[:10]
    fn = fn[~fn.date.isin(EXCLUDED_DATES)].copy()
    MKT = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"}
    fn["stat"] = fn.market.astype(str).map(MKT)
    fn = fn[fn.stat.notna()].copy()
    fn["key"] = fn.player_key.astype(str).str.lower().str.strip()
    fn["gid_s"] = fn.gid.astype(str)
    fn["line"] = pd.to_numeric(fn.line, errors="coerce")
    fn["ask"] = np.clip(pd.to_numeric(fn.ask, errors="coerce"), 0.002, 0.998)
    fn["fair"] = np.clip(pd.to_numeric(fn.fair, errors="coerce"), 0.002, 0.998)
    fn["hit"] = pd.to_numeric(fn.hit, errors="coerce")
    fn["is_yes"] = (fn.side.astype(str).str.upper() == "YES").values
    fn = fn[fn.hit.notna() & fn.line.notna()].copy()
    fn["k_leg"] = np.ceil(fn.line.astype(float)).astype(int)
    return fn


# ----------------------------------------------------------------------------- evaluation helpers
def add_test(tests, cell, window, regime, decile, role, metric, model, ref, cluster, n, point, ci, p):
    tests.append({"cell": cell, "window": window, "regime": regime, "decile": decile, "role": role,
                  "metric": metric, "model": model, "ref": ref, "cluster": cluster, "n": int(n),
                  "estimate": None if point is None else float(point),
                  "ci_lo": None if ci is None else ci[0],
                  "ci_hi": None if ci is None else ci[1],
                  "p": None if p is None else float(p)})


def cell_record(sub, cl_g, cl_d):
    y = sub.hit.to_numpy(float)
    pz = sub.p_zinb_glm.to_numpy(float)
    pf = sub.p_market_fair.to_numpy(float)
    vals = (pz - y) ** 2 - (pf - y) ** 2
    pg, cig, ppg = boot_mean_vals(vals, cl_g)
    pd_, cid, ppd = boot_mean_vals(vals, cl_d)
    return {
        "n": int(len(sub)), "games": int(sub.gid_s.nunique()), "dates": int(sub.date.nunique()),
        "n_yes": int(sub.is_yes.sum()), "n_no": int((~sub.is_yes).sum()),
        "brier_zinb": brier(pz, y), "brier_fair": brier(pf, y),
        "dBrier_zinb_minus_fair": pg,
        "ci_game": cig, "p_game": ppg, "ci_date": cid, "p_date": ppd,
        "hit_rate": float(y.mean()), "mean_fair": float(pf.mean()), "mean_p_zinb": float(pz.mean()),
        "mean_resid_fair": float(np.mean(y - pf)), "mean_resid_zinb": float(np.mean(y - pz)),
    }


def evaluate_regime(df, window, regime_col, tests, seed):
    """df has dec_<regime> column and role, p_zinb_glm, p_market_fair, hit, gid_s, date."""
    dec_col = "dec_" + regime_col
    out = {"deciles": {}, "trend": {}, "contrast": {}, "did": {}, "residual_top_bottom": {}}
    y = df.hit.to_numpy(float)
    pz = df.p_zinb_glm.to_numpy(float)
    pf = df.p_market_fair.to_numpy(float)
    vals = (pz - y) ** 2 - (pf - y) ** 2
    dec = df[dec_col].to_numpy(int)
    is_starter = (df.role.to_numpy() == "starter")
    cl_g = prep_cluster(df.gid_s.values, B=B_BOOT, seed=seed)
    cl_d = prep_cluster(df.date.values, B=B_BOOT, seed=seed + 1)
    for d in range(10):
        out["deciles"][str(d)] = {}
        for role in ["starter", "bench"]:
            sub = df[(df[dec_col] == d) & (df.role == role)]
            if len(sub) == 0:
                out["deciles"][str(d)][role] = {"n": 0}
                continue
            cg = prep_cluster(sub.gid_s.values, B=B_BOOT, seed=seed + 10 + d)
            cd = prep_cluster(sub.date.values, B=B_BOOT, seed=seed + 20 + d)
            rec = cell_record(sub, cg, cd)
            out["deciles"][str(d)][role] = rec
            add_test(tests, "%s|%s|d%d|%s" % (window, regime_col, d, role), window, regime_col, d, role,
                     "brier_delta_zinb_vs_fair", "zinb_glm", "translated_fair", "game",
                     rec["n"], rec["dBrier_zinb_minus_fair"], rec["ci_game"], rec["p_game"])
            add_test(tests, "%s|%s|d%d|%s" % (window, regime_col, d, role), window, regime_col, d, role,
                     "brier_delta_zinb_vs_fair", "zinb_glm", "translated_fair", "date",
                     rec["n"], rec["dBrier_zinb_minus_fair"], rec["ci_date"], rec["p_date"])
    # trend slope across decile index per role
    for role in ["starter", "bench"]:
        mask = (df.role == role).to_numpy()
        sub = df[mask]
        if len(sub) == 0:
            continue
        cg = prep_cluster(sub.gid_s.values, B=B_BOOT, seed=seed + 30)
        cd = prep_cluster(sub.date.values, B=B_BOOT, seed=seed + 31)
        v = vals[mask]
        x = dec[mask].astype(float)
        pg, cig, ppg = boot_slope(v, x, cg)
        pd_, cid, ppd = boot_slope(v, x, cd)
        out["trend"][role] = {"n": int(len(sub)), "slope": pg, "ci_game": cig, "p_game": ppg,
                              "ci_date": cid, "p_date": ppd}
        add_test(tests, "%s|%s|trend|%s" % (window, regime_col, role), window, regime_col, None, role,
                 "trend_slope_dBrier_per_decile", "zinb_glm", "translated_fair", "game",
                 len(sub), pg, cig, ppg)
        add_test(tests, "%s|%s|trend|%s" % (window, regime_col, role), window, regime_col, None, role,
                 "trend_slope_dBrier_per_decile", "zinb_glm", "translated_fair", "date",
                 len(sub), pd_, cid, ppd)
        # top minus bottom contrast (decile 9 - decile 0), within this role subset
        top = (dec[mask] == 9)
        bot = (dec[mask] == 0)
        pg, cig, ppg = boot_diff_means(v, top, bot, cg)
        pd_, cid, ppd = boot_diff_means(v, top, bot, cd)
        out["contrast"][role] = {"n_top": int(top.sum()), "n_bottom": int(bot.sum()),
                                 "top_minus_bottom": pg, "ci_game": cig, "p_game": ppg,
                                 "ci_date": cid, "p_date": ppd}
        add_test(tests, "%s|%s|top_minus_bottom|%s" % (window, regime_col, role), window, regime_col, None, role,
                 "top_minus_bottom_dBrier", "zinb_glm", "translated_fair", "game",
                 int(top.sum() + bot.sum()), pg, cig, ppg)
        add_test(tests, "%s|%s|top_minus_bottom|%s" % (window, regime_col, role), window, regime_col, None, role,
                 "top_minus_bottom_dBrier", "zinb_glm", "translated_fair", "date",
                 int(top.sum() + bot.sum()), pd_, cid, ppd)
    # DiD: starter slope minus bench slope
    pg, cig, ppg = boot_slope_diff(vals, dec.astype(float), is_starter, cl_g)
    pd_, cid, ppd = boot_slope_diff(vals, dec.astype(float), is_starter, cl_d)
    out["did"] = {"slope_diff_starter_minus_bench": pg, "ci_game": cig, "p_game": ppg,
                  "ci_date": cid, "p_date": ppd}
    add_test(tests, "%s|%s|did_slope|starter_minus_bench" % (window, regime_col), window, regime_col, None, None,
             "did_slope_dBrier_starter_minus_bench", "zinb_glm", "translated_fair", "game",
             len(df), pg, cig, ppg)
    add_test(tests, "%s|%s|did_slope|starter_minus_bench" % (window, regime_col), window, regime_col, None, None,
             "did_slope_dBrier_starter_minus_bench", "zinb_glm", "translated_fair", "date",
             len(df), pd_, cid, ppd)
    # residual (hit - fair) top-minus-bottom by side x role (pooled only to limit multiplicity)
    if window == "pooled":
        resid = y - pf
        for side_name, side_mask in [("YES", df.is_yes.to_numpy(bool)), ("NO", ~df.is_yes.to_numpy(bool))]:
            for role in ["starter", "bench"]:
                base_mask = side_mask & (df.role.to_numpy() == role)
                top = (dec == 9) & base_mask
                bot = (dec == 0) & base_mask
                if top.sum() == 0 or bot.sum() == 0:
                    continue
                pg, cig, ppg = boot_diff_means(resid, top, bot, cl_g)
                pd_, cid, ppd = boot_diff_means(resid, top, bot, cl_d)
                out["residual_top_bottom"]["%s|%s" % (side_name, role)] = {
                    "n_top": int(top.sum()), "n_bottom": int(bot.sum()),
                    "top_minus_bottom": pg, "ci_game": cig, "p_game": ppg,
                    "ci_date": cid, "p_date": ppd}
                add_test(tests, "%s|%s|resid_top_minus_bottom|%s|%s" % (window, regime_col, side_name, role),
                         window, regime_col, None, role, "resid_hit_minus_fair_top_minus_bottom",
                         "translated_fair", "none", "game", int(top.sum() + bot.sum()), pg, cig, ppg)
                add_test(tests, "%s|%s|resid_top_minus_bottom|%s|%s" % (window, regime_col, side_name, role),
                         window, regime_col, None, role, "resid_hit_minus_fair_top_minus_bottom",
                         "translated_fair", "none", "date", int(top.sum() + bot.sum()), pd_, cid, ppd)
    return out


def roi_record(sub, price_col="ask"):
    a = sub[price_col].to_numpy(float)
    y = sub.hit.to_numpy(float)
    fee = kalshi_fee(a)
    pnl = y - a - fee
    cost = a + fee
    point = float(pnl.sum() / max(cost.sum(), 1e-9))
    cg = prep_cluster(sub.gid_s.values, B=B_BOOT, seed=SEED + 500)
    cd = prep_cluster(sub.date.values, B=B_BOOT, seed=SEED + 501)
    pg, cig, ppg = boot_ratio_vals(pnl, cost, cg)
    pd_, cid, ppd = boot_ratio_vals(pnl, cost, cd)
    return {"n": int(len(sub)), "games": int(sub.gid_s.nunique()), "dates": int(sub.date.nunique()),
            "hit_rate": float(y.mean()), "mean_ask": float(a.mean()),
            "roi_post_fee": point, "ci_game": cig, "p_game": ppg, "ci_date": cid, "p_date": ppd,
            "price_proxy": False}


# ----------------------------------------------------------------------------- main
def main():
    base = load_base()
    alt = load_alt()
    log("base rows=%d seasons=%s ; alt rungs=%d seasons=%s" %
        (len(base), base.season.value_counts().to_dict(), len(alt), alt.season.value_counts().to_dict()))

    results = {
        "study": STUDY,
        "title": "FBQ-108: ZINB-vs-translated-fair gap on NBA 80-98% alt rungs by expected-blowout regime",
        "date": "2026-12-17",
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "fee_formula": "ceil(7*a*(1-a))/100 dollars per $1-face contract (taker)",
        "data": {
            "base_rows": int(len(base)),
            "base_seasons": {k: int(v) for k, v in base.season.value_counts().items()},
            "alt_rungs": int(len(alt)),
            "alt_seasons": {k: int(v) for k, v in alt.season.value_counts().items()},
            "excluded_dates": sorted(EXCLUDED_DATES),
            "excluded_rows_base": int(base.date.isin(EXCLUDED_DATES).sum()),
            "excluded_rows_alt": int(alt.date.isin(EXCLUDED_DATES).sum()),
            "price_source_alt": "translated_main_fair (vig-free proxy, ask==fair)",
            "translated_fair_provenance": (
                "fs_nba_build.py: p_implied_yes_k / p_implied_no_k are NOT a fitted market shape. "
                "For tpm they invert a Poisson lambda from nv_over at k=ceil(main line) and evaluate "
                "Poisson survival at ceil(alt_line) (YES) or 1-sf(floor(alt_line)) (NO). For pts/reb/ast "
                "they use a Normal with mean = line + 0.5 + norm.ppf(nv_over)*sd_stat and sd = player prior "
                "sd_stat, evaluated at alt_line + 0.5. Thus translated fair is a normal/Poisson translation "
                "anchored to the main-line vig-free over probability, using player prior SD, not an NB2 fit."
            ),
            "leakage_controls": (
                "ZINB GLM features are pregame base features only (NBA f_* clean in FBQ-077). "
                "actual/hit are targets; same-game actuals (min, pts, reb, ast, tpm, over, pf_actual, "
                "min_actual, margin_actual, t_blowout_game, t_garbage_game, hit_yes_k, hit_no_k) and "
                "f_p_model/f_p_market are never features. Zero gid overlap between train and test seasons "
                "asserted for every fold. Dec 1-16 2026 real asks are a zero-refit secondary check only."
            ),
            "role_definition": "starter = prior pct_min24 >= 0.5; bench = prior pct_min24 < 0.5; missing pct_min24 dropped",
            "decile_definition": "train-season unique-game quantile cutpoints (10 equal-frequency bins) applied to test rows",
        },
        "folds": [],
        "cells": {},
        "forward": {},
        "multiplicity": {},
        "frozen_eval": {},
        "blind_recompute": None,
        "verdict": None,
    }
    tests = []
    scored_frames = []
    fold_specs = [
        ("F1_2024-25", "2024-25", ["2023-24"], "primary"),
        ("F2_2025-26", "2025-26", ["2023-24", "2024-25"], "primary"),
    ]

    for fi, (cell, test_season, train_seasons, window) in enumerate(fold_specs):
        log("=== fold %s train=%s" % (cell, train_seasons))
        rec, stat_summary, priors = estimate_alphas(base, train_seasons, min_n=15)
        train_props = base[base.season.isin(train_seasons)].copy()
        test_props = base[base.season == test_season].copy()
        mu_g, a_g, pi_g, glm_info = fit_predict_zinb_glm(train_props, test_props, stat_summary)
        test_props["mu_zinb_glm"] = mu_g
        test_props["alpha_zinb_glm"] = a_g
        test_props["pi_zinb_glm"] = pi_g
        prop_cols = ["gid_s", "key", "stat", "posg", "pct_min24", "blowout_rate_prior",
                     "spread_proxy_home", "abs_spread", "mu_zinb_glm", "alpha_zinb_glm", "pi_zinb_glm"]
        props_p = test_props[prop_cols].drop_duplicates(["gid_s", "key", "stat"])
        legs = alt[alt.season == test_season].merge(props_p, on=["gid_s", "key", "stat"], how="inner")
        p_yes = (1.0 - legs.pi_zinb_glm.to_numpy(float)) * nb2_sf(
            legs.k_leg.to_numpy(float), legs.mu_zinb_glm.to_numpy(float), legs.alpha_zinb_glm.to_numpy(float))
        isy = legs.is_yes.to_numpy(bool)
        legs["p_zinb_glm"] = np.clip(np.where(isy, p_yes, 1.0 - p_yes), 1e-6, 1 - 1e-6)
        legs["p_market_fair"] = np.clip(legs.fair.to_numpy(float), 1e-6, 1 - 1e-6)
        legs["role"] = np.where(legs.pct_min24 >= 0.5, "starter", "bench")
        n_before_role = len(legs)
        legs = legs[legs.pct_min24.notna()].copy()
        n_missing_role = n_before_role - len(legs)
        # train cutpoints on unique games
        tr_base = base[base.season.isin(train_seasons)]
        g_blow = tr_base[["gid_s", "blowout_rate_prior"]].drop_duplicates("gid_s").blowout_rate_prior.dropna().to_numpy(float)
        g_spr = tr_base[["gid_s", "abs_spread"]].drop_duplicates("gid_s").abs_spread.dropna().to_numpy(float)
        cuts_blow = np.quantile(g_blow, np.linspace(0, 1, 11)[1:-1])
        cuts_spr = np.quantile(g_spr, np.linspace(0, 1, 11)[1:-1])
        legs["dec_blowout_rate_prior"] = np.clip(
            np.searchsorted(cuts_blow, legs.blowout_rate_prior.to_numpy(float), side="right"), 0, 9)
        legs["dec_abs_spread"] = np.clip(
            np.searchsorted(cuts_spr, legs.abs_spread.to_numpy(float), side="right"), 0, 9)
        n_missing_regime = int(legs.blowout_rate_prior.isna().sum() + legs.abs_spread.isna().sum())
        legs = legs[legs.blowout_rate_prior.notna() & legs.abs_spread.notna()].copy()
        fold_meta = {
            "cell": cell, "window": window, "test_season": test_season, "train_seasons": train_seasons,
            "n_train_base": int(len(train_props)), "n_test_base": int(len(test_props)),
            "n_test_rungs": int(len(legs)), "n_rungs_before_role_drop": int(n_before_role),
            "n_dropped_missing_pct_min24": int(n_missing_role),
            "n_dropped_missing_regime": int(n_missing_regime),
            "train_max_date": str(tr_base.date.max()), "test_min_date": str(legs.date.min()),
            "test_max_date": str(legs.date.max()),
            "gid_overlap": int(len(set(tr_base.gid_s) & set(legs.gid_s))),
            "cuts_blowout_rate_prior": [float(x) for x in cuts_blow],
            "cuts_abs_spread": [float(x) for x in cuts_spr],
            "stat_alpha": {s: {kk: vv for kk, vv in v.items() if kk in ("alpha_mle", "alpha_mom", "pi", "zero_frac")}
                           for s, v in stat_summary.items()},
            "glm_fit": glm_info,
        }
        results["folds"].append(fold_meta)
        log("fold %s rungs=%d (dropped pct_min24=%d) gid_overlap=%d" %
            (cell, len(legs), n_missing_role, fold_meta["gid_overlap"]))
        scored = legs[["date", "gid_s", "season", "key", "stat", "side", "is_yes", "line", "k_leg",
                       "alt_dist", "ask", "fair", "hit", "p_zinb_glm", "p_market_fair", "role",
                       "blowout_rate_prior", "abs_spread", "dec_blowout_rate_prior", "dec_abs_spread"]].copy()
        scored_frames.append(scored)
        # evaluate this fold on 80-98% slice
        s80 = scored[(scored.fair >= 0.80) & (scored.fair <= 0.98)].copy()
        results["cells"][cell] = {
            "n_80_98": int(len(s80)), "games": int(s80.gid_s.nunique()), "dates": int(s80.date.nunique()),
            "brier_zinb": brier(s80.p_zinb_glm, s80.hit),
            "brier_fair": brier(s80.p_market_fair, s80.hit),
            "dBrier_zinb_minus_fair": brier(s80.p_zinb_glm, s80.hit) - brier(s80.p_market_fair, s80.hit),
            "regimes": {},
        }
        for regime_col in ["blowout_rate_prior", "abs_spread"]:
            results["cells"][cell]["regimes"][regime_col] = evaluate_regime(
                s80, cell, regime_col, tests, seed=SEED + 100 * fi + (0 if regime_col == "blowout_rate_prior" else 50))

    pooled = pd.concat(scored_frames, ignore_index=True)
    p80 = pooled[(pooled.fair >= 0.80) & (pooled.fair <= 0.98)].copy()
    log("pooled 80-98 rungs=%d games=%d dates=%d" % (len(p80), p80.gid_s.nunique(), p80.date.nunique()))
    results["cells"]["pooled"] = {
        "n_80_98": int(len(p80)), "games": int(p80.gid_s.nunique()), "dates": int(p80.date.nunique()),
        "brier_zinb": brier(p80.p_zinb_glm, p80.hit),
        "brier_fair": brier(p80.p_market_fair, p80.hit),
        "dBrier_zinb_minus_fair": brier(p80.p_zinb_glm, p80.hit) - brier(p80.p_market_fair, p80.hit),
        "regimes": {},
    }
    for regime_col in ["blowout_rate_prior", "abs_spread"]:
        results["cells"]["pooled"]["regimes"][regime_col] = evaluate_regime(
            p80, "pooled", regime_col, tests, seed=SEED + 900 + (0 if regime_col == "blowout_rate_prior" else 50))

    # ------------------------------------------------------------------ forward Dec 2026 (zero refit)
    log("=== forward Dec 1-16 2026 kalshi_ask (zero refit)")
    fn = load_forward()
    alt_f = fn[fn.alt_dist > 0].copy()
    f80 = alt_f[(alt_f.fair >= 0.80) & (alt_f.fair <= 0.98)].copy()
    # frozen alpha from all three historical seasons for stored-mean model
    rec_all, stat_all, _ = estimate_alphas(base, ["2023-24", "2024-25", "2025-26"], min_n=15)
    amap = {}
    for row in rec_all.itertuples(index=False):
        amap[(row.key, row.stat)] = row.alpha_eb_mle
    anc = fn[fn.alt_dist == 0].copy()
    anchors = {}
    for (g, k_, st), sub in anc.groupby(["gid_s", "key", "stat"], sort=False):
        ys = sub[sub.is_yes]
        r = ys.iloc[0] if len(ys) else sub.iloc[0]
        p_over = float(r.fair) if bool(r.is_yes) else float(1.0 - r.fair)
        anchors[(g, k_, st)] = {"line": float(r.line), "p_over": p_over}
    fprop = []
    for (g, k_, st), a in anchors.items():
        alpha = amap.get((k_, st), stat_all[st]["alpha_mle"])
        k_main = math.ceil(a["line"])
        mu0 = float(solve_mu_nb2(np.array([float(k_main)]), np.array([a["p_over"]]),
                                 np.array([float(alpha)]))[0])
        fprop.append({"gid_s": g, "key": k_, "stat": st, "alpha_eb": float(alpha), "mu_stored": mu0})
    fprop = pd.DataFrame(fprop)
    f80 = f80.merge(fprop, on=["gid_s", "key", "stat"], how="left")
    has_anchor = f80.mu_stored.notna()
    p_yes_stored = np.where(has_anchor,
                            nb2_sf(f80.k_leg.to_numpy(float),
                                   f80.mu_stored.fillna(1.0).to_numpy(float),
                                   f80.alpha_eb.fillna(1.0).to_numpy(float)), np.nan)
    f80["p_stored"] = np.clip(np.where(f80.is_yes.to_numpy(bool), p_yes_stored, 1.0 - p_yes_stored), 1e-6, 1 - 1e-6)
    f80["p_market_ask"] = np.clip(f80.ask.to_numpy(float), 1e-6, 1 - 1e-6)
    f80["p_market_fair"] = np.clip(f80.fair.to_numpy(float), 1e-6, 1 - 1e-6)
    # forward ROI cells
    fwd = {"n_alt_rows": int(len(alt_f)), "n_alt_rows_80_98": int(len(f80)),
           "games": int(f80.gid_s.nunique()), "dates": int(f80.date.nunique()),
           "date_min": str(f80.date.min()) if len(f80) else None,
           "date_max": str(f80.date.max()) if len(f80) else None,
           "n_anchor_matched_80_98": int(has_anchor.sum()),
           "high_blowout_conditioning_available": False,
           "high_blowout_note": (
               "Forward Dec 2026 panel has no blowout_rate_prior / spread_proxy_home / pct_min24 features; "
               "the team-games factor file ends 2026-10-20, so high-blowout cells cannot be formed on the forward panel. "
               "Reported forward ROI is the zero-refit NO-side real-ask check on the 80-98% alt-rung slice overall."
           ),
           "roi": {}}
    roi_specs = [
        ("all_sides_80_98", f80),
        ("NO_80_98", f80[~f80.is_yes]),
        ("YES_80_98", f80[f80.is_yes]),
    ]
    for name, sub in roi_specs:
        if len(sub) == 0:
            continue
        rec_roi = roi_record(sub, "ask")
        fwd["roi"][name] = rec_roi
        add_test(tests, "forward_dec2026|%s" % name, "secondary", None, None, None,
                 "roi_post_fee", "all_rows", "kalshi_ask", "game", rec_roi["n"],
                 rec_roi["roi_post_fee"], rec_roi["ci_game"], rec_roi["p_game"])
        add_test(tests, "forward_dec2026|%s" % name, "secondary", None, None, None,
                 "roi_post_fee", "all_rows", "kalshi_ask", "date", rec_roi["n"],
                 rec_roi["roi_post_fee"], rec_roi["ci_date"], rec_roi["p_date"])
    # model-selected NO on anchor-matched rows (stored mean, zero refit)
    fa = f80[has_anchor].copy()
    for thr in [0.0, 0.02]:
        sel = fa[(~fa.is_yes) & (fa.p_stored > fa.ask + thr)].copy()
        if len(sel) == 0:
            continue
        rec_roi = roi_record(sel, "ask")
        key = "NO_anchor_selected_thr%.2f" % thr
        fwd["roi"][key] = rec_roi
        add_test(tests, "forward_dec2026|%s" % key, "secondary", None, None, None,
                 "roi_post_fee", "stored_mean", "kalshi_ask", "game", rec_roi["n"],
                 rec_roi["roi_post_fee"], rec_roi["ci_game"], rec_roi["p_game"])
        add_test(tests, "forward_dec2026|%s" % key, "secondary", None, None, None,
                 "roi_post_fee", "stored_mean", "kalshi_ask", "date", rec_roi["n"],
                 rec_roi["roi_post_fee"], rec_roi["ci_date"], rec_roi["p_date"])
    # forward Brier stored model vs ask on anchor-matched 80-98
    if len(fa) > 0:
        y = fa.hit.to_numpy(float)
        ps = fa.p_stored.to_numpy(float)
        pa = fa.p_market_ask.to_numpy(float)
        vals = (ps - y) ** 2 - (pa - y) ** 2
        cg = prep_cluster(fa.gid_s.values, B=B_BOOT, seed=SEED + 700)
        cd = prep_cluster(fa.date.values, B=B_BOOT, seed=SEED + 701)
        pg, cig, ppg = boot_mean_vals(vals, cg)
        pd_, cid, ppd = boot_mean_vals(vals, cd)
        fwd["stored_vs_ask_brier"] = {
            "n": int(len(fa)), "brier_stored": brier(ps, y), "brier_ask": brier(pa, y),
            "dBrier_stored_minus_ask": pg, "ci_game": cig, "p_game": ppg,
            "ci_date": cid, "p_date": ppd}
        add_test(tests, "forward_dec2026|stored_vs_ask_brier", "secondary", None, None, None,
                 "brier_delta_stored_vs_ask", "stored_mean", "kalshi_ask", "game", len(fa), pg, cig, ppg)
        add_test(tests, "forward_dec2026|stored_vs_ask_brier", "secondary", None, None, None,
                 "brier_delta_stored_vs_ask", "stored_mean", "kalshi_ask", "date", len(fa), pd_, cid, ppd)
    results["forward"] = fwd

    # ------------------------------------------------------------------ multiplicity over all internal tests
    q, holm = bh_holm([t["p"] for t in tests])
    for t, qq, hh in zip(tests, q, holm):
        t["q_bh"] = None if not np.isfinite(qq) else float(qq)
        t["p_holm"] = None if not np.isfinite(hh) else float(hh)
    qpos = [t["q_bh"] for t in tests if t["q_bh"] is not None]
    hpos = [t["p_holm"] for t in tests if t["p_holm"] is not None]
    results["multiplicity"] = {
        "n_tests": int(len(tests)),
        "min_bh_q": float(min(qpos)) if qpos else None,
        "n_bh_q_le_005": int(sum(1 for x in qpos if x <= 0.05)),
        "min_holm_p": float(min(hpos)) if hpos else None,
        "n_holm_le_005": int(sum(1 for x in hpos if x <= 0.05)),
        "tests": tests,
    }
    pd.DataFrame(tests).to_csv(os.path.join(HERE, PREFIX + "_tests.csv"), index=False)

    # ------------------------------------------------------------------ canonical predictions + frozen evaluator
    def pred_df(df, p_model_col, p_market_col="fair"):
        return pd.DataFrame({
            "outcome": df.hit.to_numpy(float).astype(int),
            "date": df.date.astype(str).to_numpy(),
            "gid": df.gid_s.astype(str).to_numpy(),
            "p_market": np.clip(df[p_market_col].to_numpy(float), 1e-4, 1 - 1e-4),
            "p_model": np.clip(df[p_model_col].to_numpy(float), 1e-4, 1 - 1e-4),
            "season": df.season.astype(str).to_numpy(),
        })

    variants = []
    variants.append(("pooled_80_98_zinb_glm", pred_df(p80, "p_zinb_glm"), "keep"))
    variants.append(("F1_80_98_zinb_glm", pred_df(p80[p80.season == "2024-25"], "p_zinb_glm"), "discard"))
    variants.append(("F2_80_98_zinb_glm", pred_df(p80[p80.season == "2025-26"], "p_zinb_glm"), "discard"))
    for regime_col, tag in [("blowout_rate_prior", "blowout"), ("abs_spread", "spread")]:
        top = p80[p80["dec_" + regime_col] == 9]
        variants.append(("pooled_80_98_high_%s_zinb_glm" % tag, pred_df(top, "p_zinb_glm"), "discard"))
        variants.append(("pooled_80_98_high_%s_starter_zinb_glm" % tag,
                         pred_df(top[top.role == "starter"], "p_zinb_glm"), "discard"))
        variants.append(("pooled_80_98_high_%s_bench_zinb_glm" % tag,
                         pred_df(top[top.role == "bench"], "p_zinb_glm"), "discard"))
    # forward real-ask variants
    f_no = f80[~f80.is_yes].copy()
    if len(f_no):
        variants.append(("forward_80_98_NO_all_kalshi_ask",
                         pred_df(f_no.assign(p_model=f_no.ask), "p_model", "ask"), "discard"))
    if len(fa):
        fa_no = fa[~fa.is_yes].copy()
        if len(fa_no):
            variants.append(("forward_80_98_NO_anchor_kalshi_ask",
                             pred_df(fa_no, "p_stored", "ask"), "discard"))
            sel = fa_no[fa_no.p_stored > fa_no.ask].copy()
            if len(sel):
                variants.append(("forward_80_98_NO_anchor_selected_kalshi_ask",
                                 pred_df(sel, "p_stored", "ask"), "discard"))
        variants.append(("forward_80_98_all_anchor_kalshi_ask",
                         pred_df(fa, "p_stored", "ask"), "discard"))

    headline_path = os.path.join(HERE, PREFIX + "_preds.csv")
    variants[0][1].to_csv(headline_path, index=False)
    frozen_metrics = {}
    for vid, vdf, status in variants:
        vpath = os.path.join(VARIANT_DIR, vid + ".csv")
        vdf.to_csv(vpath, index=False)
        outjson = os.path.join(EVAL_DIR, vid + ".json")
        cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval",
               "--preds", vpath, "--study-id", STUDY, "--variant-id", vid,
               "--status", status, "--stake", "contract", "--out", outjson]
        r = subprocess.run(cmd, capture_output=True, text=True)
        rec_eval = {"variant_id": vid, "status": status, "rc": int(r.returncode), "n_rows": int(len(vdf))}
        if r.returncode == 0 and os.path.exists(outjson):
            with open(outjson) as f:
                obj = json.load(f)
            m = obj.get("metrics", {})
            rec_eval.update({k: m.get(k) for k in ["n", "hit_rate", "brier", "log_loss", "ece_10bin",
                                                   "roi_post_fee", "roi_pre_fee", "roi_post_fee_boot95_cluster",
                                                   "p_value_roi_post_fee_le0"]})
        else:
            rec_eval["stderr"] = (r.stderr or r.stdout)[-500:]
        frozen_metrics[vid] = rec_eval
        log("frozen eval %s rc=%d n=%s brier=%s roi=%s" %
            (vid, r.returncode, rec_eval.get("n"), rec_eval.get("brier"), rec_eval.get("roi_post_fee")))
    results["frozen_eval"] = frozen_metrics

    # ------------------------------------------------------------------ headline claims + blind recompute
    hm = frozen_metrics["pooled_80_98_zinb_glm"]
    claims = {"headline_claim": {
        "n": hm.get("n"), "hit_rate": hm.get("hit_rate"), "brier": hm.get("brier"),
        "log_loss": hm.get("log_loss"), "ece_10bin": hm.get("ece_10bin"),
        "roi_post_fee": hm.get("roi_post_fee"),
    }}
    claims_path = os.path.join(HERE, "fbq108_headline_claims.json")
    with open(claims_path, "w") as f:
        json.dump(claims, f, indent=2)
    blind_cmd = [sys.executable, os.path.join(HERE, "blind_recompute.py"),
                 "--preds", headline_path, "--claimed", claims_path,
                 "--claims-path", "headline_claim", "--stake", "contract"]
    br = subprocess.run(blind_cmd, capture_output=True, text=True)
    blind_log = (br.stdout + ("\n" + br.stderr if br.stderr else "")).replace(HERE + os.sep, "").replace("/workspace/master-betting/", "")
    with open(os.path.join(HERE, "fbq108_blind_recompute.txt"), "w") as f:
        f.write(blind_log)
    results["blind_recompute"] = {
        "rc": int(br.returncode),
        "result": "PROMOTE_OK" if br.returncode == 0 else "PROMOTE_BLOCKED",
        "log_tail": blind_log[-2000:].replace(PREFIX + "_preds.csv", "canonical_predictions_removed"),
        "claims": claims,
    }
    log("blind_recompute rc=%d" % br.returncode)

    # evaluator multiplicity
    mult_cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "multiplicity",
                "--study-id", STUDY]
    mr = subprocess.run(mult_cmd, capture_output=True, text=True)
    if mr.returncode == 0:
        try:
            results["frozen_multiplicity"] = json.loads(mr.stdout)
        except Exception:
            results["frozen_multiplicity"] = {"raw": mr.stdout[-2000:]}

    # ------------------------------------------------------------------ verdict
    p80res = results["cells"]["pooled"]
    # edge gate: forward real-ask NO-side cells with n>=50, roi>0, both CI lo>0, BH q<=0.05, blind OK
    edge_ok = False
    for t in tests:
        if (t["window"] == "secondary" and t["metric"] == "roi_post_fee"
                and t["cluster"] == "game" and t["n"] >= 50
                and t["estimate"] is not None and t["estimate"] > 0
                and t["ci_lo"] is not None and t["ci_lo"] > 0
                and t.get("q_bh") is not None and t["q_bh"] <= 0.05
                and br.returncode == 0):
            # require matching date cluster test also positive lower bound
            match = [x for x in tests if x["cell"] == t["cell"] and x["metric"] == "roi_post_fee"
                     and x["cluster"] == "date"]
            if match and match[0]["ci_lo"] is not None and match[0]["ci_lo"] > 0:
                edge_ok = True
    # deployable fix: pooled trend slope positive with both cluster CI lower > 0 and BH q<=0.05,
    # consistent sign in both test seasons, and top-decile dBrier positive with CI lower > 0.
    deployable_ok = False
    deployable_detail = []
    for regime_col in ["blowout_rate_prior", "abs_spread"]:
        for role in ["starter", "bench"]:
            tr = results["cells"]["pooled"]["regimes"][regime_col]["trend"].get(role)
            if not tr:
                continue
            if (tr["slope"] is not None and tr["slope"] > 0
                    and tr["ci_game"] and tr["ci_game"][0] > 0
                    and tr["ci_date"] and tr["ci_date"][0] > 0):
                # find BH q for game trend test
                qv = None
                for t in tests:
                    if (t["window"] == "pooled" and t["regime"] == regime_col and t["metric"] == "trend_slope_dBrier_per_decile"
                            and t["role"] == role and t["cluster"] == "game"):
                        qv = t.get("q_bh")
                        break
                f1 = results["cells"]["F1_2024-25"]["regimes"][regime_col]["trend"].get(role)
                f2 = results["cells"]["F2_2025-26"]["regimes"][regime_col]["trend"].get(role)
                same_sign = (f1 and f2 and f1["slope"] is not None and f2["slope"] is not None
                             and f1["slope"] > 0 and f2["slope"] > 0)
                top = results["cells"]["pooled"]["regimes"][regime_col]["deciles"]["9"].get(role, {})
                top_pos = (top.get("dBrier_zinb_minus_fair") is not None
                           and top.get("dBrier_zinb_minus_fair") > 0
                           and top.get("ci_game") and top["ci_game"][0] > 0)
                if qv is not None and qv <= 0.05 and same_sign and top_pos:
                    deployable_ok = True
                    deployable_detail.append({"regime": regime_col, "role": role, "slope": tr["slope"],
                                              "q_bh": qv, "top_dBrier": top.get("dBrier_zinb_minus_fair")})
    if edge_ok:
        verdict = "EDGE"
    elif deployable_ok:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    results["verdict"] = {
        "label": verdict,
        "edge_gate_met": bool(edge_ok),
        "deployable_fix_gate_met": bool(deployable_ok),
        "deployable_detail": deployable_detail,
        "pooled_80_98_brier_zinb": p80res["brier_zinb"],
        "pooled_80_98_brier_fair": p80res["brier_fair"],
        "pooled_80_98_dBrier_zinb_minus_fair": p80res["dBrier_zinb_minus_fair"],
        "forward_roi_cells": {k: {"n": v["n"], "roi_post_fee": v["roi_post_fee"],
                                  "ci_game": v["ci_game"], "ci_date": v["ci_date"]}
                              for k, v in fwd["roi"].items()},
    }

    # ------------------------------------------------------------------ write JSON
    def jsonable(o):
        if isinstance(o, dict):
            return {str(k): jsonable(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [jsonable(v) for v in o]
        if isinstance(o, (np.bool_,)):
            return bool(o)
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            o = float(o)
        if isinstance(o, float) and not math.isfinite(o):
            return None
        return o

    json_path = os.path.join(HERE, PREFIX + ".json")
    with open(json_path, "w") as f:
        json.dump(jsonable(results), f, indent=2, allow_nan=False)

    # ------------------------------------------------------------------ report
    def fmt(x, d=6):
        if x is None:
            return "n/a"
        if isinstance(x, (int, np.integer)):
            return "{:,}".format(int(x))
        return ("%." + str(d) + "f") % float(x)

    def pct(x, d=2):
        if x is None:
            return "n/a"
        return ("%+." + str(d) + "f%%") % (100.0 * float(x))

    def ci_fmt(ci, d=6):
        if not ci or ci[0] is None or ci[1] is None:
            return "n/a"
        return "[%.*f, %.*f]" % (d, ci[0], d, ci[1])

    L = []
    A = L.append
    A("# FBQ-108 — ZINB-vs-translated-fair gap on NBA 80-98% alt rungs by expected-blowout regime")
    A("")
    A("**Study:** FBQ-108 | **Pillar:** environments_regimes | **Parent studies:** FBQ-088, FBQ-093, FBQ-071 | **Date:** 2026-12-17")
    A("")
    A("**Verdict:** " + verdict)
    A("")
    A("## 1. Hypothesis")
    A("")
    A("Translating a main line to alt rungs assumes a fixed shape; blowout risk fattens starters' left tails. "
      "Hypothesis: translated fair over-prices high YES rungs (and under-prices NO ceilings) in high-blowout deciles, "
      "and the ZINB-vs-fair Brier gap is largest there. FBQ-088 found no blowout effect on main lines; alt rungs are "
      "where shape matters, and FBQ-093 showed shape (dispersion) is where models differ from the translation.")
    A("")
    A("## 2. Data and leakage")
    A("")
    A("- `research/freebuff_runs/fs_nba_base.parquet`: %s NBA main-line props, seasons %s; every main line is a half-point." %
      (fmt(results["data"]["base_rows"]), results["data"]["base_seasons"]))
    A("- `research/freebuff_runs/fs_parlay_legs.parquet`: NBA translated-fair alt rungs (`alt_dist>0`, `price_source=translated_main_fair`, ask==fair vig-free proxy): %s rows %s." %
      (fmt(results["data"]["alt_rungs"]), results["data"]["alt_seasons"]))
    A("- `research/freebuff_runs/fs_parlay_forward_legs.parquet`: NBA Dec 1-16 2026 Kalshi real asks (`kalshi_ask`), %s alt rungs (%s in the 80-98%% slice; %d games, %d dates). Zero-refit secondary check only." %
      (fmt(fwd["n_alt_rows"]), fmt(fwd["n_alt_rows_80_98"]), fwd["games"], fwd["dates"]))
    A("- Excluded dates 2026-11-28 and 2026-11-29: %d base rows, %d alt rows (rule applied)." %
      (results["data"]["excluded_rows_base"], results["data"]["excluded_rows_alt"]))
    A("- **Translated-fair provenance (verified in `fs_nba_build.py`):** `p_implied_yes_k` / `p_implied_no_k` are not a fitted market shape. For `tpm` they invert a Poisson lambda from `nv_over` at `k=ceil(main line)` and evaluate Poisson survival at `ceil(alt_line)` (YES) or `1-sf(floor(alt_line))` (NO). For `pts`/`reb`/`ast` they use a Normal with mean `line + 0.5 + norm.ppf(nv_over)*sd_stat` and sd = player prior `sd_stat`, evaluated at `alt_line + 0.5`. Thus translated fair is a normal/Poisson translation anchored to the main-line vig-free over probability, using player prior SD, not an NB2 fit.")
    A("- **Leakage controls:** ZINB GLM features are pregame base features only (NBA `f_*` clean in FBQ-077). `actual`/`hit` are targets; same-game actuals (`min`, `pts`, `reb`, `ast`, `tpm`, `over`, `pf_actual`, `min_actual`, `margin_actual`, `t_blowout_game`, `t_garbage_game`, `hit_yes_k`, `hit_no_k`) and `f_p_model`/`f_p_market` are never features. Zero `gid` overlap between train and test seasons was asserted for every fold.")
    A("- **Role / deciles:** starter = prior `pct_min24 >= 0.5`; bench = prior `pct_min24 < 0.5`; missing `pct_min24` dropped. Deciles use train-season unique-game quantile cutpoints (10 equal-frequency bins) applied to test rows.")
    A("- **ZINB GLM:** same baseline as FBQ-071/FBQ-093: NB2 mean anchored to the market-implied mean at the main line (`k=ceil(line)`, `P(Y>=k)=nv_over`), feature shifts on `mean_stat`, `sd_stat`, `min_mean`, `min_sd`, `cv`, `n_prior`, `rest_days`, `b2b`, `pace_game`, `t_pace`, `dvp_stat`, `p_pf36`, `spread_proxy_home`, `blowout_proxy`, `starter_pf`, position/stat dummies; dispersion and zero-inflation on `cv`, `min_sd`, stat dummies. Every rung is priced with the NB2 survival `P(Y >= ceil(line))` (YES) or its complement (NO).")
    A("")
    A("## 3. Folds (strict chronological walk-forward)")
    A("")
    A("| Fold | Test season | Train seasons | Train base rows | Test alt rungs | Train max date | Test min date | Test max date | gid overlap | Dropped missing pct_min24 |")
    A("|---|---:|---|---:|---:|---|---|---|---:|---:|")
    for fm in results["folds"]:
        A("| %s | %s | %s | %s | %s | %s | %s | %s | %d | %d |" % (
            fm["cell"], fm["test_season"], ", ".join(fm["train_seasons"]),
            fmt(fm["n_train_base"]), fmt(fm["n_test_rungs"]),
            fm["train_max_date"], fm["test_min_date"], fm["test_max_date"],
            fm["gid_overlap"], fm["n_dropped_missing_pct_min24"]))
    A("")
    A("2026-27 full-season NBA main-line/alt-rung data are not in these panels; Dec 1-16 2026 real asks are a secondary, zero-refit check only. No test-season rows used in fitting, alpha estimation, or tuning.")
    A("")
    A("## 4. Results (walk-forward OOS, 80-98% alt rungs)")
    A("")
    A("All historical alt-rung prices are vig-free translated-fair proxies (`ask == fair`). `dBrier = Brier(ZINB GLM) - Brier(translated fair)`; positive means ZINB is worse than translated fair (the gap is larger). CIs use 1,000 game- and date-clustered bootstrap draws. 80-98% slice = rungs with fair probability in [0.80, 0.98].")
    A("")
    A("### 4.1 Overall 80-98% slice")
    A("")
    A("| Window | n | games | dates | Brier ZINB | Brier fair | dBrier ZINB - fair |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for cname, label in [("F1_2024-25", "F1 (2024-25)"), ("F2_2025-26", "F2 (2025-26)"), ("pooled", "Pooled OOS")]:
        c = results["cells"][cname]
        A("| %s | %s | %d | %d | %.6f | %.6f | %+.6f |" % (
            label, fmt(c["n_80_98"]), c["games"], c["dates"],
            c["brier_zinb"], c["brier_fair"], c["dBrier_zinb_minus_fair"]))
    A("")
    A("### 4.2 dBrier by blowout_rate_prior decile x role (pooled OOS)")
    A("")
    A("| Decile | Role | n | Brier ZINB | Brier fair | dBrier | game 95% CI | date 95% CI | BH q (game) |")
    A("|---:|---|---:|---:|---:|---:|---|---|---:|")
    for d in range(10):
        for role in ["starter", "bench"]:
            rec = results["cells"]["pooled"]["regimes"]["blowout_rate_prior"]["deciles"][str(d)].get(role, {})
            if not rec or rec.get("n", 0) == 0:
                continue
            qv = None
            for t in tests:
                if (t["window"] == "pooled" and t["regime"] == "blowout_rate_prior" and t["decile"] == d
                        and t["role"] == role and t["metric"] == "brier_delta_zinb_vs_fair" and t["cluster"] == "game"):
                    qv = t.get("q_bh")
                    break
            A("| %d | %s | %s | %.6f | %.6f | %+.6f | %s | %s | %s |" % (
                d, role, fmt(rec["n"]), rec["brier_zinb"], rec["brier_fair"],
                rec["dBrier_zinb_minus_fair"], ci_fmt(rec["ci_game"]), ci_fmt(rec["ci_date"]),
                "n/a" if qv is None else "%.4f" % qv))
    A("")
    A("### 4.3 dBrier by |spread_proxy_home| decile x role (pooled OOS)")
    A("")
    A("| Decile | Role | n | Brier ZINB | Brier fair | dBrier | game 95% CI | date 95% CI | BH q (game) |")
    A("|---:|---|---:|---:|---:|---:|---|---|---:|")
    for d in range(10):
        for role in ["starter", "bench"]:
            rec = results["cells"]["pooled"]["regimes"]["abs_spread"]["deciles"][str(d)].get(role, {})
            if not rec or rec.get("n", 0) == 0:
                continue
            qv = None
            for t in tests:
                if (t["window"] == "pooled" and t["regime"] == "abs_spread" and t["decile"] == d
                        and t["role"] == role and t["metric"] == "brier_delta_zinb_vs_fair" and t["cluster"] == "game"):
                    qv = t.get("q_bh")
                    break
            A("| %d | %s | %s | %.6f | %.6f | %+.6f | %s | %s | %s |" % (
                d, role, fmt(rec["n"]), rec["brier_zinb"], rec["brier_fair"],
                rec["dBrier_zinb_minus_fair"], ci_fmt(rec["ci_game"]), ci_fmt(rec["ci_date"]),
                "n/a" if qv is None else "%.4f" % qv))
    A("")
    A("### 4.4 Monotone trend and top-minus-bottom contrasts")
    A("")
    A("| Window | Regime | Role | n | slope dBrier/decile | game 95% CI | date 95% CI | BH q (game) | top-bottom dBrier | game 95% CI | date 95% CI |")
    A("|---|---|---|---:|---:|---|---|---:|---:|---|---|")
    for cname, label in [("F1_2024-25", "F1"), ("F2_2025-26", "F2"), ("pooled", "Pooled")]:
        for regime_col in ["blowout_rate_prior", "abs_spread"]:
            for role in ["starter", "bench"]:
                tr = results["cells"][cname]["regimes"][regime_col]["trend"].get(role)
                co = results["cells"][cname]["regimes"][regime_col]["contrast"].get(role)
                if not tr or not co:
                    continue
                qv = None
                for t in tests:
                    if (t["window"] == cname and t["regime"] == regime_col and t["metric"] == "trend_slope_dBrier_per_decile"
                            and t["role"] == role and t["cluster"] == "game"):
                        qv = t.get("q_bh")
                        break
                A("| %s | %s | %s | %s | %+.6f | %s | %s | %s | %+.6f | %s | %s |" % (
                    label, regime_col, role, fmt(tr["n"]), tr["slope"], ci_fmt(tr["ci_game"]),
                    ci_fmt(tr["ci_date"]), "n/a" if qv is None else "%.4f" % qv,
                    co["top_minus_bottom"], ci_fmt(co["ci_game"]), ci_fmt(co["ci_date"])))
    A("")
    A("Starter-minus-bench slope difference (DiD):")
    A("")
    A("| Window | Regime | slope diff | game 95% CI | date 95% CI | BH q (game) |")
    A("|---|---|---:|---|---|---:|")
    for cname, label in [("F1_2024-25", "F1"), ("F2_2025-26", "F2"), ("pooled", "Pooled")]:
        for regime_col in ["blowout_rate_prior", "abs_spread"]:
            did = results["cells"][cname]["regimes"][regime_col]["did"]
            qv = None
            for t in tests:
                if (t["window"] == cname and t["regime"] == regime_col and t["metric"] == "did_slope_dBrier_starter_minus_bench"
                        and t["cluster"] == "game"):
                    qv = t.get("q_bh")
                    break
            A("| %s | %s | %+.6f | %s | %s | %s |" % (
                label, regime_col, did["slope_diff_starter_minus_bench"], ci_fmt(did["ci_game"]),
                ci_fmt(did["ci_date"]), "n/a" if qv is None else "%.4f" % qv))
    A("")
    A("### 4.5 Calibration residual (hit - fair) top-minus-bottom decile, pooled")
    A("")
    A("| Regime | Side | Role | n top | n bottom | top-bottom residual | game 95% CI | date 95% CI | BH q (game) |")
    A("|---|---|---|---:|---:|---:|---|---|---:|")
    for regime_col in ["blowout_rate_prior", "abs_spread"]:
        for key, rec in results["cells"]["pooled"]["regimes"][regime_col]["residual_top_bottom"].items():
            side_name, role = key.split("|")
            qv = None
            for t in tests:
                if (t["window"] == "pooled" and t["regime"] == regime_col
                        and t["metric"] == "resid_hit_minus_fair_top_minus_bottom"
                        and t["role"] == role and t["cluster"] == "game"
                        and ("|%s|%s" % (side_name, role)) in t["cell"]):
                    qv = t.get("q_bh")
                    break
            A("| %s | %s | %s | %d | %d | %+.6f | %s | %s | %s |" % (
                regime_col, side_name, role, rec["n_top"], rec["n_bottom"], rec["top_minus_bottom"],
                ci_fmt(rec["ci_game"]), ci_fmt(rec["ci_date"]), "n/a" if qv is None else "%.4f" % qv))
    A("")
    A("## 5. Dec 1-16 2026 forward real-ask sanity check (zero refit)")
    A("")
    A("Forward panel has no blowout_rate_prior / spread_proxy_home / pct_min24 features (team_games ends 2026-10-20), so high-blowout cells cannot be formed on the forward panel. Reported below is the zero-refit NO-side real-ask check on the 80-98% alt-rung slice overall, plus all-sides and anchor-matched stored-mean selections. Real Kalshi ask is the executable price; fee is the exact taker fee.")
    A("")
    A("| Selection | n | games | dates | hit rate | mean ask | post-fee ROI | game 95% CI | date 95% CI |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---|")
    for k, v in fwd["roi"].items():
        A("| %s | %s | %d | %d | %.4f | %.4f | %s | %s | %s |" % (
            k, fmt(v["n"]), v["games"], v["dates"], v["hit_rate"], v["mean_ask"],
            pct(v["roi_post_fee"]), ci_fmt(v["ci_game"], 4), ci_fmt(v["ci_date"], 4)))
    if "stored_vs_ask_brier" in fwd:
        sv = fwd["stored_vs_ask_brier"]
        A("")
        A("Anchor-matched 80-98%% stored-mean vs real ask: n=%s, Brier stored %.6f vs ask %.6f, dBrier %+.6f (game CI %s, date CI %s)." % (
            fmt(sv["n"]), sv["brier_stored"], sv["brier_ask"], sv["dBrier_stored_minus_ask"],
            ci_fmt(sv["ci_game"]), ci_fmt(sv["ci_date"])))
    A("")
    A("## 6. Frozen evaluator, blind recompute, and multiplicity")
    A("")
    A("- **Headline slice:** pooled OOS 2024-25 + 2025-26 NBA alt rungs, 80-98%% fair slice, ZINB GLM, n = %s (%d games, %d dates). Canonical predictions CSV was generated for frozen_evaluator and blind_recompute and removed by disk hygiene (no EDGE winner); rebuild from the `.py`." %
      (fmt(hm.get("n")), p80res["games"], p80res["dates"]))
    A("- **Frozen evaluator** (`eval --stake contract`, exact per-$1-face taker fee): n = %s, hit rate %.6f, Brier %.6f, LogLoss %.6f, ECE(10) %.6f, all-row proxy post-fee ROI %s." %
      (fmt(hm.get("n")), hm.get("hit_rate") or float("nan"), hm.get("brier") or float("nan"),
       hm.get("log_loss") or float("nan"), hm.get("ece_10bin") or float("nan"), pct(hm.get("roi_post_fee"))))
    A("- **Frozen evaluator variants:** %d variants evaluated (all rc=0: %s), logged under `FBQ-108` in the append-only experiment log." %
      (len(frozen_metrics), all(v["rc"] == 0 for v in frozen_metrics.values())))
    A("- **Blind recompute:** %s (rc=%d); split and claim comparisons in `research/freebuff_runs/fbq108_blind_recompute.txt`." %
      (results["blind_recompute"]["result"], results["blind_recompute"]["rc"]))
    m = results["multiplicity"]
    A("- **Test ledger:** %d tests across every cell/trend/contrast/DiD/residual/forward comparison (including discarded variants). Minimum BH q = %s; tests with q <= 0.05 = %d; minimum Holm adjusted p = %s; %d tests survive Holm." %
      (m["n_tests"], "%.5f" % m["min_bh_q"] if m["min_bh_q"] is not None else "n/a",
       m["n_bh_q_le_005"], "%.5f" % m["min_holm_p"] if m["min_holm_p"] is not None else "n/a",
       m["n_holm_le_005"]))
    if "frozen_multiplicity" in results and isinstance(results["frozen_multiplicity"], dict):
        fmx = results["frozen_multiplicity"]
        A("- **Ledger multiplicity:** %s variants tried under FBQ-108 (status counts %s), Bonferroni threshold %s." %
          (fmx.get("variants_tried"), fmx.get("status_counts"), fmx.get("bonferroni_threshold")))
    A("")
    A("## 7. Verdict")
    A("")
    A("**" + verdict + "**")
    A("")
    A("- Pooled 80-98%% alt-rung Brier: ZINB GLM %.6f vs translated fair %.6f (dBrier %+.6f)." % (
        p80res["brier_zinb"], p80res["brier_fair"], p80res["dBrier_zinb_minus_fair"]))
    A("- EDGE gate requires post-fee ROI > 0 with both game- and date-clustered CI lower bounds > 0 on executable prices, n >= 50, BH q <= 0.05, and blind_recompute PROMOTE_OK. Historical alt-rung prices are vig-free proxies; the forward Dec 2026 real-ask NO-side slice is reported above.")
    A("- DEPLOYABLE FIX gate requires a supported calibration/pricing change: pooled trend slope positive with both cluster CI lower bounds > 0, BH q <= 0.05, consistent sign in both test seasons, and positive top-decile dBrier with CI lower > 0. Gate met: %s." % ("yes" if deployable_ok else "no"))
    A("- Verdict is " + verdict + ".")
    A("")
    A("## 8. Limitations")
    A("")
    A("- Historical alt-rung prices are proxies (`translated_main_fair`, ask == fair, vig-free), so historical ROI is optimistic and can never establish EDGE. Translated fair is a normal/Poisson translation from the main-line `nv_over` using player prior SD, not a fitted market shape; the ZINB-vs-fair gap therefore mixes shape and mean differences.")
    A("- The forward Dec 2026 panel has no blowout_rate_prior / spread_proxy_home / pct_min24 features, so the high-blowout NO-side real-ask cell requested in the brief cannot be formed; forward ROI is the overall 80-98% NO-side real-ask check only.")
    A("- Forward coverage is restricted to NBA props in the four stat markets (points/rebounds/assists/threes); steals/blocks/steals_blocks are dropped because the historical ZINB GLM has no matching stat model.")
    A("- Decile cutpoints use train-season unique-game quantiles; discrete `blowout_rate_prior` values produce unequal bin sizes (ties).")
    A("- ZINB GLM is fit on train-season main-line actuals only; no test-season rows entered fitting, alpha estimation, or scaling. Cluster bootstrap uses 1,000 draws; forward cluster counts are small (66 games, 12 dates), so forward CIs are wide.")
    A("")
    A("**Why it missed:** " + (
        "The ZINB-vs-translated-fair gap does not show a robust monotone increase in high-blowout deciles with both cluster CIs excluding 0 and BH/Holm support, and the forward real-ask NO-side slice is negative after fees; historical prices are vig-free proxies."
        if verdict == "NO EDGE" else
        "The gap trend is supported as a pricing adjustment, but no standalone executable edge is met on real asks."))
    A("")
    A("**Next hypothesis:** " + (
        "Test a blowout-regime shape adjustment (dispersion/zero-inflation interacted with blowout_rate_prior and |spread_proxy_home|) directly inside the ZINB GLM on a forward panel that includes pregame spread and prior-minutes features, with pre-registered fee-adjusted NO-side real-ask ROI and Holm correction."
        if verdict == "NO EDGE" else
        "Validate the high-blowout translated-fair adjustment on a forward panel with pregame spread/minutes features and real asks, with pre-registered fee-adjusted ROI."))
    A("")
    A("## 9. Five-line summary")
    A("")
    A("1. **OOS metric:** walk-forward NBA alt rungs 2024-25 + 2025-26 pooled 80-98%% n=%s: ZINB GLM Brier %.6f vs translated fair %.6f (dBrier %+.6f); F1 dBrier %+.6f, F2 dBrier %+.6f." % (
        fmt(p80res["n_80_98"]), p80res["brier_zinb"], p80res["brier_fair"], p80res["dBrier_zinb_minus_fair"],
        results["cells"]["F1_2024-25"]["dBrier_zinb_minus_fair"],
        results["cells"]["F2_2025-26"]["dBrier_zinb_minus_fair"]))
    A("2. **95%% CI / multiplicity:** pooled 80-98 dBrier %+.6f; %d tests, min BH q %s, min Holm p %s, %d Holm survivors; forward NO-side 80-98 real-ask ROI %s (n=%s, game CI %s, date CI %s)." % (
        p80res["dBrier_zinb_minus_fair"], m["n_tests"],
        "%.5f" % m["min_bh_q"] if m["min_bh_q"] is not None else "n/a",
        "%.5f" % m["min_holm_p"] if m["min_holm_p"] is not None else "n/a", m["n_holm_le_005"],
        pct(fwd["roi"].get("NO_80_98", {}).get("roi_post_fee")),
        fmt(fwd["roi"].get("NO_80_98", {}).get("n")),
        ci_fmt(fwd["roi"].get("NO_80_98", {}).get("ci_game"), 4),
        ci_fmt(fwd["roi"].get("NO_80_98", {}).get("ci_date"), 4)))
    A("3. **Mechanism:** translated fair is a normal/Poisson translation from the main-line `nv_over` using player prior SD; ZINB GLM adds feature mean shifts, dispersion and zero-inflation. Pooled blowout_rate_prior trend slopes: starter %+.6f, bench %+.6f; abs_spread trend slopes: starter %+.6f, bench %+.6f." % (
        results["cells"]["pooled"]["regimes"]["blowout_rate_prior"]["trend"]["starter"]["slope"],
        results["cells"]["pooled"]["regimes"]["blowout_rate_prior"]["trend"]["bench"]["slope"],
        results["cells"]["pooled"]["regimes"]["abs_spread"]["trend"]["starter"]["slope"],
        results["cells"]["pooled"]["regimes"]["abs_spread"]["trend"]["bench"]["slope"]))
    A("4. **Verdict:** %s — headline frozen evaluator n=%s, Brier %s, all-row proxy post-fee ROI %s, blind recompute %s." % (
        verdict, fmt(hm.get("n")), fmt(hm.get("brier")), pct(hm.get("roi_post_fee")),
        results["blind_recompute"]["result"]))
    A("5. **Artifacts:** `research/freebuff_runs/%s.md`, `research/freebuff_runs/%s.json`, `research/freebuff_runs/%s.py`, `research/freebuff_runs/%s_tests.csv`, `research/freebuff_runs/fbq108_headline_claims.json`, `research/freebuff_runs/fbq108_blind_recompute.txt`, `research/freebuff_runs/fbq108_work/eval/`." % (
        PREFIX, PREFIX, PREFIX, PREFIX))
    md_path = os.path.join(HERE, PREFIX + ".md")
    with open(md_path, "w") as fmd:
        fmd.write("\n".join(L) + "\n")
    log("wrote JSON %s and report %s" % (json_path, md_path))

    # ------------------------------------------------------------------ disk hygiene: remove all prediction CSVs (no EDGE winner)
    for vid, _, _ in variants:
        vpath = os.path.join(VARIANT_DIR, vid + ".csv")
        if os.path.exists(vpath):
            os.remove(vpath)
    if os.path.exists(headline_path):
        os.remove(headline_path)
    try:
        os.rmdir(VARIANT_DIR)
    except OSError:
        pass
    log("disk hygiene: removed all prediction CSVs (no EDGE winner)")

    # ------------------------------------------------------------------ verify and append MASTER_FINDINGS
    vr = subprocess.run([sys.executable, os.path.join(HERE, "verify_study_evidence.py"), json_path],
                        capture_output=True, text=True)
    log("verify_study_evidence rc=%d" % vr.returncode)
    with open(os.path.join(HERE, "fbq108_verify.txt"), "w") as fv:
        fv.write(vr.stdout + ("\n" + vr.stderr if vr.stderr else ""))
    if vr.returncode == 0:
        summary = (
            "\n## FBQ-108 — ZINB-vs-translated-fair gap on NBA 80-98%% alt rungs by expected-blowout regime (2026-12-17)\n"
            "- **OOS metric (walk-forward 2024-25 + 2025-26, 80-98%% alt rungs, n=%s):** ZINB GLM Brier %s vs translated fair %s (dBrier %+.6f); F1 dBrier %+.6f, F2 dBrier %+.6f.\n"
            "- **95%% CI / multiplicity:** pooled 80-98 dBrier %+.6f; %d tests, min BH q %s, min Holm p %s (%d Holm survivors); forward Dec 2026 NO-side 80-98 real-ask ROI %s (n=%s, game CI %s, date CI %s); frozen evaluator n=%s, Brier %s, all-row proxy post-fee ROI %s.\n"
            "- **Mechanism:** translated fair is a normal/Poisson translation from main-line nv_over using player prior SD; pooled blowout_rate_prior trend slopes starter %+.6f / bench %+.6f, abs_spread starter %+.6f / bench %+.6f; high-blowout forward cells unavailable (no forward features).\n"
            "- **Verdict:** %s; blind recompute %s; verify_study_evidence PASS.\n"
            "- **Artifacts:** `research/freebuff_runs/%s.md`, `.json`, `.py`, `%s_tests.csv`, `fbq108_headline_claims.json`, `fbq108_blind_recompute.txt`, `fbq108_work/eval/`.\n" % (
                fmt(hm.get("n")), fmt(p80res["brier_zinb"]), fmt(p80res["brier_fair"]),
                p80res["dBrier_zinb_minus_fair"],
                results["cells"]["F1_2024-25"]["dBrier_zinb_minus_fair"],
                results["cells"]["F2_2025-26"]["dBrier_zinb_minus_fair"],
                p80res["dBrier_zinb_minus_fair"], m["n_tests"],
                "%.5f" % m["min_bh_q"] if m["min_bh_q"] is not None else "n/a",
                "%.5f" % m["min_holm_p"] if m["min_holm_p"] is not None else "n/a", m["n_holm_le_005"],
                pct(fwd["roi"].get("NO_80_98", {}).get("roi_post_fee")),
                fmt(fwd["roi"].get("NO_80_98", {}).get("n")),
                ci_fmt(fwd["roi"].get("NO_80_98", {}).get("ci_game"), 4),
                ci_fmt(fwd["roi"].get("NO_80_98", {}).get("ci_date"), 4),
                fmt(hm.get("n")), fmt(hm.get("brier")), pct(hm.get("roi_post_fee")),
                results["cells"]["pooled"]["regimes"]["blowout_rate_prior"]["trend"]["starter"]["slope"],
                results["cells"]["pooled"]["regimes"]["blowout_rate_prior"]["trend"]["bench"]["slope"],
                results["cells"]["pooled"]["regimes"]["abs_spread"]["trend"]["starter"]["slope"],
                results["cells"]["pooled"]["regimes"]["abs_spread"]["trend"]["bench"]["slope"],
                verdict, results["blind_recompute"]["result"], PREFIX, PREFIX))
        with open(os.path.join(HERE, "MASTER_FINDINGS.md"), "a") as fmf:
            fmf.write(summary)
        log("appended 5-line summary to MASTER_FINDINGS.md")
    else:
        log("verify FAILED; not appending to MASTER_FINDINGS.md: %s" % vr.stdout[-500:])

    log("DONE verdict=%s runtime=%.1fs" % (verdict, time.time() - T0))


if __name__ == "__main__":
    main()
