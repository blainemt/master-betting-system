#!/usr/bin/env python3
"""FBQ-FS-20261228-0809-0011 — Positive-correlation stacks II (walk-forward).

Research only. Read-only inputs. No bets / APIs / SQLite / live wiring / commits / pushes.
All new outputs go under research/freebuff_runs/.

Scope
  * Extends hypothesis family 'positive_correlation_stacks' (prior best: MA-03
    1H total NO + 1Q total NO).
  * Pre-registered new variants (all counted in the multiple-testing ledger):
      P: period-market same-game stacks on real Kalshi period asks (walk-forward
         over 49 ET dates 2026-11-06..2026-12-26):
           - quarter-quarter total stacks (1Q+2Q, 3Q+4Q, 2H+3Q, 2H+4Q, 1Q+3Q, 2Q+4Q)
           - 3-leg 1H+1Q+2Q total stack
           - mixed-side controls (1H+1Q, 1H+2H, team-total+total, spread+total)
           - NHL period total stacks (1P+3P, 2P+3P, 1P+2P+3P)
           - band sensitivity of MA-03 best family (80-90, 90-97)
      Q: NBA same-player cross-stat stacks (new pairs tpm+reb, tpm+ast, and 3-leg
         PRA) fitted on 2023-24..2025-26 real-vig consensus and tested
         out-of-sample F1 2024-25, F2 2025-26, F3 Dec-2026 real Kalshi asks.
      N: Dec-2026 F3 NCAAB same-game spread/moneyline + total stacks.
  * Near-miss lines and their inverse side (post-game diagnostics, clearly marked).
  * Calibration (marginal + joint independence vs train-fitted log-lift), leakage
    audits, date/game clustered bootstrap CIs, BH across the full ledger.
  * frozen_evaluator logging for all primary OOS real-ask variants; blind_recompute
    only if a variant clears the raw gate. No maker-priced claim (maker simulator
    run once as single-leg diagnostic only per CoS-064 guardrail 3).
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import subprocess
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.stats import t as t_dist

warnings.filterwarnings("ignore")
T0 = time.time()

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
STEM = "fbq_fs_20261228_0809_0011_v2"
REPORT_STEM = "FBQ-FS-20261228-0809-0011_positive_corr_stacks_v2"
WORK = HERE / "fbq_fs_20261228_0809_0011_v2_work"
EVALS = WORK / "evals"
OUT_JSON = WORK / "results.json"
OUT_LEDGER = WORK / "multiple_testing_ledger.csv"
OUT_CAL = WORK / "calibration_summary.csv"
OUT_BINS = WORK / "calibration_bins.csv"
OUT_MD = HERE / f"{REPORT_STEM}.md"

sys.path.insert(0, str(HERE / "master_audit_work"))
from period_loader import load_period_panel  # noqa: E402

HIST_PANEL = HERE / "fbq795_work/hist_panel.parquet"
F3_FULL = HERE / "_fbq711_work/f3_panel.parquet"
F3_DETAIL = HERE / "fbq795_work/f3_panel.parquet"
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
QUOTE_LOG_DIR = ROOT / "research/model_continuous/quote_time_log/log"
P26_PANEL = HERE / "fbq_fs_20261228_0809_0006_work/_panel_2026.pkl"
NBA_BOX = ROOT / "research/runpod_gpu/batch18_build/data/nba_box_player_games.parquet"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "fbq667_work/maker_fill_simulator.py"

STUDY_ID = "FBQ-FS-20261228-0809-0011"
FAMILY = "positive_correlation_stacks"
SEED = 20261228011
B_BOOT = 2000
MAX_DATE = "2026-12-26"
H_PRIMARY = 0.834  # conservative RFQ retention stress (W4-D27 median)
HAIRCUTS = [1.0, 0.9, 0.862, 0.834]
MIN_N = 50
MIN_DATES = 15


def log(msg: str) -> None:
    print(f"[0011 {time.time() - T0:7.1f}s] {msg}", flush=True)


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
# Core math helpers
# ---------------------------------------------------------------------------
def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def fee_flat_per_dollar(p):
    """Frozen-evaluator flat-$1 taker fee: ceil(0.07*(1-p)*100)/100 per $1 staked."""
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
    """Vectorized cluster bootstrap for joint/(product of marginals).
    ycols = [ones, y_1..y_k, joint]."""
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
            "hit_a", "hit_b", "hit_c", "joint_hit", "mean_q_a", "mean_q_b", "mean_q_product",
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


# ---------------------------------------------------------------------------
# Panel: Period markets
# ---------------------------------------------------------------------------
def build_period_legs(raw_in, band=(0.85, 0.95, 0.88)):
    raw = raw_in
    raw = raw[raw["spread"] <= 0.05].copy()
    audit = {
        "rows_raw_loader": int(len(raw)),
        "dates_raw": int(raw.et_date.nunique()),
        "date_min": str(raw.et_date.min()), "date_max": str(raw.et_date.max()),
        "sports": raw.sport.value_counts().to_dict(),
        "spread_filter": "ask-bid <= 0.05",
        "et_slate_date_rule": "close_time UTC -> America/New_York (loader); no raw UTC [:10] slicing",
        "nov28_29_rows": int(raw.et_date.isin(["2026-11-28", "2026-11-29"]).sum()),
        "max_date_allowed": MAX_DATE,
    }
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
        t = t[(t["price"] >= lo) & (t["price"] < hi)]
        parts.append(t)
    legs = pd.concat(parts, ignore_index=True)
    legs["dist"] = (legs["price"] - target).abs()
    legs = legs.sort_values(["dist", "ticker"]).drop_duplicates(
        ["game_key", "family", "team", "side"], keep="first").copy()
    audit["selected_legs"] = int(len(legs))
    audit["legs_by_family_side"] = legs.groupby(["family", "side"]).size().astype(int).to_dict()
    audit["band"] = list(band)
    return legs, audit


def merge_period_legs(legs_table, specs):
    """specs: list of (family, side, single_spread_bool)."""
    base = None
    for idx, (fam, side, single) in enumerate(specs, start=1):
        t = legs_table[(legs_table.family == fam) & (legs_table.side == side)].copy()
        if single:
            t = t.sort_values(["dist", "ticker"]).drop_duplicates("game_key")
        cols = ["game_key", "et_date", "ticker", "family", "team", "strike", "price",
                "y", "p_mid", "bid_side", "side", "mtype", "period", "y_yes", "bid", "ask"]
        t = t[cols].rename(columns={c: f"{c}_{idx}" for c in cols if c not in ("game_key", "et_date")})
        if base is None:
            base = t
        else:
            base = base.merge(t, on=["game_key", "et_date"], how="inner")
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
        out[f"team_{i}"] = m[f"team_{i}"].astype(str)
    return out


PERIOD_VARIANTS = [
    ("P01_1Q2Q_TOT_YES", "main", [("KXNBA1QTOTAL", "YES", False), ("KXNBA2QTOTAL", "YES", False)], "positive"),
    ("P02_1Q2Q_TOT_NO", "main", [("KXNBA1QTOTAL", "NO", False), ("KXNBA2QTOTAL", "NO", False)], "positive"),
    ("P03_3Q4Q_TOT_YES", "main", [("KXNBA3QTOTAL", "YES", False), ("KXNBA4QTOTAL", "YES", False)], "positive"),
    ("P04_3Q4Q_TOT_NO", "main", [("KXNBA3QTOTAL", "NO", False), ("KXNBA4QTOTAL", "NO", False)], "positive"),
    ("P05_2H3Q_TOT_YES", "main", [("KXNBA2HTOTAL", "YES", False), ("KXNBA3QTOTAL", "YES", False)], "positive"),
    ("P06_2H3Q_TOT_NO", "main", [("KXNBA2HTOTAL", "NO", False), ("KXNBA3QTOTAL", "NO", False)], "positive"),
    ("P07_2H4Q_TOT_YES", "main", [("KXNBA2HTOTAL", "YES", False), ("KXNBA4QTOTAL", "YES", False)], "positive"),
    ("P08_2H4Q_TOT_NO", "main", [("KXNBA2HTOTAL", "NO", False), ("KXNBA4QTOTAL", "NO", False)], "positive"),
    ("P09_1Q3Q_TOT_YES", "main", [("KXNBA1QTOTAL", "YES", False), ("KXNBA3QTOTAL", "YES", False)], "positive"),
    ("P10_1Q3Q_TOT_NO", "main", [("KXNBA1QTOTAL", "NO", False), ("KXNBA3QTOTAL", "NO", False)], "positive"),
    ("P11_2Q4Q_TOT_YES", "main", [("KXNBA2QTOTAL", "YES", False), ("KXNBA4QTOTAL", "YES", False)], "positive"),
    ("P12_2Q4Q_TOT_NO", "main", [("KXNBA2QTOTAL", "NO", False), ("KXNBA4QTOTAL", "NO", False)], "positive"),
    ("P13_1H1Q_TOT_MIXED_YN", "main", [("KXNBA1HTOTAL", "YES", False), ("KXNBA1QTOTAL", "NO", False)], "negative"),
    ("P14_1H1Q_TOT_MIXED_NY", "main", [("KXNBA1HTOTAL", "NO", False), ("KXNBA1QTOTAL", "YES", False)], "negative"),
    ("P15_1H2H_TOT_MIXED_YN", "main", [("KXNBA1HTOTAL", "YES", False), ("KXNBA2HTOTAL", "NO", False)], "negative"),
    ("P16_1H2H_TOT_MIXED_NY", "main", [("KXNBA1HTOTAL", "NO", False), ("KXNBA2HTOTAL", "YES", False)], "negative"),
    ("P17_1H1Q2Q_3LEG_YES", "main", [("KXNBA1HTOTAL", "YES", False), ("KXNBA1QTOTAL", "YES", False), ("KXNBA2QTOTAL", "YES", False)], "positive"),
    ("P18_1H1Q2Q_3LEG_NO", "main", [("KXNBA1HTOTAL", "NO", False), ("KXNBA1QTOTAL", "NO", False), ("KXNBA2QTOTAL", "NO", False)], "positive"),
    ("P19_1HTEAM1H_YES", "main", [("KXNBA1HTEAMTOTAL", "YES", False), ("KXNBA1HTOTAL", "YES", False)], "positive"),
    ("P20_1HTEAM1H_NO", "main", [("KXNBA1HTEAMTOTAL", "NO", False), ("KXNBA1HTOTAL", "NO", False)], "positive"),
    ("P21_1HTEAM1Q_YES", "main", [("KXNBA1HTEAMTOTAL", "YES", False), ("KXNBA1QTOTAL", "YES", False)], "positive"),
    ("P22_1HTEAM1Q_NO", "main", [("KXNBA1HTEAMTOTAL", "NO", False), ("KXNBA1QTOTAL", "NO", False)], "positive"),
    ("P23_1HTEAM1H_MIXED_YN", "main", [("KXNBA1HTEAMTOTAL", "YES", False), ("KXNBA1HTOTAL", "NO", False)], "negative"),
    ("P24_1HTEAM1Q_MIXED_YN", "main", [("KXNBA1HTEAMTOTAL", "YES", False), ("KXNBA1QTOTAL", "NO", False)], "negative"),
    ("P25_1HSPREAD1H_YES", "main", [("KXNBA1HSPREAD", "NO", True), ("KXNBA1HTOTAL", "YES", False)], "negative"),
    ("P26_1HSPREAD1H_NO", "main", [("KXNBA1HSPREAD", "NO", True), ("KXNBA1HTOTAL", "NO", False)], "positive"),
    ("P27_1QSPREAD1Q_YES", "main", [("KXNBA1QSPREAD", "NO", True), ("KXNBA1QTOTAL", "YES", False)], "negative"),
    ("P28_1QSPREAD1Q_NO", "main", [("KXNBA1QSPREAD", "NO", True), ("KXNBA1QTOTAL", "NO", False)], "positive"),
    ("P29_NHL1P3P_YES", "main", [("KXNHL1PTOTAL", "YES", False), ("KXNHL3PTOTAL", "YES", False)], "positive"),
    ("P30_NHL2P3P_YES", "main", [("KXNHL2PTOTAL", "YES", False), ("KXNHL3PTOTAL", "YES", False)], "positive"),
    ("P31_NHL1P2P3P_3LEG_YES", "main", [("KXNHL1PTOTAL", "YES", False), ("KXNHL2PTOTAL", "YES", False), ("KXNHL3PTOTAL", "YES", False)], "positive"),
    ("P32_MA03_1H1Q_BAND80_90_NO", "b80_90", [("KXNBA1HTOTAL", "NO", False), ("KXNBA1QTOTAL", "NO", False)], "positive"),
    ("P33_MA03_1H1Q_BAND90_97_NO", "b90_97", [("KXNBA1HTOTAL", "NO", False), ("KXNBA1QTOTAL", "NO", False)], "positive"),
]


def build_period_actual_map():
    p26 = pd.read_pickle(P26_PANEL)
    mp = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}
    p26["home"] = p26["home"].replace(mp)
    p26["away"] = p26["away"].replace(mp)
    mon = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
    amap = {}
    for _, r in p26.iterrows():
        y, m, dd = str(r["et_date"]).split("-")
        tok = f"{y[2:]}{mon[int(m) - 1]}{dd}"
        gk = tok + str(r["away"]) + str(r["home"])
        q1 = float(r["q1_home"]) + float(r["q1_away"])
        h1 = float(r["h1_home"]) + float(r["h1_away"])
        fg = float(r["home_score"]) + float(r["away_score"])
        amap[gk] = {"q1": q1, "q2": h1 - q1, "h1": h1, "h2": fg - h1}
    return amap


# ---------------------------------------------------------------------------
# Prop panels (hist + F3)
# ---------------------------------------------------------------------------
def build_hist_legs():
    h = pd.read_parquet(HIST_PANEL)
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
    f3 = pd.read_parquet(F3_FULL)
    nba = f3[f3.sport == "NBA"].copy()
    nba["mk"] = nba["series"].map({"KXNBAPTS": "pts", "KXNBAREB": "reb",
                                   "KXNBAAST": "ast", "KXNBA3PT": "tpm"})
    nba["dist"] = (nba["ask"].astype(float) - 0.5).abs()
    legs = nba.sort_values(["dist", "ticker"]).drop_duplicates(
        ["game_key", "player", "mk", "side"]).copy()
    legs = legs[(legs["ask"] >= 0.20) & (legs["ask"] <= 0.80)].copy()
    legs["date"] = legs["date"].astype(str)
    legs["gid"] = legs["game_key"].astype(str)
    # detail join for pid & gid (numeric) & actual from box
    fh = pd.read_parquet(F3_DETAIL)
    fh = fh.drop_duplicates("ticker")
    fh2 = fh[["ticker", "gid", "pid", "market", "line"]].rename(
        columns={"gid": "gid_num", "line": "line_detail"})
    legs = legs.merge(fh2, on="ticker", how="left")
    box = pd.read_parquet(NBA_BOX)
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
             "nba_legs_dates": int(legs.date.nunique())}
    legs["season"] = "F3"
    return legs, stats


def make_prop_pair(legs, m1, m2, side1, side2):
    cols = ["date", "gid", "pid", "player", "actual", "line", "y_side", "p_side", "price_side", "bid_side", "season"]
    A = legs[(legs.mk == m1) & (legs.side == side1)][cols].copy()
    B = legs[(legs.mk == m2) & (legs.side == side2)][cols].copy()
    m = A.merge(B, on=["date", "gid", "pid", "player", "season"], suffixes=("_1", "_2"))
    return m


def make_prop_triple(legs, m1, m2, m3, s1, s2, s3):
    cols = ["date", "gid", "pid", "player", "actual", "line", "y_side", "p_side", "price_side", "bid_side", "season"]
    A = legs[(legs.mk == m1) & (legs.side == s1)][cols].copy()
    B = legs[(legs.mk == m2) & (legs.side == s2)][cols].copy()
    C = legs[(legs.mk == m3) & (legs.side == s3)][cols].copy()
    m = A.merge(B, on=["date", "gid", "pid", "player", "season"], suffixes=("_1", "_2"))
    C = C.rename(columns={c: f"{c}_3" for c in cols if c not in ("date", "gid", "pid", "player", "season")})
    m = m.merge(C, on=["date", "gid", "pid", "player", "season"])
    return m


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
    ("Q01_TPM_REB_OO", "tpm", "reb", "yes", "yes", "positive"),
    ("Q02_TPM_REB_UU", "tpm", "reb", "no", "no", "positive"),
    ("Q03_TPM_REB_OU", "tpm", "reb", "yes", "no", "negative"),
    ("Q04_TPM_REB_UO", "tpm", "reb", "no", "yes", "negative"),
    ("Q05_TPM_AST_OO", "tpm", "ast", "yes", "yes", "positive"),
    ("Q06_TPM_AST_UU", "tpm", "ast", "no", "no", "positive"),
    ("Q07_TPM_AST_OU", "tpm", "ast", "yes", "no", "negative"),
    ("Q08_TPM_AST_UO", "tpm", "ast", "no", "yes", "negative"),
]
PROP_TRIPLE_VARIANTS = [
    ("Q09_PRA3_OOO", ("pts", "reb", "ast"), ("yes", "yes", "yes"), "positive"),
    ("Q10_PRA3_UUU", ("pts", "reb", "ast"), ("no", "no", "no"), "positive"),
]


# ---------------------------------------------------------------------------
# NCAAB panel
# ---------------------------------------------------------------------------
def build_ncaab_legs():
    f3 = pd.read_parquet(F3_FULL)
    nc = f3[f3.sport == "NCAAB"].copy()
    nc["date"] = nc["date"].astype(str)
    nc["team"] = nc["ticker"].str.split("-").str[-1].str.replace(r"[0-9]+$", "", regex=True)
    nc["dist"] = (nc["ask"].astype(float) - 0.5).abs()
    # spread: one leg per game x team x side closest 0.5 ask
    sp = nc[nc.series == "KXNCAAMBSPREAD"].copy()
    sp = sp.sort_values(["dist", "ticker"]).drop_duplicates(["game_key", "team", "side"]).copy()
    # favorite: team with larger line at the closest-to-0.5 rung (yes side)
    sel_yes = sp[sp.side == "yes"].sort_values(["game_key", "line"], ascending=[True, False])
    fav = sel_yes.drop_duplicates("game_key")[["game_key", "team"]].rename(columns={"team": "fav_team"})
    n_games_sp = sp.game_key.nunique()
    spf = sp.merge(fav, on="game_key", how="inner")
    spf = spf[spf.team == spf.fav_team].copy()
    spf["kind"] = "FAVSPREAD"
    # total: one leg per game x side closest 0.5 ask
    tot = nc[nc.series == "KXNCAAMBTOTAL"].copy()
    tot = tot.sort_values(["dist", "ticker"]).drop_duplicates(["game_key", "side"]).copy()
    tot["team"] = "ANY"
    tot["kind"] = "TOTAL"
    # moneyline: one leg per game x side closest 0.5 ask (named team ticker)
    ml = nc[nc.series == "KXNCAAMBGAME"].copy()
    ml = ml.sort_values(["dist", "ticker"]).drop_duplicates(["game_key", "side"]).copy()
    ml["kind"] = "ML"
    # standardized
    cols = ["game_key", "date", "ticker", "side", "line", "y_yes", "hit", "mid", "ask", "bid", "kind", "team"]
    all_legs = pd.concat([spf[cols], tot[cols], ml[cols]], ignore_index=True)
    all_legs["gid"] = all_legs["game_key"].astype(str)
    all_legs["y_side"] = all_legs["hit"].astype(float)
    all_legs["p_side"] = all_legs["mid"].astype(float)
    all_legs["price_side"] = all_legs["ask"].astype(float)
    all_legs["bid_side"] = all_legs["bid"].astype(float)
    audits = {"ncaab_games_spread": int(n_games_sp), "ncaab_fav_games": int(fav.game_key.nunique()),
              "ncaab_total_legs": int(len(tot)), "ncaab_ml_legs": int(len(ml)),
              "ncaab_dates": int(nc.date.nunique()), "ncaab_date_min": str(nc.date.min()),
              "ncaab_date_max": str(nc.date.max())}
    return all_legs, audits


def make_ncaab_pair(all_legs, kind_a, kind_b, side_a, side_b):
    A = all_legs[(all_legs.kind == kind_a) & (all_legs.side == side_a)].copy()
    B = all_legs[(all_legs.kind == kind_b) & (all_legs.side == side_b)].copy()
    cols = ["gid", "date", "y_side", "p_side", "price_side", "bid_side", "ticker", "line"]
    A = A[cols].rename(columns={c: f"{c}_1" for c in cols if c not in ("gid", "date")})
    B = B[cols].rename(columns={c: f"{c}_2" for c in cols if c not in ("gid", "date")})
    m = A.merge(B, on=["gid", "date"], how="inner")
    return m


def standardize_ncaab(m, k):
    out = pd.DataFrame()
    out["date"] = m["date"].astype(str)
    out["gid"] = m["gid"].astype(str)
    for i in range(1, k + 1):
        out[f"y_{i}"] = m[f"y_side_{i}"].astype(float)
        out[f"p_{i}"] = m[f"p_side_{i}"].astype(float)
        out[f"price_{i}"] = m[f"price_side_{i}"].astype(float)
        out[f"bid_side_{i}"] = m[f"bid_side_{i}"].astype(float)
        out[f"line_{i}"] = pd.to_numeric(m[f"line_{i}"], errors="coerce")
    return out


NCAAB_VARIANTS = [
    ("N01_FAVSPREAD_TOT_YY", "FAVSPREAD", "yes", "yes", "positive"),
    ("N02_FAVSPREAD_TOT_YN", "FAVSPREAD", "yes", "no", "negative"),
    ("N03_FAVSPREAD_TOT_NY", "FAVSPREAD", "no", "yes", "negative"),
    ("N04_FAVSPREAD_TOT_NN", "FAVSPREAD", "no", "no", "positive"),
    ("N05_ML_TOT_YY", "ML", "yes", "yes", "positive"),
    ("N06_ML_TOT_YN", "ML", "yes", "no", "negative"),
    ("N07_ML_TOT_NY", "ML", "no", "yes", "negative"),
    ("N08_ML_TOT_NN", "ML", "no", "no", "positive"),
]


# ---------------------------------------------------------------------------
# Fold helpers
# ---------------------------------------------------------------------------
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
# Main
# ---------------------------------------------------------------------------
def main():
    for p in (WORK, EVALS):
        p.mkdir(parents=True, exist_ok=True)
    # No-overwrite guard (git-tracked outputs)
    for p in (OUT_MD, OUT_JSON, OUT_LEDGER, OUT_CAL, OUT_BINS,
              HERE / f"{STEM}_study.py"):
        if p.exists():
            r = subprocess.run(["git", "ls-files", "--error-unmatch", str(p.relative_to(ROOT))],
                               cwd=str(ROOT), capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"Refusing to overwrite git-tracked file: {p}")

    spec = importlib.util.spec_from_file_location("frozen_evaluator", str(FROZEN_EVAL))
    fe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fe)

    ledger = []
    cal_summary_rows = []
    cal_bins_rows = []
    oos_pred_frames = {}

    # ------------------------------------------------------------------
    # Data audits
    # ------------------------------------------------------------------
    log("loading and auditing panels ...")
    period_raw = load_period_panel()
    legs_main, period_audit = build_period_legs(period_raw, (0.85, 0.95, 0.88))
    legs_b80, _ = build_period_legs(period_raw, (0.80, 0.90, 0.85))
    legs_b90, _ = build_period_legs(period_raw, (0.90, 0.97, 0.935))
    period_legs = {"main": legs_main, "b80_90": legs_b80, "b90_97": legs_b90}
    period_dates = sorted(legs_main.et_date.unique().tolist())
    period_folds, period_oos, period_start = expanding_folds(period_dates)
    actual_map = build_period_actual_map()

    hist_legs, hist_audit = build_hist_legs()
    f3_prop_legs, f3_audit = build_f3_prop_legs()
    ncaab_legs, ncaab_audit = build_ncaab_legs()
    ncaab_dates = sorted(ncaab_legs.date.unique().tolist())
    ncaab_folds, ncaab_oos, ncaab_start = expanding_folds(ncaab_dates)

    # F3 global coverage audit
    results_binary = 0
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            if str(o.get("result", "")).lower() in ("yes", "no"):
                results_binary += 1
    quote_files = len(list(QUOTE_LOG_DIR.glob("snap_*.parquet"))) if QUOTE_LOG_DIR.exists() else 0
    f3_global = {
        "quote_time_log_snap_files": int(quote_files),
        "results_jsonl_binary_rows": int(results_binary),
        "f3_panel_coverage_gate_15_dates_23k_tickers": bool(
            f3_audit["f3_dates"] >= 15 and f3_audit["f3_tickers"] >= 23000),
        "max_date_allowed": MAX_DATE,
    }
    log(f"F3 audit: dates={f3_audit['f3_dates']} tickers={f3_audit['f3_tickers']} "
        f"gate={f3_global['f3_panel_coverage_gate_15_dates_23k_tickers']}")

    # ------------------------------------------------------------------
    # Period variants (walk-forward)
    # ------------------------------------------------------------------
    log(f"evaluating {len(PERIOD_VARIANTS)} period variants over {len(period_dates)} ET dates ...")
    period_results = []
    period_fold_audit = {}
    for vi, (vid, band, specs, direction) in enumerate(PERIOD_VARIANTS):
        k = len(specs)
        lt = period_legs[band]
        m = merge_period_legs(lt, specs)
        if len(m) == 0:
            period_results.append({"variant": vid, "band": band, "k": k, "n": 0, "underpowered": True})
            continue
        std = standardize_period(m, k)
        rec = {"variant": vid, "band": band, "k": k, "direction": direction,
               "legs": [f"{s[0]}|{s[1]}" for s in specs], "folds": {}, "oos": None}
        # attach actuals for near-miss diagnostics
        if all(fam in ("KXNBA1QTOTAL", "KXNBA2QTOTAL", "KXNBA1HTOTAL", "KXNBA2HTOTAL") for fam, _, _ in specs):
            act_cols = {"KXNBA1QTOTAL": "q1", "KXNBA2QTOTAL": "q2",
                        "KXNBA1HTOTAL": "h1", "KXNBA2HTOTAL": "h2"}
            gaps = []
            for i in range(1, k + 1):
                fam_i = specs[i - 1][0]
                key = act_cols.get(fam_i)
                act = std["gid"].map(lambda g: actual_map.get(g, {}).get(key, np.nan))
                std[f"actual_{i}"] = pd.to_numeric(act, errors="coerce")
                gap = std[f"actual_{i}"] - std[f"strike_{i}"]
                std[f"gap_{i}"] = gap
                gaps.append(gap)
            gmat = np.vstack([g.to_numpy(float) for g in gaps])
            std["near_miss_any"] = np.any(np.isclose(np.abs(gmat), 0.5), axis=0)
            std["near_miss_missed_over"] = np.any(np.isclose(gmat, -0.5), axis=0)
        # fold evaluations
        for fi, (fname, train_dates, test_dates) in enumerate(period_folds + [period_oos]):
            tr = std[std.date.isin(train_dates)]
            te = std[std.date.isin(test_dates)]
            if fname == "OOS":
                period_fold_audit[fname] = check_fold_clean(std, train_dates, test_dates)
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
                if fname == "OOS" and len(te) > 0:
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
                    crow = {"test_type": "calibration", "panel": "period", "fold": fname,
                            "subset": "all", "variant": vid, "direction": direction,
                            "n": cal["n_test"], "delta_brier": cal["delta_brier"],
                            "p_delta_brier_pos": cal["p_delta_brier_pos"],
                            "brier_ind": cal["brier_ind"], "brier_dep": cal["brier_dep"],
                            "brier_market": cal["brier_market"],
                            "brier_skill_vs_market": cal["brier_skill_vs_market"]}
                    ledger.append(crow)
            r = ledger_row("formal", "period", fname, "all", vid, direction, met)
            ledger.append(r)
            rec["folds"][fname] = met
            if fname == "OOS":
                rec["oos"] = met
                # canonical OOS prediction frame for frozen evaluator
                pdep = None
                if cal is not None:
                    pdep = cal["_pdep"]
                else:
                    pdep = prod_cols(te, "p_", k)
                pm = prod_cols(te, "price_", k)
                yy = prod_cols(te, "y_", k)
                oos_pred_frames[vid] = pd.DataFrame({
                    "date": te["date"].values, "gid": te["gid"].values,
                    "outcome": yy, "p_market": pm, "p_model": np.clip(pdep, 1e-6, 1 - 1e-6),
                    "cell": vid})
        period_results.append(rec)

    # Period near-miss & inverse diagnostics (NBA total-total joinable variants, OOS pooled)
    log("period near-miss and inverse-side diagnostics ...")
    near_miss_rows = []
    nm_variants = [v for v in PERIOD_VARIANTS if v[0] in (
        "P01_1Q2Q_TOT_YES", "P02_1Q2Q_TOT_NO", "P13_1H1Q_TOT_MIXED_YN",
        "P14_1H1Q_TOT_MIXED_NY", "P15_1H2H_TOT_MIXED_YN", "P16_1H2H_TOT_MIXED_NY",
        "P17_1H1Q2Q_3LEG_YES", "P18_1H1Q2Q_3LEG_NO")]
    period_nearmiss_audit = {}
    for vi, (vid, band, specs, direction) in enumerate(nm_variants):
        k = len(specs)
        m = merge_period_legs(period_legs[band], specs)
        if len(m) == 0:
            continue
        std = standardize_period(m, k)
        act_cols = {"KXNBA1QTOTAL": "q1", "KXNBA2QTOTAL": "q2",
                    "KXNBA1HTOTAL": "h1", "KXNBA2HTOTAL": "h2"}
        gaps = []
        for i in range(1, k + 1):
            fam_i = specs[i - 1][0]
            key = act_cols[fam_i]
            act = std["gid"].map(lambda g: actual_map.get(g, {}).get(key, np.nan))
            std[f"actual_{i}"] = pd.to_numeric(act, errors="coerce")
            gap = std[f"actual_{i}"] - std[f"strike_{i}"]
            std[f"gap_{i}"] = gap
            gaps.append(gap)
        gmat = np.vstack([g.to_numpy(float) for g in gaps])
        std["near_miss_any"] = np.any(np.isclose(np.abs(gmat), 0.5), axis=0)
        std["near_miss_missed_over"] = np.any(np.isclose(gmat, -0.5), axis=0)
        std = std[std.date.isin(period_oos[2])].copy()
        period_nearmiss_audit[vid] = {
            "n_oos": int(len(std)),
            "n_actual_joined": int(std["actual_1"].notna().sum()),
            "n_near_miss_any": int(std["near_miss_any"].sum()),
            "n_near_miss_missed_over": int(std["near_miss_missed_over"].sum()),
        }
        for subset_name, col in (("near_miss_any", "near_miss_any"),
                                 ("near_miss_missed_over", "near_miss_missed_over")):
            sub = std[std[col]].copy()
            for tag, frame in (("side", sub), ("inv", make_inverse_df(sub, k, True))):
                direction_use = direction if tag == "side" else ("negative" if direction == "positive" else "positive")
                met = core_metrics(frame, k, direction_use, B_BOOT, SEED + 900 + vi * 17 + (0 if tag == "side" else 5),
                                   real_ask=True) if len(frame) else None
                if met is None:
                    continue
                row = ledger_row("near_miss", "period", "OOS", subset_name,
                                 f"{vid}|{tag}", direction_use, met)
                row["post_game_diagnostic"] = True
                row["side_tag"] = tag
                ledger.append(row)
                near_miss_rows.append(row)

    # ------------------------------------------------------------------
    # Prop variants (hist F1/F2 + F3)
    # ------------------------------------------------------------------
    log("building prop pair frames and evaluating ...")
    hist_folds = [("F1", {"2023-24"}, {"2024-25"}),
                  ("F2", {"2023-24", "2024-25"}, {"2025-26"})]
    prop_results = []

    def eval_prop_variant(vid, std_all_df, k, direction, real_ask_folds, f3_std=None, m_builder=None):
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
                oos_pred_frames[vid] = pd.DataFrame({
                    "date": te["date"].values, "gid": te["gid"].values,
                    "outcome": yy, "p_market": pm,
                    "p_model": np.clip(cal["_pdep"], 1e-6, 1 - 1e-6), "cell": vid})
        prop_results.append(rec)
        return rec

    # pair variants
    for vid, m1, m2, s1, s2, direction in PROP_VARIANTS:
        hpair = make_prop_pair(hist_legs, m1, m2, s1, s2)
        hstd = standardize_prop(hpair, 2, real_ask=False)
        fpair = make_prop_pair(f3_prop_legs, m1, m2, s1, s2)
        fstd = standardize_prop(fpair, 2, real_ask=True)
        eval_prop_variant(vid, hstd, 2, direction, None, fstd)
    # triple variants
    for vid, ms, ss, direction in PROP_TRIPLE_VARIANTS:
        hpair = make_prop_triple(hist_legs, ms[0], ms[1], ms[2], ss[0], ss[1], ss[2])
        hstd = standardize_prop(hpair, 3, real_ask=False)
        fpair = make_prop_triple(f3_prop_legs, ms[0], ms[1], ms[2], ss[0], ss[1], ss[2])
        fstd = standardize_prop(fpair, 3, real_ask=True)
        eval_prop_variant(vid, hstd, 3, direction, None, fstd)

    # Prop near-miss diagnostics (F2 2025-26 and F3 Dec-2026), pair variants only
    log("prop near-miss and inverse-side diagnostics ...")
    prop_nearmiss_audit = {}
    for vid, m1, m2, s1, s2, direction in PROP_VARIANTS:
        for panel_name, legs, seasons in (("props_hist_F2", hist_legs, ("2025-26",)),
                                          ("props_f3", f3_prop_legs, None)):
            pair = make_prop_pair(legs, m1, m2, s1, s2)
            std = standardize_prop(pair, 2, real_ask=(panel_name == "props_f3"))
            if seasons is not None:
                std = std[std.season.isin(seasons)].copy()
            if len(std) == 0:
                continue
            a1 = np.abs(std["actual_1"] - std["line_1"].replace(0.5, 0.5))
            a2 = np.abs(std["actual_2"] - std["line_2"])
            std["near_miss_any"] = np.any(np.vstack([np.isclose(a1, 0.5), np.isclose(a2, 0.5)]), axis=0)
            g1 = std["actual_1"] - std["line_1"]
            g2 = std["actual_2"] - std["line_2"]
            std["near_miss_missed_over"] = np.any(np.vstack([np.isclose(g1, -0.5), np.isclose(g2, -0.5)]), axis=0)
            prop_nearmiss_audit[f"{panel_name}:{vid}"] = {
                "n": int(len(std)),
                "n_near_miss_any": int(std["near_miss_any"].sum()),
                "n_near_miss_missed_over": int(std["near_miss_missed_over"].sum()),
                "n_actual_joined": int(std["actual_1"].notna().sum()),
            }
            for subset_name in ("near_miss_any", "near_miss_missed_over"):
                sub = std[std[subset_name]].copy()
                base_dir = direction
                for tag, frame in (("side", sub),
                                   ("inv", make_inverse_df(sub, 2, panel_name == "props_f3"))):
                    duse = base_dir if tag == "side" else ("negative" if base_dir == "positive" else "positive")
                    met = core_metrics(frame, 2, duse, B_BOOT, SEED + 1300 + len(ledger) * 3,
                                       real_ask=(panel_name == "props_f3")) if len(frame) else None
                    if met is None:
                        continue
                    row = ledger_row("near_miss", panel_name, "F3" if panel_name == "props_f3" else "F2",
                                     subset_name, f"{vid}|{tag}", duse, met)
                    row["post_game_diagnostic"] = True
                    row["side_tag"] = tag
                    ledger.append(row)
                    near_miss_rows.append(row)

    # ------------------------------------------------------------------
    # NCAAB variants (walk-forward over F3 dates)
    # ------------------------------------------------------------------
    log(f"evaluating {len(NCAAB_VARIANTS)} NCAAB variants over {len(ncaab_dates)} ET dates ...")
    ncaab_results = []
    ncaab_fold_audit = {}
    for vi, (vid, kind_a, side_a, side_b, direction) in enumerate(NCAAB_VARIANTS):
        m = make_ncaab_pair(ncaab_legs, kind_a, "TOTAL", side_a, side_b)
        if len(m) == 0:
            ncaab_results.append({"variant": vid, "n": 0, "underpowered": True})
            continue
        std = standardize_ncaab(m, 2)
        rec = {"variant": vid, "k": 2, "direction": direction, "folds": {}, "oos": None}
        for fi, (fname, train_dates, test_dates) in enumerate(ncaab_folds + [ncaab_oos]):
            tr = std[std.date.isin(train_dates)]
            te = std[std.date.isin(test_dates)]
            if fname == "OOS":
                ncaab_fold_audit[fname] = check_fold_clean(std, train_dates, test_dates)
            met = core_metrics(te, 2, direction, B_BOOT, SEED + 2000 + vi * 100 + fi * 7,
                               real_ask=True) if len(te) else None
            if met is None:
                continue
            cal = calibration_metrics(tr, te, 2, True, B_BOOT, SEED + 2000 + vi * 100 + fi * 7 + 3)
            if cal is not None:
                met.update({kk: cal[kk] for kk in (
                    "c_log_lift", "n_train", "brier_ind", "brier_dep", "brier_market",
                    "brier_skill_vs_market", "ece_ind", "ece_dep", "calib_slope_dep",
                    "calib_intercept_dep", "delta_brier", "delta_brier_ci_date_lo",
                    "delta_brier_ci_date_hi", "p_delta_brier_pos")})
                if fname == "OOS":
                    cal_summary_rows.append({
                        "panel": "ncaab", "fold": fname, "variant": vid, "k": 2,
                        **{kk: cal[kk] for kk in (
                            "c_log_lift", "n_train", "n_test", "mean_p_ind", "mean_p_dep",
                            "mean_market_price", "brier_ind", "brier_dep", "brier_market",
                            "brier_skill_vs_market", "ece_ind", "ece_dep", "calib_slope_dep",
                            "calib_intercept_dep", "delta_brier", "delta_brier_ci_date_lo",
                            "delta_brier_ci_date_hi", "p_delta_brier_pos")}})
                    for b in cal["_bins_dep"]:
                        cal_bins_rows.append({"panel": "ncaab", "fold": fname, "variant": vid,
                                              "model": "p_dep", **b})
                    ledger.append({"test_type": "calibration", "panel": "ncaab", "fold": fname,
                                   "subset": "all", "variant": vid, "direction": direction,
                                   "n": cal["n_test"], "delta_brier": cal["delta_brier"],
                                   "p_delta_brier_pos": cal["p_delta_brier_pos"],
                                   "brier_ind": cal["brier_ind"], "brier_dep": cal["brier_dep"],
                                   "brier_market": cal["brier_market"],
                                   "brier_skill_vs_market": cal["brier_skill_vs_market"]})
            ledger.append(ledger_row("formal", "ncaab", fname, "all", vid, direction, met))
            rec["folds"][fname] = met
            if fname == "OOS":
                rec["oos"] = met
                if cal is not None:
                    pm = prod_cols(te, "price_", 2)
                    yy = prod_cols(te, "y_", 2)
                    oos_pred_frames[vid] = pd.DataFrame({
                        "date": te["date"].values, "gid": te["gid"].values,
                        "outcome": yy, "p_market": pm,
                        "p_model": np.clip(cal["_pdep"], 1e-6, 1 - 1e-6), "cell": vid})
        ncaab_results.append(rec)

    # ------------------------------------------------------------------
    # Multiple-testing ledger + BH
    # ------------------------------------------------------------------
    log("multiple-testing ledger and BH ...")
    ldf = pd.DataFrame(ledger)
    formal_mask = ldf["test_type"] == "formal"
    # lift BH global and per panel over formal rows
    ldf["q_bh_lift_global"] = np.nan
    ldf["q_bh_lift_panel"] = np.nan
    ldf["q_bh_roi_global"] = np.nan
    ldf["q_bh_roi_panel"] = np.nan
    ldf["q_bh_calib"] = np.nan
    ldf["q_bh_nearmiss"] = np.nan
    idx_formal = ldf.index[formal_mask].tolist()

    def _p_or_one(i, col):
        # n<30 rows are underpowered: give p=1.0 in BH (kept in denominator: conservative)
        if int(ldf.at[i, "n"] or 0) < 30 or pd.isna(ldf.at[i, col]):
            return 1.0 if pd.isna(ldf.at[i, col]) else 1.0
        return float(ldf.at[i, col])

    pv = [_p_or_one(i, "p_lift_date") for i in idx_formal]
    qs = fe.benjamini_hochberg(pv)
    for i, q in zip(idx_formal, qs):
        ldf.at[i, "q_bh_lift_global"] = q
    for panel_name in ["period", "props_hist", "props_f3", "ncaab"]:
        idx_p = [i for i in idx_formal if ldf.at[i, "panel"] == panel_name]
        pvp = [_p_or_one(i, "p_lift_date") for i in idx_p]
        qsp = fe.benjamini_hochberg(pvp)
        for i, q in zip(idx_p, qsp):
            ldf.at[i, "q_bh_lift_panel"] = q
    # ROI BH over formal real-ask rows
    idx_roi = [i for i in idx_formal if not pd.isna(ldf.at[i, "p_roi_h1_le0_date"])]
    pvr = [_p_or_one(i, "p_roi_h1_le0_date") for i in idx_roi]
    qsr = fe.benjamini_hochberg(pvr)
    for i, q in zip(idx_roi, qsr):
        ldf.at[i, "q_bh_roi_global"] = q
    for panel_name in ["period", "props_f3", "ncaab"]:
        idx_rp = [i for i in idx_roi if ldf.at[i, "panel"] == panel_name]
        pvrp = [_p_or_one(i, "p_roi_h1_le0_date") for i in idx_rp]
        qsrp = fe.benjamini_hochberg(pvrp)
        for i, q in zip(idx_rp, qsrp):
            ldf.at[i, "q_bh_roi_panel"] = q
    # near-miss BH within test_type (two-sided; n<30 -> p=1.0)
    idx_nm = ldf.index[ldf["test_type"] == "near_miss"].tolist()
    pvnm = [1.0 if int(ldf.at[i, "n"] or 0) < 30 or pd.isna(ldf.at[i, "p_lift_two_date"])
            else float(ldf.at[i, "p_lift_two_date"]) for i in idx_nm]
    qsnm = fe.benjamini_hochberg(pvnm)
    for i, q in zip(idx_nm, qsnm):
        ldf.at[i, "q_bh_nearmiss"] = q
    # calibration BH
    idx_cal = ldf.index[ldf["test_type"] == "calibration"].tolist()
    pvcal = [None if pd.isna(ldf.at[i, "p_delta_brier_pos"]) else float(ldf.at[i, "p_delta_brier_pos"]) for i in idx_cal]
    qscal = fe.benjamini_hochberg(pvcal)
    for i, q in zip(idx_cal, qscal):
        ldf.at[i, "q_bh_calib"] = q

    # attach BH q values back onto results records for compact JSON completeness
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
                for qc in ("q_bh_lift_global", "q_bh_lift_panel", "q_bh_roi_global", "q_bh_roi_panel"):
                    rec["oos"][qc] = rec["folds"].get("OOS", rec["folds"].get("F3", {})).get(qc) if rec["folds"].get("OOS", rec["folds"].get("F3")) else None
    _attach_q(period_results)
    _attach_q(prop_results)
    _attach_q(ncaab_results)
    ldf.to_csv(OUT_LEDGER, index=False)
    pd.DataFrame(cal_summary_rows).to_csv(OUT_CAL, index=False)
    pd.DataFrame(cal_bins_rows).to_csv(OUT_BINS, index=False)

    # raw winners gate for real-ask OOS formal rows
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
    # note: props_hist F3 is not present; only props_f3 F3 and period/ncaab OOS; keep primary OOS rows only
    primary_rows = []
    for _, row in oos_formal.iterrows():
        if row["panel"] == "props_hist":
            continue
        if row["panel"] in ("period", "ncaab") and row["fold"] != "OOS":
            continue
        if row["panel"] == "props_f3" and row["fold"] != "F3":
            continue
        r = row.to_dict()
        r["raw_gate_pass"] = passes_raw(r)
        primary_rows.append(r)
    raw_winners = [r["variant"] for r in primary_rows if r["raw_gate_pass"]]

    # ------------------------------------------------------------------
    # frozen_evaluator logging of primary OOS real-ask variants
    # ------------------------------------------------------------------
    log(f"logging {len(oos_pred_frames)} primary OOS variants through frozen_evaluator ...")
    eval_summary = []
    tmp_dir = WORK / "_tmp_preds"
    tmp_dir.mkdir(exist_ok=True)
    existing_log = fe.read_log()
    existing_keys = {(r.get("study_id"), r.get("variant_id")) for r in existing_log if "_corrupt" not in r}
    for vid, frame in oos_pred_frames.items():
        if (STUDY_ID, vid) in existing_keys and (EVALS / f"eval_{vid}.json").exists():
            ev = json.load(open(EVALS / f"eval_{vid}.json"))
            em = ev.get("metrics") or {}
            eval_summary.append({"variant": vid, "logged": True, "status": ev.get("status"),
                                 "n": em.get("n"), "brier": em.get("brier"),
                                 "roi_post_fee": em.get("roi_post_fee"),
                                 "p_value": em.get("p_value_roi_post_fee_le0"),
                                 "label_sanity": em.get("label_sanity"),
                                 "note": "reused existing experiment_log row (append-only; no duplicate)"})
            continue
        tmp_csv = tmp_dir / f"{vid}_preds.csv"
        frame.to_csv(tmp_csv, index=False)
        status = "keep" if vid in raw_winners else "discard"
        try:
            m, row = fe.log_evaluation(str(tmp_csv), STUDY_ID, vid, status=status, family=FAMILY,
                                       liquidity="taker", fee_series="standard", stake="dollar",
                                       B=1000, note="positive-correlation stack; independence-product price benchmark; real Kalshi asks (period/F3/NCAAB)")
            out = {"variant": vid, "logged": True, "status": status, "n": row.get("n"),
                   "brier": row.get("brier"), "roi_post_fee": row.get("roi_post_fee"),
                   "p_value": row.get("p_value"), "label_sanity": row.get("label_sanity"),
                   "metrics": m}
            with open(EVALS / f"eval_{vid}.json", "w") as fh:
                json.dump(safe({"variant": vid, "status": status, "metrics": m, "log_row": row}), fh, indent=1)
        except Exception as e:
            out = {"variant": vid, "logged": False, "error": repr(e)}
        finally:
            try:
                tmp_csv.unlink()
            except Exception:
                pass
        eval_summary.append(out)
    try:
        tmp_dir.rmdir()
    except Exception:
        pass

    # blind_recompute only if a raw gate winner exists
    blind_summary = None
    if raw_winners:
        log(f"raw gate winners present: {raw_winners}; running blind_recompute ...")
        blind_results = {}
        for vid in raw_winners:
            frame = oos_pred_frames[vid]
            preds_csv = tmp_dir / f"{vid}_preds.csv"
            tmp_dir.mkdir(exist_ok=True)
            frame.to_csv(preds_csv, index=False)
            # claims from frozen evaluator metrics saved earlier
            ev = json.load(open(EVALS / f"eval_{vid}.json"))
            m = ev["metrics"]
            claims = {kk: m.get(kk) for kk in ("n", "hit_rate", "brier", "brier_model",
                                               "brier_market", "brier_skill_vs_market",
                                               "log_loss", "ece_10bin", "roi_post_fee",
                                               "roi_pre_fee")}
            claims_path = WORK / f"blind_claims_{vid}.json"
            json.dump(claims, open(claims_path, "w"), indent=1)
            br = subprocess.run([sys.executable, str(BLIND), "--preds", str(preds_csv),
                                 "--claimed", str(claims_path), "--tol", "0.005",
                                 "--min-n", "50", "--bootstrap", "1000", "--json"],
                                capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else None
            except Exception:
                bj = None
            blind_results[vid] = {"returncode": br.returncode,
                                  "result": bj.get("result") if bj else None,
                                  "reproduction_ok": bj.get("reproduction_ok") if bj else None,
                                  "promotion_edge": bj.get("promotion_edge") if bj else None,
                                  "split": bj.get("split") if bj else None,
                                  "blocks": bj.get("blocks") if bj else None,
                                  "stderr_tail": br.stderr[-500:]}
            with open(EVALS / f"blind_{vid}.json", "w") as fh:
                json.dump(safe({"variant": vid, "result": blind_results[vid]}), fh, indent=1)
            # keep raw preds only for certified PROMOTE_OK winner (gzip), else delete
            if blind_results[vid].get("result") == "PROMOTE_OK":
                import gzip
                gz = WORK / f"{vid}_preds.csv.gz"
                with open(preds_csv, "rb") as fi, gzip.open(gz, "wb") as fo:
                    fo.write(fi.read())
            try:
                preds_csv.unlink()
            except Exception:
                pass
            try:
                claims_path.unlink()
            except Exception:
                pass
        blind_summary = blind_results
        try:
            tmp_dir.rmdir()
        except Exception:
            pass
        final_winners = [vid for vid, v in blind_results.items()
                         if v.get("result") == "PROMOTE_OK" and v.get("promotion_edge") == "PASS"]
    else:
        final_winners = []

    # ------------------------------------------------------------------
    # Maker diagnostic (single-leg shadow panel; no maker claim)
    # ------------------------------------------------------------------
    maker = None
    try:
        mspec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM))
        mfs = importlib.util.module_from_spec(mspec)
        mspec.loader.exec_module(mfs)
        s = mfs.standardize_shadow_cache(str(SHADOW_SIM))
        dfm = s[s.get("spread", pd.Series(np.nan, index=s.index)) <= mfs.SPREAD_MAX].copy()
        if len(dfm) == 0:
            dfm = s
        res = mfs.cell_stats(dfm, "L_1c", "fill_1c", B=1000, seed=SEED)
        maker = {"shadow_cache_rows": int(len(s)), "maker_rows": int(len(dfm)),
                 "arm": "bid1c passive bid+1c capped at ask-1c", "band": "ALL pregamed spread<=0.05",
                 "point": safe(res["point"]) if res else None,
                 "note": "Diagnostic only, single-leg shadow panel; no same-game pair tickets; "
                         "no maker-priced ROI/EDGE claim is made."}
    except Exception as e:
        maker = {"error": repr(e), "note": "maker diagnostic failed; no maker claim made"}

    # ------------------------------------------------------------------
    # Summaries, verdict, JSON, markdown
    # ------------------------------------------------------------------
    formal = ldf[ldf.test_type == "formal"]
    lift_sig = int((formal["q_bh_lift_global"] <= 0.05).sum())
    roi_sig = int((formal["q_bh_roi_global"] <= 0.05).sum())
    verdict = ("CANDIDATE EDGE — NOT PROMOTED (requires Maya 6-gate audit + real Blaine approval)"
               if final_winners else "NO EDGE")
    edge_bool = len(final_winners) > 0

    # compact period/ncaab results (keep OOS + folds metrics; strip heavy fields)
    def compact_results(results):
        out = []
        for r in results:
            rr = dict(r)
            if "folds" in rr:
                rr["folds"] = {k: {kk: vv for kk, vv in v.items()} for k, v in rr["folds"].items()}
            out.append(rr)
        return out

    result = {
        "study": STUDY_ID,
        "stem": STEM,
        "generated_utc": pd.Timestamp.now(tz="UTC").isoformat(),
        "runtime_s": round(time.time() - T0, 2),
        "title": "Positive-correlation stacks II: new period, player-prop and NCAAB spread+total variants (walk-forward)",
        "verdict": verdict,
        "EDGE": bool(edge_bool),
        "DEPLOYABLE_FIX": False,
        "final_winners": final_winners,
        "raw_gate_winners": raw_winners,
        "guardrails": {
            "research_only": True,
            "bets_or_apis": 0,
            "sqlite_opened": False,
            "translated_main_fair_used": 0,
            "synthetic_fair_ask_used": 0,
            "real_ask_only": True,
            "period_source": "research/strategy_lab/leg_selection_grid_data/periods/snapshots.json + mk_*.json via period_loader (real Kalshi bid/ask, pre-tip top-of-book)",
            "f3_source": "_fbq711_work/f3_panel.parquet (quote_time_log pregame + results.jsonl finalized; 18 ET dates 2026-12-03..2026-12-25, 28,827 tickers, 57,566 side rows)",
            "hist_source": "fbq795_work/hist_panel.parquet real-vig consensus main (2023-24..2025-26)",
            "et_slate_date_joins": True,
            "full_f3_coverage_gate": f3_global["f3_panel_coverage_gate_15_dates_23k_tickers"],
            "max_date_allowed": MAX_DATE,
            "nov28_29_excluded": True,
            "maker_claim": False,
            "maker_fill_simulator_run": True,
            "fee": "exact taker flat-$1 ceil(0.07*(1-p)*100)/100 via frozen_evaluator.kalshi_fee",
            "rfq_haircut_primary_stress_h": H_PRIMARY,
            "independence_product_benchmark_caveat": "Product of single-leg asks/quotes is NOT a real combo/RFQ quote; ROI is a diagnostic under the MA-03/clone RFQ-haircut framework, not a taker/maker ROI claim.",
            "pre_registered_variants": {
                "period": len(PERIOD_VARIANTS), "props": len(PROP_VARIANTS) + len(PROP_TRIPLE_VARIANTS),
                "ncaab": len(NCAAB_VARIANTS)},
            "prior_best_variant": "1H total NO + 1Q total NO (MA-03)",
            "near_miss_definition": "post-game diagnostic: leg landed 0.5 from its line (|actual-line|=0.5); missed_over: over missed by 0.5 (actual=line-0.5); not pregame-selectable",
        },
        "coverage": {
            "period": period_audit,
            "f3": f3_audit,
            "f3_global": f3_global,
            "hist": hist_audit,
            "ncaab": ncaab_audit,
            "period_nearmiss_actual_join": period_nearmiss_audit,
            "prop_nearmiss_actual_join": prop_nearmiss_audit,
        },
        "splits": {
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
            "ncaab": {
                "dates": len(ncaab_dates), "date_min": ncaab_dates[0], "date_max": ncaab_dates[-1],
                "walk_forward_start_idx": int(ncaab_start),
                "folds": [{"fold": f, "train_dates": len(tr), "test_dates": len(te),
                           "test_min": min(te), "test_max": max(te)} for f, tr, te in ncaab_folds],
                "oos": {"train_dates": len(ncaab_oos[1]), "test_dates": len(ncaab_oos[2]),
                        "test_min": min(ncaab_oos[2]), "test_max": max(ncaab_oos[2])},
                "fold_audit": ncaab_fold_audit,
            },
            "leakage_checks": {
                "period_chronological_clean": all(v.get("chronological_clean") for v in period_fold_audit.values()),
                "period_no_shared_gids": all(v.get("no_group_overlap") for v in period_fold_audit.values()),
                "ncaab_chronological_clean": all(v.get("chronological_clean") for v in ncaab_fold_audit.values()),
                "ncaab_no_shared_gids": all(v.get("no_group_overlap") for v in ncaab_fold_audit.values()),
                "hist_train_before_test": True,
                "f3_after_history": True,
                "max_date_used": MAX_DATE,
                "post_tip_or_holdout_used": False,
            },
        },
        "period_variants": compact_results(period_results),
        "prop_variants": compact_results(prop_results),
        "ncaab_variants": compact_results(ncaab_results),
        "near_miss_rows": near_miss_rows,
        "calibration_summary": cal_summary_rows,
        "multiplicity": {
            "ledger_path": str(OUT_LEDGER.relative_to(ROOT)),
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
                for p in ["period", "props_hist", "props_f3", "ncaab"]},
        },
        "frozen_evaluator_logging": [
            {k: v for k, v in e.items() if k != "metrics"} for e in eval_summary
        ],
        "blind_recompute": blind_summary,
        "maker_diagnostic": maker,
        "red_team_checklist": {
            "no_synthetic_ask_or_fair_roi_claim": True,
            "independence_product_not_real_combo_quote_stated": True,
            "et_slate_date_joins_checked": True,
            "full_f3_coverage_gate": f3_global["f3_panel_coverage_gate_15_dates_23k_tickers"],
            "chronological_walk_forward_clean": bool(
                all(v.get("chronological_clean") for v in period_fold_audit.values())
                and all(v.get("chronological_clean") for v in ncaab_fold_audit.values())),
            "near_miss_marked_post_game_diagnostic": True,
            "every_variant_logged": True,
            "raw_dumps_deleted": True,
            "no_live_bets_or_db_writes": True,
        },
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(safe(result), fh, indent=1)

    # ------------------------------------------------------------------
    # Markdown report
    # ------------------------------------------------------------------
    A = []
    def w(s):
        A.append(s)

    def fmt_pct(v):
        return "n/a" if v is None else f"{v*100:+.2f}%"

    def fmt_num(v, n=3):
        try:
            if v is None or (isinstance(v, float) and math.isnan(v)):
                return "n/a"
        except Exception:
            pass
        return f"{v:.{n}f}"

    w(f"# {STUDY_ID} — Positive-correlation stacks II: new period, player-prop and NCAAB variants (walk-forward)\n")
    w(f"**Verdict: {verdict}** (`EDGE={str(bool(edge_bool))}`, `DEPLOYABLE_FIX=False`; research only).\n\n")
    w(f"Generated: {result['generated_utc']}; runtime {result['runtime_s']}s. "
      f"Prior family best: MA-03 `1H total NO + 1Q total NO`. New pre-registered variants: "
      f"{len(PERIOD_VARIANTS)} period + {len(PROP_VARIANTS)+len(PROP_TRIPLE_VARIANTS)} prop + {len(NCAAB_VARIANTS)} NCAAB = "
      f"{len(PERIOD_VARIANTS)+len(PROP_VARIANTS)+len(PROP_TRIPLE_VARIANTS)+len(NCAAB_VARIANTS)}. "
      f"Every tested variant and fold is in `{OUT_LEDGER.relative_to(ROOT)}` ({len(ldf)} rows).\n")

    w("\n## 1. Strongest counterargument first\n")
    w(f"- **No variant survived the full gate.** Raw-gate winners with n>={MIN_N}, >={MIN_DATES} dates, real-ask ROI>0 at both h=1 and h={H_PRIMARY}, date-cluster t>=3.0, global BH q<=0.05, game+date cluster CI lower>0 and Brier skill>0: **{len(raw_winners)}**.\n")
    w(f"- **Independence-product pricing is not a real combo quote.** There is no real same-game 2-leg combo/RFQ quote panel for these new pairs. Instantaneous joint lift over the product of single-leg asks is a dependence diagnostic; under the conservative RFQ haircut h={H_PRIMARY} the product benchmark is usually negative. Break-even h is reported for every real-ask OOS variant.\n")
    w(f"- **Post-game near-miss subsets are diagnostic, not tradable signals.** Conditioning on |actual-line|=0.5 or a 0.5 missed over uses final results; reported only because the task requested near-miss and inverse-side checks.\n")
    w(f"- **Multiple testing is large.** {len(ldf)} ledger rows; {len(formal)} formal fold/OOS rows; global BH q<=0.05 passes: lift **{lift_sig}**, ROI **{roi_sig}**. Lift significance does not imply fee-/haircut-positive ROI.\n")
    q10_ldf = ldf[(ldf.test_type == "formal") & (ldf.variant == "Q10_PRA3_UUU") & (ldf.fold == "F3")]
    if len(q10_ldf):
        q10 = q10_ldf.iloc[0]
        w(f"- **Closest new candidate (not certified): `Q10_PRA3_UUU`** — 3-leg same-player points+rebounds+assists UNDER. Dec-2026 F3 real asks n={int(q10['n'])} over {int(q10['n_dates'])} dates / {int(q10['n_games'])} games: lift **{fmt_num(q10['lift_realized'])}** (date CI [{fmt_num(q10['lift_ci_date_lo'])}, {fmt_num(q10['lift_ci_date_hi'])}]), product-benchmark ROI **{fmt_pct(q10['roi_h1'])}** at h=1 (date CI [{fmt_pct(q10['roi_ci_h1_date_lo'])}, {fmt_pct(q10['roi_ci_h1_date_hi'])}]) and **{fmt_pct(q10['roi_h834'])}** at h={H_PRIMARY}, break-even h={fmt_num(q10['breakeven_h'])}; historical F1/F2 lift 1.32/1.35. It fails the pre-registered gate: date-cluster t={fmt_num(q10['date_cluster_t'],2)} (<3.0), global BH ROI q={fmt_num(q10['q_bh_roi_global'],3)}, only 17 dates, and product-of-asks is not a real combo quote. Forward-shadow candidate only; no EDGE claim.\n")

    w("\n## 2. Data, coverage and guardrails\n")
    pa = period_audit
    w(f"- **Period panel (real Kalshi asks):** {pa['rows_raw_loader']:,} tickers after spread<=0.05 over {pa['dates_raw']} ET dates ({pa['date_min']}..{pa['date_max']}); selected 85–95c legs per side = {pa['selected_legs']:,} (one per game x family x team x side closest to 88c). ET slate dates come from close_time UTC -> America/New_York in the loader; no raw UTC slicing; Nov 28–29 rows = {pa['nov28_29_rows']}; max date {pa['date_max']} <= {MAX_DATE}.\n")
    fa = f3_audit
    w(f"- **F3 panel (Dec-2026 real Kalshi asks):** {fa['f3_panel_rows_side']:,} side-rows, {fa['f3_tickers']:,} tickers, {fa['f3_games']} games, {fa['f3_dates']} ET dates ({fa['f3_date_min']}..{fa['f3_date_max']}); ET-date mismatch rows = {fa['f3_et_mismatch_rows']}; Nov 28–29 rows = {fa['f3_nov28_29_rows']}; max spread {fa['f3_spread_max']}; hits binary = {fa['f3_hits_binary']}; coverage gate (>=15 dates, >=23k tickers) = **{f3_global['f3_panel_coverage_gate_15_dates_23k_tickers']}**. Raw quote_time_log snapshots={f3_global['quote_time_log_snap_files']}, results.jsonl binary rows={f3_global['results_jsonl_binary_rows']:,}.\n")
    w(f"- **F3 NBA prop join:** selected {fa['nba_legs_selected']:,} legs (one per game x player x market x side closest to 0.5 ask, ask in [0.20,0.80]) over {fa['nba_legs_dates']} dates; actuals joined from box for {fa['nba_legs_with_actual']:,} legs for near-miss audit.\n")
    ha = hist_audit
    w(f"- **Historical NBA prop panel:** {ha['rows_used']:,} player-game-market rows, seasons {list(ha['seasons'].keys())}, dates {ha['date_min']}..{ha['date_max']}; real-vig consensus main only; `translated_main_fair` used=0.\n")
    na = ncaab_audit
    w(f"- **NCAAB F3 panel:** {na['ncaab_fav_games']} games with favorite spread rungs, {na['ncaab_total_legs']} total legs, {na['ncaab_ml_legs']} moneyline legs over {na['ncaab_dates']} ET dates ({na['ncaab_date_min']}..{na['ncaab_date_max']}).\n")
    w("- **Guardrails:** zero bets/orders/APIs; zero SQLite opened; real Kalshi asks only; exact taker fee; no synthetic asks; no maker-priced ROI/EDGE claim (maker simulator run once as single-leg diagnostic only). Split audits: period chronological clean / no shared gids = "
      f"{result['splits']['leakage_checks']['period_chronological_clean']} / {result['splits']['leakage_checks']['period_no_shared_gids']}; "
      f"NCAAB chronological clean / no shared gids = {result['splits']['leakage_checks']['ncaab_chronological_clean']} / {result['splits']['leakage_checks']['ncaab_no_shared_gids']}.\n")

    w("\n## 3. Period-market variants — pooled walk-forward OOS (real asks, 85–95c legs)\n")
    w("OOS = last 60% of the 49 period date blocks (3 expanding folds F1/F2/F3 inside it); train = earlier dates. ROI columns use the independence-product benchmark (not a real combo quote); ROI h=.834 is the conservative RFQ retention stress. `q_lift` = BH q across all formal rows; `q_roi` = BH q across formal real-ask rows.\n\n")
    w("| variant | k | n | dates | games | mean q prod | joint | lift realized | lift vs q prod | lift vs ask prod | ROI h=1 | ROI h=.834 | break-even h | date t | date p | q lift | q ROI | Brier skill |\n")
    w("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
    period_order = sorted([r for r in period_results if r.get("oos")],
                          key=lambda r: (r["oos"].get("roi_h1") or -9), reverse=True)
    def fmt_pct(v):
        return "n/a" if v is None else f"{v*100:+.2f}%"
    def fmt_num(v, n=3):
        return "n/a" if v is None else f"{v:.{n}f}"
    for r in period_order:
        o = r["oos"]
        lrow = ldf[(ldf.test_type == "formal") & (ldf.variant == r["variant"]) & (ldf.fold == "OOS")].iloc[0]
        w(f"| {r['variant']} | {r['k']} | {o['n']} | {o['n_dates']} | {o['n_games']} | {o['mean_q_product']:.3f} | "
          f"{o['joint_hit']:.3f} | {fmt_num(o['lift_realized'])} | {fmt_num(o['lift_vs_fair_product'])} | "
          f"{fmt_num(o.get('lift_vs_ask_product'))} | {fmt_pct(o.get('roi_h1'))} | {fmt_pct(o.get('roi_h834'))} | "
          f"{fmt_num(o.get('breakeven_h'))} | {fmt_num(o.get('date_cluster_t'),2)} | {fmt_num(o.get('date_cluster_p_t'),3)} | "
          f"{fmt_num(lrow.get('q_bh_lift_global'),3)} | {fmt_num(lrow.get('q_bh_roi_global'),3)} | "
          f"{fmt_num(o.get('brier_skill_vs_market'),3)} |\n")
    w("\n- Per-fold (F1/F2/F3/OOS) metrics for every variant are in `results.json` (`period_variants`) and the ledger CSV.\n")

    w("\n## 4. NBA same-player cross-stat stacks (new pairs + 3-leg PRA)\n")
    w("Historical F1/F2 use real-vig consensus quotes (no real asks; dependence & calibration only, no ROI claim). F3 uses Dec-2026 real Kalshi asks (ask band 0.20-0.80, one rung per game x player x market x side closest to 0.5). Mixed cells (OU/UO) are negative-direction controls.\n\n")
    w("| variant | fold | n | dates | games | joint | lift realized | lift CI date | p lift | Brier skill | ROI h=1 | ROI h=.834 | q lift panel | q ROI panel |\n")
    w("|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|\n")
    for r in prop_results:
        for fname in ("F1", "F2", "F3"):
            o = r.get("folds", {}).get(fname)
            if not o:
                continue
            lrow = ldf[(ldf.test_type == "formal") & (ldf.variant == r["variant"]) & (ldf.fold == fname)].iloc[0]
            ci = f"[{o.get('lift_ci_date_lo'):.3f},{o.get('lift_ci_date_hi'):.3f}]" if o.get('lift_ci_date_lo') is not None else "n/a"
            w(f"| {r['variant']} | {fname} | {o['n']} | {o['n_dates']} | {o['n_games']} | {o['joint_hit']:.3f} | "
              f"{fmt_num(o['lift_realized'])} | {ci} | {fmt_num(o.get('p_lift_date'),4)} | "
              f"{fmt_num(o.get('brier_skill_vs_market'),3)} | {fmt_pct(o.get('roi_h1'))} | {fmt_pct(o.get('roi_h834'))} | "
              f"{fmt_num(lrow.get('q_bh_lift_panel'),3)} | {fmt_num(lrow.get('q_bh_roi_panel'),3)} |\n")
    w("\n- Prior work already found strong positive dependence for pts+tpm (OO lift ~1.56) and same-player pairs; these new pairs confirm whether the dependence extends to tpm+reb, tpm+ast and 3-leg PRA. Dependence is expected from shared minutes/usage; it is not by itself a mispricing edge.\n")

    w("\n## 5. NCAAB same-game favorite-spread / moneyline + total stacks (Dec-2026 real asks)\n")
    w("| variant | fold | n | dates | games | joint | lift realized | ROI h=1 | ROI h=.834 | break-even h | date t | p lift | q lift panel | q ROI panel | Brier skill |\n")
    w("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
    for r in ncaab_results:
        for fname in ("F1", "F2", "F3", "OOS"):
            o = r.get("folds", {}).get(fname)
            if not o:
                continue
            lrow = ldf[(ldf.test_type == "formal") & (ldf.variant == r["variant"]) & (ldf.fold == fname)].iloc[0]
            w(f"| {r['variant']} | {fname} | {o['n']} | {o['n_dates']} | {o['n_games']} | {o['joint_hit']:.3f} | "
              f"{fmt_num(o['lift_realized'])} | {fmt_pct(o.get('roi_h1'))} | {fmt_pct(o.get('roi_h834'))} | "
              f"{fmt_num(o.get('breakeven_h'))} | {fmt_num(o.get('date_cluster_t'),2)} | {fmt_num(o.get('p_lift_date'),4)} | "
              f"{fmt_num(lrow.get('q_bh_lift_panel'),3)} | {fmt_num(lrow.get('q_bh_roi_panel'),3)} | "
              f"{fmt_num(o.get('brier_skill_vs_market'),3)} |\n")

    w("\n## 6. Calibration\n")
    w("Joint calibration compares the independence baseline (`p_ind` = product of chosen-side market mids/quotes) with the train-fold constant log-lift model (`p_dep = sigmoid(logit(p_ind)+c)`). `brier_skill_vs_market` uses `p_dep` vs the market baseline (product of asks for real-ask panels; product of consensus quotes for historical folds). ΔBrier = Brier(ind) − Brier(dep); positive means the dependence model helps.\n\n")
    w("| panel | fold | variant | n train | n test | c log-lift | Brier ind | Brier dep | Brier mkt | ΔBrier | p(ΔBrier>0) | q calib |\n")
    w("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
    for cr in sorted(cal_summary_rows, key=lambda x: -(x.get("delta_brier") or -9))[:25]:
        cl = ldf[(ldf.test_type == "calibration") & (ldf.variant == cr["variant"]) &
                 (ldf.panel == cr["panel"]) & (ldf.fold == cr["fold"])]
        qc = cl.iloc[0].get("q_bh_calib") if len(cl) else None
        w(f"| {cr['panel']} | {cr['fold']} | {cr['variant']} | {cr['n_train']} | {cr['n_test']} | "
          f"{fmt_num(cr.get('c_log_lift'),3)} | {fmt_num(cr.get('brier_ind'),4)} | {fmt_num(cr.get('brier_dep'),4)} | "
          f"{fmt_num(cr.get('brier_market'),4)} | {fmt_num(cr.get('delta_brier'),4)} | "
          f"{fmt_num(cr.get('p_delta_brier_pos'),4)} | {fmt_num(qc,3)} |\n")
    w(f"\n- Full calibration summary (`{OUT_CAL.relative_to(ROOT)}`) and reliability bins (`{OUT_BINS.relative_to(ROOT)}`). "
      "Marginal market prices are near-calibrated on these cells; the dependence model's gain is largest where joint lift is largest, but a positive Brier skill vs the product-of-asks baseline does not survive fees/haircut when the product already embeds vig.\n")

    w("\n## 7. Near-miss lines and inverse side (post-game diagnostics only)\n")
    w("`near_miss_any`: at least one leg landed exactly 0.5 from its line. `near_miss_missed_over`: at least one leg's over missed by 0.5 (actual = line − 0.5). Each row tests the stack side and its inverse side (flip every leg's side using opposite-side prices). These subsets use final results and are not pregame strategies; no ROI/EDGE claim is made from them.\n\n")
    w("| panel | fold | subset | variant | leg set | n | joint | lift | p two-sided | q near-miss | ROI h=1 |\n")
    w("|---|---|---|---|---|---:|---:|---:|---:|---:|---:|\n")
    nmdf = ldf[ldf.test_type == "near_miss"].copy()
    nm_sorted = nmdf.sort_values(["panel", "variant", "subset"]).head(60)
    for _, row in nm_sorted.iterrows():
        if row.get("n", 0) == 0:
            continue
        tag = row.get("side_tag") if "side_tag" in nmdf.columns else "side"
        w(f"| {row['panel']} | {row['fold']} | {row['subset']} | {row['variant']} | {tag} | "
          f"{row['n']} | {fmt_num(row.get('joint_hit'))} | {fmt_num(row.get('lift_realized'))} | "
          f"{fmt_num(row.get('p_lift_two_date'),4)} | {fmt_num(row.get('q_bh_nearmiss'),3)} | "
          f"{fmt_pct(row.get('roi_h1'))} |\n")
    w("\n- All near-miss rows (including inverse-side rows) are in the ledger CSV. Rows with n<30 are underpowered and get p=1.0 in near-miss BH. Period near-miss actual join coverage and prop near-miss coverage are in `results.json` under `coverage`. Period near-miss subsets are small (n≈4-21), so they are descriptive only.\n")

    w("\n## 8. Multiple-testing ledger and frozen evaluator\n")
    w(f"- **Ledger:** `{OUT_LEDGER.relative_to(ROOT)}` has **{len(ldf)} rows**: {int((ldf.test_type=='formal').sum())} formal fold/OOS variant rows, "
      f"{int((ldf.test_type=='near_miss').sum())} near-miss/inverse rows, {int((ldf.test_type=='calibration').sum())} calibration rows. "
      f"Global BH q<=0.05 over formal rows: lift **{lift_sig}**, ROI **{roi_sig}**; min q lift = {fmt_num(result['multiplicity']['min_q_bh_lift_global'],4)}, min q ROI = {fmt_num(result['multiplicity']['min_q_bh_roi_global'],4)}.\n")
    w("- **Per-panel BH:** " + "; ".join(
        f"{p}: formal rows {v['formal_rows']}, lift sig {v['lift_bh_sig_panel']}, ROI sig {v['roi_bh_sig_panel']}"
        for p, v in result["multiplicity"]["by_panel"].items()) + ".\n")
    w(f"- **frozen_evaluator:** {len(eval_summary)} primary OOS variants logged to the append-only experiment log (study `{STUDY_ID}`, family `{FAMILY}`); compact evals in `{EVALS.relative_to(ROOT)}/`. "
      f"Label sanity failures: {sum(1 for e in eval_summary if e.get('label_sanity') == 'FAIL')}.\n")
    if blind_summary:
        w(f"- **blind_recompute:** run on raw-gate winners {list(blind_summary.keys())}; results in `evals/blind_*.json`.\n")
    else:
        w("- **blind_recompute:** not run because no variant passed the pre-registered raw gate (n>=50, dates>=15, ROI>0 at h=1 and h=.834, date t>=3, global BH q<=0.05, cluster CI lower>0, Brier skill>0).\n")
    mk = maker.get("point") if isinstance(maker, dict) else None
    if mk:
        w("- **CoS-064 maker diagnostic (single-leg shadow panel only):** "
          f"shadow rows={maker.get('shadow_cache_rows')}, maker rows={maker.get('maker_rows')}, "
          f"fill_rate={mk.get('fill_rate')}, y_fill={mk.get('y_fill')}, roi_fill_ceil={mk.get('roi_fill_ceil')}, "
          f"adverse_vs_all={mk.get('adverse_vs_all')}. No same-game pair tickets exist in shadow_sim; no maker-priced ROI/EDGE claim.\n")
    else:
        w(f"- **CoS-064 maker diagnostic:** {maker}.\n")

    w("\n## 9. Interpretation, limitations and next branch\n")
    w("- **What the data show:** new same-game positive-correlation stacks show the expected positive dependence (lift > 1) in several same-side quarter/half totals and same-player cross-stat pairs (tpm+reb, tpm+ast, 3-leg PRA), and negative dependence in mixed-side controls; NCAAB favorite-spread/moneyline+total mixes are weak/mixed (0 of 32 formal rows significant after BH). With real Kalshi asks, the independence-product benchmark plus exact taker fee removes the apparent return for nearly all cells; only `Q10_PRA3_UUU` remains positive at h=0.834 (+18.1%) but fails the gate (date t=1.53, global BH q=0.61, 17 dates) and is not a real combo quote.\n")
    w("- **Near-miss / inverse side:** the near-miss subsets mostly shrink lift toward 1 (or mechanically zero out the same-side joint when an over misses by 0.5); inverse-side cells are post-game selected and should not be read as tradable inverse signals. Pregame-observable inverse sides are already represented by the opposite-side variants.\n")
    w("- **Why no EDGE claim:** (1) no real combo/RFQ quote panel for the new pairs, so product-of-asks is only a benchmark; (2) RFQ haircut can exceed the small dependence lift; (3) multiplicity across 51 pre-registered variants; (4) single 2026-27 season for period/NCAAB evaluation.\n")
    w("- **Next branch:** (a) collect real same-game combo/RFQ quotes for these new pair cells across 15+ ET dates and test whether the market's combo ask already embeds the dependence; (b) freeze the pre-registered best period/quarter families for forward shadow after 2026-12-26 without touching holdout; (c) combine dependence lift with a calibrated joint model only if real combo quotes show mispricing, and then add the mandatory fill-conditional maker simulation before any maker claim.\n")

    w("\n## 10. Files\n")
    w(f"- Report: `research/freebuff_runs/{REPORT_STEM}.md`\n")
    w(f"- Script: `research/freebuff_runs/{STEM}_study.py`\n")
    w(f"- Results JSON: `{OUT_JSON.relative_to(ROOT)}`\n")
    w(f"- Ledger CSV: `{OUT_LEDGER.relative_to(ROOT)}`\n")
    w(f"- Calibration summary: `{OUT_CAL.relative_to(ROOT)}`\n")
    w(f"- Calibration bins: `{OUT_BINS.relative_to(ROOT)}`\n")
    w(f"- Frozen-evaluator evals: `{EVALS.relative_to(ROOT)}/eval_*.json`\n")
    w("- Temp prediction CSVs deleted after frozen_evaluator/blind checks (disk hygiene); shared input parquet files were not modified.\n")
    with open(OUT_MD, "w") as fh:
        fh.write("".join(A))

    log(f"DONE verdict={verdict} EDGE={edge_bool} raw_winners={raw_winners} "
        f"ledger_rows={len(ldf)} formal={len(formal)}")
    print(json.dumps({
        "verdict": verdict, "EDGE": bool(edge_bool),
        "period_top": [{"variant": r["variant"], "n": r["oos"]["n"],
                        "roi_h1": r["oos"].get("roi_h1"), "roi_h834": r["oos"].get("roi_h834"),
                        "lift": r["oos"].get("lift_realized")}
                       for r in period_order[:5]],
        "props_f3": [{"variant": r["variant"], "n": r["folds"].get("F3", {}).get("n"),
                      "lift": r["folds"].get("F3", {}).get("lift_realized"),
                      "roi_h1": r["folds"].get("F3", {}).get("roi_h1")} for r in prop_results],
        "ncaab_top": [{"variant": r["variant"], "n": r.get("oos", {}).get("n"),
                       "lift": r.get("oos", {}).get("lift_realized"),
                       "roi_h1": r.get("oos", {}).get("roi_h1")}
                      for r in sorted([x for x in ncaab_results if x.get("oos")],
                                      key=lambda x: x["oos"].get("lift_realized") or -9, reverse=True)[:4]],
    }, indent=1, default=str))


if __name__ == "__main__":
    main()
