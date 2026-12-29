#!/usr/bin/env python3
"""FBQ-127: NHL environment regime -- close_tot x opponent shot suppression.

Pre-registration (fixed before scoring test seasons)
----------------------------------------------------
Data: research/freebuff_runs/fs_nhl_contracts_features.parquet (14,298 main-line
NHL player_points / player_shots_on_goal contracts, seasons 2023-24 .. 2026-27 YTD).
Target: y = 1 if actual >= k (over hit); under hit = 1 - y. market_p is the
vig-free consensus P(over). Residual reported as under residual = market_p - y
(positive = unders underpriced).

Bins (fit on TRAINING seasons only, applied unchanged to test):
  * close_tot tercile: natural ordered levels present in training (3 levels:
    5.5 -> bin 0 "low total", 6.0 -> bin 1, 6.5 -> bin 2).
  * opp_team_sog_a10 tercile: 33.3% / 66.7% quantile cut-points of training
    rows; bin 0 = lowest opp_team_sog_a10 ("shot-suppressing opponent").
  * Primary pre-registered cell: close_bin == 0 AND sog_bin == 0
    ("low-total x suppressor").

Folds (strict walk-forward by season, zero gid overlap):
  F1 train 2023-24 -> test 2024-25
  F2 train 2023-24..2024-25 -> test 2025-26
  F3 train 2023-24..2025-26 -> test 2026-27 YTD (2026-10-07..2026-10-20)
  Rows dated 2026-11-28/29 excluded from all fitting/evaluation.
  Pooled OOS = stacked test-season predictions of F1+F2+F3.

Pre-registered variants / tests (all counted in multiplicity):
  * Cell under-residual and under proxy ROI post-fee (proxy ask = 1/under_decimal,
    exact Kalshi taker fee ceil(7*a*(1-a)*100)/100 per $1 contract) for:
      primary (low-total x suppressor), stat splits (sog / points),
      close<=mid x suppressor, suppressor-only, low-total-only, all-rows under.
  * Offset logistic (offset = logit(market_p)) on training rows only:
      M0 offset-only (intercept recalibration)
      M1 offset + standardized close_tot + standardized opp_team_sog_a10 (primary)
      M2 offset + primary-cell indicator
      M3 offset + standardized close_tot + standardized opp_team_sog_a10 + interaction
    OOS dLogLoss for M1, M2, M3 vs M0 per season and pooled.
Bootstrap: 1,000 game-clustered and 1,000 date-clustered draws per headline metric.
BH and Holm over every registered test.
Forward secondary check: fs_parlay_forward_legs.parquet NHL Dec 1-16 2026
real kalshi_ask rows, zero refit. No forward SOG market exists and the forward
file has no close_tot / opp_team_sog_a10 fields and zero gid overlap, so the
regime join is not evaluable; reported as such.
"""
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

OUT = Path(__file__).resolve().parent
DATA = OUT / "fs_nhl_contracts_features.parquet"
FORWARD = OUT / "fs_parlay_forward_legs.parquet"
REPORT = OUT / "fbq127_nhl_opponent_shot_suppression_total_regime.md"
JSON_OUT = OUT / "fbq127_nhl_opponent_shot_suppression_total_regime.json"
PREDS_OUT = OUT / "fbq127_nhl_opponent_shot_suppression_total_regime_preds.csv"
WORK = OUT / "fbq127_work"
EVAL_DIR = WORK / "eval"
WORK.mkdir(exist_ok=True)
EVAL_DIR.mkdir(exist_ok=True)

SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]
TEST_SEASONS = ["2024-25", "2025-26", "2026-27"]
EXCLUDE_PREFIX = ("2026-11-28", "2026-11-29")
B = 1000
EPS = 1e-6
RNG = np.random.default_rng(1272026)
STUDY_ID = "FBQ-127"


# --------------------------------------------------------------------------- helpers
def fee_per_dollar(a):
    a = np.asarray(a, dtype=float)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-9) / 100.0


def cluster_boot_stats(num, den, clusters, B=B):
    """Cluster bootstrap draws of sum(num)/sum(den). Returns array of stats."""
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = len(uniq)
    if C == 0:
        return np.array([])
    num_g = np.bincount(codes, weights=num, minlength=C)
    den_g = np.bincount(codes, weights=den, minlength=C)
    w = np.zeros((B, C), dtype=float)
    for b in range(B):
        idx = RNG.integers(0, C, C)
        w[b] = np.bincount(idx, minlength=C)
    num_s = w @ num_g
    den_s = w @ den_g
    with np.errstate(divide="ignore", invalid="ignore"):
        stats = np.where(den_s > 0, num_s / den_s, np.nan)
    return stats[np.isfinite(stats)]


def ci_and_p(num, den, gid, date, direction):
    """direction '>0' -> p = P(stat<=0); '<0' -> p = P(stat>=0)."""
    out = {}
    stats_g = cluster_boot_stats(num, den, gid, B)
    stats_d = cluster_boot_stats(num, den, date, B)
    for tag, st in (("game", stats_g), ("date", stats_d)):
        if len(st) == 0:
            out[f"{tag}_ci"] = [None, None]
            out[f"{tag}_p"] = None
            continue
        out[f"{tag}_ci"] = [float(np.quantile(st, 0.025)), float(np.quantile(st, 0.975))]
        if direction == ">0":
            p = (float(np.sum(st <= 0)) + 1.0) / (len(st) + 1.0)
        else:
            p = (float(np.sum(st >= 0)) + 1.0) / (len(st) + 1.0)
        out[f"{tag}_p"] = p
    pg, pd_ = out.get("game_p"), out.get("date_p")
    out["p_value"] = max([x for x in (pg, pd_) if x is not None]) if (pg is not None or pd_ is not None) else None
    return out


def bh_holm(pvals):
    p = np.asarray([np.nan if v is None else float(v) for v in pvals], float)
    ok = np.isfinite(p)
    m = int(ok.sum())
    q = np.full(len(p), np.nan)
    h = np.full(len(p), np.nan)
    if m == 0:
        return [None] * len(p), [None] * len(p)
    idx = np.where(ok)[0]
    order = idx[np.argsort(p[idx])]
    ps = p[order]
    qs = np.minimum.accumulate((ps * m / np.arange(1, m + 1))[::-1])[::-1]
    qs = np.minimum(qs, 1.0)
    hs = np.maximum.accumulate(np.minimum(1.0, ps * (m - np.arange(m))))
    q[order] = qs
    h[order] = hs
    return [None if not np.isfinite(v) else float(v) for v in q], \
           [None if not np.isfinite(v) else float(v) for v in h]


def fit_bins(tr):
    levels = sorted(tr.close_tot.unique().tolist())
    lvl_map = {float(v): i for i, v in enumerate(levels)}
    cuts = np.quantile(tr.opp_team_sog_a10.to_numpy(float), [1.0 / 3.0, 2.0 / 3.0])
    return {"close_levels": [float(x) for x in levels], "close_map": lvl_map,
            "sog_cuts": [float(cuts[0]), float(cuts[1])]}


