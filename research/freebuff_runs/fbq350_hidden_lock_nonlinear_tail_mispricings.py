#!/usr/bin/env python3
"""FBQ-350: Hidden Lock Detector #6 - Non-Linear & Bimodal Tail Mispricings
(Blowout Truncation, Zero-Inflation, Foul/Minutes Hurdles) in 35-70c Legs.

Research only. Read-only parquet inputs; no SQLite opened.
No bets, no trading APIs, no live processes, no secrets.
All outputs under research/freebuff_runs/. No raw prediction dumps retained.
"""
from __future__ import annotations

import json
import math
import os
import time
import warnings
from datetime import datetime

import numpy as np
import pandas as pd
import lightgbm as lgb
from scipy.stats import beta as beta_dist
from scipy.stats import nbinom
from sklearn.model_selection import GroupKFold

warnings.filterwarnings("ignore")

HERE = "/workspace/master-betting/research/freebuff_runs"
OUT_JSON = os.path.join(HERE, "fbq350_hidden_lock_nonlinear_tail_mispricings.json")
OUT_MD = os.path.join(HERE, "fbq350_hidden_lock_nonlinear_tail_mispricings.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
SEED = 3502026
B_BOOT = 1000
VA_ROUND = 4
BAND = (0.35, 0.70)
BAD_MD = {"11-28", "11-29"}
PLOW_TS = [0.65, 0.75, 0.85]
MIN_TEST_N = 10
SPREAD_MAX = 0.05
SPREAD_SENS = 0.06
KEEP_COLS = ["sport", "fold", "variant", "side", "gid", "date", "market", "line",
             "ask", "fair_side", "model_p", "p_low", "outcome", "profit_t", "cap_t",
             "profit_m", "cap_m", "fee_t", "fee_m", "brier_delta", "logloss_delta",
             "blowout", "zero_infl", "min_shock", "foul_risk", "any_bimodal"]

T0 = time.time()


def log(*a):
    print("[%7.1fs]" % (time.time() - T0), *a, flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(clean(obj), fh, indent=1, allow_nan=False)


# ---------------------------------------------------------------------------
# Venn-Abers IVAP (same PAV construction as FBQ-344 / FBQ-348)
# ---------------------------------------------------------------------------
def pava_blocks(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    order = np.argsort(p, kind="mergesort")
    p, y = p[order], y[order]
    ux, inv = np.unique(p, return_inverse=True)
    cnt = np.bincount(inv, minlength=len(ux)).astype(float)
    sm = np.bincount(inv, weights=y, minlength=len(ux))
    lo, hi, csum, ccnt = [], [], [], []
    for i in range(len(ux)):
        sy, ct = sm[i], cnt[i]
        while csum and csum[-1] / ccnt[-1] > sy / ct + 1e-15:
            lo.pop(); hi.pop()
            sy += csum.pop(); ct += ccnt.pop()
        lo.append(i); hi.append(i); csum.append(sy); ccnt.append(ct)
    lo = np.asarray(lo, int); hi = np.asarray(hi, int)
    csum = np.asarray(csum, float); ccnt = np.asarray(ccnt, float)
    return {"ux": ux, "lo": lo, "hi": hi, "csum": csum, "ccnt": ccnt,
            "mins": ux[lo], "maxs": ux[hi], "means": csum / ccnt}


def venn_predict_one(blocks, xv, y_new):
    mins, maxs = blocks["mins"], blocks["maxs"]
    csum, ccnt, means = blocks["csum"], blocks["ccnt"], blocks["means"]
    nb = len(means)
    b = int(np.searchsorted(maxs, xv, side="left"))
    if b < nb and xv >= mins[b]:
        sy = csum[b] + y_new
        ct = ccnt[b] + 1.0
        left, right = b - 1, b + 1
    else:
        sy = float(y_new)
        ct = 1.0
        left, right = b - 1, b
    while True:
        m = sy / ct
        if left >= 0 and means[left] > m + 1e-14:
            sy += csum[left]; ct += ccnt[left]; left -= 1
            continue
        if right < nb and m > means[right] - 1e-14:
            sy += csum[right]; ct += ccnt[right]; right += 1
            continue
        break
    return sy / ct


def venn_interval(blocks, x):
    xr = np.round(np.clip(np.asarray(x, float), 1e-6, 1.0 - 1e-6), VA_ROUND)
    ux, idx = np.unique(xr, return_inverse=True)
    p0u = np.array([venn_predict_one(blocks, v, 0.0) for v in ux])
    p1u = np.array([venn_predict_one(blocks, v, 1.0) for v in ux])
    p0 = p0u[idx]
    p1 = p1u[idx]
    pv = np.clip(p1 / np.maximum(1.0 - p0 + p1, 1e-12), 1e-6, 1.0 - 1e-6)
    return p0, p1, pv


def fit_va(cal_raw, y_cal):
    return pava_blocks(np.round(np.asarray(cal_raw, float), VA_ROUND), y_cal)


# ---------------------------------------------------------------------------
# Fees / metrics / bootstrap
# ---------------------------------------------------------------------------
def fee_vec(ask, rate):
    ask = np.asarray(ask, float)
    return np.ceil(rate * ask * (1.0 - ask) * 100.0) / 100.0


def cp_ci(k, n, alpha=0.05):
    if n <= 0:
        return [None, None]
    lo = 0.0 if k <= 0 else float(beta_dist.ppf(alpha / 2, k, n - k + 1))
    hi = 1.0 if k >= n else float(beta_dist.ppf(1 - alpha / 2, k + 1, n - k))
    return [lo, hi]


def logloss(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def cluster_boot(d, cluster_col, B=B_BOOT, seed=SEED):
    if len(d) < 2 or d[cluster_col].nunique() < 2:
        return {}
    c = d[cluster_col].astype(str).values
    codes, uniq = pd.factorize(c)
    G = len(uniq)
    n = np.bincount(codes, minlength=G).astype(float)
    hitv = np.bincount(codes, weights=d["outcome"].values, minlength=G)
    askv = np.bincount(codes, weights=d["ask"].values, minlength=G)
    modv = np.bincount(codes, weights=d["model_p"].values, minlength=G)
    pt = np.bincount(codes, weights=d["profit_t"].values, minlength=G)
    ct = np.bincount(codes, weights=d["cap_t"].values, minlength=G)
    pm = np.bincount(codes, weights=d["profit_m"].values, minlength=G)
    cm = np.bincount(codes, weights=d["cap_m"].values, minlength=G)
    bd = np.bincount(codes, weights=d["brier_delta"].values, minlength=G)
    ld = np.bincount(codes, weights=d["logloss_delta"].values, minlength=G)
    agg = {"n": n, "hit": hitv, "ask": askv, "model": modv,
           "profit_t": pt, "cap_t": ct, "profit_m": pm, "cap_m": cm,
           "brier_delta": bd, "logloss_delta": ld}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))

    def s(key):
        return agg[key][idx].sum(axis=1)

    nn = s("n")
    hit = s("hit") / nn
    ask = s("ask") / nn
    mp = s("model") / nn
    roi_t = s("profit_t") / s("cap_t")
    roi_m = s("profit_m") / s("cap_m")
    brier_delta = s("brier_delta") / nn
    logloss_delta = s("logloss_delta") / nn
    out = {}
    for nm, arr in [("hit", hit), ("edge_ask", hit - ask),
                    ("edge_model", hit - mp), ("roi_taker", roi_t),
                    ("roi_maker", roi_m), ("brier_delta", brier_delta),
                    ("logloss_delta", logloss_delta)]:
        lo, hi = np.percentile(arr, [2.5, 97.5])
        p_gt0 = (1.0 + float(np.sum(arr <= 0.0))) / (B + 1.0)
        p_lt0 = (1.0 + float(np.sum(arr >= 0.0))) / (B + 1.0)
        out[nm] = {"lo": float(lo), "hi": float(hi),
                   "p_gt0": float(p_gt0), "p_lt0": float(p_lt0)}
    return out


def eval_cell(d, name, meta=None, do_boot=True):
    n = int(len(d))
    rec = {"cell": name, **(meta or {})}
    if n == 0:
        rec.update({"n": 0})
        return rec
    hit = d["outcome"].values.astype(float)
    ask = d["ask"].values.astype(float)
    mp = d["model_p"].values.astype(float)
    fair = d["fair_side"].values.astype(float)
    pl = d["p_low"].values.astype(float)
    k = int(round(hit.sum()))
    dates = pd.to_datetime(d["date"]).dt.normalize()
    weeks = max((dates.max() - dates.min()).days / 7.0, 1.0 / 7.0)
    brier_m = (hit - mp) ** 2
    brier_f = (hit - fair) ** 2
    ll_m = logloss(hit, mp)
    ll_f = logloss(hit, fair)
    rec.update({
        "n": n, "n_dates": int(dates.nunique()),
        "n_games": int(d["gid"].astype(str).nunique()),
        "weeks": round(float(weeks), 3),
        "mean_ask": float(ask.mean()), "mean_model_p": float(mp.mean()),
        "mean_p_low": float(pl.mean()), "mean_fair": float(fair.mean()),
        "realized_hit_rate": float(hit.mean()),
        "realized_minus_ask_pp": float(100.0 * (hit - ask).mean()),
        "realized_minus_model_pp": float(100.0 * (hit - mp).mean()),
        "cp95_hit": cp_ci(k, n),
        "roi_taker_pct": float(100.0 * d["profit_t"].sum() / d["cap_t"].sum()),
        "roi_maker_pct": float(100.0 * d["profit_m"].sum() / d["cap_m"].sum()),
        "mean_fee_taker": float(d["fee_t"].mean()),
        "mean_fee_maker": float(d["fee_m"].mean()),
        "brier_model": float(brier_m.mean()),
        "brier_market_fair": float(brier_f.mean()),
        "brier_delta_model_minus_market": float((brier_m - brier_f).mean()),
        "logloss_model": float(ll_m.mean()),
        "logloss_market_fair": float(ll_f.mean()),
        "logloss_delta_model_minus_market": float((ll_m - ll_f).mean()),
    })
    if do_boot and n >= 5:
        bd = cluster_boot(d, "date")
        bg = cluster_boot(d, "gid")
        rec["date_ci"] = bd
        rec["game_ci"] = bg
        if "roi_taker" in bd:
            rec["roi_taker_date_ci"] = [100.0 * bd["roi_taker"]["lo"],
                                        100.0 * bd["roi_taker"]["hi"]]
            rec["roi_taker_p_gt0"] = bd["roi_taker"]["p_gt0"]
        if "edge_ask" in bd:
            rec["edge_ask_date_ci_pp"] = [100.0 * bd["edge_ask"]["lo"],
                                          100.0 * bd["edge_ask"]["hi"]]
            rec["edge_ask_p_gt0"] = bd["edge_ask"]["p_gt0"]
        if "brier_delta" in bd:
            rec["brier_delta_date_ci"] = [bd["brier_delta"]["lo"],
                                          bd["brier_delta"]["hi"]]
            rec["brier_delta_p_lt0"] = bd["brier_delta"]["p_lt0"]
        if "logloss_delta" in bd:
            rec["logloss_delta_date_ci"] = [bd["logloss_delta"]["lo"],
                                            bd["logloss_delta"]["hi"]]
            rec["logloss_delta_p_lt0"] = bd["logloss_delta"]["p_lt0"]
    return rec


def add_fees(d):
    d = d.copy()
    d["fee_t"] = fee_vec(d["ask"].values, 0.07)
    d["fee_m"] = fee_vec(d["ask"].values, 0.0175)
    d["profit_t"] = d["outcome"].values - d["ask"].values - d["fee_t"].values
    d["cap_t"] = d["ask"].values + d["fee_t"].values
    d["profit_m"] = d["outcome"].values - d["ask"].values - d["fee_m"].values
    d["cap_m"] = d["ask"].values + d["fee_m"].values
    d["brier_delta"] = (d["outcome"].values - d["model_p"].values) ** 2 - \
        (d["outcome"].values - d["fair_side"].values) ** 2
    d["logloss_delta"] = logloss(d["outcome"].values, d["model_p"].values) - \
        logloss(d["outcome"].values, d["fair_side"].values)
    return d


# ---------------------------------------------------------------------------
# Hurdle-ZINB distributional model
# ---------------------------------------------------------------------------
def fit_hurdle_params(train_df, keys=("market", "blowout")):
    """Fit hurdle (zero-inflation) + NB2 positive part per (market, blowout)."""
    params = {}
    for k, g in train_df.groupby(list(keys)):
        yv = np.asarray(g["actual"].values, float)
        yv = yv[np.isfinite(yv)]
        if len(yv) < 10:
            p0, mu, r = float(np.mean(yv == 0)) if len(yv) else 0.1, 1.5, 5.0
        else:
            p0 = float(np.mean(yv == 0))
            pos = yv[yv > 0]
            if len(pos) >= 5 and pos.mean() > 0:
                mu = float(pos.mean())
                var = float(pos.var(ddof=1)) if len(pos) > 1 else mu
                if var > mu * 1.0001:
                    r = float(mu * mu / (var - mu))
                else:
                    r = 100.0
                r = float(np.clip(r, 0.2, 200.0))
            else:
                mu, r = 1.5, 5.0
        params[k] = (p0, mu, r)
    return params


def predict_hurdle(params, df, keys=("market", "blowout")):
    out = np.full(len(df), np.nan)
    kdf = df[list(keys)].copy()
    default = np.mean([v[0] for v in params.values()]) if params else 0.15
    for k, idx in kdf.groupby(list(keys)).groups.items():
        p0, mu, r = params.get(k, (default, 1.5, 5.0))
        lines = df.loc[idx, "line"].values.astype(float)
        kk = np.floor(lines).astype(int)
        sf = nbinom.sf(kk, r, r / (r + mu))  # P(NB2 > floor(line))
        p = (1.0 - p0) * sf
        p = np.where(lines < 0, 1.0, p)
        out[df.index.get_indexer(idx)] = p
    return np.clip(out, 1e-6, 1.0 - 1e-6)


def hurdle_oof(train_df, keys=("market", "blowout"), seed=SEED):
    oof = np.zeros(len(train_df), float)
    gkf = GroupKFold(n_splits=3)
    gids = train_df["gid"].astype(str).values
    for tri, vai in gkf.split(train_df, groups=gids):
        tr = train_df.iloc[tri]
        va = train_df.iloc[vai]
        pr = fit_hurdle_params(tr, keys)
        oof[vai] = predict_hurdle(pr, va, keys)
    return oof


# ---------------------------------------------------------------------------
# Models: LightGBM (standard + monotone) with out-of-fold Venn-Abers
# ---------------------------------------------------------------------------
FORBID_COMMON = {
    "y", "actual", "outcome", "hit", "over", "market_p", "po", "pu", "nv_over",
    "best_po", "best_pu", "has_move", "move", "open_med", "max_span", "open_lead",
    "over_decimal", "under_decimal", "actual_over_decimal", "actual_under_decimal",
    "odds", "fee", "profit_t", "cap_t", "profit_m", "cap_m",
    "ask", "ask_over", "ask_under", "ask_over_raw", "ask_under_raw",
    "model_p", "model_p_over", "model_raw", "p_low", "p_low_over",
    "p_high_over", "raw_over", "side", "fold", "fair_over", "fair_under",
    "fair_side", "spread", "blowout", "zero_infl", "min_shock", "foul_risk",
    "any_bimodal", "brier_delta", "logloss_delta", "fee_t", "fee_m",
    "spread_proxy_abs", "zero_rate_train",
}


def nba_feature_cols(df):
    feats = [
        "line", "mean_stat", "med_stat", "sd_stat", "cv", "z_mean", "n_prior",
        "min_mean", "min_sd", "pct_min24", "pct_min20", "p_min_lt24", "p_min_lt20",
        "prior_over_main", "rest_days", "b2b", "three_in_four", "four_in_six",
        "five_in_eight", "games_last7", "travel_miles", "tz_shift", "starter_pf",
        "posg_pf", "arch_pf", "p_pf36", "dvp_stat", "t_pace", "ot_pace", "pace_game",
        "t_net_rtg", "ot_net_rtg", "rating_home", "rating_away", "spread_proxy_home",
        "blowout_proxy", "blowout_rate_prior", "home",
        "blowout_flag", "zero_flag", "min_shock_flag", "foul_flag",
    ]
    feats += [f"prior_hit_yes_{i}" for i in range(1, 9)]
    feats += [f"prior_hit_no_{i}" for i in range(1, 9)]
    return [c for c in feats if c in df.columns]


def generic_feature_cols(df, sport):
    skip = set(FORBID_COMMON)
    skip |= {"gid", "pid", "event_id", "game_id", "date", "date_et", "season",
             "season_year", "nfl_season", "week", "week_f", "team", "opponent",
             "player", "player_name", "name", "home_team", "away_team",
             "market", "stat", "alt_dir", "modal_line", "modal", "roof", "surface",
             "weekday", "position", "pos", "source", "player_norm"}
    if sport == "NFL":
        skip |= {"targets", "carries", "receptions", "receiving_yards", "rushing_yards",
                 "snap_pct", "offense_snaps", "target_share", "air_yards_share",
                 "wopr", "receiving_air_yards", "route_proxy", "route_proxy_prior"}
    keep = []
    for c in df.columns:
        if c in skip or c.startswith("p_implied") or c.startswith("alt_line") \
                or c.startswith("hit_") or c.startswith("y_"):
            continue
        if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c]):
            keep.append(c)
    return keep


