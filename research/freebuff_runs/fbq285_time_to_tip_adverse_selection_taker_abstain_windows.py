#!/usr/bin/env python3
"""FBQ-285 — Time-to-Tip Entry Windows: Where FBQ-253 Taker-vs-Abstain Selectivity
Earns Positive Real-Ask Edge.

Read-only inputs only. odds_hist.db was read strictly via URI mode=ro by the
companion builder (fbq285_build_window_panel.py) into a compact derived panel.
No raw prediction dumps are retained after evaluation.
"""
import json
import math
import os
import subprocess
import sys
import time
import warnings
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.stats import norm, poisson
from sklearn.isotonic import IsotonicRegression

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "fbq285_work")
DB = "/workspace/master-betting/data/odds_hist.db"
SEED = 20261223
B_BOOT = 1000
BAD_MD = {"11-28", "11-29"}
P_LO, P_HI = 0.45, 0.80
OUT_JSON = os.path.join(HERE, "fbq285_time_to_tip_adverse_selection_taker_abstain_windows.json")
OUT_MD = os.path.join(HERE, "fbq285_time_to_tip_adverse_selection_taker_abstain_windows.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
WINDOWS = [">12h", "4-12h", "1-4h", "<1h"]
SPORTS = ["NBA", "NHL", "NFL"]
FOLDS = [dict(name="F1", train=["2023-24"], test="2024-25"),
         dict(name="F2", train=["2023-24", "2024-25"], test="2025-26")]
MARKETS = ["pts", "reb", "ast", "tpm", "player_receptions", "player_rush_yds",
           "player_reception_yds", "player_points", "player_shots_on_goal"]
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
BASE = ["p_prior", "logit_p_prior", "fair", "logit_fair", "ask", "logit_ask",
        "edge_fair_logit", "edge_ask_logit", "line", "abs_line", "alt_dist",
        "side_yes", "sport_NBA", "sport_NHL", "sport_NFL"] + ["mkt_" + m for m in MARKETS]
FEATURES = BASE + FCOLS
T0 = time.time()


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


# ----------------------------- math / fees -----------------------------
def _ceil_cent(x):
    return np.ceil(np.asarray(x, float) * 100.0 - 1e-9) / 100.0


def taker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return _ceil_cent(0.07 * p * (1.0 - p))


def bh_q(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(n)
    q[order] = np.clip(ranked, 0.0, 1.0)
    return q


def holm_q(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    adj = np.maximum.accumulate((n - np.arange(n)) * p[order])
    q = np.empty(n)
    q[order] = np.clip(adj, 0.0, 1.0)
    return q


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-5, 1 - 1e-5)
    return np.log(p / (1.0 - p))


def tail_prob(kind, mu, line, sigma=None):
    k = np.floor(line + 1.0).astype(int)
    mu = np.clip(np.asarray(mu, float), 1e-4, None)
    if kind == "poisson":
        p = poisson.sf(k - 1, mu)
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
        return tail_prob("normal", mu, line, sigma=np.maximum(0.65 * np.maximum(mu, 1.0), 6.0))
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
    lp = logit(np.clip(df["p_prior"].to_numpy(float), 1e-4, 1 - 1e-4))
    lf = logit(np.clip(pd.to_numeric(df["fair"], errors="coerce").fillna(0.5), 1e-4, 1 - 1e-4))
    la = logit(np.clip(pd.to_numeric(df["ask"], errors="coerce").fillna(0.5), 1e-4, 1 - 1e-4))
    df["logit_p_prior"] = lp
    df["logit_fair"] = lf
    df["logit_ask"] = la
    df["edge_fair_logit"] = lp - lf
    df["edge_ask_logit"] = lp - la
    df["line"] = pd.to_numeric(df["line"], errors="coerce").astype(float)
    df["abs_line"] = df["line"].abs()
    df["alt_dist"] = pd.to_numeric(df["alt_dist"], errors="coerce").astype(float)
    df["side_yes"] = (df["side"].astype(str) == "YES").astype(float)
    for sp in SPORTS:
        df["sport_" + sp] = (df["sport"].astype(str) == sp).astype(float)
    for m in MARKETS:
        df["mkt_" + m] = (df["market"].astype(str) == m).astype(float)
    df["hit"] = pd.to_numeric(df["hit"], errors="coerce").astype(float)
    return df


# ----------------------------- bootstrap helpers -----------------------------
def cluster_boot(profit, cap, lw, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cap = np.asarray(cap, float)
    lw = np.asarray(lw, float)
    if len(profit) == 0 or np.nansum(cap) <= 0:
        return dict(roi=None, lw_mean=None, roi_ci=[None, None], lw_ci=[None, None],
                    roi_p=None, lw_p=None)
    clusters = np.asarray(clusters).astype(str)
    cs = pd.DataFrame({"cl": clusters, "p": profit, "c": cap, "l": lw, "n": 1.0}).groupby(
        "cl", sort=False).sum().to_numpy(float)
    nc = len(cs)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    sums = cs[idx].sum(axis=1)
    den = np.where(sums[:, 1] > 0, sums[:, 1], np.nan)
    roi_b = sums[:, 0] / den
    lw_b = sums[:, 2] / np.maximum(sums[:, 3], 1.0)
    roi = float(np.nansum(profit) / np.nansum(cap))
    return dict(
        roi=roi,
        lw_mean=float(np.mean(lw)),
        roi_ci=[float(np.nanpercentile(roi_b, 2.5)), float(np.nanpercentile(roi_b, 97.5))],
        lw_ci=[float(np.percentile(lw_b, 2.5)), float(np.percentile(lw_b, 97.5))],
        roi_p=float((1 + np.sum(np.nan_to_num(roi_b, nan=-1.0) <= 0)) / (B + 1)),
        lw_p=float((1 + np.sum(lw_b <= 0)) / (B + 1)),
    )


def cluster_boot_mean(values, clusters, B=B_BOOT, seed=SEED):
    values = np.asarray(values, float)
    m = np.isfinite(values)
    values = values[m]
    if len(values) == 0:
        return dict(mean=None, ci=[None, None], p=None)
    clusters = np.asarray(clusters, dtype=str)[m]
    cs = pd.DataFrame({"cl": clusters, "v": values, "n": 1.0}).groupby(
        "cl", sort=False).sum().to_numpy(float)
    nc = len(cs)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    sums = cs[idx].sum(axis=1)
    mean_b = sums[:, 0] / np.maximum(sums[:, 1], 1.0)
    return dict(
        mean=float(np.mean(values)),
        ci=[float(np.nanpercentile(mean_b, 2.5)), float(np.nanpercentile(mean_b, 97.5))],
        p=float((1 + np.sum(mean_b <= 0)) / (B + 1)),
    )


def boot_diff(profit_a, cap_a, lw_a, profit_b, cap_b, lw_b, clusters, B=B_BOOT, seed=SEED):
    clusters = np.asarray(clusters, dtype=str)
    sa = pd.DataFrame({"cl": clusters, "p": profit_a, "c": cap_a, "l": lw_a, "n": 1.0}).groupby(
        "cl", sort=False).sum().to_numpy(float)
    sb = pd.DataFrame({"cl": clusters, "p": profit_b, "c": cap_b, "l": lw_b, "n": 1.0}).groupby(
        "cl", sort=False).sum().to_numpy(float)
    nc = len(sa)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    A = sa[idx].sum(axis=1)
    Bb = sb[idx].sum(axis=1)
    roi_a = A[:, 0] / np.where(A[:, 1] > 0, A[:, 1], np.nan)
    roi_b = Bb[:, 0] / np.where(Bb[:, 1] > 0, Bb[:, 1], np.nan)
    lw_a = A[:, 2] / np.maximum(A[:, 3], 1.0)
    lw_b = Bb[:, 2] / np.maximum(Bb[:, 3], 1.0)
    droi = roi_a - roi_b
    dlw = lw_a - lw_b
    return dict(
        roi_diff=float(np.nansum(profit_a) / max(np.nansum(cap_a), 1e-12)
                       - np.nansum(profit_b) / max(np.nansum(cap_b), 1e-12)),
        lw_diff=float(np.mean(lw_a) - np.mean(lw_b)) if len(lw_a) else None,
        roi_diff_ci=[float(np.nanpercentile(droi, 2.5)), float(np.nanpercentile(droi, 97.5))],
        lw_diff_ci=[float(np.percentile(dlw, 2.5)), float(np.percentile(dlw, 97.5))],
        roi_diff_p=float((1 + np.sum(np.nan_to_num(droi, nan=-1.0) <= 0)) / (B + 1)),
        lw_diff_p=float((1 + np.sum(dlw <= 0)) / (B + 1)),
    )


# ----------------------------- 1. FBQ-253 fold models -----------------------------
log("Step 1: load fs_parlay_legs and replicate FBQ-253 zone panel + conformal gate")
use_cols = ["leg_id", "sport", "season", "date", "gid", "player_key", "market", "side",
            "line", "alt_dist", "ask", "fair", "hit"] + FCOLS
d = pd.read_parquet(os.path.join(HERE, "fs_parlay_legs.parquet"), columns=use_cols)
d = d[d["sport"].isin(SPORTS)].copy()
d = d[~d["date"].astype(str).str[5:].isin(BAD_MD)].copy()
d["leg_id"] = d["leg_id"].astype(str)
parts_prior = []
for f in ["fs_parlay_part_nba_2023-24_scored.parquet", "fs_parlay_scored_nfl.parquet",
          "fs_parlay_scored_nhl.parquet"]:
    x = pd.read_parquet(os.path.join(HERE, f), columns=["leg_id", "p_prior"])
    x = x.dropna(subset=["p_prior"]).drop_duplicates("leg_id")
    x["leg_id"] = x["leg_id"].astype(str)
    parts_prior.append(x)
sc = pd.concat(parts_prior).drop_duplicates("leg_id")
d = d.merge(sc, on="leg_id", how="left")
d["p_prior"] = pd.to_numeric(d["p_prior"], errors="coerce").astype(float)
miss = d["p_prior"].isna()
for sp in SPORTS:
    m = miss & (d["sport"] == sp)
    if not m.any():
        continue
    x = d.loc[m].copy()
    po = np.full(len(x), np.nan)
    for mk in x["market"].unique():
        mm = (x["market"] == mk).to_numpy()
        po[mm] = prior_over(sp, mk, x["line"].to_numpy(float)[mm], x.iloc[mm])
    ps = np.where(x["side"].to_numpy() == "YES", po, 1.0 - po)
    d.loc[m, "p_prior"] = ps.astype(float)
d = d[d["hit"].notna() & d["p_prior"].notna() & d["ask"].notna()].copy()
d = d[(d["hit"].isin([0, 1])) & (d["ask"] > 0.01) & (d["ask"] < 0.99)].copy()
d = d[(d["ask"] >= P_LO) & (d["ask"] <= P_HI) &
      (d["p_prior"] >= P_LO) & (d["p_prior"] <= P_HI)].copy()
d = add_features(d)
d["season"] = d["season"].astype(str)
d["date"] = d["date"].astype(str)
d["gid"] = d["gid"].astype(str)
d["hit"] = d["hit"].astype(int)
for c in FCOLS:
    d[c] = pd.to_numeric(d[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
for c in FEATURES:
    if c not in d.columns:
        d[c] = np.nan
log("zone panel rows", len(d), "by season", d.groupby("season").size().to_dict())

from catboost import CatBoostClassifier  # noqa: E402


def make_model():
    return CatBoostClassifier(
        loss_function="Logloss", iterations=300, depth=5, learning_rate=0.05,
        random_seed=20261222, verbose=0, allow_writing_files=False, thread_count=4)


def fit_prior_and_gate(train, test):
    dates = np.sort(train["date"].unique())
    n = len(dates)
    d1 = dates[max(0, int(0.60 * n) - 1)]
    d2 = dates[max(0, int(0.80 * n) - 1)]
    fit = train[train["date"] <= d1]
    cal = train[(train["date"] > d1) & (train["date"] <= d2)]
    conf = train[train["date"] > d2]
    Xfit = fit[FEATURES].to_numpy(float)
    Xcal = cal[FEATURES].to_numpy(float)
    Xconf = conf[FEATURES].to_numpy(float)
    Xtest = test[FEATURES].to_numpy(float)
    mdl = make_model()
    mdl.fit(Xfit, fit["hit"].to_numpy(int))
    p_cal_raw = mdl.predict_proba(Xcal)[:, 1]
    p_conf_raw = mdl.predict_proba(Xconf)[:, 1]
    p_test_raw = mdl.predict_proba(Xtest)[:, 1]
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
    iso.fit(p_cal_raw, cal["hit"].to_numpy(float))
    p_iso_test = np.clip(iso.predict(p_test_raw), 1e-6, 1 - 1e-6)
    p_iso_conf = np.clip(iso.predict(p_conf_raw), 1e-6, 1 - 1e-6)
    res_conf = conf["hit"].to_numpy(float) - p_iso_conf
    conf_keys = conf["sport"].astype(str) + "|" + conf["market"].astype(str) + "|" + conf["side"].astype(str)
    se_map = {}
    for k, grp in pd.Series(res_conf).groupby(conf_keys.to_numpy()):
        if len(grp) >= 30:
            se_map[k] = max(float(grp.std(ddof=1) / np.sqrt(len(grp))), 0.005)
    pooled_se = max(float(np.std(res_conf, ddof=1) / np.sqrt(len(res_conf))), 0.005)
    test_keys = test["sport"].astype(str) + "|" + test["market"].astype(str) + "|" + test["side"].astype(str)
    margin = test_keys.map(se_map).fillna(pooled_se).to_numpy(float) * 1.645
    p_low = np.clip(p_iso_test - margin, 1e-6, 1 - 1e-6)
    diag = dict(n_train=int(len(train)), n_test=int(len(test)),
                fit_date_max=str(fit["date"].max()), cal_date_max=str(cal["date"].max()),
                conf_date_max=str(conf["date"].max()), pooled_se=float(pooled_se),
                n_conf_cells=int(len(se_map)))
    return p_iso_test, p_low, diag


# ----------------------------- 2. load window panel -----------------------------
log("Step 2: load odds_hist time-to-tip window panel (derived, READ-ONLY DB)")
ws = pd.read_parquet(os.path.join(WORK, "window_panel.parquet"))
# dedupe merge keys (rare multi-event collisions): keep highest book count
ws = ws.sort_values("n_books", ascending=False).drop_duplicates(
    ["sport", "date_et", "market", "player_l", "line_r", "side", "win"], keep="first")
ws = ws.rename(columns={"market": "market_o"})
ws = ws[["sport", "event_id", "date_et", "market_o", "player_l", "line_r", "side",
         "season", "win", "p_entry", "p_final", "clv_c", "h", "dispersion_c",
         "spread_c", "sharp_soft_gap_c", "n_books"]]
log("window panel dedup rows", len(ws), "by window", ws["win"].value_counts().to_dict())

MKT_MAP = {"pts": "player_points", "reb": "player_rebounds", "ast": "player_assists",
           "tpm": "player_threes", "points": "player_points", "rebounds": "player_rebounds",
           "assists": "player_assists", "threes": "player_threes"}
d["player_l"] = d["player_key"].astype(str).str.lower().str.strip()
d["line_r"] = d["line"].astype(float).round(3)
d["market_o"] = d["market"].map(lambda x: MKT_MAP.get(x, x))
d["date_et"] = d["date"].astype(str).str[:10]

# VETO30 dispersion threshold from training seasons (all windows, per sport)
veto_thr = {}
for fold in FOLDS:
    tr = ws[ws["season"].isin(fold["train"])]
    veto_thr[fold["name"]] = {sp: float(np.nanquantile(
        tr.loc[tr["sport"] == sp, "dispersion_c"].to_numpy(float), 0.70))
        for sp in SPORTS}
log("VETO30 train dispersion thresholds", veto_thr)

# ----------------------------- 3. evaluate folds -----------------------------
all_tests = []
fold_out = {}
fold_diag = {}
opportunity_store = {}
fbq253_repro = {}

for fi, fv in enumerate(FOLDS):
    fname = fv["name"]
    log(f"=== {fname}: train={fv['train']} test={fv['test']} ===")
    train = d[d["season"].isin(fv["train"])].copy()
    test = d[d["season"] == fv["test"]].copy()
    assert str(train["date"].max()) < str(test["date"].min()), "chronological split violated"
    assert len(set(train["gid"]) & set(test["gid"])) == 0, "gid overlap"
    p_iso, p_low, diag = fit_prior_and_gate(train, test)
    test = test.reset_index(drop=True)
    test["p_iso"] = p_iso
    test["p_low"] = p_low
    fold_diag[fname] = diag
    ask_leg = test["ask"].to_numpy(float)
    fee_leg = taker_fee(ask_leg)
    test["trade_agnostic"] = (test["p_low"].to_numpy(float) - ask_leg - fee_leg) >= 0.0
    # FBQ-253 reproduction: fee-filtered taker on full zone legs
    prof_a = np.where(test["trade_agnostic"],
                      test["hit"].to_numpy(float) - ask_leg - fee_leg, 0.0)
    cap_a = np.where(test["trade_agnostic"], ask_leg + fee_leg, 0.0)
    roi253 = float(np.sum(prof_a) / np.sum(cap_a)) if np.sum(cap_a) > 0 else None
    fbq253_repro[fname] = dict(
        n_zone=int(len(test)), n_router=int(test["trade_agnostic"].sum()), roi=roi253)
    log(f"  gate diag n_train={diag['n_train']} n_test={diag['n_test']} pooled_se={diag['pooled_se']:.5f}; "
        f"FBQ-253 repro router n={int(test['trade_agnostic'].sum())} ROI={roi253:.4f}")

    # attach windows
    opp = test.merge(ws, on=["sport", "date_et", "market_o", "player_l", "line_r", "side"],
                     how="inner", suffixes=("", "_w"))
    log(f"  matched leg-window opportunities n={len(opp)} by window={opp['win'].value_counts().to_dict()}")

    # window ask proxy: consensus no-vig prob + leg's recorded Kalshi ask-over-fair markup
    markup = np.clip(opp["ask"].to_numpy(float) - opp["fair"].to_numpy(float), 0.0, 0.25)
    p_entry = opp["p_entry"].to_numpy(float)
    ask_w = np.clip(p_entry + markup, 0.01, 0.99)
    p_final = np.where(opp["p_final"].notna().to_numpy(),
                       opp["p_final"].to_numpy(float), opp["fair"].to_numpy(float))
    clv_c = (p_final - p_entry) * 100.0
    opp["ask_w"] = ask_w
    opp["p_final_used"] = p_final
    opp["clv_c_used"] = clv_c
    fee_w = taker_fee(ask_w)
    hit = opp["hit"].to_numpy(float)
    plow = opp["p_low"].to_numpy(float)
    opp["fee_w"] = fee_w
    opp["profit_w"] = hit - ask_w - fee_w
    opp["cap_w"] = ask_w + fee_w
    opp["ret_w"] = opp["profit_w"] / opp["cap_w"]
    opp["lw_w"] = np.log1p(0.01 * opp["ret_w"].to_numpy(float))
    opp["trade_w"] = (plow - ask_w - fee_w) >= 0.0
    opp["trade_veto30"] = opp["trade_w"] & (
        opp["dispersion_c"].to_numpy(float) <= opp["sport"].map(veto_thr[fname]).to_numpy(float))
    # time-agnostic on same opportunities (uses leg ask)
    fee_leg_opp = taker_fee(opp["ask"].to_numpy(float))
    opp["profit_agn"] = np.where(opp["trade_agnostic"].to_numpy(bool),
                                 hit - opp["ask"].to_numpy(float) - fee_leg_opp, 0.0)
    opp["cap_agn"] = np.where(opp["trade_agnostic"].to_numpy(bool),
                              opp["ask"].to_numpy(float) + fee_leg_opp, 0.0)
    opp["ret_agn"] = np.where(opp["cap_agn"] > 0, opp["profit_agn"] / opp["cap_agn"], 0.0)
    opp["lw_agn"] = np.log1p(0.01 * opp["ret_agn"].to_numpy(float))
    opportunity_store[fname] = opp[["sport", "win", "date", "gid", "hit", "p_low", "ask_w",
                                    "ask", "p_entry", "p_final_used", "clv_c_used",
                                    "dispersion_c", "trade_w", "trade_veto30",
                                    "trade_agnostic", "profit_w", "cap_w", "lw_w",
                                    "profit_agn", "cap_agn", "lw_agn"]].copy()

    cells = {}
    for sp in SPORTS:
        for win in WINDOWS:
            sub = opp[(opp["sport"] == sp) & (opp["win"] == win)].copy()
            key = f"{fname}|{sp}|{win}"
            if len(sub) == 0:
                cells[key] = dict(n_opp=0, n_traded=0, note="no matched opportunities")
                continue
            cl_d = sub["date"].astype(str).to_numpy()
            cl_g = sub["gid"].astype(str).to_numpy()
            # ---- traded under FBQ-253 abstain rule at window ask ----
            tw = sub["trade_w"].to_numpy(bool)
            n_traded = int(tw.sum())
            if n_traded > 0:
                prof_t = sub.loc[tw, "profit_w"].to_numpy(float)
                cap_t = sub.loc[tw, "cap_w"].to_numpy(float)
                lw_t = sub.loc[tw, "lw_w"].to_numpy(float)
                rd = cluster_boot(prof_t, cap_t, lw_t, cl_d[tw], seed=SEED + 11 * fi + 1)
                rg = cluster_boot(prof_t, cap_t, lw_t, cl_g[tw], seed=SEED + 11 * fi + 2)
                daily = pd.Series(lw_t).groupby(pd.Series(sub.loc[tw, "date"].astype(str).values)).sum()
                sharpe = (float(daily.mean() / daily.std(ddof=1) * math.sqrt(252))
                          if len(daily) >= 2 and daily.std(ddof=1) > 0 else None)
                clv_d = cluster_boot_mean(sub.loc[tw, "clv_c_used"].to_numpy(float), cl_d[tw],
                                          seed=SEED + 11 * fi + 3)
                clv_g = cluster_boot_mean(sub.loc[tw, "clv_c_used"].to_numpy(float), cl_g[tw],
                                          seed=SEED + 11 * fi + 4)
                roi = rd["roi"]
                n_dates = int(sub.loc[tw, "date"].astype(str).nunique())
            else:
                rd = rg = clv_d = clv_g = dict(roi=None, roi_ci=[None, None], roi_p=None,
                                               mean=None, ci=[None, None], p=None)
                daily = pd.Series(dtype=float)
                sharpe = None
                roi = None
                n_dates = 0
            # ---- VETO30 variant ----
            tv = sub["trade_veto30"].to_numpy(bool)
            if tv.sum() > 0:
                rv_d = cluster_boot(sub.loc[tv, "profit_w"].to_numpy(float),
                                    sub.loc[tv, "cap_w"].to_numpy(float),
                                    sub.loc[tv, "lw_w"].to_numpy(float),
                                    cl_d[tv], seed=SEED + 11 * fi + 5)
                rv_g = cluster_boot(sub.loc[tv, "profit_w"].to_numpy(float),
                                    sub.loc[tv, "cap_w"].to_numpy(float),
                                    sub.loc[tv, "lw_w"].to_numpy(float),
                                    cl_g[tv], seed=SEED + 11 * fi + 6)
            else:
                rv_d = rv_g = dict(roi=None, roi_ci=[None, None], roi_p=None)
            # ---- all-opportunity disequilibrium diagnostics ----
            all_clv_d = cluster_boot_mean(sub["clv_c_used"].to_numpy(float), cl_d,
                                          seed=SEED + 11 * fi + 7)
            cell = dict(
                n_opp=int(len(sub)), n_traded=n_traded,
                trade_rate=float(n_traded / len(sub)),
                roi=roi,
                roi_ci_date=rd["roi_ci"], roi_p_date=rd["roi_p"],
                roi_ci_gid=rg["roi_ci"], roi_p_gid=rg["roi_p"],
                lw_mean=rd.get("lw_mean"), lw_ci_date=rd.get("lw_ci"),
                lw_ci_gid=rg.get("lw_ci"),
                daily_sharpe=sharpe, n_dates=n_dates,
                clv_mean_c=clv_d["mean"], clv_ci_date=clv_d["ci"], clv_p_date=clv_d["p"],
                clv_ci_gid=clv_g["ci"], clv_p_gid=clv_g["p"],
                clv_all_mean_c=all_clv_d["mean"],
                clv_positive_frac=(float(np.mean(sub["clv_c_used"].to_numpy(float) > 0))
                                   if len(sub) else None),
                mean_hours=float(sub["h"].mean()),
                median_hours=float(sub["h"].median()),
                mean_dispersion_c=float(sub["dispersion_c"].mean()),
                veto30_n_traded=int(tv.sum()),
                veto30_roi=rv_d["roi"], veto30_roi_ci_date=rv_d["roi_ci"],
                veto30_roi_p_date=rv_d["roi_p"], veto30_roi_ci_gid=rv_g["roi_ci"],
                veto30_roi_p_gid=rv_g["roi_p"],
            )
            cells[key] = cell
            for metric, pv in (("roi_date", rd["roi_p"]), ("roi_gid", rg["roi_p"]),
                               ("clv_date", clv_d["p"]), ("clv_gid", clv_g["p"]),
                               ("veto30_roi_date", rv_d["roi_p"]),
                               ("veto30_roi_gid", rv_g["roi_p"])):
                if pv is not None:
                    all_tests.append((f"{key}|{metric}", pv))
            log(f"  {sp} {win}: n_opp={len(sub)} traded={n_traded} ROI={roi} "
                f"CLV={clv_d['mean']} Sharpe={sharpe}")

    # ---- paired time-conditioned vs time-agnostic on matched opportunities ----
    prof_c = np.where(opp["trade_w"].to_numpy(bool), opp["profit_w"].to_numpy(float), 0.0)
    cap_c = np.where(opp["trade_w"].to_numpy(bool), opp["cap_w"].to_numpy(float), 0.0)
    lw_c = np.where(opp["trade_w"].to_numpy(bool), opp["lw_w"].to_numpy(float), 0.0)
    prof_b = opp["profit_agn"].to_numpy(float)
    cap_b = opp["cap_agn"].to_numpy(float)
    lw_b = opp["lw_agn"].to_numpy(float)
    cl_d = opp["date"].astype(str).to_numpy()
    cl_g = opp["gid"].astype(str).to_numpy()
    diff_d = boot_diff(prof_c, cap_c, lw_c, prof_b, cap_b, lw_b, cl_d, seed=SEED + 77 + fi)
    diff_g = boot_diff(prof_c, cap_c, lw_c, prof_b, cap_b, lw_b, cl_g, seed=SEED + 88 + fi)
    diff = dict(
        conditioned_roi=float(np.sum(prof_c) / np.sum(cap_c)) if np.sum(cap_c) > 0 else None,
        conditioned_n_traded=int(opp["trade_w"].sum()),
        agnostic_roi=float(np.sum(prof_b) / np.sum(cap_b)) if np.sum(cap_b) > 0 else None,
        agnostic_n_traded=int(opp["trade_agnostic"].sum()),
        roi_diff=diff_d["roi_diff"],
        roi_diff_ci_date=diff_d["roi_diff_ci"], roi_diff_p_date=diff_d["roi_diff_p"],
        roi_diff_ci_gid=diff_g["roi_diff_ci"], roi_diff_p_gid=diff_g["roi_diff_p"],
        lw_diff=diff_d["lw_diff"],
        lw_diff_ci_date=diff_d["lw_diff_ci"], lw_diff_p_date=diff_d["lw_diff_p"],
        lw_diff_ci_gid=diff_g["lw_diff_ci"], lw_diff_p_gid=diff_g["lw_diff_p"],
    )
    all_tests.append((f"{fname}|CONDITIONED_vs_AGNOSTIC|roi_diff_date", diff_d["roi_diff_p"]))
    all_tests.append((f"{fname}|CONDITIONED_vs_AGNOSTIC|roi_diff_gid", diff_g["roi_diff_p"]))
    fold_out[fname] = dict(cells=cells, conditioned_vs_agnostic=diff)
    log(f"  CONDITIONED roi={diff['conditioned_roi']} (n={diff['conditioned_n_traded']}) vs "
        f"AGNOSTIC roi={diff['agnostic_roi']} (n={diff['agnostic_n_traded']}) "
        f"diff={diff['roi_diff']:.4f} CI_date={diff['roi_diff_ci_date']}")

# ----------------------------- 4. multiplicity -----------------------------
labels = [t[0] for t in all_tests]
pvals = np.array([t[1] for t in all_tests], float)
qb = bh_q(pvals)
qh = holm_q(pvals)
mult = {labels[i]: dict(p=float(pvals[i]), q_bh=float(qb[i]), q_holm=float(qh[i]))
        for i in range(len(labels))}
for fname, fo in fold_out.items():
    for key, cell in fo["cells"].items():
        for metric in ("roi_date", "roi_gid", "clv_date", "clv_gid",
                       "veto30_roi_date", "veto30_roi_gid"):
            m = mult.get(f"{key}|{metric}")
            cell[f"q_bh_{metric}"] = m["q_bh"] if m else None
            cell[f"q_holm_{metric}"] = m["q_holm"] if m else None
    dd = fo["conditioned_vs_agnostic"]
    dd["q_bh_roi_diff_date"] = mult[f"{fname}|CONDITIONED_vs_AGNOSTIC|roi_diff_date"]["q_bh"]
    dd["q_holm_roi_diff_date"] = mult[f"{fname}|CONDITIONED_vs_AGNOSTIC|roi_diff_date"]["q_holm"]
    dd["q_bh_roi_diff_gid"] = mult[f"{fname}|CONDITIONED_vs_AGNOSTIC|roi_diff_gid"]["q_bh"]
    dd["q_holm_roi_diff_gid"] = mult[f"{fname}|CONDITIONED_vs_AGNOSTIC|roi_diff_gid"]["q_holm"]

# ----------------------------- 5. gates -----------------------------
MIN_N = 50


def cell_ok(c):
    if c is None or c.get("n_traded", 0) < MIN_N or c.get("roi") is None:
        return False
    dc = c.get("roi_ci_date") or [None, None]
    gc = c.get("roi_ci_gid") or [None, None]
    qd = c.get("q_bh_roi_date")
    qg = c.get("q_bh_roi_gid")
    if None in (dc[0], gc[0], qd, qg):
        return False
    return (dc[0] > 0 and gc[0] > 0 and qd <= 0.05 and qg <= 0.05
            and c.get("clv_mean_c") is not None and c["clv_mean_c"] > 0)


edge_cells = []
for sp in SPORTS:
    for win in WINDOWS:
        k1, k2 = f"F1|{sp}|{win}", f"F2|{sp}|{win}"
        c1 = fold_out["F1"]["cells"].get(k1)
        c2 = fold_out["F2"]["cells"].get(k2)
        if cell_ok(c1) and cell_ok(c2):
            edge_cells.append(dict(sport=sp, window=win,
                                   F1_roi=c1["roi"], F2_roi=c2["roi"],
                                   F1_clv=c1["clv_mean_c"], F2_clv=c2["clv_mean_c"]))
edge_gate = len(edge_cells) > 0

dep_notes = []
fix_ok = True
for fname in ("F1", "F2"):
    dd = fold_out[fname]["conditioned_vs_agnostic"]
    ok = (dd["roi_diff"] is not None and dd["roi_diff"] >= 0.005
          and dd["roi_diff_ci_date"][0] is not None and dd["roi_diff_ci_date"][0] > 0
          and dd["roi_diff_ci_gid"][0] is not None and dd["roi_diff_ci_gid"][0] > 0
          and dd["q_bh_roi_diff_date"] <= 0.05 and dd["q_bh_roi_diff_gid"] <= 0.05)
    fix_ok = fix_ok and ok
    dep_notes.append(f"{fname} conditioned-vs-agnostic diff={dd['roi_diff']:.4f} "
                     f"CI_date={dd['roi_diff_ci_date']} CI_gid={dd['roi_diff_ci_gid']} "
                     f"q_bh_date={dd['q_bh_roi_diff_date']:.3f} q_bh_gid={dd['q_bh_roi_diff_gid']:.3f} ok={ok}")
deployable_fix = bool(fix_ok)
verdict = "DEPLOYABLE FIX" if deployable_fix else ("EDGE" if edge_gate else "NO EDGE")
log(f"GATES: EDGE={edge_gate} cells={edge_cells}; DEPLOYABLE_FIX={deployable_fix}")
log("dep_notes:", dep_notes)

# F3: real Dec 2026 asks have no odds_hist pre-tip snapshots (odds_hist ends Oct 2026)
f3_note = ("Zero-refit Dec 2026 real-ask legs cannot be conditioned on time-to-tip: "
           "odds_hist.db has no pre-tip snapshots for Dec 2026 (max snapshot 2026-10-21). "
           "FBQ-253 F3 reference: TAKER n=774 ROI=+0.14%, DYNAMIC_ROUTER n_traded=253 ROI=+0.61%.")

# ----------------------------- 6. frozen evaluator + blind recompute -----------------------------
frozen_check = {"ran": False}
headline_cell = None
try:
    # pick an EDGE cell if available, else best F2 cell with n_traded>=MIN_N by ROI
    pick = None
    if edge_cells:
        pick = (edge_cells[0]["sport"], edge_cells[0]["window"])
    else:
        best = None
        for sp in SPORTS:
            for win in WINDOWS:
                c = fold_out["F2"]["cells"].get(f"F2|{sp}|{win}")
                if c and c.get("n_traded", 0) >= MIN_N and c.get("roi") is not None:
                    if best is None or c["roi"] > best[0]:
                        best = (c["roi"], sp, win)
        if best is not None:
            pick = (best[1], best[2])
    if pick is not None:
        sp, win = pick
        headline_cell = f"F2|{sp}|{win}"
        opp = opportunity_store["F2"]
        sub = opp[(opp["sport"] == sp) & (opp["win"] == win) & opp["trade_w"]].copy()
        c = fold_out["F2"]["cells"][headline_cell]
        tmp_pred = os.path.join(WORK, "fbq285_tmp_eval_preds.csv")
        tmp_metrics = os.path.join(WORK, "fbq285_tmp_frozen_metrics.json")
        tmp_claim = os.path.join(WORK, "fbq285_tmp_claim.json")
        pred = pd.DataFrame({
            "date": sub["date"].astype(str).values,
            "gid": sub["gid"].astype(str).values,
            "outcome": sub["hit"].astype(int).values,
            "p_market": sub["ask_w"].astype(float).values,
            "p_model": sub["p_low"].astype(float).values,
            "p_close": sub["p_final_used"].astype(float).values,
        })
        pred.to_csv(tmp_pred, index=False)
        cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval",
               "--preds", tmp_pred, "--study-id", "FBQ-285",
               "--variant-id", f"{sp}_{win.replace('<','LT').replace('>','GT').replace('-','_')}_F2",
               "--status", "discard", "--liquidity", "taker", "--stake", "dollar",
               "--bootstrap", "1000", "--out", tmp_metrics]
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        fe_res = json.loads(open(tmp_metrics).read()) if os.path.exists(tmp_metrics) else {"error": cp.stderr[-500:]}
        tr = d[d["season"].isin(FOLDS[1]["train"])]
        claim = {
            "headline": {
                "n": int(len(sub)),
                "hit_rate": float(sub["hit"].mean()),
                "brier": float(np.mean((sub["p_low"].to_numpy(float) - sub["hit"].to_numpy(float)) ** 2)),
                "roi_post_fee": float(c["roi"]),
            },
            "fold": {
                "n_train": int(len(tr)),
                "n_test": int(len(sub)),
                "train_max_date": str(tr["date"].astype(str).max()),
                "test_min_date": str(sub["date"].astype(str).min()),
                "test_season": "2025-26",
                "train_seasons": ["2023-24", "2024-25"],
            },
        }
        open(tmp_claim, "w").write(json.dumps(claim, indent=2))
        cmd2 = [sys.executable, os.path.join(HERE, "blind_recompute.py"),
                "--preds", tmp_pred, "--claimed", tmp_claim,
                "--tol", "0.005", "--min-n", str(MIN_N), "--bootstrap", "1000", "--json"]
        cp2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=600)
        try:
            br_res = json.loads(cp2.stdout)
        except Exception:
            br_res = {"raw": cp2.stdout[-1000:], "err": cp2.stderr[-500:]}
        frozen_check = {
            "ran": True,
            "headline_cell": headline_cell,
            "frozen_eval": {
                "n": (fe_res.get("metrics") or {}).get("n"),
                "hit_rate": (fe_res.get("metrics") or {}).get("hit_rate"),
                "brier": (fe_res.get("metrics") or {}).get("brier"),
                "roi_post_fee": (fe_res.get("metrics") or {}).get("roi_post_fee"),
                "logged_to": fe_res.get("logged_to"),
            },
            "blind_recompute": {
                "result": br_res.get("result"),
                "n_recomputed": br_res.get("n_recomputed"),
                "split_status": (br_res.get("split") or {}).get("status"),
                "comparisons": [{k: c2_.get(k) for k in ("metric", "claimed", "recomputed", "status", "diff")}
                                for c2_ in br_res.get("comparisons", [])],
            },
        }
        for p in (tmp_pred, tmp_metrics, tmp_claim):
            try:
                os.unlink(p)
            except OSError:
                pass
except Exception as e:
    frozen_check = {"ran": False, "error": f"{type(e).__name__}: {e}"}
log("frozen check", json.dumps(frozen_check)[:300])


# ----------------------------- 7. write JSON + report -----------------------------
def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, np.integer)):
        return clean(float(o))
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
        return None
    return o


def pct(x):
    if x is None or not isinstance(x, (int, float)) or not np.isfinite(x):
        return "NA"
    return f"{100*x:+.2f}%"


def cistr(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"


def cents(x):
    if x is None or not isinstance(x, (int, float)) or not np.isfinite(x):
        return "NA"
    return f"{x:+.2f}c"


out = dict(
    study_id="FBQ-285",
    title="Time-to-Tip Entry Windows: Where FBQ-253 Taker-vs-Abstain Selectivity Earns Positive Real-Ask Edge",
    timestamp=datetime.now(timezone.utc).isoformat(),
    verdict=verdict,
    edge=bool(edge_gate),
    deployable_fix=bool(deployable_fix),
    edge_cells=edge_cells,
    dep_notes=dep_notes,
    seeds=dict(seed=SEED, bootstrap_B=B_BOOT),
    data_audit=dict(
        odds_hist_uri="file:data/odds_hist.db?mode=ro",
        window_panel_rows=int(len(ws)),
        excluded_bad_dates="11-28, 11-29",
        windows=WINDOWS,
        folds=FOLDS,
        gate_definition="FBQ-253 conformal one-sided 90% lower bound p_low; TAKER vs ABSTAIN rule = trade iff p_low - ask - fee_taker(ask) >= 0 applied at the entry window quote",
        fees="taker ceil(0.07*p*(1-p)*100)/100; maker stress ceil(0.0175*p*(1-p)*100)/100 (maker not re-tested here; FBQ-253 showed 0% maker router)",
        ask_proxy="window ask = window consensus no-vig side prob + leg recorded Kalshi ask-over-fair markup; historical asks are price proxies, not executable quotes",
        clv_definition="CLV_c = (final <1h consensus side prob - entry window consensus side prob)*100; fallback to leg fair when exact-line final snapshot absent",
        veto30_rule="ABSTAIN if window cross-book no-vig std (dispersion_c) exceeds training-season sport q70 (FBQ-259 VETO30)",
    ),
    fold_models=fold_diag,
    fbq253_repro=fbq253_repro,
    veto30_thresholds=veto_thr,
    fold_results=fold_out,
    multiplicity_family_size=len(labels),
    multiplicity=mult,
    f3_note=f3_note,
    frozen_check=frozen_check,
    limitations=[
        "odds_hist multi-snapshot (pre-tip) coverage starts Jan-2025 and is sparse in F1 (2024-25 test) and for the 1-4h window; F1 train season 2023-24 has zero multi-window snapshots, so no time-conditioned thresholds are fitted in F1.",
        "Historical asks are price proxies from consensus no-vig probabilities plus recorded Kalshi markup, not executable Kalshi order-book asks.",
        "p_low is replicated from FBQ-253's model (which uses leg-level ask/fair as features); when applied to an early window this is a model-feature caveat, not a trade-time quote.",
        "F3 Dec 2026 real-ask legs have no odds_hist pre-tip snapshots; time-to-tip conditioning cannot be evaluated there.",
        "VETO30 thresholds are training-season cross-book dispersion quantiles per sport; F1 train season has only <1h snapshots.",
    ],
)
os.makedirs(WORK, exist_ok=True)
with open(OUT_JSON, "w") as fh:
    json.dump(clean(out), fh, indent=2, allow_nan=False)
log("wrote", OUT_JSON)

L = []
A = L.append
A("# FBQ-285 — Time-to-Tip Entry Windows: Where FBQ-253 Taker-vs-Abstain Selectivity Earns Positive Real-Ask Edge")
A("")
A(f"**Verdict: {verdict}**  ")
A(f"**Generated:** {datetime.now(timezone.utc).isoformat()}  ")
A(f"**Seeds:** {SEED}; bootstrap B={B_BOOT}; date- and gid-clustered 95% percentile CIs; BH + Holm across {len(labels)} tests.")
A("")
A("## Hypothesis")
A("FBQ-253's pure `TAKER vs ABSTAIN` selectivity (trade iff the conformal lower bound `p_low` clears the ask plus taker fee) beat static TAKER. This study tests whether conditioning that abstain rule on causal time-to-tip entry windows (`>12h`, `4-12h`, `1-4h`, `<1h`) separates profitable early/pre-tip entries from toxic stale-quote traps, and whether it interacts with FBQ-259 VETO30 dispersion.")
A("")
A("## Data and method")
A("- Read-only `data/odds_hist.db` via URI `?mode=ro` (prop_lines; NBA/NHL/NFL). `hours_to_tip = (commence_time - snapshot_ts)/3600`; 4 causal windows: `>12h`, `4-12h`, `1-4h`, `<1h`; Nov 28-29 excluded.")
A(f"- Derived snapshot-window panel: {len(ws):,} key-window-side rows. Per key-window-side: last snapshot in window (closest to tip) as the causal entry quote, consensus no-vig prob and cross-book dispersion; final `<1h` consensus for CLV.")
A("- Legs: `fs_parlay_legs.parquet` zone panel exactly as FBQ-253 (`ask` and `p_prior` in [0.45, 0.80]); conformal gate model (`CatBoost + isotonic + one-sided 90% lower bound`) re-fit per fold with FBQ-253 seed; p_low = conservative lower bound.")
A("- Entry matching: legs matched to odds_hist key-window-side on (sport, game date ET, market, player, line, side); side YES=over, NO=under. Zero gid overlap and strict chronological split asserted.")
A("- Ask proxy per window: `ask_w = clip(window consensus no-vig side prob + leg recorded Kalshi ask-over-fair markup, 0.01, 0.99)`. Fees exact: taker `ceil(0.07*p*(1-p)*100)/100`.")
A("- FBQ-253 abstain rule at window entry: trade iff `p_low - ask_w - fee_taker(ask_w) >= 0`. Time-agnostic comparator on the same opportunities: same rule at the leg's recorded ask.")
A("- VETO30 interaction: abstain if window cross-book no-vig dispersion exceeds training-season sport q70. CLV = `(p_final - p_entry)*100`, fallback to leg fair when the exact-line final snapshot is absent.")
A("")
A("## FBQ-253 reproduction (time-agnostic router on zone legs)")
A("| Fold | zone n | router traded n | router ROI |")
A("|---|---:|---:|---:|")
for f in ("F1", "F2"):
    r = fbq253_repro[f]
    A(f"| {f} | {r['n_zone']} | {r['n_router']} | {pct(r['roi'])} |")
A("")
A("## Sport x time-to-tip window results (FBQ-253 abstain rule at window ask)")
for f in ("F1", "F2"):
    A(f"### {f} test season")
    A("| Sport | Window | n_opp | n_traded | ROI | ROI date 95% CI | ROI gid 95% CI | BH q date | BH q gid | CLV (c) | CLV date 95% CI | Sharpe | VETO30 n | VETO30 ROI |")
    A("|---|---|---:|---:|---:|---|---|---:|---:|---:|---|---:|---:|---:|")
    for sp in SPORTS:
        for win in WINDOWS:
            c = fold_out[f]["cells"].get(f"{f}|{sp}|{win}", {})
            if c.get("n_opp", 0) == 0:
                A(f"| {sp} | {win} | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | 0 | NA |")
                continue
            def q(v):
                return "NA" if v is None else f"{v:.3f}"
            A(f"| {sp} | {win} | {c['n_opp']} | {c['n_traded']} | {pct(c.get('roi'))} | "
              f"{cistr(c.get('roi_ci_date'))} | {cistr(c.get('roi_ci_gid'))} | "
              f"{q(c.get('q_bh_roi_date'))} | {q(c.get('q_bh_roi_gid'))} | "
              f"{cents(c.get('clv_mean_c'))} | {cistr(c.get('clv_ci_date'))} | "
              f"{'NA' if c.get('daily_sharpe') is None else f'{c.get('daily_sharpe'):.2f}'} | "
              f"{c.get('veto30_n_traded')} | {pct(c.get('veto30_roi'))} |")
    A("")
A("## Time-conditioned vs time-agnostic abstain threshold (paired on matched opportunities)")
A("| Fold | Conditioned n traded | Conditioned ROI | Agnostic n traded | Agnostic ROI | ΔROI | ΔROI date 95% CI | ΔROI gid 95% CI | BH q date | BH q gid | ΔLW date 95% CI |")
A("|---|---:|---:|---:|---:|---:|---|---|---:|---:|---|")
for f in ("F1", "F2"):
    dd = fold_out[f]["conditioned_vs_agnostic"]
    A(f"| {f} | {dd['conditioned_n_traded']} | {pct(dd['conditioned_roi'])} | "
      f"{dd['agnostic_n_traded']} | {pct(dd['agnostic_roi'])} | {pct(dd['roi_diff'])} | "
      f"{cistr(dd['roi_diff_ci_date'])} | {cistr(dd['roi_diff_ci_gid'])} | "
      f"{dd['q_bh_roi_diff_date']:.3f} | {dd['q_bh_roi_diff_gid']:.3f} | "
      f"{cistr(dd['lw_diff_ci_date'])} |")
A("")
A("## Gates and verdict")
A(f"- **EDGE gate** (one sport x window with ROI date & gid CI>0, BH q<=0.05 in BOTH F1 and F2, positive CLV, n_traded>={MIN_N}): **{edge_gate}**; cells: {edge_cells}")
A(f"- **DEPLOYABLE FIX gate** (time-conditioned abstain beats time-agnostic router by >=+50 bps ROI in both folds, BH q<=0.05): **{deployable_fix}**")
for n_ in dep_notes:
    A(f"  - {n_}")
A(f"- **F3 / Dec 2026:** {f3_note}")
A(f"- **Multiplicity family size:** {len(labels)} tests (BH + Holm applied across all sport x window x fold cells, CLV, VETO30, and paired contrast).")
fc = frozen_check
if fc.get("ran"):
    fe = fc["frozen_eval"]
    br = fc["blind_recompute"]
    A(f"- **Frozen evaluator headline cell {fc.get('headline_cell')}:** n={fe.get('n')}, hit={fe.get('hit_rate')}, brier={fe.get('brier')}, one-contract post-fee ROI={fe.get('roi_post_fee')}.")
    A(f"- **Blind recompute:** result={br.get('result')} (split {br.get('split_status')}); comparisons={br.get('comparisons')}")
else:
    A(f"- **Frozen evaluator / blind recompute:** not run ({fc.get('error', 'no eligible headline cell')}).")
A("")
A("## Limitations")
for x in out["limitations"]:
    A(f"- {x}")
A("")
A("Research only: `data/odds_hist.db` read-only (`?mode=ro`); no database writes; no bets/RFQs/live endpoints/secrets; no raw prediction dumps retained.")
open(OUT_MD, "w").write("\n".join(L) + "\n")
log("wrote", OUT_MD)

# ----------------------------- 8. 5-line MASTER_FINDINGS summary -----------------------------
def best_cell_line(f, sp, win):
    c = fold_out[f]["cells"].get(f"{f}|{sp}|{win}", {})
    if c.get("n_opp", 0) == 0:
        return "n/a"
    return (f"n_opp={c['n_opp']} traded={c['n_traded']} ROI={pct(c.get('roi'))} "
            f"CI_date={cistr(c.get('roi_ci_date'))} CLV={cents(c.get('clv_mean_c'))} "
            f"q_bh_date={c.get('q_bh_roi_date')}")

# pick notable cells for summary: best ROI cell per fold with n_traded>=MIN_N
notable = {}
for f in ("F1", "F2"):
    best = None
    for sp in SPORTS:
        for win in WINDOWS:
            c = fold_out[f]["cells"].get(f"{f}|{sp}|{win}", {})
            if c.get("n_traded", 0) >= MIN_N and c.get("roi") is not None:
                if best is None or c["roi"] > best[0]:
                    best = (c["roi"], sp, win, c)
    notable[f] = best

def nline(f):
    b = notable[f]
    if b is None:
        return f"{f}: no cell with n_traded>{MIN_N}"
    _, sp, win, c = b
    return (f"{f} best {sp} {win}: n_opp={c['n_opp']} traded={c['n_traded']} ROI={pct(c['roi'])} "
            f"CI_date={cistr(c['roi_ci_date'])} CI_gid={cistr(c['roi_ci_gid'])} "
            f"q_bh_date={c.get('q_bh_roi_date')} CLV={cents(c.get('clv_mean_c'))}")

summ = []
summ.append("## FBQ-285 verified summary")
summ.append(f"1. Replicated FBQ-253 conformal TAKER-vs-ABSTAIN rule on NBA/NHL/NFL zone legs and attached causal odds_hist time-to-tip windows (>12h, 4-12h, 1-4h, <1h) with final <1h consensus CLV; FBQ-253 router repro F1 ROI={pct(fbq253_repro['F1']['roi'])} (n_traded={fbq253_repro['F1']['n_router']}), F2 ROI={pct(fbq253_repro['F2']['roi'])} (n_traded={fbq253_repro['F2']['n_router']}); zero gid overlap, Nov 28-29 excluded.")
summ.append(f"2. {nline('F1')}.")
summ.append(f"3. {nline('F2')}.")
summ.append(f"4. Gates: EDGE={edge_gate} (cells={len(edge_cells)}); DEPLOYABLE FIX={deployable_fix}; conditioned-vs-agnostic ΔROI F1={pct(fold_out['F1']['conditioned_vs_agnostic']['roi_diff'])} q_bh_date={fold_out['F1']['conditioned_vs_agnostic']['q_bh_roi_diff_date']:.3f}, F2={pct(fold_out['F2']['conditioned_vs_agnostic']['roi_diff'])} q_bh_date={fold_out['F2']['conditioned_vs_agnostic']['q_bh_roi_diff_date']:.3f}; verdict={verdict}; frozen/blind={'ran'+str(frozen_check.get('blind_recompute', {}).get('result')) if frozen_check.get('ran') else 'not run'}.")
summ.append("5. Artifacts: `fbq285_time_to_tip_adverse_selection_taker_abstain_windows.py/.json/.md` (+ `fbq285_build_window_panel.py`); F3 Dec-2026 real-ask has no pre-tip odds_hist snapshots (not time-conditionable); multi-snapshot odds_hist coverage starts Jan-2025 so F1 early windows are sparse; no raw prediction dumps retained; odds_hist.db read-only mode=ro; no bets/trading APIs/secrets, no pushes.")
with open(MASTER, "a") as fh:
    fh.write("\n" + "\n".join(summ) + "\n")
log("appended summary to MASTER_FINDINGS.md")
log("DONE")
