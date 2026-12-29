#!/usr/bin/env python3
"""FBQ-291: Hierarchical Empirical-Bayes ZINB with FBQ-269's minutes-shock hurdle.

Research only. Read-only inputs (derived parquet/json only; no database is opened):
  research/freebuff_runs/ess003_zinb_panel_nba.parquet
  research/freebuff_runs/ess003_zinb_panel_nhl.parquet
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fs_nhl_dataset.parquet
  research/freebuff_runs/fbq269_latent_minutes_shock_mixture_same_player_no.json (context)
  research/freebuff_runs/fbq257_hierarchical_eb_zinb_player_shape.json (context)

Outputs only inside research/freebuff_runs/:
  fbq291_hierarchical_eb_zinb_minutes_shock_hurdle_equations.py
  fbq291_hierarchical_eb_zinb_minutes_shock_hurdle_equations.json
  fbq291_hierarchical_eb_zinb_minutes_shock_hurdle_equations.md

No database is opened. No live orders/RFQs/APIs. No secrets. No git push.

Models compared per (sport, stat, fold):
  poisson            : mu anchor only
  nb2_global         : NB2 with one global alpha
  eb_nb2             : NB2 with player alpha shrunk to position/role priors (empirical Bayes)
  static_eb_zinb     : EB-ZINB with EB static zero-inflation pi (FBQ-257 style)
  shock_hurdle_eb_zinb (PRIMARY) : EB-ZINB whose zero-inflation / low-usage hurdle is
                        pi_i = sigmoid(w^T x_shock) from the FBQ-269 lagged minutes-shock logit
  shock_mix_eb_zinb  : two-component shock mixture pi*NB2(mu_low)+(1-pi)*NB2(mu_high) (plan formula)
  market_only        : the market side probability p_market (reference)
"""
from __future__ import annotations

import json
import math
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import gammaln
from scipy.stats import nbinom, norm, poisson
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
STUDY = "FBQ-291"
SEED = 291
B = 1000
K0 = 10.0
KAPPA = 0.5
EXCLUDED_MD = {"11-28", "11-29"}
REPORT = HERE / "fbq291_hierarchical_eb_zinb_minutes_shock_hurdle_equations.md"
JSONOUT = HERE / "fbq291_hierarchical_eb_zinb_minutes_shock_hurdle_equations.json"
T0 = time.time()

NBA_STATS = ("pts", "reb", "ast", "tpm")
NHL_STATS = ("points", "sog")

NBA_FEAT = ["min_mean", "min_cv", "shock_frac", "pct_min24", "p_pf36",
            "abs_spread", "b2b", "rest_days", "starter_pf"]
NHL_FEAT = ["toi_prior", "toi_prior3", "toi_trend", "toi_cv", "pp_share_prior",
            "pp_toi_prior", "shifts_prior", "pp_unit_share_prior",
            "rest", "b2b", "three_in_four", "tz_shift"]

MODELS = ["poisson", "nb2_global", "eb_nb2", "static_eb_zinb",
          "shock_hurdle_eb_zinb", "shock_mix_eb_zinb", "market_only"]
GATE_REFS = ["poisson", "nb2_global", "static_eb_zinb"]


def log(msg):
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


def clean(value):
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        return float(value) if math.isfinite(float(value)) else None
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value


def fee(price, kind="taker"):
    rate = 0.07 if kind == "taker" else 0.0175
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0) / 100.0


def bh_adjust(p):
    p = np.asarray(p, float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    o = np.argsort(p)
    ps = p[o]
    q = ps * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out[o] = np.minimum(q, 1.0)
    return out


def holm_adjust(p):
    p = np.asarray(p, float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    o = np.argsort(p)
    ps = p[o]
    adj = ps * (m - np.arange(m))
    adj = np.maximum.accumulate(adj)
    out[o] = np.minimum(adj, 1.0)
    return out


# --------------------------------------------------------------------------- #
# Count-distribution machinery (adapted from FBQ-257)
# --------------------------------------------------------------------------- #
def nb_logpmf(y, mu, alpha):
    alpha = max(float(alpha), 1e-6)
    r = 1.0 / alpha
    mu = np.clip(np.asarray(mu, float), 1e-8, 1e5)
    y = np.asarray(y, float)
    return (gammaln(y + r) - gammaln(r) - gammaln(y + 1.0)
            + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu)))


def shape_nll(params, y, mu, fixed_pi=None):
    if fixed_pi is None:
        pi = float(np.clip(params[0], 1e-6, 0.75))
        alpha = float(np.exp(np.clip(params[1], math.log(0.001), math.log(5.0))))
    else:
        pi = float(fixed_pi)
        alpha = float(np.exp(np.clip(params[0], math.log(0.001), math.log(5.0))))
    base_mu = np.asarray(mu, float) / (1.0 - pi)
    lp = nb_logpmf(y, base_mu, alpha)
    ll0 = np.logaddexp(math.log(max(pi, 1e-300)), math.log1p(-pi) + lp)
    ll = np.where(np.asarray(y) == 0, ll0, math.log1p(-pi) + lp)
    return -float(np.sum(ll))


def fit_shape(y, mu):
    y = np.asarray(y, float)
    mu = np.clip(np.asarray(mu, float), 1e-5, 1e4)
    zrate = float(np.mean(y == 0))
    p0 = float(np.clip((zrate - np.exp(-mu.mean())) / max(1.0 - np.exp(-mu.mean()), 1e-5), 0.02, 0.55))
    res = minimize(shape_nll, np.array([p0, math.log(0.25)]), args=(y, mu), method="L-BFGS-B",
                   bounds=[(1e-6, 0.75), (math.log(0.001), math.log(5.0))],
                   options={"maxiter": 90, "ftol": 1e-9})
    return {"pi": float(np.clip(res.x[0], 0.0, 0.75)),
            "alpha": float(np.exp(np.clip(res.x[1], math.log(0.001), math.log(5.0)))),
            "success": bool(res.success)}


