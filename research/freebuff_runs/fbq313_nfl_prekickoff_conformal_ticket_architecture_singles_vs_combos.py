#!/usr/bin/env python3
"""FBQ-313: Packaging FBQ-296's NFL <1h conformal-abstain edge:
singles vs same-slate K=2..3 cross-game combos vs weekly wave rollover
under real fees and $10->$1M compounding.

Research only. Read-only inputs:
  - data/odds_hist.db opened ONLY via URI 'file:...?mode=ro' (NFL prop_lines)
  - research/freebuff_runs/fs_parlay_legs.parquet
  - research/freebuff_runs/fs_parlay_scored_nfl.parquet
  - research/freebuff_runs/fs_parlay_part_nba_2023-24_scored.parquet
  - research/freebuff_runs/fs_parlay_scored_nhl.parquet
  - research/freebuff_runs/fs_nfl_contracts_features.parquet
  - research/freebuff_runs/fs_nfl_dataset.parquet
  - data/real_kalshi_combos.jsonl (read-only empirical RFQ haircut)
No database writes, no live APIs, no bets, no secrets. No raw prediction dumps
are written. Outputs: JSON + MD under research/freebuff_runs/.
"""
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

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = "/workspace/master-betting"
DB = os.path.join(ROOT, "data", "odds_hist.db")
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

B0_GRID = [10.0, 25.0, 50.0, 100.0, 500.0]
H_GRID = [0.85, 0.90, 0.9660]
LAM_GRID = [0.25, 0.50]
WAVE_ORDER = ["early_10am_pt", "late_1pm_pt", "snf", "mnf", "other"]

OUT_JSON = os.path.join(HERE, "fbq313_nfl_prekickoff_conformal_ticket_architecture_singles_vs_combos.json")
OUT_MD = os.path.join(HERE, "fbq313_nfl_prekickoff_conformal_ticket_architecture_singles_vs_combos.md")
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


def boot_log_growth(g, B0, B=B_BOOT, seed=SEED):
    """Cluster-bootstrap over dates: resample date log-growth steps and
    compound the path; ruin = wealth < $1 at any prefix; reach = 10x/100x."""
    g = np.asarray(g, float)
    nc = len(g)
    if nc == 0:
        return dict(mean_log=None, ci=[None, None], p_pos=None, ruin=None,
                    reach10=None, reach100=None, tot=None)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    gb = g[idx]
    cum = np.cumsum(gb, axis=1)
    tot = cum[:, -1]
    logB0 = math.log(B0)
    ruin_thr = -logB0                      # cum < -log(B0) <=> wealth < $1
    mask_ruin = cum < ruin_thr
    any_ruin = mask_ruin.any(axis=1)
    first_ruin = np.where(any_ruin, np.argmax(mask_ruin, axis=1), nc)
    pos = np.arange(nc)[None, :]
    pre = np.where(pos < first_ruin[:, None], cum, -np.inf)
    max_pre = pre.max(axis=1)
    reach10 = max_pre >= math.log(10.0)
    reach100 = max_pre >= math.log(100.0)
    return dict(
        mean_log=float(np.sum(g)),
        ci=[float(np.percentile(tot, 2.5)), float(np.percentile(tot, 97.5))],
        p_pos=float((1 + np.sum(tot <= 0)) / (B + 1)),
        ruin=float(np.mean(any_ruin)),
        reach10=float(np.mean(reach10)),
        reach100=float(np.mean(reach100)),
        tot=tot,
    )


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
    kick = pd.read_sql_query(
        "SELECT DISTINCT event_id, commence_time FROM prop_lines "
        "WHERE sport='americanfootball_nfl'", con)
finally:
    con.close()
log("raw NFL rows", len(pl), "distinct NFL events", len(kick))
kick["commence_time"] = pd.to_datetime(kick["commence_time"], utc=True)
kick = kick.sort_values("commence_time").drop_duplicates("event_id", keep="first").reset_index(drop=True)
kick["kickoff_utc"] = kick["commence_time"]
kick_et = kick["kickoff_utc"].dt.tz_convert("America/New_York")
kick["kickoff_et"] = kick_et.dt.strftime("%Y-%m-%d %H:%M")
kick["kick_et_dow"] = kick_et.dt.dayofweek  # Mon=0
kick["kick_et_hour"] = kick_et.dt.hour + kick_et.dt.minute / 60.0
kick_map = kick.set_index("event_id")[["kickoff_et", "kick_et_dow", "kick_et_hour"]].to_dict("index")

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
log("NFL snapshot consensus keys", len(g))

g = g.sort_values("h", ascending=True).drop_duplicates(
    ["sport_s", "event_id", "market", "player_l", "line_r", "win"], keep="first")
final = g[g["win"] == "<1h"].copy()
final = final.rename(columns={"nv": "p_final_over", "h": "h_final"})
final = final[["sport_s", "event_id", "market", "player_l", "line_r",
               "p_final_over", "h_final"]]

early = g[g["win"].isin([">12h", "4-12h"])].sort_values("h", ascending=True).copy()
early = early.drop_duplicates(["sport_s", "event_id", "market", "player_l", "line_r"], keep="first")
early = early.rename(columns={"nv": "p_gt4h_over", "h": "h_gt4h"})
early = early[["sport_s", "event_id", "market", "player_l", "line_r", "p_gt4h_over", "h_gt4h"]]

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
ws["p_gt4h"] = np.where(ws["side"] == "YES", ws["p_gt4h_over"], 1.0 - ws["p_gt4h_over"])
ws = ws.rename(columns={"sport_s": "sport"})
log("NFL window panel rows", len(ws))

# ----------------------------- 2. FBQ-253 zone panel + conformal gate ------------
log("Step 2: load fs_parlay_legs and replicate FBQ-253 / FBQ-296 gate")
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
log("zone panel rows", len(d))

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
                conf_date_max=str(conf["date"].max()), pooled_se=float(pooled_se))
    return p_iso_test, p_low, diag


# real ask gap from fs_nfl_contracts_features (used as empirical hedge spread)
cf = pd.read_parquet(os.path.join(HERE, "fs_nfl_contracts_features.parquet"))
cf["ask_over"] = 1.0 / cf["over_decimal"]
cf["ask_under"] = 1.0 / cf["under_decimal"]
gap_all = pd.concat([cf["ask_over"] - cf["market_p"],
                     cf["ask_under"] - (1.0 - cf["market_p"])])
gap_all = gap_all.replace([np.inf, -np.inf], np.nan).dropna()
HEDGE_SPREAD = float(gap_all.quantile(0.50))
log("NFL empirical ask-over-fair gap q50/q75/q90 = %.4f/%.4f/%.4f; hedge spread=%.4f"
    % (gap_all.quantile(.5), gap_all.quantile(.75), gap_all.quantile(.9), HEDGE_SPREAD))

# gid -> event_id -> kickoff mapping
u = cf[["gid", "event_id"]].drop_duplicates("gid")
gid_event = dict(zip(u["gid"].astype(str), u["event_id"].astype(str)))