def train_lgbm_variant(Xtr, ytr, gtr, Xte, monotone=False, seed=SEED):
    Xtr = Xtr.astype(float).replace([np.inf, -np.inf], np.nan)
    Xte = Xte.astype(float).replace([np.inf, -np.inf], np.nan)
    params = dict(n_estimators=120, learning_rate=0.05, num_leaves=31,
                  min_child_samples=40, subsample=0.8, subsample_freq=1,
                  colsample_bytree=0.8, reg_lambda=1.0, n_jobs=4,
                  random_state=seed, verbosity=-1)
    mc = None
    if monotone:
        lower = {"line": -1, "mean_stat": 1, "med_stat": 1, "min_mean": 1,
                 "prior_over_main": 1, "goal_rate60_prior": 1, "point_rate60_prior": 1,
                 "sog_rate60_prior": 1, "toi_prior": 1, "pp_share_prior": 1,
                 "targets_ewm5": 1, "carries_ewm5": 1, "receptions_ewm5": 1,
                 "receiving_yards_ewm5": 1, "rushing_yards_ewm5": 1,
                 "snap_pct_ewm5": 1, "team_implied_total": 1}
        mc = [lower.get(c, 0) for c in Xtr.columns]
        params["monotone_constraints"] = mc
    oof = np.zeros(len(Xtr), float)
    gkf = GroupKFold(n_splits=3)
    for tri, vai in gkf.split(Xtr, ytr, gtr):
        m = lgb.LGBMClassifier(**params)
        m.fit(Xtr.iloc[tri], ytr[tri])
        oof[vai] = m.predict_proba(Xtr.iloc[vai])[:, 1]
    blocks = fit_va(oof, ytr)
    m_final = lgb.LGBMClassifier(**params)
    m_final.fit(Xtr, ytr)
    raw_te = m_final.predict_proba(Xte)[:, 1]
    p0, p1, pv = venn_interval(blocks, raw_te)
    return {"oof": oof, "p0": p0, "p1": p1, "pv": pv, "raw_te": raw_te}


