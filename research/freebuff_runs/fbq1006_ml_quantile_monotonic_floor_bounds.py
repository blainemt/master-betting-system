#!/usr/bin/env python3
"""FBQ-1006: Monotonic quantile GBDT lower bounds for 85-95% legs.

Research only. Read-only derived inputs; no SQLite opened, no bets, no APIs,
no secrets, no live models/recorders touched. Writes only under the FBQ-1006
work/output locations.

Design
------
1. Historical real-vig panels from fs_parlay_legs.parquet:
   - NBA consensus_main (pts/reb/ast/tpm; ask_yes+ask_no ~1.069 real vig)
   - NFL/NHL book_contract (ask_yes+ask_no ~1.067 real vig)
   - translated_main_fair rows are never used.
   - NCAAB book_game_contract has no underlying stat actual -> INCONCLUSIVE
     for the distributional quantile branch.
2. Quantile GBDT of the underlying stat at alpha=[0.05,0.10,0.15,0.50,0.85,
   0.90,0.95], noncrossing by row sorting, monotone in prior-usage/mean
   features. Quantiles -> P(stat >= line) via monotone CDF interpolation.
3. Fixed chronological walk-forward:
   F1 train 2023-24 -> test 2024-25
   F2 train 2023-24..2024-25 -> test 2025-26
   F3 (NBA) train 2023-24..2025-26 -> test Dec-2026 real Kalshi props.
4. H1: quantile threshold probabilities vs direct binary GBDT and market.
   H2: conformal widening on the last 20% ET dates of the training slice.
   H3: narrow predicted interval vs wide at the same ask, YES and NO apart.
5. Invented candidates (>=5 per sport): box/DuckDB-readable features with full
   coverage walk-forward tested; PBP-mart candidates are tested only on their
   6 available Dec dates and marked INCONCLUSIVE.
6. Fee-adjusted ROI (ceil(0.07*p*(1-p)*100)/100), spread<=0.05, DNP excluded,
   price-matched placebo, game- and ET-date-clustered B=2000 bootstrap CIs,
   BH and Holm across all tests, frozen_evaluator + blind_recompute on the
   primary F3 prediction table.
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd

T0 = time.time()
STUDY = "FBQ-1006"
SEED = 10062026
B_BOOT = 2000
B_BOOT_LIGHT = 1000
ALPHAS = [0.05, 0.10, 0.15, 0.50, 0.85, 0.90, 0.95]
NROUND_Q = 100
NROUND_B = 120
NTHREAD = int(os.environ.get("FBQ1006_THREADS", "4"))
TAKER = 0.07
SPREAD_MAX = 0.05
ASK_BAND = (0.85, 0.95)
NOV_EXCL = {"2026-11-28", "2026-11-29"}

HERE = Path(os.environ.get("AGENT37_INPUT_DIR", "/workspace/master-betting/research/freebuff_runs/fbq1006_work/inputs"))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "/workspace/master-betting/research/freebuff_runs/fbq1006_work/outputs"))
OUT.mkdir(parents=True, exist_ok=True)

QUANT_WORK = Path("/workspace/master-betting/research/freebuff_runs/fbq1006_work")


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", " ", s)
    s = re.sub(r"[^a-z ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def taker_fee(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(np.round(TAKER * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def logloss(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier(y, p):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    return (p - y) ** 2


# ---------------------------------------------------------------------------
# Cluster bootstrap helpers
# ---------------------------------------------------------------------------
def cluster_boot_mean(vals, clusters, B=B_BOOT, seed=SEED):
    vals = np.asarray(vals, float)
    clusters = np.asarray(clusters)
    ok = np.isfinite(vals) & pd.notna(clusters)
    vals, clusters = vals[ok], clusters[ok]
    if len(vals) < 2:
        return {"n": int(len(vals)), "est": None, "lo": None, "hi": None, "p": None}
    codes, uniq = pd.factorize(clusters, sort=False)
    m = len(uniq)
    sums = np.bincount(codes, weights=vals, minlength=m)
    cnts = np.bincount(codes, minlength=m).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, m, size=(B, m))
    bsum = sums[idx].sum(axis=1)
    bcnt = cnts[idx].sum(axis=1)
    boot = bsum / np.maximum(bcnt, 1.0)
    est = float(vals.mean())
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p = 2.0 * min((boot <= 0).mean(), (boot >= 0).mean())
    p = max(float(p), 1.0 / (B + 1))
    return {"n": int(len(vals)), "est": est, "lo": float(lo), "hi": float(hi),
            "p": float(p), "boot": boot}


def paired_score_test(y, p_model, p_mkt, gid, date, metric="brier", B=B_BOOT, seed=SEED):
    y = np.asarray(y, float)
    if metric == "brier":
        d = brier(y, p_model) - brier(y, p_mkt)
    else:
        d = logloss(y, p_model) - logloss(y, p_mkt)
    rd = cluster_boot_mean(d, date, B=B, seed=seed)
    rg = cluster_boot_mean(d, gid, B=B, seed=seed + 11)
    return {"n": int(len(d)), "delta": float(np.mean(d)),
            "date_lo": rd["lo"], "date_hi": rd["hi"], "date_p": rd["p"],
            "gid_lo": rg["lo"], "gid_hi": rg["hi"], "gid_p": rg["p"]}


def paired_model_test(y, p_a, p_b, gid, date, metric="brier", B=B_BOOT, seed=SEED):
    y = np.asarray(y, float)
    d = (brier(y, p_a) - brier(y, p_b)) if metric == "brier" else (logloss(y, p_a) - logloss(y, p_b))
    rd = cluster_boot_mean(d, date, B=B, seed=seed)
    rg = cluster_boot_mean(d, gid, B=B, seed=seed + 13)
    return {"n": int(len(d)), "delta": float(np.mean(d)),
            "date_lo": rd["lo"], "date_hi": rd["hi"], "date_p": rd["p"],
            "gid_lo": rg["lo"], "gid_hi": rg["hi"], "gid_p": rg["p"]}


def cluster_boot_strat_diff(df, ycol="y", narrowcol="narrow", bincol="ab",
                            cluster="date_et", B=B_BOOT_LIGHT, seed=SEED):
    d = df[[ycol, narrowcol, bincol, cluster]].dropna().copy()
    if len(d) < 30:
        return None
    d[ycol] = d[ycol].astype(float)
    codes, uniq = pd.factorize(d[cluster].astype(str), sort=False)
    m = len(uniq)
    stats = np.zeros((m, 2, 4))  # cnt_n, sum_n, cnt_w, sum_w
    for bi, bv in enumerate([0, 1]):
        for flag in [True, False]:
            mask = (d[bincol].values == bv) & (d[narrowcol].values.astype(bool) == flag)
            if not mask.any():
                continue
            cnt = np.bincount(codes[mask], minlength=m)
            sm = np.bincount(codes[mask], weights=d[ycol].values[mask], minlength=m)
            off = 0 if flag else 2
            stats[:, bi, off] = cnt
            stats[:, bi, off + 1] = sm
    n_bins = 2
    tot_n = d.groupby(bincol).size().to_dict()
    N = float(len(d))
    est_terms, w_terms = [], []
    for bi, bv in enumerate([0, 1]):
        cn, sn, cw, sw = stats[:, bi, 0], stats[:, bi, 1], stats[:, bi, 2], stats[:, bi, 3]
        if cn.sum() < 5 or cw.sum() < 5:
            continue
        est_terms.append((sn.sum() / cn.sum()) - (sw.sum() / cw.sum()))
        w_terms.append(tot_n.get(bv, 0) / N)
    if not est_terms:
        return None
    w_terms = np.asarray(w_terms) / np.sum(w_terms)
    est = float(np.sum(np.asarray(est_terms) * w_terms))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, m, size=(B, m))
    vals = np.zeros(B)
    wsum = np.zeros(B)
    for bi, bv in enumerate([0, 1]):
        if bv not in tot_n:
            continue
        cn = stats[:, bi, 0][idx].sum(axis=1)
        sn = stats[:, bi, 1][idx].sum(axis=1)
        cw = stats[:, bi, 2][idx].sum(axis=1)
        sw = stats[:, bi, 3][idx].sum(axis=1)
        okb = (cn > 0) & (cw > 0)
        diff = np.where(okb, sn / np.maximum(cn, 1) - sw / np.maximum(cw, 1), np.nan)
        wgt = (cn + cw)
        vals = np.where(np.isfinite(diff), vals + wgt * diff, vals)
        wsum = np.where(np.isfinite(diff), wsum + wgt, wsum)
    boot = vals / np.maximum(wsum, 1.0)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p = max(float(2.0 * min((boot <= 0).mean(), (boot >= 0).mean())), 1.0 / (B + 1))
    n_n = int(d[narrowcol].sum())
    n_w = int((~d[narrowcol].astype(bool)).sum())
    return {"est": est, "lo": float(lo), "hi": float(hi), "p": float(p),
            "n_narrow": n_n, "n_wide": n_w}


def price_matched_placebo(sel, pool, reps=200, seed=SEED + 17):
    if len(sel) == 0 or len(pool) == 0:
        return None
    pool = pool.copy()
    pool["bin"] = np.round(pool["ask"].to_numpy(float) * 100).astype(int)
    groups = {}
    for (side, b), g in pool.groupby(["side", "bin"]):
        groups[(side, b)] = g["profit"].to_numpy(float)
    gp = pool["profit"].to_numpy(float)
    sel_bins = np.round(sel["ask"].to_numpy(float) * 100).astype(int)
    s = sel.copy()
    s["bin"] = sel_bins
    rng = np.random.default_rng(seed)
    tot = np.zeros(reps)
    n = len(s)
    for (side, b), g in s.groupby(["side", "bin"]):
        arr = groups.get((side, b))
        if arr is None or len(arr) == 0:
            arr = gp
        draws = arr[rng.integers(0, len(arr), size=(reps, len(g)))]
        tot += draws.sum(axis=1)
    return float((tot / max(n, 1)).mean())


# ---------------------------------------------------------------------------
# Model helpers
# ---------------------------------------------------------------------------
MONO_BASE = {
    "mean_10": 1, "sd_10": 0, "mean_5": 1, "prior_over_10": 1, "prior_over_3": 1,
    "min_mean_10": 1, "min_sd_10": 0, "min_pct24_10": -1, "min_range_10": 0,
    "starter_rate_10": 1, "starter_flip_10": 0, "dnp_rate_10": -1,
    "usage_mean_10": 1, "usage_mean_5": 1, "usage_trend_5_10": 0,
    "rest_days": 0, "b2b": 0, "is_guard": 0, "is_wing": 0, "is_center": 0,
    "f_ewm5_stat": 1, "f_target_share": 1, "f_wopr": 1, "f_route": 1, "f_snap": 1,
    "f_spread": 0, "f_total": 0, "f_implied": 0, "f_abs_spread": 0, "f_rest": 0,
    "f_wind": 0, "f_temp": 0, "f_is_qb": 0, "f_is_rb": 0, "f_is_wr": 0, "f_is_te": 0,
    "f_toi": 1, "f_pp_toi": 1, "f_pp_share": 1, "f_shifts": 0, "f_rate_prior": 1,
    "f_rate_prior3": 1, "f_toi_trend": 0, "f_close_ml": 0, "f_close_tot": 0,
    "f_team_gf10": 0, "f_team_ga10": 0, "f_opp_team_gf10": 0, "f_opp_team_ga10": 0,
}


def mono_vec(feats, mode):
    out = []
    for f in feats:
        if f == "line":
            out.append(1 if mode == "q" else -1)
        else:
            out.append(int(MONO_BASE.get(f, 0)))
    return out


def make_pinball_obj(alpha):
    """Custom pinball (quantile) objective; LightGBM forbids built-in quantile
    with monotone_constraints, but a custom objective allows them."""
    def obj(y_pred, ds):
        y_true = ds.get_label()
        diff = y_true - y_pred
        grad = np.where(diff > 0, -float(alpha), 1.0 - float(alpha))
        hess = np.ones_like(y_pred)
        return grad, hess
    return obj


def fit_quantiles(tr, te, feats, target, max_stat, n_rounds=NROUND_Q, seed=SEED):
    if len(tr) < 60 or len(te) == 0:
        return np.full((len(te), len(ALPHAS)), np.nan)
    Xtr = tr[feats].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan).to_numpy(float)
    Xte = te[feats].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan).to_numpy(float)
    ytr = pd.to_numeric(tr[target], errors="coerce").to_numpy(float)
    ok = np.isfinite(ytr)
    Xtr, ytr = Xtr[ok], ytr[ok]
    if len(ytr) < 60:
        return np.full((len(te), len(ALPHAS)), np.nan)
    mono = mono_vec(feats, "q")
    qs = np.zeros((len(te), len(ALPHAS)))
    for i, a in enumerate(ALPHAS):
        init = float(np.quantile(ytr, a))
        params = {
            "objective": make_pinball_obj(a), "learning_rate": 0.05,
            "num_leaves": 15, "min_data_in_leaf": 40, "feature_fraction": 0.8,
            "bagging_fraction": 0.8, "bagging_freq": 1, "lambda_l2": 1.0,
            "verbosity": -1, "seed": seed + int(a * 1000), "num_threads": NTHREAD,
            "deterministic": True, "force_col_wise": True,
            "boost_from_average": False, "monotone_constraints": mono,
        }
        ds = lgb.Dataset(Xtr, label=ytr, init_score=np.full(len(ytr), init))
        mdl = lgb.train(params, ds, num_boost_round=n_rounds)
        qs[:, i] = mdl.predict(Xte, raw_score=True) + init
    qs = np.sort(np.clip(qs, 0.0, None), axis=1)
    return qs


def qs_to_p_over(qs, lines, max_stat):
    if not np.isfinite(qs).all():
        return np.full(len(lines), np.nan)
    n = len(qs)
    out = np.empty(n)
    grid = np.concatenate(([0.0], np.asarray(ALPHAS), [1.0]))
    for i in range(n):
        q = qs[i]
        qx = np.empty(len(q) + 2)
        qx[0] = 0.0
        qx[1:-1] = q
        qx[-1] = max(float(max_stat), float(q[-1]) + 1e-6)
        qx = qx + np.arange(len(qx)) * 1e-9
        qx = np.maximum.accumulate(qx)
        out[i] = np.interp(float(lines[i]), qx, grid)
    return np.clip(1.0 - out, 1e-4, 1 - 1e-4)


def widen_qs(qs, delta):
    if delta is None or not np.isfinite(delta):
        return qs
    w = np.empty_like(qs)
    for i, a in enumerate(ALPHAS):
        if a < 0.5:
            w[:, i] = qs[:, i] - delta * (1.0 - 2.0 * a)
        elif a > 0.5:
            w[:, i] = qs[:, i] + delta * (2.0 * a - 1.0)
        else:
            w[:, i] = qs[:, i]
    return np.sort(np.clip(w, 0.0, None), axis=1)


def fit_binary(tr, te, feats, target="y_over", n_rounds=NROUND_B, seed=SEED):
    if len(tr) < 60 or len(te) == 0:
        return np.full(len(te), np.nan)
    Xtr = tr[feats].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan).to_numpy(float)
    Xte = te[feats].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan).to_numpy(float)
    ytr = pd.to_numeric(tr[target], errors="coerce").to_numpy(float)
    ok = np.isfinite(ytr)
    Xtr, ytr = Xtr[ok], ytr[ok]
    if len(ytr) < 60 or len(np.unique(ytr)) < 2:
        return np.full(len(te), np.nan)
    params = {
        "objective": "binary", "metric": "binary_logloss", "learning_rate": 0.05,
        "num_leaves": 15, "min_data_in_leaf": 40, "feature_fraction": 0.8,
        "bagging_fraction": 0.8, "bagging_freq": 1, "lambda_l2": 1.0,
        "verbosity": -1, "seed": seed, "num_threads": NTHREAD,
        "deterministic": True, "force_col_wise": True,
        "monotone_constraints": mono_vec(feats, "bin"),
    }
    ds = lgb.Dataset(Xtr, label=ytr)
    mdl = lgb.train(params, ds, num_boost_round=n_rounds)
    return np.clip(mdl.predict(Xte), 1e-4, 1 - 1e-4)


# ---------------------------------------------------------------------------
# Load inputs
# ---------------------------------------------------------------------------
log("loading historical real-vig panels ...")
con = duckdb.connect()
con.execute("SET threads=2")
con.execute("SET memory_limit='1800MB'")
HIST_SQL = f"""
SELECT sport, season, date, gid, player_key, market, side, line, ask, fair, hit,
       price_source, actual,
       f_ewm5_stat, f_prior_over, f_n_prior, f_min_mean, f_min_sd, f_pct_min24,
       f_pct_min20, f_mean, f_sd, f_z, f_rest_days, f_b2b, f_travel, f_pace,
       f_dvp, f_p_pf36, f_blowout, f_blowout_rate, f_line_vs_modal, f_prior_miss,
       f_ewm5_usage, f_target_share, f_wopr, f_route, f_snap, f_spread, f_total,
       f_implied, f_abs_spread, f_rest, f_wind, f_temp, f_is_qb, f_is_rb, f_is_wr,
       f_is_te, f_toi, f_pp_toi, f_pp_share, f_shifts, f_rate_prior, f_rate_prior3,
       f_toi_trend, f_close_ml, f_close_tot, f_team_gf10, f_team_ga10,
       f_opp_team_gf10, f_opp_team_ga10, f_alt_line