def classify_wave(gid):
    ev = gid_event.get(str(gid))
    if ev is None or ev not in kick_map:
        return "other"
    info = kick_map[ev]
    dow = int(info["kick_et_dow"])
    hr = float(info["kick_et_hour"])
    if dow == 6:  # Sunday
        if hr < 15.5:
            return "early_10am_pt"
        if hr < 19.5:
            return "late_1pm_pt"
        return "snf"
    if dow == 0:  # Monday
        return "mnf"
    return "other"


# ----------------------------- 3. per-fold traded leg streams --------------------
ws2 = ws.sort_values("n_books", ascending=False).drop_duplicates(
    ["sport", "date_et", "market", "player_l", "line_r", "side", "win"], keep="first")
ws2 = ws2.rename(columns={"market": "market_o"})
ws2 = ws2[["sport", "event_id", "date_et", "market_o", "player_l", "line_r", "side",
           "season", "win", "p_entry", "p_final", "clv_c", "h", "dispersion_c",
           "spread_c", "sharp_soft_gap_c", "n_books", "p_gt4h"]]
MKT_MAP = {"pts": "player_points", "reb": "player_rebounds", "ast": "player_assists",
           "tpm": "player_threes", "points": "player_points", "rebounds": "player_rebounds",
           "assists": "player_assists", "threes": "player_threes"}
d["player_l"] = d["player_key"].astype(str).str.lower().str.strip()
d["line_r"] = d["line"].astype(float).round(3)
d["market_o"] = d["market"].map(lambda x: MKT_MAP.get(x, x))
d["date_et"] = d["date"].astype(str).str[:10]
ds = pd.read_parquet(os.path.join(HERE, "fs_nfl_dataset.parquet"), columns=["gid", "week"])
week_map = ds.groupby("gid")["week"].first().to_dict()
d["week"] = d["gid"].map(week_map)

fold_legs = {}
repro = {}
fold_diag = {}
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
    repro[fname] = dict(n_zone=int(len(test)), n_router=int(test["trade_agnostic"].sum()),
                        router_roi=roi253)

    opp = test.merge(ws2, on=["sport", "date_et", "market_o", "player_l", "line_r", "side"],
                     how="inner", suffixes=("", "_w"))
    opp = opp[opp["sport"] == "NFL"].copy()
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
    opp["trade_w"] = (plow - ask_w - fee_w) >= 0.0

    sub = opp[opp["win"] == "<1h"].copy()
    n_opp = int(len(sub))
    tr = sub[sub["trade_w"]].copy().reset_index(drop=True)
    n_traded = int(len(tr))
    roi_fold = float(tr["profit_w"].sum() / tr["cap_w"].sum()) if n_traded else None
    # date / gid clustered ROI CIs
    rd = cluster_boot_roi(tr["profit_w"].to_numpy(float), tr["cap_w"].to_numpy(float),
                          tr["date"].astype(str).to_numpy(), seed=SEED + 11 * fi + 1)
    rg = cluster_boot_roi(tr["profit_w"].to_numpy(float), tr["cap_w"].to_numpy(float),
                          tr["gid"].astype(str).to_numpy(), seed=SEED + 11 * fi + 2)
    repro[fname].update(dict(
        n_opp=n_opp, n_traded=n_traded,
        roi_1h=roi_fold,
        roi_1h_ci_date=rd["ci"], roi_1h_ci_gid=rg["ci"],
        roi_1h_p_date=rd["p"], roi_1h_p_gid=rg["p"],
        hit_rate=float(tr["hit"].mean()) if n_traded else None,
        mean_ask=float(tr["ask_w"].mean()) if n_traded else None,
    ))
    log(f"  REPRO {fname} NFL <1h: n_opp={n_opp} n_traded={n_traded} ROI={roi_fold} "
        f"CI_date={rd['ci']} CI_gid={rg['ci']}")

    # ticket-level leg table (only traded legs)
    tr["wave"] = tr["gid"].astype(str).map(classify_wave)
    ev = tr["gid"].astype(str).map(gid_event)
    tr["kickoff_et"] = ev.map(lambda e: kick_map.get(e, {}).get("kickoff_et", None))
    tr["kickoff_hour_et"] = ev.map(lambda e: kick_map.get(e, {}).get("kick_et_hour", np.nan))
    tr["date"] = tr["date"].astype(str)
    tr["gid"] = tr["gid"].astype(str)
    tr["slate"] = np.where(tr["week"].notna(),
                           "W" + tr["week"].fillna(-1).astype(int).astype(str), tr["date"])
    keep = ["date", "slate", "gid", "kickoff_et", "kickoff_hour_et", "wave", "market", "side",
            "player_key", "line", "ask", "ask_w", "fair", "p_low", "p_iso", "hit",
            "fee_w", "profit_w", "cap_w", "week"]
    fold_legs[fname] = tr[keep].copy()
    fold_legs[fname] = fold_legs[fname].sort_values(
        ["date", "kickoff_hour_et", "gid", "player_key", "market", "side"]).reset_index(drop=True)
    log("  wave counts", fold_legs[fname]["wave"].value_counts().to_dict())

# ----------------------------- 4. empirical RFQ haircut calibration ------------
log("Step 4: empirical RFQ haircut from real_kalshi_combos.jsonl (read-only)")


def calibrate_haircut():
    path = os.path.join(ROOT, "data", "real_kalshi_combos.jsonl")
    recs = []
    if not os.path.exists(path):
        return {"available": False}
    with open(path) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_legs = o.get("n_legs")
            if n_legs is None and isinstance(o.get("legs"), list):
                n_legs = len(o["legs"])
            if not isinstance(n_legs, (int, float)) or n_legs < 2:
                continue
            H = None
            pm = o.get("posted_mult")
            fm = o.get("filled_allin_mult")
            if pm and fm and float(pm) > 0:
                H = float(fm) / float(pm)
            elif o.get("allin_pct_of_posted") is not None:
                try:
                    H = float(o["allin_pct_of_posted"])
                except Exception:
                    H = None
            elif o.get("legs") and isinstance(o["legs"], list) and all(isinstance(x, list) and len(x) >= 3 for x in o["legs"]):
                price = o.get("yes_price")
                if price is None and o.get("cost") and o.get("contracts"):
                    price = float(o["cost"]) / float(o["contracts"])
                if price and price > 0:
                    prod = 1.0
                    for x in o["legs"]:
                        try:
                            a = float(x[2])
                        except Exception:
                            a = None
                        if a is None or not (0 < a <= 1):
                            prod = None
                            break
                        prod *= a
                    if prod:
                        H = prod / float(price)
            if H is None or not np.isfinite(H) or H <= 0:
                continue
            recs.append(dict(n_legs=int(n_legs), H=float(H),
                             same_player=bool(o.get("same_player", False))))
    out = {"available": True, "n_usable": len(recs)}
    for bin_name, pred in [("K2", lambda k: k == 2), ("K3", lambda k: k == 3),
                           ("K2_3", lambda k: 2 <= k <= 3), ("K4_6", lambda k: 4 <= k <= 6),
                           ("all", lambda k: True)]:
        vals = np.array([r["H"] for r in recs if pred(r["n_legs"])], float)
        if len(vals):
            out[bin_name] = dict(n=int(len(vals)), median=float(np.median(vals)),
                                 q25=float(np.percentile(vals, 25)),
                                 q75=float(np.percentile(vals, 75)))
        else:
            out[bin_name] = dict(n=0)
    return out


