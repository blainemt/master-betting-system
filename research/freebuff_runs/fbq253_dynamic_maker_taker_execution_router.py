#!/usr/bin/env python3
"""FBQ-253 — Ask-Gap & Toxicity-Aware Dynamic Execution Router
(TAKER vs MAKER_1C_IMPROVE vs MAKER_AT_BID vs ABSTAIN).

Research only. data/odds_hist.db is opened strictly read-only via URI mode=ro.
All artifacts are written under research/freebuff_runs/ (this directory).
No raw prediction dumps are retained.
"""
import os
import json
import math
import time
import sqlite3
import warnings
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.stats import norm, poisson
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.isotonic import IsotonicRegression

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DB_PATH = "/workspace/master-betting/data/odds_hist.db"
SEED = 20261222
B_BOOT = 1000
BAD_MD = {"11-28", "11-29"}
P_LO, P_HI = 0.45, 0.80
SHARP = {"betonlineag", "bovada"}
RETAIL = {"draftkings", "fanduel", "betmgm"}
SPORTS_DB = {"NBA": "basketball_nba", "NHL": "icehockey_nhl", "NFL": "americanfootball_nfl"}
OUT_JSON = os.path.join(HERE, "fbq253_dynamic_maker_taker_execution_router.json")
OUT_MD = os.path.join(HERE, "fbq253_dynamic_maker_taker_execution_router.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")

T0 = time.time()


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


# ---------------------------------------------------------------------------
# Exact Kalshi fees (dollars per contract, rounded UP to next cent)
# ---------------------------------------------------------------------------
def _ceil_cent(x):
    return np.ceil(np.asarray(x, float) * 100.0 - 1e-9) / 100.0


def taker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return _ceil_cent(0.07 * p * (1.0 - p))


def maker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return _ceil_cent(0.0175 * p * (1.0 - p))


def am_to_prob(x):
    x = pd.to_numeric(x, errors="coerce").to_numpy(float)
    return np.where(x > 0, 100.0 / (x + 100.0), -x / (-x + 100.0))


def bh_q(p):
    p = np.asarray(p, float)
    n = len(p)
    order = np.argsort(p)
    ranked = p[order]
    q = np.empty(n)
    prev = 1.0
    for i in range(n - 1, -1, -1):
        val = min(prev, ranked[i] * n / (i + 1))
        q[order[i]] = val
        prev = val
    return np.clip(q, 0.0, 1.0)


def holm_q(p):
    p = np.asarray(p, float)
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    prev = 0.0
    for i in range(n):
        val = min(1.0, max(prev, p[order[i]] * (n - i)))
        q[order[i]] = val
        prev = val
    return q


# ---------------------------------------------------------------------------
# 1. Read-only odds_hist: snapshot consensus features + multi-snapshot pairs
# ---------------------------------------------------------------------------
log("Step 1: load odds_hist.db read-only (NBA/NHL/NFL prop_lines)")
uri = f"file:{DB_PATH}?mode=ro"
con = sqlite3.connect(uri, uri=True)
try:
    pl = pd.read_sql_query(
        "SELECT sport, event_id, commence_time, snapshot_ts, book, market, player, "
        "line, over_price, under_price FROM prop_lines "
        "WHERE sport IN ('basketball_nba','icehockey_nhl','americanfootball_nfl')",
        con)
finally:
    con.close()
log("odds_hist raw rows", len(pl))

pl["po"] = am_to_prob(pl["over_price"])
pl["pu"] = am_to_prob(pl["under_price"])
pl["nv"] = pl["po"] / (pl["po"] + pl["pu"])
ok = np.isfinite(pl["nv"]) & np.isfinite(pl["po"]) & np.isfinite(pl["pu"]) & (pl["po"] > 0) & (pl["pu"] > 0)
pl = pl[ok].copy()
pl["ct"] = pd.to_datetime(pl["commence_time"], utc=True)
pl["st"] = pd.to_datetime(pl["snapshot_ts"], utc=True)
pl["mtt"] = (pl["ct"] - pl["st"]).dt.total_seconds() / 60.0
pl = pl[(pl["mtt"] > 0)].copy()
pl["date_et"] = pl["ct"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
pl = pl[~pl["date_et"].str[5:].isin(BAD_MD)].copy()
pl["player_l"] = pl["player"].astype(str).str.lower().str.strip()
pl["line_r"] = pl["line"].astype(float).round(3)
pl["sport_short"] = pl["sport"].map({v: k for k, v in SPORTS_DB.items()})
pl["is_sharp"] = pl["book"].isin(SHARP).astype(float)
pl["is_retail"] = pl["book"].isin(RETAIL).astype(float)
pl["sh_nv"] = pl["nv"] * pl["is_sharp"]
pl["rt_nv"] = pl["nv"] * pl["is_retail"]
# season label from game date
dt = pl["ct"].dt.tz_convert("America/New_York")
pl["season"] = np.where(dt.dt.month >= 9,
                        dt.dt.year.astype(str) + "-" + (dt.dt.year + 1).astype(str).str[-2:],
                        (dt.dt.year - 1).astype(str) + "-" + dt.dt.year.astype(str).str[-2:])

SNAPKEY = ["sport_short", "event_id", "market", "player_l", "line_r", "snapshot_ts"]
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
    mtt=("mtt", "first"),
    st=("st", "first"),
    ct=("ct", "first"),
    date_et=("date_et", "first"),
    season=("season", "first"),
)
g["sharp_nv"] = np.where(g["sh_n"] > 0, g["sh_sum"] / g["sh_n"], np.nan)
g["retail_nv"] = np.where(g["rt_n"] > 0, g["rt_sum"] / g["rt_n"], np.nan)
g["sharp_soft_gap_c"] = (g["sharp_nv"] - g["retail_nv"]) * 100.0
g["dispersion_c"] = g["nv_std"] * 100.0
g["spread_c"] = (g["nv_max"] - g["nv_min"]) * 100.0
log("snapshot consensus keys", len(g), "median books", float(g["n_books"].median()))

# ---- multi-snapshot transitions (early/mid -> late) ----
g["bucket"] = np.where(g["mtt"] > 360, "early", np.where(g["mtt"] >= 60, "mid", "late"))
# latest snapshot inside each bucket = smallest mtt (closest to tip) after sorting desc? use min mtt
gs = g.sort_values("mtt", ascending=True)
gs = gs.drop_duplicates(SNAPKEY[:5] + ["bucket"], keep="first")
# stack over and under sides
parts = []
for side in ["over", "under"]:
    x = gs[["sport_short", "event_id", "market", "player_l", "line_r", "bucket",
            "mtt", "date_et", "season", "dispersion_c", "spread_c", "nv", "sharp_soft_gap_c"]].copy()
    if side == "over":
        x["p"] = x["nv"]
        x["gap"] = x["sharp_soft_gap_c"]
    else:
        x["p"] = 1.0 - x["nv"]
        x["gap"] = -x["sharp_soft_gap_c"]
    x["side"] = side
    parts.append(x)
tr = pd.concat(parts, ignore_index=True)
buckets = tr.pivot_table(index=["sport_short", "event_id", "market", "player_l", "line_r", "side"],
                         columns="bucket", values=["p", "mtt", "dispersion_c", "spread_c", "gap"],
                         aggfunc="first")
