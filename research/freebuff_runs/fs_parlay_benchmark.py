#!/usr/bin/env python3
"""FS-PARLAY: full-season walk-forward model benchmark per sport.

Runs on Agent37. Reads raw verification pickles/parquets from AGENT37_INPUT_DIR
(or --input-dir), builds a compact contract-level table, fits strictly
chronological walk-forward models (train on earlier seasons/dates only), and
writes compact results to AGENT37_OUTPUT_DIR:
  - fs_parlay_base_<sport>.parquet  (all full seasons, contract level, minimal)
  - fs_parlay_oos_<sport>.parquet   (test seasons 2024-25 and 2025-26)
  - fs_parlay_bench_<sport>.json    (metrics, calibration, ROI CIs, p-values)
"""
import argparse
import json
import os
import time
import warnings

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from scipy import stats
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.linear_model import PoissonRegressor
from sklearn.metrics import log_loss
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
import xgboost as xgb
import lightgbm as lgb

warnings.filterwarnings("ignore")

SEED = 20261227
FEE_RATE = 0.07
B_BOOT = 200

PROP_FILES = {
    "NBA": [
        "nba_points_scored.pkl", "nba_rebounds_scored.pkl",
        "nba_assists_scored.pkl", "nba_threes_scored.pkl",
    ],
    "NFL": [
        "nfl_receiving_yards_scored.pkl", "nfl_receptions_scored.pkl",
        "nfl_rushing_yards_scored.pkl",
    ],
    "NHL": [
        "nhl_points_scored.pkl", "nhl_sog_scored.pkl",
    ],
}

IDENT_COLS = [
    "event_id", "market", "player", "line", "gid", "pid", "actual", "y",
    "books", "market_p", "over_decimal", "under_decimal", "date", "team",
    "opp", "home",
]

FEATURE_CANDIDATES = [
    # strictly pregame / as-of features only (no postgame stat columns)
    "starter", "rest", "prior_depth", "prior_strength",
    "prior_rotation_absences", "strength_differential", "team_asof",
    "missed_previous", "player_rest", "back_to_back", "role_change",
    "rate_eb", "opp_ewm3", "opp_ewm5", "opp_ewm10", "opp_last5",
    "o_last5", "o_ewma3", "o_ewma5", "o_ewma10",
    "starter_ewm5", "pp_toi_ewm5", "pp_points_ewm5", "pp_unit_ewm5",
    "shifts_ewm5", "snap_pct_ewm5", "offense_snaps_ewm5",
    "target_share_ewm5", "air_yards_share_ewm5", "wopr_ewm5",
    "pass_rate_ewm5", "route_proxy_ewm5", "team_index",
]

SHORT_MARKET = {
    "player_points": "points", "player_rebounds": "rebounds",
    "player_assists": "assists", "player_threes": "threes",
    "player_receptions": "receptions", "player_receiving_yards": "rec_yards",
    "player_rushing_yards": "rush_yards",
    "player_shots_on_goal": "sog",
}


def logit_clip(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-5, 1 - 1e-5)
    return np.log(p / (1.0 - p))


def season_label_from_date(s):
    d = pd.to_datetime(s, errors="coerce")
    yr = d.dt.year
    mo = d.dt.month
    start = np.where(mo >= 8, yr, yr - 1)
    return pd.Series([f"{int(y)}-{str(int(y) + 1)[-2:]}" if pd.notna(y) else ""
                      for y in start], index=s.index)


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=np.float64)
    out = np.full(len(p), np.nan)
    ok = np.where(np.isfinite(p))[0]
    if len(ok) == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order] * len(pv) / np.arange(1, len(pv) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    ranked = np.clip(ranked, 0, 1)
    out[ok[order]] = ranked
    return out


def calib_bins(p, y):
    edges = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0001]
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    out = []
    for i in range(len(edges) - 1):
        m = (p >= edges[i]) & (p < edges[i + 1])
        if m.sum() > 0:
            out.append({
                "lo": edges[i], "hi": min(edges[i + 1], 1.0),
                "n": int(m.sum()), "mean_p": round(float(p[m].mean()), 4),
                "obs": round(float(y[m].mean()), 4),
            })
    return out


def roi_boot_by_game(net, cost, gid, rng):
    net = np.asarray(net, dtype=float)
    cost = np.asarray(cost, dtype=float)
    if len(net) == 0 or cost.sum() <= 0:
        return {"n": int(len(net)), "roi": None, "ci_lo": None, "ci_hi": None,
                "p": None, "n_games": 0}
    codes, uniq = pd.factorize(pd.Series(gid).astype(str))
    G = len(uniq)
    gnet = np.bincount(codes, weights=net)
    gcost = np.bincount(codes, weights=cost)
    roi = float(gnet.sum() / gcost.sum())
    if G >= 2:
        diff = gnet - roi * gcost
        var = (G / (G - 1.0)) * np.sum(diff ** 2) / (gcost.sum() ** 2)
        se = float(np.sqrt(max(var, 0.0)))
        pval = float(2 * (1 - stats.norm.cdf(abs(roi / se)))) if se > 0 else 1.0
    else:
        pval = None
    boots = []
    if G >= 5:
        for _ in range(B_BOOT):
            ix = rng.integers(0, G, size=G)
            c = gcost[ix].sum()
            if c > 0:
                boots.append(gnet[ix].sum() / c)
    if len(boots) >= 20:
        lo, hi = np.percentile(boots, [2.5, 97.5])
    else:
        lo, hi = None, None
    return {
        "n": int(len(net)), "roi": round(roi, 5),
        "ci_lo": None if lo is None else round(float(lo), 5),
        "ci_hi": None if hi is None else round(float(hi), 5),
        "p": None if pval is None else float(f"{pval:.6g}"),
        "n_games": int(G), "mean_cost": round(float(cost.mean()), 4),
        "hit_rate": round(float((net + cost + FEE_RATE * cost * (1 - cost) / np.where(cost > 0, cost, 1)).mean()), 4) if False else round(float(np.mean(net + cost > 0)), 4),
    }


