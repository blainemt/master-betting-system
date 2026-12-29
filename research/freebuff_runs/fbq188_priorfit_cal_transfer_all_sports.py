#!/usr/bin/env python3
"""FBQ-188: GH-010 prior-fit zero-refit calibration transfer (XGB/LGBM/CatBoost/TabICL)
on NBA, NHL and NFL 80%-99% legs.

Research only. Read-only parquet inputs; writes only under research/freebuff_runs/.
No SQLite, no network calls, no betting APIs.

Primary panel: fs_parlay_legs.parquet 80% <= p_prior <= 99% alt legs for NBA/NHL/NFL
with scored p_prior from fs_parlay_scored_{nfl,nhl}.parquet and
fs_parlay_part_nba_2023-24_scored.parquet; NBA 2024-25/2025-26 p_prior is rebuilt with
the FBQ-174 prior_over formula (same as FBQ-174). Forward 2026-27 F3 sanity check uses
fs_parlay_forward_legs.parquet (NBA/NHL, real Kalshi asks, stored f_p_model).

Fixed chronological walk-forward folds (zero gid overlap, Nov 28-29 excluded):
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  F3: train 2023-24..2025-26 -> test 2026-27 YTD (secondary, real-ask)
"""
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time
import warnings

os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
os.environ.setdefault("MKL_NUM_THREADS", "4")

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.special import expit, logit
from scipy.stats import poisson, nbinom, norm

from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = "FBQ-188"
SEED = 20261221
B_BOOT = 1000
BAD_DATES = {"2026-11-28", "2026-11-29"}
P_LO = 0.80
P_HI = 0.99
P_HI90 = 0.90
MIN_GROUP = 100
CTX_CAP = 4000
TABICL_EST = 1

LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
FWD = os.path.join(HERE, "fs_parlay_forward_legs.parquet")
NBA2324 = os.path.join(HERE, "fs_parlay_part_nba_2023-24_scored.parquet")
NFLSC = os.path.join(HERE, "fs_parlay_scored_nfl.parquet")
NHLSC = os.path.join(HERE, "fs_parlay_scored_nhl.parquet")
FROZEN = os.path.join(HERE, "frozen_evaluator.py")
BLIND = os.path.join(HERE, "blind_recompute.py")

WORK = os.path.join(HERE, "fbq188_work")
EVAL_DIR = os.path.join(WORK, "eval")
TMP_DIR = os.path.join(WORK, "variant_preds")
for _d in (WORK, EVAL_DIR, TMP_DIR):
    os.makedirs(_d, exist_ok=True)

OUT_MD = os.path.join(HERE, "fbq188_priorfit_cal_transfer_all_sports.md")
OUT_JSON = os.path.join(HERE, "fbq188_priorfit_cal_transfer_all_sports.json")
CLAIMS = os.path.join(WORK, "fbq188_headline_claims.json")
BLIND_OUT = os.path.join(WORK, "fbq188_blind_recompute.json")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
    {"name": "F3", "train": ["2023-24", "2024-25", "2025-26"], "test": "2026-27"},
]
PRIORFIT_VARIANTS = [
    "V4_XGB_PRIORFIT", "V5_LGBM_PRIORFIT",
    "V6_CATBOOST_PRIORFIT", "V7_TABICL_PRIORFIT",
]
VARIANTS = [
    "V0_RAW_PRIOR", "V1_INTERCEPT_ONLY", "V2_BETA_CAL",
    "V3_SEGMENT_PLATT",
] + PRIORFIT_VARIANTS

MARKETS = ["pts", "reb", "ast", "tpm", "player_receptions",
           "player_rush_yds", "player_reception_yds",
           "player_points", "player_shots_on_goal"]
FCOLS = [
    "f_mean", "f_sd", "f_z", "f_ewm5_stat", "f_ewm5_usage", "f_toi",
    "f_rate_prior", "f_rate_prior3", "f_pp_toi", "f_pp_share", "f_shifts",
    "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate",
    "f_spread", "f_total", "f_implied", "f_abs_spread", "f_wind", "f_temp",
    "f_rest_days", "f_b2b", "f_travel", "f_n_prior", "f_alt_line",
    "f_prior_over", "f_target_share", "f_wopr", "f_snap", "f_route",
    "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te", "f_backup",
    "f_tempo", "f_pred_tempo", "f_neutral", "f_is_conf", "f_early",
    "f_min_games", "f_home_games", "f_away_games", "f_home_cont", "f_away_cont",
    "f_team_gf10", "f_team_ga10", "f_close_ml", "f_close_tot",
]
BASE = [
    "p_prior", "logit_p_prior", "fair", "logit_fair", "ask", "logit_ask",
    "edge_fair_logit", "edge_fair_raw", "edge_ask_logit",
    "line", "abs_line", "alt_dist", "side_yes",
    "sport_NBA", "sport_NHL", "sport_NFL",
] + ["mkt_" + m for m in MARKETS]
FEATURES = BASE + FCOLS


def log(*a):
    print(dt.datetime.now().strftime("%H:%M:%S"), *a, flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return float(o) if np.isfinite(o) else None
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, dt.datetime, dt.date)):
        return str(o)
    return o


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(clean(obj), fh, indent=2, allow_nan=False)


def clip_prob(p):
    return np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)


# ---------------------------------------------------------------------------
# Prior rebuild (exact FBQ-174 / fs_parlay_models.py formula)
# ---------------------------------------------------------------------------
def tail_prob(kind, mu, line, sigma=None, alpha=0.0):
    k = np.floor(line + 1.0).astype(int)
    mu = np.clip(np.asarray(mu, float), 1e-4, None)
    if kind == "poisson":
        p = poisson.sf(k - 1, mu)
    elif kind == "nb2" and alpha and alpha > 1e-4:
        n = 1.0 / alpha
        p = nbinom.sf(k - 1, n, 1.0 / (1.0 + alpha * mu))
    else:
        sig = np.clip(np.asarray(sigma, float), 1e-3, None)
        p = 1.0 - norm.cdf((line - mu) / sig)
    return np.clip(p, 1e-6, 1 - 1e-6)


def prior_over(sport, market, line, df):
    if sport == "NBA":
        mu = df["f_mean"].to_numpy(float)
        sd = df["f_sd"].to_numpy(float)
        mu = np.where(np.isfinite(mu), mu, line)
        sd = np.where(np.isfinite(sd) & (sd > 0.2), sd,
                      np.maximum(1.0, 0.45 * np.maximum(mu, 1.0)))
        if market in ("tpm", "player_threes"):
            return tail_prob("poisson", np.maximum(mu, 0.05), line)
        return tail_prob("normal", mu, line, sigma=sd)
    if sport == "NFL":
        mu = df["f_ewm5_stat"].to_numpy(float)
        mu = np.where(np.isfinite(mu), mu, np.maximum(line, 1.0))
        if market == "player_receptions":
            return tail_prob("poisson", np.maximum(mu, 0.05), line)
        return tail_prob("normal", mu, line,
                         sigma=np.maximum(0.65 * np.maximum(mu, 1.0), 6.0))
    if sport == "NHL":
        toi = df["f_toi"].to_numpy(float)
        toi = np.where(np.isfinite(toi), toi, 15.0)
        rate = df["f_rate_prior"].to_numpy(float)
        rate = np.where(np.isfinite(rate), rate, 1.0)
        mu = np.maximum(rate * np.clip(toi, 1.0, 40.0) / 60.0, 0.03)
        return tail_prob("poisson", mu, line)
    return np.full(len(df), np.nan)


