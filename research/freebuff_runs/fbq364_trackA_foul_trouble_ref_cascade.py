#!/usr/bin/env python3
"""FBQ-364: Next-Gen Track A #2 (CoS-061): Foul-Trouble Cascade & Referee-Crew
Interaction Simulator (NBA player props + NCAAB game totals).

Research only. Read-only inputs:
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fs_ncaab_features.parquet (audit)
  research/freebuff_runs/ncaab_legs.parquet (NCAAB Dec-2026 Kalshi ask panel)
  data/nba_factors/{player_features,team_games,officials}.pkl
  data/nba_factors/summary_slim/*.json (2025-26 PBP; foul-state/substitution audit)
  data/raw/nba_box/*.json (2026-27 box scores)
  data/raw/nba_v2/summary/*.json (2026-27 officials only)
  data/cbb/player_box_*.parquet, data/cbb/closing_lines.parquet, data/cbb/games.parquet
  data/real_kalshi_combos.jsonl (read-only; Dec-2026 NBA single-stat legs)
No SQLite opened. No bets, no live APIs, no secrets, no live processes, no git push.
No raw prediction dumps retained (temp CSVs deleted after frozen eval/blind).

Structural mechanism (NOT a tabular GBDT tweak, NOT FBQ-316):
  1. Strictly causal player foul-rate per minute (prior box pf/min shrunk to train
     league rate), referee-crew whistle multiplier (additive EB referee effects on
     training-season team PF/poss; fallback 1.0 when crew unknown), and opposing
     team foul-drawing multiplier (causal opponent prior FTA/min vs league).
  2. Empirical coach bench-pull transition matrix at 2/3/4/5 fouls estimated from
     2025-26 PBP foul-state -> substitution transitions (regularized), audited.
  3. Exact 4-quarter (plus OT) discrete foul-state Markov cascade per player:
     Q1/Q2 2nd foul -> bench rest of quarter; 3rd in H1 -> bench + Q3 minutes
     reduced 0.6; 4th in Q3 -> bench + Q4 reduced 0.5; 5th -> bench; 6th -> out.
     Produces truncated minutes PMF, P(foul_trouble) and expected minutes lost.
  4. Minutes PMF convolved with NB2/ZINB per-minute stat distributions to score
     full alt-rung contract probabilities against closing market B1 (no-vig).
  5. OOS Brier/log-loss with game- and date-clustered bootstrap (B=1000) and
     BH/Holm over the full family; zero-refit Dec-2026 Kalshi ceil-fee ask ROI.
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
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import betainc, expit
from scipy.stats import nbinom, norm

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
REPO = HERE.parent.parent
BASE_PARQ = HERE / "fs_nba_base.parquet"
PF_PKL = REPO / "data/nba_factors/player_features.pkl"
TG_PKL = REPO / "data/nba_factors/team_games.pkl"
OFF_PKL = REPO / "data/nba_factors/officials.pkl"
PBP_DIR = REPO / "data/nba_factors/summary_slim"
BOX_DIR = REPO / "data/raw/nba_box"
V2_SUMMARY = REPO / "data/raw/nba_v2/summary"
COMBO_JSONL = REPO / "data/real_kalshi_combos.jsonl"
CBB_DIR = REPO / "data/cbb"
NCAAB_LEGS = HERE / "ncaab_legs.parquet"

STUDY = "FBQ-364"
STEM = "fbq364_trackA_foul_trouble_ref_cascade"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq364_work"

SEED = 3642026
B = 1000
BAD_MMDD = ("11-28", "11-29")
STATS = ("pts", "reb", "ast", "tpm")
TAKER = 0.07
SPREAD_MAX = 0.05
GRID = np.arange(0, 54, dtype=float)  # minutes grid 0..53
K_PF = 90.0          # EB pseudo-minutes for player foul rate
K_RATE = 250.0       # EB pseudo-minutes for per-minute stat rate
K_CREW = 25.0        # EB pseudo-games for referee effects
PULL_SHRINK = 20.0   # EB pseudo-events for bench-pull matrix
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
PF_SEASON_MAP = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}
CBB_SEASON_MAP = {2023: "2022-23", 2024: "2023-24", 2025: "2024-25",
                  2026: "2025-26", 2027: "2026-27"}
T0 = time.time()


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


def safe(x):
    if x is None:
        return None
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
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def kalshi_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(TAKER * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    toks = [t for t in re.sub(r"[^a-z ]", " ", s).split()
            if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    holm = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q, holm
    pv = p[ok]
    n = len(pv)
    order = np.argsort(pv)
    ranked = pv[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    ranked = np.minimum(ranked, 1.0)
    out = np.empty(n)
    out[order] = ranked
    q[ok] = out
    vals = pv[order] * (n - np.arange(n))
    vals = np.maximum.accumulate(vals)
    vals = np.minimum(vals, 1.0)
    ho = np.empty(n)
    ho[order] = vals
    holm[ok] = ho
    return q, holm


def boot_mean_diff_cluster(vals, clusters, seed, Bn=B):
    vals = np.asarray(vals, float)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    C = len(uniq)
    if C == 0 or len(vals) == 0:
        return {"estimate": None, "ci95": [None, None], "p_ge0": None, "n_clusters": 0}
    codes = np.asarray(codes, dtype=np.int64)
    sums = np.bincount(codes, weights=vals, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn)
    den = counts @ cnts
    draws = (counts @ sums) / np.maximum(den, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_ge0 = float((np.sum(draws >= 0) + 1) / (Bn + 1))
    return {"estimate": float(vals.mean()), "ci95": [float(lo), float(hi)],
            "p_ge0": p_ge0, "n_clusters": int(C)}


def boot_roi_cluster(hit, cost, trade, clusters, seed, Bn=B):
    hit = np.asarray(hit, float)[trade]
    cost = np.asarray(cost, float)[trade]
    n = len(hit)
    if n == 0:
        return {"n_traded": 0, "roi": None, "ci95": [None, None], "p_le0": None}
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str)[trade], sort=False)
    C = len(uniq)
    num = np.bincount(codes, weights=hit - cost, minlength=C)
    den = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn)
    db = counts @ den
    draws = np.where(db > 0, (counts @ num) / np.maximum(db, 1e-12), np.nan)
    ok = np.isfinite(draws)
    if ok.sum() == 0:
        return {"n_traded": int(n), "roi": safe((hit - cost).sum() / max(cost.sum(), 1e-12)),
                "ci95": [None, None], "p_le0": None}
    lo, hi = np.percentile(draws[ok], [2.5, 97.5])
    p_le0 = float((np.sum(draws[ok] <= 0) + 1) / (ok.sum() + 1))
    return {"n_traded": int(n), "roi": safe((hit - cost).sum() / max(cost.sum(), 1e-12)),
            "ci95": [float(lo), float(hi)], "p_le0": p_le0, "n_clusters": int(C)}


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


# ===========================================================================
# Data loaders (strictly causal priors)
# ===========================================================================
def add_nba_player_priors(pf):
    d = pf.copy()
    for c in ["min", "pf", "fta", "pts", "reb", "ast", "tpm", "starter", "margin"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["date"] = d["date"].astype(str).str.slice(0, 10)
    d = d[~d["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    d = d.sort_values(["pid", "date", "gid"], kind="mergesort").reset_index(drop=True)
    g = d.groupby("pid", sort=False)
    d["prior_n"] = g.cumcount()
    d["prior_sum_min"] = g["min"].cumsum() - d["min"]
    d["prior_sum_pf"] = g["pf"].cumsum() - d["pf"]
    d["prior_sum_fta"] = g["fta"].cumsum() - d["fta"]
    for s in STATS:
        d[f"prior_sum_{s}"] = g[s].cumsum() - d[s]
    d["prior_min_mean"] = d["prior_sum_min"] / d["prior_n"].replace(0, np.nan)
    sd = d.groupby("pid", sort=False)["min"].shift(1)
    roll = sd.groupby(d["pid"], sort=False).rolling(30, min_periods=5).std().reset_index(level=0, drop=True)
    roll.index = d.index
    d["prior_min_sd"] = roll
    st = d.groupby("pid", sort=False)["starter"].shift(1)
    rr = st.groupby(d["pid"], sort=False).rolling(30, min_periods=3).mean().reset_index(level=0, drop=True)
    rr.index = d.index
    d["prior_starter_rate"] = rr
    d["prior_min_mean"] = d["prior_min_mean"].fillna(d["min"].median())
    d["prior_min_sd"] = d["prior_min_sd"].fillna(4.0).clip(1.5, 12.0)
    d["prior_starter_rate"] = d["prior_starter_rate"].fillna(d["starter"])
    return d


def add_nba_team_priors(tg):
    d = tg.copy()
    for c in ["margin", "periods", "starter_min", "bench_min", "tmin", "fta", "pf", "poss"]:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    d["date"] = d["date"].astype(str).str.slice(0, 10)
    d = d[~d["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    d["is_ot"] = (d["periods"] > 4).astype(float)
    d["is_blow"] = (d["margin"].abs() >= 12).astype(float)
    d = d.sort_values(["team", "date", "gid"], kind="mergesort").reset_index(drop=True)
    g = d.groupby("team", sort=False)
    cnt = g.cumcount()
    d["team_prior_n"] = cnt
    for col, out in [("is_ot", "prior_ot_rate"), ("is_blow", "prior_blow_rate"),
                     ("starter_min", "prior_starter_min"), ("margin", "prior_rating")]:
        cs = g[col].cumsum() - d[col]
        v = cs / cnt.replace(0, np.nan)
        v[cnt < 5] = np.nan
        d[out] = v
    for col, out in [("tmin", "prior_sum_tmin"), ("fta", "prior_sum_fta"),
                     ("pf", "prior_sum_pf"), ("poss", "prior_sum_poss")]:
        d[out] = g[col].cumsum() - d[col]
    return d


def load_officials_map():
    omap = {}
    o = pickle.load(open(OFF_PKL, "rb"))
    for r in o.itertuples(index=False):
        omap[str(r.gid)] = [str(x) for x in (r.officials or [])]
    # 2026-27 officials from nba_v2 summary gameInfo
    n_add = 0
    for p in sorted(glob.glob(str(V2_SUMMARY / "*.json"))):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(((d.get("header") or {}).get("id")) or "")
        off = ((d.get("gameInfo") or {}).get("officials")) or []
        names = [str(x.get("fullName") or x.get("displayName") or "") for x in off if isinstance(x, dict)]
        names = [n for n in names if n]
        if gid and names:
            if gid not in omap:
                n_add += 1
            omap[gid] = names
    return omap, n_add


# ===========================================================================
# Referee-crew effects (additive EB on train team-games)
# ===========================================================================
def fit_crew_effects(tg, omap, train_seasons):
    g = (tg[tg["season"].isin(train_seasons)]
         .groupby("gid")
         .agg(pf=("pf", "sum"), fta=("fta", "sum"), poss=("poss", "sum"),
              tmin=("tmin", "sum"), season=("season", "first"))
         .reset_index())
    g["gid"] = g["gid"].astype(str)
    g = g[g["gid"].isin(omap.keys())].copy()
    g["lfoul"] = np.log((g["pf"] + 5.0) / (g["poss"] + 20.0))
    g["lft"] = np.log((g["fta"] + 5.0) / (g["poss"] + 20.0))
    # center within season
    g["rfoul"] = g["lfoul"] - g.groupby("season")["lfoul"].transform("mean")
    g["rft"] = g["lft"] - g.groupby("season")["lft"].transform("mean")

    def _fit(resid_col):
        eff = defaultdict(float)
        refs_per_g = [omap[gid] for gid in g["gid"]]
        y = g[resid_col].to_numpy(float)
        for _ in range(6):
            pred = np.array([sum(eff[r] for r in rs) for rs in refs_per_g])
            rr = y - pred
            num = defaultdict(float)
            den = defaultdict(float)
            for r_list, val in zip(refs_per_g, rr):
                for r in r_list:
                    num[r] += val
                    den[r] += 1.0
            eff = defaultdict(float, {r: num[r] / (den[r] + K_CREW) for r in num})
        return dict(eff)

    return {"foul": _fit("rfoul"), "ft": _fit("rft")}


def crew_multiplier(gid, omap, eff, kind="foul", clip=(0.80, 1.25)):
    rs = omap.get(str(gid))
    if not rs:
        return 1.0
    s = sum(eff.get(r, 0.0) for r in rs)
    return float(np.clip(math.exp(s), clip[0], clip[1]))


# ===========================================================================
# PBP audit: empirical coach bench-pull transition matrix at 2/3/4/5 fouls
# ===========================================================================
FOUL_OK = ("Shooting Foul", "Personal Foul", "Offensive Foul", "Loose Ball Foul",
           "Personal Take Foul", "Away from Play Foul", "Transition Take Foul",
           "Flagrant Foul Type 1", "Flagrant Foul Type 2", "Clear Path Foul")


def _rem_sec(c):
    try:
        mm, ss = str(c).split(":")
        return int(mm) * 60 + int(ss)
    except Exception:
        return None


def pbp_pull_audit():
    log("PBP audit: foul-state -> substitution transitions (summary_slim)")
    fs = sorted(glob.glob(str(PBP_DIR / "*.json")))
    stats = defaultdict(lambda: [0, 0])
    n_games = 0
    n_foul_events = 0
    n_subs = 0
    for f in fs:
        try:
            d = json.load(open(f))
        except Exception:
            continue
        date = _utc_to_et_date(d.get("date", ""))
        if date[5:10] in BAD_MMDD:
            continue
        plays = d.get("plays", []) or []
        if not plays:
            continue
        n_games += 1
        ev = []
        for pl in plays:
            t = pl.get("t", "")
            p = int(pl.get("p", 0) or 0)
            c = _rem_sec(pl.get("c", ""))
            if c is None or p < 1:
                continue
            tab = (p - 1) * 720 + (720 - c)
            if t == "Substitution":
                ath = pl.get("ath", [])
                if len(ath) >= 2:
                    ev.append((tab, p, "sub", str(ath[1]), str(ath[0])))
            elif t in FOUL_OK:
                ath = pl.get("ath", [])
                if ath:
                    ev.append((tab, p, "foul", str(ath[0]), None))
        ev.sort(key=lambda x: (x[0], 0 if x[2] == "foul" else 1))
        subouts = defaultdict(list)
        for tab, p, k, pid, pin in ev:
            if k == "sub":
                subouts[pid].append(tab)
        fouls = Counter()
        for tab, p, k, pid, pin in ev:
            if k != "foul":
                continue
            n_foul_events += 1
            fouls[pid] += 1
            kf = fouls[pid]
            if kf not in (2, 3, 4, 5):
                continue
            pulled = any(0 <= st - tab <= 120 for st in subouts.get(pid, []))
            key = None
            if kf == 2 and p == 1:
                key = "f2_q1"
            elif kf == 2 and p == 2:
                key = "f2_q2"
            elif kf == 3 and p in (1, 2):
                key = "f3_h1"
            elif kf == 4 and p == 3:
                key = "f4_q3"
            elif kf == 4 and p == 4:
                key = "f4_q4"
            elif kf == 5:
                key = "f5_any"
            if key:
                stats[key][0] += 1
                stats[key][1] += int(pulled)
    n_subs = sum(len(v) for v in [])  # placeholder (kept simple)
    raw = {k: {"n": int(v[0]), "pulled_within_120s": int(v[1]),
               "rate": float(v[1] / max(1, v[0]))} for k, v in stats.items()}
    # regularized prior transition matrix (EB shrink toward 0.5)
    prior = {}
    for k, v in raw.items():
        prior[k] = float((v["pulled_within_120s"] + PULL_SHRINK * 0.5) / (v["n"] + PULL_SHRINK))
    return {
        "source": "data/nba_factors/summary_slim/*.json (2025-26 PBP + 2 games 2026-10)",
        "n_games": int(n_games), "n_foul_events": int(n_foul_events),
        "raw_by_state": raw,
        "regularized_prior": prior,
        "matrix": {
            "p2_q1": prior.get("f2_q1", 0.6), "p2_q2": prior.get("f2_q2", 0.45),
            "p3_h1": prior.get("f3_h1", 0.75), "p4_h1": 0.95,
            "p4_q3": prior.get("f4_q3", 0.7), "p4_q4": prior.get("f4_q4", 0.4),
            "p5": prior.get("f5_any", 0.6),
        },
    }


# ===========================================================================
# 4-quarter foul-state Markov cascade -> minutes PMF
# ===========================================================================
def _pull_prob(q, f, P):
    if f >= 6:
        return 1.0
    if q <= 2:
        if f >= 4:
            return P["p4_h1"]
        if f >= 3:
            return P["p3_h1"]
        if f >= 2:
            return P["p2_q1"] if q == 1 else P["p2_q2"]
        return 0.0
    if q == 3:
        if f >= 5:
            return P["p5"]
        if f >= 4:
            return P["p4_q3"]
        return 0.0
    if f >= 5:
        return P["p5"]
    if f >= 4:
        return P["p4_q4"]
    return 0.0


PP_MAT = np.array([[_pull_prob(q, f, {"p2_q1": 0.6, "p2_q2": 0.45, "p3_h1": 0.75,
                                      "p4_h1": 0.95, "p4_q3": 0.7, "p4_q4": 0.4,
                                      "p5": 0.6}) for f in range(7)] for q in range(1, 6)])


def set_pull_matrix(P):
    global PP_MAT
    PP_MAT = np.array([[_pull_prob(q, f, P) for f in range(7)] for q in range(1, 6)])


def quarter_trans(U, bq, lam, q):
    """bq: (U,7) int baseline minutes for each starting foul count f0.
    Returns T (U,7 f0,7 f_end,mx) distribution of minutes played this quarter."""
    bmax = int(bq.max()) if U else 0
    bmax = min(max(bmax, 1), 14)
    mx = bmax + 1
    D = np.zeros((U, 7, 7, 2, mx), dtype=np.float64)
    for f0 in range(7):
        D[:, f0, f0, 1, 0] = 1.0
    p0 = np.exp(-lam)
    p1 = lam * np.exp(-lam)
    p2 = np.clip(1.0 - p0 - p1, 0.0, 1.0)
    pp = PP_MAT[q - 1]
    for s in range(1, bmax + 1):
        can = (bq >= s)[:, :, None]  # (U,7f0,1)
        A_full = D[:, :, :, 1, s - 1]
        A = A_full * can  # (U,7f0,7f)
        D[:, :, :, 1, s - 1] = A_full - A  # consume playing states
        if not np.any(A):
            continue
        Tf = A * p0[:, None, None]
        sh1 = np.zeros_like(A)
        sh1[:, :, 1:7] = A[:, :, 0:6] * p1[:, None, None]
        sh1[:, :, 6] += A[:, :, 6] * p1[:, None]
        Tf += sh1
        sh2 = np.zeros_like(A)
        sh2[:, :, 2:7] = A[:, :, 0:5] * p2[:, None, None]
        sh2[:, :, 6] += (A[:, :, 5] + A[:, :, 6]) * p2[:, None]
        Tf += sh2
        cont = Tf * (1.0 - pp)[None, None, :]
        stop = Tf * pp[None, None, :]
        D[:, :, :, 1, s] += cont
        D[:, :, :, 0, s] += stop
    T = D.sum(axis=3)  # (U,7,7,mx)
    return T


def _combine(P, T):
    """P (U,7,54) minutes-foul dist after prior quarters; T (U,7,7,m)."""
    U = P.shape[0]
    out = np.zeros_like(P)
    mx = T.shape[3]
    for f0 in range(7):
        Pk = P[:, f0, :]
        if not np.any(Pk):
            continue
        for f1 in range(7):
            for m in range(mx):
                t = T[:, f0, f1, m]
                if not np.any(t):
                    continue
                if m == 0:
                    out[:, f1, :] += Pk * t[:, None]
                else:
                    out[:, f1, m:] += Pk[:, :54 - m] * t[:, None]
    return out


def profile_minutes_pm(base_min, lam, pull_params, p_ot):
    """Vectorized 4-quarter+OT foul cascade PMFs for unique profiles.
    base_min, lam: (U,) floats. Returns PM (U,54), mean_min (U,),
    p_lost (U,), p_foul4 (U,), p_foul6 (U,)."""
    set_pull_matrix(pull_params)
    base_min = np.asarray(base_min, float)
    lam = np.clip(np.asarray(lam, float), 0.005, 0.30)
    U = len(base_min)
    bt = np.clip(np.rint(base_min), 1, 48).astype(int)
    # deterministic per-quarter baseline minutes
    bq_all = []
    for q in range(1, 5):
        b = bt // 4 + ((bt % 4) >= q).astype(int)
        bq_all.append(b)

    def bq_eff(q, b):
        # (U,7) baseline minute availability by starting foul count f0
        B = np.repeat(b[:, None], 7, axis=1).astype(float)
        f0 = np.arange(7)[None, :]
        if q == 3:
            B = np.where(f0 >= 3, np.rint(B * 0.6), B)
        if q == 4:
            B = np.where(f0 >= 4, np.rint(B * 0.5), B)
        if q in (1, 2):
            B = np.where(f0 >= 5, np.rint(B * 0.5), B)
        if q == 5:
            B = np.where(f0 >= 4, np.rint(B * 0.5), B)
        B = np.where(f0 >= 6, 0.0, B)
        return np.clip(B, 0, 14).astype(int)

    P = np.zeros((U, 7, 54), dtype=np.float64)
    P[:, 0, 0] = 1.0
    for q in range(1, 5):
        bq = bq_eff(q, bq_all[q - 1])
        T = quarter_trans(U, bq, lam, q)
        P = _combine(P, T)
    PM48 = P.sum(axis=1)
    # OT extension (5 min scaled by baseline share)
    b5 = np.rint(5.0 * bt / 48.0).clip(0, 5).astype(int)
    bq5 = bq_eff(5, b5)
    T5 = quarter_trans(U, bq5, lam, 5)
    P5 = _combine(P, T5)
    PM53 = P5.sum(axis=1)
    PM = (1.0 - p_ot) * PM48 + p_ot * PM53
    PM = PM / np.maximum(PM.sum(axis=1, keepdims=True), 1e-12)
    mean_min = PM @ GRID
    p_lost = PM[:, :].sum(axis=1) - 0.0  # overwritten below
    # probability of foul trouble: minutes below baseline by >=1 (lost a minute)
    lost_mask = (GRID[None, :] < bt[:, None] - 0.5)
    p_lost = (PM * lost_mask).sum(axis=1)
    pf_end = P5.sum(axis=2)  # (U,7) foul-count distribution at game end
    p_foul4 = pf_end[:, 4:].sum(axis=1)
    p_foul6 = pf_end[:, 6]
    return PM, mean_min, p_lost, p_foul4, p_foul6


def fit_dispersion(stats, lam, mins, grid=(4, 6, 8, 10, 12, 16, 20, 30, 50, 80)):
    ok = np.isfinite(stats) & np.isfinite(lam) & np.isfinite(mins) & (mins > 0)
    y = np.asarray(stats, float)[ok]
    mu = np.clip(np.asarray(lam, float)[ok] * np.asarray(mins, float)[ok], 1e-3, 200)
    best_r, best_ll = None, -1e18
    for r in grid:
        p = r / (r + mu)
        ll = nbinom.logpmf(y, r, p).sum()
        if np.isfinite(ll) and ll > best_ll:
            best_ll, best_r = ll, r
    r = float(best_r)
    pred_zero = float(np.mean(nbinom.pmf(0, r, r / (r + mu))))
    obs_zero = float(np.mean(y == 0))
    pi = float(np.clip((obs_zero - pred_zero) / max(1e-6, 1 - pred_zero), 0.0, 0.5))
    return r, pi, int(ok.sum())


def fit_fold_params(train_seasons, pf, tg, omap, pull_prior, base=None):
    log(f"fitting structural params on train seasons {train_seasons}")
    tr = pf[pf["season"].isin(train_seasons)].copy()
    ttg = tg[tg["season"].isin(train_seasons)].copy()
    league_pf_min = float(tr["pf"].sum() / max(tr["min"].sum(), 1.0))
    league_rate = {s: float(tr[s].sum() / max(tr["min"].sum(), 1.0)) for s in STATS}
    # player per-minute stat & foul rates (strictly causal prior sums)
    lam_pf = ((tr["prior_sum_pf"].fillna(0) + K_PF * league_pf_min) /
              (tr["prior_sum_min"].fillna(0) + K_PF)).clip(0.02, 0.20)
    lam_stat = {}
    for s in STATS:
        lam_stat[s] = ((tr[f"prior_sum_{s}"].fillna(0) + K_RATE * league_rate[s]) /
                       (tr["prior_sum_min"].fillna(0) + K_RATE)).clip(1e-4, 5.0)
    disp = {}
    for s in STATS:
        r, pi, nfit = fit_dispersion(tr[s].to_numpy(float), lam_stat[s].to_numpy(float),
                                     tr["min"].to_numpy(float))
        disp[s] = {"r": r, "pi": pi, "n_fit": nfit}
    crew_eff = fit_crew_effects(tg, omap, train_seasons)
    ot_rate = float((ttg.groupby("gid")["periods"].first() > 4).mean())
    league_fta_min = float(ttg["fta"].sum() / max(ttg["tmin"].sum(), 1.0))
    params = {
        "train_seasons": list(train_seasons),
        "league_pf_per_min": league_pf_min,
        "league_rate": league_rate,
        "league_fta_per_min": league_fta_min,
        "ot_rate": ot_rate,
        "dispersion": disp,
        "crew_eff": crew_eff,
        "pull_matrix": dict(pull_prior),
    }
    # calibration c so mean model minutes matches train observed minutes
    c = 1.0
    cal_pop = None
    if base is not None and len(base):
        tb = base[base["season"].isin(train_seasons)].copy()
        tb["min"] = pd.to_numeric(tb.get("min_actual"), errors="coerce")
        tb = tb[tb["min"].notna()]
        if len(tb) >= 200:
            cal_pop = tb
    for _ in range(2):
        # calibrate on the training prop-listed population (same population as test contracts)
        if cal_pop is not None:
            samp = cal_pop.sample(n=min(len(cal_pop), 9000), random_state=SEED).copy()
        else:
            samp = tr.sample(n=min(len(tr), 9000), random_state=SEED).copy()
        prof = build_player_profiles(samp, tg, omap, params, train_seasons, c)
        mix_c = profile_lookup_mixture(prof, params, params["pull_matrix"])
        obs_mean = float(samp["min"].mean())
        pred_mean = float(np.mean(mix_c["mean_min"]))
        log(f"  calibration c={c:.3f}: obs_mean_min={obs_mean:.3f} pred_mean_min={pred_mean:.3f}")
        if pred_mean > 0:
            c = float(np.clip(obs_mean / pred_mean, 1.0, 1.35))
    params["minutes_calibration_c"] = c
    # profile helper lambdas
    params["lam_pf_func"] = (lambda df: ((df["prior_sum_pf"].fillna(0) + K_PF * league_pf_min) /
                                         (df["prior_sum_min"].fillna(0) + K_PF)).clip(0.02, 0.20))
    return params


def build_player_profiles(df, tg, omap, params, use_seasons, c=None):
    """Attach prior features + multipliers and profile keys to player-game rows.
    df must have gid, pid, team, opp, date, prior_sum_min, prior_sum_pf,
    prior_min_mean, prior_starter_rate, starter (or starter_pf)."""
    d = df.copy()
    if c is None:
        c = params["minutes_calibration_c"]
    lpk = ((d["prior_sum_pf"].fillna(0) + K_PF * params["league_pf_per_min"]) /
           (d["prior_sum_min"].fillna(0) + K_PF)).clip(0.02, 0.20)
    # team prior FTA/min for opponent (strictly causal from tg, fallback league)
    tcol = tg[["gid", "team", "prior_sum_fta", "prior_sum_tmin"]].drop_duplicates(["gid", "team"]).copy()
    tcol["gid"] = tcol["gid"].astype(str)
    tcol["opp_fta_rate"] = (tcol["prior_sum_fta"].fillna(0) +
                            50.0 * params["league_fta_per_min"]) / (tcol["prior_sum_tmin"].fillna(0) + 50.0)
    tcol = tcol[["gid", "team", "opp_fta_rate"]].rename(columns={"team": "opp"})
    d["gid"] = d["gid"].astype(str)
    d = d.merge(tcol, on=["gid", "opp"], how="left")
    opp_mult = np.clip(d["opp_fta_rate"].fillna(params["league_fta_per_min"]) /
                       max(params["league_fta_per_min"], 1e-6), 0.80, 1.25)
    # crew foul multiplier per gid
    gmult = {str(g): crew_multiplier(g, omap, params["crew_eff"]["foul"]) for g in d["gid"].unique()}
    crew_mult = d["gid"].map(gmult).fillna(1.0).to_numpy(float)
    lam = np.clip(lpk.to_numpy(float) * crew_mult * opp_mult.to_numpy(float), 0.02, 0.22)
    role = (pd.to_numeric(d.get("starter_pf", d.get("starter")), errors="coerce")
            .fillna(0).to_numpy(float) >= 0.5)
    base_min = pd.to_numeric(d["prior_min_mean"], errors="coerce").fillna(20.0).to_numpy(float) * c
    base_min = np.clip(base_min, 4.0, 40.0)
    # bucket profiles for the DP; mix 5 normal-quantile baseline-minutes offsets
    # around prior_min_mean with prior_min_sd to retain rotation/blowout variance.
    mu_b = np.clip(np.rint(base_min), 4, 40).astype(int)
    l_bucket = np.clip(np.rint(lam / 0.005) * 0.005, 0.02, 0.16)
    role_i = role.astype(int)
    sd = pd.to_numeric(d["prior_min_sd"], errors="coerce").fillna(4.0).to_numpy(float)
    sd = np.clip(sd, 2.0, 10.0)
    d["_role"] = role_i
    d["_base_min_raw"] = base_min
    d["_base_min_bucket"] = mu_b
    d["_lam"] = lam
    d["_lam_bucket"] = l_bucket
    set_profile_keys(d, lam, role_i, mu_b, sd)
    return d


ZOFF = (-2.0, -1.0, 0.0, 1.0, 2.0)
ZWT = (0.067, 0.242, 0.382, 0.242, 0.067)


def set_profile_keys(d, lam, role_i, mu_b, sd):
    l_idx = np.clip(np.rint(np.asarray(lam, float) / 0.005), 4, 32).astype(int)
    for j, z in enumerate(ZOFF):
        bj = np.clip(np.rint(np.asarray(mu_b, float) + np.asarray(sd, float) * z), 4, 40).astype(int)
        d[f"_key{j}"] = list(zip(np.asarray(role_i, int), bj, l_idx))
    return d


def profile_lookup_mixture(d, params, pull_params):
    """Build unique profile DP and map back to rows (5-point normal baseline mixture)."""
    N = len(d)
    all_keys = np.concatenate([d[f"_key{j}"].to_numpy() for j in range(5)])
    ukeys, inv_all = np.unique(all_keys, return_inverse=True)
    ub = np.array([k[1] for k in ukeys], float)
    ul = np.array([k[2] / 200.0 for k in ukeys], float)
    PM_u, mean_u, plost_u, pf4_u, pf6_u = profile_minutes_pm(
        ub, ul, pull_params, params["ot_rate"])
    PM = np.zeros((N, PM_u.shape[1]), dtype=np.float64)
    mean = np.zeros(N)
    plost = np.zeros(N)
    pf4 = np.zeros(N)
    pf6 = np.zeros(N)
    for j, w in enumerate(ZWT):
        inj = inv_all[j * N:(j + 1) * N]
        PM += w * PM_u[inj]
        mean += w * mean_u[inj]
        plost += w * plost_u[inj]
        pf4 += w * pf4_u[inj]
        pf6 += w * pf6_u[inj]
    PM /= np.maximum(PM.sum(axis=1, keepdims=True), 1e-12)
    return {"PM": PM, "mean_min": mean, "p_lost": plost, "p_foul4": pf4,
            "p_foul6": pf6, "n_profiles": int(len(ukeys))}


def row_stat_params(df, params):
    stat = df["stat"].astype(str).to_numpy()
    r_arr = np.array([params["dispersion"][s]["r"] for s in STATS], float)
    pi_arr = np.array([params["dispersion"][s]["pi"] for s in STATS], float)
    lr_arr = np.array([params["league_rate"][s] for s in STATS], float)
    idx = np.array([STATS.index(s) if s in STATS else -1 for s in stat])
    r = r_arr[idx]
    pi = pi_arr[idx]
    psm = df["prior_sum_min"].fillna(0).to_numpy(float)
    lam = np.empty(len(df), float)
    for i, s in enumerate(STATS):
        m = (idx == i)
        if m.any():
            pss = df.loc[m, f"prior_sum_{s}"].fillna(0).to_numpy(float)
            lam[m] = (pss + K_RATE * params["league_rate"][s]) / (psm[m] + K_RATE)
    lam = np.clip(np.where(np.isfinite(lam) & (lam > 0), lam, 1e-3), 1e-4, 5.0)
    return lam, r, pi


def prob_no_rows(PM, lam, r, pi, T):
    m = GRID[None, :]
    p_nb = r[:, None] / (r[:, None] + lam[:, None] * m)
    p_nb = np.clip(p_nb, 1e-9, 1 - 1e-9)
    Bmat = betainc(r[:, None], np.asarray(T, float)[:, None], p_nb)
    q_nb = (PM * Bmat).sum(axis=1)
    return pi + (1.0 - pi) * q_nb


def build_contracts(base_rows):
    d = base_rows.reset_index(drop=True).copy()
    d["_bidx"] = np.arange(len(d))
    frames = []

    def add(ycol, pcol, linecol, side, rung_label, rung_idx):
        if ycol not in d.columns or pcol not in d.columns or linecol not in d.columns:
            return
        y = pd.to_numeric(d[ycol], errors="coerce")
        p = pd.to_numeric(d[pcol], errors="coerce")
        L = pd.to_numeric(d[linecol], errors="coerce")
        ok = y.notna() & p.notna() & L.notna() & p.gt(0) & p.lt(1) & L.ge(0.5)
        if not ok.any():
            return
        x = d.loc[ok, ["_bidx", "gid", "pid", "date", "season", "team", "stat"]].copy()
        x["y"] = y[ok].astype(float).to_numpy()
        x["p_market"] = p[ok].astype(float).to_numpy()
        x["line"] = L[ok].astype(float).to_numpy()
        x["T"] = np.ceil(x["line"].to_numpy() - 1e-9).astype(int)
        x["side_yes"] = int(side)
        x["rung"] = rung_label
        x["rung_idx"] = int(rung_idx)
        frames.append(x)

    add("over", "nv_over", "line", 1, "main_yes", 0)
    d["_under_y"] = 1 - pd.to_numeric(d["over"], errors="coerce")
    d["_under_p"] = 1 - pd.to_numeric(d["nv_over"], errors="coerce")
    add("_under_y", "_under_p", "line", 0, "main_no", 0)
    for k in range(1, 7):
        add(f"hit_yes_{k}", f"p_implied_yes_{k}", f"alt_line_yes_{k}", 1, f"yes_{k}", k)
    for k in range(1, 9):
        add(f"hit_no_{k}", f"p_implied_no_{k}", f"alt_line_no_{k}", 0, f"no_{k}", k)
    return pd.concat(frames, ignore_index=True)


def predict_contracts(base_rows, contracts, params, pull_params, mix):
    df = base_rows.reset_index(drop=True)
    lam, r, pi = row_stat_params(df, params)
    PM = mix["PM"]
    bidx = contracts["_bidx"].to_numpy(int)
    T = contracts["T"].to_numpy(int)
    side_yes = contracts["side_yes"].to_numpy(int)
    key = bidx.astype(np.int64) * 1000 + T.astype(np.int64)
    uniq_key, inv = np.unique(key, return_inverse=True)
    u_bidx = (uniq_key // 1000).astype(int)
    u_T = (uniq_key % 1000).astype(int)
    q_uniq = np.empty(len(uniq_key), float)
    step = 20000
    for a in range(0, len(uniq_key), step):
        b = min(a + step, len(uniq_key))
        ii = u_bidx[a:b]
        q_uniq[a:b] = prob_no_rows(PM[ii], lam[ii], r[ii], pi[ii], u_T[a:b])
    q = q_uniq[inv]
    p_model = np.where(side_yes == 1, 1.0 - q, q)
    p_model = np.clip(p_model, 1e-6, 1 - 1e-6)
    out = contracts.copy()
    out["p_model"] = p_model
    return out


def ra_minutes_pm(df, params):
    """Rolling-average normal minutes baseline (no foul cascade)."""
    mu = np.clip(df["prior_min_mean"].fillna(20).to_numpy(float), 2, 48)
    sd = np.clip(df["prior_min_sd"].fillna(4).to_numpy(float), 1.5, 12.0)
    m = GRID[None, :]
    hi = norm.cdf((m + 0.5 - mu[:, None]) / sd[:, None])
    lo = norm.cdf((m - 0.5 - mu[:, None]) / sd[:, None])
    P = np.clip(hi - lo, 0.0, None)
    return P / np.maximum(P.sum(axis=1, keepdims=True), 1e-12)


def predict_contracts_generic(base_rows, contracts, params, PM, p_col="p_model"):
    df = base_rows.reset_index(drop=True)
    lam, r, pi = row_stat_params(df, params)
    bidx = contracts["_bidx"].to_numpy(int)
    T = contracts["T"].to_numpy(int)
    side_yes = contracts["side_yes"].to_numpy(int)
    key = bidx.astype(np.int64) * 1000 + T.astype(np.int64)
    uniq_key, inv = np.unique(key, return_inverse=True)
    u_bidx = (uniq_key // 1000).astype(int)
    u_T = (uniq_key % 1000).astype(int)
    q_uniq = np.empty(len(uniq_key), float)
    step = 20000
    for a in range(0, len(uniq_key), step):
        b = min(a + step, len(uniq_key))
        ii = u_bidx[a:b]
        q_uniq[a:b] = prob_no_rows(PM[ii], lam[ii], r[ii], pi[ii], u_T[a:b])
    q = q_uniq[inv]
    p = np.where(side_yes == 1, 1.0 - q, q)
    out = contracts.copy()
    out[p_col] = np.clip(p, 1e-6, 1 - 1e-6)
    return out


def eval_fold(contracts, fold, model_col="p_model", base_col="p_market", seed_off=0):
    y = contracts["y"].to_numpy(float)
    pm = np.clip(contracts[model_col].to_numpy(float), 1e-6, 1 - 1e-6)
    pb = np.clip(contracts[base_col].to_numpy(float), 1e-6, 1 - 1e-6)
    b_model = float(np.mean((pm - y) ** 2))
    b_base = float(np.mean((pb - y) ** 2))
    ll_model = float(-np.mean(y * np.log(pm) + (1 - y) * np.log(1 - pm)))
    ll_base = float(-np.mean(y * np.log(pb) + (1 - y) * np.log(1 - pb)))
    db = (pm - y) ** 2 - (pb - y) ** 2
    dl = (-(y * np.log(pm) + (1 - y) * np.log(1 - pm))) - (-(y * np.log(pb) + (1 - y) * np.log(1 - pb)))
    gid = contracts["gid"].astype(str).to_numpy()
    date = contracts["date"].astype(str).to_numpy()
    res = {
        "n": int(len(contracts)), "n_games": int(contracts["gid"].nunique()),
        "n_dates": int(contracts["date"].nunique()),
        "hit_rate": float(y.mean()),
        "brier_model": b_model, "brier_market": b_base,
        "brier_skill_vs_market": float(1 - b_model / b_base) if b_base > 0 else None,
        "log_loss_model": ll_model, "log_loss_market": ll_base,
        "dBrier": float(db.mean()), "dLogLoss": float(dl.mean()),
    }
    tests = []
    for tag, arr, cl in [("dBrier_gid", db, gid), ("dBrier_date", db, date),
                         ("dLogLoss_gid", dl, gid), ("dLogLoss_date", dl, date)]:
        r = boot_mean_diff_cluster(arr, cl, SEED + seed_off + len(fold) * 31 + len(tag) * 7)
        res[tag] = r
        tests.append((f"{fold}|market|{tag}", r["p_ge0"]))
    tail_mask = (pb >= 0.80) & (pb <= 0.99)
    if tail_mask.sum() > 50:
        res["tail_n"] = int(tail_mask.sum())
        res["tail_ece_model"] = float(ece_10bin(pm[tail_mask], y[tail_mask]))
        res["tail_ece_market"] = float(ece_10bin(pb[tail_mask], y[tail_mask]))
    else:
        res["tail_n"] = int(tail_mask.sum())
        res["tail_ece_model"] = None
        res["tail_ece_market"] = None
    by_rung = {}
    for rung in ["main", "alt"]:
        is_main = contracts["rung"].astype(str).str.startswith("main").to_numpy()
        m = is_main if rung == "main" else ~is_main
        if m.sum() > 0:
            by_rung[rung] = {
                "n": int(m.sum()),
                "brier_model": float(np.mean((pm[m] - y[m]) ** 2)),
                "brier_market": float(np.mean((pb[m] - y[m]) ** 2)),
                "log_loss_model": float(-np.mean(y[m] * np.log(pm[m]) + (1 - y[m]) * np.log(1 - pm[m]))),
                "log_loss_market": float(-np.mean(y[m] * np.log(pb[m]) + (1 - y[m]) * np.log(1 - pb[m]))),
            }
    res["by_rung"] = by_rung
    return res, tests


# ===========================================================================
# F3 NBA Dec-2026 real Kalshi panel + box scores
# ===========================================================================
def _utc_to_et_date(raw_date):
    """Convert nba_box UTC ISO timestamp (e.g. 2026-12-16T00:30Z) to America/New_York ET game date."""
    s = str(raw_date or "").strip()
    if len(s) >= 16 and ("T" in s or " " in s):
        from datetime import datetime, timezone
        from zoneinfo import ZoneInfo
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
        except Exception:
            pass
    return s[:10]


def parse_box_all():
    name_to_pid = {}
    rows, team_rows = [], []
    for p in sorted(glob.glob(str(BOX_DIR / "*.json"))):
        d = json.load(open(p))
        date = str(d.get("date", ""))[:10]
        gid = str(d.get("id", ""))
        comps = d.get("competitors", [])
        home = away = None
        score = {}
        periods = 0
        for c in comps:
            abbr = c.get("abbr")
            score[abbr] = float(c.get("score", 0) or 0)
            if c.get("homeAway") == "home":
                home = abbr
            else:
                away = abbr
            periods = max(periods, len(c.get("linescores", []) or []))
        for tobj in d.get("players", []):
            team = tobj["team"]["abbreviation"]
            opp = away if team == home else home
            tmargin = score.get(team, 0) - score.get(opp, 0)
            team_rows.append({"gid": gid, "date": date, "team": team, "opp": opp,
                              "home": int(team == home), "margin": tmargin, "periods": periods,
                              "starter_min": np.nan, "bench_min": np.nan,
                              "tmin": np.nan, "fta": np.nan, "pf": np.nan})
            for st in tobj.get("statistics", []):
                names = st.get("names", [])
                nidx = {nm: i for i, nm in enumerate(names)}
                for a in st.get("athletes", []):
                    ath = a.get("athlete", {})
                    nm = ath.get("displayName", "")
                    nk = norm_name(nm)
                    pid = str(ath.get("id", ""))
                    if pid and nk:
                        name_to_pid.setdefault(nk, pid)
                    vals = a.get("stats", [])

                    def gv(*keys):
                        for k in keys:
                            if k in nidx and nidx[k] < len(vals):
                                return vals[nidx[k]]
                        return None

                    def num(x):
                        try:
                            return float(x)
                        except Exception:
                            return np.nan

                    def pair_first(x):
                        try:
                            return float(str(x).split("-")[0])
                        except Exception:
                            return np.nan

                    mins = num(gv("MIN", "minutes"))
                    pts = num(gv("PTS", "points"))
                    reb = num(gv("REB", "rebounds"))
                    ast = num(gv("AST", "assists"))
                    tpm = pair_first(gv("3PT"))
                    fta = pair_first(gv("FT"))
                    pf = num(gv("PF"))
                    if fta is None or not np.isfinite(fta):
                        fta = 0.0
                    dnp = bool(a.get("didNotPlay"))
                    rows.append({
                        "gid": gid, "date": date, "pid": pid, "name_norm": nk, "player": nm,
                        "team": team, "starter": int(bool(a.get("starter"))), "dnp": int(dnp),
                        "min": mins, "pts": pts, "reb": reb, "ast": ast, "tpm": tpm,
                        "pf": pf, "fta": fta,
                        "margin": tmargin, "home": int(team == home), "opp": opp,
                    })
    box = pd.DataFrame(rows)
    box_team = pd.DataFrame(team_rows)
    if len(box):
        tmp = box.copy()
        tmp["is_starter"] = tmp["starter"]
        agg = tmp.groupby(["gid", "team"]).apply(
            lambda g: pd.Series({
                "starter_min": float(g.loc[g.is_starter == 1, "min"].sum()),
                "bench_min": float(g.loc[g.is_starter == 0, "min"].sum()),
                "tmin": float(g["min"].sum()),
                "fta": float(g["fta"].sum()),
                "pf": float(g["pf"].sum())})).reset_index()
        box_team = box_team.drop(columns=["starter_min", "bench_min", "tmin", "fta", "pf"]).merge(
            agg, on=["gid", "team"], how="left")
    return box, box_team, name_to_pid


def build_f3_prior_table(pf, box, base):
    pn = base[["pid", "player"]].drop_duplicates("pid").copy()
    pn["name_norm"] = pn["player"].map(norm_name)
    pid2name = dict(zip(pn["pid"].astype(str), pn["name_norm"]))
    name2pid = {}
    for nm, pid in zip(pn["name_norm"], pn["pid"].astype(str)):
        name2pid.setdefault(nm, pid)
    hist = pf[["gid", "pid", "date", "season", "team", "opp", "starter", "min",
               "pts", "reb", "ast", "tpm", "pf", "fta", "margin"]].copy()
    hist["name_norm"] = hist["pid"].astype(str).map(pid2name)
    bx = box.copy()
    bx["pid"] = bx["name_norm"].map(lambda k: name2pid.get(k, "bx:" + k))
    bx2 = bx[["gid", "pid", "date", "name_norm", "team", "opp", "starter", "min",
              "pts", "reb", "ast", "tpm", "pf", "fta", "margin"]].copy()
    bx2["season"] = "2026-27"
    comb = pd.concat([hist[~hist["name_norm"].isna()], bx2], ignore_index=True)
    comb = comb[~comb["date"].astype(str).str.slice(5, 10).isin(BAD_MMDD)].copy()
    comb = add_nba_player_priors(comb)
    return comb


def build_f3_team_prior(tg, box_team):
    bx = box_team[["gid", "date", "team", "opp", "margin", "periods",
                   "starter_min", "bench_min", "tmin", "fta", "pf"]].copy()
    bx["season"] = "2026-27"
    comb = pd.concat([tg[["gid", "date", "team", "opp", "margin", "periods",
                          "starter_min", "bench_min", "tmin", "fta", "pf", "poss", "season"]],
                      bx], ignore_index=True)
    comb = comb[~comb["date"].astype(str).str.slice(5, 10).isin(BAD_MMDD)].copy()
    comb = add_nba_team_priors(comb)
    return comb


def build_f3_nba_panel(box):
    raw = []
    with open(COMBO_JSONL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            if not str(d.get("placed_at", "")).startswith("2026-12"):
                continue
            slate = str(d.get("slate_date", ""))[:10]
            for lg in d.get("legs", []) or []:
                if not isinstance(lg, dict):
                    continue
                if str(lg.get("sport", "")).lower() != "nba":
                    continue
                raw.append((slate, lg))
    series_stat = {
        "KXNBAREB": "reb", "KXNBAREBPROT": "reb", "KXNBAPTS": "pts", "KXNBAPTSPROT": "pts",
        "KXNBA3PT": "tpm", "KXNBA3PTPROT": "tpm", "KXNBAAST": "ast", "KXNBAASTPROT": "ast",
    }
    box_key = {(r.date, r.name_norm): r for r in box.itertuples(index=False)}

    def parse_line(lg):
        if lg.get("line") is not None:
            try:
                return float(lg["line"])
            except Exception:
                pass
        m = re.search(r":\s*(\d+(?:\.\d+)?)\+", str(lg.get("title", "")))
        return float(m.group(1)) if m else None

    recs = []
    for slate, lg in raw:
        st = series_stat.get(str(lg.get("series", "")))
        line = parse_line(lg)
        if st is None or line is None:
            continue
        nk = norm_name(lg.get("player", ""))
        br = box_key.get((str(slate)[:10], nk))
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
        T = int(math.ceil(line - 1e-9))
        hit = (1 if actual >= T else 0) if side == "yes" else (1 if actual < T else 0)
        ask = float(lg.get("ask"))
        bid = lg.get("bid")
        spread = float(ask) - float(bid) if bid is not None else None
        recs.append({
            "date": str(slate)[:10], "gid": str(br.gid), "pid": str(br.pid),
            "player": lg.get("player"), "name_norm": nk, "team": br.team,
            "opp": br.opp, "home": br.home, "stat": st, "line": float(line),
            "T": T, "side_yes": int(side == "yes"), "y": int(hit), "ask": ask,
            "bid": None if bid is None else float(bid), "spread": spread,
            "live": bool(lg.get("live")) if lg.get("live") is not None else False,
            "actual": float(actual),
        })
    df = pd.DataFrame(recs)
    if len(df):
        df = df[~df["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
        df = df[df["spread"].notna() & (df["spread"] <= SPREAD_MAX + 1e-9)].copy()
        df = df[~df["live"]].copy()
    return df


def predict_f3_nba(legs, prior_table, team_prior_table, omap, params):
    pk = prior_table[["date", "name_norm", "prior_sum_min", "prior_sum_pf",
                      "prior_min_mean", "prior_min_sd", "prior_starter_rate"] +
                     [f"prior_sum_{s}" for s in STATS]].copy()
    pk = pk.drop_duplicates(["date", "name_norm"])
    d = legs.merge(pk, on=["date", "name_norm"], how="left")
    d["season"] = "2026-27"
    # opponent fta/min prior from combined team table
    tcol = team_prior_table[["date", "team", "prior_sum_fta", "prior_sum_tmin"]].drop_duplicates(["date", "team"]).copy()
    tcol["opp_fta_rate"] = (tcol["prior_sum_fta"].fillna(0) + 50.0 * params["league_fta_per_min"]) / \
                           (tcol["prior_sum_tmin"].fillna(0) + 50.0)
    tcol = tcol[["date", "team", "opp_fta_rate"]].rename(columns={"team": "opp"})
    d = d.merge(tcol, on=["date", "opp"], how="left")
    opp_mult = np.clip(d["opp_fta_rate"].fillna(params["league_fta_per_min"]) /
                       max(params["league_fta_per_min"], 1e-6), 0.80, 1.25)
    gmult = {str(g): crew_multiplier(g, omap, params["crew_eff"]["foul"]) for g in d["gid"].unique()}
    crew_mult = d["gid"].map(gmult).fillna(1.0).to_numpy(float)
    c = params["minutes_calibration_c"]
    lpk = ((d["prior_sum_pf"].fillna(0) + K_PF * params["league_pf_per_min"]) /
           (d["prior_sum_min"].fillna(0) + K_PF)).clip(0.02, 0.20)
    lam = np.clip(lpk.to_numpy(float) * crew_mult * opp_mult.to_numpy(float), 0.02, 0.22)
    role = (d["prior_starter_rate"].fillna(0).to_numpy(float) >= 0.5).astype(int)
    base_min = np.clip(d["prior_min_mean"].fillna(20).to_numpy(float) * c, 4, 40)
    mu_b = np.clip(np.rint(base_min), 4, 40).astype(int)
    sd = np.clip(pd.to_numeric(d["prior_min_sd"], errors="coerce").fillna(4.0).to_numpy(float), 2.0, 10.0)
    d["_base_min_bucket"] = mu_b
    d["_lam_bucket"] = np.clip(np.rint(lam / 0.005) * 0.005, 0.02, 0.16)
    set_profile_keys(d, lam, role, mu_b, sd)
    mix = profile_lookup_mixture(d, params, params["pull_matrix"])
    lam_r, r, pi = row_stat_params(d, params)
    q = prob_no_rows(mix["PM"], lam_r, r, pi, d["T"].to_numpy(int))
    d["p_model"] = np.clip(np.where(d["side_yes"].to_numpy() == 1, 1 - q, q), 1e-6, 1 - 1e-6)
    d["fee"] = kalshi_fee(d["ask"].to_numpy(float))
    d["edge"] = d["p_model"].to_numpy(float) - (d["ask"].to_numpy(float) + d["fee"].to_numpy(float))
    return d


# ===========================================================================
# NCAAB: player box -> team foul cascade -> game total model
# ===========================================================================
def load_ncaab_team_games():
    log("loading NCAAB player box + closing totals")
    frames = []
    for s in [2024, 2025, 2026, 2027]:
        p = pd.read_parquet(CBB_DIR / f"player_box_{s}.parquet",
                            columns=["game_id", "season", "game_date", "team_id", "opponent_team_id",
                                     "minutes", "fouls", "free_throws_attempted", "points",
                                     "starter", "did_not_play", "home_away", "team_score",
                                     "opponent_team_score", "team_abbreviation"])
        p["game_id"] = p["game_id"].astype(str)
        p["team_id"] = p["team_id"].astype(str)
        p["opponent_team_id"] = p["opponent_team_id"].astype(str)
        p["did_not_play"] = pd.to_numeric(p["did_not_play"], errors="coerce").fillna(0)
        p["minutes"] = pd.to_numeric(p["minutes"], errors="coerce")
        p["fouls"] = pd.to_numeric(p["fouls"], errors="coerce").fillna(0)
        p["free_throws_attempted"] = pd.to_numeric(p["free_throws_attempted"], errors="coerce").fillna(0)
        p["points"] = pd.to_numeric(p["points"], errors="coerce").fillna(0)
        p = p[p["did_not_play"] == 0].copy()
        p["date"] = p["game_date"].astype(str).str.slice(0, 10)
        g = p.groupby(["game_id", "team_id"]).agg(
            date=("date", "first"), season=("season", "first"),
            team_abbr=("team_abbreviation", "first"),
            home_away=("home_away", "first"),
            opp_id=("opponent_team_id", "first"),
            team_min=("minutes", "sum"), team_pf=("fouls", "sum"),
            team_fta=("free_throws_attempted", "sum"),
            team_pts_box=("points", "sum"),
            team_score=("team_score", "first"), opp_score=("opponent_team_score", "first"),
            n_starters=("starter", lambda x: int(pd.to_numeric(x, errors="coerce").fillna(0).sum())),
        ).reset_index()
        frames.append(g)
    tg = pd.concat(frames, ignore_index=True)
    tg = tg[~tg["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    tg["team_id"] = tg["team_id"].astype(str)
    tg["opp_id"] = tg["opp_id"].astype(str)
    # opponent fta
    opp = tg[["game_id", "team_id", "team_pf", "team_fta", "team_min"]].rename(
        columns={"team_id": "opp_id", "team_pf": "opp_pf", "team_fta": "opp_fta", "team_min": "opp_min"})
    tg = tg.merge(opp, on=["game_id", "opp_id"], how="left")
    tg["season_label"] = tg["season"].astype(int).map(CBB_SEASON_MAP)
    tg = tg.sort_values(["team_id", "date", "game_id"], kind="mergesort").reset_index(drop=True)
    g = tg.groupby("team_id", sort=False)
    cnt = g.cumcount()
    tg["prior_n"] = cnt
    for col, out in [("team_min", "prior_sum_min"), ("team_pf", "prior_sum_pf"),
                     ("team_fta", "prior_sum_fta"), ("team_score", "prior_sum_pts"),
                     ("opp_score", "prior_sum_opp")]:
        tg[out] = g[col].cumsum() - tg[col]
    # opponent prior fta per min (causal, by opp team)
    opp_prior = tg[["date", "team_id", "prior_sum_fta", "prior_sum_min"]].copy()

    def _cum_pm(prefix):
        num = tg[f"prior_sum_{prefix}"]
        den = tg["prior_sum_min"]
        return num / den.replace(0, np.nan)
    tg["prior_fta_pm"] = _cum_pm("fta")
    tg["prior_pf_pm"] = _cum_pm("pf")
    tg["prior_pts_pm"] = _cum_pm("pts")
    tg["prior_opp_pm"] = _cum_pm("opp")
    # attach opponent prior fta/min per game
    o2 = tg[["game_id", "team_id", "prior_fta_pm"]].rename(columns={"team_id": "opp_id", "prior_fta_pm": "opp_prior_fta_pm"})
    tg = tg.merge(o2, on=["game_id", "opp_id"], how="left")
    # closing lines per game (median across books, devigged)
    cl = pd.read_parquet(CBB_DIR / "closing_lines.parquet")
    cl["game_id"] = cl["game_id"].astype(str)
    cl["season"] = cl["season"].astype(str)
    agg = cl.groupby(["game_id", "season"]).agg(
        total=("total", "median"), home_spread=("home_spread", "median"),
        over_odds=("over_odds", "median"), under_odds=("under_odds", "median")).reset_index()
    games = pd.read_parquet(CBB_DIR / "games.parquet")[
        ["game_id", "season", "home_score", "away_score", "periods", "state", "final", "neutral"]].copy()
    games["game_id"] = games["game_id"].astype(str)
    games["season"] = games["season"].astype(str)
    m = agg.merge(games, on=["game_id", "season"], how="inner")
    m = m[(m["state"] == "post") & (m["final"] == True)].copy()
    m["total_points"] = m["home_score"] + m["away_score"]
    m["def_imp"] = np.where(m["over_odds"] < 0, -m["over_odds"] / (-m["over_odds"] + 100.0),
                            100.0 / (m["over_odds"] + 100.0))
    m["und_imp"] = np.where(m["under_odds"] < 0, -m["under_odds"] / (-m["under_odds"] + 100.0),
                            100.0 / (m["under_odds"] + 100.0))
    m["p_over_market"] = np.clip(m["def_imp"] / (m["def_imp"] + m["und_imp"]), 1e-4, 1 - 1e-4)
    m = m[m["total"].notna() & m["over_odds"].notna() & m["under_odds"].notna()].copy()
    m = m[m["total_points"] != m["total"]].copy()  # exclude pushes
    m["y_over"] = (m["total_points"] > m["total"]).astype(int)
    # game date from team rows
    gd = tg.groupby("game_id")["date"].first().reset_index()
    m = m.merge(gd, on="game_id", how="left")
    m = m[~m["date"].astype(str).str.slice(5, 10).isin(BAD_MMDD)].copy()
    m["season_label"] = m["season"].astype(str).map(
        {"2024": "2023-24", "2025": "2024-25", "2026": "2025-26", "2027": "2026-27"})
    return tg, m


def team_bonus_fta(lam_bucket):
    """Expected NCAA bonus FTA per half for team foul rate lam (fouls per game-min),
    20-min half, bonus on 7th team foul (1.0), double bonus on 10th (2.0)."""
    lam = np.clip(np.asarray(lam_bucket, float), 0.05, 1.2)
    U = len(lam)
    # per-minute DP over 20 minutes, foul count 0..20
    pmf = np.zeros((U, 25))
    pmf[:, 0] = 1.0
    p0 = np.exp(-lam)
    p1 = lam * np.exp(-lam)
    p2 = np.clip(1.0 - p0 - p1, 0, 1)
    # Poisson up to 4 fouls per minute (rare)
    from scipy.stats import poisson
    pk = np.stack([poisson.pmf(k, lam) for k in range(5)], axis=1)  # (U,5)
    bonus = np.zeros(U)
    for _ in range(20):
        new = np.zeros_like(pmf)
        for k in range(5):
            w = pk[:, k]
            if k == 0:
                new += pmf * w[:, None]
            else:
                shifted = np.zeros_like(pmf)
                shifted[:, k:] = pmf[:, :25 - k]
                new += shifted * w[:, None]
                # bonus credit for fouls landing at >=7
                idx = np.arange(25)[None, :]
                prev_idx = np.clip(idx - k, 0, 24)
                crossed = (prev_idx < 7) & (idx >= 7)
                new_b = (pmf * crossed) @ np.ones(25)
                bonus += new_b * w * 1.0
        pmf = new
    return bonus * 2.0  # two halves


def eval_ncaab_fold(train_labels, test_label, tg, games_m):
    tr = tg[tg["season_label"].isin(train_labels)].copy()
    allx = tg[tg["season_label"].isin(list(train_labels) + [test_label])].copy()
    league_fta_pm = float(tr["team_fta"].sum() / max(tr["team_min"].sum(), 1.0))
    league_pf_pm = float(tr["team_pf"].sum() / max(tr["team_min"].sum(), 1.0))
    meds = {c: float(tr[c].median()) for c in ["prior_fta_pm", "prior_pf_pm", "prior_pts_pm", "opp_prior_fta_pm"]}
    for c in ["prior_fta_pm", "prior_pf_pm", "prior_pts_pm", "opp_prior_fta_pm"]:
        allx[c] = allx[c].fillna(meds[c])
    allx["prior_ppg"] = (allx["prior_pts_pm"] * 200.0 / 5.0)
    # structural team foul cascade: lam per game-minute ~ prior_pf_pm * 5 (team on-court players)
    lam_tr = np.clip(allx["prior_pf_pm"] * 5.0 *
                     np.clip(allx["opp_prior_fta_pm"] / max(league_fta_pm, 1e-6), 0.8, 1.25),
                     0.15, 1.2)
    lb = np.rint(lam_tr / 0.05).astype(int)
    b_map = {k: float(team_bonus_fta(np.array([k * 0.05]))[0]) for k in range(1, 30)}
    allx["pred_bonus_fta"] = [b_map.get(k, 0.0) for k in lb]
    # game-level feature table for both train and test seasons (causal priors)
    home = allx[allx["home_away"].astype(str).str.lower().isin(["home"])].copy()
    away = allx[allx["home_away"].astype(str).str.lower().isin(["away"])].copy()
    if len(home) == 0:
        home = allx.sort_values(["game_id", "team_id"]).groupby("game_id").head(1).copy()
        away = allx.sort_values(["game_id", "team_id"]).groupby("game_id").tail(1).copy()
    hcols = ["game_id", "prior_ppg", "pred_bonus_fta"]
    gf = home[hcols].rename(columns={c: "h_" + c for c in hcols[1:]}).merge(
        away[hcols].rename(columns={c: "a_" + c for c in hcols[1:]}), on="game_id", how="inner")

    def _fit_predict(gf_tr, gf_te):
        Xtr = np.column_stack([
            np.ones(len(gf_tr)),
            gf_tr["h_prior_ppg"].to_numpy(float),
            gf_tr["a_prior_ppg"].to_numpy(float),
            gf_tr["h_pred_bonus_fta"].to_numpy(float) + gf_tr["a_pred_bonus_fta"].to_numpy(float),
        ])
        coef, *_ = np.linalg.lstsq(Xtr, gf_tr["total_points"].to_numpy(float), rcond=None)
        resid = gf_tr["total_points"].to_numpy(float) - Xtr @ coef
        sigma = float(np.std(resid))
        Xte = np.column_stack([
            np.ones(len(gf_te)),
            gf_te["h_prior_ppg"].to_numpy(float),
            gf_te["a_prior_ppg"].to_numpy(float),
            gf_te["h_pred_bonus_fta"].to_numpy(float) + gf_te["a_pred_bonus_fta"].to_numpy(float),
        ])
        mu = Xte @ coef
        return coef, sigma, mu

    trm = games_m[games_m["season_label"].isin(train_labels)][
        ["game_id", "total", "total_points", "y_over", "p_over_market", "date"]].copy()
    tem = games_m[games_m["season_label"] == test_label][
        ["game_id", "total", "total_points", "y_over", "p_over_market", "date"]].copy()
    gtr = trm.merge(gf, on="game_id", how="inner")
    gte = tem.merge(gf, on="game_id", how="inner")
    coef, sigma, mu = _fit_predict(gtr, gte)
    gte["mu_total"] = mu
    gte["p_model_over"] = 1.0 - norm.cdf((gte["total"].to_numpy(float) - mu) / sigma)
    gte["p_model_over"] = np.clip(gte["p_model_over"], 1e-4, 1 - 1e-4)
    # evaluate at game level
    y = gte["y_over"].to_numpy(float)
    pm = gte["p_model_over"].to_numpy(float)
    pb = gte["p_over_market"].to_numpy(float)
    db = (pm - y) ** 2 - (pb - y) ** 2
    dl = (-(y * np.log(pm) + (1 - y) * np.log(1 - pm))) - (-(y * np.log(pb) + (1 - y) * np.log(1 - pb)))
    res = {
        "n": int(len(gte)), "n_games": int(gte["game_id"].nunique()),
        "n_dates": int(gte["date"].nunique()),
        "hit_rate": float(y.mean()),
        "brier_model": float(np.mean((pm - y) ** 2)),
        "brier_market": float(np.mean((pb - y) ** 2)),
        "log_loss_model": float(-np.mean(y * np.log(pm) + (1 - y) * np.log(1 - pm))),
        "log_loss_market": float(-np.mean(y * np.log(pb) + (1 - y) * np.log(1 - pb))),
        "dBrier": float(db.mean()), "dLogLoss": float(dl.mean()),
        "coef": [float(x) for x in coef], "sigma": sigma,
        "mean_pred_bonus_fta": float((gte["h_pred_bonus_fta"] + gte["a_pred_bonus_fta"]).mean()),
    }
    tests = []
    gid = gte["game_id"].astype(str).to_numpy()
    date = gte["date"].astype(str).to_numpy()
    for tag, arr, cl in [("dBrier_gid", db, gid), ("dBrier_date", db, date),
                         ("dLogLoss_gid", dl, gid), ("dLogLoss_date", dl, date)]:
        r = boot_mean_diff_cluster(arr, cl, SEED + 900 + len(test_label) * 7 + len(tag))
        res[tag] = r
        tests.append((f"NCAAB|{test_label}|market|{tag}", r["p_ge0"]))
    return res, tests, gte


def predict_ncaab_f3(tg, games, params_info):
    """Dec-2026 NCAAB Kalshi total legs from ncaab_legs FWD (ask=a, no bid/spread)."""
    lg = pd.read_parquet(NCAAB_LEGS)
    f = lg[(lg["split"] == "FWD") & (lg["family"] == "TOTAL")].copy()
    f["game_id"] = f["game_id"].astype(str)
    f["date"] = f["date"].astype(str).str.slice(0, 10)
    f = f[~f["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    f["y"] = pd.to_numeric(f["y"], errors="coerce")
    f["ask"] = pd.to_numeric(f["a"], errors="coerce")
    f["side_yes"] = (f["side"].astype(str).str.upper() == "YES").astype(int)
    f = f[f["y"].notna() & f["ask"].notna() & (f["ask"] > 0) & (f["ask"] < 1)].copy()
    # team prior rows (all seasons through 2026-27)
    league_fta_pm = float(params_info["league_fta_pm"])
    league_pf_pm = float(params_info["league_pf_pm"])
    d = tg.copy()
    for c in ["prior_fta_pm", "prior_pf_pm", "prior_pts_pm", "opp_prior_fta_pm"]:
        d[c] = d[c].fillna(league_fta_pm if "fta" in c else (league_pf_pm if "pf" in c else d[c].median()))
    d["prior_ppg"] = d["prior_pts_pm"] * 200.0 / 5.0
    lam = np.clip(d["prior_pf_pm"] * 5.0 *
                  np.clip(d["opp_prior_fta_pm"] / max(league_fta_pm, 1e-6), 0.8, 1.25), 0.15, 1.2)
    lb = np.rint(lam / 0.05).astype(int)
    b_map = {k: float(team_bonus_fta(np.array([k * 0.05]))[0]) for k in range(1, 30)}
    d["pred_bonus_fta"] = [b_map.get(k, 0.0) for k in lb]
    # take last (causal) row per team at/before date via merge asof on date
    d = d.sort_values(["team_id", "date", "game_id"])
    last_by_game_team = d.drop_duplicates(["game_id", "team_id"], keep="last")
    # map legs to game home/away prior: use tg rows for that game on date
    rows = []
    for gid, g in last_by_game_team.groupby("game_id"):
        if len(g) < 2:
            continue
        # order: home_away field
        hh = g[g["home_away"].astype(str).str.lower() == "home"]
        aa = g[g["home_away"].astype(str).str.lower() == "away"]
        if len(hh) == 1 and len(aa) == 1:
            rows.append({"game_id": gid,
                         "h_prior_ppg": float(hh["prior_ppg"].iloc[0]),
                         "a_prior_ppg": float(aa["prior_ppg"].iloc[0]),
                         "h_pred_bonus_fta": float(hh["pred_bonus_fta"].iloc[0]),
                         "a_pred_bonus_fta": float(aa["pred_bonus_fta"].iloc[0])})
    feat = pd.DataFrame(rows)
    f = f.merge(feat, on="game_id", how="left")
    # only season 2027 games
    f = f[f["game_id"].isin(set(games[games["season_label"] == "2026-27"]["game_id"].astype(str)))].copy()
    f = f[f["h_prior_ppg"].notna()].copy()
    coef = params_info["coef"]
    sigma = params_info["sigma"]
    X = np.column_stack([np.ones(len(f)), f["h_prior_ppg"], f["a_prior_ppg"],
                         f["h_pred_bonus_fta"] + f["a_pred_bonus_fta"]])
    mu = X @ np.asarray(coef, float)
    strike = pd.to_numeric(f["strike"], errors="coerce")
    p_over = 1.0 - norm.cdf((strike.to_numpy(float) - mu) / sigma)
    p_model = np.where(f["side_yes"].to_numpy() == 1, p_over, 1.0 - p_over)
    f["p_model"] = np.clip(p_model, 1e-4, 1 - 1e-4)
    f["T"] = strike
    f["gid"] = f["game_id"]
    f["fee"] = kalshi_fee(f["ask"].to_numpy(float))
    f["edge"] = f["p_model"] - (f["ask"] + f["fee"])
    return f


# ===========================================================================
# Main
# ===========================================================================
def main():
    log("loading NBA base + player_features + team_games + officials")
    base = pd.read_parquet(BASE_PARQ)
    base["date"] = base["date_et"].astype(str).str.slice(0, 10)
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base = base[~base["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    base["season"] = base["season"].astype(str)

    pf_raw = pickle.load(open(PF_PKL, "rb"))
    pf_raw["gid"] = pf_raw["gid"].astype(str)
    pf_raw["pid"] = pf_raw["pid"].astype(str)
    pf_raw["season"] = pf_raw["season"].astype(int).map(PF_SEASON_MAP).fillna("2026-27")
    pf = add_nba_player_priors(pf_raw)

    tg_raw = pickle.load(open(TG_PKL, "rb"))
    tg_raw["gid"] = tg_raw["gid"].astype(str)
    tg_raw["season"] = tg_raw["season"].astype(int).map(PF_SEASON_MAP).fillna("2026-27")
    tg = add_nba_team_priors(tg_raw)

    omap, n_add = load_officials_map()
    log(f"officials map gids={len(omap)} (added 2026-27={n_add})")

    pull_audit = pbp_pull_audit()
    pull_prior = dict(pull_audit["matrix"])
    log("pull matrix prior:", {k: round(v, 3) for k, v in pull_prior.items()})

    # player-game level prior rows for base (attach by gid,pid)
    pcols = ["gid", "pid", "prior_n", "prior_sum_min", "prior_sum_pf"] + \
            [f"prior_sum_{s}" for s in STATS] + \
            ["prior_min_mean", "prior_min_sd", "prior_starter_rate"]
    pcol = pf[pcols].drop_duplicates(["gid", "pid"])
    base = base.merge(pcol, on=["gid", "pid"], how="left", suffixes=("", "_pf"))
    # prefer base starter_pf (pre-game known) fallback to pf prior starter rate
    base["starter_role"] = pd.to_numeric(base["starter_pf"], errors="coerce").fillna(0)

    fold_results = {}
    all_tests = []
    frozen_summary = {}
    WORK.mkdir(exist_ok=True)

    for fi, fold in enumerate(FOLDS):
        fn = fold["name"]
        tr_s, te_s = fold["train"], fold["test"]
        params = fit_fold_params(tr_s, pf, tg, omap, pull_prior, base=base)
        log(f"{fn}: train {tr_s} -> test {te_s}; c={params['minutes_calibration_c']:.3f} "
            f"ot={params['ot_rate']:.3f} league_pf/min={params['league_pf_per_min']:.4f}")

        test_rows = base[base["season"] == te_s].copy().reset_index(drop=True)
        test_rows["season_row"] = te_s
        train_rows = base[base["season"].isin(tr_s)].copy()
        # assert zero gid overlap
        overlap = set(train_rows["gid"]) & set(test_rows["gid"])
        assert len(overlap) == 0, f"gid overlap {len(overlap)}"

        # profiles for test rows
        d = build_player_profiles(test_rows, tg, omap, params, tr_s)
        d["season"] = te_s
        mix = profile_lookup_mixture(d, params, params["pull_matrix"])
        log(f"{fn}: test base rows={len(d)} unique profiles={mix['n_profiles']}")

        contracts = build_contracts(d)
        pred = predict_contracts(d, contracts, params, params["pull_matrix"], mix)
        res, tests = eval_fold(pred, fn, seed_off=fi * 100)
        all_tests.extend(tests)
        # rolling-average baseline
        PM_ra = ra_minutes_pm(d, params)
        pred_ra = predict_contracts_generic(d, contracts, params, PM_ra, "p_ra")
        res_ra, _ = eval_fold(pred_ra, fn, model_col="p_ra", seed_off=fi * 100 + 50)
        res["ra_vs_market"] = {
            "n": res_ra["n"], "brier_model": res_ra["brier_model"],
            "brier_market": res_ra["brier_market"], "dBrier": res_ra["dBrier"],
            "dLogLoss": res_ra["dLogLoss"],
        }
        # structural diagnostics
        res["mean_p_lost"] = float(np.mean(mix["p_lost"]))
        res["mean_p_foul4"] = float(np.mean(mix["p_foul4"]))
        res["mean_p_foul6"] = float(np.mean(mix["p_foul6"]))
        res["mean_pred_min"] = float(np.mean(mix["mean_min"]))
        res["mean_actual_min"] = float(pd.to_numeric(d["min_actual"], errors="coerce").mean())

        # OOS team-level backup/FT redistribution diagnostic on all test-season players
        tp = pf[(pf["season"] == te_s)].copy()
        tp = build_player_profiles(tp, tg, omap, params, tr_s)
        tpmix = profile_lookup_mixture(tp, params, params["pull_matrix"])
        tp["pred_min"] = tpmix["mean_min"]
        tp["pred_loss"] = np.maximum(0.0, tp["_base_min_raw"] - tp["pred_min"])
        team_pred = tp.groupby(["gid", "team"]).agg(
            pred_loss=("pred_loss", "sum"), pred_min=("pred_min", "sum"),
            n_players=("pid", "nunique")).reset_index()
        ttg = tg[tg["season"] == te_s].copy()
        ttg["prior_bench_min"] = ttg["prior_starter_min"]  # placeholder replaced below
        # causal team prior bench share: use prior team starter_min / tmin
        ttg["prior_bench_share"] = np.clip(1.0 - ttg["prior_starter_min"] / ttg["tmin"].replace(0, np.nan), 0, 1)
        ttg["prior_fta_pm"] = ttg["prior_sum_fta"] / ttg["prior_sum_tmin"].replace(0, np.nan)
        tm = ttg.merge(team_pred, on=["gid", "team"], how="left")
        tm["bench_resid"] = tm["bench_min"] - tm["prior_bench_share"].fillna(0.35) * tm["tmin"]
        tm["fta_resid"] = tm["fta"] - tm["prior_fta_pm"].fillna(tm["fta"].mean()) * tm["tmin"]
        valid = tm.dropna(subset=["bench_resid", "fta_resid", "pred_loss"])
        valid = valid[valid["n_players"] >= 5]
        corr_bench = float(np.corrcoef(valid["pred_loss"], valid["bench_resid"])[0, 1]) if len(valid) > 5 else None
        corr_fta = float(np.corrcoef(valid["pred_loss"], valid["fta_resid"])[0, 1]) if len(valid) > 5 else None
        res["team_redistribution"] = {
            "n_team_games": int(len(valid)),
            "mean_pred_foul_trouble_minutes_lost": float(valid["pred_loss"].mean()),
            "corr_pred_loss_bench_resid": corr_bench,
            "corr_pred_loss_fta_resid": corr_fta,
            "actual_bench_min_mean": float(valid["bench_min"].mean()),
            "actual_fta_mean": float(valid["fta"].mean()),
        }
        fold_results[fn] = {
            "structural_params": {
                "train_seasons": list(tr_s),
                "league_pf_per_min": params["league_pf_per_min"],
                "league_fta_per_min": params["league_fta_per_min"],
                "ot_rate": params["ot_rate"],
                "minutes_calibration_c": params["minutes_calibration_c"],
                "dispersion": params["dispersion"],
                "league_rate": params["league_rate"],
                "crew_effect_foul_n_refs": len(params["crew_eff"]["foul"]),
                "crew_effect_foul_std": float(np.std(list(params["crew_eff"]["foul"].values()))) if params["crew_eff"]["foul"] else None,
                "crew_effect_ft_std": float(np.std(list(params["crew_eff"]["ft"].values()))) if params["crew_eff"]["ft"] else None,
                "pull_matrix": params["pull_matrix"],
            },
            "mix_vs_market": res,
            "ra_vs_market": res_ra,
            "n_gid_overlap": 0,
        }
        log(f"{fn}: n={res['n']} dBrier={res['dBrier']:+.6f} (gid {res['dBrier_gid']['ci95']}, "
            f"date {res['dBrier_date']['ci95']}) dLogLoss={res['dLogLoss']:+.6f} "
            f"p_lost={res['mean_p_lost']:.3f} corr_bench={corr_bench}")

        # frozen evaluator + blind recompute (compact JSON only; delete temp preds)
        tmp_pred = WORK / f"{STEM}_{fn}_preds.csv"
        tmp_cols = pd.DataFrame({
            "outcome": pred["y"].astype(int),
            "date": pred["date"].astype(str),
            "gid": pred["gid"].astype(str),
            "p_market": np.clip(pred["p_market"].astype(float), 1e-6, 1 - 1e-6),
            "p_model": np.clip(pred["p_model"].astype(float), 1e-6, 1 - 1e-6),
            "split": "test",
        })
        tmp_cols.to_csv(tmp_pred, index=False)
        out_eval = WORK / f"{STEM}_{fn}_frozen_eval.json"
        pe = subprocess.run([sys.executable, str(HERE / "frozen_evaluator.py"), "eval",
                             "--preds", str(tmp_pred), "--study-id", STUDY,
                             "--variant-id", f"{fn}_foul_cascade", "--family", "fbq364_foul_cascade",
                             "--status", "discard", "--stake", "dollar", "--bootstrap", "1000",
                             "--out", str(out_eval)], cwd=str(HERE), capture_output=True, text=True)
        claim_path = WORK / f"{STEM}_{fn}_claim.json"
        claim = {
            "n": int(len(tmp_cols)), "hit_rate": float(tmp_cols["outcome"].mean()),
            "brier": float(np.mean((tmp_cols["p_model"].to_numpy() - tmp_cols["outcome"].to_numpy()) ** 2)),
            "log_loss": float(-np.mean(tmp_cols["outcome"] * np.log(tmp_cols["p_model"]) +
                                       (1 - tmp_cols["outcome"]) * np.log(1 - tmp_cols["p_model"]))),
        }
        claim_path.write_text(json.dumps(claim, indent=2))
        out_blind = WORK / f"{STEM}_{fn}_blind.json"
        pb = subprocess.run([sys.executable, str(HERE / "blind_recompute.py"), "--preds", str(tmp_pred),
                             "--claimed", str(claim_path), "--tol", "0.005", "--min-n", "50",
                             "--stake", "dollar", "--json"], cwd=str(HERE), capture_output=True, text=True)
        try:
            blind_json = json.loads(pb.stdout)
        except Exception:
            blind_json = {"raw_stdout": pb.stdout[:800], "raw_stderr": pb.stderr[:400], "rc": pb.returncode}
        out_blind.write_text(json.dumps(json_clean(blind_json), indent=2))
        try:
            tmp_pred.unlink()
        except Exception:
            pass
        frozen_summary[fn] = {"frozen_eval_rc": pe.returncode, "blind_rc": pb.returncode,
                              "blind_result": blind_json.get("result"),
                              "blind_blocks": blind_json.get("blocks"),
                              "eval_json": f"fbq364_work/{out_eval.name}",
                              "blind_json": f"fbq364_work/{out_blind.name}"}
        log(f"{fn}: frozen eval rc={pe.returncode} blind rc={pb.returncode} "
            f"result={blind_json.get('result')} blocks={blind_json.get('blocks')}")

    # ---------------- F3 NBA zero-refit Dec-2026 real Kalshi ask ----------------
    log("F3 NBA: parsing box scores + officials + Dec-2026 real Kalshi legs")
    box, box_team, _ = parse_box_all()
    f3_params = fit_fold_params(["2023-24", "2024-25", "2025-26"], pf, tg, omap, pull_prior, base=base)
    f3_prior = build_f3_prior_table(pf, box, base)
    f3_team_prior = build_f3_team_prior(tg, box_team)
    legs = build_f3_nba_panel(box)
    log(f"F3 NBA liquid legs={len(legs)} (settled by box, spread<=0.05, non-live, DNP excluded)")
    f3_res = {"n_legs_liquid": int(len(legs))}
    if len(legs):
        predf = predict_f3_nba(legs, f3_prior, f3_team_prior, omap, f3_params)
        y = predf["y"].to_numpy(float)
        ask = predf["ask"].to_numpy(float)
        fee = predf["fee"].to_numpy(float)
        cost = ask + fee
        sel = predf["edge"].to_numpy(float) > 0.0
        predf["cost"] = cost
        predf["profit"] = y - cost
        rd = boot_roi_cluster(y, cost, sel, predf["date"].to_numpy(), SEED + 700)
        rg = boot_roi_cluster(y, cost, sel, predf["gid"].to_numpy(), SEED + 701)
        all_sel = np.ones(len(predf), dtype=bool)
        rda = boot_roi_cluster(y, cost, all_sel, predf["date"].to_numpy(), SEED + 702)
        rga = boot_roi_cluster(y, cost, all_sel, predf["gid"].to_numpy(), SEED + 703)
        f3_res.update({
            "n_model_selected": int(sel.sum()),
            "model_selected_roi": {
                "roi": rd["roi"], "n_traded": rd["n_traded"],
                "n_dates_selected": int(predf.loc[sel, "date"].nunique()),
                "n_games_selected": int(predf.loc[sel, "gid"].nunique()),
                "roi_ci_date": rd["ci95"], "roi_ci_gid": rg["ci95"],
            },
            "all_liquid_roi": {"roi": rda["roi"], "n": int(len(predf)),
                               "roi_ci_date": rda["ci95"], "roi_ci_gid": rga["ci95"]},
            "brier_model": float(np.mean((predf["p_model"] - y) ** 2)),
            "brier_market": float(np.mean((ask - y) ** 2)),
            "log_loss_model": float(-np.mean(y * np.log(predf["p_model"]) + (1 - y) * np.log(1 - predf["p_model"]))),
            "log_loss_market": float(-np.mean(y * np.log(ask) + (1 - y) * np.log(1 - ask))),
            "hit_rate": float(y.mean()), "mean_ask": float(ask.mean()),
            "dates": sorted(predf["date"].unique().tolist()),
            "n_dates": int(predf["date"].nunique()),
        })
        all_tests.append(("F3_NBA|ask|roi_date", rd.get("p_le0")))
        all_tests.append(("F3_NBA|ask|roi_gid", rg.get("p_le0")))
        log(f"F3 NBA: sel={int(sel.sum())} ROI={rd['roi']} dateCI={rd['ci95']} gidCI={rg['ci95']}")

    # ---------------- NCAAB structural totals F1/F2 + F3 real ask ----------------
    log("NCAAB: building team-game foul cascade totals model")
    cbb_tg, cbb_games = load_ncaab_team_games()
    ncaab_res = {}
    for fi, (train_labels, test_label) in enumerate([
            (["2023-24"], "2024-25"), (["2023-24", "2024-25"], "2025-26")]):
        r, tests, gte = eval_ncaab_fold(train_labels, test_label, cbb_tg, cbb_games)
        ncaab_res[test_label] = r
        all_tests.extend(tests)
        log(f"NCAAB {test_label}: n={r['n']} dBrier={r['dBrier']:+.6f} dLogLoss={r['dLogLoss']:+.6f}")
    # fit final NCAAB params on all historical seasons (2024-2026) for F3
    tr_all = cbb_tg[cbb_tg["season_label"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    league_fta_pm = float(tr_all["team_fta"].sum() / max(tr_all["team_min"].sum(), 1.0))
    league_pf_pm = float(tr_all["team_pf"].sum() / max(tr_all["team_min"].sum(), 1.0))
    for c in ["prior_fta_pm", "prior_pf_pm", "prior_pts_pm", "opp_prior_fta_pm"]:
        tr_all[c] = tr_all[c].fillna(tr_all[c].median())
    tr_all["prior_ppg"] = tr_all["prior_pts_pm"] * 200.0 / 5.0
    lam = np.clip(tr_all["prior_pf_pm"] * 5.0 *
                  np.clip(tr_all["opp_prior_fta_pm"] / max(league_fta_pm, 1e-6), 0.8, 1.25), 0.15, 1.2)
    lb = np.rint(lam / 0.05).astype(int)
    b_map = {k: float(team_bonus_fta(np.array([k * 0.05]))[0]) for k in range(1, 30)}
    tr_all["pred_bonus_fta"] = [b_map.get(k, 0.0) for k in lb]
    home = tr_all[tr_all["home_away"].astype(str).str.lower().isin(["home"])].copy()
    away = tr_all[tr_all["home_away"].astype(str).str.lower().isin(["away"])].copy()
    hcols = ["game_id", "prior_ppg", "pred_bonus_fta"]
    gf = home[hcols].rename(columns={c: "h_" + c for c in hcols[1:]}).merge(
        away[hcols].rename(columns={c: "a_" + c for c in hcols[1:]}), on="game_id", how="inner")
    trm = cbb_games[cbb_games["season_label"].isin(["2023-24", "2024-25", "2025-26"])][
        ["game_id", "total", "total_points", "y_over", "p_over_market", "date"]].copy()
    gtr = trm.merge(gf, on="game_id", how="inner")
    Xtr = np.column_stack([np.ones(len(gtr)), gtr["h_prior_ppg"], gtr["a_prior_ppg"],
                           gtr["h_pred_bonus_fta"] + gtr["a_pred_bonus_fta"]])
    coef, *_ = np.linalg.lstsq(Xtr, gtr["total_points"].to_numpy(float), rcond=None)
    sigma = float(np.std(gtr["total_points"].to_numpy(float) - Xtr @ coef))
    f3_ncaab = predict_ncaab_f3(cbb_tg, cbb_games,
                                {"league_fta_pm": league_fta_pm, "league_pf_pm": league_pf_pm,
                                 "coef": coef, "sigma": sigma})
    nf3 = {"n_legs_liquid": int(len(f3_ncaab))}
    if len(f3_ncaab):
        y = f3_ncaab["y"].to_numpy(float)
        ask = f3_ncaab["ask"].to_numpy(float)
        cost = ask + f3_ncaab["fee"].to_numpy(float)
        sel = f3_ncaab["edge"].to_numpy(float) > 0
        rd = boot_roi_cluster(y, cost, sel, f3_ncaab["date"].to_numpy(), SEED + 800)
        rg = boot_roi_cluster(y, cost, sel, f3_ncaab["gid"].to_numpy(), SEED + 801)
        nf3.update({
            "n_model_selected": int(sel.sum()),
            "model_selected_roi": {"roi": rd["roi"], "n_traded": rd["n_traded"],
                                   "roi_ci_date": rd["ci95"], "roi_ci_gid": rg["ci95"],
                                   "n_dates_selected": int(f3_ncaab.loc[sel, "date"].nunique()),
                                   "n_games_selected": int(f3_ncaab.loc[sel, "gid"].nunique())},
            "brier_model": float(np.mean((f3_ncaab["p_model"] - y) ** 2)),
            "brier_market": float(np.mean((ask - y) ** 2)),
            "hit_rate": float(y.mean()), "mean_ask": float(ask.mean()),
            "date_range": [str(f3_ncaab["date"].min()), str(f3_ncaab["date"].max())],
            "note": "ncaab_legs FWD ask=a; no bid column (ask==anchor), so spread<=0.05 filter unavailable for NCAAB panel",
        })
        all_tests.append(("F3_NCAAB|ask|roi_date", rd.get("p_le0")))
        all_tests.append(("F3_NCAAB|ask|roi_gid", rg.get("p_le0")))
        log(f"NCAAB F3: n={len(f3_ncaab)} sel={int(sel.sum())} ROI={rd['roi']}")

    # ---------------- multiplicity ----------------
    labels = [t[0] for t in all_tests]
    pvals = [t[1] if t[1] is not None else 1.0 for t in all_tests]
    qb, qh = bh_holm(pvals)
    test_rows = []
    for i, (lab, p) in enumerate(all_tests):
        test_rows.append({"test": lab, "p": safe(p), "q_bh": safe(qb[i]),
                          "p_holm": safe(qh[i]), "estimate": None})
    est_map = {}
    for fn, fr in fold_results.items():
        for metric in ["dBrier", "dLogLoss"]:
            for tag in ["gid", "date"]:
                r = fr["mix_vs_market"][f"{metric}_{tag}"]
                est_map[f"{fn}|market|{metric}_{tag}"] = r["estimate"]
    for lab, r in ncaab_res.items():
        for metric in ["dBrier", "dLogLoss"]:
            for tag in ["gid", "date"]:
                rr = r[f"{metric}_{tag}"]
                est_map[f"NCAAB|{lab}|market|{metric}_{tag}"] = rr["estimate"]
    for t in test_rows:
        t["estimate"] = safe(est_map.get(t["test"]))
    qmap = {t["test"]: t for t in test_rows}
    mult = {
        "family_size": len(test_rows),
        "bh_q_le_05": int(sum(1 for t in test_rows if t["q_bh"] is not None and t["q_bh"] <= 0.05)),
        "holm_q_le_05": int(sum(1 for t in test_rows if t["p_holm"] is not None and t["p_holm"] <= 0.05)),
        "min_bh_q": safe(min([t["q_bh"] for t in test_rows if t["q_bh"] is not None], default=None)),
        "tests": test_rows,
    }

    def beat_market(fn):
        fr = fold_results[fn]["mix_vs_market"]
        ok = True
        for metric in ["dBrier", "dLogLoss"]:
            for tag in ["gid", "date"]:
                r = fr[f"{metric}_{tag}"]
                ci = r["ci95"]
                if None in ci or not (ci[1] < 0):
                    ok = False
                t = qmap.get(f"{fn}|market|{metric}_{tag}")
                if t is None or t["q_bh"] is None or t["q_bh"] > 0.05:
                    ok = False
        return ok

    beat_f1 = beat_market("F1")
    beat_f2 = beat_market("F2")
    deployable = bool(beat_f1 and beat_f2)
    ms = f3_res.get("model_selected_roi", {})
    cd = ms.get("roi_ci_date") or [None, None]
    cg = ms.get("roi_ci_gid") or [None, None]
    f3_roi_ok = bool(ms.get("roi") is not None and ms.get("roi") > 0 and
                     cd[0] is not None and cg[0] is not None and cd[0] > 0 and cg[0] > 0)
    edge = bool(deployable and f3_roi_ok)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")

    out = {
        "study": STUDY,
        "title": "Foul-Trouble Cascade & Referee-Crew Interaction Simulator (NBA & NCAAB)",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "seed": SEED, "B": B, "verdict": verdict, "edge": edge,
        "deployable_fix": deployable,
        "gates": {"F1_beat_market": beat_f1, "F2_beat_market": beat_f2,
                  "f3_positive_roi_ci": f3_roi_ok},
        "data_audit": {
            "nba_base_rows": int(len(base)), "nba_base_seasons": {str(k): int(v) for k, v in base["season"].value_counts().items()},
            "nba_base_gids": int(base["gid"].nunique()),
            "nba_pf_rows": int(len(pf)), "nba_pf_gids": int(pf["gid"].nunique()),
            "nba_tg_rows": int(len(tg)),
            "officials_map_gids": int(len(omap)), "officials_added_2026_27": int(n_add),
            "excluded_dates_mmdd": list(BAD_MMDD),
            "pbp_audit": pull_audit,
            "ncaab_tg_rows": int(len(cbb_tg)), "ncaab_closing_games": int(len(cbb_games)),
            "ncaab_closing_by_season": {str(k): int(v) for k, v in cbb_games["season_label"].value_counts().items()},
            "f3_nba": {"n_legs_liquid": f3_res.get("n_legs_liquid"),
                       "n_model_selected": f3_res.get("n_model_selected"),
                       "dates": f3_res.get("dates")},
            "f3_ncaab": {"n_legs_liquid": nf3.get("n_legs_liquid"),
                         "n_model_selected": nf3.get("n_model_selected")},
        },
        "folds": FOLDS,
        "fold_results": fold_results,
        "frozen_evaluator_and_blind": frozen_summary,
        "f3_nba": f3_res,
        "ncaab_folds": ncaab_res,
        "f3_ncaab": nf3,
        "multiplicity": mult,
        "why_structural_model_differs_from_market": (
            "Closing market B1 already aggregates public injury/rotation/foul risk; the "
            "Markov cascade adds discrete 2/3/4/5-foul state transitions x player foul rate x "
            "referee-crew whistle tendency x opponent foul-drawing rate. Where the cascade's "
            "truncated-minutes distribution differs from market-implied minutes, it can improve "
            "Brier/log-loss; otherwise market-minus-model calibration dominates."),
        "limitations": [
            "No player-level quarter-by-quarter foul timing exists for 2023-24/2024-25 locally; the 4-quarter cascade is parameterized from training-season box player per-minute foul rates and a regularized coach bench-pull transition matrix estimated from 2025-26 PBP foul-state->substitution events (used as a fixed structural prior across folds, audited, not tuned to prop outcomes; see pbp_audit).",
            "Referee-crew whistle multipliers are additive EB referee effects fit on training-season team PF/poss and FTA/poss; 2026-27 crews come from data/raw/nba_v2/summary gameInfo.officials; unknown crews fall back to multiplier 1.0. Opponent foul-drawing falls back to causal prior opponent FTA/min.",
            "Historical market B1 is the consensus no-vig implied probability in fs_nba_base (not executable Kalshi order-book ask); historical ROI is not part of the gate.",
            "F3 NBA strict panel uses Dec-2026 real_kalshi_combos single-stat legs settled by nba_box scores, spread<=0.05, non-live, DNP excluded; zero refit (params fit on 2023-24..2025-26).",
            "NCAAB has no local player-prop market; the NCAAB extension models game totals from a team-level NCAA bonus/team-foul accumulation cascade (7th/10th team foul bonus), scored vs devigged closing totals. NCAAB F3 asks come from ncaab_legs FWD (a=ask, no bid stored), so spread<=0.05 cannot be enforced there.",
            "No coach identity column exists locally; the bench-pull matrix is league-level with starter/bench prior roles, not team-specific coach parameters.",
        ],
    }
    out = json_clean(out)
    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n")
    write_report(out)
    log(f"VERDICT={verdict} EDGE={edge} DEPLOYABLE_FIX={deployable} "
        f"F1={beat_f1} F2={beat_f2} F3roi={f3_roi_ok}")
    log(f"F1 dBrier={fold_results['F1']['mix_vs_market']['dBrier']:+.6f} "
        f"dLL={fold_results['F1']['mix_vs_market']['dLogLoss']:+.6f}")
    log(f"F2 dBrier={fold_results['F2']['mix_vs_market']['dBrier']:+.6f} "
        f"dLL={fold_results['F2']['mix_vs_market']['dLogLoss']:+.6f}")

    pv = subprocess.run([sys.executable, str(HERE / "verify_study_evidence.py"), str(OUT_JSON)],
                        cwd=str(HERE), capture_output=True, text=True)
    log("verify_study_evidence rc=", pv.returncode, pv.stdout.strip()[:300])
    if pv.returncode == 0:
        append_master(out)
    else:
        log("WARNING: verify failed; not appending MASTER_FINDINGS:", pv.stdout[:500], pv.stderr[:300])
    log("done")


def write_report(out):
    L = []
    A = L.append
    A(f"# {out['study']}: {out['title']}\n")
    A(f"Generated: {out['generated_at']} | seed={out['seed']} | B={out['B']}\n")
    A(f"**Verdict: {out['verdict']}** (EDGE={out['edge']}, DEPLOYABLE_FIX={out['deployable_fix']})\n")
    A("## 1. Data audit\n")
    da = out["data_audit"]
    A(f"- NBA base rows={da['nba_base_rows']} gids={da['nba_base_gids']} seasons={da['nba_base_seasons']}; Nov 28-29 excluded.")
    A(f"- player_features rows={da['nba_pf_rows']} gids={da['nba_pf_gids']}; team_games rows={da['nba_tg_rows']}.")
    A(f"- officials map gids={da['officials_map_gids']} (+{da['officials_added_2026_27']} 2026-27 from nba_v2 summary).")
    pb = da["pbp_audit"]
    A(f"- PBP audit ({pb['source']}): games={pb['n_games']}, foul events={pb['n_foul_events']}.")
    A("| foul state | events | pulled within 120s | rate | regularized prior |")
    A("|---|---:|---:|---:|---:|")
    for k, v in sorted(pb["raw_by_state"].items()):
        A(f"| {k} | {v['n']} | {v['pulled_within_120s']} | {v['rate']:.3f} | {pb['regularized_prior'].get(k):.3f} |")
    A("")
    A(f"- NCAAB team-game rows={da['ncaab_tg_rows']}; closing games={da['ncaab_closing_games']} by season={da['ncaab_closing_by_season']}.")
    A("")
    A("## 2. Structural Markov foul cascade\n")
    for fn, fr in out["fold_results"].items():
        sp = fr["structural_params"]
        A(f"- **{fn}** train={sp['train_seasons']}: league PF/min={sp['league_pf_per_min']:.4f}, "
          f"OT rate={sp['ot_rate']:.4f}, minutes calibration c={sp['minutes_calibration_c']:.3f}, "
          f"crew foul refs={sp['crew_effect_foul_n_refs']} std={sp['crew_effect_foul_std']}; "
          f"pull matrix={ {k: round(v,3) for k,v in sp['pull_matrix'].items()} }.")
        A(f"  - dispersion: " + ", ".join(f"{s}:r={sp['dispersion'][s]['r']},pi={sp['dispersion'][s]['pi']:.3f}" for s in STATS) + ".")
    A("")
    A("## 3. OOS vs closing market B1 (NBA player props, all main+alt rungs)\n")
    A("| fold | n | games | dates | Brier model | Brier market | dBrier | dBrier gid CI95 | dBrier date CI95 | dLogLoss | dLogLoss gid CI95 | dLogLoss date CI95 |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|---|")
    for fn, fr in out["fold_results"].items():
        m = fr["mix_vs_market"]
        A(f"| {fn} | {m['n']} | {m['n_games']} | {m['n_dates']} | {m['brier_model']:.6f} | "
          f"{m['brier_market']:.6f} | {m['dBrier']:+.6f} | {m['dBrier_gid']['ci95']} | "
          f"{m['dBrier_date']['ci95']} | {m['dLogLoss']:+.6f} | {m['dLogLoss_gid']['ci95']} | "
          f"{m['dLogLoss_date']['ci95']} |")
    A("")
    A("| fold | tail n (80-99%) | tail ECE model | tail ECE market | main n | main dBrier | alt n | alt dBrier | RA dBrier | RA dLogLoss |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for fn, fr in out["fold_results"].items():
        m = fr["mix_vs_market"]
        mn = m["by_rung"].get("main", {})
        al = m["by_rung"].get("alt", {})
        ra = fr["ra_vs_market"]
        A(f"| {fn} | {m.get('tail_n')} | {m.get('tail_ece_model')} | {m.get('tail_ece_market')} | "
          f"{mn.get('n')} | {mn.get('brier_model', 6.0)-mn.get('brier_market', 0.0):+.5f} | "
          f"{al.get('n')} | {al.get('brier_model', 6.0)-al.get('brier_market', 0.0):+.5f} | "
          f"{ra['dBrier']:+.6f} | {ra['dLogLoss']:+.6f} |")
    A("")
    A("### Foul-trouble diagnostics (OOS test seasons)\n")
    A("| fold | mean P(foul-trouble min lost) | mean P(f>=4) | mean P(f=6) | mean pred min | mean actual min | corr(pred loss, bench min resid) | corr(pred loss, FTA resid) |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|")
    for fn, fr in out["fold_results"].items():
        m = fr["mix_vs_market"]
        tr = m["team_redistribution"]
        A(f"| {fn} | {m['mean_p_lost']:.4f} | {m['mean_p_foul4']:.4f} | {m['mean_p_foul6']:.4f} | "
          f"{m['mean_pred_min']:.2f} | {m['mean_actual_min']:.2f} | "
          f"{tr['corr_pred_loss_bench_resid']} | {tr['corr_pred_loss_fta_resid']} |")
    A("")
    A("## 4. NCAAB structural team-foul cascade totals (devigged closing B1)\n")
    A("| test season | n games | dates | Brier model | Brier market | dBrier | dBrier gid CI95 | dBrier date CI95 | dLogLoss | dLogLoss gid CI95 | dLogLoss date CI95 | mean pred bonus FTA |")
    A("|---|---:|---:|---:|---:|---:|---|---|---:|---|---|---:|")
    def _f6(v):
        return f"{v:.6f}" if isinstance(v, (int, float)) else str(v)

    def _f3(v):
        return f"{v:.3f}" if isinstance(v, (int, float)) else str(v)

    for lab, r in out["ncaab_folds"].items():
        A(f"| {lab} | {r.get('n')} | {r.get('n_dates')} | {_f6(r.get('brier_model'))} | {_f6(r.get('brier_market'))} | "
          f"{_f6(r.get('dBrier'))} | {r.get('dBrier_gid', {}).get('ci95')} | {r.get('dBrier_date', {}).get('ci95')} | "
          f"{_f6(r.get('dLogLoss'))} | {r.get('dLogLoss_gid', {}).get('ci95')} | {r.get('dLogLoss_date', {}).get('ci95')} | "
          f"{_f3(r.get('mean_pred_bonus_fta'))} |")
    A("")
    A("## 5. Zero-refit Dec-2026 real Kalshi ceil-fee ask check\n")
    f3 = out["f3_nba"]
    A(f"- NBA strict panel: liquid legs={f3.get('n_legs_liquid')}, model-selected={f3.get('n_model_selected')}, "
      f"dates={f3.get('dates')}; selected ROI={f3.get('model_selected_roi',{}).get('roi')} "
      f"(n_traded={f3.get('model_selected_roi',{}).get('n_traded')}, "
      f"date CI={f3.get('model_selected_roi',{}).get('roi_ci_date')}, "
      f"gid CI={f3.get('model_selected_roi',{}).get('roi_ci_gid')}); "
      f"all-liquid ROI={f3.get('all_liquid_roi',{}).get('roi')} (n={f3.get('all_liquid_roi',{}).get('n')}).")
    A(f"- NBA selected Brier model/market={f3.get('brier_model')}/{f3.get('brier_market')}, "
      f"log-loss model/market={f3.get('log_loss_model')}/{f3.get('log_loss_market')}.")
    nf = out["f3_ncaab"]
    A(f"- NCAAB F3 panel: liquid legs={nf.get('n_legs_liquid')}, model-selected={nf.get('n_model_selected')}, "
      f"ROI={nf.get('model_selected_roi',{}).get('roi')} "
      f"(date CI={nf.get('model_selected_roi',{}).get('roi_ci_date')}, "
      f"gid CI={nf.get('model_selected_roi',{}).get('roi_ci_gid')}); note={nf.get('note')}.")
    A("")
    A("## 6. Multiplicity family (BH / Holm)\n")
    A(f"- Tests: {out['multiplicity']['family_size']}, BH q<=0.05: {out['multiplicity']['bh_q_le_05']}, "
      f"Holm q<=0.05: {out['multiplicity']['holm_q_le_05']}, min BH q={out['multiplicity']['min_bh_q']}.")
    A("| test | estimate | p | q_BH | p_Holm |")
    A("|---|---:|---:|---:|---:|")
    for t in out["multiplicity"]["tests"]:
        A(f"| {t['test']} | {t.get('estimate')} | {t.get('p')} | {t.get('q_bh')} | {t.get('p_holm')} |")
    A("")
    A("## 7. Pass/fail gate\n")
    A(f"- F1 beats market Brier & log-loss (both cluster CIs <0, BH q<=0.05): {out['gates']['F1_beat_market']}")
    A(f"- F2 beats market Brier & log-loss (both cluster CIs <0, BH q<=0.05): {out['gates']['F2_beat_market']}")
    A(f"- Dec-2026 real Kalshi NBA ROI >0 with CI>0: {out['gates']['f3_positive_roi_ci']}")
    A(f"- **Verdict: {out['verdict']}** (EDGE={out['edge']}, DEPLOYABLE_FIX={out['deployable_fix']}).\n")
    A("## 8. Frozen evaluator / blind recompute\n")
    for fn, fs in out["frozen_evaluator_and_blind"].items():
        A(f"- {fn}: frozen_eval_rc={fs.get('frozen_eval_rc')}, blind_rc={fs.get('blind_rc')}, "
          f"blind_result={fs.get('blind_result')}, blocks={fs.get('blind_blocks')}; "
          f"artifacts `{fs.get('eval_json')}`, `{fs.get('blind_json')}`.")
    A("")
    A("## 9. Limitations\n")
    for lim in out["limitations"]:
        A(f"- {lim}")
    A("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))


def append_master(out):
    try:
        txt = open(MASTER).read() if os.path.exists(MASTER) else ""
    except Exception:
        txt = ""
    if "## FBQ-364 verified summary" in txt:
        log("MASTER_FINDINGS already contains FBQ-364 summary; skipping append")
        return
    f1 = out["fold_results"]["F1"]["mix_vs_market"]
    f2 = out["fold_results"]["F2"]["mix_vs_market"]
    f3 = out["f3_nba"]
    ms = f3.get("model_selected_roi", {})
    nf = out["f3_ncaab"]
    nc = out["ncaab_folds"]
    lines = [
        "",
        "## FBQ-364 verified summary (2026-12-23)",
        f"1. **Verdict: {out['verdict']}** (EDGE={out['edge']}, DEPLOYABLE_FIX={out['deployable_fix']}); discrete 4-quarter foul-state Markov cascade "
        "(2/3/4/5-foul bench-pull matrix from 2025-26 PBP) x causal player foul rate x referee-crew EB multiplier x opponent FTA/min multiplier "
        f"convolved with NB2/ZINB; F1 test 2024-25, F2 test 2025-26, zero gid overlap, Nov 28-29 excluded, B=1000 gid+date clustered bootstrap, full-family BH+Holm over {out['multiplicity']['family_size']} tests.",
        f"2. **NBA OOS vs closing market B1:** F1 n={f1['n']} Brier {f1['brier_model']:.6f} vs {f1['brier_market']:.6f} "
        f"(dBrier {f1['dBrier']:+.6f}, gid CI {f1['dBrier_gid']['ci95']}, date CI {f1['dBrier_date']['ci95']}), dLogLoss {f1['dLogLoss']:+.6f}; "
        f"F2 n={f2['n']} Brier {f2['brier_model']:.6f} vs {f2['brier_market']:.6f} "
        f"(dBrier {f2['dBrier']:+.6f}, gid CI {f2['dBrier_gid']['ci95']}, date CI {f2['dBrier_date']['ci95']}), dLogLoss {f2['dLogLoss']:+.6f}; "
        f"foul-trouble mean P(lost min) F1={f1['mean_p_lost']:.3f}/F2={f2['mean_p_lost']:.3f}, corr(pred loss, bench resid) F1={f1['team_redistribution']['corr_pred_loss_bench_resid']}/F2={f2['team_redistribution']['corr_pred_loss_bench_resid']}.",
        f"3. **NCAAB team-foul cascade totals vs devigged closing B1:** 2024-25 n={nc['2024-25']['n']} dBrier {nc['2024-25']['dBrier']:+.6f} dLogLoss {nc['2024-25']['dLogLoss']:+.6f}; "
        f"2025-26 n={nc['2025-26']['n']} dBrier {nc['2025-26']['dBrier']:+.6f} dLogLoss {nc['2025-26']['dLogLoss']:+.6f}; "
        f"F3 NCAAB liquid={nf.get('n_legs_liquid')} sel={nf.get('n_model_selected')} ROI={nf.get('model_selected_roi',{}).get('roi')}.",
        f"4. **F3 Dec-2026 real Kalshi ceil-fee ask (NBA strict, spread<=0.05, DNP excluded):** liquid={f3.get('n_legs_liquid')} sel={f3.get('n_model_selected')} "
        f"ROI={ms.get('roi')} date CI={ms.get('roi_ci_date')} gid CI={ms.get('roi_ci_gid')}; all-liquid ROI={f3.get('all_liquid_roi',{}).get('roi')}; "
        f"multiplicity BH q<=0.05={out['multiplicity']['bh_q_le_05']} Holm={out['multiplicity']['holm_q_le_05']} min BH q={out['multiplicity']['min_bh_q']}.",
        f"5. **Artifacts:** `{STEM}.py/.json/.md`, `fbq364_work/` frozen-eval/blind JSONs; read-only parquet/pickle/JSONL inputs, no SQLite opened, no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git commit/push.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n".join(lines) + "\n")
    log("appended FBQ-364 5-line summary to MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