def apply_bins(df, bins):
    lv = np.asarray(sorted(bins["close_levels"]), float)
    ct = df.close_tot.to_numpy(float)
    ix = np.searchsorted(lv, ct, side="right") - 1
    cb = np.clip(ix, 0, len(lv) - 1).astype(int)
    sog = df.opp_team_sog_a10.to_numpy(float)
    sb = np.where(sog <= bins["sog_cuts"][0], 0, np.where(sog <= bins["sog_cuts"][1], 1, 2))
    out = df.copy()
    out["close_bin"] = cb
    out["sog_bin"] = sb.astype(int)
    out["cell"] = ((out.close_bin == 0) & (out.sog_bin == 0)).astype(int)
    return out


def fit_offset_logit(X, y, offset):
    """Logistic regression with fixed offset logit(market_p). Returns params and diagnostics."""
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    off = np.asarray(offset, float)
    n, k = X.shape

    def nll(beta):
        z = np.clip(X @ beta + off, -30, 30)
        p = expit(z)
        ll = y * np.log(p + 1e-12) + (1 - y) * np.log(1 - p + 1e-12)
        return float(-np.sum(ll) / n)

    def grad(beta):
        z = np.clip(X @ beta + off, -30, 30)
        p = expit(z)
        return X.T @ (p - y) / n

    res = minimize(nll, np.zeros(k), jac=grad, method="L-BFGS-B",
                   options={"maxiter": 1000, "ftol": 1e-12})
    return {"beta": res.x, "success": bool(res.success), "message": str(res.message),
            "nll": float(res.fun), "nit": int(res.nit)}


def predict_offset_logit(beta, X, offset):
    z = np.clip(np.asarray(X, float) @ np.asarray(beta, float) + np.asarray(offset, float), -30, 30)
    return np.clip(expit(z), 1e-6, 1 - 1e-6)


def logloss_per_row(y, p):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier_per_row(y, p):
    return (np.asarray(y, float) - np.asarray(p, float)) ** 2


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    return o


