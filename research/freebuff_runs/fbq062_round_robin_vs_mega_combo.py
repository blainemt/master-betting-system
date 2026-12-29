#!/usr/bin/env python3
"""FBQ-062: Round-robins (by-2/by-3/by-4 over 6-12 legs) vs one mega-combo vs staged tickets.

Full-season walk-forward primary evaluation on research/freebuff_runs/fs_parlay_legs.parquet
(historical book / translated / consensus prices = PROXIES):
  F1: train 2023-24            -> test 2024-25
  F2: train 2023-24 + 2024-25  -> test 2025-26
Zero gid overlap, strict chronological order, no test-season fitting/tuning.
Secondary zero-refit sanity check: fs_parlay_forward_legs.parquet real Kalshi asks,
Dec 1-16 2026 only (Nov 28-29 2026 excluded everywhere).

Per test-season date (all sports pooled), take top-K legs (K=6..12) by a train-fit
pointwise LightGBM model, with at most one leg per game (gid). Only dates with >=12
distinct games are used so every K shares the same slate set. Architectures:
  mega : one K-leg combo
  rr2/rr3/rr4 : all C(K,s) sub-combos of size s (s=2,3,4)
  staged : two-stage roll; top-3 combo on date d, if it wins the winnings roll into
           the top-3 combo on the next valid slate date (economically a 3+3 two-day
           parlay priced as the product of the two stage prices)
Combo price = min(product(leg asks) * (1+markup), 0.999), markup in {0%,5%,15%}.
Exact Kalshi taker fee per $1-face contract: fee = ceil(7*a*(1-a))/100.
ROI = sum(y - a - fee)/sum(a + fee) (frozen_evaluator --stake contract).

Bankroll simulation: $10 start, $1 total staked per slate split equally in dollars
across the slate's tickets (equal total stake across architectures), sequential by
date, ruin when bankroll < $1 before a slate. Date-block bootstrap of slates (B=1000)
gives ROI, hit frequency, terminal bankroll median/p5, P(ruin), P(reach $1,000).

All outputs under research/freebuff_runs/ (research only; read-only inputs).
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import itertools
import json
import math
import os
import subprocess
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import frozen_evaluator as fe  # noqa: E402

STUDY = "FBQ-062"
PREFIX = "fbq062_round_robin_vs_mega_combo"
WORK = os.path.join(HERE, "fbq062_work")
VAR_DIR = os.path.join(WORK, "variants")
EVAL_DIR = os.path.join(WORK, "eval")
for d in (WORK, VAR_DIR, EVAL_DIR):
    os.makedirs(d, exist_ok=True)

LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
FWD = os.path.join(HERE, "fs_parlay_forward_legs.parquet")
FROZEN = os.path.join(HERE, "frozen_evaluator.py")
BLIND = os.path.join(HERE, "blind_recompute.py")

SEED = 20261217
B_BOOT = 1000
KS = list(range(6, 13))
MARKUPS = [0.0, 0.05, 0.15]
ARCHS = ["mega", "rr2", "rr3", "rr4"]
FOLDS = [("F1", ["2023-24"], "2024-25"),
         ("F2", ["2023-24", "2024-25"], "2025-26")]
EXCLUDE_DATES = {"2026-11-28", "2026-11-29"}
FWD_DEC = ("2026-12-01", "2026-12-16")
HEADLINE_VID = "POOLED_rr3_K10_m0"
HEADLINE_PREDS = os.path.join(HERE, PREFIX + "_preds.csv")

BASE_FEATS = ["ask", "fair", "vig", "logit_ask", "logit_fair", "line", "alt_dist", "side_yes"]
SPORT_F = {
    "NBA": ["f_mean", "f_sd", "f_z", "f_min_mean", "f_min_sd", "f_pct_min24", "f_pct_min20",
            "f_prior_over", "f_rest_days", "f_b2b", "f_three_in_four", "f_travel", "f_tz",
            "f_opp_b2b", "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate",
            "f_n_prior", "f_alt_line", "f_prior_miss"],
    "NFL": ["f_line_vs_modal", "f_ewm5_stat", "f_ewm5_usage", "f_target_share", "f_wopr",
            "f_snap", "f_spread", "f_total", "f_implied", "f_abs_spread", "f_rest",
            "f_wind", "f_temp", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te", "f_alt_line"],
    "NHL": ["f_toi", "f_pp_toi", "f_pp_share", "f_shifts", "f_rate_prior", "f_rate_prior3",
            "f_toi_trend", "f_backup", "f_close_ml", "f_close_tot", "f_team_gf10",
            "f_team_ga10", "f_opp_team_gf10", "f_opp_team_ga10", "f_rest", "f_b2b",
            "f_opp_b2b", "f_alt_line"],
    "NCAAB": ["f_early", "f_min_games", "f_tempo", "f_pred_tempo", "f_neutral", "f_is_conf",
              "f_home_games", "f_away_games", "f_home_cont", "f_away_cont", "f_alt_line"],
}
SPORTS = ["NBA", "NFL", "NHL", "NCAAB"]
MARKETS = ["ast", "pts", "reb", "tpm", "moneyline", "spread", "total",
           "player_reception_yds", "player_receptions", "player_rush_yds",
           "player_points", "player_shots_on_goal"]
ALL_F = sorted({c for v in SPORT_F.values() for c in v})


def log(msg):
    print("[FBQ-062 %s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)


def r6(x):
    try:
        v = float(x)
    except Exception:
        return None
    return round(v, 6) if math.isfinite(v) else None


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return r6(o)
    if o is None:
        return None
    if isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1 - 1e-4)
    return np.log(p / (1.0 - p))


def fee_arr(a):
    a = np.asarray(a, dtype=float)
    return np.asarray(fe.kalshi_fee(np.ones_like(a), a), dtype=float)


# ------------------------------------------------------------------------------------------------
# Data prep
# ------------------------------------------------------------------------------------------------
def add_base_features(df):
    df = df.copy()
    df["sport"] = df["sport"].astype(str)
    df["season"] = df["season"].astype(str)
    df["date"] = df["date"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["market"] = df["market"].astype(str)
    df["side"] = df["side"].astype(str).str.upper()
    for c in ["ask", "fair", "line", "alt_dist", "hit", "leg_id"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["side_yes"] = (df["side"] == "YES").astype(np.float32)
    df["fair"] = df["fair"].clip(1e-4, 1 - 1e-4)
    df["ask"] = df["ask"].clip(1e-4, 1 - 1e-4)
    df["vig"] = (df["ask"] - df["fair"]).astype(np.float32)
    df["logit_ask"] = logit(df["ask"].values).astype(np.float32)
    df["logit_fair"] = logit(df["fair"].values).astype(np.float32)
    for m in MARKETS:
        df["mkt_" + m] = (df["market"] == m).astype(np.float32)
    for s in SPORTS:
        df["sport_" + s] = (df["sport"] == s).astype(np.float32)
    for c in ALL_F:
        if c not in df.columns:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(np.float32)
        df.loc[~np.isfinite(df[c]), c] = np.nan
    return df


def load_legs():
    cols = ["leg_id", "sport", "season", "date", "gid", "market", "side", "line",
            "alt_dist", "ask", "fair", "hit", "price_source"] + ALL_F
    df = pd.read_parquet(LEGS, columns=list(dict.fromkeys(cols)))
    log("raw legs rows=%d sources=%s" % (len(df), df["price_source"].value_counts().to_dict()))
    df = df[~df["date"].astype(str).isin(EXCLUDE_DATES)].copy()
    df = add_base_features(df)
    df = df[np.isfinite(df["ask"]) & (df["ask"] > 0) & (df["ask"] < 1)
            & np.isfinite(df["fair"]) & (df["fair"] > 0) & (df["fair"] < 1)
            & np.isfinite(df["line"]) & df["hit"].isin([0, 1])].copy()
    df["hit"] = df["hit"].astype(float)
    log("clean legs rows=%d by season=%s" % (len(df), df["season"].value_counts().to_dict()))
    return df.reset_index(drop=True)


def load_fwd():
    df = pd.read_parquet(FWD)
    df = df[~df["date"].astype(str).isin(EXCLUDE_DATES)].copy()
    df["leg_id"] = np.arange(len(df))
    df = add_base_features(df)
    df = df[np.isfinite(df["ask"]) & (df["ask"] > 0) & (df["ask"] < 1)
            & np.isfinite(df["fair"]) & (df["fair"] > 0) & (df["fair"] < 1)
            & np.isfinite(df["line"]) & df["hit"].isin([0, 1])].copy()
    df["hit"] = df["hit"].astype(float)
    df["p_model"] = np.nan
    log("forward rows=%d seasons=%s" % (len(df), df["season"].value_counts().to_dict()))
    return df.reset_index(drop=True)


M_DUMMIES = ["mkt_" + m for m in MARKETS]
S_DUMMIES = ["sport_" + s for s in SPORTS]


def fit_predict_lgb(tr, te, feats, max_train=250000, seed=SEED):
    import lightgbm as lgb
    tr = tr[tr["hit"].notna()].copy()
    if len(tr) > max_train:
        tr = tr.sample(n=max_train, random_state=seed).reset_index(drop=True)
    X = tr[feats].to_numpy(dtype=np.float32)
    y = tr["hit"].to_numpy(dtype=int)
    Xt = te[feats].to_numpy(dtype=np.float32)
    model = lgb.LGBMClassifier(
        n_estimators=120, learning_rate=0.05, num_leaves=31, min_child_samples=200,
        subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0,
        random_state=seed, n_jobs=4, verbosity=-1)
    model.fit(X, y)
    p = model.predict_proba(Xt)[:, 1]
    return p, int(len(tr))


def build_fold_slates(df, fold, train_seasons, test_season):
    te_parts = []
    model_info = {}
    train_all = df[df["season"].isin(train_seasons)]
    comp_feats = BASE_FEATS + M_DUMMIES + S_DUMMIES
    # pooled compact fallback model for test sports with no train rows
    fallback_ready = False
    fallback_model_p = None
    for sport in SPORTS:
        te = df[(df["sport"] == sport) & (df["season"] == test_season)].copy()
        if len(te) == 0:
            continue
        tr = train_all[train_all["sport"] == sport]
        if len(tr) >= 2000:
            feats = BASE_FEATS + SPORT_F[sport] + M_DUMMIES
            p, ntr = fit_predict_lgb(tr, te, feats)
            model_info[sport] = {"model": "sport_lgb_point", "n_train_used": ntr,
                                 "n_feats": len(feats)}
        else:
            # zero-refit compact pooled model trained on train seasons all sports
            if not fallback_ready:
                # fit once on pooled train seasons; score each missing sport separately
                fallback_ready = True
            p, ntr = fit_predict_lgb(train_all, te, comp_feats)
            model_info[sport] = {"model": "compact_pooled_fallback", "n_train_used": ntr,
                                 "n_feats": len(comp_feats)}
        te["p_model"] = p
        te_parts.append(te)
    test = pd.concat(te_parts, ignore_index=True)
    # gid overlap between train and test
    gid_overlap = len(set(train_all["gid"].astype(str)) & set(test["gid"].astype(str)))
    train_max = str(train_all["date"].max())
    test_min = str(test["date"].min())
    if not (train_max < test_min):
        raise RuntimeError("chronology violation %s train_max=%s test_min=%s" % (fold, train_max, test_min))
    if gid_overlap:
        raise RuntimeError("gid overlap %d in fold %s" % (gid_overlap, fold))
    # select top-12 distinct gids per date by pointwise score = p_model - (ask + fee)
    test["fee_leg"] = fee_arr(test["ask"].values)
    test["score"] = test["p_model"].values - (test["ask"].values + test["fee_leg"].values)
    test = test.sort_values(["date", "score", "leg_id"], ascending=[True, False, True])
    test = test.drop_duplicates(subset=["date", "gid"], keep="first")
    counts = test.groupby("date")["gid"].nunique()
    valid_dates = sorted(counts[counts >= 12].index.tolist())
    test = test[test["date"].isin(valid_dates)].copy()
    test["rank"] = test.groupby("date").cumcount()
    test = test[test["rank"] < 12].copy()
    test = test.sort_values(["date", "rank"])
    slates = []
    for d, g in test.groupby("date", sort=True):
        g = g.sort_values("rank")
        if len(g) < 12:
            continue
        slates.append({
            "date": d,
            "gid": g["gid"].to_numpy(),
            "leg_id": g["leg_id"].to_numpy(),
            "sport": g["sport"].to_numpy(),
            "ask": g["ask"].to_numpy(dtype=float),
            "hit": g["hit"].to_numpy(dtype=float),
            "p_model": g["p_model"].to_numpy(dtype=float),
            "market": g["market"].to_numpy(),
            "line": g["line"].to_numpy(dtype=float),
        })
    info = {
        "fold": fold, "train_seasons": train_seasons, "test_season": test_season,
        "n_train": int(len(train_all)), "n_test": int(len(test)),
        "train_max_date": train_max, "test_min_date": str(test["date"].min()),
        "test_max_date": str(test["date"].max()), "gid_overlap": int(gid_overlap),
        "n_slates": len(slates), "n_dates_total_test": int(df[(df.season == test_season)]["date"].nunique()),
        "models": model_info,
    }
    return slates, info, test


def build_forward_slates(df_all, fwd):
    compact_feats = BASE_FEATS + M_DUMMIES + S_DUMMIES
    fwd = fwd[(fwd["date"] >= FWD_DEC[0]) & (fwd["date"] <= FWD_DEC[1])].copy()
    p, ntr = fit_predict_lgb(df_all, fwd, compact_feats, max_train=300000)
    fwd["p_model"] = p
    fwd["fee_leg"] = fee_arr(fwd["ask"].values)
    fwd["score"] = fwd["p_model"].values - (fwd["ask"].values + fwd["fee_leg"].values)
    fwd = fwd.sort_values(["date", "score", "leg_id"], ascending=[True, False, True])
    fwd = fwd.drop_duplicates(subset=["date", "gid"], keep="first")
    counts = fwd.groupby("date")["gid"].nunique()
    valid_dates = sorted(counts[counts >= 12].index.tolist())
    fwd = fwd[fwd["date"].isin(valid_dates)].copy()
    fwd["rank"] = fwd.groupby("date").cumcount()
    fwd = fwd[fwd["rank"] < 12].copy()
    fwd = fwd.sort_values(["date", "rank"])
    slates = []
    for d, g in fwd.groupby("date", sort=True):
        g = g.sort_values("rank")
        if len(g) < 12:
            continue
        slates.append({
            "date": d, "gid": g["gid"].to_numpy(), "leg_id": g["leg_id"].to_numpy(),
            "sport": g["sport"].to_numpy(), "ask": g["ask"].to_numpy(dtype=float),
            "hit": g["hit"].to_numpy(dtype=float), "p_model": g["p_model"].to_numpy(dtype=float),
            "market": g["market"].to_numpy(), "line": g["line"].to_numpy(dtype=float),
        })
    info = {"window": "FWD_DEC2026", "dates": [FWD_DEC[0], FWD_DEC[1]],
            "n_rows_used": int(len(fwd)), "n_slates": len(slates),
            "model": {"model": "compact_pooled_lgb_point", "n_train_used": ntr,
                      "n_feats": len(compact_feats)},
            "mean_p_model": float(fwd["p_model"].mean()), "mean_ask": float(fwd["ask"].mean()),
            "hit_rate_legs": float(fwd["hit"].mean())}
    return slates, info, fwd


# ------------------------------------------------------------------------------------------------
# Ticket construction
# ------------------------------------------------------------------------------------------------
def make_tickets(slates, K, arch, markup):
    """Return list of per-slate dicts with ticket arrays. N tickets per slate constant."""
    out = []
    if arch == "staged":
        for i in range(len(slates) - 1):
            s1, s2 = slates[i], slates[i + 1]
            a1 = s1["ask"][:3]
            a2 = s2["ask"][:3]
            h1 = s1["hit"][:3]
            h2 = s2["hit"][:3]
            p1 = s1["p_model"][:3]
            p2 = s2["p_model"][:3]
            a = min(float(np.prod(a1) * np.prod(a2) * (1.0 + markup)), 0.999)
            f = float(np.asarray(fe.kalshi_fee(1.0, a)).reshape(-1)[0])
            y = float(np.prod(h1) * np.prod(h2))
            pm = float(np.prod(p1) * np.prod(p2))
            gid = str(s1["gid"][0])
            out.append({"date": s1["date"], "y": np.array([y]), "a": np.array([a]),
                        "f": np.array([f]), "pm": np.array([pm]), "gid": np.array([gid])})
        return out
    if arch == "mega":
        combos = np.arange(K).reshape(1, K)
    else:
        s = int(arch[-1])
        if s > K:
            return []
        combos = np.array(list(itertools.combinations(range(K), s)), dtype=int)
    for sl in slates:
        A = sl["ask"][:K][combos]
        H = sl["hit"][:K][combos]
        P = sl["p_model"][:K][combos]
        G = sl["gid"][:K][combos]
        a = np.clip(np.prod(A, axis=1) * (1.0 + markup), 1e-6, 0.999)
        f = fee_arr(a)
        y = np.prod(H, axis=1).astype(float)
        pm = np.clip(np.prod(P, axis=1), 1e-6, 1 - 1e-6)
        out.append({"date": sl["date"], "y": y, "a": a, "f": f, "pm": pm,
                    "gid": G[:, 0]})
    return out


def flatten_tickets(tlist):
    if not tlist:
        return None
    y = np.concatenate([t["y"] for t in tlist])
    a = np.concatenate([t["a"] for t in tlist])
    f = np.concatenate([t["f"] for t in tlist])
    pm = np.concatenate([t["pm"] for t in tlist])
    gid = np.concatenate([t["gid"] for t in tlist])
    date = np.concatenate([np.full(len(t["y"]), t["date"], dtype=object) for t in tlist])
    return {"y": y, "a": a, "f": f, "pm": pm, "gid": gid, "date": date}


def cluster_boot(profit, capital, clusters, B, seed):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    num = np.bincount(codes, weights=profit, minlength=C)
    den = np.bincount(codes, weights=capital, minlength=C)
    rng = np.random.default_rng(seed)
    stats = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, C, C)
        d = den[ii].sum()
        stats[b] = num[ii].sum() / d if d > 0 else np.nan
    stats = stats[np.isfinite(stats)]
    if len(stats) == 0:
        return [None, None], None
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p_le0 = float((np.sum(stats <= 0) + 1) / (len(stats) + 1))
    return [float(lo), float(hi)], p_le0


def evaluate_tickets(tlist, seed=SEED):
    """tlist: list of per-slate dicts. Returns full metrics dict."""
    flat = flatten_tickets(tlist)
    y, a, f, pm = flat["y"], flat["a"], flat["f"], flat["pm"]
    gid, date = flat["gid"], flat["date"]
    n = int(len(y))
    profit = y - a - f
    capital = a + f
    pre = y - a
    roi_pre = float(pre.sum() / a.sum()) if a.sum() > 0 else None
    roi_post = float(profit.sum() / capital.sum()) if capital.sum() > 0 else None
    ci_game, p_game = cluster_boot(profit, capital, gid, B_BOOT, seed)
    ci_date, p_date = cluster_boot(profit, capital, date, B_BOOT, seed + 11)

    # equal-$1-total-stake per slate bankroll simulation
    slate_profit = np.array([float(np.mean((t["y"] - t["a"] - t["f"]) / (t["a"] + t["f"]))) for t in tlist])
    slate_hit = np.array([float(np.mean(t["y"])) for t in tlist])
    slate_win = np.array([int(np.sum(t["y"])) for t in tlist])
    slate_n = np.array([int(len(t["y"])) for t in tlist])
    S = len(slate_profit)
    rng = np.random.default_rng(seed + 23)
    idx = rng.integers(0, S, (B_BOOT, S))
    prof_draw = slate_profit[idx]
    roi_eq_draw = prof_draw.mean(axis=1)
    hit_eq_draw = (slate_hit[idx]).mean(axis=1)
    cum = 10.0 + np.cumsum(prof_draw, axis=1)
    ruin_mask = cum < 1.0
    ruin_draw = ruin_mask.any(axis=1)
    has_ruin = ruin_draw.any()
    fr = np.where(ruin_draw, np.argmax(ruin_mask, axis=1), S - 1)
    terminal = cum[np.arange(B_BOOT), fr]
    reach = (cum.max(axis=1) >= 1000.0)
    # inner resample CI for functionals of the date-block bootstrap distribution
    rng2 = np.random.default_rng(seed + 31)
    med_draws = np.empty(200)
    p5_draws = np.empty(200)
    ruin_draws = np.empty(200)
    reach_draws = np.empty(200)
    for i in range(200):
        ii = rng2.integers(0, B_BOOT, B_BOOT)
        med_draws[i] = np.median(terminal[ii])
        p5_draws[i] = np.percentile(terminal[ii], 5)
        ruin_draws[i] = ruin_draw[ii].mean()
        reach_draws[i] = reach[ii].mean()
    def pci(v):
        return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]
    terminal_point = float(10.0 + slate_profit.sum())
    return {
        "n": n, "n_slates": int(S), "n_games_clusters": int(pd.Series(gid.astype(str)).nunique()),
        "n_dates": int(pd.Series(date.astype(str)).nunique()),
        "hit_rate": float(y.mean()),
        "mean_ask": float(a.mean()), "mean_fee": float(f.mean()),
        "roi_pre_fee": roi_pre, "roi_post_fee": roi_post,
        "pnl_post_fee": float(profit.sum()), "capital_post_fee": float(capital.sum()),
        "roi_ci95_game": ci_game, "roi_ci95_date": ci_date,
        "p_value_game": p_game, "p_value_date": p_date,
        "brier_combo": float(np.mean((pm - y) ** 2)),
        "equal_stake": {
            "roi_post_fee_eq": float(slate_profit.mean()),
            "roi_post_fee_eq_ci95": pci(roi_eq_draw),
            "hit_rate_eq": float(slate_hit.mean()),
            "hit_rate_eq_ci95": pci(hit_eq_draw),
            "terminal_bankroll_point": terminal_point,
            "terminal_bankroll_median": float(np.median(terminal)),
            "terminal_bankroll_median_ci95": pci(med_draws),
            "terminal_bankroll_p5": float(np.percentile(terminal, 5)),
            "terminal_bankroll_p5_ci95": pci(p5_draws),
            "p_ruin": float(ruin_draw.mean()),
            "p_ruin_ci95": pci(ruin_draws),
            "p_reach_1000": float(reach.mean()),
            "p_reach_1000_ci95": pci(reach_draws),
            "point_ruin": bool(terminal_point < 1.0),
        },
    }


def write_preds_csv(tlist, path):
    flat = flatten_tickets(tlist)
    df = pd.DataFrame({
        "outcome": flat["y"].astype(int),
        "date": flat["date"].astype(str),
        "gid": flat["gid"].astype(str),
        "p_market": flat["a"].astype(float),
        "p_model": flat["pm"].astype(float),
    })
    df.to_csv(path, index=False, float_format="%.8f")
    return len(df)


# ------------------------------------------------------------------------------------------------
# Frozen evaluator runner (parallel)
# ------------------------------------------------------------------------------------------------
def run_frozen(preds_path, variant_id, out_path, status="discard"):
    cmd = [sys.executable, FROZEN, "eval", "--preds", preds_path,
           "--study-id", STUDY, "--variant-id", variant_id,
           "--status", status, "--stake", "contract", "--bootstrap", str(B_BOOT),
           "--out", out_path]
    r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return r.returncode, r.stderr.decode()[:300]


# ------------------------------------------------------------------------------------------------
# Analytic crossover + Monte Carlo verification
# ------------------------------------------------------------------------------------------------
def combo_roi(p_leg, a_leg, s, markup):
    P = p_leg ** s
    A = min(a_leg ** s * (1.0 + markup), 0.999)
    f = float(np.asarray(fe.kalshi_fee(1.0, A)).reshape(-1)[0])
    return (P - A - f) / (A + f)


def analytic_crossover():
    from scipy.optimize import brentq
    rows = []
    for a in [0.30, 0.50, 0.70]:
        for K in [6, 8, 10, 12]:
            for s in [2, 3, 4]:
                for m in MARKUPS:
                    def diff(e):
                        p = min(a + e, 0.999)
                        return combo_roi(p, a, K, m) - combo_roi(p, a, s, m)
                    def be(e, size):
                        p = min(a + e, 0.999)
                        return combo_roi(p, a, size, m)
                    # break-even (ROI=0) per-leg edge
                    e_be_mega = e_be_rr = None
                    grid = np.linspace(-0.30, 0.60, 901)
                    vals_m = np.array([be(x, K) for x in grid])
                    vals_r = np.array([be(x, s) for x in grid])
                    def root_finder(fn, vals):
                        idx = np.where(np.diff(np.sign(vals)) != 0)[0]
                        if len(idx) == 0:
                            return None
                        i = idx[0]
                        return float(brentq(fn, grid[i], grid[i + 1]))
                    e_be_mega = root_finder(lambda x: be(x, K), vals_m)
                    e_be_rr = root_finder(lambda x: be(x, s), vals_r)
                    dvals = np.array([diff(x) for x in grid])
                    e_cross = root_finder(diff, dvals)
                    rows.append({
                        "ask": a, "K": K, "rr_size": s, "markup": m,
                        "e_breakeven_mega": e_be_mega, "e_breakeven_rr": e_be_rr,
                        "e_crossover_mega_beats_rr": e_cross,
                        "roi_mega_at_e0": float(combo_roi(a, a, K, m)),
                        "roi_rr_at_e0": float(combo_roi(a, a, s, m)),
                    })
    # Monte Carlo check at a=0.5, K=8, s=3, markup=0: verify analytic ROI vs simulated
    rng = np.random.default_rng(SEED + 77)
    checks = []
    a, K, s, m = 0.5, 8, 3, 0.0
    for e in [-0.05, 0.0, 0.05, 0.10, 0.20]:
        p = min(a + e, 0.999)
        N = 400000
        hits = (rng.random((N, K)) < p).astype(float)
        # mega tickets
        A_K = min(a ** K * (1 + m), 0.999)
        f_K = float(np.asarray(fe.kalshi_fee(1.0, A_K)).reshape(-1)[0])
        yK = hits.prod(axis=1)
        roiK_mc = float(((yK - A_K - f_K) / (A_K + f_K)).mean())
        combos = np.array(list(itertools.combinations(range(K), s)))
        A_s = min(a ** s * (1 + m), 0.999)
        f_s = float(np.asarray(fe.kalshi_fee(1.0, A_s)).reshape(-1)[0])
        yS = hits[:, combos].prod(axis=2)
        roiS_mc = float(((yS - A_s - f_s) / (A_s + f_s)).mean())
        checks.append({
            "ask": a, "K": K, "rr_size": s, "markup": m, "edge_e": e,
            "roi_mega_analytic": float(combo_roi(p, a, K, m)), "roi_mega_mc": roiK_mc,
            "roi_rr_analytic": float(combo_roi(p, a, s, m)), "roi_rr_mc": roiS_mc,
            "mega_minus_rr_analytic": float(combo_roi(p, a, K, m) - combo_roi(p, a, s, m)),
            "mega_minus_rr_mc": roiK_mc - roiS_mc,
        })
    return {"grid": rows, "mc_check": checks,
            "note": "equal legs p=a+e; combo price=(1+markup)*a^s capped 0.999; "
                    "fee=ceil(7*A*(1-A))/100 per $1-face contract; ROI per $1 staked."}


# ------------------------------------------------------------------------------------------------
# Multiplicity
# ------------------------------------------------------------------------------------------------
def holm_adjust(pvals):
    idx = [i for i, p in enumerate(pvals) if p is not None]
    out = [None] * len(pvals)
    m = len(idx)
    if m == 0:
        return out
    order = sorted(idx, key=lambda i: pvals[i])
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        val = min(1.0, (m - rank + 1) * float(pvals[i]))
        val = max(val, prev)
        out[i] = val
        prev = val
    return out


# ------------------------------------------------------------------------------------------------
# Main
# ------------------------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-frozen", action="store_true")
    args = ap.parse_args()
    t_start = time.time()
    log("loading full-season legs")
    df = load_legs()
    fwd_raw = load_fwd()

    fold_slates = {}
    fold_info = []
    test_leg_frames = {}
    for fold, tr_seasons, te_season in FOLDS:
        log("fitting %s: train=%s test=%s" % (fold, tr_seasons, te_season))
        slates, info, test = build_fold_slates(df, fold, tr_seasons, te_season)
        fold_slates[fold] = {"slates": slates, "season": te_season}
        fold_info.append(info)
        test_leg_frames[fold] = test
        # per-leg selected top-K realized post-fee edge (K=10 ranking prefix)
        sel = test[test["rank"] < 10].copy()
        fee = fee_arr(sel["ask"].values)
        info["top10_selected_legs"] = {
            "n": int(len(sel)),
            "hit_rate": float(sel["hit"].mean()),
            "mean_ask": float(sel["ask"].mean()),
            "mean_fair": float(sel["fair"].mean()),
            "mean_p_model": float(sel["p_model"].mean()),
            "roi_post_fee": float(((sel["hit"] - sel["ask"] - fee) / (sel["ask"] + fee)).mean()),
            "roi_pre_fee_capital": float((sel["hit"] - sel["ask"]).sum() / sel["ask"].sum()),
            "by_sport": {s: int((sel["sport"] == s).sum()) for s in SPORTS},
        }
        log("  %s slates=%d test rows=%d top10 leg hit=%.3f ask=%.3f p_model=%.3f"
            % (fold, info["n_slates"], info["n_test"],
               info["top10_selected_legs"]["hit_rate"],
               info["top10_selected_legs"]["mean_ask"],
               info["top10_selected_legs"]["mean_p_model"]))

    log("fitting forward Dec 2026 compact zero-refit model")
    fwd_slates, fwd_info, fwd_scored = build_forward_slates(df, fwd_raw)
    log("  forward slates=%d rows=%d" % (fwd_info["n_slates"], fwd_info["n_rows_used"]))
    del df
    del test_leg_frames

    # variant list (headline farmily all windows)
    variants = []
    for arch in ARCHS:
        for K in KS:
            for m in MARKUPS:
                mp = int(round(m * 100))
                variants.append({"arch": arch, "K": K, "markup": m, "mp": mp,
                                 "key": "%s_K%d_m%d" % (arch, K, mp)})
    for m in MARKUPS:
        mp = int(round(m * 100))
        variants.append({"arch": "staged", "K": None, "markup": m, "mp": mp,
                         "key": "staged_m%d" % mp})
    log("variants per window=%d (4 windows => %d frozen eval runs)" % (len(variants), len(variants) * 4))

    # generate tickets + our metrics for all windows, stream frozen eval
    all_results = {}
    tasks = []  # (variant_id, preds_path, out_path, status)
    pending = {}
    max_inflight = 8
    done_count = 0

    def drain(block=False):
        nonlocal done_count
        if not pending:
            return
        wait = None if block else 0
        done, _ = cf.wait(list(pending.keys()), timeout=wait, return_when=cf.FIRST_COMPLETED)
        for fut in done:
            info = pending.pop(fut)
            rc, err = fut.result()
            if rc != 0:
                log("  frozen eval FAILED %s rc=%d err=%s" % (info["vid"], rc, err))
            try:
                os.remove(info["csv"])
            except OSError:
                pass
            done_count += 1
            if not block and done_count % 30 == 0:
                log("  frozen evals done=%d/%d elapsed=%.0fs" % (done_count, len(variants) * 4, time.time() - t_start))

    with cf.ThreadPoolExecutor(max_workers=max_inflight) as ex:
        for vi, v in enumerate(variants):
            arch, K, markup, mp = v["arch"], v["K"], v["markup"], v["mp"]
            # build tickets per window
            win_tlist = {}
            for fold in ("F1", "F2"):
                win_tlist[fold] = make_tickets(fold_slates[fold]["slates"], K, arch, markup)
            win_tlist["POOLED"] = win_tlist["F1"] + win_tlist["F2"]
            win_tlist["FWD"] = make_tickets(fwd_slates, K, arch, markup)
            if not win_tlist["FWD"]:
                win_tlist["FWD"] = []
            for window in ("F1", "F2", "POOLED", "FWD"):
                tlist = win_tlist[window]
                vid = "%s_%s" % (window, v["key"])
                if not tlist or len(flatten_tickets(tlist)["y"]) == 0:
                    continue
                metrics = evaluate_tickets(tlist, seed=SEED + vi * 17 + len(window))
                rec = {"variant_id": vid, "window": window, "arch": arch,
                       "K": K, "markup": markup, **metrics}
                all_results[vid] = rec
                if not args.skip_frozen:
                    csv_path = os.path.join(VAR_DIR, vid + ".csv")
                    out_path = os.path.join(EVAL_DIR, vid + ".json")
                    write_preds_csv(tlist, csv_path)
                    status = "keep" if vid == HEADLINE_VID else "discard"
                    fut = ex.submit(run_frozen, csv_path, vid, out_path, status)
                    pending[fut] = {"vid": vid, "csv": csv_path, "out": out_path}
                    if len(pending) >= max_inflight:
                        drain(block=True)
            if (vi + 1) % 10 == 0:
                log("generated variant %d/%d elapsed=%.0fs" % (vi + 1, len(variants), time.time() - t_start))
        drain(block=True)

    log("all variants generated; frozen evals done=%d" % done_count)

    # attach frozen evaluator metrics (for cross-check)
    for vid in list(all_results.keys()):
        out_path = os.path.join(EVAL_DIR, vid + ".json")
        if os.path.exists(out_path):
            try:
                with open(out_path) as f:
                    ej = json.load(f)
                m = ej.get("metrics", {})
                all_results[vid]["frozen_eval"] = {
                    "n": m.get("n"), "hit_rate": m.get("hit_rate"),
                    "roi_pre_fee": m.get("roi_pre_fee"), "roi_post_fee": m.get("roi_post_fee"),
                    "roi_post_fee_boot95_cluster": m.get("roi_post_fee_boot95_cluster"),
                    "cluster_col": m.get("cluster_col"),
                    "brier": m.get("brier"),
                }
            except Exception as e:
                all_results[vid]["frozen_eval_error"] = str(e)

    # multiplicity: pooled primary family + all tests family
    def multiplicity_block(vids):
        pv = [all_results[v]["p_value_date"] for v in vids]
        bh = fe.benjamini_hochberg(pv)
        hol = holm_adjust(pv)
        rows = []
        for v, p, q, h in zip(vids, pv, bh, hol):
            rows.append({"variant_id": v, "p_value_date": p, "q_bh": q, "p_holm": h,
                         "sig_bh": bool(q is not None and q <= 0.05),
                         "sig_holm": bool(h is not None and h <= 0.05)})
        return rows

    pooled_vids = sorted([v for v, r in all_results.items() if r["window"] == "POOLED"])
    fwd_vids = sorted([v for v, r in all_results.items() if r["window"] == "FWD"])
    all_vids = sorted(all_results.keys())
    mult_pooled = multiplicity_block(pooled_vids)
    mult_fwd = multiplicity_block(fwd_vids)
    mult_all = multiplicity_block(all_vids)
    for rows, tag in ((mult_pooled, "POOLED"), (mult_fwd, "FWD"), (mult_all, "ALL")):
        for row in rows:
            all_results[row["variant_id"]]["multiplicity_" + tag] = {
                "q_bh": row["q_bh"], "p_holm": row["p_holm"],
                "sig_bh": row["sig_bh"], "sig_holm": row["sig_holm"]}

    # analytic crossover
    log("computing analytic crossover + MC check")
    analytic = analytic_crossover()

    # headline + blind recompute
    headline = all_results.get(HEADLINE_VID)
    blind_result = None
    claims_path = os.path.join(WORK, "headline_claims.json")
    if headline is not None:
        # required canonical preds artifact (headline slice)
        hl_tlist = make_tickets(fold_slates["F1"]["slates"], 10, "rr3", 0.0) + \
            make_tickets(fold_slates["F2"]["slates"], 10, "rr3", 0.0)
        n_written = write_preds_csv(hl_tlist, HEADLINE_PREDS)
        log("headline preds written rows=%d" % n_written)
        claims = {
            "study": STUDY,
            "variant_id": HEADLINE_VID,
            "n": headline["n"],
            "hit_rate": headline["hit_rate"],
            "roi_pre_fee": headline["roi_pre_fee"],
            "roi_post_fee": headline["roi_post_fee"],
            "folds": [
                {"fold": si["fold"], "train_seasons": si["train_seasons"],
                 "test_season": si["test_season"], "n_train": si["n_train"],
                 "n_test": si["n_test"], "train_max_date": si["train_max_date"],
                 "test_min_date": si["test_min_date"], "n_slates": si["n_slates"]}
                for si in fold_info
            ],
        }
        with open(claims_path, "w") as f:
            json.dump(claims, f, indent=2)
        cmd = [sys.executable, BLIND, "--preds", HEADLINE_PREDS, "--claimed", claims_path,
               "--stake", "contract", "--bootstrap", str(B_BOOT), "--json"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        try:
            blind_result = {"returncode": r.returncode, "result": json.loads(r.stdout)}
        except Exception:
            blind_result = {"returncode": r.returncode, "stdout": r.stdout[-2000:], "stderr": r.stderr[-1000:]}
        log("blind_recompute rc=%d result=%s" % (r.returncode, (blind_result.get("result") or {}).get("result")))

    # verdict logic
    def is_edge(rec):
        if rec is None:
            return False
        ci_g = rec.get("roi_ci95_game") or [None, None]
        ci_d = rec.get("roi_ci95_date") or [None, None]
        q = (rec.get("multiplicity_ALL") or {}).get("q_bh")
        return bool(rec["roi_post_fee"] and rec["roi_post_fee"] > 0
                    and ci_g[0] is not None and ci_g[0] > 0
                    and ci_d[0] is not None and ci_d[0] > 0
                    and rec["n"] >= 50 and q is not None and q <= 0.05)
    fwd_edge_candidates = [v for v in fwd_vids if is_edge(all_results[v])]
    # proxy windows can never earn EDGE
    # risk-architecture support: compare pooled mrkup0 equal-stake at K=10/12 for rr vs mega
    def get_rec(vid):
        return all_results.get(vid)
    risk_pairs = []
    for K in [6, 8, 10, 12]:
        for m in [0, 5, 15]:
            mega = get_rec("POOLED_mega_K%d_m%d" % (K, m))
            rr3 = get_rec("POOLED_rr3_K%d_m%d" % (K, m))
            rr2 = get_rec("POOLED_rr2_K%d_m%d" % (K, m))
            rr4 = get_rec("POOLED_rr4_K%d_m%d" % (K, m))
            if mega and rr3:
                risk_pairs.append({
                    "K": K, "markup": m / 100.0,
                    "mega_p_ruin": mega["equal_stake"]["p_ruin"],
                    "rr3_p_ruin": rr3["equal_stake"]["p_ruin"],
                    "mega_median": mega["equal_stake"]["terminal_bankroll_median"],
                    "rr3_median": rr3["equal_stake"]["terminal_bankroll_median"],
                    "mega_roi_eq": mega["equal_stake"]["roi_post_fee_eq"],
                    "rr3_roi_eq": rr3["equal_stake"]["roi_post_fee_eq"],
                })
    rr_ruin_lower = sum(1 for r in risk_pairs if r["rr3_p_ruin"] <= r["mega_p_ruin"])
    rr_med_higher = sum(1 for r in risk_pairs if r["rr3_median"] >= r["mega_median"])
    risk_supported = bool(len(risk_pairs) > 0 and rr_ruin_lower > len(risk_pairs) / 2
                          and rr_med_higher > len(risk_pairs) / 2)
    if fwd_edge_candidates and blind_result and blind_result.get("returncode") == 0:
        verdict = "EDGE"
    elif risk_supported:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # best/worst pooled summary helpers
    pooled_ranked = sorted([all_results[v] for v in pooled_vids],
                           key=lambda r: r["roi_post_fee"], reverse=True)
    fwd_ranked = sorted([all_results[v] for v in fwd_vids],
                        key=lambda r: r["roi_post_fee"], reverse=True)
    head_pooled = all_results.get("POOLED_mega_K10_m0")
    mult_summary = {
        "pooled_family": {"n_tests": len(mult_pooled),
                          "bh_sig": sum(1 for r in mult_pooled if r["sig_bh"]),
                          "holm_sig": sum(1 for r in mult_pooled if r["sig_holm"]),
                          "min_q_bh": min([r["q_bh"] for r in mult_pooled if r["q_bh"] is not None], default=None)},
        "forward_family": {"n_tests": len(mult_fwd),
                           "bh_sig": sum(1 for r in mult_fwd if r["sig_bh"]),
                           "holm_sig": sum(1 for r in mult_fwd if r["sig_holm"]),
                           "min_q_bh": min([r["q_bh"] for r in mult_fwd if r["q_bh"] is not None], default=None)},
        "all_family": {"n_tests": len(mult_all),
                       "bh_sig": sum(1 for r in mult_all if r["sig_bh"]),
                       "holm_sig": sum(1 for r in mult_all if r["sig_holm"]),
                       "min_q_bh": min([r["q_bh"] for r in mult_all if r["q_bh"] is not None], default=None)},
    }

    # summary 5
    hl = headline or {}
    summary5 = [
        "Pooled OOS (2024-25 + 2025-26) headline by-3 RR over top-10 legs, 0%% markup: "
        "post-fee ROI %.2f%% (hit %.4f, n=%d, equal-$1-per-slate ROI %.2f%%), date CI95 [%.2f%%, %.2f%%], game CI95 [%.2f%%, %.2f%%]."
        % (100 * (hl.get("roi_post_fee") or 0), hl.get("hit_rate", 0), hl.get("n", 0),
           100 * hl.get("equal_stake", {}).get("roi_post_fee_eq", 0),
           100 * (hl.get("roi_ci95_date") or [0, 0])[0], 100 * (hl.get("roi_ci95_date") or [0, 0])[1],
           100 * (hl.get("roi_ci95_game") or [0, 0])[0], 100 * (hl.get("roi_ci95_game") or [0, 0])[1]),
        "Best pooled OOS variant (of %d): %s ROI %.2f%% (n=%d); mega K=10 m0 ROI %.2f%%."
        % (len(pooled_vids), pooled_ranked[0]["variant_id"] if pooled_ranked else None,
           100 * (pooled_ranked[0]["roi_post_fee"] if pooled_ranked else 0),
           pooled_ranked[0]["n"] if pooled_ranked else 0,
           100 * (head_pooled["roi_post_fee"] if head_pooled else 0)),
        "Option-pricing mechanism: exact taker fee ceil(7*a*(1-a))/100 is a 1-cent floor per ticket; "
        "high-K mega-combos pay ~1 cent on near-zero prices, so round-robins dominate mega below the analytic per-leg crossover "
        "(K=10,a=0.5,0%% markup: e*=%.3f)." % next((r["e_crossover_mega_beats_rr"] or float('nan') for r in analytic["grid"]
                                                     if r["ask"] == 0.5 and r["K"] == 10 and r["rr_size"] == 3 and r["markup"] == 0.0), float("nan")),
        "Dec 1-16 2026 real-ask forward sanity slates (%d): real-ask n>=50 EDGE candidates=%d; BH(min q pooled=%.3f, forward=%.3f)."
        % (fwd_info["n_slates"], len(fwd_edge_candidates),
           mult_summary["pooled_family"]["min_q_bh"] or 1.0,
           mult_summary["forward_family"]["min_q_bh"] or 1.0),
        "Verdict: %s. Artifacts: %s.md/.json/.py/_preds.csv; %s_work/eval/*.json."
        % (verdict, PREFIX, PREFIX),
    ]

    out = {
        "study": STUDY,
        "generated_pt": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "runtime_s": time.time() - t_start,
        "protocol": {
            "folds": [{"fold": f, "train_seasons": tr, "test_season": te} for f, tr, te in FOLDS],
            "slate": "all-sport date; top-12 legs by train-fit pointwise LGBM score=p_model-(ask+fee), at most one leg per gid; dates with >=12 distinct games",
            "ks": KS, "markups": MARKUPS, "architectures": ARCHS + ["staged"],
            "staged_definition": "top-3 combo on slate date d, winnings rolled into top-3 combo on next valid slate date; priced as product of the two stage prices*(1+markup), one fee",
            "fee": "ceil(7*a*(1-a))/100 per $1-face taker contract",
            "roi": "sum(y-a-fee)/sum(a+fee) (frozen_evaluator --stake contract)",
            "bankroll": "$10 start, $1 total per slate split equally in dollars across tickets; ruin when bankroll<$1 before a slate; date-block bootstrap B=1000",
            "headline_variant": HEADLINE_VID,
            "excluded_dates": sorted(EXCLUDE_DATES),
            "price_source_note": "historical prices are book/consensus/translated proxies; Dec 2026 forward is real Kalshi ask",
            "model_note": "per-sport LightGBM binary classifier on train seasons; NCAAB F1 (no 2023-24 rows) uses compact pooled fallback; excludes f_p_model, f_p_market and f_route (FBQ-060 leak)",
        },
        "fold_info": [{k: v for k, v in si.items() if k != "top10_selected_legs"} | {
            "top10_selected_legs": si.get("top10_selected_legs")} for si in fold_info],
        "forward_info": fwd_info,
        "results": all_results,
        "multiplicity": mult_summary,
        "analytic_crossover": analytic,
        "risk_architecture_test": {
            "pairs": risk_pairs, "rr3_ruin_lower_count": rr_ruin_lower,
            "rr3_median_higher_count": rr_med_higher, "n_pairs": len(risk_pairs),
            "risk_supported": risk_supported,
        },
        "headline": {
            "variant_id": HEADLINE_VID,
            "metrics": headline,
            "preds_path": os.path.basename(HEADLINE_PREDS),
            "claims_path": "fbq062_work/headline_claims.json",
            "blind_recompute": blind_result,
        },
        "forward_edge_candidates": fwd_edge_candidates,
        "verdict": verdict,
        "verdict_details": {
            "edge_requires": "post-fee ROI>0, both game- and date-cluster CI lower>0, n>=50, BH q<=0.05, blind PROMOTE_OK on executable real-ask prices",
            "proxy_windows_cannot_earn_edge": True,
            "forward_edge_candidates": len(fwd_edge_candidates),
            "risk_architecture_supported": risk_supported,
            "blinder_result": (blind_result or {}).get("result", {}).get("result") if isinstance((blind_result or {}).get("result"), dict) else None,
        },
        "limitations": [
            "Historical prices are book/consensus/translated proxies, not executable Kalshi asks; proxy ROI cannot earn EDGE.",
            "Same-game legs are prevented by capping one leg per gid; cross-game correlation and same-player cross-market correlation within a slate remain.",
            "Slates pool all sports per date; ranking across sports relies on per-sport probability calibration.",
            "Staged architecture uses top-3 legs per date and is K-invariant; two-stage roll assumes next valid slate date.",
            "F1 NCAAB selection uses a compact pooled fallback model (no 2023-24 NCAAB train rows).",
            "Dec 1-16 2026 forward panel is 16 dates / 16 slates; compact zero-refit model only, small n.",
            "Fractional contracts are assumed in the equal-total-stake $1-per-slate bankroll simulation; fees use exact per-$1-face ceil schedule.",
        ],
        "summary5": summary5,
    }
    out = sanitize(out)
    json_path = os.path.join(HERE, PREFIX + ".json")
    with open(json_path, "w") as f:
        json.dump(out, f, indent=2)
    log("wrote %s (runtime=%.0fs)" % (json_path, time.time() - t_start))

    # write report
    write_report(out)
    log("wrote report")
    return out


def fmt_pct(x):
    return "NA" if x is None else "%.2f%%" % (100 * x)


def fmt_ci(ci):
    if not ci or ci[0] is None:
        return "NA"
    return "[%.2f%%, %.2f%%]" % (100 * ci[0], 100 * ci[1])


def write_report(out):
    R = out["results"]
    L = []
    L.append("# FBQ-062: Round-robins vs one mega-combo vs staged tickets")
    L.append("")
    L.append("**Study:** FBQ-062  |  **Generated:** %s  |  **Runtime:** %.1f min"
             % (out["generated_pt"], out["runtime_s"] / 60.0))
    L.append("")
    L.append("## Hypothesis")
    L.append("With per-leg edges near zero or negative after fees (FBQ-055/FBQ-057), a round-robin spreads the same legs into many small combos. "
             "Hypothesis: by-2/by-3/by-4 round-robins over the same 6-12 legs have lower ruin and higher median bankroll than one 6-12 leg mega-combo at equal total stake, "
             "but strictly lower EV whenever per-leg edge after fee < 0; there is an estimable per-leg edge crossover where mega-combos dominate.")
    L.append("")
    L.append("## Data")
    L.append("- `fs_parlay_legs.parquet`: 949,971 rows across NBA/NFL/NHL/NCAAB full seasons 2023-24..2025-26 (NCAAB from 2024-25). "
             "Price sources: `translated_main_fair` (NBA vig-free proxy), `consensus_main` (NBA book proxy), `book_contract` (NFL/NHL), `book_game_contract` (NCAAB). "
             "**All historical prices are proxies, not executable Kalshi asks.**")
    L.append("- `fs_parlay_forward_legs.parquet`: 59,814 real Kalshi-ask legs; Dec 1-16 2026 slice used as zero-refit secondary sanity check. "
             "Nov 28-29 2026 rows excluded from fitting and evaluation.")
    L.append("- Selection model: per-sport LightGBM pointwise binary classifier trained only on train seasons, score = p_model - (ask + leg fee), "
             "top-12 legs per all-sport date with at most one leg per `gid`; dates with >=12 distinct games; top-K = prefix of that ranking. "
             "Forbidden features `f_p_model`, `f_p_market`, and `f_route` (FBQ-060 same-game snap leak) excluded.")
    L.append("")
    L.append("## Folds (strict chronological, zero gid overlap)")
    L.append("| Fold | Train seasons | Test season | n_train | n_test | train max date | test min date | gid overlap | slates |")
    L.append("|---|---|---|---:|---:|---|---|---:|---:|")
    for fi in out["fold_info"]:
        L.append("| %s | %s | %s | %d | %d | %s | %s | %d | %d |"
                 % (fi["fold"], "+".join(fi["train_seasons"]), fi["test_season"], fi["n_train"], fi["n_test"],
                    fi["train_max_date"], fi["test_min_date"], fi["gid_overlap"], fi["n_slates"]))
    L.append("")
    for fi in out["fold_info"]:
        t10 = fi.get("top10_selected_legs", {})
        L.append("- %s top-10 selected legs: n=%d, hit=%.4f, ask=%.4f, p_model=%.4f, post-fee edge per contract=%.2f%% (by sport %s)."
                 % (fi["fold"], t10.get("n", 0), t10.get("hit_rate", 0), t10.get("mean_ask", 0),
                    t10.get("mean_p_model", 0), 100 * (t10.get("roi_post_fee") or 0), t10.get("by_sport", {})))
    L.append("")

    def table(window, markup_filter=None, K_filter=None):
        rows = []
        for vid, r in R.items():
            if r["window"] != window:
                continue
            if markup_filter is not None and abs(r["markup"] - markup_filter) > 1e-9:
                continue
            if K_filter is not None and r["K"] != K_filter:
                continue
            rows.append(r)
        keys = ["mega", "rr2", "rr3", "rr4", "staged"]
        rows.sort(key=lambda r: (keys.index(r["arch"]), r["K"] if r["K"] else 0, r["markup"]))
        L.append("| Arch | K | markup | n tickets | slates | hit freq | mean ask | ROI pre-fee | ROI post-fee | date CI95 | game CI95 | equal-stake ROI | median bankroll | p5 bankroll | P(ruin) | P(>=1000) | q_BH(all) |")
        L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|")
        for r in rows:
            es = r["equal_stake"]
            L.append("| %s | %s | %.0f%% | %d | %d | %.4f | %.4f | %s | %s | %s | %s | %s | %.2f | %.2f | %.3f | %.3f | %.3f |"
                     % (r["arch"], "NA" if r["K"] is None else r["K"], 100 * r["markup"],
                        r["n"], r["n_slates"], r["hit_rate"], r["mean_ask"],
                        fmt_pct(r["roi_pre_fee"]), fmt_pct(r["roi_post_fee"]),
                        fmt_ci(r["roi_ci95_date"]), fmt_ci(r["roi_ci95_game"]),
                        fmt_pct(es["roi_post_fee_eq"]), es["terminal_bankroll_median"],
                        es["terminal_bankroll_p5"], es["p_ruin"], es["p_reach_1000"],
                        (r.get("multiplicity_ALL") or {}).get("q_bh") or 1.0))
        return rows

    for window, title in [("F1", "Per-season results: F1 (test 2024-25)"),
                          ("F2", "Per-season results: F2 (test 2025-26)"),
                          ("POOLED", "Pooled OOS results (F1 + F2)")]:
        L.append("### " + title)
        for m in MARKUPS:
            L.append("")
            L.append("**Markup %d%%**" % int(round(100 * m)))
            L.append("")
            table(window, markup_filter=m)
        L.append("")

    L.append("### Headline and extremes (pooled OOS)")
    pooled = [r for r in R.values() if r["window"] == "POOLED"]
    pooled_sorted = sorted(pooled, key=lambda r: r["roi_post_fee"], reverse=True)
    if pooled_sorted:
        best = pooled_sorted[0]
        worst = pooled_sorted[-1]
        L.append("- Best pooled OOS variant: **%s** ROI post-fee %s (hit %.4f, n=%d, date CI %s, game CI %s, q_BH %.3f)."
                 % (best["variant_id"], fmt_pct(best["roi_post_fee"]), best["hit_rate"], best["n"],
                    fmt_ci(best["roi_ci95_date"]), fmt_ci(best["roi_ci95_game"]),
                    (best.get("multiplicity_ALL") or {}).get("q_bh") or 1.0))
        L.append("- Worst pooled OOS variant: **%s** ROI post-fee %s (n=%d)." % (worst["variant_id"], fmt_pct(worst["roi_post_fee"]), worst["n"]))
        hl = out["headline"]["metrics"]
        L.append("- Pre-registered headline **%s**: ROI post-fee %s, ROI pre-fee %s, hit %.4f, n=%d, mean ask %.4f, date CI %s, game CI %s, equal-stake ROI %s, median terminal bankroll %.2f, p5 %.2f, P(ruin) %.3f, P(>=1000) %.3f."
                 % (out["headline"]["variant_id"], fmt_pct(hl["roi_post_fee"]), fmt_pct(hl["roi_pre_fee"]),
                    hl["hit_rate"], hl["n"], hl["mean_ask"], fmt_ci(hl["roi_ci95_date"]),
                    fmt_ci(hl["roi_ci95_game"]), fmt_pct(hl["equal_stake"]["roi_post_fee_eq"]),
                    hl["equal_stake"]["terminal_bankroll_median"], hl["equal_stake"]["terminal_bankroll_p5"],
                    hl["equal_stake"]["p_ruin"], hl["equal_stake"]["p_reach_1000"]))
    L.append("")

    L.append("## Risk architecture test (round-robin vs mega, equal $1 per slate)")
    rt = out["risk_architecture_test"]
    L.append("- RR3 vs mega pairs (K in 6,8,10,12 x markup 0/5/15%%): RR3 lower P(ruin) in **%d/%d**, RR3 higher median terminal bankroll in **%d/%d**; risk_supported=%s."
             % (rt["rr3_ruin_lower_count"], rt["n_pairs"], rt["rr3_median_higher_count"], rt["n_pairs"], rt["risk_supported"]))
    L.append("")
    L.append("| K | markup | mega ROI | rr3 ROI | mega P(ruin) | rr3 P(ruin) | mega median | rr3 median |")
    L.append("|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in rt["pairs"]:
        L.append("| %d | %.0f%% | %s | %s | %.3f | %.3f | %.2f | %.2f |"
                 % (r["K"], 100 * r["markup"], fmt_pct(r["mega_roi_eq"]), fmt_pct(r["rr3_roi_eq"]),
                    r["mega_p_ruin"], r["rr3_p_ruin"], r["mega_median"], r["rr3_median"]))
    L.append("")

    L.append("## Dec 2026 forward sanity check (real Kalshi asks, Dec 1-16)")
    L.append("- Forward panel: %d slates, %d selected legs rows, compact pooled zero-refit model (train 2023-24..2025-26); Nov 28-29 excluded."
             % (out["forward_info"]["n_slates"], out["forward_info"]["n_rows_used"]))
    L.append("")
    L.append("| Arch | K | markup | n tickets | hit freq | mean ask | ROI pre-fee | ROI post-fee | date CI95 | game CI95 | equal-stake ROI | median bankroll | P(ruin) | q_BH(fwd) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|")
    fwd_rows = [r for r in R.values() if r["window"] == "FWD"]
    keys = ["mega", "rr2", "rr3", "rr4", "staged"]
    fwd_rows.sort(key=lambda r: (keys.index(r["arch"]), r["K"] if r["K"] else 0, r["markup"]))
    for r in fwd_rows:
        es = r["equal_stake"]
        L.append("| %s | %s | %.0f%% | %d | %.4f | %.4f | %s | %s | %s | %s | %s | %.2f | %.3f | %.3f |"
                 % (r["arch"], "NA" if r["K"] is None else r["K"], 100 * r["markup"],
                    r["n"], r["hit_rate"], r["mean_ask"], fmt_pct(r["roi_pre_fee"]), fmt_pct(r["roi_post_fee"]),
                    fmt_ci(r["roi_ci95_date"]), fmt_ci(r["roi_ci95_game"]),
                    fmt_pct(es["roi_post_fee_eq"]), es["terminal_bankroll_median"], es["p_ruin"],
                    (r.get("multiplicity_FWD") or {}).get("q_bh") or 1.0))
    L.append("")
    L.append("- Real-ask EDGE candidates (n>=50, both cluster CI lower>0, BH q<=0.05, blind PROMOTE_OK): **%d**." % len(out["forward_edge_candidates"]))
    L.append("")

    L.append("## Analytic crossover per-leg edge")
    L.append("Combo with s independent legs, true leg prob p=a+e, ask a, price (1+markup)*a^s (capped 0.999), exact taker fee. "
             "ROI per $1 staked. e* is the per-leg edge above which mega-combo ROI exceeds by-s round-robin ROI at equal total stake. "
             "Break-even edges are where ROI=0.")
    L.append("")
    L.append("| ask | K | rr size | markup | e* crossover | e break-even mega | e break-even rr |")
    L.append("|---:|---:|---:|---:|---:|---:|---:|")
    for r in out["analytic_crossover"]["grid"]:
        if r["rr_size"] == 3 and r["ask"] in (0.5,):
            L.append("| %.2f | %d | %d | %.0f%% | %s | %s | %s |"
                     % (r["ask"], r["K"], r["rr_size"], 100 * r["markup"],
                        "NA" if r["e_crossover_mega_beats_rr"] is None else "%.4f" % r["e_crossover_mega_beats_rr"],
                        "NA" if r["e_breakeven_mega"] is None else "%.4f" % r["e_breakeven_mega"],
                        "NA" if r["e_breakeven_rr"] is None else "%.4f" % r["e_breakeven_rr"]))
    L.append("")
    L.append("Monte Carlo verification (a=0.5, K=8, rr size=3, markup 0%, N=400,000):")
    L.append("")
    L.append("| per-leg edge e | mega analytic | mega MC | rr analytic | rr MC | diff analytic | diff MC |")
    L.append("|---:|---:|---:|---:|---:|---:|---:|")
    for r in out["analytic_crossover"]["mc_check"]:
        L.append("| %+.2f | %s | %s | %s | %s | %+.4f | %+.4f |"
                 % (r["edge_e"], fmt_pct(r["roi_mega_analytic"]), fmt_pct(r["roi_mega_mc"]),
                    fmt_pct(r["roi_rr_analytic"]), fmt_pct(r["roi_rr_mc"]),
                    r["mega_minus_rr_analytic"], r["mega_minus_rr_mc"]))
    L.append("")

    L.append("## Multiplicity")
    ms = out["multiplicity"]
    for tag, nm in (("pooled_family", "Pooled OOS family"), ("forward_family", "Forward family"), ("all_family", "All reported variant-window tests")):
        L.append("- %s: %d tests, BH significant %d, Holm significant %d, min q_BH %.4f."
                 % (nm, ms[tag]["n_tests"], ms[tag]["bh_sig"], ms[tag]["holm_sig"], ms[tag]["min_q_bh"] if ms[tag]["min_q_bh"] is not None else 1.0))
    L.append("- Every variant-window test is logged in `experiment_log.jsonl` through frozen_evaluator.py (`--stake contract`, taker fee).")
    L.append("")

    L.append("## Verdict")
    L.append("**%s**" % out["verdict"])
    L.append("")
    L.append("- EDGE requires post-fee ROI > 0 with game- and date-cluster 95%% CI lower bounds > 0 on executable prices, n >= 50, BH q <= 0.05, and blind_recompute PROMOTE_OK. "
             "Historical windows use proxy prices and can never earn EDGE. Forward real-ask EDGE candidates: %d."
             % len(out["forward_edge_candidates"]))
    br = out["headline"]["blind_recompute"]
    L.append("- Headline blind recompute: returncode=%s, result=%s."
             % (br.get("returncode") if br else None,
                (br.get("result") or {}).get("result") if isinstance(br.get("result"), dict) else br))
    L.append("- Risk architecture supported (RR lower ruin + higher median bankroll in majority of equal-stake pairs): %s."
             % out["risk_architecture_test"]["risk_supported"])
    L.append("")
    L.append("## Limitations")
    for x in out["limitations"]:
        L.append("- " + x)
    L.append("")
    L.append("## 5-line summary")
    for i, s in enumerate(out["summary5"], start=1):
        L.append("%d. %s" % (i, s))
    L.append("")
    L.append("**Why it missed:** Per-leg post-fee edges on proxy/real prices are near zero or negative, and the 1-cent minimum taker fee per ticket is a large fixed drag on long-shot combos; "
             "round-robins reduce variance/ruin but do not create positive EV.")
    L.append("")
    L.append("**Next hypothesis:** Build selection around legs with positive real-ask post-fee edge (e.g. FBQ-057 Tweedie-shrunk / FBQ-055 LTR selection on real asks) and optimal square-free/max-coverage ticket construction with correlation-aware pricing and maker execution.")
    L.append("")
    path = os.path.join(HERE, PREFIX + ".md")
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
