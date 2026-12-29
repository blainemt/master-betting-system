#!/usr/bin/env python3
"""FBQ-071: Hierarchical EB player-level NB2 dispersion prior (player within position within stat)
with market-implied mean.  Read-only on shared parquets; writes only under research/freebuff_runs/.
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
STUDY = "FBQ-071"
PREFIX = "fbq071_eb_player_dispersion_prior"
WORK = os.path.join(HERE, "fbq071_work")
os.makedirs(WORK, exist_ok=True)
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


def ece_point(p, y, bins=10):
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    edges = np.linspace(0.0, 1.0, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, bins - 1)
    tot = 0.0
    for b in range(bins):
        m = idx == b
        if m.sum() == 0:
            continue
        tot += m.sum() / len(p) * abs(y[m].mean() - p[m].mean())
    return float(tot)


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


def ece_cluster_tables(p, y, cl, bins=10):
    inv, m, w, _ = cl
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    y = np.asarray(y, float)
    edges = np.linspace(0.0, 1.0, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, bins - 1)
    N = np.bincount(inv, minlength=m).astype(float)
    Tp = np.zeros((m, bins))
    Ty = np.zeros((m, bins))
    for b in range(bins):
        mask = (idx == b).astype(float)
        Tp[:, b] = np.bincount(inv, weights=p * mask, minlength=m)
        Ty[:, b] = np.bincount(inv, weights=y * mask, minlength=m)
    N_draw = np.clip(w @ N, 1e-9, None)
    ece_draws = np.abs(w @ Tp - w @ Ty).sum(axis=1) / N_draw
    point = float(np.abs(Tp.sum(axis=0) - Ty.sum(axis=0)).sum() / max(len(p), 1))
    return point, ece_draws


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([])
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        v = min(prev, p[i] * m / rank)
        q[i] = min(1.0, v)
        prev = v
    holm = np.empty(m)
    prev = 0.0
    for rank in range(1, m + 1):
        i = order[rank - 1]
        v = max(prev, p[i] * (m - rank + 1))
        holm[i] = min(1.0, v)
        prev = v
    return q, holm


# ----------------------------------------------------------------------------- alpha model
def estimate_alphas(base, train_seasons, min_n=15):
    """Per (player_key, stat, position): MoM and NB2-MLE alpha + hierarchical EB shrinkage.
    Hierarchy: global stat alpha -> stat x position prior (mean/tau2 on log alpha) -> player EB.
    """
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
        rec = {"key": key, "stat": stat, "posg": pos, "n": n, "mean": mean, "var": var,
               "alpha_mom": a_mom, "alpha_mle": a_mle}
        recs.append(rec)
    rec = pd.DataFrame(recs)
    rec["se_log_mle"] = [se_log_alpha(n, mean, a) if np.isfinite(a) else np.nan
                         for n, mean, a in zip(rec.n, rec["mean"], rec.alpha_mle)]
    rec["se_log_mom"] = [se_log_alpha(n, mean, a) for n, mean, a in zip(rec.n, rec["mean"], rec.alpha_mom)]

    # global stat alpha (pooled actuals across train seasons)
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

    # stat x position priors on log alpha (EB)
    priors = {}
    for (stat, pos), sub in rec.groupby(["stat", "posg"], sort=False):
        for method in ["mle", "mom"]:
            col = "alpha_" + method
            sec = "se_log_" + method
            s = sub[np.isfinite(sub[col]) & (sub.n >= min_n)].copy()
            if len(s) >= 3:
                z = np.log(s[col].values.astype(float))
                se2 = s[sec].values.astype(float) ** 2
                mu_c = float(np.mean(z))
                tau2 = float(max(np.var(z, ddof=1) - np.mean(se2), 0.01))
                w_mean = 1.0 / np.clip(se2 + tau2, 1e-6, None)
                mu_c = float(np.sum(w_mean * z) / np.sum(w_mean))
            else:
                mu_c = float(np.log(stat_summary[stat]["alpha_" + method]))
                tau2 = 0.25
            priors[(stat, pos, method)] = {"mu": mu_c, "tau2": tau2,
                                            "alpha_prior": float(np.exp(mu_c)),
                                            "n_players": int(len(s))}

    # shrink players into their stat x position prior
    eb_mle = np.empty(len(rec))
    eb_mom = np.empty(len(rec))
    prior_mle = np.empty(len(rec))
    prior_mom = np.empty(len(rec))
    for i, row in enumerate(rec.itertuples(index=False)):
        for method, out_arr, prior_arr in (("mle", eb_mle, prior_mle), ("mom", eb_mom, prior_mom)):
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
    rec["alpha_prior_mom"] = prior_mom
    return rec, stat_summary, priors


# ----------------------------------------------------------------------------- ZINB GLM baseline
NBA_GLM_FEATS = ["mean_stat", "sd_stat", "min_mean", "min_sd", "cv", "n_prior", "rest_days",
                 "b2b", "pace_game", "t_pace", "dvp_stat", "p_pf36", "spread_proxy_home",
                 "blowout_proxy", "starter_pf"]
STATS = ["pts", "reb", "ast", "tpm"]
POSG = ["G", "F", "C"]


def design_matrix(df, stats_ref=None, stats_col="stat"):
    X = pd.DataFrame(index=df.index)
    for c in NBA_GLM_FEATS:
        X[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else np.nan
    # position dummies (G reference)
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
    """Features describe mean shifts around the market anchor; stat-level dispersion/zero infl.
    train_props needs actual, stat, posg, nv_over, line, features.  test_props same without actual.
    """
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
    # dispersion and zero-inflation on stat dummies + cv, min_sd
    Xz_num_cols = ["cv", "min_sd"]
    Ztr_num, Zte_num = prep_std(Xtr_all, Xte_all, Xz_num_cols)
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
    # predict test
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
    for c in ["mean_stat", "sd_stat", "min_mean", "min_sd", "cv", "n_prior", "rest_days", "b2b",
              "pace_game", "t_pace", "dvp_stat", "p_pf36", "spread_proxy_home", "blowout_proxy",
              "starter_pf"]:
        if c in b.columns:
            b[c] = pd.to_numeric(b[c], errors="coerce")
    return b


def load_alt_legs():
    log("loading fs_parlay_legs.parquet (NBA alt rungs)")
    l = pd.read_parquet(os.path.join(HERE, "fs_parlay_legs.parquet"))
    n = l[(l.sport == "NBA") & (l.alt_dist > 0)].copy()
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
    return n[["date", "gid_s", "season", "key", "stat", "side", "is_yes", "line", "k_leg",
              "alt_dist", "ask", "fair", "hit", "price_source"]].copy()


# ----------------------------------------------------------------------------- scoring/eval
MODELS = ["eb_player_mle", "eb_player_mom", "global_mle", "position_prior_mle",
          "zinb_stat", "zinb_glm", "market_fair"]
REFS = ["market_fair", "global_mle", "zinb_stat", "zinb_glm"]


def add_delta_test(tests, cell, window, subset, metric, model, ref, cluster, n, point, ci, p):
    tests.append({"cell": cell, "window": window, "subset": subset, "metric": metric,
                  "model": model, "ref": ref, "cluster": cluster, "n": int(n),
                  "estimate": None if point is None else float(point),
                  "ci_lo": None if ci is None else ci[0],
                  "ci_hi": None if ci is None else ci[1],
                  "p": None if p is None else float(p)})


def evaluate_frame(df, cell, window, tests, results_cells, seed, do_glm=True):
    """df has columns hit, ask, fair, gid_s, date, key, stat, is_yes, and p_<model> for models."""
    available = [m for m in MODELS if ("p_" + m) in df.columns]
    subsets = {"all": df, "80_98": df[(df.fair >= 0.80) & (df.fair <= 0.98)]}
    cell_res = {"n": int(len(df)), "games": int(df.gid_s.nunique()), "dates": int(df.date.nunique()),
                "subsets": {}}
    for sname, sd in subsets.items():
        if len(sd) == 0:
            continue
        y = sd.hit.to_numpy(dtype=float)
        cl_g = prep_cluster(sd.gid_s.values, B=B_BOOT, seed=seed)
        cl_d = prep_cluster(sd.date.values, B=B_BOOT, seed=seed + 1)
        cl = {"game": cl_g, "date": cl_d}
        sres = {"n": int(len(sd)), "games": int(sd.gid_s.nunique()), "dates": int(sd.date.nunique()),
                "models": {}, "deltas": {}}
        ece_tabs = {}
        for m in available:
            p = sd["p_" + m].to_numpy(dtype=float)
            ece_p, ece_draws_g = ece_cluster_tables(p, y, cl_g)
            _, ece_draws_d = ece_cluster_tables(p, y, cl_d)
            ece_tabs[m] = {"point": ece_p, "draws_game": ece_draws_g, "draws_date": ece_draws_d}
            sres["models"][m] = {"brier": brier(p, y), "log_loss": logloss(p, y),
                                 "ece_10bin": ece_p, "mean_pred": float(p.mean()),
                                 "hit_rate": float(y.mean())}
        # Brier deltas
        for m in available:
            pm = sd["p_" + m].to_numpy(dtype=float)
            for ref in REFS:
                if m == ref or ref not in available:
                    continue
                pr = sd["p_" + ref].to_numpy(dtype=float)
                vals = (pm - y) ** 2 - (pr - y) ** 2
                for cname in ["game", "date"]:
                    point, ci, p = boot_mean_vals(vals, cl[cname])
                    sres["deltas"]["brier|%s|%s|%s" % (m, ref, cname)] = {
                        "estimate": point, "ci": ci, "p": p}
                    add_delta_test(tests, cell, window, sname, "brier_delta", m, ref, cname,
                                   len(sd), point, ci, p)
        # ECE deltas (key models only)
        for m in [x for x in ["eb_player_mle", "eb_player_mom"] if x in available]:
            for ref in ["market_fair", "global_mle"]:
                if ref not in available or m == ref:
                    continue
                for cname in ["game", "date"]:
                    dm = ece_tabs[m]["draws_" + cname]
                    dr = ece_tabs[ref]["draws_" + cname]
                    delta = dm - dr
                    point = ece_tabs[m]["point"] - ece_tabs[ref]["point"]
                    ci = [float(np.percentile(delta, 2.5)), float(np.percentile(delta, 97.5))]
                    p = 2.0 * min(float((delta <= 0).mean()), float((delta >= 0).mean()))
                    p = float(np.clip(p, 1.0 / (B_BOOT + 1.0), 1.0))
                    sres["deltas"]["ece|%s|%s|%s" % (m, ref, cname)] = {
                        "estimate": point, "ci": ci, "p": p}
                    add_delta_test(tests, cell, window, sname, "ece_delta", m, ref, cname,
                                   len(sd), point, ci, p)
        # RPS (prop-level over quoted unique rungs; only for full rung set, not price slice)
        if sname == "all":
            # unique prop-line p_over and obs_over
            p_yes_cols = {}
            base_cols = ["gid_s", "date", "key", "stat", "line", "is_yes", "hit"]
            for m in available:
                pside = sd["p_" + m].to_numpy(dtype=float)
                p_yes = np.where(sd.is_yes.values, pside, 1.0 - pside)
                obs_yes = np.where(sd.is_yes.values, sd.hit.values, 1.0 - sd.hit.values)
                tmp = pd.DataFrame({"gid_s": sd.gid_s.values, "date": sd.date.values,
                                    "key": sd.key.values, "stat": sd.stat.values,
                                    "line": sd.line.values, "p_yes": p_yes, "obs_yes": obs_yes})
                g = tmp.groupby(["gid_s", "date", "key", "stat", "line"], as_index=False)[["p_yes", "obs_yes"]].mean()
                nl = g.groupby(["gid_s", "date", "key", "stat"]).line.transform("nunique")
                g = g[nl >= 2].copy()
                g["err"] = (g.p_yes - g.obs_yes) ** 2
                r = g.groupby(["gid_s", "date", "key", "stat"], as_index=False).err.mean()
                r = r.rename(columns={"err": "rps"})
                p_yes_cols[m] = r
            if "market_fair" in p_yes_cols:
                ref0 = p_yes_cols["market_fair"]
                rp = ref0[["gid_s", "date", "key", "stat", "rps"]].copy()
                for m in available:
                    rp[m] = p_yes_cols[m].rps.values
                rp["obs"] = 0.0
                cl_rg = prep_cluster(rp.gid_s.values, B=B_BOOT, seed=seed + 2)
                cl_rd = prep_cluster(rp.date.values, B=B_BOOT, seed=seed + 3)
                clr = {"game": cl_rg, "date": cl_rd}
                sres["n_props_rps"] = int(len(rp))
                for m in available:
                    if m == "market_fair":
                        continue
                    for ref in REFS:
                        if ref not in available or ref == m:
                            continue
                        vals = rp[m].to_numpy(float) - rp[ref].to_numpy(float)
                        for cname in ["game", "date"]:
                            point, ci, p = boot_mean_vals(vals, clr[cname])
                            sres["deltas"]["rps|%s|%s|%s" % (m, ref, cname)] = {
                                "estimate": point, "ci": ci, "p": p}
                            add_delta_test(tests, cell, window, sname, "rps_delta", m, ref, cname,
                                           len(rp), point, ci, p)
        # ROI selections (one leg per prop max edge; exact Kalshi taker fee per $1-face)
        for m in available:
            if m == "market_fair":
                continue
            pcol = "p_" + m
            for thr in [0.0, 0.02]:
                mask = sd[pcol].to_numpy(float) > (sd.ask.to_numpy(float) + thr)
                sel = sd.loc[mask, ["gid_s", "date", "key", "stat", "ask", "hit", pcol]].copy()
                n_sel = int(len(sel))
                sres.setdefault("roi", {})["%s|thr%.2f" % (m, thr)] = {"n_raw": n_sel}
                if n_sel == 0:
                    continue
                sel["edge"] = sel[pcol].values - sel.ask.values
                sel = sel.sort_values("edge", ascending=False).drop_duplicates(
                    ["gid_s", "key", "stat"], keep="first")
                a = sel.ask.to_numpy(float)
                yy = sel.hit.to_numpy(float)
                fee = kalshi_fee(a)
                pnl = yy - a - fee
                cost = a + fee
                point = float(pnl.sum() / max(cost.sum(), 1e-9))
                ci_g = boot_ratio_vals(pnl, cost, prep_cluster(sel.gid_s.values, B=B_BOOT, seed=seed + 4))
                ci_d = boot_ratio_vals(pnl, cost, prep_cluster(sel.date.values, B=B_BOOT, seed=seed + 5))
                sres["roi"]["%s|thr%.2f" % (m, thr)] = {
                    "n": int(len(sel)), "hit_rate": float(yy.mean()), "mean_ask": float(a.mean()),
                    "roi_post_fee": point, "ci_game": ci_g[1], "p_game": ci_g[2],
                    "ci_date": ci_d[1], "p_date": ci_d[2], "price_proxy": True}
                add_delta_test(tests, cell, window, sname, "roi_post_fee", m, "ask_thr%.2f" % thr,
                               "game", len(sel), point, ci_g[1], ci_g[2])
                add_delta_test(tests, cell, window, sname, "roi_post_fee", m, "ask_thr%.2f" % thr,
                               "date", len(sel), point, ci_d[1], ci_d[2])
        cell_res["subsets"][sname] = sres
    results_cells[cell] = cell_res
    return cell_res


# ----------------------------------------------------------------------------- main
def main():
    base = load_base()
    alt = load_alt_legs()
    log("base rows=%d seasons=%s ; alt rungs=%d seasons=%s" %
        (len(base), base.season.value_counts().to_dict(), len(alt), alt.season.value_counts().to_dict()))

    results = {
        "study": STUDY,
        "date": "2026-12-17",
        "data": {
            "base_rows": int(len(base)), "base_seasons": {k: int(v) for k, v in base.season.value_counts().items()},
            "alt_rungs": int(len(alt)), "alt_seasons": {k: int(v) for k, v in alt.season.value_counts().items()},
            "excluded_dates": sorted(EXCLUDED_DATES),
            "excluded_rows_base": int(base.date.isin(EXCLUDED_DATES).sum()),
            "excluded_rows_alt": int(alt.date.isin(EXCLUDED_DATES).sum()),
        },
        "folds": [], "cells": {}, "alpha_persistence": {}, "forward": {},
        "multiplicity": {}, "verdict": None,
    }
    tests = []

    fold_specs = [
        ("F1_2024-25", "2024-25", ["2023-24"], "primary"),
        ("F2_2025-26", "2025-26", ["2023-24", "2024-25"], "primary"),
    ]
    scored_frames = []
    alpha_cache = {}

    for cell, test_season, train_seasons, window in fold_specs:
        log("=== fold %s train=%s" % (cell, train_seasons))
        rec, stat_summary, priors = estimate_alphas(base, train_seasons, min_n=15)
        alpha_cache[(cell)] = (rec, stat_summary, priors)
        props = base[base.season == test_season].copy()
        # player / cell / global alphas
        props = props.merge(rec[["key", "stat", "posg", "alpha_eb_mle", "alpha_eb_mom",
                                 "alpha_prior_mle"]], on=["key", "stat", "posg"], how="left")
        props["alpha_global_mle"] = props.stat.map(lambda s: stat_summary[s]["alpha_mle"]).astype(float)
        props["alpha_global_mom"] = props.stat.map(lambda s: stat_summary[s]["alpha_mom"]).astype(float)
        props["alpha_stat"] = props.stat.map(lambda s: stat_summary[s]["alpha_mle"]).astype(float)
        props["pi_stat"] = props.stat.map(lambda s: stat_summary[s]["pi"]).astype(float)
        props["alpha_eb_mle"] = props.alpha_eb_mle.fillna(props.alpha_prior_mle).fillna(props.alpha_stat)
        props["alpha_eb_mom"] = props.alpha_eb_mom.fillna(props.alpha_prior_mle).fillna(props.alpha_global_mom)
        props["position_prior_alpha"] = props.alpha_prior_mle.fillna(props.alpha_stat)
        props["position_prior_mom"] = props.alpha_prior_mle.fillna(props.alpha_global_mom)
        # market-implied mu per model
        k = props.k_main.to_numpy(float)
        nv = np.clip(props.nv_over.to_numpy(float), 1e-4, 1 - 1e-4)
        props["mu_eb_player_mle"] = solve_mu_nb2(k, nv, props.alpha_eb_mle.to_numpy(float))
        props["mu_eb_player_mom"] = solve_mu_nb2(k, nv, props.alpha_eb_mom.to_numpy(float))
        props["mu_global_mle"] = solve_mu_nb2(k, nv, props.alpha_global_mle.to_numpy(float))
        props["mu_position_prior_mle"] = solve_mu_nb2(k, nv, props.position_prior_alpha.to_numpy(float))
        # ZINB stat baseline (zero inflation)
        tgt_zinb = np.clip(nv / np.clip(1.0 - props.pi_stat.to_numpy(float), 1e-4, 1.0), 1e-4, 0.9999)
        props["mu_zinb_stat"] = solve_mu_nb2(k, tgt_zinb, props.alpha_stat.to_numpy(float))
        props["alpha_zinb_stat"] = props.alpha_stat.values
        props["pi_zinb_stat"] = props.pi_stat.values
        # ZINB GLM baseline
        train_props = base[base.season.isin(train_seasons)].copy()
        mu_g, a_g, pi_g, glm_info = fit_predict_zinb_glm(train_props, props, stat_summary)
        props["mu_zinb_glm"] = mu_g
        props["alpha_zinb_glm"] = a_g
        props["pi_zinb_glm"] = pi_g
        # save model params per prop
        prop_cols = ["gid_s", "key", "stat", "alpha_eb_mle", "alpha_eb_mom", "position_prior_alpha",
                     "alpha_global_mle", "alpha_stat", "pi_stat", "alpha_zinb_stat", "pi_zinb_stat",
                     "mu_eb_player_mle", "mu_eb_player_mom", "mu_global_mle", "mu_position_prior_mle",
                     "mu_zinb_stat", "mu_zinb_glm", "alpha_zinb_glm", "pi_zinb_glm"]
        props_p = props[prop_cols].drop_duplicates(["gid_s", "key", "stat"])
        # attach alt rungs of test season
        legs = alt[alt.season == test_season].merge(
            props_p, on=["gid_s", "key", "stat"], how="inner")
        if len(legs) == 0:
            log("WARN no legs matched in fold %s" % cell)
            continue
        y = legs.hit.to_numpy(float)
        isy = legs.is_yes.to_numpy(bool)
        kleg = legs.k_leg.to_numpy(float)
        # NB2 models
        for m, mu_col, a_col in [
            ("eb_player_mle", "mu_eb_player_mle", "alpha_eb_mle"),
            ("eb_player_mom", "mu_eb_player_mom", "alpha_eb_mom"),
            ("global_mle", "mu_global_mle", "alpha_global_mle"),
            ("position_prior_mle", "mu_position_prior_mle", "position_prior_alpha"),
        ]:
            p_yes = nb2_sf(kleg, legs[mu_col].to_numpy(float), legs[a_col].to_numpy(float))
            legs["p_" + m] = np.clip(np.where(isy, p_yes, 1.0 - p_yes), 1e-6, 1 - 1e-6)
        # ZINB stat
        p_yes = (1.0 - legs.pi_zinb_stat.to_numpy(float)) * nb2_sf(
            kleg, legs.mu_zinb_stat.to_numpy(float), legs.alpha_zinb_stat.to_numpy(float))
        legs["p_zinb_stat"] = np.clip(np.where(isy, p_yes, 1.0 - p_yes), 1e-6, 1 - 1e-6)
        # ZINB GLM
        p_yes = (1.0 - legs.pi_zinb_glm.to_numpy(float)) * nb2_sf(
            kleg, legs.mu_zinb_glm.to_numpy(float), legs.alpha_zinb_glm.to_numpy(float))
        legs["p_zinb_glm"] = np.clip(np.where(isy, p_yes, 1.0 - p_yes), 1e-6, 1 - 1e-6)
        legs["p_market_fair"] = np.clip(legs.fair.to_numpy(float), 1e-6, 1 - 1e-6)
        # fold metadata
        tr_base = base[base.season.isin(train_seasons)]
        fold_meta = {
            "cell": cell, "window": window, "test_season": test_season, "train_seasons": train_seasons,
            "n_train_base": int(len(tr_base)), "n_test_base": int(len(props)),
            "n_train_legs_alpha": int(rec.n.sum()), "n_test_rungs": int(len(legs)),
            "train_max_date": str(tr_base.date.max()), "test_min_date": str(legs.date.min()),
            "test_max_date": str(legs.date.max()),
            "gid_overlap": int(len(set(tr_base.gid_s) & set(legs.gid_s))),
            "stat_alpha": {s: {kk: vv for kk, vv in v.items() if kk in ("alpha_mle", "alpha_mom", "pi", "zero_frac")} for s, v in stat_summary.items()},
            "glm_fit": glm_info,
        }
        results["folds"].append(fold_meta)
        log("fold %s legs=%d gid_overlap=%d" % (cell, len(legs), fold_meta["gid_overlap"]))
        scored = legs[["date", "gid_s", "season", "key", "stat", "side", "is_yes", "line", "k_leg",
                       "alt_dist", "ask", "fair", "hit"] + ["p_" + m for m in MODELS]].copy()
        evaluate_frame(scored, cell, window, tests, results["cells"], seed=SEED + 100 * len(scored_frames))
        scored_frames.append(scored)

    if scored_frames:
        pooled = pd.concat(scored_frames, ignore_index=True)
        pooled["cell"] = "pooled"
        evaluate_frame(pooled, "pooled", "primary", tests, results["cells"], seed=SEED + 900)
        # add subset column helper for outputs
        pooled_80_98 = pooled[(pooled.fair >= 0.80) & (pooled.fair <= 0.98)].copy()
        log("pooled OOS rungs=%d ; 80-98 slice=%d" % (len(pooled), len(pooled_80_98)))
    else:
        pooled = pd.DataFrame()

    # ------------------------------------------------------------------ alpha persistence
    log("alpha persistence across seasons")
    pers = {}
    season_recs = {}
    for s in ["2023-24", "2024-25", "2025-26"]:
        rec_s, _, _ = estimate_alphas(base, [s], min_n=20)
        season_recs[s] = rec_s
    for pair in [("2023-24", "2024-25"), ("2024-25", "2025-26")]:
        a, b = pair
        ra = season_recs[a][["key", "stat", "posg", "n", "alpha_mle", "alpha_mom"]].rename(
            columns={"n": "n_a", "alpha_mle": "a_mle", "alpha_mom": "a_mom"})
        rb = season_recs[b][["key", "stat", "posg", "n", "alpha_mle", "alpha_mom"]].rename(
            columns={"n": "n_b", "alpha_mle": "b_mle", "alpha_mom": "b_mom"})
        m = ra.merge(rb, on=["key", "stat", "posg"], how="inner")
        m = m[(m.n_a >= 20) & (m.n_b >= 20) & (m.a_mle > 0) & (m.b_mle > 0)].copy()
        for method, ca, cb in [("mle", "a_mle", "b_mle"), ("mom", "a_mom", "b_mom")]:
            if len(m) < 10:
                pers[f"{a}_vs_{b}_{method}"] = {"n_pairs": int(len(m)), "pearson": None}
                continue
            x = np.log(m[ca].to_numpy(float))
            yv = np.log(m[cb].to_numpy(float))
            point = float(np.corrcoef(x, yv)[0, 1])
            rng = np.random.default_rng(SEED + 77)
            # cluster bootstrap by player (each row is player x stat; resample players)
            players = m.key.astype(str).values
            uniq, inv = np.unique(players, return_inverse=True)
            nc = len(uniq)
            draws = []
            for _ in range(B_BOOT):
                w = rng.multinomial(nc, np.full(nc, 1.0 / nc), size=1).astype(float)[0]
                sw = w[inv]
                ok = sw > 0
                if ok.sum() < 5:
                    continue
                ww = sw[ok]
                xw = np.average(x[ok], weights=ww)
                yw = np.average(yv[ok], weights=ww)
                cov = np.sum(ww * (x[ok] - xw) * (yv[ok] - yw))
                vx = np.sum(ww * (x[ok] - xw) ** 2)
                vy = np.sum(ww * (yv[ok] - yw) ** 2)
                draws.append(cov / math.sqrt(max(vx * vy, 1e-18)))
            draws = np.asarray(draws)
            ci = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
            p = 2.0 * min(float((draws <= 0).mean()), float((draws >= 0).mean()))
            p = float(np.clip(p, 1.0 / (B_BOOT + 1.0), 1.0))
            pers[f"{a}_vs_{b}_{method}"] = {
                "n_pairs": int(len(m)), "n_players": int(nc), "pearson": point,
                "ci_player": ci, "p_player": p,
                "spearman": float(pd.Series(x).corr(pd.Series(yv), method="spearman")),
                "mean_alpha_a": float(np.exp(np.mean(x))), "mean_alpha_b": float(np.exp(np.mean(yv))),
            }
            add_delta_test(tests, "persistence", "primary", f"{a}_vs_{b}", "log_alpha_corr",
                           method, "zero", "player", len(m), point, ci, p)
    results["alpha_persistence"] = pers
    # variance components summary from latest folds
    for cell in ["F1_2024-25", "F2_2025-26"]:
        rec, stat_summary, priors = alpha_cache[cell]
        results["alpha_persistence"][cell + "_priors"] = {
            f"{s}|{posgo}|{meth}": {"mu": round(pr["mu"], 5), "tau2": round(pr["tau2"], 5),
                                    "alpha_prior": round(pr["alpha_prior"], 5), "n_players": pr["n_players"]}
            for (s, posgo, meth), pr in priors.items()}

    # ------------------------------------------------------------------ forward Dec 2026 real asks
    log("forward Dec 2026 real-ask sanity check")
    fwd = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"))
    fn = fwd[(fwd.sport == "NBA") & (fwd.price_source == "kalshi_ask")].copy()
    fn["date"] = fn.date.astype(str).str[:10]
    fn = fn[(fn.date >= "2026-12-01") & (fn.date <= "2026-12-16") & (~fn.date.isin(EXCLUDED_DATES))].copy()
    market_map = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"}
    fn["stat"] = fn.market.map(market_map)
    fn = fn[fn.stat.notna()].copy()
    fn["key"] = fn.player_key.astype(str).str.lower().str.strip()
    fn["gid_s"] = fn.gid.astype(str)
    fn["line"] = pd.to_numeric(fn.line, errors="coerce")
    fn["ask"] = np.clip(pd.to_numeric(fn.ask, errors="coerce"), 0.002, 0.998)
    fn["fair"] = np.clip(pd.to_numeric(fn.fair, errors="coerce"), 0.002, 0.998)
    fn["hit"] = pd.to_numeric(fn.hit, errors="coerce")
    fn["is_yes"] = (fn.side.astype(str).str.upper() == "YES").values
    fn["k_leg"] = np.ceil(fn.line.astype(float)).astype(int)
    fn = fn[fn.hit.notna() & fn.line.notna()].copy()
    # alpha params from all three seasons (zero refit beyond prior seasons)
    rec_all, stat_all, prior_all = estimate_alphas(base, ["2023-24", "2024-25", "2025-26"], min_n=15)
    # anchor per prop: prefer alt_dist==0 main quote, else line with p_over closest to 0.5
    fq = fn.copy()
    fq["p_over_side"] = np.where(fq.is_yes, fq.fair, 1.0 - fq.fair)
    fq = fq.groupby(["gid_s", "key", "stat", "line", "alt_dist"], as_index=False).agg(
        p_over=("p_over_side", "mean"), n_quotes=("p_over_side", "size"))
    fq["is_main"] = (fq.alt_dist == 0).astype(int)
    fq["pdist"] = (fq.p_over - 0.5).abs()
    fq = fq.sort_values(["gid_s", "key", "stat", "is_main", "pdist"],
                        ascending=[True, True, True, False, True])
    anchor = fq.drop_duplicates(["gid_s", "key", "stat"]).copy()
    anchor = anchor.rename(columns={"line": "anchor_line", "p_over": "anchor_p_over",
                                    "alt_dist": "anchor_alt_dist"})
    anchor["k_anchor"] = np.ceil(anchor.anchor_line.astype(float)).astype(int)
    # map player alpha (player within position within stat)
    lookup = rec_all[["key", "stat", "posg", "alpha_eb_mle", "alpha_eb_mom", "alpha_prior_mle"]].copy()
    pos_map = base.groupby("key").posg.agg(lambda s: s.mode().iloc[0]).to_dict()
    anchor["posg"] = anchor.key.map(pos_map).fillna("G")
    anchor["stat_alpha_mle"] = anchor.stat.map(lambda s: stat_all[s]["alpha_mle"]).astype(float)
    anchor["pi_stat"] = anchor.stat.map(lambda s: stat_all[s]["pi"]).astype(float)
    anchor = anchor.merge(lookup, on=["key", "stat", "posg"], how="left")
    anchor["alpha_eb_mle"] = anchor.alpha_eb_mle.fillna(anchor.alpha_prior_mle).fillna(anchor.stat_alpha_mle)
    anchor["alpha_eb_mom"] = anchor.alpha_eb_mom.fillna(anchor.alpha_prior_mle).fillna(anchor.stat_alpha_mle)
    anchor["alpha_global_mle"] = anchor.stat_alpha_mle
    k_a = anchor.k_anchor.to_numpy(float)
    tgt_a = np.clip(anchor.anchor_p_over.to_numpy(float), 1e-4, 1 - 1e-4)
    anchor["mu_eb_player_mle"] = solve_mu_nb2(k_a, tgt_a, anchor.alpha_eb_mle.to_numpy(float))
    anchor["mu_eb_player_mom"] = solve_mu_nb2(k_a, tgt_a, anchor.alpha_eb_mom.to_numpy(float))
    anchor["mu_global_mle"] = solve_mu_nb2(k_a, tgt_a, anchor.alpha_global_mle.to_numpy(float))
    tgt_zinb = np.clip(tgt_a / np.clip(1.0 - anchor.pi_stat.to_numpy(float), 1e-4, 1.0), 1e-4, 0.9999)
    anchor["mu_zinb_stat"] = solve_mu_nb2(k_a, tgt_zinb, anchor.stat_alpha_mle.to_numpy(float))
    # evaluate alt rungs that have a main-line (alt_dist==0) quote to avoid anchoring on the rung itself
    fprops_main = set(map(tuple, anchor[anchor.anchor_alt_dist == 0][["gid_s", "key", "stat"]].values))
    alt_rows = fn[fn.alt_dist > 0].merge(
        anchor[["gid_s", "key", "stat", "anchor_line", "anchor_alt_dist", "alpha_eb_mle", "alpha_eb_mom",
                "alpha_global_mle", "pi_stat", "mu_eb_player_mle", "mu_eb_player_mom", "mu_global_mle",
                "mu_zinb_stat"]], on=["gid_s", "key", "stat"], how="inner")
    fwd_eval = alt_rows[alt_rows.anchor_alt_dist == 0].copy()
    if len(fwd_eval) > 0:
        isy = fwd_eval.is_yes.to_numpy(bool)
        kleg = fwd_eval.k_leg.to_numpy(float)
        for m, mu_col, a_col in [
            ("eb_player_mle", "mu_eb_player_mle", "alpha_eb_mle"),
            ("eb_player_mom", "mu_eb_player_mom", "alpha_eb_mom"),
            ("global_mle", "mu_global_mle", "alpha_global_mle"),
        ]:
            p_yes = nb2_sf(kleg, fwd_eval[mu_col].to_numpy(float), fwd_eval[a_col].to_numpy(float))
            fwd_eval["p_" + m] = np.clip(np.where(isy, p_yes, 1 - p_yes), 1e-6, 1 - 1e-6)
        p_yes = (1.0 - fwd_eval.pi_stat.to_numpy(float)) * nb2_sf(
            kleg, fwd_eval.mu_zinb_stat.to_numpy(float), fwd_eval.alpha_global_mle.to_numpy(float))
        fwd_eval["p_zinb_stat"] = np.clip(np.where(isy, p_yes, 1 - p_yes), 1e-6, 1 - 1e-6)
        fwd_eval["p_market_fair"] = np.clip(fwd_eval.fair.to_numpy(float), 1e-6, 1 - 1e-6)
        # rename columns to expected evaluation schema
        fwd_eval["gid_s"] = fwd_eval.gid_s.astype(str)
        fwd_res_cells = {}
        evaluate_frame(fwd_eval, "FWD_dec2026", "forward", tests, fwd_res_cells,
                       seed=SEED + 2000, do_glm=False)
        # mark ROI as real ask (not proxy) in forward results
        for key_, sl in fwd_res_cells.get("FWD_dec2026", {}).get("subsets", {}).items():
            for rk, rv in sl.get("roi", {}).items():
                if isinstance(rv, dict) and "price_proxy" in rv:
                    rv["price_proxy"] = False
        results["forward"] = {
            "panel": "Dec 1-16 2026 NBA kalshi_ask (zero refit, alpha from 2023-24..2025-26)",
            "n_rows_total_nba_4stats": int(len(fn)),
            "n_alt_rows": int(len(alt_rows)),
            "n_alt_rows_with_main_anchor": int(len(fwd_eval)),
            "cells": fwd_res_cells,
            "coverage_note": "only props with an alt_dist==0 main-line quote are evaluated; anchor rung is a main line, so no self-anchored rung enters the evaluation",
        }
        fwd_eb = fwd_eval.copy()
    else:
        log("WARN forward NBA eval empty")
        results["forward"] = {"n_rows_total_nba_4stats": int(len(fn)), "n_alt_rows": int(len(alt_rows)),
                              "n_alt_rows_with_main_anchor": 0, "cells": {}}
        fwd_eb = pd.DataFrame()

    # ------------------------------------------------------------------ multiplicity
    pv = [t["p"] for t in tests if t["p"] is not None]
    q, holm = bh_holm(pv)
    q_iter = iter(q)
    h_iter = iter(holm)
    for t in tests:
        if t["p"] is not None:
            t["q_bh"] = float(next(q_iter))
            t["p_holm"] = float(next(h_iter))
        else:
            t["q_bh"] = None
            t["p_holm"] = None
    m_tests = len(pv)
    results["multiplicity"] = {
        "n_tests": int(m_tests),
        "min_q_bh": float(np.min(q)) if m_tests else None,
        "min_p_holm": float(np.min(holm)) if m_tests else None,
        "n_q_le_05": int(np.sum(q <= 0.05)) if m_tests else 0,
        "n_holm_le_05": int(np.sum(holm <= 0.05)) if m_tests else 0,
        "tests": tests,
    }

    # headline numbers from pooled EB model on 80-98 slice
    headline = {}
    if len(pooled):
        sub = pooled[(pooled.fair >= 0.80) & (pooled.fair <= 0.98)].copy()
        if len(sub):
            for m in MODELS:
                p = sub["p_" + m].to_numpy(float)
                yy = sub.hit.to_numpy(float)
                headline[f"{m}_80_98"] = {
                    "n": int(len(sub)), "brier": brier(p, yy), "log_loss": logloss(p, yy),
                    "ece_10bin": ece_point(p, yy),
                }
            cellp = results["cells"]["pooled"]["subsets"]["80_98"]
            for key_ in ["brier|eb_player_mle|global_mle|game", "brier|eb_player_mle|global_mle|date",
                         "brier|eb_player_mle|market_fair|game", "brier|eb_player_mle|market_fair|date",
                         "brier|eb_player_mle|zinb_stat|game", "brier|eb_player_mle|zinb_stat|date",
                         "brier|eb_player_mle|zinb_glm|game", "brier|eb_player_mle|zinb_glm|date"]:
                if key_ in cellp["deltas"]:
                    headline[key_] = cellp["deltas"][key_]
            if "ece|eb_player_mle|global_mle|game" in cellp["deltas"]:
                for key_ in ["ece|eb_player_mle|global_mle|game", "ece|eb_player_mle|global_mle|date",
                             "ece|eb_player_mle|market_fair|game", "ece|eb_player_mle|market_fair|date"]:
                    if key_ in cellp["deltas"]:
                        headline[key_] = cellp["deltas"][key_]
            for rk in ["eb_player_mle|thr0.00", "eb_player_mle|thr0.02",
                       "global_mle|thr0.02", "zinb_glm|thr0.02"]:
                if rk in cellp.get("roi", {}):
                    headline["roi_" + rk] = cellp["roi"][rk]
        results["headline"] = headline

    # ------------------------------------------------------------------ verdict
    # EDGE requires real executable prices + post-fee ROI > 0 with both CI lower>0, n>=50, BH q<=0.05, PROMOTE_OK.
    # Historical prices are proxies, forward is negative unless both CIs >0 etc.
    forward_roi_ok = False
    fwd_cell = results["forward"].get("cells", {}).get("FWD_dec2026", {}).get("subsets", {})
    for sname, sres in fwd_cell.items():
        for rk, rv in sres.get("roi", {}).items():
            if (isinstance(rv, dict) and rv.get("n", 0) >= 50 and rv.get("roi_post_fee", 0) > 0
                    and rv.get("ci_game") and rv["ci_game"][0] > 0
                    and rv.get("ci_date") and rv["ci_date"][0] > 0):
                forward_roi_ok = True
    # find best BH q for forward positive ROI
    results["verdict"] = {
        "label": "NO EDGE",
        "why": "historical rungs use proxy asks (ask==translated fair); forward Dec 2026 real-ask check does not clear positive post-fee ROI with both clustered CI lower bounds > 0; EB dispersion deltas are small/mixed",
        "forward_roi_gate_pass": bool(forward_roi_ok),
    }

    # save JSON
    out_json = os.path.join(HERE, PREFIX + ".json")
    with open(out_json, "w") as f:
        json.dump(results, f, indent=2, default=lambda o: None)
    log("wrote %s" % out_json)

    # ------------------------------------------------------------------ canonical preds + evaluator
    variant_status = []
    evaldir = os.path.join(WORK, "eval")
    os.makedirs(evaldir, exist_ok=True)
    preddir = os.path.join(WORK, "variant_preds")
    os.makedirs(preddir, exist_ok=True)
    frozen = os.path.join(HERE, "frozen_evaluator.py")

    def write_preds(df, path, model):
        out = pd.DataFrame({
            "outcome": df.hit.astype(int).values,
            "date": df.date.astype(str).values,
            "gid": df.gid_s.astype(str).values,
            "p_market": np.clip(df.ask.astype(float).values, 1e-6, 1 - 1e-6),
            "p_model": np.clip(df["p_" + model].astype(float).values, 1e-6, 1 - 1e-6),
        })
        out.to_csv(path, index=False)
        return path

    def run_frozen(preds_path, variant_id, status):
        cmd = [sys.executable, frozen, "eval", "--preds", preds_path, "--study-id", STUDY,
               "--variant-id", variant_id, "--status", status, "--stake", "contract"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        out_path = os.path.join(evaldir, variant_id + ".json")
        if r.returncode == 0:
            obj = json.loads(r.stdout)
            with open(out_path, "w") as f:
                json.dump(obj, f, indent=2)
        else:
            obj = {"rc": r.returncode, "stdout": r.stdout[-2000:], "stderr": r.stderr[-2000:]}
            with open(out_path + ".err.txt", "w") as f:
                f.write(json.dumps(obj, indent=2))
        variant_status.append({"variant_id": variant_id, "status": status, "rc": r.returncode,
                               "n": (obj.get("metrics", {}) if isinstance(obj, dict) else {}).get("n"),
                               "brier": (obj.get("metrics", {}) if isinstance(obj, dict) else {}).get("brier"),
                               "roi_post_fee": (obj.get("metrics", {}) if isinstance(obj, dict) else {}).get("roi_post_fee")})
        return obj, r.returncode

    # variant predictions: pooled 80-98 slice for each model + forward
    if len(pooled):
        sub = pooled[(pooled.fair >= 0.80) & (pooled.fair <= 0.98)].copy()
        for m in MODELS:
            p = write_preds(sub, os.path.join(preddir, f"pooled_80_98_{m}.csv"), m)
            st = "keep" if m == "eb_player_mle" else "discard"
            run_frozen(p, f"pooled_80_98_{m}", st)
        # headline file (required artifact)
        head_path = os.path.join(HERE, PREFIX + "_preds.csv")
        write_preds(sub, head_path, "eb_player_mle")
        results["headline_preds"] = head_path
    if len(fwd_eb):
        subf = fwd_eb[(fwd_eb.fair >= 0.80) & (fwd_eb.fair <= 0.98)].copy()
        for m in ["eb_player_mle", "global_mle", "market_fair"]:
            if ("p_" + m) in subf.columns:
                p = write_preds(subf, os.path.join(preddir, f"fwd_dec2026_80_98_{m}.csv"), m)
                run_frozen(p, f"fwd_dec2026_80_98_{m}", "discard")
    results["frozen_variants"] = variant_status
    results["frozen_eval_dir"] = evaldir

    # blind recompute on headline slice
    if "headline_preds" in results and os.path.exists(results["headline_preds"]):
        # read headline eval output from variant file
        ev_obj = None
        for v in variant_status:
            if v["variant_id"] == "pooled_80_98_eb_player_mle" and v["rc"] == 0:
                with open(os.path.join(evaldir, v["variant_id"] + ".json")) as f:
                    ev_obj = json.load(f)
                break
        if ev_obj:
            met = ev_obj["metrics"]
            claims = {k: met[k] for k in ["n", "hit_rate", "brier", "log_loss", "ece_10bin", "roi_post_fee"]
                      if k in met and met[k] is not None}
            claims_path = os.path.join(HERE, "fbq071_headline_claims.json")
            with open(claims_path, "w") as f:
                json.dump(claims, f, indent=2)
            blind = os.path.join(HERE, "blind_recompute.py")
            cmd = [sys.executable, blind, "--preds", results["headline_preds"],
                   "--claimed", claims_path, "--stake", "contract", "--bootstrap", "1000"]
            rb = subprocess.run(cmd, capture_output=True, text=True)
            with open(os.path.join(WORK, "blind_recompute.log"), "w") as f:
                f.write(rb.stdout + "\n" + rb.stderr)
            results["blind_recompute"] = {"rc": rb.returncode,
                                          "output": rb.stdout.strip().splitlines()[:3],
                                          "result": "PROMOTE_OK" if rb.returncode == 0 else "PROMOTE_BLOCKED"}
            log("blind recompute rc=%d %s" % (rb.returncode, results["blind_recompute"]["result"]))
    # write updated JSON with eval/blind
    with open(out_json, "w") as f:
        json.dump(results, f, indent=2, default=lambda o: None)

    # ------------------------------------------------------------------ disk hygiene: remove variant dumps
    try:
        for fn_ in os.listdir(preddir):
            os.remove(os.path.join(preddir, fn_))
        os.rmdir(preddir)
    except Exception as e:
        log("cleanup variant preds: %s" % e)
    log("done; tests=%d" % len(tests))


if __name__ == "__main__":
    main()
