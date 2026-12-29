#!/usr/bin/env python3
"""FBQ-382: Market-Anchored Residual Coach-Rotation Blowout-Mixture Model
(logit(B1) + delta_MIX) Across 4 ML Families with Asymmetric Tail-Miss &
Fee-Adjusted EV Loss Pillar.

Research only. Read-only sources:
  research/freebuff_runs/fs_parlay_legs.parquet
  research/freebuff_runs/fs_nba_base.parquet
  data/nba_factors/player_features.pkl, team_games.pkl
  data/raw/nba_box/*.json (2026-27 box scores)
  data/real_kalshi_combos.jsonl (read-only; Dec-2026 real Kalshi ask/bid legs)
No SQLite is opened. No bets, no live APIs, no secrets, no live processes,
no git push. All writes stay inside /workspace/master-betting/research/freebuff_runs/.
No raw prediction dumps are retained.
"""
from __future__ import annotations

import gc
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

import torch
import torch.nn as nn
import torch.nn.functional as F

import lightgbm as lgb
from catboost import CatBoostClassifier, Pool

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import fbq363_trackA_coach_stint_blowout_mixture as f363

REPO = HERE.parent.parent
PF_PKL = REPO / "data/nba_factors/player_features.pkl"
TG_PKL = REPO / "data/nba_factors/team_games.pkl"
BOX_DIR = REPO / "data/raw/nba_box"
COMBO_JSONL = REPO / "data/real_kalshi_combos.jsonl"

STUDY = "FBQ-382"
STEM = "fbq382_market_anchored_residual_coach_blowout_mixture_4ml_families"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq382_work"

SMOKE = os.environ.get("FBQ382_SMOKE", "0") == "1"
if SMOKE:
    OUT_JSON = HERE / f"{STEM}_smoke.json"
    OUT_MD = HERE / f"{STEM}_smoke.md"
    WORK = HERE / "fbq382_work_smoke"
SEED = 3822026
B = 100 if SMOKE else 1000
TAKER_RATE = 0.07
MAKER_RATE = 0.0175
SPREAD_MAX = 0.05
BAD_MMDD = ("11-28", "11-29")
STATS = ("pts", "reb", "ast", "tpm")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
FAMILIES = ["logistic_l2", "lgbm_monotone", "catboost_oblivious", "mlp_residual"]
LOSSES = ["bce", "asym_ev"]
CALIBRATORS = ["raw", "beta", "venn"]
SLICES = ["ALL", "HIGH_SPREAD_STARTERS", "ALT_RUNGS"]
FEES = ["taker", "maker"]

CAP_FIT = 12000 if SMOKE else 60000
CAP_VAL = 3000 if SMOKE else 12000
CAP_CAL = 4000 if SMOKE else 20000

LGB_ROUNDS = 40 if SMOKE else 200
CAT_ITERS = 40 if SMOKE else 160
NN_EPOCHS = 4 if SMOKE else 12
NN_WIDTH = 64
NN_PATIENCE = 2
LGBM_L2 = 10.0
TAIL_P0 = 0.80
TAIL_WIDTH = 0.10
EV_COEF = 0.5
T0 = time.time()

FEATURES = [
    "delta_mix_side", "delta_mix_raw", "p_blowout_prior", "p_ot_prior",
    "coach_pull_margin_z", "starter_flag", "prior_starter_rate",
    "alt_rung_z", "tail_z_side", "abs_spread", "alt_dist", "side_yes",
    "starter_x_delta_mix", "blow_x_delta_mix",
]
MONO_FEATS = ["delta_mix_side", "starter_x_delta_mix", "tail_z_side"]


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


def safe(x):
    if x is None:
        return None
    try:
        v = float(x)
    except Exception:
        return None
    return v if math.isfinite(v) else None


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
        return safe(o)
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return expit(np.clip(np.asarray(z, float), -35.0, 35.0))


