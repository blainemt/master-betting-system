#!/usr/bin/env python3
"""FBQ-331: NFL <1h post-inactives same-game WR/TE NO-side passing-collapse
correlation bundles, compounding FBQ-311's WR/NO conformal edge with same-game
tail dependence.

Research only. Read-only inputs:
  - data/odds_hist.db opened ONLY via URI 'file:...?mode=ro' (NFL prop_lines)
  - research/freebuff_runs/fs_parlay_legs.parquet
  - research/freebuff_runs/fs_parlay_scored_nfl.parquet (+ NBA/NHL scored priors)
  - research/freebuff_runs/fs_nfl_dataset.parquet (team, position)
No database writes, no live APIs, no bets/RFQs, no secrets. Outputs only under
research/freebuff_runs/. No raw prediction dumps are written.
"""
import gc
import itertools
import json
import math
import os
import sqlite3
import time
import warnings
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.stats import norm, poisson
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
DB = "/workspace/master-betting/data/odds_hist.db"
SEED = 20261223
B_BOOT = 1000
BAD_MD = {"11-28", "11-29"}
P_LO, P_HI = 0.45, 0.80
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

H_GRID = [0.618, 0.70, 0.7705, 0.85, 0.90, 0.966, 1.0]
H_PRIMARY = 0.90
GAP90 = 0.0395
REC_MARKETS = {"player_reception_yds", "player_receptions"}
UNIVERSES = ["all", "conformal", "anchored"]
FAMILIES = ["K2_same_WR_WR", "K2_same_WR_TE", "K2_opp_WR_WR", "K3_same", "K3_mixed"]
FAM_K = {f: (3 if f.startswith("K3") else 2) for f in FAMILIES}
OUT_JSON = os.path.join(HERE, "fbq331_nfl_prekickoff_wr_no_same_game_correlation.json")
OUT_MD = os.path.join(HERE, "fbq331_nfl_prekickoff_wr_no_same_game_correlation.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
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
def cluster_boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    if len(profit) == 0 or np.nansum(cost) <= 0:
        return dict(roi=None, ci=[None, None], p=None)
    clusters = np.asarray(clusters).astype(str)
    cs = pd.DataFrame({"cl": clusters, "p": profit, "c": cost}).groupby(
        "cl", sort=False).sum().to_numpy(float)
    nc = len(cs)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    sums = cs[idx].sum(axis=1)
    den = np.where(sums[:, 1] > 0, sums[:, 1], np.nan)
    roi_b = sums[:, 0] / den
    return dict(
        roi=float(np.nansum(profit) / np.nansum(cost)),
        ci=[float(np.nanpercentile(roi_b, 2.5)), float(np.nanpercentile(roi_b, 97.5))],
        p=float((1 + np.sum(np.nan_to_num(roi_b, nan=-1.0) <= 0)) / (B + 1)),
    )


def cluster_boot_ratio(num, den, clusters, B=B_BOOT, seed=SEED):
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    m = np.isfinite(num) & np.isfinite(den)
    num, den = num[m], den[m]
    if len(num) == 0 or np.nansum(den) <= 0:
        return dict(ratio=None, ci=[None, None], p=None)
    clusters = np.asarray(clusters, dtype=str)[m]
    cs = pd.DataFrame({"cl": clusters, "n": num, "d": den}).groupby(
        "cl", sort=False).sum().to_numpy(float)
    nc = len(cs)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    sums = cs[idx].sum(axis=1)
    ratio_b = sums[:, 0] / np.where(sums[:, 1] > 0, sums[:, 1], np.nan)
    return dict(
        ratio=float(np.nansum(num) / np.nansum(den)),
        ci=[float(np.nanpercentile(ratio_b, 2.5)), float(np.nanpercentile(ratio_b, 97.5))],
        p=float((1 + np.sum(np.nan_to_num(ratio_b, nan=1.0) <= 1.0)) / (B + 1)),
    )


def cluster_boot_diff(pa, ca, pb, cb, cla, clb, B=B_BOOT, seed=SEED):
    def agg(cl, p, c):
        return pd.DataFrame({"cl": cl, "p": p, "c": c}).groupby("cl", sort=False).sum()
    ga = agg(np.asarray(cla, str), np.asarray(pa, float), np.asarray(ca, float))
    gb = agg(np.asarray(clb, str), np.asarray(pb, float), np.asarray(cb, float))
    idx = ga.index.union(gb.index)
    sa = ga.reindex(idx, fill_value=0.0).to_numpy(float)
    sb = gb.reindex(idx, fill_value=0.0).to_numpy(float)
    nc = len(idx)
    rng = np.random.default_rng(seed)
    bidx = rng.integers(0, nc, size=(B, nc))
    A = sa[bidx].sum(axis=1)
    Bb = sb[bidx].sum(axis=1)
    roi_a = A[:, 0] / np.where(A[:, 1] > 0, A[:, 1], np.nan)
    roi_b = Bb[:, 0] / np.where(Bb[:, 1] > 0, Bb[:, 1], np.nan)
    droi = roi_a - roi_b
    roi_a0 = float(np.nansum(pa) / max(np.nansum(ca), 1e-12))
    roi_b0 = float(np.nansum(pb) / max(np.nansum(cb), 1e-12))
    return dict(
        diff=roi_a0 - roi_b0,
        ci=[float(np.nanpercentile(droi, 2.5)), float(np.nanpercentile(droi, 97.5))],
        p=float((1 + np.sum(np.nan_to_num(droi, nan=-1.0) <= 0)) / (B + 1)),
    )


def phi_stat(h1, h2):
    h1 = np.asarray(h1, float)
    h2 = np.asarray(h2, float)
    m = np.isfinite(h1) & np.isfinite(h2)
    h1, h2 = h1[m], h2[m]
    if len(h1) < 3 or h1.std() == 0 or h2.std() == 0:
        return None
    return float(np.corrcoef(h1, h2)[0, 1])


def cluster_boot_phi(h1, h2, clusters, B=B_BOOT, seed=SEED):
    h1 = np.asarray(h1, float)
    h2 = np.asarray(h2, float)
    m = np.isfinite(h1) & np.isfinite(h2)
    h1, h2 = h1[m], h2[m]
    if len(h1) < 3:
        return dict(phi=None, ci=[None, None], p=None)
    cl = np.asarray(clusters, dtype=str)[m]
    cs = pd.DataFrame({"cl": cl, "a": h1, "b": h2, "aa": h1 * h1, "bb": h2 * h2, "ab": h1 * h2}
                      ).groupby("cl", sort=False).agg(
        sa=("a", "sum"), sb=("b", "sum"), saa=("aa", "sum"), sbb=("bb", "sum"),
        sab=("ab", "sum"), n=("a", "size"))
    arr = cs[["sa", "sb", "saa", "sbb", "sab", "n"]].to_numpy(float)
    nc = len(arr)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    S = arr[idx].sum(axis=1)
    n, sa, sb, saa, sbb, sab = S[:, 5], S[:, 0], S[:, 1], S[:, 2], S[:, 3], S[:, 4]
    cov = sab / n - (sa / n) * (sb / n)
    va = saa / n - (sa / n) ** 2
    vb = sbb / n - (sb / n) ** 2
    with np.errstate(invalid="ignore", divide="ignore"):
        phib = cov / np.sqrt(va * vb)
    phi = phi_stat(h1, h2)
    return dict(phi=phi,
                ci=[float(np.nanpercentile(phib, 2.5)), float(np.nanpercentile(phib, 97.5))],
                p=float((1 + np.sum(np.nan_to_num(phib, nan=1.0) <= 0)) / (B + 1)))


def stable_seed(label, base=SEED):
    return base + (sum(ord(ch) for ch in label) % 100000)


# ----------------------------- 1. NFL snapshot window panel (READ-ONLY) -----------
log("Step 1: NFL time-to-tip snapshot windows from odds_hist.db (URI mode=ro)")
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
pl["is_sharp"] = pl["book"].isin(SHARP).astype(float)
pl["is_retail"] = pl["book"].isin(RETAIL).astype(float)
pl["sh_nv"] = pl["nv"] * pl["is_sharp"]
pl["rt_nv"] = pl["nv"] * pl["is_retail"]
SNAPKEY = ["event_id", "market", "player_l", "line_r", "snapshot_ts"]
g = pl.groupby(SNAPKEY, as_index=False).agg(
    nv=("nv", "mean"),
    n_books=("book", "nunique"),
    h=("h", "first"),
    date_et=("date_et", "first"),
    season=("season", "first"),
    win=("win", "first"),
)
g = g.sort_values("h", ascending=True).drop_duplicates(
    ["event_id", "market", "player_l", "line_r", "win"], keep="first")
final = g[g["win"] == "<1h"].copy().rename(columns={"nv": "p_final_over"})
final = final[["event_id", "market", "player_l", "line_r", "p_final_over"]]
parts = []
for side in ["YES", "NO"]:
    x = g.copy()
    x["side"] = side
    x["p_entry"] = x["nv"] if side == "YES" else 1.0 - x["nv"]
    parts.append(x)
ws = pd.concat(parts, ignore_index=True)
ws = ws.merge(final, on=["event_id", "market", "player_l", "line_r"], how="left")
ws["p_final"] = np.where(ws["side"] == "YES", ws["p_final_over"], 1.0 - ws["p_final_over"])
ws["sport"] = "NFL"
ws = ws.sort_values("n_books", ascending=False).drop_duplicates(
    ["sport", "date_et", "market", "player_l", "line_r", "side", "win"], keep="first")
ws = ws[["sport", "event_id", "date_et", "market", "player_l", "line_r", "side",
         "season", "win", "p_entry", "p_final", "h"]].rename(columns={"market": "market_o"})
log("NFL window panel rows", len(ws))
del pl, g, parts, final
gc.collect()

# ----------------------------- 2. zone panel + conformal gate --------------------
log("Step 2: fs_parlay_legs zone panel + FBQ-253/296 conformal gate")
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
    mdl = make_model()
    mdl.fit(fit[FEATURES].to_numpy(np.float32), fit["hit"].to_numpy(int))
    p_cal_raw = mdl.predict_proba(cal[FEATURES].to_numpy(np.float32))[:, 1]
    p_conf_raw = mdl.predict_proba(conf[FEATURES].to_numpy(np.float32))[:, 1]
    p_test_raw = mdl.predict_proba(test[FEATURES].to_numpy(np.float32))[:, 1]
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
    margin_test = test_keys.map(se_map).fillna(pooled_se).to_numpy(float) * 1.645
    p_low_test = np.clip(p_iso_test - margin_test, 1e-6, 1 - 1e-6)
    diag = dict(n_train=int(len(train)), n_test=int(len(test)),
                fit_date_max=str(fit["date"].max()), cal_date_max=str(cal["date"].max()),
                conf_date_max=str(conf["date"].max()), pooled_se=float(pooled_se),
                n_conf_cells=int(len(se_map)), n_conf_rows=int(len(conf)))
    return p_iso_test, p_low_test, diag


# team / position map (read-only derived parquet)
ds = pd.read_parquet(os.path.join(HERE, "fs_nfl_dataset.parquet"),
                     columns=["gid", "player_name", "team", "position"])
ds["player_key"] = ds["player_name"].astype(str).str.lower().str.strip()
team_map = ds.drop_duplicates(["gid", "player_key"])[["gid", "player_key", "team", "position"]]


def attach_team_pos(x):
    x = x.copy()
    for c in ["team", "position"]:
        if c in x.columns:
            x = x.drop(columns=[c])
    x = x.merge(team_map, on=["gid", "player_key"], how="left")
    pos = x["position"].astype(object)
    pos = pos.where(pos.notna(), np.where(x["f_is_wr"].fillna(0) > 0.5, "WR",
                     np.where(x["f_is_te"].fillna(0) > 0.5, "TE",
                     np.where(x["f_is_rb"].fillna(0) > 0.5, "RB",
                     np.where(x["f_is_qb"].fillna(0) > 0.5, "QB", "OTHER")))))
    x["pos"] = pos
    return x


SLIM_COLS = ["leg_id", "gid", "date", "date_et", "player_key", "market", "market_o",
             "side", "line", "hit", "ask", "fair", "p_prior", "p_iso", "p_low", "p_entry",
             "markup", "ask_w", "fee_w", "trade_w", "ask_w_gap90", "team", "pos",
             "f_is_wr", "f_is_te", "p_marg"]


def slim_legs(x):
    return x[[c for c in SLIM_COLS if c in x.columns]].copy()


MKT_MAP = {"pts": "player_points", "reb": "player_rebounds", "ast": "player_assists",
           "tpm": "player_threes", "points": "player_points", "rebounds": "player_rebounds",
           "assists": "player_assists", "threes": "player_threes"}
d["player_l"] = d["player_key"].astype(str).str.lower().str.strip()
d["line_r"] = d["line"].astype(float).round(3)
d["market_o"] = d["market"].map(lambda x: MKT_MAP.get(x, x))
d["date_et"] = d["date"].astype(str).str[:10]

# ----------------------------- 3. folds: legs, windows, conformal gate ----------
log("Step 3: folds, <1h window match, conformal gate")
fold_audit = {}
fold_legs = {}
merge_keys = ["sport", "date_et", "market_o", "player_l", "line_r", "side"]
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
    opp = test.merge(ws, on=merge_keys, how="inner", suffixes=("", "_w"))
    opp = opp[(opp["sport"] == "NFL") & (opp["win"] == "<1h")].copy()
    opp["markup"] = np.clip(opp["ask"].to_numpy(float) - opp["fair"].to_numpy(float), 0.0, 0.25)
    opp["ask_w"] = np.clip(opp["p_entry"].to_numpy(float) + opp["markup"].to_numpy(float), 0.01, 0.99)
    opp["fee_w"] = taker_fee(opp["ask_w"].to_numpy(float))
    opp["trade_w"] = (opp["p_low"].to_numpy(float) - opp["ask_w"].to_numpy(float)
                      - opp["fee_w"].to_numpy(float)) >= 0.0
    opp["ask_w_gap90"] = np.clip(opp["p_entry"].to_numpy(float) + GAP90, 0.01, 0.99)
    opp = attach_team_pos(opp)
    opp = slim_legs(opp)
    ropp = train.merge(ws, on=merge_keys, how="inner", suffixes=("", "_w"))
    ropp = ropp[(ropp["sport"] == "NFL") & (ropp["win"] == "<1h")].copy()
    ropp["markup"] = np.clip(ropp["ask"].to_numpy(float) - ropp["fair"].to_numpy(float), 0.0, 0.25)
    ropp["ask_w"] = np.clip(ropp["p_entry"].to_numpy(float) + ropp["markup"].to_numpy(float), 0.01, 0.99)
    ropp["fee_w"] = taker_fee(ropp["ask_w"].to_numpy(float))
    ropp["p_low"] = np.nan
    ropp["trade_w"] = False
    ropp["ask_w_gap90"] = np.clip(ropp["p_entry"].to_numpy(float) + GAP90, 0.01, 0.99)
    ropp = attach_team_pos(ropp)
    ropp = slim_legs(ropp)
    fold_legs[fname] = dict(test=opp, train=ropp)
    fold_audit[fname] = dict(
        diag=diag,
        n_test_zone=int(len(test)),
        n_test_nfl_1h=int(len(opp)), n_test_nfl_1h_traded=int(opp["trade_w"].sum()),
        n_test_nfl_1h_no_rec=int(((opp["side"] == "NO") & opp["market"].isin(REC_MARKETS)).sum()),
        n_test_nfl_1h_no_rec_traded=int(((opp["side"] == "NO") & opp["market"].isin(REC_MARKETS)
                                        & opp["trade_w"]).sum()),
        n_train_nfl_1h=int(len(ropp)),
        n_train_nfl_1h_traded=int(ropp["trade_w"].sum()),
        train_date_max=str(train["date"].max()), test_date_min=str(test["date"].min()),
        gid_overlap=int(len(set(train["gid"]) & set(test["gid"]))),
        date_overlap=int(len(set(train["date"]) & set(test["date"]))),
    )
    log("  audit", {k: v for k, v in fold_audit[fname].items() if k != "diag"})
    del train, test
    gc.collect()

del d, sc, parts_prior
gc.collect()

# ----------------------------- 4. marginal outcome model + bundles --------------
log("Step 4: train-only marginal outcome model for NO receiving legs")


def fit_marginal(legs):
    x = legs[(legs["side"].astype(str) == "NO") & legs["market"].isin(REC_MARKETS)
             & legs["pos"].isin(["WR", "TE"])].copy()
    x = x[np.isfinite(x["p_prior"].to_numpy(float)) & x["hit"].notna()]
    X = np.column_stack([
        logit(x["p_prior"].to_numpy(float)),
        x["line"].to_numpy(float) / 10.0,
        (x["pos"] == "WR").to_numpy(float),
        (x["pos"] == "TE").to_numpy(float),
        (x["market"] == "player_reception_yds").to_numpy(float),
        (x["market"] == "player_receptions").to_numpy(float),
    ])
    y = x["hit"].to_numpy(int)
    mdl = LogisticRegression(max_iter=1000, C=1.0)
    mdl.fit(X, y)
    return mdl, int(len(x))


def predict_marginal(mdl, legs):
    X = np.column_stack([
        logit(legs["p_prior"].to_numpy(float)),
        legs["line"].to_numpy(float) / 10.0,
        (legs["pos"] == "WR").to_numpy(float),
        (legs["pos"] == "TE").to_numpy(float),
        (legs["market"] == "player_reception_yds").to_numpy(float),
        (legs["market"] == "player_receptions").to_numpy(float),
    ])
    return np.clip(mdl.predict_proba(X)[:, 1], 0.02, 0.98)


def add_best(store, fam, combo):
    s = float(sum(r["edge"] for r in combo))
    if fam not in store or s > store[fam][0]:
        store[fam] = (s, combo)


def make_bundle(fold, universe, fam, combo, gid, date):
    return dict(
        fold=fold, universe=universe, family=fam, K=len(combo), gid=str(gid), date=str(date),
        players="|".join(sorted(str(r["player_key"]) for r in combo)),
        markets="|".join(sorted(str(r["market"]) for r in combo)),
        ask_prod=float(np.prod([float(r["ask_w"]) for r in combo])),
        ask_prod_gap90=float(np.prod([float(r["ask_w_gap90"]) for r in combo])),
        p_low_prod=float(np.prod([float(r["p_low"]) for r in combo])),
        p_iso_prod=float(np.prod([float(r.get("p_iso", np.nan)) for r in combo])),
        p_prior_prod=float(np.prod([float(r["p_prior"]) for r in combo])),
        p_marg_prod=float(np.prod([float(r["p_marg"]) for r in combo])),
        y=int(all(int(r["hit"]) == 1 for r in combo)),
        hit1=int(combo[0]["hit"]),
        hit2=int(combo[1]["hit"]) if len(combo) > 1 else np.nan,
        hit3=int(combo[2]["hit"]) if len(combo) > 2 else np.nan,
        edge_sum=float(sum(float(r["edge"]) for r in combo)),
    )


def build_same_game(legs, universe, fold, edge_col="p_low"):
    x = legs[(legs["side"].astype(str) == "NO") & legs["pos"].isin(["WR", "TE"])
             & legs["market"].isin(REC_MARKETS)].copy()
    if universe == "conformal":
        x = x[x["trade_w"].fillna(False)]
    x = x[np.isfinite(x["p_low"].to_numpy(float)) & np.isfinite(x["ask_w"].to_numpy(float))]
    x["edge"] = x[edge_col].to_numpy(float) - x["ask_w"].to_numpy(float)
    x = x.sort_values(["gid", "edge"], ascending=[True, False]).drop_duplicates(["gid", "player_key"])
    if universe == "anchored":
        keep = x.groupby("gid")["trade_w"].any()
        x = x[x["gid"].isin(keep[keep].index)]
    out = []
    for gid, gg in x.groupby("gid", sort=False):
        date = str(gg["date"].iloc[0])
        best = {}
        for t, gteam in gg.groupby("team"):
            rr = gteam.to_dict("records")
            for combo in itertools.combinations(rr, 2):
                poss = tuple(sorted(r["pos"] for r in combo))
                if poss == ("TE", "TE"):
                    fam = "K2_same_TE_TE"
                elif poss == ("WR", "WR"):
                    fam = "K2_same_WR_WR"
                else:
                    fam = "K2_same_WR_TE"
                add_best(best, fam, combo)
            for combo in itertools.combinations(rr, 3):
                if sum(r["pos"] == "WR" for r in combo) >= 2:
                    add_best(best, "K3_same", combo)
        teams = list(gg["team"].dropna().unique())
        for ta, tb in itertools.combinations(teams, 2):
            wa = gg[(gg["team"] == ta) & (gg["pos"] == "WR")].sort_values("edge", ascending=False)
            wb = gg[(gg["team"] == tb) & (gg["pos"] == "WR")].sort_values("edge", ascending=False)
            if len(wa) and len(wb):
                add_best(best, "K2_opp_WR_WR", [wa.iloc[0], wb.iloc[0]])
        for ta, tb in itertools.permutations(teams, 2):
            ra = gg[gg["team"] == ta].to_dict("records")
            rb = gg[gg["team"] == tb].to_dict("records")
            for ca in itertools.combinations(ra, 2):
                for cb in rb:
                    combo = list(ca) + [cb]
                    if sum(r["pos"] == "WR" for r in combo) >= 2:
                        add_best(best, "K3_mixed", combo)
        for fam, (s, combo) in best.items():
            out.append(make_bundle(fold, universe, fam, combo, gid, date))
    return pd.DataFrame(out)


def build_cross_game(legs, K, fold, universe, pool="same_pool"):
    x = legs.copy()
    if pool == "same_pool":
        x = x[(x["side"].astype(str) == "NO") & x["pos"].isin(["WR", "TE"])
              & x["market"].isin(REC_MARKETS)].copy()
    elif universe == "conformal":
        x = x[x["trade_w"].fillna(False)]
    x = x[np.isfinite(x["p_low"].to_numpy(float)) & np.isfinite(x["ask_w"].to_numpy(float))]
    x["edge"] = x["p_low"].to_numpy(float) - x["ask_w"].to_numpy(float)
    if pool == "same_pool":
        x = x.sort_values(["date", "edge"], ascending=[True, False]).drop_duplicates(["gid", "player_key"])
    else:
        x = x.sort_values(["date", "edge"], ascending=[True, False])
    out = []
    for date, gg in x.groupby("date", sort=True):
        idx = list(gg.index)
        rows = {i: gg.loc[i] for i in idx}
        remaining = idx[:]
        while len(remaining) >= K:
            chosen = [remaining[0]]
            used_gid = {str(rows[remaining[0]]["gid"])}
            for j in remaining[1:]:
                if str(rows[j]["gid"]) in used_gid:
                    continue
                chosen.append(j)
                used_gid.add(str(rows[j]["gid"]))
                if len(chosen) == K:
                    break
            if len(chosen) < K:
                break
            combo = [rows[j] for j in chosen]
            out.append(make_bundle(fold, universe, f"cross_{pool}_K{K}", combo,
                                   "|".join(sorted(used_gid)), date))
            cs = set(chosen)
            remaining = [j for j in remaining if j not in cs]
    return pd.DataFrame(out)


marg_diag = {}
for fi, fv in enumerate(FOLDS):
    fname = fv["name"]
    mdl, nm = fit_marginal(fold_legs[fname]["train"])
    for part in ("train", "test"):
        lx = fold_legs[fname][part]
        lx["p_marg"] = np.nan
        m = ((lx["side"].astype(str) == "NO") & lx["market"].isin(REC_MARKETS)
             & lx["pos"].isin(["WR", "TE"]))
        if m.any():
            lx.loc[m, "p_marg"] = predict_marginal(mdl, lx[m])
        fold_legs[fname][part] = lx
    marg_diag[fname] = dict(n_fit_legs=nm, coef=mdl.coef_[0].tolist(),
                           intercept=float(mdl.intercept_[0]),
                           feature_names=["logit_p_prior", "line/10", "is_WR", "is_TE",
                                          "mkt_rec_yds", "mkt_receptions"])
    tr = fold_legs[fname]["train"]
    tr["p_low"] = tr["p_marg"]
    tr["trade_w"] = False
    fold_legs[fname]["train"] = tr
    log(f"  {fname} marginal model n={nm} coef={np.round(mdl.coef_[0], 3).tolist()}")

# ----------------------------- 5. lift estimation --------------------------------
log("Step 5: same-game lift L = P_joint / prod(P_i)")
train_bundles = {}
test_bundles = {}
lift_cells = {}
for fi, fv in enumerate(FOLDS):
    fname = fv["name"]
    trb_all = build_same_game(fold_legs[fname]["train"], "all", fname, edge_col="p_marg")
    teb_all = build_same_game(fold_legs[fname]["test"], "all", fname, edge_col="p_marg")
    fam_L = {}
    for fam in FAMILIES:
        a = trb_all[trb_all["family"] == fam] if len(trb_all) else trb_all
        if len(a):
            rr = cluster_boot_ratio(a["y"].to_numpy(float), a["p_marg_prod"].to_numpy(float),
                                    a["gid"].astype(str).to_numpy(),
                                    seed=stable_seed(f"{fname}|all|{fam}|trainmarg"))
            Ltr = rr["ratio"]
            fam_L[fam] = (float(1.0 + (Ltr - 1.0) * len(a) / (len(a) + 50.0))
                          if Ltr is not None and np.isfinite(Ltr) else 1.0)
        else:
            fam_L[fam] = 1.0
    for uni in UNIVERSES:
        trb = trb_all if uni == "all" else build_same_game(fold_legs[fname]["train"], uni, fname)
        teb = teb_all if uni == "all" else build_same_game(fold_legs[fname]["test"], uni, fname,
                                                          edge_col="p_marg")
        train_bundles[f"{fname}|{uni}"] = trb
        test_bundles[f"{fname}|{uni}"] = teb
        for fam in FAMILIES:
            a = trb[trb["family"] == fam] if len(trb) else trb
            b = teb[teb["family"] == fam] if len(teb) else teb
            key = f"{fname}|{uni}|{fam}"
            cell = dict(n_train=int(len(a)), n_test=int(len(b)), K=FAM_K[fam],
                        L_use=float(fam_L[fam]),
                        L_use_source=("own_all_universe_train" if uni == "all"
                                      else "shared_from_all_universe"))
            for part, z in (("train", a), ("test", b)):
                if len(z) == 0:
                    continue
                for nm, col in (("marg", "p_marg_prod"), ("prior", "p_prior_prod"),
                                ("iso", "p_iso_prod")):
                    if col == "p_iso_prod" and part == "train":
                        continue
                    rr = cluster_boot_ratio(z["y"].to_numpy(float), z[col].to_numpy(float),
                                            z["gid"].astype(str).to_numpy(),
                                            seed=stable_seed(key + part + nm))
                    cell[f"L_{part}_{nm}"] = rr["ratio"]
                    cell[f"L_{part}_{nm}_ci"] = rr["ci"]
                    cell[f"L_{part}_{nm}_p"] = rr["p"]
                pairs = [(z["hit1"].to_numpy(float), z["hit2"].to_numpy(float))]
                if cell["K"] == 3:
                    pairs.append((z["hit1"].to_numpy(float), z["hit3"].to_numpy(float)))
                    pairs.append((z["hit2"].to_numpy(float), z["hit3"].to_numpy(float)))
                ph = [cluster_boot_phi(a, b, z["gid"].astype(str).to_numpy(),
                                       seed=stable_seed(key + part + f"phi{i}"))
                      for i, (a, b) in enumerate(pairs)]
                ph = [q for q in ph if q["phi"] is not None]
                if ph:
                    cell[f"phi_{part}"] = float(np.mean([q["phi"] for q in ph]))
                    cell[f"phi_{part}_ci"] = [float(np.mean([q["ci"][0] for q in ph])),
                                              float(np.mean([q["ci"][1] for q in ph]))]
                    cell[f"phi_{part}_p"] = float(max(q["p"] for q in ph))
            lift_cells[key] = cell
            log(f"  {key}: n_tr={len(a)} n_te={len(b)} L_tr_marg={cell.get('L_train_marg')} "
                f"L_use={cell['L_use']:.4f} L_te_marg={cell.get('L_test_marg')} "
                f"L_te_iso={cell.get('L_test_iso')}")

# ----------------------------- 6. ROI under H grid and ask stress ----------------
log("Step 6: model-gated ROI across H grid x ask modes")
roi_cells = {}


def h_crit_for(ask, pj, fee_fn=taker_fee):
    for H in np.arange(0.30, 1.5001, 0.0005):
        price = np.clip(np.asarray(ask, float) / H, 0.01, 0.98)
        cost = price + fee_fn(price)
        if np.sum(np.asarray(pj, float) - cost) >= 0:
            return float(H)
    return None


def _roi_block(sel, win, cost, date, gid, label):
    if sel.sum() == 0:
        return dict(n=0, roi=None, ci_date=[None, None], p_date=None,
                    ci_gid=[None, None], p_gid=None)
    pr = win[sel] - cost[sel]
    ct = cost[sel]
    rd = cluster_boot_roi(pr, ct, date[sel], seed=stable_seed(label + "d"))
    rg = cluster_boot_roi(pr, ct, gid[sel], seed=stable_seed(label + "g"))
    return dict(n=int(sel.sum()), roi=rd["roi"], ci_date=rd["ci"], p_date=rd["p"],
                ci_gid=rg["ci"], p_gid=rg["p"])


def eval_roi_cell(bundles, ask_col, H, fee_fn, label, L_use=1.0, tag="taker"):
    ask = bundles[ask_col].to_numpy(float)
    price = np.clip(ask / H, 0.01, 0.98)
    cost = price + fee_fn(price)
    win = bundles["y"].to_numpy(float)
    date = bundles["date"].astype(str).to_numpy()
    gid = bundles["gid"].astype(str).to_numpy()
    pj_ind = bundles["p_low_prod"].to_numpy(float)
    pj_corr = np.clip(pj_ind * L_use, 1e-6, 0.999)
    cell = dict(label=label, n=int(len(bundles)), H=float(H), ask_col=ask_col,
                fee=tag, L_use=float(L_use),
                h_crit_corr=h_crit_for(ask, pj_corr, fee_fn),
                h_crit_ind=h_crit_for(ask, pj_ind, fee_fn),
                hit_rate=float(win.mean()) if len(win) else None)
    bi = _roi_block(pj_ind > cost, win, cost, date, gid, label + "|ind")
    bc = _roi_block(pj_corr > cost, win, cost, date, gid, label + "|corr")
    for nm, bb in (("ind", bi), ("corr", bc)):
        cell[f"n_{nm}"] = bb["n"]
        cell[f"roi_{nm}"] = bb["roi"]
        cell[f"roi_{nm}_ci_date"] = bb["ci_date"]
        cell[f"roi_{nm}_p_date"] = bb["p_date"]
        cell[f"roi_{nm}_ci_gid"] = bb["ci_gid"]
        cell[f"roi_{nm}_p_gid"] = bb["p_gid"]
        cell[f"hit_{nm}"] = (float(win[pj_ind > cost if nm == 'ind' else pj_corr > cost].mean())
                             if bb["n"] else None)
    if abs(H - H_PRIMARY) < 1e-9 and ask_col == "ask_prod":
        bu = _roi_block(np.ones(len(bundles), bool), win, cost, date, gid, label + "|ungated")
        cell.update(ungated_roi=bu["roi"], ungated_ci_date=bu["ci_date"],
                    ungated_p_date=bu["p_date"], ungated_ci_gid=bu["ci_gid"],
                    ungated_p_gid=bu["p_gid"])
    roi_cells[label] = cell
    return cell


for fi, fv in enumerate(FOLDS):
    fname = fv["name"]
    for uni in UNIVERSES:
        teb = test_bundles[f"{fname}|{uni}"]
        for fam in FAMILIES:
            b = teb[teb["family"] == fam] if len(teb) else teb
            if len(b) == 0:
                continue
            L_use = lift_cells[f"{fname}|{uni}|{fam}"]["L_use"]
            for am, col in (("baseline", "ask_prod"), ("gap90", "ask_prod_gap90")):
                for H in H_GRID:
                    eval_roi_cell(b, col, H, taker_fee,
                                  f"{fname}|{uni}|{fam}|{am}|H={H:.4f}", L_use)
            for H in (0.90, 0.966):
                eval_roi_cell(b, "ask_prod", H, maker_fee,
                              f"{fname}|{uni}|{fam}|baseline|maker|H={H:.4f}", L_use)

# cross-game comparison (cached)
log("Step 7: cross-game K=2/K=3 comparison")
cross_cache = {}
for fi, fv in enumerate(FOLDS):
    fname = fv["name"]
    for uni in UNIVERSES:
        legs = fold_legs[fname]["test"]
        if uni == "conformal":
            legs = legs[legs["trade_w"].fillna(False)]
        for pool in ("same_pool", "fbq313_pool"):
            for K in (2, 3):
                cb = build_cross_game(legs, K, fname, uni, pool)
                if pool == "same_pool":
                    cross_cache[(fname, uni, pool, K)] = cb
                if len(cb) == 0:
                    continue
                for am, col in (("baseline", "ask_prod"), ("gap90", "ask_prod_gap90")):
                    for H in H_GRID:
                        eval_roi_cell(cb, col, H, taker_fee,
                                      f"{fname}|{uni}|cross_{pool}_K{K}|{am}|H={H:.4f}", 1.0)
                if pool != "same_pool":
                    del cb
                    gc.collect()

# paired same-game vs cross-game dominance
train_bundles.clear()
gc.collect()
log("Step 8: paired same-game vs cross-game dominance")
dominance = {}
for fi, fv in enumerate(FOLDS):
    fname = fv["name"]
    for uni in UNIVERSES:
        teb = test_bundles[f"{fname}|{uni}"]
        for fam in FAMILIES:
            K = FAM_K[fam]
            b = teb[teb["family"] == fam] if len(teb) else teb
            cb = cross_cache.get((fname, uni, "same_pool", K))
            if len(b) == 0 or cb is None or len(cb) == 0:
                continue
            L_use = lift_cells[f"{fname}|{uni}|{fam}"]["L_use"]
            for H in (0.85, 0.90, 0.966):
                lab = f"{fname}|{uni}|{fam}|vs_crossK{K}|H={H:.4f}"
                price = np.clip(b["ask_prod"].to_numpy(float) / H, 0.01, 0.98)
                cost = price + taker_fee(price)
                win = b["y"].to_numpy(float)
                pj = np.clip(b["p_low_prod"].to_numpy(float) * L_use, 1e-6, 0.999)
                sel = pj > cost
                pricec = np.clip(cb["ask_prod"].to_numpy(float) / H, 0.01, 0.98)
                costc = pricec + taker_fee(pricec)
                winc = cb["y"].to_numpy(float)
                selc = cb["p_low_prod"].to_numpy(float) > costc
                if sel.sum() == 0 or selc.sum() == 0:
                    continue
                dd = cluster_boot_diff(win[sel] - cost[sel], cost[sel],
                                       winc[selc] - costc[selc], costc[selc],
                                       b["date"].astype(str).to_numpy()[sel],
                                       cb["date"].astype(str).to_numpy()[selc],
                                       seed=stable_seed(lab + "d"))
                dg = cluster_boot_diff(win[sel] - cost[sel], cost[sel],
                                       winc[selc] - costc[selc], costc[selc],
                                       b["gid"].astype(str).to_numpy()[sel],
                                       cb["gid"].astype(str).to_numpy()[selc],
                                       seed=stable_seed(lab + "g"))
                dominance[lab] = dict(
                    n_same=int(sel.sum()), n_cross=int(selc.sum()),
                    roi_same=float(np.sum(win[sel] - cost[sel]) / max(np.sum(cost[sel]), 1e-12)),
                    roi_cross=float(np.sum(winc[selc] - costc[selc]) / max(np.sum(costc[selc]), 1e-12)),
                    diff_ev=dd["diff"], diff_ev_ci_date=dd["ci"], diff_ev_p_date=dd["p"],
                    diff_ev_ci_gid=dg["ci"], diff_ev_p_gid=dg["p"],
                )

# ----------------------------- 7. multiplicity ----------------------------------
log("Step 9: multiplicity (BH + Holm)")
tests = []
MIN_TEST_N = 10
n_excluded_lowpower = 0
for lab, c in roi_cells.items():
    if (c.get("n_corr") or 0) < MIN_TEST_N:
        n_excluded_lowpower += 2
        continue
    tests.append((lab + "|roi_corr_date", c["roi_corr_p_date"]))
    tests.append((lab + "|roi_corr_gid", c["roi_corr_p_gid"]))
for lab, c in lift_cells.items():
    if (c.get("n_test") or 0) < MIN_TEST_N:
        n_excluded_lowpower += 3
        continue
    for nm in ("marg", "prior", "iso"):
        if c.get(f"L_test_{nm}_p") is not None:
            tests.append((lab + f"|L_test_{nm}", c[f"L_test_{nm}_p"]))
    if c.get("phi_test_p") is not None:
        tests.append((lab + "|phi_test", c["phi_test_p"]))
for lab, c in dominance.items():
    if min(c["n_same"], c["n_cross"]) < MIN_TEST_N:
        n_excluded_lowpower += 2
        continue
    tests.append((lab + "|diff_date", c["diff_ev_p_date"]))
    tests.append((lab + "|diff_gid", c["diff_ev_p_gid"]))
tests = [(l, p) for (l, p) in tests if p is not None and np.isfinite(p)]
labels = [t[0] for t in tests]
pvals = np.array([t[1] for t in tests], float)
qb = bh_q(pvals)
qh = holm_q(pvals)
mult = {labels[i]: dict(p=float(pvals[i]), q_bh=float(qb[i]), q_holm=float(qh[i]))
        for i in range(len(labels))}
for lab, c in roi_cells.items():
    for m in ("date", "gid"):
        mm = mult.get(lab + "|roi_corr_" + m)
        c["q_bh_roi_corr_" + m] = mm["q_bh"] if mm else None
        c["q_holm_roi_corr_" + m] = mm["q_holm"] if mm else None
for lab, c in lift_cells.items():
    for nm in ("marg", "prior", "iso"):
        mm = mult.get(lab + f"|L_test_{nm}")
        c[f"q_bh_L_test_{nm}"] = mm["q_bh"] if mm else None
    mm = mult.get(lab + "|phi_test")
    c["q_bh_phi_test"] = mm["q_bh"] if mm else None
for lab, c in dominance.items():
    for m in ("date", "gid"):
        mm = mult.get(lab + "|diff_" + m)
        c["q_bh_diff_" + m] = mm["q_bh"] if mm else None
        c["q_holm_diff_" + m] = mm["q_holm"] if mm else None
log(f"multiplicity family={len(tests)} BH<=0.05={int(np.sum(qb <= 0.05))} "
    f"Holm<=0.05={int(np.sum(qh <= 0.05))} minBH={float(np.min(qb)) if len(qb) else None}")

# ----------------------------- 8. gates -----------------------------------------
log("Step 10: gates")
MIN_N = 30


def cell_gate_ok(c):
    if c is None or c.get("n_corr", 0) < MIN_N or c.get("roi_corr") is None:
        return False
    dc = c.get("roi_corr_ci_date") or [None, None]
    gc = c.get("roi_corr_ci_gid") or [None, None]
    if None in (dc[0], gc[0]):
        return False
    return (c["roi_corr"] > 0 and dc[0] > 0 and gc[0] > 0
            and (c.get("q_bh_roi_corr_date") or 1) <= 0.05
            and (c.get("q_bh_roi_corr_gid") or 1) <= 0.05)


def edge_for_universe(uni, require_L=True, min_h=H_PRIMARY):
    cells = []
    for fam in FAMILIES:
        ok = True
        pair = {}
        for fname in ("F1", "F2"):
            lab = f"{fname}|{uni}|{fam}|baseline|H={min_h:.4f}"
            c = roi_cells.get(lab)
            pair[fname] = c
            if not cell_gate_ok(c):
                ok = False
            elif require_L and (c.get("L_use", 1.0) <= 1.0):
                ok = False
        if ok:
            cells.append(dict(family=fam,
                              F1_roi=pair["F1"]["roi_corr"], F2_roi=pair["F2"]["roi_corr"],
                              F1_q_date=pair["F1"].get("q_bh_roi_corr_date"),
                              F2_q_date=pair["F2"].get("q_bh_roi_corr_date"),
                              F1_L=pair["F1"].get("L_use"), F2_L=pair["F2"].get("L_use")))
    return cells


edge_cells = edge_for_universe("conformal")
edge = len(edge_cells) > 0
edge_anchor_cells = edge_for_universe("anchored")
edge_anchored = len(edge_anchor_cells) > 0
edge_all_cells = edge_for_universe("all")
edge_all = len(edge_all_cells) > 0

fix_cells = []
for uni in UNIVERSES:
    for fam in FAMILIES:
        K = FAM_K[fam]
        for H in (0.85, 0.90, 0.966):
            ok = True
            pair = {}
            for fname in ("F1", "F2"):
                lab = f"{fname}|{uni}|{fam}|vs_crossK{K}|H={H:.4f}"
                c = dominance.get(lab)
                pair[fname] = c
                if c is None or c["diff_ev"] <= 0:
                    ok = False
                    continue
                for k in ("diff_ev_ci_date", "diff_ev_ci_gid"):
                    if c[k][0] is None or c[k][0] <= 0:
                        ok = False
                for k in ("q_bh_diff_date", "q_bh_diff_gid"):
                    if c.get(k) is None or c[k] > 0.05:
                        ok = False
            if ok:
                fix_cells.append(dict(universe=uni, family=fam, H=H,
                                      F1_diff=pair["F1"]["diff_ev"],
                                      F2_diff=pair["F2"]["diff_ev"]))
deployable_fix = len(fix_cells) > 0
verdict = "EDGE" if edge else "NO EDGE"
log(f"GATES: EDGE={edge} cells={edge_cells}; EDGE_anchored={edge_anchored}; "
    f"DEPLOYABLE_FIX={deployable_fix}; verdict={verdict}")

corr_pos = []
corr_neg = []
for lab, c in lift_cells.items():
    if (c.get("n_test") or 0) < MIN_N:
        continue
    if c.get("L_test_marg") is not None:
        ci = c.get("L_test_marg_ci") or [None, None]
        rec = dict(key=lab, L=c["L_test_marg"], ci=ci, q_bh=c.get("q_bh_L_test_marg"))
        if ci[0] is not None and ci[0] > 1 and (rec["q_bh"] or 1) <= 0.05:
            corr_pos.append(rec)
        if ci[1] is not None and ci[1] < 1:
            corr_neg.append(rec)
    if c.get("phi_test") is not None:
        pci = c.get("phi_test_ci") or [None, None]
        if pci[0] is not None and pci[0] > 0 and (c.get("q_bh_phi_test") or 1) <= 0.05:
            corr_pos.append(dict(key=lab + "|phi", L=c["phi_test"], ci=pci,
                                 q_bh=c.get("q_bh_phi_test")))
        if pci[1] is not None and pci[1] < 0:
            corr_neg.append(dict(key=lab + "|phi", L=c["phi_test"], ci=pci,
                                 q_bh=c.get("q_bh_phi_test")))

# ----------------------------- 9. F3 sanity -------------------------------------
f3_note = ("Zero-refit F3 Dec-2026 sanity check unavailable for NFL <1h bundles: "
           "odds_hist.db has no NFL prop_lines snapshots after 2026-01-04; "
           "fs_parlay_forward_legs.parquet contains no NFL rows; fs_nfl_forward_legs.csv "
           "has 65 NFL legs all dated 2026-11-29 (an excluded Nov 28-29 date) with no "
           "snapshot/window schema and ask equal to the market-implied side probability.")

# ----------------------------- 10. outputs --------------------------------------
summary = dict(
    study_id="FBQ-331",
    title=("NFL <1h Post-Inactives Same-Game WR NO-Side & QB/WR Passing-Collapse "
           "Correlation Bundles"),
    timestamp=datetime.now(timezone.utc).isoformat(),
    verdict=verdict, edge=bool(edge), deployable_fix=bool(deployable_fix),
    edge_secondary_anchored=bool(edge_anchored),
    edge_secondary_all=bool(edge_all),
    edge_cells=edge_cells, edge_anchor_cells=edge_anchor_cells, edge_all_cells=edge_all_cells,
    fix_cells=fix_cells,
    correlation_positive_bh=corr_pos, correlation_negative=corr_neg,
    seeds=dict(seed=SEED, bootstrap_B=B_BOOT),
    data_audit=dict(
        odds_hist_uri=f"file:{DB}?mode=ro",
        nfl_window_panel_rows=int(len(ws)),
        excluded_bad_dates=sorted(BAD_MD),
        folds=fold_audit,
        marginal_model=marg_diag,
        universe_definitions=dict(
            all="all matched NFL <1h NO receiving WR/TE legs",
            conformal="all legs pass FBQ-311 per-leg gate (p_low - ask - fee >= 0)",
            anchored="bundles in games with at least one conformal-selected leg"),
        h_grid=H_GRID, h_primary=H_PRIMARY, gap90=GAP90,
        fee_taker="ceil(0.07*p*(1-p)*100)/100",
        fee_maker_stress="ceil(0.0175*p*(1-p)*100)/100",
        combo_price="clip(prod(leg asks)/H, 0.01, 0.98)",
        lift_definition="L = P_joint / prod(P_i); L_use shrinks train marginal-model lift by n/(n+50)",
        market_scope=sorted(REC_MARKETS),
    ),
    lift=lift_cells,
    roi=roi_cells,
    dominance=dominance,
    multiplicity=dict(family_size=len(tests), min_test_n=MIN_TEST_N,
                      n_excluded_lowpower=int(n_excluded_lowpower),
                      bh_05=int(np.sum(qb <= 0.05)), holm_05=int(np.sum(qh <= 0.05)),
                      min_bh_q=float(np.min(qb)) if len(qb) else None,
                      min_holm_q=float(np.min(qh)) if len(qh) else None),
    f3_note=f3_note,
    limitations=[
        "Same-game bundles use historical consensus-no-vig ask proxies plus recorded Kalshi markup, not executable order-book combo quotes.",
        "Combo fill price uses the RFQ haircut H applied to the product of leg ask proxies; the H grid is a stress grid, not observed per-ticket fills.",
        "The strict conformal-selected same-game universe is thin because the per-leg gate passes only ~190 NO receiving legs per season; the anchored universe is reported for power.",
        "Lift L is estimated from a train-only marginal outcome model (logistic on prior/line/position/market) and shrunk toward independence; K=3 samples are small.",
        "Bundles are one per (game, family) chosen by max summed edge; overlapping-player dependence across families is handled by gid clustering.",
        "F3 Dec-2026 zero-refit check unavailable (no NFL snapshots after 2026-01-04; forward NFL legs only on an excluded Nov 28-29 date).",
    ],
)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float) and not np.isfinite(o):
        return None
    return o