rfq_cal = calibrate_haircut()
log("  RFQ haircut calibration:", {k: (v.get("median") if isinstance(v, dict) else v)
                                  for k, v in rfq_cal.items()})

# ----------------------------- 5. ticket construction & simulation ------------
log("Step 5: ticket architecture simulation")


def kelly_f(p, c):
    if c >= 1.0 or p <= c:
        return 0.0
    return max(0.0, (p - c) / (1.0 - c))


def make_singles(legs, fee_fn):
    fee = fee_fn(legs["ask_w"].to_numpy(float))
    c = legs["ask_w"].to_numpy(float) + fee
    p = legs["p_low"].to_numpy(float)
    out = []
    for i in range(len(legs)):
        if p[i] <= c[i]:
            continue
        out.append(dict(c=float(c[i]), p=float(p[i]), win=int(legs["hit"].iloc[i]),
                        gid=str(legs["gid"].iloc[i]),
                        gids=str(legs["gid"].iloc[i]),
                        wave=str(legs["wave"].iloc[i]),
                        p_iso=float(legs["p_iso"].iloc[i]),
                        legs=[i]))
    return out


def pair_legs_subset(sub, K, require_distinct_wave=False, anchor_wave=False):
    sub = sub.copy()
    sub["score"] = sub["p_low"].to_numpy(float) - sub["ask_w"].to_numpy(float)
    sub = sub.sort_values("score", ascending=False)
    idx = list(sub.index)
    rows = {i: sub.loc[i] for i in idx}
    combos = []
    remaining = idx[:]
    while len(remaining) >= K:
        first = remaining[0]
        chosen = [first]
        used_gid = {str(rows[first]["gid"])}
        used_wave = {str(rows[first]["wave"])}
        for j in remaining[1:]:
            gid = str(rows[j]["gid"])
            wv = str(rows[j]["wave"])
            if gid in used_gid:
                continue
            if require_distinct_wave and wv in used_wave:
                continue
            chosen.append(j)
            used_gid.add(gid)
            used_wave.add(wv)
            if len(chosen) == K:
                break
        if len(chosen) < K:
            break
        if anchor_wave:
            waves = [str(rows[j]["wave"]) for j in chosen]
            if not any(w in ("snf", "mnf") for w in waves):
                remaining = remaining[1:]
                continue
        combos.append([rows[j] for j in chosen])
        chosen_set = set(chosen)
        remaining = [j for j in remaining if j not in chosen_set]
    return combos


def _combo_ticket(combo, fee_fn, H, E_arch=False):
    asks = np.array([float(r["ask_w"]) for r in combo], float)
    p_lows = np.array([float(r["p_low"]) for r in combo], float)
    hits = np.array([int(r["hit"]) for r in combo], int)
    p_combo = float(np.clip(np.prod(asks) / H, 0.01, 0.98))
    fee = float(fee_fn(p_combo))
    c_unit = p_combo + fee
    p_dec = float(np.clip(np.prod(p_lows), 1e-6, 1 - 1e-6))
    if p_dec <= c_unit:
        return None
    win = int(np.all(hits == 1))
    if E_arch:
        p_iso_final = float(combo[-1]["p_iso"])
        early_win = int(np.all([int(combo[i]["hit"]) == 1 for i in range(len(combo) - 1)]))
        return dict(c=float(c_unit), p=float(p_dec), win=int(win),
                    early_win=early_win, p_iso_final=p_iso_final,
                    gid=str(combo[-1]["gid"]),
                    gids="|".join(sorted([str(r["gid"]) for r in combo])),
                    wave=str(combo[-1]["wave"]),
                    dates=[str(r["date"]) for r in combo])
    return dict(c=float(c_unit), p=float(p_dec), win=int(win),
                gid=str(combo[-1]["gid"]),
                gids="|".join(sorted([str(r["gid"]) for r in combo])),
                wave=str(combo[-1]["wave"]),
                dates=[str(r["date"]) for r in combo])


def make_combos(legs, K, fee_fn, H, arch):
    """Cross-game same-day K-leg combos (B/C)."""
    groups = [grp for _, grp in legs.groupby("date", sort=True)]
    out = []
    for grp in groups:
        combos = pair_legs_subset(grp, K, require_distinct_wave=False, anchor_wave=False)
        for combo in combos:
            t = _combo_ticket(combo, fee_fn, H, E_arch=False)
            if t is not None:
                out.append(t)
    return out


def make_E_combos(slate_legs, fee_fn, H):
    """Staggered K=3 across distinct waves within a weekly slate, anchored on a
    SNF/MNF final leg; the two earlier legs come from earlier kickoffs."""
    sub = slate_legs.copy()
    sub["score"] = sub["p_low"].to_numpy(float) - sub["ask_w"].to_numpy(float)
    sub["kick_key"] = sub["date"].astype(str) + "|" + sub["kickoff_hour_et"].fillna(99).astype(str)
    sub = sub.sort_values("score", ascending=False)
    anchors = [i for i in sub.index if str(sub.loc[i, "wave"]) in ("snf", "mnf")]
    others = [i for i in sub.index if str(sub.loc[i, "wave"]) not in ("snf", "mnf")]
    used = set()
    out = []
    for a in anchors:
        if a in used:
            continue
        chosen = [a]
        gids = {str(sub.loc[a, "gid"])}
        waves = {str(sub.loc[a, "wave"])}
        ka = str(sub.loc[a, "kick_key"])
        for j in others:
            if j in used or str(sub.loc[j, "gid"]) in gids or str(sub.loc[j, "wave"]) in waves:
                continue
            if str(sub.loc[j, "kick_key"]) >= ka:
                continue
            chosen.append(j)
            gids.add(str(sub.loc[j, "gid"]))
            waves.add(str(sub.loc[j, "wave"]))
            if len(chosen) == 3:
                break
        if len(chosen) == 3:
            combo = [sub.loc[i] for i in chosen]
            combo = sorted(combo, key=lambda r: str(r["kick_key"]))
            t = _combo_ticket(combo, fee_fn, H, E_arch=True)
            if t is not None:
                out.append(t)
                used.update(chosen)
    return out


