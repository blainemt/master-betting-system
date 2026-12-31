#!/usr/bin/env python3
"""FBQ-978: Empirical-Bayes shrinkage of same-player stat-pair lifts by player archetype.

Research only. Read-only derived parquet inputs; no SQLite opened/written; no bets/APIs/live edits.
Preregistered primary test: EB-shrunk player-pair lift vs raw player-pair lift on OOS joint
log-loss across NBA historical walk-forward folds 2024-25 and 2025-26 (real-vig consensus_main).
"""
from __future__ import annotations

import gc
import glob
import json
import math
import os
import re
import time
import unicodedata
import warnings
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.special import gammaln

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
WORK = OUT / "fbq978_work"
WORK.mkdir(parents=True, exist_ok=True)
STUDY = "FBQ-978"
REPORT = OUT / "fbq978_stat_eb_shrinkage_same_player_pair_lifts.md"
METRICS = OUT / "fbq978_stat_eb_shrinkage_same_player_pair_lifts.json"
PREDS_CSV = OUT / "fbq978_stat_eb_shrinkage_same_player_pair_lifts_preds.csv"
PREREG = WORK / "preregistration.json"

# Verified derived inputs (all inside project; read-only)
HIST_PANEL = OUT / "fbq_ac1230_2_work/hist_panel.parquet"
NBA_BOX = OUT / "fbq_ac1229_1_work/inputs/nba_box.parquet"
NHL_BOX = OUT / "fbq_ac1229_1_work/inputs/nhl_box.parquet"
NHL_FEAT = OUT / "fs_nhl_contracts_features.parquet"
NBA_PROP = ROOT / "research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet"
PBP_BOX = ROOT / "research/feature_mart/pbp/nba_player_box.parquet"
PBP_STINTS = ROOT / "research/feature_mart/pbp/nba_stints.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
REAL_COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
SPLIT_JSON = OUT / "fbq911_canonical_dec2026_split.json"
SHARP_CONS_F3 = OUT / "gh039_work/inputs/sharp_cons_f3.parquet"

BAD_MMDD = {"11-28", "11-29"}
MAX_F3_DATE = "2026-12-27"
MIN_F3_DATE = "2026-12-03"
TAKER_RATE = 0.07
B_BOOT = 2000
SEED = 20261230
T0 = time.time()

NBA_MKTS = ["pts", "reb", "ast", "tpm"]
NBA_PAIRS = [("pts", "reb"), ("pts", "ast"), ("pts", "tpm"),
             ("reb", "ast"), ("reb", "tpm"), ("ast", "tpm")]


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def norm_key(s) -> str:
    """Canonical concatenated lowercase key (suffix tokens stripped), matches nba_box.key."""
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"[^a-z ]", " ", s)
    toks = [t for t in s.split() if t not in {"jr", "sr", "ii", "iii", "iv", "v"}]
    return "".join(toks)


def norm_sp(s) -> str:
    """Canonical space-separated lowercase name (suffix tokens stripped)."""
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"[^a-z ]", " ", s)
    toks = [t for t in s.split() if t not in {"jr", "sr", "ii", "iii", "iv", "v"}]
    return " ".join(toks)


def fee_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0) / 100.0


def logit(p, eps=1e-6):
    p = np.clip(np.asarray(p, dtype=float), eps, 1 - eps)
    return np.log(p / (1 - p))


def sigmoid(x):
    x = np.clip(np.asarray(x, dtype=float), -30, 30)
    return 1.0 / (1.0 + np.exp(-x))


def logloss(y, p):
    p = np.clip(np.asarray(p, float), 1e-12, 1 - 1e-12)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def brier(y, p):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))


def logloss_vec(y, p):
    p = np.clip(np.asarray(p, float), 1e-12, 1 - 1e-12)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier_vec(y, p):
    return (np.asarray(y, float) - np.asarray(p, float)) ** 2


def ece_bins(y, p, nbins=10):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 0, 1)
    bins = np.clip((p * nbins).astype(int), 0, nbins - 1)
    ece = 0.0; n = len(y)
    for b in range(nbins):
        m = bins == b
        if m.sum() > 0:
            ece += (m.sum() / n) * abs(y[m].mean() - p[m].mean())
    return float(ece)


def logistic_fit(y, X, offset, l2=1e-3):
    y = np.asarray(y, float); X = np.asarray(X, float); offset = np.asarray(offset, float)
    if X.ndim == 1:
        X = X.reshape(-1, 1)
    beta = np.zeros(X.shape[1])
    for _ in range(60):
        eta = offset + X @ beta
        p = sigmoid(eta)
        w = p * (1 - p) + 1e-9
        g = X.T @ (y - p) - l2 * beta
        H = -(X.T * w) @ X - l2 * np.eye(X.shape[1])
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        beta -= step
        if np.max(np.abs(step)) < 1e-7:
            break
    return beta


def cluster_sums(vals, clusters):
    codes, uniq = pd.factorize(pd.Series(clusters))
    return np.bincount(codes, weights=np.asarray(vals, float), minlength=len(uniq))


def cluster_boot_delta(y, p_base, p_new, clusters, metric="logloss", B=B_BOOT, seed=SEED):
    """Cluster bootstrap for mean(loss_base - loss_new); positive = new better."""
    y = np.asarray(y, float); p_base = np.asarray(p_base, float); p_new = np.asarray(p_new, float)
    if metric == "logloss":
        d = logloss_vec(y, p_base) - logloss_vec(y, p_new)
        mb, mn = logloss(y, p_base), logloss(y, p_new)
    else:
        d = brier_vec(y, p_base) - brier_vec(y, p_new)
        mb, mn = brier(y, p_base), brier(y, p_new)
    uniq = pd.unique(pd.Series(clusters).dropna())
    ds = cluster_sums(d, clusters)
    k = len(ds)
    if k == 0:
        return dict(delta=float("nan"), ci_lo=float("nan"), ci_hi=float("nan"), p=1.0,
                    base=mb, new=mn, n=len(d))
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, k, k)
        out[b] = ds[ii].sum() / len(d)
    lo, hi = np.percentile(out, [2.5, 97.5])
    p = float((np.sum(out <= 0) + 1) / (B + 1))
    return dict(delta=float(d.mean()), ci_lo=float(lo), ci_hi=float(hi), p=p,
                base=mb, new=mn, n=int(len(d)), clusters=int(k))


def cluster_boot_ratio(num, den, clusters, B=B_BOOT, seed=SEED):
    num = np.asarray(num, float); den = np.asarray(den, float)
    ns = cluster_sums(num, clusters); ds = cluster_sums(den, clusters)
    k = len(ns)
    if k == 0 or np.sum(den) == 0:
        return dict(value=float("nan"), ci_lo=float("nan"), ci_hi=float("nan"), p=1.0)
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, k, k)
        dd = ds[ii].sum()
        out[b] = ns[ii].sum() / dd if dd != 0 else np.nan
    out = out[np.isfinite(out)]
    if len(out) == 0:
        return dict(value=float("nan"), ci_lo=float("nan"), ci_hi=float("nan"), p=1.0)
    obs = float(np.sum(num) / np.sum(den))
    lo, hi = np.percentile(out, [2.5, 97.5])
    p = float((np.sum(out <= 0) + 1) / (len(out) + 1))
    return dict(value=obs, ci_lo=float(lo), ci_hi=float(hi), p=p, clusters=int(k))


def bh_holm(pvals):
    p = np.asarray(pvals, float); n = len(p)
    order = np.argsort(p)
    q = np.ones(n); prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * n / rank)
        q[i] = val; prev = val
    holm = np.ones(n); prev = 0.0
    for rank in range(1, n + 1):
        i = order[rank - 1]
        val = min(1.0, max(prev, p[i] * (n - rank + 1)))
        holm[i] = val; prev = val
    return q, holm


LEDGER = []


def add_ledger(**row):
    LEDGER.append(row)


def _prior_block(d, key, value_cols, minutes_col="min"):
    d = d.sort_values([key, "date_et"]).reset_index(drop=True)
    g = d.groupby(key, sort=False)
    prior_n = g.cumcount()
    d["prior_n"] = prior_n.to_numpy()
    for c in value_cols:
        s = pd.to_numeric(d[c], errors="coerce").fillna(0.0)
        d[c] = s
        d[f"cum_{c}"] = g[c].shift(1).cumsum().to_numpy()
        d[f"cum2_{c}"] = g[c].transform(lambda x: (x * x).shift(1).cumsum()).to_numpy()
        with np.errstate(divide="ignore", invalid="ignore"):
            mean = np.where(prior_n.to_numpy() > 0, d[f"cum_{c}"].to_numpy() / prior_n.to_numpy(), np.nan)
            var = np.where(prior_n.to_numpy() > 0,
                           d[f"cum2_{c}"].to_numpy() / prior_n.to_numpy() - mean * mean, np.nan)
        d[f"prior_{c}_mean"] = mean
        d[f"prior_{c}_std"] = np.sqrt(np.clip(var, 0.0, None))
        d.drop(columns=[f"cum2_{c}"], inplace=True)
    d["prior_min_trend5"] = (g[minutes_col].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean()).to_numpy()
                              - d["prior_min_mean"].to_numpy())
    prev = g["date_et"].shift(1)
    rd = (pd.to_datetime(d["date_et"]) - pd.to_datetime(prev)).dt.days
    d["rest_days"] = rd.clip(lower=0, upper=14).to_numpy()
    return d


def load_nba_box():
    con = duckdb.connect(config={"memory_limit": "250MB", "threads": 1})
    b = con.execute(f"""
        SELECT season_label, date_et, gid, pid, team, starter, dnp, min, pts, reb, ast, tpm, key
        FROM read_parquet('{NBA_BOX}')
    """).df()
    con.close()
    for c in ["starter", "dnp", "min", "pts", "reb", "ast", "tpm"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b["gid"] = b["gid"].astype(str); b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str); b["season_label"] = b["season_label"].astype(str)
    b["nk"] = b["key"].map(norm_key)
    played = b[(b["dnp"] == 0) & (b["min"] > 0)].copy()
    played = played.drop_duplicates(["pid", "date_et"], keep="first")
    played["usage"] = (played["pts"] + played["reb"] + played["ast"]) / played["min"].clip(lower=1.0)
    daily = _prior_block(played, "pid", ["min", "pts", "reb", "ast", "tpm", "starter", "usage"], "min")
    return b, daily


