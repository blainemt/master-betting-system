#!/usr/bin/env python3
"""FBQ-770: Explicit mixture distributions for alternate-line ladders.

Research only. Read-only derived parquet/pkl/jsonl and read-only SQLite
(data/odds_hist.db?mode=ro only). No live wiring, bets/APIs/secrets, no
processes touched, no git commit/push. Writes only under research/freebuff_runs/.

Hypotheses
----------
H1_NBA: explicit two-component minutes mixture (normal vs shortened playing
        time) improves NBA alternate points/3PM/rebounds ladder calibration vs
        a single smooth density (anchored Gaussian / NB2) and market.
H2_NFL: two-component usage-state mixture (early-down/leading script vs
        trailing script) improves NFL upper-tail yardage ladder calibration.
H2_NBA_ROLE: hierarchical pooling of stat/shot-attempt dispersion by lineup
        role reduces errors for players with fewer prior games.
H3_ANCHOR_SHARED: anchoring every alternate rung to the market main-line
        probability with one shared minutes mixture across pts/3PM/rebounds
        yields joint ladder coherence (0 inversions).
Creative (t2735u): (C1) DuckDB odds_hist / quote_time_log main-line market
        move; (C2) NBA PBP rotation quick-hook prior; (C3) NFL PBP trailing
        script usage prior; strict walk-forward OOS with BH/Holm.
Guardrails (CoS-064): translated_main_fair never used; real-vig consensus_main /
book_contract and real Kalshi Dec-2026 asks only; ET slate_date joins; full F3
coverage; exact ceil fee ceil(7*p*(1-p))/100; spread<=0.05; DNP/scalar excluded;
maker diagnostic via fbq404_work/shadow_sim.parquet (diagnostic only unless
15+ ET dates); frozen_evaluator + blind_recompute verification; raw OOS preds
deleted after verification for non-winners.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, gammaln, logit
from scipy.stats import norm, nbinom

T0 = time.time()
STUDY = "FBQ-770"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq770_prob_mixture_minutes_yardage_ladders"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
NBA_BASE = HERE / "fs_nba_base.parquet"
LEGS = HERE / "fs_parlay_legs.parquet"
NFL_DS = HERE / "fs_nfl_dataset.parquet"
BOX_PKL = HERE / "fbq491_work/box_all.pkl"
ODDS_DB = ROOT / "data/odds_hist.db"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
SLIM_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
RAW_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")
NFL_PBP_2025 = ROOT / "research/ideas/data_dig/clean/nfl_play_by_play_2025.parquet"

SMOKE = "--smoke" in sys.argv
if SMOKE:
    OUT_JSON = HERE / f"{STEM}_smoke.json"
    OUT_MD = HERE / f"{STEM}_smoke.md"
    OUT_PREDS = HERE / f"{STEM}_smoke_preds.csv"
WORK = HERE / "fbq770_work_smoke" if SMOKE else HERE / "fbq770_work"
SEED = 7702026
B_BOOT = 200 if SMOKE else 2000
TAKER = 0.07
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
MIN_F3_DATES = 15
MIN_LEGS_GATE = 23000
MIN_CELL_N = 100 if SMOKE else 200
MIN_ROI_N = 50
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_SEASONS = ["2023-24", "2024-25", "2025-26"]
NBA_STATS = ["pts", "tpm", "reb", "ast"]
PRIMARY_NBA = ["pts", "tpm", "reb"]
NFL_MARKETS = ["rec_yds", "rec", "rush_yds"]
NFL_STAT_COL = {"rec": "receptions", "rec_yds": "receiving_yards", "rush_yds": "rushing_yards"}
F3_SERIES = {"KXNBAPTS": "pts", "KXNBAAST": "ast", "KXNBAREB": "reb", "KXNBA3PT": "tpm"}
WORK.mkdir(parents=True, exist_ok=True)


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def clean(obj):
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return clean(obj.tolist())
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, Path):
        return str(obj)
    return obj


def git_tracked(path: Path) -> bool:
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)],
                           cwd=str(ROOT), capture_output=True, text=True, timeout=30)
        return r.returncode == 0
    except Exception:
        return False


for _p in (OUT_MD, OUT_JSON, OUT_PREDS):
    if _p.exists() and git_tracked(_p):
        raise SystemExit(f"NO-OVERWRITE GUARD: {_p} is git-tracked; stopping cleanly.")


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().strip()
    return re.sub(r"[^a-z ]", "", s).replace("  ", " ")


def nfl_name_key(s):
    """Normalize PBP 'A.Kamara' and dataset 'Alvin Kamara' to 'akamara'."""
    t = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[^a-z .']", " ", t).replace(".", " ").replace("'", "")
    toks = [x for x in t.split() if x]
    suf = {"jr", "sr", "ii", "iii", "iv", "v"}
    while len(toks) > 1 and toks[-1] in suf:
        toks = toks[:-1]
    if not toks:
        return ""
    return toks[0][0] + toks[-1]


def fnum(x, nd=4):
    if x is None:
        return "n/a"
    try:
        v = float(x)
    except Exception:
        return str(x)
    return f"{v:.{nd}f}" if math.isfinite(v) else "n/a"


def fmt_ci(ci, nd=4):
    if not ci or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{float(ci[0]):+.{nd}f},{float(ci[1]):+.{nd}f}]"


def _codes(vals):
    _, c = np.unique(np.asarray([str(v) for v in vals]), return_inverse=True)
    return c, (int(c.max()) + 1 if len(c) else 0)


def _ci95(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return [None, None]
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


def bh_adjust(pvals):
    p = np.asarray([np.nan if v is None else float(v) for v in pvals], float)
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
    p = np.asarray([np.nan if v is None else float(v) for v in pvals], float)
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


def logloss_vec(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def cluster_boot_paired(y, p_mod, p_base, gid, date, B=B_BOOT, seed=SEED):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    pb = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    d_br = (pm - y) ** 2 - (pb - y) ** 2
    d_ll = logloss_vec(y, pm) - logloss_vec(y, pb)
    out = {"n": int(len(y)), "d_brier": float(np.mean(d_br)) if len(y) else None,
           "d_ll": float(np.mean(d_ll)) if len(y) else None,
           "ci_gid": {"d_brier": [None, None], "d_ll": [None, None]},
           "ci_date": {"d_brier": [None, None], "d_ll": [None, None]},
           "p_gid": {"d_brier": None, "d_ll": None},
           "p_date": {"d_brier": None, "d_ll": None},
           "p_cons": {"d_brier": None, "d_ll": None},
           "ci_excl0": {"d_brier": False, "d_ll": False}}
    if len(y) < 30:
        return out
    for tag, cl, sd in [("gid", gid, seed + 11), ("date", date, seed + 23)]:
        codes, C = _codes(cl)
        if C < 2:
            continue
        sb = np.bincount(codes, weights=d_br, minlength=C)
        sl = np.bincount(codes, weights=d_ll, minlength=C)
        cn = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(sd)
        idx = rng.integers(0, C, size=(B, C))
        cb = cn[idx].sum(1)
        bb = sb[idx].sum(1) / np.maximum(cb, 1)
        bl = sl[idx].sum(1) / np.maximum(cb, 1)
        out[f"ci_{tag}"] = {"d_brier": _ci95(bb), "d_ll": _ci95(bl)}
        out[f"p_{tag}"] = {"d_brier": float((np.sum(bb >= 0) + 1) / (B + 1)),
                           "d_ll": float((np.sum(bl >= 0) + 1) / (B + 1))}
    for k in ("d_brier", "d_ll"):
        pg, pd_ = out["p_gid"][k], out["p_date"][k]
        out["p_cons"][k] = (max(pg, pd_) if (pg is not None and pd_ is not None) else None)
        out["ci_excl0"][k] = bool(out["ci_gid"][k][1] is not None
                                  and out["ci_gid"][k][1] < 0
                                  and out["ci_date"][k][1] is not None
                                  and out["ci_date"][k][1] < 0)
    return out


def cluster_boot_roi(profit, cost, gid, date, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    sp_tot = float(np.sum(profit))
    sc_tot = float(np.sum(cost))
    out = {"n": int(len(profit)), "cost_sum": sc_tot, "profit_sum": sp_tot,
           "roi": float(sp_tot / sc_tot) if sc_tot > 0 else None,
           "ci_gid": [None, None], "ci_date": [None, None],
           "p_le0_gid": None, "p_le0_date": None, "p_cons": None, "ci_pos": False}
    if len(profit) < 10:
        return out
    for tag, cl, sd in [("gid", gid, seed + 31), ("date", date, seed + 37)]:
        codes, C = _codes(cl)
        if C < 2:
            continue
        sp = np.bincount(codes, weights=profit, minlength=C)
        sc = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(sd)
        idx = rng.integers(0, C, size=(B, C))
        rb = sp[idx].sum(1) / np.maximum(sc[idx].sum(1), 1e-12)
        out[f"ci_{tag}"] = _ci95(rb)
        out[f"p_le0_{tag}"] = float((np.sum(rb <= 0) + 1) / (B + 1))
    vals = [x for x in (out["p_le0_gid"], out["p_le0_date"]) if x is not None]
    out["p_cons"] = float(max(vals)) if vals else None
    out["ci_pos"] = bool(out["ci_gid"][0] is not None and out["ci_gid"][0] > 0
                         and out["ci_date"][0] is not None and out["ci_date"][0] > 0)
    return out


def flat_taker_fee(p):
    a = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(np.round(TAKER * a * (1.0 - a) * 100.0, 6) - 1e-9) / 100.0


# ------------------------- distribution helpers -------------------------
def nb2_sf(x, mu, r):
    x, mu, r = np.broadcast_arrays(np.asarray(x, float), np.asarray(mu, float),
                                   np.asarray(r, float))
    mu = np.clip(mu, 1e-4, 1e5)
    r = np.maximum(r, 0.2)
    k = np.floor(x + 1e-6) + 1.0
    out = np.ones_like(x, dtype=float)
    ok = k > 0
    if np.any(ok):
        p = r[ok] / (r[ok] + mu[ok])
        out[ok] = nbinom.sf(k[ok] - 1, r[ok], p)
    out = np.where(np.isfinite(out), out, np.where(x <= 0, 1.0, 0.0))
    return np.clip(out, 1e-9, 1 - 1e-9)


def nb2_logpmf(y, mu, r):
    y = np.maximum(np.asarray(y, float), 0.0)
    mu = np.clip(np.asarray(mu, float), 1e-3, 1e5)
    r = np.maximum(np.asarray(r, float), 0.2)
    y, mu, r = np.broadcast_arrays(y, mu, r)
    return (gammaln(y + r) - gammaln(r) - gammaln(y + 1.0)
            + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu)))


def mix_anchor(x, Lm, pm, mu_a, mu_b, r, w_a):
    """Two-component NB2 mixture anchored by location shift at main line.
    w_a is weight on component a; survival at Lm equals pm by construction."""
    x = np.asarray(x, float)
    Lm = np.asarray(Lm, float)
    pm = np.clip(np.asarray(pm, float), 1e-6, 1 - 1e-6)
    w = np.clip(np.asarray(w_a, float), 1e-6, 1 - 1e-6)
    mu_a = np.clip(np.asarray(mu_a, float), 0.05, 1e4)
    mu_b = np.clip(np.asarray(mu_b, float), 0.05, 1e4)
    r = np.maximum(np.asarray(r, float), 0.2)

    def S(xx):
        return w * nb2_sf(xx, mu_a, r) + (1 - w) * nb2_sf(xx, mu_b, r)

    sc = np.sqrt(np.maximum(np.maximum(mu_a, mu_b) + np.maximum(mu_a, mu_b) ** 2 / r, 1.0))
    lo = np.minimum(mu_a, mu_b) - 10.0 * sc - 10.0
    hi = np.maximum(mu_a, mu_b) + 14.0 * sc + 25.0
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        gt = S(mid) > pm
        lo = np.where(gt, mid, lo)
        hi = np.where(gt, hi, mid)
    x0 = 0.5 * (lo + hi)
    return np.clip(S(x - Lm + x0), 1e-6, 1 - 1e-6)


def gauss_anchor(x, Lm, pm, s):
    x = np.asarray(x, float)
    Lm = np.asarray(Lm, float)
    pm = np.clip(np.asarray(pm, float), 1e-6, 1 - 1e-6)
    s = np.maximum(np.asarray(s, float), 1e-3)
    a = Lm - s * norm.ppf(1 - pm)
    return np.clip(norm.sf((x - a) / s), 1e-6, 1 - 1e-6)


def nb2_anchor(x, Lm, pm, r, mu_ref=None):
    x = np.asarray(x, float)
    Lm = np.asarray(Lm, float)
    pm = np.clip(np.asarray(pm, float), 1e-6, 1 - 1e-6)
    r = np.maximum(np.asarray(r, float), 0.2)
    if mu_ref is None:
        mu_ref = np.full(len(x), 10.0)
    mu_ref = np.clip(np.asarray(mu_ref, float), 0.05, 1e4)
    kL = np.floor(Lm + 1e-6) + 1.0
    lo = np.maximum(mu_ref * 0.001, 0.01)
    hi = np.maximum(mu_ref * 50.0, np.abs(Lm) * 4.0 + 200.0)
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        surv = nb2_sf(Lm, mid, r)
        up = surv > pm
        lo = np.where(up, lo, mid)
        hi = np.where(up, mid, hi)
    mu = np.clip(0.5 * (lo + hi), 1e-2, 1e5)
    return nb2_sf(x, mu, r)


def fit_logit_offset(X, y, off, l2=1e-3, maxiter=100):
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    y = np.asarray(y, float)
    off = np.asarray(off, float)
    k = X.shape[1]

    def obj(b):
        eta = np.clip(off + X @ b, -50, 50)
        mu = expit(eta)
        ll = np.sum(y * (-np.logaddexp(0.0, -eta)) + (1 - y) * (-np.logaddexp(0.0, eta)))
        pen = 0.5 * l2 * np.sum(b ** 2)
        g = X.T @ (y - mu) - l2 * b
        return -ll + pen, -g

    res = minimize(obj, np.zeros(k), jac=True, method="L-BFGS-B",
                   options={"maxiter": maxiter, "ftol": 1e-12})
    return res.x


def apply_logit_offset(X, p_base, b):
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    eta = logit(np.clip(p_base, 1e-5, 1 - 1e-5)) + X @ np.asarray(b, float)
    return np.clip(expit(np.clip(eta, -50, 50)), 1e-6, 1 - 1e-6)


def ladder_coherence(df, cols, label):
    out = {"label": label, "ladders": 0, "pairs": 0,
           "inversions": {c: 0 for c in cols},
           "ladders_with_inversion": {c: 0 for c in cols}}
    if len(df) == 0:
        return out
    gcols = ["sport", "gid", "player", "market_code"]
    if "group_key" in df.columns and label.startswith("F3"):
        gcols = ["sport", "group_key"]
    for _, g in df.groupby(gcols, sort=False):
        if len(g) < 2:
            continue
        out["ladders"] += 1
        gs = g.sort_values("line")
        for c in cols:
            if c not in gs.columns:
                continue
            v = pd.to_numeric(gs[c], errors="coerce").to_numpy(float)
            if not np.all(np.isfinite(v)):
                continue
            out["pairs"] += int(len(v) - 1)
            bad = int(np.sum(v[1:] > v[:-1] + 1e-9))
            out["inversions"][c] += bad
            out["ladders_with_inversion"][c] += int(bad > 0)
    return out


# ===========================================================================
# Data loading
# ===========================================================================
def load_nba_hist():
    log("loading NBA fs_nba_base main + odds_hist.db read-only alt consensus ...")
    con = duckdb.connect()
    base = con.execute(f"""
        SELECT gid, pid, date_et, season, stat, player, posg_pf, line, nv_over, po, pu,
               actual, min, mean_stat, sd_stat, min_mean, p_min_lt24, min_sd,
               starter_pf, blowout_sens, b2b, rest_days, n_prior
        FROM read_parquet('{NBA_BASE}')
    """).fetchdf()
    con.close()
    base["date"] = base["date_et"].astype(str).str[:10]
    base["player_norm"] = base["player"].map(norm_name)
    base["market_code"] = base["stat"].astype(str)
    numc = ["line", "nv_over", "po", "pu", "actual", "min", "mean_stat", "sd_stat",
            "min_mean", "p_min_lt24", "min_sd", "starter_pf", "blowout_sens",
            "b2b", "rest_days", "n_prior"]
    for c in numc:
        base[c] = pd.to_numeric(base[c], errors="coerce")
    n0 = len(base)
    base = base[base["actual"].notna() & base["line"].notna()
                & base["nv_over"].between(1e-4, 1 - 1e-4)
                & base["po"].between(1e-4, 1 - 1e-4)
                & (base["min"].fillna(1) > 0)].copy()
    base = base[~base["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    base = base[(base["po"] - base["nv_over"]).abs() > 1e-9].copy()
    base["spread_proxy"] = (base["po"] - base["nv_over"]).abs()
    n_spread = int((base["spread_proxy"] > SPREAD_MAX).sum())
    base = base[base["spread_proxy"] <= SPREAD_MAX].copy()
    base["position"] = base["posg_pf"].fillna("U").astype(str)
    base["fair"] = base["nv_over"]
    base["ask"] = base["po"]
    base["hit"] = (base["actual"] > base["line"]).astype(int)
    base["main_line"] = base["line"]
    base["p_main"] = base["nv_over"]
    base["is_main"] = True
    base["alt_dist"] = 0.0
    base["source"] = "nba_base_consensus_main"
    base["player"] = base["player_norm"]
    cols = ["source", "season", "date", "gid", "pid", "player", "market_code", "position",
            "line", "actual", "hit", "fair", "ask", "is_main", "main_line", "p_main",
            "alt_dist", "spread_proxy", "mean_stat", "sd_stat", "min", "min_mean",
            "p_min_lt24", "min_sd", "starter_pf", "blowout_sens", "b2b", "rest_days",
            "n_prior", "posg_pf"]
    base_main = base[cols].copy()

    audit = {"base_rows_total": int(n0), "base_rows_kept": int(len(base_main)),
             "base_rows_spread_dropped": n_spread, "translated_main_fair_used": 0}
    try:
        sq = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        raw = pd.read_sql_query(
            "SELECT event_id, commence_time, book, market, player, line, over_price, "
            "under_price, snapshot_ts FROM prop_lines WHERE sport='basketball_nba'", sq)
        sq.close()
        audit["odds_prop_lines_rows"] = int(len(raw))
        audit["odds_events"] = int(raw["event_id"].nunique())
        audit["odds_books"] = int(raw["book"].nunique())
        raw["ct"] = pd.to_datetime(raw["commence_time"], utc=True, errors="coerce")
        raw["st"] = pd.to_datetime(raw["snapshot_ts"], utc=True, errors="coerce")
        raw["line"] = pd.to_numeric(raw["line"], errors="coerce")
        raw = raw[raw["ct"].notna() & raw["st"].notna() & raw["line"].notna()
                  & (raw["st"] < raw["ct"])].copy()
        op = pd.to_numeric(raw["over_price"], errors="coerce")
        up = pd.to_numeric(raw["under_price"], errors="coerce")
        dec_o = np.where(op > 0, op / 100.0 + 1.0, 100.0 / np.abs(op) + 1.0)
        dec_u = np.where(up > 0, up / 100.0 + 1.0, 100.0 / np.abs(up) + 1.0)
        po = 1.0 / dec_o
        pu = 1.0 / dec_u
        raw["nv_over"] = po / (po + pu)
        raw["raw_over"] = po
        keys = ["event_id", "player", "market", "line", "book"]
        raw = raw.sort_values("st")
        first = raw.groupby(keys, as_index=False).head(1)[keys + ["nv_over"]].rename(
            columns={"nv_over": "first_nv"})
        last = raw.groupby(keys, as_index=False).tail(1)[keys + ["nv_over", "raw_over", "ct"]].rename(
            columns={"nv_over": "last_nv", "raw_over": "raw_over_last"})
        bl = last.merge(first, on=keys, how="inner")
        bl["move_book"] = bl["last_nv"] - bl["first_nv"]
        g = bl.groupby(["event_id", "player", "market", "line"]).agg(
            nbooks=("book", "nunique"), fair=("last_nv", "median"),
            raw_over=("raw_over_last", "median"), first_fair=("first_nv", "median"),
            last_std=("last_nv", "std"), move_med=("move_book", "median"),
            ct=("ct", "first")).reset_index()
        g["vig_half"] = g["raw_over"] - g["fair"]
        g["date"] = g["ct"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        g["utc_date"] = g["ct"].dt.strftime("%Y-%m-%d")
        audit["et_differs_from_utc_slice_share"] = float((g["date"] != g["utc_date"]).mean())
        audit["consensus_lines"] = int(len(g))
        audit["consensus_lines_ge2books"] = int((g["nbooks"] >= 2).sum())
        g = g[(g["nbooks"] >= 2) & g["fair"].between(1e-4, 1 - 1e-4)
              & (g["vig_half"] <= SPREAD_MAX)].copy()
        audit["consensus_lines_kept_ge2books_spread"] = int(len(g))
        g["player_norm"] = g["player"].map(norm_name)
        g["market_code"] = g["market"].map(
            {"player_points": "pts", "player_rebounds": "reb",
             "player_assists": "ast", "player_threes": "tpm"})
        g = g[g["market_code"].notna()].copy()
        g["_md"] = (g["fair"] - 0.5).abs()
        main_map = (g.sort_values(["event_id", "player_norm", "market_code", "_md"])
                    .drop_duplicates(["event_id", "player_norm", "market_code"])
                    [["event_id", "player_norm", "market_code", "move_med"]]
                    .rename(columns={"move_med": "mkt_move"}))
        g = g.merge(main_map, on=["event_id", "player_norm", "market_code"], how="left")
        bkey = base[["date", "player_norm", "market_code", "gid", "pid", "season", "position",
                     "posg_pf", "actual", "line", "nv_over", "mean_stat", "sd_stat", "min_mean",
                     "p_min_lt24", "min_sd", "starter_pf", "blowout_sens", "b2b", "rest_days",
                     "n_prior"]].drop_duplicates(["date", "player_norm", "market_code"])
        bkey = bkey.rename(columns={"line": "main_line", "nv_over": "p_main"})
        m = g.merge(bkey, on=["date", "player_norm", "market_code"], how="inner")
        audit["matched_consensus_lines"] = int(len(m))
        audit["matched_ladders"] = int(m.groupby(["gid", "market_code"]).ngroups)
        alt = m[(m["line"] - m["main_line"]).abs() > 1e-6].copy()
        audit["matched_main_line_rows"] = int(len(m) - len(alt))
        alt = alt.sort_values(["gid", "market_code", "line", "nbooks"],
                              ascending=[True, True, True, False])
        alt = alt.drop_duplicates(["gid", "market_code", "line"], keep="first")
        alt["source"] = "odds_hist_consensus_alt"
        alt["player"] = alt["player_norm"]
        alt["hit"] = (alt["actual"] > alt["line"]).astype(int)
        alt["ask"] = alt["raw_over"]
        alt["spread_proxy"] = alt["vig_half"]
        alt["alt_dist"] = (alt["line"] - alt["main_line"]).abs()
        alt["is_main"] = False
        alt["fair"] = alt["fair"].astype(float)
        alt["p_main"] = alt["p_main"].astype(float)
        alt["min"] = np.nan
        if "mkt_move" not in alt.columns:
            alt["mkt_move"] = np.nan
        audit["alt_rows_kept"] = int(len(alt))
        audit["alt_ladders_kept"] = int(alt.groupby(["gid", "market_code"]).ngroups)
        audit["alt_by_market"] = {str(k): int(v) for k, v in alt.groupby("market_code").size().items()}
        audit["alt_by_season"] = {str(k): int(v) for k, v in alt.groupby("season").size().items()}
        cols2 = cols + ["mkt_move"]
        alt2 = alt.reindex(columns=cols2, fill_value=np.nan)
        out = pd.concat([base_main.assign(mkt_move=np.nan), alt2], ignore_index=True)
    except Exception as exc:
        audit["error"] = str(exc)[:300]
        log(f"odds_hist alt loader error: {exc}")
        out = base_main.assign(mkt_move=np.nan)
    out["sport"] = "NBA"
    log(f"NBA hist rows={len(out)} main={int(out.is_main.sum())} alt={int((~out.is_main).sum())}")
    return out.reset_index(drop=True), audit


def load_nfl_hist():
    log("loading NFL fs_parlay_legs book_contract real-vig ladders + causal priors ...")
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    trans = int(con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{LEGS}') WHERE price_source='translated_main_fair'").fetchone()[0])
    df = con.execute(f"""
        SELECT sport, season, date, gid, player_key, market, line, alt_dist, ask, fair, hit, actual,
               f_ewm5_stat, f_target_share, f_wopr, f_route, f_snap, f_spread, f_total,
               f_implied, f_abs_spread, f_is_rb, f_is_wr, f_is_te, f_is_qb, f_rest,
               f_wind, f_temp, f_is_conf, f_neutral, f_ewm5_usage
        FROM read_parquet('{LEGS}')
        WHERE price_source='book_contract' AND side='YES' AND sport='NFL'
    """).fetchdf()
    ds = con.execute(f"""
        SELECT gid, player_name, date, season, position, targets, carries, receptions,
               receiving_yards, rushing_yards, target_share, air_yards_share, wopr,
               route_proxy, snap_pct, team_pass_rate_ewm5
        FROM read_parquet('{NFL_DS}')
    """).fetchdf()
    con.close()
    audit = {"translated_main_fair_rows_available_banned": trans, "translated_main_fair_used": 0}
    df["date"] = df["date"].astype(str).str[:10]
    numc = ["line", "alt_dist", "ask", "fair", "hit", "actual", "f_ewm5_stat",
            "f_target_share", "f_wopr", "f_route", "f_snap", "f_spread", "f_total",
            "f_implied", "f_abs_spread", "f_is_rb", "f_is_wr", "f_is_te", "f_is_qb",
            "f_rest", "f_wind", "f_temp", "f_is_conf", "f_neutral", "f_ewm5_usage"]
    for c in numc:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    n0 = len(df)
    df = df[df["fair"].between(1e-4, 1 - 1e-4) & df["ask"].between(1e-4, 1 - 1e-4)
            & df["hit"].isin([0, 1]) & df["line"].notna() & df["actual"].notna()].copy()
    df = df[(df["ask"] - df["fair"]).abs() > 1e-9].copy()
    df["spread_proxy"] = (df["ask"] - df["fair"]).abs()
    n_spread = int((df["spread_proxy"] > SPREAD_MAX).sum())
    df = df[df["spread_proxy"] <= SPREAD_MAX].copy()
    df = df[~df["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    df["market_code"] = df["market"].map(
        {"player_reception_yds": "rec_yds", "player_receptions": "rec",
         "player_rush_yds": "rush_yds"})
    df = df[df["market_code"].notna()].copy()
    df["player"] = df["player_key"].map(norm_name)
    df["pn"] = df["player"].map(nfl_name_key)
    df = df.sort_values(["gid", "player", "market_code", "line", "fair"])
    df = df.drop_duplicates(["gid", "player", "market_code", "line"], keep="first")
    df["abs_alt"] = df["alt_dist"].abs().fillna(1e9)
    df["_fdist"] = (df["fair"] - 0.5).abs()
    main = (df.sort_values(["abs_alt", "_fdist"])
              .drop_duplicates(["gid", "player", "market_code"])
              [["gid", "player", "market_code", "line", "fair"]]
              .rename(columns={"line": "main_line", "fair": "p_main"}))
    df = df.merge(main, on=["gid", "player", "market_code"], how="left")
    df["is_main"] = (df["line"] - df["main_line"]).abs() <= 1e-6
    df["hit"] = df["hit"].astype(int)
    df["source"] = "book_contract"
    df["alt_dist"] = df["abs_alt"].replace(1e9, np.nan)
    df = df[~df[["main_line", "p_main"]].isna().any(axis=1)].copy()

    # causal prior mean/sd from fs_nfl_dataset (all prior games, shift 1)
    ds["pn"] = ds["player_name"].map(nfl_name_key)
    ds["date"] = ds["date"].astype(str).str[:10]
    ds = ds.sort_values(["pn", "date", "gid"])
    for mk, col in NFL_STAT_COL.items():
        col = str(col)
        g = ds.groupby("pn", sort=False)[col]
        ds[f"pmean_{mk}"] = g.transform(lambda s: s.shift(1).expanding(min_periods=2).mean())
        ds[f"psd_{mk}"] = g.transform(lambda s: s.shift(1).expanding(min_periods=2).std())
    ds = ds.drop_duplicates(["gid", "pn"])
    feat_cols = ["gid", "pn"] + [f"pmean_{mk}" for mk in NFL_MARKETS] + \
                [f"psd_{mk}" for mk in NFL_MARKETS] + ["position", "target_share", "wopr",
                                                      "route_proxy", "snap_pct", "team_pass_rate_ewm5"]
    df = df.merge(ds[feat_cols], on=["gid", "pn"], how="left")
    df["role"] = np.where(df["f_is_rb"].fillna(0) > 0.5, "RB",
                  np.where(df["f_is_wr"].fillna(0) > 0.5, "WR",
                  np.where(df["f_is_te"].fillna(0) > 0.5, "TE", "OTHER")))
    for mk in NFL_MARKETS:
        pm = 0.5 * df["f_ewm5_stat"] + 0.5 * df[f"pmean_{mk}"]
        df[f"pm_{mk}"] = pm.fillna(df["f_ewm5_stat"])
        df[f"psd_{mk}"] = df[f"psd_{mk}"]
    df["spread_proxy"] = df["spread_proxy"].astype(float)
    audit.update({
        "book_contract_yes_rows_total": int(n0), "rows_kept": int(len(df)),
        "rows_spread_dropped": n_spread, "main_rows": int(df["is_main"].sum()),
        "alt_rows": int((~df["is_main"]).sum()),
        "by_season_market": {f"{k[0]}|{k[1]}": int(v)
                             for k, v in df.groupby(["season", "market_code"]).size().items()},
        "alt_upper_rows": int((df["line"] > df["main_line"]).sum()),
    })
    df["sport"] = "NFL"
    log(f"NFL hist rows={len(df)} main={int(df.is_main.sum())} alt={int((~df.is_main).sum())}")
    return df.reset_index(drop=True), audit


def build_f3_panel():
    log("building F3 Dec-2026 real Kalshi NBA prop ladders from quote_time_log + results.jsonl ...")
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    con.execute("""
        CREATE TEMP TABLE res AS
        SELECT ticker, any_value(result) AS result
        FROM read_json_auto(?)
        WHERE result IN ('yes', 'no')
        GROUP BY ticker
    """, [str(RESULTS_JSONL)])
    n_results = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?)", [str(RESULTS_JSONL)]).fetchone()[0])
    n_scalar = int(con.execute(
        "SELECT COUNT(*) FROM read_json_auto(?) WHERE result='scalar'", [str(RESULTS_JSONL)]).fetchone()[0])
    glob_sql = f"""
        WITH x AS (
          SELECT ticker, LOWER(side) side, game_start_utc, snapshot_ts_utc, snapshot_id,
                 CAST(ask AS DOUBLE) ask, CAST(bid AS DOUBLE) bid,
                 CAST(yes_bid AS DOUBLE) yb, CAST(yes_ask AS DOUBLE) ya,
                 row_number() OVER (PARTITION BY ticker, LOWER(side)
                                    ORDER BY snapshot_ts_utc DESC, snapshot_id DESC) rn
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
          WHERE ticker IN (SELECT ticker FROM res) AND LOWER(side) IN ('yes', 'no')
            AND ask_valid AND pregame AND ask IS NOT NULL AND bid IS NOT NULL
            AND ask > 0 AND ask < 1 AND bid > 0 AND game_start_utc IS NOT NULL
        )
        SELECT count(*) FILTER (WHERE side='yes' AND rn=1 AND (ask-bid) BETWEEN 0 AND {SPREAD_MAX}
                                  AND (ya-yb) BETWEEN 0 AND {SPREAD_MAX}) AS yes_legs,
               count(DISTINCT strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d'))
                 FILTER (WHERE side='yes' AND rn=1 AND (ask-bid) BETWEEN 0 AND {SPREAD_MAX}
                                  AND (ya-yb) BETWEEN 0 AND {SPREAD_MAX}) AS yes_dates
        FROM x
    """
    glegs, gdates = con.execute(glob_sql).fetchone()
    prop_list = "('KXNBAPTS','KXNBAAST','KXNBAREB','KXNBA3PT')"
    con.execute(f"""
        CREATE TEMP TABLE base AS
        WITH src AS (
          SELECT ticker, series, sport, market_type, event_ticker, game_key, game_id, player, team,
                 game_start_utc, game_date_pt, snapshot_ts_utc, snapshot_id,
                 CAST(minutes_to_tip AS DOUBLE) AS mtt, LOWER(side) AS side,
                 CAST(bid AS DOUBLE) AS bid, CAST(ask AS DOUBLE) AS ask,
                 CAST(yes_bid AS DOUBLE) AS yb, CAST(yes_ask AS DOUBLE) AS ya,
                 CAST(line AS DOUBLE) AS line, CAST(model_p AS DOUBLE) AS model_p,
                 injury_status, ask_valid, pregame
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
          WHERE ticker IN (SELECT ticker FROM res)
            AND series IN {prop_list}
            AND LOWER(side) = 'yes' AND ask_valid AND pregame
            AND ask IS NOT NULL AND bid IS NOT NULL AND ask > 0 AND ask < 1 AND bid > 0
            AND game_start_utc IS NOT NULL
        ), fl AS (
          SELECT ticker, arg_min((yb+ya)/2.0, snapshot_ts_utc) AS first_ymid,
                 arg_max((yb+ya)/2.0, snapshot_ts_utc) AS last_ymid, count(*) AS n_snap
          FROM src GROUP BY ticker
        ), x AS (
          SELECT *, row_number() OVER (PARTITION BY ticker
                                       ORDER BY snapshot_ts_utc DESC, snapshot_id DESC) AS rn
          FROM src
        )
        SELECT x.*, fl.first_ymid, fl.last_ymid, fl.n_snap, r.result,
               (r.result = 'yes')::INTEGER AS hit,
               strftime(timezone('America/New_York', CAST(x.game_start_utc AS TIMESTAMPTZ)),
                        '%Y-%m-%d') AS slate_date
        FROM x JOIN fl USING (ticker) JOIN res r USING (ticker)
        WHERE x.rn = 1
          AND (x.ask - x.bid) BETWEEN 0 AND {SPREAD_MAX}
          AND (x.ya - x.yb) BETWEEN 0 AND {SPREAD_MAX}
    """)
    raw = con.execute("SELECT * FROM base").fetchdf()
    nfl_prop_rows = int(con.execute(f"""
        SELECT COUNT(DISTINCT series) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
        WHERE sport='NFL' AND series LIKE 'KXNFL%'
          AND series NOT IN ('KXNFLSPREAD','KXNFLTOTAL','KXNFLGAME','KXNFLMONEYLINE')
    """).fetchone()[0] or 0)
    con.close()
    raw = raw[~raw["slate_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    raw["hit"] = pd.to_numeric(raw["hit"], errors="coerce")
    n_out = int((raw["injury_status"].astype(str) == "Out").sum())
    raw = raw[raw["injury_status"].astype(str) != "Out"].copy()
    raw = raw[raw["hit"].isin([0, 1]) & (raw["ask"] > 0) & (raw["ask"] < 1) & (raw["bid"] > 0)].copy()
    raw["slate_date"] = raw["slate_date"].astype(str)
    raw = raw[~raw["slate_date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    gst = pd.to_datetime(raw["game_start_utc"], utc=True, errors="coerce")
    et_rec = gst.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    et_agree = float((et_rec == raw["slate_date"]).mean()) if len(raw) else 0.0
    gd_agree = float((raw["game_date_pt"].astype(str) == raw["slate_date"]).mean()) if len(raw) else 0.0
    for c in ["bid", "ask", "yb", "ya", "line", "model_p", "mtt", "first_ymid", "last_ymid", "n_snap"]:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    raw["market_code"] = raw["series"].map(F3_SERIES)
    raw["player_norm"] = raw["player"].map(norm_name)
    raw["player"] = raw["player_norm"]
    raw["group_key"] = (raw["event_ticker"].astype(str) + "|" + raw["player_norm"].astype(str)
                         + "|" + raw["series"].astype(str))
    raw["gid"] = raw["game_id"].astype(str)
    raw["date"] = raw["slate_date"].astype(str)
    raw["yes_mid"] = np.clip(0.5 * (raw["yb"] + raw["ya"]), 1e-4, 1 - 1e-4)
    raw = raw.drop_duplicates("ticker", keep="first")
    raw["own_ask"] = raw["ask"]
    raw["own_bid"] = raw["bid"]
    raw["own_mid"] = raw["yes_mid"]
    raw["hit_yes"] = (raw["result"].astype(str) == "yes").astype(int)
    raw["nrungs"] = raw.groupby("group_key")["ticker"].transform("size")
    raw["_mdist"] = (raw["yes_mid"] - 0.5).abs()
    main = (raw.sort_values(["group_key", "_mdist"])
               .drop_duplicates("group_key")
               [["group_key", "ticker", "line", "yes_mid", "first_ymid", "last_ymid"]]
               .rename(columns={"ticker": "main_ticker", "line": "main_line", "yes_mid": "p_main",
                                "first_ymid": "main_first_mid", "last_ymid": "main_last_mid"}))
    raw = raw.merge(main, on="group_key", how="left")
    raw["is_main"] = raw["ticker"] == raw["main_ticker"]
    raw["alt_dist"] = (raw["line"] - raw["main_line"]).abs()
    raw["mkt_move"] = raw["main_last_mid"] - raw["main_first_mid"]
    raw = raw[raw["main_line"].notna() & raw["p_main"].notna()].copy()
    yes = raw.copy()
    cov = {
        "results_rows": n_results, "results_scalar_rows": n_scalar,
        "global_quote_yes_legs": int(glegs or 0), "global_quote_yes_dates": int(gdates or 0),
        "coverage_gate_global_15dates_23klegs": bool((gdates or 0) >= MIN_F3_DATES
                                                      and (glegs or 0) >= MIN_LEGS_GATE),
        "prop_yes_legs": int(len(yes)), "prop_yes_dates": int(yes["slate_date"].nunique()),
        "prop_date_min": str(yes["slate_date"].min()) if len(yes) else None,
        "prop_date_max": str(yes["slate_date"].max()) if len(yes) else None,
        "et_recompute_agree_rate": et_agree, "game_date_pt_agree_rate": gd_agree,
        "dnp_out_rows_excluded": n_out,
        "nfl_player_prop_series_in_quote_log": nfl_prop_rows,
        "by_market": {str(k): int(v) for k, v in yes.groupby("market_code").size().items()},
        "by_market_alt": {str(k): int(v) for k, v in yes[~yes["is_main"]].groupby("market_code").size().items()},
        "nba_props_yes_legs": int(len(yes)), "nba_props_dates": int(yes["slate_date"].nunique()),
        "nba_props_alt_rungs": int((~yes["is_main"]).sum()),
        "nba_props_ladders": int(yes.groupby("group_key").ngroups),
        "coverage_gate_nba_props_15dates": bool(yes["slate_date"].nunique() >= MIN_F3_DATES),
        "et_note": "slate_date = UTC game_start_utc -> America/New_York; verified vs game_date_pt",
    }
    log(f"F3 NBA prop YES legs={len(yes)} dates={yes['slate_date'].nunique()} alt={int((~yes['is_main']).sum())} gate_global={cov['coverage_gate_global_15dates_23klegs']}")
    return yes.reset_index(drop=True), cov

# ===========================================================================
# NBA two-component minutes mixture + role-pooled dispersion
# ===========================================================================
MIN_FEATS = ["p_min_lt24", "min_mean", "starter_pf", "blowout_sens", "b2b", "rest_days"]


def prep_min_X(d):
    X = d[MIN_FEATS].apply(pd.to_numeric, errors="coerce").copy()
    pg = d["posg_pf"].fillna("U").astype(str)
    for p in ["G", "F", "C"]:
        X["posg_" + p] = (pg == p).astype(float)
    return X


def fit_minutes_mix(d, iters=50, l2=1e-2, sdmax=0.30):
    d = d.copy()
    d = d[(d["min"].fillna(0) > 0) & d["min_mean"].notna() & (d["min_mean"] > 0)]
    X = prep_min_X(d)
    med = X.median(numeric_only=True)
    Xi = X.fillna(med)
    mu = Xi.mean().to_numpy(float)
    sd = Xi.std().replace(0, 1).to_numpy(float)
    Xs = (Xi.to_numpy(float) - mu) / sd
    Xs = np.column_stack([np.ones(len(Xs)), Xs])
    lr = np.log(np.clip(d["min"].to_numpy(float) / d["min_mean"].to_numpy(float), 0.05, 2.5))
    b = np.zeros(Xs.shape[1])
    mus, mul = np.log(0.72), np.log(1.04)
    sds, sdl = 0.22, 0.20
    for _ in range(iters):
        w = expit(Xs @ b)
        ls = norm.logpdf(lr, mus, sds) + np.log(np.clip(w, 1e-9, 1 - 1e-9))
        ln = norm.logpdf(lr, mul, sdl) + np.log(np.clip(1 - w, 1e-9, 1 - 1e-9))
        mx = np.maximum(ls, ln)
        ps = np.exp(ls - mx)
        pn = np.exp(ln - mx)
        resp = ps / (ps + pn)
        ws = resp.sum()
        wn = (1 - resp).sum()
        mus = np.clip(np.sum(resp * lr) / max(ws, 1e-9), np.log(0.40), np.log(0.85))
        mul = np.clip(np.sum((1 - resp) * lr) / max(wn, 1e-9), np.log(0.95), np.log(1.20))
        sds = float(np.clip(np.sqrt(np.sum(resp * (lr - mus) ** 2) / max(ws, 1e-9)), 0.08, sdmax))
        sdl = float(np.clip(np.sqrt(np.sum((1 - resp) * (lr - mul) ** 2) / max(wn, 1e-9)), 0.08, sdmax))
        for _ in range(10):
            p = expit(Xs @ b)
            g = Xs.T @ (resp - p) - l2 * np.r_[0, b[1:]]
            W = p * (1 - p)
            H = (Xs.T * W) @ Xs + l2 * np.diag(np.r_[0, np.ones(len(b) - 1)])
            try:
                step = np.linalg.solve(H, g)
            except Exception:
                break
            b = b + step
            if np.max(np.abs(step)) < 1e-6:
                break
    return {"cols": list(X.columns), "med": med.to_numpy(float), "mu": mu, "sd": sd, "b": b,
            "r_short": float(np.exp(mus)), "r_norm": float(np.exp(mul)),
            "sd_short": float(sds), "sd_norm": float(sdl), "n_fit": int(len(d))}


def apply_minutes_w(d, m):
    X = prep_min_X(d)[m["cols"]].apply(pd.to_numeric, errors="coerce")
    med = pd.Series(m["med"], index=m["cols"])
    Xi = X.fillna(med)
    Xs = (Xi.to_numpy(float) - np.asarray(m["mu"], float)) / np.asarray(m["sd"], float)
    Xs = np.column_stack([np.ones(len(Xs)), Xs])
    return expit(Xs @ np.asarray(m["b"], float))


def fit_nba_disp(train_main):
    """Fit role-level dispersion and choose shrinkage k on training main rows."""
    d = train_main.drop_duplicates(["gid", "pid", "market_code"]).copy()
    out = {"by_market": {}}
    k_grid = [0.0, 2.0, 5.0, 10.0, 20.0]
    for mk in NBA_STATS:
        g = d[d["market_code"] == mk].copy()
        if len(g) < 50:
            continue
        y = g["actual"].to_numpy(float)
        mu_p = g["mean_stat"].to_numpy(float)
        med_mu = float(np.nanmedian(mu_p))
        mu_use = np.where(np.isfinite(mu_p), np.maximum(mu_p, 0.1), max(med_mu, 0.1))
        sd_p = g["sd_stat"].to_numpy(float)
        med_sd = float(np.nanmedian(sd_p))
        sd_use = np.where(np.isfinite(sd_p), np.maximum(sd_p, 0.1), max(med_sd, 0.1))

        def mom_r(mask):
            if mask.sum() < 50:
                return None, None
            yy = y[mask]
            mm = mu_use[mask]
            invr = np.sum((yy - mm) ** 2 - mm) / max(np.sum(mm ** 2), 1e-9)
            r = float(np.clip(1.0 / max(invr, 1e-3), 0.3, 100.0))
            cv2 = float(np.clip(np.mean(((yy - mm) / np.maximum(mm, 0.5)) ** 2), 0.05, 5.0))
            return r, cv2

        r_all, cv2_all = mom_r(np.ones(len(g), dtype=bool))
        pos = g["position"].fillna("U").astype(str).to_numpy()
        r_role = {}
        cv2_role = {}
        sd_role = {}
        for p in sorted(set(pos)):
            msk = pos == p
            rr, cc = mom_r(msk)
            if rr is None:
                rr, cc = r_all, cv2_all
            r_role[p] = rr
            cv2_role[p] = cc
            sd_role[p] = float(np.nanmedian(sd_use[msk])) if msk.sum() >= 10 else med_sd
        n_prior = np.nan_to_num(g["n_prior"].to_numpy(float), nan=0.0)
        cv2_p = np.clip((sd_use / np.maximum(mu_use, 0.5)) ** 2, 0.05, 4.0)
        cv2_r = np.array([cv2_role.get(p, cv2_all) for p in pos])
        best = None
        for k in k_grid:
            cv2_shr = (n_prior * cv2_p + k * cv2_r) / (n_prior + k) if k > 0 else cv2_p
            # without role pooling, missing-ish low n still uses player cv2
            r_use = np.clip(1.0 / np.maximum(cv2_shr - 1.0 / np.maximum(mu_use, 0.5), 0.01), 0.3, 100.0)
            nll = float(-np.mean(nb2_logpmf(np.round(y), np.maximum(mu_use, 0.1), r_use)))
            if best is None or nll < best[0]:
                best = (nll, k)
        out["by_market"][mk] = {
            "r_all": r_all, "cv2_all": cv2_all, "r_role": r_role, "cv2_role": cv2_role,
            "sd_role": sd_role, "med_mu": max(med_mu, 0.1), "med_sd": max(med_sd, 0.1),
            "k_fit": float(best[1]) if best else 10.0, "k_grid_nll": {str(k): float(v)
                for k, v in []},
        }
    return out


def nba_disp_columns(df, disp, pool=True):
    """Return per-row (mu_prior, sd_prior, r_use, r_role, r_nopool, cv2_shr)."""
    n = len(df)
    mu = pd.to_numeric(df["mean_stat"], errors="coerce").to_numpy(float)
    sd = pd.to_numeric(df["sd_stat"], errors="coerce").to_numpy(float)
    np_ = np.nan_to_num(pd.to_numeric(df["n_prior"], errors="coerce").to_numpy(float), nan=0.0)
    pos = df["position"].fillna("U").astype(str).to_numpy() if "position" in df.columns else \
        df["posg_pf"].fillna("U").astype(str).to_numpy()
    mk = df["market_code"].astype(str).to_numpy()
    r_use = np.full(n, 5.0)
    r_nopool = np.full(n, 5.0)
    r_role_arr = np.full(n, 5.0)
    mu_prior = np.full(n, 1.0)
    sd_prior = np.full(n, 1.0)
    cv2_shr_arr = np.full(n, 0.5)
    for m in np.unique(mk):
        p = disp["by_market"].get(m)
        if p is None:
            continue
        msk = mk == m
        mm = mu[msk]
        ss = sd[msk]
        mm = np.where(np.isfinite(mm), np.maximum(mm, 0.1), p["med_mu"])
        ss = np.where(np.isfinite(ss), np.maximum(ss, 0.1), p["med_sd"])
        pp = pos[msk]
        cv2_p = np.clip((ss / np.maximum(mm, 0.5)) ** 2, 0.05, 4.0)
        cv2_r = np.array([p["cv2_role"].get(x, p["cv2_all"]) for x in pp])
        r_r = np.array([p["r_role"].get(x, p["r_all"]) for x in pp])
        k = p["k_fit"]
        npr = np_[msk]
        cv2_shr = (npr * cv2_p + k * cv2_r) / (npr + k) if k > 0 else cv2_p
        cv2_no = cv2_p
        rr = np.clip(1.0 / np.maximum(cv2_shr - 1.0 / np.maximum(mm, 0.5), 0.01), 0.3, 100.0)
        rn = np.clip(1.0 / np.maximum(cv2_no - 1.0 / np.maximum(mm, 0.5), 0.01), 0.3, 100.0)
        r_use[msk] = rr
        r_nopool[msk] = rn
        r_role_arr[msk] = r_r
        mu_prior[msk] = mm
        sd_prior[msk] = ss
        cv2_shr_arr[msk] = cv2_shr
    if not pool:
        r_use = r_nopool
    return {"mu_prior": mu_prior, "sd_prior": sd_prior, "r_use": r_use,
            "r_nopool": r_nopool, "r_role": r_role_arr, "cv2_shr": cv2_shr_arr}


def predict_nba(df, mm, disp):
    d = df.copy()
    x = d["line"].to_numpy(float)
    Lm = d["main_line"].to_numpy(float)
    pm = np.clip(d["p_main"].to_numpy(float), 1e-6, 1 - 1e-6)
    w_short = np.clip(apply_minutes_w(d, mm), 0.01, 0.99)
    dc = nba_disp_columns(d, disp, pool=True)
    mu_prior = dc["mu_prior"]
    r_use = dc["r_use"]
    r_nopool = dc["r_nopool"]
    r_role = dc["r_role"]
    mu_s = np.maximum(mu_prior * mm["r_short"], 0.1)
    mu_n = np.maximum(mu_prior * mm["r_norm"], 0.1)
    d["p_MIX2"] = mix_anchor(x, Lm, pm, mu_s, mu_n, r_use, w_short)
    d["p_MIX2_NOPOOL"] = mix_anchor(x, Lm, pm, mu_s, mu_n, r_nopool, w_short)
    d["p_GAUSS"] = gauss_anchor(x, Lm, pm, dc["sd_prior"])
    d["p_NB2"] = nb2_anchor(x, Lm, pm, r_use, mu_ref=mu_prior)
    d["p_NB2_ROLE"] = nb2_anchor(x, Lm, pm, r_role, mu_ref=mu_prior)
    d["w_short"] = w_short
    d["r_use"] = r_use
    d["mu_short"] = mu_s
    d["mu_norm"] = mu_n
    ism = d["is_main"].to_numpy(bool) if "is_main" in d.columns else np.zeros(len(d), bool)
    for c in ["p_MIX2", "p_MIX2_NOPOOL", "p_GAUSS", "p_NB2", "p_NB2_ROLE"]:
        v = d[c].to_numpy(float).copy()
        v[ism] = pm[ism]
        d[c] = v
    return d


# ===========================================================================
# NFL two-component script-usage mixture
# ===========================================================================
def fit_nfl_mix(train_main, market):
    d = train_main[train_main["market_code"] == market].drop_duplicates(["gid", "player", "market_code"]).copy()
    if len(d) < 80:
        return None
    pm_col = f"pm_{market}"
    y = d["actual"].to_numpy(float)
    mu0 = pd.to_numeric(d[pm_col], errors="coerce").to_numpy(float)
    y_mean = float(np.nanmedian(y))
    y_sd = float(np.nanstd(y)) if np.nanstd(y) > 1e-6 else 5.0
    mu0 = np.where(np.isfinite(mu0) & (mu0 > 0.1), mu0, y_mean)
    ok = np.isfinite(y) & np.isfinite(mu0)
    y = np.maximum(y[ok], 0.0)
    mu0 = mu0[ok]
    if len(y) < 80:
        return None
    spread = np.nan_to_num(d["f_spread"].to_numpy(float)[ok], nan=0.0)
    abss = np.nan_to_num(d["f_abs_spread"].to_numpy(float)[ok], nan=5.0)
    total = np.nan_to_num(d["f_total"].to_numpy(float)[ok], nan=np.nanmedian(d["f_total"].to_numpy(float)))
    s_mu, s_sd = float(np.nanmean(spread)), float(np.nanstd(spread)) or 1.0
    a_mu, a_sd = float(np.nanmean(abss)), float(np.nanstd(abss)) or 1.0
    t_mu, t_sd = float(np.nanmean(total)), float(np.nanstd(total)) or 1.0
    X = np.column_stack([np.ones(len(y)), (spread - s_mu) / s_sd,
                         (abss - a_mu) / a_sd, (total - t_mu) / t_sd])
    trail_sign = 1.0 if market in ("rec", "rec_yds") else -1.0
    if trail_sign > 0:
        r_lead, r_trail = 0.85, 1.25
    else:
        r_lead, r_trail = 1.15, 0.75
    b = np.zeros(4)
    disp = 3.0
    for _ in range(30):
        w_trail = np.clip(expit(X @ b), 0.02, 0.98)
        mu_l = np.maximum(mu0 * r_lead, 0.3)
        mu_t = np.maximum(mu0 * r_trail, 0.3)
        yc = np.round(np.maximum(y, 0.0))
        l1 = nb2_logpmf(yc, mu_l, disp) + np.log(1 - w_trail)
        l2 = nb2_logpmf(yc, mu_t, disp) + np.log(w_trail)
        mx = np.maximum(l1, l2)
        p1 = np.exp(l1 - mx)
        p2 = np.exp(l2 - mx)
        pt = p2 / (p1 + p2)
        ratio = y / np.maximum(mu0, 0.5)
        r_lead = float(np.clip(np.sum((1 - pt) * ratio) / max(np.sum(1 - pt), 1e-9), 0.4, 1.6))
        r_trail = float(np.clip(np.sum(pt * ratio) / max(np.sum(pt), 1e-9), 0.5, 2.2))
        if trail_sign > 0 and r_trail < r_lead + 0.05:
            r_trail = r_lead + 0.05
        if trail_sign < 0 and r_trail > r_lead - 0.05:
            r_trail = r_lead - 0.05
        muh = np.where(pt > 0.5, mu_t, mu_l)
        invr = (np.sum((y - muh) ** 2 - muh)) / max(np.sum(muh ** 2), 1e-9)
        disp = float(np.clip(1.0 / max(invr, 1e-3), 0.5, 80.0))
        for _ in range(8):
            p = expit(X @ b)
            g = X.T @ (pt - p) - 1e-2 * np.r_[0, b[1:]]
            W = p * (1 - p)
            H = (X.T * W) @ X + 1e-2 * np.diag(np.r_[0, np.ones(3)])
            try:
                step = np.linalg.solve(H, g)
            except Exception:
                break
            b = b + step
            if np.max(np.abs(step)) < 1e-5:
                break
    return {"market": market, "r_lead": float(r_lead), "r_trail": float(r_trail),
            "disp": float(disp), "b": b, "s_mu": s_mu, "s_sd": s_sd,
            "a_mu": a_mu, "a_sd": a_sd, "t_mu": t_mu, "t_sd": t_sd,
            "trail_sign": trail_sign, "y_mean": y_mean, "y_sd": y_sd, "n_fit": int(len(y))}


def predict_nfl(df, params_by_market):
    d = df.copy()
    cols = ["p_MIX2", "p_GAUSS", "p_NB2", "p_MIX2_NOPOOL", "w_trail"]
    for c in cols:
        d[c] = np.nan
    for mk, prm in params_by_market.items():
        if prm is None:
            continue
        msk = d["market_code"].astype(str).to_numpy() == mk
        if not np.any(msk):
            continue
        sub = d.iloc[np.where(msk)[0]]
        pm_col = f"pm_{mk}"
        mu0 = pd.to_numeric(sub[pm_col], errors="coerce").to_numpy(float)
        mu0 = np.where(np.isfinite(mu0) & (mu0 > 0.1), mu0, prm["y_mean"])
        psd = pd.to_numeric(sub[f"psd_{mk}"], errors="coerce").to_numpy(float)
        psd = np.where(np.isfinite(psd) & (psd > 0.1), psd, max(prm["y_sd"], 1.0))
        spread = np.nan_to_num(sub["f_spread"].to_numpy(float), nan=prm["s_mu"])
        abss = np.nan_to_num(sub["f_abs_spread"].to_numpy(float), nan=prm["a_mu"])
        total = np.nan_to_num(sub["f_total"].to_numpy(float), nan=prm["t_mu"])
        X = np.column_stack([np.ones(len(sub)), (spread - prm["s_mu"]) / prm["s_sd"],
                             (abss - prm["a_mu"]) / prm["a_sd"],
                             (total - prm["t_mu"]) / prm["t_sd"]])
        w_trail = np.clip(expit(X @ prm["b"]), 0.02, 0.98)
        mu_l = np.maximum(mu0 * prm["r_lead"], 0.3)
        mu_t = np.maximum(mu0 * prm["r_trail"], 0.3)
        x = sub["line"].to_numpy(float)
        Lm = sub["main_line"].to_numpy(float)
        p_main = np.clip(sub["p_main"].to_numpy(float), 1e-6, 1 - 1e-6)
        p_mix = mix_anchor(x, Lm, p_main, mu_l, mu_t, prm["disp"], 1 - w_trail)
        p_g = gauss_anchor(x, Lm, p_main, psd * 1.15)
        p_nb = nb2_anchor(x, Lm, p_main, prm["disp"], mu_ref=mu0)
        idx = np.where(msk)[0]
        d.iloc[idx, d.columns.get_loc("p_MIX2")] = p_mix
        d.iloc[idx, d.columns.get_loc("p_MIX2_NOPOOL")] = p_nb  # single-component comparator
        d.iloc[idx, d.columns.get_loc("p_GAUSS")] = p_g
        d.iloc[idx, d.columns.get_loc("p_NB2")] = p_nb
        d.iloc[idx, d.columns.get_loc("w_trail")] = w_trail
    return d


# ===========================================================================
# PBP-derived creative candidate features
# ===========================================================================
def build_nba_pbp_rotation():
    log("parsing NBA PBP summary_slim (2025-26) + raw v2 (2026-27) for rotation quick-hook prior ...")
    rows = []
    n_ok = 0
    files = [(p, "slim") for p in sorted(glob.glob(SLIM_GLOB))]
    files += [(p, "raw") for p in sorted(glob.glob(RAW_GLOB))]
    for path, kind in files:
        try:
            d = json.load(open(path))
        except Exception:
            continue
        if kind == "slim":
            gid = str(d.get("id", ""))
            ds = d.get("date")
            plays = d.get("plays") or []
        else:
            hdr = d.get("header") or {}
            gid = str(hdr.get("id", ""))
            comps = hdr.get("competitions") or [{}]
            ds = (comps[0] if comps else {}).get("date")
            plays = d.get("plays") or []
        if not gid or not plays or not ds:
            continue
        try:
            dt = pd.to_datetime(ds, utc=True).tz_convert(ET).strftime("%Y-%m-%d")
        except Exception:
            continue
        cnt = {}
        cnt_all = {}
        for pl in plays:
            if kind == "slim":
                typ = str(pl.get("t", ""))
                if typ != "Substitution":
                    continue
                per = pl.get("p")
                ath = pl.get("ath") or []
                out_pid = str(ath[1]) if len(ath) > 1 and ath[1] is not None else ""
            else:
                typ = str((pl.get("type") or {}).get("text", ""))
                if typ != "Substitution":
                    continue
                per = (pl.get("period") or {}).get("number")
                parts = pl.get("participants") or []
                out_pid = ""
                if len(parts) > 1 and isinstance(parts[1], dict):
                    out_pid = str((parts[1].get("athlete") or {}).get("id", ""))
            if not out_pid:
                continue
            cnt_all[out_pid] = cnt_all.get(out_pid, 0) + 1
            try:
                if int(per) <= 2:
                    cnt[out_pid] = cnt.get(out_pid, 0) + 1
            except Exception:
                pass
        n_ok += 1
        for pid in set(list(cnt.keys()) + list(cnt_all.keys())):
            rows.append({"gid": gid, "pid": pid, "date": dt,
                         "n_sub_out_h1": cnt.get(pid, 0), "n_sub_out_all": cnt_all.get(pid, 0)})
    df = pd.DataFrame(rows)
    if len(df) == 0:
        return df, {"games_parsed": 0}
    df["pid"] = df["pid"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df = df.sort_values(["pid", "date", "gid"])
    g = df.groupby("pid", sort=False)
    df["pbp_h1_subs_prior"] = g["n_sub_out_h1"].transform(
        lambda s: s.shift(1).expanding(min_periods=2).mean())
    df["pbp_sub_rate_prior"] = g["n_sub_out_all"].transform(
        lambda s: s.shift(1).expanding(min_periods=2).mean())
    meta = {"games_parsed": int(n_ok), "rows": int(len(df)),
            "players": int(df["pid"].nunique()),
            "date_min": str(df["date"].min()), "date_max": str(df["date"].max())}
    log(f"NBA PBP rotation parsed games={n_ok} rows={len(df)} players={df['pid'].nunique()}")
    return df, meta


def build_nfl_pbp_trailing():
    log("parsing NFL PBP 2025 for trailing-script vs early-down usage feature ...")
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    pbp = con.execute(f"""
        SELECT game_id, game_date, posteam, score_differential, down, play_type,
               receiver_player_name, rusher_player_name
        FROM read_parquet('{NFL_PBP_2025}')
        WHERE play_type IN ('pass','run')
    """).fetchdf()
    con.close()
    meta = {"rows": int(len(pbp))}
    if len(pbp) == 0:
        return pd.DataFrame(), meta
    pbp["gid"] = pbp["game_id"].astype(str)
    pbp["date"] = pd.to_datetime(pbp["game_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    pbp["sd"] = pd.to_numeric(pbp["score_differential"], errors="coerce")
    pbp["trailing"] = pbp["sd"] <= -7
    pbp["early"] = (pbp["sd"].abs() <= 7) & (pbp["down"].isin([1, 2]))
    out_rows = []
    for typ, namecol, tag in [("pass", "receiver_player_name", "rec"),
                              ("run", "rusher_player_name", "rush")]:
        s = pbp[(pbp["play_type"] == typ) & pbp[namecol].notna()].copy()
        if len(s) == 0:
            continue
        s["pn"] = s[namecol].map(nfl_name_key)
        team = s.groupby(["gid", "date", "posteam"]).agg(
            team_trail=("trailing", "sum"), team_early=("early", "sum")).reset_index()
        team["team_trail"] = team["team_trail"].clip(lower=1)
        team["team_early"] = team["team_early"].clip(lower=1)
        pl = s.groupby(["gid", "date", "posteam", "pn"]).agg(
            p_trail=("trailing", "sum"), p_early=("early", "sum")).reset_index()
        m = pl.merge(team, on=["gid", "date", "posteam"], how="left")
        m["rate_trail"] = m["p_trail"] / m["team_trail"]
        m["rate_early"] = m["p_early"] / m["team_early"]
        m[f"pbp_trail_diff_{tag}"] = m["rate_trail"] - m["rate_early"]
        out_rows.append(m[["gid", "date", "pn", f"pbp_trail_diff_{tag}"]])
    if not out_rows:
        return pd.DataFrame(), meta
    out = out_rows[0]
    for x in out_rows[1:]:
        out = out.merge(x, on=["gid", "date", "pn"], how="outer")
    out = out.sort_values(["pn", "date", "gid"])
    for tag in ["rec", "rush"]:
        col = f"pbp_trail_diff_{tag}"
        if col in out.columns:
            g = out.groupby("pn", sort=False)[col]
            out[f"{col}_prior"] = g.transform(lambda s: s.shift(1).expanding(min_periods=2).mean())
    meta.update({"games": int(out["gid"].nunique()), "players": int(out["pn"].nunique()),
                 "date_min": str(out["date"].min()), "date_max": str(out["date"].max())})
    log(f"NFL PBP trailing table rows={len(out)} games={out['gid'].nunique()}")
    return out, meta

# ===========================================================================
# Scoring, ROI, creative tests, F3 priors, verification
# ===========================================================================
CELL_LOOKUP = {}
ROI_LOOKUP = {}
FORMAL_REG = []


def score_cell(cell_id, family, fold, sport, market_code, position, scope, sub,
               baselines, seed_base, p_model_col="p_MIX2"):
    sub = sub.dropna(subset=[p_model_col]).copy()
    y = sub["hit"].to_numpy(float)
    pm = np.clip(sub[p_model_col].to_numpy(float), 1e-6, 1 - 1e-6)
    gid = sub["gid"].astype(str).to_numpy()
    date = sub["date"].astype(str).to_numpy() if "date" in sub.columns else sub["slate_date"].astype(str).to_numpy()
    cell = {"cell_id": cell_id, "family": family, "fold": fold, "sport": sport,
            "market_code": market_code, "position": position, "scope": scope,
            "n": int(len(sub)), "n_dates": int(len(np.unique(date))),
            "brier_model": float(np.mean((pm - y) ** 2)) if len(y) else None,
            "ll_model": float(np.mean(logloss_vec(y, pm))) if len(y) else None,
            "hit_rate": float(np.mean(y)) if len(y) else None,
            "boots": {}}
    for bname, bcol in baselines.items():
        if bcol not in sub.columns:
            continue
        pb = sub[bcol].to_numpy(float)
        ok = np.isfinite(pb)
        if ok.sum() < 30:
            continue
        bt = cluster_boot_paired(y[ok], pm[ok], np.clip(pb[ok], 1e-6, 1 - 1e-6),
                                 gid[ok], date[ok], B=B_BOOT,
                                 seed=seed_base + 17 * len(cell["boots"]))
        cell["boots"][bname] = bt
        for metric, mkey in [("brier", "d_brier"), ("ll", "d_ll")]:
            FORMAL_REG.append({"id": f"{cell_id}|{bname}|{metric}", "p": bt["p_cons"][mkey],
                               "target": ("cell", cell_id, bname, metric)})
    CELL_LOOKUP[cell_id] = cell
    return cell


def roi_arm(arm_id, family, fold, sport, sub, p_col, ask_col, hit_col, edge_min,
            date_col="date", seed=SEED, gid_col="gid"):
    d = sub.dropna(subset=[p_col, ask_col, hit_col]).copy()
    d["ask_v"] = pd.to_numeric(d[ask_col], errors="coerce")
    d["hit_v"] = pd.to_numeric(d[hit_col], errors="coerce")
    d["p_v"] = pd.to_numeric(d[p_col], errors="coerce")
    if edge_min is not None:
        d = d[(d["p_v"] - d["ask_v"]).to_numpy(float) >= edge_min].copy()
    d = d[(d["ask_v"] > 0) & (d["ask_v"] < 1) & d["hit_v"].isin([0, 1])].copy()
    fee = flat_taker_fee(d["ask_v"].to_numpy(float))
    cost = d["ask_v"].to_numpy(float) + fee
    profit = d["hit_v"].to_numpy(float) - cost
    res = cluster_boot_roi(profit, cost, d[gid_col].astype(str).to_numpy(),
                           d[date_col].astype(str).to_numpy(), B=B_BOOT, seed=seed)
    res.update({"arm_id": arm_id, "family": family, "fold": fold, "sport": sport,
                "n_dates": int(d[date_col].astype(str).nunique()) if len(d) else 0,
                "mean_ask": float(np.mean(d["ask_v"])) if len(d) else None,
                "mean_hit": float(np.mean(d["hit_v"])) if len(d) else None,
                "mean_fee": float(np.mean(fee)) if len(d) else None,
                "edge_min": edge_min, "q": None})
    ROI_LOOKUP[arm_id] = res
    FORMAL_REG.append({"id": f"ROI|{arm_id}", "p": res.get("p_cons"),
                       "target": ("roi", arm_id)})
    return res


def aim_creative_cell(cell_id, family, fold, sport, market_code, scope, train_df, test_df,
                      p_col, feat_col, seed_base, clip_z=5.0):
    tr = train_df.dropna(subset=[p_col, feat_col]).copy()
    te = test_df.dropna(subset=[p_col, feat_col]).copy()
    if len(tr) < 100 or len(te) < MIN_CELL_N:
        return None
    x_tr = pd.to_numeric(tr[feat_col], errors="coerce").to_numpy(float)
    x_te = pd.to_numeric(te[feat_col], errors="coerce").to_numpy(float)
    mu, sd = float(np.nanmean(x_tr)), float(np.nanstd(x_tr))
    if not np.isfinite(sd) or sd < 1e-8:
        return None
    z_tr = np.clip((x_tr - mu) / sd, -clip_z, clip_z)
    z_te = np.clip((x_te - mu) / sd, -clip_z, clip_z)
    y_tr = tr["hit"].to_numpy(float)
    off_tr = logit(np.clip(tr[p_col].to_numpy(float), 1e-5, 1 - 1e-5))
    b = fit_logit_offset(z_tr[:, None], y_tr, off_tr, l2=1e-3)
    p_new = apply_logit_offset(z_te[:, None], te[p_col].to_numpy(float), b)
    te2 = te.copy()
    te2["p_model_new"] = p_new
    te2["p_base_mix"] = te[p_col].to_numpy(float)
    cell = score_cell(cell_id, family, fold, sport, market_code, "ALL", scope, te2,
                      {"base_mix": "p_base_mix"}, seed_base, p_model_col="p_model_new")
    cell["gamma"] = float(b[0])
    cell["feat_std"] = float(sd)
    cell["n_train"] = int(len(tr))
    return cell


def map_f3_nba_priors(hist, f3):
    hm = hist[hist["is_main"]].drop_duplicates(["gid", "pid", "market_code"]).copy()
    hm["pid"] = hm["pid"].astype(str)
    last_season = hm["season"].max()
    pl_rows = []
    for pn, g in hm.groupby("player"):
        gl = g[g["season"] == last_season]
        if gl["gid"].nunique() >= 3:
            g = gl
        gg = g.drop_duplicates(["gid", "pid"])
        posg = gg["posg_pf"].fillna("U").astype(str).mode().iloc[0] if len(gg) else "U"
        pl_rows.append({"player": pn, "pid_prior": str(gg["pid"].iloc[0]) if len(gg) else None,
                        "posg_pf": posg, "position": posg,
                        "min_mean_f3": float(pd.to_numeric(gg["min"], errors="coerce").mean()),
                        "p_min_lt24_f3": float((pd.to_numeric(gg["min"], errors="coerce") < 24).mean()),
                        "starter_f3": float(pd.to_numeric(gg["starter_pf"], errors="coerce").mean()),
                        "n_games_prior": float(gg["gid"].nunique())})
    pl = pd.DataFrame(pl_rows)
    mk_rows = []
    for (pn, mk), g in hm.groupby(["player", "market_code"]):
        gl = g[g["season"] == last_season]
        if gl["gid"].nunique() >= 3:
            g = gl
        y = pd.to_numeric(g["actual"], errors="coerce").dropna()
        if len(y) == 0:
            continue
        mk_rows.append({"player": pn, "market_code": mk,
                        "mean_stat_f3": float(y.mean()), "sd_stat_f3": float(y.std(ddof=0)),
                        "n_mk": int(len(y))})
    mkp = pd.DataFrame(mk_rows)
    # name -> pid including 2026-27 box scores (names populated there)
    pid_map = {}
    try:
        hm2 = hm[["player", "pid"]].drop_duplicates("player")
        pid_map.update(dict(zip(hm2["player"], hm2["pid"].astype(str))))
        bx = pd.read_pickle(BOX_PKL)
        bx = bx[bx["name"].notna()].copy()
        bx["pn"] = bx["name"].map(norm_name)
        for r in bx.drop_duplicates("pn").itertuples(index=False):
            pid_map.setdefault(str(r.pn), str(r.pid))
    except Exception:
        pass
    d = f3.copy()
    d = d.merge(pl, on="player", how="left")
    d = d.merge(mkp, on=["player", "market_code"], how="left")
    d["pid_prior"] = d["player"].map(pid_map).combine_first(d.get("pid_prior"))
    d["pid"] = d["pid_prior"]
    # medians fallback
    d["sd_stat"] = pd.to_numeric(d["sd_stat_f3"], errors="coerce")
    d["mean_stat"] = pd.to_numeric(d["mean_stat_f3"], errors="coerce")
    d["min_mean"] = pd.to_numeric(d["min_mean_f3"], errors="coerce")
    d["p_min_lt24"] = pd.to_numeric(d["p_min_lt24_f3"], errors="coerce")
    d["starter_pf"] = pd.to_numeric(d["starter_f3"], errors="coerce")
    d["n_prior"] = pd.to_numeric(d["n_games_prior"], errors="coerce").fillna(0.0)
    d["blowout_sens"] = 0.0
    d["b2b"] = 0.0
    d["rest_days"] = 2.5
    d["min_sd"] = np.nan
    for mk in NBA_STATS:
        m = d["market_code"] == mk
        for c, fb in [("mean_stat", 10.0), ("sd_stat", 4.0)]:
            any_ok = bool(m.sum() and d.loc[m, c].notna().any())
            med = float(np.nanmedian(d.loc[m, c])) if any_ok else fb
            if not np.isfinite(med):
                med = fb
            d.loc[m, c] = d.loc[m, c].fillna(med)
    for c, fb in [("min_mean", 26.0), ("p_min_lt24", 0.36), ("starter_pf", 0.65)]:
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(fb)
    d["posg_pf"] = d["posg_pf"].fillna("U").astype(str)
    d["position"] = d["position"].fillna(d["posg_pf"]).astype(str)
    d["player"] = d["player"].astype(str)
    return d


def run_frozen_verification(f3_prim):
    out = {"ran": False}
    try:
        prim = f3_prim.copy()
        preds = pd.DataFrame({
            "outcome": prim["hit_yes"].astype(int).to_numpy(),
            "date": prim["slate_date"].astype(str).to_numpy(),
            "p_market": np.clip(prim["yes_mid"].to_numpy(float), 1e-6, 1 - 1e-6),
            "p_model": np.clip(prim["p_MIX2"].to_numpy(float), 1e-6, 1 - 1e-6),
            "gid": prim["gid"].astype(str).to_numpy(),
            "fee_type": "taker",
        })
        if len(preds) < 50:
            out["error"] = "too few F3 primary preds"
            return out
        pred_path = WORK / "fbq770_tmp_f3_preds.csv"
        eval_path = WORK / "fbq770_tmp_f3_eval.json"
        claim_path = WORK / "fbq770_tmp_claims.json"
        preds.to_csv(pred_path, index=False)
        nb = min(B_BOOT, 500)
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pred_path),
               "--study-id", STUDY, "--variant-id", "F3_nba_pts_alt_mix2",
               "--family", "FBQ770_F3_VERIFY", "--status", "discard", "--stake", "contract",
               "--bootstrap", str(nb), "--no-log", "--out", str(eval_path)]
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        raw = json.loads(eval_path.read_text()) if eval_path.exists() else {}
        metrics = raw.get("metrics", {}) if isinstance(raw, dict) else {}
        out["frozen_returncode"] = int(cp.returncode)
        out["ran"] = bool(cp.returncode == 0)
        out["n_preds"] = int(len(preds))
        for k in ["n", "brier_model", "brier_market", "brier_skill_vs_market",
                  "log_loss", "log_loss_market", "roi_post_fee", "p_value_roi_post_fee_le0"]:
            if k in metrics:
                out[k] = metrics[k]
        claims = {k: metrics.get(k) for k in
                  ["n", "brier_model", "brier_market", "brier_skill_vs_market", "log_loss"]
                  if metrics.get(k) is not None}
        claim_path.write_text(json.dumps(clean(claims)))
        cp2 = subprocess.run([sys.executable, str(BLIND_RECOMPUTE), "--preds", str(pred_path),
                              "--claimed", str(claim_path), "--tol", "0.005", "--stake", "contract",
                              "--bootstrap", str(nb), "--json"],
                             capture_output=True, text=True, timeout=600)
        try:
            bj = json.loads(cp2.stdout)
        except Exception:
            bj = {}
        out["blind"] = {"returncode": int(cp2.returncode), "result": bj.get("result"),
                        "reproduction_ok": bj.get("reproduction_ok"),
                        "stdout_tail": (cp2.stdout or "")[-400:]}
    except Exception as exc:
        out["error"] = str(exc)[:300]
    finally:
        try:
            for p in WORK.glob("fbq770_tmp_*"):
                p.unlink()
        except Exception:
            pass
    return out


def run_maker_diag():
    out = {"ran": False,
           "note": "shadow_sim maker fill-conditional diagnostic only (<15 ET dates): no maker ROI/EDGE claim"}
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", str(MAKER_SIM))
        MS = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(MS)
        s = MS.standardize_shadow_cache(SHADOW_SIM)
        out["et_dates"] = int(s["slate_date"].nunique())
        out["maker_claim_allowed"] = bool(s["slate_date"].nunique() >= MIN_F3_DATES)
        out["n_rows"] = int(len(s))
        if len(s) >= 50:
            st = MS.cell_stats(s, "L_bid", "fill_bid", B=min(B_BOOT, 1000),
                               seed=SEED + 777, rate=MS.FEE_MAKER_RATE)
            out["ALL_BID"] = st
            out["ran"] = True
    except Exception as exc:
        out["error"] = str(exc)[:300]
    return out

def apply_q():
    ps = [r["p"] for r in FORMAL_REG]
    qbh = bh_adjust(ps)
    qho = holm_adjust(ps)
    for r, qb, qh in zip(FORMAL_REG, qbh, qho):
        tgt = r["target"]
        if tgt[0] == "cell":
            _, cid, bname, metric = tgt
            c = CELL_LOOKUP.get(cid)
            if c and bname in c["boots"]:
                c["boots"][bname][f"q_{metric}"] = float(qb) if np.isfinite(qb) else None
                c["boots"][bname][f"qholm_{metric}"] = float(qh) if np.isfinite(qh) else None
        elif tgt[0] == "roi":
            ro = ROI_LOOKUP.get(tgt[1])
            if ro:
                ro["q"] = float(qb) if np.isfinite(qb) else None
                ro["qholm"] = float(qh) if np.isfinite(qh) else None
    return {"n_tests": int(len(FORMAL_REG)),
            "n_bh_le_005": int(np.sum(np.nan_to_num(qbh, nan=1.0) <= 0.05)),
            "n_holm_le_005": int(np.sum(np.nan_to_num(qho, nan=1.0) <= 0.05))}


def boot_ok(cell, bname, metric="brier"):
    b = (cell.get("boots") or {}).get(bname)
    if not b:
        return False
    met = "d_brier" if metric == "brier" else "d_ll"
    q = b.get(f"q_{metric}")
    val = b.get(met)
    if val is None or q is None:
        return False
    return bool(val < 0 and b.get("ci_excl0", {}).get(met) and q <= 0.05)


def cell_pass(cell, bnames, metrics=("brier", "ll")):
    return all(boot_ok(cell, bn, m) for bn in bnames for m in metrics)


def compute_verdict(cells, roi, cov, cohs):
    by_id = CELL_LOOKUP
    hist_prim = [c for c in cells if c["family"] == "HIST_ALT" and c["sport"] == "NBA"
                 and c["market_code"] in PRIMARY_NBA and c["position"] == "ALL"
                 and c["n"] >= MIN_CELL_N]
    hist_mkt_pass = [c for c in hist_prim if cell_pass(c, ["market"])]
    hist_par_pass = [c for c in hist_prim if cell_pass(c, ["gauss", "nb2"])]
    hist_all_pass = [c for c in hist_prim if cell_pass(c, ["market", "gauss", "nb2"])]
    core_hist_pass = bool(len(hist_prim) >= 6 and len(hist_all_pass) == len(hist_prim))
    f3_prim = [c for c in cells if c["family"] == "F3_ALT" and c["sport"] == "NBA"
               and c["market_code"] in PRIMARY_NBA and c["position"] == "ALL"
               and c["n"] >= MIN_CELL_N]
    f3_all_pass = [c for c in f3_prim if cell_pass(c, ["market", "gauss", "nb2"])]
    f3_mkt_pass = [c for c in f3_prim if cell_pass(c, ["market"])]
    f3_score_pass = bool(len(f3_prim) >= 3 and len(f3_all_pass) == len(f3_prim))
    role_cells = [c for c in hist_prim + f3_prim if "mix_nopool" in c.get("boots", {})]
    role_pass_cells = [c for c in role_cells if cell_pass(c, ["mix_nopool"])]
    h2_role_pass = bool(len(role_cells) > 0 and len(role_pass_cells) == len(role_cells))
    nfl_up = [c for c in cells if c["family"] == "NFL_UP_ALT" and c["sport"] == "NFL"
              and c["position"] == "ALL" and c["n"] >= MIN_CELL_N]
    nfl_up_pass = [c for c in nfl_up if cell_pass(c, ["market", "gauss", "nb2"])]
    h2_nfl_pass = bool(len(nfl_up) >= 4 and len(nfl_up_pass) == len(nfl_up))
    coh_ok = True
    inv_mix = 0
    lad = 0
    pairs = 0
    for coh in cohs:
        inv_mix += int(coh.get("inversions", {}).get("p_MIX2", 0))
        lad += int(coh.get("ladders", 0))
        pairs += int(coh.get("pairs", 0))
    coh_ok = bool(inv_mix == 0 and lad > 0)
    anchor_exact = True
    coverage_ok = bool(cov.get("coverage_gate_global_15dates_23klegs")
                       and cov.get("coverage_gate_nba_props_15dates"))
    f3_roi_pass_arms = []
    for aid, ro in ROI_LOOKUP.items():
        if ro.get("fold") != "F3" or ro.get("sport") != "NBA":
            continue
        ok = bool(ro.get("n", 0) >= MIN_ROI_N and ro.get("roi") is not None
                  and ro["roi"] > 0 and ro.get("ci_pos")
                  and ro.get("q") is not None and ro["q"] <= 0.05)
        if ok:
            f3_roi_pass_arms.append(aid)
    roi_pass = len(f3_roi_pass_arms) > 0
    edge = bool(core_hist_pass and f3_score_pass and roi_pass and coverage_ok and coh_ok)
    deployable = bool(not edge and coverage_ok and coh_ok and
                      (core_hist_pass or f3_score_pass or h2_role_pass or h2_nfl_pass))
    verdict = "INCONCLUSIVE" if not coverage_ok else (
        "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE"))
    return {
        "verdict": verdict, "edge": edge, "deployable_fix": deployable,
        "h1_nba_core_pass": core_hist_pass,
        "h1_nba_hist_mkt_pass": int(len(hist_mkt_pass)), "h1_nba_hist_parent_pass": int(len(hist_par_pass)),
        "h1_nba_hist_all_pass": int(len(hist_all_pass)), "h1_nba_hist_primary_n": int(len(hist_prim)),
        "h1_nba_f3_all_pass": int(len(f3_all_pass)), "h1_nba_f3_mkt_pass": int(len(f3_mkt_pass)),
        "h1_nba_f3_primary_n": int(len(f3_prim)), "h1_nba_f3_score_pass": f3_score_pass,
        "h2_nba_role_pass": h2_role_pass,
        "h2_nba_role_passed": int(len(role_pass_cells)), "h2_nba_role_cells": int(len(role_cells)),
        "h2_nfl_script_pass": h2_nfl_pass, "h2_nfl_upper_passed": int(len(nfl_up_pass)),
        "h2_nfl_upper_cells": int(len(nfl_up)),
        "h3_anchor_shared_coherence_ok": coh_ok, "ladder_inversions_mix2": inv_mix,
        "ladders_checked": lad, "ladder_pairs_checked": pairs,
        "f3_taker_roi_pass": roi_pass, "f3_roi_pass_arms": f3_roi_pass_arms,
        "f3_coverage_gate": coverage_ok,
        "fail_closed_note": ("EDGE requires NBA two-component minutes mixture to beat market + "
                             "parent smooth baselines on clustered Brier+log-loss in F1/F2 and F3 "
                             "(both clusters CI<0, BH/Holm q<=0.05), 0 ladder inversions, F3 coverage "
                             "gate, and positive post-fee F3 real-ask ROI with both cluster CIs>0 "
                             "(n>=50)."),
    }


def compact_mm(mm, test_w=None):
    out = {k: mm[k] for k in ["r_short", "r_norm", "sd_short", "sd_norm", "n_fit"]}
    out["b"] = [float(x) for x in mm["b"]]
    out["weight_features"] = MIN_FEATS + ["posg_G", "posg_F", "posg_C"]
    if test_w is not None and len(test_w):
        out["mean_w_short_test"] = float(np.mean(test_w))
        out["q_w_short_test"] = [float(x) for x in np.quantile(test_w, [0.05, 0.5, 0.95])]
    return out


def compact_disp(disp):
    out = {}
    for mk, p in disp.get("by_market", {}).items():
        out[mk] = {k: p[k] for k in ["r_all", "cv2_all", "r_role", "cv2_role", "sd_role",
                                     "med_mu", "med_sd", "k_fit"]}
    return out


def compact_params_nfl(params):
    return {mk: (None if prm is None else {
        k: prm[k] for k in ["r_lead", "r_trail", "disp", "trail_sign", "y_mean", "y_sd", "n_fit"]} |
        {"b": [float(x) for x in prm["b"]],
         "script_std": [prm["s_mu"], prm["s_sd"], prm["a_mu"], prm["a_sd"], prm["t_mu"], prm["t_sd"]]})
        for mk, prm in params.items()}


def box_role_diag(seasons):
    try:
        bx = pd.read_pickle(BOX_PKL)
        bx = bx[bx["season_label"].astype(str).isin(list(seasons)) & (bx["dnp"].fillna(0) == 0)].copy()
        out = {}
        for pos, g in bx.groupby(bx["posg"].fillna("U").astype(str)):
            fga = pd.to_numeric(g["fga"], errors="coerce").dropna()
            tpa = pd.to_numeric(g["tpa"], errors="coerce").dropna()
            out[pos] = {"n": int(len(g)), "fga_mean": float(fga.mean()), "fga_sd": float(fga.std()),
                        "fga_cv2": float(fga.var() / max(fga.mean() ** 2, 1e-6)),
                        "tpa_mean": float(tpa.mean()), "tpa_sd": float(tpa.std()),
                        "tpa_cv2": float(tpa.var() / max(tpa.mean() ** 2, 1e-6))}
        return out
    except Exception as exc:
        return {"error": str(exc)[:200]}


def main():
    log("FBQ-770 start" + (" (SMOKE)" if SMOKE else ""))
    nba_hist, nba_audit = load_nba_hist()
    nfl_hist, nfl_audit = load_nfl_hist()
    f3_yes, f3_cov = build_f3_panel()
    f3_mapped = map_f3_nba_priors(nba_hist, f3_yes)
    log(f"F3 mapped priors: mean_stat nonnull={f3_mapped['mean_stat'].notna().mean():.3f} pid nonnull={f3_mapped['pid'].notna().mean():.3f}")

    # PBP-derived creative features
    pbp_nba, pbp_nba_meta = build_nba_pbp_rotation()
    pbp_nfl, pbp_nfl_meta = build_nfl_pbp_trailing()
    nba_hist["pid"] = nba_hist["pid"].astype(str)
    if len(pbp_nba):
        nba_hist = nba_hist.merge(pbp_nba[["gid", "pid", "pbp_h1_subs_prior", "pbp_sub_rate_prior"]],
                                  on=["gid", "pid"], how="left")
        f3_mapped["pid"] = f3_mapped["pid"].astype(str)
        f3_mapped = f3_mapped.merge(pbp_nba[["gid", "pid", "pbp_h1_subs_prior", "pbp_sub_rate_prior"]],
                                    on=["gid", "pid"], how="left")
    else:
        nba_hist["pbp_h1_subs_prior"] = np.nan
        f3_mapped["pbp_h1_subs_prior"] = np.nan
    nba_hist["mkt_move"] = pd.to_numeric(nba_hist.get("mkt_move"), errors="coerce")
    f3_mapped["mkt_move"] = pd.to_numeric(f3_mapped.get("mkt_move"), errors="coerce")
    if len(pbp_nfl):
        nfl_hist = nfl_hist.merge(pbp_nfl.drop(columns=["date"], errors="ignore"),
                                  on=["gid", "pn"], how="left")
    else:
        nfl_hist["pbp_trail_diff_rec_prior"] = np.nan
        nfl_hist["pbp_trail_diff_rush_prior"] = np.nan
    nfl_hist["pbp_trail_prior"] = np.where(
        nfl_hist["market_code"].astype(str) == "rush_yds",
        pd.to_numeric(nfl_hist.get("pbp_trail_diff_rush_prior"), errors="coerce"),
        pd.to_numeric(nfl_hist.get("pbp_trail_diff_rec_prior"), errors="coerce"))

    cells = []
    cohs = []
    fold_data_nba = {}
    fold_data_nfl = {}
    all_pred_frames = []
    seed_i = 0
    log("NBA F1/F2 folds ...")
    for fold in FOLDS:
        fn = fold["name"]
        tr_seasons, te_season = fold["train"], fold["test"]
        tr_main = nba_hist[nba_hist["is_main"] & nba_hist["season"].isin(tr_seasons)].copy()
        mm = fit_minutes_mix(tr_main)
        disp = fit_nba_disp(tr_main)
        te_all = nba_hist[nba_hist["season"] == te_season].copy()
        te_main = te_all[te_all["is_main"]].copy()
        te_alt = predict_nba(te_all[~te_all["is_main"]].copy(), mm, disp)
        tr_alt_rows = nba_hist[(~nba_hist["is_main"]) & nba_hist["season"].isin(tr_seasons)].copy()
        tr_alt = predict_nba(tr_alt_rows, mm, disp) if len(tr_alt_rows) else pd.DataFrame()
        fold_data_nba[fn] = {"mm": mm, "disp": disp, "te_alt": te_alt, "tr_alt": tr_alt,
                             "w_stats": compact_mm(mm, apply_minutes_w(te_alt, mm))}
        log(f"NBA {fn}: alt test rows={len(te_alt)} mm short={mm['r_short']:.3f} norm={mm['r_norm']:.3f}")
        bnames = {"market": "fair", "gauss": "p_GAUSS", "nb2": "p_NB2",
                  "nb2_role": "p_NB2_ROLE", "mix_nopool": "p_MIX2_NOPOOL"}
        for mk in NBA_STATS:
            sub = te_alt[te_alt["market_code"] == mk]
            if len(sub) < MIN_CELL_N:
                continue
            seed_i += 1
            cells.append(score_cell(f"HIST_ALT_{fn}_{mk}", "HIST_ALT", fn, "NBA", mk, "ALL",
                                    "ALT", sub, bnames, seed_i * 100))
            sub_up = sub[sub["line"] > sub["main_line"]]
            if len(sub_up) >= MIN_CELL_N:
                seed_i += 1
                cells.append(score_cell(f"HIST_UP_{fn}_{mk}", "HIST_UP_ALT", fn, "NBA", mk,
                                        "ALL", "UP_ALT", sub_up, bnames, seed_i * 100))
        # ladder coherence including main rungs
        comb = pd.concat([
            te_main.assign(p_MIX2=te_main["p_main"], p_GAUSS=te_main["p_main"], p_NB2=te_main["p_main"]),
            te_alt.assign(p_MIX2=te_alt["p_MIX2"], p_GAUSS=te_alt["p_GAUSS"], p_NB2=te_alt["p_NB2"])
        ], ignore_index=True)
        cohs.append(ladder_coherence(comb, ["p_MIX2", "p_GAUSS", "p_NB2"], f"HIST_{fn}"))
        # historical ROI arms (consensus ask, exact ceil fee proxy)
        for edge_min, tag in [(0.01, "1C"), (0.05, "5C"), (None, "ALL")]:
            roi_arm(f"HIST_{fn}_NBA_{tag}", "HIST_ROI", fn, "NBA", te_alt, "p_MIX2", "ask", "hit",
                    edge_min, date_col="date", seed=seed_i * 7 + 3, gid_col="gid")
        pf = te_alt.copy()
        pf["p_model"] = pf["p_MIX2"]
        pf["p_market"] = pf["fair"]
        pf["outcome"] = pf["hit"]
        pf["fold"] = fn
        all_pred_frames.append(pf[["p_model", "p_market", "outcome", "date", "gid", "sport",
                                   "fold", "market_code", "player", "line", "is_main"]].copy())

    log("NBA F3 zero-refit ...")
    all_main = nba_hist[nba_hist["is_main"]].copy()
    mm_all = fit_minutes_mix(all_main)
    disp_all = fit_nba_disp(all_main)
    hist_all_alt = predict_nba(nba_hist[~nba_hist["is_main"]].copy(), mm_all, disp_all)
    f3_alt = predict_nba(f3_mapped[~f3_mapped["is_main"]].copy(), mm_all, disp_all)
    f3_alt["p_existing"] = pd.to_numeric(f3_alt.get("model_p"), errors="coerce").clip(0.01, 0.99)
    f3_bnames = {"market": "yes_mid", "gauss": "p_GAUSS", "nb2": "p_NB2",
                 "existing": "p_existing", "mix_nopool": "p_MIX2_NOPOOL"}
    for mk in NBA_STATS:
        sub = f3_alt[f3_alt["market_code"] == mk]
        if len(sub) < MIN_CELL_N:
            continue
        seed_i += 1
        cells.append(score_cell(f"F3_ALT_{mk}", "F3_ALT", "F3", "NBA", mk, "ALL", "ALT",
                                sub, f3_bnames, seed_i * 100))
        sub_up = sub[sub["line"] > sub["main_line"]]
        if len(sub_up) >= MIN_CELL_N:
            seed_i += 1
            cells.append(score_cell(f"F3_UP_{mk}", "F3_UP_ALT", "F3", "NBA", mk, "ALL", "UP_ALT",
                                    sub_up, f3_bnames, seed_i * 100))
    f3_full = f3_mapped.copy()
    f3_full["p_MIX2"] = np.where(f3_full["is_main"], f3_full["p_main"], np.nan)
    f3_full["p_GAUSS"] = np.where(f3_full["is_main"], f3_full["p_main"], np.nan)
    f3_full["p_NB2"] = np.where(f3_full["is_main"], f3_full["p_main"], np.nan)
    f3map = f3_alt.set_index("ticker")[["p_MIX2", "p_GAUSS", "p_NB2"]].to_dict()
    alt_mask = ~f3_full["is_main"]
    for c in ["p_MIX2", "p_GAUSS", "p_NB2"]:
        f3_full.loc[alt_mask, c] = f3_full.loc[alt_mask, "ticker"].map(f3map[c]).astype(float)
    cohs.append(ladder_coherence(f3_full, ["p_MIX2", "p_GAUSS", "p_NB2"], "F3_PROPS"))
    for edge_min, tag in [(0.01, "1C"), (0.03, "3C"), (0.05, "5C"), (None, "ALL")]:
        roi_arm(f"F3_NBA_{tag}", "F3_ROI", "F3", "NBA", f3_alt, "p_MIX2", "own_ask", "hit_yes",
                edge_min, date_col="slate_date", seed=seed_i * 7 + 5, gid_col="gid")
    pf3 = f3_alt.copy()
    pf3["p_model"] = pf3["p_MIX2"]
    pf3["p_market"] = pf3["yes_mid"]
    pf3["outcome"] = pf3["hit_yes"]
    pf3["fold"] = "F3"
    pf3["date"] = pf3["slate_date"].astype(str)
    all_pred_frames.append(pf3[["p_model", "p_market", "outcome", "date", "gid", "sport",
                                "fold", "market_code", "player", "line", "is_main"]].copy())

    log("NFL F1/F2 folds ...")
    fold_data_nfl = {}
    for fold in FOLDS:
        fn = fold["name"]
        tr_seasons, te_season = fold["train"], fold["test"]
        tr_main = nfl_hist[nfl_hist["is_main"] & nfl_hist["season"].isin(tr_seasons)].copy()
        params = {mk: fit_nfl_mix(tr_main, mk) for mk in NFL_MARKETS}
        te_alt = predict_nfl(nfl_hist[(~nfl_hist["is_main"]) & (nfl_hist["season"] == te_season)].copy(), params)
        tr_alt = predict_nfl(nfl_hist[(~nfl_hist["is_main"]) & nfl_hist["season"].isin(tr_seasons)].copy(), params)
        te_main = nfl_hist[nfl_hist["is_main"] & (nfl_hist["season"] == te_season)].copy()
        fold_data_nfl[fn] = {"params": params, "te_alt": te_alt, "tr_alt": tr_alt}
        log(f"NFL {fn}: alt test rows={len(te_alt)} params=" + str({
            k: None if v is None else (round(v["r_lead"], 2), round(v["r_trail"], 2), round(v["disp"], 1))
            for k, v in params.items()}))
        bnames = {"market": "fair", "gauss": "p_GAUSS", "nb2": "p_NB2", "single": "p_MIX2_NOPOOL"}
        for mk in NFL_MARKETS:
            sub = te_alt[te_alt["market_code"] == mk]
            if len(sub) < MIN_CELL_N:
                continue
            seed_i += 1
            cells.append(score_cell(f"NFL_ALT_{fn}_{mk}", "NFL_ALT", fn, "NFL", mk, "ALL",
                                    "ALT", sub, bnames, seed_i * 100))
            sub_up = sub[sub["line"] > sub["main_line"]]
            if len(sub_up) >= MIN_CELL_N:
                seed_i += 1
                cells.append(score_cell(f"NFL_UP_{fn}_{mk}", "NFL_UP_ALT", fn, "NFL", mk, "ALL",
                                        "UP_ALT", sub_up, bnames, seed_i * 100))
        comb = pd.concat([
            te_main.assign(p_MIX2=te_main["p_main"], p_GAUSS=te_main["p_main"], p_NB2=te_main["p_main"]),
            te_alt.assign(p_MIX2=te_alt["p_MIX2"], p_GAUSS=te_alt["p_GAUSS"], p_NB2=te_alt["p_NB2"])
        ], ignore_index=True)
        cohs.append(ladder_coherence(comb, ["p_MIX2", "p_GAUSS", "p_NB2"], f"NFL_{fn}"))
        for edge_min, tag in [(0.01, "1C"), (None, "ALL")]:
            roi_arm(f"NFL_{fn}_{tag}", "NFL_ROI", fn, "NFL", te_alt, "p_MIX2", "ask", "hit",
                    edge_min, date_col="date", seed=seed_i * 7 + 9, gid_col="gid")
        pf = te_alt.copy()
        pf["p_model"] = pf["p_MIX2"]
        pf["p_market"] = pf["fair"]
        pf["outcome"] = pf["hit"]
        pf["fold"] = fn
        all_pred_frames.append(pf[["p_model", "p_market", "outcome", "date", "gid", "sport",
                                   "fold", "market_code", "player", "line", "is_main"]].copy())

    # ---------------- creative candidate walk-forward tests ----------------
    log("creative candidate tests ...")
    creative_skipped = []
    # C1: market main-line move (DuckDB odds_hist / quote_time_log)
    for fold in FOLDS:
        fn = fold["name"]
        fd = fold_data_nba.get(fn)
        if fd is None or len(fd["tr_alt"]) == 0:
            creative_skipped.append(f"C1_{fn}_no_train_alt")
            continue
        _cc = aim_creative_cell(f"CREATIVE_C1_{fn}_NBA_ALT", "CREATIVE_HIST", fn, "NBA", "ALL", "ALT",
                                fd["tr_alt"], fd["te_alt"], "p_MIX2", "mkt_move", seed_i * 61 + 1)
        if _cc is not None:
            cells.append(_cc)
    _cc = aim_creative_cell("CREATIVE_C1_F3_NBA_ALT", "CREATIVE_F3", "F3", "NBA", "ALL", "ALT",
                            hist_all_alt, f3_alt, "p_MIX2", "mkt_move", seed_i * 61 + 2)
    if _cc is not None:
        cells.append(_cc)
    # C2: NBA PBP rotation quick-hook prior
    if "pbp_h1_subs_prior" in f3_alt.columns and fold_data_nba.get("F2") is not None:
        te25 = fold_data_nba["F2"]["te_alt"].copy()
        te25["date_s"] = te25["date"].astype(str)
        _cc = aim_creative_cell("CREATIVE_C2_F3_NBA_PBP", "CREATIVE_F3", "F3", "NBA", "ALL", "ALT",
                                te25, f3_alt, "p_MIX2", "pbp_h1_subs_prior", seed_i * 61 + 3)
        if _cc is not None:
            cells.append(_cc)
        tr_c2 = te25[te25["date_s"] < "2026-02-01"].copy()
        te_c2 = te25[te25["date_s"] >= "2026-02-01"].copy()
        if len(tr_c2) >= 100 and len(te_c2) >= MIN_CELL_N:
            _cc = aim_creative_cell("CREATIVE_C2_AUX_2025_26", "CREATIVE_AUX", "AUX_2025_26", "NBA", "ALL",
                                    "ALT", tr_c2, te_c2, "p_MIX2", "pbp_h1_subs_prior", seed_i * 61 + 4)
            if _cc is not None:
                cells.append(_cc)
        else:
            creative_skipped.append("C2_aux_too_few")
    else:
        creative_skipped.append("C2_pbp_missing")
    # C3: NFL PBP trailing-script usage prior (auxiliary chronological WF 2025-26)
    if fold_data_nfl.get("F2") is not None:
        te_nfl = fold_data_nfl["F2"]["te_alt"].copy()
        te_nfl["date_s"] = te_nfl["date"].astype(str)
        te_nfl = te_nfl.dropna(subset=["pbp_trail_prior", "p_MIX2"])
        if len(te_nfl) >= 300:
            dates = np.sort(te_nfl["date_s"].unique())
            cut = dates[max(int(len(dates) * 0.6), 1)] if len(dates) > 2 else dates[-1]
            tr_c3 = te_nfl[te_nfl["date_s"] < cut].copy()
            te_c3 = te_nfl[te_nfl["date_s"] >= cut].copy()
            if len(tr_c3) >= 100 and len(te_c3) >= MIN_CELL_N:
                _cc = aim_creative_cell("CREATIVE_C3_AUX_NFL_PBP", "CREATIVE_AUX", "AUX_2025_26", "NFL", "ALL",
                                        "ALT", tr_c3, te_c3, "p_MIX2", "pbp_trail_prior", seed_i * 61 + 5)
                if _cc is not None:
                    cells.append(_cc)
            else:
                creative_skipped.append("C3_aux_too_few")
        else:
            creative_skipped.append(f"C3_nfl_pbp_matched_rows={len(te_nfl)}")
    else:
        creative_skipped.append("C3_no_nfl_f2")

    mult = apply_q()
    log(f"formal tests={mult['n_tests']} BH<=0.05={mult['n_bh_le_005']} Holm<=0.05={mult['n_holm_le_005']}")
    verdicts = compute_verdict(cells, ROI_LOOKUP, f3_cov, cohs)
    log(f"verdict={verdicts['verdict']} edge={verdicts['edge']} deployable={verdicts['deployable_fix']}")

    # ---------------- frozen verification + maker diagnostic ----------------
    log("running frozen verification + maker diagnostic ...")
    frozen = run_frozen_verification(f3_alt[f3_alt["market_code"] == "pts"].copy())
    maker = run_maker_diag()

    # ---------------- OOS preds CSV (deleted later if non-winner) ----------------
    preds_meta = {"rows": 0}
    try:
        if len(all_pred_frames):
            preds = pd.concat(all_pred_frames, ignore_index=True)
            preds = preds.drop_duplicates(["fold", "sport", "gid", "market_code", "player", "line"])
            preds.to_csv(OUT_PREDS, index=False)
            preds_meta = {"rows": int(len(preds)), "path": str(OUT_PREDS),
                          "cols": list(preds.columns)}
            log(f"wrote OOS preds {len(preds)} rows")
    except Exception as exc:
        preds_meta["error"] = str(exc)[:300]

    box_diag = box_role_diag(ALL_SEASONS)
    result = {
        "study": STUDY, "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "verdicts": verdicts, "multiplicity": mult,
        "nba_audit": nba_audit, "nfl_audit": nfl_audit, "f3_coverage": f3_cov,
        "pbp_meta": {"nba_rotation": pbp_nba_meta, "nfl_trailing": pbp_nfl_meta},
        "nba_minutes_mix": {fn: fold_data_nba[fn]["w_stats"] for fn in fold_data_nba},
        "nba_minutes_mix_all_hist": compact_mm(mm_all, apply_minutes_w(hist_all_alt, mm_all)),
        "nba_dispersion": {fn: compact_disp(fold_data_nba[fn]["disp"]) for fn in fold_data_nba},
        "nba_dispersion_all_hist": compact_disp(disp_all),
        "box_role_shot_attempt_diag": box_diag,
        "nfl_mix_params": {fn: compact_params_nfl(fold_data_nfl[fn]["params"]) for fn in fold_data_nfl},
        "ladder_coherence": cohs, "cells": cells,
        "creative_skipped": creative_skipped,
        "f3_roi": ROI_LOOKUP, "frozen": frozen, "maker": maker, "preds": preds_meta,
        "own_reflection": {
            "minutes_mixture": "two-component log-ratio Gaussian mixture (shortened vs normal minutes) with logistic state weight; shared across pts/tpm/reb/ast via stat priors",
            "nfl_script_mixture": "two-component NB2 mixture over early-down/leading vs trailing-script usage states with logistic script weight",
            "anchoring": "every rung anchored by location shift to market main-line probability; main rung equals market by construction; 0 inversions by monotonicity",
        },
    }
    md = render_markdown(result)
    OUT_MD.write_text(md)
    OUT_JSON.write_text(json.dumps(clean(result), indent=1, default=str))
    appended = False if SMOKE else append_master(result)
    log(f"wrote {OUT_JSON.name} + {OUT_MD.name}; master_appended={appended}")
    try:
        import gzip as _gz
        if verdicts["edge"]:
            gzp = OUT_PREDS.with_suffix(OUT_PREDS.suffix + ".gz")
            with open(OUT_PREDS, "rb") as fi_, _gz.open(gzp, "wb") as fo_:
                shutil.copyfileobj(fi_, fo_)
            OUT_PREDS.unlink(missing_ok=True)
            log(f"kept gzipped OOS preds for EDGE winner: {gzp}")
        else:
            OUT_PREDS.unlink(missing_ok=True)
            log("deleted OOS preds CSV per non-winner disk hygiene")
    except Exception as exc:
        log(f"preds cleanup note: {exc}")
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    summary = {"verdict": verdicts["verdict"], "edge": verdicts["edge"],
               "deployable_fix": verdicts["deployable_fix"],
               "h1_nba_core_pass": verdicts["h1_nba_core_pass"],
               "h1_nba_f3_score_pass": verdicts["h1_nba_f3_score_pass"],
               "h2_nba_role_pass": verdicts["h2_nba_role_pass"],
               "h2_nfl_script_pass": verdicts["h2_nfl_script_pass"],
               "h3_coherence_ok": verdicts["h3_anchor_shared_coherence_ok"],
               "f3_taker_roi_pass": verdicts["f3_taker_roi_pass"],
               "f3_coverage_gate": verdicts["f3_coverage_gate"],
               "nba_hist_rows": int(len(nba_hist)), "nfl_hist_rows": int(len(nfl_hist)),
               "f3_prop_yes_legs": f3_cov["prop_yes_legs"], "f3_prop_dates": f3_cov["prop_yes_dates"],
               "tests": mult["n_tests"], "bh_le_005": mult["n_bh_le_005"],
               "holm_le_005": mult["n_holm_le_005"],
               "frozen_n": frozen.get("n_preds"), "blind": frozen.get("blind", {}).get("result"),
               "preds_rows": preds_meta.get("rows")}
    print(json.dumps(clean(summary), indent=1))
    log(f"done in {time.time()-T0:.1f}s")


def _boot_md(bt, bname):
    if not bt:
        return f"- {bname}: n/a"
    qb = bt.get("q_brier")
    ql = bt.get("q_ll")
    return (f"- {bname}: n={bt.get('n')} "
            f"dBrier={fnum(bt.get('d_brier'), 5)} "
            f"CIg={fmt_ci(bt.get('ci_gid', {}).get('d_brier'), 5)} "
            f"CId={fmt_ci(bt.get('ci_date', {}).get('d_brier'), 5)} "
            f"qBH={fnum(qb, 4)} qHolm={fnum(bt.get('qholm_brier'), 4)}; "
            f"dLL={fnum(bt.get('d_ll'), 5)} "
            f"CIg={fmt_ci(bt.get('ci_gid', {}).get('d_ll'), 5)} "
            f"CId={fmt_ci(bt.get('ci_date', {}).get('d_ll'), 5)} "
            f"qBH={fnum(ql, 4)} qHolm={fnum(bt.get('qholm_ll'), 4)}")


def _roi_md(ro):
    return (f"- {ro.get('arm_id')} ({ro.get('family')}/{ro.get('fold')}/{ro.get('sport')}, "
            f"edge_min={ro.get('edge_min')}): n={ro.get('n')} dates={ro.get('n_dates')} "
            f"stake$={fnum(ro.get('cost_sum'), 2)} P/L$={fnum(ro.get('profit_sum'), 2)} "
            f"ROI={fnum(ro.get('roi'), 4)} "
            f"CIg={fmt_ci(ro.get('ci_gid'), 4)} CId={fmt_ci(ro.get('ci_date'), 4)} "
            f"p_cons={fnum(ro.get('p_cons'), 4)} qBH={fnum(ro.get('q'), 4)} "
            f"qHolm={fnum(ro.get('qholm'), 4)} mean_ask={fnum(ro.get('mean_ask'), 4)} "
            f"mean_hit={fnum(ro.get('mean_hit'), 4)}")


def render_markdown(res):
    v = res.get("verdicts", {})
    cov = res.get("f3_coverage", {})
    mult = res.get("multiplicity", {})
    na = res.get("nba_audit", {})
    fa = res.get("nfl_audit", {})
    cells = res.get("cells", [])
    rois = res.get("f3_roi", {})
    fr = res.get("frozen", {})
    mk = res.get("maker", {})
    cohs = res.get("ladder_coherence", [])
    L = []
    L.append("# FBQ-770: Explicit mixture distributions for alternate-line ladders")
    L.append("")
    L.append(f"Generated (UTC): {res.get('generated_utc')}  ")
    L.append(f"Study: {res.get('study')} | verdict: **{v.get('verdict')}** "
             f"(EDGE={v.get('edge')}, DEPLOYABLE_FIX={v.get('deployable_fix')})")
    L.append("")
    L.append("## 1. Verdict and gate")
    L.append("")
    L.append(f"- Fail-closed gate: {v.get('fail_closed_note')}")
    L.append(f"- EDGE={v.get('edge')}; DEPLOYABLE_FIX={v.get('deployable_fix')}; "
             f"F3 coverage gate={v.get('f3_coverage_gate')}")
    L.append(f"- H1 NBA core (F1/F2 mixture beats market + smooth gauss/NB2 on "
             f"clustered Brier+log-loss): {v.get('h1_nba_core_pass')} "
             f"(cells passing all baselines {v.get('h1_nba_hist_all_pass')}/"
             f"{v.get('h1_nba_hist_primary_n')}; vs market "
             f"{v.get('h1_nba_hist_mkt_pass')}; vs parent gauss/NB2 "
             f"{v.get('h1_nba_hist_parent_pass')})")
    L.append(f"- H1 NBA F3 score check: {v.get('h1_nba_f3_score_pass')} "
             f"(cells passing {v.get('h1_nba_f3_all_pass')}/"
             f"{v.get('h1_nba_f3_primary_n')}; vs market {v.get('h1_nba_f3_mkt_pass')})")
    L.append(f"- H2 NBA role-pooled dispersion vs no-pool: {v.get('h2_nba_role_pass')} "
             f"({v.get('h2_nba_role_passed')}/{v.get('h2_nba_role_cells')} cells)")
    L.append(f"- H2 NFL script mixture upper-tail: {v.get('h2_nfl_script_pass')} "
             f"({v.get('h2_nfl_upper_passed')}/{v.get('h2_nfl_upper_cells')} cells)")
    L.append(f"- H3 anchored shared mixtures ladder coherence OK: "
             f"{v.get('h3_anchor_shared_coherence_ok')} "
             f"(mixed inversions={v.get('ladder_inversions_mix2')}; ladders="
             f"{v.get('ladders_checked')}; pairs={v.get('ladder_pairs_checked')})")
    L.append(f"- F3 taker real-ask ROI gate: {v.get('f3_taker_roi_pass')}; "
             f"passing arms={v.get('f3_roi_pass_arms')}")
    L.append(f"- Multiplicity: formal tests={mult.get('n_tests')}; BH<=0.05="
             f"{mult.get('n_bh_le_005')}; Holm<=0.05={mult.get('n_holm_le_005')}")
    L.append("")
    L.append("## 2. Hypotheses and mechanism")
    L.append("")
    L.append("- **H1 NBA minutes mixture**: two-component log-ratio Gaussian mixture "
             "(shortened vs normal minutes) with logistic state weight; shared mixtures "
             "anchored at each ladder's market main rung. Reported per fold and market below.")
    L.append("- **H2 NFL script mixture**: two-component NB2 mixture over early-down/leading "
             "vs trailing-script usage states with logistic script weight, evaluated on "
             "upper-tail ladders.")
    L.append("- **H2 NBA role pooling**: hierarchical pooling of shot-attempt/stat dispersion "
             "by current lineup role for low-prior-game players.")
    L.append("- **H3 anchoring/shared mixture**: all alternate rungs anchored to the same "
             "market main line; monotone survival gives 0 inversions by construction.")
    L.append("")
    L.append("Ladder coherence:")
    for c in cohs:
        L.append(f"- {c.get('label')}: ladders={c.get('ladders')} pairs={c.get('pairs')} "
                 f"inversions={c.get('inversions')}")
    L.append("")
    L.append("NBA minutes mixture (fold -> short/normal ratio, sd, weight stats):")
    for fn, mm in res.get("nba_minutes_mix", {}).items():
        L.append(f"- {fn}: r_short={fnum(mm.get('r_short'), 4)} r_norm={fnum(mm.get('r_norm'), 4)} "
                 f"sd_short={fnum(mm.get('sd_short'), 4)} sd_norm={fnum(mm.get('sd_norm'), 4)} "
                 f"mean_w_short_test={fnum(mm.get('mean_w_short_test'), 4)} "
                 f"n_fit={mm.get('n_fit')}")
    mmh = res.get("nba_minutes_mix_all_hist", {})
    L.append(f"- all-hist frozen: r_short={fnum(mmh.get('r_short'), 4)} "
             f"r_norm={fnum(mmh.get('r_norm'), 4)} n_fit={mmh.get('n_fit')}")
    L.append("")
    L.append("NFL script mixture params (fold -> market):")
    for fn, d in res.get("nfl_mix_params", {}).items():
        for mkt, prm in d.items():
            L.append(f"- {fn}/{mkt}: r_lead={fnum(prm.get('r_lead'), 3)} "
                     f"r_trail={fnum(prm.get('r_trail'), 3)} disp={fnum(prm.get('disp'), 3)} "
                     f"n_fit={prm.get('n_fit')}")
    L.append("")
    L.append("## 3. OOS results: calibration and score (clustered bootstrap)")
    L.append("")
    L.append("Primary cells (all cells with baseline deltas; negative dBrier/dLL = better than baseline):")
    for c in cells:
        L.append("")
        L.append(f"### {c.get('cell_id')} | {c.get('family')} | {c.get('fold')} | "
                 f"{c.get('sport')} | {c.get('market_code')} | scope={c.get('scope')} | "
                 f"n={c.get('n')} dates={c.get('n_dates')} | hit={fnum(c.get('hit_rate'), 4)}")
        L.append(f"  model: Brier={fnum(c.get('brier_model'), 5)} LL={fnum(c.get('ll_model'), 5)} "
                 f"gamma={fnum(c.get('gamma'), 4)} n_train={c.get('n_train')}")
        for bn in sorted((c.get("boots") or {}).keys()):
            L.append("  " + _boot_md(c["boots"][bn], bn))
    L.append("")
    L.append("## 4. ROI arms (exact ceil taker fee; real-vig consensus / real Kalshi asks)")
    L.append("")
    if not rois:
        L.append("- none")
    for aid in sorted(rois.keys()):
        L.append(_roi_md(rois[aid]))
    L.append("")
    L.append("## 5. Creative candidate variables (t2735u, strict WF OOS)")
    L.append("")
    creat = [c for c in cells if str(c.get("family", "")).startswith("CREATIVE")]
    if not creat:
        L.append("- none evaluated; skipped notes: " + str(res.get("creative_skipped")))
    for c in creat:
        L.append(f"- {c.get('cell_id')} ({c.get('family')}/{c.get('fold')}/{c.get('sport')}/"
                 f"{c.get('scope')}): n={c.get('n')} gamma={fnum(c.get('gamma'), 4)} "
                 f"dBrier_vs_base={fnum((c.get('boots', {}).get('base_mix') or {}).get('d_brier'), 5)} "
                 f"CIg={fmt_ci((c.get('boots', {}).get('base_mix') or {}).get('ci_gid', {}).get('d_brier'), 5)} "
                 f"CId={fmt_ci((c.get('boots', {}).get('base_mix') or {}).get('ci_date', {}).get('d_brier'), 5)} "
                 f"qBH={fnum((c.get('boots', {}).get('base_mix') or {}).get('q_brier'), 4)}")
    L.append(f"- skipped: {res.get('creative_skipped')}")
    L.append("")
    L.append("## 6. Data, coverage and guardrails")
    L.append("")
    L.append("- NBA audit: " + json.dumps(na, default=str))
    L.append("- NFL audit: " + json.dumps(fa, default=str))
    L.append("- F3 coverage: " + json.dumps(cov, default=str))
    L.append("- PBP metadata: " + json.dumps(res.get("pbp_meta"), default=str))
    L.append("- Box role shot-attempt diagnostic: " + json.dumps(res.get("box_role_shot_attempt_diag"), default=str))
    L.append("- Guardrails: translated_main_fair never used; real-vig consensus_main / "
             "book_contract and real Kalshi asks only; ET slate_date joins; full multi-date "
             "F3 coverage gate; exact ceil fee ceil(7*p*(1-p))/100; spread<=0.05; DNP/scalar "
             "excluded; Nov 28-29 excluded; no bets/APIs/secrets; SQLite read-only "
             "(?mode=ro) for odds_hist.db only.")
    L.append("")
    L.append("## 7. Frozen evaluator + blind recompute")
    L.append("")
    L.append("- frozen: " + json.dumps(fr, default=str))
    L.append("")
    L.append("## 8. Maker diagnostic (fill-conditional, FBQ-400 shadow_sim)")
    L.append("")
    L.append("- maker: " + json.dumps(mk, default=str))
    L.append("")
    L.append("## 9. Strongest counterargument and reflection")
    L.append("")
    L.append("- The market main-line anchor absorbs most of the location signal; any "
             "alternate-rung gain over the smooth density must come from shape (skew/kurtosis/"
             "bimodality) that survives both game- and date-clustered CIs and multiplicity. "
             "A mixture that only matches the market is not an edge; a shape gain that fails "
             "clustered CIs or fee-adjusted real-ask ROI is at most a risk/calibration fix.")
    L.append("- Reflection: " + json.dumps(res.get("own_reflection"), default=str))
    L.append("- Limitations: NBA historical alternate rungs come from odds_hist 2+ book "
             "consensus lines; NBA PBP rotation prior covers only 2025-26 slim + 2026-27 raw "
             "feeds; NFL PBP trailing prior covers 2025 play-by-play only; F3 is a single "
             "Dec-2026 window (secondary execution check).")
    L.append("")
    L.append("## 10. Artifacts")
    L.append("")
    L.append("- Script: `research/freebuff_runs/fbq770_prob_mixture_minutes_yardage_ladders.py`")
    L.append("- Metrics: `research/freebuff_runs/fbq770_prob_mixture_minutes_yardage_ladders.json`")
    L.append("- OOS preds CSV is deleted after frozen verification per non-winner disk hygiene "
             "(gzipped and kept only for a certified EDGE winner).")
    L.append("- No git commit/push; no live wiring or bets.")
    L.append("")
    return "\n".join(L)


def append_master(res):
    marker = "<!-- FBQ-770 verified summary -->"
    try:
        txt = MASTER.read_text() if MASTER.exists() else ""
        if marker in txt or "## FBQ-770 verified summary" in txt:
            return False
        v = res.get("verdicts", {})
        cov = res.get("f3_coverage", {})
        mult = res.get("multiplicity", {})
        na = res.get("nba_audit", {})
        fa = res.get("nfl_audit", {})
        fr = res.get("frozen", {})
        mk = res.get("maker", {})
        cells = res.get("cells", [])
        rois = res.get("f3_roi", {})
        hist_cells = [c for c in cells if c.get("family") in ("HIST_ALT", "HIST_UP_ALT")]
        f3_cells = [c for c in cells if c.get("family") in ("F3_ALT", "F3_UP_ALT")]
        best_hist = None
        for c in hist_cells:
            for bn, bt in (c.get("boots") or {}).items():
                if bn in ("market", "gauss", "nb2") and bt.get("d_brier") is not None:
                    key = float(bt["d_brier"])
                    if best_hist is None or key < best_hist[0]:
                        best_hist = (key, c, bn, bt)
        best_f3 = None
        best_f3_mkt = None
        for c in f3_cells:
            for bn, bt in (c.get("boots") or {}).items():
                if bn in ("market", "gauss", "nb2") and bt.get("d_brier") is not None:
                    key = float(bt["d_brier"])
                    if best_f3 is None or key < best_f3[0]:
                        best_f3 = (key, c, bn, bt)
                    if bn == "market" and (best_f3_mkt is None or key < best_f3_mkt[0]):
                        best_f3_mkt = (key, c, bn, bt)
        f3_roi_arms = [r for r in rois.values() if r.get("fold") == "F3"]
        best_roi = None
        for r in f3_roi_arms:
            if r.get("roi") is not None and r.get("n", 0) >= 50:
                if best_roi is None or r["roi"] > best_roi["roi"]:
                    best_roi = r
        nba_mm = res.get("nba_minutes_mix_all_hist", {})
        lines = []
        lines.append(marker)
        lines.append("## FBQ-770 verified summary (2026-12-26) — Explicit mixture distributions for alternate-line ladders")
        lines.append(
            f"1. **Verdict: {v.get('verdict')}** (EDGE={v.get('edge')}, DEPLOYABLE_FIX={v.get('deployable_fix')}); "
            f"H1_NBA_core={v.get('h1_nba_core_pass')} F3_score={v.get('h1_nba_f3_score_pass')} "
            f"H2_NBA_role={v.get('h2_nba_role_pass')} H2_NFL_script={v.get('h2_nfl_script_pass')} "
            f"H3_coherence={v.get('h3_anchor_shared_coherence_ok')} "
            f"F3_taker_ROI_pass={v.get('f3_taker_roi_pass')} F3_coverage_gate={v.get('f3_coverage_gate')}; "
            f"mult tests={mult.get('n_tests')} BH<=0.05={mult.get('n_bh_le_005')} Holm<=0.05={mult.get('n_holm_le_005')}.")
        if best_hist is not None:
            _, c, bn, bt = best_hist
            hs = (f"{c.get('cell_id')} vs {bn} n={c.get('n')} dBrier={fnum(bt.get('d_brier'), 5)} "
                  f"CIg={fmt_ci(bt.get('ci_gid', {}).get('d_brier'), 5)} "
                  f"CId={fmt_ci(bt.get('ci_date', {}).get('d_brier'), 5)} qBH={fnum(bt.get('q_brier'), 4)}")
        else:
            hs = "n/a"
        if best_f3 is not None:
            _, c, bn, bt = best_f3
            fs = (f"{c.get('cell_id')} vs {bn} n={c.get('n')} dBrier={fnum(bt.get('d_brier'), 5)} "
                  f"CIg={fmt_ci(bt.get('ci_gid', {}).get('d_brier'), 5)} "
                  f"CId={fmt_ci(bt.get('ci_date', {}).get('d_brier'), 5)} qBH={fnum(bt.get('q_brier'), 4)}")
            if best_f3_mkt is not None:
                _, cm, _, bm = best_f3_mkt
                fs += (f"; F3 vs market min dBrier={fnum(bm.get('d_brier'), 5)} "
                       f"({cm.get('cell_id')}, CIg={fmt_ci(bm.get('ci_gid', {}).get('d_brier'), 5)})")
        else:
            fs = "n/a"
        if best_roi is not None:
            rs = (f"{best_roi.get('arm_id')} n={best_roi.get('n')} "
                  f"stake$={fnum(best_roi.get('cost_sum'), 2)} P/L$={fnum(best_roi.get('profit_sum'), 2)} "
                  f"ROI={fnum(best_roi.get('roi'), 4)} "
                  f"CIg={fmt_ci(best_roi.get('ci_gid'), 4)} CId={fmt_ci(best_roi.get('ci_date'), 4)} "
                  f"qBH={fnum(best_roi.get('q'), 4)}")
        else:
            rs = "n/a"
        lines.append(f"2. **OOS metric & clustered 95% CI (most negative dBrier):** hist {hs}; F3 {fs}; best F3 real-ask ROI {rs}.")
        lines.append(
            f"3. **Mechanism & coverage:** NBA minutes mixture frozen r_short={fnum(nba_mm.get('r_short'), 3)} "
            f"r_norm={fnum(nba_mm.get('r_norm'), 3)}; NBA hist rows={na.get('base_rows_kept')}+{na.get('alt_rows_kept')} "
            f"alt consensus-main (translated_main_fair=0); NFL rows={fa.get('rows_kept')} alt={fa.get('alt_rows')}; "
            f"F3 NBA prop YES legs={cov.get('prop_yes_legs')} dates={cov.get('prop_yes_dates')} "
            f"global={cov.get('global_quote_yes_legs')}/{cov.get('global_quote_yes_dates')} gate={cov.get('coverage_gate_global_15dates_23klegs')}; "
            f"ET slate_date agree={fnum(cov.get('et_recompute_agree_rate'), 3)}; DNP excluded={cov.get('dnp_out_rows_excluded')}; "
            f"PBP={json.dumps(res.get('pbp_meta'), default=str)}.")
        lines.append(
            f"4. **Counterargument / guardrails:** fail-closed verdict requires mixture shape gain to "
            f"survive both game/date clustered CIs, BH/Holm, 0 ladder inversions and real-ask fee-adjusted ROI; "
            f"frozen_evaluator ran={fr.get('ran')} n={fr.get('n_preds')} blind={fr.get('blind', {}).get('result')} "
            f"reproduction_ok={fr.get('blind', {}).get('reproduction_ok')}; maker diagnostic only "
            f"(shadow_sim dates={mk.get('et_dates')}, maker_claim_allowed={mk.get('maker_claim_allowed')}); "
            f"exact ceil fee, spread<=0.05, Nov28-29/DNP excluded, no SQLite writes, no bets/APIs/secrets.")
        lines.append(
            "5. **Artifacts:** `research/freebuff_runs/fbq770_prob_mixture_minutes_yardage_ladders.py`, "
            "`.json`, `.md`; `_preds.csv` deleted after frozen verification per non-winner disk hygiene; "
            "no git commit/push.")
        block = "\n".join(lines) + "\n\n"
        with open(MASTER, "a") as f:
            f.write(block)
        return True
    except Exception as exc:
        log(f"append_master error: {exc}")
        return False


if __name__ == "__main__":
    main()
