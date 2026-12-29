#!/usr/bin/env python3
"""FBQ-848: Kalshi-vs-Pinnacle level divergence by liquidity regime.

Child of W3-D27. Research only. Read-only shared inputs; writes only inside
research/freebuff_runs/. No SQLite opened. No bets/RFQs/trading API calls.
No live daemon/model edits. No git commit/push.

Question: In thin Kalshi regimes (ask-bid >= 4c, far from tip), is the
Pinnacle-implied probability more accurate than the Kalshi mid? In liquid
regimes (small spread) is there no difference? And can following Pinnacle
where it diverges from the Kalshi mid produce positive fee-adjusted taker
ROI at real Kalshi asks within the spread <= 0.05 guardrail?

Data (read-only, verified row/col counts in audit):
  kalshi_pregame_snapshots.parquet (Kalshi pregame snapshot quotes)
  book_game_snapshots_dec.parquet (game-level book quotes incl. pinnacle/circa)
  sharp_event_odds.parquet (no pinnacle; audit only for this study)
  results.jsonl / nba_games / nhl_games / nfl_games / *_box_player_games
  (box/games used only for new feature discovery variables)

Fixed split: train ET slate_date 2026-12-03..2026-12-12;
test ET slate_date 2026-12-13..2026-12-26 (expanding by ET date);
zero game overlap. No Nov 28-29 fitting.

Exact taker fee: ceil(0.07*p*(1-p)*100)/100 per contract.
Real Kalshi asks only; no synthetic fair==ask rows are used for ROI.
Fee-adjusted ROI cells gate on spread <= 0.05 and real asks.
"""
import os
import sys
import re
import json
import math
import time
import unicodedata
import warnings
from pathlib import Path
from datetime import datetime, date

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.special import expit
from scipy import stats

warnings.filterwarnings("ignore")

T0 = time.time()
CUTOFF_ET = "2026-12-26"
TRAIN_END = "2026-12-12"
TEST_START = "2026-12-13"
SEED = 20261227
FEE_MULT = 0.07


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


# ---------------------------------------------------------------------------
# environment / file resolution
# ---------------------------------------------------------------------------
HERE = Path(__file__).resolve().parent
LOCAL_RUNS = HERE
LOCAL_B19 = HERE.parent / "runpod_gpu/batch19_build/data"
LOCAL_RESULTS = HERE.parent / "forward_tracker/results.jsonl"

IN_DIR = os.environ.get("AGENT37_INPUT_DIR")
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(LOCAL_RUNS)))
OUT_DIR.mkdir(parents=True, exist_ok=True)


def find_file(name):
    if IN_DIR:
        for root, _dirs, files in os.walk(IN_DIR):
            if name in files:
                return os.path.join(root, name)
    # local fallbacks
    for base in (LOCAL_B19, LOCAL_RUNS, LOCAL_RESULTS.parent):
        p = Path(base) / name
        if p.exists():
            return str(p)
    raise FileNotFoundError(name)


# ---------------------------------------------------------------------------
# san / math helpers
# ---------------------------------------------------------------------------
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
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (pd.Timestamp, datetime, date)):
        return str(o)
    if isinstance(o, (np.ndarray,)):
        return [san(v) for v in o.tolist()]
    return o


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-5, 1 - 1e-5)
    return np.log(p / (1 - p))


def sig(z):
    return expit(np.clip(np.asarray(z, dtype=float), -30.0, 30.0))


def fit_logit(X, y, l2=1e-6, offset=None, pen_vec=None, maxiter=200):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    off = np.zeros(len(y)) if offset is None else np.asarray(offset, dtype=float)
    k = X.shape[1]
    if pen_vec is None:
        pen = np.full(k, l2, dtype=float)
        pen[0] = 0.0
    else:
        pen = np.asarray(pen_vec, dtype=float)
    w = np.zeros(k, dtype=float)
    for _ in range(maxiter):
        z = X @ w + off
        loss = float(np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * np.dot(pen * w, w))
        p = expit(np.clip(z, -30.0, 30.0))
        W = np.maximum(p * (1.0 - p), 1e-9)
        g = X.T @ (y - p) - pen * w
        H = X.T @ (X * W[:, None]) + np.diag(pen)
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        a = 1.0
        wn = w + step
        for _ls in range(40):
            wn = w + a * step
            zn = X @ wn + off
            ln = float(np.sum(np.logaddexp(0.0, zn) - y * zn) + 0.5 * np.dot(pen * wn, wn))
            if ln <= loss + 1e-11:
                break
            a *= 0.5
        w = wn
        if np.max(np.abs(a * step)) < 1e-9:
            break
    return w


def cluster_inf(X, y, w, clusters, offset=None, l2=1e-6):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    k = X.shape[1]
    off = np.zeros(len(y)) if offset is None else np.asarray(offset, dtype=float)
    z = X @ w + off
    p = expit(np.clip(z, -30.0, 30.0))
    r = y - p
    W = np.maximum(p * (1 - p), 1e-12)
    pen = np.full(k, l2, dtype=float)
    pen[0] = 0.0
    bread = X.T @ (X * W[:, None]) + np.diag(pen)
    try:
        binv = np.linalg.inv(bread)
    except Exception:
        binv = np.linalg.pinv(bread)
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    G = len(uniq)
    S = np.zeros((G, k), dtype=float)
    np.add.at(S, codes, X * r[:, None])
    meat = S.T @ S
    cov = binv @ meat @ binv
    if G > 1:
        cov = cov * (G / (G - 1.0)) * ((len(y) - 1.0) / max(len(y) - k, 1.0))
    se = np.sqrt(np.maximum(np.diag(cov), 0.0))
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(se > 0, w / se, 0.0)
    pval = np.where(se > 0, 2.0 * stats.t.sf(np.abs(t), df=max(G - 1, 1)), 1.0)
    return {"se": se, "t": t, "p": pval, "n_clusters": int(G)}


def loss_vec(p, y, kind):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    if kind == "brier":
        return (p - y) ** 2
    if kind == "logloss":
        return -(y * np.log(p) + (1 - y) * np.log(1 - p))
    raise ValueError(kind)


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


def cluster_boot_ci(d, clusters, B=1000, seed=SEED):
    d = np.asarray(d, dtype=float)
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
        num = sums[idx].sum(axis=1)
        den = cnts[idx].sum(axis=1)
        stats_b[pos:pos + m] = np.where(den > 0, num / den, np.nan)
        pos += m
    stats_b = stats_b[np.isfinite(stats_b)]
    if len(stats_b) == 0:
        return None, None
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    return float(lo), float(hi)


def delta_stats(d, games, dates, boot=False, B=800, seed=SEED):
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
        lo, hi = cluster_boot_ci(d, dates, B=B, seed=seed)
        out["ci_date_lo"], out["ci_date_hi"] = lo, hi
        lo, hi = cluster_boot_ci(d, games, B=B, seed=seed + 1)
        out["ci_game_lo"], out["ci_game_hi"] = lo, hi
    return out


def roi_bootstrap(profit, capital, clusters, B=1000, seed=SEED):
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    C = len(uniq)
    if C < 2:
        return None, None, None
    num = np.bincount(codes, weights=profit, minlength=C)
    den = np.bincount(codes, weights=capital, minlength=C)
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


def taker_fee_vec(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(FEE_MULT * p * (1 - p) * 100.0 - 1e-12) / 100.0


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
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


# ---------------------------------------------------------------------------
# parsing helpers (same conventions as W3-D27 parent)
# ---------------------------------------------------------------------------
MONTHS = {m: i for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
EV_RE = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})(\d{4})?([A-Z0-9]+)$")
PRO_TEAMS = {
    "NBA": ["ATL", "BOS", "BKN", "CHA", "CHI", "CLE", "DAL", "DEN", "DET", "GSW", "HOU", "IND", "LAC",
            "LAL", "MEM", "MIA", "MIL", "MIN", "NOP", "NYK", "OKC", "ORL", "PHI", "PHX", "POR", "SAC",
            "SAS", "TOR", "UTA", "WAS"],
    "NHL": ["ANA", "BOS", "BUF", "CGY", "CAR", "CHI", "COL", "CBJ", "DAL", "DET", "EDM", "FLA", "LA", "MIN",
            "MTL", "NSH", "NJ", "NYI", "NYR", "OTT", "PHI", "PIT", "SJ", "SEA", "STL", "TB", "TOR", "UTA",
            "VAN", "VGK", "WSH", "WPG"],
    "NFL": ["ARI", "ATL", "BAL", "BUF", "CAR", "CHI", "CIN", "CLE", "DAL", "DEN", "DET", "GB", "HOU", "IND",
            "JAC", "KC", "LV", "LAC", "LAR", "MIA", "MIN", "NE", "NO", "NYG", "NYJ", "PHI", "PIT", "SF",
            "SEA", "TB", "TEN", "WAS"],
}
ALIAS = {
    "NBA": {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"},
    "NHL": {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"},
    "NFL": {"JAX": "JAC", "WSH": "WAS", "LA": "LAR"},
}


def kcode(sport, c):
    c = str(c).strip().upper()
    return ALIAS.get(sport, {}).get(c, c)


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
    for pre, sp in (("KXNCAAMB", "NCAAB"), ("KXNCAAF", "NCAAF"), ("KXNBA", "NBA"), ("KXNHL", "NHL"),
                    ("KXNFL", "NFL"), ("KXMLB", "MLB")):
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
    out = {"series": series, "sport": sport, "kind": kind, "ev": ev, "date": d, "teams": teams,
           "sel_team": None, "subj": None, "thr": None}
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
    else:
        out["subj"] = rest[0]
        if len(rest) >= 2:
            try:
                out["thr"] = float(rest[-1])
            except Exception:
                out["thr"] = None
        codes = PRO_TEAMS.get(sport, [])
        for c in sorted(codes, key=len, reverse=True):
            if str(rest[0]).startswith(c):
                out["sel_team"] = c
                break
    return out


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9 ]", " ", s).strip()


NBA_FULL = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN", "Charlotte Hornets": "CHA",
    "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE", "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN",
    "Detroit Pistons": "DET", "Golden State Warriors": "GSW", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM", "Miami Heat": "MIA",
    "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN", "New Orleans Pelicans": "NOP", "New York Knicks": "NYK",
    "Oklahoma City Thunder": "OKC", "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX",
    "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SAS", "Toronto Raptors": "TOR",
    "Utah Jazz": "UTA", "Washington Wizards": "WAS"}
NFL_FULL = {
    "Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL", "Buffalo Bills": "BUF",
    "Carolina Panthers": "CAR", "Chicago Bears": "CHI", "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE",
    "Dallas Cowboys": "DAL", "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
    "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAC", "Kansas City Chiefs": "KC",
    "Las Vegas Raiders": "LV", "Los Angeles Chargers": "LAC", "Los Angeles Rams": "LAR", "Miami Dolphins": "MIA",
    "Minnesota Vikings": "MIN", "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
    "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT", "San Francisco 49ers": "SF",
    "Seattle Seahawks": "SEA", "Tampa Bay Buccaneers": "TB", "Tennessee Titans": "TEN", "Washington Commanders": "WAS"}
NHL_FULL = {
    "Anaheim Ducks": "ANA", "Boston Bruins": "BOS", "Buffalo Sabres": "BUF", "Calgary Flames": "CGY",
    "Carolina Hurricanes": "CAR", "Chicago Blackhawks": "CHI", "Colorado Avalanche": "COL", "Columbus Blue Jackets": "CBJ",
    "Dallas Stars": "DAL", "Detroit Red Wings": "DET", "Edmonton Oilers": "EDM", "Florida Panthers": "FLA",
    "Los Angeles Kings": "LA", "Minnesota Wild": "MIN", "Montréal Canadiens": "MTL", "Nashville Predators": "NSH",
    "New Jersey Devils": "NJ", "New York Islanders": "NYI", "New York Rangers": "NYR", "Ottawa Senators": "OTT",
    "Philadelphia Flyers": "PHI", "Pittsburgh Penguins": "PIT", "San Jose Sharks": "SJ", "Seattle Kraken": "SEA",
    "St Louis Blues": "STL", "Tampa Bay Lightning": "TB", "Toronto Maple Leafs": "TOR", "Utah Hockey Club": "UTA",
    "Utah Mammoth": "UTA", "Vancouver Canucks": "VAN", "Vegas Golden Knights": "VGK", "Washington Capitals": "WSH",
    "Winnipeg Jets": "WPG"}
FULL2CODE = {
    "nba": {norm_name(k): v for k, v in NBA_FULL.items()},
    "nfl": {norm_name(k): v for k, v in NFL_FULL.items()},
    "nhl": {norm_name(k): v for k, v in NHL_FULL.items()},
}


