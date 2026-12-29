#!/usr/bin/env python3
"""FBQ-297 — Pre-Tip Early-CLV Capture (>4h NBA/NHL) + Close-Window Exit/Scalp
Policy vs Hold-to-Settlement.

Read-only inputs:
  - data/odds_hist.db opened ONLY via URI file:...?mode=ro (uri=True)
  - fs_parlay_legs.parquet, fs_parlay_forward_legs.parquet
  - scored prior parquets for p_prior fallback

Builds a compact causal time-to-tip snapshot panel from odds_hist.db, replicates
the FBQ-285/FBQ-253 conformal one-sided abstain gate, then simulates 4 execution
policies across half-spreads s in {0,1,2,3,5}c and exact Kalshi taker/maker fees:
  (a) hold to settlement
  (b) unconditional pre-tip close-out at <1h
  (c) thresholded scalp (exit iff p_close - p_entry > tau_exit)
  (d) partial lock-in (recover original stake at <1h when move > tau; freeroll)

All intermediate work files are deleted before exit. No raw prediction dumps
are retained. No bets, no trading APIs, no credential reads, no git push.
"""
import json
import math
import os
import shutil
import sqlite3
import time
import warnings
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.stats import norm, poisson
from sklearn.isotonic import IsotonicRegression

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "fbq297_work")
DB = "/workspace/master-betting/data/odds_hist.db"
SEED = 20261223
B_BOOT = 1000
BAD_MD = {"11-28", "11-29"}
P_LO, P_HI = 0.45, 0.80
SPORTS = ["NBA", "NHL", "NFL"]
ENTRY_WINDOWS = [">12h", "4-12h"]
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
SPREAD_CENTS = [0, 1, 2, 3, 5]
FEE_REGIMES = ["taker-taker", "maker-taker", "maker-maker"]
THRESH_TAUS_C = [0.0, 3.0, 5.0]      # scalp exit thresholds in cents
LOCK_TAUS_C = [3.0]                  # partial lock-in thresholds in cents
MIN_N = 50
NOV28_29 = {"11-28", "11-29"}

OUT_JSON = os.path.join(HERE, "fbq297_early_clv_capture_pretip_scalp_exit_vs_hold_to_settlement.json")
OUT_MD = os.path.join(HERE, "fbq297_early_clv_capture_pretip_scalp_exit_vs_hold_to_settlement.md")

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


def fee_for(regime_side, p):
    return taker_fee(p) if regime_side == "taker" else maker_fee(p)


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


# ----------------------------- faster bootstrap helpers -----------------------------
def _cluster_sums(profit, cap, lw, clusters):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    nc = len(uniq)
    sp = np.bincount(codes, weights=np.asarray(profit, float), minlength=nc)
    sc = np.bincount(codes, weights=np.asarray(cap, float), minlength=nc)
    sl = np.bincount(codes, weights=np.asarray(lw, float), minlength=nc)
    sn = np.bincount(codes, weights=np.ones(len(codes)), minlength=nc)
    return np.column_stack([sp, sc, sl, sn]), nc, uniq


