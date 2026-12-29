#!/usr/bin/env python3
"""FBQ-847: Child of W3-D27: Pinnacle/Circa game-line moves as a lead signal for
stale Kalshi game/spread/total asks.

Research only. Read-only shared inputs; writes only inside research/freebuff_runs/.
No SQLite opened/written, no bets/RFQs/trading APIs, no live records/daemons touched,
no secrets printed, no git commit/push.

Data (read-only, verified row counts/cols in audit):
  research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet (3,028,906 rows)
  research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet (1,515,041 rows)
  research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet (5,442,994 rows; no pinnacle)
  research/forward_tracker/results.jsonl (31,540 lines; 31,141 finalized)
  nba_games/nhl_games/nfl_games + nba_box_player_games/nhl_box_player_games
  research/model_continuous/quote_time_log/log/*.parquet (F3 coverage audit + NCAAB names)

Fixed split: Dec-2026 Kalshi train ET slate_date 2026-12-03..2026-12-12;
test 2026-12-13..2026-12-26 (expanding by ET date), zero game overlap; no Nov 28-29 fitting.
Prior-season Pinnacle/Circa game-line snapshots are absent from the local derived data
(sharp_event_odds has no pinnacle and no main h2h/spreads/totals; odds_hist.db has only
prop_lines), so prior-season F1/F2 folds are N/A and labelled as a limitation.

CoS-064 guardrails:
  (1) zero translated_main_fair (fair==ask) zero-vig synthetic rows; real Kalshi asks only,
      spread <= 0.05, exact taker fee ceil(0.07*C*P*(1-P)*100)/100 per order;
  (2) all timestamps converted to America/New_York ET slate_date before joins; Nov 28-29
      excluded; full multi-date quote_time_log + results.jsonl Dec-2026 F3 coverage audited;
  (3) no maker-ROI claim is made (no maker_fill_simulator.py / fbq404 shadow_sim present);
      taker real-ask ROI only.
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import duckdb
from scipy import stats
from scipy.special import expit

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-847"
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
B19 = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data"
WORK = HERE / "fbq847_work"
WORK.mkdir(parents=True, exist_ok=True)
STEM = "fbq847_env_pinnacle_circa_to_kalshi_lead_lag_game_lines"
OUT_MD = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
OUT_PREDS = HERE / (STEM + "_preds.csv")
SCRIPT = HERE / (STEM + ".py")
QTL_GLOB = ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet"
RESULTS_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
MASTER_MD = HERE / "MASTER_FINDINGS.md"

SEED = 20261227
B_BOOT = 4000
B_PLACEBO = 2000
FEE_MULT = 0.07
SPREAD_MAX = 0.05
CUTOFF_ET = "2026-12-26"
TRAIN_END = "2026-12-12"
TEST_START = "2026-12-13"
BAD_MMDD = ("11-28", "11-29")
MIN_EDGE_N = 50
MIN_EDGE_DATES = 15
MIN_TRAIN_N = 10
MIN_TRAIN_DATES = 4
X_GRID = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0]
LAG_GRID = [0.0, 0.01]
SOURCES = ["pin", "circa", "cons"]
SPORT_GROUPS = ["ALL", "NBA", "NHL", "NFL", "NCAAB"]
MARKET_GROUPS = ["ALL", "moneyline", "spread", "total"]
MTT_BUCKETS = ["0-60", "60-180", "180-360", "360+"]
SERIES = ("'KXNBAGAME','KXNBASPREAD','KXNBATOTAL','KXNCAAMBGAME','KXNCAAMBSPREAD',"
          "'KXNCAAMBTOTAL','KXNFLGAME','KXNFLSPREAD','KXNFLTOTAL','KXNHLGAME',"
          "'KXNHLSPREAD','KXNHLTOTAL'")


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


def safe(x, nd=6):
    try:
        v = float(x)
    except Exception:
        return None
    if not math.isfinite(v):
        return None
    return round(v, nd)


def san(o):
    if isinstance(o, dict):
        return {str(k): san(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [san(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return safe(o, 8)
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    if isinstance(o, np.ndarray):
        return [san(v) for v in o.tolist()]
    return o


def fmt(x, nd=4):
    v = safe(x, nd)
    return "n/a" if v is None else f"{v:.{nd}f}"


# ---------------------------------------------------------------------------
# fees, loss, stats helpers
# ---------------------------------------------------------------------------
def fee_one(ask):
    a = np.asarray(ask, dtype=float)
    return np.ceil(FEE_MULT * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


def fee_dollar(ask):
    """Exact Kalshi taker fee for flat-$1 order: contracts=1/ask, fee=ceil(rate*C*P*(1-P)*100)/100."""
    a = np.asarray(ask, dtype=float)
    c = 1.0 / a
    return np.ceil(FEE_MULT * c * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


def roi_components(ask, hit, stake="dollar"):
    a = np.asarray(ask, dtype=float)
    y = np.asarray(hit, dtype=float)
    if stake == "dollar":
        c = 1.0 / a
        fee = fee_dollar(a)
        cap_pre = c * a
        prof_pre = c * (y - a)
        prof_post = prof_pre - fee
        cap_post = cap_pre + fee
    else:
        fee = fee_one(a)
        cap_pre = a.copy()
        prof_pre = y - a
        prof_post = prof_pre - fee
        cap_post = cap_pre + fee
    return prof_pre, cap_pre, prof_post, cap_post


def roi_post(ask, hit, stake="dollar"):
    _, _, pp, cp = roi_components(ask, hit, stake)
    return float(pp.sum() / cp.sum()) if cp.sum() > 0 else float("nan")


def loss_vec(p, y, kind):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    if kind == "brier":
        return (p - y) ** 2
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def cluster_t_p(d, clusters):
    d = np.asarray(d, dtype=float)
    if len(d) < 2:
        return {"mean": float(np.mean(d)) if len(d) else None, "t": None, "p": None, "n_clusters": 0}
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    C = len(uniq)
    mean = float(np.mean(d))
    if C < 2:
        return {"mean": mean, "t": None, "p": None, "n_clusters": C}
    sums = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    T = sums - cnts * mean
    var = float(np.sum(T ** 2) * (C / (C - 1.0)) / (len(d) ** 2))
    if not math.isfinite(var) or var <= 0:
        return {"mean": mean, "t": 0.0, "p": 1.0, "n_clusters": C}
    se = math.sqrt(var)
    t = mean / se
    p = float(2.0 * stats.t.sf(abs(t), df=max(C - 1, 1)))
    return {"mean": mean, "t": float(t), "p": p, "n_clusters": C}


def cluster_boot_ratio(prof, cap, clusters, B=B_BOOT, seed=SEED):
    prof = np.asarray(prof, float)
    cap = np.asarray(cap, float)
    if len(prof) < 2:
        return None, None, None
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    C = len(uniq)
    if C < 2:
        return None, None, None
    num = np.bincount(codes, weights=prof, minlength=C)
    den = np.bincount(codes, weights=cap, minlength=C)
    rng = np.random.default_rng(seed)
    stats_b = np.empty(B, dtype=float)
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
        return None, None, None
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    p_le0 = float((np.sum(stats_b <= 0) + 1) / (len(stats_b) + 1))
    return float(lo), float(hi), p_le0


def cluster_boot_mean(d, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(d, float)
    if len(d) < 2:
        return None, None
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    C = len(uniq)
    if C < 2:
        return None, None
    sums = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    stats_b = np.empty(B, dtype=float)
    chunk = max(1, min(B, int(2e7 / max(C, 1))))
    pos = 0
    while pos < B:
        m = min(chunk, B - pos)
        idx = rng.integers(0, C, size=(m, C))
        den = cnts[idx].sum(axis=1)
        num = sums[idx].sum(axis=1)
        stats_b[pos:pos + m] = np.where(den > 0, num / den, np.nan)
        pos += m
    stats_b = stats_b[np.isfinite(stats_b)]
    if len(stats_b) == 0:
        return None, None
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    return float(lo), float(hi)


def delta_stats(d, games, dates, boot=True, B=3000, seed=SEED):
    d = np.asarray(d, float)
    td = cluster_t_p(d, dates)
    tg = cluster_t_p(d, games)
    out = {
        "n": int(len(d)),
        "mean_delta": td["mean"],
        "t_date": td["t"], "p_date": td["p"], "n_date_clusters": td["n_clusters"],
        "t_game": tg["t"], "p_game": tg["p"], "n_game_clusters": tg["n_clusters"],
    }
    ps = [x for x in (td["p"], tg["p"]) if x is not None]
    out["p_used"] = float(max(ps)) if ps else None
    if boot:
        lo, hi = cluster_boot_mean(d, dates, B=B, seed=seed)
        out["ci_date_lo"], out["ci_date_hi"] = lo, hi
        lo, hi = cluster_boot_mean(d, games, B=B, seed=seed + 1)
        out["ci_game_lo"], out["ci_game_hi"] = lo, hi
    return out


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
    p = np.where(np.isfinite(p), np.clip(p, 0.0, 1.0), 1.0)
    m = len(p)
    if m == 0:
        return p, p
    order = np.argsort(p)
    ranked = p[order]
    q_sorted = ranked * m / (np.arange(m) + 1.0)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q_sorted = np.clip(q_sorted, 0.0, 1.0)
    holm_sorted = np.maximum.accumulate((m - np.arange(m)) * ranked)
    holm_sorted = np.clip(holm_sorted, 0.0, 1.0)
    q = np.empty(m)
    h = np.empty(m)
    q[order] = q_sorted
    h[order] = holm_sorted
    return q, h


def fit_logit(X, y, l2=1e-6, maxiter=200):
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


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-5, 1 - 1e-5)
    return np.log(p / (1 - p))


# ---------------------------------------------------------------------------
# parsing / matching helpers
# ---------------------------------------------------------------------------
MONTHS = {m: i for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
EV_RE = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})(\d{4})?([A-Z0-9]+)$")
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
ALIAS = {"NBA": {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"},
         "NHL": {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"},
         "NFL": {"JAX": "JAC", "WSH": "WAS", "LA": "LAR"}}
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
# games/box team code -> Kalshi code (within sport tables)
GAMES2KALSHI = {
    "NBA": {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"},
    "NHL": {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"},
    "NFL": {"JAX": "JAC", "LA": "LAR", "WSH": "WAS"},
}


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


FULL2CODE = {"nba": {norm_name(k): v for k, v in NBA_FULL.items()},
             "nfl": {norm_name(k): v for k, v in NFL_FULL.items()},
             "nhl": {norm_name(k): v for k, v in NHL_FULL.items()}}


def et_date_from_utc(s):
    return pd.to_datetime(s, utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")


def ts_ns(x):
    return pd.to_datetime(x, utc=True, errors="coerce").astype("datetime64[ns, UTC]").astype("int64")


def kcode(sport, c):
    c = str(c).strip().upper()
    return ALIAS.get(sport, {}).get(c, c)


def games_code(sport, k):
    k = str(k).strip().upper()
    for g, kk in GAMES2KALSHI.get(sport, {}).items():
        if kk == k:
            return g
    return k


def parse_event(ev):
    m = EV_RE.match(str(ev))
    if not m:
        return None, None
    yy, mon, dd, hhmm, teams = m.groups()
    if mon not in MONTHS:
        return None, None
    return f"{2000 + int(yy):04d}-{MONTHS[mon]:02d}-{int(dd):02d}", teams


def series_sport(series):
    s = str(series or "")
    for pre, sp in (("KXNCAAMB", "NCAAB"), ("KXNCAAF", "NCAAF"), ("KXNBA", "NBA"),
                    ("KXNHL", "NHL"), ("KXNFL", "NFL"), ("KXMLB", "MLB")):
        if s.startswith(pre):
            return sp
    return None


def market_kind(series):
    s = str(series or "").replace("PROT", "")
    if s.endswith("SPREAD"):
        return "spread"
    if s.endswith("TOTAL"):
        return "total"
    if s.endswith("GAME"):
        return "moneyline"
    return "prop"


def split_teams(teams, sport):
    codes = PRO_TEAMS.get(sport)
    if not teams or not codes:
        return None, None
    for k in range(2, len(teams) - 1):
        a, b = teams[:k], teams[k:]
        if a in codes and b in codes:
            return a, b
    return None, None


def parse_ticker(t):
    p = str(t).split("-")
    if len(p) < 2 or not p[0].startswith("KX"):
        return None
    series, ev = p[0], p[1]
    d, teams = parse_event(ev)
    sport = series_sport(series)
    kind = market_kind(series)
    out = {"series": series, "sport": sport, "kind": kind, "ev": ev, "date": d,
           "teams": teams, "sel_team": None, "thr": None}
    rest = p[2:]
    if not rest:
        return out
    if kind == "total":
        m = re.match(r"^(\d+)$", rest[0])
        if m:
            out["thr"] = float(m.group(1))
    elif kind == "spread":
        m = re.match(r"^([A-Z]+?)(\d+)$", rest[0])
        if m:
            out["sel_team"], out["thr"] = m.group(1), float(m.group(2))
    elif kind == "moneyline":
        if re.match(r"^[A-Z]+$", rest[0]):
            out["sel_team"] = rest[0]
    return out


def name_score(kname, bname):
    kn = norm_name(kname)
    bn = norm_name(bname)
    if not kn or not bn:
        return 0
    ktoks = kn.split()
    btoks = bn.split()
    if bn.startswith(kn) or kn == btoks[0]:
        return 100
    if kn in bn:
        return 90
    if set(ktoks) & set(btoks):
        return 80
    if kn[0] == bn[0] and len(ktoks) == 1 and btoks[0].startswith(kn[:4]):
        return 60
    return 0


def mtt_bucket(m):
    if m < 60:
        return "0-60"
    if m < 180:
        return "60-180"
    if m < 360:
        return "180-360"
    return "360+"


# ---------------------------------------------------------------------------
# 1. Input audit (read-only)
# ---------------------------------------------------------------------------
log("auditing shared inputs (read-only)")
con = duckdb.connect()
con.execute("SET memory_limit='400MB'; SET threads=1;")

def pq_info(name):
    p = str(B19 / name)
    pf = duckdb.from_parquet(p)
    cols = con.execute(f"describe select * from read_parquet('{p}')").fetchdf()["column_name"].tolist()
    n = int(con.execute(f"select count(*) from read_parquet('{p}')").fetchone()[0])
    return n, cols


audit_inputs = {}
for fn in ["kalshi_pregame_snapshots.parquet", "book_game_snapshots_dec.parquet",
           "sharp_event_odds.parquet", "nba_games.parquet", "nhl_games.parquet",
           "nfl_games.parquet", "nba_box_player_games.parquet", "nhl_box_player_games.parquet"]:
    n, cols = pq_info(fn)
    audit_inputs[fn.replace(".parquet", "") + "_rows"] = n
    audit_inputs[fn.replace(".parquet", "") + "_cols"] = cols

audit_inputs["sharp_event_odds_pinnacle_rows"] = int(con.execute(
    f"select count(*) from read_parquet('{B19}/sharp_event_odds.parquet') where lower(bookmaker)='pinnacle'"
).fetchone()[0])
audit_inputs["book_pinnacle_rows"] = int(con.execute(
    f"select count(*) from read_parquet('{B19}/book_game_snapshots_dec.parquet') where lower(bookmaker)='pinnacle'"
).fetchone()[0])
audit_inputs["book_circasports_rows"] = int(con.execute(
    f"select count(*) from read_parquet('{B19}/book_game_snapshots_dec.parquet') where lower(bookmaker)='circasports'"
).fetchone()[0])
audit_inputs["book_game_snapshots_pinnacle_circa_rows"] = int(con.execute(
    f"select count(*) from read_parquet('{B19}/book_game_snapshots_dec.parquet') "
    f"where lower(bookmaker) in ('pinnacle','circasports')").fetchone()[0])

results = {}
n_results_lines = 0
with open(RESULTS_PATH) as fh:
    for line in fh:
        line = line.strip()
        if not line:
            continue
        n_results_lines += 1
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get("status") == "finalized" and d.get("result") in ("yes", "no"):
            results[d["ticker"]] = 1 if d["result"] == "yes" else 0
audit_inputs["results_jsonl_lines"] = n_results_lines
audit_inputs["results_jsonl_finalized_tickers"] = len(results)
audit_inputs["results_jsonl_cols"] = ["ticker", "result", "status", "settled", "fetched_at"]

# F3 guardrail coverage audit: quote_time_log pregame Dec-2026 + results.jsonl
qtl_stats = con.execute(f"""
  SELECT count(*) rows, count(distinct ticker) tks,
         count(distinct strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) et_dates,
         min(strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) d_min,
         max(strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) d_max,
         count(distinct snapshot_id) snaps
  FROM read_parquet('{QTL_GLOB}')
  WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
    AND snapshot_id >= '20261203' AND snapshot_id < '20261227'
