#!/usr/bin/env python3
"""FBQ-FS-20261229-1455-0083 — Positive-correlation stacks IV (period/NHL completion,
NBA teammate prop pairs, and player-prop + period-market hybrid stacks).

Research only. Read-only inputs. No bets / APIs / SQLite / live wiring / commits / pushes.
All outputs are written under research/freebuff_runs/fbq_fs_20261229_1455_0083_poscorr_work/.
Heavy compute (joins, walk-forward folds, cluster bootstraps) runs on an Agent37 Tier 2
sandbox via research/agent37_fleet/agent37_runner.py. The script reads inputs from
AGENT37_INPUT_DIR and writes compact results to AGENT37_OUTPUT_DIR. A local finalize step
runs frozen_evaluator logging, blind_recompute (only if a raw gate winner exists), and
writes the markdown report.

Scope
  * Extends hypothesis family 'positive_correlation_stacks' (prior best: MA-03
    1H total NO + 1Q total NO; prior studies tested P01-P61 / Q01-Q18).
  * Pre-registered NEW variants (all counted in the multiple-testing ledger):
      P: period-market same-game stacks on real Kalshi period asks, 49 ET dates
         (2026-11-06..2026-12-26):
           - NBA 1Q+4Q total YES/NO (last missing NBA total-total pair)
           - NHL same-team period spread-NO pairs 1P+2P/1P+3P/2P+3P and 3-leg NO
           - NBA 1H team total + 2H total YES/NO
           - same-team spread-NO pairs 1H+2H and 3Q+4Q
           - same-team period WINNER NO pairs 1Q+2H, 2Q+1H, 2Q+2H (band 60-95c)
           - NBA 1Q+2Q+3Q 3-leg total YES/NO
      Q: NBA same-team top-2-by-line prop pairs (pts/reb/ast/tpm, both OVER and UNDER),
         fitted on 2023-24..2025-26 real-vig consensus and tested out-of-sample on
         F1 2024-25, F2 2025-26, F3 Dec-2026 real Kalshi asks.
      H: same-game player-prop + NBA period-total / own-team 1H-total hybrid stacks
         on F3 Dec-2026 real Kalshi asks, walk-forward over F3 dates.
  * Near-miss lines and inverse side (post-game diagnostics, clearly marked).
  * Calibration (marginal + independence vs train-fitted log-lift), leakage audits,
    date/game clustered bootstrap CIs, BH across the full ledger.
  * frozen_evaluator logging is performed by the local finalize step for all primary
    OOS real-ask variants; blind_recompute runs only if a variant clears the raw gate.
No maker-priced claim.
"""
from __future__ import annotations

import json
import math
import os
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
    WORK = HERE / "fbq_fs_20261229_1455_0083_poscorr_work"
    IN_DIR = WORK / "inputs"
    OUT_DIR = WORK / "out"
    OFFLOAD_ENV = False
OUT_DIR.mkdir(parents=True, exist_ok=True)

STUDY_ID = "FBQ-FS-20261229-1455-0083"
STEM = "fbq_fs_20261229_1455_0083_poscorr"
FAMILY = "positive_correlation_stacks"
SEED = 2026122914550083
B_BOOT = 2000
MAX_DATE = "2026-12-26"
H_PRIMARY = 0.834  # conservative RFQ retention stress (W4-D27 median)
HAIRCUTS = [1.0, 0.9, 0.862, 0.834]
MIN_N = 50
MIN_DATES = 15


def log(msg: str) -> None:
    print(f"[0083 {time.time() - T0:7.1f}s] {msg}", flush=True)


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
# Core math helpers (same definitions as prior study 0011)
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
    price_arr = None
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
    out["p_lift_two_date"] = out["p_lift_two_date"]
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


def ledger_row(test_type, panel, fold, subset, variant, direction, met):
    if met is None:
        return {"test_type": test_type, "panel": panel, "fold": fold, "subset": subset,
                "variant": variant, "direction": direction, "n": 0, "insufficient": True}
    keys = ["n", "n_dates", "n_games", "date_min", "date_max",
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
    row = {"test_type": test_type, "panel": panel, "fold": fold, "subset": subset,
           "variant": variant, "direction": direction}
    for k in keys:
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
              "KXNBA4QTOTAL": "4Q", "KXNBA1HTOTAL": "1H", "KXNBA2HTOTAL": "2H"}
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
    # NBA 1Q+4Q total pair (last missing NBA total-total pair)
    ("P62_1Q4Q_TOT_YES", "main", False, [("KXNBA1QTOTAL", "YES", False), ("KXNBA4QTOTAL", "YES", False)], "positive"),
    ("P63_1Q4Q_TOT_NO", "main", False, [("KXNBA1QTOTAL", "NO", False), ("KXNBA4QTOTAL", "NO", False)], "positive"),
    # NHL same-team period spread NO pairs (new NHL period-market family)
    ("P64_NHL1P2P_SPREAD_SAME_NO", "main", True, [("KXNHL1PSPREAD", "NO", False), ("KXNHL2PSPREAD", "NO", False)], "positive"),
    ("P65_NHL1P3P_SPREAD_SAME_NO", "main", True, [("KXNHL1PSPREAD", "NO", False), ("KXNHL3PSPREAD", "NO", False)], "positive"),
    ("P66_NHL2P3P_SPREAD_SAME_NO", "main", True, [("KXNHL2PSPREAD", "NO", False), ("KXNHL3PSPREAD", "NO", False)], "positive"),
    ("P67_NHL1P2P3P_SPREAD_3LEG_NO", "main", True, [("KXNHL1PSPREAD", "NO", False), ("KXNHL2PSPREAD", "NO", False), ("KXNHL3PSPREAD", "NO", False)], "positive"),
    # NBA 1H team total + 2H total
    ("P68_1HTEAM2H_TOT_YES", "main", False, [("KXNBA1HTEAMTOTAL", "YES", False), ("KXNBA2HTOTAL", "YES", False)], "positive"),
    ("P69_1HTEAM2H_TOT_NO", "main", False, [("KXNBA1HTEAMTOTAL", "NO", False), ("KXNBA2HTOTAL", "NO", False)], "positive"),
    # same-team spread NO pairs
    ("P70_1H2H_SPREAD_SAME_NO", "main", True, [("KXNBA1HSPREAD", "NO", False), ("KXNBA2HSPREAD", "NO", False)], "positive"),
    ("P71_3Q4Q_SPREAD_SAME_NO", "main", True, [("KXNBA3QSPREAD", "NO", False), ("KXNBA4QSPREAD", "NO", False)], "positive"),
    # same-team period winner NO pairs (band 60-95c)
    ("P72_1Q2H_WIN_SAME_NO", "win", True, [("KXNBA1Q", "NO", False), ("KXNBA2H", "NO", False)], "positive"),
    ("P73_2Q1H_WIN_SAME_NO", "win", True, [("KXNBA2Q", "NO", False), ("KXNBA1H", "NO", False)], "positive"),
    ("P74_2Q2H_WIN_SAME_NO", "win", True, [("KXNBA2Q", "NO", False), ("KXNBA2H", "NO", False)], "positive"),
    # NBA 3-leg 1Q+2Q+3Q total
    ("P75_1Q2Q3Q_TOT_3LEG_YES", "main", False, [("KXNBA1QTOTAL", "YES", False), ("KXNBA2QTOTAL", "YES", False), ("KXNBA3QTOTAL", "YES", False)], "positive"),
    ("P76_1Q2Q3Q_TOT_3LEG_NO", "main", False, [("KXNBA1QTOTAL", "NO", False), ("KXNBA2QTOTAL", "NO", False), ("KXNBA3QTOTAL", "NO", False)], "positive"),
]


