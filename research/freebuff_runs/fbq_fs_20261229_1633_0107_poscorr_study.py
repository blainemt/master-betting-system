#!/usr/bin/env python3
"""FBQ-FS-20261229-1633-0107 — Positive-correlation stacks V (cross-sport player-prop
pairs, period quarter/NHL completion stacks, NHL prop+period hybrids, NCAAB game stacks).

Research only. Read-only inputs. No bets / APIs / SQLite / live wiring / commits / pushes.
All outputs are written under research/freebuff_runs/fbq_fs_20261229_1633_0107_poscorr_work/.
Heavy compute (joins, walk-forward folds, cluster bootstraps) runs on an Agent37 Tier 2
sandbox via research/agent37_fleet/agent37_runner.py. The script reads inputs from
AGENT37_INPUT_DIR and writes compact results to AGENT37_OUTPUT_DIR. A local finalize step
runs frozen_evaluator logging, blind_recompute (only if a raw gate winner exists), and
writes the markdown report.

Scope
  * Extends hypothesis family 'positive_correlation_stacks' (prior best: MA-03
    1H total NO + 1Q total NO; prior studies tested P01-P76 / Q01-Q26 / H01-H08).
  * Pre-registered NEW variants (all counted in the multiple-testing ledger):
      P77-P93 (period real Kalshi asks, 49 ET dates 2026-11-06..2026-12-26):
        - NHL 1P+2P period total YES (last missing NHL total pair)
        - NBA 4-leg 1Q+2Q+3Q+4Q total YES/NO and 3-leg 1Q2Q4Q/1Q3Q4Q/2Q3Q4Q YES/NO
        - NBA same-team period spread-NO pairs 1Q3Q/1Q4Q/2Q3Q/2Q4Q/1H3Q/1H4Q
        - NBA same-team period winner-NO pairs 1Q4Q and 3Q4Q (60-95c band)
      Q27-Q34 (real-vig book contract, NFL/NHL historical 2023-24..2025-26):
        - same-player NFL reception yds + receptions (OO/UU)
        - same-player NFL reception yds + rush yds (OO/UU)
        - same-player NFL receptions + rush yds (OO/UU)
        - same-player NHL points + shots on goal (OO/UU)
      Q35-Q36 (F3 Dec-2026 real Kalshi asks, NHL):
        - same-team top-2-by-line player points pairs (OO/UU)
      H09-H11 (F3 Dec-2026 real Kalshi asks + period real Kalshi asks, NHL):
        - same-game player points over + NHL 1P/2P/3P total over hybrids
      N09-N12 (real-vig book game contract, NCAAB 2024-25..2025-26):
        - same-game favorite spread + total YY/YN/NY/NN stacks
  * Near-miss lines and inverse side (post-game diagnostics, clearly marked).
  * Calibration (independence vs train-fitted log-lift), leakage audits, date/game
    clustered bootstrap CIs, BH across the full ledger.
  * frozen_evaluator logging is performed by the local finalize step for all primary
    OOS real-ask variants; blind_recompute runs only if a variant clears the raw gate.
No maker-priced claim.
"""
from __future__ import annotations

import json
import math
import os
import re
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.stats import t as t_dist

warnings.filterwarnings("ignore")
T0 = time.time()

ENV_IN = os.environ.get("AGENT37_INPUT_DIR")
ENV_OUT = os.environ.get("AGENT37_OUTPUT_DIR")
if ENV_IN:
    IN_DIR = Path(ENV_IN)
    OUT_DIR = Path(ENV_OUT)
    OFFLOAD_ENV = True
else:
    HERE = Path("/workspace/master-betting/research/freebuff_runs")
    WORK = HERE / "fbq_fs_20261229_1633_0107_poscorr_work"
    IN_DIR = WORK / "inputs"
    OUT_DIR = WORK / "out"
    OFFLOAD_ENV = False
OUT_DIR.mkdir(parents=True, exist_ok=True)

STUDY_ID = "FBQ-FS-20261229-1633-0107"
STEM = "fbq_fs_20261229_1633_0107_poscorr"
FAMILY = "positive_correlation_stacks"
SEED = 2026122916330107
B_BOOT = 2000
MAX_DATE = "2026-12-26"
H_PRIMARY = 0.834  # conservative RFQ retention stress (W4-D27 median)
HAIRCUTS = [1.0, 0.9, 0.862, 0.834]
MIN_N = 50
MIN_DATES = 15


def log(msg: str) -> None:
    print(f"[0107 {time.time() - T0:7.1f}s] {msg}", flush=True)


def inp(name: str) -> Path:
    for cand in (IN_DIR / name, IN_DIR / "inputs" / name, IN_DIR / name.split("/")[-1]):
        if cand.exists():
            return cand
    hits = list(IN_DIR.rglob(name))
    if hits:
        return hits[0]
    raise FileNotFoundError(f"missing input {name} under {IN_DIR}")


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, pd.Timestamp):
        return str(o)
    if o is pd.NA or o is pd.NaT:
        return None
    return o