""").fetchdf().iloc[0]
qtl_tickers = con.execute(f"""
  SELECT DISTINCT ticker FROM read_parquet('{QTL_GLOB}')
  WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
    AND snapshot_id >= '20261203' AND snapshot_id < '20261227'
""").fetchdf()["ticker"].tolist()
qtl_dates = con.execute(f"""
  SELECT DISTINCT strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') d
  FROM read_parquet('{QTL_GLOB}')
  WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
    AND snapshot_id >= '20261203' AND snapshot_id < '20261227'
""").fetchdf()["d"].dropna().tolist()

joined_tickers = set(qtl_tickers) & set(results.keys())
joined_dates = set()
for t in joined_tickers:
    p = t.split("-")
    if len(p) > 1 and p[1].startswith("26DEC"):
        try:
            joined_dates.add(datetime.strptime(p[1][:7], "%y%b%d").date().isoformat())
        except Exception:
            pass
f3_cov = {
    "quote_time_log_rows_pregame_valid": int(qtl_stats["rows"]),
    "quote_time_log_tickers": int(qtl_stats["tks"]),
    "quote_time_log_et_dates": int(qtl_stats["et_dates"]),
    "quote_time_log_date_min": str(qtl_stats["d_min"]),
    "quote_time_log_date_max": str(qtl_stats["d_max"]),
    "quote_time_log_snapshots": int(qtl_stats["snaps"]),
    "joined_results_tickers": int(len(joined_tickers)),
    "joined_results_et_dates": int(len(joined_dates)),
    "joined_date_min": min(joined_dates) if joined_dates else None,
    "joined_date_max": max(joined_dates) if joined_dates else None,
    "gate_min_dates": MIN_EDGE_DATES,
    "gate_min_legs": 23000,
    "gate_pass": bool(len(joined_tickers) >= 23000 and len(joined_dates) >= MIN_EDGE_DATES),
}
log("F3 coverage:", {k: f3_cov[k] for k in ("quote_time_log_tickers", "quote_time_log_et_dates",
                                             "joined_results_tickers", "joined_results_et_dates", "gate_pass")})

# ---------------------------------------------------------------------------
# 2. Kalshi game-line event metadata + NCAAB names from qtl
# ---------------------------------------------------------------------------
log("building Kalshi game-line ticker metadata")
tick = con.execute(f"""
  SELECT DISTINCT sport, series, ticker
  FROM read_parquet('{B19}/kalshi_pregame_snapshots.parquet')
  WHERE series IN ({SERIES}) AND pregame = true AND minutes_to_tip > 0
    AND game_start_utc < '2026-12-27T05:00:00+00:00'
""").fetchdf()
meta = pd.DataFrame([parse_ticker(t) for t in tick.ticker])
meta["ticker"] = tick.ticker.values
meta = meta[meta.sport.notna()].copy()
kt = con.execute(f"""
  SELECT ticker, any_value(game_start_utc) start
  FROM read_parquet('{B19}/kalshi_pregame_snapshots.parquet')
  WHERE series IN ({SERIES}) GROUP BY 1
""").fetchdf()
kt["start_ns"] = ts_ns(kt["start"])
kt["slate"] = et_date_from_utc(kt["start"])
kt["start_ns"] = pd.to_numeric(kt["start_ns"], errors="coerce")
meta = meta.merge(kt[["ticker", "start_ns", "slate"]], on="ticker", how="left")
meta = meta[meta.slate.notna() & (meta.slate <= CUTOFF_ET)].copy()
bad_rows = meta.slate.str.slice(5).isin(BAD_MMDD)
meta = meta[~bad_rows].copy()
log("Kalshi game-line tickers:", len(meta), meta.groupby("series").size().to_dict())

log("reading NCAAB game team names from quote_time_log")
ncb = con.execute(f"""
  SELECT ticker, any_value(yes_sub_title) tname
  FROM read_parquet('{QTL_GLOB}')
  WHERE series = 'KXNCAAMBGAME' AND side = 'yes' GROUP BY 1
""").fetchdf()
ncb["code"] = ncb.ticker.str.rsplit("-", n=1).str[1]
ncb["ev"] = ncb.ticker.str.split("-").str[1]
ev_teams = ncb.groupby("ev").apply(lambda g: dict(zip(g.code, g.tname))).to_dict()
log("NCAAB events with qtl names:", len(ev_teams))

ev_meta = meta.drop_duplicates(["sport", "ev"])[["sport", "ev", "slate", "start_ns"]].copy()
sel_codes = meta[meta.kind.isin(["moneyline", "spread"]) & meta.sel_team.notna()]
code_sets = sel_codes.groupby(["sport", "ev"])["sel_team"].apply(lambda s: tuple(sorted(set(str(x) for x in s))))
ev_meta["codes"] = [code_sets.get((r.sport, r.ev)) or split_teams(parse_event(r.ev)[1], r.sport)
                    for r in ev_meta.itertuples(index=False)]

# ---------------------------------------------------------------------------
# 3. Book metadata, two-way de-vig fair probabilities (Pinnacle + Circa)
# ---------------------------------------------------------------------------
log("building book event metadata and de-vig fair probabilities")
bm = con.execute(f"""
  SELECT sport, event_id, any_value(commence_time) commence_time,
         any_value(home_team) home_team, any_value(away_team) away_team,
         count(distinct snapshot_ts) snaps, min(snapshot_ts) mn, max(snapshot_ts) mx
  FROM read_parquet('{B19}/book_game_snapshots_dec.parquet')
  WHERE lower(bookmaker) IN ('pinnacle','circasports')
  GROUP BY sport, event_id
""").fetchdf()
bm["comm"] = pd.to_datetime(bm.commence_time, utc=True, errors="coerce")
bm["et_date"] = et_date_from_utc(bm.commence_time)
bm = bm[bm.et_date.notna() & (bm.et_date <= CUTOFF_ET)].copy()
bm["comm_ns"] = ts_ns(bm.comm)
bm["away_n"] = bm.away_team.map(norm_name)
bm["home_n"] = bm.home_team.map(norm_name)
bm["code_a"] = [FULL2CODE.get(sp, {}).get(nm) for sp, nm in zip(bm.sport, bm.away_n)]
bm["code_h"] = [FULL2CODE.get(sp, {}).get(nm) for sp, nm in zip(bm.sport, bm.home_n)]
bm["codes"] = [frozenset([a, h]) if a and h else None for a, h in zip(bm.code_a, bm.code_h)]
log("book events <=cutoff:", len(bm), bm.groupby("sport").size().to_dict())

bg = con.execute(f"""
  SELECT sport, event_id, snapshot_ts, lower(bookmaker) bookmaker, market, outcome, point, price
  FROM read_parquet('{B19}/book_game_snapshots_dec.parquet')
  WHERE lower(bookmaker) IN ('pinnacle','circasports')
    AND market IN ('h2h','spreads','totals')
""").fetchdf()
bg["price"] = pd.to_numeric(bg.price, errors="coerce")
bg["imp"] = np.where(bg.price > 0, 100.0 / (bg.price + 100.0),
                     np.where(bg.price < 0, (-bg.price) / (-bg.price + 100.0), np.nan))
bg["snap_ns"] = ts_ns(bg.snapshot_ts)
bg["point"] = pd.to_numeric(bg.point, errors="coerce").fillna(-9999.0).round(2)
# Two-way de-vig groups by event/snapshot/book/market (NOT by point: spreads have opposite signed points)
grp_cols = ["event_id", "snapshot_ts", "bookmaker", "market"]
bg["n"] = bg.groupby(grp_cols)["imp"].transform("count")
bg["nu"] = bg.groupby(grp_cols)["outcome"].transform("nunique")
bg["s"] = bg.groupby(grp_cols)["imp"].transform("sum")
bg = bg[(bg.n == 2) & (bg.nu == 2) & bg.imp.notna() & (bg.imp > 0)].copy()
bg["fair"] = bg.imp / bg.s
log("book de-vig fair outcome rows:", len(bg), bg.groupby("bookmaker").size().to_dict())

ceil = bg[bg.bookmaker == "circasports"][
    ["event_id", "snap_ns", "market", "outcome", "point", "fair"]
].rename(columns={"fair": "fair_circa"})
pin = bg[bg.bookmaker == "pinnacle"][
    ["event_id", "snap_ns", "market", "outcome", "point", "fair"]
].rename(columns={"fair": "fair_pin"})
fair = pin.merge(ceil, on=["event_id", "snap_ns", "market", "outcome", "point"], how="outer")
fair["fair_cons"] = fair[["fair_pin", "fair_circa"]].mean(axis=1, skipna=True)
fair = fair.drop_duplicates(["event_id", "snap_ns", "market", "outcome", "point"]).reset_index(drop=True)
log("fair table:", len(fair), "pin", int(fair.fair_pin.notna().sum()),
    "circa", int(fair.fair_circa.notna().sum()))

# ---------------------------------------------------------------------------
# 4. Event matching Kalshi -> book (team + ET date + time)
# ---------------------------------------------------------------------------
log("matching Kalshi game events to book events")
matches = {}
match_counts = {}
for sp in ["NBA", "NFL", "NHL"]:
    bb = bm[bm.sport == sp.lower()]
    lut = {}
    for r in bb.itertuples(index=False):
        if r.codes is not None:
            lut[(r.et_date, frozenset(r.codes))] = r
    em = ev_meta[ev_meta.sport == sp]
    cnt = 0
    for r in em.itertuples(index=False):
        if r.codes is None or len(r.codes) != 2 or pd.isna(r.start_ns):
            continue
        tr = lut.get((r.slate, frozenset(r.codes)))
        if tr is None:
            continue
        dt = abs(r.start_ns - int(tr.comm_ns)) / 60e9
        if dt <= 60:
            c2f = {tr.code_a: tr.away_team, tr.code_h: tr.home_team}
            matches[(sp, r.ev)] = {"event_id": tr.event_id, "c2f": c2f,
                                   "dt_min": float(dt), "score": 200.0,
                                   "comm_ns": int(tr.comm_ns)}
            cnt += 1
    match_counts[sp] = {"kalshi_events": int(len(em)), "matched_events": cnt}

bb = bm[bm.sport == "ncaab"].copy()
em = ev_meta[ev_meta.sport == "NCAAB"]
cnt = 0
amb = 0
for r in em.itertuples(index=False):
    if pd.isna(r.start_ns):
        continue
    d = ev_teams.get(r.ev)
    if not d or len(d) < 2:
        continue
    keys = list(d.keys())
    kn = [d[k] for k in keys]
    cand = bb[bb.et_date == r.slate]
    cand = cand[(cand.comm_ns - r.start_ns).abs() / 60e9 <= 60]
    if len(cand) == 0:
        continue
    best = None
    for tr in cand.itertuples(index=False):
        s1 = name_score(kn[0], tr.away_team) + name_score(kn[1], tr.home_team)
        s2 = name_score(kn[0], tr.home_team) + name_score(kn[1], tr.away_team)
        sc = max(s1, s2)
        if sc >= 100:
            dt_ns = abs(int(tr.comm_ns) - int(r.start_ns))
            if best is None or sc > best[0] or (sc == best[0] and dt_ns < best[1]):
                best = (sc, dt_ns, tr, s1, s2)
    if best is None:
        continue
    sc, _, tr, s1, s2 = best
    if s1 == s2:
        amb += 1
        continue
    if s1 >= s2:
        c2f = {keys[0]: tr.away_team, keys[1]: tr.home_team}
    else:
        c2f = {keys[0]: tr.home_team, keys[1]: tr.away_team}
    matches[("NCAAB", r.ev)] = {"event_id": tr.event_id, "c2f": c2f,
                                "dt_min": abs(int(tr.comm_ns) - int(r.start_ns)) / 60e9,
                                "score": float(sc), "comm_ns": int(tr.comm_ns)}
    cnt += 1
match_counts["NCAAB"] = {"kalshi_events": int(len(em)), "matched_events": cnt, "ambiguous": amb}
ev_meta["book_eid"] = [matches.get((r.sport, r.ev), {}).get("event_id")
                       for r in ev_meta.itertuples(index=False)]
match_counts["ALL"] = {
    "kalshi_events": int(len(ev_meta)),
    "matched_events": int(ev_meta.book_eid.nunique()),
    "matched_row_fraction": float(ev_meta.book_eid.notna().mean()),
}
log("event matching:", match_counts)

meta["book_eid"] = [matches.get((r.sport, r.ev), {}).get("event_id") for r in meta.itertuples(index=False)]
meta["c2f"] = [matches.get((r.sport, r.ev), {}).get("c2f") for r in meta.itertuples(index=False)]
meta = meta[meta.book_eid.notna()].copy()
meta["sel_team"] = meta["sel_team"].fillna("") if "sel_team" in meta.columns else None
# re-attach sel_team survived from parse_ticker; keep as object
meta = meta.reset_index(drop=True)


def book_key(r):
    try:
        if r.kind == "moneyline" and isinstance(r.c2f, dict):
            return ("h2h", r.c2f.get(r.sel_team), -9999.0)
        if r.kind == "spread" and r.thr is not None and r.sel_team and isinstance(r.c2f, dict):
            return ("spreads", r.c2f.get(r.sel_team), round(-(float(r.thr) - 0.5), 2))
        if r.kind == "total" and r.thr is not None:
            return ("totals", "Over", round(float(r.thr) - 0.5, 2))
    except Exception:
        return None
    return None


meta["bkey"] = [book_key(r) for r in meta.itertuples(index=False)]
meta["bmkt"] = [k[0] if k else None for k in meta.bkey]
meta["bout"] = [k[1] if k else None for k in meta.bkey]
meta["bpt"] = [k[2] if k else None for k in meta.bkey]
fair_keys = set(map(tuple, fair[["event_id", "market", "outcome", "point"]].itertuples(index=False, name=None)))
has_book = []
for r in meta.itertuples(index=False):
    if isinstance(r.bkey, tuple):
        has_book.append((r.book_eid, r.bkey[0], r.bkey[1], round(float(r.bkey[2]), 2)) in fair_keys)
    else:
        has_book.append(False)
meta["has_book"] = has_book
match_counts["tickers_matched_to_book_event"] = int(len(meta))
match_counts["tickers_with_exact_book_selection"] = int(meta.has_book.sum())
match_counts["ticker_exact_selection_fraction"] = float(meta.has_book.mean())
log("tickers matched", len(meta), "exact book selection", int(meta.has_book.sum()),
    meta[meta.has_book].groupby(["sport", "kind"]).size().to_dict())

# ---------------------------------------------------------------------------
# 5. Kalshi paired quotes, outcomes, side rows
# ---------------------------------------------------------------------------
log("loading Kalshi quotes for tickers with exact book selection")
tks = meta.loc[meta.has_book, "ticker"].tolist()
con.register("tks_df", pd.DataFrame({"ticker": tks}))
kq = con.execute(f"""
  SELECT k.snapshot_id, k.ticker, k.side, k.bid, k.ask, k.minutes_to_tip, k.game_start_utc
  FROM read_parquet('{B19}/kalshi_pregame_snapshots.parquet') k
  JOIN tks_df t ON k.ticker = t.ticker
  WHERE k.pregame = true AND k.minutes_to_tip > 0
    AND k.game_start_utc < '2026-12-27T05:00:00+00:00'
