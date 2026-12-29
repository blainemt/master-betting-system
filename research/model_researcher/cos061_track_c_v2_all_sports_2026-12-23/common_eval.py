"""Shared strictly leak-free evaluation, calibration, bootstrap, and fee utilities
for CoS-061 Track C v2 (NBA, NHL, NFL).
"""
import math
import resource
from decimal import Decimal, ROUND_CEILING
import numpy as np
import pandas as pd
from scipy.optimize import minimize

SEED = 20261223
BOOT_B = 2000


def peak_rss_mb() -> float:
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 2)


def clip_p(p, eps=1e-4):
    return np.clip(np.asarray(p, dtype=np.float64), eps, 1.0 - eps)


def logit(p):
    p = clip_p(p)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, dtype=np.float64), -20.0, 20.0)
    return 1.0 / (1.0 + np.exp(-z))


def brier_vec(p, y):
    return (np.asarray(p, dtype=np.float64) - np.asarray(y, dtype=np.float64)) ** 2


def ll_vec(p, y):
    p = clip_p(p)
    y = np.asarray(y, dtype=np.float64)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def kalshi_ceil_fee_scalar(ask: float) -> float:
    d = Decimal(str(round(float(ask), 6)))
    raw = Decimal("7") * d * (Decimal("1") - d)
    cents = raw.to_integral_value(rounding=ROUND_CEILING)
    return float(cents / Decimal("100"))


def kalshi_ceil_fee_vec(ask_arr) -> np.ndarray:
    arr = np.asarray(ask_arr, dtype=np.float64)
    uniq, inv = np.unique(np.round(arr, 6), return_inverse=True)
    fees = np.array([kalshi_ceil_fee_scalar(u) for u in uniq], dtype=np.float64)
    return fees[inv]


def kalshi_cont_fee_vec(ask_arr) -> np.ndarray:
    arr = np.asarray(ask_arr, dtype=np.float64)
    return 0.07 * arr * (1.0 - arr)


def fit_b1_recal(b1_tr, y_tr, l2=1e-3):
    """Fit B1_recal = sigmoid(a + b_mkt * logit(B1)) strictly on training fold."""
    lm = logit(b1_tr)
    y = np.asarray(y_tr, dtype=np.float64)
    X = np.column_stack([np.ones(len(lm)), lm])

    def obj(w):
        p = sigmoid(X @ w)
        loss = -np.mean(y * np.log(clip_p(p)) + (1.0 - y) * np.log(clip_p(1.0 - p)))
        reg = 0.5 * l2 * ((w[0] ** 2) + ((w[1] - 1.0) ** 2)) / len(y)
        grad = (X.T @ (p - y)) / len(y)
        grad[0] += (l2 / len(y)) * w[0]
        grad[1] += (l2 / len(y)) * (w[1] - 1.0)
        return loss + reg, grad

    res = minimize(obj, np.array([0.0, 1.0]), jac=True, method="L-BFGS-B")
    return res.x


def pred_b1_recal(w, b1):
    lm = logit(b1)
    return sigmoid(w[0] + w[1] * lm)


def fit_b1_recal_plus_model(b1_tr, p_mod_tr, y_tr, l2_res=10.0):
    """Fit B1_recal + TrackC = sigmoid(a + b_mkt * logit(B1) + b_res * (logit(p_mod) - logit(B1)))
    strictly on training fold. Mild L2 on b_res prevents overfitting noisy tails.
    """
    lm = logit(b1_tr)
    diff = logit(p_mod_tr) - lm
    y = np.asarray(y_tr, dtype=np.float64)
    X = np.column_stack([np.ones(len(lm)), lm, diff])

    def obj(w):
        p = sigmoid(X @ w)
        loss = -np.mean(y * np.log(clip_p(p)) + (1.0 - y) * np.log(clip_p(1.0 - p)))
        reg = 0.5 * l2_res * (w[2] ** 2) / len(y)
        grad = (X.T @ (p - y)) / len(y)
        grad[2] += (l2_res / len(y)) * w[2]
        return loss + reg, grad

    res = minimize(obj, np.array([0.0, 1.0, 0.0]), jac=True, method="L-BFGS-B")
    return res.x


def pred_b1_recal_plus_model(w, b1, p_mod):
    lm = logit(b1)
    diff = logit(p_mod) - lm
    return sigmoid(w[0] + w[1] * lm + w[2] * diff)


def fit_per_market_calibrators(df_tr, market_col, b1_col, p_mod_col, y_col, l2_res=10.0):
    """Fit B1_recal and B1_recal + TrackC strictly per market on df_tr."""
    cal = {}
    for mkt, sub in df_tr.groupby(market_col):
        w_b1 = fit_b1_recal(sub[b1_col].values, sub[y_col].values)
        w_comb = fit_b1_recal_plus_model(sub[b1_col].values, sub[p_mod_col].values, sub[y_col].values, l2_res=l2_res)
        cal[str(mkt)] = {
            "w_b1": w_b1.tolist(),
            "w_comb": w_comb.tolist(),
            "n_tr": int(len(sub)),
        }
    return cal