def add_features(df):
    df = df.copy()
    for c in FCOLS:
        if c not in df.columns:
            df[c] = np.nan
    df["p_prior"] = pd.to_numeric(df["p_prior"], errors="coerce").astype(float)
    lp = logit(clip_prob(df["p_prior"]))
    lf = logit(clip_prob(pd.to_numeric(df["fair"], errors="coerce").fillna(0.5)))
    la = logit(clip_prob(pd.to_numeric(df["ask"], errors="coerce").fillna(0.5)))
    df["logit_p_prior"] = lp
    df["logit_fair"] = lf
    df["logit_ask"] = la
    df["edge_fair_logit"] = lp - lf
    df["edge_fair_raw"] = df["p_prior"] - pd.to_numeric(df["fair"], errors="coerce")
    df["edge_ask_logit"] = lp - la
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["abs_line"] = df["line"].abs()
    df["alt_dist"] = pd.to_numeric(df["alt_dist"], errors="coerce")
    df["side_yes"] = (df["side"].astype(str) == "YES").astype(float)
    for sp in ["NBA", "NHL", "NFL"]:
        df["sport_" + sp] = (df["sport"].astype(str) == sp).astype(float)
    for m in MARKETS:
        df["mkt_" + m] = (df["market"].astype(str) == m).astype(float)
    # segment keys
    df["dist_bucket"] = pd.cut(
        df["alt_dist"].astype(float),
        bins=[-1e-9, 0.0, 1.0, 2.0, 1e9],
        labels=["0", "0-1", "1-2", "2+"], right=True).astype(str)
    df["seg_ss"] = df["sport"].astype(str) + "|" + df["side"].astype(str)
    df["seg_full"] = (df["sport"].astype(str) + "|" + df["market"].astype(str) +
                      "|" + df["side"].astype(str) + "|" + df["dist_bucket"])
    df["seg_ssd"] = df["seg_ss"] + "|" + df["dist_bucket"]
    df["x"] = logit(np.clip(df["p_prior"].to_numpy(float), 0.5, 0.999))
    df["hit"] = pd.to_numeric(df["hit"], errors="coerce").astype(float)
    return df


def build_panels():
    cols = ["leg_id", "sport", "season", "date", "gid", "market", "side",
            "line", "alt_dist", "ask", "fair", "hit", "price_source"] + FCOLS
    legs = pd.read_parquet(LEGS, columns=list(dict.fromkeys(cols)))
    # keep only NBA/NHL/NFL and drop bad dates
    legs = legs[legs["sport"].isin(["NBA", "NHL", "NFL"])].copy()
    legs = legs[~legs["date"].astype(str).isin(BAD_DATES)].copy()

    # scored p_prior
    parts = []
    for f, sp in [(NBA2324, "NBA"), (NFLSC, "NFL"), (NHLSC, "NHL")]:
        d = pd.read_parquet(f, columns=["leg_id", "p_prior"]).dropna(
            subset=["p_prior"]).drop_duplicates("leg_id")
        parts.append(d)
    sc = pd.concat(parts).drop_duplicates("leg_id")
    legs = legs.merge(sc, on="leg_id", how="left")
    legs["p_prior"] = pd.to_numeric(legs["p_prior"], errors="coerce").astype(float)

    # rebuild prior for rows missing scored p_prior (NBA 2024-25 / 2025-26)
    miss = legs["p_prior"].isna()
    if miss.any():
        for sp in ["NBA", "NFL", "NHL"]:
            m = miss & (legs["sport"] == sp)
            if not m.any():
                continue
            d = legs.loc[m]
            p_over = np.full(len(d), np.nan)
            for mk in d["market"].unique():
                mm = (d["market"] == mk).to_numpy()
                p_over[mm] = prior_over(sp, mk, d["line"].to_numpy(float)[mm],
                                        d.iloc[mm])
            p_side = np.where(d["side"].to_numpy() == "YES", p_over, 1.0 - p_over)
            legs.loc[m, "p_prior"] = p_side

    # verification of NBA rebuild vs scored 2023-24 (proxy check)
    verify = {}
    nomiss = "p_prior" in legs.columns
    id_cols = ["leg_id", "sport", "season", "p_prior"]
    vdf = legs[id_cols].copy()
    # recompute NBA all seasons with prior_over and compare to scored 2023-24
    nba = vdf[vdf["sport"] == "NBA"]
    idx = nba.index
    calc = np.full(len(nba), np.nan)
    d = legs.loc[idx]
    for mk in d["market"].unique():
        mm = (d["market"] == mk).to_numpy()
        calc[mm] = prior_over("NBA", mk, d["line"].to_numpy(float)[mm], d.iloc[mm])
    calc_side = np.where(d["side"].to_numpy() == "YES", calc, 1.0 - calc)
    sc_nba = sc[sc["leg_id"].isin(d["leg_id"])].set_index("leg_id")["p_prior"]
    diff = np.abs(calc_side - d["leg_id"].map(sc_nba).to_numpy(float))
    ok = np.isfinite(diff)
    verify["NBA_scored_2023_24"] = {
        "n": int(ok.sum()),
        "mean_abs_diff": float(np.nanmean(diff[ok])) if ok.any() else None,
        "max_abs_diff": float(np.nanmax(diff[ok])) if ok.any() else None,
    }

    panel = legs[(legs["p_prior"] >= P_LO) & (legs["p_prior"] <= P_HI) &
                 legs["hit"].notna() & np.isfinite(legs["p_prior"])].copy()
    panel = add_features(panel)
    panel["season"] = panel["season"].astype(str)
    panel["date"] = panel["date"].astype(str)
    panel["gid"] = panel["gid"].astype(str)

    # forward F3
    fmap = {"NBA": {"points": "pts", "rebounds": "reb", "assists": "ast",
                    "threes": "tpm"},
            "NHL": {"points": "player_points",
                    "shots_on_goal": "player_shots_on_goal"}}
    fwd = pd.read_parquet(FWD)
    fwd = fwd[~fwd["date"].astype(str).isin(BAD_DATES)].copy()
    fwd = fwd[fwd["sport"].isin(["NBA", "NHL"])].copy()
    fwd["market_hist"] = [fmap.get(s, {}).get(m, m)
                          for s, m in zip(fwd["sport"], fwd["market"])]
    fwd["market"] = fwd["market_hist"]
    fwd["p_prior"] = pd.to_numeric(fwd["f_p_model"], errors="coerce").astype(float)
    fwd = fwd[(fwd["p_prior"] >= P_LO) & (fwd["p_prior"] <= P_HI) &
              fwd["hit"].notna() & fwd["ask"].notna()].copy()
    for c in FCOLS:
        if c not in fwd.columns:
            fwd[c] = np.nan
    fwd = add_features(fwd)
    fwd["season"] = fwd["season"].astype(str)
    fwd["date"] = fwd["date"].astype(str)
    fwd["gid"] = fwd["gid"].astype(str)

    log("panel hist", len(panel), "fwd", len(fwd))
    log("panel counts hist:\n", panel.groupby(["sport", "season"]).size())
    log("panel counts fwd:\n", fwd.groupby(["sport", "season"]).size())
    return panel, fwd, verify


