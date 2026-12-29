#!/usr/bin/env python3
"""GH-033: Cross-venue Kalshi-vs-Polymarket same-outcome spread and lead-lag
after fees (Tabularium books, walk-forward).

Research only. Read-only inputs (derived parquet/csv under AGENT37_INPUT_DIR).
No bets, no trading APIs, no SQLite writes, no maker ROI claims, no synthetic
translated_main_fair rows.

Two data arms:
  A. Local derived Polymarket trades (pm_trades.parquet, 25-26, Kalshi 1-min
     real bid/ask bars) matched on unified event_id + same outcome (binary
     complement mapping where needed).  Chronological walk-forward split on
     ET dates.
  B. Dec-2026 F3 Kalshi quote_time_log + settled results.jsonl coverage gate
     (>=15 ET dates, >=23k legs) and Kalshi-only fee-adjusted spread audit.
     Cross-venue Dec-2026 tape is absent locally (pm.db excluded by hard rule,
     Tabularium order-book API returns 401 without a key).

Public Tabularium answer CSVs are included as external descriptive benchmark.
"""
from __future__ import annotations

import json
import math
import os
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

IN = Path(os.environ.get("AGENT37_INPUT_DIR", "research/freebuff_runs/gh033_work/input"))
if not (IN / "cv_meta.parquet").exists() and (IN / "input" / "cv_meta.parquet").exists():
    IN = IN / "input"
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "research/freebuff_runs/gh033_work/out"))
OUT.mkdir(parents=True, exist_ok=True)

FEE_RATE = 0.07
B_BOOT = 1000
B_OLS = 1000
SEED = 20261228
RNG = np.random.default_rng(SEED)

BAD_MMDD = ("11-28", "11-29")


def taker_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-5, 1.0 - 1e-5)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -35.0, 35.0)))


def brier(y, p):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    return float(np.mean((y - p) ** 2))


def logloss(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-9, 1.0 - 1e-9)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def _ci(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def _p_vs(draws, target):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return None
    p_lo = (np.sum(d <= target) + 1.0) / (len(d) + 1.0)
    p_hi = (np.sum(d >= target) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(p_lo, p_hi)))