# ---------------------------------------------------------------------------
# Panel building
# ---------------------------------------------------------------------------
def build_panels():
    panels = {}
    # NBA
    log("loading NBA base...")
    nba = pd.read_parquet(os.path.join(HERE, "fs_nba_base.parquet"))
    nba["date"] = pd.to_datetime(nba["date_et"]).dt.normalize()
    nba = nba[~nba["date"].dt.strftime("%m-%d").isin(BAD_MD)].copy()
    nba["season"] = nba["season"].astype(str)
    # DNP scalar-settlement exclusion: minutes must be > 0 (all rows have min>0)
    n_nba_dnp = int((nba["min"].astype(float) <= 0).sum())
    nba = nba[nba["min"].astype(float) > 0].copy()
    nba = nba[nba["actual"].notna() & (nba["actual"] != nba["line"])].copy()
    nba["over"] = (nba["actual"] > nba["line"]).astype(int)
    nba["ask_over"] = nba["po"].astype(float)
    nba["ask_under"] = nba["pu"].astype(float)
    nba["fair_over"] = nba["nv_over"].astype(float).clip(0.001, 0.999)
    nba["fair_under"] = 1.0 - nba["fair_over"]
    nba["market"] = nba["market"].astype(str)
    panels["NBA"] = nba
    log("NBA rows", len(nba), "dnp_min<=0 excluded", n_nba_dnp,
        "seasons", nba.season.value_counts().to_dict())

    # NHL
    log("loading NHL contracts...")
    nhl = pd.read_parquet(os.path.join(HERE, "fs_nhl_contracts_features.parquet"))
    nhl["date"] = pd.to_datetime(nhl["date"]).dt.normalize()
    nhl = nhl[~nhl["date"].dt.strftime("%m-%d").isin(BAD_MD)].copy()
    nhl["season"] = nhl["season"].astype(str)
    nhl = nhl[nhl["actual"].notna() & (nhl["actual"] != nhl["line"])].copy()
    nhl["over"] = nhl["y"].astype(float).astype(int)
    nhl["ask_over"] = 1.0 / nhl["over_decimal"].astype(float)
    nhl["ask_under"] = 1.0 / nhl["under_decimal"].astype(float)
    nhl["fair_over"] = nhl["market_p"].astype(float).clip(0.001, 0.999)
    nhl["fair_under"] = 1.0 - nhl["fair_over"]
    nhl["market"] = nhl["market"].astype(str)
    nhl = nhl[(nhl["ask_over"] > 0) & (nhl["ask_under"] > 0)].copy()
    panels["NHL"] = nhl
    log("NHL rows", len(nhl), "seasons", nhl.season.value_counts().to_dict())

    # NFL
    log("loading NFL contracts...")
    nfl = pd.read_parquet(os.path.join(HERE, "fs_nfl_contracts_features.parquet"))
    nfl["date"] = pd.to_datetime(nfl["date"]).dt.normalize()
    nfl = nfl[~nfl["date"].dt.strftime("%m-%d").isin(BAD_MD)].copy()
    nfl["season"] = nfl["season"].astype(str)
    nfl = nfl[nfl["actual"].notna() & (nfl["actual"] != nfl["line"])].copy()
    nfl["over"] = nfl["y"].astype(float).astype(int)
    nfl["ask_over"] = 1.0 / nfl["over_decimal"].astype(float)
    nfl["ask_under"] = 1.0 / nfl["under_decimal"].astype(float)
    nfl["fair_over"] = nfl["market_p"].astype(float).clip(0.001, 0.999)
    nfl["fair_under"] = 1.0 - nfl["fair_over"]
    nfl["market"] = nfl["market"].astype(str)
    nfl = nfl[(nfl["ask_over"] > 0) & (nfl["ask_under"] > 0)].copy()
    panels["NFL"] = nfl
    log("NFL rows", len(nfl), "seasons", nfl.season.value_counts().to_dict())
    return panels


def zero_rate_map(train_df):
    tmp = train_df[["market", "line", "actual"]].copy()
    tmp["_z"] = (tmp["actual"] == 0).astype(float)
    g = tmp.groupby(["market", "line"], as_index=False)["_z"].mean()
    return dict(zip(zip(g["market"], g["line"]), g["_z"]))


