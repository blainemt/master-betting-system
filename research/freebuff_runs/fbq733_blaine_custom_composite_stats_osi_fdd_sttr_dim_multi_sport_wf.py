#!/usr/bin/env python3
"""FBQ-733 (Blaine t3016u): Custom Composite Stats OSI, FDD, STTR & DIM
Cross-Sport Walk-Forward Test (NBA, NHL, NFL, NCAAB).

Research only. Zero live wiring, zero bets/orders/APIs/secrets; zero SQLite
opened (derived parquet/pkl/csv/json only). CoS-064 guardrails:
  - real-vig consensus / real Kalshi asks only; translated_main_fair used=0
  - ET slate_date joins everywhere (UTC timestamps converted to America/New_York)
  - full F3 coverage gate (15+ ET dates, 23k+ legs from quote_time_log +
    results.jsonl; never single-date real_kalshi_combos.jsonl)
  - maker claims require fill-conditional adverse-selection simulation
    (maker_fill_simulator.py + fbq404_work/shadow_sim.parquet)
"""
import os, sys, json, glob, math, time, re, subprocess, unicodedata
from datetime import datetime
from collections import Counter
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import duckdb
import pyarrow.parquet as pq
from scipy.special import expit
from scipy.optimize import minimize

T0 = time.time()
STUDY = "FBQ-733"
HERE = "/workspace/master-betting/research/freebuff_runs"
ROOT = "/workspace/master-betting"
STEM = "fbq733_blaine_custom_composite_stats_osi_fdd_sttr_dim_multi_sport_wf"
WORK = os.path.join(HERE, "_fbq733_work")
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
PREDS_CSV = os.path.join(HERE, STEM + "_preds.csv")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")

NBA_BASE = os.path.join(HERE, "fs_nba_base.parquet")
NBA_TG = os.path.join(ROOT, "data/nba_factors/team_games.pkl")
NBA_PF = os.path.join(ROOT, "data/nba_factors/player_features.pkl")
NBA_BOX = os.path.join(ROOT, "data/raw/nba_box")
BOX_ALL = os.path.join(HERE, "fbq491_work/box_all.pkl")
NHL_DATASET = os.path.join(HERE, "fs_nhl_dataset.parquet")
NHL_CONTRACTS = os.path.join(HERE, "fs_nhl_contracts_features.parquet")
NFL_DATASET = os.path.join(HERE, "fs_nfl_dataset.parquet")
NFL_CONTRACTS = os.path.join(HERE, "fs_nfl_contracts_features.parquet")
NFL_GAMES = os.path.join(ROOT, "data/raw/nfl_games.csv")
CBB = os.path.join(ROOT, "data/cbb")
NCAAB_FEAT = os.path.join(HERE, "fs_ncaab_features.parquet")
NCAAB_CLOSING = os.path.join(CBB, "closing_all_books.parquet")
QUOTE_GLOB = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
SHADOW = os.path.join(HERE, "fbq404_work/shadow_sim.parquet")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND = os.path.join(HERE, "blind_recompute.py")

ET = ZoneInfo("America/New_York")
SEED = 7332026
B_BOOT = 2000
TAKER = 0.07
EDGE_MIN = 0.01
NOV_EXCL = {"2026-11-28", "2026-11-29"}
os.makedirs(WORK, exist_ok=True)