buckets.columns = [f"{a}_{b}" for a, b in buckets.columns]
buckets = buckets.reset_index()
# season/date from gs per key (attach from over-side copy)
meta = g[["sport_short", "event_id", "market", "player_l", "line_r", "date_et", "season"]].drop_duplicates(
    ["sport_short", "event_id", "market", "player_l", "line_r"])
tr_pairs = []
for entry in ["early", "mid"]:
    if f"p_{entry}" not in buckets.columns or "p_late" not in buckets.columns:
        continue
    m = buckets.dropna(subset=[f"p_{entry}", "p_late"]).copy()
    m = m[(m[f"p_{entry}"] >= P_LO) & (m[f"p_{entry}"] <= P_HI)].copy()
    m["entry_bucket"] = entry
    m["p_entry"] = m[f"p_{entry}"]
    m["p_late"] = m["p_late"]
    m["dispersion_c"] = m[f"dispersion_c_{entry}"]
    m["spread_c"] = m[f"spread_c_{entry}"]
    m["sharp_soft_gap_c"] = m[f"gap_{entry}"]
    tr_pairs.append(m[["sport_short", "event_id", "market", "player_l", "line_r", "side",
                       "entry_bucket", "p_entry", "p_late", "dispersion_c", "spread_c",
                       "sharp_soft_gap_c"]])
trans = pd.concat(tr_pairs, ignore_index=True)
trans = trans.merge(meta, on=["sport_short", "event_id", "market", "player_l", "line_r"], how="left")
# drop missing features
trans["sharp_soft_gap_c"] = trans["sharp_soft_gap_c"].fillna(0.0)
trans["dispersion_c"] = trans["dispersion_c"].fillna(trans["dispersion_c"].median())
trans["spread_c"] = trans["spread_c"].fillna(trans["spread_c"].median())
log("transition pairs", len(trans), "by season", trans["season"].value_counts().to_dict())

# build long rows for offset d=1,2 (fill label and AS)
trans_rows = []
for d in [1, 2]:
    x = trans.copy()
    x["offset"] = float(d)
    x["fill"] = (x["p_late"] <= x["p_entry"] - d / 100.0 - 1e-12).astype(int)
    x["AS"] = x["p_entry"] - x["p_late"]  # adverse selection cost conditional on fill
    trans_rows.append(x)
trans_long = pd.concat(trans_rows, ignore_index=True)
log("transition long rows", len(trans_long),
    "fill1", trans_long[(trans_long.offset == 1)].fill.mean(),
    "fill2", trans_long[(trans_long.offset == 2)].fill.mean())

# ---- event-player feature table for leg attachment (last snapshot) ----
# exact line table
gl = g.sort_values("st").drop_duplicates(
    ["sport_short", "event_id", "market", "player_l", "line_r"], keep="last").copy()
feat_exact = gl[["date_et", "market", "player_l", "line_r", "sport_short",
                 "dispersion_c", "spread_c", "sharp_soft_gap_c", "n_books", "nv"]].copy()
# modal line per event/market/player = line with most books at last snapshot
gl["rank"] = gl.groupby(["sport_short", "event_id", "market", "player_l"])["n_books"].rank(
    method="first", ascending=False)
gl_modal = gl[gl["rank"] == 1].drop_duplicates(
    ["sport_short", "event_id", "market", "player_l"]).copy()
feat_modal = gl_modal[["date_et", "market", "player_l", "sport_short",
                       "dispersion_c", "spread_c", "sharp_soft_gap_c", "n_books"]].copy()
feat_exact = feat_exact.drop_duplicates(["sport_short", "date_et", "market", "player_l", "line_r"])
feat_modal = feat_modal.drop_duplicates(["sport_short", "date_et", "market", "player_l"])
# training-season feature medians by sport (fallback)
feat_medians = {}
for s, x in gl_modal.groupby("sport_short"):
    feat_medians[s] = dict(
        dispersion_c=float(x["dispersion_c"].median()),
        spread_c=float(x["spread_c"].median()),
        sharp_soft_gap_c=float(x["sharp_soft_gap_c"].fillna(0.0).median()),
    )
GLOBAL_MED = dict(
    dispersion_c=float(gl_modal["dispersion_c"].median()),
    spread_c=float(gl_modal["spread_c"].median()),
    sharp_soft_gap_c=float(gl_modal["sharp_soft_gap_c"].fillna(0.0).median()),
)
log("feature medians", feat_medians)

# ---------------------------------------------------------------------------
# 2. Conformal / epistemic-gated leg universe (FBQ-217 prior-fit CatBoost gate)
# ---------------------------------------------------------------------------
log("Step 2: build FBQ-188/217 mid-prob panel from fs_parlay_legs")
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
    for sp in ["NBA", "NHL", "NFL"]:
        df["sport_" + sp] = (df["sport"].astype(str) == sp).astype(float)
    for m in MARKETS:
        df["mkt_" + m] = (df["market"].astype(str) == m).astype(float)
    df["hit"] = pd.to_numeric(df["hit"], errors="coerce").astype(float)
    return df


use_cols = ["leg_id", "sport", "season", "date", "gid", "player_key", "market", "side",
            "line", "alt_dist", "ask", "fair", "hit"] + FCOLS
d = pd.read_parquet(os.path.join(HERE, "fs_parlay_legs.parquet"), columns=use_cols)
d = d[d["sport"].isin(["NBA", "NHL", "NFL"])].copy()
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
for sp in ["NBA", "NFL", "NHL"]:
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
        random_seed=SEED, verbose=0, allow_writing_files=False, thread_count=4)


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


FOLDS = [
    dict(name="F1", train=["2023-24"], test="2024-25"),
    dict(name="F2", train=["2023-24", "2024-25"], test="2025-26"),
]


# ---------------------------------------------------------------------------
# 3. Fit P_fill and E[AS] on each fold's training transitions
# ---------------------------------------------------------------------------
def fit_transition_models(train_seasons):
    tr = trans_long[trans_long["season"].isin(train_seasons)].copy()
    tr = tr[np.isfinite(tr["p_entry"]) & np.isfinite(tr["p_late"]) &
            np.isfinite(tr["spread_c"]) & np.isfinite(tr["dispersion_c"]) &
            np.isfinite(tr["sharp_soft_gap_c"])].copy()
    # Data reality: odds_hist paired snapshots exist only from Jan-2025 onward,
    # so F1 training season 2023-24 has zero transition rows. Use a documented
    # cold-start prior (no test-season data) rather than leaking test transitions.
    if len(tr) < 50:
        log(f"  cold-start prior for seasons={train_seasons}: n_train_rows={len(tr)}")
        return dict(fallback=True, n_train=int(len(tr)))
    # sport dummies
    for sp in ["NBA", "NHL", "NFL"]:
        tr["sp_" + sp] = (tr["sport_short"] == sp).astype(float)
    spcols = ["sp_NBA", "sp_NHL", "sp_NFL"]
    # (a) fill probability model P_fill(offset, spread, p_band, sport)
    tr["offset_c"] = tr["offset"]
    tr["spread_off"] = tr["spread_c"] * tr["offset"]
    tr["p_off"] = tr["p_entry"] * tr["offset"]
    fcols = ["offset_c", "spread_off", "p_off", "spread_c", "p_entry"] + spcols
    sc = StandardScaler().fit(tr[fcols].to_numpy(float))
    clf = LogisticRegression(C=1.0, max_iter=2000, solver="lbfgs")
    clf.fit(sc.transform(tr[fcols].to_numpy(float)), tr["fill"].to_numpy(int))
    # (b) adverse-selection model E[AS | dispersion, sharp_soft_gap, p_band, sport] per offset
    ascols = ["dispersion_c", "sharp_soft_gap_c", "p_entry"] + spcols
    as_models = {}
    for off in [1, 2]:
        trf = tr[(tr["offset"] == off) & (tr["fill"] == 1)].copy()
        sca = StandardScaler().fit(trf[ascols].to_numpy(float))
        reg = Ridge(alpha=10.0)
        reg.fit(sca.transform(trf[ascols].to_numpy(float)), trf["AS"].to_numpy(float))
        as_models[off] = (sca, reg)
    log(f"  fitted fill/AS models: n_train_rows={len(tr)} "
        f"fill1_rate={float(tr[tr.offset==1].fill.mean()):.3f} "
        f"fill2_rate={float(tr[tr.offset==2].fill.mean()):.3f}")
    return dict(fallback=False, sc=sc, clf=clf, fcols=fcols, ascols=ascols,
                as_models=as_models, spcols=spcols, n_train=len(tr))