def allocate_tickets(B, tickets, lam):
    """Simultaneous $1-integer fractional-Kelly allocation on one slate/wave.
    Raw desired stakes are scaled proportionally if their sum exceeds bankroll."""
    if B < 1.0 or not tickets:
        return B, []
    fs = [kelly_f(t["p"], t["c"]) for t in tickets]
    desired = [max(1.0, lam * f * B) if f > 0 else 0.0 for f in fs]
    tot = sum(desired)
    if tot > B and tot > 0:
        desired = [d * (B / tot) for d in desired]
    alloc = []
    R = B
    # place tickets in descending Kelly order so leftover cents go to strongest edges
    order = sorted(range(len(tickets)), key=lambda i: fs[i], reverse=True)
    for i in order:
        t = tickets[i]
        if fs[i] <= 0 or desired[i] <= 0:
            continue
        S = min(desired[i], R)
        n = int(math.floor(S / t["c"]))
        if n < 1:
            continue
        cost = n * t["c"]
        if cost > R + 1e-9:
            continue
        R -= cost
        alloc.append((t, n, cost))
    delta = 0.0
    for t, n, cost in alloc:
        delta += (n if t["win"] else 0.0) - cost
    return B + delta, alloc


def choose_hedge(n, c_h, Bmid, p, B0, E):
    """SLQ-017-style late-stage partial hedge: choose integer hedge contracts m
    from {0, floor(s*P), +1, max_affordable} maximizing expected log wealth."""
    if n <= 0 or Bmid < c_h:
        return 0, 0.0
    P = float(n)
    s0 = E / B0
    x = P / B0
    A = 1.0 - s0
    Bterm = x * (1.0 - c_h)
    den = p * c_h * Bterm + (1.0 - p) * (1.0 - c_h) * x * c_h
    num = (1.0 - p) * (1.0 - c_h) * (A + x) - p * c_h * A
    sstar = np.clip(num / den, 0.0, 1.0) if den > 0 else 0.0
    n_cap = math.floor(min(P, Bmid / c_h))
    base = int(math.floor(sstar * P))
    cand = sorted(set([0, max(0, min(base, n_cap)), max(0, min(base + 1, n_cap)), n_cap]))
    best_m, best_val = 0, -1e18
    for m in cand:
        Wv_win = max(A + x - m * c_h / B0, 1e-12)
        Wv_lose = max(A + m * (1.0 - c_h) / B0, 1e-12)
        val = p * math.log(Wv_win) + (1.0 - p) * math.log(Wv_lose)
        if val > best_val:
            best_val, best_m = val, int(m)
    return best_m, best_m * c_h


def _finalize(g_by_date, fold_dates, roi_records, B0):
    g = np.array([g_by_date[dt] for dt in fold_dates], float)
    cum = np.cumsum(g)
    term = B0 * math.exp(cum[-1]) if len(cum) else B0
    W = B0 * np.exp(cum)
    realized_ruin = bool(np.any(W < 1.0))
    realized_reach10 = bool(np.any(W >= 10.0 * B0))
    roi_df = pd.DataFrame(roi_records, columns=["date", "gids", "profit", "cost"])
    return dict(g=g, roi_df=roi_df, terminal_wealth=float(term),
                realized_ruin=realized_ruin, realized_reach10=realized_reach10)


def simulate_fold(legs, fold_dates, arch, fee_name, fee_fn, B0, H, lam):
    """Chronological test-season simulation. Returns date log-growth array,
    ticket ROI records, and path summary. E operates at weekly-slate level
    because its staggered legs span Sunday waves and Monday-night anchor."""
    g_by_date = {dt: 0.0 for dt in fold_dates}
    roi_records = []
    B = float(B0)
    ruined = False

    if arch.startswith("E"):
        slate_order = (legs.groupby("slate")["date"].min()
                       .sort_values().index.tolist())
        for sl in slate_order:
            if ruined:
                break
            sl_legs = legs[legs["slate"] == sl]
            if len(sl_legs) == 0:
                continue
            tickets = make_E_combos(sl_legs, fee_fn, H)
            if not tickets:
                continue
            Bstart = B
            B_after_entry, alloc = allocate_tickets(B, tickets, lam)
            delta = 0.0
            for t, n, cost in alloc:
                E = cost
                Bmid = max(Bstart - E, 0.0)
                if not t["early_win"]:
                    d_net = -E
                    hcost = 0.0
                else:
                    p_h = float(np.clip(t["p_iso_final"], 0.01, 0.99))
                    price_h = float(np.clip(1.0 - p_h + HEDGE_SPREAD, 0.01, 0.99))
                    c_h = price_h + float(fee_fn(price_h))
                    m, hcost = choose_hedge(n, c_h, Bmid, p_h, Bstart, E)
                    if t["win"]:
                        d_net = -E - hcost + n
                    else:
                        d_net = -E - hcost + m
                delta += d_net
                roi_records.append((t["dates"][-1], t["gids"], float(d_net), float(cost + hcost)))
            Bnew = max(Bstart + delta, 0.0)
            if Bnew < 1e-9:
                Bnew = 1e-9
            g_sl = math.log(Bnew / max(Bstart, 1e-9))
            sl_dates = sorted(set(sl_legs["date"].astype(str)))
            for d in sl_dates:
                if d in g_by_date:
                    g_by_date[d] += g_sl / len(sl_dates)
            if Bnew < 1.0:
                ruined = True
            B = Bnew
        return _finalize(g_by_date, fold_dates, roi_records, B0)

    for dt in fold_dates:
        day = legs[legs["date"] == dt]
        if len(day) == 0:
            continue
        if ruined:
            continue
        if arch.startswith("A"):
            tickets = make_singles(day, fee_fn)
        elif arch.startswith("D"):
            tickets = make_singles(day, fee_fn)
        elif arch.startswith("B"):
            tickets = make_combos(day, 2, fee_fn, H, arch)
        elif arch.startswith("C"):
            tickets = make_combos(day, 3, fee_fn, H, arch)
        else:
            tickets = []
        if not tickets:
            continue
        Bstart = B
        if arch.startswith("D"):
            # wave-staggered rollover inside a day, compounding wave by wave
            alloc_all = []
            for wv in WAVE_ORDER:
                tw = [t for t in tickets if t["wave"] == wv]
                if not tw:
                    continue
                B, al = allocate_tickets(B, tw, lam)
                alloc_all.extend(al)
            alloc = alloc_all
        else:
            B, alloc = allocate_tickets(B, tickets, lam)
        for t, n, cost in alloc:
            prof_t = (n if t["win"] else 0.0) - cost
            roi_records.append((dt, t["gids"], float(prof_t), float(cost)))
        Bnew = max(B, 0.0)
        if Bnew < 1e-9:
            Bnew = 1e-9
        g_by_date[dt] = math.log(Bnew / max(Bstart, 1e-9))
        if Bnew < 1.0:
            ruined = True
        B = Bnew
    return _finalize(g_by_date, fold_dates, roi_records, B0)


