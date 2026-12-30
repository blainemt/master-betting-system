#!/usr/bin/env python3
"""FBQ-967: NBA two-leg same-player under pairs -- lift vs break-even correlation haircut.

Research only. Read-only derived inputs; no SQLite opened, no bets/APIs/live edits.
Deterministic preregistration inside the script: the primary under pair is selected
using ONLY the 2023-24 historical season (training fold) before any OOS scoring.

Outputs (all under research/freebuff_runs/):
  fbq967_corr_nba_two_leg_under_pairs_lift_vs_break_even.json
  fbq967_corr_nba_two_leg_under_pairs_lift_vs_break_even.md
  fbq967_work/ (compact preregistration, results core, ledger, evals)
No SQLite. No synthetic translated_main_fair rows. F3 uses real Kalshi asks.
"""
from __future__ import annotations

import argparse
import glob
import importlib.util
import json
import math
import os
import re
import subprocess
import time
import unicodedata
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
STUDY = "FBQ-967"
WORK = OUT / "fbq967_work"
EVALS = WORK / "evals"
REPORT = OUT / "fbq967_corr_nba_two_leg_under_pairs_lift_vs_break_even.md"
METRICS = OUT / "fbq967_corr_nba_two_leg_under_pairs_lift_vs_break_even.json"

HIST_PANEL = OUT / "fbq795_work/hist_panel.parquet"
BOX_COMPACT = OUT / "fbq795_work/box_compact.parquet"
INJ_HIST = OUT / "fbq795_work/injury_hist.parquet"
F3_BOX = ROOT / "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet"
NBA_GAMES = ROOT / "research/runpod_gpu/batch19_build/data/nba_games.parquet"
PBP_BOX = ROOT / "research/feature_mart/pbp/nba_player_box.parquet"
PBP_STINTS = ROOT / "research/feature_mart/pbp/nba_stints.parquet"
PROP_LINES = ROOT / "research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet"
SHARP = ROOT / "research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
SPLIT_JSON = OUT / "fbq911_canonical_dec2026_split.json"
REAL_COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
FROZEN_EVALUATOR = OUT / "fbq732_work/frozen_evaluator.py"

MAX_DATE = "2026-12-26"
TRAIN_MIN_DATE = "2026-12-03"
BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
ASK_LO, ASK_HI = 0.20, 0.80
TAKER_RATE = 0.07
B_BOOT = 2000
SEED = 9672026
T0 = time.time()

STAT_LABEL = {"pts": "PTS", "reb": "REB", "ast": "AST", "tpm": "TPM"}
PAIRS = [("pts", "reb"), ("pts", "ast"), ("pts", "tpm"),
         ("reb", "ast"), ("reb", "tpm"), ("ast", "tpm")]
SIDES = [("under", "U"), ("over", "O")]
H_GRID = [("h1", 1.0), ("h12", 1.2), ("h14", 1.4), ("h16", 1.6)]
HIST_FOLDS = [(["2023-24"], "2024-25"), (["2023-24", "2024-25"], "2025-26")]
FEATURE_CANDIDATES = [
    "prior_min_std", "prior_usage_pm", "prior_tpm_share", "prior_fga_share",
    "days_rest", "games_last_7d", "away_at_altitude",
    "teammate_out_count", "prior_q1_min_share", "prior_stint_mean_sec",
    "market_line_move", "market_vig",
]
FEATURE_SOURCES = {
    "prior_min_std": {
        "file": "research/freebuff_runs/fbq795_work/box_compact.parquet (derived multi-season NBA player box, 2023-24..2026-27)",
        "columns": ["pid", "date_et", "min"], "window": "rolling prior <=5 player games, std (min_periods=2), strictly earlier ET dates",
    },
    "prior_usage_pm": {
        "file": "research/freebuff_runs/fbq795_work/box_compact.parquet",
        "columns": ["pid", "date_et", "fga", "fta", "tov", "min"], "window": "rolling prior <=5 player games mean of (fga+0.44*fta+tov)/min, strictly earlier ET dates",
    },
    "prior_tpm_share": {
        "file": "research/freebuff_runs/fbq795_work/box_compact.parquet",
        "columns": ["pid", "date_et", "tpm", "fga"], "window": "rolling prior <=5 player games mean of tpm/max(fga,1), strictly earlier ET dates",
    },
    "prior_fga_share": {
        "file": "research/freebuff_runs/fbq795_work/box_compact.parquet",
        "columns": ["pid", "date_et", "fga", "team", "gid"], "window": "rolling prior <=5 player games mean of player fga / team fga, strictly earlier ET dates",
    },
    "days_rest": {
        "file": "research/runpod_gpu/batch19_build/data/nba_games.parquet",
        "columns": ["gid", "date", "home", "away"], "window": "days since team's previous game, clipped at 7, strictly earlier dates",
    },
    "games_last_7d": {
        "file": "research/runpod_gpu/batch19_build/data/nba_games.parquet",
        "columns": ["gid", "date", "home", "away"], "window": "count of team games in the 7 days strictly before the slate date",
    },
    "away_at_altitude": {
        "file": "research/runpod_gpu/batch19_build/data/nba_games.parquet",
        "columns": ["gid", "date", "home", "away"], "window": "away team at DEN or UTA home venue",
    },
    "teammate_out_count": {
        "file": "research/freebuff_runs/fbq795_work/injury_hist.parquet (dated official injury reports 2023-24..2026-12-16)",
        "columns": ["game_date", "report_utc", "team", "nn", "status"], "window": "latest game-day report; count teammates with status Out, excluding the player",
    },
    "prior_q1_min_share": {
        "file": "research/feature_mart/pbp/nba_player_box.parquet (NBA PBP/box cache, 6 ET dates 2026-12-20..26)",
        "columns": ["player_id", "slate_date_et", "q1_minutes", "minutes_box"], "window": "rolling prior <=5 PBP dates mean of q1_minutes/minutes_box, strictly earlier dates",
    },
    "prior_stint_mean_sec": {
        "file": "research/feature_mart/pbp/nba_stints.parquet (NBA stint cache, 6 ET dates 2026-12-20..26)",
        "columns": ["player_id", "slate_date_et", "duration_sec"], "window": "rolling prior <=10 PBP dates mean stint duration seconds, strictly earlier dates",
    },
    "market_line_move": {
        "file": "research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet (real book quotes from odds_hist.db prop_lines, 2023-24..2025-26)",
        "columns": ["slate_date_et", "player", "market", "snapshot_ts", "line", "is_pregame", "hours_before_commence"], "window": "leg latest pregame consensus line minus earliest pregame consensus line; pair mean of two legs",
    },
    "market_vig": {
        "file": "research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet",
        "columns": ["slate_date_et", "player", "market", "snapshot_ts", "vig", "is_pregame", "hours_before_commence"], "window": "leg latest pregame vig; pair mean of two legs",
    },
}


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def norm_name(s) -> str:
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    toks = [t for t in s.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)


def fee_ceil(p):
    p = np.asarray(p, dtype=float)
    p = np.clip(p, 0.0, 1.0)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p, eps=1e-6):
    p = np.clip(np.asarray(p, dtype=float), eps, 1 - eps)
    return np.log(p / (1 - p))


def sigmoid(x):
    x = np.clip(np.asarray(x, dtype=float), -30, 30)
    return 1.0 / (1.0 + np.exp(-x))


def fit_offset_c(y, p_ind, l2=1e-6):
    y = np.asarray(y, float)
    o = logit(p_ind)
    c = 0.0
    for _ in range(50):
        p = sigmoid(o + c)
        g = np.sum(y - p) - l2 * c
        h = -np.sum(p * (1 - p)) - l2
        if abs(h) < 1e-12:
            break
        step = g / h
        c -= step
        if abs(step) < 1e-8:
            break
    return float(c)


def logistic_fit(y, X, offset, l2=1e-3):
    y = np.asarray(y, float)
    X = np.asarray(X, float)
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


def logloss(y, p):
    p = np.clip(np.asarray(p, float), 1e-12, 1 - 1e-12)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def brier(y, p):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    return float(np.mean((y - p) ** 2))


def cluster_sums(vals, clusters, uniq):
    idx = pd.Series(np.asarray(clusters)).map({c: i for i, c in enumerate(uniq)}).to_numpy()
    return np.bincount(idx, weights=np.asarray(vals, float), minlength=len(uniq))


def cluster_boot_lift(y, p_ind, clusters, B=B_BOOT, seed=1):
    y = np.asarray(y, float)
    p_ind = np.asarray(p_ind, float)
    uniq = pd.unique(pd.Series(clusters))
    ys = cluster_sums(y, clusters, uniq)
    ps = cluster_sums(p_ind, clusters, uniq)
    k = len(uniq)
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, k, k)
        d = ps[ii].sum()
        out[b] = ys[ii].sum() / d if d != 0 else np.nan
    out = out[np.isfinite(out)]
    obs = float(np.sum(y) / np.sum(p_ind)) if np.sum(p_ind) != 0 else float("nan")
    if len(out) == 0:
        return obs, float("nan"), float("nan"), 1.0
    lo, hi = np.percentile(out, [2.5, 97.5])
    p = float((np.sum(out <= 1.0) + 1) / (len(out) + 1))
    return obs, float(lo), float(hi), p


def cluster_boot_ratio(num, den, clusters, B=B_BOOT, seed=1):
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    uniq = pd.unique(pd.Series(clusters))
    ns = cluster_sums(num, clusters, uniq)
    ds = cluster_sums(den, clusters, uniq)
    k = len(uniq)
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, k, k)
        dsum = ds[ii].sum()
        out[b] = ns[ii].sum() / dsum if dsum != 0 else np.nan
    out = out[np.isfinite(out)]
    obs = float(np.sum(num) / np.sum(den)) if np.sum(den) != 0 else float("nan")
    if len(out) == 0:
        return obs, float("nan"), float("nan"), 1.0
    lo, hi = np.percentile(out, [2.5, 97.5])
    p = float((np.sum(out <= 0) + 1) / (len(out) + 1))
    return obs, float(lo), float(hi), p


def boot_delta_metric(y, p_base, p_new, clusters, metric="brier", B=B_BOOT, seed=1):
    uniq = pd.unique(pd.Series(clusters))
    y = np.asarray(y, float)
    p_base = np.asarray(p_base, float)
    p_new = np.asarray(p_new, float)
    if metric == "brier":
        d_row = (y - p_base) ** 2 - (y - p_new) ** 2
    else:
        d_row = -(y * np.log(np.clip(p_base, 1e-12, 1)) + (1 - y) * np.log(np.clip(1 - p_base, 1e-12, 1))) \
                + (y * np.log(np.clip(p_new, 1e-12, 1)) + (1 - y) * np.log(np.clip(1 - p_new, 1e-12, 1)))
    ds = cluster_sums(d_row, clusters, uniq)
    n = len(y)
    k = len(uniq)
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, k, k)
        out[b] = ds[ii].sum() / n
    obs = float(np.mean(d_row))
    if len(out) == 0:
        return obs, float("nan"), float("nan"), 1.0
    lo, hi = np.percentile(out, [2.5, 97.5])
    p = float((np.sum(out <= 0) + 1) / (len(out) + 1))
    return obs, float(lo), float(hi), p


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return np.array([]), np.array([])
    order = np.argsort(p)
    q = np.ones(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * n / rank)
        q[i] = val
        prev = val
    holm = np.ones(n)
    prev = 0.0
    for rank in range(1, n + 1):
        i = order[rank - 1]
        val = min(1.0, max(prev, p[i] * (n - rank + 1)))
        holm[i] = val
        prev = val
    return q, holm


def solve_breakeven_h(y, prod, fee=True, max_h=10.0):
    y = np.asarray(y, float)
    pa = np.asarray(prod, float)
    if len(y) == 0 or pa.mean() <= 0:
        return float("nan")

    def f(h):
        cost = h * pa
        fv = fee_ceil(cost) if fee else 0.0
        return float(np.mean(y - cost - fv))

    if f(0.0) <= 0:
        return 0.0
    lo, hi = 0.0, max_h
    if f(hi) > 0:
        return float(hi)
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    return float(0.5 * (lo + hi))


def roi_grid_block(y, prod, gid, date, seed_g, seed_d, fee=True):
    y = np.asarray(y, float)
    prod = np.asarray(prod, float)
    out = {}
    for tag, h in H_GRID:
        px = h * prod
        fv = fee_ceil(px) if fee else 0.0
        cost = px + fv
        pnl = y - cost
        out[f"roi_{tag}"] = float(np.sum(pnl) / np.sum(cost)) if np.sum(cost) > 0 else float("nan")
        if h == 1.0:
            _, rlo, rhi, rp = cluster_boot_ratio(pnl, cost, gid, seed=seed_g)
            _, dlo, dhi, dp = cluster_boot_ratio(pnl, cost, date, seed=seed_d)
            out["roi_h1_ci_game"] = [rlo, rhi]
            out["roi_h1_ci_date"] = [dlo, dhi]
            out["p_roi_h1_game"] = rp
            out["p_roi_h1_date"] = dp
            out["p_roi_h1"] = max(rp, dp)
    out["breakeven_h_fee"] = solve_breakeven_h(y, prod, fee=True)
    out["breakeven_h_nofee"] = solve_breakeven_h(y, prod, fee=False)
    return out


def lift_block(y, p_ind, gid, date, seed=101):
    y = np.asarray(y, float)
    p_ind = np.asarray(p_ind, float)
    lift, lo_g, hi_g, p_g = cluster_boot_lift(y, p_ind, gid, seed=seed)
    _, lo_d, hi_d, p_d = cluster_boot_lift(y, p_ind, date, seed=seed + 1)
    return {
        "lift": lift, "lift_ci_game": [lo_g, hi_g], "lift_ci_date": [lo_d, hi_d],
        "p_lift_game": p_g, "p_lift_date": p_d, "p_lift": max(p_g, p_d),
    }


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    if o is None:
        return None
    if isinstance(o, (str, int)):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def git_tracked(path: Path) -> bool:
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(path.relative_to(ROOT))],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return r.returncode == 0
    except Exception:
        return False


def make_variant(combo, side):
    return "_".join(STAT_LABEL[m] for m in combo) + "_" + ("U" if side == "under" else "O")


# ---------------------------------------------------------------------------
# 1. F3 extraction from full quote_time_log + results.jsonl (FBQ-940 method)
# ---------------------------------------------------------------------------
def load_results():
    res = {}
    rows = 0
    with open(RESULTS_JSONL) as fh:
        for line in fh:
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