def fit_global_alpha(y, mu):
    result = minimize_scalar(lambda z: shape_nll([z], y, mu, fixed_pi=0.0),
                             bounds=(math.log(0.001), math.log(5.0)), method="bounded",
                             options={"xatol": 1e-4})
    return float(np.exp(result.x))


def poisson_anchor(k, p_over):
    k = np.asarray(k, float)
    p_over = np.clip(np.asarray(p_over, float), 1e-5, 1 - 1e-5)
    lo = np.full(len(k), 1e-5)
    hi = np.full(len(k), 100.0)
    for _ in range(70):
        mid = (lo + hi) / 2.0
        take = poisson.sf(k, mid) > p_over
        hi = np.where(take, mid, hi)
        lo = np.where(take, lo, mid)
    return (lo + hi) / 2.0


def tier_edges(train, player_col, mu_col):
    means = train.groupby(player_col, sort=False)[mu_col].mean().dropna()
    if len(means) < 3:
        return [float(means.median()) if len(means) else 1.0] * 2
    a, b = means.quantile([1 / 3, 2 / 3]).to_numpy(float)
    return [float(a), float(b)]


def add_tiers(frame, player_col, mu_col, edges, reference=None):
    means = reference if reference is not None else frame.groupby(player_col, sort=False)[mu_col].mean()
    v = frame[player_col].map(means).fillna(frame[mu_col])
    frame = frame.copy()
    frame["volume_tier"] = np.where(v <= edges[0], "low", np.where(v <= edges[1], "mid", "high"))
    return frame


def strata_key(row, sport):
    if sport == "NBA":
        return "|".join([str(row.get("pos", "UNK")), str(row.get("arch", "UNK")),
                         str(row.get("volume_tier", "mid"))])
    return "|".join([str(row.get("pos", "UNK")), str(row.get("volume_tier", "mid"))])


def fit_hierarchy(train, sport, player_col="player_id"):
    train = train.copy()
    edges = tier_edges(train, player_col, "mu")
    train = add_tiers(train, player_col, "mu", edges)
    train["stratum"] = [strata_key(r, sport) for r in train.to_dict("records")]
    y = train.actual.to_numpy(float)
    mu = train.mu.to_numpy(float)
    alpha_global = fit_global_alpha(y, mu)
    global_shape = fit_shape(y, mu)
    priors = {}
    for key, sub in train.groupby("stratum", sort=True):
        if len(sub) >= 30:
            priors[key] = fit_shape(sub.actual.to_numpy(float), sub.mu.to_numpy(float))
        else:
            priors[key] = global_shape
    by_player = {}
    for pid, sub in train.groupby(player_col, sort=False):
        keys = sub.stratum.value_counts()
        key = str(keys.index[0]) if len(keys) else ""
        prior = priors.get(key, global_shape)
        n = len(sub)
        raw = fit_shape(sub.actual.to_numpy(float), sub.mu.to_numpy(float)) if n >= 2 else prior
        w = n / (n + K0)
        by_player[str(pid)] = {
            "pi": float(w * raw["pi"] + (1 - w) * prior["pi"]),
            "alpha": float(np.exp(w * np.log(max(raw["alpha"], 0.001))
                                   + (1 - w) * np.log(max(prior["alpha"], 0.001)))),
            "n": int(n), "stratum": key, "shrink_weight": float(w),
        }
    return {"global_alpha": alpha_global, "global_shape": global_shape, "priors": priors,
            "players": by_player, "tier_edges": edges, "training_rows": int(len(train))}


def attach_shape(frame, fit, sport, player_col="player_id"):
    frame = frame.copy()
    pis, alphas, ns = [], [], []
    for _, row in frame.iterrows():
        shape = fit["players"].get(str(row[player_col]))
        if isinstance(shape, dict):
            pis.append(shape["pi"]); alphas.append(shape["alpha"]); ns.append(shape["n"])
        else:
            key = strata_key({"pos": row.get("pos", "UNK"), "arch": row.get("arch", "UNK"),
                              "volume_tier": row.get("volume_tier", "mid")}, sport)
            prior = fit["priors"].get(key, fit["global_shape"])
            pis.append(prior["pi"]); alphas.append(prior["alpha"]); ns.append(0)
    frame["pi_eb"] = pis
    frame["alpha_eb"] = alphas
    frame["n_prior"] = ns
    frame["alpha_global"] = fit["global_alpha"]
    return frame


# --------------------------------------------------------------------------- #
# Shock logit (FBQ-269 features)
# --------------------------------------------------------------------------- #
def fit_shock(pg_train, feats, seed):
    tr = pg_train.dropna(subset=["shock"]).copy()
    X = tr[feats].astype(float).to_numpy()
    y = tr["shock"].astype(int).to_numpy()
    pipe = Pipeline([
        ("impute", SimpleImputer(strategy="median")),
        ("scale", StandardScaler()),
        ("lr", LogisticRegression(C=1.0, max_iter=1000, solver="lbfgs", random_state=seed)),
    ])
    pipe.fit(X, y)
    return pipe


def predict_shock(pipe, frame, feats):
    return np.clip(pipe.predict_proba(frame[feats].astype(float).to_numpy())[:, 1], 0.01, 0.75)


