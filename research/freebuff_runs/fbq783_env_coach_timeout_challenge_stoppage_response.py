#!/usr/bin/env python3
"""FBQ-783: Coach timeout and challenge tendencies and scoring response after stoppages.

Research only. Read-only derived parquet/pkl/json/jsonl inputs; local Python +
NumPy + SciPy + DuckDB compute. No bets, no orders, no APIs, no secrets, no
live wiring, no running-process changes. Writes only inside
research/freebuff_runs/ (plus appends a 5-line verified summary to
MASTER_FINDINGS.md).

Design / coverage
- PBP timeout/challenge events are available only for 2025-26 (summary_slim)
  and 2026-27 YTD (raw nba_v2 summary). PBP before 2025-26 is absent, so fixed
  folds F1 (train 2023-24 -> test 2024-25) and F2 (train 2023-24+2024-25 ->
  test 2025-26) are reported INCONCLUSIVE rather than substituted.
- Available evidence: S2526 = strict chronological within-2025-26 walk-forward
  (expanding strictly-prior coach tendencies), and F3 = 2026-27 YTD with
  frozen 2025-26 fit evaluated on real-vig close totals/team totals and
  Dec-2026 real Kalshi player-prop asks (quote_time_log + results.jsonl).
- Coach identity = team-season proxy (no coach-id field exists in any local
  NBA table; documented in FBQ-476/436).
- Guardrails: no translated_main_fair rows used; real-vig consensus_main /
  real Kalshi asks only; ET slate-date conversion from UTC; exact ceil Kalshi
  taker fee ceil(7*p*(1-p))/100; spread <= 0.05 (F3 <= 0.05 on both side and
  yes spreads); DNP/scalar excluded; Nov 28-29 excluded; no maker-ROI claim.

Stages
  python3 ...py --stage prep        # compact PBP/market prep (lightweight)
  python3 ...py --stage eval        # join + walk-forward + bootstrap sweeps
  python3 ...py --stage finalize    # frozen_evaluator + report/json + append
  python3 ...py --stage all         # prep + eval + finalize locally
When AGENT37_INPUT_DIR / AGENT37_OUTPUT_DIR are set, --stage eval reads the
compact cache from AGENT37_INPUT_DIR and writes eval_result.json + preds there.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
import warnings
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

warnings.filterwarnings("ignore", category=pd.errors.PerformanceWarning)
warnings.filterwarnings("ignore", category=RuntimeWarning)

T0 = time.time()
STUDY = "FBQ-783"
STEM = "fbq783_env_coach_timeout_challenge_stoppage_response"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq783_work"
CACHE = WORK / "cache"

NBA_SUMMARY_SLIM = str(ROOT / "data/nba_factors/summary_slim/*.json")
NBA_V2_SUMMARY = str(ROOT / "data/raw/nba_v2/summary/*.json")
ESPN_PBP = ROOT / "research/ideas/data_dig/clean/nba_stats_pbp_2026-10-21_2026-11-30.parquet"
NBA_BASE = HERE / "fs_nba_base.parquet"
PARLAY_LEGS = HERE / "fs_parlay_legs.parquet"
BOX_ALL = HERE / "fbq491_work/box_all.pkl"
GAME_SNAPSHOTS = str(ROOT / "data/odds_api_historical/game_snapshots/sport=nba/*.parquet")
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMP = HERE / "blind_recompute.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"

ET = ZoneInfo("America/New_York")
SEED = 7832026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 80
MIN_BETS = 50
MIN_F3_DATES = 15
MIN_LEGS_GATE = 23000
MIN_PRIOR_GAMES = 8
NOV_EXCL = {"2026-11-28", "2026-11-29"}
REAL_SOURCES = ["consensus_main", "book_contract", "book_game_contract"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
NBA_MKTS = {"player_points": "pts", "player_rebounds": "reb",
            "player_assists": "ast", "player_threes": "tpm"}
F3_SERIES_MKT = {"KXNBAPTS": "pts", "KXNBA3PT": "tpm",
                 "KXNBAREB": "reb", "KXNBAAST": "ast"}

TEAM_NAME_ABBR = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
    "Golden State Warriors": "GSW", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM",
    "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN",
    "New Orleans Pelicans": "NOP", "New York Knicks": "NYK", "Oklahoma City Thunder": "OKC",
    "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX",
    "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SAS",
    "Toronto Raptors": "TOR", "Utah Jazz": "UTA", "Washington Wizards": "WAS",
}


def log(msg):
    print(f"[FBQ-783 {time.time()-T0:7.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


def norm_name(s):
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+(jr|sr|ii|iii|iv|v)$", "", s.strip())
    return re.sub(r"\s+", " ", s)


def norm_team(s):
    if not isinstance(s, str):
        return ""
    s = s.upper().strip()
    alias = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "UTAH": "UTA",
             "WSH": "WAS", "LA": "LAL", "BRK": "BKN", "PHO": "PHX", "CHO": "CHA"}
    return alias.get(s, s)


def untracked_path(p):
    """NO-OVERWRITE GUARD for git-tracked reports."""
    rel = os.path.relpath(str(p), str(ROOT))
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
                           capture_output=True, text=True)
        if r.returncode == 0:
            b, e = os.path.splitext(str(p))
            for suf in ["_v2", "_v3", "_v4"]:
                q = b + suf + e
                r2 = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                                     os.path.relpath(q, str(ROOT))], capture_output=True, text=True)
                if r2.returncode != 0:
                    return Path(q)
            return Path(b + "_vnew" + e)
    except Exception:
        pass
    return Path(p)


def logit_p(p, eps=1e-5):
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def fee_ceil(a, rate=TAKER):
    a = np.clip(np.asarray(a, dtype=float), 0.0, 1.0)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


def logloss_vec(p, y):
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def _seed_label(label, seed0):
    h = int(hashlib.md5(str(label).encode()).hexdigest()[:8], 16)
    return (int(seed0) + h) % (2 ** 31 - 1)


def cluster_boot(delta, clusters, label="x", B=None):
    B = B_BOOT if B is None else B
    rng = np.random.default_rng(_seed_label(label, SEED))
    clusters = pd.Series(clusters).astype(str).values
    delta = np.asarray(delta, float)
    if len(delta) == 0:
        return [None, None], None
    uc, inv = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inv, weights=delta)
    cnts = np.bincount(inv)
    n = len(uc)
    if n < 5:
        return [None, None], None
    idx = rng.integers(0, n, size=(B, n))
    den = cnts[idx].sum(axis=1)
    den = np.where(den > 0, den, 1)
    bs = sums[idx].sum(axis=1) / den
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(np.mean(delta))
    p = np.mean(bs <= 0) if d0 >= 0 else np.mean(bs >= 0)
    p = min(1.0, 2 * float(p))
    return [float(lo), float(hi)], p


def cluster_boot_roi(profit, cost, gid, date, label="roi", B=None):
    B = B_BOOT if B is None else B
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    if len(profit) == 0 or cost.sum() <= 0:
        return {"n": 0, "roi": None, "ci_gid": [None, None], "ci_date": [None, None],
                "p_gid": None, "p_date": None, "p_cons": None, "ci_pos": False,
                "staked_dollars": 0.0, "pnl_dollars": 0.0, "avg_stake": None}

    def one(cl, tag):
        rng = np.random.default_rng(_seed_label(label + tag, SEED))
        uc, inv = np.unique(pd.Series(cl).astype(str).values, return_inverse=True)
        ps = np.bincount(inv, weights=profit)
        cs = np.bincount(inv, weights=cost)
        n = len(uc)
        if n < 5:
            return [None, None], None
        idx = rng.integers(0, n, size=(B, n))
        tot_c = cs[idx].sum(axis=1)
        tot_c = np.where(tot_c > 0, tot_c, 1)
        bs = ps[idx].sum(axis=1) / tot_c
        lo, hi = np.percentile(bs, [2.5, 97.5])
        p = float(np.mean(bs <= 0))
        return [float(lo), float(hi)], p

    ci_g, p_g = one(gid, "_g")
    ci_d, p_d = one(date, "_d")
    roi = float(profit.sum() / cost.sum())
    ps = [x for x in (p_g, p_d) if x is not None]
    p_cons = float(max(ps)) if ps else None
    ci_pos = bool(ci_g[0] is not None and ci_g[0] > 0 and ci_d[0] is not None and ci_d[0] > 0)
    return {"n": int(len(profit)), "roi": roi, "ci_gid": ci_g, "ci_date": ci_d,
            "p_gid": p_g, "p_date": p_d, "p_cons": p_cons, "ci_pos": ci_pos,
            "staked_dollars": float(cost.sum()), "pnl_dollars": float(profit.sum()),
            "avg_stake": float(cost.mean())}


def bh_q(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        idx = order[rank - 1]
        val = min(prev, p[idx] * n / rank)
        q[idx] = val
        prev = val
    return q


def holm_adj(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    adj_sorted = np.empty(n)
    running = 0.0
    for rank in range(1, n + 1):
        idx = order[rank - 1]
        running = max(running, min(1.0, p[idx] * (n - rank + 1)))
        adj_sorted[rank - 1] = running
    adj = np.empty(n)
    adj[order] = adj_sorted
    return adj


def fit_offset(Xtr, ytr, off, l2=25.0):
    X = np.asarray(Xtr, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    if X.shape[1] == 0:
        mu = np.zeros(0); sd = np.ones(0); Z = np.zeros((len(X), 0))
    else:
        mu = np.nanmean(X, axis=0)
        mu = np.where(np.isfinite(mu), mu, 0.0)
        Xf = np.where(np.isnan(X), mu, X)
        sd = np.nanstd(Xf, axis=0)
        sd = np.where((sd > 0) & np.isfinite(sd), sd, 1.0)
        Z = (Xf - mu) / sd
    y = np.asarray(ytr, dtype=float)
    o = np.asarray(off, dtype=float)

    def f(w):
        z = Z @ w[:-1] + w[-1] + o
        return (np.logaddexp(0, z) - y * z).mean() + 0.5 * l2 * np.sum(w[:-1] ** 2) / max(len(y), 1)

    def g(w):
        z = Z @ w[:-1] + w[-1] + o
        p = expit(z)
        e = (p - y) / max(len(y), 1)
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / max(len(y), 1)
        gw[-1] = e.sum()
        return gw

    r = minimize(f, np.zeros(Z.shape[1] + 1), jac=g, method="L-BFGS-B", options={"maxiter": 500})
    return r.x, mu, sd


def predict_offset(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    Xf = np.where(np.isnan(X), mu, X)
    if X.shape[1] == 0:
        z = w[-1] + np.asarray(off, dtype=float)
    else:
        z = ((Xf - mu) / sd) @ w[:-1] + w[-1] + np.asarray(off, dtype=float)
    return expit(z)


def _ols_fit(X, y, l2=1e-6):
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    mu = np.nanmean(X, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isnan(X), mu, X)
    sd = np.nanstd(Xf, axis=0)
    sd = np.where((sd > 0) & np.isfinite(sd), sd, 1.0)
    Z = np.hstack([np.ones((len(Xf), 1)), (Xf - mu) / sd])
    y = np.asarray(y, float)
    m = np.isfinite(y)
    A = Z[m].T @ Z[m] + l2 * np.eye(Z.shape[1])
    b = Z[m].T @ y[m]
    w = np.linalg.solve(A, b)
    return w, mu, sd


def _ols_pred(model, X):
    w, mu, sd = model
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    Xf = np.where(np.isnan(X), mu, X)
    Z = np.hstack([np.ones((len(Xf), 1)), (Xf - mu) / sd])
    return Z @ w


def parse_clock(c):
    try:
        s = str(c).strip()
        if not s:
            return None
        if ":" in s:
            m, sec = s.split(":")[:2]
            return float(m) * 60 + float(sec)
        return float(s)
    except Exception:
        return None


def elapsed_sec(period, clock_sec):
    try:
        p = int(period)
    except Exception:
        return None
    if clock_sec is None:
        return None
    if p <= 4:
        return (p - 1) * 720.0 + (720.0 - clock_sec)
    return 4 * 720.0 + (p - 5) * 300.0 + (300.0 - clock_sec)


def season_from_date(d):
    y, m = int(d[:4]), int(d[5:7])
    if m >= 9:
        return f"{y}-{str(y+1)[-2:]}"
    return f"{y-1}-{str(y)[-2:]}"


# ===========================================================================
# STAGE PREP: parse PBP into compact tables
# ===========================================================================
def parse_pbp():
    log("PBP prep: streaming 2025-26 summary_slim + 2026-27 raw v2 summary")
    CACHE.mkdir(parents=True, exist_ok=True)
    team_game_rows = []
    game_rows = []
    timeout_rows = []
    player_late_rows = []
    seen_gids = set()
    source_files = []
    # slim 2025-26 first (skip the two 2026-10 duplicate season openers present in raw v2)
    for path in sorted(glob.glob(NBA_SUMMARY_SLIM)):
        try:
            d = json.load(open(path))
        except Exception:
            continue
        raw_date = str(d.get("date") or "")
        try:
            date_et = datetime.fromisoformat(raw_date.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw_date[:10]
        if date_et >= "2026-07-01":
            continue
        source_files.append((path, "slim", d, date_et))
    # raw v2 2026-27
    for path in sorted(glob.glob(NBA_V2_SUMMARY)):
        try:
            d = json.load(open(path))
        except Exception:
            continue
        comp = ((d.get("header") or {}).get("competitions") or [{}])[0]
        raw_date = str(comp.get("date") or "")
        try:
            date_et = datetime.fromisoformat(raw_date.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw_date[:10]
        if date_et < "2026-07-01":
            continue
        source_files.append((path, "v2", d, date_et))
    log(f"PBP prep: source games={len(source_files)}")
    for path, kind, d, date_et in source_files:
        if kind == "slim":
            gid = str(d.get("id") or os.path.splitext(os.path.basename(path))[0])
            comps = d.get("competitors") or []
            home = next((c for c in comps if c.get("homeAway") == "home"), None)
            away = next((c for c in comps if c.get("homeAway") == "away"), None)
            id2ab = {str(c.get("id")): norm_team(c.get("abbr")) for c in comps}
            home_ab = norm_team(home.get("abbr")) if home else None
            away_ab = norm_team(away.get("abbr")) if away else None
            try:
                hs = float(home.get("score")) if home and home.get("score") is not None else None
                as_ = float(away.get("score")) if away and away.get("score") is not None else None
            except Exception:
                hs = as_ = None
            plays = d.get("plays") or []
        else:
            gid = str((d.get("header") or {}).get("id") or "")
            comp = ((d.get("header") or {}).get("competitions") or [{}])[0]
            comps = comp.get("competitors") or []
            home = next((c for c in comps if c.get("homeAway") == "home"), None)
            away = next((c for c in comps if c.get("homeAway") == "away"), None)
            id2ab = {str((c.get("team") or {}).get("id")): norm_team((c.get("team") or {}).get("abbreviation"))
                     for c in comps}
            home_ab = norm_team(((home or {}).get("team") or {}).get("abbreviation"))
            away_ab = norm_team(((away or {}).get("team") or {}).get("abbreviation"))
            try:
                hs = float(home.get("score")) if home and home.get("score") is not None else None
                as_ = float(away.get("score")) if away and away.get("score") is not None else None
            except Exception:
                hs = as_ = None
            plays = d.get("plays") or []
        if not gid or gid in seen_gids or not home_ab or not away_ab:
            continue
        seen_gids.add(gid)
        season = season_from_date(date_et)
        teams = [home_ab, away_ab]
        # team-game accumulators
        tg = {t: {"to_count": 0, "to_after_opp8_count": 0, "opp_run8_count": 0,
                  "run_before_to_sum": 0.0, "opp_run_before_sum": 0.0, "late_to_count": 0,
                  "challenge_count": 0, "challenge_overturn_count": 0,
                  "post_next_sum": 0.0, "post_next_n": 0,
                  "post_caller2_sum": 0.0, "post_caller2_n": 0,
                  "post_opp2_sum": 0.0, "post_opp2_n": 0,
                  "post_net2_sum": 0.0, "post_net2_n": 0} for t in teams}
        scoring = []          # dicts: play_idx, elapsed, team, points, scorer
        timeout_ev = []       # dicts for this game
        challenge_keys = {}   # (team, period, clock) -> success bool
        prev_h = 0.0
        prev_a = 0.0
        run_team = None
        run_pts = 0.0
        run_flagged = False
        player_late = {}

        for idx, p in enumerate(plays):
            if kind == "slim":
                per = p.get("p")
                clk = p.get("c")
                typ = str(p.get("t") or "")
                tm_id = p.get("tm")
                hh = p.get("h"); aa = p.get("a")
                ath = p.get("ath") or []
                scorer = str(ath[0]) if ath else None
            else:
                per = (p.get("period") or {}).get("number")
                clk = (p.get("clock") or {}).get("displayValue")
                typ = str((p.get("type") or {}).get("text") or "")
                tm_id = (p.get("team") or {}).get("id")
                hh = p.get("homeScore"); aa = p.get("awayScore")
                parts = p.get("participants") or []
                scorer = str((parts[0].get("athlete") or {}).get("id")) if parts else None
            try:
                per = int(per)
            except Exception:
                per = None
            clock_sec = parse_clock(clk)
            el = elapsed_sec(per, clock_sec) if per is not None and clock_sec is not None else None
            team = id2ab.get(str(tm_id), "") if tm_id is not None else ""
            typ_l = typ.lower()
            # cumulative score delta -> scoring event
            try:
                hval = float(hh) if hh is not None and str(hh) != "" else prev_h
                aval = float(aa) if aa is not None and str(aa) != "" else prev_a
            except Exception:
                hval, aval = prev_h, prev_a
            dh = max(0.0, hval - prev_h)
            da = max(0.0, aval - prev_a)
            if dh > 0 or da > 0:
                if dh >= da and dh > 0:
                    st, pts = home_ab, dh
                elif da > 0:
                    st, pts = away_ab, da
                else:
                    st, pts = None, 0.0
                if st and pts > 0:
                    if st == run_team:
                        run_pts += pts
                    else:
                        run_team = st; run_pts = pts; run_flagged = False
                    if run_pts >= 8 and not run_flagged:
                        opp_t = away_ab if st == home_ab else home_ab
                        tg[opp_t]["opp_run8_count"] += 1
                        if opp_t == home_ab:
                            tg[away_ab]["opp_run8_count"] += 0
                        run_flagged = True
                    if el is not None:
                        scoring.append({"play_idx": idx, "elapsed": el, "team": st,
                                        "points": pts, "scorer": scorer})
                    if scorer and per is not None and clock_sec is not None:
                        rec = player_late.setdefault((st, scorer), {"late_pts": 0.0, "q4_pts": 0.0, "ot_pts": 0.0})
                        if per == 4:
                            rec["q4_pts"] += pts
                        if per > 4:
                            rec["ot_pts"] += pts
                        if per >= 4 and clock_sec <= 300.0:
                            rec["late_pts"] += pts
            prev_h, prev_a = hval, aval
            # timeout
            if "timeout" in typ_l and "technical" not in typ_l and team in tg:
                opp = away_ab if team == home_ab else home_ab
                caller_score = prev_h if team == home_ab else prev_a
                opp_score = prev_a if team == home_ab else prev_h
                opp_run_before = run_pts if run_team == opp else 0.0
                tg[team]["to_count"] += 1
                tg[team]["run_before_to_sum"] += run_pts
                tg[team]["opp_run_before_sum"] += opp_run_before
                if opp_run_before >= 8:
                    tg[team]["to_after_opp8_count"] += 1
                if per is not None and per >= 4:
                    tg[team]["late_to_count"] += 1
                if el is not None:
                    timeout_ev.append({"play_idx": idx, "period": per, "clock_sec": clock_sec,
                                       "elapsed": el, "team": team, "opp": opp,
                                       "margin": caller_score - opp_score,
                                       "opp_run_before": opp_run_before,
                                       "run_before": run_pts,
                                       "to_after_opp8": int(opp_run_before >= 8),
                                       "q4_plus": int(per >= 4)})
            # coach challenge rows (dedup by team+period+clock; overturned = success)
            if "challeng" in typ_l and team in tg:
                ck = (team, per, clk)
                succ = ("overturned" in typ_l)
                if ck not in challenge_keys:
                    challenge_keys[ck] = succ
                else:
                    challenge_keys[ck] = bool(challenge_keys[ck] or succ)
        # post-timeout response from scoring sequence
        for te in timeout_ev:
            evs = [e for e in scoring if e["play_idx"] > te["play_idx"]]
            evs.sort(key=lambda e: e["play_idx"])
            if evs:
                te["post_caller_next"] = int(evs[0]["team"] == te["team"])
            else:
                te["post_caller_next"] = None
            c2 = [e["points"] for e in evs if e["team"] == te["team"]][:2]
            o2 = [e["points"] for e in evs if e["team"] == te["opp"]][:2]
            c2_pts = float(sum(c2)) if len(c2) >= 2 else None
            o2_pts = float(sum(o2)) if len(o2) >= 2 else None
            te["post_caller2_pts"] = c2_pts
            te["post_opp2_pts"] = o2_pts
            te["post_net2"] = (c2_pts - o2_pts) if (c2_pts is not None and o2_pts is not None) else None
            t = te["team"]
            if te["post_caller_next"] is not None:
                tg[t]["post_next_sum"] += te["post_caller_next"]; tg[t]["post_next_n"] += 1
            if c2_pts is not None:
                tg[t]["post_caller2_sum"] += c2_pts; tg[t]["post_caller2_n"] += 1
            if o2_pts is not None:
                tg[t]["post_opp2_sum"] += o2_pts; tg[t]["post_opp2_n"] += 1
            if te["post_net2"] is not None:
                tg[t]["post_net2_sum"] += te["post_net2"]; tg[t]["post_net2_n"] += 1
            timeout_rows.append({
                "gid": gid, "date_et": date_et, "season": season,
                "team": t, "opp": te["opp"], "period": te["period"],
                "clock_sec": te["clock_sec"], "elapsed": te["elapsed"],
                "margin": te["margin"], "opp_run_before": te["opp_run_before"],
                "run_before": te["run_before"], "to_after_opp8": te["to_after_opp8"],
                "q4_plus": te["q4_plus"], "post_caller_next": te["post_caller_next"],
                "post_caller2_pts": te["post_caller2_pts"],
                "post_opp2_pts": te["post_opp2_pts"], "post_net2": te["post_net2"],
            })
        for (cteam, cper, cclk), succ in challenge_keys.items():
            if cteam in tg:
                tg[cteam]["challenge_count"] += 1
                if succ:
                    tg[cteam]["challenge_overturn_count"] += 1
        # final team scores fallback from cumulative score
        if hs is None or as_ is None:
            hs = float(prev_h); as_ = float(prev_a)
        game_rows.append({"gid": gid, "date_et": date_et, "season": season,
                          "home_team": home_ab, "away_team": away_ab,
                          "home_score": hs, "away_score": as_,
                          "total_score": (hs + as_) if (hs is not None and as_ is not None) else None})
        for t in teams:
            opp = away_ab if t == home_ab else home_ab
            r = tg[t]
            tpts = hs if t == home_ab else as_
            opts = as_ if t == home_ab else hs
            row = {"gid": gid, "date_et": date_et, "season": season,
                   "team": t, "opp": opp, "home": int(t == home_ab),
                   "team_pts": tpts, "opp_pts": opts}
            row.update(r)
            team_game_rows.append(row)
        for (pt, scorer), rec in player_late.items():
            player_late_rows.append({"gid": gid, "date_et": date_et, "season": season,
                                     "pid": scorer, "team": pt,
                                     "late_pts": rec["late_pts"], "q4_pts": rec["q4_pts"],
                                     "ot_pts": rec["ot_pts"]})

    tgdf = pd.DataFrame(team_game_rows)
    gdf = pd.DataFrame(game_rows)
    tedf = pd.DataFrame(timeout_rows)
    pldf = pd.DataFrame(player_late_rows)
    tgdf.to_parquet(CACHE / "pbp_team_game.parquet", index=False)
    gdf.to_parquet(CACHE / "pbp_games.parquet", index=False)
    tedf.to_parquet(CACHE / "pbp_timeout_events.parquet", index=False)
    pldf.to_parquet(CACHE / "pbp_player_late.parquet", index=False)
    log(f"PBP prep: games={len(gdf)} team-games={len(tgdf)} timeouts={len(tedf)} "
        f"player-late-rows={len(pldf)} seasons={gdf['season'].value_counts().to_dict() if len(gdf) else {}} "
        f"dates={gdf['date_et'].nunique() if len(gdf) else 0}")
    return gdf, tgdf, tedf, pldf


def american_to_prob(price):
    try:
        p = float(price)
    except Exception:
        return np.nan
    if not np.isfinite(p) or p == 0:
        return np.nan
    if p < 0:
        return (-p) / ((-p) + 100.0)
    return 100.0 / (p + 100.0)


def build_totals_panel(games):
    """Closing consensus real-vig total/spread lines from Odds API game_snapshots."""
    log("market prep: closing consensus totals/spreads from Odds API game_snapshots")
    import duckdb
    con = duckdb.connect()
    con.execute('SET memory_limit="800MB"')
    q = """
    WITH base AS (
      SELECT event_id, home_team, away_team, bookmaker, market, outcome,
             CAST(point AS DOUBLE) point, CAST(price AS DOUBLE) price,
             CAST(snapshot_ts AS TIMESTAMPTZ) sts, CAST(commence_time AS TIMESTAMPTZ) cts,
             strftime(timezone('America/New_York', CAST(commence_time AS TIMESTAMPTZ)), '%Y-%m-%d') et_date
      FROM read_parquet(?)
      WHERE market IN ('totals','spreads')
    ),
    last AS (
      SELECT event_id, max(sts) AS msts
      FROM base WHERE sts <= cts GROUP BY event_id
    ),
    sel AS (
      SELECT b.* FROM base b JOIN last l ON b.event_id=l.event_id AND b.sts=l.msts
    )
    SELECT * FROM sel
    """
    try:
        raw = con.execute(q, [GAME_SNAPSHOTS]).fetchdf()
    finally:
        con.close()
    if raw.empty:
        return pd.DataFrame(), {"events": 0, "mapped": 0}
    raw["home_ab"] = raw["home_team"].map(TEAM_NAME_ABBR)
    raw["away_ab"] = raw["away_team"].map(TEAM_NAME_ABBR)
    # game map from PBP games
    gm = games.copy()
    gm["date_et"] = gm["date_et"].astype(str)
    gm["home_ab"] = gm["home_team"].map(norm_team)
    gm["away_ab"] = gm["away_team"].map(norm_team)
    game_map = gm[["gid", "date_et", "season", "home_ab", "away_ab"]].drop_duplicates()
    out_rows = []
    # totals consensus
    tot = raw[raw["market"] == "totals"].copy()
    for (event_id, et_date, hab, aab), g in tot.groupby(["event_id", "et_date", "home_ab", "away_ab"], dropna=False):
        if not hab or not aab:
            continue
        m = game_map[(game_map["date_et"] == et_date) & (game_map["home_ab"] == hab) & (game_map["away_ab"] == aab)]
        if m.empty:
            continue
        row = m.iloc[0]
        # book-level over/under at same line
        piv = g.pivot_table(index=["bookmaker", "point"], columns="outcome", values="price", aggfunc="median").reset_index()
        if "Over" not in piv.columns or "Under" not in piv.columns:
            continue
        piv = piv.dropna(subset=["Over", "Under"])
        if piv.empty:
            continue
        # consensus line = median over point across books
        line = float(np.nanmedian(g.loc[g["outcome"] == "Over", "point"].dropna())) if (g["outcome"] == "Over").any() else float(np.nanmedian(piv["point"]))
        # books at modal/nearest line (within 0.01)
        piv = piv[np.abs(piv["point"] - line) <= 0.01].copy()
        if piv.empty:
            line = float(np.nanmedian(piv["point"]))
            piv = piv[np.abs(piv["point"] - line) <= 0.01].copy()
        if piv.empty:
            continue
        po = piv["Over"].map(american_to_prob).to_numpy(float)
        pu = piv["Under"].map(american_to_prob).to_numpy(float)
        m_ok = np.isfinite(po) & np.isfinite(pu) & (po > 0.01) & (pu > 0.01)
        if m_ok.sum() < 2:
            continue
        po = po[m_ok]; pu = pu[m_ok]
        fair = po / (po + pu)
        p_fair = float(np.median(fair))
        ask = float(np.median(po))
        spread = ask - p_fair
        if not (0.01 < p_fair < 0.99 and 0.01 < ask < 0.99):
            continue
        if not (0.0 <= spread <= SPREAD_MAX):
            continue
        # spread consensus home point
        spr = raw[(raw["market"] == "spreads") & (raw["event_id"] == event_id)]
        home_pts = []
        if not spr.empty:
            sp = spr[spr["outcome"] == spr["home_team"].iloc[0]]
            if sp.empty:
                sp = spr[spr["outcome"].map(lambda x: TEAM_NAME_ABBR.get(x)) == hab]
            home_pts = sp["point"].dropna().astype(float).tolist()
        spread_home = float(np.median(home_pts)) if home_pts else np.nan
        out_rows.append({
            "event_id": event_id, "gid": row["gid"], "date_et": row["date_et"],
            "season": row["season"], "home_team": hab, "away_team": aab,
            "total_line": line, "p_market": p_fair, "ask": ask, "spread": spread,
            "spread_home": spread_home, "n_books": int(m_ok.sum()),
        })
    tdf = pd.DataFrame(out_rows)
    if tdf.empty:
        return tdf, {"events": 0, "mapped": 0}
    # join scores
    sc = games[["gid", "home_score", "away_score", "total_score"]].drop_duplicates("gid")
    tdf = tdf.merge(sc, on="gid", how="left")
    tdf["actual_total"] = pd.to_numeric(tdf["total_score"], errors="coerce")
    tdf = tdf[tdf["actual_total"].notna()].copy()
    tdf["y"] = (tdf["actual_total"] > tdf["total_line"]).astype(float)
    push = np.isclose(tdf["actual_total"], tdf["total_line"])
    tdf = tdf[~push].copy()
    # implied team totals
    tdf["home_tt_line"] = tdf["total_line"] / 2.0 - tdf["spread_home"] / 2.0
    tdf["away_tt_line"] = tdf["total_line"] / 2.0 + tdf["spread_home"] / 2.0
    tdf["home_resid"] = pd.to_numeric(tdf["home_score"], errors="coerce") - tdf["home_tt_line"]
    tdf["away_resid"] = pd.to_numeric(tdf["away_score"], errors="coerce") - tdf["away_tt_line"]
    tdf["date"] = tdf["date_et"].astype(str)
    tdf = tdf[~tdf["date"].isin(list(NOV_EXCL))].copy()
    log(f"market prep: totals rows={len(tdf)} seasons={tdf['season'].value_counts().to_dict()} "
        f"dates={tdf['date'].nunique()} spread_mean={tdf['spread'].mean():.4f}")
    return tdf.reset_index(drop=True), {"events": int(raw['event_id'].nunique()), "mapped": int(len(tdf))}


def prep_market_panels(games):
    log("market prep: historical real-vig props panel (fs_nba_base 2025-26 secondary)")
    cols = ["gid", "pid", "date_et", "season", "market", "stat", "player", "team", "opp", "line",
            "nv_over", "po", "pu", "over", "actual", "min", "n_prior", "mean_stat", "min_mean",
            "rest_days", "b2b", "pace_game", "spread_proxy_home", "t_pace", "ot_pace"]
    b = pd.read_parquet(NBA_BASE, columns=cols)
    b["gid"] = b["gid"].astype(str); b["pid"] = b["pid"].astype(str)
    b["date"] = b["date_et"].astype(str).str[:10]
    b["stat"] = b["market"].map(NBA_MKTS)
    for c in ["nv_over", "po", "over", "min", "line"]:
        b[c] = pd.to_numeric(b[c], errors="coerce")
    b = b[b["stat"].notna() & (b["min"] > 0) & b["over"].notna()
          & b["nv_over"].between(0.01, 0.99) & b["po"].between(0.01, 0.99)].copy()
    b["spread"] = b["po"] - b["nv_over"]
    b = b[b["spread"].between(0, SPREAD_MAX)].copy()
    b = b[~b["date"].isin(list(NOV_EXCL))].copy()
    b["y"] = b["over"].astype(float)
    b["p_market"] = b["nv_over"].astype(float)
    b["ask"] = b["po"].astype(float)
    b["team"] = b["team"].map(norm_team); b["opp"] = b["opp"].map(norm_team)
    b.to_parquet(CACHE / "hist_props_2526.parquet", index=False)
    log(f"market prep: hist_props_2526 rows={len(b)} dates={b['date'].nunique()} "
        f"markets={b['stat'].value_counts().to_dict()} seasons={b['season'].value_counts().to_dict()}")

    # totals panel from odds API snaps
    tdf, taud = build_totals_panel(games)
    tdf.to_parquet(CACHE / "totals_panel.parquet", index=False)

    # F3 Kalshi quotes joined results.jsonl
    log("market prep: F3 Dec-2026 Kalshi prop quotes + results.jsonl coverage")
    import duckdb
    con = duckdb.connect()
    con.execute('SET memory_limit="800MB"')
    con.execute("""CREATE OR REPLACE TEMP TABLE res AS
        SELECT ticker, any_value(result) AS result FROM read_json_auto(?)
        WHERE result IN ('yes','no') GROUP BY ticker""", [str(RESULTS_JL)])
    n_res = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?)", [str(RESULTS_JL)]).fetchone()[0])
    n_scalar = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?) WHERE result='scalar'",
                               [str(RESULTS_JL)]).fetchone()[0])
    fs = sorted(glob.glob(QUOTE_GLOB))
    # all-sport coverage audit + NBA yes legs panel
    q = f"""
    WITH x AS (
      SELECT ticker, series, sport, game_key, CAST(game_id AS VARCHAR) game_id, player, team,
             CAST(line AS DOUBLE) line, LOWER(side) side,
             CAST(bid AS DOUBLE) bid, CAST(ask AS DOUBLE) ask,
             CAST(yes_bid AS DOUBLE) yb, CAST(yes_ask AS DOUBLE) ya,
             CAST(no_bid AS DOUBLE) nb, CAST(no_ask AS DOUBLE) na,
             snapshot_ts_utc, game_start_utc,
             strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') et_date,
             row_number() OVER (PARTITION BY ticker, LOWER(side) ORDER BY snapshot_ts_utc DESC) rn
      FROM read_parquet({fs}, union_by_name=true)
      WHERE ticker IN (SELECT ticker FROM res)
        AND LOWER(side) IN ('yes','no') AND ask_valid AND pregame
        AND ask IS NOT NULL AND bid IS NOT NULL AND ask > 0 AND ask < 1 AND bid > 0
        AND game_start_utc IS NOT NULL
    )
    SELECT x.*, r.result, (r.result = x.side)::INTEGER AS hit
    FROM x JOIN res r USING (ticker)
    WHERE x.rn = 1 AND (x.ask - x.bid) BETWEEN 0 AND {SPREAD_MAX}
      AND (x.ya - x.yb) BETWEEN 0 AND {SPREAD_MAX}
    """
    df = con.execute(q).fetchdf()
    raw_dates = int(con.execute(f"""SELECT COUNT(DISTINCT strftime(timezone('America/New_York',
        CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) FROM read_parquet({fs}, union_by_name=true)
        WHERE pregame AND game_start_utc IS NOT NULL""").fetchone()[0])
    raw_tickers = int(con.execute(f"""SELECT COUNT(DISTINCT ticker) FROM read_parquet({fs}, union_by_name=true)
        WHERE pregame AND game_start_utc IS NOT NULL""").fetchone()[0])
    con.close()
    df = df[~df["et_date"].isin(list(NOV_EXCL))].copy()
    df = df[df["hit"].isin([0, 1]) & df["ask"].between(1e-4, 1 - 1e-4)
            & df["bid"].between(1e-4, 1 - 1e-4)].copy()
    df["date"] = df["et_date"].astype(str)
    df["gid"] = df["game_key"].astype(str)
    df["own_mid"] = np.where(df["side"] == "yes", 0.5 * (df["yb"] + df["ya"]),
                             0.5 * (df["nb"] + df["na"])).clip(1e-4, 1 - 1e-4)
    df["spread"] = df["ask"] - df["bid"]
    both = df.copy()
    yes = both[both["side"] == "yes"].copy()
    yes["yes_mid"] = np.clip(0.5 * (yes["yb"] + yes["ya"]), 1e-4, 1 - 1e-4)
    yes["dist50"] = (yes["yes_mid"] - 0.5).abs()
    # main line per game/player/series
    main = (yes.sort_values(["dist50", "line"]).groupby(["game_id", "player", "series"])["line"]
            .first().rename("main_line").reset_index())
    yes = yes.merge(main, on=["game_id", "player", "series"], how="left")
    yes["is_main"] = (np.abs(yes["line"] - yes["main_line"]).fillna(99) <= 0.01).astype(int)
    cov = {
        "quote_time_log_pregame_et_dates": raw_dates,
        "quote_time_log_pregame_tickers": raw_tickers,
        "results_rows": n_res, "results_scalar_rows": n_scalar,
        "all_sides_rows": int(len(both)), "all_sides_dates": int(both["date"].nunique()),
        "yes_legs": int(len(yes)), "yes_dates": int(yes["date"].nunique()),
        "date_min": str(yes["date"].min()), "date_max": str(yes["date"].max()),
        "by_sport_yes": {str(k): int(v) for k, v in yes["sport"].value_counts().items()},
        "by_sport_dates_yes": {str(k): int(v) for k, v in yes.groupby("sport")["date"].nunique().items()},
        "coverage_gate_15dates_23klegs": bool(yes["date"].nunique() >= MIN_F3_DATES
                                             and len(yes) >= MIN_LEGS_GATE
                                             and raw_dates >= MIN_F3_DATES),
        "price_source": "real Kalshi asks (quote_time_log) joined to results.jsonl; spread<=0.05; scalar/DNP excluded",
    }
    log(f"market prep: F3 all yes legs={len(yes):,} dates={yes['date'].nunique()} "
        f"gate={cov['coverage_gate_15dates_23klegs']} NBA raw={int((yes['sport']=='NBA').sum())}")
    yes_nba = yes[(yes["sport"] == "NBA") & (yes["series"].isin(F3_SERIES_MKT.keys()))].copy()
    yes_nba["stat"] = yes_nba["series"].map(F3_SERIES_MKT)
    yes_nba["p_market"] = yes_nba["yes_mid"].astype(float)
    yes_nba.to_parquet(CACHE / "f3_props_dec2026.parquet", index=False)
    (CACHE / "f3_coverage.json").write_text(json.dumps(clean(cov), indent=2))
    log(f"market prep: F3 NBA raw yes legs={len(yes_nba)} dates={yes_nba['date'].nunique()} "
        f"games={yes_nba['game_id'].nunique()} markets={yes_nba['stat'].value_counts().to_dict()}")
    return tdf, taud, cov


def prep_star_flags():
    log("box prep: prior-season player star flags + PBP player-late star merge")
    bx = pd.read_pickle(BOX_ALL)
    bx["gid"] = bx["gid"].astype(str)
    bx["pid"] = bx["pid"].astype(str)
    bx["date_et"] = bx["date_et"].astype(str).str[:10]
    bx["team"] = bx["team"].map(norm_team)
    bx["opp"] = bx["opp"].map(norm_team)
    bx["min"] = pd.to_numeric(bx["min"], errors="coerce").fillna(0.0)
    bx["pts"] = pd.to_numeric(bx["pts"], errors="coerce").fillna(0.0)
    flagged = {}
    for prior_season, target in [("2024-25", "in25"), ("2025-26", "in26")]:
        b = bx[(bx["season_label"] == prior_season) & (bx["min"] > 0)]
        g = b.groupby("pid").agg(pts=("pts", "sum"), gp=("gid", "nunique"), min=("min", "sum")).reset_index()
        g["ppg"] = g["pts"] / g["gp"].clip(lower=1)
        g["star"] = ((g["ppg"] >= 18.0) & (g["gp"] >= 40)).astype(int)
        flagged[target] = g.set_index("pid")[["star", "ppg", "gp", "min"]].to_dict("index")
    # star lookup for 2025-26 props -> prior 2024-25; F3 2026-27 -> prior 2025-26
    for tag, src, fn in [("star25", "in25", "star_flags_2526.parquet"),
                         ("star26", "in26", "star_flags_2627.parquet")]:
        rows = [{"pid": pid, "star": int(v["star"]), "prior_ppg": float(v["ppg"]),
                 "prior_gp": int(v["gp"]), "prior_min": float(v["min"])}
                for pid, v in flagged[src].items()]
        pd.DataFrame(rows).to_parquet(CACHE / fn, index=False)
    # box 2026-27 map for F3 player-team-opp merge
    b26 = bx[bx["season_label"] == "2026-27"].copy()
    b26["nk"] = b26["player"].map(norm_name) if "player" in b26.columns else b26["name"].map(norm_name)
    b26["date_bx"] = b26["date_et"]
    b26[["gid", "nk", "pid", "team", "opp", "date_bx"]].drop_duplicates(["gid", "nk"]).to_parquet(
        CACHE / "box_2627_map.parquet", index=False)
    # box 2025-26 map for any name -> pid/team
    b25 = bx[bx["season_label"] == "2025-26"].copy()
    b25["nk"] = b25["player"].map(norm_name) if "player" in b25.columns else b25["name"].map(norm_name)
    b25[["gid", "nk", "pid", "team", "opp", "date_et"]].drop_duplicates(["gid", "nk"]).to_parquet(
        CACHE / "box_2526_map.parquet", index=False)
    log(f"box prep: star flags 2526={len(flagged['in25'])} 2627={len(flagged['in26'])} "
        f"box 2627 rows={len(b26)} box 2526 rows={len(b25)}")


def stage_prep():
    CACHE.mkdir(parents=True, exist_ok=True)
    games, tg, te, pl = parse_pbp()
    prep_star_flags()
    tot, taud, cov = prep_market_panels(games)
    # juxtapose historical fs_parlay_legs audit (no translated_main_fair use)
    try:
        pl_df = pd.read_parquet(PARLAY_LEGS, columns=["sport", "price_source"])
        nba_src = pl_df[pl_df["sport"] == "NBA"]["price_source"].value_counts().to_dict()
    except Exception:
        nba_src = {}
    audit = {
        "parlay_nba_price_sources": {str(k): int(v) for k, v in nba_src.items()},
        "translated_main_fair_used": 0,
        "pbp_games_by_season": games["season"].value_counts().to_dict(),
        "pbp_dates_by_season": games.groupby("season")["date_et"].nunique().to_dict(),
        "pbp_date_min": str(games["date_et"].min()), "pbp_date_max": str(games["date_et"].max()),
        "totals_audit": taud,
        "totals_rows": int(len(tot)),
        "totals_by_season": tot["season"].value_counts().to_dict() if len(tot) else {},
        "f3_coverage": cov,
    }
    (CACHE / "prep_audit.json").write_text(json.dumps(clean(audit), indent=2))
    log(f"prep audit: {json.dumps(clean(audit))[:900]}")


# ===================== EVAL CORE =====================
FEAT_NAMES = [
    "to_pg", "to_after_opp8_pg", "opp_run8_pg", "to_per_opp8run",
    "avg_run_before_to", "avg_opp_run_before_to", "challenges_pg",
    "challenge_overturn_rate", "post_caller_next_rate", "post_opp2_pts",
    "post_caller2_pts", "post_net2", "late_to_pg",
]
RAW_COLS = [
    "to_count", "to_after_opp8_count", "opp_run8_count", "run_before_to_sum",
    "opp_run_before_sum", "late_to_count", "challenge_count",
    "challenge_overturn_count", "post_next_sum", "post_next_n",
    "post_caller2_sum", "post_caller2_n", "post_opp2_sum", "post_opp2_n",
    "post_net2_sum", "post_net2_n",
]
H1_NAMES = ["to_pg", "to_after_opp8_pg", "opp_run8_pg", "to_per_opp8run",
            "avg_run_before_to", "avg_opp_run_before_to"]
H2_NAMES = ["post_caller_next_rate", "post_opp2_pts", "post_caller2_pts",
            "post_net2", "late_to_pg"]
CHAL_NAMES = ["challenges_pg", "challenge_overturn_rate"]
NEW_SINGLE = {
    "new_to_per_opp8run": "to_per_opp8run",
    "new_avg_run_before_to": "avg_run_before_to",
    "new_post_caller_next": "post_caller_next_rate",
    "new_post_opp2_pts": "post_opp2_pts",
    "new_post_caller2_pts": "post_caller2_pts",
    "new_post_net2": "post_net2",
    "new_challenge_rate": "challenges_pg",
    "new_challenge_overturn": "challenge_overturn_rate",
    "new_late_to_pg": "late_to_pg",
}
U_VARIANTS = {f"U_{k}": v for k, v in NEW_SINGLE.items()}
CORE_PROPS = ["M_PARENT", "M_H1", "M_H2", "M_STAR", "M_CHAL", "M_COMBINED", "M_PLACEBO"]
CORE_TOT = ["M_PARENT", "M_H1", "M_H2", "M_CHAL", "M_COMBINED", "M_PLACEBO"]
CTRL_PROPS = ["line", "n_prior", "mean_stat", "min_mean", "rest_days", "b2b",
              "pace_game", "spread_proxy_home"]
CTRL_TOT = ["total_line", "spread_home"]
CTRL_F3 = ["line", "star"]
STAR_INTER_OWN = [f"star_x_own_{n}" for n in H2_NAMES]
STAR_INTER_OPP = ["star_x_opp_post_net2", "star_x_opp_post_opp2_pts"]


def _derive_feat(d, gp):
    gp = pd.to_numeric(gp, errors="coerce").clip(lower=1).astype(float)
    out = pd.DataFrame(index=d.index)
    out["c_to_pg"] = d["s_to_count"] / gp
    out["c_to_after_opp8_pg"] = d["s_to_after_opp8_count"] / gp
    out["c_opp_run8_pg"] = d["s_opp_run8_count"] / gp
    out["c_to_per_opp8run"] = (d["s_to_after_opp8_count"] + 0.5) / (d["s_opp_run8_count"] + 1.0)
    out["c_avg_run_before_to"] = d["s_run_before_to_sum"] / d["s_to_count"].replace(0, np.nan)
    out["c_avg_opp_run_before_to"] = d["s_opp_run_before_sum"] / d["s_to_count"].replace(0, np.nan)
    out["c_challenges_pg"] = d["s_challenge_count"] / gp
    out["c_challenge_overturn_rate"] = (d["s_challenge_overturn_count"] + 0.5) / (d["s_challenge_count"] + 1.0)
    out["c_post_caller_next_rate"] = (d["s_post_next_sum"] + 0.5) / (d["s_post_next_n"] + 1.0)
    out["c_post_opp2_pts"] = d["s_post_opp2_sum"] / d["s_post_opp2_n"].replace(0, np.nan)
    out["c_post_caller2_pts"] = d["s_post_caller2_sum"] / d["s_post_caller2_n"].replace(0, np.nan)
    out["c_post_net2"] = d["s_post_net2_sum"] / d["s_post_net2_n"].replace(0, np.nan)
    out["c_late_to_pg"] = d["s_late_to_count"] / gp
    return out


def build_prior_features(tg):
    df = tg.copy()
    df["gid"] = df["gid"].astype(str)
    df["team"] = df["team"].map(norm_team)
    df["opp"] = df["opp"].map(norm_team)
    df["date_et"] = df["date_et"].astype(str).str[:10]
    df = df.sort_values(["season", "team", "date_et", "gid"]).reset_index(drop=True)
    g = df.groupby(["season", "team"], sort=False)
    for c in RAW_COLS:
        df["s_" + c] = g[c].cumsum() - df[c]
    df["prior_gp"] = g.cumcount()
    feat = _derive_feat(df, df["prior_gp"])
    mask = df["prior_gp"] < MIN_PRIOR_GAMES
    for f in FEAT_NAMES:
        feat["c_" + f] = feat["c_" + f].where(~mask)
    out = pd.concat([df[["gid", "team", "opp", "date_et", "season", "prior_gp"]], feat], axis=1)
    return out


def build_frozen_features(tg):
    t = tg[tg["season"] == "2025-26"].copy()
    t["team"] = t["team"].map(norm_team)
    sums = t.groupby("team")[RAW_COLS].sum().reset_index()
    gp = t.groupby("team").size().rename("prior_gp").reset_index()
    d = sums.merge(gp, on="team", how="left")
    for c in RAW_COLS:
        d["s_" + c] = d[c]
    feat = _derive_feat(d, d["prior_gp"])
    return pd.concat([d[["team", "prior_gp"]], feat], axis=1).reset_index(drop=True)


def attach_coach_by_game(base, feat, gid_col="gid", team_col="team", opp_col="opp"):
    b = base.copy()
    b["_gid"] = b[gid_col].astype(str)
    b["_team"] = b[team_col].map(norm_team)
    b["_opp"] = b[opp_col].map(norm_team)
    f = feat.copy()
    f["gid"] = f["gid"].astype(str)
    f["team"] = f["team"].map(norm_team)
    own_cols = ["c_" + x for x in FEAT_NAMES]
    own = f[["gid", "team", "prior_gp"] + own_cols].rename(columns={
        "gid": "_gid", "team": "_team", "prior_gp": "own_prior_gp",
        **{f"c_{x}": f"own_{x}" for x in FEAT_NAMES}})
    b = b.merge(own, on=["_gid", "_team"], how="left")
    opp = f[["gid", "team", "prior_gp"] + own_cols].rename(columns={
        "gid": "_gid", "team": "_opp", "prior_gp": "opp_prior_gp",
        **{f"c_{x}": f"opp_{x}" for x in FEAT_NAMES}})
    b = b.merge(opp, on=["_gid", "_opp"], how="left")
    return b.drop(columns=["_gid", "_team", "_opp"])


def attach_coach_frozen(base, frozen, team_col="team", opp_col="opp"):
    b = base.copy()
    b["_team"] = b[team_col].map(norm_team)
    b["_opp"] = b[opp_col].map(norm_team)
    f = frozen.copy()
    f["team"] = f["team"].map(norm_team)
    own_cols = ["c_" + x for x in FEAT_NAMES]
    own = f[["team", "prior_gp"] + own_cols].rename(columns={
        "team": "_team", "prior_gp": "own_prior_gp",
        **{f"c_{x}": f"own_{x}" for x in FEAT_NAMES}})
    opp = f[["team", "prior_gp"] + own_cols].rename(columns={
        "team": "_opp", "prior_gp": "opp_prior_gp",
        **{f"c_{x}": f"opp_{x}" for x in FEAT_NAMES}})
    b = b.merge(own, on=["_team"], how="left")
    b = b.merge(opp, on=["_opp"], how="left")
    return b.drop(columns=["_team", "_opp"])


def add_star_interactions(df):
    if "star" not in df.columns:
        df["star"] = 0
    st = pd.to_numeric(df["star"], errors="coerce").fillna(0.0)
    for n in H2_NAMES:
        df[f"star_x_own_{n}"] = st * pd.to_numeric(df.get(f"own_{n}", 0.0), errors="coerce")
    df["star_x_opp_post_net2"] = st * pd.to_numeric(df.get("opp_post_net2", 0.0), errors="coerce")
    df["star_x_opp_post_opp2_pts"] = st * pd.to_numeric(df.get("opp_post_opp2_pts", 0.0), errors="coerce")
    return df


def get_model_cols(variant, ctrl, star_ok=True):
    own = lambda names: [f"own_{n}" for n in names]
    opp = lambda names: [f"opp_{n}" for n in names]
    if variant == "M_PARENT":
        return list(ctrl)
    if variant == "M_H1":
        return list(ctrl) + own(H1_NAMES) + opp(H1_NAMES)
    if variant == "M_H2":
        return list(ctrl) + own(H2_NAMES) + opp(H2_NAMES)
    if variant == "M_STAR":
        base = list(ctrl) + own(H2_NAMES) + opp(H2_NAMES)
        return base + (STAR_INTER_OWN + STAR_INTER_OPP if star_ok else [])
    if variant == "M_CHAL":
        return list(ctrl) + own(CHAL_NAMES) + opp(CHAL_NAMES)
    if variant in ("M_COMBINED", "M_PLACEBO"):
        base = list(ctrl) + own(FEAT_NAMES) + opp(FEAT_NAMES)
        return base + (STAR_INTER_OWN + STAR_INTER_OPP if star_ok else [])
    if variant in U_VARIANTS:
        f = U_VARIANTS[variant]
        return list(ctrl) + [f"own_{f}", f"opp_{f}"]
    raise KeyError(variant)


def _permute_cols(df, cols, seed):
    rng = np.random.default_rng(seed)
    out = df[cols].copy()
    for c in cols:
        out[c] = out[c].to_numpy()[rng.permutation(len(out))]
    return out


def fit_predict_props(df_train, df_test, ctrl, variant, label, star_ok=True):
    cols = [c for c in get_model_cols(variant, ctrl, star_ok)
            if c in df_train.columns and c in df_test.columns]
    if not cols or len(df_train) < 50 or len(df_test) == 0:
        return np.full(len(df_test), np.nan)
    if variant == "M_PLACEBO":
        Xtr = _permute_cols(df_train, cols, _seed_label(label + "_tr", SEED)).apply(pd.to_numeric, errors="coerce")
        Xte = _permute_cols(df_test, cols, _seed_label(label + "_te", SEED)).apply(pd.to_numeric, errors="coerce")
    else:
        Xtr = df_train[cols].apply(pd.to_numeric, errors="coerce")
        Xte = df_test[cols].apply(pd.to_numeric, errors="coerce")
    ytr = pd.to_numeric(df_train["outcome"], errors="coerce").to_numpy(float)
    mask = np.isfinite(ytr)
    if mask.sum() < 50:
        return np.full(len(df_test), np.nan)
    model = fit_offset(Xtr.to_numpy(float)[mask], ytr[mask],
                       logit_p(df_train["p_market"].to_numpy(float)[mask]))
    p = predict_offset(model, Xte.to_numpy(float), logit_p(df_test["p_market"].to_numpy(float)))
    return np.clip(p, 0.005, 0.995)


def score_cell(df, p_model, fold, variant, family, panel, market_stat, scope):
    y = pd.to_numeric(df["outcome"], errors="coerce").to_numpy(float)
    pm = pd.to_numeric(df["p_market"], errors="coerce").to_numpy(float)
    p = np.clip(pd.to_numeric(pd.Series(p_model), errors="coerce").to_numpy(float), 0.005, 0.995)
    mask = np.isfinite(y) & np.isfinite(pm) & np.isfinite(p)
    if mask.sum() < MIN_CELL_N:
        return None
    d2 = df.loc[mask]
    y, pm, p = y[mask], pm[mask], p[mask]
    gid = d2["gid"].astype(str).to_numpy()
    date = d2["date"].astype(str).to_numpy()
    cell_id = f"{fold}|{panel}|{variant}|{scope}|{market_stat}"
    brier_m = float(np.mean((pm - y) ** 2))
    brier_n = float(np.mean((p - y) ** 2))
    delta = (pm - y) ** 2 - (p - y) ** 2
    ci_g, p_g = cluster_boot(delta, gid, cell_id + "_bg")
    ci_d, p_d = cluster_boot(delta, date, cell_id + "_bd")
    pg = [x for x in (p_g, p_d) if x is not None]
    p_cons = max(pg) if pg else None
    ll_m_vec = logloss_vec(pm, y)
    ll_n_vec = logloss_vec(p, y)
    dll = ll_m_vec - ll_n_vec
    ci_lg, p_lg = cluster_boot(dll, gid, cell_id + "_lg")
    ci_ld, p_ld = cluster_boot(dll, date, cell_id + "_ld")
    plg = [x for x in (p_lg, p_ld) if x is not None]
    return {
        "cell": cell_id, "fold": fold, "variant": variant, "family": family,
        "panel": panel, "market_stat": market_stat, "scope": scope,
        "n": int(len(y)), "brier_market": brier_m, "brier_model": brier_n,
        "dBrier_improve": brier_m - brier_n,
        "ci_brier_gid": ci_g, "ci_brier_date": ci_d,
        "p_gid": p_g, "p_date": p_d, "p_brier": p_cons,
        "dLogLoss_improve": float(np.mean(dll)),
        "ci_ll_gid": ci_lg, "ci_ll_date": ci_ld,
        "p_ll_gid": p_lg, "p_ll_date": p_ld, "p_ll": max(plg) if plg else None,
        "logloss_market": float(np.mean(ll_m_vec)), "logloss_model": float(np.mean(ll_n_vec)),
    }


def roi_arm(df, p_model, fold, variant, family, panel, market_stat, scope):
    y = pd.to_numeric(df["outcome"], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(df["ask"], errors="coerce").to_numpy(float)
    p = np.clip(pd.to_numeric(pd.Series(p_model), errors="coerce").to_numpy(float), 0.005, 0.995)
    ask = np.clip(ask, 0.0, 1.0)
    fee = fee_ceil(ask)
    cost = ask + fee
    mask = np.isfinite(y) & np.isfinite(ask) & np.isfinite(p) & (ask > 0) & (ask < 1)
    d2 = df.loc[mask]
    y, ask, p, fee, cost = y[mask], ask[mask], p[mask], fee[mask], cost[mask]
    sel = p > cost
    cell_id = f"{fold}|{panel}|{variant}|{scope}|{market_stat}|ROI"
    base = {"cell": cell_id, "fold": fold, "family": family, "variant": variant,
            "panel": panel, "market_stat": market_stat, "scope": scope,
            "arm": "EDGE_SELECT", "n_total": int(len(y))}
    if int(sel.sum()) < MIN_BETS:
        base.update({"n": int(sel.sum()), "insufficient": True, "roi": None,
                     "ci_gid": [None, None], "ci_date": [None, None], "p_gid": None,
                     "p_date": None, "p_cons": None, "ci_pos": False,
                     "staked_dollars": 0.0, "pnl_dollars": 0.0, "avg_stake": None})
        return base
    profit = y[sel] - cost[sel]
    res = cluster_boot_roi(profit, cost[sel], d2["gid"].astype(str).to_numpy()[sel],
                           d2["date"].astype(str).to_numpy()[sel], cell_id)
    res.update(base)
    res["insufficient"] = False
    res["n"] = int(sel.sum())
    res["avg_ask"] = float(np.mean(ask[sel]))
    return res


def _drop_nov(df, col="date"):
    mmdd = df[col].astype(str).str[5:10]
    return df[~mmdd.isin(["11-28", "11-29"])].copy()


def _merge_star(df, cache, fn):
    sf = pd.read_parquet(cache / fn)
    sf["pid"] = sf["pid"].astype(str)
    df["pid"] = df["pid"].astype(str)
    df = df.merge(sf[["pid", "star", "prior_ppg", "prior_gp", "prior_min"]], on="pid", how="left")
    for c in ["star", "prior_ppg", "prior_gp", "prior_min"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
    return df


def build_hist_props_panel(cache):
    h = pd.read_parquet(cache / "hist_props_2526.parquet")
    h = h[h["season"] == "2025-26"].copy()
    h["gid"] = h["gid"].astype(str)
    h["pid"] = h["pid"].astype(str)
    h["team"] = h["team"].map(norm_team)
    h["opp"] = h["opp"].map(norm_team)
    h["date"] = h["date"].astype(str).str[:10]
    h["outcome"] = pd.to_numeric(h["over"], errors="coerce")
    h["p_market"] = pd.to_numeric(h["nv_over"], errors="coerce")
    h["ask"] = pd.to_numeric(h["po"], errors="coerce")
    h = _drop_nov(h)
    h = h[(h["min"] > 0) & (h["spread"] <= SPREAD_MAX) & (h["ask"] > 0) & (h["ask"] < 1)]
    h = _merge_star(h, cache, "star_flags_2526.parquet")
    tg = pd.read_parquet(cache / "pbp_team_game.parquet")
    feat = build_prior_features(tg)
    h = attach_coach_by_game(h, feat, "gid", "team", "opp")
    h["own_prior_gp"] = pd.to_numeric(h["own_prior_gp"], errors="coerce").fillna(0)
    h["opp_prior_gp"] = pd.to_numeric(h["opp_prior_gp"], errors="coerce").fillna(0)
    elig = h[(h["own_prior_gp"] >= MIN_PRIOR_GAMES) & (h["opp_prior_gp"] >= MIN_PRIOR_GAMES)].copy()
    elig = elig[elig["own_to_per_opp8run"].notna() & elig["opp_to_per_opp8run"].notna()].copy()
    elig = add_star_interactions(elig)
    audit = {
        "raw_rows": int(len(h)), "eligible_rows": int(len(elig)),
        "eligible_games": int(elig["gid"].nunique()), "eligible_dates": int(elig["date"].nunique()),
        "star_share": float(elig["star"].mean()) if len(elig) else 0.0,
        "own_feat_known_share": float(elig["own_to_per_opp8run"].notna().mean()) if len(elig) else 0.0,
        "date_min": str(elig["date"].min()) if len(elig) else None,
        "date_max": str(elig["date"].max()) if len(elig) else None,
    }
    return h, elig, feat, audit


def build_f3_props_panel(cache, frozen):
    f = pd.read_parquet(cache / "f3_props_dec2026.parquet")
    bm = pd.read_parquet(cache / "box_2627_map.parquet")
    bm["nk"] = bm["nk"].map(norm_name)
    bm["date"] = bm["date_bx"].astype(str).str[:10]
    bm["team"] = bm["team"].map(norm_team)
    bm["opp"] = bm["opp"].map(norm_team)
    bm["gid"] = bm["gid"].astype(str)
    bm["pid"] = bm["pid"].astype(str)
    bm = bm.drop_duplicates(["date", "team", "nk"])
    f["kgid"] = f["gid"].astype(str)
    f = f.drop(columns=["gid"])
    f["nk"] = f["player"].map(norm_name)
    f["team"] = f["team"].map(norm_team)
    f["date"] = f["date"].astype(str).str[:10]
    match = f.merge(bm[["date", "team", "nk", "gid", "pid", "opp"]],
                    on=["date", "team", "nk"], how="left")
    matched = match[match["pid"].notna()].copy()
    matched["outcome"] = pd.to_numeric(matched["hit"], errors="coerce")
    matched["p_market"] = pd.to_numeric(matched["yes_mid"], errors="coerce")
    matched["ask"] = pd.to_numeric(matched["ask"], errors="coerce")
    matched = _drop_nov(matched)
    matched = matched[(matched["spread"] <= SPREAD_MAX) & (matched["ask"] > 0) & (matched["ask"] < 1) & matched["outcome"].notna()]
    matched = _merge_star(matched, cache, "star_flags_2627.parquet")
    matched = attach_coach_frozen(matched, frozen, "team", "opp")
    matched = add_star_interactions(matched)
    known = matched["own_to_per_opp8run"].notna() & matched["opp_to_per_opp8run"].notna()
    matched = matched[known].copy()
    audit = {
        "raw_rows": int(len(f)), "matched_rows": int(len(match[match["pid"].notna()])),
        "featured_rows": int(len(matched)),
        "match_rate": float(len(match[match["pid"].notna()]) / max(len(f), 1)),
        "dates": int(matched["date"].nunique()), "games": int(matched["gid"].nunique()),
        "star_share": float(matched["star"].mean()) if len(matched) else 0.0,
        "coach_known_share": float(known.mean()) if len(match) else 0.0,
        "date_min": str(matched["date"].min()) if len(matched) else None,
        "date_max": str(matched["date"].max()) if len(matched) else None,
        "by_stat": {str(k): int(v) for k, v in matched["stat"].value_counts().items()},
    }
    return matched, audit


def _scope_mask(df, scope):
    if scope == "ALL":
        return pd.Series(True, index=df.index)
    if scope == "STAR":
        return pd.to_numeric(df["star"], errors="coerce").fillna(0) >= 1
    if scope == "STAR_PTS":
        return (df["stat"].astype(str) == "pts") & (pd.to_numeric(df["star"], errors="coerce").fillna(0) >= 1)
    return pd.Series(True, index=df.index)


def eval_props_cells(test, fold, panel, score_family, roi_family):
    cells, rois = [], []
    stats = sorted(test["stat"].astype(str).unique())
    for v in CORE_PROPS:
        if f"p_{v}" not in test.columns:
            continue
        for scope in ["ALL", "STAR", "STAR_PTS"]:
            m = _scope_mask(test, scope)
            sub = test.loc[m]
            c = score_cell(sub, sub[f"p_{v}"], fold, v, score_family, panel, "POOLED", scope)
            if c:
                cells.append(c)
            rois.append(roi_arm(sub, sub[f"p_{v}"], fold, v, roi_family, panel, "POOLED", scope))
        for st in stats:
            sub = test[test["stat"].astype(str) == st]
            if len(sub) < MIN_CELL_N:
                continue
            c = score_cell(sub, sub[f"p_{v}"], fold, v, score_family, panel, st, "ALL")
            if c:
                cells.append(c)
            rois.append(roi_arm(sub, sub[f"p_{v}"], fold, v, roi_family, panel, st, "ALL"))
    for v in U_VARIANTS:
        if f"p_{v}" not in test.columns:
            continue
        c = score_cell(test, test[f"p_{v}"], fold, v, score_family, panel, "POOLED", "ALL")
        if c:
            cells.append(c)
        rois.append(roi_arm(test, test[f"p_{v}"], fold, v, roi_family, panel, "POOLED", "ALL"))
    return cells, rois


def run_props_s2526(hist_elig, audit):
    dates = sorted(hist_elig["date"].astype(str).unique())
    cut = dates[int(len(dates) * 0.55)] if len(dates) >= 4 else dates[-1]
    train = hist_elig[hist_elig["date"].astype(str) < cut].copy()
    test = hist_elig[hist_elig["date"].astype(str) >= cut].copy()
    variants = CORE_PROPS + list(U_VARIANTS)
    for v in variants:
        test[f"p_{v}"] = np.nan
        for st in sorted(test["stat"].astype(str).unique()):
            tr = train[train["stat"].astype(str) == st]
            m = test["stat"].astype(str) == st
            if len(tr) < 50 or int(m.sum()) == 0:
                continue
            test.loc[m, f"p_{v}"] = fit_predict_props(tr, test.loc[m], CTRL_PROPS, v, f"S2526|{st}|{v}")
    cells, rois = eval_props_cells(test, "S2526", "nba_props_2526_wf", "hist_score", "hist_roi")
    tr_g = set(train["gid"].astype(str)); te_g = set(test["gid"].astype(str))
    audit = dict(audit)
    audit.update({"cut_date": cut, "train_rows": int(len(train)), "test_rows": int(len(test)),
                  "train_dates": int(train["date"].nunique()), "test_dates": int(test["date"].nunique()),
                  "gid_overlap": int(len(tr_g & te_g))})
    return test, cells, rois, audit


def run_props_f3(f3_panel, hist_elig, audit):
    test = f3_panel.copy()
    variants = CORE_PROPS + list(U_VARIANTS)
    for v in variants:
        test[f"p_{v}"] = np.nan
        for st in sorted(test["stat"].astype(str).unique()):
            tr = hist_elig[hist_elig["stat"].astype(str) == st]
            m = test["stat"].astype(str) == st
            if len(tr) < 50 or int(m.sum()) == 0:
                continue
            test.loc[m, f"p_{v}"] = fit_predict_props(tr, test.loc[m], CTRL_F3, v, f"F3|{st}|{v}")
    cells, rois = eval_props_cells(test, "F3", "f3_nba_props_dec2026", "f3_score", "f3_roi")
    return test, cells, rois, audit


def build_totals_panels(cache, feat_prior, frozen):
    t = pd.read_parquet(cache / "totals_panel.parquet")
    t["gid"] = t["gid"].astype(str)
    t["date"] = t["date_et"].astype(str).str[:10]
    t["home_team"] = t["home_team"].map(norm_team)
    t["away_team"] = t["away_team"].map(norm_team)
    t["outcome"] = pd.to_numeric(t["y"], errors="coerce")
    t["p_market"] = pd.to_numeric(t["p_market"], errors="coerce")
    t["ask"] = pd.to_numeric(t["ask"], errors="coerce")
    t["spread_home"] = pd.to_numeric(t["spread_home"], errors="coerce").fillna(0.0)
    t = _drop_nov(t)
    t = t[(t["spread"] <= SPREAD_MAX) & (t["ask"] > 0) & (t["ask"] < 1) & t["outcome"].notna()]
    t25 = t[t["season"] == "2025-26"].copy()
    t25["team"] = t25["home_team"]; t25["opp"] = t25["away_team"]
    t25 = attach_coach_by_game(t25, feat_prior, "gid", "team", "opp")
    t25["own_prior_gp"] = pd.to_numeric(t25["own_prior_gp"], errors="coerce").fillna(0)
    t25["opp_prior_gp"] = pd.to_numeric(t25["opp_prior_gp"], errors="coerce").fillna(0)
    t25e = t25[(t25["own_prior_gp"] >= MIN_PRIOR_GAMES) & (t25["opp_prior_gp"] >= MIN_PRIOR_GAMES)
               & t25["own_to_per_opp8run"].notna() & t25["opp_to_per_opp8run"].notna()].copy()
    t26 = t[t["season"] == "2026-27"].copy()
    t26["team"] = t26["home_team"]; t26["opp"] = t26["away_team"]
    t26 = attach_coach_frozen(t26, frozen, "team", "opp")
    t26e = t26[t26["own_to_per_opp8run"].notna() & t26["opp_to_per_opp8run"].notna()].copy()
    audit = {
        "raw_rows": int(len(t)), "s2526_eligible": int(len(t25e)), "f3_eligible": int(len(t26e)),
        "s2526_games": int(t25e["gid"].nunique()), "f3_games": int(t26e["gid"].nunique()),
        "s2526_dates": int(t25e["date"].nunique()), "f3_dates": int(t26e["date"].nunique()),
    }
    return t25e, t26e, audit


def _totals_long(df):
    fcols = [c for c in df.columns if c.startswith("own_") or c.startswith("opp_")]
    home = df.copy()
    home["team"] = df["home_team"]
    home["opp"] = df["away_team"]
    home["is_home"] = 1
    home["tt_line"] = pd.to_numeric(df["home_tt_line"], errors="coerce")
    home["resid"] = pd.to_numeric(df["home_resid"], errors="coerce")
    away = df.copy()
    away["team"] = df["away_team"]
    away["opp"] = df["home_team"]
    away["is_home"] = 0
    away["tt_line"] = pd.to_numeric(df["away_tt_line"], errors="coerce")
    away["resid"] = pd.to_numeric(df["away_resid"], errors="coerce")
    for c in fcols:
        if c.startswith("own_"):
            away[c] = df["opp_" + c[4:]].to_numpy()
        else:
            away[c] = df["own_" + c[4:]].to_numpy()
    return pd.concat([home, away], ignore_index=True)


def _ols_fit_pred(train, test, cols, target):
    cols = [c for c in cols if c in train.columns and c in test.columns]
    Xtr = train[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    ytr = pd.to_numeric(train[target], errors="coerce").to_numpy(float)
    m = np.isfinite(ytr)
    if m.sum() < 50 or len(test) == 0:
        return np.full(len(test), np.nan)
    model = _ols_fit(Xtr[m], ytr[m], l2=1e-3)
    Xte = test[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    return _ols_pred(model, Xte)


def _resid_cell(test, pred_base, pred_cand, target, fold, label, scope="ALL"):
    y = pd.to_numeric(test[target], errors="coerce").to_numpy(float)
    pb = np.asarray(pred_base, float); pc = np.asarray(pred_cand, float)
    m = np.isfinite(y) & np.isfinite(pb) & np.isfinite(pc)
    if m.sum() < MIN_CELL_N:
        return None
    d2 = test.loc[m]
    y, pb, pc = y[m], pb[m], pc[m]
    eb = (y - pb) ** 2; ec = (y - pc) ** 2
    delta = eb - ec
    ci_g, p_g = cluster_boot(delta, d2["gid"].astype(str), label + "_g")
    ci_d, p_d = cluster_boot(delta, d2["date"].astype(str), label + "_d")
    ps = [x for x in (p_g, p_d) if x is not None]
    return {"cell": f"{fold}|{label}|{scope}", "fold": fold, "family": "residual",
            "panel": "totals_resid", "variant": "M_COMBINED", "scope": scope,
            "n": int(len(y)), "mse_base": float(np.mean(eb)), "mse_cand": float(np.mean(ec)),
            "dMSE_improve": float(np.mean(delta)), "ci_gid": ci_g, "ci_date": ci_d,
            "p_gid": p_g, "p_date": p_d, "p": max(ps) if ps else None}


def run_residual_fold(train, test, fold):
    cells = []
    # game total residual
    tr = train.copy(); te = test.copy()
    tr["tot_resid"] = pd.to_numeric(tr["actual_total"], errors="coerce") - pd.to_numeric(tr["total_line"], errors="coerce")
    te["tot_resid"] = pd.to_numeric(te["actual_total"], errors="coerce") - pd.to_numeric(te["total_line"], errors="coerce")
    pb = _ols_fit_pred(tr, te, CTRL_TOT, "tot_resid")
    pc = _ols_fit_pred(tr, te, CTRL_TOT + [f"own_{x}" for x in FEAT_NAMES] + [f"opp_{x}" for x in FEAT_NAMES], "tot_resid")
    c = _resid_cell(te, pb, pc, "tot_resid", fold, "resid_total_game", "ALL")
    if c:
        cells.append(c)
    # team total residual long
    ltr = _totals_long(tr); lte = _totals_long(te)
    base_cols = ["tt_line", "total_line", "spread_home", "is_home"]
    cand_cols = base_cols + [f"own_{x}" for x in FEAT_NAMES] + [f"opp_{x}" for x in FEAT_NAMES]
    pb = _ols_fit_pred(ltr, lte, base_cols, "resid")
    pc = _ols_fit_pred(ltr, lte, cand_cols, "resid")
    for sc, mask in [("ALL", lte["is_home"].notna()), ("HOME", lte["is_home"] == 1),
                     ("AWAY", lte["is_home"] == 0)]:
        sub = lte.loc[mask]
        c = _resid_cell(sub, pb[mask.to_numpy()], pc[mask.to_numpy()], "resid", fold, "resid_team_total", sc)
        if c:
            cells.append(c)
    return cells


def run_totals_fold(train, test, fold, panel, score_family, roi_family):
    test = test.copy()
    variants = CORE_TOT + list(U_VARIANTS)
    for v in variants:
        test[f"p_{v}"] = fit_predict_props(train, test, CTRL_TOT, v, f"{fold}|{panel}|{v}", star_ok=False)
    cells, rois = [], []
    for v in variants:
        c = score_cell(test, test[f"p_{v}"], fold, v, score_family, panel, "totals", "ALL")
        if c:
            cells.append(c)
        rois.append(roi_arm(test, test[f"p_{v}"], fold, v, roi_family, panel, "totals", "ALL"))
    res_cells = run_residual_fold(train, test, fold)
    return test, cells, rois, res_cells


def run_persistence(tg):
    from scipy.stats import pearsonr
    metrics = {
        "to_pg": lambda g: float(g["to_count"].mean()),
        "to_per_opp8run": lambda g: float((g["to_after_opp8_count"].sum() + 0.5) / (g["opp_run8_count"].sum() + 1.0)),
        "avg_run_before_to": lambda g: float(g["run_before_to_sum"].sum() / max(g["to_count"].sum(), 1)),
        "challenges_pg": lambda g: float(g["challenge_count"].mean()),
        "challenge_overturn_rate": lambda g: float((g["challenge_overturn_count"].sum() + 0.5) / (g["challenge_count"].sum() + 1.0)),
        "post_caller_next_rate": lambda g: float((g["post_next_sum"].sum() + 0.5) / (g["post_next_n"].sum() + 1.0)),
        "post_opp2_pts": lambda g: float(g["post_opp2_sum"].sum() / max(g["post_opp2_n"].sum(), 1)),
        "post_net2": lambda g: float(g["post_net2_sum"].sum() / max(g["post_net2_n"].sum(), 1)),
        "late_to_pg": lambda g: float(g["late_to_count"].mean()),
    }
    cells = []
    for season in ["2025-26", "2026-27"]:
        sub = tg[tg["season"] == season].copy()
        sub["date_et"] = sub["date_et"].astype(str).str[:10]
        sub = sub.sort_values(["date_et", "gid"])
        pairs = {k: ([], []) for k in metrics}
        for team, grp in sub.groupby("team"):
            n = len(grp)
            if n < 10:
                continue
            h = n // 2
            a, b = grp.iloc[:h], grp.iloc[h:]
            for k, fn in metrics.items():
                pairs[k][0].append(fn(a)); pairs[k][1].append(fn(b))
        for k in metrics:
            x, y = np.asarray(pairs[k][0], float), np.asarray(pairs[k][1], float)
            m = np.isfinite(x) & np.isfinite(y)
            if m.sum() < 8:
                continue
            try:
                r, p = pearsonr(x[m], y[m])
            except Exception:
                r, p = np.nan, np.nan
            cells.append({"cell": f"{season}|persistence|{k}", "fold": season,
                          "family": "mechanism", "panel": "persistence", "variant": k,
                          "scope": "TEAM_HALF_SPLIT", "n": int(m.sum()),
                          "r": float(r), "p": float(p) if np.isfinite(p) else None})
    return cells


def run_timeout_mechanism(cache, feat_prior, frozen):
    te = pd.read_parquet(cache / "pbp_timeout_events.parquet")
    te["gid"] = te["gid"].astype(str)
    te["team"] = te["team"].map(norm_team)
    te["opp"] = te["opp"].map(norm_team)
    te["date"] = te["date_et"].astype(str).str[:10]
    te = _drop_nov(te)
    for c in ["margin", "period", "clock_sec", "elapsed", "opp_run_before", "run_before",
              "to_after_opp8", "q4_plus", "post_caller_next", "post_caller2_pts",
              "post_opp2_pts", "post_net2"]:
        te[c] = pd.to_numeric(te[c], errors="coerce")
    te25 = te[te["season"] == "2025-26"].copy()
    te25 = attach_coach_by_game(te25, feat_prior, "gid", "team", "opp")
    te25["own_prior_gp"] = pd.to_numeric(te25["own_prior_gp"], errors="coerce").fillna(0)
    te25 = te25[(te25["own_prior_gp"] >= MIN_PRIOR_GAMES) & te25["own_post_net2"].notna()].copy()
    te26 = te[te["season"] == "2026-27"].copy()
    te26 = attach_coach_frozen(te26, frozen, "team", "opp")
    te26 = te26[te26["own_post_net2"].notna()].copy()
    controls = ["margin", "period", "clock_sec", "elapsed", "opp_run_before", "run_before",
                "to_after_opp8", "q4_plus"]
    cand = controls + [f"own_{x}" for x in H2_NAMES]
    targets = ["post_caller_next", "post_caller2_pts", "post_opp2_pts", "post_net2"]
    cells = []
    dates = sorted(te25["date"].unique())
    cut = dates[int(len(dates) * 0.60)] if len(dates) >= 4 else dates[-1]
    tr25 = te25[te25["date"] < cut]
    te25_test = te25[te25["date"] >= cut]
    for target in targets:
        for fold, tr, ts in [("S2526", tr25, te25_test), ("F3", te25, te26)]:
            tr_ = tr[pd.to_numeric(tr[target], errors="coerce").notna()].copy()
            ts_ = ts[pd.to_numeric(ts[target], errors="coerce").notna()].copy()
            if len(tr_) < 100 or len(ts_) < MIN_CELL_N:
                continue
            pb = _ols_fit_pred(tr_, ts_, controls, target)
            pc = _ols_fit_pred(tr_, ts_, cand, target)
            c = _resid_cell(ts_, pb, pc, target, fold, "timeout_events", "ALL")
            if c:
                c["family"] = "mechanism"; c["panel"] = "timeout_events"; c["variant"] = "M_H2"
                c["target"] = target
                c["cell"] = f"{fold}|timeout_events|{target}|ALL"
                cells.append(c)
    audit = {"events_2025_26_eligible": int(len(te25)), "events_2026_27_eligible": int(len(te26)),
             "cut_date": cut, "train_events": int(len(tr25)), "test_events": int(len(te25_test)),
             "post_caller_next_mean": float(te["post_caller_next"].mean()),
             "post_net2_mean": float(te["post_net2"].mean())}
    return cells, audit


def run_late_pts_mechanism(cache, feat_prior, frozen):
    pl = pd.read_parquet(cache / "pbp_player_late.parquet")
    tg = pd.read_parquet(cache / "pbp_team_game.parquet")
    opp_map = tg[["gid", "team", "opp"]].copy()
    opp_map["gid"] = opp_map["gid"].astype(str)
    opp_map["team"] = opp_map["team"].map(norm_team)
    opp_map["opp"] = opp_map["opp"].map(norm_team)
    pl["gid"] = pl["gid"].astype(str)
    pl["pid"] = pl["pid"].astype(str)
    pl["team"] = pl["team"].map(norm_team)
    pl["date"] = pl["date_et"].astype(str).str[:10]
    pl = pl.merge(opp_map.drop_duplicates(["gid", "team"]), on=["gid", "team"], how="left")
    pl["late_pts"] = pd.to_numeric(pl["late_pts"], errors="coerce")
    pl = _drop_nov(pl)
    p25 = pl[pl["season"] == "2025-26"].copy()
    p25 = _merge_star(p25, cache, "star_flags_2526.parquet")
    p25 = attach_coach_by_game(p25, feat_prior, "gid", "team", "opp")
    p25["own_prior_gp"] = pd.to_numeric(p25["own_prior_gp"], errors="coerce").fillna(0)
    p25 = p25[(p25["own_prior_gp"] >= MIN_PRIOR_GAMES) & p25["own_post_net2"].notna()].copy()
    p26 = pl[pl["season"] == "2026-27"].copy()
    p26 = _merge_star(p26, cache, "star_flags_2627.parquet")
    p26 = attach_coach_frozen(p26, frozen, "team", "opp")
    p26 = p26[p26["own_post_net2"].notna()].copy()
    p25 = add_star_interactions(p25); p26 = add_star_interactions(p26)
    controls = ["star", "prior_ppg", "prior_gp"]
    cand = controls + [f"own_{x}" for x in H2_NAMES] + STAR_INTER_OWN + STAR_INTER_OPP
    dates = sorted(p25["date"].unique())
    cut = dates[int(len(dates) * 0.55)] if len(dates) >= 4 else dates[-1]
    tr25 = p25[p25["date"] < cut]; te25 = p25[p25["date"] >= cut]
    cells = []
    for fold, tr, ts in [("S2526", tr25, te25), ("F3", p25, p26)]:
        tr_ = tr[pd.to_numeric(tr["late_pts"], errors="coerce").notna()].copy()
        ts_ = ts[pd.to_numeric(ts["late_pts"], errors="coerce").notna()].copy()
        if len(tr_) < 100 or len(ts_) < MIN_CELL_N:
            continue
        pb = _ols_fit_pred(tr_, ts_, controls, "late_pts")
        pc = _ols_fit_pred(tr_, ts_, cand, "late_pts")
        for sc in ["ALL", "STAR"]:
            m = _scope_mask(ts_, sc)
            if int(m.sum()) < MIN_CELL_N:
                continue
            c = _resid_cell(ts_.loc[m], pb[m.to_numpy()], pc[m.to_numpy()], "late_pts", fold,
                            "late_pts_pbp", sc)
            if c:
                c["family"] = "mechanism"; c["panel"] = "pbp_player_late"; c["variant"] = "M_STAR"
                c["cell"] = f"{fold}|pbp_player_late|{sc}|ALL"
                cells.append(c)
    audit = {"rows_2025_26_eligible": int(len(p25)), "rows_2026_27_eligible": int(len(p26)),
             "star_share_2526": float(p25["star"].mean()) if len(p25) else 0.0,
             "star_share_2627": float(p26["star"].mean()) if len(p26) else 0.0,
             "cut_date": cut, "late_pts_mean": float(pl["late_pts"].mean())}
    return cells, audit


def apply_multiplicity_result(cells, rois, residual_cells, mech_cells):
    score_tests = [c for c in cells if c.get("p_brier") is not None]
    if score_tests:
        qb = bh_q([c["p_brier"] for c in score_tests])
        qhb = holm_adj([c["p_brier"] for c in score_tests])
        ql = bh_q([c.get("p_ll") for c in score_tests])
        qhl = holm_adj([c.get("p_ll") for c in score_tests])
        for c, a, b, d, e in zip(score_tests, qb, qhb, ql, qhl):
            c["q_brier"] = float(a); c["q_holm_brier"] = float(b)
            c["q_ll"] = float(d); c["q_holm_ll"] = float(e)
    roi_tests = [r for r in rois if not r.get("insufficient") and r.get("p_cons") is not None]
    if roi_tests:
        qr = bh_q([r["p_cons"] for r in roi_tests])
        qhr = holm_adj([r["p_cons"] for r in roi_tests])
        for r, a, b in zip(roi_tests, qr, qhr):
            r["q_roi"] = float(a); r["q_holm_roi"] = float(b)
    rm_tests = [c for c in (residual_cells + mech_cells) if c.get("p") is not None]
    if rm_tests:
        qm = bh_q([c["p"] for c in rm_tests])
        qhm = holm_adj([c["p"] for c in rm_tests])
        for c, a, b in zip(rm_tests, qm, qhm):
            c["q_rm"] = float(a); c["q_holm_rm"] = float(b)
    return {"n_tests": int(len(score_tests)), "n_bh_le_005": int(sum(1 for c in score_tests if c.get("q_brier") is not None and c["q_brier"] <= 0.05)),
            "n_holm_le_005": int(sum(1 for c in score_tests if c.get("q_holm_brier") is not None and c["q_holm_brier"] <= 0.05)),
            "n_ll_bh_le_005": int(sum(1 for c in score_tests if c.get("q_ll") is not None and c["q_ll"] <= 0.05)),
            "n_roi_tests": int(len(roi_tests)),
            "n_roi_bh_le_005": int(sum(1 for r in roi_tests if r.get("q_roi") is not None and r["q_roi"] <= 0.05)),
            "n_roi_holm_le_005": int(sum(1 for r in roi_tests if r.get("q_holm_roi") is not None and r["q_holm_roi"] <= 0.05)),
            "n_resid_mech_tests": int(len(rm_tests)),
            "n_resid_mech_bh_le_005": int(sum(1 for c in rm_tests if c.get("q_rm") is not None and c["q_rm"] <= 0.05))}


def _ci_pos(ci):
    return bool(ci and ci[0] is not None and np.isfinite(ci[0]) and ci[0] > 0)


def cell_pass(c):
    if not c:
        return False
    return bool(c.get("dBrier_improve", 0) > 0 and _ci_pos(c.get("ci_brier_gid"))
                and _ci_pos(c.get("ci_brier_date")) and c.get("dLogLoss_improve", 0) > 0
                and _ci_pos(c.get("ci_ll_gid")) and _ci_pos(c.get("ci_ll_date"))
                and c.get("q_brier") is not None and c["q_brier"] <= 0.05
                and c.get("q_ll") is not None and c["q_ll"] <= 0.05)


def roi_pass(ro):
    return bool((not ro.get("insufficient")) and ro.get("ci_pos") and ro.get("n", 0) >= MIN_BETS
                and ro.get("q_roi") is not None and ro["q_roi"] <= 0.05
                and ro.get("q_holm_roi") is not None and ro["q_holm_roi"] <= 0.05)


def compute_verdict(cells, rois, cov, f3_audit):
    cov_gate = bool(cov.get("coverage_gate_15dates_23klegs"))
    panel_gate = bool(f3_audit.get("dates", 0) >= MIN_F3_DATES and f3_audit.get("featured_rows", 0) >= 2000)
    f3_gate = cov_gate and panel_gate
    score_pass = [c["cell"] for c in cells if cell_pass(c)]
    roi_pass_list = [r["cell"] for r in rois if roi_pass(r)]
    fixed_folds = {"F1": "INCONCLUSIVE (no 2023-24 PBP timeout/challenge source)",
                   "F2": "INCONCLUSIVE (no 2024-25 PBP timeout/challenge source)"}
    edge = bool(score_pass and roi_pass_list and f3_gate and False)  # fixed F1+F2 unavailable
    deployable_fix = False
    if not cov_gate or not panel_gate:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "INCONCLUSIVE"  # primary fixed split F1/F2 require absent PBP seasons
    avail = "NO EDGE" if (not score_pass and not roi_pass_list) else "PASS_CANDIDATE_AVAILABLE_FOLDS_ONLY"
    return {"verdict": verdict, "edge": edge, "deployable_fix": deployable_fix,
            "fixed_folds": fixed_folds, "s2526_available": True, "f3_gate": f3_gate,
            "coverage_gate": cov_gate, "f3_panel_dates_gate": panel_gate,
            "score_pass": score_pass, "roi_pass": roi_pass_list,
            "available_folds_verdict": avail,
            "verdict_basis": "Overall INCONCLUSIVE because fixed primary folds F1/F2 require PBP timeout/challenge data that do not exist before 2025-26; available S2526 internal walk-forward and F3 Dec-2026 panels are reported separately.",
            "fail_closed": True}


def _primary_frame(df, fold, variant):
    p = pd.to_numeric(df[f"p_{variant}"], errors="coerce")
    out = pd.DataFrame({
        "fold": fold, "sport": "NBA", "stat": df["stat"].astype(str).to_numpy(),
        "date": df["date"].astype(str).to_numpy(), "gid": df["gid"].astype(str).to_numpy(),
        "player": df["player"].astype(str).to_numpy() if "player" in df.columns else "",
        "team": df["team"].astype(str).to_numpy(), "opp": df["opp"].astype(str).to_numpy(),
        "line": pd.to_numeric(df["line"], errors="coerce").to_numpy(),
        "side": "over" if fold == "S2526" else "yes",
        "p_model": p.to_numpy(), "p_market": pd.to_numeric(df["p_market"], errors="coerce").to_numpy(),
        "p_b1": pd.to_numeric(df["p_market"], errors="coerce").to_numpy() if fold == "S2526" else np.nan,
        "kalshi_mid": pd.to_numeric(df["yes_mid"], errors="coerce").to_numpy() if fold == "F3" else np.nan,
        "ask": pd.to_numeric(df["ask"], errors="coerce").to_numpy(),
        "outcome": pd.to_numeric(df["outcome"], errors="coerce").to_numpy(),
        "variant": variant,
        "ticker": df["ticker"].astype(str).to_numpy() if "ticker" in df.columns else "",
    })
    out = out[np.isfinite(out["p_model"])].reset_index(drop=True)
    return out


def stage_eval():
    cache = CACHE
    if os.environ.get("AGENT37_INPUT_DIR"):
        inp = Path(os.environ["AGENT37_INPUT_DIR"])
        cands = [inp / "cache", inp]
        for c in cands:
            if (c / "pbp_team_game.parquet").exists():
                cache = c; break
        if cache == CACHE:
            hits = list(inp.rglob("pbp_team_game.parquet"))
            if hits:
                cache = hits[0].parent
    outdir = Path(os.environ["AGENT37_OUTPUT_DIR"]) if os.environ.get("AGENT37_OUTPUT_DIR") else cache
    outdir.mkdir(parents=True, exist_ok=True)
    log(f"eval start cache={cache} outdir={outdir}")
    prep_audit = json.loads((cache / "prep_audit.json").read_text()) if (cache / "prep_audit.json").exists() else {}
    cov = prep_audit.get("f3_coverage", {})
    tg = pd.read_parquet(cache / "pbp_team_game.parquet")
    feat = build_prior_features(tg)
    frozen = build_frozen_features(tg)
    log("eval props: S2526 internal WF + F3 frozen")
    h_all, hist_elig, feat, hist_audit = build_hist_props_panel(cache)
    h_test, hist_cells, hist_roi, hist_audit = run_props_s2526(hist_elig, hist_audit)
    f3_panel, f3_audit = build_f3_props_panel(cache, frozen)
    f3_test, f3_cells, f3_roi, f3_audit = run_props_f3(f3_panel, hist_elig, f3_audit)
    log(f"eval props cells hist={len(hist_cells)} f3={len(f3_cells)} f3_rows={len(f3_test)}")
    log("eval totals: market cells + residual + team totals")
    t25, t26, tot_audit = build_totals_panels(cache, feat, frozen)
    tdates = sorted(t25["date"].astype(str).unique())
    tcut = tdates[int(len(tdates) * 0.55)] if len(tdates) >= 4 else tdates[-1]
    t_tr25 = t25[t25["date"].astype(str) < tcut].copy()
    t_te25 = t25[t25["date"].astype(str) >= tcut].copy()
    tot_h_test, tot_h_cells, tot_h_roi, tot_h_res = run_totals_fold(t_tr25, t_te25, "S2526", "nba_totals_2526_wf", "hist_score", "hist_roi")
    tot_f_test, tot_f_cells, tot_f_roi, tot_f_res = run_totals_fold(t25, t26, "F3", "nba_totals_f3", "f3_score", "f3_roi")
    tot_audit.update({"cut_date": tcut, "s2526_train_rows": int(len(t_tr25)), "s2526_test_rows": int(len(t_te25)),
                      "train_gid_overlap": int(len(set(t_tr25["gid"]) & set(t_te25["gid"])))})
    log("eval mechanism: persistence + timeout events + PBP late scoring")
    persist_cells = run_persistence(tg)
    timeout_cells, timeout_audit = run_timeout_mechanism(cache, feat, frozen)
    late_cells, late_audit = run_late_pts_mechanism(cache, feat, frozen)
    hist_cells_all = hist_cells + tot_h_cells
    f3_cells_all = f3_cells + tot_f_cells
    residual_cells = tot_h_res + tot_f_res
    mech_cells = persist_cells + timeout_cells + late_cells
    rois_all = hist_roi + tot_h_roi + f3_roi + tot_f_roi
    mult = apply_multiplicity_result(hist_cells_all + f3_cells_all, rois_all, residual_cells, mech_cells)
    verdict = compute_verdict(hist_cells_all + f3_cells_all, rois_all, cov, f3_audit)
    # choose strongest core prop variant per available fold at pooled ALL scope
    def pick(fold, panel):
        cand = {c["variant"]: float(c["dBrier_improve"]) for c in hist_cells_all + f3_cells_all
                if c.get("fold") == fold and c.get("panel") == panel and c.get("scope") == "ALL"
                and c.get("market_stat") == "POOLED" and c.get("variant") in ("M_H1", "M_H2", "M_STAR", "M_CHAL", "M_COMBINED")}
        return max(cand.items(), key=lambda kv: kv[1])[0] if cand else "M_COMBINED"
    prim_h = pick("S2526", "nba_props_2526_wf")
    prim_f = pick("F3", "f3_nba_props_dec2026")
    ph = _primary_frame(h_test, "S2526", prim_h)
    pf = _primary_frame(f3_test, "F3", prim_f)
    pp = pd.concat([ph, pf], ignore_index=True)
    preds_path = outdir / "primary_preds.parquet"
    pp.to_parquet(preds_path, index=False)
    log(f"eval primary variants hist={prim_h} f3={prim_f} preds_rows={len(pp)}")
    result = {
        "study": STUDY, "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script": Path(__file__).name, "verdict": verdict["verdict"], "gates": verdict,
        "params": {"seed": SEED, "B_boot": B_BOOT, "taker_rate": TAKER, "spread_max": SPREAD_MAX,
                   "min_cell_n": MIN_CELL_N, "min_bets": MIN_BETS, "min_prior_games": MIN_PRIOR_GAMES,
                   "nov_excl": sorted(NOV_EXCL), "folds": FOLDS, "new_variables": NEW_SINGLE},
        "prep_audit": prep_audit, "hist_audit": hist_audit, "f3_coverage": cov,
        "f3_panels_audit": f3_audit, "totals_audit": tot_audit,
        "hist_cells": hist_cells_all, "f3_cells": f3_cells_all,
        "hist_roi": hist_roi + tot_h_roi, "f3_roi": f3_roi + tot_f_roi,
        "residual_cells": residual_cells, "mechanism": {"cells": mech_cells,
            "timeout_audit": timeout_audit, "late_pts_audit": late_audit},
        "multiplicity": mult, "primary": {"hist_variant": prim_h, "f3_variant": prim_f},
        "preds": {"rows": int(len(pp)), "by_fold": {str(k): int(v) for k, v in pp["fold"].value_counts().items()},
                  "cols": list(pp.columns)},
    }
    (outdir / "eval_result.json").write_text(json.dumps(clean(result), indent=1))
    log(f"eval done verdict={verdict['verdict']} available={verdict['available_folds_verdict']} "
        f"score_cells={len(hist_cells_all) + len(f3_cells_all)} roi={len(rois_all)} "
        f"bh={mult['n_bh_le_005']} holm={mult['n_holm_le_005']}")
    return result


def _find_eval_dir():
    cands = []
    if os.environ.get("FBQ783_EVAL_DIR"):
        cands.append(Path(os.environ["FBQ783_EVAL_DIR"]))
    cands += [WORK / "agent37_eval", WORK, CACHE]
    for d in cands:
        try:
            if d.exists():
                hits = list(d.rglob("eval_result.json"))
                if hits:
                    return hits[0].parent
        except Exception:
            continue
    return None


def run_frozen_verification(pred_df, variant_id):
    log("frozen_evaluator + blind_recompute on primary F3 predictions")
    out = {"ran": False}
    names = ("f3_preds_tmp.csv", "f3_eval_tmp.json", "f3_claim_tmp.json")
    WORK.mkdir(parents=True, exist_ok=True)
    try:
        pred_path = WORK / names[0]; eval_path = WORK / names[1]; claim_path = WORK / names[2]
        pred_df.to_csv(pred_path, index=False)
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pred_path),
               "--study-id", STUDY, "--variant-id", variant_id, "--family", "fbq783_coach_timeout_stoppage",
               "--status", "discard", "--stake", "dollar", "--liquidity", "taker",
               "--fee-series", "standard", "--bootstrap", str(B_BOOT), "--no-log",
               "--out", str(eval_path)]
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        out["frozen_returncode"] = int(cp.returncode)
        out["frozen_stderr_tail"] = cp.stderr[-400:]
        if eval_path.exists():
            rawj = json.loads(eval_path.read_text())
            met = rawj.get("metrics", rawj)
            out["ran"] = True
            out["metrics"] = met
            claim = {k: met.get(k) for k in ("n", "brier", "log_loss", "roi_post_fee",
                                             "brier_model", "brier_market") if met.get(k) is not None}
            claim_path.write_text(json.dumps(claim))
            cp2 = subprocess.run(
                [sys.executable, str(BLIND_RECOMP), "--preds", str(pred_path), "--claimed",
                 str(claim_path), "--tol", "0.02", "--min-n", "40", "--stake", "dollar",
                 "--liquidity", "taker", "--fee-series", "standard", "--json"],
                capture_output=True, text=True, timeout=900)
            bj = {}
            try:
                if cp2.stdout.strip():
                    bj = json.loads(cp2.stdout)
            except Exception:
                try:
                    bj = json.loads(cp2.stdout.strip().splitlines()[-1])
                except Exception:
                    bj = {}
            out["blind"] = {"returncode": int(cp2.returncode), "result": bj.get("result"),
                            "reproduction_ok": bj.get("reproduction_ok"),
                            "promotion_edge": bj.get("promotion_edge"),
                            "stdout_tail": (cp2.stdout or "")[-600:],
                            "stderr_tail": (cp2.stderr or "")[-300:]}
    except Exception as exc:
        out["error"] = str(exc)[:300]
    finally:
        for nm in names:
            try:
                p = WORK / nm
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        out["tmp_files_deleted"] = not any((WORK / nm).exists() for nm in names)
    return out


def _fnum(x, nd=4):
    try:
        if x is None or not np.isfinite(float(x)):
            return "NA"
        return f"{float(x):.{nd}f}"
    except Exception:
        return "NA"


def _fmt_ci(ci, nd=4):
    try:
        if not ci or ci[0] is None or ci[1] is None:
            return "NA"
        return f"[{float(ci[0]):.{nd}f},{float(ci[1]):.{nd}f}]"
    except Exception:
        return "NA"


def _money(x):
    try:
        return f"${float(x):,.2f}"
    except Exception:
        return "NA"


def render_markdown(result):
    L = []
    g = result["gates"]; m = result["multiplicity"]; cov = result["f3_coverage"]
    ha = result["hist_audit"]; fa = result["f3_panels_audit"]; ta = result["totals_audit"]
    fz = result.get("frozen_verification") or {}
    L.append(f"# {STUDY}: Coach Timeout/Challenge Tendencies and Scoring Response After Stoppages")
    L.append("")
    L.append(f"**Verdict: {result['verdict']}** (overall fixed primary split; EDGE={g['edge']}, "
             f"DEPLOYABLE_FIX={g['deployable_fix']}). Available-fold verdict: **{g['available_folds_verdict']}**.")
    L.append("")
    L.append("## Strongest counterargument first")
    L.append("- Timeout and challenge timing is driven by game state (score margin, clock, opponent run size) and coaching style is confounded with team-season roster and opponent quality. Local PBP timeout/challenge events exist only for 2025-26 and 2026-27, so the fixed F1/F2 folds cannot be evaluated; the strongest claim here is only association in available seasons, not a causal or deployable edge.")
    L.append("")
    L.append("## Hypothesis & fixed split")
    L.append("- H1: coaches differ persistently in calling timeouts to stop opponent runs and in challenge frequency; teams with run-stopping coaches allow smaller opponent runs, lowering total variance.")
    L.append("- H2: after a timeout the calling team scores on the next possession at a coach-dependent rate, shifting late-game player scoring.")
    L.append("- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen 2025-26 fit -> 2026-27 YTD Dec-2026 real Kalshi player asks. **F1 and F2 are INCONCLUSIVE**: PBP timeout/challenge fields do not exist before 2025-26 (PBP games 2025-26=1,235; 2026-27 YTD=344), and substituting seasons is forbidden.")
    L.append("- Available evidence: S2526 = strict chronological within-2025-26 walk-forward (expanding strictly-prior coach tendencies, min 8 prior team games); F3 = frozen full-2025-26 coach tendencies evaluated on 2026-27 totals/team totals and Dec-2026 real Kalshi asks (17 raw ET dates / 13,519 NBA YES legs; featured matched rows below). Coach identity = team-season proxy (no coach-id field in local NBA tables).")
    L.append("")
    L.append("## Guardrails & coverage")
    L.append(f"- Real-vig sources only: fs_nba_base nv_over/po consensus_main (spread <=0.05, min>0, Nov 28-29 excluded); translated_main_fair rows used=0 (audited fs_parlay_legs NBA price sources: {result['prep_audit'].get('parlay_nba_price_sources')}); exact ceil taker fee ceil(7*p*(1-p))/100; DNP/scalar excluded.")
    L.append(f"- S2526 props eligible rows={ha['eligible_rows']:,} games={ha['eligible_games']} dates={ha['eligible_dates']} star_share={_fnum(ha['star_share'],3)} cut={ha.get('cut_date')} train_rows={ha.get('train_rows'):,} test_rows={ha.get('test_rows'):,} train/test gid overlap={ha.get('gid_overlap')}.")
    L.append(f"- F3 coverage: quote_time_log pregame ET dates={cov.get('quote_time_log_pregame_et_dates')}, all-sport YES legs={cov.get('yes_legs'):,}, YES dates={cov.get('yes_dates')}, results_scalar_rows={cov.get('results_scalar_rows')}, coverage gate 15+ dates & 23k+ legs={cov.get('coverage_gate_15dates_23klegs')}. F3 NBA props raw YES legs={fa['raw_rows']:,}, matched={fa.get('matched_rows'):,} match_rate={_fnum(fa.get('match_rate'),3)}, featured={fa['featured_rows']:,}, dates={fa['dates']}, games={fa['games']}, star_share={_fnum(fa['star_share'],3)}, dates={fa.get('date_min')}..{fa.get('date_max')}.")
    L.append(f"- Totals panels: {ta} (real-vig closing consensus totals from Odds API game_snapshots; no NBA Kalshi total/spread settlement tickers exist in results.jsonl, so F3 Kalshi-total baseline is unavailable and totals are secondary/residual only).")
    L.append("")
    L.append("## S2526 within-season chronological walk-forward (vs real-vig close B1)")
    L.append("| Cell | n | dBrier | CI_gid | CI_date | q_BH | q_Holm | dLogLoss | q_LL |")
    L.append("|---|---:|---:|---|---|---:|---:|---:|---:|")
    for c in result["hist_cells"]:
        if c.get("panel") != "nba_props_2526_wf" or c.get("scope") != "ALL" or c.get("market_stat") != "POOLED" or c.get("variant") == "M_PARENT":
            continue
        L.append(f"| {c['variant']} | {c['n']:,} | {_fnum(c['dBrier_improve'],5)} | {_fmt_ci(c['ci_brier_gid'],5)} | {_fmt_ci(c['ci_brier_date'],5)} | {_fnum(c.get('q_brier'))} | {_fnum(c.get('q_holm_brier'))} | {_fnum(c['dLogLoss_improve'],5)} | {_fnum(c.get('q_ll'))} |")
    L.append("")
    L.append("## F3 Dec-2026 real Kalshi asks (vs Kalshi mid)")
    L.append("| Cell | n | dBrier | CI_gid | CI_date | q_BH | q_Holm | dLogLoss | q_LL |")
    L.append("|---|---:|---:|---|---|---:|---:|---:|---:|")
    for c in result["f3_cells"]:
        if c.get("panel") != "f3_nba_props_dec2026" or c.get("scope") != "ALL" or c.get("market_stat") != "POOLED" or c.get("variant") == "M_PARENT":
            continue
        L.append(f"| {c['variant']} | {c['n']:,} | {_fnum(c['dBrier_improve'],5)} | {_fmt_ci(c['ci_brier_gid'],5)} | {_fmt_ci(c['ci_brier_date'],5)} | {_fnum(c.get('q_brier'))} | {_fnum(c.get('q_holm_brier'))} | {_fnum(c['dLogLoss_improve'],5)} | {_fnum(c.get('q_ll'))} |")
    L.append("")
    L.append("## New stoppage variables (strict WF OOS, pooled ALL scope)")
    L.append("| Candidate | S2526 dBrier (q) | F3 dBrier (q) |")
    L.append("|---|---:|---:|")
    for uv in U_VARIANTS:
        ch = next((c for c in result["hist_cells"] if c.get("variant") == uv and c.get("panel") == "nba_props_2526_wf" and c.get("scope") == "ALL"), None)
        cf = next((c for c in result["f3_cells"] if c.get("variant") == uv and c.get("panel") == "f3_nba_props_dec2026" and c.get("scope") == "ALL"), None)
        L.append(f"| {uv} | {_fnum(ch['dBrier_improve'],5) if ch else 'NA'} ({_fnum(ch.get('q_brier')) if ch else 'NA'}) | {_fnum(cf['dBrier_improve'],5) if cf else 'NA'} ({_fnum(cf.get('q_brier')) if cf else 'NA'}) |")
    L.append("")
    L.append("## Totals/team-totals residuals and H1/H2 mechanisms")
    L.append("| Cell | n | dImprove | CI_gid | CI_date | p | q_BH |")
    L.append("|---|---:|---:|---|---|---:|---:|")
    for c in result["residual_cells"] + result["mechanism"]["cells"]:
        val = c.get("dMSE_improve", c.get("dBrier_improve", c.get("r")))
        L.append(f"| {c['cell']} | {c['n']} | {_fnum(val,5)} | {_fmt_ci(c.get('ci_gid'))} | {_fmt_ci(c.get('ci_date'))} | {_fnum(c.get('p'))} | {_fnum(c.get('q_rm'))} |")
    L.append("")
    L.append("## Taker ROI at real asks (EDGE_SELECT: p_model > ask+fee; >=50 bets)")
    L.append("| Cell | n | ROI | CI_gid | CI_date | staked$ | PnL$ |")
    L.append("|---|---:|---:|---|---|---:|---:|")
    shown = 0
    for r in result.get("all_roi", result.get("hist_roi", []) + result.get("f3_roi", [])):
        if r.get("insufficient"):
            continue
        if r.get("variant") not in ("M_COMBINED", "M_STAR", "M_H1", "M_H2", "M_CHAL"):
            continue
        L.append(f"| {r['cell']} | {r['n']} | {_fnum(r.get('roi'))} | {_fmt_ci(r.get('ci_gid'))} | {_fmt_ci(r.get('ci_date'))} | {_money(r.get('staked_dollars'))} | {_money(r.get('pnl_dollars'))} |")
        shown += 1
        if shown >= 24:
            break
    if shown == 0:
        L.append("| (no ROI arm reached 50 selected bets) | 0 | NA | NA | NA | $0.00 | $0.00 |")
    L.append("")
    L.append("## Multiplicity & gates")
    L.append(f"- Formal score tests={m['n_tests']}, BH<=0.05={m['n_bh_le_005']}, Holm<=0.05={m['n_holm_le_005']}, logloss BH<=0.05={m['n_ll_bh_le_005']}; ROI tests={m['n_roi_tests']}, ROI BH<=0.05={m['n_roi_bh_le_005']}, ROI Holm<=0.05={m['n_roi_holm_le_005']}; residual/mechanism tests={m['n_resid_mech_tests']}, BH<=0.05={m['n_resid_mech_bh_le_005']}.")
    L.append(f"- Gates: coverage={g['coverage_gate']}, F3 panel dates={g['f3_panel_dates_gate']}, F3 gate={g['f3_gate']}, fixed folds={g['fixed_folds']}, score_pass={g['score_pass']}, roi_pass={g['roi_pass']}, available_folds_verdict={g['available_folds_verdict']}.")
    L.append(f"- Frozen verification: ran={fz.get('ran')} frozen_returncode={fz.get('frozen_returncode')} metrics_n={(fz.get('metrics') or {}).get('n')} brier={(fz.get('metrics') or {}).get('brier')} log_loss={(fz.get('metrics') or {}).get('log_loss')} roi_post_fee={(fz.get('metrics') or {}).get('roi_post_fee')} blind_result={(fz.get('blind') or {}).get('result')} reproduction_ok={(fz.get('blind') or {}).get('reproduction_ok')} temp_deleted={fz.get('tmp_files_deleted')}. Frozen baseline is real ask (YES legs), not Kalshi mid; dual-baseline gate is computed in the tables above.")
    L.append("")
    L.append("## Artifacts & hygiene")
    pm = result.get("preds", {})
    L.append(f"- Script: `research/freebuff_runs/{Path(__file__).name}`; metrics: `{OUT_JSON.name}`; report: `{OUT_MD.name}`.")
    L.append(f"- Primary OOS predictions: `{pm.get('path','')}` rows={pm.get('rows')} by_fold={pm.get('by_fold')}; deleted_after_frozen={pm.get('deleted_after_frozen')} (non-winner disk hygiene; intermediate cache/work dir removed={result.get('work_cleanup',{}).get('work_removed')}).")
    L.append("- Read-only parquet/pkl/jsonl inputs; zero SQLite writes; no live wiring/API/bets/secrets; no git commit or push. No maker-ROI claim.")
    return "\n".join(L) + "\n"


def append_master(result):
    if not MASTER.exists():
        return False
    g = result["gates"]; m = result["multiplicity"]; cov = result["f3_coverage"]; fa = result["f3_panels_audit"]
    fz = result.get("frozen_verification") or {}
    pad = result.get("f3_roi") or []
    best = None
    for r in pad:
        if not r.get("insufficient") and r.get("roi") is not None and r.get("variant") == result["primary"]["f3_variant"]:
            if best is None or r["roi"] > best["roi"]:
                best = r
    lines = [
        f"1. **Verdict: {result['verdict']}** (EDGE={g['edge']}, DEPLOYABLE_FIX={g['deployable_fix']}); available-folds verdict={g['available_folds_verdict']}; F1/F2 INCONCLUSIVE because no PBP timeout/challenge events exist before 2025-26; fixed-split primary cannot be satisfied and no substitution was made.",
        f"2. **Available evidence:** S2526 within-2025-26 strict chronological WF (eligible props rows={result['hist_audit']['eligible_rows']:,}, games={result['hist_audit']['eligible_games']}, date_min={result['hist_audit'].get('date_min')}, date_max={result['hist_audit'].get('date_max')}, gid_overlap={result['hist_audit'].get('gid_overlap')}); F3 Dec-2026 real Kalshi asks NBA props featured={fa['featured_rows']:,} rows/{fa['dates']} ET dates/{fa['games']} games, Kalshi mid baseline; coverage gate={cov.get('coverage_gate_15dates_23klegs')} (all-sport YES legs={cov.get('yes_legs'):,}, dates={cov.get('yes_dates')}).",
        f"3. **Testing & guardrails:** H1 totals/team-totals residuals + H2 post-timeout scoring and PBP late-game player scoring + {len(NEW_SINGLE)} new stoppage variables; B=2000 gid/ET-date clustered bootstrap; formal score tests={m['n_tests']} BH<=0.05={m['n_bh_le_005']} Holm<=0.05={m['n_holm_le_005']}; ROI tests={m['n_roi_tests']} BH<=0.05={m['n_roi_bh_le_005']}; real-vig consensus_main/real Kalshi asks only (translated_main_fair rows used=0), spread<=0.05, exact ceil fee, Nov28-29 excluded, ET slate dates, scalar/DNP excluded; no maker-ROI claim.",
        f"4. **Verdict detail / strongest counterargument:** overall INCONCLUSIVE is fail-closed because required fixed F1/F2 PBP seasons are absent; available S2526+F3 show no cell passing dual-baseline score/ROI gates (score_pass={g['score_pass']}, roi_pass={g['roi_pass']}); timeout timing is game-state driven and coach identity is a team-season proxy. Frozen evaluator ran={fz.get('ran')} n={((fz.get('metrics') or {}).get('n'))} brier={((fz.get('metrics') or {}).get('brier'))} roi_post_fee={((fz.get('metrics') or {}).get('roi_post_fee'))} blind_result={((fz.get('blind') or {}).get('result'))} reproduction_ok={((fz.get('blind') or {}).get('reproduction_ok'))} tmp_deleted={fz.get('tmp_files_deleted')}.",
        f"5. **Artifacts:** `research/freebuff_runs/{Path(__file__).name}`, `{OUT_JSON.name}`, `{OUT_MD.name}`, `{result.get('preds',{}).get('path','')}` ({result.get('preds',{}).get('rows',0):,} rows; deleted after frozen verification per non-winner disk hygiene); read-only parquet/pkl/jsonl inputs, zero SQLite writes, no live wiring/API/bets/secrets, no git commit or push.",
        "",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended MASTER_FINDINGS summary")
    return True


def stage_finalize():
    log("finalize start")
    evdir = _find_eval_dir()
    if evdir is None:
        raise FileNotFoundError("eval_result.json not found; run --stage eval (or provide FBQ783_EVAL_DIR)")
    result = json.loads((evdir / "eval_result.json").read_text())
    pp = pd.read_parquet(evdir / "primary_preds.parquet")
    log(f"loaded eval from {evdir} preds_rows={len(pp)}")
    all_roi = result.get("hist_roi", []) + result.get("f3_roi", [])
    result["all_roi"] = all_roi
    # write required OOS preds CSV before frozen verification
    out_pred_path = untracked_path(OUT_PREDS)
    pp.to_csv(out_pred_path, index=False)
    result["preds"]["path"] = out_pred_path.name
    result["preds"]["rows"] = int(len(pp))
    log(f"wrote OOS preds {out_pred_path.name} rows={len(pp)}")
    # frozen on real Kalshi ask (YES legs)
    prim_f = result.get("primary", {}).get("f3_variant", "M_COMBINED")
    f3p = pp[pp["fold"].astype(str) == "F3"].copy()
    f3_frozen = pd.DataFrame({
        "outcome": pd.to_numeric(f3p["outcome"], errors="coerce").astype(int).to_numpy(),
        "p_market": pd.to_numeric(f3p["ask"], errors="coerce").to_numpy(float),
        "p_model": np.clip(pd.to_numeric(f3p["p_model"], errors="coerce"), 0.005, 0.995).to_numpy(float),
        "date": f3p["date"].astype(str).to_numpy(), "gid": f3p["gid"].astype(str).to_numpy(),
        "split": "F3", "ticker": f3p["ticker"].astype(str).to_numpy(),
        "series": f3p["stat"].astype(str).to_numpy(),
    })
    f3_frozen = f3_frozen[np.isfinite(f3_frozen["p_model"])].reset_index(drop=True)
    frozen = run_frozen_verification(f3_frozen, f"F3_primary_{prim_f}")
    result["frozen_verification"] = frozen
    # disk hygiene: delete non-winner preds + intermediate work/cache
    deleted = False
    try:
        if result.get("verdict") != "EDGE" and result.get("gates", {}).get("deployable_fix") is not True:
            if out_pred_path.exists():
                out_pred_path.unlink(); deleted = True
    except Exception:
        pass
    result["preds"]["deleted_after_frozen"] = deleted
    work_removed = False
    try:
        import shutil
        if WORK.exists():
            shutil.rmtree(WORK); work_removed = True
        plog = HERE / "_fbq783_work_prep.log"
        if plog.exists():
            plog.unlink()
    except Exception:
        pass
    result["work_cleanup"] = {"work_removed": work_removed}
    result["finalized_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    md_path = untracked_path(OUT_MD)
    json_path = untracked_path(OUT_JSON)
    md_path.write_text(render_markdown(result))
    json_path.write_text(json.dumps(clean(result), indent=1))
    appended = append_master(result)
    result["master_append"] = {"appended": appended}
    log(f"finalize done verdict={result['verdict']} md={md_path.name} json={json_path.name} "
        f"preds_deleted={deleted} master_appended={appended}")
    print(json.dumps(clean({
        "verdict": result["verdict"], "gates": {k: v for k, v in result["gates"].items() if k in
            ("edge", "deployable_fix", "available_folds_verdict", "coverage_gate", "f3_gate", "score_pass", "roi_pass")},
        "multiplicity": result["multiplicity"], "primary": result.get("primary"),
        "frozen_ran": frozen.get("ran"), "frozen_metrics_n": (frozen.get("metrics") or {}).get("n"),
        "blind_result": (frozen.get("blind") or {}).get("result"),
        "reproduction_ok": (frozen.get("blind") or {}).get("reproduction_ok"),
        "preds_deleted": deleted, "work_removed": work_removed,
        "json": json_path.name, "md": md_path.name, "master_appended": appended}), indent=2))
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="all", choices=["prep", "eval", "finalize", "all"])
    a = ap.parse_args()
    if a.stage in ("prep", "all"):
        stage_prep()
    if a.stage in ("eval", "all") and "stage_eval" in globals():
        stage_eval()
    if a.stage in ("finalize", "all") and "stage_finalize" in globals():
        stage_finalize()
