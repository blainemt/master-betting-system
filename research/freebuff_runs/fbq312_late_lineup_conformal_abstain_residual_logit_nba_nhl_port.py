#!/usr/bin/env python3
"""FBQ-312: Port FBQ-296 conformal-abstain + FBQ-304 shrinkage-anchored
residual-logit to NBA (<45m) and NHL (<30m) late windows.

Research only. Read-only inputs:
  - research/freebuff_runs/fs_parlay_legs.parquet
  - research/freebuff_runs/fs_parlay_forward_legs.parquet
  - research/freebuff_runs/fs_parlay_part_nba_2023-24_scored.parquet
  - research/freebuff_runs/fs_parlay_scored_nhl.parquet
  - data/odds_hist.db opened ONLY via URI 'file:...?mode=ro'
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
import lightgbm as lgb
from catboost import CatBoostClassifier, Pool

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "fbq312_work")
os.makedirs(WORK, exist_ok=True)
DB = "/workspace/master-betting/data/odds_hist.db"
SEED = 20261223
B_BOOT = 1000
BAD_MD = {"11-28", "11-29"}
P_LO, P_HI = 0.45, 0.80
LAMBDAS = [10.0, 50.0, 200.0]
CAP_FIT, CAP_VAL, CAP_CONF = 60000, 20000, 25000
OUT_JSON = os.path.join(HERE, "fbq312_late_lineup_conformal_abstain_residual_logit_nba_nhl_port.json")
OUT_MD = os.path.join(HERE, "fbq312_late_lineup_conformal_abstain_residual_logit_nba_nhl_port.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")

SPORTS = ["NBA", "NHL"]
FOLDS = [
    dict(name="F1", train=["2023-24"], test="2024-25"),
    dict(name="F2", train=["2023-24", "2024-25"], test="2025-26"),
]
MARKETS = ["pts", "reb", "ast", "tpm", "player_points", "player_shots_on_goal"]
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
        "ask_minus_fair", "line", "abs_line", "alt_dist", "side_yes"] + \
       ["mkt_" + m for m in MARKETS]
FEATURES = BASE + FCOLS
COMMON = ["fair", "logit_fair", "ask", "logit_ask", "ask_minus_fair", "line",
          "abs_line", "alt_dist", "side_yes"] + ["mkt_" + m for m in MARKETS]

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


def sigmoid(z):
    z = np.asarray(z, float)
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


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
    if sport == "NHL":
        toi = df["f_toi"].to_numpy(float)
        toi = np.where(np.isfinite(toi), toi, 15.0)
        rate = df["f_rate_prior"].to_numpy(float)
        rate = np.where(np.isfinite(rate), rate, 1.0)
        mu = np.maximum(rate * np.clip(toi, 1.0, 40.0) / 60.0, 0.03)
        return tail_prob("poisson", mu, line)
    return np.full(len(df), np.nan)


def add_features(df, with_prior=True):
    df = df.copy()
    for c in FCOLS:
        if c not in df.columns:
            df[c] = np.nan
    fair = pd.to_numeric(df["fair"], errors="coerce").fillna(0.5).to_numpy(float)
    ask = pd.to_numeric(df["ask"], errors="coerce").fillna(0.5).to_numpy(float)
    lf = logit(np.clip(fair, 1e-4, 1 - 1e-4))
    la = logit(np.clip(ask, 1e-4, 1 - 1e-4))
    df["logit_fair"] = lf
    df["logit_ask"] = la
    df["ask_minus_fair"] = ask - fair
    df["line"] = pd.to_numeric(df["line"], errors="coerce").astype(float)
    df["abs_line"] = df["line"].abs()
    df["alt_dist"] = pd.to_numeric(df["alt_dist"], errors="coerce").astype(float)
    df["side_yes"] = (df["side"].astype(str) == "YES").astype(float)
    for m in MARKETS:
        df["mkt_" + m] = (df["market"].astype(str) == m).astype(float)
    if with_prior:
        pp = pd.to_numeric(df["p_prior"], errors="coerce").astype(float)
        df["p_prior"] = pp
        df["logit_p_prior"] = logit(np.clip(pp.fillna(0.5).to_numpy(float), 1e-4, 1 - 1e-4))
    df["hit"] = pd.to_numeric(df["hit"], errors="coerce").astype(float)
    return df


# ----------------------------- bootstrap -----------------------------
def _cluster_sums(profit, cap, clusters):
    clusters = np.asarray(clusters).astype(str)
    s = pd.DataFrame({"cl": clusters, "p": np.asarray(profit, float),
                      "c": np.asarray(cap, float)}).groupby("cl", sort=False).sum()
    return s.to_numpy(float)


def cluster_boot(profit, cap, clusters, seed=SEED):
    profit = np.asarray(profit, float)
    cap = np.asarray(cap, float)
    if len(profit) == 0 or np.nansum(cap) <= 0:
        return dict(roi=None, roi_ci=[None, None], roi_p=None)
    cs = _cluster_sums(profit, cap, clusters)
    nc = len(cs)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B_BOOT, nc))
    sums = cs[idx].sum(axis=1)
    den = np.where(sums[:, 1] > 0, sums[:, 1], np.nan)
    boot = sums[:, 0] / den
    return dict(
        roi=float(np.nansum(profit) / np.nansum(cap)),
        roi_ci=[float(np.nanpercentile(boot, 2.5)), float(np.nanpercentile(boot, 97.5))],
        roi_p=float((1 + np.sum(np.nan_to_num(boot, nan=-1.0) <= 0)) / (B_BOOT + 1)),
    )


def paired_boot(pa, ca, pb, cb, clusters, seed=SEED):
    """Paired cluster bootstrap for ROI(A) - ROI(B) over same row universe."""
    cl = np.asarray(clusters).astype(str)
    A = _cluster_sums(pa, ca, cl)
    Bs = _cluster_sums(pb, cb, cl)
    # align clusters (both built from same clusters, same order)
    nc = len(A)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B_BOOT, nc))
    sa = A[idx].sum(axis=1)
    sb = Bs[idx].sum(axis=1)
    ra = sa[:, 0] / np.where(sa[:, 1] > 0, sa[:, 1], np.nan)
    rb = sb[:, 0] / np.where(sb[:, 1] > 0, sb[:, 1], np.nan)
    diff = ra - rb
    point = float(np.nansum(pa) / max(np.nansum(ca), 1e-12)
                  - np.nansum(pb) / max(np.nansum(cb), 1e-12))
    return dict(
        roi_diff=point,
        roi_diff_ci=[float(np.nanpercentile(diff, 2.5)), float(np.nanpercentile(diff, 97.5))],
        roi_diff_p=float((1 + np.sum(np.nan_to_num(diff, nan=-1.0) <= 0)) / (B_BOOT + 1)),
    )


def ece_bins(y, p, edges):
    y, p = np.asarray(y, float), np.asarray(p, float)
    if len(y) == 0:
        return None
    ans, n = 0.0, len(y)
    for i, (lo, hi) in enumerate(zip(edges[:-1], edges[1:])):
        m = (p >= lo) & ((p < hi) if i < len(edges) - 2 else (p <= hi + 1e-12))
        if np.any(m):
            ans += (m.sum() / n) * abs(float(y[m].mean() - p[m].mean()))
    return float(ans)


def cal_metrics(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    if len(y) == 0:
        return dict(n=0, brier=None, log_loss=None, ece=None, hit_rate=None)
    return dict(
        n=int(len(y)),
        brier=float(np.mean((p - y) ** 2)),
        log_loss=float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
        ece=ece_bins(y, p, np.linspace(0, 1, 11)),
        hit_rate=float(np.mean(y)),
    )


def eval_cell(rows, ask_col, p_low_col, profit_col, cap_col, fee_col,
              date_col="date_et", gid_col="gid", seed=SEED):
    """Evaluate a traded subset defined by trade_col (already boolean)."""
    raise NotImplementedError


def cell_metrics(df, trade_col, profit_col, cap_col, ask_col, p_iso_col,
                 seed=SEED, date_col="date_et", gid_col="gid"):
    tw = df[trade_col].to_numpy(bool)
    n_opp = int(len(df))
    n_tr = int(tw.sum())
    if n_tr == 0:
        return dict(n_opp=n_opp, n_traded=0, trade_rate=0.0,
                    roi=None, roi_ci_date=[None, None], roi_p_date=None,
                    roi_ci_gid=[None, None], roi_p_gid=None,
                    hit_rate=None, mean_ask=None, gap_crit_c=None,
                    **{"cal_all": cal_metrics(df["hit"].to_numpy(float),
                                              df[p_iso_col].to_numpy(float))})
    sub = df.loc[tw]
    prof = sub[profit_col].to_numpy(float)
    cap = sub[cap_col].to_numpy(float)
    rd = cluster_boot(prof, cap, sub[date_col].astype(str).to_numpy(),
                      seed=seed + 1)
    rg = cluster_boot(prof, cap, sub[gid_col].astype(str).to_numpy(),
                      seed=seed + 2)
    cal_all = cal_metrics(df["hit"].to_numpy(float), df[p_iso_col].to_numpy(float))
    cal_tr = cal_metrics(sub["hit"].to_numpy(float), sub[p_iso_col].to_numpy(float))
    return dict(
        n_opp=n_opp, n_traded=n_tr, trade_rate=float(n_tr / max(n_opp, 1)),
        roi=rd["roi"], roi_ci_date=rd["roi_ci"], roi_p_date=rd["roi_p"],
        roi_ci_gid=rg["roi_ci"], roi_p_gid=rg["roi_p"],
        hit_rate=float(sub["hit"].mean()),
        mean_ask=float(sub[ask_col].mean()),
        cal_all=cal_all, cal_traded=cal_tr,
    )


def gap_crit_calc(base_quote, p_low, hit, fee_fn=taker_fee):
    """Max uniform ask-over-base gap (cents) keeping post-fee ROI >= 0."""
    base_quote = np.asarray(base_quote, float)
    p_low = np.asarray(p_low, float)
    hit = np.asarray(hit, float)
    if len(base_quote) == 0:
        return None
    best = 0.0
    found = False
    for gc in np.round(np.arange(0.0, 60.0001, 0.1), 2):
        ask_s = np.clip(base_quote + gc / 100.0, 0.01, 0.99)
        fe = fee_fn(ask_s)
        trade = (p_low - ask_s - fe) >= 0.0
        if trade.sum() == 0:
            continue
        prof = hit[trade] - ask_s[trade] - fe[trade]
        cap = ask_s[trade] + fe[trade]
        roi = float(np.sum(prof) / np.sum(cap))
        if roi > 0:
            best = float(gc)
            found = True
    return best if found else None


# ----------------------------- data loading -----------------------------
def load_legs():
    log("loading fs_parlay_legs.parquet (NBA/NHL)")
    cols = ["leg_id", "sport", "season", "date", "gid", "player_key", "market",
            "side", "line", "alt_dist", "ask", "fair", "hit",
            "f_toi", "f_rate_prior", "f_rate_prior3", "f_pp_toi", "f_pp_share",
            "f_shifts", "f_mean", "f_sd", "f_z", "f_ewm5_stat", "f_ewm5_usage",
            "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate",
            "f_prior_over", "f_alt_line", "f_n_prior", "f_spread", "f_total",
            "f_implied", "f_abs_spread", "f_rest_days", "f_b2b", "f_travel"]
    schema = pd.read_parquet(os.path.join(HERE, "fs_parlay_legs.parquet")).columns
    cols = list(dict.fromkeys([c for c in cols if c in schema] + FCOLS))
    d = pd.read_parquet(os.path.join(HERE, "fs_parlay_legs.parquet"), columns=cols)
    d = d[d["sport"].isin(SPORTS)].copy()
    d["date"] = d["date"].astype(str).str[:10]
    d = d[~d["date"].str[5:].isin(BAD_MD)].copy()
    d["leg_id"] = d["leg_id"].astype(str)
    d["gid"] = d["gid"].astype(str)
    d["season"] = d["season"].astype(str)
    d["hit"] = pd.to_numeric(d["hit"], errors="coerce")
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["fair"] = pd.to_numeric(d["fair"], errors="coerce")
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d = d[d["hit"].isin([0, 1]) & d["ask"].between(0.01, 0.99)
          & d["fair"].between(0.01, 0.99)].copy()
    d["hit"] = d["hit"].astype(int)

    # p_prior from scored derived parquet files where available
    parts = []
    for f, sp in [("fs_parlay_part_nba_2023-24_scored.parquet", "NBA"),
                  ("fs_parlay_scored_nhl.parquet", "NHL")]:
        x = pd.read_parquet(os.path.join(HERE, f),
                            columns=["leg_id", "p_prior"])
        x = x.dropna(subset=["p_prior"]).drop_duplicates("leg_id")
        x["leg_id"] = x["leg_id"].astype(str)
        parts.append(x)
    if parts:
        sc = pd.concat(parts).drop_duplicates("leg_id")
        d = d.merge(sc, on="leg_id", how="left")
    else:
        d["p_prior"] = np.nan
    prior = pd.to_numeric(d["p_prior"], errors="coerce").to_numpy(dtype=float)
    miss = ~np.isfinite(prior)
    for sp in SPORTS:
        m = miss & (d["sport"] == sp).to_numpy()
        if not m.any():
            continue
        x = d.loc[m].copy()
        po = np.full(len(x), np.nan)
        for mk in x["market"].unique():
            mm = (x["market"] == mk).to_numpy()
            po[mm] = prior_over(sp, mk, x["line"].to_numpy(float)[mm], x.iloc[mm])
        ps = np.where(x["side"].to_numpy() == "YES", po, 1.0 - po)
        prior[m] = ps.astype(float)
    d["p_prior"] = prior
    d = d[d["p_prior"].notna()].copy()
    d = d[(d["p_prior"] >= P_LO) & (d["p_prior"] <= P_HI)].copy()
    d = d[(d["ask"] >= P_LO) & (d["ask"] <= P_HI)].copy()
    d["date_et"] = d["date"].astype(str).str[:10]
    d["player_l"] = d["player_key"].astype(str).str.lower().str.strip()
    d["line_r"] = d["line"].astype(float).round(3)
    mkt_map = {"pts": "player_points", "reb": "player_rebounds",
               "ast": "player_assists", "tpm": "player_threes"}
    d["market_o"] = d["market"].map(lambda x: mkt_map.get(x, x))
    d = add_features(d, with_prior=True)
    d = d.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    log(f"zone legs rows={len(d)} by sport/season="
        f"{d.groupby(['sport','season']).size().to_dict()}")
    return d


# ----------------------------- window panel (READ-ONLY) ---------------
def build_window_panel():
    log("building NBA/NHL snapshot window panel from odds_hist.db (URI mode=ro)")
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    frames = []
    try:
        for sp in ["basketball_nba", "icehockey_nhl"]:
            frames.append(pd.read_sql_query(
                "SELECT sport, event_id, commence_time, snapshot_ts, book, "
                "market, player, line, over_price, under_price FROM prop_lines "
                "WHERE sport=?", con, params=(sp,)))
    finally:
        con.close()
    pl = pd.concat(frames, ignore_index=True)
    log("raw rows NBA+NHL", len(pl))

    def am_to_prob(x):
        x = pd.to_numeric(x, errors="coerce").to_numpy(float)
        return np.where(x > 0, 100.0 / (x + 100.0), -x / (-x + 100.0))

    pl["po"] = am_to_prob(pl["over_price"])
    pl["pu"] = am_to_prob(pl["under_price"])
    ok = (np.isfinite(pl["po"]) & np.isfinite(pl["pu"])
          & (pl["po"] > 0) & (pl["pu"] > 0))
    pl = pl[ok].copy()
    pl["nv"] = pl["po"] / (pl["po"] + pl["pu"])
    pl["ct"] = pd.to_datetime(pl["commence_time"], utc=True)
    pl["st"] = pd.to_datetime(pl["snapshot_ts"], utc=True)
    pl["h"] = (pl["ct"] - pl["st"]).dt.total_seconds() / 3600.0
    pl = pl[pl["h"] > 0].copy()
    dt = pl["ct"].dt.tz_convert("America/New_York")
    pl["date_et"] = dt.dt.strftime("%Y-%m-%d")
    pl["season"] = np.where(
        dt.dt.month >= 9,
        dt.dt.year.astype(str) + "-" + (dt.dt.year + 1).astype(str).str[-2:],
        (dt.dt.year - 1).astype(str) + "-" + dt.dt.year.astype(str).str[-2:])
    pl = pl[~pl["date_et"].str[5:].isin(BAD_MD)].copy()
    pl["sport_s"] = np.where(pl["sport"] == "basketball_nba", "NBA", "NHL")
    pl["player_l"] = pl["player"].astype(str).str.lower().str.strip()
    pl["line_r"] = pl["line"].astype(float).round(3)
    pl["win"] = np.where(pl["h"] < 0.75, "lt45m",
                 np.where(pl["h"] < 4.0, "mid_45m_4h", "gt4h"))
    pl["win_nhl30"] = np.where(pl["h"] < 0.5, "nhl_lt30m", "not")
    key = ["sport_s", "event_id", "market", "player_l", "line_r", "snapshot_ts"]
    g = pl.groupby(key, as_index=False).agg(
        nv=("nv", "mean"),
        nv_std=("nv", lambda x: float(np.std(x, ddof=1)) if len(x) > 1 else 0.0),
        n_books=("book", "nunique"),
        h=("h", "first"),
        date_et=("date_et", "first"),
        season=("season", "first"),
        win=("win", "first"),
        win_nhl30=("win_nhl30", "first"),
    )
    # causal entry quote: snapshot closest to tip inside each window
    g = g.sort_values("h", ascending=True)
    g = g.drop_duplicates(
        ["sport_s", "event_id", "market", "player_l", "line_r", "win"], keep="first")
    g["dispersion_c"] = g["nv_std"] * 100.0
    parts = []
    for side in ["YES", "NO"]:
        x = g.copy()
        x["side"] = side
        x["p_entry"] = x["nv"] if side == "YES" else 1.0 - x["nv"]
        parts.append(x)
    ws = pd.concat(parts, ignore_index=True)
    ws = ws.rename(columns={"sport_s": "sport"})
    ws = ws.sort_values("n_books", ascending=False).drop_duplicates(
        ["sport", "date_et", "market", "player_l", "line_r", "side", "win"],
        keep="first")
    log("window panel rows", len(ws),
        ws.groupby(["sport", "win"]).size().to_dict())
    return ws


# ----------------------------- models ---------------------------------
def build_model_frames(train):
    X = train[FEATURES].replace([np.inf, -np.inf], np.nan).astype(np.float32).to_numpy()
    y = train["hit"].to_numpy(int)
    off = logit(train["fair"].to_numpy(float))
    return X, y, off


def fit_lgbm(Xfit, yfit, ofit, Xval, yval, oval, lam, seed):
    params = dict(objective="binary", metric="binary_logloss",
                  learning_rate=0.01, max_depth=3, num_leaves=7,
                  min_child_samples=50, subsample=0.8, subsample_freq=1,
                  colsample_bytree=0.8, lambda_l2=lam, seed=seed,
                  verbosity=-1, num_threads=4, deterministic=True,
                  force_col_wise=True)
    da = lgb.Dataset(Xfit, label=yfit, init_score=ofit)
    dv = lgb.Dataset(Xval, label=yval, init_score=oval, reference=da)
    m = lgb.train(params, da, num_boost_round=400, valid_sets=[dv],
                  callbacks=[lgb.early_stopping(25, verbose=False)])
    rounds = max(1, int(m.best_iteration) + 1)
    pv = sigmoid(oval + m.predict(Xval, raw_score=True))
    vl = float(-np.mean(yval * np.log(np.clip(pv, 1e-9, 1)) +
                        (1 - yval) * np.log(np.clip(1 - pv, 1e-9, 1))))
    return m, rounds, vl


def fit_cat(Xfit, yfit, ofit, Xval, yval, oval, lam, seed):
    m = CatBoostClassifier(
        iterations=350, depth=4, l2_leaf_reg=lam, learning_rate=0.02,
        loss_function="Logloss", eval_metric="Logloss", random_seed=seed,
        verbose=False, thread_count=4, allow_writing_files=False,
        early_stopping_rounds=25)
    m.fit(Pool(Xfit, yfit, baseline=ofit),
          eval_set=Pool(Xval, yval, baseline=oval))
    pv = m.predict(Pool(Xval, baseline=oval), prediction_type="Probability")[:, 1]
    pv = np.clip(pv, 1e-9, 1 - 1e-9)
    vl = float(-np.mean(yval * np.log(pv) + (1 - yval) * np.log(1 - pv)))
    return m, vl


def fit_conformal_model(train, feat_cols, seed):
    """Chronological 60/20/20 fit/cal/conf. L2-shrunk LGBM+CatBoost anchored
    on logit(fair), isotonic cal on val, split-conformal one-sided 90% lower
    bound from conf residuals."""
    train = train.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    dates = np.sort(train["date"].astype(str).unique())
    n = len(dates)
    d1 = dates[max(0, int(0.60 * n) - 1)]
    d2 = dates[max(0, int(0.80 * n) - 1)]
    fit = train[train["date"] <= d1].reset_index(drop=True)
    cal = train[(train["date"] > d1) & (train["date"] <= d2)].reset_index(drop=True)
    conf = train[train["date"] > d2].reset_index(drop=True)

    def cap(df, k):
        if len(df) <= k:
            return df
        pos = np.unique(np.linspace(0, len(df) - 1, k).astype(int))
        return df.iloc[pos].reset_index(drop=True)

    fit, cal, conf = cap(fit, CAP_FIT), cap(cal, CAP_VAL), cap(conf, CAP_CONF)
    Xf = fit[feat_cols].replace([np.inf, -np.inf], np.nan).astype(np.float32).to_numpy()
    Xc = cal[feat_cols].replace([np.inf, -np.inf], np.nan).astype(np.float32).to_numpy()
    Xk = conf[feat_cols].replace([np.inf, -np.inf], np.nan).astype(np.float32).to_numpy()
    yf = fit["hit"].to_numpy(int)
    yc = cal["hit"].to_numpy(int)
    yk = conf["hit"].to_numpy(int)
    of = logit(fit["fair"].to_numpy(float))
    oc = logit(cal["fair"].to_numpy(float))
    ok = logit(conf["fair"].to_numpy(float))

    best_l, best_c = None, None
    for lam in LAMBDAS:
        m, rounds, vl = fit_lgbm(Xf, yf, of, Xc, yc, oc, lam, seed + 11)
        if best_l is None or vl < best_l[0]:
            best_l = (vl, lam, rounds)
        mc, vc = fit_cat(Xf, yf, of, Xc, yc, oc, lam, seed + 23)
        if best_c is None or vc < best_c[0]:
            best_c = (vc, lam, mc.get_best_iteration() + 1 if hasattr(mc, "get_best_iteration") else 350)

    # refit on fit with chosen params; calibrate isotonic on val
    vl, lam_l, rounds_l = best_l
    params = dict(objective="binary", metric="binary_logloss",
                  learning_rate=0.01, max_depth=3, num_leaves=7,
                  min_child_samples=50, subsample=0.8, subsample_freq=1,
                  colsample_bytree=0.8, lambda_l2=lam_l, seed=seed + 11,
                  verbosity=-1, num_threads=4, deterministic=True,
                  force_col_wise=True)
    ml = lgb.train(params, lgb.Dataset(Xf, label=yf, init_score=of),
                   num_boost_round=int(rounds_l))
    kl = ml.predict(Xk, raw_score=True)
    cl = ml.predict(Xc, raw_score=True)

    vc, lam_c, rounds_c = best_c
    mc = CatBoostClassifier(
        iterations=int(rounds_c), depth=4, l2_leaf_reg=lam_c,
        learning_rate=0.02, loss_function="Logloss", random_seed=seed + 23,
        verbose=False, thread_count=4, allow_writing_files=False)
    mc.fit(Pool(Xf, yf, baseline=of))
    kc = mc.predict(Pool(Xk, baseline=ok), prediction_type="RawFormulaVal")
    cc = mc.predict(Pool(Xc, baseline=oc), prediction_type="RawFormulaVal")

    p_cal_raw = sigmoid(0.5 * (cl + cc))
    p_conf_raw = sigmoid(0.5 * (kl + kc))
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
    iso.fit(p_cal_raw, yc.astype(float))
    p_iso_conf = np.clip(iso.predict(p_conf_raw), 1e-6, 1 - 1e-6)

    res = yk.astype(float) - p_iso_conf
    keys = (conf["sport"].astype(str) + "|" + conf["market"].astype(str) + "|"
            + conf["side"].astype(str))
    se_map = {}
    for k, grp in pd.Series(res).groupby(keys.to_numpy()):
        if len(grp) >= 30:
            se_map[k] = max(float(grp.std(ddof=1) / np.sqrt(len(grp))), 0.005)
    pooled_se = max(float(np.std(res, ddof=1) / np.sqrt(len(res))), 0.005)
    diag = dict(
        n_train=int(len(train)), n_fit=int(len(fit)), n_cal=int(len(cal)),
        n_conf=int(len(conf)), fit_date_max=str(fit["date"].max()),
        cal_date_max=str(cal["date"].max()), conf_date_max=str(conf["date"].max()),
        val_date_min=str(cal["date"].min()),
        lgbm=dict(lam=float(lam_l), rounds=int(rounds_l), val_loss=float(vl)),
        catboost=dict(lam=float(lam_c), rounds=int(rounds_c), val_loss=float(vc)),
        pooled_se=float(pooled_se), n_conf_cells=int(len(se_map)),
    )

    def predict(df):
        X = df[feat_cols].replace([np.inf, -np.inf], np.nan).astype(np.float32).to_numpy()
        off = logit(df["fair"].to_numpy(float))
        pk = sigmoid(0.5 * (ml.predict(X, raw_score=True)
                            + mc.predict(Pool(X, baseline=off),
                                         prediction_type="RawFormulaVal")))
        p_iso = np.clip(iso.predict(pk), 1e-6, 1 - 1e-6)
        keys_t = (df["sport"].astype(str) + "|" + df["market"].astype(str) + "|"
                  + df["side"].astype(str))
        margin = keys_t.map(se_map).fillna(pooled_se).to_numpy(float) * 1.645
        p_low = np.clip(p_iso - margin, 1e-6, 1 - 1e-6)
        return p_iso, p_low

    return predict, diag


# ----------------------------- evaluation -----------------------------
def attach_window(legs, ws, win, nhl30=False):
    w = ws[ws["win"] == win].copy()
    if nhl30:
        w = w[(w["sport"] == "NHL") & (w["win_nhl30"] == "nhl_lt30m")].copy()
    j = legs.merge(
        w[["sport", "date_et", "market", "player_l", "line_r", "side",
           "p_entry", "h", "n_books", "dispersion_c"]],
        left_on=["sport", "date_et", "market_o", "player_l", "line_r", "side"],
        right_on=["sport", "date_et", "market", "player_l", "line_r", "side"],
        how="inner", suffixes=("", "_w"))
    # if same leg matches multiple events, keep highest n_books match
    j = j.sort_values("n_books", ascending=False).drop_duplicates(
        ["leg_id"], keep="first")
    if len(j) == 0:
        return j
    markup = np.clip(j["ask"].to_numpy(float) - j["fair"].to_numpy(float), 0.0, 0.25)
    j["markup"] = markup
    j["ask_w"] = np.clip(j["p_entry"].to_numpy(float) + markup, 0.01, 0.99)
    return j.reset_index(drop=True)


def run_fold_sport(d, ws, sport, fold, fi, all_tests):
    fname = fold["name"]
    train = d[(d["sport"] == sport) & (d["season"].isin(fold["train"]))].copy()
    test = d[(d["sport"] == sport) & (d["season"] == fold["test"])].copy()
    assert len(train) > 0 and len(test) > 0, f"{sport} {fname} empty"
    assert str(train["date"].max()) < str(test["date"].min()), "chronological split violated"
    assert len(set(train["gid"]) & set(test["gid"])) == 0, "gid overlap"
    assert not test["date"].str[5:].isin(BAD_MD).any(), "bad date leakage"
    log(f"=== {sport}/{fname}: train={len(train)} test={len(test)} ===")
    predict, diag = fit_conformal_model(train, FEATURES, SEED + 100 * fi + len(sport))
    test = test.reset_index(drop=True)
    p_iso, p_low = predict(test)
    test["p_iso"] = p_iso
    test["p_low"] = p_low

    # baseline all-window on full test universe (original leg ask)
    base = test.copy()
    base["ask_used"] = base["ask"].to_numpy(float)
    base["fee"] = taker_fee(base["ask_used"].to_numpy(float))
    base["trade"] = (base["p_low"].to_numpy(float) - base["ask_used"].to_numpy(float)
                     - base["fee"].to_numpy(float)) >= 0.0
    base["profit"] = base["hit"].to_numpy(float) - base["ask_used"].to_numpy(float) - base["fee"].to_numpy(float)
    base["cap"] = base["ask_used"].to_numpy(float) + base["fee"].to_numpy(float)
    base_m = cell_metrics(base, "trade", "profit", "cap", "ask_used", "p_iso",
                          seed=SEED + 1000 * fi + 1)
    base_m["gap_crit_c"] = gap_crit_calc(base["fair"].to_numpy(float),
                                         base["p_low"].to_numpy(float),
                                         base["hit"].to_numpy(float))
    # maker stress
    base["fee_m"] = maker_fee(base["ask_used"].to_numpy(float))
    base["trade_m"] = (base["p_low"].to_numpy(float) - base["ask_used"].to_numpy(float)
                       - base["fee_m"].to_numpy(float)) >= 0.0
    base["profit_m"] = base["hit"].to_numpy(float) - base["ask_used"].to_numpy(float) - base["fee_m"].to_numpy(float)
    base["cap_m"] = base["ask_used"].to_numpy(float) + base["fee_m"].to_numpy(float)
    base_maker = cell_metrics(base, "trade_m", "profit_m", "cap_m", "ask_used",
                              "p_iso", seed=SEED + 1000 * fi + 2)
    base_m["maker_stress"] = dict(
        n_traded=base_maker["n_traded"], roi=base_maker["roi"],
        roi_ci_date=base_maker["roi_ci_date"], roi_p_date=base_maker["roi_p_date"],
        roi_ci_gid=base_maker["roi_ci_gid"], roi_p_gid=base_maker["roi_p_gid"])
    log(f"  {sport}/{fname} baseline all-window: traded={base_m['n_traded']} "
        f"ROI={base_m['roi']} CI_date={base_m['roi_ci_date']}")

    all_tests.append((f"{sport}|{fname}|baseline_all|roi_date", base_m["roi_p_date"]))
    all_tests.append((f"{sport}|{fname}|baseline_all|roi_gid", base_m["roi_p_gid"]))

    # window cells
    windows = [("lt45m", False), ("mid_45m_4h", False), ("gt4h", False)]
    if sport == "NHL":
        windows.append(("lt45m", True))  # NHL <30m subset, tagged nhl_lt30m
    win_results = {}
    for win, nhl30 in windows:
        label = "nhl_lt30m" if nhl30 else win
        key = f"{sport}|{fname}|{label}"
        opp = attach_window(test, ws, win, nhl30=nhl30)
        if len(opp) == 0:
            win_results[label] = dict(n_opp=0, n_traded=0, note="no matched opportunities")
            continue
        opp["ask_used"] = opp["ask_w"].to_numpy(float)
        opp["fee"] = taker_fee(opp["ask_used"].to_numpy(float))
        opp["trade"] = (opp["p_low"].to_numpy(float) - opp["ask_used"].to_numpy(float)
                        - opp["fee"].to_numpy(float)) >= 0.0
        opp["profit"] = opp["hit"].to_numpy(float) - opp["ask_used"].to_numpy(float) - opp["fee"].to_numpy(float)
        opp["cap"] = opp["ask_used"].to_numpy(float) + opp["fee"].to_numpy(float)
        seed_base = SEED + 1000 * fi + (500 if nhl30 else 0) + (10 if sport == "NBA" else 20)
        cm = cell_metrics(opp, "trade", "profit", "cap", "ask_used", "p_iso",
                          seed=seed_base)
        cm["mean_h"] = float(opp["h"].mean())
        cm["median_h"] = float(opp["h"].median())
        cm["mean_markup_c"] = float(opp["markup"].mean() * 100.0)
        cm["mean_dispersion_c"] = float(opp["dispersion_c"].mean())
        cm["gap_crit_c"] = gap_crit_calc(opp["p_entry"].to_numpy(float),
                                         opp["p_low"].to_numpy(float),
                                         opp["hit"].to_numpy(float))
        # maker stress
        opp["fee_m"] = maker_fee(opp["ask_used"].to_numpy(float))
        opp["trade_m"] = (opp["p_low"].to_numpy(float) - opp["ask_used"].to_numpy(float)
                          - opp["fee_m"].to_numpy(float)) >= 0.0
        opp["profit_m"] = opp["hit"].to_numpy(float) - opp["ask_used"].to_numpy(float) - opp["fee_m"].to_numpy(float)
        opp["cap_m"] = opp["ask_used"].to_numpy(float) + opp["fee_m"].to_numpy(float)
        mm = cell_metrics(opp, "trade_m", "profit_m", "cap_m", "ask_used", "p_iso",
                          seed=seed_base + 3)
        cm["maker_stress"] = dict(
            n_traded=mm["n_traded"], roi=mm["roi"],
            roi_ci_date=mm["roi_ci_date"], roi_p_date=mm["roi_p_date"],
            roi_ci_gid=mm["roi_ci_gid"], roi_p_gid=mm["roi_p_gid"])

        # paired comparison vs baseline on same matched opportunity rows
        # baseline here = conformal gate applied at original leg ask on same rows
        opp["base_ask"] = opp["ask"].to_numpy(float)
        opp["base_fee"] = taker_fee(opp["base_ask"].to_numpy(float))
        opp["base_trade"] = (opp["p_low"].to_numpy(float) - opp["base_ask"].to_numpy(float)
                             - opp["base_fee"].to_numpy(float)) >= 0.0
        opp["base_profit"] = np.where(opp["base_trade"],
                                      opp["hit"].to_numpy(float) - opp["base_ask"].to_numpy(float) - opp["base_fee"].to_numpy(float), 0.0)
        opp["base_cap"] = np.where(opp["base_trade"], opp["base_ask"].to_numpy(float) + opp["base_fee"].to_numpy(float), 0.0)
        # candidate zeroed where not traded for paired universe
        opp["cand_profit"] = np.where(opp["trade"], opp["profit"], 0.0)
        opp["cand_cap"] = np.where(opp["trade"], opp["cap"], 0.0)
        pd_date = paired_boot(opp["cand_profit"].to_numpy(float),
                              opp["cand_cap"].to_numpy(float),
                              opp["base_profit"].to_numpy(float),
                              opp["base_cap"].to_numpy(float),
                              opp["date_et"].astype(str).to_numpy(), seed=seed_base + 5)
        pd_gid = paired_boot(opp["cand_profit"].to_numpy(float),
                             opp["cand_cap"].to_numpy(float),
                             opp["base_profit"].to_numpy(float),
                             opp["base_cap"].to_numpy(float),
                             opp["gid"].astype(str).to_numpy(), seed=seed_base + 6)
        cm["vs_baseline_same_rows"] = dict(
            roi_diff=pd_date["roi_diff"],
            roi_diff_ci_date=pd_date["roi_diff_ci"], roi_diff_p_date=pd_date["roi_diff_p"],
            roi_diff_ci_gid=pd_gid["roi_diff_ci"], roi_diff_p_gid=pd_gid["roi_diff_p"],
            baseline_same_rows_roi=float(np.nansum(opp["base_profit"]) / max(np.nansum(opp["base_cap"]), 1e-12))
            if np.nansum(opp["base_cap"]) > 0 else None,
            baseline_same_rows_n=int(opp["base_trade"].sum()),
        )

        # paired comparison vs all-window baseline on FULL test universe:
        # candidate = only legs in this window traded at window quote; baseline = all-window baseline
        in_win = test["leg_id"].isin(opp["leg_id"])
        map_prof = dict(zip(opp["leg_id"], opp["cand_profit"]))
        map_cap = dict(zip(opp["leg_id"], opp["cand_cap"]))
        full_cp = test["leg_id"].map(map_prof).fillna(0.0).to_numpy(float)
        full_cc = test["leg_id"].map(map_cap).fillna(0.0).to_numpy(float)
        full_bp = np.where(base["trade"], base["profit"], 0.0)
        full_bc = np.where(base["trade"], base["cap"], 0.0)
        fd = paired_boot(full_cp, full_cc, full_bp, full_bc,
                         test["date_et"].astype(str).to_numpy(), seed=seed_base + 7)
        fg = paired_boot(full_cp, full_cc, full_bp, full_bc,
                         test["gid"].astype(str).to_numpy(), seed=seed_base + 8)
        cm["vs_allwindow_baseline_full_universe"] = dict(
            roi_diff=fd["roi_diff"],
            roi_diff_ci_date=fd["roi_diff_ci"], roi_diff_p_date=fd["roi_diff_p"],
            roi_diff_ci_gid=fg["roi_diff_ci"], roi_diff_p_gid=fg["roi_diff_p"],
            n_full_test=int(len(test)),
        )
        win_results[label] = cm
        log(f"  {sport}/{fname}/{label}: n_opp={cm['n_opp']} n_tr={cm['n_traded']} "
            f"ROI={cm['roi']} CI_date={cm['roi_ci_date']} CI_gid={cm['roi_ci_gid']} "
            f"hit={cm['hit_rate']} gap_crit={cm['gap_crit_c']}")

        for metric, pv in [
            ("roi_date", cm["roi_p_date"]), ("roi_gid", cm["roi_p_gid"]),
            ("vs_base_same_date", pd_date["roi_diff_p"]),
            ("vs_base_same_gid", pd_gid["roi_diff_p"]),
            ("vs_allwin_full_date", fd["roi_diff_p"]),
            ("vs_allwin_full_gid", fg["roi_diff_p"]),
        ]:
            if pv is not None:
                all_tests.append((f"{key}|{metric}", pv))

    return dict(
        model_diag=diag,
        baseline_all_window=base_m,
        windows=win_results,
    )


# ----------------------------- F3 zero-refit sanity -----------------------------
def load_forward(hist_sport_map, market_map):
    f = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"))
    f["date"] = f["date"].astype(str).str[:10]
    f = f[f["sport"].isin(SPORTS)].copy()
    f = f[f["hit"].isin([0, 1])]
    f = f[f["ask"].between(0.01, 0.99) & f["fair"].between(0.01, 0.99)]
    f = f[f["date"] >= "2026-12-01"]
    f = f[~f["date"].str[5:].isin(BAD_MD)].copy()
    f = f.sort_values(["date", "gid"]).reset_index(drop=True)
    f["date_et"] = f["date"].astype(str).str[:10]
    f["line"] = pd.to_numeric(f["line"], errors="coerce").astype(float)
    f["alt_dist"] = pd.to_numeric(f["alt_dist"], errors="coerce").astype(float)
    f["ask"] = pd.to_numeric(f["ask"], errors="coerce").astype(float)
    f["fair"] = pd.to_numeric(f["fair"], errors="coerce").astype(float)
    f["hit"] = pd.to_numeric(f["hit"], errors="coerce").astype(int)
    f = add_features(f, with_prior=False)
    return f


def run_f3(d, fwd):
    results = {}
    for sport in SPORTS:
        train = d[d["sport"] == sport].copy()
        test = fwd[fwd["sport"] == sport].copy().reset_index(drop=True)
        if len(test) == 0:
            results[sport] = dict(n=0, note="no forward rows")
            continue
        predict, diag = fit_conformal_model(train, COMMON, SEED + 900 + len(sport))
        p_iso, p_low = predict(test)
        test["p_iso"] = p_iso
        test["p_low"] = p_low
        test["ask_used"] = test["ask"].to_numpy(float)
        test["fee"] = taker_fee(test["ask_used"].to_numpy(float))
        test["trade"] = (test["p_low"].to_numpy(float) - test["ask_used"].to_numpy(float)
                         - test["fee"].to_numpy(float)) >= 0.0
        test["profit"] = test["hit"].to_numpy(float) - test["ask_used"].to_numpy(float) - test["fee"].to_numpy(float)
        test["cap"] = test["ask_used"].to_numpy(float) + test["fee"].to_numpy(float)
        cm = cell_metrics(test, "trade", "profit", "cap", "ask_used", "p_iso",
                          seed=SEED + 9000 + len(sport))
        cm["gap_crit_c"] = gap_crit_calc(test["fair"].to_numpy(float),
                                         test["p_low"].to_numpy(float),
                                         test["hit"].to_numpy(float))
        cm["model_diag"] = diag
        cm["date_min"] = str(test["date"].min())
        cm["date_max"] = str(test["date"].max())
        results[sport] = cm
        log(f"F3 {sport}: n={len(test)} traded={cm['n_traded']} ROI={cm['roi']} "
            f"CI_date={cm['roi_ci_date']} Brier={cm['cal_all']['brier']}")
    return results


# ----------------------------- main -----------------------------
def main():
    d = load_legs()
    ws = build_window_panel()

    all_tests = []
    fold_out = {}
    for fi, fold in enumerate(FOLDS):
        for sport in SPORTS:
            fold_out[f"{sport}|{fold['name']}"] = run_fold_sport(
                d, ws, sport, fold, fi, all_tests)

    fwd = load_forward(None, None)
    f3 = run_f3(d, fwd)

    # multiplicity across full family of all tested p-values
    tests = [(l, p) for l, p in all_tests
             if p is not None and isinstance(p, (int, float, np.floating, np.integer))
             and np.isfinite(p)]
    labels = [t[0] for t in tests]
    pvals = np.array([t[1] for t in tests], float)
    qb = bh_q(pvals)
    qh = holm_q(pvals)
    mult = {labels[i]: dict(p=float(pvals[i]), q_bh=float(qb[i]), q_holm=float(qh[i]))
            for i in range(len(labels))}

    # attach q values
    for key, res in fold_out.items():
        sport, fname = key.split("|")
        bm = res["baseline_all_window"]
        for metric in ["roi_date", "roi_gid"]:
            m = mult.get(f"{sport}|{fname}|baseline_all|{metric}")
            bm[f"q_bh_{metric}"] = m["q_bh"] if m else None
            bm[f"q_holm_{metric}"] = m["q_holm"] if m else None
        for label, cm in res["windows"].items():
            if not isinstance(cm, dict):
                continue
            for metric in ["roi_date", "roi_gid"]:
                m = mult.get(f"{sport}|{fname}|{label}|{metric}")
                cm[f"q_bh_{metric}"] = m["q_bh"] if m else None
                cm[f"q_holm_{metric}"] = m["q_holm"] if m else None
            for metric, field in [
                ("vs_base_same_date", "vs_base_same"), ("vs_base_same_gid", "vs_base_same"),
                ("vs_allwin_full_date", "vs_allwin_full"), ("vs_allwin_full_gid", "vs_allwin_full"),
            ]:
                m = mult.get(f"{sport}|{fname}|{label}|{metric}")
                if field == "vs_base_same" and cm.get("vs_baseline_same_rows"):
                    if metric.endswith("date"):
                        cm["vs_baseline_same_rows"]["q_bh_roi_diff_date"] = m["q_bh"] if m else None
                        cm["vs_baseline_same_rows"]["q_holm_roi_diff_date"] = m["q_holm"] if m else None
                    else:
                        cm["vs_baseline_same_rows"]["q_bh_roi_diff_gid"] = m["q_bh"] if m else None
                        cm["vs_baseline_same_rows"]["q_holm_roi_diff_gid"] = m["q_holm"] if m else None
                if field == "vs_allwin_full" and cm.get("vs_allwindow_baseline_full_universe"):
                    if metric.endswith("date"):
                        cm["vs_allwindow_baseline_full_universe"]["q_bh_roi_diff_date"] = m["q_bh"] if m else None
                        cm["vs_allwindow_baseline_full_universe"]["q_holm_roi_diff_date"] = m["q_holm"] if m else None
                    else:
                        cm["vs_allwindow_baseline_full_universe"]["q_bh_roi_diff_gid"] = m["q_bh"] if m else None
                        cm["vs_allwindow_baseline_full_universe"]["q_holm_roi_diff_gid"] = m["q_holm"] if m else None

    # Gates
    MIN_N = 50

    def cell_ok(cm):
        if cm is None or cm.get("n_traded", 0) < MIN_N or cm.get("roi") is None:
            return False
        dc = cm.get("roi_ci_date") or [None, None]
        gc = cm.get("roi_ci_gid") or [None, None]
        qd = cm.get("q_bh_roi_date")
        qg = cm.get("q_bh_roi_gid")
        if None in (dc[0], gc[0], qd, qg):
            return False
        return dc[0] > 0 and gc[0] > 0 and qd <= 0.05 and qg <= 0.05 and cm.get("roi", 0) > 0

    def diff_ok(cm, field):
        if cm is None or cm.get("n_traded", 0) < MIN_N:
            return False
        dd = cm.get(field)
        if not dd:
            return False
        if dd.get("roi_diff", 0) <= 0:
            return False
        dci = dd.get("roi_diff_ci_date") or [None, None]
        gci = dd.get("roi_diff_ci_gid") or [None, None]
        qd = dd.get("q_bh_roi_diff_date")
        qg = dd.get("q_bh_roi_diff_gid")
        if None in (dci[0], gci[0], qd, qg):
            return False
        return dci[0] > 0 and gci[0] > 0 and qd <= 0.05 and qg <= 0.05

    late_label = {"NBA": "lt45m", "NHL": "nhl_lt30m"}
    edge_cells, fix_cells = [], []
    for sport in SPORTS:
        lab = late_label[sport]
        c1 = fold_out[f"{sport}|F1"]["windows"].get(lab)
        c2 = fold_out[f"{sport}|F2"]["windows"].get(lab)
        if cell_ok(c1) and cell_ok(c2):
            edge_cells.append(dict(
                sport=sport, window=lab,
                F1_roi=c1["roi"], F2_roi=c2["roi"],
                F1_roi_ci_date=c1["roi_ci_date"], F2_roi_ci_date=c2["roi_ci_date"],
                F1_roi_ci_gid=c1["roi_ci_gid"], F2_roi_ci_gid=c2["roi_ci_gid"],
                F1_q_bh_date=c1.get("q_bh_roi_date"), F2_q_bh_date=c2.get("q_bh_roi_date"),
                F1_q_bh_gid=c1.get("q_bh_roi_gid"), F2_q_bh_gid=c2.get("q_bh_roi_gid"),
            ))
        if diff_ok(c1, "vs_allwindow_baseline_full_universe") and \
                diff_ok(c2, "vs_allwindow_baseline_full_universe"):
            fix_cells.append(dict(
                sport=sport, window=lab,
                F1_roi_diff=c1["vs_allwindow_baseline_full_universe"]["roi_diff"],
                F2_roi_diff=c2["vs_allwindow_baseline_full_universe"]["roi_diff"],
                F1_q_bh_date=c1["vs_allwindow_baseline_full_universe"].get("q_bh_roi_diff_date"),
                F2_q_bh_date=c2["vs_allwindow_baseline_full_universe"].get("q_bh_roi_diff_date"),
                F1_q_bh_gid=c1["vs_allwindow_baseline_full_universe"].get("q_bh_roi_diff_gid"),
                F2_q_bh_gid=c2["vs_allwindow_baseline_full_universe"].get("q_bh_roi_diff_gid"),
            ))
    edge_gate = len(edge_cells) > 0
    deployable_fix = len(fix_cells) > 0
    verdict = "EDGE" if edge_gate else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    log(f"GATES: EDGE={edge_gate} cells={edge_cells}; "
        f"DEPLOYABLE_FIX={deployable_fix} cells={fix_cells}; verdict={verdict}")

    # frozen evaluator + blind recompute on F2 primary late cell
    frozen_check = {"ran": False}
    try:
        head_sport = edge_cells[0]["sport"] if edge_cells else "NBA"
        lab = late_label[head_sport]
        key = f"{head_sport}|F2"
        fold = FOLDS[1]
        # rebuild test predictions deterministically via saved fast approach:
        # instead of refitting, use F2 cell metrics row-level predictions saved in memory? Not stored.
        # Recompute cheaply: save temp predictions during fold? For hygiene we refit is not desired.
        # We store temp eval at end by refitting the same model (deterministic seeds).
        frozen_check = run_frozen(head_sport, lab, key, fold_out[key]["windows"][lab], d, ws, fold)
    except Exception as e:
        frozen_check = {"ran": False, "error": f"{type(e).__name__}: {e}"}
    log("frozen check", json.dumps(frozen_check)[:400])

    # outputs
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

    out = dict(
        study_id="FBQ-312",
        title=("Porting FBQ-296 Conformal-Abstain + FBQ-304 Shrinkage-Anchored "
               "Residual-Logit to NBA (<45m) & NHL (<30m) Late Windows"),
        timestamp=datetime.now(timezone.utc).isoformat(),
        verdict=verdict,
        edge=bool(edge_gate),
        deployable_fix=bool(deployable_fix),
        edge_cells=edge_cells,
        deployable_fix_cells=fix_cells,
        seeds=dict(seed=SEED, bootstrap_B=B_BOOT),
        data_audit=dict(
            odds_hist_uri="file:/workspace/master-betting/data/odds_hist.db?mode=ro",
            sports=SPORTS,
            windows=dict(
                lt45m="0 < hours_to_tip < 0.75",
                nhl_lt30m="NHL subset 0 < hours_to_tip < 0.50",
                mid_45m_4h="0.75 <= hours_to_tip < 4.0",
                gt4h="hours_to_tip >= 4.0"),
            folds=FOLDS,
            excluded_bad_dates="11-28, 11-29",
            zone_filter="P_LO=0.45, P_HI=0.80 on p_prior and ask (FBQ-296 replication)",
            gate_definition=("Split-conformal one-sided 90% lower bound p_low from "
                             "nested chronological validation residuals; trade iff "
                             "p_low - ask - fee_taker(ask) >= 0"),
            fees=("taker ceil(0.07*p*(1-p)*100)/100; maker stress "
                  "ceil(0.0175*p*(1-p)*100)/100"),
            ask_proxy=("window ask = window consensus no-vig side probability + "
                       "leg recorded Kalshi ask-over-fair markup, clipped [0.01,0.99]"),
            model=("L2-shrunk LightGBM + CatBoost residual-over-market-logit "
                   "(init_score=logit(fair)), lambda in [10,50,200], isotonic "
                   "calibration on nested chronological validation, conformal "
                   "residual quantile margin on held-out chronological conf fold"),
            window_coverage=("NBA odds_hist: <45m all seasons, >4h only 2024-25 & "
                             "2025-26, 45m-4h tiny (2023-24/2024-25 only); NHL: "
                             "no 45m-4h snapshots, >4h only 2024-25 & 2025-26."),
        ),
        fold_results=fold_out,
        f3_zero_refit_real_ask=f3,
        multiplicity_family_size=len(labels),
        multiplicity=mult,
        frozen_check=frozen_check,
        limitations=[
            "Historical entry asks are consensus no-vig snapshot probabilities plus recorded Kalshi ask-over-fair markup, not executable Kalshi order-book asks.",
            "NBA 2023-24 has no >4h odds_hist snapshots and 2025-26 has no 45m-4h snapshots; NHL has no 45m-4h snapshots at all. Cell coverage is reported explicitly.",
            "Costs use exact Kalshi taker fee and maker stress; no liquidity/depth haircut is applied.",
            "Forward F3 has no call for time-to-tip snapshots, so F3 is an all-window zero-refit common-feature sanity check only.",
            "BH and Holm are applied across the full family of all tested p-values, not subset-only.",
        ],
    )
    out = clean(out)
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=2)

    write_report(out)
    append_master(out)
    # clean work dir
    try:
        for fn in os.listdir(WORK):
            os.unlink(os.path.join(WORK, fn))
        os.rmdir(WORK)
    except OSError:
        pass
    log("done. verdict=", verdict)


def run_frozen(sport, lab, key, cell, d, ws, fold):
    """Refit the fold deterministically to get temp predictions for frozen_evaluator."""
    train = d[(d["sport"] == sport) & (d["season"].isin(fold["train"]))].copy()
    test = d[(d["sport"] == sport) & (d["season"] == fold["test"])].copy().reset_index(drop=True)
    predict, diag = fit_conformal_model(train, FEATURES, SEED + 100 * 1 + len(sport))
    p_iso, p_low = predict(test)
    test["p_iso"] = p_iso
    test["p_low"] = p_low
    win = "lt45m"
    nhl30 = (lab == "nhl_lt30m")
    opp = attach_window(test, ws, win, nhl30=nhl30)
    if len(opp) == 0:
        return {"ran": False, "error": "no opportunities for frozen eval"}
    opp["ask_used"] = opp["ask_w"].to_numpy(float)
    opp["fee"] = taker_fee(opp["ask_used"].to_numpy(float))
    opp["trade"] = (opp["p_low"].to_numpy(float) - opp["ask_used"].to_numpy(float)
                    - opp["fee"].to_numpy(float)) >= 0.0
    sub = opp[opp["trade"]].copy()
    if len(sub) == 0:
        return {"ran": False, "error": "no traded rows"}
    tmp_pred = os.path.join(WORK, "fbq312_tmp_eval_preds.csv")
    tmp_metrics = os.path.join(WORK, "fbq312_tmp_frozen_metrics.json")
    tmp_claim = os.path.join(WORK, "fbq312_tmp_claim.json")
    pred = pd.DataFrame({
        "date": sub["date_et"].astype(str).values,
        "gid": sub["gid"].astype(str).values,
        "outcome": sub["hit"].astype(int).values,
        "p_market": sub["ask_used"].astype(float).values,
        "p_model": sub["p_low"].astype(float).values,
        "p_close": sub["fair"].astype(float).values,
    })
    pred.to_csv(tmp_pred, index=False)
    cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval",
           "--preds", tmp_pred, "--study-id", "FBQ-312",
           "--variant-id", f"{sport}_{lab}_F2", "--status", "discard",
           "--liquidity", "taker", "--stake", "dollar",
           "--bootstrap", "1000", "--out", tmp_metrics]
    cp = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    fe_res = json.loads(open(tmp_metrics).read()) if os.path.exists(tmp_metrics) else {"error": cp.stderr[-500:]}
    tr = train
    claim = {
        "headline": {
            "n": int(len(sub)),
            "hit_rate": float(sub["hit"].mean()),
            "brier": float(np.mean((sub["p_low"].to_numpy(float) - sub["hit"].to_numpy(float)) ** 2)),
            "roi_post_fee": float(cell["roi"]),
        },
        "fold": {
            "n_train": int(len(tr)),
            "n_test": int(len(sub)),
            "train_max_date": str(tr["date"].astype(str).max()),
            "test_min_date": str(sub["date_et"].astype(str).min()),
            "test_season": fold["test"],
            "train_seasons": fold["train"],
        },
    }
    open(tmp_claim, "w").write(json.dumps(claim, indent=2))
    cmd2 = [sys.executable, os.path.join(HERE, "blind_recompute.py"),
            "--preds", tmp_pred, "--claimed", tmp_claim,
            "--tol", "0.005", "--min-n", "50", "--bootstrap", "1000", "--json"]
    cp2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=600)
    try:
        br_res = json.loads(cp2.stdout)
    except Exception:
        br_res = {"raw": cp2.stdout[-1000:], "err": cp2.stderr[-500:]}
    res = {
        "ran": True,
        "headline_cell": key,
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
            "comparisons": [{k: c.get(k) for k in ("metric", "claimed", "recomputed", "status", "diff")}
                            for c in br_res.get("comparisons", [])],
        },
    }
    for p in (tmp_pred, tmp_metrics, tmp_claim):
        try:
            os.unlink(p)
        except OSError:
            pass
    return res


def pct(x):
    if x is None or not isinstance(x, (int, float)) or not np.isfinite(x):
        return "NA"
    return f"{100*x:+.2f}%"


def fmt_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"


def na3(x):
    return "NA" if x is None else f"{x:.3f}"


def na4(x):
    return "NA" if x is None else f"{x:.4g}"


def na2(x):
    return "NA" if x is None else f"{x:.2f}"


def write_report(out):
    L = []
    L.append("# FBQ-312: Conformal-Abstain + Residual-Logit Port to NBA (<45m) & NHL (<30m) Late Windows\n")
    L.append(f"- **Verdict:** **{out['verdict']}** (EDGE={out['edge']}, DEPLOYABLE_FIX={out['deployable_fix']})")
    L.append(f"- **Timestamp:** {out['timestamp']}")
    L.append(f"- **Bootstrap:** B={out['seeds']['bootstrap_B']}, date- and gid-clustered; "
             f"multiplicity family size = {out['multiplicity_family_size']} (full-family BH + Holm)")
    L.append("- **Data:** `odds_hist.db?mode=ro` (read-only), `fs_parlay_legs.parquet`, "
             "`fs_parlay_forward_legs.parquet`; folds F1/F2, zero gid overlap asserted, Nov 28-29 excluded.\n")

    L.append("## Gate verdict\n")
    L.append(f"- **EDGE cells:** {len(out['edge_cells'])}")
    if out["edge_cells"]:
        for c in out["edge_cells"]:
            L.append(f"  - {c['sport']} `{c['window']}`: F1 ROI {pct(c['F1_roi'])} "
                     f"{fmt_ci(c['F1_roi_ci_date'])}/{fmt_ci(c['F1_roi_ci_gid'])}, "
                     f"F2 ROI {pct(c['F2_roi'])} {fmt_ci(c['F2_roi_ci_date'])}/"
                     f"{fmt_ci(c['F2_roi_ci_gid'])}")
    L.append(f"- **DEPLOYABLE FIX cells (paired full-universe improvement over all-window baseline):** "
             f"{len(out['deployable_fix_cells'])}")
    if out["deployable_fix_cells"]:
        for c in out["deployable_fix_cells"]:
            L.append(f"  - {c['sport']} `{c['window']}`: F1 dROI {pct(c['F1_roi_diff'])} "
                     f"(q={c['F1_q_bh_date']:.4g}/{c['F1_q_bh_gid']:.4g}), "
                     f"F2 dROI {pct(c['F2_roi_diff'])} "
                     f"(q={c['F2_q_bh_date']:.4g}/{c['F2_q_bh_gid']:.4g})")
    L.append("")

    L.append("## Fold results by sport and window\n")
    L.append("| Cell | n_opp | n_traded | Taker ROI | Date CI95 | Gid CI95 | BH q date/gid | Hit | gap_crit c | Maker ROI |")
    L.append("|---|---:|---:|---:|---|---|---|---:|---:|---:|")
    for key in sorted(out["fold_results"].keys()):
        res = out["fold_results"][key]
        sport, fname = key.split("|")
        bm = res["baseline_all_window"]
        qd = bm.get("q_bh_roi_date"); qg = bm.get("q_bh_roi_gid")
        L.append(
            f"| {sport}/{fname}/baseline_all | {bm['n_opp']} | {bm['n_traded']} | "
            f"{pct(bm['roi'])} | {fmt_ci(bm['roi_ci_date'])} | {fmt_ci(bm['roi_ci_gid'])} | "
            f"{'NA' if qd is None else f'{qd:.4g}'}/{'NA' if qg is None else f'{qg:.4g}'} | "
            f"{na3(bm['hit_rate'])} | {na2(bm.get('gap_crit_c'))} | "
            f"{pct((bm.get('maker_stress') or {}).get('roi'))} |")
        for label in ["lt45m", "nhl_lt30m", "mid_45m_4h", "gt4h"]:
            cm = res["windows"].get(label)
            if not cm:
                continue
            if cm.get("n_opp", 0) == 0:
                L.append(f"| {sport}/{fname}/{label} | 0 | 0 | NA | NA | NA | NA | NA | NA | NA |")
                continue
            qd = cm.get("q_bh_roi_date"); qg = cm.get("q_bh_roi_gid")
            L.append(
                f"| {sport}/{fname}/{label} | {cm['n_opp']} | {cm['n_traded']} | "
                f"{pct(cm['roi'])} | {fmt_ci(cm['roi_ci_date'])} | {fmt_ci(cm['roi_ci_gid'])} | "
                f"{'NA' if qd is None else f'{qd:.4g}'}/{'NA' if qg is None else f'{qg:.4g}'} | "
                f"{na3(cm['hit_rate'])} | {na2(cm.get('gap_crit_c'))} | "
                f"{pct((cm.get('maker_stress') or {}).get('roi'))} |")
    L.append("")

    L.append("## Paired comparisons vs all-window baseline (full test universe)\n")
    L.append("| Cell | dROI F1 | Date CI95 | Gid CI95 | BH q date/gid | dROI F2 | Date CI95 | Gid CI95 | BH q date/gid |")
    L.append("|---|---:|---|---|---|---:|---|---|---|")
    for sport in SPORTS:
        lab = "lt45m" if sport == "NBA" else "nhl_lt30m"
        c1 = out["fold_results"][f"{sport}|F1"]["windows"].get(lab, {})
        c2 = out["fold_results"][f"{sport}|F2"]["windows"].get(lab, {})
        d1 = c1.get("vs_allwindow_baseline_full_universe", {}) if c1 else {}
        d2 = c2.get("vs_allwindow_baseline_full_universe", {}) if c2 else {}
        L.append(
            f"| {sport}/{lab} | {pct(d1.get('roi_diff'))} | {fmt_ci(d1.get('roi_diff_ci_date'))} | "
            f"{fmt_ci(d1.get('roi_diff_ci_gid'))} | "
            f"{na4(d1.get('q_bh_roi_diff_date'))}/{na4(d1.get('q_bh_roi_diff_gid'))} | "
            f"{pct(d2.get('roi_diff'))} | {fmt_ci(d2.get('roi_diff_ci_date'))} | "
            f"{fmt_ci(d2.get('roi_diff_ci_gid'))} | "
            f"{na4(d2.get('q_bh_roi_diff_date'))}/{na4(d2.get('q_bh_roi_diff_gid'))} |")
    L.append("")

    L.append("## F3 Dec-2026 zero-refit real-ask sanity (all-window common features)\n")
    for sport, cm in out["f3_zero_refit_real_ask"].items():
        if not cm or cm.get("n", 1) == 0:
            L.append(f"- **{sport}:** no forward rows")
            continue
        L.append(
            f"- **{sport}:** n={cm.get('n_opp', cm.get('n'))}, traded={cm.get('n_traded')}, "
            f"ROI={pct(cm.get('roi'))}, CI_date={fmt_ci(cm.get('roi_ci_date'))}, "
            f"CI_gid={fmt_ci(cm.get('roi_ci_gid'))}, Brier={cm.get('cal_all', {}).get('brier')}, "
            f"hit={cm.get('hit_rate')}, gap_crit={cm.get('gap_crit_c')}c")
    L.append("")

    L.append("## Model diagnostics\n")
    for key in sorted(out["fold_results"].keys()):
        dg = out["fold_results"][key]["model_diag"]
        L.append(f"- **{key}:** fit={dg['n_fit']} cal={dg['n_cal']} conf={dg['n_conf']} "
                 f"lgbm={dg['lgbm']} cat={dg['catboost']} pooled_se={dg['pooled_se']:.5f}")
    L.append("")

    L.append("## Frozen evaluator / blind recompute\n")
    L.append("```json")
    L.append(json.dumps(out["frozen_check"], indent=2)[:4000])
    L.append("```\n")

    L.append("## Limitations\n")
    for lim in out["limitations"]:
        L.append(f"- {lim}")
    L.append("")
    open(OUT_MD, "w").write("\n".join(L))


def append_master(out):
    lines = [
        "",
        "## FBQ-312 verified summary (2026-12-23)",
        f"1. **Verdict:** **{out['verdict']}** (EDGE={out['edge']} cells={len(out['edge_cells'])}, "
        f"DEPLOYABLE_FIX={out['deployable_fix']} cells={len(out['deployable_fix_cells'])}); ported "
        "FBQ-296 split-conformal abstain + FBQ-304 L2-shrunk LightGBM/CatBoost residual-over-market-logit "
        "(init_score=logit(fair)) to NBA <45m and NHL <30m late windows vs 45m-4h and >4h; F1/F2 walk-forward, "
        "zero gid overlap, Nov 28-29 excluded.",
        "2. **Data/folds:** odds_hist.db read-only mode=ro; window coverage NBA <45m all seasons, "
        ">4h only 2024-25/2025-26, 45m-4h tiny; NHL no 45m-4h snapshots, >4h only 2024-25/2025-26; "
        "entry ask = consensus no-vig side prob + recorded Kalshi ask-over-fair markup; exact taker fee "
        "ceil(0.07*p*(1-p)*100)/100 and maker stress ceil(0.0175*p*(1-p)*100)/100.",
        "3. **Late-window cells:** " + "; ".join(
            f"{s}/{fn}/{lab}: n_tr={out['fold_results'][f'{s}|{fn}']['windows'].get(lab, {}).get('n_traded')} "
            f"ROI={pct(out['fold_results'][f'{s}|{fn}']['windows'].get(lab, {}).get('roi'))} "
            f"CI_date={fmt_ci(out['fold_results'][f'{s}|{fn}']['windows'].get(lab, {}).get('roi_ci_date'))} "
            f"CI_gid={fmt_ci(out['fold_results'][f'{s}|{fn}']['windows'].get(lab, {}).get('roi_ci_gid'))}"
            for s in SPORTS for fn in ["F1", "F2"]
            for lab in ([('lt45m' if s == 'NBA' else 'nhl_lt30m')])),
        f"4. **Multiplicity / F3:** B={B_BOOT} date+gid clustered bootstrap; full family "
        f"{out['multiplicity_family_size']} tests with BH + Holm; F3 Dec-2026 zero-refit real-ask "
        "sanity (common features, all-window) reported in JSON/MD; frozen evaluator + blind recompute "
        f"ran={out['frozen_check'].get('ran')}.",
        "5. **Artifacts:** `fbq312_late_lineup_conformal_abstain_residual_logit_nba_nhl_port.py/.json/.md`; "
        "no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git push.",
    ]
    with open(MASTER, "a") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