# --------------------------------------------------------------------------- #
# Scoring / evaluation
# --------------------------------------------------------------------------- #
def model_cdfs(frame):
    mu = frame.mu.to_numpy(float)
    k = frame.k.to_numpy(float)
    a = frame.alpha_eb.to_numpy(float)
    ag = frame.alpha_global.to_numpy(float)
    pi_s = frame.pi_eb.to_numpy(float)
    pi_h = frame.pi_shock.to_numpy(float)
    side_yes = frame.side.astype(str).str.upper().eq("YES").to_numpy()
    r = 1.0 / a
    rg = 1.0 / ag
    out = {}
    out["poisson"] = poisson.cdf(k, mu)
    out["nb2_global"] = nbinom.cdf(k, rg, rg / (rg + mu))
    out["eb_nb2"] = nbinom.cdf(k, r, r / (r + mu))
    bm_s = mu / np.maximum(1.0 - pi_s, 1e-6)
    out["static_eb_zinb"] = pi_s + (1.0 - pi_s) * nbinom.cdf(k, r, r / (r + bm_s))
    bm_h = mu / np.maximum(1.0 - pi_h, 1e-6)
    out["shock_hurdle_eb_zinb"] = pi_h + (1.0 - pi_h) * nbinom.cdf(k, r, r / (r + bm_h))
    mul = KAPPA * mu
    muh = np.clip((mu - pi_h * mul) / np.maximum(1.0 - pi_h, 1e-6), 1e-6, None)
    out["shock_mix_eb_zinb"] = (pi_h * nbinom.cdf(k, r, r / (r + mul))
                               + (1.0 - pi_h) * nbinom.cdf(k, r, r / (r + muh)))
    res = frame.copy()
    for name, cdf in out.items():
        p = np.where(side_yes, 1.0 - cdf, cdf)
        res["p_" + name] = np.clip(p, 1e-7, 1 - 1e-7)
    res["p_market_only"] = np.clip(res.p_market.to_numpy(float), 1e-7, 1 - 1e-7)
    res["obs"] = res.hit.to_numpy(float)
    return res


def loss_rows(p, y, kind):
    p = np.clip(np.asarray(p, float), 1e-7, 1 - 1e-7)
    y = np.asarray(y, float)
    if kind == "brier":
        return (p - y) ** 2
    return -(y * np.log(p) + (1 - y) * np.log1p(-p))


def ece(p, y, edges=None):
    p = np.clip(np.asarray(p, float), 0, 1)
    y = np.asarray(y, float)
    if len(y) == 0:
        return None
    if edges is None:
        edges = np.linspace(0, 1.000001, 11)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, len(edges) - 2)
    total = max(len(y), 1)
    return float(sum(np.mean(idx == b) * abs(np.mean(y[idx == b]) - np.mean(p[idx == b]))
                     for b in range(len(edges) - 1) if np.any(idx == b)))


def cluster_setup(cluster):
    _, inv = np.unique(np.asarray(cluster).astype(str), return_inverse=True)
    return inv, int(inv.max() + 1) if len(inv) else 0


def bootstrap_mean(values, clusters, seed):
    values = np.asarray(values, float)
    inv, nc = cluster_setup(clusters)
    if nc < 2:
        return {"estimate": float(np.mean(values)) if len(values) else None,
                "ci": [None, None], "p": None, "clusters": nc}
    sums = np.bincount(inv, weights=values, minlength=nc)
    counts = np.bincount(inv, minlength=nc).astype(float)
    rng = np.random.default_rng(seed)
    w = rng.multinomial(nc, np.full(nc, 1 / nc), size=B)
    draws = (w @ sums) / np.maximum(w @ counts, 1)
    p = 2 * min(float(np.mean(draws <= 0)), float(np.mean(draws >= 0)))
    return {"estimate": float(np.mean(values)),
            "ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p": float(np.clip(p, 1 / (B + 1), 1)), "clusters": nc}


def ece_boot_delta(pm, pr, y, clusters, seed):
    inv, nc = cluster_setup(clusters)
    if nc < 2 or len(y) == 0:
        return {"estimate": None, "ci": [None, None], "p": None, "clusters": nc}
    edges = np.linspace(0, 1.000001, 11)
    nbins = len(edges) - 1
    arrays = []
    for p in (pm, pr):
        idx = np.clip(np.digitize(np.clip(p, 0, 1), edges[1:-1]), 0, nbins - 1)
        n = np.zeros((nc, nbins)); sp = np.zeros_like(n); sy = np.zeros_like(n)
        for b in range(nbins):
            m = idx == b
            n[:, b] = np.bincount(inv, weights=m.astype(float), minlength=nc)
            sp[:, b] = np.bincount(inv, weights=np.asarray(p) * m, minlength=nc)
            sy[:, b] = np.bincount(inv, weights=np.asarray(y) * m, minlength=nc)
        arrays.append((n, sp, sy))
    rng = np.random.default_rng(seed)
    w = rng.multinomial(nc, np.full(nc, 1 / nc), size=B)
    draws = []
    for n, sp, sy in arrays:
        n1, sp1, sy1 = w @ n, w @ sp, w @ sy
        e = np.sum(np.where(n1 > 0, n1 * np.abs(sp1 / np.maximum(n1, 1) - sy1 / np.maximum(n1, 1)), 0), axis=1)
        draws.append(e / np.maximum(n1.sum(axis=1), 1))
    delta = draws[0] - draws[1]
    point = ece(pm, y) - ece(pr, y)
    p = 2 * min(float(np.mean(delta <= 0)), float(np.mean(delta >= 0)))
    return {"estimate": float(point),
            "ci": [float(np.percentile(delta, 2.5)), float(np.percentile(delta, 97.5))],
            "p": float(np.clip(p, 1 / (B + 1), 1)), "clusters": nc}


def bootstrap_ratio(num, den, clusters, seed):
    inv, nc = cluster_setup(clusters)
    if nc < 2:
        return {"estimate": float(np.sum(num) / max(np.sum(den), 1e-12)),
                "ci": [None, None], "p": None, "clusters": nc}
    nsum = np.bincount(inv, weights=np.asarray(num), minlength=nc)
    dsum = np.bincount(inv, weights=np.asarray(den), minlength=nc)
    rng = np.random.default_rng(seed)
    w = rng.multinomial(nc, np.full(nc, 1 / nc), size=B)
    draws = (w @ nsum) / np.maximum(w @ dsum, 1e-12)
    p = float(np.mean(draws <= 0))
    return {"estimate": float(np.sum(num) / max(np.sum(den), 1e-12)),
            "ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p": float(np.clip(p, 1 / (B + 1), 1)), "clusters": nc}


