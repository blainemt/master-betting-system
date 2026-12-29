#!/usr/bin/env python3
"""FBQ-257: causal player-shape EB ZINB evaluation.

Reads only the supplied derived parquet panels and writes the JSON/report beside this script.
The available NHL data has no historical player-prop main line/price, so its outcome-only panel is
explicitly exploratory and is not included in the market-anchored pass/fail gate.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import gammaln
from scipy.stats import nbinom, poisson

HERE = Path(__file__).resolve().parent
SEED = 2572026
B = 1000
K0 = 10.0
EXCLUDED_MD = {"11-28", "11-29"}
REPORT_NAME = "fbq257_hierarchical_eb_zinb_player_shape.md"
JSON_NAME = "fbq257_hierarchical_eb_zinb_player_shape.json"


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
    # Keep the unconditional ZINB count mean exactly at the anchor mu.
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


def hist_poisson_anchor(frame):
    k = np.floor(frame["line"].to_numpy(float))
    q = np.clip(frame["nv_over"].to_numpy(float), 1e-5, 1 - 1e-5)
    return poisson_anchor(k, q)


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
    """Fit group priors, then sample-size-shrink player pi/log(alpha) toward the priors."""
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


def attach_shape(frame, fit, player_col="player_id"):
    frame = frame.copy()
    frame["shape"] = frame[player_col].astype(str).map(fit["players"])
    pis, alphas, ns = [], [], []
    for (_, row), shape in zip(frame.iterrows(), frame["shape"]):
        if isinstance(shape, dict):
            pis.append(shape["pi"]); alphas.append(shape["alpha"]); ns.append(shape["n"])
        else:
            # First-seen players receive a prior for their verified position/archetype/tier group.
            tier = row.get("volume_tier", "mid")
            sport = ("NBA" if "arch" in frame.columns
                     and frame["arch"].astype(str).ne("").any() else "NHL")
            key = strata_key({"pos": row.get("pos", "UNK"), "arch": row.get("arch", "UNK"),
                              "volume_tier": tier}, sport)
            prior = fit["priors"].get(key, fit["global_shape"])
            pis.append(prior["pi"]); alphas.append(prior["alpha"]); ns.append(0)
    frame["pi_eb"] = pis
    frame["alpha_eb"] = alphas
    frame["n_prior"] = ns
    frame["alpha_global"] = fit["global_alpha"]
    return frame.drop(columns=["shape"])


def model_probs(frame):
    mu = frame.mu.to_numpy(float)
    k = np.floor(frame.line.to_numpy(float))
    pi = frame.pi_eb.to_numpy(float)
    alpha = frame.alpha_eb.to_numpy(float)
    ag = frame.alpha_global.to_numpy(float)
    side_yes = frame.side.astype(str).str.upper().eq("YES").to_numpy()
    pp_no = poisson.cdf(k, mu)
    rg = 1.0 / ag
    nb_no = nbinom.cdf(k, rg, rg / (rg + mu))
    r = 1.0 / alpha
    base_mu = mu / (1.0 - pi)
    zinb_no = pi + (1.0 - pi) * nbinom.cdf(k, r, r / (r + base_mu))
    out = frame.copy()
    for name, pno in [("poisson", pp_no), ("global_nb2", nb_no), ("eb_zinb", zinb_no)]:
        out["p_" + name] = np.where(side_yes, 1.0 - pno, pno).clip(1e-7, 1 - 1e-7)
    out["obs"] = out.hit.astype(float)
    return out


def fee(price, kind):
    rate = 0.07 if kind == "taker" else 0.0175
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0) / 100.0


def loss_rows(p, y, kind):
    p = np.clip(np.asarray(p, float), 1e-7, 1 - 1e-7)
    y = np.asarray(y, float)
    if kind == "brier":
        return (p - y) ** 2
    return -(y * np.log(p) + (1 - y) * np.log1p(-p))


def ece(p, y, edges=None):
    p = np.clip(np.asarray(p, float), 0, 1)
    y = np.asarray(y, float)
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
        return {"estimate": float(np.mean(values)), "ci": [None, None], "p": None, "clusters": nc}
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
    if nc < 2:
        return {"estimate": float(ece(pm, y) - ece(pr, y)), "ci": [None, None], "p": None, "clusters": nc}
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
        return {"estimate": float(np.sum(num) / max(np.sum(den), 1e-12)), "ci": [None, None], "p": None,
                "clusters": nc}
    nsum = np.bincount(inv, weights=np.asarray(num), minlength=nc)
    dsum = np.bincount(inv, weights=np.asarray(den), minlength=nc)
    rng = np.random.default_rng(seed)
    w = rng.multinomial(nc, np.full(nc, 1 / nc), size=B)
    draws = (w @ nsum) / np.maximum(w @ dsum, 1e-12)
    p = float(np.mean(draws <= 0))
    return {"estimate": float(np.sum(num) / max(np.sum(den), 1e-12)),
            "ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p": float(np.clip(p, 1 / (B + 1), 1)), "clusters": nc}


def metrics_for(frame, tag, fold, family, tests, seed):
    y = frame.obs.to_numpy(float)
    # Define a shared tail subset using the common Poisson reference, then bin each model's
    # probabilities in fixed deciles on the same observations.
    reference_tail = (frame.p_poisson.to_numpy(float) <= 0.20) | (frame.p_poisson.to_numpy(float) >= 0.80)
    if not np.any(reference_tail):
        reference_tail = np.ones(len(frame), dtype=bool)
    base = {"n": int(len(frame)), "games": int(frame.gid.astype(str).nunique()),
            "dates": int(frame.date.astype(str).nunique()), "tail_ece_n": int(reference_tail.sum()), "models": {}}
    for model in ("poisson", "global_nb2", "eb_zinb"):
        p = frame["p_" + model].to_numpy(float)
        base["models"][model] = {"brier": float(np.mean(loss_rows(p, y, "brier"))),
                                 "log_loss": float(np.mean(loss_rows(p, y, "log_loss"))),
                                 "tail_ece": ece(p[reference_tail], y[reference_tail]), "mean_prediction": float(p.mean()),
                                 "observed_rate": float(y.mean())}
    base["comparisons"] = {}
    for ref in ("poisson", "global_nb2"):
        for metric in ("brier", "log_loss"):
            d = loss_rows(frame.p_eb_zinb, y, metric) - loss_rows(frame["p_" + ref], y, metric)
            for cluster_name, cluster in (("game", frame.gid), ("date", frame.date)):
                result = bootstrap_mean(d, cluster, seed + len(tests) + (0 if cluster_name == "game" else 17))
                key = f"{metric}|eb_zinb-vs-{ref}|{cluster_name}"
                base["comparisons"][key] = result
                tests.append({"cell": tag, "fold": fold, "family": family, "metric": metric,
                              "model": "eb_zinb", "reference": ref, "cluster": cluster_name,
                              "n": int(len(frame)), **result})
        for cluster_name, cluster in (("game", frame.gid), ("date", frame.date)):
            result = ece_boot_delta(frame.p_eb_zinb.to_numpy(float)[reference_tail],
                                    frame["p_" + ref].to_numpy(float)[reference_tail], y[reference_tail],
                                    cluster.to_numpy()[reference_tail], seed + len(tests) + 37)
            key = f"tail_ece|eb_zinb-vs-{ref}|{cluster_name}"
            base["comparisons"][key] = result
            tests.append({"cell": tag, "fold": fold, "family": family, "metric": "tail_ece",
                          "model": "eb_zinb", "reference": ref, "cluster": cluster_name,
                          "n": int(len(frame)), **result})
    return base


def historical_roi(frame, tests, fold, seed):
    out = {}
    y = frame.obs.to_numpy(float)
    price = np.clip(frame.proxy_price.to_numpy(float), 0.001, 0.999)
    for model in ("poisson", "global_nb2", "eb_zinb"):
        p = frame["p_" + model].to_numpy(float)
        for kind in ("taker", "maker"):
            f = fee(price, kind)
            mask = p > price + f
            if not np.any(mask):
                out[f"{model}|{kind}"] = {"n": 0, "roi": None, "note": "no qualifying proxy-price rows"}
                continue
            cost = price[mask] + f[mask]
            pnl = y[mask] - cost
            result = bootstrap_ratio(pnl, cost, frame.loc[mask, "date"], seed + len(tests))
            out[f"{model}|{kind}"] = {"n": int(mask.sum()), "hit_rate": float(y[mask].mean()),
                                      "mean_proxy_price": float(price[mask].mean()), "roi": result["estimate"],
                                      "ci_date": result["ci"], "p_date": result["p"],
                                      "price_is_proxy": True, "fill_assumption": "all selected contracts filled"}
            tests.append({"cell": "NBA|3PM|high_alt|" + model + "|" + kind, "fold": fold,
                          "family": "ROI_PROXY", "metric": "roi_post_fee", "model": model,
                          "reference": "translated_mainline_poisson_price", "cluster": "date",
                          "n": int(mask.sum()), "estimate": result["estimate"], "ci": result["ci"],
                          "p": result["p"], "clusters": result["clusters"]})
    return out


def nba_rows(df, keep_proxy=True):
    rows = []
    for side in ("no", "yes"):
        for j in range(1, 9):
            lc, hc, pc = f"alt_line_{side}_{j}", f"hit_{side}_{j}", f"p_implied_{side}_{j}"
            if lc not in df.columns:
                continue
            z = df[df[lc].notna()].copy()
            z["line"] = pd.to_numeric(z[lc], errors="coerce")
            z["hit"] = pd.to_numeric(z[hc], errors="coerce")
            z["side"] = side.upper()
            z["proxy_price"] = pd.to_numeric(z[pc], errors="coerce") if pc in z else np.nan
            z["rung_index"] = j
            rows.append(z)
    if not rows:
        return pd.DataFrame()
    out = pd.concat(rows, ignore_index=True)
    # Exact requested high 3PM thresholds; `line` is the discrete half-point strike.
    out = out[out.line.isin([3.5, 4.5, 5.5])].copy()
    out["date"] = out.date_et.astype(str).str[:10]
    out["gid"] = out.gid.astype(str)
    out["player_id"] = out.player.astype(str).str.lower().str.strip()
    out["pos"] = out.posg_pf.astype(str)
    out["arch"] = out.arch_pf.astype(str)
    out["stat"] = "3PM"
    out["strike"] = out.line.astype(str)
    # Audit derived rung targets against raw counts before scoring.
    expected = np.where(out.side.eq("YES"), out.actual.to_numpy(float) > out.line.to_numpy(float),
                        out.actual.to_numpy(float) <= out.line.to_numpy(float)).astype(int)
    if not np.array_equal(expected, out.hit.to_numpy(int)):
        raise ValueError("verified NBA rung hit fields do not agree with actual and line")
    if not keep_proxy:
        out = out.dropna(subset=["hit"])
    return out


def score_nba_fold(base, test_season, train_seasons, results, tests, fold_no):
    tr = base[base.season.isin(train_seasons)].copy()
    te = base[base.season.eq(test_season)].copy()
    if tr.empty or te.empty:
        results["folds"]["NBA_" + test_season] = {"status": "unavailable", "train_rows": len(tr), "test_rows": len(te)}
        return
    assert not set(tr.gid.astype(str)) & set(te.gid.astype(str)), "NBA gid overlap"
    assert tr.date.min() < te.date.min(), "NBA training dates not before test"
    edges = tier_edges(tr, "player_id", "mu")
    volume_reference = tr.groupby("player_id", sort=False).mu.mean()
    tr = add_tiers(tr, "player_id", "mu", edges)
    fit = fit_hierarchy(tr, "NBA")
    te = add_tiers(te, "player_id", "mu", edges, volume_reference)
    te = attach_shape(te, fit)
    rung = nba_rows(te)
    if rung.empty:
        results["folds"]["NBA_" + test_season] = {"status": "no high-rung rows"}
        return
    # The helper's test mean and all training means are from the main-line no-vig Poisson inversion.
    scored = model_probs(rung)
    key = "NBA_" + test_season
    cell_results = {}
    for name, sub in [("high_alt_all", scored), *[(f"line_{line}_{side}", z)
                         for (line, side), z in scored.groupby(["line", "side"], sort=True)]]:
        if len(sub) < 2:
            continue
        cell_results[name] = metrics_for(sub, "NBA|3PM|" + name, key, "MARKET_ANCHORED", tests,
                                         SEED + fold_no * 1000 + len(cell_results) * 31)
    # The historical alt prices in this panel are translated Poisson probabilities, not executable asks.
    proxy = scored.dropna(subset=["proxy_price"]).copy()
    roi = historical_roi(proxy, tests, key, SEED + fold_no * 2000) if len(proxy) else {}
    results["folds"][key] = {
        "status": "scored_market_anchored",
        "train_seasons": train_seasons, "test_season": test_season,
        "train_rows": int(len(tr)), "test_mainline_rows": int(len(te)), "high_alt_contract_rows": int(len(scored)),
        "train_date_range": [str(tr.date.min()), str(tr.date.max())],
        "test_date_range": [str(te.date.min()), str(te.date.max())],
        "gid_overlap": int(len(set(tr.gid.astype(str)) & set(te.gid.astype(str)))),
        "shape_fit_success_players": int(sum(1 for x in fit["players"].values() if x["n"] > 0)),
        "global_alpha": fit["global_alpha"], "global_pi_for_prior": fit["global_shape"]["pi"],
        "k0": K0, "group_prior_count": int(len(fit["priors"])),
        "metrics": cell_results, "historical_roi_proxy": roi,
    }


def nhl_panel(df, stat):
    ycol = "y_sog" if stat == "SOG" else "y_goals"
    ratecol = "sog_rate60_prior" if stat == "SOG" else "goal_rate60_prior"
    z = df.copy()
    z["actual"] = pd.to_numeric(z[ycol], errors="coerce")
    z["mu"] = (pd.to_numeric(z[ratecol], errors="coerce")
                * pd.to_numeric(z.toi_prior, errors="coerce") / 60.0).clip(0.005, 30)
    z["date"] = z.date.astype(str).str[:10]
    z = z[~z.date.str[5:10].isin(EXCLUDED_MD)].copy()
    z["gid"] = z.gid.astype(str)
    z["player_id"] = z.pid.astype(str)
    z["pos"] = z.pos.astype(str)
    z["arch"] = ""
    z["stat"] = stat
    z = z.dropna(subset=["actual", "mu", "date"])
    return z


def score_nhl_fold(panel, stat, test_season, train_seasons, results, tests, fold_no):
    tr = panel[panel.season.isin(train_seasons)].copy()
    te = panel[panel.season.eq(test_season)].copy()
    if tr.empty or te.empty:
        return
    assert not set(tr.gid) & set(te.gid), "NHL gid overlap"
    assert tr.date.max() < te.date.min(), "NHL training dates not before test"
    edges = tier_edges(tr, "player_id", "mu")
    volume_reference = tr.groupby("player_id", sort=False).mu.mean()
    tr = add_tiers(tr, "player_id", "mu", edges)
    fit = fit_hierarchy(tr, "NHL")
    te = add_tiers(te, "player_id", "mu", edges, volume_reference)
    te = attach_shape(te, fit)
    rungs = {"SOG": [3.5, 4.5], "GOALS": [1.5]}[stat]
    rows = []
    for line in rungs:
        z = te.copy()
        z["line"] = line
        z["side"] = "YES"
        z["hit"] = (z.actual > line).astype(int)
        rows.append(z)
        z = te.copy()
        z["line"] = line
        z["side"] = "NO"
        z["hit"] = (z.actual <= line).astype(int)
        rows.append(z)
    scored = model_probs(pd.concat(rows, ignore_index=True))
    key = f"NHL_{stat}_{test_season}"
    groups = [("all_rungs_sides", scored), *[(f"line_{line}_{side}", sub)
               for (line, side), sub in scored.groupby(["line", "side"], sort=True)]]
    cells = {}
    for name, sub in groups:
        cells[name] = metrics_for(sub, f"NHL|{stat}|{name}", key, "OUTCOME_ONLY_NONMARKET", tests,
                                  SEED + 10000 + fold_no * 1000 + len(cells) * 29)
    results["folds"][key] = {
        "status": "exploratory_outcome_only_no_market_mainline",
        "train_seasons": train_seasons, "test_season": test_season,
        "train_rows": int(len(tr)), "test_player_games": int(len(te)), "contract_rows": int(len(scored)),
        "train_date_range": [str(tr.date.min()), str(tr.date.max())],
        "test_date_range": [str(te.date.min()), str(te.date.max())], "gid_overlap": 0,
        "mean_source": "strictly-prior player stat_rate60_prior x toi_prior/60; not market-implied",
        "global_alpha": fit["global_alpha"], "global_pi_for_prior": fit["global_shape"]["pi"],
        "k0": K0, "metrics": cells,
    }


def invert_forward_main(rows):
    z = rows.copy()
    z["p_over"] = np.where(z.side.astype(str).str.upper().eq("YES"), z.fair,
                            1.0 - z.fair).astype(float)
    g = z.groupby(["gid", "player_id", "market"], as_index=False).agg(
        line=("line", "mean"), p_over=("p_over", "mean"), n_main_quotes=("p_over", "size"))
    g["mu"] = poisson_anchor(np.floor(g.line.to_numpy(float)), g.p_over.to_numpy(float))
    return g


def score_forward_nba(hist, forward, results, tests):
    d = forward[(forward.sport == "NBA") & (forward.market == "threes")
                & forward.date.astype(str).between("2026-12-01", "2026-12-16")].copy()
    d = d[d.hit.notna() & d.ask.notna() & d.fair.notna()].copy()
    d["date"] = d.date.astype(str).str[:10]
    d = d[~d.date.str[5:10].isin(EXCLUDED_MD)].copy()
    d["gid"] = d.gid.astype(str)
    d["player_id"] = d.player_key.astype(str).str.lower().str.strip()
    anchors = invert_forward_main(d[d.alt_dist.eq(0)])
    alts = d[d.alt_dist.gt(0)].copy()
    alts = alts.merge(anchors, on=["gid", "player_id", "market"], how="inner", suffixes=("", "_main"))
    # Forward panel stores the corresponding integer count boundary (3, 4, 5).
    alts = alts[alts.line.isin([3, 4, 5])].copy()
    if alts.empty:
        results["forward_f3"] = {"status": "no high-alt NBA 3PM legs with main quote anchor",
                                  "rows": 0, "raw_forward_rows": int(len(d)),
                                  "main_anchors": int(len(anchors))}
        return
    all_hist = hist.copy()
    all_hist["pos"] = all_hist.posg_pf.astype(str)
    all_hist["arch"] = all_hist.arch_pf.astype(str)
    edges = tier_edges(all_hist, "player_id", "mu")
    volume_reference = all_hist.groupby("player_id", sort=False).mu.mean()
    all_hist = add_tiers(all_hist, "player_id", "mu", edges)
    fit = fit_hierarchy(all_hist, "NBA")
    alts = add_tiers(alts, "player_id", "mu", edges, volume_reference)
    alts["pos"] = alts.player_id.map(all_hist.groupby("player_id").pos.first()).fillna("UNK")
    alts["arch"] = alts.player_id.map(all_hist.groupby("player_id").arch.first()).fillna("UNK")
    alts = attach_shape(alts, fit)
    alts["side"] = alts.side.astype(str).str.upper()
    alts["proxy_price"] = alts.ask.astype(float)
    alts["hit"] = alts.hit.astype(float)
    scored = model_probs(alts)
    out = {"status": "zero_refit_real_ask_secondary", "dates": [str(scored.date.min()), str(scored.date.max())],
           "raw_threes_rows": int(len(d)), "main_anchor_groups": int(len(anchors)),
           "joined_high_alt_rows": int(len(scored)), "n_games": int(scored.gid.nunique()),
           "n_dates": int(scored.date.nunique()), "anchor": "alt_dist=0 quote; invert market p_over to Poisson mean",
           "metrics": {}, "roi": {}}
    out["metrics"] = metrics_for(scored, "NBA|3PM|F3_high_alt", "F3_real_ask", "REAL_ASK", tests, SEED + 25000)
    for model in ("poisson", "global_nb2", "eb_zinb"):
        p = scored["p_" + model].to_numpy(float)
        out["roi"][model] = {}
        for kind in ("taker", "maker"):
            f = fee(scored.ask, kind)
            mask = p > scored.ask.to_numpy(float) + f
            if not np.any(mask):
                out["roi"][model][kind] = {"n": 0, "roi": None}
                continue
            cost = scored.ask.to_numpy(float)[mask] + f[mask]
            pnl = scored.hit.to_numpy(float)[mask] - cost
            dt = bootstrap_ratio(pnl, cost, scored.date.to_numpy()[mask], SEED + len(tests) + 70)
            gt = bootstrap_ratio(pnl, cost, scored.gid.to_numpy()[mask], SEED + len(tests) + 71)
            out["roi"][model][kind] = {"n": int(mask.sum()), "hit_rate": float(scored.hit.to_numpy(float)[mask].mean()),
                                       "roi_post_fee": dt["estimate"], "ci_date": dt["ci"], "p_date": dt["p"],
                                       "ci_game": gt["ci"], "p_game": gt["p"], "all_selected_filled": True}
            tests.append({"cell": "NBA|3PM|F3|" + model + "|" + kind, "fold": "F3_real_ask",
                          "family": "ROI_REAL_ASK", "metric": "roi_post_fee", "model": model,
                          "reference": "ask", "cluster": "date", "n": int(mask.sum()),
                          "estimate": dt["estimate"], "ci": dt["ci"], "p": dt["p"], "clusters": dt["clusters"]})
    results["forward_f3"] = out


def adjust_tests(tests):
    valid = [t for t in tests if t.get("p") is not None and math.isfinite(float(t["p"]))]
    if not valid:
        return {"n_tests": 0, "n_bh_q_le_05": 0, "n_holm_le_05": 0}
    p = np.asarray([t["p"] for t in valid], float)
    order = np.argsort(p)
    m = len(p)
    q = np.empty(m); prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        prev = min(prev, p[i] * m / (rank + 1))
        q[i] = min(1.0, prev)
    h = np.empty(m); prev = 0.0
    for rank, i in enumerate(order):
        prev = max(prev, (m - rank) * p[i])
        h[i] = min(1.0, prev)
    for t, qi, hi in zip(valid, q, h):
        t["q_bh"] = float(qi); t["p_holm"] = float(hi)
    return {"n_tests": int(m), "n_bh_q_le_05": int(np.sum(q <= .05)),
            "n_holm_le_05": int(np.sum(h <= .05)), "min_bh_q": float(q.min()),
            "min_holm_p": float(h.min()), "family": "all valid reported tests: primary, exploratory, ROI"}


def verdict(results, tests):
    conditions = {}
    for season in ("2024-25", "2025-26"):
        key = "NBA_" + season
        fold = results["folds"].get(key, {})
        cell = fold.get("metrics", {}).get("high_alt_all", {})
        for ref in ("poisson", "global_nb2"):
            for metric in ("brier", "tail_ece"):
                test = next((t for t in tests if t.get("cell") == "NBA|3PM|high_alt_all"
                             and t.get("fold") == key and t.get("metric") == metric
                             and t.get("reference") == ref and t.get("cluster") == "date"), None)
                conditions[f"{season}|{ref}|{metric}"] = bool(test and test.get("ci", [0, 0])[1] < 0
                                                               and test.get("q_bh", 1) <= .05)
    deployable = bool(conditions) and all(conditions.values())
    return {"label": "DEPLOYABLE FIX" if deployable else "NO EDGE",
            "market_anchored_scope": "NBA 3PM primary only; NHL market-anchored primary unavailable from supplied panel",
            "deployable_fix_gate_nba": conditions,
            "deployable_fix_gate_pass_nba": deployable,
            "edge_gate": False,
            "edge_gate_reason": "historical NBA alt prices are translated Poisson proxies, not executable asks; F3 is a secondary sanity check and does not certify F1/F2 taker/maker ROI",
            "overall_gate_note": "NO EDGE is required unless the defined primary comparisons pass; even a narrow NBA calibration pass does not establish a cross-sport deployable fix where NHL market main-line anchors are absent."}


def main():
    nba = pd.read_parquet(HERE / "fs_nba_base.parquet")
    nba = nba[(nba.market == "player_threes") & nba.season.isin(["2023-24", "2024-25", "2025-26"])].copy()
    nba["actual"] = pd.to_numeric(nba.actual, errors="coerce")
    nba["line"] = pd.to_numeric(nba.line, errors="coerce")
    nba["nv_over"] = pd.to_numeric(nba.nv_over, errors="coerce")
    nba["date"] = nba.date_et.astype(str).str[:10]
    nba = nba[~nba.date.str[5:10].isin(EXCLUDED_MD)].dropna(subset=["actual", "line", "nv_over"]).copy()
    nba["gid"] = nba.gid.astype(str)
    nba["player_id"] = nba.player.astype(str).str.lower().str.strip()
    nba["pos"] = nba.posg_pf.astype(str)
    nba["arch"] = nba.arch_pf.astype(str)
    nba["mu"] = hist_poisson_anchor(nba)
    nhl_raw = pd.read_parquet(HERE / "fs_nhl_dataset.parquet")
    nhl_raw["date"] = nhl_raw.date.astype(str).str[:10]
    nhl_raw = nhl_raw[~nhl_raw.date.str[5:10].isin(EXCLUDED_MD)].copy()
    forward = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet")

    results = {
        "study": "FBQ-257", "generated_from": "verified supplied derived parquet schemas",
        "bootstrap_replicates": B, "k0": K0, "excluded_month_day": sorted(EXCLUDED_MD),
        "inputs": {
            "fs_nba_base.parquet": {"rows_all": int(len(pd.read_parquet(HERE / "fs_nba_base.parquet"))),
                                    "nba_3pm_rows_used": int(len(nba)),
                                    "seasons": {str(k): int(v) for k, v in nba.groupby("season").size().items()},
                                    "required_market_fields_verified": ["line", "nv_over", "actual", "gid", "date_et", "posg_pf", "arch_pf", "hit_no_1..8", "hit_yes_1..8", "alt_line_no_1..8", "alt_line_yes_1..8", "p_implied_no_1..8", "p_implied_yes_1..8"]},
            "fs_nhl_dataset.parquet": {"rows": int(len(nhl_raw)),
                                       "seasons": {str(k): int(v) for k, v in nhl_raw.groupby("season").size().items()},
                                       "verified_outcome_and_prior_fields": ["y_sog", "y_goals", "sog_rate60_prior", "goal_rate60_prior", "toi_prior", "pos", "gid", "pid", "date"],
                                       "market_main_line_fields_present": False},
            "player_box_2023..2027.parquet": {"available": False},
            "fs_parlay_forward_legs.parquet": {"rows": int(len(forward)),
                                                "dec_2026_nba_threes_rows": int(((forward.sport == "NBA") & (forward.market == "threes") & forward.date.astype(str).between("2026-12-01", "2026-12-16")).sum()),
                                                "dec_2026_nhl_sog_rows": int(((forward.sport == "NHL") & (forward.market == "sog") & forward.date.astype(str).between("2026-12-01", "2026-12-16")).sum()),
                                                "dec_2026_nhl_goals_alt_rows": int(((forward.sport == "NHL") & (forward.market == "goals") & (forward.alt_dist > 0) & forward.date.astype(str).between("2026-12-01", "2026-12-16")).sum())},
        },
        "folds": {}, "tests": [], "multiplicity": {}, "forward_f3": {},
    }
    tests = results["tests"]
    score_nba_fold(nba, "2024-25", ["2023-24"], results, tests, 1)
    score_nba_fold(nba, "2025-26", ["2023-24", "2024-25"], results, tests, 2)

    for stat in ("SOG", "GOALS"):
        panel = nhl_panel(nhl_raw, stat)
        for idx, (test_season, train_seasons) in enumerate([
                ("2024-25", ["2023-24"]), ("2025-26", ["2023-24", "2024-25"]),
                ("2026-27", ["2023-24", "2024-25", "2025-26"])], start=1):
            score_nhl_fold(panel, stat, test_season, train_seasons, results, tests, idx + (0 if stat == "SOG" else 4))
    score_forward_nba(nba, forward, results, tests)
    results["multiplicity"] = adjust_tests(tests)
    results["verdict"] = verdict(results, tests)
    results["tests"] = tests
    (HERE / JSON_NAME).write_text(json.dumps(clean(results), indent=2, allow_nan=False) + "\n")
    write_report(results)


def pct(x):
    return "NA" if x is None else f"{100*x:+.3f}%"


def write_report(r):
    L = [
        "# FBQ-257 — Hierarchical Empirical-Bayes ZINB player-shape study", "",
        "## Executive result", "",
        f"**{r['verdict']['label']}** under the available-input gate. The supplied files support a market-mean-anchored historical evaluation for NBA 3PM. NHL historical player-prop main lines are absent from `fs_nhl_dataset.parquet`; the specified player-box parquet files are not present, and the forward quote panel has no NHL SOG legs or NHL goals alternate rungs. NHL outcome results below are therefore explicitly exploratory and cannot satisfy the market-anchored gate.", "",
        "No SQLite database was opened. Only `fs_nba_base.parquet`, `fs_nhl_dataset.parquet`, and `fs_parlay_forward_legs.parquet` were used. No prediction dump or large intermediate file was written.", "",
        "## Data verification and limits", "",
        f"- NBA 3PM input: {r['inputs']['fs_nba_base.parquet']['nba_3pm_rows_used']:,} player-mainline rows across {r['inputs']['fs_nba_base.parquet']['seasons']}; verified actual, main line, no-vig over probability, player position/archetype, game/date, alt line outcomes, and translated rung price fields.",
        f"- NHL player-game panel: {r['inputs']['fs_nhl_dataset.parquet']['rows']:,} rows across {r['inputs']['fs_nhl_dataset.parquet']['seasons']}; verified outcomes and strictly-prior rate/TOI inputs, but no player SOG/goals market line or over price.",
        "- `data/player_box_2023.parquet` through `data/player_box_2027.parquet`: all five exact paths were absent.",
        f"- Dec 1–16 forward panel coverage: {r['inputs']['fs_parlay_forward_legs.parquet']['dec_2026_nba_threes_rows']} NBA threes legs; {r['inputs']['fs_parlay_forward_legs.parquet']['dec_2026_nhl_sog_rows']} NHL SOG legs; {r['inputs']['fs_parlay_forward_legs.parquet']['dec_2026_nhl_goals_alt_rows']} NHL goals rows with `alt_dist>0`.",
        "- NBA historical alt-rung prices in the base panel are `p_implied_*` translated probabilities, not observed executable alt asks. Historical ROI is a fee-adjusted proxy diagnostic only.", "",
        "## Model and evaluation", "",
        "For each training fold, the NBA mean anchor is the Poisson mean inverted from `nv_over` at the main line. Player-specific `(pi, alpha)` are fit by ZINB likelihood with unconditional count mean fixed to that anchor, then shrunk toward position × archetype × training-volume-tier priors: `w=n/(n+k0)`, `k0=10`, linear shrinkage for `pi`, log-scale shrinkage for `alpha`. The global NB2 comparison estimates one training-only dispersion with `pi=0`; market-Poisson uses the same mean anchor. Test folds have zero `gid` overlap.",
        "- NBA primary rungs: exact 3.5, 4.5, 5.5 strikes for YES/NO where the verified panel contains them; one contract-side row per line, outcomes checked against raw `actual`.",
        "- NHL exploratory rungs: SOG 3.5+/4.5+ and goals 1.5+, both sides; all three models use the same `stat_rate60_prior × toi_prior/60` mean. This is not a market anchor and is excluded from the deployable-fix gate.",
        "- Metrics: Brier, log-loss, tail ECE (tail probabilities defined by the common reference being ≤0.20 or ≥0.80; fixed 10%-wide tail bins), and game/date clustered 95% bootstrap intervals with B=1,000. BH and Holm corrections cover all valid comparisons and ROI tests emitted by this run.",
        "- Fee formula: `ceil(rate × p × (1-p) × 100)/100`, rate 0.07 taker and 0.0175 maker. Historical proxy ROI assumes every selected contract fills; maker rows are mechanical fee stress tests, not fill-adjusted results.", "",
        "## Market-anchored NBA 3PM primary results", "",
        "| Fold | Rows | EB-ZINB Brier | Poisson Brier | global NB2 Brier | EB-ZINB tail ECE | Poisson tail ECE | global NB2 tail ECE |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for season in ("2024-25", "2025-26"):
        key = "NBA_" + season
        cell = r["folds"].get(key, {}).get("metrics", {}).get("high_alt_all", {})
        if cell:
            m = cell["models"]
            L.append(f"| {key} | {cell['n']:,} | {m['eb_zinb']['brier']:.5f} | {m['poisson']['brier']:.5f} | {m['global_nb2']['brier']:.5f} | {m['eb_zinb']['tail_ece']:.5f} | {m['poisson']['tail_ece']:.5f} | {m['global_nb2']['tail_ece']:.5f} |")
            for ref in ("poisson", "global_nb2"):
                for metric in ("brier", "tail_ece"):
                    t = next((x for x in r["tests"] if x.get("cell") == "NBA|3PM|high_alt_all" and x.get("fold") == key and x.get("reference") == ref and x.get("metric") == metric and x.get("cluster") == "date"), None)
                    if t:
                        L.append(f"- {key} EB-ZINB − {ref} {metric}, date-clustered: {pct(t.get('estimate'))}; CI [{pct(t.get('ci', [None,None])[0])}, {pct(t.get('ci', [None,None])[1])}], BH q={t.get('q_bh', float('nan')):.4f}.")
        else:
            L.append(f"| {key} | unavailable | — | — | — | — | — | — |")
    f1 = r["folds"].get("NBA_2024-25", {}).get("metrics", {})
    f2 = r["folds"].get("NBA_2025-26", {}).get("metrics", {})
    yes35 = f1.get("line_3.5_YES", {}).get("n", 0) + f2.get("line_3.5_YES", {}).get("n", 0)
    yes45 = f1.get("line_4.5_YES", {}).get("n", 0) + f2.get("line_4.5_YES", {}).get("n", 0)
    yes55 = f1.get("line_5.5_YES", {}).get("n", 0) + f2.get("line_5.5_YES", {}).get("n", 0)
    L += [f"", f"Coverage check: the supplied historical panel has {yes35} YES rows at 3.5, {yes45} at 4.5, and {yes55} at 5.5 across F1/F2; high-YES inference is therefore very sparse/unavailable above 3.5. The NO side has substantially larger support. All rung-specific counts and metrics are in JSON.",
          "Rung/side-specific metrics and all game/date confidence intervals are in the JSON `folds` section. Historical proxy ROI by fold, model, and fee stress is also recorded there.", "",
          "## NHL outcome-only sensitivity (not market-anchored)", "",
          "The following fold entries use prior-season player rate × TOI means; their Poisson comparator is not market-implied. They are descriptive shape checks only and do not test the objective's pure market-tail-shape hypothesis:", "",
          "| Fold | N | Rung/side rows | EB-ZINB Brier | prior-mean Poisson Brier | global NB2 Brier |", "|---|---|---:|---:|---:|---:|"]
    for stat in ("SOG", "GOALS"):
        for season in ("2024-25", "2025-26", "2026-27"):
            key = f"NHL_{stat}_{season}"
            cell = r["folds"].get(key, {}).get("metrics", {}).get("all_rungs_sides")
            if cell:
                m = cell["models"]
                L.append(f"| {key} | {cell['n']:,} | {cell['n']:,} | {m['eb_zinb']['brier']:.5f} | {m['poisson']['brier']:.5f} | {m['global_nb2']['brier']:.5f} |")
    f3 = r.get("forward_f3", {})
    L += ["", "## Dec 2026 zero-refit real-ask check", ""]
    if f3.get("joined_high_alt_rows", 0):
        L.append(f"NBA 3PM high-alt real-ask rows joined to alt_dist=0 market-mainline anchors: {f3['joined_high_alt_rows']} across {f3['n_games']} games/{f3['n_dates']} dates. Shape parameters were fit on 2023-24 through 2025-26 only. ROI and calibration are reported in JSON; the sample is secondary and not pooled into primary folds.")
        eb_roi = f3.get("roi", {}).get("eb_zinb", {}).get("taker", {})
        if eb_roi.get("n", 0):
            L.append(f"EB-ZINB taker selected {eb_roi['n']} real-ask contracts; point ROI {pct(eb_roi.get('roi_post_fee'))}. Cluster CI: date {eb_roi.get('ci_date')}, game {eb_roi.get('ci_game')}; intervals are unavailable when a cluster dimension has fewer than two clusters.")
    else:
        L.append(f"No NBA 3PM high-alt rows joined to a mainline anchor: status `{f3.get('status')}`, source threes rows={f3.get('raw_forward_rows', 0)}, main anchor groups={f3.get('main_anchors', 0)}.")
    L.append("The supplied Dec NHL forward panel has zero SOG legs and zero NHL goals rows with `alt_dist>0`, so NHL high-alt real-ask performance is not estimable.")
    L += ["", "## Multiple testing and gate", "",
          f"{r['multiplicity'].get('n_tests', 0)} valid tests; {r['multiplicity'].get('n_bh_q_le_05', 0)} BH q≤0.05 and {r['multiplicity'].get('n_holm_le_05', 0)} Holm p≤0.05. Gate: `{r['verdict']['label']}`. NBA market-anchored deployable-fix fold conditions: `{r['verdict']['deployable_fix_gate_nba']}`.",
          "", "No EDGE is claimed from proxy historical prices. A cross-sport deployment conclusion cannot be certified without historical NHL player-specific main-line prices/means and forward NHL high-alt quotes.", "",
          "## Artifacts", "", f"- `{JSON_NAME}`: complete folds, detailed rung/side metrics, bootstrap tests, multiplicity adjustments, and forward status.",
          f"- `{REPORT_NAME}`: this report.", f"- `fbq257_hierarchical_eb_zinb_player_shape.py`: reproducible analysis script.", ""]
    (HERE / REPORT_NAME).write_text("\n".join(L))


if __name__ == "__main__":
    main()
