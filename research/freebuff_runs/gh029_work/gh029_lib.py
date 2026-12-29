#!/usr/bin/env python3
"""GH-029 shared helpers: bootstrap, multiplicity, blend fit, panel loader."""
import os
import math
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

WORK = "/workspace/master-betting/research/freebuff_runs/gh029_work"
SPORTS = ["NBA", "NFL", "NHL"]
TRAIN_SEASONS = ["2023-24", "2024-25", "2025-26"]
FOLDS = [
    ("F1_2024-25", ["2023-24"], "2024-25"),
    ("F2_2025-26", ["2023-24", "2024-25"], "2025-26"),
]
THRESHOLDS = [0.0, 0.01, 0.02, 0.03, 0.05]
B = 1000
SEED = 20261227


def _codes(clusters):
    codes, uniq = pd.factorize(pd.Series(clusters, dtype="object"), sort=False)
    return codes, len(uniq)


def boot_mean(vals, clusters, B=B, seed=SEED):
    vals = np.asarray(vals, dtype=float)
    clusters = np.asarray(clusters, dtype=object)
    ok = np.isfinite(vals)
    if ok.sum() == 0:
        return None
    vals = vals[ok]
    clusters = clusters[ok]
    codes, k = _codes(clusters)
    sums = np.bincount(codes, weights=vals)
    cnts = np.bincount(codes).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    bm = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bm, [2.5, 97.5])
    p = 2.0 * min(float((bm <= 0).mean()), float((bm >= 0).mean()))
    return dict(mean=float(vals.mean()), ci_lo=float(lo), ci_hi=float(hi),
                p=float(min(1.0, p)), n=int(len(vals)), n_clusters=int(k))


def boot_slope(x, y, clusters, B=B, seed=SEED):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    clusters = np.asarray(clusters, dtype=object)
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 3:
        return None
    x, y, clusters = x[ok], y[ok], clusters[ok]
    codes, k = _codes(clusters)
    n = np.bincount(codes).astype(float)
    sx = np.bincount(codes, weights=x)
    sy = np.bincount(codes, weights=y)
    sxy = np.bincount(codes, weights=x * y)
    sx2 = np.bincount(codes, weights=x * x)
    N = n.sum()
    slope0 = (N * sxy.sum() - sx.sum() * sy.sum()) / (N * sx2.sum() - sx.sum() ** 2)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    Nb = n[idx].sum(axis=1)
    SX = sx[idx].sum(axis=1)
    SY = sy[idx].sum(axis=1)
    SXY = sxy[idx].sum(axis=1)
    SX2 = sx2[idx].sum(axis=1)
    den = Nb * SX2 - SX ** 2
    bsl = np.where(den > 0, (Nb * SXY - SX * SY) / den, np.nan)
    bsl = bsl[np.isfinite(bsl)]
    lo, hi = np.percentile(bsl, [2.5, 97.5])
    p_slope0 = 2.0 * min(float((bsl <= 0).mean()), float((bsl >= 0).mean()))
    p_rev0 = 2.0 * min(float((bsl <= 1).mean()), float((bsl >= 1).mean()))
    rev = 1.0 - slope0
    return dict(slope=float(slope0), reversion=float(rev),
                slope_ci_lo=float(lo), slope_ci_hi=float(hi),
                reversion_ci_lo=float(1.0 - hi), reversion_ci_hi=float(1.0 - lo),
                p_slope0=float(min(1.0, p_slope0)),
                p_reversion0=float(min(1.0, p_rev0)),
                n=int(len(x)), n_clusters=int(k))


def boot_gate_lift(metric, gate_mask, base_mask, clusters, B=B, seed=SEED):
    metric = np.asarray(metric, dtype=float)
    gate = np.asarray(gate_mask, dtype=bool)
    base = np.asarray(base_mask, dtype=bool)
    clusters = np.asarray(clusters, dtype=object)
    ok = base & np.isfinite(metric)
    if ok.sum() == 0:
        return None
    base = ok
    gate = gate & base
    if gate.sum() == 0:
        return dict(n_base=int(base.sum()), n_gate=0, n_clusters=0,
                    mean_base=float(metric[base].mean()), mean_gate=None,
                    lift=None, ci_lo=None, ci_hi=None, p=1.0)
    codes, k = _codes(clusters[base])
    m = metric[base]
    g = gate[base].astype(float)
    b = np.ones(base.sum(), dtype=float)
    sg = np.bincount(codes, weights=m * g)
    cg = np.bincount(codes, weights=g)
    sb = np.bincount(codes, weights=m * b)
    cb = np.bincount(codes, weights=b)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    NG = cg[idx].sum(axis=1)
    NB = cb[idx].sum(axis=1)
    MG = sg[idx].sum(axis=1)
    MB = sb[idx].sum(axis=1)
    diff = np.where(NG > 0, MG / np.where(NG > 0, NG, 1) - MB / NB, np.nan)
    diff = diff[np.isfinite(diff)]
    if len(diff) == 0:
        return None
    lo, hi = np.percentile(diff, [2.5, 97.5])
    p = 2.0 * min(float((diff <= 0).mean()), float((diff >= 0).mean()))
    return dict(n_base=int(base.sum()), n_gate=int(gate.sum()), n_clusters=int(k),
                mean_base=float(m.mean()), mean_gate=float(m[g > 0].mean()),
                lift=float(m[g > 0].mean() - m.mean()),
                ci_lo=float(lo), ci_hi=float(hi), p=float(min(1.0, p)))