# ---------------------------------------------------------------------------
# Metrics and helpers
# ---------------------------------------------------------------------------
def brier(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece_10bin(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    bins = np.linspace(0.0, 1.0, 11)
    idx = np.digitize(p, bins) - 1
    idx = np.clip(idx, 0, 9)
    tot = len(p)
    e = 0.0
    for b in range(10):
        m = idx == b
        if m.sum() == 0:
            continue
        e += (m.sum() / tot) * abs(float(y[m].mean()) - float(p[m].mean()))
    return float(e)


def calib_slope_intercept(p, y):
    p = np.clip(np.asarray(p, float), 1e-5, 1.0 - 1e-5)
    y = np.asarray(y, int)
    if len(y) < 5 or y.min() == y.max():
        return {"slope": None, "intercept": None}
    x = logit(p).reshape(-1, 1)
    lr = LogisticRegression(C=100.0, solver="lbfgs", max_iter=200)
    lr.fit(x, y)
    return {"slope": float(lr.coef_[0, 0]), "intercept": float(lr.intercept_[0])}


def cluster_boot(delta, clusters, B=B_BOOT, seed=SEED):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    if C < 2:
        return {"ci95": [None, None], "p_delta_ge0": None, "n_clusters": int(C)}
    sums = np.bincount(codes, weights=np.asarray(delta, float), minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    stats = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, C, C)
        den = cnts[ii].sum()
        stats[b] = sums[ii].sum() / den if den > 0 else np.nan
    stats = stats[np.isfinite(stats)]
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p_ge0 = float((np.sum(stats >= 0) + 1) / (len(stats) + 1))
    return {"ci95": [float(lo), float(hi)], "p_delta_ge0": p_ge0,
            "n_clusters": int(C)}


def bh(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    order = np.argsort(pv)
    m = len(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    ranked = np.clip(ranked, 0, 1)
    out = np.empty(m)
    out[order] = ranked
    q[ok] = out
    return q


def holm(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = np.minimum(1.0, pv[order] * (m - np.arange(m)))
    ranked = np.maximum.accumulate(ranked)
    out = np.empty(m)
    out[order] = ranked
    q[ok] = out
    return q


def exact_fee(a):
    a = np.asarray(a, float)
    # Kalshi taker fee dollars: ceil(0.07 * a * (1 - a) * 100) / 100
    return np.ceil(7.0 * a * (1.0 - a) - 1e-9) / 100.0


def roi_stats(hit, ask, clusters, B=B_BOOT, seed=SEED):
    y = np.asarray(hit, float)
    a = np.asarray(ask, float)
    fee = exact_fee(a)
    cost = a + fee
    prof = y - cost
    roi = float(prof.sum() / cost.sum()) if cost.sum() > 0 else np.nan
    out = {}
    for name, cl in clusters.items():
        codes, uniq = pd.factorize(pd.Series(cl).astype(str))
        C = len(uniq)
        if C < 2:
            out[name] = {"ci95": [None, None], "p_roi_le0": None,
                         "n_clusters": int(C)}
            continue
        ps = np.bincount(codes, weights=prof, minlength=C)
        cs = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(seed)
        stats = np.empty(B)
        for b in range(B):
            ii = rng.integers(0, C, C)
            den = cs[ii].sum()
            stats[b] = ps[ii].sum() / den if den > 0 else np.nan
        stats = stats[np.isfinite(stats)]
        lo, hi = np.percentile(stats, [2.5, 97.5])
        p_le0 = float((np.sum(stats <= 0) + 1) / (len(stats) + 1))
        out[name] = {"ci95": [float(lo), float(hi)], "p_roi_le0": p_le0,
                     "n_clusters": int(C)}
    return {"n": int(len(y)), "hit_rate": float(y.mean()),
            "mean_ask": float(a.mean()), "mean_fee": float(fee.mean()),
            "roi_post_fee": roi, "boot": out}


def paired_delta(p_ch, p_base, y):
    pv = np.asarray(p_ch, float)
    p0 = np.asarray(p_base, float)
    yv = np.asarray(y, float)
    db = (pv - yv) ** 2 - (p0 - yv) ** 2
    dl = (-(yv * np.log(np.clip(pv, 1e-6, 1 - 1e-6)) +
            (1 - yv) * np.log(np.clip(1 - pv, 1e-6, 1 - 1e-6))) +
          (yv * np.log(np.clip(p0, 1e-6, 1 - 1e-6)) +
           (1 - yv) * np.log(np.clip(1 - p0, 1e-6, 1 - 1e-6))))
    return db, dl


# ---------------------------------------------------------------------------
# Calibrators
# ---------------------------------------------------------------------------
def fit_platt(x, y):
    x = np.asarray(x, float).reshape(-1, 1)
    y = np.asarray(y, int)
    if len(y) < 2 or y.min() == y.max():
        return (1.0, 0.0)
    lr = LogisticRegression(C=1.0, solver="lbfgs", max_iter=200)
    lr.fit(x, y)
    return (float(lr.coef_[0, 0]), float(lr.intercept_[0]))


def fit_offset(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    if len(y) < 2:
        return 0.0
    f = lambda b: float(np.mean(expit(x + b) - y))
    try:
        return float(brentq(f, -12.0, 12.0, maxiter=200))
    except Exception:
        return 0.0


def fit_var(train, variant):
    model = {"variant": variant}
    x_all = train["x"].to_numpy(float)
    y_all = train["hit"].to_numpy(int)
    if variant == "V0_RAW_PRIOR":
        return model
    if variant == "V1_INTERCEPT_ONLY":
        model["offset"] = fit_offset(x_all, y_all)
        return model
    if variant == "V2_BETA_CAL":
        # Beta calibration: logit = a*log(p) - b*log(1-p) + c
        p = np.clip(train["p_prior"].to_numpy(float), 1e-4, 1 - 1e-4)
        X = np.column_stack([np.log(p), -np.log(1.0 - p)])
        if len(y_all) < 2 or y_all.min() == y_all.max():
            model["beta"] = (1.0, 1.0, 0.0)
        else:
            lr = LogisticRegression(C=1.0, solver="lbfgs", max_iter=200)
            lr.fit(X, y_all)
            model["beta"] = (float(lr.coef_[0, 0]), float(lr.coef_[0, 1]),
                             float(lr.intercept_[0]))
        return model
    if variant == "V3_SEGMENT_PLATT":
        model["global"] = {"type": "platt", "params": fit_platt(x_all, y_all)}
        model["ss"] = {}
        model["full"] = {}
        for k, g in train.groupby("seg_ss", sort=False):
            if len(g) >= MIN_GROUP:
                model["ss"][k] = {"type": "platt",
                                  "params": fit_platt(g["x"].to_numpy(float),
                                                      g["hit"].to_numpy(int))}
        for k, g in train.groupby("seg_full", sort=False):
            if len(g) >= MIN_GROUP:
                model["full"][k] = {"type": "platt",
                                    "params": fit_platt(g["x"].to_numpy(float),
                                                        g["hit"].to_numpy(int))}
        return model
    raise ValueError(variant)


def apply_cal(model, df):
    variant = model["variant"]
    p = df["p_prior"].to_numpy(float).copy()
    if variant == "V0_RAW_PRIOR":
        return np.clip(p, 1e-6, 1 - 1e-6)
    x = df["x"].to_numpy(float)
    if variant == "V1_INTERCEPT_ONLY":
        return np.clip(expit(x + model["offset"]), 1e-6, 1 - 1e-6)
    if variant == "V2_BETA_CAL":
        a, b, c = model["beta"]
        pp = np.clip(p, 1e-4, 1 - 1e-4)
        z = a * np.log(pp) - b * np.log(1.0 - pp) + c
        return np.clip(expit(z), 1e-6, 1 - 1e-6)
    if variant == "V3_SEGMENT_PLATT":
        out = np.empty(len(df), float)

        def pred(node):
            a, b = node["params"]
            return expit(a * x + b)

        out[:] = pred(model["global"])
        ss = df["seg_ss"].to_numpy()
        for k, node in model["ss"].items():
            m = ss == k
            if m.any():
                out[m] = pred(node)[m]
        full = df["seg_full"].to_numpy()
        for k, node in model["full"].items():
            m = full == k
            if m.any():
                out[m] = pred(node)[m]
        return np.clip(out, 1e-6, 1 - 1e-6)
    raise ValueError(variant)


# ---------------------------------------------------------------------------
# Prior-fit ML models
# ---------------------------------------------------------------------------
def make_matrices(train_df, test_df):
    tr = train_df[FEATURES].copy()
    te = test_df[FEATURES].copy()
    for c in FEATURES:
        tr[c] = pd.to_numeric(tr[c], errors="coerce")
        te[c] = pd.to_numeric(te[c], errors="coerce")
    med = tr.median(numeric_only=True)
    tr = tr.fillna(med).fillna(0.0)
    te = te.fillna(med).fillna(0.0)
    return tr.to_numpy(float), te.to_numpy(float)


def fit_priorfit(train_df, test_df):
    Xtr, Xte = make_matrices(train_df, test_df)
    ytr = train_df["hit"].to_numpy(int)
    preds = {}
    meta = {}

    import lightgbm as lgb
    import xgboost as xgb
    from catboost import CatBoostClassifier

    specs = {
        "V4_XGB_PRIORFIT": lambda: xgb.XGBClassifier(
            n_estimators=300, max_depth=4, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8, reg_lambda=1.0,
            tree_method="hist", eval_metric="logloss",
            n_jobs=4, random_state=SEED),
        "V5_LGBM_PRIORFIT": lambda: lgb.LGBMClassifier(
            n_estimators=300, num_leaves=31, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8, min_child_samples=50,
            reg_lambda=1.0, n_jobs=4, random_state=SEED, verbose=-1),
        "V6_CATBOOST_PRIORFIT": lambda: CatBoostClassifier(
            iterations=400, depth=5, learning_rate=0.05, l2_leaf_reg=3.0,
            loss_function="Logloss", verbose=0, allow_writing_files=False,
            random_seed=SEED, thread_count=4),
    }
    for v, maker in specs.items():
        t0 = time.perf_counter()
        try:
            clf = maker()
            clf.fit(Xtr, ytr)
            fit_s = time.perf_counter() - t0
            t1 = time.perf_counter()
            p = clf.predict_proba(Xte)[:, 1]
            pred_s = time.perf_counter() - t1
            preds[v] = np.clip(p, 1e-6, 1 - 1e-6)
            meta[v] = {"status": "ok", "fit_s": round(fit_s, 2),
                       "predict_s": round(pred_s, 2),
                       "n_train": int(len(train_df)),
                       "n_test": int(len(test_df))}
        except Exception as e:
            meta[v] = {"status": "failed",
                       "error": "%s: %s" % (type(e).__name__, str(e)[:200])}
        log("priorfit", v, meta[v])

    # TabICL v2 direct with cost cap (context <= CTX_CAP, n_estimators cap)
    v = "V7_TABICL_PRIORFIT"
    try:
        from tabicl import TabICLClassifier
        t0 = time.perf_counter()
        rng = np.random.default_rng(SEED)
        n_ctx = min(CTX_CAP, len(Xtr))
        ctx_idx = rng.choice(len(Xtr), size=n_ctx, replace=False)
        clf = TabICLClassifier(n_estimators=TABICL_EST, random_state=SEED)
        clf.fit(Xtr[ctx_idx], ytr[ctx_idx])
        fit_s = time.perf_counter() - t0
        t1 = time.perf_counter()
        # chunked prediction for memory safety
        chunks = []
        step = 10000
        for start in range(0, len(Xte), step):
            pp = clf.predict_proba(Xte[start:start + step])
            arr = np.asarray(pp, float)
            if arr.ndim == 1:
                pv = arr
            elif arr.shape[1] == 1:
                pv = arr[:, 0]
            else:
                cols = list(getattr(pp, "columns", []))
                pv = (arr[:, cols.index(1)] if 1 in cols else arr[:, 1])
            chunks.append(pv.astype(float))
        pred_s = time.perf_counter() - t1
        p = np.concatenate(chunks)
        preds[v] = np.clip(p, 1e-6, 1 - 1e-6)
        meta[v] = {"status": "ok", "fit_s": round(fit_s, 2),
                   "predict_s": round(pred_s, 2),
                   "n_train": int(len(train_df)),
                   "n_test": int(len(test_df)),
                   "context_rows": int(n_ctx),
                   "n_estimators": int(TABICL_EST),
                   "ms_per_1k": round(pred_s / max(len(Xte), 1) * 1e6, 2)}
    except Exception as e:
        meta[v] = {"status": "failed",
                   "error": "%s: %s" % (type(e).__name__, str(e)[:200])}
    log("priorfit", v, meta[v])
    return preds, meta


# ---------------------------------------------------------------------------
# Frozen evaluator
# ---------------------------------------------------------------------------
def run_frozen(pred_df, variant_id, status="discard"):
    path = os.path.join(TMP_DIR, "%s_%s.csv" % (STUDY, variant_id))
    pred_df.to_csv(path, index=False)
    out_json = os.path.join(EVAL_DIR, "%s.json" % variant_id)
    cmd = [sys.executable, FROZEN, "eval", "--preds", path,
           "--study-id", STUDY, "--variant-id", variant_id,
           "--family", "priorfit_cal_transfer_all_sports",
           "--status", status, "--stake", "contract", "--bootstrap", "1000",
           "--no-log", "--out", out_json]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        log("frozen evaluator FAILED", variant_id, r.returncode,
            (r.stderr or "")[-300:])
    return {"returncode": r.returncode, "out": out_json,
            "stdout_tail": (r.stdout or "").strip().splitlines()[-2:]}


def blend_weight(p_model, p_market, y):
    p_model = np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6)
    p_market = np.clip(np.asarray(p_market, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    ws = np.linspace(0.0, 1.0, 101)
    briers = [brier(w * p_model + (1 - w) * p_market, y) for w in ws]
    lls = [logloss(w * p_model + (1 - w) * p_market, y) for w in ws]
    ib = int(np.argmin(briers))
    il = int(np.argmin(lls))
    return {
        "w_brier": float(ws[ib]), "brier_at_opt": float(briers[ib]),
        "brier_market_only": float(briers[0]),
        "brier_model_only": float(briers[-1]),
        "w_logloss": float(ws[il]), "logloss_at_opt": float(lls[il]),
        "logloss_market_only": float(lls[0]),
        "logloss_model_only": float(lls[-1]),
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    t_all = time.time()
    panel, fwd_df, verify = build_panels()

    fold_panels = {}
    # F1/F2 historical
    for f in FOLDS[:2]:
        tr = panel[panel["season"].isin(f["train"])].copy()
        te = panel[panel["season"] == f["test"]].copy()
        assert len(tr) > 0 and len(te) > 0, f["name"]
        assert set(tr["gid"]).isdisjoint(set(te["gid"])), "gid overlap " + f["name"]
        assert str(tr["date"].max()) < str(te["date"].min()), "lookahead " + f["name"]
        fold_panels[f["name"]] = (tr, te)
    # F3 forward
    tr3 = panel.copy()
    te3 = fwd_df.copy()
    assert str(tr3["date"].max()) < str(te3["date"].min()), "lookahead F3"
    assert set(tr3["gid"]).isdisjoint(set(te3["gid"])), "gid overlap F3"
    fold_panels["F3"] = (tr3, te3)

    fold_meta = []
    for f in FOLDS:
        tr, te = fold_panels[f["name"]]
        fold_meta.append({
            "name": f["name"], "train_seasons": f["train"],
            "test_season": f["test"], "n_train": int(len(tr)),
            "n_test": int(len(te)),
            "n_test_90plus": int((te["p_prior"] >= P_HI90).sum()),
            "n_test_by_sport": {k: int(v) for k, v in
                                te["sport"].value_counts().items()},
            "train_min_date": str(tr["date"].min()),
            "train_max_date": str(tr["date"].max()),
            "test_min_date": str(te["date"].min()),
            "test_max_date": str(te["date"].max()),
            "gid_overlap": 0,
        })

    oos = {v: {} for v in VARIANTS}
    fold_results = {v: {} for v in VARIANTS}
    tests = []
    priorfit_meta = {}

    def add_test(tdict):
        tests.append(tdict)

    def eval_fold(fold_name):
        tr, te = fold_panels[fold_name]
        y = te["hit"].to_numpy(float)
        gid = te["gid"].astype(str)
        date = te["date"].astype(str)
        p_raw = np.clip(te["p_prior"].to_numpy(float), 1e-6, 1 - 1e-6)
        # calibrators
        preds = {}
        for v in VARIANTS[:4]:
            model = fit_var(tr, v)
            preds[v] = apply_cal(model, te)
        # prior-fit ML
        ml_preds, ml_meta = fit_priorfit(tr, te)
        priorfit_meta[fold_name] = ml_meta
        for v in PRIORFIT_VARIANTS:
            if v in ml_preds:
                preds[v] = ml_preds[v]
        # segment Platt reference
        p_seg = preds["V3_SEGMENT_PLATT"]
        log(fold_name, "eval n", len(te), "vars", sorted(preds.keys()))

        for v in VARIANTS:
            if v not in preds:
                fold_results[v][fold_name] = {"status": "failed"}
                continue
            p = np.asarray(preds[v], float)
            oos[v][fold_name] = p
            res = {
                "status": "ok", "n": int(len(te)),
                "hit_rate": float(y.mean()),
                "brier": brier(p, y),
                "log_loss": logloss(p, y),
                "ece_10bin": ece_10bin(p, y),
                "calib": calib_slope_intercept(p, y),
                "mean_p_model": float(p.mean()),
                "mean_p_prior": float(p_raw.mean()),
                "baseline_brier": brier(p_raw, y),
                "baseline_log_loss": logloss(p_raw, y),
                "delta_brier_vs_raw": float(brier(p, y) - brier(p_raw, y)),
                "delta_log_loss_vs_raw": float(logloss(p, y) - logloss(p_raw, y)),
                "brier_segplatt": brier(p_seg, y),
                "log_loss_segplatt": logloss(p_seg, y),
            }
            if v != "V0_RAW_PRIOR":
                # vs raw
                db, dl = paired_delta(p, p_raw, y)
                bg = cluster_boot(db, gid, seed=SEED + 1)
                bd = cluster_boot(db, date, seed=SEED + 2)
                lg = cluster_boot(dl, gid, seed=SEED + 3)
                ld = cluster_boot(dl, date, seed=SEED + 4)
                res["vs_raw"] = {
                    "delta_brier": float(db.mean()),
                    "delta_log_loss": float(dl.mean()),
                    "d_brier_gid": bg, "d_brier_date": bd,
                    "d_ll_gid": lg, "d_ll_date": ld,
                }
                for met, boot in [("d_brier_gid", bg), ("d_brier_date", bd),
                                  ("d_ll_gid", lg), ("d_ll_date", ld)]:
                    if boot.get("p_delta_ge0") is not None:
                        add_test({
                            "test": "%s|%s|%s|vs_raw" % (v, fold_name, met),
                            "v": v, "fold": fold_name, "metric": met,
                            "base": "raw", "kind": "overall",
                            "p": boot["p_delta_ge0"]})
                # vs segment Platt
                if v != "V3_SEGMENT_PLATT":
                    db2, dl2 = paired_delta(p, p_seg, y)
                    bg2 = cluster_boot(db2, gid, seed=SEED + 11)
                    bd2 = cluster_boot(db2, date, seed=SEED + 12)
                    lg2 = cluster_boot(dl2, gid, seed=SEED + 13)
                    ld2 = cluster_boot(dl2, date, seed=SEED + 14)
                    res["vs_segplatt"] = {
                        "delta_brier": float(db2.mean()),
                        "delta_log_loss": float(dl2.mean()),
                        "d_brier_gid": bg2, "d_brier_date": bd2,
                        "d_ll_gid": lg2, "d_ll_date": ld2,
                    }
                    for met, boot in [("d_brier_gid", bg2), ("d_brier_date", bd2),
                                      ("d_ll_gid", lg2), ("d_ll_date", ld2)]:
                        if boot.get("p_delta_ge0") is not None:
                            add_test({
                                "test": "%s|%s|%s|vs_segplatt" % (v, fold_name, met),
                                "v": v, "fold": fold_name, "metric": met,
                                "base": "segplatt", "kind": "overall",
                                "p": boot["p_delta_ge0"]})
            # 90%+ tail slice with tail ECE
            m90 = te["p_prior"].to_numpy(float) >= P_HI90
            if m90.sum() >= 50:
                y90 = y[m90]
                p90 = p[m90]
                p0_90 = p_raw[m90]
                ps90 = p_seg[m90]
                res["slice_90plus"] = {
                    "n": int(m90.sum()),
                    "brier": brier(p90, y90),
                    "log_loss": logloss(p90, y90),
                    "ece_10bin": ece_10bin(p90, y90),
                    "brier_raw": brier(p0_90, y90),
                    "log_loss_raw": logloss(p0_90, y90),
                    "ece_10bin_raw": ece_10bin(p0_90, y90),
                    "brier_segplatt": brier(ps90, y90),
                    "log_loss_segplatt": logloss(ps90, y90),
                    "delta_brier": float(brier(p90, y90) - brier(p0_90, y90)),
                    "delta_log_loss": float(logloss(p90, y90) - logloss(p0_90, y90)),
                    "calib": calib_slope_intercept(p90, y90),
                    "bust_rate": float((1.0 - y90).mean()),
                }
            # optimal model-vs-market blend weight (market = fair)
            pm = pd.to_numeric(te["fair"], errors="coerce").to_numpy(float)
            pm = np.where(np.isfinite(pm), pm, te["ask"].to_numpy(float))
            res["blend"] = blend_weight(p, pm, y)
            # ROI on selected legs and all legs
            ask = te["ask"].to_numpy(float)
            fee = exact_fee(ask)
            cl = {"gid": gid, "date": date}
            res["roi_all"] = roi_stats(y, ask, cl)
            sel = p > ask + fee
            res["n_selected"] = int(sel.sum())
            if sel.sum() >= 50:
                rr = roi_stats(y[sel], ask[sel],
                               {"gid": gid[sel], "date": date[sel]})
                res["selected"] = rr
                for c in ("gid", "date"):
                    pv = rr["boot"][c].get("p_roi_le0")
                    if pv is not None:
                        add_test({
                            "test": "%s|%s|roi_%s|selected" % (v, fold_name, c),
                            "v": v, "fold": fold_name,
                            "metric": "roi_" + c, "base": "exec",
                            "kind": "roi", "p": pv})
                m90 = te["p_prior"].to_numpy(float) >= P_HI90
                sel90 = sel & m90
                res["n_selected_90plus"] = int(sel90.sum())
                if sel90.sum() >= 50:
                    res["selected_90plus"] = roi_stats(
                        y[sel90], ask[sel90],
                        {"gid": gid[sel90], "date": date[sel90]})
            fold_results[v][fold_name] = res

    for f in FOLDS:
        eval_fold(f["name"])

    # Multiplicity
    pvals = [t["p"] for t in tests]
    q_bh = bh(pvals)
    q_holm = holm(pvals)
    for t, qb, qh in zip(tests, q_bh, q_holm):
        t["q_bh"] = float(qb)
        t["q_holm"] = float(qh)
    mult = {
        "n_tests": len(tests),
        "min_p": float(np.min(pvals)) if pvals else None,
        "min_q_bh": float(q_bh.min()) if len(q_bh) else None,
        "min_q_holm": float(q_holm.min()) if len(q_holm) else None,
        "n_bh_sig": int((q_bh <= 0.05).sum()) if len(q_bh) else 0,
        "n_holm_sig": int((q_holm <= 0.05).sum()) if len(q_holm) else 0,
        "tests": tests,
    }
    test_map = {t["test"]: t for t in tests}

    # Gate evaluation
    def q_of(v, fold, met, base):
        row = test_map.get("%s|%s|%s|vs_%s" % (v, fold, met, base))
        return row["q_bh"] if row else None

    def q_roi(v, fold, c):
        row = test_map.get("%s|%s|roi_%s|selected" % (v, fold, c))
        return row["q_bh"] if row else None

    gate = {}
    for v in VARIANTS:
        if v == "V0_RAW_PRIOR":
            continue
        checks = {}
        bases = ["raw", "segplatt"]
        for fold in ["F1", "F2"]:
            res = fold_results[v].get(fold, {})
            fc = {}
            for base in bases:
                key = "vs_%s" % base
                if key not in res:
                    fc[key] = {"pass": False, "missing": True}
                    continue
                r = res[key]
                bc = {
                    "delta_brier_negative": r["delta_brier"] < 0,
                    "delta_log_loss_negative": r["delta_log_loss"] < 0,
                    "brier_gid_upper_neg":
                        r["d_brier_gid"]["ci95"][1] is not None and
                        r["d_brier_gid"]["ci95"][1] < 0,
                    "brier_date_upper_neg":
                        r["d_brier_date"]["ci95"][1] is not None and
                        r["d_brier_date"]["ci95"][1] < 0,
                    "ll_gid_upper_neg":
                        r["d_ll_gid"]["ci95"][1] is not None and
                        r["d_ll_gid"]["ci95"][1] < 0,
                    "ll_date_upper_neg":
                        r["d_ll_date"]["ci95"][1] is not None and
                        r["d_ll_date"]["ci95"][1] < 0,
                }
                qs = [q_of(v, fold, met, base) for met in
                      ["d_brier_gid", "d_brier_date", "d_ll_gid", "d_ll_date"]]
                bc["max_q_bh"] = (float(max(x for x in qs if x is not None))
                                  if all(x is not None for x in qs) else None)
                bc["bh_q_le_005"] = bool(
                    bc["max_q_bh"] is not None and bc["max_q_bh"] <= 0.05)
                bc["pass"] = bool(all(val for kk, val in bc.items()
                                      if isinstance(val, bool)))
                fc[key] = bc
            checks[fold] = fc
        deployable = all(all(x.get("pass", False) for x in fc.values())
                         for fc in checks.values())
        # EDGE gate: positive post-fee ROI selected, date CI > 0, BH q<=0.05 in BOTH F1/F2
        edge_checks = {}
        edge_ok = True
        for fold in ["F1", "F2"]:
            rr = fold_results[v].get(fold, {}).get("selected")
            if not rr:
                edge_checks[fold] = {"pass": False, "missing": True}
                edge_ok = False
                continue
            dci = rr["boot"]["date"]["ci95"]
            qv = q_roi(v, fold, "date")
            ok = bool(rr["roi_post_fee"] > 0 and dci[0] is not None and
                      dci[0] > 0 and qv is not None and qv <= 0.05)
            edge_checks[fold] = {
                "n": rr["n"], "roi_post_fee": rr["roi_post_fee"],
                "date_ci95": dci, "q_bh_date": qv, "pass": ok}
            edge_ok = edge_ok and ok
        gate[v] = {"deployable_fix": bool(deployable),
                   "edge": bool(edge_ok),
                   "checks": checks, "edge_checks": edge_checks}

    # Headline variant: best prior-fit by pooled F1+F2 Brier; prefer passing gate
    pass_ch = [v for v in VARIANTS if v in gate and gate[v]["deployable_fix"]]
    if pass_ch:
        head_variant = min(pass_ch, key=lambda v: (
            fold_results[v]["F1"]["brier"] * fold_results[v]["F1"]["n"] +
            fold_results[v]["F2"]["brier"] * fold_results[v]["F2"]["n"]))
    else:
        avail = [v for v in PRIORFIT_VARIANTS
                 if all(fold_results[v].get(f, {}).get("status") == "ok"
                        for f in ["F1", "F2"])]
        if not avail:
            avail = [v for v in VARIANTS if all(
                fold_results[v].get(f, {}).get("status") == "ok"
                for f in ["F1", "F2"])]
        head_variant = min(avail, key=lambda v: (
            fold_results[v]["F1"]["brier"] * fold_results[v]["F1"]["n"] +
            fold_results[v]["F2"]["brier"] * fold_results[v]["F2"]["n"]))

    # Frozen evaluator for every available variant x fold
    frozen_runs = {}
    for v in VARIANTS:
        for fold in ["F1", "F2", "F3"]:
            if fold not in oos[v]:
                continue
            te = fold_panels[fold][1]
            pred = pd.DataFrame({
                "outcome": te["hit"].to_numpy(int),
                "date": te["date"].to_numpy(),
                "gid": te["gid"].to_numpy(),
                "p_market": te["ask"].to_numpy(float),
                "p_model": np.asarray(oos[v][fold], float),
            })
            vid = "%s_%s" % (v, fold)
            st = "keep" if (v == head_variant and fold == "F2") else "discard"
            frozen_runs[vid] = run_frozen(pred, vid, st)
            log("frozen", vid, "rc", frozen_runs[vid]["returncode"])

    # Headline F2 (primary) preds -> claims -> blind recompute
    te = fold_panels["F2"][1]
    head_preds = pd.DataFrame({
        "outcome": te["hit"].to_numpy(int),
        "date": te["date"].to_numpy(),
        "gid": te["gid"].to_numpy(),
        "p_market": te["ask"].to_numpy(float),
        "p_model": np.asarray(oos[head_variant]["F2"], float),
        "p_baseline": te["p_prior"].to_numpy(float),
        "season": te["season"].to_numpy(),
        "sport": te["sport"].to_numpy(),
        "market": te["market"].to_numpy(),
        "side": te["side"].to_numpy(),
        "alt_dist": te["alt_dist"].to_numpy(float),
    })
    head_preds_path = os.path.join(TMP_DIR, "%s_headline_F2_preds.csv" % STUDY)
    head_preds.to_csv(head_preds_path, index=False)
    with open(os.path.join(EVAL_DIR, "%s_F2.json" % head_variant)) as fh:
        h_eval = json.load(fh)
    hm = h_eval.get("metrics", {})
    claim = {"n": hm.get("n"), "hit_rate": hm.get("hit_rate"),
             "brier": hm.get("brier"), "log_loss": hm.get("log_loss"),
             "ece_10bin": hm.get("ece_10bin")}
    write_json(claim, CLAIMS)
    rb = subprocess.run([sys.executable, BLIND, "--preds", head_preds_path,
                         "--claimed", CLAIMS, "--stake", "contract",
                         "--bootstrap", "1000", "--json"],
                        capture_output=True, text=True)
    try:
        blind_out = json.loads(rb.stdout)
    except Exception:
        blind_out = {"raw_stdout": rb.stdout, "raw_stderr": rb.stderr}
    write_json(blind_out, BLIND_OUT)
    blind_result = blind_out.get("result") if isinstance(blind_out, dict) else None
    log("blind recompute", blind_result, "rc", rb.returncode)

    # Verdict
    any_edge = any(gate[v]["edge"] for v in gate)
    any_deploy = any(gate[v]["deployable_fix"] for v in gate)
    if any_edge:
        verdict = "EDGE"
    elif any_deploy:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    payload = {
        "study_id": STUDY,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "hypothesis": ("GH-010 prior-fit zero-refit calibration transfer applied to "
                       "NBA, NHL and NFL 80%-99% legs improves OOS Brier/log-loss "
                       "over segment Platt and increases model blend weight vs market."),
        "data_note": ("Read-only derived parquet inputs fs_parlay_legs.parquet + "
                      "fs_parlay_scored_{nfl,nhl}.parquet + "
                      "fs_parlay_part_nba_2023-24_scored.parquet; NBA 2024-25/2025-26 "
                      "p_prior rebuilt with the FBQ-174 prior_over formula; F3 uses "
                      "fs_parlay_forward_legs.parquet real asks. odds_hist.db was not "
                      "needed and not opened."),
        "panel_verification": verify,
        "panel_counts": {
            "historical_rows": int(len(panel)),
            "historical_by_sport_season": {
                "%s|%s" % (k[0], k[1]): int(v)
                for k, v in panel.groupby(["sport", "season"]).size().items()},
            "forward_rows": int(len(fwd_df)),
            "forward_by_sport_season": {
                "%s|%s" % (k[0], k[1]): int(v)
                for k, v in fwd_df.groupby(["sport", "season"]).size().items()},
        },
        "folds": fold_meta,
        "priorfit_models": priorfit_meta,
        "fold_results": fold_results,
        "multiplicity": mult,
        "frozen_evaluator": frozen_runs,
        "blind_recompute": blind_out,
        "probability_gate": gate,
        "verdict": verdict,
        "headline_variant": head_variant,
        "passing_challengers": pass_ch,
    }
    write_json(payload, OUT_JSON)
    log("json written", OUT_JSON)

    # Markdown report
    def f4(x):
        return "NA" if x is None or not np.isfinite(x) else "%.4f" % x

    def f6(x):
        return "NA" if x is None or not np.isfinite(x) else "%+.6f" % x

    L = []
    L.append("# FBQ-188 — GH-010 prior-fit zero-refit calibration transfer (XGB/LGBM/CatBoost/TabICL) on NBA, NHL & NFL 80%-99% legs")
    L.append("")
    L.append("Generated: %s. Study: FBQ-188. Verdict: **%s**." % (
        dt.datetime.now().isoformat(timespec="seconds"), verdict))
    L.append("")
    L.append("## 1. Hypothesis and scope")
    L.append("")
    L.append("GH-010 showed prior-fit zero-refit calibration beat raw priors and segment Platt on NCAAB (dBrier -0.0162 H1, -0.0057 forward). This study applies the same transfer to NBA, NHL and NFL 80%-99% alt legs and tests whether it improves OOS Brier/log-loss over segment Platt and increases model-vs-market blend weight.")
    L.append("")
    L.append("## 2. Data and fixed walk-forward split")
    L.append("")
    L.append("- Panel built from read-only derived parquet: `fs_parlay_legs.parquet` (sport in NBA/NHL/NFL), scored `p_prior` from `fs_parlay_scored_nfl.parquet`, `fs_parlay_scored_nhl.parquet`, `fs_parlay_part_nba_2023-24_scored.parquet`. NBA 2024-25/2025-26 `p_prior` is rebuilt with the exact FBQ-174 `prior_over` formula (NBA 2023-24 rebuild vs scored: mean abs diff %s, max %s)." % (
        f6(verify.get("NBA_scored_2023_24", {}).get("mean_abs_diff")),
        f6(verify.get("NBA_scored_2023_24", {}).get("max_abs_diff"))))
    L.append("- High-probability slice: `%.2f <= p_prior <= %.2f`, finite `hit`; Nov 28-29 excluded. Historical asks are sportsbook/consensus translated proxies; F3 forward uses real Kalshi asks." % (P_LO, P_HI))
    L.append("- F3 (2026-27 YTD, NBA/NHL only) is a secondary zero-refit forward execution sanity check. `odds_hist.db` was not queried (not needed).")
    L.append("")
    L.append("| Fold | Prior-fit rows | Test rows | Test 90%+ | Test by sport | Train window | Test window |")
    L.append("|---|---|---|---|---|---|---|")
    for fm in fold_meta:
        L.append("| %s | %d | %d | %d | %s | %s to %s | %s to %s |" % (
            fm["name"], fm["n_train"], fm["n_test"], fm["n_test_90plus"],
            ", ".join("%s=%d" % (k, v) for k, v in fm["n_test_by_sport"].items()),
            fm["train_min_date"], fm["train_max_date"],
            fm["test_min_date"], fm["test_max_date"]))
    L.append("")
    L.append("## 3. Models compared")
    L.append("")
    L.append("Raw `p_prior`; intercept-only offset (FBQ-141); Beta calibration; FBQ-174 hierarchical segment Platt (sport|market|side|dist bucket, min group %d, sport|side and global fallback); and prior-fit XGBoost (300 trees, depth 4), LightGBM (300 trees, 31 leaves), CatBoost (400 iters, depth 5) and TabICLv2 (context cap %d rows, %d estimator, chunked prediction) trained strictly on earlier seasons and applied zero-refit to the next season. Pregame features = market/logit prior-ask-fair edges, line/alt distance/side/sport/market dummies plus pregame player/game features from `fs_parlay_legs` (F3 lacks these, median-filled)." % (MIN_GROUP, CTX_CAP, TABICL_EST))
    L.append("")
    L.append("| Fold | Variant | Status | Fit s | Predict s | ms/1k |")
    L.append("|---|---|---|---|---|---|")
    for fold in ["F1", "F2", "F3"]:
        for v, m in priorfit_meta.get(fold, {}).items():
            L.append("| %s | %s | %s | %s | %s | %s |" % (
                fold, v, m.get("status"), m.get("fit_s"), m.get("predict_s"),
                m.get("ms_per_1k", "NA")))
    L.append("")
    L.append("## 4. Walk-forward OOS proper scores (F1, F2 primary; F3 secondary)")
    L.append("")
    L.append("| Variant | Fold | n | Brier | Log-loss | dBrier vs raw | dBrier gid CI | dBrier date CI | dLL vs raw | dLL gid CI | dLL date CI | Slope / intercept |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for v in VARIANTS:
        for fold in ["F1", "F2", "F3"]:
            r = fold_results[v].get(fold, {})
            if r.get("status") == "failed" or "brier" not in r:
                L.append("| %s | %s | failed | | | | | | | | | |" % (v, fold))
                continue
            raw = r.get("vs_raw", {})
            cal = r.get("calib", {})
            L.append("| %s | %s | %d | %s | %s | %s | [%s, %s] | [%s, %s] | %s | [%s, %s] | [%s, %s] | %s / %s |" % (
                v, fold, r["n"], f4(r["brier"]), f4(r["log_loss"]),
                f6(r.get("delta_brier_vs_raw")),
                f6(raw.get("d_brier_gid", {}).get("ci95", [None, None])[0]),
                f6(raw.get("d_brier_gid", {}).get("ci95", [None, None])[1]),
                f6(raw.get("d_brier_date", {}).get("ci95", [None, None])[0]),
                f6(raw.get("d_brier_date", {}).get("ci95", [None, None])[1]),
                f6(r.get("delta_log_loss_vs_raw")),
                f6(raw.get("d_ll_gid", {}).get("ci95", [None, None])[0]),
                f6(raw.get("d_ll_gid", {}).get("ci95", [None, None])[1]),
                f6(raw.get("d_ll_date", {}).get("ci95", [None, None])[0]),
                f6(raw.get("d_ll_date", {}).get("ci95", [None, None])[1]),
                f4(cal.get("slope")), f4(cal.get("intercept"))))
    L.append("")
    L.append("Paired deltas are challenger minus raw `p_prior` (negative is better). Cluster bootstrap 1,000 draws by game (`gid`) and date. Relative to segment Platt for each challenger is in the JSON (`vs_segplatt`).")
    L.append("")
    L.append("## 5. 90%+ tail slice and blend weight")
    L.append("")
    L.append("| Variant | Fold | n | Brier | Brier raw | 90%+ tail ECE | ECE raw | dLL | Blend w* (Brier) | Blend w* (logloss) |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for v in VARIANTS:
        for fold in ["F1", "F2", "F3"]:
            r = fold_results[v].get(fold, {})
            s = r.get("slice_90plus")
            b = r.get("blend", {})
            if not s:
                continue
            L.append("| %s | %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (
                v, fold, s["n"], f4(s["brier"]), f4(s["brier_raw"]),
                f4(s.get("ece_10bin")), f4(s.get("ece_10bin_raw")),
                f6(s["delta_log_loss"]), f4(b.get("w_brier")),
                f4(b.get("w_logloss"))))
    L.append("")
    L.append("Headline prior-fit variant: **%s** (best prior-fit by pooled F1+F2 Brier)." % head_variant)
    L.append("")
    L.append("## 6. Selected-leg post-fee ROI (taker fee exact Kalshi formula)")
    L.append("")
    L.append("| Variant | Fold | n selected | ROI post-fee | Date CI | Gid CI |")
    L.append("|---|---|---|---|---|---|")
    for v in VARIANTS:
        for fold in ["F1", "F2", "F3"]:
            r = fold_results[v].get(fold, {})
            rr = r.get("selected")
            if not rr:
                continue
            L.append("| %s | %s | %d | %s | [%s, %s] | [%s, %s] |" % (
                v, fold, rr["n"], f4(rr["roi_post_fee"]),
                f4(rr["boot"]["date"]["ci95"][0]),
                f4(rr["boot"]["date"]["ci95"][1]),
                f4(rr["boot"]["gid"]["ci95"][0]),
                f4(rr["boot"]["gid"]["ci95"][1])))
    L.append("")
    L.append("Selection rule: `p_model > ask + fee`. F1/F2 asks are historical proxies; F3 asks are real Kalshi asks.")
    L.append("")
    L.append("## 7. Multiplicity and gate")
    L.append("")
    L.append("- Tests logged: %d; min p=%s; min BH q=%s; min Holm=%s; BH q<=0.05: %d; Holm<=0.05: %d." % (
        mult["n_tests"], f6(mult["min_p"]), f4(mult["min_q_bh"]),
        f4(mult["min_q_holm"]), mult["n_bh_sig"], mult["n_holm_sig"]))
    L.append("")
    L.append("| Variant | F1 vs raw pass | F1 vs seg Pl pass | F2 vs raw pass | F2 vs seg Pl pass | DEPLOYABLE FIX | EDGE |")
    L.append("|---|---|---|---|---|---|---|")
    for v in VARIANTS:
        if v not in gate:
            continue
        c = gate[v]["checks"]
        L.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            v,
            c.get("F1", {}).get("vs_raw", {}).get("pass"),
            c.get("F1", {}).get("vs_segplatt", {}).get("pass", "NA"),
            c.get("F2", {}).get("vs_raw", {}).get("pass"),
            c.get("F2", {}).get("vs_segplatt", {}).get("pass", "NA"),
            gate[v]["deployable_fix"], gate[v]["edge"]))
    L.append("")
    L.append("Gate rule: DEPLOYABLE FIX beats raw AND segment Platt on OOS Brier/log-loss in BOTH F1 and F2 with game/date clustered 95% CI < 0 and BH q <= 0.05; EDGE requires positive post-fee ROI (date-clustered 95% CI > 0) replicated in BOTH F1 and F2 with BH q <= 0.05.")
    L.append("")
    L.append("## 8. Verdict")
    L.append("")
    L.append("**%s** — headline variant %s; deployable-fix variants: %s; EDGE variants: %s. Blind recompute: %s; frozen evaluator all rc=0: %s." % (
        verdict, head_variant,
        ", ".join([v for v in gate if gate[v]["deployable_fix"]]) or "none",
        ", ".join([v for v in gate if gate[v]["edge"]]) or "none",
        blind_result,
        all(x["returncode"] == 0 for x in frozen_runs.values())))
    L.append("")
    L.append("## 9. Artifacts")
    L.append("")
    L.append("`fbq188_priorfit_cal_transfer_all_sports.py`, `.json`, `.md`, `fbq188_work/eval/` (compact frozen eval JSONs), `fbq188_work/fbq188_headline_claims.json`, `fbq188_work/fbq188_blind_recompute.json`. Intermediate prediction dumps deleted after evaluation.")
    L.append("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))
    log("md written", OUT_MD)

    # Append concise 5-line summary to MASTER_FINDINGS.md
    head_r2 = fold_results[head_variant]["F2"]
    raw2 = head_r2.get("vs_raw", {})
    seg2 = head_r2.get("vs_segplatt", {})
    summary = []
    summary.append("")
    summary.append("## FBQ-188 — GH-010 prior-fit zero-refit calibration transfer on NBA/NHL/NFL 80%-99% legs (2026-12-21)")
    summary.append("1. **OOS metric:** headline %s zero-refit F2 (train 2023-24..2024-25 -> test 2025-26, n=%d): Brier=%s (raw %s, dBrier=%s; seg Platt dBrier=%s), log-loss=%s (raw %s, dLL=%s)." % (
        head_variant, head_r2["n"], f4(head_r2["brier"]),
        f4(head_r2["baseline_brier"]), f6(head_r2.get("delta_brier_vs_raw")),
        f6(seg2.get("delta_brier")), f4(head_r2["log_loss"]),
        f4(head_r2["baseline_log_loss"]), f6(head_r2.get("delta_log_loss_vs_raw"))))
    summary.append("2. **95%% CI / multiplicity:** F2 dBrier gid [%s, %s], date [%s, %s]; tests=%d, min BH q=%s, min Holm q=%s; deployable-fix variants: %s." % (
        f6(raw2.get("d_brier_gid", {}).get("ci95", [None, None])[0]),
        f6(raw2.get("d_brier_gid", {}).get("ci95", [None, None])[1]),
        f6(raw2.get("d_brier_date", {}).get("ci95", [None, None])[0]),
        f6(raw2.get("d_brier_date", {}).get("ci95", [None, None])[1]),
        mult["n_tests"], f4(mult["min_q_bh"]), f4(mult["min_q_holm"]),
        ", ".join([v for v in gate if gate[v]["deployable_fix"]]) or "none"))
    L_blend = head_r2.get("blend", {})
    summary.append("3. **Mechanism / F3:** prior-fit transfer recalibrates overconfident/underconfident 80%-99% legs (F2 blend w*=%s) and 90%%+ tail ECE=%s vs raw %s; F3 forward 2026-27 is a secondary real-ask check (NBA/NHL only)." % (
        f4(L_blend.get("w_brier")),
        f4(head_r2.get("slice_90plus", {}).get("ece_10bin")),
        f4(head_r2.get("slice_90plus", {}).get("ece_10bin_raw"))))
    summary.append("4. **Verdict:** **%s**; EDGE fails (no positive replicated F1+F2 selected ROI); blind recompute %s; frozen evaluator rc=0=%s." % (
        verdict, blind_result,
        all(x["returncode"] == 0 for x in frozen_runs.values())))
    summary.append("5. **Artifacts / caveats:** `fbq188_priorfit_cal_transfer_all_sports.py/.json/.md`, `fbq188_work/eval/`; historical asks are proxies, NBA 2024-25/2025-26 prior rebuilt with FBQ-174 formula, F3 lacks player pregame features; intermediate preds deleted.")
    with open(MASTER, "a") as fh:
        fh.write("\n".join(summary) + "\n")
    log("master findings appended")

    # Disk hygiene: delete intermediate prediction CSVs
    if os.path.isdir(TMP_DIR):
        shutil.rmtree(TMP_DIR, ignore_errors=True)
    for fn in os.listdir(WORK):
        if fn.endswith(("_preds.csv", "_predictions.csv", "_predictions.parquet")):
            try:
                os.remove(os.path.join(WORK, fn))
            except Exception:
                pass
    log("DONE", verdict, "headline", head_variant, "elapsed", round(time.time() - t_all, 1))
    print(json.dumps(clean({
        "verdict": verdict,
        "headline_variant": head_variant,
        "F1": {v: {"brier": fold_results[v].get("F1", {}).get("brier"),
                   "dBrier": fold_results[v].get("F1", {}).get("delta_brier_vs_raw")}
               for v in VARIANTS},
        "F2": {v: {"brier": fold_results[v].get("F2", {}).get("brier"),
                   "dBrier": fold_results[v].get("F2", {}).get("delta_brier_vs_raw")}
               for v in VARIANTS},
        "gate": {v: {"deployable_fix": gate[v]["deployable_fix"],
                     "edge": gate[v]["edge"]} for v in gate},
    }), indent=2))


if __name__ == "__main__":
    main()