def load_nhl_box():
    con = duckdb.connect(config={"memory_limit": "250MB", "threads": 1})
    b = con.execute(f"""
        SELECT gid, pid, date_et, season, team, opp, home, cur_toi, y_points, y_goals, y_assists
        FROM read_parquet('{NHL_BOX}')
    """).df()
    con.close()
    b["gid"] = b["gid"].astype(str); b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str); b["season"] = b["season"].astype(str)
    for c in ["cur_toi", "y_points", "y_goals", "y_assists"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    d = b.drop_duplicates(["pid", "date_et"], keep="first").copy()
    d["min"] = d["cur_toi"]
    d["points"] = d["y_points"]
    d["usage"] = d["y_points"] / d["cur_toi"].clip(lower=1.0) * 60.0
    daily = _prior_block(d, "pid", ["min", "points", "usage"], "min")
    return b, daily


def make_arch_map(daily, train_seasons, season_col, kind="nba"):
    d = daily[daily[season_col].astype(str).isin([str(s) for s in train_seasons])].copy()
    if len(d) == 0:
        return {"labels": {}, "cutoffs": {}, "counts": {}}
    g = d.groupby("pid").agg(n=("min", "size"), mean_min=("min", "mean"), mean_usage=("usage", "mean"))
    g = g[g["n"] >= 3]
    if len(g) < 6:
        return {"labels": {}, "cutoffs": {}, "counts": {}}
    c1, c2 = g["mean_min"].quantile([1.0 / 3.0, 2.0 / 3.0]).tolist()
    ucut = float(g["mean_usage"].median())
    labels = {}
    for pid, row in g.iterrows():
        mt = "low" if row["mean_min"] < c1 else ("mid" if row["mean_min"] < c2 else "high")
        ut = "low" if row["mean_usage"] < ucut else "high"
        labels[str(pid)] = f"{mt}_{ut}"
    counts = pd.Series(list(labels.values())).value_counts().to_dict()
    return {"labels": labels, "cutoffs": {"min_cut1": float(c1), "min_cut2": float(c2),
            "usage_cut": ucut}, "counts": counts, "n_players": int(len(labels)),
            "kind": kind, "train_seasons": list(train_seasons)}


def attach_arch(df, arch_map, key="pid"):
    labels = arch_map.get("labels", {})
    df["arch"] = df[key].astype(str).map(labels).fillna("unk")
    return df


def build_prop_nba_leg_agg():
    con = duckdb.connect(config={"memory_limit": "250MB", "threads": 1})
    q = f"""
    WITH x AS (
      SELECT b.* FROM read_parquet('{NBA_PROP}') b
      JOIN (SELECT event_id, MAX(snapshot_ts) ms FROM read_parquet('{NBA_PROP}')
            WHERE is_pregame AND snapshot_ts IS NOT NULL GROUP BY 1) l
      ON b.event_id = l.event_id AND b.snapshot_ts = l.ms
      WHERE b.is_pregame
    ), modal AS (
      SELECT event_id, player, market, line FROM (
        SELECT event_id, player, market, line, COUNT(DISTINCT book) nb,
               ROW_NUMBER() OVER (PARTITION BY event_id, player, market
                                  ORDER BY COUNT(DISTINCT book) DESC, line) rn
        FROM x GROUP BY 1,2,3,4
      ) WHERE rn = 1
    )
    SELECT x.slate_date_et AS date, x.player, x.market, x.line,
           COUNT(DISTINCT x.book) AS n_books, AVG(x.vig) AS avg_vig,
           AVG(x.hours_before_commence) AS hrs
    FROM x JOIN modal m ON x.event_id=m.event_id AND x.player=m.player
      AND x.market=m.market AND x.line=m.line
    GROUP BY 1,2,3,4
    """
    a = con.execute(q).df()
    con.close()
    a["pk"] = a["player"].map(norm_sp)
    mmap = {"player_points": "pts", "player_rebounds": "reb",
            "player_assists": "ast", "player_threes": "tpm"}
    a["market"] = a["market"].map(mmap)
    a["date"] = a["date"].astype(str)
    a = a[["date", "pk", "market", "line", "n_books", "avg_vig", "hrs"]]
    a = a.drop_duplicates(["date", "pk", "market", "line"], keep="first")
    return a


def build_hist_nba(box_all, box_daily):
    con = duckdb.connect(config={"memory_limit": "250MB", "threads": 1})
    h = con.execute(f"""
        SELECT date, season, gid, player_key, market, side, line, fair, ask, hit, actual, price_source
        FROM read_parquet('{HIST_PANEL}')
        WHERE sport='NBA' AND market IN ('pts','reb','ast','tpm') AND side IN ('YES','NO')
    """).df()
    con.close()
    h["date"] = h["date"].astype(str); h["gid"] = h["gid"].astype(str)
    h["season"] = h["season"].astype(str)
    h = h[~h["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    assert (h["price_source"] == "consensus_main").all(), "NBA hist must be consensus_main only"
    h["pk"] = h["player_key"].map(norm_sp)
    h["nk"] = h["pk"].map(lambda s: s.replace(" ", ""))
    h["fair"] = pd.to_numeric(h["fair"], errors="coerce")
    h["ask"] = pd.to_numeric(h["ask"], errors="coerce")
    h["hit"] = pd.to_numeric(h["hit"], errors="coerce")
    h["line"] = pd.to_numeric(h["line"], errors="coerce")
    h["actual"] = pd.to_numeric(h["actual"], errors="coerce")
    base = h[h["side"] == "YES"].drop_duplicates(["date", "gid", "pk", "market"]).copy()
    no = h[h["side"] == "NO"].drop_duplicates(["date", "gid", "pk", "market"]).copy()
    no = no[["date", "gid", "pk", "market", "fair", "ask", "hit"]].rename(columns={
        "fair": "fair_no", "ask": "ask_no", "hit": "hit_no"})
    legs = base.merge(no, on=["date", "gid", "pk", "market"], how="inner", validate="one_to_one")
    legs = legs.rename(columns={"fair": "fair_yes", "ask": "ask_yes", "hit": "hit_yes"})
    legs = legs.drop_duplicates(["date", "gid", "pk", "market"])
    # Match to box for pid, DNP and minutes
    bx = box_all[["gid", "pid", "nk", "date_et", "season_label", "team", "dnp", "min", "starter"]].copy()
    bx = bx.drop_duplicates(["gid", "nk"], keep="first")
    legs = legs.merge(bx, on=["gid", "nk"], how="left", suffixes=("", "_box"))
    match_rate = float(legs["pid"].notna().mean())
    date_match = float((legs.loc[legs["date_et"].notna(), "date_et"] == legs.loc[legs["date_et"].notna(), "date"]).mean()) if legs["date_et"].notna().any() else float("nan")
    n_before = len(legs)
    legs = legs[(legs["dnp"] == 0) & (legs["min"] > 0)].copy()
    n_after_dnp = len(legs)
    # market microstructure props merged by date/pk/market/line
    prop = build_prop_nba_leg_agg()
    legs["line_r"] = legs["line"].round(4)
    prop["line_r"] = prop["line"].round(4)
    prop = prop[["date", "pk", "market", "line_r", "n_books", "avg_vig", "hrs"]]
    prop = prop.drop_duplicates(["date", "pk", "market", "line_r"], keep="first")
    legs = legs.merge(prop, on=["date", "pk", "market", "line_r"], how="left", validate="many_to_one")
    prop_match = float(legs["n_books"].notna().mean())
    legs = legs.drop(columns=["line_r"])
    legs["pid"] = legs["pid"].astype(str)
    # build pairs
    pair_rows = []
    for m1, m2 in NBA_PAIRS:
        a = legs[legs["market"] == m1].copy()
        b = legs[legs["market"] == m2].copy()
        keep = ["date", "season", "gid", "pid", "pk", "nk", "line", "actual",
                "fair_yes", "ask_yes", "hit_yes", "fair_no", "ask_no", "hit_no",
                "n_books", "avg_vig", "hrs", "min", "starter"]
        a = a[keep]; b = b[keep]
        m = a.merge(b, on=["date", "season", "gid", "pid", "pk", "nk"], how="inner", suffixes=("_1", "_2"))
        if len(m) == 0:
            continue
        for d in ["over", "under"]:
            if d == "over":
                q1 = m["fair_yes_1"].to_numpy(float); q2 = m["fair_yes_2"].to_numpy(float)
                y1 = m["hit_yes_1"].to_numpy(float); y2 = m["hit_yes_2"].to_numpy(float)
                a1 = m["ask_yes_1"].to_numpy(float); a2 = m["ask_yes_2"].to_numpy(float)
            else:
                q1 = m["fair_no_1"].to_numpy(float); q2 = m["fair_no_2"].to_numpy(float)
                y1 = m["hit_no_1"].to_numpy(float); y2 = m["hit_no_2"].to_numpy(float)
                a1 = m["ask_no_1"].to_numpy(float); a2 = m["ask_no_2"].to_numpy(float)
            out = pd.DataFrame({
                "sport": "NBA", "date": m["date"].to_numpy(), "season": m["season"].to_numpy(),
                "gid": m["gid"].to_numpy(), "pid": m["pid"].to_numpy(),
                "pk": m["pk"].to_numpy(), "pair": f"{m1}+{m2}", "dir": d,
                "b": np.clip(q1 * q2, 1e-6, 1 - 1e-6),
                "y": (y1 * y2).astype(int),
                "ask_prod": a1 * a2,
                "line1": m["line_1"].to_numpy(float), "line2": m["line_2"].to_numpy(float),
                "m1": m1, "m2": m2,
                "prop_n_books_avg": 0.5 * (m["n_books_1"].to_numpy(float) + m["n_books_2"].to_numpy(float)),
                "prop_vig_avg": 0.5 * (m["avg_vig_1"].to_numpy(float) + m["avg_vig_2"].to_numpy(float)),
                "prop_hours_avg": 0.5 * (m["hrs_1"].to_numpy(float) + m["hrs_2"].to_numpy(float)),
                "min": m["min_1"].to_numpy(float),
                "starter": m["starter_1"].to_numpy(float),
            })
            pair_rows.append(out)
    pairs = pd.concat(pair_rows, ignore_index=True)
    # as-of box prior features on exact (pid,date)
    feat_cols = ["pid", "date_et", "prior_n", "prior_min_mean", "prior_min_std",
                 "prior_starter_mean", "prior_usage_mean", "prior_usage_std", "prior_min_trend5", "rest_days",
                 "prior_pts_mean", "prior_pts_std", "prior_reb_mean", "prior_reb_std",
                 "prior_ast_mean", "prior_ast_std", "prior_tpm_mean", "prior_tpm_std"]
    f = box_daily[feat_cols].copy()
    f["date_et"] = f["date_et"].astype(str); f["pid"] = f["pid"].astype(str)
    f = f.drop_duplicates(["pid", "date_et"], keep="first")
    pairs = pairs.merge(f, left_on=["pid", "date"], right_on=["pid", "date_et"], how="left")
    pairs["et_date"] = pairs["date"].astype(str)
    pairs["fold"] = pairs["season"]
    pairs = pairs.drop(columns=["date_et"], errors="ignore")
    # box-derived candidate features
    pairs["box_minutes_cv_prior"] = pairs["prior_min_std"] / pairs["prior_min_mean"].replace(0, np.nan)
    pairs["box_starter_rate_prior"] = pairs["prior_starter_mean"]
    pairs["box_minutes_trend5_prior"] = pairs["prior_min_trend5"]
    pairs["box_usage_cv_prior"] = pairs["prior_usage_std"] / pairs["prior_usage_mean"].replace(0, np.nan)
    pairs["box_rest_days_prior"] = pairs["rest_days"]
    # line gap z vs prior mean/std of actual stat for each leg (pair-specific m1/m2)
    line_gap = np.full(len(pairs), np.nan)
    for (m1, m2), grp in pairs.groupby(["m1", "m2"], sort=False):
        idx = grp.index.to_numpy()
        z1 = (grp["line1"].to_numpy(float) - grp[f"prior_{m1}_mean"].to_numpy(float)) / np.where(
            grp[f"prior_{m1}_std"].to_numpy(float) > 1e-6, grp[f"prior_{m1}_std"].to_numpy(float), np.nan)
        z2 = (grp["line2"].to_numpy(float) - grp[f"prior_{m2}_mean"].to_numpy(float)) / np.where(
            grp[f"prior_{m2}_std"].to_numpy(float) > 1e-6, grp[f"prior_{m2}_std"].to_numpy(float), np.nan)
        line_gap[idx] = 0.5 * (z1 + z2)
    pairs["box_line_gap_z_prior"] = line_gap
    audit = {
        "legs_all": int(n_after_dnp), "n_before_dnp": int(n_before), "dnp_excluded": int(n_before - n_after_dnp),
        "box_match_rate": match_rate, "box_date_match": date_match,
        "prop_leg_match_rate": prop_match, "pairs": int(len(pairs)),
        "dates": int(pairs["date"].nunique()), "games": int(pairs["gid"].nunique()),
        "players": int(pairs["pid"].nunique()),
        "seasons": {k: int(v) for k, v in pairs.groupby("season").size().items()},
        "season_dates": {k: int(v) for k, v in pairs.groupby("season")["date"].nunique().items()},
        "price_source": "consensus_main only; translated_main_fair rows=0",
    }
    return pairs, audit


def build_hist_nhl(box_daily):
    con = duckdb.connect(config={"memory_limit": "250MB", "threads": 1})
    q = f"""
    WITH r AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY gid, pid, market
              ORDER BY modal DESC, books DESC, abs(market_p-0.5) ASC) rn
      FROM read_parquet('{NHL_FEAT}')
      WHERE join_ok AND market IN ('player_points','player_shots_on_goal')
    )
    SELECT gid, pid, player, market, line, date, season, actual, y, books,
           market_p, over_decimal, under_decimal, modal, join_ok, outcome_match
    FROM r WHERE rn=1
    """
    h = con.execute(q).df()
    con.close()
    h["gid"] = h["gid"].astype(str); h["pid"] = h["pid"].astype(str)
    h["date"] = h["date"].astype(str); h["season"] = h["season"].astype(str)
    h = h[~h["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    h = h[(h["y"].isin([0, 1])) & h["outcome_match"].fillna(False)].copy()
    for c in ["line", "market_p", "over_decimal", "under_decimal", "actual"]:
        h[c] = pd.to_numeric(h[c], errors="coerce")
    h = h[(h["market_p"] > 0) & (h["market_p"] < 1) &
          (h["over_decimal"] > 1) & (h["under_decimal"] > 1)].copy()
    h["fair_yes"] = h["market_p"]
    h["fair_no"] = 1.0 - h["market_p"]
    h["ask_yes"] = 1.0 / h["over_decimal"]
    h["ask_no"] = 1.0 / h["under_decimal"]
    h["hit_yes"] = h["y"].astype(float)
    h["hit_no"] = 1.0 - h["hit_yes"]
    pts = h[h["market"] == "player_points"].copy()
    sog = h[h["market"] == "player_shots_on_goal"].copy()
    keep = ["date", "season", "gid", "pid", "line", "actual", "fair_yes", "fair_no",
            "ask_yes", "ask_no", "hit_yes", "hit_no"]
    m = pts[keep].merge(sog[keep], on=["date", "season", "gid", "pid"], how="inner", suffixes=("_1", "_2"))
    pair_rows = []
    for d in ["over", "under"]:
        if d == "over":
            q1 = m["fair_yes_1"].to_numpy(float); q2 = m["fair_yes_2"].to_numpy(float)
            y1 = m["hit_yes_1"].to_numpy(float); y2 = m["hit_yes_2"].to_numpy(float)
            a1 = m["ask_yes_1"].to_numpy(float); a2 = m["ask_yes_2"].to_numpy(float)
        else:
            q1 = m["fair_no_1"].to_numpy(float); q2 = m["fair_no_2"].to_numpy(float)
            y1 = m["hit_no_1"].to_numpy(float); y2 = m["hit_no_2"].to_numpy(float)
            a1 = m["ask_no_1"].to_numpy(float); a2 = m["ask_no_2"].to_numpy(float)
        pair_rows.append(pd.DataFrame({
            "sport": "NHL", "date": m["date"].to_numpy(), "season": m["season"].to_numpy(),
            "gid": m["gid"].to_numpy(), "pid": m["pid"].to_numpy(), "pk": m["pid"].to_numpy(),
            "pair": "points+sog", "dir": d,
            "b": np.clip(q1 * q2, 1e-6, 1 - 1e-6), "y": (y1 * y2).astype(int),
            "ask_prod": a1 * a2, "line1": m["line_1"].to_numpy(float),
            "line2": m["line_2"].to_numpy(float), "m1": "points", "m2": "sog",
        }))
    pairs = pd.concat(pair_rows, ignore_index=True)
    feat_cols = ["pid", "date_et", "prior_n", "prior_min_mean", "prior_min_std",
                 "prior_usage_mean", "prior_usage_std", "prior_min_trend5", "rest_days"]
    f = box_daily[feat_cols].copy()
    f["date_et"] = f["date_et"].astype(str); f["pid"] = f["pid"].astype(str)
    f = f.drop_duplicates(["pid", "date_et"], keep="first")
    pairs = pairs.merge(f, left_on=["pid", "date"], right_on=["pid", "date_et"], how="left")
    pairs["et_date"] = pairs["date"].astype(str)
    pairs["fold"] = pairs["season"]
    pairs = pairs.drop(columns=["date_et"], errors="ignore")
    pairs["nhl_toi_cv_prior"] = pairs["prior_min_std"] / pairs["prior_min_mean"].replace(0, np.nan)
    pairs["nhl_points60_prior"] = pairs["prior_usage_mean"]
    pairs["nhl_rest_days_prior"] = pairs["rest_days"]
    audit = {
        "legs": int(len(h)), "pairs": int(len(pairs)), "dates": int(pairs["date"].nunique()),
        "games": int(pairs["gid"].nunique()), "players": int(pairs["pid"].nunique()),
        "seasons": {k: int(v) for k, v in pairs.groupby("season").size().items()},
        "season_dates": {k: int(v) for k, v in pairs.groupby("season")["date"].nunique().items()},
        "main_line_rule": "modal desc, books desc, abs(market_p-0.5) asc per gid/pid/market",
        "price_source": "real-vig book contract (market_p fair; asks 1/over_decimal,1/under_decimal); translated_main_fair rows=0",
    }
    return pairs, audit


def load_final_results():
    res = {}
    rows = 0
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            rows += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                t = str(o.get("ticker", ""))
                if t:
                    res[t] = int(o["result"] == "yes")
    return res, rows


def audit_f3_coverage(res):
    files = sorted(glob.glob(QUOTE_GLOB))
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in files) + "]"
    con = duckdb.connect(config={"memory_limit": "300MB", "threads": 1})
    con.register("res_df", pd.DataFrame({"ticker": list(res.keys()), "res_y": list(res.values())}))
    q = f"""
    WITH q AS (
      SELECT ticker, series, sport, side, game_key,
             CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date
      FROM read_parquet({farr}, union_by_name=true)
      WHERE pregame AND ask_valid AND minutes_to_tip > 0 AND game_start_utc IS NOT NULL
    ), j AS (SELECT q.* FROM q JOIN res_df USING(ticker))
    SELECT count(*) legs, count(DISTINCT ticker) tickers, count(DISTINCT game_key) games,
           count(DISTINCT slate_date) et_dates, min(slate_date) mn, max(slate_date) mx
    FROM j
    WHERE slate_date BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
      AND substr(CAST(slate_date AS VARCHAR), 6, 5) NOT IN ('11-28','11-29')
    """
    cov = con.execute(q).fetchdf().iloc[0].to_dict()
    qn = f"""
    WITH q AS (
      SELECT ticker, series, sport, side, game_key,
             CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date
      FROM read_parquet({farr}, union_by_name=true)
      WHERE pregame AND ask_valid AND minutes_to_tip > 0 AND game_start_utc IS NOT NULL
        AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
    ), j AS (SELECT q.* FROM q JOIN res_df USING(ticker))
    SELECT count(*) legs, count(DISTINCT ticker) tickers, count(DISTINCT game_key) games,
           count(DISTINCT slate_date) et_dates, min(slate_date) mn, max(slate_date) mx
    FROM j
    WHERE slate_date BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
      AND substr(CAST(slate_date AS VARCHAR), 6, 5) NOT IN ('11-28','11-29')
    """
    cov_nba = con.execute(qn).fetchdf().iloc[0].to_dict()
    con.close()
    out = {"files": len(files), "global": {k: (str(v) if hasattr(v, "isoformat") or not isinstance(v, (int, float, np.integer, np.floating)) else v) for k, v in cov.items()},
           "nba_prop": {k: (str(v) if hasattr(v, "isoformat") or not isinstance(v, (int, float, np.integer, np.floating)) else v) for k, v in cov_nba.items()}}
    out["gate_15_dates_23k_legs"] = bool(int(cov["et_dates"]) >= 15 and int(cov["legs"]) >= 23000)
    return out


def _norm_sql(col):
    return (f"replace(regexp_replace(trim(regexp_replace(lower({col}), '[^a-z]+', ' ', 'g')), "
            f"' (jr|sr|ii|iii|iv)$', '', 'g'), ' ', '')")


def build_f3_nba(res):
    files = sorted(glob.glob(QUOTE_GLOB))
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in files) + "]"
    con = duckdb.connect(config={"memory_limit": "350MB", "threads": 1})
    con.register("res_df", pd.DataFrame({"ticker": list(res.keys()), "res_y": list(res.values())}))
    con.execute("CREATE TEMP TABLE res_t AS SELECT ticker, res_y FROM res_df")
    # box keys temp table
    con.execute(f"""
      CREATE TEMP TABLE box_k AS
      SELECT gid, pid, date_et AS box_date, dnp, min, pts, reb, ast, tpm,
             regexp_replace(lower(key), '[^a-z]', '', 'g') AS nk
      FROM read_parquet('{NBA_BOX}')
    """)
    nk_expr = _norm_sql("r.player")
    con.execute(f"""
      CREATE TEMP TABLE f3_legs AS
      WITH b AS (
        SELECT ticker, series, snapshot_ts_utc, player, team, game_id, line, side,
               yes_bid, yes_ask, no_bid, no_ask, minutes_to_tip, volume, open_interest,
               CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date
        FROM read_parquet({farr}, union_by_name=true)
        WHERE series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
          AND pregame AND ask_valid AND minutes_to_tip BETWEEN 5 AND 240
          AND game_start_utc IS NOT NULL
          AND ticker IN (SELECT ticker FROM res_t)
      ), y AS (SELECT * FROM b WHERE lower(side)='yes'),
         n AS (SELECT * FROM b WHERE lower(side)='no'),
         p AS (
           SELECT y.ticker, y.series, y.snapshot_ts_utc, y.player, y.team, y.game_id, y.line, y.slate_date,
                  y.yes_bid, y.yes_ask, n.no_bid, n.no_ask, y.minutes_to_tip, y.volume, y.open_interest,
                  0.5*((y.yes_bid+y.yes_ask)/2 + 1 - ((n.no_bid+n.no_ask)/2)) AS mid_yes,
                  (y.yes_ask-y.yes_bid) AS spr_yes, (n.no_ask-n.no_bid) AS spr_no
           FROM y JOIN n ON y.ticker=n.ticker AND y.snapshot_ts_utc=n.snapshot_ts_utc
         ), ranked AS (
           SELECT *, ROW_NUMBER() OVER (PARTITION BY game_id, player, series, snapshot_ts_utc
                                        ORDER BY abs(no_ask-0.5), line) rn
           FROM p
           WHERE yes_bid>=0 AND no_bid>=0
             AND spr_yes BETWEEN -1e-9 AND 0.05+1e-9
             AND spr_no BETWEEN -1e-9 AND 0.05+1e-9
             AND yes_ask BETWEEN 0.05 AND 0.95 AND no_ask BETWEEN 0.05 AND 0.95
             AND mid_yes BETWEEN 0 AND 1
         )
      SELECT r.*, CASE r.series WHEN 'KXNBAPTS' THEN 'pts' WHEN 'KXNBAREB' THEN 'reb'
                                 WHEN 'KXNBAAST' THEN 'ast' ELSE 'tpm' END AS mk,
             res_t.res_y AS y_yes, {nk_expr} AS nk
      FROM ranked r JOIN res_t ON r.ticker=res_t.ticker
      WHERE rn=1 AND r.slate_date BETWEEN DATE '{MIN_F3_DATE}' AND DATE '{MAX_F3_DATE}'
        AND substr(CAST(r.slate_date AS VARCHAR), 6, 5) NOT IN ('11-28','11-29')
    """)
    n_legs_raw = int(con.execute("SELECT count(*) FROM f3_legs").fetchone()[0])
    con.execute("""
      CREATE TEMP TABLE f3_legs_valid AS
      SELECT l.*, b.pid, b.box_date, b.dnp, b.min,
             b.pts, b.reb, b.ast, b.tpm,
             CASE l.mk WHEN 'pts' THEN b.pts WHEN 'reb' THEN b.reb
                       WHEN 'ast' THEN b.ast ELSE b.tpm END AS actual_stat
      FROM f3_legs l JOIN box_k b ON l.game_id=b.gid AND l.nk=b.nk
    """)
    n_legs_matched = int(con.execute("SELECT count(*) FROM f3_legs_valid").fetchone()[0])
    con.execute("""
      CREATE TEMP TABLE f3_legs_f AS
      SELECT * FROM f3_legs_valid
      WHERE dnp=0 AND min>0
        AND ((y_yes=1 AND actual_stat > line) OR (y_yes=0 AND actual_stat <= line))
    """)
    n_legs_valid = int(con.execute("SELECT count(*) FROM f3_legs_f").fetchone()[0])
    settle_match = float(con.execute("""
      SELECT AVG(CASE WHEN ((y_yes=1 AND actual_stat > line) OR (y_yes=0 AND actual_stat <= line)) THEN 1.0 ELSE 0.0 END)
      FROM f3_legs_valid
    """).fetchone()[0]) if n_legs_matched else float("nan")
    mism = con.execute("""
      SELECT mk, COUNT(*) AS n,
             AVG(CASE WHEN ((y_yes=1 AND actual_stat > line) OR (y_yes=0 AND actual_stat <= line)) THEN 1.0 ELSE 0.0 END) AS match_rate
      FROM f3_legs_valid GROUP BY 1 ORDER BY 1
    """).df() if n_legs_matched else pd.DataFrame()
    box_date_match = float(con.execute("""
      SELECT AVG(CASE WHEN CAST(box_date AS VARCHAR)=CAST(slate_date AS VARCHAR) THEN 1.0 ELSE 0.0 END)
      FROM f3_legs_valid
    """).fetchone()[0]) if n_legs_matched else float("nan")
    q = """
    WITH legs AS (SELECT * FROM f3_legs_f),
    base AS (
      SELECT a.game_id, a.slate_date AS et_date, a.player, a.nk, a.pid, a.snapshot_ts_utc,
             a.mk AS mk1, b.mk AS mk2,
             least(a.mk, b.mk) || '+' || greatest(a.mk, b.mk) AS pair,
             a.line AS line1, b.line AS line2, a.ticker AS ticker1, b.ticker AS ticker2,
             a.minutes_to_tip, a.team, a.volume AS vol1, b.volume AS vol2,
             a.open_interest AS oi1, b.open_interest AS oi2
      FROM legs a JOIN legs b ON a.game_id=b.game_id AND a.nk=b.nk
        AND a.snapshot_ts_utc=b.snapshot_ts_utc AND a.mk < b.mk
    ),
    ov AS (
      SELECT a.game_id, a.slate_date AS et_date, a.player, a.nk, a.pid, a.snapshot_ts_utc,
             a.mk AS mk1, b.mk AS mk2, least(a.mk,b.mk)||'+'||greatest(a.mk,b.mk) AS pair,
             'over' AS dir, a.line AS line1, b.line AS line2, a.ticker AS ticker1, b.ticker AS ticker2,
             a.minutes_to_tip, a.team, a.volume AS vol1, b.volume AS vol2,
             a.open_interest AS oi1, b.open_interest AS oi2,
             a.mid_yes AS q1, b.mid_yes AS q2,
             a.yes_ask AS ask1, b.yes_ask AS ask2,
             a.yes_bid AS bid1, a.yes_bid AS bid2,
             CASE WHEN a.y_yes=1 AND b.y_yes=1 THEN 1 ELSE 0 END AS y,
             a.y_yes AS y1, b.y_yes AS y2
      FROM legs a JOIN legs b ON a.game_id=b.game_id AND a.nk=b.nk
        AND a.snapshot_ts_utc=b.snapshot_ts_utc AND a.mk < b.mk
    ),
    un AS (
      SELECT a.game_id, a.slate_date AS et_date, a.player, a.nk, a.pid, a.snapshot_ts_utc,
             a.mk AS mk1, b.mk AS mk2, least(a.mk,b.mk)||'+'||greatest(a.mk,b.mk) AS pair, 'under' AS dir,
             a.line AS line1, b.line AS line2, a.ticker AS ticker1, b.ticker AS ticker2,
             a.minutes_to_tip, a.team, a.volume AS vol1, b.volume AS vol2,
             a.open_interest AS oi1, b.open_interest AS oi2,
             1-a.mid_yes AS q1, 1-b.mid_yes AS q2,
             a.no_ask AS ask1, b.no_ask AS ask2,
             a.no_bid AS bid1, b.no_bid AS bid2,
             CASE WHEN a.y_yes=0 AND b.y_yes=0 THEN 1 ELSE 0 END AS y,
             1-a.y_yes AS y1, 1-b.y_yes AS y2
      FROM legs a JOIN legs b ON a.game_id=b.game_id AND a.nk=b.nk
        AND a.snapshot_ts_utc=b.snapshot_ts_utc AND a.mk < b.mk
    ),
    allp AS (SELECT * FROM ov UNION ALL SELECT * FROM un),
    ranked AS (SELECT *, ROW_NUMBER() OVER (PARTITION BY game_id, nk, pair, dir
                                            ORDER BY snapshot_ts_utc DESC) rn FROM allp)
    SELECT *, q1*q2 AS b, ask1*ask2 AS ask_prod,
           (ask1 BETWEEN 0.20 AND 0.80) AND (ask2 BETWEEN 0.20 AND 0.80) AS in_band,
           0.5*((ask1-bid1)+(ask2-bid2)) AS ks_spread_avg,
           0.5*(ln(1+COALESCE(vol1,0))+ln(1+COALESCE(vol2,0))) AS ks_log_volume_avg,
           0.5*(ln(1+COALESCE(oi1,0))+ln(1+COALESCE(oi2,0))) AS ks_log_oi_avg
    FROM ranked WHERE rn=1
    ORDER BY et_date, game_id, nk, pair, dir
    """
    pairs = con.execute(q).df()
    con.close()
    pairs["et_date"] = pairs["et_date"].astype(str)
    pairs["game_id"] = pairs["game_id"].astype(str); pairs["gid"] = pairs["game_id"]
    pairs["pid"] = pairs["pid"].astype(str)
    pairs["fold"] = ""
    pairs["ks_minutes_to_tip"] = pd.to_numeric(pairs["minutes_to_tip"], errors="coerce")
    # canonical Design B fold/test assignment
    split = json.load(open(SPLIT_JSON))
    folds = split["designs"]["B"]["folds"]
    for f in folds:
        m = (pairs["et_date"] >= f["test_start"]) & (pairs["et_date"] <= f["test_end"])
        pairs.loc[m, "fold"] = f"fold{f['fold']}"
    pairs["fold_num"] = pairs["fold"].str.replace("fold", "", regex=False)
    pairs["fold_num"] = pd.to_numeric(pairs["fold_num"], errors="coerce")
    pairs["et_date"] = pairs["et_date"].astype(str)
    audit = {
        "legs_raw": n_legs_raw, "legs_box_matched": n_legs_matched,
        "legs_valid_after_dnp_settlement": n_legs_valid,
        "box_match_rate": float(n_legs_matched / n_legs_raw) if n_legs_raw else float("nan"),
        "settlement_box_match": settle_match, "box_date_match": box_date_match,
        "settlement_match_by_mk": {str(r["mk"]): {"n": int(r["n"]), "match_rate": float(r["match_rate"])}
                                   for _, r in mism.iterrows()},
        "pairs_all": int(len(pairs)), "pairs_in_band": int(pairs["in_band"].sum()),
        "dates_all": int(pairs["et_date"].nunique()),
        "dates_in_band": int(pairs.loc[pairs["in_band"], "et_date"].nunique()),
        "games_all": int(pairs["game_id"].nunique()),
        "players_all": int(pairs["pid"].nunique()),
        "fold_counts": {str(k): int(v) for k, v in pairs.groupby("fold").size().items()},
        "in_band_fold_counts": {str(k): int(v) for k, v in pairs[pairs["in_band"]].groupby("fold").size().items()},
        "in_band_test_dates": int(pairs[(pairs["in_band"]) & (pairs["fold_num"].notna())]["et_date"].nunique()),
        "ask_band_primary": "[0.20,0.80] chosen-side ask both legs",
        "spread_filter": ">=0 and <=0.05 both yes and no legs",
    }
    return pairs, audit, split


def attach_f3_extras(pairs, box_daily, box_all, pbp_daily, arch_map):
    # box prior features as-of (pid, date)
    feat_cols = ["pid", "date_et", "prior_n", "prior_min_mean", "prior_min_std",
                 "prior_starter_mean", "prior_usage_mean", "prior_usage_std",
                 "prior_min_trend5", "rest_days", "prior_pts_mean", "prior_pts_std",
                 "prior_reb_mean", "prior_reb_std", "prior_ast_mean", "prior_ast_std",
                 "prior_tpm_mean", "prior_tpm_std"]
    f = box_daily[feat_cols].copy()
    f["date_et"] = f["date_et"].astype(str); f["pid"] = f["pid"].astype(str)
    f = f.drop_duplicates(["pid", "date_et"], keep="first")
    pairs = pairs.merge(f, left_on=["pid", "et_date"], right_on=["pid", "date_et"], how="left")
    pairs = pairs.drop(columns=["date_et"], errors="ignore")
    pairs["box_minutes_cv_prior"] = pairs["prior_min_std"] / pairs["prior_min_mean"].replace(0, np.nan)
    pairs["box_starter_rate_prior"] = pairs["prior_starter_mean"]
    pairs["box_minutes_trend5_prior"] = pairs["prior_min_trend5"]
    pairs["box_usage_cv_prior"] = pairs["prior_usage_std"] / pairs["prior_usage_mean"].replace(0, np.nan)
    pairs["box_rest_days_prior"] = pairs["rest_days"]
    line_gap = np.full(len(pairs), np.nan)
    for (m1, m2), grp in pairs.groupby(["mk1", "mk2"], sort=False):
        idx = grp.index.to_numpy()
        p1 = grp[f"prior_{m1}_mean"].to_numpy(float); s1 = grp[f"prior_{m1}_std"].to_numpy(float)
        p2 = grp[f"prior_{m2}_mean"].to_numpy(float); s2 = grp[f"prior_{m2}_std"].to_numpy(float)
        z1 = (grp["line1"].to_numpy(float) - p1) / np.where(s1 > 1e-6, s1, np.nan)
        z2 = (grp["line2"].to_numpy(float) - p2) / np.where(s2 > 1e-6, s2, np.nan)
        line_gap[idx] = 0.5 * (z1 + z2)
    pairs["box_line_gap_z_prior"] = line_gap
    # PBP prior features keyed by pid+date (strictly earlier PBP dates)
    if pbp_daily is not None and len(pbp_daily) > 0:
        pf = pbp_daily.drop(columns=[c for c in ["date_et"] if c in pbp_daily.columns], errors="ignore")
        pf["date_et"] = pbp_daily["date_et"].astype(str)
        pf["pid"] = pbp_daily["player_id"].astype(str)
        pcols = ["pid", "date_et", "pbp_q1_share_prior", "pbp_q4_share_prior",
                 "pbp_stint_rate_prior", "pbp_usage_rate_prior", "pbp_3pa_share_prior"]
        pcols = [c for c in pcols if c in pf.columns]
        pf = pf[pcols].drop_duplicates(["pid", "date_et"], keep="first")
        pairs = pairs.merge(pf, left_on=["pid", "et_date"], right_on=["pid", "date_et"], how="left")
        pairs = pairs.drop(columns=["date_et"], errors="ignore")
    pairs = attach_arch(pairs, arch_map, key="pid")
    return pairs


def build_pbp_prior():
    con = duckdb.connect(config={"memory_limit": "250MB", "threads": 1})
    pb = con.execute(f"""
        SELECT game_id, slate_date_et, player_id, minutes_box, q1_minutes, q4_minutes,
               usage_proxy_per_min, tpa, fga, rebounds_per_min, assists_per_min
        FROM read_parquet('{PBP_BOX}')
        WHERE did_not_play = FALSE AND minutes_box > 0
    """).df()
    st = con.execute(f"""
        SELECT game_id, player_id, COUNT(*) AS n_stints
        FROM read_parquet('{PBP_STINTS}')
        GROUP BY 1,2
    """).df()
    con.close()
    pb["game_id"] = pb["game_id"].astype(str); pb["player_id"] = pb["player_id"].astype(str)
    pb["slate_date_et"] = pb["slate_date_et"].astype(str)
    st["game_id"] = st["game_id"].astype(str); st["player_id"] = st["player_id"].astype(str)
    d = pb.merge(st, on=["game_id", "player_id"], how="left")
    d["n_stints"] = d["n_stints"].fillna(0.0)
    d = d.drop_duplicates(["game_id", "player_id"], keep="first").copy()
    d["q1_share"] = d["q1_minutes"] / d["minutes_box"].clip(lower=1.0)
    d["q4_share"] = d["q4_minutes"] / d["minutes_box"].clip(lower=1.0)
    d["stint_rate"] = d["n_stints"] / d["minutes_box"].clip(lower=1.0) * 36.0
    d["usage_rate"] = d["usage_proxy_per_min"]
    d["pa3_share"] = d["tpa"] / d["fga"].replace(0, np.nan)
    d = d.rename(columns={"slate_date_et": "date_et"})
    d = d.sort_values(["player_id", "date_et"]).reset_index(drop=True)
    g = d.groupby("player_id", sort=False)
    d["prior_pbp_n"] = g.cumcount().to_numpy()
    out = d[["player_id", "date_et"]].copy()
    for src, dst in [("q1_share", "pbp_q1_share_prior"), ("q4_share", "pbp_q4_share_prior"),
                     ("stint_rate", "pbp_stint_rate_prior"), ("usage_rate", "pbp_usage_rate_prior"),
                     ("pa3_share", "pbp_3pa_share_prior")]:
        s = pd.to_numeric(d[src], errors="coerce")
        d[src] = s
        cum = g[src].transform(lambda x: x.shift(1).cumsum())
        prior_n = d["prior_pbp_n"].to_numpy(float)
        out[dst] = np.where(prior_n > 0, cum.to_numpy(float) / prior_n, np.nan)
    return out


def group_stats(df):
    g = df.groupby(["pid", "pair", "dir"], as_index=False).agg(n=("y", "size"), k=("y", "sum"), B=("b", "sum"))
    g["b_bar"] = g["B"] / g["n"]
    return g


def fit_eb(train_df, arch_map, lam=10.0, kappa_grid=(2, 5, 10, 20, 35, 50, 75, 100, 150, 200, 300, 500, 800, 1200, 2000, 4000, 8000)):
    labels = arch_map.get("labels", {})
    t = train_df[["pid", "pair", "dir", "b", "y"]].copy()
    t["arch"] = t["pid"].astype(str).map(labels).fillna("unk")
    t["y"] = pd.to_numeric(t["y"], errors="coerce")
    t["b"] = pd.to_numeric(t["b"], errors="coerce")
    pd_stats = t.groupby(["pair", "dir"], as_index=False).agg(k=("y", "sum"), B=("b", "sum"), n=("y", "size"))
    pd_stats["L_pool"] = (pd_stats["k"] + 0.5) / (pd_stats["B"] + 0.5)
    global_L = float((t["y"].sum() + 0.5) / (t["b"].sum() + 0.5))
    ag = t.groupby(["arch", "pair", "dir"], as_index=False).agg(k=("y", "sum"), B=("b", "sum"))
    ag = ag.merge(pd_stats[["pair", "dir", "L_pool"]], on=["pair", "dir"], how="left")
    ag["mu"] = (ag["k"] + lam * ag["L_pool"]) / (ag["B"] + lam)
    gs = t.groupby(["pid", "pair", "dir", "arch"], as_index=False).agg(n=("y", "size"), k=("y", "sum"), B=("b", "sum"))
    gs["b_bar"] = gs["B"] / gs["n"]
    gs = gs.merge(ag[["arch", "pair", "dir", "mu"]], on=["arch", "pair", "dir"], how="left")
    gs = gs.merge(pd_stats[["pair", "dir", "L_pool"]], on=["pair", "dir"], how="left")
    gs["mu"] = gs["mu"].fillna(gs["L_pool"])
    gs["p0"] = np.clip(gs["mu"].to_numpy(float) * gs["b_bar"].to_numpy(float), 1e-4, 1 - 1e-4)
    # marginal-likelihood grid for kappa on training groups
    n = gs["n"].to_numpy(float); k = gs["k"].to_numpy(float); p0 = gs["p0"].to_numpy(float)
    best_kappa, best_ll = None, -np.inf
    ll_by_k = {}
    const = gammaln(n + 1) - gammaln(k + 1) - gammaln(n - k + 1)
    for kap in kappa_grid:
        a = kap * p0; b = kap * (1 - p0)
        ll = const + gammaln(k + a) + gammaln(n - k + b) - gammaln(n + kap) - gammaln(a) - gammaln(b) + gammaln(kap)
        s = float(np.sum(ll))
        ll_by_k[str(kap)] = s
        if s > best_ll:
            best_ll = s; best_kappa = float(kap)
    return {"labels": dict(labels), "pd_stats": pd_stats, "global_L": global_L,
            "mu": ag[["arch", "pair", "dir", "mu"]].copy(), "gs": gs[["pid", "pair", "dir", "arch", "n", "k", "B", "b_bar", "mu", "p0"]].copy(),
            "kappa": best_kappa, "kappa_loglik": ll_by_k, "train_rows": int(len(t))}


def predict_lifts(df, params, arch_map):
    labels = arch_map.get("labels", {})
    d = df.copy()
    d["arch"] = d["pid"].astype(str).map(labels).fillna("unk")
    gs = params["gs"][["pid", "pair", "dir", "n", "k", "B", "b_bar"]].copy()
    gs = gs.rename(columns={"n": "tr_n", "k": "tr_k", "B": "tr_B", "b_bar": "tr_b_bar"})
    d = d.merge(gs, on=["pid", "pair", "dir"], how="left")
    d = d.merge(params["pd_stats"][["pair", "dir", "L_pool"]], on=["pair", "dir"], how="left")
    mu = params["mu"].rename(columns={"mu": "mu_row"})
    d = d.merge(mu, on=["arch", "pair", "dir"], how="left")
    d["L_pool"] = d["L_pool"].fillna(params["global_L"])
    d["mu_row"] = d["mu_row"].fillna(d["L_pool"])
    has = d["tr_n"].notna() & (d["tr_n"] > 0)
    k = d["tr_k"].fillna(0.0).to_numpy(float); B = d["tr_B"].fillna(0.0).to_numpy(float)
    n = d["tr_n"].fillna(0.0).to_numpy(float); b_bar = d["tr_b_bar"].fillna(0.0).to_numpy(float)
    Lp = d["L_pool"].to_numpy(float); mu_row = d["mu_row"].to_numpy(float)
    has_np = has.to_numpy()
    L_raw = np.where(has_np, (k + 0.5) / np.maximum(B + 0.5, 1e-9), Lp)
    L_pooled = Lp
    L_global = np.full(len(d), params["global_L"])
    kap = float(params["kappa"])
    p0 = np.clip(mu_row * b_bar, 1e-4, 1 - 1e-4)
    with np.errstate(divide="ignore", invalid="ignore"):
        p_hat = (k + kap * p0) / (n + kap)
        L_eb = np.where(has_np & (b_bar > 1e-9), p_hat / np.where(b_bar > 1e-9, b_bar, 1.0), mu_row)
    b = d["b"].to_numpy(float)
    d["L_raw"] = L_raw; d["L_pooled"] = L_pooled; d["L_global"] = L_global; d["L_eb"] = L_eb
    d["p_raw"] = np.clip(b * L_raw, 1e-5, 1 - 1e-5)
    d["p_pooled"] = np.clip(b * L_pooled, 1e-5, 1 - 1e-5)
    d["p_global"] = np.clip(b * L_global, 1e-5, 1 - 1e-5)
    d["p_eb"] = np.clip(b * L_eb, 1e-5, 1 - 1e-5)
    return d


def contrast_stats(df, base_col, new_col, metric="logloss", seed=SEED):
    y = df["y"].to_numpy(float)
    pb = df[base_col].to_numpy(float); pn = df[new_col].to_numpy(float)
    g = cluster_boot_delta(y, pb, pn, df["gid"].to_numpy(), metric, seed=seed)
    d = cluster_boot_delta(y, pb, pn, df["et_date"].to_numpy(), metric, seed=seed + 1)
    out = {
        "metric": metric, "delta": g["delta"], "base": g["base"], "new": g["new"],
        "ci_game": [g["ci_lo"], g["ci_hi"]], "p_game": g["p"], "ci_date": [d["ci_lo"], d["ci_hi"]],
        "p_date": d["p"], "p_cons": max(g["p"], d["p"]),
        "n": int(len(df)), "dates": int(df["et_date"].nunique()), "games": int(df["gid"].nunique()),
    }
    return out


def calibration_summary(df, pred_cols):
    y = df["y"].to_numpy(float); b = df["b"].to_numpy(float)
    out = {"n": int(len(df)), "joint_hit": float(y.mean()), "mean_p_ind": float(b.mean()),
           "observed_lift_vs_b": float(y.sum() / b.sum()) if b.sum() > 0 else float("nan")}
    for c in pred_cols:
        p = df[c].to_numpy(float)
        out[c] = {"mean_p": float(p.mean()), "logloss": logloss(y, p), "brier": brier(y, p),
                  "ece_bins": ece_bins(y, p), "lift_vs_ind": float(p.sum() / b.sum()) if b.sum() > 0 else float("nan")}
    return out


def run_hist_sport(pairs, daily, season_col, sport_label, test_seasons=None, kind="nba", daily_season_col=None):
    seasons = sorted(pairs[season_col].astype(str).unique())
    if test_seasons is None:
        test_seasons = [s for s in seasons if s != seasons[0]]
    all_ols = []
    folds_info = []
    dsc = daily_season_col or season_col
    for sp in test_seasons:
        train_seasons = [s for s in seasons if s < sp]
        arch_map = make_arch_map(daily, train_seasons, dsc, kind=kind)
        tr = pairs[pairs[season_col].astype(str).isin(train_seasons)].copy()
        te = pairs[pairs[season_col].astype(str) == sp].copy()
        if len(tr) < 50 or len(te) < 20:
            folds_info.append({"season": sp, "skipped": "insufficient rows", "n_train": int(len(tr)), "n_test": int(len(te))})
            continue
        params = fit_eb(tr, arch_map)
        oos = predict_lifts(te, params, arch_map)
        oos["fold"] = sp
        all_ols.append(oos)
        overlap = len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str)))
        # fold contrasts
        for base, new, met, tag in [
            ("p_raw", "p_eb", "logloss", "EB_vs_raw_logloss"),
            ("p_raw", "p_eb", "brier", "EB_vs_raw_brier"),
            ("p_pooled", "p_eb", "logloss", "EB_vs_pooled_logloss"),
            ("p_pooled", "p_eb", "brier", "EB_vs_pooled_brier"),
            ("p_pooled", "p_raw", "logloss", "raw_vs_pooled_logloss"),
        ]:
            st = contrast_stats(oos, base, new, met, seed=SEED + 1000 + len(folds_info))
            add_ledger(test_type="core_hist_fold", panel=f"{sport_label}_hist", fold=sp,
                       variant=tag, metric=met, value=st["delta"], p_value=st["p_cons"],
                       p_game=st["p_game"], p_date=st["p_date"], n=st["n"],
                       dates=st["dates"], games=st["games"], note=f"base={base} new={new}")
            st["tag"] = tag
        oos_gid_overlap = overlap
        folds_info.append({
            "season": sp, "n_train": int(len(tr)), "n_test": int(len(te)),
            "train_seasons": train_seasons, "test_dates": int(oos["et_date"].nunique()),
            "test_games": int(oos["gid"].nunique()), "train_test_gid_overlap": int(overlap),
            "kappa": params["kappa"], "global_L": params["global_L"],
            "arch_map": arch_map, "unk_share": float((oos["arch"] == "unk").mean()),
            "unseen_group_share": float(oos.get("tr_n", pd.Series(np.nan, index=oos.index)).isna().mean()),
            "shrink_weight_mean": float(np.mean(params["gs"]["n"].to_numpy(float) /
                                               (params["gs"]["n"].to_numpy(float) + float(params["kappa"])))),
            "calibration": calibration_summary(oos, ["p_raw", "p_pooled", "p_global", "p_eb"]),
            "contrasts": {tag: contrast_stats(oos, base, new, met, seed=SEED + 2000 + len(folds_info))
                          for base, new, met, tag in [
                              ("p_raw", "p_eb", "logloss", "EB_vs_raw_logloss"),
                              ("p_raw", "p_eb", "brier", "EB_vs_raw_brier"),
                              ("p_pooled", "p_eb", "logloss", "EB_vs_pooled_logloss"),
                              ("p_pooled", "p_eb", "brier", "EB_vs_pooled_brier"),
                              ("p_pooled", "p_raw", "logloss", "raw_vs_pooled_logloss")]},
        })
    if not all_ols:
        return {"folds": folds_info, "oos": pd.DataFrame()}
    oos = pd.concat(all_ols, ignore_index=True)
    # pooled contrasts (report ledger rows)
    pooled_ledger = {}
    for base, new, met, tag in [
        ("p_raw", "p_eb", "logloss", "EB_vs_raw_logloss"),
        ("p_raw", "p_eb", "brier", "EB_vs_raw_brier"),
        ("p_pooled", "p_eb", "logloss", "EB_vs_pooled_logloss"),
        ("p_pooled", "p_eb", "brier", "EB_vs_pooled_brier"),
        ("p_global", "p_eb", "logloss", "EB_vs_global_logloss"),
        ("p_pooled", "p_raw", "logloss", "raw_vs_pooled_logloss"),
    ]:
        st = contrast_stats(oos, base, new, met, seed=SEED + 3000 + len(pooled_ledger))
        pooled_ledger[tag] = st
        add_ledger(test_type="core_hist_pooled", panel=f"{sport_label}_hist", fold="pooled",
                   variant=tag, metric=met, value=st["delta"], p_value=st["p_cons"],
                   p_game=st["p_game"], p_date=st["p_date"], n=st["n"], dates=st["dates"],
                   games=st["games"], note=f"base={base} new={new}")
    dir_ledger = {}
    for d in ["under", "over"]:
        sub = oos[oos["dir"] == d]
        if len(sub) < 20:
            continue
        st = contrast_stats(sub, "p_raw", "p_eb", "logloss", seed=SEED + 3500 + (0 if d == "under" else 1))
        dir_ledger[d] = st
        add_ledger(test_type="core_hist_direction", panel=f"{sport_label}_hist", fold="pooled",
                   variant=f"EB_vs_raw_logloss_{d}", metric="logloss", value=st["delta"],
                   p_value=st["p_cons"], p_game=st["p_game"], p_date=st["p_date"],
                   n=st["n"], dates=st["dates"], games=st["games"], note=f"dir={d}")
    summary = {
        "sport": sport_label, "folds": folds_info, "pooled": {
            "n": int(len(oos)), "dates": int(oos["et_date"].nunique()),
            "games": int(oos["gid"].nunique()), "players": int(oos["pid"].nunique()),
            "joint_hit": float(oos["y"].mean()), "mean_p_ind": float(oos["b"].mean()),
            "calibration": calibration_summary(oos, ["p_raw", "p_pooled", "p_global", "p_eb"]),
            "contrasts": pooled_ledger, "direction_contrasts": dir_ledger,
        },
    }
    return {"summary": summary, "oos": oos}


