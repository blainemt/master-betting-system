#!/usr/bin/env python3
"""GC-006 shared helpers: exact Kalshi fees, ROI, date-cluster inference, BH.

Research only. Read-only inputs. No bets / APIs / SQLite / live wiring.
Artifacts live under research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path("/workspace/master-betting")
FR = ROOT / "research/freebuff_runs"
WORK = FR / "gc006_work"
INPUTS = WORK / "inputs"
ET = "America/New_York"
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
EXCL_DATES = {"2026-11-28", "2026-11-29"}
MAX_DATE = "2026-12-26"
SEED = 20261228


def ceil_cent(x):
    """Exact Kalshi cent rounding: round cents UP, robust to float noise."""
    cents = np.asarray(x, dtype=float) * 100.0
    r = np.round(cents, 6)
    out = np.ceil(r - 1e-9) / 100.0
    return float(out) if np.ndim(out) == 0 else out


def taker_fee_1(p):
    """One-contract exact Kalshi taker fee: ceil(0.07*p*(1-p)*100)/100."""
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return ceil_cent(0.07 * p * (1.0 - p))


def dollar_stake_roi(y, price, fee_rate=TAKER_RATE):
    """Flat-$1 stake ROI with exact Kalshi ceil fee per order (contracts=1/price).

    Matches frozen_evaluator.evaluate(stake='dollar') fee formula:
    fee = ceil(rate * C * P * (1-P) * 100)/100, C = 1/P.
    """
    y = np.asarray(y, dtype=float)
    p = np.asarray(price, dtype=float)
    ok = np.isfinite(y) & np.isfinite(p) & (p > 0) & (p < 1)
    y, p = y[ok], p[ok]
    if len(p) == 0:
        return dict(n=0)
    c = 1.0 / p
    fee = ceil_cent(fee_rate * c * p * (1.0 - p)) if fee_rate > 0 else np.zeros_like(p)
    profit = c * (y - p) - fee
    capital = c * p + fee
    pre = c * (y - p)
    return dict(
        n=int(len(p)),
        mean_price=float(p.mean()),
        hit=float(y.mean()),
        roi_pre_fee=float(pre.sum() / (c * p).sum()) if (c * p).sum() > 0 else float("nan"),
        roi_post_fee=float(profit.sum() / capital.sum()) if capital.sum() > 0 else float("nan"),
        mean_fee_per_dollar=float((fee / (c * p)).mean()),
        brier=float(np.mean((p - y) ** 2)),
    )


def date_cluster_inference(profit, capital, clusters, B=1000, seed=SEED):
    """Date-cluster t and percentile bootstrap on pooled ROI."""
    profit = np.asarray(profit, dtype=float)
    capital = np.asarray(capital, dtype=float)
    clusters = np.asarray(clusters).astype(str)
    if len(profit) == 0:
        return dict(n_clusters=0, cluster_t=float("nan"), p_one_sided=1.0,
                    boot_ci95=[float("nan"), float("nan")], p_boot_le0=1.0)
    df = pd.DataFrame({"c": clusters, "p": profit, "k": capital}).groupby("c").sum()
    droi = (df["p"] / df["k"]).values
    D = len(droi)
    if D >= 2 and np.std(droi, ddof=1) > 0:
        t = float(np.mean(droi) / (np.std(droi, ddof=1) / math.sqrt(D)))
        p_t = float(stats.t.sf(t, df=D - 1))
    else:
        t, p_t = 0.0, 1.0
    rng = np.random.default_rng(seed)
    P = df["p"].values
    K = df["k"].values
    boots = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, D, D)
        den = K[idx].sum()
        boots[b] = P[idx].sum() / den if den > 0 else 0.0
    ci = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
    return dict(n_clusters=int(D), cluster_t=t, p_one_sided=p_t,
                boot_ci95=ci, p_boot_le0=float(np.mean(boots <= 0)))


def add_roi_cluster_inference(sub, price_col="price", y_col="y", date_col="date"):
    """Attach pooled ROI + date-cluster inference to a variant subset."""
    if len(sub) == 0:
        return dict(n=0, dates=0)
    y = sub[y_col].values.astype(float)
    p = sub[price_col].values.astype(float)
    ok = np.isfinite(y) & np.isfinite(p) & (p > 0) & (p < 1)
    sub = sub.iloc[np.where(ok)[0]]
    if len(sub) == 0:
        return dict(n=0, dates=0)
    y = sub[y_col].values.astype(float)
    p = sub[price_col].values.astype(float)
    c = 1.0 / p
    fee = ceil_cent(0.07 * c * p * (1.0 - p))
    profit = c * (y - p) - fee
    capital = c * p + fee
    m = dollar_stake_roi(y, p)
    cl = date_cluster_inference(profit, capital, sub[date_col].values)
    m.update(dates=int(sub[date_col].nunique()),
             games=int(sub["gid"].nunique()) if "gid" in sub.columns else None,
             **{k: v for k, v in cl.items()})
    return m


def bench_holm_bh(pvals):
    """Return (bh_q, holm_p) lists aligned to pvals (None allowed)."""
    idx = [i for i, p in enumerate(pvals) if p is not None and np.isfinite(p)]
    m = len(idx)
    bh = [None] * len(pvals)
    holm = [None] * len(pvals)
    if m == 0:
        return bh, holm
    order = sorted(idx, key=lambda i: pvals[i])
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = min(prev, float(pvals[i]) * m / rank)
        bh[i] = min(1.0, val)
        prev = val
    for rank, i in enumerate(order, start=1):
        holm[i] = min(1.0, float(pvals[i]) * (m - rank + 1))
    return bh, holm


def load_json(path):
    with open(path) as f:
        return json.load(f)


def dump_json(obj, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, indent=2, default=str)


def agent37_paths(name):
    """Return (input_dir, output_dir) for Agent37 or local default."""
    ind = os.environ.get("AGENT37_INPUT_DIR")
    outd = os.environ.get("AGENT37_OUTPUT_DIR")
    if ind:
        return Path(ind), Path(outd or ind)
    WORK.mkdir(parents=True, exist_ok=True)
    INPUTS.mkdir(parents=True, exist_ok=True)
    return INPUTS, WORK
