#!/usr/bin/env python3
"""FBQ-494: NBA 1Q & 1H Alt-Spread/Total Variance-Scaling Audit.

Research only.  No live wiring, no bets/APIs/secrets, no git commit/push.
Read-only SQLite only (data/odds_hist.db, research/strategy_lab/shadow_quotes.db
if present) via URI mode=ro.  All new files stay under research/freebuff_runs/.

Hypothesis: Kalshi/book 1Q and 1H NBA alt-spread/total lines may misprice
sub-game variance via naive sqrt(t) scaling from full-game closing lines.
We measure empirical sigma_1Q / sigma_1H distortion vs sqrt(t) full-game sigma
by spread and pace, then test leak-free causal variance models OOS vs a
market-close-anchored naive sqrt(t) Student-t baseline (F1/F2) and vs real
Kalshi period mids/asks (Dec-2026 F3, 15+ ET dates, real asks, spread<=0.05,
exact ceil taker fees, cluster bootstrap + BH/Holm).

CoS-064 guardrails:
  G1: translated_main_fair (fair==ask) zero-vig rows are NEVER used for ROI or
      EDGE claims.  F3 ROI uses real Kalshi period asks only.  F1/F2 use real
      full-game closing lines (DraftKings/ESPN BET close in ESPN CSV) as the
      B1_market_close anchor; no historical period quotes exist locally (ESS-002).
  G2: ET slate_date from UTC via America/New_York; full 15+ ET-date Dec-2026
      quote_time_log + results.jsonl coverage; Nov 28-29 excluded.
  G3: Any maker ROI/EDGE claim requires maker_fill_simulator.py on
      fbq404_work/shadow_sim.parquet; raw shadow_quotes.db is offloaded/read-only.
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
import warnings
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import digamma, gammaln
from scipy.stats import norm, t as tdist

warnings.filterwarnings("ignore", category=RuntimeWarning)

T0 = time.time()
STUDY = "FBQ-494"
STEM = "fbq494_nba_1q_1h_variance_scaling_ratio_alt_lines"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq494_work"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 4942026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 20
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")

PERIODS = ["1Q", "1H"]
T_MAP = {"1Q": 0.25, "1H": 0.50}
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
SPECS = ["CONST_PERIOD_T", "VAR_SPREAD_PACE", "VAR_T2735U"]
TEAM_STD = ["ATL", "BKN", "BOS", "CHA", "CHI", "CLE", "DAL", "DEN", "DET", "GS",
            "HOU", "IND", "LAC", "LAL", "MEM", "MIA", "MIL", "MIN", "NO", "NY",
            "OKC", "ORL", "PHI", "PHX", "POR", "SAC", "SA", "TOR", "UTAH", "WSH"]
NBA_CODE = {"ATL": "ATL", "BOS": "BOS", "BKN": "BKN", "CHA": "CHA", "CHI": "CHI",
            "CLE": "CLE", "DAL": "DAL", "DEN": "DEN", "DET": "DET", "GSW": "GS",
            "HOU": "HOU", "IND": "IND", "LAC": "LAC", "LAL": "LAL", "MEM": "MEM",
            "MIA": "MIA", "MIL": "MIL", "MIN": "MIN", "NOP": "NO", "NYK": "NY",
            "OKC": "OKC", "ORL": "ORL", "PHI": "PHI", "PHX": "PHX", "POR": "POR",
            "SAC": "SAC", "SAS": "SA", "TOR": "TOR", "UTA": "UTAH", "WAS": "WSH"}
F3_FAMILIES = {
    "KXNBA1QTOTAL": ("1Q", "TOTAL"),
    "KXNBA1QSPREAD": ("1Q", "SPREAD"),
    "KXNBA1HTOTAL": ("1H", "TOTAL"),
    "KXNBA1HSPREAD": ("1H", "SPREAD"),
}
ALT_GRID = {
    ("1Q", "TOTAL"): np.arange(-12.0, 12.01, 2.0),
    ("1H", "TOTAL"): np.arange(-18.0, 18.01, 2.0),
    ("1Q", "SPREAD"): np.arange(1.5, 13.51, 2.0),
    ("1H", "SPREAD"): np.arange(1.5, 19.51, 2.0),
}

NT_ESPN = ROOT / "research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv"
NBA_TG = ROOT / "data/nba_factors/team_games.pkl"
PLAYER_Q1 = ROOT / "data/nba_1q/player_q1.pkl"
SUMMARY_SLIM = ROOT / "data/nba_factors/summary_slim"
NBA_V2_SUMMARY = ROOT / "data/raw/nba_v2/summary"
NBA_V2_UPDATES = ROOT / "data/raw/nba_v2/updates"
PERIOD_DIR = ROOT / "research/strategy_lab/leg_selection_grid_data/periods"
PERIOD_SNAPS = PERIOD_DIR / "snapshots.json"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_HIST = ROOT / "data/odds_hist.db"
SHADOW_QUOTES = ROOT / "research/strategy_lab/shadow_quotes.db"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------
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


def fnum(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        v = float(x)
    except Exception:
        return "-"
    if not math.isfinite(v):
        return "-"
    if pct:
        return f"{100.0*v:+.{nd}f}%"
    return f"{v:.{nd}f}"


def ci_str(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    if pct:
        return f"[{100.0*ci[0]:+.{nd}f}%, {100.0*ci[1]:+.{nd}f}%]"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def utc_to_et_date(raw):
    try:
        d = pd.Timestamp(raw)
        if d.tzinfo is None:
            d = d.tz_localize("UTC")
        return d.tz_convert("America/New_York").strftime("%Y-%m-%d")
    except Exception:
        return str(raw)[:10]


def epoch_to_et_date(ts):
    return datetime.fromtimestamp(int(ts), tz=ET).strftime("%Y-%m-%d")


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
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
    order = np.argsort(pv, kind="mergesort")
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
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    return codes.astype(np.int64), len(uniq)


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    codes, C = _factorize(clusters)
    if C < 3 or len(profit) < 10 or cost.sum() <= 0:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    P = np.bincount(codes, weights=profit, minlength=C)
    Cs = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    Pb = P[idx].sum(1)
    Cb = Cs[idx].sum(1)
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
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    num = S[idx].sum(1)
    den = N[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                p_improve=float(p_hi), n_clusters=int(C))


TESTS = []
_SEED_CTR = [0]


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def md_table(headers, rows):
    L = ["| " + " | ".join(headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def parse_event_code_pair(code):
    """Kalshi NBA event code -> (away_espn, home_espn)."""
    try:
        for i in range(2, len(code) - 1):
            l, r = code[:i], code[i:]
            if l in NBA_CODE and r in NBA_CODE:
                if NBA_CODE[l] != NBA_CODE[r]:
                    return NBA_CODE[l], NBA_CODE[r]
    except Exception:
        pass
    return None


def spread_suffix_team(suffix):
    m = re.match(r"([A-Z]+)(\d+)$", str(suffix))
    if not m:
        return None
    return NBA_CODE.get(m.group(1))


# ---------------------------------------------------------------------------
# Historical data: 1Q from player_q1, 1H from summary_slim (2025-26 only)
# ---------------------------------------------------------------------------
def parse_summary_slim():
    rows = []
    for f in glob.glob(str(SUMMARY_SLIM / "*.json")):
        try:
            d = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        comps = d.get("competitors", [])
        if len(comps) != 2:
            continue
        rec = dict(gid=str(d.get("id")), date_utc=d.get("date"))
        ok = True
        for x in comps:
            ha = x.get("homeAway")
            ab = x.get("abbr")
            ls = []
            for y in x.get("linescores", []):
                try:
                    ls.append(float(y["displayValue"]))
                except Exception:
                    pass
            if len(ls) < 4 or ha not in ("home", "away") or not ab:
                ok = False
                break
            rec[ha] = ab
            rec[ha + "_score"] = float(x.get("score", sum(ls)))
            rec[ha + "_q1"] = ls[0]
            rec[ha + "_h1"] = ls[0] + ls[1]
        if ok:
            rows.append(rec)
    return pd.DataFrame(rows)


def load_historical_panel():
    log("loading historical NBA panel (2023-24..2025-26) ...")
    x = pd.read_csv(NT_ESPN).rename(columns={
        "event_id": "gid", "game_date": "date", "season": "season_label",
        "home_team": "home_team", "away_team": "away_team",
        "home_score": "home_score", "away_score": "away_score",
    })
    x["gid"] = x["gid"].astype(str)
    for c in ["home_score", "away_score", "home_spread", "total"]:
        x[c] = pd.to_numeric(x[c], errors="coerce")
    n_before = len(x)
    x = x[x["season_label"].isin(ALL_HIST) & x["home_score"].notna()
          & x["away_score"].notna() & x["home_spread"].notna()
          & x["total"].notna()].copy()
    x["date"] = x["date"].astype(str).str[:10]
    # Q1 team points from player_q1
    q = pd.read_pickle(PLAYER_Q1)
    q = q[q["team"].isin(TEAM_STD) & q["game_id"].notna()].copy()
    q["game_id"] = q["game_id"].astype(str)
    qg = q.groupby(["game_id", "team"], as_index=False).agg(
        q1_pts=("points", "sum"), full_pts_p=("full_points", "sum"))
    x = x.merge(qg.rename(columns={"game_id": "gid", "team": "home_team",
                                   "q1_pts": "home_q1"}),
                on=["gid", "home_team"], how="left")
    x = x.merge(qg.rename(columns={"game_id": "gid", "team": "away_team",
                                   "q1_pts": "away_q1"}),
                on=["gid", "away_team"], how="left")
    # 1H from summary_slim (2025-26 only)
    ss = parse_summary_slim()
    ss2 = ss.set_index("gid")
    x["h1_home"] = x["gid"].map(ss2["home_h1"]) if len(ss2) else np.nan
    x["h1_away"] = x["gid"].map(ss2["away_h1"]) if len(ss2) else np.nan
    q1_ss_home = x["gid"].map(ss2["home_q1"]) if len(ss2) else np.nan
    q1_ss_away = x["gid"].map(ss2["away_q1"]) if len(ss2) else np.nan
    vmask = q1_ss_home.notna() & q1_ss_away.notna() & x["home_q1"].notna() & x["away_q1"].notna()
    if vmask.any():
        d1 = (x.loc[vmask, "home_q1"] - q1_ss_home[vmask]).abs()
        d2 = (x.loc[vmask, "away_q1"] - q1_ss_away[vmask]).abs()
        val = dict(n=int(vmask.sum()),
                   exact_team_q1_match=float(((d1 == 0) & (d2 == 0)).mean()),
                   mean_abs_diff=float(pd.concat([d1, d2]).mean()),
                   max_abs_diff=float(pd.concat([d1, d2]).max()))
    else:
        val = {}
    x["h1_home"] = pd.to_numeric(x["h1_home"], errors="coerce")
    x["h1_away"] = pd.to_numeric(x["h1_away"], errors="coerce")
    for c in ["home_q1", "away_q1"]:
        x[c] = pd.to_numeric(x[c], errors="coerce")
    x["y_q1_tot"] = x["home_q1"] + x["away_q1"]
    x["y_q1_mar"] = x["home_q1"] - x["away_q1"]
    x["y_h1_tot"] = x["h1_home"] + x["h1_away"]
    x["y_h1_mar"] = x["h1_home"] - x["h1_away"]
    x["full_total"] = x["home_score"] + x["away_score"]
    x["full_margin"] = x["home_score"] - x["away_score"]
    x["total_line"] = x["total"]
    x["spread_line"] = x["home_spread"]
    for per, t in T_MAP.items():
        suf = "q1" if per == "1Q" else "h1"
        x[f"mu0_tot_{per}"] = x["total_line"] * t
        x[f"mu0_home_mar_{per}"] = -x["spread_line"] * t
        x[f"r_tot_{per}"] = x[f"y_{suf}_tot"] - x[f"mu0_tot_{per}"]
        x[f"r_mar_{per}"] = x[f"y_{suf}_mar"] - x[f"mu0_home_mar_{per}"]
    x["r_full_tot"] = x["full_total"] - x["total_line"]
    x["r_full_mar"] = x["full_margin"] + x["spread_line"]
    data_audit = dict(
        games_by_season={str(k): int(v) for k, v in x["season_label"].value_counts().sort_index().items()},
        n_games=int(len(x)), n_input_rows=int(n_before),
        q1_coverage_by_season={str(k): int(v) for k, v in
                               x.groupby("season_label")["y_q1_tot"].apply(lambda s: s.notna().sum()).items()},
        h1_coverage_by_season={str(k): int(v) for k, v in
                               x.groupby("season_label")["y_h1_tot"].apply(lambda s: s.notna().sum()).items()},
        q1_validation_player_q1_vs_summary_slim_2025_26=val,
        dropped_missing_lines=dict(n=int(n_before - len(x)),
                                   note="1 game (2024-11-04 UTAH@CHI) dropped: missing closing total/spread in ESPN CSV"),
        h1_hist_note=("summary_slim has linescores only for 2025-26 (1231 games); "
                      "2023-24/2024-25 1H team scores are absent locally, so historical 1H F1/F2 "
                      "OOS is not estimable; 1H empirical ratio (2025-26) and F3 are reported."),
    )
    log(f"historical rows={len(x)} seasons={data_audit['games_by_season']} q1_val={val}")
    return x, data_audit


# ---------------------------------------------------------------------------
# 2026-27 game log from summary + updates (ET dates)
# ---------------------------------------------------------------------------
def parse_2026_27_games():
    log("parsing 2026-27 NBA games/linescores (summary + updates, ET dates) ...")
    games = {}

    def add_event(eid, date_utc, comps):
        if len(comps) != 2 or not date_utc:
            return
        try:
            ts = pd.Timestamp(str(date_utc).replace("Z", "+00:00"))
            if ts.tzinfo is None:
                ts = ts.tz_localize("UTC")
            et = ts.tz_convert("America/New_York").strftime("%Y-%m-%d")
        except Exception:
            return
        teams = {}
        for x in comps:
            ha = x.get("homeAway")
            ab = (x.get("team") or {}).get("abbreviation") or x.get("abbr")
            ls = []
            for y in (x.get("linescores") or []):
                try:
                    ls.append(float(y.get("displayValue")))
                except Exception:
                    pass
            if ha not in ("home", "away") or not ab or len(ls) < 4:
                return
            try:
                sc = float(x.get("score", sum(ls)))
            except Exception:
                sc = float(sum(ls))
            teams[ha] = (str(ab).upper(), sc, ls)
        gid = str(eid)
        games[gid] = dict(gid=gid, date=et, date_utc=str(date_utc),
                          home=teams["home"][0], away=teams["away"][0],
                          home_score=teams["home"][1], away_score=teams["away"][1],
                          home_ls=teams["home"][2], away_ls=teams["away"][2],
                          season_label="2026-27")

    for f in glob.glob(str(NBA_V2_SUMMARY / "*.json")):
        try:
            d = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        c = ((d.get("header") or {}).get("competitions") or [{}])[0]
        eid = (d.get("header") or {}).get("id") or d.get("id")
        add_event(eid, c.get("date") or d.get("date"), c.get("competitors") or [])
    n_sum = len(games)
    for f in glob.glob(str(NBA_V2_UPDATES / "*/*.json")):
        try:
            d = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        for e in d.get("events", []):
            c = (e.get("competitions") or [{}])[0]
            add_event(e.get("id"), e.get("date"), c.get("competitors") or [])
    df = pd.DataFrame(list(games.values()))
    log(f"2026-27 games: summary={n_sum} union={len(df)} ET date range={df['date'].min()}..{df['date'].max()}")
    return df


# ---------------------------------------------------------------------------
# Unified team-game log + strictly causal rolling features
# ---------------------------------------------------------------------------
STAT_FEATS = ["pace_mean", "pace_sd", "margin_mean", "margin_sd", "total_sd",
              "blowout_rate", "close_rate", "q1_share", "q1_total_mean",
              "h1_total_mean", "tp_rate", "fta_rate", "starter_min",
              "bench_share", "q4_close_starter_min"]

FEAT_SPREAD_PACE = ["abs_spread", "pace", "total_line", "spread_x_pace", "pace_x_total"]
FEAT_T2735U = ["q1_share", "q1_total_mean", "h1_total_mean", "blowout_rate",
               "close_rate", "margin_sd", "total_sd", "tp_rate", "fta_rate",
               "starter_min", "bench_share", "q4_close_starter_min",
               "rest_diff", "b2b_any", "q1_share_x_spread"]
FEAT_FULL = []
for _x in FEAT_SPREAD_PACE + FEAT_T2735U:
    if _x not in FEAT_FULL:
        FEAT_FULL.append(_x)


def build_team_game_log(hist, games_2026, ss):
    log("building unified team-game log (2023-24..2026-27) ...")
    tg = pd.read_pickle(NBA_TG)
    tg = tg[tg["season"].isin([2023, 2024, 2025]) & tg["team"].isin(TEAM_STD)].copy()
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
    tg["season_label"] = tg["season"].map(smap)
    tg["gid"] = tg["gid"].astype(str)
    tg["date"] = tg["date"].astype(str).str[:10]
    tg["team"] = tg["team"].astype(str)
    tg["opp"] = tg["opp"].astype(str)
    for c in ["pts", "opp_pts", "fga", "tpa", "fta", "starter_min", "bench_min",
              "bench_share", "q4_close_starter_min", "margin"]:
        if c in tg.columns:
            tg[c] = pd.to_numeric(tg[c], errors="coerce")
    if "margin" not in tg.columns:
        tg["margin"] = tg["pts"] - tg["opp_pts"]
    # player_q1 team q1 points
    q = pd.read_pickle(PLAYER_Q1)
    q = q[q["team"].isin(TEAM_STD) & q["game_id"].notna()].copy()
    q["game_id"] = q["game_id"].astype(str)
    qg = q.groupby(["game_id", "team"], as_index=False)["points"].sum().rename(
        columns={"game_id": "gid", "team": "team", "points": "q1_for"})
    tg = tg.merge(qg, on=["gid", "team"], how="left")
    tg = tg.merge(qg.rename(columns={"team": "opp", "q1_for": "q1_opp"}),
                  on=["gid", "opp"], how="left")
    # 2025-26 H1 team points from summary_slim
    ss_map = {}
    for r in ss.itertuples(index=False):
        ss_map[(str(r.gid), str(r.home))] = getattr(r, "home_h1", np.nan)
        ss_map[(str(r.gid), str(r.away))] = getattr(r, "away_h1", np.nan)
    tg["h1_for"] = [ss_map.get((g, t), np.nan) for g, t in zip(tg["gid"], tg["team"])]
    tg["h1_opp"] = [ss_map.get((g, o), np.nan) for g, o in zip(tg["gid"], tg["opp"])]
    tg["q1_tot"] = tg["q1_for"] + tg["q1_opp"]
    tg["h1_tot"] = tg["h1_for"] + tg["h1_opp"]
    tg["home"] = pd.to_numeric(tg.get("home", 0), errors="coerce").fillna(0).astype(int)
    # 2026-27 rows
    rows = []
    for r in games_2026.itertuples(index=False):
        hls = list(r.home_ls); als = list(r.away_ls)
        hq1, aq1 = hls[0], als[0]
        hh1, ah1 = hls[0] + hls[1], als[0] + als[1]
        rows.append(dict(gid=r.gid, team=r.home, opp=r.away, home=1, date=r.date,
                         season_label="2026-27", pts=float(r.home_score),
                         opp_pts=float(r.away_score), margin=float(r.home_score - r.away_score),
                         q1_for=hq1, q1_opp=aq1, h1_for=hh1, h1_opp=ah1,
                         q1_tot=hq1 + aq1, h1_tot=hh1 + ah1))
        rows.append(dict(gid=r.gid, team=r.away, opp=r.home, home=0, date=r.date,
                         season_label="2026-27", pts=float(r.away_score),
                         opp_pts=float(r.home_score), margin=float(r.away_score - r.home_score),
                         q1_for=aq1, q1_opp=hq1, h1_for=ah1, h1_opp=hh1,
                         q1_tot=hq1 + aq1, h1_tot=hh1 + ah1))
    f26 = pd.DataFrame(rows)
    for c in ["fga", "tpa", "fta", "starter_min", "bench_min", "bench_share",
              "q4_close_starter_min"]:
        if c not in f26.columns:
            f26[c] = np.nan
    keep_cols = ["gid", "team", "opp", "home", "date", "season_label", "pts", "opp_pts",
                 "margin", "q1_for", "q1_opp", "q1_tot", "h1_for", "h1_opp", "h1_tot",
                 "fga", "tpa", "fta", "starter_min", "bench_min", "bench_share",
                 "q4_close_starter_min"]
    tg2 = pd.concat([tg[keep_cols], f26[keep_cols]], ignore_index=True)
    tg2["date_dt"] = pd.to_datetime(tg2["date"], errors="coerce")
    tg2 = tg2.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
    # raw current-game quantities
    with np.errstate(divide="ignore", invalid="ignore"):
        tg2["cur_total"] = tg2["pts"] + tg2["opp_pts"]
        tg2["cur_margin"] = tg2["pts"] - tg2["opp_pts"]
        tg2["cur_q1_share"] = np.where(tg2["pts"] > 0, tg2["q1_for"] / tg2["pts"], np.nan)
        tg2["cur_tp_rate"] = np.where(tg2["fga"] > 0, tg2["tpa"] / tg2["fga"], np.nan)
        tg2["cur_fta_rate"] = np.where(tg2["fga"] > 0, tg2["fta"] / tg2["fga"], np.nan)
        tg2["cur_blowout"] = (tg2["cur_margin"].abs() >= 15).astype(float)
        tg2["cur_close"] = (tg2["cur_margin"].abs() <= 5).astype(float)
    # causal prior means/stds per team (non-null expanding history)
    feat_cols = STAT_FEATS + ["rest_days", "b2b"]
    for c in feat_cols:
        tg2[c] = np.nan
    # fast array-based causal prior computation
    arr_date = tg2["date_dt"].to_numpy()
    arr_total = pd.to_numeric(tg2["cur_total"], errors="coerce").to_numpy(float)
    arr_margin = pd.to_numeric(tg2["cur_margin"], errors="coerce").to_numpy(float)
    arr_q1_share = pd.to_numeric(tg2["cur_q1_share"], errors="coerce").to_numpy(float)
    arr_q1_tot = pd.to_numeric(tg2["q1_tot"], errors="coerce").to_numpy(float)
    arr_h1_tot = pd.to_numeric(tg2["h1_tot"], errors="coerce").to_numpy(float)
    arr_tp = pd.to_numeric(tg2["cur_tp_rate"], errors="coerce").to_numpy(float)
    arr_fta = pd.to_numeric(tg2["cur_fta_rate"], errors="coerce").to_numpy(float)
    arr_starter = pd.to_numeric(tg2["starter_min"], errors="coerce").to_numpy(float)
    arr_bench = pd.to_numeric(tg2["bench_share"], errors="coerce").to_numpy(float)
    arr_q4 = pd.to_numeric(tg2["q4_close_starter_min"], errors="coerce").to_numpy(float)
    arr_blow = (np.abs(arr_margin) >= 15).astype(float)
    arr_close = (np.abs(arr_margin) <= 5).astype(float)
    out = {k: np.full(len(tg2), np.nan) for k in feat_cols}
    for _, idx in tg2.groupby("team", sort=False).indices.items():
        idx = np.asarray(idx)
        hist = {k: [] for k in ["total", "margin", "q1_share", "q1_tot", "h1_tot",
                                "tp", "fta", "starter", "bench_share", "q4close",
                                "blow", "close"]}
        prev_date = None
        maps = [("total", arr_total), ("margin", arr_margin), ("q1_share", arr_q1_share),
                ("q1_tot", arr_q1_tot), ("h1_tot", arr_h1_tot), ("tp", arr_tp),
                ("fta", arr_fta), ("starter", arr_starter), ("bench_share", arr_bench),
                ("q4close", arr_q4), ("blow", arr_blow), ("close", arr_close)]
        for ii in idx:
            def mean(key):
                v = hist[key]
                return float(np.mean(v)) if v else np.nan
            def std(key):
                v = hist[key]
                return float(np.std(v, ddof=1)) if len(v) >= 2 else np.nan
            out["pace_mean"][ii] = mean("total")
            out["pace_sd"][ii] = std("total")
            out["margin_mean"][ii] = mean("margin")
            out["margin_sd"][ii] = std("margin")
            out["total_sd"][ii] = std("total")
            out["blowout_rate"][ii] = mean("blow")
            out["close_rate"][ii] = mean("close")
            out["q1_share"][ii] = mean("q1_share")
            out["q1_total_mean"][ii] = mean("q1_tot")
            out["h1_total_mean"][ii] = mean("h1_tot")
            out["tp_rate"][ii] = mean("tp")
            out["fta_rate"][ii] = mean("fta")
            out["starter_min"][ii] = mean("starter")
            out["bench_share"][ii] = mean("bench_share")
            out["q4_close_starter_min"][ii] = mean("q4close")
            dt = arr_date[ii]
            if prev_date is None or pd.isna(dt) or pd.isna(prev_date):
                rest = 7.0
            else:
                rest = float(np.clip((dt - prev_date) / np.timedelta64(1, "D"), 0, 30))
            out["rest_days"][ii] = rest
            out["b2b"][ii] = 1.0 if rest <= 1.0 else 0.0
            prev_date = dt if pd.notna(dt) else prev_date
            for key, arr in maps:
                val = arr[ii]
                if np.isfinite(val):
                    hist[key].append(float(val))
    for k in feat_cols:
        tg2[k] = out[k]
    log(f"team-game log rows={len(tg2)} teams={tg2['team'].nunique()} with prior features={tg2['pace_mean'].notna().sum()}")
    return tg2


def build_game_features(games, tg2):
    """Join team prior features and create game-level feature columns."""
    g = games.copy()
    g["gid"] = g["gid"].astype(str)
    tcols = ["gid", "team"] + STAT_FEATS + ["rest_days", "b2b"]
    tf = tg2[tcols].drop_duplicates(["gid", "team"]).copy()
    h = tf.rename(columns={c: c + "_h" for c in tcols if c not in ("gid", "team")})
    h["home_team"] = h["team"]
    a = tf.rename(columns={c: c + "_a" for c in tcols if c not in ("gid", "team")})
    a["away_team"] = a["team"]
    g = g.merge(h.drop(columns=["team"]), on=["gid", "home_team"], how="left")
    g = g.merge(a.drop(columns=["team"]), on=["gid", "away_team"], how="left")
    def avg(c):
        return 0.5 * (pd.to_numeric(g[c + "_h"], errors="coerce").to_numpy(float)
                      + pd.to_numeric(g[c + "_a"], errors="coerce").to_numpy(float))
    g["pace"] = avg("pace_mean")
    g["pace_sd"] = avg("pace_sd")
    g["margin_mean"] = avg("margin_mean")
    g["margin_sd"] = avg("margin_sd")
    g["total_sd"] = avg("total_sd")
    g["blowout_rate"] = avg("blowout_rate")
    g["close_rate"] = avg("close_rate")
    g["q1_share"] = avg("q1_share")
    g["q1_total_mean"] = avg("q1_total_mean")
    g["h1_total_mean"] = avg("h1_total_mean")
    g["tp_rate"] = avg("tp_rate")
    g["fta_rate"] = avg("fta_rate")
    g["starter_min"] = avg("starter_min")
    g["bench_share"] = avg("bench_share")
    g["q4_close_starter_min"] = avg("q4_close_starter_min")
    g["rest_diff"] = (pd.to_numeric(g["rest_days_h"], errors="coerce")
                      - pd.to_numeric(g["rest_days_a"], errors="coerce"))
    g["b2b_any"] = (pd.to_numeric(g["b2b_h"], errors="coerce").fillna(0)
                    + pd.to_numeric(g["b2b_a"], errors="coerce").fillna(0))
    g["total_line"] = pd.to_numeric(g["total_line"], errors="coerce")
    g["spread_line"] = pd.to_numeric(g["spread_line"], errors="coerce")
    g["abs_spread"] = g["spread_line"].abs()
    g["spread_x_pace"] = g["abs_spread"] * g["pace"]
    g["pace_x_total"] = g["pace"] * g["total_line"]
    g["q1_share_x_spread"] = g["q1_share"] * g["abs_spread"]
    return g


# ---------------------------------------------------------------------------
# Empirical sigma_1Q/sigma_1H vs naive sqrt(t) audit
# ---------------------------------------------------------------------------
def sigma_ratio_table(hist):
    log("computing empirical sigma ratios by spread & pace ...")
    out = {}
    for per, suf in [("1Q", "q1"), ("1H", "h1")]:
        t = T_MAP[per]
        rows = []
        # spread/pace terciles from all games with total_line for this period
        d0 = hist[hist[f"y_{suf}_tot"].notna()].copy()
        if not len(d0):
            continue
        q33, q67 = d0["total_line"].quantile([0.33, 0.67]).tolist()
        d0["pace_bucket"] = np.where(d0["total_line"] <= q33, "low",
                             np.where(d0["total_line"] <= q67, "mid", "high"))
        d0["spread_bucket"] = np.where(d0["abs_spread"] <= 4.5, "fav<=4.5",
                               np.where(d0["abs_spread"] <= 8.5, "fav5-8.5", "fav>=9"))
        for label, sub in [("pooled", d0)] + [(str(s), z) for s, z in d0.groupby("season_label")]:
            if len(sub) < 50:
                continue
            sig_full_tot = float(np.std(sub["r_full_tot"], ddof=1))
            sig_full_mar = float(np.std(sub["r_full_mar"], ddof=1))
            rec = dict(period=per, group=label, n=int(len(sub)),
                       total_resid_mean=float(sub[f"r_tot_{per}"].mean()),
                       total_sigma=float(np.std(sub[f"r_tot_{per}"], ddof=1)),
                       total_sigma_naive=float(sig_full_tot * math.sqrt(t)),
                       total_ratio=float(np.std(sub[f"r_tot_{per}"], ddof=1) / (sig_full_tot * math.sqrt(t))),
                       spread_resid_mean=float(sub[f"r_mar_{per}"].mean()),
                       spread_sigma=float(np.std(sub[f"r_mar_{per}"], ddof=1)),
                       spread_sigma_naive=float(sig_full_mar * math.sqrt(t)),
                       spread_ratio=float(np.std(sub[f"r_mar_{per}"], ddof=1) / (sig_full_mar * math.sqrt(t))),
                       full_total_sd=sig_full_tot, full_margin_sd=sig_full_mar)
            rows.append(rec)
        # regime table pooled by spread bucket / pace bucket / cross
        regime = []
        for bcol in ["spread_bucket", "pace_bucket"]:
            for b, z in d0.groupby(bcol):
                if len(z) < 20:
                    continue
                ft = float(np.std(z["r_full_tot"], ddof=1))
                fm = float(np.std(z["r_full_mar"], ddof=1))
                regime.append(dict(period=per, bucket_type=bcol, bucket=str(b), n=int(len(z)),
                                   total_ratio=float(np.std(z[f"r_tot_{per}"], ddof=1) / (ft * math.sqrt(t))),
                                   spread_ratio=float(np.std(z[f"r_mar_{per}"], ddof=1) / (fm * math.sqrt(t))),
                                   total_bias=float(z[f"r_tot_{per}"].mean()),
                                   spread_bias=float(z[f"r_mar_{per}"].mean()),
                                   total_sigma=float(np.std(z[f"r_tot_{per}"], ddof=1)),
                                   spread_sigma=float(np.std(z[f"r_mar_{per}"], ddof=1)),
                                   full_total_sd=ft, full_margin_sd=fm))
        for (sb, pb), z in d0.groupby(["spread_bucket", "pace_bucket"]):
            if len(z) < 20:
                continue
            ft = float(np.std(z["r_full_tot"], ddof=1))
            fm = float(np.std(z["r_full_mar"], ddof=1))
            regime.append(dict(period=per, bucket_type="spread_x_pace",
                               bucket=f"{sb}|{pb}", n=int(len(z)),
                               total_ratio=float(np.std(z[f"r_tot_{per}"], ddof=1) / (ft * math.sqrt(t))) if ft > 0 else None,
                               spread_ratio=float(np.std(z[f"r_mar_{per}"], ddof=1) / (fm * math.sqrt(t))) if fm > 0 else None,
                               total_bias=float(z[f"r_tot_{per}"].mean()),
                               spread_bias=float(z[f"r_mar_{per}"].mean()),
                               total_sigma=float(np.std(z[f"r_tot_{per}"], ddof=1)),
                               spread_sigma=float(np.std(z[f"r_mar_{per}"], ddof=1)),
                               full_total_sd=ft, full_margin_sd=fm))
        out[per] = dict(by_season=rows, regime=regime,
                        pace_terciles=dict(q33=float(q33), q67=float(q67)),
                        spread_buckets="abs_spread <=4.5 / 5-8.5 / >=9")
        log(f"  sigma audit {per}: seasons={len(rows)} regimes={len(regime)} "
            f"pooled_ratio_total={rows[0]['total_ratio'] if rows else None:.3f} "
            f"pooled_ratio_spread={rows[0]['spread_ratio'] if rows else None:.3f}" if rows else "none")
    return out


# ---------------------------------------------------------------------------
# Heteroskedastic Student-t variance models (market-anchored mean)
# ---------------------------------------------------------------------------
def fit_scaler(df, cols):
    if not cols:
        return dict(med=np.array([]), mean=np.array([]), sd=np.array([]), cols=[])
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    med = np.nanmedian(X, axis=0) if len(X) else np.zeros(len(cols))
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med[None, :])
    mean = Xf.mean(axis=0)
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    return dict(med=med, mean=mean, sd=sd, cols=list(cols))


def apply_scaler(df, scaler):
    cols = scaler["cols"]
    if not cols:
        return np.zeros((len(df), 0), dtype=float)
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, scaler["med"][None, :])
    return (X - scaler["mean"][None, :]) / scaler["sd"][None, :]


def _student_t_fit(Xb, y, mu=0.0, l2=0.01, maxiter=240):
    n = len(y)
    X1 = np.column_stack([np.ones(n), Xb]) if Xb is not None and Xb.shape[1] > 0 else np.ones((n, 1))
    k = X1.shape[1]
    sd0 = float(np.std(y - mu))
    sd0 = sd0 if sd0 > 1e-6 else 1.0
    theta0 = np.zeros(k + 1)
    theta0[0] = math.log(sd0)
    theta0[-1] = math.log(6.0)
    bounds = [(math.log(0.05), math.log(150.0))] + [(-3.0, 3.0)] * (k - 1) + [(-1.0, 4.0)]

    def obj(theta):
        b0 = theta[0]; b = theta[1:k]; log_dfm2 = theta[-1]
        df = 2.0 + math.exp(np.clip(log_dfm2, -3.0, 6.0))
        log_sig = np.clip(b0 + X1[:, 1:] @ b, -7.0, 4.8)
        sig = np.exp(log_sig)
        z = (y - mu) / sig
        z2 = z * z
        denom = df + z2
        nll = np.sum(log_sig + 0.5 * (df + 1.0) * np.log1p(z2 / df)) + n * (
            gammaln(df / 2.0) - gammaln((df + 1.0) / 2.0) + 0.5 * math.log(df * math.pi))
        nll += 0.5 * l2 * np.sum(b * b)
        dls = 1.0 - (df + 1.0) * z2 / denom
        grad = np.empty(k + 1)
        grad[0] = np.sum(dls)
        if k > 1:
            grad[1:k] = X1[:, 1:].T @ dls + l2 * b
        ddf = np.sum(0.5 * digamma((df + 1.0) / 2.0) - 0.5 * digamma(df / 2.0) - 0.5 / df
                     + 0.5 * np.log1p(z2 / df)
                     - 0.5 * (df + 1.0) * (z2 / (df * df)) / (1.0 + z2 / df))
        grad[-1] = ddf * (df - 2.0)
        return float(nll), grad

    res = minimize(obj, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-8, "gtol": 1e-4})
    theta = res.x
    return dict(b0=float(theta[0]), b=theta[1:k], df=float(2.0 + math.exp(theta[-1])),
                k=k, converged=bool(res.success))


def predict_sigma(model, Xb):
    n = Xb.shape[0] if Xb is not None else 1
    X1 = np.column_stack([np.ones(n), Xb]) if Xb is not None and Xb.shape[1] > 0 else np.ones((n, 1))
    b = model["b"]
    log_sig = np.clip(model["b0"] + (X1[:, 1:] @ b if len(b) else 0.0), -7.0, 4.8)
    return np.atleast_1d(np.exp(log_sig))


def fit_feature_spec(tr, feat_cols, ycol):
    y = pd.to_numeric(tr[ycol], errors="coerce").to_numpy(float)
    ok = np.isfinite(y)
    tr2 = tr.loc[ok].copy(); y2 = y[ok]
    if feat_cols:
        scaler = fit_scaler(tr2, feat_cols)
        X = apply_scaler(tr2, scaler)
        mod = _student_t_fit(X, y2)
    else:
        scaler = None
        mod = _student_t_fit(None, y2)
    return dict(feat_cols=list(feat_cols), scaler=scaler, model=mod,
                n_train=int(len(y2)), sigma_const=float(np.exp(mod["b0"])),
                df=float(mod["df"]))


def predict_spec(fitobj, df):
    if fitobj["feat_cols"]:
        X = apply_scaler(df, fitobj["scaler"])
        return predict_sigma(fitobj["model"], X)
    return np.full(len(df), fitobj["sigma_const"], dtype=float)


def fit_full_baseline(tr, kind):
    """Naive sqrt(t) market-close baseline: full-game residual sigma + Student-t df."""
    col = "r_full_tot" if kind == "total" else "r_full_mar"
    y = pd.to_numeric(tr[col], errors="coerce").to_numpy(float)
    y = y[np.isfinite(y)]
    sig = float(np.std(y, ddof=1)) if len(y) > 2 else float(np.std(y))
    if not np.isfinite(sig) or sig <= 1e-6:
        sig = 1.0
    mod = _student_t_fit(None, y / sig)
    return dict(sigma_full=sig, df=float(mod["df"]), n_train=int(len(y)))


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def add_score_tests(prefix, part, family, period, spec, market, fold, grid,
                    baseline="B1_MARKET_CLOSE_SQRT_T", metrics=("brier", "logloss")):
    out = []
    p_m = grid["p_m"]; p_b = grid["p_b"]; y = grid["ybin"]
    for metric in metrics:
        lm = (p_m - y) ** 2 if metric == "brier" else _ll(p_m, y)
        lb = (p_b - y) ** 2 if metric == "brier" else _ll(p_b, y)
        masks = [("all", np.ones(len(y), dtype=bool)),
                 ("band35_65", (p_b >= 0.35) & (p_b <= 0.65)),
                 ("band70_92", (p_b >= 0.70) & (p_b <= 0.92))]
        for band, mask in masks:
            mask = np.asarray(mask, bool)
            if mask.sum() < MIN_CELL_N:
                continue
            delta_v = (lm - lb)[mask]
            clusters = [("gid", grid["gid"])]
            if band == "all":
                clusters.append(("date", grid["date"]))
            for cl_name, clv in clusters:
                bd = boot_delta(delta_v, clv[mask], seed=next_seed())
                rec = dict(id=f"{prefix}|{period}|{spec}|{market}|{fold}|{metric}|{band}|{cl_name}",
                           part=part, family=family, kind="score", period=period,
                           group=spec, market=market, fold=fold, metric=metric,
                           band=band, cluster=cl_name, baseline=baseline,
                           n=int(mask.sum()),
                           n_games=int(pd.Series(grid["gid"][mask]).nunique()),
                           delta=float(np.mean(delta_v)), ci=bd["ci"], p_value=bd["p_two"],
                           base_loss=float(lb[mask].mean()), model_loss=float(lm[mask].mean()),
                           status="ok")
                TESTS.append(rec); out.append(rec)
    return out


def expand_grid_total(te, ycol, mu_col, offsets, sig_m, sig_b, df_m, df_b):
    n = len(te)
    mu = te[mu_col].to_numpy(float)
    center = np.round(mu - 0.5) + 0.5
    lines = center[:, None] + np.asarray(offsets, float)[None, :]
    dl = lines.reshape(-1)
    yrep = np.repeat(te[ycol].to_numpy(float), len(offsets))
    murep = np.repeat(mu, len(offsets))
    sm = np.repeat(sig_m, len(offsets)); sb = np.repeat(sig_b, len(offsets))
    ybin = (yrep > dl).astype(float)
    p_m = tdist.sf((dl - murep) / sm, df_m)
    p_b = tdist.sf((dl - murep) / sb, df_b)
    return dict(dl=dl, ybin=ybin, p_m=p_m, p_b=p_b,
                gid=np.repeat(te["gid"].astype(str).to_numpy(), len(offsets)),
                date=np.repeat(te["date"].astype(str).to_numpy(), len(offsets)), yrep=yrep)


def expand_grid_spread(te, ycol_mar, mu_col, lines, sig_m, sig_b, df_m, df_b):
    n = len(te)
    mu_h = te[mu_col].to_numpy(float)
    mar = te[ycol_mar].to_numpy(float)
    L = np.asarray(lines, float)
    out_dl, out_y, out_pm, out_pb, out_g, out_d = [], [], [], [], [], []
    for side, sign, mcol in [("home", 1.0, mu_h), ("away", -1.0, -mu_h)]:
        yrep = sign * mar
        for j in range(len(L)):
            dl = np.full(n, L[j])
            ybin = (yrep > dl).astype(float)
            p_m = tdist.sf((dl - mcol) / sig_m, df_m)
            p_b = tdist.sf((dl - mcol) / sig_b, df_b)
            out_dl.append(dl); out_y.append(ybin); out_pm.append(p_m); out_pb.append(p_b)
            out_g.append(te["gid"].astype(str).to_numpy())
            out_d.append(te["date"].astype(str).to_numpy())
    return dict(dl=np.concatenate(out_dl), ybin=np.concatenate(out_y),
                p_m=np.concatenate(out_pm), p_b=np.concatenate(out_pb),
                gid=np.concatenate(out_g), date=np.concatenate(out_d),
                yrep=np.concatenate([np.ones(len(out_dl))], dtype=object) if False else None)


# ---------------------------------------------------------------------------
# Historical OOS F1/F2 (1Q estimable; 1H only 2025-26 descriptive)
# ---------------------------------------------------------------------------
def run_hist_oos(games):
    log("=== historical OOS F1/F2 (1Q; 1H unavailable for F1/F2) ===")
    summaries = []
    # 1Q total & spread
    for market in ["total", "spread"]:
        if market == "total":
            ycol = "y_q1_tot"; rcol = "r_tot_1Q"; mu_col = "mu0_tot_1Q"; offsets = ALT_GRID[("1Q", "TOTAL")]
        else:
            ycol = "y_q1_mar"; rcol = "r_mar_1Q"; mu_col = "mu0_home_mar_1Q"; offsets = ALT_GRID[("1Q", "SPREAD")]
        for fold in FOLDS:
            fname = fold["name"]
            tr = games[games["season_label"].isin(fold["train"])].copy()
            te = games[games["season_label"] == fold["test"]].copy()
            tr = tr[tr[ycol].notna()].copy(); te = te[te[ycol].notna()].copy()
            if len(tr) < 100 or len(te) < 50:
                log(f"  skip 1Q {market} {fname}: train={len(tr)} test={len(te)}")
                continue
            b1 = fit_full_baseline(tr, market)
            sig_b = np.full(len(te), b1["sigma_full"] * math.sqrt(0.25))
            df_b = b1["df"]
            # B1 Gaussian diagnostic loss (not gate)
            gauss_loss = {}
            for spec in SPECS:
                feat = [] if spec == "CONST_PERIOD_T" else (FEAT_SPREAD_PACE if spec == "VAR_SPREAD_PACE" else FEAT_FULL)
                fitobj = fit_feature_spec(tr, feat, rcol)
                sig_m = predict_spec(fitobj, te)
                if market == "total":
                    grid = expand_grid_total(te, ycol, mu_col, offsets, sig_m, sig_b,
                                             fitobj["df"], df_b)
                else:
                    grid = expand_grid_spread(te, ycol, mu_col, offsets, sig_m, sig_b,
                                              fitobj["df"], df_b)
                add_score_tests("HIST", "hist", f"hist_1Q_{market}", "1Q", spec, market,
                                fname, grid, baseline="B1_MARKET_CLOSE_SQRT_T")
                if spec == SPECS[0]:
                    # Gaussian baseline diagnostic on the same alt grid (never a gate baseline)
                    if market == "total":
                        center = np.round(te[mu_col].to_numpy(float) - 0.5) + 0.5
                        dl = (center[:, None] + np.asarray(offsets)[None, :]).reshape(-1)
                        murep = np.repeat(te[mu_col].to_numpy(float), len(offsets))
                        yb = (np.repeat(te[ycol].to_numpy(float), len(offsets)) > dl).astype(float)
                        sig_rep = np.repeat(sig_b, len(offsets))
                    else:
                        dl_l, yb_l, murep_l = [], [], []
                        for sign, mcol in [(1.0, te[mu_col].to_numpy(float)),
                                           (-1.0, -te[mu_col].to_numpy(float))]:
                            yr = sign * te[ycol].to_numpy(float)
                            for L in offsets:
                                dl_l.append(np.full(len(te), L))
                                yb_l.append((yr > L).astype(float))
                                murep_l.append(mcol)
                        dl = np.concatenate(dl_l); yb = np.concatenate(yb_l)
                        murep = np.concatenate(murep_l)
                        sig_rep = np.concatenate([np.repeat(sig_b, len(offsets)) for _ in range(2)])
                    p_gauss = norm.sf((dl - murep) / sig_rep)
                    gauss_loss = dict(brier=float(np.mean((p_gauss - yb) ** 2)),
                                      logloss=float(np.mean(_ll(p_gauss, yb))))
                summaries.append(dict(period="1Q", market=market, spec=spec, fold=fname,
                                      n_train=int(fitobj["n_train"]), n_test=int(len(te)),
                                      sigma_const=float(fitobj["sigma_const"]),
                                      df_model=float(fitobj["df"]),
                                      realized_sd=float(np.std(te[ycol].to_numpy(float), ddof=1)),
                                      baseline_sigma_full=float(b1["sigma_full"]),
                                      baseline_sigma_period=float(b1["sigma_full"] * math.sqrt(0.25)),
                                      baseline_df=float(df_b),
                                      baseline_gaussian_diag=gauss_loss if spec == SPECS[0] else None))
            log(f"  hist 1Q {market} {fname}: train={len(tr)} test={len(te)} tests={len(TESTS)}")
    return dict(summaries=summaries)


# ---------------------------------------------------------------------------
# F3 real Kalshi period panel (fresh from snapshots.json + mk_*.json)
# ---------------------------------------------------------------------------
def load_global_coverage():
    log("checking full Dec-2026 quote_time_log + results.jsonl coverage ...")
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet({farr}, union_by_name=True) GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    con.close()
    n_res = 0; res_dates = set(); res_map = {}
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
            tk = str(o.get("ticker"))
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res_map[tk] = o.get("result")
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                res_dates.add(utc_to_et_date(ts))
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=min(res_dates) if res_dates else None,
                           date_max=max(res_dates) if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
        note=("Full multi-sport Dec-2026 quote_time_log + results.jsonl coverage; ET slate_date = "
              "UTC -> America/New_York; Nov 28-29 excluded."))
    log(f"coverage legs={cov_all['legs']:,} dates={cov_all['et_dates']} results={n_res:,}/{len(res_dates)} gate={full_gate}")
    return coverage, res_map


def load_quote_main_lines():
    log("loading quote_time_log pre-tip main full-game total/spread lines ...")
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    q = f"""
        WITH base AS (
            SELECT ticker, series, event_ticker, line, game_start_utc, snapshot_ts_utc,
                   minutes_to_tip, yes_bid, yes_ask,
                   row_number() OVER (PARTITION BY ticker ORDER BY snapshot_ts_utc DESC) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE sport='NBA' AND series IN ('KXNBATOTAL','KXNBASPREAD')
              AND pregame AND ask_valid AND side='yes'
              AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL
              AND minutes_to_tip >= 0
        )
        SELECT ticker, series, event_ticker, line,
               (yes_bid+yes_ask)/2.0 AS mid, snapshot_ts_utc
        FROM base WHERE rn=1
    """
    df = con.execute(q).df()
    con.close()
    df["code"] = df["event_ticker"].str.split("-").str[1]
    df["dev"] = (df["mid"] - 0.5).abs()
    # total main line: closest to 0.5
    main = {}
    for code, z in df[df["series"] == "KXNBATOTAL"].groupby("code"):
        r = z.sort_values(["dev", "line"]).iloc[0]
        main.setdefault(code, {})["total"] = float(r["line"])
        main[code]["total_mid"] = float(r["mid"])
    # spread main line: closest to 0.5 across team rungs; derive favorite + magnitude
    for code, z in df[df["series"] == "KXNBASPREAD"].groupby("code"):
        z = z.copy()
        z["team"] = z["ticker"].str.split("-").str[-1].map(spread_suffix_team)
        z = z[z["team"].notna()]
        if not len(z):
            continue
        r = z.sort_values(["dev", "line"]).iloc[0]
        pair = parse_event_code_pair(code[7:] if len(code) > 7 else "")
        if pair is None:
            continue
        away, home = pair
        mag = float(r["line"])
        fav = str(r["team"])
        if fav == home:
            hs = -mag
        elif fav == away:
            hs = mag
        else:
            continue
        main.setdefault(code, {})["spread"] = float(hs)
        main[code]["spread_mag"] = mag
        main[code]["spread_fav"] = fav
        main[code]["spread_mid_dev"] = float(r["dev"])
    log(f"quote main lines: games_with_total={sum(1 for v in main.values() if 'total' in v)} "
        f"games_with_spread={sum(1 for v in main.values() if 'spread' in v)}")
    return main


def load_f3_panel(games_2026, main_lines):
    log("building fresh F3 Kalshi 1Q/1H period panel (snapshots.json + mk_*.json) ...")
    snaps = json.load(open(PERIOD_SNAPS, encoding="utf-8"))["snaps"]
    # game index by ET date + away+home (ESPN abbreviations)
    gi = {}
    for r in games_2026.itertuples(index=False):
        gi[(str(r.date), f"{r.away}{r.home}")] = r
    rows = []
    drop = dict(no_snap=0, post_tip=0, spread_gt=0, invalid_quote=0, not_final=0,
                bad_result=0, date_out=0, nov_excl=0, no_game=0, linescore_mismatch=0)
    for fam, (period, mtype) in F3_FAMILIES.items():
        md = json.load(open(PERIOD_DIR / f"mk_{fam}.json", encoding="utf-8"))
        for m in md:
            tk = m.get("ticker")
            s = snaps.get(tk)
            if not s or not isinstance(s.get("c"), dict):
                drop["no_snap"] += 1; continue
            c = s["c"]
            try:
                T = int(s.get("T"))
                qts = int(c.get("ts"))
                bid = float(c.get("bid")); ask = float(c.get("ask"))
            except Exception:
                drop["invalid_quote"] += 1; continue
            if qts > T:
                drop["post_tip"] += 1; continue
            if not (0 < bid <= ask < 1) or not np.isfinite(bid) or not np.isfinite(ask) or ask - bid > SPREAD_MAX + 1e-9:
                if ask - bid > SPREAD_MAX + 1e-9:
                    drop["spread_gt"] += 1
                else:
                    drop["invalid_quote"] += 1
                continue
            if m.get("status") != "finalized" or m.get("result") not in ("yes", "no"):
                drop["not_final"] += 1; continue
            if m.get("floor_strike") is None:
                drop["bad_result"] += 1; continue
            sd = epoch_to_et_date(T)
            if sd in NOV_EXCL:
                drop["nov_excl"] += 1; continue
            if not sd.startswith("2026-12"):
                drop["date_out"] += 1; continue
            ev = str(m.get("event_ticker", ""))
            code = ev.split("-")[1] if "-" in ev else ""
            pair = parse_event_code_pair(code[7:] if len(code) > 7 else "")
            if pair is None:
                drop["no_game"] += 1; continue
            away_espn, home_espn = pair
            g = gi.get((sd, f"{away_espn}{home_espn}"))
            if g is None:
                drop["no_game"] += 1; continue
            hls = list(g.home_ls); als = list(g.away_ls)
            if period == "1Q":
                ht = hls[0] + als[0]; hm = hls[0] - als[0]
            else:
                ht = hls[0] + hls[1] + als[0] + als[1]
                hm = hls[0] + hls[1] - als[0] - als[1]
            line = float(m["floor_strike"])
            if mtype == "TOTAL":
                y = 1.0 if ht > line else 0.0
                team = None; away_side = False
            else:
                suf = str(tk).split("-")[-1]
                team = spread_suffix_team(suf)
                if team is None:
                    drop["no_game"] += 1; continue
                if team == home_espn.upper():
                    margin = hm; away_side = False
                elif team == away_espn.upper():
                    margin = -hm; away_side = True
                else:
                    drop["no_game"] += 1; continue
                y = 1.0 if margin > line else 0.0
            if y != (1.0 if m["result"] == "yes" else 0.0):
                drop["linescore_mismatch"] += 1; continue
            rows.append(dict(
                ticker=tk, event=ev, code=code, family=fam, period=period,
                market=mtype.lower(), line=line, yb=bid, ya=ask, no_ask=1.0 - bid,
                mid_yes=(bid + ask) / 2.0, y_yes=y, bid=bid, ask=ask,
                spread_yes=ask - bid, quote_ts=qts, tip_ts=T, qts_eq_tip=bool(qts == T),
                et_date=sd, gid=str(g.gid), home_team=str(g.home), away_team=str(g.away),
                team_abbr=team, away_side=bool(away_side),
                result=m["result"],
            ))
    d = pd.DataFrame(rows)
    log(f"F3 period raw legs={len(d)} dates={d['et_date'].nunique() if len(d) else 0} games={d['gid'].nunique() if len(d) else 0} drop={drop}")
    # attach quote main lines
    d["total_line"] = d["code"].map(lambda c: main_lines.get(c, {}).get("total", np.nan))
    d["spread_line"] = d["code"].map(lambda c: main_lines.get(c, {}).get("spread", np.nan))
    n_before = len(d)
    d = d[d["total_line"].notna() & d["spread_line"].notna()].copy()
    log(f"F3 period legs with quote_time_log full-game main lines={len(d)}/{n_before} "
        f"dates={d['et_date'].nunique() if len(d) else 0} games={d['gid'].nunique() if len(d) else 0}")
    # game-level features from unified tg log (join later after features built)
    return d, dict(drop=drop, n_raw=len(rows), n_with_quote_lines=int(len(d)),
                   n_legs=int(len(d)),
                   date_min=str(d["et_date"].min()) if len(d) else None,
                   date_max=str(d["et_date"].max()) if len(d) else None,
                   n_dates=int(d["et_date"].nunique()) if len(d) else 0,
                   et_dates=int(d["et_date"].nunique()) if len(d) else 0,
                   n_games=int(d["gid"].nunique()) if len(d) else 0,
                   games=int(d["gid"].nunique()) if len(d) else 0,
                   qts_eq_tip_frac=float(d["qts_eq_tip"].mean()) if len(d) else None,
                   strict_pre_tip_legs=int((~d["qts_eq_tip"]).sum()) if len(d) else 0,
                   periods=sorted(d["period"].unique().tolist()) if len(d) else [],
                   markets=sorted(d["market"].unique().tolist()) if len(d) else [])


# ---------------------------------------------------------------------------
# F3 final model fits, scoring, ROI, maker sim
# ---------------------------------------------------------------------------
def build_game_features_f3(f3, games_2026, tg2):
    # one row per F3 game
    gids = f3["gid"].unique().tolist()
    gm = games_2026[games_2026["gid"].astype(str).isin(gids)].copy()
    gm["gid"] = gm["gid"].astype(str)
    # quote lines by code/gid
    lines = f3.groupby("gid").agg(total_line=("total_line", "first"),
                                  spread_line=("spread_line", "first")).reset_index()
    gm = gm.merge(lines, on="gid", how="inner")
    gm["home_team"] = gm["home"].astype(str); gm["away_team"] = gm["away"].astype(str)
    gm["date"] = gm["date"].astype(str)
    gm = build_game_features(gm, tg2)
    # F3 empirical outcomes for audit
    gm["y_q1_tot"] = gm["home_ls"].apply(lambda x: x[0]) + gm["away_ls"].apply(lambda x: x[0])
    gm["y_q1_mar"] = gm["home_ls"].apply(lambda x: x[0]) - gm["away_ls"].apply(lambda x: x[0])
    gm["y_h1_tot"] = gm["home_ls"].apply(lambda x: x[0] + x[1]) + gm["away_ls"].apply(lambda x: x[0] + x[1])
    gm["y_h1_mar"] = gm["home_ls"].apply(lambda x: x[0] + x[1]) - gm["away_ls"].apply(lambda x: x[0] + x[1])
    gm["full_total"] = gm["home_score"] + gm["away_score"]
    gm["full_margin"] = gm["home_score"] - gm["away_score"]
    return gm


def fit_final_specs(hist):
    log("fitting final period models on all available historical seasons ...")
    fits = {}
    for per in PERIODS:
        suf = "q1" if per == "1Q" else "h1"
        # 1Q train all 3 seasons; 1H only 2025-26 (only season with 1H linescores)
        if per == "1Q":
            tr_all = hist[hist["season_label"].isin(ALL_HIST)].copy()
        else:
            tr_all = hist[hist["season_label"] == "2025-26"].copy()
        fits[per] = {}
        for market in ["total", "spread"]:
            ycol = f"y_{suf}_tot" if market == "total" else f"y_{suf}_mar"
            rcol = f"r_tot_{per}" if market == "total" else f"r_mar_{per}"
            tr = tr_all[tr_all[ycol].notna()].copy()
            b1 = fit_full_baseline(tr, market)
            fits[per][market] = {"B1_MARKET_CLOSE_SQRT_T": b1,
                                 "n_train": int(len(tr)),
                                 "train_seasons": sorted(tr["season_label"].unique().tolist())}
            for spec in SPECS:
                feat = [] if spec == "CONST_PERIOD_T" else (FEAT_SPREAD_PACE if spec == "VAR_SPREAD_PACE" else FEAT_FULL)
                fits[per][market][spec] = fit_feature_spec(tr, feat, rcol)
            log(f"  final {per} {market}: n_train={len(tr)} b1_sig_full={b1['sigma_full']:.3f} "
                f"b1_df={b1['df']:.2f} const_sig={fits[per][market]['CONST_PERIOD_T']['sigma_const']:.3f} "
                f"t2735u_df={fits[per][market]['VAR_T2735U']['df']:.2f}")
    return fits


def attach_f3_predictions(f3, gm, fits):
    log("attaching F3 model probabilities ...")
    z = f3.copy()
    z["gid"] = z["gid"].astype(str)
    gm_idx = gm.set_index("gid")
    # game feature columns needed
    fcols = sorted(set(FEAT_FULL + ["total_line", "spread_line", "abs_spread", "date", "home_team", "away_team"]))
    # ensure no duplicate cols from f3 (f3 already has total_line/spread_line) -> drop first
    z = z.drop(columns=[c for c in ["total_line", "spread_line", "abs_spread", "date",
                                    "home_team", "away_team"] if c in z.columns])
    gf = gm[["gid"] + fcols].drop_duplicates("gid")
    z = z.merge(gf, on="gid", how="left", suffixes=("", "_g"))
    # use et_date as date for clusters
    z["date"] = z["et_date"].astype(str)
    z["t"] = z["period"].map(T_MAP)
    z["mu0_tot"] = z["total_line"] * z["t"]
    z["mu0_home_mar"] = -z["spread_line"] * z["t"]
    # side mean
    hcol = "home_team_g" if "home_team_g" in z.columns else "home_team"
    acol = "away_team_g" if "away_team_g" in z.columns else "away_team"
    is_home = (z["team_abbr"].astype(str).str.upper() == z[hcol].astype(str).str.upper())
    is_away = (z["team_abbr"].astype(str).str.upper() == z[acol].astype(str).str.upper())
    z["mu_side"] = np.where(z["market"] == "total", z["mu0_tot"],
                           np.where(is_home, z["mu0_home_mar"],
                                    np.where(is_away, -z["mu0_home_mar"], np.nan)))
    # diagnostic naive sqrt(t) baseline probabilities
    z["p_b1_naive"] = np.nan
    z["sig_b1_naive"] = np.nan
    for per in PERIODS:
        for market in ["total", "spread"]:
            m = (z["period"] == per) & (z["market"] == market) & z["mu_side"].notna()
            if not m.any():
                continue
            b1 = fits[per][market]["B1_MARKET_CLOSE_SQRT_T"]
            sig_b = b1["sigma_full"] * math.sqrt(T_MAP[per])
            sig_m = np.full(int(m.sum()), sig_b)
            z.loc[m, "sig_b1_naive"] = sig_b
            z.loc[m, "p_b1_naive"] = tdist.sf((z.loc[m, "line"].to_numpy(float)
                                               - z.loc[m, "mu_side"].to_numpy(float)) / sig_m, b1["df"])
            for spec in SPECS:
                fo = fits[per][market][spec]
                sig = predict_spec(fo, z.loc[m])
                p = tdist.sf((z.loc[m, "line"].to_numpy(float)
                              - z.loc[m, "mu_side"].to_numpy(float)) / sig, fo["df"])
                z.loc[m, f"p_{spec}"] = p
                z.loc[m, f"sig_{spec}"] = sig
    # clean duplicate team columns
    z = z.drop(columns=[c for c in ["home_team_g", "away_team_g"] if c in z.columns])
    return z


def run_f3_scoring(z):
    log("=== F3 scoring vs real Kalshi period mid (B1_market_close) ===")
    out = []
    for per in PERIODS:
        for market in ["total", "spread"]:
            zz = z[(z["period"] == per) & (z["market"] == market) & z["p_b1_naive"].notna()].copy()
            if len(zz) < MIN_CELL_N:
                continue
            y = zz["y_yes"].to_numpy(float)
            mid = zz["mid_yes"].to_numpy(float)
            p_b1 = zz["p_b1_naive"].to_numpy(float)
            for spec in SPECS:
                pcol = f"p_{spec}"
                if pcol not in zz.columns:
                    continue
                p = zz[pcol].to_numpy(float)
                if not np.isfinite(p).all():
                    continue
                for base_name, pb in [("B1_MARKET_MID", mid)]:
                    for metric in ["brier", "logloss"]:
                        lm = (p - y) ** 2 if metric == "brier" else _ll(p, y)
                        lb = (pb - y) ** 2 if metric == "brier" else _ll(pb, y)
                        bands = [("all", np.ones(len(zz), dtype=bool)),
                                 ("band35_65", (mid >= 0.35) & (mid <= 0.65)),
                                 ("band70_92", (mid >= 0.70) & (mid <= 0.92))]
                        for band, mask in bands:
                            mask = np.asarray(mask, bool)
                            if mask.sum() < MIN_CELL_N:
                                continue
                            dv = (lm - lb)[mask]
                            cl_list = [("gid", zz["gid"].astype(str).to_numpy())]
                            if band == "all":
                                cl_list.append(("date", zz["date"].astype(str).to_numpy()))
                            for cl_name, clv in cl_list:
                                bd = boot_delta(dv, clv[mask], seed=next_seed())
                                rec = dict(id=f"F3SCORE|{per}|{market}|{spec}|{base_name}|{metric}|{band}|{cl_name}",
                                           part="f3", family=f"f3_score_{per}_{market}_{metric}",
                                           kind="score", period=per, market=market, group=spec,
                                           fold="F3", metric=metric, band=band, cluster=cl_name,
                                           baseline=base_name, n=int(mask.sum()),
                                           n_games=int(zz.loc[mask, "gid"].nunique()),
                                           delta=float(np.mean(dv)), ci=bd["ci"],
                                           p_value=bd["p_two"], base_loss=float(lb[mask].mean()),
                                           model_loss=float(lm[mask].mean()), status="ok")
                                TESTS.append(rec); out.append(rec)
            # diagnostic summary vs naive sqrt(t) baseline
            rec = dict(period=per, market=market, n=int(len(zz)),
                       n_games=int(zz["gid"].nunique()), n_dates=int(zz["date"].nunique()),
                       mid_brier=float(np.mean((mid - y) ** 2)),
                       mid_logloss=float(np.mean(_ll(mid, y))),
                       b1_naive_brier=float(np.mean((p_b1 - y) ** 2)),
                       b1_naive_logloss=float(np.mean(_ll(p_b1, y))))
            for spec in SPECS:
                p = zz[f"p_{spec}"].to_numpy(float)
                rec[f"{spec}_brier"] = float(np.mean((p - y) ** 2))
                rec[f"{spec}_logloss"] = float(np.mean(_ll(p, y)))
            out.append(dict(summary=rec))
    # collapse summaries separately
    summ = [x["summary"] for x in out if "summary" in x]
    log(f"  F3 scoring tests added; total tests={len(TESTS)}")
    return dict(summary=summ, n_tests=len([x for x in out if "summary" not in x]))


def trade_table(z, mask, pcol, policy="yes", edge_min=0.01):
    mask = np.asarray(mask, bool)
    sub = z.loc[mask].copy()
    if len(sub) < MIN_CELL_N:
        return None
    p = pd.to_numeric(sub[pcol], errors="coerce").to_numpy(float)
    ya = pd.to_numeric(sub["ya"], errors="coerce").to_numpy(float)
    yb = pd.to_numeric(sub["yb"], errors="coerce").to_numpy(float)
    na = 1.0 - yb
    yv = pd.to_numeric(sub["y_yes"], errors="coerce").to_numpy(float)
    if policy == "yes":
        sub["side"] = "yes"; sub["price"] = ya; sub["won"] = (yv > 0.5); sub["model_p"] = p
    elif policy == "no":
        sub["side"] = "no"; sub["price"] = na; sub["won"] = (yv < 0.5); sub["model_p"] = 1.0 - p
    else:
        ey = p - ya - kalshi_fee(ya, TAKER)
        en = (1.0 - p) - na - kalshi_fee(na, TAKER)
        s_yes = ey >= en
        best = np.where(s_yes, ey, en)
        keep = best > edge_min
        if keep.sum() < MIN_CELL_N:
            return None
        sub = sub.loc[keep].copy()
        sy = s_yes[keep]
        sub["side"] = np.where(sy, "yes", "no")
        sub["price"] = np.where(sy, ya[keep], na[keep])
        sub["won"] = np.where(sy, (yv[keep] > 0.5), (yv[keep] < 0.5))
        sub["model_p"] = np.where(sy, p[keep], 1.0 - p[keep])
    sub["price"] = pd.to_numeric(sub["price"], errors="coerce")
    sub = sub[(sub["price"] > 0) & (sub["price"] < 1) & sub["price"].notna()].copy()
    if len(sub) < MIN_CELL_N:
        return None
    cols = [c for c in ["ticker", "gid", "date", "period", "market", "series",
                        "side", "price", "won", "model_p", "mid_yes", "ya", "yb"] if c in sub.columns]
    return sub[cols].reset_index(drop=True)


def add_taker_tests(trades, arm_label, regime, band, policy, spec_name):
    if trades is None or len(trades) < MIN_CELL_N:
        return []
    out = []
    price = trades["price"].to_numpy(float)
    won = trades["won"].to_numpy(bool)
    fee = kalshi_fee(price, TAKER)
    profit = won.astype(float) - price - fee
    cost = price + fee
    for cl_name in ["gid", "date"]:
        col = "date" if cl_name == "date" else "gid"
        clv = trades[col].astype(str).to_numpy()
        br = boot_roi(profit, cost, clv, seed=next_seed())
        rec = dict(id=f"ROI|{arm_label}|taker|{cl_name}", part="f3", kind="roi",
                   family="f3_roi", arm=arm_label, regime=regime, band=band,
                   policy=policy, spec=spec_name, period="ALL", market="ALL",
                   fold="F3", liquidity="taker", cluster=cl_name,
                   n=int(len(trades)), n_games=int(trades["gid"].nunique()),
                   n_dates=int(trades["date"].nunique()),
                   avg_price=float(price.mean()), hit_rate=float(won.mean()),
                   roi=float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
                   ci=br["ci"], p_value=br["p_two"], p_pos=br["p_pos"],
                   n_clusters=br["n_clusters"], profit_sum=float(profit.sum()),
                   cost_sum=float(cost.sum()), status="ok")
        TESTS.append(rec); out.append(rec)
    return out


def run_f3_roi(z):
    log("=== F3 real-ask taker ROI arms (exact ceil 0.07 fee; spread<=0.05) ===")
    regimes = [("ALL", "all period legs", np.ones(len(z), dtype=bool))]
    for per in PERIODS:
        for market in ["total", "spread"]:
            m = (z["period"] == per) & (z["market"] == market)
            regimes.append((f"{per}|{market.upper()}", f"{per} {market}", m.to_numpy(bool)))
    bands = [("all", np.ones(len(z), dtype=bool)),
             ("35-65", (z["mid_yes"] >= 0.35) & (z["mid_yes"] <= 0.65)),
             ("70-92", (z["mid_yes"] >= 0.70) & (z["mid_yes"] <= 0.92))]
    arm_trades, arm_rows = [], []
    for spec in ["CONST_PERIOD_T", "VAR_T2735U"]:
        pcol = f"p_{spec}"
        if pcol not in z.columns:
            continue
        for rkey, rdesc, rmask in regimes:
            for bkey, bmask in bands:
                mask = np.asarray(rmask, bool) & np.asarray(bmask, bool)
                for policy in ["yes", "no", "edge"]:
                    label = f"{rkey}|{bkey}|{policy}|{pcol}"
                    tr = trade_table(z, mask, pcol=pcol, policy=policy, edge_min=0.01)
                    if tr is None:
                        arm_rows.append(dict(arm=label, regime=rkey, regime_desc=rdesc,
                                             band=bkey, policy=policy, spec=pcol,
                                             n=int(mask.sum()), status="skipped_n<20"))
                        continue
                    tests = add_taker_tests(tr, label, rkey, bkey, policy, pcol)
                    arm_trades.append(dict(label=label, trades=tr, regime=rkey,
                                           band=bkey, policy=policy, spec=pcol))
                    g = [t for t in tests if t["cluster"] == "gid"]
                    d = [t for t in tests if t["cluster"] == "date"]
                    mmix = tr.groupby(["period", "market"]).size().to_dict() if "period" in tr.columns else {}
                    arm_rows.append(dict(arm=label, regime=rkey, regime_desc=rdesc, band=bkey,
                                         policy=policy, spec=pcol, n=tests[0]["n"],
                                         n_games=tests[0]["n_games"], n_dates=tests[0]["n_dates"],
                                         avg_price=tests[0]["avg_price"], hit_rate=tests[0]["hit_rate"],
                                         roi=tests[0]["roi"],
                                         ci_gid=g[0]["ci"] if g else None,
                                         ci_date=d[0]["ci"] if d else None,
                                         p_gid=g[0]["p_value"] if g else None,
                                         p_date=d[0]["p_value"] if d else None,
                                         market_mix={str(k): int(v) for k, v in mmix.items()},
                                         model_conditioned=bool(policy == "edge"), status="ok"))
    log(f"  ROI arms={len(arm_trades)} (formal tests={len(TESTS)})")
    return arm_trades, arm_rows


def merge_maker_trades(trades, sh):
    if trades is None or len(trades) == 0 or sh is None or len(sh) == 0:
        return None
    sm = sh[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid",
             "L_1c", "fill_1c", "ask"]].copy()
    sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd", "ask": "_sh_ask"})
    m = trades.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
    if not len(m):
        return None
    m["gid"] = m["_sh_gid"].astype(str)
    m["slate_date"] = m["_sh_sd"].astype(str)
    m["hit"] = m["won"].astype(float)
    m["ask"] = m["_sh_ask"].astype(float)
    return m


def run_maker_sim(arm_trades):
    log("=== maker fill-conditional sim (FBQ-404 shadow_sim via maker_fill_simulator) ===")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing", arms=[], shadow_cache_rows=0,
                    n_maker_arms_matched=0, note="shadow_sim missing")
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
        ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        return dict(error=str(e), arms=[], shadow_cache_rows=0,
                    n_maker_arms_matched=0, note=str(e))
    arms_out = []; matched_store = {}
    for arm in arm_trades:
        tr = arm["trades"]
        if tr is None or len(tr) < MIN_CELL_N:
            continue
        m = merge_maker_trades(tr, sh)
        n_match = int(len(m)) if m is not None else 0
        arms_out.append(dict(arm=arm["label"], regime=arm["regime"], band=arm["band"],
                             policy=arm["policy"], n_trades=int(len(tr)), n_matched=n_match,
                             cov=float(n_match / max(len(tr), 1))))
        if m is not None and len(m) >= MIN_CELL_N:
            matched_store[arm["label"]] = m
            for lim_col, fill_col, tag in [("L_bid", "fill_bid", "bid"), ("L_1c", "fill_1c", "bid1c")]:
                st = ms.cell_stats(m, lim_col, fill_col, B=B_BOOT, seed=next_seed(), include_date=True)
                if st is None:
                    continue
                pt = st["point"]
                for cl_name in ["gid", "date"]:
                    bg = st.get("ci_gid" if cl_name == "gid" else "ci_date", {})
                    p_pos = bg.get("p_roi_fill_pos")
                    p_two = float(min(1.0, 2 * p_pos)) if p_pos is not None else None
                    rec = dict(id=f"MAKER|{arm['label']}|{tag}|{cl_name}", part="f3",
                               kind="maker", family="f3_maker", arm=arm["label"],
                               regime=arm["regime"], band=arm["band"], policy=arm["policy"],
                               spec=arm.get("spec"), fold="F3", liquidity="maker",
                               variant=tag, cluster=cl_name, n=int(pt.get("n", len(m))),
                               n_fill=int(pt.get("n_fill", 0)),
                               n_games=int(pt.get("n_games", 0) or 0),
                               n_dates=int(pt.get("n_dates", 0) or 0),
                               fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                               y_fill=pt.get("y_fill"),
                               adverse_vs_all=pt.get("adverse_vs_all"),
                               roi_uncond=pt.get("roi_uncond_ceil"),
                               roi_fill=pt.get("roi_fill_ceil"),
                               ci=bg.get("roi_fill_ceil"), p_value=p_two, p_pos=p_pos,
                               n_clusters=bg.get("n_clusters"), status="ok")
                    TESTS.append(rec)
        log(f"  maker {arm['label']}: matched={n_match}/{len(tr)}")
    shadow_quotes_present = SHADOW_QUOTES.exists()
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)),
                n_maker_arms_matched=len(matched_store),
                shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
                shadow_series=sorted(sh["series"].astype(str).unique().tolist()),
                shadow_quotes_db_present=bool(shadow_quotes_present),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil. shadow_sim cache has "
                      "NCAAB totals/spreads and NBA/NHL props only; NBA 1Q/1H period series have "
                      "zero overlap, so no maker ROI claim is made. shadow_quotes.db is offloaded."))


# ---------------------------------------------------------------------------
# Multiplicity, gates, audits, frozen evaluator
# ---------------------------------------------------------------------------
def apply_multiplicity():
    p = np.array([np.nan if t.get("p_value") is None else float(t.get("p_value")) for t in TESTS], float)
    qbh = bh_adjust(p); qholm = holm_adjust(p)
    for t, qb, qh in zip(TESTS, qbh, qholm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    fam = pd.Series([str(t.get("family", "")) for t in TESTS])
    for f in fam.unique():
        idx = np.where(fam.to_numpy() == f)[0]
        qf = bh_adjust(p[idx])
        for i, q in zip(idx, qf):
            TESTS[i]["q_bh_family"] = None if not np.isfinite(q) else float(q)
    n_total = len(TESTS); n_p = int(np.isfinite(p).sum())
    log(f"multiplicity: tests={n_total} with_p={n_p} BH<=0.05={int(np.nansum(qbh<=0.05))} "
        f"Holm<=0.05={int(np.nansum(qholm<=0.05))}")
    return dict(n_tests=n_total, n_with_p=n_p,
                n_bh_0_05=int(np.nansum(qbh <= 0.05)),
                n_holm_0_05=int(np.nansum(qholm <= 0.05)),
                n_family_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh_family") is not None
                                          and t["q_bh_family"] <= 0.05)),
                method="Benjamini-Hochberg + Holm across all formal tests; family-level BH also stored")


def compute_gates():
    def is_sig_improve(t):
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh"); d = t.get("delta")
        return (d is not None and ci[1] is not None and q is not None
                and d < 0 and ci[1] < 0 and q <= 0.05)

    hist_pass = [t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "score"
                 and t.get("fold") in ("F1", "F2") and t.get("metric") in ("brier", "logloss")
                 and t.get("baseline") == "B1_MARKET_CLOSE_SQRT_T" and is_sig_improve(t)]
    key = lambda t: (t.get("period"), t.get("group"), t.get("market"), t.get("metric"),
                     t.get("band"), t.get("cluster"))
    f1_keys = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2_keys = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched_hist = sorted(f1_keys & f2_keys)
    hist_pass_matched = bool(matched_hist)

    # F3 ROI pass both cluster CIs > 0 AND global BH q<=0.05
    roi_groups = {}
    for t in TESTS:
        if t.get("kind") not in ("roi", "maker") or t.get("fold") != "F3":
            continue
        base = t["id"].rsplit("|", 1)[0]
        roi_groups.setdefault(base, {})[t.get("cluster")] = t
    roi_pass_both = []; roi_pass_gid_only = []; roi_details = []
    for base, d in roi_groups.items():
        val_key = "roi" if "roi" in d.get("gid", {}) else "roi_fill"
        def ok(t):
            if t is None:
                return False
            v = t.get(val_key); ci = t.get("ci") or [None, None]; q = t.get("q_bh")
            return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                    and q is not None and q <= 0.05)
        if ok(d.get("gid")) and ok(d.get("date")):
            roi_pass_both.append(base)
            roi_details.append(d.get("gid"))
        if ok(d.get("gid")):
            roi_pass_gid_only.append(base)

    # F3 scoring vs real Kalshi mid pass count (diagnostic, not EDGE gate)
    f3_score_pass = [t for t in TESTS if t.get("part") == "f3" and t.get("kind") == "score"
                     and t.get("baseline") == "B1_MARKET_MID" and is_sig_improve(t)]

    EDGE = bool(hist_pass_matched and bool(roi_pass_both))
    DEPLOYABLE_FIX = bool(hist_pass_matched)  # |Delta_AS| not available (0 maker overlap)
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=bool(f1_keys), hist_pass_F2=bool(f2_keys),
        hist_pass_matched=hist_pass_matched,
        n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[list(x) for x in matched_hist[:40]],
        f3_score_pass_vs_real_mid=bool(f3_score_pass),
        n_f3_score_pass_vs_real_mid=len(f3_score_pass),
        adverse_sel_reduction_pass=False, n_as_pass=0,
        f3_roi_pass_both=bool(roi_pass_both),
        n_f3_roi_pass_both=len(roi_pass_both),
        n_f3_roi_pass_gid_only=len(roi_pass_gid_only),
        f3_roi_pass_examples=roi_pass_both[:12] + roi_pass_gid_only[:12],
        note=("EDGE = matched F1&F2 OOS Brier/logloss improvement vs B1_market_close naive sqrt(t) "
              "Student-t (BH q<=0.05) AND positive real-ask taker/maker ROI on F3 (both gid and "
              "ET-date cluster CIs >0, BH q<=0.05). DEPLOYABLE_FIX = matched F1&F2 OOS improvement "
              "(BH q<=0.05) OR |Delta_AS| reduction; maker arms have zero overlap so no |Delta_AS| claim. "
              "Historical 1H F1/F2 is not estimable because 2023-24/2024-25 1H team scores are absent.")
    )


def realvig_and_db_audit():
    con = duckdb.connect()
    try:
        ps = con.execute(f"""
            SELECT sport, market, price_source, count(*) n,
                   avg(ask - fair) vig,
                   sum(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask
            FROM read_parquet('{LEGS_PATH}')
            WHERE sport = 'NBA' GROUP BY 1,2,3 ORDER BY n DESC
        """).df().to_dict("records")
        game_rows = con.execute(f"""
            SELECT sport, lower(market) market, price_source, count(*) n
            FROM read_parquet('{LEGS_PATH}')
            WHERE sport = 'NBA' AND (lower(market) IN ('total','spread')
                  OR lower(market) LIKE '%total%' OR lower(market) LIKE '%spread%'
                  OR lower(market) LIKE '%1q%' OR lower(market) LIKE '%1h%')
            GROUP BY 1,2,3
        """).df().to_dict("records")
        tl_rows = con.execute(f"""
            SELECT count(*) n FROM read_parquet('{LEGS_PATH}')
            WHERE sport = 'NBA' AND price_source = 'translated_main_fair'
              AND (lower(market) IN ('total','spread') OR lower(market) LIKE '%total%'
                   OR lower(market) LIKE '%spread%')
        """).fetchone()[0]
    except Exception as e:
        ps = []; game_rows = []; tl_rows = None
        log(f"realvig audit warning: {e}")
    con.close()
    oh = {}
    try:
        s = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        oh["tables"] = [r[0] for r in s.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        oh["prop_lines_by_sport_market"] = [
            dict(sport=r[0], market=r[1], n=int(r[2])) for r in
            s.execute("SELECT sport, market, count(*) FROM prop_lines GROUP BY 1,2 ORDER BY 3 DESC").fetchall()]
        oh["events_by_sport"] = [
            dict(sport=r[0], n=int(r[1]), date_min=r[2], date_max=r[3]) for r in
            s.execute("SELECT sport, count(*), min(commence_time), max(commence_time) FROM events GROUP BY 1").fetchall()]
        s.close()
    except Exception as e:
        oh["error"] = str(e)
    sq = dict(present=bool(SHADOW_QUOTES.exists()))
    if SHADOW_QUOTES.exists():
        try:
            s = sqlite3.connect(f"file:{SHADOW_QUOTES}?mode=ro", uri=True)
            sq["tables"] = [r[0] for r in s.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
            s.close()
        except Exception as e:
            sq["error"] = str(e)
    return dict(
        fs_parlay_legs_nba_price_source_rows=ps,
        fs_parlay_legs_nba_game_or_period_rows=game_rows,
        translated_main_fair_nba_game_or_period_rows=int(tl_rows) if tl_rows is not None else None,
        odds_hist_audit=oh,
        shadow_quotes_db_audit=sq,
        note=("fs_parlay_legs NBA rows are player props only (pts/reb/ast/tpm); zero NBA game "
              "total/spread or 1Q/1H period rows; translated_main_fair is never used for ROI/EDGE. "
              "Historical F1/F2 baseline B1_market_close = real full-game ESPN/DraftKings closing "
              "line with naive sqrt(t) Student-t scaling (no historical period quotes exist locally, "
              "ESS-002). F3 ROI uses real Kalshi period asks only. odds_hist.db read-only (prop_lines "
              "only). shadow_quotes.db read-only if present; offloaded in this environment."))


def run_frozen_eval(z):
    log("=== frozen_evaluator + blind_recompute on primary F3 VAR_T2735U diagnostic ===")
    fsum = dict(preds_rows=0, variant=None,
                guidance=("F3 mapped real Kalshi NBA 1Q/1H period legs with full-game quote_time_log "
                          "lines; p_market=real yes ask; p_model=VAR_T2735U; taker fee"))
    blind_summary = None
    tmp_csv = WORK / "tmp_preds_F3.csv"
    outj = WORK / "tmp_eval_F3.json"
    cpath = WORK / "tmp_claimed.json"
    try:
        if z is None or len(z) < 50 or "p_VAR_T2735U" not in z.columns:
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": z["y_yes"].astype(int).to_numpy(),
            "p_market": z["ya"].to_numpy(float),
            "p_model": z["p_VAR_T2735U"].to_numpy(float),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": z["ticker"].astype(str).to_numpy(),
            "series": z["family"].astype(str).to_numpy(),
        })
        fsum["preds_rows"] = int(len(pdf))
        WORK.mkdir(parents=True, exist_ok=True)
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_PERIOD_VAR_T2735U_YES_all",
               "--family", "fbq494_period_variance_scaling", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["variant"] = "F3_PERIOD_VAR_T2735U_YES_all"
            fsum["metrics"] = {k: met.get(k) for k in keep_keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                      "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
                s = json.dumps(bj)
                if "fbq494_work" in s or "tmp_" in s:
                    bj = {"result": bj.get("result"), "n_recomputed": bj.get("n_recomputed"),
                          "tol": bj.get("tol"), "comparisons": bj.get("comparisons")}
            blind_summary = bj
        for pth in (tmp_csv, outj, cpath):
            try:
                pth.unlink()
            except Exception:
                pass
        try:
            if WORK.exists() and not any(WORK.iterdir()):
                WORK.rmdir()
        except Exception:
            pass
    except Exception as e:
        fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------
def save_outputs(result):
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    r = result; g = r["gates"]; cov = r["f3_coverage"]
    L = []
    L.append("# FBQ-494: NBA 1Q & 1H Alt-Spread/Total Variance-Scaling Audit")
    L.append("")
    L.append("Empirical `sigma_1Q` / `sigma_1H` non-`sqrt(t)` distortion by spread and pace, with leak-free causal variance models tested OOS vs `B1_market_close` (F1/F2) and real Dec-2026 Kalshi period mids/asks (F3).")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={cov['full_f3_coverage_gate']}")
    L.append(f"- **Gates detail:** hist F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched_spec={g['hist_pass_matched']} ({len(g['matched_hist_specs'])} matched keys); F3 real-ask ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, gid-only={g['n_f3_roi_pass_gid_only']}); F3 score vs real mid pass={g['f3_score_pass_vs_real_mid']} (n={g['n_f3_score_pass_vs_real_mid']})")
    L.append(f"- **Multiplicity:** tests={r['multiplicity']['n_tests']} (with p={r['multiplicity']['n_with_p']}); BH<=0.05={r['multiplicity']['n_bh_0_05']}; Holm<=0.05={r['multiplicity']['n_holm_0_05']}; family BH<=0.05={r['multiplicity']['n_family_bh_0_05']}")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results.jsonl rows={cov['results_jsonl']['n_rows']:,}, settled ET dates={cov['results_jsonl']['unique_settled_dates']}; mapped period legs={r['f3_total_legs']:,} across {r['f3_mapping']['n_dates']} ET dates / {r['f3_mapping']['n_games']} games; ET slate_date from UTC; Nov 28-29 excluded; real Kalshi asks only; exact ceil 0.07 fee; spread<=0.05.")
    L.append(f"- **Guardrails:** fs_parlay_legs NBA rows by price_source={json.dumps(r['realvig_audit']['fs_parlay_legs_nba_price_source_rows'])}; NBA game/period rows={r['realvig_audit']['fs_parlay_legs_nba_game_or_period_rows']}; translated_main_fair game/period rows={r['realvig_audit']['translated_main_fair_nba_game_or_period_rows']}; odds_hist.db read-only prop-only audit; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` cache rows={r['maker']['shadow_cache_rows']:,} (shadow dates={r['maker'].get('shadow_dates')}); matched arms={r['maker'].get('n_maker_arms_matched')}; no maker ROI claim; read-only SQLite only; no live/API/secrets/git push.")
    L.append("")
    L.append("## 1. Data, Split & Availability")
    L.append(f"- Read-only inputs: `nba_espn_2023_2026.csv`, `data/nba_1q/player_q1.pkl`, `data/nba_factors/summary_slim/*.json`, `data/nba_factors/team_games.pkl`, `data/raw/nba_v2/summary/*.json`, `data/raw/nba_v2/updates/*/*.json`, `research/strategy_lab/leg_selection_grid_data/periods/snapshots.json` + `mk_KXNBA1Q*/1H*.json`, Dec-2026 `quote_time_log` + `results.jsonl`, `fs_parlay_legs.parquet` (audit only), `data/odds_hist.db` (`?mode=ro`, audit only), `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.")
    L.append(f"- Split: F1 `2023-24 -> 2024-25`; F2 `2023-24..2024-25 -> 2025-26`; F3 Dec-2026 real Kalshi period asks ({r['f3_mapping']['n_dates']} ET dates, {r['f3_mapping'].get('date_min')}..{r['f3_mapping'].get('date_max')} after quote_time_log overlap; Nov 28-29 excluded); zero gid overlap across seasons; no test gid in train.")
    L.append(f"- Historical games: {json.dumps(r['data_audit']['games_by_season'])}; dropped missing closing lines: {json.dumps(r['data_audit'].get('dropped_missing_lines'))}; Q1 outcomes coverage {json.dumps(r['data_audit']['q1_coverage_by_season'])}; 1H outcomes coverage {json.dumps(r['data_audit']['h1_coverage_by_season'])}.")
    L.append(f"- Q1 validation (`player_q1` vs official `summary_slim` linescores 2025-26): {json.dumps(r['data_audit']['q1_validation_player_q1_vs_summary_slim_2025_26'])}")
    L.append(f"- 1H availability limit: {r['data_audit']['h1_hist_note']}")
    L.append(f"- F3 outcome validation: linescore-derived y agrees with Kalshi `mk_*.json` results on all matched legs; dropped={json.dumps(r['f3_mapping']['drop'])}; qts==tip fraction={fnum(r['f3_mapping'].get('qts_eq_tip_frac'),3)} (pre-tip closing snapshot included; strict qts<tip legs={r['f3_mapping'].get('strict_pre_tip_legs')}).")
    L.append(f"- Historical F1/F2 baseline note: no historical book/Kalshi 1Q/1H quotes exist locally (ESS-002; odds_hist only player props). `B1_market_close` for F1/F2 is the real full-game closing line (ESPN/DraftKings close) with naive linear mean and `sqrt(t)` Student-t scaling; a Gaussian `B1_cont` diagnostic is also reported but never used as the gate baseline.")
    L.append("")
    L.append("## 2. Empirical sigma_1Q / sigma_1H Distortion vs Naive sqrt(t)")
    L.append("`ratio = sigma_period / (sigma_full_game * sqrt(t))`; t=0.25 for 1Q, 0.50 for 1H; `bias = mean(actual_period - market_line*t)`.")
    rows = []
    for per in PERIODS:
        sa = r["sigma_audit"].get(per, {})
        for x in sa.get("by_season", []):
            rows.append([per, x["group"], x["n"], fnum(x["total_sigma"],2), fnum(x["total_sigma_naive"],2),
                         fnum(x["total_ratio"],3), fnum(x["total_resid_mean"],2),
                         fnum(x["spread_sigma"],2), fnum(x["spread_sigma_naive"],2),
                         fnum(x["spread_ratio"],3), fnum(x["spread_resid_mean"],2)])
    L.append(md_table(["period","group","n","sigma_tot","naive_tot","ratio_tot","bias_tot","sigma_spr","naive_spr","ratio_spr","bias_spr"], rows))
    L.append("")
    L.append("Regime ratios by spread magnitude and pace (total-line terciles):")
    rr = []
    for per in PERIODS:
        sa = r["sigma_audit"].get(per, {})
        for x in sa.get("regime", []):
            if x["bucket_type"] in ("spread_bucket", "pace_bucket"):
                rr.append([per, x["bucket_type"], x["bucket"], x["n"],
                           fnum(x["total_ratio"],3), fnum(x["spread_ratio"],3),
                           fnum(x["total_bias"],2), fnum(x["spread_bias"],2)])
    L.append(md_table(["period","bucket_type","bucket","n","ratio_tot","ratio_spr","bias_tot","bias_spr"], rr))
    L.append("- Cross spread_x_pace cells are stored in JSON `sigma_audit`.")
    L.append("")
    L.append("## 3. Feature Groups & t2735u Creative Candidates")
    L.append(f"- **Core spread/pace:** `{FEAT_SPREAD_PACE}`")
    L.append(f"- **t2735u invented causal candidates:** `{FEAT_T2735U}`")
    L.append("- All features are strictly pre-tip causal from prior team games (no same-game targets, no future data). Candidate variables include prior Q1 scoring share, prior Q1/H1 pace, prior blowout/close rates, prior margin/total volatility, prior 3PA/FTA rates, prior starter minutes / bench share / Q4 close starter minutes, rest/B2B, and interactions with spread.")
    L.append("")
    L.append("## 4. Historical OOS F1/F2 vs B1_market_close (1Q)")
    L.append("Negative delta = model loss lower than `B1_market_close` naive `sqrt(t)` Student-t baseline. Formal gate requires same cell to pass F1 and F2 with BH q<=0.05. 1H historical F1/F2 is not estimable (missing 2023-24/2024-25 1H team scores). `b1_sigma` is the naive `sqrt(t)*full-game residual SD`; `const_sigma` is the fitted Student-t scale parameter (not the raw SD); `realized_sd` is the empirical test residual SD.")
    hrows = []
    for s in r["hist_summaries"]:
        hrows.append([s["period"], s["market"], s["fold"], s["spec"], s["n_train"], s["n_test"],
                      fnum(s["baseline_sigma_period"],3), fnum(s["realized_sd"],3),
                      fnum(s["sigma_const"],3) if s["spec"]=="CONST_PERIOD_T" else "-",
                      fnum(s["df_model"],2), fnum(s["baseline_df"],2)])
    L.append(md_table(["period","market","fold","spec","n_train","n_test","b1_sigma","realized_sd","const_sigma","df_model","df_b1"], hrows))
    L.append("")
    L.append("Formal historical OOS score tests (all cells in JSON):")
    ht = [t for t in r["tests"] if t.get("part") == "hist" and t.get("kind") == "score" and t.get("cluster") == "gid" and t.get("band") == "all"]
    ht_rows = []
    for t in ht:
        ht_rows.append([t["period"], t["market"], t["fold"], t["group"], t["metric"], t["n"],
                        fnum(t["base_loss"],4), fnum(t["model_loss"],4), fnum(t["delta"],5),
                        ci_str(t["ci"],4), fnum(t["p_value"],4), fnum(t["q_bh"],4)])
    L.append(md_table(["per","mkt","fold","spec","metric","n","b1_loss","model_loss","delta","CI_gid","p","q_BH"], ht_rows))
    L.append(f"- Matched F1&F2 hist pass keys: {len(g['matched_hist_specs'])}; examples={json.dumps(g['matched_hist_specs'][:12])}")
    L.append("")
    L.append("## 5. F3 Real Kalshi Period Scoring & Real-Ask Taker ROI")
    L.append("B1_market_close on F3 = real Kalshi period mid `(bid+ask)/2` (real-vig, spread<=0.05). Model probabilities use full-game quote_time_log main lines + causal team features. ROI uses real yes ask (`ask`) or no ask (`1-bid`), exact ceil 0.07 taker fee, no synthetic zero-vig rows.")
    f3rows = []
    for s in r["f3_scoring_summary"]:
        f3rows.append([s["period"], s["market"], s["n"], s["n_games"], s["n_dates"],
                       fnum(s["mid_brier"],4), fnum(s["CONST_PERIOD_T_brier"],4),
                       fnum(s["VAR_SPREAD_PACE_brier"],4), fnum(s["VAR_T2735U_brier"],4),
                       fnum(s["mid_logloss"],4), fnum(s["VAR_T2735U_logloss"],4)])
    L.append(md_table(["per","mkt","n","games","dates","mid_brier","const_brier","sp_br","t2735u_brier","mid_ll","t2735u_ll"], f3rows))
    L.append("")
    L.append("F3 real-ask taker ROI arms (selected/all; full list in JSON):")
    arows = []
    for a in r["f3_arm_summary"]:
        if a.get("status") != "ok":
            continue
        arows.append([a["arm"], a["n"], a["n_games"], a["n_dates"], fnum(a.get("avg_price"),3),
                      fnum(a.get("hit_rate"),3), fnum(a.get("roi"),4,True),
                      ci_str(a.get("ci_gid"),2,True), ci_str(a.get("ci_date"),2,True),
                      fnum(a.get("p_gid"),4)])
    L.append(md_table(["arm","n","games","dates","avg_px","hit","ROI","CI_gid","CI_date","p_gid"], arows[:60]))
    L.append(f"- Total arms: {len([a for a in r['f3_arm_summary'] if a.get('status')=='ok'])}; both-cluster BH pass={g['n_f3_roi_pass_both']}; examples={g['f3_roi_pass_examples']}")
    L.append("")
    L.append("## 6. Maker Sim, Guardrails, Frozen Evaluator")
    L.append(f"- Maker: {r['maker'].get('note','')} shadow rows={r['maker'].get('shadow_cache_rows')}, dates={r['maker'].get('shadow_dates')}, series={r['maker'].get('shadow_series')}, matched arms={r['maker'].get('n_maker_arms_matched')}.")
    L.append(f"- Real-vig audit: {r['realvig_audit']['note']}")
    L.append(f"- odds_hist tables={r['realvig_audit']['odds_hist_audit'].get('tables')}; prop_lines markets={r['realvig_audit']['odds_hist_audit'].get('prop_lines_by_sport_market')}")
    L.append(f"- shadow_quotes.db audit={r['realvig_audit']['shadow_quotes_db_audit']}")
    L.append(f"- Frozen evaluator variant: {r.get('frozen_evaluator',{}).get('variant')}; metrics={json.dumps(r.get('frozen_evaluator',{}).get('metrics'))}")
    L.append(f"- blind_recompute={json.dumps(r.get('blind_recompute'))[:700]}")
    L.append("")
    L.append("## 7. Why It Missed / Limitations")
    L.append(f"- {r['why_it_missed']}")
    for x in r.get("limitations", []):
        L.append(f"- {x}")
    L.append(f"- Next hypothesis: {r.get('next_hypothesis')}")
    L.append("")
    L.append("## 8. Artifacts")
    L.append(f"- Script: `{Path(__file__).name}`; Metrics: `{OUT_JSON.name}`; Report: `{OUT_MD.name}`; 5-line summary appended to `MASTER_FINDINGS.md` after verifier PASS; temp prediction dumps deleted; no SQLite writes/live/API/secrets/git push.")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")

    # Verify & append 5-line summary only on PASS and only once
    try:
        vr = subprocess.run(["python3", str(VERIFY), str(OUT_JSON)], capture_output=True, text=True)
        vtxt = (vr.stdout or "") + (vr.stderr or "")
        log(f"verify_study_evidence exit={vr.returncode}: {vtxt.strip()[-300:]}")
        if vr.returncode == 0:
            mf = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
            marker = "## FBQ-494 verified summary"
            if marker in mf:
                log("MASTER_FINDINGS already has FBQ-494 summary; skipping duplicate append")
                return
            near = None
            near_d = 1e9
            for a in r["f3_arm_summary"]:
                if a.get("status") != "ok":
                    continue
                if a.get("ci_gid") and a["ci_gid"][0] is not None and a.get("roi") is not None:
                    d = abs(a["ci_gid"][0]) + abs(a["roi"])
                    if d < near_d:
                        near_d = d; near = a
            nm_txt = (f"{near.get('arm')} n={near.get('n')} ROI={fnum(near.get('roi'),4,True)} "
                      f"CI_gid={ci_str(near.get('ci_gid'),2,True)} CI_date={ci_str(near.get('ci_date'),2,True)}"
                      if near else "none")
            mlines = [
                f"## FBQ-494 verified summary ({datetime.now(ET).strftime('%Y-%m-%d')})",
                f"1. **FBQ-494 NBA 1Q/1H alt-spread/total variance-scaling audit: verdict={r['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; tests={r['multiplicity']['n_tests']}, BH<=0.05={r['multiplicity']['n_bh_0_05']}, Holm<=0.05={r['multiplicity']['n_holm_0_05']}; F3 coverage gate={cov['full_f3_coverage_gate']}).",
                f"2. **Empirical distortion:** sigma ratios vs naive sqrt(t)*full-game sigma (pooled) 1Q total={fnum(r['sigma_audit'].get('1Q',{}).get('by_season',[{}])[0].get('total_ratio'),3)} spread={fnum(r['sigma_audit'].get('1Q',{}).get('by_season',[{}])[0].get('spread_ratio'),3)}; 1H total={fnum(r['sigma_audit'].get('1H',{}).get('by_season',[{}])[0].get('total_ratio'),3)} spread={fnum(r['sigma_audit'].get('1H',{}).get('by_season',[{}])[0].get('spread_ratio'),3)}; regime tables stored in JSON.",
                f"3. **OOS vs B1_market_close:** historical F1/F2 matched keys={len(g['matched_hist_specs'])} (F1 pass={g['hist_pass_F1']}, F2 pass={g['hist_pass_F2']}; 1H historical F1/F2 not estimable due missing 2023-24/24-25 1H linescores); F3 mapped period legs={r['f3_total_legs']} across {r['f3_mapping']['n_dates']} ET dates / {r['f3_mapping']['n_games']} games; real-ask taker ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, gid-only={g['n_f3_roi_pass_gid_only']}); nearest arm={nm_txt}.",
                f"4. **Guardrails:** fs_parlay_legs NBA game/period rows={r['realvig_audit']['fs_parlay_legs_nba_game_or_period_rows']}; translated_main_fair game/period rows={r['realvig_audit']['translated_main_fair_nba_game_or_period_rows']}; odds_hist.db read-only prop-only; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` ({r['maker'].get('n_maker_arms_matched')} matched arms; zero NBA 1Q/1H overlap, no maker ROI claim); ET slate_date joins + full 15+ date/23k+ leg quote_time_log+results.jsonl coverage; real Kalshi asks + exact ceil fees + spread<=0.05; Nov 28-29 excluded; no live/API/secrets/git push.",
                f"5. **Artifacts:** script `{Path(__file__).name}`, JSON `{OUT_JSON.name}`, MD `{OUT_MD.name}`; frozen_evaluator+blind_recompute run on primary F3 VAR_T2735U diagnostic then temp preds deleted; verify_study_evidence PASS.",
            ]
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n" + "\n".join(mlines) + "\n")
            log("appended 5-line summary to MASTER_FINDINGS.md")
        else:
            log(f"verify failed; not appending MASTER_FINDINGS: {vtxt.strip()[-500:]}")
    except Exception as e:
        log(f"verify/append warning: {e}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f"{STUDY} start")
    # no-overwrite guard for target reports
    for pth in [OUT_JSON, OUT_MD]:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(pth.relative_to(ROOT))],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {pth} is git-tracked; aborting")
    hist, data_audit = load_historical_panel()
    games_2026 = parse_2026_27_games()
    ss = parse_summary_slim()
    tg2 = build_team_game_log(hist, games_2026, ss)
    hist = build_game_features(hist, tg2)
    # audit sigma ratios
    sigma_audit = sigma_ratio_table(hist)
    # historical OOS
    hist_out = run_hist_oos(hist)
    # F3 global coverage + panel
    cov_full, res_map = load_global_coverage()
    main_lines = load_quote_main_lines()
    f3, f3_map = load_f3_panel(games_2026, main_lines)
    # F3 game features
    gm_f3 = build_game_features_f3(f3, games_2026, tg2) if len(f3) else pd.DataFrame()
    # final models on all historical
    fits = fit_final_specs(hist)
    z = attach_f3_predictions(f3, gm_f3, fits) if len(f3) and len(gm_f3) else pd.DataFrame()
    f3_scoring = run_f3_scoring(z) if len(z) else dict(summary=[], n_tests=0)
    arm_trades, arm_rows = run_f3_roi(z) if len(z) else ([], [])
    maker = run_maker_sim(arm_trades)
    mult = apply_multiplicity()
    gates = compute_gates()
    frozen, blind = run_frozen_eval(z) if len(z) else (dict(preds_rows=0), None)
    verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")
    rv_audit = realvig_and_db_audit()
    # F3 empirical descriptive ratio (matched period games)
    f3_sigma = {}
    if len(gm_f3):
        for per, suf in [("1Q", "q1"), ("1H", "h1")]:
            if f"y_{suf}_tot" not in gm_f3.columns:
                continue
            t = T_MAP[per]
            # full-game residual using quote main lines
            rf_tot = gm_f3["full_total"] - gm_f3["total_line"]
            rf_mar = gm_f3["full_margin"] + gm_f3["spread_line"]
            yt = gm_f3[f"y_{suf}_tot"]; ym = gm_f3[f"y_{suf}_mar"]
            mu_t = gm_f3["total_line"] * t; mu_m = -gm_f3["spread_line"] * t
            f3_sigma[per] = dict(n=int(len(gm_f3)),
                                 total_ratio=float(np.std(yt - mu_t, ddof=1) / (np.std(rf_tot, ddof=1) * math.sqrt(t))),
                                 spread_ratio=float(np.std(ym - mu_m, ddof=1) / (np.std(rf_mar, ddof=1) * math.sqrt(t))),
                                 total_bias=float((yt - mu_t).mean()), spread_bias=float((ym - mu_m).mean()))
    # pass arm details / near miss
    pass_arm_details = []
    for a in arm_rows:
        if a.get("status") == "ok" and a.get("arm") in gates.get("f3_roi_pass_examples", []):
            pass_arm_details.append(a)
    near = None; near_d = 1e9
    for a in arm_rows:
        if a.get("status") != "ok":
            continue
        if a.get("ci_gid") and a["ci_gid"][0] is not None and a.get("roi") is not None:
            d = abs(min(0.0, a["ci_gid"][0])) + abs(min(0.0, a.get("ci_date", [None, None])[0] or 0.0)) + abs(a["roi"])
            if d < near_d:
                near_d = d; near = a
    if verdict == "NO EDGE":
        why = ("No matched F1&F2 OOS improvement vs B1_market_close with BH q<=0.05, and no F3 real-ask "
               "taker arm has both gid and ET-date cluster CIs >0 with BH q<=0.05.")
    elif verdict == "DEPLOYABLE FIX":
        why = (f"DEPLOYABLE_FIX gate met via matched F1&F2 OOS 1Q improvements vs B1_market_close naive sqrt(t) "
               f"Student-t baseline (matched keys={len(gates['matched_hist_specs'])}; BH q<=0.05). EDGE=False: "
               f"F3 real-ask taker ROI has no arm with both gid+date CIs>0 and BH q<=0.05; maker period arms have "
               f"zero overlap with mandated shadow_sim cache; nearest arm={json.dumps(near)}. Historical 1H F1/F2 "
               f"is not estimable (missing 2023-24/2024-25 1H linescores); F3 real Kalshi mid may already embed "
               f"period variance recalibration.")
    else:
        why = ("EDGE gate met: historical matched F1&F2 OOS improvements exist and an F3 real-ask arm passes "
               "both gid+ET-date CIs and BH q<=0.05. Caveat: historical 1H F1/F2 is not estimable; treat with "
               "forward confirmation.")
    limitations = [
        "No historical 1Q/1H period book/Kalshi quotes exist locally (ESS-002; odds_hist has player props only). F1/F2 B1_market_close is therefore a real full-game closing-line anchor with naive sqrt(t) Student-t scaling, not a historical period quote; this tests non-sqrt(t) distortion against the market-close-anchored scaling assumption.",
        "Historical 1H team scores exist only for 2025-26 (summary_slim), so 1H F1/F2 OOS is not estimable; 1H empirical ratio (2025-26) and 1H F3 model (trained on 2025-26 only) are reported separately and are not part of the strict F1&F2 matched gate.",
        "F3 period snapshots are single pre-tip snapshots per ticker; ~73% have quote_ts == tip epoch (closing snapshot) and ~27% strictly earlier. Primary uses quote_ts <= tip; strict quote_ts < tip is much smaller and reported as sensitivity count.",
        "F3 mapping requires both Kalshi 1Q/1H period ticker and quote_time_log full-game main total/spread for the same game code; Dec 1-2 (no quote_time_log) and Dec 15/20 (no quote_time_log games) are excluded, leaving 18 ET dates in the F3 period panel (global quote_time_log+results coverage gate still uses all 15+ dates/23k+ legs).",
        "F3 real Kalshi period mids are sharp, real-vig prices with spread<=0.05; beating the naive sqrt(t) historical baseline does not imply beating real Kalshi mids or earning positive net-of-fee ROI.",
        "Maker arm simulation via maker_fill_simulator.py on shadow_sim.parquet has zero overlap with NBA 1Q/1H period series (cache contains NCAAB totals/spreads and NBA/NHL props); raw shadow_quotes.db is offloaded. No maker ROI or |Delta_AS| claim is made.",
        "Formal cells enter a single global BH/Holm family across hist scoring, F3 scoring, ROI and maker tests; alt-line grids are fixed half-integer grids mimicking observed Kalshi 1Q/1H rungs (1Q total +/-12 step2, 1H total +/-18 step2, spread 1.5..13.5/19.5 step2).",
    ]
    result = dict(
        study=STUDY,
        spec="NBA 1Q & 1H alt-spread/total variance-scaling audit; empirical sigma_1Q/sigma_1H non-sqrt(t) distortion by spread & pace",
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=cov_full, f3_mapping=f3_map, f3_total_legs=int(len(z)),
        f3_scoring_summary=f3_scoring["summary"],
        f3_arm_summary=arm_rows,
        sigma_audit=sigma_audit, f3_sigma_descriptive=f3_sigma,
        hist_summaries=hist_out["summaries"],
        final_params={per: {m: {k: (dict(sigma_full=float(v["sigma_full"]), df=float(v["df"]),
                                            n_train=int(v["n_train"]), kind="B1_market_close_sqrt_t")
                                      if k == "B1_MARKET_CLOSE_SQRT_T" else
                                      dict(b0=float(v["model"]["b0"]), df=float(v["model"]["df"]),
                                           b=[float(x) for x in v["model"]["b"]],
                                           features=list(v["feat_cols"]),
                                           sigma_const=float(v["sigma_const"]),
                                           n_train=int(v["n_train"])))
                              for k, v in fits[per][m].items() if isinstance(v, dict) and ("model" in v or k == "B1_MARKET_CLOSE_SQRT_T")}
                      for m in ["total", "spread"]} for per in PERIODS},
        realvig_audit=rv_audit,
        data_audit=data_audit,
        driver_groups=dict(spread_pace=FEAT_SPREAD_PACE, t2735u=FEAT_T2735U, full=FEAT_FULL),
        maker=maker, frozen_evaluator=frozen, blind_recompute=blind,
        tests=TESTS, why_it_missed=why, limitations=limitations,
        next_hypothesis=("Collect historical/forward Kalshi NBA 1Q/1H period quote panels over 20+ ET dates and test whether empirical period variance recalibration beats real Kalshi mids/asks after fees; add period market-implied variance scaling and pre-registered shadow-fill maker test once shadow_sim includes 1Q/1H period series."),
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1),
    )
    save_outputs(result)
    log(f"DONE verdict={verdict} gates EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
