#!/usr/bin/env python3
"""FBQ-367 (CoS-061): Possession- & Stint-Level Game-Script Monte Carlo Simulator (NBA & NHL).

Research only. Read-only inputs:
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fs_nhl_dataset.parquet
  research/freebuff_runs/fs_nhl_contracts_features.parquet
  data/nba_factors/player_features.pkl, data/nba_factors/team_games.pkl
  data/raw/nba_box/*.json (2026-27 box scores 2026-11-19..2026-12-23)
  data/real_kalshi_combos.jsonl (read-only, Dec-2026 real Kalshi ask/bid/spread legs)
No SQLite opened. No bets, no live APIs, no secrets, no git push.
All outputs inside research/freebuff_runs/.

Structural mechanism (not a tabular rolling-average GBDT, not FBQ-316):
  * NBA: 12x4-min stints x N=2,000 trajectories/game anchored to pregame spread proxy
    and pace-projected total; team margin/total random walk; Q4 blowout bench-pull rule;
    player foul-trouble hazard; role stint schedules scaled to prior minutes; per-minute
    NB2 stat rates scaled by simulated team-score/pace script factors. Simulated marginal
    prop CDFs (PTS/REB/AST/3PM) and trajectory-level joint same-game probabilities
    (teammate pairs, team spread x player prop).
  * NHL: 6x10-min stints + empty-net / OT x N=2,000 anchored to closing close_p_ml and
    close_tot (calibrated on training seasons only); player TOI stints from prior TOI,
    blowout TOI shift, NB2 goal/assist/SOG rates scaled by simulated team goals/shots;
    marginal prop CDFs (PTS/SOG/G) and joint same-game probabilities.
  * Fixed expanding folds F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26),
    plus zero-refit Dec-2026 real Kalshi ceil-fee ask check (loosely F3).
  * OOS scoring vs closing market B1 (nv_over / p_implied / market_p) and independence
    baseline for SGPs, game- and date-clustered bootstrap (B=1000), BH/Holm.
"""
from __future__ import annotations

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
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.stats import norm, nbinom

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
REPO = HERE.parent.parent
NBA_BASE = HERE / "fs_nba_base.parquet"
NHL_DATA = HERE / "fs_nhl_dataset.parquet"
NHL_CONTRACTS = HERE / "fs_nhl_contracts_features.parquet"
PF_PKL = REPO / "data/nba_factors/player_features.pkl"
TG_PKL = REPO / "data/nba_factors/team_games.pkl"
BOX_NBA = REPO / "data/raw/nba_box"
COMBO_JSONL = REPO / "data/real_kalshi_combos.jsonl"

STEM = "fbq367_trackC_possession_stint_mc_sim"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq367_work"

SEED = 3672026
B = 1000
N_SIM = int(os.environ.get("FBQ367_N", "2000"))
SMOKE = os.environ.get("FBQ367_SMOKE", "0") == "1"
TAKER = 0.07
SPREAD_MAX = 0.05
BAD_MMDD = ("11-28", "11-29")
STATS_NBA = ("pts", "reb", "ast", "tpm")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
F3_TRAIN = ["2023-24", "2024-25", "2025-26"]
K_SHRINK_RATE = 250.0
T0 = time.time()


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


def safe(x):
    try:
        x = float(x)
    except Exception:
        return None
    return x if math.isfinite(x) else None


def json_clean(o):
    if isinstance(o, dict):
        return {str(k): json_clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [json_clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return safe(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    toks = [t for t in re.sub(r"[^a-z ]", " ", s).split()
            if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)


def kalshi_fee(p, rate=TAKER):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(rate * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def logistic_fit(X, y, l2=1e-2, max_iter=80):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    beta = np.zeros(X.shape[1])
    pen = l2 * np.eye(X.shape[1])
    pen[0, 0] = 0.0
    for _ in range(max_iter):
        eta = np.clip(X @ beta, -30, 30)
        mu = expit(eta)
        w = np.clip(mu * (1 - mu), 1e-7, None)
        H = X.T @ (X * w[:, None]) + pen
        step = np.linalg.solve(H, X.T @ (y - mu) - pen @ beta)
        beta += step
        if np.max(np.abs(step)) < 1e-9:
            break
    return beta


def boot_mean_cluster(vals, clusters, seed, Bn=B, direction="negative"):
    vals = np.asarray(vals, float)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    C = len(uniq)
    if C == 0 or len(vals) == 0:
        return {"estimate": None, "ci95": [None, None], "p_bad": None, "n_clusters": 0}
    codes = np.asarray(codes, dtype=np.int64)
    sums = np.bincount(codes, weights=vals, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn)
    den = counts @ cnts
    draws = (counts @ sums) / np.maximum(den, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    if direction == "negative":
        p_bad = float((np.sum(draws >= 0) + 1) / (Bn + 1))  # one-sided H1: mean < 0
    else:
        p_bad = float((np.sum(draws <= 0) + 1) / (Bn + 1))  # one-sided H1: mean > 0
    return {"estimate": float(vals.mean()), "ci95": [float(lo), float(hi)],
            "p_bad": p_bad, "n_clusters": int(C)}


def boot_roi_cluster(hit, cost, trade, clusters, seed, Bn=B):
    hit = np.asarray(hit, float)[trade]
    cost = np.asarray(cost, float)[trade]
    n = len(hit)
    if n == 0:
        return {"n_traded": 0, "roi": None, "ci95": [None, None], "p_le0": None}
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)[trade]).astype(str), sort=False)
    C = len(uniq)
    if C < 2:
        roi = float((hit - cost).sum() / cost.sum()) if cost.sum() > 0 else None
        return {"n_traded": int(n), "roi": roi, "ci95": [roi, roi], "p_le0": None,
                "n_clusters": int(C), "note": "single_cluster_degenerate_ci"}
    num = np.bincount(codes, weights=hit - cost, minlength=C)
    den = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn)
    d = counts @ den
    draws = (counts @ num) / np.maximum(d, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0) + 1) / (Bn + 1))
    roi = float((hit - cost).sum() / cost.sum()) if cost.sum() > 0 else None
    return {"n_traded": int(n), "roi": roi, "ci95": [float(lo), float(hi)],
            "p_le0": p_le0, "n_clusters": int(C)}


