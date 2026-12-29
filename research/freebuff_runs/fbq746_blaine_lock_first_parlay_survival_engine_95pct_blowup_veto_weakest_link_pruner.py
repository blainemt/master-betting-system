#!/usr/bin/env python3
"""FBQ-746: Blaine P1 Lock-First Parlay Survival Engine
(95th-Pct Blow-Up Veto + Sharp Unanimity / Trap Flag + Weakest-Link Pruner).

Research only. Read-only derived parquet/pkl/jsonl inputs; local Python + NumPy +
SciPy + DuckDB. No SQLite/db files opened or written. No live wiring, orders, API
calls, secrets, bets, git commit or push. Outputs only in research/freebuff_runs/.

CoS-064 guardrails
  1. translated_main_fair (fair == ask, zero-vig synthetic) NEVER used.
     Historical F1/F2 use real-vig consensus_main / book_contract / book_game_contract
     rows only (ask > fair, spread proxy ask-fair <= 0.05); F3 uses real Kalshi asks
     from research/model_continuous/quote_time_log/ joined to results.jsonl.
  2. ET slate_date from UTC timestamps -> America/New_York everywhere; never raw
     UTC [:10] slicing on box-score/quote timestamps. F3 coverage gate: >= 15 ET
     dates and >= 23k YES legs from quote_time_log + results.jsonl (Dec-2026),
     Nov 28-29 excluded.
  3. No maker-ROI/EDGE claim. Maker diagnostic only via maker_fill_simulator.py on
     fbq404_work/shadow_sim.parquet (>=15 ET dates required for any maker claim;
     shadow_sim currently covers 10 ET dates -> diagnostic only).
  4. 07007884a: no nth-root RFQ smearing and no naive pA*pB independent baselines
     for same-player SGPs (parlay survival here is exact full-parlay all-hit event
     rate on disjoint single-leg markets; no RFQ pricing claim).

Outputs:
  - fbq746_blaine_lock_first_parlay_survival_engine_95pct_blowup_veto_weakest_link_pruner.py
  - ...md, ...json, ..._preds.csv
  - compact 5-line summary appended to MASTER_FINDINGS.md (if not already present)
"""
from __future__ import annotations

import glob
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ-746"
STEM = "fbq746_blaine_lock_first_parlay_survival_engine_95pct_blowup_veto_weakest_link_pruner"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq746_work"

PARLAY_LEGS = HERE / "fs_parlay_legs.parquet"
NBA_BASE = HERE / "fs_nba_base.parquet"
NBA_BOX = HERE / "fbq491_work/box_all.pkl"
NHL_DS = HERE / "fs_nhl_dataset.parquet"
NHL_CF = HERE / "fs_nhl_contracts_features.parquet"
NFL_DS = HERE / "fs_nfl_dataset.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
ODDS_API_EVENT_GLOB = str(ROOT / "data/odds_api_historical/event_odds/**/*.parquet")
ODDS_API_MANIFEST = ROOT / "data/odds_api_historical/manifest.json"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMP = HERE / "blind_recompute.py"

ET = ZoneInfo("America/New_York")
SEED = 7462026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 80
MIN_F3_DATES = 15
MIN_LEGS_GATE = 23000
NOV_EXCL = {"2026-11-28", "2026-11-29"}
REAL_SOURCES = {"consensus_main", "book_contract", "book_game_contract"}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
PROP_MARKETS = {
    "NBA": {"pts": "pts", "reb": "reb", "ast": "ast", "tpm": "tpm"},
    "NFL": {
        "player_reception_yds": "receiving_yards",
        "player_receptions": "receptions",
        "player_rush_yds": "rushing_yards",
    },
    "NHL": {"player_points": "y_points", "player_shots_on_goal": "y_sog"},
}
F3_SERIES_MKT = {
    "KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBA3ST": "ast",
    "KXNBAAST": "ast", "KXNBA3PT": "tpm", "KXNHLPTS": "y_points",
}
NBA_F3_SERIES = {"KXNBAPTS": "pts", "KXNBAREB": "reb",
                 "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
NHL_F3_SERIES = {"KXNHLPTS": "y_points"}
N_GRID = [20, 25, 30, 35, 40]

BASE_FEATS = ["o_tail_norm", "near2_rate", "o_loss_rate", "o_z", "trap_dist_flag",
              "trap_gap_dist", "l20_n_log", "sd_ratio"]
CREATIVE_FEATS = {
    "cv_minramp_tail": "cr_minramp_tail",
    "cv_near1_rate": "cr_near1_rate",
    "cv_sd_x_tail": "cr_sd_x_tail",
}
TAIL_COLS = [
    "l20_n", "l20_mean", "l20_sd", "l20_q95", "l20_q05", "l20_max", "l20_min",
    "near2_count", "near1_count", "over_count", "near2_rate", "near1_rate",
    "over_rate", "l20_min_mean", "l20_min_last5", "l20_min_trend",
]

WORK.mkdir(parents=True, exist_ok=True)


def log(msg):
    print(f"[FBQ-746 {time.time()-T0:7.1f}s] {msg}", flush=True)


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


def norm_name(s):
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+(jr|sr|ii|iii|iv|v)$", "", s.strip())
    return re.sub(r"\s+", " ", s)


def nhl_key(name):
    """Initial + last name key for NHL Kalshi<->dataset matching ('Josh Norris' -> 'j norris')."""
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode()
    s = s.lower()
    s = re.sub(r"[^a-z ]", " ", s).split()
    if len(s) == 0:
        return ""
    if len(s) == 1:
        return s[0]
    return f"{s[0][0]} {s[-1]}"


def untracked_path(p):
    """No-overwrite guard: never overwrite a git-tracked report/json."""
    rel = os.path.relpath(str(p), str(ROOT))
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
                           capture_output=True, text=True)
        if r.returncode == 0:
            b, e = os.path.splitext(str(p))
            for suf in ["_v2", "_v3", "_v4"]:
                q = b + suf + e
                r2 = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                                     os.path.relpath(q, str(ROOT))], capture_output=True, text=True)
                if r2.returncode != 0:
                    return Path(q)
            return Path(b + "_vnew" + e)
    except Exception:
        pass
    return Path(p)


def logit_p(p, eps=1e-5):
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def fee_ceil(a, rate=TAKER):
    a = np.clip(np.asarray(a, dtype=float), 0.0, 1.0)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


def logloss_vec(p, y):
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def _seed_label(label, seed0):
    h = int(hashlib.md5(str(label).encode()).hexdigest()[:8], 16)
    return (int(seed0) + h) % (2 ** 31 - 1)


def cluster_boot(delta, clusters, label="x", B=None):
    B = B_BOOT if B is None else B
    rng = np.random.default_rng(_seed_label(label, SEED))
    clusters = pd.Series(clusters).astype(str).values
    delta = np.asarray(delta, float)
    if len(delta) == 0:
        return [None, None], None
    uc, inv = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inv, weights=delta)
    cnts = np.bincount(inv)
    n = len(uc)
    if n < 5:
        return [None, None], None
    idx = rng.integers(0, n, size=(B, n))
    den = cnts[idx].sum(axis=1)
    den = np.where(den > 0, den, 1)
    bs = sums[idx].sum(axis=1) / den
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(np.mean(delta))
    p = np.mean(bs <= 0) if d0 >= 0 else np.mean(bs >= 0)
    p = min(1.0, 2 * float(p))
    return [float(lo), float(hi)], p


def cluster_boot_roi(profit, cost, gid, date, label="roi", B=None):
    B = B_BOOT if B is None else B
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    if len(profit) == 0 or cost.sum() <= 0:
        return {"n": 0, "roi": None, "ci_gid": [None, None], "ci_date": [None, None],
                "p_gid": None, "p_date": None, "p_cons": None, "ci_pos": False}

    def one(cl, tag):
        rng = np.random.default_rng(_seed_label(label + tag, SEED))
        uc, inv = np.unique(pd.Series(cl).astype(str).values, return_inverse=True)
        ps = np.bincount(inv, weights=profit)
        cs = np.bincount(inv, weights=cost)
        n = len(uc)
        if n < 5:
            return [None, None], None
        idx = rng.integers(0, n, size=(B, n))
        tot_c = cs[idx].sum(axis=1)
        tot_c = np.where(tot_c > 0, tot_c, 1)
        bs = ps[idx].sum(axis=1) / tot_c
        lo, hi = np.percentile(bs, [2.5, 97.5])
        p = float(np.mean(bs <= 0))
        return [float(lo), float(hi)], p

    ci_g, p_g = one(gid, "_g")
    ci_d, p_d = one(date, "_d")
    roi = float(profit.sum() / cost.sum())
    ps = [x for x in (p_g, p_d) if x is not None]
    p_cons = float(max(ps)) if ps else None
    ci_pos = bool(ci_g[0] is not None and ci_g[0] > 0 and ci_d[0] is not None and ci_d[0] > 0)
    return {"n": int(len(profit)), "roi": roi, "ci_gid": ci_g, "ci_date": ci_d,
            "p_gid": p_g, "p_date": p_d, "p_cons": p_cons, "ci_pos": ci_pos}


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