# architecture specs
ARCHS = ["A_singles", "B_K2", "C_K3", "D_wave_rollover", "E_staggerK3_hedge"]
VARIANTS = []
for arch in ["A_singles"]:
    for lam in LAM_GRID:
        VARIANTS.append(dict(name=f"A_{lam:.2f}", arch=arch, lam=lam, is_combo=False, H=None))
for arch in ["B_K2", "C_K3"]:
    for lam in LAM_GRID:
        VARIANTS.append(dict(name=f"{arch}_{lam:.2f}", arch=arch, lam=lam, is_combo=True, H=None))
VARIANTS.append(dict(name="D_rollover_0.25", arch="D_wave_rollover", lam=0.25, is_combo=False, H=None))
VARIANTS.append(dict(name="E_staggerK3_hedge_0.25", arch="E_staggerK3_hedge", lam=0.25, is_combo=True, H=None))

FEE_FNS = {"taker": taker_fee, "maker": maker_fee}
cell_results = {}   # key -> metrics
boot_tots = {}      # key -> bootstrap total log-growth array
roi_tests = []      # (label, p)
all_tests = []      # (label, p)
log(f"Variants: {[v['name'] for v in VARIANTS]}; B0={B0_GRID}; H={H_GRID}")

fold_dates_map = {fn: sorted(fold_legs[fn]["date"].unique()) for fn in ("F1", "F2")}

# Pre-build results over folds/architectures/fees/H/B0
for fi, fname in enumerate(["F1", "F2"]):
    legs = fold_legs[fname]
    fdates = fold_dates_map[fname]
    log(f"=== simulate {fname}: dates={len(fdates)} legs={len(legs)} ===")
    for fee_name, fee_fn in FEE_FNS.items():
        for v in VARIANTS:
            Hs = H_GRID if v["is_combo"] else [1.0]
            for H in Hs:
                for B0 in B0_GRID:
                    key = f"{fname}|{v['name']}|fee={fee_name}|B0={B0:.0f}|H={H:.4f}"
                    sim = simulate_fold(legs, fdates, v["arch"], fee_name, fee_fn,
                                        B0, H, v["lam"])
                    # bootstrap log growth with fixed seed per (fold,fee,B0) for paired dominance
                    bseed = SEED + 1000 * fi + (0 if fee_name == "taker" else 500) + int(B0)
                    bl = boot_log_growth(sim["g"], B0, B=B_BOOT, seed=bseed)
                    boot_tots[key] = bl["tot"]
                    # ROI bootstrap by date and gid-cluster
                    rdf = sim["roi_df"]
                    if len(rdf):
                        rd = cluster_boot_roi(rdf["profit"].to_numpy(float),
                                              rdf["cost"].to_numpy(float),
                                              rdf["date"].astype(str).to_numpy(),
                                              B=B_BOOT, seed=bseed + 1)
                        rg = cluster_boot_roi(rdf["profit"].to_numpy(float),
                                              rdf["cost"].to_numpy(float),
                                              rdf["gids"].astype(str).to_numpy(),
                                              B=B_BOOT, seed=bseed + 2)
                        n_tickets = int(len(rdf))
                        tot_cost = float(rdf["cost"].sum())
                        tot_profit = float(rdf["profit"].sum())
                    else:
                        rd = rg = dict(roi=None, ci=[None, None], p=None)
                        n_tickets, tot_cost, tot_profit = 0, 0.0, 0.0
                    cell_results[key] = dict(
                        fold=fname, variant=v["name"], arch=v["arch"], lam=v["lam"],
                        fee=fee_name, B0=float(B0), H=float(H),
                        n_tickets=n_tickets, total_cost=tot_cost, total_profit=tot_profit,
                        roi=rd["roi"], roi_ci_date=rd["ci"], roi_p_date=rd["p"],
                        roi_ci_gid=rg["ci"], roi_p_gid=rg["p"],
                        mean_log_growth=bl["mean_log"],
                        log_growth_ci_date=bl["ci"],
                        log_growth_p=bl["p_pos"],
                        terminal_wealth=sim["terminal_wealth"],
                        P_ruin=bl["ruin"],
                        P_reach10x=bl["reach10"],
                        P_reach100x=bl["reach100"],
                        realized_ruin=sim["realized_ruin"],
                        realized_reach10x=sim["realized_reach10"],
                    )
                    if bl["p_pos"] is not None:
                        all_tests.append((f"{key}|log_growth_pos", bl["p_pos"]))
                    if rd["p"] is not None:
                        roi_tests.append((f"{key}|roi_date", rd["p"]))
                        all_tests.append((f"{key}|roi_date", rd["p"]))
                    if rg["p"] is not None:
                        roi_tests.append((f"{key}|roi_gid", rg["p"]))
                        all_tests.append((f"{key}|roi_gid", rg["p"]))
    log(f"  done {fname}; cells so far={len(cell_results)}")

# paired dominance vs A_0.50 baseline (same fold, fee, B0)
log("Step 6: paired dominance vs A_0.50 baseline")
base_key_map = {}
for fi, fname in enumerate(["F1", "F2"]):
    for fee_name in FEE_FNS:
        for B0 in B0_GRID:
            bk = f"{fname}|A_0.50|fee={fee_name}|B0={B0:.0f}|H=1.0000"
            base_key_map[(fname, fee_name, B0)] = bk
for key, c in cell_results.items():
    if key.endswith("A_0.50|fee=%s|B0=%d|H=1.0000" % (c["fee"], int(c["B0"]))):
        pass
    bk = base_key_map[(c["fold"], c["fee"], c["B0"])]
    tv = boot_tots[key]
    tb = boot_tots[bk]
    diff = tv - tb
    p_dom = float((1 + np.sum(diff <= 0)) / (B_BOOT + 1))
    ci = [float(np.percentile(diff, 2.5)), float(np.percentile(diff, 97.5))]
    c["dominance_vs_A050_diff"] = float(np.sum(c["g"]) - np.sum(cell_results[bk]["g"])) if "g" in c else None
    c["dominance_vs_A050_ci"] = ci
    c["dominance_vs_A050_p"] = p_dom
    c["is_baseline"] = (key == bk)
    all_tests.append((f"{key}|dominance_vs_A050", p_dom))

# fix dominance diff mean: use mean of diff (bootstrap) and realized sum diff
# (store realized total log growth already as mean_log_growth)
for key, c in cell_results.items():
    bk = base_key_map[(c["fold"], c["fee"], c["B0"])]
    c["dominance_vs_A050_diff"] = float(c["mean_log_growth"]
                                         - cell_results[bk]["mean_log_growth"])

# ----------------------------- 6. multiplicity & gates -------------------------
log("Step 7: full-family BH + Holm multiplicity and gates")
all_tests = [(l, p) for (l, p) in all_tests if p is not None and np.isfinite(p)]
labels = [t[0] for t in all_tests]
pvals = np.array([t[1] for t in all_tests], float)
qb = bh_q(pvals)
qh = holm_q(pvals)
mult = {labels[i]: dict(p=float(pvals[i]), q_bh=float(qb[i]), q_holm=float(qh[i]))
        for i in range(len(labels))}