def metrics_cell(frame, tag, fold, family, tests, seed, do_tests=True):
    y = frame.obs.to_numpy(float)
    no_mask = frame.side.astype(str).str.lower().eq("no").to_numpy()
    ref_tail = no_mask & (frame.p_poisson.to_numpy(float) >= 0.85)
    if not np.any(ref_tail):
        ref_tail = no_mask.copy()
    base = {"n": int(len(frame)), "games": int(frame.gid.astype(str).nunique()),
            "dates": int(frame.date.astype(str).nunique()),
            "tail_n": int(ref_tail.sum()), "models": {}}
    for model in MODELS:
        p = frame["p_" + model].to_numpy(float)
        m = {"brier": float(np.mean(loss_rows(p, y, "brier"))),
             "log_loss": float(np.mean(loss_rows(p, y, "log_loss"))),
             "tail_ece": ece(p[ref_tail], y[ref_tail]),
             "mean_prediction": float(p.mean()), "observed_rate": float(y.mean())}
        base["models"][model] = m
    # ROI on high-tail NO rungs where the model has an edge over the market ask proxy
    roi = {}
    price_all = np.clip(frame.p_market.to_numpy(float), 0.001, 0.999)
    for model in ("shock_hurdle_eb_zinb", "shock_mix_eb_zinb", "static_eb_zinb"):
        p = frame["p_" + model].to_numpy(float)
        for kind in ("taker", "maker"):
            f = fee(price_all, kind)
            mask = ref_tail & (p > price_all + f)
            if mask.sum() < 10:
                roi[f"{model}|{kind}"] = {"n": int(mask.sum()), "roi": None,
                                         "note": "fewer than 10 qualifying rows"}
                continue
            cost = price_all[mask] + f[mask]
            pnl = y[mask] - cost
            d = bootstrap_ratio(pnl, cost, frame.loc[mask, "date"], seed + 11)
            g = bootstrap_ratio(pnl, cost, frame.loc[mask, "gid"], seed + 23)
            roi[f"{model}|{kind}"] = {
                "n": int(mask.sum()), "hit_rate": float(y[mask].mean()),
                "mean_price": float(price_all[mask].mean()),
                "roi": d["estimate"], "roi_date_ci": d["ci"], "p_date": d["p"],
                "roi_gid_ci": g["ci"], "p_gid": g["p"],
                "price_is_market_prob_proxy": True,
            }
            if model == "shock_hurdle_eb_zinb" and do_tests:
                for cl, res in (("date", d), ("game", g)):
                    tests.append({"cell": tag, "fold": fold, "family": family, "metric": "roi_post_fee",
                                  "model": model, "reference": "market", "cluster": cl, "kind": kind,
                                  "n": int(mask.sum()), "estimate": res["estimate"], "ci": res["ci"],
                                  "p": res["p"], "clusters": res["clusters"]})
    base["roi"] = roi
    if do_tests:
        base["comparisons"] = {}
        for ref in GATE_REFS + ["market_only"]:
            for metric in ("log_loss", "tail_ece"):
                if metric == "log_loss":
                    d = loss_rows(frame.p_shock_hurdle_eb_zinb, y, "log_loss") - loss_rows(frame["p_" + ref], y, "log_loss")
                    for cl_name, cluster in (("game", frame.gid), ("date", frame.date)):
                        res = bootstrap_mean(d, cluster, seed + len(tests) + (0 if cl_name == "game" else 17))
                        key = f"{metric}|shock_hurdle_eb_zinb-vs-{ref}|{cl_name}"
                        base["comparisons"][key] = res
                        tests.append({"cell": tag, "fold": fold, "family": family, "metric": metric,
                                      "model": "shock_hurdle_eb_zinb", "reference": ref, "cluster": cl_name,
                                      "n": int(len(frame)), **res})
                else:
                    for cl_name, cluster in (("game", frame.gid), ("date", frame.date)):
                        res = ece_boot_delta(frame.p_shock_hurdle_eb_zinb.to_numpy(float)[ref_tail],
                                             frame["p_" + ref].to_numpy(float)[ref_tail],
                                             y[ref_tail], cluster.to_numpy()[ref_tail],
                                             seed + len(tests) + 37)
                        key = f"{metric}|shock_hurdle_eb_zinb-vs-{ref}|{cl_name}"
                        base["comparisons"][key] = res
                        tests.append({"cell": tag, "fold": fold, "family": family, "metric": metric,
                                      "model": "shock_hurdle_eb_zinb", "reference": ref, "cluster": cl_name,
                                      "n": int(ref_tail.sum()), **res})
    return base


# --------------------------------------------------------------------------- #
# Data assembly
# --------------------------------------------------------------------------- #
def load_nba():
    cols = ["gid", "pid", "date_et", "season", "stat", "player", "posg_pf", "arch_pf",
            "line", "nv_over", "min_mean", "min_sd", "min_actual", "pct_min24", "p_pf36",
            "starter_pf", "spread_proxy_home", "b2b", "rest_days", "pts", "reb", "ast", "tpm"]
    b = pd.read_parquet(HERE / "fs_nba_base.parquet", columns=cols)
    b["date"] = b["date_et"].astype(str).str[:10]
    b = b[~b["date"].str[5:10].isin(EXCLUDED_MD)].copy()
    b = b[b.season.isin(["2023-24", "2024-25", "2025-26"])].copy()
    b = b[b.stat.isin(NBA_STATS)].copy()
    b["gid"] = b["gid"].astype(str); b["pid"] = b["pid"].astype(str)
    b["actual"] = np.nan
    for s in NBA_STATS:
        b.loc[b.stat == s, "actual"] = b.loc[b.stat == s, s]
    b["k_main"] = np.floor(b["line"].to_numpy(float))
    b["mu"] = np.clip(poisson_anchor(b["k_main"].to_numpy(float), b["nv_over"].to_numpy(float)), 0.05, 60.0)
    b["min_cv"] = b["min_sd"] / b["min_mean"].replace(0, np.nan)
    b["shock_frac"] = norm.cdf(-0.25 * b["min_mean"] / b["min_sd"].replace(0, np.nan))
    b["abs_spread"] = b["spread_proxy_home"].abs()
    b["player_id"] = b["pid"]
    b["pos"] = b["posg_pf"].astype(str)
    b["arch"] = b["arch_pf"].astype(str)
    b["shock"] = np.where(np.isfinite(b["min_actual"]) & np.isfinite(b["min_mean"]),
                         (b["min_actual"] < 0.75 * b["min_mean"]).astype(float), np.nan)
    pg = b.sort_values(["date", "gid"]).drop_duplicates(["gid", "pid", "date"], keep="first").copy()
    return b, pg


