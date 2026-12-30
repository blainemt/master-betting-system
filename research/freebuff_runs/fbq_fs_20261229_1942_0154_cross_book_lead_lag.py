#!/usr/bin/env python3
"""FBQ-FS-20261229-1942-0154: Cross-book lead-lag on game lines (ALL sports), pre-tip only.

Independent follow-up to lane 0130 (same fleet prompt, queued 19:42 PT). Adds new tests beyond 0130:
  A) per-book lead-lag for ALL 12 bookmakers (not only Pinnacle / sharp consensus): with Kalshi main
     ticks, per-ticker delta correlations (sharp-leads / contemporaneous / Kalshi-leads) and
     clustered VAR regressions, full + test.
  B) pre/post precedence event study around sharp moves >=X pp: signed Kalshi mid change in the
     W-min window BEFORE the sharp snapshot vs the W-min window AFTER it (W=15/30), which directly
     tests which venue moves first.
  C) confirmatory stale-sharp-move taker rule on main + near-miss lines, follow + inverse side,
     real Kalshi asks only, train-only threshold selection, out-of-sample test.
  D) calibration at fixed T-30 (aggregate sources + each of the 12 books), logistic OOS models.

Research only. Read-only staged inputs; no protected SQLite DBs opened; no bets/APIs/live wiring.
Runs on Agent37 Tier 2 (AGENT37_INPUT_DIR / AGENT37_OUTPUT_DIR) or locally with --input-dir / --out-dir.
Inputs are the existing 0082 staging parquets (read-only), <=2026-12-26 ET.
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
STUDY_ID = "FBQ-FS-20261229-1942-0154"
FAMILY = "cross_book_lead_lag"
SEED = 2026122919420154
B_BOOT_GRID = 400
B_BOOT_PRIMARY = 2000
CUTOFF_ET = "2026-12-26"
TRAIN_END = "2026-12-07"
TEST_START = "2026-12-08"
SPREAD_MAX = 0.05
FEE_MULT = 0.07
X_GRID = [1.0, 1.5, 2.0, 3.0]
G_GRID = [0.5, 1.0, 2.0]
SHARP_BOOKS = ["pinnacle", "circasports", "betonlineag", "lowvig", "matchbook", "betfair_ex_eu"]
SOFT_BOOKS = ["draftkings", "fanduel", "betmgm", "betrivers", "williamhill_us", "bovada"]
ALL_BOOKS = SHARP_BOOKS + SOFT_BOOKS
SOURCES = ["pin", "sharp_cons", "soft_cons"]
RULE_SOURCES = ["pin", "sharp_cons"]
NEAR_BY_SPORT = {"NBA": 2.01, "NCAAB": 2.01, "NFL": 2.01, "NHL": 1.51}


def log(*a):
    print(f"[0154 {time.time() - T0:7.1f}s]", *a, flush=True)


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


def to_ns(s):
    """UTC timestamps -> int64 nanoseconds (pandas 3 parses second-precision strings as us)."""
    return pd.to_datetime(s, utc=True, errors="coerce").astype("datetime64[ns, UTC]").astype("int64")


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
    ok = np.isfinite(d)
    d = d[ok]
    clusters = np.asarray(clusters)[ok]
    if len(d) < 2:
        return {"mean": None, "t": None, "p": None, "n_clusters": 0}
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    if C < 2:
        return {"mean": float(d.mean()), "t": None, "p": None, "n_clusters": int(C)}
    sums = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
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
# Team dictionaries / name matching (identical to 0082/0130 staging conventions)
# ---------------------------------------------------------------------------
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
            "Vancouver Canucks": "VAN", "Vegas Golden Knights": "VGK",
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
# Load staged inputs (read-only parquet derived files)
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

# Kalshi meta derived fields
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
km["line"] = np.where(km["line"].isna() & km["kind"].isin(["spread", "total"]),
                      km.get("sp_thr", np.nan) - 0.5, km["line"])

# sigma per sport/market from historical final scores; TRAIN-ONLY (<=2026-12-07 ET)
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
# Book two-way de-vig fair probabilities / implied means (all 12 books)
# ---------------------------------------------------------------------------
bt = bt.copy()
bt["sp"] = bt["sport"].astype(str).str.upper()
bt["bookmaker"] = bt["bookmaker"].astype(str).str.lower()
bt["snap_ns"] = to_ns(bt["snapshot_ts"])
bt["comm_ns"] = to_ns(bt["commence_time"])
price = pd.to_numeric(bt["price"], errors="coerce")
bt["q"] = np.where(price > 0, 100.0 / (price + 100.0),
                   np.where(price < 0, (-price) / ((-price) + 100.0), np.nan))
be = bt.groupby(["sp", "event_id"], as_index=False).agg(
    commence_time=("commence_time", "first"), home_team=("home_team", "first"),
    away_team=("away_team", "first"), nsnaps=("snapshot_ts", "nunique"))
be["comm_ns"] = to_ns(be["commence_time"])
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


def add_series_fields(d, keys):
    d = d.sort_values(keys + ["snap_ns"], kind="mergesort").reset_index(drop=True)
    g = d.groupby(keys, sort=False)
    d["prev_ns"] = g["snap_ns"].shift(1)
    d["prev_val"] = g["book_val"].shift(1)
    d["prev_point"] = g["book_point"].shift(1)
    d["next_ns"] = g["snap_ns"].shift(-1)
    d["next_val"] = g["book_val"].shift(-1)
    d["next_point"] = g["book_point"].shift(-1)
    d["gap_prev_min"] = (d["snap_ns"] - d["prev_ns"]) / 60e9
    d["gap_next_min"] = (d["next_ns"] - d["snap_ns"]) / 60e9
    return d


def agg_source(df, src, min_books=1):
    g = df.groupby(["sp", "event_id", "snap_ns", "market"], as_index=False).agg(
        book_val=("book_val", "median"), book_point=("book_point", "median"),
        snapshot_ts=("snapshot_ts", "first"), n_books=("bookmaker", "nunique"))
    g = g[g["n_books"] >= min_books].copy()
    g["source"] = src
    return g


bs_parts = [
    agg_source(bfair[bfair["bookmaker"] == "pinnacle"], "pin", 1),
    agg_source(bfair[bfair["bookmaker"].isin(SHARP_BOOKS)], "sharp_cons", 2),
    agg_source(bfair[bfair["bookmaker"].isin(SOFT_BOOKS)], "soft_cons", 3),
]
bs = add_series_fields(pd.concat(bs_parts, ignore_index=True), ["source", "market", "event_id"])
log("bseries rows by source", bs.groupby("source").size().to_dict())

bm_series = {}
for bm in ALL_BOOKS:
    d = bfair[bfair["bookmaker"] == bm].copy()
    if len(d):
        bm_series[bm] = add_series_fields(d, ["market", "event_id"])
log("per-book series rows", {k: int(len(v)) for k, v in bm_series.items()})

# ---------------------------------------------------------------------------
# Event matching Kalshi<->book events, scores/outcomes, main/near panel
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
gcols["start_ns"] = to_ns(gcols["start_utc"])
gcols["codes"] = gcols["game_key"].map(lambda k: tuple(sorted(code_name.get(k, {}).keys())))
gcols["n_codes"] = gcols["codes"].map(len)
gcols["slate_date_et_str"] = gcols["slate_date_et"].astype(str).str.slice(0, 10)
be["et_date"] = be["et_date"].astype(str).str.slice(0, 10)
log("Kalshi games", gcols.groupby("sport").size().to_dict())

be = be.copy()
be["code_h"] = None
be["code_a"] = None
for sp in ["NBA", "NFL", "NHL"]:
    m = be["sp"] == sp
    be.loc[m, "code_h"] = be.loc[m, "home_n"].map(FULL2CODE[sp])
    be.loc[m, "code_a"] = be.loc[m, "away_n"].map(FULL2CODE[sp])

matches = []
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
        cand = lut.get((r.slate_date_et_str, frozenset(r.codes)), [])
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
    log("pro match", sp, "kalshi", int(len(em)), "matched", int(n_ok))

bb = be[be["sp"] == "NCAAB"].copy()
em = gcols[(gcols["sport"] == "NCAAB") & (gcols["n_codes"] == 2)]
cnt = 0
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
    home_code, away_code = (k1, k0) if orient == "A" else (k0, k1)
    matches.append({
        "game_key": r.game_key, "sport": "NCAAB", "book_event_id": tr.event_id,
        "home_team": tr.home_team, "away_team": tr.away_team,
        "home_code": home_code, "away_code": away_code,
        "dt_min": dtm, "match_score": float(sc), "match_method": "fuzzy_names_date",
        "slate_date_et": r.slate_date_et, "start_ns": int(r.start_ns)})
    cnt += 1
log("NCAAB match", "kalshi", int(len(em)), "matched", int(cnt))

match_df = pd.DataFrame(matches)
if len(match_df) == 0:
    match_df = pd.DataFrame(columns=["game_key", "sport", "book_event_id", "home_team", "away_team",
                                     "home_code", "away_code", "dt_min", "match_score", "match_method",
                                     "slate_date_et", "start_ns"])
if len(match_df):
    match_df = match_df.drop_duplicates(["game_key"], keep="first")
log("total matched Kalshi games", int(len(match_df)),
    match_df.groupby("sport").size().to_dict() if len(match_df) else {})

km["team_name"] = [code_name.get(gk, {}).get(str(c).upper() if c is not None else "", None)
                   for gk, c in zip(km["game_key"], km["sel_code"])]

# scores mapping
sc = scores.copy()
sc["sp"] = sc["sport"].astype(str).str.upper()
sc["date_et"] = sc["date_et"].astype(str).str.slice(0, 10)
sc["home_code_k"] = [g2k(sp, c) for sp, c in zip(sc["sp"], sc["home_code"])]
sc["away_code_k"] = [g2k(sp, c) for sp, c in zip(sc["sp"], sc["away_code"])]
sc_pro = sc[sc["sp"].isin(["NBA", "NFL", "NHL"])].copy()
sc_pro["codeset"] = [frozenset([h_, a_]) for h_, a_ in zip(sc_pro["home_code_k"], sc_pro["away_code_k"])]
pro_lut = {}
for r in sc_pro.itertuples(index=False):
    pro_lut.setdefault((r.sp, r.date_et, r.codeset), []).append(r)
sc_ncaa = sc[sc["sp"] == "NCAAB"].copy()
sc_ncaa["game_id_s"] = sc_ncaa["game_id"].astype(str)
ncaa_gid = {}
for r in sc_ncaa.itertuples(index=False):
    ncaa_gid.setdefault(r.game_id_s, []).append(r)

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
        "home_score": float(hit.home_score), "away_score": float(hit.away_score),
        "score_home_code": str(hit.home_code_k) if sp != "NCAAB" else str(hit.home_code),
        "score_away_code": str(hit.away_code_k) if sp != "NCAAB" else str(hit.away_code),
        "score_home_name": str(hit.home_team), "score_away_name": str(hit.away_team)})
gscore = pd.DataFrame(score_rows)
log("games matched to scores", int(len(gscore)),
    gscore.groupby("sport").size().to_dict() if len(gscore) else {})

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

ktick = km.merge(gscore[["game_key", "home_score", "away_score", "score_game_id"]],
                 on="game_key", how="left")
ktick = ktick.merge(match_df[["game_key", "book_event_id", "home_team", "away_team", "home_code",
                              "away_code", "dt_min", "match_score", "match_method"]],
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
log("settled tickers", int(ktick["y_yes"].notna().sum()), "of", int(len(ktick)))

# main / near panel classification (median sharp book point over pregame window)
def med_points_for_source(src_name):
    q = bs[bs["source"] == src_name].groupby(["sp", "event_id", "market"])["book_point"].median()
    return q.to_dict()


med_pin = med_points_for_source("pin")
med_cons = med_points_for_source("sharp_cons")


def get_med(sp, eid, market):
    v = med_pin.get((sp, eid, market), np.nan)
    if pd.isna(v):
        v = med_cons.get((sp, eid, market), np.nan)
    return v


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
    L_sharp = np.nan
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
log("panel counts", ktick.groupby("panel").size().to_dict())

# matched Kalshi ticks with valid quote flag
kt_m = kt.merge(ktick[["ticker", "game_key", "kind", "sel_code", "home_code", "away_code",
                       "book_event_id", "panel", "line", "sharp_line", "line_dist", "y_yes",
                       "actual_margin", "actual_total", "team_name", "home_team", "away_team"]],
                on="ticker", how="inner")
kt_m = kt_m[kt_m["book_event_id"].notna()].copy()
if "line_y" in kt_m.columns:
    kt_m["line"] = pd.to_numeric(kt_m["line_y"], errors="coerce")
    if "line_x" in kt_m.columns:
        kt_m["line"] = kt_m["line"].fillna(pd.to_numeric(kt_m["line_x"], errors="coerce"))
    kt_m = kt_m.drop(columns=[c for c in ["line_x", "line_y"] if c in kt_m.columns])
kt_m["snap_ns"] = to_ns(kt_m["snapshot_ts_utc"])
kt_m["start_ns"] = to_ns(kt_m["game_start_utc"])
kt_m["market"] = kt_m["kind"].map({"moneyline": "h2h", "spread": "spreads", "total": "totals"})
for c in ["yes_bid", "yes_ask", "no_bid", "no_ask", "mid_yes", "minutes_to_tip"]:
    kt_m[c] = pd.to_numeric(kt_m[c], errors="coerce")
kt_m["mid_calc"] = (kt_m["yes_bid"] + kt_m["yes_ask"]) / 2.0
qspread = kt_m["yes_ask"] - kt_m["yes_bid"]
kt_m["valid_quote"] = (
    kt_m["ask_valid_yes"].fillna(False).astype(bool)
    & (kt_m["yes_bid"] > 0) & (kt_m["yes_ask"] < 1)
    & (kt_m["no_bid"] > 0) & (kt_m["no_ask"] < 1)
    & (qspread >= 0) & (qspread <= SPREAD_MAX)
    & (kt_m["snap_ns"] < kt_m["start_ns"])
    & (kt_m["minutes_to_tip"] > 0)
)
kt_valid = kt_m[kt_m["valid_quote"]].copy()
log("matched tick rows", int(len(kt_m)), "valid quote", int(len(kt_valid)),
    kt_valid.groupby("sport").size().to_dict())

# ---------------------------------------------------------------------------
# Generic causal alignment: Kalshi ticks -> book series (backward merge_asof)
# ---------------------------------------------------------------------------
TICKS_LUT = kt_valid[["ticker", "snap_ns", "mid_calc"]].sort_values("snap_ns", kind="mergesort").copy()


def align_to_series(book_df, tick_df, src_label):
    b = book_df.copy()
    b["snapshot_ns"] = pd.to_numeric(b["snap_ns"], errors="coerce")
    b["prev_ns2"] = pd.to_numeric(b["prev_ns"], errors="coerce")
    b["sp_sort"] = b["sp"].astype(str)
    b["book_event_id"] = b["event_id"].astype(str)
    b = b.sort_values("snapshot_ns", kind="mergesort")
    bcols = ["sp_sort", "book_event_id", "market", "snapshot_ns", "snapshot_ts", "book_val",
             "book_point", "prev_ns2", "prev_val", "prev_point", "gap_prev_min", "next_ns", "next_val"]
    left = tick_df.copy()
    left["sp_sort"] = left["sport"].astype(str)
    left["book_event_id"] = left["book_event_id"].astype(str)
    left = left.sort_values("snap_ns", kind="mergesort")
    al = pd.merge_asof(
        left, b[bcols], left_on="snap_ns", right_on="snapshot_ns",
        left_by=["sp_sort", "book_event_id", "market"],
        right_by=["sp_sort", "book_event_id", "market"],
        direction="backward", tolerance=90 * 60 * 10**9, allow_exact_matches=True)
    al["gap_to_book_min"] = (al["snap_ns"] - al["snapshot_ns"]) / 60e9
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
    for mask, side_home in ((is_ml & sel_home, True), (is_ml & sel_away, False)):
        if mask.any():
            v = al.loc[mask, "book_val"].astype(float)
            vp = al.loc[mask, "prev_val"].astype(float)
            if not side_home:
                v, vp = 1.0 - v, 1.0 - vp
            p_last[mask] = v
            p_prev[mask] = vp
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

    al = al.sort_values(["ticker", "snap_ns"], kind="mergesort").reset_index(drop=True)
    gt = al.groupby("ticker", sort=False)
    al["prev_k_snap_ns"] = gt["snap_ns"].shift(1)
    al["prev_k_mid"] = gt["mid_calc"].shift(1)
    al["prev_k_gap_min"] = (al["snap_ns"] - al["prev_k_snap_ns"]) / 60e9
    al["next_k_snap_ns"] = gt["snap_ns"].shift(-1)
    al["next_k_mid"] = gt["mid_calc"].shift(-1)
    al["next_k_gap_min"] = (al["next_k_snap_ns"] - al["snap_ns"]) / 60e9
    al["dK_pp"] = 100.0 * (al["mid_calc"] - al["prev_k_mid"])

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

    # mid at last Kalshi tick <= previous book snapshot (causal stale-gap baseline)
    cand_idx = al.index[al["is_entry"]].tolist()
    mid_before = np.full(len(al), np.nan)
    if cand_idx:
        q = al.loc[cand_idx, ["ticker", "prev_ns2"]].copy()
        q["row_idx"] = q.index
        q = q.dropna(subset=["prev_ns2"])
        q["prev_ns2"] = pd.to_numeric(q["prev_ns2"], errors="coerce").astype("int64")
        q = q.sort_values("prev_ns2", kind="mergesort")
        mq = pd.merge_asof(
            q, TICKS_LUT, left_on="prev_ns2", right_on="snap_ns", by="ticker",
            direction="backward", tolerance=45 * 60 * 10**9, allow_exact_matches=True)
        mq["prev_lookup_gap"] = (mq["prev_ns2"] - mq["snap_ns"]) / 60e9
        mq = mq[mq["mid_calc"].notna() & (mq["prev_lookup_gap"] <= 45)]
        for r in mq.itertuples(index=False):
            mid_before[int(r.row_idx)] = float(r.mid_calc)
    al["mid_before"] = mid_before
    sgn = np.sign(al["dS_pp"])
    expected_mid = expit(logit(al["mid_before"]) + al["dlogit_s"])
    al["expected_mid"] = expected_mid
    al["stale_gap_pp"] = 100.0 * sgn * (expected_mid - al["mid_calc"])
    al["k_move_signed_pp"] = 100.0 * sgn * (al["mid_calc"] - al["mid_before"])
    al["expected_move_pp"] = 100.0 * sgn * (expected_mid - al["mid_before"])
    al["next_move_signed_pp"] = 100.0 * sgn * (al["next_k_mid"] - al["mid_calc"])
    al.loc[(al["next_k_gap_min"] > 60) | al["next_k_mid"].isna(), "next_move_signed_pp"] = np.nan
    al.loc[al["mid_before"].isna(), ["stale_gap_pp", "k_move_signed_pp", "expected_move_pp"]] = np.nan
    follow_yes = al["dS_pp"] > 0
    al["follow_is_yes"] = follow_yes
    al["ask_follow"] = np.where(follow_yes, al["yes_ask"], al["no_ask"])
    al["ask_inverse"] = np.where(follow_yes, al["no_ask"], al["yes_ask"])
    al["outcome_follow"] = np.where(follow_yes, al["y_yes"], 1.0 - al["y_yes"])
    al["outcome_inverse"] = 1.0 - al["outcome_follow"]
    al["p_model_follow"] = np.where(follow_yes, al["p_s_last"], 1.0 - al["p_s_last"])
    al["p_model_inverse"] = 1.0 - al["p_model_follow"]
    al["source"] = src_label
    return al


# ledger and result containers
ledger = []
cal_summary_rows = []
cal_bin_rows = []
model_rows = []
ll_summary_rows = []
var_rows = []
prec_rows = []
grid_results = []
selected_results = []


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


# ---------------------------------------------------------------------------
# Fixed T-30 panel, calibration (aggregate sources + each of 12 books), OOS models
# ---------------------------------------------------------------------------
fix = kt_valid.copy()
fix = fix[(fix["minutes_to_tip"] >= 2) & (fix["minutes_to_tip"] <= 240) & fix["y_yes"].notna()].copy()
fix["abs_mtt"] = (fix["minutes_to_tip"] - 30.0).abs()
fix_base = fix.sort_values(["ticker", "abs_mtt"], kind="mergesort").drop_duplicates("ticker").copy()
log("fixed T-30 base tickers", int(len(fix_base)), fix_base.groupby("panel").size().to_dict())

fix_cols = ["ticker", "snap_ns", "p_s_last", "p_s_prev", "dS_pp"]
for src_name in SOURCES:
    sdf = bs[bs["source"] == src_name]
    al_fix = align_to_series(sdf, fix_base, src_name)
    cols = al_fix[fix_cols].copy()
    cols = cols.rename(columns={c: f"{c}_{src_name}" for c in fix_cols if c not in ("ticker", "snap_ns")})
    fix_base = fix_base.merge(cols, on=["ticker", "snap_ns"], how="left")

samples = {"full": lambda d: np.ones(len(d), dtype=bool),
           "train": lambda d: d["slate_date_et"].astype(str).str.slice(0, 10).le(TRAIN_END).values,
           "test": lambda d: d["slate_date_et"].astype(str).str.slice(0, 10).ge(TEST_START).values}

for panel_name in ["main", "near"]:
    for src_name in SOURCES:
        pcol = f"p_s_last_{src_name}"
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
            row = {"source": src_name, "panel": panel_name, "sample": sample_name, "n": int(len(d)),
                   "brier": bm, "brier_mid": bk, "logloss": llm, "logloss_mid": llk,
                   "brier_skill_vs_market": 1 - bm / bk if bk > 0 else None,
                   "logloss_skill_vs_market": 1 - llm / llk if llk > 0 else None,
                   "ece": calc_ece(p, y), "ece_mid": calc_ece(mid, y),
                   "dbrier_mean": ct["mean"], "dbrier_t_cluster": ct["t"], "p_dbrier": ct["p"],
                   "n_clusters": ct["n_clusters"]}
            cal_summary_rows.append(row)
            add_ledger(
                variant_id=f"CAL_{src_name}_{panel_name}_{sample_name}", variant_type="calibration",
                family=FAMILY, source=src_name, panel=panel_name, side="yes", market="ALL", league="ALL",
                sample=sample_name, scope="T30_fixed_entry", n=int(len(d)),
                n_dates=int(d["slate_date_et"].astype(str).str.slice(0, 10).nunique()),
                n_games=int(d["game_key"].nunique()), metric="brier_skill_vs_market",
                value=row["brier_skill_vs_market"], value_lo=None, value_hi=None,
                p_value=ct["p"], p_type="cluster_t_two_sided_brier_diff",
                roi_post_fee=None, roi_pre_fee=None, hit_rate=float(y.mean()),
                price_mean=float(mid.mean()),
                note="sharp fair vs Kalshi mid Brier comparison at T-30 fixed entry")

# calibration bins (aggregate sources, full main panel)
for src_name in SOURCES:
    pcol = f"p_s_last_{src_name}"
    if pcol not in fix_base.columns:
        continue
    d = fix_base[(fix_base["panel"] == "main") & fix_base[pcol].notna() & fix_base["y_yes"].notna()]
    if len(d) == 0:
        continue
    p = d[pcol].astype(float).values
    y = d["y_yes"].astype(float).values
    mid = d["mid_calc"].astype(float).values
    for src_bin, prob in [(src_name, p), ("kalshi_mid", mid)]:
        bins = np.clip(np.floor(prob * 10).astype(int), 0, 9)
        for b in range(10):
            m = bins == b
            if m.any():
                cal_bin_rows.append({"source": src_bin, "bin": b, "n": int(m.sum()),
                                     "mean_pred": float(prob[m].mean()), "obs_rate": float(y[m].mean()),
                                     "mean_mid": float(mid[m].mean())})

# per-book calibration at fixed T-30 (main panel, full + test)
book_cal_rows = []
for bm in ALL_BOOKS:
    if bm not in bm_series:
        continue
    al_b = align_to_series(bm_series[bm], fix_base, bm)
    d0 = al_b[["ticker", "snap_ns", "p_s_last", "dS_pp"]].merge(
        fix_base[["ticker", "snap_ns", "panel", "y_yes", "mid_calc", "game_key", "slate_date_et"]],
        on=["ticker", "snap_ns"], how="inner")
    for sample_name in ["full", "test"]:
        d = d0[(d0["panel"] == "main") & d0["p_s_last"].notna() & d0["y_yes"].notna()].copy()
        d = d[samples[sample_name](d)]
        if len(d) < 10:
            continue
        p = d["p_s_last"].astype(float).values
        y = d["y_yes"].astype(float).values
        mid = d["mid_calc"].astype(float).values
        bm_ = calc_brier(p, y)
        bk = calc_brier(mid, y)
        dbr = (p - y) ** 2 - (mid - y) ** 2
        ct = cluster_t_mean(dbr, d["game_key"].values)
        row = {"bookmaker": bm, "sample": sample_name, "n": int(len(d)),
               "brier_skill_vs_market": 1 - bm_ / bk if bk > 0 else None,
               "ece": calc_ece(p, y), "p_dbrier": ct["p"], "t_cluster": ct["t"]}
        book_cal_rows.append(row)
        add_ledger(
            variant_id=f"CALBOOK_{bm}_main_{sample_name}", variant_type="calibration_book",
            family=FAMILY, source=bm, panel="main", side="yes", market="ALL", league="ALL",
            sample=sample_name, scope="T30_fixed_entry", n=int(len(d)),
            n_dates=int(d["slate_date_et"].astype(str).str.slice(0, 10).nunique()),
            n_games=int(d["game_key"].nunique()), metric="brier_skill_vs_market",
            value=row["brier_skill_vs_market"], value_lo=None, value_hi=None,
            p_value=ct["p"], p_type="cluster_t_two_sided_brier_diff",
            roi_post_fee=None, roi_pre_fee=None, hit_rate=float(y.mean()),
            price_mean=float(mid.mean()), note=f"single book {bm} fair vs Kalshi mid at T-30")
log("book calibration rows", len(book_cal_rows))

# logistic models on fixed main panel (train <= Dec 7 -> OOS test >= Dec 8)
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
    for name, (Xtr, Xte) in specs.items():
        ok_tr = np.isfinite(Xtr).all(axis=1) & np.isfinite(ytr)
        ok_te = np.isfinite(Xte).all(axis=1) & np.isfinite(yte)
        if ok_tr.sum() < 30 or ok_te.sum() < 30:
            continue
        w = fit_logit(Xtr[ok_tr], ytr[ok_tr], l2=1e-3)
        p_pred = expit(np.clip(Xte[ok_te] @ w, -30, 30))
        yy = yte[ok_te]
        bk_sub = calc_brier(mid_te[ok_te], yy)
        bm = calc_brier(p_pred, yy)
        dbr = (p_pred - yy) ** 2 - (mid_te[ok_te] - yy) ** 2
        ct = cluster_t_mean(dbr, te["game_key"].astype(str).values[ok_te])
        mrow = {"spec": name, "sample": "OOS_test", "n_train": int(ok_tr.sum()), "n_test": int(ok_te.sum()),
                "n_dates_test": int(te.loc[ok_te, "slate_date_et"].astype(str).str.slice(0, 10).nunique()),
                "brier": bm, "brier_mid": bk_sub,
                "brier_skill_vs_market": 1 - bm / bk_sub if bk_sub > 0 else None,
                "dbrier_mean": ct["mean"], "dbrier_t_cluster": ct["t"], "p_dbrier": ct["p"],
                "weights": [float(v) for v in w]}
        model_rows.append(mrow)
        add_ledger(
            variant_id=f"MODEL_{name}_OOS", variant_type="model", family=FAMILY, source="pin",
            panel="main", side="yes", market="ALL", league="ALL", sample="test",
            scope="T30_fixed_entry", n=int(ok_te.sum()), n_dates=mrow["n_dates_test"],
            n_games=int(te["game_key"].nunique()), metric="brier_skill_vs_market",
            value=mrow["brier_skill_vs_market"], value_lo=None, value_hi=None,
            p_value=ct["p"], p_type="cluster_t_two_sided_brier_diff", roi_post_fee=None,
            roi_pre_fee=None, hit_rate=float(yy.mean()), price_mean=float(mid_te[ok_te].mean()),
            note=f"logistic {name}; train <= {TRAIN_END}; weights={[round(float(v), 4) for v in w]}")
else:
    log("model skipped: insufficient train/test", len(tr), len(te))
log("calibration rows", len(cal_summary_rows), "model rows", len(model_rows), "ledger so far", len(ledger))

# ---------------------------------------------------------------------------
# A) Per-book lead-lag: correlations + VAR for all 12 books + aggregate sources
# ---------------------------------------------------------------------------
def fast_corr_table(df, xcol, ycol, min_n=5):
    d = df.loc[np.isfinite(df[xcol]) & np.isfinite(df[ycol]),
               ["ticker", "game_key", "sport", "kind", "slate_date_et", xcol, ycol]].copy()
    if len(d) == 0:
        return pd.DataFrame()
    d["xx"] = d[xcol].astype(float) * d[xcol].astype(float)
    d["yy"] = d[ycol].astype(float) * d[ycol].astype(float)
    d["xy"] = d[xcol].astype(float) * d[ycol].astype(float)
    d[xcol] = d[xcol].astype(float)
    d[ycol] = d[ycol].astype(float)
    g = d.groupby("ticker", sort=False).agg(
        n=(xcol, "size"), sx=(xcol, "sum"), sy=(ycol, "sum"),
        sxx=("xx", "sum"), syy=("yy", "sum"), sxy=("xy", "sum"),
        game_key=("game_key", "first"), sport=("sport", "first"),
        market=("kind", "first"), date=("slate_date_et", "first"))
    g = g[g["n"] >= min_n].copy()
    if len(g) == 0:
        return pd.DataFrame()
    cov = g["sxy"] - g["sx"] * g["sy"] / g["n"]
    vx = g["sxx"] - g["sx"] ** 2 / g["n"]
    vy = g["syy"] - g["sy"] ** 2 / g["n"]
    den = np.sqrt(np.maximum(vx, 1e-18) * np.maximum(vy, 1e-18))
    g["corr"] = np.where((vx > 1e-12) & (vy > 1e-12), cov / den, np.nan)
    g["n"] = g["n"].astype(int)
    return g.reset_index()


def build_ll_base(al):
    base = al[al["valid_quote"] & al["p_s_last"].notna() & al["p_s_prev"].notna() &
              al["prev_k_mid"].notna() & (al["prev_k_gap_min"] <= 60) &
              (al["gap_prev_min"] <= 90) & (al["gap_to_book_min"] <= 45) &
              al["dK_pp"].notna() & al["dS_pp"].notna()].copy()
    base = base.sort_values(["ticker", "snap_ns"], kind="mergesort").reset_index(drop=True)
    g = base.groupby("ticker", sort=False)
    base["prev_row_ns"] = g["snap_ns"].shift(1)
    base["dK_prev"] = g["dK_pp"].shift(1)
    base["dS_prev"] = g["dS_pp"].shift(1)
    base["next_row_ns"] = g["snap_ns"].shift(-1)
    base["dS_next"] = g["dS_pp"].shift(-1)
    base["adj_prev"] = (base["snap_ns"] - base["prev_row_ns"]) <= 60 * 60 * 10**9
    base["adj_next"] = (base["next_row_ns"] - base["snap_ns"]) <= 60 * 60 * 10**9
    return base


def leadlag_for_series(series_df, label, is_book=False):
    al = align_to_series(series_df, main_ticks, label)
    base = build_ll_base(al)
    if len(base) == 0:
        log("leadlag empty", label)
        return
    tables = {
        "corr_contemp": fast_corr_table(base, "dS_pp", "dK_pp"),
        "corr_sharp_leads_p1": fast_corr_table(base[base["adj_prev"]].copy(), "dS_prev", "dK_pp"),
        "corr_kalshi_leads_m1": fast_corr_table(base[base["adj_next"]].copy(), "dK_pp", "dS_next"),
    }
    groups = [("ALL", "ALL")] + [("SPORT", s_) for s_ in sorted(base["sport"].dropna().unique())] + \
             [("MARKET", m_) for m_ in sorted(base["kind"].dropna().unique())]
    for metric, tbl in tables.items():
        if len(tbl) == 0:
            continue
        for gtype, gval in groups:
            sub = tbl if gval == "ALL" else (tbl[tbl["sport"] == gval] if gtype == "SPORT" else tbl[tbl["market"] == gval])
            if len(sub) < 3:
                continue
            ct = cluster_t_mean(sub["corr"].values, sub["game_key"].values)
            row = {"book": label, "is_bookmaker": bool(is_book), "group_type": gtype, "group": gval,
                   "metric": metric, "n_tickers": int(len(sub)), "mean_corr": ct["mean"],
                   "t_cluster": ct["t"], "p_cluster": ct["p"], "n_clusters": ct["n_clusters"]}
            ll_summary_rows.append(row)
            add_ledger(
                variant_id=f"LL2_{label}_{gtype}_{gval}_{metric}", variant_type="leadlag",
                family=FAMILY, source=label, panel="main", side="both",
                market=gval if gtype == "MARKET" else "ALL",
                league=gval if gtype == "SPORT" else "ALL", sample="full",
                scope="aligned_30m_changes", n=int(sub["n"].sum()),
                n_dates=int(sub["date"].astype(str).str.slice(0, 10).nunique()),
                n_games=int(sub["game_key"].nunique()), metric=metric, value=ct["mean"],
                value_lo=None, value_hi=None, p_value=ct["p"], p_type="cluster_t_two_sided",
                roi_post_fee=None, roi_pre_fee=None, hit_rate=None, price_mean=None,
                note=f"per-ticker change correlation; n_tickers={len(sub)}; book={label}")
    # VAR regressions: full ALL, test ALL, full by sport, full by market
    var_groups = [("ALL", "ALL")] + [("SPORT", s_) for s_ in sorted(base["sport"].dropna().unique())] + \
                 [("MARKET", m_) for m_ in sorted(base["kind"].dropna().unique())]
    specs = [("full", base, var_groups)]
    base_test = base[base["slate_date_et"].astype(str).str.slice(0, 10).ge(TEST_START)]
    specs.append(("test", base_test, [("ALL", "ALL")]))
    for sample_name, bdf, glist in specs:
        for gtype, gval in glist:
            sub = bdf if gval == "ALL" else (bdf[bdf["sport"] == gval] if gtype == "SPORT" else bdf[bdf["kind"] == gval])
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
            for eq, res, terms in (
                ("dK", rK, [("var_dS_contemp", 2), ("var_dS_lag_sharp_leads", 3)]),
                ("dS", rS, [("var_dK_contemp", 2), ("var_dK_lag_kalshi_leads", 3)]),
            ):
                if res is None:
                    continue
                for nm, idx in terms:
                    vrow = {"book": label, "is_bookmaker": bool(is_book), "sample": sample_name,
                            "group_type": gtype, "group": gval, "equation": eq, "term": nm,
                            "beta": float(res["beta"][idx]), "t": float(res["t"][idx]),
                            "p": float(res["p"][idx]), "n": int(res["n"]),
                            "n_clusters": int(res["n_clusters"])}
                    var_rows.append(vrow)
                    add_ledger(
                        variant_id=f"VAR2_{label}_{sample_name}_{gtype}_{gval}_{nm}",
                        variant_type="leadlag_var", family=FAMILY, source=label,
                        panel="main", side="both", market=gval if gtype == "MARKET" else "ALL",
                        league=gval if gtype == "SPORT" else "ALL", sample=sample_name,
                        scope=f"var_{eq}_eq", n=int(res["n"]),
                        n_dates=int(v["slate_date_et"].astype(str).str.slice(0, 10).nunique()),
                        n_games=int(v["game_key"].nunique()), metric=nm,
                        value=float(res["beta"][idx]), value_lo=None, value_hi=None,
                        p_value=float(res["p"][idx]), p_type="cluster_t_two_sided",
                        roi_post_fee=None, roi_pre_fee=None, hit_rate=None, price_mean=None,
                        note=f"OLS {eq}_t; clusters=game; book={label}")


main_ticks = kt_valid[kt_valid["panel"] == "main"].copy()
log("main ticks for per-book leadlag", int(len(main_ticks)))
for bm in ALL_BOOKS:
    if bm not in bm_series:
        continue
    leadlag_for_series(bm_series[bm], bm, is_book=True)
    log("leadlag done book", bm, "ll", len(ll_summary_rows), "var", len(var_rows))
for src_name in ["pin", "sharp_cons"]:
    leadlag_for_series(bs[bs["source"] == src_name], src_name, is_book=False)
    log("leadlag done source", src_name, "ll", len(ll_summary_rows), "var", len(var_rows))

# ---------------------------------------------------------------------------
# B) Pre/post precedence event study around sharp moves (pin, sharp_cons)
# ---------------------------------------------------------------------------
def lookup_mid(tickers, key_vals, tol_min, n_rows):
    d = pd.DataFrame({"row_idx": np.arange(n_rows),
                      "ticker": np.asarray(tickers),
                      "key": pd.to_numeric(pd.Series(np.asarray(key_vals)), errors="coerce").values})
    d = d.dropna(subset=["key"]).copy()
    if len(d) == 0:
        return np.full(n_rows, np.nan), np.full(n_rows, np.nan)
    d["key"] = d["key"].astype("int64")
    d = d.sort_values("key", kind="mergesort")
    mq = pd.merge_asof(d, TICKS_LUT, left_on="key", right_on="snap_ns", by="ticker",
                       direction="backward", tolerance=int(tol_min * 60 * 10**9),
                       allow_exact_matches=True)
    mids = np.full(n_rows, np.nan)
    nss = np.full(n_rows, np.nan)
    mv = mq.dropna(subset=["mid_calc"])
    if len(mv):
        idx = mv["row_idx"].astype(int).values
        mids[idx] = mv["mid_calc"].astype(float).values
        nss[idx] = pd.to_numeric(mv["snap_ns"], errors="coerce").values
    return mids, nss


aligned_src = {}
for src_name in RULE_SOURCES:
    al = align_to_series(bs[bs["source"] == src_name], kt_valid, src_name)
    aligned_src[src_name] = al
    log("aligned full", src_name, int(len(al)), "entries", int(al["is_entry"].sum()),
        "entries_valid_gap", int((al["is_entry"] & al["stale_gap_pp"].notna()).sum()))

for src_name in RULE_SOURCES:
    al = aligned_src[src_name]
    for panel_name in ["main", "near"]:
        ev_all = al[al["is_entry"] & al["panel"].eq(panel_name) & al["dS_pp"].notna()].copy()
        log("prec base", src_name, panel_name, int(len(ev_all)))
        for X in [1.0, 2.0]:
            ev = ev_all[ev_all["dS_abs_pp"] >= X].copy()
            if len(ev) < 20:
                log("prec skip", src_name, panel_name, X, int(len(ev)))
                continue
            ev = ev.reset_index(drop=True)
            T = pd.to_numeric(ev["snapshot_ns"], errors="coerce")
            ev["T"] = T.values
            ev = ev[T.notna().values].reset_index(drop=True)
            ev["T"] = ev["T"].astype("int64")
            ev["sgn"] = np.sign(ev["dS_pp"])
            n_ev = len(ev)
            for W in [30, 60]:
                T_arr = ev["T"].values
                midT, nsT = lookup_mid(ev["ticker"].values, T_arr, 45, n_ev)
                midpre, nspre = lookup_mid(ev["ticker"].values, T_arr - int(W * 60 * 10**9), W, n_ev)
                midpost, nspost = lookup_mid(ev["ticker"].values, T_arr + int(W * 60 * 10**9), W, n_ev)
                log("prec dbg", src_name, panel_name, X, W, "n", n_ev,
                    "midT", int(np.isfinite(midT).sum()), "pre", int(np.isfinite(midpre).sum()),
                    "post", int(np.isfinite(midpost).sum()))
                q = ev.copy()
                q["mid_T"] = midT
                q["mid_pre"] = midpre
                q["mid_post"] = midpost
                q["pre_signed_pp"] = 100.0 * q["sgn"] * (q["mid_T"] - q["mid_pre"])
                q["post_signed_pp"] = 100.0 * q["sgn"] * (q["mid_post"] - q["mid_T"])
                q["post_minus_pre_pp"] = q["post_signed_pp"] - q["pre_signed_pp"]
                q = q[np.isfinite(q["pre_signed_pp"]) & np.isfinite(q["post_signed_pp"])].copy()
                if len(q) == 0:
                    continue
                glist = [("ALL", "ALL")] + [("SPORT", s_) for s_ in sorted(q["sport"].dropna().unique())] + \
                        [("MARKET", m_) for m_ in sorted(q["kind"].dropna().unique())]
                for gtype, gval in glist:
                    sub = q if gval == "ALL" else (q[q["sport"] == gval] if gtype == "SPORT" else q[q["kind"] == gval])
                    if len(sub) < 10:
                        continue
                    ct = cluster_t_mean(sub["post_minus_pre_pp"].values, sub["game_key"].values)
                    pre_ct = cluster_t_mean(sub["pre_signed_pp"].values, sub["game_key"].values)
                    post_ct = cluster_t_mean(sub["post_signed_pp"].values, sub["game_key"].values)
                    prow = {"source": src_name, "panel": panel_name, "X": X, "W_min": W,
                            "group_type": gtype, "group": gval, "n": int(len(sub)),
                            "n_dates": int(sub["slate_date_et"].astype(str).str.slice(0, 10).nunique()),
                            "n_games": int(sub["game_key"].nunique()),
                            "mean_pre_signed_pp": pre_ct["mean"], "mean_post_signed_pp": post_ct["mean"],
                            "post_minus_pre_pp": ct["mean"], "t_cluster": ct["t"], "p_cluster": ct["p"],
                            "share_pre_gt_post": float((sub["pre_signed_pp"] > sub["post_signed_pp"]).mean())}
                    prec_rows.append(prow)
                    add_ledger(
                        variant_id=f"PREC_{src_name}_{panel_name}_X{X}_W{W}_{gtype}_{gval}",
                        variant_type="precedence_event", family=FAMILY, source=src_name,
                        panel=panel_name, side="follow", market=gval if gtype == "MARKET" else "ALL",
                        league=gval if gtype == "SPORT" else "ALL", sample="full",
                        scope=f"sharp_move_X{X}_W{W}", n=int(len(sub)),
                        n_dates=prow["n_dates"], n_games=prow["n_games"],
                        metric="post_minus_pre_pp", value=ct["mean"], value_lo=None, value_hi=None,
                        p_value=ct["p"], p_type="cluster_t_two_sided", roi_post_fee=None,
                        roi_pre_fee=None, hit_rate=None, price_mean=None,
                        note=f"pre={pre_ct['mean']:.2f}pp post={post_ct['mean']:.2f}pp; "
                             f"share_pre>post={prow['share_pre_gt_post']:.2f}; positive=sharp leads")
    log("precedence done", src_name, "rows", len(prec_rows))

# ---------------------------------------------------------------------------
# C) Stale-sharp-move rule grid, train-only threshold selection, OOS test
# ---------------------------------------------------------------------------
def entry_frame(src_name, panels):
    al = aligned_src.get(src_name)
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


entry_cache = {}
for src_name in RULE_SOURCES:
    for panel_name in ["main", "near"]:
        entry_cache[(src_name, panel_name)] = entry_frame(src_name, [panel_name])

for src_name in RULE_SOURCES:
    for panel_name in ["main", "near"]:
        base = entry_cache[(src_name, panel_name)]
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
                        met = cell_metrics(d, side, B=B_BOOT_GRID,
                                           seed=SEED + int(X * 10) + int(G * 10) + len(grid_results))
                        vid = f"RULE_{src_name}_{panel_name}_{side}_X{X}_G{G}_{sample_name}"
                        grid_results.append({"variant_id": vid, "source": src_name, "panel": panel_name,
                                             "side": side, "X": X, "G": G, "sample": sample_name, **met})
                        add_ledger(
                            variant_id=vid, variant_type="rule_grid", family=FAMILY, source=src_name,
                            panel=panel_name, side=side, market="ALL", league="ALL", sample=sample_name,
                            scope=f"stale_sharp_move_X{X}_G{G}", n=met["n"], n_dates=met["n_dates"],
                            n_games=met["n_games"], metric="roi_post_fee", value=met["roi_post"],
                            value_lo=met["ci_date"][0], value_hi=met["ci_date"][1], p_value=met["p_used"],
                            p_type="max_cluster_bootstrap_p_le0_game_date", roi_post_fee=met["roi_post"],
                            roi_pre_fee=met["roi_pre"], hit_rate=met["hit_rate"], price_mean=met["mean_ask"],
                            note=f"ci_date={met['ci_date']}; ci_game={met['ci_game']}; "
                                 f"p_date={met['p_date']}; p_game={met['p_game']}")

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

for src_name in RULE_SOURCES:
    for panel_name in ["main", "near"]:
        base = entry_cache[(src_name, panel_name)]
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
                row = {"source": src_name, "panel": panel_name, "side": side, "sample": sample_name,
                       "X": X_sel, "G": G_sel, **met}
                selected_results.append(row)
                add_ledger(
                    variant_id=f"SEL_{src_name}_{panel_name}_{side}_{sample_name}",
                    variant_type="rule_selected", family=FAMILY, source=src_name,
                    panel=panel_name, side=side, market="ALL", league="ALL", sample=sample_name,
                    scope=f"selected_X{X_sel}_G{G_sel}", n=met["n"], n_dates=met["n_dates"],
                    n_games=met["n_games"], metric="roi_post_fee", value=met["roi_post"],
                    value_lo=met["ci_date"][0], value_hi=met["ci_date"][1], p_value=met["p_used"],
                    p_type="max_cluster_bootstrap_p_le0_game_date", roi_post_fee=met["roi_post"],
                    roi_pre_fee=met["roi_pre"], hit_rate=met["hit_rate"], price_mean=met["mean_ask"],
                    note=f"selected_rule; ci_date={met['ci_date']}; ci_game={met['ci_game']}")
        if src_name == "pin" and panel_name == "main":
            for side in ["follow", "inverse"]:
                dtest = base[mthr & (base["date"] >= TEST_START)]
                for gtype, gvals, col in [("SPORT", sorted(dtest["sport"].unique()), "sport"),
                                           ("MARKET", sorted(dtest["kind"].unique()), "kind")]:
                    for gv in gvals:
                        sub = dtest[dtest[col] == gv]
                        if len(sub) == 0:
                            continue
                        met = cell_metrics(sub, side, B=B_BOOT_GRID,
                                           seed=SEED + 5000 + len(selected_results))
                        row = {"source": src_name, "panel": panel_name, "side": side, "sample": "test",
                               "group_type": gtype, "group": gv, "X": X_sel, "G": G_sel, **met}
                        selected_results.append(row)
                        add_ledger(
                            variant_id=f"SEL_{src_name}_{panel_name}_{side}_test_{gtype}_{gv}",
                            variant_type="rule_selected_breakdown", family=FAMILY, source=src_name,
                            panel=panel_name, side=side, market=gv if gtype == "MARKET" else "ALL",
                            league=gv if gtype == "SPORT" else "ALL", sample="test",
                            scope=f"selected_X{X_sel}_G{G_sel}", n=met["n"], n_dates=met["n_dates"],
                            n_games=met["n_games"], metric="roi_post_fee", value=met["roi_post"],
                            value_lo=met["ci_date"][0], value_hi=met["ci_date"][1], p_value=met["p_used"],
                            p_type="max_cluster_bootstrap_p_le0_game_date", roi_post_fee=met["roi_post"],
                            roi_pre_fee=met["roi_pre"], hit_rate=met["hit_rate"], price_mean=met["mean_ask"],
                            note=f"breakdown; ci_date={met['ci_date']}; ci_game={met['ci_game']}")

# ---------------------------------------------------------------------------
# Leakage checks, ledger Holm/BH, outputs
# ---------------------------------------------------------------------------
leakage = {}
try:
    leakage["frac_kalshi_snap_before_tip"] = float((kt_m["snap_ns"] < kt_m["start_ns"]).mean()) if len(kt_m) else None
    leakage["n_kalshi_tick_rows"] = int(len(kt_m))
    leakage["max_et_slate_date"] = str(kt_m["slate_date_et"].astype(str).str.slice(0, 10).max())
except Exception as e:
    leakage["kt_audit_error"] = str(e)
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
    leakage["panel_median_vs_earliest_share_within_0p51"] = float(((_agg["first"] - _agg["median"]).abs() <= 0.51).mean()) if len(_agg) else None
    leakage["panel_median_limitation"] = ("main/near panel uses median sharp book_point over full pregame window "
                                          "(known only at tip); panel is a stratification, not an entry-time signal")
except Exception as e:
    leakage["panel_stability_error"] = str(e)
leakage["sigma_train_only"] = f"sigmas fit on scores date_et <= {TRAIN_END} only"
leakage["alignment"] = ("merge_asof backward (book snapshot <= Kalshi snapshot), tolerance 90min; entry requires "
                        "prev Kalshi tick < book snapshot and gap_to_book<=45min, gap_prev<=90min")
leakage["asks"] = ("real Kalshi yes_ask/no_ask from staged ticks only; no translated_main_fair/synthetic zero-vig asks; "
                   "spread<=0.05 valid_quote gate")
leakage["maker"] = "no maker ROI/EDGE claim; taker ROI at real asks with exact ceil fee only"
leakage["precedence_windows"] = ("pre window = last tick in [T-W,T-W] lookup tolerance W; post = last tick in [T,T+W]; "
                                 "mid_T = last tick <= T (tolerance 45min); all lookups strictly pre-tip Kalshi ticks")

ledger_df = pd.DataFrame(ledger)
if len(ledger_df):
    for col in ["variant_id", "variant_type", "family", "source", "panel", "side", "market", "league",
                "sample", "scope", "n", "n_dates", "n_games", "metric", "value", "value_lo", "value_hi",
                "p_value", "p_type", "roi_post_fee", "roi_pre_fee", "hit_rate", "price_mean", "note"]:
        if col not in ledger_df.columns:
            ledger_df[col] = None
    pv = pd.to_numeric(ledger_df["p_value"], errors="coerce").values
    p_bh, p_holm = bh_holm(pv)
    ledger_df["p_bh"] = p_bh
    ledger_df["p_holm"] = p_holm
    ledger_df.to_csv(OUT_DIR / "multiple_testing_ledger.csv", index=False)
elif len(ledger) == 0:
    pd.DataFrame(columns=["variant_id"]).to_csv(OUT_DIR / "multiple_testing_ledger.csv", index=False)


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

_n_tests = int(pd.to_numeric(ledger_df["p_value"], errors="coerce").notna().sum()) if len(ledger_df) else 0
_n_holm_sig = int((pd.to_numeric(ledger_df["p_holm"], errors="coerce") < 0.05).sum()) if len(ledger_df) else 0

# compact leadlog summary for selected key cells
def _find_ll(book, metric, gtype="ALL", gval="ALL"):
    for r in ll_summary_rows:
        if r["book"] == book and r["metric"] == metric and r["group_type"] == gtype and r["group"] == gval:
            return r
    return None


def _find_var(book, term, sample="full", gtype="ALL", gval="ALL"):
    for r in var_rows:
        if (r["book"] == book and r["term"] == term and r["sample"] == sample
                and r["group_type"] == gtype and r["group"] == gval):
            return r
    return None


def _find_prec(src_name, panel, X, W, gtype="ALL", gval="ALL"):
    for r in prec_rows:
        if (r["source"] == src_name and r["panel"] == panel and r["X"] == X and r["W_min"] == W
                and r["group_type"] == gtype and r["group"] == gval):
            return r
    return None


per_book_main = {}
for bm in ALL_BOOKS:
    ll_sl = _find_ll(bm, "corr_sharp_leads_p1")
    ll_c = _find_ll(bm, "corr_contemp")
    ll_kl = _find_ll(bm, "corr_kalshi_leads_m1")
    vr_k = _find_var(bm, "var_dS_lag_sharp_leads")
    vr_s = _find_var(bm, "var_dK_lag_kalshi_leads")
    per_book_main[bm] = {
        "sharp_lead_corr": ll_sl["mean_corr"] if ll_sl else None,
        "sharp_lead_p": ll_sl["p_cluster"] if ll_sl else None,
        "contemp_corr": ll_c["mean_corr"] if ll_c else None,
        "kalshi_lead_corr": ll_kl["mean_corr"] if ll_kl else None,
        "kalshi_lead_p": ll_kl["p_cluster"] if ll_kl else None,
        "var_dS_lag_sharp_leads_beta": vr_k["beta"] if vr_k else None,
        "var_dS_lag_sharp_leads_p": vr_k["p"] if vr_k else None,
        "var_dK_lag_kalshi_leads_beta": vr_s["beta"] if vr_s else None,
        "var_dK_lag_kalshi_leads_p": vr_s["p"] if vr_s else None,
    }

agg_main = {}
for label in ["pin", "sharp_cons"]:
    ll_sl = _find_ll(label, "corr_sharp_leads_p1")
    ll_c = _find_ll(label, "corr_contemp")
    ll_kl = _find_ll(label, "corr_kalshi_leads_m1")
    vr_k = _find_var(label, "var_dS_lag_sharp_leads")
    vr_s = _find_var(label, "var_dK_lag_kalshi_leads")
    agg_main[label] = {
        "sharp_lead_corr": ll_sl["mean_corr"] if ll_sl else None,
        "sharp_lead_p": ll_sl["p_cluster"] if ll_sl else None,
        "contemp_corr": ll_c["mean_corr"] if ll_c else None,
        "kalshi_lead_corr": ll_kl["mean_corr"] if ll_kl else None,
        "kalshi_lead_p": ll_kl["p_cluster"] if ll_kl else None,
        "var_dS_lag_sharp_leads_beta": vr_k["beta"] if vr_k else None,
        "var_dS_lag_sharp_leads_p": vr_k["p"] if vr_k else None,
        "var_dK_lag_kalshi_leads_beta": vr_s["beta"] if vr_s else None,
        "var_dK_lag_kalshi_leads_p": vr_s["p"] if vr_s else None,
    }

precedence_main = {
    "pin_X2_W30": _find_prec("pin", "main", 2.0, 30),
    "pin_X2_W60": _find_prec("pin", "main", 2.0, 60),
    "sharp_cons_X2_W30": _find_prec("sharp_cons", "main", 2.0, 30),
    "pin_near_X2_W30": _find_prec("pin", "near", 2.0, 30),
    "pin_X1_W30": _find_prec("pin", "main", 1.0, 30),
}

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
    "all_books": ALL_BOOKS,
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
        "correction": "Holm and BH over all ledger p_values; primary gate also requires both cluster CIs >0",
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
    "edge_gate": "n>=20 and n_dates>=3 and roi_post_fee>0 and date-cluster CI lo>0 and game-cluster CI lo>0",
    "per_book_leadlag_main": per_book_main,
    "aggregate_leadlag_main": agg_main,
    "precedence_main": precedence_main,
    "calibration_summary": cal_summary_rows,
    "book_calibration": book_cal_rows,
    "model_oos": model_rows,
    "leadlag_summary": ll_summary_rows,
    "var_summary": var_rows,
    "precedence_summary": prec_rows,
    "selected_rule_summary": selected_results,
    "elapsed_s": float(time.time() - T0),
}
with open(OUT_DIR / "results_core.json", "w") as fh:
    json.dump(sanitize(results_core), fh, indent=1)

pd.DataFrame(cal_summary_rows).to_csv(OUT_DIR / "calibration_summary.csv", index=False)
pd.DataFrame(book_cal_rows).to_csv(OUT_DIR / "book_calibration_summary.csv", index=False)
pd.DataFrame(ll_summary_rows).to_csv(OUT_DIR / "per_book_leadlag_summary.csv", index=False)
pd.DataFrame(var_rows).to_csv(OUT_DIR / "per_book_var_summary.csv", index=False)
pd.DataFrame(prec_rows).to_csv(OUT_DIR / "precedence_summary.csv", index=False)
pd.DataFrame(selected_results).to_csv(OUT_DIR / "selected_rule_summary.csv", index=False)
pd.DataFrame(cal_bin_rows).to_csv(OUT_DIR / "calibration_bins.csv", index=False)

log("DONE", "ledger", len(ledger_df), "holm_sig", _n_holm_sig,
    "EDGE_primary", edge_primary, "EDGE_near_follow", edge_near_follow,
    "EDGE_near_inverse", edge_near_inverse, "elapsed_s", round(float(time.time() - T0), 1))
print(json.dumps({
    "study_id": STUDY_ID,
    "n_ledger": int(len(ledger_df)),
    "n_holm_sig": _n_holm_sig,
    "EDGE_primary": bool(edge_primary),
    "EDGE_near_follow": bool(edge_near_follow),
    "EDGE_near_inverse": bool(edge_near_inverse),
    "primary": primary_row,
    "near_follow": near_follow_row,
    "near_inverse": near_inverse_row,
    "agg_leadlag": agg_main,
    "precedence_pin_X2_W30": precedence_main.get("pin_X2_W30"),
}, default=str)[:6000], flush=True)