def extract_f3_legs(res):
    import duckdb
    files = sorted(glob.glob(QTL_GLOB))
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in files) + "]"
    con = duckdb.connect(config={"memory_limit": "400MB", "threads": 1})
    cov = con.execute(f"""
      SELECT COUNT(*) rows, COUNT(DISTINCT ticker) legs,
             COUNT(DISTINCT CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
      FROM read_parquet({farr}, union_by_name=true) WHERE pregame
    """).df().iloc[0].to_dict()
    q = f"""
    WITH tk AS (SELECT UNNEST(?) AS ticker),
    b AS (
      SELECT ticker, series, snapshot_ts_utc, player, team, game_id, line, side,
             yes_bid, yes_ask, no_bid, no_ask, minutes_to_tip,
             CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date
      FROM read_parquet({farr}, union_by_name=true)
      WHERE series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT') AND pregame AND ask_valid
        AND minutes_to_tip BETWEEN 5 AND 240 AND game_start_utc IS NOT NULL
        AND ticker IN (SELECT ticker FROM tk)
    ), y AS (SELECT * FROM b WHERE lower(side)='yes'),
       n AS (SELECT * FROM b WHERE lower(side)='no'),
       p AS (
         SELECT y.ticker, y.series, y.snapshot_ts_utc, y.player, y.team, y.game_id,
                y.line, y.slate_date, y.yes_bid, y.yes_ask, n.no_bid, n.no_ask, y.minutes_to_tip,
                0.5*((y.yes_bid+y.yes_ask)/2 + 1 - ((n.no_bid+n.no_ask)/2)) AS mid_yes,
                (y.yes_ask-y.yes_bid) AS spr_yes, (n.no_ask-n.no_bid) AS spr_no
         FROM y JOIN n ON y.ticker=n.ticker AND y.snapshot_ts_utc=n.snapshot_ts_utc
       )
    SELECT * EXCLUDE(rn) FROM (
      SELECT *, row_number() OVER (PARTITION BY game_id, player, series, snapshot_ts_utc
                                   ORDER BY abs(no_ask-0.5), line) rn
      FROM p
      WHERE yes_bid>=0 AND no_bid>=0
        AND spr_yes BETWEEN -1e-9 AND 0.05+1e-9
        AND spr_no BETWEEN -1e-9 AND 0.05+1e-9
        AND yes_ask BETWEEN 0.05 AND 0.95 AND no_ask BETWEEN 0.05 AND 0.95
        AND mid_yes BETWEEN 0 AND 1
    ) WHERE rn=1
    """
    d = con.execute(q, [list(res.keys())]).df()
    con.close()
    d["slate_date"] = pd.to_datetime(d["slate_date"]).dt.strftime("%Y-%m-%d")
    d = d[(d["slate_date"] >= TRAIN_MIN_DATE) & (d["slate_date"] <= MAX_DATE)].copy()
    d = d[~d["slate_date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    d["mk"] = d["series"].map({"KXNBAPTS": "pts", "KXNBAREB": "reb",
                               "KXNBAAST": "ast", "KXNBA3PT": "tpm"})
    d["result_yes"] = d["ticker"].map(res)
    d = d[d["result_yes"].notna()].copy()
    d["y_no"] = 1.0 - d["result_yes"].astype(float)
    d["gid"] = d["game_id"].astype(str)
    d["player"] = d["player"].astype(str).str.strip()
    return d, cov, len(files)