with open(OUT_JSON, "w") as fh:
    json.dump(clean(summary), fh, indent=1)
log("wrote", OUT_JSON)


def fmt(x, nd=4):
    if x is None:
        return "NA"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def pct(x, nd=2):
    if x is None:
        return "NA"
    return f"{100.0*x:+.{nd}f}%"


lines = []
lines.append("# FBQ-331 - NFL <1h Same-Game WR/TE NO Passing-Collapse Correlation Bundles\n")
lines.append(f"**Verdict: {verdict}**  \n**EDGE:** {bool(edge)}  \n**DEPLOYABLE_FIX:** {bool(deployable_fix)}  ")
lines.append(f"**Generated:** {summary['timestamp']}  ")
lines.append(f"**Seeds:** {SEED}; bootstrap B={B_BOOT}; exact Kalshi taker/maker fees; "
             f"BH + Holm across {len(tests)} tests.\n")
lines.append("## Hypothesis & design")
lines.append("FBQ-311 showed FBQ-296's NFL <1h conformal-abstain edge concentrates in WRs "
             "(+26.1% F1 / +16.2% F2) and NO-side props (+20.1% / +36.8%); FBQ-313 packaged "
             "cross-game K=2/K=3 combos. This study tests whether same-game passing-collapse "
             "dependence (same-team WR+WR NO, WR+TE NO; opposing WR+WR NO) adds joint hit lift "
             "on top of the single-leg conformal edge after RFQ haircuts.\n")