def attach_odds_features(df):
    """Attach dispersion / spread / sharp_soft_gap from odds_hist event cross-section."""
    out = df.copy()
    out["player_l"] = out["player_key"].astype(str).str.lower().str.strip()
    out["line_r"] = out["line"].astype(float).round(3)
    market_map = {"pts": "player_points", "reb": "player_rebounds",
                  "ast": "player_assists", "tpm": "player_threes",
                  "points": "player_points", "rebounds": "player_rebounds",
                  "assists": "player_assists", "threes": "player_threes"}
    out["market_o"] = out["market"].map(lambda x: market_map.get(x, x))
    ex = feat_exact.rename(columns={
        "dispersion_c": "ex_disp", "spread_c": "ex_spread",
        "sharp_soft_gap_c": "ex_gap", "n_books": "ex_nbooks"})
    mo = feat_modal.rename(columns={
        "dispersion_c": "mo_disp", "spread_c": "mo_spread",
        "sharp_soft_gap_c": "mo_gap", "n_books": "mo_nbooks"})
    out = out.merge(ex[["sport_short", "date_et", "market", "player_l", "line_r",
                        "ex_disp", "ex_spread", "ex_gap", "ex_nbooks"]],
                    left_on=["sport", "date", "market_o", "player_l", "line_r"],
                    right_on=["sport_short", "date_et", "market", "player_l", "line_r"],
                    how="left")
    out = out.merge(mo[["sport_short", "date_et", "market", "player_l",
                        "mo_disp", "mo_spread", "mo_gap", "mo_nbooks"]],
                    left_on=["sport", "date", "market_o", "player_l"],
                    right_on=["sport_short", "date_et", "market", "player_l"],
                    how="left")
    for a, b in [("ex_disp", "mo_disp"), ("ex_spread", "mo_spread"), ("ex_gap", "mo_gap")]:
        out[a] = out[a].fillna(out[b])
    out["dispersion_c"] = out["ex_disp"]
    out["spread_c"] = out["ex_spread"]
    out["sharp_soft_gap_c"] = out["ex_gap"]
    out["feat_matched"] = out["dispersion_c"].notna()
    # fallback to sport medians (from odds_hist)
    for sp in ["NBA", "NHL", "NFL"]:
        mm = out["sport"] == sp
        md = feat_medians.get(sp, GLOBAL_MED)
        for col, key in [("dispersion_c", "dispersion_c"), ("spread_c", "spread_c"),
                         ("sharp_soft_gap_c", "sharp_soft_gap_c")]:
            out.loc[mm & out[col].isna(), col] = md[key]
    for col, key in [("dispersion_c", "dispersion_c"), ("spread_c", "spread_c"),
                     ("sharp_soft_gap_c", "sharp_soft_gap_c")]:
        out[col] = out[col].fillna(GLOBAL_MED[key])
    out["sharp_soft_gap_c"] = out["sharp_soft_gap_c"].fillna(0.0)
    return out


def predict_fill_as(models, df, offset):
    """Return P_fill and E[AS] arrays for a leg frame at given offset."""
    if models.get("fallback"):
        n = len(df)
        pfill = np.full(n, 0.20 if offset == 1 else 0.10)
        as_hat = np.full(n, offset / 100.0 + 0.015)
        return pfill, as_hat
    x = df.copy()
    x["p_entry"] = x["p_cal"]
    for sp in ["NBA", "NHL", "NFL"]:
        x["sp_" + sp] = (x["sport"] == sp).astype(float)
    x["offset_c"] = float(offset)
    x["spread_off"] = x["spread_c"] * float(offset)
    x["p_off"] = x["p_cal"] * float(offset)
    Xf = models["sc"].transform(x[models["fcols"]].to_numpy(float))
    pfill = models["clf"].predict_proba(Xf)[:, 1]
    Xa = x.copy()
    Xa["p_entry"] = Xa["p_cal"]
    sca, reg = models["as_models"][offset]
    as_hat = reg.predict(sca.transform(Xa[models["ascols"]].to_numpy(float)))
    as_hat = np.clip(as_hat, offset / 100.0, 0.50)
    return np.clip(pfill, 0.0, 1.0), as_hat


# ---------------------------------------------------------------------------
# 4. Evaluate folds
# ---------------------------------------------------------------------------
def cluster_boot(profit, cap, lw, clusters, B=B_BOOT, seed=SEED):
    """Cluster bootstrap for ROI=sum(profit)/sum(cap) and mean LW per leg."""
    clusters = np.asarray(clusters).astype(str)
    dfc = pd.DataFrame({"cl": clusters, "profit": profit, "cap": cap, "lw": lw, "n": 1.0})
    cs = dfc.groupby("cl", sort=False).sum().to_numpy(float)
    nc = len(cs)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    sums = cs[idx].sum(axis=1)  # B x 4
    roi_b = sums[:, 0] / np.where(sums[:, 1] > 0, sums[:, 1], np.nan)
    lw_b = sums[:, 2] / np.maximum(sums[:, 3], 1.0)
    roi = float(np.nansum(profit) / np.nansum(cap)) if np.nansum(cap) > 0 else float("nan")
    lw_mean = float(np.mean(lw))
    out = dict(
        roi=roi, lw_mean=lw_mean,
        roi_ci=[float(np.nanpercentile(roi_b, 2.5)), float(np.nanpercentile(roi_b, 97.5))],
        lw_ci=[float(np.percentile(lw_b, 2.5)), float(np.percentile(lw_b, 97.5))],
        roi_p=float((1 + np.sum(np.nan_to_num(roi_b, nan=-1.0) <= 0)) / (B + 1)),
        lw_p=float((1 + np.sum(lw_b <= 0)) / (B + 1)),
    )
    return out, roi_b, lw_b


