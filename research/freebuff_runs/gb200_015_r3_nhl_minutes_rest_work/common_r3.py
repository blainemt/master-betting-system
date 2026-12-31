#!/usr/bin/env python3
"""GB200-015 R3 (refill pass 3): shared helpers (stats/folds/BH/OLS)."""
import os, sys
import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common_r3_base as _B

ROOT = "/workspace/master-betting"
INPUTS = f"{ROOT}/research/gb200_zero_miss/inputs"
WORK = HERE
SCHED27 = f"{ROOT}/data/lake/sport=nhl/table=schedule/season=2027/part.parquet"
BAND_LO, BAND_HI = 0.80, 0.95

canon_team = _B.canon_team
parse_gk = _B.parse_gk
gkey_of = _B.gkey_of
cluster_stats = _B.cluster_stats
cluster_p = _B.cluster_p
date_p = _B.date_p
bh_pass = _B.bh_pass
fold_info = _B.fold_info
NHL_TEAMS = _B.NHL_TEAMS


def ols_cluster(df, ycol, xcols, cluster="game_key"):
    d = df.copy()
    X = np.column_stack([np.ones(len(d))] + [d[c].astype(float).values for c in xcols])
    y = d[ycol].astype(float).values
    ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
    d, X, y = d[ok], X[ok], y[ok]
    if len(d) <= X.shape[1] + 2:
        return {}
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    n, k = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X)
    meat = np.zeros((k, k))
    cl = d[cluster].values
    for g in np.unique(cl):
        idx = cl == g
        s = X[idx].T @ resid[idx]
        meat += np.outer(s, s)
    G = len(np.unique(cl))
    if G > 1:
        meat *= G / (G - 1)
    V = XtX_inv @ meat @ XtX_inv
    se = np.sqrt(np.maximum(np.diag(V), 0))
    out = {}
    for i, c in enumerate(xcols, start=1):
        t = beta[i] / se[i] if se[i] > 0 else np.nan
        p = float(2 * stats.t.sf(abs(t), df=max(G - 1, 1))) if se[i] > 0 else np.nan
        out[c] = {"coef": round(float(beta[i]), 5), "se": round(float(se[i]), 5),
                  "t": round(float(t), 3) if t == t else None,
                  "p": round(p, 4) if p == p else None}
    out["_n"] = int(n)
    out["_clusters"] = int(G)
    return out


def ols_fe(df, ycol, xcols, fe_cols, cluster="game_key"):
    d = df.copy()
    parts = [np.ones((len(d), 1))]
    names = ["_const"]
    for c in xcols:
        parts.append(d[c].astype(float).values.reshape(-1, 1))
        names.append(c)
    for fc in fe_cols:
        dum = pd.get_dummies(d[fc].astype(str), drop_first=True, dtype=float)
        parts.append(dum.values)
        names.extend([f"{fc}={x}" for x in dum.columns])
    X = np.hstack(parts)
    y = d[ycol].astype(float).values
    ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
    d, X, y = d[ok], X[ok], y[ok]
    if len(d) <= X.shape[1] + 2:
        return {}
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    n, k = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X)
    meat = np.zeros((k, k))
    cl = d[cluster].values
    for g in np.unique(cl):
        idx = cl == g
        s = X[idx].T @ resid[idx]
        meat += np.outer(s, s)
    G = len(np.unique(cl))
    if G > 1:
        meat *= G / (G - 1)
    V = XtX_inv @ meat @ XtX_inv
    se = np.sqrt(np.maximum(np.diag(V), 0))
    out = {}
    for i, c in enumerate(names):
        if i == 0 or c not in xcols:
            continue
        t = beta[i] / se[i] if se[i] > 0 else np.nan
        p = float(2 * stats.t.sf(abs(t), df=max(G - 1, 1))) if se[i] > 0 else np.nan
        out[c] = {"coef": round(float(beta[i]), 5), "se": round(float(se[i]), 5),
                  "t": round(float(t), 3) if t == t else None,
                  "p": round(p, 4) if p == p else None}
    out["_n"] = int(n)
    out["_clusters"] = int(G)
    return out


def load_prior_rules():
    import glob
    rules = set()
    for p in glob.glob(f"{ROOT}/research/freebuff_runs/gb200_015_*_nhl_minutes_rest_work/*.csv"):
        if "r3" in p:
            continue
        try:
            d = pd.read_csv(p)
        except Exception:
            continue
        if "rule" in d.columns:
            rules |= set(d["rule"].dropna().astype(str))
    return rules