def fit_offset(Xtr, ytr, off, l2=25.0):
    X = np.asarray(Xtr, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    mu = np.nanmean(X, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isnan(X), mu, X)
    Xf = np.where(np.isinf(Xf), mu, Xf)
    sd = np.nanstd(Xf, axis=0)
    sd = np.where((sd > 0) & np.isfinite(sd), sd, 1.0)
    Z = (Xf - mu) / sd
    y = np.asarray(ytr, dtype=float)
    o = np.asarray(off, dtype=float)

    def f(w):
        z = Z @ w[:-1] + w[-1] + o
        return (np.logaddexp(0, z) - y * z).mean() + 0.5 * l2 * np.sum(w[:-1] ** 2) / max(len(y), 1)

    def g(w):
        z = Z @ w[:-1] + w[-1] + o
        p = expit(z)
        e = (p - y) / max(len(y), 1)
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / max(len(y), 1)
        gw[-1] = e.sum()
        return gw

    r = minimize(f, np.zeros(Z.shape[1] + 1), jac=g, method="L-BFGS-B", options={"maxiter": 500})
    return r.x, mu, sd


def predict_offset(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    Xf = np.where(np.isnan(X), mu, X)
    Xf = np.where(np.isinf(Xf), mu, Xf)
    return expit(((Xf - mu) / sd) @ w[:-1] + w[-1] + np.asarray(off, dtype=float))


# ===========================================================================
# 1. Player game logs and trailing L20/95th-percentile features
# ===========================================================================
def prepare_player_logs():
    log("load player game logs (NBA box_all, NFL/NHL datasets) for causal L20 tails")
    logs = {}
    # NBA
    box = pd.read_pickle(NBA_BOX)
    box = box[box["date_et"].notna()].copy()
    box["date"] = box["date_et"].astype(str).str[:10]
    box["min"] = pd.to_numeric(box["min"], errors="coerce")
    box = box[(box["dnp"].fillna(0) == 0) & (box["min"].fillna(0) > 0)].copy()
    box["pid"] = box["pid"].astype(str)
    box = box.drop_duplicates(["gid", "pid"], keep="first")
    parts = []
    for st in ["pts", "reb", "ast", "tpm"]:
        d = box[["pid", "date", "gid", st, "min"]].rename(columns={st: "value"}).copy()
        d["stat"] = st
        parts.append(d[["pid", "stat", "date", "value", "min"]])
    nba = pd.concat(parts, ignore_index=True)
    nba["key"] = nba["pid"].astype(str)
    logs["NBA"] = nba[["key", "stat", "date", "value", "min"]].copy()
    # NFL
    nfl = pd.read_parquet(NFL_DS, columns=["gid", "player_name", "date",
                                           "receiving_yards", "receptions", "rushing_yards"])
    nfl["date"] = pd.to_datetime(nfl["date"]).dt.strftime("%Y-%m-%d")
    nfl["key"] = "NFL|" + nfl["player_name"].map(norm_name)
    nfl = nfl.drop_duplicates(["gid", "key"], keep="first")
    parts = []
    for mk, st in PROP_MARKETS["NFL"].items():
        d = nfl[["key", "date", "gid", st]].rename(columns={st: "value"}).copy()
        d["stat"] = st
        d["min"] = np.nan
        parts.append(d[["key", "stat", "date", "value", "min"]])
    logs["NFL"] = pd.concat(parts, ignore_index=True)
    # NHL
    nhl = pd.read_parquet(NHL_DS, columns=["gid", "pid", "date", "y_points", "y_sog"])
    nhl["date"] = pd.to_datetime(nhl["date"]).dt.strftime("%Y-%m-%d")
    nhl["key"] = "NHL|" + nhl["pid"].astype(str)
    nhl = nhl.drop_duplicates(["gid", "key"], keep="first")
    parts = []
    for st in ["y_points", "y_sog"]:
        d = nhl[["key", "date", "gid", st]].rename(columns={st: "value"}).copy()
        d["stat"] = st
        d["min"] = np.nan
        parts.append(d[["key", "stat", "date", "value", "min"]])
    logs["NHL"] = pd.concat(parts, ignore_index=True)
    for sp, d in logs.items():
        d["value"] = pd.to_numeric(d["value"], errors="coerce")
        d = d[d["value"].notna()].copy()
        d["date"] = d["date"].astype(str).str[:10]
        logs[sp] = d.sort_values(["key", "stat", "date"], kind="mergesort").reset_index(drop=True)
        log(f"  {sp}: log rows={len(d):,} keys={d['key'].nunique():,} "
            f"dates={d['date'].min()}..{d['date'].max()}")
    return logs


def build_log_index(log_df):
    idx = {}
    for (k, st), g in log_df.groupby(["key", "stat"], sort=False):
        g = g.sort_values(["date"], kind="mergesort")
        idx[(k, st)] = (
            g["date"].to_numpy(dtype=str),
            g["value"].to_numpy(dtype=float),
            g["min"].to_numpy(dtype=float) if "min" in g.columns else None,
        )
    return idx


def attach_tail_features(df, log_index):
    """Attach strictly-prior trailing L20 stats, empirical q95/q05 ceiling/floor,
    and near-threshold counts. df must contain pid_key, stat, date, line, side."""
    df = df.reset_index(drop=True).copy()
    n = len(df)
    out = {c: np.full(n, np.nan, dtype=float) for c in TAIL_COLS}
    df["line"] = pd.to_numeric(df["line"], errors="coerce").astype(float)
    line_arr = df["line"].to_numpy(float)
    th_arr = np.where(np.isclose(np.mod(line_arr, 1.0), 0.0), line_arr + 0.5, line_arr)
    side_arr = df["side"].astype(str).str.upper().to_numpy()
    dates_arr = df["date"].astype(str).str[:10].to_numpy()
    groups = df.groupby(["pid_key", "stat"], sort=False).indices
    for (pk, st), rows in groups.items():
        ent = log_index.get((pk, st))
        if ent is None:
            continue
        dts, vals, mins = ent
        if len(dts) == 0:
            continue
        rd = dates_arr[rows]
        for dt in np.unique(rd):
            pos = int(np.searchsorted(dts, str(dt), side="left"))
            if pos <= 0:
                continue
            lo = max(0, pos - 20)
            w = vals[lo:pos]
            if len(w) == 0:
                continue
            ro = rows[rd == dt]
            nn = float(len(w))
            out["l20_n"][ro] = nn
            out["l20_mean"][ro] = float(np.mean(w))
            out["l20_sd"][ro] = float(np.std(w, ddof=1)) if len(w) > 1 else 0.0
            out["l20_q95"][ro] = float(np.percentile(w, 95))
            out["l20_q05"][ro] = float(np.percentile(w, 5))
            out["l20_max"][ro] = float(np.max(w))
            out["l20_min"][ro] = float(np.min(w))
            th = th_arr[ro]
            sides = side_arr[ro]
            is_no = sides == "NO"
            wm = w[None, :]
            a2 = np.where(is_no[:, None], wm >= (th - 2.0)[:, None], wm <= (th + 2.0)[:, None])
            a1 = np.where(is_no[:, None], wm >= (th - 1.0)[:, None], wm <= (th + 1.0)[:, None])
            ah = wm >= th[:, None]
            c2 = a2.sum(axis=1).astype(float)
            c1 = a1.sum(axis=1).astype(float)
            ch = ah.sum(axis=1).astype(float)
            out["near2_count"][ro] = c2
            out["near1_count"][ro] = c1
            out["over_count"][ro] = ch
            out["near2_rate"][ro] = c2 / nn
            out["near1_rate"][ro] = c1 / nn
            out["over_rate"][ro] = ch / nn
            if mins is not None:
                mw = mins[lo:pos]
                if len(mw) > 0 and np.isfinite(mw).any():
                    out["l20_min_mean"][ro] = float(np.nanmean(mw))
                    out["l20_min_last5"][ro] = float(np.nanmean(mw[-5:]))
                    out["l20_min_trend"][ro] = float(np.nanmean(mw[-5:]) - np.nanmean(mw))
    for c in TAIL_COLS:
        df[c] = out[c]
    return df


def add_engine_derived(df):
    """Derive blow-up veto, trap flags, fragility score, p_dist, engine features."""
    df = df.reset_index(drop=True).copy()
    line = pd.to_numeric(df["line"], errors="coerce").to_numpy(float)
    th = np.where(np.isclose(np.mod(line, 1.0), 0.0), line + 0.5, line)
    side = df["side"].astype(str).str.upper().to_numpy()
    is_no = side == "NO"
    q95 = pd.to_numeric(df["l20_q95"], errors="coerce").to_numpy(float)
    q05 = pd.to_numeric(df["l20_q05"], errors="coerce").to_numpy(float)
    mean = pd.to_numeric(df["l20_mean"], errors="coerce").to_numpy(float)
    sd = pd.to_numeric(df["l20_sd"], errors="coerce").to_numpy(float)
    near2 = pd.to_numeric(df["near2_count"], errors="coerce").to_numpy(float)
    over_rate = pd.to_numeric(df["over_rate"], errors="coerce").to_numpy(float)
    l20n = pd.to_numeric(df["l20_n"], errors="coerce").to_numpy(float)
    sd_safe = np.where(sd > 0, sd, np.nan)
    denom = np.maximum(sd_safe, 0.5)
    # normal-approximation distribution model (causal, trailing L20)
    p_over = 1.0 - norm.cdf((th - mean) / denom)
    p_dist_side = np.where(is_no, 1.0 - p_over, p_over)
    p_dist_side = np.clip(np.where(l20n >= 5, p_dist_side, np.nan), 1e-4, 1 - 1e-4)
    if "p_dist_fallback" in df.columns:
        fb = pd.to_numeric(df["p_dist_fallback"], errors="coerce").to_numpy(float)
        p_dist_side = np.where(np.isfinite(p_dist_side), p_dist_side, fb)
        p_dist_side = np.clip(p_dist_side, 1e-4, 1 - 1e-4)
    df["p_dist"] = p_dist_side
    df["th"] = th
    # blow-up veto (NO legs: reached/came within 2 units in L20 or 95th-pct ceiling >= line)
    # veto is assigned later from the causal training-fold top-quartile fragility rule
    df["veto"] = 0
    # fragility (tail distance to line on the losing side)
    tail_risk = np.where(is_no, np.maximum(0.0, q95 - th), np.maximum(0.0, th - q05))
    tail_risk = np.where(np.isfinite(tail_risk), tail_risk, np.nan)
    df["fragility"] = tail_risk
    df["o_tail_norm"] = tail_risk / denom
    df["o_loss_rate"] = np.where(is_no, over_rate, 1.0 - over_rate)
    z = (th - mean) / denom
    df["o_z"] = np.where(is_no, -z, z)
    df["l20_n_log"] = np.log1p(np.where(np.isfinite(l20n), l20n, 0.0))
    df["sd_ratio"] = sd / np.maximum(np.abs(np.where(np.isfinite(mean), mean, 0.0)), 1.0)
    # trap flags
    ask = pd.to_numeric(df["ask"], errors="coerce").to_numpy(float)
    band = is_no & (ask >= 0.70 - 1e-9) & (ask <= 0.85 + 1e-9)
    gap_dist = np.where(np.isfinite(p_dist_side), p_dist_side - ask, np.nan)
    df["trap_band"] = band.astype(int)
    df["trap_dist_gap"] = gap_dist
    df["trap_dist_flag"] = (band & (gap_dist >= 0.05)).astype(int)
    df["trap_gap_dist"] = np.maximum(0.0, np.where(band, gap_dist, 0.0))
    if "model_p_live" in df.columns:
        ml = pd.to_numeric(df["model_p_live"], errors="coerce").to_numpy(float)
        gap_live = np.where(np.isfinite(ml), ml - ask, np.nan)
        df["trap_live_gap"] = gap_live
        df["trap_live_flag"] = (band & (gap_live >= 0.05)).astype(int)
    else:
        df["trap_live_gap"] = np.nan
        df["trap_live_flag"] = 0
    # creative candidate variables
    min_trend = pd.to_numeric(df.get("l20_min_trend", pd.Series(np.nan, index=df.index)),
                              errors="coerce").fillna(0.0).to_numpy(float)
    df["cr_minramp_tail"] = df["o_tail_norm"] * min_trend
    df["cr_near1_rate"] = pd.to_numeric(df["near1_rate"], errors="coerce")
    df["cr_sd_x_tail"] = df["sd_ratio"] * df["o_tail_norm"]
    for c in BASE_FEATS + list(CREATIVE_FEATS.values()) + ["fragility", "p_dist"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
    return df


# ===========================================================================
# 2. Historical F1/F2 real-vig prop panel
# ===========================================================================
def build_hist_panel(logs):
    log("build F1/F2 historical real-vig NBA/NFL/NHL prop panel")
    use_cols = ["leg_id", "sport", "season", "date", "gid", "entity", "player_key",
                "market", "side", "line", "alt_dist", "ask", "fair", "hit",
                "price_source", "actual", "f_mean", "f_sd", "f_prior_over"]
    legs = pd.read_parquet(PARLAY_LEGS, columns=use_cols)
    legs = legs[
        legs["sport"].isin(["NBA", "NFL", "NHL"])
        & legs["price_source"].isin(list(REAL_SOURCES))
        & legs["side"].astype(str).str.upper().isin(["YES", "NO"])
        & legs["season"].isin(HIST_SEASONS)
    ].copy()
    legs["date"] = legs["date"].astype(str).str[:10]
    legs = legs[~legs["date"].isin(list(NOV_EXCL))].copy()
    legs["ask"] = pd.to_numeric(legs["ask"], errors="coerce")
    legs["fair"] = pd.to_numeric(legs["fair"], errors="coerce")
    legs["line"] = pd.to_numeric(legs["line"], errors="coerce")
    legs["y"] = pd.to_numeric(legs["hit"], errors="coerce")
    legs["side"] = legs["side"].astype(str).str.upper()
    ok = (legs["ask"].between(0.01, 0.99) & legs["fair"].between(0.01, 0.99)
          & legs["line"].notna() & legs["y"].isin([0, 1]))
    legs = legs[ok].copy()
    legs["spread_proxy"] = legs["ask"] - legs["fair"]
    legs = legs[legs["spread_proxy"].between(0.0, SPREAD_MAX)].copy()
    n0 = len(legs)
    # sport-specific market/stat maps and identity keys
    legs["stat"] = pd.Series([None] * len(legs), index=legs.index, dtype="object")
    legs["pid_key"] = pd.Series([None] * len(legs), index=legs.index, dtype="object")
    for sp in ["NBA", "NFL", "NHL"]:
        m = legs["sport"] == sp
        legs.loc[m, "stat"] = legs.loc[m, "market"].map(PROP_MARKETS[sp])
    # NBA pid via fs_nba_base (gid, player, market, line)
    nb = pd.read_parquet(NBA_BASE, columns=["gid", "pid", "player", "market", "stat", "line"])
    nbmap = nb[["gid", "player", "stat", "line", "pid"]].drop_duplicates(["gid", "player", "stat", "line"])
    m_nba = legs["sport"] == "NBA"
    tmp = legs.loc[m_nba, ["gid", "entity", "stat", "line"]].merge(
        nbmap.rename(columns={"player": "entity", "stat": "stat"}),
        on=["gid", "entity", "stat", "line"], how="left")
    legs.loc[m_nba, "pid_key"] = tmp["pid"].astype(str).to_numpy()
    # NHL pid via fs_nhl_contracts_features (gid, player, market, line)
    cf = pd.read_parquet(NHL_CF, columns=["gid", "player", "market", "line", "pid"])
    cfmap = cf.drop_duplicates(["gid", "player", "market", "line"])
    m_nhl = legs["sport"] == "NHL"
    tmp2 = legs.loc[m_nhl, ["gid", "entity", "market", "line"]].merge(
        cfmap.rename(columns={"player": "entity"}), on=["gid", "entity", "market", "line"], how="left")
    legs.loc[m_nhl, "pid_key"] = "NHL|" + tmp2["pid"].astype(str).to_numpy()
    # NFL key via normalized name
    m_nfl = legs["sport"] == "NFL"
    legs.loc[m_nfl, "pid_key"] = "NFL|" + legs.loc[m_nfl, "entity"].map(norm_name).to_numpy()
    legs["pid_key"] = legs["pid_key"].astype(str)
    legs = legs[legs["stat"].notna()].copy()
    # attach trailing L20 features per sport
    parts = []
    for sp in ["NBA", "NFL", "NHL"]:
        sub = legs[legs["sport"] == sp].copy()
        if len(sub) == 0:
            continue
        sub = attach_tail_features(sub, build_log_index(logs[sp]))
        parts.append(sub)
    legs = pd.concat(parts, ignore_index=True)
    # fallback p_dist for NBA using fs_parlay_legs prior mean/sd if L20 unavailable
    fb = (legs["p_dist"].isna() if "p_dist" in legs.columns else None)
    legs["p_dist_fallback"] = np.nan
    okf = legs["f_mean"].notna() & legs["f_sd"].notna() & (legs["f_sd"] > 0)
    if okf.any():
        line = pd.to_numeric(legs.loc[okf, "line"], errors="coerce").to_numpy(float)
        th = np.where(np.isclose(np.mod(line, 1.0), 0.0), line + 0.5, line)
        po = 1.0 - norm.cdf((th - legs.loc[okf, "f_mean"].to_numpy(float))
                            / np.maximum(legs.loc[okf, "f_sd"].to_numpy(float), 0.5))
        side_no = legs.loc[okf, "side"].astype(str).str.upper().to_numpy() == "NO"
        legs.loc[okf, "p_dist_fallback"] = np.where(side_no, 1.0 - po, po)
    legs = add_engine_derived(legs)
    legs["p_baseline"] = np.clip(legs["fair"].astype(float), 1e-5, 1 - 1e-5)
    legs["p_mid"] = legs["p_baseline"]
    legs["fee"] = fee_ceil(legs["ask"].to_numpy(float))
    legs["cost"] = legs["ask"].to_numpy(float) + legs["fee"].to_numpy(float)
    legs["profit"] = legs["y"].to_numpy(float) - legs["cost"].to_numpy(float)
    legs["fold"] = np.where(legs["season"] == "2024-25", "F1",
                            np.where(legs["season"] == "2025-26", "F2", "TRAIN"))
    legs["price_source_used"] = legs["price_source"]
    legs["mkt_key"] = (legs["sport"].astype(str) + "|" + legs["gid"].astype(str) + "|"
                       + legs["entity"].astype(str) + "|" + legs["market"].astype(str) + "|"
                       + legs["line"].astype(str))
    legs["source_fold"] = "F1_F2_hist"
    featured = bool(legs["l20_n"].notna().sum() > 100)
    audit = {
        "raw_rows": int(n0), "spread_filtered_rows": int(len(legs)),
        "seasons": {str(k): int(v) for k, v in legs.groupby("season").size().items()},
        "by_sport": {str(k): int(v) for k, v in legs["sport"].value_counts().items()},
        "by_sport_dates": {str(k): int(v) for k, v in legs.groupby("sport")["date"].nunique().items()},
        "dates_min": str(legs["date"].min()), "dates_max": str(legs["date"].max()),
        "translated_main_fair_used": 0,
        "feature_coverage": {str(k): float(v) for k, v in
                             legs.groupby("sport")["l20_n"].apply(lambda s: s.notna().mean()).items()},
        "p_dist_coverage": float(legs["p_dist"].notna().mean()),
        "veto_rate_no": float(legs.loc[legs["side"] == "NO", "veto"].mean()),
        "trap_dist_rate_no7085": float(legs.loc[
            (legs["side"] == "NO") & legs["ask"].between(0.70, 0.85), "trap_dist_flag"].mean())
        if ((legs["side"] == "NO") & legs["ask"].between(0.70, 0.85)).any() else None,
        "featured": featured,
    }
    log(f"hist panel rows={len(legs):,} by_sport={audit['by_sport']} "
        f"feature_cov={audit['feature_coverage']} veto_no={audit['veto_rate_no']:.3f}")
    return legs.reset_index(drop=True), audit


# ===========================================================================
# 3. F3 Dec-2026 real Kalshi ask panel
# ===========================================================================
def load_f3_quotes():
    log("F3: load Dec-2026 real Kalshi quotes + results (ET slate dates)")
    con = duckdb.connect()
    con.execute("""CREATE OR REPLACE TEMP TABLE res AS
        SELECT ticker, any_value(result) AS result FROM read_json_auto(?)
        WHERE result IN ('yes','no') GROUP BY ticker""", [str(RESULTS_JL)])
    n_res = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?)", [str(RESULTS_JL)]).fetchone()[0])
    n_scalar = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?) WHERE result='scalar'",
                               [str(RESULTS_JL)]).fetchone()[0])
    fs = sorted(glob.glob(QUOTE_GLOB))
    q = f"""
    WITH x AS (
      SELECT ticker, series, sport, game_key, CAST(game_id AS VARCHAR) game_id, player, team,
             CAST(line AS DOUBLE) line, LOWER(side) side,
             CAST(bid AS DOUBLE) bid, CAST(ask AS DOUBLE) ask,
             CAST(yes_bid AS DOUBLE) yb, CAST(yes_ask AS DOUBLE) ya,
             CAST(no_bid AS DOUBLE) nb, CAST(no_ask AS DOUBLE) na,
             CAST(model_p AS DOUBLE) model_p,
             snapshot_ts_utc, game_start_utc,
             strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') et_date,
             row_number() OVER (PARTITION BY ticker, LOWER(side) ORDER BY snapshot_ts_utc DESC) rn
      FROM read_parquet({fs}, union_by_name=true)
      WHERE ticker IN (SELECT ticker FROM res)
        AND LOWER(side) IN ('yes','no') AND ask_valid AND pregame
        AND ask IS NOT NULL AND bid IS NOT NULL AND ask > 0 AND ask < 1 AND bid > 0
        AND game_start_utc IS NOT NULL
    )
    SELECT x.*, r.result, (r.result = x.side)::INTEGER AS hit
    FROM x JOIN res r USING (ticker)
    WHERE x.rn = 1 AND (x.ask - x.bid) BETWEEN 0 AND {SPREAD_MAX}
      AND (x.ya - x.yb) BETWEEN 0 AND {SPREAD_MAX}
    """
    df = con.execute(q).fetchdf()
    raw_dates = int(con.execute(f"""SELECT COUNT(DISTINCT strftime(timezone('America/New_York',
        CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) FROM read_parquet({fs}, union_by_name=true)
        WHERE pregame AND game_start_utc IS NOT NULL""").fetchone()[0])
    raw_tickers = int(con.execute(f"""SELECT COUNT(DISTINCT ticker) FROM read_parquet({fs}, union_by_name=true)
        WHERE pregame AND game_start_utc IS NOT NULL""").fetchone()[0])
    con.close()
    df = df[~df["et_date"].isin(list(NOV_EXCL))].copy()
    df = df[df["hit"].isin([0, 1]) & df["ask"].between(1e-4, 1 - 1e-4)
            & df["bid"].between(1e-4, 1 - 1e-4)].copy()
    df["date"] = df["et_date"].astype(str)
    df["gid"] = df["game_key"].astype(str)
    df["side"] = df["side"].str.upper()
    df["own_mid"] = np.where(df["side"] == "YES", 0.5 * (df["yb"] + df["ya"]),
                             0.5 * (df["nb"] + df["na"])).clip(1e-4, 1 - 1e-4)
    df["spread"] = df["ask"] - df["bid"]
    both = df.copy()
    yes = both[both["side"] == "YES"].copy()
    cov = {
        "quote_time_log_pregame_et_dates": raw_dates,
        "quote_time_log_pregame_tickers": raw_tickers,
        "results_rows": n_res, "results_scalar_rows": n_scalar,
        "all_sides_rows": int(len(both)), "all_sides_dates": int(both["date"].nunique()),
        "yes_legs": int(len(yes)), "yes_dates": int(yes["date"].nunique()),
        "date_min": str(yes["date"].min()), "date_max": str(yes["date"].max()),
        "by_sport_yes": {str(k): int(v) for k, v in yes["sport"].value_counts().items()},
        "by_sport_dates_yes": {str(k): int(v) for k, v in yes.groupby("sport")["date"].nunique().items()},
        "coverage_gate_15dates_23klegs": bool(yes["date"].nunique() >= MIN_F3_DATES
                                             and len(yes) >= MIN_LEGS_GATE
                                             and raw_dates >= MIN_F3_DATES),
        "price_source": "real Kalshi asks (quote_time_log) joined to results.jsonl; spread<=0.05; scalar/DNP excluded",
        "et_slate_date_method": "America/New_York conversion of game_start_utc; no UTC [:10] slicing",
    }
    log(f"F3 valid sides={len(both):,} YES legs={len(yes):,} dates={yes['date'].nunique()} "
        f"gate={cov['coverage_gate_15dates_23klegs']}")
    return both.reset_index(drop=True), cov