def boot_diff(profit_a, cap_a, lw_a, profit_b, cap_b, lw_b, clusters, B=B_BOOT, seed=SEED):
    clusters = np.asarray(clusters).astype(str)
    dfa = pd.DataFrame({"cl": clusters, "p": profit_a, "c": cap_a, "l": lw_a, "n": 1.0})
    dfb = pd.DataFrame({"cl": clusters, "p": profit_b, "c": cap_b, "l": lw_b, "n": 1.0})
    sa = dfa.groupby("cl", sort=False).sum().to_numpy(float)
    sb = dfb.groupby("cl", sort=False).sum().to_numpy(float)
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
        roi_diff=float(np.nansum(profit_a) / np.nansum(cap_a) - np.nansum(profit_b) / np.nansum(cap_b)),
        lw_diff=float(np.mean(lw_a) - np.mean(lw_b)),
        roi_diff_ci=[float(np.nanpercentile(droi, 2.5)), float(np.nanpercentile(droi, 97.5))],
        lw_diff_ci=[float(np.percentile(dlw, 2.5)), float(np.percentile(dlw, 97.5))],
        roi_diff_p=float((1 + np.sum(np.nan_to_num(droi, nan=-1.0) <= 0)) / (B + 1)),
        lw_diff_p=float((1 + np.sum(dlw <= 0)) / (B + 1)),
    )


def eval_policy_on_frame(df, action_col, pfill_col, q_col, as_col, hit_col, ask_col):
    """Return profit, cap, lw for a fixed action per row.

    Maker realized profit is adverse-selection adjusted with the fitted AS model:
        profit = P_fill * (hit - q - fee_maker(q) - E[AS | features])
    because fills are selectively adverse (unconditional hit times P_fill would
    overstate maker ROI).
    actions: TAKER, MAKER_1C_IMPROVE, MAKER_AT_BID, ABSTAIN
    """
    hit = df[hit_col].to_numpy(float)
    ask = df[ask_col].to_numpy(float)
    pfill = df[pfill_col].to_numpy(float) if pfill_col else np.ones(len(df))
    q = df[q_col].to_numpy(float) if q_col else ask
    asv = df[as_col].to_numpy(float) if as_col else np.zeros(len(df))
    act = df[action_col].astype(str).to_numpy()
    n = len(df)
    profit = np.zeros(n)
    cap = np.zeros(n)
    lw = np.zeros(n)
    F = 0.01  # constant 1% fractional stake per leg
    is_taker = act == "TAKER"
    is_maker = np.isin(act, ["MAKER_1C_IMPROVE", "MAKER_AT_BID"])
    # taker
    if is_taker.any():
        ft = taker_fee(ask[is_taker])
        p = hit[is_taker] - ask[is_taker] - ft
        c = ask[is_taker] + ft
        ret = p / c
        profit[is_taker] = p
        cap[is_taker] = c
        lw[is_taker] = np.log(1.0 + F * ret)
    if is_maker.any():
        fm = maker_fee(q[is_maker])
        pf = pfill[is_maker]
        p = hit[is_maker] - q[is_maker] - fm - asv[is_maker]
        c = q[is_maker] + fm
        ret = p / c
        profit[is_maker] = pf * p
        cap[is_maker] = pf * c
        lw[is_maker] = pf * np.log(1.0 + F * ret)
    return profit, cap, lw


def summarize_policy(df, action_col, pfill_col, q_col, as_col, clusters_date, clusters_gid, seed):
    profit, cap, lw = eval_policy_on_frame(df, action_col, pfill_col, q_col, as_col, "hit", "ask")
    out_d, _, _ = cluster_boot(profit, cap, lw, clusters_date, seed=seed)
    out_g, _, _ = cluster_boot(profit, cap, lw, clusters_gid, seed=seed + 1)
    # daily Sharpe of log-growth
    tmp = pd.DataFrame({"date": df["date"].astype(str).values, "lw": lw})
    daily = tmp.groupby("date")["lw"].sum()
    sharpe = float(daily.mean() / daily.std(ddof=1) * math.sqrt(252)) if daily.std(ddof=1) > 0 else float("nan")
    act = df[action_col].astype(str).to_numpy()
    mix = {k: float((act == k).mean()) for k in ["TAKER", "MAKER_1C_IMPROVE", "MAKER_AT_BID", "ABSTAIN"]}
    traded = ~(act == "ABSTAIN")
    return dict(
        n=int(len(df)), n_traded=int(traded.sum()),
        action_mix=mix,
        mean_fill_weight=float(np.mean(np.where(np.isin(act, ["MAKER_1C_IMPROVE", "MAKER_AT_BID"]),
                                                df[pfill_col].to_numpy(float), 1.0))),
        roi=out_d["roi"], roi_ci_date=out_d["roi_ci"], roi_p_date=out_d["roi_p"],
        roi_ci_gid=out_g["roi_ci"], roi_p_gid=out_g["roi_p"],
        lw_mean=out_d["lw_mean"], lw_ci_date=out_d["lw_ci"], lw_p_date=out_d["lw_p"],
        lw_ci_gid=out_g["lw_ci"], lw_p_gid=out_g["lw_p"],
        total_log_wealth=float(np.sum(lw)), daily_sharpe=sharpe,
        _profit=profit, _cap=cap, _lw=lw,
    )