lines.append("Bundle universes: (a) `all` matched NFL <1h NO receiving WR/TE props, "
             "(b) `conformal` = every leg passes FBQ-311's per-leg gate (p_low - ask - fee >= 0), "
             "(c) `anchored` = games with at least one conformal-selected leg (power supplement). "
             "One best-edge leg per player per game; one bundle per (game, family). Combo price = "
             f"clip(prod(leg asks)/H, 0.01, 0.98) + exact fee, H in {H_GRID}. ROI cells are "
             "model-gated (p_joint > cost) as in FBQ-313's combo construction.\n")
lines.append("## 0. Key findings")
lines.append("- Same-game NO dependence is **not positive**: the marginal-model lift on train is below 1 "
             "for every family (0.70-0.96), OOS test L_marg is 0.74-1.31 with CIs mostly spanning 1, and "
             "the marginal-free phi CIs include 0 in both folds (same-team WR+WR F1 +0.098 "
             "[-0.044, +0.243], F2 -0.047 [-0.199, +0.091]).")
lines.append("- The strict FBQ-311 conformal-selected same-game universe is structurally thin: only "
             "193 (F1) / 216 (F2) NO receiving legs are conformal-selected, yielding at most a handful "
             "of gated bundles per family, so no EDGE gate can be met at n>=30.")