def top_decile_roi(p, ask, fair, hit, gid, rng, mask=None):
    p = np.asarray(p, dtype=float)
    ask = np.asarray(ask, dtype=float)
    hit = np.asarray(hit, dtype=float)
    gid = np.asarray(gid)
    if mask is not None:
        p, ask, hit, gid = p[mask], ask[mask], hit[mask], gid[mask]
    ok = np.isfinite(p) & np.isfinite(ask) & np.isfinite(hit) & (ask > 0) & (ask < 1)
    p, ask, hit, gid = p[ok], ask[ok], hit[ok], gid[ok]
    if len(p) < 20:
        return roi_boot_by_game([], [], [], rng)
    fee = FEE_RATE * ask * (1 - ask)
    edge = p - ask - fee
    n_top = max(1, int(round(0.10 * len(p))))
    ix = np.argpartition(-edge, n_top - 1)[:n_top]
    net = hit[ix] - ask[ix] - fee[ix]
    cost = ask[ix]
    res = roi_boot_by_game(net, cost, gid[ix], rng)
    res["mean_edge"] = round(float(edge[ix].mean()), 4)
    res["mean_p"] = round(float(p[ix].mean()), 4)
    return res


def clean_matrix(df, cols):
    out = np.empty((len(df), len(cols)), dtype=np.float32)
    for j, c in enumerate(cols):
        if c in df.columns:
            v = pd.to_numeric(df[c], errors="coerce").to_numpy(dtype=np.float32)
            v[~np.isfinite(v)] = np.nan
        else:
            v = np.full(len(df), np.nan, dtype=np.float32)
        out[:, j] = v
    return out


def read_props_sport(sport, input_dir):
    frames = []
    for fn in PROP_FILES[sport]:
        path = os.path.join(input_dir, fn)
        if not os.path.exists(path):
            raise FileNotFoundError(path)
        d = pd.read_pickle(path)
        keep = [c for c in IDENT_COLS + FEATURE_CANDIDATES + ["stat"] if c in d.columns]
        d = d[keep].copy()
        d["source_file"] = fn
        frames.append(d)
        del d
    df = pd.concat(frames, ignore_index=True)
    del frames
    # market short names unique per sport
    base_m = df["market"].astype(str)
    short = base_m.map(lambda x: SHORT_MARKET.get(x, x.replace("player_", "")))
    df["market_short"] = sport + "_" + short.astype(str)
    df["sport"] = sport
    df["date"] = df["date"].astype(str).str[:10]
    df["season"] = season_label_from_date(df["date"])
    # keep only full seasons 2023-24..2025-26 for historical study
    df = df[df["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    for c in ["line", "actual", "over_decimal", "under_decimal", "market_p"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["line", "actual", "over_decimal", "under_decimal",
                           "market_p", "gid", "pid"])
    df = df[(df.over_decimal > 1.0) & (df.under_decimal > 1.0)].copy()
    pushes = int((df.actual == df.line).sum())
    df = df[df.actual != df.line].copy()
    df["y_over"] = (df.actual > df.line).astype(np.int8)
    df["ask_yes"] = 1.0 / df["over_decimal"]
    df["ask_no"] = 1.0 / df["under_decimal"]
    df["fair_yes"] = df["ask_yes"] / (df["ask_yes"] + df["ask_no"])
    df["fair_no"] = 1.0 - df["fair_yes"]
    df["market_code"] = pd.Categorical(
        df["market_short"], categories=sorted(df["market_short"].unique())
    ).codes.astype(np.int16)
    df["market_names"] = ""
    # alt-line distance relative to the line nearest 50/50 for player-game-market
    tmp = df[["gid", "pid", "market_short", "line", "market_p"]].copy()
    tmp["d"] = (tmp["market_p"] - 0.5).abs()
    idx = tmp.groupby(["gid", "pid", "market_short"])["d"].idxmin()
    main = tmp.loc[idx, ["gid", "pid", "market_short", "line"]].rename(
        columns={"line": "main_line"}
    )
    df = df.merge(main, on=["gid", "pid", "market_short"], how="left")
    df["alt_dist"] = df["line"] - df["main_line"]
    df["alt_abs"] = df["alt_dist"].abs()
    # sort chronological
    df = df.sort_values(["date", "gid", "pid", "market_short", "line"]).reset_index(drop=True)
    df["player"] = df["player"].astype(str)
    df["pid"] = df["pid"].astype(str)
    df["gid"] = df["gid"].astype(str)
    summary = {
        "sport": sport, "rows": int(len(df)), "pushes_dropped": pushes,
        "seasons": df["season"].value_counts().sort_index().to_dict(),
        "markets": df["market_short"].value_counts().to_dict(),
        "dates": [str(df["date"].min()), str(df["date"].max())],
        "ask_gt_fair_frac": round(float((df["ask_yes"] > df["fair_yes"] + 1e-9).mean()), 5),
        "ask_eq_fair_frac": round(float((np.abs(df["ask_yes"] - df["fair_yes"]) < 1e-9).mean()), 6),
        "mean_vig_ask_minus_fair_yes": round(float((df["ask_yes"] - df["fair_yes"]).mean()), 5),
        "mean_pushes_actual_eq_line": pushes,
        "alt_dist_mean_abs": round(float(df["alt_abs"].mean()), 3),
    }
    return df, summary