# --------------------------------------------------------------------------- main
def main():
    d_all = pd.read_parquet(DATA)
    d_all["date"] = d_all["date"].astype(str)
    excl = d_all.date.str.startswith(EXCLUDE_PREFIX)
    n_excl = int(excl.sum())
    d = d_all[~excl].copy()
    d["y"] = d["y"].astype(float)
    d["market_p"] = d["market_p"].astype(float)
    # sanity: provided outcome y is over hit
    assert ((d.y.astype(int)) == (d.actual >= d.k).astype(int)).all()
    d["logit_market"] = np.log(d.market_p / (1.0 - d.market_p))
    d["a_under"] = 1.0 / d.under_decimal.astype(float)
    d["a_over"] = 1.0 / d.over_decimal.astype(float)
    d["under_hit"] = 1.0 - d.y
    d = d.sort_values(["date", "gid", "pid", "stat"]).reset_index(drop=True)

    seasons_used = {s: int((d.season == s).sum()) for s in SEASONS}
    stat_seasons = d.groupby(["season", "stat"]).size().to_dict()
    stat_seasons = {f"{k[0]}|{k[1]}": int(v) for k, v in stat_seasons.items()}

    folds_info = []
    pred_parts = []
    bin_defs = []
    fit_diags = []

    for ti in range(1, len(SEASONS)):
        train_seasons = SEASONS[:ti]
        test_season = SEASONS[ti]
        tr = d[d.season.isin(train_seasons)].copy()
        te = d[d.season == test_season].copy()
        assert len(set(tr.gid.astype(str)) & set(te.gid.astype(str))) == 0
        assert tr.date.max() < te.date.min()

        bins = fit_bins(tr)
        trb = apply_bins(tr, bins)
        teb = apply_bins(te, bins)
        bin_defs.append({"fold": test_season, "train_seasons": train_seasons, **bins,
                         "train_close_counts": {str(k): int(v) for k, v in trb.close_bin.value_counts().sort_index().items()},
                         "train_sog_counts": {str(k): int(v) for k, v in trb.sog_bin.value_counts().sort_index().items()},
                         "train_cell_n": int(trb.cell.sum()), "test_cell_n": int(teb.cell.sum())})

        cm = float(tr.close_tot.mean())
        cs = float(tr.close_tot.std()) or 1.0
        sm = float(tr.opp_team_sog_a10.mean())
        ss = float(tr.opp_team_sog_a10.std()) or 1.0

        def feats(dfx):
            zc = (dfx.close_tot.to_numpy(float) - cm) / cs
            zs = (dfx.opp_team_sog_a10.to_numpy(float) - sm) / ss
            cell = dfx.cell.to_numpy(float)
            return {
                "M0": np.ones((len(dfx), 1)),
                "M1": np.column_stack([np.ones(len(dfx)), zc, zs]),
                "M2": np.column_stack([np.ones(len(dfx)), cell]),
                "M3": np.column_stack([np.ones(len(dfx)), zc, zs, zc * zs]),
            }

        Xtr = feats(trb)
        Xte = feats(teb)
        ytr = trb.y.to_numpy(float)
        off_tr = trb.logit_market.to_numpy(float)
        off_te = teb.logit_market.to_numpy(float)
        teb = teb.copy()
        teb["fold"] = test_season
        model_names = ["M0", "M1", "M2", "M3"]
        for mn in model_names:
            fit = fit_offset_logit(Xtr[mn], ytr, off_tr)
            teb[f"p_{mn}"] = predict_offset_logit(fit["beta"], Xte[mn], off_te)
            fit_diags.append({"fold": test_season, "model": mn, "n_train": int(len(trb)),
                              "beta": [float(b) for b in fit["beta"]],
                              "success": fit["success"], "message": fit["message"],
                              "nll": fit["nll"], "nit": fit["nit"]})
        pred_parts.append(teb)
        folds_info.append({"fold": f"F{ti}", "train_seasons": train_seasons, "test_season": test_season,
                           "n_train": int(len(tr)), "n_test": int(len(te)),
                           "n_train_games": int(tr.gid.nunique()), "n_test_games": int(te.gid.nunique()),
                           "n_test_dates": int(te.date.nunique()),
                           "train_max_date": str(tr.date.max()), "test_min_date": str(te.date.min()),
                           "test_max_date": str(te.date.max()),
                           "gid_overlap": 0,
                           "train_cell_n": int(trb.cell.sum()), "test_cell_n": int(teb.cell.sum())})

    allp = pd.concat(pred_parts, ignore_index=True)
    allp["date"] = allp["date"].astype(str)

    # ---------------- evaluations
    tests = []

    def register(name, slice_name, definition, stat_name, n, point, ci, extra=None):
        row = {"test": name, "slice": slice_name, "definition": definition,
               "statistic": stat_name, "n": int(n), "estimate": float(point),
               "game_ci": ci.get("game_ci"), "date_ci": ci.get("date_ci"),
               "p_game": ci.get("game_p"), "p_date": ci.get("date_p"),
               "p_value": ci.get("p_value")}
        if extra:
            row.update(extra)
        tests.append(row)
        return row

    slices = [(s, allp[allp.fold == s]) for s in TEST_SEASONS] + [("pooled", allp)]

    defs = [
        ("primary_lowtot_suppressor", lambda x: x.cell == 1),
        ("stat_sog_lowtot_suppressor", lambda x: (x.cell == 1) & (x.stat == "sog")),
        ("stat_points_lowtot_suppressor", lambda x: (x.cell == 1) & (x.stat == "points")),
        ("lowtot_or_mid_suppressor", lambda x: (x.close_bin <= 1) & (x.sog_bin == 0)),
        ("suppressor_only", lambda x: x.sog_bin == 0),
        ("lowtot_only", lambda x: x.close_bin == 0),
    ]

    cell_results = []
    for sl_name, df in slices:
        for def_name, fn in defs:
            sub = df[fn(df)].copy()
            if len(sub) == 0:
                cell_results.append({"slice": sl_name, "definition": def_name, "n": 0})
                continue
            # Under residual = market_p - y (positive = unders underpriced)
            ur = (sub.market_p - sub.y).to_numpy(float)
            ones = np.ones(len(sub))
            ci_res = ci_and_p(ur, ones, sub.gid.to_numpy(), sub.date.to_numpy(), ">0")
            # Proxy ROI on under side at vig-inclusive proxy ask = 1/under_decimal
            a = sub.a_under.to_numpy(float)
            fee = fee_per_dollar(a)
            u = sub.under_hit.to_numpy(float)
            net = u - a - fee
            cap = a + fee
            roi = float(net.sum() / cap.sum()) if cap.sum() > 0 else None
            ci_roi = ci_and_p(net, cap, sub.gid.to_numpy(), sub.date.to_numpy(), ">0")
            pre_net = u - a
            pre_roi = float(pre_net.sum() / a.sum()) if a.sum() > 0 else None
            mean_over_res = float(sub.y.mean() - sub.market_p.mean())
            mean_under_hit = float(u.mean())
            mean_market_under = float((1.0 - sub.market_p).mean())  # fair over prob -> fair under
            rec = {"slice": sl_name, "definition": def_name, "n": int(len(sub)),
                   "n_games": int(sub.gid.nunique()), "n_dates": int(sub.date.nunique()),
                   "under_residual": float(ur.mean()), "over_residual": mean_over_res,
                   "under_resid_game_ci": ci_res["game_ci"], "under_resid_date_ci": ci_res["date_ci"],
                   "under_resid_p_game": ci_res["game_p"], "under_resid_p_date": ci_res["date_p"],
                   "under_resid_p_value": ci_res["p_value"],
                   "under_hit_rate": mean_under_hit, "market_under_fair": mean_market_under,
                   "proxy_under_ask_mean": float(a.mean()),
                   "proxy_roi_pre_fee": pre_roi,
                   "proxy_roi_post_fee": roi,
                   "proxy_roi_game_ci": ci_roi["game_ci"], "proxy_roi_date_ci": ci_roi["date_ci"],
                   "proxy_roi_p_game": ci_roi["game_p"], "proxy_roi_p_date": ci_roi["date_p"],
                   "proxy_roi_p_value": ci_roi["p_value"],
                   "proxy_roi_n": int(len(sub))}
            cell_results.append(rec)
            register(f"cell:{sl_name}:{def_name}:under_residual", sl_name, def_name,
                     "under_residual", len(sub), float(ur.mean()), ci_res)
            register(f"cell:{sl_name}:{def_name}:proxy_roi_post_fee", sl_name, def_name,
                     "proxy_roi_post_fee", len(sub), roi if roi is not None else 0.0, ci_roi,
                     extra={"proxy": True})

    # marginal all-rows under ROI and residual (counts in multiplicity too)
    all_under_results = []
    for sl_name, df in slices:
        ur = (df.market_p - df.y).to_numpy(float)
        ones = np.ones(len(df))
        ci_res = ci_and_p(ur, ones, df.gid.to_numpy(), df.date.to_numpy(), ">0")
        a = df.a_under.to_numpy(float)
        fee = fee_per_dollar(a)
        u = df.under_hit.to_numpy(float)
        net = u - a - fee
        cap = a + fee
        roi = float(net.sum() / cap.sum()) if cap.sum() > 0 else None
        ci_roi = ci_and_p(net, cap, df.gid.to_numpy(), df.date.to_numpy(), ">0")
        all_under_results.append({"slice": sl_name, "n": int(len(df)),
                                  "under_residual": float(ur.mean()),
                                  "under_resid_game_ci": ci_res["game_ci"],
                                  "under_resid_date_ci": ci_res["date_ci"],
                                  "under_resid_p_value": ci_res["p_value"],
                                  "proxy_roi_post_fee": roi,
                                  "proxy_roi_game_ci": ci_roi["game_ci"],
                                  "proxy_roi_date_ci": ci_roi["date_ci"],
                                  "proxy_roi_p_value": ci_roi["p_value"]})
        register(f"cell:{sl_name}:all_under:under_residual", sl_name, "all_under",
                 "under_residual", len(df), float(ur.mean()), ci_res)
        register(f"cell:{sl_name}:all_under:proxy_roi_post_fee", sl_name, "all_under",
                 "proxy_roi_post_fee", len(df), roi if roi is not None else 0.0, ci_roi,
                 extra={"proxy": True})

    # offset model dLogLoss vs M0 (negative = model better than offset-only)
    model_results = []
    for sl_name, df in slices:
        y = df.y.to_numpy(float)
        ll0 = logloss_per_row(y, df.p_M0.to_numpy(float))
        br0 = brier_per_row(y, df.p_M0.to_numpy(float))
        mrec = {"slice": sl_name, "n": int(len(df)),
                "log_loss_M0": float(ll0.mean()),
                "brier_M0": float(br0.mean()),
                "market_brier": float(brier_per_row(y, df.market_p.to_numpy(float)).mean()),
                "market_log_loss": float(logloss_per_row(y, df.market_p.to_numpy(float)).mean())}
        for mn in ["M1", "M2", "M3"]:
            pm = df[f"p_{mn}"].to_numpy(float)
            llm = logloss_per_row(y, pm)
            brm = brier_per_row(y, pm)
            diff = llm - ll0
            ci = ci_and_p(diff, np.ones(len(df)), df.gid.to_numpy(), df.date.to_numpy(), "<0")
            bdiff = brm - br0
            ci_b = ci_and_p(bdiff, np.ones(len(df)), df.gid.to_numpy(), df.date.to_numpy(), "<0")
            mrec[f"log_loss_{mn}"] = float(llm.mean())
            mrec[f"brier_{mn}"] = float(brm.mean())
            mrec[f"dlogloss_{mn}_vs_M0"] = float(diff.mean())
            mrec[f"dlogloss_{mn}_game_ci"] = ci["game_ci"]
            mrec[f"dlogloss_{mn}_date_ci"] = ci["date_ci"]
            mrec[f"dlogloss_{mn}_p_value"] = ci["p_value"]
            mrec[f"dbrier_{mn}_vs_M0"] = float(bdiff.mean())
            mrec[f"dbrier_{mn}_game_ci"] = ci_b["game_ci"]
            mrec[f"dbrier_{mn}_date_ci"] = ci_b["date_ci"]
            register(f"offset_model:{sl_name}:{mn}_vs_M0:dlogloss", sl_name, mn,
                     "dlogloss_vs_M0", len(df), float(diff.mean()), ci)
        model_results.append(mrec)

    # multiplicity over every registered test
    pvals = [t["p_value"] for t in tests]
    q, h = bh_holm(pvals)
    for t, qq, hh in zip(tests, q, h):
        t["bh_q"] = qq
        t["holm_p"] = hh
    n_tests = len(tests)
    n_bh_sig = int(sum(1 for t in tests if t["bh_q"] is not None and t["bh_q"] <= 0.05))
    n_holm_sig = int(sum(1 for t in tests if t["holm_p"] is not None and t["holm_p"] <= 0.05))

    # ---------------- sign consistency and primary summary
    prim = {r["slice"]: r for r in cell_results if r.get("definition") == "primary_lowtot_suppressor"}
    season_signs = {s: (prim[s]["under_residual"] > 0) for s in TEST_SEASONS}
    same_sign = len(set(season_signs.values())) == 1
    sign_direction = "positive (unders underpriced)" if all(season_signs.values()) else (
        "negative (unders overpriced)" if not any(season_signs.values()) else "mixed")

    # headline slice decisions: per-season model dlogloss sign
    model_by = {}
    for r in model_results:
        model_by.setdefault(r["slice"], {}).update(r)
    season_m1_sign = {s: np.sign(model_by[s]["dlogloss_M1_vs_M0"]) for s in TEST_SEASONS}

    # ---------------- forward sanity check
    fwd = pd.read_parquet(FORWARD)
    fw = fwd[(fwd.sport.astype(str).str.upper() == "NHL")
             & (fwd.price_source.astype(str) == "kalshi_ask")
             & (fwd.date.astype(str).between("2026-12-01", "2026-12-16"))].copy()
    fw_gid_overlap = len(set(fw.gid.astype(str)) & set(d_all.gid.astype(str)))
    fw_markets = {str(k): int(v) for k, v in fw.market.value_counts().items()}
    fw_has_sog = bool((fw.market.astype(str).str.lower().str.contains("shot|sog")).any())
    fw_joinable = bool(fw_gid_overlap > 0 and (not fw_has_sog is False))
    forward_check = {
        "file": "fs_parlay_forward_legs.parquet",
        "n_nhl_real_ask_dec1_16": int(len(fw)),
        "date_min": str(fw.date.min()) if len(fw) else None,
        "date_max": str(fw.date.max()) if len(fw) else None,
        "markets": fw_markets,
        "has_sog_market": fw_has_sog,
        "gid_overlap_with_contracts": int(fw_gid_overlap),
        "has_close_tot_or_opp_sog_fields": bool(any(c in fw.columns for c in ("close_tot", "opp_team_sog_a10"))),
        "joinable_to_regime_features": bool(fw_gid_overlap > 0),
        "evaluable": False,
        "note": ("Forward NHL Dec 1-16 2026 real-ask rows contain no player_shots_on_goal market, "
                 "no close_tot / opp_team_sog_a10 feature columns, and zero gid overlap with "
                 "fs_nhl_contracts_features (encoded player_key/event ids). Zero-refit regime "
                 "join is therefore not evaluable; f_p_model is not used."),
    }

    # ---------------- canonical predictions + frozen evaluator
    # Headline slice: primary cell, UNDER side, pooled OOS, model M1.
    def write_preds(df_sub, path, side):
        if side == "under":
            out = pd.DataFrame({
                "outcome": (1.0 - df_sub.y.to_numpy(float)).astype(int),
                "date": df_sub.date.astype(str).to_numpy(),
                "gid": df_sub.gid.astype(str).to_numpy(),
                "p_market": df_sub.a_under.to_numpy(float),
                "p_model": np.clip(1.0 - df_sub.p_M1.to_numpy(float), 1e-6, 1 - 1e-6),
            })
        else:
            out = pd.DataFrame({
                "outcome": df_sub.y.to_numpy(float).astype(int),
                "date": df_sub.date.astype(str).to_numpy(),
                "gid": df_sub.gid.astype(str).to_numpy(),
                "p_market": df_sub.a_over.to_numpy(float),
                "p_model": df_sub[f"p_{side}"].to_numpy(float),
            })
        out.to_csv(path, index=False)
        return out

    cell_all = allp[allp.cell == 1].copy()
    variant_files = []
    # cell under variants (M0..M3)
    for mn, vid in [("M0", "cell_under_offset_only_m0"),
                    ("M1", "cell_under_offset_linear_m1"),
                    ("M2", "cell_under_offset_cell_m2"),
                    ("M3", "cell_under_offset_interaction_m3")]:
        dfv = cell_all.copy()
        dfv["p_M1"] = dfv[f"p_{mn}"]
        pth = (PREDS_OUT if mn == "M1" else WORK / f"fbq127_variant_{vid}.csv")
        out = pd.DataFrame({
            "outcome": (1.0 - dfv.y.to_numpy(float)).astype(int),
            "date": dfv.date.astype(str).to_numpy(),
            "gid": dfv.gid.astype(str).to_numpy(),
            "p_market": dfv.a_under.to_numpy(float),
            "p_model": np.clip(1.0 - dfv.p_M1.to_numpy(float), 1e-6, 1 - 1e-6),
        })
        out.to_csv(pth, index=False)
        variant_files.append({"preds": str(pth), "variant_id": vid, "si": "cell_under"})
    # all-OOS over variants (M0..M3)
    for mn, vid in [("M0", "oos_over_offset_only_m0"),
                    ("M1", "oos_over_offset_linear_m1"),
                    ("M2", "oos_over_offset_cell_m2"),
                    ("M3", "oos_over_offset_interaction_m3")]:
        pth = WORK / f"fbq127_variant_{vid}.csv"
        out = pd.DataFrame({
            "outcome": allp.y.to_numpy(float).astype(int),
            "date": allp.date.astype(str).to_numpy(),
            "gid": allp.gid.astype(str).to_numpy(),
            "p_market": allp.a_over.to_numpy(float),
            "p_model": allp[f"p_{mn}"].to_numpy(float),
        })
        out.to_csv(pth, index=False)
        variant_files.append({"preds": str(pth), "variant_id": vid, "si": "oos_over"})

    frozen_results = []
    fe = OUT / "frozen_evaluator.py"
    for vf in variant_files:
        status = "keep" if vf["variant_id"] == "cell_under_offset_linear_m1" else "discard"
        out_json = EVAL_DIR / f"{vf['variant_id']}.json"
        cmd = [sys.executable, str(fe), "eval", "--preds", vf["preds"],
               "--study-id", STUDY_ID, "--variant-id", vf["variant_id"],
               "--family", "FBQ", "--status", status, "--liquidity", "taker",
               "--bootstrap", str(B), "--out", str(out_json)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        rec = {"variant_id": vf["variant_id"], "status": status, "exit_code": proc.returncode,
               "eval_json": f"fbq127_work/eval/{vf['variant_id']}.json"}
        if vf["variant_id"] == "cell_under_offset_linear_m1":
            rec["preds_path"] = PREDS_OUT.name
        if out_json.exists():
            with open(out_json) as f:
                obj = json.load(f)
            met = obj.get("metrics", {})
            rec.update({"n": met.get("n"), "brier": met.get("brier"),
                        "brier_model": met.get("brier_model"),
                        "brier_market": met.get("brier_market"),
                        "brier_skill_vs_market": met.get("brier_skill_vs_market"),
                        "log_loss": met.get("log_loss"),
                        "roi_post_fee": met.get("roi_post_fee"),
                        "roi_pre_fee": met.get("roi_pre_fee"),
                        "hit_rate": met.get("hit_rate")})
        else:
            rec["error"] = (proc.stdout + proc.stderr)[-500:]
        frozen_results.append(rec)

    # headline claims JSON for blind recompute (flat recognized metrics only)
    headline_eval_path = EVAL_DIR / "cell_under_offset_linear_m1.json"
    claimed = {}
    if headline_eval_path.exists():
        with open(headline_eval_path) as f:
            hobj = json.load(f)
        hm = hobj.get("metrics", {})
        for key in ["n", "hit_rate", "brier", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss", "log_loss_market",
                    "ece_10bin", "roi_pre_fee", "roi_post_fee",
                    "roi_one_contract_pre_fee", "roi_one_contract_post_fee"]:
            if key in hm and hm[key] is not None:
                claimed[key] = hm[key]
    claim_path = WORK / "fbq127_headline_claim.json"
    with open(claim_path, "w") as f:
        json.dump(claimed, f, indent=2)
    blind_path = WORK / "fbq127_blind_recompute_headline.json"
    bcmd = [sys.executable, str(OUT / "blind_recompute.py"), "--preds", str(PREDS_OUT),
            "--claimed", str(claim_path), "--bootstrap", str(B), "--json"]
    bproc = subprocess.run(bcmd, capture_output=True, text=True)
    blind = {"exit_code": bproc.returncode}
    try:
        blind["result"] = json.loads(bproc.stdout)
        # strip absolute workspace paths from saved blind result for portable references
        txt = json.dumps(blind["result"]).replace(str(OUT) + "/", "").replace(str(OUT), ".")
        blind["result"] = json.loads(txt)
    except Exception:
        blind["result"] = None
        blind["error_tail"] = (bproc.stdout + bproc.stderr)[-1000:]
    with open(blind_path, "w") as f:
        json.dump(sanitize(blind), f, indent=2)

    # ---------------- verdict
    pooled_prim = prim.get("pooled")
    prim_seasons = {s: prim[s] for s in TEST_SEASONS if s in prim}
    all_seasons_positive = all(prim_seasons[s]["under_residual"] > 0 for s in TEST_SEASONS)
    all_seasons_roi_pos = all((prim_seasons[s]["proxy_roi_post_fee"] or -1) > 0 for s in TEST_SEASONS)
    pooled_roi_ci_lo_ok = (pooled_prim.get("proxy_roi_game_ci") and pooled_prim["proxy_roi_game_ci"][0] is not None
                           and pooled_prim["proxy_roi_game_ci"][0] > 0
                           and pooled_prim["proxy_roi_date_ci"][0] > 0)
    pooled_resid_test = next(t for t in tests if t["test"] == "cell:pooled:primary_lowtot_suppressor:under_residual")
    pooled_roi_test = next(t for t in tests if t["test"] == "cell:pooled:primary_lowtot_suppressor:proxy_roi_post_fee")
    resid_q_ok = pooled_resid_test["bh_q"] is not None and pooled_resid_test["bh_q"] <= 0.05
    roi_q_ok = pooled_roi_test["bh_q"] is not None and pooled_roi_test["bh_q"] <= 0.05
    blind_ok = bool(blind.get("result") and blind["result"].get("result") == "PROMOTE_OK")
    # EDGE also requires executable prices and forward evidence; proxy prices cannot earn EDGE.
    edge = bool(all_seasons_positive and pooled_roi_ci_lo_ok and resid_q_ok and roi_q_ok
                and blind_ok and forward_check.get("evaluable", False))

    # DEPLOYABLE FIX gate: offset model M1 beats M0 in pooled OOS dLogLoss with both CIs < 0,
    # BH q <= 0.05, and negative point dLogLoss in every test season; blind PASS.
    pm_pool = model_by.get("pooled", {})
    m1_ci_ok = (pm_pool.get("dlogloss_M1_game_ci") and pm_pool["dlogloss_M1_game_ci"][1] is not None
                and pm_pool["dlogloss_M1_game_ci"][1] < 0
                and pm_pool["dlogloss_M1_date_ci"][1] < 0)
    m1_test = next(t for t in tests if t["test"] == "offset_model:pooled:M1_vs_M0:dlogloss")
    m1_q_ok = m1_test["bh_q"] is not None and m1_test["bh_q"] <= 0.05
    m1_all_seasons_neg = all(season_m1_sign[s] < 0 for s in TEST_SEASONS)
    deployable = bool(m1_ci_ok and m1_q_ok and m1_all_seasons_neg and blind_ok)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")

    result = {
        "study_id": STUDY_ID,
        "title": "NHL environment regime: close_tot x opponent shot suppression (SOG/points unders)",
        "pillar": "environments_regimes",
        "parent_studies": ["FBQ-092", "FBQ-101", "FBQ-045"],
        "generated": pd.Timestamp.now().isoformat(),
        "verdict": verdict,
        "verdict_gates": {
            "edge_gate_met": edge,
            "edge_requirements": {
                "under_residual_positive_all_test_seasons": bool(all_seasons_positive),
                "pooled_proxy_roi_game_and_date_ci_lower_gt0": bool(pooled_roi_ci_lo_ok),
                "pooled_under_residual_bh_q_le_0.05": bool(resid_q_ok),
                "pooled_proxy_roi_bh_q_le_0.05": bool(roi_q_ok),
                "blind_recompute_promote_ok": bool(blind_ok),
                "forward_real_ask_evaluable": bool(forward_check.get("evaluable", False)),
                "proxy_prices_note": "historical book prices are proxies; proxy ROI alone cannot earn EDGE",
            },
            "deployable_fix_gate_met": bool(deployable),
            "deployable_fix_requirements": {
                "m1_vs_m0_pooled_dlogloss_both_ci_upper_lt0": bool(m1_ci_ok),
                "m1_vs_m0_bh_q_le_0.05": bool(m1_q_ok),
                "m1_vs_m0_negative_point_every_test_season": bool(m1_all_seasons_neg),
                "season_m1_dlogloss_sign": {s: int(season_m1_sign[s]) for s in TEST_SEASONS},
                "blind_recompute_promote_ok": bool(blind_ok),
            },
        },
        "data": {
            "source": "research/freebuff_runs/fs_nhl_contracts_features.parquet",
            "rows_total": int(len(d_all)),
            "rows_used": int(len(d)),
            "excluded_nov28_29_rows": n_excl,
            "seasons_used": seasons_used,
            "season_stat_counts": stat_seasons,
            "date_min": str(d.date.min()), "date_max": str(d.date.max()),
            "unique_gids": int(d.gid.nunique()),
            "unique_dates": int(d.date.nunique()),
            "outcome_definition": "y = 1 if actual >= k (over hit); under hit = 1 - y",
            "market_p": "vig-free consensus P(over); under fair = 1 - market_p",
            "proxy_under_ask": "1 / under_decimal (vig-inclusive book price, proxy)",
            "proxy_over_ask": "1 / over_decimal (vig-inclusive book price, proxy)",
            "fee": "ceil(7*a*(1-a)*100)/100 per $1-face contract (Kalshi taker)",
            "leakage_controls": "features only close_tot, opp_team_sog_a10 (pregame); actual/y never used as features; f_p_model not used",
        },
        "folds": folds_info,
        "bin_definitions": bin_defs,
        "model_fits": fit_diags,
        "primary_cell_by_season_and_pooled": prim,
        "sign_consistency": {"season_signs_under_residual_positive": {s: bool(v) for s, v in season_signs.items()},
                             "same_sign_all_test_seasons": bool(same_sign),
                             "direction": sign_direction},
        "cell_results": cell_results,
        "all_under_marginal": all_under_results,
        "offset_model_results": model_results,
        "tests": tests,
        "multiplicity": {
            "n_tests": n_tests,
            "n_tests_with_p": int(sum(1 for t in tests if t["p_value"] is not None)),
            "n_bh_q_le_0.05": n_bh_sig,
            "n_holm_p_le_0.05": n_holm_sig,
            "min_bh_q": float(min([t["bh_q"] for t in tests if t["bh_q"] is not None], default=None))
            if any(t["bh_q"] is not None for t in tests) else None,
            "min_holm_p": float(min([t["holm_p"] for t in tests if t["holm_p"] is not None], default=None))
            if any(t["holm_p"] is not None for t in tests) else None,
            "note": "BH and Holm include every variant/definition/stat-split registered above; frozen_evaluator experiment log also logs 8 prediction variants",
        },
        "forward_dec2026_check": forward_check,
        "frozen_evaluator": frozen_results,
        "headline_claim_json": "fbq127_work/fbq127_headline_claim.json",
        "blind_recompute": blind,
        "headline_preds_csv": PREDS_OUT.name,
    }
    result = sanitize(result)
    with open(JSON_OUT, "w") as f:
        json.dump(result, f, indent=2, allow_nan=False)

    write_report(result)
    # Disk hygiene: remove non-headline variant prediction dumps, keep compact eval JSONs.
    for vf in variant_files:
        p = Path(vf["preds"])
        if p.resolve() != PREDS_OUT.resolve() and p.exists():
            p.unlink()
    print(json.dumps({"verdict": verdict, "n_used": len(d), "tests": n_tests,
                      "bh_sig": n_bh_sig, "holm_sig": n_holm_sig,
                      "blind": blind.get("result", {}).get("result") if isinstance(blind.get("result"), dict) else None,
                      "primary_pooled": pooled_prim}, default=str, indent=2))


def fmt(x, nd=6, pct=False):
    if x is None:
        return "NA"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "NA"
    if pct:
        return f"{v*100:.2f}%"
    return f"{v:.{nd}f}"


def ci_str(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    if pct:
        return f"[{ci[0]*100:.2f}%, {ci[1]*100:.2f}%]"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def write_report(r):
    L = []
    L.append("# FBQ-127: NHL environment regime -- close_tot x opponent shot suppression")
    L.append("")
    L.append(f"Generated: {r['generated']}. Pillar: environments_regimes. Parent studies: FBQ-092, FBQ-101, FBQ-045.")
    L.append("")
    L.append("## 1. Hypothesis")
    L.append("NHL SOG/points UNDERS are underpriced in low close_tot games against shot-suppressing opponents "
             "(low opp_team_sog_a10), and the regime survives season by season. Pre-registered primary cell: "
             "train-defined lowest close_tot level x train-defined bottom tercile of opp_team_sog_a10.")
    L.append("")
    L.append("## 2. Data")
    d = r["data"]
    L.append(f"- Source: `{d['source']}` (read-only derived parquet; no SQLite needed).")
    L.append(f"- Rows total {d['rows_total']}, rows used {d['rows_used']}, excluded 2026-11-28/29 rows {d['excluded_nov28_29_rows']}.")
    L.append(f"- Seasons used: {d['seasons_used']}; dates {d['date_min']}..{d['date_max']}; unique gids {d['unique_gids']}, dates {d['unique_dates']}.")
    L.append(f"- Outcome: {d['outcome_definition']}. Probability: {d['market_p']}.")
    L.append(f"- Proxy prices: under ask = {d['proxy_under_ask']}; over ask = {d['proxy_over_ask']}. Fee: {d['fee']}.")
    L.append(f"- Leakage controls: {d['leakage_controls']}.")
    L.append("")
    L.append("## 3. Folds and pre-registered bins")
    L.append("Strict chronological walk-forward by season, zero gid overlap, no tuning on test seasons. "
             "Bins fit on training seasons only and applied unchanged to test.")
    L.append("")
    L.append("| Fold | Train seasons | Test season | n train | n test | games train/test | dates test | train max date | test date range | gid overlap | train cell n | test cell n |")
    L.append("|---|---|---|---:|---:|---|---:|---|---|---:|---:|---:|")
    for fo in r["folds"]:
        L.append(f"| {fo['fold']} | {', '.join(fo['train_seasons'])} | {fo['test_season']} | {fo['n_train']} | "
                 f"{fo['n_test']} | {fo['n_train_games']}/{fo['n_test_games']} | {fo['n_test_dates']} | "
                 f"{fo['train_max_date']} | {fo['test_min_date']}..{fo['test_max_date']} | {fo['gid_overlap']} | "
                 f"{fo['train_cell_n']} | {fo['test_cell_n']} |")
    L.append("")
    for bd in r["bin_definitions"]:
        L.append(f"- Fold {bd['fold']}: close levels {bd['close_levels']} (map value->bin), "
                 f"opp_team_sog_a10 cuts {[round(x, 4) for x in bd['sog_cuts']]}, "
                 f"train close bins {bd['train_close_counts']}, train sog bins {bd['train_sog_counts']}.")
    L.append("")
    L.append("## 4. Results per season + pooled")
    L.append("Under residual = market_p - y (positive = unders underpriced). Proxy ROI post-fee uses the "
             "vig-inclusive proxy under ask and exact Kalshi taker fee; all historical prices are proxies and "
             "proxy ROI cannot earn EDGE. CIs are 95% game-clustered and date-clustered bootstrap (1,000 draws each).")
    L.append("")
    L.append("### 4.1 Primary cell (low total x suppressor): under residual and proxy ROI")
    L.append("| Slice | n | games | under residual | game CI | date CI | p(>0) | hit rate | market under fair | proxy ROI pre-fee | proxy ROI post-fee | game CI | date CI | p(ROI<=0) |")
    L.append("|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---|---|---:|")
    for s in TEST_SEASONS + ["pooled"]:
        x = r["primary_cell_by_season_and_pooled"].get(s)
        if not x:
            continue
        L.append(f"| {s} | {x['n']} | {x['n_games']} | {fmt(x['under_residual'])} | {ci_str(x['under_resid_game_ci'])} | "
                 f"{ci_str(x['under_resid_date_ci'])} | {fmt(x['under_resid_p_value'], 4)} | {fmt(x['under_hit_rate'], 4)} | "
                 f"{fmt(x['market_under_fair'], 4)} | {fmt(x['proxy_roi_pre_fee'], 4, True)} | "
                 f"{fmt(x['proxy_roi_post_fee'], 4, True)} | {ci_str(x['proxy_roi_game_ci'], pct=True)} | "
                 f"{ci_str(x['proxy_roi_date_ci'], pct=True)} | {fmt(x['proxy_roi_p_value'], 4)} |")
    L.append("")
    L.append(f"Sign consistency of primary cell under residual across test seasons: "
             f"{r['sign_consistency']['season_signs_under_residual_positive']} -> "
             f"{r['sign_consistency']['direction']}; same sign all seasons = {r['sign_consistency']['same_sign_all_test_seasons']}.")
    L.append("")
    L.append("### 4.2 Pre-registered cell definitions: pooled OOS and per-season under residual / proxy ROI")
    L.append("| Slice | Definition | n | under residual | game CI | date CI | p(>0) | proxy ROI post-fee | game CI | date CI | p(ROI<=0) |")
    L.append("|---|---|---:|---:|---|---|---:|---:|---|---|---:|")
    for x in r["cell_results"]:
        if x.get("n", 0) == 0:
            continue
        if x["slice"] != "pooled" and x["definition"] not in ("primary_lowtot_suppressor", "stat_sog_lowtot_suppressor", "stat_points_lowtot_suppressor"):
            continue
        L.append(f"| {x['slice']} | {x['definition']} | {x['n']} | {fmt(x['under_residual'])} | "
                 f"{ci_str(x['under_resid_game_ci'])} | {ci_str(x['under_resid_date_ci'])} | {fmt(x['under_resid_p_value'], 4)} | "
                 f"{fmt(x['proxy_roi_post_fee'], 4, True)} | {ci_str(x['proxy_roi_game_ci'], pct=True)} | "
                 f"{ci_str(x['proxy_roi_date_ci'], pct=True)} | {fmt(x['proxy_roi_p_value'], 4)} |")
    L.append("")
    L.append("### 4.3 Offset logistic models (offset = logit(market_p)) OOS log-loss vs offset-only M0")
    L.append("Negative dLogLoss = model better than offset-only. M0 offset-only; M1 offset + standardized close_tot + "
             "standardized opp_team_sog_a10 (primary); M2 offset + primary-cell indicator; M3 M1 + interaction.")
    L.append("| Slice | n | LL M0 | LL M1 | dLL M1-M0 | game CI | date CI | p(dLL<0) | dLL M2-M0 | dLL M3-M0 | dBrier M1-M0 |")
    L.append("|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|")
    for m in r["offset_model_results"]:
        L.append(f"| {m['slice']} | {m['n']} | {fmt(m['log_loss_M0'])} | {fmt(m['log_loss_M1'])} | "
                 f"{fmt(m['dlogloss_M1_vs_M0'])} | {ci_str(m['dlogloss_M1_game_ci'], 6)} | {ci_str(m['dlogloss_M1_date_ci'], 6)} | "
                 f"{fmt(m['dlogloss_M1_p_value'], 4)} | {fmt(m['dlogloss_M2_vs_M0'], 6)} | {fmt(m['dlogloss_M3_vs_M0'], 6)} | "
                 f"{fmt(m['dbrier_M1_vs_M0'], 6)} |")
    L.append("")
    L.append("### 4.4 Frozen evaluator canonical eval (proxy prices, taker fee)")
    L.append("| Variant | n | Brier (model) | Brier (market) | Brier skill vs market | log loss | ROI pre-fee | ROI post-fee | hit rate |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for fr in r["frozen_evaluator"]:
        L.append(f"| {fr['variant_id']} | {fr.get('n','NA')} | {fmt(fr.get('brier'))} | {fmt(fr.get('brier_market'))} | "
                 f"{fmt(fr.get('brier_skill_vs_market'))} | {fmt(fr.get('log_loss'))} | {fmt(fr.get('roi_pre_fee'), 4, True)} | "
                 f"{fmt(fr.get('roi_post_fee'), 4, True)} | {fmt(fr.get('hit_rate'), 4)} |")
    L.append("")
    L.append("## 5. Dec 2026 forward sanity check (secondary, zero refit)")
    fw = r["forward_dec2026_check"]
    L.append(f"- NHL real `kalshi_ask` rows dated 2026-12-01..2026-12-16: n={fw['n_nhl_real_ask_dec1_16']} "
             f"({fw['date_min']}..{fw['date_max']}); markets {fw['markets']}.")
    L.append(f"- Has SOG market: {fw['has_sog_market']}; gid overlap with contract features: {fw['gid_overlap_with_contracts']}; "
             f"has close_tot/opp_team_sog_a10 fields: {fw['has_close_tot_or_opp_sog_fields']}.")
    L.append(f"- Evaluable: {fw['evaluable']}. {fw['note']}")
    L.append("")
    L.append("## 6. Multiplicity")
    mu = r["multiplicity"]
    L.append(f"- Registered tests across every slice, definition, stat split, cell residual/ROI and offset-model dLogLoss: m={mu['n_tests']} "
             f"(tests with a numeric p-value: {mu['n_tests_with_p']}).")
    L.append(f"- BH q <= 0.05: {mu['n_bh_q_le_0.05']} tests; Holm p <= 0.05: {mu['n_holm_p_le_0.05']} tests; "
             f"min BH q = {fmt(mu['min_bh_q'], 6)}; min Holm p = {fmt(mu['min_holm_p'], 6)}.")
    L.append(f"- {mu['note']}.")
    prim_test = next(t for t in r["tests"] if t["test"] == "cell:pooled:primary_lowtot_suppressor:under_residual")
    roi_test = next(t for t in r["tests"] if t["test"] == "cell:pooled:primary_lowtot_suppressor:proxy_roi_post_fee")
    m1_test = next(t for t in r["tests"] if t["test"] == "offset_model:pooled:M1_vs_M0:dlogloss")
    L.append(f"- Headline primary cell residual test: p={fmt(prim_test['p_value'], 6)}, BH q={fmt(prim_test['bh_q'], 6)}, "
             f"Holm={fmt(prim_test['holm_p'], 6)}. Primary cell proxy ROI test: p={fmt(roi_test['p_value'], 6)}, "
             f"BH q={fmt(roi_test['bh_q'], 6)}, Holm={fmt(roi_test['holm_p'], 6)}.")
    L.append(f"- Primary offset model M1 vs M0 dLogLoss test: p={fmt(m1_test['p_value'], 6)}, BH q={fmt(m1_test['bh_q'], 6)}, "
             f"Holm={fmt(m1_test['holm_p'], 6)}.")
    bl = r["blind_recompute"]
    bl_res = bl.get("result", {}).get("result") if isinstance(bl.get("result"), dict) else None
    L.append(f"- Blind recomputation on headline slice (`cell_under_offset_linear_m1`): {bl_res} "
             f"(exit {bl['exit_code']}); split status and comparisons in `fbq127_work/fbq127_blind_recompute_headline.json`.")
    L.append("")
    L.append(f"## 7. Verdict: **{r['verdict']}**")
    vg = r["verdict_gates"]
    L.append(f"- EDGE gate met: {vg['edge_gate_met']}. Requirements: {vg['edge_requirements']}.")
    L.append(f"- DEPLOYABLE FIX gate met: {vg['deployable_fix_gate_met']}. Requirements: {vg['deployable_fix_requirements']}.")
    L.append("")
    L.append("## 8. Why it worked / failed")
    pp = r["primary_cell_by_season_and_pooled"]["pooled"]
    L.append(f"- Pooled primary cell n={pp['n']} (games {pp['n_games']}, dates {pp['n_dates']}); under residual "
             f"{fmt(pp['under_residual'])} (game CI {ci_str(pp['under_resid_game_ci'])}, date CI {ci_str(pp['under_resid_date_ci'])}); "
             f"proxy ROI post-fee {fmt(pp['proxy_roi_post_fee'], 4, True)} (game CI {ci_str(pp['proxy_roi_game_ci'], pct=True)}, "
             f"date CI {ci_str(pp['proxy_roi_date_ci'], pct=True)}).")
    pooled_m = next(m for m in r["offset_model_results"] if m["slice"] == "pooled")
    L.append(f"- Offset-only vs covariate models: pooled dLogLoss M1-M0 {fmt(pooled_m['dlogloss_M1_vs_M0'], 6)} "
             f"(game CI {ci_str(pooled_m['dlogloss_M1_game_ci'], 6)}, date CI {ci_str(pooled_m['dlogloss_M1_date_ci'], 6)}); "
             f"the market offset already absorbs most opponent/total signal if the CI includes 0.")
    L.append("- The historical under prices are vig-inclusive book proxies; even a positive proxy ROI cannot certify EDGE, "
             "and the Dec 2026 real-ask forward panel is not joinable to the regime features. No executable edge is claimed.")
    L.append("")
    L.append("## 9. Limitations")
    L.append("- Panel is main-line only (14,298 rows, 389 games); the primary cell is a 1/9 slice and per-season cells are modest (n ~ hundreds).")
    L.append("- `close_tot` has only 5.5 / 6.0 / 6.5 in this panel; the middle level appears only in 2023-24 training data, so later seasons have no middle-total bin.")
    L.append("- Historical prices (`over_decimal`, `under_decimal`, `market_p`) are consensus book proxies, not real executable Kalshi asks.")
    L.append("- Dec 2026 forward NHL real-ask rows have no SOG market and no close_tot/opp_team_sog_a10 fields and no gid/player join to the contract panel, so zero-refit forward evaluation is not possible.")
    L.append("- Bootstrap intervals reflect cluster resampling, not model-selection uncertainty; onset 2026-27 YTD covers only Oct 7-20 2026.")
    L.append("")
    L.append("## 10. Five-line summary")
    L.append(f"1. OOS metric: pooled walk-forward primary low-total x suppressor cell (n={pp['n']}) under residual "
             f"{fmt(pp['under_residual'], 6)} vs market; proxy under ROI post-fee {fmt(pp['proxy_roi_post_fee'], 4, True)}; "
             f"offset model M1 dLogLoss vs offset-only {fmt(pooled_m['dlogloss_M1_vs_M0'], 6)}.")
    L.append(f"2. 95% CI: primary under residual game {ci_str(pp['under_resid_game_ci'], 6)} / date {ci_str(pp['under_resid_date_ci'], 6)}; "
             f"proxy ROI game {ci_str(pp['proxy_roi_game_ci'], pct=True)} / date {ci_str(pp['proxy_roi_date_ci'], pct=True)}; "
             f"M1 dLogLoss game {ci_str(pooled_m['dlogloss_M1_game_ci'], 6)} / date {ci_str(pooled_m['dlogloss_M1_date_ci'], 6)}.")
    L.append(f"3. Mechanism: unders in low-total games against low opp_team_sog_a10 opponents would be underpriced if books "
             f"under-adjust the opponent shot-suppression environment; sign consistency across test seasons = {r['sign_consistency']['same_sign_all_test_seasons']}.")
    L.append(f"4. Verdict: {r['verdict']} over m={mu['n_tests']} registered tests (BH q<=0.05: {mu['n_bh_q_le_0.05']}, Holm: {mu['n_holm_p_le_0.05']}); "
             f"8 frozen-evaluator variants; blind_recompute {bl_res}.")
    L.append("5. Artifacts: `research/freebuff_runs/fbq127_nhl_opponent_shot_suppression_total_regime.md`, `.json`, `.py`, "
             "`fbq127_nhl_opponent_shot_suppression_total_regime_preds.csv`, `fbq127_work/eval/` (compact eval JSONs), "
             "`fbq127_work/fbq127_headline_claim.json`, `fbq127_work/fbq127_blind_recompute_headline.json`.")
    REPORT.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