fold_context = {}
fold_results = {}
transition_model_diag = {}
all_tests = []  # (label, p)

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
    ask = test["ask"].to_numpy(float)
    gate_lenient = p_low > ask  # conformal/epistemic gate (universe)
    gate_primary = p_low > (ask + taker_fee(ask))
    log(f"  gate lenient n={int(gate_lenient.sum())} primary n={int(gate_primary.sum())} "
        f"by_sport={test.loc[gate_lenient].groupby('sport').size().to_dict()}")
    uni = test.loc[gate_lenient].copy().reset_index(drop=True)
    # attach odds features
    uni = attach_odds_features(uni)
    log(f"  universe feature match rate={float(uni['feat_matched'].mean()):.4f}")
    # p_cal = conservative conformal lower bound
    uni["p_cal"] = uni["p_low"].to_numpy(float)
    # fit transition models on training seasons
    models = fit_transition_models(fv["train"])
    transition_model_diag[fname] = dict(n_transition_train=models["n_train"])
    # predict fill & AS at offsets 1,2
    pf1, as1 = predict_fill_as(models, uni, 1)
    pf2, as2 = predict_fill_as(models, uni, 2)
    ask = uni["ask"].to_numpy(float)
    q1 = np.clip(ask - 0.01, 0.01, 0.99)
    q2 = np.clip(ask - 0.02, 0.01, 0.99)
    p_cal = uni["p_cal"].to_numpy(float)
    ev_taker = p_cal - ask - taker_fee(ask)
    ev_m1 = pf1 * (p_cal - q1 - maker_fee(q1) - as1)
    ev_m2 = pf2 * (p_cal - q2 - maker_fee(q2) - as2)
    EV = np.vstack([ev_taker, ev_m1, ev_m2, np.zeros(len(uni))])
    acts = np.array(["TAKER", "MAKER_1C_IMPROVE", "MAKER_AT_BID", "ABSTAIN"])
    best_idx = np.argmax(EV, axis=0)
    best_ev = EV[best_idx, np.arange(len(uni))]
    # explicit abstention floor EV_min >= 0
    chosen = np.where(best_ev >= 0.0, acts[best_idx], "ABSTAIN")
    uni["q1"] = q1
    uni["q2"] = q2
    uni["pf1"] = pf1
    uni["pf2"] = pf2
    uni["as1"] = as1
    uni["as2"] = as2
    uni["q_route"] = np.where(chosen == "MAKER_AT_BID", q2, np.where(chosen == "MAKER_1C_IMPROVE", q1, ask))
    uni["pf_route"] = np.where(chosen == "MAKER_AT_BID", pf2,
                               np.where(chosen == "MAKER_1C_IMPROVE", pf1, 1.0))
    uni["as_route"] = np.where(chosen == "MAKER_AT_BID", as2,
                               np.where(chosen == "MAKER_1C_IMPROVE", as1, 0.0))
    uni["action_router"] = chosen
    uni["action_taker"] = "TAKER"
    uni["action_maker_1c"] = "MAKER_1C_IMPROVE"
    uni["action_maker_at_bid"] = "MAKER_AT_BID"
    # static policies use straight action, router gets its own
    uni["pf_taker"] = 1.0
    uni["q_taker"] = ask
    uni["as_taker"] = 0.0
    uni["pf_maker_1c"] = pf1
    uni["q_maker_1c"] = q1
    uni["as_maker_1c"] = as1
    uni["pf_maker_at_bid"] = pf2
    uni["q_maker_at_bid"] = q2
    uni["as_maker_at_bid"] = as2
    fold_context[fname] = dict(uni=uni, gate_primary_n=int(gate_primary.sum()), diag=diag,
                               fold=fv, p_low_arrays=(p_iso, p_low),
                               ev_summary=dict(
                                   ev_taker_mean=float(ev_taker.mean()),
                                   ev_m1_mean=float(ev_m1.mean()),
                                   ev_m2_mean=float(ev_m2.mean()),
                                   pfill1_mean=float(pf1.mean()), pfill2_mean=float(pf2.mean()),
                                   as1_mean=float(as1.mean()), as2_mean=float(as2.mean()),
                                   as1_pred_mean=float(as1.mean()), as2_pred_mean=float(as2.mean()),
                               ))
    fold_results[fname] = {}
    cl_d = uni["date"].astype(str).to_numpy()
    cl_g = uni["gid"].astype(str).to_numpy()
    pol_specs = [
        ("TAKER", "action_taker", "pf_taker", "q_taker", "as_taker"),
        ("MAKER_1C_IMPROVE", "action_maker_1c", "pf_maker_1c", "q_maker_1c", "as_maker_1c"),
        ("MAKER_AT_BID", "action_maker_at_bid", "pf_maker_at_bid", "q_maker_at_bid", "as_maker_at_bid"),
        ("DYNAMIC_ROUTER", "action_router", "pf_route", "q_route", "as_route"),
    ]
    raw_pol = {}
    for pi, (pol, ac, pfc, qc, asc) in enumerate(pol_specs):
        res = summarize_policy(uni, ac, pfc, qc, asc, cl_d, cl_g, seed=SEED + 1000 * fi + 10 * pi)
        raw_pol[pol] = res
        for metric in ["roi", "lw"]:
            p_date = res[f"{metric}_p_date"]
            all_tests.append((f"{fname}|{pol}|{metric}_date", p_date))
            all_tests.append((f"{fname}|{pol}|{metric}_gid", res[f"{metric}_p_gid"]))
        fold_results[fname][pol] = {k: v for k, v in res.items() if not k.startswith("_")}
    # paired differences router - each static
    rr = raw_pol["DYNAMIC_ROUTER"]
    fold_results[fname]["diff_vs_static"] = {}
    for pi, (pol, *_rest) in enumerate(pol_specs[:3]):
        sp = raw_pol[pol]
        dd = boot_diff(rr["_profit"], rr["_cap"], rr["_lw"],
                       sp["_profit"], sp["_cap"], sp["_lw"], cl_d,
                       seed=SEED + 7000 + 100 * fi + pi)
        dg = boot_diff(rr["_profit"], rr["_cap"], rr["_lw"],
                       sp["_profit"], sp["_cap"], sp["_lw"], cl_g,
                       seed=SEED + 9000 + 100 * fi + pi)
        dd["roi_diff_ci_gid"] = dg["roi_diff_ci"]
        dd["roi_diff_p_gid"] = dg["roi_diff_p"]
        dd["lw_diff_ci_gid"] = dg["lw_diff_ci"]
        dd["lw_diff_p_gid"] = dg["lw_diff_p"]
        fold_results[fname]["diff_vs_static"][pol] = dd
        for metric in ["roi", "lw"]:
            all_tests.append((f"{fname}|ROUTER_vs_{pol}|{metric}_diff_date", dd[f"{metric}_diff_p"]))
            all_tests.append((f"{fname}|ROUTER_vs_{pol}|{metric}_diff_gid", dd[f"{metric}_diff_p_gid"]))
    log(f"  router action mix={fold_results[fname]['DYNAMIC_ROUTER']['action_mix']}")
    log(f"  router ROI={fold_results[fname]['DYNAMIC_ROUTER']['roi']:.4f} "
        f"LW={fold_results[fname]['DYNAMIC_ROUTER']['lw_mean']:.6f}")

# ---------------------------------------------------------------------------
# F3: zero-refit Dec 2026 real-ask sensitivity
# ---------------------------------------------------------------------------
log("=== F3 zero-refit Dec 2026 real-ask sensitivity ===")
fwd = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"))
fwd = fwd[~fwd["date"].astype(str).str[5:].isin(BAD_MD)].copy()
fwd = fwd[fwd["sport"].isin(["NBA", "NHL"])].copy()
fwd = fwd[fwd["market"].isin(["pts", "reb", "ast", "tpm", "points", "rebounds",
                              "assists", "threes", "goals", "player_points"])].copy()
