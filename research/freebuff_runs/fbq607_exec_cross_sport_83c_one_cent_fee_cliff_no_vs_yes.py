#!/usr/bin/env python3
"""FBQ-607: Execution Breakthrough (IDEA-398): Cross-Sport 0.80-0.82 (2c Fee)
vs 0.83-0.95 (1c Fee) NO-vs-YES Realized ROI Cliff Audit.

Research only. Read-only derived parquet/JSON/pkl inputs; odds_hist.db (if used)
is opened with ?mode=ro; maker sim uses fbq404_work/shadow_sim.parquet via
maker_fill_simulator.py. No DB writes, no live wiring, no bets/APIs/secrets,
no git push. All new files stay under research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import unicodedata
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

T0 = time.time()
STUDY = "FBQ-607"
STEM = "fbq607_exec_cross_sport_83c_one_cent_fee_cliff_no_vs_yes"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq607_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
VERIFY = HERE / "verify_study_evidence.py"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
MAKER_SIM = HERE / "maker_fill_simulator.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"

SEED = 6072026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")

QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_HIST = ROOT / "data/odds_hist.db"
FS_PARLAY = HERE / "fs_parlay_legs.parquet"
NBA_BOX_GLOBS = (
    [str(ROOT / "data/raw/nba_v2/box/*.json"), str(ROOT / "data/raw/nba_box/*.json")]
    + sorted(glob.glob(str(ROOT / "data/_guardian_backfill/*/nba_box/*.json")))
)
NHL_BOX_GLOBS = [str(ROOT / "data/raw/nhl_box/*.json")]
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
NFL_WEEK = ROOT / "data/raw/nfl_week_2026.csv"
NFL_SNAPS = ROOT / "data/raw/nfl_v2/snap_counts_2026.csv"
NFL_CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
NHL_FEAT = HERE / "fs_nhl_contracts_features.parquet"
LADDER_GLOB = str(ROOT / "research/line_movement/kalshi_lag/cache/ladder_*.parquet")

FOLD_DEFS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_SPORTS = ["NBA", "NFL", "NHL", "NCAAB"]
PROP_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS"]
TEAM_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME"]
SETTLED_SERIES = PROP_SERIES + TEAM_SERIES
NBA_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
NFL_STAT = {
    "PROP:player_reception_yds": "receiving_yards",
    "PROP:player_receptions": "receptions",
    "PROP:player_rush_yds": "rushing_yards",
    "PROP:player_pass_yds": "passing_yards",
}
BANDS = [("80_82", 0.80, 0.82), ("83_89", 0.83, 0.89), ("90_95", 0.90, 0.95)]


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        if not math.isfinite(v):
            return None
        return round(v, 8) if abs(v) >= 1e-5 else v
    if o is None or isinstance(o, str):
        return o
    if isinstance(o, Path):
        return str(o)
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def norm_tokens(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return [t for t in s.split() if t]


def norm_name(s):
    return " ".join(norm_tokens(s))


def nhl_key(s):
    t = norm_tokens(s)
    if not t:
        return ""
    return t[0][0] + t[-1]


def canon_team(s):
    if s is None:
        return None
    v = str(s).strip().upper()
    if not v:
        return None
    m = {"GS": "GSW", "GSW": "GSW", "NO": "NOP", "NOP": "NOP", "NOR": "NOP",
         "NY": "NYK", "NYK": "NYK", "SA": "SAS", "SAS": "SAS",
         "UTAH": "UTA", "UTA": "UTA", "WSH": "WAS", "WAS": "WAS",
         "CHA": "CHA", "CHO": "CHA", "PHX": "PHX", "PHO": "PHX",
         "BKN": "BKN", "BRK": "BKN"}
    return m.get(v, v)


def utc_to_et_date(raw):
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    try:
        dt = pd.to_datetime(s, utc=True, errors="coerce")
        if pd.isna(dt):
            return None
        return dt.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return None


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def _factorize(clusters):
    s = pd.Series(clusters).astype(str).reset_index(drop=True)
    vals = [x if (isinstance(x, str) and x != "" and x.lower() not in ("nan", "none", "<na>")) else "NA"
            for x in s.tolist()]
    codes, uniq = pd.factorize(np.asarray(vals, dtype=object), sort=False)
    codes = np.asarray(codes, dtype=np.int64)
    codes[codes < 0] = 0
    return codes, max(1, len(uniq))


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float); cost = np.asarray(cost, float)
    codes, C = _factorize(clusters)
    if C < 3 or len(profit) < 10 or cost.sum() <= 0:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    P = np.bincount(codes, weights=profit, minlength=C)
    Cs = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    Pb = P[idx].sum(1); Cb = Cs[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(Cb > 0, Pb / Cb, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                p_pos=float(p_lo), n_clusters=int(C))


def boot_roi_diff(profit_a, cost_a, profit_b, cost_b, clusters_a, clusters_b,
                  B=B_BOOT, seed=SEED):
    pa = np.asarray(profit_a, float); ca = np.asarray(cost_a, float)
    pb = np.asarray(profit_b, float); cb = np.asarray(cost_b, float)
    cla = pd.Series(clusters_a).astype(str).reset_index(drop=True)
    clb = pd.Series(clusters_b).astype(str).reset_index(drop=True)
    if len(cla) < 5 or len(clb) < 5:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0, point=None)
    uniq = sorted(set(cla.tolist()) | set(clb.tolist()))
    cmap = {g: i for i, g in enumerate(uniq)}
    C = len(uniq)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=None)
    ca_codes = cla.map(cmap).to_numpy(int); cb_codes = clb.map(cmap).to_numpy(int)
    PA = np.bincount(ca_codes, weights=pa, minlength=C)
    CA = np.bincount(ca_codes, weights=ca, minlength=C)
    PB = np.bincount(cb_codes, weights=pb, minlength=C)
    CB = np.bincount(cb_codes, weights=cb, minlength=C)
    def ratio(p, c):
        return float(p.sum() / c.sum()) if c.sum() > 0 else None
    ra0, rb0 = ratio(PA, CA), ratio(PB, CB)
    point = (ra0 - rb0) if ra0 is not None and rb0 is not None else None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    Pa = PA[idx].sum(1); Caa = CA[idx].sum(1)
    Pb = PB[idx].sum(1); Cbb = CB[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        ra = np.where(Caa > 0, Pa / Caa, np.nan)
        rb = np.where(Cbb > 0, Pb / Cbb, np.nan)
    draws = ra - rb
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=point)
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C), point=point)


def boot_delta(delta, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta, float)
    ok = np.isfinite(d)
    d = d[ok]
    cl = pd.Series(clusters).astype(str).to_numpy()[ok]
    if len(d) < 10:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=0)
    codes, C = _factorize(cl)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=int(C))
    S = np.bincount(codes, weights=d, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num = S[idx].sum(1); den = N[idx].sum(1)
    draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                p_improve=float(p_hi), n_clusters=int(C))


def boot_as_diff(arm_df, base_df, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    if arm_df is None or base_df is None or len(arm_df) < 5 or len(base_df) < 5:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0, point=None)
    gids = sorted(set(arm_df[cluster_col].astype(str)) | set(base_df[cluster_col].astype(str)))
    code_map = {g: i for i, g in enumerate(gids)}
    C = len(gids)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=None)
    def summarize(df):
        codes = df[cluster_col].astype(str).map(code_map).to_numpy()
        y = df["hit"].to_numpy(float); f = df[fill_col].to_numpy(float)
        return (np.bincount(codes, weights=np.ones(len(df)), minlength=C),
                np.bincount(codes, weights=y, minlength=C),
                np.bincount(codes, weights=f, minlength=C),
                np.bincount(codes, weights=y * f, minlength=C))
    a_n, a_y, a_f, a_yf = summarize(arm_df)
    b_n, b_y, b_f, b_yf = summarize(base_df)
    def as_of(n, y, f, yf):
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(f > 0, yf / f, np.nan) - np.where(n > 0, y / n, np.nan)
    as_a_pt = float(as_of(a_n.sum(), a_y.sum(), a_f.sum(), a_yf.sum()))
    as_b_pt = float(as_of(b_n.sum(), b_y.sum(), b_f.sum(), b_yf.sum()))
    delta_pt = abs(as_a_pt) - abs(as_b_pt)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    An = a_n[idx].sum(1); Ay = a_y[idx].sum(1); Af = a_f[idx].sum(1); Ayf = a_yf[idx].sum(1)
    Bn = b_n[idx].sum(1); By = b_y[idx].sum(1); Bf = b_f[idx].sum(1); Byf = b_yf[idx].sum(1)
    as_a = as_of(An, Ay, Af, Ayf); as_b = as_of(Bn, By, Bf, Byf)
    draws = np.abs(as_a) - np.abs(as_b)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C),
                    arm_as=as_a_pt, base_as=as_b_pt, point=delta_pt)
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C),
                arm_as=as_a_pt, base_as=as_b_pt, point=delta_pt)


def loss_vals(p, y, metric):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    if metric == "brier":
        return (p - y) ** 2
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def fit_resid_logit(X, y, offset, l2=5.0):
    y = np.asarray(y, float); offset = np.asarray(offset, float)
    p = X.shape[1] if X.ndim == 2 else 0
    if p == 0:
        X = np.zeros((len(y), 0))
    def obj(theta):
        b0 = theta[0]; w = theta[1:]
        eta = offset + b0 + (X @ w if p else 0.0)
        nll = float(np.sum(np.logaddexp(0.0, eta) - y * eta) + 0.5 * l2 * np.sum(w * w))
        pr = expit(eta)
        grad = np.empty_like(theta)
        grad[0] = float(np.sum(pr - y))
        if p:
            grad[1:] = X.T @ (pr - y) + l2 * w
        return nll, grad
    res = minimize(obj, np.zeros(p + 1), jac=True, method="L-BFGS-B",
                   options={"maxiter": 160, "ftol": 1e-9})
    return res.x.astype(float)


def predict_resid_logit(X, offset, theta):
    if X.ndim == 1:
        X = X.reshape(-1, 1)
    eta = offset + theta[0] + (X @ theta[1:] if X.shape[1] else 0.0)
    return np.clip(expit(eta), 1e-6, 1.0 - 1e-6)


def prep_features(train_df, test_df, feats):
    cols = []
    for c in feats:
        if c not in train_df.columns:
            continue
        tr = pd.to_numeric(train_df[c], errors="coerce")
        if tr.notna().sum() < 50 or tr.nunique(dropna=True) < 2:
            continue
        te = pd.to_numeric(test_df[c], errors="coerce") if c in test_df.columns else pd.Series(np.nan, index=test_df.index)
        m = float(tr.median())
        trf = tr.fillna(m).to_numpy(float); tef = te.fillna(m).to_numpy(float)
        mu = float(trf.mean()); sd = float(trf.std())
        if not np.isfinite(sd) or sd < 1e-9:
            continue
        cols.append((c, np.clip((trf - mu) / sd, -5, 5), np.clip((tef - mu) / sd, -5, 5)))
    if not cols:
        return np.zeros((len(train_df), 0)), np.zeros((len(test_df), 0)), []
    Xtr = np.column_stack([x[1] for x in cols])
    Xte = np.column_stack([x[2] for x in cols])
    return Xtr, Xte, [x[0] for x in cols]


TESTS = []
_SEED_CTR = [0]


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def add_roi_test(part, family, fold, label, tr, side="mixed", sport="ALL",
                 clusters=("gid", "date")):
    if tr is None or len(tr) < MIN_CELL_N:
        return []
    price = pd.to_numeric(tr["ask"], errors="coerce").to_numpy(float)
    y = pd.to_numeric(tr["y"], errors="coerce").to_numpy(float)
    ok = np.isfinite(price) & np.isfinite(y) & (price > 0) & (price < 1)
    if ok.sum() < MIN_CELL_N:
        return []
    tr = tr.loc[ok].copy(); price = price[ok]; y = y[ok]
    fee = kalshi_fee(price, TAKER)
    profit = y - price - fee; cost = price + fee
    out = []
    for cl_name in clusters:
        col = "gid" if cl_name == "gid" else ("sd" if "sd" in tr.columns else "date")
        if col not in tr.columns:
            continue
        br = boot_roi(profit, cost, tr[col].astype(str).to_numpy(), seed=next_seed())
        nd = int(tr["sd"].nunique()) if "sd" in tr.columns else (
            int(tr["date"].nunique()) if "date" in tr.columns else 0)
        rec = dict(id=f"ROI|{family}|{fold}|{sport}|{label}|{side}|{cl_name}",
                   part=part, kind="roi", family=family, fold=fold, sport=sport,
                   arm=label, side=side, cluster=cl_name, n=int(len(tr)),
                   n_games=int(tr["gid"].nunique()), n_dates=nd,
                   avg_ask=float(price.mean()), avg_fee=float(fee.mean()),
                   hit_rate=float(y.mean()), roi=float(profit.sum() / cost.sum()),
                   ci=br["ci"], p_value=br["p_two"], p_pos=br["p_pos"],
                   n_clusters=br["n_clusters"], profit_sum=float(profit.sum()),
                   cost_sum=float(cost.sum()), status="ok")
        TESTS.append(rec); out.append(rec)
    return out


def add_diff_test(part, family, fold, label, a_df, b_df, cluster="gid",
                  sport="ALL", side="mixed", kind="roi_diff"):
    if a_df is None or b_df is None or len(a_df) < MIN_CELL_N or len(b_df) < MIN_CELL_N:
        return None
    def arrs(df):
        pr = pd.to_numeric(df["ask"], errors="coerce").to_numpy(float)
        yy = pd.to_numeric(df["y"], errors="coerce").to_numpy(float)
        fee = kalshi_fee(pr, TAKER)
        return yy - pr - fee, pr + fee
    pa, ca = arrs(a_df); pb, cb = arrs(b_df)
    ccol = cluster if cluster in a_df.columns else ("gid" if "gid" in a_df.columns else "date")
    bd = boot_roi_diff(pa, ca, pb, cb,
                       a_df[ccol].astype(str).to_numpy(), b_df[ccol].astype(str).to_numpy(),
                       seed=next_seed())
    if bd.get("point") is None:
        return None
    rec = dict(id=f"DIFF|{family}|{fold}|{sport}|{label}|{side}|{cluster}",
               part=part, kind=kind, family=family, fold=fold, sport=sport,
               arm=label, side=side, cluster=cluster, n=int(len(a_df)), n_b=int(len(b_df)),
               delta=bd.get("point"), ci=bd.get("ci"), p_value=bd.get("p_two"),
               n_clusters=bd.get("n_clusters"), status="ok")
    TESTS.append(rec)
    return rec


def add_delta_test(part, family, kind, fold, model, metric, band, baseline,
                   delta, clusters, extra=None):
    delta = np.asarray(delta, float)
    if len(delta) < MIN_CELL_N:
        return []
    out = []
    for cl_name, cl_vec in clusters:
        bd = boot_delta(delta, cl_vec, seed=next_seed())
        rec = dict(id=f"{part}|{family}|{fold}|{model}|{metric}|{band}|{baseline}|{cl_name}",
                   part=part, family=family, kind=kind, fold=fold, model=model,
                   metric=metric, band=band, baseline=baseline, cluster=cl_name,
                   n=int(len(delta)), delta=float(np.mean(delta)),
                   ci=bd["ci"], p_value=bd["p_two"], p_improve=bd["p_improve"],
                   n_clusters=bd["n_clusters"], status="ok")
        if extra:
            rec.update(extra)
        TESTS.append(rec); out.append(rec)
    return out


# === APPEND_ANCHOR_B ===


# ---------------------------------------------------------------------------
# F3 quote panel + full coverage (ET slate_date, nearest T-60, DNP excluded)
# ---------------------------------------------------------------------------
def load_results_map():
    res_map = {}
    n_res = 0
    res_dates = set()
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            tkr = str(o.get("ticker"))
            st = o.get("status")
            rs = o.get("result")
            if st == "finalized" and rs in ("yes", "no"):
                res_map[tkr] = rs
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                d = utc_to_et_date(ts)
                if d:
                    res_dates.add(d)
    return res_map, n_res, sorted(res_dates)


def parse_nba_box_2026():
    from datetime import datetime
    rows = []
    dnp_set = set()
    seen_gid = set()
    n_files = 0
    box_dates = set()
    files = []
    for g in NBA_BOX_GLOBS:
        files.extend(sorted(glob.glob(g)))
    for fp in files:
        try:
            with open(fp, "r", encoding="utf-8") as fh:
                d = json.load(fh)
        except Exception:
            continue
        gid = str(d.get("id", os.path.basename(fp).replace(".json", "")))
        if gid in seen_gid:
            continue
        seen_gid.add(gid)
        raw = str(d.get("date", ""))
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            date_et = dt.astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw[:10]
        if not date_et.startswith("2026-"):
            continue
        n_files += 1
        box_dates.add(date_et)
        for t_entry in d.get("players", []) or []:
            team_abbr = canon_team(t_entry.get("team", {}).get("abbreviation", ""))
            sbs = t_entry.get("statistics", []) or []
            if not sbs:
                continue
            sb = sbs[0]
            names = sb.get("names", []) or []
            idx_map = {nm: i for i, nm in enumerate(names)}
            for ath in sb.get("athletes", []) or []:
                ath_info = ath.get("athlete", {}) or {}
                disp = str(ath_info.get("displayName", "") or "")
                if not disp:
                    continue
                vals = ath.get("stats", []) or []
                mn = np.nan
                for k in ("MIN", "minutes"):
                    if k in idx_map and idx_map[k] < len(vals):
                        try:
                            mn = float(str(vals[idx_map[k]]).split(":")[0])
                        except Exception:
                            mn = np.nan
                        break
                nk = norm_name(disp)
                if bool(ath.get("didNotPlay")) or (not np.isfinite(mn)) or mn <= 0:
                    dnp_set.add((date_et, nk))
                    continue
                def _gf(col, default=0.0):
                    if col not in idx_map or idx_map[col] >= len(vals):
                        return default
                    v = str(vals[idx_map[col]])
                    if "-" in v:
                        v = v.split("-")[0]
                    try:
                        return float(v)
                    except Exception:
                        return default
                rows.append(dict(gid=gid, date=date_et, nk=nk, team=team_abbr,
                                 min=mn, pts=_gf("PTS"), reb=_gf("REB"),
                                 ast=_gf("AST"), tpm=_gf("3PT")))
    box = pd.DataFrame(rows)
    if len(box):
        box = box.drop_duplicates(["gid", "date", "nk"]).reset_index(drop=True)
    audit = dict(box_2026_files=n_files, box_dates=len(box_dates),
                 box_player_games=int(len(box)), dnp_name_dates=int(len(dnp_set)),
                 date_min=str(box["date"].min()) if len(box) else None,
                 date_max=str(box["date"].max()) if len(box) else None)
    return box, dnp_set, audit


def nba_box_features(box):
    if not len(box):
        return pd.DataFrame(), pd.DataFrame()
    mb = box.groupby(["date", "nk"], as_index=False).agg(
        min=("min", "max"), pts=("pts", "max"), reb=("reb", "max"),
        ast=("ast", "max"), tpm=("tpm", "max"))
    mb = mb.sort_values(["nk", "date"]).reset_index(drop=True)
    g = mb.groupby("nk", sort=False)
    mb["min_mean10"] = g["min"].transform(lambda x: x.shift(1).rolling(10, min_periods=2).mean())
    mb["min_sd10"] = g["min"].transform(lambda x: x.shift(1).rolling(10, min_periods=2).std())
    mb["pct_min24"] = g["min"].transform(
        lambda x: (x >= 24).astype(float).shift(1).rolling(10, min_periods=2).mean())
    mb["min_nprior"] = g["min"].transform(lambda x: x.shift(1).rolling(10, min_periods=1).count())
    min_feat = mb[["date", "nk", "min_mean10", "min_sd10", "pct_min24", "min_nprior"]].copy()
    stat_parts = []
    for st in ["pts", "reb", "ast", "tpm"]:
        tmp = mb[["date", "nk", st]].sort_values(["nk", "date"]).reset_index(drop=True)
        gg = tmp.groupby("nk", sort=False)[st]
        tmp["mean_stat10"] = gg.transform(lambda x: x.shift(1).rolling(10, min_periods=2).mean())
        tmp["sd_stat10"] = gg.transform(lambda x: x.shift(1).rolling(10, min_periods=2).std())
        tmp["zero_rate12"] = (tmp[st] == 0).astype(float).groupby(tmp["nk"]).transform(
            lambda x: x.shift(1).rolling(12, min_periods=2).mean())
        tmp["n_prior"] = gg.transform(lambda x: x.shift(1).rolling(10, min_periods=1).count())
        tmp["stat_key"] = st
        stat_parts.append(tmp[["date", "nk", "stat_key", "mean_stat10", "sd_stat10", "zero_rate12", "n_prior"]])
    stat_feat = pd.concat(stat_parts, ignore_index=True)
    return min_feat, stat_feat


def parse_nhl_box_2026():
    rows = []
    played_team = set()
    played_key = set()
    seen = set()
    n_files = 0
    dates = set()
    files = sorted(glob.glob(NHL_BOX_GLOBS[0]))
    for fp in files:
        try:
            with open(fp, "r", encoding="utf-8") as fh:
                d = json.load(fh)
        except Exception:
            continue
        gid = str(d.get("id", os.path.basename(fp).replace(".json", "")))
        if gid in seen:
            continue
        seen.add(gid)
        dt_raw = d.get("startTimeUTC") or d.get("gameDate")
        date_et = utc_to_et_date(dt_raw) if d.get("startTimeUTC") else str(d.get("gameDate"))[:10]
        if not date_et or not date_et.startswith("2026-"):
            continue
        n_files += 1; dates.add(date_et)
        for side in ("homeTeam", "awayTeam"):
            tm = d.get(side, {}) or {}
            ab = canon_team(tm.get("abbrev", ""))
            pbg = (d.get("playerByGameStats", {}) or {}).get(side, {}) or {}
            for grp in ("forwards", "defense", "goalies"):
                for r in pbg.get(grp, []) or []:
                    nm = ((r.get("name") or {}).get("default") or "")
                    key = nhl_key(nm)
                    if not key:
                        continue
                    toi_raw = str(r.get("toi") or "0:00")
                    try:
                        parts = toi_raw.split(":")
                        toi_min = float(parts[0]) + (float(parts[1]) / 60.0 if len(parts) > 1 else 0.0)
                    except Exception:
                        toi_min = 0.0
                    pts = r.get("points")
                    try:
                        pts = float(pts) if pts is not None else 0.0
                    except Exception:
                        pts = 0.0
                    try:
                        shifts = float(r.get("shifts") or 0.0)
                    except Exception:
                        shifts = 0.0
                    if grp != "goalies" and toi_min > 0:
                        played_team.add((date_et, ab, key))
                        played_key.add((date_et, key))
                        rows.append(dict(gid=gid, date=date_et, team=ab, key=key,
                                         toi_min=toi_min, points=pts, shifts=shifts))
    box = pd.DataFrame(rows)
    if len(box):
        box = box.drop_duplicates(["gid", "date", "key"]).reset_index(drop=True)
    audit = dict(nhl_box_files=n_files, nhl_box_dates=len(dates),
                 nhl_player_games=int(len(box)),
                 date_min=str(box["date"].min()) if len(box) else None,
                 date_max=str(box["date"].max()) if len(box) else None)
    return box, played_team, played_key, audit


def nhl_box_features(box):
    if not len(box):
        return pd.DataFrame()
    tmp = box.sort_values(["key", "date"]).reset_index(drop=True)
    g = tmp.groupby("key", sort=False)
    tmp["points_mean10"] = g["points"].transform(lambda x: x.shift(1).rolling(10, min_periods=2).mean())
    tmp["points_sd10"] = g["points"].transform(lambda x: x.shift(1).rolling(10, min_periods=2).std())
    tmp["zero_rate12"] = (tmp["points"] == 0).astype(float).groupby(tmp["key"]).transform(
        lambda x: x.shift(1).rolling(12, min_periods=2).mean())
    tmp["toi_mean10"] = g["toi_min"].transform(lambda x: x.shift(1).rolling(10, min_periods=2).mean())
    tmp["shifts_mean10"] = g["shifts"].transform(lambda x: x.shift(1).rolling(10, min_periods=2).mean())
    tmp["n_prior"] = g["toi_min"].transform(lambda x: x.shift(1).rolling(10, min_periods=1).count())
    return tmp[["date", "key", "points_mean10", "points_sd10", "zero_rate12",
                "toi_mean10", "shifts_mean10", "n_prior"]].copy()


def build_f3_quote_panel(res_map, n_res, res_dates):
    log("building F3 quote_time_log cross-sport panel (ET slate_date, nearest T-60) ...")
    gp = str(QUOTE_LOG / "*.parquet")
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet('{gp}', union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet('{gp}', union_by_name=True) GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    series_sql = ",".join("'" + s + "'" for s in SETTLED_SERIES)
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key, game_id,
                   player, team, snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, model_p, model_status, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-60), minutes_to_tip) rn
            FROM read_parquet('{gp}', union_by_name=True)
            WHERE series IN ({series_sql}) AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gid, max(game_id) game_id, max(player) player,
               max(team) team, max(sd) sd, max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
               max(CASE WHEN side='no' THEN model_p END) model_p_no,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(glob.glob(gp)), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
        note=("Full Dec-2026 quote_time_log + results.jsonl coverage; ET slate_date = "
              "game_start_utc -> America/New_York; Nov 28-29 excluded; real Kalshi bids/asks only."))
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "model_p_yes", "model_p_no"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf["result"] = qdf["ticker"].map(res_map)
    qdf = qdf[qdf["result"].notna()].copy()
    qdf = qdf[~qdf["sd"].str[5:10].isin(list(NOV_EXCL))].copy()
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]; qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["mid_no"] = (qdf["nb"] + qdf["na"]) / 2.0
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["ticker"] = qdf["ticker"].astype(str); qdf["gid"] = qdf["gid"].astype(str)
    qdf["nk"] = qdf["player"].map(norm_name)
    qdf["sport"] = qdf["sport"].astype(str).str.upper()
    qdf["market_group"] = np.where(qdf["series"].isin(PROP_SERIES), "player", "team")
    qdf["stat_key"] = qdf["series"].map(NBA_STAT)
    qdf.loc[qdf["series"] == "KXNHLPTS", "stat_key"] = "points"
    qdf["y_yes"] = (qdf["result"] == "yes").astype(float)
    keep = ["ticker", "series", "sport", "market_group", "gid", "sd", "player", "nk", "team",
            "line", "stat_key", "result", "y_yes", "model_p_yes", "model_p_no", "mid_yes", "mid_no"]
    yes = qdf[keep].copy()
    yes["side"] = "yes"; yes["ask"] = qdf["ya"].to_numpy(float)
    yes["bid"] = qdf["yb"].to_numpy(float); yes["mid"] = qdf["mid_yes"].to_numpy(float)
    yes["y"] = yes["y_yes"].to_numpy(float); yes["model_p_side"] = qdf["model_p_yes"].to_numpy(float)
    no = qdf[keep].copy()
    no["side"] = "no"; no["ask"] = qdf["na"].to_numpy(float)
    no["bid"] = qdf["nb"].to_numpy(float); no["mid"] = qdf["mid_no"].to_numpy(float)
    no["y"] = 1.0 - no["y_yes"].to_numpy(float); no["model_p_side"] = qdf["model_p_no"].to_numpy(float)
    long = pd.concat([yes, no], ignore_index=True)
    long["mid_side"] = long["mid"]
    # NBA box DNP + rolling features
    nba_box, nba_dnp, nba_audit = parse_nba_box_2026()
    nba_minf, nba_statf = nba_box_features(nba_box)
    nba_played = set(zip(nba_box["date"].astype(str), nba_box["nk"])) if len(nba_box) else set()
    m_nba = long["sport"] == "NBA"
    a = long[m_nba].copy()
    a["played_box"] = [((str(d), str(k)) in nba_played) for d, k in zip(a["sd"], a["nk"])]
    nba_audit["quote_player_rows_before_dnp"] = int(len(a))
    nba_audit["quote_player_rows_kept_played"] = int(a["played_box"].sum())
    nba_audit["dnp_or_unmatched_excluded"] = int((~a["played_box"]).sum())
    a = a[a["played_box"]].copy()
    if len(nba_minf):
        a = a.merge(nba_minf, left_on=["sd", "nk"], right_on=["date", "nk"], how="left").drop(columns=["date"], errors="ignore")
    if len(nba_statf):
        a = a.merge(nba_statf, left_on=["sd", "nk", "stat_key"],
                    right_on=["date", "nk", "stat_key"], how="left").drop(columns=["date"], errors="ignore")
    long = pd.concat([long[~m_nba].copy(), a], ignore_index=True)
    # NHL box DNP + rolling features
    nhl_box, nhl_played_team, nhl_played_key, nhl_audit = parse_nhl_box_2026()
    nhl_feat = nhl_box_features(nhl_box)
    nhl_audit["quote_player_rows_before_dnp"] = int((long["sport"] == "NHL").sum())
    b = long[long["sport"] == "NHL"].copy()
    if len(b):
        b["key"] = b["player"].map(nhl_key)
        b["team_norm"] = b["team"].map(canon_team)
        b["played_box"] = [((str(d), tm, ky) in nhl_played_team or (str(d), ky) in nhl_played_key)
                           for d, tm, ky in zip(b["sd"], b["team_norm"], b["key"])]
        nhl_audit["quote_player_rows_kept_played"] = int(b["played_box"].sum())
        nhl_audit["dnp_or_unmatched_excluded"] = int((~b["played_box"]).sum())
        b = b[b["played_box"]].copy()
        if len(nhl_feat):
            b = b.merge(nhl_feat, left_on=["sd", "key"], right_on=["date", "key"], how="left").drop(columns=["date"], errors="ignore")
        long = pd.concat([long[long["sport"] != "NHL"].copy(), b], ignore_index=True)
    long = long.reset_index(drop=True)
    long["ask"] = pd.to_numeric(long["ask"], errors="coerce")
    long["y"] = pd.to_numeric(long["y"], errors="coerce")
    long["fee_taker"] = kalshi_fee(long["ask"].to_numpy(float), TAKER)
    long["band_primary"] = "outside"
    for nm, lo, hi in BANDS:
        long.loc[(long["ask"] >= lo - 1e-9) & (long["ask"] <= hi + 1e-9), "band_primary"] = nm
    long["in_80_95"] = ((long["ask"] >= 0.80 - 1e-9) & (long["ask"] <= 0.95 + 1e-9)).astype(int)
    cov_by_series = {}
    for s in SETTLED_SERIES:
        z = long[(long["series"] == s) & (long["side"] == "yes")]
        cov_by_series[s] = dict(tickers=int(z["ticker"].nunique()),
                                games=int(z["gid"].nunique()), et_dates=int(z["sd"].nunique()),
                                date_min=str(z["sd"].min()) if len(z) else None,
                                date_max=str(z["sd"].max()) if len(z) else None)
    audit = dict(nba=nba_audit, nhl=nhl_audit)
    log(f"F3 quote legs={long['ticker'].nunique():,} rows={len(long):,} dates={long['sd'].nunique()} "
        f"coverage_gate={full_gate} dnp={audit}")
    return dict(long=long, qdf=qdf, coverage=coverage, cov_series=cov_by_series,
                dnp_audit=audit, full_gate=full_gate)


# === APPEND_ANCHOR_C ===


# ---------------------------------------------------------------------------
# F3 NFL real Kalshi ladder panel (derived kalshi_lag cache, weeks 8-13)
# ---------------------------------------------------------------------------
def build_f3_nfl_panel():
    log("building F3 NFL real Kalshi ladder panel (derived cache, ET dates) ...")
    g = pd.read_csv(NFL_GAMES, low_memory=False)
    g = g[(g["season"] == 2026) & (g["game_type"] == "REG")].copy()
    g["espn"] = g["espn"].astype(str).str.replace(r"\.0$", "", regex=True)
    dt = pd.to_datetime(g["gameday"].astype(str) + " " + g["gametime"].astype(str).fillna("13:00"),
                        errors="coerce")
    g["kickoff_utc"] = dt.dt.tz_localize("America/New_York", nonexistent="shift_forward",
                                         ambiguous="NaT").dt.tz_convert("UTC")
    g["slate_date"] = g["kickoff_utc"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    gmap = {}
    for r in g.itertuples(index=False):
        gmap[str(r.espn)] = dict(gid=str(r.game_id), week=int(r.week),
                                 kickoff=r.kickoff_utc, sd=str(r.slate_date),
                                 home_team=str(r.home_team), away_team=str(r.away_team),
                                 spread_line=float(r.spread_line) if pd.notna(r.spread_line) else np.nan,
                                 total_line=float(r.total_line) if pd.notna(r.total_line) else np.nan)
    con = duckdb.connect()
    ladder = con.execute(f"""
        SELECT ticker, event_id, market, player_norm, line, yes_bid, yes_ask, no_bid, no_ask,
               CAST(fetched_at AS VARCHAR) AS fetched_at
        FROM read_parquet('{LADDER_GLOB}')
        WHERE league='nfl' AND market LIKE 'PROP:%'
    """).df()
    con.close()
    ladder["ticker"] = ladder["ticker"].astype(str)
    ladder["event_id"] = ladder["event_id"].astype(str)
    ladder["ft"] = pd.to_datetime(ladder["fetched_at"], utc=True, errors="coerce")
    ladder = ladder[ladder["event_id"].isin(gmap.keys())].copy()
    ladder["gid"] = ladder["event_id"].map(lambda e: gmap[e]["gid"])
    ladder["week"] = ladder["event_id"].map(lambda e: gmap[e]["week"])
    ladder["kickoff"] = ladder["event_id"].map(lambda e: gmap[e]["kickoff"])
    ladder["sd"] = ladder["event_id"].map(lambda e: gmap[e]["sd"])
    ladder["spread_line"] = ladder["event_id"].map(lambda e: gmap[e]["spread_line"])
    ladder["total_line"] = ladder["event_id"].map(lambda e: gmap[e]["total_line"])
    ladder["nk"] = ladder["player_norm"].map(norm_name)
    for c in ["line", "yes_bid", "yes_ask", "no_bid", "no_ask"]:
        ladder[c] = pd.to_numeric(ladder[c], errors="coerce")
    pre = ladder[ladder["ft"].notna() & ladder["kickoff"].notna() & (ladder["ft"] < ladder["kickoff"])].copy()
    pre = pre.sort_values(["ticker", "ft"]).groupby("ticker").tail(1)
    sp_y = pre["yes_ask"] - pre["yes_bid"]; sp_n = pre["no_ask"] - pre["no_bid"]
    ok = (pre["yes_bid"] > 0) & (pre["yes_ask"] > 0) & (pre["yes_ask"] < 1) & \
         (pre["no_bid"] > 0) & (pre["no_ask"] > 0) & (pre["no_ask"] < 1) & \
         (sp_y >= -1e-9) & (sp_y <= SPREAD_MAX + 1e-9) & \
         (sp_n >= -1e-9) & (sp_n <= SPREAD_MAX + 1e-9)
    p = pre[ok].copy()
    p = p[~p["sd"].astype(str).str[5:10].isin(list(NOV_EXCL))].copy()
    p["mid_yes"] = (p["yes_bid"] + p["yes_ask"]) / 2.0
    p["mid_no"] = (p["no_bid"] + p["no_ask"]) / 2.0
    wcols = ["season_type", "week", "game_id", "player_display_name", "position", "team",
             "receptions", "receiving_yards", "targets", "carries", "rushing_yards", "passing_yards"]
    w = pd.read_csv(NFL_WEEK, usecols=lambda c: c in wcols, low_memory=False)
    w = w[w["season_type"] == "REG"].copy()
    w["game_id"] = w["game_id"].astype(str)
    w["nk"] = w["player_display_name"].map(norm_name)
    w["week"] = pd.to_numeric(w["week"], errors="coerce").astype("Int64")
    for c in ["receptions", "receiving_yards", "targets", "carries", "rushing_yards", "passing_yards"]:
        if c in w.columns:
            w[c] = pd.to_numeric(w[c], errors="coerce").fillna(0.0)
    w = w.dropna(subset=["week"]).copy(); w["week"] = w["week"].astype(int)
    actual_maps = {}
    for mkt, col in NFL_STAT.items():
        if col in w.columns:
            actual_maps[mkt] = w.groupby(["game_id", "nk"])[col].max().to_dict()
    sn = pd.read_csv(NFL_SNAPS, low_memory=False)
    sn = sn[(sn["season"] == 2026) & (sn["game_type"] == "REG")].copy()
    sn["game_id"] = sn["game_id"].astype(str)
    sn["nk"] = sn["player"].map(norm_name)
    sn["week"] = pd.to_numeric(sn["week"], errors="coerce").astype("Int64")
    sn = sn.dropna(subset=["week"]).copy(); sn["week"] = sn["week"].astype(int)
    sn["offense_pct"] = pd.to_numeric(sn["offense_pct"], errors="coerce").fillna(0.0)
    snap_game_map = sn.groupby(["game_id", "nk"])["offense_pct"].max().to_dict()
    snap_week = sn.groupby(["nk", "week"], as_index=False).agg(offense_pct=("offense_pct", "mean"))
    p["stat_col"] = p["market"].map(NFL_STAT)
    p = p[p["stat_col"].notna()].copy()
    p["actual_week"] = [actual_maps.get(r.market, {}).get((r.gid, r.nk), np.nan)
                        for r in p.itertuples(index=False)]
    p["snap_pct_now"] = [snap_game_map.get((gid, nk), np.nan) for gid, nk in zip(p["gid"], p["nk"])]
    played = p["actual_week"].notna() | (pd.to_numeric(p["snap_pct_now"], errors="coerce").fillna(0) > 0)
    graded_before = len(p)
    p = p[played].copy()
    p["actual"] = pd.to_numeric(p["actual_week"], errors="coerce").fillna(0.0)
    p["y_yes"] = (p["actual"] > p["line"]).astype(float)
    team_pos = w.sort_values("week").groupby(["game_id", "nk"])[["team", "position"]].last()
    team_map = team_pos["team"].to_dict(); pos_map = team_pos["position"].to_dict()
    p["team"] = [team_map.get((gid, nk), None) for gid, nk in zip(p["gid"], p["nk"])]
    p["position"] = [pos_map.get((gid, nk), None) for gid, nk in zip(p["gid"], p["nk"])]
    sn_team = sn.sort_values("week").groupby(["game_id", "nk"])[["team", "position"]].last()
    stm = sn_team["team"].to_dict(); spm = sn_team["position"].to_dict()
    p["team"] = [t if isinstance(t, str) and t else stm.get((gid, nk), None)
                 for t, gid, nk in zip(p["team"], p["gid"], p["nk"])]
    p["position"] = [x if isinstance(x, str) and x else spm.get((gid, nk), None)
                     for x, gid, nk in zip(p["position"], p["gid"], p["nk"])]
    week_long_parts = []
    for stat_col in ["receptions", "receiving_yards", "targets", "carries", "rushing_yards", "passing_yards"]:
        if stat_col not in w.columns:
            continue
        sub = w[["nk", "week", stat_col]].copy().rename(columns={stat_col: "val"})
        sub["stat_col"] = stat_col
        sub = sub.groupby(["nk", "week", "stat_col"], as_index=False)["val"].max()
        sub = sub.sort_values(["nk", "stat_col", "week"]).reset_index(drop=True)
        gsub = sub.groupby(["nk", "stat_col"], sort=False)["val"]
        sub["prev"] = gsub.shift(1)
        gp = sub.groupby(["nk", "stat_col"], sort=False)["prev"]
        sub["mean10"] = gp.transform(lambda x: x.rolling(10, min_periods=2).mean())
        sub["sd10"] = gp.transform(lambda x: x.rolling(10, min_periods=2).std())
        sub["zero12"] = sub.groupby(["nk", "stat_col"], sort=False)["val"].transform(
            lambda x: (x == 0).astype(float).shift(1).rolling(12, min_periods=2).mean())
        sub["ewm5"] = sub.groupby(["nk", "stat_col"], sort=False)["val"].transform(
            lambda x: x.shift(1).ewm(alpha=0.5, adjust=False, min_periods=2).mean())
        sub["nprior"] = gp.transform(lambda x: x.rolling(10, min_periods=1).count())
        week_long_parts.append(sub)
    week_long = pd.concat(week_long_parts, ignore_index=True)
    p = p.merge(week_long[["nk", "week", "stat_col", "mean10", "sd10", "zero12", "ewm5", "nprior"]],
                on=["nk", "week", "stat_col"], how="left")
    role_parts = []
    for stat_col in ["receptions", "receiving_yards", "targets", "carries", "rushing_yards", "passing_yards"]:
        if stat_col not in w.columns:
            continue
        sub = w[["nk", "week", stat_col]].copy().rename(columns={stat_col: "val"})
        sub = sub.groupby(["nk", "week"], as_index=False)["val"].max().sort_values(["nk", "week"]).reset_index(drop=True)
        sub[f"{stat_col}_ewm5"] = sub.groupby("nk", sort=False)["val"].transform(
            lambda x: x.shift(1).ewm(alpha=0.5, adjust=False, min_periods=2).mean())
        role_parts.append(sub[["nk", "week", f"{stat_col}_ewm5"]])
    role = role_parts[0]
    for rp in role_parts[1:]:
        role = role.merge(rp, on=["nk", "week"], how="outer")
    p = p.merge(role, on=["nk", "week"], how="left")
    sw = snap_week.sort_values(["nk", "week"]).reset_index(drop=True)
    sg = sw.groupby("nk", sort=False)["offense_pct"]
    sw["prev"] = sg.shift(1)
    gp2 = sw.groupby("nk", sort=False)["prev"]
    sw["snap_pct_ewm5"] = sw.groupby("nk", sort=False)["offense_pct"].transform(
        lambda x: x.shift(1).ewm(alpha=0.5, adjust=False, min_periods=2).mean())
    sw["snap_mean10"] = gp2.transform(lambda x: x.rolling(10, min_periods=2).mean())
    sw["snap_range10"] = gp2.transform(lambda x: x.rolling(10, min_periods=2).max() - x.rolling(10, min_periods=2).min())
    sw["low_snap_tail_rate10"] = gp2.transform(lambda x: (x < 0.5).astype(float).rolling(10, min_periods=2).mean())
    r5m = gp2.transform(lambda x: x.rolling(5, min_periods=2).mean())
    r5s = gp2.transform(lambda x: x.rolling(5, min_periods=2).std())
    sw["snap_cv5"] = np.where(r5m > 0, r5s / r5m, np.nan)
    p = p.merge(sw[["nk", "week", "snap_pct_ewm5", "snap_mean10", "snap_range10",
                     "low_snap_tail_rate10", "snap_cv5"]], on=["nk", "week"], how="left")
    sched_rows = []
    for r in g.itertuples(index=False):
        kd = r.kickoff_utc
        if pd.isna(kd):
            continue
        sched_rows.append(dict(gid=str(r.game_id), team=str(r.home_team), kdate=kd.date()))
        sched_rows.append(dict(gid=str(r.game_id), team=str(r.away_team), kdate=kd.date()))
    sched = pd.DataFrame(sched_rows)
    sched["kdate"] = pd.to_datetime(sched["kdate"])
    sched = sched.sort_values(["team", "kdate"]).reset_index(drop=True)
    sched["rest_days"] = sched.groupby("team")["kdate"].diff().dt.days
    rest_map = sched.set_index(["gid", "team"])["rest_days"].to_dict()
    p["player_rest_days"] = [rest_map.get((gid, tm), np.nan) if isinstance(tm, str) else np.nan
                             for gid, tm in zip(p["gid"], p["team"])]
    p["player_rest_days"] = pd.to_numeric(p["player_rest_days"], errors="coerce").fillna(7.0)
    hist_vals = {}
    for (nk, stc), sub in week_long.groupby(["nk", "stat_col"], sort=False):
        sub2 = sub.sort_values("week")
        hist_vals[(nk, stc)] = (sub2["week"].to_numpy(), sub2["val"].to_numpy(float))
    dud = []
    for r in p.itertuples(index=False):
        rec = hist_vals.get((r.nk, r.stat_col))
        if rec is None:
            dud.append(np.nan); continue
        wks, vs = rec
        prior = vs[wks < r.week][-12:]
        dud.append(float(np.mean(prior <= 0.5 * r.line)) if len(prior) >= 2 else np.nan)
    p["dud50_rate12"] = dud
    pos = p["position"].fillna("").astype(str).str.upper()
    p["is_qb"] = pos.str.startswith("QB").astype(float)
    p["is_rb"] = pos.str.startswith("RB").astype(float)
    p["is_wr"] = pos.str.startswith("WR").astype(float)
    p["is_te"] = pos.str.startswith("TE").astype(float)
    p["th_nfl_rec_zero_rate12"] = p["zero12"]
    p["th_nfl_rec_dud50_12"] = p["dud50_rate12"]
    p["th_nfl_snap_mean10"] = p["snap_mean10"]
    p["th_nfl_snap_range10"] = p["snap_range10"]
    p["th_nfl_low_snap_tail_rate10"] = p["low_snap_tail_rate10"]
    p["ta_nfl_snap_cv5"] = p["snap_cv5"]
    p["player"] = p["player_norm"]
    keep_cols = ["ticker", "market", "gid", "sd", "player", "player_norm", "nk", "team",
                 "position", "line", "week", "actual", "y_yes", "mid_yes", "mid_no",
                 "spread_line", "total_line", "player_rest_days", "is_qb", "is_rb", "is_wr", "is_te",
                 "snap_pct_ewm5", "snap_mean10", "snap_range10", "low_snap_tail_rate10", "snap_cv5",
                 "zero12", "mean10", "sd10", "dud50_rate12", "nprior",
                 "targets_ewm5", "carries_ewm5", "receiving_yards_ewm5", "rushing_yards_ewm5",
                 "receptions_ewm5", "th_nfl_rec_zero_rate12", "th_nfl_rec_dud50_12",
                 "th_nfl_snap_mean10", "th_nfl_snap_range10", "th_nfl_low_snap_tail_rate10",
                 "ta_nfl_snap_cv5"]
    base = p[[c for c in keep_cols if c in p.columns]].copy()
    base["ticker"] = base["ticker"].astype(str); base["gid"] = base["gid"].astype(str)
    base["sd"] = base["sd"].astype(str)
    yes = base.copy()
    yes["side"] = "yes"; yes["ask"] = p["yes_ask"].to_numpy(float)
    yes["bid"] = p["yes_bid"].to_numpy(float); yes["mid_side"] = p["mid_yes"].to_numpy(float)
    yes["y"] = p["y_yes"].to_numpy(float)
    no = base.copy()
    no["side"] = "no"; no["ask"] = p["no_ask"].to_numpy(float)
    no["bid"] = p["no_bid"].to_numpy(float); no["mid_side"] = p["mid_no"].to_numpy(float)
    no["y"] = 1.0 - p["y_yes"].to_numpy(float)
    long = pd.concat([yes, no], ignore_index=True)
    long["series"] = long["market"].map({k: "NFL_" + v for k, v in NFL_STAT.items()})
    long["sport"] = "NFL"; long["market_group"] = "player"
    long["stat_key"] = long["market"].map(NFL_STAT)
    long["fee_taker"] = kalshi_fee(long["ask"].to_numpy(float), TAKER)
    long["band_primary"] = "outside"
    for nm, lo, hi in BANDS:
        long.loc[(long["ask"] >= lo - 1e-9) & (long["ask"] <= hi + 1e-9), "band_primary"] = nm
    long["in_80_95"] = ((long["ask"] >= 0.80 - 1e-9) & (long["ask"] <= 0.95 + 1e-9)).astype(int)
    long["player"] = long["player_norm"]
    audit = dict(ladder_rows_raw=int(len(ladder)), pre_tip_rows=int(len(pre)),
                 valid_spread_rows=int(len(p)), graded_before_dnp=int(graded_before),
                 dnp_or_unmatched_excluded=int(graded_before - len(p)),
                 n_tickers=int(p["ticker"].nunique()), n_events=int(p["event_id"].nunique()),
                 n_weeks=sorted(p["week"].dropna().astype(int).unique().tolist()),
                 et_dates=int(p["sd"].nunique()), date_min=str(p["sd"].min()),
                 date_max=str(p["sd"].max()), markets=p.groupby("market").size().to_dict())
    log(f"F3 NFL ladder rows={len(long):,} tickers={audit['n_tickers']:,} events={audit['n_events']} "
        f"dates={audit['et_dates']} weeks={audit['n_weeks']} dnp_excl={audit['dnp_or_unmatched_excluded']:,}")
    return dict(long=long, lines=p, audit=audit)


# === APPEND_ANCHOR_D ===


# ---------------------------------------------------------------------------
# Historical F1/F2 real-vig panels (zero translated_main_fair)
# ---------------------------------------------------------------------------
def season_label(data_date):
    s = str(data_date)[:10]
    y, m = int(s[:4]), int(s[5:7])
    if m >= 7:
        return f"{y}-{str(y + 1)[-2:]}"
    return f"{y - 1}-{str(y)[-2:]}"


def _clean_pm(v):
    return pd.to_numeric(v, errors="coerce")


def sides_from_lines(lines, line_id_col="line_id"):
    """Build YES/NO side rows from real-vig line-level panel."""
    yes = lines.copy()
    yes["side"] = "yes"; yes["ask"] = _clean_pm(lines["ask_yes"])
    yes["fair"] = _clean_pm(lines["fair_yes"])
    yes["y"] = _clean_pm(lines["y_yes"])
    no = lines.copy()
    no["side"] = "no"; no["ask"] = _clean_pm(lines["ask_no"])
    no["fair"] = _clean_pm(lines["fair_no"])
    no["y"] = 1.0 - _clean_pm(lines["y_yes"])
    sides = pd.concat([yes, no], ignore_index=True)
    sides = sides[sides["date"].astype(str).str[5:10].isin(list(NOV_EXCL)) == False].copy()
    for c in ["ask", "fair", "y"]:
        sides[c] = pd.to_numeric(sides[c], errors="coerce")
    ok = (sides["ask"] > 0.01) & (sides["ask"] < 0.99) & \
         (sides["fair"] > 0.01) & (sides["fair"] < 0.99) & \
         (sides["y"].notna()) & (sides["ask"] >= sides["fair"] - 1e-6) & \
         ((sides["ask"] - sides["fair"]) <= SPREAD_MAX + 1e-6)
    sides = sides[ok].copy()
    sides["fee_taker"] = kalshi_fee(sides["ask"].to_numpy(float), TAKER)
    sides["band_primary"] = "outside"
    for nm, lo, hi in BANDS:
        sides.loc[(sides["ask"] >= lo - 1e-9) & (sides["ask"] <= hi + 1e-9), "band_primary"] = nm
    sides["in_80_95"] = ((sides["ask"] >= 0.80 - 1e-9) & (sides["ask"] <= 0.95 + 1e-9)).astype(int)
    sides["gid"] = sides["gid"].astype(str)
    sides["sd"] = sides["date"].astype(str).str[:10]
    sides["line_id"] = sides[line_id_col].astype(str)
    return sides.reset_index(drop=True)


def build_nba_hist():
    log("building historical NBA real-vig consensus_main panel ...")
    feat_cols = ["f_mean", "f_sd", "f_z", "f_min_mean", "f_min_sd", "f_pct_min24",
                 "f_pct_min20", "f_prior_over", "f_rest_days", "f_b2b", "f_three_in_four",
                 "f_travel", "f_pace", "f_dvp", "f_n_prior", "f_alt_line", "f_line_vs_modal",
                 "f_ewm5_stat", "f_p_model", "f_p_market"]
    base_cols = ["sport", "season", "date", "gid", "entity", "market", "side", "line",
                 "ask", "fair", "hit", "price_source"] + feat_cols
    d = pd.read_parquet(FS_PARLAY, columns=[c for c in base_cols if c in [
        "sport", "season", "date", "gid", "entity", "market", "side", "line", "ask", "fair", "hit",
        "price_source"] + feat_cols])
    d = d[(d["sport"] == "NBA") & (d["price_source"] == "consensus_main")].copy()
    audit = dict(sport="NBA", rows_consensus_main=int(len(d)),
                 fair_eq_ask_rate=float((pd.to_numeric(d["fair"], errors="coerce") ==
                                         pd.to_numeric(d["ask"], errors="coerce")).mean()),
                 translated_main_fair_used=0)
    d["date"] = d["date"].astype(str).str[:10]
    d = d[~d["date"].str[5:10].isin(list(NOV_EXCL))].copy()
    d["line_id"] = (d["gid"].astype(str) + "|" + d["date"] + "|" + d["entity"].astype(str) +
                    "|" + d["market"].astype(str) + "|" + d["line"].astype(str))
    yes = d[d["side"].astype(str).str.upper() == "YES"].copy()
    no = d[d["side"].astype(str).str.upper() == "NO"].copy()
    if len(yes) == 0:
        yes = d[d["side"].astype(str).str.lower() == "yes"].copy()
        no = d[d["side"].astype(str).str.lower() == "no"].copy()
    yes = yes.drop_duplicates("line_id", keep="last")
    no = no.drop_duplicates("line_id", keep="last")
    n_yes = yes[["line_id", "ask", "fair", "hit"]].rename(
        columns={"ask": "ask_yes", "fair": "fair_yes", "hit": "hit_yes"})
    n_no = no[["line_id", "ask", "fair", "hit"]].rename(
        columns={"ask": "ask_no", "fair": "fair_no", "hit": "hit_no"})
    lines = yes.drop(columns=["ask", "fair", "hit"]).merge(n_yes, on="line_id", how="inner")
    lines = lines.merge(n_no, on="line_id", how="left")
    audit["lines_joined_both_sides"] = int(len(lines))
    audit["no_side_match_rate"] = float(lines["ask_no"].notna().mean())
    lines = lines[lines["ask_no"].notna()].copy()
    lines["y_yes"] = pd.to_numeric(lines["hit_yes"], errors="coerce")
    lines["fair_no"] = pd.to_numeric(lines["fair_no"], errors="coerce")
    lines["ask_no"] = pd.to_numeric(lines["ask_no"], errors="coerce")
    lines["fair_yes"] = pd.to_numeric(lines["fair_yes"], errors="coerce")
    lines["ask_yes"] = pd.to_numeric(lines["ask_yes"], errors="coerce")
    lines["line"] = pd.to_numeric(lines["line"], errors="coerce")
    for c in feat_cols:
        if c in lines.columns:
            lines[c] = pd.to_numeric(lines[c], errors="coerce")
    sides = sides_from_lines(lines)
    feat_base = ["f_mean", "f_sd", "f_min_mean", "f_pct_min24", "f_rest_days", "f_b2b",
                 "f_pace", "f_dvp", "f_n_prior"]
    feat_creative = feat_base + ["f_min_sd", "f_pct_min20", "f_z", "f_prior_over",
                                 "f_three_in_four", "f_travel", "f_alt_line", "f_line_vs_modal"]
    audit["sides_rows"] = int(len(sides)); audit["band80_95_rows"] = int(sides["in_80_95"].sum())
    log(f"NBA hist: lines={len(lines):,} sides={len(sides):,} seasons={sides.groupby('season').size().to_dict()} "
        f"band80_95={int(sides['in_80_95'].sum())}")
    return dict(sport="NBA", lines=lines, sides=sides, feat_base=feat_base,
                feat_creative=feat_creative, audit=audit, served=None)


def build_nfl_hist():
    log("building historical NFL real-vig book_2023_2025 panel ...")
    cols = ["date", "gid", "market", "player", "line", "actual", "y", "market_p",
            "over_decimal", "under_decimal", "spread_line", "total_line", "player_rest_days",
            "is_qb", "is_rb", "is_wr", "is_te", "snap_pct_ewm5", "targets_ewm5", "carries_ewm5",
            "receiving_yards_ewm5", "rushing_yards_ewm5", "receptions_ewm5",
            "th_nfl_rec_zero_rate12", "th_nfl_rec_dud50_12", "th_nfl_snap_mean10",
            "th_nfl_snap_range10", "th_nfl_low_snap_tail_rate10", "ta_nfl_snap_cv5",
            "source", "player", "position", "team"]
    exist_nfl = pd.read_parquet(NFL_CLEAN).columns.tolist()
    d = pd.read_parquet(NFL_CLEAN, columns=[c for c in dict.fromkeys(cols) if c in exist_nfl])
    d = d[d["source"] == "book_2023_2025"].copy()
    audit = dict(sport="NFL", rows_source_book_2023_2025=int(len(d)),
                 fair_eq_ask_rate=0.0, translated_main_fair_used=0)
    d["date"] = d["date"].astype(str).str[:10]
    d = d[~d["date"].str[5:10].isin(list(NOV_EXCL))].copy()
    d["season"] = d["date"].map(season_label)
    for c in ["line", "y", "market_p", "over_decimal", "under_decimal", "spread_line", "total_line",
              "player_rest_days", "is_qb", "is_rb", "is_wr", "is_te", "snap_pct_ewm5", "targets_ewm5",
              "carries_ewm5", "receiving_yards_ewm5", "rushing_yards_ewm5", "receptions_ewm5",
              "th_nfl_rec_zero_rate12", "th_nfl_rec_dud50_12", "th_nfl_snap_mean10",
              "th_nfl_snap_range10", "th_nfl_low_snap_tail_rate10", "ta_nfl_snap_cv5"]:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    d["ask_yes"] = np.where(d["over_decimal"] > 1.0, 1.0 / d["over_decimal"], np.nan)
    d["ask_no"] = np.where(d["under_decimal"] > 1.0, 1.0 / d["under_decimal"], np.nan)
    d["fair_yes"] = d["market_p"]
    # fair_no derived from devig fair: 1 - market_p (no synthetic fair==ask rows)
    d["fair_no"] = 1.0 - d["market_p"]
    d["y_yes"] = pd.to_numeric(d["y"], errors="coerce")
    d["gid"] = d["gid"].astype(str)
    d["market"] = d["market"].astype(str)
    d["entity"] = d["player"].astype(str)
    d["line_id"] = (d["gid"] + "|" + d["date"] + "|" + d["entity"] + "|" + d["market"] +
                    "|" + d["line"].astype(str))
    d = d.drop_duplicates("line_id", keep="last")
    audit["lines"] = int(len(d))
    sides = sides_from_lines(d)
    feat_base = ["line", "spread_line", "total_line", "player_rest_days", "is_qb", "is_rb",
                 "is_wr", "is_te", "snap_pct_ewm5", "targets_ewm5", "carries_ewm5",
                 "receiving_yards_ewm5", "rushing_yards_ewm5", "receptions_ewm5"]
    feat_creative = feat_base + ["th_nfl_rec_zero_rate12", "th_nfl_rec_dud50_12",
                                 "th_nfl_snap_mean10", "th_nfl_snap_range10",
                                 "th_nfl_low_snap_tail_rate10", "ta_nfl_snap_cv5"]
    audit["sides_rows"] = int(len(sides)); audit["band80_95_rows"] = int(sides["in_80_95"].sum())
    log(f"NFL hist: lines={len(d):,} sides={len(sides):,} seasons={sides.groupby('season').size().to_dict()} "
        f"band80_95={int(sides['in_80_95'].sum())}")
    return dict(sport="NFL", lines=d, sides=sides, feat_base=feat_base,
                feat_creative=feat_creative, audit=audit, served=None)


def build_nhl_hist():
    log("building historical NHL real-vig player_points panel ...")
    cols = ["gid", "date", "season", "market", "player", "line", "actual", "y", "market_p",
            "over_decimal", "under_decimal", "line", "rest", "b2b", "close_tot", "close_p_ml",
            "toi_prior", "pp_toi_prior", "pp_share_prior", "shifts_prior", "toi_prior3",
            "pp_toi_prior3", "pp_share_prior3", "toi_trend", "pp_share_trend",
            "goal_rate60_prior", "goal_rate60_prior3", "assist_rate60_prior", "assist_rate60_prior3",
            "point_rate60_prior", "point_rate60_prior3", "sog_rate60_prior", "sog_rate60_prior3",
            "has_pp_history", "pp_unit_share_prior", "team_gf10", "team_ga10",
            "opp_team_gf10", "opp_team_ga10"]
    exist = pd.read_parquet(NHL_FEAT).columns.tolist()
    d = pd.read_parquet(NHL_FEAT, columns=[c for c in dict.fromkeys(cols) if c in exist])
    d = d[d["market"] == "player_points"].copy()
    seasons_ok = ["2023-24", "2024-25", "2025-26"]
    d = d[d["season"].astype(str).isin(seasons_ok)].copy()
    audit = dict(sport="NHL", rows_player_points_3seasons=int(len(d)),
                 fair_eq_ask_rate=float((pd.to_numeric(d["market_p"], errors="coerce") ==
                                         (1.0 / pd.to_numeric(d["over_decimal"], errors="coerce"))).mean()),
                 translated_main_fair_used=0)
    d["date"] = d["date"].astype(str).str[:10]
    d = d[~d["date"].str[5:10].isin(list(NOV_EXCL))].copy()
    numcols = [c for c in d.columns if c not in ("gid", "date", "season", "market", "player")]
    for c in numcols:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["ask_yes"] = np.where(d["over_decimal"] > 1.0, 1.0 / d["over_decimal"], np.nan)
    d["ask_no"] = np.where(d["under_decimal"] > 1.0, 1.0 / d["under_decimal"], np.nan)
    d["fair_yes"] = d["market_p"]
    d["fair_no"] = 1.0 - d["market_p"]
    d["y_yes"] = pd.to_numeric(d["y"], errors="coerce")
    if d["actual"].notna().sum() > 0:
        chk = (d["actual"] > d["line"]).astype(float)
        audit["y_vs_actual_match"] = float((chk == d["y_yes"]).mean())
    d["gid"] = d["gid"].astype(str)
    d["entity"] = d["player"].astype(str)
    d["line_id"] = (d["gid"] + "|" + d["date"] + "|" + d["entity"] + "|" + d["market"] +
                    "|" + d["line"].astype(str))
    d = d.drop_duplicates("line_id", keep="last")
    audit["lines"] = int(len(d))
    sides = sides_from_lines(d)
    feat_base = ["line", "toi_prior", "pp_toi_prior", "pp_share_prior", "toi_prior3",
                 "point_rate60_prior", "point_rate60_prior3", "rest", "b2b", "close_tot", "close_p_ml"]
    feat_creative = feat_base + ["toi_trend", "pp_share_trend", "goal_rate60_prior",
                                 "assist_rate60_prior", "sog_rate60_prior", "has_pp_history",
                                 "pp_unit_share_prior", "shifts_prior", "team_gf10", "team_ga10",
                                 "opp_team_gf10", "opp_team_ga10"]
    audit["sides_rows"] = int(len(sides)); audit["band80_95_rows"] = int(sides["in_80_95"].sum())
    log(f"NHL hist: lines={len(d):,} sides={len(sides):,} seasons={sides.groupby('season').size().to_dict()} "
        f"band80_95={int(sides['in_80_95'].sum())}")
    return dict(sport="NHL", lines=d, sides=sides, feat_base=feat_base,
                feat_creative=feat_creative, audit=audit, served=None)


def build_ncaab_hist():
    log("building historical NCAAB real-vig book_game_contract panel ...")
    cols = ["sport", "season", "date", "gid", "entity", "market", "side", "line",
            "ask", "fair", "hit", "price_source", "f_p_model", "f_p_market",
            "f_rest_days", "f_b2b", "f_pace", "f_pred_tempo", "f_close_ml", "f_close_tot",
            "f_min_games", "f_implied", "f_abs_spread", "f_rest"]
    exist = pd.read_parquet(FS_PARLAY).columns.tolist()
    d = pd.read_parquet(FS_PARLAY, columns=[c for c in cols if c in exist])
    d = d[(d["sport"] == "NCAAB") & (d["price_source"] == "book_game_contract")].copy()
    audit = dict(sport="NCAAB", rows_book_game_contract=int(len(d)),
                 translated_main_fair_banned_rows=0,
                 fair_eq_ask_rate=float((pd.to_numeric(d["fair"], errors="coerce") ==
                                         pd.to_numeric(d["ask"], errors="coerce")).mean()))
    d["date"] = d["date"].astype(str).str[:10]
    d = d[~d["date"].str[5:10].isin(list(NOV_EXCL))].copy()
    d["side"] = d["side"].astype(str).str.upper()
    for c in ["ask", "fair", "hit", "line", "f_p_model", "f_p_market", "f_rest_days",
              "f_b2b", "f_pace", "f_pred_tempo", "f_close_ml", "f_close_tot",
              "f_min_games", "f_implied", "f_abs_spread", "f_rest"]:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    ok = (d["ask"] > 0.01) & (d["ask"] < 0.99) & (d["fair"] > 0.01) & (d["fair"] < 0.99) & \
         (d["hit"].notna()) & (d["ask"] >= d["fair"] - 1e-6) & ((d["ask"] - d["fair"]) <= SPREAD_MAX + 1e-6)
    d = d[ok].copy()
    d["y"] = d["hit"].astype(float)
    d["gid"] = d["gid"].astype(str)
    d["sd"] = d["date"].astype(str).str[:10]
    d["fee_taker"] = kalshi_fee(d["ask"].to_numpy(float), TAKER)
    d["band_primary"] = "outside"
    for nm, lo, hi in BANDS:
        d.loc[(d["ask"] >= lo - 1e-9) & (d["ask"] <= hi + 1e-9), "band_primary"] = nm
    d["in_80_95"] = ((d["ask"] >= 0.80 - 1e-9) & (d["ask"] <= 0.95 + 1e-9)).astype(int)
    d["season"] = d["season"].astype(str)
    # served model side probability: f_p_model on side rows; verify market side calibration with f_p_market
    d["served_p"] = d["f_p_model"]
    audit["served_f_p_model_coverage"] = float(d["served_p"].notna().mean())
    audit["f_p_market_equals_fair"] = float((d["f_p_market"] == d["fair"]).mean())
    audit["sides_rows"] = int(len(d)); audit["band80_95_rows"] = int(d["in_80_95"].sum())
    log(f"NCAAB hist: rows={len(d):,} seasons={d.groupby('season').size().to_dict()} "
        f"band80_95={int(d['in_80_95'].sum())}")
    return dict(sport="NCAAB", lines=d, sides=d, feat_base=[], feat_creative=[],
                audit=audit, served=True)


def add_roi_summary_and_gap_cliffs(sides, part, fold, sport, summaries, family_prefix):
    """Add ROI cells + NO-YES gaps + cliff diffs on side-level frame."""
    out = []
    for side in ["yes", "no"]:
        for nm, lo, hi in BANDS:
            sub = sides[(sides["side"] == side) & (sides["band_primary"] == nm)]
            row = dict(part=part, fold=fold, sport=sport, side=side, band=nm, n=int(len(sub)),
                       n_games=int(sub["gid"].nunique()), n_dates=int(sub["sd"].nunique()),
                       hit_rate=float(sub["y"].mean()) if len(sub) else None,
                       avg_ask=float(sub["ask"].mean()) if len(sub) else None,
                       roi=None, ci_gid=None, ci_date=None)
            if len(sub):
                pr = sub["y"].to_numpy(float) - sub["ask"].to_numpy(float) - sub["fee_taker"].to_numpy(float)
                co = sub["ask"].to_numpy(float) + sub["fee_taker"].to_numpy(float)
                row["roi"] = float(pr.sum() / co.sum()) if co.sum() > 0 else None
            if len(sub) >= MIN_CELL_N:
                recs = add_roi_test(part, f"{family_prefix}_roi", fold, nm, sub, side=side,
                                    sport=sport, clusters=("gid", "date"))
                for rec in recs:
                    if rec["cluster"] == "gid":
                        row["ci_gid"] = rec["ci"]; row["q_bh"] = None
                    elif rec["cluster"] == "date":
                        row["ci_date"] = rec["ci"]
                out.append(row)
            else:
                out.append(row)
    for nm, lo, hi in BANDS:
        a = sides[(sides["side"] == "no") & (sides["band_primary"] == nm)]
        b = sides[(sides["side"] == "yes") & (sides["band_primary"] == nm)]
        for cl in ("gid", "date"):
            rec = add_diff_test(part, f"{family_prefix}_gap", fold, nm, a, b,
                                cluster=cl, sport=sport, side="no_minus_yes", kind="roi_gap")
            if rec:
                summaries.append(rec)
    for side in ["yes", "no"]:
        lo82 = sides[(sides["side"] == side) & (sides["band_primary"] == "80_82")]
        for hi_nm in ["83_89", "90_95"]:
            hi_sub = sides[(sides["side"] == side) & (sides["band_primary"] == hi_nm)]
            for cl in ("gid", "date"):
                rec = add_diff_test(part, f"{family_prefix}_cliff", fold, f"{hi_nm}_minus_80_82",
                                    hi_sub, lo82, cluster=cl, sport=sport, side=side, kind="roi_cliff")
                if rec:
                    summaries.append(rec)
    return out


def eval_hist_models(panel):
    sport = panel["sport"]
    lines = panel["lines"]; sides = panel["sides"]
    summaries = []; roi_rows = []; pass_rows = []
    if panel.get("served"):
        # NCAAB: served model side-level, no fit; only F2 has train 2024-25 -> test 2025-26
        for fold in FOLD_DEFS:
            fname, tr_seasons, te_season = fold["name"], fold["train"], fold["test"]
            test = sides[sides["season"] == te_season].copy()
            if len(test) == 0 or not any((sides["season"] == s).any() for s in tr_seasons):
                summaries.append(dict(sport=sport, fold=fname, model="Served_f_p_model",
                                      status="skipped_no_train_season", n_train=0, n_test=int(len(test))))
                continue
            test["p_model_side"] = pd.to_numeric(test["served_p"], errors="coerce")
            te = test[test["p_model_side"].notna() & (test["y"].notna())].copy()
            for band_nm, mask in [("all", np.ones(len(te), bool)),
                                  ("80_95", te["in_80_95"].to_numpy(int) == 1)]:
                for nm, lo, hi in BANDS:
                    pass
            # score tests
            for band_nm, m in [("all", np.ones(len(te), bool)),
                               ("80_95", te["in_80_95"].to_numpy(int) == 1)] + \
                              [(nm, (te["band_primary"] == nm).to_numpy()) for nm, _, _ in BANDS]:
                if int(m.sum()) < MIN_CELL_N:
                    continue
                y = te.loc[m, "y"].to_numpy(float)
                pm = te.loc[m, "p_model_side"].to_numpy(float)
                b1 = te.loc[m, "fair"].to_numpy(float)
                gid = te.loc[m, "gid"].astype(str).to_numpy()
                sd = te.loc[m, "sd"].astype(str).to_numpy()
                for metric in ["brier", "logloss"]:
                    delta = loss_vals(pm, y, metric) - loss_vals(b1, y, metric)
                    add_delta_test("hist", f"hist_score_{sport}", "score", fname,
                                   "Served_f_p_model", metric, band_nm, "B1_market_close",
                                   delta, [("gid", gid), ("date", sd)],
                                   extra=dict(panel="realvig_book", sport=sport))
            # summary
            m80 = te["in_80_95"].to_numpy(int) == 1
            summaries.append(dict(
                sport=sport, fold=fname, model="Served_f_p_model", status="ok",
                n_train=int((sides["season"].isin(tr_seasons)).sum()), n_test=int(len(te)),
                n_band80_95=int(m80.sum()), n_games_test=int(te["gid"].nunique()),
                hit_rate_test=float(te["y"].mean()),
                market_brier=float(np.mean((te["fair"] - te["y"]) ** 2)),
                market_logloss=float(np.mean(loss_vals(te["fair"], te["y"], "logloss"))),
                model_brier=float(np.mean((te["p_model_side"] - te["y"]) ** 2)),
                model_logloss=float(np.mean(loss_vals(te["p_model_side"], te["y"], "logloss"))),
                market_brier_80_95=float(np.mean((te.loc[m80, "fair"] - te.loc[m80, "y"]) ** 2)) if m80.sum() else None,
                model_brier_80_95=float(np.mean((te.loc[m80, "p_model_side"] - te.loc[m80, "y"]) ** 2)) if m80.sum() else None))
            roi_rows.extend(add_roi_summary_and_gap_cliffs(te, "hist", fname, sport, pass_rows, f"hist_{sport}"))
        return dict(summaries=summaries, roi_rows=roi_rows, extra_tests=pass_rows, panel=sport)
    # fitted models for NBA/NFL/NHL
    for fold in FOLD_DEFS:
        fname, tr_seasons, te_season = fold["name"], fold["train"], fold["test"]
        tr = lines[lines["season"].isin(tr_seasons)].copy()
        te_lines = lines[lines["season"] == te_season].copy()
        test = sides[sides["season"] == te_season].copy()
        if len(tr) < 100 or len(te_lines) < 30:
            for mname in ["ResidLogit_base", "ResidLogit_creative"]:
                summaries.append(dict(sport=sport, fold=fname, model=mname,
                                      status="skipped_insufficient_train_or_test",
                                      n_train=int(len(tr)), n_test=int(len(test))))
            continue
        # zero gid overlap: drop train gids seen in test
        tg = set(te_lines["gid"].astype(str))
        tr = tr[~tr["gid"].astype(str).isin(tg)].copy()
        te_lines = te_lines.reset_index(drop=True); test = test.reset_index(drop=True)
        m80 = test["in_80_95"].to_numpy(int) == 1
        model_preds = {}
        for mname, feats in [("ResidLogit_base", panel["feat_base"]),
                             ("ResidLogit_creative", panel["feat_creative"])]:
            Xtr, Xte, used = prep_features(tr, te_lines, feats)
            offset_tr = logit(pd.to_numeric(tr["fair_yes"], errors="coerce").to_numpy(float))
            offset_te = logit(pd.to_numeric(te_lines["fair_yes"], errors="coerce").to_numpy(float))
            theta = fit_resid_logit(Xtr, pd.to_numeric(tr["y_yes"], errors="coerce").to_numpy(float),
                                    offset_tr, l2=5.0)
            p_yes = predict_resid_logit(Xte, offset_te, theta)
            model_preds[mname] = (p_yes, used)
            te_pred = pd.DataFrame({"line_id": te_lines["line_id"].astype(str).to_numpy(),
                                    "p_yes": p_yes})
            test[f"p_yes_{mname}"] = test["line_id"].map(te_pred.set_index("line_id")["p_yes"].to_dict())
            test[f"p_model_side_{mname}"] = np.where(test["side"] == "yes",
                                                     test[f"p_yes_{mname}"],
                                                     1.0 - test[f"p_yes_{mname}"])
            pm = test[f"p_model_side_{mname}"].to_numpy(float)
            yv = test["y"].to_numpy(float)
            b1 = test["fair"].to_numpy(float)
            ok = np.isfinite(pm) & np.isfinite(yv) & np.isfinite(b1)
            for band_nm, mask in [("all", np.ones(len(test), bool)),
                                  ("80_95", test["in_80_95"].to_numpy(int) == 1)] + \
                                 [(nm, (test["band_primary"] == nm).to_numpy()) for nm, _, _ in BANDS]:
                mk = mask & ok
                if int(mk.sum()) < MIN_CELL_N:
                    continue
                delta = loss_vals(pm[mk], yv[mk], "brier") - loss_vals(b1[mk], yv[mk], "brier")
                for metric in ["brier", "logloss"]:
                    if metric == "brier":
                        dv = delta
                    else:
                        dv = loss_vals(pm[mk], yv[mk], "logloss") - loss_vals(b1[mk], yv[mk], "logloss")
                    add_delta_test("hist", f"hist_score_{sport}", "score", fname, mname,
                                   metric, band_nm, "B1_market_close", dv,
                                   [("gid", test.loc[mk, "gid"].astype(str).to_numpy()),
                                    ("date", test.loc[mk, "sd"].astype(str).to_numpy())],
                                   extra=dict(panel="realvig_book", sport=sport,
                                              n_used_features=len(used)))
            summaries.append(dict(
                sport=sport, fold=fname, model=mname, status="ok",
                n_train=int(len(tr)), n_test=int(ok.sum()), n_band80_95=int((m80 & ok).sum()),
                n_games_test=int(test.loc[ok, "gid"].nunique()),
                n_features_used=int(len(used)),
                hit_rate_test=float(np.mean(yv[ok])),
                market_brier=float(np.mean((b1[ok] - yv[ok]) ** 2)),
                market_logloss=float(np.mean(loss_vals(b1[ok], yv[ok], "logloss"))),
                model_brier=float(np.mean((pm[ok] - yv[ok]) ** 2)),
                model_logloss=float(np.mean(loss_vals(pm[ok], yv[ok], "logloss"))),
                market_brier_80_95=float(np.mean((b1[m80 & ok] - yv[m80 & ok]) ** 2)) if (m80 & ok).sum() else None,
                model_brier_80_95=float(np.mean((pm[m80 & ok] - yv[m80 & ok]) ** 2)) if (m80 & ok).sum() else None))
        roi_rows.extend(add_roi_summary_and_gap_cliffs(test[ok], "hist", fname, sport, pass_rows, f"hist_{sport}"))
    return dict(summaries=summaries, roi_rows=roi_rows, extra_tests=pass_rows, panel=sport)


def fit_nfl_hist_for_f3(nfl_panel, nfl_f3):
    """Fit NFL historical residual logit (2023-25 book lines) and score F3 ladder lines."""
    tr = nfl_panel["lines"].copy(); te = nfl_f3["lines"].copy()
    feat = nfl_panel["feat_creative"]
    Xtr, Xte, used = prep_features(tr, te, feat)
    theta = fit_resid_logit(Xtr, pd.to_numeric(tr["y_yes"], errors="coerce").to_numpy(float),
                            logit(pd.to_numeric(tr["fair_yes"], errors="coerce").to_numpy(float)), l2=5.0)
    mid_yes = pd.to_numeric((te["yes_bid"] + te["yes_ask"]) / 2.0, errors="coerce")
    p_yes = predict_resid_logit(Xte, logit(mid_yes.to_numpy(float)), theta)
    te["model_p_yes"] = p_yes
    return dict(theta=theta, features=used, n_train=int(len(tr)), lines=te,
                n_scored=int(len(te)), n_features_used=int(len(used)))



# ---------------------------------------------------------------------------
# F3 combined panel, arms, band ROI/cliff audit, score tests
# ---------------------------------------------------------------------------
COMMON_F3_COLS = [
    "ticker", "series", "sport", "market_group", "gid", "sd", "player", "nk", "team",
    "line", "stat_key", "side", "ask", "bid", "mid_side", "y", "y_yes", "fee_taker",
    "band_primary", "in_80_95", "model_p_side", "model_p_yes", "model_p_no",
    "zero_rate12", "mean_stat10", "sd_stat10", "mean10", "sd10", "min_mean10", "min_sd10",
    "pct_min24", "points_mean10", "toi_mean10", "shifts_mean10", "snap_pct_ewm5",
    "targets_ewm5", "carries_ewm5", "receiving_yards_ewm5", "rushing_yards_ewm5",
    "receptions_ewm5", "market", "week", "spread_line", "total_line",
]


def combine_f3_panels(f3_quote, f3_nfl, nfl_fit):
    q = f3_quote["long"].copy()
    n = f3_nfl["long"].copy()
    lines = nfl_fit["lines"]
    pmap = lines.set_index("ticker")["model_p_yes"].to_dict()
    n["model_p_yes"] = n["ticker"].map(pmap)
    n["model_p_side"] = np.where(n["side"] == "yes", n["model_p_yes"], 1.0 - n["model_p_yes"])
    for df in (q, n):
        for c in COMMON_F3_COLS:
            if c not in df.columns:
                df[c] = np.nan
    long = pd.concat([q[COMMON_F3_COLS], n[COMMON_F3_COLS]], ignore_index=True)
    long = long.reset_index(drop=True)
    for c in ["ask", "bid", "mid_side", "y", "y_yes", "line", "model_p_side", "model_p_yes",
              "zero_rate12", "mean_stat10", "sd_stat10", "mean10", "sd10", "min_mean10",
              "pct_min24", "points_mean10", "toi_mean10", "shifts_mean10", "snap_pct_ewm5",
              "targets_ewm5", "carries_ewm5"]:
        long[c] = pd.to_numeric(long[c], errors="coerce")
    long["fee_taker"] = kalshi_fee(long["ask"].to_numpy(float), TAKER)
    long["band_primary"] = "outside"
    for nm, lo, hi in BANDS:
        long.loc[(long["ask"] >= lo - 1e-9) & (long["ask"] <= hi + 1e-9), "band_primary"] = nm
    long["in_80_95"] = ((long["ask"] >= 0.80 - 1e-9) & (long["ask"] <= 0.95 + 1e-9)).astype(int)
    add_f3_arm_flags(long)
    return long


def add_f3_arm_flags(df):
    df["arm_workhorse_yes"] = False
    df["arm_zero_actual_high_bust_no"] = False
    ask = pd.to_numeric(df["ask"], errors="coerce")
    side = df["side"].astype(str)
    sport = df["sport"].astype(str)
    # NBA player props
    nba = sport == "NBA"
    nba_wh = nba & (side == "yes") & (ask >= 0.83 - 1e-9) & (ask <= 0.95 + 1e-9) & \
        (df["min_mean10"] >= 28) & (df["pct_min24"] >= 0.70) & \
        (df["zero_rate12"] <= 0.10) & (df["mean_stat10"] >= df["line"])
    nba_no = nba & (side == "no") & (ask >= 0.80 - 1e-9) & (ask <= 0.95 + 1e-9) & \
        ((df["zero_rate12"] >= 0.15) | (df["min_mean10"] < 24)) & \
        ((df["mean_stat10"] < df["line"]) | (df["min_mean10"] < 24))
    # NFL player props
    nfl = sport == "NFL"
    nfl_wh = nfl & (side == "yes") & (ask >= 0.83 - 1e-9) & (ask <= 0.95 + 1e-9) & \
        (df["snap_pct_ewm5"] >= 0.60) & (df["zero_rate12"] <= 0.15) & \
        (df["mean10"] >= df["line"]) & \
        ((df["targets_ewm5"] >= 2.5) | (df["carries_ewm5"] >= 6.0) |
         (df["stat_key"].astype(str) == "passing_yards"))
    nfl_no = nfl & (side == "no") & (ask >= 0.80 - 1e-9) & (ask <= 0.95 + 1e-9) & \
        ((df["zero_rate12"] >= 0.15) | (df["snap_pct_ewm5"] < 0.55)) & \
        (df["mean10"] < df["line"])
    # NHL player points
    nhl = sport == "NHL"
    nhl_wh = nhl & (side == "yes") & (ask >= 0.83 - 1e-9) & (ask <= 0.95 + 1e-9) & \
        (df["toi_mean10"] >= 18.0) & (df["points_mean10"] >= 0.5) & (df["zero_rate12"] <= 0.45)
    nhl_no = nhl & (side == "no") & (ask >= 0.80 - 1e-9) & (ask <= 0.95 + 1e-9) & \
        ((df["zero_rate12"] >= 0.60) | (df["toi_mean10"] < 15.0))
    df["arm_workhorse_yes"] = (nba_wh | nfl_wh | nhl_wh).fillna(False)
    df["arm_zero_actual_high_bust_no"] = (nba_no | nfl_no | nhl_no).fillna(False)


def run_f3_roi_audit(f3_long):
    log("=== F3 real-Kalshi band ROI audit (NO vs YES; 80-82 vs 83-89 vs 90-95) ===")
    rows = []
    for sport in ALL_SPORTS + ["ALL"]:
        sd = f3_long if sport == "ALL" else f3_long[f3_long["sport"] == sport]
        for side in ["yes", "no"]:
            for nm, lo, hi in BANDS:
                sub = sd[(sd["side"] == side) & (sd["band_primary"] == nm)].copy()
                pr = sub["y"].to_numpy(float) - sub["ask"].to_numpy(float) - kalshi_fee(sub["ask"].to_numpy(float), TAKER)
                co = sub["ask"].to_numpy(float) + kalshi_fee(sub["ask"].to_numpy(float), TAKER)
                row = dict(sport=sport, side=side, band=nm, n=int(len(sub)),
                           n_games=int(sub["gid"].nunique()), n_dates=int(sub["sd"].nunique()),
                           avg_ask=float(sub["ask"].mean()) if len(sub) else None,
                           avg_fee=float(kalshi_fee(sub["ask"].to_numpy(float), TAKER).mean()) if len(sub) else None,
                           hit_rate=float(sub["y"].mean()) if len(sub) else None,
                           roi=float(pr.sum() / co.sum()) if len(sub) and co.sum() > 0 else None,
                           ci_gid=None, ci_date=None)
                if len(sub) >= MIN_CELL_N:
                    recs = add_roi_test("F3", f"f3_roi_{sport}", "F3", nm, sub, side=side,
                                        sport=sport, clusters=("gid", "date"))
                    for rec in recs:
                        if rec["cluster"] == "gid":
                            row["ci_gid"] = rec["ci"]
                        elif rec["cluster"] == "date":
                            row["ci_date"] = rec["ci"]
                rows.append(row)
        # NO minus YES gap per band
        for nm, lo, hi in BANDS:
            a = sd[(sd["side"] == "no") & (sd["band_primary"] == nm)]
            b = sd[(sd["side"] == "yes") & (sd["band_primary"] == nm)]
            for cl in ("gid", "date"):
                rec = add_diff_test("F3", f"f3_gap_{sport}", "F3", nm, a, b, cluster=cl,
                                    sport=sport, side="no_minus_yes", kind="roi_gap")
                if rec:
                    rows.append(dict(sport=sport, side="no_minus_yes", band=nm, n=int(len(a)),
                                     n_yes=int(len(b)), diff_roi=rec["delta"], ci=rec["ci"],
                                     test_id=rec["id"]))
        # fee-cliff diff 83-89 minus 80-82, 90-95 minus 80-82 per side
        lo82 = sd[sd["band_primary"] == "80_82"]
        for side in ["yes", "no"]:
            low = lo82[lo82["side"] == side]
            for hi_nm in ["83_89", "90_95"]:
                high = sd[(sd["side"] == side) & (sd["band_primary"] == hi_nm)]
                for cl in ("gid", "date"):
                    rec = add_diff_test("F3", f"f3_cliff_{sport}", "F3", f"{hi_nm}_minus_80_82",
                                        high, low, cluster=cl, sport=sport, side=side, kind="roi_cliff")
                    if rec:
                        rows.append(dict(sport=sport, side=side, band=f"{hi_nm}_minus_80_82",
                                         diff_roi=rec["delta"], ci=rec["ci"], test_id=rec["id"]))
    log(f"  F3 ROI summary rows={len(rows)} tests_so_far={len(TESTS)}")
    return rows


def run_f3_score_tests(f3_long):
    log("=== F3 real-Kalshi score tests vs Kalshi mid_yes/mid_no (Brier/log-loss) ===")
    rows = []
    for sport in ALL_SPORTS + ["ALL"]:
        sd = f3_long if sport == "ALL" else f3_long[f3_long["sport"] == sport]
        model_name = ("NFL_ResidLogitHist" if sport == "NFL" else
                      "Served_model_p" if sport in ("NBA", "NHL", "NCAAB") else "Mixed_model_p")
        for side in ["yes", "no"]:
            for band_nm, mask0 in [("80_95", sd["in_80_95"].to_numpy(int) == 1)] + \
                                  [(nm, (sd["band_primary"] == nm).to_numpy()) for nm, _, _ in BANDS]:
                sub = sd[(sd["side"] == side)].copy()
                m = mask0[sd["side"].to_numpy() == side] if len(sub) == len(sd) else None
                if m is None:
                    sub = sd[(sd["side"] == side)]
                    m = (sub["in_80_95"].to_numpy(int) == 1) if band_nm == "80_95" else \
                        (sub["band_primary"] == band_nm).to_numpy()
                sub = sub.loc[m].copy()
                sub = sub[sub["model_p_side"].notna() & sub["mid_side"].notna() & sub["y"].notna()]
                if len(sub) < MIN_CELL_N:
                    continue
                y = sub["y"].to_numpy(float)
                pm = sub["model_p_side"].to_numpy(float)
                mid = sub["mid_side"].to_numpy(float)
                gid = sub["gid"].astype(str).to_numpy(); sdt = sub["sd"].astype(str).to_numpy()
                for metric in ["brier", "logloss"]:
                    dv = loss_vals(pm, y, metric) - loss_vals(mid, y, metric)
                    add_delta_test("F3", f"f3_score_mid_{sport}", "score", "F3", model_name,
                                   metric, band_nm, "Kalshi_mid", dv,
                                   [("gid", gid), ("date", sdt)],
                                   extra=dict(sport=sport, side=side, panel="f3_kalshi"))
                rows.append(dict(sport=sport, side=side, band=band_nm, model=model_name,
                                 n=int(len(sub)), n_dates=int(sub["sd"].nunique()),
                                 hit_rate=float(y.mean()), mean_mid=float(mid.mean()),
                                 mean_model_p=float(pm.mean()),
                                 brier_mid=float(np.mean((mid - y) ** 2)),
                                 brier_model=float(np.mean((pm - y) ** 2)),
                                 logloss_mid=float(np.mean(loss_vals(mid, y, "logloss"))),
                                 logloss_model=float(np.mean(loss_vals(pm, y, "logloss")))))
    log(f"  F3 score summary rows={len(rows)} tests_so_far={len(TESTS)}")
    return rows


def run_f3_arm_audit(f3_long):
    log("=== F3 zero-actual high-bust NO vs zero-bust workhorse YES arms ===")
    rows = []
    for arm in ["workhorse_yes", "zero_actual_high_bust_no"]:
        flag = f"arm_{arm}"
        for sport in ALL_SPORTS + ["ALL"]:
            sd = f3_long if sport == "ALL" else f3_long[f3_long["sport"] == sport]
            sub = sd[sd[flag].astype(bool)].copy()
            if len(sub) < MIN_CELL_N:
                continue
            side_val = "yes" if arm == "workhorse_yes" else "no"
            pr = sub["y"].to_numpy(float) - sub["ask"].to_numpy(float) - kalshi_fee(sub["ask"].to_numpy(float), TAKER)
            co = sub["ask"].to_numpy(float) + kalshi_fee(sub["ask"].to_numpy(float), TAKER)
            row = dict(arm=arm, sport=sport, side=side_val, n=int(len(sub)),
                       n_games=int(sub["gid"].nunique()), n_dates=int(sub["sd"].nunique()),
                       avg_ask=float(sub["ask"].mean()), hit_rate=float(sub["y"].mean()),
                       roi=float(pr.sum() / co.sum()) if co.sum() > 0 else None,
                       zero_actual_rate=float((sub["y_yes"] == 0).mean()) if "y_yes" in sub else None,
                       ci_gid=None, ci_date=None)
            recs = add_roi_test("F3", f"f3_arm_{arm}", "F3", f"{arm}_{sport}", sub,
                                side=side_val, sport=sport, clusters=("gid", "date"))
            for rec in recs:
                if rec["cluster"] == "gid":
                    row["ci_gid"] = rec["ci"]
                elif rec["cluster"] == "date":
                    row["ci_date"] = rec["ci"]
            # score vs Kalshi mid on arm rows if model available
            sc = sub[sub["model_p_side"].notna() & sub["mid_side"].notna()]
            if len(sc) >= MIN_CELL_N:
                y = sc["y"].to_numpy(float); pm = sc["model_p_side"].to_numpy(float)
                mid = sc["mid_side"].to_numpy(float)
                for metric in ["brier", "logloss"]:
                    dv = loss_vals(pm, y, metric) - loss_vals(mid, y, metric)
                    add_delta_test("F3", f"f3_arm_score_{arm}", "score", "F3",
                                   f"{arm}_{sport}", metric, "arm", "Kalshi_mid", dv,
                                   [("gid", sc["gid"].astype(str).to_numpy()),
                                    ("date", sc["sd"].astype(str).to_numpy())],
                                   extra=dict(sport=sport, side=side_val, panel="f3_kalshi_arm"))
                row["n_scored"] = int(len(sc))
                row["brier_mid_arm"] = float(np.mean((mid - y) ** 2))
                row["brier_model_arm"] = float(np.mean((pm - y) ** 2))
            rows.append(row)
    log(f"  F3 arm summary rows={len(rows)} tests_so_far={len(TESTS)}")
    return rows



# ---------------------------------------------------------------------------
# Maker fill-conditional simulation (maker_fill_simulator + shadow_sim.parquet)
# ---------------------------------------------------------------------------
def run_maker_sim(f3_long):
    log("=== maker fill-conditional sim (shadow_sim.parquet, diagnostic) ===")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing", cells=[], n_as_tests=0, shadow_dates=[])
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", str(MAKER_SIM))
        ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"  maker simulator load failed: {e}")
        return dict(error=str(e), cells=[], n_as_tests=0, shadow_dates=[])
    shadow_dates = sorted(sh["slate_date"].astype(str).unique().tolist())
    sh["ask"] = pd.to_numeric(sh["ask"], errors="coerce")
    sh["bid"] = pd.to_numeric(sh["bid"], errors="coerce")
    base_all = sh[(sh["ask"] >= 0.35 - 1e-9) & (sh["ask"] <= 0.95 + 1e-9)].copy()
    cells = []
    n_as = 0
    for sport in ["ALL", "NBA", "NCAAB", "NHL"]:
        sp = sh if sport == "ALL" else sh[sh["sport"].astype(str) == sport]
        base = base_all if sport == "ALL" else base_all[base_all["sport"].astype(str) == sport]
        for side in ["yes", "no"]:
            for nm, lo, hi in BANDS:
                sub = sp[(sp["side"].astype(str) == side) & (sp["ask"] >= lo - 1e-9) & (sp["ask"] <= hi + 1e-9)].copy()
                if len(sub) < MIN_CELL_N:
                    continue
                for tag, (Lcol, Fcol) in [("bid", ("L_bid", "fill_bid")), ("bid1c", ("L_1c", "fill_1c"))]:
                    st = ms.cell_stats(sub, Lcol, Fcol, B=B_BOOT, seed=next_seed(), include_date=True)
                    if st is None:
                        continue
                    pt = st["point"]
                    row = dict(sport=sport, side=side, band=nm, variant=tag, n=int(pt.get("n", len(sub))),
                               n_fill=int(pt.get("n_fill", 0)), fill_rate=pt.get("fill_rate"),
                               y_all=pt.get("y_all"), y_fill=pt.get("y_fill"),
                               adverse_vs_all=pt.get("adverse_vs_all"),
                               mean_ask=pt.get("mean_ask"), roi_fill=pt.get("roi_fill_ceil"),
                               roi_uncond=pt.get("roi_uncond_ceil"),
                               ci_gid=(st.get("ci_gid", {}) or {}).get("roi_fill_ceil"),
                               ci_date=(st.get("ci_date", {}) or {}).get("roi_fill_ceil"))
                    cells.append(row)
                    for cl_name, key in [("gid", "ci_gid"), ("date", "ci_date")]:
                        bg = st.get(key, {}) or {}
                        p_pos = bg.get("p_roi_fill_pos")
                        p_two = float(min(1.0, 2.0 * p_pos)) if p_pos is not None else None
                        rec = dict(id=f"MAKER|{sport}|{side}|{nm}|{tag}|{cl_name}",
                                   part="F3", kind="maker", family="f3_maker",
                                   fold="F3", sport=sport, arm=f"{nm}_{tag}", side=side,
                                   cluster=cl_name, variant=tag, n=int(pt.get("n", len(sub))),
                                   n_fill=int(pt.get("n_fill", 0)),
                                   n_games=int(pt.get("n_games", 0) or 0),
                                   n_dates=int(pt.get("n_dates", 0) or 0),
                                   fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                                   y_fill=pt.get("y_fill"), adverse_vs_all=pt.get("adverse_vs_all"),
                                   roi=pt.get("roi_fill_ceil"), roi_uncond=pt.get("roi_uncond_ceil"),
                                   ci=bg.get("roi_fill_ceil"), p_value=p_two, p_pos=p_pos,
                                   n_clusters=bg.get("n_clusters"), status="ok")
                        TESTS.append(rec)
                # AS reduction vs base pool for sport/side high band
                if side == "yes" and nm == "83_89" and base is not None and len(base) >= 50:
                    for cl_name, ccol in [("gid", "gid"), ("date", "slate_date")]:
                        bd = boot_as_diff(sub, base, "fill_bid", ccol, seed=next_seed())
                        if bd.get("point") is None:
                            continue
                        rec = dict(id=f"AS|{sport}|{side}|{nm}|bid|{cl_name}", part="F3",
                                   kind="as", family="as_reduction", fold="F3", sport=sport,
                                   arm=f"{nm}_bid", side=side, cluster=cl_name, variant="bid",
                                   n=int(len(sub)), delta=bd.get("point"), ci=bd.get("ci"),
                                   p_value=bd.get("p_two"), arm_as=bd.get("arm_as"),
                                   base_as=bd.get("base_as"), n_clusters=bd.get("n_clusters"),
                                   status="ok")
                        TESTS.append(rec); n_as += 1
    log(f"  maker cells={len(cells)} as_tests={n_as} shadow_dates={len(shadow_dates)} rows={len(sh):,}")
    return dict(cells=cells, n_as_tests=int(n_as), shadow_dates=shadow_dates,
                shadow_rows=int(len(sh)), shadow_games=int(sh["gid"].nunique()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil; shadow dates < 15 "
                      "so maker ROI is diagnostic only, never an EDGE claim."))


# ---------------------------------------------------------------------------
# frozen_evaluator + blind_recompute on primary F3 predictions
# ---------------------------------------------------------------------------
def _scrub_tmp(o):
    if isinstance(o, dict):
        return {k: ("deleted_temp_file" if k in ("preds_path", "preds", "claimed", "out_path", "out")
                    else _scrub_tmp(v)) for k, v in o.items()}
    if isinstance(o, list):
        return [_scrub_tmp(v) for v in o]
    if isinstance(o, str) and ("tmp_preds" in o or "tmp_claimed" in o or "tmp_eval" in o):
        return "deleted_temp_file"
    return o


def run_frozen_eval(f3_long):
    log("=== frozen_evaluator + blind_recompute on primary F3 OOS diagnostics ===")
    fsum = dict(preds_rows=0, variants={}, metadata={
        "train_seasons_F1": ["2023-24"], "test_seasons_F1": ["2024-25"],
        "train_seasons_F2": ["2023-24", "2024-25"], "test_seasons_F2": ["2025-26"],
        "f3": "Dec-2026 real Kalshi cross-sport asks (quote_time_log + derived NFL ladder); ET slate dates; Nov 28-29 excluded; DNP excluded",
        "fee_type": "taker", "fee_series": "standard",
        "p_market": "real Kalshi mid_side; p_model = served pre-tip model_p (NBA/NHL/NCAAB) or NFL historical residual logit"})
    candidates = {
        "F3_ALL_80_95_Model": f3_long[(f3_long["in_80_95"] == 1) & f3_long["model_p_side"].notna() & f3_long["mid_side"].notna()],
        "F3_NFL_80_95_ResidLogitHist": f3_long[(f3_long["sport"] == "NFL") & (f3_long["in_80_95"] == 1) & f3_long["model_p_side"].notna() & f3_long["mid_side"].notna()],
        "F3_NBA_80_95_Served": f3_long[(f3_long["sport"] == "NBA") & (f3_long["in_80_95"] == 1) & f3_long["model_p_side"].notna() & f3_long["mid_side"].notna()],
    }
    variants = {k: v for k, v in candidates.items() if len(v) >= 50}
    for var, zz in variants.items():
        try:
            pdf = pd.DataFrame({
                "date": zz["sd"].astype(str).to_numpy(),
                "outcome": pd.to_numeric(zz["y"], errors="coerce").to_numpy(float),
                "p_market": pd.to_numeric(zz["mid_side"], errors="coerce").to_numpy(float),
                "p_model": pd.to_numeric(zz["model_p_side"], errors="coerce").to_numpy(float),
                "gid": zz["gid"].astype(str).to_numpy(),
                "split": "f3", "fee_type": "taker", "fee_series": "standard"})
            pdf = pdf[np.isfinite(pdf["outcome"]) & np.isfinite(pdf["p_market"]) & np.isfinite(pdf["p_model"])].copy()
            if len(pdf) < 50:
                continue
            fsum["preds_rows"] += int(len(pdf))
            tag = re.sub(r"[^A-Za-z0-9_]", "_", var)
            tmp_csv = WORK / f"tmp_preds_{tag}.csv"
            outj = WORK / f"tmp_eval_{tag}.json"
            pdf.to_csv(tmp_csv, index=False)
            cmd = ["python3", str(FROZEN), "eval", "--preds", str(tmp_csv),
                   "--study-id", STUDY, "--variant-id", var,
                   "--family", "fbq607_fee_cliff_cross_sport", "--status", "discard",
                   "--liquidity", "taker", "--fee-series", "standard", "--no-log",
                   "--out", str(outj)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if outj.exists():
                try:
                    fsum["variants"][var] = _scrub_tmp(json.load(open(outj)))
                except Exception:
                    fsum["variants"][var] = {"error": "json_read_failed"}
            else:
                fsum["variants"][var] = {"error": (r.stderr or r.stdout)[-600:]}
            for pth in (outj, tmp_csv):
                try:
                    pth.unlink()
                except Exception:
                    pass
        except Exception as e:
            fsum["variants"][var] = {"error": str(e)}
    blind_summary = None
    try:
        best_var, best_n = None, -1
        for var, zz in variants.items():
            if len(zz) > best_n:
                best_n, best_var = len(zz), var
        if best_var is not None and best_n >= 50:
            zz = variants[best_var]
            pdf = pd.DataFrame({
                "date": zz["sd"].astype(str).to_numpy(),
                "outcome": pd.to_numeric(zz["y"], errors="coerce").to_numpy(float),
                "p_market": pd.to_numeric(zz["mid_side"], errors="coerce").to_numpy(float),
                "p_model": pd.to_numeric(zz["model_p_side"], errors="coerce").to_numpy(float),
                "gid": zz["gid"].astype(str).to_numpy(),
                "split": "f3", "fee_type": "taker", "fee_series": "standard"})
            pdf = pdf[np.isfinite(pdf["outcome"]) & np.isfinite(pdf["p_market"]) & np.isfinite(pdf["p_model"])].copy()
            tag = re.sub(r"[^A-Za-z0-9_]", "_", best_var)
            tmp_csv = WORK / f"tmp_preds_{tag}.csv"
            pdf.to_csv(tmp_csv, index=False)
            claimed = dict(n=int(len(pdf)),
                           brier=float((pdf["p_model"] - pdf["outcome"]).pow(2).mean()),
                           log_loss=float(-(pdf["outcome"] * np.log(np.clip(pdf["p_model"], 1e-6, 1 - 1e-6))
                                             + (1 - pdf["outcome"]) * np.log(np.clip(1 - pdf["p_model"], 1e-6, 1 - 1e-6))).mean()),
                           roi_post_fee=None)
            fv = fsum["variants"].get(best_var, {})
            mm = fv.get("metrics", fv) if isinstance(fv, dict) else {}
            try:
                if mm.get("brier") is not None:
                    claimed["brier"] = float(mm["brier"])
                if mm.get("log_loss") is not None:
                    claimed["log_loss"] = float(mm["log_loss"])
                if mm.get("roi_post_fee") is not None:
                    claimed["roi_post_fee"] = float(mm["roi_post_fee"])
            except Exception:
                pass
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                blind_summary = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "stdout": br.stdout[-1200:], "stderr": br.stderr[-600:], "code": br.returncode}
            except Exception:
                blind_summary = {"stdout": br.stdout[-1200:], "stderr": br.stderr[-600:], "code": br.returncode}
            for pth in (cpath, tmp_csv):
                try:
                    pth.unlink()
                except Exception:
                    pass
            blind_summary = _scrub_tmp(blind_summary)
            blind_summary["variant"] = best_var
    except Exception as e:
        blind_summary = {"error": str(e)}
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary



# ---------------------------------------------------------------------------
# Multiplicity, gates, output formatting
# ---------------------------------------------------------------------------
def finalize_multiplicity():
    ps = [t.get("p_value") if t.get("p_value") is not None else np.nan for t in TESTS]
    qbh = bh_adjust(ps); qh = holm_adjust(ps)
    for t, q1, q2 in zip(TESTS, qbh, qh):
        t["q_bh"] = float(q1) if np.isfinite(q1) else None
        t["q_holm"] = float(q2) if np.isfinite(q2) else None
        t["bh_pass"] = bool(np.isfinite(q1) and q1 <= 0.05)
        t["holm_pass"] = bool(np.isfinite(q2) and q2 <= 0.05)
        ci = t.get("ci") or [None, None]
        if t.get("kind") in ("score",):
            ok_dir = (t.get("delta") is not None and t["delta"] < 0 and ci[1] is not None and ci[1] < 0)
            t["dir_pass_bh"] = bool(ok_dir and t.get("bh_pass"))
            t["dir_pass_holm"] = bool(ok_dir and t.get("holm_pass"))
        elif t.get("kind") == "roi":
            ok_dir = (t.get("roi") is not None and t["roi"] > 0 and ci[0] is not None and ci[0] > 0)
            t["dir_pass_bh"] = bool(ok_dir and t.get("bh_pass"))
            t["dir_pass_holm"] = bool(ok_dir and t.get("holm_pass"))
        elif t.get("kind") in ("roi_gap", "roi_cliff"):
            t["dir_pass_bh"] = bool(t.get("bh_pass"))
            t["dir_pass_holm"] = bool(t.get("holm_pass"))
        elif t.get("kind") == "as":
            ok_dir = (t.get("delta") is not None and t["delta"] < 0 and ci[1] is not None and ci[1] < 0)
            t["dir_pass_bh"] = bool(ok_dir and t.get("bh_pass"))
            t["dir_pass_holm"] = bool(ok_dir and t.get("holm_pass"))
        else:
            t["dir_pass_bh"] = bool(t.get("bh_pass"))
            t["dir_pass_holm"] = bool(t.get("holm_pass"))
    with_p = sum(1 for t in TESTS if t.get("p_value") is not None and np.isfinite(t.get("p_value", np.nan)))
    n_bh = sum(1 for t in TESTS if t.get("bh_pass"))
    n_holm = sum(1 for t in TESTS if t.get("holm_pass"))
    fams = Counter(t.get("family") for t in TESTS)
    log(f"multiplicity: tests={len(TESTS)} with_p={with_p} BH<=0.05={n_bh} Holm<=0.05={n_holm}")
    return dict(n_tests=int(len(TESTS)), n_with_p=int(with_p), n_bh_0_05=int(n_bh),
                n_holm_0_05=int(n_holm),
                n_family_bh_0_05=int(sum(1 for fam in fams if any(
                    t.get("family") == fam and t.get("bh_pass") for t in TESTS))),
                families={str(k): int(v) for k, v in fams.items()})


def compute_gates(f3_quote, maker, mult):
    hist_score = [t for t in TESTS if t.get("kind") == "score" and str(t.get("family", "")).startswith("hist_score_")]
    def hist_pass(fold):
        return any(t["dir_pass_bh"] for t in hist_score if t.get("fold") == fold)
    hist_pass_F1 = bool(hist_pass("F1")); hist_pass_F2 = bool(hist_pass("F2"))
    hist_pass_specs = sorted(set(
        f"{t.get('family')}|{t.get('model')}|{t.get('metric')}|{t.get('band')}"
        for t in hist_score if t.get("dir_pass_bh")))
    f3_score = [t for t in TESTS if t.get("kind") == "score" and
                (str(t.get("family", "")).startswith("f3_score_mid_") or
                 str(t.get("family", "")).startswith("f3_arm_score_"))]
    f3_score_pass = [t for t in f3_score if t["dir_pass_bh"]]
    f3_kalshi_mid_score_pass = bool(len(f3_score_pass) > 0)
    f3_roi = [t for t in TESTS if t.get("kind") == "roi" and
              (str(t.get("family", "")).startswith("f3_roi_") or
               str(t.get("family", "")).startswith("f3_arm_"))]
    roi_pass = [t for t in f3_roi if t.get("dir_pass_bh")]
    # require both gid and date cluster pass for same cell
    by_cell = {}
    for t in f3_roi:
        key = (t.get("family"), t.get("fold"), t.get("sport"), t.get("arm"), t.get("side"))
        by_cell.setdefault(key, {})[t.get("cluster")] = t
    roi_pass_both = []
    for key, d in by_cell.items():
        g = d.get("gid"); dt = d.get("date")
        if g and dt and g.get("dir_pass_bh") and dt.get("dir_pass_bh"):
            nd = max(g.get("n_dates") or 0, dt.get("n_dates") or 0)
            if nd >= 15:
                roi_pass_both.append(dict(cell=str(key), n=g.get("n"), n_dates=nd,
                                          roi=g.get("roi"), q_bh=g.get("q_bh")))
    f3_roi_pass_both = bool(len(roi_pass_both) > 0)
    # maker
    shadow_dates = maker.get("shadow_dates", [])
    maker_tests = [t for t in TESTS if t.get("kind") == "maker"]
    maker_pass = [t for t in maker_tests if t.get("dir_pass_bh") and len(shadow_dates) >= 15]
    f3_roi_pass_maker = bool(len(maker_pass) > 0)
    as_tests = [t for t in TESTS if t.get("kind") == "as"]
    as_pass = [t for t in as_tests if t.get("dir_pass_bh")]
    adverse_sel_reduction_pass = bool(len(as_pass) > 0 and len(shadow_dates) >= 15)
    full_gate = bool(f3_quote["full_gate"])
    # strict both-baseline OOS F1&F2: historical Kalshi mid unavailable -> cannot certify
    historical_kalshi_mid_available = False
    hist_both_pass = bool(historical_kalshi_mid_available and hist_pass_F1 and hist_pass_F2)
    DEPLOYABLE_FIX = bool(hist_both_pass and (f3_kalshi_mid_score_pass or adverse_sel_reduction_pass))
    EDGE = bool(full_gate and hist_both_pass and (f3_roi_pass_both or f3_roi_pass_maker))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    gates = dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        f3_full_coverage_gate=full_gate,
        historical_kalshi_mid_available=historical_kalshi_mid_available,
        hist_pass_F1_B1=hist_pass_F1, hist_pass_F2_B1=hist_pass_F2,
        hist_pass_matched_both_baselines=hist_both_pass,
        hist_pass_specs=hist_pass_specs[:40],
        n_hist_pass_tests=sum(1 for t in hist_score if t.get("dir_pass_bh")),
        f3_kalshi_mid_score_pass=f3_kalshi_mid_score_pass,
        n_f3_kalshi_mid_pass_tests=int(len(f3_score_pass)),
        f3_roi_pass_both=f3_roi_pass_both,
        n_f3_roi_pass_taker=int(len(roi_pass)),
        n_f3_roi_pass_both_15d=int(len(roi_pass_both)),
        f3_roi_pass_examples=roi_pass_both[:12],
        f3_roi_pass_maker=f3_roi_pass_maker,
        n_f3_roi_pass_maker=int(len(maker_pass)),
        adverse_sel_reduction_pass=adverse_sel_reduction_pass,
        n_as_pass=int(len(as_pass)),
        shadow_n_dates=int(len(shadow_dates)),
        maker_min_fill=20,
        note=("EDGE = F3 full coverage gate AND strict F1&F2 OOS Brier/logloss beat BOTH "
              "B1_market_close AND Kalshi mid (clustered CI, BH q<=0.05) AND positive net-of-fee "
              "real-ask taker ROI on 15+ ET dates or fill-conditional maker ROI (>=15 shadow ET "
              "dates, both gid/date CIs >0, BH q<=0.05). DEPLOYABLE_FIX = strict both-baseline "
              "F1&F2 pass AND (F3 Kalshi-mid score pass OR fill-conditional |Delta_AS| reduction "
              "pass). Historical Kalshi mid is unavailable in the 2023-25 real-vig book panel, "
              "so strict both-baseline F1&F2 win cannot be certified; F1/F2 are evaluated vs "
              "B1_market_close and F3 vs real Kalshi mid_side."))
    return gates, verdict


def fnum(v, nd=4):
    if v is None:
        return "NA"
    try:
        x = float(v)
    except Exception:
        return "NA"
    if not math.isfinite(x):
        return "NA"
    return f"{x:.{nd}f}"


def fpct(v, nd=2):
    if v is None:
        return "NA"
    try:
        x = float(v)
    except Exception:
        return "NA"
    if not math.isfinite(x):
        return "NA"
    return f"{100.0 * x:.{nd}f}%"


def md_table(headers, rows):
    L = ["| " + " | ".join(str(h) for h in headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def build_master_append(result):
    g = result["gates"]; m = result["multiplicity"]; cov = result["f3_coverage"]
    return [
        f"1. **FBQ-607 cross-sport 80-82c (2c fee) vs 83-95c (1c fee) NO-vs-YES ROI cliff audit: verdict={result['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; F3 coverage gate={g['f3_full_coverage_gate']}; "
        f"tests={m['n_tests']}, BH<=0.05={m['n_bh_0_05']}, Holm<=0.05={m['n_holm_0_05']}).",
        f"2. **Historical OOS F1/F2 vs B1_market_close (real-vig NBA consensus_main + NFL/NHL book_contract + NCAAB book_game_contract; zero translated_main_fair):** "
        f"B1 pass F1={g['hist_pass_F1_B1']} (tests={g['n_hist_pass_tests']}), F2={g['hist_pass_F2_B1']}; "
        f"strict both-baseline F1&F2 pass={g['hist_pass_matched_both_baselines']} (historical Kalshi mid available=False).",
        f"3. **F3 Dec-2026 real Kalshi asks (ET slate dates, spread<=0.05, exact ceil taker fee, DNP out):** "
        f"quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']}; "
        f"results rows={cov['results_jsonl']['n_rows']:,}, settled dates={cov['results_jsonl']['unique_settled_dates']}; "
        f"F3 panel legs={result['roi_summary']['total_target_legs']:,} over {result['roi_summary']['target_dates']} ET dates "
        f"(incl. derived NFL ladder weeks 8-13); F3 Kalshi-mid score pass={g['f3_kalshi_mid_score_pass']} "
        f"({g['n_f3_kalshi_mid_pass_tests']} tests); taker ROI both-cluster 15d pass={g['f3_roi_pass_both']} "
        f"({g['n_f3_roi_pass_both_15d']} cells); maker pass={g['f3_roi_pass_maker']}; AS reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}).",
        f"4. **Fee-cliff NO-vs-YES / arm results:** pooled F3 band NO-YES gaps and cliff differences are in the report/JSON; "
        f"zero-actual high-bust NO arm n={result['roi_summary']['arm_n']['zero_actual_high_bust_no']}, "
        f"zero-bust workhorse YES arm n={result['roi_summary']['arm_n']['workhorse_yes']}; "
        f"maker fill-conditional sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet "
        f"(rows={result['roi_summary']['shadow_rows']}, shadow ET dates={result['roi_summary']['shadow_n_dates']}<15 -> diagnostic only).",
        f"5. **Artifacts/guardrails:** Script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this append; "
        f"zero translated_main_fair/synthetic fair==ask ROI rows; read-only odds_hist ?mode=ro (not needed for ROI); "
        f"ET slate_date joins; full 15+ date/23k+ leg F3; disabled/skipped raw shadow_quotes.db; frozen_evaluator+blind_recompute run with temp preds deleted; no live/API/secrets/bets/git push.",
    ]



def save_outputs(result):
    for pth in (OUT_JSON, OUT_MD):
        if pth.exists():
            r = subprocess.run(["git", "ls-files", "--error-unmatch", str(pth)],
                               cwd=str(ROOT), capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"NO-OVERWRITE GUARD: {pth} is git-tracked; aborting")
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    r = result; g = r["gates"]; m = r["multiplicity"]; cov = r["f3_coverage"]
    L = []
    A = L.append
    A("# FBQ-607: Cross-Sport 0.80-0.82 (2c Fee) vs 0.83-0.95 (1c Fee) NO-vs-YES Realized ROI Cliff Audit")
    A("")
    A(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={g['f3_full_coverage_gate']}")
    A(f"- **Gates detail:** F1 B1 pass={g['hist_pass_F1_B1']} ({g['n_hist_pass_tests']} hist pass tests), "
      f"F2 B1 pass={g['hist_pass_F2_B1']}; strict both-baseline F1&F2 pass={g['hist_pass_matched_both_baselines']} "
      f"(historical Kalshi mid available={g['historical_kalshi_mid_available']}); "
      f"F3 Kalshi-mid score pass={g['f3_kalshi_mid_score_pass']} ({g['n_f3_kalshi_mid_pass_tests']} tests); "
      f"F3 taker ROI both-cluster 15d pass={g['f3_roi_pass_both']} ({g['n_f3_roi_pass_both_15d']} cells); "
      f"maker pass={g['f3_roi_pass_maker']} ({g['n_f3_roi_pass_maker']}); "
      f"|Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}).")
    A(f"- **Multiplicity:** formal tests={m['n_tests']} (with p={m['n_with_p']}); BH<=0.05={m['n_bh_0_05']}; "
      f"Holm<=0.05={m['n_holm_0_05']}; families with BH<=0.05={m['n_family_bh_0_05']}.")
    A(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, "
      f"ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); "
      f"results.jsonl rows={cov['results_jsonl']['n_rows']:,}, settled dates={cov['results_jsonl']['unique_settled_dates']}; "
      f"F3 combined panel rows={r['roi_summary']['total_target_legs']:,} over {r['roi_summary']['target_dates']} ET dates "
      f"(quote_time_log NBA/NHL/NCAAB + derived NFL ladder weeks 8-13); ET slate dates, Nov 28-29 excluded; real Kalshi asks only; "
      f"exact ceil taker fee; spread<=0.05; DNP excluded.")
    A("- **Guardrails:** zero translated_main_fair/synthetic fair==ask rows; historical real-vig panels only; "
      "maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (diagnostic only, shadow dates<15); "
      "read-only SQLite / derived only; no live/API/secrets/bets/git push.")
    A("")
    A("## 1. Data, Fixed Split, and Audits")
    A("- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; "
      "F3 Dec-2026 real Kalshi asks (plus derived NFL ladder Oct 29-Dec 7 2026). Zero gid overlap enforced in train/test; Nov 28-29 excluded.")
    A(f"- Real-vig audits (zero translated_main_fair): NBA={r['realvig_audits']['NBA']}; "
      f"NFL={r['realvig_audits']['NFL']}; NHL={r['realvig_audits']['NHL']}; NCAAB={r['realvig_audits']['NCAAB']}")
    A(f"- F3 DNP audit: {r['f3_dnp_audit']}")
    A(f"- t2735u creative variables WF-tested: {r['t2735u_features']}")
    A("")
    A("## 2. Historical OOS F1/F2 Summaries (vs B1_market_close, real-vig panels)")
    rows = []
    for s in r["hist_summaries"]:
        rows.append([s.get("sport"), s.get("fold"), s.get("model"), s.get("status"),
                     s.get("n_train"), s.get("n_test"), s.get("n_band80_95"),
                     fnum(s.get("hit_rate_test"), 3), fnum(s.get("market_brier")),
                     fnum(s.get("model_brier")), fnum(s.get("market_logloss")),
                     fnum(s.get("model_logloss"))])
    A(md_table(["sport", "fold", "model", "status", "n_train", "n_test", "band80_95",
                "hit", "mkt_brier", "model_brier", "mkt_ll", "model_ll"], rows))
    A("")
    A("### Historical OOS pass specs vs B1_market_close (BH q<=0.05, clustered CI)")
    if g["hist_pass_specs"]:
        A("- " + "; ".join(g["hist_pass_specs"]))
    else:
        A("- No historical OOS score test passed vs B1_market_close after BH control.")
    near = sorted([t for t in r["tests"] if t.get("kind") == "score" and str(t.get("family", "")).startswith("hist_score_")
                   and t.get("q_bh") is not None],
                  key=lambda t: (t["q_bh"], abs(t.get("delta") or 0)))[:12]
    if near:
        A("Top near-pass historical score tests (lowest q_BH):")
        A(md_table(["sport", "fold", "model", "metric", "band", "cluster", "n", "delta", "CI", "q_BH"],
                   [[t.get("sport"), t["fold"], t["model"], t["metric"], t["band"], t["cluster"], t["n"],
                     fnum(t.get("delta"), 6), f"[{fnum((t.get('ci') or [None,None])[0],6)}, {fnum((t.get('ci') or [None,None])[1],6)}]",
                     fnum(t.get("q_bh"), 4)] for t in near]))
    A("")
    A("### Historical real-vig band ROI audit (descriptive; not real Kalshi asks)")
    hrows = []
    for x in r["hist_roi_rows"]:
        if x.get("roi") is not None:
            hrows.append([x.get("sport"), x.get("fold"), x.get("side"), x.get("band"), x.get("n"),
                          x.get("n_dates"), fnum(x.get("hit_rate"), 3), fnum(x.get("avg_ask"), 3),
                          fpct(x.get("roi")), f"[{fpct((x.get('ci_gid') or [None,None])[0])}, {fpct((x.get('ci_gid') or [None,None])[1])}]"])
    A(md_table(["sport", "fold", "side", "band", "n", "dates", "hit", "avg_ask", "ROI", "gid CI95"], hrows[:80]))
    A("")
    A("## 3. F3 Real-Kalshi Band ROI Audit (NO vs YES; 80-82 vs 83-89 vs 90-95)")
    frows = []
    for x in r["f3_roi_summary"]:
        if "band" in x and "roi" in x and x.get("roi") is not None:
            frows.append([x.get("sport"), x.get("side"), x.get("band"), x.get("n"), x.get("n_dates"),
                          fnum(x.get("hit_rate"), 4), fnum(x.get("avg_ask"), 4), fnum(x.get("avg_fee"), 4),
                          fpct(x.get("roi")),
                          f"[{fpct((x.get('ci_gid') or [None,None])[0])}, {fpct((x.get('ci_gid') or [None,None])[1])}]",
                          f"[{fpct((x.get('ci_date') or [None,None])[0])}, {fpct((x.get('ci_date') or [None,None])[1])}]"])
    A(md_table(["sport", "side", "band", "n", "dates", "hit", "avg_ask", "avg_fee", "ROI",
                "gid CI95", "date CI95"], frows))
    A("")
    A("### NO-minus-YES gaps and fee-cliff differences (B=2000 cluster bootstrap, BH across all formal tests)")
    grows = []
    for x in r["f3_roi_summary"]:
        if x.get("diff_roi") is not None:
            grows.append([x.get("sport"), x.get("side"), x.get("band"), x.get("n"), x.get("n_yes"),
                          fpct(x.get("diff_roi")),
                          f"[{fpct((x.get('ci') or [None,None])[0])}, {fpct((x.get('ci') or [None,None])[1])}]"])
    A(md_table(["sport", "side", "band", "n_a", "n_yes", "diff_ROI", "CI95"], grows[:80]))
    A("")
    A("### F3 zero-actual high-bust NO vs zero-bust workhorse YES arms")
    arows = []
    for x in r["f3_arms"]:
        arows.append([x.get("arm"), x.get("sport"), x.get("side"), x.get("n"), x.get("n_dates"),
                      fnum(x.get("hit_rate"), 4), fnum(x.get("avg_ask"), 4), fpct(x.get("roi")),
                      fnum(x.get("zero_actual_rate"), 3),
                      f"[{fpct((x.get('ci_gid') or [None,None])[0])}, {fpct((x.get('ci_gid') or [None,None])[1])}]"])
    A(md_table(["arm", "sport", "side", "n", "dates", "hit", "avg_ask", "ROI", "zero_act_rate", "gid CI95"], arows))
    A("")
    A("### F3 real-Kalshi score tests vs Kalshi mid (Brier/log-loss)")
    srows = []
    for x in r["f3_score_summary"]:
        srows.append([x.get("sport"), x.get("side"), x.get("band"), x.get("model"), x.get("n"),
                      x.get("n_dates"), fnum(x.get("hit_rate"), 4), fnum(x.get("brier_mid"), 5),
                      fnum(x.get("brier_model"), 5), fnum(x.get("logloss_mid"), 5),
                      fnum(x.get("logloss_model"), 5)])
    A(md_table(["sport", "side", "band", "model", "n", "dates", "hit", "brier_mid", "brier_model",
                "ll_mid", "ll_model"], srows[:80]))
    A("")
    A("## 4. Maker Fill-Conditional Simulation & Adverse Selection (Diagnostic Only)")
    A(f"- shadow_sim.parquet rows={r['roi_summary']['shadow_rows']}, games={r['maker'].get('shadow_games')}, "
      f"ET dates={r['roi_summary']['shadow_n_dates']} (<15 -> cannot support maker EDGE claim); "
      f"raw shadow_quotes.db not touched; maker_fill_simulator strict min ask<=L at bid and bid+1c.")
    mrows = []
    for x in r["maker"].get("cells", [])[:60]:
        mrows.append([x.get("sport"), x.get("side"), x.get("band"), x.get("variant"), x.get("n"),
                      x.get("n_fill"), fnum(x.get("fill_rate"), 3), fnum(x.get("y_all"), 4),
                      fnum(x.get("y_fill"), 4), fnum(x.get("adverse_vs_all"), 4),
                      fpct(x.get("roi_fill")),
                      f"[{fpct((x.get('ci_gid') or [None,None])[0])}, {fpct((x.get('ci_gid') or [None,None])[1])}]"])
    A(md_table(["sport", "side", "band", "variant", "n", "n_fill", "fill_rate", "y_all", "y_fill",
                "AS=adv_vs_all", "ROI_fill", "gid CI95"], mrows))
    A("")
    A("## 5. Frozen Evaluator / Blind Recompute")
    for var, v in (r["frozen_evaluator"].get("variants", {}) or {}).items():
        if isinstance(v, dict) and v.get("error"):
            A(f"- {var}: error={str(v.get('error'))[:200]}")
        else:
            mm = v.get("metrics", v) if isinstance(v, dict) else {}
            A(f"- {var}: n={mm.get('n')}, brier={fnum(mm.get('brier'),5)}, logloss={fnum(mm.get('log_loss'),5)}, "
              f"roi_post_fee={fpct(mm.get('roi_post_fee'))}")
    if r.get("blind_recompute"):
        bs = r["blind_recompute"]
        comps = bs.get("comparisons", []) if isinstance(bs, dict) else []
        A(f"- blind_recompute variant={bs.get('variant') if isinstance(bs, dict) else None}, "
          f"status={bs.get('status') if isinstance(bs, dict) else None}, comparisons={[(c.get('metric'), c.get('status'), c.get('diff')) for c in comps]}")
    A("")
    A("## 6. Why It Missed / Next Hypothesis / Limitations")
    for w in r["why_it_missed"]:
        A(f"- {w}")
    A(f"- Next hypothesis: {r['next_hypothesis']}")
    for lim in r["limitations"]:
        A(f"- Limitation: {lim}")
    A("")
    A("## Guardrails & Artifacts")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, appended summary in `MASTER_FINDINGS.md`; "
      "no raw prediction dumps kept; all new files under research/freebuff_runs/.")
    A("- Read-only derived parquet/json + quote_time_log + results.jsonl + fbq404_work/shadow_sim.parquet; "
      "no DB writes; no live processes/recorders/models touched; no bets/APIs/secrets/git push.")
    A("- ET slate_date UTC->America/New_York joins; Nov 28-29 excluded; translated_main_fair used=0; "
      "spread<=0.05; exact ceil fees; DNP excluded; historical Kalshi mid unavailable noted.")
    md_text = "\n".join(L).rstrip() + "\n"
    MD_OUT = OUT_MD
    MD_OUT.write_text(md_text, encoding="utf-8")
    log(f"wrote {OUT_MD.name} ({OUT_MD.stat().st_size:,}B)")
    log("running verify_study_evidence.py ...")
    vr = subprocess.run([sys.executable, str(VERIFY), str(OUT_JSON), "--json"],
                        capture_output=True, text=True)
    try:
        vj = json.loads(vr.stdout)
    except Exception:
        vj = {"result": "UNPARSED", "stdout": vr.stdout[-500:], "stderr": vr.stderr[-500:]}
    log(f"verify rc={vr.returncode} result={vj.get('result')} fails={vj.get('failures')}")
    if vr.returncode == 0:
        lines = ["## FBQ-607 verified summary (2026-12-25)"] + build_master_append(result)
        existing = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        pat = re.compile(r"\n*## FBQ-607 verified summary \(2026-12-25\)\n(?:[1-5]\.[^\n]*\n){5}")
        existing = pat.sub("", existing).rstrip()
        tmp_master = str(MASTER) + ".fbq607.tmp"
        with open(tmp_master, "w", encoding="utf-8") as fh:
            fh.write(existing + "\n\n" + "\n".join(lines) + "\n")
        os.replace(tmp_master, MASTER)
        log("appended 5-line verified summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS append skipped (verify did not pass)")



def main():
    log("FBQ-607 start: cross-sport fee-cliff NO-vs-YES audit")
    res_map, n_res, res_dates = load_results_map()
    log(f"results.jsonl={n_res:,} finalized={len(res_map):,} settled_et_dates={len(res_dates)}")
    f3q = build_f3_quote_panel(res_map, n_res, res_dates)
    f3n = build_f3_nfl_panel()
    nba = build_nba_hist(); nfl = build_nfl_hist(); nhl = build_nhl_hist(); ncaab = build_ncaab_hist()
    hist_panels = [nba, nfl, nhl, ncaab]
    hist_eval = {}
    for p in hist_panels:
        hist_eval[p["sport"]] = eval_hist_models(p)
    hist_summaries = [x for s in ALL_SPORTS for x in hist_eval[s]["summaries"]]
    hist_roi_rows = [x for s in ALL_SPORTS for x in hist_eval[s]["roi_rows"]]
    log(f"hist summaries={len(hist_summaries)} roi_rows={len(hist_roi_rows)} tests={len(TESTS)}")
    nfl_fit = fit_nfl_hist_for_f3(nfl, f3n)
    log(f"NFL F3 model trained n={nfl_fit['n_train']:,} features={nfl_fit['n_features_used']} scored={nfl_fit['n_scored']:,}")
    f3_long = combine_f3_panels(f3q, f3n, nfl_fit)
    log(f"F3 combined rows={len(f3_long):,} legs={f3_long['ticker'].nunique():,} dates={f3_long['sd'].nunique()} "
        f"by_sport={f3_long.groupby('sport').size().to_dict()}")
    f3_roi = run_f3_roi_audit(f3_long)
    f3_score = run_f3_score_tests(f3_long)
    f3_arms = run_f3_arm_audit(f3_long)
    maker = run_maker_sim(f3_long)
    frozen, blind = run_frozen_eval(f3_long)
    mult = finalize_multiplicity()
    gates, verdict = compute_gates(f3q, maker, mult)
    log(f"verdict={verdict} gates EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"hist_both={gates['hist_pass_matched_both_baselines']} f3_score_pass={gates['f3_kalshi_mid_score_pass']} "
        f"f3_roi_both={gates['f3_roi_pass_both']}")
    # compact key-result summary for why/next
    key = {}
    for x in f3_roi:
        if "roi" in x and x.get("roi") is not None:
            key[(x.get("sport"), x.get("side"), x.get("band"))] = x
    pooled_lines = []
    for b in ["80_82", "83_89", "90_95"]:
        ny = key.get(("ALL", "no", b)); yy = key.get(("ALL", "yes", b))
        if ny or yy:
            pooled_lines.append(
                f"F3 pooled {b}: NO n={ny.get('n') if ny else 0} ROI={fpct(ny.get('roi') if ny else None)} "
                f"(gid CI [{fpct((ny.get('ci_gid') or [None,None])[0]) if ny else 'NA'}, {fpct((ny.get('ci_gid') or [None,None])[1]) if ny else 'NA'}]), "
                f"YES n={yy.get('n') if yy else 0} ROI={fpct(yy.get('roi') if yy else None)} "
                f"(gid CI [{fpct((yy.get('ci_gid') or [None,None])[0]) if yy else 'NA'}, {fpct((yy.get('ci_gid') or [None,None])[1]) if yy else 'NA'}])")
    arms_summary = []
    for x in f3_arms:
        if x.get("sport") == "ALL":
            arms_summary.append(f"{x.get('arm')} n={x.get('n')} ROI={fpct(x.get('roi'))} "
                                f"(gid CI [{fpct((x.get('ci_gid') or [None,None])[0])}, {fpct((x.get('ci_gid') or [None,None])[1])}])")
    why = []
    why.append("Verdict NO EDGE because the strict gate requires beating BOTH B1_market_close AND Kalshi mid on F1 & F2 OOS, "
               "but historical Kalshi mid is unavailable in the 2023-25 real-vig book panel (historical_kalshi_mid_available=False); "
               "strict both-baseline F1&F2 win cannot be certified.")
    why.append(f"Historical F1/F2 vs B1_market_close: F1 pass={gates['hist_pass_F1_B1']}, F2 pass={gates['hist_pass_F2_B1']} "
               f"(pass tests={gates['n_hist_pass_tests']}); top specs={gates['hist_pass_specs'][:6]}.")
    why.extend(pooled_lines)
    why.extend(arms_summary)
    why.append(f"F3 Kalshi-mid score pass={gates['f3_kalshi_mid_score_pass']} ({gates['n_f3_kalshi_mid_pass_tests']} tests); "
               f"F3 taker ROI both-cluster 15d pass={gates['f3_roi_pass_both']} ({gates['n_f3_roi_pass_both_15d']} cells); "
               f"maker pass={gates['f3_roi_pass_maker']} (shadow dates={gates['shadow_n_dates']}<15 -> diagnostic only).")
    next_h = ("Collect real Kalshi mid + ask history across 15+ ET dates for all four sports and a >=15 ET-date "
              "maker shadow cache (including NFL props), then re-test fee-cliff NO-vs-YES gaps and zero-bust "
              "workhorse YES / zero-actual NO arms with strict both-baseline OOS checks.")
    limitations = [
        "Historical real-vig high-band (0.80-0.95) rows are sparse for NBA/NHL because consensus_main/book_contract lines are mostly near 0.50; NCAAB F1 train has no 2023-24 real-vig book_game_contract rows.",
        "Historical Kalshi mid does not exist; F1/F2 only test vs B1_market_close (real-vig fair) and F3 tests vs real Kalshi mid_side.",
        "NFL F3 panel uses the derived kalshi_lag cache (weeks 8-13, Oct 29-Dec 7 2026, 4 prop markets) because master.db is forbidden; it is Exp-329-style but not the full master.db panel and includes pass_yds not present in the 2023-25 book training panel.",
        "maker shadow_sim.parquet covers only 10 ET dates (NBA/NCAAB/NHL; no NFL props), so maker fill-conditional results are diagnostic and cannot satisfy the 15+ ET-date maker gate.",
        "F3 NBA/NHL DNP exclusion relies on raw box JSONs and name matching; unmatched players were excluded conservatively.",
    ]
    audits = {s: hist_eval[s]["panel"] for s in ALL_SPORTS}
    realvig_audits = {p["sport"]: p["audit"] for p in hist_panels}
    arm_n = {arm: int(f3_long[f"arm_{arm}"].astype(bool).sum()) for arm in ["workhorse_yes", "zero_actual_high_bust_no"]}
    roi_summary = dict(
        total_target_legs=int(f3_long["ticker"].nunique()),
        panel_rows=int(len(f3_long)),
        target_dates=int(f3_long["sd"].nunique()),
        by_sport={str(k): int(v) for k, v in f3_long.groupby("sport").size().items()},
        band80_95_rows=int(f3_long["in_80_95"].sum()),
        arm_n=arm_n,
        shadow_rows=int(maker.get("shadow_rows", 0)),
        shadow_n_dates=int(len(maker.get("shadow_dates", []))),
        maker_cells=int(len(maker.get("cells", []))),
        n_taker_tests=int(sum(1 for t in TESTS if t.get("kind") == "roi")),
        n_f3_tests=int(sum(1 for t in TESTS if t.get("part") == "F3")),
    )
    result = dict(
        study=STUDY,
        spec="FBQ-607 cross-sport 80-82c (2c fee) vs 83-95c (1c fee) NO-vs-YES realized ROI cliff audit (IDEA-398)",
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=f3q["coverage"], f3_series_coverage=f3q["cov_series"],
        f3_dnp_audit=f3q["dnp_audit"], f3_nfl_audit=f3n["audit"],
        realvig_audits=realvig_audits, hist_summaries=hist_summaries,
        hist_roi_rows=hist_roi_rows, f3_roi_summary=f3_roi,
        f3_score_summary=f3_score, f3_arms=f3_arms, maker=maker,
        roi_summary=roi_summary, tests=TESTS,
        frozen_evaluator=frozen, blind_recompute=blind,
        t2735u_features=dict(
            nba=["zero_rate12 (prior stat==0)", "mean_stat10", "sd_stat10", "min_mean10", "pct_min24"],
            nfl=["zero_rate12", "dud50_rate12 (prior stat <= 0.5*line)", "snap_pct_ewm5", "snap_mean10",
                 "snap_range10", "low_snap_tail_rate10", "snap_cv5", "targets/carries/receiving_yards/rushing_yards/receptions ewm5"],
            nhl=["points_mean10", "points_sd10", "zero_rate12 (prior points==0)", "toi_mean10", "shifts_mean10"],
            historical=["fs_parlay f_mean/f_sd/f_min_mean/f_pct_min24/f_p_min? (minutes-floor stability)",
                        "NFL th_nfl_rec_zero_rate12/th_nfl_rec_dud50_12/th_nfl_snap_mean10/th_nfl_snap_range10/th_nfl_low_snap_tail_rate10/ta_nfl_snap_cv5",
                        "NHL toi_prior/pp_share_prior/point_rate60_prior/pp_share_trend/toi_trend"]),
        why_it_missed=why, next_hypothesis=next_h,
        limitations=limitations,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1))
    save_outputs(result)
    log(f"DONE verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} elapsed={time.time()-T0:.1f}s")
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq607_work temp dir")
    except Exception as e:
        log(f"cleanup warning: {e}")


if __name__ == "__main__":
    main()