def boot_group_diff(metric, mask_a, mask_b, clusters, B=B, seed=SEED):
    metric = np.asarray(metric, dtype=float)
    ma = np.asarray(mask_a, dtype=bool)
    mb = np.asarray(mask_b, dtype=bool)
    clusters = np.asarray(clusters, dtype=object)
    ok = (ma | mb) & np.isfinite(metric)
    ma = ma & ok
    mb = mb & ok
    if ma.sum() == 0 or mb.sum() == 0:
        return None
    codes_all, kk = _codes(clusters[ok])
    sa = np.bincount(codes_all, weights=metric[ok] * ma[ok])
    ca = np.bincount(codes_all, weights=ma[ok].astype(float))
    sb = np.bincount(codes_all, weights=metric[ok] * mb[ok])
    cb = np.bincount(codes_all, weights=mb[ok].astype(float))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, kk, size=(B, kk))
    NA = ca[idx].sum(axis=1)
    NB = cb[idx].sum(axis=1)
    valid = (NA > 0) & (NB > 0)
    diff = (sa[idx].sum(axis=1)[valid] / NA[valid]) - (sb[idx].sum(axis=1)[valid] / NB[valid])
    lo, hi = np.percentile(diff, [2.5, 97.5])
    p = 2.0 * min(float((diff <= 0).mean()), float((diff >= 0).mean()))
    return dict(mean_a=float(metric[ma].mean()), mean_b=float(metric[mb].mean()),
                diff=float(metric[ma].mean() - metric[mb].mean()),
                ci_lo=float(lo), ci_hi=float(hi), p=float(min(1.0, p)),
                n_a=int(ma.sum()), n_b=int(mb.sum()))


def add_multiplicity(records):
    if not records:
        return []
    df = pd.DataFrame(records)
    df["q_bh"] = np.nan
    df["p_holm"] = np.nan
    for fam, g in df.groupby("family", sort=False):
        p = g["p_event"].fillna(1.0).astype(float).values
        m = len(p)
        order = np.argsort(p, kind="mergesort")
        ps = p[order]
        ranks = np.arange(1, m + 1)
        q_s = ps * m / ranks
        q_s = np.minimum.accumulate(q_s[::-1])[::-1]
        q_s = np.minimum(q_s, 1.0)
        h_s = np.maximum.accumulate(ps * (m - np.arange(m)))
        h_s = np.minimum(h_s, 1.0)
        q = np.empty(m)
        holm = np.empty(m)
        q[order] = q_s
        holm[order] = h_s
        df.loc[g.index, "q_bh"] = q
        df.loc[g.index, "p_holm"] = holm
    return df.to_dict(orient="records")


def zprep(df):
    zc = logit(np.clip(df["cons"].to_numpy(float), 1e-4, 1 - 1e-4))
    zb = logit(np.clip(df["pnv"].to_numpy(float), 1e-4, 1 - 1e-4))
    return zc, zb - zc


def fit_const(y, zc, dz):
    def loss(a):
        w = expit(a[0])
        z = zc + w * dz
        return float(np.mean(np.logaddexp(0.0, z) - y * z))
    r = minimize(loss, [0.0], method="BFGS")
    a = float(r.x[0])
    return dict(a=a, w=float(expit(a)), loss=float(r.fun), converged=bool(r.success))


def fit_eta(y, zc, dz, x):
    def fg(a):
        eta = a[0] + a[1] * x
        w = expit(eta)
        z = zc + w * dz
        p = expit(z)
        l = float(np.mean(np.logaddexp(0.0, z) - y * z))
        g = (p - y) * dz * w * (1.0 - w)
        return l, np.array([g.mean(), (g * x).mean()])
    r = minimize(fg, [0.0, 0.0], jac=True, method="L-BFGS-B")
    return dict(a=float(r.x[0]), b=float(r.x[1]), loss=float(r.fun),
                converged=bool(r.success), w0=float(expit(r.x[0])))


def fit_age_stale(y, zc, dz, stale):
    def fg(a):
        w = expit(a[0] + a[1] * stale)
        z = zc + w * dz
        p = expit(z)
        l = float(np.mean(np.logaddexp(0.0, z) - y * z))
        g = (p - y) * dz * w * (1.0 - w)
        return l, np.array([g.mean(), (g * stale).mean()])
    r = minimize(fg, [0.0, 0.0], jac=True, method="L-BFGS-B")
    return dict(a=float(r.x[0]), b=float(r.x[1]), converged=bool(r.success),
                w_fresh=float(expit(r.x[0])), w_stale=float(expit(r.x[0] + r.x[1])))


def brier(y, p):
    return float(np.mean((p - y) ** 2))


def logloss(y, p):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    z = logit(p)
    return float(np.mean(np.logaddexp(0.0, z) - y * z))


def fee_cent(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


def load_panel(tag):
    d = pd.read_parquet(os.path.join(WORK, f"panel_{tag}.parquet"))
    d["conflict_any"] = (d["conflict_dup"].astype(bool) | d["conflict_hold"].astype(bool) |
                         d["conflict_asym"].astype(bool) | d["conflict_linechg_samep"].astype(bool))
    d["outlier8"] = d["dev"].abs() >= 0.08
    d["outlier10"] = d["dev"].abs() >= 0.10
    d["stale1"] = d["stale_cons_1pp"].astype(bool)
    d["stale05"] = d["stale_cons_05pp"].astype(bool)
    d["fee"] = fee_cent(d["raw_p"].values)
    d["roi_raw"] = np.where(d["y_side"].notna(), d["y_side"] / d["raw_p"] - 1.0, np.nan)
    d["roi_fee"] = np.where(d["y_side"].notna(),
                            (d["y_side"] - d["raw_p"] - d["fee"]) / (d["raw_p"] + d["fee"]), np.nan)
    d["clv_future"] = np.where(~d["is_closing"], d["clv_entry"], np.nan)
    return d