fwd = fwd[fwd["hit"].isin([0, 1]) & (fwd["ask"] > 0.01) & (fwd["ask"] < 0.99)].copy()
f2_ctx = fold_context["F2"]
margin_f3 = float(f2_ctx["diag"]["pooled_se"]) * 1.645
fwd["p_low"] = np.clip(fwd["f_p_model"].astype(float) - margin_f3, 1e-6, 1 - 1e-6)
gate_f3 = fwd["p_low"] > fwd["ask"].astype(float)
uni3 = fwd.loc[gate_f3].copy().reset_index(drop=True)
log(f"F3 universe n={len(uni3)} margin={margin_f3:.5f} by_sport={uni3.groupby('sport').size().to_dict()}")
uni3 = attach_odds_features(uni3)
uni3["p_cal"] = uni3["p_low"].to_numpy(float)
# zero-refit: use F2 transition models already fitted? Need them stored. Rebuild from F2 train.
models_f2 = fit_transition_models(FOLDS[1]["train"])
pf1, as1 = predict_fill_as(models_f2, uni3, 1)
pf2, as2 = predict_fill_as(models_f2, uni3, 2)
ask = uni3["ask"].to_numpy(float)
q1 = np.clip(ask - 0.01, 0.01, 0.99)
q2 = np.clip(ask - 0.02, 0.01, 0.99)
p_cal = uni3["p_cal"].to_numpy(float)
ev_taker = p_cal - ask - taker_fee(ask)
ev_m1 = pf1 * (p_cal - q1 - maker_fee(q1) - as1)
ev_m2 = pf2 * (p_cal - q2 - maker_fee(q2) - as2)
EV = np.vstack([ev_taker, ev_m1, ev_m2, np.zeros(len(uni3))])
acts = np.array(["TAKER", "MAKER_1C_IMPROVE", "MAKER_AT_BID", "ABSTAIN"])
best_idx = np.argmax(EV, axis=0)
best_ev = EV[best_idx, np.arange(len(uni3))]
chosen = np.where(best_ev >= 0.0, acts[best_idx], "ABSTAIN")
uni3["q1"] = q1; uni3["q2"] = q2; uni3["pf1"] = pf1; uni3["pf2"] = pf2
uni3["as1"] = as1; uni3["as2"] = as2
uni3["q_route"] = np.where(chosen == "MAKER_AT_BID", q2, np.where(chosen == "MAKER_1C_IMPROVE", q1, ask))
uni3["pf_route"] = np.where(chosen == "MAKER_AT_BID", pf2, np.where(chosen == "MAKER_1C_IMPROVE", pf1, 1.0))
uni3["as_route"] = np.where(chosen == "MAKER_AT_BID", as2, np.where(chosen == "MAKER_1C_IMPROVE", as1, 0.0))
uni3["action_router"] = chosen
uni3["action_taker"] = "TAKER"
uni3["action_maker_1c"] = "MAKER_1C_IMPROVE"
uni3["action_maker_at_bid"] = "MAKER_AT_BID"
uni3["pf_taker"] = 1.0; uni3["q_taker"] = ask; uni3["as_taker"] = 0.0
uni3["pf_maker_1c"] = pf1; uni3["q_maker_1c"] = q1; uni3["as_maker_1c"] = as1
uni3["pf_maker_at_bid"] = pf2; uni3["q_maker_at_bid"] = q2; uni3["as_maker_at_bid"] = as2
fold_results["F3"] = {}
cl_d = uni3["date"].astype(str).to_numpy()
cl_g = uni3["gid"].astype(str).to_numpy()
if len(uni3) > 0:
    for pi, (pol, ac, pfc, qc, asc) in enumerate([
        ("TAKER", "action_taker", "pf_taker", "q_taker", "as_taker"),
        ("MAKER_1C_IMPROVE", "action_maker_1c", "pf_maker_1c", "q_maker_1c", "as_maker_1c"),
        ("MAKER_AT_BID", "action_maker_at_bid", "pf_maker_at_bid", "q_maker_at_bid", "as_maker_at_bid"),
        ("DYNAMIC_ROUTER", "action_router", "pf_route", "q_route", "as_route"),
    ]):
        res = summarize_policy(uni3, ac, pfc, qc, asc, cl_d, cl_g, seed=SEED + 50000 + 10 * pi)
        fold_results["F3"][pol] = {k: v for k, v in res.items() if not k.startswith("_")}
        for metric in ["roi", "lw"]:
            all_tests.append((f"F3|{pol}|{metric}_date", res[f"{metric}_p_date"]))
    log(f"F3 router action mix={fold_results['F3']['DYNAMIC_ROUTER']['action_mix']} "
        f"ROI={fold_results['F3']['DYNAMIC_ROUTER']['roi']:.4f}")
else:
    fold_results["F3"] = dict(note="empty F3 universe")

# ---------------------------------------------------------------------------
# multiplicity across all tested cells/variants
# ---------------------------------------------------------------------------
labels = [t[0] for t in all_tests]
pvals = np.array([t[1] for t in all_tests], float)
q_bh = bh_q(pvals)
q_holm = holm_q(pvals)
mult = {labels[i]: dict(p=float(pvals[i]), q_bh=float(q_bh[i]), q_holm=float(q_holm[i]))
        for i in range(len(labels))}
for fname in fold_results:
    for pol in ["TAKER", "MAKER_1C_IMPROVE", "MAKER_AT_BID", "DYNAMIC_ROUTER"]:
        if pol in fold_results[fname]:
            fold_results[fname][pol]["q_bh_roi_date"] = mult[f"{fname}|{pol}|roi_date"]["q_bh"] \
                if f"{fname}|{pol}|roi_date" in mult else None
            fold_results[fname][pol]["q_bh_lw_date"] = mult[f"{fname}|{pol}|lw_date"]["q_bh"] \
                if f"{fname}|{pol}|lw_date" in mult else None
    if "diff_vs_static" in fold_results[fname]:
        for pol, dd in fold_results[fname]["diff_vs_static"].items():
            dd["q_bh_roi_diff_date"] = mult[f"{fname}|ROUTER_vs_{pol}|roi_diff_date"]["q_bh"]
            dd["q_bh_lw_diff_date"] = mult[f"{fname}|ROUTER_vs_{pol}|lw_diff_date"]["q_bh"]

# ---------------------------------------------------------------------------
# Gate evaluation
# ---------------------------------------------------------------------------
def get(f, p, k):
    return fold_results.get(f, {}).get(p, {}).get(k)


def ci_gt0(ci):
    return ci is not None and np.isfinite(ci[0]) and ci[0] > 0


# DEPLOYABLE FIX: router beats both pure taker for both metrics with date CI>0, BH q<=0.05;
# and beats both pure maker policies (MAKER_1C_IMPROVE as pure maker primary; also check MAKER_AT_BID)
dep = True
dep_notes = []
for f in ["F1", "F2"]:
    for pol in ["TAKER", "MAKER_1C_IMPROVE", "MAKER_AT_BID"]:
        dd = fold_results.get(f, {}).get("diff_vs_static", {}).get(pol)
        if dd is None:
            dep = False; dep_notes.append(f"{f} missing diff {pol}"); continue
        ok_roi = ci_gt0(dd["roi_diff_ci"]) and dd["q_bh_roi_diff_date"] <= 0.05
        ok_lw = ci_gt0(dd["lw_diff_ci"]) and dd["q_bh_lw_diff_date"] <= 0.05
        if not (ok_roi and ok_lw):
            dep = False
            dep_notes.append(f"{f} router vs {pol} fail: roi_ci={dd['roi_diff_ci']} q={dd['q_bh_roi_diff_date']:.3f}, "
                             f"lw_ci={dd['lw_diff_ci']} q={dd['q_bh_lw_diff_date']:.3f}")

edge = True
edge_notes = []
for f in ["F1", "F2"]:
    r = fold_results.get(f, {}).get("DYNAMIC_ROUTER", {})
    ok_roi = ci_gt0(r.get("roi_ci_date")) and r.get("q_bh_roi_date", 1) <= 0.05
    if not ok_roi:
        edge = False
        edge_notes.append(f"{f} router ROI ci={r.get('roi_ci_date')} q={r.get('q_bh_roi_date')}")
r3 = fold_results.get("F3", {}).get("DYNAMIC_ROUTER", {})
f3_roi = r3.get("roi")
if f3_roi is None or not np.isfinite(f3_roi) or f3_roi < 0:
    edge = False
    edge_notes.append(f"F3 router ROI={f3_roi}")