def read_ncaab(input_dir):
    path = os.path.join(input_dir, "fbq004_main_contracts.parquet")
    if not os.path.exists(path):
        path = os.path.join(input_dir, "oos_contracts.parquet")
    d = pq.read_table(path).to_pandas()
    # if only oos_contracts (2025/2026), season 2024 absent; keep mapping robust
    d["season_start"] = d["season"].astype(int)
    d["season"] = d["season"].astype(int).map(
        {2024: "2023-24", 2025: "2024-25", 2026: "2025-26"}
    )
    d["sport"] = "NCAAB"
    d["date"] = d["game_day"].astype(str).str[:10]
    d["gid"] = d["game_id"].astype(str)
    d["pid"] = "ncaab"
    d["player"] = ""
    d["market_short"] = "NCAAB_" + d["kind"].astype(str)
    d["market_code"] = pd.Categorical(d["market_short"].tolist(),
                                      categories=sorted(d["market_short"].unique())).codes.astype(np.int16)
    d["side"] = np.where(d["selected_side"].astype(str) == "home_or_over", "yes", "no")
    d["ask_yes"] = pd.to_numeric(d["offered_implied"], errors="coerce")
    d["ask_no"] = d["ask_yes"]
    d["fair_yes"] = pd.to_numeric(d["market_p"], errors="coerce")
    d["fair_no"] = d["fair_yes"]
    d["y_over"] = pd.to_numeric(d["y"], errors="coerce").astype(np.int8)
    d["p_pre"] = pd.to_numeric(d["p"], errors="coerce")
    d["p_pre"] = d["p_pre"].fillna(d["fair_yes"])
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d["alt_dist"] = 0.0
    d["alt_abs"] = 0.0
    # numeric pregame features present in fbq004
    for c in ["raw_margin", "raw_total", "predicted_tempo", "min_games",
              "neutral", "early", "book_spread_std", "book_total_std", "n_books"]:
        if c not in d.columns:
            d[c] = np.nan
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["side_code"] = (d["side"] == "yes").astype(np.int8)
    d = d.dropna(subset=["line", "ask_yes", "fair_yes", "y_over"])
    d = d[(d.ask_yes > 0) & (d.ask_yes < 1)]
    d = d.sort_values(["date", "gid", "market_short"]).reset_index(drop=True)
    summary = {
        "sport": "NCAAB", "rows": int(len(d)),
        "seasons": d["season"].value_counts().sort_index().to_dict(),
        "markets": d["market_short"].value_counts().to_dict(),
        "dates": [str(d["date"].min()), str(d["date"].max())],
        "ask_gt_fair_frac": round(float((d["ask_yes"] > d["fair_yes"] + 1e-9).mean()), 5),
        "ask_eq_fair_frac": round(float((np.abs(d["ask_yes"] - d["fair_yes"]) < 1e-9).mean()), 6),
        "mean_vig_ask_minus_fair_yes": round(float((d["ask_yes"] - d["fair_yes"]).mean()), 5),
        "players_note": "game-level main contracts; no player props in this file",
    }
    return d, summary


def fit_sklearn_logit(Xf, yf, Xv, yv, Xt, cols):
    imp = SimpleImputer(strategy="median")
    sc = StandardScaler()
    clf = LogisticRegression(C=1.0, max_iter=1000, random_state=SEED)
    pipe = Pipeline([("imp", imp), ("sc", sc), ("clf", clf)])
    pipe.fit(Xf, yf)
    pv = pipe.predict_proba(Xv)[:, 1]
    pt = pipe.predict_proba(Xt)[:, 1]
    return pv, pt, pipe


def count_pipeline():
    return Pipeline([
        ("imp", SimpleImputer(strategy="median")),
        ("sc", StandardScaler()),
        ("reg", PoissonRegressor(alpha=1e-3, max_iter=500)),
    ])


