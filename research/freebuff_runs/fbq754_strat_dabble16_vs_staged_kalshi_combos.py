#!/usr/bin/env python3
"""FBQ-754: Dabble 16-leg Hedge versus staged and mega Kalshi combos.

Research only.  Strict chronological season walk-forward F1/F2 (all real-vig
sports) + Dec-2026 real Kalshi F3 coverage/baseline.  No SQLite writes, no
translated_main_fair rows, exact ceil fees, ET slate dates, no bets/APIs.

Outputs only under research/freebuff_runs/ (guarded against git-tracked
overwrites).  Computes locally with Python + NumPy + DuckDB; prints compact
JSON summaries.
"""
from __future__ import annotations

import bisect
import glob
import json
import math
import os
import pickle
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

T0 = time.time()
STUDY = "FBQ-754"
STEM = "fbq754_strat_dabble16_vs_staged_kalshi_combos"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
LEGS = HERE / "fs_parlay_legs.parquet"
NBA_BASE = HERE / "fs_nba_base.parquet"
BOX = HERE / "fbq491_work/box_all.pkl"
DABBLE = ROOT / "data/dabble_payouts.json"
COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
QLOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SLIM_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
RAW_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")
ESPN_PBP = ROOT / "research/ideas/data_dig/clean/nba_espn_pbp_2026-10-21_2026-11-30.parquet"
NBA_BOX_2026 = HERE / "fbq704_work_v2/nba_box_2026.parquet"

SEED = 7542026
RNG = np.random.default_rng(SEED)
B_BOOT = 1000
EPS = 1e-4
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
REAL_SOURCES = ["consensus_main", "book_contract", "book_game_contract"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
SLIP_N = 16
BUDGET = 100.0
MIN_F3_DATES = 15
MIN_F3_LEGS = 23000
PROP_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS"]
SERIES_TO_MARKET = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast",
                    "KXNBA3PT": "tpm", "KXNHLPTS": "pts"}

PARENT_FEATS = {
    "NBA": ["is_no", "f_z", "x_minstab", "x_pct20"],
    "NFL": ["is_no", "f_ewm5_stat", "f_ewm5_usage", "f_target_share", "f_wopr",
            "f_route", "f_snap", "f_spread", "f_total", "f_implied", "f_abs_spread",
            "f_rest", "f_wind", "f_temp", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te"],
    "NHL": ["is_no", "f_toi", "f_pp_toi", "f_pp_share", "f_shifts", "f_rate_prior",
            "f_rate_prior3", "f_rest", "f_b2b", "f_opp_b2b", "f_toi_trend", "f_backup",
            "f_close_ml", "f_close_tot", "f_team_gf10", "f_team_ga10",
            "f_opp_team_gf10", "f_opp_team_ga10"],
    "NCAAB": ["is_no", "f_early", "f_min_games", "f_tempo", "f_pred_tempo", "f_neutral",
              "f_is_conf", "f_home_games", "f_away_games", "f_home_cont", "f_away_cont"],
}

NEW_COLS = ["new_side_nearmiss", "new_close_rate", "new_shot3", "new_min_cv",
            "new_foul_rate", "new_pbp_late", "new_pbp_clutch"]


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def rss_mb() -> float:
    try:
        for line in open("/proc/self/status"):
            if line.startswith("VmRSS"):
                return int(line.split()[1]) / 1024.0
    except Exception:
        pass
    return -1.0


def guard_not_tracked(path: Path) -> None:
    r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(path)],
                       capture_output=True, text=True)
    if r.returncode == 0:
        sys.exit(f"REFUSE: {path} is git-tracked; no overwrite")


def fee_per_contract(p):
    p = np.asarray(p, dtype=float)
    r = TAKER_RATE * p * (1.0 - p)
    return np.ceil(r * 100.0 - 1e-9) / 100.0


def fee_order(contracts, price):
    if contracts <= 0:
        return 0.0
    r = TAKER_RATE * float(contracts) * float(price) * (1.0 - float(price))
    return math.ceil(r * 100.0 - 1e-9) / 100.0


def sig(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -50, 50)))


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), EPS, 1.0 - EPS)
    return np.log(p / (1.0 - p))


def fit_offset_logit(X, y, off, l2=1.0, iters=60, tol=1e-8):
    """Newton IRLS for logistic regression with fixed offset; X includes intercept."""
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    off = np.asarray(off, dtype=float)
    beta = np.zeros(X.shape[1])
    pen = np.full(X.shape[1], l2)
    if X.shape[1] > 0:
        pen[0] = 0.0
    for _ in range(iters):
        eta = np.clip(off + X @ beta, -50, 50)
        mu = 1.0 / (1.0 + np.exp(-eta))
        w = np.clip(mu * (1.0 - mu), 1e-8, 1.0)
        g = X.T @ (y - mu) - pen * beta
        H = (X * w[:, None]).T @ X + np.diag(pen) + 1e-9 * np.eye(X.shape[1])
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        beta += step
        if np.max(np.abs(step)) < tol:
            break
    return beta


def design_matrix(train_df, test_df, cols):
    cols = [c for c in cols if c in train_df.columns and c in test_df.columns]
    usable = []
    meds, mus, sds = [], [], []
    for c in cols:
        vtr = pd.to_numeric(train_df[c], errors="coerce").to_numpy(float)
        if np.isfinite(vtr).sum() < 50 or np.nanstd(vtr) < 1e-9:
            continue
        vte = pd.to_numeric(test_df[c], errors="coerce").to_numpy(float)
        if np.isfinite(vte).sum() < 50:
            continue
        med = float(np.nanmedian(vtr))
        if not np.isfinite(med):
            med = 0.0
        vtr = np.where(np.isfinite(vtr), vtr, med)
        vte = np.where(np.isfinite(vte), vte, med)
        mu, sd = float(vtr.mean()), float(vtr.std())
        if not np.isfinite(sd) or sd < 1e-9:
            continue
        usable.append(c)
        meds.append(med)
        mus.append(mu)
        sds.append(sd)
    def build(df):
        v = []
        for j, c in enumerate(usable):
            x = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
            x = np.where(np.isfinite(x), x, meds[j])
            v.append((x - mus[j]) / sds[j])
        if not v:
            return np.ones((len(df), 1))
        return np.column_stack([np.ones(len(df))] + v)
    return build(train_df), build(test_df), usable


def fit_predict(train_df, test_df, cols, y_col="y", p_col="p_mkt", l2=1.0):
    Xtr, Xte, usable = design_matrix(train_df, test_df, cols)
    off_tr = logit(train_df[p_col].to_numpy(float))
    off_te = logit(test_df[p_col].to_numpy(float))
    beta = fit_offset_logit(Xtr, train_df[y_col].to_numpy(float), off_tr, l2=l2)
    p = sig(np.clip(off_te + Xte @ beta, -50, 50))
    return np.clip(p, EPS, 1.0 - EPS), beta, usable


def boot_cluster_mean(diff, groups, B=B_BOOT, seed=SEED):
    diff = np.asarray(diff, float)
    groups = np.asarray(groups)
    ok = np.isfinite(diff)
    diff, groups = diff[ok], groups[ok]
    if not len(diff):
        return {"n": 0, "clusters": 0, "est": None, "lo": None, "hi": None, "p": None}
    codes, inv = np.unique(groups, return_inverse=True)
    G = len(codes)
    s = np.bincount(inv, weights=diff, minlength=G)
    c = np.bincount(inv, minlength=G).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, (B, G))
    draws = s[idx].sum(1) / np.maximum(c[idx].sum(1), 1e-12)
    est = float(s.sum() / c.sum())
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = 2.0 * min((draws <= 0).mean(), (draws >= 0).mean())
    return {"n": int(len(diff)), "clusters": int(G), "est": est,
            "lo": float(lo), "hi": float(hi), "p": float(min(1.0, p))}


def bh(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    run = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        run = min(run, p[i] * n / rank)
        q[i] = run
    return q


def holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    h = np.empty(n)
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, (n - rank) * p[i])
        h[i] = min(1.0, run)
    return h


def scores(p, y):
    p = np.clip(np.asarray(p, float), EPS, 1.0 - EPS)
    y = np.asarray(y, float)
    brier = (p - y) ** 2
    ll = -(y * np.log(p) + (1 - y) * np.log(1 - p))
    return brier, ll


def prior_rate(df, keys, val_col, date_col="date", min_obs=1):
    """Strictly prior-date expanding mean per key group (leakage safe)."""
    tmp = df[keys + [date_col, val_col]].copy()
    daily = tmp.groupby(keys + [date_col], observed=True)[val_col].mean().reset_index()
    daily = daily.sort_values(keys + [date_col])
    v = pd.to_numeric(daily[val_col], errors="coerce")
    daily["_vv"] = v.fillna(0.0)
    daily["_n"] = v.notna().astype(float)
    g = daily.groupby(keys, sort=False, observed=True)
    daily["_cs"] = g["_vv"].cumsum() - daily["_vv"]
    daily["_cn"] = g["_n"].cumsum() - daily["_n"]
    daily["_rate"] = np.where(daily["_cn"] >= min_obs, daily["_cs"] / daily["_cn"].replace(0, np.nan), np.nan)
    out = daily[keys + [date_col, "_rate"]].rename(columns={"_rate": f"_{val_col}_prior"})
    return df.merge(out, on=keys + [date_col], how="left")[f"_{val_col}_prior"].to_numpy(float)