def build_f3_props_panel(f3_both, logs):
    log("F3: build NBA/NHL player-prop panel (real Kalshi asks) + trailing L20 features")
    both = f3_both.copy()
    is_nba = (both["sport"] == "NBA") & both["series"].isin(NBA_F3_SERIES.keys())
    is_nhl = (both["sport"] == "NHL") & both["series"].isin(NHL_F3_SERIES.keys())
    q = both[is_nba | is_nhl].copy()
    n_raw = len(q)
    q["pid_key"] = pd.Series([None] * len(q), index=q.index, dtype="object")
    q["stat"] = pd.Series([None] * len(q), index=q.index, dtype="object")
    # NBA mapping via box 2026-27 nk->pid
    box = pd.read_pickle(NBA_BOX)
    b26 = box[box["season_label"] == "2026-27"].copy()
    pmap = b26[["nk", "pid"]].drop_duplicates("nk")
    m_nba = q["sport"] == "NBA"
    q.loc[m_nba, "nk"] = q.loc[m_nba, "player"].map(norm_name)
    tmp = q.loc[m_nba, ["nk"]].merge(pmap, on="nk", how="left")
    q.loc[m_nba, "pid_key"] = tmp["pid"].astype(str).to_numpy()
    q.loc[m_nba, "stat"] = q.loc[m_nba, "series"].map(NBA_F3_SERIES).to_numpy()
    # NHL mapping via 2026-27 dataset initial+last name -> pid (unambiguous keys only)
    ds = pd.read_parquet(NHL_DS, columns=["gid", "pid", "name", "season"])
    n26 = ds[ds["season"] == "2026-27"].copy()
    n26["k"] = n26["name"].map(nhl_key)
    n26 = n26[n26["k"] != ""]
    kc = n26.groupby("k")["pid"].nunique()
    good_keys = set(kc[kc == 1].index)
    pmap_nhl = n26[n26["k"].isin(good_keys)].drop_duplicates("k")[["k", "pid"]]
    m_nhl = q["sport"] == "NHL"
    q.loc[m_nhl, "nhl_k"] = q.loc[m_nhl, "player"].map(nhl_key)
    tmp2 = q.loc[m_nhl, ["nhl_k"]].merge(pmap_nhl, left_on="nhl_k", right_on="k", how="left")
    q.loc[m_nhl, "pid_key"] = ("NHL|" + tmp2["pid"].astype(str)).to_numpy()
    q.loc[m_nhl, "stat"] = q.loc[m_nhl, "series"].map(NHL_F3_SERIES).to_numpy()
    q["pid_key"] = q["pid_key"].astype(str)
    # mark unmapped pid as NaN
    q.loc[q["pid_key"].isin(["nan", "NHL|nan"]), "pid_key"] = np.nan
    q["stat"] = q["stat"].astype(str)
    # attach L20 features per sport
    parts = []
    for sp in ["NBA", "NHL"]:
        sub = q[q["sport"] == sp].copy()
        if len(sub) == 0:
            continue
        sub = sub.rename(columns={"model_p": "model_p_live"})
        sub = attach_tail_features(sub, build_log_index(logs[sp]))
        parts.append(sub)
    q = pd.concat(parts, ignore_index=True)
    q = add_engine_derived(q)
    q["p_baseline"] = np.clip(q["own_mid"].astype(float), 1e-5, 1 - 1e-5)
    q["p_mid"] = q["p_baseline"]
    q["ask"] = pd.to_numeric(q["ask"], errors="coerce")
    q["y"] = pd.to_numeric(q["hit"], errors="coerce")
    q["line"] = pd.to_numeric(q["line"], errors="coerce")
    q["fee"] = fee_ceil(q["ask"].to_numpy(float))
    q["cost"] = q["ask"].to_numpy(float) + q["fee"].to_numpy(float)
    q["profit"] = q["y"].to_numpy(float) - q["cost"].to_numpy(float)
    q["fold"] = "F3"
    q["mkt_key"] = q["ticker"].astype(str)
    q["season"] = "2026-27"
    q["entity"] = q["player"].astype(str)
    q["market"] = q["series"].astype(str)
    q["price_source_used"] = "kalshi_ask_real"
    q["source_fold"] = "F3_real_kalshi"
    # dedupe? each ticker+side unique by latest snapshot
    audit = {
        "raw_prop_side_rows": int(n_raw),
        "featured_rows": int(len(q)),
        "by_sport": {str(k): int(v) for k, v in q["sport"].value_counts().items()},
        "by_sport_dates": {str(k): int(v) for k, v in q.groupby("sport")["date"].nunique().items()},
        "dates": int(q["date"].nunique()),
        "date_min": str(q["date"].min()), "date_max": str(q["date"].max()),
        "feature_coverage": {str(k): float(v) for k, v in
                             q.groupby("sport")["l20_n"].apply(lambda s: s.notna().mean()).items()},
        "pid_match_rate": {str(k): float(v) for k, v in
                           q.groupby("sport")["pid_key"].apply(lambda s: (s.notna() & (s != "nan")).mean()).items()},
        "live_model_p_coverage": float(pd.to_numeric(q.get("model_p_live"), errors="coerce").notna().mean()),
        "veto_rate_no": float(q.loc[q["side"] == "NO", "veto"].mean()),
        "trap_live_rate_no7085": float(q.loc[
            (q["side"] == "NO") & q["ask"].between(0.70, 0.85), "trap_live_flag"].mean())
        if ((q["side"] == "NO") & q["ask"].between(0.70, 0.85)).any() else None,
        "trap_dist_rate_no7085": float(q.loc[
            (q["side"] == "NO") & q["ask"].between(0.70, 0.85), "trap_dist_flag"].mean())
        if ((q["side"] == "NO") & q["ask"].between(0.70, 0.85)).any() else None,
    }
    log(f"F3 props panel rows={len(q):,} by_sport={audit['by_sport']} dates={audit['dates']} "
        f"feature_cov={audit['feature_coverage']} pit_match={audit['pid_match_rate']}")
    return q.reset_index(drop=True), audit


# ===========================================================================
# 4. Walk-forward engine model fit + module evaluation
# ===========================================================================
def fit_predict_sport(train, test, feats, baseline_col="p_baseline", l2=25.0):
    p_pred = np.full(len(test), np.nan, dtype=float)
    for sp in ["NBA", "NFL", "NHL"]:
        mtr = (train["sport"] == sp).to_numpy()
        mte = (test["sport"] == sp).to_numpy()
        if mtr.sum() < 80 or mte.sum() == 0:
            continue
        ok_tr = mtr & np.isfinite(train[baseline_col].to_numpy(float)) & \
            np.isfinite(train["y"].to_numpy(float)) & \
            np.all(np.isfinite(train[feats].to_numpy(float)), axis=1) if False else None
        Xtr = train.loc[mtr, feats].to_numpy(float)
        ytr = train.loc[mtr, "y"].to_numpy(float)
        otr = logit_p(train.loc[mtr, baseline_col].to_numpy(float))
        Xte = test.loc[mte, feats].to_numpy(float)
        ote = logit_p(test.loc[mte, baseline_col].to_numpy(float))
        keep = np.isfinite(ytr) & np.isfinite(otr) & np.isfinite(Xtr).all(axis=1)
        if keep.sum() < 80:
            continue
        mdl = fit_offset(Xtr[keep], ytr[keep], otr[keep], l2=l2)
        p_pred[mte] = np.clip(predict_offset(mdl, Xte, ote), 0.005, 0.995)
    return p_pred


def apply_blowup_veto(hist, f3):
    """Causal top-quartile blow-up fragility veto for NO legs.

    Fragility score = mean of within-sport standardized L20 components:
      (1) 95th-pct ceiling margin (q95 - threshold)/max(sd,0.5),
      (2) near-2-unit density (share of L20 games within 2 units of threshold),
      (3) threshold-hit rate (share of L20 games at/above threshold).
    Standardization and 75th-percentile veto cutoff are fitted ONLY on 2023-24
    historical NO legs (first training season) and frozen for F1/F2/F3.
    """
    log("fit causal blow-up veto rule on 2023-24 historical NO legs (top-quartile fragility)")
    train = hist[(hist["season"] == "2023-24") & (hist["side"] == "NO")].copy()
    params = {}
    for sp in ["NBA", "NFL", "NHL"]:
        d = train[train["sport"] == sp]
        comps = np.vstack([
            pd.to_numeric(d["o_tail_norm"], errors="coerce").to_numpy(float),
            pd.to_numeric(d["near2_rate"], errors="coerce").to_numpy(float),
            pd.to_numeric(d["over_rate"], errors="coerce").to_numpy(float),
        ])
        mu = np.nanmean(comps, axis=1)
        sd = np.nanstd(comps, axis=1)
        sd = np.where((sd > 0) & np.isfinite(sd), sd, 1.0)
        mu = np.where(np.isfinite(mu), mu, 0.0)
        z = np.where(np.isfinite(comps), (comps - mu[:, None]) / sd[:, None], 0.0)
        score = z.mean(axis=0)
        thr = float(np.nanquantile(score, 0.75)) if np.isfinite(score).any() else np.inf
        params[sp] = {"mu": mu.tolist(), "sd": sd.tolist(), "thr_q75": thr}
    def score_frame(df):
        comps = np.vstack([
            pd.to_numeric(df["o_tail_norm"], errors="coerce").to_numpy(float),
            pd.to_numeric(df["near2_rate"], errors="coerce").to_numpy(float),
            pd.to_numeric(df["over_rate"], errors="coerce").to_numpy(float),
        ])
        sc = np.full(len(df), np.nan, dtype=float)
        for sp, p in params.items():
            m = (df["sport"] == sp).to_numpy()
            if not m.any():
                continue
            mu = np.asarray(p["mu"], float)[:, None]
            sd = np.asarray(p["sd"], float)[:, None]
            z = np.where(np.isfinite(comps[:, m]), (comps[:, m] - mu) / sd, np.nan)
            sc[m] = z.mean(axis=0)
        return sc
    for df in (hist, f3):
        sc = score_frame(df)
        needed = np.isfinite(pd.to_numeric(df["l20_n"], errors="coerce").to_numpy(float)) & np.isfinite(sc)
        thrs = df["sport"].map({k: v["thr_q75"] for k, v in params.items()}).to_numpy(float)
        veto = (df["side"].astype(str).str.upper().to_numpy() == "NO") & needed & (sc >= thrs)
        df["fragility_score"] = sc
        df["veto"] = veto.astype(int)
    for label, df in (("hist", hist), ("F3", f3)):
        no = df[df["side"] == "NO"]
        log(f"  veto rate {label}: NO={no['veto'].mean():.3f} all={df['veto'].mean():.3f} "
            f"by_sport={df.groupby('sport')['veto'].mean().round(3).to_dict()}")
    return hist, f3, params