def fit_count_baselines(df_tr_fit, df_tr_val, df_te, count_feats, rng):
    out = {}
    def uniq(d):
        k = d["gid"].astype(str) + "|" + d["pid"].astype(str) + "|" + d["market_short"].astype(str)
        dd = d.assign(_k=k)
        u = dd.groupby("_k", as_index=False).agg(
            {**{c: "first" for c in count_feats},
             "actual": "first", "gid": "first", "pid": "first",
             "market_short": "first", "date": "first", "season": "first"}
        )
        return u
    uf, uv, ut = uniq(df_tr_fit), uniq(df_tr_val), uniq(df_te)
    for u in (uf, uv, ut):
        u["_k"] = u["gid"].astype(str) + "|" + u["pid"].astype(str) + "|" + u["market_short"].astype(str)
    Xf = clean_matrix(uf, count_feats)
    Xv = clean_matrix(uv, count_feats)
    Xt = clean_matrix(ut, count_feats)
    yf_raw = uf["actual"].to_numpy(dtype=float)
    yv_raw = uv["actual"].to_numpy(dtype=float)
    yt_raw = ut["actual"].to_numpy(dtype=float)
    # Poisson/NB count losses require nonnegative targets; negative NFL yardage
    # plays are floored at 0 for count models only (evaluation uses raw actual).
    yf = np.maximum(yf_raw, 0.0)
    yv = np.maximum(yv_raw, 0.0)
    yt = np.maximum(yt_raw, 0.0)
    # Poisson GLM
    pois = count_pipeline()
    pois.fit(Xf, yf)
    mu_f = np.clip(pois.predict(Xf), 1e-4, None)
    mu_t = np.clip(pois.predict(Xt), 1e-4, None)
    rese = yf - mu_f
    alpha = float(np.clip(np.median((rese ** 2 - mu_f) / (mu_f ** 2)), 1e-5, 5.0))
    # Ridge normal parametric
    ridge = Pipeline([("imp", SimpleImputer(strategy="median")),
                      ("sc", StandardScaler()),
                      ("reg", Ridge(alpha=10.0))])
    ridge.fit(Xf, yf)
    rmu_f = ridge.predict(Xf)
    rmu_t = ridge.predict(Xt)
    sigma = float(max(np.std(yf - rmu_f), 0.1))
    # XGB count:poisson
    xc = xgb.XGBRegressor(
        n_estimators=400, learning_rate=0.05, max_depth=4, min_child_weight=20,
        subsample=0.8, colsample_bytree=0.8, reg_lambda=1.0,
        objective="count:poisson", eval_metric="poisson-nloglik",
        tree_method="hist", n_jobs=4, random_state=SEED,
        early_stopping_rounds=30,
    )
    xc.fit(Xf, yf, eval_set=[(Xv, yv)], verbose=False)
    bi = max(1, int(getattr(xc, "best_iteration", 0)) + 1)
    xc2 = xgb.XGBRegressor(
        n_estimators=bi, learning_rate=0.05, max_depth=4, min_child_weight=20,
        subsample=0.8, colsample_bytree=0.8, reg_lambda=1.0,
        objective="count:poisson", eval_metric="poisson-nloglik",
        tree_method="hist", n_jobs=4, random_state=SEED,
    )
    xc2.fit(Xf, yf, verbose=False)
    xmu_t = np.clip(xc2.predict(Xt), 1e-4, None)
    # LGB count poisson
    lc = lgb.LGBMRegressor(
        n_estimators=400, learning_rate=0.05, num_leaves=15,
        min_child_samples=50, subsample=0.8, subsample_freq=1,
        colsample_bytree=0.8, reg_lambda=1.0, objective="poisson",
        verbose=-1, n_jobs=4, random_state=SEED,
    )
    lc.fit(Xf, yf, eval_set=[(Xv, yv)],
           callbacks=[lgb.early_stopping(30, verbose=False)])
    bi_l = max(1, int(getattr(lc, "best_iteration_", 0)) + 1)
    lc2 = lgb.LGBMRegressor(
        n_estimators=bi_l, learning_rate=0.05, num_leaves=15,
        min_child_samples=50, subsample=0.8, subsample_freq=1,
        colsample_bytree=0.8, reg_lambda=1.0, objective="poisson",
        verbose=-1, n_jobs=4, random_state=SEED,
    )
    lc2.fit(Xf, yf)
    lmu_t = np.clip(lc2.predict(Xt), 1e-4, None)
    ut = ut.assign(
        mu_pois=mu_t, mu_ridge=rmu_t, mu_xgb=xmu_t, mu_lgb=lmu_t,
    )
    key = ut["_k"]
    out["count_meta"] = {
        "alpha_nb": alpha, "sigma_ridge": sigma,
        "best_iter_xgb": bi, "best_iter_lgb": bi_l,
        "n_unique_fit": int(len(uf)), "n_unique_test": int(len(ut)),
        "rmse": {
            "pois": round(float(np.sqrt(np.mean((mu_t - yt) ** 2))), 4),
            "ridge": round(float(np.sqrt(np.mean((rmu_t - yt) ** 2))), 4),
            "xgb_count": round(float(np.sqrt(np.mean((xmu_t - yt) ** 2))), 4),
            "lgb_count": round(float(np.sqrt(np.mean((lmu_t - yt) ** 2))), 4),
        },
        "mae": {
            "pois": round(float(np.mean(np.abs(mu_t - yt))), 4),
            "ridge": round(float(np.mean(np.abs(rmu_t - yt))), 4),
            "xgb_count": round(float(np.mean(np.abs(xmu_t - yt))), 4),
            "lgb_count": round(float(np.mean(np.abs(lmu_t - yt))), 4),
        },
        "mean_actual_test": round(float(yt.mean()), 4),
    }
    # map back to contract rows in test
    k2 = df_te["gid"].astype(str) + "|" + df_te["pid"].astype(str) + "|" + df_te["market_short"].astype(str)
    m = ut.set_index("_k")[["mu_pois", "mu_ridge", "mu_xgb", "mu_lgb"]]
    mapped = m.reindex(k2.to_numpy())
    line = df_te["line"].to_numpy(dtype=float)
    floor = np.floor(line)
    mu_pois = np.clip(mapped["mu_pois"].to_numpy(dtype=float), 1e-4, None)
    mu_ridge = mapped["mu_ridge"].to_numpy(dtype=float)
    mu_xgb = np.clip(mapped["mu_xgb"].to_numpy(dtype=float), 1e-4, None)
    mu_lgb = np.clip(mapped["mu_lgb"].to_numpy(dtype=float), 1e-4, None)
    p_pois = stats.poisson.sf(floor, mu_pois)
    n_nb = 1.0 / alpha
    p_nb = stats.nbinom.sf(floor, n_nb, n_nb / (n_nb + mu_pois))
    p_ridge = 1.0 - stats.norm.cdf(line, loc=mu_ridge, scale=sigma)
    p_xgbc = stats.poisson.sf(floor, mu_xgb)
    p_lgbc = stats.poisson.sf(floor, mu_lgb)
    for arr in (p_pois, p_nb, p_ridge, p_xgbc, p_lgbc):
        arr = np.clip(arr, 1e-5, 1 - 1e-5)
    return {
        "p_pois": np.clip(p_pois, 1e-5, 1 - 1e-5),
        "p_nb": np.clip(p_nb, 1e-5, 1 - 1e-5),
        "p_ridge": np.clip(p_ridge, 1e-5, 1 - 1e-5),
        "p_xgb_count": np.clip(p_xgbc, 1e-5, 1 - 1e-5),
        "p_lgb_count": np.clip(p_lgbc, 1e-5, 1 - 1e-5),
    }, out["count_meta"]