def wf_feature_test(df, feat, base_col="p_eb", min_train=20, l2=1e-3, seed=SEED):
    d = df[df[feat].notna()].copy()
    d = d.sort_values("et_date").reset_index(drop=True)
    dates = sorted(d["et_date"].astype(str).unique())
    preds = []
    for dt in dates:
        tr = d[d["et_date"].astype(str) < dt]
        te = d[d["et_date"].astype(str) == dt]
        if len(tr) < min_train or len(te) == 0 or tr["y"].nunique() < 2:
            continue
        off_tr = logit(tr[base_col].to_numpy(float), 1e-5)
        off_te = logit(te[base_col].to_numpy(float), 1e-5)
        b0 = logistic_fit(tr["y"].to_numpy(float), np.ones((len(tr), 1)), off_tr, l2=l2)
        p_base_te = sigmoid(off_te + b0[0])
        mu = float(tr[feat].mean()); sd = float(tr[feat].std())
        if not np.isfinite(sd) or sd <= 1e-12:
            continue
        z_tr = ((tr[feat].to_numpy(float) - mu) / sd).reshape(-1, 1)
        z_te = ((te[feat].to_numpy(float) - mu) / sd).reshape(-1, 1)
        X_tr = np.column_stack([np.ones(len(tr)), z_tr[:, 0]])
        X_te = np.column_stack([np.ones(len(te)), z_te[:, 0]])
        beta = logistic_fit(tr["y"].to_numpy(float), X_tr, off_tr, l2=l2)
        p_new_te = sigmoid(off_te + X_te @ beta)
        z = te.copy()
        z["p_base_feat"] = p_base_te; z["p_new_feat"] = p_new_te
        preds.append(z)
    if not preds:
        return None
    oos = pd.concat(preds, ignore_index=True)
    st = contrast_stats(oos, "p_base_feat", "p_new_feat", "logloss", seed=seed)
    st["test_dates"] = int(oos["et_date"].nunique())
    st["test_games"] = int(oos["gid"].nunique())
    st["n_nonnull_source"] = int(len(d))
    return st