def assign_engine_predictions(hist, f3):
    log("fit causal L1-offset engine (F1 2023-24->2024-25; F2 2023-24..24-25->2025-26; F3 zero-refit)")
    hist = hist.copy()
    hist["p_engine"] = np.nan
    for fold in FOLDS:
        fn = fold["name"]
        tr = hist[hist["season"].isin(fold["train"])].copy()
        te_mask = (hist["season"] == fold["test"]).to_numpy()
        te = hist[te_mask].copy()
        p = fit_predict_sport(tr, te, BASE_FEATS)
        hist.loc[te_mask, "p_engine"] = p
    # F3 zero-refit: train on ALL historical seasons 2023-24..2025-26
    f3 = f3.copy()
    feats = BASE_FEATS
    for sp in ["NBA", "NHL"]:
        tr = hist[hist["sport"] == sp].copy()
        te_mask = (f3["sport"] == sp).to_numpy()
        if tr.shape[0] < 80 or te_mask.sum() == 0:
            continue
        # use rows with finite required features in train
        Xtr = tr[feats].to_numpy(float)
        ytr = tr["y"].to_numpy(float)
        otr = logit_p(tr["p_baseline"].to_numpy(float))
        keep = np.isfinite(ytr) & np.isfinite(otr) & np.isfinite(Xtr).all(axis=1)
        if keep.sum() < 80:
            continue
        mdl = fit_offset(Xtr[keep], ytr[keep], otr[keep], l2=25.0)
        Xte = f3.loc[te_mask, feats].to_numpy(float)
        ote = logit_p(f3.loc[te_mask, "p_baseline"].to_numpy(float))
        f3.loc[te_mask, "p_engine"] = np.clip(predict_offset(mdl, Xte, ote), 0.005, 0.995)
    log(f"engine predictions hist finite={hist['p_engine'].notna().mean():.3f} "
        f"F3 finite={f3['p_engine'].notna().mean():.3f}")
    return hist, f3


def score_cell(df, preds, sport, fold, variant, scope, family, baseline_col="p_baseline",
               label_prefix="sc", n_min=MIN_CELL_N):
    preds = np.asarray(preds, float)
    m = np.isfinite(preds)
    if m.sum() < n_min:
        return None
    sub = df.loc[m].copy()
    p = np.clip(preds[m], 0.005, 0.995)
    y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
    pb = np.clip(pd.to_numeric(sub[baseline_col], errors="coerce").to_numpy(float), 0.005, 0.995)
    db = (pb - y) ** 2 - (p - y) ** 2
    dl = logloss_vec(pb, y) - logloss_vec(p, y)
    gid = sub["gid"].astype(str).to_numpy()
    dt = sub["date"].astype(str).to_numpy()
    uid = f"{fold}|{sport}|{variant}|{scope}"
    ci_bg, p_bg = cluster_boot(db, gid, label=f"{label_prefix}_{uid}_bg")
    ci_bd, p_bd = cluster_boot(db, dt, label=f"{label_prefix}_{uid}_bd")
    ci_lg, p_lg = cluster_boot(dl, gid, label=f"{label_prefix}_{uid}_lg")
    ci_ld, p_ld = cluster_boot(dl, dt, label=f"{label_prefix}_{uid}_ld")
    ps = [x for x in (p_bg, p_bd) if x is not None]
    pl = [x for x in (p_lg, p_ld) if x is not None]
    return {
        "cell": uid, "family": family, "fold": fold, "sport": sport, "variant": variant,
        "scope": scope, "n": int(m.sum()), "dates": int(sub["date"].nunique()),
        "games": int(sub["gid"].nunique()),
        "brier_model": float(np.mean((p - y) ** 2)),
        "brier_market": float(np.mean((pb - y) ** 2)),
        "dBrier_improve": float(np.mean(db)),
        "ci_brier_gid": ci_bg, "ci_brier_date": ci_bd,
        "p_brier_gid": p_bg, "p_brier_date": p_bd,
        "p_brier": float(max(ps)) if ps else None,
        "logloss_model": float(logloss_vec(p, y).mean()),
        "logloss_market": float(logloss_vec(pb, y).mean()),
        "dLogLoss_improve": float(np.mean(dl)),
        "ci_ll_gid": ci_lg, "ci_ll_date": ci_ld,
        "p_ll_gid": p_lg, "p_ll_date": p_ld,
        "p_ll": float(max(pl)) if pl else None,
        "test_ids": {"brier": uid + "|brier", "ll": uid + "|ll"},
    }


def module_filter_mask(df, fold_name):
    """Module hard filters: M1 blow-up veto; M2 trap flag; combined."""
    veto = df["veto"].astype(int).to_numpy() == 1
    if fold_name == "F3":
        trap = df["trap_live_flag"].astype(int).to_numpy() == 1
    else:
        trap = df["trap_dist_flag"].astype(int).to_numpy() == 1
    return {
        "ALL": np.ones(len(df), bool),
        "VETO": ~veto,
        "TRAP": ~trap,
        "VETO_TRAP": (~veto) & (~trap),
    }


def run_engine_eval(hist, f3):
    log("evaluate engine calibration arms + ROI arms across F1/F2/F3")
    calib_cells, roi_cells = [], []
    # ---------------- calibration cells (all legs, both sides)
    for fold_name, df, pcol in [("F1", hist[hist["fold"] == "F1"], "p_engine"),
                                ("F2", hist[hist["fold"] == "F2"], "p_engine"),
                                ("F3", f3, "p_engine")]:
        if len(df) == 0:
            continue
        sub = df[np.isfinite(df[pcol].to_numpy(float))].copy()
        arms = module_filter_mask(sub, fold_name)
        for scope, msk in arms.items():
            d = sub[msk].reset_index(drop=True)
            if len(d) < MIN_CELL_N:
                continue
            for sp in ["ALL", "NBA", "NFL", "NHL"]:
                ds = d if sp == "ALL" else d[d["sport"] == sp].reset_index(drop=True)
                if len(ds) < MIN_CELL_N:
                    continue
                c = score_cell(ds, ds[pcol].to_numpy(float), sp, fold_name,
                               "ENGINE_L1OFFSET", scope, "engine_score", baseline_col="p_baseline",
                               label_prefix=f"cal_{fold_name}")
                if c is not None:
                    calib_cells.append(c)
        # creative single-feature residual comparison not here (separate pass)
    # ---------------- ROI arms (one chosen side per ticker, daily selection strategies)
    selected_frames = {}
    for fold_name, df in [("F1", hist[hist["fold"] == "F1"]),
                          ("F2", hist[hist["fold"] == "F2"]),
                          ("F3", f3)]:
        if len(df) == 0:
            continue
        d = df[np.isfinite(df["p_engine"].to_numpy(float)) & np.isfinite(df["p_baseline"].to_numpy(float))].copy()
        # one side per market key chosen by engine probability
        pool_eng = (d.sort_values(["date", "mkt_key", "p_engine", "ask"], ascending=[True, True, False, True])
                    .drop_duplicates(["date", "mkt_key"], keep="first").reset_index(drop=True))
        pool_mkt = (d.sort_values(["date", "mkt_key", "p_baseline", "ask"], ascending=[True, True, False, True])
                    .drop_duplicates(["date", "mkt_key"], keep="first").reset_index(drop=True))
        # module flags for chosen pool
        arm_sets = {}
        veto = pool_eng["veto"].astype(int).to_numpy() == 1
        trap = (pool_eng["trap_live_flag"].astype(int).to_numpy() == 1
                if fold_name == "F3" else pool_eng["trap_dist_flag"].astype(int).to_numpy() == 1)
        arm_sets["ENG_ALL"] = pool_eng
        arm_sets["ENG_VETO"] = pool_eng[~veto].reset_index(drop=True)
        arm_sets["ENG_TRAP"] = pool_eng[~trap].reset_index(drop=True)
        arm_sets["ENG_VT"] = pool_eng[(~veto) & (~trap)].reset_index(drop=True)
        vt = arm_sets["ENG_VT"]
        arm_sets["ENG_VT_VALUE"] = vt[(vt["p_engine"] - vt["cost"]) > 0].reset_index(drop=True)
        mkt_all = pool_mkt
        arm_sets["MKT_ALL"] = mkt_all
        arm_sets["MKT_VALUE"] = mkt_all[(mkt_all["p_baseline"] - mkt_all["cost"]) > 0].reset_index(drop=True)
        # selected top-40 engine VT pruned legs (from parlay selection) added later
        selected_frames[fold_name] = (pool_eng, pool_mkt, arm_sets)
        for arm, ad in arm_sets.items():
            if len(ad) < MIN_CELL_N:
                roi_cells.append({
                    "cell": f"ROI|{fold_name}|ALL|{arm}", "family": "roi",
                    "fold": fold_name, "sport": "ALL", "arm": arm, "n": int(len(ad)),
                    "insufficient": True, "roi": None, "ci_gid": [None, None],
                    "ci_date": [None, None], "p_cons": None, "ci_pos": False,
                })
                continue
            for sp in ["ALL", "NBA", "NFL", "NHL"]:
                ads = ad if sp == "ALL" else ad[ad["sport"] == sp].reset_index(drop=True)
                if len(ads) < MIN_CELL_N:
                    continue
                ro = cluster_boot_roi(ads["profit"].to_numpy(float), ads["cost"].to_numpy(float),
                                      ads["gid"].astype(str).to_numpy(),
                                      ads["date"].astype(str).to_numpy(),
                                      label=f"roi_{fold_name}_{sp}_{arm}")
                ro.update({
                    "cell": f"ROI|{fold_name}|{sp}|{arm}", "family": "roi",
                    "fold": fold_name, "sport": sp, "arm": arm,
                    "mean_ask": float(ads["ask"].mean()),
                    "mean_hit": float(ads["y"].mean()),
                    "mean_p_engine": float(ads["p_engine"].mean()) if "p_engine" in ads else None,
                    "price_source": ("real Kalshi ask + exact ceil taker fee" if fold_name == "F3"
                                     else "real-vig ask proxy + exact ceil taker fee"),
                })
                roi_cells.append(ro)
        # paired ROI diff: engine VT vs market ALL by date
        if len(vt) >= MIN_CELL_N and len(mkt_all) >= MIN_CELL_N:
            g1 = vt.groupby("date").agg(p=("profit", "sum"), c=("cost", "sum")).reset_index()
            g0 = mkt_all.groupby("date").agg(p0=("profit", "sum"), c0=("cost", "sum")).reset_index()
            mm = g1.merge(g0, on="date")
            if len(mm) >= 5:
                d_roi = (mm["p"] / mm["c"].replace(0, np.nan)) - (mm["p0"] / mm["c0"].replace(0, np.nan))
                ci, pv = cluster_boot(d_roi.fillna(0).to_numpy(float), mm["date"].astype(str).to_numpy(),
                                      label=f"roidiff_{fold_name}_vt_vs_mkt")
                roi_cells.append({
                    "cell": f"ROI_DIFF|{fold_name}|ALL|ENG_VT_minus_MKT_ALL", "family": "roi_diff",
                    "fold": fold_name, "sport": "ALL", "arm": "ENG_VT_minus_MKT_ALL",
                    "n": int(len(mm)), "roi_diff": float(d_roi.mean()),
                    "ci_gid": [None, None], "ci_date": ci, "p_date": pv,
                    "p_gid": None, "p_cons": pv, "ci_pos": bool(ci[0] is not None and ci[0] > 0),
                    "insufficient": False,
                })
    log(f"engine cells: calib={len(calib_cells)} roi={len(roi_cells)}")
    return calib_cells, roi_cells, selected_frames