# ---------------------------------------------------------------------------
# Prop panels (hist + F3) and NEW triple/4-leg variants
# ---------------------------------------------------------------------------
def build_hist_legs():
    h = pd.read_parquet(inp("hist_panel.parquet"))
    n0 = len(h)
    h = h[h.groupby("gid").team.transform("nunique") == 2].copy()
    h = h.drop_duplicates(["gid", "pid", "market"])
    h["date"] = h["date"].astype(str)
    h["actual"] = pd.to_numeric(h["actual"], errors="coerce")
    h["line"] = pd.to_numeric(h["line"], errors="coerce")
    h["p_market"] = h["p_market"].astype(float)
    h["y"] = h["y"].astype(float)
    audits = {"rows_raw": int(n0), "rows_used": int(len(h)),
              "seasons": h.season.value_counts().astype(int).to_dict(),
              "markets": h.market.value_counts().astype(int).to_dict(),
              "date_min": str(h.date.min()), "date_max": str(h.date.max()),
              "max_date_allowed": MAX_DATE,
              "source": "fbq795_work/hist_panel.parquet real-vig consensus main; translated_main_fair used=0"}
    parts = []
    for side in ("yes", "no"):
        t = h.copy()
        t["side"] = side
        if side == "yes":
            t["y_side"] = t["y"]
            t["p_side"] = t["p_market"]
        else:
            t["y_side"] = 1.0 - t["y"]
            t["p_side"] = 1.0 - t["p_market"]
        t["price_side"] = t["p_side"]
        t["bid_side"] = t["p_side"]
        parts.append(t)
    legs = pd.concat(parts, ignore_index=True)
    legs["gid"] = legs["gid"].astype(str)
    legs["pid"] = legs["pid"].astype(str)
    legs["player"] = legs["player"].astype(str)
    legs["mk"] = legs["market"].astype(str)
    legs["season"] = legs["season"].astype(str)
    return legs, audits


def build_f3_prop_legs():
    f3 = pd.read_parquet(inp("f3_panel.parquet"))
    nba = f3[f3.sport == "NBA"].copy()
    nba["mk"] = nba["series"].map({"KXNBAPTS": "pts", "KXNBAREB": "reb",
                                   "KXNBAAST": "ast", "KXNBA3PT": "tpm"})
    nba["dist"] = (nba["ask"].astype(float) - 0.5).abs()
    legs = nba.sort_values(["dist", "ticker"]).drop_duplicates(
        ["game_key", "player", "mk", "side"]).copy()
    legs = legs[(legs["ask"] >= 0.20) & (legs["ask"] <= 0.80)].copy()
    legs["date"] = legs["date"].astype(str)
    legs["gid"] = legs["game_key"].astype(str)
    fh = pd.read_parquet(inp("f3_detail.parquet"))
    fh = fh.drop_duplicates("ticker")
    fh2 = fh[["ticker", "gid", "pid", "market", "line", "team"]].rename(
        columns={"gid": "gid_num", "line": "line_detail", "team": "team_detail"})
    legs = legs.merge(fh2, on="ticker", how="left")
    legs["team"] = legs["team_detail"].fillna("").astype(str)
    box = pd.read_parquet(inp("nba_box_player_games.parquet"))
    box = box[box["sport"] == "NBA"].copy()
    box["gid_num"] = box["game_id"].astype(str)
    box["pid"] = box["pid"].astype(str)
    box = box[["gid_num", "pid", "pts", "reb", "ast", "tpm"]].drop_duplicates(["gid_num", "pid"])
    legs["gid_num"] = legs["gid_num"].astype(str)
    legs["pid"] = legs["pid"].astype(str)
    legs = legs.merge(box, on=["gid_num", "pid"], how="left")
    legs["actual"] = np.nan
    for mk in ("pts", "reb", "ast", "tpm"):
        m = legs["mk"] == mk
        legs.loc[m, "actual"] = legs.loc[m, mk].astype(float)
    legs["y_side"] = legs["hit"].astype(float)
    legs["p_side"] = legs["mid"].astype(float)
    legs["price_side"] = legs["ask"].astype(float)
    legs["bid_side"] = legs["bid"].astype(float)
    legs["line"] = legs["line"].astype(float)
    legs["player"] = legs["player"].astype(str)
    stats = {"f3_panel_rows_side": int(len(f3)), "f3_tickers": int(f3.ticker.nunique()),
             "f3_games": int(f3.game_key.nunique()), "f3_dates": int(f3.date.nunique()),
             "f3_date_min": str(f3.date.min()), "f3_date_max": str(f3.date.max()),
             "f3_et_mismatch_rows": int((pd.to_datetime(f3["gsu"], utc=True).dt.tz_convert(
                 "America/New_York").dt.strftime("%Y-%m-%d") != f3["date"].astype(str)).sum()),
             "f3_nov28_29_rows": int(f3.date.isin(["2026-11-28", "2026-11-29"]).sum()),
             "f3_spread_max": float(f3["spread"].max()),
             "f3_hits_binary": bool(f3["hit"].isin([0, 1]).all()),
             "nba_legs_selected": int(len(legs)),
             "nba_legs_with_pid": int(legs["pid"].notna().sum()),
             "nba_legs_with_actual": int(legs["actual"].notna().sum()),
             "nba_legs_with_team": int((legs["team"] != "").sum()),
             "nba_legs_dates": int(legs.date.nunique())}
    legs["season"] = "F3"
    return legs, stats