def roi_diagnostic(df, p_col, price_col="ask_prod", label=""):
    if len(df) == 0:
        return {"label": label, "n": 0, "dates": 0, "games": 0, "roi": float("nan"),
                "ci_game": [float("nan"), float("nan")], "ci_date": [float("nan"), float("nan")],
                "p_cons": 1.0}
    cost = np.clip(pd.to_numeric(df[price_col], errors="coerce").to_numpy(float), 0, 1)
    fee = fee_ceil(cost)
    total = cost + fee
    profit = df["y"].to_numpy(float) - total
    sel = df[p_col].to_numpy(float) > total
    ds = df[sel].copy()
    if len(ds) == 0:
        return {"label": label, "n": 0, "dates": 0, "games": 0, "roi": float("nan"),
                "ci_game": [float("nan"), float("nan")], "ci_date": [float("nan"), float("nan")],
                "p_cons": 1.0, "mean_cost": float("nan"), "hit": float("nan")}
    c = total[sel]; p = profit[sel]
    rg = cluster_boot_ratio(p, c, ds["gid"].to_numpy(), seed=SEED + 41)
    rd = cluster_boot_ratio(p, c, ds["et_date"].to_numpy(), seed=SEED + 42)
    return {"label": label, "n": int(len(ds)), "dates": int(ds["et_date"].nunique()),
            "games": int(ds["gid"].nunique()), "roi": rg["value"],
            "ci_game": [rg["ci_lo"], rg["ci_hi"]], "p_game": rg["p"],
            "ci_date": [rd["ci_lo"], rd["ci_hi"]], "p_date": rd["p"],
            "p_cons": max(rg["p"], rd["p"]), "mean_cost": float(np.mean(c)),
            "hit": float(ds["y"].mean()), "sum_profit": float(np.sum(p)),
            "sum_cost": float(np.sum(c))}