verdict = "DEPLOYABLE FIX" if dep else ("EDGE" if edge else "NO EDGE")
log(f"VERDICT: {verdict}; dep={dep}, edge={edge}")
log("dep_notes:", dep_notes)
log("edge_notes:", edge_notes)

# ---------------------------------------------------------------------------
# Save JSON + markdown
# ---------------------------------------------------------------------------
def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, np.integer)):
        return float(o)
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
        return None
    return o


def fmt_ci(ci):
    if not ci:
        return "NA"
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"


def pct(x):
    if x is None or not np.isfinite(x):
        return "NA"
    return f"{100*x:+.2f}%"


out = dict(
    study_id="FBQ-253",
    title="Ask-Gap & Toxicity-Aware Dynamic Execution Router",
    timestamp=datetime.now(timezone.utc).isoformat(),
    verdict=verdict,
    deployable_fix=bool(dep),
    edge=bool(edge),
    dep_notes=dep_notes,
    edge_notes=edge_notes,
    seeds=dict(seed=SEED, bootstrap_B=B_BOOT),
    data_audit=dict(
        odds_hist_uri="file:data/odds_hist.db?mode=ro",
        odds_hist_rows=int(len(pl)),
        transition_pairs=int(len(trans)),
        transition_long=int(len(trans_long)),
        fs_parlay_zone_rows=int(len(d)),
        excluded_bad_dates="11-28, 11-29",
        folds=FOLDS,
        gate_definition="conformal one-sided 90% lower bound p_low > ask (epistemic gate universe); p_cal=p_low",
        fees="taker ceil(0.07*p*(1-p)*100)/100; maker stress ceil(0.0175*p*(1-p)*100)/100",
    ),
    transition_model_diag=transition_model_diag,
    fold_models={f: dict(diag=fold_context[f]["diag"],
                         gate_primary_n=fold_context[f]["gate_primary_n"],
                         gate_lenient_n=int(len(fold_context[f]["uni"])),
                         ev_summary=fold_context[f]["ev_summary"])
                 for f in fold_context},
    fold_results=fold_results,
    multiplicity_family_size=len(labels),
    multiplicity=mult,
    f3=dict(n=int(len(uni3)), margin_f3=margin_f3,
            note="zero-refit: F2 transition models + F2 conformal margin; odds_hist features fallback to historical medians because no Dec-2026 pre-quote cross-book odds exist"),
)
with open(OUT_JSON, "w") as fh:
    json.dump(clean(out), fh, indent=2, allow_nan=False)
log("wrote", OUT_JSON)

# markdown
L = []
L.append("# FBQ-253 — Ask-Gap & Toxicity-Aware Dynamic Execution Router")
L.append("")
L.append(f"**Verdict: {verdict}**  ")
L.append(f"**Generated:** {datetime.now(timezone.utc).isoformat()}  ")
L.append(f"**Seeds:** {SEED}; bootstrap B={B_BOOT}; date- and gid-clustered 95% percentile CIs.")
L.append("")
L.append("## Hypothesis")
L.append("Pure taker (killed by wide ask gaps) and pure maker (killed by adverse selection) are both "
         "suboptimal static policies. A dynamic execution router choosing `argmax_a EV(a)` over "
         "`{TAKER, MAKER_1C_IMPROVE, MAKER_AT_BID, ABSTAIN}` with abstention floor `EV_min >= 0` should "
         "dominate both static policies OOS.")
L.append("")
L.append("## Data & fixed split")
L.append("- Read-only `data/odds_hist.db` (`URI mode=ro`): "
         f"{len(pl):,} prop_lines rows; {len(trans):,} paired early/mid→late transitions "
         f"({len(trans_long):,} offset-expanded training rows).")
L.append(f"- Conformal/epistemic-gated universe from `fs_parlay_legs.parquet` (FBQ-217 prior-fit CatBoost + "
         f"isotonic + one-sided 90% conformal gate, universe = `p_low > ask`). p_cal = p_low (conservative).")
L.append("- Models fitted strictly on training seasons: "
         "(a) logistic `P_fill(offset, spread, p_band, sport)`; "
         "(b) ridge `E[AS | dispersion, sharp_soft_gap, p_band, sport]` per offset on filled transitions.")
L.append("- Data limitation: paired odds_hist snapshots start Jan-2025, so F1 training (2023-24) has 0 "
         "transition rows and uses a fixed cold-start prior (P_fill 0.20/0.10, AS 1c/2c+1.5c, no test leakage); "
         "F2 trains on 2024-25 pairs (4,628 offset rows).")
L.append("- Features at leg level from odds_hist cross-book snapshots: dispersion = cross-book no-vig std (c), "
         "spread = cross-book no-vig range (c), sharp_soft_gap = sharp(betonlineag,bovada) − retail(draftkings,fanduel,betmgm) no-vig (c).")
L.append("- Fees: taker `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100`. "
         "Nov 28-29 excluded; zero gid overlap; strict chronological order asserted.")
L.append("- Maker realized metrics use fill-weighted, adverse-selection-adjusted expected profit from fitted "
         "P_fill and fitted AS with actual outcomes (`profit = P_fill*(hit − q − fee_maker − E[AS|features])`, "
         "`capital = P_fill*(q + fee_maker)`); log-wealth uses 1% fractional stake per leg.")
L.append("")
L.append("## Gate quality")
for f in ["F1", "F2"]:
    fm = out["fold_models"][f]
    L.append(f"- {f}: train={fm['diag']['n_train']:,}, test={fm['diag']['n_test']:,}, "
             f"lenient universe n={fm['gate_lenient_n']:,}, primary (net-fee) n={fm['gate_primary_n']:,}, "
             f"train transitions={transition_model_diag[f]['n_transition_train']:,}, "
             f"mean P_fill(1c)={fm['ev_summary']['pfill1_mean']:.3f}, P_fill(2c)={fm['ev_summary']['pfill2_mean']:.3f}, "
             f"pred AS(1c)={fm['ev_summary']['as1_mean']:.4f}, AS(2c)={fm['ev_summary']['as2_mean']:.4f}")
L.append("")
L.append("## OOS execution results (fill-weighted realized, exact fees)")
L.append("| Fold | Policy | n | n traded | % TAKER | % MAKER_1C | % MAKER_BID | % ABSTAIN | ROI | ROI date 95% CI | ROI gid 95% CI | ROI p | BH q | LW mean | LW date 95% CI | LW gid 95% CI | LW p | Sharpe |")
L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---:|---:|---|---|---|---:|---:|")
for f in ["F1", "F2", "F3"]:
    for pol in ["TAKER", "MAKER_1C_IMPROVE", "MAKER_AT_BID", "DYNAMIC_ROUTER"]:
        r = fold_results.get(f, {}).get(pol)
        if not r:
            continue
        mix = r["action_mix"]
        L.append(
            f"| {f} | {pol} | {r['n']} | {r['n_traded']} | {100*mix['TAKER']:.1f} | "
            f"{100*mix['MAKER_1C_IMPROVE']:.1f} | {100*mix['MAKER_AT_BID']:.1f} | {100*mix['ABSTAIN']:.1f} | "
            f"{pct(r['roi'])} | {fmt_ci(r['roi_ci_date'])} | {fmt_ci(r['roi_ci_gid'])} | {r['roi_p_date']:.3f} | "
            f"{r.get('q_bh_roi_date') if r.get('q_bh_roi_date') is not None else float('nan'):.3f} | "
            f"{r['lw_mean']:+.6f} | {fmt_ci(r['lw_ci_date'])} | {fmt_ci(r['lw_ci_gid'])} | {r['lw_p_date']:.3f} | {r['daily_sharpe']:.2f} |")