for key, c in cell_results.items():
    for metric in ("log_growth_pos", "roi_date", "roi_gid", "dominance_vs_A050"):
        m = mult.get(f"{key}|{metric}")
        c[f"q_bh_{metric}"] = m["q_bh"] if m else None
        c[f"q_holm_{metric}"] = m["q_holm"] if m else None

MIN_TICKETS = 20


def cell_roi_ok(c):
    if c is None or c.get("roi") is None or c.get("n_tickets", 0) < MIN_TICKETS:
        return False
    dc = c.get("roi_ci_date") or [None, None]
    gc = c.get("roi_ci_gid") or [None, None]
    qd = c.get("q_bh_roi_date")
    qg = c.get("q_bh_roi_gid")
    if None in (dc[0], gc[0], qd, qg):
        return False
    return c["roi"] > 0 and dc[0] > 0 and gc[0] > 0 and qd <= 0.05 and qg <= 0.05


# EDGE gate: match cells across folds by (variant, fee, B0, H)
by_match = {}
for key, c in cell_results.items():
    mk = (c["variant"], c["fee"], c["B0"], c["H"])
    by_match.setdefault(mk, {})[c["fold"]] = c
edge_cells = []
deploy_cells = []
for mk, fmap in by_match.items():
    if "F1" in fmap and "F2" in fmap:
        if cell_roi_ok(fmap["F1"]) and cell_roi_ok(fmap["F2"]):
            edge_cells.append(dict(
                variant=mk[0], fee=mk[1], B0=mk[2], H=mk[3],
                F1=dict(n_tickets=fmap["F1"]["n_tickets"], roi=fmap["F1"]["roi"],
                        roi_ci_date=fmap["F1"]["roi_ci_date"], roi_ci_gid=fmap["F1"]["roi_ci_gid"],
                        q_bh_date=fmap["F1"]["q_bh_roi_date"], q_bh_gid=fmap["F1"]["q_bh_roi_gid"]),
                F2=dict(n_tickets=fmap["F2"]["n_tickets"], roi=fmap["F2"]["roi"],
                        roi_ci_date=fmap["F2"]["roi_ci_date"], roi_ci_gid=fmap["F2"]["roi_ci_gid"],
                        q_bh_date=fmap["F2"]["q_bh_roi_date"], q_bh_gid=fmap["F2"]["q_bh_roi_gid"])))
        # DEPLOYABLE FIX: significant OOS improvement over baseline A_0.50 in both folds
        d1, d2 = fmap["F1"], fmap["F2"]
        if (not d1["is_baseline"] and not d2["is_baseline"]
                and d1.get("dominance_vs_A050_ci", [None])[0] is not None
                and d2.get("dominance_vs_A050_ci", [None])[0] is not None
                and d1["dominance_vs_A050_ci"][0] > 0
                and d2["dominance_vs_A050_ci"][0] > 0
                and d1.get("q_bh_dominance_vs_A050") is not None
                and d2.get("q_bh_dominance_vs_A050") is not None
                and d1["q_bh_dominance_vs_A050"] <= 0.05
                and d2["q_bh_dominance_vs_A050"] <= 0.05):
            deploy_cells.append(dict(variant=mk[0], fee=mk[1], B0=mk[2], H=mk[3],
                                     F1_diff=d1["dominance_vs_A050_diff"],
                                     F2_diff=d2["dominance_vs_A050_diff"],
                                     F1_q=d1["q_bh_dominance_vs_A050"],
                                     F2_q=d2["q_bh_dominance_vs_A050"]))

edge_gate = len(edge_cells) > 0
deploy_gate = len(deploy_cells) > 0
if edge_gate:
    verdict = "EDGE"
elif deploy_gate:
    verdict = "DEPLOYABLE FIX"
else:
    verdict = "NO EDGE"
log(f"Verdict={verdict} edge_cells={len(edge_cells)} deploy_cells={len(deploy_cells)}")
log(f"Multiplicity family={len(labels)} BH<=0.05={int(np.sum(qb<=0.05))} "
    f"Holm<=0.05={int(np.sum(qh<=0.05))} min_q={float(np.min(qb)) if len(qb) else None}")

# best cell summaries per fold/variant/B0/fee/H (by mean log growth)
best_cells = []
for key, c in cell_results.items():
    best_cells.append(dict(key=key, fold=c["fold"], variant=c["variant"], fee=c["fee"],
                           B0=c["B0"], H=c["H"], n_tickets=c["n_tickets"],
                           roi=c["roi"], mean_log_growth=c["mean_log_growth"],
                           log_growth_ci=c["log_growth_ci_date"],
                           log_growth_q=c["q_bh_log_growth_pos"],
                           P_ruin=c["P_ruin"], P_reach10x=c["P_reach10x"],
                           P_reach100x=c["P_reach100x"],
                           terminal_wealth=c["terminal_wealth"],
                           dominance_diff=c["dominance_vs_A050_diff"],
                           dominance_ci=c["dominance_vs_A050_ci"],
                           dominance_q=c["q_bh_dominance_vs_A050"]))
best_cells = sorted(best_cells, key=lambda x: (x["fold"], -x["mean_log_growth"]))

f3_note = ("Zero-refit F3 Dec-2026 NFL <1h real-ask sanity check unavailable: "
           "odds_hist.db has no NFL prop_lines snapshots after 2026-01-04, and "
           "fs_parlay_forward_legs.parquet contains no NFL rows; fs_nfl_forward_legs.csv "
           "has no snapshot/window schema and ask equals market-implied side probability "
           "(same limitation as FBQ-296/FBQ-311).")

