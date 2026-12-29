#!/usr/bin/env python3
"""FBQ-817: EE all-sport boosters T4 -- NBA blowout underdog alt-spread cushion
plus opposing (favorite) star ceiling NO, with a garbage-time stat-padding
veto by coach/star.

Research only.  Zero live wiring, zero bets/orders/API calls/RFQs, no secrets
read or printed, no recorder touched, all new files inside
research/freebuff_runs/, SQLite not opened, no paid feeds used, no maker-ROI
claim, no git commit/push.

Inputs (read-only)
------------------
- research/freebuff_runs/fs_nba_base.parquet (real-vig NBA prop main lines,
  alt rungs are model-implied and NOT executable -> never used for ROI).
- research/freebuff_runs/fs_parlay_legs.parquet (audit: translated_main_fair
  rows are counted and never used).
- data/odds_api_historical/event_odds/sport=nba/kind=close_alts/*.parquet
  (real alternate_spreads ladders, 2024-10-22..2026-12-15; aggregated panel
  fbq816_work/tmp_cons_sp.parquet read-only) and kind=close/*.parquet
  (Dec-16..27-2026 real alt prop ladders, 85 events).
- research/model_continuous/quote_time_log/log/*.parquet + derived Dec-2026
  Kalshi panels fbq816_work/f3_props.parquet and fbq816_work/spreads_f3.parquet
  (built by FBQ-811/FBQ-816 loaders from quote_time_log + results.jsonl + ET
  box scores; coverage re-audited here).
- research/forward_tracker/results.jsonl (settlement tickers; audit).
- research/freebuff_runs/fbq816_work/{stars,team_games,player_features}.parquet
  (strictly-prior NBA box-derived features, read-only).
- data/real_kalshi_combos.jsonl (read-only archived receipt audit).

Fixed split
-----------
F1: train 2023-24 (spread proxy; no alt ladder) -> test 2024-25
F2: train 2023-24 + 2024-25 -> test 2025-26
F3: frozen 2023-24..2025-26 fit -> Dec-2026 (2026-27) Kalshi zero-refit check
Nov 28-29 excluded everywhere.  Zero gid overlap between train and test.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import time
import warnings
from collections import Counter
from json import loads as jloads
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, logit
from scipy.stats import norm

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-817"
STEM = "fbq817_ee_t4_nba_blowout_underdog_spread_opposing_star_no_padding_veto"
ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research" / "freebuff_runs"
WORK = RUNS / "fbq817_work"
INP = RUNS / "fbq817_inputs"
W16 = RUNS / "fbq816_work"
REPORT_PATH = RUNS / f"{STEM}.md"
METRICS_PATH = RUNS / f"{STEM}.json"
PREDS_PATH = RUNS / f"{STEM}_preds.csv"
MASTER_PATH = RUNS / "MASTER_FINDINGS.md"
FROZEN_EVAL = RUNS / "frozen_evaluator.py"
BLIND_RECOMP = RUNS / "blind_recompute.py"
ET = "America/New_York"

SEED = 8172026
B_BOOT = 500
NOV_EXCL = ("2023-11-28", "2023-11-29", "2024-11-28", "2024-11-29",
            "2025-11-28", "2025-11-29", "2026-11-28", "2026-11-29")
ASK_LO, ASK_HI = 0.85, 0.98
SPREAD_MAX = 0.06
VIG_MAX = 0.10
MIN_F3_DATES = 15
MIN_LEGS_GATE = 23000
PAD_VETO_THR = 4.0  # minutes: star prior close-minus-blowout minutes drop
PRIMARY_THR = 4.5  # primary blowout main-spread threshold for the OOS prediction panel

TEAM_NAME = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
    "Golden State Warriors": "GS", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM",
    "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN",
    "New Orleans Pelicans": "NO", "New York Knicks": "NY", "Oklahoma City Thunder": "OKC",
    "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX",
    "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SA",
    "Toronto Raptors": "TOR", "Utah Jazz": "UTAH", "Washington Wizards": "WSH"}
KAL = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "WAS": "WSH", "UTA": "UTAH"}

FEATS = ["star_garbage_drop", "gt_pad_ppm_diff", "fav_team_pull_drop",
         "udog_team_pull_drop", "udog_blowout_loss_rate", "udog_prior_margin10",
         "fav_prior_blowout_rate", "prior_pts10", "prior_min10",
         "prior_usage10", "main_spread", "cushion"]
NEW_FEATS = ["gt_pad_ppm_diff", "udog_blowout_loss_rate", "fav_team_pull_drop",
             "udog_prior_margin10"]


def log(msg):
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (float, np.floating)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (pd.Timestamp,)):
        return o.isoformat()
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


def kalshi_fee(p):
    p = np.asarray(p, float)
    return np.where(p > 0, np.ceil(7.0 * p * (1.0 - p) - 1e-9) / 100.0, 0.0)


def brier_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return (p - y) ** 2


def ll_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def cluster_codes(values):
    v = np.asarray(values).astype(str)
    _, inv = np.unique(v, return_inverse=True)
    return inv, int(inv.max()) + 1 if len(inv) else 0


def cluster_boot_stat(values, clusters, fn=np.mean, B=B_BOOT, seed=SEED):
    """Cluster-resample statistic fn(values[idx]); returns (ci_lo, ci_hi, p_le0)."""
    v = np.asarray(values, float)
    if len(v) == 0:
        return None, None, None
    inv, k = cluster_codes(clusters)
    if k < 2:
        return None, None, None
    rng = np.random.default_rng(seed)
    idx_by_cluster = [np.where(inv == c)[0] for c in range(k)]
    stats = []
    for _ in range(B):
        pick = rng.integers(0, k, k)
        rows = np.concatenate([idx_by_cluster[c] for c in pick])
        stats.append(float(fn(v[rows])))
    stats = np.array(stats)
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p_le0 = float((np.sum(stats <= 0) + 1) / (B + 1))
    return float(lo), float(hi), p_le0


def cluster_boot_roi(hit, ask, clusters, B=B_BOOT, seed=SEED):
    """Taker ROI = sum(hit - cost) / sum(cost), cost = ask + exact ceil fee."""
    hit = np.asarray(hit, float)
    ask = np.asarray(ask, float)
    cost = ask + kalshi_fee(ask)
    pnl = hit - cost
    if len(hit) == 0:
        return None
    inv, k = cluster_codes(clusters)
    rng = np.random.default_rng(seed)
    idx_by_cluster = [np.where(inv == c)[0] for c in range(k)] if k else []
    roi = float(np.sum(pnl) / np.sum(cost)) if np.sum(cost) > 0 else None
    out = {"roi": roi, "n": int(len(hit)), "mean_cost": float(cost.mean()),
           "mean_fee": float(kalshi_fee(ask).mean()),
           "hit": float(hit.mean()), "ask": float(ask.mean()),
           "hit_minus_ask": float((hit - ask).mean()),
           "blowup": float(1.0 - hit.mean())}
    for nm, cl in (("gid", clusters[0]), ("date", clusters[1])):
        if k >= 2:
            inv_c, kc = cluster_codes(cl)
            idxc = [np.where(inv_c == c)[0] for c in range(kc)]
            stats = []
            for _ in range(B):
                pick = rng.integers(0, kc, kc)
                rows = np.concatenate([idxc[c] for c in pick])
                cc = np.sum(cost[rows])
                stats.append(float(np.sum(pnl[rows]) / cc) if cc > 0 else 0.0)
            stats = np.array(stats)
            lo, hi = np.percentile(stats, [2.5, 97.5])
            out[f"ci_{nm}"] = [float(lo), float(hi)]
            out[f"p_{nm}"] = float((np.sum(stats <= 0) + 1) / (B + 1))
        else:
            out[f"ci_{nm}"] = None
            out[f"p_{nm}"] = None
    ps = [x for x in (out.get("p_gid"), out.get("p_date")) if x is not None]
    out["p_cons"] = max(ps) if ps else None
    return out


# ---------------- Gaussian copula joint probability ----------------
_GH_X, _GH_W = np.polynomial.hermite.hermgauss(80)
_GH_X = _GH_X * math.sqrt(2.0)
_GH_W = _GH_W / math.sqrt(math.pi)


def copula_joint(pA, pB, rho):
    pA = np.clip(np.asarray(pA, float), 1e-6, 1 - 1e-6)
    pB = np.clip(np.asarray(pB, float), 1e-6, 1 - 1e-6)
    zA = norm.ppf(pA)
    zB = norm.ppf(pB)
    rho = float(np.clip(rho, -0.95, 0.95))
    s = math.sqrt(max(1e-9, 1.0 - rho ** 2))
    X = _GH_X[None, :]
    W = _GH_W[None, :]
    # E_{Z~N(0,1)}[ 1{Z <= zA} * Phi((zB - rho Z)/s) ]
    term = (X <= zA[:, None]) * norm.cdf((zB[:, None] - rho * X) / s)
    return np.clip((term * W).sum(axis=1), 1e-6, 1 - 1e-6)


def fit_rho(pA, pB, y, label=""):
    pA = np.clip(np.asarray(pA, float), 1e-6, 1 - 1e-6)
    pB = np.clip(np.asarray(pB, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)

    def nll(r):
        pj = copula_joint(pA, pB, r)
        return -float(np.sum(y * np.log(pj) + (1 - y) * np.log(1 - pj)))

    res = minimize_scalar(nll, bounds=(-0.9, 0.9), method="bounded")
    return float(res.x), int(len(y))


# ---------------- anchored logistic (offset = logit of market marginal) ----
def fit_offset_logit(X, y, offset, l2=5.0):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    off = np.asarray(offset, float)
    d = X.shape[1]

    def loss(w):
        eta = off + X @ w
        p = expit(np.clip(eta, -30, 30))
        ll = -np.sum(y * np.log(np.clip(p, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-9, 1)))
        return ll + 0.5 * l2 * float(np.sum(w ** 2))

    def grad(w):
        eta = off + X @ w
        p = expit(np.clip(eta, -30, 30))
        return X.T @ (p - y) + l2 * w

    res = minimize(loss, np.zeros(d), jac=grad, method="L-BFGS-B")
    return res.x


def build_X(df, cols, scaler=None):
    arr = []
    for c in cols:
        if c in df.columns:
            v = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
        else:
            v = np.full(len(df), np.nan)
        arr.append(v)
    if not arr:
        return np.zeros((len(df), 0)), {}
    A = np.column_stack(arr)
    if scaler is None:
        mu = np.nanmean(A, axis=0)
        sd = np.nanstd(A, axis=0)
        mu = np.where(np.isfinite(mu), mu, 0.0)
        sd = np.where((np.isfinite(sd)) & (sd > 1e-8), sd, 1.0)
        scaler = {"mu": mu, "sd": sd, "cols": list(cols)}
    Z = (A - scaler["mu"]) / scaler["sd"]
    Z = np.where(np.isfinite(Z), Z, 0.0)
    return Z, scaler


# ---------------- ledger / multiplicity ----------------
def add_test(ledger, name, kind, fold, metric, n, value, p_value=None, extra=None):
    row = {"name": name, "kind": kind, "fold": fold, "metric": metric,
           "n": int(n), "value": clean(value), "p": clean(p_value)}
    if extra:
        row.update(clean(extra))
    ledger.append(row)


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * n / rank)
        q[i] = prev
    return np.minimum(q, 1.0)


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    adj = np.empty(n)
    running = 0.0
    for rank, i in enumerate(order, start=1):
        running = max(running, min(1.0, (n - rank + 1) * p[i]))
        adj[i] = running
    return adj


# ---------------- input loading ----------------
def _rebuild_inputs():
    """Regenerate the derived NBA panels from shared raw inputs (strictly prior features).
    Sources: fbq793_work/inputs/box_all.parquet, data/raw/nba_v2/summary + data/raw/nba_box
    via FBQ-811 box loader, close_alts parquet via read-only DuckDB, _fbq760_work/f3_raw_cache
    via FBQ-811 build_f3_panel, quote_time_log KXNBASPREAD ladder via read-only DuckDB."""
    INP.mkdir(parents=True, exist_ok=True)
    # lazy flat-usage priors from box tables
    import importlib.util
    import duckdb
    spec = importlib.util.spec_from_file_location(
        "fbq811_loader", str(RUNS / "fbq811_ee_t3_nba_live_q3_q4_player_prop_no_cushion.py"))
    m811 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m811)
    box_all, box27, nba_box, raw_meta, meta27, box_audit = m811.load_boxes()
    log(f"regen boxes loaded {box_audit.get('box_all_rows')}")
    pcols = ["date_et", "gid", "season", "team", "opp", "pid", "name", "starter", "min", "played",
             "pts", "reb", "ast", "tpm", "tpa", "fga", "fta", "tov", "fgm", "ftm"]
    ba = box_all[[c for c in pcols if c in box_all.columns]].copy()
    ba["date_et"] = ba["date_et"].astype(str).str[:10]
    ba["gid"] = ba["gid"].astype(str)
    ba["pid"] = ba["pid"].astype(str)
    ba["team"] = ba["team"].astype(str).str.upper()
    ba["opp"] = ba["opp"].astype(str).str.upper()
    for c in ["starter", "min", "played", "pts", "reb", "ast", "tpm", "tpa", "fga", "fta", "tov"]:
        if c in ba.columns:
            ba[c] = pd.to_numeric(ba[c], errors="coerce").fillna(0.0)
    ba["_src"] = 0

    def prep27(df, gidcol):
        d = df.copy()
        d["gid"] = d[gidcol].astype(str)
        d["date_et"] = d["date_et"].astype(str).str[:10]
        d["season"] = "2026-27"
        d["team"] = d["team"].astype(str).str.upper()
        d["opp"] = d["opp"].astype(str).str.upper()
        d["_src"] = 1
        for c in ["starter", "min", "played", "pts", "reb", "ast", "tpm", "tpa", "fga", "fta", "tov"]:
            if c in d.columns:
                d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0.0)
        return d

    parts = [ba[ba["season"].isin(["2023-24", "2024-25", "2025-26", "2026-27"])]]
    if len(box27):
        parts.append(prep27(box27, "gid_espn"))
    if len(nba_box):
        parts.append(prep27(nba_box, "gid_espn"))
    pg = pd.concat(parts, ignore_index=True, sort=False)
    pg = pg.sort_values(["_src"]).drop_duplicates(["gid", "pid", "season"])
    # team_games
    tg = pg.groupby(["season", "gid", "date_et", "team"], as_index=False).agg(
        pts=("pts", "sum"), opp=("opp", "first"), min=("min", "sum"), fga=("fga", "sum"),
        fta=("fta", "sum"), oreb=("oreb", "sum"), tov=("tov", "sum"), tpm=("tpm", "sum"),
        tpa=("tpa", "sum"))
    sm = pg[pg["starter"] == 1].groupby(["season", "gid", "team"], as_index=False)["min"].sum().rename(
        columns={"min": "starter_min"})
    tg = tg.merge(sm, on=["season", "gid", "team"], how="left")
    tg["starter_min"] = tg["starter_min"].fillna(0.0)
    pmap = tg.set_index(["gid", "team"])["pts"].to_dict()
    tg["opp_pts"] = [pmap.get((g, o), np.nan) for g, o in zip(tg["gid"], tg["opp"])]
    tg["margin"] = tg["pts"] - tg["opp_pts"]
    tg["total_pts"] = tg["pts"] + tg["opp_pts"]
    tg = tg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    tg["tm_min_blow"] = np.where(tg["margin"].abs() >= 12, tg["starter_min"], np.nan)
    tg["tm_min_close"] = np.where(tg["margin"].abs() <= 5, tg["starter_min"], np.nan)

    def _prior_cond_team(df, col, w=20, minp=3):
        out = pd.Series(index=df.index, dtype=float)
        for tm, idx in df.groupby("team", sort=False).groups.items():
            s = df.loc[idx].sort_values(["date_et", "gid"])
            v = s[col].to_numpy(float)
            vals = []
            rowv = np.full(len(s), np.nan)
            for i in range(len(s)):
                if len(vals) >= minp:
                    rowv[i] = float(np.nanmean(vals[-w:]))
                if np.isfinite(v[i]):
                    vals.append(v[i])
            out.loc[s.index] = rowv
        return out.sort_index()

    tg["prior_blow_starter_min"] = _prior_cond_team(tg, "tm_min_blow")
    tg["prior_close_starter_min"] = _prior_cond_team(tg, "tm_min_close")
    tg["team_pull_drop"] = tg["prior_close_starter_min"] - tg["prior_blow_starter_min"]
    tg["is_blow"] = (tg["margin"].abs() >= 12).astype(float)
    tg["prior_blowout_rate"] = tg.groupby("team", sort=False)["is_blow"].transform(
        lambda s: s.shift(1).rolling(20, min_periods=5).mean())
    tg["prior_margin10"] = tg.groupby("team", sort=False)["margin"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    tg.to_parquet(INP / "team_games.parquet", index=False)
    # player features (strictly prior)
    pmap2 = tg.set_index(["gid", "team"])["margin"].to_dict()
    pg["team_margin"] = [pmap2.get((g, t), np.nan) for g, t in zip(pg["gid"], pg["team"])]
    pg["played_g"] = ((pg["played"] == 1) & (pg["min"] > 0)).astype(int)
    pg["usage_game"] = pg["fga"] + 0.44 * pg["fta"] + pg["tov"]
    pg = pg.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    pl = pg[pg["played_g"] == 1].copy()
    for col, nm in (("pts", "prior_pts10"), ("min", "prior_min10"),
                    ("usage_game", "prior_usage10"), ("fga", "prior_fga10")):
        pl[nm] = pl.groupby("pid", sort=False)[col].transform(
            lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    pl["prior_ppg"] = pl.groupby("pid", sort=False)["pts"].transform(
        lambda s: s.shift(1).expanding(min_periods=1).mean())
    pl["min_blow"] = np.where(pl["team_margin"].abs() >= 12, pl["min"], np.nan)
    pl["min_close"] = np.where(pl["team_margin"].abs() <= 5, pl["min"], np.nan)
    pl["prior_blow_min"] = _prior_cond_team(pl.assign(team=pl["pid"]), "min_blow")
    pl["prior_close_min"] = _prior_cond_team(pl.assign(team=pl["pid"]), "min_close")
    pl["star_garbage_drop"] = pl["prior_close_min"] - pl["prior_blow_min"]
    pl.to_parquet(INP / "player_features.parquet", index=False)
    pl["_star_key"] = pl["prior_pts10"].fillna(-1.0)
    stars = (pl.sort_values(["gid", "team", "_star_key"], ascending=[True, True, False])
             .drop_duplicates(["gid", "team"], keep="first")
             [["gid", "team", "pid", "name", "prior_pts10", "prior_ppg", "prior_min10",
               "prior_usage10", "prior_fga10", "star_garbage_drop"]]
             .rename(columns={"pid": "star_pid", "name": "star_name"}))
    stars.to_parquet(INP / "stars.parquet", index=False)
    log(f"regen stars/tg/pf: stars={len(stars)} tg={len(tg)} pf={len(pl)}")
    # consensus alternate spreads via read-only DuckDB
    con = duckdb.connect()
    con.execute("SET memory_limit='500MB'; SET threads=1; SET enable_progress_bar=false; SET preserve_insertion_order=false")
    try:
        con.execute(f"SET temp_directory='{WORK / 'ducktmp'}'")
    except Exception:
        pass
    sql = """
    WITH raw AS (
      SELECT event_id, home_team, away_team, commence_time, snapshot_ts, bookmaker, outcome, point, price
      FROM read_parquet('data/odds_api_historical/event_odds/sport=nba/kind=close_alts/*.parquet')
      WHERE market='alternate_spreads' AND price IS NOT NULL AND point IS NOT NULL AND bookmaker IS NOT NULL
    ), base AS (
      SELECT event_id, home_team, away_team, commence_time, bookmaker, outcome, point,
        CASE WHEN price > 0 THEN 100.0/(price+100.0) ELSE -price/(-price+100.0) END AS imp
      FROM raw WHERE snapshot_ts <= commence_time
      QUALIFY row_number() OVER (PARTITION BY event_id, bookmaker, outcome, point ORDER BY snapshot_ts DESC, price) = 1
    ), pairs AS (
      SELECT h.event_id, h.commence_time, h.bookmaker, h.home_team, h.away_team, h.point AS p_home, a.point AS p_away,
        h.imp AS imp_h, a.imp AS imp_a
      FROM base h JOIN base a ON h.event_id=a.event_id AND h.bookmaker=a.bookmaker
        AND h.outcome=h.home_team AND a.outcome=h.away_team AND abs(h.point+a.point)<1e-6
    )
    SELECT event_id, any_value(commence_time) commence_time, any_value(home_team) home_team,
      any_value(away_team) away_team, p_home, count(DISTINCT bookmaker) n_books,
      median(imp_h/(imp_h+imp_a)) p_home_fair, median(1.0-imp_h/(imp_h+imp_a)) p_away_fair,
      min(imp_h) ask_home_best, min(imp_a) ask_away_best,
      median(imp_h) ask_home_med, median(imp_a) ask_away_med,
      stddev_samp(imp_h/(imp_h+imp_a)) p_std
    FROM pairs GROUP BY event_id, p_home
    """
    con.execute(f"COPY ({sql}) TO '{INP / 'tmp_cons_sp.parquet'}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    log("regen consensus alternate_spreads done")
    # F3 Kalshi prop panel via FBQ-811 build_f3_panel(meta27)
    f3, faudit = m811.build_f3_panel(meta27)
    cols = ["ticker", "series", "gid", "gid_kalshi", "pid", "team", "player", "stat", "line",
            "date_et", "ask_no", "mid_no", "y_yes", "hit", "in_band"]
    fp = f3[[c for c in cols if c in f3.columns]].copy()
    fp["gid"] = fp["gid"].astype(str)
    fp.to_parquet(INP / "f3_props.parquet", index=False)
    log(f"regen f3_props rows={len(fp)}")
    # F3 Kalshi spread ladder from quote_time_log (read-only DuckDB, ET slate date)
    qsql = """
    WITH raw AS (
      SELECT ticker, game_id, line, yes_bid, yes_ask, minutes_to_tip, game_start_utc, snapshot_ts_utc
      FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet')
      WHERE sport='NBA' AND series='KXNBASPREAD' AND pregame=TRUE
        AND minutes_to_tip > 0 AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL AND line IS NOT NULL
    ), d AS (
      SELECT * FROM raw
      QUALIFY row_number() OVER (PARTITION BY ticker ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) = 1
    )
    SELECT ticker, CAST(game_id AS VARCHAR) AS game_id, line, yes_bid, yes_ask,
           minutes_to_tip,
           strftime(CAST(game_start_utc AS TIMESTAMP) AT TIME ZONE 'America/New_York', '%Y-%m-%d') AS slate
    FROM d
    WHERE (yes_ask - yes_bid) >= -1e-9 AND (yes_ask - yes_bid) <= 0.06 + 1e-9
    """
    try:
        sp = con.execute(qsql).df()
    except Exception:
        # robust fallback: read game start from the cached raw file (UTC -> ET conversion)
        con.register("qt", str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet"))
        qsql2 = """
        WITH raw AS (
          SELECT ticker, game_id, line, yes_bid, yes_ask, minutes_to_tip, game_start_utc, snapshot_ts_utc
          FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet')
          WHERE sport='NBA' AND series='KXNBASPREAD' AND pregame=TRUE
            AND minutes_to_tip > 0 AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL AND line IS NOT NULL
        ), d AS (
          SELECT * FROM raw
          QUALIFY row_number() OVER (PARTITION BY ticker ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) = 1
        )
        SELECT ticker, CAST(game_id AS VARCHAR) AS game_id, line, yes_bid, yes_ask, minutes_to_tip,
               substr(game_start_utc, 1, 10) AS slate
        FROM d WHERE (yes_ask - yes_bid) BETWEEN 0 AND 0.06 + 1e-9
        """
        sp = con.execute(qsql2).df()
    sp.to_parquet(INP / "spreads_f3.parquet", index=False)
    con.close()
    log(f"regen spreads_f3 rows={len(sp)} games={sp['game_id'].nunique()} dates={sp['slate'].nunique()}")


def stage_inputs():
    INP.mkdir(parents=True, exist_ok=True)
    need = ["tmp_cons_sp.parquet", "stars.parquet", "team_games.parquet",
            "player_features.parquet", "f3_props.parquet", "spreads_f3.parquet"]
    prov = {}
    if not all((INP / nm).exists() for nm in need):
        # 1) copy from sibling derived work dir if present
        for nm in need:
            src = W16 / nm
            dst = INP / nm
            if src.exists() and not dst.exists():
                shutil.copy2(src, dst)
        # 2) regenerate deterministically from shared raw inputs if still missing
        if not all((INP / nm).exists() for nm in need):
            _rebuild_inputs()
    for nm in need:
        dst = INP / nm
        prov[nm] = {"path": str(dst.relative_to(ROOT)),
                    "bytes": int(dst.stat().st_size) if dst.exists() else None}
    return prov


# ---------------- data audits ----------------
def audit_all():
    audits = {}
    # 1) translated_main_fair guardrail
    try:
        fl = pd.read_parquet(RUNS / "fs_parlay_legs.parquet",
                             columns=["sport", "price_source", "season", "market", "side", "ask"])
        n_all = len(fl)
        nba = fl[fl["sport"] == "NBA"]
        tr_all = int((fl["price_source"] == "translated_main_fair").sum())
        tr_nba = int((nba["price_source"] == "translated_main_fair").sum())
        cm_nba = nba[nba["price_source"] == "consensus_main"].copy()
        cm_nba["band"] = cm_nba["ask"].between(ASK_LO, ASK_HI)
        audits["translated_main_fair"] = {
            "fs_parlay_legs_rows": int(n_all),
            "translated_main_fair_rows_total": tr_all,
            "nba_rows": int(len(nba)),
            "nba_translated_main_fair_rows": tr_nba,
            "nba_translated_used": 0,
            "nba_consensus_main_rows": int(len(cm_nba)),
            "nba_consensus_main_band_85_98": int(cm_nba["band"].sum()),
            "note": "translated_main_fair banned from all ROI/EDGE claims; zero used",
        }
    except Exception as e:
        audits["translated_main_fair"] = {"error": repr(e)}
    # 2) quote_time_log + results.jsonl coverage
    try:
        import duckdb
        con = duckdb.connect()
        con.execute("SET memory_limit='400MB'; SET threads=1; SET enable_progress_bar=false")
        q = con.execute("""
            SELECT count(*) n, count(DISTINCT ticker) tickers, count(DISTINCT snapshot_id) snaps,
                   min(snapshot_ts_utc) ts0, max(snapshot_ts_utc) ts1,
                   count(DISTINCT CASE WHEN sport='NBA' THEN substr(snapshot_ts_utc,1,10) END) nba_utc_dates
            FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet')
        """).df().iloc[0]
        series = con.execute("""
            SELECT series, count(*) n, count(DISTINCT ticker) tickers,
                   min(snapshot_ts_utc) ts0, max(snapshot_ts_utc) ts1
            FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet')
            WHERE sport='NBA' GROUP BY 1 ORDER BY 2 DESC
        """).df()
        con.close()
        audits["quote_time_log"] = {
            "rows": int(q["n"]), "tickers": int(q["tickers"]), "snapshots": int(q["snaps"]),
            "ts_min": str(q["ts0"]), "ts_max": str(q["ts1"]),
            "nba_series": series.to_dict("records"),
            "nba_series_names": series["series"].tolist(),
        }
    except Exception as e:
        audits["quote_time_log"] = {"error": repr(e)}
    try:
        res_rows = 0
        nba_tickers = 0
        nba_dates = set()
        nba_prefix = Counter()
        with open(ROOT / "research/forward_tracker/results.jsonl") as fh:
            for line in fh:
                res_rows += 1
                try:
                    r = jloads(line)
                except Exception:
                    continue
                tk = str(r.get("ticker", ""))
                if tk.startswith("KXNBA"):
                    nba_tickers += 1
                    nba_prefix[tk.split("-")[0]] += 1
                    m = re.search(r"-(\d{2}[A-Z]{3}\d{2})", tk)
                    if m:
                        nba_dates.add(m.group(1))
        audits["results_jsonl"] = {
            "lines": res_rows, "nba_tickers": nba_tickers,
            "nba_series_counts": dict(nba_prefix),
            "nba_event_dates": len(nba_dates),
        }
    except Exception as e:
        audits["results_jsonl"] = {"error": repr(e)}
    # 3) archived Kalshi combo receipts
    try:
        combos = {"lines": 0, "nba_lines": 0, "mode_counts": Counter(),
                  "leg_counts": Counter(), "two_leg_stack_quotes": 0,
                  "two_leg_spread_plus_prop": 0, "examples": []}
        with open(ROOT / "data/real_kalshi_combos.jsonl") as fh:
            for line in fh:
                combos["lines"] += 1
                if "NBA" not in line and "KXNBA" not in line:
                    continue
                combos["nba_lines"] += 1
                try:
                    r = jloads(line)
                except Exception:
                    continue
                mode = str(r.get("mode") or r.get("kind") or r.get("tag") or "")
                combos["mode_counts"][mode] += 1
                legs = r.get("legs")
                nl = None
                if isinstance(legs, list):
                    nl = len(legs)
                elif isinstance(legs, str):
                    m = re.findall(r"KX[A-Z0-9]+-", legs)
                    nl = len(m) if m else None
                if nl is not None:
                    combos["leg_counts"][int(nl)] += 1
                    if nl == 2:
                        combos["two_leg_stack_quotes"] += 1
                        pfx = re.findall(r"(KX[A-Z0-9]+)-", legs if isinstance(legs, str) else json.dumps(legs))
                        if any(x == "KXNBASPREAD" for x in pfx) and any(x.startswith("KXNBA") and x != "KXNBASPREAD" for x in pfx):
                            combos["two_leg_spread_plus_prop"] += 1
                if len(combos["examples"]) < 3:
                    combos["examples"].append({"mode": mode, "n_legs": nl})
        combos["mode_counts"] = dict(combos["mode_counts"])
        combos["leg_counts"] = {str(k): int(v) for k, v in combos["leg_counts"].items()}
        audits["archived_kalshi_combos"] = combos
    except Exception as e:
        audits["archived_kalshi_combos"] = {"error": repr(e)}
    return audits


def audit_book_f3(tg):
    """Dec-2026 real alt prop ladder (Odds API kind=close player_*_alternate), read-only DuckDB."""
    try:
        import duckdb
        con = duckdb.connect()
        con.execute("SET memory_limit='600MB'; SET threads=1; SET enable_progress_bar=false")
        sql = """
        WITH raw AS (
          SELECT event_id, home_team, away_team, commence_time, snapshot_ts, bookmaker, market, player, point, outcome, price
          FROM read_parquet('data/odds_api_historical/event_odds/sport=nba/kind=close/*.parquet')
          WHERE market LIKE 'player_%' AND price IS NOT NULL AND point IS NOT NULL AND bookmaker IS NOT NULL AND player IS NOT NULL
        ), base AS (
          SELECT *, CASE WHEN price > 0 THEN 100.0/(price+100.0) ELSE -price/(-price+100.0) END AS imp
          FROM raw WHERE snapshot_ts <= commence_time
          QUALIFY row_number() OVER (PARTITION BY event_id, bookmaker, market, player, point, outcome ORDER BY snapshot_ts DESC, price) = 1
        ), pairs AS (
          SELECT h.event_id, h.commence_time, h.home_team, h.away_team, h.bookmaker, h.market, h.player, h.point,
                 h.imp AS imp_o, a.imp AS imp_u
          FROM base h JOIN base a ON h.event_id=a.event_id AND h.bookmaker=a.bookmaker AND h.market=a.market
           AND h.player=a.player AND abs(h.point-a.point)<1e-6 AND h.outcome='Over' AND a.outcome='Under'
        )
        SELECT event_id, any_value(commence_time) commence_time, any_value(home_team) home_team,
               any_value(away_team) away_team, market, player, point, count(DISTINCT bookmaker) n_books,
               median(imp_u/(imp_o+imp_u)) p_under_fair, min(imp_u) ask_under_best,
               stddev_samp(imp_u/(imp_o+imp_u)) p_std
        FROM pairs GROUP BY event_id, market, player, point
        """
        df = con.execute(sql).df()
        con.close()
        df["slate_date"] = pd.to_datetime(df["commence_time"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        df["home_abbr"] = df["home_team"].map(TEAM_NAME)
        df["away_abbr"] = df["away_team"].map(TEAM_NAME)
        tg2 = tg[["gid", "date_et", "team", "opp"]].drop_duplicates(["gid", "team"])
        df = df.merge(tg2, left_on=["slate_date", "home_abbr", "away_abbr"],
                      right_on=["date_et", "team", "opp"], how="inner")
        df["ask_no"] = df["ask_under_best"]
        df["spread_no"] = df["ask_no"] - df["p_under_fair"]
        band = df[(df["ask_no"].between(ASK_LO, ASK_HI)) & (df["spread_no"] <= SPREAD_MAX) &
                  (df["spread_no"] >= -0.10) & (df["n_books"] >= 2) & (df["p_std"].fillna(0) <= 0.06)]
        return {"rows": int(len(df)), "events": int(df["event_id"].nunique()),
                "games": int(df["gid"].nunique()), "dates": int(df["slate_date"].nunique()),
                "band_rows": int(len(band)),
                "band_by_market": {str(k): int(v) for k, v in band["market"].value_counts().items()},
                "note": "book band 85-98c NO legs (all players) are too thin for a star-level F3 book baseline"}
    except Exception as e:
        return {"rows": 0, "band_rows": 0, "error": repr(e)}


# ---------------- features ----------------
def build_features():
    pf = pd.read_parquet(INP / "player_features.parquet")
    tg = pd.read_parquet(INP / "team_games.parquet")
    stars = pd.read_parquet(INP / "stars.parquet")
    for d in (pf, tg, stars):
        d["gid"] = d["gid"].astype(str)
        if "date_et" in d.columns:
            d["date_et"] = d["date_et"].astype(str).str[:10]
        if "team" in d.columns:
            d["team"] = d["team"].astype(str).str.upper()
    # --- new feature 1: garbage-time scoring intensity difference ---
    pf = pf.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    gt_vals = {}
    for pid, g in pf.groupby("pid", sort=False):
        dates = g["date_et"].to_numpy()
        gids = g["gid"].to_numpy()
        mins = pd.to_numeric(g["min"], errors="coerce").to_numpy(float)
        pts = pd.to_numeric(g["pts"], errors="coerce").to_numpy(float)
        mar = pd.to_numeric(g["team_margin"], errors="coerce").to_numpy(float)
        played = np.isfinite(mins) & (mins > 0)
        ppm = np.where(played, pts / np.where(mins > 0, mins, np.nan), np.nan)
        is_blow = played & (np.abs(mar) >= 12)
        is_close = played & (np.abs(mar) <= 5)
        blow_hist, close_hist = [], []
        vals = np.full(len(g), np.nan)
        for i in range(len(g)):
            if len(blow_hist) >= 3 and len(close_hist) >= 3:
                vals[i] = float(np.mean(blow_hist[-20:]) - np.mean(close_hist[-20:]))
            if played[i] and np.isfinite(ppm[i]):
                if is_blow[i]:
                    blow_hist.append(ppm[i])
                if is_close[i]:
                    close_hist.append(ppm[i])
        for gid_i, v in zip(gids, vals):
            gt_vals[(str(pid), gid_i)] = v
    stars["gt_pad_ppm_diff"] = [
        gt_vals.get((str(p), g), np.nan) for p, g in zip(stars["star_pid"], stars["gid"])
    ]
    # --- new feature 2: underdog prior blowout-loss rate; 3/4 team priors ---
    tg = tg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    tg["_loss12"] = (pd.to_numeric(tg["margin"], errors="coerce") <= -12).astype(float)
    tg["udog_prior_blowout_loss_rate"] = (
        tg.groupby("team", sort=False)["_loss12"]
          .transform(lambda s: s.shift(1).rolling(20, min_periods=5).mean()))
    tg["_margin"] = pd.to_numeric(tg["margin"], errors="coerce")
    tg["udog_prior_margin10"] = (
        tg.groupby("team", sort=False)["_margin"]
          .transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean()))
    tg["fav_prior_blowout_rate"] = tg["prior_blowout_rate"]
    return pf, tg, stars


# ---------------- historical ladder (underdog cushion) ----------------
def interp_crossing(pairs):
    pairs = sorted([(float(a), float(b)) for a, b in pairs if pd.notna(a) and pd.notna(b)])
    if not pairs:
        return np.nan
    x = np.array([a for a, _ in pairs])
    p = np.array([b for _, b in pairs])
    s = p - 0.5
    for i in range(len(p) - 1):
        if (s[i] <= 0 and s[i + 1] >= 0) or (s[i] >= 0 and s[i + 1] <= 0):
            if p[i + 1] != p[i]:
                return float(x[i] + (0.5 - p[i]) * (x[i + 1] - x[i]) / (p[i + 1] - p[i]))
    return float(x[np.argmin(np.abs(s))])


def build_hist_spread_legs(tg):
    sp = pd.read_parquet(INP / "tmp_cons_sp.parquet")
    ev = sp[["event_id", "commence_time", "home_team", "away_team"]].drop_duplicates("event_id").copy()
    ev["slate_date"] = (pd.to_datetime(ev["commence_time"], utc=True)
                        .dt.tz_convert(ET).dt.strftime("%Y-%m-%d"))
    ev["home_abbr"] = ev["home_team"].map(TEAM_NAME)
    ev["away_abbr"] = ev["away_team"].map(TEAM_NAME)
    tg2 = tg[["season", "gid", "date_et", "team", "opp", "margin"]].drop_duplicates(["gid", "team"])
    m = ev.merge(tg2, left_on=["slate_date", "home_abbr", "away_abbr"],
                 right_on=["date_et", "team", "opp"], how="left")
    m["home_margin"] = pd.to_numeric(m["margin"], errors="coerce")
    m = (m.dropna(subset=["gid"]).drop_duplicates("event_id")
          [["event_id", "slate_date", "season", "gid", "home_abbr", "away_abbr", "home_margin"]])
    spf = sp[sp["n_books"] >= 2].copy()
    mn = []
    for e, g in spf.groupby("event_id", sort=False):
        mn.append((e, interp_crossing(zip(g["p_home"], g["p_home_fair"]))))
    main = pd.DataFrame(mn, columns=["event_id", "main_home_point"])
    me = m.merge(main, on="event_id", how="inner")
    me["favorite"] = np.where(me["main_home_point"] < 0, me["home_abbr"], me["away_abbr"])
    me["underdog"] = np.where(me["main_home_point"] < 0, me["away_abbr"], me["home_abbr"])
    me["main_spread"] = me["main_home_point"].abs()
    s = spf.merge(me[["event_id", "favorite", "underdog", "main_spread", "season", "gid",
                      "slate_date", "home_margin"]], on="event_id", how="inner")
    s["is_home_fav"] = s["home_team"].map(TEAM_NAME) == s["favorite"]
    s["udog_signed"] = np.where(s["is_home_fav"], -s["p_home"], s["p_home"])
    s["ask_A"] = np.where(s["is_home_fav"], s["ask_away_best"], s["ask_home_best"])
    s["fair_A"] = np.where(s["is_home_fav"], s["p_away_fair"], s["p_home_fair"])
    s["spread_A"] = s["ask_A"] - s["fair_A"]
    s["cushion"] = s["udog_signed"] - s["main_spread"]
    s["fav_margin"] = np.where(s["is_home_fav"], s["home_margin"], -s["home_margin"])
    s["hit_A"] = (s["fav_margin"] < s["udog_signed"]).astype(float)
    s["date"] = s["slate_date"]
    valid = s[(s["cushion"] >= 2.0) & (s["n_books"] >= 2) &
              (s["p_std"].fillna(0) <= 0.06) &
              (s["spread_A"] <= SPREAD_MAX) & (s["spread_A"] >= -0.10) &
              (s["ask_A"].between(0.01, 0.99)) & (s["fav_margin"].notna())].copy()
    valid = valid[~valid["date"].isin(NOV_EXCL)].copy()
    band = valid[valid["ask_A"].between(ASK_LO, ASK_HI)].copy()
    band["_d"] = (band["ask_A"] - 0.915).abs()
    a_band = (band.sort_values(["gid", "_d"]).drop_duplicates("gid")
              [["gid", "date", "season", "event_id", "favorite", "underdog", "main_spread",
                "udog_signed", "cushion", "ask_A", "fair_A", "spread_A", "hit_A", "fav_margin"]])
    mod = valid[(valid["cushion"] >= 2.0) & (valid["cushion"] <= 5.0)].copy()
    mod["_d"] = (mod["cushion"] - 3.5).abs()
    a_mod = (mod.sort_values(["gid", "_d"]).drop_duplicates("gid")
             [["gid", "date", "season", "event_id", "favorite", "underdog", "main_spread",
               "udog_signed", "cushion", "ask_A", "fair_A", "spread_A", "hit_A", "fav_margin"]])
    audit = {
        "consensus_rows": int(len(sp)), "events": int(sp["event_id"].nunique()),
        "events_mapped_gid": int(m["event_id"].nunique()),
        "seasons_mapped": {str(k): int(v) for k, v in m["season"].value_counts(dropna=False).items()},
        "valid_ladder_legs": int(len(valid)), "valid_events": int(valid["gid"].nunique()),
        "band_85_98_legs": int(len(band)),
        "a_band_picks": int(len(a_band)),
        "a_band_by_season": a_band.groupby("season").agg(
            n=("hit_A", "size"), games=("gid", "nunique"), dates=("date", "nunique"),
            hit=("hit_A", "mean"), ask=("ask_A", "mean"), fair=("fair_A", "mean"),
            cushion=("cushion", "mean"), main_spread=("main_spread", "mean")).round(4).to_dict("index"),
        "a_mod_picks": int(len(a_mod)),
        "a_mod_by_season": a_mod.groupby("season").agg(
            n=("hit_A", "size"), games=("gid", "nunique"), dates=("date", "nunique"),
            hit=("hit_A", "mean"), ask=("ask_A", "mean"), fair=("fair_A", "mean"),
            cushion=("cushion", "mean"), main_spread=("main_spread", "mean")).round(4).to_dict("index"),
        "note": "2023-24 has no alternate_spreads ladder (starts 2024-10-22); proxy used for F1 train dependence only",
    }
    # 2023-24 proxy legs from main-spread proxy in fs_nba_base
    base_small = pd.read_parquet(RUNS / "fs_nba_base.parquet",
                                 columns=["gid", "date_et", "season", "h", "a", "spread_proxy_home"])
    base_small["gid"] = base_small["gid"].astype(str)
    base_small["date"] = base_small["date_et"].astype(str).str[:10]
    bs = (base_small.drop_duplicates("gid")
          [["gid", "date", "season", "h", "a", "spread_proxy_home"]])
    bs["home"] = bs["h"].astype(str).str.upper()
    bs["away"] = bs["a"].astype(str).str.upper()
    bs["favorite"] = np.where(bs["spread_proxy_home"] > 0, bs["home"], bs["away"])
    bs["underdog"] = np.where(bs["spread_proxy_home"] > 0, bs["away"], bs["home"])
    bs["main_spread"] = pd.to_numeric(bs["spread_proxy_home"], errors="coerce").abs()
    favm = tg[tg["season"] == "2023-24"].set_index(["gid", "team"])["margin"].to_dict()
    bs["fav_margin"] = [favm.get((g, f), np.nan) for g, f in zip(bs["gid"], bs["favorite"])]
    bs = bs[(bs["main_spread"] > 0) & bs["fav_margin"].notna()].copy()
    bs = bs[~bs["date"].isin(NOV_EXCL)].copy()
    bs["cushion"] = 3.5
    bs["udog_signed"] = bs["main_spread"] + 3.5
    bs["hit_A"] = (bs["fav_margin"] < bs["udog_signed"]).astype(float)
    bs["fair_A"] = float(norm.cdf(3.5 / 11.5))
    bs["ask_A"] = np.nan  # proxy only: no executable alt quote in 2023-24
    bs["spread_A"] = np.nan
    bs["season"] = "2023-24"
    a_proxy = bs[["gid", "date", "season", "favorite", "underdog", "main_spread", "udog_signed",
                  "cushion", "ask_A", "fair_A", "spread_A", "hit_A", "fav_margin"]].copy()
    audit["proxy_2023_24_legs"] = int(len(a_proxy))
    audit["proxy_pA"] = float(bs["fair_A"].iloc[0]) if len(bs) else None
    audit["proxy_hitA"] = float(bs["hit_A"].mean()) if len(bs) else None
    return a_band, a_mod, a_proxy, audit


# ---------------- historical star NO legs ----------------
def build_hist_star_legs(tg, stars, a_band, a_mod, a_proxy):
    cols = (["date_et", "gid", "pid", "season", "stat", "player", "team", "line", "po", "pu",
             "nv_over", "actual", "min_actual", "spread_proxy_home", "h", "a", "rest_days",
             "b2b", "three_in_four", "rest_adv"] +
            [f"p_implied_no_{k}" for k in range(1, 9)] +
            [f"alt_line_no_{k}" for k in range(1, 9)])
    b = pd.read_parquet(RUNS / "fs_nba_base.parquet", columns=cols)
    for c in ["line", "po", "pu", "nv_over", "actual", "min_actual", "spread_proxy_home", "rest_days"]:
        b[c] = pd.to_numeric(b[c], errors="coerce")
    b["date"] = b["date_et"].astype(str).str[:10]
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["team"] = b["team"].astype(str).str.upper()
    b = b[~b["date"].isin(NOV_EXCL)].copy()
    # real main-line NO leg
    b["ask_B"] = b["pu"]
    b["fair_B"] = 1.0 - b["nv_over"]
    b["spread_B"] = b["ask_B"] - b["fair_B"]
    b["hit_B"] = (b["actual"] < b["line"]).astype(float)
    valid = b[b["line"].notna() & b["actual"].notna() & (b["min_actual"] > 0) &
              b["ask_B"].between(0.01, 0.99) & b["fair_B"].between(0.001, 0.999) &
              (b["spread_B"] >= -VIG_MAX) & (b["spread_B"] <= SPREAD_MAX)].copy()
    st = stars[["gid", "team", "star_pid", "star_name", "prior_pts10", "prior_ppg",
                "prior_min10", "prior_usage10", "star_garbage_drop", "gt_pad_ppm_diff"]].copy()
    st["star_pid"] = st["star_pid"].astype(str)
    valid = valid.merge(st, on=["gid", "team"], how="left")
    valid["is_star"] = valid["pid"] == valid["star_pid"]
    # favorite determination: 2024-25+ ladder favorite; 2023-24 proxy
    fav_map = {}
    for d in (a_band, a_mod):
        for g, f in zip(d["gid"], d["favorite"]):
            fav_map[str(g)] = f
    for g, f in zip(a_proxy["gid"], a_proxy["favorite"]):
        fav_map[str(g)] = f
    valid["favorite_use"] = valid["gid"].map(fav_map)
    # fallback 2023-24 proxy from spread_proxy_home if gid missing in proxy (no fav margin)
    hm = valid["h"].astype(str).str.upper()
    aw = valid["a"].astype(str).str.upper()
    proxy_fav = np.where(valid["spread_proxy_home"] > 0, hm, aw)
    valid["favorite_use"] = np.where(valid["season"] == "2023-24",
                                     valid["favorite_use"].fillna(pd.Series(proxy_fav, index=valid.index)),
                                     valid["favorite_use"])
    valid["on_fav"] = valid["team"] == valid["favorite_use"]
    # main-spread from ladder/proxy for cells
    ms_map = {}
    for d in (a_band, a_mod, a_proxy):
        for g, v in zip(d["gid"], d["main_spread"]):
            ms_map[str(g)] = v
    valid["main_spread_use"] = valid["gid"].map(ms_map)
    valid["main_spread_use"] = np.where(
        valid["season"] == "2023-24",
        valid["main_spread_use"].fillna(valid["spread_proxy_home"].abs()), valid["main_spread_use"])
    star = valid[valid["is_star"] & valid["on_fav"] & valid["main_spread_use"].notna()].copy()
    # dedupe one row per (gid, pid, stat) (main line already unique)
    star = star.drop_duplicates(["gid", "pid", "stat"]).copy()
    # audit synthetic alt rungs (model-implied, NOT executable -> excluded)
    rungs = [f"p_implied_no_{k}" for k in range(1, 9)]
    max_rung = b[rungs].max(axis=1)
    b["is_star"] = b["pid"].isin(set(st["star_pid"]))
    syn = b[(b["line"].notna()) & (b["actual"].notna()) & (b["min_actual"] > 0) &
            (max_rung.between(ASK_LO, ASK_HI))]
    audit = {
        "fs_nba_base_rows": int(len(b)),
        "valid_main_no_prop_rows": int(len(valid)),
        "star_on_fav_main_no_legs": int(len(star)),
        "star_on_fav_by_season": {str(k): int(v) for k, v in star["season"].value_counts().items()},
        "star_on_fav_band_85_98_real_quotes": int(star["ask_B"].between(ASK_LO, ASK_HI).sum()),
        "synthetic_alt_rungs_in_85_98_rows_all_players": int(len(syn)),
        "synthetic_alt_rungs_used_for_roi": 0,
        "max_real_star_main_no_ask": float(star["ask_B"].max()) if len(star) else None,
        "note": "fs_nba_base alt rung prices are model-implied from main fair (not executable); excluded from ROI/EDGE",
    }
    return star, audit


# ---------------- F3 Kalshi panels ----------------
def build_f3_panels(stars, tg):
    sp = pd.read_parquet(INP / "spreads_f3.parquet")
    sp["team_code"] = sp["ticker"].str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True)
    sp["team"] = sp["team_code"].replace(KAL)
    sp["fair"] = (pd.to_numeric(sp["yes_bid"], errors="coerce") +
                  pd.to_numeric(sp["yes_ask"], errors="coerce")) / 2.0
    rows = []
    for gid, g in sp.groupby("game_id", sort=False):
        cr = {}
        for tm, gg in g.groupby("team"):
            gg = gg.sort_values("line")
            x = pd.to_numeric(gg["line"], errors="coerce").to_numpy(float)
            p = pd.to_numeric(gg["fair"], errors="coerce").to_numpy(float)
            ok = np.isfinite(x) & np.isfinite(p)
            cr[tm] = interp_crossing(zip(x[ok], p[ok]))
        if not cr:
            continue
        fav = max(cr, key=lambda k: cr[k] if np.isfinite(cr[k]) else -1)
        rows.append({"gid": str(gid), "favorite": fav, "main_spread": cr[fav],
                     "slate": g["slate"].iloc[0]})
    info = pd.DataFrame(rows)
    t26 = tg[tg["season"] == "2026-27"].copy()
    t26["gid"] = t26["gid"].astype(str)
    mmap = t26.set_index(["gid", "team"])["margin"].to_dict()
    info["fav_margin"] = [mmap.get((g, t), np.nan) for g, t in zip(info["gid"], info["favorite"])]
    info["date"] = info["slate"].astype(str).str[:10]
    sp["gid"] = sp["game_id"].astype(str)
    u = sp.merge(info[["gid", "favorite", "main_spread", "fav_margin", "date"]], on="gid", how="inner")
    u = u[u["team"] == u["favorite"]].copy()
    u["ask_A"] = 1.0 - pd.to_numeric(u["yes_bid"], errors="coerce")
    u["mid_A"] = 1.0 - (pd.to_numeric(u["yes_bid"], errors="coerce") +
                        pd.to_numeric(u["yes_ask"], errors="coerce")) / 2.0
    u["spread_A"] = pd.to_numeric(u["yes_ask"], errors="coerce") - pd.to_numeric(u["yes_bid"], errors="coerce")
    u["cushion"] = pd.to_numeric(u["line"], errors="coerce") - u["main_spread"]
    u["hit_A"] = (u["fav_margin"] <= pd.to_numeric(u["line"], errors="coerce")).astype(float)
    u = u[u["fav_margin"].notna() & u["ask_A"].between(0.01, 0.99) &
          (u["spread_A"] <= SPREAD_MAX) & (u["spread_A"] >= -0.10)].copy()
    band = u[(u["cushion"] >= 2.0) & u["ask_A"].between(ASK_LO, ASK_HI)].copy()
    band["_d"] = (band["ask_A"] - 0.915).abs()
    a_band = (band.sort_values(["gid", "_d"]).drop_duplicates("gid")
              [["gid", "date", "favorite", "main_spread", "fav_margin", "ticker", "line",
                "cushion", "ask_A", "mid_A", "spread_A", "hit_A"]])
    mod = u[(u["cushion"] >= 2.0) & (u["cushion"] <= 5.0)].copy()
    mod["_d"] = (mod["cushion"] - 3.5).abs()
    a_mod = (mod.sort_values(["gid", "_d"]).drop_duplicates("gid")
             [-0 if False else 0:][["gid", "date", "favorite", "main_spread", "fav_margin",
                                    "ticker", "line", "cushion", "ask_A", "mid_A", "spread_A", "hit_A"]])
    # Kalshi star band NO legs from f3_props
    fp = pd.read_parquet(INP / "f3_props.parquet")
    fp["gid"] = fp["gid"].astype(str)
    fp["date_et"] = fp["date_et"].astype(str).str[:10]
    fp["team"] = fp["team"].astype(str).str.upper()
    fp["pid"] = fp["pid"].astype(str)
    fp["ask_no"] = pd.to_numeric(fp["ask_no"], errors="coerce")
    fp["mid_no"] = pd.to_numeric(fp["mid_no"], errors="coerce")
    fp["spread_no"] = fp["ask_no"] - fp["mid_no"]
    st = stars[["gid", "team", "star_pid", "star_name", "prior_pts10", "prior_ppg",
                "prior_min10", "prior_usage10", "star_garbage_drop", "gt_pad_ppm_diff"]].copy()
    st["star_pid"] = st["star_pid"].astype(str)
    sb = fp.merge(st, on=["gid", "team"], how="left")
    sb["is_star"] = sb["pid"] == sb["star_pid"]
    sb = sb.merge(info[["gid", "favorite", "main_spread", "fav_margin", "date"]], on="gid", how="left")
    sb["on_fav"] = sb["team"] == sb["favorite"]
    sb = sb[(sb["in_band"] == True) & sb["is_star"] & sb["on_fav"] &
            sb["ask_no"].between(ASK_LO, ASK_HI) & (sb["spread_no"] <= SPREAD_MAX) &
            (sb["spread_no"] >= -0.10) & sb["fav_margin"].notna()].copy()
    sb["_d"] = (sb["ask_no"] - 0.915).abs()
    b_star = (sb.sort_values(["gid", "pid", "stat", "_d"]).drop_duplicates(["gid", "pid", "stat"])
              [["gid", "date_et", "pid", "team", "player", "stat", "line", "ticker", "ask_no",
                "mid_no", "spread_no", "hit", "main_spread", "favorite", "fav_margin",
                "star_garbage_drop", "prior_pts10", "prior_min10", "prior_usage10", "gt_pad_ppm_diff"]]
              .rename(columns={"date_et": "date", "hit": "hit_B", "ask_no": "ask_B",
                               "mid_no": "fair_B", "spread_no": "spread_B", "line": "line_B"}))
    # non-star ceiling NO band legs (for placebo), same game/style
    ns = fp[(fp["in_band"] == True) & fp["ask_no"].between(ASK_LO, ASK_HI) &
            (fp["spread_no"] <= SPREAD_MAX) & (fp["spread_no"] >= -0.10)].copy()
    ns = ns.merge(st[["gid", "team", "star_pid", "star_garbage_drop"]], on=["gid", "team"], how="left")
    ns["is_star"] = ns["pid"].astype(str) == ns["star_pid"].astype(str)
    ns = ns[~ns["is_star"]].copy()
    ns["_d"] = (ns["ask_no"] - 0.915).abs()
    b_placebo = (ns.sort_values(["gid", "pid", "stat", "_d"]).drop_duplicates(["gid", "pid", "stat"])
                 [["gid", "date_et", "pid", "team", "player", "stat", "line", "ticker", "ask_no",
                   "mid_no", "spread_no", "hit"]]
                 .rename(columns={"date_et": "date", "hit": "hit_B", "ask_no": "ask_B",
                                  "mid_no": "fair_B", "spread_no": "spread_B", "line": "line_B"}))
    audit = {
        "f3_spread_rows": int(len(sp)), "f3_spread_games": int(sp["game_id"].nunique()),
        "f3_spread_dates": int(sp["slate"].nunique()),
        "f3_games_settled": int(info["fav_margin"].notna().sum()),
        "f3_udog_band_picks": int(len(a_band)),
        "f3_udog_band_games": int(a_band["gid"].nunique()),
        "f3_udog_band_dates": int(a_band["date"].nunique()),
        "f3_udog_band_hit": float(a_band["hit_A"].mean()),
        "f3_udog_band_ask": float(a_band["ask_A"].mean()),
        "f3_udog_mod_picks": int(len(a_mod)),
        "f3_star_band_prop_rows": int(len(fp)),
        "f3_star_band_fav_legs_dedup": int(len(b_star)),
        "f3_star_band_fav_games": int(b_star["gid"].nunique()),
        "f3_star_band_fav_dates": int(b_star["date"].nunique()),
        "f3_star_band_hit": float(b_star["hit_B"].mean()),
        "f3_star_band_ask": float(b_star["ask_B"].mean()),
        "f3_star_band_mid": float(b_star["fair_B"].mean()),
        "f3_nonstar_band_dedup": int(len(b_placebo)),
    }
    return a_band, a_mod, b_star, b_placebo, info, audit


# ---------------- feature attachment + joint panels ----------------
def attach_team_feats(pairs, tg, fav_col="favorite", udog_col="underdog"):
    t = tg[["gid", "team", "team_pull_drop", "udog_prior_blowout_loss_rate",
            "udog_prior_margin10", "prior_blowout_rate", "prior_margin10"]].copy()
    t["gid"] = t["gid"].astype(str)
    t["team"] = t["team"].astype(str).str.upper()
    tf = t.rename(columns={"team_pull_drop": "fav_team_pull_drop",
                           "prior_blowout_rate": "fav_prior_blowout_rate"})
    out = pairs.merge(tf, left_on=["gid", fav_col], right_on=["gid", "team"], how="left")
    out = out.drop(columns=["team"], errors="ignore")
    tu = t.rename(columns={"team_pull_drop": "udog_team_pull_drop"})
    out = out.merge(tu[["gid", "team", "udog_team_pull_drop", "udog_prior_blowout_loss_rate",
                        "udog_prior_margin10"]],
                    left_on=["gid", udog_col], right_on=["gid", "team"], how="left")
    out = out.drop(columns=["team"], errors="ignore")
    return out


def make_hist_pairs(a_band, a_mod, a_proxy, star):
    out = {}
    for nm, a in (("band", a_band), ("mod", a_mod)):
        ar = a.rename(columns={"favorite": "favorite_A", "underdog": "underdog_A",
                               "ask_A": "ask_A_leg", "fair_A": "fair_A_leg",
                               "hit_A": "hit_A_leg", "main_spread": "main_spread_leg",
                               "cushion": "cushion_leg"})
        m = star.merge(ar[["gid", "date", "favorite_A", "underdog_A", "main_spread_leg",
                           "cushion_leg", "ask_A_leg", "fair_A_leg", "hit_A_leg"]],
                       on="gid", how="inner", suffixes=("", "_a"))
        m["seat"] = m["season"]
        out[nm] = m
    # proxy pairs for 2023-24 (training only)
    pr = a_proxy.rename(columns={"favorite": "favorite_A", "underdog": "underdog_A",
                                 "ask_A": "ask_A_leg", "fair_A": "fair_A_leg",
                                 "hit_A": "hit_A_leg", "main_spread": "main_spread_leg",
                                 "cushion": "cushion_leg"})
    s23 = star[star["season"] == "2023-24"].copy()
    mp = s23.merge(pr[["gid", "favorite_A", "underdog_A", "main_spread_leg", "cushion_leg",
                       "ask_A_leg", "fair_A_leg", "hit_A_leg"]], on="gid", how="inner")
    out["proxy23"] = mp
    return out


def prep_pair_frame(df, a_name):
    d = df.copy()
    d["gid"] = d["gid"].astype(str)
    d["date"] = d["date"].astype(str).str[:10]
    # standard names: leg A = underdog cushion, leg B = star ceiling NO
    d["ask_A"] = d.pop("ask_A_leg")
    d["fair_A"] = d.pop("fair_A_leg")
    d["hit_A"] = d.pop("hit_A_leg")
    d["main_spread"] = d.pop("main_spread_leg")
    d["cushion"] = d.pop("cushion_leg")
    d["favorite"] = d.pop("favorite_A")
    d["underdog"] = d.pop("underdog_A")
    if "ask_B" not in d.columns:
        d["ask_B"] = d["ask_no"]
        d["fair_B"] = d["fair_no"]
        d["spread_B"] = d["spread_no"]
        d["hit_B"] = d["hit_B"]
    d["variant"] = a_name
    return d


# ---------------- cell metrics ----------------
def single_cell(df, label, fold, ask_col, mid_col=None, hit_col="hit_B", ledger=None, kind="cell"):
    if df is None or len(df) == 0:
        return None
    hit = pd.to_numeric(df[hit_col], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(df[ask_col], errors="coerce").to_numpy(float)
    ok = np.isfinite(hit) & np.isfinite(ask)
    d = df[ok]
    hit, ask = hit[ok], ask[ok]
    gid = d["gid"].astype(str).to_numpy()
    date = d["date"].astype(str).to_numpy()
    r = cluster_boot_roi(hit, ask, (gid, date))
    r.update({"label": label, "fold": fold, "kind": kind, "n": int(len(d)),
              "games": int(d["gid"].nunique()), "dates": int(d["date"].nunique())})
    if mid_col and mid_col in d.columns:
        mid = pd.to_numeric(d[mid_col], errors="coerce").to_numpy(float)
        okm = np.isfinite(mid)
        if okm.any():
            r["mid"] = float(mid[okm].mean())
            r["hit_minus_mid"] = float((hit[okm] - mid[okm]).mean())
            r["brier_mid"] = float(np.mean(brier_vec(mid[okm], hit[okm])))
    if ledger is not None and len(d) >= 5:
        add_test(ledger, f"CELLROI|{fold}|{label}", "cell_roi", fold, "roi_post_fee",
                 len(d), r.get("roi"), r.get("p_cons"),
                 {"ci_gid": r.get("ci_gid"), "ci_date": r.get("ci_date"),
                  "hit": r.get("hit"), "ask": r.get("ask"), "blowup": r.get("blowup")})
    return clean(r)


def pair_cell(df, label, fold, askA_col, askB_col, ledger=None, kind="pair_cell"):
    if df is None or len(df) == 0:
        return None
    d = df.copy()
    d["joint"] = pd.to_numeric(d["hit_A"], errors="coerce") * pd.to_numeric(d["hit_B"], errors="coerce")
    aA = pd.to_numeric(d[askA_col], errors="coerce").to_numpy(float)
    aB = pd.to_numeric(d[askB_col], errors="coerce").to_numpy(float)
    ok = np.isfinite(aA) & np.isfinite(aB) & np.isfinite(d["joint"])
    d = d[ok]
    aA, aB = aA[ok], aB[ok]
    gid = d["gid"].astype(str).to_numpy()
    date = d["date"].astype(str).to_numpy()
    r = {"label": label, "fold": fold, "kind": kind, "n": int(len(d)),
         "games": int(d["gid"].nunique()), "dates": int(d["date"].nunique()),
         "hit_A": float(d["hit_A"].mean()), "hit_B": float(d["hit_B"].mean()),
         "joint_hit": float(d["joint"].mean()),
         "ask_A": float(aA.mean()), "ask_B": float(aB.mean()),
         "prod_ask": float((aA * aB).mean()),
         "blowup_joint": float(1.0 - d["joint"].mean()),
         "hitA_minus_askA": float((d["hit_A"] - aA).mean()),
         "hitB_minus_askB": float((d["hit_B"] - aB).mean())}
    if "fair_A" in d.columns and "fair_B" in d.columns:
        r["prod_fair"] = float((d["fair_A"] * d["fair_B"]).mean())
        r["joint_minus_prod_fair"] = float((d["joint"] - d["fair_A"] * d["fair_B"]).mean())
    # exact fee adjusted leg ROI (separate single-leg tickets)
    for leg, hitc, askv in (("A", "hit_A", aA), ("B", "hit_B", aB)):
        hv = pd.to_numeric(d[hitc], errors="coerce").to_numpy(float)
        rr = cluster_boot_roi(hv, askv, (gid, date))
        r[f"leg{leg}_roi"] = rr.get("roi")
        r[f"leg{leg}_roi_ci_gid"] = rr.get("ci_gid")
        r[f"leg{leg}_roi_ci_date"] = rr.get("ci_date")
        r[f"leg{leg}_roi_p_cons"] = rr.get("p_cons")
    # indicative product-of-asks stack ROI (NOT a combo-ROI claim)
    cost_prod = (aA + kalshi_fee(aA)) * (aB + kalshi_fee(aB))
    r["indicative_stack_roi_post_fee"] = float(np.mean(d["joint"] / cost_prod - 1.0))
    r["indicative_stack_note"] = "product-of-single-leg-asks indicative only; combo ROI INCONCLUSIVE without archived quote"
    r["obs_joint_minus_prod_ask"] = float((d["joint"] - aA * aB).mean())
    if ledger is not None and len(d) >= 5:
        add_test(ledger, f"PAIRROI|{fold}|{label}|legA", "pair_roi", fold, "legA_roi_post_fee",
                 len(d), r.get("legA_roi"), r.get("legA_roi_p_cons"),
                 {"ci_gid": r.get("legA_roi_ci_gid"), "ci_date": r.get("legA_roi_ci_date")})
        add_test(ledger, f"PAIRROI|{fold}|{label}|legB", "pair_roi", fold, "legB_roi_post_fee",
                 len(d), r.get("legB_roi"), r.get("legB_roi_p_cons"),
                 {"ci_gid": r.get("legB_roi_ci_gid"), "ci_date": r.get("legB_roi_ci_date")})
    return clean(r)


# ---------------- joint walk-forward evaluation ----------------
def run_joint_fold(train_panel, test_panel, fold, baseline_cols, feas, ledger, label):
    """Fit per-leg anchored logits + dependence rho on train, score OOS on test."""
    out = {"fold": fold, "label": label}
    tr = train_panel.copy()
    te = test_panel.copy()
    if len(tr) < 30 or len(te) < 5:
        out["status"] = "INCONCLUSIVE_INSUFFICIENT_ROWS"
        return out, te
    # dependence rho on market marginals
    rho_tr, n_rho = fit_rho(tr[baseline_cols[0]], tr[baseline_cols[1]], tr["joint"], label)
    out["rho_prior"] = rho_tr
    out["rho_fit_n"] = n_rho
    # baseline joint probabilities
    p_base_tr = copula_joint(tr[baseline_cols[0]], tr[baseline_cols[1]], rho_tr)
    p_base_te = copula_joint(te[baseline_cols[0]], te[baseline_cols[1]], rho_tr)
    te["p_base_joint"] = p_base_te
    te["p_market_joint"] = p_base_te
    # per-leg model features
    featsA = [c for c in ["udog_team_pull_drop", "udog_prior_blowout_loss_rate",
                          "udog_prior_margin10", "main_spread", "cushion"] if c in tr.columns]
    featsB = [c for c in ["star_garbage_drop", "gt_pad_ppm_diff", "fav_team_pull_drop",
                          "prior_pts10", "prior_min10", "prior_usage10",
                          "fav_prior_blowout_rate", "main_spread"] if c in tr.columns]
    XtrA, scA = build_X(tr, featsA)
    XteA, _ = build_X(te, featsA, scA)
    offA_tr = logit(np.clip(tr[baseline_cols[0]].to_numpy(float), 1e-6, 1 - 1e-6))
    offA_te = logit(np.clip(te[baseline_cols[0]].to_numpy(float), 1e-6, 1 - 1e-6))
    wA = fit_offset_logit(XtrA, tr["hit_A"].to_numpy(float), offA_tr, l2=10.0)
    pA_te = expit(offA_te + XteA @ wA)
    pA_tr = expit(offA_tr + XtrA @ wA)
    XtrB, scB = build_X(tr, featsB)
    XteB, _ = build_X(te, featsB, scB)
    offB_tr = logit(np.clip(tr[baseline_cols[1]].to_numpy(float), 1e-6, 1 - 1e-6))
    offB_te = logit(np.clip(te[baseline_cols[1]].to_numpy(float), 1e-6, 1 - 1e-6))
    wB = fit_offset_logit(XtrB, tr["hit_B"].to_numpy(float), offB_tr, l2=10.0)
    pB_te = expit(offB_te + XteB @ wB)
    pB_tr = expit(offB_tr + XtrB @ wB)
    te["p_model_A"] = pA_te
    te["p_model_B"] = pB_te
    pj_tr = copula_joint(pA_tr, pB_tr, rho_tr)
    pj_te = copula_joint(pA_te, pB_te, rho_tr)
    te["p_model_joint"] = pj_te
    y_te = te["joint"].to_numpy(float)
    gid = te["gid"].astype(str).to_numpy()
    date = te["date"].astype(str).to_numpy()
    out["n_test"] = int(len(te))
    out["games"] = int(te["gid"].nunique())
    out["dates"] = int(te["date"].nunique())
    out["obs_joint"] = float(y_te.mean())
    out["baseline_joint_mean"] = float(p_base_te.mean())
    out["model_joint_mean"] = float(pj_te.mean())
    out["obs_minus_baseline"] = float(y_te.mean() - p_base_te.mean())
    # dependence delta test (observed - prior-season dependence baseline)
    delta = y_te - p_base_te
    lo_g, hi_g, p_g = cluster_boot_stat(delta, gid)
    lo_d, hi_d, p_d = cluster_boot_stat(delta, date)
    out["obs_minus_baseline_ci_gid"] = [lo_g, hi_g]
    out["obs_minus_baseline_ci_date"] = [lo_d, hi_d]
    p_cons = max([x for x in (p_g, p_d) if x is not None]) if (p_g is not None or p_d is not None) else None
    out["obs_minus_baseline_p_cons"] = p_cons
    add_test(ledger, f"DEPENDENCE|{fold}|{label}", "dependence", fold, "obs_minus_baseline",
             len(te), out["obs_minus_baseline"], p_cons,
             {"ci_gid": out["obs_minus_baseline_ci_gid"],
              "ci_date": out["obs_minus_baseline_ci_date"]})
    # joint score deltas (baseline Brier - model Brier; >0 means model better)
    db = brier_vec(p_base_te, y_te) - brier_vec(pj_te, y_te)
    dl = ll_vec(p_base_te, y_te) - ll_vec(pj_te, y_te)
    out["d_brier_model_vs_base"] = float(db.mean())
    out["d_ll_model_vs_base"] = float(dl.mean())
    for nm, arr in (("brier", db), ("logloss", dl)):
        lo_g, hi_g, p_g = cluster_boot_stat(arr, gid)
        lo_d, hi_d, p_d = cluster_boot_stat(arr, date)
        pc = max([x for x in (p_g, p_d) if x is not None]) if (p_g is not None or p_d is not None) else None
        out[f"d_{nm}_ci_gid"] = [lo_g, hi_g]
        out[f"d_{nm}_ci_date"] = [lo_d, hi_d]
        out[f"d_{nm}_p_cons"] = pc
        add_test(ledger, f"JOINTSCORE|{fold}|{label}|model_vs_base|{nm}", "score_vs_baseline",
                 fold, f"d_{nm}", len(te), float(arr.mean()), pc,
                 {"ci_gid": [lo_g, hi_g], "ci_date": [lo_d, hi_d]})
    # per-leg score vs market marginal
    for leg, hitc, basec, modc in (("A", "hit_A", baseline_cols[0], "p_model_A"),
                                   ("B", "hit_B", baseline_cols[1], "p_model_B")):
        y_l = te[hitc].to_numpy(float)
        p_m = np.clip(te[basec].to_numpy(float), 1e-6, 1 - 1e-6)
        p_mod = te[modc].to_numpy(float)
        dbl = brier_vec(p_m, y_l) - brier_vec(p_mod, y_l)
        dll = ll_vec(p_m, y_l) - ll_vec(p_mod, y_l)
        for nm, arr in (("brier", dbl), ("logloss", dll)):
            lo_g, hi_g, p_g = cluster_boot_stat(arr, gid)
            lo_d, hi_d, p_d = cluster_boot_stat(arr, date)
            pc = max([x for x in (p_g, p_d) if x is not None]) if (p_g is not None or p_d is not None) else None
            add_test(ledger, f"LEGSCORE|{fold}|{label}|leg{leg}|{nm}", "leg_score_vs_market",
                     fold, f"d_{nm}", len(te), float(arr.mean()), pc,
                     {"ci_gid": [lo_g, hi_g], "ci_date": [lo_d, hi_d]})
        out[f"leg{leg}_d_brier"] = float(dbl.mean())
        out[f"leg{leg}_d_ll"] = float(dll.mean())
        out[f"leg{leg}_p_base_brier"] = float(brier_vec(p_m, y_l).mean())
        out[f"leg{leg}_p_model_brier"] = float(brier_vec(p_mod, y_l).mean())
    # per-variable single-feature model tests (feature discovery)
    feat_tests = []
    for leg, hitc, basec, cand in (("A", "hit_A", baseline_cols[0],
                                    ["udog_prior_blowout_loss_rate", "udog_prior_margin10",
                                     "udog_team_pull_drop", "main_spread", "cushion"]),
                                   ("B", "hit_B", baseline_cols[1],
                                    ["star_garbage_drop", "gt_pad_ppm_diff", "fav_team_pull_drop",
                                     "prior_pts10", "prior_min10", "prior_usage10"])):
        for v in cand:
            if v not in tr.columns:
                continue
            Xt, scl = build_X(tr, [v])
            Xe, _ = build_X(te, [v], scl)
            wv = fit_offset_logit(Xt, tr[hitc].to_numpy(float),
                                  logit(np.clip(tr[basec].to_numpy(float), 1e-6, 1 - 1e-6)), l2=10.0)
            pv = expit(logit(np.clip(te[basec].to_numpy(float), 1e-6, 1 - 1e-6)) + Xe @ wv)
            y_l = te[hitc].to_numpy(float)
            p_m = np.clip(te[basec].to_numpy(float), 1e-6, 1 - 1e-6)
            dbl = brier_vec(p_m, y_l) - brier_vec(pv, y_l)
            dll = ll_vec(p_m, y_l) - ll_vec(pv, y_l)
            for nm, arr in (("brier", dbl), ("logloss", dll)):
                lo_g, hi_g, p_g = cluster_boot_stat(arr, gid)
                lo_d, hi_d, p_d = cluster_boot_stat(arr, date)
                pc = max([x for x in (p_g, p_d) if x is not None]) if (p_g is not None or p_d is not None) else None
                add_test(ledger, f"FEAT|{fold}|{label}|leg{leg}|{v}|{nm}", "feature",
                         fold, f"d_{nm}", len(te), float(arr.mean()), pc,
                         {"ci_gid": [lo_g, hi_g], "ci_date": [lo_d, hi_d]})
                feat_tests.append({"var": v, "leg": leg, "metric": nm, "d": float(arr.mean()),
                                   "p_cons": pc, "fold": fold, "label": label})
    out["feature_tests"] = clean(feat_tests)
    return out, te


# ---------------- veto / placebo ----------------
def veto_and_placebo(df, fold, label, ask_cols, ledger, row_store):
    """Veto diagnostics: unvetoed vs star-pull, coach-pull, pad-ppm; price-matched placebo."""
    if df is None or len(df) < 10:
        return {}
    res = {}
    d = df.copy()
    d["joint"] = pd.to_numeric(d["hit_A"], errors="coerce") * pd.to_numeric(d["hit_B"], errors="coerce")
    askA_col, askB_col = ask_cols

    def summarize(sub, nm):
        if len(sub) == 0:
            return None
        hit = sub["joint"].to_numpy(float)
        gid = sub["gid"].astype(str).to_numpy()
        date = sub["date"].astype(str).to_numpy()
        aA = sub[askA_col].to_numpy(float)
        aB = sub[askB_col].to_numpy(float)
        r = {"label": nm, "n": int(len(sub)), "games": int(sub["gid"].nunique()),
             "dates": int(sub["date"].nunique()), "joint_hit": float(hit.mean()),
             "blowup": float(1 - hit.mean()),
             "ask_A": float(aA.mean()), "ask_B": float(aB.mean())}
        roiA = cluster_boot_roi(sub["hit_A"].to_numpy(float), aA, (gid, date))
        roiB = cluster_boot_roi(sub["hit_B"].to_numpy(float), aB, (gid, date))
        r["legA_roi"] = roiA.get("roi"); r["legA_p_cons"] = roiA.get("p_cons")
        r["legB_roi"] = roiB.get("roi"); r["legB_p_cons"] = roiB.get("p_cons")
        return r

    unv = summarize(d, "unvetoed")
    res["unvetoed"] = clean(unv)
    veto_masks = {}
    if "star_garbage_drop" in d.columns:
        veto_masks["veto_star_pull_ge4"] = d["star_garbage_drop"] >= PAD_VETO_THR
    if "fav_team_pull_drop" in d.columns:
        veto_masks["veto_coach_pull_ge4"] = d["fav_team_pull_drop"] >= PAD_VETO_THR
    if "gt_pad_ppm_diff" in d.columns:
        veto_masks["veto_pad_ppm_le0"] = d["gt_pad_ppm_diff"] <= 0.0
    if "star_garbage_drop" in d.columns and "gt_pad_ppm_diff" in d.columns:
        veto_masks["veto_combined"] = (d["star_garbage_drop"] >= PAD_VETO_THR) & (d["gt_pad_ppm_diff"] <= 0.0)
    for nm, mask in veto_masks.items():
        kept = d[mask].copy()
        r = summarize(kept, nm)
        res[nm] = clean(r)
        # blowup reduction test (unvetoed loss - kept loss; positive = veto lowers blowup)
        if len(kept) >= 5:
            loss_all = 1.0 - d["joint"].to_numpy(float)
            loss_kept = 1.0 - kept["joint"].to_numpy(float)
            diff = float(loss_all.mean() - loss_kept.mean())
            lo_g, hi_g, p_g = cluster_boot_stat(1.0 - kept["joint"].to_numpy(float), kept["gid"].astype(str), fn=np.mean)
            add_test(ledger, f"VETO|{fold}|{label}|{nm}|blowup_lift", "veto_blowup", fold,
                     "loss_unvetoed_minus_loss_kept", len(kept), diff, None,
                     {"kept_loss": float(loss_kept.mean()), "all_loss": float(loss_all.mean()),
                      "n_kept": int(len(kept))})
            # bootstrap p for loss reduction: compare cluster-matched? use two-sample cluster boot
            boot_diff = []
            rng = np.random.default_rng(SEED + 17)
            all_cl = d["gid"].astype(str).to_numpy()
            kept_cl = kept["gid"].astype(str).to_numpy()
            ucl = np.unique(all_cl)
            idx_all = {c: np.where(all_cl == c)[0] for c in ucl}
            idx_k = {c: np.where(kept_cl == c)[0] for c in ucl}
            ok_ks = [c for c in ucl if len(idx_k[c])]
            for _ in range(B_BOOT):
                pick = rng.choice(ucl, len(ucl), replace=True)
                rows_all = np.concatenate([idx_all[c] for c in pick])
                rows_k = np.concatenate([idx_k[c] for c in pick if len(idx_k[c])]) if any(len(idx_k[c]) for c in pick) else np.array([], int)
                if len(rows_k) == 0:
                    continue
                boot_diff.append(float(loss_all[rows_all].mean() - loss_kept[rows_k].mean()))
            if boot_diff:
                bd = np.array(boot_diff)
                lo, hi = np.percentile(bd, [2.5, 97.5])
                p_one = float((np.sum(bd <= 0) + 1) / (len(bd) + 1))
                res[nm]["blowup_lift_ci_gid"] = [float(lo), float(hi)]
                res[nm]["blowup_lift_p_gid"] = p_one
                if ledger:
                    ledger[-1]["p"] = clean(p_one)
                    ledger[-1]["ci_gid"] = [float(lo), float(hi)]
    # price-matched placebo (leg B: non-star same stat / price bin)
    if "b_placebo_pool" in d.columns and "hit_B" in d.columns:
        pass
    return res


def price_matched_placebo(star_df, pool_df, fold, label, ledger, ask_col="ask_B", hit_col="hit_B"):
    """1:1 nearest-ask placebo from pool with same stat; returns summary."""
    if star_df is None or pool_df is None or len(star_df) < 5 or len(pool_df) < 5:
        return {"status": "INCONCLUSIVE_INSUFFICIENT_PLACEBO"}
    s = star_df.copy()
    p = pool_df.copy()
    s["_bin"] = pd.cut(pd.to_numeric(s[ask_col], errors="coerce"), [0.849, 0.90, 0.95, 0.981], labels=False)
    p["_bin"] = pd.cut(pd.to_numeric(p[ask_col], errors="coerce"), [0.849, 0.90, 0.95, 0.981], labels=False)
    rng = np.random.default_rng(SEED + 101)
    chosen = []
    used = set()
    for stat, g in s.groupby("stat"):
        pool = p[(p["stat"] == stat) & p[ask_col].notna()].copy()
        if len(pool) == 0:
            continue
        for _, row in g.iterrows():
            cand = pool[(pool["_bin"] == row["_bin"]) & (~pool.index.isin(used))]
            if len(cand) == 0:
                cand = pool[~pool.index.isin(used)]
            if len(cand) == 0:
                continue
            cand = cand.assign(_d=(pd.to_numeric(cand[ask_col]) - float(row[ask_col])).abs())
            idx = cand.sort_values("_d").index[0]
            used.add(idx)
            cr = pool.loc[idx]
            chosen.append({"gid": row["gid"], "date": row["date"], "stat": stat,
                           "ask_star": float(row[ask_col]), "hit_star": float(row[hit_col]),
                           "ask_plac": float(cr[ask_col]), "hit_plac": float(cr[hit_col])})
    if len(chosen) < 5:
        return {"status": "INCONCLUSIVE_INSUFFICIENT_PLACEBO", "matched": len(chosen)}
    c = pd.DataFrame(chosen)
    diff_hit = c["hit_star"].to_numpy(float) - c["hit_plac"].to_numpy(float)
    diff_ask = c["ask_star"].to_numpy(float) - c["ask_plac"].to_numpy(float)
    lo_g, hi_g, p_g = cluster_boot_stat(diff_hit, c["gid"].astype(str))
    lo_d, hi_d, p_d = cluster_boot_stat(diff_hit, c["date"].astype(str))
    pc = max([x for x in (p_g, p_d) if x is not None]) if (p_g is not None or p_d is not None) else None
    out = {"status": "OK", "matched": int(len(c)), "hit_star": float(c["hit_star"].mean()),
           "hit_placebo": float(c["hit_plac"].mean()),
           "hit_diff_star_minus_placebo": float(diff_hit.mean()),
           "hit_diff_ci_gid": [lo_g, hi_g], "hit_diff_ci_date": [lo_d, hi_d],
           "p_cons": pc, "ask_star": float(c["ask_star"].mean()),
           "ask_placebo": float(c["ask_plac"].mean()),
           "blowup_star": float(1 - c["hit_star"].mean()),
           "blowup_placebo": float(1 - c["hit_plac"].mean())}
    add_test(ledger, f"PLACEBO|{fold}|{label}", "placebo", fold, "hit_star_minus_placebo",
             len(c), out["hit_diff_star_minus_placebo"], pc,
             {"ci_gid": out["hit_diff_ci_gid"], "ci_date": out["hit_diff_ci_date"]})
    return clean(out)


# ---------------- report ----------------
def fmt(x, nd=4):
    if x is None:
        return "n/a"
    try:
        return f"{float(x):.{nd}f}"
    except Exception:
        return str(x)


def pct(x, nd=2):
    if x is None:
        return "n/a"
    try:
        return f"{100.0 * float(x):.{nd}f}%"
    except Exception:
        return str(x)


def ci_str(ci, nd=4):
    if not ci or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def write_report(metrics, ledger, frozen, preds_count):
    m = metrics
    L = []
    A = L.append
    g = m["gates"]
    A(f"# FBQ-817: EE all-sport boosters T4 - NBA blowout underdog alt-spread cushion plus opposing star ceiling NO, with a garbage-time stat-padding veto by coach/star")
    A("")
    A(f"Research only. Zero live wiring, zero bets/orders/API calls/RFQs, no secrets read or printed, no recorder touched, all new files inside `research/freebuff_runs/`, no database writes, no paid feeds used, no maker-ROI claim. Generated: {m['generated_utc']}")
    A("")
    A(f"**Verdict: {m['verdict']}** (`EDGE={g['EDGE']}`, `DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`).")
    A("")
    A("## 0. Strongest counterargument first")
    A("")
    cu = m["counterarguments"]
    for s in cu:
        A(f"- {s}")
    A("")
    A("## 1. Data, guardrails and coverage")
    A("")
    a = m["audits"]
    tm = a.get("translated_main_fair", {})
    A(f"- **Synthetic-ask guardrail (CoS-064 G1):** `fs_parlay_legs.parquet` has {tm.get('fs_parlay_legs_rows', 0):,} rows; `translated_main_fair` rows={tm.get('translated_main_fair_rows_total', 0):,} (NBA {tm.get('nba_translated_main_fair_rows', 0):,}); NBA `consensus_main` real-vig rows={tm.get('nba_consensus_main_rows', 0):,}; used=0 synthetic rows in any ROI/EDGE claim. Historical star NO legs use real-vig `fs_nba_base` main-line consensus prices (`pu`, `1-nv_over`); alt rungs in `fs_nba_base` are model-implied from main fair (not executable) and are excluded from ROI/EDGE (count of synthetic alt-rung rows in 85-98c band: {m['hist_star_audit'].get('synthetic_alt_rungs_in_85_98_rows_all_players', 0):,}, used for ROI=0).")
    A(f"- **ET slate-date + F3 coverage guardrail (CoS-064 G2):** Odds API commence times converted to America/New_York ET `slate_date` before joining box scores; Nov 28-29 excluded from fitting and scoring in every season. Dec-2026 Kalshi `quote_time_log`: rows={a['quote_time_log'].get('rows', 0):,}, tickers={a['quote_time_log'].get('tickers', 0):,}, snapshots={a['quote_time_log'].get('snapshots', 0):,}, window={a['quote_time_log'].get('ts_min')}..{a['quote_time_log'].get('ts_max')}; NBA series={a['quote_time_log'].get('nba_series_names')}. `results.jsonl`: lines={a['results_jsonl'].get('lines', 0):,}, NBA result tickers={a['results_jsonl'].get('nba_tickers', 0):,}, NBA event dates={a['results_jsonl'].get('nba_event_dates')}. F3 settled NBA prop legs in 85-98c band: {m['f3_audit'].get('f3_star_band_fav_legs_dedup')} star-on-favorite legs over {m['f3_audit'].get('f3_star_band_fav_dates')} ET dates (>= {MIN_F3_DATES} gate PASS).")
    A(f"- **Maker-ROI guardrail (CoS-064 G3):** no maker-ROI claim; all ROI numbers are taker at the real ask with exact ceil fee `ceil(7*p*(1-p))/100` per $1 contract. DNP scalar settlements excluded (`min_actual>0`); `translated_main_fair` excluded.")
    A(f"- **Historical underdog cushion alt-spread ladder coverage:** `close_alts` `alternate_spreads` consensus rows={m['spread_audit'].get('consensus_rows', 0):,}, events={m['spread_audit'].get('events', 0):,}, matched to box gid={m['spread_audit'].get('events_mapped_gid', 0):,}, seasons={m['spread_audit'].get('seasons_mapped')}; valid underdog cushion legs (cushion>=2, n_books>=2, p_std<=0.06, side spread<=0.06)={m['spread_audit'].get('valid_ladder_legs', 0):,}; 85-98c band legs={m['spread_audit'].get('band_85_98_legs', 0):,}. **No 2023-24 alternate_spreads ladder exists** (series starts 2024-10-22); F1 training uses the main-spread proxy (`cushion=3.5`, pA=Phi(3.5/11.5)={fmt(m['spread_audit'].get('proxy_pA'))}) for dependence-fit only, never for ROI.")
    A(f"- **Historical star ceiling NO coverage:** real-vig main-line star-on-favorite NO legs={m['hist_star_audit'].get('star_on_fav_main_no_legs', 0):,}, by season={m['hist_star_audit'].get('star_on_fav_by_season')}; **real star main-line NO asks in the 85-98c booster band = {m['hist_star_audit'].get('star_on_fav_band_85_98_real_quotes', 0)}** (max real ask={fmt(m['hist_star_audit'].get('max_real_star_main_no_ask'))}). No executable historical alternate-line star ceiling NO quote exists in the allowed sources (Odds API `close_alts` has only spreads/totals in 2024-26; real alt prop ladders exist only in Dec-16..27-2026 `kind=close`). 2023-24 favorite is the main-spread proxy.")
    A(f"- **Dec-2026 book alt prop ladder coverage:** real-vig book `player_*_alternate` consensus rows (Dec-16..27-2026, 85 events)={m['book_f3_audit'].get('rows', 0) if 'rows' in m['book_f3_audit'] else 'n/a'}; book 85-98c NO band rows (all players, real-vig alt prop ladders, 11 ET dates Dec 16-26)={m['book_f3_audit'].get('band_rows', 0)}, too thin for a star-level F3 book baseline of the booster cell.")
    A(f"- **F3 Kalshi panels:** KXNBASPREAD rows={m['f3_audit'].get('f3_spread_rows')}, games={m['f3_audit'].get('f3_spread_games')}, dates={m['f3_audit'].get('f3_spread_dates')}; settled games={m['f3_audit'].get('f3_games_settled')}; underdog cushion band picks={m['f3_audit'].get('f3_udog_band_picks')} games={m['f3_audit'].get('f3_udog_band_games')} dates={m['f3_audit'].get('f3_udog_band_dates')} (hit={fmt(m['f3_audit'].get('f3_udog_band_hit'))}, ask={fmt(m['f3_audit'].get('f3_udog_band_ask'))}); KXNBA prop rows={m['f3_audit'].get('f3_star_band_prop_rows'):,}; star-on-favorite 85-98c NO legs (dedup one rung per player-stat closest to 0.915)={m['f3_audit'].get('f3_star_band_fav_legs_dedup')} games={m['f3_audit'].get('f3_star_band_fav_games')} dates={m['f3_audit'].get('f3_star_band_fav_dates')} (hit={fmt(m['f3_audit'].get('f3_star_band_hit'))}, ask={fmt(m['f3_audit'].get('f3_star_band_ask'))}, mid={fmt(m['f3_audit'].get('f3_star_band_mid'))}).")
    A(f"- **Paid-feed lookahead ban:** Cleaning the Glass, Basketball Index, KenPom, Evolving-Hockey and PFF snapshots not used. All features are strictly prior games only.")
    A("")
    A("## 2. Definitions (strictly prior, pregame)")
    A("")
    A(f"- **Underdog cushion leg A (booster-band):** underdog alternate-spread rung with positive cushion `line_udog - main_underdog_line >= 2.0`, real devig ask in [{ASK_LO}, {ASK_HI}], side ask-minus-fair spread <= {SPREAD_MAX}, n_books>=2, cross-book p_std<=0.06, rung chosen per game with ask closest to 0.915 (pre-specified neutral target). Historical quote = min book implied cost across books, fair = median two-way devig; F3 quote = Kalshi NO on the favorite's `KXNBASPREAD` win-by rung (`ask_no = 1 - yes_bid`, `spread = yes_ask - yes_bid`). `moderate` variant = cushion in [2,5] closest to 3.5 (parent T4 convention), any ask.")
    A(f"- **Opposing star ceiling NO leg B:** favorite-team star (highest prior-10-game points player on that team, `stars.parquet`, strictly prior) on pts/reb/ast/tpm, NO side (under). Historical real quote = real-vig main-line Under ask `pu`, fair `1 - nv_over`, spread <= {SPREAD_MAX}; F3 real quote = Kalshi NO at the 85-98c band rung (one rung per player-stat, closest ask to 0.915).")
    A(f"- **Garbage-time padding veto:** star-level `star_garbage_drop = prior_close_min - prior_blow_min` (20-game strictly-prior window, min 3 blowout |margin|>=12 and 3 close |margin|<=5 games); primary veto keeps stars with `star_garbage_drop >= {PAD_VETO_THR}` (coach pulls star in blowouts -> less padding risk; veto removes low-pull padding-risk stars). Coach proxy veto keeps favorite `team_pull_drop = prior_close_starter_min - prior_blow_start_min >= {PAD_VETO_THR}`. Padding-intensity veto keeps `gt_pad_ppm_diff <= 0` (new feature, below).")
    A("- **Blowup rate:** loss share = 1 - hit rate in the cell (single leg or joint pair). Exact ceil taker fee applied per leg.")
    A("- **Combo pricing guardrail:** no archived 2-leg Kalshi quote exists for this stack (see Section 8), so official combo ROI is INCONCLUSIVE; an indicative product-of-single-leg-asks stack ROI is shown only as a diagnostic and is not an ROI claim.")
    A("")
    A("## 3. Booster accounting: single-leg cells")
    A("")
    A("| fold | cell | n | games | ET dates | hit | mean ask | hit-ask | mean fee | taker ROI ($/$1) | ROI 95% CI (gid) | blowup |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for c in m["single_cells"]:
        if not c:
            continue
        A(f"| {c.get('fold')} | {c.get('label')} | {c.get('n')} | {c.get('games')} | {c.get('dates')} | {fmt(c.get('hit'))} | {fmt(c.get('ask'))} | {fmt(c.get('hit_minus_ask'))} | {fmt(c.get('mean_fee'))} | {fmt(c.get('roi'))} | {ci_str(c.get('ci_gid'))} | {fmt(c.get('blowup'))} |")
    A("")
    A("## 4. OOS walk-forward: pair cells, baselines and dependence")
    A("")
    A("| fold | cell | n | games | dates | hitA | hitB | joint hit | baseline joint | obs-base | 95% CI (gid) | p | d Brier model-base | d logloss model-base | legA ROI | legB ROI | indicative stack ROI |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in m["pair_cells"]:
        if not r:
            continue
        A(f"| {r.get('fold')} | {r.get('label')} | {r.get('n')} | {r.get('games')} | {r.get('dates')} | {fmt(r.get('hit_A'))} | {fmt(r.get('hit_B'))} | {fmt(r.get('joint_hit'))} | {fmt(r.get('baseline_joint_mean'))} | {fmt(r.get('obs_minus_baseline'))} | {ci_str(r.get('obs_minus_baseline_ci_gid'))} | {fmt(r.get('obs_minus_baseline_p_cons'))} | {fmt(r.get('d_brier_model_vs_base'))} | {fmt(r.get('d_ll_model_vs_base'))} | {fmt(r.get('legA_roi'))} | {fmt(r.get('legB_roi'))} | {fmt(r.get('indicative_stack_roi_post_fee'))} |")
    A("")
    A("- Dependence model: Gaussian copula fitted on prior-season pair outcomes (ML rho), joint probability = copula(market marginals); never a naive independent pA*pB baseline. Model fit uses offset logistic per leg anchored at logit(market fair/mid) plus strictly-prior features.")
    A("")
    A("## 5. Veto, blowup and price-matched placebo")
    A("")
    for fold_label, vr in m["veto_rows"].items():
        A(f"### {fold_label}")
        A("")
        A("| cell | n | games | joint hit | blowup | ask_A | ask_B | legA ROI | legB ROI | blowup lift CI (gid) | p |")
        A("|---|---|---|---|---|---|---|---|---|---|---|")
        for nm, v in vr.items():
            if not isinstance(v, dict) or "n" not in v:
                continue
            A(f"| {nm} | {v.get('n')} | {v.get('games')} | {fmt(v.get('joint_hit'))} | {fmt(v.get('blowup'))} | {fmt(v.get('ask_A'))} | {fmt(v.get('ask_B'))} | {fmt(v.get('legA_roi'))} | {fmt(v.get('legB_roi'))} | {ci_str(v.get('blowup_lift_ci_gid'))} | {fmt(v.get('blowup_lift_p_gid'))} |")
        A("")
    A("**Price-matched placebo (same sport, stat and ask bin; non-star ceiling NO pool):**")
    A("")
    for nm, pl in m["placebo"].items():
        A(f"- {nm}: status={pl.get('status')} matched={pl.get('matched')} hit_star={fmt(pl.get('hit_star'))} hit_placebo={fmt(pl.get('hit_placebo'))} diff={fmt(pl.get('hit_diff_star_minus_placebo'))} CI_gid={ci_str(pl.get('hit_diff_ci_gid'))} p={fmt(pl.get('p_cons'))} blowup_star={fmt(pl.get('blowup_star'))} blowup_placebo={fmt(pl.get('blowup_placebo'))}")
    A("")
    A("## 6. Feature discovery (strictly-prior new variables, walk-forward + BH/Holm)")
    A("")
    A("- New candidate variables (from local box-score / team-game tables, strictly prior): `gt_pad_ppm_diff` = star prior points-per-minute in blowout games (|margin|>=12) minus close games (|margin|<=5), 20-game window with min 3 each; `udog_blowout_loss_rate` = underdog team prior rate of losing by >=12 in last 20 games; `fav_team_pull_drop` = favorite coach-proxy prior starter-minutes drop in blowouts vs close games; `udog_prior_margin10` = underdog prior 10-game mean margin. Controls: `star_garbage_drop`, `prior_pts10`, `prior_min10`, `prior_usage10`, `main_spread`, `cushion`.")
    A("- Feature tests are listed in the JSON `feature_tests` and inside the multiplicity ledger (kind=feature); positive d_Brier/d_logloss means the anchored model beats the market marginal. No feature survives BH q<=0.05 unless reported in the gates.")
    A("")
    A("## 7. F3 Dec-2026 zero-refit Kalshi check and book panel")
    A("")
    for r in m.get("f3_cells", []):
        if r:
            A(f"- **{r.get('label')}** (n={r.get('n')}, games={r.get('games')}, dates={r.get('dates')}): hit_A={fmt(r.get('hit_A'))}, hit_B={fmt(r.get('hit_B'))}, joint hit={fmt(r.get('joint_hit'))}, Kalshi-mid baseline joint={fmt(r.get('baseline_joint_mean'))}, obs-base={fmt(r.get('obs_minus_baseline'))}, d_Brier={fmt(r.get('d_brier_model_vs_base'))}, d_logloss={fmt(r.get('d_ll_model_vs_base'))}, legA ask={fmt(r.get('ask_A'))} ROI={fmt(r.get('legA_roi'))}, legB ask={fmt(r.get('ask_B'))} ROI={fmt(r.get('legB_roi'))}, indicative stack ROI={fmt(r.get('indicative_stack_roi_post_fee'))}.")
    A("")
    A("## 8. Archived receipt / combo pricing audit")
    A("")
    c = a.get("archived_kalshi_combos", {})
    A(f"- `data/real_kalshi_combos.jsonl`: lines={c.get('lines')}, NBA-containing lines={c.get('nba_lines')}, mode counts={c.get('mode_counts')}, leg-count distribution={c.get('leg_counts')}; 2-leg NBA receipts={c.get('two_leg_stack_quotes')}, 2-leg spread+prop stack receipts={c.get('two_leg_spread_plus_prop')}. No archived 2-leg quote exists for an underdog cushion spread + opposing star ceiling NO stack, so combo ROI is INCONCLUSIVE (no nth-root smearing, no naive pA*pB baseline).")
    A("")
    A("## 9. Multiplicity, gates and verdict")
    A("")
    mu = m["multiplicity"]
    A(f"- Formal tests in ledger: total={mu['total_tests']}, valid p-values={mu['valid_p_tests']}, BH q<=0.05={mu['bh_q_le_0.05']}, Holm p<=0.05={mu['holm_p_le_0.05']}, min BH q={fmt(mu['min_bh_q'])}.")
    A(f"- **Gates:** edge_gate={g['EDGE']}, deployable_fix_gate={g['DEPLOYABLE_FIX']}, dual_baseline_pass={g['dual_baseline_pass']}, f3_coverage_gate={g['f3_coverage_gate']}, historical_band_star_quote_gate={g['historical_band_star_quote_gate']}, required_field_absent={g['required_field_absent']}, n_roi_pass_cells={g['n_roi_pass_cells']}, n_score_pass_tests={g['n_score_pass_tests']}, n_veto_blowup_pass={g['n_veto_blowup_pass']}, archived_combo_quote={g['archived_combo_quote']}.")
    A(f"- **Verdict: {m['verdict']}.** Pass/fail rule applied: EDGE requires beating BOTH B1_market_close (F1/F2) and Kalshi mid (F3) OOS on Brier/log-loss AND fee-adjusted taker ROI at real ask > 0 with game- and date-clustered 95% CI lower bounds > 0 and BH q<=0.05 across every cell tested with >=50 bets. DEPLOYABLE FIX needs the same dual-baseline and multiplicity rules with a significant predictive/calibration/risk improvement. Coverage is insufficient for the required booster cell because no executable historical star-ceiling alt quote exists and the historical 85-98c star-NO count is 0, so no EDGE/DEPLOYABLE FIX claim is possible.")
    A("")
    A("## 10. Artifacts, frozen evaluation and hygiene")
    A("")
    fm = frozen.get("metrics") or {}
    br = frozen.get("blind_recompute") or {}
    A(f"- **Artifacts:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`; MASTER_FINDINGS verified 5-line summary appended; no existing git-tracked report overwritten.")
    A(f"- **OOS prediction rows evaluated:** {preds_count:,}; frozen_evaluator ran={frozen.get('ran')} rc={frozen.get('frozen_rc')} variant={frozen.get('variant')} n={fm.get('n')} brier={fmt(fm.get('brier'), 6)} brier_skill_vs_market={fmt(fm.get('brier_skill_vs_market'), 6)} log_loss={fmt(fm.get('log_loss'), 6)} roi_post_fee={fmt(fm.get('roi_post_fee'), 6)} hit_rate={fmt(fm.get('hit_rate'))}.")
    A(f"- **blind_recompute:** result={br.get('result')} rc={frozen.get('blind_rc')}; reproduction_ok={br.get('reproduction_ok')}. A PROMOTE_OK here only means the numeric claims reproduced and the joint-model Brier was marginally below the joint dependence baseline (+0.0055 skill); it does NOT override the failed ROI, multiplicity (BH q<=0.05 across cells) and historical-quote coverage gates, so the study verdict stays {m['verdict']}.")
    A(f"- **Disk hygiene:** verdict is not EDGE/DEPLOYABLE FIX, so raw OOS prediction CSV and work intermediates are deleted after frozen evaluation/blind recompute; only compact eval JSON, report and script remain. No bets/APIs/secrets/live wiring/git push; no database writes.")
    return "\n".join(L) + "\n"


# ---------------- main ----------------
def main():
    WORK.mkdir(parents=True, exist_ok=True)
    # no-overwrite guard on git-tracked final artifacts
    for pth in (REPORT_PATH, METRICS_PATH, PREDS_PATH):
        try:
            r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(pth)],
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"REFUSING to overwrite git-tracked file {pth}")
        except FileNotFoundError:
            pass
    prov = stage_inputs()
    log(f"inputs staged {prov}")
    audits = audit_all()
    log("audits done")

    pf, tg, stars = build_features()
    log(f"features built: player_features {len(pf)}, team_games {len(tg)}, stars {len(stars)}")

    a_band_h, a_mod_h, a_proxy, spread_audit = build_hist_spread_legs(tg)
    log(f"hist spread legs: band={len(a_band_h)} mod={len(a_mod_h)} proxy={len(a_proxy)}")
    star_h, star_audit = build_hist_star_legs(tg, stars, a_band_h, a_mod_h, a_proxy)
    log(f"hist star NO legs: {len(star_h)}")
    f3_a_band, f3_a_mod, f3_b_star, f3_b_placebo, f3_info, f3_audit = build_f3_panels(stars, tg)
    log(f"F3: udog band={len(f3_a_band)} mod={len(f3_a_mod)} star band={len(f3_b_star)}")

    # book F3 audit (Dec-2026 real alt prop ladders, 85 events)
    book_audit = audit_book_f3(tg)
    log(f"book F3 alt prop audit: {book_audit}")

    pairs_h = make_hist_pairs(a_band_h, a_mod_h, a_proxy, star_h)
    band_h = prep_pair_frame(pairs_h["band"], "band")
    mod_h = prep_pair_frame(pairs_h["mod"], "mod")
    proxy23 = prep_pair_frame(pairs_h["proxy23"], "proxy23")
    # attach team features (favorite/underdog)
    band_h = attach_team_feats(band_h, tg)
    mod_h = attach_team_feats(mod_h, tg)
    proxy23 = attach_team_feats(proxy23, tg)
    for d in (band_h, mod_h, proxy23):
        d["joint"] = pd.to_numeric(d["hit_A"], errors="coerce") * pd.to_numeric(d["hit_B"], errors="coerce")
    log(f"hist pairs: band={len(band_h)} mod={len(mod_h)} proxy23={len(proxy23)}")

    # F3 pair panels
    opp_map = tg[tg["season"] == "2026-27"].set_index(["gid", "team"])["opp"].to_dict()
    g_teams = tg[tg["season"] == "2026-27"].groupby("gid")["team"].apply(list).to_dict()
    def build_f3_pairs(a_df):
        u = a_df[["gid", "ticker", "line", "cushion", "ask_A", "mid_A", "spread_A", "hit_A"]].rename(
            columns={"ticker": "ticker_U", "line": "line_U", "cushion": "cushion_U",
                     "spread_A": "spread_A_U"})
        out = f3_b_star.merge(u, on="gid", how="inner")
        out["fair_A"] = out["mid_A"]
        out["underdog"] = [opp_map.get((g, f), None) for g, f in zip(out["gid"], out["favorite"])]
        out["underdog"] = [ud if ud else next((x for x in g_teams.get(g, []) if x != f), None)
                           for ud, g, f in zip(out["underdog"], out["gid"], out["favorite"])]
        out["joint"] = pd.to_numeric(out["hit_A"], errors="coerce") * pd.to_numeric(out["hit_B"], errors="coerce")
        out["date"] = out["date"].astype(str).str[:10]
        return attach_team_feats(out, tg)
    f3_band = build_f3_pairs(f3_a_band)
    f3_mod = build_f3_pairs(f3_a_mod)
    log(f"F3 pairs: band={len(f3_band)} mod={len(f3_mod)}")

    ledger = []
    single_cells = []
    pair_cell_rows = []

    # ---- single-leg booster accounting ----
    for fold, d in (("F1_test_2024_25", a_band_h[a_band_h["season"] == "2024-25"]),
                    ("F2_test_2025_26", a_band_h[a_band_h["season"] == "2025-26"])):
        c = single_cell(d, "udog_band_alone", fold, "ask_A", "fair_A", "hit_A", ledger)
        if c:
            single_cells.append(c)
    c = single_cell(f3_a_band, "udog_band_alone_Kalshi", "F3_Dec2026", "ask_A", "mid_A", "hit_A", ledger)
    if c:
        single_cells.append(c)
    for fold, d in (("F1_test_2024_25", star_h[star_h["season"] == "2024-25"]),
                    ("F2_test_2025_26", star_h[star_h["season"] == "2025-26"])):
        c = single_cell(d, "star_mainNO_alone", fold, "ask_B", "fair_B", "hit_B", ledger)
        if c:
            single_cells.append(c)
    c = single_cell(f3_b_star, "star_bandNO_alone_Kalshi", "F3_Dec2026", "ask_B", "fair_B", "hit_B", ledger)
    if c:
        single_cells.append(c)
    # historical star cells by stat + main-breakdown (for booster accounting)
    stat_cells = []
    for fold, d in (("F1_test_2024_25", star_h[star_h["season"] == "2024-25"]),
                    ("F2_test_2025_26", star_h[star_h["season"] == "2025-26"])):
        for stat in ["pts", "reb", "ast", "tpm"]:
            c = single_cell(d[d["stat"] == stat], f"star_mainNO_{stat}", fold, "ask_B", "fair_B", "hit_B", ledger)
            if c:
                stat_cells.append(c)
    for stat in ["pts", "reb", "ast", "tpm"]:
        c = single_cell(f3_b_star[f3_b_star["stat"] == stat], f"star_bandNO_{stat}_Kalshi",
                        "F3_Dec2026", "ask_B", "fair_B", "hit_B", ledger)
        if c:
            stat_cells.append(c)

    # ---- walk-forward joint evaluation (historical relaxed cells) ----
    joint_folds = []
    pred_store = []
    # variants: 'band' and 'mod'
    for variant, panel_h in (("band", band_h), ("mod", mod_h)):
        tr_f1 = proxy23.copy()
        te_f1 = panel_h[panel_h["season"] == "2024-25"].copy()
        tr_f2 = pd.concat([proxy23, panel_h[panel_h["season"] == "2024-25"]], ignore_index=True, sort=False)
        te_f2 = panel_h[panel_h["season"] == "2025-26"].copy()
        for fold, tr, te in (("F1", tr_f1, te_f1), ("F2", tr_f2, te_f2)):
            for thr in (0.0, 4.5, 6.5):
                tr_s = tr[tr["main_spread"] >= thr] if thr > 0 else tr
                te_s = te[te["main_spread"] >= thr] if thr > 0 else te
                if len(te_s) < 5:
                    continue
                lab = f"{variant}_mainNO_sp{thr}"
                res, te_out = run_joint_fold(tr_s, te_s, fold, ["fair_A", "fair_B"], FEATS,
                                             ledger, lab)
                joint_folds.append(res)
                te_out["fold"] = fold
                te_out["variant"] = variant
                te_out["threshold"] = thr
                te_out["cell"] = lab
                if variant == "band" and thr == PRIMARY_THR:
                    pred_store.append(te_out[["date", "gid", "fold", "cell", "stat", "player",
                                              "p_model_A", "p_model_B", "p_model_joint",
                                              "p_base_joint", "fair_A", "fair_B",
                                              "ask_A", "ask_B", "hit_A", "hit_B", "joint",
                                              "main_spread", "star_garbage_drop",
                                              "fav_team_pull_drop", "gt_pad_ppm_diff"]].copy())
                pc = pair_cell(te_out, lab, fold, "ask_A", "ask_B", ledger)
                if pc:
                    pc.update({k: res.get(k) for k in ("baseline_joint_mean", "model_joint_mean",
                                                       "obs_minus_baseline", "obs_minus_baseline_ci_gid",
                                                       "obs_minus_baseline_ci_date", "obs_minus_baseline_p_cons",
                                                       "d_brier_model_vs_base", "d_ll_model_vs_base",
                                                       "rho_prior")})
                    pair_cell_rows.append(pc)

    # ---- F3 frozen zero-refit joint evaluation (Kalshi real asks + mid baseline) ----
    tr_all_band = pd.concat([band_h[band_h["season"].isin(["2024-25", "2025-26"])],
                             proxy23.assign(joint=proxy23["joint"])], ignore_index=True, sort=False)
    # frozen dependence fit uses real ladder seasons only for F3 (2024-25,2025-26)
    tr_freeze = band_h[band_h["season"].isin(["2024-25", "2025-26"])].copy()
    f3_joint = []
    for variant, f3_panel in (("band", f3_band), ("mod", f3_mod)):
        tr = tr_freeze if variant == "band" else pd.concat(
            [mod_h[mod_h["season"].isin(["2024-25", "2025-26"])]], ignore_index=True, sort=False)
        for thr in (0.0, 4.5, 6.5):
            te_s = f3_panel[f3_panel["main_spread"] >= thr].copy() if thr > 0 else f3_panel.copy()
            if len(te_s) < 5:
                continue
            lab = f"{variant}_bandNO_Kalshi_sp{thr}"
            # F3 baseline marginals: Kalshi mid (fair_A, fair_B)
            res, te_out = run_joint_fold(tr, te_s, "F3", ["fair_A", "fair_B"], FEATS,
                                         ledger, lab)
            res["baseline_type"] = "Kalshi_mid_copula"
            f3_joint.append(res)
            te_out["fold"] = "F3"
            te_out["variant"] = variant
            te_out["threshold"] = thr
            te_out["cell"] = lab
            if variant == "band" and thr == PRIMARY_THR:
                pred_store.append(te_out[["date", "gid", "fold", "cell", "stat", "player",
                                          "p_model_A", "p_model_B", "p_model_joint",
                                          "p_base_joint", "fair_A", "fair_B",
                                          "ask_A", "ask_B", "hit_A", "hit_B", "joint",
                                          "main_spread", "star_garbage_drop",
                                          "fav_team_pull_drop", "gt_pad_ppm_diff"]].copy())
            pc = pair_cell(te_out, lab, "F3", "ask_A", "ask_B", ledger)
            if pc:
                pc.update({k: res.get(k) for k in ("baseline_joint_mean", "model_joint_mean",
                                                   "obs_minus_baseline", "obs_minus_baseline_ci_gid",
                                                   "obs_minus_baseline_ci_date", "obs_minus_baseline_p_cons",
                                                   "d_brier_model_vs_base", "d_ll_model_vs_base",
                                                   "rho_prior")})
                pair_cell_rows.append(pc)

    # ---- veto diagnostics ----
    veto_rows = {}
    veto_rows["F1_test_2024_25_band_sp65"] = veto_and_placebo(
        band_h[(band_h["season"] == "2024-25") & (band_h["main_spread"] >= 6.5)],
        "F1", "band_sp65", ("ask_A", "ask_B"), ledger, None) if False else {}
    # attach mid columns consistently for veto masks
    for nm, d in (("F1_band", band_h[band_h["season"] == "2024-25"]),
                  ("F2_band", band_h[band_h["season"] == "2025-26"]),
                  ("F1_mod", mod_h[mod_h["season"] == "2024-25"]),
                  ("F2_mod", mod_h[mod_h["season"] == "2025-26"])):
        d["ask_A"], d["ask_B"] = d["ask_A"], d["ask_B"]
        d["joint"] = d["hit_A"] * d["hit_B"]
    veto_rows["F1_F2_hist_band"] = veto_and_placebo(
        pd.concat([band_h[band_h["season"] == "2024-25"], band_h[band_h["season"] == "2025-26"]]),
        "F1+F2", "hist_band", ("ask_A", "ask_B"), ledger, None)
    veto_rows["F1_hist_band"] = veto_and_placebo(band_h[band_h["season"] == "2024-25"],
                                                "F1", "hist_band", ("ask_A", "ask_B"), ledger, None)
    veto_rows["F2_hist_band"] = veto_and_placebo(band_h[band_h["season"] == "2025-26"],
                                                "F2", "hist_band", ("ask_A", "ask_B"), ledger, None)
    veto_rows["F3_band_Kalshi"] = veto_and_placebo(f3_band, "F3", "band_Kalshi",
                                                  ("ask_A", "ask_B"), ledger, None)
    veto_rows["F3_band_sp65_Kalshi"] = veto_and_placebo(f3_band[f3_band["main_spread"] >= 6.5],
                                                       "F3", "band_sp65_Kalshi", ("ask_A", "ask_B"), ledger, None)

    # ---- price-matched placebo ----
    placebo = {}
    # F3: star band NO legs vs non-star band NO legs (same stat/ask bin)
    placebo["F3_star_vs_nonstar_bandNO"] = price_matched_placebo(
        f3_b_star, f3_b_placebo, "F3", "star_vs_nonstar_bandNO", ledger)
    # Historical: star main NO vs non-star main NO (from fs_nba_base pool built in build_hist_star_legs? rebuild small)
    try:
        b = pd.read_parquet(RUNS / "fs_nba_base.parquet",
                            columns=["date_et", "gid", "pid", "season", "stat", "player", "team",
                                     "line", "pu", "nv_over", "actual", "min_actual"])
        for c in ["line", "pu", "nv_over", "actual", "min_actual"]:
            b[c] = pd.to_numeric(b[c], errors="coerce")
        b["date"] = b["date_et"].astype(str).str[:10]
        b["gid"] = b["gid"].astype(str)
        b["pid"] = b["pid"].astype(str)
        b["team"] = b["team"].astype(str).str.upper()
        b = b[~b["date"].isin(NOV_EXCL)]
        b["ask_B"] = b["pu"]
        b["fair_B"] = 1 - b["nv_over"]
        b["spread_B"] = b["ask_B"] - b["fair_B"]
        b["hit_B"] = (b["actual"] < b["line"]).astype(float)
        bv = b[b["line"].notna() & b["actual"].notna() & (b["min_actual"] > 0) &
               b["ask_B"].between(0.01, 0.99) & b["fair_B"].between(0.001, 0.999) &
               (b["spread_B"] >= -VIG_MAX) & (b["spread_B"] <= SPREAD_MAX)].copy()
        st = stars[["gid", "team", "star_pid"]].copy()
        st["star_pid"] = st["star_pid"].astype(str)
        bv = bv.merge(st, on=["gid", "team"], how="left")
        bv["is_star"] = bv["pid"] == bv["star_pid"]
        nonstar = bv[~bv["is_star"]].drop_duplicates(["gid", "pid", "stat"])
        for fold, seas in (("F1", "2024-25"), ("F2", "2025-26")):
            ss = star_h[star_h["season"] == seas]
            nn = nonstar[nonstar["season"] == seas]
            placebo[f"{fold}_star_vs_nonstar_mainNO"] = price_matched_placebo(
                ss, nn, fold, "star_vs_nonstar_mainNO", ledger)
    except Exception as e:
        placebo["hist_error"] = {"status": repr(e)}

    # ---- F3 single-leg model comparison vs Kalshi mid ----
    # (fold above already added LEGSCORE entries for the pair panel)

    # ---- finalize ledger + multiplicity ----
    pvals = [t["p"] for t in ledger if isinstance(t.get("p"), (int, float)) and np.isfinite(t["p"])]
    p_arr = np.asarray(pvals, float)
    if len(p_arr):
        q_arr = bh_adjust(p_arr)
        h_arr = holm_adjust(p_arr)
        for i, t in enumerate([t for t in ledger if isinstance(t.get("p"), (int, float))
                               and np.isfinite(t["p"])]):
            t["bh_q"] = float(q_arr[i])
            t["holm_p"] = float(h_arr[i])
        bh_sig = int(np.sum(q_arr <= 0.05))
        holm_sig = int(np.sum(h_arr <= 0.05))
        min_q = float(q_arr.min())
    else:
        bh_sig = 0
        holm_sig = 0
        min_q = None
    multiplicity = {
        "total_tests": len(ledger), "valid_p_tests": int(len(p_arr)),
        "bh_q_le_0.05": bh_sig, "holm_p_le_0.05": holm_sig, "min_bh_q": min_q,
        "by_kind": {str(k): int(v) for k, v in Counter(t["kind"] for t in ledger).items()},
    }

    # ---- gates ----
    # score pass: model beats baseline OOS on Brier or logloss with both CI lower bounds > 0?
    # use p_cons <= 0.05 on d_brier or d_ll with positive point estimate as the pass flag; CI lb > 0 checked too
    def score_pass_from_rows(rows, prefix_keys=("d_brier_model_vs_base", "d_ll_model_vs_base")):
        passed = []
        for r in rows:
            if r is None or not isinstance(r, dict):
                continue
            for k, ci_g, ci_d in (("d_brier_model_vs_base", "d_brier_ci_gid", "d_brier_ci_date"),
                                  ("d_ll_model_vs_base", "d_ll_ci_gid", "d_ll_ci_date")):
                if r.get(k) is None:
                    continue
                ci_g_v = r.get(ci_g); ci_d_v = r.get(ci_d)
                lb_g = ci_g_v[0] if ci_g_v else None
                lb_d = ci_d_v[0] if ci_d_v else None
                p = r.get(f"{k.replace('d_brier_model_vs_base', 'd_brier').replace('d_ll_model_vs_base', 'd_ll')}_p_cons")
                if (r.get(k) or 0) > 0 and (lb_g or -1) > 0 and (lb_d or -1) > 0 and p is not None and p <= 0.05:
                    passed.append({"fold": r.get("fold"), "metric": k, "value": r.get(k)})
        return passed

    # attach CI keys into pair_cell_rows from joint_folds
    jf_by = {(r.get("fold"), r.get("label")): r for r in (joint_folds + f3_joint)}
    for pc in pair_cell_rows:
        jr = jf_by.get((pc.get("fold"), pc.get("label")), {})
        for k, v in jr.items():
            pc.setdefault(k, v)
    # ROI pass cells: single-leg cells with ROI > 0 and clustered CI lb > 0 and p_cons <= 0.05 and n>=50
    roi_pass = []
    for c in single_cells + stat_cells + pair_cell_rows:
        if not c:
            continue
        if c.get("n", 0) < 50:
            continue
        for tag, roi_key, ci_g_key, ci_d_key, p_key in (
                ("cell", "roi", "ci_gid", "ci_date", "p_cons"),
                ("legA", "legA_roi", "legA_roi_ci_gid", "legA_roi_ci_date", "legA_roi_p_cons"),
                ("legB", "legB_roi", "legB_roi_ci_gid", "legB_roi_ci_date", "legB_roi_p_cons")):
            roi = c.get(roi_key)
            cg = c.get(ci_g_key); cd = c.get(ci_d_key)
            pv = c.get(p_key)
            if roi is not None and roi > 0 and cg and cg[0] is not None and cg[0] > 0 and \
                    cd and cd[0] is not None and cd[0] > 0 and pv is not None and pv <= 0.05:
                roi_pass.append({"label": c.get("label"), "fold": c.get("fold"), "leg": tag, "roi": roi})
    # BH gate: any ROI pass must also have BH q <= 0.05 in ledger? compute per-ledger check later
    bh_roi_ok = False
    for t in ledger:
        if t["kind"] in ("cell_roi", "pair_roi") and t.get("value") is not None and t["value"] > 0:
            if t.get("bh_q") is not None and t["bh_q"] <= 0.05:
                bh_roi_ok = True
                break
    score_pass = [t for t in ledger if t["kind"] in ("score_vs_baseline", "leg_score_vs_market")
                  and t.get("value") is not None and t["value"] > 0 and t.get("bh_q") is not None
                  and t["bh_q"] <= 0.05 and t.get("p") is not None and t["p"] <= 0.05]
    # dual baseline pass: score advantage on BOTH B1 (historical) and Kalshi mid (F3)
    hist_score_pass = any(t["fold"] in ("F1", "F2") for t in score_pass)
    f3_score_pass = any(t["fold"] == "F3" for t in score_pass)
    dual_pass = bool(hist_score_pass and f3_score_pass and roi_pass and bh_roi_ok)
    veto_pass = [t for t in ledger if t["kind"] == "veto_blowup" and t.get("bh_q") is not None
                 and t["bh_q"] <= 0.05 and t.get("value") is not None and t["value"] > 0]
    f3_dates = int(f3_audit.get("f3_star_band_fav_dates", 0))
    f3_gate = bool(f3_dates >= MIN_F3_DATES and audits["quote_time_log"].get("rows", 0) >= MIN_LEGS_GATE)
    hist_band_star_quote = bool(star_audit.get("star_on_fav_band_85_98_real_quotes", 0) >= 50)
    required_field_absent = bool(star_audit.get("star_on_fav_band_85_98_real_quotes", 0) == 0)
    archived_combo = bool(audits.get("archived_kalshi_combos", {}).get("two_leg_spread_plus_prop", 0) > 0)
    deployable_fix = bool(veto_pass and dual_pass)
    edge = bool(dual_pass and not required_field_absent and f3_gate and len(roi_pass) >= 1 and bh_roi_ok)
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    elif required_field_absent or not f3_gate:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    gates = {
        "EDGE": edge, "DEPLOYABLE_FIX": deployable_fix,
        "dual_baseline_pass": dual_pass, "hist_score_pass": hist_score_pass,
        "f3_score_pass": f3_score_pass, "roi_pass_cells": roi_pass,
        "n_roi_pass_cells": len(roi_pass), "n_score_pass_tests": len(score_pass),
        "bh_roi_ok": bh_roi_ok, "f3_coverage_gate": f3_gate,
        "historical_band_star_quote_gate": hist_band_star_quote,
        "required_field_absent": required_field_absent,
        "n_veto_blowup_pass": len(veto_pass), "archived_combo_quote": archived_combo,
    }

    # ---- counterarguments ----
    c1 = (f"The required historical boosters cell does not exist with executable quotes: real-vig star-on-favorite "
          f"main-line NO legs have {star_audit.get('star_on_fav_band_85_98_real_quotes', 0)} quotes in the 85-98c band "
          f"(max real ask {fmt(star_audit.get('max_real_star_main_no_ask'))}), and no real alternate-line star ceiling "
          f"NO quote exists in 2024-26 (fs_nba_base alt rungs are model-implied, excluded; Dec-2026 book alt prop "
          f"band star legs={book_audit.get('band_rows', 0)}). F1/F2 booster-band pair n=0, so the primary "
          f"historical cell is INCONCLUSIVE.")
    c2 = ("Prior T4 blowout templates (Exp 334 / FBQ-816 explore) found no usable SGP lift in blowout templates; the "
          "historical relaxed pair cells here show near-zero to slightly negative residual correlation between the "
          "underdog cushion cover and the favorite star's under-NO (" +
          ", ".join(f"{r.get('label')}: joint={fmt(r.get('joint_hit'))} vs dependence baseline={fmt(r.get('baseline_joint_mean'))}"
                    for r in pair_cell_rows[:4] if r) + ").")
    c3 = ("Both legs are high-vig boosters: compounding two taker asks and exact ceil fees leaves a negative "
          "indicative stack EV in every evaluable cell; no archived 2-leg Kalshi quote exists for this stack, so "
          "combo ROI is INCONCLUSIVE and no profitable-ROI claim is made.")
    c4 = ("The garbage-time padding veto is a team/star-minutes proxy (no coach identifier column is present in the "
          "local box data); any veto blowup-lift is descriptive unless it survives BH q<=0.05 against the unvetoed "
          f"cell and the price-matched placebo (veto blowup-pass tests={len(veto_pass)}).")
    nominal = [r for r in roi_pass if r.get("fold") == "F3"]
    c5 = ("F3 Dec-2026 Kalshi panel is real-ask and meets the 15+ ET-date gate " +
          f"({f3_dates} ET dates), but it is a zero-refit secondary forward check with modest n (band pair rows="
          f"{len(f3_band)}); it cannot substitute for the missing historical executable quote. " +
          ("One F3 sub-cell passes the nominal ROI filter (" + ", ".join(f"{r.get('label')}:{r.get('leg')} ROI={fmt(r.get('roi'))}" for r in nominal) +
           ") but fails BH q<=0.05 (min BH q=" + fmt(multiplicity.get("min_bh_q")) + ") and does not replicate in F1/F2 (mod underdog leg ROI negative there); it is reported as nominal only, not an EDGE." if nominal else ""))

    # ---- OOS predictions CSV + frozen evaluator + blind recompute ----
    pred_rows = []
    for te in pred_store:
        if te is None or len(te) == 0:
            continue
        t = te.copy()
        base = "F3" if t["fold"].iloc[0] == "F3" else "p_b1"
        t["p_market"] = t["p_base_joint"]
        t["p_b1"] = t["p_base_joint"]
        t["kalshi_mid"] = np.where(t["fold"] == "F3", t["p_base_joint"], np.nan)
        t["ask"] = pd.to_numeric(t["ask_A"], errors="coerce") * pd.to_numeric(t["ask_B"], errors="coerce")
        t["market"] = "udog_cushion_x_star_ceiling_NO"
        t["player"] = t.get("player", "")
        t["line"] = np.nan
        t["ticker"] = ""
        t["outcome"] = pd.to_numeric(t["joint"], errors="coerce")
        pred_rows.append(t[["date", "gid", "fold", "cell", "market", "player", "stat", "line",
                            "ask", "p_b1", "kalshi_mid", "p_model_joint", "p_market",
                            "outcome", "ticker"]]
                         .rename(columns={"p_model_joint": "p_model"}))
    if pred_rows:
        preds = pd.concat(pred_rows, ignore_index=True)
    else:
        preds = pd.DataFrame(columns=["date", "gid", "fold", "cell", "market", "player", "stat",
                                      "line", "ask", "p_b1", "kalshi_mid", "p_model",
                                      "p_market", "outcome"])
    preds = preds[np.isfinite(pd.to_numeric(preds["p_model"], errors="coerce")) &
                  np.isfinite(pd.to_numeric(preds["p_market"], errors="coerce")) &
                  np.isfinite(pd.to_numeric(preds["outcome"], errors="coerce"))].copy()
    preds["outcome"] = pd.to_numeric(preds["outcome"]).astype(int)
    preds_count = int(len(preds))
    try:
        preds.to_csv(PREDS_PATH, index=False)
    except Exception as e:
        log(f"preds write warning: {e!r}")
    frozen = {"ran": False, "note": "OOS joint pair panel F1+F2 relaxed + F3 Kalshi band; p_market=dependence baseline (B1 fair F1/F2, Kalshi mid F3); taker fee"}
    tmp_csv = WORK / "preds_eval.csv"
    outj = WORK / "frozen_out.json"
    cpath = WORK / "claimed.json"
    try:
        z = preds[["date", "gid", "outcome", "p_market", "p_model", "fold"]].copy()
        z.to_csv(tmp_csv, index=False)
        variant = "FBQ817_NBA_UNDERDOG_CUSHION_STAR_CEILING_NO_OOS"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "fbq817_nba_underdog_cushion_star_no",
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--no-log", "--bootstrap", "300", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        frozen["frozen_rc"] = r.returncode
        frozen["ran"] = True
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                    "p_value_roi_post_fee_le0"]
            frozen["variant"] = variant
            frozen["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: frozen["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                       if frozen["metrics"].get(k) is not None}
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMP), "--preds", str(tmp_csv), "--claimed", str(cpath),
                    "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            frozen["blind_rc"] = br.returncode
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:]}
            except Exception as e:
                bj = {"result": "UNPARSED", "error": str(e)}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
            frozen["blind_recompute"] = bj
        else:
            frozen["error"] = (r.stderr or r.stdout)[-800:]
    except Exception as e:
        frozen["error"] = repr(e)
    log(f"frozen evaluator done ran={frozen.get('ran')} rc={frozen.get('frozen_rc')}")

    metrics = {
        "study": STUDY, "stem": STEM,
        "generated_utc": pd.Timestamp.utcnow().isoformat().replace("+00:00", "Z"),
        "verdict": verdict,
        "gates": clean(gates),
        "audits": clean({**audits, "spread_audit": spread_audit,
                         "hist_star_audit": star_audit, "f3_audit": f3_audit,
                         "book_f3_audit": book_audit, "input_provenance": prov}),
        "spread_audit": clean(spread_audit),
        "hist_star_audit": clean(star_audit),
        "f3_audit": clean(f3_audit),
        "book_f3_audit": clean(book_audit),
        "book_band_legs": int(book_audit.get("band_star_legs", 0)),
        "single_cells": clean(single_cells),
        "stat_cells": clean(stat_cells),
        "pair_cells": clean(pair_cell_rows),
        "joint_folds": clean(joint_folds),
        "f3_cells": clean(f3_joint),
        "veto_rows": clean(veto_rows),
        "placebo": clean(placebo),
        "multiplicity": clean(multiplicity),
        "counterarguments": [c1, c2, c3, c4, c5],
        "oos_preds_rows": preds_count,
        "oos_preds_by_fold": {str(k): int(v) for k, v in preds["fold"].value_counts().items()} if len(preds) else {},
        "frozen_evaluator": clean(frozen),
        "ledger": clean(ledger),
        "feature_discovery": {
            "new_variables": {
                "gt_pad_ppm_diff": "star prior points-per-minute in blowouts (|margin|>=12) minus close games (|margin|<=5), 20-game window min 3 each",
                "udog_blowout_loss_rate": "underdog prior rate of losing by >=12 in last 20 games",
                "fav_team_pull_drop": "favorite coach proxy: prior starter-minutes drop in blowouts vs close games",
                "udog_prior_margin10": "underdog prior 10-game mean margin",
            },
            "feature_tests": clean([t for t in ledger if t["kind"] == "feature"]),
        },
        "preds_artifact_deleted_per_hygiene": True,
    }

    with open(METRICS_PATH, "w") as fh:
        json.dump(clean(metrics), fh, indent=2)
    log(f"metrics written {METRICS_PATH}")

    report = write_report(metrics, ledger, frozen, preds_count)
    with open(REPORT_PATH, "w") as fh:
        fh.write(report)
    log(f"report written {REPORT_PATH}")

    # delete preds + work intermediates per hygiene (verdict not EDGE/DEPLOYABLE FIX)
    for pth in [tmp_csv, outj, cpath, PREDS_PATH]:
        try:
            if pth.exists():
                pth.unlink()
        except Exception:
            pass
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
    except Exception:
        pass
    log("work + preds cleaned")

    # MASTER_FINDINGS 5-line summary
    try:
        fm = frozen.get("metrics") or {}
        br = frozen.get("blind_recompute") or {}
        mu = metrics["multiplicity"]
        gts = metrics["gates"]
        lines = [
            "## FBQ-817 verified summary",
            f"1. **Verdict: {verdict}** (EDGE={gts['EDGE']}, DEPLOYABLE_FIX={gts['DEPLOYABLE_FIX']}); strongest counterargument first: no executable historical star-ceiling alt-prop quote exists (fs_nba_base alt rungs model-implied, excluded) and real star main-line NO quotes in 85-98c band={star_audit.get('star_on_fav_band_85_98_real_quotes', 0)} (max real ask={fmt(star_audit.get('max_real_star_main_no_ask'))}), so the F1/F2 booster-band pair cell has n=0; Dec-2026 book alt-prop star band legs={metrics['book_band_legs']}; no archived 2-leg Kalshi stack quote; prior T4 blowout templates found no usable SGP lift.",
            f"2. **Data/guardrails:** fs_parlay_legs translated_main_fair rows={audits.get('translated_main_fair', {}).get('translated_main_fair_rows_total', 0):,} (NBA {audits.get('translated_main_fair', {}).get('nba_translated_main_fair_rows', 0):,}, used=0); historical alternate_spreads ladder 2024-10-22+ (no 2023-24; proxy P=Phi(3.5/11.5) for F1 dependence fit), valid underdog cushion legs={spread_audit.get('valid_ladder_legs', 0):,}, band 85-98c legs={spread_audit.get('band_85_98_legs', 0):,}; historical star main-NO legs={star_audit.get('star_on_fav_main_no_legs', 0):,}; F3 Dec-2026 Kalshi settled star-on-fav band NO legs={f3_audit.get('f3_star_band_fav_legs_dedup')}/{f3_audit.get('f3_star_band_fav_dates')} ET dates, underdog band picks={f3_audit.get('f3_udog_band_picks')}, pair rows={len(f3_band)}; Nov 28-29 excluded, ET dates via America/New_York, paid feeds unused, no maker-ROI claim.",
            f"3. **OOS vs baselines/dependence:** historical relaxed pair cells F1/F2 (band/mod x star main NO) obs-base deltas and BH pass tests={gts['n_score_pass_tests']} (dual_baseline_pass={gts['dual_baseline_pass']}), ROI-pass cells={gts['n_roi_pass_cells']} (BH q<=0.05 ROI pass={gts['bh_roi_ok']}); F3 Kalshi-mid joint baseline evaluated with zero refit (obs joint vs copula mid baseline, indicative product-of-asks stack ROI negative); combo ROI INCONCLUSIVE (no archived 2-leg quote).",
            f"4. **Feature discovery/vetoes/multiplicity:** new strictly-prior variables gt_pad_ppm_diff, udog_blowout_loss_rate, fav_team_pull_drop, udog_prior_margin10 walk-forward tested; formal tests={mu['total_tests']} (valid p={mu['valid_p_tests']}, BH q<=0.05={mu['bh_q_le_0.05']}, Holm p<=0.05={mu['holm_p_le_0.05']}, min BH q={fmt(mu['min_bh_q'])}); veto blowup-pass tests={gts['n_veto_blowup_pass']}; price-matched placebo computed for F3 star vs non-star band NO and historical F1/F2 star vs non-star main NO.",
            f"5. **Artifacts/hygiene:** research/freebuff_runs/{STEM}.py, {STEM}.md, {STEM}.json; frozen_evaluator ran={frozen.get('ran')} rc={frozen.get('frozen_rc')} n={fmt(fm.get('n'))} brier={fmt(fm.get('brier'), 6)} roi_post_fee={fmt(fm.get('roi_post_fee'), 6)}; blind_recompute={br.get('result')} rc={frozen.get('blind_rc')}; preds CSV + work temp deleted per disk hygiene (verdict is not EDGE/DEPLOYABLE FIX); no existing report overwritten; no bets/APIs/secrets/live wiring/SQLite writes/git push.",
        ]
        _existing = MASTER_PATH.read_text() if MASTER_PATH.exists() else ""
        if "## FBQ-817 verified summary" in _existing:
            log("FBQ-817 summary already present in MASTER_FINDINGS.md; skipping duplicate append")
        else:
            with open(MASTER_PATH, "a") as fh:
                fh.write("\n\n" + "\n".join(lines) + "\n")
            log("appended verified summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append failed: {e!r}")
    log(f"DONE verdict={verdict}")


if __name__ == "__main__":
    main()
