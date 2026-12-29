#!/usr/bin/env python3
"""MR-68 audit batch (paper only, 0 live wiring).
Part A: FBQ-314 + FBQ-326 (VETO_MARKET) forensic audit and clean F3 shadow on Dec 3-22 real Kalshi asks.
Part B: NCAAB Specialist ask-gap fix spec (C1-C4) verification + paper test on Dec 3-22 tracker asks.
Part C: NFL Specialist 80%+ overconfidence fix verification (master.db read-only).
Reads: forward_tracker jsonl, freebuff parquet, ncaab diagnosis parquet, cbb data, master.db (?mode=ro).
Writes only results.json in this folder.
"""
from __future__ import annotations
import json, math, sqlite3, sys, time
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research/cbb"))
from ft_load import load_ft  # noqa: E402

SEED = 20261223
B = 2000
T0 = time.time()
R: dict = {"seed": SEED, "bootstrap_B": B}


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 8) if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def fee_ceil(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(np.round(7.0 * p * (1.0 - p), 6) - 1e-9) / 100.0


def fee_cont(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return 0.07 * p * (1.0 - p)


def ll_row(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def ece(p, y, bins=10):
    p = np.asarray(p, float); y = np.asarray(y, float)
    if len(p) == 0:
        return None
    idx = np.clip((p * bins).astype(int), 0, bins - 1)
    e = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            e += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(e)


def boot_ratio(num, den, keys, seed=SEED):
    num = np.asarray(num, float); den = np.asarray(den, float)
    keys = np.asarray([str(k) for k in keys])
    if len(num) == 0 or den.sum() <= 1e-12:
        return {"point": None, "ci95": [None, None], "n_clusters": 0, "p_two": None}
    uniq, inv = np.unique(keys, return_inverse=True)
    nc = len(uniq)
    point = float(num.sum() / den.sum())
    if nc < 2:
        return {"point": point, "ci95": [None, None], "n_clusters": int(nc), "p_two": None}
    cn = np.bincount(inv, weights=num, minlength=nc)
    cd = np.bincount(inv, weights=den, minlength=nc)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    bn = cn[idx].sum(1); bd = cd[idx].sum(1)
    ok = bd > 1e-12
    dr = bn[ok] / bd[ok]
    lo, hi = np.percentile(dr, [2.5, 97.5])
    # two-sided bootstrap p for H0: ratio = 0 (centered)
    cent = dr - point
    p = 2 * min((np.sum(cent >= abs(point)) + 1) / (len(dr) + 1), (np.sum(cent <= -abs(point)) + 1) / (len(dr) + 1))
    return {"point": point, "ci95": [float(lo), float(hi)], "n_clusters": int(nc), "p_two": float(min(1.0, p))}


def boot_mean(v, keys, seed=SEED):
    v = np.asarray(v, float)
    return boot_ratio(v, np.ones_like(v), keys, seed)


def bh(p):
    p = np.asarray([1.0 if x is None else x for x in p], float)
    n = len(p); o = np.argsort(p); q = np.empty(n)
    prev = 1.0
    for rank in range(n - 1, -1, -1):
        i = o[rank]
        prev = min(prev, p[i] * n / (rank + 1))
        q[i] = prev
    return q


def holm(p):
    p = np.asarray([1.0 if x is None else x for x in p], float)
    n = len(p); o = np.argsort(p); q = np.empty(n)
    prev = 0.0
    for rank in range(n):
        i = o[rank]
        prev = max(prev, min(1.0, p[i] * (n - rank)))
        q[i] = prev
    return q


def roi_block(y, ask, sel, gid, date):
    y = np.asarray(y, float); ask = np.asarray(ask, float); sel = np.asarray(sel, bool)
    fc = fee_ceil(ask); fk = fee_cont(ask)
    out = {"n_selected": int(sel.sum())}
    if sel.sum() == 0:
        return out
    out["games"] = int(pd.Series(np.asarray(gid)[sel]).nunique())
    out["dates"] = int(pd.Series(np.asarray(date)[sel]).nunique())
    out["hit_rate"] = float(y[sel].mean())
    out["mean_ask"] = float(ask[sel].mean())
    for nm, fee in [("ceil", fc), ("cont", fk)]:
        prof = np.where(sel, y - ask - fee, 0.0)
        cost = np.where(sel, ask + fee, 0.0)
        out[f"roi_{nm}"] = float(prof.sum() / cost.sum())
        out[f"roi_{nm}_game_ci"] = boot_ratio(prof, cost, gid)["ci95"]
        out[f"roi_{nm}_date_ci"] = boot_ratio(prof, cost, date)["ci95"]
        out[f"roi_{nm}_game_p"] = boot_ratio(prof, cost, gid)["p_two"]
    return out


def score_block(y, p, gid, date):
    y = np.asarray(y, float); p = np.asarray(p, float)
    return {"n": int(len(y)), "brier": float(np.mean((p - y) ** 2)), "logloss": float(np.mean(ll_row(p, y))),
            "ece10": ece(p, y), "mean_p": float(np.mean(p)), "hit": float(np.mean(y))}


def delta_block(y, p_new, p_base, gid, date):
    y = np.asarray(y, float)
    db = (np.asarray(p_new, float) - y) ** 2 - (np.asarray(p_base, float) - y) ** 2
    dl = ll_row(p_new, y) - ll_row(p_base, y)
    g1 = boot_mean(db, gid); d1 = boot_mean(db, date)
    g2 = boot_mean(dl, gid); d2 = boot_mean(dl, date)
    return {"d_brier": float(db.mean()), "d_brier_game_ci": g1["ci95"], "d_brier_date_ci": d1["ci95"],
            "d_brier_game_p": g1["p_two"], "d_brier_date_p": d1["p_two"],
            "d_logloss": float(dl.mean()), "d_logloss_game_ci": g2["ci95"], "d_logloss_date_ci": d2["ci95"],
            "d_logloss_game_p": g2["p_two"], "d_logloss_date_p": d2["p_two"]}