out = dict(
    study_id="FBQ-313",
    title="Packaging FBQ-296's NFL <1h Conformal-Abstain Edge: Singles vs Same-Slate Cross-Game Combos vs Weekly Rollover Under Real Fees & $10->$1M Compounding",
    timestamp=datetime.now(timezone.utc).isoformat(),
    verdict=verdict,
    edge=edge_gate,
    deployable_fix=deploy_gate,
    edge_cells=edge_cells,
    deploy_cells=deploy_cells,
    seeds=dict(seed=SEED, bootstrap_B=B_BOOT),
    data_audit=dict(
        odds_hist_uri="file:/workspace/master-betting/data/odds_hist.db?mode=ro",
        nfl_raw_rows=int(len(pl)),
        nfl_window_panel_rows=int(len(ws)),
        excluded_bad_dates=["11-28", "11-29"],
        folds=[dict(name="F1", train=["2023-24"], test="2024-25"),
               dict(name="F2", train=["2023-24", "2024-25"], test="2025-26")],
        fees=dict(taker="ceil(0.07*p*(1-p)*100)/100",
                  maker_stress="ceil(0.0175*p*(1-p)*100)/100"),
        min_stake_dollars=1.0,
        rfq_haircut_definition="cost_per_contract = clip(prod(leg asks)/H, 0.01, 0.98) + exact fee(p_combo); singles use ask (H=1)",
        hedge_spread_used=HEDGE_SPREAD,
        hedge_source="SLQ-017-style late-stage partial hedge on final SNF/MNF anchor leg, integer contracts",
    ),
    reproduction_fbq296=repro,
    fold_diagnostics=fold_diag,
    rfq_haircut_calibration=rfq_cal,
    variants=[dict(name=v["name"], arch=v["arch"], lam=v["lam"], is_combo=v["is_combo"])
              for v in VARIANTS],
    cell_results=cell_results,
    best_cells=best_cells,
    multiplicity=dict(
        family_size=len(labels),
        bh_05=int(np.sum(qb <= 0.05)),
        holm_05=int(np.sum(qh <= 0.05)),
        min_bh_q=float(np.min(qb)) if len(qb) else None,
        labels={l: mult[l] for l in labels} if len(labels) <= 60 else None,
    ),
    f3_note=f3_note,
    limitations=[
        "Wave rollover early_10am_pt -> late_1pm_pt is evaluated as a sequential bankroll model; at strict <1h pre-kickoff entry (3:25pm ET for 4:25pm ET late games) early games are not yet final, so only early/late -> SNF/MNF rollover is strictly executable.",
        "Combos are formed deterministically from the FBQ-296 traded leg stream by edge score with distinct gids per ticket; combo fill price uses the Kalshi RFQ haircut grid applied to the product of leg ask proxies (real order-book combo quotes are not in the historical leg panel).",
        "Historical leg asks are consensus no-vig plus recorded Kalshi markup proxies (same as FBQ-296), not executable order-book prints.",
        "Bootstrap P(ruin) and P(reach 10x/100x) resample date clusters with replacement and compound the resampled date log-growth path; they describe sampling variability of the test-season path, not a new-season forecast.",
        "F3 Dec-2026 zero-refit NFL <1h check unavailable (no NFL snapshots after 2026-01-04; no NFL forward legs in forward parquet).",
    ],
)

with open(OUT_JSON, "w") as fh:
    json.dump(out, fh, indent=1, default=float)
log("wrote", OUT_JSON)

# ----------------------------- 7. markdown report -----------------------------
md = []
A = md.append
A("# FBQ-313 — Packaging FBQ-296's NFL <1h Conformal-Abstain Edge: Ticket Architecture Comparison")
A("")
A(f"**Verdict: {verdict}**  ")
A(f"**Generated:** {out['timestamp']}  ")
A(f"**Seeds:** {SEED}; bootstrap B={B_BOOT} over NFL game-days; exact taker/maker fees; "
  f"BH + Holm across full family of {len(labels)} tests.")
A("")
A("## Hypothesis & design")
A("FBQ-296 proved ~800 NFL `<1h` traded legs per season earn +10.8% (F1) / +15.3% (F2) taker ROI with a large ask-gap cushion. FBQ-303 showed the $1-minimum integer overbet blocks a $10 bankroll on standard singles. This study simulates 5 ticket architectures from the reproduced FBQ-296 strictly-OOS NFL `<1h` traded stream:")
A("- (A) Fractional-Kelly singles at 0.25x / 0.50x")
A("- (B) Same-slate cross-game K=2 combos at 0.25x / 0.50x")
A("- (C) Same-slate cross-game K=3 combos at 0.25x / 0.50x")
A("- (D) Wave-staggered 10am PT -> 1pm PT -> SNF rollover (0.25x)")
A("- (E) Staggered K=3 (distinct waves, SNF/MNF anchor) with SLQ-017 final-leg partial hedge (0.25x)")
A("")
A("Grid: `B0 in {$10, $25, $50, $100, $500}`, exact $1 integer contracts, Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100` and maker stress `ceil(0.0175*p*(1-p)*100)/100`, RFQ haircut `H in {0.85, 0.90, 0.9660}` for combos (cost/contract = `prod(leg asks)/H + fee`; singles H=1).")
A("")
A("## 1. FBQ-296 replication (strict chronological OOS)")
A("| Fold | zone n | router traded n | NFL <1h n_opp | NFL <1h n_traded | ROI | date 95% CI | gid 95% CI | hit rate | mean ask |")
A("|---|---:|---:|---:|---:|---:|---|---|---:|---:|")
for fn in ["F1", "F2"]:
    r = repro[fn]
    A(f"| {fn} | {r['n_zone']} | {r['n_router']} | {r['n_opp']} | {r['n_traded']} | "
      f"{r['roi_1h']*100:+.2f}% | [{r['roi_1h_ci_date'][0]*100:+.2f}%, {r['roi_1h_ci_date'][1]*100:+.2f}%] | "
      f"[{r['roi_1h_ci_gid'][0]*100:+.2f}%, {r['roi_1h_ci_gid'][1]*100:+.2f}%] | "
      f"{r['hit_rate']:.3f} | {r['mean_ask']:.3f} |")
A("")
A(f"Zero gid overlap between train and test and no Nov 28-29 rows were asserted in both folds. "
  f"Wave counts: F1={fold_legs['F1']['wave'].value_counts().to_dict()}, F2={fold_legs['F2']['wave'].value_counts().to_dict()}.")
A("")
A("## 2. Empirical RFQ haircut calibration (`real_kalshi_combos.jsonl`, read-only)")
A("| Bin | n | median H | q25 | q75 |")
A("|---|---:|---:|---:|---:|")
for bn in ["K2", "K3", "K2_3", "K4_6", "all"]:
    v = rfq_cal.get(bn, {})
    if v.get("n", 0) > 0:
        A(f"| {bn} | {v['n']} | {v['median']:.4f} | {v['q25']:.4f} | {v['q75']:.4f} |")
    else:
        A(f"| {bn} | 0 | NA | NA | NA |")
A("")
A(f"Primary stress grid uses H in {H_GRID} as specified; empirical cross-category medians are reference. "
  f"Late-stage hedge spread uses empirical NFL ask-over-fair median = {HEDGE_SPREAD:.4f}.")
A("")
A("## 3. Architecture results (top cells by mean log-growth per fold, taker and maker)")
for fn in ["F1", "F2"]:
    A(f"### {fn} — top 12 cells")
    A("| Variant | Fee | B0 | H | n_tickets | ROI | Mean log growth | 95% CI (date) | BH q | P(ruin) | P(10x) | P(100x) | Term W | vs A_0.50 diff CI |")
    A("|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|")
    rows = [x for x in best_cells if x["fold"] == fn][:12]
    for x in rows:
        A(f"| {x['variant']} | {x['fee']} | ${x['B0']:.0f} | {x['H']:.4f} | {x['n_tickets']} | "
          f"{(x['roi']*100 if x['roi'] is not None else float('nan')):+.2f}% | "
          f"{x['mean_log_growth']:+.3f} | [{x['log_growth_ci'][0]:+.3f}, {x['log_growth_ci'][1]:+.3f}] | "
          f"{(x['log_growth_q'] if x['log_growth_q'] is not None else float('nan')):.4g} | "
          f"{x['P_ruin']:.3f} | {x['P_reach10x']:.3f} | {x['P_reach100x']:.3f} | "
          f"{x['terminal_wealth']:.2f} | [{x['dominance_ci'][0]:+.3f}, {x['dominance_ci'][1]:+.3f}] |")
    A("")