def train_sport_models(df, feats, mon_cols, is_ncaab, rng):
    """Train walk-forward models for test seasons; return oos contract table and metrics."""
    test_seasons = ["2024-25", "2025-26"]
    oos_frames = []
    bench = {"sport": df["sport"].iloc[0], "test_seasons": test_seasons,
             "models": {}, "roi_cells": [], "notes": []}
    base_feats = [c for c in feats if c in df.columns]
    model_feats = base_feats + ["line", "alt_dist", "market_code"]
    if is_ncaab:
        model_feats = base_feats + ["line", "market_code"]
    mkt_feats = model_feats + ["market_logit"]

    for ts in test_seasons:
        tr = df[df["season"] < ts].copy()
        te = df[df["season"] == ts].copy()
        if len(tr) < 200 or len(te) < 50:
            bench["notes"].append(f"{ts}: insufficient rows train={len(tr)} test={len(te)}")
            continue
        dates = np.sort(tr["date"].unique())
        if len(dates) >= 5:
            cut = dates[int(len(dates) * 0.8)]
            fit_mask = tr["date"] < cut
            val_mask = tr["date"] >= cut
        else:
            cut = dates[-1]
            fit_mask = tr["date"] < cut
            val_mask = tr["date"] >= cut
        tr_fit = tr[fit_mask].copy()
        tr_val = tr[val_mask].copy()
        if len(tr_val) < 30 or len(tr_fit) < 100:
            # fallback 90/10 by date
            cut = dates[max(1, int(len(dates) * 0.9) - 1)]
            tr_fit = tr[tr["date"] < cut].copy()
            tr_val = tr[tr["date"] >= cut].copy()
        y_fit = tr_fit["y_over"].to_numpy(dtype=int)
        y_val = tr_val["y_over"].to_numpy(dtype=int)
        y_te = te["y_over"].to_numpy(dtype=int)
        fair_te = te["fair_yes"].to_numpy(dtype=float)

        # matrices
        Xf = clean_matrix(tr_fit, model_feats)
        Xv = clean_matrix(tr_val, model_feats)
        Xt = clean_matrix(te, model_feats)
        Xf_m = np.column_stack([Xf, logit_clip(tr_fit["fair_yes"].to_numpy(dtype=float))])
        Xv_m = np.column_stack([Xv, logit_clip(tr_val["fair_yes"].to_numpy(dtype=float))])
        Xt_m = np.column_stack([Xt, logit_clip(fair_te)])
        Xf_m = Xf_m.astype(np.float32); Xv_m = Xv_m.astype(np.float32); Xt_m = Xt_m.astype(np.float32)

        preds_val = {}
        preds_test = {}
        meta = {}
        # logistic model-only and market-aware
        pv, pt, _ = fit_sklearn_logit(Xf, y_fit, Xv, y_val, Xt, model_feats)
        preds_val["logit"] = pv; preds_test["logit"] = pt
        pv, pt, _ = fit_sklearn_logit(Xf_m, y_fit, Xv_m, y_val, Xt_m, mkt_feats)
        preds_val["logit_mkt"] = pv; preds_test["logit_mkt"] = pt

        # helper for xgb classifier
        def fit_xgb_clf(Xa, ya, Xb, yb, Xc, extra=None):
            kw = dict(n_estimators=400, learning_rate=0.05, max_depth=4,
                      min_child_weight=20, subsample=0.8, colsample_bytree=0.8,
                      reg_lambda=1.0, tree_method="hist", n_jobs=4,
                      random_state=SEED, eval_metric="logloss",
                      early_stopping_rounds=30)
            if extra:
                kw.update(extra)
            m = xgb.XGBClassifier(**kw)
            m.fit(Xa, ya, eval_set=[(Xb, yb)], verbose=False)
            bi = max(1, int(getattr(m, "best_iteration", 0)) + 1)
            kw2 = {k: v for k, v in kw.items() if k not in ("eval_metric", "early_stopping_rounds")}
            if extra:
                kw2.update(extra)
            kw2["n_estimators"] = bi
            m2 = xgb.XGBClassifier(**kw2)
            m2.fit(Xa, ya, verbose=False)
            return m2.predict_proba(Xc)[:, 1], int(bi)

        def fit_lgb_clf(Xa, ya, Xb, yb, Xc, extra=None):
            kw = dict(n_estimators=400, learning_rate=0.05, num_leaves=15,
                      min_child_samples=50, subsample=0.8, subsample_freq=1,
                      colsample_bytree=0.8, reg_lambda=1.0, verbose=-1,
                      n_jobs=4, random_state=SEED)
            if extra:
                kw.update(extra)
            m = lgb.LGBMClassifier(**kw)
            m.fit(Xa, ya, eval_set=[(Xb, yb)],
                  callbacks=[lgb.early_stopping(30, verbose=False)])
            bi = max(1, int(getattr(m, "best_iteration_", 0)) + 1)
            kw2 = dict(kw); kw2["n_estimators"] = bi
            if extra:
                kw2.update(extra)
            m2 = lgb.LGBMClassifier(**kw2)
            m2.fit(Xa, ya)
            return m2.predict_proba(Xc)[:, 1], int(bi)

        # xgb/lgb tail classifiers (fit on fit -> val, refit on fit+val -> test)
        def xgb_tail_pair(Xa, ya, Xb, yb, Xc, extra=None):
            kw = dict(n_estimators=400, learning_rate=0.05, max_depth=4,
                      min_child_weight=20, subsample=0.8, colsample_bytree=0.8,
                      reg_lambda=1.0, tree_method="hist", n_jobs=4,
                      random_state=SEED, eval_metric="logloss",
                      early_stopping_rounds=30)
            if extra:
                kw.update(extra)
            m = xgb.XGBClassifier(**kw)
            m.fit(Xa, ya, eval_set=[(Xb, yb)], verbose=False)
            pval = m.predict_proba(Xb)[:, 1]
            bi = max(1, int(getattr(m, "best_iteration", 0)) + 1)
            kw2 = {k: v for k, v in kw.items() if k not in ("eval_metric", "early_stopping_rounds")}
            if extra:
                kw2.update(extra)
            kw2["n_estimators"] = bi
            m2 = xgb.XGBClassifier(**kw2)
            m2.fit(np.vstack([Xa, Xb]), np.concatenate([ya, yb]), verbose=False)
            return pval, m2.predict_proba(Xc)[:, 1], int(bi)

        def lgb_tail_pair(Xa, ya, Xb, yb, Xc, extra=None):
            kw = dict(n_estimators=400, learning_rate=0.05, num_leaves=15,
                      min_child_samples=50, subsample=0.8, subsample_freq=1,
                      colsample_bytree=0.8, reg_lambda=1.0, verbose=-1,
                      n_jobs=4, random_state=SEED)
            if extra:
                kw.update(extra)
            m = lgb.LGBMClassifier(**kw)
            m.fit(Xa, ya, eval_set=[(Xb, yb)],
                  callbacks=[lgb.early_stopping(30, verbose=False)])
            pval = m.predict_proba(Xb)[:, 1]
            bi = max(1, int(getattr(m, "best_iteration_", 0)) + 1)
            kw2 = dict(kw); kw2["n_estimators"] = bi
            if extra:
                kw2.update(extra)
            m2 = lgb.LGBMClassifier(**kw2)
            m2.fit(np.vstack([Xa, Xb]), np.concatenate([ya, yb]))
            return pval, m2.predict_proba(Xc)[:, 1], int(bi)

        pv, pt, bi = xgb_tail_pair(Xf, y_fit, Xv, y_val, Xt)
        preds_val["xgb_tail"] = pv; preds_test["xgb_tail"] = pt; meta["iter_xgb_tail"] = bi
        pv, pt, bi = lgb_tail_pair(Xf, y_fit, Xv, y_val, Xt)
        preds_val["lgb_tail"] = pv; preds_test["lgb_tail"] = pt; meta["iter_lgb_tail"] = bi
        pv, pt, bi = xgb_tail_pair(Xf_m, y_fit, Xv_m, y_val, Xt_m)
        preds_val["xgb_tail_mkt"] = pv; preds_test["xgb_tail_mkt"] = pt; meta["iter_xgb_tail_mkt"] = bi
        pv, pt, bi = lgb_tail_pair(Xf_m, y_fit, Xv_m, y_val, Xt_m)
        preds_val["lgb_tail_mkt"] = pv; preds_test["lgb_tail_mkt"] = pt; meta["iter_lgb_tail_mkt"] = bi

        # monotone-constrained GBDTs
        if mon_cols is not None and len(mon_cols) == len(model_feats):
            xmon = tuple(int(v) for v in mon_cols)
            pv, pt, bi = xgb_tail_pair(Xf, y_fit, Xv, y_val, Xt,
                                       extra={"monotone_constraints": xmon})
            preds_val["xgb_mono"] = pv; preds_test["xgb_mono"] = pt; meta["iter_xgb_mono"] = bi
            pv, pt, bi = lgb_tail_pair(Xf, y_fit, Xv, y_val, Xt,
                                       extra={"monotone_constraints": mon_cols,
                                              "monotone_constraints_method": "basic"})
            preds_val["lgb_mono"] = pv; preds_test["lgb_mono"] = pt; meta["iter_lgb_mono"] = bi

        # residual-vs-market regressors
        def resid_pair(kind, Xa, ya, Xb, yb, Xc, fair_c):
            ra = ya.astype(float) - tr_fit["fair_yes"].to_numpy(dtype=float)
            rb = yb.astype(float) - tr_val["fair_yes"].to_numpy(dtype=float)
            if kind == "xgb":
                kw = dict(n_estimators=400, learning_rate=0.05, max_depth=4,
                          min_child_weight=20, subsample=0.8, colsample_bytree=0.8,
                          reg_lambda=1.0, tree_method="hist", n_jobs=4,
                          random_state=SEED, eval_metric="rmse",
                          early_stopping_rounds=30)
                m = xgb.XGBRegressor(**kw)
                m.fit(Xa, ra, eval_set=[(Xb, rb)], verbose=False)
                pv_res = m.predict(Xb)
                bi = max(1, int(getattr(m, "best_iteration", 0)) + 1)
                kw2 = {k: v for k, v in kw.items() if k not in ("eval_metric", "early_stopping_rounds")}
                kw2["n_estimators"] = bi
                m2 = xgb.XGBRegressor(**kw2)
                m2.fit(np.vstack([Xa, Xb]),
                       np.concatenate([ra, rb]), verbose=False)
                pt_res = m2.predict(Xc)
            else:
                kw = dict(n_estimators=400, learning_rate=0.05, num_leaves=15,
                          min_child_samples=50, subsample=0.8, subsample_freq=1,
                          colsample_bytree=0.8, reg_lambda=1.0, verbose=-1,
                          n_jobs=4, random_state=SEED)
                m = lgb.LGBMRegressor(**kw)
                m.fit(Xa, ra, eval_set=[(Xb, rb)],
                      callbacks=[lgb.early_stopping(30, verbose=False)])
                pv_res = m.predict(Xb)
                bi = max(1, int(getattr(m, "best_iteration_", 0)) + 1)
                kw2 = dict(kw); kw2["n_estimators"] = bi
                m2 = lgb.LGBMRegressor(**kw2)
                m2.fit(np.vstack([Xa, Xb]), np.concatenate([ra, rb]))
                pt_res = m2.predict(Xc)
            pv_p = np.clip(tr_val["fair_yes"].to_numpy(dtype=float) + pv_res, 1e-5, 1 - 1e-5)
            pt_p = np.clip(fair_c + pt_res, 1e-5, 1 - 1e-5)
            return pv_p, pt_p, bi

        pv, pt, bi = resid_pair("xgb", Xf_m, y_fit, Xv_m, y_val, Xt_m, fair_te)
        preds_val["xgb_resid"] = pv; preds_test["xgb_resid"] = pt; meta["iter_xgb_resid"] = bi
        pv, pt, bi = resid_pair("lgb", Xf_m, y_fit, Xv_m, y_val, Xt_m, fair_te)
        preds_val["lgb_resid"] = pv; preds_test["lgb_resid"] = pt; meta["iter_lgb_resid"] = bi

        # count models for player-prop sports
        count_meta = None
        if not is_ncaab:
            count_feats = [c for c in base_feats if c not in ("line", "alt_dist")] + ["market_code"]
            cpreds, count_meta = fit_count_baselines(tr_fit, tr_val, te, count_feats, rng)
            for k, v in cpreds.items():
                preds_test[k] = v
            # no count val predictions needed for p_best; use NaN (excluded from best selection)

        # add precomputed baseline for NCAAB
        if is_ncaab:
            preds_test["p_pre"] = te["p_pre"].to_numpy(dtype=float)
            # val p_pre exists in tr_val
            preds_val["p_pre"] = tr_val["p_pre"].to_numpy(dtype=float)
        preds_test["market_fair"] = fair_te

        # validation logloss and best model selection
        val_ll = {}
        for k, pv in preds_val.items():
            if pv is None:
                continue
            pvc = np.clip(np.asarray(pv, dtype=float), 1e-5, 1 - 1e-5)
            if is_ncaab:
                yv = tr_val["y_over"].to_numpy(dtype=int)
            else:
                yv = tr_val["y_over"].to_numpy(dtype=int)
            val_ll[k] = round(float(log_loss(yv, pvc, labels=[0, 1])), 5)
        # candidate best excludes market and count models without val
        cand_best = {k: v for k, v in val_ll.items() if k not in ("market_fair",)}
        best_name = min(cand_best, key=cand_best.get) if cand_best else "logit"
        if best_name not in preds_test:
            # fallback if best was count or missing
            best_name = "logit"
        p_best = np.clip(np.asarray(preds_test[best_name], dtype=float), 1e-5, 1 - 1e-5)
        p_best_val = val_ll.get(best_name)

        # metrics per model on test
        model_metrics = {}
        yte_bin = te["y_over"].to_numpy(dtype=int)
        for k, p in list(preds_test.items()):
            p = np.clip(np.asarray(p, dtype=float), 1e-5, 1 - 1e-5)
            model_metrics[k] = {
                "n": int(len(p)),
                "brier": round(float(np.mean((p - yte_bin) ** 2)), 5),
                "logloss": round(float(log_loss(yte_bin, p, labels=[0, 1])), 5),
                "mean_p": round(float(p.mean()), 4),
                "hit_rate": round(float(yte_bin.mean()), 4),
                "calibration": calib_bins(p, yte_bin),
                "val_logloss": val_ll.get(k),
            }
        # tails/selection ROI cells for each model (both sides for props; selected side NCAAB)
        roi_cells = []
        if not is_ncaab:
            ask_yes = te["ask_yes"].to_numpy(dtype=float)
            ask_no = te["ask_no"].to_numpy(dtype=float)
            fair_yes = te["fair_yes"].to_numpy(dtype=float)
            fair_no = te["fair_no"].to_numpy(dtype=float)
            hit_yes = yte_bin.astype(float)
            hit_no = 1.0 - yte_bin.astype(float)
            gid_all = np.concatenate([te["gid"].to_numpy(), te["gid"].to_numpy()])
            for k, p in list(preds_test.items()) + [("p_best", p_best)]:
                p = np.clip(np.asarray(p, dtype=float), 1e-5, 1 - 1e-5)
                if k == "p_best":
                    pass
                # avoid duplicate p_best if same as existing name? keep explicit
                p_all = np.concatenate([p, 1.0 - p])
                ask_all = np.concatenate([ask_yes, ask_no])
                fair_all = np.concatenate([fair_yes, fair_no])
                hit_all = np.concatenate([hit_yes, hit_no])
                side_is_no = np.concatenate([np.zeros(len(p), dtype=bool), np.ones(len(p), dtype=bool)])
                cell = top_decile_roi(p_all, ask_all, fair_all, hit_all, gid_all, rng)
                cell.update({"model": k, "season": ts, "selection": "top10_edge_all"})
                roi_cells.append(cell)
                cell_n = top_decile_roi(p, ask_no, fair_no, hit_no, te["gid"].to_numpy(), rng)
                cell_n.update({"model": k, "season": ts, "selection": "top10_edge_no"})
                roi_cells.append(cell_n)
                cell_y = top_decile_roi(p, ask_yes, fair_yes, hit_yes, te["gid"].to_numpy(), rng)
                cell_y.update({"model": k, "season": ts, "selection": "top10_edge_yes"})
                roi_cells.append(cell_y)
        else:
            ask = te["ask_yes"].to_numpy(dtype=float)
            fair = te["fair_yes"].to_numpy(dtype=float)
            hit = yte_bin.astype(float)
            gid = te["gid"].to_numpy()
            for k, p in list(preds_test.items()) + [("p_best", p_best)]:
                p = np.clip(np.asarray(p, dtype=float), 1e-5, 1 - 1e-5)
                cell = top_decile_roi(p, ask, fair, hit, gid, rng)
                cell.update({"model": k, "season": ts, "selection": "top10_edge_selected_side"})
                roi_cells.append(cell)

        bench["models"][ts] = {
            "n_train": int(len(tr)), "n_fit": int(len(tr_fit)),
            "n_val": int(len(tr_val)), "n_test": int(len(te)),
            "val_cutoff": str(cut),
            "val_logloss": val_ll, "best_model": best_name,
            "best_val_logloss": p_best_val,
            "iters": meta, "count_meta": count_meta,
            "metrics": model_metrics,
            "market_fair_brier": round(float(np.mean((fair_te - yte_bin) ** 2)), 5),
            "market_fair_logloss": round(float(log_loss(yte_bin, np.clip(fair_te, 1e-5, 1 - 1e-5), labels=[0, 1])), 5),
        }
        bench["roi_cells"].extend(roi_cells)

        # OOS contract-level output
        out_cols = ["date", "season", "sport", "gid", "event_id", "pid", "player",
                    "market_short", "line", "alt_dist", "ask_yes", "ask_no",
                    "fair_yes", "fair_no", "y_over", "actual"]
        if is_ncaab:
            out_cols = ["date", "season", "sport", "gid", "pid", "market_short",
                        "line", "side", "ask_yes", "fair_yes", "y_over"]
        o = pd.DataFrame({c: te[c].to_numpy() for c in out_cols if c in te.columns})
        for k, p in preds_test.items():
            o["p_" + k] = np.clip(np.asarray(p, dtype=float), 1e-5, 1 - 1e-5)
        o["p_best"] = p_best
        o["p_best_name"] = best_name
        if not is_ncaab:
            o["player"] = te["player"].astype(str).to_numpy()
            o["pid"] = te["pid"].astype(str).to_numpy()
            o["gid"] = te["gid"].astype(str).to_numpy()
        else:
            o["gid"] = te["gid"].astype(str).to_numpy()
            o["pid"] = te["pid"].astype(str).to_numpy()
            o["player"] = te["player"].astype(str).to_numpy()
        oos_frames.append(o)

    # BH within this sport across all ROI cells
    pv = [c.get("p") for c in bench["roi_cells"]]
    qv = bh_adjust([np.nan if x is None else x for x in pv])
    for i, c in enumerate(bench["roi_cells"]):
        c["bh_q_sport"] = None if not np.isfinite(qv[i]) else float(f"{qv[i]:.6g}")
    # verdict: GBDT beats baseline AND market in every test season (Brier & logloss)
    verdict = {}
    gbdt_models = [m for m in ["xgb_tail", "lgb_tail", "xgb_mono", "lgb_mono",
                               "xgb_tail_mkt", "lgb_tail_mkt", "xgb_resid",
                               "lgb_resid", "xgb_count", "lgb_count"]]
    for ts in test_seasons:
        if ts not in bench["models"]:
            continue
        mm = bench["models"][ts]["metrics"]
        mkt_b = bench["models"][ts]["market_fair_brier"]
        mkt_l = bench["models"][ts]["market_fair_logloss"]
        base_models = [m for m in ["logit", "logit_mkt", "pois", "nb", "ridge", "p_pre"] if m in mm]
        base_b = min(mm[m]["brier"] for m in base_models) if base_models else None
        base_l = min(mm[m]["logloss"] for m in base_models) if base_models else None
        win = []
        for gm in gbdt_models:
            if gm in mm:
                if (mm[gm]["brier"] < base_b and mm[gm]["brier"] < mkt_b and
                        mm[gm]["logloss"] < base_l and mm[gm]["logloss"] < mkt_l):
                    win.append(gm)
        verdict[ts] = {"beats_baseline_and_market_brier_logloss": win,
                       "baseline_best_brier": base_b, "baseline_best_logloss": base_l,
                       "market_brier": mkt_b, "market_logloss": mkt_l}
    bench["verdict"] = verdict
    oos = pd.concat(oos_frames, ignore_index=True) if oos_frames else pd.DataFrame()
    return oos, bench


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sport", required=True, choices=["NBA", "NFL", "NHL", "NCAAB"])
    ap.add_argument("--input-dir", default=os.environ.get("AGENT37_INPUT_DIR", "."))
    ap.add_argument("--output-dir", default=os.environ.get("AGENT37_OUTPUT_DIR", "."))
    args = ap.parse_args()
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    os.makedirs(args.output_dir, exist_ok=True)
    sport = args.sport
    if sport == "NCAAB":
        df, build_summary = read_ncaab(args.input_dir)
        is_ncaab = True
        base_feats = ["line", "raw_margin", "raw_total", "predicted_tempo",
                      "min_games", "neutral", "early", "book_spread_std",
                      "book_total_std", "n_books", "side_code"]
        # market_logit added inside
        df["market_logit"] = logit_clip(df["fair_yes"].to_numpy(dtype=float))
        feats = [c for c in base_feats if c in df.columns and c not in ("line",)]
        mon_cols = None
        # base contract-level output all seasons
        base_cols = ["date", "season", "sport", "gid", "pid", "player", "market_short",
                     "line", "side", "ask_yes", "fair_yes", "y_over", "p_pre"]
        base = df[base_cols].copy()
    else:
        is_ncaab = False
        df, build_summary = read_props_sport(sport, args.input_dir)
        df["market_logit"] = logit_clip(df["fair_yes"].to_numpy(dtype=float))
        feats = [c for c in FEATURE_CANDIDATES if c in df.columns and c != "team_index"]
        base_feats = feats
        # monotone constraints aligned to model_feats = base_feats + line, alt_dist, market_code
        model_feats = feats + ["line", "alt_dist", "market_code"]
        mono_pos = {"rate_eb", "prior_depth", "starter", "starter_ewm5",
                    "pp_toi_ewm5", "pp_points_ewm5", "pp_unit_ewm5", "shifts_ewm5",
                    "snap_pct_ewm5", "offense_snaps_ewm5", "target_share_ewm5",
                    "air_yards_share_ewm5", "wopr_ewm5", "pass_rate_ewm5",
                    "route_proxy_ewm5"}
        mon_cols = []
        for c in model_feats:
            if c in ("line", "alt_dist"):
                mon_cols.append(-1)
            elif c in mono_pos:
                mon_cols.append(1)
            else:
                mon_cols.append(0)
        base_cols = ["date", "season", "sport", "gid", "event_id", "pid", "player",
                     "market_short", "line", "alt_dist", "ask_yes", "ask_no",
                     "fair_yes", "fair_no", "y_over", "actual"]
        base = df[base_cols].copy()
    # write base
    pq.write_table(pa.Table.from_pandas(base, preserve_index=False),
                   os.path.join(args.output_dir, f"fs_parlay_base_{sport}.parquet"))
    del base
    oos, bench = train_sport_models(df, feats, mon_cols, is_ncaab, rng)
    if len(oos):
        pq.write_table(pa.Table.from_pandas(oos, preserve_index=False),
                       os.path.join(args.output_dir, f"fs_parlay_oos_{sport}.parquet"))
    build_summary["runtime_sec"] = round(time.time() - t0, 1)
    build_summary["n_oos_rows"] = int(len(oos))
    bench["build_summary"] = build_summary
    bench["runtime_sec"] = round(time.time() - t0, 1)
    with open(os.path.join(args.output_dir, f"fs_parlay_bench_{sport}.json"), "w") as f:
        json.dump(bench, f, indent=1, default=str)
    with open(os.path.join(args.output_dir, f"fs_parlay_build_{sport}.json"), "w") as f:
        json.dump(build_summary, f, indent=1, default=str)
    print(json.dumps({"sport": sport, "runtime": build_summary["runtime_sec"],
                      "oos_rows": int(len(oos)), "verdict": bench["verdict"]}, default=str))


if __name__ == "__main__":
    main()
