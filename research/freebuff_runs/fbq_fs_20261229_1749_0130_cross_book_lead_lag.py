#!/usr/bin/env python3
"""FBQ-FS-20261229-1749-0130: Cross-book lead-lag on game lines (ALL sports), pre-tip only.

Fleet backlog refill of lane 0130 (staged inputs reused read-only; 0130 script was
unfinished at SECTION_9 with no outputs). Changes for 0130: new STUDY_ID/SEED,
sigma restricted to train dates <=2026-12-07 (no test-period outcome leakage),
completed SECTION_9 output/Holm/leakage/verdict tail. Panel main/near definition
retained from 0130 (median sharp book point over pregame window) and audited as a
limitation in the leakage checks.

Research only. Read-only staged inputs; no SQLite protected DBs; no bets/APIs/live wiring.
Runs on Agent37 Tier 2 (AGENT37_INPUT_DIR / AGENT37_OUTPUT_DIR) or locally with --input-dir / --out-dir.

Inputs (staged locally by fbq_fs_20261229_1353_0082_cross_book_lead_lag_stage_inputs.py):
  kalshi_game_ticks.parquet       Kalshi pregame game-line ticks (side=yes rows carry yes/no quotes)
  kalshi_game_meta.parquet        one row per Kalshi game-line ticker (team names, lines, titles)
  book_game_ticks.parquet         sharp + retail pregame game-line snapshots (Pinnacle, sharp set, soft set)
  games_scores.parquet            historical scores for sigma and outcomes
  results_kalshi_gamelines.parquet settled NCAAB Kalshi game-line results
  staging_audit.json              coverage audit

Outputs (compact, written to OUT_DIR):
  results_core.json, multiple_testing_ledger.csv, calibration_summary.csv,
  calibration_bins.csv, event_study_summary.csv, near_miss_summary.csv,
  oos_preds.parquet (for local frozen_evaluator; deleted after logging by finalize)

Guardrails: ET slate dates; max date 2026-12-26; no translated_main_fair/synthetic asks;
real Kalshi bids/asks only; exact ceil taker fee; no maker-ROI claim.
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, ndtr, ndtri
from scipy import stats as sps

T0 = time.time()
STUDY_ID = "FBQ-FS-20261229-1749-0130"
FAMILY = "cross_book_lead_lag"
SEED = 2026122917490130
B_BOOT_GRID = 400
B_BOOT_PRIMARY = 2000
CUTOFF_ET = "2026-12-26"
TRAIN_END = "2026-12-07"
TEST_START = "2026-12-08"
BAD_MMDD = ("11-28", "11-29")
SPREAD_MAX = 0.05
FEE_MULT = 0.07
X_GRID = [1.0, 1.5, 2.0, 3.0]
G_GRID = [0.5, 1.0, 2.0]
SHARP_BOOKS = ["pinnacle", "circasports", "betonlineag", "lowvig", "matchbook", "betfair_ex_eu"]
SOFT_BOOKS = ["draftkings", "fanduel", "betmgm", "betrivers", "williamhill_us", "bovada"]
SOURCES = ["pin", "sharp_cons", "soft_cons"]
RULE_SOURCES = ["pin", "sharp_cons"]
NEAR_BY_SPORT = {"NBA": 2.01, "NCAAB": 2.01, "NFL": 2.01, "NHL": 1.51}


def log(*a):
    print(f"[0130 {time.time() - T0:7.1f}s]", *a, flush=True)


def args_dirs():
    ai = ao = None
    for i, a in enumerate(sys.argv):
        if a == "--input-dir" and i + 1 < len(sys.argv):
            ai = sys.argv[i + 1]
        if a == "--out-dir" and i + 1 < len(sys.argv):
            ao = sys.argv[i + 1]
    base_in = Path(ai or os.environ.get("AGENT37_INPUT_DIR", "."))
    out = Path(ao or os.environ.get("AGENT37_OUTPUT_DIR", str(base_in / "out")))
    out.mkdir(parents=True, exist_ok=True)
    return base_in, out


IN_DIR, OUT_DIR = args_dirs()
OFFLOAD_ENV = bool(os.environ.get("AGENT37_INPUT_DIR"))


def find_input(name):
    cands = [IN_DIR / name, IN_DIR / "inputs" / name]
    for c in cands:
        if c.exists():
            return c
    hits = sorted(IN_DIR.rglob(name))
    if hits:
        return hits[0]
    raise FileNotFoundError(f"missing input {name} under {IN_DIR}")


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-5, 1 - 1e-5)
    return np.log(p / (1 - p))


def fee_components(hit, ask):
    """Flat-$1 stake, exact Kalshi taker fee ceil(0.07*C*p*(1-p)*100)/100."""
    hit = np.asarray(hit, float)
    p = np.asarray(ask, float)
    c = 1.0 / p
    fee = np.ceil(np.round(FEE_MULT * c * p * (1 - p) * 100.0, 6) - 1e-9) / 100.0
    pre = c * (hit - p)
    cap_pre = c * p
    post = pre - fee
    cap_post = cap_pre + fee
    return pre, cap_pre, post, cap_post


def cluster_boot_ratio(hit, ask, clusters, B=B_BOOT_PRIMARY, seed=SEED):
    hit = np.asarray(hit, float)
    ask = np.asarray(ask, float)
    if len(hit) < 2:
        return {"roi_post": None, "roi_pre": None, "ci_lo": None, "ci_hi": None, "p_le0": None}
    pre, cap_pre, post, cap_post = fee_components(hit, ask)
    roi_pre = float(pre.sum() / cap_pre.sum()) if cap_pre.sum() > 0 else None
    roi_post = float(post.sum() / cap_post.sum()) if cap_post.sum() > 0 else None
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    C = len(uniq)
    if C < 2:
        return {"roi_post": roi_post, "roi_pre": roi_pre, "ci_lo": None, "ci_hi": None, "p_le0": None}
    num = np.bincount(codes, weights=post, minlength=C)
    den = np.bincount(codes, weights=cap_post, minlength=C)
    rng = np.random.default_rng(seed)
    stats_b = np.empty(B, float)
    chunk = max(1, min(B, int(2e7 / max(C, 1))))
    pos = 0
    while pos < B:
        m = min(chunk, B - pos)
        idx = rng.integers(0, C, size=(m, C))
        dn = den[idx].sum(axis=1)
        nu = num[idx].sum(axis=1)
        stats_b[pos:pos + m] = np.where(dn > 0, nu / dn, np.nan)
        pos += m
    stats_b = stats_b[np.isfinite(stats_b)]
    if len(stats_b) == 0:
        return {"roi_post": roi_post, "roi_pre": roi_pre, "ci_lo": None, "ci_hi": None, "p_le0": None}
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    p_le0 = float((np.sum(stats_b <= 0) + 1) / (len(stats_b) + 1))
    return {"roi_post": roi_post, "roi_pre": roi_pre, "ci_lo": float(lo), "ci_hi": float(hi), "p_le0": p_le0}


def cluster_t_mean(d, clusters):
    d = np.asarray(d, float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return {"mean": None, "t": None, "p": None, "n_clusters": 0}
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    C = len(uniq)
    if C < 2:
        return {"mean": float(d.mean()), "t": None, "p": None, "n_clusters": int(C)}
    sums = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    means = sums / np.maximum(cnts, 1)
    # cluster-robust SE for the pooled mean (equal cluster weighting via residuals)
    grand = d.mean()
    var = np.sum((sums - grand * cnts) ** 2) / (len(d) ** 2)
    var = var * (C / max(C - 1, 1))
    se = math.sqrt(max(var, 0.0))
    t = float(grand / se) if se > 0 else None
    p = float(2 * sps.t.sf(abs(t), df=C - 1)) if t is not None else None
    return {"mean": float(grand), "t": t, "p": p, "n_clusters": int(C)}


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    ok = np.isfinite(p)
    out_b = np.ones(len(p))
    out_h = np.ones(len(p))
    if ok.sum() == 0:
        return out_b, out_h
    pp = np.clip(p[ok], 0.0, 1.0)
    m = len(pp)
    order = np.argsort(pp, kind="mergesort")
    ranked = pp[order]
    q_sorted = ranked * m / (np.arange(m) + 1.0)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q_sorted = np.clip(q_sorted, 0.0, 1.0)
    h_sorted = np.maximum.accumulate((m - np.arange(m)) * ranked)
    h_sorted = np.clip(h_sorted, 0.0, 1.0)
    tmp_b = np.empty(m)
    tmp_h = np.empty(m)
    tmp_b[order] = q_sorted
    tmp_h[order] = h_sorted
    out_b[ok] = tmp_b
    out_h[ok] = tmp_h
    return out_b, out_h


def ols_cluster(y, X, clusters):
    y = np.asarray(y, float)
    X = np.asarray(X, float)
    n, k = X.shape
    if n < k + 2:
        return None
    XtX_inv = np.linalg.pinv(X.T @ X)
    beta = XtX_inv @ (X.T @ y)
    resid = y - X @ beta
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    C = len(uniq)
    if C < 2:
        return None
    meat = np.zeros((k, k))
    for c in range(C):
        m = codes == c
        if not m.any():
            continue
        xg = X[m]
        ug = resid[m]
        s = xg.T @ ug
        meat += np.outer(s, s)
    meat *= C / max(C - 1, 1)
    cov = XtX_inv @ meat @ XtX_inv
    se = np.sqrt(np.maximum(np.diag(cov), 1e-18))
    t = beta / se
    p = 2 * sps.t.sf(np.abs(t), df=C - 1)
    return {"beta": beta, "se": se, "t": t, "p": p, "n": int(n), "n_clusters": int(C)}


# ---------------------------------------------------------------------------
# Team dictionaries / name matching
# ---------------------------------------------------------------------------
MONTHS = {m: i for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
PRO_TEAMS = {
    "NBA": ["ATL", "BOS", "BKN", "CHA", "CHI", "CLE", "DAL", "DEN", "DET", "GSW", "HOU", "IND", "LAC",
            "LAL", "MEM", "MIA", "MIL", "MIN", "NOP", "NYK", "OKC", "ORL", "PHI", "PHX", "POR", "SAC",
            "SAS", "TOR", "UTA", "WAS"],
    "NHL": ["ANA", "BOS", "BUF", "CAR", "CBJ", "CGY", "CHI", "COL", "DAL", "DET", "EDM", "FLA", "LA",
            "MIN", "MTL", "NJ", "NSH", "NYI", "NYR", "OTT", "PHI", "PIT", "SJ", "SEA", "STL", "TB",
            "TOR", "UTA", "VAN", "VGK", "WSH", "WPG"],
    "NFL": ["ARI", "ATL", "BAL", "BUF", "CAR", "CHI", "CIN", "CLE", "DAL", "DEN", "DET", "GB", "HOU",
            "IND", "JAC", "KC", "LV", "LAC", "LAR", "MIA", "MIN", "NE", "NO", "NYG", "NYJ", "PHI",
            "PIT", "SF", "SEA", "TB", "TEN", "WAS"],
}
GAMES2KALSHI = {
    "NBA": {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"},
    "NHL": {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"},
    "NFL": {"JAX": "JAC", "LA": "LAR", "WSH": "WAS"},
}
NBA_FULL = {"Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
            "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
            "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
            "Golden State Warriors": "GSW", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
            "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM",
            "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN",
            "New Orleans Pelicans": "NOP", "New York Knicks": "NYK", "Oklahoma City Thunder": "OKC",
            "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX",
            "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SAS",
            "Toronto Raptors": "TOR", "Utah Jazz": "UTA", "Washington Wizards": "WAS"}
NFL_FULL = {"Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL",
            "Buffalo Bills": "BUF", "Carolina Panthers": "CAR", "Chicago Bears": "CHI",
            "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE", "Dallas Cowboys": "DAL",
            "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
            "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAC",
            "Kansas City Chiefs": "KC", "Las Vegas Raiders": "LV", "Los Angeles Chargers": "LAC",
            "Los Angeles Rams": "LAR", "Miami Dolphins": "MIA", "Minnesota Vikings": "MIN",
            "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
            "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT",
            "San Francisco 49ers": "SF", "Seattle Seahawks": "SEA", "Tampa Bay Buccaneers": "TB",
            "Tennessee Titans": "TEN", "Washington Commanders": "WAS"}
NHL_FULL = {"Anaheim Ducks": "ANA", "Boston Bruins": "BOS", "Buffalo Sabres": "BUF",
            "Calgary Flames": "CGY", "Carolina Hurricanes": "CAR", "Chicago Blackhawks": "CHI",
            "Colorado Avalanche": "COL", "Columbus Blue Jackets": "CBJ", "Dallas Stars": "DAL",
            "Detroit Red Wings": "DET", "Edmonton Oilers": "EDM", "Florida Panthers": "FLA",
            "Los Angeles Kings": "LA", "Minnesota Wild": "MIN", "Montreal Canadiens": "MTL",
            "Montréal Canadiens": "MTL", "Nashville Predators": "NSH", "New Jersey Devils": "NJ",
            "New York Islanders": "NYI", "New York Rangers": "NYR", "Ottawa Senators": "OTT",
            "Philadelphia Flyers": "PHI", "Pittsburgh Penguins": "PIT", "San Jose Sharks": "SJ",
            "Seattle Kraken": "SEA", "St Louis Blues": "STL", "St. Louis Blues": "STL",
            "Tampa Bay Lightning": "TB", "Toronto Maple Leafs": "TOR", "Utah Hockey Club": "UTA",
            "Utah Mammoth": "UTA", "Vancouver Canucks": "VAN", "Vegas Golden Knights": "VGK",
            "Washington Capitals": "WSH", "Winnipeg Jets": "WPG"}


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


FULL2CODE = {"NBA": {norm_name(k): v for k, v in NBA_FULL.items()},
             "NFL": {norm_name(k): v for k, v in NFL_FULL.items()},
             "NHL": {norm_name(k): v for k, v in NHL_FULL.items()}}


def g2k(sp, c):
    c = str(c).strip().upper()
    return GAMES2KALSHI.get(sp, {}).get(c, c)


def split_teams(suffix, sp):
    codes = set(PRO_TEAMS.get(sp, []))
    if not suffix or not codes:
        return None
    t = str(suffix).upper()
    for k in range(2, len(t) - 1):
        if t[:k] in codes and t[k:] in codes:
            return (t[:k], t[k:])
    return None


def name_score(kname, bname):
    kn = norm_name(kname)
    bn = norm_name(bname)
    if not kn or not bn:
        return 0
    if kn == bn:
        return 120
    kt, bt = kn.split(), bn.split()
    if bn.startswith(kn) or kn.startswith(bn):
        return 105
    if kn in bn or bn in kn:
        return 95
    sh = set(kt) & set(bt)
    strong = {t for t in sh if len(t) >= 4 and t not in ("state", "university", "college")}
    if strong:
        return 85
    if sh:
        return 65
    if kn[:4] == bn[:4]:
        return 55
    return 0


# ---------------------------------------------------------------------------
# Load staged inputs
# ---------------------------------------------------------------------------
log(f"IN_DIR={IN_DIR} OUT_DIR={OUT_DIR} offload_env={OFFLOAD_ENV}")
with open(find_input("staging_audit.json")) as fh:
    audit = json.load(fh)
km = pd.read_parquet(find_input("kalshi_game_meta.parquet"))
kt = pd.read_parquet(find_input("kalshi_game_ticks.parquet"))
bt = pd.read_parquet(find_input("book_game_ticks.parquet"))
scores = pd.read_parquet(find_input("games_scores.parquet"))
res_k = pd.read_parquet(find_input("results_kalshi_gamelines.parquet"))
log("loaded", km.shape, kt.shape, bt.shape, scores.shape, res_k.shape)

# derived fields for Kalshi meta
km = km.copy()
km["game_key"] = km["sport"].astype(str) + "|" + km["event_ticker"].astype(str).str.split("-", n=1).str[1]
km["suffix"] = km["event_ticker"].astype(str).str.split("-", n=1).str[1]
km["kind"] = np.where(km["series"].str.endswith("GAME"), "moneyline",
             np.where(km["series"].str.endswith("SPREAD"), "spread",
             np.where(km["series"].str.endswith("TOTAL"), "total", "other")))
tick_tail = km["ticker"].astype(str).str.rsplit("-", n=1).str[1]
km["sel_code"] = np.where(km["kind"] == "moneyline", tick_tail, None)
sp_match = tick_tail.str.extract(r"^([A-Za-z]+?)(\d+)$")
km["sp_code"] = np.where(km["kind"] == "spread", sp_match[0], None)
km["sp_thr"] = pd.to_numeric(np.where(km["kind"] == "spread", sp_match[1], np.nan), errors="coerce")
km["sel_code"] = np.where(km["kind"] == "spread", km["sp_code"], km["sel_code"])
line_num = pd.to_numeric(km["line"], errors="coerce")
km["line"] = np.where(km["kind"].isin(["spread", "total"]), line_num, np.nan)
km["line"] = np.where(km["line"].isna() & km["kind"].isin(["spread", "total"]), km.get("sp_thr", np.nan) - 0.5, km["line"])

# sigma per sport/market from historical final scores; TRAIN-ONLY (<=2026-12-07 ET) for 0130
# (0082 used all scores <=2026-12-26, leaking test-period outcome dispersion into conversions)
sigmas = {}
score_use = scores.dropna(subset=["home_score", "away_score"]).copy()
score_use = score_use[score_use["date_et"].astype(str).str.slice(0, 10) <= TRAIN_END].copy()
score_use["margin"] = score_use["home_score"] - score_use["away_score"]
score_use["total"] = score_use["home_score"] + score_use["away_score"]
for sp, g in score_use.groupby("sport"):
    sigmas[sp] = {
        "spread": float(g["margin"].std(ddof=1)),
        "total": float(g["total"].std(ddof=1)),
        "n_games": int(len(g)),
        "margin_mean": float(g["margin"].mean()),
        "total_mean": float(g["total"].mean()),
    }
log("sigmas", sigmas)

# ---------------------------------------------------------------------------
# Book metadata and two-way de-vig fair probabilities / implied means
# ---------------------------------------------------------------------------
bt = bt.copy()
bt["sp"] = bt["sport"].astype(str).str.upper()
bt["bookmaker"] = bt["bookmaker"].astype(str).str.lower()
bt["snap_ns"] = pd.to_datetime(bt["snapshot_ts"], utc=True).astype("int64")
bt["comm_ns"] = pd.to_datetime(bt["commence_time"], utc=True).astype("int64")
price = pd.to_numeric(bt["price"], errors="coerce")
bt["q"] = np.where(price > 0, 100.0 / (price + 100.0), np.where(price < 0, (-price) / ((-price) + 100.0), np.nan))

be = bt.groupby(["sp", "event_id"], as_index=False).agg(
    commence_time=("commence_time", "first"), home_team=("home_team", "first"),
    away_team=("away_team", "first"), nsnaps=("snapshot_ts", "nunique"))
be["comm_ns"] = pd.to_datetime(be["commence_time"], utc=True).astype("int64")
be["et_date"] = pd.to_datetime(be["commence_time"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
be["home_n"] = be["home_team"].map(norm_name)
be["away_n"] = be["away_team"].map(norm_name)

bt = bt.merge(be[["sp", "event_id", "home_team", "away_team", "home_n", "away_n"]],
              on=["sp", "event_id"], how="left", suffixes=("", "_ev"))
out_n = bt["outcome"].map(norm_name)
bt["is_home"] = out_n == bt["home_n"]
bt["is_away"] = out_n == bt["away_n"]
log("book rows home/away match",
    {"h2h": float(bt.loc[bt.market == "h2h", "is_home"].mean()),
     "spreads": float(bt.loc[bt.market == "spreads", "is_home"].mean())})

# h2h fair home probability
h = bt[bt["market"] == "h2h"].copy()
h["q_home"] = np.where(h["is_home"], h["q"], np.nan)
h["q_away"] = np.where(h["is_away"], h["q"], np.nan)
gh = h.groupby(["bookmaker", "sp", "event_id", "snap_ns"], as_index=False).agg(
    n=("q", "size"), q_home=("q_home", "max"), q_away=("q_away", "max"),
    snapshot_ts=("snapshot_ts", "first"))
gh = gh[(gh["n"] == 2) & gh["q_home"].notna() & gh["q_away"].notna()].copy()
gh["book_val"] = gh["q_home"] / (gh["q_home"] + gh["q_away"])
gh["book_point"] = np.nan
gh["market"] = "h2h"

# spreads implied mean home margin
s = bt[bt["market"] == "spreads"].copy()
s["q_home"] = np.where(s["is_home"], s["q"], np.nan)
s["q_away"] = np.where(s["is_away"], s["q"], np.nan)
s["pt_home"] = np.where(s["is_home"], s["point"], np.nan)
s["pt_away"] = np.where(s["is_away"], s["point"], np.nan)
gs = s.groupby(["bookmaker", "sp", "event_id", "snap_ns"], as_index=False).agg(
    n=("q", "size"), q_home=("q_home", "max"), q_away=("q_away", "max"),
    pt_home=("pt_home", "max"), pt_away=("pt_away", "max"), snapshot_ts=("snapshot_ts", "first"))
gs = gs[(gs["n"] == 2) & gs["q_home"].notna() & gs["q_away"].notna() &
        (gs["pt_home"] + gs["pt_away"]).abs() < 1e-6].copy()
gs["fair_home"] = np.clip(gs["q_home"] / (gs["q_home"] + gs["q_away"]), 1e-4, 1 - 1e-4)
gs["sig_sp"] = gs["sp"].map({k: v["spread"] for k, v in sigmas.items()})
gs["book_val"] = -gs["pt_home"] + gs["sig_sp"] * ndtri(gs["fair_home"])
gs["book_point"] = gs["pt_home"]
gs["market"] = "spreads"

# totals implied mean total
tt = bt[bt["market"] == "totals"].copy()
tt["is_over"] = tt["outcome"].astype(str).str.lower().eq("over")
tt["is_under"] = tt["outcome"].astype(str).str.lower().eq("under")
tt["q_over"] = np.where(tt["is_over"], tt["q"], np.nan)
tt["q_under"] = np.where(tt["is_under"], tt["q"], np.nan)
tt["pt_over"] = np.where(tt["is_over"], tt["point"], np.nan)
gt = tt.groupby(["bookmaker", "sp", "event_id", "snap_ns"], as_index=False).agg(
    n=("q", "size"), q_over=("q_over", "max"), q_under=("q_under", "max"),
    pt_over=("pt_over", "max"), snapshot_ts=("snapshot_ts", "first"))
gt = gt[(gt["n"] == 2) & gt["q_over"].notna() & gt["q_under"].notna()].copy()
gt["fair_over"] = np.clip(gt["q_over"] / (gt["q_over"] + gt["q_under"]), 1e-4, 1 - 1e-4)
gt["sig_tot"] = gt["sp"].map({k: v["total"] for k, v in sigmas.items()})
gt["book_val"] = gt["pt_over"] + gt["sig_tot"] * ndtri(gt["fair_over"])
gt["book_point"] = gt["pt_over"]
gt["market"] = "totals"

bfair = pd.concat([
    gh[["bookmaker", "sp", "event_id", "snap_ns", "snapshot_ts", "market", "book_val", "book_point"]],
    gs[["bookmaker", "sp", "event_id", "snap_ns", "snapshot_ts", "market", "book_val", "book_point"]],
    gt[["bookmaker", "sp", "event_id", "snap_ns", "snapshot_ts", "market", "book_val", "book_point"]],
], ignore_index=True)
log("book fair rows by market", bfair.groupby("market").size().to_dict())


def agg_source(df, src, min_books=1):
    g = df.groupby(["sp", "event_id", "snap_ns", "market"], as_index=False).agg(
        book_val=("book_val", "median"), book_point=("book_point", "median"),
        snapshot_ts=("snapshot_ts", "first"), n_books=("bookmaker", "nunique"))
    g = g[g["n_books"] >= min_books].copy()
    g["source"] = src
    return g


bs_parts = []
bs_parts.append(agg_source(bfair[bfair["bookmaker"] == "pinnacle"], "pin", 1))
bs_parts.append(agg_source(bfair[bfair["bookmaker"].isin(SHARP_BOOKS)], "sharp_cons", 2))
bs_parts.append(agg_source(bfair[bfair["bookmaker"].isin(SOFT_BOOKS)], "soft_cons", 3))
bs = pd.concat(bs_parts, ignore_index=True)
bs = bs.sort_values(["source", "market", "event_id", "snap_ns"], kind="mergesort").reset_index(drop=True)
gbs = bs.groupby(["source", "market", "event_id"], sort=False)
bs["prev_ns"] = gbs["snap_ns"].shift(1)
bs["prev_val"] = gbs["book_val"].shift(1)
bs["prev_point"] = gbs["book_point"].shift(1)
bs["next_ns"] = gbs["snap_ns"].shift(-1)
bs["next_val"] = gbs["book_val"].shift(-1)
bs["next_point"] = gbs["book_point"].shift(-1)
bs["gap_prev_min"] = (bs["snap_ns"] - bs["prev_ns"]) / 60e9
bs["gap_next_min"] = (bs["next_ns"] - bs["snap_ns"]) / 60e9
log("bseries rows by source", bs.groupby("source").size().to_dict())

# ---------------------------------------------------------------------------
# Kalshi game metadata (team code -> name) and event matching to book events
# ---------------------------------------------------------------------------
km = km.copy()
km["mname"] = np.where(
    km["kind"] == "moneyline", km["yes_sub_title"].astype(str),
    np.where(km["kind"] == "spread",
             km["kalshi_title"].astype(str).str.replace(r"\s+wins by over.*$", "", regex=True).str.strip(),
             None))
cn = km[km["kind"].isin(["moneyline", "spread"]) & km["sel_code"].notna() & km["mname"].notna()].copy()
cn["sel_code"] = cn["sel_code"].astype(str).str.upper()
code_name = {}
for gk, d in cn.groupby("game_key"):
    code_name[gk] = dict(zip(d["sel_code"], d["mname"]))
gcols = km.groupby("game_key", as_index=False).agg(
    sport=("sport", "first"), slate_date_et=("slate_date_et", "first"),
    start_utc=("game_start_utc", "first"), game_id=("game_id", "first"))
gcols["start_ns"] = pd.to_datetime(gcols["start_utc"], utc=True, errors="coerce").astype("int64")
gcols["codes"] = gcols["game_key"].map(lambda k: tuple(sorted(code_name.get(k, {}).keys())))
gcols["names"] = gcols["game_key"].map(lambda k: tuple(code_name.get(k, {}).get(c, "") for c in sorted(code_name.get(k, {}).keys())))
gcols["n_codes"] = gcols["codes"].map(len)
# 0130 BUGFIX: slate_date_et from parquet is date objects, be et_date is str;
# normalize both to YYYY-MM-DD strings before any join (0082 matched 0 games)
gcols["slate_date_et_str"] = gcols["slate_date_et"].astype(str).str.slice(0, 10)
be["et_date"] = be["et_date"].astype(str).str.slice(0, 10)
log("date-norm sample", gcols["slate_date_et_str"].head(3).tolist(), be["et_date"].head(3).tolist(),
    "types", str(type(gcols["slate_date_et"].iloc[0])), str(type(be["et_date"].iloc[0])))
log("Kalshi games", gcols.groupby("sport").size().to_dict(),
    "with_2_codes", gcols[gcols.n_codes == 2].groupby("sport").size().to_dict())

# book event metadata with resolved Kalshi team codes for pro sports
be = be.copy()
be["code_h"] = None
be["code_a"] = None
for sp in ["NBA", "NFL", "NHL"]:
    m = be["sp"] == sp
    be.loc[m, "code_h"] = be.loc[m, "home_n"].map(FULL2CODE[sp])
    be.loc[m, "code_a"] = be.loc[m, "away_n"].map(FULL2CODE[sp])

matches = []
# pro sports: exact ET date + team-code set, commence within 120 min
for sp in ["NBA", "NFL", "NHL"]:
    bb = be[(be["sp"] == sp) & be["code_h"].notna() & be["code_a"].notna()].copy()
    lut = {}
    for tr in bb.itertuples(index=False):
        lut.setdefault((tr.et_date, frozenset([tr.code_h, tr.code_a])), []).append(tr)
    em = gcols[(gcols["sport"] == sp) & (gcols["n_codes"] == 2)]
    n_ok = 0
    for r in em.itertuples(index=False):
        if pd.isna(r.start_ns):
            continue
        cs = frozenset(r.codes)
        cand = lut.get((r.slate_date_et_str, cs), [])
        best = None
        for tr in cand:
            dt = abs(int(tr.comm_ns) - int(r.start_ns)) / 60e9
            if dt <= 120 and (best is None or dt < best[0]):
                best = (dt, tr)
        if best is None:
            continue
        dt, tr = best
        matches.append({
            "game_key": r.game_key, "sport": sp, "book_event_id": tr.event_id,
            "home_team": tr.home_team, "away_team": tr.away_team,
            "home_code": tr.code_h, "away_code": tr.code_a,
            "dt_min": float(dt), "match_score": 200.0, "match_method": "exact_codes_date",
            "slate_date_et": r.slate_date_et, "start_ns": int(r.start_ns)})
        n_ok += 1
    log("pro match", sp, "kalshi", int(len(em)), "matched", int(n_ok), "book_events", int(bb["event_id"].nunique()))

# NCAAB: fuzzy team-name match on same ET date within 120 min
bb = be[be["sp"] == "NCAAB"].copy()
em = gcols[(gcols["sport"] == "NCAAB") & (gcols["n_codes"] == 2)]
cnt = 0
amb = 0
for r in em.itertuples(index=False):
    if pd.isna(r.start_ns):
        continue
    cdict = code_name.get(r.game_key, {})
    codes = list(r.codes)
    if len(codes) != 2:
        continue
    cand = bb[bb["et_date"] == r.slate_date_et_str].copy()
    if len(cand) == 0:
        continue
    cand["dt_min"] = (cand["comm_ns"] - int(r.start_ns)).abs() / 60e9
    cand = cand[cand["dt_min"] <= 120]
    if len(cand) == 0:
        continue
    k0, k1 = codes[0], codes[1]
    n0, n1 = cdict.get(k0, ""), cdict.get(k1, "")
    best = None
    for tr in cand.itertuples(index=False):
        # orientation A: k0 away, k1 home ; B: k0 home, k1 away
        a0, a1 = name_score(n0, tr.away_team), name_score(n1, tr.home_team)
        b0, b1 = name_score(n0, tr.home_team), name_score(n1, tr.away_team)
        sA = a0 + a1 if min(a0, a1) >= 55 else -1
        sB = b0 + b1 if min(b0, b1) >= 55 else -1
        sc = max(sA, sB)
        if sc >= 110:
            orient = "A" if sA >= sB else "B"
            dtm = float(tr.dt_min)
            if best is None or sc > best[0] or (sc == best[0] and dtm < best[1]):
                best = (sc, dtm, tr, orient)
    if best is None:
        continue
    sc, dtm, tr, orient = best
    if orient == "A":
        home_code, away_code = k1, k0
    else:
        home_code, away_code = k0, k1
    matches.append({
        "game_key": r.game_key, "sport": "NCAAB", "book_event_id": tr.event_id,
        "home_team": tr.home_team, "away_team": tr.away_team,
        "home_code": home_code, "away_code": away_code,
        "dt_min": dtm, "match_score": float(sc), "match_method": "fuzzy_names_date",
        "slate_date_et": r.slate_date_et, "start_ns": int(r.start_ns)})
    cnt += 1
log("NCAAB match", "kalshi", int(len(em)), "matched", int(cnt), "book_events", int(bb["event_id"].nunique()))

match_df = pd.DataFrame(matches)
if len(match_df) == 0:
    match_df = pd.DataFrame(columns=["game_key", "sport", "book_event_id", "home_team", "away_team",
                                     "home_code", "away_code", "dt_min", "match_score", "match_method",
                                     "slate_date_et", "start_ns"])
if len(match_df):
    match_df = match_df.drop_duplicates(["game_key"], keep="first")
log("total matched Kalshi games", int(len(match_df)), match_df.groupby("sport").size().to_dict() if len(match_df) else {})

# kalshi code -> Kalshi team name per game (for NCAAB score matching)
km["team_name"] = [code_name.get(gk, {}).get(str(c).upper() if c is not None else "", None)
                   for gk, c in zip(km["game_key"], km["sel_code"])]

# ---------------------------------------------------------------------------
# Scores mapping and per-ticker settled outcome (y_yes) + near-miss actuals
# ---------------------------------------------------------------------------
sc = scores.copy()
sc["sp"] = sc["sport"].astype(str).str.upper()
sc["date_et"] = sc["date_et"].astype(str).str.slice(0, 10)
sc["home_code_k"] = [g2k(sp, c) for sp, c in zip(sc["sp"], sc["home_code"])]
sc["away_code_k"] = [g2k(sp, c) for sp, c in zip(sc["sp"], sc["away_code"])]
sc_pro = sc[sc["sp"].isin(["NBA", "NFL", "NHL"])].copy()
sc_pro["codeset"] = [frozenset([h, a]) for h, a in zip(sc_pro["home_code_k"], sc_pro["away_code_k"])]
pro_lut = {}
for r in sc_pro.itertuples(index=False):
    pro_lut.setdefault((r.sp, r.date_et, r.codeset), []).append(r)
sc_ncaa = sc[sc["sp"] == "NCAAB"].copy()
sc_ncaa["game_id_s"] = sc_ncaa["game_id"].astype(str)
ncaa_gid = {}
for r in sc_ncaa.itertuples(index=False):
    ncaa_gid.setdefault(r.game_id_s, []).append(r)

# match every Kalshi game to a score row
gcols = gcols.copy()
gcols["game_id_s"] = gcols["game_id"].astype(str)
score_rows = []
for r in gcols.itertuples(index=False):
    sp = r.sport
    hit = None
    if sp in ("NBA", "NFL", "NHL") and r.n_codes == 2:
        cand = pro_lut.get((sp, str(r.slate_date_et)[:10], frozenset(r.codes)), [])
        if cand:
            hit = cand[0]
    elif sp == "NCAAB":
        if r.game_id_s and r.game_id_s != "None" and r.game_id_s in ncaa_gid:
            hit = ncaa_gid[r.game_id_s][0]
        if hit is None and r.n_codes == 2:
            cdict = code_name.get(r.game_key, {})
            codes = list(r.codes)
            if len(codes) == 2:
                n0, n1 = cdict.get(codes[0], ""), cdict.get(codes[1], "")
                best = None
                cand = sc_ncaa[sc_ncaa["date_et"] == str(r.slate_date_et)[:10]]
                for sr in cand.itertuples(index=False):
                    a0, a1 = name_score(n0, sr.away_team), name_score(n1, sr.home_team)
                    b0, b1 = name_score(n0, sr.home_team), name_score(n1, sr.away_team)
                    sA = a0 + a1 if min(a0, a1) >= 55 else -1
                    sB = b0 + b1 if min(b0, b1) >= 55 else -1
                    scv = max(sA, sB)
                    if scv >= 110 and (best is None or scv > best[0]):
                        best = (scv, sr)
                if best is not None:
                    hit = best[1]
    if hit is None:
        continue
    score_rows.append({
        "game_key": r.game_key, "sport": sp,
        "score_game_id": str(getattr(hit, "game_id", "")),
        "score_source": str(getattr(hit, "source", "")),
        "home_score": float(hit.home_score), "away_score": float(hit.away_score),
        "score_home_code": str(hit.home_code_k) if sp != "NCAAB" else str(hit.home_code),
        "score_away_code": str(hit.away_code_k) if sp != "NCAAB" else str(hit.away_code),
        "score_home_name": str(hit.home_team), "score_away_name": str(hit.away_team),
        "score_date_et": str(hit.date_et)})
gscore = pd.DataFrame(score_rows)
log("games matched to scores", int(len(gscore)), gscore.groupby("sport").size().to_dict() if len(gscore) else {})

# code -> score map per game
code_score = {}
for r in gscore.itertuples(index=False):
    if r.sport == "NCAAB":
        cdict = code_name.get(r.game_key, {})
        for c, nm in cdict.items():
            s_h = name_score(nm, r.score_home_name)
            s_a = name_score(nm, r.score_away_name)
            if s_h > s_a and s_h > 0:
                code_score[(r.game_key, c)] = (r.home_score, r.away_score)
            elif s_a > s_h and s_a > 0:
                code_score[(r.game_key, c)] = (r.away_score, r.home_score)
    else:
        code_score[(r.game_key, r.score_home_code)] = (r.home_score, r.away_score)
        code_score[(r.game_key, r.score_away_code)] = (r.away_score, r.home_score)

res_map = {}
for r in res_k.itertuples(index=False):
    if str(r.result).lower() == "yes":
        res_map[r.ticker] = 1.0
    elif str(r.result).lower() == "no":
        res_map[r.ticker] = 0.0

ktick = km.merge(gscore[["game_key", "home_score", "away_score", "score_game_id", "score_source"]],
                 on="game_key", how="left")
ktick = ktick.merge(match_df[["game_key", "book_event_id", "home_team", "away_team", "home_code", "away_code",
                              "dt_min", "match_score", "match_method"]],
                    on="game_key", how="left")

ys = np.full(len(ktick), np.nan)
marg = np.full(len(ktick), np.nan)
tot = np.full(len(ktick), np.nan)
src = np.array([""] * len(ktick), dtype=object)
for i, r in enumerate(ktick.itertuples(index=False)):
    sp = r.sport
    kind = r.kind
    line = r.line
    yv = np.nan
    if pd.notna(r.home_score) and pd.notna(r.away_score):
        hs, as_ = float(r.home_score), float(r.away_score)
        if sp == "NCAAB":
            cs = code_score.get((r.game_key, str(r.sel_code).upper() if r.sel_code is not None else ""))
            if cs is not None:
                sel_s, opp_s = cs
            else:
                sel_s = opp_s = np.nan
        else:
            if r.sel_code is not None and r.sel_code == r.home_code:
                sel_s, opp_s = hs, as_
            elif r.sel_code is not None and r.sel_code == r.away_code:
                sel_s, opp_s = as_, hs
            else:
                sel_s = opp_s = np.nan
        if kind == "moneyline" and np.isfinite(sel_s):
            yv = 1.0 if sel_s > opp_s else 0.0
        elif kind == "spread" and np.isfinite(sel_s) and pd.notna(line):
            marg[i] = sel_s - opp_s
            yv = 1.0 if (sel_s - opp_s) > float(line) else 0.0
        elif kind == "total" and pd.notna(line):
            tot[i] = hs + as_
            yv = 1.0 if (hs + as_) > float(line) else 0.0
        if np.isfinite(yv):
            src[i] = "scores"
    if not np.isfinite(yv) and r.ticker in res_map:
        yv = res_map[r.ticker]
        src[i] = "results_jsonl"
    ys[i] = yv
ktick["y_yes"] = ys
ktick["actual_margin"] = marg
ktick["actual_total"] = tot
ktick["outcome_src"] = src

both = ktick[ktick["y_yes"].notna() & ktick["ticker"].isin(res_map)].copy()
if len(both):
    rv = both["ticker"].map(res_map).astype(float)
    agree = float((rv == both["y_yes"]).mean())
    log("score vs results agreement", len(both), agree)
else:
    agree = None
log("settled tickers", int(ktick["y_yes"].notna().sum()), "of", int(len(ktick)),
    ktick[ktick["y_yes"].notna()].groupby("kind").size().to_dict())

# ---------------------------------------------------------------------------
# Main / near-line panel classification using median sharp book point
# ---------------------------------------------------------------------------
def med_points_for_source(src):
    q = bs[bs["source"] == src].groupby(["sp", "event_id", "market"])["book_point"].median()
    return q.to_dict()

med_pin = med_points_for_source("pin")
med_cons = med_points_for_source("sharp_cons")

def get_med(sp, eid, market):
    v = med_pin.get((sp, eid, market), np.nan)
    if pd.isna(v):
        v = med_cons.get((sp, eid, market), np.nan)
    return v

ktick["sp_sort"] = ktick["sport"].astype(str)
ktick["line"] = pd.to_numeric(ktick["line"], errors="coerce")
ktick["line_dist"] = np.nan
ktick["fav_code"] = None
ktick["sharp_line"] = np.nan
for gk, grp in ktick.groupby("game_key"):
    sp = grp["sport"].iloc[0]
    eid = grp["book_event_id"].iloc[0]
    if pd.isna(eid):
        continue
    hc = grp["home_code"].iloc[0]
    ac = grp["away_code"].iloc[0]
    pt_h = get_med(sp, eid, "spreads")
    pt_t = get_med(sp, eid, "totals")
    fav = None
    if pd.notna(pt_h):
        pt_h = float(pt_h)
        if pt_h < 0:
            fav = hc
            L_sharp = -pt_h
        elif pt_h > 0:
            fav = ac
            L_sharp = pt_h
        else:
            fav = hc
            L_sharp = 0.0
    for idx, r in grp.iterrows():
        if r["kind"] == "spread" and fav is not None and r["sel_code"] == fav and pd.notna(r["line"]):
            ktick.at[idx, "fav_code"] = fav
            ktick.at[idx, "sharp_line"] = L_sharp
            ktick.at[idx, "line_dist"] = abs(float(r["line"]) - float(L_sharp))
        elif r["kind"] == "total" and pd.notna(pt_t) and pd.notna(r["line"]):
            ktick.at[idx, "sharp_line"] = float(pt_t)
            ktick.at[idx, "line_dist"] = abs(float(r["line"]) - float(pt_t))

ktick["panel"] = "other"
for gk, grp in ktick.groupby("game_key"):
    if pd.isna(grp["book_event_id"].iloc[0]):
        ktick.loc[grp.index, "panel"] = "unmatched"
        continue
    for idx, r in grp.iterrows():
        if r["kind"] == "moneyline":
            if r["sel_code"] == r["home_code"]:
                ktick.at[idx, "panel"] = "main"
            elif r["sel_code"] == r["away_code"]:
                ktick.at[idx, "panel"] = "mirror"
        elif r["kind"] in ("spread", "total"):
            pass
# rank spread-fav and total rungs by distance
for (gk, kind), grp in ktick[ktick["kind"].isin(["spread", "total"])].groupby(["game_key", "kind"]):
    cand = grp[grp["line_dist"].notna()].sort_values(["line_dist", "line"], kind="mergesort")
    if len(cand) == 0:
        continue
    main_idx = cand.index[0]
    sp = grp["sport"].iloc[0]
    thr = NEAR_BY_SPORT.get(sp, 2.01)
    ktick.at[main_idx, "panel"] = "main"
    for idx, r in cand.iloc[1:].iterrows():
        if r["line_dist"] <= thr:
            ktick.at[idx, "panel"] = "near"

panel_counts = ktick.groupby(["sport", "kind", "panel"]).size().reset_index(name="n")
log("panel counts", panel_counts.groupby("panel")["n"].sum().to_dict())

# ---------------------------------------------------------------------------
# Time alignment of Kalshi ticks with each book source (strictly pre-tip causal)
# ---------------------------------------------------------------------------
kt_m = kt.merge(ktick[["ticker", "game_key", "kind", "sel_code", "home_code", "away_code",
                       "book_event_id", "panel", "line", "sharp_line", "line_dist", "y_yes",
                       "actual_margin", "actual_total", "team_name", "home_team", "away_team"]],
                on="ticker", how="inner")
kt_m = kt_m[kt_m["book_event_id"].notna()].copy()
# 0130 BUGFIX: kt.line (raw tick) vs ktick.line (meta-processed) merge -> line_x/line_y;
# coalesce to processed meta line (line_y), fall back to raw where meta is NaN
if "line_y" in kt_m.columns:
    kt_m["line"] = pd.to_numeric(kt_m["line_y"], errors="coerce")
    if "line_x" in kt_m.columns:
        kt_m["line"] = kt_m["line"].fillna(pd.to_numeric(kt_m["line_x"], errors="coerce"))
    kt_m = kt_m.drop(columns=[c for c in ["line_x", "line_y"] if c in kt_m.columns])
kt_m["snap_ns"] = pd.to_datetime(kt_m["snapshot_ts_utc"], utc=True, errors="coerce").astype("int64")
kt_m["start_ns"] = pd.to_datetime(kt_m["game_start_utc"], utc=True, errors="coerce").astype("int64")
kt_m["market"] = kt_m["kind"].map({"moneyline": "h2h", "spread": "spreads", "total": "totals"})
kt_m["mid_calc"] = (pd.to_numeric(kt_m["yes_bid"], errors="coerce") + pd.to_numeric(kt_m["yes_ask"], errors="coerce")) / 2.0
for c in ["yes_bid", "yes_ask", "no_bid", "no_ask"]:
    kt_m[c] = pd.to_numeric(kt_m[c], errors="coerce")
qspread = kt_m["yes_ask"] - kt_m["yes_bid"]
kt_m["valid_quote"] = (
    kt_m["ask_valid_yes"].fillna(False).astype(bool)
    & (kt_m["yes_bid"] > 0) & (kt_m["yes_ask"] < 1)
    & (kt_m["no_bid"] > 0) & (kt_m["no_ask"] < 1)
    & (qspread >= 0) & (qspread <= SPREAD_MAX)
    & (kt_m["snap_ns"] < kt_m["start_ns"])
    & (pd.to_numeric(kt_m["minutes_to_tip"], errors="coerce") > 0)
)
log("matched tick rows", int(len(kt_m)), "valid quote", int(kt_m.valid_quote.sum()),
    kt_m.groupby("sport").size().to_dict())


def align_source(src):
    b = bs[bs["source"] == src].copy()
    if len(b) == 0:
        return None
    b["snapshot_ns"] = pd.to_numeric(b["snap_ns"], errors="coerce")
    b["prev_ns2"] = pd.to_numeric(b["prev_ns"], errors="coerce")
    b["sp_sort"] = b["sp"].astype(str)
    b["book_event_id"] = b["event_id"].astype(str)
    b = b.sort_values("snapshot_ns", kind="mergesort")
    bcols = ["sp_sort", "book_event_id", "market", "snapshot_ns", "snapshot_ts", "book_val",
             "book_point", "prev_ns2", "prev_val", "prev_point", "gap_prev_min", "next_ns", "next_val"]
    left = kt_m.sort_values("snap_ns", kind="mergesort").copy()
    left["sp_sort"] = left["sport"].astype(str)
    left["book_event_id"] = left["book_event_id"].astype(str)
    al = pd.merge_asof(
        left, b[bcols], left_on="snap_ns", right_on="snapshot_ns",
        left_by=["sp_sort", "book_event_id", "market"],
        right_by=["sp_sort", "book_event_id", "market"],
        direction="backward", tolerance=90 * 60 * 10**9, allow_exact_matches=True)
    al["gap_to_book_min"] = (al["snap_ns"] - al["snapshot_ns"]) / 60e9
    # p_sharp_last / prev from value based on market and selected team side
    sp_arr = al["sport"].astype(str)
    kind_arr = al["kind"].astype(str)
    sel_home = al["sel_code"] == al["home_code"]
    sel_away = al["sel_code"] == al["away_code"]
    sig_sp = sp_arr.map({k: v["spread"] for k, v in sigmas.items()}).astype(float)
    sig_tot = sp_arr.map({k: v["total"] for k, v in sigmas.items()}).astype(float)
    p_last = np.full(len(al), np.nan)
    p_prev = np.full(len(al), np.nan)
    is_ml = kind_arr == "moneyline"
    is_sp = kind_arr == "spread"
    is_tot = kind_arr == "total"
    ml_home = is_ml & sel_home
    ml_away = is_ml & sel_away
    p_last[ml_home] = al.loc[ml_home, "book_val"].astype(float)
    p_prev[ml_home] = al.loc[ml_home, "prev_val"].astype(float)
    p_last[ml_away] = 1.0 - al.loc[ml_away, "book_val"].astype(float)
    p_prev[ml_away] = 1.0 - al.loc[ml_away, "prev_val"].astype(float)
    for mask, side_home in ((is_sp & sel_home, True), (is_sp & sel_away, False)):
        if mask.any():
            mu = al.loc[mask, "book_val"].astype(float)
            mup = al.loc[mask, "prev_val"].astype(float)
            if not side_home:
                mu, mup = -mu, -mup
            ln = al.loc[mask, "line"].astype(float)
            p_last[mask] = ndtr((mu.values - ln.values) / sig_sp.loc[mask].values)
            p_prev[mask] = ndtr((mup.values - ln.values) / sig_sp.loc[mask].values)
    if is_tot.any():
        mu = al.loc[is_tot, "book_val"].astype(float)
        mup = al.loc[is_tot, "prev_val"].astype(float)
        ln = al.loc[is_tot, "line"].astype(float)
        p_last[is_tot] = ndtr((mu.values - ln.values) / sig_tot.loc[is_tot].values)
        p_prev[is_tot] = ndtr((mup.values - ln.values) / sig_tot.loc[is_tot].values)
    al["p_s_last"] = p_last
    al["p_s_prev"] = p_prev
    al["dS_pp"] = 100.0 * (al["p_s_last"] - al["p_s_prev"])
    al["dlogit_s"] = logit(al["p_s_last"]) - logit(al["p_s_prev"])
    # Kalshi tick sequence
    al = al.sort_values(["ticker", "snap_ns"], kind="mergesort").reset_index(drop=True)
    gt = al.groupby("ticker", sort=False)
    al["prev_k_snap_ns"] = gt["snap_ns"].shift(1)
    al["prev_k_mid"] = gt["mid_calc"].shift(1)
    al["prev_k_gap_min"] = (al["snap_ns"] - al["prev_k_snap_ns"]) / 60e9
    al["next_k_snap_ns"] = gt["snap_ns"].shift(-1)
    al["next_k_mid"] = gt["mid_calc"].shift(-1)
    al["next_k_gap_min"] = (al["next_k_snap_ns"] - al["snap_ns"]) / 60e9
    al["dK_pp"] = 100.0 * (al["mid_calc"] - al["prev_k_mid"])
    # candidate entry rows: first Kalshi snapshot after a new sharp snapshot, within 45 min
    al["is_entry"] = (
        al["valid_quote"] & al["snapshot_ns"].notna() & al["prev_ns2"].notna()
        & al["p_s_last"].notna() & al["p_s_prev"].notna()
        & (al["gap_to_book_min"] >= 0) & (al["gap_to_book_min"] <= 45)
        & (al["gap_prev_min"] <= 90)
        & (al["prev_k_snap_ns"].notna())
        & (al["prev_k_snap_ns"] < al["snapshot_ns"])
        & (al["prev_k_gap_min"] <= 60)
    )
    al["dS_abs_pp"] = al["dS_pp"].abs()
    al["entry_sign"] = np.sign(al["dS_pp"])
    # mid_before lookup at last Kalshi tick <= prev book snapshot (merge_asof on prev_ns2)
    cand_idx = al.index[al["is_entry"]].tolist()
    mid_before = np.full(len(al), np.nan)
    k_tick_ns_before = np.full(len(al), np.nan)
    if cand_idx:
        q = al.loc[cand_idx, ["ticker", "prev_ns2"]].copy()
        q["row_idx"] = q.index
        q["prev_ns2"] = pd.to_numeric(q["prev_ns2"], errors="coerce").astype("int64")  # 0130: pandas3 merge_asof dtype strict
        q = q.sort_values("prev_ns2", kind="mergesort")
        ticks_lut = kt_m[["ticker", "snap_ns", "mid_calc"]].copy()
        ticks_lut["snap_ns"] = pd.to_numeric(ticks_lut["snap_ns"], errors="coerce").astype("int64")
        ticks_lut = ticks_lut.sort_values("snap_ns", kind="mergesort")
        mq = pd.merge_asof(
            q, ticks_lut, left_on="prev_ns2", right_on="snap_ns", by="ticker",
            direction="backward", tolerance=45 * 60 * 10**9, allow_exact_matches=True)
        mq["prev_lookup_gap"] = (mq["prev_ns2"] - mq["snap_ns"]) / 60e9
        mq = mq[mq["mid_calc"].notna() & (mq["prev_lookup_gap"] <= 45)]
        for r in mq.itertuples(index=False):
            mid_before[int(r.row_idx)] = float(r.mid_calc)
            k_tick_ns_before[int(r.row_idx)] = float(r.snap_ns)
    al["mid_before"] = mid_before
    al["k_tick_ns_before"] = k_tick_ns_before
    al = al.sort_values(["ticker", "snap_ns"], kind="mergesort")
    gt = al.groupby("ticker", sort=False)
    al["prev_k_snap_ns2"] = gt["snap_ns"].shift(1)
    al["prev_k_mid2"] = gt["mid_calc"].shift(1)
    al["next_k_mid2"] = al["next_k_mid"]  # 0130 fix: gt["next_k_mid"] is a GroupBy, not a Series
    al["next_k_snap_ns2"] = al["next_k_snap_ns"]
    sgn = np.sign(al["dS_pp"])
    expected_mid = expit(logit(al["mid_before"]) + al["dlogit_s"])
    al["expected_mid"] = expected_mid
    al["stale_gap_pp"] = 100.0 * sgn * (expected_mid - al["mid_calc"])
    al["k_move_signed_pp"] = 100.0 * sgn * (al["mid_calc"] - al["mid_before"])
    al["expected_move_pp"] = 100.0 * sgn * (expected_mid - al["mid_before"])
    al["next_move_signed_pp"] = 100.0 * sgn * (al["next_k_mid"] - al["mid_calc"])
    al.loc[(al["next_k_gap_min"] > 60) | al["next_k_mid"].isna(), "next_move_signed_pp"] = np.nan
    al.loc[al["mid_before"].isna(), ["stale_gap_pp", "k_move_signed_pp", "expected_move_pp"]] = np.nan
    # side prices/outcomes for follow (sharp direction) and inverse
    follow_yes = al["dS_pp"] > 0
    al["follow_is_yes"] = follow_yes
    al["ask_follow"] = np.where(follow_yes, al["yes_ask"], al["no_ask"])
    al["ask_inverse"] = np.where(follow_yes, al["no_ask"], al["yes_ask"])
    al["outcome_follow"] = np.where(follow_yes, al["y_yes"], 1.0 - al["y_yes"])
    al["outcome_inverse"] = 1.0 - al["outcome_follow"]
    al["p_model_follow"] = np.where(follow_yes, al["p_s_last"], 1.0 - al["p_s_last"])
    al["p_model_inverse"] = 1.0 - al["p_model_follow"]
    al["source"] = src
    return al

# ---------------------------------------------------------------------------
# Run alignments, fixed T-30 entry panel, calibration and logistic models
# ---------------------------------------------------------------------------
aligned = {}
fixed_base = None
fix = kt_m[kt_m["valid_quote"]].copy()
fix["mtt"] = pd.to_numeric(fix["minutes_to_tip"], errors="coerce")
fix = fix[(fix["mtt"] >= 2) & (fix["mtt"] <= 240) & fix["y_yes"].notna()].copy()
fix["abs_mtt"] = (fix["mtt"] - 30.0).abs()
fix_base = fix.sort_values(["ticker", "abs_mtt"], kind="mergesort").drop_duplicates("ticker").copy()
log("fixed T-30 base tickers", int(len(fix_base)), fix_base.groupby("panel").size().to_dict())
for src in SOURCES:
    al = align_source(src)
    aligned[src] = al
    log("aligned", src, int(len(al)), "entries", int(al["is_entry"].sum()),
        "entries_valid_gap", int((al["is_entry"] & al["stale_gap_pp"].notna()).sum()))

for src in SOURCES:
    al = aligned[src]
    if al is None:
        continue
    cols = al[["ticker", "snap_ns", "p_s_last", "p_s_prev", "dS_pp", "dlogit_s", "stale_gap_pp", "k_move_signed_pp"]].copy()
    cols = cols.rename(columns={c: f"{c}_{src}" for c in cols.columns if c not in ("ticker", "snap_ns")})
    fix_base = fix_base.merge(cols, on=["ticker", "snap_ns"], how="left")

ledger = []
cal_summary_rows = []
cal_bin_rows = []
event_rows = []
var_rows = []
ll_summary_rows = []
near_miss_rows = []
model_rows = []


def add_ledger(**kw):
    ledger.append(kw)


def fit_logit(X, y, l2=1e-3, maxiter=200):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    k = X.shape[1]
    pen = np.full(k, l2, float)
    pen[0] = 0.0
    w = np.zeros(k, float)
    for _ in range(maxiter):
        z = X @ w
        loss = float(np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * np.dot(pen * w, w))
        p = expit(np.clip(z, -30, 30))
        W = np.maximum(p * (1 - p), 1e-9)
        g = X.T @ (y - p) - pen * w
        H = X.T @ (X * W[:, None]) + np.diag(pen)
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        a = 1.0
        for _ls in range(40):
            wn = w + a * step
            zn = X @ wn
            ln = float(np.sum(np.logaddexp(0.0, zn) - y * zn) + 0.5 * np.dot(pen * wn, wn))
            if ln <= loss + 1e-11:
                break
            a *= 0.5
        w = w + a * step
        if np.max(np.abs(a * step)) < 1e-9:
            break
    return w


def calc_brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def calc_logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def calc_ece(p, y, nb=10):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    bins = np.clip(np.floor(p * nb).astype(int), 0, nb - 1)
    ece = 0.0
    for b in range(nb):
        m = bins == b
        if m.any():
            ece += abs(p[m].mean() - y[m].mean()) * m.sum() / len(p)
    return float(ece)


samples = {"full": lambda d: np.ones(len(d), dtype=bool),
           "train": lambda d: d["slate_date_et"].astype(str).str.slice(0, 10).le(TRAIN_END).values,
           "test": lambda d: d["slate_date_et"].astype(str).str.slice(0, 10).ge(TEST_START).values}

for panel_name in ["main", "near"]:
    for src in SOURCES:
        pcol = f"p_s_last_{src}"
        if pcol not in fix_base.columns:
            continue
        for sample_name, smask in samples.items():
            d = fix_base[(fix_base["panel"] == panel_name) & fix_base[pcol].notna() & fix_base["y_yes"].notna()].copy()
            d = d[smask(d)]
            if len(d) < 10:
                continue
            p = d[pcol].astype(float).values
            y = d["y_yes"].astype(float).values
            mid = d["mid_calc"].astype(float).values
            bm = calc_brier(p, y)
            bk = calc_brier(mid, y)
            llm = calc_logloss(p, y)
            llk = calc_logloss(mid, y)
            dbr = (p - y) ** 2 - (mid - y) ** 2
            ct = cluster_t_mean(dbr, d["game_key"].values)
            row = {
                "source": src, "panel": panel_name, "sample": sample_name, "n": int(len(d)),
                "brier": bm, "brier_mid": bk, "logloss": llm, "logloss_mid": llk,
                "brier_skill_vs_market": 1 - bm / bk if bk > 0 else None,
                "logloss_skill_vs_market": 1 - llm / llk if llk > 0 else None,
                "ece": calc_ece(p, y), "ece_mid": calc_ece(mid, y),
                "dbrier_mean": ct["mean"], "dbrier_t_cluster": ct["t"], "p_dbrier": ct["p"],
                "n_clusters": ct["n_clusters"],
            }
            cal_summary_rows.append(row)
            add_ledger(
                variant_id=f"CAL_{src}_{panel_name}_{sample_name}", variant_type="calibration",
                family=FAMILY, source=src, panel=panel_name, side="yes", market="ALL", league="ALL",
                sample=sample_name, scope="T30_fixed_entry", n=int(len(d)), n_dates=int(d["slate_date_et"].nunique()),
                n_games=int(d["game_key"].nunique()), metric="brier_skill_vs_market",
                value=row["brier_skill_vs_market"], value_lo=None, value_hi=None,
                p_value=ct["p"], p_type="cluster_t_two_sided_brier_diff",
                roi_post_fee=None, roi_pre_fee=None, hit_rate=float(y.mean()),
                price_mean=float(mid.mean()), note="sharp fair vs Kalshi mid Brier comparison at T-30 fixed entry")

# calibration bins for full main panel
for src in SOURCES:
    pcol = f"p_s_last_{src}"
    if pcol not in fix_base.columns:
        continue
    d = fix_base[(fix_base["panel"] == "main") & fix_base[pcol].notna() & fix_base["y_yes"].notna()]
    if len(d) == 0:
        continue
    p = d[pcol].astype(float).values
    y = d["y_yes"].astype(float).values
    mid = d["mid_calc"].astype(float).values
    for src_bin, prob in [(src, p), ("kalshi_mid", mid)]:
        bins = np.clip(np.floor(prob * 10).astype(int), 0, 9)
        for b in range(10):
            m = bins == b
            if m.any():
                cal_bin_rows.append({"source": src_bin, "bin": b, "n": int(m.sum()),
                                     "mean_pred": float(prob[m].mean()), "obs_rate": float(y[m].mean()),
                                     "mean_mid": float(mid[m].mean())})

# ---------------------------------------------------------------------------
# Logistic models on fixed main panel (train <= Dec 7, OOS test >= Dec 8)
# ---------------------------------------------------------------------------
model_specs = []
dmain = fix_base[(fix_base["panel"] == "main") & fix_base["y_yes"].notna() &
                 fix_base["mid_calc"].notna() & fix_base["p_s_last_pin"].notna()].copy()
dmain["date_str"] = dmain["slate_date_et"].astype(str).str.slice(0, 10)
tr = dmain[dmain["date_str"] <= TRAIN_END].copy()
te = dmain[dmain["date_str"] >= TEST_START].copy()
if len(tr) >= 30 and len(te) >= 30:
    ytr = tr["y_yes"].astype(float).values
    yte = te["y_yes"].astype(float).values
    xmid_tr = logit(tr["mid_calc"]); xmid_te = logit(te["mid_calc"])
    xpin_tr = logit(tr["p_s_last_pin"]); xpin_te = logit(te["p_s_last_pin"])
    xmov_tr = np.nan_to_num(tr["dS_pp_pin"].astype(float).values / 100.0, nan=0.0)
    xmov_te = np.nan_to_num(te["dS_pp_pin"].astype(float).values / 100.0, nan=0.0)
    xcon_tr = logit(tr["p_s_last_sharp_cons"]) if "p_s_last_sharp_cons" in tr.columns else xpin_tr
    xcon_te = logit(te["p_s_last_sharp_cons"]) if "p_s_last_sharp_cons" in te.columns else xpin_te
    specs = {
        "M2_MID_RECAL": (np.column_stack([np.ones(len(tr)), xmid_tr]), np.column_stack([np.ones(len(te)), xmid_te])),
        "M3_MID_PIN": (np.column_stack([np.ones(len(tr)), xmid_tr, xpin_tr]), np.column_stack([np.ones(len(te)), xmid_te, xpin_te])),
        "M4_MID_PIN_MOVE": (np.column_stack([np.ones(len(tr)), xmid_tr, xpin_tr, xmov_tr]),
                            np.column_stack([np.ones(len(te)), xmid_te, xpin_te, xmov_te])),
        "M3b_MID_CONS": (np.column_stack([np.ones(len(tr)), xmid_tr, xcon_tr]), np.column_stack([np.ones(len(te)), xmid_te, xcon_te])),
    }
    mid_te = te["mid_calc"].astype(float).values
    bk = calc_brier(mid_te, yte)
    llk = calc_logloss(mid_te, yte)
    for name, (Xtr, Xte) in specs.items():
        ok_tr = np.isfinite(Xtr).all(axis=1) & np.isfinite(ytr)
        ok_te = np.isfinite(Xte).all(axis=1) & np.isfinite(yte)
        if ok_tr.sum() < 30 or ok_te.sum() < 30:
            continue
        w = fit_logit(Xtr[ok_tr], ytr[ok_tr], l2=1e-3)
        p_pred = expit(np.clip(Xte[ok_te] @ w, -30, 30))
        yy = yte[ok_te]
        bk_sub = calc_brier(mid_te[ok_te], yy)
        llk_sub = calc_logloss(mid_te[ok_te], yy)
        bm = calc_brier(p_pred, yy)
        llm = calc_logloss(p_pred, yy)
        dbr = (p_pred - yy) ** 2 - (mid_te[ok_te] - yy) ** 2
        ct = cluster_t_mean(dbr, te["game_key"].astype(str).values[ok_te])
        mrow = {"spec": name, "sample": "OOS_test", "n_train": int(ok_tr.sum()), "n_test": int(ok_te.sum()),
                "n_dates_test": int(te.loc[ok_te, "slate_date_et"].astype(str).str.slice(0, 10).nunique()),
                "brier": bm, "brier_mid": bk_sub, "brier_skill_vs_market": 1 - bm / bk_sub if bk_sub > 0 else None,
                "logloss": llm, "logloss_mid": llk_sub,
                "logloss_skill_vs_market": 1 - llm / llk_sub if llk_sub > 0 else None,
                "dbrier_mean": ct["mean"], "dbrier_t_cluster": ct["t"], "p_dbrier": ct["p"],
                "weights": [float(v) for v in w]}
        model_rows.append(mrow)
        add_ledger(
            variant_id=f"MODEL_{name}_OOS", variant_type="model", family=FAMILY, source="pin",
            panel="main", side="yes", market="ALL", league="ALL", sample="test", scope="T30_fixed_entry",
            n=int(ok_te.sum()), n_dates=mrow["n_dates_test"], n_games=int(te["game_key"].nunique()),
            metric="brier_skill_vs_market", value=mrow["brier_skill_vs_market"], value_lo=None, value_hi=None,
            p_value=ct["p"], p_type="cluster_t_two_sided_brier_diff", roi_post_fee=None, roi_pre_fee=None,
            hit_rate=float(yy.mean()), price_mean=float(mid_te[ok_te].mean()),
            note=f"logistic {name}; train <= {TRAIN_END}; weights={[round(float(v),4) for v in w]}")
else:
    log("model skipped: insufficient train/test", len(tr), len(te))

model_ok = len(model_rows) > 0
log("calibration rows", len(cal_summary_rows), "model rows", len(model_rows), "ledger so far", len(ledger))

# ---------------------------------------------------------------------------
# Lead-lag cross-correlations, VAR regressions and sharp-move event study
# ---------------------------------------------------------------------------
def safe_corr(a, b):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    ok = np.isfinite(a) & np.isfinite(b)
    a, b = a[ok], b[ok]
    if len(a) < 5 or np.std(a) < 1e-12 or np.std(b) < 1e-12:
        return None
    return float(np.corrcoef(a, b)[0, 1])


for src in RULE_SOURCES:
    al = aligned.get(src)
    if al is None:
        continue
    base = al[al["panel"] == "main"].copy()
    base = base[base["valid_quote"] & base["p_s_last"].notna() & base["p_s_prev"].notna() &
                base["prev_k_mid"].notna() & (base["prev_k_gap_min"] <= 60) &
                (base["gap_prev_min"] <= 90) & (base["gap_to_book_min"] <= 45) &
                base["dK_pp"].notna() & base["dS_pp"].notna()].copy()
    base = base.sort_values(["ticker", "snap_ns"], kind="mergesort").reset_index(drop=True)
    g = base.groupby("ticker", sort=False)
    base["prev_row_ns"] = g["snap_ns"].shift(1)
    base["dK_prev"] = g["dK_pp"].shift(1)
    base["dS_prev"] = g["dS_pp"].shift(1)
    base["next_row_ns"] = g["snap_ns"].shift(-1)
    base["dS_next"] = g["dS_pp"].shift(-1)
    base["adj_prev"] = (base["snap_ns"] - base["prev_row_ns"]) <= 60 * 60 * 10**9
    base["adj_next"] = (base["next_row_ns"] - base["snap_ns"]) <= 60 * 60 * 10**9
    recs = []
    for ticker, grp in base.groupby("ticker", sort=False):
        if len(grp) < 5:
            continue
        c0 = safe_corr(grp["dK_pp"], grp["dS_pp"])
        m1 = grp["adj_prev"] & grp["dS_prev"].notna() & grp["dK_pp"].notna()
        c_p1 = safe_corr(grp.loc[m1, "dK_pp"], grp.loc[m1, "dS_prev"])
        m2 = grp["adj_next"] & grp["dS_next"].notna() & grp["dK_pp"].notna()
        c_m1 = safe_corr(grp.loc[m2, "dK_pp"], grp.loc[m2, "dS_next"])
        if c0 is None and c_p1 is None and c_m1 is None:
            continue
        recs.append({"ticker": ticker, "game_key": grp["game_key"].iloc[0],
                     "sport": grp["sport"].iloc[0], "market": grp["kind"].iloc[0],
                     "date": str(grp["slate_date_et"].iloc[0])[:10], "n": len(grp),
                     "corr_contemp": c0, "corr_sharp_leads_p1": c_p1, "corr_kalshi_leads_m1": c_m1})
    llrecs = pd.DataFrame(recs)
    if len(llrecs):
        groups = [("ALL", "ALL")] + [("SPORT", s) for s in sorted(llrecs["sport"].unique())] + \
                 [("MARKET", m) for m in sorted(llrecs["market"].unique())]
        for gtype, gval in groups:
            sub = llrecs if gval == "ALL" else (llrecs[llrecs["sport"] == gval] if gtype == "SPORT" else llrecs[llrecs["market"] == gval])
            for metric in ["corr_sharp_leads_p1", "corr_contemp", "corr_kalshi_leads_m1"]:
                vals = sub[metric].dropna()
                if len(vals) < 3:
                    continue
                ct = cluster_t_mean(vals.values, sub.loc[vals.index, "game_key"].values)
                row = {"source": src, "group_type": gtype, "group": gval, "metric": metric,
                       "n_tickers": int(len(vals)), "mean_corr": ct["mean"], "t_cluster": ct["t"],
                       "p_cluster": ct["p"], "n_clusters": ct["n_clusters"]}
                ll_summary_rows.append(row)
                add_ledger(
                    variant_id=f"LL_{src}_{gtype}_{gval}_{metric}", variant_type="leadlag",
                    family=FAMILY, source=src, panel="main", side="both", market=gval if gtype == "MARKET" else "ALL",
                    league=gval if gtype == "SPORT" else "ALL", sample="full", scope="aligned_30m_changes",
                    n=int(sub["n"].sum()), n_dates=int(sub["date"].nunique()), n_games=int(sub["game_key"].nunique()),
                    metric=metric, value=ct["mean"], value_lo=None, value_hi=None, p_value=ct["p"],
                    p_type="cluster_t_two_sided", roi_post_fee=None, roi_pre_fee=None, hit_rate=None,
                    price_mean=None, note=f"per-ticker change correlation; n_tickers={len(vals)}")
    # VAR / predictive regressions
    var_groups = [("ALL", "ALL")] + [("SPORT", s) for s in sorted(base["sport"].dropna().unique())] + \
                 [("MARKET", m) for m in sorted(base["kind"].dropna().unique())]
    for sample_name in ["full", "test"]:
        if sample_name == "test":
            base_s = base[base["slate_date_et"].astype(str).str.slice(0, 10).ge(TEST_START)]
            glist = [("ALL", "ALL")]
        else:
            base_s = base
            glist = var_groups
        for gtype, gval in glist:
            sub = base_s if gval == "ALL" else (base_s[base_s["sport"] == gval] if gtype == "SPORT" else base_s[base_s["kind"] == gval])
            v = sub[sub["adj_prev"] & sub["dK_prev"].notna() & sub["dS_prev"].notna() &
                    sub["dK_pp"].notna() & sub["dS_pp"].notna()].copy()
            if len(v) < 50 or v["game_key"].nunique() < 5:
                continue
            yK = v["dK_pp"].astype(float).values
            XK = np.column_stack([np.ones(len(v)), v["dK_prev"].astype(float).values,
                                  v["dS_pp"].astype(float).values, v["dS_prev"].astype(float).values])
            rK = ols_cluster(yK, XK, v["game_key"].astype(str).values)
            yS = v["dS_pp"].astype(float).values
            XS = np.column_stack([np.ones(len(v)), v["dS_prev"].astype(float).values,
                                  v["dK_pp"].astype(float).values, v["dK_prev"].astype(float).values])
            rS = ols_cluster(yS, XS, v["game_key"].astype(str).values)
            if rK is not None:
                for nm, idx in [("var_dS_contemp", 2), ("var_dS_lag_sharp_leads", 3)]:
                    var_rows.append({"source": src, "sample": sample_name, "group_type": gtype, "group": gval,
                                     "equation": "dK", "term": nm, "beta": float(rK["beta"][idx]),
                                     "t": float(rK["t"][idx]), "p": float(rK["p"][idx]),
                                     "n": rK["n"], "n_clusters": rK["n_clusters"]})
                    add_ledger(
                        variant_id=f"VAR_{src}_{sample_name}_{gtype}_{gval}_{nm}", variant_type="leadlag_var",
                        family=FAMILY, source=src, panel="main", side="both", market=gval if gtype == "MARKET" else "ALL",
                        league=gval if gtype == "SPORT" else "ALL", sample=sample_name, scope="var_dK_eq",
                        n=rK["n"], n_dates=int(v["slate_date_et"].astype(str).str.slice(0, 10).nunique()),
                        n_games=int(v["game_key"].nunique()), metric=nm, value=float(rK["beta"][idx]),
                        value_lo=None, value_hi=None, p_value=float(rK["p"][idx]), p_type="cluster_t_two_sided",
                        roi_post_fee=None, roi_pre_fee=None, hit_rate=None, price_mean=None,
                        note="OLS dK_t ~ const + dK_t-1 + dS_t + dS_t-1; clusters=game")
            if rS is not None:
                for nm, idx in [("var_dK_contemp", 2), ("var_dK_lag_kalshi_leads", 3)]:
                    var_rows.append({"source": src, "sample": sample_name, "group_type": gtype, "group": gval,
                                     "equation": "dS", "term": nm, "beta": float(rS["beta"][idx]),
                                     "t": float(rS["t"][idx]), "p": float(rS["p"][idx]),
                                     "n": rS["n"], "n_clusters": rS["n_clusters"]})
                    add_ledger(
                        variant_id=f"VAR_{src}_{sample_name}_{gtype}_{gval}_{nm}", variant_type="leadlag_var",
                        family=FAMILY, source=src, panel="main", side="both", market=gval if gtype == "MARKET" else "ALL",
                        league=gval if gtype == "SPORT" else "ALL", sample=sample_name, scope="var_dS_eq",
                        n=rS["n"], n_dates=int(v["slate_date_et"].astype(str).str.slice(0, 10).nunique()),
                        n_games=int(v["game_key"].nunique()), metric=nm, value=float(rS["beta"][idx]),
                        value_lo=None, value_hi=None, p_value=float(rS["p"][idx]), p_type="cluster_t_two_sided",
                        roi_post_fee=None, roi_pre_fee=None, hit_rate=None, price_mean=None,
                        note="OLS dS_t ~ const + dS_t-1 + dK_t + dK_t-1; clusters=game")
    # sharp-move event study (entries |dS| >= 2pp)
    for panel_name in ["main", "near"]:
        e = al[al["is_entry"] & al["stale_gap_pp"].notna() & (al["dS_abs_pp"] >= 2.0) &
               (al["panel"] == panel_name)].copy()
        if len(e) == 0:
            continue
        glist = [("ALL", "ALL")] + [("SPORT", s) for s in sorted(e["sport"].unique())] + \
                [("MARKET", m) for m in sorted(e["kind"].unique())]
        for gtype, gval in glist:
            sub = e if gval == "ALL" else (e[e["sport"] == gval] if gtype == "SPORT" else e[e["kind"] == gval])
            if len(sub) == 0:
                continue
            nmove = sub["next_move_signed_pp"].dropna()
            erow = {
                "source": src, "panel": panel_name, "group_type": gtype, "group": gval,
                "n_entries": int(len(sub)), "n_settled": int(sub["y_yes"].notna().sum()),
                "n_dates": int(sub["slate_date_et"].astype(str).str.slice(0, 10).nunique()),
                "mean_abs_dS_pp": float(sub["dS_abs_pp"].mean()),
                "mean_stale_gap_pp": float(sub["stale_gap_pp"].mean()),
                "share_already_priced": float((sub["stale_gap_pp"] <= 0).mean()),
                "share_still_behind_2pp": float((sub["stale_gap_pp"] >= 2.0).mean()),
                "mean_k_move_signed_pp": float(sub["k_move_signed_pp"].mean()),
                "mean_expected_move_pp": float(sub["expected_move_pp"].mean()),
                "mean_next_move_signed_pp": float(nmove.mean()) if len(nmove) else None,
                "share_next_move_same_dir": float((nmove >= 0.5).mean()) if len(nmove) else None,
                "n_next": int(len(nmove)),
            }
            event_rows.append(erow)
            add_ledger(
                variant_id=f"EVENT_{src}_{panel_name}_{gtype}_{gval}", variant_type="event_study",
                family=FAMILY, source=src, panel=panel_name, side="follow",
                market=gval if gtype == "MARKET" else "ALL", league=gval if gtype == "SPORT" else "ALL",
                sample="full", scope="sharp_move_ge2pp", n=erow["n_entries"], n_dates=erow["n_dates"],
                n_games=int(sub["game_key"].nunique()), metric="share_already_priced",
                value=erow["share_already_priced"], value_lo=None, value_hi=None, p_value=None,
                p_type="descriptive", roi_post_fee=None, roi_pre_fee=None, hit_rate=None, price_mean=None,
                note=f"mean stale_gap={erow['mean_stale_gap_pp']:.2f}pp; share behind>=2pp={erow['share_still_behind_2pp']:.2f}; next_move={erow['mean_next_move_signed_pp']}")

log("leadlag rows", len(ll_summary_rows), "var rows", len(var_rows), "event rows", len(event_rows))

# ---------------------------------------------------------------------------
# Stale-sharp-move rule grid, train-only threshold selection, OOS evaluation
# ---------------------------------------------------------------------------
def entry_frame(src, panels):
    al = aligned.get(src)
    if al is None:
        return pd.DataFrame()
    d = al[al["is_entry"] & al["stale_gap_pp"].notna() & al["panel"].isin(panels) &
           al["ask_follow"].notna() & al["outcome_follow"].notna()].copy()
    d["date"] = d["slate_date_et"].astype(str).str.slice(0, 10)
    return d


def cell_metrics(d, side, B=B_BOOT_GRID, seed=SEED):
    if side == "follow":
        hit = d["outcome_follow"].astype(float).values
        ask = d["ask_follow"].astype(float).values
    else:
        hit = d["outcome_inverse"].astype(float).values
        ask = d["ask_inverse"].astype(float).values
    ok = np.isfinite(hit) & np.isfinite(ask) & (ask > 0) & (ask < 1)
    hit, ask = hit[ok], ask[ok]
    dates = d["date"].astype(str).values[ok]
    games = d["game_key"].astype(str).values[ok]
    n = int(len(hit))
    if n == 0:
        return {"n": 0, "n_dates": 0, "n_games": 0, "hit_rate": None, "mean_ask": None,
                "roi_pre": None, "roi_post": None, "ci_date": [None, None], "ci_game": [None, None],
                "p_date": None, "p_game": None, "p_used": None}
    pre, cap_pre, post, cap_post = fee_components(hit, ask)
    roi_pre = float(pre.sum() / cap_pre.sum()) if cap_pre.sum() > 0 else None
    roi_post = float(post.sum() / cap_post.sum()) if cap_post.sum() > 0 else None
    r_d = cluster_boot_ratio(hit, ask, dates, B=B, seed=seed)
    r_g = cluster_boot_ratio(hit, ask, games, B=B, seed=seed + 1)
    ps = [x for x in (r_d.get("p_le0"), r_g.get("p_le0")) if x is not None]
    return {"n": n, "n_dates": int(pd.Series(dates).nunique()), "n_games": int(pd.Series(games).nunique()),
            "hit_rate": float(hit.mean()), "mean_ask": float(ask.mean()), "roi_pre": roi_pre,
            "roi_post": roi_post, "ci_date": [r_d.get("ci_lo"), r_d.get("ci_hi")],
            "ci_game": [r_g.get("ci_lo"), r_g.get("ci_hi")], "p_date": r_d.get("p_le0"),
            "p_game": r_g.get("p_le0"), "p_used": max(ps) if ps else None}


grid_results = []
entry_cache = {}
for src in RULE_SOURCES:
    for panel_name in ["main", "near"]:
        entry_cache[(src, panel_name)] = entry_frame(src, [panel_name])

for src in RULE_SOURCES:
    for panel_name in ["main", "near"]:
        base = entry_cache[(src, panel_name)]
        for side in ["follow", "inverse"]:
            for X in X_GRID:
                for G in G_GRID:
                    mthr = (base["dS_abs_pp"] >= X) & (base["stale_gap_pp"] >= G)
                    for sample_name in ["train", "test", "full"]:
                        if sample_name == "train":
                            sm = base["date"] <= TRAIN_END
                        elif sample_name == "test":
                            sm = base["date"] >= TEST_START
                        else:
                            sm = pd.Series(True, index=base.index)
                        d = base[mthr & sm]
                        met = cell_metrics(d, side, B=B_BOOT_GRID, seed=SEED + int(X * 10) + int(G * 10) + len(grid_results))
                        vid = f"RULE_{src}_{panel_name}_{side}_X{X}_G{G}_{sample_name}"
                        grid_results.append({"variant_id": vid, "source": src, "panel": panel_name,
                                             "side": side, "X": X, "G": G, "sample": sample_name, **met})
                        add_ledger(
                            variant_id=vid, variant_type="rule_grid", family=FAMILY, source=src,
                            panel=panel_name, side=side, market="ALL", league="ALL", sample=sample_name,
                            scope=f"stale_sharp_move_X{X}_G{G}", n=met["n"], n_dates=met["n_dates"],
                            n_games=met["n_games"], metric="roi_post_fee", value=met["roi_post"],
                            value_lo=met["ci_date"][0], value_hi=met["ci_date"][1], p_value=met["p_used"],
                            p_type="max_cluster_bootstrap_p_le0_game_date", roi_post_fee=met["roi_post"],
                            roi_pre_fee=met["roi_pre"], hit_rate=met["hit_rate"], price_mean=met["mean_ask"],
                            note=f"ci_date={met['ci_date']}; ci_game={met['ci_game']}; p_date={met['p_date']}; p_game={met['p_game']}")

# select threshold on TRAIN dates only (pin, main, follow)
cands = [r for r in grid_results if r["source"] == "pin" and r["panel"] == "main" and
         r["side"] == "follow" and r["sample"] == "train" and r["n"] >= 20 and r["n_dates"] >= 3]
if not cands:
    cands = [r for r in grid_results if r["source"] == "pin" and r["panel"] == "main" and
             r["side"] == "follow" and r["sample"] == "train" and r["n"] >= 10 and r["n_dates"] >= 2]
if cands:
    cands.sort(key=lambda r: ((r["roi_post"] if r["roi_post"] is not None else -9.0), -r["X"], -r["G"]), reverse=True)
    sel = cands[0]
    X_sel, G_sel = float(sel["X"]), float(sel["G"])
    sel_note = f"selected on train dates n={sel['n']} roi={sel['roi_post']}"
else:
    X_sel, G_sel = 2.0, 1.0
    sel_note = "no train cell met minimum; pre-registered default X=2.0 G=1.0"
log("selected threshold", X_sel, G_sel, sel_note)

selected_results = []
for src in RULE_SOURCES:
    for panel_name in ["main", "near"]:
        base = entry_cache[(src, panel_name)]
        mthr = (base["dS_abs_pp"] >= X_sel) & (base["stale_gap_pp"] >= G_sel)
        for side in ["follow", "inverse"]:
            for sample_name in ["train", "test", "full"]:
                if sample_name == "train":
                    sm = base["date"] <= TRAIN_END
                elif sample_name == "test":
                    sm = base["date"] >= TEST_START
                else:
                    sm = pd.Series(True, index=base.index)
                d = base[mthr & sm]
                if len(d) == 0:
                    continue
                met = cell_metrics(d, side, B=B_BOOT_PRIMARY, seed=SEED + 1000 + len(selected_results))
                if src == "pin" and sample_name == "test" and panel_name in ("main", "near"):
                    B_sel = B_BOOT_PRIMARY
                else:
                    B_sel = B_BOOT_GRID
                row = {"source": src, "panel": panel_name, "side": side, "sample": sample_name,
                       "X": X_sel, "G": G_sel, **met}
                selected_results.append(row)
                add_ledger(
                    variant_id=f"SEL_{src}_{panel_name}_{side}_{sample_name}", variant_type="rule_selected",
                    family=FAMILY, source=src, panel=panel_name, side=side, market="ALL", league="ALL",
                    sample=sample_name, scope=f"selected_X{X_sel}_G{G_sel}", n=met["n"],
                    n_dates=met["n_dates"], n_games=met["n_games"], metric="roi_post_fee",
                    value=met["roi_post"], value_lo=met["ci_date"][0], value_hi=met["ci_date"][1],
                    p_value=met["p_used"], p_type="max_cluster_bootstrap_p_le0_game_date",
                    roi_post_fee=met["roi_post"], roi_pre_fee=met["roi_pre"], hit_rate=met["hit_rate"],
                    price_mean=met["mean_ask"],
                    note=f"selected_rule; ci_date={met['ci_date']}; ci_game={met['ci_game']}")
        # breakdowns of selected rule on TEST dates for pin main follow and inverse
        if src == "pin" and panel_name == "main":
            for side in ["follow", "inverse"]:
                dtest = base[mthr & (base["date"] >= TEST_START)]
                for gtype, gvals, col in [("SPORT", sorted(dtest["sport"].unique()), "sport"),
                                           ("MARKET", sorted(dtest["kind"].unique()), "kind")]:
                    for gv in gvals:
                        sub = dtest[dtest[col] == gv]
                        if len(sub) == 0:
                            continue
                        met = cell_metrics(sub, side, B=B_BOOT_GRID, seed=SEED + 5000 + len(selected_results))
                        row = {"source": src, "panel": panel_name, "side": side, "sample": "test",
                               "group_type": gtype, "group": gv, "X": X_sel, "G": G_sel, **met}
                        selected_results.append(row)
                        add_ledger(
                            variant_id=f"SEL_{src}_{panel_name}_{side}_test_{gtype}_{gv}",
                            variant_type="rule_selected_breakdown", family=FAMILY, source=src,
                            panel=panel_name, side=side, market=gv if gtype == "MARKET" else "ALL",
                            league=gv if gtype == "SPORT" else "ALL", sample="test",
                            scope=f"selected_X{X_sel}_G{G_sel}", n=met["n"], n_dates=met["n_dates"],
                            n_games=met["n_games"], metric="roi_post_fee", value=met["roi_post"],
                            value_lo=met["ci_date"][0], value_hi=met["ci_date"][1], p_value=met["p_used"],
                            p_type="max_cluster_bootstrap_p_le0_game_date", roi_post_fee=met["roi_post"],
                            roi_pre_fee=met["roi_pre"], hit_rate=met["hit_rate"], price_mean=met["mean_ask"],
                            note=f"breakdown; ci_date={met['ci_date']}; ci_game={met['ci_game']}")

# Primary OOS prediction tables for frozen_evaluator / blind gate
oos_frames = []
def build_oos_frame(src, panel_name, side):
    base = entry_cache[(src, panel_name)]
    mthr = (base["dS_abs_pp"] >= X_sel) & (base["stale_gap_pp"] >= G_sel)
    d = base[mthr & (base["date"] >= TEST_START)].copy()
    if len(d) == 0:
        return None
    hit = d["outcome_follow"] if side == "follow" else d["outcome_inverse"]
    ask = d["ask_follow"] if side == "follow" else d["ask_inverse"]
    pm = d["p_model_follow"] if side == "follow" else d["p_model_inverse"]
    out = pd.DataFrame({
        "variant": f"OOS_{src}_{panel_name}_{side}",
        "date": d["date"].astype(str), "gid": d["game_key"].astype(str),
        "outcome": hit.astype(float), "p_market": ask.astype(float),
        "p_model": pm.astype(float), "sport": d["sport"].astype(str),
        "market": d["kind"].astype(str), "mtt": pd.to_numeric(d["minutes_to_tip"], errors="coerce"),
        "ticker": d["ticker"].astype(str)})
    out = out[np.isfinite(out["outcome"]) & np.isfinite(out["p_market"]) &
              (out["p_market"] > 0) & (out["p_market"] < 1) & np.isfinite(out["p_model"])]
    return out if len(out) else None

for src, panel_name, side in [("pin", "main", "follow"), ("pin", "main", "inverse"),
                              ("pin", "near", "follow"), ("pin", "near", "inverse"),
                              ("sharp_cons", "main", "follow"), ("sharp_cons", "main", "inverse")]:
    fr = build_oos_frame(src, panel_name, side)
    if fr is not None:
        oos_frames.append(fr)
        log("oos frame", fr["variant"].iloc[0], len(fr), "dates", fr["date"].nunique())

log("grid results", len(grid_results), "selected results", len(selected_results), "ledger so far", len(ledger))


# ---------------------------------------------------------------------------
# SECTION 9 (0130 completion): write outputs, Holm, leakage audit, verdict
# ---------------------------------------------------------------------------
log("SECTION9 writing outputs to", str(OUT_DIR), "ledger", len(ledger))

ledger_df = pd.DataFrame(ledger)
if len(ledger_df) and "p_value" in ledger_df.columns:
    _p = pd.to_numeric(ledger_df["p_value"], errors="coerce").values.astype(float)
    _bh, _holm = bh_holm(_p)
    ledger_df["p_bh"] = _bh
    ledger_df["p_holm"] = _holm
else:
    ledger_df["p_bh"] = np.nan
    ledger_df["p_holm"] = np.nan
ledger_df.to_csv(OUT_DIR / "multiple_testing_ledger.csv", index=False)

pd.DataFrame(cal_summary_rows).to_csv(OUT_DIR / "calibration_summary.csv", index=False)
pd.DataFrame(cal_bin_rows).to_csv(OUT_DIR / "calibration_bins.csv", index=False)
pd.DataFrame(event_rows).to_csv(OUT_DIR / "event_study_summary.csv", index=False)
pd.DataFrame(ll_summary_rows).to_csv(OUT_DIR / "leadlag_summary.csv", index=False)
pd.DataFrame(var_rows).to_csv(OUT_DIR / "var_summary.csv", index=False)
pd.DataFrame(grid_results).to_csv(OUT_DIR / "rule_grid_summary.csv", index=False)
pd.DataFrame(selected_results).to_csv(OUT_DIR / "selected_rule_summary.csv", index=False)
pd.DataFrame(model_rows).to_csv(OUT_DIR / "model_oos_summary.csv", index=False)

_near_rows = [r for r in (list(grid_results) + list(selected_results)) if r.get("panel") == "near"]
pd.DataFrame(_near_rows).to_csv(OUT_DIR / "near_miss_summary.csv", index=False)

if oos_frames:
    _oos = pd.concat(oos_frames, ignore_index=True)
else:
    _oos = pd.DataFrame(columns=["variant", "date", "gid", "outcome", "p_market", "p_model", "sport", "market", "mtt", "ticker"])
_oos.to_parquet(OUT_DIR / "oos_preds.parquet", index=False)

# --- leakage / guardrail audits (defensive) ---
leakage = {}
try:
    leakage["max_slate_date_et_kt_m"] = str(kt_m["slate_date_et"].astype(str).max()) if len(kt_m) else None
    leakage["frac_kalshi_snap_before_tip"] = float((kt_m["snap_ns"] < kt_m["start_ns"]).mean()) if len(kt_m) else None
    leakage["frac_valid_quote_rows"] = float(kt_m["valid_quote"].mean()) if len(kt_m) else None
    leakage["n_kt_m_rows"] = int(len(kt_m))
except Exception as e:
    leakage["kt_m_audit_error"] = str(e)
try:
    leakage["frac_book_snap_before_commence"] = float((bt["snap_ns"] < bt["comm_ns"]).mean()) if len(bt) else None
    leakage["n_book_rows"] = int(len(bt))
except Exception as e:
    leakage["bt_audit_error"] = str(e)
try:
    leakage["score_vs_results_agreement"] = float(agree) if agree is not None else None
except Exception:
    leakage["score_vs_results_agreement"] = None
try:
    leakage["panel_counts"] = {str(k): int(v) for k, v in panel_counts.groupby("panel")["n"].sum().to_dict().items()}
except Exception as e:
    leakage["panel_counts_error"] = str(e)
try:
    _fb = fix_base.copy()
    _fb["date_str"] = _fb["slate_date_et"].astype(str).str.slice(0, 10)
    leakage["fix_base_train_n"] = int((_fb["date_str"] <= TRAIN_END).sum())
    leakage["fix_base_test_n"] = int((_fb["date_str"] >= TEST_START).sum())
    leakage["fix_base_n"] = int(len(_fb))
    leakage["fix_base_by_panel"] = {str(k): int(v) for k, v in _fb.groupby("panel").size().to_dict().items()}
except Exception as e:
    leakage["fix_base_error"] = str(e)
try:
    _agg = bs[bs["source"].isin(["pin", "sharp_cons"])].groupby(["sp", "event_id", "market"])["book_point"].agg(["first", "median"])
    _agg = _agg.dropna()
    leakage["panel_median_vs_earliest_share_within_0p51"] = float((( _agg["first"] - _agg["median"]).abs() <= 0.51).mean()) if len(_agg) else None
    leakage["panel_median_limitation"] = "main/near panel uses median sharp book_point over full pregame window (known only at tip); earliest-vs-median stability reported here, panel is a stratification not an entry-time signal"
except Exception as e:
    leakage["panel_stability_error"] = str(e)
leakage["sigma_train_only"] = f"sigmas fit on scores date_et <= {TRAIN_END} only (0130 fix vs 0082 full-period sigma)"
leakage["alignment"] = "merge_asof backward (book snapshot <= Kalshi snapshot), tolerance 90min; entry requires prev Kalshi tick < book snapshot and gap_to_book<=45min, gap_prev<=90min"
leakage["asks"] = "real Kalshi yes_ask/no_ask from quote_time_log staged ticks only; no translated_main_fair / synthetic zero-vig asks; spread<=0.05 valid_quote gate"
leakage["maker"] = "no maker ROI/EDGE claim made; taker ROI at real asks with exact ceil fee only, therefore FBQ-400 maker simulator not triggered"

def _find_row(rows, **kw):
    for r in rows:
        ok = True
        for k, v in kw.items():
            if k == "no_group":
                if "group_type" in r:
                    ok = False
                continue
            if r.get(k) != v:
                ok = False
        if ok:
            return r
    return None

def _gate(row):
    if row is None:
        return False
    try:
        return bool(int(row.get("n") or 0) >= 20 and int(row.get("n_dates") or 0) >= 3
                    and (row.get("roi_post") is not None) and float(row["roi_post"]) > 0
                    and row.get("ci_date") and row["ci_date"][0] is not None and float(row["ci_date"][0]) > 0
                    and row.get("ci_game") and row["ci_game"][0] is not None and float(row["ci_game"][0]) > 0)
    except Exception:
        return False

primary_row = _find_row(selected_results, source="pin", panel="main", side="follow", sample="test", no_group=1)
near_follow_row = _find_row(selected_results, source="pin", panel="near", side="follow", sample="test", no_group=1)
near_inverse_row = _find_row(selected_results, source="pin", panel="near", side="inverse", sample="test", no_group=1)
main_inverse_row = _find_row(selected_results, source="pin", panel="main", side="inverse", sample="test", no_group=1)

def _holm_for(vid):
    try:
        m = ledger_df[ledger_df["variant_id"] == vid]
        return float(m.iloc[0]["p_holm"]) if len(m) else None
    except Exception:
        return None

edge_primary = _gate(primary_row)
edge_near_follow = _gate(near_follow_row)
edge_near_inverse = _gate(near_inverse_row)

_n_tests = int(ledger_df["p_value"].notna().sum()) if len(ledger_df) else 0
_n_holm_sig = int((pd.to_numeric(ledger_df["p_holm"], errors="coerce") < 0.05).sum()) if len(ledger_df) else 0

results_core = {
    "study_id": STUDY_ID,
    "family": FAMILY,
    "seed": SEED,
    "focus_sport": "ALL",
    "cutoff_et": CUTOFF_ET,
    "train_end": TRAIN_END,
    "test_start": TEST_START,
    "sharp_books": SHARP_BOOKS,
    "soft_books": SOFT_BOOKS,
    "sources": SOURCES,
    "rule_sources": RULE_SOURCES,
    "near_by_sport": NEAR_BY_SPORT,
    "X_grid": X_GRID,
    "G_grid": G_GRID,
    "selected_threshold": {"X": float(X_sel), "G": float(G_sel), "note": sel_note},
    "staging_audit": audit,
    "sigmas_train_only_le_2026_12_07": sigmas,
    "leakage_checks": leakage,
    "guardrails": {
        "research_only_no_bets_no_apis": True,
        "no_protected_sqlite_dbs_opened": True,
        "et_slate_dates_used": True,
        "f3_coverage_gate_15dates_23klegs": bool(audit.get("f3_coverage", {}).get("f3_gate_15_dates_23k_legs")),
        "no_synthetic_ask_roi": "taker ROI only at real Kalshi asks (yes_ask/no_ask), spread<=0.05, exact ceil(0.07*C*p*(1-p)) fee; translated_main_fair never used",
        "no_maker_claim": True,
        "max_date": CUTOFF_ET,
    },
    "multiple_testing": {
        "n_variants_total_in_ledger": int(len(ledger_df)),
        "n_variants_with_pvalue": _n_tests,
        "n_holm_significant_lt_0p05": _n_holm_sig,
        "correction": "Holm and BH over all ledger p_values (full ledger; primary gate also requires both cluster CIs >0)",
    },
    "primary_oos_pin_main_follow_test": primary_row,
    "primary_p_holm": _holm_for("SEL_pin_main_follow_test") if primary_row else None,
    "near_follow_oos_pin_near_follow_test": near_follow_row,
    "near_inverse_oos_pin_near_inverse_test": near_inverse_row,
    "main_inverse_oos_pin_main_inverse_test": main_inverse_row,
    "EDGE_primary_taker": bool(edge_primary),
    "EDGE_near_follow_taker": bool(edge_near_follow),
    "EDGE_near_inverse_taker": bool(edge_near_inverse),
    "EDGE_any": bool(edge_primary or edge_near_follow or edge_near_inverse),
    "edge_gate": "n>=20 and n_dates>=3 and roi_post_fee>0 and date-cluster CI lo>0 and game-cluster CI lo>0 (primary pre-registered taker rule at train-selected X,G)",
    "calibration_summary": cal_summary_rows,
    "model_oos": model_rows,
    "leadlag_summary": ll_summary_rows,
    "var_summary": var_rows,
    "event_study_summary": event_rows,
    "selected_rule_summary": selected_results,
    "oos_preds_n": int(len(_oos)),
    "elapsed_s": float(time.time() - T0),
}
with open(OUT_DIR / "results_core.json", "w") as fh:
    json.dump(sanitize(results_core), fh, indent=1)
log("SECTION9 done", "ledger", len(ledger_df), "holm_sig", _n_holm_sig,
    "EDGE_primary", edge_primary, "EDGE_near_follow", edge_near_follow,
    "EDGE_near_inverse", edge_near_inverse, "elapsed_s", round(float(time.time() - T0), 1))
print(json.dumps({"study_id": STUDY_ID, "n_ledger": int(len(ledger_df)), "n_holm_sig": _n_holm_sig,
                  "EDGE_primary": bool(edge_primary), "EDGE_near_follow": bool(edge_near_follow),
                  "EDGE_near_inverse": bool(edge_near_inverse),
                  "primary": primary_row, "near_follow": near_follow_row,
                  "near_inverse": near_inverse_row}, default=str)[:4000], flush=True)

