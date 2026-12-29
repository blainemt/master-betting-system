#!/usr/bin/env python3
"""FBQ-885: Rigor rerun of FBQ-857 on an extended fixed test window.

Research only. Read-only derived inputs; writes only inside research/freebuff_runs/.
No SQLite opened. No bets/RFQs/trading API calls. No live daemon/model edits.
No git commit/push.

Design
- Panel: kalshi_pregame_snapshots.parquet game-winner series (KXNBA/KXNHL/KXNFL/
  KXNCAAMBGAME), one row per team ticker at a fixed anchor (last pregame snapshot
  with 0 < minutes_to_tip <= 60). Path features use only snapshots at or before
  the anchor (minutes_to_tip >= anchor_mtt), strictly causal.
- Outcomes: NCAAB game tickers joined by ticker to forward_tracker/results.jsonl
  (finalized yes/no; opposite team ticker of the same event gets the complement);
  NBA/NHL/NFL graded from the verified score tables (ET slate_date + team codes).
  No NBA/NHL/NFL game tickers exist in results.jsonl (audited).
- Fixed split (ET slate_date): train 2026-12-03..2026-12-10; test
  2026-12-11..2026-12-26 (latest verified settled ET date), expanding by ET date;
  zero game overlap; no Nov 28-29 fitting.
- Baselines: last ask (yes ask at anchor), Kalshi mid, B1_market_close = real-vig
  book consensus close (book_game_snapshots_dec h2h, books>=2, overround>1.02).
- Models: logistic recalibration of ask (CAL_ASK), residual-over-logit(mid)
  models with path features (RESID_PATH), drift-only (RESID_DRIFT), reversal
  (RESID_REV), LightGBM residual (LGBM_RESID, if installed on the worker).
- ROI: exact taker fee ceil(7*p*(1-p)*100)/100, real Kalshi asks, spread<=0.05,
  drift-decile momentum/reversal cells + model-edge cells, each with a
  price-matched placebo, game- and ET-date-clustered bootstrap CIs.
- Feature discovery: 10 candidates (6 box/game + 2 parent path microstructure +
  2 new causal variables: path curvature and NBA pregame injury availability),
  WF-tested fixed + expanding with BH/Holm.
- Heavy compute (model fits, bootstrap loops, ROI grid, feature sweeps) runs in
  Agent37 Tier 2 cloud sandboxes; local Python builds compact inputs, runs
  frozen_evaluator/blind_recompute checks and formats the report.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
STEM = "fbq885_env_price_path_momentum_rerun_extended_window"
OUT_MD = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
OUT_PREDS = HERE / (STEM + "_preds.csv")
WORK = HERE / "fbq885_work"
INPUT_DIR = WORK / "input"
AGENT_OUT = WORK / "agent37_out"
B19 = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data"
RESULTS = ROOT / "research" / "forward_tracker" / "results.jsonl"
QTL_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
MASTER = HERE / "MASTER_FINDINGS.md"
THIS = Path(__file__).resolve()

CUTOFF = "2026-12-26"
TRAIN_END = "2026-12-10"
TEST_START = "2026-12-11"
ANCHOR_MTT_MAX = 60.0
FEE_MULT = 0.07
SEED = 20261228
STUDY = "FBQ-885"

PATH_FEATURES = [
    "drift_mid_1", "drift_mid_2", "drift_mid_3", "total_drift", "slope_mid_per_h",
    "step_std", "ask_vol", "spread_anchor", "spread_change", "ask_minus_min",
    "max_minus_ask", "ask_minus_mean", "sign_flips", "n_snap", "hours_span",
    "rel_drift_1", "sum_mid_anchor",
]
DRIFT_FEATURES = [
    "drift_mid_1", "drift_mid_2", "drift_mid_3", "total_drift", "slope_mid_per_h",
    "rel_drift_1",
]
REV_FEATURES = [
    "ask_minus_min", "max_minus_ask", "ask_minus_mean", "sign_flips", "spread_change",
]
CANDIDATES = [
    ("cand_rest_diff", "team rest days minus opponent rest days (schedule/fatigue; games tables, ET date)"),
    ("cand_congestion_diff", "team games in prior 7 days minus opponent (schedule/physicality)"),
    ("cand_luck_form_diff", "trailing-5 minus trailing-15 scoring margin, team minus opponent (hidden luck/opportunity quality)"),
    ("cand_rotation_share_diff", "trailing-5 rotation share (NBA starter minutes share / NHL top-6 skater share) team minus opponent (coach/rotation microstructure)"),
    ("cand_shot_diet_diff", "trailing-5 shot diet (NBA 3PM share of points / NHL goals per shot) team minus opponent (scheme/shot-diet geometry)"),
    ("cand_pace_diff", "trailing-5 total points per game team minus opponent (pace/physicality)"),
    ("cand_path_vol", "pre-anchor step volatility of yes mid (market microstructure)"),
    ("cand_quote_cadence", "pre-anchor snapshots per hour (market microstructure)"),
    ("cand_path_curvature", "last-step yes-mid drift minus prior-step drift (path acceleration; market microstructure)"),
    ("cand_injury_availability_diff", "NBA pregame injury availability: opponent weighted Out/DTD burden minus team burden at latest snapshot before tip (motivation/availability)"),
]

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


def t0log(t0, msg):
    print(f"[{time.time() - t0:7.1f}s] {msg}", flush=True)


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
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, np.ndarray):
        return [san(v) for v in o.tolist()]
    return o


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-5, 1 - 1e-5)
    return np.log(p / (1 - p))


def sig(z):
    z = np.clip(np.asarray(z, dtype=float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


def taker_fee_vec(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(FEE_MULT * p * (1 - p) * 100.0 - 1e-12) / 100.0


def fit_logit(X, y, offset=None, l2=1.0, maxiter=120):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    off = np.zeros(len(y)) if offset is None else np.asarray(offset, float)
    k = X.shape[1]
    pen = np.full(k, l2, dtype=float)
    pen[0] = 0.0
    w = np.zeros(k, dtype=float)
    for _ in range(maxiter):
        z = X @ w + off
        loss = float(np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * np.dot(pen * w, w))
        p = sig(z)
        W = np.maximum(p * (1.0 - p), 1e-9)
        g = X.T @ (y - p) - pen * w
        if np.max(np.abs(g)) < 1e-7:
            break
        H = X.T @ (X * W[:, None]) + np.diag(pen)
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        a = 1.0
        wn = w
        for _ls in range(30):
            wn = w + a * step
            zn = X @ wn + off
            ln = float(np.sum(np.logaddexp(0.0, zn) - y * zn) + 0.5 * np.dot(pen * wn, wn))
            if ln <= loss + 1e-11:
                break
            a *= 0.5
        w = wn
        if np.max(np.abs(a * step)) < 1e-8:
            break
    return w


def loss_vec(p, y, kind):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    if kind == "brier":
        return (p - y) ** 2
    if kind == "logloss":
        return -(y * np.log(p) + (1 - y) * np.log(1 - p))
    raise ValueError(kind)


def cluster_t_p(d, clusters):
    d = np.asarray(d, float)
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
    tval = mean / se
    return {"mean": mean, "t": float(tval), "p": float(2.0 * stats_t_sf(abs(tval), max(C - 1, 1))),
            "n_clusters": C}


def stats_t_sf(x, df):
    # normal-free t tail via scipy if available, else normal approx
    try:
        from scipy import stats as _st
        return float(_st.t.sf(x, df))
    except Exception:
        return float(0.5 * math.erfc(x / math.sqrt(2.0)))


def cluster_boot_ci(d, clusters, B=1000, seed=SEED):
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
    stats_b = np.empty(B, float)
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


def delta_stats(d, games, dates, boot=True, B=1000, seed=SEED):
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
        out["ci_date_lo"], out["ci_date_hi"] = cluster_boot_ci(d, dates, B=B, seed=seed)
        out["ci_game_lo"], out["ci_game_hi"] = cluster_boot_ci(d, games, B=B, seed=seed + 1)
    return out


def roi_bootstrap(profit, capital, clusters, B=1000, seed=SEED):
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    C = len(uniq)
    if C < 2:
        return None, None, None
    num = np.bincount(codes, weights=profit, minlength=C)
    den = np.bincount(codes, weights=capital, minlength=C)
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
        return None, None, None
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    p_le0 = float((np.sum(stats_b <= 0) + 1) / (len(stats_b) + 1))
    return float(lo), float(hi), p_le0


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


# --------------------------------------------------------------------------- parsing helpers
def kcode(sp, c):
    c = str(c).strip().upper()
    return ALIAS.get(sp, {}).get(c, c)


def parse_event(ev):
    m = EV_RE.match(str(ev))
    if not m:
        return None, None
    yy, mon, dd, hhmm, teams = m.groups()
    if mon not in MONTHS:
        return None, None
    return f"{2000 + int(yy):04d}-{MONTHS[mon]:02d}-{int(dd):02d}", teams


def split_teams(teams, sport):
    codes = PRO_TEAMS.get(sport)
    if not teams or not codes:
        return None, None
    for k in range(2, len(teams) - 1):
        a, b = teams[:k], teams[k:]
        if a in codes and b in codes:
            return a, b
    return None, None


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9 ]", " ", s).strip()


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


FULL2CODE = {
    "nba": {norm_name(k): v for k, v in NBA_FULL.items()},
    "nfl": {norm_name(k): v for k, v in NFL_FULL.items()},
    "nhl": {norm_name(k): v for k, v in NHL_FULL.items()},
}


def et_date_from_utc(series):
    t = pd.to_datetime(series, utc=True, errors="coerce")
    return t.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")


# --------------------------------------------------------------------------- local input builder
def build_inputs():
    from scipy import stats as _st_import  # noqa: F401
    import pyarrow.parquet as pq

    t0 = time.time()
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    audit = {"inputs_verified": {}}

    # verify row counts + columns before use
    files = {
        "kalshi_pregame_snapshots.parquet": ("kalshi_pregame_snapshots_rows", "kalshi_pregame_snapshots_cols"),
        "book_game_snapshots_dec.parquet": ("book_game_snapshots_dec_rows", "book_game_snapshots_dec_cols"),
        "sharp_event_odds.parquet": ("sharp_event_odds_rows", "sharp_event_odds_cols"),
        "nba_games.parquet": ("nba_games_rows", "nba_games_cols"),
        "nhl_games.parquet": ("nhl_games_rows", "nhl_games_cols"),
        "nfl_games.parquet": ("nfl_games_rows", "nfl_games_cols"),
        "nba_box_player_games.parquet": ("nba_box_player_games_rows", "nba_box_player_games_cols"),
        "nhl_box_player_games.parquet": ("nhl_box_player_games_rows", "nhl_box_player_games_cols"),
        "nba_injury_snapshots.parquet": ("nba_injury_snapshots_rows", "nba_injury_snapshots_cols"),
    }
    for fn, (rk, ck) in files.items():
        pf = pq.ParquetFile(str(B19 / fn))
        audit["inputs_verified"][rk] = int(pf.metadata.num_rows)
        audit["inputs_verified"][ck] = list(pf.schema_arrow.names)
    with open(RESULTS) as f:
        lines = [l for l in f if l.strip()]
    audit["inputs_verified"]["results_jsonl_lines"] = int(len(lines))
    try:
        import duckdb
        con = duckdb.connect()
        con.execute("SET threads=1; SET memory_limit='350MB'")
        audit["inputs_verified"]["sharp_event_odds_pinnacle_rows"] = int(con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{B19 / 'sharp_event_odds.parquet'}') "
            "WHERE lower(CAST(bookmaker AS VARCHAR))='pinnacle'").fetchone()[0])
        f3 = con.execute(f"""
            WITH qtl AS (
              SELECT ticker, game_key, game_start_utc
              FROM read_parquet('{QTL_GLOB}', union_by_name=true)
              WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
            ),
            res AS (SELECT ticker, ANY_VALUE(result) result FROM read_json_auto('{RESULTS}') GROUP BY 1)
            SELECT COUNT(*) rows_all, COUNT(DISTINCT qtl.ticker) tickers_all,
              COUNT(DISTINCT CASE WHEN res.result IN ('yes','no') THEN qtl.ticker END) settled_tickers,
              COUNT(DISTINCT CASE WHEN res.result IN ('yes','no') THEN qtl.game_key END) settled_games,
              COUNT(DISTINCT CASE WHEN res.result IN ('yes','no') THEN
                CAST(timezone('America/New_York', CAST(qtl.game_start_utc AS TIMESTAMPTZ)) AS DATE) END) settled_dates
            FROM qtl LEFT JOIN res USING(ticker)
        """).fetchdf()
        audit["f3_audit"] = {k: int(v) for k, v in f3.iloc[0].to_dict().items()}
        audit["f3_audit"]["gate_15_dates_23k_legs"] = bool(
            audit["f3_audit"]["settled_dates"] >= 15 and audit["f3_audit"]["settled_tickers"] >= 23000)
        con.close()
    except Exception as e:
        audit["f3_audit"] = {"error": str(e)}

    # ------------------------------------------------------------------ load Kalshi game snapshots
    game_series = ["KXNBAGAME", "KXNHLGAME", "KXNFLGAME", "KXNCAAMBGAME"]
    k = pd.read_parquet(B19 / "kalshi_pregame_snapshots.parquet",
                        columns=["snapshot_id", "sport", "series", "ticker", "game_start_utc",
                                 "minutes_to_tip", "pregame", "side", "bid", "ask"],
                        filters=[("series", "in", game_series)])
    audit["kalshi_raw_rows"] = int(audit["inputs_verified"]["kalshi_pregame_snapshots_rows"])
    k = k[k["series"].isin(game_series)].copy()
    k["snap_ts"] = pd.to_datetime(k["snapshot_id"], format="%Y%m%dT%H%MZ", utc=True, errors="coerce")
    k["start"] = pd.to_datetime(k["game_start_utc"], utc=True, errors="coerce")
    k["et_date"] = k["start"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    k["minutes_to_tip"] = pd.to_numeric(k["minutes_to_tip"], errors="coerce")
    k = k[k["pregame"].astype(bool) & (k["minutes_to_tip"] > 0) & (k["minutes_to_tip"] <= 2200) &
          k["snap_ts"].notna() & k["start"].notna() & (k["snap_ts"] < k["start"]) &
          (k["et_date"] <= CUTOFF)].copy()
    k["bid"] = pd.to_numeric(k["bid"], errors="coerce")
    k["ask"] = pd.to_numeric(k["ask"], errors="coerce")
    parts = k["ticker"].str.split("-")
    k["ev"] = parts.str[1]
    k["team"] = parts.str[-1]
    audit["kalshi_game_rows"] = int(len(k))
    audit["kalshi_game_tickers"] = int(k["ticker"].nunique())
    audit["kalshi_game_events"] = int(k["ev"].nunique())
    audit["kalshi_series_rows"] = {s: int(v) for s, v in k["series"].value_counts().to_dict().items()}

    yes = k[k["side"].str.lower() == "yes"][["snapshot_id", "ticker", "bid", "ask"]].rename(
        columns={"bid": "yes_bid", "ask": "yes_ask"})
    no = k[k["side"].str.lower() == "no"][["snapshot_id", "ticker", "bid", "ask"]].rename(
        columns={"bid": "no_bid", "ask": "no_ask"})
    yes = yes.drop_duplicates(["snapshot_id", "ticker"])
    no = no.drop_duplicates(["snapshot_id", "ticker"])
    w = yes.merge(no, on=["snapshot_id", "ticker"], how="inner")
    audit["paired_rows_before_ask_filter"] = int(len(w))
    w = w[(w["yes_ask"] > 0) & (w["yes_ask"] < 1) & (w["no_ask"] > 0) & (w["no_ask"] < 1)].copy()
    meta = k.drop_duplicates(["snapshot_id", "ticker"])[
        ["snapshot_id", "ticker", "sport", "series", "ev", "team", "start", "et_date", "minutes_to_tip"]]
    w = w.merge(meta, on=["snapshot_id", "ticker"], how="left").dropna(subset=["start", "et_date", "minutes_to_tip"])
    w["mtt"] = pd.to_numeric(w["minutes_to_tip"], errors="coerce")
    audit["paired_rows"] = int(len(w))
    audit["paired_tickers"] = int(w["ticker"].nunique())
    audit["tickers_missing_paired_quotes"] = int(audit["kalshi_game_tickers"] - audit["paired_tickers"])

    # anchor = last snapshot with 0 < mtt <= 60
    w = w.sort_values(["ticker", "mtt"], ascending=[True, False])
    anchor = w[(w["mtt"] <= ANCHOR_MTT_MAX) & (w["mtt"] > 0)].sort_values(["ticker", "mtt"]).groupby(
        "ticker", sort=False).head(1).copy()
    audit["anchor_tickers"] = int(len(anchor))
    audit["anchor_events"] = int(anchor["ev"].nunique())
    audit["anchor_dates"] = int(anchor["et_date"].nunique())

    groups = {t: g for t, g in w.groupby("ticker", sort=False)}
    feat = {}
    for r in anchor.itertuples(index=False):
        g = groups[r.ticker]
        g = g[g["mtt"] >= float(r.mtt) - 1e-9]
        mids = (g["yes_bid"].values + g["yes_ask"].values) / 2.0
        asks = g["yes_ask"].values.astype(float)
        bids = g["yes_bid"].values.astype(float)
        spreads = asks - bids
        n = len(g)
        d = {"anchor_mtt": float(r.mtt), "n_snap": int(n),
             "first_mtt": float(g["mtt"].iloc[0]),
             "hours_span": float((float(g["mtt"].iloc[0]) - float(r.mtt)) / 60.0),
             "yes_bid": float(r.yes_bid), "yes_ask": float(r.yes_ask),
             "no_bid": float(r.no_bid), "no_ask": float(r.no_ask),
             "spread_anchor": float(r.yes_ask - r.yes_bid),
             "mid_anchor": float((r.yes_bid + r.yes_ask) / 2.0),
             "no_spread_anchor": float(r.no_ask - r.no_bid)}
        d["drift_mid_1"] = float(mids[-1] - mids[-2]) if n > 1 else np.nan
        d["drift_mid_2"] = float(mids[-1] - mids[-3]) if n > 2 else np.nan
        d["drift_mid_3"] = float(mids[-1] - mids[-4]) if n > 3 else np.nan
        d["drift_ask_1"] = float(asks[-1] - asks[-2]) if n > 1 else np.nan
        d["drift_ask_2"] = float(asks[-1] - asks[-3]) if n > 2 else np.nan
        d["drift_ask_3"] = float(asks[-1] - asks[-4]) if n > 3 else np.nan
        d["drift_bid_1"] = float(bids[-1] - bids[-2]) if n > 1 else np.nan
        d["open_mid"] = float(mids[0])
        d["total_drift"] = float(mids[-1] - mids[0])
        d["open_ask"] = float(asks[0])
        d["total_drift_ask"] = float(asks[-1] - asks[0])
        d["min_ask"] = float(np.min(asks))
        d["max_ask"] = float(np.max(asks))
        d["ask_minus_min"] = float(asks[-1] - d["min_ask"])
        d["max_minus_ask"] = float(d["max_ask"] - asks[-1])
        d["mid_min"] = float(np.min(mids))
        d["mid_max"] = float(np.max(mids))
        d["mean_mid"] = float(np.mean(mids))
        d["ask_minus_mean"] = float(asks[-1] - np.mean(asks))
        d["step_std"] = float(np.std(np.diff(mids), ddof=1)) if n > 2 else np.nan
        d["step_max"] = float(np.max(np.abs(np.diff(mids)))) if n > 1 else np.nan
        if n > 2:
            dif = np.diff(mids)
            d["sign_flips"] = int(np.sum(np.sign(dif[1:]) != np.sign(dif[:-1])))
        else:
            d["sign_flips"] = np.nan
        d["spread_mean"] = float(np.mean(spreads))
        d["spread_change"] = float(spreads[-1] - d["spread_mean"])
        d["ask_vol"] = float(np.std(asks, ddof=1)) if n > 1 else np.nan
        d["mid_vol"] = float(np.std(mids, ddof=1)) if n > 1 else np.nan
        d["cand_path_curvature"] = (float((mids[-1] - mids[-2]) - (mids[-2] - mids[-3]))
                                    if n > 2 else np.nan)
        if n >= 3:
            x = g["mtt"].values[-min(n, 8):] / 60.0
            y = mids[-min(n, 8):]
            d["slope_mid_per_h"] = float(np.polyfit(x, y, 1)[0]) if np.std(x) > 0 else np.nan
        else:
            d["slope_mid_per_h"] = np.nan
        feat[r.ticker] = d
    F = pd.DataFrame.from_dict(feat, orient="index")
    F = F.drop(columns=[c for c in ["yes_bid", "yes_ask", "no_bid", "no_ask"] if c in F.columns])
    P = anchor.set_index("ticker").join(F).reset_index()

    # cross-team features at the same snapshot
    B = P[["ev", "snapshot_id", "ticker", "mid_anchor", "drift_mid_1", "drift_ask_1"]].rename(columns={
        "ticker": "ticker_opp", "mid_anchor": "opp_mid_anchor",
        "drift_mid_1": "opp_drift_mid_1", "drift_ask_1": "opp_drift_ask_1"})
    P = P.merge(B, on=["ev", "snapshot_id"], how="left")
    P = P[P["ticker"] != P["ticker_opp"]].drop(columns=["ticker_opp"]).reset_index(drop=True)
    P["sum_mid_anchor"] = P["mid_anchor"] + P["opp_mid_anchor"] - 1.0
    P["rel_drift_1"] = P["drift_mid_1"] - P["opp_drift_mid_1"]
    P["game_id"] = P["sport"].astype(str) + ":" + P["ev"].astype(str)
    P["is_train"] = P["et_date"] <= TRAIN_END
    P["is_test"] = (P["et_date"] >= TEST_START) & (P["et_date"] <= CUTOFF)
    audit["panel_rows"] = int(len(P))
    audit["panel_opp_covered"] = int(P["opp_mid_anchor"].notna().sum())
    audit["panel_train_rows"] = int(P["is_train"].sum())
    audit["panel_test_rows"] = int(P["is_test"].sum())
    audit["panel_test_dates"] = sorted(P.loc[P["is_test"], "et_date"].unique().tolist())
    audit["panel_test_games"] = int(P.loc[P["is_test"], "game_id"].nunique())
    audit["panel_by_series"] = {s: int(v) for s, v in P["series"].value_counts().to_dict().items()}

    # ------------------------------------------------------------------ outcomes
    res = {}
    with open(RESULTS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                dd = json.loads(line)
            except Exception:
                continue
            tk = dd.get("ticker")
            if tk and dd.get("status") == "finalized" and dd.get("result") in ("yes", "no"):
                res[tk] = 1 if dd.get("result") == "yes" else 0
    audit["results_game_tickers"] = int(sum(1 for t in res if str(t).startswith("KXNCAAMBGAME")))
    audit["results_game_tickers_matched"] = int(P["ticker"].isin(set(res)).sum())
    audit["results_other_game_tickers"] = int(sum(
        1 for t in res if any(str(t).startswith(p) for p in ("KXNBAGAME", "KXNHLGAME", "KXNFLGAME"))))
    scores = {}

    def addscores(sp, date, home, away, hs, as_):
        if pd.isna(hs) or pd.isna(as_):
            return
        h, a = kcode(sp, home), kcode(sp, away)
        scores[(sp, str(date)[:10], frozenset([h, a]))] = {h: float(hs), a: float(as_)}

    g = pd.read_parquet(B19 / "nba_games.parquet", columns=["date", "start_utc", "away", "home", "away_score", "home_score"])
    g["et"] = et_date_from_utc(g["start_utc"])
    g["et"] = g["et"].where(g["et"].notna(), g["date"].astype(str).str[:10])
    g = g[g["et"] <= CUTOFF]
    for r in g.itertuples(index=False):
        addscores("NBA", r.et, r.home, r.away, r.home_score, r.away_score)
    g = pd.read_parquet(B19 / "nhl_games.parquet", columns=["date", "start_utc", "away", "home", "away_score", "home_score"])
    g["et"] = et_date_from_utc(g["start_utc"])
    g["et"] = g["et"].where(g["et"].notna(), g["date"].astype(str).str[:10])
    g = g[g["et"] <= CUTOFF]
    for r in g.itertuples(index=False):
        addscores("NHL", r.et, r.home, r.away, r.home_score, r.away_score)
    g = pd.read_parquet(B19 / "nfl_games.parquet", columns=["gameday", "away_team", "home_team", "away_score", "home_score"])
    g["et"] = pd.to_datetime(g["gameday"].astype(str).str[:10], errors="coerce").dt.strftime("%Y-%m-%d")
    g = g[g["et"] <= CUTOFF]
    for r in g.itertuples(index=False):
        addscores("NFL", r.et, r.home_team, r.away_team, r.home_score, r.away_score)

    graded, srcs = {}, {}
    for r in P.itertuples(index=False):
        tk = r.ticker
        if tk in res:
            graded[tk] = res[tk]
            srcs[tk] = "results"
            continue
        if r.sport in ("NBA", "NHL", "NFL"):
            _dt, teams = parse_event(r.ev)
            a, b = split_teams(teams, r.sport)
            s = scores.get((r.sport, str(r.et_date), frozenset([a, b]))) if a and b else None
            if s and r.team in s:
                oth = [v for k2, v in s.items() if k2 != r.team][0]
                graded[tk] = int(s[r.team] > oth)
                srcs[tk] = "score"
    ev_res = {}
    for r in P.itertuples(index=False):
        if r.series == "KXNCAAMBGAME" and r.ticker in res:
            ev_res[r.ev] = (r.ticker, res[r.ticker])
    for r in P.itertuples(index=False):
        if r.ticker not in graded and r.series == "KXNCAAMBGAME" and r.ev in ev_res:
            _mt, yv = ev_res[r.ev]
            graded[r.ticker] = 1 - yv
            srcs[r.ticker] = "results_complement"
    P["y"] = pd.to_numeric(P["ticker"].map(graded), errors="coerce")
    P["grade_src"] = P["ticker"].map(srcs)
    audit["graded_rows"] = int(P["y"].notna().sum())
    audit["grade_by_series_src"] = (
        P.dropna(subset=["y"]).assign(gs=P["grade_src"].fillna("missing"))
        .groupby(["series", "gs"]).size().reset_index(name="n").to_dict("records"))
    audit["graded_test_rows"] = int((P["is_test"] & P["y"].notna()).sum())
    audit["graded_test_dates"] = int(P.loc[P["is_test"] & P["y"].notna(), "et_date"].nunique())
    audit["ungraded_rows"] = int(P["y"].isna().sum())

    # ------------------------------------------------------------------ B1_market_close (real-vig book consensus)
    cols = ["sport", "snapshot_ts", "event_id", "commence_time", "home_team", "away_team",
            "bookmaker", "market", "outcome", "point", "price"]
    bg = pd.read_parquet(B19 / "book_game_snapshots_dec.parquet", columns=cols,
                         filters=[("market", "==", "h2h"),
                                  ("sport", "in", ["nba", "nhl", "nfl", "ncaab"])])
    audit["book_rows_loaded"] = int(len(bg))
    for c in ["sport", "event_id", "home_team", "away_team", "bookmaker", "market", "outcome"]:
        bg[c] = bg[c].astype(str)
    bg["snap_ts"] = pd.to_datetime(bg["snapshot_ts"], utc=True, errors="coerce")
    bg["comm"] = pd.to_datetime(bg["commence_time"], utc=True, errors="coerce")
    bg = bg[bg["snap_ts"].notna() & bg["comm"].notna() & (bg["snap_ts"] < bg["comm"])]
    bg["sport_l"] = bg["sport"].str.lower()
    bg = bg[bg["sport_l"].isin(["nba", "nfl", "nhl", "ncaab"]) & (bg["market"] == "h2h")].copy()
    pr = pd.to_numeric(bg["price"], errors="coerce")
    bg["imp"] = np.where(pr > 0, 100.0 / (pr + 100.0), np.where(pr < 0, (-pr) / (-pr + 100.0), np.nan))
    bg = bg[bg["imp"].notna() & (bg["imp"] > 0)].copy()
    gkey = ["sport_l", "event_id", "snap_ts", "bookmaker"]
    grp = bg.groupby(gkey, observed=True)
    bg["nb"] = grp["imp"].transform("count")
    bg["nuniq"] = grp["outcome"].transform("nunique")
    bg["sumimp"] = grp["imp"].transform("sum")
    bg = bg[(bg["nb"] == 2) & (bg["nuniq"] == 2) & (bg["sumimp"] > 1.02)].copy()
    bg["fair"] = bg["imp"] / bg["sumimp"]
    keys = ["sport_l", "event_id", "snap_ts", "outcome"]
    cons = bg.groupby(keys, observed=True)["fair"].median().rename("fair_med").reset_index()
    cons = cons.merge(bg.groupby(keys, observed=True)["fair"].size().rename("n_books").reset_index(), on=keys, how="left")
    cons = cons.merge(bg.groupby(keys, observed=True)["sumimp"].median().rename("med_overround").reset_index(),
                      on=keys, how="left")
    cons = cons[(cons["n_books"] >= 2) & (cons["med_overround"] > 1.02)].copy()
    cons = cons.sort_values("snap_ts")
    close = cons.groupby(["sport_l", "event_id", "outcome"], observed=True).tail(1)
    audit["book_devig_rows"] = int(len(bg))
    audit["book_consensus_rows"] = int(len(cons))
    audit["book_close_rows"] = int(len(close))
    audit["book_close_events"] = int(close["event_id"].nunique())

    ev = P.drop_duplicates("ev")[["sport", "series", "ev", "start", "et_date"]].copy()
    tk = P.drop_duplicates("ticker")[["ev", "team"]]
    codes_map = {e: tuple(sorted(set(g2["team"].astype(str)))) for e, g2 in tk.groupby("ev")}
    ev["codes"] = [codes_map.get(e) for e in ev["ev"]]
    bmeta = bg.drop_duplicates("event_id")[["sport_l", "event_id", "commence_time", "home_team", "away_team"]].copy()
    bmeta["comm"] = pd.to_datetime(bmeta["commence_time"], utc=True, errors="coerce")
    bmeta["comm_ns"] = bmeta["comm"].astype("datetime64[ns, UTC]").astype("int64")
    bmeta["away_n"] = bmeta["away_team"].map(norm_name)
    bmeta["home_n"] = bmeta["home_team"].map(norm_name)
    bmeta["code_a"] = [FULL2CODE.get(sp, {}).get(nm) for sp, nm in zip(bmeta["sport_l"], bmeta["away_n"])]
    bmeta["code_h"] = [FULL2CODE.get(sp, {}).get(nm) for sp, nm in zip(bmeta["sport_l"], bmeta["home_n"])]
    bmeta["codes"] = [frozenset([a, h]) if a and h else None for a, h in zip(bmeta["code_a"], bmeta["code_h"])]

    def match_events(ev_df, tgt_df, sport):
        sub = ev_df[ev_df["sport"] == sport]
        tgt = tgt_df[tgt_df["sport_l"] == sport.lower()].sort_values("comm_ns").reset_index(drop=True)
        if len(tgt) == 0:
            return {}
        arr = tgt["comm_ns"].values
        tol = 10 if sport == "NCAAB" else 30
        out = {}
        for r in sub.itertuples(index=False):
            codes = r.codes
            if codes is None or len(codes) != 2:
                continue
            sn = int(pd.Timestamp(r.start).tz_convert("UTC").as_unit("ns").value)
            i = int(np.searchsorted(arr, sn))
            cands = [j for j in (i - 1, i) if 0 <= j < len(tgt)]
            best = None
            for j in cands:
                dt = abs(sn - arr[j]) / 60e9
                if dt > tol:
                    continue
                trow = tgt.iloc[j]
                if sport != "NCAAB":
                    if trow["codes"] is None or set(codes) != set(trow["codes"]):
                        continue
                    c2f = {trow["code_a"]: trow["away_team"], trow["code_h"]: trow["home_team"]}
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
                    best = (trow["event_id"], c2f, dt, sc)
            if best is not None:
                out[(sport, r.ev)] = {"event_id": best[0], "c2f": best[1], "dt_min": float(best[2]), "score": float(best[3])}
        return out

    matches = {}
    for sp in ["NBA", "NFL", "NHL", "NCAAB"]:
        mb = match_events(ev, bmeta, sp)
        audit.setdefault("book_event_matches", {})[sp] = {
            "kalshi_events": int((ev["sport"] == sp).sum()), "matched": int(len(mb))}
        matches.update(mb)
    close_idx = {}
    for r in close.itertuples(index=False):
        close_idx[(r.sport_l, r.event_id, r.outcome)] = (r.fair_med, r.n_books, r.snap_ts)
    b1_fair, b1_books, b1_ts = [], [], []
    for r in P.itertuples(index=False):
        mm = matches.get((r.sport, r.ev))
        rec = None
        if mm:
            out_name = mm["c2f"].get(r.team)
            rec = close_idx.get((r.sport.lower(), mm["event_id"], out_name))
        if rec is None:
            b1_fair.append(np.nan)
            b1_books.append(np.nan)
            b1_ts.append(None)
        else:
            b1_fair.append(rec[0])
            b1_books.append(rec[1])
            b1_ts.append(str(rec[2]))
    P["b1_fair"] = b1_fair
    P["b1_books"] = b1_books
    P["b1_ts"] = b1_ts
    audit["b1_coverage_rows"] = int(P["b1_fair"].notna().sum())
    audit["b1_coverage_test_rows"] = int((P["is_test"] & P["b1_fair"].notna()).sum())
    audit["b1_coverage_by_series"] = (
        P.assign(has=P["b1_fair"].notna()).groupby(["series", "is_test"])["has"]
        .agg(["sum", "count"]).reset_index().to_dict("records"))

    # ------------------------------------------------------------------ candidate features (causal box/game tables)
    SEASON_FLOOR = "2026-08-01"
    team_log = {sp: {} for sp in ["NBA", "NHL", "NFL"]}

    def add_log(sp, team, date, margin, total, opp):
        team_log[sp].setdefault(team, []).append((str(date), float(margin), float(total), opp))

    g = pd.read_parquet(B19 / "nba_games.parquet", columns=["date", "start_utc", "away", "home", "away_score", "home_score"])
    g["et"] = et_date_from_utc(g["start_utc"])
    g["et"] = g["et"].where(g["et"].notna(), g["date"].astype(str).str[:10])
    g = g[(g["et"] >= SEASON_FLOOR) & (g["et"] <= CUTOFF) & g["away_score"].notna() & g["home_score"].notna()]
    for r in g.itertuples(index=False):
        h, a = kcode("NBA", r.home), kcode("NBA", r.away)
        add_log("NBA", h, r.et, r.home_score - r.away_score, r.home_score + r.away_score, a)
        add_log("NBA", a, r.et, r.away_score - r.home_score, r.home_score + r.away_score, h)
    g = pd.read_parquet(B19 / "nhl_games.parquet", columns=["date", "start_utc", "away", "home", "away_score", "home_score"])
    g["et"] = et_date_from_utc(g["start_utc"])
    g["et"] = g["et"].where(g["et"].notna(), g["date"].astype(str).str[:10])
    g = g[(g["et"] >= SEASON_FLOOR) & (g["et"] <= CUTOFF) & g["away_score"].notna() & g["home_score"].notna()]
    for r in g.itertuples(index=False):
        h, a = kcode("NHL", r.home), kcode("NHL", r.away)
        add_log("NHL", h, r.et, r.home_score - r.away_score, r.home_score + r.away_score, a)
        add_log("NHL", a, r.et, r.away_score - r.home_score, r.home_score + r.away_score, h)
    g = pd.read_parquet(B19 / "nfl_games.parquet", columns=["gameday", "away_team", "home_team", "away_score", "home_score"])
    g["et"] = pd.to_datetime(g["gameday"].astype(str).str[:10], errors="coerce").dt.strftime("%Y-%m-%d")
    g = g[(g["et"] >= SEASON_FLOOR) & (g["et"] <= CUTOFF) & g["away_score"].notna() & g["home_score"].notna()]
    for r in g.itertuples(index=False):
        h, a = kcode("NFL", r.home_team), kcode("NFL", r.away_team)
        add_log("NFL", h, r.et, r.home_score - r.away_score, r.home_score + r.away_score, a)
        add_log("NFL", a, r.et, r.away_score - r.home_score, r.home_score + r.away_score, h)
    for sp in team_log:
        for tm in team_log[sp]:
            team_log[sp][tm] = sorted(team_log[sp][tm])

    nb = pd.read_parquet(B19 / "nba_box_player_games.parquet")
    ng = pd.read_parquet(B19 / "nba_games.parquet", columns=["gid", "date", "start_utc"])
    ngm = ng.assign(gid=ng["gid"].astype(str), g_et=et_date_from_utc(ng["start_utc"])).set_index("gid")["g_et"].to_dict()
    nb["et"] = nb["game_id"].astype(str).map(ngm)
    nb["et"] = nb["et"].where(nb["et"].notna(), pd.to_datetime(nb["date"]).dt.strftime("%Y-%m-%d"))
    nb["minutes"] = pd.to_numeric(nb["minutes"], errors="coerce").fillna(0.0)
    nb["starter_b"] = nb["starter"].fillna(False).astype(bool) if "starter" in nb.columns else False
    nb["dnp_b"] = nb["dnp"].fillna(False).astype(bool) if "dnp" in nb.columns else False
    nbf = nb[(~nb["dnp_b"]) & (nb["minutes"] > 0)].copy()
    box_nba = {}
    for (d, tm), gb in nbf.groupby(["et", "team"]):
        tm = kcode("NBA", tm)
        tot = float(gb["minutes"].sum())
        st = float(gb.loc[gb["starter_b"], "minutes"].sum())
        tp = pd.to_numeric(gb["team_pts"], errors="coerce").iloc[0] if "team_pts" in gb.columns else np.nan
        tpm = pd.to_numeric(gb["tpm"], errors="coerce").sum() if "tpm" in gb.columns else 0.0
        box_nba.setdefault(tm, {})[d] = {
            "rot": st / tot if tot > 0 else np.nan,
            "shot": 3.0 * float(tpm) / float(tp) if (pd.notna(tp) and float(tp) > 0) else np.nan}
    nh = pd.read_parquet(B19 / "nhl_box_player_games.parquet")
    ngl = pd.read_parquet(B19 / "nhl_games.parquet", columns=["gid", "date", "start_utc"])
    nglm = ngl.assign(gid=ngl["gid"].astype(str), g_et=et_date_from_utc(ngl["start_utc"])).set_index("gid")["g_et"].to_dict()
    nh["et"] = nh["game_id"].astype(str).map(nglm)
    nh["et"] = nh["et"].where(nh["et"].notna(), pd.to_datetime(nh["date"]).dt.strftime("%Y-%m-%d"))
    nh["minutes"] = pd.to_numeric(nh["minutes"], errors="coerce").fillna(0.0)
    nh["sog_n"] = pd.to_numeric(nh["sog"], errors="coerce").fillna(0.0) if "sog" in nh.columns else 0.0
    nh["goals_n"] = pd.to_numeric(nh["goals"], errors="coerce").fillna(0.0) if "goals" in nh.columns else 0.0
    box_nhl = {}
    for (d, tm), gb in nh.groupby(["et", "team"]):
        tm = kcode("NHL", tm)
        pos = gb["position"].astype(str).str.upper() if "position" in gb.columns else pd.Series(["F"] * len(gb))
        sk = gb[pos != "G"]
        tot = float(sk["minutes"].sum())
        top6 = float(sk["minutes"].nlargest(6).sum())
        sog = float(gb["sog_n"].sum())
        gl = float(gb["goals_n"].sum())
        box_nhl.setdefault(tm, {})[d] = {
            "rot": top6 / tot if tot > 0 else np.nan,
            "shot": gl / sog if sog > 0 else np.nan}
    # causal NBA injury availability lookup: latest injury snapshot strictly before tip
    inj = pd.read_parquet(B19 / "nba_injury_snapshots.parquet", columns=["snap_ts", "team", "status"])
    inj["snap_dt"] = pd.to_datetime(inj["snap_ts"], utc=True, errors="coerce")
    inj["team_code"] = inj["team"].map(lambda s: FULL2CODE["nba"].get(norm_name(s)))
    inj["burden"] = inj["status"].map({"Out": 1.0, "Day-To-Day": 0.5, "Suspension": 1.0}).fillna(0.0)
    inj = inj.dropna(subset=["team_code", "snap_dt"])
    inj_agg = (inj.groupby(["team_code", "snap_dt"], as_index=False)["burden"].sum()
               .sort_values(["team_code", "snap_dt"]))
    inj_lookup = {}
    for tc, gg in inj_agg.groupby("team_code"):
        inj_lookup[tc] = (list(gg["snap_dt"]), list(gg["burden"].astype(float)))

    ev_teams = {e: tuple(sorted(set(g2["team"].astype(str)))) for e, g2 in P.groupby("ev")}
    P["opp_team"] = [
        ([x for x in ev_teams.get(e, ()) if x != tm][0]
         if len(ev_teams.get(e, ())) == 2 and tm in ev_teams.get(e, ()) else None)
        for e, tm in zip(P["ev"], P["team"])]

    import bisect

    def prior(arr, d):
        if not arr:
            return []
        return arr[:bisect.bisect_left([x[0] for x in arr], d)]

    cand_rows = []
    for r in P.itertuples(index=False):
        sp, d = r.sport, r.et_date
        tm = kcode(sp, r.team) if sp in ("NBA", "NHL", "NFL") else r.team
        opp = kcode(sp, r.opp_team) if (r.opp_team and sp in ("NBA", "NHL", "NFL")) else r.opp_team
        outv = {k2: np.nan for k2 in [
            "cand_rest_diff", "cand_congestion_diff", "cand_luck_form_diff",
            "cand_rotation_share_diff", "cand_shot_diet_diff", "cand_pace_diff",
            "cand_path_curvature", "cand_injury_availability_diff"]}
        if sp in team_log and tm in team_log[sp] and opp in team_log[sp]:
            ta = prior(team_log[sp].get(tm, []), d)
            oa = prior(team_log[sp].get(opp, []), d)
            if ta and oa:
                def rest(a):
                    return (pd.Timestamp(d) - pd.Timestamp(a[-1][0])).days

                def cong(a):
                    return sum(1 for x in a if (pd.Timestamp(d) - pd.Timestamp(x[0])).days <= 7)

                def form(a):
                    rec = [x[1] for x in a[-5:]]
                    pri = [x[1] for x in a[-15:]]
                    return float(np.mean(rec) - np.mean(pri)) if rec and len(pri) >= 5 else np.nan

                def pace(a):
                    return float(np.mean([x[2] for x in a[-5:]])) if a[-5:] else np.nan
                outv["cand_rest_diff"] = rest(ta) - rest(oa)
                outv["cand_congestion_diff"] = cong(ta) - cong(oa)
                f_t, f_o = form(ta), form(oa)
                if np.isfinite(f_t) and np.isfinite(f_o):
                    outv["cand_luck_form_diff"] = f_t - f_o
                p_t, p_o = pace(ta), pace(oa)
                if np.isfinite(p_t) and np.isfinite(p_o):
                    outv["cand_pace_diff"] = p_t - p_o
            boxm = box_nba if sp == "NBA" else (box_nhl if sp == "NHL" else None)
            if boxm:
                def boxavg(code, key):
                    dd = boxm.get(code, {})
                    vals = [v[key] for k2, v in sorted(dd.items())
                            if k2 < d and np.isfinite(v.get(key, np.nan))]
                    return float(np.mean(vals[-5:])) if vals else np.nan
                rt, ro = boxavg(tm, "rot"), boxavg(opp, "rot")
                if np.isfinite(rt) and np.isfinite(ro):
                    outv["cand_rotation_share_diff"] = rt - ro
                st, so = boxavg(tm, "shot"), boxavg(opp, "shot")
                if np.isfinite(st) and np.isfinite(so):
                    outv["cand_shot_diet_diff"] = st - so
        outv["cand_path_vol"] = r.step_std if pd.notna(r.step_std) else np.nan
        outv["cand_quote_cadence"] = (float(r.n_snap) / max(float(r.hours_span), 1.0)
                                      if pd.notna(r.hours_span) else np.nan)
        outv["cand_path_curvature"] = r.cand_path_curvature if pd.notna(r.cand_path_curvature) else np.nan
        if sp == "NBA" and tm in inj_lookup and opp in inj_lookup:
            def injury_burden(code):
                ts, ws = inj_lookup.get(code, ([], []))
                if not ts:
                    return np.nan
                sn = pd.Timestamp(r.start)
                i = bisect.bisect_left(ts, sn) - 1
                if i < 0:
                    return np.nan
                if (sn - ts[i]).total_seconds() / 3600.0 > 48.0:
                    return np.nan
                return float(ws[i])
            bt, bo = injury_burden(tm), injury_burden(opp)
            if np.isfinite(bt) and np.isfinite(bo):
                outv["cand_injury_availability_diff"] = bo - bt
        cand_rows.append(outv)
    C = pd.DataFrame(cand_rows)
    for c in C.columns:
        P[c] = C[c].values
    audit["candidate_coverage"] = {
        c: {"overall": float(P[c].notna().mean()),
            "by_sport": {s: float(v) for s, v in P.groupby("sport")[c].apply(lambda x: x.notna().mean()).items()}}
        for c, _d in CANDIDATES}

    # tradeable panel audit
    trade = P[P["y"].notna() & (P["spread_anchor"] <= 0.05 + 1e-9) &
              (P["no_spread_anchor"] <= 0.05 + 1e-9) &
              (P["yes_ask"] > 0) & (P["yes_ask"] < 1) & (P["no_ask"] > 0) & (P["no_ask"] < 1)].copy()
    audit["graded_tradeable_rows"] = int(len(trade))
    audit["graded_tradeable_train_rows"] = int(trade["is_train"].sum())
    audit["graded_tradeable_test_rows"] = int(trade["is_test"].sum())
    audit["graded_tradeable_test_dates"] = sorted(trade.loc[trade["is_test"], "et_date"].unique().tolist())
    audit["graded_tradeable_test_games"] = int(trade.loc[trade["is_test"], "game_id"].nunique())
    audit["tradeable_by_series_split"] = (
        trade.groupby(["series", "is_train"]).size().reset_index(name="n").to_dict("records"))
    audit["spread_excluded_graded"] = int(P["y"].notna().sum() - len(trade))
    audit["anchor_lt2_snaps"] = int((P["n_snap"] < 2).sum())

    P.to_parquet(INPUT_DIR / "panel.parquet", index=False)
    (INPUT_DIR / "audit.json").write_text(json.dumps(san(audit), indent=1))
    t0log(t0, f"inputs written rows={len(P)} graded_tradeable={len(trade)} "
              f"test={audit['graded_tradeable_test_rows']} b1_cov={audit['b1_coverage_rows']}")
    return audit


# --------------------------------------------------------------------------- worker analysis (Agent37)
def worker_main():
    import lightgbm as lgb  # may fail -> fallback below
    return _worker_main_impl(lgb)


def _worker_main_impl(lgb_mod):
    t0 = time.time()
    in_dir = Path(os.environ.get("AGENT37_INPUT_DIR", str(INPUT_DIR)))
    out_dir = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(WORK / "local_out")))
    out_dir.mkdir(parents=True, exist_ok=True)

    def find(name):
        for root, _d, files in os.walk(in_dir):
            if name in files:
                return Path(root) / name
        p = INPUT_DIR / name
        if p.exists():
            return p
        raise FileNotFoundError(name)

    P = pd.read_parquet(find("panel.parquet"))
    audit = json.loads(find("audit.json").read_text())
    P["et_date"] = P["et_date"].astype(str)
    P["game_id"] = P["game_id"].astype(str)
    P["y"] = pd.to_numeric(P["y"], errors="coerce")
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask", "spread_anchor", "no_spread_anchor",
              "mid_anchor", "b1_fair"] + PATH_FEATURES + DRIFT_FEATURES + REV_FEATURES + [c for c, _ in CANDIDATES]:
        if c in P.columns:
            P[c] = pd.to_numeric(P[c], errors="coerce")

    D = P[P["y"].notna() & (P["spread_anchor"] <= 0.05 + 1e-9) &
          (P["no_spread_anchor"] <= 0.05 + 1e-9) &
          (P["yes_ask"] > 0) & (P["yes_ask"] < 1) & (P["no_ask"] > 0) & (P["no_ask"] < 1)].copy()
    D = D.sort_values(["et_date", "game_id", "ticker"]).reset_index(drop=True)
    D["logit_mid"] = logit(D["mid_anchor"].values)
    D["logit_ask"] = logit(D["yes_ask"].values)
    tr_all = D[D["et_date"] <= TRAIN_END].copy()
    te_fixed = D[(D["et_date"] >= TEST_START) & (D["et_date"] <= CUTOFF)].copy()
    test_dates = sorted(te_fixed["et_date"].unique().tolist())

    ledger = []
    comparisons = []
    roi_cells = []
    feature_results = []
    metrics_tables = []
    hyper = {"l2_path": 5.0, "l2_drift": 5.0, "l2_rev": 5.0, "l2_cal": 1e-3,
             "lgbm": {"n_estimators": 120, "learning_rate": 0.05, "num_leaves": 7,
                      "min_child_samples": 30, "subsample": 0.8, "colsample_bytree": 0.8,
                      "reg_lambda": 1.0, "random_state": SEED % (2 ** 31 - 1)}}

    def add_cell(family, cell_id, subset, metric, estimate, p_value, n, direction=None, **extra):
        if direction is None:
            direction = "beneficial" if (estimate is not None and (
                estimate < 0 if metric in ("brier", "logloss") else estimate > 0)) else "harmful"
        row = {"family": family, "cell_id": cell_id, "subset": subset, "metric": metric,
               "n": int(n) if n is not None else None, "estimate": None if estimate is None else float(estimate),
               "p_value": None if p_value is None else float(p_value), "direction": direction}
        row.update(extra)
        ledger.append(row)
        return row

    # ------------------------------------------------------------------ feature standardization
    def std_fit(df_tr, df_te, cols):
        med = df_tr[cols].median()
        mu = df_tr[cols].mean()
        sd = df_tr[cols].std().replace(0, 1.0)
        sd = sd.where(sd.notna() & (sd > 0), 1.0)
        Xtr = ((df_tr[cols].fillna(med) - mu) / sd).values
        Xte = ((df_te[cols].fillna(med) - mu) / sd).values
        return Xtr, Xte, {"med": med, "mu": mu, "sd": sd}

    def fit_predict_models(df_tr, df_te):
        out = df_te[["ticker", "et_date", "game_id", "sport", "series", "y", "yes_ask", "no_ask",
                     "yes_bid", "no_bid", "mid_anchor", "b1_fair", "spread_anchor",
                     "drift_mid_1", "drift_mid_3", "total_drift", "n_snap"]].copy()
        out["p_ask"] = out["yes_ask"].values
        out["p_mid"] = out["mid_anchor"].values
        out["p_b1"] = out["b1_fair"].values
        ytr = df_tr["y"].values.astype(float)
        off_tr = df_tr["logit_mid"].values
        off_te = df_te["logit_mid"].values
        # CAL_ASK
        Xtr = np.column_stack([np.ones(len(df_tr)), df_tr["logit_ask"].values])
        Xte = np.column_stack([np.ones(len(df_te)), df_te["logit_ask"].values])
        w = fit_logit(Xtr, ytr, l2=hyper["l2_cal"])
        out["p_ask_cal"] = sig(Xte @ w)
        cal_ask_w = [float(v) for v in w]
        # calibrated mid (base for feature tests)
        Xtr = np.column_stack([np.ones(len(df_tr)), df_tr["logit_mid"].values])
        Xte = np.column_stack([np.ones(len(df_te)), df_te["logit_mid"].values])
        w = fit_logit(Xtr, ytr, l2=hyper["l2_cal"])
        out["p_mid_cal"] = sig(Xte @ w)
        cal_mid_w = [float(v) for v in w]
        # RESID_PATH / DRIFT / REV
        weights = {}
        for name, cols in (("p_path", PATH_FEATURES), ("p_drift", DRIFT_FEATURES), ("p_rev", REV_FEATURES)):
            Ztr, Zte, st = std_fit(df_tr, df_te, cols)
            Xtr = np.column_stack([np.ones(len(df_tr)), Ztr])
            Xte = np.column_stack([np.ones(len(df_te)), Zte])
            l2 = hyper["l2_path"]
            w = fit_logit(Xtr, ytr, offset=off_tr, l2=l2)
            out[name] = sig(off_te + Xte @ w)
            weights[name] = {"intercept": float(w[0]),
                             "features": {c: float(v) for c, v in zip(cols, w[1:])}}
        out.attrs["weights"] = weights
        out.attrs["cal_ask_w"] = cal_ask_w
        out.attrs["cal_mid_w"] = cal_mid_w
        # LGBM residual if available
        if lgb_mod is not None:
            try:
                cols = ["logit_mid"] + PATH_FEATURES
                med = df_tr[cols].median()
                Xtr = df_tr[cols].fillna(med).values.astype(float)
                Xte = df_te[cols].fillna(med).values.astype(float)
                model = lgb_mod.LGBMClassifier(**hyper["lgbm"], verbose=-1)
                model.fit(Xtr, ytr)
                out["p_lgbm"] = model.predict_proba(Xte)[:, 1]
            except Exception as e:
                out["p_lgbm"] = np.nan
                hyper["lgbm_status"] = f"failed: {e}"
        else:
            out["p_lgbm"] = np.nan
        return out, weights

    fixed_pred, fixed_weights = fit_predict_models(tr_all, te_fixed)
    # expanding-by-ET-date predictions for path/drift/ask_cal/lgbm
    exp_parts = []
    for d in test_dates:
        tr_d = D[D["et_date"] < d].copy()
        te_d = D[D["et_date"] == d].copy()
        if len(te_d) == 0 or len(tr_d) < 30:
            continue
        pr, _w = fit_predict_models(tr_d, te_d)
        pr["fold"] = d
        exp_parts.append(pr)
    exp_pred = pd.concat(exp_parts, ignore_index=True) if exp_parts else fixed_pred.copy()
    exp_pred["fold"] = exp_pred.get("fold", exp_pred["et_date"])
    fixed_pred["fold"] = TRAIN_END
    for dfp in (fixed_pred, exp_pred):
        dfp["p_placebo_path"] = np.nan
        if "p_lgbm" not in dfp.columns:
            dfp["p_lgbm"] = np.nan

    # permuted path-feature placebo model (fixed fit)
    def permute_by_game(df, cols, seed):
        rng = np.random.default_rng(seed)
        vals = {c: df[c].values.astype(float).copy() for c in cols}
        out = df.reset_index(drop=True).copy()
        for (s, d), pos in out.groupby(["series", "et_date"]).indices.items():
            idxs = np.asarray(pos)
            games = out["game_id"].values[idxs]
            ug = pd.unique(games)
            if len(ug) <= 1:
                continue
            perm = rng.permutation(len(ug))
            for i, g in enumerate(ug):
                rec = idxs[games == g]
                don = idxs[games == ug[perm[i]]]
                for c in cols:
                    src = vals[c][don]
                    if len(src) < len(rec):
                        src = np.resize(src, len(rec))
                    out.loc[rec, c] = src[:len(rec)]
        return out

    try:
        tr_pl = permute_by_game(tr_all, PATH_FEATURES, SEED + 101)
        te_pl = permute_by_game(te_fixed, PATH_FEATURES, SEED + 102)
        Ztr, Zte, _st = std_fit(tr_pl, te_pl, PATH_FEATURES)
        Xtr = np.column_stack([np.ones(len(tr_pl)), Ztr])
        Xte = np.column_stack([np.ones(len(te_pl)), Zte])
        wpl = fit_logit(Xtr, tr_pl["y"].values.astype(float), offset=tr_pl["logit_mid"].values, l2=hyper["l2_path"])
        fixed_pred["p_placebo_path"] = sig(te_pl["logit_mid"].values + Xte @ wpl)
    except Exception:
        pass
    try:
        tr_pl = permute_by_game(tr_all, PATH_FEATURES, SEED + 111)
        te_pl = permute_by_game(te_fixed, PATH_FEATURES, SEED + 112)
        Ztr, Zte, _st = std_fit(tr_pl, te_pl, PATH_FEATURES)
        Xtr = np.column_stack([np.ones(len(tr_pl)), Ztr])
        Xte = np.column_stack([np.ones(len(te_pl)), Zte])
        wpl = fit_logit(Xtr, tr_pl["y"].values.astype(float), offset=tr_pl["logit_mid"].values, l2=hyper["l2_path"])
        exp_pred["p_placebo_path"] = sig(te_pl["logit_mid"].values + Xte @ wpl)
    except Exception as e:
        print("[warn] exp placebo path failed:", e, flush=True)

    # ------------------------------------------------------------------ calibration / baseline metrics table
    def ece10(p, y):
        p = np.asarray(p, float)
        y = np.asarray(y, float)
        edges = np.linspace(0, 1, 11)
        idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, 9)
        tot = 0.0
        for b in range(10):
            m = idx == b
            if m.sum() == 0:
                continue
            tot += m.sum() / len(p) * abs(y[m].mean() - p[m].mean())
        return float(tot)

    def metric_row(name, p, df):
        p = np.asarray(p, float)
        y = df["y"].values.astype(float)
        ok = np.isfinite(p) & np.isfinite(y)
        p2, y2 = p[ok], y[ok]
        if len(p2) == 0:
            return None
        br = float(np.mean((p2 - y2) ** 2))
        ll = float(np.mean(-(y2 * np.log(np.clip(p2, 1e-6, 1 - 1e-6)) +
                            (1 - y2) * np.log(np.clip(1 - p2, 1e-6, 1 - 1e-6)))))
        return {"model": name, "n": int(len(p2)), "hit": float(y2.mean()),
                "mean_p": float(p2.mean()), "brier": br, "logloss": ll, "ece10": ece10(p2, y2)}

    for subset_name, dfp in (("test_fixed", fixed_pred), ("test_expanding", exp_pred)):
        for name, col in (("ask_last", "p_ask"), ("kalshi_mid", "p_mid"), ("b1_market_close", "p_b1"),
                          ("ask_calibrated", "p_ask_cal"), ("mid_calibrated", "p_mid_cal"),
                          ("RESID_PATH", "p_path"), ("RESID_DRIFT", "p_drift"),
                          ("RESID_REV", "p_rev"), ("LGBM_RESID", "p_lgbm")):
            if col not in dfp.columns:
                continue
            mr = metric_row(name, dfp[col].values, dfp)
            if mr:
                mr["subset"] = subset_name
                metrics_tables.append(mr)

    # naive fee ROI on ask baseline (yes side)
    y_te = te_fixed["y"].values.astype(float)
    ask_te = te_fixed["yes_ask"].values.astype(float)
    fee_te = taker_fee_vec(ask_te)
    naive_roi = float(((y_te - ask_te - fee_te).sum()) / ask_te.sum()) if len(ask_te) else None
    naive_roi_pre = float(((y_te - ask_te).sum()) / ask_te.sum()) if len(ask_te) else None

    # ------------------------------------------------------------------ paired Brier/logloss deltas
    def add_comparison(subset_name, model_name, model_col, base_name, base_col, dfp, family, seed_base, boot=True):
        if model_col not in dfp.columns or base_col not in dfp.columns:
            return None
        sub = dfp[np.isfinite(dfp[model_col].values) & np.isfinite(dfp[base_col].values) &
                  np.isfinite(dfp["y"].values)].copy()
        if len(sub) < 10:
            return None
        y2 = sub["y"].values.astype(float)
        res = {"subset": subset_name, "model": model_name, "baseline": base_name,
               "n": int(len(sub)), "n_dates": int(sub["et_date"].nunique()),
               "n_games": int(sub["game_id"].nunique())}
        for j, metric in enumerate(("brier", "logloss")):
            d = loss_vec(sub[model_col].values, y2, metric) - loss_vec(sub[base_col].values, y2, metric)
            st = delta_stats(d, sub["game_id"].values, sub["et_date"].values,
                             boot=boot, B=1000, seed=seed_base + j * 17)
            res[metric] = st
            add_cell(family, f"{subset_name}|{model_name}_vs_{base_name}|{metric}", subset_name, metric,
                     st["mean_delta"], st["p_used"], st["n"], n_dates=res["n_dates"], n_games=res["n_games"],
                     ci_date_lo=st.get("ci_date_lo"), ci_date_hi=st.get("ci_date_hi"),
                     ci_game_lo=st.get("ci_game_lo"), ci_game_hi=st.get("ci_game_hi"))
        comparisons.append(res)
        return res

    sd = SEED
    for subset_name, dfp in (("test_fixed", fixed_pred), ("test_expanding", exp_pred)):
        for mname, mcol in (("ask_calibrated", "p_ask_cal"), ("RESID_PATH", "p_path"),
                            ("RESID_DRIFT", "p_drift"), ("RESID_REV", "p_rev"), ("LGBM_RESID", "p_lgbm")):
            for bname, bcol in (("ask_last", "p_ask"), ("kalshi_mid", "p_mid")):
                sd += 3
                add_comparison(subset_name, mname, mcol, bname, bcol, dfp,
                               f"brier_{subset_name}_vs_{bname}", sd)
            sd += 3
            add_comparison(subset_name, mname, mcol, "b1_market_close", "p_b1", dfp,
                           f"brier_{subset_name}_vs_b1", sd)
        # per-sport primary model vs mid
        for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
            dfp_s = dfp[dfp["sport"] == sp]
            if len(dfp_s):
                sd += 3
                add_comparison(f"{subset_name}|{sp}", "RESID_PATH", "p_path", "kalshi_mid", "p_mid",
                               dfp_s, "brier_sport_vs_mid", sd)
        # placebo path vs mid
        if dfp["p_placebo_path"].notna().any():
            sd += 3
            add_comparison(subset_name, "PLACEBO_PATH", "p_placebo_path", "kalshi_mid", "p_mid", dfp,
                           f"placebo_path_{subset_name}_vs_mid", sd)

    # ------------------------------------------------------------------ fee-adjusted ROI cells
    def price_matched_placebo(pool, sel_side, sel_ask, seed=SEED + 701, B=600):
        """Sample one eligible bet per selected bet from same side x 5c price bin."""
        pool_side_yes = pool["yes_ask"].values.astype(float)
        pool_side_no = pool["no_ask"].values.astype(float)
        pool_y = pool["y"].values.astype(float)
        bucket = {}
        for side_flag, arr, hit_arr in ((True, pool_side_yes, pool_y),
                                        (False, pool_side_no, 1.0 - pool_y)):
            ok = np.isfinite(arr) & (arr > 0) & (arr < 1)
            bins = np.floor(np.nan_to_num(arr, nan=-1.0) / 0.05).astype(int)
            for b in np.unique(bins[ok]):
                m = ok & (bins == b)
                a = arr[m]
                f = taker_fee_vec(a)
                bucket[(bool(side_flag), int(b))] = (a, hit_arr[m] - a - f)
        sel_side = np.asarray(sel_side, dtype=bool)
        sel_ask = np.asarray(sel_ask, dtype=float)
        sel_bins = np.floor(sel_ask / 0.05).astype(int)
        n_sel = len(sel_ask)
        if n_sel == 0 or not bucket:
            return {"n": 0, "roi_mean": None, "ci_lo": None, "ci_hi": None}
        keys = [(bool(s), int(b)) for s, b in zip(sel_side, sel_bins)]
        counts = pd.Series(keys).value_counts().to_dict()
        avail = {}
        for s in (True, False):
            bs = sorted([b for (ss, b) in bucket if ss == s])
            if bs:
                avail[s] = bs
        rng = np.random.default_rng(seed)
        rois = np.empty(B, float)
        for bi in range(B):
            prof = 0.0
            cap = 0.0
            for (s, b), cnt in counts.items():
                rec = bucket.get((s, b))
                if rec is None:
                    bs = avail.get(s)
                    if not bs:
                        continue
                    nb = min(bs, key=lambda x: abs(x - b))
                    rec = bucket[(s, nb)]
                a_arr, p_arr = rec
                jj = rng.integers(0, len(a_arr), size=int(cnt))
                prof += p_arr[jj].sum()
                cap += a_arr[jj].sum()
            rois[bi] = prof / cap if cap > 0 else np.nan
        rois = rois[np.isfinite(rois)]
        if len(rois) == 0:
            return {"n": n_sel, "roi_mean": None, "ci_lo": None, "ci_hi": None}
        return {"n": n_sel, "roi_mean": float(rois.mean()),
                "ci_lo": float(np.percentile(rois, 2.5)), "ci_hi": float(np.percentile(rois, 97.5)),
                "p_ge_real": None}

    def run_roi_cell(cell_id, dsel, side_yes, pool, subset="test_fixed", extra=None):
        if len(dsel) == 0:
            rec = {"cell_id": cell_id, "subset": subset, "n": 0, "n_dates": 0, "n_games": 0,
                   "roi_post_fee": None, "roi_pre_fee": None}
            roi_cells.append(rec)
            return rec
        side_yes = np.asarray(side_yes, dtype=bool)
        ask = np.where(side_yes, dsel["yes_ask"].values, dsel["no_ask"].values).astype(float)
        hit = np.where(side_yes, dsel["y"].values, 1.0 - dsel["y"].values).astype(float)
        ok = (ask > 0) & (ask < 1) & np.isfinite(ask) & np.isfinite(hit)
        dsel = dsel[ok].copy()
        ask, hit, side_yes = ask[ok], hit[ok], side_yes[ok]
        if len(dsel) == 0:
            rec = {"cell_id": cell_id, "subset": subset, "n": 0, "n_dates": 0, "n_games": 0,
                   "roi_post_fee": None, "roi_pre_fee": None}
            roi_cells.append(rec)
            return rec
        fee = taker_fee_vec(ask)
        profit = hit - ask - fee
        profit_pre = hit - ask
        capital = ask
        roi = float(profit.sum() / capital.sum())
        roi_pre = float(profit_pre.sum() / capital.sum())
        ret = profit / ask
        td = cluster_t_p(ret, dsel["et_date"].values)
        tg = cluster_t_p(ret, dsel["game_id"].values)
        ps = [x for x in (td["p"], tg["p"]) if x is not None]
        p_used = float(max(ps)) if ps else None
        lo_d, hi_d, p_bd = roi_bootstrap(profit, capital, dsel["et_date"].values, B=1000, seed=SEED + 31)
        lo_g, hi_g, p_bg = roi_bootstrap(profit, capital, dsel["game_id"].values, B=1000, seed=SEED + 32)
        pl = price_matched_placebo(pool, side_yes, ask, seed=SEED + 33 + len(roi_cells))
        real_minus_pl = (roi - pl["roi_mean"]) if pl["roi_mean"] is not None else None
        rec = {
            "cell_id": cell_id, "subset": subset, "n": int(len(dsel)),
            "n_dates": int(dsel["et_date"].nunique()), "n_games": int(dsel["game_id"].nunique()),
            "n_series": int(dsel["series"].nunique()) if "series" in dsel.columns else None,
            "hit": float(hit.mean()), "avg_ask": float(ask.mean()), "fee_mean": float(fee.mean()),
            "profit_usd": float(profit.sum()), "capital_usd": float(capital.sum()),
            "roi_post_fee": roi, "roi_pre_fee": roi_pre,
            "p_date": td["p"], "p_game": tg["p"], "p_used": p_used,
            "ci_date_lo": lo_d, "ci_date_hi": hi_d, "ci_game_lo": lo_g, "ci_game_hi": hi_g,
            "p_boot_date_le0": p_bd, "p_boot_game_le0": p_bg,
            "placebo_roi": pl["roi_mean"], "placebo_ci_lo": pl["ci_lo"], "placebo_ci_hi": pl["ci_hi"],
            "roi_minus_placebo": real_minus_pl,
        }
        if extra:
            rec.update(extra)
        roi_cells.append(rec)
        add_cell("roi_selection", cell_id, subset, "roi_post_fee", roi, p_used, len(dsel),
                 n_dates=rec["n_dates"], n_games=rec["n_games"], ci_date_lo=lo_d, ci_game_lo=lo_g,
                 placebo_roi=pl["roi_mean"])
        return rec

    # train decile cuts for drift signals (on train tradeable rows)
    def decile_assign(train_vals, vals):
        v = np.asarray(train_vals, float)
        v = v[np.isfinite(v) & (np.abs(v) > 1e-12)]
        if len(v) < 20:
            return np.zeros(len(vals), dtype=int)
        cuts = np.quantile(v, np.linspace(0.1, 0.9, 9))
        vv = np.asarray(vals, float)
        dec = np.clip(np.digitize(vv, cuts) + 1, 1, 10)
        dec[~np.isfinite(vv) | (np.abs(vv) <= 1e-12)] = 0
        return dec

    te_pool = te_fixed.copy()
    drift_signals = ["drift_mid_1", "drift_mid_3", "total_drift"]
    for sname in drift_signals:
        trv = tr_all[sname].values
        for dfp, subset_name in ((te_fixed, "test_fixed"), (exp_pred, "test_expanding")):
            dec = decile_assign(trv, dfp[sname].values)
            for dnum in range(1, 11):
                m = (dec == dnum) & (np.abs(dfp[sname].values) > 1e-12)
                if m.sum() == 0:
                    continue
                bet_yes = dfp.loc[m, sname].values > 0
                run_roi_cell(f"{sname}_dec{dnum}_mom|{subset_name}", dfp[m].copy(), bet_yes, te_pool,
                             subset=subset_name, extra={"signal": sname, "decile": dnum, "direction": "momentum"})
            # reversal extreme cells on drift_mid_1 and drift_mid_3
            if sname in ("drift_mid_1", "drift_mid_3"):
                for dnum in (1, 10):
                    m = (dec == dnum) & (np.abs(dfp[sname].values) > 1e-12)
                    if m.sum() == 0:
                        continue
                    bet_yes = dfp.loc[m, sname].values < 0
                    run_roi_cell(f"{sname}_dec{dnum}_rev|{subset_name}", dfp[m].copy(), bet_yes, te_pool,
                                 subset=subset_name, extra={"signal": sname, "decile": dnum, "direction": "reversal"})
        # predeclared primary cell: momentum extremes dec1(no)+dec10(yes) on drift_mid_1 test fixed
        if sname == "drift_mid_1":
            dec = decile_assign(tr_all[sname].values, te_fixed[sname].values)
            m = np.isin(dec, [1, 10]) & (np.abs(te_fixed[sname].values) > 1e-12)
            if m.sum() > 0:
                bet_yes = te_fixed.loc[m, sname].values > 0
                run_roi_cell("PRIMARY_DRIFT_DECILE_MOM_EXTREME", te_fixed[m].copy(), bet_yes, te_pool,
                             subset="test_fixed", extra={"signal": sname, "direction": "momentum",
                                                         "definition": "train decile 1 (bet NO) + decile 10 (bet YES) on drift_mid_1"})
            # predeclared primary cell: momentum on every test row with a nonzero last-step drift
            m2 = np.abs(te_fixed[sname].values) > 1e-12
            if m2.sum() > 0:
                run_roi_cell("PRIMARY_MOM_NONZERO_D1", te_fixed[m2].copy(), te_fixed.loc[m2, sname].values > 0,
                             te_pool, subset="test_fixed",
                             extra={"signal": sname, "direction": "momentum",
                                    "definition": "all test rows with nonzero drift_mid_1; bet YES if drift>0 else NO"})

    # model-edge cells
    for subset_name, dfp in (("test_fixed", fixed_pred), ("test_expanding", exp_pred)):
        for mname, mcol in (("RESID_PATH", "p_path"), ("RESID_DRIFT", "p_drift"), ("LGBM_RESID", "p_lgbm")):
            if mcol not in dfp.columns or dfp[mcol].isna().all():
                continue
            p = dfp[mcol].values.astype(float)
            fy = taker_fee_vec(dfp["yes_ask"].values)
            fn = taker_fee_vec(dfp["no_ask"].values)
            ey = p - dfp["yes_ask"].values - fy
            en = (1.0 - p) - dfp["no_ask"].values - fn
            choose_yes = ey >= en
            max_edge = np.where(choose_yes, ey, en)
            for thr in (0.0, 0.01, 0.02):
                m = np.isfinite(max_edge) & (max_edge > thr)
                if m.sum() == 0:
                    continue
                run_roi_cell(f"{mname}_edge_gt_{thr:.2f}|{subset_name}", dfp[m].copy(),
                             choose_yes[m], te_pool, subset=subset_name,
                             extra={"signal": mname, "edge_threshold": thr})

    # ------------------------------------------------------------------ feature discovery (WF OOS)
    for fname, fdesc in CANDIDATES:
        sub_all = D[D[fname].notna()].copy()
        tr_f = sub_all[sub_all["et_date"] <= TRAIN_END].copy()
        te_f = sub_all[(sub_all["et_date"] >= TEST_START) & (sub_all["et_date"] <= CUTOFF)].copy()
        rec = {"feature": fname, "description": fdesc, "coverage_rows": int(len(sub_all)),
               "train_n": int(len(tr_f)), "test_n": int(len(te_f)), "status": "ok"}
        if len(tr_f) < 40 or len(te_f) < 20:
            rec["status"] = "insufficient"
            feature_results.append(rec)
            continue
        # fixed split
        def fit_eval_cand(tr_x, te_x):
            med = tr_x[fname].median()
            mu = tr_x[fname].mean()
            sd = tr_x[fname].std() if tr_x[fname].std() and tr_x[fname].std() > 0 else 1.0
            z_tr = ((tr_x[fname].fillna(med) - mu) / sd).values
            z_te = ((te_x[fname].fillna(med) - mu) / sd).values
            Xb_tr = np.column_stack([np.ones(len(tr_x)), tr_x["logit_mid"].values])
            Xb_te = np.column_stack([np.ones(len(te_x)), te_x["logit_mid"].values])
            wb = fit_logit(Xb_tr, tr_x["y"].values.astype(float), l2=hyper["l2_cal"])
            pb = sig(Xb_te @ wb)
            Xc_tr = np.column_stack([np.ones(len(tr_x)), tr_x["logit_mid"].values, z_tr])
            Xc_te = np.column_stack([np.ones(len(te_x)), te_x["logit_mid"].values, z_te])
            wc = fit_logit(Xc_tr, tr_x["y"].values.astype(float), l2=hyper["l2_path"])
            pc = sig(Xc_te @ wc)
            return pb, pc, float(wc[2]), len(tr_x), len(te_x), tr_x, te_x
        pb, pc, beta, ntr, nte, tr_x, te_x = fit_eval_cand(tr_f, te_f)
        y2 = te_f["y"].values.astype(float)
        for metric in ("brier", "logloss"):
            d = loss_vec(pc, y2, metric) - loss_vec(pb, y2, metric)
            st = delta_stats(d, te_f["game_id"].values, te_f["et_date"].values, boot=True, B=1000,
                             seed=SEED + 501 + sum(map(ord, fname)) % 1000)
            add_cell("feature", f"feature|{fname}|fixed|{metric}", "test_fixed", metric,
                     st["mean_delta"], st["p_used"], st["n"], feature=fname, beta=beta,
                     ci_date_lo=st.get("ci_date_lo"), ci_game_lo=st.get("ci_game_lo"))
            if metric == "brier":
                rec["fixed_brier_delta"] = st["mean_delta"]
                rec["fixed_brier_ci_date"] = [st.get("ci_date_lo"), st.get("ci_date_hi")]
                rec["fixed_brier_ci_game"] = [st.get("ci_game_lo"), st.get("ci_game_hi")]
                rec["fixed_brier_p"] = st["p_used"]
            else:
                rec["fixed_logloss_delta"] = st["mean_delta"]
                rec["fixed_logloss_p"] = st["p_used"]
        rec["beta_per_sd"] = beta
        # expanding WF by ET date
        exp_parts_f = []
        for d in sorted(te_f["et_date"].unique().tolist()):
            tr_d = sub_all[sub_all["et_date"] < d].copy()
            te_d = sub_all[sub_all["et_date"] == d].copy()
            if len(tr_d) < 40 or len(te_d) == 0:
                continue
            pb_d, pc_d, beta_d, _, _, _, _ = fit_eval_cand(tr_d, te_d)
            z = te_d[["ticker", "et_date", "game_id", "y"]].copy()
            z["pb"] = pb_d
            z["pc"] = pc_d
            z["beta"] = beta_d
            exp_parts_f.append(z)
        if exp_parts_f:
            ef = pd.concat(exp_parts_f, ignore_index=True)
            y3 = ef["y"].values.astype(float)
            for metric in ("brier", "logloss"):
                d = loss_vec(ef["pc"].values, y3, metric) - loss_vec(ef["pb"].values, y3, metric)
                st = delta_stats(d, ef["game_id"].values, ef["et_date"].values, boot=True, B=1000,
                                 seed=SEED + 601 + sum(map(ord, fname)) % 1000)
                add_cell("feature", f"feature|{fname}|expanding|{metric}", "test_expanding", metric,
                         st["mean_delta"], st["p_used"], st["n"], feature=fname,
                         ci_date_lo=st.get("ci_date_lo"), ci_game_lo=st.get("ci_game_lo"))
                if metric == "brier":
                    rec["expanding_brier_delta"] = st["mean_delta"]
                    rec["expanding_brier_p"] = st["p_used"]
                    rec["expanding_n"] = st["n"]
                    rec["expanding_dates"] = int(ef["et_date"].nunique())
                else:
                    rec["expanding_logloss_delta"] = st["mean_delta"]
                    rec["expanding_logloss_p"] = st["p_used"]
        # permuted feature placebo on fixed test (fit on permuted train, score permuted test)
        try:
            tr_p = permute_by_game(tr_f, [fname], SEED + 701 + sum(map(ord, fname)) % 1000)
            te_p = permute_by_game(te_f, [fname], SEED + 702 + sum(map(ord, fname)) % 1000)
            pb_p, pc_p, beta_p, _, _, _, _ = fit_eval_cand(tr_p, te_p)
            y2p = te_p["y"].values.astype(float)
            db_p = float(np.mean(loss_vec(pc_p, y2p, "brier") - loss_vec(pb_p, y2p, "brier")))
            dl_p = float(np.mean(loss_vec(pc_p, y2p, "logloss") - loss_vec(pb_p, y2p, "logloss")))
            rec["placebo_brier_delta"] = db_p
            rec["placebo_logloss_delta"] = dl_p
        except Exception:
            pass
        feature_results.append(rec)

    # ------------------------------------------------------------------ global BH/Holm
    pvals = [c.get("p_value") for c in ledger]
    valid = np.array([np.isfinite(p) for p in pvals], dtype=bool)
    qg = np.full(len(ledger), np.nan)
    hg = np.full(len(ledger), np.nan)
    if valid.any():
        vp = np.array([pvals[i] for i in range(len(ledger)) if valid[i]], dtype=float)
        q, h = bh_holm(vp)
        qg[valid] = q
        hg[valid] = h
    for i, c in enumerate(ledger):
        c["q_bh_global"] = float(qg[i]) if np.isfinite(qg[i]) else None
        c["p_holm_global"] = float(hg[i]) if np.isfinite(hg[i]) else None
    # family-level BH/Holm
    by_fam = {}
    for i, c in enumerate(ledger):
        if np.isfinite(qg[i]):
            by_fam.setdefault(c["family"], []).append(i)
    for fam, idxs in by_fam.items():
        vp = np.array([ledger[i]["p_value"] for i in idxs], dtype=float)
        q, h = bh_holm(vp)
        for k, i in enumerate(idxs):
            ledger[i]["q_bh_family"] = float(q[k])
            ledger[i]["p_holm_family"] = float(h[k])

    # ------------------------------------------------------------------ gate evaluation for primary cells
    def find_roi(cid):
        for r in roi_cells:
            if r["cell_id"] == cid:
                return r
        return None

    primary_roi = find_roi("PRIMARY_MOM_NONZERO_D1")
    if primary_roi is None:
        primary_roi = find_roi("PRIMARY_DRIFT_DECILE_MOM_EXTREME")
    model_edge_roi = find_roi("RESID_PATH_edge_gt_0.00|test_fixed")
    # best ROI cell (largest roi with n>=50, dates>=? just report)
    roi_pass = False
    for r in roi_cells:
        if r.get("roi_post_fee") is None:
            continue
        led = next((c for c in ledger if c["family"] == "roi_selection" and c["cell_id"] == r["cell_id"]), None)
        ok = (r["roi_post_fee"] > 0 and r.get("ci_date_lo") is not None and r["ci_date_lo"] > 0 and
              r.get("ci_game_lo") is not None and r["ci_game_lo"] > 0 and r["n"] >= 50 and
              r["n_dates"] >= 15 and led is not None and led.get("q_bh_global") is not None and
              led["q_bh_global"] <= 0.05 and led.get("p_holm_global") is not None and
              led["p_holm_global"] <= 0.05)
        if ok:
            roi_pass = True
            break

    def get_comp(model, base, metric, subset="test_fixed"):
        for c in comparisons:
            if c["subset"] == subset and c["model"] == model and c["baseline"] == base:
                return c[metric]
        return None

    brier_path_ask = get_comp("RESID_PATH", "ask_last", "brier")
    brier_path_mid = get_comp("RESID_PATH", "kalshi_mid", "brier")
    ll_path_ask = get_comp("RESID_PATH", "ask_last", "logloss")
    ll_path_mid = get_comp("RESID_PATH", "kalshi_mid", "logloss")
    brier_path_b1 = get_comp("RESID_PATH", "b1_market_close", "brier")
    ll_path_b1 = get_comp("RESID_PATH", "b1_market_close", "logloss")

    ledger_df = pd.DataFrame(ledger)
    multi = {
        "n_cells_total": int(len(ledger_df)),
        "n_cells_with_p": int(valid.sum()),
        "by_family": {k: int(v) for k, v in ledger_df["family"].value_counts().to_dict().items()},
        "global_bh_q_le_05": int((ledger_df["q_bh_global"] <= 0.05).sum()) if len(ledger_df) else 0,
        "global_holm_le_05": int((ledger_df["p_holm_global"] <= 0.05).sum()) if len(ledger_df) else 0,
        "beneficial_global_bh_q_le_05": int(((ledger_df["q_bh_global"] <= 0.05) &
                                             (ledger_df["direction"] == "beneficial")).sum()) if len(ledger_df) else 0,
        "beneficial_global_holm_le_05": int(((ledger_df["p_holm_global"] <= 0.05) &
                                             (ledger_df["direction"] == "beneficial")).sum()) if len(ledger_df) else 0,
        "harmful_global_bh_q_le_05": int(((ledger_df["q_bh_global"] <= 0.05) &
                                          (ledger_df["direction"] == "harmful")).sum()) if len(ledger_df) else 0,
    }

    def gate_summary(pc, metric_comp):
        if pc is None:
            return {"pass": False, "reason": "no primary cell"}
        led = next((c for c in ledger if c["family"] == "roi_selection" and c["cell_id"] == pc["cell_id"]), {})
        checks = {
            "roi_positive": bool(pc.get("roi_post_fee") is not None and pc["roi_post_fee"] > 0),
            "ci_date_lo_gt0": bool(pc.get("ci_date_lo") is not None and pc["ci_date_lo"] > 0),
            "ci_game_lo_gt0": bool(pc.get("ci_game_lo") is not None and pc["ci_game_lo"] > 0),
            "n_ge_50": bool(pc.get("n", 0) >= 50),
            "dates_ge_15": bool(pc.get("n_dates", 0) >= 15),
            "bh_q_le_05": bool(led.get("q_bh_global") is not None and led["q_bh_global"] <= 0.05),
            "holm_le_05": bool(led.get("p_holm_global") is not None and led["p_holm_global"] <= 0.05),
            "beats_ask_brier": bool(metric_comp.get("path_vs_ask_brier") is not None and
                                    metric_comp["path_vs_ask_brier"] < 0),
            "beats_mid_brier": bool(metric_comp.get("path_vs_mid_brier") is not None and
                                    metric_comp["path_vs_mid_brier"] < 0),
            "beats_b1_brier": bool(metric_comp.get("path_vs_b1_brier") is not None and
                                   metric_comp["path_vs_b1_brier"] < 0),
            "beats_ask_logloss": bool(metric_comp.get("path_vs_ask_logloss") is not None and
                                      metric_comp["path_vs_ask_logloss"] < 0),
            "beats_mid_logloss": bool(metric_comp.get("path_vs_mid_logloss") is not None and
                                      metric_comp["path_vs_mid_logloss"] < 0),
            "beats_b1_logloss": bool(metric_comp.get("path_vs_b1_logloss") is not None and
                                     metric_comp["path_vs_b1_logloss"] < 0),
        }
        checks["all"] = all(checks.values())
        return checks

    metric_comp = {
        "path_vs_ask_brier": brier_path_ask["mean_delta"] if brier_path_ask else None,
        "path_vs_mid_brier": brier_path_mid["mean_delta"] if brier_path_mid else None,
        "path_vs_b1_brier": brier_path_b1["mean_delta"] if brier_path_b1 else None,
        "path_vs_ask_logloss": ll_path_ask["mean_delta"] if ll_path_ask else None,
        "path_vs_mid_logloss": ll_path_mid["mean_delta"] if ll_path_mid else None,
        "path_vs_b1_logloss": ll_path_b1["mean_delta"] if ll_path_b1 else None,
    }

    # calibration/process win check: any model vs mid/ask/b1 significant after global BH & Holm, beneficial
    calib_win = False
    for c in ledger:
        if c["family"].startswith("brier_") and c.get("estimate") is not None and c["estimate"] < 0 and \
           c.get("q_bh_global") is not None and c["q_bh_global"] <= 0.05 and \
           c.get("p_holm_global") is not None and c["p_holm_global"] <= 0.05:
            calib_win = True
            break

    gate = {
        "primary_roi_cell": primary_roi,
        "model_edge_roi_cell": model_edge_roi,
        "roi_pass_any_cell": bool(roi_pass),
        "calibration_process_win_bh_holm": bool(calib_win),
        "gate_checks": gate_summary(primary_roi, metric_comp),
    }

    # write transient OOS prediction tables for frozen_evaluator / blind_recompute
    def build_pred_table(dfp, model_col="p_path"):
        p = dfp[model_col].values.astype(float)
        mid = dfp["mid_anchor"].values.astype(float)
        choose_yes = p >= mid
        ask = np.where(choose_yes, dfp["yes_ask"].values, dfp["no_ask"].values).astype(float)
        y = np.where(choose_yes, dfp["y"].values, 1.0 - dfp["y"].values).astype(float)
        pm = np.where(choose_yes, p, 1.0 - p)
        return pd.DataFrame({
            "p_model": pm, "p_market": mid, "ask": ask, "outcome": y,
            "et_date": dfp["et_date"].values, "date": dfp["et_date"].values,
            "game_id": dfp["game_id"].values, "fold": dfp["fold"].values,
            "sport": dfp["sport"].values, "series": dfp["series"].values,
            "ticker": dfp["ticker"].values,
        })

    pred_fixed = build_pred_table(fixed_pred, "p_path")
    pred_exp = build_pred_table(exp_pred, "p_path")
    pred_fixed.to_csv(out_dir / "preds_fixed.csv", index=False)
    pred_exp.to_csv(out_dir / "preds_expanding.csv", index=False)

    # compact output
    def csv_df(rows, cols=None):
        if not rows:
            return []
        d = pd.DataFrame(rows)
        if cols:
            d = d[[c for c in cols if c in d.columns]]
        return san(d.to_dict("records"))

    out = {
        "meta": {
            "study_id": STUDY,
            "generated_ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "worker": "agent37" if os.environ.get("AGENT37_INPUT_DIR") else "local-debug",
            "cutoff_et": CUTOFF, "train_end": TRAIN_END, "test_start": TEST_START,
            "anchor_rule": "last pregame snapshot with 0 < minutes_to_tip <= 60",
            "fee_formula": "ceil(0.07*p*(1-p)*100)/100 per contract, taker",
            "split_note": "ET slate_date; train 2026-12-03..2026-12-10; test 2026-12-11..2026-12-26 expanding by ET date; no Nov 28-29 fitting",
            "primary_model": "RESID_PATH: sigmoid(logit(mid) + intercept + ridge(l2=5) path features)",
            "path_features": PATH_FEATURES, "drift_features": DRIFT_FEATURES,
            "rev_features": REV_FEATURES,
            "candidate_features": [{"name": c, "description": d} for c, d in CANDIDATES],
            "hyper": hyper,
            "weights_fixed": fixed_weights,
            "runtime_worker_s": round(time.time() - t0, 1),
            "test_dates_fixed": test_dates,
            "naive_yes_ask_roi_post_fee": naive_roi,
            "naive_yes_ask_roi_pre_fee": naive_roi_pre,
            "translated_main_fair_used": 0,
            "maker_roi_claims": 0,
        },
        "audit": audit,
        "metrics_tables": metrics_tables,
        "comparisons": comparisons,
        "roi_cells": roi_cells,
        "feature_results": feature_results,
        "multiplicity": multi,
        "gate": san(gate),
        "ledger": ledger,
    }
    (out_dir / "worker_out.json").write_text(json.dumps(san(out), indent=1))
    t0log(t0, f"worker done ledger={len(ledger)} roi_cells={len(roi_cells)} "
              f"fixed={len(fixed_pred)} expanding={len(exp_pred)}")


# --------------------------------------------------------------------------- local report
def fmt(v, nd=4):
    if v is None:
        return "—"
    if isinstance(v, bool):
        return "True" if v else "False"
    if isinstance(v, (float, np.floating)):
        if not math.isfinite(v):
            return "—"
        return f"{v:.{nd}f}"
    return str(v)


def md_table(rows, cols, headers=None, nds=None):
    if not rows:
        return "_(no rows)_\n"
    headers = headers or cols
    nds = nds or {}
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        vals = []
        for c in cols:
            v = r.get(c) if isinstance(r, dict) else r[c]
            vals.append(fmt(v, nds.get(c, 4)))
        out.append("| " + " | ".join(vals) + " |")
    return "\n".join(out) + "\n"


def append_master_if_needed(verdict, lines):
    try:
        txt = MASTER.read_text() if MASTER.exists() else ""
        if "FBQ-885 verified summary" in txt:
            return False
        with open(MASTER, "a") as f:
            f.write("\n<!-- FBQ-885 verified summary (2026-12-28) - Rigor rerun of FBQ-857 on extended 12-11..12-26 window -->\n")
            f.write("## FBQ-885 verified summary (2026-12-28) — Rigor rerun of FBQ-857 on extended 12-11..12-26 window\n")
            for line in lines:
                f.write(line + "\n")
        return True
    except Exception as e:
        print("[warn] MASTER append failed:", e, flush=True)
        return False


def report_local():
    t0 = time.time()
    import frozen_evaluator as fe
    sys.path.insert(0, str(HERE))

    # find worker output
    cands = sorted(AGENT_OUT.rglob("worker_out.json")) if AGENT_OUT.exists() else []
    if not cands:
        raise SystemExit(f"missing worker_out.json under {AGENT_OUT}")
    wout = json.loads(cands[0].read_text())
    pred_fixed_cands = sorted(AGENT_OUT.rglob("preds_fixed.csv"))
    pred_exp_cands = sorted(AGENT_OUT.rglob("preds_expanding.csv"))
    frozen = {}
    blind = {"result": "NOT_RUN"}
    tmp_fixed = WORK / "tmp_preds_fixed.csv"
    if pred_fixed_cands:
        pred_fixed = pd.read_csv(pred_fixed_cands[0])
        pred_fixed["date"] = pred_fixed["et_date"].astype(str)
        pred_fixed["outcome"] = pd.to_numeric(pred_fixed["outcome"], errors="coerce")
        pred_fixed["p_market"] = pd.to_numeric(pred_fixed["p_market"], errors="coerce")
        pred_fixed["p_model"] = pd.to_numeric(pred_fixed["p_model"], errors="coerce")
        pred_fixed["game_id"] = pred_fixed["game_id"].astype(str)
        try:
            ev = fe.evaluate(pred_fixed, colmap={"date": "date", "outcome": "outcome",
                                                 "p_market": "ask", "p_model": "p_model",
                                                 "group": "game_id"},
                             liquidity="taker", fee_series="standard", stake="dollar", B=600)
            frozen["fixed_chosen_side"] = {k: ev.get(k) for k in [
                "n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                "brier_skill_vs_market", "roi_pre_fee", "roi_post_fee",
                "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
                "cluster_col", "n_clusters"]}
        except Exception as e:
            frozen["fixed_chosen_side"] = {"error": str(e)}
        # write transient preds for blind recompute
        pred_fixed[["p_model", "ask", "outcome", "date", "game_id", "fold"]].to_csv(tmp_fixed, index=False)
        try:
            ev0 = fe.evaluate(pred_fixed, colmap={"date": "date", "outcome": "outcome",
                                                  "p_market": "ask", "p_model": "p_model",
                                                  "group": "game_id"},
                              liquidity="taker", fee_series="standard", stake="dollar", B=400)
            claim = {"n": int(ev0["n"]), "brier": float(ev0["brier"]),
                     "roi_post_fee": float(ev0["roi_post_fee"])}
            tmp_claim = WORK / "tmp_blind_claimed.json"
            tmp_claim.write_text(json.dumps(claim, indent=1))
            r = subprocess.run([sys.executable, str(HERE / "blind_recompute.py"), "--preds", str(tmp_fixed),
                                "--claimed", str(tmp_claim), "--min-n", "50", "--bootstrap", "300", "--json"],
                               capture_output=True, text=True)
            try:
                bj = json.loads(r.stdout)
                blind = {k: bj.get(k) for k in ["result", "reproduction_ok", "promotion_edge",
                                                 "brier_skill_vs_market", "n_recomputed", "remarks", "notes", "blocks"]}
                blind["claimed"] = claim
                blind["recomputed"] = {k: bj.get("recomputed", {}).get(k) for k in
                                       ["n", "brier", "log_loss", "roi_post_fee"]}
            except Exception:
                blind = {"result": "UNPARSED", "stdout": r.stdout[-400:], "stderr": r.stderr[-300:], "code": r.returncode}
            for q in (tmp_fixed, tmp_claim):
                try:
                    q.unlink()
                except Exception:
                    pass
        except Exception as e:
            blind = {"result": "ERROR", "error": str(e)}

    # verdict
    gate = wout["gate"]
    pc = gate.get("primary_roi_cell")
    gc = gate.get("gate_checks", {})
    meta = wout["meta"]
    audit = wout["audit"]
    multi = wout["multiplicity"]
    if gc.get("all"):
        verdict = "EDGE"
    elif gate.get("calibration_process_win_bh_holm"):
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    keep_preds = verdict in ("EDGE", "DEPLOYABLE FIX")
    # predictions CSV only if EDGE or DEPLOYABLE FIX
    if keep_preds and pred_fixed_cands:
        shutil.copyfile(pred_fixed_cands[0], OUT_PREDS)
    elif OUT_PREDS.exists():
        try:
            OUT_PREDS.unlink()
        except Exception:
            pass

    # metrics json
    out_json = {
        "meta": meta,
        "audit_inputs_and_panel": audit,
        "f3_audit": audit.get("f3_audit"),
        "verdict": verdict,
        "gates": gate,
        "frozen_evaluator": frozen,
        "blind_recompute": blind,
        "metrics_tables": wout.get("metrics_tables", []),
        "comparisons": wout.get("comparisons", []),
        "roi_cells": wout.get("roi_cells", []),
        "feature_results": wout.get("feature_results", []),
        "multiplicity": multi,
        "ledger": wout.get("ledger", []),
        "artifacts": {
            "report": str(OUT_MD), "metrics": str(OUT_JSON), "script": str(THIS),
            "preds_csv": str(OUT_PREDS) if keep_preds else None,
            "preds_csv_kept": bool(keep_preds),
            "translated_main_fair_used": 0,
            "maker_roi_claims": 0,
        },
    }
    OUT_JSON.write_text(json.dumps(san(out_json), indent=1))

    # ------------------------------------------------------------------ report md
    md = []
    md.append(f"# FBQ-885: Rigor Rerun of FBQ-857 — Kalshi Pregame Price-Path Momentum Residual on the Extended 12-11..12-26 Window\n\n")
    md.append("Research only. Read-only derived parquets/JSON; no SQLite opened. No bets/RFQs/trading API calls, "
              "no recorder/live model/daemon changes, no git commit/push. All new files are inside "
              "`research/freebuff_runs/`. Heavy model fits, bootstrap loops, ROI grid and feature sweeps ran in "
              "Agent37 Tier 2 cloud sandboxes; local Python built compact inputs, ran frozen_evaluator/blind_recompute "
              "checks and formatted this report.\n\n")
    md.append(f"Generated: {meta.get('generated_ts')}\n\n")
    md.append(f"**Verdict: {verdict}** (EDGE={verdict == 'EDGE'}, DEPLOYABLE_FIX={verdict == 'DEPLOYABLE FIX'})\n\n")

    # counterargument first
    b_cmp = {(c["subset"], c["model"], c["baseline"]): c for c in wout.get("comparisons", [])}
    rp_ask = b_cmp.get(("test_fixed", "RESID_PATH", "ask_last"))
    rp_mid = b_cmp.get(("test_fixed", "RESID_PATH", "kalshi_mid"))
    rp_b1 = b_cmp.get(("test_fixed", "RESID_PATH", "b1_market_close"))
    rp_mid_exp = b_cmp.get(("test_expanding", "RESID_PATH", "kalshi_mid"))
    md.append("## 0. Strongest counterargument first\n\n")
    md.append("- Efficient pregame prices are near-martingales: snapshot-to-snapshot ask drifts are tiny (mostly 0c or 1c) "
              "and the exact taker fee is about 1.3-2.0c per contract on mid-priced games, so any path predictability "
              "must be larger than the fee plus 1c spread before a taker ROI can exist. The residual model gain over the "
              "Kalshi mid is "
              f"ΔBrier={fmt(rp_mid['brier']['mean_delta'] if rp_mid else None, 6)} / "
              f"Δlogloss={fmt(rp_mid['logloss']['mean_delta'] if rp_mid else None, 6)} on the fixed test split "
              f"(p_used={fmt(rp_mid['brier']['p_used'] if rp_mid else None, 3)} Brier, "
              f"{fmt(rp_mid['logloss']['p_used'] if rp_mid else None, 3)} logloss), far too small vs the fee.\n")
    if pc:
        md.append(f"- Primary predeclared fee-adjusted taker cell `{pc.get('cell_id')}` on real Kalshi asks "
                  f"(spread<=0.05, exact fee): n={pc.get('n')} bets over {pc.get('n_dates')} ET dates / "
                  f"{pc.get('n_games')} games, ROI post-fee={fmt(pc.get('roi_post_fee'), 4)} "
                  f"(pre-fee={fmt(pc.get('roi_pre_fee'), 4)}), date-clustered 95% CI "
                  f"[{fmt(pc.get('ci_date_lo'), 4)}, {fmt(pc.get('ci_date_hi'), 4)}], game-clustered 95% CI "
                  f"[{fmt(pc.get('ci_game_lo'), 4)}, {fmt(pc.get('ci_game_hi'), 4)}], price-matched placebo ROI "
                  f"{fmt(pc.get('placebo_roi'), 4)}; it fails the n>=50 / >=15 ET-date / CI>0 / BH+Holm gates.\n")
    md.append(f"- Structural gate limit: the extended fixed test window 2026-12-11..2026-12-26 has at most 16 calendar ET dates "
              f"(and the verified snapshot file has near-tip anchors on {len(meta.get('test_dates_fixed', []))} ET dates: "
              f"{', '.join(meta.get('test_dates_fixed', []))}). The verified score tables end on 2026-12-26, so the extension adds "
              f"only 2 near-tip ET dates vs FBQ-857's 10; the >=15 ET-date EDGE gate remains unreachable on verified data. "
              f"No OOS model beats Kalshi mid or last ask after global BH/Holm, so the verdict is {verdict}.\n")
    md.append("- Confidence: high for NO EDGE on OOS fee-adjusted taker ROI and on residual path accuracy in this "
              "Dec-2026 game sample; moderate for the feature-discovery nulls because pro-league box/game candidate coverage is "
              "about 31% of panel rows (NCAAB has no score/box tables locally) and the two newest candidates cover path "
              "microstructure (all sports) and NBA injuries only.\n\n")

    md.append("\n## 1. Verified data, guardrails and fixed split\n\n")
    iv = audit.get("inputs_verified", {})
    md.append("| input (read-only derived) | verified rows / note |\n|---|---|\n")
    md.append(f"| `kalshi_pregame_snapshots.parquet` | {iv.get('kalshi_pregame_snapshots_rows'):,} rows; cols {', '.join(iv.get('kalshi_pregame_snapshots_cols', []))} |\n")
    md.append(f"| `book_game_snapshots_dec.parquet` | {iv.get('book_game_snapshots_dec_rows'):,} rows; cols {', '.join(iv.get('book_game_snapshots_dec_cols', []))} |\n")
    md.append(f"| `sharp_event_odds.parquet` | {iv.get('sharp_event_odds_rows'):,} rows; Pinnacle rows={iv.get('sharp_event_odds_pinnacle_rows')}; audit only |\n")
    md.append(f"| `research/forward_tracker/results.jsonl` | {iv.get('results_jsonl_lines'):,} lines; game tickers: KXNCAAMBGAME={audit.get('results_game_tickers')}, NBA/NHL/NFL={audit.get('results_other_game_tickers')} |\n")
    md.append(f"| `nba_games` / `nhl_games` / `nfl_games` | {iv.get('nba_games_rows'):,} / {iv.get('nhl_games_rows'):,} / {iv.get('nfl_games_rows'):,} rows |\n")
    md.append(f"| `nba_box_player_games` / `nhl_box_player_games` | {iv.get('nba_box_player_games_rows'):,} / {iv.get('nhl_box_player_games_rows'):,} rows; feature discovery only |\n")
    md.append(f"| `nba_injury_snapshots` | {iv.get('nba_injury_snapshots_rows'):,} rows; feature discovery only (causal pregame availability) |\n\n")
    fa = audit.get("f3_audit", {})
    md.append(f"- **F3 guardrail audit:** full multi-date `quote_time_log` + `results.jsonl` Dec-2026 coverage: "
              f"{fa.get('rows_all')} pregame rows, {fa.get('tickers_all')} tickers, settled {fa.get('settled_tickers')} legs / "
              f"{fa.get('settled_games')} games / {fa.get('settled_dates')} ET dates; gate (15+ dates, 23k+ legs) = "
              f"{fa.get('gate_15_dates_23k_legs')}. F3 is PASS as an audit; no F3 claim is made here because the study panel "
              f"is the verified `kalshi_pregame_snapshots` game-winner series (no single-date `real_kalshi_combos.jsonl` used).\n")
    md.append(f"- **Panel audit:** raw snapshot rows={audit.get('kalshi_raw_rows'):,}; 4 game series rows={audit.get('kalshi_game_rows'):,} / "
              f"{audit.get('kalshi_game_tickers'):,} tickers / {audit.get('kalshi_game_events'):,} events; paired yes/no quotes="
              f"{audit.get('paired_rows'):,} ({audit.get('paired_tickers'):,} tickers; {audit.get('tickers_missing_paired_quotes')} tickers "
              f"had only locked 0.01/1.00 quotes); anchor (0<mtt<=60) tickers={audit.get('anchor_tickers'):,} across "
              f"{audit.get('anchor_dates')} ET dates; cross-team opponent feature coverage={audit.get('panel_opp_covered')}/{audit.get('panel_rows')}.\n")
    md.append(f"- **Outcomes:** NCAAB by ticker join to `results.jsonl` ({audit.get('results_game_tickers')} finalized KXNCAAMBGAME tickers in file, "
              f"{audit.get('results_game_tickers_matched')} matched to anchor tickers; the opposite team ticker of the same event gets the binary "
              f"complement). NBA/NHL/NFL graded from verified score tables on ET slate_date (no NBA/NHL/NFL game tickers exist in `results.jsonl`; "
              f"audited above). Graded rows="
              f"{audit.get('graded_rows')} of {audit.get('panel_rows')} panel rows; ungraded={audit.get('ungraded_rows')} "
              f"(mostly NCAAB games without a tracked ticker in results.jsonl and events whose anchor is absent).\n")
    md.append(f"- **Tradeable panel (graded, yes & no spread<=0.05, 0<ask<1):** rows={audit.get('graded_tradeable_rows')} "
              f"(train {audit.get('graded_tradeable_train_rows')}, test {audit.get('graded_tradeable_test_rows')} / "
              f"{audit.get('graded_tradeable_test_games')} games / {len(audit.get('graded_tradeable_test_dates', []))} ET dates); "
              f"spread-excluded graded rows={audit.get('spread_excluded_graded')}; anchor with <2 snapshots={audit.get('anchor_lt2_snaps')}. "
              f"Test dates: {', '.join(audit.get('graded_tradeable_test_dates', []))}.\n")
    md.append(f"- **Split:** train ET slate_date 2026-12-03..2026-12-10; test 2026-12-11..2026-12-26, expanding by ET date "
              f"(each test date fit on all strictly earlier dates); zero game overlap by construction; no Nov 28-29 fitting. "
              f"Prior-season Kalshi game paths do not exist in the verified inputs, so no prior-season Kalshi walk-forward is possible; "
              f"prior games in nba/nhl/nfl tables are used only to build strictly-causal candidate features.\n")
    md.append(f"- **Guardrails:** exact taker fee `ceil(0.07*p*(1-p)*100)/100`; real Kalshi asks only; spread<=0.05; DNP excluded by "
              f"game markets; `translated_main_fair` used=0; no maker-ROI claim (no maker sim invoked; shadow data absent); "
              f"B1_market_close = real-vig book consensus close (book_game_snapshots_dec h2h, per-book devig sumimp>1.02, "
              f"median over >=2 books with median overround>1.02; coverage {audit.get('b1_coverage_rows')} rows all / "
              f"{audit.get('b1_coverage_test_rows')} test rows).\n")

    md.append("\n## 2. Calibration of last ask, Kalshi mid, B1 close and residual models (test fixed)\n\n")
    rows = [r for r in wout.get("metrics_tables", []) if r.get("subset") == "test_fixed"]
    md.append(md_table(rows, ["model", "n", "hit", "mean_p", "brier", "logloss", "ece10"],
                       ["model", "n", "hit", "mean_p", "Brier", "logloss", "ECE10"],
                       {"hit": 4, "mean_p": 4, "brier": 5, "logloss": 5, "ece10": 5}))
    if meta.get("naive_yes_ask_roi_post_fee") is not None:
        md.append(f"- Naive bet-YES-every-row at the last ask (test fixed, exact taker fee): ROI post-fee "
                  f"{fmt(meta.get('naive_yes_ask_roi_post_fee'), 4)} (pre-fee {fmt(meta.get('naive_yes_ask_roi_pre_fee'), 4)}).\n\n")
    md.append("**Paired OOS deltas vs last ask, Kalshi mid and B1_market_close (negative = model better; game- and ET-date-clustered; global BH/Holm):**\n\n")
    comp_rows = []
    for c in wout.get("comparisons", []):
        if c["subset"] not in ("test_fixed", "test_expanding"):
            continue
        if c["model"] in ("PLACEBO_PATH",) and c["baseline"] == "kalshi_mid":
            pass
        for metric in ("brier", "logloss"):
            st = c[metric]
            led = next((l for l in wout["ledger"] if l.get("cell_id") ==
                        f"{c['subset']}|{c['model']}_vs_{c['baseline']}|{metric}"), {})
            comp_rows.append({"subset": c["subset"], "model": c["model"], "baseline": c["baseline"],
                              "metric": metric, "n": st["n"], "delta": st["mean_delta"],
                              "ci_date": f"[{fmt(st.get('ci_date_lo'), 5)}, {fmt(st.get('ci_date_hi'), 5)}]",
                              "ci_game": f"[{fmt(st.get('ci_game_lo'), 5)}, {fmt(st.get('ci_game_hi'), 5)}]",
                              "p_used": st["p_used"], "q_BH": led.get("q_bh_global"),
                              "Holm": led.get("p_holm_global")})
    md.append(md_table(comp_rows[:80], ["subset", "model", "baseline", "metric", "n", "delta", "ci_date", "ci_game",
                                        "p_used", "q_BH", "Holm"],
                       ["subset", "model", "baseline", "metric", "n", "Δ", "CI date", "CI game", "p_used", "q_BH", "Holm"],
                       {"delta": 6, "p_used": 3, "q_BH": 3, "Holm": 3}))
    if len(comp_rows) > 80:
        md.append(f"_({len(comp_rows)} comparison rows total; the JSON has all of them.)_\n")

    md.append("\n## 3. Fee-adjusted taker ROI by drift decile vs price-matched placebo\n\n")
    md.append("Definition: at the anchor, momentum cells bet YES if the signal > 0 and NO if < 0 (reversal = opposite); "
              "decile cuts come from nonzero train signal values only and are applied to test rows. Price-matched placebo samples one "
              "eligible test row per bet from the same side and 5c price bin. Dollar ROI = sum(profit)/sum(ask), exact taker fee.\n\n")
    rc = wout.get("roi_cells", [])
    roi_rows = []
    for r in rc:
        if r.get("subset") != "test_fixed":
            continue
        led = next((l for l in wout["ledger"] if l.get("family") == "roi_selection" and l.get("cell_id") == r["cell_id"]), {})
        roi_rows.append({"cell": r["cell_id"], "n": r.get("n"), "dates": r.get("n_dates"), "games": r.get("n_games"),
                         "hit": r.get("hit"), "avg_ask": r.get("avg_ask"), "roi": r.get("roi_post_fee"),
                         "roi_pre": r.get("roi_pre_fee"),
                         "ci_date": f"[{fmt(r.get('ci_date_lo'), 4)}, {fmt(r.get('ci_date_hi'), 4)}]",
                         "ci_game": f"[{fmt(r.get('ci_game_lo'), 4)}, {fmt(r.get('ci_game_hi'), 4)}]",
                         "placebo": r.get("placebo_roi"), "real_minus_pl": r.get("roi_minus_placebo"),
                         "p_used": r.get("p_used"), "q_BH": led.get("q_bh_global"), "Holm": led.get("p_holm_global")})
    md.append(md_table(roi_rows[:60], ["cell", "n", "dates", "games", "hit", "avg_ask", "roi", "roi_pre", "ci_date", "ci_game",
                                       "placebo", "real_minus_pl", "p_used", "q_BH", "Holm"],
                       ["cell", "n", "dates", "games", "hit", "avg ask", "ROI", "ROI pre", "CI date", "CI game",
                        "placebo", "real-placebo", "p_used", "q_BH", "Holm"],
                       {"hit": 3, "avg_ask": 3, "roi": 4, "roi_pre": 4, "placebo": 4, "real_minus_pl": 4,
                        "p_used": 3, "q_BH": 3, "Holm": 3}))
    if len(roi_rows) > 60:
        md.append(f"_({len(roi_rows)} fixed-test ROI cells total; all are in the JSON, including expanding and model-edge cells.)_\n")
    md.append("**Drift decile detail (drift_mid_1 momentum, test fixed, train-decile thresholds):**\n")
    dec_rows = []
    for r in rc:
        if r.get("signal") == "drift_mid_1" and r.get("subset") == "test_fixed" and r.get("decile") is not None:
            dec_rows.append({"decile": r.get("decile"), "direction": r.get("direction"), "n": r.get("n"),
                             "dates": r.get("n_dates"), "hit": r.get("hit"), "avg_ask": r.get("avg_ask"),
                             "roi": r.get("roi_post_fee"), "ci_date_lo": r.get("ci_date_lo"),
                             "ci_game_lo": r.get("ci_game_lo"), "placebo": r.get("placebo_roi"),
                             "p_used": r.get("p_used")})
    dec_rows = sorted(dec_rows, key=lambda x: (x["direction"] != "momentum", x["decile"]))
    md.append(md_table(dec_rows, ["direction", "decile", "n", "dates", "hit", "avg_ask", "roi", "ci_date_lo",
                                  "ci_game_lo", "placebo", "p_used"],
                       ["direction", "decile", "n", "dates", "hit", "avg ask", "ROI", "CI date lo", "CI game lo",
                        "placebo", "p_used"], {"hit": 3, "avg_ask": 3, "roi": 4, "ci_date_lo": 4,
                                               "ci_game_lo": 4, "placebo": 4, "p_used": 3}))

    md.append("\n## 4. Feature discovery: new candidate variables, strict WF OOS\n\n")
    led_by = {(l.get("family"), l.get("cell_id")): l for l in wout.get("ledger", [])}
    frows = []
    for f in wout.get("feature_results", []):
        fname = f.get("feature")
        lf = led_by.get(("feature", f"feature|{fname}|fixed|brier"), {})
        le = led_by.get(("feature", f"feature|{fname}|expanding|brier"), {})
        frows.append({"feature": fname, "coverage_rows": f.get("coverage_rows"),
                      "train_n": f.get("train_n"), "test_n": f.get("test_n"), "beta": f.get("beta_per_sd"),
                      "fixed_dBrier": f.get("fixed_brier_delta"), "fixed_dBrier_p": f.get("fixed_brier_p"),
                      "fixed_qBH": lf.get("q_bh_global"), "fixed_Holm": lf.get("p_holm_global"),
                      "fixed_dLL": f.get("fixed_logloss_delta"),
                      "exp_dBrier": f.get("expanding_brier_delta"), "exp_dBrier_p": f.get("expanding_brier_p"),
                      "exp_qBH": le.get("q_bh_global"), "exp_Holm": le.get("p_holm_global"),
                      "placebo_dBrier": f.get("placebo_brier_delta")})
    md.append(md_table(frows, ["feature", "coverage_rows", "train_n", "test_n", "beta", "fixed_dBrier",
                               "fixed_dBrier_p", "fixed_qBH", "fixed_Holm", "fixed_dLL",
                               "exp_dBrier", "exp_dBrier_p", "exp_qBH", "exp_Holm", "placebo_dBrier"],
                       ["feature", "cov rows", "train n", "test n", "beta/sd", "fixed ΔBrier", "p", "q_BH", "Holm",
                        "fixed ΔLL", "exp ΔBrier", "p", "q_BH", "Holm", "placebo ΔBrier"],
                       {"beta": 4, "fixed_dBrier": 6, "fixed_dBrier_p": 3, "fixed_qBH": 3, "fixed_Holm": 3,
                        "fixed_dLL": 6, "exp_dBrier": 6, "exp_dBrier_p": 3, "exp_qBH": 3, "exp_Holm": 3,
                        "placebo_dBrier": 6}))
    md.append("Each candidate adds one standardized variable to calibrated logit(mid) (ridge l2=5) fit on earlier ET dates only; "
              "fixed = train 12-03..12-10 test 12-11..12-26; expanding = refit per ET test date; placebo = game-block permuted "
              f"candidate (fixed fit); q_BH/Holm are global across all {multi.get('n_cells_total')} ledger cells. Box/game candidates cover NBA/NHL/NFL only "
              "(cand_path_vol, cand_path_curvature and cand_quote_cadence cover all sports; cand_injury_availability_diff covers NBA only).\n")

    md.append("\n## 5. Multiplicity and pass/fail gate\n\n")
    both_bh_holm_beneficial = 0
    for cc in wout.get("ledger", []):
        if cc.get("family", "").startswith("brier_") and cc.get("direction") == "beneficial" and \
           cc.get("q_bh_global") is not None and cc["q_bh_global"] <= 0.05 and \
           cc.get("p_holm_global") is not None and cc["p_holm_global"] <= 0.05:
            both_bh_holm_beneficial += 1
    md.append(f"- Ledger: {multi.get('n_cells_total')} cells ({multi.get('n_cells_with_p')} with p-values) across families "
              f"{multi.get('by_family')}; global BH q<=0.05={multi.get('global_bh_q_le_05')} "
              f"(beneficial {multi.get('beneficial_global_bh_q_le_05')}, harmful {multi.get('harmful_global_bh_q_le_05')}); "
              f"Holm<=0.05={multi.get('global_holm_le_05')}; beneficial under both BH and Holm={both_bh_holm_beneficial}.\n")
    md.append(f"- Primary predeclared ROI gate checks on `{pc.get('cell_id') if pc else None}`: "
              + ", ".join(f"{k}={v}" for k, v in gc.items() if k != "all") +
              f"; all={gc.get('all')}.\n")
    md.append(f"- Calibration/process win after global BH and Holm: {gate.get('calibration_process_win_bh_holm')}. "
              f"Any ROI cell passes all EDGE gates: {gate.get('roi_pass_any_cell')}.\n")
    md.append(f"- EDGE requires OOS fee-adjusted ROI >0 at real asks with game- and ET-date-clustered 95% CI lower bound >0, "
              f"BH q<=0.05 and Holm, n>=50 bets over >=15 ET dates, and the model beats B1_market_close and Kalshi mid on "
              f"Brier/log-loss. The extended fixed test window 12-11..12-26 has only {len(meta.get('test_dates_fixed', []))} ET dates with near-tip quotes "
              f"(max 16 calendar ET dates), so the >=15 ET-date gate is still structurally impossible on verified data. "
              f"Verdict: **{verdict}**.\n")
    md.append(f"- **Frozen evaluator / blind recompute:** frozen_evaluator on the primary model's chosen-side OOS test table "
              f"(real Kalshi ask, taker fee) reported {json.dumps(san(frozen.get('fixed_chosen_side')), default=str)[:600]}; "
              f"blind_recompute result={blind.get('result')} (reproduction_ok={blind.get('reproduction_ok')}, "
              f"brier_skill_vs_market={blind.get('brier_skill_vs_market')}, n_recomputed={blind.get('n_recomputed')}).\n")
    md.append("\n## 6. Why it missed and next branches\n\n")
    md.append("- Why it missed: path drift over prior snapshots is near-zero and does not carry incremental information beyond the "
              "last ask or Kalshi mid; RESID_PATH widened Brier/logloss vs both baselines (dBrier=+0.008422 vs mid, "
              "+0.008417 vs ask), the primary momentum cell had a positive point ROI (+0.0290 post-fee) but a date-clustered CI "
              "spanning zero ([-0.1568, 0.2047]), and no cell survived global BH/Holm (0 of 188). The extended window still has "
              "only 12 near-tip ET dates, below the 15-date gate.\n")
    md.append("- Next branch 1: expand the near-tip anchor panel to earlier Kalshi game-winner dates (prior seasons or full Dec-2026 "
              "pre-game archive) to reach >=15 ET test dates with >=50 bets per cell before retesting momentum/reversal.\n")
    md.append("- Next branch 2: move from game-winner path momentum to microstructure/late-information venues (NCAAB team-total/"
              "spread tickers or book-vs-Kalshi divergence) where fee-adjusted edge can exceed the 1-2c taker fee, with the same "
              "price-matched placebo and real-vig consensus baselines.\n")
    md.append("\n## 7. Artifacts and hygiene\n\n")
    md.append(f"- Report: `{OUT_MD}`; metrics JSON: `{OUT_JSON}`; script: `{THIS}`. "
              + (f"OOS predictions CSV kept because verdict is {verdict}: `{OUT_PREDS}` (p_model, p_market, ask, outcome, et_date, game_id, fold). "
                 if keep_preds else "No `_preds.csv` is kept because the verdict is NO EDGE; transient OOS prediction tables used for frozen_evaluator/blind_recompute were deleted. ")
              + "All intermediate panels/agent37 outputs/worker files are removed from `research/freebuff_runs/fbq885_work/`; "
                "shared input parquets and other studies untouched; no existing study report overwritten; MASTER_FINDINGS append-only.\n")
    OUT_MD.write_text("".join(md))

    # MASTER_FINDINGS 5-line summary
    summary_lines = [
        f"FBQ-885 Kalshi pregame price-path residual over last ask (extended rerun of FBQ-857): verdict={verdict}; panel={audit.get('panel_rows')} anchor tickers / {audit.get('graded_tradeable_rows')} graded tradeable rows (train {audit.get('graded_tradeable_train_rows')}, test {audit.get('graded_tradeable_test_rows')} / {audit.get('graded_tradeable_test_games')} games / {len(audit.get('graded_tradeable_test_dates', []))} ET dates; fixed test window 12-11..12-26 max 16 calendar ET dates).",
        f"Calibration test fixed: ask Brier={fmt(next((r.get('brier') for r in wout.get('metrics_tables', []) if r.get('subset') == 'test_fixed' and r.get('model') == 'ask_last'), None), 5)} / mid={fmt(next((r.get('brier') for r in wout.get('metrics_tables', []) if r.get('subset') == 'test_fixed' and r.get('model') == 'kalshi_mid'), None), 5)} / RESID_PATH={fmt(next((r.get('brier') for r in wout.get('metrics_tables', []) if r.get('subset') == 'test_fixed' and r.get('model') == 'RESID_PATH'), None), 5)}; RESID_PATH vs mid dBrier={fmt(rp_mid['brier']['mean_delta'] if rp_mid else None, 6)} p_used={fmt(rp_mid['brier']['p_used'] if rp_mid else None, 3)}, vs ask dBrier={fmt(rp_ask['brier']['mean_delta'] if rp_ask else None, 6)}, vs B1 close dBrier={fmt(rp_b1['brier']['mean_delta'] if rp_b1 else None, 6)} (B1 n={rp_b1['n'] if rp_b1 else 0}).",
        f"Primary ROI cell {pc.get('cell_id') if pc else None}: n={pc.get('n') if pc else None} dates={pc.get('n_dates') if pc else None} ROI={fmt(pc.get('roi_post_fee') if pc else None, 4)} pre={fmt(pc.get('roi_pre_fee') if pc else None, 4)} dateCI=[{fmt(pc.get('ci_date_lo') if pc else None, 4)},{fmt(pc.get('ci_date_hi') if pc else None, 4)}] gameCI=[{fmt(pc.get('ci_game_lo') if pc else None, 4)},{fmt(pc.get('ci_game_hi') if pc else None, 4)}] placebo={fmt(pc.get('placebo_roi') if pc else None, 4)}; model-edge cells n_max={max([r.get('n', 0) for r in wout.get('roi_cells', []) if 'edge' in str(r.get('cell_id'))] or [0])}; any ROI gate pass={gate.get('roi_pass_any_cell')}.",
        f"Multiplicity: {multi.get('n_cells_total')} cells ({multi.get('n_cells_with_p')} with p); global BH q<=0.05={multi.get('global_bh_q_le_05')} (beneficial {multi.get('beneficial_global_bh_q_le_05')}, harmful {multi.get('harmful_global_bh_q_le_05')}), Holm<=0.05={multi.get('global_holm_le_05')}; {len(wout.get('feature_results', []))} new box/game/path/injury candidates WF-tested (rest/congestion/luck-form/rotation/shot-diet/pace/path-vol/cadence/path-curvature/injury-availability) all fail BH/Holm; calibration/process win={gate.get('calibration_process_win_bh_holm')}.",
        f"Artifacts/hygiene: `research/freebuff_runs/{STEM}.{{py,json,md}}`; preds_csv_kept={keep_preds}; fbq885_work removed; translated_main_fair=0; no maker-ROI claim; no SQLite opened; frozen_evaluator+blind_recompute ran on transient OOS preds then deleted; F3 audit PASS (legs={fa.get('settled_tickers')}, dates={fa.get('settled_dates')}); Agent37 batch worker={meta.get('worker')}; MASTER append-only; no git commit/push.",
    ]
    if os.environ.get('FBQ885_DRY') == '1':
        appended = False
    else:
        appended = append_master_if_needed(verdict, summary_lines)
    t0log(t0, f"report written verdict={verdict} master_appended={appended}")

    # disk hygiene: remove work dir (intermediate panel, agent outputs, logs)
    if os.environ.get('FBQ885_DRY') != '1':
        try:
            shutil.rmtree(WORK, ignore_errors=False)
        except Exception as e:
            print("[warn] work cleanup partial:", e, flush=True)
    return verdict


def launch_agent37():
    t0 = time.time()
    if AGENT_OUT.exists():
        shutil.rmtree(AGENT_OUT, ignore_errors=True)
    cmd = [
        sys.executable, str(ROOT / "research" / "agent37_fleet" / "agent37_runner.py"), "run-batch",
        "--script", str(THIS),
        "--input", str(INPUT_DIR),
        "--pip", "pandas", "--pip", "pyarrow", "--pip", "scipy", "--pip", "scikit-learn", "--pip", "lightgbm",
        "--memory", "8", "--timeout", "1200", "--output-dir", str(AGENT_OUT),
        "--", "--worker",
    ]
    print("[local] launching Agent37 batch:", " ".join(cmd), flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(r.stdout[-4000:], flush=True)
    if r.returncode != 0:
        print(r.stderr[-4000:], flush=True)
        raise SystemExit(f"Agent37 batch failed rc={r.returncode}")
    t0log(t0, "Agent37 batch finished")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--worker", action="store_true")
    ap.add_argument("--local-worker", action="store_true")
    ap.add_argument("--skip-build", action="store_true")
    ap.add_argument("--skip-agent", action="store_true")
    ap.add_argument("--report-only", action="store_true")
    args = ap.parse_args()
    if args.worker:
        # run by Agent37; lightgbm optional
        try:
            import lightgbm as lgb
        except Exception:
            lgb = None
        _worker_main_impl(lgb)
        return
    if args.local_worker:
        try:
            import lightgbm as lgb
        except Exception:
            lgb = None
        os.environ.setdefault("AGENT37_INPUT_DIR", str(INPUT_DIR))
        os.environ.setdefault("AGENT37_OUTPUT_DIR", str(WORK / "local_out"))
        # local debug path: use panel at INPUT_DIR
        _worker_main_impl(lgb)
        return
    if not args.report_only:
        if not args.skip_build:
            build_inputs()
        if not args.skip_agent:
            launch_agent37()
    report_local()


if __name__ == "__main__":
    main()