def attach_b1(pairs):
    if not SHARP_CONS_F3.exists():
        pairs["p_b1_ind"] = np.nan
        return pairs, {"available": False, "rows_file": 0, "coverage": 0.0}
    con = duckdb.connect(config={"memory_limit": "250MB", "threads": 1})
    sc = con.execute(f"SELECT et_date, player_norm, market, line, n_books_close, cons_fair_over FROM read_parquet('{SHARP_CONS_F3}')").df()
    con.close()
    sc["et_date"] = sc["et_date"].astype(str)
    sc["player_norm"] = sc["player_norm"].map(norm_sp)
    mmap = {"player_points": "pts", "player_rebounds": "reb", "player_assists": "ast", "player_threes": "tpm"}
    sc["mk"] = sc["market"].map(mmap)
    sc["line_r"] = pd.to_numeric(sc["line"], errors="coerce").round(3)
    sc["cons_fair_over"] = pd.to_numeric(sc["cons_fair_over"], errors="coerce")
    sc = sc.dropna(subset=["player_norm", "mk", "line_r", "cons_fair_over"])
    sc = sc.drop_duplicates(["et_date", "player_norm", "mk", "line_r"], keep="first")
    pairs = pairs.copy()
    pairs["player_norm"] = pairs["player"].map(norm_sp)
    pairs["line1_r"] = pd.to_numeric(pairs["line1"], errors="coerce").round(3)
    pairs["line2_r"] = pd.to_numeric(pairs["line2"], errors="coerce").round(3)
    for i, mk, ln in [(1, "mk1", "line1_r"), (2, "mk2", "line2_r")]:
        sfx = sc[["et_date", "player_norm", "mk", "line_r", "cons_fair_over"]].copy()
        sfx = sfx.rename(columns={"mk": mk, "line_r": ln, "cons_fair_over": f"b1_fair_over_{i}"})
        pairs = pairs.merge(sfx, on=["et_date", "player_norm", mk, ln], how="left")
    f1 = pairs["b1_fair_over_1"].to_numpy(float); f2 = pairs["b1_fair_over_2"].to_numpy(float)
    q1 = np.where(pairs["dir"].to_numpy() == "over", f1, 1.0 - f1)
    q2 = np.where(pairs["dir"].to_numpy() == "over", f2, 1.0 - f2)
    pairs["p_b1_ind"] = q1 * q2
    pairs.loc[~np.isfinite(pairs["p_b1_ind"]), "p_b1_ind"] = np.nan
    sc_rows = int(len(sc))
    cov = float(pairs["p_b1_ind"].notna().mean()) if len(pairs) else 0.0
    return pairs, {"available": True, "rows_file": sc_rows,
                   "date_min": str(sc["et_date"].min()), "date_max": str(sc["et_date"].max()),
                   "coverage_all_pairs": cov}


