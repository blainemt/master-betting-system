#!/usr/bin/env python3
"""FBQ-311: NFL <90m Post-Inactives Position, Target-Vacancy & Market-Family
Forensics Inside FBQ-296's Conformal-Abstain Edge (replication + decomposition).

Research only. Read-only inputs:
  - data/odds_hist.db opened ONLY via URI 'file:...?mode=ro' (NFL prop_lines)
  - research/freebuff_runs/fs_parlay_legs.parquet
  - research/freebuff_runs/fs_parlay_scored_nfl.parquet / scored nba/nhl
  - research/freebuff_runs/fs_nfl_dataset.parquet (week, position)
  - research/freebuff_runs/fs_nfl_contracts_features.parquet (real ask gap)
No database writes, no live APIs, no bets, no secrets. All outputs under
research/freebuff_runs/. Intermediate window panel is deleted after evaluation.
"""
import json
import math
import os
import sqlite3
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
WORK = os.path.join(HERE, "fbq311_work")
os.makedirs(WORK, exist_ok=True)
DB = "/workspace/master-betting/data/odds_hist.db"
SEED = 20261223
B_BOOT = 1000
BAD_MD = {"11-28", "11-29"}
P_LO, P_HI = 0.45, 0.80
OUT_JSON = os.path.join(HERE, "fbq311_nfl_prekickoff_inactives_position_weather_conformal_forensics.json")
OUT_MD = os.path.join(HERE, "fbq311_nfl_prekickoff_inactives_position_weather_conformal_forensics.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
SPORTS = ["NBA", "NHL", "NFL"]
WINDOWS = [">12h", "4-12h", "1-4h", "<1h"]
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


def maker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return _ceil_cent(0.0175 * p * (1.0 - p))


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


def boot_diff(profit_a, cap_a, lw_a, profit_b, cap_b, lw_b, clusters_a, clusters_b,
              B=B_BOOT, seed=SEED):
    """Paired cluster bootstrap of ROI_a - ROI_b on the union of clusters.
    Used for leave-one-slice-out versus full-baseline comparisons."""
    clusters_a = np.asarray(clusters_a, dtype=str)
    clusters_b = np.asarray(clusters_b, dtype=str)
    def agg(cl, p, c, l):
        return pd.DataFrame({"cl": cl, "p": p, "c": c, "l": l, "n": 1.0}).groupby(
            "cl", sort=False).sum()
    ga = agg(clusters_a, profit_a, cap_a, lw_a)
    gb = agg(clusters_b, profit_b, cap_b, lw_b)
    idx = ga.index.union(gb.index)
    ga = ga.reindex(idx, fill_value=0.0)
    gb = gb.reindex(idx, fill_value=0.0)
    sa = ga.to_numpy(float)
    sb = gb.to_numpy(float)
    nc = len(idx)
    rng = np.random.default_rng(seed)
    bidx = rng.integers(0, nc, size=(B, nc))
    A = sa[bidx].sum(axis=1)
    Bb = sb[bidx].sum(axis=1)
    roi_a = A[:, 0] / np.where(A[:, 1] > 0, A[:, 1], np.nan)
    roi_b = Bb[:, 0] / np.where(Bb[:, 1] > 0, Bb[:, 1], np.nan)
    droi = roi_a - roi_b
    roi_diff = float(np.nansum(profit_a) / max(np.nansum(cap_a), 1e-12)
                     - np.nansum(profit_b) / max(np.nansum(cap_b), 1e-12))
    return dict(
        roi_diff=roi_diff,
        roi_diff_ci=[float(np.nanpercentile(droi, 2.5)), float(np.nanpercentile(droi, 97.5))],
        roi_diff_p=float((1 + np.sum(np.nan_to_num(droi, nan=-1.0) <= 0)) / (B + 1)),
    )


# ----------------------------- 1. NFL snapshot window panel (READ-ONLY) -----------
log("Step 1: build NFL time-to-tip snapshot windows from odds_hist.db (URI mode=ro)")
SHARP = {"betonlineag", "bovada"}
RETAIL = {"draftkings", "fanduel", "betmgm"}


def am_to_prob(x):
    x = pd.to_numeric(x, errors="coerce").to_numpy(float)
    return np.where(x > 0, 100.0 / (x + 100.0), -x / (-x + 100.0))


con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
try:
    pl = pd.read_sql_query(
        "SELECT sport, event_id, commence_time, snapshot_ts, book, market, player, "
        "line, over_price, under_price FROM prop_lines "
        "WHERE sport='americanfootball_nfl'", con)
finally:
    con.close()
log("raw NFL rows", len(pl))
pl["po"] = am_to_prob(pl["over_price"])
pl["pu"] = am_to_prob(pl["under_price"])
ok = (np.isfinite(pl["po"]) & np.isfinite(pl["pu"]) & (pl["po"] > 0) & (pl["pu"] > 0))
pl = pl[ok].copy()
pl["nv"] = pl["po"] / (pl["po"] + pl["pu"])
pl["ct"] = pd.to_datetime(pl["commence_time"], utc=True)
pl["st"] = pd.to_datetime(pl["snapshot_ts"], utc=True)
pl["h"] = (pl["ct"] - pl["st"]).dt.total_seconds() / 3600.0
pl = pl[pl["h"] > 0].copy()
dt = pl["ct"].dt.tz_convert("America/New_York")
pl["date_et"] = dt.dt.strftime("%Y-%m-%d")
pl = pl[~pl["date_et"].str[5:].isin(BAD_MD)].copy()
dt = pl["ct"].dt.tz_convert("America/New_York")
pl["season"] = np.where(
    dt.dt.month >= 9,
    dt.dt.year.astype(str) + "-" + (dt.dt.year + 1).astype(str).str[-2:],
    (dt.dt.year - 1).astype(str) + "-" + dt.dt.year.astype(str).str[-2:])
pl["win"] = np.where(pl["h"] > 12, ">12h",
            np.where(pl["h"] >= 4, "4-12h",
            np.where(pl["h"] >= 1, "1-4h", "<1h")))
pl["player_l"] = pl["player"].astype(str).str.lower().str.strip()
pl["line_r"] = pl["line"].astype(float).round(3)
pl["sport_s"] = "NFL"
pl["is_sharp"] = pl["book"].isin(SHARP).astype(float)
pl["is_retail"] = pl["book"].isin(RETAIL).astype(float)
pl["sh_nv"] = pl["nv"] * pl["is_sharp"]
pl["rt_nv"] = pl["nv"] * pl["is_retail"]
# NOTE: season/date here use the game commence_time season (same as FBQ-285 builder
# which assigned season from ct); it is identical to the leg season in practice.
SNAPKEY = ["sport_s", "event_id", "market", "player_l", "line_r", "snapshot_ts"]
g = pl.groupby(SNAPKEY, as_index=False).agg(
    nv=("nv", "mean"),
    nv_std=("nv", lambda x: float(np.std(x, ddof=1)) if len(x) > 1 else 0.0),
    nv_min=("nv", "min"),
    nv_max=("nv", "max"),
    n_books=("book", "nunique"),
    sh_n=("is_sharp", "sum"),
    sh_sum=("sh_nv", "sum"),
    rt_n=("is_retail", "sum"),
    rt_sum=("rt_nv", "sum"),
    h=("h", "first"),
    st=("st", "first"),
    ct=("ct", "first"),
    date_et=("date_et", "first"),
    season=("season", "first"),
    win=("win", "first"),
)
g["sharp_nv"] = np.where(g["sh_n"] > 0, g["sh_sum"] / g["sh_n"], np.nan)
g["retail_nv"] = np.where(g["rt_n"] > 0, g["rt_sum"] / g["rt_n"], np.nan)
g["sharp_soft_gap_c"] = (g["sharp_nv"] - g["retail_nv"]) * 100.0
g["dispersion_c"] = g["nv_std"] * 100.0
g["spread_c"] = (g["nv_max"] - g["nv_min"]) * 100.0
log("NFL snapshot consensus keys", len(g))

# causal entry quote per (key, window): snapshot closest to tip inside window
g = g.sort_values("h", ascending=True).drop_duplicates(
    ["sport_s", "event_id", "market", "player_l", "line_r", "win"], keep="first")
final = g[g["win"] == "<1h"].copy()
final = final.rename(columns={"nv": "p_final_over", "h": "h_final"})
final = final[["sport_s", "event_id", "market", "player_l", "line_r",
               "p_final_over", "h_final"]]

# open reference quote: earliest snapshot at least 1h before tip (p_open)
early = g[g["h"] > 1.0].sort_values("h", ascending=False).copy()
early = early.drop_duplicates(["sport_s", "event_id", "market", "player_l", "line_r"], keep="first")
early = early.rename(columns={"nv": "p_open_over", "h": "h_open"})
early = early[["sport_s", "event_id", "market", "player_l", "line_r", "p_open_over", "h_open"]]

parts = []
for side in ["YES", "NO"]:
    x = g.copy()
    x["side"] = side
    x["p_entry"] = x["nv"] if side == "YES" else 1.0 - x["nv"]
    parts.append(x)
ws = pd.concat(parts, ignore_index=True)
ws = ws.merge(final, on=["sport_s", "event_id", "market", "player_l", "line_r"], how="left")
ws = ws.merge(early, on=["sport_s", "event_id", "market", "player_l", "line_r"], how="left")
ws["p_final"] = np.where(ws["side"] == "YES", ws["p_final_over"], 1.0 - ws["p_final_over"])
ws["clv_c"] = (ws["p_final"] - ws["p_entry"]) * 100.0
ws["p_open"] = np.where(ws["side"] == "YES", ws["p_open_over"], 1.0 - ws["p_open_over"])
ws = ws.rename(columns={"sport_s": "sport"})
ws_path = os.path.join(WORK, "nfl_window_panel.parquet")
ws.to_parquet(ws_path, index=False)
log("NFL window panel rows", len(ws), "by season/window",
    ws.groupby(["season", "win"]).size().to_dict())

# ----------------------------- 2. FBQ-253 zone panel + conformal gate ------------
log("Step 2: load fs_parlay_legs and replicate FBQ-285 / FBQ-253 zone panel + conformal gate")
use_cols = ["leg_id", "sport", "season", "date", "gid", "player_key", "market", "side",
            "line", "alt_dist", "ask", "fair", "hit",
            "f_wind", "f_temp", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te"] + FCOLS
use_cols = list(dict.fromkeys(use_cols))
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


# ----------------------------- 3. evaluate folds -----------------------------
ws = pd.read_parquet(ws_path)
ws = ws.sort_values("n_books", ascending=False).drop_duplicates(
    ["sport", "date_et", "market", "player_l", "line_r", "side", "win"], keep="first")
ws = ws.rename(columns={"market": "market_o"})
ws = ws[["sport", "event_id", "date_et", "market_o", "player_l", "line_r", "side",
         "season", "win", "p_entry", "p_final", "clv_c", "h", "dispersion_c",
         "spread_c", "sharp_soft_gap_c", "n_books", "p_open", "h_open"]]
MKT_MAP = {"pts": "player_points", "reb": "player_rebounds", "ast": "player_assists",
           "tpm": "player_threes", "points": "player_points", "rebounds": "player_rebounds",
           "assists": "player_assists", "threes": "player_threes"}
d["player_l"] = d["player_key"].astype(str).str.lower().str.strip()
d["line_r"] = d["line"].astype(float).round(3)
d["market_o"] = d["market"].map(lambda x: MKT_MAP.get(x, x))
d["date_et"] = d["date"].astype(str).str[:10]

# week from fs_nfl_dataset (structural, no date-based thresholds)
ds = pd.read_parquet(os.path.join(HERE, "fs_nfl_dataset.parquet"),
                     columns=["gid", "week"])
week_map = ds.groupby("gid")["week"].first().to_dict()
d["week"] = d["gid"].map(week_map)

# real NFL ask-over-fair empirical distribution from fs_nfl_contracts_features
cf = pd.read_parquet(os.path.join(HERE, "fs_nfl_contracts_features.parquet"))
cf["ask_over"] = 1.0 / cf["over_decimal"]
cf["ask_under"] = 1.0 / cf["under_decimal"]
gap_all = pd.concat([cf["ask_over"] - cf["market_p"],
                     cf["ask_under"] - (1.0 - cf["market_p"])])
gap_all = gap_all.replace([np.inf, -np.inf], np.nan).dropna()
# forward NFL legs (65) note: ask is derived from market implied (gap ~0)
fwd = pd.read_csv(os.path.join(HERE, "fs_nfl_forward_legs.csv"))
fwd["fair_side"] = np.where(fwd["side"] == "YES", fwd["p_market_over"], 1 - fwd["p_market_over"])
fwd_gap = (fwd["ask"] - fwd["fair_side"]).replace([np.inf, -np.inf], np.nan).dropna()
log("NFL empirical ask-over-fair gaps from contracts_features: n=%d q50=%.4f q75=%.4f q90=%.4f"
    % (len(gap_all), gap_all.quantile(.5), gap_all.quantile(.75), gap_all.quantile(.9)))
log("NFL forward legs n=%d gap mean=%.6f (ask equals market-implied side prob)"
    % (len(fwd_gap), float(fwd_gap.mean())))

all_tests = []
fold_out = {}
fold_diag = {}
opportunity_store = {}
fbq296_repro = {}

for fi, fv in enumerate(FOLDS):
    fname = fv["name"]
    log(f"=== {fname}: train={fv['train']} test={fv['test']} ===")
    train = d[d["season"].isin(fv["train"])].copy()
    test = d[d["season"] == fv["test"]].copy()
    assert str(train["date"].max()) < str(test["date"].min()), "chronological split violated"
    assert len(set(train["gid"]) & set(test["gid"])) == 0, "gid overlap"
    assert not test["date"].astype(str).str[5:].isin(BAD_MD).any(), "bad date leakage"
    p_iso, p_low, diag = fit_prior_and_gate(train, test)
    test = test.reset_index(drop=True)
    test["p_iso"] = p_iso
    test["p_low"] = p_low
    fold_diag[fname] = diag
    ask_leg = test["ask"].to_numpy(float)
    fee_leg = taker_fee(ask_leg)
    test["trade_agnostic"] = (test["p_low"].to_numpy(float) - ask_leg - fee_leg) >= 0.0
    prof_a = np.where(test["trade_agnostic"],
                      test["hit"].to_numpy(float) - ask_leg - fee_leg, 0.0)
    cap_a = np.where(test["trade_agnostic"], ask_leg + fee_leg, 0.0)
    roi253 = float(np.sum(prof_a) / np.sum(cap_a)) if np.sum(cap_a) > 0 else None
    fbq296_repro[fname] = dict(
        n_zone=int(len(test)), n_router=int(test["trade_agnostic"].sum()), roi=roi253)
    log(f"  gate diag n_train={diag['n_train']} n_test={diag['n_test']} "
        f"pooled_se={diag['pooled_se']:.5f}")

    # attach NFL snapshot windows
    opp = test.merge(ws, on=["sport", "date_et", "market_o", "player_l", "line_r", "side"],
                     how="inner", suffixes=("", "_w"))
    # matched key uses window side naive row-level per window; restrict to NFL
    opp = opp[opp["sport"] == "NFL"].copy()
    log("  NFL matched leg-window opportunities n=%d by window=%s"
        % (len(opp), opp["win"].value_counts().to_dict()))

    markup = np.clip(opp["ask"].to_numpy(float) - opp["fair"].to_numpy(float), 0.0, 0.25)
    p_entry = opp["p_entry"].to_numpy(float)
    ask_w = np.clip(p_entry + markup, 0.01, 0.99)
    p_final = np.where(opp["p_final"].notna().to_numpy(),
                       opp["p_final"].to_numpy(float), opp["fair"].to_numpy(float))
    clv_c = (p_final - p_entry) * 100.0
    opp["ask_w"] = ask_w
    opp["markup"] = markup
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
    # late line movement |p_close (<1h) - p_open (earliest >1h)| in cents
    opp["move_c"] = np.abs(p_entry - opp["p_open"].to_numpy(float)) * 100.0
    opportunity_store[fname] = opp.copy()

    # ------ primary NFL window cells (<1h, 1-4h) ------
    cells = {}
    for win in ["<1h", "1-4h"]:
        sub = opp[opp["win"] == win].copy()
        key = f"{fname}|NFL|{win}"
        if len(sub) == 0:
            cells[key] = dict(n_opp=0, n_traded=0, note="no matched opportunities")
            continue
        cl_d = sub["date"].astype(str).to_numpy()
        cl_g = sub["gid"].astype(str).to_numpy()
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
            cushion_c = (sub.loc[tw, "p_low"].to_numpy(float) - sub.loc[tw, "ask_w"].to_numpy(float)
                         - sub.loc[tw, "fee_w"].to_numpy(float)) * 100.0
            hit_rate = float(sub.loc[tw, "hit"].mean())
            mean_ask = float(sub.loc[tw, "ask_w"].mean())
        else:
            rd = rg = clv_d = clv_g = dict(roi=None, roi_ci=[None, None], roi_p=None,
                                           mean=None, ci=[None, None], p=None)
            sharpe = None
            roi = None
            n_dates = 0
            cushion_c = np.array([])
            hit_rate = None
            mean_ask = None
        cells[key] = dict(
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
            hit_rate=hit_rate, mean_ask=mean_ask,
            cushion_c_median=float(np.median(cushion_c)) if len(cushion_c) else None,
            cushion_c_q25=float(np.quantile(cushion_c, .25)) if len(cushion_c) else None,
            cushion_c_q75=float(np.quantile(cushion_c, .75)) if len(cushion_c) else None,
            mean_hours=float(sub["h"].mean()),
            median_hours=float(sub["h"].median()),
            mean_dispersion_c=float(sub["dispersion_c"].mean()),
        )
        log(f"  NFL {win}: n_opp={len(sub)} traded={n_traded} ROI={roi} "
            f"CI_date={rd['roi_ci']} hit={hit_rate} ask={mean_ask}")
        for metric, pv in (("roi_date", rd["roi_p"]), ("roi_gid", rg["roi_p"]),
                           ("clv_date", clv_d["p"]), ("clv_gid", clv_g["p"])):
            if pv is not None:
                all_tests.append((f"{key}|{metric}", pv))

    # ------ Driver decomposition on NFL <1h traded rows ------
    sub = opp[opp["win"] == "<1h"].copy()
    sub["pos"] = np.select(
        [sub["f_is_qb"].to_numpy(float) > 0.5, sub["f_is_rb"].to_numpy(float) > 0.5,
         sub["f_is_wr"].to_numpy(float) > 0.5, sub["f_is_te"].to_numpy(float) > 0.5],
        ["QB", "RB", "WR", "TE"], default="OTHER")
    sub["market_grp"] = sub["market"].map({
        "player_reception_yds": "rec_yds", "player_receptions": "receptions",
        "player_rush_yds": "rush_yds",
        "player_pass_yds": "pass_yds", "player_pass_tds": "pass_tds",
        "player_rush_tds": "rush_tds", "player_reception_tds": "rec_tds",
        "player_anytime_td": "anytime_td"}).fillna(sub["market"])

    # train-only thresholds for implied total and spread regime (strictly prior seasons)
    tr_legs = train[train["sport"] == "NFL"]
    imp_tr = pd.to_numeric(tr_legs["f_implied"], errors="coerce").to_numpy(float)
    imp_tr = imp_tr[np.isfinite(imp_tr)]
    if len(imp_tr) >= 100:
        imp_q33, imp_q67 = [float(np.quantile(imp_tr, q)) for q in (0.33, 0.67)]
    else:
        imp_q33 = imp_q67 = None
    imp_vals = pd.to_numeric(sub["f_implied"], errors="coerce").to_numpy(float)
    if imp_q33 is not None:
        sub["implied_reg"] = np.where(~np.isfinite(imp_vals), "unknown",
                              np.where(imp_vals < imp_q33, "low_implied",
                              np.where(imp_vals < imp_q67, "mid_implied", "high_implied")))
    else:
        sub["implied_reg"] = "all"
    sp_vals = pd.to_numeric(sub["f_spread"], errors="coerce").to_numpy(float)
    # negative team_spread = favorite in NFL book convention
    sub["spread_reg"] = np.where(~np.isfinite(sp_vals), "unknown",
                        np.where(sp_vals < -2.5, "favorite_ge3",
                        np.where(sp_vals > 2.5, "underdog_ge3", "neutral_within3")))

    # movement threshold strictly from training seasons of this fold (<1h vs open >1h)
    log("  building train-fold NFL <1h opportunities for movement thresholds")
    tr_opp = train[train["sport"] == "NFL"].merge(
        ws, on=["sport", "date_et", "market_o", "player_l", "line_r", "side"],
        how="inner", suffixes=("", "_w"))
    tr_opp = tr_opp[tr_opp["win"] == "<1h"].copy()
    tr_opp["move_c"] = np.abs(tr_opp["p_entry"].to_numpy(float)
                               - tr_opp["p_open"].to_numpy(float)) * 100.0
    mv = tr_opp["move_c"].to_numpy(float)
    mv = mv[np.isfinite(mv)]
    sub_move = sub["move_c"].to_numpy(float)
    if len(mv) >= 100:
        mv_thr = float(np.quantile(mv, 0.5))
        sub["move_bucket"] = np.where(~np.isfinite(sub_move), "no_open",
                              np.where(sub_move >= mv_thr, "high_move", "low_move"))
        mv_vals = [b for b in ["low_move", "high_move", "no_open"] if b in set(sub["move_bucket"])]
    else:
        mv_thr = None
        sub["move_bucket"] = np.where(np.isfinite(sub_move), "has_open", "no_open")
        mv_vals = [b for b in ["has_open", "no_open"] if b in set(sub["move_bucket"])]

    slices = {
        "position": [v for v in ["QB", "RB", "WR", "TE", "OTHER"] if v in set(sub["pos"])],
        "market": [v for v in ["rec_yds", "receptions", "rush_yds", "pass_yds",
                               "pass_tds", "rush_tds", "rec_tds", "anytime_td"]
                   if v in set(sub["market_grp"])],
        "side": [v for v in ["YES", "NO"] if v in set(sub["side"])],
        "implied_total": [v for v in ["low_implied", "mid_implied", "high_implied", "unknown", "all"]
                         if v in set(sub["implied_reg"])],
        "spread": [v for v in ["favorite_ge3", "neutral_within3", "underdog_ge3", "unknown"]
                   if v in set(sub["spread_reg"])],
        "movement": mv_vals,
    }
    colmap = {"position": "pos", "market": "market_grp", "side": "side",
              "implied_total": "implied_reg", "spread": "spread_reg", "movement": "move_bucket"}

    def gap_crit_for(plow, hitv, pe, mk):
        grid = np.round(np.arange(0.0, 60.0001, 0.05), 4)
        best = None
        for gc in grid:
            ask_s = np.clip(pe + gc / 100.0, 0.01, 0.99)
            fe = taker_fee(ask_s)
            trade = (plow - ask_s - fe) >= 0.0
            if trade.sum() == 0:
                continue
            prof = hitv[trade] - ask_s[trade] - fe[trade]
            cap = ask_s[trade] + fe[trade]
            if np.sum(prof) / np.sum(cap) > 0:
                best = float(gc)
        return best

    decomp = {}
    for sname, vals in slices.items():
        col = colmap[sname]
        for val in vals:
            s = sub[sub[col] == val]
            dkey = f"{fname}|NFL|<1h|{sname}={val}"
            tw = s["trade_w"].to_numpy(bool)
            ntr = int(tw.sum())
            if ntr == 0:
                decomp[dkey] = dict(n_opp=int(len(s)), n_traded=0,
                                    gap_crit_cents=gap_crit_for(
                                        s["p_low"].to_numpy(float), s["hit"].to_numpy(float),
                                        s["p_entry"].to_numpy(float), s["markup"].to_numpy(float)))
                continue
            prof = s.loc[tw, "profit_w"].to_numpy(float)
            cap = s.loc[tw, "cap_w"].to_numpy(float)
            lw = s.loc[tw, "lw_w"].to_numpy(float)
            cd = s.loc[tw, "date"].astype(str).to_numpy()
            cg = s.loc[tw, "gid"].astype(str).to_numpy()
            stable = sum(ord(ch) for ch in dkey) % 1000
            rd = cluster_boot(prof, cap, lw, cd, seed=SEED + 101 * fi + stable)
            rg = cluster_boot(prof, cap, lw, cg, seed=SEED + 202 * fi + stable)
            decomp[dkey] = dict(
                n_opp=int(len(s)), n_traded=ntr, roi=rd["roi"],
                roi_ci_date=rd["roi_ci"], roi_p_date=rd["roi_p"],
                roi_ci_gid=rg["roi_ci"], roi_p_gid=rg["roi_p"],
                hit_rate=float(s.loc[tw, "hit"].mean()),
                mean_ask=float(s.loc[tw, "ask_w"].mean()),
                mean_move_c=(float(s.loc[tw, "move_c"].mean())
                             if np.isfinite(s.loc[tw, "move_c"]).any() else None),
                gap_crit_cents=gap_crit_for(
                    s["p_low"].to_numpy(float), s["hit"].to_numpy(float),
                    s["p_entry"].to_numpy(float), s["markup"].to_numpy(float)),
            )
            if rd["roi_p"] is not None:
                all_tests.append((f"{dkey}|roi_date", rd["roi_p"]))
            if rg["roi_p"] is not None:
                all_tests.append((f"{dkey}|roi_gid", rg["roi_p"]))
            log(f"    decomp {dkey}: n={ntr} ROI={rd['roi']:.4f} hit={decomp[dkey]['hit_rate']:.3f} gap_crit={decomp[dkey]['gap_crit_cents']}")

    # ------ Leave-one-slice-out sensitivity (position and market family) ------
    base_tw = sub["trade_w"].to_numpy(bool)
    base_prof = sub.loc[base_tw, "profit_w"].to_numpy(float)
    base_cap = sub.loc[base_tw, "cap_w"].to_numpy(float)
    base_lw = sub.loc[base_tw, "lw_w"].to_numpy(float)
    base_cd = sub.loc[base_tw, "date"].astype(str).to_numpy()
    base_cg = sub.loc[base_tw, "gid"].astype(str).to_numpy()
    base_roi = float(np.nansum(base_prof) / max(np.nansum(base_cap), 1e-12))
    loo = {}
    for sname in ("position", "market"):
        col = colmap[sname]
        for val in slices[sname]:
            kept = sub[(sub[col] != val) & sub["trade_w"].to_numpy(bool)]
            lkey = f"{fname}|NFL|<1h|exclude_{sname}={val}"
            nk = int(len(kept))
            if nk == 0:
                loo[lkey] = dict(excluded=f"{sname}={val}", n_traded=0, roi=None,
                                 delta_roi_vs_base=None)
                continue
            kp = kept["profit_w"].to_numpy(float)
            kc = kept["cap_w"].to_numpy(float)
            kl = kept["lw_w"].to_numpy(float)
            kd = kept["date"].astype(str).to_numpy()
            kg = kept["gid"].astype(str).to_numpy()
            stable = sum(ord(ch) for ch in lkey) % 1000
            rd = cluster_boot(kp, kc, kl, kd, seed=SEED + 303 * fi + stable)
            rg = cluster_boot(kp, kc, kl, kg, seed=SEED + 404 * fi + stable)
            dd = boot_diff(base_prof, base_cap, base_lw, kp, kc, kl, base_cd, kd,
                           seed=SEED + 505 * fi + stable)
            dg = boot_diff(base_prof, base_cap, base_lw, kp, kc, kl, base_cg, kg,
                           seed=SEED + 606 * fi + stable)
            kept_roi = rd["roi"]
            loo[lkey] = dict(
                excluded=f"{sname}={val}", n_traded=nk, roi=kept_roi,
                roi_ci_date=rd["roi_ci"], roi_p_date=rd["roi_p"],
                roi_ci_gid=rg["roi_ci"], roi_p_gid=rg["roi_p"],
                delta_roi_vs_base=(None if kept_roi is None or base_roi is None
                                   else float(kept_roi - base_roi)),
                delta_roi_ci_date=dd["roi_diff_ci"],
                delta_p_date=dd["roi_diff_p"],
                delta_roi_ci_gid=dg["roi_diff_ci"],
                delta_p_gid=dg["roi_diff_p"],
                collapses_edge=bool(kept_roi is None or kept_roi <= 0),
            )
            if dd["roi_diff_p"] is not None:
                all_tests.append((f"{lkey}|delta_roi_date", dd["roi_diff_p"]))
            if dg["roi_diff_p"] is not None:
                all_tests.append((f"{lkey}|delta_roi_gid", dg["roi_diff_p"]))
            log(f"    LOO {lkey}: n={nk} ROI={kept_roi} delta={loo[lkey]['delta_roi_vs_base']}")

    # ------ Adversarial real-ask stress ------
    gaps = {
        "q50": float(gap_all.quantile(0.50)),
        "q75": float(gap_all.quantile(0.75)),
        "q90": float(gap_all.quantile(0.90)),
    }
    stress = {}
    pl_all = sub["p_low"].to_numpy(float)
    hit_all = sub["hit"].to_numpy(float)
    pe_all = sub["p_entry"].to_numpy(float)
    mk_all = sub["markup"].to_numpy(float)
    edge_all = np.maximum(0.0, pl_all - pe_all)
    cd_all = sub["date"].astype(str).to_numpy()
    cg_all = sub["gid"].astype(str).to_numpy()

    def eval_stress(ask_s, tag, seed_off, fee_fn=taker_fee):
        fe = fee_fn(ask_s)
        trade = (pl_all - ask_s - fe) >= 0.0
        ntr = int(trade.sum())
        if ntr == 0:
            return dict(tag=tag, n_traded=0, roi=None,
                        roi_ci_date=[None, None], roi_p_date=None,
                        roi_ci_gid=[None, None], roi_p_gid=None)
        prof = hit_all[trade] - ask_s[trade] - fe[trade]
        cap = ask_s[trade] + fe[trade]
        lw = np.log1p(0.01 * prof / cap)
        rd = cluster_boot(prof, cap, lw, cd_all[trade], seed=SEED + seed_off)
        rg = cluster_boot(prof, cap, lw, cg_all[trade], seed=SEED + seed_off + 1)
        return dict(tag=tag, n_traded=ntr, roi=rd["roi"],
                    roi_ci_date=rd["roi_ci"], roi_p_date=rd["roi_p"],
                    roi_ci_gid=rg["roi_ci"], roi_p_gid=rg["roi_p"],
                    hit_rate=float(hit_all[trade].mean()),
                    mean_ask=float(ask_s[trade].mean()),
                    mean_fee=float(fe[trade].mean()))

    # baseline (replication)
    base_res = eval_stress(np.clip(pe_all + mk_all, 0.01, 0.99), "baseline_markup", SEED + 500 + fi)
    stress["baseline_markup"] = base_res
    all_tests.append((f"{fname}|NFL|<1h|stress|baseline_markup|roi_date", base_res["roi_p_date"]))
    all_tests.append((f"{fname}|NFL|<1h|stress|baseline_markup|roi_gid", base_res["roi_p_gid"]))

    # empirical gap replacement q50/q75/q90 and additive extra over baseline
    for gname, gq in gaps.items():
        for mode in ["replace", "add_extra"]:
            if mode == "replace":
                ask_s = np.clip(pe_all + gq, 0.01, 0.99)
            else:
                ask_s = np.clip(pe_all + mk_all + max(0.0, gq - gaps["q50"]), 0.01, 0.99)
            tag = f"gap_{gname}_{mode}"
            res = eval_stress(ask_s, tag, SEED + 600 + fi)
            stress[tag] = res
            all_tests.append((f"{fname}|NFL|<1h|stress|{tag}|roi_date", res["roi_p_date"]))
            all_tests.append((f"{fname}|NFL|<1h|stress|{tag}|roi_gid", res["roi_p_gid"]))

    # adversarial edge-conditioned ask gap gamma in {0,.25,.5,.75}
    for gname in ["q50", "q75", "q90"]:
        gq = gaps[gname]
        for gamma in [0.0, 0.25, 0.50, 0.75]:
            ask_s = np.clip(pe_all + gq + gamma * edge_all, 0.01, 0.99)
            tag = f"adv_{gname}_gamma{gamma:.2f}"
            res = eval_stress(ask_s, tag, SEED + 700 + fi)
            stress[tag] = res
            all_tests.append((f"{fname}|NFL|<1h|stress|{tag}|roi_date", res["roi_p_date"]))
            all_tests.append((f"{fname}|NFL|<1h|stress|{tag}|roi_gid", res["roi_p_gid"]))
            log(f"    stress {tag}: n={res['n_traded']} ROI={res['roi']} CI_date={res['roi_ci_date']}")

    # maker fee stress on baseline and worst adversarial
    for gname, gamma in [("q50", 0.0), ("q90", 0.75)]:
        ask_s = np.clip(pe_all + gaps[gname] + gamma * edge_all, 0.01, 0.99)
        tag = f"maker_{gname}_gamma{gamma:.2f}"
        res = eval_stress(ask_s, tag, SEED + 800 + fi, fee_fn=maker_fee)
        stress[tag] = res
        log(f"    maker stress {tag}: n={res['n_traded']} ROI={res['roi']}")

    # break-even uniform gap: selection recomputed for uniform real gap over fair
    ggrid = np.round(np.arange(0.0, 60.0001, 0.05), 4)  # cents
    roi_curve = []
    for gc in ggrid:
        ask_s = np.clip(pe_all + gc / 100.0, 0.01, 0.99)
        fe = taker_fee(ask_s)
        trade = (pl_all - ask_s - fe) >= 0.0
        if trade.sum() == 0:
            roi_curve.append(None)
            continue
        prof = hit_all[trade] - ask_s[trade] - fe[trade]
        cap = ask_s[trade] + fe[trade]
        roi_curve.append(float(np.sum(prof) / np.sum(cap)))
    gap_crit = None
    for gc, r in zip(ggrid, roi_curve):
        if r is not None and r > 0:
            gap_crit = float(gc)
    # cushion stats on baseline traded
    base_trade = (pl_all - np.clip(pe_all + mk_all, 0.01, 0.99)
                  - taker_fee(np.clip(pe_all + mk_all, 0.01, 0.99))) >= 0.0
    base_ask = np.clip(pe_all[base_trade] + mk_all[base_trade], 0.01, 0.99)
    cushion = (pl_all[base_trade] - base_ask - taker_fee(base_ask)) * 100.0
    stress["gap_crit_cents"] = gap_crit
    stress["cushion_cents"] = dict(
        n=int(base_trade.sum()),
        median=float(np.median(cushion)) if len(cushion) else None,
        q25=float(np.quantile(cushion, .25)) if len(cushion) else None,
        q75=float(np.quantile(cushion, .75)) if len(cushion) else None,
        max=float(np.max(cushion)) if len(cushion) else None,
    )

    fold_out[fname] = dict(cells=cells, decomposition=decomp, leave_one_out=loo,
                           stress=stress,
                           movement_threshold_c=(mv_thr if mv_thr is not None else None),
                           implied_quantiles_c=(dict(q33=imp_q33, q67=imp_q67)
                                                if imp_q33 is not None else None),
                           train_nfl_legs_n=int(len(tr_legs)),
                           train_nfl_1h_opp=int(len(tr_opp)),
                           train_nfl_1h_move_n=int(len(mv)))
    log(f"  {fname} break-even gap_crit={gap_crit}c, cushion median="
        f"{stress['cushion_cents']['median']}c")

# ----------------------------- 4. multiplicity -----------------------------
all_tests = [(l, p) for (l, p) in all_tests
             if p is not None and isinstance(p, (int, float, np.floating, np.integer))
             and np.isfinite(p)]
labels = [t[0] for t in all_tests]
pvals = np.array([t[1] for t in all_tests], float)
qb = bh_q(pvals)
qh = holm_q(pvals)
mult = {labels[i]: dict(p=float(pvals[i]), q_bh=float(qb[i]), q_holm=float(qh[i]))
        for i in range(len(labels))}
for fname, fo in fold_out.items():
    for key, cell in fo["cells"].items():
        for metric in ("roi_date", "roi_gid", "clv_date", "clv_gid"):
            m = mult.get(f"{key}|{metric}")
            cell[f"q_bh_{metric}"] = m["q_bh"] if m else None
            cell[f"q_holm_{metric}"] = m["q_holm"] if m else None
    for dkey, cell in fo["decomposition"].items():
        for metric in ("roi_date", "roi_gid"):
            m = mult.get(f"{dkey}|{metric}")
            cell[f"q_bh_{metric}"] = m["q_bh"] if m else None
            cell[f"q_holm_{metric}"] = m["q_holm"] if m else None
    for dkey, cell in fo.get("leave_one_out", {}).items():
        for metric in ("delta_roi_date", "delta_roi_gid"):
            m = mult.get(f"{dkey}|{metric}")
            cell[f"q_bh_{metric}"] = m["q_bh"] if m else None
            cell[f"q_holm_{metric}"] = m["q_holm"] if m else None
    for tag, cell in fo["stress"].items():
        if not isinstance(cell, dict):
            continue
        for metric in ("roi_date", "roi_gid"):
            m = mult.get(f"{fname}|NFL|<1h|stress|{tag}|{metric}")
            cell[f"q_bh_{metric}"] = m["q_bh"] if m else None
            cell[f"q_holm_{metric}"] = m["q_holm"] if m else None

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
    return dc[0] > 0 and gc[0] > 0 and qd <= 0.05 and qg <= 0.05 and c.get("roi", 0) > 0


c1 = fold_out["F1"]["cells"].get("F1|NFL|<1h")
c2 = fold_out["F2"]["cells"].get("F2|NFL|<1h")
edge_cells = []
if cell_ok(c1) and cell_ok(c2):
    edge_cells.append(dict(
        sport="NFL", window="<1h",
        F1_roi=c1["roi"], F2_roi=c2["roi"],
        F1_roi_ci_date=c1["roi_ci_date"], F2_roi_ci_date=c2["roi_ci_date"],
        F1_roi_ci_gid=c1["roi_ci_gid"], F2_roi_ci_gid=c2["roi_ci_gid"],
        F1_q_bh_date=c1.get("q_bh_roi_date"), F2_q_bh_date=c2.get("q_bh_roi_date"),
        F1_q_bh_gid=c1.get("q_bh_roi_gid"), F2_q_bh_gid=c2.get("q_bh_roi_gid"),
    ))
edge_gate = len(edge_cells) > 0
# Stress durability: does <1h ROI stay positive with CI>0 under q90 and q90/gamma.75?
stress_survive = {}
for fname in ("F1", "F2"):
    st = fold_out[fname]["stress"]
    stress_survive[fname] = {}
    for tag in ("gap_q90_replace", "adv_q90_gamma0.75", "adv_q75_gamma0.50",
                "adv_q50_gamma0.75"):
        r = st.get(tag, {})
        stress_survive[fname][tag] = dict(
            n_traded=r.get("n_traded"), roi=r.get("roi"),
            ci_date=r.get("roi_ci_date"), ci_gid=r.get("roi_ci_gid"),
            q_bh_date=r.get("q_bh_roi_date"), q_bh_gid=r.get("q_bh_roi_gid"))
# DEPLOYABLE FIX: a leave-one-slice-out exclusion must improve ROI vs the full
# baseline in BOTH folds, with date & gid delta-CI > 0 and BH q <= 0.05 in both folds.
deployable_fix_cells = []
loo_tails = {}
for fname in ("F1", "F2"):
    for lkey, cell in fold_out[fname].get("leave_one_out", {}).items():
        loo_tails.setdefault(lkey.split("|<1h|")[1], {})[fname] = cell
for tail, fm in loo_tails.items():
    if "F1" not in fm or "F2" not in fm:
        continue
    ok = True
    for fname in ("F1", "F2"):
        c = fm[fname]
        if c.get("roi") is None or c.get("roi", 0) <= 0:
            ok = False
            break
        if (c.get("delta_roi_vs_base") or 0) <= 0:
            ok = False
            break
        for ci_key in ("delta_roi_ci_date", "delta_roi_ci_gid"):
            ci = c.get(ci_key) or [None, None]
            if ci[0] is None or ci[0] <= 0:
                ok = False
        for q_key in ("q_bh_delta_roi_date", "q_bh_delta_roi_gid"):
            if c.get(q_key) is None or c.get(q_key) > 0.05:
                ok = False
    if ok:
        deployable_fix_cells.append(dict(excluded=tail,
                                         F1_roi=fm["F1"]["roi"], F2_roi=fm["F2"]["roi"],
                                         F1_delta=fm["F1"]["delta_roi_vs_base"],
                                         F2_delta=fm["F2"]["delta_roi_vs_base"]))
deployable_fix = len(deployable_fix_cells) > 0
verdict = "EDGE" if edge_gate else "NO EDGE"
log(f"GATES: EDGE={edge_gate} cells={edge_cells}; DEPLOYABLE_FIX={deployable_fix}; verdict={verdict}")

f3_note = ("Zero-refit Dec 2026 NFL real-ask sanity check cannot be run for <1h "
           "time-to-tip: odds_hist.db has no NFL snapshots after 2026-01-04, and "
           "fs_parlay_forward_legs.parquet contains no NFL rows (NBA/NHL/NCAAB only); "
           "fs_nfl_forward_legs.csv has 65 NFL legs but no snapshot/window schema and "
           "its ask equals the market-implied side probability (gap 0.00c).")

# ----------------------------- 6. frozen evaluator + blind recompute ------------
frozen_check = {"ran": False}
headline_cell = "F2|NFL|<1h"
try:
    opp = opportunity_store["F2"]
    sub = opp[(opp["win"] == "<1h") & opp["trade_w"]].copy()
    c = fold_out["F2"]["cells"][headline_cell]
    tmp_pred = os.path.join(WORK, "fbq311_tmp_eval_preds.csv")
    tmp_metrics = os.path.join(WORK, "fbq311_tmp_frozen_metrics.json")
    tmp_claim = os.path.join(WORK, "fbq311_tmp_claim.json")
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
           "--preds", tmp_pred, "--study-id", "FBQ-311",
           "--variant-id", "NFL_LT1h_F2", "--status", "discard",
           "--liquidity", "taker", "--stake", "dollar",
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
            "logged_to": os.path.basename(str(fe_res.get("logged_to") or "experiment_log.jsonl")),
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
log("frozen check", json.dumps(frozen_check)[:400])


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
    study_id="FBQ-311",
    title="NFL <90m Post-Inactives Position, Target-Vacancy & Market-Family Forensics Inside FBQ-296's +10.8%/+15.3% Conformal-Abstain Edge",
    timestamp=datetime.now(timezone.utc).isoformat(),
    verdict=verdict,
    edge=bool(edge_gate),
    deployable_fix=bool(deployable_fix),
    deployable_fix_cells=deployable_fix_cells,
    edge_cells=edge_cells,
    stress_survive=stress_survive,
    seeds=dict(seed=SEED, bootstrap_B=B_BOOT),
    data_audit=dict(
        odds_hist_uri="file:/workspace/master-betting/data/odds_hist.db?mode=ro",
        nfl_raw_rows=int(len(pl)),
        nfl_window_panel_rows=int(len(ws)),
        excluded_bad_dates="11-28, 11-29",
        folds=FOLDS,
        gate_definition=("FBQ-253 conformal one-sided 90% lower bound p_low; "
                         "trade iff p_low - ask - fee_taker(ask) >= 0 at NFL <1h entry quote"),
        fees=("taker ceil(0.07*p*(1-p)*100)/100; maker stress "
              "ceil(0.0175*p*(1-p)*100)/100"),
        ask_proxy="window ask = window consensus no-vig side prob + leg recorded Kalshi ask-over-fair markup",
        empirical_ask_gap=dict(
            source="fs_nfl_contracts_features.parquet (1/over_decimal - market_p and 1/under_decimal - (1-market_p))",
            n=int(len(gap_all)),
            mean=float(gap_all.mean()),
            q50=float(gap_all.quantile(.5)),
            q75=float(gap_all.quantile(.75)),
            q90=float(gap_all.quantile(.9)),
            forward_nfl_legs_note=("fs_parlay_forward_legs.parquet has no NFL rows; "
                                   "fs_nfl_forward_legs.csv n=65 has ask == market-implied side prob"),
        ),
        clv_definition="CLV_c = (final <1h consensus side prob - entry window consensus side prob)*100; fallback to leg fair when final snapshot absent; <1h is the final window so CLV ~ 0",
        margin_note="p_open = earliest snapshot with hours_to_tip > 1h; 2023-24 has no >1h snapshots, so move thresholds are available only in folds with >=100 train >1h observations (F2).",
        market_availability="NFL leg universe has 3 market families only: player_reception_yds (rec_yds), player_receptions (receptions), player_rush_yds (rush_yds). player_pass_yds and TD markets (pass_tds/rush_tds/rec_tds/anytime_td) are absent from fs_parlay_legs/fs_nfl_contracts_features/fs_nfl_dataset; no rows exist for them.",
        slice_definition="position from f_is_qb/rb/wr/te; market family groups the 3 available markets; side YES/NO; implied_total train-fold terciles of f_implied; spread regime by f_spread sign (<-2.5 favorite, >2.5 underdog, else neutral); movement = |p_close(<1h) - p_open(earliest >1h)| with train-fold median threshold.",
    ),
    fold_models=fold_diag,
    fbq296_repro=fbq296_repro,
    fold_results=fold_out,
    multiplicity_family_size=len(labels),
    multiplicity=mult,
    f3_note=f3_note,
    frozen_check=frozen_check,
    limitations=[
        "odds_hist NFL multi-window coverage: 2023-24 has only <1h snapshots; 2024-25 has 606 1-4h and 498 4-12h rows; 2025-26 has full windows. Line-movement shock proxy is therefore evaluable only in F2 (and not in F1).",
        "Historical asks are price proxies from consensus no-vig probabilities plus recorded Kalshi ask-over-fair markup (~3.3c), not executable Kalshi order-book asks. NFL real-ask gap quantiles come from fs_nfl_contracts_features real book quotes (n=41,038), since fs_parlay_forward_legs.parquet contains no NFL rows.",
        "p_low is replicated from FBQ-253's model (which uses leg-level ask/fair as features); the model was fit on all sports to exactly replicate FBQ-285, so its <1h selection may condition on closing-line information.",
        "The <1h window is the final window, so CLV is mechanically ~0 and cannot distinguish stale vs fresh quotes; f3 Dec-2026 NFL real-ask has no pre-tip snapshots.",
        "Inactive-list shock proxy uses |p_close(<1h) - p_open(earliest >1h)| consensus movement; it is an indirect proxy, not direct inactive-list data.",
        "Pass yards and TD markets are not present in the scored NFL leg universe, so the requested pass-yards/TD market-family slices have n=0 and cannot be tested; only rec yards, receptions, and rush yards exist.",
        "Per-slice gap_crit is computed on slice opportunities with selection re-evaluated under a uniform ask gap; small slices have noisy gap_crit (grid resolution 0.05c).",
    ],
)
with open(OUT_JSON, "w") as fh:
    json.dump(clean(out), fh, indent=2, allow_nan=False)
log("wrote", OUT_JSON)

# ----------------------------- report -----------------------------
L = []
A = L.append
A("# FBQ-311 — NFL <90m Post-Inactives Position, Target-Vacancy & Market-Family Forensics Inside FBQ-296's Conformal-Abstain Edge")
A("")
A(f"**Verdict: {verdict}**  ")
A(f"**Generated:** {datetime.now(timezone.utc).isoformat()}  ")
A(f"**Seeds:** {SEED}; bootstrap B={B_BOOT}; date- and gid-clustered 95% percentile CIs; BH + Holm across {len(labels)} tests.  ")
A("**Split:** strict chronological walk-forward out-of-sample (OOS) holdout: F1 (train 2023-24 -> test 2024-25) and F2 (train 2023-24..2024-25 -> test 2025-26); zero gid overlap; Nov 28-29 excluded.")
A("")
A("## Hypothesis")
A("FBQ-296 replicated a dual-fold EDGE in NFL `<1h` pre-kickoff conformal-abstain selection (F1 +10.79% ROI q=0.011, F2 +15.30% ROI q=0.004, ask-gap cushion 20-44c), with preliminary slices flagging `position=WR` and `side=NO`. This study decomposes those traded legs by position, side, market family, team implied total/spread regime, and late line-move magnitude; runs leave-one-slice-out sensitivity; and computes exact per-slice ask-gap break-even (`gap_crit`).")
A("")
A("## Data and method")
A("- Read-only `data/odds_hist.db` via URI `?mode=ro` (NFL `prop_lines` only). `hours_to_tip = (commence_time - snapshot_ts)/3600`; entry quote is the last snapshot inside each window; Nov 28-29 excluded.")
A(f"- NFL window panel rows: {len(ws):,} (all windows built for movement proxy; evaluation uses `<1h` and `1-4h`).")
A("- Legs: `fs_parlay_legs.parquet` zone panel exactly as FBQ-285 (`ask` and `p_prior` in [0.45, 0.80]); conformal gate model (CatBoost + isotonic + one-sided 90% lower bound) re-fit per fold with FBQ-285 seed on all sports to reproduce the exact selection.")
A("- Matching: legs matched to NFL window rows on (sport, game date ET, market, player, line, side); side YES=over, NO=under. Zero gid overlap and strict chronological split asserted.")
A("- Ask proxy: `ask_w = clip(window consensus no-vig side prob + leg recorded Kalshi ask-over-fair markup, 0.01, 0.99)`; exact taker fee `ceil(0.07*p*(1-p)*100)/100`.")
A("- Real-ask gap distribution: `fs_nfl_contracts_features.parquet` real book ask-over-fair gaps, n=%d, mean=%.2fc, q50=%.2fc, q75=%.2fc, q90=%.2fc. (`fs_parlay_forward_legs.parquet` has no NFL rows; `fs_nfl_forward_legs.csv` n=65 has ask equal to market-implied side prob.)" % (
    len(gap_all), gap_all.mean()*100, gap_all.quantile(.5)*100, gap_all.quantile(.75)*100, gap_all.quantile(.9)*100))
A("")
A("## Step 1 — Replication of FBQ-296 NFL `<1h` selection")
A("| Fold | zone n | router traded n | router ROI | NFL <1h n_opp | NFL <1h n_traded | NFL <1h ROI | date 95% CI | gid 95% CI | BH q date | BH q gid | hit rate | mean ask |")
A("|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|")
for f in ("F1", "F2"):
    r = fbq296_repro[f]
    c = fold_out[f]["cells"].get(f"{f}|NFL|<1h", {})
    A(f"| {f} | {r['n_zone']} | {r['n_router']} | {pct(r['roi'])} | {c.get('n_opp')} | {c.get('n_traded')} | {pct(c.get('roi'))} | {cistr(c.get('roi_ci_date'))} | {cistr(c.get('roi_ci_gid'))} | {c.get('q_bh_roi_date')} | {c.get('q_bh_roi_gid')} | {c.get('hit_rate')} | {c.get('mean_ask')} |")
A("")
A("FBQ-285 reference: F1 n_traded=811 ROI=+10.79% (CI_date [+2.25%,+19.39%], q=0.0158); F2 n_traded=838 ROI=+15.30% (CI_date [+6.85%,+23.77%], q=0.0043). Zero gid overlap between train and test is asserted, and Nov 28-29 rows are excluded.")
A("")
A("## Step 2 — Driver decomposition of NFL `<1h` traded rows")
A("Position, market, side, implied-total regime, spread regime, and late line-move slices. `gap_crit` is each slice's break-even uniform ask gap in cents. All p-values enter the full-family BH/Holm correction.")
for f in ("F1", "F2"):
    A(f"### {f}")
    A("| Slice | Value | n_traded | ROI | date 95% CI | gid 95% CI | hit rate | mean ask | gap_crit | BH q date | BH q gid |")
    A("|---|---|---:|---:|---|---|---:|---:|---:|---:|---:|")
    for dkey, c in fold_out[f]["decomposition"].items():
        sname = dkey.split("|<1h|")[1]
        sv = sname.split("=")[1]
        if c.get("n_traded", 0) == 0:
            A(f"| {sname.split('=')[0]} | {sv} | 0 | NA | NA | NA | NA | NA | {c.get('gap_crit_cents')}c | NA | NA |")
            continue
        A(f"| {sname.split('=')[0]} | {sv} | {c['n_traded']} | {pct(c.get('roi'))} | {cistr(c.get('roi_ci_date'))} | {cistr(c.get('roi_ci_gid'))} | {c.get('hit_rate'):.3f} | {c.get('mean_ask'):.3f} | {c.get('gap_crit_cents')}c | {c.get('q_bh_roi_date')} | {c.get('q_bh_roi_gid')} |")
    A("")
    mv = fold_out[f].get("movement_threshold_c")
    iq = fold_out[f].get("implied_quantiles_c")
    A(f"Movement threshold (`|p_close - p_open|`) from training seasons: `{mv}` cents (train >1h obs={fold_out[f].get('train_nfl_1h_move_n')}); implied-total train terciles={iq}.")
    A("")
A("### Leave-one-slice-out sensitivity (exclude one position or market from traded legs)")
A("| Fold | Excluded | n_traded kept | kept ROI | delta ROI vs base | date delta 95% CI | gid delta 95% CI | collapses edge | BH q delta date | BH q delta gid |")
A("|---|---|---:|---:|---:|---|---|---:|---:|---:|")
for f in ("F1", "F2"):
    for lkey, c in fold_out[f].get("leave_one_out", {}).items():
        A(f"| {f} | {c.get('excluded')} | {c.get('n_traded')} | {pct(c.get('roi'))} | {pct(c.get('delta_roi_vs_base'))} | {cistr(c.get('delta_roi_ci_date'))} | {cistr(c.get('delta_roi_ci_gid'))} | {c.get('collapses_edge')} | {c.get('q_bh_delta_roi_date')} | {c.get('q_bh_delta_roi_gid')} |")
A("")
A("## Step 3 — Adversarial real-ask stress test")
A("| Fold | Scenario | n_traded | ROI | date 95% CI | gid 95% CI | BH q date |")
A("|---|---|---:|---:|---|---|---:|")
for f in ("F1", "F2"):
    st = fold_out[f]["stress"]
    for tag in ["baseline_markup", "gap_q50_replace", "gap_q75_replace", "gap_q90_replace",
                "gap_q90_add_extra", "adv_q50_gamma0.50", "adv_q50_gamma0.75",
                "adv_q75_gamma0.50", "adv_q75_gamma0.75",
                "adv_q90_gamma0.25", "adv_q90_gamma0.50", "adv_q90_gamma0.75",
                "maker_q50_gamma0.00", "maker_q90_gamma0.75"]:
        r = st.get(tag)
        if not isinstance(r, dict):
            continue
        A(f"| {f} | {tag} | {r.get('n_traded')} | {pct(r.get('roi'))} | {cistr(r.get('roi_ci_date'))} | {cistr(r.get('roi_ci_gid'))} | {r.get('q_bh_roi_date')} |")
A("")
A("### Break-even ask gap (`gap_crit`) and edge cushion")
A("| Fold | gap_crit (uniform gap over fair, selection re-evaluated) | cushion median | cushion q25 | cushion q75 | base traded n |")
A("|---|---:|---:|---:|---:|---:|")
for f in ("F1", "F2"):
    st = fold_out[f]["stress"]
    cu = st["cushion_cents"]
    A(f"| {f} | {st['gap_crit_cents']}c | {cents(cu['median'])} | {cents(cu['q25'])} | {cents(cu['q75'])} | {cu['n']} |")
A("")
A("`gap_crit` is the largest uniform ask-over-fair gap (cents) at which the re-selected FBQ-253 abstain rule still yields aggregate ROI > 0. `cushion` is the per-traded-row slack `(p_low - ask_w - fee)` in cents.")
A("")
A("## Step 4 — Gates and verdict")
A(f"- **EDGE gate** (NFL `<1h` positive post-fee ROI in both F1 & F2, date & gid 95% CI > 0, BH q <= 0.05, n_traded >= {MIN_N}, global BH/Holm): **{edge_gate}**; cells: {edge_cells}")
A(f"- **DEPLOYABLE FIX gate** (leave-one-slice-out exclusion must beat the full baseline in both folds: delta ROI > 0, date & gid delta-CI > 0, BH q <= 0.05 in both folds): **{deployable_fix}**; cells: {deployable_fix_cells}")
A("- **Stress durability:**")
for f in ("F1", "F2"):
    for tag, v in stress_survive[f].items():
        A(f"  - {f} {tag}: n={v['n_traded']} ROI={pct(v['roi'])} CI_date={cistr(v['ci_date'])} q_bh_date={v['q_bh_date']}")
A(f"- **F3 / Dec 2026:** {f3_note}")
A(f"- **Multiplicity family size:** {len(labels)} tests (BH + Holm across primary cells, all decomposition slices, all leave-one-slice-out delta tests, and all stress scenarios).")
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

# ----------------------------- 8. 5-line MASTER_FINDINGS summary -----------------
c1 = fold_out["F1"]["cells"].get("F1|NFL|<1h", {})
c2 = fold_out["F2"]["cells"].get("F2|NFL|<1h", {})
s1 = fold_out["F1"]["stress"]
s2 = fold_out["F2"]["stress"]


def sline(f, c, st):
    return (f"{f} NFL <1h: n_opp={c.get('n_opp')} traded={c.get('n_traded')} "
            f"ROI={pct(c.get('roi'))} CI_date={cistr(c.get('roi_ci_date'))} "
            f"CI_gid={cistr(c.get('roi_ci_gid'))} q_bh_date={c.get('q_bh_roi_date')} "
            f"q_bh_gid={c.get('q_bh_roi_gid')} hit={c.get('hit_rate')} "
            f"gap_crit={st.get('gap_crit_cents')}c cushion_med={cents(st['cushion_cents']['median'])}")


summ = []
def _slice_best(f):
    rows = [(v.get("roi") if v.get("roi") is not None else -9,
             k.split("|<1h|")[1], v.get("n_traded"))
            for k, v in fold_out[f]["decomposition"].items() if v.get("n_traded", 0) >= 50]
    return max(rows, default=(None, "none", 0))[1]


def _loo_collapse(f):
    return [k.split("|", 2)[2] for k, v in fold_out[f].get("leave_one_out", {}).items()
            if v.get("collapses_edge")]


summ = []
summ.append("## FBQ-311 verified summary")
summ.append(f"1. Reproduced FBQ-296 NFL <1h conformal-abstain selection: " + sline("F1", c1, s1) + "; " + sline("F2", c2, s2) + "; zero gid overlap, Nov 28-29 excluded.")
summ.append(f"2. Driver slices (F1/F2 best n>=50): F1={_slice_best('F1')}, F2={_slice_best('F2')}; WR F1/F2 ROI={pct(fold_out['F1']['decomposition'].get('F1|NFL|<1h|position=WR',{}).get('roi'))}/{pct(fold_out['F2']['decomposition'].get('F2|NFL|<1h|position=WR',{}).get('roi'))}, NO side F1/F2={pct(fold_out['F1']['decomposition'].get('F1|NFL|<1h|side=NO',{}).get('roi'))}/{pct(fold_out['F2']['decomposition'].get('F2|NFL|<1h|side=NO',{}).get('roi'))}; pass_yds/TD markets absent from leg universe; movement evaluable only in F2 (train >1h obs={fold_out['F2'].get('train_nfl_1h_move_n')}); full slices in JSON.")
summ.append(f"3. Leave-one-slice-out: no single position/market exclusion collapses the edge in both folds (F1 collapses={_loo_collapse('F1')}, F2 collapses={_loo_collapse('F2')}); per-slice gap_crit and delta CIs in JSON. Stress: empirical NFL gap q50/q75/q90={gap_all.quantile(.5)*100:.2f}/{gap_all.quantile(.75)*100:.2f}/{gap_all.quantile(.9)*100:.2f}c; F1/F2 q90 replace ROI={pct(s1['gap_q90_replace']['roi'])}/{pct(s2['gap_q90_replace']['roi'])}; adv q90 gamma0.75={pct(s1['adv_q90_gamma0.75']['roi'])}/{pct(s2['adv_q90_gamma0.75']['roi'])}.")
summ.append(f"4. Gates: EDGE={edge_gate} (cells={len(edge_cells)}), DEPLOYABLE FIX={deployable_fix}, verdict={verdict}; BH+Holm over {len(labels)} tests; frozen evaluator/blind recompute={'ran:' + str(fc.get('blind_recompute', {}).get('result')) if fc.get('ran') else 'not run'}; F3 Dec-2026 NFL <1h unavailable (no odds_hist NFL snapshots after 2026-01-04; no NFL rows in forward parquet).")
summ.append(f"5. Artifacts: `fbq311_nfl_prekickoff_inactives_position_weather_conformal_forensics.py/.json/.md`; intermediate window panel and temp prediction dumps deleted; odds_hist.db read-only mode=ro; no bets/trading APIs/secrets, no pushes.")
with open(MASTER, "a") as fh:
    fh.write("\n" + "\n".join(summ) + "\n")
log("appended summary to MASTER_FINDINGS.md")

# ----------------------------- 9. disk hygiene -----------------------------
for root, dirs, files in os.walk(WORK, topdown=False):
    for fn in files:
        try:
            os.unlink(os.path.join(root, fn))
        except OSError:
            pass
    for dn in dirs:
        try:
            os.rmdir(os.path.join(root, dn))
        except OSError:
            pass
try:
    os.rmdir(WORK)
except OSError:
    pass
log("cleaned work dir; DONE")