def make_prop_multi(legs, markets, sides):
    keys = ["date", "gid", "pid", "player", "season"]
    cols = ["date", "gid", "pid", "player", "actual", "line", "y_side", "p_side",
            "price_side", "bid_side", "season"]
    out = None
    for i, (mk, side) in enumerate(zip(markets, sides), start=1):
        t = legs[(legs.mk == mk) & (legs.side == side)][cols].copy()
        ren = {c: f"{c}_{i}" for c in cols if c not in keys}
        t = t.rename(columns=ren)
        if out is None:
            out = t
        else:
            out = out.merge(t, on=keys, how="inner")
    return out


def standardize_prop(m, k, real_ask):
    out = pd.DataFrame()
    out["date"] = m["date"].astype(str)
    out["gid"] = m["gid"].astype(str)
    for i in range(1, k + 1):
        out[f"y_{i}"] = m[f"y_side_{i}"].astype(float)
        out[f"p_{i}"] = m[f"p_side_{i}"].astype(float)
        out[f"price_{i}"] = m[f"price_side_{i}"].astype(float)
        out[f"bid_side_{i}"] = m[f"bid_side_{i}"].astype(float)
        out[f"actual_{i}"] = pd.to_numeric(m[f"actual_{i}"], errors="coerce")
        out[f"line_{i}"] = pd.to_numeric(m[f"line_{i}"], errors="coerce")
    if "season" in m.columns:
        out["season"] = m["season"].astype(str)
    return out


PROP_VARIANTS = [
    # Teammate top-2-by-line same-market pairs (both OVER / both UNDER)
    ("Q19_TEAM_PTS_OO", "pts", "yes", "positive"),
    ("Q20_TEAM_PTS_UU", "pts", "no", "positive"),
    ("Q21_TEAM_REB_OO", "reb", "yes", "positive"),
    ("Q22_TEAM_REB_UU", "reb", "no", "positive"),
    ("Q23_TEAM_AST_OO", "ast", "yes", "positive"),
    ("Q24_TEAM_AST_UU", "ast", "no", "positive"),
    ("Q25_TEAM_TPM_OO", "tpm", "yes", "positive"),
    ("Q26_TEAM_TPM_UU", "tpm", "no", "positive"),
]


def make_teammate_pairs(legs, market, side):
    """Deterministic pregame top-2-by-line teammates, same market and side."""
    cols = ["date", "gid", "pid", "player", "team", "actual", "line",
            "y_side", "p_side", "price_side", "bid_side", "season"]
    t = legs[(legs.mk == market) & (legs.side == side) & (legs.team.fillna("") != "")].copy()
    if len(t) == 0:
        return pd.DataFrame()
    t["line"] = pd.to_numeric(t["line"], errors="coerce")
    if "ticker" not in t.columns:
        t["ticker"] = t["pid"].astype(str) + "|" + t["line"].astype(str)
    t = t.sort_values(["date", "gid", "team", "season", "line", "ticker"],
                      ascending=[True, True, True, True, False, True])
    t = t.drop_duplicates(["date", "gid", "team", "season", "pid"], keep="first")
    t["rk"] = t.groupby(["date", "gid", "team", "season"]).cumcount()
    t = t[t["rk"] < 2].copy()
    A = t[t["rk"] == 0][cols].copy()
    B = t[t["rk"] == 1][cols].copy()
    ren = [c for c in cols if c not in ("date", "gid", "season", "team")]
    B = B.rename(columns={c: f"{c}_2" for c in ren})
    m = A.merge(B, on=["date", "gid", "season", "team"], how="inner", suffixes=("_1", ""))
    if len(m) == 0:
        return m
    out = pd.DataFrame()
    out["date"] = m["date"].astype(str)
    out["gid"] = m["gid"].astype(str)
    out["season"] = m["season"].astype(str)
    for i, c in ((1, ""), (2, "_2")):
        out[f"y_{i}"] = m[f"y_side{c}"].astype(float)
        out[f"p_{i}"] = m[f"p_side{c}"].astype(float)
        out[f"price_{i}"] = m[f"price_side{c}"].astype(float)
        out[f"bid_side_{i}"] = m[f"bid_side{c}"].astype(float)
        out[f"actual_{i}"] = pd.to_numeric(m[f"actual{c}"], errors="coerce")
        out[f"line_{i}"] = pd.to_numeric(m[f"line{c}"], errors="coerce")
    return out