def scan_real_combos():
    from collections import Counter
    n = 0; with_legs = 0; parsed_tix = 0; groups = 0; pair_cnt = Counter()
    stat_series = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast",
                   "KXNBA3PT": "tpm", "KXNBA3PTPROT": "tpm", "KXNHLPTS": "points"}
    try:
        with open(REAL_COMBOS) as f:
            for line in f:
                n += 1
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                legs = d.get("legs")
                if not isinstance(legs, list):
                    continue
                with_legs += 1
                parsed = []
                for lg in legs:
                    if isinstance(lg, dict):
                        tk = str(lg.get("ticker", ""))
                    elif isinstance(lg, str):
                        tk = lg
                    else:
                        continue
                    parts = tk.split("-")
                    if len(parts) >= 3 and parts[0] in stat_series:
                        m = re.match(r"([A-Za-z]+)", parts[2])
                        pl = m.group(1) if m else parts[2]
                        parsed.append((parts[0], parts[1], pl))
                if len(parsed) < 2:
                    continue
                parsed_tix += 1
                by_pl = Counter()
                for series, ev, pl in parsed:
                    by_pl[(ev, pl, series)] += 1
                by_player_ev = {}
                for (ev, pl, series) in by_pl:
                    by_player_ev.setdefault((ev, pl), set()).add(stat_series[series])
                for k, ss in by_player_ev.items():
                    if len(ss) >= 2:
                        groups += 1
                        pair_cnt[tuple(sorted(ss))] += 1
    except Exception as e:
        return {"error": str(e), "records": n, "with_legs": with_legs}
    return {"records": n, "with_legs": with_legs, "parsed_tickets": parsed_tix,
            "same_player_multistat_groups": groups,
            "top_stat_sets": [{"stats": list(k), "n": int(v)} for k, v in pair_cnt.most_common(10)],
            "note": "logged placed combos, not a synchronized 2-stat quote panel; none supplies executable pair combo asks for FBQ-978 pairs"}