def code_name_score(code, name):
    code = re.sub(r"[^A-Z]", "", str(code).upper())
    n = norm_name(name)
    words = [w for w in n.split() if w]
    if not code or not words:
        return 0
    initials = "".join(w[0] for w in words)
    full = "".join(words)
    if code == initials:
        return 100
    if code in full:
        return 90

    def subseq(c, s):
        it = iter(s)
        return all(ch in it for ch in c)

    if subseq(code, initials):
        return 80
    if subseq(code, full):
        return 65
    if code[0] == initials[0]:
        return 35
    return 0


# ---------------------------------------------------------------------------
# time helpers
# ---------------------------------------------------------------------------
def ts_ns_scalar(x):
    t = pd.Timestamp(x)
    if t.tzinfo is None:
        t = t.tz_localize("UTC")
    return int(t.tz_convert("UTC").as_unit("ns").value)


def ts_ns_series(s):
    t = pd.to_datetime(s, utc=True, errors="coerce")
    return t.astype("datetime64[ns, UTC]").astype("int64")


def american_imp(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p > 0, 100.0 / (p + 100.0), np.where(p < 0, (-p) / (-p + 100.0), np.nan))


def et_date_from_utc(series):
    t = pd.to_datetime(series, utc=True, errors="coerce")
    return t.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# 1. Load Kalshi
# ---------------------------------------------------------------------------
log("loading kalshi pregame snapshots")
kcols = ["snapshot_id", "sport", "series", "ticker", "game_start_utc", "minutes_to_tip", "pregame",
         "side", "bid", "ask", "market_status"]
k = pd.read_parquet(find_file("kalshi_pregame_snapshots.parquet"), columns=kcols)
audit_inputs = {
    "kalshi_pregame_snapshots_rows": int(len(k)),
    "kalshi_pregame_snapshots_cols": list(k.columns),
}
for c in ["snapshot_id", "sport", "series", "ticker", "side", "game_start_utc", "market_status"]:
    k[c] = k[c].astype(str)