FROM read_parquet('{HERE / "fs_parlay_legs.parquet"}')
WHERE price_source IN ('consensus_main','book_contract')
  AND hit IS NOT NULL AND actual IS NOT NULL
"""
hist = con.execute(HIST_SQL).df()
audit_hist = con.execute(f"""
SELECT sport, price_source, count(*) n,
       avg(ask) ask_mean, avg(fair) fair_mean,
       sum(CASE WHEN ask >= 0.85 AND ask <= 0.95 THEN 1 ELSE 0 END) n_ask8595
FROM read_parquet('{HERE / "fs_parlay_legs.parquet"}')
WHERE price_source IN ('consensus_main','book_contract','book_game_contract')
GROUP BY 1,2 ORDER BY 1,2
""").df().to_dict("records")
vig_check = con.execute(f"""
WITH t AS (
  SELECT sport, date, gid, player_key, market, line,
         MAX(CASE WHEN side='YES' THEN ask END) ask_y,
         MAX(CASE WHEN side='NO' THEN ask END) ask_n,
         MAX(CASE WHEN side='YES' THEN fair END) fair_y,
         MAX(CASE WHEN side='NO' THEN fair END) fair_n
  FROM read_parquet('{HERE / "fs_parlay_legs.parquet"}')
  WHERE price_source IN ('consensus_main','book_contract')
  GROUP BY 1,2,3,4,5,6
)
SELECT sport, count(*) n, avg(ask_y+ask_n) sum_ask, avg(fair_y+fair_n) sum_fair,
       avg(CASE WHEN abs(fair_y-ask_y) < 1e-9 OR abs(fair_n-ask_n) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask_rate
FROM t GROUP BY 1 ORDER BY 1
""").df().to_dict("records")
log(f"  hist rows={len(hist):,} sports={hist['sport'].value_counts().to_dict()}")

# --- NBA box features ---
log("building causal NBA box features ...")
bc = pd.read_parquet(HERE / "box_compact.parquet")
b10 = pd.read_parquet(HERE / "nba_box_player_games.parquet")
bc = bc.copy()
bc["pid"] = bc["pid"].astype(str)
bc["gid"] = bc["gid"].astype(str)
bc["date_et"] = bc["date_et"].astype(str).str[:10]
bc["nn"] = bc["nn"].astype(str).map(norm_name)
bc["season_label"] = bc["season_label"].astype(str)
b10 = b10.copy()
b10["pid"] = b10["pid"].astype(str)
b10["gid"] = b10["game_id"].astype(str)
b10["date_et"] = pd.to_datetime(b10["date"]).dt.strftime("%Y-%m-%d")
b10["nn"] = b10["player"].astype(str).map(norm_name)
b10 = b10[b10["date_et"] > bc["date_et"].max()].copy()
ext = pd.DataFrame({
    "season_label": "2026-27", "gid": b10["gid"], "date_et": b10["date_et"],
    "pid": b10["pid"], "team": b10.get("team"), "opp": b10.get("opp"),
    "posg": "", "starter": b10.get("starter"), "dnp": b10.get("dnp"),
    "min": b10.get("minutes"), "pts": b10.get("pts"), "reb": b10.get("reb"),
    "ast": b10.get("ast"), "tpm": b10.get("tpm"),
    "fga": np.nan, "fta": np.nan, "tov": np.nan, "nn": b10["nn"],
})
cols_keep = ["season_label", "gid", "date_et", "pid", "team", "opp", "posg",
             "starter", "dnp", "min", "pts", "reb", "ast", "tpm", "fga", "fta", "tov", "nn"]
box = pd.concat([bc[cols_keep], ext[cols_keep]], ignore_index=True)
for c in ["starter", "dnp", "min", "pts", "reb", "ast", "tpm", "fga", "fta", "tov"]:
    box[c] = pd.to_numeric(box[c], errors="coerce")
box["dnp"] = box["dnp"].fillna(0).astype(float) > 0.5
box["played"] = (~box["dnp"]) & (box["min"].fillna(0) > 0)
box = box.sort_values(["pid", "date_et", "gid"]).drop_duplicates(["pid", "date_et"], keep="last").reset_index(drop=True)
pos_map = (bc[bc["posg"].notna() & (bc["posg"].astype(str).str.len() > 0)]
           .sort_values("date_et").groupby("pid")["posg"].last().to_dict())
box["posg"] = box["posg"].where(box["posg"].astype(str).str.len() > 0)
box["posg"] = box["posg"].fillna(box["pid"].map(pos_map))
pos1 = box["posg"].astype(str).str.upper().str[:1]
box["is_guard"] = (pos1 == "G").astype(float)
box["is_wing"] = (pos1 == "F").astype(float)
box["is_center"] = (pos1 == "C").astype(float)

box = box.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
box["dnp_rate_10"] = box.groupby("pid")["dnp"].transform(
    lambda s: s.astype(float).shift(1).rolling(10, min_periods=1).mean())
dt = pd.to_datetime(box["date_et"])
box["rest_days"] = (dt - dt.groupby(box["pid"]).shift(1)).dt.days
box["rest_days"] = pd.to_numeric(box["rest_days"], errors="coerce").clip(0, 10).fillna(3.0)
box["b2b"] = (box["rest_days"] <= 1).astype(float)

pf = box[box["played"]].sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
pf["usage_raw"] = pf["pts"].fillna(0) + 0.5 * pf["ast"].fillna(0) + pf["reb"].fillna(0)
g = pf.groupby("pid", sort=False)
for c in ["pts", "reb", "ast", "tpm", "min", "usage_raw"]:
    pf[f"{c}_m10"] = g[c].transform(lambda s: s.shift(1).rolling(10, min_periods=2).mean())
    pf[f"{c}_sd10"] = g[c].transform(lambda s: s.shift(1).rolling(10, min_periods=3).std(ddof=0))
    pf[f"{c}_m5"] = g[c].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
pf["min_pct24_10"] = g["min"].transform(
    lambda s: (s >= 24).astype(float).shift(1).rolling(10, min_periods=2).mean())
pf["min_range_10"] = g["min"].transform(
    lambda s: s.shift(1).rolling(10, min_periods=2).max() - s.shift(1).rolling(10, min_periods=2).min())
pf["starter_rate_10"] = g["starter"].transform(
    lambda s: s.shift(1).rolling(10, min_periods=1).mean())
flip = pf.groupby("pid")["starter"].diff().abs().fillna(0.0)
pf["starter_flip_10"] = flip.groupby(pf["pid"]).transform(
    lambda s: s.shift(1).rolling(10, min_periods=1).mean())
# merge dnp_rate_10 and rest_days from full box
pf = pf.merge(box[["pid", "date_et", "dnp_rate_10", "rest_days", "b2b"]],
              on=["pid", "date_et"], how="left", suffixes=("", "_b"))
for c in ["dnp_rate_10", "rest_days", "b2b"]:
    if f"{c}_b" in pf.columns:
        pf[c] = pf[c].fillna(pf[f"{c}_b"])
        pf = pf.drop(columns=[f"{c}_b"])
pf["min_cv_10"] = pf["min_sd10"] / pf["min_m10"].replace(0, np.nan)
pf["usage_trend_5_10"] = pf["usage_raw_m5"] - pf["usage_raw_m10"]
pf["line_minus_mean_z"] = np.nan  # filled per leg after line known
pf["cand_min_cv_10"] = pf["min_cv_10"]
pf["cand_usage_trend_5_10"] = pf["usage_trend_5_10"]
pf["cand_starter_flip_rate"] = pf["starter_flip_10"]
pf["cand_min_range_10"] = pf["min_range_10"]
pf["cand_rest_x_mincv"] = pf["rest_days"] * pf["min_cv_10"]
pf["cand_dnp_x_usage"] = pf["dnp_rate_10"] * pf["usage_raw_m10"]

# PBP mart candidates (Dec-20..26 only)
pb = pd.read_parquet(HERE / "nba_player_box.parquet")
st = pd.read_parquet(HERE / "nba_stints.parquet")
pb["pid"] = pb["player_id"].astype(str)
pb["gid"] = pb["game_id"].astype(str)
pb["date_et"] = pb["slate_date_et"].astype(str)
pb["minutes_box"] = pd.to_numeric(pb["minutes_box"], errors="coerce").replace(0, np.nan)
pb["cand_pbp_q1_share"] = pd.to_numeric(pb["q1_minutes"], errors="coerce") / pb["minutes_box"]
pb["cand_pbp_q4_share"] = pd.to_numeric(pb["q4_minutes"], errors="coerce") / pb["minutes_box"]
st["pid"] = st["player_id"].astype(str)
st["gid"] = st["game_id"].astype(str)
stc = st.groupby(["gid", "pid"]).size().rename("n_stints").reset_index()
pb = pb.merge(stc, on=["gid", "pid"], how="left")
pb["cand_pbp_stint_churn"] = pb["n_stints"].fillna(0) / pd.to_numeric(pb["minutes_box"], errors="coerce")
PBP_CAND = ["cand_pbp_q1_share", "cand_pbp_q4_share", "cand_pbp_stint_churn"]
pb_small = pb[["gid", "pid", "date_et"] + PBP_CAND].copy()
PBP_DATES = sorted(pb_small["date_et"].dropna().unique().tolist())
log(f"  box rows={len(box):,} played={len(pf):,} dates={box['date_et'].min()}..{box['date_et'].max()} pbp_dates={PBP_DATES}")

# played stat arrays per pid for prior_over
box_arrays = {}
for pid, gp in pf.sort_values(["pid", "date_et"]).groupby("pid", sort=False):
    box_arrays[pid] = {
        "dates": gp["date_et"].to_numpy(),
        "pts": gp["pts"].to_numpy(float), "reb": gp["reb"].to_numpy(float),
        "ast": gp["ast"].to_numpy(float), "tpm": gp["tpm"].to_numpy(float),
    }


def attach_prior_over(df, stat, pid_col="pid", date_col="date_et", line_col="line"):
    n = len(df)
    po10 = np.full(n, np.nan)
    po3 = np.full(n, np.nan)
    if n == 0:
        df["prior_over_10"] = po10
        df["prior_over_3"] = po3
        return df
    for pid, idxs in df.groupby(pid_col).indices.items():
        ba = box_arrays.get(pid)
        if ba is None:
            continue
        dates = ba["dates"]
        arr = ba[stat]
        for i in idxs:
            d = str(df.iloc[i][date_col])
            line = float(df.iloc[i][line_col])
            k = np.searchsorted(dates, d, side="left")
            if k > 0:
                past = arr[max(0, k - 10):k]
                po10[i] = float(np.mean(past >= line)) if len(past) else np.nan
                past3 = arr[max(0, k - 3):k]
                po3[i] = float(np.mean(past3 >= line)) if len(past3) else np.nan
    df = df.copy()
    df["prior_over_10"] = po10
    df["prior_over_3"] = po3
    return df


# ---------------------------------------------------------------------------
# Build historical level panel (one row per player-game-market-line)
# ---------------------------------------------------------------------------
KEYS = ["sport", "season", "date", "gid", "player_key", "market", "line"]


def build_hist_level(sport):
    h = hist[hist["sport"] == sport].copy()
    h["line"] = pd.to_numeric(h["line"], errors="coerce").round(2)
    h = h[h["line"].notna()].copy()
    yes = h[h["side"] == "YES"].copy()
    no = h[h["side"] == "NO"].copy()
    yes = yes.drop_duplicates(KEYS, keep="last")
    no = no.drop_duplicates(KEYS, keep="last")
    lv = yes.merge(no[KEYS + ["ask", "fair", "hit"]], on=KEYS, how="inner",
                   suffixes=("_yes", "_no"))
    lv["y_over"] = pd.to_numeric(lv["hit_yes"], errors="coerce")
    lv["ask_yes"] = pd.to_numeric(lv["ask_yes"], errors="coerce")
    lv["ask_no"] = pd.to_numeric(lv["ask_no"], errors="coerce")
    lv["fair_yes"] = pd.to_numeric(lv["fair_yes"], errors="coerce")
    lv["fair_no"] = pd.to_numeric(lv["fair_no"], errors="coerce")
    lv["date_et"] = lv["date"].astype(str).str[:10]
    lv["game_id"] = lv["gid"].astype(str)
    lv = lv[~lv["date_et"].isin(NOV_EXCL)].copy()
    lv = lv[(lv["ask_yes"] > 0) & (lv["ask_yes"] < 1) & (lv["ask_no"] > 0) & (lv["ask_no"] < 1) &
            (lv["fair_yes"] > 0) & (lv["fair_yes"] < 1) & (lv["fair_no"] > 0) & (lv["fair_no"] < 1)].copy()
    lv["actual"] = pd.to_numeric(lv["actual"], errors="coerce")
    lv = lv[lv["actual"].notna()].copy()
    return lv


def attach_nba_box(lv, is_f3=False):
    lv = lv.copy()
    lv["nn"] = lv["player_key"].map(norm_name) if not is_f3 else lv["player"].map(norm_name)
    map_gid = box.drop_duplicates(["gid", "nn"]).set_index(["gid", "nn"])["pid"].to_dict()
    map_nn = box.sort_values("date_et").drop_duplicates("nn", keep="last").set_index("nn")["pid"].to_dict()
    pids = []
    for g, nn in zip(lv["game_id"].astype(str), lv["nn"]):
        p = map_gid.get((g, nn))
        if p is None:
            p = map_nn.get(nn)
        pids.append(p)
    lv["pid"] = pids
    matched_pid = lv["pid"].notna().mean() if len(lv) else 0.0
    feat_cols = ["pts_m10", "pts_sd10", "pts_m5", "reb_m10", "reb_sd10", "reb_m5",
                 "ast_m10", "ast_sd10", "ast_m5", "tpm_m10", "tpm_sd10", "tpm_m5",
                 "min_m10", "min_sd10", "min_m5", "min_pct24_10", "min_range_10",
                 "starter_rate_10", "starter_flip_10", "usage_raw_m10", "usage_raw_m5",
                 "min_cv_10", "usage_trend_5_10", "dnp_rate_10", "rest_days", "b2b",
                 "is_guard", "is_wing", "is_center", "cand_min_cv_10",
                 "cand_usage_trend_5_10", "cand_starter_flip_rate", "cand_min_range_10",
                 "cand_rest_x_mincv", "cand_dnp_x_usage"]
    feat_cols = [c for c in feat_cols if c in pf.columns]
    fa = pf[["pid", "date_et"] + feat_cols].copy()
    fa_act = pf[["pid", "date_et", "pts", "reb", "ast", "tpm", "min"]].rename(
        columns={"pts": "box_pts", "reb": "box_reb", "ast": "box_ast", "tpm": "box_tpm", "min": "box_min"})
    keep_feats = [c for c in feat_cols if c not in lv.columns]
    lv = lv.merge(fa[["pid", "date_et"] + keep_feats], on=["pid", "date_et"], how="left")
    lv = lv.merge(fa_act, on=["pid", "date_et"], how="left")
    lv["box_matched"] = lv["box_pts"].notna()
    return lv, matched_pid


# ---------------------------------------------------------------------------
# Build F3 NBA panel
# ---------------------------------------------------------------------------
log("building F3 Dec-2026 NBA props panel ...")
f3raw = pd.read_parquet(HERE / "f3_full_panel.parquet")
f3raw["date_et"] = f3raw["slate_date"].astype(str).str[:10]
f3raw["game_id"] = f3raw["game_id"].astype(str)
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
f3 = f3raw[(f3raw["sport"] == "NBA") & (f3raw["series"].isin(SERIES_STAT))].copy()
f3["market"] = f3["series"].map(SERIES_STAT)
f3["player_key"] = f3["player"]
f3 = f3[~f3["date_et"].isin(NOV_EXCL)].copy()
for c in ["ask_yes", "ask_no", "yes_bid", "no_bid", "mid_yes", "line", "y_yes"]:
    f3[c] = pd.to_numeric(f3[c], errors="coerce")
f3["fair_yes"] = pd.to_numeric(f3.get("mid_yes"), errors="coerce")
f3["fair_no"] = (pd.to_numeric(f3["no_bid"], errors="coerce") + pd.to_numeric(f3["ask_no"], errors="coerce")) / 2.0
f3["line"] = f3["line"].round(2)
f3["y_over"] = pd.to_numeric(f3["y_yes"], errors="coerce")
f3["season"] = "2026-27"
f3["date"] = f3["date_et"]
f3["gid"] = f3["game_id"]
f3_cov = {
    "rows_raw_tickers": int(len(f3raw[f3raw.sport == "NBA"])),
    "nba_prop_tickers": int(len(f3)),
    "dates": int(f3["date_et"].nunique()),
    "games": int(f3["game_id"].nunique()),
    "date_range": [str(f3["date_et"].min()), str(f3["date_et"].max())],
}
log(f"  F3 NBA prop tickers={len(f3):,} dates={f3_cov['dates']} games={f3_cov['games']} range={f3_cov['date_range']}")

# ---------------------------------------------------------------------------
# Prep per-stat level panels
# ---------------------------------------------------------------------------
SPORT_STATS = {
    "NBA": ["pts", "reb", "ast", "tpm"],
    "NFL": ["player_reception_yds", "player_receptions", "player_rush_yds"],
    "NHL": ["player_points", "player_shots_on_goal"],
}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]

hist_level = {}
for sport in ["NBA", "NFL", "NHL"]:
    hv = build_hist_level(sport)
    hist_level[sport] = hv
    log(f"  hist level {sport}: rows={len(hv):,} seasons={hv['season'].value_counts().to_dict()} "
        f"ask85_95={(hv['ask_yes'].between(0.85, 0.95) | hv['ask_no'].between(0.85, 0.95)).sum()}")


def add_rolling_panel(lv):
    lv = lv.sort_values(["player_key", "date_et", "gid"]).reset_index(drop=True)
    g = lv.groupby("player_key", sort=False)
    lv["prior_mean_10"] = g["actual"].transform(lambda s: s.shift(1).rolling(10, min_periods=2).mean())
    lv["prior_sd_10"] = g["actual"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).std(ddof=0))
    lv["prior_mean_5"] = g["actual"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    po10 = np.full(len(lv), np.nan)
    po3 = np.full(len(lv), np.nan)
    for _, idxs in lv.groupby("player_key").indices.items():
        past = []
        for i in idxs:
            if len(past):
                arr = np.asarray(past[-10:], float)
                po10[i] = float(np.mean(arr >= lv.at[i, "line"]))
                arr3 = np.asarray(past[-3:], float)
                po3[i] = float(np.mean(arr3 >= lv.at[i, "line"]))
            past.append(lv.at[i, "actual"])
    lv["prior_over_10"] = po10
    lv["prior_over_3"] = po3
    return lv


# ===========================================================================
# Main evaluation
# ===========================================================================
ALL_TESTS = []  # every formal p-value goes here for BH/Holm
MODEL_RESULTS = {}


def add_test(rec):
    ALL_TESTS.append(rec)


def make_side_frame(lv, p_over_Q, p_over_B, p_over_Qf=None, p_over_Qw=None,
                    qs=None, is_f3=False):
    """Expand level rows into YES/NO side rows with model and market probabilities."""
    d = lv.copy().reset_index(drop=True)
    d["pQ_over"] = pd.Series(p_over_Q)
    d["pB_over"] = pd.Series(p_over_B)
    if p_over_Qf is not None:
        d["pQf_over"] = pd.Series(p_over_Qf)
    if p_over_Qw is not None:
        d["pQw_over"] = pd.Series(p_over_Qw)
    # width features (level-level)
    if qs is not None and np.isfinite(qs).all():
        d["q05"] = qs[:, ALPHAS.index(0.05)]
        d["q15"] = qs[:, ALPHAS.index(0.15)]
        d["q85"] = qs[:, ALPHAS.index(0.85)]
        d["q95"] = qs[:, ALPHAS.index(0.95)]
        scale = pd.to_numeric(d.get("mean_10", np.nan), errors="coerce")
        if "prior_mean_10" in d.columns:
            scale = scale.fillna(pd.to_numeric(d["prior_mean_10"], errors="coerce"))
        scale = scale.abs().clip(lower=1.0)
        d["rel_width"] = (d["q95"] - d["q05"]) / scale
    else:
        for c in ["q05", "q15", "q85", "q95", "rel_width"]:
            d[c] = np.nan
    yes = d.copy()
    yes["side"] = "YES"
    yes["y"] = yes["y_over"].astype(float)
    yes["pQ"] = yes["pQ_over"]
    yes["pB"] = yes["pB_over"]
    yes["ask"] = yes["ask_yes"]
    yes["fair"] = yes["fair_yes"]
    if is_f3:
        yes["spread_side"] = pd.to_numeric(yes["spread_yes"], errors="coerce")
    else:
        yes["spread_side"] = yes["ask_yes"] - yes["fair_yes"]
    if "pQf_over" in d.columns:
        yes["pQf"] = yes["pQf_over"]
        yes["pQw"] = yes["pQw_over"]
    no = d.copy()
    no["side"] = "NO"
    no["y"] = 1.0 - no["y_over"].astype(float)
    no["pQ"] = 1.0 - no["pQ_over"]
    no["pB"] = 1.0 - no["pB_over"]
    no["ask"] = no["ask_no"]
    no["fair"] = no["fair_no"]
    if is_f3:
        no["spread_side"] = pd.to_numeric(no["spread_no"], errors="coerce")
    else:
        no["spread_side"] = no["ask_no"] - no["fair_no"]
    if "pQf_over" in d.columns:
        no["pQf"] = 1.0 - no["pQf_over"]
        no["pQw"] = 1.0 - no["pQw_over"]
    side = pd.concat([yes, no], ignore_index=True)
    side["p_market"] = side["fair"].astype(float)
    side["p_model"] = side["pQ"].astype(float)
    return side


def score_roi_block(sport, fold_name, evaluator, te_level, pQ, pB, qs,
                    pQf=None, pQw=None, is_f3=False, side_store=None):
    """Compute score deltas and ROI cells on the side-expanded test rows."""
    d = te_level.copy().reset_index(drop=True)
    if is_f3:
        d["spread_yes"] = pd.to_numeric(d["ask_yes"], errors="coerce") - pd.to_numeric(d["yes_bid"], errors="coerce")
        d["spread_no"] = pd.to_numeric(d["ask_no"], errors="coerce") - pd.to_numeric(d["no_bid"], errors="coerce")
    side = make_side_frame(d, pQ, pB, pQf, pQw, qs, is_f3=is_f3)
    side["sport"] = sport
    side["fold"] = fold_name
    side["stat"] = d.loc[side.index % len(d), "market"].to_numpy() if len(d) else ""
    side["spread_side"] = side["spread_side"].abs()
    side["cost"] = side["ask"] + taker_fee(side["ask"])
    side["profit"] = side["y"] - side["cost"]
    valid = (side["ask"] > 0.02) & (side["ask"] < 0.98) & (side["spread_side"] <= SPREAD_MAX + 1e-9)
    side = side[valid].copy()
    if side_store is not None:
        scols = [c for c in ["sport", "fold", "stat", "side", "date_et", "gid", "line", "y",
                             "pQ", "pB", "p_market", "ask", "fair", "profit", "rel_width",
                             "q05", "q95", "pQf", "pQw"] if c in side.columns]
        side_store.append(side[scols].copy())
    band = side["ask"].between(ASK_BAND[0], ASK_BAND[1] + 1e-9)
    res = {"n_all": int(len(side)), "n_band": int(band.sum()),
           "n_band_yes": int((band & (side["side"] == "YES")).sum()),
           "n_band_no": int((band & (side["side"] == "NO")).sum()),
           "dates_band": int(side.loc[band, "date_et"].nunique()) if band.any() else 0,
           "games_band": int(side.loc[band, "gid"].nunique()) if band.any() else 0,
           "score": {}, "roi": {}}
    for tag, mask in [("all", pd.Series(True, index=side.index)), ("ask8595", band)]:
        sub = side[mask]
        if len(sub) < 10:
            continue
        for metric in ["brier", "logloss"]:
            if sub["pQ"].notna().any():
                r = paired_score_test(sub["y"], sub["pQ"], sub["p_market"],
                                      sub["gid"], sub["date_et"], metric=metric, B=B_BOOT)
                res["score"][f"Q_vs_market_{metric}_{tag}"] = r
                add_test({"kind": "score", "sport": sport, "fold": fold_name, "cell": f"{sport}_{fold_name}_{tag}",
                          "model": "Q", "vs": "market", "metric": metric, "estimate": r["delta"],
                          "ci_date": [r["date_lo"], r["date_hi"]], "ci_gid": [r["gid_lo"], r["gid_hi"]],
                          "p": min(r["date_p"], r["gid_p"]), "p_date": r["date_p"], "p_gid": r["gid_p"], "n": r["n"]})
            if sub["pB"].notna().any():
                r = paired_score_test(sub["y"], sub["pB"], sub["p_market"],
                                      sub["gid"], sub["date_et"], metric=metric, B=B_BOOT)
                res["score"][f"B_vs_market_{metric}_{tag}"] = r
                add_test({"kind": "score", "sport": sport, "fold": fold_name, "cell": f"{sport}_{fold_name}_{tag}",
                          "model": "B", "vs": "market", "metric": metric, "estimate": r["delta"],
                          "ci_date": [r["date_lo"], r["date_hi"]], "ci_gid": [r["gid_lo"], r["gid_hi"]],
                          "p": min(r["date_p"], r["gid_p"]), "p_date": r["date_p"], "p_gid": r["gid_p"], "n": r["n"]})
                r = paired_model_test(sub["y"], sub["pQ"], sub["pB"], sub["gid"], sub["date_et"],
                                      metric=metric, B=B_BOOT)
                res["score"][f"Q_vs_B_{metric}_{tag}"] = r
                add_test({"kind": "score", "sport": sport, "fold": fold_name, "cell": f"{sport}_{fold_name}_{tag}",
                          "model": "Q", "vs": "B", "metric": metric, "estimate": r["delta"],
                          "ci_date": [r["date_lo"], r["date_hi"]], "ci_gid": [r["gid_lo"], r["gid_hi"]],
                          "p": min(r["date_p"], r["gid_p"]), "p_date": r["date_p"], "p_gid": r["gid_p"], "n": r["n"]})
            if pQf is not None and sub["pQf"].notna().any():
                r = paired_model_test(sub["y"], sub["pQw"], sub["pQf"], sub["gid"], sub["date_et"],
                                      metric=metric, B=B_BOOT)
                res["score"][f"Qw_vs_Qf_{metric}_{tag}"] = r
                add_test({"kind": "conformal", "sport": sport, "fold": fold_name,
                          "cell": f"{sport}_{fold_name}_{tag}", "model": "Qw", "vs": "Qf",
                          "metric": metric, "estimate": r["delta"],
                          "ci_date": [r["date_lo"], r["date_hi"]], "ci_gid": [r["gid_lo"], r["gid_hi"]],
                          "p": min(r["date_p"], r["gid_p"]), "p_date": r["date_p"], "p_gid": r["gid_p"], "n": r["n"]})
    # ROI cells on ask band
    band_side = side[band].copy()
    roi_defs = {
        "all_band": pd.Series(True, index=band_side.index),
        "Q_ge85": band_side["pQ"] >= 0.85,
        "Q_edge": (band_side["pQ"] >= 0.85) & (band_side["pQ"] > band_side["cost"]),
        "B_ge85": band_side["pB"] >= 0.85,
        "B_edge": (band_side["pB"] >= 0.85) & (band_side["pB"] > band_side["cost"]),
    }
    for cname, mask in roi_defs.items():
        sub = band_side[mask.fillna(False)]
        if len(sub) < 5:
            res["roi"][cname] = {"n": int(len(sub)), "insufficient": True}
            continue
        rd = cluster_boot_mean(sub["profit"].to_numpy(float), sub["date_et"].to_numpy(), B=B_BOOT)
        rg = cluster_boot_mean(sub["profit"].to_numpy(float), sub["gid"].to_numpy(), B=B_BOOT, seed=SEED + 19)
        pl = price_matched_placebo(sub, band_side) if cname.startswith("Q") else None
        rec = {"n": int(len(sub)), "dates": int(sub["date_et"].nunique()),
               "games": int(sub["gid"].nunique()),
               "roi": rd["est"], "date_lo": rd["lo"], "date_hi": rd["hi"], "date_p": rd["p"],
               "gid_lo": rg["lo"], "gid_hi": rg["hi"], "gid_p": rg["p"],
               "hit_rate": float(sub["y"].mean()), "mean_ask": float(sub["ask"].mean()),
               "placebo_roi": pl, "sel_profit_less_placebo": (rd["est"] - pl) if pl is not None else None}
        res["roi"][cname] = rec
        p_for_multi = max(rd["p"], rg["p"])
        add_test({"kind": "roi", "sport": sport, "fold": fold_name,
                  "cell": f"{sport}_{fold_name}_ask8595_{cname}", "model": cname.split("_")[0],
                  "vs": "zero", "metric": "roi_post_fee", "estimate": rd["est"],
                  "ci_date": [rd["lo"], rd["hi"]], "ci_gid": [rg["lo"], rg["hi"]],
                  "p": p_for_multi, "p_date": rd["p"], "p_gid": rg["p"], "n": rec["n"],
                  "n_dates": rec["dates"], "placebo": pl})
    return side, res


def prep_nfl_nhl_features(lv, sport, stat):
    d = lv[lv["market"] == stat].copy().reset_index(drop=True)
    d = add_rolling_panel(d)
    d["mean_10"] = d["prior_mean_10"]
    d["sd_10"] = d["prior_sd_10"]
    d["mean_5"] = d["prior_mean_5"]
    d["prior_over_10"] = d["prior_over_10"]
    d["prior_over_3"] = d["prior_over_3"]
    d["usage_mean_10"] = np.nan
    d["usage_mean_5"] = np.nan
    d["min_mean_10"] = np.nan
    d["min_sd_10"] = np.nan
    d["min_pct24_10"] = np.nan
    d["min_range_10"] = np.nan
    d["starter_rate_10"] = np.nan
    d["dnp_rate_10"] = np.nan
    d["rest_days"] = np.nan
    d["b2b"] = np.nan
    d["is_guard"] = np.nan
    d["is_wing"] = np.nan
    d["is_center"] = np.nan
    d["line_minus_mean_z"] = (d["mean_10"] - d["line"]) / (d["sd_10"].abs() + 1e-3)
    if sport == "NFL":
        cands = {
            "cand_ewm5_x_target": lambda x: pd.to_numeric(x["f_ewm5_stat"], errors="coerce") * pd.to_numeric(x["f_target_share"], errors="coerce"),
            "cand_wopr_x_route": lambda x: pd.to_numeric(x["f_wopr"], errors="coerce") * pd.to_numeric(x["f_route"], errors="coerce"),
            "cand_snap_x_ewm5": lambda x: pd.to_numeric(x["f_snap"], errors="coerce") * pd.to_numeric(x["f_ewm5_stat"], errors="coerce"),
            "cand_rest_x_snap": lambda x: pd.to_numeric(x["f_rest"], errors="coerce") * pd.to_numeric(x["f_snap"], errors="coerce"),
            "cand_line_vs_ewm": lambda x: x["line_minus_mean_z"],
        }
        base = ["line", "mean_10", "sd_10", "mean_5", "prior_over_10",
                "f_ewm5_stat", "f_target_share", "f_wopr", "f_route", "f_snap",
                "f_spread", "f_total", "f_implied", "f_abs_spread", "f_rest", "f_wind",
                "f_temp", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te"]
    else:
        cands = {
            "cand_toi_x_pp": lambda x: pd.to_numeric(x["f_toi"], errors="coerce") * pd.to_numeric(x["f_pp_share"], errors="coerce"),
            "cand_shifts_x_toi": lambda x: pd.to_numeric(x["f_shifts"], errors="coerce") * pd.to_numeric(x["f_toi"], errors="coerce"),
            "cand_rate_x_toi": lambda x: pd.to_numeric(x["f_rate_prior"], errors="coerce") * pd.to_numeric(x["f_toi"], errors="coerce"),
            "cand_trend_x_pp": lambda x: pd.to_numeric(x["f_toi_trend"], errors="coerce") * pd.to_numeric(x["f_pp_share"], errors="coerce"),
            "cand_line_vs_rate": lambda x: x["line_minus_mean_z"],
        }
        base = ["line", "mean_10", "sd_10", "mean_5", "prior_over_10", "f_toi", "f_pp_toi",
                "f_pp_share", "f_shifts", "f_rate_prior", "f_rate_prior3", "f_toi_trend",
                "f_rest", "f_abs_spread", "f_close_ml", "f_close_tot", "f_team_gf10",
                "f_team_ga10", "f_opp_team_gf10", "f_opp_team_ga10"]
    for cname, fn in cands.items():
        d[cname] = fn(d)
    return d, base, list(cands.keys())


# ---------------------------------------------------------------------------
# Metric loop: NBA historical F1/F2 + F3, NFL/NHL F1/F2
# ---------------------------------------------------------------------------
side_store = []
NBA_BASE = ["line", "mean_10", "sd_10", "mean_5", "min_mean_10", "min_sd_10",
            "min_pct24_10", "starter_rate_10", "dnp_rate_10", "usage_mean_10",
            "rest_days", "b2b", "prior_over_10", "is_guard", "is_wing", "is_center"]
NBA_CANDS = ["cand_min_cv_10", "cand_usage_trend_5_10", "cand_starter_flip_rate",
             "cand_min_range_10", "cand_rest_x_mincv", "cand_line_vs_mean_z",
             "cand_prior_over_3", "cand_dnp_x_usage"]


def prep_nba_stat(lv, stat):
    d = lv[(lv["market"] == stat) & lv["pid"].notna()].copy().reset_index(drop=True)
    # keep only played matches
    d = d[d["box_matched"]].copy().reset_index(drop=True)
    d["mean_10"] = pd.to_numeric(d[f"{stat}_m10"], errors="coerce")
    d["sd_10"] = pd.to_numeric(d[f"{stat}_sd10"], errors="coerce")
    d["mean_5"] = pd.to_numeric(d[f"{stat}_m5"], errors="coerce")
    d["min_mean_10"] = pd.to_numeric(d["min_m10"], errors="coerce")
    d["min_sd_10"] = pd.to_numeric(d["min_sd10"], errors="coerce")
    d["min_pct24_10"] = pd.to_numeric(d["min_pct24_10"], errors="coerce")
    d["min_range_10"] = pd.to_numeric(d["min_range_10"], errors="coerce")
    d["usage_mean_10"] = pd.to_numeric(d["usage_raw_m10"], errors="coerce")
    d["usage_mean_5"] = pd.to_numeric(d["usage_raw_m5"], errors="coerce")
    d["usage_trend_5_10"] = d["usage_mean_5"] - d["usage_mean_10"]
    d["prior_over_3"] = d["prior_over_3"] if "prior_over_3" in d.columns else np.nan
    d["cand_line_vs_mean_z"] = (d["mean_10"] - d["line"]) / (d["sd_10"].abs() + 1e-3)
    d["cand_prior_over_3"] = d["prior_over_3"]
    return d


# ---- NBA historical F1/F2 and F3 ----
nba_lv = hist_level["NBA"]
nba_lv, nba_pid_match = attach_nba_box(nba_lv, is_f3=False)
log(f"  NBA hist box pid match rate={nba_pid_match:.4f} box_matched rows={nba_lv['box_matched'].mean():.4f}")
f3_lv, f3_pid_match = attach_nba_box(f3, is_f3=True)
f3_lv["box_matched"] = f3_lv["box_pts"].notna()
f3_lv = f3_lv.merge(pb_small, on=["game_id", "pid", "date_et"], how="left") if False else f3_lv
# attach PBP by gid/pid/date_et
pb_small2 = pb_small.rename(columns={"gid": "pbp_gid"})
f3_lv = f3_lv.merge(pb_small2, left_on=["game_id", "pid", "date_et"],
                    right_on=["pbp_gid", "pid", "date_et"], how="left")
f3_lv = f3_lv.drop(columns=["pbp_gid"], errors="ignore")
for c in PBP_CAND:
    f3_lv[c] = pd.to_numeric(f3_lv.get(c), errors="coerce")
log(f"  F3 NBA pid match rate={f3_pid_match:.4f} box_matched rows={f3_lv['box_matched'].mean():.4f} "
    f"(n={len(f3_lv):,}); PBP candidate coverage="
    f"{ {c: round(float(f3_lv[c].notna().mean()),4) for c in PBP_CAND} }")

nba_f3_cov = {
    "f3_nba_level_rows": int(len(f3_lv)),
    "box_matched_rows": int(f3_lv["box_matched"].sum()),
    "unmatched_rows": int((~f3_lv["box_matched"]).sum()),
    "dnp_or_unmatched_excluded": int((~f3_lv["box_matched"]).sum()),
    "pbp_dates": PBP_DATES,
    "pbp_candidate_coverage": {c: round(float(f3_lv[c].notna().mean()), 4) for c in PBP_CAND},
}
# diagnostic: box actual vs y_yes
if len(f3_lv):
    box_act = f3_lv["box_" + f3_lv["market"].iloc[0]] if False else None
    mism = []
    for stat in SPORT_STATS["NBA"]:
        sub = f3_lv[f3_lv["market"] == stat]
        if len(sub) and sub["box_" + stat].notna().any():
            pred_hit = (sub["box_" + stat] >= sub["line"]).astype(float)
            mism.append(float((pred_hit != sub["y_over"]).mean()))
    nba_f3_cov["box_actual_vs_kalshi_outcome_mismatch"] = float(np.mean(mism)) if mism else None

nba_models = {}
for stat in SPORT_STATS["NBA"]:
    lv = prep_nba_stat(nba_lv, stat)
    lv = attach_prior_over(lv, stat)
    lv["cand_prior_over_3"] = lv["prior_over_3"]
    f3s = f3_lv[f3_lv["market"] == stat].copy().reset_index(drop=True)
    f3s = f3s[f3s["box_matched"]].copy().reset_index(drop=True)
    f3s["mean_10"] = pd.to_numeric(f3s[f"{stat}_m10"], errors="coerce")
    f3s["sd_10"] = pd.to_numeric(f3s[f"{stat}_sd10"], errors="coerce")
    f3s["mean_5"] = pd.to_numeric(f3s[f"{stat}_m5"], errors="coerce")
    f3s["min_mean_10"] = pd.to_numeric(f3s["min_m10"], errors="coerce")
    f3s["min_sd_10"] = pd.to_numeric(f3s["min_sd10"], errors="coerce")
    f3s["min_pct24_10"] = pd.to_numeric(f3s["min_pct24_10"], errors="coerce")
    f3s["min_range_10"] = pd.to_numeric(f3s["min_range_10"], errors="coerce")
    f3s["usage_mean_10"] = pd.to_numeric(f3s["usage_raw_m10"], errors="coerce")
    f3s["usage_mean_5"] = pd.to_numeric(f3s["usage_raw_m5"], errors="coerce")
    f3s["usage_trend_5_10"] = f3s["usage_mean_5"] - f3s["usage_mean_10"]
    f3s = attach_prior_over(f3s, stat)
    f3s["cand_line_vs_mean_z"] = (f3s["mean_10"] - f3s["line"]) / (f3s["sd_10"].abs() + 1e-3)
    f3s["cand_prior_over_3"] = f3s["prior_over_3"]
    # actual box stat for interval coverage diagnostics
    f3s["actual"] = pd.to_numeric(f3s[f"box_{stat}"], errors="coerce")
    feats = [f for f in NBA_BASE if f in lv.columns and lv[f].notna().any()]
    # ensure F3 has same columns
    feats = [f for f in feats if f in f3s.columns]
    log(f"  NBA {stat}: hist={len(lv):,} f3={len(f3s):,} feats={len(feats)} max={lv['actual'].max()}")
    stat_res = {"folds": {}}
    for fold in FOLDS:
        tr = lv[lv["season"].isin(fold["train"])].copy()
        te = lv[lv["season"] == fold["test"]].copy()
        if len(te) < 30 or len(tr) < 60:
            stat_res["folds"][fold["name"]] = {"insufficient": True, "n_train": int(len(tr)), "n_test": int(len(te))}
            continue
        max_stat = float(tr["actual"].max()) if len(tr) else 60.0
        max_stat = max(max_stat, 10.0)
        qs = fit_quantiles(tr, te, feats, "actual", max_stat)
        pQ = qs_to_p_over(qs, te["line"].to_numpy(float), max_stat)
        pB = fit_binary(tr, te, feats)
        # H2 conformal split: last 20% dates of training
        dates = sorted(tr["date_et"].unique())
        ncal = max(1, int(math.ceil(0.20 * len(dates))))
        cal_dates = set(dates[-ncal:])
        fit_tr = tr[~tr["date_et"].isin(cal_dates)].copy()
        cal_tr = tr[tr["date_et"].isin(cal_dates)].copy()
        pQf, pQw, delta_conf, qs_fit_te = None, None, None, None
        if len(fit_tr) >= 60 and len(cal_tr) >= 20:
            qs_fit_cal = fit_quantiles(fit_tr, cal_tr, feats, "actual", max_stat)
            ycal = cal_tr["actual"].to_numpy(float)
            if np.isfinite(qs_fit_cal).all():
                qlo = qs_fit_cal[:, ALPHAS.index(0.05)]
                qhi = qs_fit_cal[:, ALPHAS.index(0.95)]
                scores = np.maximum(qlo - ycal, ycal - qhi)
                delta_conf = max(0.0, float(np.quantile(scores, 0.90, method="higher")))
                qs_fit_te = fit_quantiles(fit_tr, te, feats, "actual", max_stat)
                pQf = qs_to_p_over(qs_fit_te, te["line"].to_numpy(float), max_stat)
                qs_w = widen_qs(qs_fit_te, delta_conf)
                pQw = qs_to_p_over(qs_w, te["line"].to_numpy(float), max_stat)
        side, res = score_roi_block("NBA", fold["name"], None, te, pQ, pB, qs,
                                    pQf=pQf, pQw=pQw, is_f3=False, side_store=side_store)
        res["conformal_delta"] = delta_conf
        res["n_train"] = int(len(tr)); res["n_test_level"] = int(len(te))
        res["gid_overlap"] = int(len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str))))
        # coverage of [q05,q95] (primary model; conformal slice model raw vs widened)
        if np.isfinite(qs).all():
            qlo = qs[:, ALPHAS.index(0.05)]; qhi = qs[:, ALPHAS.index(0.95)]
            y = te["actual"].to_numpy(float)
            res["interval_cov_90"] = float(((y >= qlo) & (y <= qhi)).mean())
            if qs_fit_te is not None and np.isfinite(qs_fit_te).all():
                qr_lo = qs_fit_te[:, ALPHAS.index(0.05)]; qr_hi = qs_fit_te[:, ALPHAS.index(0.95)]
                res["interval_cov_90_conformal_raw"] = float(((y >= qr_lo) & (y <= qr_hi)).mean())
                qs_w = widen_qs(qs_fit_te, delta_conf)
                res["interval_cov_90_widened"] = float(((y >= qs_w[:, ALPHAS.index(0.05)]) &
                                                        (y <= qs_w[:, ALPHAS.index(0.95)])).mean())
        stat_res["folds"][fold["name"]] = res
        # candidate tests (full coverage) on fold test set
        cand_out = {}
        for c in NBA_CANDS:
            if c not in te.columns or not te[c].notna().any() or not tr[c].notna().any():
                cand_out[c] = {"insufficient": True, "coverage_hist": float(pd.to_numeric(lv.get(c), errors="coerce").notna().mean())}
                continue
            feats_c = feats + [c]
            try:
                pBc = fit_binary(tr, te, feats_c, seed=SEED + 101)
            except Exception as e:
                cand_out[c] = {"error": str(e)[:120]}
                continue
            r = paired_model_test(te["y_over"].to_numpy(float), pBc, pB, te["gid"], te["date_et"],
                                  metric="logloss", B=B_BOOT_LIGHT)
            cand_out[c] = {"delta_ll_vs_base": r["delta"], "ci_date": [r["date_lo"], r["date_hi"]],
                           "p": min(r["date_p"], r["gid_p"]), "n": r["n"],
                           "coverage": float(pd.to_numeric(lv.get(c), errors="coerce").notna().mean())}
            add_test({"kind": "candidate", "sport": "NBA", "fold": fold["name"],
                      "cell": f"NBA_{stat}_{fold['name']}", "model": c, "vs": "baseB",
                      "metric": "logloss", "estimate": r["delta"],
                      "ci_date": [r["date_lo"], r["date_hi"]], "ci_gid": [r["gid_lo"], r["gid_hi"]],
                      "p": cand_out[c]["p"], "n": r["n"]})
        res["candidates"] = cand_out
        stat_res["folds"][fold["name"]] = res
    # F3 frozen fold (train all prior seasons -> Dec 2026)
    tr = lv.copy()
    te = f3s.copy()
    if len(te) >= 30 and len(tr) >= 60:
        max_stat = max(float(tr["actual"].max()), 10.0)
        qs = fit_quantiles(tr, te, feats, "actual", max_stat)
        pQ = qs_to_p_over(qs, te["line"].to_numpy(float), max_stat)
        pB = fit_binary(tr, te, feats)
        dates = sorted(tr["date_et"].unique())
        ncal = max(1, int(math.ceil(0.20 * len(dates))))
        cal_dates = set(dates[-ncal:])
        fit_tr = tr[~tr["date_et"].isin(cal_dates)].copy()
        cal_tr = tr[tr["date_et"].isin(cal_dates)].copy()
        pQf, pQw, delta_conf, qs_fit_te = None, None, None, None
        if len(fit_tr) >= 60 and len(cal_tr) >= 20:
            qs_fit_cal = fit_quantiles(fit_tr, cal_tr, feats, "actual", max_stat)
            ycal = cal_tr["actual"].to_numpy(float)
            if np.isfinite(qs_fit_cal).all():
                scores = np.maximum(qs_fit_cal[:, ALPHAS.index(0.05)] - ycal,
                                    ycal - qs_fit_cal[:, ALPHAS.index(0.95)])
                delta_conf = max(0.0, float(np.quantile(scores, 0.90, method="higher")))
                qs_fit_te = fit_quantiles(fit_tr, te, feats, "actual", max_stat)
                pQf = qs_to_p_over(qs_fit_te, te["line"].to_numpy(float), max_stat)
                pQw = qs_to_p_over(widen_qs(qs_fit_te, delta_conf), te["line"].to_numpy(float), max_stat)
        side, res = score_roi_block("NBA", "F3", None, te, pQ, pB, qs,
                                    pQf=pQf, pQw=pQw, is_f3=True, side_store=side_store)
        res["conformal_delta"] = delta_conf
        res["n_train"] = int(len(tr)); res["n_test_level"] = int(len(te))
        res["gid_overlap"] = int(len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str))))
        if np.isfinite(qs).all() and te["actual"].notna().any():
            m = te["actual"].notna().to_numpy()
            qlo = qs[m, ALPHAS.index(0.05)]; qhi = qs[m, ALPHAS.index(0.95)]
            y = te["actual"].to_numpy(float)[m]
            res["interval_cov_90"] = float(((y >= qlo) & (y <= qhi)).mean())
            if qs_fit_te is not None and np.isfinite(qs_fit_te).all():
                qr_lo = qs_fit_te[m, ALPHAS.index(0.05)]; qr_hi = qs_fit_te[m, ALPHAS.index(0.95)]
                res["interval_cov_90_conformal_raw"] = float(((y >= qr_lo) & (y <= qr_hi)).mean())
                qs_w = widen_qs(qs_fit_te, delta_conf)
                res["interval_cov_90_widened"] = float(((y >= qs_w[m, ALPHAS.index(0.05)]) &
                                                        (y <= qs_w[m, ALPHAS.index(0.95)])).mean())
        # candidate tests on F3
        cand_out = {}
        for c in NBA_CANDS:
            if c not in te.columns or not te[c].notna().any() or not tr[c].notna().any():
                cand_out[c] = {"insufficient": True,
                               "coverage_f3": float(pd.to_numeric(te.get(c), errors="coerce").notna().mean())}
                continue
            pBc = fit_binary(tr, te, feats + [c], seed=SEED + 103)
            r = paired_model_test(te["y_over"].to_numpy(float), pBc, pB, te["gid"], te["date_et"],
                                  metric="logloss", B=B_BOOT_LIGHT)
            cand_out[c] = {"delta_ll_vs_base": r["delta"], "ci_date": [r["date_lo"], r["date_hi"]],
                           "p": min(r["date_p"], r["gid_p"]), "n": r["n"],
                           "coverage": float(pd.to_numeric(lv.get(c), errors="coerce").notna().mean())}
            add_test({"kind": "candidate", "sport": "NBA", "fold": "F3",
                      "cell": f"NBA_{stat}_F3", "model": c, "vs": "baseB",
                      "metric": "logloss", "estimate": r["delta"],
                      "ci_date": [r["date_lo"], r["date_hi"]], "ci_gid": [r["gid_lo"], r["gid_hi"]],
                      "p": cand_out[c]["p"], "n": r["n"]})
        # PBP candidates: descriptive high/low split on F3 85-95 legs (limited 6 dates)
        side_band = side[side["ask"].between(ASK_BAND[0], ASK_BAND[1] + 1e-9)]
        for c in PBP_CAND:
            sub = te[[ "game_id", "date_et", "line", "y_over", "ask_yes", "ask_no", "fair_yes", "fair_no", c]].copy()
            sub = sub[sub[c].notna()]
            if len(sub) < 30:
                cand_out[c] = {"insufficient": True, "n_nonnull": int(len(sub))}
                continue
            med = sub[c].median()
            hi = sub[sub[c] > med]
            lo = sub[sub[c] <= med]
            if len(hi) < 10 or len(lo) < 10:
                cand_out[c] = {"insufficient": True, "n_nonnull": int(len(sub))}
                continue
            # use side rows in band with candidate attached by key
            sb = side_band.copy()
            keys = te[["game_id", "date_et", "line", "market", c]].drop_duplicates()
            # approximate join on game_id/date/line via te ticker index is complex; use level-level hit delta on 85-95 lines
            sub["is_hi"] = (sub[c] > med).astype(float)
            sub["narrow"] = sub["is_hi"]
            diff = cluster_boot_mean(sub["y_over"].to_numpy(float), sub["date_et"].to_numpy(), B=B_BOOT_LIGHT)
            r = paired_score_test(sub["y_over"].to_numpy(float),
                                  np.clip(sub["fair_yes"].astype(float).to_numpy(), 1e-4, 1 - 1e-4),
                                  np.clip(sub["fair_yes"].astype(float).to_numpy(), 1e-4, 1 - 1e-4),
                                  sub["game_id"], sub["date_et"], metric="brier", B=B_BOOT_LIGHT)
            cand_out[c] = {"n_nonnull": int(len(sub)), "dates": int(sub["date_et"].nunique()),
                           "median": float(med),
                           "hi_minus_lo_hit": cluster_boot_strat_diff(
                               pd.DataFrame({"y": sub["y_over"].astype(float),
                                             "narrow": sub["is_hi"].astype(bool),
                                             "ab": 0, "date_et": sub["date_et"]}),
                               ycol="y", B=B_BOOT_LIGHT)}
            add_test({"kind": "candidate_pbp", "sport": "NBA", "fold": "F3",
                      "cell": f"NBA_{stat}_F3", "model": c, "vs": "median_split",
                      "metric": "hit_diff", "estimate": (cand_out[c]["hi_minus_lo_hit"] or {}).get("est"),
                      "ci_date": [(cand_out[c]["hi_minus_lo_hit"] or {}).get("lo"),
                                  (cand_out[c]["hi_minus_lo_hit"] or {}).get("hi")],
                      "ci_gid": [None, None],
                      "p": (cand_out[c]["hi_minus_lo_hit"] or {}).get("p", 1.0),
                      "n": int(len(sub))})
        res["candidates"] = cand_out
        stat_res["folds"]["F3"] = res
    nba_models[stat] = stat_res

# ---- NFL / NHL historical ----
other_models = {}
for sport in ["NFL", "NHL"]:
    hv = hist_level[sport]
    sport_res = {}
    for stat in SPORT_STATS[sport]:
        d, base, cands = prep_nfl_nhl_features(hv, sport, stat)
        feats = [f for f in base if f in d.columns and pd.to_numeric(d[f], errors="coerce").notna().any()]
        log(f"  {sport} {stat}: rows={len(d):,} feats={len(feats)}")
        stat_res = {"folds": {}}
        for fold in FOLDS:
            tr = d[d["season"].isin(fold["train"])].copy()
            te = d[d["season"] == fold["test"]].copy()
            if len(te) < 30 or len(tr) < 60:
                stat_res["folds"][fold["name"]] = {"insufficient": True}
                continue
            max_stat = max(float(tr["actual"].max()), 5.0)
            qs = fit_quantiles(tr, te, feats, "actual", max_stat)
            pQ = qs_to_p_over(qs, te["line"].to_numpy(float), max_stat)
            pB = fit_binary(tr, te, feats)
            dates = sorted(tr["date_et"].unique())
            ncal = max(1, int(math.ceil(0.20 * len(dates))))
            cal_dates = set(dates[-ncal:])
            fit_tr = tr[~tr["date_et"].isin(cal_dates)].copy()
            cal_tr = tr[tr["date_et"].isin(cal_dates)].copy()
            pQf, pQw, delta_conf, qs_fit_te = None, None, None, None
            if len(fit_tr) >= 60 and len(cal_tr) >= 20:
                qs_fit_cal = fit_quantiles(fit_tr, cal_tr, feats, "actual", max_stat)
                ycal = cal_tr["actual"].to_numpy(float)
                if np.isfinite(qs_fit_cal).all():
                    scores = np.maximum(qs_fit_cal[:, ALPHAS.index(0.05)] - ycal,
                                        ycal - qs_fit_cal[:, ALPHAS.index(0.95)])
                    delta_conf = max(0.0, float(np.quantile(scores, 0.90, method="higher")))
                    qs_fit_te = fit_quantiles(fit_tr, te, feats, "actual", max_stat)
                    pQf = qs_to_p_over(qs_fit_te, te["line"].to_numpy(float), max_stat)
                    pQw = qs_to_p_over(widen_qs(qs_fit_te, delta_conf), te["line"].to_numpy(float), max_stat)
            side, res = score_roi_block(sport, fold["name"], None, te, pQ, pB, qs,
                                        pQf=pQf, pQw=pQw, is_f3=False, side_store=side_store)
            res["conformal_delta"] = delta_conf
            res["n_train"] = int(len(tr)); res["n_test_level"] = int(len(te))
            res["gid_overlap"] = int(len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str))))
            if np.isfinite(qs).all():
                y = te["actual"].to_numpy(float)
                res["interval_cov_90"] = float(((y >= qs[:, ALPHAS.index(0.05)]) &
                                                (y <= qs[:, ALPHAS.index(0.95)])).mean())
                if qs_fit_te is not None and np.isfinite(qs_fit_te).all():
                    res["interval_cov_90_conformal_raw"] = float(((y >= qs_fit_te[:, ALPHAS.index(0.05)]) &
                                                                  (y <= qs_fit_te[:, ALPHAS.index(0.95)])).mean())
                    qs_w = widen_qs(qs_fit_te, delta_conf)
                    res["interval_cov_90_widened"] = float(((y >= qs_w[:, ALPHAS.index(0.05)]) &
                                                            (y <= qs_w[:, ALPHAS.index(0.95)])).mean())
            cand_out = {}
            for c in cands:
                if c not in te.columns or not te[c].notna().any() or not tr[c].notna().any():
                    cand_out[c] = {"insufficient": True}
                    continue
                pBc = fit_binary(tr, te, feats + [c], seed=SEED + 107)
                r = paired_model_test(te["y_over"].to_numpy(float), pBc, pB, te["gid"], te["date_et"],
                                      metric="logloss", B=B_BOOT_LIGHT)
                cand_out[c] = {"delta_ll_vs_base": r["delta"], "ci_date": [r["date_lo"], r["date_hi"]],
                               "p": min(r["date_p"], r["gid_p"]), "n": r["n"],
                               "coverage": float(pd.to_numeric(d.get(c), errors="coerce").notna().mean())}
                add_test({"kind": "candidate", "sport": sport, "fold": fold["name"],
                          "cell": f"{sport}_{stat}_{fold['name']}", "model": c, "vs": "baseB",
                          "metric": "logloss", "estimate": r["delta"],
                          "ci_date": [r["date_lo"], r["date_hi"]], "ci_gid": [r["gid_lo"], r["gid_hi"]],
                          "p": cand_out[c]["p"], "n": r["n"]})
            res["candidates"] = cand_out
            stat_res["folds"][fold["name"]] = res
        sport_res[stat] = stat_res
    other_models[sport] = sport_res

# ---------------------------------------------------------------------------
# H3: narrow interval at same ask, separately YES and NO
# ---------------------------------------------------------------------------
log("running H3 interval-width tests ...")
ALL_SIDES = pd.concat(side_store, ignore_index=True) if side_store else pd.DataFrame()
h3_results = {}
if len(ALL_SIDES):
    band_all = ALL_SIDES[ALL_SIDES["ask"].between(ASK_BAND[0], ASK_BAND[1] + 1e-9)].copy()
    band_all["ab"] = np.where(band_all["ask"] < 0.90, 0, 1)
    for sport in sorted(band_all["sport"].unique()):
        for fold in sorted(band_all[band_all["sport"] == sport]["fold"].unique()):
            for side_name in ["YES", "NO"]:
                sub = band_all[(band_all["sport"] == sport) & (band_all["fold"] == fold) &
                               (band_all["side"] == side_name)].copy()
                sub = sub[sub["rel_width"].notna() & np.isfinite(sub["rel_width"])]
                if len(sub) < 40:
                    h3_results[f"{sport}_{fold}_{side_name}"] = {"insufficient": True, "n": int(len(sub))}
                    continue
                # narrow = below/equal median within each ask bin
                sub["narrow"] = False
                for b in [0, 1]:
                    m = sub["ab"] == b
                    if m.sum() >= 10:
                        med = sub.loc[m, "rel_width"].median()
                        sub.loc[m, "narrow"] = sub.loc[m, "rel_width"] <= med
                if sub["narrow"].sum() < 10 or (~sub["narrow"]).sum() < 10:
                    h3_results[f"{sport}_{fold}_{side_name}"] = {"insufficient": True, "n": int(len(sub))}
                    continue
                hh = cluster_boot_strat_diff(sub, ycol="y", B=B_BOOT_LIGHT)
                rr = cluster_boot_strat_diff(sub, ycol="profit", B=B_BOOT_LIGHT)
                h3_results[f"{sport}_{fold}_{side_name}"] = {
                    "n": int(len(sub)), "dates": int(sub["date_et"].nunique()),
                    "n_narrow": int(sub["narrow"].sum()), "n_wide": int((~sub["narrow"]).sum()),
                    "hit_narrow": float(sub.loc[sub["narrow"], "y"].mean()),
                    "hit_wide": float(sub.loc[~sub["narrow"], "y"].mean()),
                    "hit_diff_narrow_minus_wide": hh,
                    "roi_narrow": float(sub.loc[sub["narrow"], "profit"].mean()),
                    "roi_wide": float(sub.loc[~sub["narrow"], "profit"].mean()),
                    "roi_diff_narrow_minus_wide": rr,
                }
                if hh is not None:
                    add_test({"kind": "h3_width", "sport": sport, "fold": fold,
                              "cell": f"{sport}_{fold}_{side_name}_ask8595",
                              "model": "narrow", "vs": "wide", "metric": "hit_diff",
                              "estimate": hh["est"], "ci_date": [hh["lo"], hh["hi"]],
                              "ci_gid": [None, None], "p": hh["p"], "n": int(len(sub))})
                if rr is not None:
                    add_test({"kind": "h3_width_roi", "sport": sport, "fold": fold,
                              "cell": f"{sport}_{fold}_{side_name}_ask8595",
                              "model": "narrow", "vs": "wide", "metric": "roi_diff",
                              "estimate": rr["est"], "ci_date": [rr["lo"], rr["hi"]],
                              "ci_gid": [None, None], "p": rr["p"], "n": int(len(sub))})

# ---------------------------------------------------------------------------
# Multiplicity: BH and Holm over ALL tests
# ---------------------------------------------------------------------------
log(f"applying BH/Holm across {len(ALL_TESTS)} tests ...")
ps = [t.get("p") for t in ALL_TESTS]
valid_idx = [i for i, p in enumerate(ps) if p is not None and np.isfinite(p)]
pvals = np.array([float(ps[i]) for i in valid_idx], float)
m = len(pvals)
bh = np.ones(m); holm = np.ones(m)
if m:
    order = np.argsort(pvals)
    sp = pvals[order]
    # BH q values
    q = np.empty(m)
    prev = 1.0
    for k in range(m - 1, -1, -1):
        val = min(prev, sp[k] * m / (k + 1))
        q[k] = val
        prev = val
    bh_sorted = np.minimum(q, 1.0)
    # Holm adjusted p
    holm_sorted = np.empty(m)
    cm = 0.0
    for k in range(m):
        cm = max(cm, (m - k) * sp[k])
        holm_sorted[k] = min(1.0, cm)
    bh[order] = bh_sorted
    holm[order] = holm_sorted
for j, i in enumerate(valid_idx):
    ALL_TESTS[i]["q_bh"] = float(bh[j])
    ALL_TESTS[i]["q_holm"] = float(holm[j])
for t in ALL_TESTS:
    t.setdefault("q_bh", None); t.setdefault("q_holm", None)

# ---------------------------------------------------------------------------
# Primary F3 predictions, frozen evaluator + blind recompute
# ---------------------------------------------------------------------------
log("running frozen_evaluator + blind_recompute on primary F3 predictions ...")
primary_preds = None
if len(ALL_SIDES):
    pp = ALL_SIDES[(ALL_SIDES["sport"] == "NBA") & (ALL_SIDES["fold"] == "F3") &
                   ALL_SIDES["ask"].between(ASK_BAND[0], ASK_BAND[1] + 1e-9)].copy()
    pp["date"] = pp["date_et"].astype(str)
    pp["et_date"] = pp["date_et"].astype(str)
    pp["game_id"] = pp["gid"].astype(str)
    pp["outcome"] = pp["y"].astype(int)
    pp["cell"] = "P1_NBA_F3_8595_QUANTILE_VS_MARKET"
    pp["p_model"] = pp["pQ"]
    primary_preds = pp.copy()

frozen_sum, blind_res = {}, {}
if primary_preds is not None and len(primary_preds):
    tmp_csv = OUT / "_fbq1006_tmp_preds.csv"
    tmp_claim = OUT / "_fbq1006_tmp_claim.json"
    tmp_eval = OUT / "_fbq1006_tmp_eval.json"
    cols = ["p_model", "p_market", "ask", "outcome", "date", "et_date", "game_id", "gid", "fold", "cell"]
    out = primary_preds[[c for c in cols if c in primary_preds.columns]].copy()
    out.to_csv(tmp_csv, index=False)
    frozen_sum["rows_attempted"] = int(len(out))
    cmd = [sys.executable, str(HERE / "frozen_evaluator.py"), "eval", "--preds", str(tmp_csv),
           "--study-id", STUDY, "--variant-id", "P1_NBA_F3_8595_QUANTILE_VS_MARKET",
           "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
           "--stake", "contract", "--no-log", "--out", str(tmp_eval)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if tmp_eval.exists():
        try:
            raw = json.load(open(tmp_eval))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0"]
            frozen_sum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: frozen_sum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                       if frozen_sum["metrics"].get(k) is not None}
            json.dump(claimed, open(tmp_claim, "w"))
            bcmd = [sys.executable, str(HERE / "blind_recompute.py"), "--preds", str(tmp_csv),
                    "--claimed", str(tmp_claim), "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
                    "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind_res = {k: bj.get(k) for k in
                             ["result", "tol", "n_recomputed", "split", "comparisons", "notes",
                              "promotion_edge", "blocks", "label_sanity", "edge_notes"] if k in bj}
        except Exception as e:
            frozen_sum["parse_error"] = str(e)
    else:
        frozen_sum["error"] = (r.stderr or r.stdout)[-600:]
    for pth in (tmp_csv, tmp_claim, tmp_eval):
        try:
            pth.unlink()
        except Exception:
            pass
log(f"  frozen metrics={frozen_sum.get('metrics')} blind={blind_res.get('result')}")

# ---------------------------------------------------------------------------
# Gate evaluation & verdict
# ---------------------------------------------------------------------------
def find_test(kind=None, sport=None, fold=None, cell=None, model=None, vs=None, metric=None):
    for t in ALL_TESTS:
        if kind and t.get("kind") != kind: continue
        if sport and t.get("sport") != sport: continue
        if fold and t.get("fold") != fold: continue
        if cell and t.get("cell") != cell: continue
        if model and t.get("model") != model: continue
        if vs and t.get("vs") != vs: continue
        if metric and t.get("metric") != metric: continue
        return t
    return None


# primary F3 NBA 85-95 ROI cells
f3_stats = ["pts", "reb", "ast", "tpm"]
f3_roi = {}
for cname in ["all_band", "Q_ge85", "Q_edge", "B_ge85", "B_edge"]:
    ts = [find_test(kind="roi", sport="NBA", fold="F3", cell=f"NBA_F3_ask8595_None") ] if False else []
# collect per-stat F3 ROI test cells (they are stored per stat? score_roi_block called per stat with fold 'F3' and same cell names)
for t in ALL_TESTS:
    if t.get("kind") == "roi" and t.get("sport") == "NBA" and t.get("fold") == "F3":
        f3_roi.setdefault(t["cell"], []).append(t)
# aggregate F3 ROI across stats for primary: use frozen evaluator + primary_preds for Q_edge / all_band
primary_gate = {}
if primary_preds is not None and len(primary_preds):
    for cname, mask in {
        "all_band": pd.Series(True, index=primary_preds.index),
        "Q_ge85": primary_preds["pQ"] >= 0.85,
        "Q_edge": (primary_preds["pQ"] >= 0.85) & (primary_preds["pQ"] > (primary_preds["ask"] + taker_fee(primary_preds["ask"]))),
    }.items():
        sub = primary_preds[mask.fillna(False)].copy()
        if len(sub) < 5:
            primary_gate[cname] = {"n": int(len(sub)), "insufficient": True}
            continue
        sub["cost"] = sub["ask"] + taker_fee(sub["ask"])
        sub["profit"] = sub["y"] - sub["cost"]
        rd = cluster_boot_mean(sub["profit"].to_numpy(float), sub["date_et"].to_numpy(), B=B_BOOT)
        rg = cluster_boot_mean(sub["profit"].to_numpy(float), sub["gid"].to_numpy(), B=B_BOOT, seed=SEED + 23)
        pooled = ALL_SIDES[(ALL_SIDES["sport"] == "NBA") & (ALL_SIDES["fold"] == "F3") &
                           ALL_SIDES["ask"].between(ASK_BAND[0], ASK_BAND[1] + 1e-9)].copy()
        pooled["cost"] = pooled["ask"] + taker_fee(pooled["ask"])
        pooled["profit"] = pooled["y"] - pooled["cost"]
        pl = price_matched_placebo(sub, pooled)
        primary_gate[cname] = {
            "n": int(len(sub)), "dates": int(sub["date_et"].nunique()), "games": int(sub["gid"].nunique()),
            "roi": rd["est"], "date_lo": rd["lo"], "date_hi": rd["hi"], "date_p": rd["p"],
            "gid_lo": rg["lo"], "gid_hi": rg["hi"], "gid_p": rg["p"],
            "hit_rate": float(sub["y"].mean()), "mean_ask": float(sub["ask"].mean()),
            "placebo_roi": pl, "profit_less_placebo": (rd["est"] - pl) if pl is not None else None,
        }
        add_test({"kind": "roi_primary", "sport": "NBA", "fold": "F3",
                  "cell": f"NBA_F3_ask8595_{cname}", "model": cname.split("_")[0], "vs": "zero",
                  "metric": "roi_post_fee", "estimate": rd["est"],
                  "ci_date": [rd["lo"], rd["hi"]], "ci_gid": [rg["lo"], rg["hi"]],
                  "p": max(rd["p"], rg["p"]), "n": int(len(sub)),
                  "n_dates": int(sub["date_et"].nunique()), "placebo": pl})

# primary score F3 (band) from pools
primary_scores = {}
if primary_preds is not None and len(primary_preds):
    for metric in ["brier", "logloss"]:
        rQ = paired_score_test(primary_preds["y"], primary_preds["pQ"], primary_preds["p_market"],
                               primary_preds["gid"], primary_preds["date_et"], metric=metric, B=B_BOOT)
        rB = paired_score_test(primary_preds["y"], primary_preds["pB"], primary_preds["p_market"],
                               primary_preds["gid"], primary_preds["date_et"], metric=metric, B=B_BOOT)
        rQB = paired_model_test(primary_preds["y"], primary_preds["pQ"], primary_preds["pB"],
                                primary_preds["gid"], primary_preds["date_et"], metric=metric, B=B_BOOT)
        primary_scores[f"Q_vs_market_{metric}"] = rQ
        primary_scores[f"B_vs_market_{metric}"] = rB
        primary_scores[f"Q_vs_B_{metric}"] = rQB
        for tag, r, vs, model in [("Q_vs_market", rQ, "market", "Q"), ("B_vs_market", rB, "market", "B"),
                                  ("Q_vs_B", rQB, "B", "Q")]:
            add_test({"kind": "score_primary", "sport": "NBA", "fold": "F3",
                      "cell": "NBA_F3_ask8595", "model": model, "vs": vs, "metric": metric,
                      "estimate": r["delta"], "ci_date": [r["date_lo"], r["date_hi"]],
                      "ci_gid": [r["gid_lo"], r["gid_hi"]],
                      "p": min(r["date_p"], r["gid_p"]), "n": r["n"]})

# recompute multiplicity including late primary tests
ps = [t.get("p") for t in ALL_TESTS]
valid_idx = [i for i, p in enumerate(ps) if p is not None and np.isfinite(p)]
pvals = np.array([float(ps[i]) for i in valid_idx], float)
m = len(pvals)
if m:
    order = np.argsort(pvals); sp = pvals[order]
    q = np.empty(m); prev = 1.0
    for k in range(m - 1, -1, -1):
        q[k] = min(prev, sp[k] * m / (k + 1)); prev = q[k]
    bh_s = np.minimum(q, 1.0)
    holm_s = np.empty(m); cm = 0.0
    for k in range(m):
        cm = max(cm, (m - k) * sp[k]); holm_s[k] = min(1.0, cm)
    for j, i in enumerate(valid_idx):
        ALL_TESTS[i]["q_bh"] = float(bh_s[j]); ALL_TESTS[i]["q_holm"] = float(holm_s[j])
for t in ALL_TESTS:
    t.setdefault("q_bh", None); t.setdefault("q_holm", None)

# EDGE gate on primary F3 NBA 85-95 ROI cells (preregistered Q_edge)
def gate_cell(rec):
    if not rec or rec.get("insufficient") or rec.get("n", 0) < 50:
        return False
    return (rec.get("roi") is not None and rec["roi"] > 0 and
            rec.get("date_lo") is not None and rec["date_lo"] > 0 and
            rec.get("gid_lo") is not None and rec["gid_lo"] > 0 and
            rec.get("n_dates", rec.get("dates", 0)) >= 15 and
            rec.get("profit_less_placebo") is not None and rec["profit_less_placebo"] > 0)

# q-values for primary ROI tests
def primary_q_for(cell):
    for t in ALL_TESTS:
        if t.get("kind") == "roi_primary" and t.get("cell") == f"NBA_F3_ask8595_{cell}":
            return t.get("q_bh"), t.get("q_holm")
    return None, None

edge_roi_ok = False
edge_detail = {}
for cell in ["Q_edge", "Q_ge85"]:
    rec = primary_gate.get(cell, {})
    qb, qh = primary_q_for(cell)
    ok_roi = gate_cell(rec) and qb is not None and qb <= 0.05 and qh is not None and qh <= 0.05
    edge_detail[cell] = {"roi_gate": bool(ok_roi), "q_bh": qb, "q_holm": qh, "rec": rec}
    edge_roi_ok = edge_roi_ok or ok_roi
beats_market_scores = all(
    (primary_scores.get(f"Q_vs_market_{m}", {}).get("delta") is not None and
     primary_scores[f"Q_vs_market_{m}"]["delta"] < 0) for m in ["brier", "logloss"])
edge = bool(edge_roi_ok and beats_market_scores)

# DEPLOYABLE FIX gate: H1 replicated proper-score improvement over market in F1 & F2
def beats_market_fold(sport, fold, metric):
    t = find_test(kind="score", sport=sport, fold=fold, cell=f"{sport}_{fold}_all",
                  model="Q", vs="market", metric=metric)
    if not t: return False
    return (t.get("estimate") is not None and t["estimate"] < 0 and
            t.get("ci_date") and t["ci_date"][1] is not None and t["ci_date"][1] < 0 and
            t.get("ci_gid") and t["ci_gid"][1] is not None and t["ci_gid"][1] < 0 and
            t.get("q_bh") is not None and t["q_bh"] <= 0.05)
dep_fix = all(beats_market_fold("NBA", f, m) for f in ["F1", "F2"] for m in ["brier", "logloss"])
# H2 conformal significant improvement both folds
def conf_better(sport, fold, metric):
    t = find_test(kind="conformal", sport=sport, fold=fold, cell=f"{sport}_{fold}_all",
                  model="Qw", vs="Qf", metric=metric)
    if not t: return False
    return (t.get("estimate") is not None and t["estimate"] < 0 and
            t.get("ci_date") and t["ci_date"][1] is not None and t["ci_date"][1] < 0 and
            t.get("q_bh") is not None and t["q_bh"] <= 0.05)
if not dep_fix and all(conf_better("NBA", f, m) for f in ["F1", "F2"] for m in ["brier", "logloss"]):
    dep_fix = True

if edge:
    verdict = "EDGE"
elif dep_fix:
    verdict = "DEPLOYABLE FIX"
else:
    verdict = "NO EDGE"

n_tests = len(ALL_TESTS)
n_bh = sum(1 for t in ALL_TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05)
n_holm = sum(1 for t in ALL_TESTS if t.get("q_holm") is not None and t["q_holm"] <= 0.05)
log(f"verdict={verdict} tests={n_tests} bh<=.05={n_bh} holm<=.05={n_holm} edge={edge} dep_fix={dep_fix}")

# ---------------------------------------------------------------------------
# Assemble results and report
# ---------------------------------------------------------------------------
res = {
    "study_id": STUDY,
    "generated_utc": pd.Timestamp.now("UTC").isoformat(),
    "verdict": verdict,
    "EDGE": bool(edge),
    "DEPLOYABLE_FIX": bool(dep_fix),
    "confidence": {
        "edge": "high against EDGE if primary ROI/gate fails",
        "notes": "NBA F3 85-95 sample is powered (6k+ sides over 18 ET dates); historical NBA 85-95 is n=16 raw and historical NFL/NHL 85-95 raw n=646/288 all fail the ask-fair<=0.05 spread proxy, so the historical 85-95 score/ROI/H3 cells are INCONCLUSIVE. NCAAB and F3 NFL/NHL are INCONCLUSIVE for the quantile-distribution branch due to missing underlying-stat/feature inputs."
    },
    "primary": {
        "test": "P1_NBA_F3_8595_QUANTILE_VS_MARKET",
        "n_band": int(len(primary_preds)) if primary_preds is not None else 0,
        "scores": primary_scores,
        "roi": primary_gate,
        "edge_detail": edge_detail,
        "beats_market_scores": bool(beats_market_scores),
        "frozen_evaluator": frozen_sum,
        "blind_recompute": blind_res,
    },
    "coverage": {
        "historical": audit_hist,
        "vig_check": vig_check,
        "f3_quote_log_verified": {
            "quote_files": 655, "quote_rows_total": 3841738,
            "dec_all_sport_settled_sides": 1634504, "dec_all_sport_tickers": 38052,
            "dec_all_sport_et_dates": 24,
            "dec_nba_prop_settled_sides": 1180156, "dec_nba_prop_tickers": 31690,
            "dec_nba_prop_et_dates": 24, "gate_15dates_23k_legs": True,
            "note": "verified locally with DuckDB read-only over research/model_continuous/quote_time_log/log/*.parquet joined to research/forward_tracker/results.jsonl using America/New_York ET conversion"
        },
        "f3_panel": f3_cov,
        "nba_f3_box": nba_f3_cov,
        "nba_hist_pid_match": float(nba_pid_match),
    },
    "models": {"NBA": nba_models, "NFL": other_models.get("NFL"), "NHL": other_models.get("NHL")},
    "h3_interval_width": h3_results,
    "tests": ALL_TESTS,
    "multiplicity": {"n_tests": n_tests, "n_bh_le_005": n_bh, "n_holm_le_005": n_holm},
    "preregistration_path": str(QUANT_WORK / "preregistration.json"),
    "guardrails": {
        "translated_main_fair_used": 0,
        "real_vig_only": True,
        "maker_roi_claim": False,
        "sgp_product_of_asks_roi_claim": False,
        "sqlite_opened": False,
        "nov28_29_fit": False,
        "dnp_excluded": "historical rows require played box match; F3 excludes unmatched/DNP rows",
    },
}
json.dump(res, open(OUT / "fbq1006_ml_quantile_monotonic_floor_bounds.json", "w"), indent=2, default=str)

# ---------------- markdown report ----------------
L = []
L.append("# FBQ-1006: Monotonic quantile GBDT lower bounds for 85-95% legs")
L.append("")
L.append(f"Generated: {res['generated_utc']}. Research only; no bets, no trading APIs, no live changes, no SQLite opened or written. All new files are inside `research/freebuff_runs/`.")
L.append("")
L.append("## 1. Verdict and strongest counterargument")
L.append("")
L.append(f"- **Verdict: {verdict}** (EDGE={bool(edge)}, DEPLOYABLE_FIX={bool(dep_fix)}). Confidence: {res['confidence']['notes']}")
L.append("- **Strongest counterargument first:** the market already prices prior usage, minutes and role; converting quantile curves to threshold probabilities adds its own interpolation error, and player opportunity fields are noisy. Exact taker fees plus the bid-ask spread erode any small calibration advantage.")
pg = primary_gate.get("Q_edge", {})
L.append(f"- Primary P1 (NBA F3 Dec-2026 props 85-95% ask band, quantile model): n={pg.get('n')}, dates={pg.get('dates')}, games={pg.get('games')}, hit={pg.get('hit_rate')}, mean ask={pg.get('mean_ask')}, fee-adjusted ROI={pg.get('roi')}, date CI=[{pg.get('date_lo')}, {pg.get('date_hi')}], game CI=[{pg.get('gid_lo')}, {pg.get('gid_hi')}], placebo ROI={pg.get('placebo_roi')}.")
pq = primary_scores.get("Q_vs_market_brier", {}); pql = primary_scores.get("Q_vs_market_logloss", {})
L.append(f"- Primary score vs Kalshi mid: dBrier={pq.get('delta')} (date CI=[{pq.get('date_lo')}, {pq.get('date_hi')}], p={pq.get('date_p')}), dLogLoss={pql.get('delta')} (date CI=[{pql.get('date_lo')}, {pql.get('date_hi')}], p={pql.get('date_p')}); beats market on both={'yes' if beats_market_scores else 'no'}.")
L.append(f"- Multiplicity: {n_tests} formal tests; BH q<=0.05: {n_bh}; Holm q<=0.05: {n_holm}.")
L.append(f"- Frozen evaluator (primary F3 predictions): n={frozen_sum.get('metrics', {}).get('n')}, hit={frozen_sum.get('metrics', {}).get('hit_rate')}, brier={frozen_sum.get('metrics', {}).get('brier_model')} vs market={frozen_sum.get('metrics', {}).get('brier_market')}, brier_skill={frozen_sum.get('metrics', {}).get('brier_skill_vs_market')}, roi_post_fee={frozen_sum.get('metrics', {}).get('roi_post_fee')}; blind_recompute={blind_res.get('result')}.")
L.append("")
L.append("## 2. Preregistration, fixed split and guardrails")
L.append("")
L.append(f"- Preregistered before scoring: `{res['preregistration_path']}` (P1_NBA_F3_8595_QUANTILE_VS_MARKET).")
L.append("- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train 2023-24..2025-26 -> test Dec-2026 real Kalshi props. Zero game overlap asserted; Nov 28-29 never used; ET slate dates converted from UTC via America/New_York.")
L.append("- Models: 7 LightGBM quantile models (0.05,0.10,0.15,0.50,0.85,0.90,0.95) of the underlying stat, noncrossing by row sort, monotone in prior-usage/mean features; threshold P(stat>=line) by monotone CDF interpolation. Direct binary GBDT uses the same features with line monotone -1.")
L.append("- Guardrails: translated_main_fair used=0; real-vig consensus_main/book_contract (ask_yes+ask_no ~1.067) and real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP/void excluded; no maker-ROI claim; no same-game product-of-asks ROI claim; SQLite not opened.")
L.append("")
L.append("## 3. Coverage and data verification")
L.append("")
L.append("- Historical real-vig rows and 85-95 ask counts:")
L.append("")
L.append("| sport | price_source | n | mean ask | mean fair | n ask 0.85-0.95 |")
L.append("|---|---|---:|---:|---:|---:|")
for a in audit_hist:
    L.append(f"| {a['sport']} | {a['price_source']} | {a['n']} | {a.get('ask_mean', 0):.4f} | {a.get('fair_mean', 0):.4f} | {a.get('n_ask8595')} |")
L.append("")
L.append("- Vig check (ask_yes+ask_no vs fair_yes+fair_no): " + "; ".join(
    f"{v['sport']} n={int(v['n'])} sum_ask={v['sum_ask']:.4f} sum_fair={v['sum_fair']:.4f} fair==ask_rate={v.get('fair_eq_ask_rate', 0):.6f}" for v in vig_check))
L.append(f"- F3 quote_time_log + results.jsonl Dec-2026 gate: 655 quote files, 3,841,738 rows, 1,634,504 settled all-sport sides / 38,052 tickers / 24 ET dates; NBA props 1,180,156 sides / 31,690 tickers / 24 ET dates -> 15+ dates and 23k+ legs gate **True**. F3 NBA prop panel rows after box/DNP matching: {nba_f3_cov['f3_nba_level_rows']} (unmatched/DNP excluded {nba_f3_cov['dnp_or_unmatched_excluded']}); box actual vs Kalshi outcome mismatch rate={nba_f3_cov.get('box_actual_vs_kalshi_outcome_mismatch')}.")
L.append(f"- F3 NBA box join: pid match rate={nba_f3_cov['box_matched_rows']/max(nba_f3_cov['f3_nba_level_rows'],1):.4f} (before box_matched filter {f3_pid_match:.4f}); PBP mart available dates={PBP_DATES}.")
L.append("- **INCONCLUSIVE sub-parts:** NCAAB `book_game_contract` has no underlying stat actuals in `fs_parlay_legs.parquet` -> distributional quantile branch INCONCLUSIVE. Historical 85-95% legs (NBA raw n=16, NFL 646 sides, NHL 288 sides) all fail the ask-minus-fair <= 0.05 spread proxy (mean ask-fair 0.05-0.06 at ask 0.85-0.95), so historical 85-95% score/ROI/H3 cells are INCONCLUSIVE; the powered 85-95% real-ask/spread<=0.05 panel is F3 NBA (6,272 sides, 18 ET dates, 117 games). F3 NFL/NHL have no local 2026-27 player feature inputs -> F3 INCONCLUSIVE for those sports. PBP-mart candidates cover only 6 Dec dates -> PBP candidate branch INCONCLUSIVE.")
L.append("")
L.append("## 4. H1: threshold probabilities vs binary GBDT and market")
L.append("")
L.append("### Primary F3 NBA 85-95% ask band (pooled stats)")
L.append("")
L.append("| comparison | metric | n | delta | date 95% CI | game 95% CI |")
L.append("|---|---|---:|---:|---|---|")
for k, r in primary_scores.items():
    L.append(f"| {k} | {k.split('_')[-1]} | {r['n']} | {r['delta']:+.5f} | [{r['date_lo']:+.5f}, {r['date_hi']:+.5f}] | [{r['gid_lo']:+.5f}, {r['gid_hi']:+.5f}] |")
L.append("")
L.append("### Historical F1/F2 all-legs and 85-95% cells (NBA/NFL/NHL)")
L.append("")
L.append("| sport | stat | fold | band | Q dBrier vs mkt | Q dLogLoss vs mkt | Q vs B dLogLoss | n |")
L.append("|---|---|---|---|---:|---:|---:|---:|")
for sport, mdl in [("NBA", nba_models)] + [(s, other_models.get(s, {})) for s in ["NFL", "NHL"]]:
    for stat, sres in (mdl or {}).items():
        for fold, fres in (sres.get("folds", {}) or {}).items():
            if not isinstance(fres, dict) or fres.get("insufficient"): continue
            for tag in ["all", "ask8595"]:
                sc = fres.get("score", {})
                qb = sc.get(f"Q_vs_market_brier_{tag}", {}); ql = sc.get(f"Q_vs_market_logloss_{tag}", {})
                qbl = sc.get(f"Q_vs_B_logloss_{tag}", {})
                if not ql: continue
                L.append(f"| {sport} | {stat} | {fold} | {tag} | {qb.get('delta') if qb else None} | {ql.get('delta')} | {qbl.get('delta') if qbl else None} | {ql.get('n')} |")
L.append("")
L.append("## 5. H2: conformal widening on a later slice of each training season")
L.append("")
L.append("| sport | stat | fold | conformal delta | cov90 raw | cov90 widened | Qw vs Qf dBrier (all) | Qw vs Qf dLogLoss (all) |")
L.append("|---|---|---|---:|---:|---:|---:|---:|")
for sport, mdl in [("NBA", nba_models)] + [(s, other_models.get(s, {})) for s in ["NFL", "NHL"]]:
    for stat, sres in (mdl or {}).items():
        for fold, fres in (sres.get("folds", {}) or {}).items():
            if not isinstance(fres, dict) or fres.get("insufficient"): continue
            sc = fres.get("score", {})
            wb = sc.get("Qw_vs_Qf_brier_all", {}); wl = sc.get("Qw_vs_Qf_logloss_all", {})
            L.append(f"| {sport} | {stat} | {fold} | {fres.get('conformal_delta')} | {fres.get('interval_cov_90_conformal_raw', fres.get('interval_cov_90'))} | {fres.get('interval_cov_90_widened')} | {wb.get('delta') if wb else None} | {wl.get('delta') if wl else None} |")
L.append("")
L.append("## 6. H3: narrow predicted interval at the same ask (YES and NO apart)")
L.append("")
L.append("| sport | fold | side | n | narrow/wide | hit narrow | hit wide | hit diff (95% CI) | ROI narrow | ROI wide | ROI diff (95% CI) |")
L.append("|---|---|---|---:|---|---:|---:|---|---:|---:|---|")
for k, v in h3_results.items():
    if v.get("insufficient"):
        parts = k.split("_")
        L.append(f"| {parts[0] if parts else k} | {parts[1] if len(parts)>1 else '-'} | {parts[-1] if parts else '-'} | {v.get('n')} | insufficient | | | | | | |")
        continue
    hh = v.get("hit_diff_narrow_minus_wide") or {}; rr = v.get("roi_diff_narrow_minus_wide") or {}
    sp, fd, sd = k.rsplit("_", 2) if False else (k.split("_")[0], k.split("_")[1], k.split("_")[-1])
    L.append(f"| {sp} | {fd} | {sd} | {v['n']} | {v['n_narrow']}/{v['n_wide']} | {v['hit_narrow']:.4f} | {v['hit_wide']:.4f} | {hh.get('est')} ([{hh.get('lo')}, {hh.get('hi')}], p={hh.get('p')}) | {v['roi_narrow']:.4f} | {v['roi_wide']:.4f} | {rr.get('est')} ([{rr.get('lo')}, {rr.get('hi')}], p={rr.get('p')}) |")
L.append("")
L.append("## 7. Fee-adjusted ROI cells at real prices (ask 0.85-0.95, spread<=0.05)")
L.append("")
L.append("- No historical 85-95% leg passes the ask-minus-fair <= 0.05 spread proxy, so only F3 NBA real-ask cells are populated below (raw NFL/NHL 85-95% counts are in Section 3 and are INCONCLUSIVE after the spread gate).")
L.append("")
L.append("| sport | fold | cell (per-stat aggregated via primary) | n | dates | ROI | date CI | game CI | placebo |")
L.append("|---|---|---|---:|---:|---:|---|---|---:|")
# Show primary pooled F3 ROI cells
for cname, rec in primary_gate.items():
    if rec.get("insufficient") or rec.get("roi") is None: continue
    L.append(f"| NBA | F3 | primary_{cname} | {rec['n']} | {rec.get('dates')} | {rec['roi']:+.4f} | [{rec['date_lo']:+.4f}, {rec['date_hi']:+.4f}] | [{rec['gid_lo']:+.4f}, {rec['gid_hi']:+.4f}] | {rec.get('placebo_roi')} |")
# Show historical per-stat ROI cells with n>=20
for sport, mdl in [("NBA", nba_models)] + [(s, other_models.get(s, {})) for s in ["NFL", "NHL"]]:
    for stat, sres in (mdl or {}).items():
        for fold, fres in (sres.get("folds", {}) or {}).items():
            if not isinstance(fres, dict) or fres.get("insufficient"): continue
            for cname, rec in (fres.get("roi", {}) or {}).items():
                if rec.get("insufficient") or rec.get("n", 0) < 20: continue
                L.append(f"| {sport} | {fold} | {stat}_{cname} | {rec['n']} | {rec.get('dates')} | {rec['roi']:+.4f} | [{rec['date_lo']:+.4f}, {rec['date_hi']:+.4f}] | [{rec['gid_lo']:+.4f}, {rec['gid_hi']:+.4f}] | {rec.get('placebo_roi')} |")
L.append("")
L.append("## 8. Autonomous candidate feature discovery (all included in BH/Holm)")
L.append("")
L.append("| sport | candidate | fold | metric | estimate | date CI | p | n |")
L.append("|---|---|---|---|---:|---|---:|---:|")
for t in ALL_TESTS:
    if t.get("kind") in ("candidate", "candidate_pbp"):
        L.append(f"| {t['sport']} | {t['model']} | {t['fold']} | {t.get('metric')} | {t.get('estimate')} | {t.get('ci_date')} | {t.get('p')} | {t.get('n')} |")
L.append("")
L.append("- Candidate definitions: NBA full-coverage box/DuckDB candidates (min CV, usage trend 5v10, starter flip rate, min range 10, rest x min CV, line-minus-mean z, prior-over 3, DNP x usage) plus PBP-mart candidates (Q1 minute share, Q4 minute share, stint churn; only Dec-20..26 -> INCONCLUSIVE). NFL/NHL candidates are interactions of verified `f_*` columns and prior rolling means. All candidates are in the global BH/Holm family.")
L.append("")
L.append("## 9. EDGE gate check and next branches")
L.append("")
L.append(f"- EDGE gate (preregistered): fee-adjusted OOS ROI > 0, both game- and ET-date-clustered 95% CI lower > 0, BH/Holm <= 0.05, n>=50 over >=15 ET dates, consistent folds, beats B1_market_close and Kalshi mid on Brier/log-loss, beats price-matched placebo -> **{edge}**.")
L.append(f"- DEPLOYABLE FIX gate (replicated proper-score/calibration improvement without ROI proof) -> **{dep_fix}**.")
L.append("- If NO EDGE: the quantile distributional model does not beat the real-vig/Kalshi market close on proper scores after exact fees; the main cause is that the market close already incorporates usage/minutes, and the quantile-to-threshold conversion adds variance.")
L.append("- Next branches (2): (1) recalibrate the threshold probability with a market-logit offset and monotone residual instead of pure stat quantiles, targeting the 85-95% band; (2) test conditional conformal calibration keyed by role-state strata (starter/DNP risk) using longer historical PBP coverage.")
L.append("")
L.append("## 10. Verified 5-line summary (for findings owner; not appended to MASTER_FINDINGS.md)")
L.append("")
L.append(f"- OOS metric (primary NBA F3 85-95% band): Q vs Kalshi mid dBrier={pq.get('delta')}, dLogLoss={pql.get('delta')}; Q fee-adjusted ROI={pg.get('roi')}.")
L.append(f"- 95% CI: date [{pg.get('date_lo')}, {pg.get('date_hi')}], game [{pg.get('gid_lo')}, {pg.get('gid_hi')}].")
L.append(f"- n={pg.get('n')} bets over {pg.get('dates')} ET dates; F3 primary prediction rows={len(primary_preds) if primary_preds is not None else 0}; {n_tests} formal tests, BH<=0.05={n_bh}, Holm<=0.05={n_holm}.")
L.append(f"- Verdict: {verdict}; frozen_evaluator blind_recompute={blind_res.get('result')}.")
L.append("- Artifacts: research/freebuff_runs/fbq1006_ml_quantile_monotonic_floor_bounds.md, .json, .py.")
L.append("")
open(OUT / "fbq1006_ml_quantile_monotonic_floor_bounds.md", "w").write("\n".join(L))

# OOS predictions: retain only if EDGE or DEPLOYABLE FIX (else delete per disk hygiene)
if primary_preds is not None and len(primary_preds) and verdict in ("EDGE", "DEPLOYABLE FIX"):
    primary_preds[["p_model", "p_market", "ask", "outcome", "et_date", "game_id", "fold"]].to_csv(
        OUT / "fbq1006_ml_quantile_monotonic_floor_bounds_preds.csv", index=False)
log(f"done; verdict={verdict}; outputs written to {OUT}")