def eval_f3(pairs, hist_nba, arch_map, split, b1_audit):
    hist_cols = ["pid", "pair", "dir", "b", "y"]
    hist = hist_nba[hist_cols].copy()
    hist["pid"] = hist["pid"].astype(str)
    test_mask = pairs["fold_num"].notna()
    # Frozen model trained on 2023-26 only
    params_frozen = fit_eb(hist, arch_map)
    f3_pred_frozen = predict_lifts(pairs, params_frozen, arch_map)
    # Design B fold-refit: historical + earlier Dec train dates only
    parts = []
    folds = split["designs"]["B"]["folds"]
    for f in folds:
        tr_f3 = pairs[(pairs["et_date"] >= f["train_start"]) & (pairs["et_date"] <= f["train_end"])].copy()
        tr_f3_slim = tr_f3[["pid", "pair", "dir", "b", "y"]].copy()
        tr_f3_slim["pid"] = tr_f3_slim["pid"].astype(str)
        train_all = pd.concat([hist, tr_f3_slim], ignore_index=True)
        params = fit_eb(train_all, arch_map)
        te = pairs[(pairs["et_date"] >= f["test_start"]) & (pairs["et_date"] <= f["test_end"])].copy()
        if len(te) == 0:
            continue
        pr = predict_lifts(te, params, arch_map)
        pr["fold"] = f"fold{f['fold']}"
        pr["fold_num"] = f["fold"]
        parts.append(pr)
    f3_oos = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    # attach frozen predictions by row order (same index)
    if len(f3_oos):
        f3_oos["p_eb_frozen"] = f3_pred_frozen.loc[f3_oos.index, "p_eb"].to_numpy()
        f3_oos["p_raw_frozen"] = f3_pred_frozen.loc[f3_oos.index, "p_raw"].to_numpy()
        f3_oos["p_pooled_frozen"] = f3_pred_frozen.loc[f3_oos.index, "p_pooled"].to_numpy()
    # metrics subsets
    res = {"frozen_kappa": params_frozen["kappa"], "frozen_global_L": params_frozen["global_L"],
           "n_pairs_all_dates": int(len(pairs)), "n_oos_all": int(len(f3_oos))}
    subsets = {}
    for name, dfsub in [("primary_band", f3_oos[f3_oos["in_band"].astype(bool)] if len(f3_oos) else f3_oos),
                        ("all_valid_asks", f3_oos)]:
        if len(dfsub) == 0:
            subsets[name] = {"n": 0}
            continue
        pooled_c = {}
        for base, new, met, tag in [
            ("p_raw", "p_eb", "logloss", "EB_vs_raw_logloss"),
            ("p_raw", "p_eb", "brier", "EB_vs_raw_brier"),
            ("p_pooled", "p_eb", "logloss", "EB_vs_pooled_logloss"),
            ("p_pooled", "p_eb", "brier", "EB_vs_pooled_brier"),
            ("p_global", "p_eb", "logloss", "EB_vs_global_logloss"),
            ("b", "p_eb", "logloss", "model_vs_kalshi_mid_logloss"),
            ("b", "p_eb", "brier", "model_vs_kalshi_mid_brier"),
            ("p_raw_frozen", "p_eb_frozen", "logloss", "frozen_EB_vs_raw_logloss"),
            ("p_pooled_frozen", "p_eb_frozen", "logloss", "frozen_EB_vs_pooled_logloss"),
        ]:
            if base not in dfsub.columns or new not in dfsub.columns:
                continue
            st = contrast_stats(dfsub, base, new, met, seed=SEED + 5000 + len(pooled_c) + (100 if name != "primary_band" else 0))
            pooled_c[tag] = st
            add_ledger(test_type="f3" if name == "primary_band" else "f3_sensitivity",
                       panel=f"F3_NBA_{name}", fold="designB_pooled", variant=tag,
                       metric=met, value=st["delta"], p_value=st["p_cons"],
                       p_game=st["p_game"], p_date=st["p_date"], n=st["n"],
                       dates=st["dates"], games=st["games"], note=f"base={base} new={new}")
        b1_sub = dfsub[dfsub["p_b1_ind"].notna()].copy() if "p_b1_ind" in dfsub.columns else pd.DataFrame()
        b1_metrics = None
        if len(b1_sub) >= 20:
            st = contrast_stats(b1_sub, "p_b1_ind", "p_eb", "logloss", seed=SEED + 5500)
            st_b = contrast_stats(b1_sub, "p_b1_ind", "p_eb", "brier", seed=SEED + 5501)
            b1_metrics = {"n": int(len(b1_sub)), "dates": int(b1_sub["et_date"].nunique()),
                          "coverage": float(len(b1_sub) / len(dfsub)), "logloss_vs_b1": st,
                          "brier_vs_b1": st_b}
            add_ledger(test_type="f3", panel=f"F3_NBA_{name}_B1_subset", fold="designB_pooled",
                       variant="model_vs_B1_close_logloss", metric="logloss", value=st["delta"],
                       p_value=st["p_cons"], p_game=st["p_game"], p_date=st["p_date"],
                       n=st["n"], dates=st["dates"], games=st["games"],
                       note="B1 coverage-limited subset from sharp_cons_f3")
            add_ledger(test_type="f3", panel=f"F3_NBA_{name}_B1_subset", fold="designB_pooled",
                       variant="model_vs_B1_close_brier", metric="brier", value=st_b["delta"],
                       p_value=st_b["p_cons"], p_game=st_b["p_game"], p_date=st_b["p_date"],
                       n=st_b["n"], dates=st_b["dates"], games=st_b["games"],
                       note="B1 coverage-limited subset from sharp_cons_f3")
        # ROI diagnostic + placebo + selection
        roi = {}
        if name == "primary_band":
            for pcol, lab in [("p_eb", "EB_selected"), ("p_raw", "raw_selected"),
                              ("p_pooled", "pooled_selected"), ("b", "market_mid_selected")]:
                rd = roi_diagnostic(dfsub, pcol, "ask_prod", lab)
                roi[lab] = rd
                if rd["n"] > 0:
                    add_ledger(test_type="f3_roi_diagnostic", panel=f"F3_NBA_{name}", fold="designB_pooled",
                               variant=f"ROI_{lab}", metric="fee_adjusted_roi_product_asks",
                               value=rd["roi"], p_value=rd["p_cons"], p_game=rd.get("p_game"),
                               p_date=rd.get("p_date"), n=rd["n"], dates=rd["dates"],
                               games=rd["games"], note="single-leg product asks diagnostic, NOT executable combo ROI")
            rd_all = roi_diagnostic(dfsub.assign(_all_sel=1.0), "_all_sel_div", "ask_prod", "all") if False else None
            # all-bet diagnostic ROI
            cost = np.clip(dfsub["ask_prod"].to_numpy(float), 0, 1)
            fee = fee_ceil(cost); total = cost + fee
            profit = dfsub["y"].to_numpy(float) - total
            rg = cluster_boot_ratio(profit, total, dfsub["gid"].to_numpy(), seed=SEED + 61)
            rdate = cluster_boot_ratio(profit, total, dfsub["et_date"].to_numpy(), seed=SEED + 62)
            roi["all_pairs"] = {"label": "all_pairs", "n": int(len(dfsub)), "dates": int(dfsub["et_date"].nunique()),
                                "games": int(dfsub["gid"].nunique()), "roi": rg["value"],
                                "ci_game": [rg["ci_lo"], rg["ci_hi"]], "p_game": rg["p"],
                                "ci_date": [rdate["ci_lo"], rdate["ci_hi"]], "p_date": rdate["p"],
                                "p_cons": max(rg["p"], rdate["p"]), "hit": float(dfsub["y"].mean()),
                                "mean_cost": float(total.mean())}
            add_ledger(test_type="f3_roi_diagnostic", panel=f"F3_NBA_{name}", fold="designB_pooled",
                       variant="ROI_all_pairs", metric="fee_adjusted_roi_product_asks",
                       value=roi["all_pairs"]["roi"], p_value=roi["all_pairs"]["p_cons"],
                       p_game=rg["p"], p_date=rdate["p"], n=roi["all_pairs"]["n"],
                       dates=roi["all_pairs"]["dates"], games=roi["all_pairs"]["games"],
                       note="single-leg product asks diagnostic, NOT executable combo ROI")
            # price-matched placebo: permute L_eb within fold x ask-product decile
            rng = np.random.default_rng(SEED + 77)
            dfp = dfsub.copy().reset_index(drop=True)
            dfp["price_bin"] = pd.qcut(dfp["ask_prod"].rank(method="first"), 10, labels=False, duplicates="drop")
            Lperm = dfp["L_eb"].to_numpy(float).copy()
            for (fold, b), idx in dfp.groupby(["fold", "price_bin"], sort=False).groups.items():
                ii = np.asarray(list(idx), dtype=int)
                if len(ii) > 1:
                    Lperm[ii] = rng.permutation(Lperm[ii])
            dfp["p_placebo"] = np.clip(dfp["b"].to_numpy(float) * Lperm, 1e-5, 1 - 1e-5)
            st_pl = contrast_stats(dfp, "p_placebo", "p_eb", "logloss", seed=SEED + 78)
            add_ledger(test_type="f3", panel=f"F3_NBA_{name}", fold="designB_pooled",
                       variant="EB_vs_price_matched_placebo_logloss", metric="logloss",
                       value=st_pl["delta"], p_value=st_pl["p_cons"], p_game=st_pl["p_game"],
                       p_date=st_pl["p_date"], n=st_pl["n"], dates=st_pl["dates"],
                       games=st_pl["games"], note="placebo = L_eb permuted within fold x price decile")
            roi_pl = roi_diagnostic(dfp, "p_placebo", "ask_prod", "placebo_selected")
            roi["placebo_selected"] = roi_pl
            if roi_pl["n"] > 0:
                add_ledger(test_type="f3_roi_diagnostic", panel=f"F3_NBA_{name}",
                           fold="designB_pooled", variant="ROI_placebo_selected",
                           metric="fee_adjusted_roi_product_asks", value=roi_pl["roi"],
                           p_value=roi_pl["p_cons"], p_game=roi_pl.get("p_game"),
                           p_date=roi_pl.get("p_date"), n=roi_pl["n"], dates=roi_pl["dates"],
                           games=roi_pl["games"],
                           note="price-matched placebo, single-leg product asks diagnostic only")
            res["placebo"] = {"logloss_contrast": st_pl, "roi": roi_pl}
        subsets[name] = {
            "n": int(len(dfsub)), "dates": int(dfsub["et_date"].nunique()),
            "games": int(dfsub["gid"].nunique()), "players": int(dfsub["pid"].nunique()),
            "folds": {str(k): int(v) for k, v in dfsub.groupby("fold").size().items()},
            "joint_hit": float(dfsub["y"].mean()), "mean_p_ind": float(dfsub["b"].mean()),
            "calibration": calibration_summary(dfsub, ["p_raw", "p_pooled", "p_global", "p_eb", "p_eb_frozen"]),
            "contrasts": pooled_c, "b1_close": b1_metrics, "roi_diagnostic": roi,
        }
    # per-fold contrasts (primary band)
    fold_c = {}
    band = f3_oos[f3_oos["in_band"].astype(bool)] if len(f3_oos) else f3_oos
    for f in folds:
        sub = band[band["fold"] == f"fold{f['fold']}"]
        if len(sub) < 20:
            continue
        st = contrast_stats(sub, "p_raw", "p_eb", "logloss", seed=SEED + 5800 + f["fold"])
        st_b = contrast_stats(sub, "p_pooled", "p_eb", "logloss", seed=SEED + 5900 + f["fold"])
        fold_c[f"fold{f['fold']}"] = {"n": int(len(sub)), "dates": int(sub["et_date"].nunique()),
                                      "games": int(sub["gid"].nunique()),
                                      "EB_vs_raw_logloss": st, "EB_vs_pooled_logloss": st_b}
        add_ledger(test_type="f3_fold", panel="F3_NBA_primary_band", fold=f"fold{f['fold']}",
                   variant="EB_vs_raw_logloss", metric="logloss", value=st["delta"],
                   p_value=st["p_cons"], p_game=st["p_game"], p_date=st["p_date"],
                   n=st["n"], dates=st["dates"], games=st["games"], note="Design B fold")
        add_ledger(test_type="f3_fold", panel="F3_NBA_primary_band", fold=f"fold{f['fold']}",
                   variant="EB_vs_pooled_logloss", metric="logloss", value=st_b["delta"],
                   p_value=st_b["p_cons"], p_game=st_b["p_game"], p_date=st_b["p_date"],
                   n=st_b["n"], dates=st_b["dates"], games=st_b["games"], note="Design B fold")
    res["fold_contrasts"] = fold_c
    res["subsets"] = subsets
    res["b1_audit"] = b1_audit
    return {"summary": res, "oos": f3_oos, "frozen_pred": f3_pred_frozen}