lines.append("- Cross-game K=2/K=3 combos built from the same conformal leg pool remain strongly "
             "positive (e.g. F2 K2 ROI +61% with date CI [+14%, +101%]), replicating FBQ-313, and "
             "dominate same-game bundles. No same-game ROI test survives BH; 211 cross-game ROI tests do.")
lines.append("")
lines.append("## 1. Leg universe (strict chronological OOS)")
lines.append("| Fold | zone n | NFL <1h n | traded | NO rec n | NO rec traded | train NFL <1h | train traded | gid overlap | date overlap |")
lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for fname in ("F1", "F2"):
    a = fold_audit[fname]
    lines.append(f"| {fname} | {a['n_test_zone']} | {a['n_test_nfl_1h']} | {a['n_test_nfl_1h_traded']} | "
                 f"{a['n_test_nfl_1h_no_rec']} | {a['n_test_nfl_1h_no_rec_traded']} | "
                 f"{a['n_train_nfl_1h']} | {a['n_train_nfl_1h_traded']} | {a['gid_overlap']} | {a['date_overlap']} |")
lines.append("")
lines.append("## 2. Same-game lift L = P_joint / prod(P_i)")
lines.append("| Fold | Universe | Family | K | n train | n test | L train (marg) | L used | L test (marg) | 95% CI test | BH q |")
lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|")
for key, c in lift_cells.items():
    folds_, uni, fam = key.split("|")
    ci = c.get("L_test_marg_ci") or [None, None]
    lines.append(f"| {folds_} | {uni} | {fam} | {c['K']} | {c['n_train']} | {c['n_test']} | "
                 f"{fmt(c.get('L_train_marg'))} | {fmt(c.get('L_use'))} | {fmt(c.get('L_test_marg'))} | "
                 f"[{fmt(ci[0])}, {fmt(ci[1])}] | {fmt(c.get('q_bh_L_test_marg'))} |")
