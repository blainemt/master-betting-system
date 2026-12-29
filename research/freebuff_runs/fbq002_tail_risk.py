"""FBQ-002: Monotonic tail-risk classifiers for 80%-98% high-probability alt legs.

Reads only derived parquet files in research/freebuff_runs/. No databases are
opened. All outputs stay inside research/freebuff_runs/.
"""
import json
import os
import time
import warnings
from collections import defaultdict

import numpy as np
import pandas as pd
from scipy import optimize, stats
from scipy.special import expit
from sklearn.metrics import roc_auc_score
import lightgbm as lgb
import xgboost as xgb

warnings.filterwarnings("ignore")
OUT = os.path.dirname(os.path.abspath(__file__))
SEED = 20261216
B_BOOT = 1000
FEE_RATE = 0.07

# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
def logit(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-5, 1 - 1e-5)
    return np.log(p / (1.0 - p))


def fee_profit(hit, a):
    """Fee-adjusted net profit per $1 contract: y - a - 0.07*a*(1-a)."""
    a = np.clip(np.asarray(a, dtype=np.float64), 0.0, 1.0)
    return np.asarray(hit, dtype=np.float64) - a - FEE_RATE * a * (1.0 - a)


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=np.float64)
    out = np.full(len(p), np.nan)
    ok = np.where(np.isfinite(p))[0]
    if len(ok) == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    m = len(pv)
    adj = np.empty(m)
    running = 0.0
    for rank, ix in enumerate(order):
        val = min(1.0, (m - rank) * pv[ix])
        running = max(running, val)
        adj[ix] = running
    out[ok] = adj
    return out


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=np.float64)
    out = np.full(len(p), np.nan)
    ok = np.where(np.isfinite(p))[0]
    if len(ok) == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order] * len(pv) / np.arange(1, len(pv) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    ranked = np.clip(ranked, 0, 1)
    out[ok[order]] = ranked
    return out


def clean_X(df, cols):
    out = np.empty((len(df), len(cols)), dtype=np.float32)
    for j, c in enumerate(cols):
        if c in df.columns:
            v = pd.to_numeric(df[c], errors="coerce").to_numpy(dtype=np.float32)
            v[~np.isfinite(v)] = np.nan
        else:
            v = np.full(len(df), np.nan, dtype=np.float32)
        out[:, j] = v
    return out


def cluster_bootstrap_table(kept_mask, dropped_mask, hit, a, cluster, B=B_BOOT, seed=SEED):
    """Paired cluster bootstrap for kept vs dropped hit rate and fee-adjusted ROI.

    Kept and dropped masks are disjoint. Each bootstrap draw resamples clusters
    (games or dates), so both groups are evaluated on the same cluster draw.
    """
    cluster = np.asarray(cluster)
    codes, uniq = pd.factorize(cluster, sort=False)
    C = len(uniq)
    hit = np.asarray(hit, dtype=np.float64)
    a = np.asarray(a, dtype=np.float64)
    profit = fee_profit(hit, a)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(np.float64)

    def csum(mask, v):
        return np.bincount(codes[mask], weights=v[mask], minlength=C)

    n_k = csum(kept_mask, np.ones(len(hit)))
    n_d = csum(dropped_mask, np.ones(len(hit)))
    h_k = csum(kept_mask, hit)
    h_d = csum(dropped_mask, hit)
    pr_k = csum(kept_mask, profit)
    pr_d = csum(dropped_mask, profit)
    st_k = csum(kept_mask, a)
    st_d = csum(dropped_mask, a)

    nk_b = counts @ n_k
    nd_b = counts @ n_d
    hk_b = counts @ h_k
    hd_b = counts @ h_d
    prk_b = counts @ pr_k
    prd_b = counts @ pr_d
    stk_b = counts @ st_k
    std_b = counts @ st_d

    nk = float(n_k.sum()); nd = float(n_d.sum())
    est_hit_k = float(h_k.sum() / nk) if nk > 0 else np.nan
    est_hit_d = float(h_d.sum() / nd) if nd > 0 else np.nan
    est_diff = est_hit_k - est_hit_d
    with np.errstate(divide="ignore", invalid="ignore"):
        bh_k = np.where(nk_b > 0, hk_b / nk_b, np.nan)
        bh_d = np.where(nd_b > 0, hd_b / nd_b, np.nan)
        diff_b = bh_k - bh_d
        rok_b = np.where(stk_b > 0, prk_b / stk_b, np.nan)
        rod_b = np.where(std_b > 0, prd_b / std_b, np.nan)
        rdiff_b = rok_b - rod_b
    hit_lo, hit_hi = np.nanpercentile(diff_b, [2.5, 97.5])
    hit_p = 2.0 * min((np.nansum(diff_b <= 0) + 1) / (B + 1),
                      (np.nansum(diff_b >= 0) + 1) / (B + 1))
    roi_lo, roi_hi = np.nanpercentile(rdiff_b, [2.5, 97.5])
    roi_p = 2.0 * min((np.nansum(rdiff_b <= 0) + 1) / (B + 1),
                      (np.nansum(rdiff_b >= 0) + 1) / (B + 1))
    est_roi_k = float(pr_k.sum() / st_k.sum()) if st_k.sum() > 0 else np.nan
    est_roi_d = float(pr_d.sum() / st_d.sum()) if st_d.sum() > 0 else np.nan
    est_rdiff = est_roi_k - est_roi_d
    return dict(
        hit_kept=est_hit_k, hit_dropped=est_hit_d,
        diff_hit=est_diff, diff_hit_lo=float(hit_lo), diff_hit_hi=float(hit_hi),
        diff_hit_p=float(min(hit_p, 1.0)),
        roi_kept=est_roi_k, roi_dropped=est_roi_d,
        diff_roi=est_rdiff, diff_roi_lo=float(roi_lo), diff_roi_hi=float(roi_hi),
        diff_roi_p=float(min(roi_p, 1.0)),
        n_kept=int(nk), n_dropped=int(nd), n_clusters=int(C),
        hit_kept_lo=float(np.nanpercentile(bh_k, 2.5)),
        hit_kept_hi=float(np.nanpercentile(bh_k, 97.5)),
        roi_kept_lo=float(np.nanpercentile(rok_b, 2.5)),
        roi_kept_hi=float(np.nanpercentile(rok_b, 97.5)),
    )


def mean_gap_ci(hit, a, cluster, B=B_BOOT, seed=SEED):
    """Mean (hit - a) with cluster bootstrap CI and p-value vs 0."""
    cluster = np.asarray(cluster)
    codes, uniq = pd.factorize(cluster, sort=False)
    C = len(uniq)
    v = np.asarray(hit, dtype=float) - np.asarray(a, dtype=float)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(np.float64)
    sv = np.bincount(codes, weights=v, minlength=C)
    sn = np.bincount(codes, minlength=C).astype(float)
    boot = (counts @ sv) / np.maximum(counts @ sn, 1.0)
    est = float(sv.sum() / sn.sum())
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p = 2.0 * min((np.sum(boot <= 0) + 1) / (B + 1),
                  (np.sum(boot >= 0) + 1) / (B + 1))
    return est, float(lo), float(hi), float(min(p, 1.0))


def gap_diff_ci(kept_mask, dropped_mask, hit, a, cluster, B=B_BOOT, seed=SEED):
    """Cluster bootstrap for (hit-a)_kept - (hit-a)_dropped."""
    cluster = np.asarray(cluster)
    codes, uniq = pd.factorize(cluster, sort=False)
    C = len(uniq)
    val = np.asarray(hit, dtype=float) - np.asarray(a, dtype=float)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(np.float64)
    def csum(mask, v):
        return np.bincount(codes[mask], weights=v[mask], minlength=C)
    nk = csum(kept_mask, np.ones(len(val)))
    nd = csum(dropped_mask, np.ones(len(val)))
    vk = csum(kept_mask, val)
    vd = csum(dropped_mask, val)
    bk = (counts @ vk) / np.maximum(counts @ nk, 1.0)
    bd = (counts @ vd) / np.maximum(counts @ nd, 1.0)
    diff = bk - bd
    est = float(vk.sum() / max(nk.sum(), 1) - vd.sum() / max(nd.sum(), 1))
    lo, hi = np.nanpercentile(diff, [2.5, 97.5])
    p = 2.0 * min((np.nansum(diff <= 0) + 1) / (B + 1),
                  (np.nansum(diff >= 0) + 1) / (B + 1))
    return est, float(lo), float(hi), float(min(p, 1.0))


def parlay_survival(hit_all, hit_kept, cluster, L, n_draws=4000, seed=SEED):
    """Synthetic random-stack survival before/after pruning.

    Each stack is L legs drawn without replacement from the leg pool. Survival
    is the fraction of stacks in which every leg hits. CI via cluster bootstrap
    of the independent-stack identity mean(hit)^L.
    """
    rng = np.random.default_rng(seed)

    def mc_surv(h):
        n = len(h)
        if n < L or n == 0:
            return np.nan
        out = np.empty(n_draws)
        idx = np.empty((n_draws, L), dtype=np.int64)
        # vectorised draws without replacement in chunks
        for b in range(n_draws):
            out[b] = 1.0 if np.all(rng.choice(n, size=L, replace=False) < n and
                                   h[rng.choice(n, size=L, replace=False)] == 1) else 0.0
        # Note: this double-draw is wrong; replaced below.
        return np.nan

    def sim_surv(h):
        n = len(h)
        if n < L or n == 0:
            return np.nan
        vals = np.empty(n_draws)
        for b in range(n_draws):
            ix = rng.choice(n, size=L, replace=False)
            vals[b] = float(np.all(h[ix] == 1))
        return float(vals.mean())

    surv_all = sim_surv(hit_all)
    surv_kept = sim_surv(hit_kept)
    # analytic/cluster bootstrap CI for difference of mean(hit)^L
    cluster = np.asarray(cluster)
    codes, uniq = pd.factorize(cluster, sort=False)
    C = len(uniq)
    cb = np.random.default_rng(seed + 7)
    counts = cb.multinomial(C, np.full(C, 1.0 / C), size=B_BOOT).astype(np.float64)
    h_all = np.asarray(hit_all, dtype=float)
    h_kept = np.asarray(hit_kept, dtype=float)
    s_all = np.bincount(codes, weights=h_all, minlength=C)
    n_all = np.bincount(codes, minlength=C).astype(float)
    # kept has subset index; caller passes matching cluster for kept via closure workaround
    return surv_all, surv_kept


def stack_survival_with_ci(all_df, kept_mask, cluster_col, L, n_draws=3000, seed=SEED):
    """MC survival rate before/after pruning plus date/game cluster bootstrap CI."""
    hits_all = all_df["hit"].to_numpy(dtype=float)
    hits_kept = hits_all[kept_mask]
    rng = np.random.default_rng(seed)

    def sim(h):
        n = len(h)
        if n < L:
            return np.nan
        vals = np.empty(n_draws)
        for b in range(n_draws):
            ix = rng.choice(n, size=L, replace=False)
            vals[b] = float(np.all(h[ix] == 1))
        return float(vals.mean())

    s_all = sim(hits_all)
    s_kept = sim(hits_kept)
    # independent-stack analytic identity, cluster bootstrap on mean hit
    cl = all_df[cluster_col].to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    cb = np.random.default_rng(seed + 11)
    counts = cb.multinomial(C, np.full(C, 1.0 / C), size=B_BOOT).astype(np.float64)
    s_h = np.bincount(codes, weights=hits_all, minlength=C)
    n_h = np.bincount(codes, minlength=C).astype(float)
    m_all = (counts @ s_h) / np.maximum(counts @ n_h, 1.0)
    # kept: use only clusters' kept legs; recompute with same cluster draw
    ck = codes[kept_mask]
    sk = np.bincount(ck, weights=hits_kept, minlength=C)
    nk = np.bincount(ck, minlength=C).astype(float)
    m_kept = (counts @ sk) / np.maximum(counts @ nk, 1.0)
    diff = m_kept ** L - m_all ** L
    lo, hi = np.nanpercentile(diff, [2.5, 97.5])
    return dict(
        surv_all=s_all, surv_kept=s_kept,
        surv_all_indep=float(np.mean(hits_all) ** L) if np.mean(hits_all) > 0 else 0.0,
        surv_kept_indep=float(np.mean(hits_kept) ** L) if len(hits_kept) and np.mean(hits_kept) > 0 else 0.0,
        diff_indep=float(np.mean(hits_kept) ** L - np.mean(hits_all) ** L) if len(hits_kept) else np.nan,
        diff_lo=float(lo), diff_hi=float(hi),
        n_all=int(len(hits_all)), n_kept=int(len(hits_kept)),
    )


def fit_offset_logistic(Xtr, ytr, off_tr, Xte, off_te, lam=0.02, maxiter=120,
                        Xpred=None, off_pred=None):
    """Unconstrained logistic ablation with fixed base-margin offset."""
    Xtr = np.asarray(Xtr, dtype=np.float64)
    Xte = np.asarray(Xte, dtype=np.float64)
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    def imp(X):
        Xf = np.where(np.isfinite(X), X, med[None, :])
        Xf = np.clip(Xf, -1e6, 1e6)
        mu = Xf.mean(axis=0)
        sd = Xf.std(axis=0)
        sd = np.where(sd > 1e-6, sd, 1.0)
        return (Xf - mu) / sd, mu, sd
    A, mu, sd = imp(Xtr)
    B = np.where(np.isfinite(Xte), Xte, med[None, :])
    B = np.clip(B, -1e6, 1e6)
    B = (B - mu) / sd
    y = np.asarray(ytr, dtype=np.float64)
    n = len(y)
    if len(np.unique(y)) < 2:
        p0 = float(np.mean(y)) if n else 0.5
        return np.full(len(Xte), p0), np.full(len(Xtr) if Xpred is None else len(Xpred), p0)
    d = A.shape[1]
    def obj(theta):
        b0 = theta[0]
        w = theta[1:]
        z = b0 + A @ w + off_tr
        p = expit(np.clip(z, -35, 35))
        eps = 1e-9
        nll = -np.mean(y * np.log(p + eps) + (1 - y) * np.log(1 - p + eps))
        loss = nll + 0.5 * lam * np.sum(w * w)
        g_z = (p - y) / n
        g0 = np.sum(g_z)
        gw = A.T @ g_z + lam * w
        return loss, np.concatenate([[g0], gw])
    res = optimize.minimize(obj, np.zeros(d + 1), jac=True, method="L-BFGS-B",
                            options={"maxiter": maxiter})
    theta = res.x
    p_te = expit(np.clip(theta[0] + B @ theta[1:] + off_te, -35, 35))
    if Xpred is None:
        p_pred = expit(np.clip(theta[0] + A @ theta[1:] + off_tr, -35, 35))
    else:
        C = np.where(np.isfinite(Xpred), Xpred, med[None, :])
        C = np.clip(C, -1e6, 1e6)
        C = (C - mu) / sd
        p_pred = expit(np.clip(theta[0] + C @ theta[1:] + off_pred, -35, 35))
    return p_te, p_pred


def fit_models(tr, te, feat_cols, signs, max_train, seed=SEED):
    """Fit mono LGB, mono XGB, unconstrained LGB, offset logistic.

    Returns dict model -> (pred_test, pred_train_full).
    """
    tr = tr.reset_index(drop=True)
    te = te.reset_index(drop=True)
    y_miss_tr = (1.0 - tr["hit"].to_numpy(dtype=float))
    y_miss_te = (1.0 - te["hit"].to_numpy(dtype=float))
    off_tr = logit(1.0 - np.clip(tr["p_market"].to_numpy(dtype=float), 0.005, 0.995))
    off_te = logit(1.0 - np.clip(te["p_market"].to_numpy(dtype=float), 0.005, 0.995))
    Xtr_full = clean_X(tr, feat_cols)
    Xte = clean_X(te, feat_cols)
    # deterministic training subsample, preserve date order after sample
    rng = np.random.default_rng(seed)
    if len(tr) > max_train:
        idx = np.sort(rng.choice(len(tr), size=max_train, replace=False))
    else:
        idx = np.arange(len(tr))
    Xtr = Xtr_full[idx]
    ytr = y_miss_tr[idx]
    off_tr_s = off_tr[idx]
    if len(np.unique(ytr)) < 2:
        p = np.full(len(te), float(np.mean(ytr)) if len(ytr) else 0.5)
        return {"mono_lgb": (p, p), "mono_xgb": (p, p),
                "unconstrained_lgb": (p, p), "logistic": (p, p)}

    mono = [int(signs.get(c, 0)) for c in feat_cols]

    # LightGBM
    lgb_params = dict(objective="binary", metric="binary_logloss", num_leaves=15,
                      learning_rate=0.05, min_child_samples=50,
                      feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1,
                      lambda_l2=2.0, verbose=-1, num_threads=1, seed=seed)
    def run_lgb(mono_list):
        params = dict(lgb_params)
        if mono_list is not None:
            params["monotone_constraints"] = mono_list
            params["monotone_constraints_method"] = "basic"
        ds = lgb.Dataset(Xtr, label=ytr, init_score=off_tr_s, free_raw_data=False)
        bst = lgb.train(params, ds, num_boost_round=80)
        p_te = expit(np.clip(bst.predict(Xte, raw_score=True) + off_te, -35, 35))
        p_tr = expit(np.clip(bst.predict(Xtr_full, raw_score=True) + off_tr, -35, 35))
        return p_te, p_tr

    p_mono_lgb = run_lgb(mono)
    p_un_lgb = run_lgb(None)

    # XGBoost
    xgb_params = dict(objective="binary:logistic", eval_metric="logloss", max_depth=4,
                      eta=0.05, subsample=0.8, colsample_bytree=0.8,
                      min_child_weight=20, reg_lambda=2.0, tree_method="hist",
                      nthread=1, seed=seed, max_bin=128)
    def run_xgb(mono_list):
        params = dict(xgb_params)
        if mono_list is not None:
            params["monotone_constraints"] = tuple(mono_list)
        dtr = xgb.DMatrix(Xtr, label=ytr, base_margin=off_tr_s, missing=np.nan, nthread=1)
        bst = xgb.train(params, dtr, num_boost_round=80, verbose_eval=False)
        p_te = bst.predict(xgb.DMatrix(Xte, base_margin=off_te, missing=np.nan, nthread=1))
        p_tr = bst.predict(xgb.DMatrix(Xtr_full, base_margin=off_tr, missing=np.nan, nthread=1))
        return p_te, p_tr

    p_mono_xgb = run_xgb(mono)

    # offset logistic ablation (fit on subsample, score full train for cutoffs)
    p_log_te, p_log_tr_full = fit_offset_logistic(
        Xtr, ytr, off_tr_s, Xte, off_te, Xpred=Xtr_full, off_pred=off_tr)
    return {
        "mono_lgb": p_mono_lgb,
        "mono_xgb": p_mono_xgb,
        "unconstrained_lgb": p_un_lgb,
        "logistic": (p_log_te, p_log_tr_full),
    }


# ----------------------------------------------------------------------------
# builders
# ----------------------------------------------------------------------------
def build_nba():
    print("building NBA alt legs ...", flush=True)
    cols = ["gid", "pid", "date_et", "season", "stat", "mean_stat", "med_stat", "sd_stat",
            "min_mean", "min_sd", "pct_min24", "pct_min20", "p_min_lt24", "p_min_lt20",
            "n_prior", "rest_days", "b2b", "three_in_four", "four_in_six", "five_in_eight",
            "games_last7", "travel_miles", "tz_shift", "opp_b2b", "rest_adv",
            "blowout_proxy", "blowout_rate_prior", "t_blowout_game", "t_garbage_game",
            "spread_proxy_home", "home", "altitude_visitor"]
    for side in ("yes", "no"):
        cs = range(1, 7) if side == "yes" else range(1, 9)
        for c in cs:
            cols += [f"alt_line_{side}_{c}", f"hit_{side}_{c}", f"p_implied_{side}_{c}",
                     f"prior_miss_{side}_{c}"]
    df = pd.read_parquet(os.path.join(OUT, "fs_nba_base.parquet"), columns=cols)
    df = df[np.isfinite(df["mean_stat"]) & np.isfinite(df["sd_stat"]) & (df["sd_stat"] > 0.05)].copy()
    df["stat_code"] = df["stat"].map({"pts": 0, "reb": 1, "ast": 2, "tpm": 3}).fillna(-1).astype(int)
    df["min_cv"] = df["min_sd"] / np.clip(df["min_mean"], 1.0, None)
    df["tz_shift_abs"] = df["tz_shift"].abs()
    pieces = []
    base_cols = ["gid", "pid", "date_et", "season", "stat", "stat_code", "mean_stat", "sd_stat",
                 "min_mean", "min_sd", "min_cv", "pct_min24", "pct_min20", "p_min_lt24",
                 "p_min_lt20", "n_prior", "rest_days", "b2b", "three_in_four", "four_in_six",
                 "five_in_eight", "games_last7", "travel_miles", "tz_shift_abs", "rest_adv",
                 "blowout_proxy", "blowout_rate_prior", "t_garbage_game"]
    for side in ("yes", "no"):
        ssign = 1.0 if side == "yes" else -1.0
        cs = range(1, 7) if side == "yes" else range(1, 9)
        for c in cs:
            al = df[f"alt_line_{side}_{c}"].to_numpy(dtype=float)
            pm = df[f"p_implied_{side}_{c}"].to_numpy(dtype=float)
            hit = df[f"hit_{side}_{c}"].to_numpy(dtype=float)
            prior_miss = df[f"prior_miss_{side}_{c}"].to_numpy(dtype=float)
            mu = df["mean_stat"].to_numpy(dtype=float)
            sd = df["sd_stat"].to_numpy(dtype=float)
            p_yes_raw = 1.0 - stats.norm.cdf((al - mu) / sd)
            p_raw = p_yes_raw if side == "yes" else 1.0 - p_yes_raw
            cushion = ((mu - al) / sd) if side == "yes" else ((al - mu) / sd)
            keep = np.isfinite(al) & np.isfinite(pm) & np.isfinite(hit) & np.isfinite(p_raw)
            keep &= (pm >= 0.80) & (pm <= 0.98)
            if keep.sum() == 0:
                continue
            d = df.loc[keep, base_cols].copy()
            d["sport"] = "NBA"
            d["side"] = side.upper()
            d["market"] = d["stat"].astype(str)
            d["date"] = d["date_et"].astype(str)
            d["gid"] = d["gid"].astype(str)
            d["line"] = al[keep]
            d["alt_k"] = c
            d["hit"] = hit[keep]
            d["p_market"] = pm[keep]
            d["p_raw"] = p_raw[keep]
            d["prior_miss"] = prior_miss[keep]
            d["cushion"] = cushion[keep]
            d["gap_model_market"] = d["p_raw"] - d["p_market"]
            d["side_sign"] = ssign
            d["blowout_mag"] = d["blowout_proxy"]
            d["blowout_rate"] = d["blowout_rate_prior"]
            d["garbage_game"] = d["t_garbage_game"]
            pieces.append(d)
    out = pd.concat(pieces, ignore_index=True)
    out["is_yesNO"] = (out["side"] == "YES").astype(int)
    print(f"  NBA legs: {len(out)}  by side: {out.side.value_counts().to_dict()}  seasons: {out.season.value_counts().to_dict()}", flush=True)
    feats = ["prior_miss", "min_sd", "min_cv", "min_mean", "pct_min24", "pct_min20",
             "p_min_lt24", "p_min_lt20", "cushion", "blowout_mag", "blowout_rate",
             "garbage_game", "b2b", "three_in_four", "four_in_six", "five_in_eight",
             "games_last7", "travel_miles", "tz_shift_abs", "rest_days", "rest_adv",
             "gap_model_market", "n_prior", "stat_code"]
    signs_yes = {"prior_miss": 1, "min_sd": 1, "min_cv": 1, "min_mean": -1,
                 "pct_min24": -1, "pct_min20": -1, "p_min_lt24": 1, "p_min_lt20": 1,
                 "cushion": -1, "blowout_mag": 1, "blowout_rate": 1, "garbage_game": 1,
                 "b2b": 1, "three_in_four": 1, "four_in_six": 1, "five_in_eight": 1,
                 "games_last7": 1, "travel_miles": 1, "tz_shift_abs": 1, "rest_days": -1,
                 "rest_adv": -1, "gap_model_market": 1, "n_prior": -1, "stat_code": 0}
    signs_no = dict(signs_yes)
    for k in ("blowout_mag", "blowout_rate", "garbage_game"):
        signs_no[k] = -1
    return out, feats, {"YES": signs_yes, "NO": signs_no}


def build_nba3pt():
    print("building NBA 3PT rich-feature alt legs ...", flush=True)
    t = pd.read_parquet(os.path.join(OUT, "threep_hist_alt.parquet"))
    # merge rest/B2B features from fs_nba_base player-game rows
    base_cols = ["gid", "pid", "b2b", "rest_days", "three_in_four", "travel_miles",
                 "tz_shift", "rest_adv", "opp_b2b"]
    nb = pd.read_parquet(os.path.join(OUT, "fs_nba_base.parquet"), columns=base_cols)
    nb["gid"] = nb["gid"].astype(str)
    nb["pid"] = nb["pid"].astype(str)
    nb = nb.drop_duplicates(["gid", "pid"])
    t["gid"] = t["gid"].astype(str)
    t["pid"] = t["pid"].astype(str)
    t = t.merge(nb, on=["gid", "pid"], how="left")
    t["date"] = t["date_et"].astype(str)
    t["tz_shift_abs"] = t["tz_shift"].abs()
    t["min_cv"] = t["min_sd"] / np.clip(t["min_mean"], 1.0, None)
    t["cushion"] = np.where(t["side"] == "yes",
                            (t["mean_tpm"] - t["alt_line"]) / np.clip(t["sd_tpm"], 0.05, None),
                            (t["alt_line"] - t["mean_tpm"]) / np.clip(t["sd_tpm"], 0.05, None))
    p_yes_raw = 1.0 - stats.norm.cdf((t["alt_line"] - t["mean_tpm"]) / np.clip(t["sd_tpm"], 0.05, None))
    t["p_raw"] = np.where(t["side"] == "yes", p_yes_raw, 1.0 - p_yes_raw)
    t["p_market"] = t["mkt_alt_pois"].astype(float)
    t["side_sign"] = np.where(t["side"] == "yes", 1.0, -1.0)
    t["gap_model_market"] = t["p_raw"] - t["p_market"]
    keep = np.isfinite(t["p_market"]) & np.isfinite(t["hit"]) & np.isfinite(t["p_raw"])
    keep &= (t["p_market"] >= 0.80) & (t["p_market"] <= 0.98)
    out = t[keep].copy()
    out["sport"] = "NBA_3PT"
    out["side"] = out["side"].astype(str).str.upper()
    out["market"] = "tpm"
    out["gid"] = out["gid"].astype(str)
    out["line"] = out["alt_line"].astype(float)
    out["blowout_mag"] = out["blowout_proxy"]
    out["blowout_rate"] = out["blowout_rate_prior"]
    out["foul36_prior"] = out["foul36_prior"]
    # rebind domain-signed features separately by side in runner using side_sign
    print(f"  NBA_3PT legs: {len(out)}  by side: {out.side.value_counts().to_dict()}  seasons: {out.season.value_counts().to_dict()}", flush=True)
    feats = ["prior_miss", "min_sd", "min_cv", "min_mean", "pct_min20", "pct_min24",
             "p_min_lt20", "p_min_lt24", "cushion", "foul36_prior", "blowout_mag",
             "blowout_rate", "b2b", "rest_days", "three_in_four", "travel_miles",
             "tz_shift_abs", "rest_adv", "gap_model_market", "n_prior"]
    signs = {"prior_miss": 1, "min_sd": 1, "min_cv": 1, "min_mean": -1,
             "pct_min20": -1, "pct_min24": -1, "p_min_lt20": 1, "p_min_lt24": 1,
             "cushion": -1, "foul36_prior": 1, "blowout_mag": 1, "blowout_rate": 1,
             "b2b": 1, "rest_days": -1, "three_in_four": 1, "travel_miles": 1,
             "tz_shift_abs": 1, "rest_adv": -1, "gap_model_market": 1, "n_prior": -1}
    signs_yes = signs
    signs_no = {k: (-v if k in ("foul36_prior", "blowout_mag", "blowout_rate") else v)
                for k, v in signs.items()}
    return out, feats, {"YES": signs_yes, "NO": signs_no}


def build_nhl():
    print("building NHL alt legs ...", flush=True)
    cols = ["gid", "pid", "name", "season", "date", "y_goals", "y_assists", "y_points", "y_sog",
            "toi_prior", "toi_prior3", "pp_toi_prior", "pp_share_prior", "shifts_prior",
            "toi_trend", "pp_share_trend", "player_rest", "rest", "b2b", "three_in_four",
            "travel_km", "tz_shift", "home", "pos_D", "n_prior", "team_gf10", "team_ga10",
            "opp_team_gf10", "opp_team_ga10", "close_p_ml", "close_tot",
            "goal_rate60_prior", "assist_rate60_prior", "point_rate60_prior",
            "sog_rate60_prior"]
    df = pd.read_parquet(os.path.join(OUT, "fs_nhl_dataset.parquet"), columns=cols)
    df["date"] = df["date"].astype(str)
    # exclude Nov 28-29 2026 outcomes from all fitting
    df = df[~df["date"].isin(["2026-11-28", "2026-11-29"])].copy()
    df = df.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    df["gid"] = df["gid"].astype(str)
    df["player_rest"] = pd.to_numeric(df["player_rest"], errors="coerce")
    df["rest"] = pd.to_numeric(df["rest"], errors="coerce")
    df["toi_vol"] = df["toi_trend"].abs()
    df["pp_vol"] = df["pp_share_trend"].abs()
    df["tz_shift_abs"] = pd.to_numeric(df["tz_shift"], errors="coerce").abs()
    df["team_net"] = df["team_gf10"] - df["team_ga10"]
    df["opp_net"] = df["opp_team_gf10"] - df["opp_team_ga10"]
    df["blowout_mag"] = (df["close_p_ml"].astype(float) - 0.5).abs()
    df["blowout_mag"] = df["blowout_mag"].fillna((df["team_net"] - df["opp_net"]).abs() / 6.0)
    df["team_mismatch"] = (df["team_net"] - df["opp_net"]).abs() / 6.0

    # rolling strictly-prior player count mean/sd and miss probabilities
    stat_map = {"goals": "y_goals", "assists": "y_assists",
                "points": "y_points", "sog": "y_sog"}
    k_map = {"goals": [1, 2], "assists": [1, 2, 3],
             "points": [2, 3], "sog": [3, 4, 5]}
    yes_k_map = {"goals": [1], "assists": [1], "points": [1, 2], "sog": [1, 2]}
    grp = df.groupby("pid", sort=False)
    prior_stats = {}
    for st, col in stat_map.items():
        s = df[col].astype(float)
        pm = s.groupby(df["pid"]).transform(lambda x: x.shift(1).rolling(30, min_periods=3).mean())
        ps = s.groupby(df["pid"]).transform(lambda x: x.shift(1).rolling(30, min_periods=3).std())
        prior_stats[st] = (pm, ps)
        for k in sorted(set(k_map[st]) | set(yes_k_map[st])):
            ind = (s >= k).astype(float)
            share = ind.groupby(df["pid"]).transform(lambda x: x.shift(1).rolling(30, min_periods=3).mean())
            prior_stats[(st, k)] = share

    rate_map = {"goals": "goal_rate60_prior", "assists": "assist_rate60_prior",
                "points": "point_rate60_prior", "sog": "sog_rate60_prior"}
    for st in stat_map:
        mu_ = df[rate_map[st]].astype(float).to_numpy() * np.clip(df["toi_prior"].astype(float).to_numpy(), 0, None) / 60.0
        df[f"mu_{st}"] = np.clip(mu_, 1e-5, None)
    # provisional NB2 alpha from first season to prefilter candidate legs cheaply
    aux0 = df[df["season"].astype(str) == "2023-24"]
    alpha0 = {}
    for st in stat_map:
        yv0 = aux0[stat_map[st]].to_numpy(dtype=float)
        mu0 = aux0[f"mu_{st}"].to_numpy(dtype=float)
        ok0 = np.isfinite(yv0) & np.isfinite(mu0)
        if ok0.sum() > 10:
            al = (np.var(yv0[ok0] - mu0[ok0]) - np.mean(mu0[ok0])) / max(np.mean(mu0[ok0]) ** 2, 1e-6)
            alpha0[st] = float(max(al, 0.0))
        else:
            alpha0[st] = 0.0

    pieces = []
    for st, col in stat_map.items():
        count = df[col].to_numpy(dtype=float)
        mu = df[f"mu_{st}"].to_numpy(dtype=float)
        pm, ps = prior_stats[st]
        pm = pm.to_numpy(dtype=float)
        ps = ps.to_numpy(dtype=float)
        ps = np.where(np.isfinite(ps) & (ps > 0.05), ps, np.sqrt(np.clip(pm, 0.2, None)))
        for side, ks in (("no", k_map[st]), ("yes", yes_k_map[st])):
            for k in ks:
                share_ge = prior_stats[(st, k)].to_numpy(dtype=float)
                prior_miss = share_ge if side == "no" else (1.0 - share_ge)
                p_yes_norm = stats.norm.sf((k - 0.5 - pm) / ps)
                p_raw = p_yes_norm if side == "yes" else (1.0 - p_yes_norm)
                # provisional NB2 market proxy for prefiltering/alpha plumbing
                al = alpha0[st]
                if al > 1e-8:
                    r = 1.0 / al
                    prob = r / (r + mu)
                    p_yes0 = stats.nbinom.sf(k - 1, r, prob)
                else:
                    p_yes0 = stats.poisson.sf(k - 1, mu)
                p_est = p_yes0 if side == "yes" else (1.0 - p_yes0)
                hit = (count >= k).astype(float) if side == "yes" else (count < k).astype(float)
                cushion = ((pm - (k - 0.5)) / ps) if side == "yes" else (((k - 0.5) - pm) / ps)
                keep = np.isfinite(hit) & np.isfinite(p_raw) & np.isfinite(p_est)
                keep &= (p_est >= 0.78) & (p_est <= 0.995)
                if keep.sum() == 0:
                    continue
                d = pd.DataFrame({
                    "sport": "NHL", "side": side.upper(), "market": st,
                    "date": df["date"].to_numpy()[keep], "gid": df["gid"].to_numpy()[keep],
                    "season": df["season"].astype(str).to_numpy()[keep],
                    "pid": df["pid"].to_numpy()[keep],
                    "line": float(k - 0.5), "k": int(k),
                    "hit": hit[keep], "mu": mu[keep],
                    "p_raw": p_raw[keep],
                    "prior_miss": prior_miss[keep],
                    "prior_sd": ps[keep], "prior_mean": pm[keep],
                    "cushion": cushion[keep],
                    "toi_vol": df["toi_vol"].to_numpy(dtype=float)[keep],
                    "pp_vol": df["pp_vol"].to_numpy(dtype=float)[keep],
                    "toi_prior": df["toi_prior"].to_numpy(dtype=float)[keep],
                    "toi_prior3": df["toi_prior3"].to_numpy(dtype=float)[keep],
                    "pp_toi_prior": df["pp_toi_prior"].to_numpy(dtype=float)[keep],
                    "pp_share_prior": df["pp_share_prior"].to_numpy(dtype=float)[keep],
                    "shifts_prior": df["shifts_prior"].to_numpy(dtype=float)[keep],
                    "blowout_mag": df["blowout_mag"].to_numpy(dtype=float)[keep],
                    "team_mismatch": df["team_mismatch"].to_numpy(dtype=float)[keep],
                    "b2b": df["b2b"].to_numpy(dtype=float)[keep],
                    "three_in_four": df["three_in_four"].to_numpy(dtype=float)[keep],
                    "travel_km": df["travel_km"].to_numpy(dtype=float)[keep],
                    "player_rest": df["player_rest"].to_numpy(dtype=float)[keep],
                    "rest": df["rest"].to_numpy(dtype=float)[keep],
                    "tz_shift_abs": df["tz_shift_abs"].to_numpy(dtype=float)[keep],
                    "n_prior": df["n_prior"].to_numpy(dtype=float)[keep],
                    "stat_code": float(list(stat_map).index(st)),
                })
                pieces.append(d)
    out = pd.concat(pieces, ignore_index=True)
    # cap very large candidate pools per season x side x stat deterministically
    keep_idx = []
    for _, g in out.groupby(["season", "side", "market"], sort=False):
        if len(g) > 4000:
            keep_idx.append(g.sample(4000, random_state=SEED).index.to_numpy())
        else:
            keep_idx.append(g.index.to_numpy())
    out = out.loc[np.concatenate(keep_idx)].sort_index().reset_index(drop=True)
    out["p_market"] = np.nan  # assigned per fold with train-season alpha
    out["gap_model_market"] = np.nan
    aux_cols = ["season", "date", "y_goals", "y_assists", "y_points", "y_sog"] + \
               [f"mu_{st}" for st in stat_map]
    base_aux = df[aux_cols].copy()
    print(f"  NHL candidate legs (pre-filter): {len(out)}", flush=True)
    feats = ["prior_miss", "prior_sd", "toi_vol", "pp_vol", "toi_prior", "toi_prior3",
             "pp_toi_prior", "pp_share_prior", "shifts_prior", "cushion", "blowout_mag",
             "team_mismatch", "b2b", "three_in_four", "travel_km", "player_rest",
             "rest", "tz_shift_abs", "gap_model_market", "n_prior", "stat_code"]
    signs = {"prior_miss": 1, "prior_sd": 1, "toi_vol": 1, "pp_vol": 1,
             "toi_prior": -1, "toi_prior3": -1, "pp_toi_prior": -1, "pp_share_prior": -1,
             "shifts_prior": -1, "cushion": -1, "blowout_mag": 1, "team_mismatch": 1,
             "b2b": 1, "three_in_four": 1, "travel_km": 1, "player_rest": -1,
             "rest": -1, "tz_shift_abs": 1, "gap_model_market": 1, "n_prior": -1,
             "stat_code": 0}
    signs_yes = signs
    signs_no = {k: (-v if k in ("blowout_mag", "team_mismatch") else v)
                for k, v in signs.items()}
    return out, base_aux, feats, {"YES": signs_yes, "NO": signs_no}


def build_ncaab():
    print("building NCAAB legs ...", flush=True)
    leg = pd.read_parquet(os.path.join(OUT, "ncaab_legs.parquet"))
    gf = pd.read_parquet(os.path.join(OUT, "fs_ncaab_features.parquet"))
    gf["game_id"] = gf["game_id"].astype(str)
    gf["start_utc"] = pd.to_datetime(gf["start_utc"])
    gf = gf.sort_values(["start_utc", "game_id"]).reset_index(drop=True)
    # causal pregame team state from fs_ncaab_features
    state = {}
    rows = []
    for r in gf.itertuples(index=False):
        hid, aid = str(r.home_id), str(r.away_id)
        gdate = r.start_utc.date()
        def prior(tid):
            st = state.get(tid)
            if st is None or st["n"] == 0:
                return dict(n=0, net=0.0, pace=140.0, rest=10.0, b2b=0.0)
            n = st["n"]
            net = st["sum_margin"] / (n + 6.0)
            pace = (st["sum_total"] + 140.0 * 6.0) / (n + 6.0)
            days = (gdate - st["last_date"]).days if st["last_date"] is not None else 10
            rest = min(14.0, max(0.0, float(days)))
            b2b = 1.0 if days <= 1 else 0.0
            return dict(n=n, net=net, pace=pace, rest=rest, b2b=b2b)
        ph = prior(hid); pa = prior(aid)
        rows.append(dict(
            game_id=str(r.game_id), date=str(r.game_day),
            home_rest=ph["rest"], away_rest=pa["rest"],
            min_rest=min(ph["rest"], pa["rest"]),
            rest_diff_abs=abs(ph["rest"] - pa["rest"]),
            b2b_any=max(ph["b2b"], pa["b2b"]),
            team_mismatch=abs(ph["net"] - pa["net"]),
            pace_avg=0.5 * (ph["pace"] + pa["pace"]),
            prior_games_min=min(ph["n"], pa["n"]),
            continuity_min=min(float(r.home_continuity) if pd.notna(r.home_continuity) else 0.4,
                               float(r.away_continuity) if pd.notna(r.away_continuity) else 0.4),
            early=float(bool(r.early)), neutral=float(bool(r.neutral)),
            is_conf=float(bool(r.is_conf)),
            predicted_tempo=float(r.predicted_tempo) if pd.notna(r.predicted_tempo) else 140.0,
        ))
        if bool(r.final) and pd.notna(r.home_score) and pd.notna(r.away_score):
            hs, as_ = float(r.home_score), float(r.away_score)
            margin = hs - as_; total = hs + as_
            for tid, m in ((hid, margin), (aid, -margin)):
                st = state.get(tid)
                if st is None:
                    st = dict(n=0, sum_margin=0.0, sum_total=0.0, last_date=None)
                    state[tid] = st
                st["n"] += 1
                st["sum_margin"] += m
                st["sum_total"] += total
                st["last_date"] = gdate
    gfeat = pd.DataFrame(rows)
    leg["game_id"] = leg["game_id"].astype(str)
    leg = leg.merge(gfeat, on="game_id", how="left")
    leg["date"] = leg["date_str"].astype(str)
    # exclude Nov 28-29 2026 from any fitting
    leg = leg[~leg["date"].isin(["2026-11-28", "2026-11-29"])].copy()
    leg["gid"] = leg["game_id"]
    leg["p_market"] = leg["a"].astype(float)
    leg["p_raw"] = leg["p"].astype(float)
    leg["hit"] = leg["y"].astype(float)
    leg["gap_model_market"] = leg["p_raw"] - leg["p_market"]
    # family-specific domain features
    leg["is_total"] = (leg["family"] == "TOTAL").astype(float)
    leg["is_spread"] = (leg["family"] == "SPREAD").astype(float)
    leg["is_game"] = (leg["family"] == "GAME").astype(float)
    leg["total_tempo"] = np.where(leg["family"] == "TOTAL", leg["predicted_tempo"], 140.0)
    leg["spread_blowout"] = np.where(leg["family"].isin(["SPREAD"]),
                                    np.abs(leg["strike"].astype(float).fillna(0.0)), 0.0)
    leg["blowout_or_mismatch"] = np.where(leg["family"].isin(["SPREAD", "GAME"]),
                                          leg["team_mismatch"].fillna(0.0), 0.0)
    leg["family_code"] = leg["family"].map({"GAME": 0, "SPREAD": 1, "TOTAL": 2}).fillna(0).astype(int)
    leg["is_main_f"] = leg["is_main"].astype(float)
    leg["abs_strike"] = np.abs(leg["strike"].astype(float).fillna(0.0))
    keep = np.isfinite(leg["hit"]) & np.isfinite(leg["p_market"]) & np.isfinite(leg["p_raw"])
    keep &= (leg["p_market"] >= 0.80) & (leg["p_market"] <= 0.98)
    out = leg[keep].copy()
    # keep only finals? check y exists anyway; drop games with final False? keep legs with y graded
    out["sport"] = "NCAAB"
    out["side"] = out["side"].astype(str).str.upper()
    out["market"] = out["family"].astype(str)
    out["season"] = out["split"].astype(str)
    out["line"] = out["strike"].astype(float)
    # domain signed features by side are handled in runner via signs dict
    print(f"  NCAAB legs: {len(out)}  by side: {out.side.value_counts().to_dict()}  splits: {out['split'].value_counts().to_dict()}", flush=True)
    feats = ["gap_model_market", "early", "neutral", "is_conf", "prior_games_min",
             "continuity_min", "min_rest", "rest_diff_abs", "b2b_any",
             "team_mismatch", "blowout_or_mismatch", "spread_blowout",
             "pace_avg", "predicted_tempo", "total_tempo", "is_total", "is_spread",
             "is_game", "is_main_f", "family_code", "abs_strike"]
    signs_base = {"gap_model_market": 1, "early": 1, "neutral": 0, "is_conf": 0,
                  "prior_games_min": -1, "continuity_min": -1, "min_rest": -1,
                  "rest_diff_abs": 1, "b2b_any": 1, "team_mismatch": 0,
                  "blowout_or_mismatch": 1, "spread_blowout": 0, "pace_avg": 0,
                  "predicted_tempo": 0, "total_tempo": -1, "is_total": 0,
                  "is_spread": 0, "is_game": 0, "is_main_f": 0, "family_code": 0,
                  "abs_strike": 0}
    signs_yes = signs_base
    signs_no = dict(signs_base)
    signs_no["blowout_or_mismatch"] = -1
    signs_no["total_tempo"] = 1
    return out, feats, {"YES": signs_yes, "NO": signs_no}, gfeat


# ----------------------------------------------------------------------------
# evaluation
# ----------------------------------------------------------------------------
def compute_oos_metrics(oos, model_cols, cluster_cols, sport, side):
    """OOS model ranking metrics (AUC/Brier/logloss) + pooled calibration."""
    y_miss = 1.0 - oos["hit"].to_numpy(dtype=float)
    rows = []
    p_base = np.clip(1.0 - oos["p_market"].to_numpy(dtype=float), 1e-6, 1 - 1e-6)
    auc_b = float(roc_auc_score(y_miss, p_base)) if len(np.unique(y_miss)) > 1 else np.nan
    rows.append(dict(sport=sport, side=side, model="offset_only", n=int(len(oos)),
                     miss_rate=float(y_miss.mean()), mean_p_miss=float(p_base.mean()),
                     auc=auc_b, brier=float(np.mean((p_base - y_miss) ** 2)),
                     logloss=float(-np.mean(y_miss * np.log(p_base) + (1 - y_miss) * np.log(1 - p_base)))))
    for m in model_cols:
        p = np.clip(oos[m].to_numpy(dtype=float), 1e-6, 1 - 1e-6)
        auc = float(roc_auc_score(y_miss, p)) if len(np.unique(y_miss)) > 1 else np.nan
        brier = float(np.mean((p - y_miss) ** 2))
        ll = float(-np.mean(y_miss * np.log(p) + (1 - y_miss) * np.log(1 - p)))
        # calibration slope/intercept simple logistic on logit p
        rows.append(dict(sport=sport, side=side, model=m, n=int(len(oos)),
                         miss_rate=float(y_miss.mean()), mean_p_miss=float(p.mean()),
                         auc=auc, brier=brier, logloss=ll))
    return rows


def evaluate_model_metrics(oos, model_cols, cluster_cols, sport, side):
    rows = []
    hit = oos["hit"].to_numpy(dtype=float)
    a = oos["p_market"].to_numpy(dtype=float)
    for m in model_cols:
        p_miss = oos[m].to_numpy(dtype=float)
        # higher p_miss = riskier; model predicts miss
        for cutoff, q in ((10, 0.70), (20, 0.80), (30, 0.90)):
            for cname, ccol in cluster_cols.items():
                pass
    return rows


def eval_cutoff(oos, sport, side, model, cutoff, kept_flags_by_fold, cluster_cols, do_parlay=False):
    """Evaluate frozen train-cutoff kept/dropped split on pooled OOS legs."""
    hit = oos["hit"].to_numpy(dtype=float)
    a = oos["p_market"].to_numpy(dtype=float)
    profit = fee_profit(hit, a)
    kept = kept_flags_by_fold
    dropped = ~kept
    res = dict(sport=sport, side=side, model=model, cutoff=cutoff,
               n=int(len(oos)), n_kept=int(kept.sum()), n_dropped=int(dropped.sum()),
               kept_frac=float(kept.mean()), dropped_frac=float(dropped.mean()),
               hit_all=float(hit.mean()), p_all=float(a.mean()),
               hit_kept=float(hit[kept].mean()) if kept.sum() else np.nan,
               p_kept=float(a[kept].mean()) if kept.sum() else np.nan,
               hit_dropped=float(hit[dropped].mean()) if dropped.sum() else np.nan,
               p_dropped=float(a[dropped].mean()) if dropped.sum() else np.nan,
               miss_rate_kept=float(1 - hit[kept].mean()) if kept.sum() else np.nan,
               miss_rate_dropped=float(1 - hit[dropped].mean()) if dropped.sum() else np.nan,
               miss_lift=float((1 - hit[dropped].mean()) / max(1 - hit[kept].mean(), 1e-9)) if kept.sum() and dropped.sum() else np.nan,
               miss_recall_dropped=float(np.sum((1 - hit) * dropped) / max(np.sum(1 - hit), 1)) if dropped.sum() else np.nan,
               profit_per_contract_kept_cents=float(100 * profit[kept].mean()) if kept.sum() else np.nan,
               profit_per_contract_dropped_cents=float(100 * profit[dropped].mean()) if dropped.sum() else np.nan)
    if kept.sum() > 0:
        res["roi_kept_pct"] = float(100 * profit[kept].sum() / max(a[kept].sum(), 1e-9))
    else:
        res["roi_kept_pct"] = np.nan
    if dropped.sum() > 0:
        res["roi_dropped_pct"] = float(100 * profit[dropped].sum() / max(a[dropped].sum(), 1e-9))
    else:
        res["roi_dropped_pct"] = np.nan
    for cname, ccol in cluster_cols.items():
        cl = oos[ccol].astype(str).to_numpy()
        # kept vs dropped
        bt = cluster_bootstrap_table(kept, dropped, hit, a, cl, seed=SEED + cutoff)
        res[f"diff_hit_{cname}"] = bt["diff_hit"]
        res[f"diff_hit_{cname}_lo"] = bt["diff_hit_lo"]
        res[f"diff_hit_{cname}_hi"] = bt["diff_hit_hi"]
        res[f"diff_hit_{cname}_p"] = bt["diff_hit_p"]
        res[f"diff_roi_{cname}"] = bt["diff_roi"] * 100.0
        res[f"diff_roi_{cname}_lo"] = bt["diff_roi_lo"] * 100.0
        res[f"diff_roi_{cname}_hi"] = bt["diff_roi_hi"] * 100.0
        res[f"diff_roi_{cname}_p"] = bt["diff_roi_p"]
        gd = gap_diff_ci(kept, dropped, hit, a, cl, seed=SEED + cutoff + 5)
        res[f"diff_gap_{cname}"] = gd[0]
        res[f"diff_gap_{cname}_lo"] = gd[1]
        res[f"diff_gap_{cname}_hi"] = gd[2]
        res[f"diff_gap_{cname}_p"] = gd[3]
        # kept hit vs p_market gap
        if kept.sum() > 0:
            est, lo, hi, pv = mean_gap_ci(hit[kept], a[kept], cl[kept], seed=SEED + cutoff + 3)
            res[f"gap_kept_{cname}"] = est
            res[f"gap_kept_{cname}_lo"] = lo
            res[f"gap_kept_{cname}_hi"] = hi
            res[f"gap_kept_{cname}_p"] = pv
            # roi kept CI separately (ratio)
            # simple cluster ratio via cluster_bootstrap_table with dropped empty not valid; do custom
            codes, uniq = pd.factorize(pd.Series(cl[kept]), sort=False)
            C = len(uniq)
            rng = np.random.default_rng(SEED + cutoff)
            counts = rng.multinomial(C, np.full(C, 1.0 / C), size=B_BOOT).astype(float)
            sp = np.bincount(codes, weights=profit[kept], minlength=C)
            sa = np.bincount(codes, weights=a[kept], minlength=C)
            boot = (counts @ sp) / np.maximum(counts @ sa, 1e-9)
            res["roi_kept_pct_lo"] = float(100 * np.percentile(boot, 2.5))
            res["roi_kept_pct_hi"] = float(100 * np.percentile(boot, 97.5))
        else:
            for k in ("gap_kept", "gap_kept_lo", "gap_kept_hi", "gap_kept_p",
                      "roi_kept_pct_lo", "roi_kept_pct_hi"):
                res[f"{k}_{cname}"] = np.nan
        # parlay survival (primary model only to keep runtime bounded)
        for L in ((20, 40) if do_parlay else ()):
            if kept.sum() > 0 and dropped.sum() > 0 and len(oos) >= L:
                ps = stack_survival_with_ci(oos, kept, ccol, L, n_draws=1200,
                                            seed=SEED + L + cutoff)
                res[f"surv{L}_all"] = ps["surv_all"]
                res[f"surv{L}_kept"] = ps["surv_kept"]
                res[f"surv{L}_all_indep"] = ps["surv_all_indep"]
                res[f"surv{L}_kept_indep"] = ps["surv_kept_indep"]
                res[f"surv{L}_diff_indep"] = ps["diff_indep"]
                res[f"surv{L}_diff_lo"] = ps["diff_lo"]
                res[f"surv{L}_diff_hi"] = ps["diff_hi"]
            else:
                for k in ("surv_all", "surv_kept", "surv_all_indep", "surv_kept_indep",
                          "surv_diff_indep", "surv_diff_lo", "surv_diff_hi"):
                    res[f"{k}{L}"] = np.nan
    return res


def main():
    t0 = time.time()
    all_cutoffs = []
    all_models = []
    all_folds = []
    build_summary = {}

    # ---------------- NBA ----------------
    nba, nba_feats, nba_signs = build_nba()
    build_summary["NBA"] = dict(n=int(len(nba)), by_side=nba.side.value_counts().to_dict(),
                                by_season=nba.season.value_counts().to_dict())
    folds_nba = [("2024-25", ["2023-24"]), ("2025-26", ["2023-24", "2024-25"])]
    # ---------------- NBA_3PT ----------------
    nba3, nba3_feats, nba3_signs = build_nba3pt()
    build_summary["NBA_3PT"] = dict(n=int(len(nba3)), by_side=nba3.side.value_counts().to_dict(),
                                    by_season=nba3.season.value_counts().to_dict())
    folds_nba3 = [("2024-25", ["2023-24"]), ("2025-26", ["2023-24", "2024-25"])]
    # ---------------- NHL ----------------
    nhl, nhl_aux, nhl_feats, nhl_signs = build_nhl()
    build_summary["NHL"] = dict(candidates=int(len(nhl)),
                                by_side=nhl.side.value_counts().to_dict(),
                                by_season=nhl.season.value_counts().to_dict())
    folds_nhl = [("2024-25", ["2023-24"]), ("2025-26", ["2023-24", "2024-25"]),
                 ("2026-27", ["2023-24", "2024-25", "2025-26"])]
    # ---------------- NCAAB ----------------
    ncaab, ncaab_feats, ncaab_signs, _ = build_ncaab()
    build_summary["NCAAB"] = dict(n=int(len(ncaab)), by_side=ncaab.side.value_counts().to_dict(),
                                  by_split=ncaab["split"].value_counts().to_dict())
    folds_ncaab = [("FWD", ["NOV"])]

    sport_jobs = [
        ("NBA", nba, nba_feats, nba_signs, folds_nba, 60000, None),
        ("NBA_3PT", nba3, nba3_feats, nba3_signs, folds_nba3, 40000, None),
        ("NHL", nhl, nhl_feats, nhl_signs, folds_nhl, 50000, nhl_aux),
        ("NCAAB", ncaab, ncaab_feats, ncaab_signs, folds_ncaab, 30000, None),
    ]

    for sport, data, feats, signs_by_side, folds, max_train, aux in sport_jobs:
        for side in ("YES", "NO"):
            dside = data[data["side"] == side].copy()
            if len(dside) == 0:
                continue
            signs = signs_by_side[side]
            oos_parts = []
            fold_cutoff_info = []
            for test_season, train_seasons in folds:
                if sport == "NHL":
                    # fit NB2 alpha per stat on training seasons using aux player-game rows
                    tr_mask = aux["season"].isin(train_seasons) & ~aux["date"].isin(["2026-11-28", "2026-11-29"])
                    aux_tr = aux[tr_mask]
                    alpha_map = {}
                    for st in ("goals", "assists", "points", "sog"):
                        ycol = {"goals": "y_goals", "assists": "y_assists",
                                "points": "y_points", "sog": "y_sog"}[st]
                        mu = np.clip(aux_tr[f"mu_{st}"].to_numpy(dtype=float), 1e-5, None)
                        yv = aux_tr[ycol].to_numpy(dtype=float)
                        ok = np.isfinite(yv) & np.isfinite(mu)
                        if ok.sum() > 10:
                            al = (np.var(yv[ok] - mu[ok]) - np.mean(mu[ok])) / max(np.mean(mu[ok]) ** 2, 1e-6)
                            alpha_map[st] = float(max(al, 0.0))
                        else:
                            alpha_map[st] = 0.0
                    def attach_pm(df):
                        df = df.copy()
                        p_yes = np.empty(len(df), dtype=float)
                        for st in ("goals", "assists", "points", "sog"):
                            m = (df["market"] == st).to_numpy()
                            if m.sum() == 0:
                                continue
                            mu = np.clip(df.loc[m, "mu"].to_numpy(dtype=float), 1e-5, None)
                            k = df.loc[m, "k"].to_numpy(dtype=float)
                            al = alpha_map[st]
                            if al > 1e-8:
                                r = 1.0 / al
                                prob = r / (r + mu)
                                py = stats.nbinom.sf(k - 1, r, prob)
                            else:
                                py = stats.poisson.sf(k - 1, mu)
                            p_yes[m] = py
                        df["p_market"] = np.where(df["side"] == "YES", p_yes, 1.0 - p_yes)
                        df["gap_model_market"] = df["p_raw"] - df["p_market"]
                        keep = np.isfinite(df["p_market"]) & np.isfinite(df["p_raw"]) & np.isfinite(df["hit"])
                        keep &= (df["p_market"] >= 0.80) & (df["p_market"] <= 0.98)
                        return df[keep].copy()
                    tr = attach_pm(dside[dside["season"].isin(train_seasons)])
                    te = attach_pm(dside[dside["season"] == test_season])
                else:
                    tr = dside[dside["season"].isin(train_seasons)].copy()
                    te = dside[dside["season"] == test_season].copy()
                # exclude Nov 28-29 2026 from any fitting
                if "date" in tr.columns:
                    tr = tr[~tr["date"].astype(str).isin(["2026-11-28", "2026-11-29"])]
                    te = te[~te["date"].astype(str).isin(["2026-11-28", "2026-11-29"])]
                if len(tr) < 100 or len(te) < 30 or tr["hit"].nunique() < 2:
                    print(f"  skip {sport} {side} {test_season}: tr={len(tr)} te={len(te)}", flush=True)
                    continue
                print(f"  fit {sport} {side} test={test_season} train={train_seasons} tr={len(tr)} te={len(te)}", flush=True)
                preds = fit_models(tr, te, feats, signs, max_train=max_train,
                                   seed=SEED + len(tr) + len(te))
                # tr predictions for cutoff freezing
                for m, (p_te, p_tr) in preds.items():
                    tr[f"pred_{m}"] = p_tr
                    te[f"pred_{m}"] = p_te
                # freeze cutoffs on training seasons risk quantiles
                for m in preds:
                    qs = np.nanquantile(tr[f"pred_{m}"].to_numpy(dtype=float), [0.70, 0.80, 0.90])
                    for cutoff, q in zip((10, 20, 30), qs):
                        col = f"kept_{m}_{cutoff}"
                        te[col] = (te[f"pred_{m}"].to_numpy(dtype=float) <= q).astype(float)
                        fold_cutoff_info.append(dict(sport=sport, side=side, model=m,
                                                     test_season=test_season, cutoff=cutoff,
                                                     train_q=float(q),
                                                     oos_dropped_frac=float(1 - te[col].mean()),
                                                     oos_kept_n=int(te[col].sum()),
                                                     oos_n=int(len(te))))
                oos_parts.append(te)
                for rs in [dict(sport=sport, side=side, test_season=test_season,
                                n_train=int(len(tr)), n_test=int(len(te)),
                                hit_train=float(tr["hit"].mean()),
                                p_train=float(tr["p_market"].mean()),
                                hit_test=float(te["hit"].mean()),
                                p_test=float(te["p_market"].mean()),
                                alpha=(alpha_map if sport == "NHL" else None))]:
                    all_folds.append(rs)
            if not oos_parts:
                continue
            oos = pd.concat(oos_parts, ignore_index=True)
            model_cols = [f"pred_{m}" for m in ("mono_lgb", "mono_xgb", "unconstrained_lgb", "logistic")]
            # model ranking metrics
            mr = compute_oos_metrics(oos, model_cols, {"game": "gid", "date": "date"}, sport, side)
            for r in mr:
                r["model"] = r["model"].replace("pred_", "")
            all_models.extend(mr)
            # cutoff evaluations for each model
            for m in ("mono_lgb", "mono_xgb", "unconstrained_lgb", "logistic"):
                for cutoff in (10, 20, 30):
                    kept = oos[f"kept_{m}_{cutoff}"].to_numpy(dtype=float) > 0.5
                    if kept.sum() < 10 or (~kept).sum() < 5:
                        continue
                    res = eval_cutoff(oos, sport, side, m, cutoff, kept,
                                      {"game": "gid", "date": "date"},
                                      do_parlay=(m == "mono_lgb"))
                    # test-rank sensitivity for primary model (drop exact top x% on pooled OOS)
                    if m == "mono_lgb":
                        p = oos[f"pred_{m}"].to_numpy(dtype=float)
                        thr = np.nanquantile(p, 1 - cutoff / 100.0)
                        kept_rank = p <= thr
                        res["rank_kept_frac"] = float(kept_rank.mean())
                        res["rank_hit_kept"] = float(oos["hit"].to_numpy()[kept_rank].mean())
                        res["rank_roi_kept_pct"] = float(
                            100 * fee_profit(oos["hit"].to_numpy(), oos["p_market"].to_numpy())[kept_rank].sum() /
                            max(oos["p_market"].to_numpy()[kept_rank].sum(), 1e-9))
                    all_cutoffs.append(res)
            # persist pooled OOS predictions for primary model compactly for reproducibility
            keep_cols = ["sport", "side", "season", "date", "gid", "market", "line", "hit",
                         "p_market", "p_raw"] + [f"pred_{m}" for m in
                         ("mono_lgb", "mono_xgb", "unconstrained_lgb", "logistic")] + \
                        [f"kept_mono_lgb_{c}" for c in (10, 20, 30)]
            oos[[c for c in keep_cols if c in oos.columns]].to_parquet(
                os.path.join(OUT, f"fbq002_oos_{sport}_{side}.parquet"), index=False)
            print(f"  done {sport} {side}: oos={len(oos)} hit={oos.hit.mean():.4f} models={len(mr)} cutoffs={len(all_cutoffs)}", flush=True)

    cut_df = pd.DataFrame(all_cutoffs)
    mod_df = pd.DataFrame(all_models)
    fold_df = pd.DataFrame(all_folds)

    # multiplicity across primary model tests (NBA, NHL, NCAAB x side x cutoff)
    primary_mask = (cut_df["model"] == "mono_lgb") & (cut_df["sport"].isin(["NBA", "NHL", "NCAAB"]))
    for metric in ("hit", "roi", "gap"):
        col = f"diff_{metric}_game_p"
        cut_df[f"q_bh_{metric}"] = np.nan
        cut_df[f"q_holm_{metric}"] = np.nan
        sub = cut_df.loc[primary_mask].copy()
        cut_df.loc[primary_mask, f"q_bh_{metric}"] = bh_adjust(sub[col].to_numpy())
        cut_df.loc[primary_mask, f"q_holm_{metric}"] = holm_adjust(sub[col].to_numpy())
    # secondary NBA_3PT multiplicity
    sec_mask = (cut_df["model"] == "mono_lgb") & (cut_df["sport"] == "NBA_3PT")
    for metric in ("hit", "roi", "gap"):
        col = f"diff_{metric}_game_p"
        sub = cut_df.loc[sec_mask].copy()
        cut_df.loc[sec_mask, f"q_bh_{metric}"] = bh_adjust(sub[col].to_numpy())
        cut_df.loc[sec_mask, f"q_holm_{metric}"] = holm_adjust(sub[col].to_numpy())

    cut_df.to_csv(os.path.join(OUT, "fbq002_cutoff_results.csv"), index=False)
    mod_df.to_csv(os.path.join(OUT, "fbq002_model_metrics.csv"), index=False)
    fold_df.to_csv(os.path.join(OUT, "fbq002_folds.csv"), index=False)
    pd.DataFrame(fold_cutoff_info).to_csv(os.path.join(OUT, "fbq002_fold_cutoffs.csv"), index=False)

    # concise JSON summary
    def clean_rec(r):
        return {k: (None if isinstance(v, float) and not np.isfinite(v) else
                    (float(v) if isinstance(v, (np.floating, np.integer)) else v))
                for k, v in r.items()}
    prim = cut_df[(cut_df["model"] == "mono_lgb") & (cut_df["sport"].isin(["NBA", "NHL", "NCAAB"]))]
    summary = dict(
        study="FBQ-002 monotonic tail-risk classifiers",
        generated=time.strftime("%Y-%m-%d %H:%M:%S"),
        runtime_sec=round(time.time() - t0, 1),
        data_summary=build_summary,
        folds=[clean_rec(r) for r in fold_df.to_dict("records")],
        model_metrics=[clean_rec(r) for r in mod_df.to_dict("records")],
        primary_cutoff_results=[clean_rec(r) for r in prim.to_dict("records")],
        all_cutoff_results=[clean_rec(r) for r in cut_df.to_dict("records")],
        methodology=dict(
            band="0.80 <= p_market <= 0.98 (p_raw fallback only if p_market missing)",
            fee_profit="y - a - 0.07*a*(1-a) where a=p_market proxy",
            roi="100 * sum(profit)/sum(a)",
            base_margin="logit(1-p_market)",
            bootstrap="paired cluster bootstrap B=1000, game and date clusters",
            multiplicity="BH and Holm across NBA/NHL/NCAAB x side x cutoff for mono_lgb; NBA_3PT separate",
            nhl_note="NHL has no historical alt asks; p_market is an NB2 prior-model proxy (not executable)",
            nba_note="NBA p_market is Poisson-translated closing fair (not actual alt ask)",
            ncaab_note="NCAAB is Nov 2026 train -> Dec 2026 forward test; Nov 28-29 absent/excluded",
        ),
    )
    with open(os.path.join(OUT, "fbq002_monotonic_tail_risk.json"), "w") as f:
        json.dump(summary, f, indent=2, default=str)
    print("DONE", round(time.time() - t0, 1), "s; primary rows", len(prim), flush=True)


if __name__ == "__main__":
    main()