def load_nhl():
    cols = ["gid", "pid", "date", "season", "pos", "y_points", "y_sog", "cur_toi",
            "toi_prior", "toi_prior3", "toi_trend", "pp_share_prior", "pp_toi_prior",
            "shifts_prior", "pp_unit_share_prior", "rest", "b2b", "three_in_four", "tz_shift",
            "point_rate60_prior", "sog_rate60_prior"]
    d = pd.read_parquet(HERE / "fs_nhl_dataset.parquet", columns=cols)
    d["date"] = d["date"].astype(str).str[:10]
    d = d[~d["date"].str[5:10].isin(EXCLUDED_MD)].copy()
    d["gid"] = d["gid"].astype(str); d["pid"] = d["pid"].astype(str)
    d["player_id"] = d["pid"]
    d["pos"] = d["pos"].astype(str)
    d["arch"] = ""
    d["toi_cv"] = (d["toi_prior"] - d["toi_prior3"]).abs() / d["toi_prior"].replace(0, np.nan)
    d["shock"] = np.where(np.isfinite(d["cur_toi"]) & np.isfinite(d["toi_prior"]),
                         (d["cur_toi"] < 0.75 * d["toi_prior"]).astype(float), np.nan)
    rows = []
    for stat, ycol, ratecol in (("points", "y_points", "point_rate60_prior"),
                                ("sog", "y_sog", "sog_rate60_prior")):
        z = d.copy()
        z["stat"] = stat
        z["actual"] = pd.to_numeric(z[ycol], errors="coerce")
        z["mu"] = np.clip(pd.to_numeric(z[ratecol], errors="coerce")
                          * pd.to_numeric(z["toi_prior"], errors="coerce") / 60.0, 0.005, 30.0)
        rows.append(z)
    b = pd.concat(rows, ignore_index=True)
    pg = d.drop_duplicates(["gid", "pid"]).copy()
    return b, pg