def json_safe(o):
    if isinstance(o, dict):
        return {str(k): json_safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [json_safe(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o) if np.isfinite(o) else None
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    return o


def main():
    prereg = json.load(open(PREREG)) if PREREG.exists() else None
    log("loading results.jsonl and F3 coverage audit")
    res_map, res_rows = load_final_results()
    f3_cov = audit_f3_coverage(res_map)
    log(f"F3 coverage: global dates={f3_cov['global'].get('et_dates')} legs={f3_cov['global'].get('legs')} "
        f"gate={f3_cov['gate_15_dates_23k_legs']}")

    log("loading NBA/NHL box and prior features")
    nba_box_all, nba_daily = load_nba_box()
    nhl_box_all, nhl_daily = load_nhl_box()
    pbp_daily = build_pbp_prior()
    log(f"box daily rows NBA={len(nba_daily)} NHL={len(nhl_daily)} PBP={len(pbp_daily)}")

    log("building historical NBA pairs")
    nba_pairs, nba_audit = build_hist_nba(nba_box_all, nba_daily)
    log(f"NBA hist pairs={len(nba_pairs)} audit={nba_audit}")
    log("building historical NHL pairs")
    nhl_pairs, nhl_audit = build_hist_nhl(nhl_daily)
    log(f"NHL hist pairs={len(nhl_pairs)} audit={nhl_audit}")

    log("running NBA historical walk-forward")
    nba_res = run_hist_sport(nba_pairs, nba_daily, "season", "NBA",
                             test_seasons=["2024-25", "2025-26"], kind="nba",
                             daily_season_col="season_label")
    log("running NHL historical walk-forward")
    nhl_res = run_hist_sport(nhl_pairs, nhl_daily, "season", "NHL",
                             test_seasons=["2024-25", "2025-26", "2026-27"], kind="nhl",
                             daily_season_col="season")
    nba_oos = nba_res["oos"]
    nhl_oos = nhl_res["oos"]

    log("building F3 Dec-2026 NBA synchronized pair panel")
    f3_pairs, f3_pair_audit, split = build_f3_nba(res_map)
    arch_map_f3 = make_arch_map(nba_daily, ["2023-24", "2024-25", "2025-26"], "season_label", kind="nba")
    f3_pairs = attach_f3_extras(f3_pairs, nba_daily, nba_box_all, pbp_daily, arch_map_f3)
    f3_pairs, b1_audit = attach_b1(f3_pairs)
    log(f"F3 pairs={len(f3_pairs)} audit={f3_pair_audit}; B1 audit={b1_audit}")

    log("running F3 canonical Design B EB evaluation")
    f3_res = eval_f3(f3_pairs, nba_pairs, arch_map_f3, split, b1_audit)
    f3_oos = f3_res["oos"]

    log("real combo quote scan")
    combo_scan = scan_real_combos()

    log("running autonomous feature discovery")
    feat_results = []
    feat_specs = [
        ("pbp_q1_share_prior", "PBP_NBA_6date", "coach/rotation microstructure",
         "research/feature_mart/pbp/nba_player_box.parquet: q1_minutes, minutes_box"),
        ("pbp_q4_share_prior", "PBP_NBA_6date", "coach/rotation microstructure",
         "research/feature_mart/pbp/nba_player_box.parquet: q4_minutes, minutes_box"),
        ("pbp_stint_rate_prior", "PBP_NBA_6date", "coach/rotation microstructure",
         "nba_stints.parquet: game_id, player_id (count of stint rows); nba_player_box.parquet: minutes_box"),
        ("pbp_usage_rate_prior", "PBP_NBA_6date", "opportunity volume",
         "research/feature_mart/pbp/nba_player_box.parquet: usage_proxy_per_min"),
        ("pbp_3pa_share_prior", "PBP_NBA_6date", "scheme/shot-diet geometry",
         "research/feature_mart/pbp/nba_player_box.parquet: tpa, fga"),
        ("box_minutes_cv_prior", "NBA_hist_OOS", "role stability",
         "fbq_ac1229_1_work/inputs/nba_box.parquet: min, dnp"),
        ("box_starter_rate_prior", "NBA_hist_OOS", "coach/rotation role",
         "fbq_ac1229_1_work/inputs/nba_box.parquet: starter, dnp"),
        ("box_minutes_trend5_prior", "NBA_hist_OOS", "rotation trend/fatigue",
         "fbq_ac1229_1_work/inputs/nba_box.parquet: min, date_et"),
        ("box_usage_cv_prior", "NBA_hist_OOS", "opportunity volatility",
         "fbq_ac1229_1_work/inputs/nba_box.parquet: pts, reb, ast, min"),
        ("box_rest_days_prior", "NBA_hist_OOS", "schedule/fatigue micro-context",
         "fbq_ac1229_1_work/inputs/nba_box.parquet: date_et, dnp"),
        ("prop_n_books_avg", "NBA_hist_OOS", "market microstructure/liquidity",
         "research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet: book, snapshot_ts"),
        ("prop_vig_avg", "NBA_hist_OOS", "market microstructure/price efficiency",
         "research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet: vig, book"),
        ("prop_hours_avg", "NBA_hist_OOS", "market timing/freshness",
         "research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet: hours_before_commence, is_pregame"),
        ("ks_spread_avg", "F3_NBA_quote_log", "market microstructure/spread",
         "quote_time_log/log/*.parquet: yes_ask, yes_bid, no_ask, no_bid"),
        ("ks_log_volume_avg", "F3_NBA_quote_log", "market attention/liquidity",
         "quote_time_log/log/*.parquet: volume"),
        ("ks_minutes_to_tip", "F3_NBA_quote_log", "market timing/freshness",
         "quote_time_log/log/*.parquet: minutes_to_tip"),
    ]
    for feat, panel, theme, source in feat_specs:
        if panel == "NBA_hist_OOS":
            base_df = nba_oos
        else:
            base_df = f3_oos
        if len(base_df) == 0 or feat not in base_df.columns:
            st = None
        else:
            st = wf_feature_test(base_df, feat, base_col="p_eb", min_train=20, l2=1e-3, seed=SEED + 7000 + len(feat_results))
        rec = {"candidate": feat, "panel": panel, "theme": theme, "source_columns": source,
               "tested": bool(st is not None)}
        if st is not None:
            rec.update({"n": st["n"], "dates": st["test_dates"], "games": st["test_games"],
                        "n_nonnull_source": st["n_nonnull_source"], "base_logloss": st["base"],
                        "new_logloss": st["new"], "delta_logloss": st["delta"],
                        "ci_game": st["ci_game"], "ci_date": st["ci_date"],
                        "p_game": st["p_game"], "p_date": st["p_date"], "p_cons": st["p_cons"]})
            add_ledger(test_type="feature_discovery", panel=panel, fold="wf_expanding_oos",
                       variant=feat, metric="logloss", value=st["delta"], p_value=st["p_cons"],
                       p_game=st["p_game"], p_date=st["p_date"], n=st["n"],
                       dates=st["test_dates"], games=st["test_games"],
                       note=f"{theme}; source={source}")
        feat_results.append(rec)
        log(f"feature {feat}: " + (f"n={rec.get('n')} d={rec.get('delta_logloss'):+.5f} p={rec.get('p_cons'):.3f}" if st is not None else "skipped"))

    # global BH/Holm across full ledger
    pvals = np.array([float(r.get("p_value", 1.0)) if np.isfinite(float(r.get("p_value", 1.0))) else 1.0 for r in LEDGER])
    q, holm = bh_holm(pvals)
    for r, qi, hi in zip(LEDGER, q, holm):
        r["bh_q"] = float(qi); r["holm_p"] = float(hi)
    ledger_df = pd.DataFrame(LEDGER)
    ledger_df.to_csv(WORK / "multiple_testing_ledger.csv", index=False)
    for rec in feat_results:
        if not rec.get("tested"):
            rec["promoted"] = False; continue
        row = next((r for r in LEDGER if r.get("test_type") == "feature_discovery" and r.get("variant") == rec["candidate"]), None)
        rec["bh_q"] = row.get("bh_q") if row else None
        rec["holm_p"] = row.get("holm_p") if row else None
        rec["promoted"] = bool(row and rec["delta_logloss"] > 0 and row["bh_q"] <= 0.05 and row["holm_p"] <= 0.05
                                and rec["ci_game"][0] > 0 and rec["ci_date"][0] > 0)

    # locate key rows and verdict
    def find_row(ttype, panel, fold, variant):
        for r in LEDGER:
            if r.get("test_type") == ttype and r.get("panel") == panel and r.get("fold") == fold and r.get("variant") == variant:
                return r
        return None
    primary_row = find_row("core_hist_pooled", "NBA_hist", "pooled", "EB_vs_raw_logloss")
    pooled_row = find_row("core_hist_pooled", "NBA_hist", "pooled", "EB_vs_pooled_logloss")
    primary_st = nba_res["summary"]["pooled"]["contrasts"]["EB_vs_raw_logloss"] if nba_res["summary"]["folds"] else None
    pooled_st = nba_res["summary"]["pooled"]["contrasts"].get("EB_vs_pooled_logloss") if nba_res["summary"]["folds"] else None
    nba_fold_deltas = [f.get("contrasts", {}).get("EB_vs_raw_logloss", {}).get("delta") for f in nba_res["summary"]["folds"] if "contrasts" in f]
    nhl_pooled_delta = (nhl_res["summary"]["pooled"]["contrasts"].get("EB_vs_raw_logloss", {}) or {}).get("delta") if nhl_res["summary"]["folds"] else None
    nhl_fold_deltas = [f.get("contrasts", {}).get("EB_vs_raw_logloss", {}).get("delta") for f in nhl_res["summary"]["folds"] if "contrasts" in f]
    primary_sig = bool(primary_st and primary_st["delta"] > 0 and primary_st["ci_game"][0] > 0
                       and primary_st["ci_date"][0] > 0 and primary_row and primary_row["bh_q"] <= 0.05
                       and primary_row["holm_p"] <= 0.05)
    fold_consistent = bool(all((x is not None and np.isfinite(x) and x > 0) for x in nba_fold_deltas)
                           and len(nba_fold_deltas) >= 2)
    eb_not_worse_pooled = bool(pooled_st and pooled_st["delta"] >= 0)
    nhl_replicates = bool(nhl_pooled_delta is not None and np.isfinite(nhl_pooled_delta) and nhl_pooled_delta > 0
                          and sum(1 for x in nhl_fold_deltas if x is not None and np.isfinite(x) and x > 0) >= 2)
    required_primary_data = bool(len(nba_oos) >= 1000 and len(nhl_oos) >= 100 and len(f3_oos) >= 100)
    if not required_primary_data:
        verdict = "INCONCLUSIVE"
        verdict_reason = "required multi-season pair samples missing"
    elif primary_sig and fold_consistent and eb_not_worse_pooled and nhl_replicates:
        verdict = "DEPLOYABLE FIX"
        verdict_reason = "EB shrinkage improves OOS joint log-loss vs raw player lift and replicates in NHL/folds without ROI proof; executable combo ROI not proven"
    else:
        verdict = "NO EDGE"
        if primary_sig and fold_consistent and nhl_replicates and not eb_not_worse_pooled:
            verdict_reason = ("EB shrinkage strongly beats raw player lifts and replicates across NBA/NHL folds, "
                              "but it is slightly worse than the simpler pooled pair-direction lift "
                              "(preregistered EB-not-worse-than-pooled gate fails); EDGE is impossible without "
                              "real same-player 2-stat combo quotes.")
        else:
            verdict_reason = "primary EB vs raw log-loss gate failed or did not replicate; adequately evaluated"
    log(f"verdict={verdict} reason={verdict_reason} primary_sig={primary_sig} fold={fold_consistent} nhl_rep={nhl_replicates}")

    # F3 gate checks (diagnostic only; EDGE impossible without real combo quotes)
    band_stats = f3_res["summary"]["subsets"].get("primary_band", {})
    roi_eb = band_stats.get("roi_diagnostic", {}).get("EB_selected", {}) if band_stats else {}
    roi_all = band_stats.get("roi_diagnostic", {}).get("all_pairs", {}) if band_stats else {}
    f3_contr = band_stats.get("contrasts", {}) if band_stats else {}
    b1_close = band_stats.get("b1_close") if band_stats else None
    f3_gate = {
        "f3_global_coverage_gate": bool(f3_cov.get("gate_15_dates_23k_legs")),
        "n_primary_band_ge_50": bool(band_stats.get("n", 0) >= 50),
        "dates_primary_band_ge_15": bool(band_stats.get("dates", 0) >= 15),
        "roi_eb_selected_gt_0": bool(roi_eb.get("n", 0) > 0 and (roi_eb.get("roi") or -1) > 0),
        "roi_eb_ci_game_lower_gt_0": bool(roi_eb.get("n", 0) > 0 and (roi_eb.get("ci_game", [float('-inf')])[0] or -1) > 0),
        "roi_eb_ci_date_lower_gt_0": bool(roi_eb.get("n", 0) > 0 and (roi_eb.get("ci_date", [float('-inf')])[0] or -1) > 0),
        "model_beats_kalshi_mid_brier": bool((f3_contr.get("model_vs_kalshi_mid_brier") or {}).get("delta", -1) > 0),
        "model_beats_kalshi_mid_logloss": bool((f3_contr.get("model_vs_kalshi_mid_logloss") or {}).get("delta", -1) > 0),
        "b1_coverage_ge_50": bool(b1_close and b1_close.get("coverage", 0) >= 0.5),
        "model_beats_b1_brier": bool(b1_close and b1_close.get("brier_vs_b1", {}).get("delta", -1) > 0),
        "model_beats_b1_logloss": bool(b1_close and b1_close.get("logloss_vs_b1", {}).get("delta", -1) > 0),
        "placebo_beat": bool(((f3_res["summary"].get("placebo") or {}).get("logloss_contrast") or {}).get("delta", -1) > 0),
        "real_combo_quote_panel_available": False,
        "product_of_asks_is_diagnostic_only": True,
    }
    f3_gate["edge_gate_pass"] = bool(all(v for k, v in f3_gate.items() if isinstance(v, bool) and k not in {"product_of_asks_is_diagnostic_only"}) and f3_gate["real_combo_quote_panel_available"])

    metrics = {
        "study": STUDY, "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "verdict": verdict, "verdict_reason": verdict_reason,
        "verdict_note": "EDGE cannot be claimed from single-leg product-of-asks; no real same-player 2-stat combo quote panel found.",
        "confidence": "moderate" if verdict != "NO EDGE" else "moderate-high",
        "preregistered_primary_test": "EB vs raw player-pair lift OOS joint log-loss, NBA historical WF 2024-25 + 2025-26",
        "preregistration_file": str(PREREG.relative_to(ROOT)),
        "strongest_counterargument": "The market may already price same-player dependence, and single-leg fees and spread may exceed any remaining advantage; same-game products of single-leg asks are diagnostics, not executable combo prices.",
        "data_verification": {
            "f3_coverage": f3_cov, "f3_pair_audit": f3_pair_audit, "b1_audit": b1_audit,
            "nba_hist": nba_audit, "nhl_hist": nhl_audit,
            "box_sources": {"nba": str(NBA_BOX.relative_to(ROOT)), "nhl": str(NHL_BOX.relative_to(ROOT)),
                            "nhl_feat": str(NHL_FEAT.relative_to(ROOT)), "hist_panel": str(HIST_PANEL.relative_to(ROOT)),
                            "prop_lines": str(NBA_PROP.relative_to(ROOT)), "pbp": str(PBP_BOX.parent.relative_to(ROOT))},
            "pbp_prior_rows": int(len(pbp_daily)), "pbp_date_min": str(pbp_daily["date_et"].min()) if len(pbp_daily) else None,
            "pbp_date_max": str(pbp_daily["date_et"].max()) if len(pbp_daily) else None,
            "results_jsonl_finalized": int(len(res_map)), "results_rows": int(res_rows),
            "real_combo_scan": combo_scan,
            "real_combo_quote_panel_available": False,
            "translated_main_fair_rows_used": 0, "sqlite_opens": 0,
        },
        "decision": {"primary_sig": primary_sig, "fold_consistent": fold_consistent,
                     "eb_not_worse_pooled": eb_not_worse_pooled, "nhl_replicates": nhl_replicates,
                     "nba_fold_EB_vs_raw_deltas": nba_fold_deltas,
                     "nhl_fold_EB_vs_raw_deltas": nhl_fold_deltas,
                     "primary_row": primary_row, "pooled_row": pooled_row},
        "historical_nba": nba_res["summary"],
        "historical_nhl": nhl_res["summary"],
        "f3_dec2026": f3_res["summary"],
        "f3_gate_checks": f3_gate,
        "feature_discovery": {"candidates": feat_results,
                              "n_tested": int(sum(1 for r in feat_results if r.get("tested"))),
                              "n_promoted": int(sum(1 for r in feat_results if r.get("promoted")))},
        "multiple_testing": {"n_rows": int(len(LEDGER)),
                             "family_note": "global BH/Holm over all ledger test rows; all feature candidates included",
                             "bh_sig_rows": int((ledger_df["bh_q"] <= 0.05).sum()),
                             "holm_sig_rows": int((ledger_df["holm_p"] <= 0.05).sum())},
        "guardrails": {
            "synthetic_ask_banned": True, "translated_main_fair_rows_used": 0,
            "et_date_join": "UTC game_start_utc converted to America/New_York ET slate_date; Nov 28-29 excluded",
            "fee_formula": "ceil(0.07*p*(1-p)*100)/100", "spread_max": 0.05,
            "maker_roi_claim": False, "real_combo_roi_claim": False,
            "no_bets_apis_live_edits": True, "no_sqlite_writes": True,
            "f3_holdout": "canonical split frozen test_end 2026-12-27; later dates not read",
        },
        "next_branches": [
            "Collect >=15 ET dates of real same-game 2-stat combo/RFQ asks for the same-player stat pairs and test break-even markup directly against EB-shrunk lifts.",
            "Extend the shift/stint-level PBP coverage beyond 6 NBA / 2 NHL ET dates to test rotation and shot-diet microstructure candidates on full seasons."
        ],
    }
    json.dump(json_safe(metrics), open(METRICS, "w"), indent=1)
    log(f"metrics written {METRICS} (ledger rows={len(LEDGER)})")
    return metrics, ledger_df, feat_results, nba_res, nhl_res, f3_res


if __name__ == "__main__":
    main()