def build_policy_parlays(df, fold_name, N):
    """Daily 20-40 leg parlay policies for one fold and N.
    Returns dict policy -> DataFrame(date, survival, mean_hit, mean_cost, mean_profit, n)."""
    d = df[np.isfinite(df["p_engine"].to_numpy(float)) & np.isfinite(df["p_baseline"].to_numpy(float))].copy()
    if len(d) == 0:
        return {}
    d = d.reset_index(drop=True)
    pool_eng = (d.sort_values(["date", "mkt_key", "p_engine", "ask"], ascending=[True, True, False, True])
                .drop_duplicates(["date", "mkt_key"], keep="first").reset_index(drop=True))
    pool_mkt = (d.sort_values(["date", "mkt_key", "p_baseline", "ask"], ascending=[True, True, False, True])
                .drop_duplicates(["date", "mkt_key"], keep="first").reset_index(drop=True))
    veto = pool_eng["veto"].astype(int).to_numpy() == 1
    trap = (pool_eng["trap_live_flag"].astype(int).to_numpy() == 1
            if fold_name == "F3" else pool_eng["trap_dist_flag"].astype(int).to_numpy() == 1)
    pool_vt = pool_eng[(~veto) & (~trap)].reset_index(drop=True)
    out = {}
    def select_top(pool, rank_col, N):
        frames = []
        for dt, g in pool.groupby("date", sort=True):
            if len(g) < N:
                continue
            sel = g.sort_values([rank_col, "ask"], ascending=[False, True]).head(N)
            frames.append(sel)
        if not frames:
            return pd.DataFrame(), pd.DataFrame()
        sel_all = pd.concat(frames, ignore_index=True)
        agg = sel_all.groupby("date").agg(
            survival=("y", lambda s: float((s.astype(float) == 1).all())),
            mean_hit=("y", "mean"), mean_cost=("cost", "mean"),
            mean_profit=("profit", "mean"), n=("y", "size"),
            prod_p=("p_engine" if rank_col == "p_engine" else "p_baseline",
                    lambda s: float(np.prod(s.to_numpy(float)))),
        ).reset_index()
        return sel_all, agg
    sel_mkt, agg_mkt = select_top(pool_mkt, "p_baseline", N)
    sel_eng, agg_eng = select_top(pool_eng, "p_engine", N)
    sel_vt, agg_vt = select_top(pool_vt, "p_engine", N)
    # prune: top N by p_engine from VT, remove 3 highest fragility, fill next 3
    prune_frames = []
    for dt, g in pool_vt.groupby("date", sort=True):
        if len(g) < N:
            continue
        g = g.sort_values(["p_engine", "ask"], ascending=[False, True]).reset_index(drop=True)
        top = g.head(N).copy()
        if len(g) > N:
            frag = pd.to_numeric(top["fragility"], errors="coerce").fillna(-1.0)
            drop_idx = frag.sort_values(ascending=False).head(min(3, N)).index
            keep = top.drop(index=drop_idx)
            repl = g.iloc[N:N + len(drop_idx)].copy()
            sel = pd.concat([keep, repl], ignore_index=True)
            if len(sel) < N:
                # fill from remaining if not enough
                used = set(sel["mkt_key"])
                rest = g[~g["mkt_key"].isin(used)].head(N - len(sel))
                sel = pd.concat([sel, rest], ignore_index=True)
        else:
            sel = top
        if len(sel) >= N:
            prune_frames.append(sel.head(N))
    if prune_frames:
        sel_prune = pd.concat(prune_frames, ignore_index=True)
        agg_prune = sel_prune.groupby("date").agg(
            survival=("y", lambda s: float((s.astype(float) == 1).all())),
            mean_hit=("y", "mean"), mean_cost=("cost", "mean"),
            mean_profit=("profit", "mean"), n=("y", "size"),
            prod_p=("p_engine", lambda s: float(np.prod(s.to_numpy(float)))),
        ).reset_index()
    else:
        sel_prune, agg_prune = pd.DataFrame(), pd.DataFrame()
    out["sel"] = {"MKT_UNPRUNED": sel_mkt, "ENG_UNPRUNED": sel_eng,
                  "ENG_VT": sel_vt, "ENG_VT_PRUNE": sel_prune}
    out["agg"] = {"MKT_UNPRUNED": agg_mkt, "ENG_UNPRUNED": agg_eng,
                  "ENG_VT": agg_vt, "ENG_VT_PRUNE": agg_prune}
    return out


def run_parlay_eval(hist, f3):
    log("run daily 20-40 leg parlay survival simulations (MKT vs ENG vs VETO_TRAP vs PRUNE)")
    parlay_cells = []
    parlay_preds = []
    for fold_name, df in [("F1", hist[hist["fold"] == "F1"]),
                          ("F2", hist[hist["fold"] == "F2"]),
                          ("F3", f3)]:
        if len(df) == 0:
            continue
        for N in N_GRID:
            res = build_policy_parlays(df, fold_name, N)
            if not res:
                continue
            agg = res["agg"]
            # per-date summary and paired diffs
            base_dates = set(agg["MKT_UNPRUNED"]["date"]) if len(agg["MKT_UNPRUNED"]) else set()
            eng_dates = set(agg["ENG_UNPRUNED"]["date"]) if len(agg["ENG_UNPRUNED"]) else set()
            vt_dates = set(agg["ENG_VT"]["date"]) if len(agg["ENG_VT"]) else set()
            pr_dates = set(agg["ENG_VT_PRUNE"]["date"]) if len(agg["ENG_VT_PRUNE"]) else set()
            def diff_paired(a, b, col):
                if len(a) == 0 or len(b) == 0:
                    return None
                mm = a.merge(b, on="date", suffixes=("_a", "_b"))
                if len(mm) == 0:
                    return None
                d = mm[f"{col}_a"].to_numpy(float) - mm[f"{col}_b"].to_numpy(float)
                ci, pv = cluster_boot(d, mm["date"].astype(str).to_numpy(),
                                      label=f"par_{fold_name}_{N}_{col}")
                return {"n_dates": int(len(mm)), "mean_diff": float(np.mean(d)),
                        "ci_date": ci, "p_date": pv}
            cells = {}
            for pol in ["MKT_UNPRUNED", "ENG_UNPRUNED", "ENG_VT", "ENG_VT_PRUNE"]:
                a = agg.get(pol, pd.DataFrame())
                if len(a) == 0:
                    continue
                sel = res["sel"][pol]
                ro = cluster_boot_roi(sel["profit"].to_numpy(float), sel["cost"].to_numpy(float),
                                      sel["gid"].astype(str).to_numpy(),
                                      sel["date"].astype(str).to_numpy(),
                                      label=f"par_roi_{fold_name}_{N}_{pol}") if len(sel) >= MIN_CELL_N else None
                cells[pol] = {
                    "n_dates": int(len(a)),
                    "mean_survival": float(a["survival"].mean()),
                    "mean_hit": float(sel["y"].mean()) if len(sel) else None,
                    "mean_cost": float(sel["cost"].mean()) if len(sel) else None,
                    "mean_prod_p": float(a["prod_p"].mean()),
                    "parlay_roi": ro.get("roi") if ro else None,
                    "parlay_roi_ci_gid": ro.get("ci_gid") if ro else None,
                    "parlay_roi_ci_date": ro.get("ci_date") if ro else None,
                    "parlay_roi_ci_pos": ro.get("ci_pos") if ro else None,
                    "leg_roi": ro.get("roi") if ro else None,
                }
            # comparisons
            comp = {}
            if "ENG_VT_PRUNE" in agg and "ENG_UNPRUNED" in agg:
                comp["PRUNE_minus_ENG"] = diff_paired(agg["ENG_VT_PRUNE"], agg["ENG_UNPRUNED"], "survival")
                comp["HIT_PRUNE_minus_ENG"] = diff_paired(agg["ENG_VT_PRUNE"], agg["ENG_UNPRUNED"], "mean_hit")
            if "ENG_VT_PRUNE" in agg and "MKT_UNPRUNED" in agg:
                comp["PRUNE_minus_MKT"] = diff_paired(agg["ENG_VT_PRUNE"], agg["MKT_UNPRUNED"], "survival")
                comp["HIT_PRUNE_minus_MKT"] = diff_paired(agg["ENG_VT_PRUNE"], agg["MKT_UNPRUNED"], "mean_hit")
            if "ENG_VT" in agg and "MKT_UNPRUNED" in agg:
                comp["VT_minus_MKT"] = diff_paired(agg["ENG_VT"], agg["MKT_UNPRUNED"], "survival")
                comp["HIT_VT_minus_MKT"] = diff_paired(agg["ENG_VT"], agg["MKT_UNPRUNED"], "mean_hit")
            if "ENG_UNPRUNED" in agg and "MKT_UNPRUNED" in agg:
                comp["ENG_minus_MKT"] = diff_paired(agg["ENG_UNPRUNED"], agg["MKT_UNPRUNED"], "survival")
                comp["HIT_ENG_minus_MKT"] = diff_paired(agg["ENG_UNPRUNED"], agg["MKT_UNPRUNED"], "mean_hit")
            parlay_cells.append({
                "fold": fold_name, "N": int(N), "policies": cells, "comparisons": comp,
                "test_id_surv_prune_eng": f"PAR|{fold_name}|{N}|PRUNE_minus_ENG|surv",
                "test_id_surv_prune_mkt": f"PAR|{fold_name}|{N}|PRUNE_minus_MKT|surv",
                "test_id_hit_prune_eng": f"PAR|{fold_name}|{N}|HIT_PRUNE_minus_ENG|hit",
                "test_id_hit_prune_mkt": f"PAR|{fold_name}|{N}|HIT_PRUNE_minus_MKT|hit",
                "test_id_surv_vt_mkt": f"PAR|{fold_name}|{N}|VT_minus_MKT|surv",
            })
            parlay_preds.append((fold_name, N, res["sel"].get("ENG_VT_PRUNE", pd.DataFrame())))
    log(f"parlay cells={len(parlay_cells)}")
    return parlay_cells, parlay_preds


def run_creative_eval(hist, f3):
    log("walk-forward creative candidate variables (3) with global multiplicity")
    creative_cells = []
    # model variants add one creative feature to BASE_FEATS
    for cv_name, cv_col in CREATIVE_FEATS.items():
        feats = BASE_FEATS + [cv_col]
        for fold_name, te_df in [("F1", hist[hist["fold"] == "F1"]),
                                 ("F2", hist[hist["fold"] == "F2"]),
                                 ("F3", f3)]:
            if len(te_df) == 0:
                continue
            # training data strictly prior to test fold
            if fold_name == "F1":
                tr_all = hist[hist["season"] == "2023-24"]
            elif fold_name == "F2":
                tr_all = hist[hist["season"].isin(["2023-24", "2024-25"])]
            else:
                tr_all = hist
            te = te_df.copy()
            p_pred = np.full(len(te), np.nan, dtype=float)
            for sp in ["NBA", "NFL", "NHL"]:
                trs = tr_all[tr_all["sport"] == sp]
                tes_mask = (te["sport"] == sp).to_numpy()
                if len(trs) < 80 or tes_mask.sum() == 0:
                    continue
                Xtr = trs[feats].to_numpy(float)
                ytr = trs["y"].to_numpy(float)
                otr = logit_p(trs["p_baseline"].to_numpy(float))
                keep = np.isfinite(ytr) & np.isfinite(otr) & np.isfinite(Xtr).all(axis=1)
                if keep.sum() < 80:
                    continue
                mdl = fit_offset(Xtr[keep], ytr[keep], otr[keep], l2=25.0)
                Xte = te.loc[tes_mask, feats].to_numpy(float)
                ote = logit_p(te.loc[tes_mask, "p_baseline"].to_numpy(float))
                p_pred[tes_mask] = np.clip(predict_offset(mdl, Xte, ote), 0.005, 0.995)
            te["p_cv"] = p_pred
            for sp in ["ALL", "NBA", "NFL", "NHL"]:
                d = te if sp == "ALL" else te[te["sport"] == sp].reset_index(drop=True)
                if len(d) < MIN_CELL_N:
                    continue
                c = score_cell(d, d["p_cv"].to_numpy(float), sp, fold_name, cv_name, "ALL",
                               "creative_score", baseline_col="p_baseline",
                               label_prefix=f"cv_{cv_name}")
                if c is not None:
                    c["feature"] = cv_col
                    creative_cells.append(c)
    log(f"creative cells={len(creative_cells)}")
    return creative_cells