# Hybrid player-prop + NBA period-market variants (F3 real asks only)
HYBRID_VARIANTS = [
    # (variant_id, prop_market, prop_side, period_family, period_side, match_team)
    ("H01_PTS_1HTEAM_YY", "pts", "yes", "KXNBA1HTEAMTOTAL", "YES", True),
    ("H02_PTS_1HTEAM_UU", "pts", "no", "KXNBA1HTEAMTOTAL", "NO", True),
    ("H03_PTS_1HTOT_YY", "pts", "yes", "KXNBA1HTOTAL", "YES", False),
    ("H04_PTS_1HTOT_UU", "pts", "no", "KXNBA1HTOTAL", "NO", False),
    ("H05_AST_1HTOT_YY", "ast", "yes", "KXNBA1HTOTAL", "YES", False),
    ("H06_REB_1HTOT_YY", "reb", "yes", "KXNBA1HTOTAL", "YES", False),
    ("H07_TPM_1HTOT_YY", "tpm", "yes", "KXNBA1HTOTAL", "YES", False),
    ("H08_PTS_1QTOT_YY", "pts", "yes", "KXNBA1QTOTAL", "YES", False),
]

TEAM_NORM = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS",
             "UTAH": "UTA", "WSH": "WAS"}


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


def make_hybrid_pairs(f3_prop_legs, period_main_legs, amap, prop_mk, prop_side,
                      period_family, period_side, match_team):
    f = f3_prop_legs[(f3_prop_legs.mk == prop_mk) &
                     (f3_prop_legs.side == prop_side)].copy()
    p = period_main_legs[(period_main_legs.family == period_family) &
                         (period_main_legs.side == period_side)].copy()
    if len(f) == 0 or len(p) == 0:
        return pd.DataFrame()
    f["tok"] = f["gid"].astype(str).str.split("|").str[-1]
    f["date"] = f["date"].astype(str)
    f["team_n"] = f["team"].astype(str).replace(TEAM_NORM)
    p["tok"] = p["game_key"].astype(str)
    p["date"] = p["et_date"].astype(str)
    p["team_n"] = p["team"].fillna("ANY").astype(str).replace(TEAM_NORM)
    keys = ["tok", "date"] + (["team_n"] if match_team else [])
    fk = f[["tok", "date", "team_n", "player", "pid", "y_side", "p_side",
            "price_side", "bid_side", "actual", "line"]].rename(columns={
        "y_side": "y_1", "p_side": "p_1", "price_side": "price_1",
        "bid_side": "bid_side_1", "actual": "actual_1", "line": "line_1"})
    pk = p[keys + ["y", "p_mid", "price", "bid_side", "strike", "team"]].rename(columns={
        "y": "y_2", "p_mid": "p_2", "price": "price_2", "bid_side": "bid_side_2",
        "strike": "line_2", "team": "period_team"})
    m = fk.merge(pk, on=keys, how="inner")
    if len(m) == 0:
        return m
    out = pd.DataFrame()
    out["date"] = m["date"].astype(str)
    out["gid"] = m["tok"].astype(str)
    for i in (1, 2):
        for c in ("y", "p", "price", "bid_side"):
            out[f"{c}_{i}"] = pd.to_numeric(m[f"{c}_{i}"], errors="coerce")
    out["actual_1"] = pd.to_numeric(m["actual_1"], errors="coerce")
    out["line_1"] = pd.to_numeric(m["line_1"], errors="coerce")
    out["actual_2"] = period_actual_for_rows(m["tok"].values, period_family,
                                             m["period_team"].values, amap)
    out["line_2"] = pd.to_numeric(m["line_2"], errors="coerce")
    return out