def apply_per_market_calibrators(df, market_col, b1_col, p_mod_col, cal):
    p_b1_recal = np.empty(len(df), dtype=np.float64)
    p_comb = np.empty(len(df), dtype=np.float64)
    for mkt, idx in df.groupby(market_col).groups.items():
        c = cal[str(mkt)]
        b1 = df.loc[idx, b1_col].values
        pm = df.loc[idx, p_mod_col].values
        p_b1_recal[idx] = pred_b1_recal(np.array(c["w_b1"]), b1)
        p_comb[idx] = pred_b1_recal_plus_model(np.array(c["w_comb"]), b1, pm)
    return p_b1_recal, p_comb


def cluster_boot_diff(loss_a, loss_b, clusters, B=BOOT_B, seed=SEED):
    """Paired cluster bootstrap for mean(loss_a - loss_b). Negative = A better than B.
    One-sided p-value for H1: delta < 0 (improvement). Also returns two-sided p.
    """
    diff = np.asarray(loss_a, dtype=np.float64) - np.asarray(loss_b, dtype=np.float64)
    s = pd.DataFrame({"c": clusters, "d": diff}).groupby("c", sort=False)["d"].agg(["sum", "count"])
    sums = s["sum"].values
    cnts = s["count"].values
    G = len(sums)
    n = int(cnts.sum())
    if n == 0 or G < 5:
        return {"delta": 0.0, "ci_lo": 0.0, "ci_hi": 0.0, "p_one": 1.0, "n": n, "n_clusters": G}
    pt = float(sums.sum() / n)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    boot = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_one = float((np.sum(boot >= 0.0) + 1) / (B + 1))
    return {
        "delta": round(pt, 6),
        "ci_lo": round(float(lo), 6),
        "ci_hi": round(float(hi), 6),
        "p_one": round(p_one, 5),
        "n": n,
        "n_clusters": G,
    }


def cluster_boot_roi(profits, stakes, clusters, B=BOOT_B, seed=SEED):
    """Cluster bootstrap for ROI = sum(profit) / sum(stake)."""
    prof = np.asarray(profits, dtype=np.float64)
    stk = np.asarray(stakes, dtype=np.float64)
    if len(prof) == 0 or stk.sum() <= 0:
        return {"n": 0, "n_clusters": 0, "roi": None, "ci_lo": None, "ci_hi": None, "p_gt0": 1.0}
    df = pd.DataFrame({"c": clusters, "p": prof, "s": stk}).groupby("c", sort=False).agg(p=("p", "sum"), s=("s", "sum"))
    ps = df["p"].values
    ss = df["s"].values
    G = len(ps)
    pt = float(ps.sum() / ss.sum())
    if G < 5:
        return {"n": int(len(prof)), "n_clusters": G, "roi": round(pt, 5), "ci_lo": None, "ci_hi": None, "p_gt0": 1.0}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    boot = ps[idx].sum(axis=1) / np.maximum(ss[idx].sum(axis=1), 1e-9)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_gt0 = float((np.sum(boot <= 0.0) + 1) / (B + 1))
    return {
        "n": int(len(prof)),
        "n_clusters": G,
        "roi": round(pt, 5),
        "ci_lo": round(float(lo), 5),
        "ci_hi": round(float(hi), 5),
        "p_gt0": round(p_gt0, 5),
    }


def eval_pair(p_cand, p_ref, y, game_clusters, date_clusters, B=BOOT_B, seed=SEED):
    ba = brier_vec(p_cand, y)
    bb = brier_vec(p_ref, y)
    la = ll_vec(p_cand, y)
    lb = ll_vec(p_ref, y)
    return {
        "cand_brier": round(float(ba.mean()), 6),
        "ref_brier": round(float(bb.mean()), 6),
        "cand_ll": round(float(la.mean()), 6),
        "ref_ll": round(float(lb.mean()), 6),
        "brier_game": cluster_boot_diff(ba, bb, game_clusters, B=B, seed=seed),
        "brier_date": cluster_boot_diff(ba, bb, date_clusters, B=B, seed=seed + 1),
        "ll_game": cluster_boot_diff(la, lb, game_clusters, B=B, seed=seed + 2),
        "ll_date": cluster_boot_diff(la, lb, date_clusters, B=B, seed=seed + 3),
    }


def adjust_bh_holm(pvals_dict: dict) -> dict:
    """Given {key: p_raw}, return {key: {p_raw, p_bh, p_holm}}."""
    keys = list(pvals_dict.keys())
    m = len(keys)
    if m == 0:
        return {}
    p = np.array([float(pvals_dict[k]) for k in keys], dtype=np.float64)
    order = np.argsort(p)
    # Holm
    p_holm = np.empty(m, dtype=np.float64)
    running = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, p[i] * (m - rank))
        running = max(running, val)
        p_holm[i] = running
    # BH
    p_bh = np.empty(m, dtype=np.float64)
    running = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        val = min(1.0, p[i] * m / (rank + 1))
        running = min(running, val)
        p_bh[i] = running
    return {
        k: {"p_raw": round(float(p[i]), 5), "p_bh": round(float(p_bh[i]), 5), "p_holm": round(float(p_holm[i]), 5)}
        for i, k in enumerate(keys)
    }