# ===========================================================================
# 5. Audits: odds_api_historical cross-book check, maker sim, frozen verifier
# ===========================================================================
def odds_api_audit(f3):
    log("odds_api_historical read-only cross-book consensus audit on matched F3 NBA props")
    res = {"available": False}
    try:
        con = duckdb.connect()
        o = con.execute(f"""SELECT commence_time, bookmaker, market, outcome, player, point, price
            FROM read_parquet('{ODDS_API_EVENT_GLOB}', union_by_name=true)
            WHERE kind='close' AND market IN ('player_points','player_rebounds','player_assists','player_threes')""").fetchdf()
        con.close()
        if len(o) == 0:
            return res
        o["nk"] = o["player"].map(norm_name)
        o["et_date"] = pd.to_datetime(o["commence_time"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        # devig per (bookmaker, player, market, point) over two-way Over/Under
        o["decimal"] = np.where(o["price"] > 0, 1.0 + o["price"] / 100.0,
                                1.0 + 100.0 / np.abs(o["price"]))
        o["imp"] = 1.0 / o["decimal"]
        grp = o.groupby(["et_date", "nk", "market", "point"])
        rows = []
        for key, g in grp:
            if g["outcome"].nunique() < 2:
                continue
            piv = g.pivot_table(index="bookmaker", columns="outcome", values="imp", aggfunc="mean")
            if "Over" not in piv.columns or "Under" not in piv.columns:
                continue
            po = piv["Over"] / (piv["Over"] + piv["Under"])
            rows.append({"et_date": key[0], "nk": key[1], "market": key[2], "point": key[3],
                         "n_books": int(po.notna().sum()), "book_disp": float(po.std(ddof=0)) if po.notna().sum() > 1 else 0.0,
                         "book_cons_p_over": float(po.mean())})
        books = pd.DataFrame(rows)
        if len(books) == 0:
            return res
        smap = {"KXNBAPTS": "player_points", "KXNBAREB": "player_rebounds",
                "KXNBAAST": "player_assists", "KXNBA3PT": "player_threes"}
        f = f3[(f3["sport"] == "NBA") & f3["series"].isin(smap.keys())].copy()
        f["nk"] = f["player"].map(norm_name)
        f["market_b"] = f["series"].map(smap)
        mm = f.merge(books, left_on=["date", "nk", "market_b", "line"],
                     right_on=["et_date", "nk", "market", "point"], how="left")
        matched = mm[mm["book_cons_p_over"].notna()].copy()
        if len(matched) == 0:
            return res
        matched["book_p_side"] = np.where(matched["side"] == "YES", matched["book_cons_p_over"],
                                          1.0 - matched["book_cons_p_over"])
        db_mid = (matched["p_baseline"] - matched["y"]) ** 2 - (matched["book_p_side"] - matched["y"]) ** 2
        db_book = (matched["book_p_side"] - matched["y"]) ** 2 - (matched["p_baseline"] - matched["y"]) ** 2
        ci, pv = cluster_boot(db_book, matched["date"].astype(str).to_numpy(), label="odds_audit_book_vs_mid")
        res = {
            "available": True,
            "odds_api_rows": int(len(o)),
            "books_covered": sorted(o["bookmaker"].dropna().unique().tolist()),
            "matched_f3_rows": int(len(matched)),
            "matched_share": float(len(matched) / max(len(f), 1)),
            "matched_dates": sorted(matched["date"].unique().tolist()),
            "mean_book_dispersion": float(matched["book_disp"].mean()),
            "brier_kalshi_mid": float(np.mean((matched["p_baseline"] - matched["y"]) ** 2)),
            "brier_book_consensus": float(np.mean((matched["book_p_side"] - matched["y"]) ** 2)),
            "brier_skill_book_vs_kalshi_mid": float(np.mean(db_mid)),
            "ci_skill_gid": [None, None],
            "ci_skill_date": ci, "p_date": pv,
            "note": "odds_api_historical close player prop consensus matches only a small F3 subset (dates Dec16-25); audit only, not a promotion gate",
        }
        log(f"odds_api audit matched={len(matched)}/{len(f)} dates={len(res['matched_dates'])}")
    except Exception as exc:
        res["error"] = str(exc)[:300]
    return res


def run_maker_diag():
    res = {"available": False, "note": "shadow_sim.parquet missing", "cells": []}
    if not SHADOW_SIM.exists():
        return res
    try:
        import maker_fill_simulator as mfs
        sh = mfs.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as exc:
        res["error"] = str(exc)[:300]
        return res
    sh["model_p"] = pd.to_numeric(sh["model_p"], errors="coerce").clip(0.01, 0.99)
    sh = sh[sh["model_p"].notna()].copy()
    ac = (sh[sh["ask_crosses_bid_pretip"].astype(int) == 1]
          if "ask_crosses_bid_pretip" in sh.columns else sh.iloc[0:0])
    cells = []
    for ser in ["ALL", "KXNBAPTS", "KXNBAREB", "KXNHLPTS", "KXNCAAMBTOTAL", "KXNCAAMBSPREAD"]:
        for side in ["yes", "no"]:
            sub = sh if ser == "ALL" else sh[sh["series"] == ser]
            sub = sub[sub["side"].astype(str).str.lower() == side]
            if len(sub) < 10:
                continue
            for vname, lc, fc in [("bid", "L_bid", "fill_bid"), ("bid+1c", "L_1c", "fill_1c")]:
                try:
                    st = mfs.cell_stats(sub, lc, fc, B=min(B_BOOT, 2000), seed=SEED + 7000)
                except Exception:
                    continue
                if not st:
                    continue
                pt = st.get("point", {})
                cells.append({"cell": f"{ser}_{side}_{vname}", "n": pt.get("n"),
                              "n_fill": pt.get("n_fill"), "fill_rate": pt.get("fill_rate"),
                              "adverse_vs_all": pt.get("adverse_vs_all"),
                              "roi_fill_ceil": pt.get("roi_fill_ceil"),
                              "n_dates": pt.get("n_dates")})
    res.update({
        "available": True, "n_rows": int(len(sh)), "n_dates": int(sh["slate_date"].nunique()),
        "dates": sorted(sh["slate_date"].astype(str).unique().tolist()),
        "ask_crosses_bid_rows": int(len(ac)),
        "E_y_given_ask_crosses_bid_pretip": float(ac["hit"].mean()) if len(ac) else None,
        "maker_claim_allowed": bool(sh["slate_date"].nunique() >= MIN_F3_DATES),
        "cells": cells,
        "note": f"shadow_sim covers {sh['slate_date'].nunique()} ET dates (<15 required): diagnostic only, never a maker ROI/EDGE claim",
    })
    return res


def run_frozen_verification(pred_df, variant_id):
    log("frozen_evaluator + blind_recompute on primary F3 engine predictions")
    out = {"ran": False}
    names = ("f3_preds_tmp.csv", "f3_eval_tmp.json", "f3_claim_tmp.json")
    try:
        WORK.mkdir(parents=True, exist_ok=True)
        pred_path = WORK / names[0]
        eval_path = WORK / names[1]
        claim_path = WORK / names[2]
        pred_df.to_csv(pred_path, index=False)
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pred_path),
               "--study-id", STUDY, "--variant-id", variant_id, "--family", "fbq746_lock_first_engine",
               "--status", "discard", "--stake", "dollar", "--liquidity", "taker",
               "--fee-series", "standard", "--bootstrap", str(B_BOOT), "--no-log",
               "--out", str(eval_path)]
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        out["frozen_returncode"] = int(cp.returncode)
        out["frozen_stderr_tail"] = cp.stderr[-400:]
        if eval_path.exists():
            rawj = json.loads(eval_path.read_text())
            met = rawj.get("metrics", rawj)
            out["ran"] = True
            out["metrics"] = met
            claim = {k: met.get(k) for k in ("n", "brier", "log_loss", "roi_post_fee",
                                             "brier_model", "brier_market") if met.get(k) is not None}
            claim_path.write_text(json.dumps(claim))
            cp2 = subprocess.run(
                [sys.executable, str(BLIND_RECOMP), "--preds", str(pred_path), "--claimed",
                 str(claim_path), "--tol", "0.02", "--min-n", "40", "--stake", "dollar",
                 "--liquidity", "taker", "--fee-series", "standard", "--json"],
                capture_output=True, text=True, timeout=900)
            bj = {}
            try:
                if cp2.stdout.strip():
                    bj = json.loads(cp2.stdout)
            except Exception:
                try:
                    bj = json.loads(cp2.stdout.strip().splitlines()[-1])
                except Exception:
                    bj = {}
            out["blind"] = {"returncode": int(cp2.returncode), "result": bj.get("result"),
                            "reproduction_ok": bj.get("reproduction_ok"),
                            "promotion_edge": bj.get("promotion_edge"),
                            "stdout_tail": (cp2.stdout or "")[-600:],
                            "stderr_tail": (cp2.stderr or "")[-300:]}
    except Exception as exc:
        out["error"] = str(exc)[:300]
    finally:
        for nm in names:
            p = WORK / nm
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        try:
            if WORK.exists() and not any(WORK.iterdir()):
                WORK.rmdir()
        except Exception:
            pass
    out["tmp_files_deleted"] = not any((WORK / nm).exists() for nm in names)
    return out


# ===========================================================================
# 6. Multiplicity + verdict + markdown
# ===========================================================================
def apply_multiplicity(calib_cells, roi_cells, parlay_cells, creative_cells):
    tests, pvals, refs = [], [], []

    def add(uid, p, ref, kind):
        if p is None:
            return
        try:
            pv = float(p)
        except Exception:
            return
        if not np.isfinite(pv):
            return
        tests.append(uid); pvals.append(pv); refs.append((ref, kind))

    for c in calib_cells + creative_cells:
        add(c["test_ids"]["brier"], c.get("p_brier"), c, "brier")
        add(c["test_ids"]["ll"], c.get("p_ll"), c, "ll")
    for ro in roi_cells:
        if ro.get("insufficient") or ro.get("p_cons") is None:
            continue
        add(ro["cell"] + "|roi", ro.get("p_cons"), ro, "roi")
    for pc in parlay_cells:
        for cname, key in [("PRUNE_minus_ENG", "test_id_surv_prune_eng"),
                           ("PRUNE_minus_MKT", "test_id_surv_prune_mkt"),
                           ("HIT_PRUNE_minus_ENG", "test_id_hit_prune_eng"),
                           ("HIT_PRUNE_minus_MKT", "test_id_hit_prune_mkt"),
                           ("VT_minus_MKT", "test_id_surv_vt_mkt")]:
            comp = pc.get("comparisons", {}).get(cname)
            if comp and comp.get("p_date") is not None:
                add(pc[key], comp["p_date"], pc, cname)
    q = bh_q(pvals)
    h = holm_adj(pvals)
    for uid, qi, hi, (ref, kind) in zip(tests, q, h, refs):
        if isinstance(ref, dict) and "test_ids" in ref:
            for k, v in ref["test_ids"].items():
                if v == uid:
                    ref[f"q_{k}"] = float(qi)
                    ref[f"q_holm_{k}"] = float(hi)
        elif isinstance(ref, dict) and "fold" in ref and "N" in ref and "policies" in ref:
            ref.setdefault("q", {})[kind] = float(qi)
            ref.setdefault("q_holm", {})[kind] = float(hi)
        elif isinstance(ref, dict):
            ref["q_roi"] = float(qi)
            ref["q_hol_roi"] = float(hi)
    return {"n_tests": len(tests),
            "n_bh_le_005": int(np.sum(q <= 0.05)) if len(q) else 0,
            "n_holm_le_005": int(np.sum(h <= 0.05)) if len(h) else 0,
            "family_counts": {
                "calib": len(calib_cells), "roi": len(roi_cells),
                "parlay": len(parlay_cells), "creative": len(creative_cells)}}


def compute_verdict(calib_cells, roi_cells, parlay_cells, cov, f3_audit):
    def calib_pass(c):
        if not c:
            return False
        qb = c.get("q_brier"); qh = c.get("q_holm_brier")
        ql = c.get("q_ll"); qhl = c.get("q_holm_ll")
        return bool(c["dBrier_improve"] > 0
                    and c["ci_brier_gid"][0] is not None and c["ci_brier_gid"][0] > 0
                    and c["ci_brier_date"][0] is not None and c["ci_brier_date"][0] > 0
                    and c["dLogLoss_improve"] > 0
                    and c["ci_ll_gid"][0] is not None and c["ci_ll_gid"][0] > 0
                    and c["ci_ll_date"][0] is not None and c["ci_ll_date"][0] > 0
                    and qb is not None and qb <= 0.05 and qh is not None and qh <= 0.05
                    and ql is not None and ql <= 0.05 and qhl is not None and qhl <= 0.05)
    def roi_pass(ro):
        return bool((not ro.get("insufficient")) and ro.get("ci_pos")
                    and ro.get("q_roi") is not None and ro.get("q_roi") <= 0.05
                    and ro.get("q_hol_roi") is not None and ro.get("q_hol_roi") <= 0.05)
    cov_gate = bool(cov.get("coverage_gate_15dates_23klegs"))
    panel_gate = bool(f3_audit.get("dates", 0) >= MIN_F3_DATES
                      and f3_audit.get("featured_rows", 0) >= 2000)
    f3_gate = cov_gate and panel_gate
    # primary cells: pooled ALL sport, ALL scope on calibration; F1,F2,F3
    calib_map = {(c["fold"], c["sport"], c["scope"]): c for c in calib_cells
                 if c.get("family") == "engine_score"}
    calib_primary = {fn: calib_map.get((fn, "ALL", "ALL")) for fn in ("F1", "F2", "F3")}
    # also filtered arm calibration
    calib_vt = {fn: calib_map.get((fn, "ALL", "VETO_TRAP")) for fn in ("F1", "F2", "F3")}
    calib_pass_folds = [fn for fn in ("F1", "F2", "F3") if calib_pass(calib_primary.get(fn))]
    calib_vt_pass_folds = [fn for fn in ("F1", "F2", "F3") if calib_pass(calib_vt.get(fn))]
    # ROI primary arms
    roi_map = {}
    for ro in roi_cells:
        if ro.get("family") in ("roi", "roi_diff"):
            roi_map.setdefault(ro["cell"], ro)
    roi_primary_cells = [f"ROI|{fn}|ALL|ENG_VT" for fn in ("F1", "F2", "F3")]
    roi_pass_folds = [fn for fn, cell in zip(("F1", "F2", "F3"), roi_primary_cells)
                      if roi_pass(roi_map.get(cell, {}))]
    roi_vt_value_pass = [fn for fn in ("F1", "F2", "F3")
                         if roi_pass(roi_map.get(f"ROI|{fn}|ALL|ENG_VT_VALUE", {}))]
    roi_diff_pass = [fn for fn in ("F1", "F2", "F3")
                     if roi_pass(roi_map.get(f"ROI_DIFF|{fn}|ALL|ENG_VT_minus_MKT_ALL", {}))]
    # parlay promotion: average across N=20..40 per fold
    parlay_pass_by_fold = {"F1": False, "F2": False, "F3": False}
    parlay_detail = {}
    for fn in ("F1", "F2", "F3"):
        pcs = [p for p in parlay_cells if p["fold"] == fn]
        if not pcs:
            continue
        comps = []
        for p in pcs:
            qs = p.get("q", {})
            ok_eng = (p.get("comparisons", {}).get("PRUNE_minus_ENG") or {})
            ok_mkt = (p.get("comparisons", {}).get("PRUNE_minus_MKT") or {})
            hit_eng = (p.get("comparisons", {}).get("HIT_PRUNE_minus_ENG") or {})
            hit_mkt = (p.get("comparisons", {}).get("HIT_PRUNE_minus_MKT") or {})
            ok = bool(ok_eng and ok_eng.get("ci_date") and ok_eng["ci_date"][0] is not None
                      and ok_eng["ci_date"][0] > 0
                      and ok_mkt and ok_mkt.get("ci_date") and ok_mkt["ci_date"][0] is not None
                      and ok_mkt["ci_date"][0] > 0
                      and hit_eng and hit_eng.get("ci_date") and hit_eng["ci_date"][0] is not None
                      and hit_eng["ci_date"][0] > 0
                      and hit_mkt and hit_mkt.get("ci_date") and hit_mkt["ci_date"][0] is not None
                      and hit_mkt["ci_date"][0] > 0
                      and all(qs.get(k) is not None and qs.get(k) <= 0.05 for k in
                              ("PRUNE_minus_ENG", "PRUNE_minus_MKT",
                               "HIT_PRUNE_minus_ENG", "HIT_PRUNE_minus_MKT")))
            comps.append(ok)
        parlay_pass_by_fold[fn] = bool(comps and all(comps))
        parlay_detail[fn] = {"n_N": len(pcs), "all_N_pass": parlay_pass_by_fold[fn]}
    calib_all = all(fn in calib_pass_folds for fn in ("F1", "F2", "F3"))
    calib_vt_all = all(fn in calib_vt_pass_folds for fn in ("F1", "F2", "F3"))
    roi_all = all(fn in roi_pass_folds for fn in ("F1", "F2", "F3"))
    roi_value_all = all(fn in roi_vt_value_pass for fn in ("F1", "F2", "F3"))
    parlay_all = all(parlay_pass_by_fold.values())
    survival_and_hit_improve = parlay_all
    beats_both_baselines = bool(calib_vt_all and parlay_all)
    strict_bar = bool(f3_gate and calib_all and calib_vt_all and roi_all
                      and roi_value_all and parlay_all)
    if strict_bar:
        verdict = "EDGE"
    elif f3_gate and calib_vt_all and parlay_all and not roi_all:
        verdict = "DEPLOYABLE FIX"
    elif not f3_gate:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    return {
        "verdict": verdict, "edge": verdict == "EDGE",
        "deployable_fix": verdict == "DEPLOYABLE FIX",
        "coverage_gate": cov_gate, "f3_panel_dates_gate": panel_gate,
        "f3_gate": f3_gate,
        "calib_primary_pass_folds": calib_pass_folds,
        "calib_vt_pass_folds": calib_vt_pass_folds,
        "roi_pass_folds": roi_pass_folds,
        "roi_vt_value_pass_folds": roi_vt_value_pass,
        "roi_diff_pass_folds": roi_diff_pass,
        "parlay_pass_by_fold": parlay_pass_by_fold,
        "parlay_detail": parlay_detail,
        "calib_all": calib_all, "calib_vt_all": calib_vt_all,
        "roi_all": roi_all, "roi_value_all": roi_value_all,
        "parlay_all": parlay_all,
        "survival_and_hit_improve": survival_and_hit_improve,
        "beats_both_baselines": beats_both_baselines,
        "fail_closed": verdict != "EDGE",
        "fail_reasons": [k for k, ok in [
            ("F3 coverage gate failed", not f3_gate),
            ("engine calibration vs baseline failed in >=1 fold", not calib_all),
            ("veto+trap arm calibration vs baseline failed in >=1 fold", not calib_vt_all),
            ("post-fee ROI ENG_VT CI>0 failed", not roi_all),
            ("post-fee ROI ENG_VT_VALUE CI>0 failed", not roi_value_all),
            ("20-40 leg parlay survival+hit pruner gate failed", not parlay_all),
        ] if ok],
    }