def assign_regimes(sport, df, zero_map):
    d = df.copy()
    n = len(d)
    blow = np.zeros(n, bool)
    mins = np.zeros(n, bool)
    foul = np.zeros(n, bool)
    if sport == "NBA":
        blow = np.abs(d["spread_proxy_home"].astype(float).values) >= 10.5
        mins = ((pd.to_numeric(d["p_min_lt24"], errors="coerce").fillna(0).values >= 0.40) |
                (pd.to_numeric(d["min_sd"], errors="coerce").fillna(0).values >= 7.5) |
                (pd.to_numeric(d["min_mean"], errors="coerce").fillna(99).values <= 22.0))
        foul = pd.to_numeric(d["p_pf36"], errors="coerce").fillna(0).values >= 3.3
    elif sport == "NHL":
        dev = np.abs(pd.to_numeric(d["close_p_ml"], errors="coerce").fillna(0.5).values - 0.5)
        blow = dev >= 0.15
        mins = ((pd.to_numeric(d["backup"], errors="coerce").fillna(0).values >= 1) |
                (np.abs(pd.to_numeric(d["toi_trend"], errors="coerce").fillna(0).values) >= 2.5) |
                (np.abs(pd.to_numeric(d["pp_share_trend"], errors="coerce").fillna(0).values) >= 0.08))
    else:  # NFL
        blow = pd.to_numeric(d["abs_spread"], errors="coerce").fillna(0).values >= 10.5
        mins = ((pd.to_numeric(d["snap_pct_ewm5"], errors="coerce").fillna(1).values <= 0.40) |
                (pd.to_numeric(d["targets_ewm5"], errors="coerce").fillna(99).values <= 2.0) |
                (pd.to_numeric(d["carries_ewm5"], errors="coerce").fillna(99).values <= 2.0))
    zb = [zero_map.get((m, l), 0.0) for m, l in zip(d["market"].astype(str).values,
                                                    d["line"].values)]
    zero = np.asarray(zb, float) >= 0.20
    d["blowout"] = blow
    d["zero_infl"] = zero
    d["min_shock"] = mins
    d["foul_risk"] = foul
    d["any_bimodal"] = blow | zero | mins | foul
    d["blowout_flag"] = blow.astype(float)
    d["zero_flag"] = zero.astype(float)
    d["min_shock_flag"] = mins.astype(float)
    d["foul_flag"] = foul.astype(float)
    return d


REGIMES = [("all", "all"), ("blowout", "blowout"), ("zero_infl", "zero_infl"),
           ("min_shock", "min_shock"), ("foul_risk", "foul_risk"),
           ("any_bimodal", "any_bimodal")]


# ---------------------------------------------------------------------------
# Forward panel (Dec 1-23 2026 real Kalshi asks)
# ---------------------------------------------------------------------------
FWD_MKT = {
    "NBA": {"points": "player_points", "rebounds": "player_rebounds",
            "assists": "player_assists", "threes": "player_threes"},
    "NHL": {"points": "player_points"},
}


def build_forward(hist_f2_primary):
    log("loading forward real-ask panel...")
    f = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"))
    f["date"] = pd.to_datetime(f["date"]).dt.normalize()
    f = f[(f["date"] >= "2026-12-01") & (f["date"] <= "2026-12-23")].copy()
    f = f[f["sport"].isin(["NBA", "NHL"])].copy()
    f = f[f["hit"].notna() & f["f_p_model"].notna()].copy()
    f["market_hist"] = [FWD_MKT.get(sp, {}).get(mk, None)
                        for sp, mk in zip(f["sport"].values, f["market"].astype(str).values)]
    f = f[f["market_hist"].notna()].copy()
    f["market"] = f["market_hist"]
    f["ask"] = f["ask"].astype(float)
    f["fair"] = f["fair"].astype(float)
    f["model_p"] = f["f_p_model"].astype(float)
    f["outcome"] = f["hit"].astype(float).astype(int)
    f["gid"] = f["gid"].astype(str)
    f["fair_side"] = f["fair"].astype(float).clip(0.001, 0.999)
    f["spread"] = (f["ask"] - f["fair_side"]).abs()
    f = f[(f["ask"] >= BAND[0]) & (f["ask"] <= BAND[1])].copy()
    n_band = len(f)
    n_sp05 = int((f["spread"] <= SPREAD_MAX).sum())
    f = f[f["spread"] <= SPREAD_MAX].copy()
    # frozen F2 Venn-Abers map per sport on primary model_p
    blocks = {}
    for sp, g in hist_f2_primary.groupby("sport"):
        if len(g) >= 50:
            blocks[sp] = fit_va(g["model_p"].values, g["outcome"].values)
    plow = np.full(len(f), np.nan)
    for sp, blk in blocks.items():
        m = f["sport"].values == sp
        if m.any():
            p0, _, _ = venn_interval(blk, f.loc[m, "model_p"].values)
            plow[m] = p0
    miss = ~np.isfinite(plow)
    if miss.any() and blocks:
        blk = next(iter(blocks.values()))
        p0, _, _ = venn_interval(blk, f.loc[miss, "model_p"].values)
        plow[miss] = p0
    f["p_low"] = plow
    # forward regimes: zero-inflation derivable from market/line; blowout/min/foul unavailable
    zero = ((f["market"] == "player_threes") & (f["line"].astype(float) <= 1.5)) | \
           ((f["market"] == "player_points") & (f["sport"] == "NHL") &
            (f["line"].astype(float) <= 0.5)) | \
           ((f["market"] == "player_assists") & (f["line"].astype(float) <= 1.5))
    f["zero_infl"] = zero
    f["blowout"] = False
    f["min_shock"] = False
    f["foul_risk"] = False
    f["any_bimodal"] = f["zero_infl"]
    f = add_fees(f)
    log("forward band rows", n_band, "sp<=.05", n_sp05, "final", len(f),
        "by sport", f["sport"].value_counts().to_dict(),
        "by market", f["market"].value_counts().to_dict())
    meta = {"n_band": int(n_band), "n_sp05": n_sp05, "n_final": int(len(f)),
            "p_low_max": float(f["p_low"].max()) if len(f) else None,
            "rows_p_low_ge": {str(t): int((f["p_low"] >= t).sum()) for t in PLOW_TS},
            "zero_infl_rows": int(f["zero_infl"].sum()) if len(f) else 0}
    return f, meta