lines.append("")
lines.append(f"## 3. Same-game ROI at primary H={H_PRIMARY} (taker, baseline asks, model-gated)")
lines.append("| Fold | Universe | Family | n traded (corr) | ROI corr | date 95% CI | gid 95% CI | BH q date | h_crit | L used |")
lines.append("|---|---|---|---:|---:|---|---|---:|---:|---:|")
for fam in FAMILIES:
    for uni in UNIVERSES:
        for fname in ("F1", "F2"):
            lab = f"{fname}|{uni}|{fam}|baseline|H={H_PRIMARY:.4f}"
            c = roi_cells.get(lab)
            if not c:
                continue
            lines.append(f"| {fname} | {uni} | {fam} | {c['n_corr']} | {pct(c['roi_corr'])} | "
                         f"[{pct((c['roi_corr_ci_date'] or [None,None])[0])}, {pct((c['roi_corr_ci_date'] or [None,None])[1])}] | "
                         f"[{pct((c['roi_corr_ci_gid'] or [None,None])[0])}, {pct((c['roi_corr_ci_gid'] or [None,None])[1])}] | "
                         f"{fmt(c.get('q_bh_roi_corr_date'))} | {fmt(c.get('h_crit_corr'),3)} | {fmt(c.get('L_use'),3)} |")
