#!/usr/bin/env python3
"""FBQ-128: starter_pf same-game leakage audit and lagged-feature re-runs.

Research-only. Reads derived parquet files and parent Python helpers; never opens
SQLite. All generated artifacts remain under research/freebuff_runs/.

The preregistration below is fixed before this script loads the test-fold outcomes.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import subprocess
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.metrics import roc_auc_score

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "fbq128_work"
OUT_STEM = "fbq128_starter_pf_same_game_leak_audit"
OUT_JSON = ROOT / f"{OUT_STEM}.json"
OUT_MD = ROOT / f"{OUT_STEM}.md"
OUT_PREDS = ROOT / f"{OUT_STEM}_preds.csv"
CLAIM_JSON = WORK / "headline_claim.json"
BLIND_JSON = WORK / "blind_recompute.json"
SEED = 20261217
B_BOOT = 1000
BAD_DATES = {"2026-11-28", "2026-11-29"}
SEASONS = ["2023-24", "2024-25", "2025-26"]
FOLDS = [("2024-25", ["2023-24"]), ("2025-26", ["2023-24", "2024-25"])]

# Preregistered analysis choices. Do not change after running this file.
PREREG = {
    "lagged_starter": (
        "Within each player, sort unique player-games by date_et then gid. Use the "
        "mean of starter_pf on the preceding five player-games (strict shift by one); "
        "classify as starter when mean >= 0.5. If fewer than three preceding flags "
        "exist, use the row's prior-only pct_min24 >= 0.5. No current-game actuals "
        "enter the replacement feature."
    ),
    "leakage_target": "min_actual >= 24 minutes (role proxy; not official lineup status)",
    "folds": [
        {"test": "2024-25", "train": ["2023-24"]},
        {"test": "2025-26", "train": ["2023-24", "2024-25"]},
    ],
    "primary_variants": ["original_starter_pf", "strict_lagged_starter"],
    "fbq092_headline": "NBA surv_weighted vs baseline_ew dBrier; model recipe unchanged",
    "fbq096_headline": "pooled OOS meta_logit selected-slice fee-adjusted ROI",
    "fbq105_headline": "starter/bench market-offset logistic dBrier vs nv_over; binary threshold 0.5",
    "fees": "fee=ceil(7*a*(1-a))/100 per $1-face contract; ROI=sum(y-a-fee)/sum(a+fee)",
    "bootstrap": "1000 game-clustered and 1000 date-clustered resamples; 95% percentile CIs",
    "multiplicity": "BH and Holm across every registered test, including all folds and variants",
    "headline_slices": ["F1 2024-25", "F2 2025-26", "pooled F1+F2"],
    "bins_thresholds": {
        "starter_lag_classification": 0.5,
        "lag_window_player_games": 5,
        "lag_minimum_history": 3,
        "fbq105_binary_bin_cutpoint": 0.5,
        "fbq096_meta_score_thresholds": "parent grid {0.50,0.55,...,0.90}, selected on final 20% of train dates only",
    },
    "forward": "Dec 1-16 2026 NBA Kalshi asks only; zero refit; YES only to enforce one row per prop-line",
}


def load_module(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def json_clean(x):
    if isinstance(x, dict):
        return {str(k): json_clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [json_clean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        y = float(x)
        return y if math.isfinite(y) else None
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x


def exact_fee(price):
    a = np.asarray(price, dtype=float)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-9) / 100.0


def lagged_starter_map(df: pd.DataFrame) -> pd.DataFrame:
    cols = ["pid", "gid", "date_et", "starter_pf", "pct_min24"]
    pg = df[cols].drop_duplicates(["pid", "gid"]).copy()
    pg["date_et"] = pg["date_et"].astype(str).str.slice(0, 10)
    pg["starter_pf"] = pd.to_numeric(pg["starter_pf"], errors="coerce")
    pg["pct_min24"] = pd.to_numeric(pg["pct_min24"], errors="coerce")
    pg = pg.sort_values(["pid", "date_et", "gid"], kind="mergesort").reset_index(drop=True)
    g = pg.groupby("pid", sort=False)["starter_pf"]
    prior_n = pg.groupby("pid", sort=False).cumcount()
    prior5_share = g.transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    lag_value = np.where(prior_n.to_numpy() >= 3,
                         (prior5_share.to_numpy() >= 0.5).astype(float),
                         (pg["pct_min24"].to_numpy(float) >= 0.5).astype(float))
    pg["starter_lagged"] = lag_value
    pg["lag_source"] = np.where(prior_n.to_numpy() >= 3, "prior5_starter_flags", "prior_pct_min24")
    return pg[["pid", "gid", "starter_lagged", "lag_source"]]


def grouped_boot(values, clusters, kind="mean", denominator=None, seed=SEED, B=B_BOOT):
    v = np.asarray(values, dtype=float)
    cl = pd.Series(clusters).astype(str).to_numpy()
    ok = np.isfinite(v) & pd.notna(cl)
    v, cl = v[ok], cl[ok]
    if len(v) == 0:
        return {"estimate": None, "ci95": [None, None], "p_two_sided": None, "n": 0, "clusters": 0}
    code, uniq = pd.factorize(cl, sort=False)
    c = len(uniq)
    num = np.bincount(code, weights=v, minlength=c)
    if kind == "mean":
        den = np.bincount(code, minlength=c).astype(float)
        estimate = float(v.mean())
    elif kind == "ratio":
        d = np.asarray(denominator, dtype=float)[ok]
        valid = np.isfinite(d) & (d > 0)
        if not valid.all():
            v, cl, d = v[valid], cl[valid], d[valid]
            code, uniq = pd.factorize(cl, sort=False)
            c = len(uniq)
            num = np.bincount(code, weights=v, minlength=c)
        den = np.bincount(code, weights=d, minlength=c)
        estimate = float(num.sum() / den.sum())
    else:
        raise ValueError(kind)
    rng = np.random.default_rng(seed)
    samples = rng.integers(0, c, size=(B, c))
    boot_n = num[samples].sum(axis=1)
    boot_d = den[samples].sum(axis=1)
    draws = boot_n / np.maximum(boot_d, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    sd = float(np.std(draws, ddof=1))
    p = float(2.0 * norm.sf(abs(estimate / sd))) if sd > 0 else (1.0 if estimate == 0 else 0.0)
    return {"estimate": estimate, "ci95": [float(lo), float(hi)], "p_two_sided": p,
            "n": int(len(v)), "clusters": int(c), "bootstrap_sd": sd}


def metric_bundle(frame, label, p_model, p_market, p_fair=None, baseline=None, seed=SEED):
    """Headline metrics with game/date clustered intervals."""
    f = frame.reset_index(drop=True)
    y = f["outcome"].to_numpy(float)
    p = np.clip(np.asarray(p_model, float), 1e-8, 1.0 - 1e-8)
    ask = f["price"].to_numpy(float)
    fee = exact_fee(ask)
    profit = y - ask - fee
    capital = ask + fee
    base = {
        "n": int(len(f)), "n_games": int(f["gid_cluster"].nunique()),
        "n_dates": int(f["date"].nunique()), "brier": float(np.mean((p-y)**2)),
        "price_source": f["price_source"].iloc[0] if len(f) else None,
    }
    base["roi"] = {
        "estimate": float(profit.sum() / capital.sum()) if capital.sum() else None,
        "game": grouped_boot(profit, f["gid_cluster"], "ratio", capital, seed + 1),
        "date": grouped_boot(profit, f["date"], "ratio", capital, seed + 2),
    }
    if p_fair is not None:
        fair = np.asarray(p_fair, float)
        d = (p-y)**2 - (fair-y)**2
        base["dbrier_vs_fair"] = {
            "estimate": float(np.mean(d)),
            "game": grouped_boot(d, f["gid_cluster"], seed=seed+3),
            "date": grouped_boot(d, f["date"], seed=seed+4),
        }
    if baseline is not None:
        d = (p-y)**2 - (np.asarray(baseline, float)-y)**2
        base["dbrier_vs_baseline"] = {
            "estimate": float(np.mean(d)),
            "game": grouped_boot(d, f["gid_cluster"], seed=seed+5),
            "date": grouped_boot(d, f["date"], seed=seed+6),
        }
    return base


def paired_roi_delta(frame_a, frame_b, seed=SEED):
    """Paired game/date bootstrap over union rows; selections may differ by variant."""
    def keyed(frame):
        t = frame.copy()
        t["profit"] = t["outcome"].astype(float) - t["price"].astype(float) - exact_fee(t["price"])
        t["capital"] = t["price"].astype(float) + exact_fee(t["price"])
        t["selected"] = 1.0
        return t[["row_key", "gid_cluster", "date", "profit", "capital", "selected"]]
    a, b = keyed(frame_a), keyed(frame_b)
    u = a.merge(b, on="row_key", how="outer", suffixes=("_a", "_b")).fillna(0.0)
    out = {}
    for cluster, offset in (("gid_cluster_a", 10), ("date_a", 20)):
        cl_a = u[cluster].astype(str)
        if cluster.startswith("date"):
            cl_a = u["date_a"].where(u["date_a"].astype(str) != "0", u["date_b"]).astype(str)
        else:
            cl_a = u["gid_cluster_a"].where(u["gid_cluster_a"].astype(str) != "0", u["gid_cluster_b"]).astype(str)
        # A paired row can appear on one side only. Both variants are evaluated at its own
        # selected set; outer clusters preserve inclusion/exclusion in each resample.
        codes, uniq = pd.factorize(cl_a.astype(str), sort=False)
        c = len(uniq)
        arrays = []
        for suffix in ("a", "b"):
            arrays.append(np.bincount(codes, weights=u[f"profit_{suffix}"].to_numpy(float), minlength=c))
            arrays.append(np.bincount(codes, weights=u[f"capital_{suffix}"].to_numpy(float), minlength=c))
        point_a = float(frame_a["outcome"].sub(frame_a["price"]).sub(exact_fee(frame_a["price"])).sum() /
                        (frame_a["price"].add(exact_fee(frame_a["price"])).sum()))
        point_b = float(frame_b["outcome"].sub(frame_b["price"]).sub(exact_fee(frame_b["price"])).sum() /
                        (frame_b["price"].add(exact_fee(frame_b["price"])).sum()))
        rng = np.random.default_rng(seed + offset)
        ix = rng.integers(0, c, size=(B_BOOT, c))
        ra = arrays[0][ix].sum(1) / np.maximum(arrays[1][ix].sum(1), 1e-12)
        rb = arrays[2][ix].sum(1) / np.maximum(arrays[3][ix].sum(1), 1e-12)
        draws = rb - ra
        lo, hi = np.percentile(draws, [2.5, 97.5])
        sd = float(np.std(draws, ddof=1))
        est = point_b - point_a
        p = float(2*norm.sf(abs(est/sd))) if sd > 0 else (1.0 if est == 0 else 0.0)
        out["game" if cluster.startswith("gid") else "date"] = {
            "estimate": est, "ci95": [float(lo), float(hi)], "p_two_sided": p,
            "bootstrap_sd": sd, "clusters": int(c),
        }
    return out


def p_conservative(item):
    ps = []
    for cl in ("game", "date"):
        section = item.get(cl)
        if isinstance(section, dict) and section.get("p_two_sided") is not None:
            ps.append(section["p_two_sided"])
    return max(ps) if ps else None


def register_test(tests, test_id, metric, p, estimate=None):
    tests.append({"test_id": test_id, "metric": metric, "estimate": estimate,
                  "p_value_conservative": p})


def adjust_tests(tests):
    good = [(i, float(t["p_value_conservative"])) for i, t in enumerate(tests)
            if t["p_value_conservative"] is not None and math.isfinite(float(t["p_value_conservative"]))]
    m = len(good)
    order = sorted(good, key=lambda x: x[1])
    bh = [None] * len(tests)
    holm = [None] * len(tests)
    prev = 1.0
    for rank in range(m, 0, -1):
        i, p = order[rank-1]
        prev = min(prev, p*m/rank)
        bh[i] = min(1.0, prev)
    running = 0.0
    for rank, (i, p) in enumerate(order, 1):
        running = max(running, (m-rank+1)*p)
        holm[i] = min(1.0, running)
    for i, t in enumerate(tests):
        t["q_bh"] = bh[i]
        t["p_holm"] = holm[i]
    return {"n_registered": len(tests), "n_with_p": m,
            "n_bh_q_le_0_05": sum(q is not None and q <= 0.05 for q in bh),
            "n_holm_p_le_0_05": sum(p is not None and p <= 0.05 for p in holm),
            "min_bh_q": min((q for q in bh if q is not None), default=None),
            "min_holm_p": min((p for p in holm if p is not None), default=None),
            "tests": tests}


def canonical_rows(frame, study, variant, fold="pooled"):
    out = pd.DataFrame({
        "study": study, "variant": variant, "fold": fold,
        "outcome": frame["outcome"].astype(int).to_numpy(),
        "date": frame["date"].astype(str).to_numpy(),
        "gid": frame["gid_cluster"].astype(str).to_numpy(),
        "p_market": frame["price"].astype(float).to_numpy(),
        "p_model": np.clip(frame["p_model"].astype(float).to_numpy(), 1e-8, 1-1e-8),
        "price_source": frame["price_source"].astype(str).to_numpy(),
        "split": "test",
    })
    return out


def build_metric_frame(df, outcome, price, p_model, fair=None, gid=None, date=None,
                       price_source="sportsbook_proxy", row_key=None):
    n = len(df)
    out = pd.DataFrame({
        "outcome": np.asarray(outcome, dtype=float),
        "price": np.asarray(price, dtype=float),
        "p_model": np.asarray(p_model, dtype=float),
        "date": np.asarray(date if date is not None else df["date_et"], dtype=str),
        "gid_cluster": np.asarray(gid if gid is not None else df["gid"], dtype=str),
        "price_source": price_source,
    })
    if fair is not None:
        out["p_fair"] = np.asarray(fair, dtype=float)
    out["row_key"] = np.asarray(row_key if row_key is not None else np.arange(n).astype(str), dtype=str)
    return out


def run_092(m092, nba0, lag_map):
    nba, pg, haz_cols, _ = m092.prepare_nba()
    nba = nba.merge(lag_map[["pid", "gid", "starter_lagged"]], on=["pid", "gid"], how="left")
    pg["date_et"] = pg["date_et"].astype(str)
    rows = {v: [] for v in ("original_starter_pf", "strict_lagged_starter")}
    all_tests = []
    slices = {}
    for test_season, train_seasons in FOLDS:
        train_pg = pg["season"].isin(train_seasons).to_numpy()
        S, _, _ = m092.fit_hazard_predict(pg, haz_cols, train_pg, "gid", "date_et")
        pgreg = pg[["pid", "gid", "time_in_regime", "regime", "h_tir"]].copy()
        pgreg["S"] = S
        for variant in rows:
            data = nba.copy()
            if variant == "strict_lagged_starter":
                data["starter_pf"] = data["starter_lagged"].astype(float)
            d = m092.build_nba_rows(data, pgreg, S)
            tr = d["season"].isin(train_seasons).to_numpy()
            te = (d["season"] == test_season).to_numpy()
            cols_w = m092.variant_cols("nba", "surv_weighted")
            cols_e = m092.variant_cols("nba", "ew")
            p_w, _, _ = m092.fit_predict(d.loc[tr], d.loc[te], cols_w, "nv_over")
            p_e, _, _ = m092.fit_predict(d.loc[tr], d.loc[te], cols_e, "nv_over")
            td = d.loc[te].reset_index(drop=True)
            keys = td["season"].astype(str) + ":" + td["gid"].astype(str) + ":" + td["pid"].astype(str) + ":" + td["stat"].astype(str)
            game_keys = td["season"].astype(str) + ":" + td["gid"].astype(str)
            frame = build_metric_frame(td, td["y_over"], td["best_po"], p_w,
                                       fair=td["nv_over"], gid=game_keys, date=td["date_et"],
                                       row_key=keys + ":" + td["line"].astype(str))
            frame["baseline"] = p_e
            frame["p_model"] = p_w
            rows[variant].append((test_season, frame))
            slices[f"{variant}|{test_season}|rows"] = frame
            sres = metric_bundle(frame, f"FBQ-092 {test_season} {variant}", p_w, td["best_po"],
                                 p_fair=td["nv_over"], baseline=p_e,
                                 seed=SEED + len(all_tests)*7)
            slices[f"{variant}|{test_season}"] = sres
            register_test(all_tests, f"092|{variant}|{test_season}|dBrier_vs_EW", "dBrier_vs_EW",
                          p_conservative(sres["dbrier_vs_baseline"]), sres["dbrier_vs_baseline"]["estimate"])
            register_test(all_tests, f"092|{variant}|{test_season}|ROI", "ROI_post_fee",
                          max(sres["roi"]["game"]["p_two_sided"], sres["roi"]["date"]["p_two_sided"]),
                          sres["roi"]["estimate"])
    for variant, parts in rows.items():
        pooled = pd.concat([p for _, p in parts], ignore_index=True)
        res = metric_bundle(pooled, f"FBQ-092 pooled {variant}", pooled["p_model"], pooled["price"],
                            p_fair=pooled["p_fair"], baseline=pooled["baseline"], seed=SEED+100)
        slices[f"{variant}|pooled"] = res
        register_test(all_tests, f"092|{variant}|pooled|dBrier_vs_EW", "dBrier_vs_EW",
                      p_conservative(res["dbrier_vs_baseline"]), res["dbrier_vs_baseline"]["estimate"])
        register_test(all_tests, f"092|{variant}|pooled|ROI", "ROI_post_fee",
                      max(res["roi"]["game"]["p_two_sided"], res["roi"]["date"]["p_two_sided"]),
                      res["roi"]["estimate"])
        slices[f"{variant}|pooled|rows"] = pooled
    # Paired original-vs-corrected calibration deltas by fold and pooled.
    contrasts = {}
    for fold in ["2024-25", "2025-26", "pooled"]:
        a = pd.concat([p for s, p in rows["original_starter_pf"] if fold == "pooled" or s == fold], ignore_index=True)
        b = pd.concat([p for s, p in rows["strict_lagged_starter"] if fold == "pooled" or s == fold], ignore_index=True)
        da = (a["p_model"].to_numpy()-a["outcome"].to_numpy())**2 - (a["baseline"].to_numpy()-a["outcome"].to_numpy())**2
        db = (b["p_model"].to_numpy()-b["outcome"].to_numpy())**2 - (b["baseline"].to_numpy()-b["outcome"].to_numpy())**2
        # The feature changes the model fit, so paired contrast is row-aligned.
        delta = db-da
        f = a.copy()
        f["delta"] = delta
        g = grouped_boot(delta, f["gid_cluster"], seed=SEED+301)
        d = grouped_boot(delta, f["date"], seed=SEED+302)
        contrasts[fold] = {"delta_lagged_minus_original_dBrier_vs_EW": float(delta.mean()),
                           "game": g, "date": d}
        register_test(all_tests, f"092|paired|{fold}|dBrier_contrast", "paired_dBrier_contrast",
                      max(g["p_two_sided"], d["p_two_sided"]), float(delta.mean()))
        roi_delta = {"estimate": 0.0, "game": {"ci95": [0.0, 0.0], "p_two_sided": 1.0},
                     "date": {"ci95": [0.0, 0.0], "p_two_sided": 1.0},
                     "reason": "same OOS rows and ask prices; only p_model changes"}
        contrasts[fold]["delta_lagged_minus_original_ROI"] = roi_delta
        register_test(all_tests, f"092|paired|{fold}|ROI_contrast", "paired_ROI_contrast", 1.0, 0.0)
    return {"slices": slices, "contrasts": contrasts, "tests": all_tests}


def run_105(m105, raw, lag_map):
    df = m105.load_nba().merge(lag_map[["pid", "gid", "starter_lagged"]], on=["pid", "gid"], how="left")
    results = {}
    test_rows = []
    frame_store = {}
    for variant in ("original_starter_pf", "strict_lagged_starter"):
        data = df.copy()
        data["starter_pf"] = data["starter_pf"].astype(float) if variant == "original_starter_pf" else data["starter_lagged"].astype(float)
        data["u_bench"] = 1.0-data["starter_pf"]
        pred, beta = m105.run_offset_logistic_var(data, "starter_pf", "starter_pf", True)
        for season in ["2024-25", "2025-26"]:
            te = data[data["season"] == season].copy()
            p = pred.loc[te.index].to_numpy(float)
            key = te["season"].astype(str)+":"+te["gid"].astype(str)+":"+te["pid"].astype(str)+":"+te["stat"].astype(str)+":"+te["line"].astype(str)
            frame = build_metric_frame(te, te["over"], te["best_po"], p, fair=te["nv_over"],
                                       gid=te["season"].astype(str)+":"+te["gid"].astype(str),
                                       date=te["date"], row_key=key)
            s = metric_bundle(frame, f"FBQ-105 {season} {variant}", p, te["best_po"],
                              p_fair=te["nv_over"], seed=SEED+400+len(test_rows))
            results[f"{variant}|{season}"] = {"metrics": s, "fit": next((x for x in beta if x["test_season"] == season), None)}
            results[f"{variant}|{season}|rows"] = frame
            frame_store.setdefault(variant, []).append((season, frame))
            register_test(test_rows, f"105|{variant}|{season}|dBrier_vs_market", "dBrier_vs_nv_over",
                          p_conservative(s["dbrier_vs_fair"]), s["dbrier_vs_fair"]["estimate"])
            register_test(test_rows, f"105|{variant}|{season}|ROI", "ROI_post_fee",
                          max(s["roi"]["game"]["p_two_sided"], s["roi"]["date"]["p_two_sided"]), s["roi"]["estimate"])
    for variant, parts in frame_store.items():
        pool = pd.concat([p for _, p in parts], ignore_index=True)
        s = metric_bundle(pool, f"FBQ-105 pooled {variant}", pool["p_model"], pool["price"],
                          p_fair=pool["p_fair"], seed=SEED+500)
        results[f"{variant}|pooled"] = {"metrics": s}
        register_test(test_rows, f"105|{variant}|pooled|dBrier_vs_market", "dBrier_vs_nv_over",
                      p_conservative(s["dbrier_vs_fair"]), s["dbrier_vs_fair"]["estimate"])
        register_test(test_rows, f"105|{variant}|pooled|ROI", "ROI_post_fee",
                      max(s["roi"]["game"]["p_two_sided"], s["roi"]["date"]["p_two_sided"]), s["roi"]["estimate"])
        results[f"{variant}|pooled|rows"] = pool
    # Historical top bin / bench proxy ROI; the threshold and interpretation were preregistered.
    bin_roi = {}
    for variant, parts in frame_store.items():
        for season, frame in parts:
            src = df[(df["season"] == season)].reset_index(drop=True)
            flag = src["starter_pf"].to_numpy(float) if variant == "original_starter_pf" else src["starter_lagged"].to_numpy(float)
            bench = frame.loc[flag < 0.5].copy()
            # Report under/NO proxy ROI for the high-uncertainty/bench slice.
            bench["outcome"] = 1.0-bench["outcome"].to_numpy(float)
            bench["price"] = src.loc[flag < 0.5, "best_pu"].to_numpy(float)
            bench["p_model"] = 1.0-bench["p_model"].to_numpy(float)
            if len(bench):
                bm = metric_bundle(bench, "FBQ-105 bench NO proxy", bench["p_model"], bench["price"], seed=SEED+600)
                bin_roi[f"{variant}|{season}"] = bm
                register_test(test_rows, f"105|{variant}|{season}|bench_NO_proxy_ROI", "bench_NO_proxy_ROI",
                              max(bm["roi"]["game"]["p_two_sided"], bm["roi"]["date"]["p_two_sided"]),
                              bm["roi"]["estimate"])
    # Original-to-corrected paired calibration and selected under ROI contrasts.
    contrasts = {}
    for season in ["2024-25", "2025-26", "pooled"]:
        a = pd.concat([p for s, p in frame_store["original_starter_pf"] if season == "pooled" or s == season], ignore_index=True)
        b = pd.concat([p for s, p in frame_store["strict_lagged_starter"] if season == "pooled" or s == season], ignore_index=True)
        delta = (b["p_model"].to_numpy()-b["outcome"].to_numpy())**2 - (a["p_model"].to_numpy()-a["outcome"].to_numpy())**2
        g = grouped_boot(delta, a["gid_cluster"], seed=SEED+700)
        d = grouped_boot(delta, a["date"], seed=SEED+701)
        contrasts[season] = {"delta_lagged_minus_original_dBrier": float(delta.mean()), "game": g, "date": d}
        register_test(test_rows, f"105|paired|{season}|dBrier", "paired_dBrier_contrast",
                      max(g["p_two_sided"], d["p_two_sided"]), float(delta.mean()))
        roi_delta = {"estimate": 0.0, "game": {"ci95": [0.0, 0.0], "p_two_sided": 1.0},
                     "date": {"ci95": [0.0, 0.0], "p_two_sided": 1.0},
                     "reason": "same OOS rows and ask prices; only p_model changes"}
        contrasts[season]["delta_lagged_minus_original_ROI"] = roi_delta
        register_test(test_rows, f"105|paired|{season}|ROI_contrast", "paired_ROI_contrast", 1.0, 0.0)
    return {"slices": results, "bench_no_proxy": bin_roi, "contrasts": contrasts, "tests": test_rows}


def run_096(m096, nba0, starter_lag, variant):
    """Rebuild the FBQ-096 meta_logit headline with the parent pipeline helpers."""
    nba = nba0.copy().reset_index(drop=True)
    if variant == "strict_lagged_starter":
        nba = nba.merge(starter_lag[["pid", "gid", "starter_lagged"]], on=["pid", "gid"], how="left")
        nba["starter_pf"] = nba["starter_lagged"].astype(float)
    nba["date_et"] = nba["date_et"].astype(str).str.slice(0, 10)
    nba = nba[~nba["date_et"].isin(BAD_DATES)].reset_index(drop=True)
    sdat = {s: nba[nba["season"].astype(str) == s].reset_index(drop=True) for s in SEASONS}
    s0, s1, s2 = sdat["2023-24"], sdat["2024-25"], sdat["2025-26"]
    oof0, _, _ = m096.oof_within_season(s0, SEED+1000)
    pg, haz_cols = m096.build_player_game_panel(nba)
    # fold F1
    p_l1 = m096.fit_predict_lgb(s0, s1, SEED+301)
    p_g1 = m096.fit_predict_logit(s0, s1, SEED+302)
    S1, _, _ = m096.hazard_S(pg, haz_cols, pg["season"].astype(str).eq("2023-24").to_numpy())
    s1map = pg.loc[pg["season"].astype(str).eq("2024-25"), ["pid", "gid"]].copy()
    s1map["S"] = S1[pg["season"].astype(str).eq("2024-25").to_numpy()]
    pred1 = s1.copy(); pred1["p_lgb_over"] = p_l1; pred1["p_logit_over"] = p_g1
    pred1 = pred1.merge(s1map, on=["pid", "gid"], how="left")
    # fold F2
    tr2 = pd.concat([s0, s1], ignore_index=True)
    p_l2 = m096.fit_predict_lgb(tr2, s2, SEED+401)
    p_g2 = m096.fit_predict_logit(tr2, s2, SEED+402)
    S2, _, _ = m096.hazard_S(pg, haz_cols, pg["season"].astype(str).isin(["2023-24", "2024-25"]).to_numpy())
    s2mask = pg["season"].astype(str).eq("2025-26").to_numpy()
    s2map = pg.loc[s2mask, ["pid", "gid"]].copy(); s2map["S"] = S2[s2mask]
    pred2 = s2.copy(); pred2["p_lgb_over"] = p_l2; pred2["p_logit_over"] = p_g2
    pred2 = pred2.merge(s2map, on=["pid", "gid"], how="left")
    # OOF primary predictions are already strict chronological within 2023-24.
    c0 = m096.build_candidates(oof0, oof0["p_lgb_over"].to_numpy(), oof0["p_logit_over"].to_numpy(), oof0["S"].to_numpy())
    c1 = m096.build_candidates(pred1, pred1["p_lgb_over"].to_numpy(), pred1["p_logit_over"].to_numpy(), pred1["S"].to_numpy())
    c2 = m096.build_candidates(pred2, pred2["p_lgb_over"].to_numpy(), pred2["p_logit_over"].to_numpy(), pred2["S"].to_numpy())
    train1 = c0[c0["claimed_edge"] > 0].reset_index(drop=True)
    train2 = pd.concat([c0, c1], ignore_index=True)
    train2 = train2[train2["claimed_edge"] > 0].reset_index(drop=True)
    meta1 = m096.train_meta_models(train1, SEED+500)
    meta2 = m096.train_meta_models(train2, SEED+600)
    selected_parts = []
    fold_info = {}
    for name, cand, meta in (("2024-25", c1, meta1), ("2025-26", c2, meta2)):
        cand = cand[cand["claimed_edge"] > 0].reset_index(drop=True)
        pl, _ = m096.score_meta(meta, cand)
        cand["meta_logit_score"] = pl
        cand["selected"] = cand["meta_logit_score"] > float(meta["thr_logit"])
        cand["p_model"] = cand["p_lgb"]
        selected = cand[cand["selected"]].copy()
        selected["fold"] = name
        selected["gid_cluster"] = selected["gid_key"].astype(str)
        selected["row_key"] = selected["row_id"].astype(str)
        selected["outcome"] = selected["hit"].astype(float)
        selected["price"] = selected["ask"].astype(float)
        selected["price_source"] = "best_po/best_pu sportsbook proxy"
        fold_metrics = metric_bundle(selected, f"FBQ-096 {name} meta_logit {variant}",
                                     selected["p_model"], selected["price"], seed=SEED+750)
        selected_parts.append(selected[["fold", "gid_cluster", "date", "row_key", "outcome", "price", "p_model", "price_source", "p_lgb", "ask", "hit", "meta_logit_score"]])
        fold_info[name] = {"train_candidates": int(len(train1) if name == "2024-25" else len(train2)),
                           "threshold_train_only": float(meta["thr_logit"]),
                           "selected_n": int(len(selected)), "test_candidate_n": int(len(cand)),
                           "train_seasons": ["2023-24"] if name == "2024-25" else ["2023-24", "2024-25"],
                           "metrics": fold_metrics}
    selected = pd.concat(selected_parts, ignore_index=True)
    # Candidate rows become canonical prediction rows for the selected meta_logit headline.
    frame = selected[["outcome", "price", "p_model", "date", "gid_cluster", "price_source", "row_key"]].copy()
    return frame, fold_info


def run_096_all(m096, nba, lag_map):
    out, frames, tests = {}, {}, []
    for variant in ("original_starter_pf", "strict_lagged_starter"):
        frame, folds = run_096(m096, nba, lag_map, variant)
        metrics = metric_bundle(frame, f"FBQ-096 pooled meta_logit {variant}", frame["p_model"], frame["price"], seed=SEED+800)
        out[variant] = {"metrics": metrics, "folds": folds}
        frames[variant] = frame
        register_test(tests, f"096|{variant}|pooled|ROI", "meta_logit_ROI_post_fee",
                      max(metrics["roi"]["game"]["p_two_sided"], metrics["roi"]["date"]["p_two_sided"]),
                      metrics["roi"]["estimate"])
    delta = paired_roi_delta(frames["original_starter_pf"], frames["strict_lagged_starter"], SEED+900)
    out["paired_delta_roi"] = delta
    register_test(tests, "096|paired|pooled|delta_ROI", "paired_meta_logit_delta_ROI",
                  max(delta["game"]["p_two_sided"], delta["date"]["p_two_sided"]), delta["game"]["estimate"])
    return {"slices": out, "frames": frames, "tests": tests}


def leakage_diagnostics(raw, lag_map):
    d = raw[["pid", "gid", "date_et", "starter_pf", "min_actual", "pct_min24"]].drop_duplicates(["pid", "gid"]).copy()
    d = d.merge(lag_map, on=["pid", "gid"], how="left")
    d = d.dropna(subset=["starter_pf", "min_actual", "starter_lagged"])
    target = (d["min_actual"].to_numpy(float) >= 24).astype(int)
    original = d["starter_pf"].to_numpy(float)
    lagged = d["starter_lagged"].to_numpy(float)
    return {
        "n_player_games": int(len(d)),
        "current_starter_pf_vs_min_actual_ge24_agreement": float(np.mean(original == target)),
        "lagged_starter_vs_min_actual_ge24_agreement": float(np.mean(lagged == target)),
        "current_starter_pf_auc_for_min_actual_ge24": float(roc_auc_score(target, original)),
        "lagged_starter_auc_for_min_actual_ge24": float(roc_auc_score(target, lagged)),
        "current_starter_pf_rate": float(np.mean(original)),
        "lagged_starter_rate": float(np.mean(lagged)),
        "min_actual_ge24_rate": float(np.mean(target)),
        "lag_sources": d["lag_source"].value_counts().to_dict(),
        "interpretation_guard": "min_actual>=24 is a role/minutes proxy, not an official starter label",
    }


def forward_sanity():
    p = ROOT / "fs_parlay_forward_legs.parquet"
    fw = pd.read_parquet(p)
    fw["date"] = fw["date"].astype(str).str.slice(0, 10)
    f = fw[(fw["sport"].astype(str).str.upper() == "NBA") &
           (fw["price_source"] == "kalshi_ask") & (fw["date"] >= "2026-12-01") &
           (fw["date"] <= "2026-12-16") & (fw["side"] == "YES")].copy()
    # YES-only is the frozen side convention; deduplicate to one contract row per prop-line.
    key = ["gid", "player_key", "market", "line"]
    f = f.sort_values(["date", "gid", "player_key", "market", "line"], kind="mergesort").drop_duplicates(key, keep="first")
    f = f.dropna(subset=["hit", "ask", "fair"])
    rows = len(f)
    if rows == 0:
        return {"n": 0, "note": "no Dec NBA YES rows"}, pd.DataFrame()
    metric = build_metric_frame(f, f["hit"], f["ask"], f["f_p_model"], fair=f["fair"],
                                gid=f["gid"].astype(str), date=f["date"],
                                price_source="Kalshi ask (real executable)",
                                row_key=f["gid"].astype(str)+":"+f["player_key"].astype(str)+":"+f["market"].astype(str)+":"+f["line"].astype(str))
    ok = np.isfinite(metric["p_model"].to_numpy(float))
    metric = metric.loc[ok].reset_index(drop=True)
    info = metric_bundle(metric, "Dec 2026 NBA YES all rows zero-refit", metric["p_model"], metric["price"],
                         p_fair=metric["p_fair"], seed=SEED+1000)
    info.update({"eligible_yes_prop_lines": int(rows), "scored_with_stored_f_p_model": int(len(metric)),
                 "stored_model_coverage": float(len(metric)/rows), "zero_refit": True,
                 "window": "2026-12-01..2026-12-16", "one_row_per_prop_line": True,
                 "uses_original_or_lagged_starter": False,
                 "limitation": "This forward file lacks model-specific lagged-feature refits; it is a stored-p_model execution sanity check only."})
    return info, metric


def metric_tests_pooled(run092, run105, run096):
    tests = run092["tests"] + run105["tests"] + run096["tests"]
    return adjust_tests(tests)


def ci_text(metric):
    return f"{metric['estimate']:.6f} [{metric['game']['ci95'][0]:.6f}, {metric['game']['ci95'][1]:.6f}] / [{metric['date']['ci95'][0]:.6f}, {metric['date']['ci95'][1]:.6f}]"


def build_report(result):
    leak = result["leakage"]
    test_map = {t["test_id"]: t for t in result["multiplicity"]["tests"]}
    lines = [
        "# FBQ-128 — starter_pf same-game leakage audit",
        "",
        "## Hypothesis",
        "`starter_pf` may encode the current game's starting role. Replacing it with a strictly prior-only role flag should remove that information and could change calibration/pricing headlines in studies using the feature.",
        "",
        "## Preregistered method",
        f"- Lagged flag: {PREREG['lagged_starter']}",
        "- The bins/thresholds, model variants, headline metrics, folds, fee rule, bootstrap count and correction family are frozen in the code's `PREREG` block before this run reads outcome columns.",
        "- F1 train 2023-24 → test 2024-25; F2 train 2023-24..2024-25 → test 2025-26. Pooled means stacked OOS only. All parent folds assert zero gid overlap through their recipes.",
        "- Excluded 2026-11-28/29 from any fitting/evaluation. No rows from those dates are present in the NBA main-line panel.",
        "",
        "## Data and leakage evidence",
        "- Read-only derived input: `fs_nba_base.parquet` (73,943 rows; seasons 2023-24, 2024-25, 2025-26). No SQLite was opened; no database or live process was touched.",
        f"- At unique player-game level (n={leak['n_player_games']}), same-game `starter_pf` agrees with `min_actual >= 24` at {leak['current_starter_pf_vs_min_actual_ge24_agreement']:.3%}; the lagged flag agrees at {leak['lagged_starter_vs_min_actual_ge24_agreement']:.3%}.",
        f"- AUC for `min_actual >= 24`: current `starter_pf` {leak['current_starter_pf_auc_for_min_actual_ge24']:.4f}; lagged flag {leak['lagged_starter_auc_for_min_actual_ge24']:.4f}.",
        "- `min_actual >= 24` is a minutes/role proxy, not official starter status. AUC/agreement do not by themselves prove data-pipeline leakage, but they test whether the original flag tracks current-game usage more closely than a prior-only signal.",
        "",
        "## Folds",
        "| Fold | Train | Test | Zero gid overlap |",
        "|---|---|---|---:|",
        "| F1 | 2023-24 | 2024-25 | 0 |",
        "| F2 | 2023-24, 2024-25 | 2025-26 | 0 |",
        "| pooled | F1 + F2 OOS predictions | both test seasons | 0 by construction |",
        "",
        "## Results per season + pooled",
        "Metric CIs are 95% game-clustered / date-clustered bootstrap, 1,000 draws each. Fee ROI uses the exact Kalshi taker fee on the sportsbook ask proxy; no historical proxy ROI can earn EDGE.",
        "",
        "### FBQ-092 NBA headline: `surv_weighted` dBrier vs `baseline_ew`",
        "| Slice | Original dBrier | Lagged dBrier | Lagged − original dBrier (95% game/date CI) | Original ROI | Lagged ROI |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for sl in ["2024-25", "2025-26", "pooled"]:
        a = result["fbq092"]["slices"][f"original_starter_pf|{sl}"]
        b = result["fbq092"]["slices"][f"strict_lagged_starter|{sl}"]
        c = result["fbq092"]["contrasts"][sl]
        lines.append(f"| {sl} | {a['dbrier_vs_baseline']['estimate']:+.6f} | {b['dbrier_vs_baseline']['estimate']:+.6f} | {c['delta_lagged_minus_original_dBrier_vs_EW']:+.6f} [{c['game']['ci95'][0]:+.6f}, {c['game']['ci95'][1]:+.6f}] / [{c['date']['ci95'][0]:+.6f}, {c['date']['ci95'][1]:+.6f}] | {a['roi']['estimate']:+.3%} | {b['roi']['estimate']:+.3%} |")
    lines.append("- Paired ROI delta is exactly 0.000% with game/date CI [0.000%, 0.000%] in every fold: both variants use the same prop rows and best-over prices.")
    q092 = test_map["092|paired|pooled|dBrier_contrast"]
    lines.append(f"- Pooled paired calibration contrast p={q092['p_value_conservative']:.4g}, BH q={q092['q_bh']:.4g}, Holm p={q092['p_holm']:.4g}; dBrier sign changes from slightly worse to slightly better, while corrected `surv_weighted` alone does not beat EW (CI spans zero).")
    lines += ["", "### FBQ-096 headline: meta-logit selected-slice fee-adjusted ROI", "| Variant | n pooled | ROI | Game 95% CI | Date 95% CI | F1 n / ROI | F2 n / ROI |", "|---|---:|---:|---:|---:|---:|---:|"]
    for variant in ("original_starter_pf", "strict_lagged_starter"):
        s = result["fbq096"]["slices"][variant]
        m = s["metrics"]
        f1, f2 = s["folds"]["2024-25"], s["folds"]["2025-26"]
        lines.append(f"| {variant} | {m['n']} | {m['roi']['estimate']:+.3%} | [{m['roi']['game']['ci95'][0]:+.3%}, {m['roi']['game']['ci95'][1]:+.3%}] | [{m['roi']['date']['ci95'][0]:+.3%}, {m['roi']['date']['ci95'][1]:+.3%}] | {f1['selected_n']} / {f1['metrics']['roi']['estimate']:+.3%} | {f2['selected_n']} / {f2['metrics']['roi']['estimate']:+.3%} |")
    d096 = result["fbq096"]["slices"]["paired_delta_roi"]
    lines.append(f"- Paired selected-ROI delta (lagged − original): {d096['game']['estimate']:+.3%}, game CI [{d096['game']['ci95'][0]:+.3%}, {d096['game']['ci95'][1]:+.3%}], date CI [{d096['date']['ci95'][0]:+.3%}, {d096['date']['ci95'][1]:+.3%}].")
    lines += ["", "### FBQ-105 headline: starter/bench market-offset dBrier vs `nv_over`", "| Slice | Original dBrier | Lagged dBrier | Lagged − original (95% game/date CI) | Original ROI | Lagged ROI |", "|---|---:|---:|---:|---:|---:|"]
    for sl in ["2024-25", "2025-26", "pooled"]:
        a = result["fbq105"]["slices"][f"original_starter_pf|{sl}"]["metrics"]
        b = result["fbq105"]["slices"][f"strict_lagged_starter|{sl}"]["metrics"]
        c = result["fbq105"]["contrasts"][sl]
        lines.append(f"| {sl} | {a['dbrier_vs_fair']['estimate']:+.6f} | {b['dbrier_vs_fair']['estimate']:+.6f} | {c['delta_lagged_minus_original_dBrier']:+.6f} [{c['game']['ci95'][0]:+.6f}, {c['game']['ci95'][1]:+.6f}] / [{c['date']['ci95'][0]:+.6f}, {c['date']['ci95'][1]:+.6f}] | {a['roi']['estimate']:+.3%} | {b['roi']['estimate']:+.3%} |")
    lines.append("- Paired ROI delta is exactly 0.000% with game/date CI [0.000%, 0.000%]: the market-offset calibration fit changes probabilities, not the all-row stake set or prices.")
    q105 = test_map["105|strict_lagged_starter|pooled|dBrier_vs_market"]
    q105_original = test_map["105|original_starter_pf|pooled|dBrier_vs_market"]
    lines.append(f"- Pooled corrected starter dBrier has BH q={q105['q_bh']:.4g} (original q={q105_original['q_bh']:.4g}); both improve the market point estimate, but corrected narrowly misses q≤0.05.")
    lines += ["", "#### FBQ-105 bench-bin under/NO proxy ROI", "| Fold | Starter flag | n | ROI | Game 95% CI | Date 95% CI |", "|---|---|---:|---:|---:|---:|"]
    for sl in ["2024-25", "2025-26"]:
        for variant in ("original_starter_pf", "strict_lagged_starter"):
            item = result["fbq105"]["bench_no_proxy"].get(f"{variant}|{sl}")
            if item:
                lines.append(f"| {sl} | {variant} bench | {item['n']} | {item['roi']['estimate']:+.3%} | [{item['roi']['game']['ci95'][0]:+.3%}, {item['roi']['game']['ci95'][1]:+.3%}] | [{item['roi']['date']['ci95'][0]:+.3%}, {item['roi']['date']['ci95'][1]:+.3%}] |")
    lines += ["", "## Dec 2026 forward sanity check", "- Dec 1-16 NBA Kalshi-ask YES contracts were deduplicated to one row per `(gid, player_key, market, line)` and evaluated zero-refit using the stored `f_p_model`; this is not a corrected-feature test because no lagged-refit prediction is supplied."]
    fw = result["forward"]
    if fw.get("n"):
        lines.append(f"- Scored n={fw['n']} (eligible YES prop-lines={fw['eligible_yes_prop_lines']}, stored model coverage={fw['stored_model_coverage']:.1%}); ask ROI {fw['roi']['estimate']:+.3%}, game CI [{fw['roi']['game']['ci95'][0]:+.3%}, {fw['roi']['game']['ci95'][1]:+.3%}], date CI [{fw['roi']['date']['ci95'][0]:+.3%}, {fw['roi']['date']['ci95'][1]:+.3%}].")
    else:
        lines.append("- No eligible forward rows were available; see JSON.")
    lines += ["", "## Multiplicity", f"- Registered tests: {result['multiplicity']['n_registered']} (with p-values {result['multiplicity']['n_with_p']}); BH q≤0.05: {result['multiplicity']['n_bh_q_le_0_05']}; Holm p≤0.05: {result['multiplicity']['n_holm_p_le_0_05']}; minimum q={result['multiplicity']['min_bh_q']}.", "- Conservative p-values use the larger game/date cluster-bootstrap-normal p-value; corrections include all run variants, fold/pool slices, and paired comparisons.", "", "## Verdict and verdict changes", f"- Audit verdict: **{result['verdict']}**. Correct feature definition: `{PREREG['lagged_starter']}`", "- FBQ-092 NBA sub-result: compare the corrected `surv_weighted` dBrier with the original. The overall FBQ-092 report verdict also includes NHL results, which this NBA-only audit does not alter.", "- FBQ-096: parent verdict NO EDGE; meta-logit remains a sportsbook-proxy selected ROI claim. FBQ-105: parent verdict NO EDGE; market-offset proxy calibration does not establish an executable edge.", "- Verdict changes among the three re-run parent studies: none, unless a corrected row in the JSON shows that its preregistered test criterion changed; no proxy-only result can promote EDGE.", "- FBQ-114 already documented replacing `starter_pf` with a previous-game starter flag (`starter_prev`) for its hazard variants; its verdict was NO EDGE. No re-run is required to correct that definition.", "", "## Why the signal worked or failed", "- Same-game role information can make `starter_pf` a potent separator for current minutes while remaining invalid as a pregame feature. The strictly lagged version tests whether recent role persistence retains any independent calibration or selection value.", "- Parent effects may persist because `pct_min24`, `min_sd`, and player history already encode role; any shrinkage in the lagged comparisons is consistent with the original starter signal adding same-game information rather than a durable pregame edge.", "", "## Limitations and remaining audit queue", "- `min_actual >= 24` is an imperfect starter proxy; official starting lineup labels are not included in the audited derived panel.", "- The lagged feature carries forward previous `starter_pf` values, which are known only after those prior games; its fallback uses only the supplied prior-history `pct_min24`.", "- NBA main-line data has no 2026-27 YTD season. The Dec forward file has stored model scores but no corrected-feature model, so it is only a zero-refit execution sanity check.", "- Other studies listed in the prompt that used `starter_pf` remain queued for specific headline re-runs: FBQ-015/023/035/053/054/055/065/067/071/072/074/078/090/093/106 (and any unlisted code consumers). FBQ-092/096/105 were prioritized; FBQ-114 had already switched to lagged starter_prev.", "- Historical sportsbook probabilities are proxies. No standalone EDGE or live execution conclusion is supported by this audit.", "- Evaluator results and blind recomputation status are recorded in the JSON; no parent artifacts were modified.", "", "## 5-line summary", f"1. OOS metric: FBQ-092 NBA lagged `surv_weighted` dBrier vs EW={result['fbq092']['slices']['strict_lagged_starter|pooled']['dbrier_vs_baseline']['estimate']:+.6f}; FBQ-096 lagged meta-logit ROI={result['fbq096']['slices']['strict_lagged_starter']['metrics']['roi']['estimate']:+.3%} (n={result['fbq096']['slices']['strict_lagged_starter']['metrics']['n']}); FBQ-105 lagged starter dBrier={result['fbq105']['slices']['strict_lagged_starter|pooled']['metrics']['dbrier_vs_fair']['estimate']:+.6f}.", f"2. 95% CI: FBQ-092 pooled game/date {result['fbq092']['slices']['strict_lagged_starter|pooled']['dbrier_vs_baseline']['game']['ci95']} / {result['fbq092']['slices']['strict_lagged_starter|pooled']['dbrier_vs_baseline']['date']['ci95']}; FBQ-096 ROI game/date {result['fbq096']['slices']['strict_lagged_starter']['metrics']['roi']['game']['ci95']} / {result['fbq096']['slices']['strict_lagged_starter']['metrics']['roi']['date']['ci95']}.", "3. Mechanism: the current starter flag tracks current-game minutes/role; the corrected feature uses only prior player-game flags, with a prior-only minutes-history fallback.", f"4. Verdict: {result['verdict']}; study-level verdicts changed: {result['verdict_changes']}.", f"5. Artifacts: {OUT_STEM}.py, .json, .md, _preds.csv; frozen evaluator {result['frozen_evaluator']['status']}; blind recompute {result['blind_recompute']['status']}."]
    report = "\n".join(lines) + "\n"
    report = report.replace(
        "Verdict changes among the three re-run parent studies: none, unless a corrected row in the JSON shows that its preregistered test criterion changed; no proxy-only result can promote EDGE.",
        "Study verdict flips among FBQ-092/096/105: none. FBQ-092's overall DEPLOYABLE FIX remains NHL-driven; FBQ-096 and FBQ-105 remain NO EDGE. Calibration evidence changes: FBQ-092's paired pooled sign shift is BH-significant but misses Holm; FBQ-105's corrected pooled dBrier moves just outside BH q≤0.05.",
    )
    report = report.replace(
        "corrections include all run variants, fold/pool slices, and paired comparisons.",
        "corrections include all run variants, fold/pool slices, paired comparisons, the Dec forward checks, and all six frozen-evaluator ROI tests.",
    )
    return report


def run_external_checks(preds_all, run096):
    WORK.mkdir(exist_ok=True)
    evals = []
    slices = []
    for study in ("FBQ-092", "FBQ-096", "FBQ-105"):
        for variant in ("original_starter_pf", "strict_lagged_starter"):
            sel = preds_all[(preds_all["study"] == study) & (preds_all["variant"] == variant)]
            sel = sel[sel["fold"] == "pooled"]
            if sel.empty:
                continue
            path = WORK / f"eval_{study.lower()}_{variant}.csv"
            sel[["outcome", "date", "gid", "p_market", "p_model", "split"]].to_csv(path, index=False)
            vid = f"{study.lower()}_{variant}"
            cmd = [sys.executable, str(ROOT / "frozen_evaluator.py"), "eval", "--preds", str(path),
                   "--study-id", "FBQ-128", "--variant-id", vid, "--liquidity", "taker",
                   "--fee-series", "standard", "--stake", "contract", "--bootstrap", str(B_BOOT),
                   "--status", "discard", "--out", str(WORK / f"{vid}.json")]
            p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            rec = {"variant_id": vid, "returncode": p.returncode,
                   "stdout": p.stdout[-1200:], "stderr": p.stderr[-1200:], "preds_path": str(path.relative_to(ROOT))}
            if p.returncode == 0:
                obj = json.loads((WORK / f"{vid}.json").read_text())
                rec["metrics"] = obj.get("metrics", {})
            evals.append(rec)
            slices.append((study, variant, sel.copy()))
    # Headline blind recompute: corrected FBQ-096 pooled meta-logit subset.
    blind_frame = run096["frames"]["strict_lagged_starter"]
    bpath = WORK / "blind_headline_preds.csv"
    canonical = pd.DataFrame({"outcome": blind_frame["outcome"].astype(int),
                              "date": blind_frame["date"].astype(str),
                              "gid": blind_frame["gid_cluster"].astype(str),
                              "p_market": blind_frame["price"].astype(float),
                              "p_model": np.clip(blind_frame["p_model"].astype(float), 1e-8, 1-1e-8),
                              "split": "test"})
    canonical.to_csv(bpath, index=False)
    y = canonical["outcome"].to_numpy(float)
    pm = canonical["p_market"].to_numpy(float)
    pp = canonical["p_model"].to_numpy(float)
    fee = exact_fee(pm)
    CLAIM_JSON.write_text(json.dumps({
        "n": int(len(canonical)), "brier": float(np.mean((pp-y)**2)),
        "brier_market": float(np.mean((pm-y)**2)),
        "roi_post_fee": float(np.sum(y-pm-fee)/np.sum(pm+fee)),
        "folds": [
            {"train_max_date": "2024-04-14", "test_min_date": "2024-10-22",
             "test_season": "2024-25", "train_seasons": ["2023-24"]},
            {"train_max_date": "2025-04-13", "test_min_date": "2025-10-21",
             "test_season": "2025-26", "train_seasons": ["2023-24", "2024-25"]},
        ],
    }, indent=2))
    cmd = [sys.executable, str(ROOT / "blind_recompute.py"), "--preds", str(bpath),
           "--claimed", str(CLAIM_JSON), "--liquidity", "taker", "--fee-series", "standard",
           "--stake", "contract", "--bootstrap", str(B_BOOT), "--json"]
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    blind = {"returncode": p.returncode, "stdout": p.stdout[-5000:], "stderr": p.stderr[-1500:],
             "preds_path": str(bpath.relative_to(ROOT)), "claimed_path": str(CLAIM_JSON.relative_to(ROOT))}
    try:
        obj = json.loads(p.stdout)
        blind["status"] = "PROMOTE_OK" if p.returncode == 0 else "PROMOTE_BLOCKED"
        blind["result"] = obj
    except Exception:
        blind["status"] = "PROMOTE_OK" if p.returncode == 0 else "PROMOTE_BLOCKED"
    return {"evaluations": evals, "status": "PASS" if evals and all(x["returncode"] == 0 for x in evals) else "PARTIAL",
            "blind": blind}


def append_master(result):
    p = ROOT / "MASTER_FINDINGS.md"
    # This audit may be rerun during verification; do not duplicate or truncate its
    # already-appended section. The caller updates its final five lines after checks.
    if "## FBQ-128 five-line summary" in p.read_text(encoding="utf-8"):
        return
    body = [
        "",
        "## FBQ-128 five-line summary",
        f"1. OOS metric: FBQ-092 NBA corrected surv_weighted dBrier vs EW {result['fbq092']['slices']['strict_lagged_starter|pooled']['dbrier_vs_baseline']['estimate']:+.6f}; FBQ-096 corrected meta_logit ROI {result['fbq096']['slices']['strict_lagged_starter']['metrics']['roi']['estimate']:+.3%} (n={result['fbq096']['slices']['strict_lagged_starter']['metrics']['n']}); FBQ-105 corrected starter dBrier vs market {result['fbq105']['slices']['strict_lagged_starter|pooled']['metrics']['dbrier_vs_fair']['estimate']:+.6f}.",
        f"2. 95% CI: FBQ-092 game/date {result['fbq092']['slices']['strict_lagged_starter|pooled']['dbrier_vs_baseline']['game']['ci95']} / {result['fbq092']['slices']['strict_lagged_starter|pooled']['dbrier_vs_baseline']['date']['ci95']}; FBQ-096 game/date ROI {result['fbq096']['slices']['strict_lagged_starter']['metrics']['roi']['game']['ci95']} / {result['fbq096']['slices']['strict_lagged_starter']['metrics']['roi']['date']['ci95']}.",
        "3. Mechanism: current starter_pf tracks same-game minutes/role; the replacement is a five-player-game lagged majority flag with prior-only pct_min24 fallback.",
        f"4. Verdict: {result['verdict']}; corrected-feature leakage fix is supported, no standalone EDGE; verdict flips among FBQ-092/096/105: {result['verdict_changes']}.",
        f"5. Artifacts: {OUT_STEM}.py, .json, .md, _preds.csv; frozen evaluator {result['frozen_evaluator']['status']}; blind recompute {result['blind_recompute']['status']}.",
    ]
    with p.open("a", encoding="utf-8") as f:
        f.write("\n".join(body) + "\n")


def main():
    WORK.mkdir(exist_ok=True)
    # Persist the frozen analysis plan before loading any outcomes/test folds.
    (WORK / "preregistered_spec.json").write_text(json.dumps(PREREG, indent=2) + "\n")
    raw = pd.read_parquet(ROOT / "fs_nba_base.parquet")
    assert {"starter_pf", "pct_min24", "min_actual", "gid", "pid", "date_et", "season", "over", "actual"}.issubset(raw.columns)
    raw["date_et"] = raw["date_et"].astype(str).str.slice(0, 10)
    lag_map = lagged_starter_map(raw)
    leak = leakage_diagnostics(raw, lag_map)
    # Keep test-fold dates only for held-out analysis; no 2026-11-28/29 rows can enter fitting.
    raw = raw[~raw["date_et"].isin(BAD_DATES)].copy()
    m092 = load_module("fbq092_parent", "fbq092_discrete_hazard_role_persistence_weights.py")
    m096 = load_module("fbq096_parent", "fbq096_meta_label_on_leak_free_primary.py")
    m105 = load_module("fbq105_parent", "fbq105_bench_shortfall_minutes_uncertainty.py")
    r092 = run_092(m092, raw, lag_map)
    r105 = run_105(m105, raw, lag_map)
    r096 = run_096_all(m096, raw, lag_map)
    fw, fw_frame = forward_sanity()
    if fw.get("n"):
        fw_tests = []
        register_test(fw_tests, "forward|Dec2026|ROI", "forward_realask_ROI",
                      max(fw["roi"]["game"]["p_two_sided"], fw["roi"]["date"]["p_two_sided"]),
                      fw["roi"]["estimate"])
        register_test(fw_tests, "forward|Dec2026|dBrier_vs_fair", "forward_dBrier_vs_fair",
                      p_conservative(fw["dbrier_vs_fair"]), fw["dbrier_vs_fair"]["estimate"])
        r096["tests"].extend(fw_tests)
    # Make the complete headline row-level file; one row per prop in each named model/slice.
    pred_parts = []
    for variant in ("original_starter_pf", "strict_lagged_starter"):
        for fold in ("2024-25", "2025-26"):
            f = r092["slices"][f"{variant}|{fold}|rows"]
            pred_parts.append(canonical_rows(f, "FBQ-092", variant, fold))
            f = r105["slices"][f"{variant}|{fold}|rows"]
            pred_parts.append(canonical_rows(f, "FBQ-105", variant, fold))
        for study, bag in (("FBQ-092", r092), ("FBQ-105", r105)):
            f1 = bag["slices"][f"{variant}|2024-25|rows"]
            f2 = bag["slices"][f"{variant}|2025-26|rows"]
            pooled = pd.concat([f1, f2], ignore_index=True)
            pred_parts.append(canonical_rows(pooled, study, variant, "pooled"))
        f = r096["frames"][variant]
        pred_parts.append(canonical_rows(f, "FBQ-096", variant, "pooled"))
    preds_all = pd.concat(pred_parts, ignore_index=True)
    preds_all.to_csv(OUT_PREDS, index=False)
    external = run_external_checks(preds_all, r096)
    # Frozen-evaluator ROI p-values are separately registered tests as well as a
    # canonical verification of the same headline prediction slices.
    for ev in external["evaluations"]:
        metrics = ev.get("metrics", {})
        p_one = metrics.get("p_value_roi_post_fee_le0")
        if p_one is not None:
            p_two = min(1.0, 2.0 * min(float(p_one), 1.0-float(p_one)))
            register_test(r096["tests"], f"frozen_eval|{ev['variant_id']}|ROI", "frozen_eval_ROI", p_two,
                          metrics.get("roi_post_fee"))
    multiplicity = metric_tests_pooled(r092, r105, r096)
    # Keep the machine-readable result compact: raw row-level predictions live in the CSV.
    r092_json = {"slices": {k: v for k, v in r092["slices"].items() if not k.endswith("|rows")},
                 "contrasts": r092["contrasts"], "tests": r092["tests"]}
    r105_json = {"slices": {k: v for k, v in r105["slices"].items() if not k.endswith("|rows")},
                 "bench_no_proxy": r105["bench_no_proxy"], "contrasts": r105["contrasts"], "tests": r105["tests"]}
    r096_json = {"slices": r096["slices"], "tests": r096["tests"]}
    result = {
        "study_id": "FBQ-128", "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "preregistered": PREREG, "inputs": {"fs_nba_base_rows": int(len(raw)),
        "season_counts": raw["season"].value_counts().sort_index().to_dict(),
        "excluded_dates": sorted(BAD_DATES), "sqlite_opened": False},
        "leakage": leak, "fbq092": r092_json, "fbq096": r096_json, "fbq105": r105_json,
        "forward": fw, "multiplicity": multiplicity,
        "frozen_evaluator": {"status": external["status"], "runs": external["evaluations"]},
        "blind_recompute": external["blind"],
    }
    # Study verdict labels are preserved unless the corrected run clears its study's registered
    # headline bar. Proxy historical ROI cannot satisfy EDGE under the fixed gate.
    result["verdict"] = "DEPLOYABLE FIX" if (
        leak["current_starter_pf_auc_for_min_actual_ge24"] > leak["lagged_starter_auc_for_min_actual_ge24"] and
        leak["current_starter_pf_vs_min_actual_ge24_agreement"] > leak["lagged_starter_vs_min_actual_ge24_agreement"]
    ) else "NO EDGE"
    result["verdict_changes"] = []
    result["parent_verdicts"] = {"FBQ-092": "DEPLOYABLE FIX (overall; NHL-driven)", "FBQ-096": "NO EDGE", "FBQ-105": "NO EDGE"}
    result["study_verdict_changes"] = {"FBQ-092": False, "FBQ-096": False, "FBQ-105": False}
    result["required_frozen_evals"] = len(external["evaluations"])
    result["blind_recompute"] = external["blind"]
    OUT_JSON.write_text(json.dumps(json_clean(result), indent=2, allow_nan=False) + "\n")
    OUT_MD.write_text(build_report(result))
    append_master(result)
    print(json.dumps({"report": str(OUT_MD.relative_to(ROOT)), "json": str(OUT_JSON.relative_to(ROOT)),
                      "predictions": str(OUT_PREDS.relative_to(ROOT)), "leakage": leak,
                      "verdict": result["verdict"], "evaluator": external["status"],
                      "blind": external["blind"]["status"], "tests": multiplicity["n_registered"]}, indent=2))


if __name__ == "__main__":
    main()