def bh_holm(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else float(np.clip(v, 0, 1))
                    for v in pvals], float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([])
    order = np.argsort(p, kind="mergesort")
    q = np.empty(m)
    ranked = p[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    q[order] = np.clip(ranked, 0, 1)
    h = np.empty(m)
    vals = p[order] * (m - np.arange(m))
    vals = np.maximum.accumulate(vals)
    h[order] = np.clip(vals, 0, 1)
    return h, q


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


def eval_contracts(df, model_col, base_col="p_market", seed=0, label=""):
    y = df["y"].to_numpy(float)
    pm = np.clip(df[model_col].to_numpy(float), 1e-6, 1 - 1e-6)
    pb = np.clip(df[base_col].to_numpy(float), 1e-6, 1 - 1e-6)
    bm = float(np.mean((pm - y) ** 2))
    bb = float(np.mean((pb - y) ** 2))
    llm = float(-np.mean(y * np.log(pm) + (1 - y) * np.log(1 - pm)))
    llb = float(-np.mean(y * np.log(pb) + (1 - y) * np.log(1 - pb)))
    db = (pm - y) ** 2 - (pb - y) ** 2
    dl = (-(y * np.log(pm) + (1 - y) * np.log(1 - pm))) - (-(y * np.log(pb) + (1 - y) * np.log(1 - pb)))
    gid = df["gid"].astype(str).to_numpy()
    date = df["date"].astype(str).to_numpy()
    res = {
        "label": label,
        "n": int(len(df)),
        "n_games": int(df["gid"].nunique()),
        "n_dates": int(df["date"].nunique()),
        "hit_rate": float(y.mean()),
        "brier_model": bm, "brier_market": bb,
        "brier_skill_vs_market": float(1 - bm / bb) if bb > 0 else None,
        "log_loss_model": llm, "log_loss_market": llb,
        "dBrier": float(db.mean()), "dLogLoss": float(dl.mean()),
        "ece_model": ece_10bin(pm, y), "ece_market": ece_10bin(pb, y),
    }
    tests = []
    for tag, arr, cl in [("dBrier_gid", db, gid), ("dBrier_date", db, date),
                         ("dLogLoss_gid", dl, gid), ("dLogLoss_date", dl, date)]:
        r = boot_mean_cluster(arr, cl, seed + len(label) * 7 + len(tag) * 13)
        res[tag] = r
        tests.append({"test": f"{label}|{tag}", "estimate": r["estimate"],
                      "ci95": r["ci95"], "p": r["p_bad"], "n": len(df),
                      "n_clusters": r["n_clusters"]})
    return res, tests


def eval_joint(events, seed=0, label=""):
    """events DataFrame: gid,date,p_model,y,p_market (pair joint probabilities)."""
    if len(events) == 0:
        return None, []
    y = events["y"].to_numpy(float)
    pm = np.clip(events["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
    pb = np.clip(events["p_market"].to_numpy(float), 1e-6, 1 - 1e-6)
    db = (pm - y) ** 2 - (pb - y) ** 2
    dl = (-(y * np.log(pm) + (1 - y) * np.log(1 - pm))) - (-(y * np.log(pb) + (1 - y) * np.log(1 - pb)))
    gid = events["gid"].astype(str).to_numpy()
    date = events["date"].astype(str).to_numpy()
    res = {
        "label": label, "n": int(len(events)),
        "n_games": int(events["gid"].nunique()), "n_dates": int(events["date"].nunique()),
        "hit_rate": float(y.mean()),
        "brier_model": float(np.mean((pm - y) ** 2)),
        "brier_indep_baseline": float(np.mean((pb - y) ** 2)),
        "log_loss_model": float(-np.mean(y * np.log(pm) + (1 - y) * np.log(1 - pm))),
        "log_loss_indep_baseline": float(-np.mean(y * np.log(pb) + (1 - y) * np.log(1 - pb))),
        "dBrier": float(db.mean()), "dLogLoss": float(dl.mean()),
    }
    tests = []
    for tag, arr, cl in [("dBrier_gid", db, gid), ("dBrier_date", db, date),
                         ("dLogLoss_gid", dl, gid), ("dLogLoss_date", dl, date)]:
        r = boot_mean_cluster(arr, cl, seed + len(label) * 5 + len(tag) * 11)
        res[tag] = r
        tests.append({"test": f"{label}|{tag}", "estimate": r["estimate"],
                      "ci95": r["ci95"], "p": r["p_bad"], "n": len(events),
                      "n_clusters": r["n_clusters"]})
    return res, tests


# ===========================================================================
# NBA
# ===========================================================================
def add_player_priors(pf):
    d = pf.copy()
    for c in ["min", "pts", "reb", "ast", "tpm", "starter", "margin", "pf"]:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce")
        else:
            d[c] = np.nan
    d["starter"] = d["starter"].fillna(0.0)
    d["pf"] = d["pf"].fillna(0.0)
    d["date"] = d["date"].astype(str).str.slice(0, 10)
    d = d.sort_values(["pid", "date", "gid"], kind="mergesort").reset_index(drop=True)
    d["prior_n"] = d.groupby("pid", sort=False).cumcount()
    s = d.groupby("pid", sort=False)["min"].shift(1)
    r = s.groupby(d["pid"], sort=False).rolling(30, min_periods=5)
    d["prior_min_mean"] = r.mean().reset_index(level=0, drop=True)
    d["prior_min_sd"] = r.std().reset_index(level=0, drop=True)
    d["prior_starter_rate"] = s.groupby(d["pid"], sort=False).rolling(30, min_periods=5).mean().reset_index(level=0, drop=True)
    # starter rolling on starter col
    st = d.groupby("pid", sort=False)["starter"].shift(1)
    d["prior_starter_rate"] = st.groupby(d["pid"], sort=False).rolling(30, min_periods=5).mean().reset_index(level=0, drop=True)
    for col, out in [("min", "prior_sum_min"), ("pf", "prior_sum_pf")] + \
                    [(s_, f"prior_sum_{s_}") for s_ in STATS_NBA]:
        d[out] = d.groupby("pid", sort=False)[col].cumsum() - d[col]
    return d


def add_team_priors(tg):
    d = tg.copy()
    for c in ["margin", "periods", "pts", "opp_pts", "pace"]:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    d["date"] = d["date"].astype(str).str.slice(0, 10)
    d = d.sort_values(["team", "date", "gid"], kind="mergesort").reset_index(drop=True)
    cnt = d.groupby("team", sort=False).cumcount()
    for col, out in [("margin", "prior_rating"), ("periods", "prior_periods"), ("pace", "prior_pace")]:
        if col not in d.columns:
            d[out] = np.nan
            continue
        cs = d.groupby("team", sort=False)[col].cumsum() - d[col]
        v = cs / cnt.replace(0, np.nan)
        v[cnt < 3] = np.nan
        d[out] = v
    return d


def fit_dispersion_stat(y, mu, r_grid):
    ok = np.isfinite(y) & np.isfinite(mu) & (mu > 0)
    yv = np.clip(np.asarray(y, float)[ok], 0, None)
    muv = np.clip(np.asarray(mu, float)[ok], 1e-3, 200)
    best_r, best_ll = 20.0, -1e18
    for r in r_grid:
        p = r / (r + muv)
        ll = nbinom.logpmf(yv, r, p).sum()
        if np.isfinite(ll) and ll > best_ll:
            best_ll, best_r = ll, r
    scale = float(yv.sum() / max(muv.sum(), 1e-6)) if len(yv) else 1.0
    return float(best_r), float(np.clip(scale, 0.75, 1.35)), int(ok.sum())


def load_nba():
    log("loading NBA base, player_features, team_games")
    base = pd.read_parquet(NBA_BASE)
    base["date"] = base["date_et"].astype(str).str.slice(0, 10)
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base = base[~base["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    pf = pickle.load(open(PF_PKL, "rb"))
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["date"] = pf["date"].astype(str).str.slice(0, 10)
    pf["season"] = pf["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}).fillna(pf["season"].astype(str))
    pf_cols = ["gid", "pid", "date", "season", "team", "starter", "min", "pts", "reb", "ast", "tpm", "pf", "margin"]
    pf = pf[[c for c in pf_cols if c in pf.columns]].copy()
    pf = pf[~pf["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    pf = add_player_priors(pf)
    pf = pf[["gid", "pid", "date", "season", "team", "starter", "min", "pts", "reb", "ast", "tpm",
             "pf", "margin", "prior_n", "prior_min_mean", "prior_min_sd", "prior_starter_rate",
             "prior_sum_min", "prior_sum_pf"] + [f"prior_sum_{s}" for s in STATS_NBA]].copy()
    tg = pickle.load(open(TG_PKL, "rb"))
    tg["gid"] = tg["gid"].astype(str)
    tg["date"] = tg["date"].astype(str).str.slice(0, 10)
    tg["season"] = tg["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}).fillna(tg["season"].astype(str))
    tg_cols = ["gid", "date", "team", "season", "home", "margin", "periods", "pts", "opp_pts", "pace"]
    tg = tg[[c for c in tg_cols if c in tg.columns]].copy()
    tg = tg[~tg["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    tg = add_team_priors(tg)
    pcols = ["gid", "pid", "prior_n", "prior_min_mean", "prior_min_sd", "prior_starter_rate",
             "prior_sum_min", "prior_sum_pf"] + [f"prior_sum_{s}" for s in STATS_NBA]
    pcol = pf[pcols].drop_duplicates(["gid", "pid"]).copy()
    keep = ["gid", "pid", "date", "season", "team", "opp", "h", "a", "home", "stat", "line",
            "nv_over", "over", "actual", "min_mean", "min_sd", "margin_actual",
            "spread_proxy_home", "pace_game"]
    for k in range(1, 7):
        keep += [f"alt_line_yes_{k}", f"hit_yes_{k}", f"p_implied_yes_{k}"]
    for k in range(1, 9):
        keep += [f"alt_line_no_{k}", f"hit_no_{k}", f"p_implied_no_{k}"]
    d = base[[c for c in keep if c in base.columns]].merge(pcol, on=["gid", "pid"], how="left", suffixes=("", "_pf"))
    base_small = base[["gid", "pid", "player", "spread_proxy_home", "pace_game"]].drop_duplicates().copy()
    del base
    return base_small, d, pf, tg


def fit_nba_params(train_seasons, base, d, pf, tg):
    train_tg = tg[tg["season"].isin(train_seasons)].copy()
    sp = base.drop_duplicates("gid")[["gid", "spread_proxy_home", "pace_game"]].copy()
    g = train_tg.drop_duplicates("gid").merge(sp, on="gid", how="inner")
    g["tot"] = g["pts"] + g["opp_pts"]
    ok = np.isfinite(g["tot"]) & np.isfinite(g["pace_game"])
    Xt = np.column_stack([np.ones(ok.sum()), g.loc[ok, "pace_game"].to_numpy(float)])
    yt = g.loc[ok, "tot"].to_numpy(float)
    ct, *_ = np.linalg.lstsq(Xt, yt, rcond=None)
    sd_t = float(np.std(yt - Xt @ ct))
    # home margin from home team rows (tg has one row per team; margin is team margin)
    gh = train_tg[train_tg["home"].fillna(0).astype(int) == 1].drop_duplicates("gid").merge(sp, on="gid", how="inner")
    okm = np.isfinite(gh["margin"]) & np.isfinite(gh["spread_proxy_home"])
    Xm = np.column_stack([np.ones(okm.sum()), gh.loc[okm, "spread_proxy_home"].to_numpy(float)])
    ym = gh.loc[okm, "margin"].to_numpy(float)
    cm, *_ = np.linalg.lstsq(Xm, ym, rcond=None)
    sd_m = float(np.std(ym - Xm @ cm))
    # OT probability logistic vs |final margin| (NBA OT games have small final margins)
    is_ot = (train_tg["periods"].astype(float) > 4).astype(int)
    gh2 = train_tg[train_tg["home"].fillna(0).astype(int) == 1].drop_duplicates("gid")[["gid", "margin", "periods"]].copy()
    gh2["is_ot"] = (gh2["periods"] > 4).astype(float)
    Xo = np.column_stack([np.ones(len(gh2)), np.abs(gh2["margin"].to_numpy(float))])
    beta_ot = logistic_fit(Xo, gh2["is_ot"].to_numpy(float), l2=0.05)
    ot_games = gh2[gh2["is_ot"] > 0]
    # stat priors / dispersion on train player-games
    pft = pf[pf["season"].isin(train_seasons)].copy()
    pcol_need = ["gid", "pid", "prior_min_mean", "prior_starter_rate", "prior_sum_min", "prior_sum_pf"] + \
                [f"prior_sum_{s}" for s in STATS_NBA]
    pcol = pft[pcol_need].drop_duplicates(["gid", "pid"])
    pft = pft.drop(columns=[c for c in pcol_need if c in pft.columns and c not in ("gid", "pid")], errors="ignore")
    pft = pft.merge(pcol, on=["gid", "pid"], how="left")
    league_rate = {}
    disp = {}
    r_grid = [0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 15.0, 20.0, 30.0, 50.0, 100.0, 200.0]
    for s in STATS_NBA:
        okr = np.isfinite(pft["prior_sum_min"]) & (pft["prior_sum_min"] >= 50)
        lr = float(pft.loc[okr, s].sum() / max(pft.loc[okr, "min"].sum(), 1.0))
        league_rate[s] = lr
        psm = pft["prior_sum_min"].fillna(0).to_numpy(float)
        rate = (pft[f"prior_sum_{s}"].fillna(0).to_numpy(float) + K_SHRINK_RATE * lr) / (psm + K_SHRINK_RATE)
        mu = rate * pft["min"].fillna(0).to_numpy(float)
        r, scale, nfit = fit_dispersion_stat(pft[s].to_numpy(float), mu, r_grid)
        disp[s] = {"r": r, "scale": scale, "n_fit": nfit}
    # minutes blowout residual slope on |spread| excess over 10
    pft2 = pft.merge(sp, on="gid", how="left")
    okp = np.isfinite(pft2["spread_proxy_home"]) & np.isfinite(pft2["prior_min_mean"]) & np.isfinite(pft2["min"])
    pft2 = pft2[okp].copy()
    pft2["z"] = np.maximum(0.0, pft2["spread_proxy_home"].abs() - 10.0)
    pft2["resid"] = pft2["min"] - pft2["prior_min_mean"]
    pft2["is_start"] = (pft2["prior_starter_rate"].fillna(0.5) >= 0.5).astype(int)
    c_start, c_bench = 0.0, 0.0
    for role, flag in (("starter", 1), ("bench", 0)):
        sub = pft2[pft2["is_start"] == flag]
        z = sub["z"].to_numpy(float)
        r = sub["resid"].to_numpy(float)
        c = float((z * r).sum() / ((z * z).sum() + 1e-6))
        if role == "starter":
            c_start = min(0.0, c)
        else:
            c_bench = max(0.0, c)
    params = {
        "train_seasons": list(train_seasons),
        "tot_a": float(ct[0]), "tot_b": float(ct[1]), "tot_sd": sd_t,
        "mar_a": float(cm[0]), "mar_b": float(cm[1]), "mar_sd": sd_m,
        "beta_ot": beta_ot.tolist(),
        "ot_tot_add": 16.0, "ot_tot_sd": 6.0, "ot_mar_sd": 5.0,
        "league_rate": league_rate, "dispersion": disp,
        "c_start": float(c_start), "c_bench": float(c_bench),
        "pull_k": float(np.clip(-c_start / 4.0, 0.01, 0.22)),
        "bench_k": float(np.clip(c_bench / 4.0, 0.02, 0.22)),
        "n_train_games": int(len(g)),
    }
    log(f"  NBA params train={train_seasons}: tot={ct.round(3)} sd={sd_t:.2f} mar={cm.round(3)} "
        f"sd={sd_m:.2f} beta_ot={np.round(beta_ot,3)} c_start={c_start:.3f} c_bench={c_bench:.3f} "
        f"disp={ {k:(round(v['r'],1), round(v['scale'],3)) for k,v in disp.items()} }")
    return params


SCHED_START = np.array([1.0, 0.9, 0.5, 0.3, 0.8, 0.8, 0.9, 0.9, 0.5, 0.5, 0.8, 0.9])
SCHED_BENCH = np.array([0.1, 0.35, 0.8, 0.7, 0.4, 0.4, 0.2, 0.4, 0.8, 0.8, 0.45, 0.25])


def sim_nba_game(rows, sp, pace, params, rng, N):
    """rows: dict with unique players and stat rows for one game.
    Returns dict row_idx -> (p_over_main, alt_yes dict, alt_no dict), joint events.
    """
    mu_m = params["mar_a"] + params["mar_b"] * sp
    mu_t = params["tot_a"] + params["tot_b"] * pace
    mu_t = float(np.clip(mu_t, 180, 280))
    mu_m = float(np.clip(mu_m, -20, 20))
    sd_m = max(params["mar_sd"], 6.0)
    sd_t = max(params["tot_sd"], 8.0)
    zm = rng.normal(size=(N, 12))
    zt = rng.normal(size=(N, 12))
    Mpath = np.cumsum(mu_m / 12.0 + (sd_m / math.sqrt(12)) * zm, axis=1)
    Tpath = np.cumsum(mu_t / 12.0 + (sd_t / math.sqrt(12)) * zt, axis=1)
    M = Mpath[:, -1].copy()
    T = Tpath[:, -1].copy()
    p_ot = expit(params["beta_ot"][0] + params["beta_ot"][1] * np.abs(M))
    ot = rng.random(N) < np.clip(p_ot, 0, 0.5)
    if ot.any():
        n_ot = int(ot.sum())
        T[ot] += rng.normal(params["ot_tot_add"], params["ot_tot_sd"], n_ot)
        M[ot] += rng.normal(0.0, params["ot_mar_sd"], n_ot)
        tie = ot & (np.abs(M) < 0.5)
        if tie.any():
            M[tie] += rng.choice([-2.5, 2.5], size=int(tie.sum()))
    home_score = np.clip((T + M) / 2.0, 30, 190)
    away_score = np.clip((T - M) / 2.0, 30, 190)
    exp_home = max((mu_t + mu_m) / 2.0, 40.0)
    exp_away = max((mu_t - mu_m) / 2.0, 40.0)
    f_home_pts = np.clip(home_score / exp_home, 0.55, 1.8)
    f_away_pts = np.clip(away_score / exp_away, 0.55, 1.8)
    f_pace = np.clip(T / mu_t, 0.75, 1.3)

    pl = rows["players"]
    P = len(pl)
    if P == 0:
        return {}
    role = (pl["prior_starter_rate"].fillna(0.5).to_numpy(float) >= 0.5)
    pmm = pl["prior_min_mean"].fillna(22.0).to_numpy(float)
    pmm = np.clip(pmm, 4.0, 42.0)
    pfs = pl["prior_sum_pf"].fillna(0.0).to_numpy(float)
    psm = pl["prior_sum_min"].fillna(0.0).to_numpy(float)
    pf_rate = np.clip((pfs + 300.0 * 0.19) / (psm + 300.0), 0.05, 0.45)
    base = np.where(role[:, None], SCHED_START[None, :], SCHED_BENCH[None, :])
    scale = np.clip(pmm / np.maximum(4.0 * base.sum(axis=1), 1.0), 0.25, 2.2)
    p = np.clip(base * scale[:, None], 0.0, 1.0)
    minutes = np.zeros((P, N), dtype=np.float32)
    fouls = np.zeros((P, N), dtype=np.float32)
    pull_k = params["pull_k"]
    bench_k = params["bench_k"]
    for s in range(12):
        p_s = p[:, s][:, None].astype(np.float32).copy()
        p_s = np.where(fouls >= 6, 0.0, p_s)
        p_s = np.where((fouls >= 5) & (s >= 9), p_s * 0.5, p_s)
        if s >= 9:
            m_abs = np.abs(Mpath[:, s - 1])
            over = np.clip((m_abs - 14.0) / 10.0, 0.0, 1.0)[None, :]
            pull = np.where(role[:, None],
                            1.0 - np.clip(pull_k * over * 5.0, 0.0, 0.85),
                            1.0 + np.clip(bench_k * over * 5.0, 0.0, 0.5))
            p_s = np.clip(p_s * pull, 0.0, 1.0)
        on = rng.random((P, N), dtype=np.float32) < p_s
        minutes += 4.0 * on
        fouls += rng.poisson(pf_rate[:, None] * 4.0 * on).astype(np.float32)
    if ot.any():
        on_ot = rng.random((P, N), dtype=np.float32) < np.where(role[:, None], 0.75, 0.25).astype(np.float32)
        minutes += np.where(ot[None, :] & on_ot, 5.0, 0.0).astype(np.float32)
    minutes = np.clip(minutes, 0.0, 55.0)

    # player index map
    pid_to_i = {pid: i for i, pid in enumerate(pl["pid"].astype(str))}
    team_is_home = dict(zip(pl["pid"].astype(str), pl["is_home"].astype(int)))
    # stat rows
    stats = rows["stats"]  # DataFrame pid,stat,rate,r,scale,row_idx,is_home
    counts = {}
    sorted_counts = {}
    for rec in stats.itertuples(index=False):
        pid = str(rec.pid)
        i = pid_to_i[pid]
        is_h = int(rec.is_home)
        fpts = f_home_pts if is_h == 1 else f_away_pts
        st = rec.stat
        if st == "pts":
            fac = fpts
        elif st == "reb":
            fac = f_pace
        elif st == "ast":
            fac = 0.5 * (fpts + f_pace)
        else:
            fac = fpts * f_pace
        lam = np.maximum(rec.scale * rec.rate * minutes[i] * fac, 1e-6)
        r = max(float(rec.r), 0.5)
        g = rng.gamma(shape=r, scale=lam / r)
        c = rng.poisson(g)
        counts[(pid, st)] = c.astype(np.float32)
        sorted_counts[(pid, st)] = np.sort(c.astype(np.float32))
    # team margin event
    cover_home = (M > sp)
    home_win = (M > 0)
    return {"counts": counts, "sorted": sorted_counts, "M": M, "T": T,
            "cover_home": cover_home, "home_win": home_win,
            "team_is_home": team_is_home, "ot": ot}


def build_nba_contracts(rows_df, model_cols):
    d = rows_df.reset_index(drop=True).copy()
    for k, v in model_cols.items():
        d[k] = v
    frames = []

    def add(ycol, pcol, linecol, side, rung, rung_idx, pmcol, alt_k=None):
        if ycol not in d.columns or pcol not in d.columns or linecol not in d.columns:
            return
        y = pd.to_numeric(d[ycol], errors="coerce")
        p = pd.to_numeric(d[pcol], errors="coerce")
        L = pd.to_numeric(d[linecol], errors="coerce")
        pm = pd.to_numeric(d[pmcol], errors="coerce")
        ok = y.notna() & p.notna() & L.notna() & pm.notna() & p.gt(0) & p.lt(1) & L.ge(0.5)
        if not ok.any():
            return
        x = d.loc[ok, ["gid", "pid", "date", "season", "team", "stat"]].copy()
        x["y"] = y[ok].astype(float).to_numpy()
        x["p_market"] = p[ok].astype(float).to_numpy()
        x["line"] = L[ok].astype(float).to_numpy()
        x["p_model"] = pm[ok].astype(float).to_numpy()
        x["side_yes"] = int(side)
        x["rung"] = rung
        x["rung_idx"] = int(rung_idx)
        frames.append(x)

    add("over", "nv_over", "line", 1, "main_yes", 0, "p_over_sim")
    if "nv_over" in d.columns:
        d["_under_y"] = 1 - pd.to_numeric(d["over"], errors="coerce")
        d["_under_p"] = 1 - pd.to_numeric(d["nv_over"], errors="coerce")
        d["_under_m"] = 1 - pd.to_numeric(d["p_over_sim"], errors="coerce")
        add("_under_y", "_under_p", "line", 0, "main_no", 0, "_under_m")
    for k in range(1, 7):
        add(f"hit_yes_{k}", f"p_implied_yes_{k}", f"alt_line_yes_{k}", 1, f"yes_{k}", k, f"p_alt_yes_{k}_sim")
    for k in range(1, 9):
        add(f"hit_no_{k}", f"p_implied_no_{k}", f"alt_line_no_{k}", 0, f"no_{k}", k, f"p_alt_no_{k}_sim")
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def run_nba_fold(fold, base, d, pf, tg, params):
    test = fold["test"]
    tr = d[d["season"] == test].reset_index(drop=True).copy()
    if SMOKE:
        gids = tr["gid"].drop_duplicates().head(25)
        tr = tr[tr["gid"].isin(gids)].reset_index(drop=True)
    n = len(tr)
    p_over_sim = np.full(n, np.nan)
    p_alt_yes = {k: np.full(n, np.nan) for k in range(1, 7)}
    p_alt_no = {k: np.full(n, np.nan) for k in range(1, 9)}
    # league rates / dispersion
    lr = params["league_rate"]
    disp = params["dispersion"]
    joint_pairs = []  # rows of dict
    joint_spread = []
    rng = np.random.default_rng(SEED + (101 if fold["name"] == "F1" else 202))
    date_map = dict(zip(tr["gid"], tr["date"]))
    log(f"  NBA {fold['name']} simulating {tr['gid'].nunique()} games, rows={n}, N={N_SIM}")
    for gi, (gid, g) in enumerate(tr.groupby("gid", sort=False)):
        if SMOKE and gi >= 25:
            break
        g = g.reset_index().rename(columns={"index": "orig_idx"})  # keeps original index
        sp = float(g["spread_proxy_home"].iloc[0])
        pace = float(g["pace_game"].iloc[0]) if np.isfinite(g["pace_game"].iloc[0]) else 100.7
        # players
        pl = g.drop_duplicates("pid")[["pid", "prior_min_mean", "prior_min_sd", "prior_starter_rate",
                                      "prior_sum_min", "prior_sum_pf", "team", "home"]].copy()
        pl["pid"] = pl["pid"].astype(str)
        pl["is_home"] = pl["home"].fillna(0).astype(int)
        if "min_mean" in g.columns:
            mm = g.groupby("pid")["min_mean"].first()
            pl["prior_min_mean"] = pl["prior_min_mean"].fillna(pl["pid"].map(mm))
        pl["prior_min_mean"] = pl["prior_min_mean"].fillna(24.0)
        pl["prior_starter_rate"] = pl["prior_starter_rate"].fillna(0.4)
        # stat rows
        st_rows = []
        for j, r in enumerate(g.itertuples(index=False)):
            s = str(r.stat)
            if s not in STATS_NBA:
                continue
            psm = float(r.prior_sum_min) if np.isfinite(r.prior_sum_min) else 0.0
            pss = float(getattr(r, f"prior_sum_{s}")) if np.isfinite(getattr(r, f"prior_sum_{s}")) else 0.0
            rate = (pss + K_SHRINK_RATE * lr[s]) / (psm + K_SHRINK_RATE)
            rate = float(np.clip(rate, 1e-4, 5.0))
            st_rows.append({"pid": str(r.pid), "stat": s, "rate": rate,
                            "r": disp[s]["r"], "scale": disp[s]["scale"],
                            "row_idx": int(r.orig_idx), "is_home": int(r.home)})
        if not st_rows:
            continue
        stats_df = pd.DataFrame(st_rows)
        sim = sim_nba_game({"players": pl, "stats": stats_df}, sp, pace, params, rng, N_SIM)
        # fill model probabilities
        counts_sorted = sim["sorted"]
        counts_raw = sim["counts"]
        # cache per (pid,stat): map base row idx -> arrays
        for r in g.itertuples(index=False):
            ridx = int(r.orig_idx)
            key = (str(r.pid), str(r.stat))
            if key not in counts_sorted:
                continue
            sc = counts_sorted[key]
            Tmain = int(math.ceil(float(r.line) - 1e-9))
            p_over_sim[ridx] = 1.0 - float(np.searchsorted(sc, Tmain, side="left")) / N_SIM
            for k in range(1, 7):
                col = f"alt_line_yes_{k}"
                v = getattr(r, col)
                if v is not None and np.isfinite(v):
                    Tk = int(math.ceil(float(v) - 1e-9))
                    p_alt_yes[k][ridx] = 1.0 - float(np.searchsorted(sc, Tk, side="left")) / N_SIM
            for k in range(1, 9):
                col = f"alt_line_no_{k}"
                v = getattr(r, col)
                if v is not None and np.isfinite(v):
                    Tk = int(math.ceil(float(v) - 1e-9))
                    p_alt_no[k][ridx] = float(np.searchsorted(sc, Tk, side="left")) / N_SIM
        # joint events (main line over events for rows in g)
        ev = []
        for j, r in enumerate(g.itertuples(index=False)):
            key = (str(r.pid), str(r.stat))
            if key not in counts_raw:
                continue
            Tmain = int(math.ceil(float(r.line) - 1e-9))
            boolean = counts_raw[key] >= Tmain
            ev.append({"row_idx": int(r.orig_idx), "pid": str(r.pid), "team": str(r.team),
                       "is_home": int(r.home), "stat": str(r.stat), "T": Tmain,
                       "bool": boolean, "y": float(r.over), "p_mkt": float(r.nv_over),
                       "p_mod": float(p_over_sim[int(r.orig_idx)]), "date": str(r.date)})
        # teammate pairs: same team, different pid (cap 30 pairs/game for tractability)
        n_pairs_game = 0
        for a in range(len(ev)):
            if n_pairs_game >= 30:
                break
            for b in range(a + 1, len(ev)):
                ea, eb = ev[a], ev[b]
                if ea["team"] != eb["team"] or ea["pid"] == eb["pid"]:
                    continue
                yj = float(ea["y"] * eb["y"])
                pj_mod = float(np.mean(ea["bool"] & eb["bool"]))
                pj_mkt = float(ea["p_mkt"] * eb["p_mkt"])
                joint_pairs.append({"gid": gid, "date": ea["date"], "y": yj,
                                    "p_model": pj_mod, "p_market": pj_mkt})
                n_pairs_game += 1
                if n_pairs_game >= 30:
                    break
        # team spread x player prop joint (spread baseline 50/50)
        cover_act = None
        # actual cover: use home team margin from base margin_actual (team perspective); sign with is_home
        for j, r in enumerate(g.itertuples(index=False)):
            key = (str(r.pid), str(r.stat))
            if key not in counts_raw:
                continue
            Tmain = int(math.ceil(float(r.line) - 1e-9))
            boolean = counts_raw[key] >= Tmain
            is_h = int(r.home)
            # team cover outcome: home covers if home margin > sp
            # actual home margin: from any row: team margin_actual is team perspective
            if "margin_actual" in g.columns and np.isfinite(r.margin_actual):
                # home margin: need opponent margin not available directly; use team margin sign
                tm = float(r.margin_actual)
                hm = tm if is_h == 1 else None
                # if this row is away we cannot infer home margin; skip actual cover for away-only games
                # derive home margin from first home row if present
            # use home_win event joined with player over (documented spread-proxy win event)
            home_covers_sim = sim["cover_home"]
            team_bool = home_covers_sim if is_h == 1 else ~home_covers_sim
            # actual: home cover from home-team margin_actual if available in game
            continue
        home_rows = g[g["home"].fillna(0).astype(int) == 1]
        if len(home_rows):
            hm_actual = float(home_rows["margin_actual"].iloc[0])
            actual_home_cover = hm_actual > sp
            for ea in ev[:30]:
                is_h = ea["is_home"]
                team_bool = sim["cover_home"] if is_h == 1 else ~sim["cover_home"]
                team_act = actual_home_cover if is_h == 1 else (not actual_home_cover)
                yj = float(ea["y"] * team_act)
                pj_mod = float(np.mean(ea["bool"] & team_bool))
                pj_mkt = float(0.5 * ea["p_mkt"])  # spread baseline ~50/50
                joint_spread.append({"gid": gid, "date": ea["date"], "y": yj,
                                     "p_model": pj_mod, "p_market": pj_mkt})
    # assemble model columns
    model_cols = {"p_over_sim": np.clip(p_over_sim, 1e-6, 1 - 1e-6)}
    for k in range(1, 7):
        model_cols[f"p_alt_yes_{k}_sim"] = np.clip(p_alt_yes[k], 1e-6, 1 - 1e-6)
    for k in range(1, 9):
        model_cols[f"p_alt_no_{k}_sim"] = np.clip(p_alt_no[k], 1e-6, 1 - 1e-6)
    contracts = build_nba_contracts(tr, model_cols)
    jp = pd.DataFrame(joint_pairs)
    js = pd.DataFrame(joint_spread)
    return contracts, jp, js


# ===========================================================================
# NHL
# ===========================================================================
def load_nhl():
    log("loading NHL dataset and contracts")
    n = pd.read_parquet(NHL_DATA)
    n_keep = ["gid", "pid", "name", "team", "opp", "home", "date", "season", "y_goals", "y_assists",
              "y_points", "y_sog", "cur_toi", "toi_prior", "pp_toi_prior", "pp_share_prior",
              "goal_rate60_prior", "assist_rate60_prior", "point_rate60_prior", "sog_rate60_prior",
              "close_p_ml", "close_tot", "team_sog_f10", "opp_team_sog_f10", "team_gf10", "team_ga10"]
    n = n[[c for c in n_keep if c in n.columns]].copy()
    c = pd.read_parquet(NHL_CONTRACTS)
    nd = n[["gid", "pid", "name", "team", "opp", "home", "date", "season", "y_goals", "y_assists",
            "y_points", "y_sog", "cur_toi", "toi_prior", "pp_toi_prior", "pp_share_prior",
            "goal_rate60_prior", "assist_rate60_prior", "point_rate60_prior", "sog_rate60_prior",
            "close_p_ml", "close_tot", "team_sog_f10", "opp_team_sog_f10"]].copy()
    nd = nd.add_suffix("_ds").rename(columns={"gid_ds": "gid", "pid_ds": "pid"})
    m = c.merge(nd, on=["gid", "pid"], how="left")
    m["date"] = m["date"].astype(str).str.slice(0, 10)
    m = m[~m["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    return n, m


def nhl_team_game_table(n):
    tg = n.groupby(["gid", "team"], sort=False).agg(
        goals=("y_goals", "sum"), sog=("y_sog", "sum"), date=("date", "first"),
        season=("season", "first"), home=("home", "first"), opp=("opp", "first"),
        close_p_ml=("close_p_ml", "first"), close_tot=("close_tot", "first")).reset_index()
    tg["date"] = tg["date"].astype(str).str.slice(0, 10)
    tg = tg[~tg["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    h = tg[tg["home"].fillna(0).astype(int) == 1].copy()
    o = tg[["gid", "team", "goals"]].rename(columns={"team": "opp", "goals": "opp_goals"})
    h = h.merge(o, on=["gid", "opp"], how="left")
    h["total"] = h["goals"] + h["opp_goals"]
    h["home_win"] = (h["goals"] > h["opp_goals"]).astype(float)
    return h


def fit_nhl_params(train_seasons, n):
    log(f"  fitting NHL params on {train_seasons}")
    tg = nhl_team_game_table(n)
    tr = tg[tg["season"].isin(train_seasons)].copy()
    ok = np.isfinite(tr["total"]) & np.isfinite(tr["close_tot"])
    X = np.column_stack([np.ones(ok.sum()), tr.loc[ok, "close_tot"].to_numpy(float)])
    y = tr.loc[ok, "total"].to_numpy(float)
    ct, *_ = np.linalg.lstsq(X, y, rcond=None)
    mu_t = np.clip(ct[0] + ct[1] * tr["close_tot"].to_numpy(float), 3.5, 9.0)
    # goal diff vs sqrt(mu_t)*z(p_home)
    p = np.clip(tr["close_p_ml"].to_numpy(float), 0.02, 0.98)
    z = norm.ppf(p)
    okd = np.isfinite(z) & np.isfinite(mu_t) & np.isfinite(tr["goals"]) & np.isfinite(tr["opp_goals"])
    Xd = np.column_stack([np.ones(okd.sum()), np.sqrt(mu_t[okd]) * z[okd]])
    yd = (tr["goals"] - tr["opp_goals"]).to_numpy(float)[okd]
    cd, *_ = np.linalg.lstsq(Xd, yd, rcond=None)
    res = yd - Xd @ cd
    diff_sd = float(np.std(res))
    # dispersion on train player-games
    pft = n[n["season"].isin(train_seasons)].copy()
    r_grid = [0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 15.0, 20.0, 30.0, 50.0]
    disp = {}
    for st, rcol in [("goals", "goal_rate60_prior"), ("assists", "assist_rate60_prior"), ("sog", "sog_rate60_prior")]:
        toi = pft["toi_prior"].fillna(pft["cur_toi"]).fillna(13.0).to_numpy(float)
        rate = pft[rcol].fillna(0.0).to_numpy(float)
        mu = rate * toi / 60.0
        r, scale, nfit = fit_dispersion_stat(pft[f"y_{st}"].to_numpy(float), mu, r_grid)
        disp[st] = {"r": r, "scale": scale, "n_fit": nfit}
    params = {
        "train_seasons": list(train_seasons),
        "tot_a": float(ct[0]), "tot_b": float(ct[1]),
        "diff_c0": float(cd[0]), "diff_c1": float(cd[1]), "diff_sd": diff_sd,
        "dispersion": disp,
        "n_train_games": int(len(tr)),
    }
    log(f"  NHL params train={train_seasons}: tot={ct.round(3)} diff={cd.round(3)} sd={diff_sd:.2f} "
        f"disp={ {k:(round(v['r'],2), round(v['scale'],3)) for k,v in disp.items()} }")
    return params


def sim_nhl_game(rows, close_p_ml, close_tot, params, rng, N):
    """rows: unique players + stat rows for one game. Returns counts and team outcomes."""
    mu_t = float(np.clip(params["tot_a"] + params["tot_b"] * close_tot, 3.5, 9.0))
    p = float(np.clip(close_p_ml, 0.02, 0.98))
    z = float(norm.ppf(p))
    diff = float(np.clip(params["diff_c0"] + params["diff_c1"] * math.sqrt(mu_t) * z, -3.0, 3.0))
    lam_h = max(0.15, (mu_t + diff) / 2.0)
    lam_a = max(0.15, (mu_t - diff) / 2.0)
    # 6x10-min stints: goals are Poisson per stint (shared game tempo perturbation per stint)
    H = np.zeros((N, 6), dtype=np.float32)
    A = np.zeros((N, 6), dtype=np.float32)
    for s in range(6):
        tempo = np.clip(rng.normal(1.0, 0.08, N), 0.75, 1.3)
        H[:, s] = rng.poisson(lam_h / 6.0 * tempo)
        A[:, s] = rng.poisson(lam_a / 6.0 * tempo)
    # empty net in final stint: leader by 1-2 after 5 stints
    m5 = H[:, :5].sum(axis=1) - A[:, :5].sum(axis=1)
    p_en = np.where(np.abs(m5) == 1, 0.45, np.where(np.abs(m5) == 2, 0.22, 0.0))
    en = rng.random(N) < p_en
    if en.any():
        en_h = en & (m5 > 0)
        en_a = en & (m5 < 0)
        H[en_h, 5] += 1.0
        A[en_a, 5] += 1.0
    Hg = H.sum(axis=1)
    Ag = A.sum(axis=1)
    M = Hg - Ag
    T = Hg + Ag
    # OT if tied after regulation
    ot = M == 0
    if ot.any():
        n_ot = int(ot.sum())
        ot_h = rng.poisson(lam_h * 5.0 / 60.0 * 1.35, n_ot)
        ot_a = rng.poisson(lam_a * 5.0 / 60.0 * 1.35, n_ot)
        Hg[ot] += ot_h
        Ag[ot] += ot_a
        tied = np.where(ot)[0][ot_h == ot_a]
        # shootout: home wins ~50% (or close_p_ml tilt)
        if len(tied):
            so_home = rng.random(len(tied)) < np.clip(p, 0.35, 0.65)
            Hg[tied[so_home]] += 1.0
            Ag[tied[~so_home]] += 1.0
    M = Hg - Ag
    home_win = M > 0
    exp_h = max(lam_h, 0.2)
    exp_a = max(lam_a, 0.2)
    f_goal_h = np.clip(Hg / exp_h, 0.3, 2.8)
    f_goal_a = np.clip(Ag / exp_a, 0.3, 2.8)
    # team SOG prior factor
    pl = rows["players"]
    P = len(pl)
    if P == 0:
        return {"counts": {}, "home_win": home_win, "M": M, "ot": ot}
    pl = pl.copy()
    toi_col = "toi_prior" if "toi_prior" in pl.columns else "toi_prior_ds"
    toi0 = pl[toi_col].fillna(pl["cur_toi_ds"] if "cur_toi_ds" in pl.columns else 13.0).fillna(13.0)
    toi0 = np.clip(toi0.to_numpy(float), 3.0, 30.0)
    med_toi = float(np.median(toi0))
    p_stint = np.clip(toi0 / 60.0, 0.05, 0.92)
    top = toi0 >= med_toi
    minutes = np.zeros((P, N), dtype=np.float32)
    # margin path after each stint for blowout TOI shift
    mpath = np.cumsum(H - A, axis=1)
    for s in range(6):
        p_s = p_stint[:, None].astype(np.float32).copy()
        if s >= 4:
            m_abs = np.abs(mpath[:, s - 1])[None, :]
            over = (m_abs >= 3)
            shift = np.where(top[:, None], 0.85, 1.12).astype(np.float32)
            p_s = np.where(over, np.clip(p_s * shift, 0, 1), p_s)
        on = rng.random((P, N), dtype=np.float32) < p_s
        minutes += 10.0 * on
    if ot.any():
        add_rate = np.where(top, 0.72, 0.30)[:, None].astype(np.float32)
        on_ot = rng.random((P, N), dtype=np.float32) < add_rate
        minutes += np.where(ot[None, :] & on_ot, 2.0, 0.0).astype(np.float32)
    minutes = np.clip(minutes, 0.0, 34.0)
    pid_to_i = {str(pid): i for i, pid in enumerate(pl["pid"].astype(str))}
    is_home_map = dict(zip(pl["pid"].astype(str), pl["is_home"].astype(int)))
    tsof_map = dict(zip(pl["pid"].astype(str), pl["team_sog_f10"].fillna(30.0).astype(float)))
    # team SOG simulation
    sog_exp = {"h": [], "a": []}
    for pid, th in is_home_map.items():
        v = float(np.clip(tsof_map.get(pid, 30.0), 20.0, 42.0))
        if th == 1:
            sog_exp["h"].append(v)
        else:
            sog_exp["a"].append(v)
    exp_sog_h = float(np.mean(sog_exp["h"])) if sog_exp["h"] else 30.0
    exp_sog_a = float(np.mean(sog_exp["a"])) if sog_exp["a"] else 30.0
    sog_h = np.clip(rng.normal(exp_sog_h, 5.0, N), 15, 55)
    sog_a = np.clip(rng.normal(exp_sog_a, 5.0, N), 15, 55)
    f_sog_h = sog_h / max(exp_sog_h, 1.0)
    f_sog_a = sog_a / max(exp_sog_a, 1.0)
    stats = rows["stats"]
    counts = {}
    for rec in stats.itertuples(index=False):
        pid = str(rec.pid)
        i = pid_to_i[pid]
        is_h = int(rec.is_home)
        st = rec.stat
        gf = f_goal_h if is_h == 1 else f_goal_a
        sf = f_sog_h if is_h == 1 else f_sog_a
        if st == "goals":
            lam = np.maximum(rec.scale * rec.rate * minutes[i] / 60.0 * gf, 1e-6)
            r = max(float(rec.r), 0.5)
            c = rng.poisson(rng.gamma(shape=r, scale=lam / r))
            counts[(pid, st)] = c.astype(np.float32)
        elif st == "assists":
            lam = np.maximum(rec.scale * rec.rate * minutes[i] / 60.0 * gf, 1e-6)
            r = max(float(rec.r), 0.5)
            c = rng.poisson(rng.gamma(shape=r, scale=lam / r))
            counts[(pid, st)] = c.astype(np.float32)
        elif st == "points":
            # points = goals + assists; draw both components
            if (pid, "goals") not in counts:
                rg = params["dispersion"]["goals"]
                lam = np.maximum(rg["scale"] * rec.goal_rate * minutes[i] / 60.0 * gf, 1e-6)
                r = max(float(rg["r"]), 0.5)
                counts[(pid, "goals")] = rng.poisson(rng.gamma(shape=r, scale=lam / r)).astype(np.float32)
            if (pid, "assists") not in counts:
                ra = params["dispersion"]["assists"]
                lam = np.maximum(ra["scale"] * rec.assist_rate * minutes[i] / 60.0 * gf, 1e-6)
                r = max(float(ra["r"]), 0.5)
                counts[(pid, "assists")] = rng.poisson(rng.gamma(shape=r, scale=lam / r)).astype(np.float32)
            counts[(pid, "points")] = counts[(pid, "goals")] + counts[(pid, "assists")]
        elif st == "sog":
            lam = np.maximum(rec.scale * rec.rate * minutes[i] / 60.0 * sf, 1e-6)
            r = max(float(rec.r), 0.5)
            c = rng.poisson(rng.gamma(shape=r, scale=lam / r))
            counts[(pid, "sog")] = c.astype(np.float32)
    for key in list(counts.keys()):
        counts[key] = np.sort(counts[key])
    return {"counts": counts, "home_win": home_win, "M": M, "ot": ot,
            "is_home_map": is_home_map}


def run_nhl_fold(fold, m, params):
    test = fold["test"]
    tr = m[m["season"] == test].reset_index(drop=True).copy()
    if SMOKE:
        gids = tr["gid"].drop_duplicates().head(25)
        tr = tr[tr["gid"].isin(gids)].reset_index(drop=True)
    n = len(tr)
    p_yes = np.full(n, np.nan)
    disp = params["dispersion"]
    rng = np.random.default_rng(SEED + (303 if fold["name"] == "F1" else 404))
    joint_pairs = []
    joint_team = []
    log(f"  NHL {fold['name']} simulating {tr['gid'].nunique()} games, rows={n}, N={N_SIM}")
    for gi, (gid, g) in enumerate(tr.groupby("gid", sort=False)):
        if SMOKE and gi >= 25:
            break
        g = g.reset_index().rename(columns={"index": "orig_idx"})
        cpm = float(g["close_p_ml_ds"].dropna().iloc[0]) if g["close_p_ml_ds"].notna().any() else 0.5
        ctot = float(g["close_tot_ds"].dropna().iloc[0]) if g["close_tot_ds"].notna().any() else 6.0
        pl = g.drop_duplicates("pid")[["pid", "team_ds", "home_ds", "toi_prior_ds", "close_p_ml_ds",
                                      "close_tot_ds", "team_sog_f10_ds"]].copy()
        pl["pid"] = pl["pid"].astype(str)
        pl["is_home"] = pl["home_ds"].fillna(0).astype(int)
        pl["team_sog_f10"] = pl["team_sog_f10_ds"].fillna(30.0)
        # fix fallback to cur_toi not in pl
        pl["cur_toi_ds"] = pl["toi_prior_ds"]
        st_rows = []
        for r in g.itertuples(index=False):
            st = str(r.stat)
            if st == "points":
                st_rows.append({"pid": str(r.pid), "stat": "points", "rate": 0.0,
                                "r": disp["goals"]["r"], "scale": 1.0, "is_home": int(r.home_ds),
                                "goal_rate": float(r.goal_rate60_prior_ds) if np.isfinite(r.goal_rate60_prior_ds) else 0.0,
                                "assist_rate": float(r.assist_rate60_prior_ds) if np.isfinite(r.assist_rate60_prior_ds) else 0.0})
            elif st == "sog":
                st_rows.append({"pid": str(r.pid), "stat": "sog",
                                "rate": float(r.sog_rate60_prior_ds) if np.isfinite(r.sog_rate60_prior_ds) else 0.0,
                                "r": disp["sog"]["r"], "scale": disp["sog"]["scale"],
                                "is_home": int(r.home_ds), "goal_rate": 0.0, "assist_rate": 0.0})
            elif st == "goals":
                st_rows.append({"pid": str(r.pid), "stat": "goals",
                                "rate": float(r.goal_rate60_prior_ds) if np.isfinite(r.goal_rate60_prior_ds) else 0.0,
                                "r": disp["goals"]["r"], "scale": disp["goals"]["scale"],
                                "is_home": int(r.home_ds), "goal_rate": 0.0, "assist_rate": 0.0})
        if not st_rows:
            continue
        stats_df = pd.DataFrame(st_rows).drop_duplicates(["pid", "stat"])
        sim = sim_nhl_game({"players": pl, "stats": stats_df}, cpm, ctot, params, rng, N_SIM)
        counts = sim["counts"]
        ev = []
        for r in g.itertuples(index=False):
            ridx = int(r.orig_idx)
            key = (str(r.pid), str(r.stat))
            if key not in counts:
                continue
            sc = counts[key]
            T = int(math.ceil(float(r.line) - 1e-9))
            py = 1.0 - float(np.searchsorted(sc, T, side="left")) / N_SIM
            p_yes[ridx] = py
            if abs(float(r.line) - 0.5) < 1e-6 or int(r.k) == 1:
                boolean = counts[key] >= T
                ev.append({"pid": str(r.pid), "team": str(r.team_ds), "is_home": int(r.home_ds),
                           "stat": str(r.stat), "T": T, "bool": boolean,
                           "y": float(r.y), "p_mkt": float(r.market_p), "p_mod": py,
                           "date": str(r.date)})
        for a in range(len(ev)):
            for b in range(a + 1, len(ev)):
                ea, eb = ev[a], ev[b]
                if ea["team"] != eb["team"] or ea["pid"] == eb["pid"]:
                    continue
                joint_pairs.append({"gid": gid, "date": ea["date"],
                                    "y": float(ea["y"] * eb["y"]),
                                    "p_model": float(np.mean(ea["bool"] & eb["bool"])),
                                    "p_market": float(ea["p_mkt"] * eb["p_mkt"])})
        for ea in ev:
            is_h = ea["is_home"]
            team_bool = sim["home_win"] if is_h == 1 else ~sim["home_win"]
            team_act = bool(sim["home_win"][0]) if False else None
            # actual team win from dataset outcomes of this game (home goals vs away goals)
            # derive from dataset n via team goals (passed through rows actual outcomes)
            continue
        # actual home win & goals from dataset outcome sums
        hgoal = g.loc[g["home_ds"].fillna(0).astype(int) == 1, "y_goals_ds"].dropna()
        agoal = g.loc[g["home_ds"].fillna(0).astype(int) == 0, "y_goals_ds"].dropna()
        if len(hgoal) and len(agoal):
            # sum unique player goals (rows unique gid-pid)
            gu = g.drop_duplicates("pid")
            hg = float(gu.loc[gu["home_ds"].fillna(0).astype(int) == 1, "y_goals_ds"].sum())
            ag = float(gu.loc[gu["home_ds"].fillna(0).astype(int) == 0, "y_goals_ds"].sum())
            home_won = hg > ag
            for ea in ev:
                is_h = ea["is_home"]
                team_bool = sim["home_win"] if is_h == 1 else ~sim["home_win"]
                team_act = home_won if is_h == 1 else (not home_won)
                p_team_mkt = cpm if is_h == 1 else (1.0 - cpm)
                joint_team.append({"gid": gid, "date": ea["date"],
                                   "y": float(ea["y"] * team_act),
                                   "p_model": float(np.mean(ea["bool"] & team_bool)),
                                   "p_market": float(ea["p_mkt"] * p_team_mkt)})
    model_cols = {"p_yes_sim": np.clip(p_yes, 1e-6, 1 - 1e-6)}
    tr["p_yes_sim"] = model_cols["p_yes_sim"]
    # contracts expanded both sides
    out = []
    d = tr
    y = d["y"].to_numpy(float)
    pm = d["market_p"].to_numpy(float)
    pmodel = d["p_yes_sim"].to_numpy(float)
    for side_yes in (1, 0):
        x = d[["gid", "pid", "date", "season", "stat", "line", "k"]].copy()
        x["side_yes"] = side_yes
        x["y"] = y if side_yes == 1 else 1 - y
        x["p_market"] = pm if side_yes == 1 else 1 - pm
        x["p_model"] = pmodel if side_yes == 1 else 1 - pmodel
        out.append(x)
    con = pd.concat(out, ignore_index=True)
    return con, pd.DataFrame(joint_pairs), pd.DataFrame(joint_team)


# ===========================================================================
# F3 Dec-2026 real Kalshi panel
# ===========================================================================
def parse_nba_box():
    rows = []
    team_rows = []
    name_pid = {}
    for p in sorted(glob.glob(str(BOX_NBA / "*.json"))):
        d = json.load(open(p))
        raw_date = str(d.get("date", ""))
        try:
            dt = pd.Timestamp(raw_date.replace("Z", "+00:00")).tz_convert("America/Los_Angeles")
            date = dt.strftime("%Y-%m-%d")
        except Exception:
            date = raw_date[:10]
        gid = str(d.get("id", ""))
        plist = d.get("players", []) or []
        if len(plist) < 2:
            continue
        order = [int(t.get("displayOrder", i + 1) or (i + 1)) for i, t in enumerate(plist)]
        home_i = int(np.argmax(order))  # displayOrder 2 = home
        away_i = 1 - home_i if len(plist) == 2 else (0 if home_i != 0 else 1)
        home = plist[home_i]["team"]["abbreviation"]
        away = plist[away_i]["team"]["abbreviation"]
        team_score = {}
        team_tot = {}
        for i, tobj in enumerate(plist):
            team = tobj["team"]["abbreviation"]
            pts = reb = ast = tpm = 0.0
            for st in tobj.get("statistics", []):
                names = st.get("names", [])
                nidx = {nm: ii for ii, nm in enumerate(names)}
                for a in st.get("athletes", []):
                    if a.get("didNotPlay"):
                        continue
                    vals = a.get("stats", []) or []

                    def gv(*keys):
                        for k in keys:
                            if k in nidx and nidx[k] < len(vals):
                                return vals[nidx[k]]
                        return None

                    def num(x):
                        try:
                            return float(x)
                        except Exception:
                            return 0.0

                    pv = num(gv("PTS", "points"))
                    rv = num(gv("REB", "rebounds"))
                    av = num(gv("AST", "assists"))
                    tp = gv("3PT")
                    tv = 0.0
                    if tp is not None:
                        try:
                            tv = float(str(tp).split("-")[0])
                        except Exception:
                            tv = 0.0
                    pts += pv; reb += rv; ast += av; tpm += tv
                    nm = a.get("athlete", {}).get("displayName", "")
                    nk = norm_name(nm)
                    pid = str(a.get("athlete", {}).get("id", ""))
                    if nk:
                        name_pid.setdefault(nk, pid)
                    mins = num(gv("MIN", "minutes"))
                    dnp = bool(a.get("didNotPlay"))
                    opp = away if team == home else home
                    tm = 0.0
                    rows.append({"gid": gid, "date": date, "pid": pid, "name_norm": nk,
                                 "player": nm, "team": team, "starter": int(bool(a.get("starter"))),
                                 "dnp": int(dnp), "min": mins, "pts": pv, "reb": rv,
                                 "ast": av, "tpm": tv, "margin": tm,
                                 "home": int(team == home), "opp": opp})
            team_score[team] = pts
            team_tot[team] = (pts, reb, ast, tpm)
        home_score = team_score.get(home, 0.0)
        away_score = team_score.get(away, 0.0)
        # fix margins now that team scores are known
        for tr in rows[-sum(len(t.get("statistics", [{}])[0].get("athletes", [])) for t in plist):]:
            team = tr["team"]
            opp = away if team == home else home
            tr["margin"] = (home_score - away_score) if team == home else (away_score - home_score)
        for i, tobj in enumerate(plist):
            team = tobj["team"]["abbreviation"]
            opp = away if team == home else home
            tm = (home_score - away_score) if team == home else (away_score - home_score)
            team_rows.append({"gid": gid, "date": date, "team": team, "opp": opp,
                              "home": int(team == home), "pts": team_score.get(team, 0.0),
                              "opp_pts": team_score.get(opp, 0.0), "margin": tm,
                              "periods": 4, "pace": np.nan})
    box = pd.DataFrame(rows)
    bt = pd.DataFrame(team_rows)
    return box, bt


def parse_combos_dec(months=("2026-12",)):
    recs = []
    with open(COMBO_JSONL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            if not any(str(d.get("placed_at", "")).startswith(m) for m in months):
                continue
            slate = str(d.get("slate_date", ""))[:10]
            for lg in d.get("legs", []) or []:
                if not isinstance(lg, dict):
                    continue
                sp = str(lg.get("sport", "")).lower()
                if sp not in ("nba", "nhl"):
                    continue
                recs.append((slate, lg))
    return recs


def build_f3_legs_nba(box, bteam_df, base, params_all, pf, tg):
    recs = parse_combos_dec()
    series_stat = {
        "KXNBAREB": "reb", "KXNBAREBPROT": "reb", "KXNBAPTS": "pts", "KXNBAPTSPROT": "pts",
        "KXNBA3PT": "tpm", "KXNBA3PTPROT": "tpm", "KXNBAAST": "ast", "KXNBAASTPROT": "ast",
    }
    # combined causal prior table historical pf + box
    pn = base[["pid", "player"]].drop_duplicates("pid").copy()
    pn["name_norm"] = pn["player"].map(norm_name)
    pid2name = dict(zip(pn["pid"].astype(str), pn["name_norm"]))
    name2pid = {}
    for nm, pid in zip(pn["name_norm"], pn["pid"].astype(str)):
        name2pid.setdefault(nm, pid)
    hist = pf[["gid", "pid", "date", "season", "team", "starter", "min", "pts", "reb", "ast", "tpm",
               "margin", "pf"]].copy()
    hist["name_norm"] = hist["pid"].astype(str).map(pid2name)
    bx = box.copy()
    bx["pid"] = bx["name_norm"].map(lambda k: name2pid.get(k, "bx:" + k))
    bx2 = bx[["gid", "pid", "date", "name_norm", "team", "starter", "min", "pts", "reb", "ast", "tpm",
              "margin", "pf"]].copy() if "pf" in bx.columns else bx.assign(pf=np.nan)[
        ["gid", "pid", "date", "name_norm", "team", "starter", "min", "pts", "reb", "ast", "tpm",
         "margin", "pf"]].copy()
    bx2["season"] = "2026-27"
    comb = pd.concat([hist, bx2], ignore_index=True)
    comb = comb[~comb["date"].astype(str).str.slice(5, 10).isin(BAD_MMDD)].copy()
    comb = add_player_priors(comb)
    # team combined for spread/pace proxy
    hist_team = tg[["gid", "date", "team", "margin", "periods", "pace", "season", "home"]].copy()
    bteam = bteam_df[["gid", "date", "team", "margin", "periods", "home", "pace"]].copy()
    bteam["season"] = "2026-27"
    comb_t = pd.concat([hist_team, bteam], ignore_index=True)
    comb_t = comb_t[~comb_t["date"].astype(str).str.slice(5, 10).isin(BAD_MMDD)].copy()
    comb_t = add_team_priors(comb_t)
    comb_t["prior_pace"] = comb_t.groupby("team", sort=False)["pace"].transform(
        lambda s: s.shift(1).rolling(20, min_periods=3).mean())
    # name -> box row (current game) for odds/settlement
    box_key = {}
    for r in box.itertuples(index=False):
        box_key[(str(r.date)[:10], r.name_norm)] = r
    comb_pk = comb[["date", "name_norm", "prior_n", "prior_min_mean", "prior_min_sd",
                    "prior_starter_rate", "prior_sum_min", "prior_sum_pf"] +
                   [f"prior_sum_{s}" for s in STATS_NBA]].drop_duplicates(["date", "name_norm"])
    team_pk = comb_t[["date", "team", "prior_rating", "prior_pace"]].drop_duplicates(["date", "team"])

    def parse_line(lg):
        if lg.get("line") is not None:
            try:
                return float(lg["line"])
            except Exception:
                pass
        m = re.search(r":\s*(\d+(?:\.\d+)?)\+", str(lg.get("title", "")))
        if m:
            return float(m.group(1))
        m = re.search(r"(\d+(?:\.\d+)?)\+", str(lg.get("title", "")))
        return float(m.group(1)) if m else None

    legs = []
    for slate, lg in recs:
        if str(lg.get("sport", "")).lower() != "nba":
            continue
        st = series_stat.get(str(lg.get("series", "")))
        line = parse_line(lg)
        if st is None or line is None:
            continue
        date = str(slate)[:10]
        nk = norm_name(lg.get("player", ""))
        br = box_key.get((date, nk))
        if br is None:
            continue
        if int(br.dnp) == 1 or not np.isfinite(br.min) or br.min <= 0:
            continue
        actual = getattr(br, st)
        if not np.isfinite(actual):
            continue
        side = str(lg.get("side", "")).lower()
        if side not in ("yes", "no"):
            continue
        ask = lg.get("ask")
        bid = lg.get("bid")
        if ask is None or bid is None:
            continue
        spread = float(ask) - float(bid) if lg.get("spread") is None else float(lg.get("spread"))
        T = int(math.ceil(line - 1e-9))
        hit = (1 if actual >= T else 0) if side == "yes" else (1 if actual < T else 0)
        legs.append({"sport": "NBA", "date": date, "gid": str(br.gid), "pid": str(br.pid),
                     "player": lg.get("player"), "name_norm": nk, "team": br.team,
                     "opp": br.opp, "home": int(br.home), "stat": st, "line": float(line),
                     "T": T, "side_yes": int(side == "yes"), "y": int(hit),
                     "ask": float(ask), "bid": float(bid), "spread": spread,
                     "live": bool(lg.get("live")) if lg.get("live") is not None else False,
                     "actual": float(actual), "series": str(lg.get("series", "")),
                     "ticker": str(lg.get("ticker", ""))})
    df = pd.DataFrame(legs)
    if len(df) == 0:
        return df
    df = df[~df["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    df = df[df["spread"] <= SPREAD_MAX + 1e-9].copy()
    df = df[~df["live"]].copy()
    df = df.drop_duplicates(["date", "gid", "name_norm", "stat", "line", "side_yes", "ask", "bid"]).reset_index(drop=True)
    # attach priors and team anchors
    d = df.merge(comb_pk, on=["date", "name_norm"], how="left")
    d = d.merge(team_pk.rename(columns={"team": "team", "prior_rating": "t_rating", "prior_pace": "t_pace"}),
                on=["date", "team"], how="left")
    d = d.merge(team_pk.rename(columns={"team": "opp", "prior_rating": "o_rating", "prior_pace": "o_pace"}),
                on=["date", "opp"], how="left")
    league_pace = 100.7
    d["spread_proxy_home"] = np.where(d["home"].fillna(0).astype(int) == 1,
                                      (d["t_rating"] - d["o_rating"]) + 2.5,
                                      (d["t_rating"] - d["o_rating"]) - 2.5)
    # use home team's rating from perspective: if player away, home is opp
    d["spread_proxy_home"] = np.where(d["home"].fillna(0).astype(int) == 1,
                                      (d["t_rating"].fillna(0) - d["o_rating"].fillna(0)) + 2.5,
                                      (d["o_rating"].fillna(0) - d["t_rating"].fillna(0)) + 2.5)
    d["pace_game"] = d[["t_pace", "o_pace"]].mean(axis=1).fillna(league_pace)
    # simulate games
    lr = params_all["league_rate"]
    disp = params_all["dispersion"]
    p_yes_side_model = np.full(len(d), np.nan)
    rng = np.random.default_rng(SEED + 909)
    for gid, g in d.groupby("gid", sort=False):
        g = g.reset_index().rename(columns={"index": "orig_idx"})
        sp = float(g["spread_proxy_home"].iloc[0])
        pace = float(g["pace_game"].iloc[0])
        pl = g.drop_duplicates("pid")[["pid", "team", "home", "prior_min_mean", "prior_min_sd",
                                      "prior_starter_rate", "prior_sum_min", "prior_sum_pf"]].copy()
        pl["pid"] = pl["pid"].astype(str)
        pl["is_home"] = pl["home"].fillna(0).astype(int)
        pl["prior_min_mean"] = pl["prior_min_mean"].fillna(24.0)
        pl["prior_starter_rate"] = pl["prior_starter_rate"].fillna(0.4)
        st_rows = []
        for r in g.itertuples(index=False):
            s = str(r.stat)
            psm = float(r.prior_sum_min) if np.isfinite(r.prior_sum_min) else 0.0
            pss = float(getattr(r, f"prior_sum_{s}")) if np.isfinite(getattr(r, f"prior_sum_{s}")) else 0.0
            rate = float(np.clip((pss + K_SHRINK_RATE * lr[s]) / (psm + K_SHRINK_RATE), 1e-4, 5.0))
            st_rows.append({"pid": str(r.pid), "stat": s, "rate": rate, "r": disp[s]["r"],
                            "scale": disp[s]["scale"], "row_idx": int(r.orig_idx), "is_home": int(r.home)})
        stats_df = pd.DataFrame(st_rows).drop_duplicates(["pid", "stat"])
        # keep only one row per pid-stat in sim; map back
        sim = sim_nba_game({"players": pl, "stats": stats_df}, sp, pace, params_all, rng, N_SIM)
        cs = sim["sorted"]
        for r in g.itertuples(index=False):
            key = (str(r.pid), str(r.stat))
            if key not in cs:
                continue
            p_over = 1.0 - float(np.searchsorted(cs[key], int(r.T), side="left")) / N_SIM
            p_yes_side_model[int(r.orig_idx)] = p_over if int(r.side_yes) == 1 else (1.0 - p_over)
    d["p_model_side"] = np.clip(p_yes_side_model, 1e-6, 1 - 1e-6)
    return d


def parse_nhl_box():
    rows = []
    for p in sorted(glob.glob(str(REPO / "data/raw/nhl_box" / "*.json"))):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        date = str(d.get("gameDate", ""))[:10]
        gid = str(d.get("id", ""))
        pb = d.get("playerByGameStats", {}) or {}
        away = (d.get("awayTeam", {}) or {}).get("abbrev")
        home = (d.get("homeTeam", {}) or {}).get("abbrev")
        for side_key, team, opp, is_h in [("awayTeam", away, home, 0), ("homeTeam", home, away, 1)]:
            if team is None or side_key not in pb:
                continue
            for grp, lst in (pb.get(side_key, {}) or {}).items():
                if not isinstance(lst, list):
                    continue
                for a in lst:
                    if not isinstance(a, dict):
                        continue
                    nm = (a.get("name", {}) or {}).get("default", "")
                    nk = norm_name(nm)
                    parts = nk.split()
                    ini = parts[0][:1] if parts else ""
                    sur = parts[-1] if parts else ""
                    toi = a.get("toi", "0:00")
                    try:
                        mm, ss = str(toi).split(":")
                        mins = float(mm) + float(ss) / 60.0
                    except Exception:
                        mins = 0.0
                    rows.append({
                        "gid": gid, "date": date, "pid": str(a.get("playerId", "")),
                        "name": nm, "initial": ini, "surname": sur, "team": team, "opp": opp,
                        "home": is_h, "goals": float(a.get("goals", 0) or 0),
                        "assists": float(a.get("assists", 0) or 0),
                        "points": float(a.get("points", 0) or 0),
                        "sog": float(a.get("sog", 0) or 0), "toi": mins,
                    })
    return pd.DataFrame(rows)


def build_f3_legs_nhl(n, params_all):
    recs = parse_combos_dec()
    series_stat = {"KXNHLPTS": "points", "KXNHLGOAL": "goals", "KXNHLSOG": "sog"}
    box = parse_nhl_box()
    # prior feature lookup: latest dataset row before leg date per pid (and surname fallback)
    nd_all = n.copy()
    nd_all["date"] = nd_all["date"].astype(str).str.slice(0, 10)
    nd_all["surname"] = nd_all["name"].map(lambda x: (norm_name(x).split() or [""])[-1])
    nd_all = nd_all.sort_values(["pid", "date"], kind="mergesort")
    # last pre-date row map can be done per lookup via searchsorted-like grouped dict
    pk = {}
    for pid, g in nd_all.groupby("pid", sort=False):
        pk[str(pid)] = g
    nd_202627 = nd_all[nd_all["season"] == "2026-27"].copy()
    nd26_key = {}
    for r in nd_202627.itertuples(index=False):
        nd26_key.setdefault((str(r.team), r.surname, (norm_name(r.name).split() or [""])[0][:1]), r)

    def parse_line(lg):
        if lg.get("line") is not None:
            try:
                return float(lg["line"])
            except Exception:
                pass
        m = re.search(r":\s*(\d+(?:\.\d+)?)\+", str(lg.get("title", "")))
        if m:
            return float(m.group(1))
        m = re.search(r"(\d+(?:\.\d+)?)\+", str(lg.get("title", "")))
        return float(m.group(1)) if m else None

    # box lookup by (date, team, surname, initial) and surname-only
    box_key = {}
    box_sur = {}
    for r in box.itertuples(index=False):
        key = (r.date, r.team, r.surname, r.initial)
        box_key[key] = r
        box_sur.setdefault((r.date, r.team, r.surname), []).append(r)

    def get_prior(pid, date, team, surname, initial):
        g = pk.get(str(pid))
        if g is not None:
            sub = g[g["date"] < date]
            if len(sub):
                return sub.iloc[-1]
        r = nd26_key.get((team, surname, initial))
        if r is not None:
            return r
        return None

    legs = []
    for slate, lg in recs:
        if str(lg.get("sport", "")).lower() != "nhl":
            continue
        st = series_stat.get(str(lg.get("series", "")))
        line = parse_line(lg)
        if st is None or line is None:
            continue
        date = str(slate)[:10]
        full = norm_name(lg.get("player", ""))
        parts = full.split()
        if not parts:
            continue
        surname = parts[-1]
        initial = parts[0][:1]
        team = str(lg.get("team") or "")
        if not team or team.lower() == "none":
            tk = str(lg.get("ticker", ""))
            segs = tk.split("-")
            if len(segs) >= 3 and len(segs[2]) >= 3:
                team = segs[2][:3]
            elif len(segs) >= 2 and len(segs[1]) >= 10:
                team = segs[1][7:10]
        br = box_key.get((date, team, surname, initial))
        if br is None:
            cand = box_sur.get((date, team, surname), [])
            br = cand[0] if cand else None
        if br is None:
            continue
        if not np.isfinite(br.toi) or br.toi <= 0:
            continue
        actual = float(getattr(br, st))
        side = str(lg.get("side", "")).lower()
        if side not in ("yes", "no"):
            continue
        ask = lg.get("ask"); bid = lg.get("bid")
        if ask is None or bid is None:
            continue
        spread = float(ask) - float(bid) if lg.get("spread") is None else float(lg.get("spread"))
        T = int(math.ceil(line - 1e-9))
        hit = (1 if actual >= T else 0) if side == "yes" else (1 if actual < T else 0)
        pr = get_prior(br.pid, date, team, surname, initial)
        if pr is None:
            continue
        legs.append({
            "sport": "NHL", "date": date, "gid": str(br.gid), "pid": str(br.pid),
            "player": lg.get("player"), "team": team, "home_ds": int(br.home),
            "opp_ds": br.opp, "stat": st, "line": float(line), "T": T, "side_yes": int(side == "yes"),
            "y": int(hit), "ask": float(ask), "bid": float(bid), "spread": spread,
            "live": bool(lg.get("live")) if lg.get("live") is not None else False,
            "actual": float(actual),
            "toi_prior_ds": pr.get("toi_prior", np.nan), "cur_toi_ds": br.toi,
            "goal_rate60_prior_ds": pr.get("goal_rate60_prior", np.nan),
            "assist_rate60_prior_ds": pr.get("assist_rate60_prior", np.nan),
            "sog_rate60_prior_ds": pr.get("sog_rate60_prior", np.nan),
            "team_sog_f10_ds": pr.get("team_sog_f10", 30.0),
            "team_gf10": pr.get("team_gf10", 3.0), "team_ga10": pr.get("team_ga10", 3.0),
            "ticker": str(lg.get("ticker", "")),
        })
    df = pd.DataFrame(legs)
    if len(df) == 0:
        return df
    df = df[~df["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    df = df[df["spread"] <= SPREAD_MAX + 1e-9].copy()
    df = df[~df["live"]].copy()
    df = df.drop_duplicates(["date", "gid", "pid", "stat", "line", "side_yes", "ask", "bid"]).reset_index(drop=True)
    # prior-based game anchors (closing team lines unavailable for Dec 17-22 locally)
    for gid, g in df.groupby("gid", sort=False):
        h = g[g["home_ds"] == 1]
        a = g[g["home_ds"] == 0]
        # use available prior team goal rates; fallback league 3.05
        gf_h = float(pd.to_numeric(h["team_gf10"], errors="coerce").mean()) if len(h) else 3.05
        ga_h = float(pd.to_numeric(h["team_ga10"], errors="coerce").mean()) if len(h) else 3.05
        gf_a = float(pd.to_numeric(a["team_gf10"], errors="coerce").mean()) if len(a) else 3.05
        ga_a = float(pd.to_numeric(a["team_ga10"], errors="coerce").mean()) if len(a) else 3.05
        if not np.isfinite(gf_h): gf_h = 3.05
        if not np.isfinite(ga_h): ga_h = 3.05
        if not np.isfinite(gf_a): gf_a = 3.05
        if not np.isfinite(ga_a): ga_a = 3.05
        exp_h = np.clip(0.5 * (gf_h + ga_a) + 0.15, 1.8, 4.8)
        exp_a = np.clip(0.5 * (gf_a + ga_h) - 0.05, 1.8, 4.8)
        tot = float(np.clip(exp_h + exp_a, 4.0, 8.5))
        p_home = float(expit(2.0 * (exp_h - exp_a)))
        df.loc[g.index, "close_tot_ds"] = tot
        df.loc[g.index, "close_p_ml_ds"] = p_home
    disp = params_all["dispersion"]
    p_side = np.full(len(df), np.nan)
    rng = np.random.default_rng(SEED + 1001)
    for gid, g in df.groupby("gid", sort=False):
        g = g.reset_index().rename(columns={"index": "orig_idx"})
        cpm = float(g["close_p_ml_ds"].iloc[0])
        ctot = float(g["close_tot_ds"].iloc[0])
        pl = g.drop_duplicates("pid")[["pid", "team", "home_ds", "toi_prior_ds", "cur_toi_ds",
                                      "team_sog_f10_ds"]].copy()
        pl["pid"] = pl["pid"].astype(str)
        pl["is_home"] = pl["home_ds"].astype(int)
        pl["team_sog_f10"] = pl["team_sog_f10_ds"].fillna(30.0)
        st_rows = []
        for r in g.itertuples(index=False):
            st = str(r.stat)
            if st == "points":
                st_rows.append({"pid": str(r.pid), "stat": "points", "rate": 0.0,
                                "r": disp["goals"]["r"], "scale": 1.0, "is_home": int(r.home_ds),
                                "goal_rate": float(r.goal_rate60_prior_ds) if np.isfinite(r.goal_rate60_prior_ds) else 0.0,
                                "assist_rate": float(r.assist_rate60_prior_ds) if np.isfinite(r.assist_rate60_prior_ds) else 0.0})
            elif st == "sog":
                st_rows.append({"pid": str(r.pid), "stat": "sog",
                                "rate": float(r.sog_rate60_prior_ds) if np.isfinite(r.sog_rate60_prior_ds) else 0.0,
                                "r": disp["sog"]["r"], "scale": disp["sog"]["scale"], "is_home": int(r.home_ds),
                                "goal_rate": 0.0, "assist_rate": 0.0})
            elif st == "goals":
                st_rows.append({"pid": str(r.pid), "stat": "goals",
                                "rate": float(r.goal_rate60_prior_ds) if np.isfinite(r.goal_rate60_prior_ds) else 0.0,
                                "r": disp["goals"]["r"], "scale": disp["goals"]["scale"], "is_home": int(r.home_ds),
                                "goal_rate": 0.0, "assist_rate": 0.0})
        stats_df = pd.DataFrame(st_rows).drop_duplicates(["pid", "stat"])
        sim = sim_nhl_game({"players": pl, "stats": stats_df}, cpm, ctot, params_all, rng, N_SIM)
        for r in g.itertuples(index=False):
            key = (str(r.pid), str(r.stat))
            if key not in sim["counts"]:
                continue
            p_over = 1.0 - float(np.searchsorted(sim["counts"][key], int(r.T), side="left")) / N_SIM
            p_side[int(r.orig_idx)] = p_over if int(r.side_yes) == 1 else (1.0 - p_over)
    df["p_model_side"] = np.clip(p_side, 1e-6, 1 - 1e-6)
    return df


def json_flt(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except Exception:
        return None


def score_kalshi(df, seed, label):
    if df is None or len(df) == 0:
        return {"label": label, "n": 0, "note": "no legs"}, []
    d = df.copy()
    d["fee"] = kalshi_fee(d["ask"].to_numpy(float))
    d["cost"] = d["ask"] + d["fee"]
    d["trade"] = d["p_model_side"] > (d["ask"] + d["fee"])
    hit = d["y"].to_numpy(float)
    cost = d["cost"].to_numpy(float)
    trade = d["trade"].to_numpy(bool)
    gid = d["gid"].astype(str).to_numpy()
    date = d["date"].astype(str).to_numpy()
    res = {
        "label": label, "n": int(len(d)), "n_traded": int(trade.sum()),
        "n_dates": int(d["date"].nunique()), "n_games": int(d["gid"].nunique()),
        "ask_mean": float(d["ask"].mean()),
        "all_liquid_roi": float((hit * (1 - cost) - (1 - hit) * cost).sum() / cost.sum()) if cost.sum() > 0 else None,
        "model_side_brier": float(np.mean((d["p_model_side"] - hit) ** 2)),
        "ask_brier": float(np.mean((d["ask"] - hit) ** 2)),
        "model_side_logloss": float(-np.mean(hit * np.log(np.clip(d["p_model_side"], 1e-6, 1 - 1e-6)) + (1 - hit) * np.log(np.clip(1 - d["p_model_side"], 1e-6, 1 - 1e-6)))),
        "ask_logloss": float(-np.mean(hit * np.log(np.clip(d["ask"], 1e-6, 1 - 1e-6)) + (1 - hit) * np.log(np.clip(1 - d["ask"], 1e-6, 1 - 1e-6)))),
    }
    r_gid = boot_roi_cluster(hit, cost, trade, gid, seed + 17)
    r_date = boot_roi_cluster(hit, cost, trade, date, seed + 29)
    res["roi_gid"] = r_gid
    res["roi_date"] = r_date
    tests = []
    for tag, r in [("roi_gid", r_gid), ("roi_date", r_date)]:
        tests.append({"test": f"{label}|{tag}", "estimate": r["roi"], "ci95": r["ci95"],
                      "p": r.get("p_le0"), "n": int(trade.sum()), "n_clusters": r.get("n_clusters")})
    return res, tests


# ===========================================================================
# Main
# ===========================================================================
def main():
    WORK.mkdir(parents=True, exist_ok=True)
    out = {"study": "FBQ-367", "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "N_sim": N_SIM, "smoke": SMOKE}
    tests_all = []
    # ---------------- NBA ----------------
    base, d, pf, tg = load_nba()
    nba_folds = {}
    nba_joint = {}
    for fold in FOLDS:
        log(f"=== NBA {fold['name']} train={fold['train']} test={fold['test']} ===")
        params = fit_nba_params(fold["train"], base, d, pf, tg)
        con, jp, js = run_nba_fold(fold, base, d, pf, tg, params)
        res, tests = eval_contracts(con, "p_model", "p_market", seed=SEED + (11 if fold["name"] == "F1" else 22),
                                    label=f"NBA|{fold['name']}|marginal")
        res["params"] = params
        res["n_contracts"] = int(len(con))
        by_stat = {}
        for st in STATS_NBA:
            sub = con[con["stat"] == st]
            if len(sub):
                r2, _ = eval_contracts(sub, "p_model", "p_market", seed=SEED + 5, label=f"NBA|{fold['name']}|{st}")
                by_stat[st] = {k: r2[k] for k in ["n", "brier_model", "brier_market", "log_loss_model",
                                                   "log_loss_market", "dBrier", "dLogLoss", "dBrier_gid", "dLogLoss_date"]}
        res["by_stat"] = by_stat
        nba_folds[fold["name"]] = res
        tests_all.extend(tests)
        # joint
        rj, tj = eval_joint(jp, seed=SEED + 33, label=f"NBA|{fold['name']}|joint_teammate_pairs")
        rs, ts = eval_joint(js, seed=SEED + 44, label=f"NBA|{fold['name']}|joint_spread_x_prop")
        nba_joint[fold["name"]] = {"teammate_pairs": rj, "spread_x_prop": rs}
        tests_all.extend(tj)
        tests_all.extend(ts)
        log(f"  NBA {fold['name']}: n={res['n']} dBrier={res['dBrier']:+.5f} dLL={res['dLogLoss']:+.5f} "
            f"gidCI={res['dBrier_gid']['ci95']} p={res['dBrier_gid']['p_bad']}")
    # ---------------- NHL ----------------
    n, m = load_nhl()
    nhl_folds = {}
    nhl_joint = {}
    for fold in FOLDS:
        log(f"=== NHL {fold['name']} train={fold['train']} test={fold['test']} ===")
        params = fit_nhl_params(fold["train"], n)
        con, jp, jt = run_nhl_fold(fold, m, params)
        res, tests = eval_contracts(con, "p_model", "p_market", seed=SEED + (55 if fold["name"] == "F1" else 66),
                                    label=f"NHL|{fold['name']}|marginal")
        res["params"] = params
        res["n_contracts"] = int(len(con))
        by_stat = {}
        for st in con["stat"].unique():
            sub = con[con["stat"] == st]
            if len(sub):
                r2, _ = eval_contracts(sub, "p_model", "p_market", seed=SEED + 7, label=f"NHL|{fold['name']}|{st}")
                by_stat[str(st)] = {k: r2[k] for k in ["n", "brier_model", "brier_market", "log_loss_model",
                                                       "log_loss_market", "dBrier", "dLogLoss", "dBrier_gid", "dLogLoss_date"]}
        res["by_stat"] = by_stat
        nhl_folds[fold["name"]] = res
        tests_all.extend(tests)
        rj, tj = eval_joint(jp, seed=SEED + 77, label=f"NHL|{fold['name']}|joint_teammate_pairs")
        rt, tt = eval_joint(jt, seed=SEED + 88, label=f"NHL|{fold['name']}|joint_team_x_prop")
        nhl_joint[fold["name"]] = {"teammate_pairs": rj, "team_x_prop": rt}
        tests_all.extend(tj)
        tests_all.extend(tt)
        log(f"  NHL {fold['name']}: n={res['n']} dBrier={res['dBrier']:+.5f} dLL={res['dLogLoss']:+.5f} "
            f"gidCI={res['dBrier_gid']['ci95']} p={res['dBrier_gid']['p_bad']}")
    # ---------------- Pooled marginal across sports per fold ----------------
    pooled = {}
    # construct pooled row arrays from fold summaries by reusing metrics via weighted combination? recompute from contracts unavailable;
    # store combined metrics from NBA/NHL row-level arrays is not kept -> approximate exact pooled from per-sport sums requires arrays.
    # We conservatively treat sports separately for the gate and also report a mean-of-sports view.
    # ---------------- F3 Dec-2026 Kalshi ----------------
    log("=== F3 Dec-2026 real Kalshi ceil-fee ask check ===")
    params_all_nba = fit_nba_params(F3_TRAIN, base, d, pf, tg)
    box, bteam = parse_nba_box()
    f3n = build_f3_legs_nba(box, bteam, base, params_all_nba, pf, tg)
    nba_f3_res, nba_f3_tests = score_kalshi(f3n, SEED + 111, "NBA|F3_dec2026_primary")
    tests_all.extend(nba_f3_tests)
    log(f"  NBA F3: n={nba_f3_res.get('n')} traded={nba_f3_res.get('n_traded')} roi={nba_f3_res.get('roi_date',{}).get('roi') if isinstance(nba_f3_res.get('roi_date'),dict) else None}")
    params_all_nhl = fit_nhl_params(F3_TRAIN, n)
    f3h = build_f3_legs_nhl(n, params_all_nhl)
    nhl_f3_res, nhl_f3_tests = score_kalshi(f3h, SEED + 222, "NHL|F3_dec2026_primary")
    tests_all.extend(nhl_f3_tests)
    log(f"  NHL F3: n={nhl_f3_res.get('n')} traded={nhl_f3_res.get('n_traded')}")
    # combined F3 (NBA + NHL pooled legs)
    if len(f3n) and len(f3h):
        common = ["sport", "date", "gid", "pid", "player", "team", "stat", "line", "T", "side_yes",
                  "y", "ask", "bid", "spread", "p_model_side"]
        f3c = pd.concat([f3n[common], f3h[common]], ignore_index=True)
    else:
        f3c = f3n if len(f3n) else f3h
    comb_f3_res, comb_f3_tests = score_kalshi(f3c, SEED + 333, "NBA+NHL|F3_dec2026_primary")
    tests_all.extend(comb_f3_tests)
    # ---------------- Multiplicity ----------------
    pv = [t["p"] for t in tests_all]
    hq, bhq = bh_holm(pv)
    for i, t in enumerate(tests_all):
        t["p_holm"] = safe(hq[i]) if i < len(hq) else None
        t["q_bh"] = safe(bhq[i]) if i < len(bhq) else None
    bh_sig = int(sum(1 for t in tests_all if (t["q_bh"] is not None and t["q_bh"] <= 0.05)))
    holm_sig = int(sum(1 for t in tests_all if (t["p_holm"] is not None and t["p_holm"] <= 0.05)))
    min_q = min([t["q_bh"] for t in tests_all if t["q_bh"] is not None], default=None)
    # ---------------- Gate ----------------
    def beats_b1(fold_res):
        if fold_res is None:
            return False
        b = fold_res["dBrier_gid"]; l = fold_res["dLogLoss_gid"]
        return (b["ci95"][1] is not None and b["ci95"][1] < 0 and
                l["ci95"][1] is not None and l["ci95"][1] < 0 and
                fold_res["dBrier_date"]["ci95"][1] is not None and fold_res["dBrier_date"]["ci95"][1] < 0 and
                fold_res["dLogLoss_date"]["ci95"][1] is not None and fold_res["dLogLoss_date"]["ci95"][1] < 0)

    def beats_b1_any(fold_res, joint_map):
        ok = beats_b1(fold_res)
        for key, jr in joint_map.items():
            if jr and jr.get("dBrier_gid", {}).get("ci95", [None, None])[1] is not None:
                if (jr["dBrier_gid"]["ci95"][1] < 0 and jr["dLogLoss_gid"]["ci95"][1] < 0 and
                        jr["dBrier_date"]["ci95"][1] < 0 and jr["dLogLoss_date"]["ci95"][1] < 0):
                    ok = True
        return ok
    positive_roi = (safe((comb_f3_res.get("roi_date", {}) or {}).get("roi")) or 0.0) > 0
    edge = bool(beats_b1(nba_folds["F1"]) and beats_b1(nba_folds["F2"]) and
                beats_b1(nhl_folds["F1"]) and beats_b1(nhl_folds["F2"]) and positive_roi)
    deployable = bool((beats_b1_any(nba_folds["F1"], nba_joint["F1"]) and beats_b1_any(nba_folds["F2"], nba_joint["F2"])) or
                      (beats_b1_any(nhl_folds["F1"], nhl_joint["F1"]) and beats_b1_any(nhl_folds["F2"], nhl_joint["F2"])))
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    out.update({
        "data_audit": {
            "nba_base_rows": int(len(d)), "nba_base_gids": int(d["gid"].nunique()),
            "nba_base_seasons": {str(k): int(v) for k, v in d["season"].value_counts().items()},
            "nhl_dataset_rows": int(len(n)), "nhl_dataset_gids": int(n["gid"].nunique()),
            "nhl_dataset_seasons": {str(k): int(v) for k, v in n["season"].value_counts().items()},
            "nhl_contract_rows": int(len(m)),
            "nba_box_games": int(box["gid"].nunique()) if len(box) else 0,
            "nba_box_dates": [str(box["date"].min()), str(box["date"].max())] if len(box) else None,
            "nhl_box_rows_2026_27": int((n["season"] == "2026-27").sum()),
            "nhl_2026_27_max_date": str(n[n["season"] == "2026-27"]["date"].max()) if (n["season"] == "2026-27").any() else None,
            "coverage_note": "NBA F1/F2 pregame team anchor uses rating-derived spread_proxy_home + pace_game (no historical closing team spread/total field in local derived tables); NHL uses closing close_p_ml and close_tot. NHL F1/F2 contracts cover points & SOG only (no goals prop market rows locally); goals simulated and evaluated on Dec-2026 Kalshi panel where KXNHLGOAL legs exist.",
            "nov2829_excluded": True,
        },
        "nba_folds": nba_folds,
        "nhl_folds": nhl_folds,
        "nba_joint": nba_joint,
        "nhl_joint": nhl_joint,
        "f3_dec2026": {
            "nba": nba_f3_res, "nhl": nhl_f3_res, "combined": comb_f3_res,
            "nba_params_all": params_all_nba,
            "nhl_params_all": params_all_nhl,
        },
        "multiplicity": {
            "n_tests": len(tests_all), "bh_q_le_0_05_count": bh_sig,
            "holm_le_0_05_count": holm_sig, "min_bh_q": safe(min_q),
            "tests": tests_all,
        },
        "verdict": verdict,
        "edge": edge,
        "deployable_fix": deployable,
        "gate": {
            "beats_b1_nba_F1": beats_b1(nba_folds["F1"]),
            "beats_b1_nba_F2": beats_b1(nba_folds["F2"]),
            "beats_b1_nhl_F1": beats_b1(nhl_folds["F1"]),
            "beats_b1_nhl_F2": beats_b1(nhl_folds["F2"]),
            "positive_f3_roi": positive_roi,
        },
    })
    out = json_clean(out)
    if SMOKE:
        out["verdict"]="SMOKE"
    if SMOKE:
        with open(HERE / (STEM + "_smoke.json"), "w") as fh:
            json.dump(out, fh, indent=2)
        log("smoke output written")
    else:
        with open(OUT_JSON, "w") as fh:
            json.dump(out, fh, indent=2)
        log(f"wrote {OUT_JSON}; verdict={verdict}")
        write_report(out)
        append_master(out)


def write_report(out):
    L = []
    A = L.append
    da = out["data_audit"]
    A("# FBQ-367: Possession- & Stint-Level Game-Script Monte Carlo Simulator (NBA & NHL)\n")
    A(f"- **Verdict:** **{out['verdict']}** (EDGE={out['edge']}, DEPLOYABLE_FIX={out['deployable_fix']})")
    A(f"- **Generated:** {out['generated_at']}")
    A(f"- **Simulator settings:** N={out['N_sim']} trajectories/game; NBA 12x4-min stints; NHL 6x10-min stints + empty-net/OT; vectorized NumPy; folds F1/F2 expanding chronological; Nov 28-29 excluded; B=1000 game/date cluster bootstrap; BH/Holm over {out['multiplicity']['n_tests']} tests.\n")
    A("## 1. Data & coverage audit\n")
    A(f"- NBA panel: `fs_nba_base.parquet` rows={da['nba_base_rows']}, gids={da['nba_base_gids']}, seasons={da['nba_base_seasons']}; Nov 28-29 excluded.")
    A(f"- NHL panel: `fs_nhl_dataset.parquet` rows={da['nhl_dataset_rows']}, gids={da['nhl_dataset_gids']}, seasons={da['nhl_dataset_seasons']}; `fs_nhl_contracts_features.parquet` rows={da['nhl_contract_rows']}.")
    A(f"- 2026-27 box coverage: NBA `data/raw/nba_box/` games={da['nba_box_games']} dates={da['nba_box_dates']}; NHL 2026-27 dataset rows={da['nhl_box_rows_2026_27']}, max date={da['nhl_2026_27_max_date']}.")
    A(f"- Coverage note: {da['coverage_note']}")
    A("")
    A("## 2. Structural parameters (fitted on each fold's training seasons only)\n")
    for sport, folds in [("NBA", out["nba_folds"]), ("NHL", out["nhl_folds"])]:
        for fn, r in folds.items():
            p = r["params"]
            if sport == "NBA":
                A(f"- **{sport} {fn}** train={p['train_seasons']}: total=a+b*pace {p['tot_a']:.2f}+{p['tot_b']:.3f}*pace (sd {p['tot_sd']:.2f}); margin=a+b*spread {p['mar_a']:.2f}+{p['mar_b']:.3f}*spread (sd {p['mar_sd']:.2f}); beta_ot={np.round(p['beta_ot'],3).tolist()}; pull_k={p['pull_k']:.3f}; bench_k={p['bench_k']:.3f}; dispersion={ {k:(round(v['r'],1), round(v['scale'],3)) for k,v in p['dispersion'].items()} }.")
            else:
                A(f"- **{sport} {fn}** train={p['train_seasons']}: total=a+b*close_tot {p['tot_a']:.2f}+{p['tot_b']:.3f}*close_tot; goal diff=c0+c1*sqrt(mu)*z(p_home) {p['diff_c0']:.2f}+{p['diff_c1']:.3f}*(sd {p['diff_sd']:.2f}); dispersion={ {k:(round(v['r'],2), round(v['scale'],3)) for k,v in p['dispersion'].items()} }.")
    A("")
    A("## 3. Out-of-sample marginal props vs closing market B1\n")
    A("| Sport | Fold | n contracts | Brier model | Brier B1 | LL model | LL B1 | dBrier | dBrier gid CI95 | dBrier date CI95 | dLL | dLL gid CI95 | dLL date CI95 |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|---|")
    def row(sport, fn, r):
        return (f"| {sport} | {fn} | {r['n']} | {r['brier_model']:.5f} | {r['brier_market']:.5f} | "
                f"{r['log_loss_model']:.5f} | {r['log_loss_market']:.5f} | {r['dBrier']:+.5f} | "
                f"[{r['dBrier_gid']['ci95'][0]:+.5f}, {r['dBrier_gid']['ci95'][1]:+.5f}] | "
                f"[{r['dBrier_date']['ci95'][0]:+.5f}, {r['dBrier_date']['ci95'][1]:+.5f}] | "
                f"{r['dLogLoss']:+.5f} | [{r['dLogLoss_gid']['ci95'][0]:+.5f}, {r['dLogLoss_gid']['ci95'][1]:+.5f}] | "
                f"[{r['dLogLoss_date']['ci95'][0]:+.5f}, {r['dLogLoss_date']['ci95'][1]:+.5f}] |")
    for fn, r in out["nba_folds"].items():
        A(row("NBA", fn, r))
    for fn, r in out["nhl_folds"].items():
        A(row("NHL", fn, r))
    A("")
    A("### Per-stat marginal OOS (dBrier vs B1)\n")
    A("| Sport | Fold | stat | n | Brier model | Brier B1 | dBrier | dLL |")
    A("|---|---|---|---:|---:|---:|---:|---:|")
    for sport, folds in [("NBA", out["nba_folds"]), ("NHL", out["nhl_folds"])]:
        for fn, r in folds.items():
            for st, m in r["by_stat"].items():
                A(f"| {sport} | {fn} | {st} | {m['n']} | {m['brier_model']:.5f} | {m['brier_market']:.5f} | {m['dBrier']:+.5f} | {m['dLogLoss']:+.5f} |")
    A("")
    A("## 4. Joint same-game SGP survival calibration vs independence baseline\n")
    A("| Sport | Fold | Joint type | n pairs | Brier model | Brier indep | LL model | LL indep | dBrier | dBrier gid CI95 | dLL | dLL gid CI95 |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|")
    def jrow(sport, fn, name, r):
        if not r:
            return f"| {sport} | {fn} | {name} | 0 | - | - | - | - | - | - | - | - |"
        return (f"| {sport} | {fn} | {name} | {r['n']} | {r['brier_model']:.5f} | {r['brier_indep_baseline']:.5f} | "
                f"{r['log_loss_model']:.5f} | {r['log_loss_indep_baseline']:.5f} | {r['dBrier']:+.5f} | "
                f"[{r['dBrier_gid']['ci95'][0]:+.5f}, {r['dBrier_gid']['ci95'][1]:+.5f}] | {r['dLogLoss']:+.5f} | "
                f"[{r['dLogLoss_gid']['ci95'][0]:+.5f}, {r['dLogLoss_gid']['ci95'][1]:+.5f}] |")
    for fn, j in out["nba_joint"].items():
        A(jrow("NBA", fn, "teammate_pairs", j.get("teammate_pairs")))
        A(jrow("NBA", fn, "spread_x_prop", j.get("spread_x_prop")))
    for fn, j in out["nhl_joint"].items():
        A(jrow("NHL", fn, "teammate_pairs", j.get("teammate_pairs")))
        A(jrow("NHL", fn, "team_x_prop", j.get("team_x_prop")))
    A("")
    A("## 5. Zero-refit Dec-2026 real Kalshi ceil-fee ask check\n")
    for tag in ["nba", "nhl", "combined"]:
        r = out["f3_dec2026"][tag]
        A(f"- **{tag}**: n={r.get('n', 0)}, liquid (spread<=0.05, non-live, non-DNP) legs, model-selected trades={r.get('n_traded', 0)}; "
          f"model-side Brier={safe(r.get('model_side_brier'))}, ask Brier={safe(r.get('ask_brier'))}; "
          f"all-liquid ROI={safe(r.get('all_liquid_roi'))}; selected ROI gid={safe((r.get('roi_gid') or {}).get('roi'))} "
          f"CI={(r.get('roi_gid') or {}).get('ci95')} (clusters={(r.get('roi_gid') or {}).get('n_clusters')}), "
          f"date={safe((r.get('roi_date') or {}).get('roi'))} CI={(r.get('roi_date') or {}).get('ci95')} "
          f"(clusters={(r.get('roi_date') or {}).get('n_clusters')}).")
    A("")
    A("## 6. Multiplicity (BH / Holm)\n")
    mlt = out["multiplicity"]
    A(f"- Tests={mlt['n_tests']}, BH q<=0.05: {mlt['bh_q_le_0_05_count']}, Holm<=0.05: {mlt['holm_le_0_05_count']}, min BH q={mlt['min_bh_q']}.")
    A("")
    A("| test | estimate | p | q_BH | p_Holm |")
    A("|---|---:|---:|---:|---:|")
    for t in mlt["tests"]:
        if t["test"].startswith(("NBA|F1|marginal|dBrier", "NBA|F2|marginal|dBrier", "NHL|F1|marginal|dLogLoss", "NHL|F2|marginal|dLogLoss")) or "F3_dec2026" in t["test"]:
            A(f"| {t['test']} | {safe(t['estimate'])} | {safe(t['p'])} | {safe(t['q_bh'])} | {safe(t['p_holm'])} |")
    A("")
    A("## 7. Gate decision\n")
    g = out["gate"]
    A(f"- beats_B1 NBA F1={g['beats_b1_nba_F1']}, NBA F2={g['beats_b1_nba_F2']}, NHL F1={g['beats_b1_nhl_F1']}, NHL F2={g['beats_b1_nhl_F2']}, positive Dec-2026 F3 ROI={g['positive_f3_roi']}.")
    A(f"- Verdict: **{out['verdict']}**.")
    A("")
    A("## 8. Mechanism & honest limitations\n")
    A("- The simulator implements genuine endogenous game-script feedback: team margin/total stint paths drive Q4 blowout bench-pull and TOI reduction; NBA foul accumulation removes players; player per-minute NB2 counts scale with simulated team score/pace; NHL goals/shots scale with simulated team totals and empty-net/OT stints; joint probabilities come from the same simulated trajectories, not product-of-marginals.")
    A("- Limitations: no historical closing team spread/total columns exist in the local NBA derived table, so NBA F1/F2 anchors use the pregame rating-derived `spread_proxy_home` and `pace_game` (documented above); NBA F3 uses box-derived causal team rating/pace proxies. NHL F1/F2 contracts only contain points and SOG markets locally; goals are simulated and tested on the Dec-2026 Kalshi legs where KXNHLGOAL exists. Direct player-level off-court substitution schedules are approximated by role-based stint patterns because no local per-possession lineup/on-off stints table exists in the read-only derived inputs.")
    A("- No SQLite database was opened; no bets, live APIs, credentials, or git push.")
    A("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))


def append_master(out):
    lines = [
        f"## FBQ-367 verified summary ({time.strftime('%Y-%m-%d')})",
        f"1. **Verdict:** **{out['verdict']}** (EDGE={out['edge']}, DEPLOYABLE_FIX={out['deployable_fix']}); possession/stint-level Monte Carlo simulator (NBA 12x4-min stints; NHL 6x10-min + empty-net/OT; N={out['N_sim']}/game) with endogenous margin/total -> blowout bench-pull/TOI, foul trouble, team script factors, marginal prop CDFs and trajectory-level joint same-game probabilities; F1 (2023-24 -> 2024-25) and F2 (2023-24..2024-25 -> 2025-26), Nov 28-29 excluded, B=1000 gid+date clustered bootstrap, BH/Holm over {out['multiplicity']['n_tests']} tests.",
        f"2. **NBA OOS vs B1:** F1 n={out['nba_folds']['F1']['n']} Brier {out['nba_folds']['F1']['brier_model']:.5f} vs {out['nba_folds']['F1']['brier_market']:.5f} (dBrier {out['nba_folds']['F1']['dBrier']:+.5f}, gid CI {out['nba_folds']['F1']['dBrier_gid']['ci95']}), LL {out['nba_folds']['F1']['log_loss_model']:.5f} vs {out['nba_folds']['F1']['log_loss_market']:.5f} (d {out['nba_folds']['F1']['dLogLoss']:+.5f}); F2 n={out['nba_folds']['F2']['n']} Brier {out['nba_folds']['F2']['brier_model']:.5f} vs {out['nba_folds']['F2']['brier_market']:.5f} (dBrier {out['nba_folds']['F2']['dBrier']:+.5f}, gid CI {out['nba_folds']['F2']['dBrier_gid']['ci95']}), LL {out['nba_folds']['F2']['log_loss_model']:.5f} vs {out['nba_folds']['F2']['log_loss_market']:.5f} (d {out['nba_folds']['F2']['dLogLoss']:+.5f}).",
        f"3. **NHL OOS vs B1 + joint:** F1 n={out['nhl_folds']['F1']['n']} Brier {out['nhl_folds']['F1']['brier_model']:.5f} vs {out['nhl_folds']['F1']['brier_market']:.5f} (dBrier {out['nhl_folds']['F1']['dBrier']:+.5f}, gid CI {out['nhl_folds']['F1']['dBrier_gid']['ci95']}), LL d {out['nhl_folds']['F1']['dLogLoss']:+.5f}; F2 n={out['nhl_folds']['F2']['n']} Brier {out['nhl_folds']['F2']['brier_model']:.5f} vs {out['nhl_folds']['F2']['brier_market']:.5f} (dBrier {out['nhl_folds']['F2']['dBrier']:+.5f}, gid CI {out['nhl_folds']['F2']['dBrier_gid']['ci95']}), LL d {out['nhl_folds']['F2']['dLogLoss']:+.5f}; joint teammate pairs NBA F1/F2 dBrier {((out['nba_joint']['F1'].get('teammate_pairs') or {}).get('dBrier'))} / {((out['nba_joint']['F2'].get('teammate_pairs') or {}).get('dBrier'))}, NHL F1/F2 {((out['nhl_joint']['F1'].get('teammate_pairs') or {}).get('dBrier'))} / {((out['nhl_joint']['F2'].get('teammate_pairs') or {}).get('dBrier'))}.",
        f"4. **Dec-2026 real Kalshi ceil-fee ask:** NBA n={out['f3_dec2026']['nba'].get('n',0)} selected={out['f3_dec2026']['nba'].get('n_traded',0)} all-liquid ROI={safe(out['f3_dec2026']['nba'].get('all_liquid_roi'))}; NHL n={out['f3_dec2026']['nhl'].get('n',0)} selected={out['f3_dec2026']['nhl'].get('n_traded',0)} all-liquid ROI={safe(out['f3_dec2026']['nhl'].get('all_liquid_roi'))}; combined selected ROI date/gid={safe((out['f3_dec2026']['combined'].get('roi_date') or {}).get('roi'))}/{safe((out['f3_dec2026']['combined'].get('roi_gid') or {}).get('roi'))}; multiplicity BH q<=0.05={out['multiplicity']['bh_q_le_0_05_count']}, min BH q={out['multiplicity']['min_bh_q']}.",
        f"5. **Artifacts:** `{STEM}.py/.json/.md`; read-only derived inputs and read-only real_kalshi_combos.jsonl (no SQLite opened), no raw prediction dumps kept, no bets/APIs/secrets/live processes, no git push.",
        "",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n".join(lines))


if __name__ == "__main__":
    main()