k["bid"] = pd.to_numeric(k["bid"], errors="coerce")
k["ask"] = pd.to_numeric(k["ask"], errors="coerce")
k = k[k["pregame"].astype(bool) & (pd.to_numeric(k["minutes_to_tip"], errors="coerce") > 0)].copy()
k["snap_ts"] = pd.to_datetime(k["snapshot_id"], format="%Y%m%dT%H%MZ", utc=True, errors="coerce")
k["start"] = pd.to_datetime(k["game_start_utc"], utc=True, errors="coerce")
k = k[k["snap_ts"].notna() & k["start"].notna()].copy()
k["slate_date"] = k["start"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
k = k[(k["slate_date"] <= CUTOFF_ET) & (k["snap_ts"] < k["start"])].copy()
log("kalshi rows after pregame/cutoff", len(k), "tickers", k["ticker"].nunique())

yes = k[k["side"].str.lower() == "yes"][["snapshot_id", "ticker", "bid", "ask"]].rename(
    columns={"bid": "yes_bid", "ask": "yes_ask"})
no = k[k["side"].str.lower() == "no"][["snapshot_id", "ticker", "bid", "ask"]].rename(
    columns={"bid": "no_bid", "ask": "no_ask"})
yes = yes.drop_duplicates(["snapshot_id", "ticker"])
no = no.drop_duplicates(["snapshot_id", "ticker"])
w = yes.merge(no, on=["snapshot_id", "ticker"], how="inner")
w = w[(w["yes_ask"] > 0) & (w["yes_ask"] < 1) & (w["no_ask"] > 0) & (w["no_ask"] < 1)].copy()
log("kalshi paired snapshot quotes", len(w))

# ticker metadata (all tickers in paired quotes)
tickers = w["ticker"].drop_duplicates().tolist()
metas = {}
rows_m = []
for t in tickers:
    m = parse_ticker(t)
    if m is None:
        continue
    m["ticker"] = t
    metas[t] = m
    rows_m.append(m)
meta = pd.DataFrame(rows_m)
smap = k.drop_duplicates("ticker").set_index("ticker")[["start", "slate_date"]]
meta = meta.join(smap, on="ticker")
meta["start_ns"] = ts_ns_series(meta["start"])

w["snap_ts"] = pd.to_datetime(w["snapshot_id"], format="%Y%m%dT%H%MZ", utc=True)
w["snap_ns"] = ts_ns_series(w["snap_ts"])
w = w.join(smap, on="ticker")
w["tip_ns"] = ts_ns_series(w["start"])
w["minutes_to_tip"] = (w["tip_ns"] - w["snap_ns"]) / 60e9

# last pregame Kalshi mid per ticker-side (B1_market_close)
last_k = w.sort_values("snap_ns").groupby("ticker", sort=False).tail(1)
last_kalshi = {}
for r in last_k.itertuples(index=False):
    mid_yes = (r.yes_bid + r.yes_ask) / 2.0
    last_kalshi[r.ticker] = {"yes_mid": mid_yes, "no_mid": 1.0 - mid_yes, "snap_ns": int(r.snap_ns)}

# ---------------------------------------------------------------------------
# 2. Event metadata + matching to book_game_snapshots_dec
# ---------------------------------------------------------------------------
log("building event metadata / matching to book events")
ev_meta = meta.drop_duplicates(["sport", "ev"])[["sport", "ev", "slate_date", "start_ns"]].copy()
ev_meta = ev_meta[ev_meta["sport"].notna()].copy()
sel_codes = meta[meta["kind"].isin(["moneyline", "spread"]) & meta["sel_team"].notna()]
code_sets = sel_codes.groupby(["sport", "ev"])["sel_team"].apply(lambda s: tuple(sorted(set(str(x) for x in s))))
codes_map = {}
for r in ev_meta.itertuples(index=False):
    key = (r.sport, r.ev)
    codes = code_sets.get(key)
    if codes is None or len(codes) < 2:
        a, b = split_teams(parse_event(r.ev)[1], r.sport)
        codes = (a, b) if a and b else None
    codes_map[key] = codes
ev_meta["codes"] = [codes_map.get((r.sport, r.ev)) for r in ev_meta.itertuples(index=False)]
ev_meta["raw_teams"] = [parse_event(e)[1] for e in ev_meta["ev"]]
ev_codes = {(r.sport, r.ev): r.codes for r in ev_meta.itertuples(index=False)}

book_meta = pd.read_parquet(find_file("book_game_snapshots_dec.parquet"),
                            columns=["sport", "event_id", "commence_time", "home_team", "away_team"])
book_meta = book_meta.drop_duplicates("event_id").copy()
for c in ["sport", "event_id", "home_team", "away_team"]:
    book_meta[c] = book_meta[c].astype(str)
book_meta["comm"] = pd.to_datetime(book_meta["commence_time"], utc=True, errors="coerce")
book_meta = book_meta[book_meta["comm"].notna()].copy()
book_meta["et_date"] = et_date_from_utc(book_meta["comm"])
book_meta = book_meta[book_meta["et_date"] <= CUTOFF_ET].copy()
book_meta["comm_ns"] = ts_ns_series(book_meta["comm"])
book_meta["away_n"] = book_meta["away_team"].map(norm_name)
book_meta["home_n"] = book_meta["home_team"].map(norm_name)
book_meta["code_a"] = [FULL2CODE.get(sp, {}).get(nm) for sp, nm in zip(book_meta["sport"], book_meta["away_n"])]
book_meta["code_h"] = [FULL2CODE.get(sp, {}).get(nm) for sp, nm in zip(book_meta["sport"], book_meta["home_n"])]
book_meta["codes"] = [frozenset([a, h]) if a and h else None for a, h in zip(book_meta["code_a"], book_meta["code_h"])]
log("book events <=cutoff", len(book_meta))


def match_events(ev_df, target_df, sport):
    sub = ev_df[ev_df["sport"] == sport]
    tgt = target_df[target_df["sport"] == sport.lower()].sort_values("comm_ns").reset_index(drop=True)
    if len(tgt) == 0:
        return {}
    arr = tgt["comm_ns"].values
    tol = 10 if sport == "NCAAB" else 30
    out = {}
    for r in sub.itertuples(index=False):
        codes = r.codes
        if codes is None or len(codes) != 2:
            continue
        i = int(np.searchsorted(arr, r.start_ns))
        cands = [j for j in (i - 1, i) if 0 <= j < len(tgt)]
        best = None
        for j in cands:
            dt = abs(r.start_ns - arr[j]) / 60e9
            if dt > tol:
                continue
            trow = tgt.iloc[j]
            if sport != "NCAAB":
                if trow["codes"] is None or set(codes) != set(trow["codes"]):
                    continue
                a_code, h_code = trow["code_a"], trow["code_h"]
                c2f = {a_code: trow["away_team"], h_code: trow["home_team"]}
                sc = 200
            else:
                c1, c2 = codes
                s1 = code_name_score(c1, trow["away_team"]) + code_name_score(c2, trow["home_team"])
                s2 = code_name_score(c1, trow["home_team"]) + code_name_score(c2, trow["away_team"])
                if s1 >= s2:
                    sc = s1
                    c2f = {c1: trow["away_team"], c2: trow["home_team"]}
                else:
                    sc = s2
                    c2f = {c1: trow["home_team"], c2: trow["away_team"]}
                if sc < 40:
                    continue
            if best is None or dt < best[2] or (dt == best[2] and sc > best[3]):
                best = (trow["event_id"], c2f, dt, sc, trow["comm_ns"])
        if best is not None:
            out[r.ev] = {"event_id": best[0], "c2f": best[1], "dt_min": float(best[2]),
                         "score": float(best[3]), "comm_ns": int(best[4])}
    return out


matches_book = {}
for sp in ["NBA", "NFL", "NHL", "NCAAB"]:
    mb = match_events(ev_meta, book_meta, sp)
    n_ev = int((ev_meta["sport"] == sp).sum())
    log("event match", sp, "kalshi", n_ev, "book", len(mb))
    for ev, v in mb.items():
        matches_book[(sp, ev)] = v

# ---------------------------------------------------------------------------
# 3. Outcomes / grading (game-level only)
# ---------------------------------------------------------------------------
log("loading outcomes and games")
results = {}
with open(find_file("results.jsonl")) as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get("status") == "finalized" and d.get("result") in ("yes", "no"):
            results[d["ticker"]] = 1 if d["result"] == "yes" else 0

scores = {}


def add_scores(sp, date_str, home, away, hs, as_):
    if pd.isna(hs) or pd.isna(as_):
        return
    h, a = kcode(sp, home), kcode(sp, away)
    scores[(sp, str(date_str)[:10], frozenset([h, a]))] = {h: float(hs), a: float(as_)}


g = pd.read_parquet(find_file("nba_games.parquet"), columns=["date", "away", "home", "away_score", "home_score"])
g["date"] = g["date"].astype(str).str[:10]
g = g[g["date"] <= CUTOFF_ET]
for r in g.itertuples(index=False):
    add_scores("NBA", r.date, r.home, r.away, r.home_score, r.away_score)

g = pd.read_parquet(find_file("nhl_games.parquet"), columns=["date", "start_utc", "away", "home", "away_score", "home_score"])
etn = et_date_from_utc(g["start_utc"])
g["date_et"] = etn.where(etn.notna(), g["date"].astype(str).str[:10])
g = g[g["date_et"] <= CUTOFF_ET]
for r in g.itertuples(index=False):
    add_scores("NHL", r.date_et, r.home, r.away, r.home_score, r.away_score)

g = pd.read_parquet(find_file("nfl_games.parquet"), columns=["gameday", "away_team", "home_team", "away_score", "home_score"])
g["gameday"] = g["gameday"].astype(str).str[:10]
g = g[g["gameday"] <= CUTOFF_ET]
for r in g.itertuples(index=False):
    add_scores("NFL", r.gameday, r.home_team, r.away_team, r.home_score, r.away_score)

# metadata for game tickers only
game_meta = meta[meta["kind"].isin(["moneyline", "spread", "total"]) &
                 meta["sport"].isin(["NBA", "NFL", "NHL", "NCAAB"])].copy()
game_meta["codes"] = [ev_codes.get((r.sport, r.ev)) for r in game_meta.itertuples(index=False)]
game_meta["book_eid"] = [matches_book.get((r.sport, r.ev), {}).get("event_id")
                         for r in game_meta.itertuples(index=False)]
game_meta["c2f"] = [matches_book.get((r.sport, r.ev), {}).get("c2f")
                    for r in game_meta.itertuples(index=False)]
game_meta["match_dt"] = [matches_book.get((r.sport, r.ev), {}).get("dt_min")
                         for r in game_meta.itertuples(index=False)]
game_meta = game_meta[game_meta["book_eid"].notna()].copy()
log("game tickers matched to book events", len(game_meta))


def grade_ticker(row):
    t = row.ticker
    if t in results:
        return int(results[t]), "results"
    a, b = split_teams(parse_event(row.ev)[1], row.sport)
    s = scores.get((row.sport, row.date, frozenset([a, b]))) if a and b else None
    if s is not None:
        if row.kind == "total":
            if row.thr is not None:
                return int(sum(s.values()) >= float(row.thr)), "score"
        elif row.sel_team in s:
            ts = s[row.sel_team]
            oth = [v for k2, v in s.items() if k2 != row.sel_team][0]
            if row.kind == "moneyline":
                return int(ts > oth), "score"
            if row.kind == "spread" and row.thr is not None:
                return int(ts - oth >= float(row.thr)), "score"
    return None, None


grad_rows = []
for r in game_meta.itertuples(index=False):
    yh, src = grade_ticker(r)
    grad_rows.append((r.ticker, yh, src))
grades = pd.DataFrame(grad_rows, columns=["ticker", "yes_hit", "grade_src"])
grades["yes_hit"] = pd.to_numeric(grades["yes_hit"], errors="coerce")
grade_map = grades.set_index("ticker")[["yes_hit", "grade_src"]].to_dict("index")
grade_summary = (game_meta[["ticker", "sport", "kind"]].merge(grades, on="ticker", how="left")
                 .assign(gs=lambda x: x["grade_src"].fillna("missing"))
                 .groupby(["sport", "kind", "gs"]).size().reset_index(name="n").to_dict("records"))
log("grade coverage", int(grades["yes_hit"].notna().sum()), "of", len(grades))

# ---------------------------------------------------------------------------
# 4. De-vig book_game_snapshots_dec
# ---------------------------------------------------------------------------
log("loading book_game snapshots")
bcols = ["sport", "snapshot_ts", "event_id", "commence_time", "home_team", "away_team",
         "bookmaker", "market", "outcome", "point", "price"]
bg = pd.read_parquet(find_file("book_game_snapshots_dec.parquet"), columns=bcols)
audit_inputs["book_game_snapshots_dec_rows"] = int(len(bg))
audit_inputs["book_game_snapshots_dec_cols"] = list(bcols)
for c in ["sport", "event_id", "home_team", "away_team", "bookmaker", "market", "outcome"]:
    bg[c] = bg[c].astype(str)
bg["snap_ts"] = pd.to_datetime(bg["snapshot_ts"], utc=True, errors="coerce")
bg["comm"] = pd.to_datetime(bg["commence_time"], utc=True, errors="coerce")
bg["et_date"] = et_date_from_utc(bg["comm"])
bg = bg[(bg["et_date"] <= CUTOFF_ET) & bg["snap_ts"].notna() & bg["comm"].notna() &
        (bg["snap_ts"] < bg["comm"])].copy()
bg = bg[bg["sport"].isin(["nba", "nfl", "nhl", "ncaab"]) &
        bg["market"].isin(["h2h", "spreads", "totals"])].copy()
bg["imp"] = american_imp(bg["price"])
bg = bg[bg["imp"].notna() & (bg["imp"] > 0)].copy()
bg["point"] = pd.to_numeric(bg["point"], errors="coerce").fillna(-9999.0).round(2)
bg["snap_ns"] = ts_ns_series(bg["snap_ts"])
gcols = ["sport", "event_id", "snap_ts", "bookmaker", "market"]
grp = bg.groupby(gcols, observed=True)
bg["n"] = grp["imp"].transform("count")
bg["nuniq"] = grp["outcome"].transform("nunique")
bg["sumimp"] = grp["imp"].transform("sum")
bg = bg[(bg["n"] == 2) & (bg["nuniq"] == 2)].copy()
bg["fair"] = bg["imp"] / bg["sumimp"]
log("book de-vig rows", len(bg))

book_keys = ["sport", "event_id", "snap_ts", "market", "outcome", "point"]
gmed = bg.groupby(book_keys, observed=True)["fair"].median().rename("fair_med").reset_index()
gcnt = bg.groupby(book_keys, observed=True)["fair"].size().rename("n_books").reset_index()
book_cons = gmed.merge(gcnt, on=book_keys, how="left")
pin = (bg[bg["bookmaker"] == "pinnacle"].groupby(book_keys, observed=True)["fair"]
       .median().rename("fair_pin").reset_index())
cir = (bg[bg["bookmaker"] == "circasports"].groupby(book_keys, observed=True)["fair"]
       .median().rename("fair_circa").reset_index())
book_cons = book_cons.merge(pin, on=book_keys, how="left").merge(cir, on=book_keys, how="left")
book_cons["snap_ns"] = ts_ns_series(book_cons["snap_ts"])
log("book consensus rows", len(book_cons), "pinnacle-covered rows", int(book_cons["fair_pin"].notna().sum()))

matched_eids = set(game_meta["book_eid"])
bc = book_cons[book_cons["event_id"].isin(matched_eids)].copy()
bc_idx = {}
book_times = {}
for r in bc.itertuples(index=False):
    kk = (r.event_id, int(r.snap_ns), r.market, r.outcome, round(float(r.point), 2))
    bc_idx[kk] = (r.fair_med, r.n_books, r.fair_pin, r.fair_circa)
    book_times.setdefault(r.event_id, set()).add(int(r.snap_ns))
book_times = {e: np.array(sorted(v), dtype="int64") for e, v in book_times.items()}

# last (closing) book consensus per key for reference
bc_sorted = bc.sort_values("snap_ts")
bc_last = bc_sorted.groupby(["event_id", "market", "outcome", "point"], observed=True).tail(1)
bc_last_idx = {}
for r in bc_last.itertuples(index=False):
    bc_last_idx[(r.event_id, r.market, r.outcome, round(float(r.point), 2))] = (
        r.fair_pin if pd.notna(r.fair_pin) else np.nan,
        r.fair_med if pd.notna(r.fair_med) else np.nan)
log("book events with consensus snapshots", len(book_times))

# audit sharp_event_odds (no pinnacle expected)
log("auditing sharp_event_odds")
seo_path = find_file("sharp_event_odds.parquet")
seo_schema = pq.ParquetFile(seo_path).schema_arrow
seo = pd.read_parquet(seo_path, columns=["bookmaker"])
audit_inputs["sharp_event_odds_rows"] = int(pq.ParquetFile(seo_path).metadata.num_rows)
audit_inputs["sharp_event_odds_cols"] = list(seo_schema.names)
audit_inputs["sharp_event_odds_pinnacle_rows"] = int((seo["bookmaker"].astype(str).str.lower() == "pinnacle").sum())
audit_inputs["sharp_event_odds_books"] = sorted(seo["bookmaker"].astype(str).str.lower().unique().tolist())
del seo

# ---------------------------------------------------------------------------
# 5. Build snapshot-level and side-level panel (all synchronized snapshots)
# ---------------------------------------------------------------------------
log("building synchronized Kalshi-Pinnacle snapshot panel")
w_game = w[w["ticker"].isin(set(game_meta["ticker"]))].copy()
w_by_ticker = {t: g.sort_values("snap_ns") for t, g in w_game.groupby("ticker", sort=False)}

snap_rows = []
for r in game_meta.itertuples(index=False):
    eid = r.book_eid
    if eid not in book_times:
        continue
    if r.kind == "moneyline":
        outcome = r.c2f.get(r.sel_team) if r.c2f else None
        if outcome is None:
            continue
        mkt = "h2h"
        pt = -9999.0
    elif r.kind == "spread":
        outcome = r.c2f.get(r.sel_team) if r.c2f else None
        if outcome is None or r.thr is None:
            continue
        mkt = "spreads"
        pt = round(-(float(r.thr) - 0.5), 2)
    else:
        if r.thr is None:
            continue
        outcome = "Over"
        mkt = "totals"
        pt = round(float(r.thr) - 0.5, 2)
    g = w_by_ticker.get(r.ticker)
    if g is None or len(g) == 0:
        continue
    bt = book_times[eid]
    sn = g["snap_ns"].values.astype("int64")
    idx = np.searchsorted(bt, sn)
    left = np.clip(idx - 1, 0, len(bt) - 1)
    right = np.clip(idx, 0, len(bt) - 1)
    dl = np.abs(sn - bt[left])
    dr = np.abs(sn - bt[right])
    choose = np.where(dl <= dr, left, right)
    dt_min = (sn - bt[choose]) / 60e9
    mask = np.abs(dt_min) <= 10.0
    if not mask.any():
        continue
    gm = grade_map.get(r.ticker, {})
    yh = gm.get("yes_hit")
    yh = None if (yh is None or pd.isna(yh)) else int(yh)
    codes = r.codes
    sel = r.sel_team
    if codes is not None and len(codes) == 2 and sel in codes and r.kind in ("moneyline", "spread"):
        other = codes[0] if codes[1] == sel else codes[1]
    else:
        other = None
    close_mid_yes = last_kalshi.get(r.ticker, {}).get("yes_mid", np.nan)
    close_pin_yes, _ = bc_last_idx.get((eid, mkt, outcome, pt), (np.nan, np.nan))
    g_sub = g.iloc[np.where(mask)[0]]
    for row, j, dtm in zip(g_sub.itertuples(index=False), np.where(mask)[0], dt_min[mask]):
        rec = bc_idx.get((eid, int(bt[choose[j]]), mkt, outcome, pt))
        if rec is None:
            continue
        med, nb, pinv, circa = rec
        has_pin = pinv is not None and np.isfinite(pinv)
        has_cons = med is not None and np.isfinite(med) and (nb is not None and nb >= 3)
        has_circa = circa is not None and np.isfinite(circa)
        if not (has_pin or has_cons or has_circa):
            continue
        yes_bid = float(row.yes_bid)
        yes_ask = float(row.yes_ask)
        no_bid = float(row.no_bid)
        no_ask = float(row.no_ask)
        spread_yes = round(max(0.0, yes_ask - yes_bid), 4)
        mtt = float(row.minutes_to_tip)
        snap_rows.append({
            "ticker": r.ticker, "sport": r.sport, "market": r.kind, "series": r.series, "ev": r.ev,
            "book_eid": eid, "book_snap_ns": int(bt[choose[j]]), "snap_ns": int(row.snap_ns),
            "minutes_to_tip": mtt, "slate_date": r.slate_date, "game_id": f"{r.sport}:{r.ev}",
            "sel_team": sel, "thr": r.thr, "backed_code": sel, "opp_code": other,
            "yes_bid": yes_bid, "yes_ask": yes_ask, "no_bid": no_bid, "no_ask": no_ask,
            "spread": spread_yes, "mid_yes": (yes_bid + yes_ask) / 2.0,
            "fair_yes_pin": float(pinv) if has_pin else np.nan,
            "fair_yes_cons": float(med) if has_cons else np.nan,
            "fair_yes_circa": float(circa) if has_circa else np.nan,
            "n_books": int(nb) if nb is not None else 0,
            "hit_yes": yh, "close_mid_yes": close_mid_yes, "close_pin_yes": close_pin_yes,
            "dt_min": round(float(dtm), 2), "has_pin": bool(has_pin),
            "has_cons": bool(has_cons), "has_circa": bool(has_circa),
        })
snap_df = pd.DataFrame(snap_rows)
for c in ["fair_yes_pin", "fair_yes_cons", "fair_yes_circa", "hit_yes", "close_mid_yes",
          "close_pin_yes", "mid_yes", "spread", "minutes_to_tip", "dt_min", "n_books",
          "yes_bid", "yes_ask", "no_bid", "no_ask", "thr"]:
    if c in snap_df.columns:
        snap_df[c] = pd.to_numeric(snap_df[c], errors="coerce")
log("snapshot rows (ticker x synced snapshot with pin/cons/circa)", len(snap_df),
    "with pinnacle", int(snap_df["has_pin"].sum()) if len(snap_df) else 0,
    "unique tickers", snap_df["ticker"].nunique() if len(snap_df) else 0)

# audit counts by sport/market
if len(snap_df):
    audit_counts = {
        "snapshot_rows_total": int(len(snap_df)),
        "snapshot_rows_pin": int(snap_df["has_pin"].sum()),
        "tickers_with_pin": int(snap_df.loc[snap_df["has_pin"], "ticker"].nunique()),
        "events_with_pin": int(snap_df.loc[snap_df["has_pin"], "book_eid"].nunique()),
        "dates_with_pin": int(snap_df.loc[snap_df["has_pin"], "slate_date"].nunique()),
        "pin_by_sport_market": (snap_df[snap_df["has_pin"]].groupby(["sport", "market"])
                                .size().reset_index(name="n").to_dict("records")),
    }
else:
    audit_counts = {"snapshot_rows_total": 0, "snapshot_rows_pin": 0, "tickers_with_pin": 0,
                    "events_with_pin": 0, "dates_with_pin": 0, "pin_by_sport_market": []}

# ---- expand to side-level for Brier/loss comparisons (primary pin + consensus secondary) ----
def expand_sides(df, fair_col, has_col, close_col=None):
    rows = []
    for r in df.itertuples(index=False):
        if not getattr(r, has_col):
            continue
        f_yes = getattr(r, fair_col)
        if not np.isfinite(f_yes):
            continue
        yh = r.hit_yes
        yh = None if (yh is None or pd.isna(yh)) else int(yh)
        for side, ask, bid, mid_side, f_side in (
                ("yes", r.yes_ask, r.yes_bid, (r.yes_bid + r.yes_ask) / 2.0, f_yes),
                ("no", r.no_ask, r.no_bid, (r.no_bid + r.no_ask) / 2.0, 1.0 - f_yes)):
            hit = None if yh is None else (yh if side == "yes" else 1 - yh)
            close_mid_side = np.nan
            if r.close_mid_yes is not None and np.isfinite(r.close_mid_yes):
                close_mid_side = r.close_mid_yes if side == "yes" else 1.0 - r.close_mid_yes
            close_pin_side = np.nan
            if close_col is not None:
                cp = getattr(r, close_col, np.nan)
                if cp is not None and np.isfinite(cp):
                    close_pin_side = cp if side == "yes" else 1.0 - cp
            rows.append({
                "ticker": r.ticker, "sport": r.sport, "market": r.market, "ev": r.ev,
                "game_id": r.game_id, "slate_date": r.slate_date, "side": side,
                "snap_ns": r.snap_ns, "book_eid": r.book_eid, "minutes_to_tip": r.minutes_to_tip,
                "ask": float(ask), "bid": float(bid), "mid": float(mid_side),
                "spread": float(r.spread), "fair": float(f_side), "hit": hit,
                "close_mid": close_mid_side, "close_pin": close_pin_side,
                "fair_yes": float(f_yes), "close_mid_yes": r.close_mid_yes,
                "backed_code": r.backed_code, "opp_code": r.opp_code,
                "sel_team": r.sel_team, "thr": r.thr,
            })
    out = pd.DataFrame(rows)
    for c in ["ask", "bid", "mid", "spread", "fair", "hit", "close_mid", "close_pin",
              "fair_yes", "close_mid_yes", "minutes_to_tip", "thr"]:
        if c in out.columns:
            out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


def time_bucket(m):
    if m < 30:
        return "0-30m"
    if m < 60:
        return "30-60m"
    if m < 180:
        return "60-180m"
    if m < 360:
        return "180-360m"
    return "360m+"


def spread_bucket(x):
    if x < 0.01:
        return "0-1c"
    if x < 0.02:
        return "1-2c"
    if x < 0.03:
        return "2-3c"
    if x < 0.04:
        return "3-4c"
    if x < 0.06:
        return "4-6c"
    return "6c+"


SPREAD_ORDER = ["0-1c", "1-2c", "2-3c", "3-4c", "4-6c", "6c+"]
TIME_ORDER = ["0-30m", "30-60m", "60-180m", "180-360m", "360m+"]
REGIMES = {
    "thin_far60": lambda d: (d["spread"] >= 0.04) & (d["minutes_to_tip"] >= 60),
    "thin_far180": lambda d: (d["spread"] >= 0.04) & (d["minutes_to_tip"] >= 180),
    "thin_any": lambda d: (d["spread"] >= 0.04),
    "liquid": lambda d: (d["spread"] <= 0.02),
}

side_pin = expand_sides(snap_df, "fair_yes_pin", "has_pin", close_col="close_pin_yes") if len(snap_df) else pd.DataFrame()
if len(side_pin):
    side_pin["spread_bucket"] = [spread_bucket(x) for x in side_pin["spread"]]
    side_pin["time_bucket"] = [time_bucket(x) for x in side_pin["minutes_to_tip"]]
    side_pin["settled"] = side_pin["hit"].notna()
    side_pin["is_train"] = side_pin["slate_date"] <= TRAIN_END
    side_pin["is_test"] = side_pin["slate_date"] >= TEST_START
    log("side-level pinnacle rows", len(side_pin), "settled", int(side_pin["settled"].sum()),
        "unique tickers", side_pin["ticker"].nunique(),
        "unique games", side_pin["game_id"].nunique(),
        "dates", side_pin["slate_date"].nunique())

# consensus secondary (for robustness; no Pinnacle required)
side_cons = expand_sides(snap_df, "fair_yes_cons", "has_cons") if len(snap_df) else pd.DataFrame()
if len(side_cons):
    side_cons["spread_bucket"] = [spread_bucket(x) for x in side_cons["spread"]]
    side_cons["time_bucket"] = [time_bucket(x) for x in side_cons["minutes_to_tip"]]
    side_cons["settled"] = side_cons["hit"].notna()
    side_cons["is_train"] = side_cons["slate_date"] <= TRAIN_END
    side_cons["is_test"] = side_cons["slate_date"] >= TEST_START
    log("side-level consensus rows", len(side_cons), "settled", int(side_cons["settled"].sum()))

# ---------------------------------------------------------------------------
# 6. Price-matched placebo fair (game-block permutation within date/sport/market)
# ---------------------------------------------------------------------------
def permute_fair_by_game(df, fair_col, seed):
    rng = np.random.default_rng(seed)
    out = np.full(len(df), np.nan, dtype=float)
    vals = df[fair_col].values.astype(float)
    midv = df["mid_yes"].values.astype(float)
    for _keys, idx in df.groupby(["slate_date", "sport", "market"]).indices.items():
        idx = np.asarray(idx)
        idx = idx[np.isfinite(vals[idx])]
        if len(idx) == 0:
            continue
        games = df["game_id"].values[idx]
        ug = pd.unique(games)
        if len(ug) <= 1:
            out[idx] = vals[idx]
            continue
        perm = rng.permutation(len(ug))
        donor_of = {ug[i]: ug[perm[i]] for i in range(len(ug))}
        for g in ug:
            rec = idx[games == g]
            don = idx[games == donor_of[g]]
            r_order = rec[np.argsort(midv[rec])]
            d_sorted = np.sort(vals[don])
            if len(d_sorted) == len(r_order):
                out[r_order] = d_sorted
            else:
                out[r_order] = np.interp(np.linspace(0, 1, len(r_order)),
                                         np.linspace(0, 1, len(d_sorted)), d_sorted)
    return out


if len(snap_df) and snap_df["has_pin"].any():
    sub_pl = snap_df[snap_df["has_pin"]].reset_index(drop=True)
    pl_vals = permute_fair_by_game(sub_pl, "fair_yes_pin", SEED + 7)
    snap_df["fair_yes_placebo"] = np.nan
    snap_df.loc[snap_df["has_pin"].values, "fair_yes_placebo"] = pl_vals
else:
    snap_df["fair_yes_placebo"] = np.nan
side_pin_pl = expand_sides(snap_df, "fair_yes_placebo", "has_pin") if len(snap_df) else pd.DataFrame()
if len(side_pin_pl):
    side_pin_pl["spread_bucket"] = [spread_bucket(x) for x in side_pin_pl["spread"]]
    side_pin_pl["time_bucket"] = [time_bucket(x) for x in side_pin_pl["minutes_to_tip"]]
    side_pin_pl["settled"] = side_pin_pl["hit"].notna()
if len(side_pin) and len(side_pin_pl):
    pl_map = side_pin_pl[["ticker", "snap_ns", "side", "fair"]].rename(columns={"fair": "fair_pl"})
    side_pin = side_pin.merge(pl_map, on=["ticker", "snap_ns", "side"], how="left")
elif len(side_pin):
    side_pin["fair_pl"] = np.nan

# ---------------------------------------------------------------------------
# 7. Brier / log-loss bucket cells (Pinnacle fair vs Kalshi mid / close mid)
# ---------------------------------------------------------------------------
cell_rows = []  # global multiplicity ledger


def add_brier_cell(df, cell_id, dim, subset, fair_col="fair", mid_col="mid", close_col="close_mid",
                   fair_pl_col=None, boot=True):
    d = df[df["settled"]].copy()
    d = d[np.isfinite(d[fair_col].values) & np.isfinite(d[mid_col].values)]
    if len(d) == 0:
        return None
    y = d["hit"].values.astype(float)
    f = d[fair_col].values.astype(float)
    m = d[mid_col].values.astype(float)
    b_f = loss_vec(f, y, "brier")
    b_m = loss_vec(m, y, "brier")
    l_f = loss_vec(f, y, "logloss")
    l_m = loss_vec(m, y, "logloss")
    st_b = delta_stats(b_f - b_m, d["game_id"].values, d["slate_date"].values, boot=boot, B=700, seed=SEED + 11)
    st_l = delta_stats(l_f - l_m, d["game_id"].values, d["slate_date"].values, boot=boot, B=700, seed=SEED + 12)
    out = {
        "cell_id": cell_id, "kind": "brier", "dim": dim, "subset": subset,
        "n_obs": int(len(d)), "n_tickers": int(d["ticker"].nunique()),
        "n_games": int(d["game_id"].nunique()), "n_dates": int(d["slate_date"].nunique()),
        "brier_fair": round(float(b_f.mean()), 6), "brier_mid": round(float(b_m.mean()), 6),
        "delta_brier_fair_minus_mid": round(float(st_b["mean_delta"]), 6) if st_b["mean_delta"] is not None else None,
        "delta_brier_ci_date": [None if st_b.get("ci_date_lo") is None else round(st_b["ci_date_lo"], 6),
                                None if st_b.get("ci_date_hi") is None else round(st_b["ci_date_hi"], 6)],
        "delta_brier_ci_game": [None if st_b.get("ci_game_lo") is None else round(st_b["ci_game_lo"], 6),
                                None if st_b.get("ci_game_hi") is None else round(st_b["ci_game_hi"], 6)],
        "t_date_brier": st_b["t_date"], "p_date_brier": st_b["p_date"],
        "t_game_brier": st_b["t_game"], "p_game_brier": st_b["p_game"],
        "p_used_brier": st_b["p_used"],
        "logloss_fair": round(float(l_f.mean()), 6), "logloss_mid": round(float(l_m.mean()), 6),
        "delta_logloss_fair_minus_mid": round(float(st_l["mean_delta"]), 6) if st_l["mean_delta"] is not None else None,
        "delta_logloss_ci_date": [None if st_l.get("ci_date_lo") is None else round(st_l["ci_date_lo"], 6),
                                  None if st_l.get("ci_date_hi") is None else round(st_l["ci_date_hi"], 6)],
        "delta_logloss_ci_game": [None if st_l.get("ci_game_lo") is None else round(st_l["ci_game_lo"], 6),
                                  None if st_l.get("ci_game_hi") is None else round(st_l["ci_game_hi"], 6)],
        "t_date_logloss": st_l["t_date"], "p_date_logloss": st_l["p_date"],
        "t_game_logloss": st_l["t_game"], "p_game_logloss": st_l["p_game"],
        "p_used_logloss": st_l["p_used"],
    }
    # close mid comparison (B1_market_close)
    if close_col in d.columns and np.isfinite(d[close_col].values).sum() > 10:
        mask = np.isfinite(d[close_col].values)
        if mask.sum() > 10:
            dc = d[mask]
            yc = dc["hit"].values.astype(float)
            b_close = loss_vec(dc[close_col].values.astype(float), yc, "brier")
            l_close = loss_vec(dc[close_col].values.astype(float), yc, "logloss")
            b_fc = loss_vec(dc[fair_col].values.astype(float), yc, "brier")
            l_fc = loss_vec(dc[fair_col].values.astype(float), yc, "logloss")
            st_bc = delta_stats(b_fc - b_close, dc["game_id"].values, dc["slate_date"].values,
                                boot=boot, B=500, seed=SEED + 13)
            st_lc = delta_stats(l_fc - l_close, dc["game_id"].values, dc["slate_date"].values,
                                boot=boot, B=500, seed=SEED + 14)
            out.update({
                "n_close_obs": int(len(dc)),
                "brier_close_mid": round(float(b_close.mean()), 6),
                "delta_brier_fair_minus_close": round(float(st_bc["mean_delta"]), 6) if st_bc["mean_delta"] is not None else None,
                "p_used_brier_vs_close": st_bc["p_used"],
                "logloss_close_mid": round(float(l_close.mean()), 6),
                "delta_logloss_fair_minus_close": round(float(st_lc["mean_delta"]), 6) if st_lc["mean_delta"] is not None else None,
                "p_used_logloss_vs_close": st_lc["p_used"],
            })
    # price-matched placebo
    if fair_pl_col is not None and fair_pl_col in d.columns and np.isfinite(d[fair_pl_col].values).sum() > 10:
        mask = np.isfinite(d[fair_pl_col].values)
        dp = d[mask]
        yp = dp["hit"].values.astype(float)
        b_pl = loss_vec(dp[fair_pl_col].values.astype(float), yp, "brier")
        b_mid_pl = loss_vec(dp[mid_col].values.astype(float), yp, "brier")
        st_pl = delta_stats(b_pl - b_mid_pl, dp["game_id"].values, dp["slate_date"].values,
                            boot=False)
        out["placebo_delta_brier_fair_minus_mid"] = round(float(st_pl["mean_delta"]), 6) if st_pl["mean_delta"] is not None else None
        out["placebo_p_used_brier"] = st_pl["p_used"]
    cell_rows.append({
        "cell_id": cell_id + "|brier", "kind": "brier", "dim": dim, "subset": subset,
        "p": st_b["p_used"], "n": int(len(d)),
        "estimate": out["delta_brier_fair_minus_mid"],
    })
    cell_rows.append({
        "cell_id": cell_id + "|logloss", "kind": "brier", "dim": dim, "subset": subset,
        "p": st_l["p_used"], "n": int(len(d)),
        "estimate": out["delta_logloss_fair_minus_mid"],
    })
    return out


brier_cells = []
if len(side_pin):
    for subset_name, sub_mask in (
            ("all", np.ones(len(side_pin), dtype=bool)),
            ("train", side_pin["is_train"].values),
            ("test", side_pin["is_test"].values)):
        dsub = side_pin[sub_mask]
        c0 = add_brier_cell(dsub, f"pin_overall_{subset_name}", "overall", subset_name, fair_pl_col="fair_pl")
        if c0 is not None:
            brier_cells.append(c0)
        for sb in SPREAD_ORDER:
            dd = dsub[dsub["spread_bucket"] == sb]
            c = add_brier_cell(dd, f"pin_spread_{sb}_{subset_name}", "spread", subset_name, fair_pl_col="fair_pl")
            if c is not None:
                brier_cells.append(c)
        for tb in TIME_ORDER:
            dd = dsub[dsub["time_bucket"] == tb]
            c = add_brier_cell(dd, f"pin_time_{tb}_{subset_name}", "time", subset_name, fair_pl_col="fair_pl")
            if c is not None:
                brier_cells.append(c)
        for reg, fn in REGIMES.items():
            dd = dsub[fn(dsub)]
            c = add_brier_cell(dd, f"pin_regime_{reg}_{subset_name}", "regime", subset_name, fair_pl_col="fair_pl")
            if c is not None:
                brier_cells.append(c)
        for sp in ["NBA", "NFL", "NHL", "NCAAB"]:
            dd = dsub[dsub["sport"] == sp]
            c = add_brier_cell(dd, f"pin_sport_{sp}_{subset_name}", "sport", subset_name, fair_pl_col="fair_pl")
            if c is not None:
                brier_cells.append(c)
        # cross spread x time (all dates only to avoid sparsity proliferation)
        if subset_name == "all":
            for sb in SPREAD_ORDER:
                for tb in TIME_ORDER:
                    dd = dsub[(dsub["spread_bucket"] == sb) & (dsub["time_bucket"] == tb)]
                    if len(dd) and dd["settled"].sum() >= 20:
                        c = add_brier_cell(dd, f"pin_cross_{sb}_{tb}", "cross", subset_name, fair_pl_col="fair_pl")
                        if c is not None:
                            brier_cells.append(c)

    # placebo Brier cells (permuted Pinnacle fair, same dates/sport/market blocks)
    side_pin_pl2 = side_pin.copy()
    if len(side_pin_pl2):
        for subset_name, sub_mask in (
                ("all", np.ones(len(side_pin_pl2), dtype=bool)),
                ("test", side_pin_pl2["is_test"].values)):
            dsub = side_pin_pl2[sub_mask]
            for reg_name, fn in [("overall", lambda x: np.ones(len(x), dtype=bool))] + list(REGIMES.items()):
                dd = dsub[fn(dsub)]
                c = add_brier_cell(dd, f"pin_placebo_{reg_name}_{subset_name}", "placebo", subset_name,
                                   fair_col="fair_pl")
                if c is not None:
                    brier_cells.append(c)

log("brier cells", len(brier_cells))

# consensus secondary Brier cells (clearly labelled no-Pinnacle)
cons_cells = []
if len(side_cons):
    for subset_name, sub_mask in (
            ("all", np.ones(len(side_cons), dtype=bool)),
            ("test", side_cons["is_test"].values)):
        dsub = side_cons[sub_mask]
        c = add_brier_cell(dsub, f"cons_overall_{subset_name}", "overall", subset_name)
        if c is not None:
            cons_cells.append(c)
        for sb in SPREAD_ORDER:
            dd = dsub[dsub["spread_bucket"] == sb]
            c = add_brier_cell(dd, f"cons_spread_{sb}_{subset_name}", "spread", subset_name)
            if c is not None:
                cons_cells.append(c)
        for reg, fn in REGIMES.items():
            dd = dsub[fn(dsub)]
            c = add_brier_cell(dd, f"cons_regime_{reg}_{subset_name}", "regime", subset_name)
            if c is not None:
                cons_cells.append(c)
log("consensus brier cells", len(cons_cells))

# ---------------------------------------------------------------------------
# 8. Entry panel (latest synchronized snapshot with Pinnacle fair per ticker)
# ---------------------------------------------------------------------------
entry_snap = pd.DataFrame()
if len(snap_df) and snap_df["has_pin"].any():
    sp_pin = snap_df[snap_df["has_pin"]].copy()
    sp_pin = sp_pin.sort_values(["ticker", "snap_ns"])
    entry_snap = sp_pin.groupby("ticker", sort=False).tail(1).copy()
    entry_snap["spread_bucket"] = [spread_bucket(x) for x in entry_snap["spread"]]
    entry_snap["time_bucket"] = [time_bucket(x) for x in entry_snap["minutes_to_tip"]]
    entry_snap["is_train"] = entry_snap["slate_date"] <= TRAIN_END
    entry_snap["is_test"] = entry_snap["slate_date"] >= TEST_START
    log("entry snapshot rows", len(entry_snap), "tickers", entry_snap["ticker"].nunique(),
        "events", entry_snap["book_eid"].nunique(), "dates", entry_snap["slate_date"].nunique(),
        "test tickers", int(entry_snap["is_test"].sum()))

# entry side-level panel for feature discovery & gate baselines
entry_sides = expand_sides(entry_snap, "fair_yes_pin", "has_pin", close_col="close_pin_yes") if len(entry_snap) else pd.DataFrame()
if len(entry_sides):
    entry_sides["spread_bucket"] = [spread_bucket(x) for x in entry_sides["spread"]]
    entry_sides["time_bucket"] = [time_bucket(x) for x in entry_sides["minutes_to_tip"]]
    entry_sides["settled"] = entry_sides["hit"].notna()
    entry_sides["is_train"] = entry_sides["slate_date"] <= TRAIN_END
    entry_sides["is_test"] = entry_sides["slate_date"] >= TEST_START
    log("entry side rows", len(entry_sides), "settled", int(entry_sides["settled"].sum()))

# ---------------------------------------------------------------------------
# 9. Taker ROI following Pinnacle where they diverge (real Kalshi asks)
# ---------------------------------------------------------------------------
roi_cells = []
if len(entry_snap):
    es = entry_snap.copy()
    if "fair_yes_placebo" not in es.columns:
        if "fair_yes_placebo" in snap_df.columns:
            pmap = snap_df[["ticker", "snap_ns", "fair_yes_placebo"]].drop_duplicates(["ticker", "snap_ns"])
            es = es.merge(pmap, on=["ticker", "snap_ns"], how="left")
        else:
            es["fair_yes_placebo"] = np.nan
    es["div"] = es["fair_yes_pin"] - es["mid_yes"]

    def roi_cell(d, cell_id, dim, subset, div_thr):
        d = d[np.isfinite(d["hit_yes"].values) & np.isfinite(d["fair_yes_pin"].values) &
              np.isfinite(d["mid_yes"].values) & (d["spread"] <= 0.05 + 1e-9)]
        d = d[np.abs(d["div"]) >= div_thr]
        if len(d) == 0:
            return None
        bet_yes = d["div"].values >= div_thr
        ask = np.where(bet_yes, d["yes_ask"].values, d["no_ask"].values).astype(float)
        hit = np.where(bet_yes, d["hit_yes"].values, 1.0 - d["hit_yes"].values).astype(float)
        ok = (ask > 0) & (ask < 1)
        d = d[ok].copy()
        ask = ask[ok]
        hit = hit[ok]
        if len(d) == 0:
            return None
        fee = taker_fee_vec(ask)
        profit = hit - ask - fee
        profit_pre = hit - ask
        capital = ask
        roi_dollar = float(profit.sum() / capital.sum())
        roi_pre_dollar = float(profit_pre.sum() / capital.sum())
        roi_mean = float(np.mean(profit / ask))
        t_d = cluster_t_p(profit / ask, d["slate_date"].values)
        t_g = cluster_t_p(profit / ask, d["game_id"].values)
        p_used = None
        ps = [x for x in (t_d["p"], t_g["p"]) if x is not None]
        if ps:
            p_used = float(max(ps))
        lo_d, hi_d, p_le0_d = roi_bootstrap(profit, capital, d["slate_date"].values, B=1000, seed=SEED + 21)
        lo_g, hi_g, p_le0_g = roi_bootstrap(profit, capital, d["game_id"].values, B=1000, seed=SEED + 22)
        # price-matched placebo (permuted fair at snapshot level, same divergence rule)
        pl_roi = None
        pl_n = None
        if "fair_yes_placebo" in d.columns and np.isfinite(d["fair_yes_placebo"].values).sum() > 0:
            dpl = d[np.isfinite(d["fair_yes_placebo"].values)].copy()
            dpl["div_pl"] = dpl["fair_yes_placebo"] - dpl["mid_yes"]
            dpl = dpl[np.abs(dpl["div_pl"]) >= div_thr]
            if len(dpl) > 0:
                by = dpl["div_pl"].values >= div_thr
                ask_pl = np.where(by, dpl["yes_ask"].values, dpl["no_ask"].values).astype(float)
                hit_pl = np.where(by, dpl["hit_yes"].values, 1.0 - dpl["hit_yes"].values).astype(float)
                okp = (ask_pl > 0) & (ask_pl < 1)
                ask_pl = ask_pl[okp]; hit_pl = hit_pl[okp]
                if len(ask_pl) > 0:
                    fee_pl = taker_fee_vec(ask_pl)
                    pl_roi = float((hit_pl - ask_pl - fee_pl).sum() / ask_pl.sum())
                    pl_n = int(len(ask_pl))
        out = {
            "cell_id": cell_id, "kind": "roi", "dim": dim, "subset": subset, "div_threshold": div_thr,
            "n_bets": int(len(d)), "n_tickers": int(d["ticker"].nunique()),
            "n_games": int(d["game_id"].nunique()), "n_dates": int(d["slate_date"].nunique()),
            "hit_rate": round(float(hit.mean()), 4), "avg_ask": round(float(ask.mean()), 4),
            "avg_spread": round(float(d["spread"].mean()), 4),
            "roi_dollar_pre_fee": round(roi_pre_dollar, 5),
            "roi_dollar_post_fee": round(roi_dollar, 5),
            "roi_mean_per_bet_post_fee": round(roi_mean, 5),
            "total_profit_dollars": round(float(profit.sum()), 4),
            "total_capital_dollars": round(float(capital.sum()), 4),
            "t_date": t_d["t"], "p_date": t_d["p"], "t_game": t_g["t"], "p_game": t_g["p"],
            "p_used": p_used,
            "roi_ci_date": [lo_d, hi_d], "roi_ci_game": [lo_g, hi_g],
            "boot_p_le0_date": p_le0_d, "boot_p_le0_game": p_le0_g,
            "placebo_n_bets": pl_n, "placebo_roi_dollar_post_fee": None if pl_roi is None else round(pl_roi, 5),
            "roi_minus_placebo": None if pl_roi is None else round(roi_dollar - pl_roi, 5),
        }
        cell_rows.append({"cell_id": cell_id, "kind": "roi", "dim": dim, "subset": subset,
                          "p": p_used, "n": int(len(d)), "estimate": out["roi_dollar_post_fee"]})
        return out

    for div_thr in (0.01, 0.02, 0.03):
        for subset_name, mask in (
                ("all", np.ones(len(es), dtype=bool)),
                ("train", es["is_train"].values),
                ("test", es["is_test"].values)):
            dsub = es[mask]
            c = roi_cell(dsub, f"roi_div{int(div_thr * 100)}c_spread5_{subset_name}", "overall", subset_name, div_thr)
            if c is not None:
                roi_cells.append(c)
            for reg, fn in REGIMES.items():
                dd = dsub[fn(dsub)]
                c = roi_cell(dd, f"roi_div{int(div_thr * 100)}c_{reg}_{subset_name}", "regime", subset_name, div_thr)
                if c is not None:
                    roi_cells.append(c)
            for sp in ["NBA", "NFL", "NHL", "NCAAB"]:
                dd = dsub[dsub["sport"] == sp]
                c = roi_cell(dd, f"roi_div{int(div_thr * 100)}c_{sp}_{subset_name}", "sport", subset_name, div_thr)
                if c is not None:
                    roi_cells.append(c)
            for sb in SPREAD_ORDER:
                dd = dsub[dsub["spread_bucket"] == sb]
                if len(dd):
                    c = roi_cell(dd, f"roi_div{int(div_thr * 100)}c_sb{sb}_{subset_name}", "spread", subset_name, div_thr)
                    if c is not None:
                        roi_cells.append(c)
log("roi cells", len(roi_cells))

# ---------------------------------------------------------------------------
# 10. Feature discovery: new variables from local box/game tables
# ---------------------------------------------------------------------------
log("building new candidate features from local box/game tables")
FEATURE_DEFS = [
    ("rest_days_diff", "backed team rest days minus opponent rest days (schedule/fatigue; games tables)"),
    ("rotation_share_diff", "backed minus opp trailing-5 rotation share (NBA starter minutes share / NHL top-6 skater minutes share)"),
    ("margin_form_diff", "backed minus opp trailing-5 avg margin minus prior-15 avg margin (opportunity quality/hidden luck)"),
    ("shot_diet_diff", "backed minus opp trailing-5 shot-diet metric (NBA 3PM share of points / NHL team shooting pct)"),
]

try:
    from collections import defaultdict

    def parse_date_col(df, date_col, start_col=None):
        if start_col is not None and start_col in df.columns:
            et = et_date_from_utc(df[start_col])
            base = df[date_col].astype(str).str[:10] if date_col in df.columns else pd.Series([None] * len(df))
            return et.where(et.notna(), base).values
        return pd.to_datetime(df[date_col].astype(str).str[:10], errors="coerce").dt.strftime("%Y-%m-%d").values

    # season floor: current season only
    SEASON_FLOOR = "2026-08-01"
    team_log = {sp: defaultdict(list) for sp in ["NBA", "NHL", "NFL"]}

    # NBA games
    ng = pd.read_parquet(find_file("nba_games.parquet"), columns=["date", "start_utc", "away", "home",
                                                                 "away_score", "home_score"])
    ng["et_date"] = parse_date_col(ng, "date", "start_utc")
    ng = ng[(ng["et_date"] >= SEASON_FLOOR) & (ng["et_date"] <= CUTOFF_ET) & ng["away_score"].notna() &
            ng["home_score"].notna()]
    for r in ng.itertuples(index=False):
        h = kcode("NBA", r.home); a = kcode("NBA", r.away)
        team_log["NBA"][h].append((r.et_date, r.home_score - r.away_score))
        team_log["NBA"][a].append((r.et_date, r.away_score - r.home_score))

    # NHL games
    ng = pd.read_parquet(find_file("nhl_games.parquet"), columns=["date", "start_utc", "away", "home",
                                                                 "away_score", "home_score"])
    ng["et_date"] = parse_date_col(ng, "date", "start_utc")
    ng = ng[(ng["et_date"] >= SEASON_FLOOR) & (ng["et_date"] <= CUTOFF_ET) & ng["away_score"].notna() &
            ng["home_score"].notna()]
    for r in ng.itertuples(index=False):
        h = kcode("NHL", r.home); a = kcode("NHL", r.away)
        team_log["NHL"][h].append((r.et_date, r.home_score - r.away_score))
        team_log["NHL"][a].append((r.et_date, r.away_score - r.home_score))

    # NFL games
    ng = pd.read_parquet(find_file("nfl_games.parquet"), columns=["gameday", "away_team", "home_team",
                                                                 "away_score", "home_score"])
    ng["et_date"] = pd.to_datetime(ng["gameday"].astype(str).str[:10], errors="coerce").dt.strftime("%Y-%m-%d")
    ng = ng[(ng["et_date"] >= SEASON_FLOOR) & (ng["et_date"] <= CUTOFF_ET) & ng["away_score"].notna() &
            ng["home_score"].notna()]
    for r in ng.itertuples(index=False):
        h = kcode("NFL", r.home_team); a = kcode("NFL", r.away_team)
        team_log["NFL"][h].append((r.et_date, r.home_score - r.away_score))
        team_log["NFL"][a].append((r.et_date, r.away_score - r.home_score))

    # box-derived per team-game metrics
    box_metrics = {sp: defaultdict(dict) for sp in ["NBA", "NHL"]}
    nb = pd.read_parquet(find_file("nba_box_player_games.parquet"))
    if len(nb):
        nb["date_s"] = pd.to_datetime(nb["date"].astype(str).str[:10], errors="coerce").dt.strftime("%Y-%m-%d")
        nb["minutes"] = pd.to_numeric(nb["minutes"], errors="coerce").fillna(0.0)
        nb["starter_b"] = nb["starter"].fillna(False).astype(bool) if "starter" in nb.columns else False
        nb["dnp_b"] = nb["dnp"].fillna(False).astype(bool) if "dnp" in nb.columns else False
        nb = nb[(~nb["dnp_b"]) & (nb["minutes"] > 0) & (nb["date_s"] >= SEASON_FLOOR)]
        nb["team_c"] = [kcode("NBA", x) for x in nb["team"]]
        for (d_s, tm), gb in nb.groupby(["date_s", "team_c"]):
            tot_min = float(gb["minutes"].sum())
            st_min = float(gb.loc[gb["starter_b"], "minutes"].sum())
            tp = pd.to_numeric(gb["team_pts"], errors="coerce").iloc[0] if "team_pts" in gb.columns else np.nan
            tpm = pd.to_numeric(gb["tpm"], errors="coerce").sum() if "tpm" in gb.columns else 0.0
            box_metrics["NBA"][tm][d_s] = {
                "rotation": (st_min / tot_min) if tot_min > 0 else np.nan,
                "shot": (3.0 * float(tpm) / float(tp)) if (pd.notna(tp) and float(tp) > 0) else np.nan,
            }
    nh = pd.read_parquet(find_file("nhl_box_player_games.parquet"))
    if len(nh):
        nh["date_s"] = pd.to_datetime(nh["date"].astype(str).str[:10], errors="coerce").dt.strftime("%Y-%m-%d")
        nh["minutes"] = pd.to_numeric(nh["minutes"], errors="coerce").fillna(0.0)
        nh["sog_n"] = pd.to_numeric(nh["sog"], errors="coerce").fillna(0.0)
        nh["team_c"] = [kcode("NHL", x) for x in nh["team"]]
        nh = nh[nh["date_s"] >= SEASON_FLOOR]
        for (d_s, tm), gb in nh.groupby(["date_s", "team_c"]):
            pos = gb["position"].astype(str).str.upper() if "position" in gb.columns else pd.Series(["F"] * len(gb))
            sk = gb[pos != "G"]
            tot_sk = float(sk["minutes"].sum())
            top6 = float(sk["minutes"].nlargest(6).sum())
            ts = pd.to_numeric(gb["team_score"], errors="coerce").iloc[0] if "team_score" in gb.columns else np.nan
            sog = float(gb["sog_n"].sum())
            box_metrics["NHL"][tm][d_s] = {
                "rotation": (top6 / tot_sk) if tot_sk > 0 else np.nan,
                "shot": (float(ts) / sog) if (pd.notna(ts) and sog > 0) else np.nan,
            }
    log("team logs built", {sp: len(team_log[sp]) for sp in team_log},
        "box metric teams", {sp: len(box_metrics[sp]) for sp in box_metrics})

    # build sorted arrays per team: dates, margins, rotation, shot
    team_arrays = {}
    for sp in ["NBA", "NHL", "NFL"]:
        for tm, lst in team_log[sp].items():
            lst_sorted = sorted(lst, key=lambda x: x[0])
            dts = np.array([x[0] for x in lst_sorted])
            mgn = np.array([x[1] for x in lst_sorted], dtype=float)
            rot = np.array([box_metrics.get(sp, {}).get(tm, {}).get(x[0], {}).get("rotation", np.nan)
                            if sp in box_metrics else np.nan for x in lst_sorted], dtype=float)
            sht = np.array([box_metrics.get(sp, {}).get(tm, {}).get(x[0], {}).get("shot", np.nan)
                            if sp in box_metrics else np.nan for x in lst_sorted], dtype=float)
            team_arrays[(sp, tm)] = (dts, mgn, rot, sht)

    def team_feats(sp, tm, slate_d):
        """Trailing-only features for team tm strictly before slate_d."""
        arr = team_arrays.get((sp, tm))
        if arr is None:
            return {"rest_days_diff": None}  # caller catches; placeholders
        dts, mgn, rot, sht = arr
        idx = int(np.searchsorted(dts, slate_d, side="left"))
        if idx <= 0:
            return {"rest": np.nan, "rotation": np.nan, "form": np.nan, "shot": np.nan}
        prev_d = pd.Timestamp(dts[idx - 1])
        cur_d = pd.Timestamp(slate_d)
        rest = float((cur_d - prev_d).days)
        last5 = mgn[max(0, idx - 5):idx]
        prior = mgn[max(0, idx - 20):max(0, idx - 5)]
        if len(last5) >= 3 and len(prior) >= 3:
            form = float(np.mean(last5) - np.mean(prior))
        elif len(last5) >= 3 and idx > len(last5):
            form = float(np.mean(last5) - np.mean(mgn[:max(0, idx - 5)]))
        else:
            form = np.nan
        r_tail = rot[max(0, idx - 5):idx]
        r_tail = r_tail[np.isfinite(r_tail)]
        rotation = float(np.mean(r_tail)) if len(r_tail) >= 2 else np.nan
        s_tail = sht[max(0, idx - 5):idx]
        s_tail = s_tail[np.isfinite(s_tail)]
        shot = float(np.mean(s_tail)) if len(s_tail) >= 2 else np.nan
        return {"rest": rest, "rotation": rotation, "form": form, "shot": shot}

    # attach features to entry side rows
    feat_df = pd.DataFrame()
    if len(entry_sides):
        fs = entry_sides.copy()
        fs = fs[fs["settled"] & fs["market"].isin(["moneyline", "spread"]) &
                fs["sport"].isin(["NBA", "NHL", "NFL"])].copy()
        # backed/opp codes oriented by side
        backed = np.where(fs["side"].values == "yes", fs["sel_team"].values, fs["opp_code"].values)
        opp = np.where(fs["side"].values == "yes", fs["opp_code"].values, fs["sel_team"].values)
        fs["backed_c"] = backed
        fs["opp_c"] = opp
        need = set(zip(fs["sport"].values, fs["backed_c"].values, fs["slate_date"].values)) | \
               set(zip(fs["sport"].values, fs["opp_c"].values, fs["slate_date"].values))
        cache = {}
        for sp, tm, sd in need:
            if pd.isna(tm) or tm is None or sd is None:
                cache[(sp, tm, sd)] = {"rest": np.nan, "rotation": np.nan, "form": np.nan, "shot": np.nan}
            else:
                cache[(sp, tm, sd)] = team_feats(sp, tm, sd)
        vals = {"rest_days_diff": [], "rotation_share_diff": [], "margin_form_diff": [], "shot_diet_diff": []}
        for r in fs.itertuples(index=False):
            fb = cache.get((r.sport, r.backed_c, r.slate_date), {})
            fo = cache.get((r.sport, r.opp_c, r.slate_date), {})
            def dff(k):
                a = fb.get(k, np.nan) if fb else np.nan
                b = fo.get(k, np.nan) if fo else np.nan
                return float(a - b) if (a is not None and b is not None and np.isfinite(a) and np.isfinite(b)) else np.nan
            vals["rest_days_diff"].append(dff("rest"))
            vals["rotation_share_diff"].append(dff("rotation"))
            vals["margin_form_diff"].append(dff("form"))
            vals["shot_diet_diff"].append(dff("shot"))
        for k, v in vals.items():
            fs[k] = v
        feat_df = fs.reset_index(drop=True)
        log("feature panel rows", len(feat_df), "by sport", feat_df["sport"].value_counts().to_dict(),
            "coverage", {k: round(float(np.isfinite(feat_df[k].values).mean()), 3) for k in vals})
except Exception as e:
    log("feature build error:", repr(e))
    feat_df = pd.DataFrame()

# ---------------------------------------------------------------------------
# 11. Walk-forward OOS feature tests
# ---------------------------------------------------------------------------
feature_results = []


def permute_feature_within_date(df, fvals, seed):
    rng = np.random.default_rng(seed)
    out = np.full(len(df), np.nan, dtype=float)
    for (_s, _d), pos in df.groupby(["sport", "slate_date"]).indices.items():
        idxs = np.asarray(pos)
        idxs = idxs[np.isfinite(fvals[idxs])]
        if len(idxs) == 0:
            continue
        games = df["game_id"].values[idxs]
        ug = pd.unique(games)
        if len(ug) <= 1:
            out[idxs] = fvals[idxs]
            continue
        perm = rng.permutation(len(ug))
        for i, g in enumerate(ug):
            rec = idxs[games == g]
            don = idxs[games == ug[perm[i]]]
            out[rec] = fvals[don][:len(rec)] if len(don) == len(rec) else fvals[don][
                np.linspace(0, len(don) - 1, len(rec)).astype(int)]
    return out


if len(feat_df):
    for fname, fdesc in FEATURE_DEFS:
        for spec in ("additive", "interaction_fair"):
            real_b, real_l, pl_b, pl_l, games_arr, dates_arr = [], [], [], [], [], []
            n_cov, n_tot = 0, 0
            for i, d_test in enumerate(sorted(feat_df.loc[feat_df["slate_date"] >= TEST_START, "slate_date"].unique())):
                tr = feat_df[feat_df["slate_date"] < d_test]
                te = feat_df[feat_df["slate_date"] == d_test]
                if len(tr) < 30 or len(te) == 0:
                    continue
                ftr_raw = pd.to_numeric(tr[fname], errors="coerce").values.astype(float)
                fte_raw = pd.to_numeric(te[fname], errors="coerce").values.astype(float)
                n_tot += len(te)
                n_cov += int(np.isfinite(fte_raw).sum())
                mu = float(np.nanmean(ftr_raw)) if np.isfinite(ftr_raw).any() else 0.0
                sd = float(np.nanstd(ftr_raw)) if np.isfinite(ftr_raw).any() else 1.0
                if not np.isfinite(sd) or sd <= 0:
                    sd = 1.0
                tr = tr.copy(); te = te.copy()
                tr["fz"] = np.where(np.isfinite(ftr_raw), (ftr_raw - mu) / sd, 0.0)
                te["fz"] = np.where(np.isfinite(fte_raw), (fte_raw - mu) / sd, 0.0)
                zm_tr, zf_tr = logit(tr["mid"].values), logit(tr["fair"].values)
                zm_te, zf_te = logit(te["mid"].values), logit(te["fair"].values)
                y_tr = tr["hit"].values.astype(float)
                y_te = te["hit"].values.astype(float)
                Xb_tr = np.column_stack([np.ones(len(tr)), zm_tr, zf_tr])
                Xb_te = np.column_stack([np.ones(len(te)), zm_te, zf_te])
                wb = fit_logit(Xb_tr, y_tr)
                p_base = sig(Xb_te @ wb)
                # placebo feature permutation
                f_tr_pl = permute_feature_within_date(tr, tr["fz"].values, SEED + 100 + i)
                f_te_pl = permute_feature_within_date(te, te["fz"].values, SEED + 200 + i)
                if spec == "additive":
                    Xtr = np.column_stack([np.ones(len(tr)), zm_tr, zf_tr, tr["fz"].values])
                    Xte = np.column_stack([np.ones(len(te)), zm_te, zf_te, te["fz"].values])
                    Xtr_pl = np.column_stack([np.ones(len(tr)), zm_tr, zf_tr, f_tr_pl])
                    Xte_pl = np.column_stack([np.ones(len(te)), zm_te, zf_te, f_te_pl])
                else:
                    Xtr = np.column_stack([np.ones(len(tr)), zm_tr, zf_tr, tr["fz"].values * zf_tr])
                    Xte = np.column_stack([np.ones(len(te)), zm_te, zf_te, te["fz"].values * zf_te])
                    Xtr_pl = np.column_stack([np.ones(len(tr)), zm_tr, zf_tr, f_tr_pl * zf_tr])
                    Xte_pl = np.column_stack([np.ones(len(te)), zm_te, zf_te, f_te_pl * zf_te])
                wf = fit_logit(Xtr, y_tr)
                p_feat = sig(Xte @ wf)
                wf_pl = fit_logit(Xtr_pl, y_tr)
                p_feat_pl = sig(Xte_pl @ wf_pl)
                real_b.append(loss_vec(p_feat, y_te, "brier") - loss_vec(p_base, y_te, "brier"))
                real_l.append(loss_vec(p_feat, y_te, "logloss") - loss_vec(p_base, y_te, "logloss"))
                pl_b.append(loss_vec(p_feat_pl, y_te, "brier") - loss_vec(p_base, y_te, "brier"))
                pl_l.append(loss_vec(p_feat_pl, y_te, "logloss") - loss_vec(p_base, y_te, "logloss"))
                games_arr.append(te["game_id"].values)
                dates_arr.append(te["slate_date"].values)
            if not real_b:
                continue
            d_rb = np.concatenate(real_b); d_rl = np.concatenate(real_l)
            d_pb = np.concatenate(pl_b); d_pl = np.concatenate(pl_l)
            games_c = np.concatenate(games_arr); dates_c = np.concatenate(dates_arr)
            st_b = delta_stats(d_rb, games_c, dates_c, boot=True, B=700, seed=SEED + 301)
            st_l = delta_stats(d_rl, games_c, dates_c, boot=True, B=700, seed=SEED + 302)
            st_pb = delta_stats(d_pb, games_c, dates_c, boot=False)
            st_pl = delta_stats(d_pl, games_c, dates_c, boot=False)
            # train coefficient (full train)
            tr_all = feat_df[feat_df["slate_date"] <= TRAIN_END].copy()
            fa = pd.to_numeric(tr_all[fname], errors="coerce").values.astype(float)
            mu = float(np.nanmean(fa)) if np.isfinite(fa).any() else 0.0
            sd = float(np.nanstd(fa)) if np.isfinite(fa).any() else 1.0
            if not np.isfinite(sd) or sd <= 0:
                sd = 1.0
            fz_a = np.where(np.isfinite(fa), (fa - mu) / sd, 0.0)
            zm_a, zf_a = logit(tr_all["mid"].values), logit(tr_all["fair"].values)
            ya = tr_all["hit"].values.astype(float)
            if spec == "additive":
                Xa = np.column_stack([np.ones(len(tr_all)), zm_a, zf_a, fz_a])
            else:
                Xa = np.column_stack([np.ones(len(tr_all)), zm_a, zf_a, fz_a * zf_a])
            wa = fit_logit(Xa, ya)
            inf_g = cluster_inf(Xa, ya, wa, tr_all["game_id"].values)
            inf_d = cluster_inf(Xa, ya, wa, tr_all["slate_date"].values)
            rec = {
                "feature": fname, "description": fdesc, "spec": spec,
                "test_n": int(len(d_rb)), "coverage_frac": float(n_cov / max(n_tot, 1)),
                "brier_delta_mean": st_b["mean_delta"],
                "brier_ci_date": [st_b.get("ci_date_lo"), st_b.get("ci_date_hi")],
                "brier_ci_game": [st_b.get("ci_game_lo"), st_b.get("ci_game_hi")],
                "brier_t_date": st_b["t_date"], "brier_p_date": st_b["p_date"],
                "brier_t_game": st_b["t_game"], "brier_p_game": st_b["p_game"],
                "brier_p_used": st_b["p_used"],
                "logloss_delta_mean": st_l["mean_delta"],
                "logloss_ci_date": [st_l.get("ci_date_lo"), st_l.get("ci_date_hi")],
                "logloss_ci_game": [st_l.get("ci_game_lo"), st_l.get("ci_game_hi")],
                "logloss_p_used": st_l["p_used"],
                "placebo_brier_delta_mean": st_pb["mean_delta"],
                "placebo_logloss_delta_mean": st_pl["mean_delta"],
                "placebo_brier_p_used": st_pb["p_used"],
                "train_coef": float(wa[3]),
                "train_coef_se_game": float(inf_g["se"][3]),
                "train_coef_p_game": float(inf_g["p"][3]),
                "train_coef_se_date": float(inf_d["se"][3]),
                "train_coef_p_date": float(inf_d["p"][3]),
                "train_n": int(len(tr_all)),
            }
            feature_results.append(rec)
            cell_rows.append({"cell_id": f"feat|{fname}|{spec}|brier", "kind": "feature", "dim": fname,
                              "subset": "test", "p": st_b["p_used"], "n": int(len(d_rb)),
                              "estimate": st_b["mean_delta"]})
            cell_rows.append({"cell_id": f"feat|{fname}|{spec}|logloss", "kind": "feature", "dim": fname,
                              "subset": "test", "p": st_l["p_used"], "n": int(len(d_rl)),
                              "estimate": st_l["mean_delta"]})
            log(f"feature {fname} {spec}: test_n={len(d_rb)} dBrier={st_b['mean_delta']:+.6f} "
                f"(p={st_b['p_used']}) dLL={st_l['mean_delta']:+.6f} (p={st_l['p_used']}) "
                f"placeboB={st_pb['mean_delta']:+.6f} coef={wa[3]:+.4f}")

# ---------------------------------------------------------------------------
# 12. OOS gate baselines: Brier/log-loss comparisons on entry test panel
# ---------------------------------------------------------------------------
gate = {}
if len(entry_sides):
    es_side = entry_sides.copy()
    es_side["fair_pl"] = np.nan
    if len(side_pin_pl):
        plm = side_pin_pl[["ticker", "snap_ns", "side", "fair"]].rename(columns={"fair": "fair_pl"})
        es_side = es_side.merge(plm, on=["ticker", "snap_ns", "side"], how="left")
    te = es_side[es_side["settled"] & es_side["is_test"] & np.isfinite(es_side["fair"].values) &
                 np.isfinite(es_side["mid"].values) & np.isfinite(es_side["close_mid"].values)].copy()
    if len(te):
        y = te["hit"].values.astype(float)
        b_fair = loss_vec(te["fair"].values, y, "brier")
        b_mid = loss_vec(te["mid"].values, y, "brier")
        b_close = loss_vec(te["close_mid"].values, y, "brier")
        l_fair = loss_vec(te["fair"].values, y, "logloss")
        l_mid = loss_vec(te["mid"].values, y, "logloss")
        l_close = loss_vec(te["close_mid"].values, y, "logloss")
        st_vs_mid_b = delta_stats(b_fair - b_mid, te["game_id"].values, te["slate_date"].values,
                                  boot=True, B=800, seed=SEED + 401)
        st_vs_close_b = delta_stats(b_fair - b_close, te["game_id"].values, te["slate_date"].values,
                                    boot=True, B=800, seed=SEED + 402)
        st_vs_mid_l = delta_stats(l_fair - l_mid, te["game_id"].values, te["slate_date"].values,
                                  boot=True, B=800, seed=SEED + 403)
        st_vs_close_l = delta_stats(l_fair - l_close, te["game_id"].values, te["slate_date"].values,
                                    boot=True, B=800, seed=SEED + 404)
        gate = {
            "test_obs": int(len(te)), "test_unique_tickers": int(te["ticker"].nunique()),
            "test_games": int(te["game_id"].nunique()), "test_dates": int(te["slate_date"].nunique()),
            "brier_fair": round(float(b_fair.mean()), 6), "brier_mid": round(float(b_mid.mean()), 6),
            "brier_close_mid": round(float(b_close.mean()), 6),
            "logloss_fair": round(float(l_fair.mean()), 6), "logloss_mid": round(float(l_mid.mean()), 6),
            "logloss_close_mid": round(float(l_close.mean()), 6),
            "fair_vs_mid_brier": {"delta": st_vs_mid_b["mean_delta"], "p_used": st_vs_mid_b["p_used"],
                                  "ci_date": [st_vs_mid_b.get("ci_date_lo"), st_vs_mid_b.get("ci_date_hi")],
                                  "ci_game": [st_vs_mid_b.get("ci_game_lo"), st_vs_mid_b.get("ci_game_hi")]},
            "fair_vs_close_brier": {"delta": st_vs_close_b["mean_delta"], "p_used": st_vs_close_b["p_used"],
                                    "ci_date": [st_vs_close_b.get("ci_date_lo"), st_vs_close_b.get("ci_date_hi")],
                                    "ci_game": [st_vs_close_b.get("ci_game_lo"), st_vs_close_b.get("ci_game_hi")]},
            "fair_vs_mid_logloss": {"delta": st_vs_mid_l["mean_delta"], "p_used": st_vs_mid_l["p_used"]},
            "fair_vs_close_logloss": {"delta": st_vs_close_l["mean_delta"], "p_used": st_vs_close_l["p_used"]},
        }
        # regime-specific entry test comparisons
        reg_gate = {}
        for reg, fn in REGIMES.items():
            dr = te[fn(te)]
            if len(dr) == 0:
                continue
            yr = dr["hit"].values.astype(float)
            bf = loss_vec(dr["fair"].values, yr, "brier")
            bm = loss_vec(dr["mid"].values, yr, "brier")
            bc = loss_vec(dr["close_mid"].values, yr, "brier")
            lf = loss_vec(dr["fair"].values, yr, "logloss")
            lm = loss_vec(dr["mid"].values, yr, "logloss")
            lc = loss_vec(dr["close_mid"].values, yr, "logloss")
            s1 = delta_stats(bf - bm, dr["game_id"].values, dr["slate_date"].values, boot=False)
            s2 = delta_stats(bf - bc, dr["game_id"].values, dr["slate_date"].values, boot=False)
            s3 = delta_stats(lf - lm, dr["game_id"].values, dr["slate_date"].values, boot=False)
            s4 = delta_stats(lf - lc, dr["game_id"].values, dr["slate_date"].values, boot=False)
            reg_gate[reg] = {
                "n_obs": int(len(dr)), "n_tickers": int(dr["ticker"].nunique()),
                "n_games": int(dr["game_id"].nunique()), "n_dates": int(dr["slate_date"].nunique()),
                "brier_fair": round(float(bf.mean()), 6), "brier_mid": round(float(bm.mean()), 6),
                "brier_close_mid": round(float(bc.mean()), 6),
                "delta_brier_fair_mid": s1["mean_delta"], "p_brier_fair_mid": s1["p_used"],
                "delta_brier_fair_close": s2["mean_delta"], "p_brier_fair_close": s2["p_used"],
                "delta_logloss_fair_mid": s3["mean_delta"], "p_logloss_fair_mid": s3["p_used"],
                "delta_logloss_fair_close": s4["mean_delta"], "p_logloss_fair_close": s4["p_used"],
            }
        gate["regimes_test_entry"] = reg_gate
    te_all = es_side[es_side["settled"]]
    if len(te_all):
        ya = te_all["hit"].values.astype(float)
        gate["all_entry"] = {
            "n_obs": int(len(te_all)), "n_tickers": int(te_all["ticker"].nunique()),
            "n_games": int(te_all["game_id"].nunique()), "n_dates": int(te_all["slate_date"].nunique()),
            "brier_fair": round(float(loss_vec(te_all["fair"].values, ya, "brier").mean()), 6),
            "brier_mid": round(float(loss_vec(te_all["mid"].values, ya, "brier").mean()), 6),
            "logloss_fair": round(float(loss_vec(te_all["fair"].values, ya, "logloss").mean()), 6),
            "logloss_mid": round(float(loss_vec(te_all["mid"].values, ya, "logloss").mean()), 6),
        }

# ---------------------------------------------------------------------------
# 13. Multiplicity across every cell tested
# ---------------------------------------------------------------------------
ledger = pd.DataFrame(cell_rows)
valid = np.array([], dtype=bool)
if len(ledger):
    valid = ledger["p"].notna().values & np.isfinite(pd.to_numeric(ledger["p"], errors="coerce").fillna(np.nan).values)
    pvals = pd.to_numeric(ledger.loc[valid, "p"], errors="coerce").values.astype(float)
    q, holm = bh_holm(pvals)
    ledger["q_BH"] = np.nan
    ledger["holm_p"] = np.nan
    if valid.sum() > 0:
        ledger.loc[valid, "q_BH"] = q
        ledger.loc[valid, "holm_p"] = holm
    ledger["sig_BH_05"] = (ledger["q_BH"] <= 0.05)
    ledger["sig_holm_05"] = (ledger["holm_p"] <= 0.05)
    # attach q/holm to output cells by cell_id
    lmap = ledger.set_index("cell_id")[["q_BH", "holm_p", "sig_BH_05", "sig_holm_05"]].to_dict("index")
    for coll in (brier_cells, cons_cells, roi_cells):
        for c in coll:
            cid_b = c["cell_id"] + "|brier" if coll is brier_cells or coll is cons_cells else c["cell_id"]
            cid_l = c["cell_id"] + "|logloss" if coll is brier_cells or coll is cons_cells else c["cell_id"]
            if cid_b in lmap:
                c["q_BH"] = lmap[cid_b]["q_BH"]
                c["holm_p"] = lmap[cid_b]["holm_p"]
                c["sig_BH_05"] = bool(lmap[cid_b]["sig_BH_05"]) if pd.notna(lmap[cid_b]["sig_BH_05"]) else False
                c["sig_holm_05"] = bool(lmap[cid_b]["sig_holm_05"]) if pd.notna(lmap[cid_b]["sig_holm_05"]) else False
            if cid_l in lmap and cid_l != cid_b:
                c["q_BH_logloss"] = lmap[cid_l]["q_BH"]
                c["holm_p_logloss"] = lmap[cid_l]["holm_p"]
                c["sig_BH_05_logloss"] = bool(lmap[cid_l]["sig_BH_05"]) if pd.notna(lmap[cid_l]["sig_BH_05"]) else False
                c["sig_holm_05_logloss"] = bool(lmap[cid_l]["sig_holm_05"]) if pd.notna(lmap[cid_l]["sig_holm_05"]) else False
    for r in feature_results:
        for metric in ("brier", "logloss"):
            cid = f"feat|{r['feature']}|{r['spec']}|{metric}"
            if cid in lmap:
                r[f"q_BH_{metric}"] = lmap[cid]["q_BH"]
                r[f"holm_p_{metric}"] = lmap[cid]["holm_p"]
                r[f"sig_BH_05_{metric}"] = bool(lmap[cid]["sig_BH_05"]) if pd.notna(lmap[cid]["sig_BH_05"]) else False
                r[f"sig_holm_05_{metric}"] = bool(lmap[cid]["sig_holm_05"]) if pd.notna(lmap[cid]["sig_holm_05"]) else False
log("multiplicity ledger cells with p", int(valid.sum()) if len(ledger) else 0,
    "of total", len(ledger))

# ---------------------------------------------------------------------------
# 14. Verdict (predeclared gate)
# ---------------------------------------------------------------------------
verdict = "INCONCLUSIVE"
verdict_reason = []
primary_roi_cell = None
for c in roi_cells:
    if c["cell_id"] == "roi_div2c_spread5_test":
        primary_roi_cell = c
        break
if primary_roi_cell is None:
    for c in roi_cells:
        if c["subset"] == "test" and c["dim"] == "overall" and c["div_threshold"] == 0.02:
            primary_roi_cell = c
            break

roi_pass = False
if primary_roi_cell:
    roi_pass = (primary_roi_cell["roi_dollar_post_fee"] > 0 and
                primary_roi_cell["n_bets"] >= 50 and primary_roi_cell["n_dates"] >= 15 and
                (primary_roi_cell.get("roi_ci_date") or [None, None])[0] is not None and
                primary_roi_cell["roi_ci_date"][0] > 0 and
                (primary_roi_cell.get("roi_ci_game") or [None, None])[0] is not None and
                primary_roi_cell["roi_ci_game"][0] > 0 and
                bool(primary_roi_cell.get("sig_BH_05", False)) and bool(primary_roi_cell.get("sig_holm_05", False)))
else:
    verdict_reason.append("no primary OOS ROI cell")

# test-period calibration win: Pinnacle fair beats Kalshi mid on Brier/log-loss OOS test
calib_win = False
if gate.get("fair_vs_mid_brier") and gate.get("fair_vs_mid_logloss"):
    d_b = gate["fair_vs_mid_brier"]["delta"]
    d_l = gate["fair_vs_mid_logloss"]["delta"]
    d_cb = gate["fair_vs_close_brier"]["delta"]
    d_cl = gate["fair_vs_close_logloss"]["delta"]
    if d_b is not None and d_l is not None and d_cb is not None and d_cl is not None:
        calib_win = (d_b < 0 and d_l < 0 and d_cb < 0 and d_cl < 0)
# significant calibration win: find OOS test regime/overall brier cell sig
sig_calib_cells = []
for c in brier_cells:
    if c.get("subset") != "test":
        continue
    est = c.get("delta_brier_fair_minus_mid")
    if est is not None and est < 0 and bool(c.get("sig_BH_05", False)) and bool(c.get("sig_holm_05", False)):
        sig_calib_cells.append(c["cell_id"])

# data sufficiency: enough settled obs
n_settled = int(side_pin["settled"].sum()) if len(side_pin) else 0
if n_settled < 50:
    verdict = "INCONCLUSIVE"
    verdict_reason.append(f"only {n_settled} settled Pinnacle side observations")
elif roi_pass and calib_win:
    verdict = "EDGE"
elif sig_calib_cells:
    verdict = "DEPLOYABLE FIX"
    verdict_reason.append("OOS calibration/Brier win vs Kalshi mid (BH+Holm significant) with no ROI proof; capped at DEPLOYABLE FIX")
elif calib_win:
    verdict = "NO EDGE" if not roi_pass else "DEPLOYABLE FIX"
    verdict_reason.append("OOS point calibration delta favorable but not multiplicity-significant; ROI gate not met")
else:
    verdict = "NO EDGE"
    verdict_reason.append("no OOS Brier/log-loss win vs both Kalshi mid and B1_market_close, and no positive fee-adjusted ROI gate")
if primary_roi_cell and not roi_pass:
    verdict_reason.append(
        f"primary ROI cell n={primary_roi_cell['n_bets']} dates={primary_roi_cell['n_dates']} "
        f"roi={primary_roi_cell['roi_dollar_post_fee']} ci_date={primary_roi_cell['roi_ci_date']} "
        f"ci_game={primary_roi_cell['roi_ci_game']}")

log("VERDICT", verdict, verdict_reason)

# ---------------------------------------------------------------------------
# 15. Output JSON
# ---------------------------------------------------------------------------
out = {
    "meta": {
        "study_id": "FBQ-848",
        "parent": "W3-D27",
        "generated_ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "cutoff_et": CUTOFF_ET, "train_end": TRAIN_END, "test_start": TEST_START,
        "fee_formula": "ceil(0.07*p*(1-p)*100)/100 per contract, taker",
        "split_note": "ET slate_date; train 2026-12-03..2026-12-12; test 2026-12-13..2026-12-26; no Nov 28-29 fitting",
        "test_window_et_dates": 14,
        "sharp_event_odds_note": "no Pinnacle rows in sharp_event_odds; audit only; primary uses book_game_snapshots_dec Pinnacle",
        "f3_note": "F3 quote_time_log not used; no F3 claim; primary panel is kalshi_pregame_snapshots + book_game_snapshots_dec",
        "fast_roi_guardrail": "real Kalshi asks only; spread<=0.05; exact taker fee; no synthetic fair==ask rows",
        "runtime_s": round(time.time() - T0, 1),
    },
    "audit_inputs": audit_inputs,
    "audit": audit_counts,
    "grade_summary": grade_summary,
    "grade_coverage": {"game_tickers": int(len(grades)), "graded": int(grades["yes_hit"].notna().sum())},
    "gate": gate,
    "brier_cells": brier_cells,
    "consensus_brier_cells": cons_cells,
    "roi_cells": roi_cells,
    "feature_results": feature_results,
    "verdict": verdict,
    "verdict_reason": verdict_reason,
    "primary_roi_cell": primary_roi_cell,
    "n_settled_side_obs": n_settled,
    "multiplicity": {
        "n_cells_with_p": int(valid.sum()) if len(ledger) else 0,
        "n_cells_total": int(len(ledger)),
        "bonferroni_alpha_05": (0.05 / max(int(valid.sum()), 1)) if len(ledger) else None,
    },
    "ledger": ledger.to_dict("records") if len(ledger) else [],
}
out_path = OUT_DIR / "fbq848_env_thin_vs_liquid_kalshi_vs_pinnacle_divergence_results.json"
with open(out_path, "w") as f:
    json.dump(san(out), f, indent=1)
log("wrote", out_path, "size_kb", round(out_path.stat().st_size / 1024.0, 1))