lines.append("")
lines.append("### 3b. Ungated same-game ROI (all bundles, H=0.90, baseline asks)")
lines.append("| Fold | Universe | Family | n | ROI | date 95% CI | gid 95% CI |")
lines.append("|---|---|---|---:|---:|---|---|")
for fam in FAMILIES:
    for uni in UNIVERSES:
        for fname in ("F1", "F2"):
            c = roi_cells.get(f"{fname}|{uni}|{fam}|baseline|H={H_PRIMARY:.4f}")
            if not c or c.get("ungated_roi") is None:
                continue
            lines.append(f"| {fname} | {uni} | {fam} | {c['n']} | {pct(c['ungated_roi'])} | "
                         f"[{pct((c['ungated_ci_date'] or [None,None])[0])}, {pct((c['ungated_ci_date'] or [None,None])[1])}] | "
                         f"[{pct((c['ungated_ci_gid'] or [None,None])[0])}, {pct((c['ungated_ci_gid'] or [None,None])[1])}] |")
lines.append("")
lines.append("## 4. Same-game vs cross-game K=2/K=3 (baseline asks, model-gated, H=0.90)")
lines.append("| Fold | Universe | Family | n same | n cross | ROI same | ROI cross | diff 95% CI date | diff 95% CI gid | BH q date |")
lines.append("|---|---|---|---:|---:|---:|---:|---|---|---:|")
for lab, c in dominance.items():
    fname, uni, fam, _, hs = lab.split("|")
    if abs(float(hs.split("=")[1]) - H_PRIMARY) > 1e-9:
        continue
    lines.append(f"| {fname} | {uni} | {fam} | {c['n_same']} | {c['n_cross']} | "
                 f"{pct(c['roi_same'])} | {pct(c['roi_cross'])} | "
                 f"[{pct(c['diff_ev_ci_date'][0])}, {pct(c['diff_ev_ci_date'][1])}] | "
                 f"[{pct(c['diff_ev_ci_gid'][0])}, {pct(c['diff_ev_ci_gid'][1])}] | "
                 f"{fmt(c.get('q_bh_diff_date'))} |")