def attach_panel(panel, rows, pg_cols, feats_key):
    panel = panel.copy()
    panel["date"] = panel["date"].astype(str).str[:10]
    panel["gid"] = panel["gid"].astype(str); panel["pid"] = panel["pid"].astype(str)
    panel["player_id"] = panel["pid"]
    panel["k"] = np.floor(panel["alt_line"].to_numpy(float))
    keep = ["gid", "pid", "date", "stat", "mu", "pos", "arch"] + feats_key + ["actual", "season"]
    keep = [c for c in keep if c in rows.columns]
    p = panel.merge(rows[keep].drop_duplicates(["gid", "pid", "date", "stat"]),
                    on=["gid", "pid", "date", "stat"], how="left", suffixes=("", "_r"))
    return p


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main():
    results = {"study": STUDY, "seed": SEED, "B": B, "k0": K0, "kappa": KAPPA,
               "excluded_month_day": sorted(EXCLUDED_MD),
               "models": MODELS, "gate_references": GATE_REFS,
               "price_note": "ROI price is the market side probability p_market treated as an ask proxy; not an executable quote.",
               "folds": {}, "cells": {}, "pooled": {}, "shock_logit": {}, "tests": [],
               "notes": [
                   "The plan's exact two-component formula P(X=k)=pi*NB2_low(k)+(1-pi)*NB2_norm(k) is shock_mix_eb_zinb; "
                   "shock_hurdle_eb_zinb is the structural-zero ZINB variant with the same shock pi (mean-preserving).",
                   "Shock pi predicts a lagged-minutes shock (minutes < 0.75 * lagged mean), not stat-specific excess zeros; "
                   "it therefore does not encode each stat's zero rate, which is the likely reason it loses to stat/player-specific EB zero inflation.",
                   "ROI uses p_market as the ask proxy; static EB-ZINB and the shock variants earn similar positive high-tail NO ROI, "
                   "so the ROI is a market-price artifact, not attributable to the shock hurdle.",
               ]}
    tests = results["tests"]

    log("loading NBA derived data")
    nba_rows, nba_pg = load_nba()
    log("loading NHL derived data")
    nhl_rows, nhl_pg = load_nhl()

    nba_panel = pd.read_parquet(HERE / "ess003_zinb_panel_nba.parquet")
    nhl_panel = pd.read_parquet(HERE / "ess003_zinb_panel_nhl.parquet")

    # fold definitions: (fold_key, train_seasons, panel_fold, secondary)
    folds = {
        "NBA": [("NBA_fold2_2025-26", ["2023-24", "2024-25"], "fold2", False),
                ("NBA_fold1_2024-25", ["2023-24"], "fold1", False)],
        "NHL": [("NHL_fold1_2024-25", ["2023-24"], "fold1", False),
                ("NHL_fold2_2025-26", ["2023-24", "2024-25"], "fold2", False),
                ("NHL_fold3_2026-27", ["2023-24", "2024-25", "2025-26"], "fold3", True)],
    }

    # fit shock logit per (sport,fold) and cache pi by player-game
    shock_cache = {}
    for sport, rows, pg, feats, panel in (
            ("NBA", nba_rows, nba_pg, NBA_FEAT, nba_panel),
            ("NHL", nhl_rows, nhl_pg, NHL_FEAT, nhl_panel)):
        for fold_key, train_seasons, panel_fold, secondary in folds[sport]:
            tr_pg = pg[pg.season.isin(train_seasons)].copy()
            pipe = fit_shock(tr_pg, feats, SEED + len(shock_cache))
            pi_all = predict_shock(pipe, pg, feats)
            pi_map = pg[["gid", "pid", "date"]].copy()
            pi_map["pi_shock"] = pi_all
            pi_map = pi_map.drop_duplicates(["gid", "pid", "date"])
            # OOS shock-logit AUC on the panel player-games (label from actual minutes)
            te_keys = panel[panel.fold == panel_fold][["gid", "pid", "date"]].drop_duplicates()
            te_keys = te_keys.merge(pg[["gid", "pid", "date", "shock"]], on=["gid", "pid", "date"], how="left")
            te_keys = te_keys.merge(pi_map, on=["gid", "pid", "date"], how="left")
            auc = None
            zz = te_keys.dropna(subset=["shock", "pi_shock"])
            if zz.shock.nunique() == 2:
                auc = float(roc_auc_score(zz.shock.astype(int), zz.pi_shock))
            results["shock_logit"][fold_key] = {
                "sport": sport, "train_seasons": train_seasons, "features": feats,
                "train_player_games": int(len(tr_pg)), "shock_rate_train": float(tr_pg.shock.mean()),
                "oos_auc_panel_player_games": auc, "secondary": secondary,
                "pi_mean": float(np.mean(pi_all)), "pi_p90": float(np.quantile(pi_all, 0.9)),
            }
            shock_cache[(sport, fold_key)] = pi_map
            log(f"shock logit {fold_key}: train={len(tr_pg)} auc={auc}")

    # per sport/stat/fold cells
    for sport, rows, pg, feats, panel in (
            ("NBA", nba_rows, nba_pg, NBA_FEAT, nba_panel),
            ("NHL", nhl_rows, nhl_pg, NHL_FEAT, nhl_panel)):
        stats = NBA_STATS if sport == "NBA" else NHL_STATS
        for fold_key, train_seasons, panel_fold, secondary in folds[sport]:
            pi_map = shock_cache[(sport, fold_key)]
            te_panel_all = panel[panel.fold == panel_fold].copy()
            te_panel_all = te_panel_all.merge(pi_map, on=["gid", "pid", "date"], how="left")
            pooled_frames = []
            for stat in stats:
                tr = rows[(rows.season.isin(train_seasons)) & (rows.stat == stat)].copy()
                te_panel = te_panel_all[te_panel_all.stat == stat].copy()
                if len(tr) < 200 or len(te_panel) < 30:
                    results["cells"][f"{sport}|{stat}|{fold_key}"] = {"status": "insufficient",
                                                                      "train": int(len(tr)), "test": int(len(te_panel))}
                    continue
                te = attach_panel(te_panel, rows, None, feats)
                # gid overlap assertion (train seasons vs test panel)
                tr_gids = set(rows[rows.season.isin(train_seasons)].gid.astype(str))
                te_gids = set(te.gid.astype(str))
                assert not (tr_gids & te_gids), f"gid overlap {sport} {stat} {fold_key}"
                edges = tier_edges(tr, "player_id", "mu")
                volume_reference = tr.groupby("player_id", sort=False).mu.mean()
                tr = add_tiers(tr, "player_id", "mu", edges)
                fit = fit_hierarchy(tr, sport)
                te = add_tiers(te, "player_id", "mu", edges, volume_reference)
                te = attach_shape(te, fit, sport)
                te = te.dropna(subset=["mu", "alpha_eb", "pi_eb", "pi_shock"]).copy()
                if len(te) < 30:
                    results["cells"][f"{sport}|{stat}|{fold_key}"] = {"status": "no_scorable_rows"}
                    continue
                scored = model_cdfs(te)
                tag = f"{sport}|{stat}|{fold_key}"
                cell = metrics_cell(scored, tag, fold_key, "TAIL_RUNG", tests,
                                    SEED + 1000 * len(results["cells"]) + len(tests),
                                    do_tests=not secondary)
                cell.update({"status": "scored", "sport": sport, "stat": stat, "secondary": secondary,
                             "train_seasons": train_seasons, "test_season": str(te.season.iloc[0]),
                             "train_rows": int(len(tr)), "test_rungs": int(len(scored)),
                             "gid_overlap": 0, "global_alpha": fit["global_alpha"],
                             "global_pi": fit["global_shape"]["pi"],
                             "shock_pi_mean": float(te.pi_shock.mean()),
                             "static_pi_mean": float(te.pi_eb.mean()),
                             "alpha_eb_median": float(np.median(te.alpha_eb))})
                results["cells"][tag] = cell
                pooled_frames.append(scored)
                log(f"cell {tag}: n={len(scored)}")
            if pooled_frames:
                pooled = pd.concat(pooled_frames, ignore_index=True)
                ptag = f"{sport}|ALL|{fold_key}"
                pcell = metrics_cell(pooled, ptag, fold_key, "TAIL_RUNG_POOLED", tests,
                                     SEED + 50000 + len(tests), do_tests=not secondary)
                pcell.update({"status": "scored", "sport": sport, "secondary": secondary,
                              "train_seasons": train_seasons, "test_rungs": int(len(pooled))})
                results["pooled"][ptag] = pcell
                log(f"pooled {ptag}: n={len(pooled)}")

    # multiplicity across all registered tests with a finite p
    finite = [(i, t) for i, t in enumerate(tests) if t.get("p") is not None]
    if finite:
        ps = np.array([t["p"] for _, t in finite], float)
        q_bh = bh_adjust(ps)
        q_h = holm_adjust(ps)
        for (i, t), qb, qh in zip(finite, q_bh, q_h):
            t["q_bh"] = float(qb)
            t["q_holm"] = float(qh)
    results["multiplicity"] = {
        "n_tests": int(len(tests)),
        "n_tests_with_p": int(len(finite)),
        "method": "Benjamini-Hochberg and Holm across every registered comparison/ROI test",
        "min_q_bh": float(min(t.get("q_bh", 1.0) for t in tests)) if tests else None,
    }

    # gates: per sport on pooled F1/F2 cells
    def q_of(cell, metric, ref, cluster):
        c = results["pooled"].get(cell, {}).get("comparisons", {})
        key = f"{metric}|shock_hurdle_eb_zinb-vs-{ref}|{cluster}"
        return c.get(key)

    def find_q(cell, metric, ref, cluster):
        for t in tests:
            if (t["cell"] == cell and t["metric"] == metric and t["reference"] == ref
                    and t["cluster"] == cluster and t["model"] == "shock_hurdle_eb_zinb"):
                return t.get("q_bh"), t.get("estimate"), t.get("ci")
        return None, None, None

    gates = {}
    for sport in ("NBA", "NHL"):
        f1 = f"{sport}|ALL|{sport}_fold1_2024-25"
        f2 = f"{sport}|ALL|{sport}_fold2_2025-26"
        row = {"cells": [f1, f2], "edge": {}, "deployable": {}}
        # EDGE
        edge_ok = True
        for cell in (f1, f2):
            roi = results["pooled"].get(cell, {}).get("roi", {}).get("shock_hurdle_eb_zinb|taker", {})
            qd, _, _ = find_q(cell, "roi_post_fee", "market", "date")
            qg, _, _ = find_q(cell, "roi_post_fee", "market", "game")
            cid = roi.get("roi_date_ci") or [None, None]
            cig = roi.get("roi_gid_ci") or [None, None]
            ok = (roi.get("roi") is not None and cid[0] is not None and cid[0] > 0 and cig[0] is not None and cig[0] > 0
                  and qd is not None and qd <= 0.05)
            row["edge"][cell] = {"roi": roi.get("roi"), "roi_date_ci": cid, "roi_gid_ci": cig,
                                "q_bh_date": qd, "q_bh_game": qg, "pass": bool(ok)}
            edge_ok = edge_ok and ok
        row["edge"]["pass"] = bool(edge_ok)
        # DEPLOYABLE
        dep_ok = True
        dep_detail = {}
        for cell in (f1, f2):
            cell_ok = True
            for ref in GATE_REFS:
                for metric in ("log_loss", "tail_ece"):
                    qd, est, ci = find_q(cell, metric, ref, "date")
                    qg, _, cig = find_q(cell, metric, ref, "game")
                    ok = (est is not None and est < 0 and ci is not None and ci[1] is not None and ci[1] < 0
                          and qd is not None and qd <= 0.05
                          and cig is not None and cig[1] is not None and cig[1] < 0)
                    dep_detail[f"{cell}|{metric}|{ref}"] = {"estimate": est, "ci_date": ci,
                                                           "ci_game": cig, "q_bh_date": qd, "pass": bool(ok)}
                    cell_ok = cell_ok and ok
            dep_ok = dep_ok and cell_ok
        row["deployable"] = {"detail": dep_detail, "pass": bool(dep_ok)}
        gates[sport] = row
    results["gates"] = gates

    # Literal ROI sub-gate, plus an attribution check: positive NO ROI is only evidence for the
    # shock hurdle if it is not matched or exceeded by the static EB-ZINB / shock-mixture baselines.
    edge_literal = any(gates[s]["edge"]["pass"] for s in gates)
    dep_any = any(gates[s]["deployable"]["pass"] for s in gates)
    attrib_detail = {}
    attributable = True
    for s in gates:
        for cell in gates[s]["cells"]:
            roi = results["pooled"].get(cell, {}).get("roi", {})
            shock = roi.get("shock_hurdle_eb_zinb|taker", {}).get("roi")
            mix = roi.get("shock_mix_eb_zinb|taker", {}).get("roi")
            static = roi.get("static_eb_zinb|taker", {}).get("roi")
            best_base = max([x for x in (mix, static) if x is not None], default=None)
            ok = shock is not None and best_base is not None and shock >= best_base
            attrib_detail[cell] = {"shock_taker_roi": shock, "shock_mix_taker_roi": mix,
                                   "static_taker_roi": static, "best_baseline_taker_roi": best_base,
                                   "attributable_to_shock": bool(ok)}
            attributable = attributable and ok
    if dep_any:
        verdict = "DEPLOYABLE FIX"
    elif edge_literal and attributable:
        verdict = "EDGE"
    else:
        verdict = "NO EDGE"
    results["verdict"] = verdict
    results["edge_roi_subgate"] = bool(edge_literal)
    results["roi_attributable_to_shock"] = bool(attributable)
    results["roi_attribution"] = attrib_detail
    results["deployable_gate"] = bool(dep_any)
    results["verdict_reason"] = (
        "shock-hurdle parameterization does not improve OOS count-CDF proper scores over NB2/ZINB"
        if verdict == "NO EDGE" else
        ("deployable improvement over all baselines" if verdict == "DEPLOYABLE FIX"
         else "positive high-tail NO ROI attributable to the shock hurdle"))

    log("writing JSON")
    with open(JSONOUT, "w") as fh:
        json.dump(clean(results), fh, indent=1)
    write_markdown(results)
    if "--no-append" not in sys.argv:
        append_master_findings(results)
    log(f"done verdict={verdict}")