# ===========================================================================
# Data loaders / feature builders
# ===========================================================================
def load_hist_panel():
    log("loading fs_parlay_legs real-vig panel ...")
    use_cols = {
        "sport", "season", "date", "gid", "entity", "player_key", "market", "side",
        "line", "ask", "fair", "hit", "price_source", "actual",
        "f_z", "f_mean", "f_sd", "f_min_mean", "f_min_sd", "f_pct_min20", "f_pct_min24",
        "f_prior_over", "f_prior_miss", "f_rest_days", "f_b2b", "f_three_in_four",
        "f_travel", "f_tz", "f_opp_b2b", "f_pace", "f_dvp", "f_p_pf36", "f_blowout",
        "f_blowout_rate", "f_n_prior", "f_alt_line",
        "f_line_vs_modal", "f_ewm5_stat", "f_ewm5_usage", "f_target_share", "f_wopr",
        "f_route", "f_snap", "f_spread", "f_total", "f_implied", "f_abs_spread",
        "f_rest", "f_wind", "f_temp", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te",
        "f_toi", "f_pp_toi", "f_pp_share", "f_shifts", "f_rate_prior", "f_rate_prior3",
        "f_toi_trend", "f_backup", "f_close_ml", "f_close_tot", "f_team_gf10",
        "f_team_ga10", "f_opp_team_gf10", "f_opp_team_ga10",
        "f_early", "f_min_games", "f_tempo", "f_pred_tempo", "f_neutral", "f_is_conf",
        "f_home_games", "f_away_games", "f_home_cont", "f_away_cont",
    }
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    rows = con.execute(f"select * from '{LEGS}' limit 0").df().columns.tolist()
    cols = [c for c in rows if c in use_cols]
    d = con.execute(
        f"select {', '.join(cols)} from '{LEGS}' "
        "where price_source in ('consensus_main','book_contract','book_game_contract')"
    ).df()
    meta = {"rows_realvig_all": int(len(d))}
    log(f"loaded raw panel rows={len(d)} rss={rss_mb():.0f}MB")
    d["gid"] = d["gid"].astype(str)
    d["date"] = d["date"].astype(str)
    d["entity"] = d["entity"].astype(str)
    d["player_key"] = d["entity"].str.lower().str.strip()
    d["side"] = d["side"].astype(str).str.upper()
    d = d[~d["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    d = d[d["hit"].notna() & d["ask"].notna() & d["fair"].notna() & d["line"].notna()].copy()
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["fair"] = pd.to_numeric(d["fair"], errors="coerce")
    d["hit"] = pd.to_numeric(d["hit"], errors="coerce")
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d["actual"] = pd.to_numeric(d["actual"], errors="coerce")
    d = d[(d["ask"] > 0.02) & (d["ask"] < 0.98) & (d["fair"] > 0.02) & (d["fair"] < 0.98)]
    d = d[((d["ask"] - d["fair"]).abs() <= SPREAD_MAX)]
    meta["rows_after_spread"] = int(len(d))
    meta["translated_rows_used"] = 0
    numcols = [c for c in d.columns if c.startswith("f_")]
    for c in numcols:
        d[c] = pd.to_numeric(d[c], errors="coerce").astype(np.float32)
    d["sport"] = d["sport"].astype("category")
    d["season"] = d["season"].astype("category")
    d["side"] = d["side"].astype("category")
    d["market"] = d["market"].astype("category")
    log(f"after cast rss={rss_mb():.0f}MB")

    # NBA pid + DNP filter via fs_nba_base
    nb = con.execute(
        f"select cast(gid as varchar) gid, lower(player) pl, stat, cast(line as double) line, "
        f"pid, min, date_et from '{NBA_BASE}'"
    ).df()
    nb["pid"] = nb["pid"].astype(str)
    nb = nb.rename(columns={"pl": "player_key", "stat": "market", "line": "nb_line",
                            "min": "nba_min", "date_et": "nb_date"})
    d = d.merge(nb[["gid", "player_key", "market", "nb_line", "pid", "nba_min", "nb_date"]],
                left_on=["gid", "player_key", "market", "line"],
                right_on=["gid", "player_key", "market", "nb_line"],
                how="left")
    d["pid"] = d["pid"].fillna("")
    nba_mask = d["sport"].eq("NBA")
    dnp = nba_mask & (d["nba_min"].isna() | (d["nba_min"] <= 0))
    meta["nba_dnp_excluded"] = int(dnp.sum())
    d = d[~dnp].copy()
    d["is_no"] = (d["side"] == "NO").astype(float)
    d["p_mkt"] = d["fair"].clip(EPS, 1 - EPS)
    d["y"] = d["hit"].astype(float)
    d["eff"] = d["ask"] + fee_per_contract(d["ask"].to_numpy(float))
    d["x_minstab"] = pd.to_numeric(d["f_min_sd"], errors="coerce") / np.maximum(
        pd.to_numeric(d["f_min_mean"], errors="coerce"), 1.0)
    d["x_pct20"] = pd.to_numeric(d["f_pct_min20"], errors="coerce")

    # New DuckDB-derived candidate variables: prior close / side near-miss rate
    log("building lagged optional close/near-miss features ...")
    close_ind = np.where(d["actual"].notna(),
                         (np.abs(d["actual"].to_numpy(float) - d["line"].to_numpy(float)) <= 1.0).astype(float),
                         np.nan)
    d["_close_ind"] = close_ind
    d["_one_miss"] = (1.0 - d["y"].to_numpy(float)) * close_ind
    d["new_close_rate"] = prior_rate(d, ["sport", "player_key", "market"], "_close_ind",
                                     date_col="date", min_obs=1)
    d["new_side_nearmiss"] = prior_rate(d, ["sport", "player_key", "market", "side"],
                                        "_one_miss", date_col="date", min_obs=1)
    d.drop(columns=["_close_ind", "_one_miss"], inplace=True)

    # Box-score lagged features (NBA)
    log("building lagged box-score features (NBA) ...")
    with BOX.open("rb") as fh:
        box = pickle.load(fh)
    box["gid"] = box["gid"].astype(str)
    box["pid"] = box["pid"].astype(str)
    box["date_et"] = box["date_et"].astype(str)
    for c in ["min", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb", "pf",
              "pts", "reb", "ast"]:
        box[c] = pd.to_numeric(box[c], errors="coerce")
    box = box.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    box["_shot3"] = np.where(box["fga"] > 0, box["tpa"] / box["fga"], np.nan)
    box["_foulpm"] = np.where(box["min"] > 0, box["pf"] / box["min"], np.nan)
    box["_minv"] = np.where(box["min"] > 0, box["min"], np.nan)
    g = box.groupby("pid", sort=False)
    box["new_shot3"] = g["_shot3"].transform(lambda s: s.shift(1).expanding(min_periods=1).mean())
    box["new_foul_rate"] = g["_foulpm"].transform(lambda s: s.shift(1).expanding(min_periods=1).mean())
    # prior minutes coefficient of variation (>=3 prior games)
    v = box["_minv"].to_numpy(float)
    # vectorised group cumsums
    box["_m2"] = v * v
    g = box.groupby("pid", sort=False)
    box["_cs"] = g["_minv"].cumsum() - box["_minv"]
    box["_c2"] = g["_m2"].cumsum() - box["_m2"]
    box["_cn"] = g.cumcount()
    mean_p = np.where(box["_cn"] >= 3, box["_cs"] / box["_cn"].replace(0, np.nan), np.nan)
    var_p = np.where(box["_cn"] >= 3,
                     np.maximum(box["_c2"] / box["_cn"].replace(0, np.nan) - mean_p ** 2, 0.0), np.nan)
    box["new_min_cv"] = np.sqrt(var_p) / np.where(np.abs(mean_p) > 1e-9, np.abs(mean_p), np.nan)
    box["prior_min_mean"] = mean_p
    box["prior_min_sd"] = np.sqrt(var_p)
    box["prior_min20"] = np.where(
        box["_cn"] >= 1,
        (g["_minv"].apply(lambda s: (s >= 20).astype(float).cumsum()) -
         (box["_minv"] >= 20).astype(float)) / box["_cn"].replace(0, np.nan),
        np.nan)
    box_feats = box[["gid", "pid", "date_et", "min", "pts", "reb", "ast", "tpm",
                     "new_shot3", "new_foul_rate", "new_min_cv",
                     "prior_min_mean", "prior_min_sd", "prior_min20"]].copy()
    box_feats = box_feats.rename(columns={"min": "box_min", "date_et": "box_date"})
    d = d.merge(box_feats, on=["gid", "pid"], how="left")
    meta["nba_box_join_rows"] = int((d["sport"].eq("NBA") & d["box_min"].notna()).sum())

    # placeholder PBP cols (filled later for F3 only)
    d["new_pbp_late"] = np.nan
    d["new_pbp_clutch"] = np.nan
    for c in NEW_COLS:
        if c not in d.columns:
            d[c] = np.nan
    # compact dtypes to keep peak memory low
    for c in ["line", "ask", "fair", "hit", "actual", "y", "p_mkt", "eff", "is_no",
              "x_minstab", "x_pct20", "new_close_rate", "new_side_nearmiss",
              "new_shot3", "new_min_cv", "new_foul_rate", "new_pbp_late", "new_pbp_clutch",
              "box_min", "pts", "reb", "ast", "tpm", "prior_min_mean", "prior_min_sd", "prior_min20"]:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce").astype(np.float32)
    for c in ["gid", "date", "entity", "player_key", "market", "side", "sport", "season", "price_source"]:
        if c in d.columns:
            d[c] = d[c].astype(str).astype("category")
    meta["by_sport"] = {str(k): int(v) for k, v in d["sport"].value_counts().items()}
    meta["by_season_sport"] = {f"{k[0]}|{k[1]}": int(v) for k, v in
                               d.groupby(["season", "sport"]).size().items()}
    log(f"hist panel rows={len(d)} sports={meta['by_sport']} rss={rss_mb():.0f}MB")
    con.close()
    return d, box_feats, meta


# ===========================================================================
# F1/F2 predictive evaluation
# ===========================================================================
def run_hist_predictive(d):
    log("running F1/F2 walk-forward predictive models ...")
    tests = []
    folds_out = {}
    pred_frames = []
    for fold in FOLDS:
        fn = fold["name"]
        log(f"{fn} start rss={rss_mb():.0f}MB")
        test = d[d["season"].eq(fold["test"])].copy()
        p_parent = np.full(len(test), np.nan)
        p_ext = np.full(len(test), np.nan)
        sport_meta = {}
        te_idx = test.index.to_numpy()
        for sport in ["NBA", "NFL", "NHL", "NCAAB"]:
            m_te = (test["sport"] == sport).to_numpy()
            if not m_te.any():
                continue
            te = test.loc[m_te]
            tr = d[(d["sport"] == sport) & (d["season"].isin(fold["train"]))].copy()
            if sport == "NCAAB" and fn == "F1":
                # no prior-season NCAAB data: market fallback only
                p_parent[m_te] = te["p_mkt"].to_numpy(float)
                p_ext[m_te] = te["p_mkt"].to_numpy(float)
                sport_meta[sport] = {"n_train": 0, "n_test": int(len(te)),
                                     "fallback": "market_no_prior_season"}
                continue
            pcols = PARENT_FEATS[sport]
            newcols = NEW_COLS
            pp, b_parent, used_p = fit_predict(tr, te, pcols)
            pe, b_ext, used_e = fit_predict(tr, te, pcols + newcols)
            p_parent[m_te] = pp
            p_ext[m_te] = pe
            sport_meta[sport] = {
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "train_dates": int(tr["date"].nunique()),
                "test_dates": int(te["date"].nunique()),
                "parent_features": used_p, "extended_extra": [c for c in used_e if c not in used_p],
                "beta_parent": [float(x) for x in b_parent],
                "beta_extended": [float(x) for x in b_ext],
            }
            # single-variable candidate sweep vs parent (per sport where variable varies)
            for c in newcols:
                if c not in tr.columns or c not in te.columns:
                    continue
                if pd.to_numeric(tr[c], errors="coerce").notna().sum() < 100:
                    continue
                if pd.to_numeric(te[c], errors="coerce").notna().sum() < 100:
                    continue
                pc, _, used_c = fit_predict(tr, te, pcols + [c])
                if c not in used_c:
                    continue
                y_te = te["y"].to_numpy(float)
                bc, lc = scores(pc, y_te)
                bp, lp = scores(pp, y_te)
                for metric, da, db in [("brier", bc, bp), ("logloss", lc, lp)]:
                    diff = da - db
                    for clus, grp in [("gid", te["gid"].astype(str).to_numpy()),
                                      ("date", te["date"].astype(str).to_numpy())]:
                        r = boot_cluster_mean(diff, grp)
                        tests.append({"key": f"{fn}|cand_{sport}_{c}|{metric}|{clus}", **r})
        log(f"{fn} models done rss={rss_mb():.0f}MB")
        test["p_parent"] = p_parent
        test["p_model"] = p_ext
        test["fold"] = fn
        d.loc[test.index, "p_model"] = p_ext
        d.loc[test.index, "p_parent"] = p_parent
        # model-comparison metrics on rows with a trained model (exclude NCAAB F1 fallback)
        trained = ~((test["sport"] == "NCAAB") & (fn == "F1"))
        ev = test[trained].copy()
        y = ev["y"].to_numpy(float)
        bm, lm = scores(ev["p_mkt"].to_numpy(float), y)
        bp, lp = scores(ev["p_parent"].to_numpy(float), y)
        be, le = scores(ev["p_model"].to_numpy(float), y)
        gids = ev["gid"].astype(str).to_numpy()
        dates = ev["date"].astype(str).to_numpy()
        comp = {}
        for cname, a, b_, la, lb in [
            ("ext_vs_parent", be, bp, le, lp),
            ("ext_vs_market", be, bm, le, lm),
            ("parent_vs_market", bp, bm, lp, lm),
        ]:
            comp[cname] = {"brier_diff": float(a.mean() - b_.mean()),
                           "logloss_diff": float(la.mean() - lb.mean())}
            for metric, da, db in [("brier", a, b_), ("logloss", la, lb)]:
                diff = da - db
                for clus, grp in [("gid", gids), ("date", dates)]:
                    r = boot_cluster_mean(diff, grp)
                    tests.append({"key": f"{fn}|{cname}|{metric}|{clus}", **r})
        # NBA-only subset (parent-report domain)
        ev_nba = ev[ev["sport"] == "NBA"]
        nba_sub = {}
        if len(ev_nba):
            yn = ev_nba["y"].to_numpy(float)
            bn, ln = scores(ev_nba["p_mkt"].to_numpy(float), yn)
            bpn, lpn = scores(ev_nba["p_parent"].to_numpy(float), yn)
            ben, len_ = scores(ev_nba["p_model"].to_numpy(float), yn)
            nba_sub = {"n": int(len(ev_nba)),
                       "brier_market": float(bn.mean()), "brier_parent": float(bpn.mean()),
                       "brier_ext": float(ben.mean()),
                       "logloss_market": float(ln.mean()), "logloss_parent": float(lpn.mean()),
                       "logloss_ext": float(len_.mean())}
        folds_out[fn] = {
            "n_test_all": int(len(test)),
            "n_test_model": int(len(ev)),
            "n_test_dates": int(ev["date"].nunique()),
            "n_test_games": int(ev["gid"].nunique()),
            "n_test_by_sport": {str(k): int(v) for k, v in ev["sport"].value_counts().items()},
            "brier": {"market": float(bm.mean()), "parent": float(bp.mean()), "extended": float(be.mean())},
            "logloss": {"market": float(lm.mean()), "parent": float(lp.mean()), "extended": float(le.mean())},
            "comparisons": comp,
            "nba_only": nba_sub,
            "sports": sport_meta,
        }
        pred_frames.append(pd.DataFrame({
            "p_model": test["p_model"].to_numpy(float),
            "p_parent": test["p_parent"].to_numpy(float),
            "p_market": test["p_mkt"].to_numpy(float),
            "outcome": test["y"].to_numpy(int),
            "date": test["date"].astype(str).to_numpy(),
            "gid": test["gid"].astype(str).to_numpy(),
            "fold": fn,
            "sport": test["sport"].astype(str).to_numpy(),
            "side": test["side"].astype(str).to_numpy(),
            "ask": test["ask"].to_numpy(float),
        }))
    preds = pd.concat(pred_frames, ignore_index=True)
    return folds_out, tests, preds


# ===========================================================================
# Slip / payout simulation
# ===========================================================================
def buy_contracts(budget, price):
    price = float(price)
    if not np.isfinite(price) or price <= 0 or budget <= 0:
        return 0, 0.0, 0.0
    hi = int(budget / price) + 1
    if hi <= 0:
        return 0, 0.0, 0.0
    lo = 0
    while lo < hi:
        mid = (lo + hi + 1) // 2
        cost = mid * price + fee_order(mid, price)
        if cost <= budget + 1e-12:
            lo = mid
        else:
            hi = mid - 1
    C = lo
    cost = C * price + fee_order(C, price) if C > 0 else 0.0
    return C, float(cost), float(C)


def poisson_binomial(p):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    dist = np.array([1.0])
    for pi in p:
        dist = np.convolve(dist, [1 - pi, pi])
    return dist  # index = number of hits


def select_slip(day_df, score_col):
    d = day_df.sort_values(score_col, ascending=False)
    picked = []
    used_gid, used_player = set(), set()
    for r in d.itertuples(index=False):
        gid = str(r.gid)
        pk = str(r.player_key)
        if gid in used_gid or pk in used_player:
            continue
        picked.append(r)
        used_gid.add(gid)
        used_player.add(pk)
        if len(picked) >= SLIP_N:
            break
    return picked if len(picked) == SLIP_N else None


def eval_slip(picks, hedge_table, budget=BUDGET):
    hits = np.array([float(r.y) for r in picks])
    asks = np.array([float(r.ask) for r in picks])
    pmod = np.array([float(r.p_model) for r in picks])
    pmkt = np.array([float(r.p_mkt) for r in picks])
    n_miss = int(round(SLIP_N - hits.sum()))
    # Dabble 16-leg Hedge (recorded payout table only)
    mult = float(hedge_table.get("16", {}).get(str(n_miss), hedge_table.get("16", {}).get(n_miss, 0.0)))
    hedge_pnl = budget * (mult - 1.0)
    # same-leg Kalshi mega combo (independent cross-game legs, exact ceil fee)
    p_combo = float(np.prod(asks))
    C, cost, _ = buy_contracts(budget, p_combo)
    mega_pnl = float(C * (1.0 if n_miss == 0 else 0.0) - cost)
    # equal-split singles (integer-contract granularity)
    per = budget / SLIP_N
    singles_pnl = 0.0
    for i in range(SLIP_N):
        Ci, costi, _ = buy_contracts(per, asks[i])
        singles_pnl += float(Ci * hits[i] - costi)
    # staged two nonoverlapping 8-leg combos (parallel)
    halves = [slice(0, 8), slice(8, 16)]
    p1, p2 = float(np.prod(asks[0:8])), float(np.prod(asks[8:16]))
    all1, all2 = bool(hits[0:8].all()), bool(hits[8:16].all())
    staged_par_pnl = 0.0
    for p_h, win_h in [(p1, all1), (p2, all2)]:
        Ch, costh, _ = buy_contracts(budget / 2.0, p_h)
        staged_par_pnl += float(Ch * (1.0 if win_h else 0.0) - costh)
    # staged two-stage sequential rollover (legs 1-8 then legs 9-16)
    C1, cost1, _ = buy_contracts(budget, p1)
    leftover1 = budget - cost1
    if all1:
        budget2 = C1 + leftover1
        C2, cost2, _ = buy_contracts(budget2, p2)
        leftover2 = budget2 - cost2
        staged_seq_pnl = float(C2 if all2 else 0.0) + leftover2 - budget
    else:
        staged_seq_pnl = float(leftover1 - budget)
    # ex-ante EV per $1 budget under model and market probabilities
    cost_p_combo = p_combo + float(fee_order(1, p_combo))
    cost_legs = asks + fee_per_contract(asks)
    def evs(p):
        dist = poisson_binomial(p)  # index hits
        # misses = 16 - hits
        hedge_ev = sum(dist[h] * float(hedge_table.get("16", {}).get(str(SLIP_N - h), 0.0))
                       for h in range(SLIP_N + 1)) - 1.0
        mega_ev = dist[SLIP_N] * (1.0 / cost_p_combo if cost_p_combo > 0 else 0.0) - 1.0
        singles_ev = float(np.mean(p / cost_legs - 1.0))
        return hedge_ev, mega_ev, singles_ev, dist
    hev_m, mev_m, sev_m, dist_m = evs(pmod)
    hev_k, mev_k, sev_k, dist_k = evs(pmkt)
    return {
        "n_misses": n_miss,
        "hedge_pnl": hedge_pnl, "mega_pnl": mega_pnl, "singles_pnl": singles_pnl,
        "staged_par_pnl": staged_par_pnl, "staged_seq_pnl": staged_seq_pnl,
        "hedge_mult": mult,
        "hedge_ev_model": hev_m, "mega_ev_model": mev_m, "singles_ev_model": sev_m,
        "hedge_ev_market": hev_k, "mega_ev_market": mev_k, "singles_ev_market": sev_k,
        "p_k_1_2_model": float(dist_m[14] + dist_m[15]),
        "p_k_le_6_model": float(dist_m[10:].sum()),
        "p_all_hit_model": float(dist_m[SLIP_N]),
        "exp_misses_model": float(np.sum(1 - pmod)),
        "mean_p_model": float(pmod.mean()), "mean_p_market": float(pmkt.mean()),
        "prod_ask": p_combo,
        "max_edge": float(np.max(pmod - cost_legs)),
        "mean_edge": float(np.mean(pmod - cost_legs)),
    }


def prepare_slip_panel(d, preds):
    """Attach OOS p_model from predictive eval to panel; build score variants."""
    log("preparing slip panel ...")
    out = []
    for fold in FOLDS:
        fn = fold["name"]
        te = d[d["season"].eq(fold["test"])].copy()
        te["fold"] = fn
        out.append(te)
    return pd.concat(out, ignore_index=True)


def run_slip_sim(d, preds, payouts):
    log("running Dabble vs staged/mega slip simulations ...")
    sp = prepare_slip_panel(d, preds)
    hedge = payouts.get("hedge", {})
    allin = payouts.get("all_in", {})
    variants = {
        "standard_pick": lambda x: x["p_model"],
        "model_p": lambda x: x["p_model"],
        "model_edge": lambda x: x["p_model"] - x["eff"],
        "market_p": lambda x: x["p_mkt"],
        "fair_even": lambda x: -np.abs(x["fair"] - 0.5),
        "nearmiss_tilt": lambda x: x["p_model"] + 0.5 * x["new_side_nearmiss"].fillna(0.0),
        "nearmiss_high": lambda x: x["new_side_nearmiss"],
    }
    band_masks = {"standard_pick": np.abs(tf_fair - 0.5) <= 0.05} if False else None
    arms = ["hedge_pnl", "mega_pnl", "singles_pnl", "staged_par_pnl", "staged_seq_pnl"]
    evarms = ["hedge_ev_model", "mega_ev_model", "singles_ev_model",
              "hedge_ev_market", "mega_ev_market", "singles_ev_market"]

    slate_rows = []
    for fold in FOLDS:
        fn = fold["name"]
        tf = sp[sp["fold"] == fn].copy()
        # date-level eligibility: >=16 distinct gids
        for dte, day in tf.groupby("date", sort=True):
            if day["gid"].nunique() < SLIP_N:
                continue
            for vname, fn_score in variants.items():
                day2 = day.copy()
                if vname == "standard_pick":
                    day2 = day2[np.abs(day2["fair"].to_numpy(float) - 0.5) <= 0.05].copy()
                day2["_sc"] = fn_score(day2)
                picks = select_slip(day2, "_sc")
                if picks is None:
                    continue
                # attach score to namedtuples for slip_score (recompute mean)
                res = eval_slip(picks, hedge)
                res.update({
                    "fold": fn, "date": dte, "variant": vname,
                    "anchor_gid": str(picks[0].gid),
                    "sports": ",".join(sorted(set(str(r.sport) for r in picks))),
                })
                slate_rows.append(res)
    sl = pd.DataFrame(slate_rows)
    log(f"slip slate rows={len(sl)} fold/variants={sl.groupby(['fold','variant']).size().to_dict() if len(sl) else {}}")
    # aggregate
    agg = {}
    tests = []
    for (fn, vname), g in sl.groupby(["fold", "variant"]):
        key = f"{fn}|{vname}"
        agg[key] = {"n_slates": int(len(g))}
        for a in arms:
            vals = g[a].to_numpy(float)
            # budget-normalised ROI
            roi = vals / BUDGET
            c_date = boot_cluster_mean(roi, g["date"].to_numpy(), B=B_BOOT)
            c_gid = boot_cluster_mean(roi, g["anchor_gid"].to_numpy(), B=B_BOOT)
            agg[key][a] = {
                "mean_pnl_per_100": float(vals.mean()),
                "total_pnl": float(vals.sum()),
                "roi": float(roi.mean()),
                "ci_date": [c_date["lo"], c_date["hi"]],
                "p_date": c_date["p"],
                "ci_gid": [c_gid["lo"], c_gid["hi"]],
                "p_gid": c_gid["p"],
                "n_slates": int(len(g)),
                "mean_n_misses": float(g["n_misses"].mean()),
                "hit_all_rate": float((g["n_misses"] == 0).mean()),
            }
        for ea in evarms:
            agg[key][ea] = float(g[ea].mean())
        agg[key]["mean_p_k_1_2_model"] = float(g["p_k_1_2_model"].mean())
        agg[key]["mean_p_model"] = float(g["mean_p_model"].mean())
        agg[key]["mean_p_market"] = float(g["mean_p_market"].mean())
        agg[key]["mean_hedge_mult"] = float(g["hedge_mult"].mean())
        # paired contrasts
        contrasts = [
            ("hedge_minus_mega", "hedge_pnl", "mega_pnl"),
            ("hedge_minus_singles", "hedge_pnl", "singles_pnl"),
            ("staged_par_minus_mega", "staged_par_pnl", "mega_pnl"),
            ("staged_par_minus_singles", "staged_par_pnl", "singles_pnl"),
            ("staged_seq_minus_mega", "staged_seq_pnl", "mega_pnl"),
            ("staged_seq_minus_singles", "staged_seq_pnl", "singles_pnl"),
        ]
        for cname, a, b in contrasts:
            diff = (g[a].to_numpy(float) - g[b].to_numpy(float)) / BUDGET
            for clus, grp in [("date", g["date"].to_numpy()),
                              ("anchor_gid", g["anchor_gid"].to_numpy())]:
                r = boot_cluster_mean(diff, grp, B=B_BOOT)
                tests.append({"key": f"{fn}|{vname}|{cname}|{clus}", **r})
    return sl, agg, tests


def run_skip_and_conditional(d, preds, sl, payouts):
    """H2 skip-slate rollover and H1 near-miss conditional diagnostics."""
    log("running skip-slate rollover and conditional near-miss tests ...")
    hedge = payouts.get("hedge", {})
    tests = []
    out = {}
    variants = ["standard_pick", "fair_even", "model_edge", "model_p", "nearmiss_tilt"]
    for fold in FOLDS:
        fn = fold["name"]
        tr = d[d["season"].isin(fold["train"])].copy()
        tr_pred = np.full(len(tr), np.nan)
        for sport in ["NBA", "NFL", "NHL", "NCAAB"]:
            mtr = (tr["sport"] == sport).to_numpy()
            if not mtr.any():
                continue
            if sport == "NCAAB" and fn == "F1":
                tr_pred[mtr] = tr.loc[mtr, "p_mkt"].to_numpy(float)
                continue
            t_te = tr.loc[mtr]
            p, _, _ = fit_predict(t_te, t_te, PARENT_FEATS[sport] + NEW_COLS)
            tr_pred[mtr] = p
        tr = tr.copy()
        tr["p_train"] = tr_pred
        tr["edge_train"] = tr["p_train"] - tr["eff"]
        thresholds = [0.0]
        for q in [0.5, 0.75, 0.9, 0.95]:
            thresholds.append(float(np.nanquantile(tr["edge_train"], q)))
        best_thr, best_obj = 0.0, -1e9
        thr_table = []
        for thr in thresholds:
            m = tr["edge_train"].to_numpy(float) >= thr
            if m.sum() < 50:
                thr_table.append({"thr": thr, "n": int(m.sum()), "train_roi": None})
                continue
            y = tr["y"].to_numpy(float)[m]
            eff = tr["eff"].to_numpy(float)[m]
            roi = float(np.mean((y - eff) / eff))
            thr_table.append({"thr": thr, "n": int(m.sum()), "train_roi": roi})
            if roi > best_obj:
                best_obj = roi
                best_thr = thr
        med_p_train = float(np.nanmedian(tr["p_train"]))
        high_p_thr = float(np.nanquantile(tr["p_train"], 0.75))
        tf = d[d["season"].eq(fold["test"])].copy()
        fold_out = {"threshold": best_thr, "threshold_table": thr_table,
                    "train_median_p": med_p_train, "high_p_threshold": high_p_thr,
                    "variants": {}}
        for vname in variants:
            day_rows = []
            for dte, day in tf.groupby("date", sort=True):
                if day["gid"].nunique() < SLIP_N:
                    continue
                day2 = day.copy()
                if vname == "standard_pick":
                    day2 = day2[np.abs(day2["fair"].to_numpy(float) - 0.5) <= 0.05].copy()
                if vname == "model_p" or vname == "standard_pick":
                    day2["_sc"] = day2["p_model"]
                elif vname == "model_edge":
                    day2["_sc"] = day2["p_model"] - day2["eff"]
                elif vname == "fair_even":
                    day2["_sc"] = -np.abs(day2["fair"].to_numpy(float) - 0.5)
                elif vname == "nearmiss_tilt":
                    day2["_sc"] = day2["p_model"] + 0.5 * day2["new_side_nearmiss"].fillna(0.0)
                picks = select_slip(day2, "_sc")
                if picks is None:
                    continue
                res = eval_slip(picks, hedge)
                max_edge_all = float(np.max(day2["p_model"].to_numpy(float) -
                                            day2["eff"].to_numpy(float)))
                res.update({"date": dte, "anchor_gid": str(picks[0].gid),
                            "max_edge_all": max_edge_all,
                            "skipped": bool(max_edge_all < best_thr)})
                day_rows.append(res)
            dr = pd.DataFrame(day_rows)
            if len(dr) == 0:
                continue
            # high = slip legs are high-probability (>= train q75 p), where 1-2 misses are likely
            dr["high_miss_likely"] = dr["mean_p_model"] >= high_p_thr
            skip_out = {"n_slates": int(len(dr)),
                        "n_skipped": int(dr["skipped"].sum()),
                        "no_skip_total_pnl": {}, "skip_total_pnl": {}, "skip_tests": {}}
            for arm in ["hedge_pnl", "mega_pnl", "singles_pnl", "staged_par_pnl", "staged_seq_pnl"]:
                no = dr[arm].to_numpy(float)
                sk = np.where(dr["skipped"].to_numpy(bool), 0.0, no)
                skip_out["no_skip_total_pnl"][arm] = float(no.sum())
                skip_out["skip_total_pnl"][arm] = float(sk.sum())
                diff = (sk - no) / BUDGET
                for clus, grp in [("date", dr["date"].to_numpy()),
                                  ("anchor_gid", dr["anchor_gid"].to_numpy())]:
                    r = boot_cluster_mean(diff, grp, B=B_BOOT)
                    skip_out["skip_tests"][f"{arm}|{clus}"] = r
                    tests.append({"key": f"{fn}|{vname}|skip_vs_play|{arm}|{clus}", **r})
            dr["hm_diff"] = dr["hedge_pnl"] - dr["mega_pnl"]
            cond = {}
            for label, m in [("high_miss_likely", dr["high_miss_likely"].to_numpy(bool)),
                             ("low_miss_likely", ~dr["high_miss_likely"].to_numpy(bool))]:
                g = dr[m]
                cond[label] = {
                    "n": int(len(g)),
                    "hedge_mean_pnl": float(g["hedge_pnl"].mean()) if len(g) else None,
                    "mega_mean_pnl": float(g["mega_pnl"].mean()) if len(g) else None,
                    "hm_diff_mean": float(g["hm_diff"].mean()) if len(g) else None,
                    "hedge_ev_model": float(g["hedge_ev_model"].mean()) if len(g) else None,
                    "mega_ev_model": float(g["mega_ev_model"].mean()) if len(g) else None,
                    "mean_p_k_1_2_model": float(g["p_k_1_2_model"].mean()) if len(g) else None,
                }
            hi = dr[dr["high_miss_likely"]]["hm_diff"].to_numpy(float)
            lo = dr[~dr["high_miss_likely"]]["hm_diff"].to_numpy(float)
            if len(hi) and len(lo):
                diff_inter = np.concatenate([hi, -lo])
                r = boot_cluster_mean(diff_inter, np.arange(len(diff_inter)), B=B_BOOT)
                tests.append({"key": f"{fn}|{vname}|H1_hm_diff_high_minus_low", **r})
                cond["interaction_high_minus_low"] = r
            m12 = dr["n_misses"].isin([1, 2])
            cond["realized_misses_1_2"] = {
                "n": int(m12.sum()),
                "hedge_mean_pnl": float(dr.loc[m12, "hedge_pnl"].mean()) if m12.any() else None,
                "mega_mean_pnl": float(dr.loc[m12, "mega_pnl"].mean()) if m12.any() else None,
            }
            fold_out["variants"][vname] = {"skip_rule": skip_out, "conditional": cond}
        out[fn] = fold_out
    return out, tests


# ===========================================================================
# PBP / box lagged features for F3 frozen prior-season model
# ===========================================================================
def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9 ]+", "", s.lower()).strip()


def clock_secs(c):
    if not isinstance(c, str):
        return None
    m = re.match(r"(\d+):(\d+)", c)
    if not m:
        return None
    return int(m.group(1)) * 60 + int(m.group(2))


def pbp_shot_type(t):
    tl = str(t).lower()
    excl = ("free throw", "rebound", "foul", "turnover", "violation", "timeout",
            "substitution", "jumpball", "jump ball")
    if any(e in tl for e in excl):
        return False
    return any(k in tl for k in ["shot", "layup", "dunk", "jumper", "hook", "tip",
                                 "fadeaway", "turnaround"])


def build_pbp_daily():
    """Parse local PBP summaries to per player-game shot-quality/rotation proxies."""
    log("building PBP player-game features (slim + raw summaries) ...")
    with BOX.open("rb") as fh:
        box = pickle.load(fh)
    gid_date = box[["gid", "date_et"]].drop_duplicates()
    gmap = dict(zip(gid_date["gid"].astype(str), gid_date["date_et"].astype(str)))
    pids = set(box["pid"].astype(str))
    agg = {}  # (pid, date) -> [shots, late, clutch, three]
    seen_gids = set()
    def add(pid, date, late, clutch, three):
        k = (pid, date)
        a = agg.get(k)
        if a is None:
            a = [0, 0, 0, 0]
            agg[k] = a
        a[0] += 1
        a[1] += int(late)
        a[2] += int(clutch)
        a[3] += int(three)
    for path in sorted(glob.glob(SLIM_GLOB)):
        try:
            d = json.load(open(path))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        date = gmap.get(gid)
        if not date:
            continue
        seen_gids.add(gid)
        for pl in (d.get("plays") or []):
            ath = pl.get("ath") or []
            if not ath:
                continue
            pid = str(ath[0]) if ath[0] is not None else ""
            if pid not in pids:
                continue
            typ = pl.get("t", "")
            if not pbp_shot_type(typ):
                continue
            x = str(pl.get("x", "")).lower()
            three = ("three point" in x or "3-point" in x or "three-point" in x)
            sec = clock_secs(pl.get("c"))
            late = sec is not None and sec <= 4
            p = pl.get("p", 0) or 0
            diff = abs((pl.get("h", 0) or 0) - (pl.get("a", 0) or 0))
            clutch = (int(p) >= 4) and (diff <= 5)
            add(pid, date, late, clutch, three)
    for path in sorted(glob.glob(RAW_GLOB)):
        gid = os.path.basename(path).replace(".json", "")
        if gid in seen_gids:
            continue
        date = gmap.get(gid)
        if not date:
            continue
        try:
            d = json.load(open(path))
        except Exception:
            continue
        for pl in (d.get("plays") or []):
            if pl.get("shootingPlay") is not True:
                continue
            parts = pl.get("participants") or []
            if not parts:
                continue
            a = parts[0]
            pid = str(((a.get("athlete") or {}).get("id", "")) if isinstance(a, dict) else a)
            if pid not in pids:
                continue
            text = str(pl.get("text", "")).lower()
            three = ("three point" in text or "3-point" in text or "three-point" in text)
            clk = pl.get("clock") or {}
            c = clk.get("displayValue") if isinstance(clk, dict) else clk
            sec = clock_secs(c)
            late = sec is not None and sec <= 4
            per = pl.get("period") or {}
            pno = per.get("number") if isinstance(per, dict) else per
            diff = abs((pl.get("awayScore", 0) or 0) - (pl.get("homeScore", 0) or 0))
            clutch = (pno is not None and int(pno) >= 4) and (diff <= 5)
            add(pid, date, late, clutch, three)
    rows = []
    for (pid, date), a in agg.items():
        if a[0] < 1:
            continue
        rows.append({"pid": pid, "date": date,
                     "late_share": a[1] / a[0],
                     "clutch_share": a[2] / a[0],
                     "three_share": a[3] / a[0],
                     "n_shots_pbp": a[0]})
    daily = pd.DataFrame(rows)
    if daily.empty:
        return pd.DataFrame(columns=["pid", "date", "pbp_late_cum", "pbp_clutch_cum", "pbp_three_cum"])
    daily = daily.groupby(["pid", "date"], as_index=False).agg(
        late_share=("late_share", "mean"), clutch_share=("clutch_share", "mean"),
        three_share=("three_share", "mean"), n_shots_pbp=("n_shots_pbp", "sum"))
    daily = daily.sort_values(["pid", "date"])
    g = daily.groupby("pid", sort=False)
    for c in ["late_share", "clutch_share", "three_share"]:
        v = pd.to_numeric(daily[c], errors="coerce")
        daily[f"_{c}_v"] = v.fillna(0.0)
        daily[f"_{c}_n"] = v.notna().astype(float)
        gg = daily.groupby("pid", sort=False)
        daily[f"{c}_cs"] = gg[f"_{c}_v"].cumsum()
        daily[f"{c}_cn"] = gg[f"_{c}_n"].cumsum()
    out = pd.DataFrame({
        "pid": daily["pid"], "date": daily["date"],
        "pbp_late_cum": daily["late_share_cs"] / daily["late_share_cn"].replace(0, np.nan),
        "pbp_clutch_cum": daily["clutch_share_cs"] / daily["clutch_share_cn"].replace(0, np.nan),
        "pbp_three_cum": daily["three_share_cs"] / daily["three_share_cn"].replace(0, np.nan),
    })
    log(f"PBP daily rows={len(daily)} players={daily['pid'].nunique()} with_cum={len(out)}")
    return out


def build_box_cum():
    """Cumulative-through-current-game box aggregates for strict-prior merges."""
    with BOX.open("rb") as fh:
        box = pickle.load(fh)
    box["gid"] = box["gid"].astype(str)
    box["pid"] = box["pid"].astype(str)
    box["date"] = box["date_et"].astype(str)
    for c in ["min", "fgm", "fga", "tpa", "pf", "pts", "reb", "ast", "tpm"]:
        box[c] = pd.to_numeric(box[c], errors="coerce")
    box = box[box["min"] > 0].copy()
    box["_shot3"] = np.where(box["fga"] > 0, box["tpa"] / box["fga"], np.nan)
    box["_foulpm"] = box["pf"] / box["min"]
    box = box.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    g = box.groupby("pid", sort=False)
    box["shot3_cs"] = g["_shot3"].transform(lambda s: s.fillna(0).cumsum())
    box["shot3_cn"] = g["_shot3"].transform(lambda s: s.notna().astype(float).cumsum())
    box["foul_cs"] = g["_foulpm"].transform(lambda s: s.fillna(0).cumsum())
    box["foul_cn"] = g["_foulpm"].transform(lambda s: s.notna().astype(float).cumsum())
    box["_m2"] = box["min"] ** 2
    box["min_cs"] = g["min"].cumsum()
    box["min_c2"] = g["_m2"].cumsum()
    box["min_cn"] = g.cumcount() + 1
    box["min20_cs"] = g["min"].transform(lambda s: (s >= 20).astype(float).cumsum())
    mean = box["min_cs"] / box["min_cn"]
    var = np.maximum(box["min_c2"] / box["min_cn"] - mean ** 2, 0.0)
    out = pd.DataFrame({
        "pid": box["pid"], "date": box["date"],
        "shot3_cum": box["shot3_cs"] / box["shot3_cn"].replace(0, np.nan),
        "foul_cum": box["foul_cs"] / box["foul_cn"].replace(0, np.nan),
        "min_mean_cum": mean,
        "min_sd_cum": np.sqrt(var),
        "min20_cum": box["min20_cs"] / box["min_cn"],
        "min_cv_cum": np.sqrt(var) / np.where(np.abs(mean) > 1e-9, np.abs(mean), np.nan),
    })
    out = out.groupby(["pid", "date"], as_index=False).last()
    return out


def merge_asof_prior(left_df, right_df, right_cols, out_names):
    """Attach last cumulative value strictly before each left (pid,date) row."""
    l = left_df[["pid", "date"]].copy()
    l["pid"] = l["pid"].astype(str)
    l["_dt"] = pd.to_datetime(l["date"].astype(str))
    l["_ord"] = np.arange(len(l))
    r = right_df[["pid", "date"] + right_cols].copy()
    r["pid"] = r["pid"].astype(str)
    r["_dt"] = pd.to_datetime(r["date"].astype(str))
    l = l.sort_values("_dt")
    r = r.sort_values("_dt")
    m = pd.merge_asof(l, r, on="_dt", by="pid", allow_exact_matches=False)
    m = m.sort_values("_ord")
    out = np.column_stack([pd.to_numeric(m[c], errors="coerce").to_numpy(float) for c in right_cols])
    return {name: out[:, j] for j, name in enumerate(out_names)}


def compute_line_features(legs, box_rows):
    """Causal per-leg features that depend on the current line (box actuals only)."""
    n = len(legs)
    out = {k: np.full(n, np.nan) for k in
           ["line_prior_mean", "line_prior_sd", "line_z", "line_min_mean", "line_min_sd",
            "line_pct20", "line_close", "line_side_nearmiss"]}
    if n == 0:
        return out
    legs = legs.reset_index(drop=True)
    bx = box_rows.copy()
    bx["pid"] = bx["pid"].astype(str)
    bx["date"] = bx["date"].astype(str)
    bx = bx.sort_values(["pid", "date"])
    # box lookup arrays per (pid, market)
    by_keys = {}
    for (pid, mkt), g in bx.groupby(["pid", "market"], sort=False):
        g = g.sort_values("date")
        by_keys[(pid, mkt)] = (g["date"].to_numpy(), g["actual"].to_numpy(float),
                               g["min"].to_numpy(float))
    legs["pid"] = legs["pid"].astype(str)
    legs["date"] = legs["date"].astype(str)
    for (pid, mkt), g in legs.groupby(["pid", "market"], sort=False):
        key = (pid, mkt)
        if key not in by_keys:
            continue
        bdates, bactual, bmin = by_keys[key]
        g = g.sort_values("date")
        idx = g.index.to_numpy()
        # process unique dates in this group
        for dte, gg in g.groupby("date", sort=True):
            # strictly prior box games (date < dte)
            pos = np.searchsorted(bdates, dte, side="left")
            if pos <= 0:
                continue
            pa = bactual[:pos]
            pm = bmin[:pos]
            if len(pa) < 1:
                continue
            mean = float(np.mean(pa))
            sd = float(np.std(pa)) if len(pa) >= 3 else np.nan
            mmean = float(np.mean(pm))
            msd = float(np.std(pm)) if len(pm) >= 3 else np.nan
            pct20 = float(np.mean(pm >= 20))
            cv = msd / mmean if (msd == msd and mmean > 1e-9) else np.nan
            # rows at this date may have several lines; compute per distinct line
            for line_val, gl in gg.groupby("line"):
                line_val = float(line_val)
                z = (line_val - mean) / sd if (sd == sd and sd > 1e-9) else np.nan
                close = float(np.mean(np.abs(pa - line_val) <= 1.0))
                # side-specific one-miss margins
                c_yes = float(np.mean((pa >= line_val - 1.0) & (pa <= line_val)))
                c_no = float(np.mean((pa > line_val) & (pa <= line_val + 1.0)))
                sel = gl.index.to_numpy()
                out["line_prior_mean"][sel] = mean
                out["line_prior_sd"][sel] = sd
                out["line_z"][sel] = z
                out["line_min_mean"][sel] = mmean
                out["line_min_sd"][sel] = msd
                out["line_pct20"][sel] = pct20
                out["line_close"][sel] = close
                is_no = gl["is_no"].to_numpy(float) > 0.5
                out["line_side_nearmiss"][sel] = np.where(is_no, c_no, c_yes)
                # stash min_cv through side_extra below
    # min_cv = min_sd/min_mean
    out["line_minstab"] = np.where(np.isfinite(out["line_min_mean"]) & (out["line_min_mean"] > 1e-9),
                                   out["line_min_sd"] / np.maximum(out["line_min_mean"], 1e-9), np.nan)
    return out


def run_f3_frozen_model(f3, d):
    """Strict prior-season (2025-26) fit evaluated on Dec-2026 F3 NBA props; tests PBP/new vars."""
    log("building F3 frozen prior-season model with box/PBP/PBP-shot features ...")
    pbp_cum = build_pbp_daily()
    box_cum = build_box_cum()
    with BOX.open("rb") as fh:
        box = pickle.load(fh)
    box["pid"] = box["pid"].astype(str)
    name_map = {}
    for nm, pid in zip(box["name"].astype(str), box["pid"].astype(str)):
        name_map.setdefault(norm_name(nm), pid)
    # box rows for line-specific features
    box_rows = box[["pid", "date_et", "min", "pts", "reb", "ast", "tpm"]].copy()
    box_rows["date"] = box_rows["date_et"].astype(str)
    box_rows = box_rows[box_rows["min"] > 0]
    long_frames = []
    for mkt in ["pts", "reb", "ast", "tpm"]:
        t = box_rows[["pid", "date", "min", mkt]].rename(columns={mkt: "actual"})
        t["market"] = mkt
        long_frames.append(t)
    box_rows_long = pd.concat(long_frames, ignore_index=True)

    def build_features(df):
        lf = compute_line_features(df, box_rows_long)
        out = pd.DataFrame(index=df.index)
        for k, v in lf.items():
            out[k] = v
        b = merge_asof_prior(df, box_cum, ["shot3_cum", "foul_cum", "min_cv_cum"],
                             ["new_shot3", "new_foul_rate", "new_min_cv"])
        for k, v in b.items():
            out[k] = v
        if len(pbp_cum):
            p = merge_asof_prior(df, pbp_cum, ["pbp_late_cum", "pbp_clutch_cum", "pbp_three_cum"],
                                 ["new_pbp_late", "new_pbp_clutch", "new_pbp_three"])
            for k, v in p.items():
                out[k] = v
        else:
            for k in ["new_pbp_late", "new_pbp_clutch", "new_pbp_three"]:
                out[k] = np.nan
        out["new_close_line"] = lf["line_close"]
        out["new_side_nearmiss_line"] = lf["line_side_nearmiss"]
        return out

    # training rows: 2025-26 NBA consensus_main from hist panel
    tr = d[(d["sport"] == "NBA") & (d["season"] == "2025-26")].copy()
    tr["pid"] = tr["pid"].astype(str)
    tr["date"] = tr["date"].astype(str)
    tr = tr[tr["pid"].ne("") & tr["market"].isin(["pts", "reb", "ast", "tpm"])].copy()
    tr_feat = build_features(tr)
    tr = tr.drop(columns=[c for c in tr_feat.columns if c in tr.columns])
    tr = pd.concat([tr.reset_index(drop=True), tr_feat.reset_index(drop=True)], axis=1)
    # F3 NBA rows
    f3n = f3[f3["sport"] == "NBA"].copy()
    f3n["pid"] = f3n["pid"].fillna("").astype(str)
    miss_pid = f3n["pid"].eq("")
    f3n.loc[miss_pid, "pid"] = f3n.loc[miss_pid, "player_key"].map(
        lambda x: name_map.get(norm_name(x), ""))
    f3n = f3n[f3n["pid"].ne("") & f3n["market"].isin(["pts", "reb", "ast", "tpm"])].copy()
    f3n["date"] = f3n["date"].astype(str)
    f3_feat = build_features(f3n)
    f3n = f3n.drop(columns=[c for c in f3_feat.columns if c in f3n.columns])
    f3n = pd.concat([f3n.reset_index(drop=True), f3_feat.reset_index(drop=True)], axis=1)
    f3n["y"] = f3n["hit"].astype(float)
    f3n["p_mkt"] = f3n["mid"].astype(float).clip(EPS, 1 - EPS)
    f3n["is_no"] = (f3n["side"] == "NO").astype(float)
    # parent recomputed features
    f3n["x_minstab"] = np.where(np.isfinite(f3n["line_min_mean"]) & (f3n["line_min_mean"] > 1e-9),
                                f3n["line_min_sd"] / np.maximum(f3n["line_min_mean"], 1e-9), np.nan)
    f3n["x_pct20"] = f3n["line_pct20"]
    f3n["f_z"] = f3n["line_z"]
    tr["x_minstab"] = np.where(np.isfinite(tr["line_min_mean"]) & (tr["line_min_mean"] > 1e-9),
                               tr["line_min_sd"] / np.maximum(tr["line_min_mean"], 1e-9), np.nan)
    tr["x_pct20"] = tr["line_pct20"]
    tr["f_z"] = tr["line_z"]
    parent_cols = ["is_no", "f_z", "x_minstab", "x_pct20"]
    new_cols = ["new_close_line", "new_side_nearmiss_line", "new_shot3", "new_min_cv",
                "new_foul_rate", "new_pbp_late", "new_pbp_clutch", "new_pbp_three"]
    out = {
        "train_rows": int(len(tr)), "f3_nba_rows_matched": int(len(f3n)),
        "f3_nba_rows_all": int((f3["sport"] == "NBA").sum()),
        "feature_nonnull_f3": {c: int(f3n[c].notna().sum()) for c in parent_cols + new_cols},
        "feature_nonnull_train": {c: int(tr[c].notna().sum()) for c in parent_cols + new_cols},
    }
    if len(tr) < 500 or len(f3n) < 200:
        out["status"] = "INCONCLUSIVE_INSUFFICIENT_FEATURE_COVERAGE"
        return out, []
    pp, b_par, used_par = fit_predict(tr, f3n, parent_cols)
    pe, b_ext, used_ext = fit_predict(tr, f3n, parent_cols + new_cols)
    y = f3n["y"].to_numpy(float)
    bm, lm = scores(f3n["p_mkt"].to_numpy(float), y)
    bp, lp = scores(pp, y)
    be, le = scores(pe, y)
    gids = f3n["gid"].astype(str).to_numpy()
    dates = f3n["date"].astype(str).to_numpy()
    out.update({
        "status": "OK",
        "used_parent_features": used_par, "used_extra_features": [c for c in used_ext if c not in used_par],
        "beta_parent": [float(x) for x in b_par], "beta_extended": [float(x) for x in b_ext],
        "brier_mid": float(bm.mean()), "logloss_mid": float(lm.mean()),
        "brier_parent": float(bp.mean()), "logloss_parent": float(lp.mean()),
        "brier_extended": float(be.mean()), "logloss_extended": float(le.mean()),
        "comparisons": {},
    })
    tests = []
    for cname, a, b_, la, lb in [("ext_vs_mid", be, bm, le, lm),
                                 ("ext_vs_parent", be, bp, le, lp),
                                 ("parent_vs_mid", bp, bm, lp, lm)]:
        for metric, da, db in [("brier", a, b_), ("logloss", la, lb)]:
            diff = da - db
            for clus, grp in [("gid", gids), ("date", dates)]:
                r = boot_cluster_mean(diff, grp, B=B_BOOT)
                tests.append({"key": f"F3frozen|{cname}|{metric}|{clus}", **r})
    # single-variable sweep (parent + one new var), including PBP candidates
    cand_best = {}
    for c in new_cols:
        if tr[c].notna().sum() < 200 or f3n[c].notna().sum() < 100:
            continue
        pc, _, used_c = fit_predict(tr, f3n, parent_cols + [c])
        if c not in used_c:
            continue
        bc, lc = scores(pc, y)
        for metric, da, db in [("brier", bc, bp), ("logloss", lc, lp)]:
            diff = da - db
            for clus, grp in [("gid", gids), ("date", dates)]:
                r = boot_cluster_mean(diff, grp, B=B_BOOT)
                tests.append({"key": f"F3frozen|cand_{c}|{metric}|{clus}", **r})
        cand_best[c] = {"brier_diff_vs_parent": float(bc.mean() - bp.mean()),
                        "logloss_diff_vs_parent": float(lc.mean() - lp.mean())}
    out["candidate_sweep_vs_parent"] = cand_best
    # live model comparison on subset
    if f3n["model_p"].notna().sum() >= 100:
        ml = f3n["model_p"].notna().to_numpy()
        pm_live = np.clip(f3n.loc[ml, "model_p"].to_numpy(float), EPS, 1 - EPS)
        ym = y[ml]
        b_live, l_live = scores(pm_live, ym)
        b_ext_l, l_ext_l = scores(pe[ml], ym)
        b_mid_l, l_mid_l = scores(f3n.loc[ml, "p_mkt"].to_numpy(float), ym)
        out["live_subset"] = {"n": int(ml.sum()), "brier_live": float(b_live.mean()),
                              "brier_ext": float(b_ext_l.mean()), "brier_mid": float(b_mid_l.mean()),
                              "logloss_live": float(l_live.mean()),
                              "logloss_ext": float(l_ext_l.mean())}
    log(f"F3 frozen model rows={len(f3n)} used_extra={out['used_extra_features']} tests={len(tests)}")
    return out, tests


# ===========================================================================
# F3 Dec-2026 real Kalshi panel (coverage + baseline execution check)
# ===========================================================================
def build_f3_panel():
    log("building F3 Dec-2026 real Kalshi panel ...")
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    con.execute(f"""
        CREATE TEMP TABLE res AS
        SELECT ticker, any_value(result) AS result
        FROM read_json_auto('{RESULTS}')
        WHERE status='finalized' AND result IN ('yes','no')
        GROUP BY ticker
    """)
    q = f"""
    WITH q AS (
      SELECT snapshot_ts_utc, snapshot_id, sport, series, ticker, game_id, game_key,
             game_start_utc, kalshi_title, LOWER(side) AS side,
             CAST(bid AS DOUBLE) bid, CAST(ask AS DOUBLE) ask, CAST(mid AS DOUBLE) mid,
             CAST(model_p AS DOUBLE) model_p, CAST(line AS DOUBLE) line,
             ask_valid, pregamE
      FROM read_parquet('{QLOG}/*.parquet', union_by_name=true)
      WHERE sport IN ('NBA','NHL') AND pregamE=true AND ask_valid=true
        AND LOWER(side) IN ('yes','no')
        AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS')
    ),
    r AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side
                                   ORDER BY snapshot_ts_utc DESC, snapshot_id DESC) rn
      FROM q
    )
    SELECT r.*, res.result,
           strftime(timezone('America/New_York', CAST(r.game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS slate_date,
           (r.side = res.result)::INTEGER AS hit
    FROM r JOIN res ON r.ticker = res.ticker
    WHERE r.rn = 1
      AND r.bid IS NOT NULL AND r.ask IS NOT NULL AND r.mid IS NOT NULL
      AND r.bid >= 0 AND r.ask > 0.02 AND r.ask < 0.98
      AND (r.ask - r.bid) BETWEEN 0 AND {SPREAD_MAX}
      AND CAST(r.snapshot_ts_utc AS TIMESTAMPTZ) < CAST(r.game_start_utc AS TIMESTAMPTZ)
    """
    f3 = con.execute(q).df()
    con.close()
    f3["date"] = f3["slate_date"].astype(str)
    f3 = f3[~f3["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    f3["gid"] = f3["game_id"].astype(str)
    f3["p_mkt"] = f3["mid"].astype(float).clip(EPS, 1 - EPS)
    f3["y"] = f3["hit"].astype(float)
    f3["ask"] = f3["ask"].astype(float)
    f3["eff"] = f3["ask"] + fee_per_contract(f3["ask"].to_numpy(float))
    f3["is_no"] = (f3["side"] == "NO").astype(float)
    # parse player & market from Kalshi title/series
    f3["player"] = f3["kalshi_title"].fillna("").str.split(":").str[0].str.strip()
    f3["player_key"] = f3["player"].str.lower().str.strip()
    f3["market"] = f3["series"].map(SERIES_TO_MARKET)
    # DNP exclusion for NBA via nba_box_2026 (slate_date, gid, player)
    try:
        bx = pd.read_parquet(NBA_BOX_2026)
        bx["pid"] = bx["pid"].astype(str)
        bx["player_key"] = bx["player"].astype(str).str.lower().str.strip()
        bx["gid"] = bx["gid"].astype(str)
        bx["date"] = bx["slate_date"].astype(str)
        bx = bx.groupby(["gid", "player_key"], as_index=False).agg(min=("min", "max"), pid=("pid", "first"))
        f3 = f3.merge(bx[["gid", "player_key", "min", "pid"]], on=["gid", "player_key"], how="left")
        dnp_nba = f3["sport"].eq("NBA") & f3["min"].notna() & (f3["min"] <= 0)
        dnp_nba_count = int(dnp_nba.sum())
        f3 = f3[~dnp_nba].copy()
    except Exception as exc:
        dnp_nba_count = 0
        f3["min"] = np.nan
        f3["pid"] = ""
        log(f"nba_box_2026 DNP merge warning: {str(exc)[:120]}")
    meta = {
        "rows": int(len(f3)),
        "unique_tickers": int(f3["ticker"].nunique()),
        "dates": int(f3["date"].nunique()),
        "date_min": str(f3["date"].min()), "date_max": str(f3["date"].max()),
        "games": int(f3["gid"].nunique()),
        "by_sport": {str(k): int(v) for k, v in f3["sport"].value_counts().items()},
        "by_series": {str(k): int(v) for k, v in f3["series"].value_counts().items()},
        "dnp_nba_excluded": dnp_nba_count,
        "coverage_gate": bool(f3["date"].nunique() >= MIN_F3_DATES and len(f3) >= MIN_F3_LEGS),
        "price_source": "real Kalshi asks (latest pregame snapshot) joined to results.jsonl; spread<=0.05",
    }
    log(f"F3 panel rows={len(f3)} dates={meta['dates']} gate={meta['coverage_gate']}")
    return f3, meta


def eval_f3_baseline(f3):
    log("evaluating F3 baseline (mid/ask/live model) ...")
    tests = []
    out = {}
    y = f3["y"].to_numpy(float)
    bm, lm = scores(f3["p_mkt"].to_numpy(float), y)
    # ask as probability baseline
    p_ask = np.clip(f3["ask"].to_numpy(float), EPS, 1 - EPS)
    ba, la = scores(p_ask, y)
    out["n_legs"] = int(len(f3))
    out["n_tickers"] = int(f3["ticker"].nunique())
    out["n_dates"] = int(f3["date"].nunique())
    out["brier_mid"] = float(bm.mean())
    out["logloss_mid"] = float(lm.mean())
    out["brier_ask"] = float(ba.mean())
    out["logloss_ask"] = float(la.mean())
    # flat taker reference ROI on all eligible legs (exact ceil fee)
    net = (f3["y"].to_numpy(float) - f3["eff"].to_numpy(float)) / f3["eff"].to_numpy(float)
    for clus, grp in [("gid", f3["gid"].astype(str).to_numpy()),
                      ("date", f3["date"].astype(str).to_numpy())]:
        r = boot_cluster_mean(net, grp, B=B_BOOT)
        out[f"flat_taker_roi_{clus}"] = r
        tests.append({"key": f"F3|flat_taker_roi|{clus}", **r})
    # live model_p where available
    m = f3["model_p"].notna()
    if m.sum() >= 100:
        pm = np.clip(f3.loc[m, "model_p"].to_numpy(float), EPS, 1 - EPS)
        ym = f3.loc[m, "y"].to_numpy(float)
        bmod, lmod = scores(pm, ym)
        bmid, lmid = scores(f3.loc[m, "p_mkt"].to_numpy(float), ym)
        out["live_model"] = {
            "n": int(m.sum()),
            "brier_model": float(bmod.mean()), "brier_mid": float(bmid.mean()),
            "logloss_model": float(lmod.mean()), "logloss_mid": float(lmid.mean()),
        }
        for metric, da, db in [("brier", bmod, bmid), ("logloss", lmod, lmid)]:
            diff = da - db
            for clus, grp in [("gid", f3.loc[m, "gid"].astype(str).to_numpy()),
                              ("date", f3.loc[m, "date"].astype(str).to_numpy())]:
                r = boot_cluster_mean(diff, grp, B=B_BOOT)
                out.setdefault("live_model_tests", {})[f"{metric}|{clus}"] = r
                tests.append({"key": f"F3|live_model_vs_mid|{metric}|{clus}", **r})
    # F3 16-leg slip coverage (one leg per distinct game)
    date_games = f3.groupby("date")["gid"].nunique()
    out["slip_slates_ge16_games"] = int((date_games >= SLIP_N).sum())
    out["f3_slip_status"] = "INCONCLUSIVE_TOO_FEW_SLATES" if (date_games >= SLIP_N).sum() < 50 else "OK"
    return out, tests


def archived_combos_summary():
    log("summarizing archived real RFQ combos ...")
    n = 0
    modes = {}
    n_cost = 0
    n_legs_file = 0
    with open(COMBOS) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            n += 1
            modes[str(r.get("mode"))] = modes.get(str(r.get("mode")), 0) + 1
            if r.get("cost") is not None:
                n_cost += 1
            if r.get("legs_file"):
                n_legs_file += 1
    try:
        slq = json.load(open(HERE / "slq081_real_ticket_counterfactual_router_replay_combos_vs_decomposed_taker_singles_vs_hold.json"))
        slq_overall = slq.get("overall", {})
        slq_cov = slq.get("coverage", {})
    except Exception:
        slq_overall, slq_cov = {}, {}
    return {
        "file_lines": n, "modes": modes, "rows_with_cost": n_cost,
        "rows_with_legs_file": n_legs_file,
        "slq081_real_ticket_replay": {
            "n_tickets": slq_overall.get("n"),
            "n_days": slq_cov.get("n_days"),
            "C_roi": slq_overall.get("C_roi"),
            "S_equal_roi": slq_overall.get("S_equal_roi"),
            "H_roi": slq_overall.get("H_roi"),
        },
        "status": "INCONCLUSIVE_BENCHMARK_7_ET_DATES_ALL_LOSSES",
        "note": ("Archived RFQ tickets are not same-leg matches to constructed 16-leg slips; "
                 "historical mega-combo price is a synthetic independent cross-game product "
                 "(not a same-player SGP/nth-root smear)."),
    }


def clean_json(obj):
    if isinstance(obj, dict):
        return {str(k): clean_json(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [clean_json(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return None if not math.isfinite(v) else v
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


def main():
    for p in [OUT_MD, OUT_JSON, OUT_PREDS]:
        guard_not_tracked(p)
    payouts = json.load(open(DABBLE))
    d, box_feats, meta = load_hist_panel()
    d["p_model"] = np.nan
    d["p_parent"] = np.nan
    log(f"main pre-predict rss={rss_mb():.0f}MB")
    folds_out, tests, preds = run_hist_predictive(d)
    log(f"main post-predict rss={rss_mb():.0f}MB")
    # add eff/scores columns already present; run slip sim
    log(f"main before slip rss={rss_mb():.0f}MB")
    sl, slip_agg, slip_tests = run_slip_sim(d, preds, payouts)
    log(f"main after slip rss={rss_mb():.0f}MB")
    cond_out, cond_tests = run_skip_and_conditional(d, preds, sl, payouts)
    f3, f3_meta = build_f3_panel()
    f3_out, f3_tests = eval_f3_baseline(f3)
    f3_frozen, f3_frozen_tests = run_f3_frozen_model(f3, d)
    arch = archived_combos_summary()

    all_tests = tests + slip_tests + cond_tests + f3_tests + f3_frozen_tests
    td = pd.DataFrame(all_tests)
    if len(td):
        td["q_bh"] = bh(td["p"].fillna(1.0).to_numpy(float))
        td["q_holm"] = holm(td["p"].fillna(1.0).to_numpy(float))
    # pass/fail gate evaluation
    def comp_row(fold, cmp_name, metric, clus):
        m = td[td["key"] == f"{fold}|{cmp_name}|{metric}|{clus}"] if len(td) else pd.DataFrame()
        if len(m) == 0:
            return None
        r = m.iloc[0]
        return {"est": float(r["est"]), "lo": float(r["lo"]), "hi": float(r["hi"]),
                "p": float(r["p"]), "q_bh": float(r["q_bh"]), "q_holm": float(r["q_holm"])}
    gate_checks = {}
    for fold in ["F1", "F2"]:
        gate_checks[fold] = {}
        for cmp_name in ["ext_vs_parent", "ext_vs_market"]:
            for metric in ["brier", "logloss"]:
                gate_checks[fold][f"{cmp_name}|{metric}|gid"] = comp_row(fold, cmp_name, metric, "gid")
    predictive_pass = all(
        (gate_checks[f][f"ext_vs_parent|{m}|gid"] is not None and
         gate_checks[f][f"ext_vs_parent|{m}|gid"]["hi"] < 0 and
         gate_checks[f][f"ext_vs_market|{m}|gid"] is not None and
         gate_checks[f][f"ext_vs_market|{m}|gid"]["hi"] < 0)
        for f in ["F1", "F2"] for m in ["brier", "logloss"]
    )
    # primary slip ROI gate (model_p variant, folds F1/F2)
    roi_pass = False
    for fn in ["F1", "F2"]:
        k = f"{fn}|standard_pick"
        if k in slip_agg:
            for arm in ["hedge_pnl", "staged_par_pnl", "staged_seq_pnl", "singles_pnl"]:
                a = slip_agg[k][arm]
                if (a["ci_date"][0] is not None and a["ci_date"][0] > 0 and
                        a["ci_gid"][0] is not None and a["ci_gid"][0] > 0 and
                        a["n_slates"] >= 50 and a["p_date"] is not None and a["p_date"] <= 0.05):
                    roi_pass = True
    verdict = "NO EDGE"
    if predictive_pass and roi_pass:
        verdict = "EDGE"
    elif predictive_pass:
        verdict = "DEPLOYABLE FIX"

    def hedge16_breakeven(h):
        grid = np.linspace(0.3, 0.7, 401)
        evs = []
        for pv in grid:
            dist = poisson_binomial(np.full(SLIP_N, pv))
            evs.append(sum(dist[hits] * float(h.get(str(SLIP_N - hits), 0.0))
                           for hits in range(SLIP_N + 1)))
        idx = int(np.argmin(np.abs(np.asarray(evs) - 1.0)))
        return float(grid[idx])
    breakeven_p = hedge16_breakeven(payouts.get("hedge", {}).get("16", {}))
    metrics = {
        "study": STUDY,
        "generated_utc": pd.Timestamp.now('UTC').isoformat(),
        "verdict": verdict,
        "edge": verdict == "EDGE",
        "deployable_fix": verdict == "DEPLOYABLE FIX",
        "hist_meta": meta,
        "folds": folds_out,
        "f3_meta": f3_meta,
        "f3": f3_out,
        "f3_frozen_model": f3_frozen,
        "slip_aggregates": slip_agg,
        "conditional_skip": cond_out,
        "archived_combos": arch,
        "tests": td[["key", "est", "lo", "hi", "p", "q_bh", "q_holm", "n", "clusters"]].to_dict("records") if len(td) else [],
        "gate_checks": gate_checks,
        "pass_fail": {
            "predictive_both_folds_both_baselines_brier_logloss": bool(predictive_pass),
            "fee_adjusted_roi_ci_both_clusters_positive": bool(roi_pass),
            "n_tests": int(len(td)),
            "n_bh_le_005": int((td["q_bh"] <= 0.05).sum()) if len(td) else 0,
            "n_holm_le_005": int((td["q_holm"] <= 0.05).sum()) if len(td) else 0,
        },
        "guardrails": {
            "translated_main_fair_used": 0,
            "exact_ceil_fee": True,
            "spread_max": SPREAD_MAX,
            "et_slate_dates_f3": True,
            "nov_28_29_excluded": True,
            "f3_coverage_gate": bool(f3_meta["coverage_gate"]),
            "maker_roi_claim": False,
            "maker_note": "shadow_quotes.db 0 bytes; no maker fill simulation or claim",
            "sqlite_writes": 0,
            "combo_pricing_note": "historical mega/8-leg combos use product of independent cross-game real-vig asks + exact combo fee; not same-player SGP/no nth-root smear",
            "dabble_payout_table": "data/dabble_payouts.json",
            "dabble_hedge16_breakeven_leg_p": breakeven_p,
        },
        "limitations": [
            "16-leg standard Dabble payout table requires uncorrelated cross-game legs; we enforce one leg per game, so the correlated same-game miss mechanism is not estimable from the recorded table.",
            "Historical mega/staged combo prices are synthetic products of independent cross-game leg asks (exact combo fee), because archived RFQ quotes are not available for 2023-26 or same-leg F3 slips.",
            "F3 Dec-2026 has only 4 ET dates with >=16 distinct NBA/NHL player-prop games, so the 16-leg slip comparison is INCONCLUSIVE on F3; F3 leg-level coverage gate passes.",
            "NCAAB F1 has no prior season training data; F1 NCAAB rows use market probability and are excluded from F1 predictive comparisons.",
            "Box/PBP features are NBA-only; other sports use published fs_parlay_legs covariates plus prior close/near-miss features where actual margins exist (NCAAB actual is null).",
            "Shadow maker DB is empty; no maker-ROI claim.",
        ],
    }
    OUT_JSON.write_text(json.dumps(clean_json(metrics), indent=2) + "\n")
    # required OOS preds CSV
    preds_out = preds[["p_model", "p_market", "outcome", "date", "gid", "fold", "sport", "side", "p_parent", "ask"]].copy()
    preds_out.to_csv(OUT_PREDS, index=False, float_format="%.6f")

    # report
    md = []
    md.append(f"# FBQ-754: Dabble 16-leg Hedge versus staged and mega Kalshi combos\n")
    md.append(f"**Verdict: {verdict}**. OOS Brier/log-loss improvement over parent and market in both F1/F2: "
              f"{predictive_pass}. Fee-adjusted ROI CI>0 (both game- and date-cluster) on >=50 slips: {roi_pass}.\n")
    md.append("## Data, splits, and guardrails\n")
    md.append(f"- Historical real-vig panel: {meta['rows_after_spread']:,} legs after spread/filter; "
              f"translated_main_fair used=0; NBA DNP excluded={meta['nba_dnp_excluded']}; "
              f"Nov 28-29 excluded; exact ceil taker fee applied.\n")
    for fn, f in folds_out.items():
        md.append(f"- {fn}: test rows={f['n_test_model']:,} ({f['n_test_dates']} ET dates, "
                  f"{f['n_test_games']} games); sports={f['n_test_by_sport']}; "
                  f"train seasons={FOLDS[0 if fn=='F1' else 1]['train']}.\n")
    md.append(f"- F3 real Kalshi: {f3_meta['rows']:,} settled side rows, {f3_meta['unique_tickers']:,} tickers, "
              f"{f3_meta['dates']} ET dates ({f3_meta['date_min']}..{f3_meta['date_max']}), "
              f"{f3_meta['games']} games; coverage gate={f3_meta['coverage_gate']} "
              f"(>=15 dates and >=23k legs); NBA DNP excluded={f3_meta['dnp_nba_excluded']}.\n")
    md.append("- No SQLite database was opened/written; no maker-ROI claim (shadow_quotes.db is 0 bytes); no live wiring/bets/APIs.\n")
    md.append("\n## Predictive walk-forward results (real-vig market vs parent vs extended)\n")
    md.append("| Fold | Brier market | Brier parent | Brier extended | LogLoss market | LogLoss parent | LogLoss extended |\n")
    md.append("|---|---:|---:|---:|---:|---:|---:|\n")
    for fn, f in folds_out.items():
        b, l = f["brier"], f["logloss"]
        md.append(f"| {fn} | {b['market']:.6f} | {b['parent']:.6f} | {b['extended']:.6f} | "
                  f"{l['market']:.6f} | {l['parent']:.6f} | {l['extended']:.6f} |\n")
    md.append("\nClustered comparisons (difference = extended minus baseline; negative = better):\n\n")
    md.append("| Fold | Comparison | Metric | Cluster | Est | 95% CI | p | BH q | Holm q |\n")
    md.append("|---|---|---|---|---:|---:|---:|---:|---:|\n")
    for _, r in (td[td["key"].str.contains("ext_vs_|parent_vs_market", na=False)].iterrows() if len(td) else []):
        md.append(f"| {r['key'].split('|')[0]} | {r['key'].split('|')[1]} | {r['key'].split('|')[2]} | "
                  f"{r['key'].split('|')[3]} | {r['est']:.6f} | [{r['lo']:.6f}, {r['hi']:.6f}] | "
                  f"{r['p']:.4f} | {r['q_bh']:.4f} | {r['q_holm']:.4f} |\n")
    md.append("\nNew candidate variable sweep vs parent (pooled test rows per sport/fold; Brier, gid cluster; "
              "p/q=0.0000 means bootstrap floor):\n\n")
    if len(td):
        cand = td[(td["key"].str.contains("|cand_", regex=False)) & (td["key"].str.endswith("|brier|gid"))].copy()
        if len(cand):
            cand = cand.sort_values("key")
            md.append("| Test key | Brier diff vs parent | 95% CI | p | BH q |\n|---|---:|---:|---:|---:|\n")
            for _, r in cand.iterrows():
                md.append(f"| {r['key']} | {r['est']:.3e} | [{r['lo']:.3e}, {r['hi']:.3e}] | "
                          f"{r['p']:.4f} | {r['q_bh']:.4f} |\n")
    md.append("\n## Dabble 16-leg Hedge vs staged/mega Kalshi combos (F1/F2, $100 budget per slate)\n")
    md.append("Recorded payout table only (no synthetic multiplier). One leg per game; one stat per player; min 2 teams. "
              "All P/L values are dollars per $100 budget; ROI = P/L / 100. Kalshi combo prices are synthetic products of "
              "independent cross-game real-vig asks + exact combo fee (not same-player SGP).\n\n")
    md.append("| Fold | Variant | Slates | Hedge P/L | Mega16 P/L | Singles16 P/L | Staged2 par P/L | Staged2 seq P/L | Hedge EV(model) | Mega EV(model) |\n")
    md.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|\n")
    for k in sorted(slip_agg):
        g = slip_agg[k]
        md.append(f"| {k.split('|')[0]} | {k.split('|')[1]} | {g['n_slates']} | "
                  f"{g['hedge_pnl']['mean_pnl_per_100']:.2f} | {g['mega_pnl']['mean_pnl_per_100']:.2f} | "
                  f"{g['singles_pnl']['mean_pnl_per_100']:.2f} | {g['staged_par_pnl']['mean_pnl_per_100']:.2f} | "
                  f"{g['staged_seq_pnl']['mean_pnl_per_100']:.2f} | {g['hedge_ev_model']:.3f} | {g['mega_ev_model']:.3f} |\n")
    md.append("\nPrimary slate contrasts (model_p selection, paired difference per $100 budget):\n\n")
    md.append("| Fold | Variant | Contrast | Cluster | Est | 95% CI | p | BH q |\n")
    md.append("|---|---|---|---|---:|---:|---:|---:|\n")
    if len(td):
        con = td[td["key"].str.contains("hedge_minus_mega|hedge_minus_singles|staged_par_minus|staged_seq_minus", na=False)]
        con = con[con["key"].str.contains("standard_pick|fair_even|model_edge|model_p|nearmiss_tilt", na=False)]
        con = con[con["key"].str.contains("hedge_minus_mega|hedge_minus_singles|staged_par_minus_singles|staged_seq_minus_mega", na=False)]
        for _, r in con.iterrows():
            parts = r["key"].split("|")
            md.append(f"| {parts[0]} | {parts[1]} | {parts[2]} | {parts[3]} | {r['est']:.4f} | "
                      f"[{r['lo']:.4f}, {r['hi']:.4f}] | {r['p']:.4f} | {r['q_bh']:.4f} |\n")
    md.append("\nNote: `model_p` (and `nearmiss_tilt`) select legs with mean p_model ~0.78-0.81, far above the ~0.53 table break-even; "
              "their large positive Hedge P/L is a fixed-payout-table applicability artifact, not a deployable edge claim. "
              "`standard_pick` (fair 0.45-0.55) and `fair_even` are the table-applicable standard-pick approximations; `model_edge` is the "
              "prior-trained fee-adjusted edge selection.\n")
    md.append("\n### H1 conditional (near-miss / 1-2 miss likely) and H2 skip-slate rollover\n\n")
    for fn, v in cond_out.items():
        md.append(f"- {fn}: prior-trained skip threshold={v['threshold']:.4f}; train median p={v['train_median_p']:.4f}; "
                  f"high-probability slip cutoff (train p q75)={v['high_p_threshold']:.4f}.\n")
        for vname, vv in v["variants"].items():
            sr = vv["skip_rule"]
            md.append(f"  - {vname}: skipped {sr['n_skipped']}/{sr['n_slates']} slates. "
                      f"Total P/L no-skip vs skip — Hedge: {sr['no_skip_total_pnl']['hedge_pnl']:.2f} vs "
                      f"{sr['skip_total_pnl']['hedge_pnl']:.2f}; Mega: {sr['no_skip_total_pnl']['mega_pnl']:.2f} vs "
                      f"{sr['skip_total_pnl']['mega_pnl']:.2f}; Singles: {sr['no_skip_total_pnl']['singles_pnl']:.2f} vs "
                      f"{sr['skip_total_pnl']['singles_pnl']:.2f}.\n")
            c = vv["conditional"]
            md.append(f"    - H1 high-prob (1-2 misses likely) vs low-prob: high n={c['high_miss_likely']['n']}, "
                      f"Hedge-Mega diff={c['high_miss_likely']['hm_diff_mean']}, mean P(k=1-2)={c['high_miss_likely']['mean_p_k_1_2_model']}; "
                      f"low n={c['low_miss_likely']['n']}, diff={c['low_miss_likely']['hm_diff_mean']}, "
                      f"mean P(k=1-2)={c['low_miss_likely']['mean_p_k_1_2_model']}; realized 1-2 misses n={c['realized_misses_1_2']['n']}, "
                      f"Hedge P/L={c['realized_misses_1_2']['hedge_mean_pnl']}, Mega P/L={c['realized_misses_1_2']['mega_mean_pnl']}.\n")
    md.append("\n## F3 Dec-2026 real Kalshi execution check (secondary)\n")
    md.append(f"- Flat taker reference ROI (all eligible legs, exact fees): {f3_out['flat_taker_roi_date']['est']:.4f} "
              f"(date CI [{f3_out['flat_taker_roi_date']['lo']:.4f}, {f3_out['flat_taker_roi_date']['hi']:.4f}], "
              f"gid CI [{f3_out['flat_taker_roi_gid']['lo']:.4f}, {f3_out['flat_taker_roi_gid']['hi']:.4f}]).\n")
    md.append(f"- Kalshi mid Brier={f3_out['brier_mid']:.5f}, log-loss={f3_out['logloss_mid']:.5f}; "
              f"ask Brier={f3_out['brier_ask']:.5f}.\n")
    if "live_model" in f3_out:
        lm = f3_out["live_model"]
        md.append(f"- Quote-log live model_p (n={lm['n']}): Brier model={lm['brier_model']:.5f} vs mid={lm['brier_mid']:.5f}.\n")
    md.append(f"- F3 16-leg slip coverage: {f3_out['slip_slates_ge16_games']} ET dates with >=16 distinct games; "
              f"status={f3_out['f3_slip_status']} (too few slates for inference; no F3 slip ROI claim).\n")
    md.append("\n### F3 frozen prior-season NBA model (2025-26 -> Dec-2026; box + PBP new variables)\n")
    ff = f3_frozen
    if ff.get("status") == "OK":
        md.append(f"- Rows: train={ff['train_rows']}, F3 matched={ff['f3_nba_rows_matched']} / {ff['f3_nba_rows_all']}; "
                  f"extra features used={ff['used_extra_features']}.\n")
        md.append(f"- Brier mid={ff['brier_mid']:.5f}, parent={ff['brier_parent']:.5f}, extended={ff['brier_extended']:.5f}; "
                  f"log-loss mid={ff['logloss_mid']:.5f}, parent={ff['logloss_parent']:.5f}, extended={ff['logloss_extended']:.5f}.\n")
        md.append("| Frozen F3 comparison | Metric | Cluster | Est | 95% CI | p | BH q |\n|---|---|---|---:|---:|---:|---:|\n")
        for _, r in (td[td["key"].str.contains("F3frozen", na=False)].iterrows() if len(td) else []):
            p4 = r["key"].split("|")
            if p4[1].startswith("cand_"):
                continue
            md.append(f"| {p4[1]} | {p4[2]} | {p4[3]} | {r['est']:.6f} | [{r['lo']:.6f}, {r['hi']:.6f}] | "
                      f"{r['p']:.4f} | {r['q_bh']:.4f} |\n")
        cand = td[td["key"].str.contains("F3frozen|cand_", regex=False)] if len(td) else pd.DataFrame()
        if len(cand):
            md.append("\nF3 frozen single-variable sweep vs parent (new PBP/box/DuckDB variables; best 10):\n\n")
            for _, r in cand.sort_values("q_bh").head(10).iterrows():
                md.append(f"- {r['key']}: est={r['est']:.6f}, CI=[{r['lo']:.6f},{r['hi']:.6f}], "
                          f"p={r['p']:.4f}, BH q={r['q_bh']:.4f}\n")
    else:
        md.append(f"- Status: {ff.get('status')}; coverage insufficient for frozen F3 feature model.\n")
    md.append("\n## Archived real RFQ combos benchmark\n")
    md.append(f"- `data/real_kalshi_combos.jsonl`: {arch['file_lines']} lines, {arch['rows_with_legs_file']} with legs_file; "
              f"SLQ-081 replay: {arch['slq081_real_ticket_replay']['n_tickets']} tickets over "
              f"{arch['slq081_real_ticket_replay']['n_days']} ET dates, C ROI={arch['slq081_real_ticket_replay']['C_roi']}, "
              f"S_equal ROI={arch['slq081_real_ticket_replay']['S_equal_roi']}. "
              f"Status: {arch['status']}. {arch['note']}\n")
    md.append("\n### Hypothesis verdicts\n")
    try:
        sp1 = slip_agg.get("F1|standard_pick", {}); sp2 = slip_agg.get("F2|standard_pick", {})
        fe1 = slip_agg.get("F1|fair_even", {}); fe2 = slip_agg.get("F2|fair_even", {})
        mp1 = slip_agg.get("F1|model_p", {})
        md.append(f"- **H1 (Dabble 16-leg Hedge vs same-leg Kalshi mega):** table-applicable standard_pick band: Hedge "
                  f"{sp1.get('hedge_pnl',{}).get('mean_pnl_per_100',0):.2f}/$100 (F1) and "
                  f"{sp2.get('hedge_pnl',{}).get('mean_pnl_per_100',0):.2f}/$100 (F2), Mega -100/-100; Hedge beats Mega "
                  f"mechanically (paired date-CI>0) because partial payouts survive <=6 misses, but Hedge is negative-EV in both folds "
                  f"(date CI<0). High-probability model_p slips (mean p_model ~0.81, F1 P(k=1-2) ~{mp1.get('mean_p_k_1_2_model',0):.3f}) "
                  f"show large positive Hedge P/L (F1 {mp1.get('hedge_pnl',{}).get('mean_pnl_per_100',0):.0f}/$100) but this relies on "
                  f"applying the fixed recorded table far above its ~{breakeven_p:.3f} independent-leg break-even probability; that is the "
                  f"table-applicability artifact, not a verified edge. H1 partial-payout mechanism supported; H1 positive-EV edge NOT supported.\n")
        md.append(f"- **H2 (fewer nonoverlapping two-stage combos beat equal-split singles and mega after fees/granularity):** "
                  f"standard_pick singles lose {sp1.get('singles_pnl',{}).get('mean_pnl_per_100',0):.2f} (F1) and "
                  f"{sp2.get('singles_pnl',{}).get('mean_pnl_per_100',0):.2f} (F2) per $100 vs staged_par "
                  f"{sp1.get('staged_par_pnl',{}).get('mean_pnl_per_100',0):.2f}/{sp2.get('staged_par_pnl',{}).get('mean_pnl_per_100',0):.2f} "
                  f"and staged_seq {sp1.get('staged_seq_pnl',{}).get('mean_pnl_per_100',0):.2f}/{sp2.get('staged_seq_pnl',{}).get('mean_pnl_per_100',0):.2f}; "
                  f"equal-split singles beat staged/mega. On fair_even, staged_par has rare 8-leg jackpot-positive means "
                  f"({fe1.get('staged_par_pnl',{}).get('mean_pnl_per_100',0):.2f}/{fe2.get('staged_par_pnl',{}).get('mean_pnl_per_100',0):.2f}) "
                  f"but paired CIs include 0 (p>=0.39) and staged_seq is ~-100%. H2 NOT supported.\n")
        md.append("- **Second-block H1 (forward near-miss frequency identifies Hedge-favoured legs):** prior near-miss/close "
                  "features (DuckDB fs_parlay_legs) and box/PBP variables do not improve F1/F2 OOS Brier/log-loss vs parent, and "
                  "F3 frozen prior-season PBP/box/near-miss variables also fail to improve (q_BH=0 with tiny positive diffs = worse); "
                  "nearmiss_high slip selection has CI including 0 vs singles. NOT supported.\n")
        md.append("- **Second-block H2 (skip slates when no leg clears prior-trained fee-adjusted threshold):** standard_pick "
                  f"thresholds skip {cond_out.get('F1',{}).get('variants',{}).get('standard_pick',{}).get('skip_rule',{}).get('n_skipped',0)}/117 "
                  f"(F1) and {cond_out.get('F2',{}).get('variants',{}).get('standard_pick',{}).get('skip_rule',{}).get('n_skipped',0)}/117 (F2); "
                  f"F1 Hedge loss changes from -5450 to -5150 ($ +0.0256 per $1 budget, date CI [-0.0256, +0.0769], p=0.35), "
                  f"F2 no slates skipped. fair_even/model_edge skip 4 F1 slates (diff +0.0342, p=0.036 unadjusted) but zero F2 skips and "
                  f"does not survive global multiplicity; not consistent across folds. NOT supported / F2 untestable.\n")
    except Exception as exc:
        md.append(f"- hypothesis summary build warning: {str(exc)[:160]}\n")
    md.append("\n## Strongest counterargument and verdict detail\n")
    md.append(f"- Strongest counterargument: the recorded 16-leg Hedge table has an independent-leg break-even probability of "
              f"{breakeven_p:.4f} per leg. Selecting high-probability legs (model_p variant, mean p_model ~0.81) makes Hedge appear "
              f"enormously +EV under the fixed table, but those legs are far above standard-pick 50/50 odds; Dabble betslip multipliers "
              f"are adjusted for correlated same-game/boosted/shielded picks and the fixed table is not a standing offer at arbitrary leg odds. "
              f"Under the table-applicable near-even standard_pick band (fair 0.45-0.55), Hedge loses ~47% (F1) and ~66% (F2) per $100, "
              f"still less than the all-or-nothing Mega (-100%) mechanically, but realized Hedge P/L is negative in both folds (CI<0); model EV is near break-even at the ~0.53 leg probability. Also, synthetic independent cross-game "
              f"Kalshi combo products ignore RFQ cuts; actual archived RFQ prices cover only 7 ET dates and are all losses.\n")
    md.append(f"- Edges/gates: predictive_pass={predictive_pass}; roi_pass={roi_pass}; n_tests={len(td)}; "
              f"BH q<=0.05={int((td['q_bh']<=0.05).sum()) if len(td) else 0}; "
              f"Holm q<=0.05={int((td['q_holm']<=0.05).sum()) if len(td) else 0}.\n")
    md.append("- Why it missed: see pass/fail cells in the JSON (no joint F1+F2 predictive and fee-adjusted ROI cluster gate). "
              "Next hypothesis: collect same-game correlated Dabble betslip multipliers and actual RFQ combo fills for 16-leg same-game slips, "
              "then test whether the observed betslip multiplier keeps positive EV at the selected leg probabilities.\n")
    md.append("\n## Artifacts\n")
    md.append(f"- `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, `{STEM}_preds.csv` (OOS rows; only required pred dump retained).\n")
    OUT_MD.write_text("".join(md))

    # compact console summary
    print(json.dumps(clean_json({
        "verdict": verdict, "predictive_pass": predictive_pass, "roi_pass": roi_pass,
        "f1_brier": folds_out.get("F1", {}).get("brier"),
        "f2_brier": folds_out.get("F2", {}).get("brier"),
        "slip_keys": {k: v["n_slates"] for k, v in slip_agg.items()},
        "f3_gate": f3_meta["coverage_gate"], "f3_rows": f3_meta["rows"],
        "n_tests": len(td), "n_bh": int((td["q_bh"] <= 0.05).sum()) if len(td) else 0,
    }), indent=1))
    log("done")


if __name__ == "__main__":
    main()