def cluster_boot(profit, cap, lw, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cap = np.asarray(cap, float)
    lw = np.asarray(lw, float)
    if len(profit) == 0 or np.nansum(cap) <= 0:
        return dict(roi=None, lw_mean=None, roi_ci=[None, None], lw_ci=[None, None],
                    roi_p=None, lw_p=None)
    cs, nc, _ = _cluster_sums(profit, cap, lw, clusters)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    sums = cs[idx].sum(axis=1)
    den = np.where(sums[:, 1] > 0, sums[:, 1], np.nan)
    roi_b = sums[:, 0] / den
    lw_b = sums[:, 2] / np.maximum(sums[:, 3], 1.0)
    return dict(
        roi=float(np.nansum(profit) / np.nansum(cap)),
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
    cs, nc, _ = _cluster_sums(values, np.ones(len(values)), np.zeros(len(values)), clusters)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    sums = cs[idx].sum(axis=1)
    mean_b = sums[:, 0] / np.maximum(sums[:, 3], 1.0)
    return dict(
        mean=float(np.mean(values)),
        ci=[float(np.nanpercentile(mean_b, 2.5)), float(np.nanpercentile(mean_b, 97.5))],
        p=float((1 + np.sum(mean_b <= 0)) / (B + 1)),
    )


def boot_diff(profit_a, cap_a, lw_a, profit_b, cap_b, lw_b, clusters, B=B_BOOT, seed=SEED):
    profit_a = np.asarray(profit_a, float)
    cap_a = np.asarray(cap_a, float)
    lw_a = np.asarray(lw_a, float)
    profit_b = np.asarray(profit_b, float)
    cap_b = np.asarray(cap_b, float)
    lw_b = np.asarray(lw_b, float)
    clusters = np.asarray(clusters, dtype=str)
    if len(profit_a) == 0 or len(profit_b) == 0:
        return dict(roi_diff=None, lw_diff=None, roi_diff_ci=[None, None], lw_diff_ci=[None, None],
                    roi_diff_p=None, lw_diff_p=None)
    sa, nc, _ = _cluster_sums(profit_a, cap_a, lw_a, clusters)
    sb, nb, _ = _cluster_sums(profit_b, cap_b, lw_b, clusters)
    n = min(nc, nb) if nc == nb else None
    if nc != nb:
        # align on common cluster universe using pandas factorize union
        uniq = np.unique(clusters)
        def sums_from(pr, ca, lw):
            x, _ = _cluster_sums(pr, ca, lw, clusters)
            # rebuild keyed by cluster using merge
            df = pd.DataFrame({"cl": clusters, "p": pr, "c": ca, "l": lw, "n": 1.0})
            g = df.groupby("cl", sort=False).sum().reindex(uniq, fill_value=0.0).to_numpy(float)
            return g
        sa = sums_from(profit_a, cap_a, lw_a)
        sb = sums_from(profit_b, cap_b, lw_b)
        nc = len(uniq)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    A = sa[idx].sum(axis=1)
    Bb = sb[idx].sum(axis=1)
    roi_a = A[:, 0] / np.where(A[:, 1] > 0, A[:, 1], np.nan)
    roi_b = Bb[:, 0] / np.where(Bb[:, 1] > 0, Bb[:, 1], np.nan)
    lw_a_b = A[:, 2] / np.maximum(A[:, 3], 1.0)
    lw_b_b = Bb[:, 2] / np.maximum(Bb[:, 3], 1.0)
    droi = roi_a - roi_b
    dlw = lw_a_b - lw_b_b
    roi_diff = float(np.nansum(profit_a) / max(np.nansum(cap_a), 1e-12)
                     - np.nansum(profit_b) / max(np.nansum(cap_b), 1e-12))
    return dict(
        roi_diff=roi_diff,
        lw_diff=float(np.mean(lw_a) - np.mean(lw_b)) if len(lw_a) else None,
        roi_diff_ci=[float(np.nanpercentile(droi, 2.5)), float(np.nanpercentile(droi, 97.5))],
        lw_diff_ci=[float(np.percentile(dlw, 2.5)), float(np.percentile(dlw, 97.5))],
        roi_diff_p=float((1 + np.sum(np.nan_to_num(droi, nan=-1.0) <= 0)) / (B + 1)),
        lw_diff_p=float((1 + np.sum(dlw <= 0)) / (B + 1)),
    )


# ----------------------------- 1. build window panel (read-only DB) -----------------------------
def build_window_panel():
    os.makedirs(WORK, exist_ok=True)
    out = os.path.join(WORK, "window_panel.parquet")
    log("Step 1: load odds_hist prop_lines strictly read-only")
    def am_to_prob(x):
        x = pd.to_numeric(x, errors="coerce").to_numpy(float)
        return np.where(x > 0, 100.0 / (x + 100.0), -x / (-x + 100.0))
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        pl = pd.read_sql_query(
            "SELECT sport, event_id, commence_time, snapshot_ts, book, market, player, "
            "line, over_price, under_price FROM prop_lines "
            "WHERE sport IN ('basketball_nba','icehockey_nhl','americanfootball_nfl')", con)
    finally:
        con.close()
    log("raw prop_lines rows", len(pl))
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
    pl["sport_s"] = pl["sport"].map({"basketball_nba": "NBA",
                                     "icehockey_nhl": "NHL",
                                     "americanfootball_nfl": "NFL"})
    SHARP = {"betonlineag", "bovada"}
    RETAIL = {"draftkings", "fanduel", "betmgm"}
    pl["is_sharp"] = pl["book"].isin(SHARP).astype(float)
    pl["is_retail"] = pl["book"].isin(RETAIL).astype(float)
    pl["sh_nv"] = pl["nv"] * pl["is_sharp"]
    pl["rt_nv"] = pl["nv"] * pl["is_retail"]
    SNAPKEY = ["sport_s", "event_id", "market", "player_l", "line_r", "snapshot_ts"]
    g = pl.groupby(SNAPKEY, as_index=False).agg(
        nv=("nv", "mean"),
        nv_std=("nv", lambda x: float(np.std(x, ddof=1)) if len(x) > 1 else 0.0),
        nv_min=("nv", "min"), nv_max=("nv", "max"),
        n_books=("book", "nunique"),
        sh_n=("is_sharp", "sum"), sh_sum=("sh_nv", "sum"),
        rt_n=("is_retail", "sum"), rt_sum=("rt_nv", "sum"),
        h=("h", "first"), st=("st", "first"), ct=("ct", "first"),
        date_et=("date_et", "first"), season=("season", "first"), win=("win", "first"),
    )
    g["sharp_nv"] = np.where(g["sh_n"] > 0, g["sh_sum"] / g["sh_n"], np.nan)
    g["retail_nv"] = np.where(g["rt_n"] > 0, g["rt_sum"] / g["rt_n"], np.nan)
    g["sharp_soft_gap_c"] = (g["sharp_nv"] - g["retail_nv"]) * 100.0
    g["dispersion_c"] = g["nv_std"] * 100.0
    g["spread_c"] = (g["nv_max"] - g["nv_min"]) * 100.0
    g = g.sort_values("h", ascending=True).drop_duplicates(
        ["sport_s", "event_id", "market", "player_l", "line_r", "win"], keep="first")
    final = g[g["win"] == "<1h"].copy()
    final = final.rename(columns={"nv": "p_final_over", "h": "h_final"})
    final = final[["sport_s", "event_id", "market", "player_l", "line_r",
                   "p_final_over", "h_final"]]
    parts = []
    for side in ["YES", "NO"]:
        x = g.copy()
        x["side"] = side
        x["p_entry"] = x["nv"] if side == "YES" else 1.0 - x["nv"]
        parts.append(x)
    ws = pd.concat(parts, ignore_index=True)
    ws = ws.merge(final, on=["sport_s", "event_id", "market", "player_l", "line_r"], how="left")
    ws["p_final"] = np.where(ws["side"] == "YES", ws["p_final_over"], 1.0 - ws["p_final_over"])
    ws["clv_c"] = (ws["p_final"] - ws["p_entry"]) * 100.0
    ws = ws.rename(columns={"sport_s": "sport"})
    cols = ["sport", "event_id", "date_et", "market", "player_l", "line_r", "side",
            "season", "win", "p_entry", "p_final", "clv_c", "h", "dispersion_c",
            "spread_c", "sharp_soft_gap_c", "n_books", "h_final"]
    ws = ws[cols]
    ws.to_parquet(out, index=False)
    log("window panel rows", len(ws), "by win", ws["win"].value_counts().to_dict())
    return ws


# ----------------------------- 2. load legs, zone panel + conformal gate -----------------------------
log("Step 2: build window panel")
ws = build_window_panel()
ws = ws.sort_values("n_books", ascending=False).drop_duplicates(
    ["sport", "date_et", "market", "player_l", "line_r", "side", "win"], keep="first")
ws = ws.rename(columns={"market": "market_o"})
ws = ws[["sport", "event_id", "date_et", "market_o", "player_l", "line_r", "side",
         "season", "win", "p_entry", "p_final", "clv_c", "h", "dispersion_c",
         "spread_c", "sharp_soft_gap_c", "n_books", "h_final"]]
log("window panel dedup rows", len(ws), "by win", ws["win"].value_counts().to_dict())

log("Step 3: load fs_parlay_legs and replicate FBQ-253 zone panel + conformal gate")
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


MKT_MAP = {"pts": "player_points", "reb": "player_rebounds", "ast": "player_assists",
           "tpm": "player_threes", "points": "player_points", "rebounds": "player_rebounds",
           "assists": "player_assists", "threes": "player_threes"}


# ----------------------------- policy engine -----------------------------
def policy_profit(name, tau_c, hit, p_entry, p_final, cost, close_profit, entry_price):
    """Return per-row profit (before gate mask) for policy."""
    if name == "hold":
        return hit - cost
    if name == "closeout":
        return close_profit
    move_c = (p_final - p_entry) * 100.0
    trig = move_c > tau_c
    if name.startswith("scalp"):
        return np.where(trig, close_profit, hit - cost)
    if name.startswith("lock"):
        # sell fraction x at <1h so net proceeds recover original cost; remaining freerolls
        exit_net = close_profit + cost  # = exit_bid - fee_exit
        x = np.where(exit_net > 0, np.clip(cost / np.where(exit_net > 0, exit_net, 1.0), 0.0, 1.0), 1.0)
        lock_p = (1.0 - x) * hit
        return np.where(trig, lock_p, hit - cost)
    raise ValueError(name)


def policy_specs():
    specs = [("hold", None), ("closeout", None)]
    for t in THRESH_TAUS_C:
        specs.append((f"scalp_tau{int(t)}c", t))
    for t in LOCK_TAUS_C:
        specs.append((f"lock_tau{int(t)}c", t))
    return specs


def max_drawdown_daily(dates, lw):
    """Max drawdown of cumulative 1%-bankroll log-wealth (sum of per-trade lw by date)."""
    if len(dates) == 0:
        return None
    dfd = pd.DataFrame({"date": np.asarray(dates).astype(str), "l": np.asarray(lw, float)})
    daily = dfd.groupby("date", sort=True)["l"].sum().to_numpy(float)
    eq = np.cumsum(daily)
    peak = np.maximum.accumulate(eq)
    mdd = float(np.min(eq - peak))
    return mdd


# ----------------------------- 4. fold evaluation -----------------------------
all_tests = []          # (label, pval)
fold_out = {}
fold_diag = {}
audit_out = {}
f3_note = ""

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
    log(f"  gate diag n_train={diag['n_train']} n_test={diag['n_test']} pooled_se={diag['pooled_se']:.5f}")

    d["player_l"] = d["player_key"].astype(str).str.lower().str.strip()
    d["line_r"] = d["line"].astype(float).round(3)
    d["market_o"] = d["market"].map(lambda x: MKT_MAP.get(x, x))
    d["date_et"] = d["date"].astype(str).str[:10]
    test["player_l"] = test["player_key"].astype(str).str.lower().str.strip()
    test["line_r"] = test["line"].astype(float).round(3)
    test["market_o"] = test["market"].map(lambda x: MKT_MAP.get(x, x))
    test["date_et"] = test["date"].astype(str).str[:10]

    opp = test.merge(ws, on=["sport", "date_et", "market_o", "player_l", "line_r", "side"],
                     how="inner", suffixes=("", "_w"))
    # require both an early snapshot in >12h or 4-12h and a closing <1h snapshot
    opp = opp[opp["win"].isin(ENTRY_WINDOWS) & opp["p_final"].notna()].copy()
    log(f"  matched early+close opportunities n={len(opp)} by window={opp['win'].value_counts().to_dict()} "
        f"by sport={opp['sport'].value_counts().to_dict()}")

    markup = np.clip(opp["ask"].to_numpy(float) - opp["fair"].to_numpy(float), 0.0, 0.25)
    p_entry = opp["p_entry"].to_numpy(float)
    p_final = opp["p_final"].to_numpy(float)
    base_ask = np.clip(p_entry + markup, 0.01, 0.99)
    clv_c = (p_final - p_entry) * 100.0
    hit = opp["hit"].to_numpy(float)
    plow = opp["p_low"].to_numpy(float)
    fee_base = taker_fee(base_ask)
    gate = (plow - base_ask - fee_base) >= 0.0
    opp["base_ask"] = base_ask
    opp["clv_c_used"] = clv_c
    opp["gate"] = gate
    log(f"  conformal gate fires n={int(gate.sum())} rate={gate.mean():.3f}")

    # ---------- 2. selection-bias / placebo audit (genuine move vs price filter) ----------
    for sp in SPORTS:
        for win in ENTRY_WINDOWS:
            m = (opp["sport"] == sp) & (opp["win"] == win)
            sub = opp.loc[m]
            if len(sub) == 0:
                continue
            key = f"{fname}|{sp}|{win}"
            gmask = sub["gate"].to_numpy(bool)
            n_g = int(gmask.sum())
            if n_g == 0:
                audit_out[key] = dict(n_opp=int(len(sub)), n_gated=0, note="gate never fires")
                continue
            clv_all = sub["clv_c_used"].to_numpy(float)
            clv_g = clv_all[gmask]
            cl_d = sub["date"].astype(str).to_numpy()
            cl_g = sub["gid"].astype(str).to_numpy()
            all_m = cluster_boot_mean(clv_all, cl_d, seed=SEED + 11 * fi + 1)
            g_d = cluster_boot_mean(clv_g, cl_d[gmask], seed=SEED + 11 * fi + 2)
            g_g = cluster_boot_mean(clv_g, cl_g[gmask], seed=SEED + 11 * fi + 3)
            # price-matched placebo: nearest base_ask among non-gated in same sport/window
            ng = sub.loc[~gmask]
            if len(ng) > 0:
                order = np.argsort(ng["base_ask"].to_numpy(float))
                ng_sorted = ng.iloc[order]
                ask_ng = ng_sorted["base_ask"].to_numpy(float)
                idx = np.searchsorted(ask_ng, sub.loc[gmask, "base_ask"].to_numpy(float))
                idx = np.clip(idx, 0, len(ask_ng) - 1)
                idx_prev = np.clip(idx - 1, 0, len(ask_ng) - 1)
                choose = np.where(np.abs(ask_ng[idx] - sub.loc[gmask, "base_ask"].to_numpy(float))
                                  <= np.abs(ask_ng[idx_prev] - sub.loc[gmask, "base_ask"].to_numpy(float)),
                                  idx, idx_prev)
                placebo_clv = ng_sorted["clv_c_used"].to_numpy(float)[choose]
                ones = np.ones(n_g)
                zeros = np.zeros(n_g)
                pm_d = boot_diff(clv_g, ones, zeros, placebo_clv, ones, zeros,
                                 cl_d[gmask], seed=SEED + 11 * fi + 4)
                pm_g = boot_diff(clv_g, ones, zeros, placebo_clv, ones, zeros,
                                 cl_g[gmask], seed=SEED + 11 * fi + 5)
                placebo_mean = float(np.mean(placebo_clv))
            else:
                pm_d = pm_g = dict(roi_diff=None, roi_diff_ci=[None, None], roi_diff_p=None)
                placebo_mean = None
            # price-only cheap filter: same count lowest base_ask
            order_all = np.argsort(sub["base_ask"].to_numpy(float))
            cheap_idx = order_all[:min(n_g, len(sub))]
            cheap_clv = clv_all[cheap_idx]
            cheap_d = cluster_boot_mean(cheap_clv, cl_d[cheap_idx], seed=SEED + 11 * fi + 6)
            cheap_g = cluster_boot_mean(cheap_clv, cl_g[cheap_idx], seed=SEED + 11 * fi + 7)
            audit_out[key] = dict(
                n_opp=int(len(sub)), n_gated=n_g,
                clv_all_mean_c=all_m["mean"], clv_all_ci_date=all_m["ci"],
                clv_gated_mean_c=g_d["mean"], clv_gated_ci_date=g_d["ci"], clv_gated_p_date=g_d["p"],
                clv_gated_ci_gid=g_g["ci"], clv_gated_p_gid=g_g["p"],
                clv_placebo_price_matched_c=placebo_mean,
                clv_diff_vs_placebo=pm_d["roi_diff"],
                clv_diff_vs_placebo_ci_date=pm_d["roi_diff_ci"], clv_diff_vs_placebo_p_date=pm_d["roi_diff_p"],
                clv_diff_vs_placebo_ci_gid=pm_g["roi_diff_ci"], clv_diff_vs_placebo_p_gid=pm_g["roi_diff_p"],
                clv_cheap_filter_mean_c=cheap_d["mean"], clv_cheap_filter_ci_date=cheap_d["ci"],
                clv_cheap_filter_ci_gid=cheap_g["ci"],
            )
            if g_d["p"] is not None:
                all_tests.append((f"{key}|clv_gated_mean_date", g_d["p"]))
            if g_g["p"] is not None:
                all_tests.append((f"{key}|clv_gated_mean_gid", g_g["p"]))
            if pm_d["roi_diff_p"] is not None:
                all_tests.append((f"{key}|clv_gated_vs_placebo_date", pm_d["roi_diff_p"]))
            if pm_g["roi_diff_p"] is not None:
                all_tests.append((f"{key}|clv_gated_vs_placebo_gid", pm_g["roi_diff_p"]))
            log(f"  audit {key}: n_g={n_g} CLV_g={g_d['mean']:.2f}c "
                f"placebo={placebo_mean} diff={pm_d['roi_diff']} cheap={cheap_d['mean']:.2f}c")

    # ---------- 3. policy simulation across spreads x fees ----------
    cells = {}
    for sp in SPORTS:
        for win in ENTRY_WINDOWS:
            m = (opp["sport"] == sp) & (opp["win"] == win)
            if not m.any():
                continue
            sub = opp.loc[m].reset_index(drop=True)
            gmask = sub["gate"].to_numpy(bool)
            cl_d = sub["date"].astype(str).to_numpy()
            cl_g = sub["gid"].astype(str).to_numpy()
            hit_s = sub["hit"].to_numpy(float)
            pe_s = sub["p_entry"].to_numpy(float)
            pf_s = sub["p_final"].to_numpy(float)
            base_s = sub["base_ask"].to_numpy(float)
            for s_c in SPREAD_CENTS:
                s = s_c / 100.0
                entry_p = np.clip(base_s + s, 0.01, 0.99)
                exit_bid = np.clip(pf_s - s, 0.01, 0.99)
                for regime in FEE_REGIMES:
                    entry_side, exit_side = regime.split("-")
                    fee_e = fee_for(entry_side, entry_p)
                    cost = entry_p + fee_e
                    fee_x = fee_for(exit_side, exit_bid)
                    exit_net = exit_bid - fee_x
                    close_profit = exit_net - cost
                    hold_profit = hit_s - cost
                    for pname, tau in policy_specs():
                        ckey = f"{sp}|{win}|{pname}|s{s_c}c|{regime}"
                        prof = policy_profit(pname, tau, hit_s, pe_s, pf_s, cost, close_profit, entry_p)
                        n_tr = int(gmask.sum())
                        if n_tr > 0:
                            pt = prof[gmask]
                            ct = cost[gmask]
                            rt = pt / ct
                            lw = np.log1p(0.01 * rt)
                            rd = cluster_boot(pt, ct, lw, cl_d[gmask], seed=SEED + 11 * fi + 21)
                            rg = cluster_boot(pt, ct, lw, cl_g[gmask], seed=SEED + 11 * fi + 22)
                            daily = pd.Series(lw).groupby(pd.Series(cl_d[gmask])).sum()
                            sharpe = (float(daily.mean() / daily.std(ddof=1) * math.sqrt(252))
                                      if len(daily) >= 2 and daily.std(ddof=1) > 0 else None)
                            mdd = max_drawdown_daily(cl_d[gmask], lw)
                            roi = rd["roi"]
                        else:
                            rd = rg = dict(roi=None, roi_ci=[None, None], roi_p=None, lw_mean=None)
                            sharpe = mdd = roi = None
                        # paired full-universe diff vs hold (same spread/fee), gate applied
                        mp = np.where(gmask, prof, 0.0)
                        mc = np.where(gmask, cost, 0.0)
                        mh = np.where(gmask, hold_profit, 0.0)
                        lwp = np.where(gmask, np.log1p(0.01 * np.where(cost > 0, prof / cost, 0.0)), 0.0)
                        lwh = np.where(gmask, np.log1p(0.01 * np.where(cost > 0, hold_profit / cost, 0.0)), 0.0)
                        dd = boot_diff(mp, mc, lwp, mh, mc, lwh, cl_d, seed=SEED + 11 * fi + 23)
                        dg = boot_diff(mp, mc, lwp, mh, mc, lwh, cl_g, seed=SEED + 11 * fi + 24)
                        cell = dict(
                            n_opp=int(len(sub)), n_traded=n_tr,
                            trade_rate=float(n_tr / len(sub)) if len(sub) else None,
                            roi=roi,
                            roi_ci_date=rd["roi_ci"], roi_p_date=rd["roi_p"],
                            roi_ci_gid=rg["roi_ci"], roi_p_gid=rg["roi_p"],
                            lw_mean=rd.get("lw_mean"),
                            daily_sharpe=sharpe, max_drawdown=mdd,
                            clv_mean_c=float(np.mean(sub.loc[gmask, "clv_c_used"]))
                            if n_tr > 0 else None,
                            diff_vs_hold=dd["roi_diff"],
                            diff_ci_date=dd["roi_diff_ci"], diff_p_date=dd["roi_diff_p"],
                            diff_ci_gid=dg["roi_diff_ci"], diff_p_gid=dg["roi_diff_p"],
                        )
                        cells[ckey] = cell
                        for metric, pv in (("roi_date", rd["roi_p"]), ("roi_gid", rg["roi_p"]),
                                           ("diff_date", dd["roi_diff_p"]),
                                           ("diff_gid", dg["roi_diff_p"])):
                            if pv is not None:
                                all_tests.append((f"{fname}|{ckey}|{metric}", pv))
    fold_out[fname] = dict(cells=cells)

# ----------------------------- 4. multiplicity -----------------------------
log(f"Step 4: multiplicity over {len(all_tests)} tests")
labels = [t[0] for t in all_tests]
pvals = np.array([t[1] for t in all_tests], float)
qb = bh_q(pvals)
qh = holm_q(pvals)
mult = {labels[i]: dict(p=float(pvals[i]), q_bh=float(qb[i]), q_holm=float(qh[i]))
        for i in range(len(labels))}
for fname, fo in fold_out.items():
    for ckey, cell in fo["cells"].items():
        for metric in ("roi_date", "roi_gid", "diff_date", "diff_gid"):
            m = mult.get(f"{fname}|{ckey}|{metric}")
            cell[f"q_bh_{metric}"] = m["q_bh"] if m else None
            cell[f"q_holm_{metric}"] = m["q_holm"] if m else None
for key, au in audit_out.items():
    for metric in ("clv_gated_mean_date", "clv_gated_mean_gid",
                   "clv_gated_vs_placebo_date", "clv_gated_vs_placebo_gid"):
        m = mult.get(f"{key}|{metric}")
        au[f"q_bh_{metric}"] = m["q_bh"] if m else None
        au[f"q_holm_{metric}"] = m["q_holm"] if m else None

# break-even half-spread s_crit per (fold, sport, win, policy, fee)
log("Step 5: break-even half-spreads")
for fname, fo in fold_out.items():
    cells = fo["cells"]
    group_keys = set()
    for ckey in cells:
        sp, win, pname, sc, regime = ckey.split("|")
        group_keys.add((sp, win, pname, regime))
    for (sp, win, pname, regime) in group_keys:
        rois = []
        for s_c in SPREAD_CENTS:
            c = cells.get(f"{sp}|{win}|{pname}|s{s_c}c|{regime}")
            rois.append(c["roi"] if c is not None else np.nan)
        s_crit = None
        above_max = False
        if all(v is not None and np.isfinite(v) for v in rois):
            xs = np.array(SPREAD_CENTS, float)
            ys = np.array(rois, float)
            # find first crossing from positive to non-positive (or report >5 if still positive)
            above_max = False
            if ys[0] <= 0:
                s_crit = 0.0
            elif ys[-1] > 0:
                s_crit = float(xs[-1])  # lower bound, still positive at 5c
                above_max = True
            else:
                for i in range(len(xs) - 1):
                    if ys[i] > 0 >= ys[i + 1]:
                        # linear interpolation between xs[i], xs[i+1]
                        s_crit = float(xs[i] + (ys[i] - 0.0) / (ys[i] - ys[i + 1]) * (xs[i + 1] - xs[i]))
                        break
        for s_c in SPREAD_CENTS:
            c = cells.get(f"{sp}|{win}|{pname}|s{s_c}c|{regime}")
            if c is not None:
                c["breakeven_half_spread_c"] = s_crit
                c["breakeven_above_max"] = above_max

# ----------------------------- 5. gates -----------------------------
log("Step 6: gates")


def cell_fold(c):
    if c is None or c.get("n_traded", 0) < MIN_N or c.get("roi") is None:
        return False
    dc = c.get("roi_ci_date") or [None, None]
    gc = c.get("roi_ci_gid") or [None, None]
    qd = c.get("q_bh_roi_date")
    qg = c.get("q_bh_roi_gid")
    if None in (dc[0], gc[0], qd, qg):
        return False
    return (c["roi"] > 0 and dc[0] > 0 and gc[0] > 0 and qd <= 0.05 and qg <= 0.05)


def diff_fold(c):
    if c is None or c.get("n_traded", 0) < MIN_N or c.get("diff_vs_hold") is None:
        return False
    dc = c.get("diff_ci_date") or [None, None]
    gc = c.get("diff_ci_gid") or [None, None]
    qd = c.get("q_bh_diff_date")
    qg = c.get("q_bh_diff_gid")
    if None in (dc[0], gc[0], qd, qg):
        return False
    return (c["diff_vs_hold"] > 0 and dc[0] > 0 and gc[0] > 0 and qd <= 0.05 and qg <= 0.05)


# enumerate common keys
c1 = fold_out["F1"]["cells"]
c2 = fold_out["F2"]["cells"]
common = sorted(set(c1) & set(c2))
edge_cells = []
for ck in common:
    pname = ck.split("|")[2]
    if pname == "hold":
        continue
    if cell_fold(c1[ck]) and cell_fold(c2[ck]):
        edge_cells.append(dict(cell=ck, F1_roi=c1[ck]["roi"], F2_roi=c2[ck]["roi"],
                               F1_clv=c1[ck]["clv_mean_c"], F2_clv=c2[ck]["clv_mean_c"]))
fix_cells = []
for ck in common:
    pname = ck.split("|")[2]
    if pname == "hold":
        continue
    if diff_fold(c1[ck]) and diff_fold(c2[ck]):
        fix_cells.append(dict(cell=ck, F1_diff=c1[ck]["diff_vs_hold"], F2_diff=c2[ck]["diff_vs_hold"]))
edge_gate = len(edge_cells) > 0
deployable_fix = len(fix_cells) > 0
verdict = "DEPLOYABLE FIX" if deployable_fix else ("EDGE" if edge_gate else "NO EDGE")
log(f"GATES: EDGE={edge_gate} n={len(edge_cells)} FIX={deployable_fix} n={len(fix_cells)}")

# ----------------------------- F3 check -----------------------------
try:
    fw = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"),
                         columns=["sport", "season", "date", "market", "player_key", "line", "side"])
    fw["player_l"] = fw["player_key"].astype(str).str.lower().str.strip()
    fw["line_r"] = fw["line"].astype(float).round(3)
    fw["market_o"] = fw["market"].map(lambda x: MKT_MAP.get(x, x))
    fw["date_et"] = fw["date"].astype(str).str[:10]
    n_match = len(fw.merge(ws[["sport", "date_et", "market_o", "player_l", "line_r", "side", "win"]],
                           on=["sport", "date_et", "market_o", "player_l", "line_r", "side"], how="inner"))
    f3_note = (f"Zero-refit Dec-2026 real-ask legs matched to odds_hist pre-tip panel: {n_match} rows. "
               f"odds_hist.db snapshot max = 2026-10-21, so Dec-2026 real-ask legs cannot be "
               f"conditioned on time-to-tip; F3 not estimable.")
except Exception as e:  # pragma: no cover
    f3_note = f"F3 check failed: {e}"
log("F3:", f3_note)

# ----------------------------- 6. summarize compactly -----------------------------
def summarize_cells(cells, top_k=15):
    rows = []
    for k, c in cells.items():
        if c.get("roi") is None or c.get("n_traded", 0) < MIN_N:
            continue
        rows.append(dict(cell=k, n_traded=c["n_traded"], roi=c["roi"],
                         roi_ci_date=c["roi_ci_date"], roi_ci_gid=c["roi_ci_gid"],
                         q_bh_date=c.get("q_bh_roi_date"), q_bh_gid=c.get("q_bh_roi_gid"),
                         diff_vs_hold=c["diff_vs_hold"],
                         q_bh_diff_date=c.get("q_bh_diff_date"),
                         sharpe=c["daily_sharpe"], maxdd=c["max_drawdown"],
                         clv_c=c["clv_mean_c"],
                         breakeven_c=c.get("breakeven_half_spread_c"),
                         breakeven_above_max=c.get("breakeven_above_max")))
    rows.sort(key=lambda r: r["roi"], reverse=True)
    return rows[:top_k]


def clean(o):
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
        return None
    return o


best_hold = {}
for fname in ("F1", "F2"):
    hc = [v for k, v in fold_out[fname]["cells"].items() if "|hold|" in k and v.get("roi") is not None]
    if hc:
        best_hold[fname] = max(c["roi"] for c in hc)

summary = dict(
    study_id="FBQ-297",
    title="Pre-Tip Early-CLV Capture (>4h NBA/NHL) + Close-Window Exit/Scalp Policy vs Hold-to-Settlement",
    timestamp=datetime.now(timezone.utc).isoformat(),
    verdict=verdict,
    edge=edge_gate,
    deployable_fix=deployable_fix,
    edge_cells=edge_cells,
    fix_cells=fix_cells,
    seeds=dict(seed=SEED, bootstrap_B=B_BOOT),
    data_audit=dict(
        odds_hist_uri="file:/workspace/master-betting/data/odds_hist.db?mode=ro",
        excluded_bad_dates="11-28, 11-29",
        entry_windows=ENTRY_WINDOWS,
        closing_window="<1h",
        sports=SPORTS,
        folds=FOLDS,
        spread_cents=SPREAD_CENTS,
        fee_regimes=FEE_REGIMES,
        threshold_taus_c=THRESH_TAUS_C,
        lock_taus_c=LOCK_TAUS_C,
        fees="taker ceil(0.07*p*(1-p)*100)/100; maker stress ceil(0.0175*p*(1-p)*100)/100",
        ask_proxy="window ask = window consensus no-vig side prob + leg recorded Kalshi ask-over-fair markup; historical asks are price proxies, not executable quotes",
        clv_definition="CLV_c = (final <1h consensus side prob - entry window consensus side prob)*100",
        gates="EDGE = positive post-fee ROI in both F1 & F2 with date- and gid-clustered 95% CI > 0 and BH q <= 0.05; DEPLOYABLE FIX = significant OOS improvement over hold baseline on full test universe in both folds with BH q <= 0.05",
        n_tests_total=len(all_tests),
        min_bh_q=float(np.min(qb)) if len(qb) else None,
        min_holm_q=float(np.min(qh)) if len(qh) else None,
    ),
    fold_models=fold_diag,
    selection_bias_audit=audit_out,
    f3_note=f3_note,
    best_hold_roi=best_hold,
    top_cells_by_fold={fn: summarize_cells(fold_out[fn]["cells"]) for fn in ("F1", "F2")},
    fold_results={fn: dict(cells=fold_out[fn]["cells"]) for fn in ("F1", "F2")},
)

with open(OUT_JSON, "w") as f:
    json.dump(clean(summary), f, indent=2)
log("wrote", OUT_JSON)

# ----------------------------- 7. markdown report -----------------------------
def pct(x):
    return "NA" if x is None else f"{100.0*x:+.2f}%"


def cistr(ci, pct_=True):
    if ci is None or ci[0] is None or ci[1] is None:
        return "NA"
    if pct_:
        return f"[{100.0*ci[0]:+.2f}%, {100.0*ci[1]:+.2f}%]"
    return f"[{ci[0]:+.2f}, {ci[1]:+.2f}]"


def cents(x):
    return "NA" if x is None else f"{x:+.2f}c"


lines = []
lines.append("# FBQ-297 — Pre-Tip Early-CLV Capture (>4h NBA/NHL) + Close-Window Exit/Scalp Policy vs Hold-to-Settlement")
lines.append("")
lines.append(f"- **Verdict:** **{verdict}** (EDGE={edge_gate}, DEPLOYABLE_FIX={deployable_fix})")
lines.append(f"- **Timestamp:** {summary['timestamp']}")
lines.append(f"- **Folds:** F1 2023-24 -> 2024-25; F2 2023-24+2024-25 -> 2025-26; zero gid overlap; Nov 28-29 excluded.")
lines.append(f"- **Read-only DB:** `{summary['data_audit']['odds_hist_uri']}` (no writes/locks).")
lines.append(f"- **Multiplicity family:** {len(all_tests)} tests (full family, BH+Holm). min BH q={summary['data_audit']['min_bh_q']}, min Holm q={summary['data_audit']['min_holm_q']}.")
lines.append("")
lines.append("## Data & Match")
lines.append(f"- Fold model diagnostics: `{json.dumps(clean(fold_diag))}`")
lines.append(f"- F3: {f3_note}")
lines.append("- Ask proxy: early/closing consensus no-vig side prob plus leg recorded ask-over-fair markup; half-spread `s` in {0,1,2,3,5}c added on entry (higher ask) and exit (lower bid).")
lines.append("")
lines.append("## Selection-Bias / Placebo Audit (CLV in cents)")
lines.append("| fold\\|sport\\|window | n_opp | n_gated | CLV gated | CI_date | CI_gid | price-matched placebo | gated-placebo diff | CI_date | q_BH_date | cheap-price filter |")
lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
for key, au in audit_out.items():
    lines.append(
        f"| {key} | {au.get('n_opp')} | {au.get('n_gated')} | {cents(au.get('clv_gated_mean_c'))} | "
        f"{cistr(au.get('clv_gated_ci_date'), False)} | {cistr(au.get('clv_gated_ci_gid'), False)} | "
        f"{cents(au.get('clv_placebo_price_matched_c'))} | {cents(au.get('clv_diff_vs_placebo'))} | "
        f"{cistr(au.get('clv_diff_vs_placebo_ci_date'), False)} | {au.get('q_bh_clv_gated_vs_placebo_date')} | "
        f"{cents(au.get('clv_cheap_filter_mean_c'))} |")
lines.append("")
lines.append("## Top Cells by Post-Fee ROI (per fold, n>=50)")
for fn in ("F1", "F2"):
    lines.append(f"### {fn}")
    lines.append("| cell | n | ROI | CI_date | CI_gid | q_BH_date | diff vs hold | q_BH_diff_date | Sharpe | MaxDD | CLV | breakeven s |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in summary["top_cells_by_fold"][fn]:
        lines.append(
            f"| {r['cell']} | {r['n_traded']} | {pct(r['roi'])} | {cistr(r['roi_ci_date'])} | "
            f"{cistr(r['roi_ci_gid'])} | {r['q_bh_date']} | {pct(r['diff_vs_hold'])} | "
            f"{r['q_bh_diff_date']} | {r['sharpe']} | {r['maxdd']} | {cents(r['clv_c'])} | "
            f"{('>=' if r['breakeven_above_max'] else '')}{r['breakeven_c']}c |")
    lines.append("")
lines.append("## Policy Comparison at s=0c, taker-taker (post-fee ROI)")
lines.append("| fold | sport | window | n | hold | closeout | scalp_tau3c | scalp_tau5c | lock_tau3c |")
lines.append("|---|---|---|---|---|---|---|---|---|")
for fn in ("F1", "F2"):
    cells = fold_out[fn]["cells"]
    for sp in SPORTS:
        for win in ENTRY_WINDOWS:
            vals = {}
            n_tr = None
            for pname in ("hold", "closeout", "scalp_tau3c", "scalp_tau5c", "lock_tau3c"):
                c = cells.get(f"{sp}|{win}|{pname}|s0c|taker-taker")
                if c is not None:
                    vals[pname] = pct(c.get("roi")) if c.get("roi") is not None else "NA"
                    n_tr = c.get("n_traded")
                else:
                    vals[pname] = "NA"
            if n_tr is not None:
                lines.append(f"| {fn} | {sp} | {win} | {n_tr} | " +
                             " | ".join(vals[k] for k in ("hold", "closeout", "scalp_tau3c", "scalp_tau5c", "lock_tau3c")) + " |")
lines.append("")
lines.append("## Gates")
lines.append(f"- EDGE cells: {len(edge_cells)} -> `{json.dumps(clean(edge_cells))}`")
lines.append(f"- DEPLOYABLE FIX cells: {len(fix_cells)} -> `{json.dumps(clean(fix_cells))}`")
lines.append(f"- Best hold-to-settlement ROI (any sport/window/spread/fee): {json.dumps(best_hold)}")
lines.append("")
lines.append("## Method notes")
lines.append("- Policies: (a) hold to settlement; (b) unconditional <1h close-out at bid; (c) thresholded scalp exiting at <1h iff `p_close - p_entry > tau_exit` else hold; (d) partial lock-in selling the fraction that recovers original cost at <1h when move > tau, freerolling the remainder.")
lines.append("- Exact fees: taker `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100`; entry fee on entry ask, exit fee on exit bid.")
lines.append("- CIs: date- and gid-clustered percentile bootstrap (B=1000). Multiplicity: BH and Holm over the full family of all tested ROI, diff-vs-hold, and CLV-audit tests.")
lines.append("- `breakeven s` is the interpolated half-spread where post-fee ROI crosses zero; a value marked `>=5c` means ROI stayed positive at the largest tested spread (lower bound only).")
lines.append("- MaxDD is the peak-to-trough drawdown of cumulative 1%-bankroll log-wealth (sum of per-trade log1p(0.01*return)).")
lines.append("- No raw row-level prediction dumps retained. No bets, no trading APIs, no credential reads, no git push.")

with open(OUT_MD, "w") as f:
    f.write("\n".join(lines) + "\n")
log("wrote", OUT_MD)

# ----------------------------- 8. disk hygiene: delete intermediate work -----------------------------
if os.path.isdir(WORK):
    shutil.rmtree(WORK)
log("deleted intermediate work dir", WORK)
log("DONE", verdict)