def cluster_boot_mean(vals, clusters, target=0.0, B=B_BOOT, seed=0):
    vals = np.asarray(vals, float)
    cl = np.asarray(clusters)
    mask = np.isfinite(vals)
    vals = vals[mask]
    cl = cl[mask]
    if len(vals) == 0:
        return {"n": 0, "mean": None, "ci": [None, None], "p": None}
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    C = len(uniq)
    if C < 2:
        return {"n": int(len(vals)), "n_clusters": int(C), "mean": float(vals.mean()),
                "ci": [None, None], "p": None}
    s = np.bincount(codes, weights=vals, minlength=C)
    n = np.bincount(codes, minlength=C).astype(float)
    point = float(s.sum() / n.sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    sb = s[idx].sum(1)
    nb = n[idx].sum(1)
    draws = sb / np.where(nb > 0, nb, np.nan)
    return {"n": int(len(vals)), "n_clusters": int(C), "mean": point,
            "ci": _ci(draws), "p": _p_vs(draws, target)}


def cluster_boot_diff(vals, group, clusters, B=B_BOOT, seed=0):
    vals = np.asarray(vals, float)
    grp = np.asarray(group, bool)
    cl = np.asarray(clusters)
    mask = np.isfinite(vals)
    vals, grp, cl = vals[mask], grp[mask], cl[mask]
    if len(vals) == 0 or grp.sum() == 0 or (~grp).sum() == 0:
        return {"n": int(len(vals)), "diff": None, "ci": [None, None], "p": None,
                "mean1": None, "mean0": None}
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    C = len(uniq)
    s1 = np.bincount(codes[grp], weights=vals[grp], minlength=C)
    n1 = np.bincount(codes[grp], minlength=C).astype(float)
    s0 = np.bincount(codes[~grp], weights=vals[~grp], minlength=C)
    n0 = np.bincount(codes[~grp], minlength=C).astype(float)
    m1 = float(s1.sum() / n1.sum())
    m0 = float(s0.sum() / n0.sum())
    point = m1 - m0
    if C < 2:
        return {"n": int(len(vals)), "n_clusters": int(C), "diff": point,
                "ci": [None, None], "p": None, "mean1": m1, "mean0": m0}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    b1 = s1[idx].sum(1) / np.where(n1[idx].sum(1) > 0, n1[idx].sum(1), np.nan)
    b0 = s0[idx].sum(1) / np.where(n0[idx].sum(1) > 0, n0[idx].sum(1), np.nan)
    draws = b1 - b0
    return {"n": int(len(vals)), "n_clusters": int(C), "diff": point,
            "ci": _ci(draws), "p": _p_vs(draws, 0.0), "mean1": m1, "mean0": m0}


def cluster_boot_ols(X, y, clusters, B=B_OLS, seed=0):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    cl = np.asarray(clusters)
    mask = np.isfinite(y) & np.isfinite(X).all(1)
    X, y, cl = X[mask], y[mask], cl[mask]
    if len(y) < X.shape[1] + 2:
        return {"n": int(len(y)), "beta": None, "ci": None, "p": None}
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    C = len(uniq)
    p = X.shape[1]
    XtX = np.zeros((C, p, p))
    Xty = np.zeros((C, p))
    for c in range(C):
        m = codes == c
        XtX[c] = X[m].T @ X[m]
        Xty[c] = X[m].T @ y[m]
    beta = np.linalg.solve(XtX.sum(0) + 1e-10 * np.eye(p), Xty.sum(0))
    if C < 2:
        return {"n": int(len(y)), "n_clusters": int(C), "beta": beta.tolist(),
                "ci": None, "p": None}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    BX = XtX[idx].sum(1) + 1e-10 * np.eye(p)
    By = Xty[idx].sum(1)
    draws = np.linalg.solve(BX, By[..., None])[..., 0]
    ci = [[float(np.percentile(draws[:, j], 2.5)), float(np.percentile(draws[:, j], 97.5))]
          for j in range(p)]
    pv = [_p_vs(draws[:, j], 0.0) for j in range(p)]
    return {"n": int(len(y)), "n_clusters": int(C), "beta": beta.tolist(),
            "ci": ci, "p": pv}


def fit_logit(X, y, lam=1e-4, iters=40):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    X1 = np.column_stack([np.ones(len(X)), X])
    p = X1.shape[1]
    beta = np.zeros(p)
    pen = np.eye(p) * lam
    pen[0, 0] = 0.0
    for _ in range(iters):
        z = sigmoid(X1 @ beta)
        w = np.clip(z * (1.0 - z), 1e-9, None)
        grad = X1.T @ (y - z) - pen @ beta
        H = (X1 * w[:, None]).T @ X1 + pen + 1e-9 * np.eye(p)
        step = np.linalg.solve(H, grad)
        beta = beta + step
        if np.max(np.abs(step)) < 1e-9:
            break
    return beta


def predict_logit(X, beta):
    X = np.asarray(X, float)
    X1 = np.column_stack([np.ones(len(X)), X])
    return sigmoid(X1 @ beta)


def bh_holm(pvals: dict):
    names = list(pvals)
    ps = np.array([np.nan if pvals[n] is None else pvals[n] for n in names], float)
    m = len(ps)
    out = {n: {"bh": None, "holm": None} for n in names}
    ok = np.isfinite(ps)
    if ok.sum() == 0:
        return out
    idx = np.where(ok)[0]
    order = idx[np.argsort(ps[idx])]
    m_ok = len(order)
    ranked = ps[order]
    bh = ranked * m_ok / np.arange(1, m_ok + 1)
    bh = np.minimum.accumulate(bh[::-1])[::-1]
    bh = np.clip(bh, 0, 1)
    holm = ranked * (m_ok - np.arange(m_ok))
    holm = np.maximum.accumulate(holm)
    holm = np.clip(holm, 0, 1)
    for j, k in enumerate(order):
        out[names[k]] = {"bh": float(bh[j]), "holm": float(holm[j])}
    return out


def norm_name(s):
    s = "".join(c for c in unicodedata.normalize("NFKD", str(s)) if not unicodedata.combining(c))
    return " ".join(s.lower().replace(".", " ").replace("&", " and ").split())


def band_of(p):
    if p < 0.2:
        return "00-20"
    if p < 0.4:
        return "20-40"
    if p < 0.6:
        return "40-60"
    if p < 0.8:
        return "60-80"
    return "80-100"


def phase_of(dt_min):
    # dt_min = minutes since scheduled commence (negative = pregame)
    if dt_min < 0:
        return "pregame"
    if dt_min < 60:
        return "0-60m"
    if dt_min < 120:
        return "60-120m"
    return "120m+"


# ---------------------------------------------------------------------------
# Cross-venue panel build
# ---------------------------------------------------------------------------
def build_cv_panel():
    meta = pd.read_parquet(IN / "cv_meta.parquet")
    km = pd.read_parquet(IN / "cv_kalshi_min.parquet")
    pm = pd.read_parquet(IN / "cv_pm_trades.parquet")
    meta = meta.drop_duplicates("event_id").set_index("event_id")

    km["event_id"] = km["event_id"].astype(str)
    pm["event_id"] = pm["event_id"].astype(str)
    km["ts"] = km["ts"].astype("int64")
    pm["ts"] = pm["ts"].astype("int64")

    rows = []
    map_rows = []
    agree_n = agree_ok = 0
    for eid, gmeta in meta.iterrows():
        k = km[km["event_id"] == eid].sort_values("ts")
        if k.empty:
            continue
        p = pm[pm["event_id"] == eid].sort_values("ts")
        if p.empty:
            continue
        k_outs = sorted(k["odds_outcome"].dropna().unique().tolist())
        if not k_outs:
            continue
        k_out = k_outs[0]
        k_out_n = norm_name(k_out)
        p_outs = sorted(p["outcome"].dropna().unique().tolist())
        same_outs = [x for x in p_outs if norm_name(x) == k_out_n]
        if same_outs:
            sel = p[p["outcome"].isin(same_outs)].copy()
            sel["pm_yes_price"] = sel["price"].astype(float)
            sel["pm_result"] = sel["result"].astype(float)
            # BUY same-side token = ask; SELL = bid
            sel["pm_ask_side"] = sel["taker_side"].astype(str).str.upper() == "BUY"
            mapping = "same"
        else:
            sel = p.copy()
            sel["pm_yes_price"] = 1.0 - sel["price"].astype(float)
            sel["pm_result"] = 1.0 - sel["result"].astype(float)
            # BUY opposite token = sell our token at our bid; SELL opposite = buy our token at our ask
            sel["pm_ask_side"] = sel["taker_side"].astype(str).str.upper() == "SELL"
            mapping = "complement"
        sel["pm_bid_side"] = ~sel["pm_ask_side"]
        rvals = k["result_yes"].dropna().unique()
        k_res = float(rvals[0]) if len(rvals) else np.nan
        pm_r = sel["pm_result"].iloc[0] if len(sel) else np.nan
        if np.isfinite(k_res) and np.isfinite(pm_r):
            agree_n += 1
            agree_ok += int(abs(k_res - pm_r) < 1e-9)
        map_rows.append({"event_id": eid, "league": gmeta["league"],
                         "et_date": gmeta["et_date_et"], "mapping": mapping,
                         "kalshi_outcome": k_out, "pm_outcomes": ",".join(p_outs),
                         "result": k_res if np.isfinite(k_res) else pm_r})

        k = k.groupby("ts", as_index=False).agg(
            bid=("bid", "last"), ask=("ask", "last"), mid=("mid", "last"),
            vol=("vol", "last"), result_yes=("result_yes", "last"))
        k_ts = k["ts"].to_numpy(np.int64)
        k_bid = k["bid"].to_numpy(float)
        k_ask = k["ask"].to_numpy(float)
        k_mid = k["mid"].to_numpy(float)
        k_vol = k["vol"].to_numpy(float)

        p_all_ts = sel["ts"].to_numpy(np.int64)
        p_all_px = sel["pm_yes_price"].to_numpy(float)
        p_all_sz = sel["size"].astype(float).to_numpy()
        ask_sel = sel[sel["pm_ask_side"]]
        bid_sel = sel[sel["pm_bid_side"]]
        p_ask_ts = ask_sel["ts"].to_numpy(np.int64)
        p_ask_px = ask_sel["pm_yes_price"].to_numpy(float)
        p_bid_ts = bid_sel["ts"].to_numpy(np.int64)
        p_bid_px = bid_sel["pm_yes_price"].to_numpy(float)

        comm = int(gmeta["commence_epoch"])
        t_lo = min(int(k_ts.min()), int(p_all_ts.min()), comm - 600)
        t_hi = max(int(k_ts.max()), int(p_all_ts.max()), comm + 600)
        grid = np.arange((t_lo // 60) * 60 + 60, (t_hi // 60) * 60 + 1, 60, dtype=np.int64)
        if len(grid) > 400:
            grid = grid[(grid >= comm - 600) & (grid <= comm + 4 * 3600)]
        if len(grid) == 0:
            continue

        ki = np.searchsorted(k_ts, grid, side="right") - 1
        k_age = np.where(ki >= 0, grid - k_ts[np.clip(ki, 0, len(k_ts) - 1)], 9999)
        k_ok = (ki >= 0) & (k_age <= 180)
        kk_idx = np.clip(ki, 0, len(k_ts) - 1)
        kb = np.where(k_ok, k_bid[kk_idx], np.nan)
        ka = np.where(k_ok, k_ask[kk_idx], np.nan)
        kme = np.where(k_ok, k_mid[kk_idx], np.nan)
        kv = np.where(k_ok, k_vol[kk_idx], np.nan)

        def last_series(ts_arr, px_arr, max_age=300):
            idx = np.searchsorted(ts_arr, grid, side="right") - 1
            age = np.where(idx >= 0, grid - ts_arr[np.clip(idx, 0, len(ts_arr) - 1)], 9999)
            ok = (idx >= 0) & (age <= max_age)
            val = np.where(ok, px_arr[np.clip(idx, 0, len(ts_arr) - 1)], np.nan) if len(ts_arr) else np.full(len(grid), np.nan)
            return val, np.where(ok, age, np.nan)

        pm_last, pm_last_age = last_series(p_all_ts, p_all_px, 300)
        pm_ask, pm_ask_age = last_series(p_ask_ts, p_ask_px, 300)
        pm_bid, pm_bid_age = last_series(p_bid_ts, p_bid_px, 300)
        pm_mid = np.where(np.isfinite(pm_ask) & np.isfinite(pm_bid), (pm_ask + pm_bid) / 2.0, pm_last)

        lo60 = np.searchsorted(p_all_ts, grid - 60, side="right")
        hi = np.searchsorted(p_all_ts, grid, side="right")
        lo300 = np.searchsorted(p_all_ts, grid - 300, side="right")
        n60 = hi - lo60
        n300 = hi - lo300
        has_trade60 = n60 > 0
        sz60 = np.array([p_all_sz[lo60[i]:hi[i]].sum() if hi[i] > lo60[i] else 0.0
                         for i in range(len(grid))])

        dt_min = (grid - comm) / 60.0
        for i in range(len(grid)):
            if not np.isfinite(kme[i]) and not np.isfinite(pm_mid[i]):
                continue
            rows.append({
                "event_id": eid, "league": gmeta["league"], "et_date": gmeta["et_date_et"],
                "t": int(grid[i]), "commence_epoch": comm,
                "minutes_from_tip": float(dt_min[i]),
                "phase": phase_of(float(dt_min[i])),
                "k_bid": float(kb[i]) if np.isfinite(kb[i]) else np.nan,
                "k_ask": float(ka[i]) if np.isfinite(ka[i]) else np.nan,
                "k_mid": float(kme[i]) if np.isfinite(kme[i]) else np.nan,
                "k_vol": float(kv[i]) if np.isfinite(kv[i]) else np.nan,
                "k_age_s": float(k_age[i]) if k_ok[i] else np.nan,
                "pm_last": float(pm_last[i]) if np.isfinite(pm_last[i]) else np.nan,
                "pm_last_age_s": float(pm_last_age[i]) if np.isfinite(pm_last_age[i]) else np.nan,
                "pm_ask": float(pm_ask[i]) if np.isfinite(pm_ask[i]) else np.nan,
                "pm_ask_age_s": float(pm_ask_age[i]) if np.isfinite(pm_ask_age[i]) else np.nan,
                "pm_bid": float(pm_bid[i]) if np.isfinite(pm_bid[i]) else np.nan,
                "pm_bid_age_s": float(pm_bid_age[i]) if np.isfinite(pm_bid_age[i]) else np.nan,
                "pm_price": float(pm_mid[i]) if np.isfinite(pm_mid[i]) else np.nan,
                "has_pm_trade60": bool(has_trade60[i]),
                "pm_ntrades_300": int(n300[i]),
                "pm_size60": float(sz60[i]),
                "result": float(k_res) if np.isfinite(k_res) else (float(pm_r) if np.isfinite(pm_r) else np.nan),
                "mapping": mapping,
            })
    panel = pd.DataFrame(rows)
    mapdf = pd.DataFrame(map_rows)
    panel["fee_k_ask"] = taker_fee(panel["k_ask"].fillna(np.nan))
    panel["k_ask_eff"] = panel["k_ask"] + panel["fee_k_ask"]
    no_ask = 1.0 - panel["k_bid"]
    panel["k_no_ask_eff"] = no_ask + taker_fee(no_ask)
    panel["k_bid_eff"] = panel["k_bid"] - taker_fee(panel["k_bid"])
    panel["xv_ask_gap"] = panel["k_ask_eff"] - panel["pm_ask"]
    panel["xv_ask_gap_raw"] = panel["k_ask"] - panel["pm_ask"]
    panel["xv_mid_gap"] = panel["k_mid"] - panel["pm_price"]
    panel["abs_xv_ask_gap"] = panel["xv_ask_gap"].abs()
    panel["abs_xv_mid_gap"] = panel["xv_mid_gap"].abs()
    panel["rt_cost"] = np.minimum(
        panel["k_ask_eff"] + (1.0 - panel["pm_bid"]),
        panel["pm_ask"] + panel["k_no_ask_eff"])
    panel["rt_edge"] = 1.0 - panel["rt_cost"]
    panel["price_band"] = panel["k_mid"].apply(lambda x: band_of(x) if np.isfinite(x) else None)
    panel["pm_stale"] = panel["pm_ask_age_s"] > 120.0
    panel["late_ingame"] = panel["minutes_from_tip"] >= 90.0
    panel["pregame"] = panel["minutes_from_tip"] < 0.0
    panel["cross_venue_mid"] = (panel["k_mid"] + panel["pm_price"]) / 2.0
    meta_out = {
        "events_meta": int(len(meta)), "events_with_both": int(mapdf["event_id"].nunique()),
        "mapping_counts": mapdf["mapping"].value_counts().to_dict() if len(mapdf) else {},
        "result_agreement_n": int(agree_n), "result_agreement_ok": int(agree_ok),
        "result_agreement_rate": float(agree_ok / agree_n) if agree_n else None,
        "event_dates": sorted(mapdf["et_date"].dropna().unique().tolist()) if len(mapdf) else [],
        "rows_with_pm_ask": int(panel["pm_ask"].notna().sum()),
        "rows_with_pm_bid": int(panel["pm_bid"].notna().sum()),
        "rows_with_pm_mid": int(panel["pm_price"].notna().sum()),
        "rows_with_rt_cost": int(panel["rt_cost"].notna().sum()),
    }
    return panel, mapdf, meta_out


# ---------------------------------------------------------------------------
# Cross-venue analyses
# ---------------------------------------------------------------------------
def spread_distribution(panel):
    # ask-vs-ask spread panel: Kalshi real ask (+fee) vs PM ask-side last trade
    both = panel.dropna(subset=["k_mid", "k_ask", "pm_ask", "pm_price", "abs_xv_ask_gap"]).copy()

    def summ(g):
        if len(g) == 0:
            return {"n": 0}
        rt = g["rt_cost"].dropna()
        return {
            "n_rows": int(len(g)),
            "events": int(g["event_id"].nunique()),
            "dates": int(g["et_date"].nunique()),
            "mean_abs_xv_ask_gap_pp": float(g["abs_xv_ask_gap"].mean() * 100),
            "median_abs_xv_ask_gap_pp": float(g["abs_xv_ask_gap"].median() * 100),
            "p90_abs_xv_ask_gap_pp": float(g["abs_xv_ask_gap"].quantile(0.9) * 100),
            "mean_xv_ask_gap_pp": float(g["xv_ask_gap"].mean() * 100),
            "median_xv_ask_gap_pp": float(g["xv_ask_gap"].median() * 100),
            "mean_abs_raw_gap_pp": float((g["xv_ask_gap_raw"].abs()).mean() * 100),
            "mean_abs_mid_gap_pp": float(g["abs_xv_mid_gap"].mean() * 100),
            "frac_pm_cheaper_ask": float((g["xv_ask_gap"] > 0).mean()),
            "frac_kalshi_cheaper_ask": float((g["xv_ask_gap"] < 0).mean()),
            "frac_within_1c": float((g["abs_xv_mid_gap"] <= 0.011).mean()),
            "frac_within_2c": float((g["abs_xv_mid_gap"] <= 0.021).mean()),
            "mean_k_fee_pp": float(g["fee_k_ask"].mean() * 100),
            "n_rt_rows": int(len(rt)),
            "mean_rt_cost": float(rt.mean()) if len(rt) else None,
            "mean_rt_edge_pp": float((1.0 - rt).mean() * 100) if len(rt) else None,
            "frac_rt_cost_lt_1": float((rt < 1.0).mean()) if len(rt) else None,
            "frac_rt_cost_le_099": float((rt <= 0.99).mean()) if len(rt) else None,
            "n_events_any_rt_lt_1": int(g.loc[g["rt_cost"] < 1.0, "event_id"].nunique()),
        }

    out = {
        "all": summ(both),
        "by_sport": {k: summ(v) for k, v in both.groupby("league")},
        "by_price_band": {str(k): summ(v) for k, v in both.groupby("price_band")},
        "by_phase": {str(k): summ(v) for k, v in both.groupby("phase")},
        "by_thin": {
            "thin_pm_stale": summ(both[both["pm_stale"]]),
            "fresh_pm": summ(both[~both["pm_stale"]]),
        },
        "cells_sport_x_band_x_phase": {},
    }
    for (sp, bd, ph), v in both.groupby(["league", "price_band", "phase"]):
        if len(v) >= 20:
            rt = v["rt_cost"].dropna()
            out["cells_sport_x_band_x_phase"][f"{sp}|{bd}|{ph}"] = {
                "n_rows": int(len(v)),
                "mean_abs_xv_ask_gap_pp": float(v["abs_xv_ask_gap"].mean() * 100),
                "median_abs_xv_ask_gap_pp": float(v["abs_xv_ask_gap"].median() * 100),
                "mean_rt_edge_pp": float((1.0 - rt).mean() * 100) if len(rt) else None,
                "frac_rt_cost_lt_1": float((rt < 1.0).mean()) if len(rt) else None,
            }
    return out, both


def lead_lag_analysis(panel, test_dates):
    both = panel.dropna(subset=["k_mid", "pm_price"]).copy()
    both = both.sort_values(["event_id", "t"]).reset_index(drop=True)
    g = both.groupby("event_id", sort=False)
    both["prev_t"] = g["t"].shift(1)
    both["dk"] = g["k_mid"].diff()
    both["dpm"] = g["pm_price"].diff()
    # require consecutive minute and previous row present
    contiguous = both["prev_t"].notna() & ((both["t"] - both["prev_t"]) == 60)
    both.loc[~contiguous, ["dk", "dpm"]] = np.nan
    both["dk_abs"] = both["dk"].abs()
    both["dpm_abs"] = both["dpm"].abs()

    # forward changes on contiguous minute grid
    for h in (1, 3, 5):
        both[f"dpm_fwd_{h}"] = g["pm_price"].shift(-h) - both["pm_price"]
        both[f"dk_fwd_{h}"] = g["k_mid"].shift(-h) - both["k_mid"]
        fut_t = g["t"].shift(-h)
        ok = fut_t.notna() & ((fut_t - both["t"]) == 60 * h)
        both.loc[~ok, [f"dpm_fwd_{h}", f"dk_fwd_{h}"]] = np.nan

    def hit_stats(df, move_col, fwd_col, thr=0.01, cluster="event_id"):
        sub = df[df[move_col].abs() >= thr].dropna(subset=[fwd_col]).copy()
        sub = sub[sub[fwd_col].abs() > 1e-9]
        if len(sub) == 0:
            return {"n": 0}
        move_sign = np.sign(sub[move_col].to_numpy())
        fwd_sign = np.sign(sub[fwd_col].to_numpy())
        hit = (move_sign == fwd_sign).astype(float)
        drift = sub[fwd_col].to_numpy() * move_sign
        res_hit = cluster_boot_mean(hit, sub[cluster], target=0.5, seed=11)
        res_drift = cluster_boot_mean(drift, sub[cluster], target=0.0, seed=12)
        return {
            "n_rows": int(len(sub)),
            "events": int(sub["event_id"].nunique()),
            "dates": int(sub["et_date"].nunique()),
            "hit_rate": res_hit["mean"], "hit_ci": res_hit["ci"], "hit_p": res_hit["p"],
            "mean_signed_drift_pp": float(drift.mean() * 100),
            "drift_ci_pp": [None if x is None else float(x * 100) for x in res_drift["ci"]],
            "drift_p": res_drift["p"],
        }

    out = {}
    # train/test split by ET date
    train_dates = sorted([d for d in both["et_date"].dropna().unique() if d not in set(test_dates)])
    for split_name, df in [("all", both), ("train", both[both["et_date"].isin(train_dates)]),
                           ("test", both[both["et_date"].isin(test_dates)])]:
        s = {}
        for h in (1, 3, 5):
            s[f"kalshi_leads_pm_h{h}"] = hit_stats(df, "dk", f"dpm_fwd_{h}")
            s[f"pm_leads_kalshi_h{h}"] = hit_stats(df, "dpm", f"dk_fwd_{h}")
        out[split_name] = s

    # contemporaneous and lagged correlations (on test + all)
    ccf = {}
    for split_name, df in [("all", both), ("test", both[both["et_date"].isin(test_dates)])]:
        c = {}
        for lag in range(-5, 6):
            if lag < 0:
                # corr(dk_t, dpm_{t+lag}) i.e. PM change after Kalshi change
                x = df.groupby("event_id", sort=False)["dpm"].shift(lag)
                y = df["dk"]
                label = f"kalshi_then_pm_lag{abs(lag)}"
            elif lag > 0:
                x = df.groupby("event_id", sort=False)["dk"].shift(lag)
                y = df["dpm"]
                label = f"pm_then_kalshi_lag{lag}"
            else:
                x = df["dk"]
                y = df["dpm"]
                label = "contemp"
            dd = pd.DataFrame({"x": x, "y": y}).dropna()
            if len(dd) > 10 and dd["x"].std() > 0 and dd["y"].std() > 0:
                c[label] = {"n": int(len(dd)), "corr": float(dd["x"].corr(dd["y"]))}
        ccf[split_name] = c
    out["ccf"] = ccf

    # Granger-style VAR(1) regressions on all and test
    granger = {}
    for split_name, df in [("all", both), ("train", both[both["et_date"].isin(train_dates)]),
                           ("test", both[both["et_date"].isin(test_dates)])]:
        d = df.copy()
        d["dk_l1"] = d.groupby("event_id", sort=False)["dk"].shift(1)
        d["dpm_l1"] = d.groupby("event_id", sort=False)["dpm"].shift(1)
        d["prev_t1"] = d.groupby("event_id", sort=False)["t"].shift(1)
        d["prev_t2"] = d.groupby("event_id", sort=False)["prev_t"].shift(1)
        # require both lag steps contiguous
        ok1 = d["prev_t"].notna() & ((d["t"] - d["prev_t"]) == 60)
        ok2 = d["prev_t1"].notna() & (d["prev_t"].notna()) & ((d["prev_t"] - d["prev_t2"]) == 60)
        d = d[ok1 & ok2].dropna(subset=["dk", "dpm", "dk_l1", "dpm_l1"])
        if len(d) < 20:
            granger[split_name] = {"n": int(len(d))}
            continue
        # PM next change on lagged Kalshi + lagged PM + intercept
        X_pm = np.column_stack([np.ones(len(d)), d["dk_l1"], d["dpm_l1"]])
        res_pm = cluster_boot_ols(X_pm, d["dpm"].to_numpy(), d["event_id"].to_numpy(), seed=21)
        X_k = np.column_stack([np.ones(len(d)), d["dpm_l1"], d["dk_l1"]])
        res_k = cluster_boot_ols(X_k, d["dk"].to_numpy(), d["event_id"].to_numpy(), seed=22)
        granger[split_name] = {
            "n": int(len(d)), "events": int(d["event_id"].nunique()),
            "pm_on_lag_kalshi": res_pm, "kalshi_on_lag_pm": res_k,
        }
    out["granger_var1"] = granger

    # Placebo: circular time-shift of PM changes within event (100 reps)
    placebo = {}
    test_df = both[both["et_date"].isin(test_dates)].copy()
    for move_name, move_col, fwd_col, thr in [
        ("kalshi_leads_pm_h3", "dk", "dpm_fwd_3", 0.01),
        ("pm_leads_kalshi_h3", "dpm", "dk_fwd_3", 0.01),
    ]:
        sub = test_df[test_df[move_col].abs() >= thr].dropna(subset=[fwd_col]).copy()
        sub = sub[sub[fwd_col].abs() > 1e-9]
        if len(sub) < 20:
            placebo[move_name] = {"n": int(len(sub))}
            continue
        obs = float((np.sign(sub[move_col]) == np.sign(sub[fwd_col])).mean())
        reps = []
        rngp = np.random.default_rng(777)
        for _ in range(200):
            # circular shift fwd_col within each event by random offset
            shifted = sub.groupby("event_id", sort=False)[fwd_col].transform(
                lambda s: np.roll(s.to_numpy(), int(rngp.integers(1, max(2, len(s)))))
                if len(s) > 1 else s.to_numpy())
            m = np.abs(shifted.to_numpy()) > 1e-9
            if m.sum() == 0:
                continue
            reps.append(float((np.sign(sub[move_col].to_numpy()[m]) ==
                               np.sign(shifted.to_numpy()[m])).mean()))
        reps = np.asarray(reps, float)
        p_emp = float((np.sum(reps >= obs) + 1.0) / (len(reps) + 1.0))
        placebo[move_name] = {
            "n_rows": int(len(sub)), "observed_hit": obs,
            "placebo_mean": float(reps.mean()), "placebo_p95": float(np.percentile(reps, 95)),
            "p_empirical_one_sided": p_emp, "n_reps": int(len(reps)),
        }
    out["placebo_time_shift"] = placebo
    return out, both


def brier_analysis(panel, test_dates):
    both = panel.dropna(subset=["k_ask", "k_mid", "pm_price", "result"]).copy()
    both = both[(both["result"] == 0) | (both["result"] == 1)].copy()
    both["y"] = both["result"].astype(float)
    both["cross_venue_mid"] = (both["k_mid"] + both["pm_price"]) / 2.0
    both["l_ask"] = logit(both["k_ask"])
    both["l_mid"] = logit(both["k_mid"])
    both["l_pm"] = logit(both["pm_price"])
    both["l_xmid"] = logit(both["cross_venue_mid"])
    train_dates = sorted([d for d in both["et_date"].dropna().unique() if d not in set(test_dates)])
    tr = both[both["et_date"].isin(train_dates)].copy()
    te = both[both["et_date"].isin(test_dates)].copy()

    # per-event sampled checkpoints for robustness (first, +60m, +120m, last)
    def sample_events(df):
        out = []
        for eid, g in df.groupby("event_id"):
            g = g.sort_values("t")
            for idx in [0, len(g) // 2, len(g) - 1]:
                out.append(g.iloc[idx])
        return pd.DataFrame(out) if out else df.iloc[:0]

    def eval_models(tr_df, te_df, tag):
        if len(tr_df) < 20 or len(te_df) < 10:
            return {"tag": tag, "n_train": int(len(tr_df)), "n_test": int(len(te_df))}
        X_ask_tr = tr_df[["l_ask"]].to_numpy()
        X_ask_te = te_df[["l_ask"]].to_numpy()
        X_xmid_tr = tr_df[["l_ask", "l_xmid"]].to_numpy()
        X_xmid_te = te_df[["l_ask", "l_xmid"]].to_numpy()
        X_pm_tr = tr_df[["l_ask", "l_pm"]].to_numpy()
        X_pm_te = te_df[["l_ask", "l_pm"]].to_numpy()
        beta_ask = fit_logit(X_ask_tr, tr_df["y"].to_numpy())
        beta_xmid = fit_logit(X_xmid_tr, tr_df["y"].to_numpy())
        beta_pm = fit_logit(X_pm_tr, tr_df["y"].to_numpy())
        preds = {
            "raw_ask": np.clip(te_df["k_ask"].to_numpy(), 1e-4, 1 - 1e-4),
            "raw_mid": np.clip(te_df["k_mid"].to_numpy(), 1e-4, 1 - 1e-4),
            "raw_cross_mid": np.clip(te_df["cross_venue_mid"].to_numpy(), 1e-4, 1 - 1e-4),
            "recal_ask": predict_logit(X_ask_te, beta_ask),
            "recal_ask_xmid": predict_logit(X_xmid_te, beta_xmid),
            "recal_ask_pm": predict_logit(X_pm_te, beta_pm),
        }
        y = te_df["y"].to_numpy()

        def metrics(p):
            return {"brier": brier(y, p), "logloss": logloss(y, p)}

        def delta_vs(base, p):
            db = (p - y) ** 2 - (base - y) ** 2
            dl = (-(y * np.log(np.clip(p, 1e-9, 1 - 1e-9)) +
                    (1 - y) * np.log(np.clip(1 - p, 1e-9, 1 - 1e-9))) -
                  (-(y * np.log(np.clip(base, 1e-9, 1 - 1e-9)) +
                    (1 - y) * np.log(np.clip(1 - base, 1e-9, 1 - 1e-9)))))
            res_b_ev = cluster_boot_mean(db, te_df["event_id"].to_numpy(), target=0.0, seed=31)
            res_l_ev = cluster_boot_mean(dl, te_df["event_id"].to_numpy(), target=0.0, seed=32)
            res_b_dt = cluster_boot_mean(db, te_df["et_date"].to_numpy(), target=0.0, seed=33)
            res_l_dt = cluster_boot_mean(dl, te_df["et_date"].to_numpy(), target=0.0, seed=34)
            return {
                "delta_brier": float(db.mean()), "delta_brier_ci_event": res_b_ev["ci"],
                "delta_brier_p_event": res_b_ev["p"],
                "delta_brier_ci_date": res_b_dt["ci"], "delta_brier_p_date": res_b_dt["p"],
                "delta_logloss": float(dl.mean()), "delta_logloss_ci_event": res_l_ev["ci"],
                "delta_logloss_p_event": res_l_ev["p"],
                "delta_logloss_ci_date": res_l_dt["ci"], "delta_logloss_p_date": res_l_dt["p"],
            }

        out = {
            "tag": tag,
            "n_train_rows": int(len(tr_df)), "n_test_rows": int(len(te_df)),
            "train_events": int(tr_df["event_id"].nunique()),
            "test_events": int(te_df["event_id"].nunique()),
            "test_dates": int(te_df["et_date"].nunique()),
            "metrics": {k: metrics(v) for k, v in preds.items()},
            "delta_recal_ask_xmid_vs_recal_ask": delta_vs(preds["recal_ask"], preds["recal_ask_xmid"]),
            "delta_recal_ask_pm_vs_recal_ask": delta_vs(preds["recal_ask"], preds["recal_ask_pm"]),
            "delta_raw_cross_mid_vs_raw_ask": delta_vs(preds["raw_ask"], preds["raw_cross_mid"]),
            "beta_recal_ask": beta_ask.tolist(),
            "beta_recal_ask_xmid": beta_xmid.tolist(),
        }
        return out

    out = {
        "train_dates": train_dates, "test_dates": sorted(test_dates),
        "all_minutes": eval_models(tr, te, "all_minutes_test"),
        "event_checkpoints": eval_models(sample_events(tr), sample_events(te), "event_checkpoints_test"),
    }
    return out


# ---------------------------------------------------------------------------
# F3 Dec-2026 coverage & Kalshi-only spread audit
# ---------------------------------------------------------------------------
def f3_analysis():
    df = pd.read_parquet(IN / "f3_panel.parquet")
    for c in ["bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask", "volume",
              "yes_bid_size", "yes_ask_size", "minutes_to_tip"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df["slate_date"] = df["slate_date"].astype(str)
    df = df[~df["slate_date"].str[5:].isin(BAD_MMDD)].copy()
    df["mid"] = (df["bid"] + df["ask"]) / 2.0
    df["spread"] = df["ask"] - df["bid"]
    df["price_band"] = df["mid"].apply(band_of)
    df["fee_yes_ask"] = taker_fee(df["ask"])
    df["fee_no_ask"] = taker_fee(df["no_ask"])
    df["eff_rt_cost"] = df["yes_ask"] + df["fee_yes_ask"] + df["no_ask"] + df["fee_no_ask"]
    df["eff_rt_edge"] = 1.0 - df["eff_rt_cost"]
    df["hours_to_tip"] = df["minutes_to_tip"] / 60.0

    def hbucket(h):
        if h < 1:
            return "0-1h"
        if h < 3:
            return "1-3h"
        if h < 6:
            return "3-6h"
        if h < 12:
            return "6-12h"
        if h < 24:
            return "12-24h"
        return "24h+"

    df["hours_bucket"] = df["hours_to_tip"].apply(hbucket)
    dates = sorted(df["slate_date"].unique().tolist())
    legs = int(df["ticker"].nunique())
    out = {
        "rows": int(len(df)),
        "tickers": legs,
        "games": int(df["gid"].nunique()),
        "et_dates": len(dates),
        "date_min": dates[0] if dates else None,
        "date_max": dates[-1] if dates else None,
        "dates": dates,
        "sports": df["sport"].value_counts().to_dict(),
        "series_top": df["series"].value_counts().head(15).to_dict(),
        "coverage_gate_15dates_23klegs": bool(len(dates) >= 15 and legs >= 23000),
        "nov28_29_rows": int(df["slate_date"].str[5:].isin(BAD_MMDD).sum()),
        "spread_summary": {
            "mean_spread_pp": float(df["spread"].mean() * 100),
            "median_spread_pp": float(df["spread"].median() * 100),
            "mean_fee_yes_ask_pp": float(df["fee_yes_ask"].mean() * 100),
            "mean_eff_rt_cost": float(df["eff_rt_cost"].mean()),
            "mean_eff_rt_edge_pp": float(df["eff_rt_edge"].mean() * 100),
            "frac_eff_rt_edge_pos": float((df["eff_rt_edge"] > 0).mean()),
            "frac_eff_rt_edge_ge_1c": float((df["eff_rt_edge"] >= 0.01).mean()),
        },
        "by_band": {},
        "by_hours_bucket": {},
        "cells_sport_x_band_x_hours": {},
    }
    for bd, g in df.groupby("price_band"):
        out["by_band"][str(bd)] = {
            "n": int(len(g)), "mean_spread_pp": float(g["spread"].mean() * 100),
            "median_spread_pp": float(g["spread"].median() * 100),
            "mean_eff_rt_edge_pp": float(g["eff_rt_edge"].mean() * 100),
            "frac_eff_rt_edge_pos": float((g["eff_rt_edge"] > 0).mean()),
        }
    for hb, g in df.groupby("hours_bucket"):
        out["by_hours_bucket"][str(hb)] = {
            "n": int(len(g)), "mean_spread_pp": float(g["spread"].mean() * 100),
            "median_spread_pp": float(g["spread"].median() * 100),
            "mean_eff_rt_edge_pp": float(g["eff_rt_edge"].mean() * 100),
            "frac_eff_rt_edge_pos": float((g["eff_rt_edge"] > 0).mean()),
        }
    for (sp, bd, hb), g in df.groupby(["sport", "price_band", "hours_bucket"]):
        if len(g) >= 50:
            out["cells_sport_x_band_x_hours"][f"{sp}|{bd}|{hb}"] = {
                "n": int(len(g)),
                "mean_spread_pp": float(g["spread"].mean() * 100),
                "median_spread_pp": float(g["spread"].median() * 100),
                "mean_eff_rt_edge_pp": float(g["eff_rt_edge"].mean() * 100),
                "frac_eff_rt_edge_pos": float((g["eff_rt_edge"] > 0).mean()),
            }
    # thin/late descriptive for Kalshi own spread: near-tip (<1h) vs far (>12h),
    # low-volume tercile vs high-volume tercile
    q = df["volume"].quantile([1 / 3, 2 / 3]).to_dict() if len(df) else {}
    if len(df):
        df["vol_tercile"] = pd.cut(df["volume"], [-np.inf, q[1 / 3], q[2 / 3], np.inf],
                                   labels=["low", "mid", "high"])
        out["kalshi_spread_by_vol"] = {
            str(k): {"n": int(len(g)), "mean_spread_pp": float(g["spread"].mean() * 100)}
            for k, g in df.groupby("vol_tercile", observed=False)
        }
        out["kalshi_spread_near_vs_far"] = {
            "near_tip_lt1h": {"n": int((df["hours_to_tip"] < 1).sum()),
                              "mean_spread_pp": float(df.loc[df["hours_to_tip"] < 1, "spread"].mean() * 100)},
            "far_gt12h": {"n": int((df["hours_to_tip"] > 12).sum()),
                          "mean_spread_pp": float(df.loc[df["hours_to_tip"] > 12, "spread"].mean() * 100)},
        }
    return out


def tabularium_benchmark():
    base = IN / "answers"
    out = {"source_repo": "https://github.com/GuoweiWu4279/tabularium-examples",
           "license": "MIT (code); data answers published as CSVs"}
    files = {
        "arb_league_by_league": "kalshi-polymarket-arbitrage/league-by-league.csv",
        "arb_duration": "kalshi-polymarket-arbitrage/how-long-each-one-lasted.csv",
        "venue_by_venue": "kalshi-vs-polymarket-vs-sportsbook-odds/venue-by-venue.csv",
        "odds_league_by_league": "kalshi-vs-polymarket-vs-sportsbook-odds/league-by-league.csv",
        "bigger_bets": "kalshi-vs-polymarket-vs-sportsbook-odds/bigger-bets.csv",
        "same_games_accuracy": "how-accurate-are-kalshi-and-polymarket/kalshi-and-polymarket-on-the-same-games.csv",
    }
    for k, rel in files.items():
        p = base / rel
        if p.exists():
            try:
                d = pd.read_csv(p)
                out[k] = d.to_dict(orient="records")
            except Exception as e:
                out[k] = {"error": str(e)}
        else:
            out[k] = None
    return out


def main():
    cv_panel, mapdf, meta_out = build_cv_panel()
    cv_panel.to_parquet(OUT / "cv_panel_built.parquet", index=False)
    all_dates = sorted(cv_panel["et_date"].dropna().unique().tolist())
    # chronological split: first half (3 dates) train, last 3 dates test
    n_train = max(1, len(all_dates) // 2)
    train_dates = all_dates[:n_train]
    test_dates = all_dates[n_train:]
    assert not test_dates or max(train_dates) < min(test_dates)

    spread_dist, both = spread_distribution(cv_panel)
    leadlag, lead_panel = lead_lag_analysis(cv_panel, test_dates)
    brier_res = brier_analysis(cv_panel, test_dates)

    # Formal pre-registered tests on test split
    test = cv_panel[cv_panel["et_date"].isin(test_dates)].dropna(
        subset=["k_mid", "pm_price", "abs_xv_ask_gap"]).copy()
    train = cv_panel[cv_panel["et_date"].isin(train_dates)].dropna(
        subset=["k_mid", "pm_price", "abs_xv_ask_gap"]).copy()

    tests = {}
    # spread_late: mean |xv ask gap| late in-game (>=90m) vs earlier
    tests["spread_late_ingame"] = cluster_boot_diff(
        test["abs_xv_ask_gap"].to_numpy(), test["late_ingame"].to_numpy(),
        test["event_id"].to_numpy(), seed=101)
    tests["spread_late_ingame_date"] = cluster_boot_diff(
        test["abs_xv_ask_gap"].to_numpy(), test["late_ingame"].to_numpy(),
        test["et_date"].to_numpy(), seed=102)
    # spread_thin: stale PM (>120s) vs fresh PM
    tests["spread_pm_stale"] = cluster_boot_diff(
        test["abs_xv_ask_gap"].to_numpy(), test["pm_stale"].to_numpy(),
        test["event_id"].to_numpy(), seed=103)
    tests["spread_pm_stale_date"] = cluster_boot_diff(
        test["abs_xv_ask_gap"].to_numpy(), test["pm_stale"].to_numpy(),
        test["et_date"].to_numpy(), seed=104)
    # train versions for context
    tests["spread_late_ingame_train"] = cluster_boot_diff(
        train["abs_xv_ask_gap"].to_numpy(), train["late_ingame"].to_numpy(),
        train["event_id"].to_numpy(), seed=105)
    tests["spread_pm_stale_train"] = cluster_boot_diff(
        train["abs_xv_ask_gap"].to_numpy(), train["pm_stale"].to_numpy(),
        train["event_id"].to_numpy(), seed=106)

    # lead-lag primary directional hit tests (test split, h=3)
    ll = leadlag["test"]
    tests["leadlag_kalshi_to_pm_hit_h3"] = ll.get("kalshi_leads_pm_h3", {})
    tests["leadlag_pm_to_kalshi_hit_h3"] = ll.get("pm_leads_kalshi_h3", {})
    tests["leadlag_kalshi_to_pm_drift_h3"] = ll.get("kalshi_leads_pm_h3", {})
    tests["leadlag_pm_to_kalshi_drift_h3"] = ll.get("pm_leads_kalshi_h3", {})

    # Brier primary test: ask-only recal vs ask+cross_venue_mid recal
    bm = brier_res.get("all_minutes", {})
    tests["brier_ask_xmid_vs_ask"] = bm.get("delta_recal_ask_xmid_vs_recal_ask", {})
    # build BH/Holm over primary null-hypothesis tests
    p_for_multiplicity = {
        "spread_late_ingame": max([x for x in [tests["spread_late_ingame"].get("p"),
                                                tests["spread_late_ingame_date"].get("p")] if x is not None] or [None]),
        "spread_pm_stale": max([x for x in [tests["spread_pm_stale"].get("p"),
                                            tests["spread_pm_stale_date"].get("p")] if x is not None] or [None]),
        "leadlag_kalshi_to_pm_hit": tests["leadlag_kalshi_to_pm_hit_h3"].get("hit_p"),
        "leadlag_pm_to_kalshi_hit": tests["leadlag_pm_to_kalshi_hit_h3"].get("hit_p"),
        "brier_ask_xmid_vs_ask": (
            max([x for x in [tests["brier_ask_xmid_vs_ask"].get("delta_brier_p_event"),
                             tests["brier_ask_xmid_vs_ask"].get("delta_brier_p_date")]
                 if x is not None] or [None])),
    }
    multiplicity = bh_holm(p_for_multiplicity)

    # Additional descriptive: fee drag & spread by split
    fee_desc = {}
    for name, df in [("all", cv_panel), ("train", train), ("test", test)]:
        fee_desc[name] = {
            "n_rows": int(len(df)),
            "mean_abs_raw_ask_gap_pp": float((df["xv_ask_gap_raw"].abs()).mean() * 100) if len(df) else None,
            "mean_abs_fee_adjusted_gap_pp": float(df["abs_xv_ask_gap"].mean() * 100) if len(df) else None,
            "mean_fee_k_ask_pp": float(df["fee_k_ask"].mean() * 100) if len(df) else None,
            "mean_abs_mid_gap_pp": float(df["abs_xv_mid_gap"].mean() * 100) if len(df) else None,
            "fee_reverses_cheaper_venue_share": (
                float(((df["xv_ask_gap_raw"] > 0) != (df["xv_ask_gap"] > 0)).mean()) if len(df) else None),
        }

    # F3
    f3 = f3_analysis()

    # Public benchmark
    tab = tabularium_benchmark()

    result = {
        "study": "GH-033",
        "stem": "gh033_scout_003",
        "seed": SEED,
        "guardrails": {
            "research_only": True,
            "synthetic_translated_main_fair_used": 0,
            "maker_roi_claim_made": False,
            "maker_adverse_selection_sim_required": False,
            "notes": "No synthetic-ask ROI/EDGE claim; all Kalshi legs priced with exact ceil taker fee; no maker-priced ROI/EDGE claims; ET slate dates derived from UTC timestamps with America/New_York; F3 full multi-date gate computed; no bets/APIs/secrets/sqlite writes.",
        },
        "data_availability": {
            "cross_venue_local_pm_parquet": "research/freebuff_runs/xres_live_2136952075145838812_work/pm_trades.parquet (derived, read-only)",
            "cross_venue_local_kalshi_min_parquet": "research/freebuff_runs/xres_live_2136952075145838812_work/kalshi_min.parquet (derived, read-only)",
            "tabularium_orderbook_api": "HTTP 401 without API key; no key used per hard rules",
            "pm_db": "excluded by hard rule (never opened/copied)",
            "dec2026_pm_tape": "absent locally; Dec-2026 cross-venue join infeasible",
            "cv_meta": meta_out,
        },
        "walk_forward": {
            "all_dates": all_dates, "train_dates": train_dates, "test_dates": test_dates,
            "strict_chronological": bool(not test_dates or max(train_dates) < min(test_dates)),
        },
        "cv_panel_summary": {
            "rows": int(len(cv_panel)),
            "rows_both_prices": int(len(both)),
            "events": int(cv_panel["event_id"].nunique()),
            "dates": int(cv_panel["et_date"].nunique()),
            "by_sport": cv_panel.groupby("league").agg(
                rows=("t", "size"), events=("event_id", "nunique")).to_dict(orient="index"),
        },
        "spread_distribution": spread_dist,
        "fee_drag": fee_desc,
        "lead_lag": leadlag,
        "brier": brier_res,
        "formal_tests_test_split": tests,
        "multiplicity_bh_holm": {"p_inputs": p_for_multiplicity, "adjusted": multiplicity},
        "f3_dec2026": f3,
        "tabularium_public_benchmark": tab,
        "rng_note": "all results deterministic with SEED=20261228",
    }
    with open(OUT / "result.json", "w") as f:
        json.dump(result, f, indent=2, default=str)
    print(json.dumps({
        "f3_rows": f3["rows"], "f3_tickers": f3["tickers"],
        "f3_dates": f3["et_dates"], "f3_gate": f3["coverage_gate_15dates_23klegs"],
        "cv_rows": int(len(cv_panel)), "cv_events": int(cv_panel["event_id"].nunique()),
        "cv_dates": int(cv_panel["et_date"].nunique()),
        "train_dates": train_dates, "test_dates": test_dates,
        "spread_all_mean_abs_pp": spread_dist["all"].get("mean_abs_xv_ask_gap_pp"),
        "spread_all_rt_lt1": spread_dist["all"].get("frac_rt_cost_lt_1"),
        "ll_test_k2pm_h3": tests.get("leadlag_kalshi_to_pm_hit_h3", {}).get("hit_rate"),
        "ll_test_pm2k_h3": tests.get("leadlag_pm_to_kalshi_hit_h3", {}).get("hit_rate"),
        "brier_delta": tests.get("brier_ask_xmid_vs_ask", {}).get("delta_brier"),
        "multiplicity": multiplicity,
    }, indent=2))


if __name__ == "__main__":
    main()