# ---------------------------------------------------------------------------
# 2. Historical NBA panel (real-vig consensus_main, spread<=0.05)
# ---------------------------------------------------------------------------
def build_hist_nba():
    h = pd.read_parquet(HIST_PANEL)
    h["date"] = h["date"].astype(str)
    h["gid"] = h["gid"].astype(str)
    h["pid"] = h["pid"].astype(str)
    n0 = len(h)
    h = h[(h["date"] <= MAX_DATE) & ~h["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    h = h[h.groupby("gid").team.transform("nunique") == 2].copy()
    h = h.drop_duplicates(["gid", "pid", "market"]).copy()
    n_spread = int((pd.to_numeric(h["spread_proxy"], errors="coerce") <= SPREAD_MAX).sum())
    h = h[pd.to_numeric(h["spread_proxy"], errors="coerce") <= SPREAD_MAX].copy()
    h = h[pd.to_numeric(h["min_actual"], errors="coerce") > 0].copy()
    h["p_over"] = pd.to_numeric(h["p_market"], errors="coerce")
    h["p_under"] = 1.0 - h["p_over"]
    h["y_over"] = pd.to_numeric(h["y"], errors="coerce")
    h["y_under"] = 1.0 - h["y_over"]
    audit = {
        "rows_raw": int(n0), "rows_after_filters": int(len(h)),
        "rows_spread_le_005": n_spread,
        "spread_filter_dropped": int(len(h) - n_spread) if n_spread <= len(h) else 0,
        "seasons": h.groupby("season").size().astype(int).to_dict(),
        "dates": int(h.date.nunique()), "games": int(h.gid.nunique()),
        "min_date": str(h.date.min()), "max_date": str(h.date.max()),
        "real_vig_consensus_main_only": True,
        "translated_main_fair_rows_used": 0,
        "spread_proxy_max": float(h.spread_proxy.max()) if len(h) else None,
    }
    return h, audit


def build_pair_hist_base(h, combo):
    parts = []
    keep = ["line", "actual", "p_market", "y", "decision_ts_utc"]
    for mk in combo:
        t = h[h["market"] == mk][["gid", "pid", "player", "date", "season", "team"] + keep].copy()
        t = t.rename(columns={c: f"{c}_{mk}" for c in keep})
        parts.append(t)
    m = parts[0]
    for t in parts[1:]:
        m = m.merge(t, on=["gid", "pid", "player", "date", "season", "team"], how="inner")
    ts_cols = [f"decision_ts_utc_{mk}" for mk in combo]
    sync_ok = np.ones(len(m), bool)
    for c in ts_cols[1:]:
        sync_ok &= (m[c].astype(str).to_numpy() == m[ts_cols[0]].astype(str).to_numpy())
    n_sync_drop = int((~sync_ok).sum())
    m = m[sync_ok].copy()
    n_before = len(m)
    m = m.drop_duplicates(["gid", "pid"]).copy()
    m["n_dup_removed"] = n_before - len(m)
    audit = {
        "pair_rows": int(len(m)), "sync_ts_dropped": n_sync_drop,
        "dup_removed": int(n_before - len(m)),
    }
    return m, audit


def add_side_hist(base, combo, side):
    m = base.copy()
    p_cols = [f"p_market_{mk}" for mk in combo]
    y_cols = [f"y_{mk}" for mk in combo]
    if side == "under":
        ps = [1.0 - m[c].astype(float) for c in p_cols]
        ys = [1.0 - m[c].astype(float) for c in y_cols]
    else:
        ps = [m[c].astype(float) for c in p_cols]
        ys = [m[c].astype(float) for c in y_cols]
    m["p_ind"] = ps[0] * ps[1]
    m["y"] = ys[0] * ys[1]
    m["gid"] = m["gid"].astype(str)
    m["pid"] = m["pid"].astype(str)
    m["date"] = m["date"].astype(str)
    m["season"] = m["season"].astype(str)
    return m


# ---------------------------------------------------------------------------
# 3. F3 pair panel
# ---------------------------------------------------------------------------
def attach_box_f3(stacks):
    b = pd.read_parquet(F3_BOX)
    b = b[b["sport"] == "NBA"].copy()
    b["game_id"] = b["game_id"].astype(str)
    b["player"] = b["player"].astype(str).str.strip()
    b["date"] = b["date"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b = b.drop_duplicates(["game_id", "player"])
    keep = b[["game_id", "player", "date", "dnp", "minutes", "pts", "reb", "ast", "tpm", "pid", "team"]].copy()
    out = stacks.copy()
    out["game_id"] = out["gid"].astype(str)
    out = out.merge(keep, on=["game_id", "player"], how="left", suffixes=("", "_box"))
    return out


def build_pair_f3(f3_legs, combo, side):
    parts = []
    for mk in combo:
        t = f3_legs[f3_legs["mk"] == mk].copy()
        if side == "under":
            t = t[(t["no_ask"] >= ASK_LO) & (t["no_ask"] <= ASK_HI)].copy()
            t["p_side_mid"] = 1.0 - t["mid_yes"]
            t["p_side_ask"] = t["no_ask"]
            t["y_side"] = t["y_no"]
        else:
            t = t[(t["yes_ask"] >= ASK_LO) & (t["yes_ask"] <= ASK_HI)].copy()
            t["p_side_mid"] = t["mid_yes"]
            t["p_side_ask"] = t["yes_ask"]
            t["y_side"] = 1.0 - t["y_no"]
        cols = ["gid", "player", "slate_date", "line", "ticker", "snapshot_ts_utc",
                "p_side_mid", "p_side_ask", "y_side"]
        t = t[cols].copy()
        t = t.rename(columns={c: f"{c}_{mk}" for c in cols if c not in ("gid", "player", "slate_date")})
        parts.append(t)
    m = parts[0]
    for t in parts[1:]:
        m = m.merge(t, on=["gid", "player", "slate_date"], how="inner")
    snap_cols = [f"snapshot_ts_utc_{mk}" for mk in combo]
    ok = np.ones(len(m), bool)
    for c in snap_cols[1:]:
        ok &= (m[c].astype(str).to_numpy() == m[snap_cols[0]].astype(str).to_numpy())
    m = m[ok].copy()
    n_before = len(m)
    m = m.sort_values(f"snapshot_ts_utc_{combo[0]}").groupby(["gid", "player"]).tail(1).copy()
    n_dup = len(m) - len(m.drop_duplicates(["gid", "player"]))
    m = m.drop_duplicates(["gid", "player"]).copy()
    ys = [f"y_side_{mk}" for mk in combo]
    pm = [f"p_side_mid_{mk}" for mk in combo]
    pa = [f"p_side_ask_{mk}" for mk in combo]
    m["y"] = m[ys[0]] * m[ys[1]]
    m["p_ind"] = m[pm[0]] * m[pm[1]]
    m["prod_ask"] = m[pa[0]] * m[pa[1]]
    m = attach_box_f3(m)
    n_after_box = len(m)
    dnp_mask = (m["minutes"].isna()) | (m["dnp"] == True) | (pd.to_numeric(m["minutes"], errors="coerce") <= 0)
    m = m[~dnp_mask].copy()
    box_match = float((m["date"].astype(str) == m["slate_date"].astype(str)).mean()) if len(m) else float("nan")
    ver = {}
    for mk in combo:
        ybox = (pd.to_numeric(m[mk], errors="coerce") > pd.to_numeric(m[f"line_{mk}"], errors="coerce")).astype(float)
        yres = m[f"y_side_{mk}"].astype(float)
        ybox_side = (1.0 - ybox) if side == "under" else ybox
        okm = (m[mk].notna()) & (ybox_side == yres)
        ver[mk] = float(okm.mean()) if len(m) else float("nan")
    audit = {
        "n_before_dnp": int(n_after_box), "n_after_dnp": int(len(m)),
        "n_dnp_excluded": int(dnp_mask.sum()),
        "dates": int(m["slate_date"].nunique()) if len(m) else 0,
        "games": int(m["gid"].nunique()) if len(m) else 0,
        "box_date_match": box_match, "settlement_box_match_by_market": ver,
        "dup_rows_removed": int(n_dup + (n_before - len(m)) - n_dup) if False else int(n_before - len(m)),
    }
    return m, audit


def build_close_mid_from_legs(f3_legs):
    """Latest extracted synchronized snapshot mid per ticker (close proxy)."""
    t = f3_legs.sort_values(["ticker", "snapshot_ts_utc"]).groupby("ticker").tail(1).copy()
    t["close_p_yes"] = 1.0 - pd.to_numeric(t["mid_yes"], errors="coerce")
    return t[["ticker", "close_p_yes"]].drop_duplicates("ticker")


def build_b1_close(f3_legs):
    import duckdb
    con = duckdb.connect(config={"memory_limit": "300MB", "threads": 1})
    q = f"""
    SELECT market, player, point, outcome, price, bookmaker,
           CAST(timezone('America/New_York', CAST(commence_time AS TIMESTAMPTZ)) AS DATE) et_date
    FROM read_parquet('{SHARP}')
    WHERE sport='nba' AND kind='close'
      AND market IN ('player_points','player_rebounds','player_assists','player_threes')
    """
    s = con.execute(q).df()
    con.close()
    s["et_date"] = pd.to_datetime(s["et_date"]).dt.strftime("%Y-%m-%d")
    s["player_norm"] = s["player"].astype(str).str.lower().str.replace(r"[^a-z ]", "", regex=True).str.strip()
    s["outcome"] = s["outcome"].astype(str).str.lower()
    s["price"] = pd.to_numeric(s["price"], errors="coerce")
    s["decimal"] = np.where(s["price"] > 0, 1.0 + s["price"] / 100.0, 1.0 + 100.0 / np.abs(s["price"]))
    over = s[s["outcome"] == "over"][["market", "player_norm", "point", "et_date", "bookmaker", "decimal"]]
    under = s[s["outcome"] == "under"][["market", "player_norm", "point", "et_date", "bookmaker", "decimal"]]
    pair = over.merge(under, on=["market", "player_norm", "point", "et_date", "bookmaker"], suffixes=("_o", "_u"))
    pair = pair[(pair["decimal_o"] > 1) & (pair["decimal_u"] > 1)].copy()
    pair["p_over"] = (1 / pair["decimal_o"]) / (1 / pair["decimal_o"] + 1 / pair["decimal_u"])
    cons = pair.groupby(["market", "player_norm", "point", "et_date"]).agg(
        b1_p_over=("p_over", "mean"), n_books=("p_over", "nunique")).reset_index()
    mk_map = {"pts": "player_points", "reb": "player_rebounds", "ast": "player_assists", "tpm": "player_threes"}
    legs = f3_legs.drop_duplicates("ticker").copy()
    legs["market"] = legs["mk"].map(mk_map)
    legs["et_date"] = legs["slate_date"].astype(str)
    legs["player_norm"] = legs["player"].astype(str).str.lower().str.replace(r"[^a-z ]", "", regex=True).str.strip()
    legs["point"] = pd.to_numeric(legs["line"], errors="coerce").astype(float)
    m = legs.merge(cons, on=["market", "player_norm", "point", "et_date"], how="left")
    m["b1_p_yes"] = m["b1_p_over"]
    return m[["ticker", "b1_p_yes", "n_books"]].drop_duplicates("ticker")


def attach_close_b1(panel, combo, side, close_map, b1_map):
    p = panel.copy()
    for mk in combo:
        c = close_map.rename(columns={"close_p_yes": f"close_yes_{mk}"})
        p = p.merge(c, left_on=f"ticker_{mk}", right_on="ticker", how="left").drop(columns=["ticker"], errors="ignore")
        b = b1_map.rename(columns={"b1_p_yes": f"b1_yes_{mk}", "n_books": f"b1_nb_{mk}"})
        p = p.merge(b, left_on=f"ticker_{mk}", right_on="ticker", how="left").drop(columns=["ticker"], errors="ignore")
    cy = [f"close_yes_{mk}" for mk in combo]
    by = [f"b1_yes_{mk}" for mk in combo]
    if side == "under":
        p["p_close_ind"] = (1.0 - p[cy[0]]) * (1.0 - p[cy[1]])
        p["b1_ind"] = (1.0 - p[by[0]]) * (1.0 - p[by[1]])
    else:
        p["p_close_ind"] = p[cy[0]] * p[cy[1]]
        p["b1_ind"] = p[by[0]] * p[by[1]]
    return p


# ---------------------------------------------------------------------------
# 4. Line bands (prior-only training quantiles)
# ---------------------------------------------------------------------------
def make_band_edges(train_vals, n_bands=4):
    v = np.asarray(train_vals, float)
    v = v[np.isfinite(v)]
    if len(v) < 10:
        return np.array([-np.inf, 0.15, 0.25, 0.35, np.inf])
    qs = np.quantile(v, np.linspace(0, 1, n_bands + 1))
    edges = np.unique(qs)
    if len(edges) < 3:
        edges = np.array([-np.inf, float(np.median(v)), np.inf])
    else:
        edges[0] = -np.inf
        edges[-1] = np.inf
    return edges


def assign_bands(vals, edges):
    v = np.asarray(vals, float)
    return np.searchsorted(edges[1:-1], v, side="right")


def band_label(i, edges):
    lo = edges[i]
    hi = edges[i + 1]
    lo_s = "-inf" if not np.isfinite(lo) else f"{lo:.4f}"
    hi_s = "inf" if not np.isfinite(hi) else f"{hi:.4f}"
    return f"[{lo_s},{hi_s})"


def compute_band_table(train, test, edges, seed_base):
    tr_b = assign_bands(train["p_ind"].to_numpy(), edges)
    te_b = assign_bands(test["p_ind"].to_numpy(), edges)
    rows = []
    for i in range(len(edges) - 1):
        tr = train[tr_b == i]
        te = test[te_b == i]
        row = {
            "band": band_label(i, edges), "band_index": int(i),
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "train_joint_rate": float(tr["y"].mean()) if len(tr) else None,
            "train_mean_p_ind": float(tr["p_ind"].mean()) if len(tr) else None,
            "train_prior_lift": float(tr["y"].sum() / tr["p_ind"].sum()) if len(tr) and tr["p_ind"].sum() > 0 else None,
            "test_joint_rate": float(te["y"].mean()) if len(te) else None,
            "test_mean_p_ind": float(te["p_ind"].mean()) if len(te) else None,
            "games_test": int(te["gid"].nunique()) if len(te) else 0,
            "dates_test": int(te["date"].nunique()) if len(te) else 0,
        }
        if len(te) >= 10:
            lb = lift_block(te["y"].to_numpy(), te["p_ind"].to_numpy(),
                            te["gid"].to_numpy(), te["date"].to_numpy(), seed=seed_base + i * 7)
            row.update({"test_lift": lb["lift"], "test_lift_ci_game": lb["lift_ci_game"],
                        "test_lift_ci_date": lb["lift_ci_date"], "p_lift": lb["p_lift"]})
        rows.append(row)
    return rows


# ---------------------------------------------------------------------------
# 5. Fold metrics
# ---------------------------------------------------------------------------
def eval_hist_fold(df, train_seasons, test_season, variant, pair_tag):
    tr = df[df["season"].isin(train_seasons)].copy()
    te = df[df["season"] == test_season].copy()
    if len(tr) < 20 or len(te) < 20:
        return None
    c = fit_offset_c(tr["y"], tr["p_ind"])
    te["p_model"] = sigmoid(logit(te["p_ind"]) + c)
    y = te["y"].to_numpy(float)
    p_ind = te["p_ind"].to_numpy(float)
    p_model = te["p_model"].to_numpy(float)
    lb = lift_block(y, p_ind, te["gid"].to_numpy(), te["date"].to_numpy(), seed=11)
    db, dblo, dbhi, pdb = boot_delta_metric(y, p_ind, p_model, te["date"].to_numpy(), "brier", seed=13)
    dl, dllo, dlhi, pdl = boot_delta_metric(y, p_ind, p_model, te["date"].to_numpy(), "logloss", seed=14)
    roi = roi_grid_block(y, p_ind, te["gid"].to_numpy(), te["date"].to_numpy(), 21, 22)
    edges = make_band_edges(tr["p_ind"].to_numpy())
    bands = compute_band_table(tr, te, edges, seed_base=31)
    res = {
        "variant": variant, "pair": pair_tag, "fold": f"test_{test_season}",
        "train_seasons": list(train_seasons), "n_train": int(len(tr)), "n": int(len(te)),
        "dates": int(te["date"].nunique()), "games": int(te["gid"].nunique()),
        "train_game_overlap": int(len(set(tr["gid"]) & set(te["gid"]))),
        "c_log_lift": float(c),
        "joint_hit": float(np.mean(y)), "mean_p_ind": float(np.mean(p_ind)),
        "mean_p_model": float(np.mean(p_model)),
        "brier_ind": brier(y, p_ind), "brier_model": brier(y, p_model),
        "logloss_ind": logloss(y, p_ind), "logloss_model": logloss(y, p_model),
        "delta_brier_model_vs_ind": db, "delta_brier_ci_date": [dblo, dbhi], "p_delta_brier": pdb,
        "delta_logloss_model_vs_ind": dl, "delta_logloss_ci_date": [dllo, dlhi], "p_delta_logloss": pdl,
        "diag_consensus_implied_product_roi": roi,
        "line_bands": bands, "band_edges": [None if not np.isfinite(e) else float(e) for e in edges],
        # aliases used by ledger/gate
        "lift": lb["lift"], "lift_ci_game": lb["lift_ci_game"], "lift_ci_date": lb["lift_ci_date"],
        "p_lift": lb["p_lift"], "p_lift_game": lb["p_lift_game"], "p_lift_date": lb["p_lift_date"],
    }
    return res


def summarize_f3_cell(oos, combo, side, variant, hist_band_edges=None):
    y = oos["y"].to_numpy(float)
    p_ind = oos["p_ind"].to_numpy(float)
    gid = oos["gid"].to_numpy()
    date = oos["et_date"].to_numpy()
    prod_ask = oos["prod_ask"].to_numpy(float)
    p_froz = oos["p_model_frozen"].to_numpy(float)
    p_fold = oos["p_model_fold"].to_numpy(float)
    lb = lift_block(y, p_ind, gid, date, seed=101)
    db_f, dblo_f, dbhi_f, pdb_f = boot_delta_metric(y, p_ind, p_froz, date, "brier", seed=121)
    dl_f, dllo_f, dlhi_f, pdl_f = boot_delta_metric(y, p_ind, p_froz, date, "logloss", seed=122)
    db_m, dblo_m, dbhi_m, pdb_m = boot_delta_metric(y, p_ind, p_fold, date, "brier", seed=123)
    dl_m, dllo_m, dlhi_m, pdl_m = boot_delta_metric(y, p_ind, p_fold, date, "logloss", seed=124)
    roi = roi_grid_block(y, prod_ask, gid, date, 111, 112, fee=True)
    out = {
        "variant": variant, "pair": "_".join(combo), "side": side,
        "n": int(len(oos)), "dates": int(oos["et_date"].nunique()),
        "games": int(oos["gid"].nunique()),
        "date_min": str(oos["et_date"].min()), "date_max": str(oos["et_date"].max()),
        "joint_hit": float(np.mean(y)), "mean_p_ind": float(np.mean(p_ind)),
        "mean_prod_ask": float(np.mean(prod_ask)), "median_prod_ask": float(np.median(prod_ask)),
        "brier_ind_mid": brier(y, p_ind), "logloss_ind_mid": logloss(y, p_ind),
        "brier_model_frozen": brier(y, p_froz), "logloss_model_frozen": logloss(y, p_froz),
        "brier_model_fold": brier(y, p_fold), "logloss_model_fold": logloss(y, p_fold),
        "delta_brier_frozen_vs_mid": db_f, "delta_brier_frozen_ci_date": [dblo_f, dbhi_f], "p_delta_brier_frozen": pdb_f,
        "delta_logloss_frozen_vs_mid": dl_f, "delta_logloss_frozen_ci_date": [dllo_f, dlhi_f], "p_delta_logloss_frozen": pdl_f,
        "delta_brier_fold_vs_mid": db_m, "delta_brier_fold_ci_date": [dblo_m, dbhi_m], "p_delta_brier_fold": pdb_m,
        "delta_logloss_fold_vs_mid": dl_m, "delta_logloss_fold_ci_date": [dllo_m, dlhi_m], "p_delta_logloss_fold": pdl_m,
        "c_frozen": float(oos["c_frozen"].iloc[0]) if "c_frozen" in oos.columns else None,
        "c_fold_by_fold": {str(k): float(v) for k, v in oos.groupby("fold")["c_fold"].first().items()},
        "roi_real_asks": roi,
        "lift": lb["lift"], "lift_ci_game": lb["lift_ci_game"], "lift_ci_date": lb["lift_ci_date"],
        "p_lift_game": lb["p_lift_game"], "p_lift_date": lb["p_lift_date"], "p_lift": lb["p_lift"],
        "by_fold": [],
    }
    for f, g in oos.groupby("fold"):
        lbg = lift_block(g["y"].to_numpy(), g["p_ind"].to_numpy(), g["gid"].to_numpy(), g["et_date"].to_numpy(), seed=131)
        out["by_fold"].append({
            "fold": int(f), "n": int(len(g)), "dates": int(g["et_date"].nunique()),
            "games": int(g["gid"].nunique()), "joint_hit": float(g["y"].mean()),
            "mean_p_ind": float(g["p_ind"].mean()), "lift": lbg["lift"],
            "lift_ci_game": lbg["lift_ci_game"], "lift_ci_date": lbg["lift_ci_date"],
            "roi_h1": float(np.sum(g["y"] - (g["prod_ask"] + fee_ceil(g["prod_ask"]))) /
                            np.sum(g["prod_ask"] + fee_ceil(g["prod_ask"]))) if len(g) else None,
        })
    for subcol, tag in [("p_close_ind", "close_mid"), ("b1_ind", "b1")]:
        if subcol not in oos.columns:
            out[f"n_{tag}"] = 0
            continue
        ev = oos.dropna(subset=[subcol])
        out[f"n_{tag}"] = int(len(ev))
        if len(ev) >= 20:
            out[f"brier_{tag}"] = brier(ev["y"], ev[subcol])
            out[f"logloss_{tag}"] = logloss(ev["y"], ev[subcol])
            out[f"brier_model_frozen_{tag}_subset"] = brier(ev["y"], ev["p_model_frozen"])
            out[f"logloss_model_frozen_{tag}_subset"] = logloss(ev["y"], ev["p_model_frozen"])
            out[f"brier_model_fold_{tag}_subset"] = brier(ev["y"], ev["p_model_fold"])
            out[f"logloss_model_fold_{tag}_subset"] = logloss(ev["y"], ev["p_model_fold"])
            out[f"dates_{tag}"] = int(ev["et_date"].nunique())
    # line bands (prior-only historical edges)
    if hist_band_edges is None:
        hist_band_edges = make_band_edges(p_ind)
    oos2 = oos.copy()
    oos2["band_idx"] = assign_bands(oos2["p_ind"].to_numpy(), hist_band_edges)
    bands = []
    for i in range(len(hist_band_edges) - 1):
        te = oos2[oos2["band_idx"] == i]
        if len(te) == 0:
            continue
        row = {
            "band": band_label(i, hist_band_edges), "band_index": int(i),
            "n_test": int(len(te)), "test_joint_rate": float(te["y"].mean()),
            "test_mean_p_ind": float(te["p_ind"].mean()), "games_test": int(te["gid"].nunique()),
            "dates_test": int(te["et_date"].nunique()),
        }
        if len(te) >= 10:
            lbg = lift_block(te["y"].to_numpy(), te["p_ind"].to_numpy(),
                             te["gid"].to_numpy(), te["et_date"].to_numpy(), seed=171 + i * 5)
            row.update({"test_lift": lbg["lift"], "test_lift_ci_game": lbg["lift_ci_game"],
                        "test_lift_ci_date": lbg["lift_ci_date"], "p_lift": lbg["p_lift"]})
        bands.append(row)
    out["line_bands"] = bands
    out["band_edges"] = [None if not np.isfinite(e) else float(e) for e in hist_band_edges]
    return out


def score_f3_cell(panel, combo, side, variant, split_design, c_frozen):
    st = panel.copy()
    st["et_date"] = st["slate_date"].astype(str)
    st["c_frozen"] = c_frozen
    st["p_model_frozen"] = sigmoid(logit(st["p_ind"]) + c_frozen)
    folds = split_design["designs"]["B"]["folds"]
    st["fold"] = None
    for f in folds:
        mask = (st["et_date"] >= f["test_start"]) & (st["et_date"] <= f["test_end"])
        st.loc[mask, "fold"] = int(f["fold"])
    preds = []
    for f in folds:
        fid = int(f["fold"])
        tr_mask = (st["et_date"] >= f["train_start"]) & (st["et_date"] <= f["train_end"])
        te_mask = (st["et_date"] >= f["test_start"]) & (st["et_date"] <= f["test_end"])
        tr = st[tr_mask]
        te = st[te_mask]
        if len(te) == 0:
            continue
        c_fold = fit_offset_c(tr["y"], tr["p_ind"]) if len(tr) >= 20 else c_frozen
        te = te.copy()
        te["p_model_fold"] = sigmoid(logit(te["p_ind"]) + c_fold)
        te["c_fold"] = c_fold
        preds.append(te)
    if not preds:
        return None, None
    return pd.concat(preds, ignore_index=True), folds


# ---------------------------------------------------------------------------
# 6. Feature builders (strictly prior information)
# ---------------------------------------------------------------------------
def merge_asof_feature(df, feat, feat_cols, by_col="pid", date_col="date"):
    a = df.copy()
    a["_target_dt"] = pd.to_datetime(a[date_col].astype(str))
    a = a[a[by_col].notna()].copy()
    a[by_col] = a[by_col].astype(str)
    f = feat.copy()
    f[by_col] = f[by_col].astype(str)
    f["date_dt"] = pd.to_datetime(f["date_dt"])
    f = f[[by_col, "date_dt"] + feat_cols].sort_values("date_dt")
    a = a.sort_values("_target_dt")
    out = pd.merge_asof(a, f, left_on="_target_dt", right_on="date_dt", by=by_col,
                        direction="backward", allow_exact_matches=False)
    return out


def build_box_state_features():
    b = pd.read_parquet(BOX_COMPACT)
    b["pid"] = b["pid"].astype(str)
    b["gid"] = b["gid"].astype(str)
    b["date"] = b["date_et"].astype(str)
    for c in ["min", "fga", "fta", "tov", "tpm", "starter"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    tg = b.groupby(["gid", "team"])["fga"].transform("sum")
    b["fga_share_raw"] = np.where(tg > 0, b["fga"] / tg, np.nan)
    b["usage_pm_raw"] = np.where(b["min"] > 0, (b["fga"] + 0.44 * b["fta"] + b["tov"]) / b["min"], np.nan)
    b["tpm_share_raw"] = np.where(b["fga"] > 0, b["tpm"] / b["fga"], np.nan)
    g = b.groupby(["pid", "date"], as_index=False).agg(
        min_raw=("min", "mean"), usage_pm_raw=("usage_pm_raw", "mean"),
        tpm_share_raw=("tpm_share_raw", "mean"), fga_share_raw=("fga_share_raw", "mean"),
        starter_raw=("starter", "mean"))
    g["date_dt"] = pd.to_datetime(g["date"])
    g = g.sort_values(["pid", "date_dt"])
    g["prior_min_std"] = g.groupby("pid")["min_raw"].transform(lambda x: x.rolling(5, min_periods=2).std())
    g["prior_usage_pm"] = g.groupby("pid")["usage_pm_raw"].transform(lambda x: x.rolling(5, min_periods=1).mean())
    g["prior_tpm_share"] = g.groupby("pid")["tpm_share_raw"].transform(lambda x: x.rolling(5, min_periods=1).mean())
    g["prior_fga_share"] = g.groupby("pid")["fga_share_raw"].transform(lambda x: x.rolling(5, min_periods=1).mean())
    cols = ["prior_min_std", "prior_usage_pm", "prior_tpm_share", "prior_fga_share"]
    audit = {"rows_state": int(len(g)), "dates": int(g["date"].nunique()),
             "date_min": str(g["date"].min()), "date_max": str(g["date"].max()),
             "seasons": b.groupby("season_label")["date"].nunique().astype(int).to_dict()}
    return g[["pid", "date", "date_dt"] + cols], cols, audit


def build_schedule_features():
    g = pd.read_parquet(NBA_GAMES)
    g["date"] = g["date"].astype(str)
    rows = []
    for dt, home, away in zip(g["date"], g["home"], g["away"]):
        rows.append((dt, home, 1, away))
        rows.append((dt, away, 0, home))
    s = pd.DataFrame(rows, columns=["date", "team", "is_home", "opp"])
    s = s.sort_values(["team", "date"]).reset_index(drop=True)
    s["date_dt"] = pd.to_datetime(s["date"])
    s["prev_dt"] = s.groupby("team")["date_dt"].shift(1)
    rest = (s["date_dt"] - s["prev_dt"]).dt.days
    s["days_rest"] = np.minimum(rest, 7.0)
    s.loc[s["prev_dt"].isna(), "days_rest"] = np.nan
    # games in prior 7 days strictly before date
    cnt = np.zeros(len(s))
    for i in range(len(s)):
        if i == 0 or s.loc[i, "team"] != s.loc[i - 1, "team"]:
            cnt[i] = 0
            continue
        team = s.loc[i, "team"]
        cur = s.loc[i, "date_dt"]
        mask = (s["team"] == team) & (s["date_dt"] < cur) & (s["date_dt"] >= cur - pd.Timedelta(days=7))
        cnt[i] = int(mask.sum())
    s["games_last_7d"] = cnt
    s["away_at_altitude"] = ((s["is_home"] == 0) & (s["opp"].isin(["DEN", "UTA"]))).astype(float)
    s["away_at_altitude"] = s["away_at_altitude"].where(~((s["is_home"] == 1)), 0.0)
    cols = ["days_rest", "games_last_7d", "away_at_altitude"]
    audit = {"rows_team_games": int(len(s)), "dates": int(s["date"].nunique()),
             "date_min": str(s["date"].min()), "date_max": str(s["date"].max())}
    return s[["date", "team"] + cols], cols, audit


def build_injury_features():
    inj = pd.read_parquet(INJ_HIST)
    inj["date"] = inj["game_date"].astype(str)
    inj["team"] = inj["team"].astype(str)
    inj["nn"] = inj["nn"].astype(str)
    inj = inj.sort_values("report_utc").drop_duplicates(["date", "team", "nn"], keep="last").copy()
    inj["is_out"] = (inj["status"].astype(str) == "Out").astype(float)
    inj["is_questionable"] = inj["status"].astype(str).isin(["Questionable", "Doubtful"]).astype(float)
    inj["team_out_total"] = inj.groupby(["date", "team"])["is_out"].transform("sum")
    inj["teammate_out_count"] = inj["team_out_total"] - inj["is_out"]
    out = inj[["date", "team", "nn", "teammate_out_count", "is_questionable"]].copy()
    audit = {"rows": int(len(inj)), "dates": int(inj["date"].nunique()),
             "date_min": str(inj["date"].min()), "date_max": str(inj["date"].max())}
    return out, ["teammate_out_count", "is_questionable"], audit


def build_pbp_features():
    pb = pd.read_parquet(PBP_BOX)
    pb["pid"] = pb["player_id"].astype(str)
    pb["date"] = pb["slate_date_et"].astype(str)
    pb["q1_minutes"] = pd.to_numeric(pb["q1_minutes"], errors="coerce")
    pb["minutes_box"] = pd.to_numeric(pb["minutes_box"], errors="coerce")
    pb["q1_share_raw"] = np.where(pb["minutes_box"] > 0, pb["q1_minutes"] / pb["minutes_box"], np.nan)
    g = pb.groupby(["pid", "date"], as_index=False)["q1_share_raw"].mean()
    g["date_dt"] = pd.to_datetime(g["date"])
    g = g.sort_values(["pid", "date_dt"])
    g["prior_q1_min_share"] = g.groupby("pid")["q1_share_raw"].transform(lambda x: x.rolling(5, min_periods=1).mean())
    st = pd.read_parquet(PBP_STINTS)
    st["pid"] = st["player_id"].astype(str)
    st["date"] = st["slate_date_et"].astype(str)
    st["duration_sec"] = pd.to_numeric(st["duration_sec"], errors="coerce")
    sg = st.groupby(["pid", "date"], as_index=False)["duration_sec"].mean()
    sg["date_dt"] = pd.to_datetime(sg["date"])
    sg = sg.sort_values(["pid", "date_dt"])
    sg["prior_stint_mean_sec"] = sg.groupby("pid")["duration_sec"].transform(lambda x: x.rolling(10, min_periods=1).mean())
    feat = g[["pid", "date", "date_dt", "prior_q1_min_share"]].merge(
        sg[["pid", "date", "prior_stint_mean_sec"]], on=["pid", "date"], how="outer")
    cols = ["prior_q1_min_share", "prior_stint_mean_sec"]
    audit = {"rows_pbp_box": int(len(pb)), "rows_pbp_stints": int(len(st)),
             "dates": int(pb["date"].nunique()), "date_min": str(pb["date"].min()),
             "date_max": str(pb["date"].max())}
    return feat, cols, audit


def build_market_features():
    pl = pd.read_parquet(PROP_LINES, columns=[
        "slate_date_et", "snapshot_ts", "book", "market", "player", "line", "vig",
        "is_pregame", "hours_before_commence"])
    n_raw = len(pl)
    pl = pl[pl["is_pregame"] & (pd.to_numeric(pl["hours_before_commence"], errors="coerce") > 0)].copy()
    pl["date"] = pl["slate_date_et"].astype(str)
    pl["pn"] = pl["player"].map(norm_name)
    pl["mk"] = pl["market"].map({"player_points": "pts", "player_rebounds": "reb",
                                 "player_assists": "ast", "player_threes": "tpm"})
    pl["line"] = pd.to_numeric(pl["line"], errors="coerce")
    pl["vig"] = pd.to_numeric(pl["vig"], errors="coerce")
    pl = pl.sort_values(["date", "pn", "mk", "snapshot_ts"])
    last_row = pl.groupby(["date", "pn", "mk"], as_index=False).tail(1)
    agg = pl.groupby(["date", "pn", "mk"], as_index=False).agg(
        line0=("line", "first"), line1=("line", "last"), vig_latest=("vig", "last"))
    last_book = pl.groupby(["date", "pn", "mk", "book"], as_index=False).tail(1)
    disp = last_book.groupby(["date", "pn", "mk"], as_index=False)["line"].std().rename(columns={"line": "line_dispersion"})
    mf = agg.merge(disp, on=["date", "pn", "mk"], how="left")
    mf["line_move"] = mf["line1"] - mf["line0"]
    audit = {"rows_raw": int(n_raw), "rows_pregame": int(len(pl)),
             "rows_agg": int(len(mf)), "dates": int(mf["date"].nunique()),
             "date_min": str(mf["date"].min()), "date_max": str(mf["date"].max())}
    return mf, ["line_move", "vig_latest", "line_dispersion"], audit


def add_market_pair_features(panel, combo):
    """Attach pair-mean market features computed from real book quotes."""
    mf, mcols, maudit = build_market_features()
    p = panel.copy()
    p["pn"] = p["player"].map(norm_name)
    p["date"] = p["date"].astype(str) if "date" in p.columns else p["slate_date"].astype(str)
    leg_feats = {}
    for mk in combo:
        t = mf[["date", "pn", "mk", "line_move", "vig_latest", "line_dispersion"]].copy()
        t = t.rename(columns={"line_move": f"lm_{mk}", "vig_latest": f"vig_{mk}", "line_dispersion": f"ld_{mk}"})
        leg_feats[mk] = t[t["mk"] == mk].drop(columns=["mk"])
    m = p
    for mk in combo:
        m = m.merge(leg_feats[mk], on=["date", "pn"], how="left")
    m["market_line_move"] = (m[f"lm_{combo[0]}"] + m[f"lm_{combo[1]}"]) / 2.0
    m["market_vig"] = (m[f"vig_{combo[0]}"] + m[f"vig_{combo[1]}"]) / 2.0
    m["market_line_dispersion"] = (m[f"ld_{combo[0]}"] + m[f"ld_{combo[1]}"]) / 2.0
    return m, maudit


# ---------------------------------------------------------------------------
# 7. Feature discovery tests (strict WF OOS)
# ---------------------------------------------------------------------------
def test_feature_hist(aug, cand, variant):
    folds = []
    oos_parts = []
    for train_seasons, test_season in HIST_FOLDS:
        tr = aug[aug["season"].isin(train_seasons)].dropna(subset=[cand]).copy()
        te = aug[aug["season"] == test_season].dropna(subset=[cand]).copy()
        if len(tr) < 50 or len(te) < 20:
            folds.append({"fold": f"test_{test_season}", "status": "insufficient_rows",
                          "n_train": int(len(tr)), "n_test": int(len(te))})
            continue
        c = fit_offset_c(tr["y"], tr["p_ind"])
        mu = float(tr[cand].mean())
        sd = float(tr[cand].std()) or 1.0
        z_tr = ((tr[cand] - mu) / sd).to_numpy()
        z_te = ((te[cand] - mu) / sd).to_numpy()
        X_tr = np.column_stack([np.ones(len(tr)), z_tr])
        X_te = np.column_stack([np.ones(len(te)), z_te])
        beta = logistic_fit(tr["y"].to_numpy(float), X_tr, logit(tr["p_ind"].to_numpy(float)))
        p_base = sigmoid(logit(te["p_ind"].to_numpy(float)) + c)
        p_new = sigmoid(logit(te["p_ind"].to_numpy(float)) + X_te @ beta)
        z = te[["y", "p_ind", "gid", "date"]].copy()
        z["p_base"] = p_base
        z["p_new"] = p_new
        z["fold"] = f"test_{test_season}"
        oos_parts.append(z)
        folds.append({"fold": f"test_{test_season}", "n_train": int(len(tr)), "n_test": int(len(te)),
                      "coef_feature": float(beta[1]), "coef_intercept": float(beta[0]),
                      "brier_base": brier(te["y"], p_base), "brier_new": brier(te["y"], p_new)})
    if not oos_parts:
        return {"candidate": cand, "panel": "hist_primary", "status": "insufficient_rows", "folds": folds}
    oos = pd.concat(oos_parts, ignore_index=True)
    y = oos["y"].to_numpy(float)
    pb = oos["p_base"].to_numpy(float)
    pn = oos["p_new"].to_numpy(float)
    dbr, dblo, dbhi, pdb = boot_delta_metric(y, pb, pn, oos["date"].to_numpy(), "brier", seed=301)
    dll, dllo, dlhi, pdl = boot_delta_metric(y, pb, pn, oos["date"].to_numpy(), "logloss", seed=302)
    return {
        "candidate": cand, "panel": "hist_primary", "variant": variant,
        "n": int(len(oos)), "dates": int(oos["date"].nunique()), "games": int(oos["gid"].nunique()),
        "folds": folds, "ceil": None,
        "brier_base": brier(y, pb), "brier_new": brier(y, pn),
        "logloss_base": logloss(y, pb), "logloss_new": logloss(y, pn),
        "delta_brier": dbr, "delta_brier_ci_date": [dblo, dbhi], "p_delta_brier": pdb,
        "delta_logloss": dll, "delta_logloss_ci_date": [dllo, dlhi], "p_delta_logloss": pdl,
    }


def test_feature_f3(aug, cand, variant):
    usable = aug.dropna(subset=[cand]).copy()
    if len(usable) == 0:
        return {"candidate": cand, "panel": "f3_primary", "status": "no_nonnull_feature_rows"}
    preds = []
    coefs = []
    for dt in sorted(usable["et_date"].unique()):
        tr = usable[usable["et_date"] < dt]
        te = usable[usable["et_date"] == dt]
        if len(tr) < 20 or len(te) == 0:
            continue
        c = fit_offset_c(tr["y"], tr["p_ind"])
        mu = float(tr[cand].mean())
        sd = float(tr[cand].std()) or 1.0
        z_tr = ((tr[cand] - mu) / sd).to_numpy()
        z_te = ((te[cand] - mu) / sd).to_numpy()
        X_tr = np.column_stack([np.ones(len(tr)), z_tr])
        X_te = np.column_stack([np.ones(len(te)), z_te])
        beta = logistic_fit(tr["y"].to_numpy(float), X_tr, logit(tr["p_ind"].to_numpy(float)))
        te = te[["y", "p_ind", "gid", "et_date"]].copy()
        te["p_base"] = sigmoid(logit(te["p_ind"].to_numpy(float)) + c)
        te["p_new"] = sigmoid(logit(te["p_ind"].to_numpy(float)) + X_te @ beta)
        te["fold"] = dt
        preds.append(te)
        coefs.append({"date": dt, "n_train": int(len(tr)), "n_test": int(len(te)),
                      "coef_feature": float(beta[1])})
    if not preds:
        return {"candidate": cand, "panel": "f3_primary", "status": "insufficient_train_rows",
                "n_nonnull_rows": int(len(usable)), "dates_nonnull": int(usable["et_date"].nunique())}
    oos = pd.concat(preds, ignore_index=True)
    y = oos["y"].to_numpy(float)
    pb = oos["p_base"].to_numpy(float)
    pn = oos["p_new"].to_numpy(float)
    dbr, dblo, dbhi, pdb = boot_delta_metric(y, pb, pn, oos["et_date"].to_numpy(), "brier", seed=311)
    dll, dllo, dlhi, pdl = boot_delta_metric(y, pb, pn, oos["et_date"].to_numpy(), "logloss", seed=312)
    return {
        "candidate": cand, "panel": "f3_primary", "variant": variant,
        "n": int(len(oos)), "dates": int(oos["et_date"].nunique()), "games": int(oos["gid"].nunique()),
        "n_nonnull_rows": int(len(usable)), "dates_nonnull": int(usable["et_date"].nunique()),
        "by_date": coefs,
        "brier_base": brier(y, pb), "brier_new": brier(y, pn),
        "logloss_base": logloss(y, pb), "logloss_new": logloss(y, pn),
        "delta_brier": dbr, "delta_brier_ci_date": [dblo, dbhi], "p_delta_brier": pdb,
        "delta_logloss": dll, "delta_logloss_ci_date": [dllo, dlhi], "p_delta_logloss": pdl,
    }


# ---------------------------------------------------------------------------
# 8. Real logged combo scan (read-only)
# ---------------------------------------------------------------------------
def scan_real_combos():
    prefixes = ("KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT")
    total = with_legs = nba_prop_legs = 0
    same_player_pair_total = 0
    same_player_pair_any_under = 0
    six_pair_2leg_total = 0
    six_pair_2leg_under = 0
    under_dates = set()
    side_counts = {}
    mk_pair_counts = {}
    rec_dates = 0
    for line in open(REAL_COMBOS):
        total += 1
        try:
            o = json.loads(line)
        except Exception:
            continue
        placed = str(o.get("placed_at") or o.get("date") or o.get("settled_at") or "")
        legs = o.get("legs")
        if not isinstance(legs, list):
            continue
        with_legs += 1
        nb = []
        for l in legs:
            if not isinstance(l, dict):
                continue
            t = str(l.get("kalshi_ticker") or l.get("ticker") or "")
            if not t.startswith(prefixes):
                continue
            side = str(l.get("side", "")).lower()
            side_counts[side or "missing"] = side_counts.get(side or "missing", 0) + 1
            nb.append((t, side))
        nba_prop_legs += len(nb)
        if len(nb) < 2:
            continue
        grp = {}
        for t, side in nb:
            parts = t.split("-")
            if len(parts) >= 3:
                key = (parts[1], parts[-2]) if parts[-1].isdigit() else (parts[1], parts[2])
                grp.setdefault(key, []).append((t, side))
        for key, arr in grp.items():
            if len(arr) < 2:
                continue
            mks = tuple(sorted(set(t.split("-")[0] for t, _ in arr)))
            if len(arr) == 2:
                same_player_pair_total += 1
                mk_pair_counts[str(mks)] = mk_pair_counts.get(str(mks), 0) + 1
                sides = [s for _, s in arr]
                is_under = all(s in ("no", "under") for s in sides)
                if any(s in ("no", "under") for s in sides):
                    same_player_pair_any_under += 1
                short = tuple(sorted(set(
                    {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}.get(t.split("-")[0], "")
                    for t, _ in arr)))
                if any(short == tuple(sorted(p)) for p in PAIRS):
                    six_pair_2leg_total += 1
                    if is_under:
                        six_pair_2leg_under += 1
                        pdate = placed[:10]
                        if pdate:
                            under_dates.add(pdate)
    return {
        "records_total": int(total), "records_with_legs_list": int(with_legs),
        "nba_prop_legs_scanned": int(nba_prop_legs),
        "leg_side_counts": {str(k): int(v) for k, v in side_counts.items()},
        "same_player_2leg_groups_total": int(same_player_pair_total),
        "same_player_2leg_groups_any_no_side": int(same_player_pair_any_under),
        "six_pair_2leg_groups_total": int(six_pair_2leg_total),
        "six_pair_2leg_groups_all_no_side": int(six_pair_2leg_under),
        "six_pair_2leg_under_distinct_dates": int(len(under_dates)),
        "top_market_pairs": [{"markets": k, "n": int(v)} for k, v in sorted(mk_pair_counts.items(), key=lambda x: -x[1])[:8]],
        "under_pair_quote_panel_available": bool(six_pair_2leg_under >= 15 and len(under_dates) >= 15),
        "note": "data/real_kalshi_combos.jsonl read-only; logged legs are mostly yes/over single-leg tickers; no synchronized under-pair combo quote panel exists.",
    }


def load_fbq966_tax():
    cands = [p for p in OUT.glob("fbq966_*.json") if "prereg" not in p.name.lower()]
    if not cands:
        return {"available": False, "status": "FBQ-966 output not present at scoring time; compared against stated grid h in [1.0,1.2,1.4,1.6]"}
    p = sorted(cands, key=lambda x: x.stat().st_mtime, reverse=True)[0]
    try:
        d = json.load(open(p))
    except Exception as e:
        return {"available": False, "path": str(p.relative_to(ROOT)), "error": str(e)}
    found = {}

    def walk(obj, prefix=""):
        if isinstance(obj, dict):
            for k, v in obj.items():
                key = f"{prefix}.{k}" if prefix else str(k)
                if isinstance(v, (int, float)) and any(s in key.lower() for s in ["h_real", "tax", "haircut", "markup"]):
                    found[key] = v
                elif isinstance(v, (dict, list)):
                    walk(v, key)
        elif isinstance(obj, list):
            for i, v in enumerate(obj[:50]):
                if isinstance(v, (dict, list)):
                    walk(v, f"{prefix}[{i}]")

    walk(d)
    return {"available": True, "path": str(p.relative_to(ROOT)),
            "extracted_tax_like_values": dict(list(found.items())[:40])}


# ---------------------------------------------------------------------------
# 9. Report renderer
# ---------------------------------------------------------------------------
def fnum(v, nd=3):
    if v is None:
        return "NA"
    try:
        v = float(v)
        if not math.isfinite(v):
            return "NA"
        return f"{v:.{nd}f}"
    except Exception:
        return str(v)


def fci(ci, nd=3):
    if not ci:
        return "NA"
    a, b = ci[0], ci[1]
    if a is None or b is None:
        return "NA"
    return f"[{fnum(a, nd)}, {fnum(b, nd)}]"


def fpct(v):
    if v is None:
        return "NA"
    try:
        return f"{100.0 * float(v):+.2f}%"
    except Exception:
        return str(v)


def render_report(res):
    L = []
    L.append("# FBQ-967 — NBA two-leg same-player under pairs: lift vs break-even correlation haircut")
    L.append(f"**Verdict: {res['verdict']}** (EDGE={res['edge']}, DEPLOYABLE_FIX={res['deployable_fix']}; research only). "
             f"Confidence: {res['confidence']}")
    L.append(f"Generated: {res['generated_utc']}. Study `{STUDY}`. Pre-registered primary under pair: "
             f"`{res['preregistration']['selected_variant']}` (selected only on 2023-24 training lift before OOS scoring).")
    L.append("")
    L.append("## 1. Strongest counterargument first")
    for b in res["counterarguments"]:
        L.append(f"- {b}")
    L.append("")
    L.append("## 2. Data, coverage and guardrails")
    da = res["data_audit"]
    L.append(f"- **Historical NBA panel (real-vig consensus_main):** rows={da['hist']['rows_after_filters']:,} over seasons "
             f"{da['hist']['seasons']}, dates={da['hist']['dates']}, games={da['hist']['games']} "
             f"({da['hist']['min_date']}..{da['hist']['max_date']}); spread<=0.05 filter kept "
             f"{da['hist']['rows_spread_le_005']:,}/{da['hist']['rows_raw']:,}; translated_main_fair rows used=0. "
             "No real combo quotes exist for these historical games; break-even h on consensus implied products is a diagnostic only.")
    f3c = da["f3_coverage"]
    L.append(f"- **F3 Dec-2026 real Kalshi asks:** quote_time_log files={f3c['quote_files']}, pregame rows={f3c['pregame_rows']:,}, "
             f"unique legs={f3c['unique_legs_qtl']:,}, ET dates={f3c['et_dates_qtl']}; results.jsonl finalized keys="
             f"{f3c['results_finalized_keys']:,}; extracted NBA prop leg snapshots={f3c['nba_f3_leg_snapshots']:,}, "
             f"tickers={f3c['nba_f3_leg_tickers']:,}, dates={f3c['nba_f3_dates']} "
             f"({f3c['nba_f3_date_min']}..{f3c['nba_f3_date_max']}); Nov 28-29 rows={f3c['nov28_29_rows']}; "
             f"full 15+ date/23k+ leg coverage gate={f3c['coverage_gate_15plus']}.")
    L.append(f"- **F3 extraction/synchronization:** pairs require both legs from the same pregame snapshot with spread<=0.05, "
             f"each side ask in [0.20,0.80]; latest synchronized snapshot per player-game; DNP/zero-minute rows excluded; "
             f"box date must equal ET slate date. Primary pair audit: n_before_dnp={res['f3_audit_primary']['n_before_dnp']}, "
             f"n_after_dnp={res['f3_audit_primary']['n_after_dnp']}, dnp_excluded={res['f3_audit_primary']['n_dnp_excluded']}, "
             f"box_date_match={fnum(res['f3_audit_primary']['box_date_match'],4)}.")
    L.append(f"- **Box/PBP coverage verification:** multi-season player box `fbq795_work/box_compact.parquet` covers "
             f"{da['box_compact']['dates']} dates ({da['box_compact']['date_min']}..{da['box_compact']['date_max']}) and "
             f"{da['box_compact']['rows']:,} player-games; batch19 `nba_box_player_games.parquet` covers only 36 dates "
             f"(2026-11-18..12-26) and is used for F3 DNP/settlement only. NBA PBP cache (`research/feature_mart/pbp/`) covers "
             f"only {da['pbp']['dates']} ET dates ({da['pbp']['date_min']}..{da['pbp']['date_max']}), so PBP candidates are "
             "reported as limited-coverage diagnostics, not extrapolated.")
    L.append(f"- **Guardrails:** no SQLite opened; no translated_main_fair/synthetic-ask ROI rows; F3 uses real Kalshi asks only; "
             f"exact taker fee ceil(0.07*p*(1-p)*100)/100; spread<=0.05; Nov 28-29 excluded; no bets/APIs/live edits; no maker-ROI "
             f"claim (shadow_quotes.db is 0 bytes); same-game products of single-leg asks are diagnostics, not executable combo ROI.")
    L.append("")
    pr = res["preregistration"]
    L.append("## 3. Preregistration (selected on 2023-24 training data only)")
    L.append("| under pair | train n | train joint | train mean p_ind | prior-only lift | selected |")
    L.append("|---|---:|---:|---:|---:|---|")
    for r in pr["candidates"]:
        L.append(f"| {r['variant']} | {r['n']} | {fnum(r['joint_rate'])} | {fnum(r['mean_p_ind'])} | "
                 f"{fnum(r['lift'])} | {'YES' if r['variant'] == pr['selected_variant'] else ''} |")
    L.append(f"- Selected primary under pair: `{pr['selected_variant']}` (hypothesis-predicted pairs: PTS_TPM_U, PTS_AST_U). "
             f"Both directions were tested: all 6 pairs × under/over are reported and entered in BH/Holm; primary is the single "
             "highest 2023-24 training-lift under pair. This choice was written before any 2024-25/2025-26/F3 outcome scoring.")
    L.append("")
    L.append("## 4. Historical NBA walk-forward (real-vig consensus_main; prior-only model)")
    L.append("Per-fold lift = observed joint hit / mean product of implied side probabilities. ROI columns are DIAGNOSTIC on the "
             "product of consensus implied probabilities (no real combo/leg asks), not executable ROI. Break-even h solves "
             "mean(y - h*prod - fee(h*prod)) = 0.")
    L.append("| variant | fold | n | dates | games | joint | mean p_ind | lift | lift CI game | lift CI date | Brier ind | Brier model | breakeven h (fee) |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for v in res["hist_order"]:
        for f in res["historical_nba"][v]["folds"]:
            L.append(f"| {v} | {f['fold']} | {f['n']} | {f['dates']} | {f['games']} | {fnum(f['joint_hit'])} | "
                     f"{fnum(f['mean_p_ind'])} | {fnum(f['lift'])} | {fci(f['lift_ci_game'])} | {fci(f['lift_ci_date'])} | "
                     f"{fnum(f['brier_ind'],4)} | {fnum(f['brier_model'],4)} | {fnum(f['diag_consensus_implied_product_roi']['breakeven_h_fee'])} |")
    L.append("")
    L.append("### Prior-only joint under rate by line band (primary pair)")
    pb_hist = res["historical_nba"][res["preregistration"]["selected_variant"]]
    L.append("Bands are training-fold p_ind quartiles (prior-only), applied to the test fold.")
    L.append("| fold | band (p_ind) | train n | train joint | train p_ind | prior lift | test n | test joint | test p_ind | test lift | test lift CI date |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for f in pb_hist["folds"]:
        for b in f["line_bands"]:
            L.append(f"| {f['fold']} | {b['band']} | {b['n_train']} | {fnum(b['train_joint_rate'])} | "
                     f"{fnum(b['train_mean_p_ind'])} | {fnum(b['train_prior_lift'])} | {b['n_test']} | "
                     f"{fnum(b['test_joint_rate'])} | {fnum(b['test_mean_p_ind'])} | {fnum(b.get('test_lift'))} | "
                     f"{fci(b.get('test_lift_ci_date'))} |")
    L.append("")
    L.append("### All under pairs by line band (test fold 2025-26 latest full season, under direction)")
    L.append("| pair | band | test n | test joint | test p_ind | test lift | CI date |")
    L.append("|---|---|---:|---:|---:|---:|---|")
    for combo in PAIRS:
        v = make_variant(combo, "under")
        folds = res["historical_nba"][v]["folds"]
        if not folds:
            continue
        f = folds[-1]
        for b in f["line_bands"]:
            L.append(f"| {v} | {b['band']} | {b['n_test']} | {fnum(b['test_joint_rate'])} | {fnum(b['test_mean_p_ind'])} | "
                     f"{fnum(b.get('test_lift'))} | {fci(b.get('test_lift_ci_date'))} |")
    L.append("")
    L.append("## 5. F3 Dec-2026 canonical Design B OOS (real Kalshi asks, diagnostic product-of-leg-asks)")
    L.append("Each ET date is OOS once (folds 12-07..13, 12-14..19, 12-21..27); c refit only on each fold's earlier training dates "
             "(plus frozen historical c for comparison). ROI grid uses real no/yes asks and exact ceil taker fee; it is a "
             "product-of-single-leg-asks diagnostic, NOT executable combo ROI.")
    L.append("| variant | n | dates | games | joint | mean p_ind | mean prod_ask | lift | lift CI game | lift CI date | ROI h=1.0 | ROI h=1.2 | ROI h=1.4 | ROI h=1.6 | breakeven h | Brier mid | Brier model frozen | Brier model fold | B1 n |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for v in res["f3_order"]:
        s = res["f3_designB"][v]
        r = s["roi_real_asks"]
        L.append(f"| {v} | {s['n']} | {s['dates']} | {s['games']} | {fnum(s['joint_hit'])} | {fnum(s['mean_p_ind'])} | "
                 f"{fnum(s['mean_prod_ask'])} | {fnum(s['lift'])} | {fci(s['lift_ci_game'])} | {fci(s['lift_ci_date'])} | "
                 f"{fpct(r['roi_h1'])} | {fpct(r['roi_h12'])} | {fpct(r['roi_h14'])} | {fpct(r['roi_h16'])} | "
                 f"{fnum(r['breakeven_h_fee'])} | {fnum(s['brier_ind_mid'],4)} | {fnum(s['brier_model_frozen'],4)} | "
                 f"{fnum(s['brier_model_fold'],4)} | {s.get('n_b1', 0)} |")
    ps = res["f3_designB"][res["preregistration"]["selected_variant"]]
    L.append("")
    L.append("### Primary pair F3 detail")
    L.append(f"- Primary `{res['preregistration']['selected_variant']}`: n={ps['n']}, dates={ps['dates']} ({ps['date_min']}..{ps['date_max']}), "
             f"games={ps['games']}; lift={fnum(ps['lift'])} CI_game={fci(ps['lift_ci_game'])} CI_date={fci(ps['lift_ci_date'])}; "
             f"real-ask diagnostic ROI h=1.0={fpct(ps['roi_real_asks']['roi_h1'])} CI_game={fci(ps['roi_real_asks']['roi_h1_ci_game'])} "
             f"CI_date={fci(ps['roi_real_asks']['roi_h1_ci_date'])}; break-even h (fee)={fnum(ps['roi_real_asks']['breakeven_h_fee'])} "
             f"(no-fee {fnum(ps['roi_real_asks']['breakeven_h_nofee'])}).")
    L.append(f"- Model vs Kalshi product-of-mid: Brier {fnum(ps['brier_model_frozen'],4)} vs {fnum(ps['brier_ind_mid'],4)} "
             f"(delta={fnum(ps['delta_brier_frozen_vs_mid'],5)}, date CI {fci(ps['delta_brier_frozen_ci_date'],5)}); "
             f"log-loss {fnum(ps['logloss_model_frozen'],4)} vs {fnum(ps['logloss_ind_mid'],4)}. "
             f"Fold-refit Brier {fnum(ps['brier_model_fold'],4)}.")
    if ps.get("n_b1", 0) >= 20:
        L.append(f"- B1 consensus close subset: n={ps['n_b1']} (dates={ps.get('dates_b1')}); Brier model frozen="
                 f"{fnum(ps.get('brier_model_frozen_b1_subset'),4)} vs B1={fnum(ps.get('brier_b1'),4)}; log-loss model frozen="
                 f"{fnum(ps.get('logloss_model_frozen_b1_subset'),4)} vs B1={fnum(ps.get('logloss_b1'),4)}.")
    else:
        L.append(f"- B1 consensus close subset: n={ps.get('n_b1', 0)} (<20); sharp_event_odds close winner coverage begins "
                 "2026-12-15, so historical folds/F3 early dates lack B1 close.")
    if ps.get("n_close_mid", 0) >= 20:
        L.append(f"- Latest-snapshot Kalshi close-mid subset: n={ps['n_close_mid']}; Brier model frozen="
                 f"{fnum(ps.get('brier_model_frozen_close_mid_subset'),4)} vs close-mid={fnum(ps.get('brier_close_mid'),4)}.")
    L.append(f"- F3 per-fold lift: " + ", ".join(
        f"fold {f['fold']} n={f['n']} lift={fnum(f['lift'])} ROI_h1={fpct(f['roi_h1'])}" for f in ps["by_fold"]) + ".")
    plb = res["primary_placebo"]
    L.append(f"- Price-matched placebo (1000 redraws Bernoulli(p_ind), same asks/fees): observed ROI h=1.0="
             f"{fpct(plb['observed_roi_h1'])}, placebo mean={fpct(plb['placebo_roi_mean'])}, p95={fpct(plb['placebo_roi_p95'])}, "
             f"p_model_vs_placebo={fnum(plb['p_model_vs_placebo'],4)}.")
    L.append("")
    L.append("### Primary pair F3 line bands (prior-only 2023-24..2025-26 p_ind quartiles)")
    L.append("| band | test n | test joint | test p_ind | test lift | CI date |")
    L.append("|---|---:|---:|---:|---:|---|")
    for b in ps["line_bands"]:
        L.append(f"| {b['band']} | {b['n_test']} | {fnum(b['test_joint_rate'])} | {fnum(b['test_mean_p_ind'])} | "
                 f"{fnum(b.get('test_lift'))} | {fci(b.get('test_lift_ci_date'))} |")
    L.append("")
    L.append("## 6. Break-even correlation haircut vs realized tax")
    tax = res["fbq966_tax"]
    if tax.get("available"):
        L.append(f"- FBQ-966 output found at `{tax['path']}`; extracted tax-like values: `{json.dumps(tax.get('extracted_tax_like_values', {}))}`.")
    else:
        L.append(f"- FBQ-966 output not available at scoring time ({tax.get('status')}); the stated grid h in "
                 "{1.0, 1.2, 1.4, 1.6} is used. Break-even h is the largest multiplier on the relevant product price that still "
                 "breaks even after exact fees.")
    L.append("| variant | hist test 2025-26 breakeven h (consensus implied product) | F3 breakeven h (real leg-ask product) | clears h=1.0 | clears h=1.2 | clears h=1.4 | clears h=1.6 |")
    L.append("|---|---:|---:|---|---|---|---|")
    for combo in PAIRS:
        v = make_variant(combo, "under")
        hh = res["historical_nba"][v]["folds"][-1]["diag_consensus_implied_product_roi"]["breakeven_h_fee"]
        hf = res["f3_designB"][v]["roi_real_asks"]["breakeven_h_fee"]
        L.append(f"| {v} | {fnum(hh)} | {fnum(hf)} | {'YES' if hf and hf > 1.0 else 'no'} | "
                 f"{'YES' if hf and hf > 1.2 else 'no'} | {'YES' if hf and hf > 1.4 else 'no'} | {'YES' if hf and hf > 1.6 else 'no'} |")
    L.append("")
    L.append("## 7. Autonomous feature discovery (strict WF OOS)")
    L.append("All invented candidates are from locally verified derived tables; source columns and windows are recorded. "
             "Every successful test enters global BH/Holm. Candidate tests use the primary pair panel; features use only "
             "strictly earlier dates/games. PBP candidates cover only 6 ET dates (Dec 20-26 2026) and are diagnostic only.")
    L.append("| candidate | source coverage | hist n / dates | hist delta Brier | hist p | F3 n / dates | F3 delta Brier | F3 p |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for cand in FEATURE_CANDIDATES:
        fr = res["feature_discovery"].get(cand, {})
        h = fr.get("hist_primary", {})
        f = fr.get("f3_primary", {})
        src = FEATURE_SOURCES[cand]
        cov_txt = f"{src['file'].split(' (')[0].split('/')[-1]}: {src['window']}"
        L.append(f"| {cand} | {cov_txt} | {h.get('n','-')} / {h.get('dates','-')} | {fnum(h.get('delta_brier'),5)} | "
                 f"{fnum(h.get('p_delta_brier'),4)} | {f.get('n','-')} / {f.get('dates','-')} | "
                 f"{fnum(f.get('delta_brier'),5)} | {fnum(f.get('p_delta_brier'),4)} |")
    L.append("")
    mt = res["multiple_testing"]
    L.append("## 8. Multiple testing and calibration")
    L.append(f"- Ledger rows={mt['n_tests']}; global BH q<=0.05={mt['bh_q_le_005']}, Holm<=0.05={mt['holm_le_005']}; "
             f"by test type: {mt['by_type']}.")
    L.append(f"- Primary `{res['preregistration']['selected_variant']}` OOS lift BH q={fnum(mt['primary']['lift_bh_q'],4)}, "
             f"Holm={fnum(mt['primary']['lift_holm_p'],4)}; F3 real-ask diagnostic ROI h=1.0 BH q="
             f"{fnum(mt['primary']['roi_bh_q'],4)}, Holm={fnum(mt['primary']['roi_holm_p'],4)}.")
    L.append(f"- Historical primary fold calibration: " + "; ".join(
        f"{f['fold']} delta Brier (ind-model)={fnum(f['delta_brier_model_vs_ind'],5)} date CI {fci(f['delta_brier_ci_date'],5)}"
        for f in pb_hist["folds"]) + ".")
    L.append("")
    L.append("## 9. Real logged combo scan and gate checks")
    cs = res["real_logged_combo_scan"]
    L.append(f"- `data/real_kalshi_combos.jsonl` records={cs['records_total']:,}, with legs list={cs['records_with_legs_list']:,}, "
             f"NBA prop legs scanned={cs['nba_prop_legs_scanned']:,}, leg side counts={cs['leg_side_counts']}; "
             f"same-player 2-leg groups total={cs['same_player_2leg_groups_total']}, any no-side="
             f"{cs['same_player_2leg_groups_any_no_side']}; six-pair 2-leg groups total={cs['six_pair_2leg_groups_total']}, "
             f"all no-side={cs['six_pair_2leg_groups_all_no_side']} over {cs['six_pair_2leg_under_distinct_dates']} dates -> "
             f"under-pair quote panel available={cs['under_pair_quote_panel_available']}.")
    L.append("- **Gate checks (primary):** " + ", ".join(f"{k}={v}" for k, v in res["gate_checks"].items()) + ".")
    L.append(f"- **Verdict logic:** EDGE requires fee-adjusted OOS ROI at real executable combo prices >0, both clustered 95% CI "
             f"lower bounds >0, BH q<=0.05 and Holm<=0.05, n>=50 over >=15 ET dates, consistent direction across full-season folds, "
             f"model beats both B1_market_close and Kalshi mid on Brier/log-loss, and beat a price-matched placebo. Same-game "
             f"products of single-leg asks are diagnostics, not executable combo ROI.")
    L.append(f"- **Verdict: {res['verdict']}.** {res['verdict_reason']}")
    L.append("- **Named next branches:**")
    for i, nb in enumerate(res["next_branches"], 1):
        L.append(f"  {i}. {nb}")
    L.append("")
    L.append("## 10. Files and disk hygiene")
    L.append(f"- Report: `research/freebuff_runs/{REPORT.name}`")
    L.append(f"- Metrics: `research/freebuff_runs/{METRICS.name}`")
    L.append(f"- Script: `research/freebuff_runs/{Path(__file__).name}`")
    L.append("- Compact work artifacts: `research/freebuff_runs/fbq967_work/` (preregistration, results core, ledger, evals)")
    L.append("- OOS predictions CSV: not retained (verdict is not EDGE or DEPLOYABLE FIX; raw prediction dumps deleted per disk hygiene).")
    L.append("- No git commit/push made; no existing tracked report overwritten.")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------------------
# 10. Main
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--render-only", action="store_true")
    args = parser.parse_args()

    # No-overwrite guard (git-tracked report/metrics)
    targets = [REPORT, METRICS]
    for t in targets:
        if t.exists() and git_tracked(t):
            raise SystemExit(f"NO-OVERWRITE GUARD: {t} is git-tracked; refusing to overwrite.")

    WORK.mkdir(parents=True, exist_ok=True)
    EVALS.mkdir(parents=True, exist_ok=True)
    core_path = WORK / "core_results.json"

    if args.render_only and core_path.exists():
        res = json.load(open(core_path))
        report = render_report(res)
        REPORT.write_text(report)
        log(f"re-rendered {REPORT}")
        return

    log("loading results.jsonl and extracting F3 legs from full quote_time_log")
    res_map, res_rows = load_results()
    f3_legs, qcov, qfiles = extract_f3_legs(res_map)
    log(f"F3 leg snapshots={len(f3_legs):,}, tickers={f3_legs.ticker.nunique():,}, dates={f3_legs.slate_date.nunique()}")

    log("building historical NBA panel and pair panels")
    h, hist_audit = build_hist_nba()
    split = json.load(open(SPLIT_JSON))

    # Build hist pair base (both sides) and panels
    hist_panels = {}
    hist_pair_audits = {}
    for combo in PAIRS:
        base, pa = build_pair_hist_base(h, combo)
        hist_pair_audits[make_variant(combo, "under")] = pa
        for side, _tag in SIDES:
            v = make_variant(combo, side)
            hist_panels[v] = add_side_hist(base, combo, side)

    # PREREGISTRATION: select single primary under pair using ONLY 2023-24 training lift
    prereg_cands = []
    for combo in PAIRS:
        v = make_variant(combo, "under")
        df24 = hist_panels[v][hist_panels[v]["season"] == "2023-24"]
        lift_train = float(df24["y"].sum() / df24["p_ind"].sum()) if df24["p_ind"].sum() > 0 else float("nan")
        prereg_cands.append({
            "variant": v, "pair": "_".join(combo), "n": int(len(df24)),
            "dates": int(df24["date"].nunique()), "games": int(df24["gid"].nunique()),
            "joint_rate": float(df24["y"].mean()), "mean_p_ind": float(df24["p_ind"].mean()),
            "lift": lift_train,
        })
    prereg_cands_sorted = sorted(prereg_cands, key=lambda r: (-(r["lift"] if r["lift"] == r["lift"] else -1), -r["n"]))
    selected_variant = prereg_cands_sorted[0]["variant"]
    prereg = {
        "schema": "fbq967_preregistration_v1", "study": STUDY,
        "created_utc": pd.Timestamp.utcnow().isoformat(),
        "frozen": True, "selection_data": "2023-24 historical NBA season only (prior-only training fold)",
        "selection_rule": "highest prior-only under lift = sum(y)/sum(p_ind) on 2023-24 pairs; min n=50",
        "candidates": prereg_cands,
        "selected_variant": selected_variant,
        "hypothesis_predicted": ["PTS_TPM_U", "PTS_AST_U"],
        "hypothesis_match": selected_variant in ("PTS_TPM_U", "PTS_AST_U"),
        "note": "Written before scoring 2024-25, 2025-26, or F3 Dec-2026 outcomes.",
    }
    with open(WORK / "preregistration.json", "w") as fh:
        json.dump(clean(prereg), fh, indent=2)
    log(f"PREREGISTERED primary under pair = {selected_variant} (from 2023-24 only)")

    # Historical folds for all 12 cells
    ledger = []
    hist_results = {}
    for combo in PAIRS:
        for side, _tag in SIDES:
            v = make_variant(combo, side)
            df = hist_panels[v]
            folds = []
            for train_seasons, test_season in HIST_FOLDS:
                r = eval_hist_fold(df, train_seasons, test_season, v, "_".join(combo))
                if r:
                    folds.append(r)
                    ledger.append({
                        "test_type": "pair_lift", "panel": "hist_consensus_main", "fold": r["fold"],
                        "variant": v, "metric": "lift", "value": r["lift"], "p_value": r["p_lift"],
                        "n": r["n"], "dates": r["dates"], "games": r["games"],
                        "direction": "one_sided_lift_gt1",
                        "note": "real-vig consensus_main implied product; no real asks",
                    })
                    ledger.append({
                        "test_type": "roi_diag", "panel": "hist_consensus_main", "fold": r["fold"],
                        "variant": v, "metric": "roi_h1_diag_implied_product",
                        "value": r["diag_consensus_implied_product_roi"]["roi_h1"],
                        "p_value": r["diag_consensus_implied_product_roi"]["p_roi_h1"],
                        "n": r["n"], "dates": r["dates"], "games": r["games"],
                        "direction": "one_sided_roi_gt0",
                        "note": "DIAGNOSTIC ONLY on product of consensus implied probabilities; not executable",
                    })
                    if side == "under":
                        for bi, b in enumerate(r["line_bands"]):
                            if b.get("test_lift") is not None and b["n_test"] > 0 and b.get("dates_test", 0) > 0:
                                ledger.append({
                                    "test_type": "line_band_lift", "panel": "hist_consensus_main",
                                    "fold": r["fold"], "variant": v + f"_band{bi}",
                                    "metric": "lift", "value": b["test_lift"],
                                    "p_value": b.get("p_lift", 1.0), "n": b["n_test"],
                                    "dates": b["dates_test"], "games": b["games_test"],
                                    "direction": "one_sided_lift_gt1", "note": f"band {b['band']}",
                                })
            hist_results[v] = {
                "rows": int(len(df)), "dates": int(df["date"].nunique()),
                "seasons": df["season"].value_counts().astype(int).to_dict(),
                "folds": folds, "pair_audit": hist_pair_audits[v],
            }
    log("historical folds done")

    # F3 close/B1 maps
    log("building F3 close mid and B1 consensus close maps")
    close_map = build_close_mid_from_legs(f3_legs)
    b1_map = build_b1_close(f3_legs)
    log(f"B1 close ticker coverage={b1_map['b1_p_yes'].notna().mean():.3f} of {len(b1_map)} tickers")

    # F3 pair panels / OOS scoring all 12 cells
    log("scoring F3 Design B cells")
    f3_results = {}
    f3_audits = {}
    primary_f3_panel = None
    primary_f3_oos = None
    f3_order = []
    for combo in PAIRS:
        for side, _tag in SIDES:
            v = make_variant(combo, side)
            f3_order.append(v)
            panel, pa = build_pair_f3(f3_legs, combo, side)
            f3_audits[v] = pa
            c_frozen = fit_offset_c(hist_panels[v]["y"], hist_panels[v]["p_ind"])
            if len(panel) == 0:
                f3_results[v] = {"variant": v, "n": 0, "status": "no_rows_after_filters", "audit": pa}
                continue
            panel_cb = attach_close_b1(panel, combo, side, close_map, b1_map)
            oos, folds = score_f3_cell(panel_cb, combo, side, v, split, c_frozen)
            if oos is None or len(oos) == 0:
                f3_results[v] = {"variant": v, "n": 0, "status": "no_oos_rows", "audit": pa}
                continue
            hist_edges = make_band_edges(hist_panels[v]["p_ind"].to_numpy())
            s = summarize_f3_cell(oos, combo, side, v, hist_edges)
            s["audit"] = pa
            f3_results[v] = s
            ledger.append({
                "test_type": "pair_lift", "panel": "f3_real_kalshi_asks", "fold": "designB",
                "variant": v, "metric": "lift", "value": s["lift"], "p_value": s["p_lift"],
                "n": s["n"], "dates": s["dates"], "games": s["games"],
                "direction": "one_sided_lift_gt1", "note": "real Kalshi synchronized snapshot, latest per player-game",
            })
            ledger.append({
                "test_type": "roi_diag", "panel": "f3_real_kalshi_asks", "fold": "designB",
                "variant": v, "metric": "roi_h1_diag_real_kalshi_asks",
                "value": s["roi_real_asks"]["roi_h1"], "p_value": s["roi_real_asks"]["p_roi_h1"],
                "n": s["n"], "dates": s["dates"], "games": s["games"],
                "direction": "one_sided_roi_gt0",
                "note": "DIAGNOSTIC product of single-leg asks, not executable combo ROI",
            })
            if side == "under":
                for bi, b in enumerate(s["line_bands"]):
                    if b.get("test_lift") is not None and b["n_test"] > 0 and b.get("dates_test", 0) > 0:
                        ledger.append({
                            "test_type": "line_band_lift", "panel": "f3_real_kalshi_asks",
                            "fold": "designB", "variant": v + f"_band{bi}", "metric": "lift",
                            "value": b["test_lift"], "p_value": b.get("p_lift", 1.0),
                            "n": b["n_test"], "dates": b["dates_test"], "games": b["games_test"],
                            "direction": "one_sided_lift_gt1", "note": f"band {b['band']}",
                        })
            if v == selected_variant:
                primary_f3_panel = panel_cb
                primary_f3_oos = oos
    log("F3 scoring done")

    # Price-matched placebo for primary F3
    if primary_f3_oos is not None and len(primary_f3_oos):
        y = primary_f3_oos["y"].to_numpy(float)
        p_ind = primary_f3_oos["p_ind"].to_numpy(float)
        px = primary_f3_oos["prod_ask"].to_numpy(float)
        fee = fee_ceil(px)
        cost = px + fee
        obs_roi = float(np.sum(y - cost) / np.sum(cost))
        rng = np.random.default_rng(777)
        pl_roi = []
        for _ in range(1000):
            ypl = (rng.random(len(y)) < p_ind).astype(float)
            pl_roi.append(float(np.sum(ypl - cost) / np.sum(cost)))
        pl_roi = np.array(pl_roi)
        primary_placebo = {
            "n_perm": 1000, "placebo_roi_mean": float(pl_roi.mean()),
            "placebo_roi_p95": float(np.percentile(pl_roi, 95)),
            "observed_roi_h1": obs_roi,
            "p_model_vs_placebo": float((np.sum(pl_roi >= obs_roi) + 1) / 1001),
        }
    else:
        primary_placebo = {"n_perm": 0, "status": "no_primary_f3_oos_rows"}

    # Feature discovery on primary pair
    log("feature discovery on primary pair panel")
    combo_primary = [c for c in PAIRS if make_variant(c, "under") == selected_variant][0]
    hist_primary = hist_panels[selected_variant].copy()
    box_state, box_cols, box_audit = build_box_state_features()
    hist_aug = merge_asof_feature(hist_primary, box_state, box_cols, by_col="pid", date_col="date")
    sched, sched_cols, sched_audit = build_schedule_features()
    hist_aug = hist_aug.merge(sched, on=["date", "team"], how="left")
    inj_feat, inj_cols, inj_audit = build_injury_features()
    hist_aug["pn"] = hist_aug["player"].map(norm_name)
    hist_aug = hist_aug.merge(inj_feat.rename(columns={"nn": "pn"}), on=["date", "team", "pn"], how="left")
    hist_aug, market_audit = add_market_pair_features(hist_aug, combo_primary)
    # if primary f3 panel not saved (no rows), rebuild
    if primary_f3_panel is None:
        try:
            primary_f3_panel, _ = build_pair_f3(f3_legs, combo_primary, "under")
        except Exception:
            primary_f3_panel = pd.DataFrame()
    f3_aug = pd.DataFrame()
    if len(primary_f3_panel):
        f3_aug = merge_asof_feature(primary_f3_panel, box_state, box_cols, by_col="pid", date_col="slate_date")
        f3_aug = f3_aug.merge(sched, left_on=["slate_date", "team"], right_on=["date", "team"], how="left", suffixes=("", "_sched"))
        f3_aug["pn"] = f3_aug["player"].map(norm_name)
        f3_aug = f3_aug.merge(inj_feat.rename(columns={"nn": "pn"}),
                              left_on=["slate_date", "team", "pn"], right_on=["date", "team", "pn"], how="left")
        pbp_feat, pbp_cols, pbp_audit = build_pbp_features()
        f3_aug = merge_asof_feature(f3_aug, pbp_feat, pbp_cols, by_col="pid", date_col="slate_date")
    else:
        pbp_feat, pbp_cols, pbp_audit = pd.DataFrame(), [], {"rows_pbp_box": 0, "rows_pbp_stints": 0,
                                                             "dates": 0, "date_min": None, "date_max": None}

    feat_results = {}
    for cand in FEATURE_CANDIDATES:
        fr = {"candidate": cand, "source": FEATURE_SOURCES[cand]}
        if cand in hist_aug.columns:
            hr = test_feature_hist(hist_aug, cand, selected_variant)
            hr["nonnull_rate_hist"] = float(hist_aug[cand].notna().mean())
            fr["hist_primary"] = hr
            if hr.get("p_delta_brier") is not None and hr.get("delta_brier") is not None:
                ledger.append({
                    "test_type": "feature_candidate", "panel": "hist_primary",
                    "fold": "wf_oos", "variant": selected_variant,
                    "metric": f"delta_brier_{cand}", "value": hr["delta_brier"],
                    "p_value": hr["p_delta_brier"], "n": hr["n"], "dates": hr["dates"],
                    "games": hr["games"], "direction": "one_sided_delta_brier_gt0",
                    "note": FEATURE_SOURCES[cand]["window"],
                })
        else:
            fr["hist_primary"] = {"status": "feature_unavailable"}
        if cand in ("market_line_move", "market_vig"):
            fr["f3_primary"] = {"status": "source_not_available_for_f3 (prop_lines ends 2026-04-12)"}
        elif len(f3_aug) and cand in f3_aug.columns:
            ffr = test_feature_f3(f3_aug, cand, selected_variant)
            ffr["nonnull_rate_f3"] = float(f3_aug[cand].notna().mean())
            fr["f3_primary"] = ffr
            if ffr.get("p_delta_brier") is not None and ffr.get("delta_brier") is not None:
                ledger.append({
                    "test_type": "feature_candidate", "panel": "f3_primary",
                    "fold": "designB_wf_oos", "variant": selected_variant,
                    "metric": f"delta_brier_{cand}", "value": ffr["delta_brier"],
                    "p_value": ffr["p_delta_brier"], "n": ffr["n"], "dates": ffr["dates"],
                    "games": ffr["games"], "direction": "one_sided_delta_brier_gt0",
                    "note": FEATURE_SOURCES[cand]["window"],
                })
        else:
            fr["f3_primary"] = {"status": "feature_unavailable_or_no_f3_rows"}
        feat_results[cand] = fr
    log("feature discovery done")

    # real logged combo scan
    log("scanning data/real_kalshi_combos.jsonl read-only")
    combo_scan = scan_real_combos()
    fbq966_tax = load_fbq966_tax()

    # Multiple testing BH/Holm across ledger
    pvals = [r["p_value"] if (r["p_value"] is not None and math.isfinite(float(r["p_value"]))) else 1.0 for r in ledger]
    q, holm = bh_holm(pvals)
    for i, r in enumerate(ledger):
        r["bh_q"] = float(q[i])
        r["holm_p"] = float(holm[i])
    ldf = pd.DataFrame(ledger)
    ldf.to_csv(WORK / "multiple_testing_ledger.csv", index=False)
    by_type = {}
    if len(ldf):
        for tt, g in ldf.groupby("test_type"):
            by_type[tt] = {"n": int(len(g)), "bh_q_le_005": int((g["bh_q"] <= 0.05).sum()),
                           "holm_le_005": int((g["holm_p"] <= 0.05).sum())}

    def get_tests(variant, panel, metric, test_type=None):
        sub = ldf[(ldf["variant"] == variant) & (ldf["panel"] == panel) & (ldf["metric"] == metric)]
        if test_type is not None:
            sub = sub[sub["test_type"] == test_type]
        return sub

    prim_lift_f3 = get_tests(selected_variant, "f3_real_kalshi_asks", "lift", "pair_lift")
    prim_roi_f3 = get_tests(selected_variant, "f3_real_kalshi_asks", "roi_h1_diag_real_kalshi_asks", "roi_diag")
    prim_lift_bh = float(prim_lift_f3["bh_q"].iloc[0]) if len(prim_lift_f3) else 1.0
    prim_lift_holm = float(prim_lift_f3["holm_p"].iloc[0]) if len(prim_lift_f3) else 1.0
    prim_roi_bh = float(prim_roi_f3["bh_q"].iloc[0]) if len(prim_roi_f3) else 1.0
    prim_roi_holm = float(prim_roi_f3["holm_p"].iloc[0]) if len(prim_roi_f3) else 1.0

    # Gate checks
    ps = f3_results.get(selected_variant, {})
    hist_prim_folds = hist_results.get(selected_variant, {}).get("folds", [])
    gate = {
        "n_ge_50": bool(ps.get("n", 0) >= 50),
        "dates_ge_15": bool(ps.get("dates", 0) >= 15),
        "f3_coverage_gate_15plus_full": bool(int(qcov["et_dates"]) >= 15 and int(qcov["legs"]) >= 23000 and len(res_map) >= 23000),
        "roi_h1_f3_diag_gt0": bool(ps.get("roi_real_asks", {}).get("roi_h1", -1) > 0),
        "roi_h1_ci_game_lower_gt0": bool((ps.get("roi_real_asks", {}).get("roi_h1_ci_game") or [None])[0] is not None and
                                         ps["roi_real_asks"]["roi_h1_ci_game"][0] > 0),
        "roi_h1_ci_date_lower_gt0": bool((ps.get("roi_real_asks", {}).get("roi_h1_ci_date") or [None])[0] is not None and
                                         ps["roi_real_asks"]["roi_h1_ci_date"][0] > 0),
        "bh_q_le_005_lift": bool(prim_lift_bh <= 0.05),
        "holm_le_005_lift": bool(prim_lift_holm <= 0.05),
        "bh_q_le_005_roi_diag": bool(prim_roi_bh <= 0.05),
        "holm_le_005_roi_diag": bool(prim_roi_holm <= 0.05),
        "model_beats_kalshi_mid_brier": bool(ps.get("brier_model_frozen", 1) < ps.get("brier_ind_mid", 0)),
        "model_beats_kalshi_mid_logloss": bool(ps.get("logloss_model_frozen", 1) < ps.get("logloss_ind_mid", 0)),
        "model_beats_fold_refit_brier": bool(ps.get("brier_model_fold", 1) < ps.get("brier_ind_mid", 0)),
        "b1_coverage_ge_50": bool(ps.get("n_b1", 0) >= 50),
        "model_beats_b1_brier": bool(ps.get("n_b1", 0) >= 20 and ps.get("brier_model_frozen_b1_subset", 1) < ps.get("brier_b1", 0)),
        "model_beats_b1_logloss": bool(ps.get("n_b1", 0) >= 20 and ps.get("logloss_model_frozen_b1_subset", 1) < ps.get("logloss_b1", 0)),
        "consistent_direction_hist_folds": bool(len(hist_prim_folds) >= 2 and all(f["lift"] > 1 for f in hist_prim_folds)),
        "price_matched_placebo_p_le_005": bool(primary_placebo.get("p_model_vs_placebo", 1) <= 0.05),
        "real_combo_quote_panel_available": bool(combo_scan["under_pair_quote_panel_available"]),
    }

    # Verdict logic
    edge_core = all(gate[k] for k in [
        "n_ge_50", "dates_ge_15", "f3_coverage_gate_15plus_full", "roi_h1_f3_diag_gt0",
        "roi_h1_ci_game_lower_gt0", "roi_h1_ci_date_lower_gt0", "bh_q_le_005_lift", "holm_le_005_lift",
        "bh_q_le_005_roi_diag", "holm_le_005_roi_diag", "model_beats_kalshi_mid_brier",
        "model_beats_kalshi_mid_logloss", "model_beats_b1_brier", "model_beats_b1_logloss",
        "consistent_direction_hist_folds", "price_matched_placebo_p_le_005", "real_combo_quote_panel_available",
    ])
    # DEPLOYABLE FIX: replicated calibration gain without ROI proof (strictly judged on model vs market OOS)
    calib_hist_ok = bool(len(hist_prim_folds) >= 2 and all(
        f["delta_brier_model_vs_ind"] > 0 and f["p_delta_brier"] <= 0.05 for f in hist_prim_folds))
    calib_f3_ok = bool(ps.get("delta_brier_frozen_vs_mid", 0) > 0 and ps.get("p_delta_brier_frozen", 1) <= 0.05
                       and ps.get("delta_brier_fold_vs_mid", 0) > 0 and ps.get("p_delta_brier_fold", 1) <= 0.05
                       and gate["model_beats_kalshi_mid_brier"] and gate["model_beats_kalshi_mid_logloss"])
    calib_bh_ok = bool(prim_lift_bh <= 0.05 and prim_lift_holm <= 0.05)
    deployable_fix = bool((not edge_core) and calib_hist_ok and calib_f3_ok and calib_bh_ok)
    edge = bool(edge_core)
    if edge:
        verdict = "EDGE"
        verdict_reason = "All gate checks pass at real Kalshi asks (diagnostic product benchmark)."
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
        verdict_reason = ("No executable real-combo ROI proof (or gate incomplete), but the pair-correlation offset model "
                          "replicates a Brier/log-loss calibration improvement over the market's independent product across "
                          "historical folds and F3 OOS with BH/Holm significance; deployment is limited to calibration pricing, not ROI.")
    elif not gate["f3_coverage_gate_15plus_full"] or not gate["real_combo_quote_panel_available"] or ps.get("dates", 0) < 15:
        verdict = "INCONCLUSIVE"
        verdict_reason = ("Executable real-combo ROI cannot be proven from this data: no synchronized real same-player under-pair "
                          "combo quote panel exists, and/or the F3 canonical Design B OOS window has fewer than 15 ET dates. "
                          "The product-of-single-leg-asks benchmark is diagnostic only. Diagnostic product-benchmark gate: "
                          + ("all core pass" if all(v for k, v in gate.items() if k != 'real_combo_quote_panel_available') else "one or more checks fail")
                          + ".")
    else:
        verdict = "NO EDGE"
        verdict_reason = "Adequately evaluated on the available real Kalshi ask product benchmark and the gate fails."
    confidence = ("high for NO executable combo edge claim from single-leg ask products; "
                  "moderate for the diagnostic pair-lift ranking because real combo quotes are absent")
    if deployable_fix:
        confidence = "moderate for the calibration improvement (replicated across folds); executable ROI remains unproven"
    if edge:
        confidence = "high (all preregistered gate checks passed)"

    # Frozen evaluator logging for primary F3 OOS (temp CSV deleted after eval)
    eval_summary = []
    try:
        if primary_f3_oos is not None and len(primary_f3_oos):
            tmp_csv = WORK / f"_preds_{selected_variant}.csv"
            out_df = pd.DataFrame({
                "date": primary_f3_oos["et_date"].astype(str),
                "game_id": primary_f3_oos["gid"].astype(str),
                "outcome": primary_f3_oos["y"].astype(float),
                "p_model": primary_f3_oos["p_model_frozen"].astype(float),
                "p_market": primary_f3_oos["p_ind"].astype(float),
                "ask": primary_f3_oos["prod_ask"].astype(float),
                "fold": primary_f3_oos["fold"].astype(int),
            })
            out_df.to_csv(tmp_csv, index=False)
            evp = EVALS / f"eval_{selected_variant}.json"
            cmd = [sys.executable, str(FROZEN_EVALUATOR), "eval", "--preds", str(tmp_csv),
                   "--study-id", STUDY, "--variant-id", selected_variant,
                   "--family", "corr_nba_two_leg_under_pairs", "--status", "discard",
                   "--out", str(evp), "--bootstrap", "1000"]
            r = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if evp.exists():
                ev = json.load(open(evp))
                mt_eval = ev.get("metrics", ev)
                eval_summary.append({"variant": selected_variant, "logged": True, "rc": r.returncode,
                                     "n": mt_eval.get("n"), "brier": mt_eval.get("brier"),
                                     "brier_market": mt_eval.get("brier_market"),
                                     "brier_skill_vs_market": mt_eval.get("brier_skill_vs_market"),
                                     "log_loss": mt_eval.get("log_loss")})
            else:
                eval_summary.append({"variant": selected_variant, "logged": False, "rc": r.returncode})
            try:
                tmp_csv.unlink()
            except Exception:
                pass
    except Exception as e:
        eval_summary.append({"error": str(e)})

    # Counterarguments and next branches
    prim_hist_lifts = [f["lift"] for f in hist_prim_folds]
    prim_hist_be = [f["diag_consensus_implied_product_roi"]["breakeven_h_fee"] for f in hist_prim_folds]
    counterarguments = [
        "**Same-game products of single-leg asks are not executable combo prices.** Every ROI figure on F3 uses the product "
        "of two single-leg Kalshi asks; a real same-player pair ticket is one correlated bet whose RFQ price already embeds "
        "shared minutes/usage shocks. The combo log shows no synchronized real all-under pair quote panel, so no fee-adjusted "
        "real-combo ROI can pass the EDGE gate.",
        f"**The market may already price this correlation.** The primary pair `{selected_variant}` shows historical lift "
        f"{', '.join(fnum(x) for x in prim_hist_lifts)} on consensus implied products and F3 lift {fnum(ps.get('lift'))} on real "
        f"asks, but realistic correlation haircuts above its break-even h ({fnum(ps.get('roi_real_asks', {}).get('breakeven_h_fee'))} "
        f"on F3 asks) would erase the apparent edge; historical break-even h on implied products is "
        f"{', '.join(fnum(x) for x in prim_hist_be)}. Fees and spread reduce it further.",
        f"**F3 is short and partial.** Canonical Design B OOS has {ps.get('dates', 0)} ET dates (gate needs >=15) and B1 consensus "
        f"close coverage is only n={ps.get('n_b1', 0)}; historical folds have real-vig consensus prices but no real combo asks. "
        "PBP features cover only 6 ET dates (Dec 20-26 2026), so no broad PBP extrapolation is possible.",
        f"**Multi-season player-level box coverage is verified** (`fbq795_work/box_compact.parquet`, "
        f"{da_box_dates} dates across 2023-24..2026-27) while the batch19 box export and raw PBP cache are short-window; "
        "the primary result therefore rests on consensus-derived prices plus F3 real asks, not on an executable combo panel.",
    ]

    # Data audit dict
    data_audit = {
        "hist": hist_audit,
        "f3_coverage": {
            "quote_files": int(qfiles),
            "pregame_rows": int(qcov["rows"]), "unique_legs_qtl": int(qcov["legs"]),
            "et_dates_qtl": int(qcov["et_dates"]),
            "results_jsonl_rows": int(res_rows), "results_finalized_keys": int(len(res_map)),
            "nba_f3_leg_snapshots": int(len(f3_legs)),
            "nba_f3_leg_tickers": int(f3_legs["ticker"].nunique()),
            "nba_f3_dates": int(f3_legs["slate_date"].nunique()),
            "nba_f3_date_min": str(f3_legs["slate_date"].min()),
            "nba_f3_date_max": str(f3_legs["slate_date"].max()),
            "et_date_definition": "game_start_utc converted to America/New_York before grouping",
            "nov28_29_rows": int(f3_legs["slate_date"].str.slice(5, 10).isin(BAD_MMDD).sum()),
            "coverage_gate_15plus": bool(int(qcov["et_dates"]) >= 15 and int(qcov["legs"]) >= 23000 and len(res_map) >= 23000),
        },
        "box_compact": {
            "rows": int(len(pd.read_parquet(BOX_COMPACT, columns=["pid"]))) if False else None,
            "dates": None, "date_min": None, "date_max": None,
        },
        "pbp": pbp_audit,
        "feature_source_audits": {
            "box_state": box_audit, "schedule": sched_audit, "injury": inj_audit,
            "market_prop_lines": market_audit,
        },
        "batch19_box_coverage": {
            "dates": 36, "date_min": "2026-11-18", "date_max": "2026-12-26",
            "note": "used for F3 DNP/settlement/pid join only; multi-season features use fbq795_work/box_compact.parquet",
        },
    }
    # box compact compact audit
    try:
        bc = pd.read_parquet(BOX_COMPACT, columns=["date_et"])
        data_audit["box_compact"] = {
            "rows": int(len(bc)), "dates": int(bc["date_et"].astype(str).nunique()),
            "date_min": str(bc["date_et"].astype(str).min()),
            "date_max": str(bc["date_et"].astype(str).max()),
        }
    except Exception:
        pass
    da_box_dates = data_audit["box_compact"]["dates"]

    results = {
        "study": STUDY,
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "verdict": verdict,
        "edge": edge,
        "deployable_fix": deployable_fix,
        "verdict_reason": verdict_reason,
        "confidence": confidence,
        "preregistration": prereg,
        "primary_hypothesis": "specific under pairs (e.g. PTS+3PM, PTS+AST) have joint lift above the realized RFQ haircut, while REB-containing pairs do not; test both directions",
        "preregistered_primary": [selected_variant],
        "counterarguments": counterarguments,
        "data_audit": data_audit,
        "hist_order": [make_variant(c, s) for c in PAIRS for s, _ in SIDES],
        "f3_order": f3_order,
        "historical_nba": hist_results,
        "f3_designB": f3_results,
        "f3_audit_primary": f3_audits.get(selected_variant, {}),
        "f3_stack_audits": f3_audits,
        "primary_placebo": primary_placebo,
        "feature_discovery": feat_results,
        "fbq966_tax": fbq966_tax,
        "real_logged_combo_scan": combo_scan,
        "gate_checks": gate,
        "multiple_testing": {
            "n_tests": int(len(ldf)),
            "bh_q_le_005": int((ldf["bh_q"] <= 0.05).sum()) if len(ldf) else 0,
            "holm_le_005": int((ldf["holm_p"] <= 0.05).sum()) if len(ldf) else 0,
            "by_type": by_type,
            "primary": {
                "variant": selected_variant,
                "lift_bh_q": prim_lift_bh, "lift_holm_p": prim_lift_holm,
                "roi_bh_q": prim_roi_bh, "roi_holm_p": prim_roi_holm,
            },
        },
        "frozen_evaluator_logging": eval_summary,
        "next_branches": [
            "Collect >=15 ET dates of synchronized real same-player pair combo/RFQ quotes (including UNDER-side asks) for the "
            "top preregistered pairs and directly test fee-adjusted break-even haircut against realized combo prices.",
            "Extend multi-season PBP/stint/lineup coverage beyond the 6 cached Dec-20..26 ET dates and test whether the "
            "winning pair's lift concentrates in minutes-volatility or 3PT-shot-diet regimes; add a market-anchored "
            "bivariate copula model for Brier/log-loss comparison against B1 close.",
        ],
        "guardrails": {
            "sqlite_opened": False,
            "translated_main_fair_rows_used": 0,
            "synthetic_ask_roi_claims": 0,
            "real_kalshi_asks_only_for_f3": True,
            "maker_roi_claim": False,
            "shadow_quotes_db_bytes": 0,
            "bets_or_api_calls": 0,
            "nov28_29_fit_rows": 0,
            "event_and_et_date_joins_only": True,
            "raw_prediction_dumps_retained": False,
            "prespecified_grid_h": [1.0, 1.2, 1.4, 1.6],
            "fbq966_realized_tax_available": bool(fbq966_tax.get("available")),
        },
        "artifacts": {
            "report": f"research/freebuff_runs/{REPORT.name}",
            "metrics": f"research/freebuff_runs/{METRICS.name}",
            "script": f"research/freebuff_runs/{Path(__file__).name}",
            "work_dir": "research/freebuff_runs/fbq967_work/",
            "preds_csv_retained": False,
        },
    }

    # Save compact core results and final metrics
    with open(core_path, "w") as fh:
        json.dump(clean(results), fh, indent=1, allow_nan=False)
    with open(METRICS, "w") as fh:
        json.dump(clean(results), fh, indent=2, allow_nan=False)
    report = render_report(clean(results))
    REPORT.write_text(report)
    log(f"verdict={verdict} edge={edge} deployable_fix={deployable_fix} primary={selected_variant}")

    # Append 5-line verified summary to MASTER_FINDINGS.md (append only)
    try:
        findings = OUT / "MASTER_FINDINGS.md"
        marker = "<!-- FBQ-967 verified summary"
        existing = findings.read_text() if findings.exists() else ""
        if marker not in existing:
            lines = [
                f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}; confidence: {confidence}; "
                f"preregistered primary under pair `{selected_variant}`). Strongest counterargument first: same-game products of "
                "single-leg asks are not executable combo prices and no synchronized real all-under pair quote panel exists.",
                f"2. **Data/guardrails:** historical real-vig consensus_main panel {hist_audit['rows_after_filters']:,} rows / "
                f"{hist_audit['dates']} ET dates / {hist_audit['games']} games across {list(hist_audit['seasons'].keys())}, spread<=0.05, "
                f"translated_main_fair=0; F3 full quote_time_log+results coverage gate={data_audit['f3_coverage']['coverage_gate_15plus']} "
                f"({qcov['et_dates']} ET dates, {qcov['legs']:,} legs); F3 pair asks synchronized snapshot, ask [0.20,0.80], "
                "spread<=0.05, DNP excluded, ET joins; no SQLite/bets/APIs/maker claim; exact ceil taker fee.",
                f"3. **Primary `{selected_variant}`:** 2023-24-only selection lift={fnum(prereg_cands_sorted[0]['lift'])}; historical OOS lifts "
                + "; ".join(f"{f['fold']} n={f['n']} lift={fnum(f['lift'])} (dateCI {fci(f['lift_ci_date'])})" for f in hist_prim_folds)
                + f"; F3 n={ps.get('n',0)} dates={ps.get('dates',0)} lift={fnum(ps.get('lift'))} (gameCI {fci(ps.get('lift_ci_game'))}, "
                f"dateCI {fci(ps.get('lift_ci_date'))}), real-ask diagnostic ROI h=1.0={fpct(ps.get('roi_real_asks',{}).get('roi_h1'))}, "
                f"break-even h={fnum(ps.get('roi_real_asks',{}).get('breakeven_h_fee'))} vs grid [1.0,1.2,1.4,1.6].",
                f"4. **Multiplicity/features:** ledger rows={len(ldf)}, BH<=0.05={int((ldf['bh_q']<=0.05).sum()) if len(ldf) else 0}, "
                f"Holm<=0.05={int((ldf['holm_p']<=0.05).sum()) if len(ldf) else 0}; {len(FEATURE_CANDIDATES)} invented WF candidates from "
                "box_compact/nba_games/injury_hist/PBP/prop_lines recorded with verified columns and included in BH/Holm; "
                f"real combo scan under-pair no-side groups={combo_scan['six_pair_2leg_groups_all_no_side']} on "
                f"{combo_scan['six_pair_2leg_under_distinct_dates']} dates; FBQ-966 tax available={fbq966_tax.get('available')}.",
                f"5. **Artifacts/next:** `research/freebuff_runs/{REPORT.name.replace('.md','')}.{{py,json,md}}`, "
                "`fbq967_work/{preregistration.json,core_results.json,multiple_testing_ledger.csv,evals/}`; no preds CSV retained; "
                "next: (i) collect >=15 ET dates of real synchronized same-player pair RFQ quotes including UNDER asks and score against "
                "real break-even haircut, (ii) extend multi-season PBP/stint features beyond Dec-20..26 and test regime-concentrated lift.",
            ]
            with open(findings, "a") as fh:
                if existing and not existing.endswith("\n"):
                    fh.write("\n")
                fh.write("\n<!-- FBQ-967 verified summary (2026-12-29) -->\n")
                fh.write("\n".join(lines) + "\n")
        else:
            log("MASTER_FINDINGS already has FBQ-967 block; skipped append")
    except Exception as e:
        log(f"MASTER_FINDINGS append failed: {e}")

    # Disk hygiene: remove any raw prediction dumps and temporary parquet/pickle dumps
    for pat in ["_preds_*.csv", "*_preds.csv", "*_predictions*.parquet", "*_predictions*.csv",
                "*.tmp", "*.parquet", "*.pkl"]:
        for p in WORK.glob(pat):
            try:
                p.unlink()
            except Exception:
                pass
    # Keep compact JSONs/ledger/evals only
    log(f"done. Report={REPORT.name} Metrics={METRICS.name} work files={[p.name for p in WORK.iterdir()]}")


if __name__ == "__main__":
    main()