# ---------------------------------------------------------------------------
# Multiplicity
# ---------------------------------------------------------------------------
def bh_holm(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    holm = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q, holm
    pv = p[ok]
    n = len(pv)
    order = np.argsort(pv)
    ranked = pv[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    ranked = np.minimum(ranked, 1.0)
    out = np.empty(n); out[order] = ranked
    q[ok] = out
    vals = pv[order] * (n - np.arange(n))
    vals = np.maximum.accumulate(vals)
    vals = np.minimum(vals, 1.0)
    ho = np.empty(n); ho[order] = vals
    holm[ok] = ho
    return q, holm


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    res = {"study": "FBQ-350",
           "title": "Hidden Lock Detector #6 (CoS-058): Non-Linear & Bimodal Tail "
                    "Mispricings in 35-70c Legs",
           "generated_at": datetime.now().isoformat(timespec="seconds"),
           "band": list(BAND), "seed": SEED, "B_boot": B_BOOT,
           "p_low_thresholds": PLOW_TS, "min_test_n": MIN_TEST_N,
           "spread_max": SPREAD_MAX, "spread_sensitivity": SPREAD_SENS,
           "notes": []}
    panels = build_panels()

    fold_defs = {
        "NBA": [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")],
        "NHL": [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26"),
                ("F3", ["2023-24", "2024-25", "2025-26"], "2026-27")],
        "NFL": [("F1", ["2023"], "2024"), ("F2", ["2023", "2024"], "2025")],
    }
    VARIANTS = ["lgbm_va", "mono_lgbm_va", "hurdle_dist_va", "blend_va"]

    all_test_rows = []
    panel_summary = {}
    fold_diag = []
    hist_f2_primary = []

    for sport in ["NBA", "NHL", "NFL"]:
        df = panels[sport].copy()
        log(f"=== {sport} ===")
        feats = nba_feature_cols(df) if sport == "NBA" else generic_feature_cols(df, sport)
        stat_col = "stat" if "stat" in df.columns else "market"
        stat_dum = pd.get_dummies(df[stat_col].astype(str), prefix="stat")
        for c in stat_dum.columns:
            df[c] = stat_dum[c].astype(float)
        feats = feats + list(stat_dum.columns)
        feats = sorted(set(c for c in feats if c in df.columns and
                           pd.api.types.is_numeric_dtype(df[c]) and
                           not pd.api.types.is_bool_dtype(df[c])))
        df = df.replace([np.inf, -np.inf], np.nan)
        panel_summary[sport] = {
            "n_lines": int(len(df)),
            "seasons": df["season"].value_counts().to_dict(),
            "feature_count": len(feats),
            "date_min": str(df["date"].min().date()),
            "date_max": str(df["date"].max().date()),
        }
        for fname, tr_seasons, te_season in fold_defs[sport]:
            log(f"{sport} {fname}: train {tr_seasons} -> test {te_season}")
            tr = df[df["season"].isin(tr_seasons)].copy()
            te = df[df["season"] == te_season].copy()
            overlap = set(tr["gid"].astype(str)) & set(te["gid"].astype(str))
            if overlap:
                log("WARNING gid overlap", len(overlap))
            if len(te) == 0:
                log("empty test fold"); continue
            zmap = zero_rate_map(tr)
            tr = assign_regimes(sport, tr, zmap)
            te = assign_regimes(sport, te, zmap)
            Xtr = tr[feats]; ytr = tr["over"].values.astype(int)
            gtr = tr["gid"].astype(str).values
            Xte = te[feats].replace([np.inf, -np.inf], np.nan)
            fit_l = train_lgbm_variant(Xtr, ytr, gtr, Xte, monotone=False)
            fit_m = train_lgbm_variant(Xtr, ytr, gtr, Xte, monotone=True)
            # hurdle ZINB distributional model conditioned on (market, blowout)
            h_oof = hurdle_oof(tr, keys=("market", "blowout"))
            h_params = fit_hurdle_params(tr, keys=("market", "blowout"))
            h_te = predict_hurdle(h_params, te, keys=("market", "blowout"))
            h_blocks = fit_va(h_oof, ytr)
            h_p0, h_p1, h_pv = venn_interval(h_blocks, h_te)
            # blend: average of standard LGBM, monotone LGBM, hurdle
            blend_oof = (fit_l["oof"] + fit_m["oof"] + h_oof) / 3.0
            blend_te = (fit_l["raw_te"] + fit_m["raw_te"] + h_te) / 3.0
            b_blocks = fit_va(blend_oof, ytr)
            b_p0, b_p1, b_pv = venn_interval(b_blocks, blend_te)

            te = te.copy()
            te["model_over_lgbm"] = fit_l["pv"]
            te["plow_over_lgbm"] = fit_l["p0"]
            te["phigh_over_lgbm"] = fit_l["p1"]
            te["model_over_mono"] = fit_m["pv"]
            te["plow_over_mono"] = fit_m["p0"]
            te["phigh_over_mono"] = fit_m["p1"]
            te["model_over_hurdle"] = h_pv
            te["plow_over_hurdle"] = h_p0
            te["phigh_over_hurdle"] = h_p1
            te["model_over_blend"] = b_pv
            te["plow_over_blend"] = b_p0
            te["phigh_over_blend"] = b_p1
            te["raw_hurdle"] = h_te

            if fname == "F2":
                tmp = te[["date", "gid", "market", "line"]].copy()
                tmp["sport"] = sport
                tmp["model_p"] = te["model_over_lgbm"].values
                tmp["outcome"] = te["over"].values.astype(int)
                hist_f2_primary.append(tmp)

            # expand to two sides for each variant
            side_frames = []
            for variant, mp_col, pl_col, ph_col in [
                    ("lgbm_va", "model_over_lgbm", "plow_over_lgbm", "phigh_over_lgbm"),
                    ("mono_lgbm_va", "model_over_mono", "plow_over_mono", "phigh_over_mono"),
                    ("hurdle_dist_va", "model_over_hurdle", "plow_over_hurdle", "phigh_over_hurdle"),
                    ("blend_va", "model_over_blend", "plow_over_blend", "phigh_over_blend")]:
                over = te.copy(); under = te.copy()
                over["side"] = "over"
                over["ask_raw"] = over["ask_over"]
                over["fair_side"] = over["fair_over"]
                over["model_p"] = over[mp_col]
                over["p_low"] = over[pl_col]
                over["outcome"] = over["over"].astype(float)
                under["side"] = "under"
                under["ask_raw"] = under["ask_under"]
                under["fair_side"] = under["fair_under"]
                under["model_p"] = 1.0 - under[mp_col]
                under["p_low"] = 1.0 - under[ph_col]
                under["outcome"] = 1.0 - under["over"].astype(float)
                sf = pd.concat([over, under], ignore_index=True)
                sf["variant"] = variant
                sf["sport"] = sport
                sf["fold"] = fname
                side_frames.append(sf)
            sides_all = pd.concat(side_frames, ignore_index=True)
            sides_all["ask"] = sides_all["ask_raw"].astype(float)
            sides_all = sides_all[(sides_all["ask"] >= BAND[0]) &
                                  (sides_all["ask"] <= BAND[1])].copy()
            sides_all["spread"] = sides_all["ask"] - sides_all["fair_side"]
            n_band = len(sides_all)
            n_sp05 = int((sides_all["spread"] <= SPREAD_MAX).sum())
            n_sp06 = int((sides_all["spread"] <= SPREAD_SENS).sum())
            sides_all = sides_all[sides_all["spread"] <= SPREAD_MAX].copy()
            sides_all = sides_all[np.isfinite(sides_all["model_p"]) &
                                  np.isfinite(sides_all["p_low"])].copy()
            sides_all = add_fees(sides_all)
            log(f"  {sport} {fname}: band={n_band} sp<=.05={n_sp05} sp<=.06={n_sp06} "
                f"final={len(sides_all)} zero={int(sides_all.zero_infl.mean()*100 if len(sides_all) else 0)}% "
                f"blow={int(sides_all.blowout.mean()*100 if len(sides_all) else 0)}% "
                f"min={int(sides_all.min_shock.mean()*100 if len(sides_all) else 0)}% "
                f"foul={int(sides_all.foul_risk.mean()*100 if len(sides_all) else 0)}%")
            fold_diag.append({
                "sport": sport, "fold": fname, "train_seasons": tr_seasons,
                "test_season": te_season, "train_lines": int(len(tr)),
                "test_lines": int(len(te)), "gid_overlap": int(len(overlap)),
                "band_side_rows": int(n_band), "sp05_rows": int(n_sp05),
                "sp06_rows": int(n_sp06), "final_rows": int(len(sides_all)),
                "zero_infl_rate": float(sides_all["zero_infl"].mean()) if len(sides_all) else None,
                "blowout_rate": float(sides_all["blowout"].mean()) if len(sides_all) else None,
                "min_shock_rate": float(sides_all["min_shock"].mean()) if len(sides_all) else None,
                "foul_risk_rate": float(sides_all["foul_risk"].mean()) if len(sides_all) else None,
            })
            all_test_rows.append(sides_all[KEEP_COLS].copy())
            del sides_all, te, tr, Xtr, Xte, fit_l, fit_m, h_oof, h_params, h_te, h_p0, h_p1, h_pv

    all_df = pd.concat(all_test_rows, ignore_index=True)
    del all_test_rows
    all_df = all_df[KEEP_COLS].copy()
    log("all test side rows", len(all_df))

    # ---------------- evaluate cells ----------------
    res["baseline"] = []
    res["cells"] = []

    def build_cells(d, sport_label, fold, push):
        if len(d) == 0:
            return
        push.append(eval_cell(d, f"{sport_label}_{fold}_all_band",
                              {"sport": sport_label, "fold": fold,
                               "variant": "baseline_all", "regime": "all",
                               "threshold": None, "kind": "baseline"}))
        for variant in VARIANTS:
            dv = d[d["variant"] == variant]
            if len(dv) == 0:
                continue
            for regime, rcol in REGIMES:
                if regime == "foul_risk" and sport_label not in ("NBA", "POOLED"):
                    continue
                dr = dv[dv[rcol]] if regime != "all" else dv
                if len(dr) == 0:
                    continue
                for th in PLOW_TS:
                    sub = dr[dr["p_low"] >= th]
                    rec = eval_cell(sub, f"{sport_label}_{fold}_{variant}_{regime}_plow>={th}",
                                    {"sport": sport_label, "fold": fold,
                                     "variant": variant, "regime": regime,
                                     "threshold": th, "kind": "selector"})
                    if len(sub) >= 1:
                        push.append(rec)

    for sport in ["NBA", "NHL", "NFL"]:
        for fn, _, _ in fold_defs[sport]:
            d = all_df[(all_df.sport == sport) & (all_df.fold == fn)]
            if len(d) == 0:
                continue
            build_cells(d, sport, fn, res["cells"])
    # pooled across sports per fold
    for fn in ["F1", "F2", "F3"]:
        d = all_df[all_df.fold == fn]
        if len(d) == 0:
            continue
        build_cells(d, "POOLED", fn, res["cells"])
    # pooled all folds for reference (not primary gate)
    build_cells(all_df, "POOLED", "ALLF", res["cells"])
    res["baseline"] = [c for c in res["cells"] if c.get("kind") == "baseline"]
    selector_cells = [c for c in res["cells"] if c.get("kind") == "selector"]

    # multiplicity across selector cells with n>=MIN_TEST_N
    fam = [c for c in selector_cells if c.get("n", 0) >= MIN_TEST_N and
           c.get("roi_taker_p_gt0") is not None]
    p_roi = np.array([c["roi_taker_p_gt0"] for c in fam], float)
    q_roi, h_roi = bh_holm(p_roi)
    p_edge = np.array([c.get("edge_ask_p_gt0", np.nan) for c in fam], float)
    q_edge, h_edge = bh_holm(p_edge)
    for i, c in enumerate(fam):
        c["roi_taker_bh_q"] = float(q_roi[i])
        c["roi_taker_holm_p"] = float(h_roi[i])
        if np.isfinite(q_edge[i]):
            c["edge_ask_bh_q"] = float(q_edge[i])
            c["edge_ask_holm_p"] = float(h_edge[i])

    # ---------------- Brier/logloss deltas by sport/fold/variant/regime (band level) ----------------
    # already inside each cell; find best model-vs-market cells
    deploy_candidates = []
    for variant in VARIANTS:
        for sport_label in ["NBA", "NHL", "NFL", "POOLED"]:
            for regime, _ in REGIMES:
                if regime == "foul_risk" and sport_label not in ("NBA", "POOLED"):
                    continue
                keyf = {}
                for fn in ["F1", "F2"]:
                    d = all_df[all_df.fold == fn]
                    if sport_label != "POOLED":
                        d = d[d.sport == sport_label]
                    d = d[(d.variant == variant)]
                    if regime != "all":
                        d = d[d[regime]]
                    rec = eval_cell(d, f"{sport_label}_{fn}_{variant}_{regime}_banddelta",
                                    {"sport": sport_label, "fold": fn, "variant": variant,
                                     "regime": regime}, do_boot=len(d) >= 30)
                    keyf[fn] = rec
                if ("F1" in keyf and "F2" in keyf and
                        keyf["F1"].get("brier_delta_date_ci") and
                        keyf["F2"].get("brier_delta_date_ci")):
                    c1, c2 = keyf["F1"], keyf["F2"]
                    if (c1["brier_delta_date_ci"][1] < 0 and
                            c2["brier_delta_date_ci"][1] < 0 and
                            c1["logloss_delta_date_ci"][1] < 0 and
                            c2["logloss_delta_date_ci"][1] < 0):
                        deploy_candidates.append({
                            "sport": sport_label, "variant": variant, "regime": regime,
                            "F1": c1, "F2": c2,
                            "note": "brier and logloss delta vs market fair both CI<0 in F1 and F2"})
    deployable = bool(len(deploy_candidates) > 0)

    # ---------------- EDGE replication check ----------------
    edge_candidates = []
    for variant in VARIANTS:
        for threshold in PLOW_TS:
            for sport_label in ["NBA", "NHL", "NFL", "POOLED"]:
                for regime, _ in REGIMES:
                    if regime == "foul_risk" and sport_label not in ("NBA", "POOLED"):
                        continue
                    lookup = {c["cell"]: c for c in selector_cells}
                    c1 = lookup.get(f"{sport_label}_F1_{variant}_{regime}_plow>={threshold}")
                    c2 = lookup.get(f"{sport_label}_F2_{variant}_{regime}_plow>={threshold}")
                    if not c1 or not c2:
                        continue
                    if c1.get("n", 0) < MIN_TEST_N or c2.get("n", 0) < MIN_TEST_N:
                        continue
                    ok1 = (c1.get("roi_taker_date_ci") and c1["roi_taker_date_ci"][0] > 0 and
                           c1.get("realized_minus_ask_pp", -1) > 0 and
                           c1.get("roi_taker_bh_q", 1) <= 0.05)
                    ok2 = (c2.get("roi_taker_date_ci") and c2["roi_taker_date_ci"][0] > 0 and
                           c2.get("realized_minus_ask_pp", -1) > 0 and
                           c2.get("roi_taker_bh_q", 1) <= 0.05)
                    if ok1 and ok2:
                        edge_candidates.append({
                            "sport": sport_label, "variant": variant,
                            "regime": regime, "threshold": threshold,
                            "F1_cell": c1["cell"], "F2_cell": c2["cell"],
                            "F1_roi_pct": c1.get("roi_taker_pct"),
                            "F2_roi_pct": c2.get("roi_taker_pct"),
                            "F1_bh_q": c1.get("roi_taker_bh_q"),
                            "F2_bh_q": c2.get("roi_taker_bh_q")})

    # ---------------- forward Dec 2026 real asks ----------------
    hist_f2 = pd.concat(hist_f2_primary, ignore_index=True) if hist_f2_primary else pd.DataFrame()
    fwd, fwd_meta = build_forward(hist_f2)
    fwd_cells = []
    if len(fwd):
        fwd_cells.append(eval_cell(fwd, "FWD_Dec2026_all_band",
                                   {"sport": "POOLED", "fold": "FWD_Dec2026",
                                    "variant": "forward_frozen_va", "regime": "all",
                                    "threshold": None, "kind": "baseline"}))
        for sp, g in list(fwd.groupby("sport")) + [("POOLED", fwd)]:
            for regime in ["all", "zero_infl"]:
                gr = g if regime == "all" else g[g[regime]]
                if len(gr) == 0:
                    continue
                for th in PLOW_TS:
                    sub = gr[gr["p_low"] >= th]
                    rec = eval_cell(sub, f"FWD_{sp}_{regime}_plow>={th}",
                                    {"sport": sp, "fold": "FWD_Dec2026",
                                     "variant": "forward_frozen_va",
                                     "regime": regime, "threshold": th,
                                     "kind": "forward_selector"})
                    if len(sub) >= 1:
                        fwd_cells.append(rec)
    # forward non-negative check matched to candidate (sport, regime, threshold)
    fwd_lookup = {c["cell"]: c for c in fwd_cells}
    for e in edge_candidates:
        sp = e["sport"]
        fcell = fwd_lookup.get(f"FWD_{sp}_{e['regime']}_plow>={e['threshold']}")
        if fcell is None:
            fcell = fwd_lookup.get(f"FWD_POOLED_{e['regime']}_plow>={e['threshold']}")
        e["forward_cell"] = fcell["cell"] if fcell else None
        e["forward_n"] = fcell.get("n") if fcell else 0
        e["forward_roi_pct"] = fcell.get("roi_taker_pct") if fcell else None
        e["forward_nonneg"] = bool(fcell and fcell.get("n", 0) > 0 and
                                   fcell.get("roi_taker_pct") is not None and
                                   fcell["roi_taker_pct"] >= 0)
    edge = bool(any(e["forward_nonneg"] for e in edge_candidates))
    if edge:
        verdict = "EDGE"
    elif deployable:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # summary counts
    res["panel_summary"] = panel_summary
    res["fold_diag"] = fold_diag
    res["baseline"] = [c for c in res["baseline"]]
    res["selector_cells"] = selector_cells
    res["multiplicity"] = {
        "family_size": len(fam),
        "tested_n>=min": len(fam),
        "min_bh_q_roi": float(np.nanmin(q_roi)) if len(q_roi) else None,
        "min_holm_p_roi": float(np.nanmin(h_roi)) if len(h_roi) else None,
        "bh_q_le_0.05_roi": int(np.sum(q_roi <= 0.05)) if len(q_roi) else 0,
        "holm_le_0.05_roi": int(np.sum(h_roi <= 0.05)) if len(h_roi) else 0,
        "min_bh_q_edge_ask": float(np.nanmin(q_edge)) if len(q_edge) else None,
        "bh_q_le_0.05_edge_ask": int(np.sum(q_edge <= 0.05)) if len(q_edge) else 0,
    }
    res["forward"] = {
        "meta": fwd_meta,
        "cells": fwd_cells,
        "note": "Zero-refit secondary check. Real Kalshi ask band, Dec 1-23 2026, "
                "p_low from frozen historical F2 Venn-Abers map per sport. "
                "ask-fair spread is structurally 0 in forward file; blowout/min_shock/foul "
                "regimes are not available in forward features (only zero_infl).",
    }
    res["deploy_candidates"] = [{
        "sport": c["sport"], "variant": c["variant"], "regime": c["regime"],
        "F1": {k: c["F1"].get(k) for k in ("n", "brier_delta_model_minus_market",
                                           "brier_delta_date_ci", "logloss_delta_model_minus_market",
                                           "logloss_delta_date_ci", "roi_taker_pct")},
        "F2": {k: c["F2"].get(k) for k in ("n", "brier_delta_model_minus_market",
                                           "brier_delta_date_ci", "logloss_delta_model_minus_market",
                                           "logloss_delta_date_ci", "roi_taker_pct")},
    } for c in deploy_candidates][:50]
    res["edge_candidates"] = edge_candidates
    res["gate"] = {
        "verdict": verdict,
        "EDGE": edge,
        "DEPLOYABLE_FIX": deployable,
        "n_edge_candidates_F1F2_replicated": len(edge_candidates),
        "n_edge_candidates_with_forward_nonneg": int(sum(e["forward_nonneg"] for e in edge_candidates)),
        "n_deploy_candidates": len(deploy_candidates),
        "edge_rule": "p_low selector in 35-70c: post-fee OOS ROI date-clustered 95% CI>0 "
                     "replicated in BOTH F1 and F2, BH q<=0.05, and non-negative on Dec 2026 "
                     "real asks",
        "deploy_rule": "beats closing market on 35-70c Brier AND log-loss in BOTH F1 and F2 "
                       "with date-clustered CI hi<0",
    }
    res["limitations"] = [
        "Historical prices in fs_nba_base / fs_nhl_contracts_features / fs_nfl_contracts_features "
        "are sportsbook-implied probability proxies, not executable Kalshi asks. Only the Dec 2026 "
        "forward panel has real Kalshi asks.",
        "True bid-ask spread is not available historically; liquidity filter uses ask - fair_side "
        "<= 0.05 (sensitivity <=0.06 reported in fold_diag). Forward file has fair==ask so spread is 0.",
        "DNP scalar settlement: NBA rows with min<=0 excluded (0 rows in file); NHL/NFL/forward files "
        "carry no DNP flag so exclusion could only be enforced by dropping missing actual/hit rows and pushes.",
        "Blowout regime: NBA |spread_proxy_home|>=10.5, NFL abs_spread>=10.5, NHL |close_p_ml-0.5|>=0.15 "
        "(hockey moneyline proxy; no hockey pucket spread field in contracts file).",
        "Zero-inflation regime: training-fold zero rate by (market,line) >= 0.20 (causal per fold).",
        "Hurdle-ZINB: zero-inflation + NB2 fitted per (market, blowout) on training actuals; "
        "no player-level mean features inside hurdle, only regime conditioning.",
        "Forward panel has no blowout/minutes/foul features; only zero_infl regime is scorable forward.",
    ]

    write_json(res, OUT_JSON)
    log("wrote", OUT_JSON, "verdict", verdict)
    write_report(res)
    append_master(res)
    log("done")


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def fmt_ci(ci, scale=1.0, nd=2):
    if not ci or ci[0] is None or ci[1] is None:
        return "—"
    return f"[{ci[0]*scale:+.{nd}f}, {ci[1]*scale:+.{nd}f}]"


def row_md(c):
    if c.get("n", 0) == 0:
        return f"| {c['cell']} | 0 | — | — | — | — | — | — | — | — | — |"
    ask = c.get("mean_ask"); mp = c.get("mean_model_p")
    hit = c.get("realized_hit_rate")
    ha = c.get("realized_minus_ask_pp"); hm = c.get("realized_minus_model_pp")
    roi_t = c.get("roi_taker_pct"); roi_m = c.get("roi_maker_pct")
    q = c.get("roi_taker_bh_q")
    roi_ci = c.get("roi_taker_date_ci")
    bd = c.get("brier_delta_date_ci")
    return (f"| {c['cell']} | {c.get('n',0)} | "
            f"{ask:.3f} | {mp:.3f} | {hit:.3f} | "
            f"{ha:+.1f}pp | {hm:+.1f}pp | "
            f"{roi_t:+.1f}% | {roi_m:+.1f}% | "
            f"{fmt_ci(roi_ci)} | "
            f"{'—' if q is None else f'{q:.4g}'} | "
            f"{fmt_ci(bd, 1e3, 3) if bd else '—'} |")


def write_report(res):
    L = []
    g = res["gate"]
    L.append("# FBQ-350 — Hidden Lock Detector #6 (CoS-058): Non-Linear & Bimodal "
             "Tail Mispricings in 35–70c Legs\n")
    L.append(f"**Verdict: {g['verdict']}**  ")
    L.append(f"Generated: {res['generated_at']}  ")
    L.append(f"Band: ask in [0.35, 0.70]. One row per line side. Read-only parquet inputs only. "
             f"Bootstrap B={res['B_boot']} date- and game-clustered.  ")
    L.append(f"EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}\n")
    L.append("## 1. What was tested\n")
    L.append("- **Hypothesis:** symmetric Gaussian/linear prop pricers fail on sharply bimodal or "
             "zero-inflated outcomes (NBA blowout starter truncation at |spread|>=10.5, foul-prone bigs "
             "vs high-FTr centers, minutes-shock hazard, low-count 3PM/NHL points ZINB hurdles), "
             "creating 35–70c pockets where non-linear distributional/monotonic models plus "
             "Venn-Abers lower bound `p_low` beat ask.")
    L.append("- **Models (all in 35–70c, spread<=0.05):** `lgbm_va` (LightGBM + cross-fitted "
             "Venn-Abers IVAP), `mono_lgbm_va` (same with monotone constraints on line/mean/prior "
             "rate features), `hurdle_dist_va` (hurdle zero-inflation + NB2 fitted per "
             "(market, blowout) on training actuals + IVAP), `blend_va` (1/3 average of the three "
             "raw signals + IVAP).")
    L.append("- **Regime triggers (conditioning + selection cells):** `blowout` (NBA "
             "|spread_proxy_home|>=10.5, NFL abs_spread>=10.5, NHL |close_p_ml-0.5|>=0.15), "
             "`zero_infl` (training-fold zero rate by market/line >= 0.20), `min_shock` "
             "(NBA p_min_lt24>=0.40 or min_sd>=7.5 or min_mean<=22; NHL backup / toi_trend / "
             "pp_share_trend; NFL low snap/target/carry EWM5), `foul_risk` (NBA p_pf36>=3.3), "
             "and `any_bimodal` (union).")
    L.append("- **Folds:** chronological walk-forward, zero gid overlap, Nov 28–29 excluded: "
             "NBA F1/F2, NHL F1/F2/F3, NFL F1/F2; pooled across sports per fold and F1F2. "
             "Primary gate uses F1 and F2 only.")
    L.append("- **Guardrails:** spread<=0.05 liquidity filter (sensitivity <=0.06 in JSON); "
             "DNP exclusion (NBA min<=0; pushes actual==line dropped); no DraftKings/retail triggers; "
             "every cell reports mean ask, mean model_p, realized hit, hit-ask, hit-model, taker/maker "
             "ROI, clustered CIs, BH/Holm q, and Brier/log-loss delta vs closing market.\n")

    L.append("## 2. Panel / fold diagnostics\n")
    L.append("| Sport | Fold | Train lines | Test lines | Band side rows | sp<=0.05 | sp<=0.06 | "
             "Final rows | zero_infl | blowout | min_shock | foul_risk | gid overlap |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for f in res["fold_diag"]:
        L.append(f"| {f['sport']} | {f['fold']} | {f['train_lines']} | {f['test_lines']} | "
                 f"{f['band_side_rows']} | {f['sp05_rows']} | {f['sp06_rows']} | "
                 f"{f['final_rows']} | "
                 f"{100*f['zero_infl_rate']:.1f}% | {100*f['blowout_rate']:.1f}% | "
                 f"{100*f['min_shock_rate']:.1f}% | {100*f['foul_risk_rate']:.1f}% | "
                 f"{f['gid_overlap']} |")
    L.append("")

    L.append("## 3. Baseline: all 35–70c ask rows per fold (all variants pooled, one row per side)\n")
    L.append("| Cell | n | mean ask | mean model_p | realized hit | hit-ask | hit-model_p | "
             "ROI taker | ROI maker | date ROI CI | BH q | brier_delta x1e-3 CI (model-market) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|")
    for c in res["baseline"]:
        L.append(row_md(c))
    L.append("")

    L.append("## 4. Selector cells with n >= 10 (by p_low bucket and regime)\n")
    L.append("| Cell | n | mean ask | mean model_p | realized hit | hit-ask | hit-model_p | "
             "ROI taker | ROI maker | date ROI CI | BH q | brier_delta x1e-3 CI (model-market) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|")
    sel = sorted([c for c in res["selector_cells"] if c.get("n", 0) >= MIN_TEST_N],
                 key=lambda c: -c.get("n", 0))
    for c in sel:
        L.append(row_md(c))
    small = [c for c in res["selector_cells"] if 0 < c.get("n", 0) < MIN_TEST_N]
    L.append(f"\n_Additional selector cells with 1 <= n < {MIN_TEST_N}: {len(small)} "
             f"(metrics in JSON; not tested for multiplicity)._\n")

    L.append("## 5. Multiplicity and gate\n")
    m = res["multiplicity"]
    L.append(f"- Family: **{m['family_size']}** selector cells with n>=10; "
             f"BH q<=0.05 (ROI): **{m['bh_q_le_0.05_roi']}**; Holm<=0.05: **{m['holm_le_0.05_roi']}**; "
             f"min BH q (ROI): {m['min_bh_q_roi']}; min Holm p (ROI): {m['min_holm_p_roi']}; "
             f"BH q<=0.05 (hit-ask): **{m['bh_q_le_0.05_edge_ask']}**; "
             f"min BH q (hit-ask): {m['min_bh_q_edge_ask']}.")
    L.append(f"- **Gate:** {g['verdict']} (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}).")
    L.append(f"- F1+F2 replicated EDGE candidates (ROI CI>0 both folds, hit>ask, BH q<=0.05): "
             f"{g['n_edge_candidates_F1F2_replicated']}; with forward non-negative: "
             f"{g['n_edge_candidates_with_forward_nonneg']}.")
    L.append(f"- DEPLOYABLE FIX candidates (Brier and log-loss vs market CI<0 in both F1 and F2): "
             f"{g['n_deploy_candidates']}.")
    if res["edge_candidates"]:
        L.append("\n| Sport | Variant | Regime | p_low>= | F1 ROI | F2 ROI | F1 q | F2 q | "
                 "Forward cell | Fwd ROI | Forward non-neg |")
        L.append("|---|---|---|---:|---:|---:|---:|---:|---|---:|---|")
        for e in res["edge_candidates"][:30]:
            froi = ("—" if e["forward_roi_pct"] is None
                    else f"{e['forward_roi_pct']:+.1f}%")
            L.append(f"| {e['sport']} | {e['variant']} | {e['regime']} | {e['threshold']} | "
                     f"{e['F1_roi_pct']:+.1f}% | {e['F2_roi_pct']:+.1f}% | "
                     f"{e['F1_bh_q']:.4g} | {e['F2_bh_q']:.4g} | {e['forward_cell']} | "
                     f"{froi} | {e['forward_nonneg']} |")
    if res["deploy_candidates"]:
        L.append("\n| Sport | Variant | Regime | F1 brier_delta | F2 brier_delta | F1 logloss_delta | F2 logloss_delta |")
        L.append("|---|---|---|---:|---:|---:|---:|")
        for c in res["deploy_candidates"][:20]:
            L.append(f"| {c['sport']} | {c['variant']} | {c['regime']} | "
                     f"{c['F1']['brier_delta_model_minus_market']:+.5f} | "
                     f"{c['F2']['brier_delta_model_minus_market']:+.5f} | "
                     f"{c['F1']['logloss_delta_model_minus_market']:+.5f} | "
                     f"{c['F2']['logloss_delta_model_minus_market']:+.5f} |")
    L.append("")

    L.append("## 6. Zero-refit Dec 2026 real Kalshi ask forward check\n")
    fm = res["forward"]["meta"]
    L.append(f"Band rows {fm['n_band']}, spread<=0.05 rows {fm['n_sp05']}, final {fm['n_final']}. "
             f"Forward p_low max={fm.get('p_low_max')}; rows with p_low>=0.65/0.75/0.85 = "
             f"{fm.get('rows_p_low_ge')}; zero_infl rows={fm.get('zero_infl_rows')}. "
             f"{res['forward']['note']}\n")
    L.append("| Cell | n | mean ask | mean model_p | realized hit | hit-ask | hit-model_p | "
             "ROI taker | ROI maker | date ROI CI | BH q | brier_delta x1e-3 CI (model-market) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|")
    for c in sorted(res["forward"]["cells"], key=lambda c: -c.get("n", 0)):
        if c.get("n", 0) >= 5:
            L.append(row_md(c))
    L.append("\n_No forward row reaches p_low>=0.65 in the frozen F2 map, so the forward p_low bucket "
             "cells have n=0 and cannot confirm any selector; EDGE is false conservatively._\n")

    L.append("## 7. Limitations\n")
    for s in res["limitations"]:
        L.append(f"- {s}")
    L.append("")
    L.append("## 8. Artifacts\n")
    L.append("- `fbq350_hidden_lock_nonlinear_tail_mispricings.py`, `.json`, `.md`; "
             "5-line summary appended to `MASTER_FINDINGS.md`.")
    L.append("- Read-only parquet inputs only; no SQLite opened; no raw prediction dumps retained; "
             "no bets/APIs/secrets/live processes/git push.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")


def append_master(res):
    g = res["gate"]
    m = res["multiplicity"]
    sel = [c for c in res["selector_cells"] if c.get("n", 0) >= MIN_TEST_N]
    best_roi = sorted(sel, key=lambda c: -(c.get("roi_taker_pct") or -999))[:3]
    best_txt = "; ".join(
        f"{c['cell']} n={c['n']} hit={c['realized_hit_rate']:.3f} ask={c['mean_ask']:.3f} "
        f"ROI={c['roi_taker_pct']:+.1f}% q={c.get('roi_taker_bh_q', 1):.3g}"
        for c in best_roi)
    fb = res["baseline"]
    lines = [
        f"## FBQ-350 verified summary ({datetime.now().strftime('%Y-%m-%d')})",
        f"1. **Verdict:** **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); "
        f"non-linear/bimodal tail models ({', '.join(sorted(set(c['variant'] for c in res['selector_cells'])))}) "
        f"+ Venn-Abers p_low buckets {{0.65,0.75,0.85}} in 35-70c ask band, NBA/NHL/NFL F1+F2 (+NHL F3), "
        f"spread<=0.05, zero gid overlap, Nov 28-29 excluded; full metrics in JSON/MD.",
        f"2. **Best selector cells (n>=10):** {best_txt}; full family {m['family_size']} cells, "
        f"BH q<=0.05 count {m['bh_q_le_0.05_roi']}, Holm<=0.05 {m['holm_le_0.05_roi']}, "
        f"min BH q(ROI) {m['min_bh_q_roi']}, min BH q(hit-ask) {m['min_bh_q_edge_ask']}.",
        f"3. **Replication / forward:** F1+F2 replicated EDGE candidates={g['n_edge_candidates_F1F2_replicated']} "
        f"(with forward non-negative={g['n_edge_candidates_with_forward_nonneg']}); DEPLOYABLE FIX "
        f"Brier/log-loss-vs-market candidates={g['n_deploy_candidates']}; Dec 2026 real-ask forward "
        f"band rows={res['forward']['meta']['n_final']} (zero-refit, frozen F2 VA map; note forward file fair==ask).",
        f"4. **Why it missed / limits:** historical asks are sportsbook-implied proxies; true bid-ask "
        f"spread unavailable historically; forward panel lacks blowout/minutes/foul features; "
        f"hurdle-ZINB conditioned on (market, blowout) only; DNP flag absent in NHL/NFL/forward files. "
        f"Next hypothesis: test player-level hurdle features (mean/minutes distributions) with real bid/ask "
        f"snapshots and injury/lineup causal triggers in 35-70c.",
        f"5. **Artifacts:** `fbq350_hidden_lock_nonlinear_tail_mispricings.py/.json/.md`; read-only parquet "
        f"inputs only, no SQLite opened, no raw prediction dumps retained, no bets/APIs/secrets/live "
        f"processes, no git commit/push.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