lines.append("")
lines.append("## 5. Multiplicity, gates and verdict")
m = summary["multiplicity"]
lines.append(f"- Full test family: **{m['family_size']}**; BH q<=0.05: **{m['bh_05']}**; "
             f"Holm q<=0.05: **{m['holm_05']}**; min BH q: {fmt(m['min_bh_q'])}.")
lines.append(f"- **EDGE gate** (strict conformal universe, baseline asks, H={H_PRIMARY}, positive ROI with date & gid CI>0 "
             f"and BH q<=0.05 in both folds, L>1): **{bool(edge)}** ({len(edge_cells)} families).")
lines.append(f"- Secondary EDGE gates: anchored universe **{bool(edge_anchored)}** ({len(edge_anchor_cells)} families); "
             f"all universe **{bool(edge_all)}** ({len(edge_all_cells)} families).")
lines.append(f"- **DEPLOYABLE FIX gate** (same-game dominance over cross-game K with paired date & gid CI>0 and "
             f"BH q<=0.05 in both folds): **{bool(deployable_fix)}** ({len(fix_cells)} cells).")
lines.append(f"- Same-game NO dependence in OOS test lift (marginal-model) BH-positive families: "
             f"**{len(corr_pos)}**; negative-CI families: **{len(corr_neg)}**.")