def fnum(x, nd=4):
    try:
        if x is None or not np.isfinite(float(x)):
            return "NA"
        return f"{float(x):.{nd}f}"
    except Exception:
        return "NA"


def fmt_ci(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{float(ci[0]):.{nd}f},{float(ci[1]):.{nd}f}]"


def render_markdown(result):
    L = []
    g = result["gates"]
    cov = result["f3_coverage"]
    L.append(f"# {STUDY}: Blaine P1 Lock-First Parlay Survival Engine (95th-Pct Blow-Up Veto + Trap Flag + Weakest-Link Pruner)")
    L.append("")
    L.append(f"**Verdict: {result['verdict']}** (EDGE={g['edge']}, DEPLOYABLE FIX={g['deployable_fix']}, fail_closed={g['fail_closed']}).")
    L.append("")
    L.append("## Hypothesis & objective")
    L.append("Live NO-leg busts on high-ceiling players (Dybantsa, Clingan) suggested model-vs-market bearish gaps on 70-85c NO legs are often structural blow-up traps. Tested three causal modules: (a) blow-up veto on NO legs whose L20 actual hit or came within 2 units of the threshold (>=4 of L20) or whose empirical 95th-percentile ceiling reaches the line; (b) trap flag treating model_p - side_ask >= 5pp on 70-85c NO legs as a trap warning; (c) weakest-link pruner replacing the 3 highest-fragility legs on daily 20-40 leg parlays.")
    L.append("")
    L.append("## Guardrails & coverage")
    ha = result["hist_audit"]; fa = result["f3_panel_audit"]
    L.append(f"- Historical F1/F2 real-vig prop panel: raw={ha['raw_rows']:,}, spread-filtered rows={ha['spread_filtered_rows']:,}, by_sport={ha['by_sport']}, dates={ha['dates_min']}..{ha['dates_max']}; translated_main_fair rows used=0; sources consensus_main/book_contract/book_game_contract only; spread proxy ask-fair <= 0.05; exact ceil taker fees; feature coverage={ha['feature_coverage']}; veto rate on NO={fnum(ha['veto_rate_no'],3)}; trap_dist rate on 70-85c NO={fnum(ha['trap_dist_rate_no7085'],3)}.")
    L.append(f"- F3 real Kalshi panel: quote_time_log pregame ET dates={cov['quote_time_log_pregame_et_dates']}, valid YES legs={cov['yes_legs']:,}, YES dates={cov['yes_dates']} ({cov['date_min']}..{cov['date_max']}), results rows={cov['results_rows']:,}, scalar rows={cov['results_scalar_rows']}, coverage gate 15+ dates & 23k+ legs={cov['coverage_gate_15dates_23klegs']}; ET slate_date via America/New_York (no UTC [:10]); Nov 28-29 excluded.")
    L.append(f"- F3 primary prop panel (NBA KXNBAPTS/KXNBA3PT/KXNBAREB/KXNBAAST + NHL KXNHLPTS): featured rows={fa['featured_rows']:,}, by_sport={fa['by_sport']}, dates={fa['dates']} ({fa['date_min']}..{fa['date_max']}), feature coverage={fa['feature_coverage']}, pid match={fa['pid_match_rate']}, live model_p coverage={fnum(fa['live_model_p_coverage'],3)}, veto rate on NO={fnum(fa['veto_rate_no'],3)}, trap_live rate on 70-85c NO={fnum(fa['trap_live_rate_no7085'],3)}, trap_dist rate={fnum(fa['trap_dist_rate_no7085'],3)}.")
    L.append(f"- Maker diagnostic only: shadow_sim ET dates={result['maker'].get('n_dates')} (<15), maker_claim_allowed={result['maker'].get('maker_claim_allowed')}, E[y|ask_crosses_bid_pretip]={fnum(result['maker'].get('E_y_given_ask_crosses_bid_pretip'),4)}; no maker ROI/EDGE claim. 07007884a guard: no nth-root RFQ smearing and no naive pA*pB same-player SGP baseline; parlay survival is exact all-hit event rate over single-leg markets.")
    oa = result.get("odds_api_audit") or {}
    L.append(f"- odds_api_historical read-only cross-book audit: available={oa.get('available')}, matched F3 NBA rows={oa.get('matched_f3_rows', 'NA')}, matched dates={len(oa.get('matched_dates', []))}, mean book dispersion={fnum(oa.get('mean_book_dispersion'),4)}, Brier Kalshi mid={fnum(oa.get('brier_kalshi_mid'),4)} vs book consensus={fnum(oa.get('brier_book_consensus'),4)}, skill book-vs-mid={fnum(oa.get('brier_skill_book_vs_kalshi_mid'),5)} CI_date={fmt_ci(oa.get('ci_skill_date'),5)}; audit only, not a promotion gate.")
    L.append("")
    L.append("## Engine model & dual baselines")
    L.append("- Causal L1-offset logistic engine (per sport, l2=25): offset = logit(real-vig B1_market_close fair for F1/F2; Kalshi mid for F3 zero-refit), features = trailing L20 oriented tail risk, near-2 rate, L20 side-loss rate, oriented z, trap flag/gap, L20 n, sd ratio. F1 trains 2023-24 -> tests 2024-25; F2 trains 2023-24..2024-25 -> tests 2025-26; F3 zero-refit with all historical folds applied to Dec-2026 real Kalshi asks. gid overlap across folds checked below.")
    ov = result["hist_audit"].get("pre_fold_gid_overlap", {})
    L.append(f"- Zero gid overlap across folds: {ov}.")
    L.append("")
    L.append("## Primary engine calibration vs baselines (clustered 95% bootstrap CIs, B=2000)")
    pri = result["primary_calib"]
    for fn, c in pri.items():
        if not c:
            L.append(f"- {fn}: no cell")
            continue
        L.append(f"- {fn} {c['sport']} {c['scope']} n={c['n']:,} dates={c['dates']} games={c['games']}: dBrier={fnum(c['dBrier_improve'],5)} CI_gid={fmt_ci(c['ci_brier_gid'],5)} CI_date={fmt_ci(c['ci_brier_date'],5)} qBH={fnum(c.get('q_brier'),4)} qHolm={fnum(c.get('q_holm_brier'),4)}; dLogLoss={fnum(c['dLogLoss_improve'],5)} CI_gid={fmt_ci(c['ci_ll_gid'],5)} CI_date={fmt_ci(c['ci_ll_date'],5)} qBH={fnum(c.get('q_ll'),4)} qHolm={fnum(c.get('q_holm_ll'),4)}.")
    L.append("")
    L.append("## Module arms: veto / trap / combined calibration (ALL sports, F1/F2/F3)")
    for c in result["hist_cells"]:
        if c["fold"] in ("F1", "F2", "F3") and c["sport"] == "ALL" and c["scope"] in ("VETO", "TRAP", "VETO_TRAP"):
            L.append(f"- {c['fold']} {c['scope']} n={c['n']:,}: dBrier={fnum(c['dBrier_improve'],5)} CI_gid={fmt_ci(c['ci_brier_gid'],5)} CI_date={fmt_ci(c['ci_brier_date'],5)} qBH={fnum(c.get('q_brier'),4)}; dLogLoss={fnum(c['dLogLoss_improve'],5)} CI_gid={fmt_ci(c['ci_ll_gid'],5)} qBH={fnum(c.get('q_ll'),4)}.")
    L.append("")
    L.append("## Post-fee taker ROI arms (exact ceil fees; one chosen side per ticker)")
    for ro in result["hist_roi"]:
        if ro.get("insufficient"):
            continue
        if ro.get("fold") not in ("F1", "F2", "F3") or ro.get("sport") != "ALL":
            continue
        L.append(f"- {ro['fold']} {ro['arm']} n={ro['n']:,} mean_ask={fnum(ro.get('mean_ask'),4)} mean_hit={fnum(ro.get('mean_hit'),4)} ROI={fnum(ro.get('roi'),4)} CI_gid={fmt_ci(ro.get('ci_gid'),4)} CI_date={fmt_ci(ro.get('ci_date'),4)} p={fnum(ro.get('p_cons'),4)} qBH={fnum(ro.get('q_roi'),4)} qHolm={fnum(ro.get('q_hol_roi'),4)}.")
    L.append("")
    L.append("## 20-40 leg daily parlay survival (all photos, pooled sports)")
    for pc in result["parlay_cells"]:
        if pc["fold"] not in ("F1", "F2", "F3"):
            continue
        pol = pc["policies"]
        comp = pc["comparisons"]
        def gs(name, key):
            v = comp.get(name) or {}
            return (f"{key}={fnum(v.get('mean_diff'),5)} CI={fmt_ci(v.get('ci_date'),5)} "
                    f"n_dates={v.get('n_dates')}")
        L.append(f"- {pc['fold']} N={pc['N']}: " + " | ".join(
            f"{p}: n_dates={pol[p]['n_dates']} surv={fnum(pol[p]['mean_survival'],4)} hit={fnum(pol[p]['mean_hit'],4)} legsROI={fnum(pol[p]['parlay_roi'],4)}"
            for p in pol) + " || " + gs("PRUNE_minus_ENG", "surv") + "; " + gs("PRUNE_minus_MKT", "surv")
            + "; " + gs("HIT_PRUNE_minus_ENG", "hit") + "; " + gs("HIT_PRUNE_minus_MKT", "hit")
            + f"; q={ {k: round(v,4) for k,v in (pc.get('q') or {}).items()} } qHolm={ {k: round(v,4) for k,v in (pc.get('q_holm') or {}).items()} }")
    L.append("")
    L.append("## Creative candidate variables (walk-forward, global BH/Holm)")
    for cv in ("cv_minramp_tail", "cv_near1_rate", "cv_sd_x_tail"):
        cs = [c for c in result["creative"] if c["variant"] == cv]
        if not cs:
            continue
        cs = sorted(cs, key=lambda c: -c["dBrier_improve"])
        best = cs[0]
        L.append(f"- {cv}: cells={len(cs)}, BH q<=0.05={sum(1 for c in cs if (c.get('q_brier') or 1) <= 0.05)}; best {best['fold']}_{best['sport']}_{best['scope']} n={best['n']:,} dBrier={fnum(best['dBrier_improve'],5)} CI_gid={fmt_ci(best['ci_brier_gid'],5)} CI_date={fmt_ci(best['ci_brier_date'],5)} p={fnum(best.get('p_brier'),4)} qBH={fnum(best.get('q_brier'),4)} qHolm={fnum(best.get('q_holm_brier'),4)}.")
    L.append("")
    L.append("## Multiplicity, gates, and verdict detail")
    mu = result["multiplicity"]; v = result["gates"]; fz = result.get("frozen_verification", {})
    L.append(f"- Global formal tests={mu['n_tests']} (BH<=0.05={mu['n_bh_le_005']}, Holm<=0.05={mu['n_holm_le_005']}); family counts={mu['family_counts']}.")
    L.append(f"- Gates: coverage={v['coverage_gate']}, F3 panel dates={v['f3_panel_dates_gate']}, calib_all={v['calib_all']}, calib_vt_all={v['calib_vt_all']}, roi_all={v['roi_all']}, roi_value_all={v['roi_value_all']}, parlay_all={v['parlay_all']}, survival_and_hit_improve={v['survival_and_hit_improve']}, beats_both_baselines={v['beats_both_baselines']}.")
    L.append(f"- Fail reasons: {v['fail_reasons']}.")
    L.append(f"- Strongest counterargument tested head-on: the apparent model-vs-market gap on 70-85c NO legs could be a real value edge (not a trap) and the blow-up veto could simply remove winning NO legs; we tested this by comparing veto/trap-filtered calibration, hit rate, ROI, and full-parlay survival against unpruned engine and market-ranked baselines with clustered CIs and global BH/Holm. Also tested whether the apparent lift is just market favorite selection (MKT_UNPRUNED baseline) and whether L20 ceiling pruning adds anything beyond the unfiltered engine (PRUNE_minus_ENG).")
    L.append(f"- Frozen verification: frozen_evaluator ran={fz.get('ran')} rc={fz.get('frozen_returncode')} n={(fz.get('metrics') or {}).get('n')} brier={(fz.get('metrics') or {}).get('brier')} brier_market={(fz.get('metrics') or {}).get('brier_market')} roi_post_fee={(fz.get('metrics') or {}).get('roi_post_fee')}; blind_result={(fz.get('blind') or {}).get('result')} reproduction_ok={(fz.get('blind') or {}).get('reproduction_ok')} temp_files_deleted={fz.get('tmp_files_deleted')}.")
    L.append("")
    L.append("## Artifacts & hygiene")
    pr = result["preds"]
    L.append(f"- Script: `research/freebuff_runs/{Path(__file__).name}`; JSON: `{OUT_JSON.name}`; MD: `{OUT_MD.name}`; OOS predictions: `{pr['path']}` ({pr['rows']:,} rows, compact columns). Read-only derived parquet/pkl/jsonl/DuckDB inputs; zero SQLite files opened or written; no intermediate work dumps retained; temp frozen files deleted; no live wiring/API/bets/secrets; no git commit or push.")
    return "\n".join(L) + "\n"


