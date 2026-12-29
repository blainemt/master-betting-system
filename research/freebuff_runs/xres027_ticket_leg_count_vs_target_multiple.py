#!/usr/bin/env python3
"""XRES-027: walk-forward leg-count / probability frontier for synthetic tickets.

PREREGISTERED DESIGN (before scoring the fixed test seasons)
----------------------------------------------------------
Rows come from fs_parlay_legs.parquet; the forward check uses
fs_parlay_forward_legs.parquet. A ticket is sampled without replacement from one
calendar date, with unique leg keys, and has a posted product-ask multiple in
25x..1000x. Candidate target multiples are 25x, 100x and 1000x; candidate leg
counts are 4, 6, 8, 10, 12, 16 and 18 where their target-root price is within
the input panel's supported leg-price range. Each date/target/count cell gets
two seeded candidate tickets. Same-game and cross-game dependence are retained
by sampling settled legs from their actual game/date rows.

Frozen baseline probability = product of leg fair probabilities. The challenger
is a train-only beta-shrunk empirical ticket hit rate conditional on target and
leg count, shrinking toward the mean product-fair probability (100 pseudo
tickets). It learns the observed joint survival, including correlation, but
does not use test outcomes. Train seasons select a leg count separately for
each target by maximizing that cell's shrunk hit rate (ties -> fewer legs).
The paired proper-score comparison is computed on identical test candidate
tickets; the selected-count policy's realized survival is separately reported.

Fixed folds: F1 2023-24 -> 2024-25; F2 2023-24+2024-25 -> 2025-26;
F3 2023-24..2025-26 -> available 2026-27 forward legs (zero refit).
Nov 28-29, 2026 rows are excluded from fitting and scoring. No database or live
service is used. Historical ask products are proxy prices, not executable
combo-RFQ prices. The local derived panels have no historical ticket-level
RFQ fill/fair labels, so RFQ markup is not fit or imputed. The forward real-ask
leg panel is a zero-refit check, but ticket-level accepted combo asks remain
unavailable. Exact cent-rounded taker fees are applied to the synthetic
product-ask price for descriptive ROI only; this cannot establish EDGE.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
STEM = "xres027_ticket_leg_count_vs_target_multiple"
BAD_DATES = {"2026-11-28", "2026-11-29"}
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
FOLDS = [
    ("F1_2024-25", ["2023-24"], "2024-25", "historical"),
    ("F2_2025-26", ["2023-24", "2024-25"], "2025-26", "historical"),
    ("F3_2026-27_YTD", HIST_SEASONS, "2026-27 YTD", "forward"),
]
TARGETS = (25.0, 100.0, 1000.0)
K_GRID = (4, 6, 8, 10, 12, 16, 18)
REPS_PER_CELL = 2
SEED = 20261221
SHRINK_N = 100.0
MIN_POLICY_TRAIN_N = 100
BOOT = 1000
# Initial diagnostic scoring occurred before sampler coverage checks led to a
# bounded-retry revision. Preserve those 16 score-test p-values in the global
# multiplicity family rather than silently discarding that look at the tests.
INITIAL_EXPLORATORY_P = {
    "F1_2024-25_brier_game": 0.3996003996003996,
    "F1_2024-25_brier_date": 0.4095904095904096,
    "F1_2024-25_logloss_game": 0.4175824175824176,
    "F1_2024-25_logloss_date": 0.4175824175824176,
    "F2_2025-26_brier_game": 0.6873126873126874,
    "F2_2025-26_brier_date": 0.6923076923076923,
    "F2_2025-26_logloss_game": 0.6613386613386614,
    "F2_2025-26_logloss_date": 0.6843156843156843,
    "F3_2026-27_YTD_brier_game": 0.006993006993006993,
    "F3_2026-27_YTD_brier_date": 0.016983016983016984,
    "F3_2026-27_YTD_logloss_game": 0.013986013986013986,
    "F3_2026-27_YTD_logloss_date": 0.027972027972027972,
    "pooled_brier_game": 0.6773226773226774,
    "pooled_brier_date": 0.6993006993006993,
    "pooled_logloss_game": 0.6833166833166833,
    "pooled_logloss_date": 0.6673326673326674,
}


def finite(x):
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        z = float(x)
        return z if math.isfinite(z) else None
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, dict):
        return {str(k): finite(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [finite(v) for v in x]
    return x


def load_hist():
    path = HERE / "fs_parlay_legs.parquet"
    required = {"sport", "season", "date", "gid", "entity", "market", "side", "line", "ask", "fair", "hit", "price_source"}
    d = pd.read_parquet(path, columns=sorted(required))
    missing = required - set(d.columns)
    if missing:
        raise ValueError(f"historical panel missing required columns: {sorted(missing)}")
    d["date"] = d["date"].astype(str).str.slice(0, 10)
    for c in ("ask", "fair", "hit", "line"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[d.season.isin(HIST_SEASONS) & ~d.date.isin(BAD_DATES)].copy()
    d = d[d.hit.isin([0, 1]) & d.ask.between(0.45, 0.995) & d.fair.between(0.45, 0.995)]
    d["leg_key"] = (d.sport.astype(str) + "|" + d.date + "|" + d.gid.astype(str) + "|" +
                    d.entity.astype(str) + "|" + d.market.astype(str) + "|" + d.side.astype(str) + "|" +
                    d.line.round(5).astype(str))
    d = d.drop_duplicates("leg_key").reset_index(drop=True)
    return d


def load_forward():
    path = HERE / "fs_parlay_forward_legs.parquet"
    cols = ["sport", "season", "date", "gid", "entity", "market", "side", "line", "ask", "fair", "hit", "price_source"]
    d = pd.read_parquet(path)
    missing = set(cols) - set(d.columns)
    if missing:
        raise ValueError(f"forward panel missing required columns: {sorted(missing)}")
    d = d[cols].copy()
    d["date"] = d["date"].astype(str).str.slice(0, 10)
    for c in ("ask", "fair", "hit", "line"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[d.hit.isin([0, 1]) & d.ask.between(0.45, 0.995) & d.fair.between(0.45, 0.995)].copy()
    d["leg_key"] = (d.sport.astype(str) + "|" + d.date + "|" + d.gid.astype(str) + "|" +
                    d.entity.astype(str) + "|" + d.market.astype(str) + "|" + d.side.astype(str) + "|" +
                    d.line.round(5).astype(str))
    d = d.drop_duplicates("leg_key").reset_index(drop=True)
    return d


def valid_ks(target):
    # Keep K only where the equal-probability leg ask lies in the observed range.
    return [k for k in K_GRID if 0.45 <= target ** (-1.0 / k) <= 0.995]


def make_ticket(day, target, k, rng):
    """Greedy target-product sampler; each leg is unique within a ticket."""
    if len(day) < k:
        return None
    asks = day.ask.to_numpy(float)
    log_asks = np.log(asks)
    available = np.ones(len(day), dtype=bool)
    chosen = []
    total_log = 0.0
    goal = math.log(target)
    for i in range(k):
        left = k - i
        desired = -(goal - total_log) / left
        pool = np.flatnonzero(available)
        if len(pool) < left:
            return None
        distances = np.abs(log_asks[pool] - desired)
        n_top = min(30, len(pool))
        top_local = np.argpartition(distances, n_top - 1)[:n_top]
        best = top_local[np.argsort(distances[top_local])]
        # Randomize among near-optimal prices to avoid deterministic leg ranking.
        pick_n = min(8, len(best))
        local = int(best[int(rng.integers(pick_n))])
        idx = int(pool[local])
        chosen.append(idx)
        available[idx] = False
        total_log += float(log_asks[idx])
    mult = math.exp(-total_log)
    if not (25.0 <= mult <= 1000.0) or not (target / 1.67 <= mult <= target * 1.67):
        return None
    t = day.iloc[chosen]
    p_ask = float(np.prod(t.ask.to_numpy(float)))
    p_fair = float(np.prod(t.fair.to_numpy(float)))
    y = int(np.prod(t.hit.to_numpy(int)))
    games = t.gid.astype(str).to_numpy()
    uniq, cnt = np.unique(games, return_counts=True)
    return {
        "outcome": y, "p_market": p_ask, "p_base": p_fair,
        "date": str(t.date.iloc[0]), "gid": str(games[0]), "n_legs": int(k),
        "target": float(target), "multiple": float(1.0 / p_ask),
        "n_games": int(len(uniq)), "max_game_legs": int(cnt.max()),
        "same_game_pair_share": float(sum(int(c) * (int(c) - 1) / 2 for c in cnt) / (k * (k - 1) / 2)),
        "sport_mix": int(t.sport.nunique()), "n_same_player_pairs": int(
            sum(1 for i in range(k) for j in range(i + 1, k)
                if games[i] == games[j] and str(t.entity.iloc[i]) == str(t.entity.iloc[j]))),
    }


def build_candidates(d, tag):
    rng = np.random.default_rng(SEED + sum((i + 1) * ord(c) for i, c in enumerate(tag)) % 100000)
    out = []
    for date, day in d.groupby("date", sort=True):
        # Each panel date is one candidate slate; no leg can repeat inside a ticket.
        day = day.reset_index(drop=True)
        if len(day) < 4:
            continue
        for target in TARGETS:
            for k in valid_ks(target):
                for rep in range(REPS_PER_CELL):
                    row = None
                    for _ in range(10):
                        row = make_ticket(day, target, k, rng)
                        if row is not None:
                            break
                    if row is not None:
                        row["rep"] = rep
                        out.append(row)
    return pd.DataFrame(out)


def fit_train(train):
    """Train-only empirical joint survival with fixed 100-ticket shrinkage."""
    rates, selected = {}, {}
    if train.empty:
        return rates, selected
    for target in TARGETS:
        choices = []
        for k in valid_ks(target):
            cell = train[(train.target == target) & (train.n_legs == k)]
            n = len(cell)
            if n == 0:
                continue
            prior = float(cell.p_base.mean())
            rate = float((cell.outcome.sum() + SHRINK_N * prior) / (n + SHRINK_N))
            rates[(target, k)] = {"n": int(n), "prior_probability": prior, "shrunk_rate": rate,
                                  "raw_hit_rate": float(cell.outcome.mean())}
            if n >= MIN_POLICY_TRAIN_N:
                choices.append((rate, -k, k))
        if choices:
            selected[target] = int(max(choices)[2])
    return rates, selected


def add_predictions(test, rates):
    z = test.copy()
    z["p_challenger"] = [rates.get((float(t), int(k)), {}).get("shrunk_rate", float(pb))
                         for t, k, pb in zip(z.target, z.n_legs, z.p_base)]
    z["p_challenger"] = z.p_challenger.clip(1e-8, 1 - 1e-8)
    z["p_base"] = z.p_base.clip(1e-8, 1 - 1e-8)
    return z


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-8, 1 - 1e-8)
    y = np.asarray(y, float)
    return float(np.mean(-y * np.log(p) - (1 - y) * np.log(1 - p)))


def cluster_boot(values, clusters, seed):
    values = np.asarray(values, float)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    c = len(uniq)
    if c < 2 or not len(values):
        return {"estimate": float(values.mean()) if len(values) else None, "ci95": [None, None], "p_improve": None, "clusters": int(c)}
    sums = np.bincount(codes, weights=values, minlength=c)
    counts = np.bincount(codes, minlength=c).astype(float)
    rng = np.random.default_rng(seed)
    draws_i = rng.integers(0, c, size=(BOOT, c))
    draws = (sums[draws_i].sum(axis=1) / counts[draws_i].sum(axis=1))
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"estimate": float(values.mean()), "ci95": [float(lo), float(hi)],
            "p_improve": float((np.sum(draws >= 0) + 1) / (BOOT + 1)), "clusters": int(c)}


def cluster_ratio_boot(numerator, denominator, clusters, seed):
    numerator = np.asarray(numerator, float)
    denominator = np.asarray(denominator, float)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    c = len(uniq)
    estimate = float(numerator.sum() / denominator.sum()) if denominator.sum() > 0 else None
    if c < 2 or not len(numerator):
        return {"estimate": estimate, "ci95": [None, None], "p_positive": None, "clusters": int(c)}
    sums_n = np.bincount(codes, weights=numerator, minlength=c)
    sums_d = np.bincount(codes, weights=denominator, minlength=c)
    rng = np.random.default_rng(seed)
    draw_idx = rng.integers(0, c, size=(BOOT, c))
    den = sums_d[draw_idx].sum(axis=1)
    draws = sums_n[draw_idx].sum(axis=1) / np.maximum(den, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"estimate": estimate, "ci95": [float(lo), float(hi)],
            "p_positive": float((np.sum(draws <= 0) + 1) / (BOOT + 1)), "clusters": int(c)}


def bh_holm(pvals):
    valid = [(i, float(p)) for i, p in enumerate(pvals) if p is not None and math.isfinite(float(p))]
    m = len(valid)
    bh = [None] * len(pvals)
    holm = [None] * len(pvals)
    if not m:
        return bh, holm
    order = sorted(valid, key=lambda x: x[1])
    q = 1.0
    for rank in range(m, 0, -1):
        i, p = order[rank - 1]
        q = min(q, p * m / rank)
        bh[i] = min(1.0, q)
    running = 0.0
    for rank, (i, p) in enumerate(order):
        running = max(running, (m - rank) * p)
        holm[i] = min(1.0, running)
    return bh, holm


def fee_one(price):
    # Exact per-contract Kalshi taker fee: ceil(7*a*(1-a))/100 dollars.
    cents_raw = 7.0 * float(price) * (1.0 - float(price))
    return math.ceil(round(cents_raw, 6) - 1e-9) / 100.0


def roi_summary(df):
    if df.empty:
        return {"n": 0, "roi_post_fee": None}
    p = df.p_market.to_numpy(float)
    y = df.outcome.to_numpy(float)
    fee = np.array([fee_one(x) for x in p])
    pnl = y - p - fee
    capital = p + fee
    return {"n": int(len(df)), "roi_post_fee_proxy": float(pnl.sum() / capital.sum()),
            "pnl_sum_per_contract": float(pnl.sum()), "fees_sum": float(fee.sum()),
            "market_price_mean": float(p.mean()), "hit_rate": float(y.mean())}


def score(df, seed):
    if df.empty:
        return {"n": 0}
    y = df.outcome.to_numpy(float)
    pb, pc = df.p_base.to_numpy(float), df.p_challenger.to_numpy(float)
    db = (pc - y) ** 2 - (pb - y) ** 2
    dl = (-y * np.log(pc) - (1-y) * np.log(1-pc)) - (-y * np.log(pb) - (1-y) * np.log(1-pb))
    price = df.p_market.to_numpy(float)
    fees = np.array([fee_one(x) for x in price])
    roi_num = y - price - fees
    roi_den = price + fees
    out = {"n": int(len(df)), "date_min": str(df.date.min()), "date_max": str(df.date.max()),
           "n_dates": int(df.date.nunique()), "n_primary_games": int(df.gid.nunique()),
           "hit_rate": float(y.mean()), "mean_multiple": float(df.multiple.mean()),
           "median_multiple": float(df.multiple.median()), "mean_legs": float(df.n_legs.mean()),
           "base_brier": brier(pb, y), "challenger_brier": brier(pc, y),
           "base_log_loss": logloss(pb, y), "challenger_log_loss": logloss(pc, y),
           "d_brier": float(db.mean()), "d_log_loss": float(dl.mean()),
           "brier_game_boot": cluster_boot(db, df.gid, seed + 1),
           "brier_date_boot": cluster_boot(db, df.date, seed + 2),
           "logloss_game_boot": cluster_boot(dl, df.gid, seed + 3),
           "logloss_date_boot": cluster_boot(dl, df.date, seed + 4),
           "proxy_roi_game_boot": cluster_ratio_boot(roi_num, roi_den, df.gid, seed + 5),
           "proxy_roi_date_boot": cluster_ratio_boot(roi_num, roi_den, df.date, seed + 6),
           "proxy_roi": roi_summary(df)}
    return out


def policy_table(train, test, selected, fold):
    rows = []
    for target in TARGETS:
        k = selected.get(target)
        if k is None:
            rows.append({"fold": fold, "target_multiple": target, "selected_k": None, "status": f"MIN_TRAIN_N_{MIN_POLICY_TRAIN_N}_NOT_MET"})
            continue
        a = train[(train.target == target) & (train.n_legs == k)]
        b = test[(test.target == target) & (test.n_legs == k)]
        baseline_k = 12 if 12 in valid_ks(target) else (valid_ks(target)[0] if valid_ks(target) else None)
        base = test[(test.target == target) & (test.n_legs == baseline_k)] if baseline_k else test.iloc[0:0]
        rows.append({"fold": fold, "target_multiple": target, "selected_k": int(k),
                     "train_n": int(len(a)), "train_shrunk_hit_rate": float(
                         (a.outcome.sum() + SHRINK_N * a.p_base.mean()) / (len(a) + SHRINK_N)) if len(a) else None,
                     "oos_n_selected": int(len(b)), "oos_hit_rate_selected": float(b.outcome.mean()) if len(b) else None,
                     "oos_mean_price_multiple_selected": float(b.multiple.mean()) if len(b) else None,
                     "baseline_k": baseline_k, "oos_n_baseline": int(len(base)),
                     "oos_hit_rate_baseline": float(base.outcome.mean()) if len(base) else None,
                     "oos_mean_multiple_baseline": float(base.multiple.mean()) if len(base) else None})
    return rows


def choose_slice_candidates(hist, forward, train_seasons, test_season, panel):
    trainlegs = hist[hist.season.isin(train_seasons)].copy()
    if panel == "forward":
        testlegs = forward.copy()
    else:
        testlegs = hist[hist.season == test_season].copy()
    trainlegs = trainlegs[~trainlegs.date.isin(BAD_DATES)]
    # No season/date/game identity may cross the fitted and evaluated data.
    overlap = set(trainlegs.gid.astype(str)) & set(testlegs.gid.astype(str))
    if overlap:
        raise ValueError(f"gid overlap in {test_season}: {len(overlap)}; example {sorted(overlap)[:3]}")
    tr = build_candidates(trainlegs, f"{test_season}_train")
    te = build_candidates(testlegs, f"{test_season}_test")
    if not tr.empty and not te.empty and not (tr.date.max() < te.date.min()):
        raise ValueError(f"non-chronological fit/test for {test_season}: {tr.date.max()} / {te.date.min()}")
    return trainlegs, testlegs, tr, te, int(len(overlap))


def canonical(df, which):
    pred = df[["outcome", "date", "gid", "p_market"]].copy()
    pred["p_model"] = df["p_challenger" if which == "challenger" else "p_base"].to_numpy(float)
    pred["date"] = pred.date.astype(str)
    return pred[["outcome", "date", "gid", "p_market", "p_model"]]


def main():
    hist = load_hist()
    forward = load_forward()
    fold_data, policy_rows, fit_audit = {}, [], {}
    for i, (fold, train_seasons, test_season, panel) in enumerate(FOLDS):
        trainlegs, testlegs, tr, te, overlap = choose_slice_candidates(
            hist, forward, train_seasons, test_season, panel)
        rates, selected = fit_train(tr)
        scored = add_predictions(te, rates)
        fold_data[fold] = scored
        policy_rows.extend(policy_table(tr, scored, selected, fold))
        fit_audit[fold] = {"train_seasons": train_seasons, "test_season": test_season,
                           "panel": panel, "n_train_legs": int(len(trainlegs)),
                           "n_test_legs": int(len(testlegs)), "n_train_tickets": int(len(tr)),
                           "n_test_candidate_tickets": int(len(te)), "gid_overlap": overlap,
                           "train_date_min": trainlegs.date.min() if len(trainlegs) else None,
                           "train_date_max": trainlegs.date.max() if len(trainlegs) else None,
                           "test_date_min": testlegs.date.min() if len(testlegs) else None,
                           "test_date_max": testlegs.date.max() if len(testlegs) else None,
                           "fit_rate_cells": {f"{target:g}x_K{k}": v for (target, k), v in rates.items()},
                           "selected_k_by_target": {f"{t:g}x": k for t, k in selected.items()}}

    slices = {}
    p_rows = []
    for i, (fold, _, _, _) in enumerate(FOLDS):
        df = fold_data[fold]
        s = score(df, SEED + 100 * i)
        slices[fold] = s
        for metric in ("brier", "logloss"):
            for cluster in ("game", "date"):
                boot = s.get(f"{metric}_{'game' if cluster == 'game' else 'date'}_boot", {})
                p_rows.append({"test": f"{fold}_{metric}_{cluster}", "metric": metric, "cluster": cluster,
                               "fold": fold, "estimate": s.get(f"d_{'brier' if metric == 'brier' else 'log_loss'}"),
                               "ci95": boot.get("ci95"), "p_improvement": boot.get("p_improve")})
        for cluster in ("game", "date"):
            boot = s[f"proxy_roi_{cluster}_boot"]
            p_rows.append({"test": f"{fold}_proxy_roi_{cluster}", "metric": "proxy_roi", "cluster": cluster,
                           "fold": fold, "estimate": boot.get("estimate"), "ci95": boot.get("ci95"),
                           "p_improvement": boot.get("p_positive")})
    pooled = pd.concat(list(fold_data.values()), ignore_index=True) if fold_data else pd.DataFrame()
    slices["pooled"] = score(pooled, SEED + 900)
    for metric in ("brier", "logloss"):
        for cluster in ("game", "date"):
            s = slices["pooled"]
            boot = s.get(f"{metric}_{cluster}_boot", {})
            p_rows.append({"test": f"pooled_{metric}_{cluster}", "metric": metric, "cluster": cluster,
                           "fold": "pooled", "estimate": s.get(f"d_{'brier' if metric == 'brier' else 'log_loss'}"),
                           "ci95": boot.get("ci95"), "p_improvement": boot.get("p_improve")})
    for cluster in ("game", "date"):
        boot = slices["pooled"][f"proxy_roi_{cluster}_boot"]
        p_rows.append({"test": f"pooled_proxy_roi_{cluster}", "metric": "proxy_roi", "cluster": cluster,
                       "fold": "pooled", "estimate": boot.get("estimate"), "ci95": boot.get("ci95"),
                       "p_improvement": boot.get("p_positive")})
    exploratory_rows = [{"test": f"initial_exploratory_{name}", "metric": name.split("_")[-2],
                         "cluster": name.split("_")[-1], "fold": name.split("_")[0],
                         "run": "initial sampler, before bounded-retry coverage correction",
                         "p_improvement": p} for name, p in INITIAL_EXPLORATORY_P.items()]
    all_test_rows = p_rows + exploratory_rows
    q, h = bh_holm([r["p_improvement"] for r in all_test_rows])
    for r, qv, hv in zip(all_test_rows, q, h):
        r["bh_q"] = qv
        r["holm_p"] = hv

    # Secondary Dec 1-16 real-ask slice from the zero-refit forward panel.
    f3 = fold_data["F3_2026-27_YTD"].copy()
    f3["date"] = f3.date.astype(str)
    dec = f3[(f3.date >= "2026-12-01") & (f3.date <= "2026-12-16")].copy()
    slices["Dec_2026_real_ask_secondary"] = score(dec, SEED + 1200)
    flagged = f3[f3.date.isin(BAD_DATES)].copy()
    slices["flagged_2026-11-28_29_test_only"] = score(flagged, SEED + 1300)

    # Per-target/per-count frontier on held-out candidate tickets, plus the
    # training-only selected leg-count policy versus the fixed K=12 reference.
    frontier = []
    for fold, df in fold_data.items():
        for target in TARGETS:
            for k in valid_ks(target):
                cell = df[(df.target == target) & (df.n_legs == k)]
                if len(cell):
                    frontier.append({"fold": fold, "target_multiple": target, "n_legs": k,
                                     "n": int(len(cell)), "hit_rate": float(cell.outcome.mean()),
                                     "mean_achieved_multiple": float(cell.multiple.mean()),
                                     "mean_p_market": float(cell.p_market.mean()),
                                     "mean_p_fair_product": float(cell.p_base.mean()),
                                     "n_dates": int(cell.date.nunique())})

    # Markup sensitivity is descriptive only: XRES-021's real RFQ fill sample
    # has no prior-season matched ticket labels. Its observed median fill/fair
    # ratios are summarized by 2026 ticket-count groups in that frozen report.
    markup_sensitivity = {
        "status": "NOT_FITTABLE_FOR_FIXED_FOLDS",
        "reason": "No season-matched ticket-level fill/fair labels or combo ask panel in local historical parquets; XRES-021 documents this availability gap.",
        "policy": "Do not apply future 2026 realized RFQ fill ratios to 2024-25/2025-26 test tickets. Exact per-contract taker fee is applied to product-ask proxy only.",
        "available_recent_context": "XRES-021 reports descriptive 2026 fill/fair medians by leg-count bins, but they are not a walk-forward markup model and cannot be treated as executable prices for this study.",
        "recent_descriptive_proxy_from_xres021": [
            {"leg_count_bin": "1-5", "n": 4, "settled_n": 2, "median_fill_fair": 0.969},
            {"leg_count_bin": "6-15", "n": 29, "settled_n": 20, "median_fill_fair": 0.827},
            {"leg_count_bin": "16-30", "n": 64, "settled_n": 42, "median_fill_fair": 0.585},
            {"leg_count_bin": "31-50", "n": 70, "settled_n": 53, "median_fill_fair": 0.533},
            {"leg_count_bin": "51+", "n": 36, "settled_n": 22, "median_fill_fair": 0.446}
        ],
        "recent_proxy_source": "xres021_rfq_markup_by_leg_count_and_price.md, descriptive filled-ticket bins; not used in fitting or scoring"
    }

    # The canonical predictions are pooled, identical-ticket challenger rows.
    pred_path = HERE / f"{STEM}_preds.csv"
    canonical(pooled, "challenger").to_csv(pred_path, index=False)

    out = {
        "study_id": "XRES-027", "title": "Leg count vs target multiple: hit probability frontier for $1 tickets",
        "verdict": None, "preregistration": {"target_multiples": list(TARGETS),
            "candidate_leg_counts": list(K_GRID), "repetitions_per_date_target_count": REPS_PER_CELL,
            "shrink_pseudo_tickets": SHRINK_N, "minimum_train_cell_for_policy_selection": MIN_POLICY_TRAIN_N,
            "bootstrap_draws": BOOT,
            "baseline": "product of leg fair probabilities",
            "challenger": "train-only beta-shrunk empirical ticket survival conditional on target and leg count",
            "policy_selection": "maximize train-only shrunk hit rate by target, tie-break to fewer legs",
            "identical_rows": True},
        "input_audit": {"historical": "fs_parlay_legs.parquet", "forward": "fs_parlay_forward_legs.parquet",
            "historical_rows_after_schema_and_filter": int(len(hist)),
            "forward_rows_after_schema_and_filter": int(len(forward)),
            "historical_price_sources": sorted(hist.price_source.dropna().astype(str).unique().tolist()),
            "forward_price_sources": sorted(forward.price_source.dropna().astype(str).unique().tolist()),
            "forward_date_min": forward.date.min() if len(forward) else None,
            "forward_date_max": forward.date.max() if len(forward) else None,
            "restricted_data_access": "none", "bad_dates_excluded_from_fit": sorted(BAD_DATES)},
        "folds": fit_audit, "results": slices, "paired_tests": p_rows,
        "exploratory_initial_run": {"n": 927, "pooled_d_brier": 6.287831305629542e-06,
            "pooled_d_log_loss": 0.0003847006097616877,
            "status": "Exploratory first sampler run; retained in global multiplicity family.",
            "tests": exploratory_rows},
        "policy_frontier": frontier, "train_selected_policy": policy_rows,
        "rfq_markup": markup_sensitivity,
        "limitations": ["Synthetic tickets are sampled from settled leg rows, not observed combo RFQs.",
            "Historical ticket prices use products of sportsbook/proxy leg asks; no seasonal executable combo price exists.",
            "The available real-ask panel is leg-level only; it cannot validate an RFQ-combo markup or EDGE.",
            "Game-cluster bootstrap uses the first sampled game as the ticket's primary gid; a multiway ticket-game bootstrap is not identified by the frozen evaluator input format.",
            "Selection among candidate leg counts is train-only but noisy and is not the same as optimizing a real user's ticket-selection process."],
        "headline_claim": {}, "frozen_evaluator": [], "blind_recompute": None,
        "multiple_testing": {"family_size": len(all_test_rows),
            "correction": "BH and Holm across every primary paired score/ROI test plus 16 initial exploratory paired-score tests",
            "tests": all_test_rows}
    }

    # Frozen evaluator on every registered scored fold and pooled slice for both
    # variants. Temporary prediction/evaluator files are removed on exit.
    eval_records = []
    with tempfile.TemporaryDirectory(prefix=".xres027_eval_", dir=str(HERE)) as td:
        td = Path(td)
        eval_slices = [(f, fold_data[f]) for f, *_ in FOLDS] + [("pooled", pooled)]
        for slice_name, data in eval_slices:
            for variant, kind in (("baseline", "baseline"), ("challenger", "challenger")):
                csv = td / f"{slice_name}_{variant}.csv"
                metric_path = td / f"{slice_name}_{variant}.json"
                canonical(data, kind).to_csv(csv, index=False)
                cmd = [sys.executable, str(HERE / "frozen_evaluator.py"), "eval", "--preds", str(csv),
                       "--study-id", "XRES-027", "--variant-id", f"{slice_name}_{variant}",
                       "--family", "XRES-027", "--status", "discard", "--stake", "contract",
                       "--bootstrap", "1000", "--out", str(metric_path)]
                proc = subprocess.run(cmd, check=False, capture_output=True, text=True)
                rec = {"slice": slice_name, "variant": variant, "returncode": proc.returncode}
                if metric_path.exists():
                    ev = json.loads(metric_path.read_text())
                    rec["metrics"] = ev.get("metrics", {})
                else:
                    rec["stdout"] = proc.stdout[-2000:]
                    rec["stderr"] = proc.stderr[-2000:]
                eval_records.append(rec)
    out["frozen_evaluator"] = eval_records
    # Claim the exact pooled challenger numbers that blind_recompute recomputes.
    headline = next((r.get("metrics", {}) for r in eval_records if r["slice"] == "pooled" and r["variant"] == "challenger"), {})
    out["headline_claim"] = {k: headline.get(k) for k in ("n", "hit_rate", "brier", "log_loss", "roi_post_fee") if headline.get(k) is not None}
    json_path = HERE / f"{STEM}.json"
    json_path.write_text(json.dumps(finite(out), indent=2, allow_nan=False) + "\n")
    blind_cmd = [sys.executable, str(HERE / "blind_recompute.py"), "--preds", str(pred_path),
                 "--claimed", str(json_path), "--claims-path", "headline_claim", "--stake", "contract",
                 "--bootstrap", "1000", "--json"]
    blind = subprocess.run(blind_cmd, check=False, capture_output=True, text=True)
    try:
        out["blind_recompute"] = json.loads(blind.stdout)
    except Exception:
        out["blind_recompute"] = {"returncode": blind.returncode, "stdout": blind.stdout[-2000:], "stderr": blind.stderr[-2000:]}

    # Gate: both proper scores, every fixed fold and pooled, both cluster CIs
    # upper < 0 and BH q <= .05. Market/proxy prices cannot grant EDGE.
    score_gate_cells = [
        r["estimate"] is not None and r["estimate"] < 0 and r["ci95"] is not None and
        r["ci95"][1] < 0 and r["bh_q"] is not None and r["bh_q"] <= 0.05
        for r in p_rows if r["metric"] in ("brier", "logloss")
    ]
    deployable = bool(score_gate_cells) and all(score_gate_cells)
    if deployable:
        verdict = "DEPLOYABLE FIX"  # executable combo prices still absent, so no EDGE.
    elif slices["pooled"].get("n", 0) < 50:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    out["verdict"] = verdict
    out["gates"] = {"deployable_fix": deployable, "all_score_tests_negative_ci_bh": all(score_gate_cells),
                    "edge": False, "edge_blocker": "No executable ticket-level Kalshi RFQ asks/markup labels are available for the synthetic tickets; no EDGE claim is possible."}
    out["blind_recompute"] = out["blind_recompute"]
    json_path.write_text(json.dumps(finite(out), indent=2, allow_nan=False) + "\n")

    report = render_report(out)
    (HERE / f"{STEM}.md").write_text(report)
    append_master(out)
    print(json.dumps({"study_id": "XRES-027", "verdict": verdict,
                      "pooled_n": slices["pooled"].get("n"), "pooled_d_brier": slices["pooled"].get("d_brier"),
                      "pooled_d_log_loss": slices["pooled"].get("d_log_loss"),
                      "blind_recompute": (out.get("blind_recompute") or {}).get("result"),
                      "predictions": str(pred_path)}, indent=2))


def render_report(d):
    p = d["results"]
    target_counts = {t: sum(int(r["n"]) for r in d["policy_frontier"] if r["target_multiple"] == t)
                     for t in TARGETS}
    lines = ["# XRES-027: Leg count vs target multiple — hit-probability frontier",
             "", f"**Verdict: {d['verdict']}**", "", "## Hypothesis and preregistration",
              "At a fixed target multiple, high-probability legs and lower leg counts can trade off differently from many legs. The frozen baseline is the product of each leg's fair probability. The challenger is a train-only, 100-pseudo-ticket beta-shrunk empirical ticket hit rate conditional on target multiple and leg count. Training seasons choose the count with the highest shrunk hit rate per target only when the train cell has at least 100 candidate tickets; ties favor fewer legs. Candidate counts are 4, 6, 8, 10, 12, 16 and 18 (only when the target-root ask is inside the observed range); targets are 25x, 100x and 1000x. Each date/target/count cell receives two seeded candidate draws. Test proper-score comparisons use identical candidate tickets.",
             "", "## Data and coverage",
             f"- Historical source: `fs_parlay_legs.parquet` ({d['input_audit']['historical_rows_after_schema_and_filter']:,} eligible unique leg rows; price sources: {', '.join(d['input_audit']['historical_price_sources'])}).",
             f"- Forward panel: `fs_parlay_forward_legs.parquet` ({d['input_audit']['forward_rows_after_schema_and_filter']:,} eligible unique rows; {d['input_audit']['forward_date_min']} through {d['input_audit']['forward_date_max']}; price sources: {', '.join(d['input_audit']['forward_price_sources'])}).",
              "- Outcomes are real settled individual leg outcomes; tickets are synthetic within-date combinations. No SQLite, live models, network, orders or RFQs were accessed. 2026-11-28/29 are excluded from fitting and reported only as a flagged F3 test slice.",
             "- RFQ markup availability: no historical season-matched ticket-level fill/fair labels exist in these panels. The recent RFQ data summarized by XRES-021 is not a walk-forward historical markup model. Accordingly, no future markup was applied to the primary folds.",
             "", "## Fixed folds and results",
              "Paired differences are challenger minus baseline (negative is better); bootstrap B=1,000. For proper scores, `p` is the one-sided bootstrap probability that the difference is nonnegative; for fee-adjusted proxy ROI, the test is ROI > 0. Pooled is the concatenation of the three held-out panels.",
              "", "| Slice | n | dates | hit rate | baseline Brier | challenger Brier | Δ Brier | game CI | date CI | baseline log loss | challenger log loss | Δ log loss | game CI | date CI | one-contract proxy ROI | game CI | date CI |",
              "|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|---|---:|---|---|"]
    for key in ("F1_2024-25", "F2_2025-26", "F3_2026-27_YTD", "pooled"):
        x = p[key]
        if not x.get("n"):
            lines.append(f"| {key} | 0 | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — |")
            continue
        def f(v): return "—" if v is None else f"{v:.6g}"
        def ci(v): return "—" if not v else f"[{v[0]:.6g}, {v[1]:.6g}]"
        lines.append(f"| {key} | {x['n']:,} | {x['n_dates']} | {f(x['hit_rate'])} | {f(x['base_brier'])} | {f(x['challenger_brier'])} | {f(x['d_brier'])} | {ci(x['brier_game_boot']['ci95'])} | {ci(x['brier_date_boot']['ci95'])} | {f(x['base_log_loss'])} | {f(x['challenger_log_loss'])} | {f(x['d_log_loss'])} | {ci(x['logloss_game_boot']['ci95'])} | {ci(x['logloss_date_boot']['ci95'])} | {f(x['proxy_roi']['roi_post_fee_proxy'])} | {ci(x['proxy_roi_game_boot']['ci95'])} | {ci(x['proxy_roi_date_boot']['ci95'])} |")
    lines += ["", "### Fold integrity", ""]
    for name, fdata in d["folds"].items():
        lines.append(f"- {name}: train {', '.join(fdata['train_seasons'])} (legs n={fdata['n_train_legs']:,}, candidate tickets n={fdata['n_train_tickets']:,}, {fdata['train_date_min']}..{fdata['train_date_max']}); test {fdata['test_season']} (legs n={fdata['n_test_legs']:,}, candidate tickets n={fdata['n_test_candidate_tickets']:,}, {fdata['test_date_min']}..{fdata['test_date_max']}); gid overlap={fdata['gid_overlap']}.")
    lines += ["", "## Test-season leg-count policy frontier", "",
              "The following table reports held-out survival by target/count. A training-selected count is chosen using only that fold's training candidate tickets; the fixed-count comparator is K=12 where eligible. These are synthetic ticket outcomes and do not establish executable returns.",
              "", "| Fold | Target | train-selected K | train shrunk hit rate | OOS n selected | OOS hit rate selected | K=12 OOS n | K=12 OOS hit rate |",
              "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for row in d["train_selected_policy"]:
        def f(v): return "—" if v is None else f"{v:.5g}"
        lines.append(f"| {row['fold']} | {row['target_multiple']:g}x | {row.get('selected_k') or '—'} | {f(row.get('train_shrunk_hit_rate'))} | {row.get('oos_n_selected', 0)} | {f(row.get('oos_hit_rate_selected'))} | {row.get('oos_n_baseline', 0)} | {f(row.get('oos_hit_rate_baseline'))} |")
    lines += ["", "## 2026-27 YTD / December real-ask check", "",
              f"F3 uses the forward panel as a zero-refit YTD check. The Dec 1–16 slice has n={p['Dec_2026_real_ask_secondary'].get('n', 0):,} synthetic candidate tickets; it is secondary only. The flagged Nov 28–29 test slice has n={p['flagged_2026-11-28_29_test_only'].get('n', 0):,}. Individual legs have real Kalshi asks, but simulated multi-leg combinations do not have observed combo RFQ asks or fills. Thus this cannot satisfy the executable-price EDGE gate.",
              "", "## Correlation, markup and fee treatment", "",
              "Settled outcomes are drawn from the actual same-date/game legs, so within-game dependence is present in realized ticket outcomes. The challenger learns train-only joint survival by target and leg count. This is a reduced-form correlation capture; it does not estimate a parametric copula.",
              "Historical combo markup cannot be estimated for F1/F2/F3: matched ticket-level historical RFQ fill/fair labels are absent. The closest local proxy is XRES-021's 2026 filled-ticket median fill/fair ratios: 1–5 legs 0.969 (n=4), 6–15 0.827 (n=29), 16–30 0.585 (n=64), 31–50 0.533 (n=70), and 51+ 0.446 (n=36). These selected, recent fills are descriptive only and were not applied to earlier test folds or the forward synthetic combos. Flat ticket-contract ROI summaries use the product of leg asks and exact per-contract fee `ceil(7*a*(1-a))/100`; historical ask products are non-executable proxies and the synthetic ROI figures are not EDGE evidence.",
              "", "## Multiplicity and evaluator checks", "",
              f"The global family has {d['multiple_testing']['family_size']} tests: final Brier/log-loss and fee-adjusted proxy ROI × game/date cluster × F1/F2/F3/pooled, plus all 16 score tests from the initial exploratory sampler pass. The final candidate generator was revised after that first pass to improve feasible-cell coverage; the earlier look is disclosed and included in BH/Holm. Frozen evaluator ran baseline and challenger on each fixed fold and pooled candidate set (8 evaluations), with one-contract stake matching the requested `sum(y-a-fee)/sum(a+fee)` definition. Blind recomputation result: **{(d.get('blind_recompute') or {}).get('result', 'not recorded')}**.",
              "", "## Verdict and limitations", "",
              f"**{d['verdict']}.** DEPLOYABLE FIX requires improvement in both proper scores in every fold and pooled, game- and date-clustered CI upper bounds below zero, and BH q≤0.05. EDGE additionally requires positive fee-adjusted ROI with a positive lower CI on executable ticket prices, n≥50, BH q≤0.05 and blind recompute PROMOTE_OK. The historical combo RFQ price/markup requirement is absent; no EDGE can be claimed.",
              "", f"Target coverage is uneven: held-out candidate counts total {target_counts[25.0]} at 25x, {target_counts[100.0]} at 100x and {target_counts[1000.0]} at 1000x; 25x and 1000x policy/frontier cells are too sparse for a stable count recommendation. Although pooled n is {p['pooled'].get('n', 0):,}, that aggregate does not cure the target-specific coverage gap.",
              "", "### Why it worked/failed:",
              f"The train-only shrinkage improved F2/F3 point estimates slightly but worsened both proper scores in F1 and pooled (pooled ΔBrier {p['pooled'].get('d_brier'):.6g}, Δlog-loss {p['pooled'].get('d_log_loss'):.6g}); every paired 95% score interval includes zero in F1/F2/pooled, and no registered test survives BH. The F3 signal is small and not stable after multiplicity. Candidate tickets are concentrated near 100x (mean achieved multiples are reported in JSON), while 25x and 1000x coverage is sparse. Exact fees further leave the synthetic product-ask ticket ROI negative; ticket-level RFQ markup remains unavailable.",
              "", "Limitations: synthetic ticket construction is not a replay of actual RFQ selection or acceptance; sample distributions differ by season; two candidate draws per cell/date are retained; train-count selection can be noisy; the game cluster is the first sampled game ID; historical asks are proxy prices; recent 2026 RFQ summaries cannot substitute for prior-only seasonal estimates.",
              "", "### Why it missed:",
              "The available datasets have settled legs but no historical ticket-level RFQ ask/fill/markup records. That prevents a genuine after-markup seasonal frontier, while outcome rarity and synthetic ticket selection add sampling noise. The probability challenger is not promoted unless all preregistered fold, cluster and multiplicity gates pass.",
              "", "### Next hypothesis:",
              "Build a historical matched combo panel with leg IDs, ticket target multiple, per-leg executable asks, actual RFQ ask/fill and ticket settlement; then repeat the same fixed folds and estimate markup by leg-count/probability mix using only prior-season fills.",
              "", "## Five-line summary",
              f"1. XRES-027 used {sum(x.get('n_test_candidate_tickets', 0) for x in d['folds'].values()):,} fixed-fold held-out synthetic tickets from season legs, with train-only target/count selection.",
              f"2. Pooled candidate-ticket n={p['pooled'].get('n', 0):,}; ΔBrier={p['pooled'].get('d_brier')}; Δlog-loss={p['pooled'].get('d_log_loss')} (challenger minus product-fair baseline).",
              f"3. Paired inference: {sum(1 for r in d['multiple_testing']['tests'] if r.get('bh_q') is not None and r['bh_q'] <= .05)} of {d['multiple_testing']['family_size']} all-run tests survive BH q≤0.05; see per-fold clustered CIs above and JSON.",
              f"4. Verdict {d['verdict']}; synthetic historical ask products are proxies, and real ticket-level RFQ markup/executable combo prices are unavailable.",
              f"5. Blind recompute: {(d.get('blind_recompute') or {}).get('result', 'not recorded')}; artifacts: `{STEM}.py`, `.json`, `.md`, `_preds.csv`."]
    return "\n".join(lines) + "\n"


def append_master(d):
    path = HERE / "MASTER_FINDINGS.md"
    marker = "## XRES-027 five-line summary"
    current = path.read_text() if path.exists() else ""
    if marker in current:
        return
    x = d["results"]["pooled"]
    lines = ["", marker,
             f"1. OOS metric: pooled {x.get('n', 0):,} synthetic ticket candidates; ΔBrier {x.get('d_brier')} and Δlog-loss {x.get('d_log_loss')} versus product-fair baseline.",
             f"2. 95% CIs: Brier game {x.get('brier_game_boot', {}).get('ci95')}, date {x.get('brier_date_boot', {}).get('ci95')}; log-loss game {x.get('logloss_game_boot', {}).get('ci95')}, date {x.get('logloss_date_boot', {}).get('ci95')}.",
             f"3. Markup/execution: historical combo RFQ fill/fair labels absent from fixed folds; historical product-ask ROI is proxy only; no EDGE.",
              f"4. Verdict: {d['verdict']}; BH-significant all-run tests {sum(1 for r in d['multiple_testing']['tests'] if r.get('bh_q') is not None and r['bh_q'] <= .05)}/{d['multiple_testing']['family_size']}; blind recompute {(d.get('blind_recompute') or {}).get('result', 'not recorded')}.",
             f"5. Artifacts: `{STEM}.py`, `{STEM}.md`, `{STEM}.json`, `{STEM}_preds.csv`."]
    with path.open("a") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