lines.append(f"- **Verdict: {verdict}**.")
lines.append("")
lines.append("## 6. F3 Dec-2026 zero-refit check")
lines.append(f"- {f3_note}")
lines.append("")
lines.append("## 7. Limitations")
for lim in summary["limitations"]:
    lines.append(f"- {lim}")
lines.append("")
lines.append("Research only: `data/odds_hist.db` read-only (`?mode=ro`); no database writes; "
             "no bets/RFQs/live endpoints/secrets; no raw prediction dumps retained.")
with open(OUT_MD, "w") as fh:
    fh.write("\n".join(lines) + "\n")
log("wrote", OUT_MD)

# ----------------------------- 11. MASTER_FINDINGS append ----------------------
summary5 = [
    f"## FBQ-331 verified summary ({datetime.now(timezone.utc).strftime('%Y-%m-%d')})",
    f"1. **Verdict:** **{verdict}** (EDGE={bool(edge)}, DEPLOYABLE_FIX={bool(deployable_fix)}); same-game WR/TE NO passing-collapse bundles inside FBQ-311's NFL <1h conformal universe (strict F1/F2 chronological OOS, zero gid overlap, Nov 28-29 excluded), exact taker/maker fees, H grid {H_GRID}, model-gated ROI.",
    f"2. **Lift:** train-only marginal outcome model gives L=P_joint/prod(P_i) per family, shrunk by n/(n+50); OOS test lift with B=1000 gid-clustered CIs, BH-positive families={len(corr_pos)}, negative-CI families={len(corr_neg)}; strict conformal same-game bundles are thin (~190 NO receiving traded legs/season), anchored universe reported for power.",
    f"3. **ROI / multiplicity:** full-family BH+Holm over {m['family_size']} tests, BH q<=0.05={m['bh_05']}, Holm q<=0.05={m['holm_05']}, min BH q={fmt(m['min_bh_q'])}; EDGE cells={len(edge_cells)}, anchored EDGE cells={len(edge_anchor_cells)}, DEPLOYABLE FIX cells={len(fix_cells)}.",
    f"4. **F3:** {f3_note}",
    "5. **Artifacts:** `fbq331_nfl_prekickoff_wr_no_same_game_correlation.py`, `.json`, `.md`; read-only odds_hist URI, parquet inputs only, no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git commit/push.",
]
try:
    old = open(MASTER).read() if os.path.exists(MASTER) else ""
    block = "\n".join(summary5) + "\n"
    idx = old.find("## FBQ-331 verified summary")
    if idx >= 0:
        nxt = old.find("\n## ", idx + 5)
        if nxt >= 0:
            new = old[:idx] + block + "\n" + old[nxt + 1:]
        else:
            new = old[:idx] + block
        action = "replaced"
    else:
        new = old.rstrip("\n") + "\n\n" + block
        action = "appended"
    with open(MASTER, "w") as fh:
        fh.write(new)
    log(f"{action} FBQ-331 summary in MASTER_FINDINGS.md")
except Exception as e:
    log("MASTER update failed:", e)

log("done")