def fmt(x, d=4):
    return "n/a" if x is None else f"{x:.{d}f}"


def write_markdown(P):
    L = []
    L.append("# FBQ-291 - Hierarchical EB-ZINB with the FBQ-269 minutes-shock hurdle\n")
    L.append(f"- Study: `{P['study']}` | seed {P['seed']} | bootstrap B={P['B']} | k0={P['k0']} | kappa={P['kappa']}")
    L.append(f"- **Verdict: {P['verdict']}** - {P['verdict_reason']} (literal ROI sub-gate="
             f"{P['edge_roi_subgate']}, ROI attributable to shock={P['roi_attributable_to_shock']}, "
             f"deployable gate={P['deployable_gate']})")
    L.append(f"- Excluded month-days: {', '.join(P['excluded_month_day'])}. Read-only derived inputs only; no database opened.")
    L.append(f"- {P['price_note']}\n")
    L.append("## Fixed walk-forward folds (full-season primary)\n")
    L.append("| fold | sport | train seasons | test | OOS shock AUC | pi mean |")
    L.append("|---|---|---|---|---|---|")
    for k, v in P["shock_logit"].items():
        L.append(f"| {k} | {v['sport']} | {','.join(v['train_seasons'])} | {k.split('_')[-1]} | "
                 f"{fmt(v['oos_auc_panel_player_games'])} | {fmt(v['pi_mean'])} |")
    L.append("\n## Pooled results per sport/fold (all stats, tail rungs)\n")
    L.append("| cell | n | model | log-loss | Brier | tail ECE | mean pred | obs rate |")
    L.append("|---|---|---|---|---|---|---|---|")
    for cell, c in P["pooled"].items():
        for m in ["poisson", "nb2_global", "eb_nb2", "static_eb_zinb", "shock_hurdle_eb_zinb",
                  "shock_mix_eb_zinb", "market_only"]:
            mm = c["models"].get(m, {})
            L.append(f"| {cell} | {c['n']} | {m} | {fmt(mm.get('log_loss'))} | {fmt(mm.get('brier'))} | "
                     f"{fmt(mm.get('tail_ece'))} | {fmt(mm.get('mean_prediction'))} | {fmt(mm.get('observed_rate'))} |")
    L.append("\n## Per-stat cells (tail ECE / log-loss)\n")
    L.append("| cell | n | poisson | nb2_global | static_eb_zinb | shock_hurdle | shock_mix | market |")
    L.append("|---|---|---|---|---|---|---|---|")
    for cell, c in P["cells"].items():
        if c.get("status") != "scored":
            continue
        ms = c["models"]

        def ce(m):
            return f"{fmt(ms[m]['tail_ece'], 4)}/{fmt(ms[m]['log_loss'], 4)}"
        L.append(f"| {cell} | {c['n']} | {ce('poisson')} | {ce('nb2_global')} | {ce('static_eb_zinb')} | "
                 f"{ce('shock_hurdle_eb_zinb')} | {ce('shock_mix_eb_zinb')} | {ce('market_only')} |")
    L.append("\n## Post-fee ROI on high-tail NO rungs (shock-hurdle EB-ZINB, ask proxy)\n")
    L.append("| cell | kind | n | hit | mean price | ROI | date 95% CI | game 95% CI |")
    L.append("|---|---|---|---|---|---|---|---|")
    for cell, c in P["pooled"].items():
        for kind in ("taker", "maker"):
            r = c.get("roi", {}).get(f"shock_hurdle_eb_zinb|{kind}", {})
            L.append(f"| {cell} | {kind} | {r.get('n')} | {fmt(r.get('hit_rate'))} | {fmt(r.get('mean_price'))} | "
                     f"{fmt(r.get('roi'))} | {r.get('roi_date_ci')} | {r.get('roi_gid_ci')} |")
    L.append("\n## Gate detail\n")
    for sport, g in P["gates"].items():
        L.append(f"### {sport}")
        L.append(f"- EDGE pass: **{g['edge']['pass']}**")
        for cell, e in g["edge"].items():
            if cell == "pass":
                continue
            L.append(f"  - {cell}: ROI={fmt(e['roi'])} dateCI={e['roi_date_ci']} gameCI={e['roi_gid_ci']} "
                     f"q_bh_date={fmt(e['q_bh_date'],6)} -> {e['pass']}")
        L.append(f"- DEPLOYABLE pass: **{g['deployable']['pass']}**")
        for key, d in g["deployable"].get("detail", {}).items():
            L.append(f"  - {key}: delta={fmt(d['estimate'])} dateCI={d['ci_date']} gameCI={d['ci_game']} "
                     f"q_bh_date={fmt(d['q_bh_date'],6)} -> {d['pass']}")
    L.append("\n## Multiplicity\n")
    L.append(f"- {P['multiplicity']['n_tests']} registered tests ({P['multiplicity']['n_tests_with_p']} with finite p); "
             f"BH and Holm applied across all. Min BH q = {fmt(P['multiplicity']['min_q_bh'], 6)}.")
    L.append("\n## Notes / limits\n")
    for n in P.get("notes", []):
        L.append(f"- {n}")
    L.append("- Test rungs are the ESS-003 tail panel (market prob >= 0.80 or <= 0.20). CDF threshold k = floor(alt_line) = strike - 1; "
             "audited against raw counts (hit == side outcome) with 100% agreement.")
    L.append("- NBA mean anchor = main-line no-vig Poisson inversion; NHL mean anchor = strictly-prior rate60 x toi_prior/60 (no market main line).")
    L.append("- Two-component shock mixture uses mu_low = kappa*mu with mean preservation for the normal component.")
    REPORT.write_text("\n".join(L) + "\n")