def fee_taker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(np.round(TAKER_RATE * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def fee_maker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(np.round(MAKER_RATE * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def bh_holm(pvals):
    p = np.asarray([np.nan if v is None else v for v in pvals], float)
    n = len(p)
    out_q = np.full(n, np.nan)
    out_h = np.full(n, np.nan)
    ok = np.where(np.isfinite(p))[0]
    m = len(ok)
    if m == 0:
        return out_q, out_h
    pv = np.clip(p[ok], 0.0, 1.0)
    order = np.argsort(pv, kind="mergesort")
    ranked = pv[order]
    q_sorted = ranked * m / (np.arange(m) + 1.0)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q_sorted = np.clip(q_sorted, 0.0, 1.0)
    q = np.empty(m)
    q[order] = q_sorted
    out_q[ok] = q
    hs = ranked * (m - np.arange(m))
    hs = np.maximum.accumulate(hs)
    hs = np.clip(hs, 0.0, 1.0)
    h = np.empty(m)
    h[order] = hs
    out_h[ok] = h
    return out_q, out_h


def ece_10bin(p, y, bins=10):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, bins - 1)
    tot = 0.0
    for b in range(bins):
        m = idx == b
        nb = int(m.sum())
        if nb == 0:
            continue
        tot += nb / len(p) * abs(float(y[m].mean()) - float(p[m].mean()))
    return float(tot)


def cap_indices(idx, cap):
    idx = np.asarray(idx)
    if len(idx) <= cap:
        return idx
    pos = np.linspace(0, len(idx) - 1, cap).astype(int)
    return idx[np.unique(pos)]


def stable_seed(label, off=0):
    return SEED + 50000 + off + (sum(ord(c) for c in str(label)) % 10000)


# ---------------------------------------------------------------------------
# Cluster bootstrap helpers
# ---------------------------------------------------------------------------
class ClusterBoot:
    def __init__(self, keys, seed):
        codes, uniq = pd.factorize(pd.Series(np.asarray(keys)).astype(str).to_numpy(), sort=False)
        self.codes = np.asarray(codes, dtype=np.int64)
        self.C = int(len(uniq))
        rng = np.random.default_rng(seed)
        self.W = rng.multinomial(self.C, np.full(self.C, 1.0 / self.C),
                                 size=B).astype(np.float64)

    def mean_diff(self, vals):
        vals = np.asarray(vals, float)
        if len(vals) == 0 or self.C == 0:
            return {"estimate": None, "ci95": [None, None], "p_ge0": None,
                    "p_le0": None, "n_clusters": 0}
        sums = np.bincount(self.codes, weights=vals, minlength=self.C)
        cnts = np.bincount(self.codes, minlength=self.C).astype(float)
        den = self.W @ cnts
        draws = (self.W @ sums) / np.maximum(den, 1e-12)
        lo, hi = np.percentile(draws, [2.5, 97.5])
        return {
            "estimate": float(vals.mean()),
            "ci95": [float(lo), float(hi)],
            "p_ge0": float((np.sum(draws >= 0.0) + 1) / (B + 1)),
            "p_le0": float((np.sum(draws <= 0.0) + 1) / (B + 1)),
            "n_clusters": int(self.C),
        }

    def roi(self, profit, capital, trade):
        profit = np.asarray(profit, float)
        capital = np.asarray(capital, float)
        trade = np.asarray(trade, bool)
        n = int(trade.sum())
        if n == 0 or capital[trade].sum() <= 0:
            return {"n_traded": n, "roi": None, "ci95": [None, None],
                    "p_le0": None, "n_clusters": int(self.C)}
        p = profit * trade
        c = capital * trade
        sums = np.bincount(self.codes, weights=p, minlength=self.C)
        caps = np.bincount(self.codes, weights=c, minlength=self.C)
        den = self.W @ caps
        with np.errstate(divide="ignore", invalid="ignore"):
            draws = np.where(den > 0, (self.W @ sums) / np.where(den > 0, den, 1.0), np.nan)
        draws = draws[np.isfinite(draws)]
        roi = float((p.sum()) / (c.sum()))
        if len(draws) == 0:
            return {"n_traded": n, "roi": roi, "ci95": [None, None],
                    "p_le0": None, "n_clusters": int(self.C)}
        lo, hi = np.percentile(draws, [2.5, 97.5])
        return {
            "n_traded": n, "roi": roi,
            "ci95": [float(lo), float(hi)],
            "p_le0": float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1)),
            "n_clusters": int(self.C),
        }


# ---------------------------------------------------------------------------
# Structural input preparation (FBQ-363 machinery, read-only derived inputs)
# ---------------------------------------------------------------------------
def add_stat_priors(pf):
    d = pf.copy()
    for s in STATS:
        d[f"prior_stat_mean_{s}"] = f363._roll_shift(d, "pid", s, 30, 5, "mean")
        d[f"prior_stat_sd_{s}"] = f363._roll_shift(d, "pid", s, 30, 5, "std")
    return d


def prepare_historical():
    log("loading FBQ-363 structural inputs")
    base, pf, tg = f363.load_structural_inputs()
    pf = add_stat_priors(pf)
    base = base.copy()
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base["name_norm"] = base["player"].map(f363.norm_name)
    base_key = base.drop_duplicates(["gid", "name_norm", "stat"]).copy()
    base_map = base_key[["gid", "name_norm", "stat", "pid", "team", "spread_proxy_home"]].rename(
        columns={"stat": "market"})
    base_map["pid"] = base_map["pid"].astype(str)

    prior_cols = [
        "gid", "pid", "prior_n", "prior_min_mean", "prior_min_sd", "prior_starter_rate",
        "prior_min_normal_mean", "prior_normal_count", "prior_sum_min",
    ] + [f"prior_sum_{s}" for s in STATS] + [f"prior_rate_{s}" for s in STATS] \
      + [f"prior_stat_mean_{s}" for s in STATS] + [f"prior_stat_sd_{s}" for s in STATS]
    pcol = pf[prior_cols].drop_duplicates(["gid", "pid"]).copy()
    pcol["gid"] = pcol["gid"].astype(str)
    pcol["pid"] = pcol["pid"].astype(str)

    tg = tg.copy()
    tg["gid"] = tg["gid"].astype(str)
    tcol = tg[["gid", "team", "prior_ot_rate", "prior_blow_rate", "prior_starter_min",
               "prior_rating", "team_prior_n"]].drop_duplicates(["gid", "team"]).copy()

    log("loading fs_parlay_legs NBA")
    raw = pd.read_parquet(
        HERE / "fs_parlay_legs.parquet",
        columns=["leg_id", "sport", "season", "date", "gid", "entity", "player_key",
                 "market", "side", "line", "alt_dist", "ask", "fair", "hit",
                 "f_mean", "f_sd", "f_z", "price_source"],
    )
    raw = raw[raw["sport"] == "NBA"].copy()
    raw["date"] = raw["date"].astype(str).str[:10]
    raw["gid"] = raw["gid"].astype(str)
    raw = raw[raw["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    raw = raw[raw["hit"].isin([0, 1])].copy()
    raw = raw[raw["fair"].between(0.005, 0.995) & raw["ask"].between(0.01, 0.995)].copy()
    raw = raw[~raw["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    raw["market"] = raw["market"].astype(str)
    raw = raw[raw["market"].isin(STATS)].copy()
    raw["name_norm"] = raw["entity"].map(f363.norm_name)
    raw = raw.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)

    d = raw.merge(base_map, on=["gid", "name_norm", "market"], how="left", sort=False)
    match_frac = float(d["pid"].notna().mean())
    log(f"base match frac={match_frac:.4f} rows={len(d)}")
    d = d[d["pid"].notna()].copy()
    d["stat"] = d["market"].astype(str)
    d = d.merge(pcol, on=["gid", "pid"], how="left", sort=False)
    d = d.merge(tcol, on=["gid", "team"], how="left", sort=False)

    # leg-specific prior stat mean/sd
    pmean = np.full(len(d), np.nan, dtype=float)
    psd = np.full(len(d), np.nan, dtype=float)
    for s in STATS:
        m = (d["market"].astype(str).to_numpy() == s)
        if m.any():
            pmean[m] = d.loc[m, f"prior_stat_mean_{s}"].to_numpy(float)
            psd[m] = d.loc[m, f"prior_stat_sd_{s}"].to_numpy(float)
    # fallbacks to fs_parlay_legs strictly-prior f_mean/f_sd
    fmean = pd.to_numeric(d["f_mean"], errors="coerce").to_numpy(float)
    fsd = pd.to_numeric(d["f_sd"], errors="coerce").to_numpy(float)
    pmean = np.where(np.isfinite(pmean), pmean, fmean)
    psd = np.where(np.isfinite(psd) & (psd > 1e-6), psd, fsd)
    d["prior_stat_mean"] = pmean
    d["prior_stat_sd"] = psd
    d["side_yes"] = (d["side"].astype(str).to_numpy() == "YES").astype(int)
    d["y"] = d["hit"].astype(int)
    d["line"] = pd.to_numeric(d["line"], errors="coerce").astype(float)
    d["spread_proxy_home"] = pd.to_numeric(d["spread_proxy_home"], errors="coerce").astype(float)
    d["abs_spread"] = d["spread_proxy_home"].abs()
    d = d[np.isfinite(d["line"]) & np.isfinite(d["spread_proxy_home"])].copy()
    req = ["prior_min_mean", "prior_min_sd", "prior_starter_rate", "prior_sum_min",
           "prior_stat_mean", "prior_stat_sd"]
    ok = np.ones(len(d), dtype=bool)
    for c in req:
        v = pd.to_numeric(d[c], errors="coerce").to_numpy(float)
        ok &= np.isfinite(v)
    d = d[ok].copy()
    match_used = float(match_frac)
    if SMOKE:
        parts = []
        for s, g in d.groupby("season", sort=False):
            parts.append(g.sample(n=min(len(g), 20000), random_state=SEED))
        d = pd.concat(parts, ignore_index=True).copy()
    log(f"historical legs usable={len(d)} seasons={d['season'].value_counts().to_dict()} "
        f"gids={d['gid'].nunique()} dates={d['date'].nunique()}")
    return d, base, pf, tg, match_used


def prepare_f3(base, pf, tg):
    log("building F3 Dec-2026 real Kalshi panel")
    box, box_team, name_to_pid = f363.parse_box_all()
    f3 = f363.build_f3_primary(box, box_team, name_to_pid)
    log(f"F3 liquid settleable legs={len(f3)}")
    prior_table, pid2name, name2pid = f363.build_f3_prior_table(pf, box, box_team, tg, base)
    prior_table = add_stat_priors(prior_table)
    team_prior_table = f363.build_f3_team_prior(tg, box_team)

    f3 = f3.copy()
    f3["gid"] = f3["gid"].astype(str)
    f3["pid"] = f3["pid"].astype(str)
    f3["date"] = f3["date"].astype(str).str[:10]
    f3["name_norm"] = f3["player"].map(f363.norm_name)

    pk = prior_table[[
        "date", "name_norm", "prior_n", "prior_min_mean", "prior_min_sd",
        "prior_starter_rate", "prior_min_normal_mean", "prior_normal_count",
        "prior_sum_min",
    ] + [f"prior_sum_{s}" for s in STATS] + [f"prior_rate_{s}" for s in STATS]
       + [f"prior_stat_mean_{s}" for s in STATS] + [f"prior_stat_sd_{s}" for s in STATS]].copy()
    pk["date"] = pk["date"].astype(str).str[:10]
    pk = pk.drop_duplicates(["date", "name_norm"])
    d = f3.merge(pk, on=["date", "name_norm"], how="left", sort=False)

    tk = team_prior_table[[
        "date", "team", "prior_ot_rate", "prior_blow_rate", "prior_starter_min",
        "prior_rating", "team_prior_n", "margin", "periods"]].copy()
    tk["date"] = tk["date"].astype(str).str[:10]
    tk = tk.drop_duplicates(["date", "team"])
    d = d.merge(tk, on=["date", "team"], how="left", sort=False)

    box_attach = box[["date", "name_norm", "team", "opp", "home"]].copy()
    box_attach["date"] = box_attach["date"].astype(str).str[:10]
    box_attach = box_attach.drop_duplicates(["date", "name_norm"])
    d = d.merge(box_attach[["date", "name_norm", "opp", "home"]],
                on=["date", "name_norm"], how="left", sort=False)
    to = team_prior_table[["date", "team", "prior_rating"]].copy()
    to["date"] = to["date"].astype(str).str[:10]
    to = to.drop_duplicates(["date", "team"]).rename(
        columns={"team": "opp", "prior_rating": "opp_prior_rating"})
    d = d.merge(to, on=["date", "opp"], how="left", sort=False)

    home = d["home"].fillna(0).to_numpy(float)
    pr = pd.to_numeric(d["prior_rating"], errors="coerce").to_numpy(float)
    opr = pd.to_numeric(d["opp_prior_rating"], errors="coerce").to_numpy(float)
    home_rating = np.where(home == 1, pr, opr)
    away_rating = np.where(home == 1, opr, pr)
    spread_home = (home_rating - away_rating) + 2.5
    spread = np.where(home == 1, spread_home, -spread_home)
    d["spread_proxy_home"] = np.nan_to_num(spread, nan=2.5).astype(float)
    d["abs_spread"] = np.abs(d["spread_proxy_home"])

    pmean = np.full(len(d), np.nan, dtype=float)
    psd = np.full(len(d), np.nan, dtype=float)
    for s in STATS:
        m = (d["stat"].astype(str).to_numpy() == s)
        if m.any():
            pmean[m] = d.loc[m, f"prior_stat_mean_{s}"].to_numpy(float)
            psd[m] = d.loc[m, f"prior_stat_sd_{s}"].to_numpy(float)
        d[f"prior_stat_mean_{s}"] = pd.to_numeric(d[f"prior_stat_mean_{s}"], errors="coerce")
    d["prior_stat_mean"] = pmean
    d["prior_stat_sd"] = psd
    d["prior_stat_sd"] = np.where(np.isfinite(d["prior_stat_sd"]) & (d["prior_stat_sd"] > 1e-6),
                                  d["prior_stat_sd"], 1.0)
    d["side_yes"] = d["side_yes"].astype(int)
    d["line"] = pd.to_numeric(d["line"], errors="coerce").astype(float)
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce").astype(float)
    d["bid"] = pd.to_numeric(d["bid"], errors="coerce").astype(float)
    d["fair"] = np.clip((d["ask"].to_numpy(float) + d["bid"].to_numpy(float)) / 2.0,
                        0.005, 0.995)
    d["alt_dist"] = 0.0
    d["season"] = "2026-27"
    d["y"] = d["y"].astype(int)
    d = d.reset_index(drop=True)
    log(f"F3 rows={len(d)} dates={d['date'].value_counts().to_dict()} "
        f"games={d['gid'].nunique() if len(d) else 0}")
    return d


# ---------------------------------------------------------------------------
# Structural mixture feature builder
# ---------------------------------------------------------------------------
def add_structural_features(df, params):
    d = df.copy().reset_index(drop=True)
    u_cols = [c for c in [
        "gid", "pid", "stat", "team", "spread_proxy_home", "prior_min_mean",
        "prior_min_sd", "prior_starter_rate", "prior_min_normal_mean",
        "prior_normal_count", "prior_sum_min", "prior_ot_rate", "prior_blow_rate",
        "prior_stat_mean", "prior_stat_sd",
    ] if c in d.columns] + [f"prior_sum_{s}" for s in STATS] + [f"prior_rate_{s}" for s in STATS]

    u = d[u_cols].drop_duplicates(["gid", "pid", "stat"]).reset_index(drop=True)
    u["_uid"] = np.arange(len(u))
    left_idx = pd.MultiIndex.from_arrays([
        d["gid"].astype(str), d["pid"].astype(str), d["stat"].astype(str)])
    right_idx = pd.MultiIndex.from_arrays([
        u["gid"].astype(str), u["pid"].astype(str), u["stat"].astype(str)])
    d["_uid"] = right_idx.get_indexer(left_idx)
    if (d["_uid"] < 0).any():
        raise RuntimeError("uid map failure")

    # ensure numeric columns
    for c in ["prior_min_mean", "prior_min_sd", "prior_starter_rate",
              "prior_min_normal_mean", "prior_normal_count", "prior_sum_min",
              "prior_ot_rate", "prior_blow_rate", "spread_proxy_home"]:
        if c in u.columns:
            u[c] = pd.to_numeric(u[c], errors="coerce")
    for s in STATS:
        for c in [f"prior_sum_{s}", f"prior_rate_{s}"]:
            if c in u.columns:
                u[c] = pd.to_numeric(u[c], errors="coerce")

    PM_mix = f363.row_minutes_mixture(u, params, use_structure=True)
    PM_ra = f363.row_minutes_mixture(u, params, use_structure=False)
    lam, r, pi = f363.row_stat_params(u, params)

    abs_spread = u["spread_proxy_home"].abs().to_numpy(float)
    prereq_ot = u["prior_ot_rate"].fillna(params["prior_ot_default"]).to_numpy(float)
    prereq_bl = u["prior_blow_rate"].fillna(params["prior_blow_default"]).to_numpy(float)
    X_ot = np.column_stack([np.ones(len(u)), abs_spread, prereq_ot])
    X_bl = np.column_stack([np.ones(len(u)), abs_spread, prereq_bl])
    p_ot_u = expit(np.clip(X_ot @ np.asarray(params["beta_ot"]), -30, 30))
    p_bl_u = expit(np.clip(X_bl @ np.asarray(params["beta_blow"]), -30, 30))

    team = u["team"].astype(str).to_numpy()
    s_star = np.array([params["team_pull"].get(t, params["s_star_league"]) for t in team])
    z_u = np.maximum(0.0, abs_spread - s_star)
    starter_u = (u["prior_starter_rate"].fillna(0.5).to_numpy(float) >= 0.5).astype(int)

    T = np.ceil(d["line"].to_numpy(float) - 1e-9).astype(int)
    T = np.clip(T, 1, 999)
    raw_key = d["_uid"].to_numpy(np.int64) * 1000 + T
    uniq, inv = np.unique(raw_key, return_inverse=True)
    u_uid = (uniq // 1000).astype(int)
    u_T = (uniq % 1000).astype(int)
    q_mix = np.empty(len(uniq), float)
    q_ra = np.empty(len(uniq), float)
    step = 20000
    for a in range(0, len(uniq), step):
        b = min(a + step, len(uniq))
        ii = u_uid[a:b]
        q_mix[a:b] = f363.prob_no_rows(PM_mix[ii], lam[ii], r[ii], pi[ii], u_T[a:b])
        q_ra[a:b] = f363.prob_no_rows(PM_ra[ii], lam[ii], r[ii], pi[ii], u_T[a:b])
    p_mix_yes = np.clip(1.0 - q_mix[inv], 1e-6, 1.0 - 1e-6)
    p_ra_yes = np.clip(1.0 - q_ra[inv], 1e-6, 1.0 - 1e-6)
    side_yes = d["side_yes"].to_numpy(int).astype(bool)
    p_mix_side = np.where(side_yes, p_mix_yes, 1.0 - p_mix_yes)
    p_ra_side = np.where(side_yes, p_ra_yes, 1.0 - p_ra_yes)
    delta_raw = logit(p_mix_yes) - logit(p_ra_yes)
    delta_side = np.where(side_yes, delta_raw, -delta_raw)

    uid = d["_uid"].to_numpy(int)
    p_bl = p_bl_u[uid]
    p_ot = p_ot_u[uid]
    coach_z = z_u[uid]
    starter_flag = starter_u[uid].astype(float)
    prior_starter = pd.to_numeric(d["prior_starter_rate"], errors="coerce").to_numpy(float)
    alt_z = (d["line"].to_numpy(float) - d["prior_stat_mean"].to_numpy(float)) / \
        np.maximum(pd.to_numeric(d["prior_stat_sd"], errors="coerce").to_numpy(float), 1e-6)
    tail_z_side = np.where(side_yes, -alt_z, alt_z)

    d["p_mix_side"] = np.clip(p_mix_side, 1e-6, 1.0 - 1e-6)
    d["p_ra_side"] = np.clip(p_ra_side, 1e-6, 1.0 - 1e-6)
    d["delta_mix_raw"] = delta_raw
    d["delta_mix_side"] = delta_side
    d["p_blowout_prior"] = p_bl
    d["p_ot_prior"] = p_ot
    d["coach_pull_margin_z"] = coach_z
    d["starter_flag"] = starter_flag
    d["prior_starter_rate"] = prior_starter
    d["alt_rung_z"] = alt_z
    d["tail_z_side"] = tail_z_side
    d["abs_spread"] = pd.to_numeric(d["abs_spread"], errors="coerce").to_numpy(float) \
        if "abs_spread" in d.columns else d["spread_proxy_home"].abs().to_numpy(float)
    if "alt_dist" in d.columns:
        d["alt_dist"] = pd.to_numeric(d["alt_dist"], errors="coerce").fillna(0.0).to_numpy(float)
    else:
        d["alt_dist"] = 0.0
    d["side_yes"] = d["side_yes"].astype(float)
    d["starter_x_delta_mix"] = d["starter_flag"] * d["delta_mix_side"]
    d["blow_x_delta_mix"] = (d["p_blowout_prior"] - 0.5) * d["delta_mix_side"]
    return d


def feature_matrix(df):
    X = df[FEATURES].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    X = X.to_numpy(np.float32)
    return X


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
def preprocess_fit(Xfit):
    Xf = np.asarray(Xfit, dtype=np.float64)
    Xf = np.where(np.isfinite(Xf), Xf, np.nan)
    med = np.nanmedian(Xf, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Z = np.where(np.isfinite(Xf), Xf, med)
    mu = Z.mean(axis=0)
    sd = Z.std(axis=0)
    sd = np.where(sd > 1e-6, sd, 1.0)
    return med, mu, sd


def preprocess_apply(X, med, mu, sd):
    Z = np.asarray(X, dtype=np.float64)
    Z = np.where(np.isfinite(Z), Z, med)
    Z = (Z - mu) / sd
    Z = np.clip(Z, -8.0, 8.0)
    return Z.astype(np.float64)


def loss_rows_np(z, y, c, loss):
    z = np.asarray(z, float)
    y = np.asarray(y, float)
    c = np.asarray(c, float)
    p = np.clip(sigmoid(z), 1e-7, 1.0 - 1e-7)
    if loss == "bce":
        return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
    q = sigmoid((p - TAIL_P0) / TAIL_WIDTH)
    w = 1.0 + 2.0 * q
    tm = -(y * np.log(p) + (1.0 - y) * w * np.log(1.0 - p))
    ev = EV_COEF * p * (c - y)
    return tm + ev


def lgbm_grad_hess(z, y, c, loss):
    if loss == "bce":
        p = sigmoid(z)
        return p - y, np.maximum(p * (1.0 - p), 1e-6)
    h = 1e-4
    L0 = loss_rows_np(z, y, c, loss)
    Lp = loss_rows_np(z + h, y, c, loss)
    Lm = loss_rows_np(z - h, y, c, loss)
    g = (Lp - Lm) / (2.0 * h)
    hv = np.maximum((Lp - 2.0 * L0 + Lm) / (h * h), 1e-6)
    return g, hv


def fit_logistic(Xfit, yfit, off_fit, c_fit, loss, seed):
    med, mu, sd = preprocess_fit(Xfit)
    Z = preprocess_apply(Xfit, med, mu, sd)
    n, k = Z.shape
    Xa = np.column_stack([np.ones(n), Z])
    y = np.asarray(yfit, float)
    off = np.asarray(off_fit, float)
    c = np.asarray(c_fit, float)

    def obj_grad(theta):
        z = off + Xa @ theta
        p = np.clip(sigmoid(z), 1e-7, 1.0 - 1e-7)
        if loss == "bce":
            L = np.logaddexp(0.0, z) - y * z
            gz = p - y
        else:
            q = sigmoid((p - TAIL_P0) / TAIL_WIDTH)
            w = 1.0 + 2.0 * q
            L = -(y * np.log(p) + (1.0 - y) * w * np.log(1.0 - p)) + EV_COEF * p * (c - y)
            dq = 2.0 * q * (1.0 - q) / TAIL_WIDTH
            gz = (-y * (1.0 - p)
                  + (1.0 - y) * (w * p - dq * p * (1.0 - p) * np.log(1.0 - p))
                  + EV_COEF * p * (1.0 - p) * (c - y))
        l2 = 1e-3
        f = float(np.mean(L) + 0.5 * l2 * np.sum(theta[1:] ** 2))
        grad = Xa.T @ gz / n
        grad[1:] += l2 * theta[1:]
        return f, grad

    res = minimize(obj_grad, np.zeros(k + 1), jac=True, method="L-BFGS-B",
                   options={"maxiter": 300, "ftol": 1e-10})
    theta = res.x
    return {"theta": theta, "med": med, "mu": mu, "sd": sd, "loss": loss}


def predict_logistic(model, X, off):
    Z = preprocess_apply(X, model["med"], model["mu"], model["sd"])
    Xa = np.column_stack([np.ones(len(Z)), Z])
    z = np.asarray(off, float) + Xa @ model["theta"]
    return np.clip(sigmoid(z), 1e-6, 1.0 - 1e-6)


def fit_lgbm(Xfit, yfit, off_fit, c_fit, Xval, yval, off_val, c_val, loss, seed):
    mono = [1 if name in MONO_FEATS else 0 for name in FEATURES]
    if loss == "bce":
        objective = "binary"
    else:
        def objective(preds, dset):
            return lgbm_grad_hess(np.asarray(preds, float),
                                  dset.get_label().astype(float),
                                  c_fit, loss)
    def feval(preds, dset):
        zz = np.asarray(preds, float)
        return "obj_val", float(np.mean(loss_rows_np(zz, yval, c_val, loss))), False
    params = dict(
        objective=objective, metric="None", learning_rate=0.05,
        max_depth=4, num_leaves=15, min_child_samples=80,
        subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
        lambda_l2=LGBM_L2, seed=seed, verbosity=-1, num_threads=4,
        deterministic=True, force_col_wise=True,
        monotone_constraints=mono,
    )
    da = lgb.Dataset(Xfit, label=yfit, init_score=off_fit)
    dv = lgb.Dataset(Xval, label=yval, init_score=off_val, reference=da)
    m = lgb.train(params, da, num_boost_round=LGB_ROUNDS, valid_sets=[dv],
                  feval=feval, callbacks=[lgb.early_stopping(20, verbose=False)])
    rounds = max(1, int(m.best_iteration or m.num_trees()))
    return {"model": m, "rounds": rounds, "loss": loss, "mono": mono}


def predict_lgbm(model, X, off):
    z = np.asarray(off, float) + model["model"].predict(
        X, raw_score=True, num_iteration=model["rounds"])
    return np.clip(sigmoid(z), 1e-6, 1.0 - 1e-6)


def surrogate_weights(anchor_p, y, ask):
    p_ref = np.clip(np.asarray(anchor_p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    cost = np.clip(np.asarray(ask, float) + fee_taker(ask), 0.01, 0.999)
    tail = 1.0 + 2.0 * sigmoid((p_ref - TAIL_P0) / TAIL_WIDTH)
    w = np.where(y < 0.5, tail, 1.0)
    edge = np.abs(p_ref - cost)
    w_ev = 1.0 + 2.0 * np.clip(edge / 0.05, 0.0, 1.0)
    w = w * (0.5 + 0.5 * w_ev)
    return (w / max(w.mean(), 1e-9)).astype(np.float32)


def fit_catboost(Xfit, yfit, off_fit, Xval, yval, off_val, ask_fit, anchor_fit,
                  ask_val, anchor_val, loss, seed):
    if loss == "bce":
        wfit = np.ones(len(yfit), np.float32)
        wval = np.ones(len(yval), np.float32)
    else:
        wfit = surrogate_weights(anchor_fit, yfit, ask_fit)
        wval = surrogate_weights(anchor_val, yval, ask_val)
    pfit = Pool(Xfit, label=yfit, baseline=np.asarray(off_fit, float), weight=wfit)
    pval = Pool(Xval, label=yval, baseline=np.asarray(off_val, float), weight=wval)
    model = CatBoostClassifier(
        iterations=CAT_ITERS, learning_rate=0.05, depth=4,
        l2_leaf_reg=3.0, loss_function="Logloss", eval_metric="Logloss",
        random_seed=seed, verbose=False, thread_count=4,
        early_stopping_rounds=20, allow_writing_files=False,
    )
    model.fit(pfit, eval_set=pval, use_best_model=True)
    return {"model": model, "loss": loss, "weighted_surrogate": loss != "bce"}


def predict_catboost(model, X, off):
    pool = Pool(X, baseline=np.asarray(off, float))
    p = model["model"].predict_proba(pool)[:, 1]
    return np.clip(p, 1e-6, 1.0 - 1e-6)


class ResidualMLP(nn.Module):
    def __init__(self, n_features, width=NN_WIDTH):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(n_features, width), nn.LayerNorm(width), nn.SiLU(),
            nn.Linear(width, width), nn.LayerNorm(width), nn.SiLU(),
            nn.Linear(width, 1),
        )
        nn.init.zeros_(self.net[-1].weight)
        nn.init.zeros_(self.net[-1].bias)

    def forward(self, x):
        return self.net(x).squeeze(-1)


def torch_loss(z, y, c, loss):
    p = torch.sigmoid(z).clamp(1e-7, 1.0 - 1e-7)
    if loss == "bce":
        return F.binary_cross_entropy_with_logits(z, y)
    q = torch.sigmoid((p - TAIL_P0) / TAIL_WIDTH)
    w = 1.0 + 2.0 * q
    tm = -(y * torch.log(p) + (1.0 - y) * w * torch.log(1.0 - p))
    ev = EV_COEF * p * (c - y)
    return (tm + ev).mean()


def fit_mlp(Xfit, yfit, off_fit, c_fit, Xval, yval, off_val, c_val, loss, seed):
    torch.manual_seed(seed)
    torch.set_num_threads(4)
    med, mu, sd = preprocess_fit(Xfit)
    Xf = torch.tensor(preprocess_apply(Xfit, med, mu, sd), dtype=torch.float32)
    Xv = torch.tensor(preprocess_apply(Xval, med, mu, sd), dtype=torch.float32)
    yf = torch.tensor(np.asarray(yfit, np.float32))
    yv = torch.tensor(np.asarray(yval, np.float32))
    of = torch.tensor(np.asarray(off_fit, np.float32))
    ov = torch.tensor(np.asarray(off_val, np.float32))
    cf = torch.tensor(np.asarray(c_fit, np.float32))
    cv = torch.tensor(np.asarray(c_val, np.float32))
    model = ResidualMLP(Xf.shape[1])
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    n = len(Xf)
    bs = 4096
    best_loss = float("inf")
    best_state = None
    best_epoch = 0
    stale = 0
    for epoch in range(1, NN_EPOCHS + 1):
        model.train()
        perm = torch.randperm(n)
        for a in range(0, n, bs):
            idx = perm[a:a + bs]
            opt.zero_grad(set_to_none=True)
            z = of[idx] + model(Xf[idx])
            loss_v = torch_loss(z, yf[idx], cf[idx], loss)
            if not torch.isfinite(loss_v):
                raise RuntimeError("non-finite MLP train loss")
            loss_v.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
        model.eval()
        with torch.no_grad():
            vl = float(torch_loss(ov + model(Xv), yv, cv, loss).item())
        if math.isfinite(vl) and vl < best_loss - 1e-6:
            best_loss = vl
            best_epoch = epoch
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
            stale = 0
        else:
            stale += 1
            if stale >= NN_PATIENCE:
                break
    if best_state is not None:
        model.load_state_dict(best_state)
    model.eval()
    return {"model": model, "med": med, "mu": mu, "sd": sd, "loss": loss,
            "best_epoch": best_epoch, "val_loss": best_loss}


def predict_mlp(model, X, off, batch=65536):
    Xp = preprocess_apply(X, model["med"], model["mu"], model["sd"])
    outs = []
    model["model"].eval()
    with torch.no_grad():
        for i in range(0, len(Xp), batch):
            xb = torch.tensor(Xp[i:i + batch], dtype=torch.float32)
            ob = torch.tensor(np.asarray(off[i:i + batch], np.float32))
            z = ob + model["model"](xb)
            outs.append(torch.sigmoid(z).numpy())
    return np.clip(np.concatenate(outs) if outs else np.zeros(0), 1e-6, 1.0 - 1e-6)


def fit_model(family, loss, Xfit, yfit, off_fit, c_fit, Xval, yval, off_val, c_val,
              ask_fit, anchor_fit, ask_val, anchor_val, seed):
    if family == "logistic_l2":
        return fit_logistic(Xfit, yfit, off_fit, c_fit, loss, seed), None
    if family == "lgbm_monotone":
        return fit_lgbm(Xfit, yfit, off_fit, c_fit, Xval, yval, off_val, c_val, loss, seed), None
    if family == "catboost_oblivious":
        return fit_catboost(Xfit, yfit, off_fit, Xval, yval, off_val,
                            ask_fit, anchor_fit, ask_val, anchor_val, loss, seed), None
    if family == "mlp_residual":
        return fit_mlp(Xfit, yfit, off_fit, c_fit, Xval, yval, off_val, c_val, loss, seed), None
    raise ValueError(family)


def predict_model(family, model, X, off):
    if family == "logistic_l2":
        return predict_logistic(model, X, off)
    if family == "lgbm_monotone":
        return predict_lgbm(model, X, off)
    if family == "catboost_oblivious":
        return predict_catboost(model, X, off)
    if family == "mlp_residual":
        return predict_mlp(model, X, off)
    raise ValueError(family)


# ---------------------------------------------------------------------------
# Calibration: Beta and fast Venn-Abers (inductive PAVA)
# ---------------------------------------------------------------------------
def fit_beta_calibrator(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    X = np.column_stack([np.log(p), np.log(1.0 - p), np.ones(len(p))])

    def obj(theta):
        eta = X @ theta
        pr = sigmoid(eta)
        loss = np.mean(np.logaddexp(0.0, eta) - y * eta) + 1e-8 * np.sum(theta * theta)
        g = (pr - y) / max(len(y), 1)
        grad = X.T @ g + 2e-8 * theta
        return loss, grad

    res = minimize(obj, np.array([1.0, -1.0, 0.0]), jac=True, method="L-BFGS-B",
                   bounds=[(0.0, 50.0), (-50.0, 0.0), (-30.0, 30.0)],
                   options={"maxiter": 300, "ftol": 1e-12})
    th = res.x
    return {"a": float(th[0]), "b": float(th[1]), "c": float(th[2])}


def apply_beta_calibrator(cal, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    z = cal["a"] * np.log(p) + cal["b"] * np.log(1.0 - p) + cal["c"]
    return np.clip(sigmoid(z), 1e-6, 1.0 - 1e-6)


def make_pava_blocks(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    order = np.argsort(p, kind="mergesort")
    p = p[order]
    y = y[order]
    ux, inv = np.unique(p, return_inverse=True)
    cnt = np.bincount(inv, minlength=len(ux)).astype(float)
    sm = np.bincount(inv, weights=y, minlength=len(ux))
    lo, hi, csum, ccnt = [], [], [], []
    for i in range(len(ux)):
        l = i
        h = i
        sy = sm[i]
        ct = cnt[i]
        while csum and csum[-1] / ccnt[-1] > sy / ct + 1e-15:
            l = lo.pop()
            hi.pop()
            sy += csum.pop()
            ct += ccnt.pop()
        lo.append(l)
        hi.append(h)
        csum.append(sy)
        ccnt.append(ct)
    lo = np.asarray(lo, dtype=int)
    hi = np.asarray(hi, dtype=int)
    csum = np.asarray(csum, dtype=float)
    ccnt = np.asarray(ccnt, dtype=float)
    return {
        "ux": ux, "lo": lo, "hi": hi, "csum": csum, "ccnt": ccnt,
        "mins": ux[lo], "maxs": ux[hi], "means": csum / ccnt,
    }


def _venn_point(blocks, b, inside, y_new):
    csum = blocks["csum"]
    ccnt = blocks["ccnt"]
    means = blocks["means"]
    Bn = len(means)
    if inside and b < Bn:
        sy = csum[b] + y_new
        ct = ccnt[b] + 1.0
        left = b - 1
        right = b + 1
    else:
        sy = float(y_new)
        ct = 1.0
        left = b - 1
        right = b
    while True:
        m = sy / ct
        if left >= 0 and means[left] > m + 1e-14:
            sy += csum[left]
            ct += ccnt[left]
            left -= 1
            continue
        if right < Bn and m > means[right] - 1e-14:
            sy += csum[right]
            ct += ccnt[right]
            right += 1
            continue
        break
    return sy / ct


def venn_abers_fast(blocks, x, y_new):
    """Piecewise-constant exact inductive Venn-Abers over PAVA blocks."""
    mins = blocks["mins"]
    maxs = blocks["maxs"]
    Bn = len(mins)
    # slots: 0 = before block0; 1 = inside block0; 2 = gap after block0;
    # 3 = inside block1; 4 = gap after block1; ...; 2*Bn = after last block
    slot_vals = np.empty(2 * Bn + 1, dtype=float)
    for b in range(Bn):
        slot_vals[2 * b + 1] = _venn_point(blocks, b, True, y_new)
        slot_vals[2 * b + 2] = _venn_point(blocks, b + 1, False, y_new) if b + 1 < Bn else \
            _venn_point(blocks, Bn, False, y_new)
    slot_vals[0] = _venn_point(blocks, 0, False, y_new)
    xv = np.asarray(x, float)
    b = np.searchsorted(maxs, xv, side="left")
    b = np.clip(b, 0, Bn)
    b_safe = np.minimum(b, Bn - 1)
    inside = (b < Bn) & (xv >= mins[b_safe])
    slot = np.where(inside, 2 * b_safe + 1, 2 * b)
    return slot_vals[slot]


def fit_calibrators(p_cal, y_cal):
    beta = fit_beta_calibrator(p_cal, y_cal)
    blocks = make_pava_blocks(p_cal, y_cal)
    return {"beta": beta, "blocks": blocks}


def apply_calibrators(cals, p_test):
    out = {"raw": np.clip(np.asarray(p_test, float), 1e-6, 1.0 - 1e-6)}
    out["beta"] = apply_beta_calibrator(cals["beta"], p_test)
    p0 = venn_abers_fast(cals["blocks"], p_test, 0.0)
    p1 = venn_abers_fast(cals["blocks"], p_test, 1.0)
    p0 = np.minimum(p0, p1)
    out["venn"] = np.clip((p0 + p1) / 2.0, 1e-6, 1.0 - 1e-6)
    return out


# ---------------------------------------------------------------------------
# Evaluation helpers
# ---------------------------------------------------------------------------
def slice_masks(df):
    abs_sp = df["abs_spread"].to_numpy(float)
    starter = df["starter_flag"].to_numpy(float) >= 0.5
    alt = df["alt_dist"].to_numpy(float) > 0
    return {
        "ALL": np.ones(len(df), dtype=bool),
        "HIGH_SPREAD_STARTERS": (abs_sp >= 9.5) & starter,
        "ALT_RUNGS": alt,
    }


def eval_score_slice(y, p_model, p_market, boot_gid, boot_date, masks):
    res = {}
    for sl, m in masks.items():
        if m.sum() == 0:
            res[sl] = {"n": 0}
            continue
        ys = y[m]
        pm = p_model[m]
        pb = p_market[m]
        db = (pm - ys) ** 2 - (pb - ys) ** 2
        dl = (-(ys * np.log(pm) + (1 - ys) * np.log(1 - pm))) - \
             (-(ys * np.log(pb) + (1 - ys) * np.log(1 - pb)))
        # bootstrap using subset cluster codes: build subset wrappers
        bg = boot_gid[m]
        bd = boot_date[m]
        r_b_g = _boot_subset(boot_gid, bg, db, clu="gid")
        r_b_d = _boot_subset(boot_date, bd, db, clu="date")
        r_l_g = _boot_subset(boot_gid, bg, dl, clu="gid")
        r_l_d = _boot_subset(boot_date, bd, dl, clu="date")
        res[sl] = {
            "n": int(m.sum()),
            "brier_model": float(np.mean((pm - ys) ** 2)),
            "brier_market": float(np.mean((pb - ys) ** 2)),
            "log_loss_model": float(-np.mean(ys * np.log(pm) + (1 - ys) * np.log(1 - pm))),
            "log_loss_market": float(-np.mean(ys * np.log(pb) + (1 - ys) * np.log(1 - pb))),
            "dBrier": float(db.mean()),
            "dLogLoss": float(dl.mean()),
            "dBrier_ci_gid": r_b_g["ci95"], "dBrier_p_gid": r_b_g["p_ge0"],
            "dBrier_ci_date": r_b_d["ci95"], "dBrier_p_date": r_b_d["p_ge0"],
            "dLogLoss_ci_gid": r_l_g["ci95"], "dLogLoss_p_gid": r_l_g["p_ge0"],
            "dLogLoss_ci_date": r_l_d["ci95"], "dLogLoss_p_date": r_l_d["p_ge0"],
            "ece_model": ece_10bin(pm, ys),
            "ece_market": ece_10bin(pb, ys),
        }
    return res


class SubsetBoot:
    """Cluster bootstrap weights restricted to a slice (lazy)."""
    def __init__(self, parent, mask):
        self.parent = parent
        self.mask = np.asarray(mask, bool)
        keys = parent.keys[self.mask]
        self.sub = ClusterBoot(keys, parent.seed_sub)

    def mean_diff(self, vals):
        return self.sub.mean_diff(vals)

    def roi(self, profit, capital, trade):
        return self.sub.roi(profit, capital, trade)


def _boot_subset(parent, mask, vals, clu=None):
    # lazy per-slice cached ClusterBoot
    key = (id(parent), clu, mask.tobytes()[:64], int(mask.sum()))
    cache = getattr(parent, "_sub_cache", None)
    if cache is None:
        cache = {}
        parent._sub_cache = cache
    if key not in cache:
        sb = SubsetBoot(parent, mask)
        cache[key] = sb
    return cache[key].mean_diff(vals)


class FoldBoot:
    def __init__(self, keys, seed):
        self.keys = np.asarray(keys)
        self.seed = seed
        codes, uniq = pd.factorize(pd.Series(self.keys).astype(str).to_numpy(), sort=False)
        self.codes = np.asarray(codes, dtype=np.int64)
        self.C = int(len(uniq))
        rng = np.random.default_rng(seed)
        self.W = rng.multinomial(self.C, np.full(self.C, 1.0 / self.C),
                                 size=B).astype(np.float64)
        self._sub_cache = {}
        self._w_cache = {}

    def mean_diff(self, vals):
        vals = np.asarray(vals, float)
        if len(vals) == 0 or self.C == 0:
            return {"estimate": None, "ci95": [None, None], "p_ge0": None,
                    "n_clusters": 0}
        sums = np.bincount(self.codes, weights=vals, minlength=self.C)
        cnts = np.bincount(self.codes, minlength=self.C).astype(float)
        den = self.W @ cnts
        draws = (self.W @ sums) / np.maximum(den, 1e-12)
        lo, hi = np.percentile(draws, [2.5, 97.5])
        return {"estimate": float(vals.mean()), "ci95": [float(lo), float(hi)],
                "p_ge0": float((np.sum(draws >= 0.0) + 1) / (B + 1)),
                "n_clusters": int(self.C)}


def _subset_parent_mean(parent, mask, vals):
    vals = np.asarray(vals, float)
    mask = np.asarray(mask, bool)
    if mask.sum() == 0:
        return {"estimate": None, "ci95": [None, None], "p_ge0": None, "n_clusters": 0}
    key = mask.tobytes()
    if key not in parent._w_cache:
        codes = parent.codes[mask]
        uc, inv = np.unique(codes, return_inverse=True)
        C = len(uc)
        rng = np.random.default_rng(parent.seed + 700000 + (C * 131))
        W = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(np.float64)
        parent._w_cache[key] = (inv, C, W)
    inv, C, W = parent._w_cache[key]
    sums = np.bincount(inv, weights=vals, minlength=C)
    cnts = np.bincount(inv, minlength=C).astype(float)
    den = W @ cnts
    draws = (W @ sums) / np.maximum(den, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"estimate": float(vals.mean()), "ci95": [float(lo), float(hi)],
            "p_ge0": float((np.sum(draws >= 0.0) + 1) / (B + 1)),
            "n_clusters": int(C)}


def eval_score_slice2(y, p_model, p_market, boot_gid, boot_date, masks):
    res = {}
    for sl, m in masks.items():
        if m.sum() == 0:
            res[sl] = {"n": 0}
            continue
        ys = y[m]
        pm = p_model[m]
        pb = p_market[m]
        db = (pm - ys) ** 2 - (pb - ys) ** 2
        dl = (-(ys * np.log(pm) + (1 - ys) * np.log(1 - pm))) - \
             (-(ys * np.log(pb) + (1 - ys) * np.log(1 - pb)))
        r_b_g = _subset_parent_mean(boot_gid, m, db)
        r_b_d = _subset_parent_mean(boot_date, m, db)
        r_l_g = _subset_parent_mean(boot_gid, m, dl)
        r_l_d = _subset_parent_mean(boot_date, m, dl)
        res[sl] = {
            "n": int(m.sum()),
            "brier_model": float(np.mean((pm - ys) ** 2)),
            "brier_market": float(np.mean((pb - ys) ** 2)),
            "log_loss_model": float(-np.mean(ys * np.log(pm) + (1 - ys) * np.log(1 - pm))),
            "log_loss_market": float(-np.mean(ys * np.log(pb) + (1 - ys) * np.log(1 - pb))),
            "dBrier": float(db.mean()),
            "dLogLoss": float(dl.mean()),
            "dBrier_ci_gid": r_b_g["ci95"], "dBrier_p_gid": r_b_g["p_ge0"],
            "dBrier_ci_date": r_b_d["ci95"], "dBrier_p_date": r_b_d["p_ge0"],
            "dLogLoss_ci_gid": r_l_g["ci95"], "dLogLoss_p_gid": r_l_g["p_ge0"],
            "dLogLoss_ci_date": r_l_d["ci95"], "dLogLoss_p_date": r_l_d["p_ge0"],
            "ece_model": ece_10bin(pm, ys),
            "ece_market": ece_10bin(pb, ys),
        }
    return res


def eval_roi(y, p, ask, bid, fee_name, mask=None):
    n = len(y)
    if mask is None:
        mask = np.ones(n, bool)
    if fee_name == "taker":
        cost_full = np.clip(ask, 0.01, 0.995) + fee_taker(ask)
        trade_full = p > cost_full
    else:
        bid_c = np.clip(bid, 0.01, 0.99)
        ask_c = np.clip(ask, 0.01, 0.99)
        bid_c = np.minimum(bid_c, np.maximum(0.01, ask_c - 0.01))
        price = np.clip(bid_c + 0.01, 0.01, 0.99)
        cost_full = price + fee_maker(price)
        trade_full = p > cost_full
    profit = y - cost_full
    # mask applied via cluster arrays
    return cost_full, profit, trade_full & mask


def boot_roi_for_cluster(parent, mask, cost, profit, trade):
    m = np.asarray(mask, bool) & np.asarray(trade, bool)
    if m.sum() == 0:
        return {"n_traded": 0, "roi": None, "ci95": [None, None], "p_le0": None}
    codes = parent.codes[m]
    uc, inv = np.unique(codes, return_inverse=True)
    C = len(uc)
    sums = np.bincount(inv, weights=np.asarray(profit, float)[m], minlength=C)
    caps = np.bincount(inv, weights=np.asarray(cost, float)[m], minlength=C)
    sig = int(abs(hash((int(m.sum()), int(C), float(caps.sum())))) % 100000)
    rng = np.random.default_rng(parent.seed + 800000 + sig)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(np.float64)
    den = W @ caps
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(den > 0, (W @ sums) / np.where(den > 0, den, 1.0), np.nan)
    draws = draws[np.isfinite(draws)]
    roi = float(np.asarray(profit, float)[m].sum() / caps.sum())
    if len(draws) == 0:
        return {"n_traded": int(m.sum()), "roi": roi, "ci95": [None, None],
                "p_le0": None, "n_clusters": int(C)}
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"n_traded": int(m.sum()), "roi": roi, "ci95": [float(lo), float(hi)],
            "p_le0": float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1)),
            "n_clusters": int(C)}


def roi_all(y, p_cal, ask, bid, fee_name, slice_mask, boot_gid, boot_date):
    # mask rows to slice then bootstrap; simpler pass slice arrays
    y_s = y[slice_mask]
    p_s = p_cal[slice_mask]
    ask_s = ask[slice_mask]
    bid_s = bid[slice_mask]
    cost, profit, trade = eval_roi(y_s, p_s, ask_s, bid_s, fee_name)
    # build cluster parent over subset keys
    return cost, profit, trade


# ---------------------------------------------------------------------------
# Main training/evaluation per fold
# ---------------------------------------------------------------------------
def make_train_splits(train_df, seed):
    dates = np.sort(train_df["date"].astype(str).unique())
    nd = len(dates)
    n_fit = max(1, int(round(0.70 * nd)))
    n_val = max(n_fit + 1, int(round(0.85 * nd)))
    n_val = min(n_val, nd - 1) if nd > 2 else nd
    fit_dates = set(dates[:n_fit])
    val_dates = set(dates[n_fit:n_val])
    cal_dates = set(dates[n_val:])
    if not val_dates:
        val_dates = {dates[-1]}
        cal_dates = {dates[-1]}
    if not cal_dates:
        cal_dates = {dates[-1]}
    idx_all = np.arange(len(train_df))
    dtr = train_df["date"].astype(str).to_numpy()
    i_fit = cap_indices(idx_all[np.isin(dtr, list(fit_dates))], CAP_FIT)
    i_val = cap_indices(idx_all[np.isin(dtr, list(val_dates))], CAP_VAL)
    i_cal = cap_indices(idx_all[np.isin(dtr, list(cal_dates))], CAP_CAL)
    return i_fit, i_val, i_cal, {
        "fit_date_min": str(min(fit_dates)), "fit_date_max": str(max(fit_dates)),
        "val_date_min": str(min(val_dates)), "val_date_max": str(max(val_dates)),
        "cal_date_min": str(min(cal_dates)), "cal_date_max": str(max(cal_dates)),
        "n_dates_train": int(nd),
    }


def run_models_for_split(train_df, test_df, tag, seed_off):
    """Train 8 models on train_df (chronological fit/val/cal) and predict test_df.
    Returns models_info, test predictions per family/loss (raw) for cal and test,
    and calibrators."""
    i_fit, i_val, i_cal, split_info = make_train_splits(train_df, SEED + seed_off)
    Xtr = feature_matrix(train_df)
    ytr = train_df["y"].to_numpy(float)
    off_tr = logit(train_df["fair"].to_numpy(float))
    ask_tr = np.clip(train_df["ask"].to_numpy(float), 0.01, 0.995)
    # side-specific cost for EV surrogate
    c_tr = ask_tr + fee_taker(ask_tr)
    anchor_tr = np.clip(train_df["fair"].to_numpy(float), 1e-6, 1.0 - 1e-6)

    Xtest = feature_matrix(test_df)
    ytest = test_df["y"].to_numpy(float)
    off_test = logit(test_df["fair"].to_numpy(float))

    Xfit, yfit, off_fit, c_fit = Xtr[i_fit], ytr[i_fit], off_tr[i_fit], c_tr[i_fit]
    Xval, yval, off_val, c_val = Xtr[i_val], ytr[i_val], off_tr[i_val], c_tr[i_val]
    Xcal, ycal, off_cal, c_cal = Xtr[i_cal], ytr[i_cal], off_tr[i_cal], c_tr[i_cal]
    ask_fit, ask_val, anchor_fit, anchor_val = ask_tr[i_fit], ask_tr[i_val], anchor_tr[i_fit], anchor_tr[i_val]

    log(f"{tag}: split fit={len(i_fit)} val={len(i_val)} cal={len(i_cal)} test={len(test_df)}")
    models_info = {}
    cal_preds = {}
    test_preds = {}
    for fam in FAMILIES:
        for loss in LOSSES:
            key = f"{fam}|{loss}"
            t0 = time.time()
            model, _ = fit_model(
                fam, loss, Xfit, yfit, off_fit, c_fit, Xval, yval, off_val, c_val,
                ask_fit, anchor_fit, ask_val, anchor_val, stable_seed(f"{tag}_{key}", seed_off))
            p_cal = predict_model(fam, model, Xcal, off_cal)
            p_test = predict_model(fam, model, Xtest, off_test)
            cals = fit_calibrators(p_cal, ycal)
            cal_preds[key] = {"p_cal": p_cal, "y_cal": ycal, "cals": cals}
            test_preds[key] = p_test
            info = {"family": fam, "loss": loss, "fit_seconds": float(time.time() - t0)}
            if isinstance(model, dict):
                for c in ["rounds", "best_epoch", "val_loss", "weighted_surrogate", "alpha"]:
                    if c in model:
                        info[c] = safe(model[c])
            models_info[key] = info
            log(f"{tag} trained {key} in {time.time()-t0:.1f}s")
    return models_info, split_info, cal_preds, test_preds, ytest, off_test


def evaluate_fold(fold, legs_all, params, boot_seed_off, tests_primary):
    fn = fold["name"]
    tr_seasons = fold["train"]
    te_season = fold["test"]
    sub = legs_all[legs_all["season"].isin(tr_seasons + [te_season])].copy()
    feats = add_structural_features(sub, params)
    train_df = feats[feats["season"].isin(tr_seasons)].copy()
    test_df = feats[feats["season"] == te_season].copy()
    assert len(train_df) > 0 and len(test_df) > 0
    assert str(train_df["date"].max()) < str(test_df["date"].min()), f"{fn} chronology fail"
    assert len(set(train_df["gid"]) & set(test_df["gid"])) == 0, f"{fn} gid overlap"
    assert len(set(train_df["date"]) & set(test_df["date"])) == 0, f"{fn} date overlap"
    log(f"{fn}: train={len(train_df)} ({train_df['date'].min()}..{train_df['date'].max()}) "
        f"test={len(test_df)} ({test_df['date'].min()}..{test_df['date'].max()})")

    models_info, split_info, cal_preds, test_preds, ytest, off_test = run_models_for_split(
        train_df, test_df, fn, boot_seed_off)
    p_market = test_df["fair"].to_numpy(float)
    ask = np.clip(test_df["ask"].to_numpy(float), 0.01, 0.995)
    bid = np.clip(2.0 * p_market - ask, 0.01, 0.99)
    bid = np.minimum(bid, np.maximum(0.01, ask - 0.01))
    y = ytest.astype(float)

    boot_gid = FoldBoot(test_df["gid"].astype(str).to_numpy(), SEED + boot_seed_off + 11)
    boot_date = FoldBoot(test_df["date"].astype(str).to_numpy(), SEED + boot_seed_off + 23)
    masks = slice_masks(test_df)

    metrics_all = {}
    roi_all_res = {}
    preds_store = {}
    for fam in FAMILIES:
        for loss in LOSSES:
            key = f"{fam}|{loss}"
            p_test_raw = test_preds[key]
            cals = cal_preds[key]["cals"]
            p_by_cal = apply_calibrators(cals, p_test_raw)
            for cal_name in CALIBRATORS:
                v = f"{key}|{cal_name}"
                p = p_by_cal[cal_name]
                preds_store[v] = p.astype(np.float32)
                mres = eval_score_slice2(y, p, p_market, boot_gid, boot_date, masks)
                metrics_all[v] = mres
                # primary tests for scores
                for sl in SLICES:
                    if mres[sl]["n"] == 0:
                        continue
                    for metric, ptag, citag in [
                        ("dBrier", "dBrier_p", "dBrier_ci"),
                        ("dLogLoss", "dLogLoss_p", "dLogLoss_ci"),
                    ]:
                        for cl, pcol, ccol in [("gid", ptag + "_gid", citag + "_gid"),
                                               ("date", ptag + "_date", citag + "_date")]:
                            test_id = f"{fn}|{v}|{sl}|{metric}|{cl}"
                            tests_primary.append({
                                "test": test_id, "fold": fn, "variant": v, "slice": sl,
                                "metric": metric, "cluster": cl,
                                "estimate": safe(mres[sl][metric]),
                                "ci95": mres[sl][ccol],
                                "p_raw": safe(mres[sl][pcol]),
                            })
                # ROI per fee (ALL rows)
                for fee_name in FEES:
                    if fee_name == "taker":
                        cost_full = ask + fee_taker(ask)
                        trade_full = p > cost_full
                    else:
                        price = np.clip(bid + 0.01, 0.01, 0.99)
                        cost_full = price + fee_maker(price)
                        trade_full = p > cost_full
                    profit_full = y - cost_full
                    r_g = boot_roi_for_cluster(boot_gid, masks["ALL"], cost_full, profit_full, trade_full)
                    r_d = boot_roi_for_cluster(boot_date, masks["ALL"], cost_full, profit_full, trade_full)
                    roi_all_res[v + f"|{fee_name}"] = {
                        "fee": fee_name, "n_traded": r_g["n_traded"],
                        "roi": r_g["roi"],
                        "ci_gid": r_g["ci95"], "ci_date": r_d["ci95"],
                        "p_gid_le0": r_g["p_le0"], "p_date_le0": r_d["p_le0"],
                        "n_gid_clusters": r_g.get("n_clusters"),
                        "n_date_clusters": r_d.get("n_clusters"),
                    }

    # frozen evaluator + blind recompute on primary model variant
    primary_v = "lgbm_monotone|bce|raw"
    primary_p = preds_store[primary_v]
    WORK.mkdir(exist_ok=True)
    tmp_pred = WORK / f"{STEM}_{fn}_preds.csv"
    tmp_df = pd.DataFrame({
        "outcome": y.astype(int),
        "date": test_df["date"].astype(str).to_numpy(),
        "gid": test_df["gid"].astype(str).to_numpy(),
        "p_market": np.clip(p_market, 1e-6, 1.0 - 1e-6),
        "p_model": np.clip(primary_p.astype(float), 1e-6, 1.0 - 1e-6),
        "split": "test",
    })
    tmp_df.to_csv(tmp_pred, index=False)
    out_eval = WORK / f"{STEM}_{fn}_frozen_eval.json"
    cmd = [sys.executable, str(HERE / "frozen_evaluator.py"), "eval",
           "--preds", str(tmp_pred), "--study-id", STUDY,
           "--variant-id", f"{fn}_lgbm_monotone_bce_raw",
           "--family", "fbq382_market_anchored_residual_coach_blowout_mixture",
           "--status", "discard", "--stake", "dollar", "--bootstrap", str(B),
           "--out", str(out_eval)]
    pe = subprocess.run(cmd, cwd=str(HERE), capture_output=True, text=True)
    claim_path = WORK / f"{STEM}_{fn}_claim.json"
    claim = {
        "n": int(len(tmp_df)),
        "hit_rate": float(y.mean()),
        "brier": float(np.mean((np.clip(primary_p, 1e-6, 1 - 1e-6) - y) ** 2)),
        "log_loss": float(-np.mean(y * np.log(np.clip(primary_p, 1e-6, 1 - 1e-6)) +
                                   (1 - y) * np.log(1 - np.clip(primary_p, 1e-6, 1 - 1e-6)))),
    }
    claim_path.write_text(json.dumps(claim, indent=2))
    out_blind = WORK / f"{STEM}_{fn}_blind.json"
    pb = subprocess.run([sys.executable, str(HERE / "blind_recompute.py"),
                         "--preds", str(tmp_pred), "--claimed", str(claim_path),
                         "--tol", "0.005", "--min-n", "50", "--stake", "dollar", "--json"],
                        cwd=str(HERE), capture_output=True, text=True)
    try:
        blind_json = json.loads(pb.stdout)
    except Exception:
        blind_json = {"raw_stdout": pb.stdout[:1000], "raw_stderr": pb.stderr[:500],
                      "rc": pb.returncode}
    out_blind.write_text(json.dumps(clean(blind_json), indent=2))
    try:
        tmp_pred.unlink()
    except Exception:
        pass
    frozen_summary = {
        "frozen_eval_rc": pe.returncode,
        "blind_rc": pb.returncode,
        "blind_result": blind_json.get("result"),
        "blind_blocks": blind_json.get("blocks"),
        "eval_json": f"fbq382_work/{out_eval.name}",
        "blind_json": f"fbq382_work/{out_blind.name}",
    }
    log(f"{fn}: frozen eval rc={pe.returncode} blind rc={pb.returncode} "
        f"result={blind_json.get('result')} blocks={blind_json.get('blocks')}")
    if pe.returncode != 0:
        log("  frozen stderr:", pe.stderr[:300])
    if pb.returncode != 0:
        log("  blind stdout:", pb.stdout[:400])

    fold_res = {
        "fold": fn, "train_seasons": tr_seasons, "test_season": te_season,
        "n_train": int(len(train_df)), "n_test": int(len(test_df)),
        "n_test_games": int(test_df["gid"].nunique()),
        "n_test_dates": int(test_df["date"].nunique()),
        "train_date_min": str(train_df["date"].min()),
        "train_date_max": str(train_df["date"].max()),
        "test_date_min": str(test_df["date"].min()),
        "test_date_max": str(test_df["date"].max()),
        "gid_overlap": 0, "date_overlap": 0,
        "split_info": split_info,
        "models": models_info,
        "metrics": metrics_all,
        "roi": roi_all_res,
        "frozen_evaluator_and_blind": frozen_summary,
    }
    return fold_res, preds_store


def evaluate_f3(f3_df, params_all, hist_all, tests_roi):
    log("preparing F3 features")
    if len(f3_df) == 0:
        return {"n_legs_liquid": 0, "models": {}, "roi_tests": []}, {}
    f3_feats = add_structural_features(f3_df, params_all)
    # training historical rows with params_all features
    hist_feats = add_structural_features(hist_all, params_all)
    train_df = hist_feats.copy()
    test_df = f3_feats.copy()
    assert str(train_df["date"].max()) < str(test_df["date"].min())
    models_info, split_info, cal_preds, test_preds, ytest, off_test = run_models_for_split(
        train_df, test_df, "F3", 9000)
    y = ytest.astype(float)
    p_market = np.clip(test_df["fair"].to_numpy(float), 1e-6, 1.0 - 1e-6)
    ask = np.clip(test_df["ask"].to_numpy(float), 0.01, 0.995)
    bid = np.clip(test_df["bid"].to_numpy(float), 0.01, 0.99)
    bid = np.minimum(bid, np.maximum(0.01, ask - 0.01))
    boot_gid = FoldBoot(test_df["gid"].astype(str).to_numpy(), SEED + 9101)
    boot_date = FoldBoot(test_df["date"].astype(str).to_numpy(), SEED + 9102)
    metrics = {}
    roi_res = {}
    for fam in FAMILIES:
        for loss in LOSSES:
            key = f"{fam}|{loss}"
            cals = cal_preds[key]["cals"]
            p_by_cal = apply_calibrators(cals, test_preds[key])
            for cal_name in CALIBRATORS:
                v = f"{key}|{cal_name}"
                p = p_by_cal[cal_name]
                db = (p - y) ** 2 - (p_market - y) ** 2
                dl = (-(y * np.log(p) + (1 - y) * np.log(1 - p))) - \
                     (-(y * np.log(p_market) + (1 - y) * np.log(1 - p_market)))
                metrics[v] = {
                    "n": int(len(y)),
                    "brier_model": float(np.mean((p - y) ** 2)),
                    "brier_market": float(np.mean((p_market - y) ** 2)),
                    "log_loss_model": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
                    "log_loss_market": float(-np.mean(y * np.log(p_market) + (1 - y) * np.log(1 - p_market))),
                    "dBrier": float(db.mean()),
                    "dLogLoss": float(dl.mean()),
                }
                for fee_name in FEES:
                    if fee_name == "taker":
                        cost = ask + fee_taker(ask)
                        trade = p > cost
                    else:
                        price = np.clip(bid + 0.01, 0.01, 0.99)
                        cost = price + fee_maker(price)
                        trade = p > cost
                    profit = y - cost
                    r_g = boot_roi_for_cluster(boot_gid, np.ones(len(y), bool), cost, profit, trade)
                    r_d = boot_roi_for_cluster(boot_date, np.ones(len(y), bool), cost, profit, trade)
                    roi_res[v + f"|{fee_name}"] = {
                        "fee": fee_name, "n_traded": r_g["n_traded"], "roi": r_g["roi"],
                        "ci_gid": r_g["ci95"], "ci_date": r_d["ci95"],
                        "p_gid_le0": r_g["p_le0"], "p_date_le0": r_d["p_le0"],
                        "n_gid_clusters": r_g.get("n_clusters"),
                        "n_date_clusters": r_d.get("n_clusters"),
                        "n_dates_selected": int(test_df.loc[trade, "date"].nunique()) if trade.any() else 0,
                        "n_games_selected": int(test_df.loc[trade, "gid"].nunique()) if trade.any() else 0,
                    }
                    tests_roi.append({
                        "test": f"F3|{v}|{fee_name}|roi|gid", "fold": "F3",
                        "variant": v, "fee": fee_name, "cluster": "gid",
                        "estimate": r_g["roi"], "ci95": r_g["ci95"],
                        "p_raw": r_g["p_le0"], "n_traded": r_g["n_traded"],
                    })
                    tests_roi.append({
                        "test": f"F3|{v}|{fee_name}|roi|date", "fold": "F3",
                        "variant": v, "fee": fee_name, "cluster": "date",
                        "estimate": r_d["roi"], "ci95": r_d["ci95"],
                        "p_raw": r_d["p_le0"], "n_traded": r_d["n_traded"],
                    })
    out = {
        "n_legs_liquid": int(len(f3_df)),
        "n_legs_predictable": int(len(test_df)),
        "n_dates": int(test_df["date"].nunique()),
        "n_games": int(test_df["gid"].nunique()),
        "date_counts": {str(k): int(v) for k, v in test_df["date"].value_counts().items()},
        "spread_max_filter": SPREAD_MAX,
        "fee_formula": "ceil(0.07*p*(1-p)*100)/100 taker; ceil(0.0175*p*(1-p)*100)/100 maker",
        "split_info": split_info,
        "models": models_info,
        "metrics": metrics,
        "roi": roi_res,
        "note": "Dec-2026 real Kalshi panel settled from data/raw/nba_box; DNP excluded, non-live, "
                "spread<=0.05, single-stat NBA legs; all selected legs fall on one date so the "
                "date-cluster CI is degenerate and the game-cluster CI is primary.",
    }
    return out, roi_res


# ---------------------------------------------------------------------------
# Report + MASTER summary
# ---------------------------------------------------------------------------
def fmt(x, nd=5):
    if x is None:
        return "None"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "None"
    return f"{v:+.{nd}f}" if v < 0 or v > 0 else f"{0:.{nd}f}"


def write_report(out):
    L = []
    A = L.append
    A("# FBQ-382: Market-Anchored Residual Coach-Rotation Blowout-Mixture Model\n")
    A(f"- **Verdict:** **{out['verdict']}** (EDGE={out['edge']}, DEPLOYABLE_FIX={out['deployable_fix']})")
    A(f"- **Generated:** {out['generated_at']}")
    A(f"- **Design:** residual-over-market-logit models anchored on B1 with fixed offset logit(B1), "
      "4 ML families (`logistic_l2`, `lgbm_monotone`, `catboost_oblivious`, `mlp_residual`), "
      "2 losses (`bce`, `asym_ev`), and post-hoc calibrators `raw`/`beta`/`venn`. "
      "F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; "
      "F3 zero-refit Dec-2026 real Kalshi asks. Nov 28-29 excluded; no gid/date overlap.\n")
    da = out["data_audit"]
    A("## 1. Data & coverage audit\n")
    A(f"- Historical NBA legs: rows={da['hist_rows']}, seasons={da['hist_seasons']}, "
      f"gids={da['hist_gids']}, dates={da['hist_dates']} ({da['hist_date_min']}..{da['hist_date_max']}), "
      f"base match frac={da['base_match_frac']:.4f}.")
    A(f"- Structural inputs: `fs_parlay_legs.parquet`, `fs_nba_base.parquet`, "
      "`data/nba_factors/player_features.pkl`, `data/nba_factors/team_games.pkl`; "
      "coach identity remains the franchise-team proxy from FBQ-363 (no coach id field locally).")
    A(f"- F3 Dec-2026 real Kalshi panel: n_liquid={da['f3']['n_legs_liquid']}, "
      f"n_predictable={da['f3'].get('n_legs_predictable')}, dates={da['f3'].get('date_counts')}, "
      f"games={da['f3'].get('n_games')}; DNP excluded, live excluded, spread<=0.05, "
      "exact ceil fee applied.\n")
    A("## 2. Structural parameters and model features\n")
    for fn, sp in out["structural_params"].items():
        A(f"- **{fn}** train={sp['train_seasons']}: beta_ot={np.round(sp['beta_ot'],3).tolist()}, "
          f"beta_blow={np.round(sp['beta_blow'],3).tolist()}, s_star_league={sp['s_star_league']:.2f}, "
          f"c_start={sp['c_start']:.3f}, c_bench={sp['c_bench']:.3f}, "
          f"blow_rate_train={sp['blow_rate_train']:.3f}, ot_rate_train={sp['ot_rate_train']:.3f}.")
    A(f"- Features ({len(out['features'])}): `{', '.join(out['features'])}`; "
      "monotone constraints in LightGBM: +1 on `delta_mix_side`, `starter_x_delta_mix`, `tail_z_side`. "
      "`delta_mix = logit(P_MIX)-logit(P_RA)` is oriented to the leg side; "
      "`alt_rung_z = (line - prior_stat_mean)/prior_stat_sd`. "
      "Loss pillar `asym_ev`: asymmetric high-confidence false-positive tail-miss BCE weight "
      f"(ramp p0={TAIL_P0}, width={TAIL_WIDTH}, max 3x) plus direct fee-adjusted EV surrogate "
      f"{EV_COEF}*p*(cost-y); CatBoost uses a matching payoff-sensitivity weighted BCE surrogate.\n")
    A("## 3. Out-of-sample vs market B1 (all rows)\n")
    A("| Fold | Variant | n | dBrier | dBrier gid CI95 | dBrier date CI95 | dLogLoss | dLogLoss gid CI95 | dLogLoss date CI95 |")
    A("|---|---|---:|---:|---|---|---:|---|---|")
    for fn in ["F1", "F2"]:
        fr = out["fold_results"][fn]
        for v in sorted(fr["metrics"].keys()):
            m = fr["metrics"][v]["ALL"]
            A(f"| {fn} | {v} | {m['n']} | {fmt(m['dBrier'],6)} | "
              f"[{fmt(m['dBrier_ci_gid'][0],6)}, {fmt(m['dBrier_ci_gid'][1],6)}] | "
              f"[{fmt(m['dBrier_ci_date'][0],6)}, {fmt(m['dBrier_ci_date'][1],6)}] | "
              f"{fmt(m['dLogLoss'],6)} | "
              f"[{fmt(m['dLogLoss_ci_gid'][0],6)}, {fmt(m['dLogLoss_ci_gid'][1],6)}] | "
              f"[{fmt(m['dLogLoss_ci_date'][0],6)}, {fmt(m['dLogLoss_ci_date'][1],6)}] |")
    A("")
    A("### 3a. Pre-registered subgroup: High-Spread Starters (|spread| >= 9.5, starter_flag=1)\n")
    A("| Fold | Variant | n | dBrier | dBrier gid CI95 | dBrier date CI95 | dLogLoss | dLogLoss gid CI95 | dLogLoss date CI95 |")
    A("|---|---|---:|---:|---|---|---:|---|---|")
    for fn in ["F1", "F2"]:
        fr = out["fold_results"][fn]
        for v in sorted(fr["metrics"].keys()):
            m = fr["metrics"][v].get("HIGH_SPREAD_STARTERS", {"n": 0})
            if m.get("n", 0) == 0:
                continue
            A(f"| {fn} | {v} | {m['n']} | {fmt(m['dBrier'],6)} | "
              f"[{fmt(m['dBrier_ci_gid'][0],6)}, {fmt(m['dBrier_ci_gid'][1],6)}] | "
              f"[{fmt(m['dBrier_ci_date'][0],6)}, {fmt(m['dBrier_ci_date'][1],6)}] | "
              f"{fmt(m['dLogLoss'],6)} | "
              f"[{fmt(m['dLogLoss_ci_gid'][0],6)}, {fmt(m['dLogLoss_ci_gid'][1],6)}] | "
              f"[{fmt(m['dLogLoss_ci_date'][0],6)}, {fmt(m['dLogLoss_ci_date'][1],6)}] |")
    A("")
    A("### 3b. Pre-registered subgroup: Alt-Line Rungs (alt_dist > 0)\n")
    A("| Fold | Variant | n | dBrier | dBrier gid CI95 | dBrier date CI95 | dLogLoss | dLogLoss gid CI95 | dLogLoss date CI95 |")
    A("|---|---|---:|---:|---|---|---:|---|---|")
    for fn in ["F1", "F2"]:
        fr = out["fold_results"][fn]
        for v in sorted(fr["metrics"].keys()):
            m = fr["metrics"][v].get("ALT_RUNGS", {"n": 0})
            if m.get("n", 0) == 0:
                continue
            A(f"| {fn} | {v} | {m['n']} | {fmt(m['dBrier'],6)} | "
              f"[{fmt(m['dBrier_ci_gid'][0],6)}, {fmt(m['dBrier_ci_gid'][1],6)}] | "
              f"[{fmt(m['dBrier_ci_date'][0],6)}, {fmt(m['dBrier_ci_date'][1],6)}] | "
              f"{fmt(m['dLogLoss'],6)} | "
              f"[{fmt(m['dLogLoss_ci_gid'][0],6)}, {fmt(m['dLogLoss_ci_gid'][1],6)}] | "
              f"[{fmt(m['dLogLoss_ci_date'][0],6)}, {fmt(m['dLogLoss_ci_date'][1],6)}] |")
    A("")
    A("## 4. Multiplicity (BH and Holm)\n")
    pm = out["primary_multiplicity"]
    rm = out["roi_multiplicity"]
    A(f"- Primary B1-beat family: m={pm['family_size']}, BH q<=0.05={pm['bh_q_le_05']}, "
      f"Holm p<=0.05={pm['holm_q_le_05']}, min BH q={pm['min_bh_q']}, min Holm p={pm['min_holm_p']}.")
    A(f"- Secondary ROI family: m={rm['family_size']}, BH q<=0.05={rm['bh_q_le_05']}, "
      f"Holm p<=0.05={rm['holm_q_le_05']}, min BH q={rm['min_bh_q']}, min Holm p={rm['min_holm_p']}.")
    A("- Gate deployable candidates (BH q<=0.05 in all 4 cluster/metric cells both folds): "
      f"{out['gates'].get('deployable_variants', [])}\n")
    A("## 5. Historical post-fee ROI (proxy ask/bid; F1/F2)\n")
    A("| Fold | Variant | Fee | n traded | ROI | gid CI95 | date CI95 |")
    A("|---|---|---|---:|---:|---|---|")
    for fn in ["F1", "F2"]:
        fr = out["fold_results"][fn]
        for rk in sorted(fr["roi"].keys()):
            if rk.endswith("|venn|taker") or rk.endswith("|raw|taker"):
                r = fr["roi"][rk]
                A(f"| {fn} | {rk} | {r['fee']} | {r['n_traded']} | {fmt(r['roi'],5)} | "
                  f"[{fmt(r['ci_gid'][0],5)}, {fmt(r['ci_gid'][1],5)}] | "
                  f"[{fmt(r['ci_date'][0],5)}, {fmt(r['ci_date'][1],5)}] |")
    A("")
    A("## 6. Zero-refit Dec-2026 real Kalshi ceiling-fee check (F3)\n")
    f3 = out["f3"]
    A(f"- n={f3['n_legs_liquid']}, dates={f3.get('date_counts')}, games={f3.get('n_games')}; "
      "settled from `data/raw/nba_box`, DNP excluded, non-live, spread<=0.05; "
      "B1 for F3 is the ask/bid midpoint; ROI uses real ask (taker) or bid+1c (maker) "
      "with exact ceil fees.")
    A("| Variant | Brier model | Brier market | dBrier | Taker ROI | n traded | Maker ROI | n traded |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|")
    for v in sorted(f3["metrics"].keys()):
        m = f3["metrics"][v]
        rt = f3["roi"].get(v + "|taker", {})
        rm2 = f3["roi"].get(v + "|maker", {})
        A(f"| {v} | {m['brier_model']:.5f} | {m['brier_market']:.5f} | {fmt(m['dBrier'],6)} | "
          f"{fmt(rt.get('roi'),5)} | {rt.get('n_traded')} | {fmt(rm2.get('roi'),5)} | {rm2.get('n_traded')} |")
    A("")
    A("## 7. Frozen evaluator / blind recompute\n")
    for fn in ["F1", "F2"]:
        fs = out["fold_results"][fn]["frozen_evaluator_and_blind"]
        A(f"- {fn}: frozen_eval_rc={fs['frozen_eval_rc']}, blind_rc={fs['blind_rc']}, "
          f"blind_result={fs['blind_result']}, blocks={fs['blind_blocks']}; "
          f"`{fs['eval_json']}`, `{fs['blind_json']}`.")
    A("")
    A("## 8. Pass/fail gate\n")
    A(f"- DEPLOYABLE FIX (any model beats B1 on Brier AND log-loss both F1/F2, gid+date CIs<0, BH q<=0.05): "
      f"{out['deployable_fix']}")
    A(f"- EDGE (deployable + positive real-ask taker/maker ROI with clustered CI>0 replicated F1/F2 and "
      f"non-negative Dec-2026): {out['edge']}")
    A(f"- **Verdict: {out['verdict']}** (EDGE={out['edge']}, DEPLOYABLE_FIX={out['deployable_fix']}).\n")
    A("## 9. Limitations\n")
    for lim in out["limitations"]:
        A(f"- {lim}")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))


def append_master(out):
    try:
        txt = open(MASTER).read() if os.path.exists(MASTER) else ""
    except Exception:
        txt = ""
    if "## FBQ-382 verified summary" in txt:
        log("MASTER_FINDINGS already contains FBQ-382 summary; skipping append")
        return
    f1v, f2v = out["best_summary"]["F1"], out["best_summary"]["F2"]
    pm, rm = out["primary_multiplicity"], out["roi_multiplicity"]
    f3 = out["f3"]
    lines = [
        "",
        "## FBQ-382 verified summary (2026-12-23)",
        f"1. **Verdict: {out['verdict']}** (EDGE={out['edge']}, DEPLOYABLE_FIX={out['deployable_fix']}); "
        "market-anchored residual logit(B1)+delta_MIX across 4 ML families x 2 losses x 3 calibrators, "
        "F1 2023-24->2024-25, F2 2023-24..2024-25->2025-26, zero gid/date overlap, Nov 28-29 excluded, "
        f"B={out['B']} gid+date clustered bootstrap, BH+Holm over {pm['family_size']} primary tests "
        f"and {rm['family_size']} ROI tests.",
        f"2. **Best overall OOS vs B1 (point):** F1 {f1v['variant']} n={f1v['n']} "
        f"dBrier={f1v['dBrier']:+.6f} gidCI={f1v['dBrier_ci_gid']} dateCI={f1v['dBrier_ci_date']} "
        f"dLogLoss={f1v['dLogLoss']:+.6f} gidCI={f1v['dLogLoss_ci_gid']} dateCI={f1v['dLogLoss_ci_date']}; "
        f"F2 {f2v['variant']} n={f2v['n']} dBrier={f2v['dBrier']:+.6f} gidCI={f2v['dBrier_ci_gid']} "
        f"dateCI={f2v['dBrier_ci_date']} dLogLoss={f2v['dLogLoss']:+.6f} "
        f"gidCI={f2v['dLogLoss_ci_gid']} dateCI={f2v['dLogLoss_ci_date']}.",
        f"3. **Multiplicity:** primary BH q<=0.05={pm['bh_q_le_05']}/{pm['family_size']} "
        f"Holm p<=0.05={pm['holm_q_le_05']}, min BH q={pm['min_bh_q']}, min Holm p={pm['min_holm_p']}; "
        f"ROI family BH q<=0.05={rm['bh_q_le_05']}/{rm['family_size']} Holm={rm['holm_q_le_05']}, "
        f"min BH q={rm['min_bh_q']}.",
        f"4. **F3 Dec-2026 real Kalshi (zero-refit):** n={f3['n_legs_liquid']} "
        f"dates={f3.get('date_counts')}, games={f3.get('n_games')}, exact ceil fees, "
        f"taker/maker ROI for primary variant `{out['best_summary']['F3_variant']}` = "
        f"{out['best_summary']['F3_roi']}; date CI degenerate (single date), game CI primary.",
        f"5. **Artifacts:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, `fbq382_work/` compact frozen-evaluator/"
        "blind JSONs; read-only parquet/pickle/JSONL inputs (no SQLite opened), no raw prediction dumps "
        "retained, no bets/APIs/secrets/live processes, no git push.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n".join(lines) + "\n")
    log("appended 5-line summary to MASTER_FINDINGS.md")


def main():
    WORK.mkdir(exist_ok=True)
    legs_all, base, pf, tg, base_match_frac = prepare_historical()
    f3_prepared = prepare_f3(base, pf, tg)

    # Fit structural params per fold
    params_fold = {}
    structural_summary = {}
    for fold in FOLDS:
        log(f"fitting FBQ-363 structural params for {fold['name']} train={fold['train']}")
        p = f363.fit_structure(fold["train"], base, pf, tg)
        params_fold[fold["name"]] = p
        structural_summary[fold["name"]] = {
            "train_seasons": p["train_seasons"],
            "beta_ot": p["beta_ot"], "beta_blow": p["beta_blow"],
            "s_star_league": p["s_star_league"],
            "c_start": p["c_start"], "c_bench": p["c_bench"],
            "blow_rate_train": p["blow_rate_train"],
            "ot_rate_train": p["ot_rate_train"],
            "n_train_team_games": p["n_train_team_games"],
            "n_train_player_games": p["n_train_player_games"],
        }
    log("fitting FBQ-363 structural params for F3 (all seasons)")
    params_all = f363.fit_structure(["2023-24", "2024-25", "2025-26"], base, pf, tg)
    structural_summary["F3"] = {
        "train_seasons": params_all["train_seasons"],
        "beta_ot": params_all["beta_ot"], "beta_blow": params_all["beta_blow"],
        "s_star_league": params_all["s_star_league"],
        "c_start": params_all["c_start"], "c_bench": params_all["c_bench"],
        "blow_rate_train": params_all["blow_rate_train"],
        "ot_rate_train": params_all["ot_rate_train"],
        "n_train_team_games": params_all["n_train_team_games"],
        "n_train_player_games": params_all["n_train_player_games"],
    }

    tests_primary = []
    tests_roi = []
    fold_results = {}
    preds_by_fold = {}
    for fi, fold in enumerate(FOLDS):
        fr, preds_store = evaluate_fold(fold, legs_all, params_fold[fold["name"]],
                                        fi * 1000 + 1, tests_primary)
        fold_results[fold["name"]] = fr
        preds_by_fold[fold["name"]] = preds_store
        # ROI tests for fold (we need cluster p-values from fold roi records)
        for v in sorted(fr["metrics"].keys()):
            for fee_name in FEES:
                r = fr["roi"][v + f"|{fee_name}"]
                for cl, pkey, ckey in [("gid", "p_gid_le0", "ci_gid"),
                                       ("date", "p_date_le0", "ci_date")]:
                    tests_roi.append({
                        "test": f"{fold['name']}|{v}|{fee_name}|roi|{cl}",
                        "fold": fold["name"], "variant": v, "fee": fee_name,
                        "cluster": cl, "estimate": r["roi"], "ci95": r[ckey],
                        "p_raw": r[pkey], "n_traded": r["n_traded"],
                    })
        gc.collect()

    # F3
    f3_res, f3_roi = evaluate_f3(f3_prepared, params_all, legs_all, tests_roi)

    # multiplicity primary
    q_primary, h_primary = bh_holm([t["p_raw"] for t in tests_primary])
    for i, t in enumerate(tests_primary):
        t["p_bh"] = safe(q_primary[i])
        t["p_holm"] = safe(h_primary[i])
    pm = {
        "family_size": len(tests_primary),
        "bh_q_le_05": int(sum(1 for t in tests_primary if t.get("p_bh") is not None and t["p_bh"] <= 0.05)),
        "holm_q_le_05": int(sum(1 for t in tests_primary if t.get("p_holm") is not None and t["p_holm"] <= 0.05)),
        "min_bh_q": safe(min([t["p_bh"] for t in tests_primary if t.get("p_bh") is not None], default=None)),
        "min_holm_p": safe(min([t["p_holm"] for t in tests_primary if t.get("p_holm") is not None], default=None)),
        "tests": tests_primary,
    }
    q_roi, h_roi = bh_holm([t["p_raw"] for t in tests_roi])
    for i, t in enumerate(tests_roi):
        t["p_bh"] = safe(q_roi[i])
        t["p_holm"] = safe(h_roi[i])
    rm = {
        "family_size": len(tests_roi),
        "bh_q_le_05": int(sum(1 for t in tests_roi if t.get("p_bh") is not None and t["p_bh"] <= 0.05)),
        "holm_q_le_05": int(sum(1 for t in tests_roi if t.get("p_holm") is not None and t["p_holm"] <= 0.05)),
        "min_bh_q": safe(min([t["p_bh"] for t in tests_roi if t.get("p_bh") is not None], default=None)),
        "min_holm_p": safe(min([t["p_holm"] for t in tests_roi if t.get("p_holm") is not None], default=None)),
        "tests": tests_roi,
    }
    prim_lookup = {t["test"]: t for t in tests_primary}
    roi_lookup = {t["test"]: t for t in tests_roi}

    # Gate: deployable fix
    variants = [f"{fam}|{loss}|{cal}" for fam in FAMILIES for loss in LOSSES for cal in CALIBRATORS]
    deployable_variants = []
    for v in variants:
        ok = True
        for fn in ["F1", "F2"]:
            for metric in ["dBrier", "dLogLoss"]:
                for cl in ["gid", "date"]:
                    tid = f"{fn}|{v}|ALL|{metric}|{cl}"
                    t = prim_lookup.get(tid)
                    if t is None or t["estimate"] is None or t["ci95"][0] is None:
                        ok = False
                        break
                    if not (t["estimate"] < 0 and t["ci95"][1] < 0 and
                            t.get("p_bh") is not None and t["p_bh"] <= 0.05):
                        ok = False
                        break
                if not ok:
                    break
            if not ok:
                break
        if ok:
            deployable_variants.append(v)
    deployable = bool(len(deployable_variants) > 0)

    # Gate: edge
    edge = False
    edge_detail = []
    for v in deployable_variants:
        for fee_name in FEES:
            ok = True
            det = {"variant": v, "fee": fee_name, "folds": {}}
            for fn in ["F1", "F2"]:
                r = fold_results[fn]["roi"][v + f"|{fee_name}"]
                det["folds"][fn] = {"roi": r["roi"], "ci_gid": r["ci_gid"],
                                    "ci_date": r["ci_date"], "n_traded": r["n_traded"]}
                if not (r["roi"] is not None and r["roi"] > 0 and
                        r["ci_gid"][0] is not None and r["ci_gid"][0] > 0 and
                        r["ci_date"][0] is not None and r["ci_date"][0] > 0 and
                        r["n_traded"] >= 50):
                    ok = False
            r3 = f3_res.get("roi", {}).get(v + f"|{fee_name}", {})
            det["F3"] = {"roi": r3.get("roi"), "ci_gid": r3.get("ci_gid"),
                         "ci_date": r3.get("ci_date"), "n_traded": r3.get("n_traded")}
            if not (r3.get("roi") is not None and r3.get("roi") >= 0 and r3.get("n_traded", 0) > 0):
                ok = False
            det["pass"] = bool(ok)
            edge_detail.append(det)
            if ok:
                edge = True
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")

    # best summary rows by overall F1/F2 average dBrier+dLogLoss among variants (for MASTER)
    def variant_score(fn, v):
        m = fold_results[fn]["metrics"][v]["ALL"]
        return m["dBrier"] + m["dLogLoss"]
    # best per fold independently as "best point overall" but report same variant if possible
    avg_scores = []
    for v in variants:
        s = 0.0
        for fn in ["F1", "F2"]:
            s += variant_score(fn, v)
        avg_scores.append((s, v))
    best_v = min(avg_scores, key=lambda x: x[0])[1]
    best_summary = {}
    for fn in ["F1", "F2"]:
        m = fold_results[fn]["metrics"][best_v]["ALL"]
        best_summary[fn] = {
            "variant": best_v, "n": m["n"],
            "dBrier": m["dBrier"], "dBrier_ci_gid": m["dBrier_ci_gid"],
            "dBrier_ci_date": m["dBrier_ci_date"],
            "dLogLoss": m["dLogLoss"], "dLogLoss_ci_gid": m["dLogLoss_ci_gid"],
            "dLogLoss_ci_date": m["dLogLoss_ci_date"],
        }
    f3_r_best = f3_res.get("roi", {}).get(best_v + "|taker", {})
    f3_r_best_m = f3_res.get("roi", {}).get(best_v + "|maker", {})
    best_summary["F3_variant"] = best_v
    best_summary["F3_roi"] = (f"taker={f3_r_best.get('roi')} (n={f3_r_best.get('n_traded')}) "
                              f"maker={f3_r_best_m.get('roi')} (n={f3_r_best_m.get('n_traded')})")

    out = {
        "study": STUDY,
        "title": "Market-Anchored Residual Coach-Rotation Blowout-Mixture Model across 4 ML Families",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "seed": SEED, "B": B, "verdict": verdict, "edge": bool(edge),
        "deployable_fix": bool(deployable),
        "gates": {
            "deployable_fix": bool(deployable),
            "edge": bool(edge),
            "deployable_variants": deployable_variants,
            "edge_detail": edge_detail,
            "f3_nonneg": bool(any(d.get("F3", {}).get("roi") is not None and
                                  d["F3"]["roi"] >= 0 for d in edge_detail)),
        },
        "data_audit": {
            "hist_rows": int(len(legs_all)),
            "hist_seasons": {str(k): int(v) for k, v in legs_all["season"].value_counts().items()},
            "hist_gids": int(legs_all["gid"].nunique()),
            "hist_dates": int(legs_all["date"].nunique()),
            "hist_date_min": str(legs_all["date"].min()),
            "hist_date_max": str(legs_all["date"].max()),
            "base_match_frac": float(base_match_frac),
            "excluded_dates": list(BAD_MMDD),
            "coach_proxy": "franchise team (no coach id field exists locally)",
            "f3": {
                "n_legs_liquid": f3_res.get("n_legs_liquid"),
                "n_legs_predictable": f3_res.get("n_legs_predictable"),
                "date_counts": f3_res.get("date_counts"),
                "n_games": f3_res.get("n_games"),
            },
        },
        "folds": FOLDS,
        "features": FEATURES,
        "structural_params": structural_summary,
        "fold_results": fold_results,
        "f3": f3_res,
        "primary_multiplicity": pm,
        "roi_multiplicity": rm,
        "best_summary": best_summary,
        "limitations": [
            "No coach identity column exists in local schemas; franchise team is the FBQ-363 coach proxy with shrunk per-team pull thresholds and prior team OT/blowout rates.",
            "Structural mixture parameters are fitted on each fold's training seasons only; F1 train/params use 2023-24, F2 use 2023-24..2024-25, F3 zero-refit uses all 2023-24..2025-26. Forward F3 player priors use the combined historical + 2026-27 box-game causal prior table.",
            "Historical market B1 is the no-vig consensus / translated fair probability in fs_parlay_legs.parquet; historical entry ask is a proxy/book ask (NBA translated rows may carry zero markup), so historical ROI is secondary to the F3 real-ask check.",
            "F3 Dec-2026 real Kalshi panel is limited to settled single-stat NBA legs whose game box score exists in data/raw/nba_box; all selected legs fall on one date, so the date-clustered bootstrap CI is degenerate and the game-clustered CI is the primary cluster CI.",
            "FBQ-363's PBP substitution audit uses 2025-26 PBP only; structural features here are causal box/team rotation summaries and mixture probabilities, not live substitution feeds.",
            "CatBoost uses a payoff-sensitivity weighted BCE surrogate for the asym_ev loss (fixed Logloss loss hook); logistic/LightGBM/MLP optimize the explicit asymmetric tail-miss + fee-adjusted EV surrogate. Beta and Venn-Abers calibrators are fit only on the chronological calibration split of each training fold.",
            "Calibration gate requires game- and date-clustered 95% bootstrap CIs < 0 and BH q<=0.05; Holm-adjusted p-values are reported for every test in the arrays. With B=1000 the minimum attainable one-sided bootstrap p-value is 1/(B+1)=0.000999, so across the 576-test primary family the Holm floor is 0.575 and Holm cannot reach 0.05 even for perfectly separated draws; BH q<=0.05 is the pre-registered gate stated in the protocol.",
            "Historical NBA asks in fs_parlay_legs are zero-markup (ask==fair) for translated_main_fair rows; historical maker ROI assumes fills at bid+1c with no adverse selection or fill-probability stress and is therefore optimistic. F3 uses real Kalshi bid/ask and exact ceil fees; all F3 selected legs share one date so the game-clustered CI spans zero even when the point ROI is positive.",
            "F3 real Kalshi legs lack a historical main-line reference, so alt_dist is set to 0 for all F3 legs; the F3 model uses the same 14 feature columns as F1/F2 with alt_dist=0.",
        ],
    }
    out = clean(out)
    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n")
    write_report(out)
    log(f"VERDICT={verdict} EDGE={edge} DEPLOYABLE_FIX={deployable}")
    log(f"primary tests={len(tests_primary)} BH={pm['bh_q_le_05']} Holm={pm['holm_q_le_05']} minBH={pm['min_bh_q']}")
    log(f"roi tests={len(tests_roi)} BH={rm['bh_q_le_05']} Holm={rm['holm_q_le_05']} minBH={rm['min_bh_q']}")
    log(f"best={best_v} F1 dBrier={best_summary['F1']['dBrier']} dLL={best_summary['F1']['dLogLoss']} "
        f"F2 dBrier={best_summary['F2']['dBrier']} dLL={best_summary['F2']['dLogLoss']}")

    pv = subprocess.run([sys.executable, str(HERE / "verify_study_evidence.py"), str(OUT_JSON)],
                        cwd=str(HERE), capture_output=True, text=True)
    log("verify_study_evidence rc=", pv.returncode, pv.stdout.strip()[:300])
    if pv.returncode == 0 and not SMOKE:
        append_master(out)
    else:
        if pv.returncode != 0:
            log("WARNING: verify failed; not appending MASTER_FINDINGS:", pv.stdout[:500], pv.stderr[:300])
        elif SMOKE:
            log("SMOKE run: skipped MASTER_FINDINGS append")
    log("done")


if __name__ == "__main__":
    main()