def log(msg):
    print(f"[FBQ-733 {time.time()-T0:7.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


def am2p(o):
    o = pd.to_numeric(o, errors="coerce")
    return np.where(o >= 100, 100.0 / (o + 100.0),
                    np.where(o <= -100, (-o) / (-o + 100.0), np.nan))


def logit_p(p, eps=1e-5):
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def fee_ceil(a, rate=TAKER):
    a = np.clip(np.asarray(a, dtype=float), 0.0, 1.0)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


def logloss_vec(p, y):
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def fit_offset(Xtr, ytr, off, l2=25.0):
    X = np.asarray(Xtr, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    if X.shape[1] == 0:
        y = np.asarray(ytr, dtype=float)
        o = np.asarray(off, dtype=float)

        def f0(w):
            z = w[0] + o
            return (np.logaddexp(0, z) - y * z).mean()

        r = minimize(f0, np.zeros(1), method="L-BFGS-B", options={"maxiter": 200})
        return (r.x, np.zeros(0), np.ones(0))

    mu = np.nanmean(X, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isnan(X), mu, X)
    sd = np.nanstd(Xf, axis=0)
    sd = np.where((sd > 0) & np.isfinite(sd), sd, 1.0)
    Z = (Xf - mu) / sd
    y = np.asarray(ytr, dtype=float)
    o = np.asarray(off, dtype=float)

    def f(w):
        z = Z @ w[:-1] + w[-1] + o
        return (np.logaddexp(0, z) - y * z).mean() + 0.5 * l2 * np.sum(w[:-1] ** 2) / len(y)

    def g(w):
        z = Z @ w[:-1] + w[-1] + o
        p = expit(z)
        e = (p - y) / len(y)
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / len(y)
        gw[-1] = e.sum()
        return gw

    r = minimize(f, np.zeros(Z.shape[1] + 1), jac=g, method="L-BFGS-B", options={"maxiter": 400})
    return r.x, mu, sd


def predict_offset(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    if X.shape[1] == 0:
        return expit(w[0] + np.asarray(off, dtype=float))
    Xf = np.where(np.isnan(X), mu, X)
    return expit(((Xf - mu) / sd) @ w[:-1] + w[-1] + np.asarray(off, dtype=float))


def lgbm_fit_predict(tr, te, feats, ycol="y", pcol="p_market", pcol_te=None, seed=SEED):
    import lightgbm as lgb
    def mk(df, pv):
        cols = [logit_p(pv)]
        for f in feats:
            cols.append(pd.to_numeric(df[f], errors="coerce").to_numpy(float))
        return np.column_stack(cols)
    Xtr = mk(tr, tr[pcol].to_numpy(float))
    if pcol_te is None:
        pcol_te = pcol
    Xte = mk(te, te[pcol_te].to_numpy(float) if isinstance(pcol_te, str) else pcol_te)
    ytr = tr[ycol].to_numpy(float)
    # impute NaN with train medians
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isnan(Xtr), med, Xtr)
    Xte = np.where(np.isnan(Xte), med, Xte)
    m = lgb.LGBMClassifier(n_estimators=220, learning_rate=0.03, num_leaves=15,
                           min_child_samples=200, subsample=0.8, subsample_freq=1,
                           colsample_bytree=0.8, reg_lambda=5.0, random_state=seed,
                           n_jobs=2, verbose=-1)
    m.fit(Xtr, ytr)
    return m.predict_proba(Xte)[:, 1]


def cluster_boot(delta, clusters, B=B_BOOT, seed=SEED):
    rng = np.random.default_rng(seed)
    clusters = pd.Series(clusters).astype(str).values
    if len(delta) == 0:
        return [None, None], None
    uc, inv = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inv, weights=np.asarray(delta, float))
    cnts = np.bincount(inv)
    n = len(uc)
    if n < 5:
        return [None, None], None
    idx = rng.integers(0, n, size=(B, n))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(np.mean(delta))
    p = np.mean(bs <= 0) if d0 >= 0 else np.mean(bs >= 0)
    p = min(1.0, 2 * float(p))
    return [float(lo), float(hi)], p


def bh_q(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        idx = order[rank - 1]
        val = min(prev, p[idx] * n / rank)
        q[idx] = val
        prev = val
    return q


def holm_adj(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    adj_sorted = np.empty(n)
    running = 0.0
    for rank in range(1, n + 1):
        idx = order[rank - 1]
        running = max(running, min(1.0, p[idx] * (n - rank + 1)))
        adj_sorted[rank - 1] = running
    adj = np.empty(n)
    adj[order] = adj_sorted
    return adj


def norm_name(s):
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+(jr|sr|ii|iii|iv|v)$", "", s.strip())
    return re.sub(r"\s+", " ", s)


def norm_team(s):
    if not isinstance(s, str):
        return ""
    s = s.upper().strip()
    alias = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "UTAH": "UTA", "WSH": "WAS",
             "LA": "LAL", "LV": "VGK", "TB": "TBL", "SJ": "SJS", "NJ": "NJD",
             "LAR": "LA", "JAC": "JAX", "WAS": "WSH"}
    return alias.get(s, s)


def _et_date_from_utc(series):
    dt = pd.to_datetime(series, utc=True, errors="coerce")
    return dt.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def _prev_cum(df, val, keys):
    s = df[val].fillna(0.0)
    return s.groupby([df[k] for k in keys]).cumsum() - s


def add_games_last_days(tg, group_cols, date_col, days=10):
    """For each row (assumed one game per group/date), count strictly prior games in last `days` days."""
    out = np.zeros(len(tg), dtype=float)
    dts = pd.to_datetime(tg[date_col], errors="coerce").values.astype("datetime64[D]").astype("int64")
    idx_arr = np.arange(len(tg))
    for _, idx in tg.groupby(group_cols, sort=False).indices.items():
        idx = np.asarray(idx)
        d = dts[idx]
        order = np.argsort(d, kind="stable")
        ds = d[order]
        cnt = np.empty(len(ds))
        for i in range(len(ds)):
            lo = np.searchsorted(ds, ds[i] - days, side="left")
            cnt[i] = i - lo
        out[idx[order]] = cnt
    return out


def add_prior_roll(df, group_cols, cols, w=10, minp=3, funcs=("mean", "median", "std")):
    df = df.sort_values(group_cols + ["date", "gid"]).reset_index(drop=True)
    for col in cols:
        g = df.groupby(group_cols, sort=False)[col]
        if "mean" in funcs:
            df[f"{col}_m{w}"] = g.transform(lambda s: s.shift(1).rolling(w, min_periods=minp).mean())
        if "median" in funcs:
            df[f"{col}_med{w}"] = g.transform(lambda s: s.shift(1).rolling(w, min_periods=minp).median())
        if "std" in funcs:
            df[f"{col}_sd{w}"] = g.transform(lambda s: s.shift(1).rolling(w, min_periods=minp).std())
    return df


# ===========================================================================
# STANDARD COMPOSITE FORMULAS
# ===========================================================================
def comp_osi(min_floor, role_cons, foul_risk, blowout_risk):
    return (min_floor * role_cons) / (1.0 + foul_risk + blowout_risk)


def comp_fdd(load, travel, tz, b2b, three_in_four, alt, age_years, age_center=27.0):
    debt = (0.4 * load + travel + tz + 0.5 * b2b + 0.25 * three_in_four + 0.3 * alt)
    return debt * (np.clip(age_years, 18, 45) / age_center)


def comp_sttr(mean_v, med_v, err):
    return (mean_v - med_v) / np.maximum(err, 0.5)


def comp_dim(swing, draft, contract):
    return np.clip(swing, 0, 2) + np.clip(draft, 0, 2) + np.clip(contract, 0, 2)


def add_common_creative(df):
    df["cr1"] = df["osi"] / (1.0 + np.clip(df["fdd"], 0, None))
    df["cr2"] = df["sttr"] * df["dim"]
    for c in ["osi", "fdd", "sttr", "dim", "cr1", "cr2", "cr3"]:
        if c not in df.columns:
            df[c] = 0.0
        df[c] = pd.to_numeric(df[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
    return df


# ===========================================================================
# TEAM STANDINGS / PRIOR ROLLING HELPERS
# ===========================================================================
NBA_CONF = {}
for _t in ["BOS", "BKN", "NY", "PHI", "TOR", "CHI", "CLE", "DET", "IND", "MIL",
           "ATL", "CHA", "MIA", "ORL", "WSH"]:
    NBA_CONF[_t] = "E"
for _t in ["DEN", "MIN", "OKC", "POR", "UTAH", "GS", "LAC", "LAL", "PHX", "SAC",
           "DAL", "HOU", "MEM", "NO", "SA"]:
    NBA_CONF[_t] = "W"

NFL_CONF = {}
for _t in ["BUF", "MIA", "NE", "NYJ", "BAL", "CIN", "CLE", "PIT", "HOU", "IND",
           "JAX", "TEN", "DEN", "KC", "LV", "LAC"]:
    NFL_CONF[_t] = "AFC"
for _t in ["DAL", "NYG", "PHI", "WSH", "CHI", "DET", "GB", "MIN", "ATL", "CAR",
           "NO", "TB", "ARI", "LA", "SF", "SEA"]:
    NFL_CONF[_t] = "NFC"

NBA_TZ = {"BOS": 0, "BKN": 0, "NY": 0, "PHI": 0, "TOR": 0, "CHI": 1, "CLE": 0, "DET": 0,
          "IND": 0, "MIL": 1, "ATL": 0, "CHA": 0, "MIA": 0, "ORL": 0, "WSH": 0,
          "DEN": 2, "MIN": 1, "OKC": 1, "POR": 3, "UTAH": 2, "GS": 3, "LAC": 3,
          "LAL": 3, "PHX": 2, "SAC": 3, "DAL": 1, "HOU": 1, "MEM": 1, "NO": 1, "SA": 1}


def build_nba_team_history(tg):
    """Causal per (season, team, date) standings + schedule features from team_games."""
    tg = tg.copy()
    tg["date"] = tg["date"].astype(str).str[:10]
    for c in ["pts", "opp_pts"]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce").fillna(0.0)
    tg["win"] = (tg["pts"] > tg["opp_pts"]).astype(float)
    tg["blowout"] = ((tg["pts"] - tg["opp_pts"]).abs() >= 15).astype(float)
    tg["total_pts"] = tg["pts"] + tg["opp_pts"]
    tg["margin"] = tg["pts"] - tg["opp_pts"]
    tg = tg.drop_duplicates(["season", "gid", "team"]).sort_values(["season", "team", "date", "gid"]).reset_index(drop=True)
    # prior rolling per team-season
    g = tg.groupby(["season", "team"], sort=False)
    tg["gp_prior"] = g.cumcount()
    for col, fn in [("win", "sum"), ("blowout", "sum"), ("total_pts", "mean"), ("margin", "mean")]:
        tg["p_" + col] = g[col].transform(lambda s: s.shift(1).rolling(20, min_periods=1).mean() if fn == "mean"
                                          else s.shift(1).cumsum())
    tg["p_winpct"] = tg["p_win"] / tg["gp_prior"].replace(0, np.nan)
    tg["p_blowout_rate"] = tg["p_blowout"] / tg["gp_prior"].replace(0, np.nan)
    # prior dates for rest/b2b/games_last7
    tg["prev_date"] = g["date"].shift(1)
    dd = (pd.to_datetime(tg["date"]) - pd.to_datetime(tg["prev_date"])).dt.days
    tg["rest_days"] = (dd - 1).fillna(3).clip(0, 14)
    tg["b2b"] = (dd <= 1).fillna(False).astype(float)
    tg["three_in_four"] = 0.0
    for (season, team), idx in tg.groupby(["season", "team"]).indices.items():
        idx = np.asarray(idx)
        ds = pd.to_datetime(tg.loc[idx, "date"]).values.astype("datetime64[D]")
        for i in range(len(idx)):
            prior = ds[:i]
            recent = int(((prior >= ds[i] - np.timedelta64(3, "D")) & (prior < ds[i])).sum()) + 1
            tg.loc[idx[i], "three_in_four"] = 1.0 if recent >= 3 else 0.0
    tg["games_last7"] = 0.0
    for (season, team), idx in tg.groupby(["season", "team"]).indices.items():
        idx = np.asarray(idx)
        ds = pd.to_datetime(tg.loc[idx, "date"]).values.astype("datetime64[D]")
        for i in range(len(idx)):
            lo = np.searchsorted(ds, ds[i] - np.timedelta64(7, "D"), side="left")
            tg.loc[idx[i], "games_last7"] = float(i - lo)
    # conference rank + swing/draft as of prior date (for each date snapshot)
    swing = np.zeros(len(tg)); draft = np.zeros(len(tg))
    for season in sorted(tg["season"].dropna().unique()):
        sub = tg[tg["season"] == season]
        all_dates = sorted(sub["date"].unique())
        for d in all_dates:
            prior = sub[sub["date"] < d]
            if len(prior) == 0:
                continue
            rec = prior.groupby("team").agg(w=("win", "sum"), gp=("win", "count"))
            teams = list(rec.index)
            rec["winpct"] = rec["w"] / rec["gp"].clip(lower=1)
            mask = (sub["date"] == d).to_numpy()
            idxs = np.where(mask)[0]
            for idx in idxs:
                t = sub.iloc[idx]["team"]
                if t not in rec.index:
                    continue
                rem = max(82.0 - float(rec.loc[t, "gp"]), 0.0)
                grp = [u for u in teams if NBA_CONF.get(norm_team(u)) == NBA_CONF.get(norm_team(t))]
                if not grp:
                    grp = teams
                rank = 1 + sum(1 for u in grp if rec.loc[u, "w"] > rec.loc[t, "w"]) + \
                    0.5 * sum(1 for u in grp if rec.loc[u, "w"] == rec.loc[t, "w"])
                late = float(np.clip((40.0 - rem) / 40.0, 0, 1))
                sw = max(math.exp(-((rank - 6) / 2.5) ** 2), math.exp(-((rank - 10) / 2.5) ** 2))
                swing[idx] = sw * late
                draft[idx] = float(np.clip((11.0 - rank) / 4.0, 0, 1)) * late
    tg["swing"] = swing
    tg["draft"] = draft
    # current row features = prior snapshot (merge standings of same date computed above before game)
    cols = ["season", "gid", "team", "date", "gp_prior", "p_winpct", "p_blowout_rate",
            "p_total_pts", "p_margin", "rest_days", "b2b", "three_in_four", "games_last7",
            "swing", "draft"]
    return tg[cols].copy()


def attach_nba_team_feats(df, tg_feat, season_col="season_i", team_col="team", date_col="date"):
    tf = tg_feat.rename(columns={"gp_prior": "t_gp", "p_winpct": "t_winpct",
                                 "p_blowout_rate": "t_blowout_rate", "p_total_pts": "t_total_pts",
                                 "p_margin": "t_margin", "swing": "t_swing", "draft": "t_draft",
                                 "rest_days": "t_rest", "b2b": "t_b2b",
                                 "three_in_four": "t_3in4", "games_last7": "t_g7",
                                 "season": "t_season", "date": "t_date"})
    # team date snapshot can join on season/team/date
    m = df.merge(tf.drop(columns=["gid"]).drop_duplicates(["t_season", "team", "t_date"]),
                 left_on=[season_col, team_col, date_col],
                 right_on=["t_season", "team", "t_date"], how="left")
    return m


# ===========================================================================
# 1) NBA HISTORICAL PANEL
# ===========================================================================
def build_nba_hist():
    log("load fs_nba_base + causal team/age features")
    avail = pq.ParquetFile(NBA_BASE).schema.names
    want = ["gid", "pid", "date_et", "season", "market", "player", "team", "opp", "line", "nv_over",
            "po", "pu", "over", "actual", "min", "mean_stat", "med_stat", "sd_stat", "cv", "z_mean",
            "min_mean", "min_sd", "pct_min24", "p_min_lt24", "n_prior", "p_pf36",
            "rest_days", "b2b", "three_in_four", "games_last7", "travel_miles", "tz_shift",
            "altitude_visitor", "blowout_rate_prior", "starter_pf", "posg_pf", "arch_pf"]
    cols = [c for c in want if c in avail]
    df = pd.read_parquet(NBA_BASE, columns=cols)
    df["season_i"] = df["season"].map({"2023-24": 2023, "2024-25": 2024, "2025-26": 2025})
    df["date"] = df["date_et"].astype(str).str[:10]
    for c in ["nv_over", "po", "pu", "over", "min", "mean_stat", "med_stat", "sd_stat",
              "min_mean", "min_sd", "pct_min24", "p_min_lt24", "n_prior", "p_pf36",
              "rest_days", "b2b", "three_in_four", "games_last7", "travel_miles", "tz_shift",
              "altitude_visitor", "blowout_rate_prior"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df["over"].notna() & df["nv_over"].between(0.01, 0.99) & (df["min"].fillna(1) > 0)].copy()
    df["ask"] = df["po"]
    df["p_market"] = df["nv_over"]
    df["y"] = df["over"].astype(float)
    df["spread"] = df["ask"] - df["p_market"]
    n0 = len(df)
    df = df[(df["spread"] > 1e-9) & (df["spread"] <= 0.05) & (df["ask"] > 0) & (df["ask"] < 1)].copy()
    log(f"NBA hist rows={n0}->{len(df)} seasons={df.season_i.value_counts().sort_index().to_dict()}")
    # team features
    tg = pd.read_pickle(NBA_TG)
    tg = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    tg_feat = build_nba_team_history(tg)
    df = attach_nba_team_feats(df, tg_feat, season_col="season_i", team_col="team", date_col="date")
    # age from player_features dob
    pf = pd.read_pickle(NBA_PF)[["pid", "dob"]].drop_duplicates("pid").copy()
    pf["pid"] = pf["pid"].astype(str)
    pf["dob"] = pd.to_datetime(pf["dob"], errors="coerce", utc=True).dt.tz_localize(None)
    df["pid_s"] = df["pid"].astype(str)
    df = df.merge(pf, left_on="pid_s", right_on="pid", how="left", suffixes=("", "_pf"))
    age = (pd.to_datetime(df["date"]) - df["dob"]).dt.days / 365.25
    df["age"] = age.clip(18, 45).fillna(27.0)
    # composites (all strictly prior fields)
    min_floor = np.clip(df["min_mean"] - 0.5 * df["min_sd"], 0.5, None)
    role_cons = 1.0 / (1.0 + df["min_sd"].fillna(0) / df["min_mean"].clip(lower=1).fillna(1))
    foul_risk = np.clip((df["p_pf36"].fillna(3.0) - 3.0) / 3.0, 0, 2)
    blow_risk = np.clip(df["blowout_rate_prior"].fillna(0), 0, 1) + 0.15 * df["b2b"].fillna(0)
    df["osi"] = comp_osi(min_floor, role_cons, foul_risk, blow_risk)
    df["fdd"] = comp_fdd(0.4 * (df["min_mean"].fillna(20) / 30.0) * df["games_last7"].clip(0, 7).fillna(0) * (10.0 / 7.0),
                         np.log1p(df["travel_miles"].clip(lower=0).fillna(0)) / 8.0,
                         df["tz_shift"].abs().fillna(0) / 3.0,
                         df["b2b"].fillna(0), df["three_in_four"].fillna(0),
                         df["altitude_visitor"].fillna(0), df["age"])
    df["sttr"] = comp_sttr(df["mean_stat"], df["med_stat"], df["sd_stat"].fillna(0))
    contract = (1.0 - df["pct_min24"].fillna(0.5)) * np.clip(df["n_prior"].fillna(0) / 60.0, 0, 1)
    df["dim"] = comp_dim(df["t_swing"].fillna(0), df["t_draft"].fillna(0), contract)
    df["cr3"] = np.clip(df["blowout_rate_prior"].fillna(0), 0, 1) * (1.0 - df["pct_min24"].fillna(0.5))
    df = add_common_creative(df)
    df["sport"] = "NBA_PROPS"
    df["scope_main"] = 1
    df["scope_alt"] = 0
    df["market"] = df["market"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["gid_cluster"] = "NBA::" + df["gid"]
    keep = ["sport", "season_i", "gid", "gid_cluster", "date", "market", "line", "p_market", "ask", "y",
            "scope_main", "scope_alt", "osi", "fdd", "sttr", "dim", "cr1", "cr2", "cr3",
            "min_mean", "min_sd", "p_pf36", "blowout_rate_prior", "mean_stat", "med_stat", "sd_stat"]
    out = df[keep].copy()
    log(f"NBA hist final rows={len(out)} markets={out['market'].value_counts().to_dict()}")
    return out, tg_feat, pf


# ===========================================================================
# 2) NHL HISTORICAL PANEL
# ===========================================================================
def load_nhl_rosters():
    pid_name, pid_team, pid_dob = {}, {}, {}
    for f in glob.glob(os.path.join(ROOT, "data/raw/nhl_v2/rosters/*.json")):
        try:
            rr = json.load(open(f))
        except Exception:
            continue
        tm = norm_team(os.path.basename(f).split("_")[0])
        for grp in ("forwards", "defensemen", "goalies"):
            for pl in rr.get(grp, []) or []:
                pid = str(pl.get("id", "") or "")
                fn = ((pl.get("firstName") or {}).get("default") or "")
                ln = ((pl.get("lastName") or {}).get("default") or "")
                if pid and fn and ln:
                    pid_name.setdefault(pid, norm_name(fn + " " + ln))
                    pid_team.setdefault(pid, tm)
                    if pl.get("birthDate"):
                        pid_dob.setdefault(pid, pl.get("birthDate"))
    return pid_name, pid_team, pid_dob


def build_nhl_player_features():
    """Causal per player-game prior rolling features from fs_nhl_dataset."""
    con = duckdb.connect()
    d = con.execute("""
      SELECT season, gid, team, pid, name, date, cur_toi AS toi, cur_pp_toi AS pp_toi,
             pp_share, y_points AS points, y_goals AS goals, y_sog AS sog,
             rest, b2b, three_in_four, tz_shift, travel_km, home
      FROM read_parquet(?)
    """, [NHL_DATASET]).fetchdf()
    d["season"] = d["season"].astype(str)
    d["gid"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    d["team"] = d["team"].map(norm_team)
    d["date"] = d["date"].astype(str).str[:10]
    for c in ["toi", "pp_toi", "points", "goals", "sog", "rest", "b2b", "three_in_four", "tz_shift", "travel_km"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["played"] = (d["toi"].fillna(0) > 0).astype(int)
    played = d[d["played"] == 1].copy()
    played = played.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    played = add_prior_roll(played, ["pid"], ["toi", "pp_toi", "points", "sog"], w=10, minp=3,
                            funcs=("mean", "median", "std"))
    # prior low-toi rate: prior frac toi < 12 (10-game)
    hi = (played["toi"] < 12).astype(float)
    played["low_toi_m10"] = hi.groupby([played["pid"]]).transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    played["n_prior"] = played.groupby("pid").cumcount()
    return played


def build_nhl_team_history(played):
    """Team-game table from sum of player goals (NHL dataset contains skaters; sum GF/GA)."""
    tg = played.groupby(["season", "gid", "team"], as_index=False).agg(gf=("goals", "sum"))
    # opponent within same gid
    teams = tg.groupby("gid")["team"].apply(list).to_dict()
    tg["opp"] = tg.apply(lambda r: (teams.get(r["gid"], [r["team"], r["team"]])[1]
                                    if teams.get(r["gid"], [r["team"], r["team"]])[0] == r["team"]
                                    else teams.get(r["gid"], [r["team"], r["team"]])[0]), axis=1)
    ga = tg.set_index(["gid", "team"])["gf"].to_dict()
    tg["ga"] = [ga.get((g, o), np.nan) for g, o in zip(tg["gid"], tg["opp"])]
    dmin = played.groupby(["season", "gid", "team"])["date"].min().reset_index()
    tg = tg.merge(dmin, on=["season", "gid", "team"], how="left")
    tg["win"] = (tg["gf"] > tg["ga"]).astype(float)
    tg["margin"] = tg["gf"] - tg["ga"]
    tg["total_pts"] = tg["gf"] + tg["ga"]
    tg = tg.drop_duplicates(["season", "gid", "team"]).sort_values(["season", "team", "date", "gid"]).reset_index(drop=True)
    g = tg.groupby(["season", "team"], sort=False)
    tg["gp_prior"] = g.cumcount()
    tg["p_win"] = g["win"].transform(lambda s: s.shift(1).cumsum())
    tg["p_winpct"] = tg["p_win"] / tg["gp_prior"].replace(0, np.nan)
    tg["p_blowout_rate"] = g["margin"].transform(
        lambda s: (s.abs() >= 3).astype(float).shift(1).rolling(20, min_periods=1).mean())
    tg["p_total_pts"] = g["total_pts"].transform(lambda s: s.shift(1).rolling(20, min_periods=1).mean())
    tg["p_margin"] = g["margin"].transform(lambda s: s.shift(1).rolling(20, min_periods=1).mean())
    # rank league-wide prior date + swing/draft
    swing = np.zeros(len(tg)); draft = np.zeros(len(tg))
    for season in sorted(tg["season"].dropna().unique()):
        sub = tg[tg["season"] == season]
        for d in sorted(sub["date"].unique()):
            prior = sub[sub["date"] < d]
            if len(prior) == 0:
                continue
            rec = prior.groupby("team").agg(w=("win", "sum"), gp=("win", "count"))
            rec["winpct"] = rec["w"] / rec["gp"].clip(lower=1)
            teams = list(rec.index)
            idxs = np.where((sub["date"] == d).to_numpy())[0]
            for idx in idxs:
                t = sub.iloc[idx]["team"]
                if t not in rec.index:
                    continue
                rem = max(82.0 - float(rec.loc[t, "gp"]), 0.0)
                rank = 1 + sum(1 for u in teams if rec.loc[u, "winpct"] > rec.loc[t, "winpct"]) + \
                    0.5 * sum(1 for u in teams if rec.loc[u, "winpct"] == rec.loc[t, "winpct"])
                late = float(np.clip((50.0 - rem) / 50.0, 0, 1))
                swing[idx] = math.exp(-((rank - 16) / 4.0) ** 2) * late
                draft[idx] = float(np.clip((rank - 24) / 8.0, 0, 1)) * late
    tg["swing"] = swing
    tg["draft"] = draft
    return tg


def build_nhl_hist(played, tg_feat, pid_dob):
    log("build NHL historical contract panel (real-vig book_contract)")
    con = duckdb.connect()
    c = con.execute("""
      SELECT gid, pid, date, market, line, market_p, over_decimal, under_decimal, y,
             rest, b2b, three_in_four, tz_shift, travel_km, home
      FROM read_parquet(?) WHERE market IN ('player_points','player_shots_on_goal')
    """, [NHL_CONTRACTS]).fetchdf()
    c["gid"] = c["gid"].astype(str)
    c["pid"] = c["pid"].astype(str)
    c["date"] = c["date"].astype(str).str[:10]
    for col in ["line", "market_p", "over_decimal", "under_decimal", "y", "rest", "b2b",
                "three_in_four", "tz_shift", "travel_km"]:
        c[col] = pd.to_numeric(c[col], errors="coerce")
    c["ask"] = 1.0 / c["over_decimal"]
    c["ask_no"] = 1.0 / c["under_decimal"]
    c["p_market"] = c["market_p"]
    c["spread"] = c["ask"] - c["p_market"]
    c["spread_no"] = c["ask_no"] - (1.0 - c["p_market"])
    n0 = len(c)
    c = c[(c["market_p"].between(0.01, 0.99)) & (c["y"].isin([0, 1])) &
          (c["spread"] > 1e-9) & (c["spread"] <= 0.05) &
          (c["spread_no"] > 1e-9) & (c["spread_no"] <= 0.05)].copy()
    log(f"NHL contracts rows={n0}->{len(c)} seasons={c['date'].str[:4].value_counts().sort_index().to_dict()}")
    # attach prior player features (same game row in played)
    fcols = ["toi_m10", "toi_sd10", "pp_toi_m10", "points_m10", "points_med10", "points_sd10",
             "sog_m10", "sog_med10", "sog_sd10", "low_toi_m10", "n_prior"]
    pf = played[["gid", "pid", "team"] + fcols].drop_duplicates(["gid", "pid"]).copy()
    m = c.merge(pf, on=["gid", "pid"], how="left")
    # exclude DNP: same-game toi missing or <=0
    toi_cur = played[["gid", "pid", "toi"]].drop_duplicates(["gid", "pid"]).rename(columns={"toi": "cur_toi"})
    m = m.merge(toi_cur, on=["gid", "pid"], how="left")
    m = m[m["cur_toi"].fillna(0) > 0].copy()
    # age from rosters birthDate
    dob_map = pd.to_datetime(pd.Series(pid_dob), errors="coerce")
    m["dob"] = pd.to_datetime(m["pid"].map(pid_dob), errors="coerce")
    age = (pd.to_datetime(m["date"]) - m["dob"]).dt.days / 365.25
    m["age"] = age.clip(18, 42).fillna(27.0)
    # team features
    tf = tg_feat[["season", "gid", "team", "gp_prior", "p_winpct", "p_blowout_rate",
                  "swing", "draft"]].rename(columns={
        "gp_prior": "t_gp", "p_winpct": "t_winpct", "p_blowout_rate": "t_blowout_rate",
        "swing": "t_swing", "draft": "t_draft"})
    m = m.merge(tf.drop(columns=["season"]), on=["gid", "team"], how="left")
    # composites
    toi_floor = np.clip(m["toi_m10"] - 0.5 * m["toi_sd10"], 1.0, None)
    role_cons = 1.0 / (1.0 + m["toi_sd10"].fillna(0) / m["toi_m10"].clip(lower=1).fillna(1))
    low_toi = m["low_toi_m10"].fillna(0.2)
    blow_risk = np.clip(m["t_blowout_rate"].fillna(0), 0, 1) + 0.15 * m["b2b"].fillna(0)
    m["osi"] = comp_osi(toi_floor, role_cons, low_toi, blow_risk)
    m["fdd"] = comp_fdd(0.4 * (m["toi_m10"].fillna(15) / 20.0) * (1.0 / (1.0 + m["rest"].fillna(2).clip(0, 10))),
                        np.log1p(m["travel_km"].clip(lower=0).fillna(0)) / 8.0,
                        m["tz_shift"].abs().fillna(0) / 3.0,
                        m["b2b"].fillna(0), m["three_in_four"].fillna(0),
                        0.0, m["age"])
    pts = m["market"] == "player_points"
    mean_s = np.where(pts, m["points_m10"], m["sog_m10"])
    med_s = np.where(pts, m["points_med10"], m["sog_med10"])
    sd_s = np.where(pts, m["points_sd10"], m["sog_sd10"])
    m["sttr"] = comp_sttr(mean_s, med_s, sd_s)
    contract = (1.0 - m["role_cons"] if "role_cons" in m.columns else (1.0 - role_cons)) * np.clip(m["t_gp"].fillna(0) / 60.0, 0, 1)
    m["dim"] = comp_dim(m["t_swing"].fillna(0), m["t_draft"].fillna(0), contract)
    m["cr3"] = low_toi * m["b2b"].fillna(0)
    m = add_common_creative(m)
    # main line per (gid,pid,market): market_p closest to 0.5
    m["dist50"] = (m["market_p"] - 0.5).abs()
    main_line = m.sort_values(["dist50", "line"]).groupby(["gid", "pid", "market"])["line"].first().rename("main_line").reset_index()
    m = m.merge(main_line, on=["gid", "pid", "market"], how="left")
    m["scope_main"] = (np.abs(m["line"] - m["main_line"]) <= 0.01).astype(int)
    m["scope_alt"] = 1 - m["scope_main"]
    m["season_i"] = m["date"].str[:4].astype(int) + (m["date"].str[5:7].astype(int) >= 7).astype(int) - 1
    m = m[m["season_i"].isin([2023, 2024, 2025])].copy()
    m["sport"] = "NHL_PROPS"
    m["gid"] = m["gid"].astype(str)
    m["gid_cluster"] = "NHL::" + m["gid"]
    m["market"] = m["market"].map({"player_points": "points", "player_shots_on_goal": "sog"})
    keep = ["sport", "season_i", "gid", "gid_cluster", "date", "market", "line", "p_market", "ask", "y",
            "scope_main", "scope_alt", "osi", "fdd", "sttr", "dim", "cr1", "cr2", "cr3"]
    out = m[keep].copy()
    log(f"NHL hist final rows={len(out)} seasons={out.season_i.value_counts().sort_index().to_dict()} "
        f"markets={out['market'].value_counts().to_dict()}")
    return out


# ===========================================================================
# 3) NFL PLAYER PROPS HISTORICAL PANEL
# ===========================================================================
def build_nfl_player_features():
    con = duckdb.connect()
    d = con.execute("""
      SELECT gid, pid, player_name, team, opponent AS opp, date, season, week, home_flag,
             COALESCE(targets,0) AS targets, COALESCE(carries,0) AS carries,
             COALESCE(receptions,0) AS rec, COALESCE(receiving_yards,0) AS rec_yds,
             COALESCE(rushing_yards,0) AS rush_yds, COALESCE(snap_pct,0) AS snap_pct,
             COALESCE(offense_snaps,0) AS offense_snaps, COALESCE(target_share,0) AS target_share,
             COALESCE(wopr,0) AS wopr, team_spread, total_line, abs_spread, team_rest
      FROM read_parquet(?) WHERE season IN (2020,2021,2022,2023,2024,2025,2026)
    """, [NFL_DATASET]).fetchdf()
    d["gid"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    d["team"] = d["team"].map(norm_team)
    d["opp"] = d["opp"].map(norm_team)
    d["date"] = pd.to_datetime(d["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    for c in ["targets", "carries", "rec", "rec_yds", "rush_yds", "snap_pct", "offense_snaps",
              "target_share", "wopr", "team_spread", "total_line", "abs_spread", "team_rest"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[d["date"].notna()].copy()
    d["played"] = ((d["offense_snaps"].fillna(0) > 0) | (d["snap_pct"].fillna(0) > 0)).astype(int)
    played = d[d["played"] == 1].copy()
    played = played.drop_duplicates(["gid", "pid"]).sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    played = add_prior_roll(played, ["pid"], ["snap_pct", "rec", "rec_yds", "rush_yds", "offense_snaps"],
                            w=8, minp=3, funcs=("mean", "median", "std"))
    low = (played["snap_pct"] < 0.5 * played["snap_pct"].shift(1).fillna(0.5)).astype(float)
    # low snap rate relative to prior mean (causal)
    played["low_snap_m8"] = (played["snap_pct"] < 0.6 * played["snap_pct_m8"]).astype(float)
    played["low_snap_m8"] = played.groupby("pid")["low_snap_m8"].transform(
        lambda s: s.shift(1).rolling(8, min_periods=3).mean())
    played["n_prior"] = played.groupby("pid").cumcount()
    played["season_first"] = ~played.duplicated(["pid", "season"])
    played["seasons_prior"] = played.groupby("pid")["season_first"].cumsum() - played["season_first"].astype(int)
    # team schedule games in prior 10 days
    sched = played[["season", "team", "date"]].drop_duplicates().sort_values(["season", "team", "date"]).reset_index(drop=True)
    sched["g10"] = add_games_last_days(sched, ["season", "team"], "date", days=10)
    played = played.merge(sched, on=["season", "team", "date"], how="left")
    return played


def build_nfl_team_history(games, snaps_by_team):
    g = games[games["season"].isin([2023, 2024, 2025, 2026]) & (games["game_type"] == "REG")].copy()
    g["gameday"] = pd.to_datetime(g["gameday"], errors="coerce").dt.strftime("%Y-%m-%d")
    for c in ["home_score", "away_score", "home_rest", "away_rest", "spread_line", "total_line",
              "temp", "wind", "home_moneyline", "away_moneyline", "home_spread_odds",
              "away_spread_odds", "over_odds", "under_odds"]:
        if c in g.columns:
            g[c] = pd.to_numeric(g[c], errors="coerce")
    rows = []
    for _, r in g.iterrows():
        rows.append({"season": int(r["season"]), "gid": str(r["game_id"]), "date": r["gameday"],
                     "week": r.get("week"), "team": norm_team(r["home_team"]), "opp": norm_team(r["away_team"]),
                     "home": 1, "pts": r["home_score"], "opp_pts": r["away_score"],
                     "rest": r.get("home_rest"), "spread_line": r.get("spread_line"),
                     "total_line": r.get("total_line"), "wind": r.get("wind"), "dome": r.get("roof") == "dome"})
        rows.append({"season": int(r["season"]), "gid": str(r["game_id"]), "date": r["gameday"],
                     "week": r.get("week"), "team": norm_team(r["away_team"]), "opp": norm_team(r["home_team"]),
                     "home": 0, "pts": r["away_score"], "opp_pts": r["home_score"],
                     "rest": r.get("away_rest"), "spread_line": r.get("spread_line"),
                     "total_line": r.get("total_line"), "wind": r.get("wind"), "dome": r.get("roof") == "dome"})
    tg = pd.DataFrame(rows)
    tg = tg.merge(snaps_by_team, on=["gid", "team"], how="left")
    tg["win"] = (tg["pts"] > tg["opp_pts"]).astype(float)
    tg.loc[tg["pts"].isna() | tg["opp_pts"].isna(), "win"] = np.nan
    tg["margin"] = tg["pts"] - tg["opp_pts"]
    tg["total_pts"] = tg["pts"] + tg["opp_pts"]
    tg["blowout"] = (tg["margin"].abs() >= 14).astype(float)
    tg = tg.sort_values(["season", "team", "date", "gid"]).reset_index(drop=True)
    gb = tg.groupby(["season", "team"], sort=False)
    tg["gp_prior"] = gb.cumcount()
    tg["p_win"] = gb["win"].transform(lambda s: s.shift(1).cumsum())
    tg["p_winpct"] = tg["p_win"] / tg["gp_prior"].replace(0, np.nan)
    tg["p_blowout_rate"] = gb["blowout"].transform(lambda s: s.shift(1).rolling(20, min_periods=1).mean())
    tg["p_total_pts"] = gb["total_pts"].transform(lambda s: s.shift(1).rolling(20, min_periods=1).mean())
    tg["p_margin"] = gb["margin"].transform(lambda s: s.shift(1).rolling(20, min_periods=1).mean())
    tg["p_total_med"] = gb["total_pts"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).median())
    tg["p_total_sd"] = gb["total_pts"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).std())
    tg["p_margin_med"] = gb["margin"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).median())
    tg["p_margin_sd"] = gb["margin"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).std())
    for col in ["top5_share", "tot_snaps"]:
        if col in tg.columns:
            tg["p_" + col] = gb[col].transform(lambda s: s.shift(1).rolling(8, min_periods=3).mean())
            tg["p_" + col + "_sd"] = gb[col].transform(lambda s: s.shift(1).rolling(8, min_periods=3).std())
    tg["games_last10"] = add_games_last_days(tg, ["season", "team"], "date", days=10)
    # standings swing/draft by conference prior date
    swing = np.zeros(len(tg)); draft = np.zeros(len(tg))
    for season in sorted(tg["season"].dropna().unique()):
        sub = tg[tg["season"] == season]
        for d in sorted(sub["date"].dropna().unique()):
            prior = sub[(sub["date"] < d) & sub["win"].notna()]
            if len(prior) == 0:
                continue
            rec = prior.groupby("team").agg(w=("win", "sum"), gp=("win", "count"))
            idxs = np.where((sub["date"] == d).to_numpy())[0]
            for idx in idxs:
                t = sub.iloc[idx]["team"]
                conf = NFL_CONF.get(t)
                grp = [u for u in rec.index if NFL_CONF.get(u) == conf] if conf else list(rec.index)
                rem = max(18.0 - float(rec.loc[t, "gp"]), 0.0) if t in rec.index else 17.0
                if len(grp) == 0:
                    grp = list(rec.index)
                rank = 1 + sum(1 for u in grp if rec.loc[u, "w"] > rec.loc[t, "w"]) + \
                    0.5 * sum(1 for u in grp if rec.loc[u, "w"] == rec.loc[t, "w"]) if t in rec.index else 8.0
                late = float(np.clip((10.0 - rem) / 10.0, 0, 1))
                swing[idx] = math.exp(-((rank - 7) / 2.5) ** 2) * late
                draft[idx] = float(np.clip((rank - 9) / 4.0, 0, 1)) * late
    tg["swing"] = swing
    tg["draft"] = draft
    return tg


def nfl_snap_concentration():
    con = duckdb.connect()
    d = con.execute("""
      SELECT gid, team, pid, COALESCE(offense_snaps,0) AS snaps
      FROM read_parquet(?) WHERE season IN (2023,2024,2025,2026) AND COALESCE(offense_snaps,0) > 0
    """, [NFL_DATASET]).fetchdf()
    d["gid"] = d["gid"].astype(str)
    d["team"] = d["team"].map(norm_team)
    rows = []
    for (gid, team), sub in d.groupby(["gid", "team"], sort=False):
        s = np.sort(sub["snaps"].to_numpy(float))[::-1]
        tot = float(s.sum())
        rows.append({"gid": gid, "team": team, "tot_snaps": tot,
                     "top5_share": float(s[:5].sum() / tot) if tot > 0 else np.nan})
    return pd.DataFrame(rows)


def build_nfl_props_hist(played, tg_feat):
    log("build NFL historical player-prop panel (real-vig book_contract)")
    con = duckdb.connect()
    c = con.execute("""
      SELECT gid, pid, date, market, line, market_p, over_decimal, under_decimal, y,
             team_rest, abs_spread, wind_mph, dome, team_spread, team_implied_total
      FROM read_parquet(?) WHERE market IN ('player_receptions','player_reception_yds','player_rush_yds')
    """, [NFL_CONTRACTS]).fetchdf()
    c["gid"] = c["gid"].astype(str)
    c["pid"] = c["pid"].astype(str)
    c["date"] = pd.to_datetime(c["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    for col in ["line", "market_p", "over_decimal", "under_decimal", "y", "team_rest", "abs_spread",
                "wind_mph", "dome", "team_spread", "team_implied_total"]:
        c[col] = pd.to_numeric(c[col], errors="coerce")
    c["ask"] = 1.0 / c["over_decimal"]
    c["ask_no"] = 1.0 / c["under_decimal"]
    c["p_market"] = c["market_p"]
    c["spread"] = c["ask"] - c["p_market"]
    c["spread_no"] = c["ask_no"] - (1.0 - c["p_market"])
    n0 = len(c)
    c = c[(c["market_p"].between(0.01, 0.99)) & (c["y"].isin([0, 1])) &
          (c["spread"] > 1e-9) & (c["spread"] <= 0.05) &
          (c["spread_no"] > 1e-9) & (c["spread_no"] <= 0.05)].copy()
    fcols = ["snap_pct_m8", "snap_pct_sd8", "snap_pct_med8", "rec_m8", "rec_med8", "rec_sd8",
             "rec_yds_m8", "rec_yds_med8", "rec_yds_sd8", "rush_yds_m8", "rush_yds_med8",
             "rush_yds_sd8", "offense_snaps_m8", "low_snap_m8", "n_prior", "seasons_prior",
             "g10", "team"]
    pf = played[["gid", "pid"] + fcols].drop_duplicates(["gid", "pid"]).rename(columns={"g10": "games_last10"})
    m = c.merge(pf, on=["gid", "pid"], how="left")
    cur = played[["gid", "pid", "offense_snaps", "snap_pct"]].drop_duplicates(["gid", "pid"]).rename(
        columns={"offense_snaps": "cur_snaps", "snap_pct": "cur_snap"})
    m = m.merge(cur, on=["gid", "pid"], how="left")
    m = m[m["cur_snaps"].fillna(0) > 0].copy()
    # team features merge on season+team+date (standings) and gid+team for snaps not needed (player-level)
    tf = tg_feat[["season", "gid", "team", "gp_prior", "p_winpct", "p_blowout_rate",
                  "swing", "draft"]].rename(columns={
        "gp_prior": "t_gp", "p_winpct": "t_winpct", "p_blowout_rate": "t_blowout_rate",
        "swing": "t_swing", "draft": "t_draft"})
    m = m.merge(tf, on=["gid", "team"], how="left")
    m["season_i"] = m["gid"].str[:4].astype(float).astype("Int64")
    m["age_years"] = np.clip(23.5 + 1.0 * m["seasons_prior"].fillna(0) + 0.02 * m["n_prior"].fillna(0), 21, 38)
    snap_floor = np.clip(m["snap_pct_m8"] * 100.0 - 0.5 * m["snap_pct_sd8"].fillna(0) * 100.0, 1.0, None)
    role_cons = 1.0 / (1.0 + m["snap_pct_sd8"].fillna(0) / m["snap_pct_m8"].clip(lower=0.01).fillna(0.5))
    low_snap = m["low_snap_m8"].fillna(0.2)
    blow_risk = np.clip(m["t_blowout_rate"].fillna(0), 0, 1) + 0.25 * np.clip(m["abs_spread"].fillna(7) / 14.0, 0, 1.5)
    m["osi"] = comp_osi(snap_floor, role_cons, low_snap * 0.5, blow_risk)
    m["fdd"] = comp_fdd(0.4 * (m["games_last10"].fillna(1) / 2.0) + 0.4 * (m["snap_pct_m8"].fillna(0.5)),
                        np.log1p(np.clip(14 - m["team_rest"].fillna(7), 0, 14) * 100.0) / 8.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        m["age_years"]) + 0.15 * (np.clip(14 - m["team_rest"].fillna(7), 0, 14) / 14.0) * (m["age_years"] / 27.0)
    stat_key = m["market"].map({
        "player_receptions": ("rec_m8", "rec_med8", "rec_sd8"),
        "player_reception_yds": ("rec_yds_m8", "rec_yds_med8", "rec_yds_sd8"),
        "player_rush_yds": ("rush_yds_m8", "rush_yds_med8", "rush_yds_sd8")})
    mm = np.array([k[0] for k in stat_key], dtype=object)
    md = np.array([k[1] for k in stat_key], dtype=object)
    ms = np.array([k[2] for k in stat_key], dtype=object)
    mean_s = np.array([m.iloc[i][mm[i]] if mm[i] in m.columns else np.nan for i in range(len(m))], float)
    med_s = np.array([m.iloc[i][md[i]] if md[i] in m.columns else np.nan for i in range(len(m))], float)
    sd_s = np.array([m.iloc[i][ms[i]] if ms[i] in m.columns else np.nan for i in range(len(m))], float)
    m["sttr"] = comp_sttr(mean_s, med_s, sd_s)
    contract = (1.0 - role_cons) * np.clip(m["t_gp"].fillna(0) / 17.0, 0, 1)
    m["dim"] = comp_dim(m["t_swing"].fillna(0), m["t_draft"].fillna(0), contract)
    m["cr3"] = low_snap * np.clip((14 - m["team_rest"].fillna(7)) / 14.0, 0, 1)
    m = add_common_creative(m)
    m["dist50"] = (m["market_p"] - 0.5).abs()
    main_line = m.sort_values(["dist50", "line"]).groupby(["gid", "pid", "market"])["line"].first().rename("main_line").reset_index()
    m = m.merge(main_line, on=["gid", "pid", "market"], how="left")
    m["scope_main"] = (np.abs(m["line"] - m["main_line"]) <= 0.01).astype(int)
    m["scope_alt"] = 1 - m["scope_main"]
    m["season_i"] = m["season_i"].astype(int)
    m = m[m["season_i"].isin([2023, 2024, 2025])].copy()
    m["sport"] = "NFL_PROPS"
    m["gid"] = m["gid"].astype(str)
    m["gid_cluster"] = "NFL::" + m["gid"]
    m["market"] = m["market"].map({"player_receptions": "rec", "player_reception_yds": "rec_yds",
                                   "player_rush_yds": "rush_yds"})
    keep = ["sport", "season_i", "gid", "gid_cluster", "date", "market", "line", "p_market", "ask", "y",
            "scope_main", "scope_alt", "osi", "fdd", "sttr", "dim", "cr1", "cr2", "cr3"]
    out = m[keep].copy()
    log(f"NFL props hist rows={len(out)} seasons={out.season_i.value_counts().sort_index().to_dict()} "
        f"markets={out['market'].value_counts().to_dict()}")
    return out


# ===========================================================================
# 4) NFL TEAM HISTORICAL PANEL
# ===========================================================================
def _nfl_team_game_feats(tg, snaps):
    """Attach prior rolling team composites to each team-game row (causal, within season)."""
    tg = tg.copy()
    for col in ["p_top5_share", "p_tot_snaps"]:
        if col not in tg.columns:
            tg[col] = np.nan
    # OSI: snap concentration floor & consistency (prior 8), risk blowout + rest
    top5 = tg["p_top5_share"].fillna(tg["p_top5_share"].median() if tg["p_top5_share"].notna().any() else 0.62)
    top5_sd = tg["p_top5_share_sd"].fillna(0.05)
    floor = np.clip(top5 - 0.5 * top5_sd, 0.2, None)
    role_cons = 1.0 / (1.0 + top5_sd / top5.clip(lower=0.2))
    foul = 0.0
    blow = np.clip(tg["p_blowout_rate"].fillna(0), 0, 1) + 0.15 * (tg["rest"].fillna(7) <= 4).astype(float)
    tg["osi_team"] = comp_osi(floor, role_cons, foul, blow)
    # FDD: 10d games load, rest deficit, wind, age proxy (season experience)
    age_proxy = 23.0 + 4.0 * np.clip(tg["gp_prior"].fillna(0) / 17.0, 0, 1)
    load = 0.4 * (tg["games_last10"].fillna(1) / 2.0) + 0.2 * (tg["p_tot_snaps"].fillna(60) / 70.0)
    rest_def = np.clip((14.0 - tg["rest"].fillna(7)) / 14.0, 0, 1)
    wind_feat = (pd.to_numeric(tg["wind"], errors="coerce").fillna(0) >= 15).astype(float) * 0.2
    tg["fdd_team"] = comp_fdd(load, np.log1p(rest_def * 100.0) / 8.0, 0.0, 0.0, 0.0, wind_feat, age_proxy)
    # STTR: prior total points / margin skew
    tg["sttr_tot_team"] = comp_sttr(tg["p_total_pts"], tg["p_total_med"], tg["p_total_sd"].fillna(10.0))
    tg["sttr_margin_team"] = comp_sttr(tg["p_margin"], tg["p_margin_med"], tg["p_margin_sd"].fillna(10.0))
    contract = (1.0 - role_cons) * np.clip(tg["gp_prior"].fillna(0) / 17.0, 0, 1)
    tg["dim_team"] = comp_dim(tg["swing"].fillna(0), tg["draft"].fillna(0), contract)
    tg["cr1_team"] = tg["osi_team"] / (1.0 + np.clip(tg["fdd_team"], 0, None))
    tg["cr2_team"] = tg["sttr_tot_team"] * tg["dim_team"]
    tg["cr3_team"] = np.clip(tg["p_blowout_rate"].fillna(0), 0, 1) * (1.0 - role_cons)
    # sttr per market: total uses sttr_tot_team, spread uses sttr_margin_team
    return tg


def build_nfl_team_hist(games, snaps, tg_feat):
    log("build NFL team-market historical panel (real-vig nfl_games closing)")
    g = games[games["season"].isin([2023, 2024, 2025]) & (games["game_type"] == "REG")].copy()
    g["date"] = pd.to_datetime(g["gameday"], errors="coerce").dt.strftime("%Y-%m-%d")
    for c in ["home_score", "away_score", "spread_line", "total_line", "home_spread_odds",
              "away_spread_odds", "over_odds", "under_odds"]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g["margin"] = g["home_score"] - g["away_score"]
    g["total_pts"] = g["home_score"] + g["away_score"]
    g["ph"] = am2p(g["home_spread_odds"])
    g["pa"] = am2p(g["away_spread_odds"])
    g["po"] = am2p(g["over_odds"])
    g["pu"] = am2p(g["under_odds"])
    g["p_home"] = np.where((g["ph"] + g["pa"]) > 0, g["ph"] / (g["ph"] + g["pa"]), np.nan)
    g["p_over"] = np.where((g["po"] + g["pu"]) > 0, g["po"] / (g["po"] + g["pu"]), np.nan)
    g["home_cover"] = (g["margin"] > g["spread_line"]).astype(float)
    g["over"] = (g["total_pts"] > g["total_line"]).astype(float)
    g = g[g["p_home"].between(0.01, 0.99) & g["p_over"].between(0.01, 0.99)].copy()
    # team features for home/away
    tf_h = tg_feat[tg_feat["home"] == 1][["gid", "team", "osi_team", "fdd_team", "sttr_tot_team",
                                          "sttr_margin_team", "dim_team", "cr1_team", "cr2_team",
                                          "cr3_team", "gp_prior", "p_winpct", "p_blowout_rate"]].copy()
    tf_h = tf_h.rename(columns={c: "h_" + c for c in tf_h.columns if c not in ("gid",)})
    tf_a = tg_feat[tg_feat["home"] == 0][["gid", "osi_team", "fdd_team", "sttr_tot_team",
                                          "sttr_margin_team", "dim_team", "cr1_team", "cr2_team",
                                          "cr3_team", "gp_prior", "p_winpct", "p_blowout_rate"]].copy()
    tf_a = tf_a.rename(columns={c: "a_" + c for c in tf_a.columns if c not in ("gid",)})
    g["gid"] = g["game_id"].astype(str)
    g = g.merge(tf_h, on="gid", how="left").merge(tf_a, on="gid", how="left")
    rows = []
    # spread event: reference team = home team; y=home_cover; features diff
    sp = g.copy()
    sp["market"] = "spread"
    sp["p_market"] = sp["p_home"]
    sp["ask"] = sp["ph"]
    sp["y"] = sp["home_cover"]
    for base, hc, ac in [("osi_team", "h_osi_team", "a_osi_team"), ("fdd_team", "h_fdd_team", "a_fdd_team"),
                         ("sttr_margin_team", "h_sttr_margin_team", "a_sttr_margin_team"),
                         ("dim_team", "h_dim_team", "a_dim_team"), ("cr1_team", "h_cr1_team", "a_cr1_team"),
                         ("cr2_team", "h_cr2_team", "a_cr2_team"), ("cr3_team", "h_cr3_team", "a_cr3_team")]:
        sp[base] = sp[hc] - sp[ac]
    rows.append(sp[["gid", "date", "season", "market", "p_market", "ask", "y", "osi_team", "fdd_team",
                    "sttr_margin_team", "dim_team", "cr1_team", "cr2_team", "cr3_team"]].rename(columns={
        "osi_team": "osi", "fdd_team": "fdd", "sttr_margin_team": "sttr", "cr1_team": "cr1",
        "cr2_team": "cr2", "cr3_team": "cr3", "dim_team": "dim"}))
    # total event: avg
    tot = g.copy()
    tot["market"] = "total"
    tot["p_market"] = tot["p_over"]
    tot["ask"] = tot["po"]
    tot["y"] = tot["over"]
    for base, hc, ac in [("osi_team", "h_osi_team", "a_osi_team"), ("fdd_team", "h_fdd_team", "a_fdd_team"),
                         ("sttr_tot_team", "h_sttr_tot_team", "a_sttr_tot_team"),
                         ("dim_team", "h_dim_team", "a_dim_team"), ("cr1_team", "h_cr1_team", "a_cr1_team"),
                         ("cr2_team", "h_cr2_team", "a_cr2_team"), ("cr3_team", "h_cr3_team", "a_cr3_team")]:
        tot[base] = 0.5 * (tot[hc] + tot[ac])
    rows.append(tot[["gid", "date", "season", "market", "p_market", "ask", "y", "osi_team", "fdd_team",
                     "sttr_tot_team", "dim_team", "cr1_team", "cr2_team", "cr3_team"]].rename(columns={
        "osi_team": "osi", "fdd_team": "fdd", "sttr_tot_team": "sttr", "cr1_team": "cr1",
        "cr2_team": "cr2", "cr3_team": "cr3", "dim_team": "dim"}))
    out = pd.concat(rows, ignore_index=True)
    out["season_i"] = out["season"].astype(int)
    out["spread"] = out["ask"] - out["p_market"]
    n0 = len(out)
    out = out[(out["spread"] > 1e-9) & (out["spread"] <= 0.05) & out["p_market"].between(0.01, 0.99) &
              out["y"].notna()].copy()
    out["scope_main"] = 1
    out["scope_alt"] = 0
    out["sport"] = "NFL_TEAM"
    out["gid"] = out["gid"].astype(str)
    out["gid_cluster"] = "NFL::" + out["gid"]
    keep = ["sport", "season_i", "gid", "gid_cluster", "date", "market", "p_market", "ask", "y",
            "scope_main", "scope_alt", "osi", "fdd", "sttr", "dim", "cr1", "cr2", "cr3"]
    out = out[keep].copy()
    log(f"NFL team hist rows={n0}->{len(out)} seasons={out.season_i.value_counts().sort_index().to_dict()} "
        f"markets={out['market'].value_counts().to_dict()}")
    return out


# ===========================================================================
# 5) NCAAB TEAM HISTORICAL PANEL
# ===========================================================================
def ncaab_team_games(years):
    tb_parts = []
    cols = ["game_id", "season", "game_date", "game_date_time", "team_id", "team_abbreviation",
            "opponent_team_id", "opponent_team_abbreviation", "team_home_away", "team_score", "opponent_team_score",
            "field_goals_attempted", "free_throws_attempted", "offensive_rebounds", "turnovers",
            "fouls", "three_point_field_goals_made", "three_point_field_goals_attempted"]
    for y in years:
        p = os.path.join(CBB, f"team_box_{y}.parquet")
        if not os.path.exists(p):
            continue
        av = pq.ParquetFile(p).schema.names
        d = pd.read_parquet(p, columns=[c for c in cols if c in av])
        d["season"] = y
        tb_parts.append(d)
    tb = pd.concat(tb_parts, ignore_index=True)
    tb["game_id"] = pd.to_numeric(tb["game_id"], errors="coerce")
    tb = tb[tb["game_id"].notna()].copy()
    tb["game_id"] = tb["game_id"].astype(int)
    tb["et_date"] = _et_date_from_utc(tb.get("game_date_time"))
    tb["et_date"] = tb["et_date"].fillna(tb["game_date"].astype(str).str[:10])
    tb["date"] = tb["et_date"]
    for c in ["team_score", "opponent_team_score", "field_goals_attempted", "free_throws_attempted",
              "offensive_rebounds", "turnovers", "fouls", "three_point_field_goals_made",
              "three_point_field_goals_attempted", "team_id", "opponent_team_id"]:
        tb[c] = pd.to_numeric(tb[c], errors="coerce")
    tb["is_home"] = tb["team_home_away"].astype(str).str.lower().eq("home")
    tb["poss"] = (tb["field_goals_attempted"].fillna(0) + 0.44 * tb["free_throws_attempted"].fillna(0)
                  - tb["offensive_rebounds"].fillna(0) + tb["turnovers"].fillna(0))
    tb = tb[(tb["poss"] > 25) & (tb["poss"] < 160)].copy()
    tb["pts"] = tb["team_score"].fillna(0)
    tb["opp_pts"] = tb["opponent_team_score"].fillna(0)
    tb["win"] = (tb["pts"] > tb["opp_pts"]).astype(float)
    tb["margin"] = tb["pts"] - tb["opp_pts"]
    tb["total_pts"] = tb["pts"] + tb["opp_pts"]
    tb["blowout"] = (tb["margin"].abs() >= 15).astype(float)
    tb["foul_rate"] = tb["fouls"].fillna(0) / tb["poss"].clip(lower=1)
    # starter share from player_box
    pb_parts = []
    for y in years:
        p = os.path.join(CBB, f"player_box_{y}.parquet")
        if not os.path.exists(p):
            continue
        av = pq.ParquetFile(p).schema.names
        d = pd.read_parquet(p, columns=[c for c in ["game_id", "team_id", "minutes", "starter"] if c in av])
        d["season"] = y
        pb_parts.append(d)
    if pb_parts:
        pb = pd.concat(pb_parts, ignore_index=True)
        pb["game_id"] = pd.to_numeric(pb["game_id"], errors="coerce")
        pb = pb[pb["game_id"].notna()].copy()
        pb["game_id"] = pb["game_id"].astype(int)
        pb["minutes"] = pd.to_numeric(pb["minutes"], errors="coerce").fillna(0.0)
        pb["starter"] = pb["starter"].fillna(False).astype(bool)
        # minutes: parse "MM:SS" if needed
        if pb["minutes"].max() <= 1.5 or pb["minutes"].median() < 1:
            def _pm(s):
                try:
                    s = str(s)
                    if ":" in s:
                        a, b = s.split(":")[:2]
                        return float(a) + float(b) / 60.0
                    return float(s)
                except Exception:
                    return 0.0
            pb["minutes"] = pb["minutes"].map(_pm)
        bs = pb.groupby(["game_id", "team_id"]).agg(
            starter_min=("minutes", lambda s: float(s[pb.loc[s.index, "starter"]].sum())),
            tot_min=("minutes", "sum")).reset_index()
        bs["starter_share"] = bs["starter_min"] / bs["tot_min"].replace(0, np.nan)
        tb = tb.merge(bs[["game_id", "team_id", "starter_min", "tot_min", "starter_share"]],
                      on=["game_id", "team_id"], how="left")
    else:
        tb["starter_share"] = np.nan
        tb["starter_min"] = np.nan
        tb["tot_min"] = np.nan
    # team age from rosters
    age_parts = []
    for y in years:
        p = os.path.join(CBB, f"rosters_{y}.parquet")
        if not os.path.exists(p):
            continue
        av = pq.ParquetFile(p).schema.names
        cols_a = [c for c in ["season", "team_abbreviation", "age", "date_of_birth"] if c in av]
        d = pd.read_parquet(p, columns=cols_a)
        d = d.rename(columns={"team_abbreviation": "team_abbreviation"})
        d["age_n"] = pd.to_numeric(d.get("age"), errors="coerce")
        if "date_of_birth" in d.columns:
            dob = pd.to_datetime(d["date_of_birth"], errors="coerce", utc=True).dt.tz_localize(None)
            age2 = (pd.Timestamp("2026-01-01") - dob).dt.days / 365.25
            d["age_n"] = d["age_n"].fillna(age2)
        d["season"] = y
        ag = d.groupby(["season", "team_abbreviation"])["age_n"].mean().reset_index().rename(
            columns={"age_n": "team_age"})
        age_parts.append(ag)
    if age_parts:
        ages = pd.concat(age_parts, ignore_index=True)
        tb = tb.merge(ages, on=["season", "team_abbreviation"], how="left")
    else:
        tb["team_age"] = np.nan
    tb["team_age"] = tb["team_age"].fillna(20.5)
    tb = tb.sort_values(["season", "team_id", "date", "game_id"]).reset_index(drop=True)
    g = tb.groupby(["season", "team_id"], sort=False)
    tb["gp_prior"] = g.cumcount()
    tb["p_win"] = g["win"].transform(lambda s: s.shift(1).cumsum())
    tb["p_winpct"] = tb["p_win"] / tb["gp_prior"].replace(0, np.nan)
    tb["p_blowout_rate"] = g["blowout"].transform(lambda s: s.shift(1).rolling(10, min_periods=2).mean())
    tb["p_foul_rate"] = g["foul_rate"].transform(lambda s: s.shift(1).rolling(10, min_periods=2).mean())
    for col in ["starter_share", "margin", "total_pts"]:
        tb[col + "_m10"] = g[col].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
        tb[col + "_med10"] = g[col].transform(lambda s: s.shift(1).rolling(10, min_periods=3).median())
        tb[col + "_sd10"] = g[col].transform(lambda s: s.shift(1).rolling(10, min_periods=3).std())
    # rest / b2b / games_last10
    tb["prev_date"] = g["date"].shift(1)
    dd = (pd.to_datetime(tb["date"]) - pd.to_datetime(tb["prev_date"])).dt.days
    tb["rest_days"] = (dd - 1).fillna(4).clip(0, 20)
    tb["b2b"] = (dd <= 1).fillna(False).astype(float)
    sched = tb[["season", "team_id", "date"]].drop_duplicates().sort_values(["season", "team_id", "date"]).reset_index(drop=True)
    sched["games_last10"] = add_games_last_days(sched, ["season", "team_id"], "date", days=10)
    tb = tb.merge(sched, on=["season", "team_id", "date"], how="left")
    # composites per team-game (prior)
    floor = np.clip(tb["starter_share_m10"] - 0.5 * tb["starter_share_sd10"], 0.1, None)
    role_cons = 1.0 / (1.0 + tb["starter_share_sd10"].fillna(0.05) / tb["starter_share_m10"].clip(lower=0.1).fillna(0.6))
    tb["osi_team"] = comp_osi(floor.fillna(0.4), role_cons.fillna(0.8),
                              np.clip(tb["p_foul_rate"].fillna(0.2) * 2.0, 0, 1),
                              np.clip(tb["p_blowout_rate"].fillna(0.15), 0, 1) + 0.1 * tb["b2b"].fillna(0))
    rest_def = np.clip((7.0 - tb["rest_days"]) / 7.0, 0, 1)
    tb["fdd_team"] = comp_fdd(0.4 * (tb["games_last10"].fillna(2) / 3.0) + 0.3 * tb["b2b"].fillna(0),
                              0.2 * rest_def, 0.0, 0.0, 0.0, 0.0, tb["team_age"], age_center=21.0)
    tb["sttr_tot_team"] = comp_sttr(tb["total_pts_m10"], tb["total_pts_med10"], tb["total_pts_sd10"].fillna(10))
    tb["sttr_margin_team"] = comp_sttr(tb["margin_m10"], tb["margin_med10"], tb["margin_sd10"].fillna(10))
    late = np.clip((32.0 - (tb["gp_prior"].fillna(0))) / 32.0, 0, 1)
    wp = tb["p_winpct"].fillna(0.5)
    swing = np.exp(-((wp - 0.5) / 0.15) ** 2) * late
    draft = np.clip((0.40 - wp) / 0.20, 0, 1) * late
    contract = (1.0 - role_cons.fillna(0.8)) * np.clip(tb["gp_prior"].fillna(0) / 25.0, 0, 1)
    tb["dim_team"] = comp_dim(swing, draft, contract)
    tb["cr1_team"] = tb["osi_team"] / (1.0 + np.clip(tb["fdd_team"], 0, None))
    tb["cr2_team"] = tb["sttr_tot_team"] * tb["dim_team"]
    tb["cr3_team"] = np.clip(tb["p_blowout_rate"].fillna(0), 0, 1) * (1.0 - role_cons.fillna(0.8))
    return tb


def load_ncaab_closing():
    cl = pd.read_parquet(NCAAB_CLOSING)
    cl["po"] = am2p(cl["over_odds"])
    cl["pu"] = am2p(cl["under_odds"])
    cl["ph"] = am2p(cl["home_spread_odds"])
    cl["pa"] = am2p(cl["away_spread_odds"])
    cl["p_over"] = np.where((cl["po"] + cl["pu"]) > 0, cl["po"] / (cl["po"] + cl["pu"]), np.nan)
    cl["p_home"] = np.where((cl["ph"] + cl["pa"]) > 0, cl["ph"] / (cl["ph"] + cl["pa"]), np.nan)
    g = cl.groupby(["game_id", "season"]).agg(
        total=("total", "median"), home_spread=("home_spread", "median"),
        p_over=("p_over", "median"), p_home=("p_home", "median"),
        ask_over=("po", "median"), ask_under=("pu", "median"),
        ask_home=("ph", "median"), ask_away=("pa", "median"),
        n_books=("p_over", "count")).reset_index()
    return g


def build_ncaab_team_hist(tb):
    log("build NCAAB team-market historical panel (real-vig closing consensus)")
    feat = pd.read_parquet(NCAAB_FEAT, columns=[
        "game_id", "season", "start_utc", "home_id", "away_id", "home_abbr", "away_abbr",
        "home_score", "away_score", "margin", "total_points", "neutral", "is_conf", "early",
        "final", "game_day"])
    feat["et_date"] = _et_date_from_utc(feat["start_utc"])
    feat["et_date"] = feat["et_date"].fillna(feat["game_day"].astype(str).str[:10])
    feat["game_id"] = pd.to_numeric(feat["game_id"], errors="coerce")
    feat = feat[feat["game_id"].notna()].copy()
    feat["game_id"] = feat["game_id"].astype(int)
    feat["final"] = feat["final"].fillna(True).astype(bool)
    cg = load_ncaab_closing()
    m = feat.merge(cg, on=["game_id", "season"], how="inner")
    # team feature rows home/away from tb
    tb = tb.copy()
    h = tb[tb["is_home"]].copy()
    a = tb[(~tb["is_home"])].copy()
    hcols = ["game_id", "season", "osi_team", "fdd_team", "sttr_tot_team", "sttr_margin_team",
             "dim_team", "cr1_team", "cr2_team", "cr3_team"]
    h = h[hcols].rename(columns={c: "h_" + c for c in hcols if c not in ("game_id", "season")})
    a = a[hcols].rename(columns={c: "a_" + c for c in hcols if c not in ("game_id", "season")})
    m = m.merge(h, on=["game_id", "season"], how="inner").merge(a, on=["game_id", "season"], how="inner")
    m = m[m["final"] & m["margin"].notna() & m["total_points"].notna()].copy()
    m = m[m["p_over"].between(0.01, 0.99) & m["p_home"].between(0.01, 0.99)].copy()
    m = m[m["total"].notna() & m["home_spread"].notna()].copy()
    m = m[((m["total"] * 2) % 2 != 0) & ((m["home_spread"] * 2) % 2 != 0)].copy()
    m["total_over"] = (m["total_points"] > m["total"]).astype(float)
    m["home_cover"] = (m["margin"] + m["home_spread"] > 0).astype(float)
    m = m[m["season"].isin([2024, 2025, 2026])].copy()
    rows = []
    # spread event: ref = home team; y=home cover; ask=home implied
    sp = m.copy()
    sp["market"] = "spread"
    sp["p_market"] = sp["p_home"]
    sp["ask"] = sp["ask_home"]
    sp["y"] = sp["home_cover"]
    for base in ["osi_team", "fdd_team", "sttr_margin_team", "dim_team", "cr1_team", "cr2_team", "cr3_team"]:
        sp[base] = sp["h_" + base] - sp["a_" + base]
    rows.append(sp[["game_id", "et_date", "season", "market", "p_market", "ask", "y",
                    "osi_team", "fdd_team", "sttr_margin_team", "dim_team", "cr1_team",
                    "cr2_team", "cr3_team"]].rename(columns={
        "game_id": "gid", "et_date": "date", "season": "season_i", "osi_team": "osi",
        "fdd_team": "fdd", "sttr_margin_team": "sttr", "dim_team": "dim", "cr1_team": "cr1",
        "cr2_team": "cr2", "cr3_team": "cr3"}))
    tot = m.copy()
    tot["market"] = "total"
    tot["p_market"] = tot["p_over"]
    tot["ask"] = tot["ask_over"]
    tot["y"] = tot["total_over"]
    for base in ["osi_team", "fdd_team", "sttr_tot_team", "dim_team", "cr1_team", "cr2_team", "cr3_team"]:
        tot[base] = 0.5 * (tot["h_" + base] + tot["a_" + base])
    rows.append(tot[["game_id", "et_date", "season", "market", "p_market", "ask", "y",
                     "osi_team", "fdd_team", "sttr_tot_team", "dim_team", "cr1_team",
                     "cr2_team", "cr3_team"]].rename(columns={
        "game_id": "gid", "et_date": "date", "season": "season_i", "osi_team": "osi",
        "fdd_team": "fdd", "sttr_tot_team": "sttr", "dim_team": "dim", "cr1_team": "cr1",
        "cr2_team": "cr2", "cr3_team": "cr3"}))
    out = pd.concat(rows, ignore_index=True)
    out["spread"] = out["ask"] - out["p_market"]
    n0 = len(out)
    out = out[(out["spread"] > 1e-9) & (out["spread"] <= 0.05) & out["p_market"].between(0.01, 0.99) &
              out["y"].notna()].copy()
    out["scope_main"] = 1
    out["scope_alt"] = 0
    out["sport"] = "NCAAB_TEAM"
    out["gid"] = out["gid"].astype(str)
    out["gid_cluster"] = "NCAAB::" + out["gid"]
    keep = ["sport", "season_i", "gid", "gid_cluster", "date", "market", "p_market", "ask", "y",
            "scope_main", "scope_alt", "osi", "fdd", "sttr", "dim", "cr1", "cr2", "cr3"]
    out = out[keep].copy()
    log(f"NCAAB team hist rows={n0}->{len(out)} seasons={out.season_i.value_counts().sort_index().to_dict()} "
        f"markets={out['market'].value_counts().to_dict()}")
    return out


# ===========================================================================
# F3 (Dec-2026) QUOTE LOADER + AUDIT
# ===========================================================================
F3_SERIES = ["KXNBAPTS", "KXNBAAST", "KXNBAREB", "KXNBA3PT", "KXNHLPTS",
             "KXNCAAMBSPREAD", "KXNCAAMBTOTAL", "KXNFLSPREAD", "KXNFLTOTAL"]


def load_results_map():
    res = {}
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            r = d.get("result")
            if r in ("yes", "no"):
                res[str(d.get("ticker"))] = r
    return res


def coverage_audit(con):
    log("F3 global coverage audit (quote_time_log + results.jsonl)")
    fs = sorted(glob.glob(QUOTE_GLOB))
    q = f"""
    select count(*) rows, count(distinct ticker) legs, count(distinct sport) sports,
           count(distinct series) series,
           min((game_start_utc::TIMESTAMPTZ AT TIME ZONE 'America/New_York')::DATE) min_et,
           max((game_start_utc::TIMESTAMPTZ AT TIME ZONE 'America/New_York')::DATE) max_et,
           count(distinct (game_start_utc::TIMESTAMPTZ AT TIME ZONE 'America/New_York')::DATE) et_dates
    from read_parquet({fs}, union_by_name=True) where pregame
    """
    r = con.execute(q).fetchone()
    n_res, n_settled = 0, 0
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            n_res += 1
            if d.get("result") in ("yes", "no"):
                n_settled += 1
    return {"quote_files": len(fs), "rows": int(r[0]), "legs": int(r[1]), "sports": int(r[2]),
            "series": int(r[3]), "min_et": str(r[4]), "max_et": str(r[5]), "et_dates": int(r[6]),
            "results_rows": n_res, "settled_results": n_settled,
            "full_f3_coverage_gate": bool(int(r[6]) >= 15 and int(r[1]) >= 23000 and n_settled >= 23000)}


def load_f3_quotes(con, res_map):
    log("load Dec-2026 real Kalshi quotes (latest pregame snapshot per ticker+side)")
    fs = sorted(glob.glob(QUOTE_GLOB))
    sl = ",".join(f"'{s}'" for s in F3_SERIES)
    q = f"""
    with q as (
      select ticker, side, sport, series, player, team, line, game_id, event_ticker,
             game_start_utc, game_date_pt, bid, ask, mid, yes_bid, yes_ask, no_bid, no_ask,
             row_number() over (partition by ticker, side order by snapshot_ts_utc desc) rn
      from read_parquet({fs}, union_by_name=True)
      where pregame and series in ({sl}) and game_date_pt >= '2026-12-01'
    )
    select * from q where rn=1
    """
    df = con.execute(q).fetchdf()
    if len(df) == 0:
        return df
    for c in ["line", "bid", "ask", "mid", "yes_bid", "yes_ask", "no_bid", "no_ask"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["side"] = df["side"].astype(str).str.lower()
    df["et_date"] = _et_date_from_utc(df["game_start_utc"])
    df["et_date"] = df["et_date"].fillna(df["game_date_pt"].astype(str).str[:10])
    df["spread"] = df["ask"] - df["bid"]
    n0 = len(df)
    df = df[(df["bid"] > 0) & (df["bid"] < 1) & (df["ask"] > 0) & (df["ask"] < 1) &
            (df["ask"] >= df["bid"] - 1e-9) & (df["spread"] <= 0.05) &
            df["mid"].between(0.001, 0.999) & df["et_date"].notna() &
            (~df["et_date"].isin(NOV_EXCL))].copy()
    df["result"] = df["ticker"].map(res_map)
    df = df[df["result"].isin(["yes", "no"])].copy()
    df["hit"] = np.where(df["side"] == "yes", (df["result"] == "yes").astype(float),
                         (df["result"] == "no").astype(float))
    df["game_id_s"] = df["game_id"].astype(str)
    log(f"F3 quotes rows={n0}->{len(df)} ET dates={df['et_date'].nunique()} "
        f"series={df['series'].value_counts().to_dict()}")
    return df


def add_main_alt(f3, group_cols):
    yes = f3[f3["side"] == "yes"].copy()
    yes["dist50"] = (yes["mid"] - 0.5).abs()
    if len(yes) == 0:
        f3["main_line"] = np.nan
    else:
        ml = yes.sort_values(["dist50", "line"]).groupby(group_cols)["line"].first().rename("main_line").reset_index()
        f3 = f3.drop(columns=[c for c in ["main_line"] if c in f3.columns]).merge(ml, on=group_cols, how="left")
    f3["is_alt"] = (np.abs(f3["line"] - f3["main_line"]) > 0.01).astype(int)
    f3["scope_main"] = (f3["is_alt"] == 0).astype(int)
    f3["scope_alt"] = f3["is_alt"]
    f3["scope_low_yes_alt"] = ((f3["side"] == "yes") & (f3["line"] < f3["main_line"] - 0.01)).astype(int)
    f3["scope_high_no_alt"] = ((f3["side"] == "no") & (f3["line"] > f3["main_line"] + 0.01)).astype(int)
    return f3


# ===========================================================================
# NBA F3 PANEL
# ===========================================================================
NBA_MKT_MAP = {"KXNBAPTS": "player_points", "KXNBAAST": "player_assists",
               "KXNBAREB": "player_rebounds", "KXNBA3PT": "player_threes"}


def build_nba_box_2027():
    log("parse Dec-2026 NBA box JSONs (UTC->ET) + combine with box_all 2026-27")
    b = pd.read_pickle(BOX_ALL)
    b26 = b[b["season_label"] == "2026-27"].copy()
    b26 = b26.rename(columns={"date_et": "date"})
    b26["gid"] = b26["gid"].astype(str)
    b26["pid"] = b26["pid"].astype(str)
    b26["team"] = b26["team"].map(norm_team)
    b26["source"] = "box_all"
    # parse raw boxes via duckdb/JSON python (fbq718 style)
    rows = []
    for f in sorted(glob.glob(os.path.join(NBA_BOX, "*.json"))):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        try:
            dt = datetime.fromisoformat(str(d.get("date")).replace("Z", "+00:00")).astimezone(ET).date().isoformat()
        except Exception:
            continue
        gid = str(d.get("id"))
        for p in d.get("players", []):
            ab = (p.get("team") or {}).get("abbreviation")
            if not ab:
                continue
            sl = p.get("statistics", [])
            if not sl:
                continue
            st = next((c for c in sl if "points" in (c.get("keys") or [])), None)
            if st is None:
                continue
            keys = st.get("keys", [])
            ix = {k: i for i, k in enumerate(keys)}
            for a in st.get("athletes", []):
                vals = a.get("stats") or []
                if len(vals) < len(keys):
                    continue
                name = (a.get("athlete") or {}).get("displayName")
                if not name:
                    continue
                dnp = 1 if a.get("didNotPlay") else 0
                def _num(k, default=0.0):
                    try:
                        return float(vals[ix[k]]) if k in ix else default
                    except Exception:
                        return default
                def _parse_min(s):
                    try:
                        s = str(s)
                        if ":" in s:
                            x, y = s.split(":")[:2]
                            return float(x) + float(y) / 60.0
                        return float(s)
                    except Exception:
                        return 0.0
                def _split(k):
                    try:
                        x, y = str(vals[ix[k]]).split("-")[:2]
                        return float(x), float(y)
                    except Exception:
                        return 0.0, 0.0
                minutes = _parse_min(vals[ix.get("minutes", 0)]) if "minutes" in ix else 0.0
                shots = _num("fieldGoalsMade-fieldGoalsAttempted") if False else _split("fieldGoalsMade-fieldGoalsAttempted")
                threes = _split("threePointFieldGoalsMade-threePointFieldGoalsAttempted")
                fts = _split("freeThrowsMade-freeThrowsAttempted")
                rows.append({
                    "gid": gid, "date": dt, "pid": "", "name": name, "nk": norm_name(name),
                    "team": norm_team(ab), "opp": "", "posg": "", "starter": int(bool(a.get("starter"))),
                    "dnp": dnp, "min": minutes,
                    "pts": _num("points"), "reb": _num("rebounds"), "ast": _num("assists"),
                    "tpm": threes[0], "tpa": threes[1], "fga": shots[1], "fta": fts[1],
                    "pf": _num("fouls"), "tov": _num("turnovers"), "oreb": _num("offensiveRebounds"),
                    "source": "raw_box"})
    raw = pd.DataFrame(rows)
    if len(raw):
        raw = raw[~raw["gid"].isin(set(b26["gid"]))].copy()
    cols_keep = ["gid", "date", "pid", "name", "nk", "team", "opp", "posg", "starter", "dnp",
                 "min", "pts", "reb", "ast", "tpm", "tpa", "fga", "fta", "pf", "tov", "oreb", "source"]
    for c in cols_keep:
        if c not in b26.columns:
            b26[c] = np.nan
        if c not in raw.columns:
            raw[c] = np.nan
    bx = pd.concat([b26[cols_keep], raw[cols_keep]], ignore_index=True)
    bx["gid"] = bx["gid"].astype(str)
    bx["date"] = bx["date"].astype(str).str[:10]
    bx["name"] = bx["name"].astype(str)
    bx["nk"] = bx["nk"].fillna(bx["name"].map(norm_name))
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fga", "fta", "pf", "tov", "oreb", "dnp", "starter"]:
        bx[c] = pd.to_numeric(bx[c], errors="coerce").fillna(0.0)
    # pid from box_all name map; raw boxes get pid via name map
    nm_map = {}
    for _, r in b26[b26["pid"].astype(str) != ""][["nk", "pid"]].drop_duplicates().iterrows():
        nm_map.setdefault(r["nk"], str(r["pid"]))
    bx["pid"] = bx["pid"].astype(str)
    miss = bx["pid"].isin(["", "nan", "None"]) | bx["pid"].isna()
    bx.loc[miss, "pid"] = bx.loc[miss, "nk"].map(nm_map).fillna("")
    # team-game table (all rows including dnp)
    tm = bx.groupby(["gid", "team"], as_index=False).agg(pts=("pts", "sum"), fga=("fga", "sum"),
                                                          tpa=("tpa", "sum"), tpm=("tpm", "sum"),
                                                          fta=("fta", "sum"), pf=("pf", "sum"),
                                                          oreb=("oreb", "sum"), tov=("tov", "sum"),
                                                          mins=("min", "sum"), date=("date", "first"))
    tm["poss"] = tm["fga"] + 0.44 * tm["fta"] - tm["oreb"] + tm["tov"]
    teams_by_gid = tm.groupby("gid")["team"].apply(list).to_dict()
    tm["opp"] = [((teams_by_gid[g][0] if teams_by_gid[g][0] != t else teams_by_gid[g][1])
                  if len(teams_by_gid[g]) == 2 else "") for g, t in zip(tm["gid"], tm["team"])]
    opp_pts = tm.set_index(["gid", "team"])["pts"].to_dict()
    tm["opp_pts"] = [opp_pts.get((g, o), np.nan) for g, o in zip(tm["gid"], tm["opp"])]
    tm["margin"] = tm["pts"] - tm["opp_pts"]
    tm["win"] = (tm["pts"] > tm["opp_pts"]).astype(float)
    tm["blowout"] = (tm["margin"].abs() >= 15).astype(float)
    # team-level starter share via groupby
    bs = bx.groupby(["gid", "team"]).apply(lambda d: pd.Series({
        "starter_min": float(d.loc[d["starter"] == 1, "min"].sum()),
        "tot_min": float(d["min"].sum())})).reset_index()
    bs["starter_share"] = bs["starter_min"] / bs["tot_min"].replace(0, np.nan)
    tm = tm.merge(bs, on=["gid", "team"], how="left")
    tm = tm.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    g = tm.groupby("team", sort=False)
    tm["gp_prior"] = g.cumcount()
    tm["p_win"] = g["win"].transform(lambda s: s.shift(1).cumsum())
    tm["p_winpct"] = tm["p_win"] / tm["gp_prior"].replace(0, np.nan)
    tm["p_blowout_rate"] = g["blowout"].transform(lambda s: s.shift(1).rolling(20, min_periods=1).mean())
    tm["p_starter_share"] = g["starter_share"].transform(lambda s: s.shift(1).rolling(10, min_periods=2).mean())
    tm["p_starter_share_sd"] = g["starter_share"].transform(lambda s: s.shift(1).rolling(10, min_periods=2).std())
    tm["p_foul_rate"] = g["pf"].transform(lambda s: s.shift(1).rolling(10, min_periods=2).mean()) / g["poss"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=2).mean()).replace(0, np.nan)
    tm["prev_date"] = g["date"].shift(1)
    dd = (pd.to_datetime(tm["date"]) - pd.to_datetime(tm["prev_date"])).dt.days
    tm["rest_days"] = (dd - 1).fillna(3).clip(0, 14)
    tm["b2b"] = (dd <= 1).fillna(False).astype(float)
    tm["three_in_four"] = 0.0
    for team, idx in tm.groupby("team").indices.items():
        idx = np.asarray(idx)
        ds = pd.to_datetime(tm.loc[idx, "date"]).values.astype("datetime64[D]")
        for i in range(len(idx)):
            prior = ds[:i]
            recent = int(((prior >= ds[i] - np.timedelta64(3, "D")) & (prior < ds[i])).sum()) + 1
            tm.loc[idx[i], "three_in_four"] = 1.0 if recent >= 3 else 0.0
    sched = tm[["team", "date"]].drop_duplicates().sort_values(["team", "date"]).reset_index(drop=True)
    sched["games_last7"] = add_games_last_days(sched, ["team"], "date", days=7)
    sched["games_last10"] = add_games_last_days(sched, ["team"], "date", days=10)
    tm = tm.merge(sched, on=["team", "date"], how="left")
    # swing/draft by date snapshot (conference rank)
    tm["swing"] = 0.0
    tm["draft"] = 0.0
    for d in sorted(tm["date"].unique()):
        prior = tm[tm["date"] < d]
        if len(prior) == 0:
            continue
        rec = prior.groupby("team").agg(w=("win", "sum"), gp=("win", "count"))
        rec["winpct"] = rec["w"] / rec["gp"].clip(lower=1)
        teams = list(rec.index)
        idxs = np.where((tm["date"] == d).to_numpy())[0]
        for idx in idxs:
            t = tm.iloc[idx]["team"]
            if t not in rec.index:
                continue
            rem = max(82.0 - float(rec.loc[t, "gp"]), 0.0)
            grp = [u for u in teams if NBA_CONF.get(norm_team(u)) == NBA_CONF.get(norm_team(t))]
            if not grp:
                grp = teams
            rank = 1 + sum(1 for u in grp if rec.loc[u, "w"] > rec.loc[t, "w"]) + \
                0.5 * sum(1 for u in grp if rec.loc[u, "w"] == rec.loc[t, "w"])
            late = float(np.clip((40.0 - rem) / 40.0, 0, 1))
            tm.loc[idx, "swing"] = max(math.exp(-((rank - 6) / 2.5) ** 2),
                                       math.exp(-((rank - 10) / 2.5) ** 2)) * late
            tm.loc[idx, "draft"] = float(np.clip((11.0 - rank) / 4.0, 0, 1)) * late
    # team composites
    floor = np.clip(tm["p_starter_share"] - 0.5 * tm["p_starter_share_sd"], 0.1, None)
    role_cons = 1.0 / (1.0 + tm["p_starter_share_sd"].fillna(0.05) / tm["p_starter_share"].clip(lower=0.1).fillna(0.6))
    tm["osi_team"] = comp_osi(floor.fillna(0.4), role_cons.fillna(0.8),
                              np.clip(tm["p_foul_rate"].fillna(0.2) * 2.0, 0, 1),
                              np.clip(tm["p_blowout_rate"].fillna(0.15), 0, 1) + 0.1 * tm["b2b"].fillna(0))
    age_proxy = 26.0
    tm["fdd_team"] = comp_fdd(0.4 * (tm["games_last7"].fillna(2) / 3.0),
                              np.log1p(tm["games_last7"].fillna(2) * 100.0) / 8.0,
                              0.0, tm["b2b"].fillna(0), tm["three_in_four"].fillna(0), 0.0, age_proxy)
    tm["dim_team"] = comp_dim(tm["swing"].fillna(0), tm["draft"].fillna(0),
                              (1.0 - role_cons.fillna(0.8)) * np.clip(tm["gp_prior"].fillna(0) / 30.0, 0, 1))
    tm = tm[["gid", "team", "date", "opp", "gp_prior", "p_winpct", "p_blowout_rate",
             "rest_days", "b2b", "three_in_four", "games_last7", "games_last10",
             "osi_team", "fdd_team", "dim_team", "swing", "draft"]].copy()
    # player feature table (played rows only)
    pl = bx[bx["dnp"] == 0].copy()
    pl["played"] = (pl["min"] > 0).astype(int)
    pl = pl[pl["played"] == 1].copy()
    pl = pl.drop_duplicates(["gid", "pid"]).sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    # rolling prior 10 played games
    grp = pl.groupby("pid", sort=False)
    pl["n_prior"] = grp.cumcount()
    for col in ["min", "pts", "reb", "ast", "tpm"]:
        pl[col + "_m10"] = grp[col].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
        pl[col + "_med10"] = grp[col].transform(lambda s: s.shift(1).rolling(10, min_periods=3).median())
        pl[col + "_sd10"] = grp[col].transform(lambda s: s.shift(1).rolling(10, min_periods=3).std())
    pl["pct_min24"] = grp["min"].transform(lambda s: (s >= 24).astype(float).shift(1).rolling(10, min_periods=3).mean())
    # p_pf36 prior
    pl["pf36"] = pl["pf"] / pl["min"].clip(lower=1) * 36.0
    pl["p_pf36"] = grp["pf36"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    dnp_tbl = bx[["gid", "pid", "dnp"]].drop_duplicates(["gid", "pid"])
    return pl, tm, dnp_tbl, bx


def build_nba_f3_panel(f3, pl, tm, dnp_tbl):
    log("build NBA F3 props panel (features from 2026-27 causal box rolling)")
    q = f3[f3["series"].isin(list(NBA_MKT_MAP.keys()))].copy()
    q["market"] = q["series"].map(NBA_MKT_MAP)
    q["player_n"] = q["player"].astype(str).map(norm_name)
    # name -> pid from 2026-27 box_all
    nm_pid = {}
    for nk, pid in pl[["nk", "pid"]].drop_duplicates().itertuples(index=False):
        if pid and str(pid) not in ("", "nan"):
            nm_pid.setdefault(str(nk), str(pid))
    q["pid"] = q["player_n"].map(nm_pid)
    miss_pid = q["pid"].isna()
    if miss_pid.any():
        all_ref = pl[["nk", "pid"]].drop_duplicates().groupby("nk")["pid"].first().to_dict()
        q.loc[miss_pid, "pid"] = q.loc[miss_pid, "player_n"].map(all_ref)
    # same-game feature lookup (prior rolling attached to that game row)
    fcols = ["pid", "gid", "team", "date", "n_prior", "min_m10", "min_sd10", "pct_min24",
             "p_pf36", "pts_m10", "pts_med10", "pts_sd10", "reb_m10", "reb_med10", "reb_sd10",
             "ast_m10", "ast_med10", "ast_sd10", "tpm_m10", "tpm_med10", "tpm_sd10"]
    fmap = pl[fcols].drop_duplicates(["gid", "pid"]).copy()
    fmap["gid"] = fmap["gid"].astype(str)
    q["gid_s"] = q["game_id"].astype(str)
    m = q.merge(fmap.rename(columns={"gid": "gid_s"}), on=["gid_s", "pid"], how="left")
    if "team_y" in m.columns:
        m["team_p"] = m["team_y"].astype(str)
        if "team_x" in m.columns:
            fb_team = m["team_x"].astype(str).map(norm_team)
            m["team_p"] = m["team_p"].where(m["team_p"].ne("nan"), fb_team)
    elif "team" in m.columns:
        m["team_p"] = m["team"].astype(str).map(norm_team)
    else:
        m["team_p"] = ""
    # DNP exclusion
    dn = dnp_tbl.rename(columns={"gid": "gid_s"}).drop_duplicates(["gid_s", "pid"])
    m = m.merge(dn, on=["gid_s", "pid"], how="left")
    n_dnp = int((m["dnp"] == 1).sum())
    m = m[~(m["dnp"] == 1)].copy()
    # fallback as-of for rows without same-game row (box missing / not played yet)
    need = m["min_m10"].isna() & m["pid"].notna()
    if need.any():
        # player last row before quote date
        pl_s = pl.sort_values(["pid", "date", "gid"])
        last_map = {}
        for pid, sub in pl_s.groupby("pid", sort=False):
            last_map[str(pid)] = sub
        fill_cols = [c for c in fcols if c not in ("pid", "gid", "team", "date")]
        for idx in m.index[need]:
            pid = str(m.at[idx, "pid"])
            d0 = str(m.at[idx, "et_date"])
            sub = last_map.get(pid)
            if sub is None:
                continue
            prev = sub[sub["date"] < d0]
            if len(prev) == 0:
                continue
            r = prev.iloc[-1]
            for c in fill_cols:
                m.at[idx, c] = r[c]
            m.at[idx, "team_p"] = r["team"]
            m.at[idx, "date"] = r["date"]
    keep = m[m["min_m10"].notna()].copy()
    # merge team features by (gid_s, team) from tm (player team from fmap/fallback)
    tm2 = tm.rename(columns={"gid": "gid_s", "team": "team_tm"})[["gid_s", "team_tm", "osi_team", "fdd_team",
                                                                  "dim_team", "rest_days", "b2b", "three_in_four",
                                                                  "games_last7", "games_last10", "p_blowout_rate"]]
    # team features: match player's team in that game
    keep["team_p"] = keep["team_p"].astype(str)
    keep = keep.merge(tm2, left_on=["gid_s", "team_p"], right_on=["gid_s", "team_tm"], how="left")
    # fallback team features as-of last team game before quote date
    need_t = keep["osi_team"].isna()
    if need_t.any():
        tm_s = tm.sort_values(["team", "date", "gid"])
        for idx in keep.index[need_t]:
            t = str(keep.at[idx, "team_p"])
            d0 = str(keep.at[idx, "et_date"])
            sub = tm_s[tm_s["team"] == t]
            prev = sub[sub["date"] < d0]
            if len(prev) == 0:
                continue
            r = prev.iloc[-1]
            keep.at[idx, "osi_team"] = r["osi_team"]
            keep.at[idx, "fdd_team"] = r["fdd_team"]
            keep.at[idx, "dim_team"] = r["dim_team"]
            keep.at[idx, "rest_days"] = r["rest_days"]
            keep.at[idx, "b2b"] = r["b2b"]
            keep.at[idx, "three_in_four"] = r["three_in_four"]
            keep.at[idx, "games_last7"] = r["games_last7"]
            keep.at[idx, "p_blowout_rate"] = r["p_blowout_rate"]
    # composites (mirror historical NBA formulas)
    min_floor = np.clip(keep["min_m10"] - 0.5 * keep["min_sd10"], 0.5, None)
    role_cons = 1.0 / (1.0 + keep["min_sd10"].fillna(0) / keep["min_m10"].clip(lower=1).fillna(1))
    foul_risk = np.clip((keep["p_pf36"].fillna(3.3) - 3.0) / 3.0, 0, 2)
    blow_risk = np.clip(keep["p_blowout_rate"].fillna(0), 0, 1) + 0.15 * keep["b2b"].fillna(0)
    keep["osi"] = comp_osi(min_floor, role_cons, foul_risk, blow_risk)
    tz_map = {norm_team(k): v for k, v in NBA_TZ.items()}
    keep["tz_shift"] = (keep["team_p"].map(tz_map).fillna(1) - keep["team_p"].map(tz_map).fillna(1))
    keep["age"] = 27.0
    # use age from player_features if available by pid (later merge)
    keep["fdd"] = comp_fdd(0.4 * (keep["min_m10"].fillna(20) / 30.0) * keep["games_last7"].clip(0, 7).fillna(0) * (10.0 / 7.0),
                           np.log1p(np.clip(keep["games_last7"].fillna(0), 0, 7) * 400.0) / 8.0,
                           0.0, keep["b2b"].fillna(0), keep["three_in_four"].fillna(0), 0.0, keep["age"])
    mmap = {"player_points": ("pts_m10", "pts_med10", "pts_sd10"),
            "player_rebounds": ("reb_m10", "reb_med10", "reb_sd10"),
            "player_assists": ("ast_m10", "ast_med10", "ast_sd10"),
            "player_threes": ("tpm_m10", "tpm_med10", "tpm_sd10")}
    mean_s = np.array([keep.iloc[i][mmap[keep.iloc[i]["market"]][0]] for i in range(len(keep))], float)
    med_s = np.array([keep.iloc[i][mmap[keep.iloc[i]["market"]][1]] for i in range(len(keep))], float)
    sd_s = np.array([keep.iloc[i][mmap[keep.iloc[i]["market"]][2]] for i in range(len(keep))], float)
    keep["sttr"] = comp_sttr(mean_s, med_s, sd_s)
    contract = (1.0 - keep["pct_min24"].fillna(0.5)) * np.clip(keep["n_prior"].fillna(0) / 60.0, 0, 1)
    keep["dim"] = comp_dim(keep["swing"].fillna(0) if "swing" in keep.columns else 0.0,
                           keep["draft"].fillna(0) if "draft" in keep.columns else 0.0, contract)
    keep["cr3"] = np.clip(keep["p_blowout_rate"].fillna(0), 0, 1) * (1.0 - keep["pct_min24"].fillna(0.5))
    keep = add_common_creative(keep)
    # merge team swing/draft from tm (not in tm2 selection: add)
    tms = tm.rename(columns={"gid": "gid_s"})[["gid_s", "team", "swing", "draft"]]
    keep = keep.drop(columns=[c for c in ["swing", "draft"] if c in keep.columns]).merge(
        tms, left_on=["gid_s", "team_p"], right_on=["gid_s", "team"], how="left", suffixes=("", "_tm"))
    keep["dim"] = comp_dim(keep["swing"].fillna(0), keep["draft"].fillna(0),
                           (1.0 - keep["pct_min24"].fillna(0.5)) * np.clip(keep["n_prior"].fillna(0) / 60.0, 0, 1))
    keep = add_common_creative(keep)
    keep["gid"] = keep["gid_s"].astype(str)
    keep["gid_cluster"] = "NBA::" + keep["gid"]
    keep["date"] = keep["et_date"].astype(str)
    keep = add_main_alt(keep, ["series", "gid_s", "player_n"])
    keep["sport"] = "NBA_F3_PROPS"
    log(f"F3 NBA props rows={len(keep)} dnp_excl={n_dnp} dates={keep['date'].nunique()} "
        f"markets={keep['market'].value_counts().to_dict()}")
    return keep


# ===========================================================================
# NHL F3 PANEL
# ===========================================================================
def build_nhl_f3_panel(f3, played, tg_nhl, pid_name):
    log("build NHL F3 props panel")
    q = f3[f3["series"] == "KXNHLPTS"].copy()
    q["market"] = "points"
    q["gid_s"] = q["game_id_s"].astype(str)
    q["player_n"] = q["player"].astype(str).map(norm_name)
    q["team"] = q["team"].astype(str).map(norm_team)
    nm_to_pids = {}
    for pid, nm in pid_name.items():
        nm_to_pids.setdefault(nm, []).append(str(pid))
    # team-specific pid pick
    pid_team = {}
    for pid, sub in played.groupby("pid", sort=False):
        vc = sub["team"].value_counts()
        if len(vc):
            pid_team[str(pid)] = vc.index[0]
    def pick_pid(r):
        pids = nm_to_pids.get(r["player_n"], [])
        if not pids:
            return np.nan
        if len(pids) == 1:
            return pids[0]
        for p in pids:
            if pid_team.get(p) == r["team"]:
                return p
        return pids[0]
    q["pid"] = q.apply(pick_pid, axis=1)
    # features from played (2026-27) same date or as-of
    fcols = ["pid", "date", "gid", "team", "toi_m10", "toi_sd10", "pp_toi_m10", "points_m10",
             "points_med10", "points_sd10", "low_toi_m10", "n_prior", "rest", "b2b",
             "three_in_four", "tz_shift", "travel_km"]
    p26 = played[played["season"] == "2026-27"].copy()
    p26["pid"] = p26["pid"].astype(str)
    p26d = p26.sort_values(["pid", "date", "gid"])
    m = q.merge(p26d[fcols].drop_duplicates(["pid", "date"]).rename(columns={"date": "date_f"}),
                left_on=["pid", "et_date"], right_on=["pid", "date_f"], how="left")
    # as-of fallback for missing same-date rows
    need = m["toi_m10"].isna() & m["pid"].notna()
    last_map = {str(pid): sub for pid, sub in p26d.groupby("pid", sort=False)}
    for idx in m.index[need]:
        pid = str(m.at[idx, "pid"])
        d0 = str(m.at[idx, "et_date"])
        sub = last_map.get(pid)
        if sub is None:
            continue
        prev = sub[sub["date"] < d0]
        if len(prev) == 0:
            continue
        r = prev.iloc[-1]
        for c in ["toi_m10", "toi_sd10", "pp_toi_m10", "points_m10", "points_med10", "points_sd10",
                  "low_toi_m10", "n_prior", "rest", "b2b", "three_in_four", "tz_shift", "travel_km"]:
            m.at[idx, c] = r[c]
        m.at[idx, "team"] = r["team"]
    # exclude DNP: same date row exists with toi<=0
    cur = played[["pid", "date", "toi"]].drop_duplicates(["pid", "date"]).rename(columns={"date": "date_f", "toi": "cur_toi"})
    m = m.merge(cur, on=["pid", "date_f"], how="left")
    n_dnp = int((m["cur_toi"].notna() & (m["cur_toi"] <= 0)).sum())
    m = m[~(m["cur_toi"].notna() & (m["cur_toi"] <= 0))].copy()
    keep = m[m["toi_m10"].notna()].copy()
    # team features from tg_nhl (season 2026-27) by team + date snapshot
    tn = tg_nhl[tg_nhl["season"] == "2026-27"].copy()
    tf = tn[["gid", "team", "p_winpct", "p_blowout_rate", "swing", "draft", "gp_prior"]].rename(columns={
        "p_winpct": "t_winpct", "p_blowout_rate": "t_blowout_rate"})
    # team date snapshot: merge team's last game row before quote date (use date from played team schedule)
    team_dates = tn[["team", "date", "p_winpct", "p_blowout_rate", "swing", "draft", "gp_prior"]].rename(
        columns={"p_winpct": "t_winpct", "p_blowout_rate": "t_blowout_rate"}).sort_values(["team", "date"])
    tmap = {}
    for t, sub in team_dates.groupby("team", sort=False):
        tmap[t] = sub
    t_win = np.full(len(keep), np.nan); t_blow = np.full(len(keep), np.nan)
    t_sw = np.full(len(keep), np.nan); t_dr = np.full(len(keep), np.nan); t_gp = np.full(len(keep), np.nan)
    for i, (t, d0) in enumerate(zip(keep["team"].astype(str), keep["et_date"].astype(str))):
        sub = tmap.get(t)
        if sub is None:
            continue
        prev = sub[sub["date"] < d0]
        if len(prev) == 0:
            continue
        r = prev.iloc[-1]
        t_win[i] = r["t_winpct"]; t_blow[i] = r["t_blowout_rate"]
        t_sw[i] = r["swing"]; t_dr[i] = r["draft"]; t_gp[i] = r["gp_prior"]
    keep["t_winpct"] = t_win; keep["t_blowout_rate"] = t_blow; keep["swing"] = t_sw
    keep["draft"] = t_dr; keep["t_gp"] = t_gp
    # age from pid_name? use pid dob map via rosters birthdate
    keep["age"] = 27.0
    toi_floor = np.clip(keep["toi_m10"] - 0.5 * keep["toi_sd10"], 1.0, None)
    role_cons = 1.0 / (1.0 + keep["toi_sd10"].fillna(0) / keep["toi_m10"].clip(lower=1).fillna(1))
    low_toi = keep["low_toi_m10"].fillna(0.2)
    blow_risk = np.clip(keep["t_blowout_rate"].fillna(0), 0, 1) + 0.15 * keep["b2b"].fillna(0)
    keep["osi"] = comp_osi(toi_floor, role_cons, low_toi, blow_risk)
    keep["fdd"] = comp_fdd(0.4 * (keep["toi_m10"].fillna(15) / 20.0) * (1.0 / (1.0 + keep["rest"].fillna(2).clip(0, 10))),
                           np.log1p(keep["travel_km"].clip(lower=0).fillna(0)) / 8.0,
                           keep["tz_shift"].abs().fillna(0) / 3.0,
                           keep["b2b"].fillna(0), keep["three_in_four"].fillna(0), 0.0, keep["age"])
    keep["sttr"] = comp_sttr(keep["points_m10"], keep["points_med10"], keep["points_sd10"])
    contract = (1.0 - role_cons.fillna(0.8)) * np.clip(keep["t_gp"].fillna(0) / 60.0, 0, 1)
    keep["dim"] = comp_dim(keep["swing"].fillna(0), keep["draft"].fillna(0), contract)
    keep["cr3"] = low_toi * keep["b2b"].fillna(0)
    keep = add_common_creative(keep)
    keep["gid"] = keep["gid_s"].astype(str)
    keep["gid_cluster"] = "NHL::" + keep["gid"]
    keep["date"] = keep["et_date"].astype(str)
    keep = add_main_alt(keep, ["series", "gid_s", "player_n"])
    keep["sport"] = "NHL_F3_PROPS"
    log(f"F3 NHL props rows={len(keep)} dnp_excl={n_dnp} dates={keep['date'].nunique()}")
    return keep


# ===========================================================================
# NCAAB F3 PANEL
# ===========================================================================
MONTHS = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}


def parse_event_code(ev):
    parts = str(ev).split("-")
    if len(parts) < 2:
        return None, None
    code = parts[1]
    try:
        yy = int(code[:2]); mon = MONTHS[code[2:5].upper()]; dd = int(code[5:7]); rest = code[7:]
        return f"20{yy:02d}-{mon:02d}-{dd:02d}", rest
    except Exception:
        return None, None


def build_ncaab_f3_panel(f3, tb27):
    log("build NCAAB F3 team market panel")
    q = f3[f3["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"])].copy()
    q["market"] = q["series"].map({"KXNCAAMBSPREAD": "spread", "KXNCAAMBTOTAL": "total"})
    # build 2027 game map from tb27 (home/away rows)
    tb = tb27.copy()
    tb["game_id"] = tb["game_id"].astype(str)
    home = tb[tb["is_home"]][["game_id", "team_abbreviation", "opponent_team_abbreviation", "date"]].copy()
    away = tb[(~tb["is_home"])][["game_id", "team_abbreviation", "opponent_team_abbreviation", "date"]].copy()
    home = home.rename(columns={"team_abbreviation": "home_abbr", "opponent_team_abbreviation": "away_abbr"})
    games = home.merge(away[["game_id", "team_abbreviation", "date"]].rename(columns={"team_abbreviation": "away_abbr"}),
                       on=["game_id", "away_abbr"], how="left")
    games["date"] = games["date_x"] if "date_x" in games.columns else games["date"]
    # simplify: use home date
    games = home[["game_id", "home_abbr", "away_abbr", "date"]].copy()
    games["pair1"] = games["home_abbr"].astype(str) + games["away_abbr"].astype(str)
    games["pair2"] = games["away_abbr"].astype(str) + games["home_abbr"].astype(str)
    key_map = {}
    for _, r in games.iterrows():
        key_map.setdefault((r["date"], r["pair1"]), r["game_id"])
        key_map.setdefault((r["date"], r["pair2"]), r["game_id"])
    parsed = q["event_ticker"].apply(parse_event_code)
    q["ev_date"] = [p[0] for p in parsed]
    q["ev_rest"] = [p[1] for p in parsed]
    q["game_id_match"] = [key_map.get((d, r), None) for d, r in zip(q["ev_date"], q["ev_rest"])]
    # fallback direct game_id match
    gids27 = set(games["game_id"])
    def to_gid(x):
        try:
            v = int(float(x))
            return str(v) if str(v) in gids27 else None
        except Exception:
            return None
    q["game_id_match"] = [m if (isinstance(m, str) and m in gids27) else to_gid(gid)
                          for m, gid in zip(q["game_id_match"], q["game_id"])]
    q = q[q["game_id_match"].notna()].copy()
    g2 = games.rename(columns={"game_id": "game_id_match", "home_abbr": "home_abbr_g", "away_abbr": "away_abbr_g"})
    q = q.merge(g2[["game_id_match", "home_abbr_g", "away_abbr_g"]], on="game_id_match", how="left")
    # reference team from ticker suffix
    suffix = q["ticker"].astype(str).str.split("-").str[-1].str.upper()
    suffix_alpha = suffix.str.replace(r"[0-9]+$", "", regex=True)
    def match_team(sa, ha, aa):
        sa = str(sa).upper(); ha = str(ha).upper(); aa = str(aa).upper()
        if sa and ha and (sa == ha or sa.startswith(ha) or ha.startswith(sa)):
            return ha
        if sa and aa and (sa == aa or sa.startswith(aa) or aa.startswith(sa)):
            return aa
        return None
    ref_sp = [match_team(s, h, a) for s, h, a in zip(suffix_alpha, q["home_abbr_g"], q["away_abbr_g"])]
    is_sp = (q["market"] == "spread").to_numpy()
    q["ref_team"] = np.where(is_sp, ref_sp, q["home_abbr_g"])
    q["opp_team"] = np.where(is_sp, np.where(pd.Series(ref_sp).eq(q["home_abbr_g"]).to_numpy(),
                                             q["away_abbr_g"], q["home_abbr_g"]), q["away_abbr_g"])
    # feature lookup from tb27 team games (features attached to team-game row)
    tb_feat = tb[["game_id", "team_abbreviation", "osi_team", "fdd_team", "sttr_tot_team",
                  "sttr_margin_team", "dim_team", "cr1_team", "cr2_team", "cr3_team"]].copy()
    tb_feat["game_id"] = tb_feat["game_id"].astype(str)
    q = q.merge(tb_feat.rename(columns={"game_id": "game_id_match", "team_abbreviation": "ref_team",
                                        "osi_team": "r_osi", "fdd_team": "r_fdd",
                                        "sttr_tot_team": "r_sttr_tot", "sttr_margin_team": "r_sttr_mgn",
                                        "dim_team": "r_dim", "cr1_team": "r_cr1", "cr2_team": "r_cr2",
                                        "cr3_team": "r_cr3"}),
                  on=["game_id_match", "ref_team"], how="left")
    # opponent features (spread needs opponent)
    opp_feat = tb_feat.rename(columns={"game_id": "game_id_match", "team_abbreviation": "opp_team",
                                       "osi_team": "o_osi", "fdd_team": "o_fdd",
                                       "sttr_tot_team": "o_sttr_tot", "sttr_margin_team": "o_sttr_mgn",
                                       "dim_team": "o_dim", "cr1_team": "o_cr1", "cr2_team": "o_cr2",
                                       "cr3_team": "o_cr3"})
    q = q.merge(opp_feat, on=["game_id_match", "opp_team"], how="left")
    q = q[q["r_osi"].notna()].copy()
    sp = q["market"] == "spread"
    q["osi"] = np.where(sp, q["r_osi"] - q["o_osi"], 0.5 * (q["r_osi"] + q["o_osi"]))
    q["fdd"] = np.where(sp, q["r_fdd"] - q["o_fdd"], 0.5 * (q["r_fdd"] + q["o_fdd"]))
    q["sttr"] = np.where(sp, q["r_sttr_mgn"] - q["o_sttr_mgn"], 0.5 * (q["r_sttr_tot"] + q["o_sttr_tot"]))
    q["dim"] = np.where(sp, q["r_dim"] - q["o_dim"], 0.5 * (q["r_dim"] + q["o_dim"]))
    q["cr1"] = np.where(sp, q["r_cr1"] - q["o_cr1"], 0.5 * (q["r_cr1"] + q["o_cr1"]))
    q["cr2"] = np.where(sp, q["r_cr2"] - q["o_cr2"], 0.5 * (q["r_cr2"] + q["o_cr2"]))
    q["cr3"] = np.where(sp, q["r_cr3"] - q["o_cr3"], 0.5 * (q["r_cr3"] + q["o_cr3"]))
    q["gid"] = q["game_id_match"].astype(str)
    q["gid_cluster"] = "NCAAB::" + q["gid"]
    q["date"] = q["et_date"].astype(str)
    q["line"] = pd.to_numeric(q["line"], errors="coerce")
    q = add_main_alt(q, ["series", "gid", "ref_team"])
    q["sport"] = "NCAAB_F3_TEAM"
    log(f"F3 NCAAB team rows={len(q)} dates={q['date'].nunique()} markets={q['market'].value_counts().to_dict()} "
        f"ref_match={(q['ref_team'].notna()).mean():.3f}")
    return q


# ===========================================================================
# NFL F3 TEAM PANEL
# ===========================================================================
def build_nfl_f3_panel(f3, games):
    log("build NFL F3 team market panel")
    q = f3[f3["series"].isin(["KXNFLSPREAD", "KXNFLTOTAL"])].copy()
    q["market"] = q["series"].map({"KXNFLSPREAD": "spread", "KXNFLTOTAL": "total"})
    g = games[games["season"] == 2026].copy()
    g["espn"] = pd.to_numeric(g["espn"], errors="coerce")
    g["date"] = pd.to_datetime(g["gameday"], errors="coerce").dt.strftime("%Y-%m-%d")
    g = g[g["espn"].notna()].copy()
    g["espn_s"] = g["espn"].astype("int64").astype(str)
    q["gid_s"] = pd.to_numeric(q["game_id"], errors="coerce").astype("Int64").astype(str)
    q = q.merge(g[["espn_s", "home_team", "away_team", "date", "game_id", "week"]].rename(
        columns={"espn_s": "gid_s", "date": "gameday"}), on="gid_s", how="inner")
    q["home_team_n"] = q["home_team"].map(norm_team)
    q["away_team_n"] = q["away_team"].map(norm_team)
    suffix = q["ticker"].astype(str).str.split("-").str[-1].str.upper()
    suffix_alpha = suffix.str.replace(r"[0-9]+$", "", regex=True).map(lambda s: norm_team(s))
    def match_team_n(sa, h, a):
        sa = norm_team(sa)
        if sa and h and (sa == h or sa.startswith(h) or h.startswith(sa)):
            return h
        if sa and a and (sa == a or sa.startswith(a) or a.startswith(sa)):
            return a
        return None
    q["ref_team"] = [match_team_n(s, h, a) for s, h, a in zip(suffix_alpha, q["home_team_n"], q["away_team_n"])]
    if len(q) == 0:
        log("F3 NFL team: no settled KXNFL tickers in results.jsonl -> empty panel")
        return pd.DataFrame(columns=["sport", "gid", "gid_cluster", "date", "market", "side",
                                     "line", "ask", "bid", "mid", "p_market", "y", "scope_main",
                                     "scope_alt", "scope_low_yes_alt", "scope_high_no_alt",
                                     "osi", "fdd", "sttr", "dim", "cr1", "cr2", "cr3"])
    q = q[q["ref_team"].notna()].copy()
    q["opp_team"] = np.where(q["ref_team"] == q["home_team_n"], q["away_team_n"], q["home_team_n"])
    # team features: build from 2026 tg (need causal as-of date); use tg26 rows keyed by team & date
    tg26 = build_nfl_f3_team_feats(games)
    tf = tg26[["team", "date", "osi_team", "fdd_team", "sttr_tot_team", "sttr_margin_team",
               "dim_team", "cr1_team", "cr2_team", "cr3_team"]].copy()
    tf_r = tf.rename(columns={c: "r_" + c for c in tf.columns if c not in ("team", "date")})
    tf_o = tf.rename(columns={c: "o_" + c for c in tf.columns if c not in ("team", "date")})
    # match quote features by team + quote date (gameday) -> need snapshot features as-of date d (prior to game)
    # build per team/date rows for each team's scheduled games; lookup on (team, date)
    q["date_pre"] = q["gameday"]
    q = q.merge(tf_r, left_on=["ref_team", "date_pre"], right_on=["team", "date"], how="left")
    q = q.merge(tf_o, left_on=["opp_team", "date_pre"], right_on=["team", "date"], how="left",
                suffixes=("", "_o"))
    # fallback: last snapshot before date
    need = q["r_osi_team"].isna()
    if need.any():
        tfs = tf.sort_values(["team", "date"])
        for idx in q.index[need]:
            for pref, tcol in [("r_", "ref_team"), ("o_", "opp_team")]:
                t = str(q.at[idx, tcol]); d0 = str(q.at[idx, "date_pre"])
                sub = tfs[tfs["team"] == t]
                prev = sub[sub["date"] < d0]
                if len(prev):
                    r = prev.iloc[-1]
                    for c in ["osi_team", "fdd_team", "sttr_tot_team", "sttr_margin_team",
                              "dim_team", "cr1_team", "cr2_team", "cr3_team"]:
                        q.at[idx, pref + c] = r[c]
    sp = q["market"] == "spread"
    q["osi"] = np.where(sp, q["r_osi_team"] - q["o_osi_team"], 0.5 * (q["r_osi_team"] + q["o_osi_team"]))
    q["fdd"] = np.where(sp, q["r_fdd_team"] - q["o_fdd_team"], 0.5 * (q["r_fdd_team"] + q["o_fdd_team"]))
    q["sttr"] = np.where(sp, q["r_sttr_margin_team"] - q["o_sttr_margin_team"],
                         0.5 * (q["r_sttr_tot_team"] + q["o_sttr_tot_team"]))
    q["dim"] = np.where(sp, q["r_dim_team"] - q["o_dim_team"], 0.5 * (q["r_dim_team"] + q["o_dim_team"]))
    q["cr1"] = np.where(sp, q["r_cr1_team"] - q["o_cr1_team"], 0.5 * (q["r_cr1_team"] + q["o_cr1_team"]))
    q["cr2"] = np.where(sp, q["r_cr2_team"] - q["o_cr2_team"], 0.5 * (q["r_cr2_team"] + q["o_cr2_team"]))
    q["cr3"] = np.where(sp, q["r_cr3_team"] - q["o_cr3_team"], 0.5 * (q["r_cr3_team"] + q["o_cr3_team"]))
    q = q[q["r_osi_team"].notna()].copy()
    q["gid"] = q["gid_s"].astype(str)
    q["gid_cluster"] = "NFL::" + q["gid"]
    q["date"] = q["et_date"].astype(str)
    q["line"] = pd.to_numeric(q["line"], errors="coerce")
    q = add_main_alt(q, ["series", "gid", "ref_team"])
    q["sport"] = "NFL_F3_TEAM"
    log(f"F3 NFL team rows={len(q)} dates={q['date'].nunique()} markets={q['market'].value_counts().to_dict()} "
        f"games={q['gid'].nunique()}")
    return q


def build_nfl_f3_team_feats(games):
    """2026 NFL team features attached to each scheduled game row (causal prior)."""
    snaps = nfl_snap_concentration()
    tg = build_nfl_team_history(games, snaps)
    tg26 = tg[tg["season"] == 2026].copy()
    tg26 = _nfl_team_game_feats(tg26, snaps)
    return tg26


def _save_panel(name, df):
    try:
        os.makedirs(WORK, exist_ok=True)
        df.to_pickle(os.path.join(WORK, f"panel_{name}.pkl"))
    except Exception as e:
        log(f"save panel {name} failed: {e}")


# ===========================================================================
# MODEL EVALUATION
# ===========================================================================
MODELS = {
    "M_OSI": ["osi"],
    "M_FDD": ["fdd"],
    "M_STTR": ["sttr"],
    "M_DIM": ["dim"],
    "M_JOINT": ["osi", "fdd", "sttr", "dim"],
    "M_CREATIVE": ["osi", "fdd", "sttr", "dim", "cr1", "cr2", "cr3"],
}
GBDT_MODELS = {
    "M_GBDT_JOINT": ["osi", "fdd", "sttr", "dim"],
    "M_GBDT_CRE": ["osi", "fdd", "sttr", "dim", "cr1", "cr2", "cr3"],
}
ALL_MODELS = list(MODELS.keys()) + list(GBDT_MODELS.keys())
COMPOSITES = {"M_OSI": "osi", "M_FDD": "fdd", "M_STTR": "sttr", "M_DIM": "dim"}
HIST_FOLDS = {
    "NBA_PROPS": [("F1", [2023], [2024]), ("F2", [2023, 2024], [2025])],
    "NHL_PROPS": [("F1", [2023], [2024]), ("F2", [2023, 2024], [2025])],
    "NFL_PROPS": [("F1", [2023], [2024]), ("F2", [2023, 2024], [2025])],
    "NCAAB_TEAM": [("F1", [2024], [2025]), ("F2", [2024, 2025], [2026])],
    "NFL_TEAM": [("F1", [2023], [2024]), ("F2", [2023, 2024], [2025])],
}
HIST_TO_F3 = {"NBA_PROPS": "NBA_F3_PROPS", "NHL_PROPS": "NHL_F3_PROPS",
              "NCAAB_TEAM": "NCAAB_F3_TEAM", "NFL_TEAM": "NFL_F3_TEAM"}
PANELS_HIST = ["NBA_PROPS", "NHL_PROPS", "NFL_PROPS", "NCAAB_TEAM", "NFL_TEAM"]
PANELS_F3 = ["NBA_F3_PROPS", "NHL_F3_PROPS", "NCAAB_F3_TEAM", "NFL_F3_TEAM"]


def _det_seed(*parts):
    s = SEED
    for p in parts:
        if isinstance(p, str):
            s += sum(ord(ch) * (i + 1) for i, ch in enumerate(p)) * 7
        else:
            s += int(p) * 13
    return int(abs(s) % 2_000_000_000)


def fit_predict_market(tr, te, feats, use_gbdt, seed, pcol_te=None):
    if len(tr) < 120 or len(te) < 20:
        return None
    if use_gbdt:
        pte = pcol_te if pcol_te is not None else te["p_market"].to_numpy(float)
        return lgbm_fit_predict(tr, te, feats, ycol="y", pcol="p_market", pcol_te=pte, seed=seed)
    mdl = fit_offset(tr[feats].to_numpy(float), tr["y"].to_numpy(float),
                     logit_p(tr["p_market"].to_numpy(float)), l2=25.0)
    pte = pcol_te if pcol_te is not None else te["p_market"].to_numpy(float)
    return predict_offset(mdl, te[feats].to_numpy(float), logit_p(pte))


def _score_records(sub, pm, pb, y, seed, extra=None):
    improvement = (pb - y) ** 2 - (pm - y) ** 2
    dll = logloss_vec(pb, y) - logloss_vec(pm, y)
    ci_d, p_d = cluster_boot(improvement, sub["date"].astype(str).values, seed=seed)
    ci_g, p_g = cluster_boot(improvement, sub["gid_cluster"].astype(str).values, seed=seed + 1)
    rec = {
        "n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
        "brier_model": float(np.mean((pm - y) ** 2)),
        "brier_market": float(np.mean((pb - y) ** 2)),
        "dBrier_improve": float(np.mean(improvement)),
        "dLogLoss_improve": float(np.mean(dll)),
        "ci_improve_date": ci_d, "p_date": p_d,
        "ci_improve_gid": ci_g, "p_gid": p_g,
        "p_value": p_d if p_d is not None else p_g,
    }
    if extra:
        rec.update(extra)
    return rec


def run_hist_panel(panel_name, df, formal, all_preds, seed0):
    fold_rows = []
    for fi, (fold, tr_seasons, te_seasons) in enumerate(HIST_FOLDS[panel_name]):
        tr_mask = df["season_i"].isin(tr_seasons).to_numpy()
        te_mask = df["season_i"].isin(te_seasons).to_numpy()
        gids_tr = set(df.loc[tr_mask, "gid"].astype(str))
        gids_te = set(df.loc[te_mask, "gid"].astype(str))
        overlap = len(gids_tr & gids_te)
        markets = sorted(df.loc[te_mask, "market"].dropna().unique().tolist())
        for mname in ALL_MODELS:
            feats = MODELS.get(mname) or GBDT_MODELS[mname]
            use_gbdt = mname in GBDT_MODELS
            p_pred = pd.Series(np.nan, index=df.index)
            seed_m = seed0 + fi * 10000 + _det_seed(mname) % 997
            for mi, mk in enumerate(markets):
                trm = tr_mask & (df["market"] == mk).to_numpy()
                tem = te_mask & (df["market"] == mk).to_numpy()
                p = fit_predict_market(df.loc[trm], df.loc[tem], feats, use_gbdt, seed_m + mi * 31)
                if p is not None:
                    p_pred.loc[df.index[tem]] = p
            cells = [("ALL", te_mask)] + [(mk, te_mask & (df["market"] == mk).to_numpy()) for mk in markets]
            for ci, (cell, cmask) in enumerate(cells):
                valid = cmask & np.isfinite(p_pred.to_numpy(float))
                if valid.sum() < 30:
                    continue
                sub = df.loc[valid]
                pm = p_pred.loc[valid].to_numpy(float)
                pb = sub["p_market"].to_numpy(float)
                y = sub["y"].to_numpy(float)
                rec = _score_records(sub, pm, pb, y, seed0 + fi * 10000 + ci * 100 + _det_seed(mname) % 89,
                                     extra={"panel": panel_name, "sport": panel_name, "fold": fold,
                                            "model": mname, "market": cell, "baseline": "B1_market_close",
                                            "gid_overlap": int(overlap)})
                fold_rows.append(rec)
                formal.append({"family": "hist_score", "panel": panel_name, "fold": fold, "model": mname,
                               "market": cell, "metric": "brier", "n": rec["n"],
                               "n_dates": rec["n_dates"], "delta": rec["dBrier_improve"],
                               "dLogLoss_improve": rec["dLogLoss_improve"],
                               "ci_date": rec["ci_improve_date"], "ci_gid": rec["ci_improve_gid"],
                               "p_value": rec["p_value"], "p_gid": rec["p_gid"]})
                if cell == "ALL" and mname in ("M_JOINT", "M_CREATIVE"):
                    all_preds.append(pd.DataFrame({
                        "date": sub["date"].values, "gid": sub["gid_cluster"].values,
                        "p_model": pm, "p_market": pb, "outcome": y,
                        "sport": panel_name, "fold": fold, "model": mname, "market": "ALL"}))
            # historical ROI cells (taker ceil fee on reference-side real ask)
            valid_te = te_mask & np.isfinite(p_pred.to_numpy(float))
            if valid_te.sum() >= 30 and mname in ("M_OSI", "M_FDD", "M_STTR", "M_DIM", "M_JOINT", "M_CREATIVE"):
                sub = df.loc[valid_te].copy()
                sub["p_model"] = p_pred.loc[valid_te].to_numpy(float)
                ask = sub["ask"].to_numpy(float)
                yv = sub["y"].to_numpy(float)
                cost = ask + fee_ceil(ask)
                roi = (yv - cost) / cost
                cells_roi = {
                    "all": np.ones(len(sub), bool),
                    "ask_35_70": (ask >= 0.35) & (ask <= 0.70),
                    "main_35_70": (sub["scope_main"].to_numpy() == 1) & (ask >= 0.35) & (ask <= 0.70),
                    "alt_35_70": (sub["scope_alt"].to_numpy() == 1) & (ask >= 0.35) & (ask <= 0.70),
                    "alt": sub["scope_alt"].to_numpy() == 1,
                }
                for ck, cm in cells_roi.items():
                    if cm.sum() < 30:
                        continue
                    subc = sub.loc[cm]
                    roic = roi[cm]
                    ci_d, p_d = cluster_boot(roic, subc["date"].astype(str).values,
                                             seed=seed0 + fi * 10000 + _det_seed(mname, ck) % 999)
                    ci_g, p_g = cluster_boot(roic, subc["gid_cluster"].astype(str).values,
                                             seed=seed0 + fi * 10000 + _det_seed(mname, ck) % 999 + 1)
                    formal.append({"family": "hist_roi", "panel": panel_name, "fold": fold,
                                   "model": mname, "cell": ck, "metric": "roi", "n": int(cm.sum()),
                                   "n_dates": int(subc["date"].nunique()), "delta": float(np.mean(roic)),
                                   "ci_date": ci_d, "ci_gid": ci_g, "p_value": p_d, "p_gid": p_g})
    log(f"hist {panel_name}: score cells={len(fold_rows)}")
    return fold_rows


def f3_apply_model(f3, hist, mname):
    feats = MODELS.get(mname) or GBDT_MODELS[mname]
    use_gbdt = mname in GBDT_MODELS
    p_side = np.full(len(f3), np.nan)
    p_yes_mid = np.where(f3["side"].astype(str).str.lower() == "yes",
                         f3["mid"].to_numpy(float), 1.0 - f3["mid"].to_numpy(float))
    for mk in sorted(f3["market"].dropna().unique()):
        htr = hist[hist["market"] == mk]
        sub_mask = (f3["market"] == mk).to_numpy()
        sub = f3.loc[sub_mask]
        if len(htr) < 150 or len(sub) == 0:
            continue
        p_yes = fit_predict_market(htr, sub, feats, use_gbdt,
                                   _det_seed("f3", mname, mk), pcol_te=p_yes_mid[sub_mask])
        if p_yes is None:
            continue
        side_yes = (sub["side"].astype(str).str.lower() == "yes").to_numpy()
        p_side[sub_mask] = np.where(side_yes, p_yes, 1.0 - p_yes)
    return p_side


def eval_f3_panel(panel_name, f3, hist_panel, formal, f3_score_store, f3_roi_store, all_preds):
    if len(f3) == 0:
        log(f"F3 {panel_name}: empty panel (no settled real Kalshi quotes) -> skipped")
        return {}
    f3 = f3.reset_index(drop=True).copy()
    f3["p_yes_mid"] = np.where(f3["side"].astype(str).str.lower() == "yes",
                               f3["mid"].to_numpy(float), 1.0 - f3["mid"].to_numpy(float))
    if "gid_cluster" not in f3.columns:
        f3["gid_cluster"] = panel_name + "::" + f3["gid"].astype(str)
    markets = sorted(f3["market"].dropna().unique().tolist())
    preds_keep = {}
    for mi, mname in enumerate(ALL_MODELS):
        p = f3_apply_model(f3, hist_panel, mname)
        valid = np.isfinite(p)
        f3["p_model"] = p
        if mname == "M_JOINT":
            preds_keep["M_JOINT"] = p.copy()
        cells = [("ALL", valid)] + [(mk, valid & (f3["market"] == mk).to_numpy()) for mk in markets]
        for ci, (cell, cmask) in enumerate(cells):
            if cmask.sum() < 30:
                continue
            sub = f3.loc[cmask]
            pm = p[cmask]
            pb = sub["mid"].to_numpy(float)
            y = sub["hit"].to_numpy(float)
            rec = _score_records(sub, pm, pb, y, SEED + 50000 + mi * 1000 + ci * 37,
                                 extra={"panel": panel_name, "sport": panel_name, "model": mname,
                                        "market": cell, "baseline": "Kalshi_mid"})
            f3_score_store.setdefault(panel_name, []).append(rec)
            formal.append({"family": "f3_score", "panel": panel_name, "model": mname, "market": cell,
                           "metric": "brier", "n": rec["n"], "n_dates": rec["n_dates"],
                           "delta": rec["dBrier_improve"], "dLogLoss_improve": rec["dLogLoss_improve"],
                           "ci_date": rec["ci_improve_date"], "ci_gid": rec["ci_improve_gid"],
                           "p_value": rec["p_value"], "p_gid": rec["p_gid"]})
        if mname in ("M_JOINT", "M_OSI", "M_FDD", "M_STTR", "M_DIM", "M_CREATIVE") and valid.sum() >= 30:
            sub = f3.loc[valid].copy()
            sub["p_model"] = p[valid]
            ask = sub["ask"].to_numpy(float)
            yv = sub["hit"].to_numpy(float)
            cost = ask + fee_ceil(ask)
            roi = (yv - cost) / cost
            edge = (sub["p_model"].to_numpy(float) - ask) >= EDGE_MIN
            band3570 = (ask >= 0.35) & (ask <= 0.70)
            cells_roi = {
                "all_valid": np.ones(len(sub), bool),
                "ask_35_70": band3570,
                "main": sub["scope_main"].to_numpy() == 1,
                "alt": sub["scope_alt"].to_numpy() == 1,
                "main_35_70": (sub["scope_main"].to_numpy() == 1) & band3570,
                "alt_35_70": (sub["scope_alt"].to_numpy() == 1) & band3570,
                "low_yes_alt": (sub["scope_low_yes_alt"].to_numpy() == 1) & (ask >= 0.05) & (ask <= 0.35),
                "high_no_alt": (sub["scope_high_no_alt"].to_numpy() == 1) & (ask >= 0.05) & (ask <= 0.35),
                "model_edge_pos": edge,
                "edge_35_70": edge & band3570,
            }
            for ck, cm in cells_roi.items():
                if cm.sum() < 30:
                    continue
                subc = sub.loc[cm]
                roic = roi[cm]
                ci_d, p_d = cluster_boot(roic, subc["date"].astype(str).values,
                                         seed=SEED + 70000 + mi * 1000 + _det_seed(ck) % 311)
                ci_g, p_g = cluster_boot(roic, subc["gid_cluster"].astype(str).values,
                                         seed=SEED + 70000 + mi * 1000 + _det_seed(ck) % 311 + 1)
                rec = {"n": int(cm.sum()), "n_dates": int(subc["date"].nunique()),
                       "hit_rate": float(subc["hit"].mean()), "avg_ask": float(ask[cm].mean()),
                       "roi_net_fee": float(np.mean(roic)),
                       "roi_ci_date": ci_d, "roi_p_date": p_d,
                       "roi_ci_gid": ci_g, "roi_p_gid": p_g}
                f3_roi_store.setdefault(panel_name, {}).setdefault(mname, {})[ck] = rec
                formal.append({"family": "f3_roi", "panel": panel_name, "model": mname, "cell": ck,
                               "metric": "roi", "n": rec["n"], "n_dates": rec["n_dates"],
                               "delta": rec["roi_net_fee"], "ci_date": ci_d, "ci_gid": ci_g,
                               "p_value": p_d, "p_gid": p_g})
        if mname == "M_JOINT":
            all_preds.append(pd.DataFrame({
                "date": f3["date"].astype(str).values, "gid": f3["gid_cluster"].astype(str).values,
                "p_model": p, "p_market": f3["mid"].to_numpy(float), "outcome": f3["hit"].to_numpy(float),
                "sport": panel_name, "fold": "F3", "model": mname, "market": "ALL"}))
    log(f"F3 {panel_name}: rows={len(f3)} dates={f3['date'].nunique()} models={len(ALL_MODELS)}")
    return {"f3": f3, "preds": preds_keep}


def placebo_f2(panel_name, df, real_dBrier):
    fold, tr_seasons, te_seasons = HIST_FOLDS[panel_name][1]
    tr_mask = df["season_i"].isin(tr_seasons).to_numpy()
    te_mask = df["season_i"].isin(te_seasons).to_numpy()
    feats = MODELS["M_JOINT"]
    rng = np.random.default_rng(SEED + 777)
    vals = []
    for rep in range(5):
        d2 = df.copy()
        for mk in d2["market"].dropna().unique():
            idx = d2.index[(d2["market"] == mk).to_numpy()]
            for f in feats:
                d2.loc[idx, f] = rng.permutation(d2.loc[idx, f].to_numpy(float))
        p_pred = pd.Series(np.nan, index=d2.index)
        for mk in sorted(d2.loc[te_mask, "market"].dropna().unique()):
            trm = tr_mask & (d2["market"] == mk).to_numpy()
            tem = te_mask & (d2["market"] == mk).to_numpy()
            if trm.sum() < 120 or tem.sum() < 20:
                continue
            mdl = fit_offset(d2.loc[trm, feats].to_numpy(float), d2.loc[trm, "y"].to_numpy(float),
                             logit_p(d2.loc[trm, "p_market"].to_numpy(float)), l2=25.0)
            p_pred.loc[d2.index[tem]] = predict_offset(mdl, d2.loc[tem, feats].to_numpy(float),
                                                       logit_p(d2.loc[tem, "p_market"].to_numpy(float)))
        valid = te_mask & np.isfinite(p_pred.to_numpy(float))
        if valid.sum() < 30:
            continue
        sub = d2.loc[valid]
        pm = p_pred.loc[valid].to_numpy(float)
        pb = sub["p_market"].to_numpy(float)
        y = sub["y"].to_numpy(float)
        vals.append(float(np.mean((pb - y) ** 2 - (pm - y) ** 2)))
    if not vals:
        return {"real_dBrier": real_dBrier, "placebo_dBrier": [], "placebo_mean": None,
                "placebo_p95": None, "real_beats_placebo_p95": None}
    return {"real_dBrier": real_dBrier, "placebo_dBrier": vals,
            "placebo_mean": float(np.mean(vals)), "placebo_p95": float(np.percentile(vals, 95)),
            "real_beats_placebo_p95": bool(real_dBrier is not None and real_dBrier > np.percentile(vals, 95))}


# ===========================================================================
# MAKER FILL-CONDITIONAL SIMULATION (shadow_sim.parquet)
# ===========================================================================
def run_maker_sim(winner_pred_by_ticker=None):
    log("maker fill-conditional simulation on shadow_sim.parquet (diagnostic)")
    result = {"available": False, "note": "shadow_sim.parquet missing", "cells": [], "tests": []}
    if not os.path.exists(SHADOW):
        return result
    sys.path.insert(0, HERE)
    import maker_fill_simulator as mfs
    sh = mfs.standardize_shadow_cache(SHADOW)
    if winner_pred_by_ticker is not None:
        sh["model_p"] = sh["ticker"].map(winner_pred_by_ticker).fillna(sh.get("model_p"))
    ac = sh[sh["ask_crosses_bid_pretip"] == 1] if "ask_crosses_bid_pretip" in sh.columns else sh.iloc[0:0]
    cells = []
    tests = []
    series_list = sorted(sh["series"].dropna().unique().tolist())
    combos = [(s, sd) for s in series_list for sd in ("yes", "no")] + [("ALL", "yes"), ("ALL", "no")]
    for si, (series, side) in enumerate(combos):
        if series == "ALL":
            sub = sh[sh["side"].astype(str).str.lower() == side].copy()
        else:
            sub = sh[(sh["series"] == series) & (sh["side"].astype(str).str.lower() == side)].copy()
        if len(sub) < 10:
            continue
        for variant, limcol, filcol in [("bid", "L_bid", "fill_bid"), ("bid+1c", "L_1c", "fill_1c")]:
            try:
                st = mfs.cell_stats(sub, limcol, filcol, B=B_BOOT, seed=SEED + 7000 + 100 * si)
            except Exception:
                continue
            if st is None:
                continue
            pt = st["point"]
            cg = st.get("ci_gid", {}) or {}
            cd = st.get("ci_date", {}) or {}
            rec = {
                "cell": f"{series}_{side}_{variant}", "series": series, "side": side, "variant": variant,
                "n": pt.get("n"), "n_fill": pt.get("n_fill"), "fill_rate": pt.get("fill_rate"),
                "adverse_vs_all": pt.get("adverse_vs_all"), "roi_fill_ceil": pt.get("roi_fill_ceil"),
                "n_games": pt.get("n_games"), "n_dates": pt.get("n_dates"),
                "ci_roi_gid": cg.get("roi_fill_ceil"), "ci_roi_date": cd.get("roi_fill_ceil"),
                "pass_dates_15": bool((pt.get("n_dates") or 0) >= 15),
            }
            cells.append(rec)
            tests.append({"family": "maker_roi", "panel": "MAKER", "cell": rec["cell"], "metric": "roi",
                          "n": rec.get("n"), "n_dates": rec.get("n_dates"),
                          "delta": rec.get("roi_fill_ceil"), "ci_gid": rec.get("ci_roi_gid"),
                          "ci_date": rec.get("ci_roi_date"), "p_value": None, "p_gid": None})
    result.update({
        "available": True, "n_rows": int(len(sh)), "n_games": int(sh["gid"].nunique()),
        "n_dates": int(sh["slate_date"].nunique()),
        "dates": sorted(sh["slate_date"].astype(str).unique().tolist()),
        "ask_crosses_bid_rows": int(len(ac)),
        "ask_crosses_bid_hit_rate": float(ac["hit"].mean()) if len(ac) else None,
        "ask_crosses_bid_mean_ask": float(ac["ask"].mean()) if len(ac) else None,
        "E_y_given_ask_crosses_bid_pretip": float(ac["hit"].mean()) if len(ac) else None,
        "cells": cells, "tests": tests,
        "note": f"shadow_sim covers {sh['slate_date'].nunique()} ET dates (<15 required); maker gate cannot qualify",
    })
    if cells:
        log("maker cells: " + "; ".join([f"{c['cell']} n={c['n']} fill={c['fill_rate']} "
                                         f"AS={c['adverse_vs_all']} roi={c['roi_fill_ceil']}"
                                         for c in cells[:8]]))
    return result


# ===========================================================================
# FROZEN EVALUATOR + BLIND RECOMPUTE
# ===========================================================================
def run_frozen_verification(f3, winner_pred, variant_id):
    log("frozen_evaluator + blind_recompute on primary F3 predictions")
    preds_path = os.path.join(WORK, "f3_preds_tmp.csv")
    eval_path = os.path.join(WORK, "f3_eval_tmp.json")
    claimed_path = os.path.join(WORK, "f3_claimed_tmp.json")
    out = pd.DataFrame({
        "ticker": f3["ticker"].astype(str).to_numpy(),
        "gid": f3["gid_cluster"].astype(str).to_numpy(),
        "date": f3["date"].astype(str).to_numpy(),
        "outcome": f3["hit"].astype(float).to_numpy(),
        "p_market": np.clip(f3["mid"].astype(float).to_numpy(), 1e-5, 1 - 1e-5),
        "p_model": np.clip(np.asarray(winner_pred, float), 1e-5, 1 - 1e-5),
    })
    out = out[np.isfinite(out["p_model"])].copy()
    out.to_csv(preds_path, index=False)
    frozen = {"ran": False}
    blind = {"ran": False}
    try:
        cmd = [sys.executable, FROZEN_EVAL, "eval", "--preds", preds_path,
               "--study-id", "FBQ-733", "--variant-id", variant_id,
               "--family", "fbq733_custom_composites", "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", eval_path]
        r = subprocess.run(cmd, capture_output=True, text=True)
        frozen["ran"] = (r.returncode == 0)
        frozen["returncode"] = r.returncode
        frozen["stderr_tail"] = r.stderr[-500:]
        if os.path.exists(eval_path):
            with open(eval_path) as fh:
                ej = json.load(fh)
            met = ej.get("metrics", ej) if isinstance(ej, dict) else {}
            frozen["metrics"] = met
            claimed = {"n": met.get("n"), "brier": met.get("brier"),
                       "log_loss": met.get("log_loss"), "roi_post_fee": met.get("roi_post_fee")}
            with open(claimed_path, "w") as fh:
                json.dump(claimed, fh, indent=2)
            cmd2 = [sys.executable, BLIND, "--preds", preds_path, "--claimed", claimed_path,
                    "--tol", "0.01", "--min-n", "40", "--liquidity", "taker",
                    "--fee-series", "standard", "--json"]
            r2 = subprocess.run(cmd2, capture_output=True, text=True)
            blind["ran"] = True
            blind["returncode"] = r2.returncode
            blind["stdout_tail"] = r2.stdout[-3000:]
            blind["stderr_tail"] = r2.stderr[-500:]
            try:
                blind["parsed"] = json.loads(r2.stdout)
            except Exception:
                pass
        else:
            frozen["stdout_tail"] = r.stdout[-1000:]
    finally:
        for p in [preds_path, eval_path, claimed_path]:
            try:
                if os.path.exists(p):
                    os.remove(p)
            except Exception:
                pass
    log(f"frozen ran={frozen['ran']} blind ran={blind['ran']} rc={blind.get('returncode')}")
    return {"frozen": frozen, "blind": blind,
            "tmp_files_deleted": not any(os.path.exists(os.path.join(WORK, f)) for f in
                                         ["f3_preds_tmp.csv", "f3_eval_tmp.json", "f3_claimed_tmp.json"])}


# ===========================================================================
# MAIN
# ===========================================================================
def main():
    log("FBQ-733 build + walk-forward evaluation")
    USE_CACHE = os.environ.get("FBQ733_CACHE") == "1"
    con = duckdb.connect()
    cov = coverage_audit(con)
    log(f"coverage gate={cov['full_f3_coverage_gate']} dates={cov['et_dates']} legs={cov['legs']} "
        f"settled={cov['settled_results']}")

    panel_names = ["nba_hist", "nhl_hist", "nfl_props", "nfl_team_hist", "ncaab_hist",
                   "nba_f3", "nhl_f3", "ncaab_f3", "nfl_f3"]
    cached = USE_CACHE and all(os.path.exists(os.path.join(WORK, f"panel_{n}.pkl")) for n in panel_names)
    if cached:
        log("using cached panels from _fbq733_work")
        nba_hist = pd.read_pickle(os.path.join(WORK, "panel_nba_hist.pkl"))
        nhl_hist = pd.read_pickle(os.path.join(WORK, "panel_nhl_hist.pkl"))
        nfl_props = pd.read_pickle(os.path.join(WORK, "panel_nfl_props.pkl"))
        nfl_team_hist = pd.read_pickle(os.path.join(WORK, "panel_nfl_team_hist.pkl"))
        ncaab_hist = pd.read_pickle(os.path.join(WORK, "panel_ncaab_hist.pkl"))
        nba_f3 = pd.read_pickle(os.path.join(WORK, "panel_nba_f3.pkl"))
        nhl_f3 = pd.read_pickle(os.path.join(WORK, "panel_nhl_f3.pkl"))
        ncaab_f3 = pd.read_pickle(os.path.join(WORK, "panel_ncaab_f3.pkl"))
        nfl_f3 = pd.read_pickle(os.path.join(WORK, "panel_nfl_f3.pkl"))
    else:
        nba_hist, nba_tg_feat, nba_pf = build_nba_hist()
        _save_panel("nba_hist", nba_hist)
        nba_pl27, nba_tm27, nba_dnp27, nba_bx27 = build_nba_box_2027()
        nhl_pid_name, nhl_pid_team, nhl_pid_dob = load_nhl_rosters()
        nhl_played = build_nhl_player_features()
        nhl_tg = build_nhl_team_history(nhl_played)
        nhl_hist = build_nhl_hist(nhl_played, build_nhl_team_history(nhl_played), nhl_pid_dob)
        _save_panel("nhl_hist", nhl_hist)
        nfl_played = build_nfl_player_features()
        nfl_snaps = nfl_snap_concentration()
        nfl_games = pd.read_csv(NFL_GAMES)
        nfl_tg = build_nfl_team_history(nfl_games, nfl_snaps)
        nfl_props = build_nfl_props_hist(nfl_played, nfl_tg)
        _save_panel("nfl_props", nfl_props)
        nfl_team_hist = build_nfl_team_hist(nfl_games, nfl_snaps, _nfl_team_game_feats(nfl_tg, nfl_snaps))
        _save_panel("nfl_team_hist", nfl_team_hist)
        tb_all = ncaab_team_games([2023, 2024, 2025, 2026, 2027])
        ncaab_hist = build_ncaab_team_hist(tb_all)
        _save_panel("ncaab_hist", ncaab_hist)
        tb27 = tb_all[tb_all["season"] == 2027].copy()
        res_map = load_results_map()
        f3q = load_f3_quotes(con, res_map)
        nba_f3 = build_nba_f3_panel(f3q, nba_pl27, nba_tm27, nba_dnp27)
        _save_panel("nba_f3", nba_f3)
        nhl_f3 = build_nhl_f3_panel(f3q, nhl_played, nhl_tg, nhl_pid_name)
        _save_panel("nhl_f3", nhl_f3)
        ncaab_f3 = build_ncaab_f3_panel(f3q, tb27)
        _save_panel("ncaab_f3", ncaab_f3)
        nfl_f3 = build_nfl_f3_panel(f3q, nfl_games)
        _save_panel("nfl_f3", nfl_f3)
        for nm, df in [("nba_hist", nba_hist), ("nhl_hist", nhl_hist), ("nfl_props", nfl_props),
                       ("nfl_team_hist", nfl_team_hist), ("ncaab_hist", ncaab_hist),
                       ("nba_f3", nba_f3), ("nhl_f3", nhl_f3), ("ncaab_f3", ncaab_f3), ("nfl_f3", nfl_f3)]:
            _save_panel(nm, df)

    log("panel row counts: " + json.dumps({
        "nba_hist": int(len(nba_hist)), "nhl_hist": int(len(nhl_hist)), "nfl_props": int(len(nfl_props)),
        "nfl_team_hist": int(len(nfl_team_hist)), "ncaab_hist": int(len(ncaab_hist)),
        "nba_f3": int(len(nba_f3)), "nhl_f3": int(len(nhl_f3)),
        "ncaab_f3": int(len(ncaab_f3)), "nfl_f3": int(len(nfl_f3))}))

    hist_panels = {"NBA_PROPS": nba_hist, "NHL_PROPS": nhl_hist, "NFL_PROPS": nfl_props,
                   "NCAAB_TEAM": ncaab_hist, "NFL_TEAM": nfl_team_hist}
    f3_panels = {"NBA_F3_PROPS": nba_f3, "NHL_F3_PROPS": nhl_f3,
                 "NCAAB_F3_TEAM": ncaab_f3, "NFL_F3_TEAM": nfl_f3}

    formal = []
    all_preds = []
    hist_results = {}
    for pi, (pname, pdf) in enumerate(hist_panels.items()):
        hist_results[pname] = run_hist_panel(pname, pdf, formal, all_preds, SEED + 1000 + pi * 10000)

    f3_score_store = {}
    f3_roi_store = {}
    f3_preds_store = {}
    for pi, (pname, f3df) in enumerate(f3_panels.items()):
        hist_key = {"NBA_F3_PROPS": "NBA_PROPS", "NHL_F3_PROPS": "NHL_PROPS",
                    "NCAAB_F3_TEAM": "NCAAB_TEAM", "NFL_F3_TEAM": "NFL_TEAM"}[pname]
        res = eval_f3_panel(pname, f3df, hist_panels[hist_key], formal,
                            f3_score_store, f3_roi_store, all_preds)
        f3_preds_store[pname] = res.get("preds", {}).get("M_JOINT")

    # maker simulation
    maker = run_maker_sim(None)
    for t in maker.get("tests", []):
        formal.append(t)

    # multiplicity correction (global across all formal tests)
    pvals = [t.get("p_value") for t in formal]
    qs = bh_q(pvals)
    hs = holm_adj(pvals)
    for t, qv, hv in zip(formal, qs, hs):
        t["q_bh"] = float(qv)
        t["p_holm"] = float(hv)
        ci = t.get("ci_date")
        ci_ok = bool(ci and ci[0] is not None and ci[0] > 0)
        d_ok = bool((t.get("delta") or 0) > 0)
        if t["family"] in ("hist_score", "f3_score"):
            ll_ok = bool((t.get("dLogLoss_improve") or 0) > 0)
        else:
            ll_ok = True
        t["pass_bh"] = bool(qv <= 0.05 and d_ok and ci_ok and ll_ok)
        t["pass_holm"] = bool(hv <= 0.05 and d_ok and ci_ok and ll_ok)
    formal_summary = {
        "n": len(formal),
        "pass_bh": int(sum(1 for t in formal if t["pass_bh"])),
        "pass_holm": int(sum(1 for t in formal if t["pass_holm"])),
        "by_family": {fam: int(sum(1 for t in formal if t["family"] == fam))
                      for fam in sorted(set(t["family"] for t in formal))},
    }
    log(f"formal tests={formal_summary['n']} bh_pass={formal_summary['pass_bh']} "
        f"holm_pass={formal_summary['pass_holm']}")

    def find_formal(family, **kw):
        for t in formal:
            if t.get("family") != family:
                continue
            if all(t.get(k) == v for k, v in kw.items()):
                return t
        return None

    # gates per individual composite
    promo = {}
    for mname, cname in COMPOSITES.items():
        hist_ok = []
        for p in PANELS_HIST:
            f1 = find_formal("hist_score", panel=p, fold="F1", model=mname, market="ALL")
            f2 = find_formal("hist_score", panel=p, fold="F2", model=mname, market="ALL")
            ok = bool(f1 and f2 and f1["pass_holm"] and f2["pass_holm"] and
                      f1["delta"] > 0 and f2["delta"] > 0)
            if ok:
                hist_ok.append(p)
        f3_ok = []
        roi_ok = []
        for fp in PANELS_F3:
            fr = find_formal("f3_score", panel=fp, model=mname, market="ALL")
            ok = bool(fr and fr["pass_holm"] and fr["delta"] > 0 and (fr.get("n_dates") or 0) >= 15)
            if ok:
                f3_ok.append(fp)
            cells = [t for t in formal if t["family"] == "f3_roi" and t.get("panel") == fp and
                     t.get("model") == mname]
            ro = [t for t in cells if t.get("pass_holm") and (t.get("n") or 0) >= 50 and
                  (t.get("n_dates") or 0) >= 15]
            if ro:
                roi_ok.append(fp)
        edge_panels = [p for p in hist_ok if HIST_TO_F3.get(p) in f3_ok and HIST_TO_F3.get(p) in roi_ok]
        fix_panels = [p for p in hist_ok if HIST_TO_F3.get(p) in f3_ok and p not in edge_panels]
        promo[mname] = {
            "composite": cname, "hist_pass_panels": hist_ok, "f3_pass_panels": f3_ok,
            "f3_roi_pass_panels": roi_ok, "edge_panels": edge_panels, "fix_panels": fix_panels,
            "EDGE": bool(edge_panels and cov["full_f3_coverage_gate"]),
            "DEPLOYABLE_FIX": bool((not edge_panels) and fix_panels and cov["full_f3_coverage_gate"]),
        }
    any_edge = any(v["EDGE"] for v in promo.values())
    any_fix = any(v["DEPLOYABLE_FIX"] for v in promo.values())
    if not cov["full_f3_coverage_gate"]:
        verdict = "NO EDGE"; edge = False
    elif any_edge:
        verdict = "EDGE"; edge = True
    elif any_fix:
        verdict = "DEPLOYABLE FIX"; edge = False
    else:
        verdict = "NO EDGE"; edge = False

    # descriptive OOS residual deciles and F3 composite dispersion
    mech = {}
    for pname, pdf in hist_panels.items():
        rows = [r for r in hist_results[pname] if r["model"] == "M_JOINT" and r["market"] == "ALL"]
        if not rows:
            continue
        folds = {r["fold"]: r for r in rows}
        # reconstruct OOS test rows for F1+F2 to compute residual deciles
        parts = []
        for fold, tr_s, te_s in HIST_FOLDS[pname]:
            sub = pdf[pdf["season_i"].isin(te_s)].copy()
            sub["resid"] = sub["y"] - sub["p_market"]
            parts.append(sub)
        oos = pd.concat(parts, ignore_index=True)
        ent = {}
        for c in ["osi", "fdd", "sttr", "dim", "cr1", "cr2", "cr3"]:
            v = pd.to_numeric(oos[c], errors="coerce")
            if v.notna().sum() < 100:
                continue
            q10, q90 = np.nanquantile(v, [0.1, 0.9])
            r_lo = float(oos.loc[(v <= q10), "resid"].mean())
            r_hi = float(oos.loc[(v >= q90), "resid"].mean())
            ent[c] = {"top_decile_resid": r_hi, "bottom_decile_resid": r_lo, "diff": r_hi - r_lo}
        mech[pname] = ent
    f3_disp = {}
    for pname, f3df in f3_panels.items():
        if len(f3df) == 0:
            continue
        f3_disp[pname] = {}
        for c in ["osi", "fdd", "sttr", "dim", "cr1", "cr2", "cr3"]:
            v = pd.to_numeric(f3df[c], errors="coerce")
            f3_disp[pname][c] = {"std": float(v.std()), "p10": float(v.quantile(0.1)),
                                 "p50": float(v.median()), "p90": float(v.quantile(0.9))}

    # placebo (strongest counterargument: market already prices these; lift is noise)
    placebo = {}
    for pname, pdf in hist_panels.items():
        f2 = find_formal("hist_score", panel=pname, fold="F2", model="M_JOINT", market="ALL")
        real = f2["delta"] if f2 else None
        placebo[pname] = placebo_f2(pname, pdf, real)

    # frozen verification on primary F3 panel (NBA props M_JOINT)
    frozen = {"frozen": {"ran": False}, "blind": {"ran": False}, "tmp_files_deleted": True}
    if len(nba_f3) > 0 and f3_preds_store.get("NBA_F3_PROPS") is not None:
        f3p = nba_f3.reset_index(drop=True).copy()
        pp = f3_preds_store["NBA_F3_PROPS"]
        okp = np.isfinite(pp)
        frozen = run_frozen_verification(f3p.loc[okp].reset_index(drop=True), pp[okp],
                                         "F3_NBA_PROPS_M_JOINT_ALL_YES")

    # preds CSV (written; deleted if not EDGE/DEPLOYABLE FIX per disk hygiene)
    preds_written = False
    if all_preds:
        try:
            pr = pd.concat(all_preds, ignore_index=True)
            pr = pr[["date", "gid", "p_model", "p_market", "outcome", "sport", "fold", "model"]]
            pr.to_csv(PREDS_CSV, index=False)
            preds_written = True
        except Exception as e:
            log(f"preds csv write failed: {e}")
    preds_deleted = False
    if verdict not in ("EDGE", "DEPLOYABLE FIX"):
        for p in [PREDS_CSV]:
            try:
                if os.path.exists(p):
                    os.remove(p)
                    preds_deleted = True
            except Exception:
                pass

    guardrails = {
        "translated_main_fair_rows_used": 0,
        "fs_parlay_legs_rows_used": 0,
        "real_vig_consensus_only": True,
        "et_slate_date_joins": True,
        "utc_date_slicing_used": False,
        "nov28_29_excluded": True,
        "sqlite_opened": False,
        "shadow_sim_parquet_used": True,
        "maker_dates": maker.get("n_dates"),
        "f3_global_coverage_gate": cov["full_f3_coverage_gate"],
        "exact_ceil_fee": "ceil(7*p*(1-p))/100",
        "spread_max": 0.05,
        "dnp_scalar_void_excluded": True,
    }
    gates = {
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": bool(verdict == "DEPLOYABLE FIX"),
        "f3_coverage_gate": cov["full_f3_coverage_gate"],
        "maker_gate_pass": bool(maker.get("available") and (maker.get("n_dates") or 0) >= 15),
        "composites": promo,
        "nfl_f3_note": "results.jsonl contains 0 settled KXNFL tickers -> NFL_F3_TEAM not testable",
    }

    res = {
        "study": STUDY,
        "generated_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script": STEM + ".py",
        "config": {"seed": SEED, "B_boot": B_BOOT, "taker_fee": TAKER, "edge_min": EDGE_MIN,
                   "nov_excl": sorted(NOV_EXCL),
                   "folds": {k: v for k, v in HIST_FOLDS.items()}},
        "global_coverage": cov,
        "guardrails": guardrails,
        "panel_coverage": {
            "NBA_PROPS": {"rows": int(len(nba_hist)), "seasons": nba_hist["season_i"].value_counts().sort_index().to_dict()},
            "NHL_PROPS": {"rows": int(len(nhl_hist)), "seasons": nhl_hist["season_i"].value_counts().sort_index().to_dict()},
            "NFL_PROPS": {"rows": int(len(nfl_props)), "seasons": nfl_props["season_i"].value_counts().sort_index().to_dict()},
            "NCAAB_TEAM": {"rows": int(len(ncaab_hist)), "seasons": ncaab_hist["season_i"].value_counts().sort_index().to_dict()},
            "NFL_TEAM": {"rows": int(len(nfl_team_hist)), "seasons": nfl_team_hist["season_i"].value_counts().sort_index().to_dict()},
            "NBA_F3_PROPS": {"rows": int(len(nba_f3)), "dates": int(nba_f3["date"].nunique()) if len(nba_f3) else 0,
                             "markets": nba_f3["market"].value_counts().to_dict() if len(nba_f3) else {}},
            "NHL_F3_PROPS": {"rows": int(len(nhl_f3)), "dates": int(nhl_f3["date"].nunique()) if len(nhl_f3) else 0,
                             "markets": nhl_f3["market"].value_counts().to_dict() if len(nhl_f3) else {}},
            "NCAAB_F3_TEAM": {"rows": int(len(ncaab_f3)), "dates": int(ncaab_f3["date"].nunique()) if len(ncaab_f3) else 0,
                              "markets": ncaab_f3["market"].value_counts().to_dict() if len(ncaab_f3) else {}},
            "NFL_F3_TEAM": {"rows": int(len(nfl_f3)), "dates": int(nfl_f3["date"].nunique()) if len(nfl_f3) else 0},
        },
        "hist_results": hist_results,
        "f3_score": f3_score_store,
        "f3_roi": f3_roi_store,
        "maker": maker,
        "formal": formal,
        "formal_summary": formal_summary,
        "gates": gates,
        "mechanism_diagnostics": mech,
        "f3_composite_dispersion": f3_disp,
        "placebo_counterargument": placebo,
        "frozen": frozen,
        "preds_csv_written": preds_written,
        "preds_csv_deleted": preds_deleted,
        "verdict": verdict,
        "artifacts": {"script": STEM + ".py", "report": STEM + ".md", "metrics": STEM + ".json"},
    }
    res_clean = clean(res)

    def target_or_versioned(base):
        try:
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", base],
                               capture_output=True, text=True)
            if r.returncode == 0:
                b, e = os.path.splitext(base)
                return b + "_v2" + e
        except Exception:
            pass
        return base
    out_json = target_or_versioned(OUT_JSON)
    out_md = target_or_versioned(OUT_MD)
    with open(out_json, "w") as fh:
        json.dump(res_clean, fh, indent=2)

    # ---------------- markdown report ----------------
    L = []
    A = L.append
    A(f"# FBQ-733 — Blaine Custom Composite Stats (t3016u): OSI, FDD, STTR & DIM Cross-Sport Walk-Forward Test")
    A("")
    A(f"Generated: {res['generated_at']} | Verdict: **{verdict}** (EDGE={edge}) | B={B_BOOT} clustered bootstrap")
    A("")
    A("Research only. Zero live wiring, zero bets/orders/APIs/secrets; no SQLite opened (derived parquet/pkl/json only). "
      "CoS-064 guardrails: real-vig consensus / real Kalshi asks only (`translated_main_fair` rows used=0), ET `slate_date` joins everywhere, "
      "full F3 coverage gate, `spread<=0.05`, DNP/scalar-void excluded, exact Kalshi ceil fee `ceil(7*p*(1-p))/100`, "
      "maker simulation uses fill-conditional adverse selection (`shadow_sim.parquet`).")
    A("")
    A("## 1. Composite definitions (strictly causal, point-in-time rolling)")
    A("- **OSI (Opportunity Stability Index)** = `minutes_floor * role_consistency / (1 + foul_risk + blowout_pull_risk)`; floor = prior-window mean minus 0.5 SD of minutes/TOI/snap share; role_consistency = 1/(1+CV); NBA/NCAAB minutes + foul rate, NHL TOI + low-TOI rate, NFL snap share + spread blowout risk.")
    A("- **FDD (Fatigue & Disruption Debt)** = prior 10-day load (games/minutes/snaps) + travel + timezone + B2B/3-in-4 + altitude, multiplied by age factor (actual age NBA/NHL, roster age NCAAB, experience proxy NFL).")
    A("- **STTR (Skew & Tail-Trap Ratio)** = `(prior_mean - prior_median) / typical_error`, typical_error = prior SD of the relevant stat (points/rebounds/assists/threes or points/SOG or rec/rec-yards/rush-yards or team total/margin).")
    A("- **DIM (Desperation & Incentive Multiplier)** = playoff_race_swing (causal prior standings rank vs cutoff, games remaining) + draft_pick_ownership (late-season low-rank tank proxy) + contract_incentive_proxy (rotation insecurity × experience).")
    A("- **Creative t2735u candidates:** `cr1 = OSI/(1+FDD)` (stability under fatigue), `cr2 = STTR*DIM` (tail-trap under desperation), `cr3` = sport-specific blowout-pull/role-insecurity interaction (NBA: prior blowout rate × (1-pct_min24); NHL: low-TOI rate × B2B; NFL: low-snap rate × short rest; NCAAB: prior blowout rate × (1-role consistency)).")
    A("- **Models:** ablation offset logistic regressions M_OSI / M_FDD / M_STTR / M_DIM, joint M_JOINT (all 4), M_CREATIVE (+cr1..cr3), and LightGBM joint GBDT models M_GBDT_JOINT / M_GBDT_CRE. All fits anchored on logit(market probability); chronological expanding folds only.")
    A("")
    A("## 2. Data, coverage and guardrails")
    A(f"- Global quote_time_log audit: files={cov['quote_files']}, pregame rows={cov['rows']:,}, unique legs={cov['legs']:,}, "
      f"ET dates={cov['et_dates']} ({cov['min_et']}..{cov['max_et']}); results.jsonl rows={cov['results_rows']:,}, "
      f"settled={cov['settled_results']:,}; full F3 coverage gate={cov['full_f3_coverage_gate']} (>=15 ET dates, >=23k legs/settled); "
      f"Nov 28-29 excluded; UTC timestamps converted to America/New_York ET; `translated_main_fair` rows used=0.")
    for pname in PANELS_HIST:
        pc = res["panel_coverage"][pname]
        A(f"- **{pname}** historical OOS panel: rows={pc['rows']:,}, seasons={pc['seasons']}.")
    for pname in PANELS_F3:
        pc = res["panel_coverage"][pname]
        A(f"- **{pname}** Dec-2026 real Kalshi ask panel: rows={pc['rows']:,}, ET dates={pc['dates']}, markets={pc.get('markets', {})}.")
    A("- NFL F3 note: `results.jsonl` has 0 settled KXNFL tickers in Dec-2026, so NFL F3 team markets cannot be scored (not testable; fail-closed for that panel).")
    A("")
    A("## 3. Historical OOS walk-forward (F1/F2) — pooled ALL-market cells")
    A("| Panel | Fold | Model | n | dBrier_improve | CI_date | dLogLoss_improve | q_BH | p_Holm | pass_BH |")
    A("|---|---|---|---:|---:|---|---:|---:|---:|---|")
    def fmt_ci(ci):
        if not ci or ci[0] is None:
            return "NA"
        return f"[{ci[0]:.5f}, {ci[1]:.5f}]"
    for pname in PANELS_HIST:
        for r in hist_results[pname]:
            if r["market"] != "ALL":
                continue
            if r["model"] not in ("M_OSI", "M_FDD", "M_STTR", "M_DIM", "M_JOINT", "M_CREATIVE",
                                  "M_GBDT_JOINT", "M_GBDT_CRE"):
                continue
            ft = find_formal("hist_score", panel=pname, fold=r["fold"], model=r["model"], market="ALL")
            qv = ft["q_bh"] if ft else None
            pv = ft["p_holm"] if ft else None
            pb_ = ft["pass_bh"] if ft else None
            A(f"| {pname} | {r['fold']} | {r['model']} | {r['n']} | {r['dBrier_improve']:+.5f} | "
              f"{fmt_ci(r['ci_improve_date'])} | {r['dLogLoss_improve']:+.5f} | "
              f"{(qv if qv is not None else float('nan')):.3f} | "
              f"{(pv if pv is not None else float('nan')):.3f} | {pb_} |")
    A("")
    A("- Historical ROI (taker ceil fee on real reference-side ask: NBA consensus ask po, NHL/NFL real-vig book_contract over implied, NCAAB closing consensus ask) cells are included in the formal multiplicity table (families `hist_roi`, cells: all, ask_35_70, main_35_70, alt_35_70, alt).")
    A("")
    A("## 4. F3 zero-refit Dec-2026 real Kalshi asks/mids")
    for pname in PANELS_F3:
        rows = f3_score_store.get(pname, [])
        if not rows:
            A(f"- **{pname}**: no settled quotes -> not testable.")
            continue
        A(f"### {pname}")
        A("| Market | Model | n | dates | dBrier_improve vs mid | CI_date | dLogLoss_improve | q_BH | p_Holm |")
        A("|---|---|---:|---:|---:|---|---:|---:|---:|")
        for r in rows:
            if r["market"] != "ALL" and r["model"] not in ("M_OSI", "M_FDD", "M_STTR", "M_DIM", "M_JOINT", "M_CREATIVE"):
                continue
            if r["model"] in ("M_GBDT_JOINT", "M_GBDT_CRE") and r["market"] != "ALL":
                continue
            ft = find_formal("f3_score", panel=pname, model=r["model"], market=r["market"])
            qv = ft["q_bh"] if ft else None
            pv = ft["p_holm"] if ft else None
            A(f"| {r['market']} | {r['model']} | {r['n']} | {r['n_dates']} | {r['dBrier_improve']:+.5f} | "
              f"{fmt_ci(r['ci_improve_date'])} | {r['dLogLoss_improve']:+.5f} | "
              f"{(qv if qv is not None else float('nan')):.3f} | "
              f"{(pv if pv is not None else float('nan')):.3f} |")
        A("")
        roi_d = f3_roi_store.get(pname, {})
        A("| Model | ROI cell | n | dates | hit | avg_ask | ROI_net_fee | CI_date | q_BH |")
        A("|---|---|---:|---:|---:|---:|---:|---|---:|")
        for mname in ["M_OSI", "M_FDD", "M_STTR", "M_DIM", "M_JOINT", "M_CREATIVE"]:
            for ck, rec in roi_d.get(mname, {}).items():
                if ck not in ("all_valid", "ask_35_70", "main_35_70", "alt_35_70", "low_yes_alt",
                              "high_no_alt", "model_edge_pos", "edge_35_70"):
                    continue
                ft = find_formal("f3_roi", panel=pname, model=mname, cell=ck)
                qv = ft["q_bh"] if ft else None
                A(f"| {mname} | {ck} | {rec['n']} | {rec['n_dates']} | {rec['hit_rate']:.4f} | "
                  f"{rec['avg_ask']:.4f} | {rec['roi_net_fee']:+.4f} | {fmt_ci(rec['roi_ci_date'])} | "
                  f"{(qv if qv is not None else float('nan')):.3f} |")
        A("")
    A("## 5. Maker fill-conditional adverse-selection simulation (shadow_sim.parquet)")
    if maker.get("available"):
        A(f"- shadow_sim rows={maker['n_rows']}, games={maker['n_games']}, ET dates={maker['n_dates']} (<15 required -> diagnostic only; maker gate cannot qualify).")
        A(f"- Ask-crosses-bid pre-tip rows={maker['ask_crosses_bid_rows']}, E[y | ask_crosses_bid_pretip]={maker.get('E_y_given_ask_crosses_bid_pretip')}, mean ask={maker.get('ask_crosses_bid_mean_ask')}.")
        A("| Cell | n | fill_rate | adverse_vs_all | ROI_fill_ceil | dates | pass_15 |")
        A("|---|---:|---:|---:|---:|---:|---|")
        for c in maker["cells"]:
            A(f"| {c['cell']} | {c['n']} | {c['fill_rate']} | {c['adverse_vs_all']} | "
              f"{c['roi_fill_ceil']} | {c['n_dates']} | {c['pass_dates_15']} |")
    else:
        A(f"- {maker.get('note')}")
    A("")
    A("## 6. Strongest counterargument tested head-on")
    A("- **Counterargument:** market close / Kalshi mid already prices all public box-score, rest, travel and standings information; any apparent composite lift is noise or overfitting to the training seasons, and the expensive December slate makes the seasonal DIM near-constant.")
    A("- **Tests:** (1) offset logistic anchored on market logit (incremental, not replacement); (2) two chronological folds with zero gid overlap; (3) within-market feature-permutation placebo on F2 (5 permutations, M_JOINT) checking whether the real OOS dBrier beats the 95th percentile of the placebo distribution; (4) exact taker ceil-fee ROI on real asks; (5) F3 composite dispersion diagnostics (DIM variance in December).")
    for pname, pv in placebo.items():
        A(f"- Placebo {pname} F2 M_JOINT: real_dBrier={pv.get('real_dBrier')}, placebo_mean={pv.get('placebo_mean')}, placebo_p95={pv.get('placebo_p95')}, real_beats_placebo_p95={pv.get('real_beats_placebo_p95')}.")
    A(f"- F3 composite dispersion: {json.dumps(clean(f3_disp))[:1500]}")
    A("- OOS residual decile diagnostics (top-minus-bottom decile mean of y - p_market): " +
      json.dumps(clean({k: {c: round(v['diff'], 5) for c, v in d.items()} for k, d in mech.items()})))
    A("")
    A("## 7. Multiplicity, verification and gates")
    A(f"- Formal tests: {formal_summary['n']}; BH q<=0.05 pass={formal_summary['pass_bh']}; Holm pass={formal_summary['pass_holm']}; by family={formal_summary['by_family']}.")
    A(f"- Per-composite gates: {json.dumps(clean(promo))}")
    A(f"- Gates: {json.dumps(clean(gates))}")
    fr = frozen["frozen"]
    bl = frozen["blind"]
    A(f"- Frozen evaluator (primary F3 NBA props M_JOINT): ran={fr.get('ran')}, n={fr.get('metrics', {}).get('n')}, "
      f"brier_model={fr.get('metrics', {}).get('brier')}, brier_market={fr.get('metrics', {}).get('brier_market')}, "
      f"roi_post_fee={fr.get('metrics', {}).get('roi_post_fee')}; blind_recompute ran={bl.get('ran')}, rc={bl.get('returncode')}; "
      f"tmp preds deleted={frozen['tmp_files_deleted']}; preds_csv written={preds_written}, deleted={preds_deleted}.")
    A("")
    A("## 8. Verdict")
    A(f"- **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={verdict == 'DEPLOYABLE FIX'}). " + (
        "At least one individual composite met the full promotion bar (historical OOS vs B1_market_close, zero-refit F3 vs Kalshi mid, positive post-fee ROI, clustered 95% CI > 0, BH/Holm q<=0.05)."
        if verdict == "EDGE" else
        "One or more composites improved calibration OOS with BH/Holm significance but no composite met the positive post-fee ROI bar." if verdict == "DEPLOYABLE FIX" else
        "No individual composite (OSI, FDD, STTR, DIM) improves OOS log-loss and beats both B1_market_close (F1/F2) and Kalshi mid/ask (F3) with game/date-clustered 95% CI > 0 and BH/Holm q<=0.05, and no real-ask cell has positive post-fee ROI with 95% CI > 0; fail-closed to NO EDGE."))
    A("")
    A("## 9. Artifacts and compliance")
    A(f"- Script: `research/freebuff_runs/{STEM}.py`")
    A(f"- Metrics: `research/freebuff_runs/{os.path.basename(out_json)}`")
    A(f"- Report: `research/freebuff_runs/{os.path.basename(out_md)}`")
    A(f"- OOS predictions CSV: `research/freebuff_runs/{STEM}_preds.csv` ({'retained' if not preds_deleted and preds_written else 'deleted per disk hygiene (verdict not EDGE/DEPLOYABLE FIX)'})")
    A("- Read-only derived inputs only; zero SQLite opened; no live wiring, bets, trading APIs, credential reads, recorder/daemon touching, or git push.")
    with open(out_md, "w") as fh:
        fh.write("\n".join(L))

    # ---------------- MASTER_FINDINGS append ----------------
    marker = f"<!-- FBQ-733 {STEM} -->"
    appended = False
    try:
        existing = ""
        if os.path.exists(MASTER):
            with open(MASTER, "r", errors="ignore") as fh:
                existing = fh.read()
        if marker not in existing:
            best_f3 = []
            for pname, rows in f3_score_store.items():
                for r in rows:
                    if r["model"] == "M_JOINT" and r["market"] == "ALL":
                        best_f3.append((pname, r))
            def fmt_best(lst):
                return "; ".join(f"{p}: n={r['n']} dBrier={r['dBrier_improve']:+.5f} CI={r['ci_improve_date']}"
                                 for p, r in lst[:4]) or "none"
            summary_lines = [
                marker,
                f"1. **FBQ-733 custom composites OSI/FDD/STTR/DIM (NBA/NHL/NFL/NCAAB, t3016u):** verdict=**{verdict}** (EDGE={edge}); formal tests={formal_summary['n']}, BH pass={formal_summary['pass_bh']}, Holm pass={formal_summary['pass_holm']}; per-composite gates={json.dumps(clean({k: {'hist': v['hist_pass_panels'], 'f3': v['f3_pass_panels'], 'roi': v['f3_roi_pass_panels']} for k, v in promo.items()}))}.",
                f"2. **OOS vs B1_market_close:** historical pooled-ALL F1/F2 M_JOINT per panel in `.json` hist_results; F3 M_JOINT pooled-ALL: {fmt_best(best_f3)}; B=2000 game/ET-date clustered bootstrap, exact ceil taker fee, spread<=0.05, DNP/scalar-void excluded.",
                f"3. **Coverage & guardrails:** quote_time_log ET dates={cov['et_dates']} legs={cov['legs']:,}, results settled={cov['settled_results']:,}, F3 coverage gate={cov['full_f3_coverage_gate']}; F3 panels NBA={len(nba_f3)} rows/{nba_f3['date'].nunique() if len(nba_f3) else 0} dates, NHL={len(nhl_f3)}/{nhl_f3['date'].nunique() if len(nhl_f3) else 0}, NCAAB={len(ncaab_f3)}/{ncaab_f3['date'].nunique() if len(ncaab_f3) else 0}, NFL=0 settled tickers; translated_main_fair used=0; ET joins; Nov28-29 excluded.",
                f"4. **Verdict:** {verdict} (fail-closed); maker shadow_sim dates={maker.get('n_dates')} (<15 diagnostic) E[y|ask_crosses_bid_pretip]={maker.get('E_y_given_ask_crosses_bid_pretip')}; strongest counterargument (market already prices composites; placebo/seasonality) tested via anchor-on-market offset, permutation placebo and exact-fee ROI.",
                f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `.json`, `.md`; frozen_evaluator ran={fr.get('ran')} blind_recompute ran={bl.get('ran')} tmp_deleted={frozen['tmp_files_deleted']}; preds_csv_deleted={preds_deleted}; zero SQLite writes/live/API/bets/secrets/commit/push.",
            ]
            with open(MASTER, "a") as fh:
                fh.write("\n" + "\n".join(summary_lines) + "\n")
            appended = True
    except Exception as e:
        log(f"master append failed: {e}")
    res_clean["master_append"] = {"appended": appended}
    with open(out_json, "w") as fh:
        json.dump(res_clean, fh, indent=2)

    # cleanup intermediate work panels (disk hygiene)
    try:
        for f in glob.glob(os.path.join(WORK, "panel_*.pkl")):
            os.remove(f)
    except Exception:
        pass
    log(f"DONE verdict={verdict} EDGE={edge} formal={formal_summary['n']} "
        f"bh_pass={formal_summary['pass_bh']} holm_pass={formal_summary['pass_holm']}")
    print(json.dumps(clean({
        "verdict": verdict, "EDGE": edge, "formal_summary": formal_summary,
        "coverage": cov, "promo": promo, "gates": gates,
        "frozen_ran": fr.get("ran"), "blind_rc": bl.get("returncode"),
        "maker_dates": maker.get("n_dates"), "placebo": placebo}), indent=2))


if __name__ == "__main__":
    main()
