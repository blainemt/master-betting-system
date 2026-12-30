"""GH-036 Agent37 worker: heavy cross-book de-vig / walk-forward evaluation."""
from __future__ import annotations

import json
import math
import os
import sys
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")

IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
if (IN_DIR / "inputs").is_dir():
    IN_DIR = IN_DIR / "inputs"
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
sys.path.insert(0, str(IN_DIR))
from gh036_port import (MARKET_MAP, build_sharp_book_table, devig_power, kalshi_fee,
                        parse_panel_keys, sharp_consensus)

SEED = 20261236
RNG = np.random.default_rng(SEED)
HOLDOUT_MAX = "2026-12-26"
EXCL = {"2026-11-28", "2026-11-29"}
B_BOOT = 1000
B_PERM = 1000
FEE_RATE = 0.07


def clip01(p):
    return np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)


def brier(p, y):
    return float(np.mean((clip01(p) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = clip01(p)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def ece(p, y, n_bins=10):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    ok = np.isfinite(p) & np.isfinite(y)
    p, y = p[ok], y[ok]
    if len(p) == 0:
        return float("nan")
    edges = np.linspace(0, 1, n_bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, n_bins - 1)
    return float(sum((idx == b).mean() * abs(p[idx == b].mean() - y[idx == b].mean())
                     for b in range(n_bins) if (idx == b).any()))


def nearest_rank_q(vals, q):
    v = np.sort(np.asarray(vals, float))
    v = v[np.isfinite(v)]
    if len(v) == 0:
        return float("nan")
    return float(v[min(max(int(math.ceil(q * len(v))), 1), len(v)) - 1])


def cluster_indices(labels):
    arr = np.asarray(labels)
    uniq, inv = np.unique(arr, return_inverse=True)
    groups = [np.flatnonzero(inv == k) for k in range(len(uniq))]
    return uniq, groups


def boot_ci(vals, groups, B=B_BOOT, seed=SEED):
    rng = np.random.default_rng(seed)
    v = np.asarray(vals, float)
    gs = [g[np.isfinite(v[g])] for g in groups]
    gs = [g for g in gs if len(g)]
    if len(gs) < 2:
        return [float("nan"), float("nan")]
    means = np.empty(B)
    ng = len(gs)
    for b in range(B):
        pick = rng.integers(0, ng, ng)
        idx = np.concatenate([gs[k] for k in pick])
        means[b] = v[idx].mean()
    return [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]


def signflip_p(vals, groups, B=B_PERM, seed=SEED):
    rng = np.random.default_rng(seed)
    v = np.asarray(vals, float)
    gs = []
    for g in groups:
        gg = g[np.isfinite(v[g])]
        if len(gg):
            gs.append(v[gg].mean())
    if len(gs) < 3:
        return float("nan")
    cm = np.mean(gs)
    flips = rng.choice([-1.0, 1.0], size=(B, len(gs)))
    null = (flips * np.asarray(gs)).mean(axis=1)
    return float((null >= cm).mean())


def t_cluster(vals, groups):
    gs = []
    v = np.asarray(vals, float)
    for g in groups:
        gg = g[np.isfinite(v[g])]
        if len(gg):
            gs.append(v[gg].mean())
    if len(gs) < 3:
        return float("nan")
    a = np.asarray(gs, float)
    sd = a.std(ddof=1)
    return float(a.mean() / (sd / math.sqrt(len(a)))) if sd > 0 else float("nan")


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    out = np.full(n, np.nan)
    ok = np.isfinite(p)
    idx = np.flatnonzero(ok)
    if len(idx) == 0:
        return out.tolist()
    order = idx[np.argsort(p[idx])]
    prev = 1.0
    for rank, k in enumerate(order, 1):
        val = min(prev, p[k] * n / rank)
        out[k] = val
        prev = val
    return out.tolist()


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    out = np.full(n, np.nan)
    ok = np.isfinite(p)
    idx = np.flatnonzero(ok)
    if len(idx) == 0:
        return out.tolist()
    order = idx[np.argsort(p[idx])]
    prev = 0.0
    for rank, k in enumerate(order, 1):
        val = min(1.0, max(prev, p[k] * (n - rank + 1)))
        out[k] = val
        prev = val
    return out.tolist()


def roi_row(df, name, family="primary", horizon="diagnostic"):
    if len(df) == 0:
        return {"cell": name, "family": family, "horizon": horizon, "n": 0, "dates": 0}
    ask = np.asarray(df["ask"], float)
    hit = np.asarray(df["hit"], float)
    fee = kalshi_fee(ask)
    profit = hit - (ask + fee)
    _, dg = cluster_indices(df["date"].astype(str))
    _, gg = cluster_indices(df["gid"].astype(str)) if "gid" in df.columns else (None, dg)
    sd = SEED + (zlib.crc32(name.encode()) % 100000)
    dci = boot_ci(profit, dg, seed=sd)
    gci = boot_ci(profit, gg, seed=sd + 7)
    return {
        "cell": name, "family": family, "horizon": horizon,
        "n": int(len(df)), "dates": int(df["date"].nunique()),
        "roi": float(profit.mean()),
        "date_ci": [round(x, 6) for x in dci],
        "game_ci": [round(x, 6) for x in gci],
        "t_date": round(t_cluster(profit, dg), 4),
        "perm_p": round(signflip_p(profit, dg, seed=sd + 13), 5),
    }


def calib_row(df, p_col, y_col, name, base_col=None, date_col="date", family="primary"):
    p = np.asarray(df[p_col], float)
    y = np.asarray(df[y_col], float)
    ok = np.isfinite(p) & np.isfinite(y)
    p, y, sub = p[ok], y[ok], df.loc[ok]
    _, dg = cluster_indices(sub[date_col].astype(str))
    row = {"cell": name, "n": int(len(sub)), "dates": int(sub[date_col].nunique()),
           "brier": brier(p, y), "logloss": logloss(p, y), "ece": ece(p, y)}
    if base_col is not None:
        b = np.asarray(df.loc[ok, base_col], float)
        row["dbrier"] = brier(p, y) - brier(b, y)
        row["dlogloss"] = logloss(p, y) - logloss(b, y)
        d = (p - y) ** 2 - (b - y) ** 2
        sd = SEED + (zlib.crc32(name.encode()) % 100000)
        ci = boot_ci(d, dg, seed=sd)
        row["dbrier_date_ci"] = [round(x, 6) for x in ci]
        row["dbrier_perm_p"] = round(signflip_p(-d, dg, seed=sd + 17), 5)
        row["dbrier_t_date"] = round(t_cluster(-d, dg), 4)
    return row


def main():
    t0 = time.time()
    res = {"seed": SEED, "inputs": sorted(p.name for p in IN_DIR.iterdir() if p.is_file())}

    f3 = pd.read_parquet(IN_DIR / "f3_audit.parquet")
    f3 = f3[f3["slate_date"].astype(str) <= HOLDOUT_MAX]
    f3 = f3[~f3["slate_date"].astype(str).isin(EXCL)]
    f3_dates = sorted(f3["slate_date"].astype(str).unique())
    f3_gate = len(f3_dates) >= 15 and f3["ticker"].nunique() >= 23000
    res["f3_coverage"] = {
        "source": "derived fbq404_work/f3_audit.parquet (quote_time_log ET slate_date + results.jsonl)",
        "rows": int(len(f3)), "et_dates": len(f3_dates), "date_min": f3_dates[0] if f3_dates else None,
        "date_max": f3_dates[-1] if f3_dates else None, "tickers": int(f3["ticker"].nunique()),
        "gate_15_dates_23k_legs": bool(f3_gate), "max_date_le_2026_12_26": True,
        "nov28_29_rows": 0, "raw_utc_slice_joins": 0,
    }

    oos = pd.read_parquet(IN_DIR / "fs_parlay_oos_NBA.parquet")
    oos = oos[~oos["date"].astype(str).isin(EXCL)].copy()
    oos["date"] = oos["date"].astype(str)
    train = oos[oos["season"] == "2024-25"].copy()
    test = oos[oos["season"] == "2025-26"].copy()
    res["season_panel"] = {
        "train_rows": len(train), "test_rows": len(test),
        "train_dates": train["date"].nunique(), "test_dates": test["date"].nunique(),
        "fair_eq_prop_devig_max_abs": float((train["fair_yes"] - train["ask_yes"] / (train["ask_yes"] + train["ask_no"])).abs().max()),
        "overround_median_train": float((train["ask_yes"] + train["ask_no"]).median()),
        "overround_median_test": float((test["ask_yes"] + test["ask_no"]).median()),
    }

    grid = np.round(np.arange(0.70, 1.51, 0.05), 3)
    fit_scores = []
    for g in grid:
        p = devig_power(train["ask_yes"], train["ask_no"], g)
        fit_scores.append((round(float(g), 3), brier(p, train["y_over"]), logloss(p, train["y_over"])))
    gamma_b = min(fit_scores, key=lambda x: x[1])[0]
    gamma_l = min(fit_scores, key=lambda x: x[2])[0]
    res["season_fit"] = {
        "method": "power de-vig p_yes = q_yes^gamma / (q_yes^gamma + q_no^gamma), inverse-overround sharp weighting in multi-book join",
        "gamma_grid": grid.tolist(),
        "gamma_by_brier_train_2024_25": gamma_b,
        "gamma_by_logloss_train_2024_25": gamma_l,
        "train_scores": [{"gamma": g, "brier": round(b, 6), "logloss": round(l, 6)} for g, b, l in fit_scores],
    }

    test["p_prop"] = test["fair_yes"]
    test["p_power"] = devig_power(test["ask_yes"], test["ask_no"], gamma_b)
    test["p_analyst"] = clip01(test["p_best"])
    from sklearn.linear_model import LogisticRegression
    def logit(p):
        p = clip01(p)
        return np.log(p / (1.0 - p))
    Xtr = np.column_stack([logit(train["fair_yes"]), logit(train["p_best"]),
                           (train["ask_yes"] + train["ask_no"]).to_numpy(), train["alt_dist"].to_numpy()])
    clf = LogisticRegression(C=1.0, max_iter=500).fit(Xtr, train["y_over"])
    Xte = np.column_stack([logit(test["fair_yes"]), logit(test["p_best"]),
                           (test["ask_yes"] + test["ask_no"]).to_numpy(), test["alt_dist"].to_numpy()])
    test["p_blend"] = clip01(clf.predict_proba(Xte)[:, 1])
    res["season_fit"]["blend_coef"] = [round(float(x), 5) for x in clf.coef_[0]]
    res["season_fit"]["blend_intercept"] = round(float(clf.intercept_[0]), 5)

    season_cal = []
    for col, name in [("p_prop", "market_prop_baseline"), ("p_power", "devig_power_fit"),
                      ("p_analyst", "analyst_pbest"), ("p_blend", "venue_consensus_blend")]:
        season_cal.append(calib_row(test, col, "y_over", "S2_" + name,
                                    base_col="p_prop", date_col="date"))

    tau_2024 = nearest_rank_q(train["p_best"] - (train["ask_yes"] + kalshi_fee(train["ask_yes"])), 0.95)
    tau_prop = nearest_rank_q(train["fair_yes"] - (train["ask_yes"] + kalshi_fee(train["ask_yes"])), 0.95)
    res["season_fit"]["tau_model_q95_2024_25"] = round(tau_2024, 6)
    res["season_fit"]["tau_consensus_q95_2024_25"] = round(tau_prop, 6)

    def two_sided(df, pcol, mask):
        a = df.loc[mask, [pcol, "ask_yes", "ask_no", "y_over", "gid", "date"]].copy()
        b = a.copy()
        a["p"] = a[pcol]
        a["ask"] = a["ask_yes"]
        a["hit"] = a["y_over"]
        b["p"] = 1.0 - b[pcol]
        b["ask"] = b["ask_no"]
        b["hit"] = 1.0 - b["y_over"]
        return pd.concat([a[["p", "ask", "hit", "gid", "date"]], b[["p", "ask", "hit", "gid", "date"]]], ignore_index=True)

    tau_prop = max(0.0, tau_prop)
    tau_2024 = max(0.0, tau_2024)
    cost = test["ask_yes"] + kalshi_fee(test["ask_yes"])
    cost_no = test["ask_no"] + kalshi_fee(test["ask_no"])
    season_roi = []
    season_roi.append(roi_row(two_sided(test, "p_prop", pd.Series(True, index=test.index)), "S2_baseline_all_yesno", horizon="diagnostic_book_asks"))
    sel_prop = (test["p_prop"] - cost >= tau_prop) | (1.0 - test["p_prop"] - cost_no >= tau_prop)
    sel_pow = (test["p_power"] - cost >= tau_prop) | (1.0 - test["p_power"] - cost_no >= tau_prop)
    sel_ana = (test["p_analyst"] - cost >= tau_2024) | (1.0 - test["p_analyst"] - cost_no >= tau_2024)
    sel_blend = (test["p_blend"] - cost >= tau_2024) | (1.0 - test["p_blend"] - cost_no >= tau_2024)
    for name, pcol, sel in [("S2_consensus_value", "p_prop", sel_prop),
                            ("S2_devig_power_value", "p_power", sel_pow),
                            ("S2_analyst_value", "p_analyst", sel_ana),
                            ("S2_blend_value", "p_blend", sel_blend),
                            ("S2_analyst_and_consensus", "p_blend", sel_ana & sel_prop)]:
        side_yes = sel & (test["p_blend"] - cost >= (1.0 - test["p_blend"] - cost_no))
        z = test.loc[sel].copy()
        z["p"] = np.where(side_yes.loc[sel], z[pcol], 1.0 - z[pcol])
        z["ask"] = np.where(side_yes.loc[sel], z["ask_yes"], z["ask_no"])
        z["hit"] = np.where(side_yes.loc[sel], z["y_over"], 1.0 - z["y_over"])
        season_roi.append(roi_row(z[["p", "ask", "hit", "gid", "date"]], name, horizon="diagnostic_book_asks"))

    book = build_sharp_book_table(IN_DIR / "sharp_event_odds.parquet")
    sharp_open = sharp_consensus(book[book["kind"] == "open"], gamma=gamma_b, sharp_power=1.0)
    sharp_close = sharp_consensus(book[book["kind"] == "close"], gamma=gamma_b, sharp_power=1.0)
    panel = pd.read_parquet(IN_DIR / "panel_entries.parquet")
    panel = parse_panel_keys(panel)
    panel = panel[(panel["series"].isin(MARKET_MAP.values())) &
                  (panel["slate_et"] >= "2026-12-15") & (panel["slate_et"] <= HOLDOUT_MAX)].copy()
    panel["date"] = panel["slate_et"].astype(str)
    panel = panel[~panel["date"].isin(EXCL)].copy()
    panel["ts_entry_utc"] = pd.to_datetime(panel["ts_entry"], utc=True)
    book["snap_utc"] = pd.to_datetime(book["snapshot_ts"], utc=True)
    book_snap = book.groupby(["et_date", "series", "pkey", "point", "kind"])["snap_utc"].max().reset_index()

    def join_sharp(pn, sh, smax):
        m = pn.merge(sh, left_on=["date", "series", "pkey", "kline"],
                     right_on=["et_date", "series", "pkey", "point"], how="inner")
        m = m.merge(smax, on=["et_date", "series", "pkey", "point", "kind"], how="left")
        m["p_sharp"] = np.where(m["side"] == "yes", m["p_sharp_yes"], m["p_sharp_no"])
        m["p_best_book"] = np.where(m["side"] == "yes", m["p_best_yes"], m["p_best_no"])
        return m

    mo = join_sharp(panel, sharp_open[sharp_open["kind"] == "open"], book_snap[book_snap["kind"] == "open"])
    mc = join_sharp(panel, sharp_close[sharp_close["kind"] == "close"], book_snap[book_snap["kind"] == "close"])
    causal_rate = float((pd.to_datetime(mo["snap_utc"], utc=True) <= mo["ts_entry_utc"]).mean())
    close_lookahead_rate = float((pd.to_datetime(mc["snap_utc"], utc=True) > mc["ts_entry_utc"]).mean())
    res["dec2026_causal_join"] = {
        "rows": int(len(mo)), "contracts": int(mo[["date", "series", "pkey", "kline"]].drop_duplicates().shape[0]),
        "et_dates": sorted(mo["date"].unique().tolist()), "n_dates": int(mo["date"].nunique()),
        "books_median": float(mo["n_books"].median()), "books_mean": round(float(mo["n_books"].mean()), 3),
        "open_snapshot_le_quote_rate": round(causal_rate, 6),
        "close_snapshot_gt_quote_rate": round(close_lookahead_rate, 6),
        "overround_median": round(float(mo["overround_med"].median()), 5),
        "disp_yes_median": round(float(mo["disp_yes"].median()), 5),
        "mid_eq_ask_rate": round(float((mo["mid"] == mo["ask"]).mean()), 6),
    }
    open_cal = []
    for col, name in [("p_sharp", "sharp_open_devig"), ("p_best_book", "best_book_price_open"),
                      ("model_p", "analyst_model_p"), ("mid", "kalshi_mid_baseline")]:
        open_cal.append(calib_row(mo, col, "hit", "D_causal_" + name,
                                  base_col="mid", date_col="date"))
    mo3 = mo[mo["n_books"] >= 3]
    if len(mo3) >= 50:
        open_cal.append(calib_row(mo3, "p_sharp", "hit", "D_causal_sharp_open_devig_nbooks3",
                                  base_col="mid", date_col="date"))
    open_cal.append(calib_row(mc, "p_sharp", "hit", "D_causal_sharp_close_LOOKAHEAD_DIAGNOSTIC",
                              base_col="mid", date_col="date"))
    res["dec2026_causal_calibration"] = open_cal

    pair_keys = ["date", "series", "pkey", "kline", "side", "horizon_min", "ts_entry"]
    mp = mo[pair_keys + ["p_sharp", "hit"]].merge(
        mc[pair_keys + ["p_sharp"]], on=pair_keys, suffixes=("_open", "_close"), how="inner")
    d_pair = (mp["p_sharp_close"] - mp["hit"]) ** 2 - (mp["p_sharp_open"] - mp["hit"]) ** 2
    _, pg = cluster_indices(mp["date"].astype(str))
    res["dec2026_leakage_audit"] = {
        "paired_rows": int(len(mp)), "paired_dates": int(mp["date"].nunique()),
        "open_brier": round(brier(mp["p_sharp_open"], mp["hit"]), 6),
        "close_brier": round(brier(mp["p_sharp_close"], mp["hit"]), 6),
        "paired_close_minus_open_brier": round(float(d_pair.mean()), 6),
        "paired_date_ci": [round(x, 6) for x in boot_ci(d_pair, pg)],
        "close_snapshot_after_quote_rate": round(close_lookahead_rate, 6),
        "note": "close snapshot occurs AFTER Kalshi T-60/T-90/T-180 quotes; used only as paired look-ahead diagnostic, never for executable ROI",
    }

    tau_open = res["season_fit"]["tau_consensus_q95_2024_25"]
    causal_roi = []
    ask_o = mo["ask"].to_numpy()
    fee_o = kalshi_fee(ask_o)
    mo["profit_all"] = mo["hit"] - (ask_o + fee_o)
    for col in ["p_sharp", "p_best_book", "model_p", "mid"]:
        p = np.asarray(mo[col], float)
        mask = np.asarray(p - (ask_o + fee_o) >= max(0.0, tau_open))
        z = pd.DataFrame({"ask": ask_o[mask], "hit": mo["hit"].to_numpy()[mask],
                          "date": mo["date"].to_numpy()[mask], "gid": mo["gid"].to_numpy()[mask]})
        causal_roi.append(roi_row(z, "D_causal_" + col + "_value", horizon="executable_kalshi_ask"))
    causal_roi.append(roi_row(mo, "D_causal_baseline_all", horizon="executable_kalshi_ask"))
    res["dec2026_causal_roi"] = causal_roi

    full_raw = pd.read_parquet(IN_DIR / "panel_entries.parquet")
    full_raw["date"] = full_raw["slate_et"].astype(str)
    full_raw = full_raw[(full_raw["date"] <= HOLDOUT_MAX) & (~full_raw["date"].isin(EXCL))].copy()
    full = full_raw.copy()
    aa = full["ask"].to_numpy()
    ff = kalshi_fee(aa)
    cost_f = aa + ff
    mid_f = full["mid"].to_numpy()
    mod_f = full["model_p"].to_numpy()
    hit_f = full["hit"].to_numpy()
    tau_full = res["season_fit"]["tau_model_q95_2024_25"]
    full_roi = []
    full_roi.append(roi_row(full, "D_full_baseline_all", horizon="executable_kalshi_ask"))
    for name, mask in [("D_full_model_value", (mod_f - cost_f >= 0.0)),
                       ("D_full_model_value_tau", (mod_f - cost_f >= max(0.0, tau_full))),
                       ("D_full_mid_value", (mid_f - cost_f >= 0.0)),
                       ("D_full_model_and_mid_agree", (mod_f - cost_f >= 0.0) & (mid_f - cost_f >= 0.0))]:
        full_roi.append(roi_row(full.loc[mask], name, horizon="executable_kalshi_ask"))
    res["dec2026_full_roi"] = {
        "rows": int(len(full)), "et_dates": int(full["date"].nunique()),
        "date_min": full["date"].min(), "date_max": full["date"].max(),
        "cells": full_roi,
    }

    corr = pd.read_parquet(IN_DIR / "corr_legs.parquet")
    corr["date"] = corr["date"].astype(str)
    corr = corr[(corr["date"] >= "2026-12-01") & (corr["date"] <= HOLDOUT_MAX) & (~corr["date"].isin(EXCL))].copy()
    corr["p"] = pd.to_numeric(corr["p"], errors="coerce")
    corr = corr.dropna(subset=["p", "ask", "hit"])
    ac = corr["ask"].to_numpy()
    cc = ac + kalshi_fee(ac)
    pc = corr["p"].to_numpy()
    corr_roi = [roi_row(corr, "C_corr_baseline_all", horizon="executable_cent_tick_ask")]
    for name, mask in [("C_corr_model_value", pc - cc >= 0.0),
                       ("C_corr_model_value_tau", pc - cc >= max(0.0, tau_full))]:
        corr_roi.append(roi_row(corr.loc[mask], name, horizon="executable_cent_tick_ask"))
    res["dec2026_corr_roi"] = {
        "rows": int(len(corr)), "et_dates": int(corr["date"].nunique()), "cells": corr_roi,
    }

    dab = pd.read_csv(IN_DIR / "dabble_hedge_legs.csv")
    dab["date"] = dab["date"].astype(str)
    dab = dab[(dab["date"] > "2026-11-29") & (dab["date"] <= HOLDOUT_MAX) & (~dab["date"].isin(EXCL))].copy()
    dab["p_final"] = pd.to_numeric(dab["p_final"], errors="coerce")
    dab["hit"] = pd.to_numeric(dab["hit"], errors="coerce")
    slip = dab.groupby("slip_id").agg(joint_p=("p_final", lambda x: float(np.prod(clip01(x)))),
                                      joint_hit=("hit", lambda x: float(np.prod(x))),
                                      nlegs=("hit", "size"), date=("date", "first")).reset_index()
    slip["gap"] = slip["joint_p"] - slip["joint_hit"]
    _, sg = cluster_indices(slip["date"])
    res["dabble_joint_calibration"] = {
        "slips": int(len(slip)), "dates": int(slip["date"].nunique()),
        "mean_joint_p": float(slip["joint_p"].mean()), "realized_joint": float(slip["joint_hit"].mean()),
        "gap": float(slip["gap"].mean()), "gap_date_ci": [round(x, 6) for x in boot_ci(slip["gap"], sg)],
    }

    fp = full[["date", "gid", "model_p", "hit", "ask"]].drop_duplicates().copy()
    fp = fp.sort_values(["date", "gid", "model_p"], ascending=[True, True, False])
    fp["rank"] = fp.groupby(["date", "gid"]).cumcount()
    top3 = fp[fp["rank"] < 3]
    bundle = top3.groupby(["date", "gid"]).agg(
        joint_p=("model_p", lambda x: float(np.prod(clip01(x)))),
        joint_hit=("hit", lambda x: float(np.prod(x))),
        nlegs=("hit", "size")).reset_index()
    bundle["gap"] = bundle["joint_p"] - bundle["joint_hit"]
    _, bg = cluster_indices(bundle["date"])
    res["kalshi_top3_bundle_calibration"] = {
        "bundles": int(len(bundle)), "dates": int(bundle["date"].nunique()),
        "mean_joint_p": float(bundle["joint_p"].mean()), "realized_joint": float(bundle["joint_hit"].mean()),
        "gap": float(bundle["gap"].mean()), "gap_date_ci": [round(x, 6) for x in boot_ci(bundle["gap"], bg)],
    }

    primary = []
    for r in season_cal:
        if r["cell"] != "S2_market_prop_baseline" and np.isfinite(r.get("dbrier_perm_p", np.nan)):
            primary.append((r["cell"], r["dbrier_perm_p"]))
    for r in open_cal:
        if r["cell"] != "D_causal_kalshi_mid_baseline" and "LOOKAHEAD" not in r["cell"] and np.isfinite(r.get("dbrier_perm_p", np.nan)):
            primary.append((r["cell"], r["dbrier_perm_p"]))
    for r in season_roi + causal_roi + full_roi + corr_roi:
        if "baseline" not in r["cell"] and np.isfinite(r.get("perm_p", np.nan)):
            primary.append((r["cell"], r["perm_p"]))
    qbh = bh_adjust([p for _, p in primary])
    qholm = holm_adjust([p for _, p in primary])
    for (name, p), qb, qh in zip(primary, qbh, qholm):
        for lst in (season_cal, open_cal, season_roi, causal_roi, full_roi, corr_roi):
            for r in lst:
                if r["cell"] == name:
                    r["bh_q"] = round(qb, 5)
                    r["holm"] = round(qh, 5)
    res["multiplicity"] = {
        "primary_family_tests": len(primary),
        "bh_q_le_0_05": int(sum(q <= 0.05 for q in qbh)),
        "holm_le_0_05": int(sum(q <= 0.05 for q in qholm)),
        "min_bh_q": round(min(qbh), 5) if qbh else None,
        "min_holm": round(min(qholm), 5) if qholm else None,
    }

    all_roi = season_roi + causal_roi + full_roi + corr_roi
    promo = [r for r in all_roi if r.get("n", 0) >= 50 and r.get("dates", 0) >= 15
             and r.get("date_ci", [1, 0])[0] > 0 and r.get("game_ci", [1, 0])[0] > 0
             and r.get("t_date", 0) >= 3.0 and r.get("bh_q", 1) <= 0.05
             and r.get("holm", 1) <= 0.05 and r.get("horizon") == "executable_kalshi_ask"]
    res["promotion_cells"] = promo
    res["guardrails"] = {
        "sqlite_opened": False, "bets_or_apis": 0, "secrets_read": False,
        "translated_main_fair_rows_used": 0, "synthetic_ask_roi_rows": 0,
        "raw_utc_slice_joins": 0, "et_slate_joins": True,
        "nov28_29_in_fit_or_eval": 0, "max_date_le_2026_12_26": True,
        "maker_roi_claim": False, "maker_fill_simulator_applicable": False,
        "causal_book_open_snapshot_rate": causal_rate,
        "lookahead_close_excluded_from_roi": True,
        "kalshi_fee_formula": "ceil(0.07*p*(1-p))*100 cents",
    }
    res["season_calibration"] = season_cal
    res["season_roi_diagnostic"] = season_roi
    res["runtime_s"] = round(time.time() - t0, 2)
    (OUT_DIR / "gh036_result.json").write_text(json.dumps(res, indent=1, default=str))
    print("WROTE", OUT_DIR / "gh036_result.json", "runtime", res["runtime_s"])


if __name__ == "__main__":
    main()