def main():
    # Global coverage metadata (computed read-only on the control plane)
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

    hist_legs, hist_audit = build_hist_legs()
    f3_prop_legs, f3_audit = build_f3_prop_legs()
    hybrid_dates = sorted(f3_prop_legs.date.astype(str).unique().tolist())
    hybrid_folds, hybrid_oos, hybrid_start = expanding_folds(hybrid_dates)
    f3_global = {
        "quote_time_log_snap_files": int(local_cov.get("quote_time_log_snap_files", 0)),
        "results_jsonl_binary_rows": int(local_cov.get("results_jsonl_binary_rows", 0)),
        "f3_panel_coverage_gate_15_dates_23k_tickers": bool(
            f3_audit["f3_dates"] >= 15 and f3_audit["f3_tickers"] >= 23000),
        "max_date_allowed": MAX_DATE,
    }
    log(f"period dates={len(period_dates)} main_legs={len(legs_main)} win_legs={len(legs_win)}; "
        f"F3 dates={f3_audit['f3_dates']} tickers={f3_audit['f3_tickers']} gate={f3_global['f3_panel_coverage_gate_15_dates_23k_tickers']}")

    ledger = []
    cal_summary_rows = []
    cal_bins_rows = []
    oos_pred_frames = {}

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
                met.update({kk: cal[kk] for kk in (
                    "c_log_lift", "n_train", "brier_ind", "brier_dep", "brier_market",
                    "brier_skill_vs_market", "ece_ind", "ece_dep", "calib_slope_dep",
                    "calib_intercept_dep", "delta_brier", "delta_brier_ci_date_lo",
                    "delta_brier_ci_date_hi", "p_delta_brier_pos")})
                if fname == "OOS":
                    cal_summary_rows.append({
                        "panel": "period", "fold": fname, "variant": vid, "k": k,
                        **{kk: cal[kk] for kk in (
                            "c_log_lift", "n_train", "n_test", "mean_p_ind", "mean_p_dep",
                            "mean_market_price", "brier_ind", "brier_dep", "brier_market",
                            "brier_skill_vs_market", "ece_ind", "ece_dep", "calib_slope_dep",
                            "calib_intercept_dep", "delta_brier", "delta_brier_ci_date_lo",
                            "delta_brier_ci_date_hi", "p_delta_brier_pos")}})
                    for b in cal["_bins_dep"]:
                        cal_bins_rows.append({"panel": "period", "fold": fname, "variant": vid,
                                              "model": "p_dep", **b})
                    ledger.append({"test_type": "calibration", "panel": "period", "fold": fname,
                                   "subset": "all", "variant": vid, "direction": direction,
                                   "n": cal["n_test"], "delta_brier": cal["delta_brier"],
                                   "p_delta_brier_pos": cal["p_delta_brier_pos"],
                                   "brier_ind": cal["brier_ind"], "brier_dep": cal["brier_dep"],
                                   "brier_market": cal["brier_market"],
                                   "brier_skill_vs_market": cal["brier_skill_vs_market"]})
            r = ledger_row("formal", "period", fname, "all", vid, direction, met)
            ledger.append(r)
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

    # Period near-miss & inverse diagnostics (line-based American NBA variants only)
    log("period near-miss and inverse-side diagnostics ...")
    near_miss_rows = []
    nm_period_variants = [v for v in PERIOD_VARIANTS
                          if all(fam in LINE_FAMS for fam, _, _ in v[3])]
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
    # Prop variants (hist F1/F2 + F3 real asks)
    # ------------------------------------------------------------------
    log("evaluating new teammate prop pair variants ...")
    hist_folds = [("F1", {"2023-24"}, {"2024-25"}),
                  ("F2", {"2023-24", "2024-25"}, {"2025-26"})]
    prop_results = []

    def eval_prop_variant(vid, std_all_df, k, direction, f3_std=None):
        rec = {"variant": vid, "k": k, "direction": direction, "folds": {}}
        for fname, train_seasons, test_seasons in hist_folds:
            full = std_all_df[std_all_df.season.isin(train_seasons | test_seasons)]
            tr = full[full.season.isin(train_seasons)]
            te = full[full.season.isin(test_seasons)]
            if len(te) == 0:
                continue
            met = core_metrics(te, k, direction, B_BOOT, SEED + 400 + len(ledger) * 3, real_ask=False)
            cal = calibration_metrics(tr, te, k, False, B_BOOT, SEED + 450 + len(ledger) * 3)
            if met is not None and cal is not None:
                met.update({kk: cal[kk] for kk in (
                    "c_log_lift", "n_train", "brier_ind", "brier_dep", "brier_market",
                    "brier_skill_vs_market", "ece_ind", "ece_dep", "calib_slope_dep",
                    "calib_intercept_dep", "delta_brier", "delta_brier_ci_date_lo",
                    "delta_brier_ci_date_hi", "p_delta_brier_pos")})
            ledger.append(ledger_row("formal", "props_hist", fname, "all", vid, direction, met))
            rec["folds"][fname] = met
        if f3_std is not None and len(f3_std) > 0:
            tr = std_all_df
            te = f3_std
            met = core_metrics(te, k, direction, B_BOOT, SEED + 400 + len(ledger) * 3, real_ask=True)
            cal = calibration_metrics(tr, te, k, True, B_BOOT, SEED + 450 + len(ledger) * 3)
            if met is not None and cal is not None:
                met.update({kk: cal[kk] for kk in (
                    "c_log_lift", "n_train", "brier_ind", "brier_dep", "brier_market",
                    "brier_skill_vs_market", "ece_ind", "ece_dep", "calib_slope_dep",
                    "calib_intercept_dep", "delta_brier", "delta_brier_ci_date_lo",
                    "delta_brier_ci_date_hi", "p_delta_brier_pos")})
                cal_summary_rows.append({
                    "panel": "props_f3", "fold": "F3", "variant": vid, "k": k,
                    **{kk: cal[kk] for kk in (
                        "c_log_lift", "n_train", "n_test", "mean_p_ind", "mean_p_dep",
                        "mean_market_price", "brier_ind", "brier_dep", "brier_market",
                        "brier_skill_vs_market", "ece_ind", "ece_dep", "calib_slope_dep",
                        "calib_intercept_dep", "delta_brier", "delta_brier_ci_date_lo",
                        "delta_brier_ci_date_hi", "p_delta_brier_pos")}})
                for b in cal["_bins_dep"]:
                    cal_bins_rows.append({"panel": "props_f3", "fold": "F3", "variant": vid,
                                          "model": "p_dep", **b})
                ledger.append({"test_type": "calibration", "panel": "props_f3", "fold": "F3",
                               "subset": "all", "variant": vid, "direction": direction,
                               "n": cal["n_test"], "delta_brier": cal["delta_brier"],
                               "p_delta_brier_pos": cal["p_delta_brier_pos"],
                               "brier_ind": cal["brier_ind"], "brier_dep": cal["brier_dep"],
                               "brier_market": cal["brier_market"],
                               "brier_skill_vs_market": cal["brier_skill_vs_market"]})
            ledger.append(ledger_row("formal", "props_f3", "F3", "all", vid, direction, met))
            rec["folds"]["F3"] = met
            rec["oos"] = met
            if cal is not None:
                pm = prod_cols(te, "price_", k)
                yy = prod_cols(te, "y_", k)
                pdep = cal["_pdep"]
            else:
                pm = prod_cols(te, "price_", k)
                yy = prod_cols(te, "y_", k)
                pdep = prod_cols(te, "p_", k)
            oos_pred_frames[vid] = pd.DataFrame({
                "variant": vid, "date": te["date"].values, "gid": te["gid"].values,
                "outcome": yy, "p_market": pm,
                "p_model": np.clip(pdep, 1e-6, 1 - 1e-6)})
        prop_results.append(rec)
        return rec

    for vid, market, side, direction in PROP_VARIANTS:
        hstd = make_teammate_pairs(hist_legs, market, side)
        fstd = make_teammate_pairs(f3_prop_legs, market, side)
        eval_prop_variant(vid, hstd, 2, direction, fstd)

    # Prop near-miss & inverse diagnostics (F2 2025-26 and F3 Dec-2026)
    log("prop near-miss and inverse-side diagnostics ...")
    prop_nm_audit = {}
    for vid, market, side, direction in PROP_VARIANTS:
        k = 2
        for panel_name, legs, seasons in (("props_hist_F2", hist_legs, ("2025-26",)),
                                          ("props_f3", f3_prop_legs, None)):
            std = make_teammate_pairs(legs, market, side)
            if seasons is not None:
                std = std[std.season.isin(seasons)].copy()
            if len(std) == 0:
                continue
            gaps = []
            for i in range(1, k + 1):
                g = pd.to_numeric(std[f"actual_{i}"], errors="coerce") - pd.to_numeric(std[f"line_{i}"], errors="coerce")
                gaps.append(g.to_numpy(float))
            gmat = np.vstack(gaps)
            std["near_miss_any"] = np.any(np.isclose(np.abs(gmat), 0.5), axis=0)
            std["near_miss_missed_over"] = np.any(np.isclose(gmat, -0.5), axis=0)
            prop_nm_audit[f"{panel_name}:{vid}"] = {
                "n": int(len(std)),
                "n_near_miss_any": int(std["near_miss_any"].sum()),
                "n_near_miss_missed_over": int(std["near_miss_missed_over"].sum()),
                "n_actual_joined": int(pd.to_numeric(std["actual_1"], errors="coerce").notna().sum()),
            }
            for subset_name in ("near_miss_any", "near_miss_missed_over"):
                sub = std[std[subset_name]].copy()
                base_dir = direction
                for tag, frame in (("side", sub),
                                   ("inv", make_inverse_df(sub, k, panel_name == "props_f3"))):
                    duse = base_dir if tag == "side" else ("negative" if base_dir == "positive" else "positive")
                    met = core_metrics(frame, k, duse, B_BOOT, SEED + 1300 + len(ledger) * 3,
                                       real_ask=(panel_name == "props_f3")) if len(frame) else None
                    if met is None:
                        continue
                    row = ledger_row("near_miss", panel_name,
                                     "F3" if panel_name == "props_f3" else "F2",
                                     subset_name, f"{vid}|{tag}", duse, met)
                    row["post_game_diagnostic"] = True
                    row["side_tag"] = tag
                    ledger.append(row)
                    near_miss_rows.append(row)

    # ------------------------------------------------------------------
    # Hybrid player-prop + period-market variants (F3 real asks; walk-forward over F3 dates)
    # ------------------------------------------------------------------
    log(f"evaluating {len(HYBRID_VARIANTS)} hybrid prop+period variants ...")
    hybrid_results = []
    hybrid_fold_audit = {}
    hybrid_nm_audit = {}
    for vi, (vid, pmk, pside, pfam, pside2, match_team) in enumerate(HYBRID_VARIANTS):
        h = make_hybrid_pairs(f3_prop_legs, period_legs["main"], amap,
                              pmk, pside, pfam, pside2, match_team)
        k = 2
        if len(h) == 0:
            hybrid_results.append({"variant": vid, "k": k, "n": 0, "underpowered": True,
                                   "legs": [f"{pmk}|{pside}", f"{pfam}|{pside2}"],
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
        hybrid_nm_audit[vid] = {
            "n": int(len(h)),
            "n_near_miss_any": int(h["near_miss_any"].sum()),
            "n_near_miss_missed_over": int(h["near_miss_missed_over"].sum()),
            "n_actual_joined_leg1": int(pd.to_numeric(h["actual_1"], errors="coerce").notna().sum()),
            "n_actual_joined_leg2": int(pd.to_numeric(h["actual_2"], errors="coerce").notna().sum()),
        }
        rec = {"variant": vid, "k": k, "direction": "positive",
               "legs": [f"{pmk}|{pside}", f"{pfam}|{pside2}"], "folds": {}, "oos": None}
        for fi, (fname, train_dates, test_dates) in enumerate(hybrid_folds + [hybrid_oos]):
            tr = h[h.date.isin(train_dates)]
            te = h[h.date.isin(test_dates)]
            if fname == "OOS":
                hybrid_fold_audit[vid] = check_fold_clean(h, train_dates, test_dates)
            met = core_metrics(te, k, "positive", B_BOOT, SEED + 3000 + vi * 100 + fi * 7,
                               real_ask=True) if len(te) else None
            if met is None:
                continue
            cal = calibration_metrics(tr, te, k, True, B_BOOT,
                                      SEED + 3000 + vi * 100 + fi * 7 + 3)
            if cal is not None:
                met.update({kk: cal[kk] for kk in (
                    "c_log_lift", "n_train", "brier_ind", "brier_dep", "brier_market",
                    "brier_skill_vs_market", "ece_ind", "ece_dep", "calib_slope_dep",
                    "calib_intercept_dep", "delta_brier", "delta_brier_ci_date_lo",
                    "delta_brier_ci_date_hi", "p_delta_brier_pos")})
                if fname == "OOS":
                    cal_summary_rows.append({
                        "panel": "hybrid_f3", "fold": fname, "variant": vid, "k": k,
                        **{kk: cal[kk] for kk in (
                            "c_log_lift", "n_train", "n_test", "mean_p_ind", "mean_p_dep",
                            "mean_market_price", "brier_ind", "brier_dep", "brier_market",
                            "brier_skill_vs_market", "ece_ind", "ece_dep", "calib_slope_dep",
                            "calib_intercept_dep", "delta_brier", "delta_brier_ci_date_lo",
                            "delta_brier_ci_date_hi", "p_delta_brier_pos")}})
                    for b in cal["_bins_dep"]:
                        cal_bins_rows.append({"panel": "hybrid_f3", "fold": fname, "variant": vid,
                                              "model": "p_dep", **b})
                    ledger.append({"test_type": "calibration", "panel": "hybrid_f3", "fold": fname,
                                   "subset": "all", "variant": vid, "direction": "positive",
                                   "n": cal["n_test"], "delta_brier": cal["delta_brier"],
                                   "p_delta_brier_pos": cal["p_delta_brier_pos"],
                                   "brier_ind": cal["brier_ind"], "brier_dep": cal["brier_dep"],
                                   "brier_market": cal["brier_market"],
                                   "brier_skill_vs_market": cal["brier_skill_vs_market"]})
            ledger.append(ledger_row("formal", "hybrid_f3", fname, "all", vid, "positive", met))
            rec["folds"][fname] = met
            if fname == "OOS":
                rec["oos"] = met
                pm = prod_cols(te, "price_", k)
                yy = prod_cols(te, "y_", k)
                pdep = cal["_pdep"] if cal is not None else prod_cols(te, "p_", k)
                oos_pred_frames[vid] = pd.DataFrame({
                    "variant": vid, "date": te["date"].values, "gid": te["gid"].values,
                    "outcome": yy, "p_market": pm,
                    "p_model": np.clip(pdep, 1e-6, 1 - 1e-6)})
        hybrid_results.append(rec)
        for subset_name in ("near_miss_any", "near_miss_missed_over"):
            sub = h[h[subset_name]].copy()
            for tag, frame in (("side", sub), ("inv", make_inverse_df(sub, k, True))):
                duse = "positive" if tag == "side" else "negative"
                met = core_metrics(frame, k, duse, B_BOOT,
                                   SEED + 3500 + vi * 17 + (0 if tag == "side" else 5),
                                   real_ask=True) if len(frame) else None
                if met is None:
                    continue
                row = ledger_row("near_miss", "hybrid_f3", "F3", subset_name,
                                 f"{vid}|{tag}", duse, met)
                row["post_game_diagnostic"] = True
                row["side_tag"] = tag
                ledger.append(row)
                near_miss_rows.append(row)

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
    for panel_name in ("period", "props_hist", "props_f3", "hybrid_f3"):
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
    for panel_name in ("period", "props_f3", "hybrid_f3"):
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
    _attach_q(prop_results)
    _attach_q(hybrid_results)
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

    oos_formal = ldf[(ldf["test_type"] == "formal") & (ldf["fold"].isin(["OOS", "F3"]))].copy()
    primary_rows = []
    for _, row in oos_formal.iterrows():
        if row["panel"] == "props_hist":
            continue
        if row["panel"] == "period" and row["fold"] != "OOS":
            continue
        if row["panel"] == "props_f3" and row["fold"] != "F3":
            continue
        if row["panel"] == "hybrid_f3" and row["fold"] != "OOS":
            continue
        r = safe(row.to_dict())
        r["raw_gate_pass"] = passes_raw(row.to_dict())
        primary_rows.append(r)
    raw_winners = [r["variant"] for r in primary_rows if r["raw_gate_pass"]]

    # Compact predictions (deleted locally after frozen_evaluator / blind per disk hygiene)
    if oos_pred_frames:
        oos_all = pd.concat(list(oos_pred_frames.values()), ignore_index=True)
        oos_all.to_parquet(OUT_DIR / "oos_preds.parquet", index=False)

    formal = ldf[ldf.test_type == "formal"]
    lift_sig = int((formal["q_bh_lift_global"] <= 0.05).sum())
    roi_sig = int((formal["q_bh_roi_global"] <= 0.05).sum())
    verdict = "NO EDGE"
    edge_bool = False

    def compact_results(results):
        out = []
        for r in results:
            rr = dict(r)
            if "folds" in rr:
                rr["folds"] = {k: {kk: vv for kk, vv in v.items()} for k, v in rr["folds"].items()}
            out.append(rr)
        return out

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
        "props": {
            "F1": {"train": "2023-24", "test": "2024-25"},
            "F2": {"train": "2023-24..2024-25", "test": "2025-26"},
            "F3": {"train": "2023-24..2025-26", "test": "Dec-2026 F3 real Kalshi asks"},
        },
        "hybrid": {
            "dates": len(hybrid_dates), "date_min": hybrid_dates[0], "date_max": hybrid_dates[-1],
            "walk_forward_start_idx": int(hybrid_start),
            "folds": [{"fold": f, "train_dates": len(tr), "test_dates": len(te),
                       "test_min": min(te), "test_max": max(te)} for f, tr, te in hybrid_folds],
            "oos": {"train_dates": len(hybrid_oos[1]), "test_dates": len(hybrid_oos[2]),
                    "test_min": min(hybrid_oos[2]), "test_max": max(hybrid_oos[2])},
            "fold_audit": hybrid_fold_audit,
            "note": "F3-only panel has 17 ET dates; OOS last 11 dates is below the 15-date raw gate by design and is reported as walk-forward exploratory.",
        },
        "leakage_checks": {
            "period_chronological_clean": all(v.get("chronological_clean") for v in period_fold_audit.values()) if period_fold_audit else True,
            "period_no_shared_gids": all(v.get("no_group_overlap") for v in period_fold_audit.values()) if period_fold_audit else True,
            "hybrid_chronological_clean": all(v.get("chronological_clean") for v in hybrid_fold_audit.values()) if hybrid_fold_audit else True,
            "hybrid_no_shared_gids": all(v.get("no_group_overlap") for v in hybrid_fold_audit.values()) if hybrid_fold_audit else True,
            "hist_train_before_test": True,
            "f3_after_history": bool(hist_audit["date_max"] < f3_audit["f3_date_min"]),
            "max_date_used": MAX_DATE,
            "post_tip_or_holdout_used": False,
        },
    }

    result = {
        "study": STUDY_ID,
        "stem": STEM,
        "generated_utc": pd.Timestamp.now(tz="UTC").isoformat(),
        "runtime_s": round(time.time() - T0, 2),
        "title": "Positive-correlation stacks IV: period/NHL completion, NBA teammate prop pairs, and player-prop + period-market hybrid stacks (walk-forward)",
        "verdict": verdict,
        "EDGE": bool(edge_bool),
        "DEPLOYABLE_FIX": False,
        "final_winners": [],
        "raw_gate_winners": raw_winners,
        "guardrails": {
            "research_only": True,
            "bets_or_apis": 0,
            "sqlite_opened": False,
            "translated_main_fair_used": 0,
            "synthetic_fair_ask_used": 0,
            "real_ask_only": True,
            "period_source": "period_panel.parquet <- research/strategy_lab/leg_selection_grid_data/periods/snapshots.json + mk_*.json via period_loader (real Kalshi bid/ask, pre-tip top-of-book)",
            "f3_source": "fbq_fs_20261229_1455_0083_poscorr_work/inputs/f3_panel.parquet (_fbq711_work/f3_panel.parquet: quote_time_log pregame + results.jsonl finalized; 18 ET dates 2026-12-03..2026-12-25, 28,827 tickers, 57,566 side rows)",
            "hist_source": "fbq795_work/hist_panel.parquet real-vig consensus main (2023-24..2025-26)",
            "et_slate_date_joins": True,
            "full_f3_coverage_gate": f3_global["f3_panel_coverage_gate_15_dates_23k_tickers"],
            "max_date_allowed": MAX_DATE,
            "nov28_29_excluded": True,
            "maker_claim": False,
            "maker_fill_simulator_run": False,
            "maker_note": "No maker-priced ROI or EDGE claim is made; maker simulator not needed.",
            "fee": "exact taker flat-$1 ceil(0.07*(1-p)*100)/100",
            "rfq_haircut_primary_stress_h": H_PRIMARY,
            "independence_product_benchmark_caveat": "Product of single-leg asks/quotes is NOT a real combo/RFQ quote; ROI is a diagnostic under the MA-03/clone RFQ-haircut framework, not a taker/maker ROI claim.",
            "pre_registered_variants": {"period": len(PERIOD_VARIANTS), "props": len(PROP_VARIANTS), "hybrid": len(HYBRID_VARIANTS)},
            "prior_best_variant": "1H total NO + 1Q total NO (MA-03)",
            "winner_band_note": "3-way period WINNER quotes sit near 50c; winner-family variants use pre-registered wider band 60-95c (target 85c, exclude TIE) while totals/spread/team-total use 85-95c (target 88c).",
            "nested_pairs_avoided": "Nested same-team spread+ML NCAAB pairs omitted by design (cover implies win -> mechanical product-benchmark lift); non-nested NCAAB pairs were covered by prior study 0011. New variants cover NBA/NHL period markets, NBA teammate props, and NBA prop+period hybrids.",
            "near_miss_definition": "post-game diagnostic: leg landed 0.5 from its line (|actual-line|=0.5); missed_over: over missed by 0.5 (actual=line-0.5); not pregame-selectable; line-less winner variants have no near-miss line.",
        },
        "coverage": {
            "period": period_audit,
            "f3": f3_audit,
            "f3_global": f3_global,
            "hist": hist_audit,
            "period_nearmiss_actual_join": period_nm_oos_audit,
            "prop_nearmiss_actual_join": prop_nm_audit,
            "hybrid_nearmiss_actual_join": hybrid_nm_audit,
        },
        "splits": splits,
        "period_variants": compact_results(period_results),
        "prop_variants": compact_results(prop_results),
        "hybrid_variants": compact_results(hybrid_results),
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
                for p in ("period", "props_hist", "props_f3", "hybrid_f3")},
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
    log(f"DONE core: variants={len(PERIOD_VARIANTS)}+{len(PROP_VARIANTS)}+{len(HYBRID_VARIANTS)} raw_winners={raw_winners} "
        f"ledger_rows={len(ldf)} formal={len(formal)}")
    print(json.dumps({
        "verdict": verdict, "raw_winners": raw_winners,
        "ledger_rows": int(len(ldf)), "formal_rows": int(len(formal)),
        "period_top": [{"variant": r["variant"], "n": r["oos"]["n"],
                        "roi_h1": r["oos"].get("roi_h1"), "roi_h834": r["oos"].get("roi_h834"),
                        "lift": r["oos"].get("lift_realized")}
                       for r in sorted([x for x in period_results if x.get("oos")],
                                       key=lambda x: x["oos"].get("roi_h1") or -9, reverse=True)[:5]],
        "prop_top": [{"variant": r["variant"], "n": r.get("folds", {}).get("F3", {}).get("n"),
                      "lift": r.get("folds", {}).get("F3", {}).get("lift_realized"),
                      "roi_h1": r.get("folds", {}).get("F3", {}).get("roi_h1")}
                     for r in prop_results],
        "hybrid_top": [{"variant": r["variant"], "n": r.get("oos", {}).get("n") if r.get("oos") else None,
                        "lift": r.get("oos", {}).get("lift_realized") if r.get("oos") else None,
                        "roi_h1": r.get("oos", {}).get("roi_h1") if r.get("oos") else None}
                       for r in hybrid_results],
    }, indent=1, default=str))


if __name__ == "__main__":
    main()