A("## 4. Best-by-variant summary (taker, H per grid, selected B0 points)")
A("| Fold | Variant | Fee | B0 | H | n | ROI | Mean log growth | P(ruin) | P(10x) | P(100x) | Term W |")
A("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for fn in ["F1", "F2"]:
    for v in VARIANTS:
        sub = [c for k, c in cell_results.items()
               if c["fold"] == fn and c["variant"] == v["name"] and c["fee"] == "taker"]
        # pick B0=50, H=0.90 for combos else 1
        Hs = H_GRID[1] if v["is_combo"] else 1.0
        sub = [c for c in sub if abs(c["B0"] - 50.0) < 1e-6 and abs(c["H"] - Hs) < 1e-9]
        for c in sub:
            A(f"| {fn} | {c['variant']} | {c['fee']} | ${c['B0']:.0f} | {c['H']:.4f} | {c['n_tickets']} | "
              f"{(c['roi']*100 if c['roi'] is not None else float('nan')):+.2f}% | "
              f"{c['mean_log_growth']:+.3f} | {c['P_ruin']:.3f} | {c['P_reach10x']:.3f} | "
              f"{c['P_reach100x']:.3f} | {c['terminal_wealth']:.2f} |")
A("")
A("## 5. Multiplicity, gates and verdict")
A(f"- Full family: **{len(labels)}** tests (all log-growth positivity, ROI date/gid, paired dominance vs A_0.50); "
  f"BH q<=0.05: **{int(np.sum(qb<=0.05))}**; Holm q<=0.05: **{int(np.sum(qh<=0.05))}**; min BH q: {float(np.min(qb)) if len(qb) else None}.")
A(f"- **EDGE gate** (positive post-fee ROI in both folds with date & gid 95% CI > 0 and BH q <= 0.05): **{edge_gate}** ({len(edge_cells)} cells).")
A(f"- **DEPLOYABLE FIX gate** (significant OOS improvement over A_0.50 baseline in both folds, BH q <= 0.05): **{deploy_gate}** ({len(deploy_cells)} cells).")
A(f"- **Verdict: {verdict}**.")
if edge_cells:
    A("")
    A("| Variant | Fee | B0 | H | F1 ROI | F2 ROI | F1 q_date | F2 q_date |")
    A("|---|---|---:|---:|---:|---:|---:|---:|")
    for ec in edge_cells[:20]:
        A(f"| {ec['variant']} | {ec['fee']} | ${ec['B0']:.0f} | {ec['H']:.4f} | "
          f"{ec['F1']['roi']*100:+.2f}% | {ec['F2']['roi']*100:+.2f}% | "
          f"{ec['F1']['q_bh_date']:.4g} | {ec['F2']['q_bh_date']:.4g} |")
A("")
A("## 6. F3 Dec-2026 zero-refit check")
A(f"- {f3_note}")
A("")
A("## 7. Limitations")
for x in out["limitations"]:
    A(f"- {x}")
A("")
A("Research only: `data/odds_hist.db` read-only (`?mode=ro`); no database writes; no bets/RFQs/live endpoints/secrets; no raw prediction dumps retained.")
A("")

with open(OUT_MD, "w") as fh:
    fh.write("\n".join(md))
log("wrote", OUT_MD)

# ----------------------------- 8. MASTER_FINDINGS 5-line summary -----------------
best_f1 = [x for x in best_cells if x["fold"] == "F1"][:1]
best_f2 = [x for x in best_cells if x["fold"] == "F2"][:1]
summary_lines = [
    "",
    "## FBQ-313 verified summary (2026-12-23)",
    f"1. **Verdict: {verdict}** (EDGE={edge_gate}, DEPLOYABLE_FIX={deploy_gate}); reproduced FBQ-296 NFL <1h traded stream "
    f"F1 n={repro['F1']['n_traded']} ROI={repro['F1']['roi_1h']*100:+.2f}% CI_date={repro['F1']['roi_1h_ci_date']} "
    f"CI_gid={repro['F1']['roi_1h_ci_gid']}; F2 n={repro['F2']['n_traded']} ROI={repro['F2']['roi_1h']*100:+.2f}% "
    f"CI_date={repro['F2']['roi_1h_ci_date']} CI_gid={repro['F2']['roi_1h_ci_gid']}; zero gid overlap, Nov 28-29 excluded.",
    f"2. **Architectures:** A fractional-Kelly singles 0.25x/0.50x, B cross-game K=2 combos, C cross-game K=3 combos, "
    f"D 10am->1pm->SNF wave rollover, E staggered K=3 with SLQ-017 final-leg hedge; B0 in {{$10,$25,$50,$100,$500}}, "
    f"$1 integer contracts, taker/maker fees, RFQ haircuts H in {{0.85,0.90,0.9660}}.",
    f"3. **Best cells:** F1={best_f1[0]['variant'] if best_f1 else 'NA'} fee={best_f1[0]['fee'] if best_f1 else 'NA'} "
    f"B0=${best_f1[0]['B0']:.0f} mean_log={best_f1[0]['mean_log_growth']:+.3f} ROI={best_f1[0]['roi'] if best_f1 else 'NA'}; "
    f"F2={best_f2[0]['variant'] if best_f2 else 'NA'} fee={best_f2[0]['fee'] if best_f2 else 'NA'} "
    f"B0=${best_f2[0]['B0']:.0f} mean_log={best_f2[0]['mean_log_growth']:+.3f} ROI={best_f2[0]['roi'] if best_f2 else 'NA'}.",
    f"4. **Multiplicity/gates:** full-family {len(labels)} tests, BH q<=0.05={int(np.sum(qb<=0.05))}, "
    f"Holm q<=0.05={int(np.sum(qh<=0.05))}, min BH q={float(np.min(qb)) if len(qb) else None}; "
    f"EDGE cells={len(edge_cells)}, DEPLOYABLE FIX cells={len(deploy_cells)}; F3 Dec-2026 unavailable (no NFL snapshots after 2026-01-04).",
    f"5. **Artifacts:** `fbq313_nfl_prekickoff_conformal_ticket_architecture_singles_vs_combos.py/.json/.md`; "
    f"read-only odds_hist.db mode=ro + parquet/jsonl inputs, no raw prediction dumps retained, no bets/RFQs/secrets/live processes, no git push.",
]
with open(MASTER, "a") as fh:
    fh.write("\n".join(summary_lines) + "\n")
log("appended summary to MASTER_FINDINGS.md")
log("DONE")