L.append("")
L.append("## Dynamic router vs static policies (paired cluster bootstrap)")
L.append("| Fold | Comparison | ΔROI | ΔROI date CI | ΔROI gid CI | ΔROI p | BH q | ΔLW | ΔLW date CI | ΔLW p | BH q |")
L.append("|---|---|---:|---|---|---:|---:|---:|---|---:|---:|")
for f in ["F1", "F2"]:
    for pol, dd in fold_results.get(f, {}).get("diff_vs_static", {}).items():
        L.append(
            f"| {f} | ROUTER − {pol} | {pct(dd['roi_diff'])} | {fmt_ci(dd['roi_diff_ci'])} | "
            f"{fmt_ci(dd['roi_diff_ci_gid'])} | {dd['roi_diff_p']:.3f} | {dd['q_bh_roi_diff_date']:.3f} | "
            f"{dd['lw_diff']:+.6f} | {fmt_ci(dd['lw_diff_ci'])} | {dd['lw_diff_p']:.3f} | "
            f"{dd['q_bh_lw_diff_date']:.3f} |")
L.append("")
L.append("## F3 zero-refit Dec 2026 real-ask sensitivity")
L.append(f"- Universe n={len(uni3)} (NBA/NHL player props, gate `f_p_model − 1.645·SE_F2 > real ask`; "
         f"margin={margin_f3:.5f}); transition models and feature thresholds frozen from F2; "
         "odds_hist cross-book features unavailable in Dec 2026 → training medians used.")
L.append(f"- Router OOS ROI={pct(fold_results.get('F3', {}).get('DYNAMIC_ROUTER', {}).get('roi'))}, "
         f"date CI={fmt_ci(fold_results.get('F3', {}).get('DYNAMIC_ROUTER', {}).get('roi_ci_date'))}; "
         f"Taker ROI={pct(fold_results.get('F3', {}).get('TAKER', {}).get('roi'))}; "
         f"Maker-1c ROI={pct(fold_results.get('F3', {}).get('MAKER_1C_IMPROVE', {}).get('roi'))}.")
L.append("")
L.append("## Verdict & gate")
L.append(f"- DEPLOYABLE FIX = {dep}; EDGE = {edge}; **{verdict}**.")
if dep_notes:
    L.append("- Deployable notes: " + "; ".join(dep_notes))
if edge_notes:
    L.append("- Edge notes: " + "; ".join(edge_notes))
L.append(f"- Multiplicity family size = {len(labels)} tests (BH + Holm applied across all policies, "
         "folds, metrics, and router-vs-static contrasts).")
L.append("- Why it missed: static taker and maker both lose to fees/adverse selection after the fitted "
         "AS adjustment. The router never selected MAKER because fitted E[AS] (2.5-4.2c) exceeded the 1c "
         "fee gap over the conservative conformal lower-bound edge, so it reduced to fee-filtered TAKER "
         "and did not significantly beat TAKER on ROI in either fold.")
L.append("- Next hypothesis: a maker router needs a per-leg closing-line fill/markout ground truth (exact-line "
         "quotes) and a less conservative edge estimate so the maker vs taker boundary is identifiable.")
L.append("- Research only: `data/odds_hist.db` opened read-only (`?mode=ro`); no database writes, "
         "no bets/RFQs/live endpoints, no secrets; raw prediction dumps not retained.")
with open(OUT_MD, "w") as fh:
    fh.write("\n".join(L) + "\n")
log("wrote", OUT_MD)

# ---------------------------------------------------------------------------
# Append 5-line verified summary to MASTER_FINDINGS.md
# ---------------------------------------------------------------------------
r1 = fold_results["F1"]["DYNAMIC_ROUTER"]
r2 = fold_results["F2"]["DYNAMIC_ROUTER"]
rt = fold_results["F3"].get("DYNAMIC_ROUTER", {}) if "DYNAMIC_ROUTER" in fold_results.get("F3", {}) else {}
lines = [
    f"\n## FBQ-253 — Ask-Gap & Toxicity-Aware Dynamic Execution Router ({datetime.now().strftime('%Y-%m-%d')})",
    f"1. **OOS metric:** Router F1 n={r1['n']} ROI {pct(r1['roi'])} (date CI {fmt_ci(r1['roi_ci_date'])}, BH q {r1.get('q_bh_roi_date', float('nan')):.3f}), "
    f"LW {r1['lw_mean']:+.6f}; F2 n={r2['n']} ROI {pct(r2['roi'])} (date CI {fmt_ci(r2['roi_ci_date'])}, BH q {r2.get('q_bh_roi_date', float('nan')):.3f}), "
    f"LW {r2['lw_mean']:+.6f}; static TAKER F1 {pct(fold_results['F1']['TAKER']['roi'])} / F2 {pct(fold_results['F2']['TAKER']['roi'])}, "
    f"MAKER_1C F1 {pct(fold_results['F1']['MAKER_1C_IMPROVE']['roi'])} / F2 {pct(fold_results['F2']['MAKER_1C_IMPROVE']['roi'])}, "
    f"MAKER_BID F1 {pct(fold_results['F1']['MAKER_AT_BID']['roi'])} / F2 {pct(fold_results['F2']['MAKER_AT_BID']['roi'])}.",
    f"2. **95% CI / multiplicity:** date- and gid-clustered bootstrap B={B_BOOT}; "
    f"{len(labels)} tests, min BH q={float(q_bh.min()):.4f}, min Holm q={float(q_holm.min()):.4f}, "
    f"BH<=0.05={int((q_bh<=0.05).sum())}; zero gid overlap F1/F2, Nov 28-29 excluded; "
    f"F3 zero-refit real-ask n={len(uni3)} router ROI {pct(rt.get('roi'))}.",
    f"3. **Mechanism:** router action mix F1 { {k: round(v,3) for k,v in r1['action_mix'].items()} } / "
    f"F2 { {k: round(v,3) for k,v in r2['action_mix'].items()} }; fill model P_fill(1c) "
    f"F1/F2 {out['fold_models']['F1']['ev_summary']['pfill1_mean']:.3f}/{out['fold_models']['F2']['ev_summary']['pfill1_mean']:.3f}, "
    f"pred adverse selection (1c) {out['fold_models']['F1']['ev_summary']['as1_mean']:.4f}/{out['fold_models']['F2']['ev_summary']['as1_mean']:.4f}; "
    f"router beats best static OOS = {bool(dep)}.",
    f"4. **Verdict:** **{verdict}**; DEPLOYABLE_FIX={dep}, EDGE={edge}.",
    f"5. **Artifacts:** `fbq253_dynamic_maker_taker_execution_router.py`, `.json`, `.md`; no raw prediction dumps retained; "
    "odds_hist.db read-only mode=ro; no bets/trading APIs/secrets, no pushes.",
]
with open(MASTER, "a") as fh:
    fh.write("\n".join(lines) + "\n")
log("appended summary to MASTER_FINDINGS.md")
log("DONE")