""").fetchdf()
kq = kq.drop_duplicates(["snapshot_id", "ticker", "side"])
yes = kq[kq.side == "yes"][["snapshot_id", "ticker", "bid", "ask"]].rename(
    columns={"bid": "yes_bid", "ask": "yes_ask"})
no = kq[kq.side == "no"][["snapshot_id", "ticker", "bid", "ask"]].rename(
    columns={"bid": "no_bid", "ask": "no_ask"})
w = yes.merge(no, on=["snapshot_id", "ticker"], how="inner")
w["snap_ns"] = pd.to_datetime(w.snapshot_id, format="%Y%m%dT%H%MZ", utc=True, errors="coerce"
                              ).astype("datetime64[ns, UTC]").astype("int64")
w = w.join(meta.set_index("ticker")[["book_eid", "sport", "kind", "series", "ev", "slate",
                                     "bkey", "bmkt", "bout", "bpt", "sel_team", "c2f", "thr"]],
           on="ticker")
w["sp_yes"] = (w.yes_ask - w.yes_bid).round(4)
w["sp_no"] = (w.no_ask - w.no_bid).round(4)
w = w[(w.snap_ns.notna()) & (w.slate.notna())].copy()
audit_inputs["kalshi_paired_rows_matched_tickers"] = int(len(w))
audit_inputs["kalshi_paired_tickers"] = int(w.ticker.nunique())

# outcomes: results.jsonl + pro score tables
ALIAS_PRO = ALIAS
scores = {}


def add_scores(sp, d, h, a, hs, as_):
    if pd.isna(hs) or pd.isna(as_):
        return
    h2, a2 = kcode(sp, h), kcode(sp, a)
    scores[(sp, str(d)[:10], frozenset([h2, a2]))] = {h2: float(hs), a2: float(as_)}


g = pd.read_parquet(B19 / "nba_games.parquet", columns=["date", "away", "home", "away_score", "home_score"])
for r in g.itertuples(index=False):
    add_scores("NBA", r.date, r.home, r.away, r.home_score, r.away_score)
g = pd.read_parquet(B19 / "nhl_games.parquet", columns=["date", "start_utc", "away", "home", "away_score", "home_score"])
ed = et_date_from_utc(g.start_utc)
g["d_et"] = ed.where(ed.notna(), g.date.astype(str).str[:10])
for r in g.itertuples(index=False):
    add_scores("NHL", r.d_et, r.home, r.away, r.home_score, r.away_score)
g = pd.read_parquet(B19 / "nfl_games.parquet", columns=["gameday", "away_team", "home_team", "away_score", "home_score"])
for r in g.itertuples(index=False):
    add_scores("NFL", str(r.gameday)[:10], r.home_team, r.away_team, r.home_score, r.away_score)


def grade_ticker(r):
    t = r.ticker
    if t in results:
        return int(results[t]), "results"
    if r.sport not in ("NBA", "NHL", "NFL"):
        return None, None
    codes = list(r.c2f.keys()) if isinstance(r.c2f, dict) else None
    if not codes or len(codes) != 2:
        return None, None
    s = scores.get((r.sport, str(r.slate)[:10], frozenset(codes)))
    if s is None:
        return None, None
    if r.kind == "total":
        if r.thr is not None and not pd.isna(r.thr):
            return int(sum(s.values()) >= float(r.thr)), "score"
    else:
        sel = r.sel_team
        if sel in s:
            ts = s[sel]
            oth = [v for k2, v in s.items() if k2 != sel][0]
            if r.kind == "moneyline":
                return int(ts > oth), "score"
            if r.kind == "spread" and r.thr is not None:
                return int(ts - oth >= float(r.thr)), "score"
    return None, None


meta[["y_yes", "grade_src"]] = [grade_ticker(r) for r in meta.itertuples(index=False)]
log("graded matched tickers:", int(meta.y_yes.notna().sum()), "of", len(meta))
meta.to_pickle(WORK / "_meta_tmp.pkl")
w.to_pickle(WORK / "_w_tmp.pkl")
fair.to_pickle(WORK / "_fair_tmp.pkl")

# side rows: real asks, spread<=0.05, settled
use = meta[meta.y_yes.notna()].copy()
ws = w[w.ticker.isin(set(use.ticker))].drop(
    columns=["book_eid", "sport", "kind", "series", "ev", "slate", "bkey", "bmkt", "bout", "bpt",
             "sel_team", "c2f", "thr"],
    errors="ignore"
).merge(use[["ticker", "sport", "kind", "series", "ev", "slate", "book_eid", "bkey",
             "bout", "bpt", "bmkt", "y_yes", "grade_src", "thr", "sel_team", "c2f"]],
        on="ticker", how="inner")
rows = []
for r in ws.itertuples(index=False):
    y = r.y_yes
    for side, ask, bid, sp in (("yes", r.yes_ask, r.yes_bid, r.sp_yes),
                               ("no", r.no_ask, r.no_bid, r.sp_no)):
        if not (0 < ask < 1) or not math.isfinite(sp) or sp > SPREAD_MAX + 1e-9:
            continue
        rows.append((r.snapshot_id, r.ticker, side, int(r.snap_ns), r.slate, r.sport, r.kind,
                     r.ev, r.book_eid, r.bkey, r.sel_team, r.c2f,
                     r.yes_ask, r.yes_bid, r.no_ask, r.no_bid, float(ask), float(bid), float(sp),
                     int(y if side == "yes" else 1 - y)))
sides = pd.DataFrame(rows, columns=[
    "snapshot_id", "ticker", "side", "snap_ns", "slate", "sport", "kind", "ev", "book_eid",
    "bkey", "sel_team", "c2f", "yes_ask", "yes_bid", "no_ask", "no_bid", "ask", "bid",
    "spread", "hit"])
# mid and closing mid (last pregame quote per ticker/side)
yes_close = w.sort_values("snap_ns").groupby("ticker").tail(1).set_index("ticker")
close_map_yes = ((yes_close.yes_bid + yes_close.yes_ask) / 2.0).to_dict()
close_map_no = ((yes_close.no_bid + yes_close.no_ask) / 2.0).to_dict()
sides["mid"] = (sides.bid + sides.ask) / 2.0
sides["close_mid"] = np.where(sides.side == "yes",
                              sides.ticker.map(close_map_yes),
                              sides.ticker.map(close_map_no))
sides = sides.merge(meta[["ticker", "start_ns"]].drop_duplicates("ticker"), on="ticker", how="left")
sides["mtt"] = (pd.to_numeric(sides.start_ns, errors="coerce") - sides.snap_ns) / 60e9
sides = sides[(sides.mtt > 0) & sides.close_mid.notna()].copy()
# game id helper
sides["game_id"] = sides.sport.astype(str) + ":" + sides.ev.astype(str)
# economic contract key: moneyline yes(A)==other ticker no; spreads/totals ticker+side+line
sides["sel_full"] = [r.bkey[1] if isinstance(r.bkey, tuple) else None for r in sides.itertuples(index=False)]
sides["sel_pt"] = [r.bkey[2] if isinstance(r.bkey, tuple) else None for r in sides.itertuples(index=False)]
sides["opp_full"] = [None] * len(sides)
for i, r in enumerate(sides.itertuples(index=False)):
    if r.kind == "moneyline" and isinstance(r.c2f, dict):
        vals = list(r.c2f.values())
        opp = [v for v in vals if v != r.c2f.get(r.sel_team)]
        sides.iat[i, sides.columns.get_loc("opp_full")] = opp[0] if opp else None
sides["econ"] = [
    (r.slate, r.ev, "moneyline", r.sel_full if r.side == "yes" else r.opp_full)
    if r.kind == "moneyline" else
    (r.slate, r.ev, r.kind, f"{r.sel_full}|{r.side}|{round(float(r.sel_pt), 2)}")
    for r in sides.itertuples(index=False)
]
sides["econ_snap"] = list(zip(sides.econ, sides.snap_ns))
audit_inputs["settled_side_rows_spread_le_0p05"] = int(len(sides))
audit_inputs["settled_side_rows_tickers"] = int(sides.ticker.nunique())
audit_inputs["settled_side_rows_games"] = int(sides.game_id.nunique())
audit_inputs["settled_side_rows_dates"] = int(sides.slate.nunique())
log("settled side rows:", len(sides), "tickers", sides.ticker.nunique(),
    "games", sides.game_id.nunique(), "dates", sides.slate.nunique())

# ---------------------------------------------------------------------------
# 6. Align side quotes to Pinnacle/Circa/consensus book snapshot series
# ---------------------------------------------------------------------------
log("aligning Kalshi side quotes to book snapshot moves")
sides = sides.sort_values("snap_ns").reset_index(drop=True)
book_base = fair.copy()
book_base["key"] = list(zip(book_base.event_id, book_base.market, book_base.outcome,
                            book_base.point.round(2)))

def build_aligned(fair_col, tol_min=60, gap_min=180, kprev_tol=45):
    b = book_base.copy()
    b["val"] = b[fair_col]
    b = b.sort_values(["key", "snap_ns"]).reset_index(drop=True)
    b["val_prev"] = b.groupby("key")["val"].shift(1)
    b["prev_snap_ns"] = b.groupby("key")["snap_ns"].shift(1)
    b = b[b.val.notna()].copy()
    b["snap_ns"] = b.snap_ns.astype("int64")
    b["prev_snap_ns"] = b.prev_snap_ns.fillna(-1).astype("int64")
    sb = sides.copy()
    sb["key"] = list(zip(sb.book_eid, sb.kind.map({"moneyline": "h2h", "spread": "spreads", "total": "totals"}),
                         sb.sel_full, sb.sel_pt.map(lambda x: round(float(x), 2))))
    m = pd.merge_asof(
        sb[["snapshot_id", "ticker", "side", "snap_ns", "key", "ask", "hit", "slate", "sport",
            "kind", "spread", "mtt", "game_id", "ev", "mid", "close_mid", "econ_snap"]].sort_values("snap_ns"),
        b[["key", "snap_ns", "prev_snap_ns", "val", "val_prev"]].sort_values("snap_ns"),
        on="snap_ns", by="key", direction="backward", tolerance=tol_min * 60_000_000_000)
    m = m[m.val.notna() & m.val_prev.notna()].copy()
    m = m[(m.snap_ns - m.prev_snap_ns) >= 0].copy()
    m = m[((m.snap_ns - m.prev_snap_ns) / 60e9 <= gap_min)].copy()
    m["prev_snap_ns"] = m.prev_snap_ns.astype("int64")
    asks = sides[["ticker", "side", "snap_ns", "ask"]].rename(
        columns={"snap_ns": "k_prev_ns", "ask": "ask_prev"}).sort_values("k_prev_ns")
    asks["k_prev_ns"] = asks.k_prev_ns.astype("int64")
    m = pd.merge_asof(m.sort_values("prev_snap_ns"), asks, left_on="prev_snap_ns",
                      right_on="k_prev_ns", by=["ticker", "side"], direction="nearest",
                      tolerance=kprev_tol * 60_000_000_000)
    m = m[m.ask_prev.notna() & (m.k_prev_ns < m.snap_ns)].copy()
    m["fair_yes_cur"] = m.val
    m["fair_yes_prev"] = m.val_prev
    m["fair_side_cur"] = np.where(m.side == "yes", m.fair_yes_cur, 1.0 - m.fair_yes_cur)
    m["fair_side_prev"] = np.where(m.side == "yes", m.fair_yes_prev, 1.0 - m.fair_yes_prev)
    m["delta"] = m.fair_side_cur - m.fair_side_prev
    m["ask_move"] = m.ask - m.ask_prev
    m["book_gap_min"] = (m.snap_ns - m.prev_snap_ns) / 60e9
    m["align_lag_min"] = (m.snap_ns - m.prev_snap_ns) / 60e9
    # dedupe economic duplicates (ML complements): keep lowest ask per econ snapshot
    m = m.sort_values("ask").drop_duplicates("econ_snap", keep="first").reset_index(drop=True)
    m["mtt_grp"] = m.mtt.map(mtt_bucket)
    return m

aligned = {}
for src, col in (("pin", "fair_pin"), ("circa", "fair_circa"), ("cons", "fair_cons")):
    aligned[src] = build_aligned(col)
    d = aligned[src]
    log(f"aligned[{src}]: rows={len(d)} dates={d.slate.nunique()} games={d.game_id.nunique()} "
        f"tickers={d.ticker.nunique()}")

primary = aligned["pin"].copy()
audit_inputs["aligned_pin_rows"] = int(len(primary))
audit_inputs["aligned_pin_dates"] = int(primary.slate.nunique())
audit_inputs["aligned_pin_games"] = int(primary.game_id.nunique())
audit_inputs["aligned_pin_tickers"] = int(primary.ticker.nunique())
log("primary aligned:", len(primary), "dates", primary.slate.nunique(),
    "train", int((primary.slate <= TRAIN_END).sum()), "test", int((primary.slate >= TEST_START).sum()))

# ---------------------------------------------------------------------------
# 7. Counterargument statistics (Kalshi already updated / matching loss)
# ---------------------------------------------------------------------------
counter = {}
for X in [0.5, 1.0, 1.5, 2.0]:
    sub = primary[(primary.delta >= X / 100.0) & (primary.slate >= TEST_START)]
    if len(sub):
        counter[f"X_{X}pp_test_moves"] = {
            "n": int(len(sub)),
            "moved_up_gt_0": int((sub.ask_move > 0).sum()),
            "moved_up_frac": float((sub.ask_move > 0).mean()),
            "moved_up_ge_1c": int((sub.ask_move >= 0.01 - 1e-9).sum()),
            "moved_up_ge_1c_frac": float((sub.ask_move >= 0.01 - 1e-9).mean()),
            "stale_le_0": int((sub.ask_move <= 0).sum()),
            "stale_le_0_frac": float((sub.ask_move <= 0).mean()),
            "median_ask_move": float(sub.ask_move.median()),
        }

# ---------------------------------------------------------------------------
# 8. Multiplicity ledger + threshold selection on train dates
# ---------------------------------------------------------------------------
def placebo_compare(sig, pool, label, seed=SEED, X_thresh=None):
    """Price-matched placebo (no sharp move: |delta| < X) matched by ask within same cell."""
    Xthr = SEL_X if X_thresh is None else X_thresh
    if len(sig) == 0:
        return {"n_matched": 0, "placebo_roi": None, "diff_mean": None, "diff_ci_date": [None, None],
                "diff_ci_game": [None, None], "diff_p_date": None, "diff_p_game": None}
    pl = pool[(pool.delta.abs() < Xthr / 100.0)].copy()
    if len(pl) == 0:
        return {"n_matched": 0, "placebo_roi": None, "diff_mean": None, "diff_ci_date": [None, None],
                "diff_ci_game": [None, None], "diff_p_date": None, "diff_p_game": None}
    pl_ask = pl.ask.values
    pl_roi_row = roi_components(pl.ask.values, pl.hit.values, "dollar")[2] / \
        roi_components(pl.ask.values, pl.hit.values, "dollar")[3]
    sig_roi_row = roi_components(sig.ask.values, sig.hit.values, "dollar")[2] / \
        roi_components(sig.ask.values, sig.hit.values, "dollar")[3]
    diffs = []
    pidx = []
    mpos = []
    for i, a in enumerate(sig.ask.values):
        j = int(np.argmin(np.abs(pl_ask - a)))
        if abs(pl_ask[j] - a) <= 0.025:
            diffs.append(sig_roi_row[i] - pl_roi_row[j])
            pidx.append(j)
            mpos.append(i)
    if len(diffs) == 0:
        return {"n_matched": 0, "placebo_roi": None, "diff_mean": None,
                "diff_ci_date": [None, None], "diff_ci_game": [None, None],
                "diff_p_date": None, "diff_p_game": None}
    diffs = np.array(diffs)
    m_sig = sig.iloc[mpos]
    ds = delta_stats(diffs, m_sig.game_id.values, m_sig.slate.values, boot=True, B=B_PLACEBO, seed=seed)
    out = {
        "n_matched": int(len(diffs)),
        "placebo_roi": float(pl_roi_row[pidx].mean()),
        "signal_roi_matched": float(sig_roi_row[mpos].mean()),
        "diff_mean": ds["mean_delta"],
        "diff_ci_date": [ds.get("ci_date_lo"), ds.get("ci_date_hi")],
        "diff_ci_game": [ds.get("ci_game_lo"), ds.get("ci_game_hi")],
        "diff_p_date": ds["p_date"], "diff_p_game": ds["p_game"],
        "diff_p_used": ds["p_used"],
    }
    return out



ledger = []


def add_ledger(cell_id, family, kind, split, n, n_dates, n_games, roi, hit, p_used,
               p_date=None, p_game=None, extra=None):
    row = {"cell_id": cell_id, "family": family, "kind": kind, "split": split,
           "n": int(n), "n_dates": int(n_dates), "n_games": int(n_games),
           "roi": None if roi is None or not math.isfinite(roi) else float(roi),
           "hit": None if hit is None or not math.isfinite(hit) else float(hit),
           "p_used": float(p_used) if p_used is not None and math.isfinite(p_used) else 1.0,
           "p_date": p_date, "p_game": p_game}
    if extra:
        row.update(extra)
    ledger.append(row)


def cell_metrics(df, label, adds_ledger=True, family="test_grid", kind="roi", split="test", placebo=None):
    n = int(len(df))
    if n == 0:
        if adds_ledger:
            add_ledger(label, family, kind, split, 0, 0, 0, None, None, 1.0)
        return {"n": 0, "n_dates": 0, "n_games": 0, "roi": None, "hit": None,
                "p_used": 1.0, "p_date": None, "p_game": None}
    ask = df.ask.values
    hit = df.hit.values
    _, _, pp, cp = roi_components(ask, hit, "dollar")
    roi = float(pp.sum() / cp.sum())
    row_roi = pp / cp
    td = cluster_t_p(row_roi, df.slate.values)
    tg = cluster_t_p(row_roi, df.game_id.values)
    ps = [x for x in (td["p"], tg["p"]) if x is not None]
    p_used = float(max(ps)) if ps else 1.0
    if n < 3 or df.slate.nunique() < 2:
        p_used = 1.0
    out = {"n": n, "n_dates": int(df.slate.nunique()), "n_games": int(df.game_id.nunique()),
           "n_tickers": int(df.ticker.nunique()), "hit": float(hit.mean()), "roi": roi,
           "p_used": p_used, "p_date": td["p"], "p_game": tg["p"],
           "t_date": td["t"], "t_game": tg["t"]}
    extra = None
    if placebo is not None:
        out["placebo"] = placebo
        extra = {"placebo_roi": placebo.get("placebo_roi"),
                 "placebo_diff_mean": placebo.get("diff_mean"),
                 "placebo_diff_p_used": placebo.get("diff_p_used")}
    if adds_ledger:
        add_ledger(label, family, kind, split, n, out["n_dates"], out["n_games"], roi,
                   out["hit"], p_used, td["p"], tg["p"], extra=extra)
    return out


# train threshold selection grid (overall, pin source, train dates <= 2026-12-12)
train = primary[primary.slate <= TRAIN_END].copy()
selection_grid = []
for X in X_GRID:
    for lag in LAG_GRID:
        sub = train[(train.delta >= X / 100.0) & (train.ask_move <= lag + 1e-9)].copy()
        pl_tr = placebo_compare(sub, train, f"train_X{X}_lag{lag}", X_thresh=X) if len(sub) else None
        st = cell_metrics(sub, f"train_X{X}_lag{lag}", adds_ledger=True, family="train_selection",
                          kind="roi", split="train", placebo=pl_tr)
        st.update({"X_pp": X, "lag": lag})
        selection_grid.append(st)
qual = [g for g in selection_grid if g["n"] >= MIN_TRAIN_N and g["n_dates"] >= MIN_TRAIN_DATES]
if qual:
    sel = sorted(qual, key=lambda g: (-(g["roi"] if g["roi"] is not None else -9), g["X_pp"], g["lag"]))[0]
else:
    sel = sorted(selection_grid, key=lambda g: (-g["n"], g["X_pp"], g["lag"]))[0]
SEL_X = float(sel["X_pp"])
SEL_LAG = float(sel["lag"])
log("threshold selected on train:", SEL_X, SEL_LAG, "train n", sel["n"], "roi", sel["roi"])


def signal_filter(df, X=SEL_X, lag=SEL_LAG):
    return df[(df.delta >= X / 100.0) & (df.ask_move <= lag + 1e-9)].copy()


# ---------------------------------------------------------------------------
# 9. Placebo + OOS evaluation
# ---------------------------------------------------------------------------
def full_oos_metrics(sub, label):
    if len(sub) == 0:
        return {"n": 0}
    ask = sub.ask.values
    hit = sub.hit.values
    prof_pre, cap_pre, prof_post, cap_post = roi_components(ask, hit, "dollar")
    prof_pre1, cap_pre1, prof_post1, cap_post1 = roi_components(ask, hit, "contract")
    row_roi = prof_post / cap_post
    roi = float(prof_post.sum() / cap_post.sum())
    td = cluster_t_p(row_roi, sub.slate.values)
    tg = cluster_t_p(row_roi, sub.game_id.values)
    lo_d, hi_d, p_d_boot = cluster_boot_ratio(prof_post, cap_post, sub.slate.values, B=B_BOOT, seed=SEED)
    lo_g, hi_g, p_g_boot = cluster_boot_ratio(prof_post, cap_post, sub.game_id.values, B=B_BOOT, seed=SEED + 1)
    # Brier/logloss for model = fair_side_cur vs mid / close_mid / ask
    if "fair_side_cur" in sub.columns:
        # For signal rows the model probability is fair_side_cur (book at b_cur)
        y = hit
        p_mod = sub.fair_side_cur.values
        losses = {}
        for nm, col in (("p_model", None), ("mid", "mid"), ("close_mid", "close_mid"), ("ask", "ask")):
            p = p_mod if col is None else sub[col].values
            bvec = loss_vec(p, y, "brier")
            lvec = loss_vec(p, y, "logloss")
            if col is None:
                losses["brier_" + nm] = float(bvec.mean())
                losses["logloss_" + nm] = float(lvec.mean())
            else:
                db = loss_vec(p_mod, y, "brier") - bvec
                dl = loss_vec(p_mod, y, "logloss") - lvec
                sb = delta_stats(db, sub.game_id.values, sub.slate.values, boot=True, B=1500, seed=SEED + 5)
                sl = delta_stats(dl, sub.game_id.values, sub.slate.values, boot=True, B=1500, seed=SEED + 6)
                losses["delta_brier_vs_" + nm] = sb["mean_delta"]
                losses["delta_brier_vs_" + nm + "_ci_date"] = [sb.get("ci_date_lo"), sb.get("ci_date_hi")]
                losses["delta_brier_vs_" + nm + "_p"] = sb["p_used"]
                losses["delta_logloss_vs_" + nm] = sl["mean_delta"]
                losses["delta_logloss_vs_" + nm + "_ci_date"] = [sl.get("ci_date_lo"), sl.get("ci_date_hi")]
                losses["delta_logloss_vs_" + nm + "_p"] = sl["p_used"]
    out = {
        "label": label,
        "n": int(len(sub)),
        "n_dates": int(sub.slate.nunique()),
        "n_games": int(sub.game_id.nunique()),
        "n_tickers": int(sub.ticker.nunique()),
        "n_sports": {k: int(v) for k, v in sub.sport.value_counts().items()},
        "n_kinds": {k: int(v) for k, v in sub.kind.value_counts().items()},
        "hit_rate": float(hit.mean()),
        "ask_mean": float(ask.mean()),
        "spread_mean": float(sub.spread.mean()),
        "stake_usd": float(cap_pre.sum()),
        "pnl_pre_fee_usd": float(prof_pre.sum()),
        "pnl_post_fee_usd": float(prof_post.sum()),
        "capital_post_fee_usd": float(cap_post.sum()),
        "roi_pre_fee": float(prof_pre.sum() / cap_pre.sum()) if cap_pre.sum() > 0 else None,
        "roi_post_fee": roi,
        "roi_one_contract_pre_fee": float(prof_pre1.sum() / cap_pre1.sum()) if cap_pre1.sum() > 0 else None,
        "roi_one_contract_post_fee": float(prof_post1.sum() / cap_post1.sum()) if cap_post1.sum() > 0 else None,
        "t_date": td["t"], "p_date": td["p"], "n_date_clusters": td["n_clusters"],
        "t_game": tg["t"], "p_game": tg["p"], "n_game_clusters": tg["n_clusters"],
        "p_used_roi": float(max([x for x in (td["p"], tg["p"]) if x is not None] or [1.0])),
        "ci_date_95": [lo_d, hi_d], "ci_game_95": [lo_g, hi_g],
        "boot_p_le0_date": p_d_boot, "boot_p_le0_game": p_g_boot,
        "fees_total_usd": float((cap_post - cap_pre).sum()),
    }
    if "fair_side_cur" in sub.columns:
        out.update(losses)
        out["brier_model"] = losses.get("brier_p_model")
        out["logloss_model"] = losses.get("logloss_p_model")
    return out


test = primary[primary.slate >= TEST_START].copy()
train_sig = signal_filter(train)
test_sig = signal_filter(test)
log("train selected signal n:", len(train_sig), "test signal n:", len(test_sig))

primary_oos = full_oos_metrics(test_sig, "primary_oos_selected_threshold")
primary_oos["X_pp"] = SEL_X
primary_oos["lag"] = SEL_LAG
primary_oos["placebo"] = placebo_compare(test_sig, test, "primary_oos")
primary_oos["source"] = "pin"
# primary cell label for ledger
cell_label = f"test_X{SEL_X}_lag{SEL_LAG}_{'pin'}_ALL_ALL_ALL"
# record primary cell in ledger (if grid adds duplicate, avoid by tracking separately later; we'll add a dedicated row)
add_ledger(cell_label, "primary_oos", "roi", "test", primary_oos["n"], primary_oos["n_dates"],
           primary_oos["n_games"], primary_oos["roi_post_fee"], primary_oos["hit_rate"],
           primary_oos["p_used_roi"], primary_oos["p_date"], primary_oos["p_game"],
           extra={"placebo_roi": (primary_oos.get("placebo") or {}).get("placebo_roi"),
                  "placebo_diff_mean": (primary_oos.get("placebo") or {}).get("diff_mean"),
                  "placebo_diff_p_used": (primary_oos.get("placebo") or {}).get("diff_p_used")})

# OOS test grid cells by threshold x sport x market x mtt bucket (pin), each with price-matched placebo
grid_count = 0
cell_pools = {}
for sp in SPORT_GROUPS:
    for mkt in MARKET_GROUPS:
        for mb in MTT_BUCKETS:
            pool = test
            if sp != "ALL":
                pool = pool[pool.sport == sp]
            if mkt != "ALL":
                pool = pool[pool.kind == mkt]
            pool = pool[pool.mtt_grp == mb]
            cell_pools[(sp, mkt, mb)] = pool
for X in X_GRID:
    for lag in LAG_GRID:
        for sp in SPORT_GROUPS:
            for mkt in MARKET_GROUPS:
                for mb in MTT_BUCKETS:
                    pool = cell_pools[(sp, mkt, mb)]
                    d = signal_filter(pool, X, lag)
                    lbl = f"test_X{X}_lag{lag}_pin_{sp}_{mkt}_{mb}"
                    pl_cell = placebo_compare(d, pool, lbl, X_thresh=X) if len(d) else None
                    cell_metrics(d, lbl, adds_ledger=True, family="test_grid", kind="roi", split="test", placebo=pl_cell)
                    grid_count += 1
log("test grid cells:", grid_count, "ledger rows so far", len(ledger))

# ---------------------------------------------------------------------------
# 10. Brier / log-loss baselines: Pinnacle model vs Kalshi mid / B1 close
# ---------------------------------------------------------------------------
log("computing Brier/logloss baseline comparisons")
# Use deduped aligned panel (both sides) on test dates; model = Pinnacle fair at aligned snapshot
panel_test = test.copy()
panel_test["fair_side"] = panel_test.fair_side_cur
# calibrated model: chronological fit on train dates, expanding daily refits across test dates
train_panel = primary[primary.slate <= TRAIN_END].copy()
train_panel["fair_side"] = train_panel.fair_side_cur
Xtr = np.column_stack([np.ones(len(train_panel)), logit(train_panel.fair_side.values)])
ytr = train_panel.hit.values.astype(float)
w_base = fit_logit(Xtr, ytr, l2=1e-6)
pred_cal = np.full(len(panel_test), np.nan)
for d in sorted(panel_test.slate.unique()):
    idx_test = panel_test.slate.values == d
    prev = primary[primary.slate < d].copy()
    prev["fair_side"] = prev.fair_side_cur
    Xp = np.column_stack([np.ones(len(prev)), logit(prev.fair_side.values)])
    wp = fit_logit(Xp, prev.hit.values.astype(float), l2=1e-6)
    Xd = np.column_stack([np.ones(idx_test.sum()), logit(panel_test.loc[idx_test, "fair_side"].values)])
    pred_cal[idx_test] = expit(Xd @ wp)
panel_test["p_model_cal"] = pred_cal

brier_compare = {}
for name, subdf in (("test_panel_all_sides", panel_test),
                    ("test_primary_signal_bets", test_sig)):
    if len(subdf) == 0:
        continue
    y = subdf.hit.values.astype(float)
    r = {"n": int(len(subdf))}
    for cname, col in (("pinnacle_fair", "fair_side_cur" if "fair_side_cur" in subdf.columns else "fair_side"),
                       ("pinnacle_calibrated", "p_model_cal"),
                       ("kalshi_mid", "mid"), ("b1_market_close", "close_mid"), ("ask", "ask")):
        if col in subdf.columns and subdf[col].notna().any():
            p = np.clip(subdf[col].values, 1e-6, 1 - 1e-6)
            r[f"brier_{cname}"] = float(np.mean((p - y) ** 2))
            r[f"logloss_{cname}"] = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    # deltas vs mid/close on same rows
    for cname, col in (("pinnacle_fair", "fair_side_cur"), ("pinnacle_calibrated", "p_model_cal")):
        if col not in subdf.columns:
            continue
        pm = np.clip(subdf[col].values, 1e-6, 1 - 1e-6)
        for base_name, bcol in (("kalshi_mid", "mid"), ("b1_market_close", "close_mid")):
            pb = np.clip(subdf[bcol].values, 1e-6, 1 - 1e-6)
            db = (pm - y) ** 2 - (pb - y) ** 2
            dl = -(y * np.log(pm) + (1 - y) * np.log(1 - pm)) - -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
            sb = delta_stats(db, subdf.game_id.values, subdf.slate.values, boot=True, B=1500, seed=SEED + 7)
            sl = delta_stats(dl, subdf.game_id.values, subdf.slate.values, boot=True, B=1500, seed=SEED + 8)
            r[f"delta_brier_{cname}_vs_{base_name}"] = sb["mean_delta"]
            r[f"delta_brier_{cname}_vs_{base_name}_ci_date"] = [sb.get("ci_date_lo"), sb.get("ci_date_hi")]
            r[f"delta_brier_{cname}_vs_{base_name}_p"] = sb["p_used"]
            r[f"delta_logloss_{cname}_vs_{base_name}"] = sl["mean_delta"]
            r[f"delta_logloss_{cname}_vs_{base_name}_ci_date"] = [sl.get("ci_date_lo"), sl.get("ci_date_hi")]
            r[f"delta_logloss_{cname}_vs_{base_name}_p"] = sl["p_used"]
    brier_compare[name] = r
# add Brier comparison p-values to ledger
for name, r in brier_compare.items():
    for k, v in r.items():
        if k.endswith("_p") and v is not None:
            add_ledger(f"brier_{name}_{k}", "brier_compare", "brier", "test", r.get("n", 0), 0, 0,
                       None, None, v, extra={"delta": r.get(k[:-2], None)})

# ---------------------------------------------------------------------------
# 11. Feature discovery: >=2 new candidate variables from local box/games tables
# ---------------------------------------------------------------------------
log("building new candidate features from local box/games tables")
meta_p = meta.copy()
# team game dates for rest days
rest_map = {}  # (sport, kalshi_code, date) -> rest_days
def build_rest(sport, dfg, date_col, home_col, away_col):
    d = dfg[[date_col, home_col, away_col]].copy()
    d[date_col] = d[date_col].astype(str).str[:10]
    entries = []
    for r in d.itertuples(index=False):
        dt = str(getattr(r, date_col))[:10]
        h = kcode(sport, getattr(r, home_col))
        a = kcode(sport, getattr(r, away_col))
        entries.append((h, dt)); entries.append((a, dt))
    e = pd.DataFrame(entries, columns=["team", "dt"]).drop_duplicates()
    e["dt"] = pd.to_datetime(e.dt)
    e = e.sort_values(["team", "dt"])
    e["prev"] = e.groupby("team")["dt"].shift(1)
    e["rest"] = (e.dt - e.prev).dt.days
    e["rest"] = e["rest"].clip(upper=10).fillna(7.0)
    e["dt"] = e.dt.dt.strftime("%Y-%m-%d")
    for r in e.itertuples(index=False):
        rest_map[(sport, r.team, r.dt)] = float(r.rest)

try:
    g = pd.read_parquet(B19 / "nba_games.parquet", columns=["date", "away", "home"])
    build_rest("NBA", g, "date", "home", "away")
    g = pd.read_parquet(B19 / "nhl_games.parquet", columns=["date", "start_utc", "away", "home"])
    e = et_date_from_utc(g.start_utc); g["date_et"] = e.where(e.notna(), g.date.astype(str).str[:10])
    build_rest("NHL", g, "date_et", "home", "away")
    g = pd.read_parquet(B19 / "nfl_games.parquet", columns=["gameday", "away_team", "home_team"])
    g = g.rename(columns={"gameday": "date", "away_team": "away", "home_team": "home"})
    build_rest("NFL", g, "date", "home", "away")
except Exception as ex:
    log("rest feature build warning", ex)
log("rest_map entries:", len(rest_map))

# rotation concentration prior-3 game top-3 player points share (NBA/NHL box)
rot_map = {}  # (sport, kalshi_code, date) -> prior3 share
def build_rotation(sport, path):
    try:
        bx = pd.read_parquet(path)
    except Exception:
        return
    if "team_pts" in bx.columns:
        tot = bx["team_pts"]
    else:
        tot = bx.groupby(["game_id", "team"])["pts"].transform("sum")
    bx = bx.copy()
    bx["tot"] = pd.to_numeric(tot, errors="coerce")
    bx["pts"] = pd.to_numeric(bx["pts"], errors="coerce").fillna(0.0)
    # per (game_id, team) top3 share
    gg = bx.sort_values(["game_id", "team", "pts"], ascending=[True, True, False]).copy()
    gg["rk"] = gg.groupby(["game_id", "team"]).cumcount() + 1
    top3 = gg[gg.rk <= 3].groupby(["game_id", "team", "date"]).agg(
        top3=("pts", "sum"), tot=("tot", "first")).reset_index()
    top3["share"] = np.where(top3.tot > 0, top3.top3 / top3.tot, np.nan)
    top3["kcode"] = top3.team.map(lambda x: kcode(sport, x))
    top3["dt"] = top3.date.astype(str).str[:10]
    top3 = top3.drop_duplicates(["kcode", "dt"]).sort_values(["kcode", "dt"])
    top3["prior3"] = top3.groupby("kcode")["share"].transform(
        lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    for r in top3.itertuples(index=False):
        if pd.notna(r.prior3):
            rot_map[(sport, r.kcode, r.dt)] = float(r.prior3)

build_rotation("NBA", str(B19 / "nba_box_player_games.parquet"))
build_rotation("NHL", str(B19 / "nhl_box_player_games.parquet"))
log("rotation feature entries:", len(rot_map))

# attach features to primary aligned panel:
# event home/away full names from c2f in sides? sides has c2f; join to primary on ticker/econ_snap
feature_src = sides[["ticker", "side", "snap_ns", "c2f", "sel_team", "kind", "slate", "ev"]].drop_duplicates(
    ["ticker", "side", "snap_ns"])
feat = primary.merge(feature_src, on=["ticker", "side", "snap_ns"], how="left", suffixes=("", "_f"))
feat["rest_backed"] = np.nan
feat["rest_opp"] = np.nan
feat["rot_backed"] = np.nan
feat["rot_opp"] = np.nan
feat["rest_home"] = np.nan
feat["rest_away"] = np.nan
feat["rot_home"] = np.nan
feat["rot_away"] = np.nan
for i, r in enumerate(feat.itertuples(index=False)):
    c2f = r.c2f
    if not isinstance(c2f, dict) or len(c2f) < 2:
        continue
    codes = list(c2f.keys())
    # identify selected vs opponent team codes
    selc = r.sel_team if isinstance(r.sel_team, str) else None
    if selc and selc in c2f:
        oppc = [c for c in codes if c != selc][0]
    else:
        selc, oppc = codes[0], codes[1]
    sp = r.sport
    d = str(r.slate)[:10]
    gsel, gopp = games_code(sp, selc), games_code(sp, oppc)
    rs = rest_map.get((sp, gsel, d)); ro = rest_map.get((sp, gopp, d))
    rb = rot_map.get((sp, gsel, d)); rbo = rot_map.get((sp, gopp, d))
    feat.iat[i, feat.columns.get_loc("rest_backed")] = rs if rs is not None else np.nan
    feat.iat[i, feat.columns.get_loc("rest_opp")] = ro if ro is not None else np.nan
    feat.iat[i, feat.columns.get_loc("rot_backed")] = rb if rb is not None else np.nan
    feat.iat[i, feat.columns.get_loc("rot_opp")] = rbo if rbo is not None else np.nan
    # home/away: book home is c2f value matching tr home; without book map use alphabet? store selected as backed
    feat.iat[i, feat.columns.get_loc("rest_home")] = rs if rs is not None else np.nan
    feat.iat[i, feat.columns.get_loc("rest_away")] = ro if ro is not None else np.nan
    feat.iat[i, feat.columns.get_loc("rot_home")] = rb if rb is not None else np.nan
    feat.iat[i, feat.columns.get_loc("rot_away")] = rbo if rbo is not None else np.nan

# signed features relative to backed side (for totals use backed/opp generic = selected vs opponent)
feat["f_rest_edge"] = np.where(feat.kind == "total", feat.rest_backed - feat.rest_opp,
                               feat.rest_backed - feat.rest_opp)
feat["f_rotation_conc"] = np.where(feat.kind == "total",
                                   0.5 * (feat.rot_backed + feat.rot_opp), feat.rot_backed)
# coverage by sport
feature_cov = {}
for f in ["f_rest_edge", "f_rotation_conc"]:
    feature_cov[f] = {
        "coverage_all": float(feat[f].notna().mean()),
        "by_sport": {sp: float(feat.loc[feat.sport == sp, f].notna().mean())
                     for sp in ["NBA", "NHL", "NFL", "NCAAB"]},
        "n_nonmissing": int(feat[f].notna().sum()),
    }
log("feature coverage:", feature_cov)

# WF test of candidate features: expanding daily logistic model incremental Brier/logloss + ROI gating
feature_tests = {}
panel_feat = feat.copy()
for fname in ["f_rest_edge", "f_rotation_conc"]:
    d = panel_feat.copy()
    # train median impute (fit on train rows only)
    tr = d[d.slate <= TRAIN_END]
    med = float(tr[fname].median()) if tr[fname].notna().any() else 0.0
    d["fval"] = d[fname].fillna(med)
    d["has_f"] = d[fname].notna().astype(int)
    # baseline and +feature expanding WF model on test dates
    d["p_base_wf"] = np.nan
    d["p_feat_wf"] = np.nan
    for dt in sorted(d.loc[d.slate >= TEST_START, "slate"].unique()):
        trn = d[d.slate < dt]
        tst_mask = (d.slate == dt).values
        if len(trn) < 20:
            continue
        Xb_tr = np.column_stack([np.ones(len(trn)), logit(np.clip(trn.fair_side_cur.values, 1e-5, 1 - 1e-5))])
        wb = fit_logit(Xb_tr, trn.hit.values.astype(float), l2=1e-5)
        Xb_te = np.column_stack([np.ones(tst_mask.sum()),
                                 logit(np.clip(d.loc[tst_mask, "fair_side_cur"].values, 1e-5, 1 - 1e-5))])
        d.loc[tst_mask, "p_base_wf"] = expit(Xb_te @ wb)
        mu = float(trn.fval.mean()); sd = float(trn.fval.std()) + 1e-9
        Xf_tr = np.column_stack([Xb_tr, (trn.fval.values - mu) / sd])
        wf = fit_logit(Xf_tr, trn.hit.values.astype(float), l2=1e-5)
        Xf_te = np.column_stack([Xb_te, (d.loc[tst_mask, "fval"].values - mu) / sd])
        d.loc[tst_mask, "p_feat_wf"] = expit(Xf_te @ wf)
    te = d[d.slate >= TEST_START].copy()
    te = te[te.p_feat_wf.notna() & te.p_base_wf.notna()]
    y = te.hit.values.astype(float)
    if len(te) > 0:
        db = loss_vec(te.p_feat_wf.values, y, "brier") - loss_vec(te.p_base_wf.values, y, "brier")
        dl = loss_vec(te.p_feat_wf.values, y, "logloss") - loss_vec(te.p_base_wf.values, y, "logloss")
        sb = delta_stats(db, te.game_id.values, te.slate.values, boot=True, B=1500, seed=SEED + 21)
        sl = delta_stats(dl, te.game_id.values, te.slate.values, boot=True, B=1500, seed=SEED + 22)
        res = {
            "n_test": int(len(te)), "n_dates": int(te.slate.nunique()),
            "feature_coverage_test": float(te[fname].notna().mean()),
            "delta_brier_feat_minus_base": sb["mean_delta"],
            "delta_brier_ci_date": [sb.get("ci_date_lo"), sb.get("ci_date_hi")],
            "delta_brier_p_date": sb["p_date"], "delta_brier_p_game": sb["p_game"],
            "delta_brier_p_used": sb["p_used"],
            "delta_logloss_feat_minus_base": sl["mean_delta"],
            "delta_logloss_ci_date": [sl.get("ci_date_lo"), sl.get("ci_date_hi")],
            "delta_logloss_p_used": sl["p_used"],
        }
        add_ledger(f"feature_{fname}_brier_incremental", "feature_discovery", "feature_brier",
                   "test", len(te), int(te.slate.nunique()), int(te.game_id.nunique()), None, None,
                   sb["p_used"], extra={"delta_brier": sb["mean_delta"]})
    else:
        res = {"n_test": 0}
    # ROI gating on primary signal bets: feature high vs low around train median
    sig_te = test_sig.copy()
    sig_f = sig_te.merge(d[["ticker", "side", "snap_ns", fname]], on=["ticker", "side", "snap_ns"], how="left")
    med_val = med
    hi = sig_f[(sig_f[fname].notna()) & (sig_f[fname] > med_val)]
    lo = sig_f[(sig_f[fname].notna()) & (sig_f[fname] <= med_val)]
    pl_hi = placebo_compare(hi, test, f"feature_{fname}_signal_high") if len(hi) else None
    pl_lo = placebo_compare(lo, test, f"feature_{fname}_signal_low") if len(lo) else None
    res["signal_roi_high"] = cell_metrics(hi, f"feature_{fname}_signal_high", adds_ledger=True,
                                          family="feature_discovery", kind="roi", split="test", placebo=pl_hi)
    res["signal_roi_low"] = cell_metrics(lo, f"feature_{fname}_signal_low", adds_ledger=True,
                                         family="feature_discovery", kind="roi", split="test", placebo=pl_lo)
    res["train_median"] = med_val
    feature_tests[fname] = res
log("feature tests done")

# ---------------------------------------------------------------------------
# 12. Circa / consensus robustness + strict lag robustness
# ---------------------------------------------------------------------------
robust = {}
for src in ["circa", "cons"]:
    dsrc = aligned[src]
    trs = signal_filter(dsrc[dsrc.slate <= TRAIN_END])
    tes = signal_filter(dsrc[dsrc.slate >= TEST_START])
    m = full_oos_metrics(tes, f"robust_{src}")
    m["train_n"] = int(len(trs))
    m["train_roi"] = roi_post(trs.ask.values, trs.hit.values, "dollar") if len(trs) else None
    m["placebo"] = placebo_compare(tes, dsrc[dsrc.slate >= TEST_START], f"robust_{src}")
    robust[src] = m
    add_ledger(f"robust_{src}_primary_threshold", "robustness", "roi", "test", m.get("n", 0),
               m.get("n_dates", 0), m.get("n_games", 0), m.get("roi_post_fee"),
               m.get("hit_rate"), m.get("p_used_roi", 1.0), m.get("p_date"), m.get("p_game"),
               extra={"placebo_roi": (m.get("placebo") or {}).get("placebo_roi"),
                      "placebo_diff_mean": (m.get("placebo") or {}).get("diff_mean"),
                      "placebo_diff_p_used": (m.get("placebo") or {}).get("diff_p_used")})
# strict lag=0 robustness at selected X
strict_sig = test[(test.delta >= SEL_X / 100.0) & (test.ask_move <= 0 + 1e-9)].copy()
robust["strict_lag0"] = full_oos_metrics(strict_sig, "robust_strict_lag0")
robust["strict_lag0"]["X_pp"] = SEL_X
robust["strict_lag0"]["placebo"] = placebo_compare(strict_sig, test, "robust_strict_lag0", X_thresh=SEL_X) if len(strict_sig) else None
add_ledger(f"robust_strict_lag0_X{SEL_X}", "robustness", "roi", "test",
           robust["strict_lag0"].get("n", 0), robust["strict_lag0"].get("n_dates", 0),
           robust["strict_lag0"].get("n_games", 0), robust["strict_lag0"].get("roi_post_fee"),
           robust["strict_lag0"].get("hit_rate"), robust["strict_lag0"].get("p_used_roi", 1.0),
           robust["strict_lag0"].get("p_date"), robust["strict_lag0"].get("p_game"),
           extra={"placebo_roi": (robust["strict_lag0"].get("placebo") or {}).get("placebo_roi"),
                  "placebo_diff_mean": (robust["strict_lag0"].get("placebo") or {}).get("diff_mean"),
                  "placebo_diff_p_used": (robust["strict_lag0"].get("placebo") or {}).get("diff_p_used")})

# ---------------------------------------------------------------------------
# 13. Multiplicity BH / Holm across every cell tested
# ---------------------------------------------------------------------------
pvals = [r["p_used"] for r in ledger]
q, h = bh_holm(pvals)
for i, r in enumerate(ledger):
    r["bh_q"] = float(q[i])
    r["holm_p"] = float(h[i])
mult = {
    "n_cells_tested": int(len(ledger)),
    "n_cells_nonempty": int(sum(1 for r in ledger if r["n"] > 0)),
    "n_bh_q_le_0.05": int(sum(1 for r in ledger if r["bh_q"] <= 0.05)),
    "n_holm_le_0.05": int(sum(1 for r in ledger if r["holm_p"] <= 0.05)),
    "n_positive_roi_cells_q_le_0.05": int(sum(1 for r in ledger if r["roi"] is not None and r["roi"] > 0
                                                 and r["bh_q"] <= 0.05)),
    "n_positive_roi_cells_holm_le_0.05": int(sum(1 for r in ledger if r["roi"] is not None and r["roi"] > 0
                                                    and r["holm_p"] <= 0.05)),
}
# primary cell q/holm
prim_cell = next((r for r in ledger if r["cell_id"] == cell_label), None)
log("multiplicity:", mult)

# ---------------------------------------------------------------------------
# 14. Frozen evaluator + blind recompute on primary OOS predictions
# ---------------------------------------------------------------------------
log("running frozen_evaluator and blind_recompute on primary OOS preds")
frozen_metrics = None
blind_result = None
tmp_test = WORK / "_fbq847_tmp_test_preds.csv"
tmp_train = WORK / "_fbq847_tmp_train_preds.csv"
tmp_claim = WORK / "_fbq847_tmp_claim.json"
tmp_eval = WORK / "_fbq847_tmp_eval.json"
if len(test_sig) > 0:
    def write_preds(df, path, split):
        p = pd.DataFrame({
            "outcome": df.hit.astype(int).values,
            "date": df.slate.astype(str).values,
            "p_market": df.ask.astype(float).values,
            "p_model": np.clip(df.fair_side_cur.astype(float).values, 1e-6, 1 - 1e-6),
            "p_close": df.close_mid.astype(float).values,
            "fee_type": "taker",
            "split": split,
            "gid": df.game_id.astype(str).values,
        })
        p.to_csv(path, index=False)
        return p
    write_preds(test_sig, tmp_test, "test")
    if len(train_sig) > 0:
        write_preds(train_sig, tmp_train, "train")
    try:
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tmp_test),
               "--study-id", STUDY, "--variant-id", "FBQ-847_PRIMARY_OOS_TEST",
               "--family", "primary_oos", "--status", "discard", "--out", str(tmp_eval)]
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if cp.returncode in (0, 1) and tmp_eval.exists():
            ev = json.loads(open(tmp_eval).read())
            frozen_metrics = ev.get("metrics", {})
        else:
            frozen_metrics = {"error": cp.stdout[-500:] + cp.stderr[-500:], "rc": cp.returncode}
    except Exception as ex:
        frozen_metrics = {"error": str(ex)}
    if frozen_metrics and "n" in frozen_metrics:
        claims = {k: frozen_metrics[k] for k in (
            "n", "hit_rate", "roi_post_fee", "roi_pre_fee", "brier", "brier_model", "brier_market",
            "brier_skill_vs_market", "log_loss", "roi_one_contract_post_fee", "avg_clv") if k in frozen_metrics}
        with open(tmp_claim, "w") as fh:
            json.dump(san(claims), fh, indent=2)
        cmd = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(tmp_test), "--claimed", str(tmp_claim),
               "--tol", "0.005", "--min-n", str(MIN_EDGE_N), "--json"]
        if tmp_train.exists():
            cmd += ["--train", str(tmp_train)]
        try:
            cp = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            bj = {}
            try:
                bj = json.loads(cp.stdout)
            except Exception:
                m = re.search(r"(\{.*\})", cp.stdout, re.S)
                if m:
                    try:
                        bj = json.loads(m.group(1))
                    except Exception:
                        bj = {}
            blind_result = {
                "rc": int(cp.returncode),
                "result": bj.get("result"),
                "label_sanity": bj.get("label_sanity"),
                "reproduction_ok": bj.get("reproduction_ok"),
                "promotion_edge": bj.get("promotion_edge"),
                "brier_skill_vs_market": bj.get("brier_skill_vs_market"),
                "n_recomputed": bj.get("n_recomputed"),
                "split": bj.get("split"),
                "blocks": bj.get("blocks"),
                "notes": bj.get("notes"),
                "edge_notes": bj.get("edge_notes"),
                "tol": bj.get("tol"),
                "harness_version": bj.get("harness_version"),
            }
            if not bj:
                blind_result["error"] = "blind_recompute produced no parsable JSON"
        except Exception as ex:
            blind_result = {"error": str(ex)}
    # clean temp prediction dumps after evaluator finishes (non-winner -> delete)
    for p in (tmp_test, tmp_train, tmp_claim, tmp_eval):
        try:
            if p.exists():
                p.unlink()
        except Exception:
            pass
log("frozen metrics n/roi:", None if not frozen_metrics else (frozen_metrics.get("n"), frozen_metrics.get("roi_post_fee")))
log("blind result:", None if not blind_result else blind_result.get("rc"))

# ---------------------------------------------------------------------------
# 15. Verdict + gate checks
# ---------------------------------------------------------------------------
def beats_baseline(stats_dict, key_prefix, base):
    d = stats_dict.get(f"{key_prefix}_{base}") if stats_dict else None
    ci = stats_dict.get(f"{key_prefix}_{base}_ci_date") if stats_dict else None
    p = stats_dict.get(f"{key_prefix}_{base}_p") if stats_dict else None
    return bool(d is not None and d < 0 and ci is not None and ci[1] is not None and ci[1] < 0 and p is not None and p <= 0.05)


bc = brier_compare.get("test_panel_all_sides", {})
bc_sig = brier_compare.get("test_primary_signal_bets", {})
beats_b1 = beats_baseline(bc, "delta_brier_pinnacle_calibrated", "b1_market_close") or \
    beats_baseline(bc, "delta_brier_pinnacle_fair", "b1_market_close")
beats_mid = beats_baseline(bc, "delta_brier_pinnacle_calibrated", "kalshi_mid") or \
    beats_baseline(bc, "delta_brier_pinnacle_fair", "kalshi_mid")
beats_b1_ll = beats_baseline(bc, "delta_logloss_pinnacle_calibrated", "b1_market_close") or \
    beats_baseline(bc, "delta_logloss_pinnacle_fair", "b1_market_close")
beats_mid_ll = beats_baseline(bc, "delta_logloss_pinnacle_calibrated", "kalshi_mid") or \
    beats_baseline(bc, "delta_logloss_pinnacle_fair", "kalshi_mid")
ci_d = primary_oos.get("ci_date_95") or [None, None]
ci_g = primary_oos.get("ci_game_95") or [None, None]
gates = {
    "oos_roi_positive": bool((primary_oos.get("roi_post_fee") or -1) > 0),
    "ci_date_lower_gt_0": bool(ci_d[0] is not None and ci_d[0] > 0),
    "ci_game_lower_gt_0": bool(ci_g[0] is not None and ci_g[0] > 0),
    "bh_q_le_0.05": bool(prim_cell is not None and prim_cell.get("bh_q") is not None and prim_cell["bh_q"] <= 0.05),
    "holm_le_0.05": bool(prim_cell is not None and prim_cell.get("holm_p") is not None and prim_cell["holm_p"] <= 0.05),
    "n_ge_50": bool(primary_oos.get("n", 0) >= MIN_EDGE_N),
    "dates_ge_15": bool(primary_oos.get("n_dates", 0) >= MIN_EDGE_DATES),
    "beats_b1_market_close_brier": bool(beats_b1),
    "beats_kalshi_mid_brier": bool(beats_mid),
    "beats_b1_market_close_logloss": bool(beats_b1_ll),
    "beats_kalshi_mid_logloss": bool(beats_mid_ll),
    "f3_coverage_gate": bool(f3_cov["gate_pass"]),
}
edge = all(gates[k] for k in ("oos_roi_positive", "ci_date_lower_gt_0", "ci_game_lower_gt_0",
                              "bh_q_le_0.05", "holm_le_0.05", "n_ge_50", "dates_ge_15",
                              "beats_b1_market_close_brier", "beats_kalshi_mid_brier",
                              "beats_b1_market_close_logloss", "beats_kalshi_mid_logloss"))
deploy_fix = bool((not edge) and (beats_b1 or beats_mid or beats_b1_ll or beats_mid_ll))
if edge:
    verdict = "EDGE"
elif deploy_fix:
    verdict = "DEPLOYABLE FIX"
elif primary_oos.get("n", 0) < MIN_EDGE_N or primary_oos.get("n_dates", 0) < MIN_EDGE_DATES:
    verdict = "INCONCLUSIVE"
else:
    verdict = "NO EDGE"
log("verdict:", verdict, "gates:", gates)

# ---------------------------------------------------------------------------
# 16. Assemble artifacts (JSON + markdown) and append MASTER_FINDINGS
# ---------------------------------------------------------------------------
artifact_meta = {
    "study_id": STUDY,
    "parent": "W3-D27",
    "title": "Pinnacle/Circa game-line moves as a lead signal for stale Kalshi game/spread/total asks",
    "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    "verdict": verdict,
    "edge_true": bool(edge),
    "deployable_fix": bool(deploy_fix),
    "confidence": "medium-low" if verdict in ("INCONCLUSIVE", "NO EDGE") else "high",
    "strongest_counterargument": (
        "30-minute book/Kalshi snapshot cadence means Kalshi has usually already repriced before a "
        "Pinnacle move can be acted on, and matching Kalshi alt-ladder game lines to the single "
        "Pinnacle/Circa main line is lossy (only a small fraction of Kalshi tickers have an exact "
        "book selection); both are quantified below and dominate the test result."
    ),
    "data_inputs_audit": audit_inputs,
    "guardrails": {
        "translated_main_fair_used": 0,
        "synthetic_fair_eq_ask_rows": 0,
        "real_kalshi_asks_only": True,
        "spread_max": SPREAD_MAX,
        "taker_fee_formula": "ceil(0.07*C*P*(1-P)*100)/100 per order (frozen_evaluator canonical)",
        "et_slate_date_america_new_york": True,
        "nov28_29_excluded": True,
        "f3_full_quote_time_log_results_coverage": f3_cov,
        "sqlite_opened": False,
        "maker_roi_claim": False,
        "maker_fill_simulator_available": False,
        "bet_or_trading_api_calls": 0,
        "live_processes_touched": False,
        "secrets_read_or_printed": False,
        "git_commit_or_push": False,
        "sgp_or_rfq_used": False,
    },
    "fixed_split": {
        "train_et_start": "2026-12-03", "train_et_end": TRAIN_END,
        "test_et_start": TEST_START, "test_et_end": CUTOFF_ET,
        "expanding_by_et_date": True, "zero_game_overlap": True,
        "prior_season_folds": "N/A (no prior-season Pinnacle/Circa game-line snapshots in local derived data; sharp_event_odds has no pinnacle and no main h2h/spreads/totals; odds_hist.db has only prop_lines)",
        "prior_season_note": "Fixed Dec-2026 split used; prior-season limitation reported explicitly.",
    },
    "matching": match_counts,
    "coverage": {
        "kalshi_pregame_rows_total": audit_inputs["kalshi_pregame_snapshots_rows"],
        "kalshi_game_tickers_matched_to_book_event": int(len(meta)),
        "kalshi_game_tickers_exact_book_selection": int(meta.has_book.sum()),
        "kalshi_paired_rows_matched_tickers": audit_inputs["kalshi_paired_rows_matched_tickers"],
        "settled_side_rows_spread_le_0p05": audit_inputs["settled_side_rows_spread_le_0p05"],
        "aligned_pin_rows": audit_inputs["aligned_pin_rows"],
        "aligned_pin_dates": audit_inputs["aligned_pin_dates"],
        "aligned_pin_games": audit_inputs["aligned_pin_games"],
        "aligned_pin_tickers": audit_inputs["aligned_pin_tickers"],
        "aligned_rows_abs_delta_ge_1pp": int((primary.delta.abs() >= 0.01).sum()),
        "aligned_rows_abs_delta_ge_1pp_frac": float((primary.delta.abs() >= 0.01).mean()),
        "train_aligned_rows": int((primary.slate <= TRAIN_END).sum()),
        "test_aligned_rows": int((primary.slate >= TEST_START).sum()),
        "train_dates": int(primary.loc[primary.slate <= TRAIN_END, "slate"].nunique()),
        "test_dates": int(primary.loc[primary.slate >= TEST_START, "slate"].nunique()),
        "aligned_by_sport": {k: int(v) for k, v in primary.sport.value_counts().items()},
        "aligned_by_kind": {k: int(v) for k, v in primary.kind.value_counts().items()},
        "aligned_by_mtt_bucket": {k: int(v) for k, v in primary.mtt_grp.value_counts().items()},
        "counterargument_kalshi_already_moved": counter,
    },
    "threshold_selection": {
        "rule": f"train n>={MIN_TRAIN_N} and train dates>={MIN_TRAIN_DATES}; choose max flat-$1 fee-adjusted ROI; tie -> smaller X then strict lag",
        "grid": selection_grid,
        "selected_X_pp": SEL_X,
        "selected_lag": SEL_LAG,
        "selected_train": sel,
    },
    "primary_oos": primary_oos,
    "robustness": robust,
    "brier_logloss_comparisons": brier_compare,
    "feature_discovery": {
        "candidate_variables": {
            "f_rest_edge": "selected-team rest days minus opponent rest days from local nba/nhl/nfl games tables (schedule/fatigue/physicality); back-to-back prior excluded by using only previous game dates strictly before slate date",
            "f_rotation_conc": "prior-3-game top-3 player points share (rotation concentration / opportunity quality) from local nba_box_player_games and nhl_box_player_games; strictly prior games (shift 1, rolling 3)",
        },
        "coverage": feature_cov,
        "walk_forward_tests": feature_tests,
        "note": "Expanding ET-date walk-forward logistic incremental tests vs base Pinnacle logit; BH/Holm ledger includes feature cells.",
    },
    "multiplicity": mult,
    "primary_ledger_row": prim_cell,
    "ledger_summary": {
        "families": {f: int(sum(1 for r in ledger if r["family"] == f))
                     for f in sorted(set(r["family"] for r in ledger))},
        "top_positive_cells": sorted(
            [r for r in ledger if r["roi"] is not None and r["n"] >= 10],
            key=lambda r: -(r["roi"] or -9))[:12],
    },
    "frozen_evaluator": frozen_metrics,
    "blind_recompute": blind_result,
    "gates": gates,
    "artifacts": {
        "script": os.path.relpath(SCRIPT, ROOT),
        "report": os.path.relpath(OUT_MD, ROOT),
        "metrics_json": os.path.relpath(OUT_JSON, ROOT),
        "oos_preds_kept": False if verdict not in ("EDGE", "DEPLOYABLE FIX") else os.path.relpath(OUT_PREDS, ROOT),
    },
    "limitations": [
        "Book_game_snapshots_dec only spans Dec 1-26 2026 with sparse per-event snapshots (6-22 per event) and ~547 distinct snapshot_ts; prior-season Pinnacle/Circa game-line snapshots are absent, so prior-season F1/F2 walk-forward is N/A.",
        "Only exact cross-book selections match: Kalshi spread ladders are win-by-over thresholds while Pinnacle/Circa quote one main spread line; integer book lines and underdog positive spreads do not match, so 2,240 of 21,631 matched tickers have an exact book selection (and 605 of 1,094 Kalshi events match a book event).",
        f"Pinnacle/Circa snapshots are sparse and mostly unchanged between snapshots: only {100*float((primary.delta.abs() >= 0.01).mean()):.1f}% of aligned side rows show |delta| >= 1pp, so stale-signal cell counts are small (selected threshold test n={primary_oos.get('n')}, {primary_oos.get('n_dates')} ET dates < 15-date EDGE gate).",
        "No maker-ROI claim: the maker fill simulator and the fbq404 shadow_sim input were not available locally (shadow sim data absent); taker real-ask ROI only.",
        "No DNP issue for game lines; no SGP/RFQ pricing used; no SQLite opened.",
        "Kalshi game/spread/total price moves were measured with the previous Kalshi snapshot nearest the previous book snapshot; ~5-10 minute snapshot misalignment can attenuate staleness detection.",
    ],
    "hygiene": {
        "intermediate_dumps_deleted": True,
        "preds_csv_kept": False,
    },
}

OUT_JSON.write_text(json.dumps(san(artifact_meta), indent=2, allow_nan=False) + "\n")

# markdown report
L = []
L.append(f"# FBQ-847 — Pinnacle/Circa game-line moves as a lead signal for stale Kalshi game/spread/total asks")
L.append("")
L.append(f"Study: `{STUDY}` (child of W3-D27) · Generated: {artifact_meta['generated_at']} · Research only.")
L.append("")
L.append("## Verdict")
L.append(f"- **Verdict: {verdict}** (EDGE={artifact_meta['edge_true']}, DEPLOYABLE_FIX={artifact_meta['deployable_fix']}); confidence: **{artifact_meta['confidence']}**.")
L.append(f"- **Strongest counterargument first:** {artifact_meta['strongest_counterargument']}")
L.append(f"- Gate checks: {json.dumps(gates, sort_keys=True)}")
L.append("")
L.append("## Data & coverage (read-only; verified row counts)")
L.append(f"- Kalshi pregame snapshots: {audit_inputs['kalshi_pregame_snapshots_rows']:,} rows; book_game_snapshots_dec: {audit_inputs['book_game_snapshots_dec_rows']:,} rows (pinnacle {audit_inputs['book_pinnacle_rows']:,}, circasports {audit_inputs['book_circasports_rows']:,}); sharp_event_odds: {audit_inputs['sharp_event_odds_rows']:,} rows (pinnacle rows = {audit_inputs['sharp_event_odds_pinnacle_rows']}); results.jsonl: {audit_inputs['results_jsonl_lines']:,} lines / {audit_inputs['results_jsonl_finalized_tickers']:,} finalized tickers.")
L.append(f"- F3 guardrail audit: quote_time_log pregame valid {f3_cov['quote_time_log_tickers']:,} tickers / {f3_cov['quote_time_log_et_dates']} ET dates ({f3_cov['quote_time_log_date_min']}..{f3_cov['quote_time_log_date_max']}, {f3_cov['quote_time_log_rows_pregame_valid']:,} rows); joined with results.jsonl settled {f3_cov['joined_results_tickers']:,} tickers / {f3_cov['joined_results_et_dates']} ET dates; gate_pass={f3_cov['gate_pass']} (need 15+ dates, 23k+ legs).")
L.append(f"- Kalshi game-line event matching: {match_counts['ALL']['matched_events']}/{match_counts['ALL']['kalshi_events']} events ({match_counts['ALL']['matched_row_fraction']:.1%}); by sport " +
         ", ".join(f"{sp} {match_counts[sp]['matched_events']}/{match_counts[sp]['kalshi_events']}" for sp in ['NBA','NFL','NHL','NCAAB']) + ".")
L.append(f"- Matching loss: {match_counts['tickers_with_exact_book_selection']:,} of {match_counts['tickers_matched_to_book_event']:,} matched tickers have an exact Pinnacle/Circa selection ({match_counts['ticker_exact_selection_fraction']:.1%}); settled side rows with real asks and spread<=0.05 = {audit_inputs['settled_side_rows_spread_le_0p05']:,} ({audit_inputs['settled_side_rows_games']:,} games, {audit_inputs['settled_side_rows_dates']} ET dates); aligned to Pinnacle snapshot with previous snapshot = {audit_inputs['aligned_pin_rows']:,} rows ({audit_inputs['aligned_pin_dates']} ET dates, {audit_inputs['aligned_pin_games']} games).")
L.append("- Fixed split: train ET 2026-12-03..2026-12-12; test ET 2026-12-13..2026-12-26; no Nov 28-29 fitting; zero game overlap; ET slate_date via America/New_York.")
L.append("")
L.append("## Counterargument quantification")
L.append("- Kalshi ask already moved in the same direction as the Pinnacle move for most aligned snapshots; fraction moved up (>0 / >=1c) and stale (<=0) by move threshold:")
for k, v in counter.items():
    L.append(f"  - {k}: n={v['n']}, moved_up_frac={v['moved_up_frac']:.3f}, moved_up_ge_1c_frac={v['moved_up_ge_1c_frac']:.3f}, stale_le_0={v['stale_le_0']} ({v['stale_le_0_frac']:.3f}), median_ask_move={v['median_ask_move']:+.3f}")
L.append("")
L.append("## Threshold selection (fit on train ET dates only)")
L.append(f"- Rule: {artifact_meta['threshold_selection']['rule']}")
L.append(f"- Selected: X={SEL_X}pp, lag={SEL_LAG}; train n={sel['n']} over {sel['n_dates']} ET dates, train fee-adjusted flat-$1 ROI={fmt(sel['roi']*100,2) if sel['roi'] is not None else 'n/a'}%, hit={fmt(sel['hit'],3)}.")
L.append("- Train grid (flat-$1 fee-adjusted ROI, post fee; n / dates):")
for g in selection_grid:
    L.append(f"  - X={g['X_pp']} lag={g['lag']}: n={g['n']} dates={g['n_dates']} ROI={fmt((g['roi'] or 0)*100,2)}% hit={fmt(g['hit'],3)}")
L.append("")
L.append("## Primary OOS test result (selected threshold, real Kalshi asks, exact taker fee)")
L.append(f"- n={primary_oos.get('n')} bets over {primary_oos.get('n_dates')} ET dates / {primary_oos.get('n_games')} games; hit={fmt(primary_oos.get('hit_rate'),4)}; mean ask={fmt(primary_oos.get('ask_mean'),4)}; mean spread={fmt(primary_oos.get('spread_mean'),4)}.")
L.append(f"- Fee-adjusted flat-$1 ROI={fmt((primary_oos.get('roi_post_fee') or 0)*100,2)}% (pre-fee {fmt((primary_oos.get('roi_pre_fee') or 0)*100,2)}%); one-contract post-fee ROI={fmt((primary_oos.get('roi_one_contract_post_fee') or 0)*100,2)}%; P/L post fee=${fmt(primary_oos.get('pnl_post_fee_usd'),2)} on ${fmt(primary_oos.get('capital_post_fee_usd'),2)} capital.")
L.append(f"- Clustered 95% CI: ET-date [{fmt(primary_oos.get('ci_date_95',[None,None])[0],4)}, {fmt(primary_oos.get('ci_date_95',[None,None])[1],4)}]; game [{fmt(primary_oos.get('ci_game_95',[None,None])[0],4)}, {fmt(primary_oos.get('ci_game_95',[None,None])[1],4)}]; date/game p={fmt(primary_oos.get('p_used_roi'),4)}.")
pl = primary_oos.get("placebo") or {}
L.append(f"- Price-matched placebo (no sharp move, |delta|<X, ask within 2.5c): matched n={pl.get('n_matched')}, placebo ROI={fmt((pl.get('placebo_roi') or 0)*100,2) if pl.get('placebo_roi') is not None else 'n/a'}%, signal-minus-placebo diff={fmt((pl.get('diff_mean') or 0)*100,2) if pl.get('diff_mean') is not None else 'n/a'} pp, date CI [{fmt(pl.get('diff_ci_date',[None,None])[0],4)}, {fmt(pl.get('diff_ci_date',[None,None])[1],4)}], p={fmt(pl.get('diff_p_used'),4)}.")
L.append(f"- Model vs baselines on test panel: Brier Pinnacle={fmt(bc.get('brier_pinnacle_fair'),5)} calibrated={fmt(bc.get('brier_pinnacle_calibrated'),5)} vs Kalshi mid={fmt(bc.get('brier_kalshi_mid'),5)} / B1 close={fmt(bc.get('brier_b1_market_close'),5)} / ask={fmt(bc.get('brier_ask'),5)}; log-loss Pinnacle={fmt(bc.get('logloss_pinnacle_fair'),5)} calibrated={fmt(bc.get('logloss_pinnacle_calibrated'),5)} vs mid={fmt(bc.get('logloss_kalshi_mid'),5)} / close={fmt(bc.get('logloss_b1_market_close'),5)}.")
L.append(f"- Brier/logloss gating: beats_b1_close_brier={gates['beats_b1_market_close_brier']}, beats_kalshi_mid_brier={gates['beats_kalshi_mid_brier']}, beats_b1_close_logloss={gates['beats_b1_market_close_logloss']}, beats_kalshi_mid_logloss={gates['beats_kalshi_mid_logloss']}.")
L.append("")
L.append("## Split by sport and minutes_to_tip (OOS test, selected threshold)")
L.append("| sport | market | mtt_bucket | n | dates | ROI% | hit | p_used | placebo ROI% | diff pp |")
L.append("|---|---|---|---|---|---|---|---|---|---|")
for r in ledger:
    if r["family"] == "test_grid" and r["cell_id"].startswith(f"test_X{SEL_X}_lag{SEL_LAG}_pin_"):
        parts = r["cell_id"].split("_")
        sp, mkt, mb = parts[-3], parts[-2], parts[-1]
        if r["n"] == 0:
            continue
        plr = r.get("placebo_roi")
        dfv = r.get("placebo_diff_mean")
        L.append(f"| {sp} | {mkt} | {mb} | {r['n']} | {r['n_dates']} | {fmt((r['roi'] or 0)*100,2)} | {fmt(r['hit'],3)} | {fmt(r['p_used'],3)} | {fmt(plr*100,2) if plr is not None else 'n/a'} | {fmt(dfv*100,2) if dfv is not None else 'n/a'} |")
L.append("- Cells with n>0 shown; full grid (including empty cells) is in the metrics JSON ledger. Every OOS cell tested (grid, primary, robustness, feature ROI cells) was compared to a price-matched placebo (no sharp move |delta|<X, ask within 2.5c); values shown are placebo ROI% and signal-minus-placebo diff in pp.")
L.append("")
L.append("## Robustness: Circa / consensus sharp move and strict lag")
for src in ["circa", "cons", "strict_lag0"]:
    r = robust.get(src, {})
    L.append(f"- {src}: n={r.get('n')} dates={r.get('n_dates')} ROI={fmt((r.get('roi_post_fee') or 0)*100,2)}% hit={fmt(r.get('hit_rate'),3)} p_used={fmt(r.get('p_used_roi'),3)} train_n={r.get('train_n','n/a')} train_ROI={fmt((r.get('train_roi') or 0)*100,2) if r.get('train_roi') is not None else 'n/a'}%.")
L.append("")
L.append("## Feature discovery (>=2 new candidate variables from local box/games tables)")
L.append(f"- `f_rest_edge`: {artifact_meta['feature_discovery']['candidate_variables']['f_rest_edge']} (coverage: {feature_cov['f_rest_edge']['n_nonmissing']} rows, {feature_cov['f_rest_edge']['coverage_all']:.1%}).")
L.append(f"- `f_rotation_conc`: {artifact_meta['feature_discovery']['candidate_variables']['f_rotation_conc']} (coverage: {feature_cov['f_rotation_conc']['n_nonmissing']} rows, {feature_cov['f_rotation_conc']['coverage_all']:.1%}).")
for fname, ft in feature_tests.items():
    L.append(f"- WF test `{fname}`: test n={ft.get('n_test')} dates={ft.get('n_dates')} delta_Brier(feat-base)={fmt(ft.get('delta_brier_feat_minus_base'),5)} CI [{fmt(ft.get('delta_brier_ci_date',[None,None])[0],5)}, {fmt(ft.get('delta_brier_ci_date',[None,None])[1],5)}] p={fmt(ft.get('delta_brier_p_used'),4)}; delta_logloss={fmt(ft.get('delta_logloss_feat_minus_base'),5)} p={fmt(ft.get('delta_logloss_p_used'),4)}; signal ROI high={fmt((ft.get('signal_roi_high') or {}).get('roi') * 100 if (ft.get('signal_roi_high') or {}).get('roi') is not None else None,2)}% (n={(ft.get('signal_roi_high') or {}).get('n')}), low={fmt((ft.get('signal_roi_low') or {}).get('roi') * 100 if (ft.get('signal_roi_low') or {}).get('roi') is not None else None,2)}% (n={(ft.get('signal_roi_low') or {}).get('n')}).")
L.append("")
L.append("## Multiplicity (BH and Holm across every cell tested)")
L.append(f"- Ledger cells tested: {mult['n_cells_tested']} ({mult['n_cells_nonempty']} non-empty); BH q<=0.05: {mult['n_bh_q_le_0.05']}; Holm<=0.05: {mult['n_holm_le_0.05']}; positive-ROI cells with BH q<=0.05: {mult['n_positive_roi_cells_q_le_0.05']} / Holm: {mult['n_positive_roi_cells_holm_le_0.05']}.")
L.append(f"- Primary cell ledger row: n={prim_cell.get('n') if prim_cell else None}, ROI={fmt((prim_cell or {}).get('roi') * 100 if (prim_cell or {}).get('roi') is not None else None,2)}%, BH q={fmt((prim_cell or {}).get('bh_q'),4)}, Holm={fmt((prim_cell or {}).get('holm_p'),4)}.")
L.append("")
L.append("## Frozen evaluator / blind recompute / artifacts / hygiene")
if frozen_metrics and "n" in frozen_metrics:
    L.append(f"- frozen_evaluator (primary OOS test, taker, flat-$1): n={frozen_metrics.get('n')}, ROI post fee={fmt(frozen_metrics.get('roi_post_fee'),4)}, ROI pre fee={fmt(frozen_metrics.get('roi_pre_fee'),4)}, hit={fmt(frozen_metrics.get('hit_rate'),4)}, Brier={fmt(frozen_metrics.get('brier'),5)}, logloss={fmt(frozen_metrics.get('log_loss'),5)}, Brier skill vs market={fmt(frozen_metrics.get('brier_skill_vs_market'),5)}.")
else:
    L.append("- frozen_evaluator: not available / primary OOS n=0.")
if blind_result:
    L.append(f"- blind_recompute: rc={blind_result.get('rc')}, result={blind_result.get('result')}, reproduction_ok={blind_result.get('reproduction_ok')}, promotion_edge={blind_result.get('promotion_edge')}, brier_skill_vs_market={fmt(blind_result.get('brier_skill_vs_market'),5)}, n_recomputed={blind_result.get('n_recomputed')}; notes={blind_result.get('edge_notes')}.")
L.append(f"- Artifacts: `research/freebuff_runs/{STEM}.md`, `research/freebuff_runs/{STEM}.json`, `research/freebuff_runs/{STEM}.py`; OOS predictions CSV kept only if EDGE/DEPLOYABLE FIX (not kept for {verdict}).")
L.append("- Guardrails: translated_main_fair used=0; real Kalshi asks only; spread<=0.05; exact ceil taker fee; ET slate_date via America/New_York; Nov 28-29 excluded; no SQLite opened/written; no maker-ROI claim; no bets/RFQs/trading API calls; no secrets; no live processes touched; no git commit/push; intermediate prediction dumps deleted.")
L.append("")
L.append("## Limitations")
for lim in artifact_meta["limitations"]:
    L.append(f"- {lim}")
L.append("")
OUT_MD.write_text("\n".join(L) + "\n")
log("wrote report/json")

# clean intermediate work pickles (non-artifact dumps)
for p in list(WORK.glob("*.pkl")) + list(WORK.glob("*_probe*.py")):
    try:
        p.unlink()
    except Exception:
        pass
# also remove temp side pickles from probes
for p in WORK.glob("_*_tmp.pkl"):
    try:
        p.unlink()
    except Exception:
        pass
log("done; elapsed", round(time.time() - T0, 1))
print(json.dumps(san({
    "verdict": verdict, "edge_true": bool(edge), "deployable_fix": bool(deploy_fix),
    "sel_X": SEL_X, "sel_lag": SEL_LAG,
    "primary_oos_n": primary_oos.get("n"), "primary_oos_dates": primary_oos.get("n_dates"),
    "primary_oos_roi": primary_oos.get("roi_post_fee"),
    "primary_oos_ci_date": primary_oos.get("ci_date_95"),
    "primary_oos_ci_game": primary_oos.get("ci_game_95"),
    "primary_oos_placebo_diff": (primary_oos.get("placebo") or {}).get("diff_mean"),
    "mult": mult, "gates": gates,
    "report": str(OUT_MD), "json": str(OUT_JSON),
}), indent=2))