# ---------------------------------------------------------------------------
# Core math helpers (same definitions as prior family studies 0011/0035/0083)
# ---------------------------------------------------------------------------
def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def fee_flat_per_dollar(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def roi_arrays(cost, outcome, h):
    cost = np.asarray(cost, float)
    y = np.asarray(outcome, float)
    p_eff = cost / h
    valid = p_eff < 1.0
    safe_p = np.where(valid, p_eff, 1.0)
    fee = fee_flat_per_dollar(np.where(valid, safe_p, 0.0))
    profit = np.where(valid, y / safe_p - 1.0 - fee, -1.0)
    cap = np.where(valid, 1.0 + fee, 1.0)
    return profit, cap, int((~valid).sum())


def breakeven_h(cost, outcome):
    cost = np.asarray(cost, float)
    y = np.asarray(outcome, float)

    def f(h):
        pr, cp, _ = roi_arrays(cost, y, h)
        s = cp.sum()
        return float(pr.sum() / s) if s > 0 else -1.0

    lo, hi = 0.05, 1.50
    fhi = f(hi)
    if f(lo) >= 0:
        return 0.05
    if fhi <= 0:
        return None
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            hi = mid
        else:
            lo = mid
    return float(0.5 * (lo + hi))


def brier_score(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def ece_score(p, y, bins=10):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    edges = np.linspace(0.0, 1.0, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, bins - 1)
    tot = 0.0
    table = []
    for b in range(bins):
        m = idx == b
        nb = int(m.sum())
        if nb == 0:
            continue
        conf = float(p[m].mean())
        acc = float(y[m].mean())
        tot += nb / len(p) * abs(acc - conf)
        table.append({"bin": f"[{edges[b]:.1f},{edges[b + 1]:.1f})", "n": nb,
                      "mean_pred": conf, "hit_rate": acc})
    return float(tot), table


def calib_slope_intercept(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    z = logit(p)
    if len(np.unique(y)) < 2 or np.std(z) < 1e-9:
        return None, None
    A = np.vstack([z, np.ones_like(z)]).T
    try:
        slope, inter = np.linalg.lstsq(A, y, rcond=None)[0]
        return float(slope), float(inter)
    except Exception:
        return None, None


def fit_log_lift(p_ind, y):
    p_ind = np.clip(np.asarray(p_ind, float), 1e-5, 1 - 1e-5)
    y = np.asarray(y, float)
    if len(y) < 5 or len(np.unique(y)) < 2:
        return 0.0
    z = logit(p_ind)

    def nll(c):
        p = sigmoid(z + c)
        return -float(np.sum(y * np.log(p) + (1 - y) * np.log(1 - p)))

    res = minimize_scalar(nll, bounds=(-4.0, 4.0), method="bounded", options={"xatol": 1e-5})
    return float(res.x)


def _factorize(clusters):
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str))
    return codes, len(uniq)


def boot_lift(ycols, clusters, B, seed):
    codes, C = _factorize(clusters)
    M = np.zeros((C, len(ycols)), float)
    for j, a in enumerate(ycols):
        M[:, j] = np.bincount(codes, weights=np.asarray(a, float), minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    S = M[idx].sum(axis=1)
    N = S[:, 0]
    safeN = np.where(N > 0, N, 1.0)
    k = len(ycols) - 2
    margs = S[:, 1:1 + k] / safeN[:, None]
    J = S[:, -1] / safeN
    denom = np.prod(margs, axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        lifts = np.where(denom > 0, J / denom, np.nan)
    lifts = lifts[np.isfinite(lifts)]
    if len(lifts) == 0:
        return {"lo": None, "hi": None, "p_pos": None, "p_neg": None, "p_two": None}
    lo, hi = np.percentile(lifts, [2.5, 97.5])
    p_pos = float((np.sum(lifts <= 1.0) + 1) / (len(lifts) + 1))
    p_neg = float((np.sum(lifts >= 1.0) + 1) / (len(lifts) + 1))
    return {"lo": float(lo), "hi": float(hi), "p_pos": p_pos, "p_neg": p_neg,
            "p_two": float(min(1.0, 2 * min(p_pos, p_neg)))}


def boot_roi(profit, cap, clusters, B, seed):
    codes, C = _factorize(clusters)
    net = np.bincount(codes, weights=np.asarray(profit, float), minlength=C)
    den = np.bincount(codes, weights=np.asarray(cap, float), minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    ss = net[idx].sum(axis=1)
    dd = den[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        roi = np.where(dd > 0, ss / dd, np.nan)
    roi = roi[np.isfinite(roi)]
    if len(roi) == 0:
        return {"lo": None, "hi": None, "p_le0": None}
    lo, hi = np.percentile(roi, [2.5, 97.5])
    return {"lo": float(lo), "hi": float(hi),
            "p_le0": float((np.sum(roi <= 0.0) + 1) / (len(roi) + 1))}


def boot_mean_cluster(diff, clusters, B, seed):
    codes, C = _factorize(clusters)
    s = np.bincount(codes, weights=np.asarray(diff, float), minlength=C)
    c = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    ss = s[idx].sum(axis=1)
    cc = c[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        m = np.where(cc > 0, ss / cc, np.nan)
    m = m[np.isfinite(m)]
    if len(m) == 0:
        return {"lo": None, "hi": None, "p_le0": None}
    lo, hi = np.percentile(m, [2.5, 97.5])
    return {"lo": float(lo), "hi": float(hi),
            "p_le0": float((np.sum(m <= 0.0) + 1) / (len(m) + 1))}


def date_cluster_t(profit, cap, dates):
    d = pd.DataFrame({"p": np.asarray(profit, float), "c": np.asarray(cap, float),
                      "d": np.asarray(dates).astype(str)})
    agg = d.groupby("d").agg(net=("p", "sum"), cap=("c", "sum"))
    r = (agg["net"] / agg["cap"]).values
    D = len(r)
    if D >= 2 and np.std(r, ddof=1) > 0:
        tval = float(np.mean(r) / (np.std(r, ddof=1) / np.sqrt(D)))
        pval = float(t_dist.sf(tval, df=D - 1))
        return tval, pval
    return 0.0, 1.0


def prod_cols(df, prefix, k):
    arrs = [df[f"{prefix}{i}"].to_numpy(float) for i in range(1, k + 1)]
    return np.prod(np.stack(arrs, axis=0), axis=0)


def make_inverse_df(df, k, real_ask):
    d = df.copy()
    for i in range(1, k + 1):
        d[f"y_{i}"] = 1.0 - df[f"y_{i}"].to_numpy(float)
        d[f"p_{i}"] = 1.0 - df[f"p_{i}"].to_numpy(float)
        if real_ask:
            old_price = df[f"price_{i}"].to_numpy(float)
            old_bid = df[f"bid_side_{i}"].to_numpy(float)
            d[f"price_{i}"] = 1.0 - old_bid
            d[f"bid_side_{i}"] = 1.0 - old_price
    return d


# ---------------------------------------------------------------------------
# Standard metrics + calibration
# ---------------------------------------------------------------------------
def core_metrics(df, k, direction="positive", B=B_BOOT, seed=0, real_ask=True):
    n = len(df)
    if n == 0:
        return None
    dates = df["date"].astype(str).values
    gids = df["gid"].astype(str).values
    y = [df[f"y_{i}"].to_numpy(float) for i in range(1, k + 1)]
    p = [df[f"p_{i}"].to_numpy(float) for i in range(1, k + 1)]
    joint_arr = np.prod(np.stack(y, axis=0), axis=0)
    qprod_arr = np.prod(np.stack(p, axis=0), axis=0)
    hits = [float(yi.mean()) for yi in y]
    out = {
        "n": int(n), "n_dates": int(len(set(dates))), "n_games": int(len(set(gids))),
        "date_min": str(min(dates)), "date_max": str(max(dates)),
        "hit_a": hits[0], "hit_b": hits[1] if k > 1 else None,
        "hit_c": hits[2] if k > 2 else None,
        "hit_d": hits[3] if k > 3 else None,
        "joint_hit": float(joint_arr.mean()),
        "mean_q_a": float(p[0].mean()),
        "mean_q_b": float(p[1].mean()) if k > 1 else None,
        "mean_q_product": float(qprod_arr.mean()),
    }
    out["lift_realized"] = float(out["joint_hit"] / np.prod(hits)) if all(h > 0 for h in hits) else None
    out["lift_vs_fair_product"] = float(out["joint_hit"] / out["mean_q_product"]) if out["mean_q_product"] > 0 else None
    if real_ask:
        price_arr = np.prod(np.stack([df[f"price_{i}"].to_numpy(float) for i in range(1, k + 1)], axis=0), axis=0)
        out["mean_price_product"] = float(price_arr.mean())
        out["lift_vs_ask_product"] = float(out["joint_hit"] / out["mean_price_product"]) if out["mean_price_product"] > 0 else None
    ycols = [np.ones(n)] + y + [joint_arr]
    for cname, cl, off in (("date", dates, 11), ("gid", gids, 23)):
        r = boot_lift(ycols, cl, B, seed + off)
        out[f"lift_ci_{cname}_lo"] = r["lo"]
        out[f"lift_ci_{cname}_hi"] = r["hi"]
        out[f"p_lift_{direction}_{cname}"] = r["p_pos"] if direction == "positive" else r["p_neg"]
        out[f"p_lift_two_{cname}"] = r["p_two"]
    out["p_lift_date"] = out[f"p_lift_{direction}_date"]
    out["p_lift_gid"] = out[f"p_lift_{direction}_gid"]
    if real_ask:
        tstat, tpval = None, None
        for h, tag in ((1.0, "h1"), (0.9, "h90"), (0.862, "h862"), (0.834, "h834")):
            pr, cp, cpd = roi_arrays(price_arr, joint_arr, h)
            out[f"roi_{tag}"] = float(pr.sum() / cp.sum()) if cp.sum() > 0 else None
            if tag in ("h1", "h834"):
                out[f"n_capped_loss_{tag}"] = cpd
                for cname, cl, off in (("date", dates, 31), ("gid", gids, 43)):
                    rr = boot_roi(pr, cp, cl, B, seed + off + (0 if tag == "h1" else 5))
                    out[f"roi_ci_{tag}_{cname}_lo"] = rr["lo"]
                    out[f"roi_ci_{tag}_{cname}_hi"] = rr["hi"]
                    out[f"p_roi_{tag}_le0_{cname}"] = rr["p_le0"]
                if tag == "h1":
                    tstat, tpval = date_cluster_t(pr, cp, dates)
        out["breakeven_h"] = breakeven_h(price_arr, joint_arr)
        out["date_cluster_t"] = tstat
        out["date_cluster_p_t"] = tpval
        out["p_roi_date"] = out["p_roi_h1_le0_date"]
    return out


def calibration_metrics(train_df, test_df, k, real_ask, B=B_BOOT, seed=0):
    if len(train_df) < 20 or len(test_df) < 20:
        return None

    def pind(d):
        return np.clip(np.prod(np.stack([d[f"p_{i}"].to_numpy(float) for i in range(1, k + 1)], axis=0), axis=0),
                       1e-5, 1 - 1e-5)

    def yjoint(d):
        return np.prod(np.stack([d[f"y_{i}"].to_numpy(float) for i in range(1, k + 1)], axis=0), axis=0)

    ptr = pind(train_df)
    ytr = yjoint(train_df)
    c = fit_log_lift(ptr, ytr)
    pte = pind(test_df)
    yte = yjoint(test_df)
    pdep = sigmoid(logit(pte) + c)
    if real_ask:
        mkt = np.prod(np.stack([test_df[f"price_{i}"].to_numpy(float) for i in range(1, k + 1)], axis=0), axis=0)
    else:
        mkt = pte
    b_ind = brier_score(pte, yte)
    b_dep = brier_score(pdep, yte)
    b_mkt = brier_score(mkt, yte)
    ece_i, bini = ece_score(pte, yte)
    ece_d, bind = ece_score(pdep, yte)
    slope, inter = calib_slope_intercept(yte, pdep)
    diff = (pte - yte) ** 2 - (pdep - yte) ** 2
    rb = boot_mean_cluster(diff, test_df["date"].astype(str).values, B, seed + 77)
    return {
        "c_log_lift": float(c), "n_train": int(len(train_df)), "n_test": int(len(test_df)),
        "mean_p_ind": float(pte.mean()), "mean_p_dep": float(pdep.mean()),
        "mean_market_price": float(mkt.mean()),
        "brier_ind": float(b_ind), "brier_dep": float(b_dep), "brier_market": float(b_mkt),
        "brier_skill_vs_market": float(1 - b_dep / b_mkt) if b_mkt > 0 else None,
        "ece_ind": float(ece_i), "ece_dep": float(ece_d),
        "calib_slope_dep": slope, "calib_intercept_dep": inter,
        "delta_brier": float(diff.mean()),
        "delta_brier_ci_date_lo": rb["lo"], "delta_brier_ci_date_hi": rb["hi"],
        "p_delta_brier_pos": rb["p_le0"],
        "_pdep": pdep,
        "_bins_ind": bini, "_bins_dep": bind,
    }


CAL_KEYS = ("c_log_lift", "n_train", "brier_ind", "brier_dep", "brier_market",
            "brier_skill_vs_market", "ece_ind", "ece_dep", "calib_slope_dep",
            "calib_intercept_dep", "delta_brier", "delta_brier_ci_date_lo",
            "delta_brier_ci_date_hi", "p_delta_brier_pos")
CAL_SUM_KEYS = ("c_log_lift", "n_train", "n_test", "mean_p_ind", "mean_p_dep",
                "mean_market_price", "brier_ind", "brier_dep", "brier_market",
                "brier_skill_vs_market", "ece_ind", "ece_dep", "calib_slope_dep",
                "calib_intercept_dep", "delta_brier", "delta_brier_ci_date_lo",
                "delta_brier_ci_date_hi", "p_delta_brier_pos")
LEDGER_KEYS = ["n", "n_dates", "n_games", "date_min", "date_max",
               "hit_a", "hit_b", "hit_c", "hit_d", "joint_hit", "mean_q_a", "mean_q_b", "mean_q_product",
               "mean_price_product", "lift_realized", "lift_vs_fair_product", "lift_vs_ask_product",
               "lift_ci_date_lo", "lift_ci_date_hi", "lift_ci_gid_lo", "lift_ci_gid_hi",
               "p_lift_date", "p_lift_gid", "p_lift_two_date",
               "roi_h1", "roi_h90", "roi_h862", "roi_h834", "breakeven_h",
               "roi_ci_h1_date_lo", "roi_ci_h1_date_hi", "roi_ci_h1_gid_lo", "roi_ci_h1_gid_hi",
               "p_roi_h1_le0_date", "p_roi_h1_le0_gid",
               "roi_ci_h834_date_lo", "roi_ci_h834_date_hi", "p_roi_h834_le0_date",
               "date_cluster_t", "date_cluster_p_t",
               "brier_ind", "brier_dep", "brier_market", "brier_skill_vs_market",
               "delta_brier", "p_delta_brier_pos"]


def ledger_row(test_type, panel, fold, subset, variant, direction, met):
    if met is None:
        return {"test_type": test_type, "panel": panel, "fold": fold, "subset": subset,
                "variant": variant, "direction": direction, "n": 0, "insufficient": True}
    row = {"test_type": test_type, "panel": panel, "fold": fold, "subset": subset,
           "variant": variant, "direction": direction}
    for k in LEDGER_KEYS:
        row[k] = met.get(k)
    row["insufficient"] = bool(met.get("n", 0) < 30)
    return row


def expanding_folds(dates):
    dates = sorted(dates)
    n = len(dates)
    start = max(1, min(int(math.floor(0.4 * n)), n - 3))
    blocks = np.array_split(np.arange(start, n), 3)
    folds = []
    for bi, b in enumerate(blocks, start=1):
        if len(b) == 0:
            continue
        test_dates = {dates[i] for i in b}
        train_dates = {dates[i] for i in range(0, int(b[0]))}
        folds.append((f"F{bi}", train_dates, test_dates))
    oos_test = {dates[i] for i in range(start, n)}
    oos_train = {dates[i] for i in range(0, start)}
    return folds, ("OOS", oos_train, oos_test), start


def check_fold_clean(df, train_dates, test_dates):
    tr = df[df.date.isin(train_dates)]
    te = df[df.date.isin(test_dates)]
    info = {"n_train": int(len(tr)), "n_test": int(len(te)),
            "train_max": str(tr.date.max()) if len(tr) else None,
            "test_min": str(te.date.min()) if len(te) else None,
            "test_max": str(te.date.max()) if len(te) else None}
    info["chronological_clean"] = bool(
        len(tr) == 0 or len(te) == 0 or (str(tr.date.max()) < str(te.date.min())))
    shared = set(tr.gid.astype(str)) & set(te.gid.astype(str))
    info["shared_gids"] = int(len(shared))
    info["no_group_overlap"] = bool(len(shared) == 0)
    return info


# ---------------------------------------------------------------------------
# Period panel builders (NEW variants)
# ---------------------------------------------------------------------------
TOTAL_FAMS = {"KXNBA1QTOTAL": "1Q", "KXNBA2QTOTAL": "2Q", "KXNBA3QTOTAL": "3Q",
              "KXNBA4QTOTAL": "4Q", "KXNBA1HTOTAL": "1H", "KXNBA2HTOTAL": "2H",
              "KXNHL1PTOTAL": "1P", "KXNHL2PTOTAL": "2P", "KXNHL3PTOTAL": "3P"}
SPREAD_FAMS = {"KXNBA1QSPREAD": "1Q", "KXNBA2QSPREAD": "2Q", "KXNBA3QSPREAD": "3Q",
               "KXNBA4QSPREAD": "4Q", "KXNBA1HSPREAD": "1H", "KXNBA2HSPREAD": "2H"}
TEAMTOTAL_FAMS = {"KXNBA1HTEAMTOTAL": "1H"}
WINNER_FAMS = {"KXNBA1Q", "KXNBA1H", "KXNBA2Q", "KXNBA2H", "KXNBA3Q", "KXNBA4Q",
               "KXNHL1P", "KXNHL2P", "KXNHL3P"}
LINE_FAMS = set(TOTAL_FAMS) | set(SPREAD_FAMS) | set(TEAMTOTAL_FAMS)


def build_period_legs(raw_in, band, winner_only=False, exclude_tie=True):
    raw = raw_in[raw_in["spread"] <= 0.05].copy()
    lo, hi, target = band
    parts = []
    for side in ("YES", "NO"):
        t = raw.copy()
        t["side"] = side
        t["y_yes"] = t["y"].astype(float)
        if side == "YES":
            t["price"] = t["ask"].astype(float)
            t["y"] = t["y"].astype(float)
            t["bid_side"] = t["bid"].astype(float)
        else:
            t["price"] = 1.0 - t["bid"].astype(float)
            t["y"] = 1.0 - t["y"].astype(float)
            t["bid_side"] = 1.0 - t["ask"].astype(float)
        t["mid_yes"] = (t["bid"].astype(float) + t["ask"].astype(float)) / 2.0
        t["p_mid"] = np.where(side == "YES", t["mid_yes"], 1.0 - t["mid_yes"])
        t["team"] = t["team"].fillna("ANY").astype(str)
        if winner_only:
            t = t[t["mtype"] == "WINNER"]
            if exclude_tie:
                t = t[t["team"] != "TIE"]
        else:
            if exclude_tie:
                t = t[t["team"] != "TIE"]
        t = t[(t["price"] >= lo) & (t["price"] < hi)]
        parts.append(t)
    legs = pd.concat(parts, ignore_index=True)
    legs["dist"] = (legs["price"].astype(float) - target).abs()
    legs = legs.sort_values(["dist", "ticker"]).drop_duplicates(
        ["game_key", "family", "team", "side"], keep="first").copy()
    return legs


def merge_period_legs(legs_table, specs, same_team):
    keys = ["game_key", "et_date"] + (["team"] if same_team else [])
    cols = ["game_key", "et_date", "team", "ticker", "family", "team", "strike",
            "price", "y", "p_mid", "bid_side", "side", "mtype", "period", "y_yes", "bid", "ask"]
    cols = list(dict.fromkeys(cols))
    base = None
    for idx, (fam, side, single) in enumerate(specs, start=1):
        t = legs_table[(legs_table.family == fam) & (legs_table.side == side)].copy()
        if single:
            t = t.sort_values(["dist", "ticker"]).drop_duplicates("game_key")
        t = t[cols]
        ren = {c: f"{c}_{idx}" for c in cols if c not in keys}
        t = t.rename(columns=ren)
        if base is None:
            base = t
        else:
            base = base.merge(t, on=keys, how="inner")
    return base


def standardize_period(m, k):
    out = pd.DataFrame()
    out["date"] = m["et_date"].astype(str)
    out["gid"] = m["game_key"].astype(str)
    for i in range(1, k + 1):
        out[f"y_{i}"] = m[f"y_{i}"].astype(float)
        out[f"p_{i}"] = m[f"p_mid_{i}"].astype(float)
        out[f"price_{i}"] = m[f"price_{i}"].astype(float)
        out[f"bid_side_{i}"] = m[f"bid_side_{i}"].astype(float)
        out[f"ticker_{i}"] = m[f"ticker_{i}"].astype(str)
        out[f"side_{i}"] = m[f"side_{i}"].astype(str)
        out[f"family_{i}"] = m[f"family_{i}"].astype(str)
        out[f"strike_{i}"] = pd.to_numeric(m[f"strike_{i}"], errors="coerce")
        if f"team_{i}" in m.columns:
            out[f"team_{i}"] = m[f"team_{i}"].astype(str)
        elif "team" in m.columns:
            out[f"team_{i}"] = m["team"].astype(str)
        else:
            out[f"team_{i}"] = "ANY"
    return out


def build_period_actual_map():
    p = pd.read_pickle(inp("panel_2026.pkl"))
    mp = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}
    p["home"] = p["home"].astype(str).replace(mp)
    p["away"] = p["away"].astype(str).replace(mp)
    mon = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
    amap = {}
    n_ok = 0
    for _, r in p.iterrows():
        try:
            hl = [float(x) for x in list(r["home_ls"])[:4]]
            al = [float(x) for x in list(r["away_ls"])[:4]]
            if len(hl) < 4 or len(al) < 4:
                continue
        except Exception:
            continue
        try:
            y, m, dd = str(r["et_date"]).split("-")
            tok = f"{y[2:]}{mon[int(m) - 1]}{dd}"
        except Exception:
            continue
        gk = tok + str(r["away"]) + str(r["home"])
        d = {"home": str(r["home"]), "away": str(r["away"])}
        periods = {"1Q": 0, "2Q": 1, "3Q": 2, "4Q": 3}
        for pn, idx in periods.items():
            d[f"{pn}_home"] = hl[idx]
            d[f"{pn}_away"] = al[idx]
        d["1H_home"] = hl[0] + hl[1]
        d["1H_away"] = al[0] + al[1]
        d["2H_home"] = hl[2] + hl[3]
        d["2H_away"] = al[2] + al[3]
        amap[gk] = d
        n_ok += 1
    return amap, int(n_ok)


def attach_period_actuals(std, specs, amap):
    gaps = []
    joined = 0
    for i, (fam, side, single) in enumerate(specs, start=1):
        tcol = f"team_{i}" if f"team_{i}" in std.columns else "team"
        arr = []
        for gk, team, strike in zip(std["gid"].astype(str),
                                    std[tcol].astype(str),
                                    pd.to_numeric(std[f"strike_{i}"], errors="coerce")):
            d = amap.get(gk)
            val = np.nan
            if d is not None:
                if fam in TOTAL_FAMS:
                    pn = TOTAL_FAMS[fam]
                    val = float(d[f"{pn}_home"]) + float(d[f"{pn}_away"])
                elif fam in TEAMTOTAL_FAMS:
                    pn = TEAMTOTAL_FAMS[fam]
                    if team == d["home"]:
                        val = float(d[f"{pn}_home"])
                    elif team == d["away"]:
                        val = float(d[f"{pn}_away"])
                elif fam in SPREAD_FAMS:
                    pn = SPREAD_FAMS[fam]
                    if team == d["home"]:
                        val = float(d[f"{pn}_home"]) - float(d[f"{pn}_away"])
                    elif team == d["away"]:
                        val = float(d[f"{pn}_away"]) - float(d[f"{pn}_home"])
            arr.append(val)
        arr = np.asarray(arr, float)
        std[f"actual_{i}"] = arr
        gaps.append(arr - pd.to_numeric(std[f"strike_{i}"], errors="coerce").to_numpy(float))
        joined += int(np.isfinite(arr).sum())
    gmat = np.vstack(gaps)
    std["near_miss_any"] = np.any(np.isclose(np.abs(gmat), 0.5), axis=0)
    std["near_miss_missed_over"] = np.any(np.isclose(gmat, -0.5), axis=0)
    return std, {"legs_actual_joined": joined,
                 "legs_total": int(sum(len(std) for _ in specs)),
                 "n_near_miss_any": int(std["near_miss_any"].sum()),
                 "n_near_miss_missed_over": int(std["near_miss_missed_over"].sum())}


PERIOD_VARIANTS = [
    # (variant_id, legs_key, same_team, specs[(family, side, single)], direction)
    ("P77_NHL1P2P_TOT_YES", "main", False, [("KXNHL1PTOTAL", "YES", False), ("KXNHL2PTOTAL", "YES", False)], "positive"),
    ("P78_NBA4Q_TOT_4LEG_YES", "main", False, [("KXNBA1QTOTAL", "YES", False), ("KXNBA2QTOTAL", "YES", False), ("KXNBA3QTOTAL", "YES", False), ("KXNBA4QTOTAL", "YES", False)], "positive"),
    ("P79_NBA4Q_TOT_4LEG_NO", "main", False, [("KXNBA1QTOTAL", "NO", False), ("KXNBA2QTOTAL", "NO", False), ("KXNBA3QTOTAL", "NO", False), ("KXNBA4QTOTAL", "NO", False)], "positive"),
    ("P80_1Q2Q4Q_TOT_3LEG_YES", "main", False, [("KXNBA1QTOTAL", "YES", False), ("KXNBA2QTOTAL", "YES", False), ("KXNBA4QTOTAL", "YES", False)], "positive"),
    ("P81_1Q2Q4Q_TOT_3LEG_NO", "main", False, [("KXNBA1QTOTAL", "NO", False), ("KXNBA2QTOTAL", "NO", False), ("KXNBA4QTOTAL", "NO", False)], "positive"),
    ("P82_1Q3Q4Q_TOT_3LEG_YES", "main", False, [("KXNBA1QTOTAL", "YES", False), ("KXNBA3QTOTAL", "YES", False), ("KXNBA4QTOTAL", "YES", False)], "positive"),
    ("P83_1Q3Q4Q_TOT_3LEG_NO", "main", False, [("KXNBA1QTOTAL", "NO", False), ("KXNBA3QTOTAL", "NO", False), ("KXNBA4QTOTAL", "NO", False)], "positive"),
    ("P84_2Q3Q4Q_TOT_3LEG_YES", "main", False, [("KXNBA2QTOTAL", "YES", False), ("KXNBA3QTOTAL", "YES", False), ("KXNBA4QTOTAL", "YES", False)], "positive"),
    ("P85_2Q3Q4Q_TOT_3LEG_NO", "main", False, [("KXNBA2QTOTAL", "NO", False), ("KXNBA3QTOTAL", "NO", False), ("KXNBA4QTOTAL", "NO", False)], "positive"),
    ("P86_1Q3Q_SPREAD_SAME_NO", "main", True, [("KXNBA1QSPREAD", "NO", False), ("KXNBA3QSPREAD", "NO", False)], "positive"),
    ("P87_1Q4Q_SPREAD_SAME_NO", "main", True, [("KXNBA1QSPREAD", "NO", False), ("KXNBA4QSPREAD", "NO", False)], "positive"),
    ("P88_2Q3Q_SPREAD_SAME_NO", "main", True, [("KXNBA2QSPREAD", "NO", False), ("KXNBA3QSPREAD", "NO", False)], "positive"),
    ("P89_2Q4Q_SPREAD_SAME_NO", "main", True, [("KXNBA2QSPREAD", "NO", False), ("KXNBA4QSPREAD", "NO", False)], "positive"),
    ("P90_1H3Q_SPREAD_SAME_NO", "main", True, [("KXNBA1HSPREAD", "NO", False), ("KXNBA3QSPREAD", "NO", False)], "positive"),
    ("P91_1H4Q_SPREAD_SAME_NO", "main", True, [("KXNBA1HSPREAD", "NO", False), ("KXNBA4QSPREAD", "NO", False)], "positive"),
    ("P92_1Q4Q_WIN_SAME_NO", "win", True, [("KXNBA1Q", "NO", False), ("KXNBA4Q", "NO", False)], "positive"),
    ("P93_3Q4Q_WIN_SAME_NO", "win", True, [("KXNBA3Q", "NO", False), ("KXNBA4Q", "NO", False)], "positive"),
]


# ---------------------------------------------------------------------------
# Cross-sport book prop pairs (NFL/NHL, real-vig book contract, historical)
# ---------------------------------------------------------------------------
def build_book_prop_legs():
    raw = pd.read_parquet(inp("book_legs.parquet"))
    audits = {
        "source": "fs_parlay_legs.parquet redacted to real-vig book_contract rows only; translated_main_fair rows used=0",
        "row_counts_by_sport": raw.groupby("sport").size().astype(int).to_dict(),
        "price_sources": raw.price_source.value_counts().astype(int).to_dict(),
        "max_date_allowed": MAX_DATE,
    }
    t0 = raw[(raw.sport.isin(["NFL", "NHL"])) & (raw.price_source == "book_contract")].copy()
    t0["date"] = t0["date"].astype(str)
    t0["gid"] = t0["gid"].astype(str)
    t0["player_key"] = t0["player_key"].astype(str)
    t0["market"] = t0["market"].astype(str)
    t0["season"] = t0["season"].astype(str)
    for c in ("line", "ask", "fair", "hit", "actual"):
        t0[c] = pd.to_numeric(t0[c], errors="coerce")
    t0 = t0[t0["hit"].isin([0, 1])].copy()
    yes = t0[t0.side == "YES"].copy()
    no = t0[t0.side == "NO"].copy()
    yes["dist"] = (yes["fair"] - 0.5).abs()
    sel = yes.sort_values(["dist", "line", "entity"]).drop_duplicates(
        ["date", "gid", "player_key", "market"]).copy()
    k = ["date", "gid", "player_key", "market", "line"]
    sport_map = t0[["market", "sport"]].drop_duplicates().set_index("market")["sport"].to_dict()
    sel = sel.copy()
    sel["sport"] = sel["market"].map(sport_map)
    m = sel[["date", "gid", "player_key", "market", "line", "season", "sport",
             "hit", "fair", "ask", "actual"]].merge(
        no[["date", "gid", "player_key", "market", "line", "hit", "fair", "ask"]],
        on=k, how="inner", suffixes=("_y", "_n"))
    parts = []
    for side_tag, suffix in (("yes", "_y"), ("no", "_n")):
        t = pd.DataFrame({
            "sport": m["sport"].astype(str),
            "date": m["date"].astype(str), "gid": m["gid"].astype(str),
            "player_key": m["player_key"].astype(str), "season": m["season"].astype(str),
            "mk": m["market"].astype(str), "side": side_tag,
            "y_side": m["hit" + suffix].astype(float),
            "p_side": m["fair" + suffix].astype(float),
            "price_side": m["ask" + suffix].astype(float),
            "bid_side": m["ask" + suffix].astype(float),
            "actual": m["actual"].astype(float),
            "line": m["line"].astype(float),
            "ticker": (m["date"].astype(str) + "|" + m["gid"].astype(str) + "|" +
                       m["player_key"].astype(str) + "|" + m["market"].astype(str)),
        })
        parts.append(t)
    legs = pd.concat(parts, ignore_index=True)
    audits.update({
        "main_line_legs_yes_no_joined": int(len(m)),
        "selected_legs": int(len(legs)),
        "markets_used": t0["market"].value_counts().astype(int).to_dict(),
        "seasons": t0["season"].value_counts().astype(int).to_dict(),
        "date_min": str(m["date"].min()) if len(m) else None,
        "date_max": str(m["date"].max()) if len(m) else None,
        "main_lines_by_sport_market": m.groupby(["sport", "market"]).size().astype(int).to_dict(),
    })
    return legs, audits


def make_same_player_pairs(legs, mk1, mk2, side):
    cols = ["date", "gid", "player_key", "season", "actual", "line", "y_side", "p_side",
            "price_side", "bid_side"]
    A = legs[(legs.mk == mk1) & (legs.side == side)][cols].copy()
    B = legs[(legs.mk == mk2) & (legs.side == side)][cols].copy()
    B = B.rename(columns={c: f"{c}_2" for c in cols if c not in ("date", "gid", "season", "player_key")})
    A = A.rename(columns={c: f"{c}_1" for c in cols if c not in ("date", "gid", "season", "player_key")})
    m = A.merge(B, on=["date", "gid", "player_key", "season"], how="inner")
    if len(m) == 0:
        return m
    out = pd.DataFrame()
    out["date"] = m["date"].astype(str)
    out["gid"] = m["gid"].astype(str)
    out["season"] = m["season"].astype(str)
    for i in (1, 2):
        for c in ("y", "p", "price", "bid_side", "actual", "line"):
            src = f"{c}_side_{i}" if c in ("y", "p", "price", "bid_side") else f"{c}_{i}"
            if c == "bid_side":
                src = f"bid_side_{i}"
            out[f"{c}_{i}"] = pd.to_numeric(m[src], errors="coerce")
    return out


BOOK_PROP_VARIANTS = [
    ("Q27_NFL_RECYDS_REC_OO", "NFL", "player_reception_yds", "player_receptions", "yes", "positive"),
    ("Q28_NFL_RECYDS_REC_UU", "NFL", "player_reception_yds", "player_receptions", "no", "positive"),
    ("Q29_NFL_RECYDS_RUSHYDS_OO", "NFL", "player_reception_yds", "player_rush_yds", "yes", "positive"),
    ("Q30_NFL_RECYDS_RUSHYDS_UU", "NFL", "player_reception_yds", "player_rush_yds", "no", "positive"),
    ("Q31_NFL_REC_RUSHYDS_OO", "NFL", "player_receptions", "player_rush_yds", "yes", "positive"),
    ("Q32_NFL_REC_RUSHYDS_UU", "NFL", "player_receptions", "player_rush_yds", "no", "positive"),
    ("Q33_NHL_PTS_SOG_OO", "NHL", "player_points", "player_shots_on_goal", "yes", "positive"),
    ("Q34_NHL_PTS_SOG_UU", "NHL", "player_points", "player_shots_on_goal", "no", "positive"),
]


# ---------------------------------------------------------------------------
# F3 Dec-2026 NHL real-ask panel: player points legs, teammate pairs, hybrids
# ---------------------------------------------------------------------------
NHL_TEAM_TOKENS = {
    "ANA", "ARI", "BOS", "BUF", "CGY", "CAR", "CHI", "COL", "CBJ", "DAL", "DET",
    "EDM", "FLA", "LA", "MIN", "MTL", "NSH", "NJ", "NYI", "NYR", "OTT", "PHI",
    "PIT", "SJ", "SEA", "STL", "TB", "TOR", "UTA", "VAN", "VGK", "WSH", "WPG",
    "LAK", "NJD", "SJS", "TBL",
}


def parse_nhl_team(tok, code):
    rem = str(tok)[7:]
    out = []
    for i in range(2, len(rem) - 1):
        a, b = rem[:i], rem[i:]
        if a in NHL_TEAM_TOKENS and b in NHL_TEAM_TOKENS:
            out.append((a, b))
    out = list(dict.fromkeys(out))
    if not out:
        return None
    for a, b in out:
        if str(code).startswith(a) and not str(code).startswith(b):
            return a
        if str(code).startswith(b) and not str(code).startswith(a):
            return b
    return None


def build_f3_nhl_legs():
    f3 = pd.read_parquet(inp("f3_panel.parquet"))
    f3_any = f3.copy()
    f3_any["date"] = f3_any["date"].astype(str)
    f3_et_mismatch = int((pd.to_datetime(f3_any["gsu"], utc=True).dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d") != f3_any["date"]).sum())
    nhl = f3_any[(f3_any.sport == "NHL") & (f3_any.date <= MAX_DATE)].copy()
    nhl["tok"] = nhl["game_key"].astype(str).str.split("|").str[-1]
    nhl["code"] = nhl["ticker"].astype(str).str.split("-").str[-2]
    team_map = {}
    for tok, code in set(zip(nhl["tok"], nhl["code"])):
        team_map[(tok, code)] = parse_nhl_team(tok, code)
    nhl["team_parse"] = [team_map[(t, c)] for t, c in zip(nhl["tok"], nhl["code"])]
    # ticker -> pid/gid map (for actual points join only)
    mmap = pd.read_parquet(inp("nhl_f3_map.parquet"))[["ticker", "pid", "team", "gid"]].copy()
    mmap = mmap.drop_duplicates("ticker").rename(
        columns={"team": "team_map", "gid": "gid_num"})
    nhl = nhl.merge(mmap, on="ticker", how="left")
    nhl["team"] = nhl["team_parse"].fillna(nhl["team_map"])
    box = pd.read_parquet(inp("nhl_box.parquet"))
    box["date_et"] = box["date_et"].astype(str)
    box = box[box["date_et"] <= MAX_DATE].copy()
    box = box.rename(columns={"gid": "gid_num", "date_et": "date", "y_points": "actual_pts"})
    box = box[["gid_num", "pid", "date", "actual_pts"]].drop_duplicates(["gid_num", "pid", "date"])
    nhl["gid_num"] = nhl["gid_num"].astype(str)
    nhl["pid"] = nhl["pid"].astype(str)
    nhl["date"] = nhl["date"].astype(str)
    nhl = nhl.merge(box, on=["gid_num", "pid", "date"], how="left")
    # one rung per game x player x side closest to 0.5 ask; band [0.20, 0.80]
    nhl["dist"] = (nhl["ask"].astype(float) - 0.5).abs()
    sel = nhl[(nhl["ask"] >= 0.20) & (nhl["ask"] <= 0.80)].copy()
    sel = sel.sort_values(["dist", "ticker"]).drop_duplicates(
        ["game_key", "player", "side"]).copy()
    legs = pd.DataFrame({
        "date": sel["date"].astype(str),
        "gid": sel["game_key"].astype(str),
        "tok": sel["tok"].astype(str),
        "ticker": sel["ticker"].astype(str),
        "player": sel["player"].astype(str),
        "pid": sel["pid"].fillna("").astype(str),
        "team": sel["team"].fillna("").astype(str),
        "side": sel["side"].astype(str),
        "mk": "points",
        "line": pd.to_numeric(sel["line"], errors="coerce"),
        "y_side": sel["hit"].astype(float),
        "p_side": pd.to_numeric(sel["mid"], errors="coerce"),
        "price_side": pd.to_numeric(sel["ask"], errors="coerce"),
        "bid_side": pd.to_numeric(sel["bid"], errors="coerce"),
        "actual": pd.to_numeric(sel["actual_pts"], errors="coerce"),
        "season": "F3",
    })
    stats = {
        "f3_panel_rows_side": int(len(f3)),
        "f3_tickers": int(f3.ticker.nunique()),
        "f3_games": int(f3.game_key.nunique()),
        "f3_dates": int(f3.date.nunique()),
        "f3_date_min": str(f3.date.min()),
        "f3_date_max": str(f3.date.max()),
        "f3_et_mismatch_rows": f3_et_mismatch,
        "f3_nov28_29_rows": int(f3.date.isin(["2026-11-28", "2026-11-29"]).sum()),
        "f3_spread_max": float(f3["spread"].max()),
        "f3_hits_binary": bool(f3["hit"].isin([0, 1]).all()),
        "nhl_rows_side": int(len(nhl)),
        "nhl_tickers": int(nhl.ticker.nunique()),
        "nhl_games": int(nhl.game_key.nunique()),
        "nhl_dates": int(nhl.date.nunique()),
        "nhl_date_min": str(nhl.date.min()),
        "nhl_date_max": str(nhl.date.max()),
        "nhl_team_parse_coverage": float(nhl.team.notna().mean()),
        "nhl_selected_legs": int(len(legs)),
        "nhl_selected_with_pid": int((legs.pid != "").sum()),
        "nhl_selected_with_team": int((legs.team != "").sum()),
        "nhl_selected_with_actual": int(legs.actual.notna().sum()),
        "nhl_selected_dates": int(legs.date.nunique()),
    }
    return legs, stats


def make_nhl_teammate_pairs(legs, side):
    cols = ["date", "gid", "pid", "player", "team", "actual", "line", "y_side",
            "p_side", "price_side", "bid_side", "ticker"]
    t = legs[(legs.side == side) & (legs.team.fillna("") != "") &
             (legs.pid.fillna("").astype(str) != "")].copy()
    if len(t) == 0:
        return pd.DataFrame()
    t = t.sort_values(["date", "gid", "team", "line", "ticker"],
                      ascending=[True, True, True, False, True])
    t = t.drop_duplicates(["date", "gid", "team", "pid"], keep="first")
    t["rk"] = t.groupby(["date", "gid", "team"]).cumcount()
    t = t[t["rk"] < 2].copy()
    A = t[t["rk"] == 0][cols].copy()
    B = t[t["rk"] == 1][cols].copy()
    ren = [c for c in cols if c not in ("date", "gid", "team")]
    B = B.rename(columns={c: f"{c}_2" for c in ren})
    m = A.merge(B, on=["date", "gid", "team"], how="inner")
    if len(m) == 0:
        return m
    out = pd.DataFrame()
    out["date"] = m["date"].astype(str)
    out["gid"] = m["gid"].astype(str)
    out["team"] = m["team"].astype(str)
    for i, suf in ((1, ""), (2, "_2")):
        out[f"y_{i}"] = m[f"y_side{suf}"].astype(float)
        out[f"p_{i}"] = m[f"p_side{suf}"].astype(float)
        out[f"price_{i}"] = m[f"price_side{suf}"].astype(float)
        out[f"bid_side_{i}"] = m[f"bid_side{suf}"].astype(float)
        out[f"actual_{i}"] = pd.to_numeric(m[f"actual{suf}"], errors="coerce")
        out[f"line_{i}"] = pd.to_numeric(m[f"line{suf}"], errors="coerce")
    return out


F3_NHL_TEAM_VARIANTS = [
    ("Q35_NHL_TEAM_PTS_OO", "yes", "positive"),
    ("Q36_NHL_TEAM_PTS_UU", "no", "positive"),
]


def period_actual_for_rows(gid, fam, team, amap):
    vals = []
    for gk, tm in zip(gid, team):
        d = amap.get(str(gk))
        val = np.nan
        if d is not None:
            if fam in TOTAL_FAMS:
                pn = TOTAL_FAMS[fam]
                val = float(d[f"{pn}_home"]) + float(d[f"{pn}_away"])
            elif fam in TEAMTOTAL_FAMS:
                pn = TEAMTOTAL_FAMS[fam]
                if str(tm) == d["home"]:
                    val = float(d[f"{pn}_home"])
                elif str(tm) == d["away"]:
                    val = float(d[f"{pn}_away"])
        vals.append(val)
    return np.asarray(vals, float)


def make_nhl_hybrid(f3_legs, period_main, amap, fam):
    f = f3_legs[f3_legs.side == "yes"].copy()
    p = period_main[(period_main.family == fam) & (period_main.side == "YES")].copy()
    if len(f) == 0 or len(p) == 0:
        return pd.DataFrame()
    p["tok"] = p["game_key"].astype(str)
    p["date"] = p["et_date"].astype(str)
    p["team"] = "ANY"
    cols_p = ["tok", "date", "y", "p_mid", "price", "bid_side", "strike"]
    pk = p[cols_p].rename(columns={"y": "y_2", "p_mid": "p_2", "price": "price_2",
                                   "bid_side": "bid_side_2", "strike": "line_2"})
    fk = f[["tok", "date", "player", "pid", "team", "y_side", "p_side", "price_side",
            "bid_side", "actual", "line"]].rename(columns={
        "y_side": "y_1", "p_side": "p_1", "price_side": "price_1",
        "bid_side": "bid_side_1", "actual": "actual_1", "line": "line_1"})
    m = fk.merge(pk, on=["tok", "date"], how="inner")
    if len(m) == 0:
        return m
    out = pd.DataFrame({
        "date": m["date"].astype(str),
        "gid": m["tok"].astype(str),
        "y_1": m["y_1"].astype(float), "y_2": m["y_2"].astype(float),
        "p_1": m["p_1"].astype(float), "p_2": m["p_2"].astype(float),
        "price_1": m["price_1"].astype(float), "price_2": m["price_2"].astype(float),
        "bid_side_1": m["bid_side_1"].astype(float), "bid_side_2": m["bid_side_2"].astype(float),
        "actual_1": pd.to_numeric(m["actual_1"], errors="coerce"),
        "line_1": pd.to_numeric(m["line_1"], errors="coerce"),
        "line_2": pd.to_numeric(m["line_2"], errors="coerce"),
    })
    out["actual_2"] = period_actual_for_rows(out["gid"], fam, ["ANY"] * len(out), amap)
    return out


F3_NHL_HYBRID_VARIANTS = [
    ("H09_NHLPTS_1PTOT_OO", "KXNHL1PTOTAL", "YES"),
    ("H10_NHLPTS_2PTOT_OO", "KXNHL2PTOTAL", "YES"),
    ("H11_NHLPTS_3PTOT_OO", "KXNHL3PTOTAL", "YES"),
]


# ---------------------------------------------------------------------------
# NCAAB historical real-vig book game stacks
# ---------------------------------------------------------------------------
def build_ncaab_book_legs():
    raw = pd.read_parquet(inp("book_legs.parquet"))
    t = raw[(raw.sport == "NCAAB") & (raw.price_source == "book_game_contract")].copy()
    t["date"] = t["date"].astype(str)
    t["gid"] = t["gid"].astype(str)
    t["season"] = t["season"].astype(str)
    parts = t["entity"].astype(str).str.split("|", expand=True)
    t["mkt"] = parts[1].astype(str)
    t["lab"] = parts[2].astype(str)
    for c in ("line", "ask", "fair", "hit"):
        t[c] = pd.to_numeric(t[c], errors="coerce")
    t = t[t["hit"].isin([0, 1])].copy()
    audits = {
        "source": "fs_parlay_legs.parquet redacted to real-vig book_game_contract rows only; translated_main_fair rows used=0",
        "rows": int(len(t)), "games": int(t.gid.nunique()),
        "markets": t["mkt"].value_counts().astype(int).to_dict(),
        "seasons": t["season"].value_counts().astype(int).to_dict(),
        "date_min": str(t["date"].min()), "date_max": str(t["date"].max()),
        "max_date_allowed": MAX_DATE,
    }
    out_rows = []
    # spread: YES row (lab home_or_over/away_or_under) and NO row (lab opp) share line
    sp = t[t.mkt == "spread"]
    sy = sp[sp.side == "YES"][["date", "gid", "season", "line", "hit", "fair", "ask", "lab"]]
    sn = sp[sp.side == "NO"][["date", "gid", "line", "hit", "fair", "ask"]]
    sj = sy.merge(sn, on=["date", "gid", "line"], how="inner", suffixes=("_y", "_n"))
    fav_is_yes = sj["line"].to_numpy(float) < 0
    fav_hit = np.where(fav_is_yes, sj["hit_y"].to_numpy(float), sj["hit_n"].to_numpy(float))
    dog_hit = 1.0 - fav_hit
    fav_p = np.where(fav_is_yes, sj["fair_y"].to_numpy(float), sj["fair_n"].to_numpy(float))
    dog_p = np.where(fav_is_yes, sj["fair_n"].to_numpy(float), sj["fair_y"].to_numpy(float))
    fav_ask = np.where(fav_is_yes, sj["ask_y"].to_numpy(float), sj["ask_n"].to_numpy(float))
    dog_ask = np.where(fav_is_yes, sj["ask_n"].to_numpy(float), sj["ask_y"].to_numpy(float))
    for kind, yv, pv, av in (("FAV", fav_hit, fav_p, fav_ask), ("DOG", dog_hit, dog_p, dog_ask)):
        out_rows.append(pd.DataFrame({
            "date": sj["date"].astype(str), "gid": sj["gid"].astype(str),
            "season": sj["season"].astype(str), "kind": kind,
            "y_side": yv, "p_side": pv, "price_side": av, "bid_side": av,
            "line": sj["line"].to_numpy(float),
        }))
    # total: YES row label home_or_over => over; label away_or_under => under
    tt = t[t.mkt == "total"]
    ty = tt[tt.side == "YES"][["date", "gid", "season", "line", "hit", "fair", "ask", "lab"]]
    tn = tt[tt.side == "NO"][["date", "gid", "line", "hit", "fair", "ask"]]
    tj = ty.merge(tn, on=["date", "gid", "line"], how="inner", suffixes=("_y", "_n"))
    yes_is_over = (tj["lab"] == "home_or_over").to_numpy()
    over_hit = np.where(yes_is_over, tj["hit_y"].to_numpy(float), tj["hit_n"].to_numpy(float))
    under_hit = 1.0 - over_hit
    over_p = np.where(yes_is_over, tj["fair_y"].to_numpy(float), tj["fair_n"].to_numpy(float))
    under_p = np.where(yes_is_over, tj["fair_n"].to_numpy(float), tj["fair_y"].to_numpy(float))
    over_ask = np.where(yes_is_over, tj["ask_y"].to_numpy(float), tj["ask_n"].to_numpy(float))
    under_ask = np.where(yes_is_over, tj["ask_n"].to_numpy(float), tj["ask_y"].to_numpy(float))
    for kind, yv, pv, av in (("OVER", over_hit, over_p, over_ask), ("UNDER", under_hit, under_p, under_ask)):
        out_rows.append(pd.DataFrame({
            "date": tj["date"].astype(str), "gid": tj["gid"].astype(str),
            "season": tj["season"].astype(str), "kind": kind,
            "y_side": yv, "p_side": pv, "price_side": av, "bid_side": av,
            "line": tj["line"].to_numpy(float),
        }))
    legs = pd.concat(out_rows, ignore_index=True)
    audits["spread_games"] = int(sj.gid.nunique())
    audits["total_games"] = int(tj.gid.nunique())
    audits["selected_legs"] = int(len(legs))
    return legs, audits


def make_ncaab_pair(legs, kind_a, kind_b):
    cols = ["date", "gid", "season", "y_side", "p_side", "price_side", "bid_side", "line"]
    A = legs[legs.kind == kind_a][cols].copy()
    B = legs[legs.kind == kind_b][cols].copy()
    A = A.rename(columns={c: f"{c}_1" for c in cols if c not in ("date", "gid", "season")})
    B = B.rename(columns={c: f"{c}_2" for c in cols if c not in ("date", "gid", "season")})
    m = A.merge(B, on=["date", "gid", "season"], how="inner")
    if len(m) == 0:
        return m
    out = pd.DataFrame()
    out["date"] = m["date"].astype(str)
    out["gid"] = m["gid"].astype(str)
    for i in (1, 2):
        out[f"y_{i}"] = m[f"y_side_{i}"].astype(float)
        out[f"p_{i}"] = m[f"p_side_{i}"].astype(float)
        out[f"price_{i}"] = m[f"price_side_{i}"].astype(float)
        out[f"bid_side_{i}"] = m[f"bid_side_{i}"].astype(float)
        out[f"line_{i}"] = pd.to_numeric(m[f"line_{i}"], errors="coerce")
    return out


BOOK_GAME_VARIANTS = [
    ("N09_NCAAB_FAVSPREAD_TOT_YY", "FAV", "OVER", "positive"),
    ("N10_NCAAB_FAVSPREAD_TOT_YN", "FAV", "UNDER", "negative"),
    ("N11_NCAAB_FAVSPREAD_TOT_NY", "DOG", "OVER", "negative"),
    ("N12_NCAAB_FAVSPREAD_TOT_NN", "DOG", "UNDER", "positive"),
]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    local_cov = {}
    try:
        local_cov = json.load(open(inp("local_coverage.json")))
    except Exception:
        local_cov = {}

    log("loading and auditing panels ...")
    period_raw = pd.read_parquet(inp("period_panel.parquet"))
    period_raw["spread"] = period_raw["ask"].astype(float) - period_raw["bid"].astype(float)
    period_raw["team"] = period_raw["team"].fillna("ANY").astype(str)
    period_raw["et_date"] = period_raw["et_date"].astype(str)
    raw_main = period_raw[period_raw["spread"] <= 0.05].copy()
    period_audit = {
        "rows_raw_loader": int(len(raw_main)),
        "dates_raw": int(raw_main.et_date.nunique()),
        "date_min": str(raw_main.et_date.min()), "date_max": str(raw_main.et_date.max()),
        "sports": raw_main.sport.value_counts().to_dict(),
        "spread_filter": "ask-bid <= 0.05",
        "et_slate_date_rule": "close_time UTC -> America/New_York (loader); no raw UTC [:10] slicing",
        "nov28_29_rows": int(raw_main.et_date.isin(["2026-11-28", "2026-11-29"]).sum()),
        "max_date_allowed": MAX_DATE,
        "source_cache": "period_panel.parquet derived from research/strategy_lab/leg_selection_grid_data/periods/snapshots.json + mk_*.json via period_loader.load_period_panel()",
    }
    legs_main = build_period_legs(period_raw, (0.85, 0.95, 0.88), winner_only=False)
    legs_win = build_period_legs(period_raw, (0.60, 0.95, 0.85), winner_only=True)
    period_legs = {"main": legs_main, "win": legs_win}
    period_audit["selected_legs_main_85_95"] = int(len(legs_main))
    period_audit["selected_legs_win_60_95"] = int(len(legs_win))
    period_dates = sorted(legs_main.et_date.unique().tolist())
    period_folds, period_oos, period_start = expanding_folds(period_dates)
    amap, n_actual_games = build_period_actual_map()
    period_audit["actual_map_games"] = int(n_actual_games)

    book_legs, book_audit = build_book_prop_legs()
    f3_nhl_legs, nhl_f3_audit = build_f3_nhl_legs()
    ncaab_legs, ncaab_audit = build_ncaab_book_legs()

    f3_global = {
        "f3_panel_rows_side": nhl_f3_audit["f3_panel_rows_side"],
        "f3_tickers": nhl_f3_audit["f3_tickers"],
        "f3_games": nhl_f3_audit["f3_games"],
        "f3_dates": nhl_f3_audit["f3_dates"],
        "f3_date_min": nhl_f3_audit["f3_date_min"],
        "f3_date_max": nhl_f3_audit["f3_date_max"],
        "f3_et_mismatch_rows": nhl_f3_audit["f3_et_mismatch_rows"],
        "f3_nov28_29_rows": nhl_f3_audit["f3_nov28_29_rows"],
        "f3_spread_max": nhl_f3_audit["f3_spread_max"],
        "f3_hits_binary": nhl_f3_audit["f3_hits_binary"],
        "quote_time_log_snap_files": int(local_cov.get("quote_time_log_snap_files", 0)),
        "results_jsonl_binary_rows": int(local_cov.get("results_jsonl_binary_rows", 0)),
        "f3_panel_coverage_gate_15_dates_23k_tickers": bool(
            nhl_f3_audit["f3_dates"] >= 15 and nhl_f3_audit["f3_tickers"] >= 23000
            and int(local_cov.get("results_jsonl_binary_rows", 0)) >= 23000),
        "max_date_allowed": MAX_DATE,
    }
    log(f"period dates={len(period_dates)} main={len(legs_main)} win={len(legs_win)}; "
        f"book prop legs={len(book_legs)}; F3 NHL legs={len(f3_nhl_legs)} dates={nhl_f3_audit['nhl_dates']}; "
        f"NCAAB legs={len(ncaab_legs)}; F3 gate={f3_global['f3_panel_coverage_gate_15_dates_23k_tickers']}")

    ledger = []
    cal_summary_rows = []
    cal_bins_rows = []
    oos_pred_frames = {}
    near_miss_rows = []

    def add_cal_rows(panel, fold, vid, k, direction, cal):
        cal_summary_rows.append({
            "panel": panel, "fold": fold, "variant": vid, "k": k,
            **{kk: cal[kk] for kk in CAL_SUM_KEYS}})
        for b in cal["_bins_dep"]:
            cal_bins_rows.append({"panel": panel, "fold": fold, "variant": vid,
                                  "model": "p_dep", **b})
        ledger.append({"test_type": "calibration", "panel": panel, "fold": fold,
                       "subset": "all", "variant": vid, "direction": direction,
                       "n": cal["n_test"], "delta_brier": cal["delta_brier"],
                       "p_delta_brier_pos": cal["p_delta_brier_pos"],
                       "brier_ind": cal["brier_ind"], "brier_dep": cal["brier_dep"],
                       "brier_market": cal["brier_market"],
                       "brier_skill_vs_market": cal["brier_skill_vs_market"]})

    # ------------------------------------------------------------------
    # Period variants (walk-forward)
    # ------------------------------------------------------------------
    log(f"evaluating {len(PERIOD_VARIANTS)} period variants ...")
    period_results = []
    period_fold_audit = {}
    period_nm_audit = {}
    for vi, (vid, legs_key, same_team, specs, direction) in enumerate(PERIOD_VARIANTS):
        k = len(specs)
        lt = period_legs[legs_key]
        m = merge_period_legs(lt, specs, same_team)
        if len(m) == 0:
            period_results.append({"variant": vid, "legs_key": legs_key, "k": k, "n": 0,
                                   "underpowered": True})
            continue
        std = standardize_period(m, k)
        rec = {"variant": vid, "legs_key": legs_key, "k": k, "direction": direction,
               "legs": [f"{s[0]}|{s[1]}" for s in specs], "folds": {}, "oos": None}
        is_line_variant = all(fam in LINE_FAMS for fam, _, _ in specs)
        if is_line_variant:
            std, nm_aud = attach_period_actuals(std, specs, amap)
            period_nm_audit[vid] = nm_aud
        for fi, (fname, train_dates, test_dates) in enumerate(period_folds + [period_oos]):
            tr = std[std.date.isin(train_dates)]
            te = std[std.date.isin(test_dates)]
            if fname == "OOS":
                period_fold_audit[vid] = check_fold_clean(std, train_dates, test_dates)
            met = core_metrics(te, k, direction, B_BOOT, SEED + vi * 100 + fi * 7,
                               real_ask=True) if len(te) else None
            if met is None:
                continue
            cal = calibration_metrics(tr, te, k, True, B_BOOT, SEED + vi * 100 + fi * 7 + 3)
            if cal is not None:
                met.update({kk: cal[kk] for kk in CAL_KEYS})
                if fname == "OOS":
                    add_cal_rows("period", fname, vid, k, direction, cal)
            ledger.append(ledger_row("formal", "period", fname, "all", vid, direction, met))
            rec["folds"][fname] = met
            if fname == "OOS":
                rec["oos"] = met
                pdep = cal["_pdep"] if cal is not None else prod_cols(te, "p_", k)
                pm = prod_cols(te, "price_", k)
                yy = prod_cols(te, "y_", k)
                oos_pred_frames[vid] = pd.DataFrame({
                    "variant": vid, "date": te["date"].values, "gid": te["gid"].values,
                    "outcome": yy, "p_market": pm,
                    "p_model": np.clip(pdep, 1e-6, 1 - 1e-6)})
        period_results.append(rec)

    # Period near-miss & inverse diagnostics (line-based American NBA/NHL variants only)
    log("period near-miss and inverse-side diagnostics ...")
    nm_period_variants = [v for v in PERIOD_VARIANTS if all(fam in LINE_FAMS for fam, _, _ in v[3])]
    for vi, (vid, legs_key, same_team, specs, direction) in enumerate(nm_period_variants):
        k = len(specs)
        m = merge_period_legs(period_legs[legs_key], specs, same_team)
        if len(m) == 0:
            continue
        std = standardize_period(m, k)
        std, nm_aud = attach_period_actuals(std, specs, amap)
        std = std[std.date.isin(period_oos[2])].copy()
        if len(std) == 0:
            continue
        for subset_name in ("near_miss_any", "near_miss_missed_over"):
            sub = std[std[subset_name]].copy()
            for tag, frame in (("side", sub), ("inv", make_inverse_df(sub, k, True))):
                duse = direction if tag == "side" else ("negative" if direction == "positive" else "positive")
                met = core_metrics(frame, k, duse, B_BOOT,
                                   SEED + 900 + vi * 17 + (0 if tag == "side" else 5),
                                   real_ask=True) if len(frame) else None
                if met is None:
                    continue
                row = ledger_row("near_miss", "period", "OOS", subset_name,
                                 f"{vid}|{tag}", duse, met)
                row["post_game_diagnostic"] = True
                row["side_tag"] = tag
                ledger.append(row)
                near_miss_rows.append(row)
    period_nm_oos_audit = {}
    for vid, nm_aud in period_nm_audit.items():
        lr = [r for r in near_miss_rows if str(r.get("variant", "")).startswith(vid + "|")]
        period_nm_oos_audit[vid] = {"n_oos_near_miss_any": int(nm_aud["n_near_miss_any"]),
                                    "n_oos_near_miss_missed_over": int(nm_aud["n_near_miss_missed_over"]),
                                    "near_miss_rows_evaluated": int(len(lr))}

    # ------------------------------------------------------------------
    # Book prop pairs (NFL/NHL real-vig book, historical season folds)
    # ------------------------------------------------------------------
    log(f"evaluating {len(BOOK_PROP_VARIANTS)} book prop pair variants ...")
    hist_folds = [("F1", {"2023-24"}, {"2024-25"}),
                  ("F2", {"2023-24", "2024-25"}, {"2025-26"})]
    book_prop_results = []
    book_prop_nm_audit = {}
    for vi, (vid, sport, mk1, mk2, side, direction) in enumerate(BOOK_PROP_VARIANTS):
        std_all = make_same_player_pairs(book_legs[book_legs.sport == sport] if "sport" in book_legs.columns else book_legs,
                                         mk1, mk2, side)
        k = 2
        rec = {"variant": vid, "k": k, "direction": direction,
               "legs": [f"{mk1}|{side}", f"{mk2}|{side}"], "sport": sport,
               "folds": {}, "oos": None}
        if len(std_all) == 0:
            book_prop_results.append({"variant": vid, "k": k, "n": 0, "underpowered": True,
                                      "legs": rec["legs"], "folds": {}, "oos": None})
            continue
        for fi, (fname, train_seasons, test_seasons) in enumerate(hist_folds):
            tr = std_all[std_all.season.isin(train_seasons)]
            te = std_all[std_all.season.isin(test_seasons)]
            if len(te) == 0:
                continue
            met = core_metrics(te, k, direction, B_BOOT, SEED + 400 + vi * 100 + fi * 7,
                               real_ask=False)
            cal = calibration_metrics(tr, te, k, False, B_BOOT, SEED + 450 + vi * 100 + fi * 7)
            if met is not None and cal is not None:
                met.update({kk: cal[kk] for kk in CAL_KEYS})
                add_cal_rows("book_props", fname, vid, k, direction, cal)
            ledger.append(ledger_row("formal", "book_props", fname, "all", vid, direction, met))
            rec["folds"][fname] = met
        rec["oos"] = rec["folds"].get("F2")
        book_prop_results.append(rec)
        # near-miss & inverse on F2 (2025-26)
        f2 = std_all[std_all.season.isin({"2025-26"})].copy()
        if len(f2):
            gaps = []
            for i in (1, 2):
                g = pd.to_numeric(f2[f"actual_{i}"], errors="coerce") - pd.to_numeric(f2[f"line_{i}"], errors="coerce")
                gaps.append(g.to_numpy(float))
            gmat = np.vstack(gaps)
            f2["near_miss_any"] = np.any(np.isclose(np.abs(gmat), 0.5), axis=0)
            f2["near_miss_missed_over"] = np.any(np.isclose(gmat, -0.5), axis=0)
            book_prop_nm_audit[vid] = {
                "panel": "book_props_F2", "n": int(len(f2)),
                "n_near_miss_any": int(f2["near_miss_any"].sum()),
                "n_near_miss_missed_over": int(f2["near_miss_missed_over"].sum()),
                "n_actual_joined_leg1": int(pd.to_numeric(f2["actual_1"], errors="coerce").notna().sum()),
                "n_actual_joined_leg2": int(pd.to_numeric(f2["actual_2"], errors="coerce").notna().sum()),
            }
            for subset_name in ("near_miss_any", "near_miss_missed_over"):
                sub = f2[f2[subset_name]].copy()
                for tag, frame in (("side", sub), ("inv", make_inverse_df(sub, k, False))):
                    duse = direction if tag == "side" else ("negative" if direction == "positive" else "positive")
                    met = core_metrics(frame, k, duse, B_BOOT,
                                       SEED + 1300 + vi * 17 + (0 if tag == "side" else 5),
                                       real_ask=False) if len(frame) else None
                    if met is None:
                        continue
                    row = ledger_row("near_miss", "book_props_F2", "F2", subset_name,
                                     f"{vid}|{tag}", duse, met)
                    row["post_game_diagnostic"] = True
                    row["side_tag"] = tag
                    ledger.append(row)
                    near_miss_rows.append(row)

    # ------------------------------------------------------------------
    # F3 NHL teammate points pairs (real Kalshi asks, walk-forward over F3 dates)
    # ------------------------------------------------------------------
    log(f"evaluating {len(F3_NHL_TEAM_VARIANTS)} F3 NHL teammate variants ...")
    nhl_dates = sorted(f3_nhl_legs.date.astype(str).unique().tolist())
    nhl_folds, nhl_oos, nhl_start = expanding_folds(nhl_dates)
    f3_nhl_team_results = []
    f3_nhl_team_fold_audit = {}
    f3_nhl_team_nm_audit = {}
    for vi, (vid, side, direction) in enumerate(F3_NHL_TEAM_VARIANTS):
        h = make_nhl_teammate_pairs(f3_nhl_legs, side)
        k = 2
        rec = {"variant": vid, "k": k, "direction": direction,
               "legs": ["player_points|" + side, "player_points|" + side],
               "folds": {}, "oos": None}
        if len(h) == 0:
            f3_nhl_team_results.append({"variant": vid, "k": k, "n": 0, "underpowered": True,
                                        "folds": {}, "oos": None})
            continue
        h["date"] = h["date"].astype(str)
        h["gid"] = h["gid"].astype(str)
        gaps = []
        for i in (1, 2):
            g = pd.to_numeric(h[f"actual_{i}"], errors="coerce") - pd.to_numeric(h[f"line_{i}"], errors="coerce")
            gaps.append(g.to_numpy(float))
        gmat = np.vstack(gaps)
        h["near_miss_any"] = np.any(np.isclose(np.abs(gmat), 0.5), axis=0)
        h["near_miss_missed_over"] = np.any(np.isclose(gmat, -0.5), axis=0)
        f3_nhl_team_nm_audit[vid] = {
            "n": int(len(h)),
            "n_near_miss_any": int(h["near_miss_any"].sum()),
            "n_near_miss_missed_over": int(h["near_miss_missed_over"].sum()),
            "n_actual_joined_leg1": int(pd.to_numeric(h["actual_1"], errors="coerce").notna().sum()),
            "n_actual_joined_leg2": int(pd.to_numeric(h["actual_2"], errors="coerce").notna().sum()),
        }
        for fi, (fname, train_dates, test_dates) in enumerate(nhl_folds + [nhl_oos]):
            tr = h[h.date.isin(train_dates)]
            te = h[h.date.isin(test_dates)]
            if fname == "OOS":
                f3_nhl_team_fold_audit[vid] = check_fold_clean(h, train_dates, test_dates)
            met = core_metrics(te, k, direction, B_BOOT, SEED + 3000 + vi * 100 + fi * 7,
                               real_ask=True) if len(te) else None
            if met is None:
                continue
            cal = calibration_metrics(tr, te, k, True, B_BOOT, SEED + 3000 + vi * 100 + fi * 7 + 3)
            if cal is not None:
                met.update({kk: cal[kk] for kk in CAL_KEYS})
                if fname == "OOS":
                    add_cal_rows("f3_nhl_team", fname, vid, k, direction, cal)
            ledger.append(ledger_row("formal", "f3_nhl_team", fname, "all", vid, direction, met))
            rec["folds"][fname] = met
            if fname == "OOS":
                rec["oos"] = met
                pdep = cal["_pdep"] if cal is not None else prod_cols(te, "p_", k)
                pm = prod_cols(te, "price_", k)
                yy = prod_cols(te, "y_", k)
                oos_pred_frames[vid] = pd.DataFrame({
                    "variant": vid, "date": te["date"].values, "gid": te["gid"].values,
                    "outcome": yy, "p_market": pm,
                    "p_model": np.clip(pdep, 1e-6, 1 - 1e-6)})
        f3_nhl_team_results.append(rec)
        # near-miss & inverse on all F3 dates
        for subset_name in ("near_miss_any", "near_miss_missed_over"):
            sub = h[h[subset_name]].copy()
            for tag, frame in (("side", sub), ("inv", make_inverse_df(sub, k, True))):
                duse = direction if tag == "side" else ("negative" if direction == "positive" else "positive")
                met = core_metrics(frame, k, duse, B_BOOT,
                                   SEED + 3300 + vi * 17 + (0 if tag == "side" else 5),
                                   real_ask=True) if len(frame) else None
                if met is None:
                    continue
                row = ledger_row("near_miss", "f3_nhl_team", "F3", subset_name,
                                 f"{vid}|{tag}", duse, met)
                row["post_game_diagnostic"] = True
                row["side_tag"] = tag
                ledger.append(row)
                near_miss_rows.append(row)

    # ------------------------------------------------------------------
    # F3 NHL player points + period total hybrids (real Kalshi asks)
    # ------------------------------------------------------------------
    log(f"evaluating {len(F3_NHL_HYBRID_VARIANTS)} F3 NHL hybrid variants ...")
    hyb_dates = sorted(f3_nhl_legs.date.astype(str).unique().tolist())
    hyb_folds, hyb_oos, hyb_start = expanding_folds(hyb_dates)
    f3_nhl_hybrid_results = []
    f3_nhl_hybrid_fold_audit = {}
    f3_nhl_hybrid_nm_audit = {}
    for vi, (vid, fam, pside) in enumerate(F3_NHL_HYBRID_VARIANTS):
        h = make_nhl_hybrid(f3_nhl_legs, period_legs["main"], amap, fam)
        k = 2
        rec = {"variant": vid, "k": k, "direction": "positive",
               "legs": [f"player_points|yes", f"{fam}|{pside}"], "folds": {}, "oos": None}
        if len(h) == 0:
            f3_nhl_hybrid_results.append({"variant": vid, "k": k, "n": 0, "underpowered": True,
                                          "folds": {}, "oos": None})
            continue
        h["date"] = h["date"].astype(str)
        h["gid"] = h["gid"].astype(str)
        gaps = []
        for i in (1, 2):
            g = pd.to_numeric(h[f"actual_{i}"], errors="coerce") - pd.to_numeric(h[f"line_{i}"], errors="coerce")
            gaps.append(g.to_numpy(float))
        gmat = np.vstack(gaps)
        h["near_miss_any"] = np.any(np.isclose(np.abs(gmat), 0.5), axis=0)
        h["near_miss_missed_over"] = np.any(np.isclose(gmat, -0.5), axis=0)
        f3_nhl_hybrid_nm_audit[vid] = {
            "n": int(len(h)),
            "n_near_miss_any": int(h["near_miss_any"].sum()),
            "n_near_miss_missed_over": int(h["near_miss_missed_over"].sum()),
            "n_actual_joined_leg1": int(pd.to_numeric(h["actual_1"], errors="coerce").notna().sum()),
            "n_actual_joined_leg2": int(pd.to_numeric(h["actual_2"], errors="coerce").notna().sum()),
        }
        for fi, (fname, train_dates, test_dates) in enumerate(hyb_folds + [hyb_oos]):
            tr = h[h.date.isin(train_dates)]
            te = h[h.date.isin(test_dates)]
            if fname == "OOS":
                f3_nhl_hybrid_fold_audit[vid] = check_fold_clean(h, train_dates, test_dates)
            met = core_metrics(te, k, "positive", B_BOOT, SEED + 4000 + vi * 100 + fi * 7,
                               real_ask=True) if len(te) else None
            if met is None:
                continue
            cal = calibration_metrics(tr, te, k, True, B_BOOT, SEED + 4000 + vi * 100 + fi * 7 + 3)
            if cal is not None:
                met.update({kk: cal[kk] for kk in CAL_KEYS})
                if fname == "OOS":
                    add_cal_rows("f3_nhl_hybrid", fname, vid, k, "positive", cal)
            ledger.append(ledger_row("formal", "f3_nhl_hybrid", fname, "all", vid, "positive", met))
            rec["folds"][fname] = met
            if fname == "OOS":
                rec["oos"] = met
                pdep = cal["_pdep"] if cal is not None else prod_cols(te, "p_", k)
                pm = prod_cols(te, "price_", k)
                yy = prod_cols(te, "y_", k)
                oos_pred_frames[vid] = pd.DataFrame({
                    "variant": vid, "date": te["date"].values, "gid": te["gid"].values,
                    "outcome": yy, "p_market": pm,
                    "p_model": np.clip(pdep, 1e-6, 1 - 1e-6)})
        f3_nhl_hybrid_results.append(rec)
        for subset_name in ("near_miss_any", "near_miss_missed_over"):
            sub = h[h[subset_name]].copy()
            for tag, frame in (("side", sub), ("inv", make_inverse_df(sub, k, True))):
                duse = "positive" if tag == "side" else "negative"
                met = core_metrics(frame, k, duse, B_BOOT,
                                   SEED + 4300 + vi * 17 + (0 if tag == "side" else 5),
                                   real_ask=True) if len(frame) else None
                if met is None:
                    continue
                row = ledger_row("near_miss", "f3_nhl_hybrid", "F3", subset_name,
                                 f"{vid}|{tag}", duse, met)
                row["post_game_diagnostic"] = True
                row["side_tag"] = tag
                ledger.append(row)
                near_miss_rows.append(row)

    # ------------------------------------------------------------------
    # NCAAB historical real-vig book game stacks (expanding date walk-forward)
    # ------------------------------------------------------------------
    log(f"evaluating {len(BOOK_GAME_VARIANTS)} NCAAB book game variants ...")
    ncaab_dates = sorted(ncaab_legs.date.astype(str).unique().tolist())
    ncaab_folds, ncaab_oos, ncaab_start = expanding_folds(ncaab_dates)
    book_game_results = []
    book_game_fold_audit = {}
    for vi, (vid, kind_a, kind_b, direction) in enumerate(BOOK_GAME_VARIANTS):
        m = make_ncaab_pair(ncaab_legs, kind_a, kind_b)
        k = 2
        rec = {"variant": vid, "k": k, "direction": direction,
               "legs": [kind_a, kind_b], "folds": {}, "oos": None}
        if len(m) == 0:
            book_game_results.append({"variant": vid, "k": k, "n": 0, "underpowered": True,
                                      "folds": {}, "oos": None})
            continue
        std = m.copy()
        std["date"] = std["date"].astype(str)
        std["gid"] = std["gid"].astype(str)
        for fi, (fname, train_dates, test_dates) in enumerate(ncaab_folds + [ncaab_oos]):
            tr = std[std.date.isin(train_dates)]
            te = std[std.date.isin(test_dates)]
            if fname == "OOS":
                book_game_fold_audit[vid] = check_fold_clean(std, train_dates, test_dates)
            met = core_metrics(te, k, direction, B_BOOT, SEED + 5000 + vi * 100 + fi * 7,
                               real_ask=False) if len(te) else None
            if met is None:
                continue
            cal = calibration_metrics(tr, te, k, False, B_BOOT, SEED + 5000 + vi * 100 + fi * 7 + 3)
            if cal is not None:
                met.update({kk: cal[kk] for kk in CAL_KEYS})
                if fname == "OOS":
                    add_cal_rows("book_game", fname, vid, k, direction, cal)
            ledger.append(ledger_row("formal", "book_game", fname, "all", vid, direction, met))
            rec["folds"][fname] = met
            if fname == "OOS":
                rec["oos"] = met
        book_game_results.append(rec)

    # ------------------------------------------------------------------
    # Multiple-testing ledger + BH
    # ------------------------------------------------------------------
    log("multiple-testing ledger and BH ...")
    ldf = pd.DataFrame(ledger)
    formal_mask = ldf["test_type"] == "formal"
    for qc in ("q_bh_lift_global", "q_bh_lift_panel", "q_bh_roi_global",
               "q_bh_roi_panel", "q_bh_calib", "q_bh_nearmiss"):
        ldf[qc] = np.nan
    idx_formal = ldf.index[formal_mask].tolist()

    def _p_or_one(i, col):
        if int(ldf.at[i, "n"] or 0) < 30 or pd.isna(ldf.at[i, col]):
            return 1.0
        return float(ldf.at[i, col])

    def _bh(pvals):
        out = [None] * len(pvals)
        idx = [i for i, p in enumerate(pvals) if p is not None]
        m = len(idx)
        if m == 0:
            return out
        order = sorted(idx, key=lambda i: pvals[i])
        prev = 1.0
        for rank in range(m, 0, -1):
            i = order[rank - 1]
            val = min(prev, float(pvals[i]) * m / rank)
            out[i] = min(1.0, val)
            prev = val
        return out

    pv = [_p_or_one(i, "p_lift_date") for i in idx_formal]
    qs = _bh(pv)
    for i, q in zip(idx_formal, qs):
        ldf.at[i, "q_bh_lift_global"] = q
    ALL_PANELS = ("period", "book_props", "f3_nhl_team", "f3_nhl_hybrid", "book_game")
    for panel_name in ALL_PANELS:
        idx_p = [i for i in idx_formal if ldf.at[i, "panel"] == panel_name]
        pvp = [_p_or_one(i, "p_lift_date") for i in idx_p]
        qsp = _bh(pvp)
        for i, q in zip(idx_p, qsp):
            ldf.at[i, "q_bh_lift_panel"] = q
    idx_roi = [i for i in idx_formal if not pd.isna(ldf.at[i, "p_roi_h1_le0_date"])]
    pvr = [_p_or_one(i, "p_roi_h1_le0_date") for i in idx_roi]
    qsr = _bh(pvr)
    for i, q in zip(idx_roi, qsr):
        ldf.at[i, "q_bh_roi_global"] = q
    for panel_name in ("period", "f3_nhl_team", "f3_nhl_hybrid"):
        idx_rp = [i for i in idx_roi if ldf.at[i, "panel"] == panel_name]
        pvrp = [_p_or_one(i, "p_roi_h1_le0_date") for i in idx_rp]
        qsrp = _bh(pvrp)
        for i, q in zip(idx_rp, qsrp):
            ldf.at[i, "q_bh_roi_panel"] = q
    idx_nm = ldf.index[ldf["test_type"] == "near_miss"].tolist()
    pvnm = [1.0 if int(ldf.at[i, "n"] or 0) < 30 or pd.isna(ldf.at[i, "p_lift_two_date"])
            else float(ldf.at[i, "p_lift_two_date"]) for i in idx_nm]
    qsnm = _bh(pvnm)
    for i, q in zip(idx_nm, qsnm):
        ldf.at[i, "q_bh_nearmiss"] = q
    idx_cal = ldf.index[ldf["test_type"] == "calibration"].tolist()
    pvcal = [None if pd.isna(ldf.at[i, "p_delta_brier_pos"]) else float(ldf.at[i, "p_delta_brier_pos"]) for i in idx_cal]
    qscal = _bh(pvcal)
    for i, q in zip(idx_cal, qscal):
        ldf.at[i, "q_bh_calib"] = q

    def _attach_q(rec_list):
        for rec in rec_list:
            for fname, met in rec.get("folds", {}).items():
                if met is None:
                    continue
                lr = ldf[(ldf.test_type == "formal") & (ldf.variant == rec["variant"]) & (ldf.fold == fname)]
                if len(lr):
                    for qc in ("q_bh_lift_global", "q_bh_lift_panel", "q_bh_roi_global", "q_bh_roi_panel"):
                        v = lr.iloc[0].get(qc)
                        met[qc] = None if (v is None or (isinstance(v, float) and math.isnan(v))) else v
            if rec.get("oos") is not None and "folds" in rec:
                keyfold = "OOS" if "OOS" in rec["folds"] else ("F3" if "F3" in rec["folds"] else None)
                if keyfold:
                    for qc in ("q_bh_lift_global", "q_bh_lift_panel", "q_bh_roi_global", "q_bh_roi_panel"):
                        rec["oos"][qc] = rec["folds"][keyfold].get(qc)

    _attach_q(period_results)
    _attach_q(book_prop_results)
    _attach_q(f3_nhl_team_results)
    _attach_q(f3_nhl_hybrid_results)
    _attach_q(book_game_results)
    ldf.to_csv(OUT_DIR / "multiple_testing_ledger.csv", index=False)
    pd.DataFrame(cal_summary_rows).to_csv(OUT_DIR / "calibration_summary.csv", index=False)
    pd.DataFrame(cal_bins_rows).to_csv(OUT_DIR / "calibration_bins.csv", index=False)

    def passes_raw(row):
        try:
            return bool(
                row["n"] >= MIN_N and row["n_dates"] >= MIN_DATES
                and row["roi_h1"] is not None and row["roi_h1"] > 0
                and row["roi_h834"] is not None and row["roi_h834"] > 0
                and row["date_cluster_t"] is not None and row["date_cluster_t"] >= 3.0
                and (row["q_bh_roi_global"] is not None and not pd.isna(row["q_bh_roi_global"]) and row["q_bh_roi_global"] <= 0.05)
                and row["roi_ci_h1_gid_lo"] is not None and row["roi_ci_h1_gid_lo"] > 0
                and row["roi_ci_h1_date_lo"] is not None and row["roi_ci_h1_date_lo"] > 0
                and row["brier_skill_vs_market"] is not None and row["brier_skill_vs_market"] > 0)
        except Exception:
            return False

    oos_formal = ldf[(ldf["test_type"] == "formal") & (ldf["fold"] == "OOS")].copy()
    primary_rows = []
    for _, row in oos_formal.iterrows():
        if row["panel"] not in ("period", "f3_nhl_team", "f3_nhl_hybrid"):
            continue
        r = safe(row.to_dict())
        r["raw_gate_pass"] = passes_raw(row.to_dict())
        primary_rows.append(r)
    raw_winners = [r["variant"] for r in primary_rows if r["raw_gate_pass"]]

    if oos_pred_frames:
        oos_all = pd.concat(list(oos_pred_frames.values()), ignore_index=True)
        oos_all.to_parquet(OUT_DIR / "oos_preds.parquet", index=False)

    formal = ldf[ldf.test_type == "formal"]
    lift_sig = int((formal["q_bh_lift_global"] <= 0.05).sum())
    roi_sig = int((formal["q_bh_roi_global"] <= 0.05).sum())

    def compact_results(results):
        return [dict(r) for r in results]

    n_variants = (len(PERIOD_VARIANTS) + len(BOOK_PROP_VARIANTS) + len(F3_NHL_TEAM_VARIANTS) +
                  len(F3_NHL_HYBRID_VARIANTS) + len(BOOK_GAME_VARIANTS))
    splits = {
        "period": {
            "dates": len(period_dates), "date_min": period_dates[0], "date_max": period_dates[-1],
            "walk_forward_start_idx": int(period_start),
            "folds": [{"fold": f, "train_dates": len(tr), "test_dates": len(te),
                       "test_min": min(te), "test_max": max(te)} for f, tr, te in period_folds],
            "oos": {"train_dates": len(period_oos[1]), "test_dates": len(period_oos[2]),
                    "test_min": min(period_oos[2]), "test_max": max(period_oos[2])},
            "fold_audit": period_fold_audit,
        },
        "book_props": {
            "F1": {"train": "2023-24", "test": "2024-25"},
            "F2": {"train": "2023-24..2024-25", "test": "2025-26"},
            "note": "season-based walk-forward; no Dec-2026 real-ask panel for NFL/NHL pairs, so no ROI claim",
        },
        "f3_nhl_team": {
            "dates": len(nhl_dates), "date_min": nhl_dates[0], "date_max": nhl_dates[-1],
            "walk_forward_start_idx": int(nhl_start),
            "folds": [{"fold": f, "train_dates": len(tr), "test_dates": len(te),
                       "test_min": min(te), "test_max": max(te)} for f, tr, te in nhl_folds],
            "oos": {"train_dates": len(nhl_oos[1]), "test_dates": len(nhl_oos[2]),
                    "test_min": min(nhl_oos[2]), "test_max": max(nhl_oos[2])},
            "fold_audit": f3_nhl_team_fold_audit,
            "note": "14 F3 NHL dates (<15-date raw gate); reported as walk-forward exploratory.",
        },
        "f3_nhl_hybrid": {
            "dates": len(hyb_dates), "date_min": hyb_dates[0], "date_max": hyb_dates[-1],
            "walk_forward_start_idx": int(hyb_start),
            "folds": [{"fold": f, "train_dates": len(tr), "test_dates": len(te),
                       "test_min": min(te), "test_max": max(te)} for f, tr, te in hyb_folds],
            "oos": {"train_dates": len(hyb_oos[1]), "test_dates": len(hyb_oos[2]),
                    "test_min": min(hyb_oos[2]), "test_max": max(hyb_oos[2])},
            "fold_audit": f3_nhl_hybrid_fold_audit,
            "note": "14 F3 NHL dates (<15-date raw gate); period quotes are earlier than F3 prop quotes.",
        },
        "book_game": {
            "dates": len(ncaab_dates), "date_min": ncaab_dates[0], "date_max": ncaab_dates[-1],
            "walk_forward_start_idx": int(ncaab_start),
            "folds": [{"fold": f, "train_dates": len(tr), "test_dates": len(te),
                       "test_min": min(te), "test_max": max(te)} for f, tr, te in ncaab_folds],
            "oos": {"train_dates": len(ncaab_oos[1]), "test_dates": len(ncaab_oos[2]),
                    "test_min": min(ncaab_oos[2]), "test_max": max(ncaab_oos[2])},
            "fold_audit": book_game_fold_audit,
            "note": "real-vig book game contract (2024-25..2025-26); no real Kalshi ask, no ROI claim.",
        },
        "leakage_checks": {
            "period_chronological_clean": all(v.get("chronological_clean") for v in period_fold_audit.values()) if period_fold_audit else True,
            "period_no_shared_gids": all(v.get("no_group_overlap") for v in period_fold_audit.values()) if period_fold_audit else True,
            "f3_nhl_team_chronological_clean": all(v.get("chronological_clean") for v in f3_nhl_team_fold_audit.values()) if f3_nhl_team_fold_audit else True,
            "f3_nhl_team_no_shared_gids": all(v.get("no_group_overlap") for v in f3_nhl_team_fold_audit.values()) if f3_nhl_team_fold_audit else True,
            "f3_nhl_hybrid_chronological_clean": all(v.get("chronological_clean") for v in f3_nhl_hybrid_fold_audit.values()) if f3_nhl_hybrid_fold_audit else True,
            "f3_nhl_hybrid_no_shared_gids": all(v.get("no_group_overlap") for v in f3_nhl_hybrid_fold_audit.values()) if f3_nhl_hybrid_fold_audit else True,
            "ncaab_book_chronological_clean": all(v.get("chronological_clean") for v in book_game_fold_audit.values()) if book_game_fold_audit else True,
            "ncaab_book_no_shared_gids": all(v.get("no_group_overlap") for v in book_game_fold_audit.values()) if book_game_fold_audit else True,
            "hist_train_before_test": True,
            "f3_after_history": True,
            "post_tip_or_holdout_used": False,
            "max_date_allowed": MAX_DATE,
            "book_prop_F1_F2_train_before_test": True,
        },
    }

    result = {
        "study": STUDY_ID,
        "stem": STEM,
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "runtime_s": round(time.time() - T0, 2),
        "title": "Positive-correlation stacks V: cross-sport player-prop pairs, period quarter/NHL completion stacks, NHL prop+period hybrids, and NCAAB game stacks (walk-forward)",
        "verdict": "NO EDGE" if not raw_winners else "RAW-GATE WINNER PENDING FINALIZE",
        "EDGE": False,
        "DEPLOYABLE_FIX": False,
        "final_winners": [],
        "raw_gate_winners": raw_winners,
        "guardrails": {
            "research_only": True,
            "bets_or_apis": False,
            "sqlite_opened": False,
            "translated_main_fair_used": 0,
            "synthetic_fair_ask_used": 0,
            "real_ask_only_period_f3": True,
            "book_panels_real_vig_not_kalshi": True,
            "book_panel_roi_claim": False,
            "period_source": "real Kalshi period snapshots via period_loader (ask/bid, spread<=0.05, ET close_time->America/New_York)",
            "f3_source": "Dec-2026 real Kalshi asks from _fbq711_work/f3_panel.parquet (ET date, spread<=0.05, hits binary)",
            "book_source": "fs_parlay_legs.parquet redacted to real-vig book_contract/book_game_contract rows; translated_main_fair rows used=0",
            "et_slate_date_joins": "period ET date from close_time UTC->America/New_York; F3 date column ET-verified vs gsu; no raw UTC [:10] slicing",
            "full_f3_coverage_gate": bool(f3_global["f3_panel_coverage_gate_15_dates_23k_tickers"]),
            "max_date_allowed": MAX_DATE,
            "nov28_29_excluded": True,
            "maker_claim": False,
            "maker_fill_simulator_run": False,
            "maker_note": "No maker-priced ROI/EDGE claim made; maker_fill_simulator not applicable.",
            "fee": "exact Kalshi taker fee ceil(0.07*p*(1-p)*100)/100 applied to real-ask panels only",
            "rfq_haircut_primary_stress_h": H_PRIMARY,
            "independence_product_benchmark_caveat": "Product of single-leg asks is a dependence benchmark, not a real same-game combo/RFQ quote; break-even h reported.",
            "pre_registered_variants": {
                "period": len(PERIOD_VARIANTS),
                "book_props": len(BOOK_PROP_VARIANTS),
                "f3_nhl_team": len(F3_NHL_TEAM_VARIANTS),
                "f3_nhl_hybrid": len(F3_NHL_HYBRID_VARIANTS),
                "book_game": len(BOOK_GAME_VARIANTS),
                "total": n_variants,
            },
        },
        "coverage": {
            "period": period_audit,
            "f3": f3_global,
            "book_props": book_audit,
            "nhl_f3": nhl_f3_audit,
            "ncaab_book": ncaab_audit,
            "period_nearmiss_actual_join": period_nm_oos_audit,
            "book_prop_nearmiss_actual_join": book_prop_nm_audit,
            "f3_nhl_team_nearmiss_actual_join": f3_nhl_team_nm_audit,
            "f3_nhl_hybrid_nearmiss_actual_join": f3_nhl_hybrid_nm_audit,
            "near_miss_definition": "post-game diagnostic: leg landed 0.5 from its line (|actual-line|=0.5); missed_over: over missed by 0.5 (actual=line-0.5); not pregame-selectable; line-less winner variants and NCAAB book-game variants have no near-miss line.",
        },
        "splits": splits,
        "period_variants": compact_results(period_results),
        "book_prop_variants": compact_results(book_prop_results),
        "f3_nhl_team_variants": compact_results(f3_nhl_team_results),
        "f3_nhl_hybrid_variants": compact_results(f3_nhl_hybrid_results),
        "ncaab_book_variants": compact_results(book_game_results),
        "near_miss_rows": near_miss_rows,
        "calibration_summary": cal_summary_rows,
        "multiplicity": {
            "ledger_rows_total": int(len(ldf)),
            "formal_rows": int(len(formal)),
            "primary_oos_rows": int(len(primary_rows)),
            "near_miss_rows": int((ldf.test_type == "near_miss").sum()),
            "calibration_rows": int((ldf.test_type == "calibration").sum()),
            "formal_lift_bh_sig_global": lift_sig,
            "formal_roi_bh_sig_global": roi_sig,
            "min_q_bh_lift_global": float(ldf.loc[formal.index, "q_bh_lift_global"].min()) if len(formal) else None,
            "min_q_bh_roi_global": float(ldf.loc[formal.index, "q_bh_roi_global"].min()) if len(formal) else None,
            "by_panel": {
                p: {"formal_rows": int(len(formal[formal.panel == p])),
                    "lift_bh_sig_panel": int((formal.loc[formal.panel == p, "q_bh_lift_panel"] <= 0.05).sum()),
                    "roi_bh_sig_panel": int((formal.loc[formal.panel == p, "q_bh_roi_panel"] <= 0.05).sum())}
                for p in ALL_PANELS},
        },
        "primary_rows": primary_rows,
        "compute_offload": {
            "agent37_env": bool(OFFLOAD_ENV),
            "input_dir": str(IN_DIR),
            "note": "heavy joins/walk-forward/cluster bootstraps run in Agent37 Tier 2 sandbox via agent37_runner.py; local box only finalized logs/report",
        },
    }
    with open(OUT_DIR / "results_core.json", "w") as fh:
        json.dump(safe(result), fh, indent=1)
    log(f"DONE core: variants={n_variants} raw_winners={raw_winners} "
        f"ledger_rows={len(ldf)} formal={len(formal)}")
    print(json.dumps({
        "verdict": result["verdict"], "raw_winners": raw_winners,
        "ledger_rows": int(len(ldf)), "formal_rows": int(len(formal)),
        "period_top": [{"variant": r["variant"], "n": r["oos"]["n"],
                        "roi_h1": r["oos"].get("roi_h1"), "roi_h834": r["oos"].get("roi_h834"),
                        "lift": r["oos"].get("lift_realized")}
                       for r in sorted([x for x in period_results if x.get("oos")],
                                       key=lambda x: x["oos"].get("roi_h1") or -9, reverse=True)[:5]],
        "book_prop_top": [{"variant": r["variant"], "n": r.get("oos", {}).get("n") if r.get("oos") else None,
                           "lift": r.get("oos", {}).get("lift_realized") if r.get("oos") else None}
                          for r in book_prop_results],
        "f3_nhl_team_top": [{"variant": r["variant"], "n": r.get("oos", {}).get("n") if r.get("oos") else None,
                             "lift": r.get("oos", {}).get("lift_realized") if r.get("oos") else None,
                             "roi_h1": r.get("oos", {}).get("roi_h1") if r.get("oos") else None}
                            for r in f3_nhl_team_results],
        "f3_nhl_hybrid_top": [{"variant": r["variant"], "n": r.get("oos", {}).get("n") if r.get("oos") else None,
                               "lift": r.get("oos", {}).get("lift_realized") if r.get("oos") else None,
                               "roi_h1": r.get("oos", {}).get("roi_h1") if r.get("oos") else None}
                              for r in f3_nhl_hybrid_results],
        "ncaab_book_top": [{"variant": r["variant"], "n": r.get("oos", {}).get("n") if r.get("oos") else None,
                            "lift": r.get("oos", {}).get("lift_realized") if r.get("oos") else None}
                           for r in book_game_results],
    }, indent=1, default=str))


if __name__ == "__main__":
    main()