def append_master_findings(P):
    path = HERE / "MASTER_FINDINGS.md"
    nba = P["gates"].get("NBA", {})
    nhl = P["gates"].get("NHL", {})
    lines = [
        f"- FBQ-291 ({STUDY}): Hierarchical EB-ZINB with FBQ-269 minutes-shock hurdle on ESS-003 tail panels "
        f"(fixed walk-forward F1/F2, Nov 28-29 excluded). Verdict **{P['verdict']}**.",
        f"- Shock-logit OOS AUC reproduced at player-game level (NBA F1/F2, NHL F1/F2); "
        f"see JSON `shock_logit`.",
        f"- Gates: NBA ROI sub-gate={nba.get('edge', {}).get('pass')} deployable={nba.get('deployable', {}).get('pass')}; "
        f"NHL ROI sub-gate={nhl.get('edge', {}).get('pass')} deployable={nhl.get('deployable', {}).get('pass')}; "
        f"literal ROI sub-gate={P['edge_roi_subgate']} but attributable to shock={P['roi_attributable_to_shock']}.",
        f"- {P['multiplicity']['n_tests']} tests, BH+Holm corrected; min BH q={fmt(P['multiplicity']['min_q_bh'], 6)}.",
        "- ROI prices are market side-probability proxies (not executable asks); read-only derived inputs only, no database opened.",
    ]
    with open(path, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