def append_master(result):
    marker = "<!-- FBQ-746 verified summary -->"
    if MASTER.exists():
        txt = MASTER.read_text()
        if marker in txt:
            log("MASTER_FINDINGS already has FBQ-746 summary; skipping append")
            return False
    v = result["gates"]; cov = result["f3_coverage"]
    mu = result["multiplicity"]
    pri = result["primary_calib"]
    p1 = pri.get("F1") or {}; p2 = pri.get("F2") or {}; p3 = pri.get("F3") or {}
    roi_map = {ro["cell"]: ro for ro in result["hist_roi"]}
    r1 = roi_map.get("ROI|F1|ALL|ENG_VT", {}); r2 = roi_map.get("ROI|F2|ALL|ENG_VT", {}); r3 = roi_map.get("ROI|F3|ALL|ENG_VT", {})
    pcs = result["parlay_cells"]
    def surv_line(fn):
        xs = [p for p in pcs if p["fold"] == fn]
        if not xs:
            return "NA"
        vals = [p["policies"].get("ENG_VT_PRUNE", {}).get("mean_survival") for p in xs]
        vals = [x for x in vals if x is not None]
        return fnum(np.mean(vals), 4) if vals else "NA"
    fz = result.get("frozen_verification", {})
    lines = [
        marker,
        "## FBQ-746 verified summary (2026-12-26) — Blaine P1 Lock-First Parlay Survival Engine (95th-Pct Blow-Up Veto + Trap Flag + Weakest-Link Pruner)",
        f"1. **Verdict: {result['verdict']}** (EDGE={v['edge']}, DEPLOYABLE_FIX={v['deployable_fix']}, fail_closed={v['fail_closed']}); coverage_gate={v['coverage_gate']}; calib_all={v['calib_all']}; calib_vt_all={v['calib_vt_all']}; roi_all={v['roi_all']}; roi_value_all={v['roi_value_all']}; parlay_all={v['parlay_all']}; beats_both_baselines={v['beats_both_baselines']}.",
        f"2. **OOS metric & clustered 95% CI (B={B_BOOT}, game/ET-date clusters, exact ceil fees, translated_main_fair used=0):** F3 real Kalshi props {result['f3_panel_audit'].get('featured_rows',0):,} rows/{result['f3_panel_audit'].get('dates',0)} ET dates (coverage gate {cov['coverage_gate_15dates_23klegs']}); primary engine dBrier vs baseline F1={fnum(p1.get('dBrier_improve'),5)} CI_gid={fmt_ci(p1.get('ci_brier_gid'),5)} CI_date={fmt_ci(p1.get('ci_brier_date'),5)} qBH={fnum(p1.get('q_brier'),4)}; F2={fnum(p2.get('dBrier_improve'),5)} CI_gid={fmt_ci(p2.get('ci_brier_gid'),5)} CI_date={fmt_ci(p2.get('ci_brier_date'),5)} qBH={fnum(p2.get('q_brier'),4)}; F3={fnum(p3.get('dBrier_improve'),5)} CI_gid={fmt_ci(p3.get('ci_brier_gid'),5)} CI_date={fmt_ci(p3.get('ci_brier_date'),5)} qBH={fnum(p3.get('q_brier'),4)}; post-fee ROI ENG_VT F1={fnum(r1.get('roi'),4)} CI_gid={fmt_ci(r1.get('ci_gid'),4)} F2={fnum(r2.get('roi'),4)} CI_gid={fmt_ci(r2.get('ci_gid'),4)} F3={fnum(r3.get('roi'),4)} CI_gid={fmt_ci(r3.get('ci_gid'),4)}; mean 20-40 leg parlay survival ENG_VT_PRUNE F1/F2/F3={surv_line('F1')}/{surv_line('F2')}/{surv_line('F3')}; global tests={mu['n_tests']} BH<=0.05={mu['n_bh_le_005']} Holm<=0.05={mu['n_holm_le_005']}.",
        f"3. **Mechanism & coverage:** trailing-L20 empirical 95th-pct ceiling / within-2-unit density blow-up veto on NO legs, 70-85c NO model-ask>=5pp trap flag, daily weakest-link parlay pruner replacing 3 highest-fragility legs; F1/F2 real-vig consensus_main/book_contract only (rows={result['hist_audit']['spread_filtered_rows']:,}, spread<=0.05, Nov28-29 excluded, zero gid overlap), F3 real Kalshi asks from quote_time_log+results.jsonl ({cov['quote_time_log_pregame_et_dates']} pregame ET dates, {cov['yes_legs']:,} YES legs, gate={cov['coverage_gate_15dates_23klegs']}), ET slate_date via America/New_York, exact ceil fees; maker diagnostic shadow_sim dates={result['maker'].get('n_dates')} (<15, maker_claim_allowed={result['maker'].get('maker_claim_allowed')}); 3 creative vars (minramp-tail, near1-rate, sd-x-tail) with global BH/Holm; odds_api_historical cross-book audit matched={ (result.get('odds_api_audit') or {}).get('matched_f3_rows','NA')} rows (audit only).",
        f"4. **Verdict detail / strongest counterargument:** {result['verdict']} fail-closed; fail_reasons={v['fail_reasons']}; tested head-on whether model-ask gaps are real value rather than traps (module arm calibration/hit/ROI), whether market-favorite selection itself explains lift (MKT_UNPRUNED baseline), and whether pruning adds lift beyond engine selection (PRUNE_minus_ENG); frozen_evaluator ran={fz.get('ran')} n={(fz.get('metrics') or {}).get('n')} blind_result={(fz.get('blind') or {}).get('result')} reproduction_ok={(fz.get('blind') or {}).get('reproduction_ok')} tmp_deleted={fz.get('tmp_files_deleted')}; no maker claim; no SQLite opened/written.",
        f"5. **Artifacts:** `research/freebuff_runs/{Path(__file__).name}`, `{OUT_JSON.name}`, `{OUT_MD.name}`, `{result['preds']['path']}` ({result['preds']['rows']:,} rows); read-only derived inputs; no intermediate dumps retained; no live wiring/API/secrets/bets; no git commit or push.",
        "",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended MASTER_FINDINGS summary")
    return True


def write_preds(hist, f3):
    frames = []
    for fn, d in [("F1", hist[hist["fold"] == "F1"]), ("F2", hist[hist["fold"] == "F2"])]:
        d = d[np.isfinite(d["p_engine"].to_numpy(float))].copy()
        if len(d):
            frames.append(pd.DataFrame({
                "fold": fn, "sport": d["sport"].astype(str).values,
                "date": d["date"].astype(str).values, "gid": d["gid"].astype(str).values,
                "ticker": d["mkt_key"].astype(str).values,
                "p_model": d["p_engine"].to_numpy(float),
                "p_market": d["ask"].to_numpy(float),
                "p_baseline": d["p_baseline"].to_numpy(float),
                "outcome": d["y"].to_numpy(float),
                "side": d["side"].astype(str).values,
                "stat": d["stat"].astype(str).values,
                "line": d["line"].to_numpy(float),
                "ask": d["ask"].to_numpy(float),
                "veto": d["veto"].astype(int).values,
                "trap_dist": d["trap_dist_flag"].astype(int).values,
                "trap_live": 0,
                "fragility": d["fragility"].to_numpy(float),
            }))
    if len(f3):
        d = f3[np.isfinite(f3["p_engine"].to_numpy(float))].copy()
        frames.append(pd.DataFrame({
            "fold": "F3", "sport": d["sport"].astype(str).values,
            "date": d["date"].astype(str).values, "gid": d["gid"].astype(str).values,
            "ticker": d["ticker"].astype(str).values,
            "p_model": d["p_engine"].to_numpy(float),
            "p_market": d["ask"].to_numpy(float),
            "p_baseline": d["p_baseline"].to_numpy(float),
            "outcome": d["y"].to_numpy(float),
            "side": d["side"].astype(str).values,
            "stat": d["stat"].astype(str).values,
            "line": d["line"].to_numpy(float),
            "ask": d["ask"].to_numpy(float),
            "veto": d["veto"].astype(int).values,
            "trap_dist": d["trap_dist_flag"].astype(int).values,
            "trap_live": d["trap_live_flag"].astype(int).values,
            "fragility": d["fragility"].to_numpy(float),
        }))
    if not frames:
        out = pd.DataFrame(columns=["p_model", "p_market", "outcome", "date", "gid"])
    else:
        out = pd.concat(frames, ignore_index=True)
    req = ["p_model", "p_market", "outcome", "date", "gid"]
    extra = [c for c in out.columns if c not in req]
    out = out[req + extra]
    out = out[~out["p_model"].isna()].reset_index(drop=True)
    target = untracked_path(OUT_PREDS)
    out.to_csv(target, index=False)
    return {"path": target.name, "rows": int(len(out)), "cols": list(out.columns)}


def main():
    log(f"FBQ-746 start; outputs under {HERE}")
    logs = prepare_player_logs()
    hist, hist_audit = build_hist_panel(logs)
    # fold gid overlap audit
    overlap = {}
    for fold in FOLDS:
        trg = set(hist[hist["season"].isin(fold["train"])]["gid"].astype(str))
        teg = set(hist[hist["season"] == fold["test"]]["gid"].astype(str))
        overlap[f"{fold['name']}_train_test_gid_overlap"] = int(len(trg & teg))
    f3_all, cov = load_f3_quotes()
    f3, f3_audit = build_f3_props_panel(f3_all, logs)
    hist, f3, veto_params = apply_blowup_veto(hist, f3)
    hist_audit["veto_rate_no"] = float(hist.loc[hist["side"] == "NO", "veto"].mean())
    hist_audit["veto_rule"] = "top-quartile causal L20 blow-up fragility composite on NO legs; thresholds fitted on 2023-24 only"
    hist_audit["veto_params"] = veto_params
    f3_audit["veto_rate_no"] = float(f3.loc[f3["side"] == "NO", "veto"].mean())
    hist, f3 = assign_engine_predictions(hist, f3)
    calib_cells, roi_cells, selected = run_engine_eval(hist, f3)
    parlay_cells, _ = run_parlay_eval(hist, f3)
    creative_cells = run_creative_eval(hist, f3)
    mult = apply_multiplicity(calib_cells, roi_cells, parlay_cells, creative_cells)
    verdict = compute_verdict(calib_cells, roi_cells, parlay_cells, cov, f3_audit)
    # primary calibration map
    calib_map = {(c["fold"], c["sport"], c["scope"]): c for c in calib_cells}
    primary_calib = {fn: calib_map.get((fn, "ALL", "ALL")) for fn in ("F1", "F2", "F3")}
    # frozen verification on F3 engine-chosen one-side-per-ticker predictions (real ask)
    f3_ok = f3[np.isfinite(f3["p_engine"].to_numpy(float))].copy()
    pool_f3 = (f3_ok.sort_values(["date", "mkt_key", "p_engine", "ask"], ascending=[True, True, False, True])
               .drop_duplicates(["date", "mkt_key"], keep="first").reset_index(drop=True))
    f3_frozen = pd.DataFrame({
        "outcome": pool_f3["y"].astype(int).values,
        "p_market": pool_f3["ask"].astype(float).values,
        "p_model": np.clip(pool_f3["p_engine"].to_numpy(float), 0.005, 0.995),
        "date": pool_f3["date"].astype(str).values,
        "gid": pool_f3["gid"].astype(str).values,
        "split": "F3",
        "ticker": pool_f3["ticker"].astype(str).values,
        "series": pool_f3["stat"].astype(str).values,
    })
    f3_frozen = f3_frozen[np.isfinite(f3_frozen["p_model"])].reset_index(drop=True)
    frozen = run_frozen_verification(f3_frozen, "F3_engine_lock_first")
    maker = run_maker_diag()
    odds_audit = odds_api_audit(f3)
    preds_meta = write_preds(hist, f3)
    hist_audit["pre_fold_gid_overlap"] = overlap
    result = {
        "study": STUDY,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script": Path(__file__).name,
        "verdict": verdict["verdict"],
        "gates": verdict,
        "params": {"seed": SEED, "B_boot": B_BOOT, "taker_rate": TAKER, "spread_max": SPREAD_MAX,
                   "min_cell_n": MIN_CELL_N, "min_f3_dates": MIN_F3_DATES,
                   "min_legs_gate": MIN_LEGS_GATE, "nov_excl": sorted(NOV_EXCL),
                   "folds": FOLDS, "N_grid": N_GRID, "base_feats": BASE_FEATS},
        "hist_audit": hist_audit,
        "f3_coverage": cov,
        "f3_panel_audit": f3_audit,
        "hist_cells": calib_cells,
        "primary_calib": primary_calib,
        "hist_roi": roi_cells,
        "parlay_cells": parlay_cells,
        "creative": creative_cells,
        "multiplicity": mult,
        "odds_api_audit": odds_audit,
        "maker": maker,
        "frozen_verification": frozen,
        "preds": preds_meta,
    }
    md_path = untracked_path(OUT_MD)
    json_path = untracked_path(OUT_JSON)
    md = render_markdown(result)
    md_path.write_text(md)
    json_path.write_text(json.dumps(clean(result), indent=1))
    appended = append_master(result)
    result["master_append"] = {"appended": appended}
    # hygiene: remove temp work dir
    try:
        if WORK.exists():
            for p in WORK.iterdir():
                if p.is_file():
                    p.unlink()
            WORK.rmdir()
    except Exception:
        pass
    log(f"DONE verdict={result['verdict']} edge={verdict['edge']} formal={mult['n_tests']} "
        f"bh={mult['n_bh_le_005']} holm={mult['n_holm_le_005']} preds_rows={preds_meta['rows']}")
    print(json.dumps(clean({
        "verdict": result["verdict"], "edge": verdict["edge"],
        "gates": {k: v for k, v in verdict.items()
                  if k not in ("fail_reasons", "parlay_detail", "calib_primary_pass_folds",
                               "calib_vt_pass_folds", "roi_pass_folds", "roi_vt_value_pass_folds",
                               "roi_diff_pass_folds")},
        "multiplicity": mult,
        "coverage_gate": cov["coverage_gate_15dates_23klegs"],
        "frozen_ran": frozen.get("ran"),
        "blind_result": frozen.get("blind", {}).get("result"),
        "preds_rows": preds_meta["rows"],
        "json": json_path.name, "md": md_path.name,
        "master_appended": appended}), indent=2))


if __name__ == "__main__":
    main()
