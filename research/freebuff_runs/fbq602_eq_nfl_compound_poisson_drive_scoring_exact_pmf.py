#!/usr/bin/env python3
"""FBQ-602: NFL Exact Compound-Poisson Drive-Scoring PMF
(Drives x {0,3,6,7,8} Points/Drive) for Exact Score, Alt-Spread & Alt-Total Pricing.

Research only. Zero live wiring, zero bets/orders/API calls, no credential reads.
Read-only derived parquet/csv only; read-only SQLite URI (?mode=ro) audit only.
All new files stay inside research/freebuff_runs/. Intermediate prediction dumps
are deleted after frozen_evaluator.py / blind_recompute.py run.

Model
-----
For each team-game: expected drives lambda_g,t (causal PBP/nfl_week prior + fitted
Poisson regression) and drive-outcome multinomial p_g,t over {0,3,6,7,8} points
(punt/TO=0, FG=3, missed-XP TD=6, TD+XP=7, TD+2pt=8). The team score PMF is the
exact compound-Poisson discrete distribution
    G(z) = exp(lambda * (sum_k p_k z^k - 1))
evaluated on unit roots and inverted with an exact discrete FFT (no Monte Carlo).
Home+away score -> total PMF; home-away score -> margin PMF via FFT convolution.
This preserves exact NFL key-number mass at 3/6/7/10/14 with zero simulation noise.

Baselines
---------
B1_market_close: closing line location + training-fold empirical discrete residual
histogram (preserves key numbers; never a Gaussian strawman). F3 also compared
head-to-head vs real Kalshi mid. Historical Kalshi mid for NFL 2023-2025 does not
exist locally (quote_time_log begins 2026-12-03), reported as a structural gap.
No translated_main_fair rows are ever used.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression, PoissonRegressor

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STUDY = "FBQ-602"
STEM = "fbq602_eq_nfl_compound_poisson_drive_scoring_exact_pmf"
OUT_SCRIPT = HERE / f"{STEM}.py"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq602_work"
VERIFY = HERE / "verify_study_evidence.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
MAKER_SIM = HERE / "maker_fill_simulator.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
GAMES_CSV = ROOT / "data/raw/nfl_games.csv"
WEEK_GLOB = str(ROOT / "data/raw/nfl_week_*.csv")
PBP_DIR = ROOT / "research/nfl_specialist/ns9_cos028/raw"
ODDS_HIST = ROOT / "data/odds_hist.db"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"

SEED = 6022026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 10
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
F3_SERIES = ["KXNFLSPREAD", "KXNFLTOTAL"]
FOLDS_CORE = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
FOLDS_MULTI = [
    {"name": "M1", "train": ["2020-21"], "test": "2021-22"},
    {"name": "M2", "train": ["2020-21", "2021-22"], "test": "2022-23"},
    {"name": "M3", "train": ["2020-21", "2021-22", "2022-23"], "test": "2023-24"},
    {"name": "M4", "train": ["2020-21", "2021-22", "2022-23", "2023-24"], "test": "2024-25"},
    {"name": "M5", "train": ["2020-21", "2021-22", "2022-23", "2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST_PBP = ["2023-24", "2024-25", "2025-26"]
SMAP = {2020: "2020-21", 2021: "2021-22", 2022: "2022-23", 2023: "2023-24",
        2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}

CATS = [0, 3, 6, 7, 8]
RATE_NAMES = ["p0", "p3", "p6", "p7", "p8"]
FFT_M = 512
FFT_PAD = 1024
TOT_GRID = np.arange(0, 201)
MARG_GRID = np.arange(-120, 121)
D_GRID = np.arange(-80.0, 80.01, 0.5)
ALT_OFFSETS = [int(k) for k in range(-12, 13) if k != 0]
SPREAD_LINES = np.arange(1.5, 15.0, 1.0)
BANDS_H = [("all_alt", None, None), ("band35_70", 0.35, 0.70), ("band75_90", 0.75, 0.90)]
BANDS_F3 = [("35_70", 0.35, 0.70), ("75_90", 0.75, 0.90)]

BASE_FEATS = ["own_dr_pg", "opp_dr_pg", "own_plays_pg", "opp_allow_plays_pg",
              "own_pass_rate", "opp_allow_pass_rate", "dome", "bad_weather",
              "wind10", "cold_le32", "rest_diff", "div_game"]
RATE_FEATS = ["own_p0", "own_p3", "own_p7", "own_p8", "opp_p0", "opp_p3",
              "opp_p7", "opp_p8", "lg_p0", "lg_p3", "lg_p7", "lg_p8"]
CREATIVE_FEATS = ["two_pt_lg", "two_pt_team", "pace_x_pass", "two_pt_x_dome",
                  "pass_mismatch", "to_mismatch", "opp_scoring_allowed", "dome_x_pass"]
X_LAM_BASE = BASE_FEATS + ["own_p7", "opp_p7"]
X_MULT_BASE = BASE_FEATS + RATE_FEATS

NFL_CODE = {"ARI": "ARI", "ATL": "ATL", "BAL": "BAL", "BUF": "BUF", "CAR": "CAR",
            "CHI": "CHI", "CIN": "CIN", "CLE": "CLE", "DAL": "DAL", "DEN": "DEN",
            "DET": "DET", "GB": "GB", "HOU": "HOU", "IND": "IND", "JAC": "JAX",
            "KC": "KC", "LV": "LV", "LAC": "LAC", "LAR": "LA", "MIA": "MIA",
            "MIN": "MIN", "NE": "NE", "NO": "NO", "NYG": "NYG", "NYJ": "NYJ",
            "PHI": "PHI", "PIT": "PIT", "SF": "SF", "SEA": "SEA", "TB": "TB",
            "TEN": "TEN", "WAS": "WSH"}
TITLE_TO_ABBR = {
    "Arizona": "ARI", "Atlanta": "ATL", "Baltimore": "BAL", "Buffalo": "BUF",
    "Carolina": "CAR", "Chicago": "CHI", "Cincinnati": "CIN", "Cleveland": "CLE",
    "Dallas": "DAL", "Denver": "DEN", "Detroit": "DET", "Green Bay": "GB",
    "Houston": "HOU", "Indianapolis": "IND", "Jacksonville": "JAX",
    "Kansas City": "KC", "Las Vegas": "LV", "Los Angeles C": "LAC",
    "Los Angeles R": "LA", "Miami": "MIA", "Minnesota": "MIN",
    "New England": "NE", "New Orleans": "NO", "New York G": "NYG",
    "New York J": "NYJ", "Philadelphia": "PHI", "Pittsburgh": "PIT",
    "San Francisco": "SF", "Seattle": "SEA", "Tampa Bay": "TB",
    "Tennessee": "TEN", "Washington": "WSH",
}

TESTS = []
LOG = []
T0 = time.time()
SEED_STATE = [0]
_ROOTS = np.exp(-2j * np.pi * np.arange(FFT_M) / FFT_M)
_ROOTS_K = {k: _ROOTS ** k for k in (3, 6, 7, 8)}


def next_seed():
    SEED_STATE[0] += 1
    return SEED + SEED_STATE[0]


def log(msg):
    m = f"[{STUDY} {time.time()-T0:7.1f}s] {msg}"
    print(m, flush=True)
    LOG.append(m)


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
        return None if not math.isfinite(v) else (round(v, 8) if abs(v) >= 1e-5 else v)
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


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(sanitize(obj), fh, indent=2, allow_nan=False)


def guard_no_overwrite(path):
    if path.exists():
        rel = str(path.relative_to(ROOT)) if str(path).startswith(str(ROOT)) else str(path)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=ROOT,
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"REFUSE to overwrite git-tracked file: {path}")


def utc_to_et_date(raw):
    try:
        d = pd.Timestamp(raw)
        if d.tzinfo is None:
            d = d.tz_localize("UTC")
        return d.tz_convert("America/New_York").strftime("%Y-%m-%d")
    except Exception:
        return str(raw)[:10]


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
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), p_pos=float(p_lo), n_clusters=int(C))


def boot_delta(delta, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta, float)
    ok = np.isfinite(d)
    d = d[ok]
    cl = pd.Series(clusters).astype(str).to_numpy()[ok]
    if len(d) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0)
    codes, C = _factorize(cl)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C))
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
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C))


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def parse_game_key(gk):
    try:
        body = str(gk).split("|")[1]
        rest = body[7:]
        sols = []
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            if l in NFL_CODE and r in NFL_CODE:
                sols.append((NFL_CODE[l], NFL_CODE[r]))
        if sols:
            return sols[0]
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# Data build: games + causal nfl_week features + PBP drive features
# ---------------------------------------------------------------------------
def load_games():
    log("loading nfl_games.csv REG 2020-2026 ...")
    con = duckdb.connect()
    g = con.execute(f"""
        SELECT game_id AS gid, season, week, gameday, weekday, gametime,
               away_team, away_score, home_team, home_score,
               spread_line, total_line, roof, temp, wind, div_game,
               home_rest, away_rest, home_moneyline, away_moneyline
        FROM read_csv_auto('{GAMES_CSV}')
        WHERE season BETWEEN 2020 AND 2026 AND game_type = 'REG'
    """).df()
    con.close()
    g["gid"] = g["gid"].astype(str)
    g["season"] = pd.to_numeric(g["season"], errors="coerce")
    g["gameday"] = pd.to_datetime(g["gameday"], errors="coerce")
    for c in ["home_score", "away_score", "spread_line", "total_line", "div_game",
              "home_rest", "away_rest"]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g["since"] = g["season"].map(SMAP)
    g["gdate"] = g["gameday"].dt.strftime("%Y-%m-%d")
    roof = g["roof"].astype(str).str.lower()
    wind = pd.to_numeric(g["wind"], errors="coerce")
    temp = pd.to_numeric(g["temp"], errors="coerce")
    g["dome"] = roof.isin(["dome", "closed"]).astype(float)
    g["wind10"] = np.where(wind.notna(), wind / 10.0, np.nan)
    g["cold_le32"] = np.where(temp.notna(), (temp <= 32).astype(float), np.nan)
    bad = ((wind >= 10) & wind.notna()).astype(int) + ((temp <= 32) & temp.notna()).astype(int)
    g["bad_weather"] = (bad > 0).astype(float)
    g["div_game"] = pd.to_numeric(g["div_game"], errors="coerce").fillna(0.0)
    g["regime"] = np.where(g["dome"] > 0, "dome", np.where(g["bad_weather"] > 0, "bad", "calm"))
    g = g.sort_values(["gameday", "gid"]).reset_index(drop=True)
    log(f"games={len(g):,} scored={(g['home_score'].notna() & g['away_score'].notna()).sum():,} "
        f"seasons={g['since'].value_counts().sort_index().to_dict()}")
    return g


def _rolling_prior(df, group_col, date_col, id_col, metric_cols, window=10):
    df = df.sort_values([group_col, date_col, id_col]).reset_index(drop=True)
    dates = df[date_col].to_numpy()
    vals = {c: pd.to_numeric(df[c], errors="coerce").to_numpy(float) for c in metric_cols}
    out = {c: np.full(len(df), np.nan) for c in metric_cols}
    for _, idx in df.groupby(group_col, sort=False).indices.items():
        idx = np.asarray(idx)
        for pos, ii in enumerate(idx):
            if pos == 0:
                continue
            cur = dates[ii]
            prior = idx[max(0, pos - window):pos]
            prior = prior[dates[prior] < cur]
            if len(prior) == 0:
                continue
            for c in metric_cols:
                v = vals[c][prior]
                if np.isfinite(v).any():
                    out[c][ii] = float(np.nanmean(v))
    for c in metric_cols:
        df["prior_" + c] = out[c]
    return df


def build_week_features(games):
    log("building nfl_week team-game causal priors (2020-2026) ...")
    con = duckdb.connect()
    tg = con.execute(f"""
        SELECT season, game_id AS gid, team,
               SUM(attempts) att, SUM(carries) car,
               SUM(passing_tds) ptd, SUM(rushing_tds) rtd,
               SUM(passing_interceptions) ints, SUM(fumbles_lost_total) fl,
               SUM(fg_made) fgm, SUM(pat_made) patm, SUM(pat_att) pata,
               SUM(passing_2pt_conversions) p2p, SUM(rushing_2pt_conversions) p2r
        FROM read_csv_auto('{WEEK_GLOB}')
        WHERE season BETWEEN 2020 AND 2026 AND season_type = 'REG'
        GROUP BY 1,2,3
    """).df()
    con.close()
    tg["gid"] = tg["gid"].astype(str)
    gd = games[["gid", "gameday"]].drop_duplicates("gid")
    tg = tg[tg["gid"].isin(set(gd["gid"]))].merge(gd, on="gid", how="left")
    for c in ["att", "car", "ptd", "rtd", "ints", "fl", "fgm", "patm", "pata", "p2p", "p2r"]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce").fillna(0.0)
    tg["plays"] = tg["att"] + tg["car"]
    tg["pass_rate"] = np.where(tg["plays"] > 0, tg["att"] / tg["plays"], np.nan)
    tg["td"] = tg["ptd"] + tg["rtd"]
    tg["fg"] = tg["fgm"]
    tg["two"] = tg["p2p"] + tg["p2r"]
    tg["pat"] = tg["patm"]
    tg["to"] = tg["ints"] + tg["fl"]
    met = ["plays", "td", "fg", "two", "pat", "to", "pass_rate"]
    opp = tg[["gid", "team"] + met].rename(
        columns={"team": "opp", **{c: "allow_" + c for c in met}})
    tg = tg.merge(opp, on="gid", how="left")
    tg = tg[tg["team"] != tg["opp"]].copy()
    # league prior by date (strictly earlier dates)
    lg = tg.groupby("gameday").agg(
        team_games=("gid", "size"), plays=("plays", "sum"), td=("td", "sum"),
        fg=("fg", "sum"), two=("two", "sum"), pat=("pat", "sum"), to=("to", "sum"),
        att=("att", "sum"), car=("car", "sum")).reset_index().sort_values("gameday")
    cg = lg["team_games"].cumsum().shift(1)
    for c in ["plays", "td", "fg", "two", "pat", "to"]:
        lg["lg_" + c + "_pg"] = lg[c].cumsum().shift(1) / cg
    lg["lg_pass_rate"] = lg["att"].cumsum().shift(1) / (lg["att"].cumsum().shift(1)
                                                         + lg["car"].cumsum().shift(1))
    lg = lg[["gameday", "lg_plays_pg", "lg_td_pg", "lg_fg_pg", "lg_two_pg",
             "lg_pat_pg", "lg_to_pg", "lg_pass_rate"]]
    # rolling priors own + allowed
    cols = met + ["allow_" + c for c in met]
    tg = _rolling_prior(tg, "team", "gameday", "gid", cols, window=10)
    # fill missing with fixed pre-period constants (no same-season leak)
    fallback = {"plays": 64.0, "td": 2.4, "fg": 1.4, "two": 0.12, "pat": 2.2,
                "to": 1.3, "pass_rate": 0.57}
    for c in met:
        fb = fallback[c]
        tg["prior_" + c] = tg["prior_" + c].fillna(fb)
        tg["prior_allow_" + c] = tg["prior_allow_" + c].fillna(fb)
    log(f"week team-games={len(tg):,} prior plays nonnull={tg['prior_plays'].notna().sum():,}")
    return tg, lg


def build_pbp_features(games):
    log("extracting PBP drive outcomes 2023-2026 (fixed_drive, exact points) ...")
    con = duckdb.connect()
    parts = []
    for yr in [2023, 2024, 2025, 2026]:
        p = PBP_DIR / f"play_by_play_{yr}.csv.gz"
        q = f"""
            SELECT game_id AS gid, fixed_drive, posteam AS team, defteam,
                   max(fixed_drive_result) res,
                   arg_min(posteam_score, play_id) s0,
                   arg_max(posteam_score_post, play_id) s1,
                   max(drive_play_count) plays
            FROM read_csv_auto('{p}')
            WHERE season_type = 'REG' AND posteam IS NOT NULL AND fixed_drive IS NOT NULL
            GROUP BY 1,2,3,4
        """
        parts.append(con.execute(q).df())
    con.close()
    drives = pd.concat(parts, ignore_index=True)
    drives["gid"] = drives["gid"].astype(str)
    gmap = games[["gid", "gameday", "season", "since"]].drop_duplicates("gid")
    drives = drives.merge(gmap, on="gid", how="inner")
    pts = pd.to_numeric(drives["s1"], errors="coerce") - pd.to_numeric(drives["s0"], errors="coerce")
    pts = pts.fillna(0.0)
    cat = np.where(pts == 3, 3, np.where(pts == 6, 6, np.where(pts == 7, 7,
                   np.where(pts == 8, 8, 0))))
    drives["cat"] = cat.astype(int)
    log(f"drives={len(drives):,} games={drives['gid'].nunique():,} "
        f"cat_share={drives['cat'].value_counts(normalize=True).sort_index().round(4).to_dict()}")
    # offense / defense team-game aggregates
    ct = drives.groupby(["gid", "team", "cat"]).size().unstack(fill_value=0)
    for k in CATS:
        if k not in ct.columns:
            ct[k] = 0
    ct = ct[CATS].reset_index()
    ct.columns = ["gid", "team", "c0", "c3", "c6", "c7", "c8"]
    ct["off_drives"] = ct[["c0", "c3", "c6", "c7", "c8"]].sum(axis=1)
    dt = drives.groupby(["gid", "defteam", "cat"]).size().unstack(fill_value=0)
    for k in CATS:
        if k not in dt.columns:
            dt[k] = 0
    dt = dt[CATS].reset_index()
    dt.columns = ["gid", "team", "d0", "d3", "d6", "d7", "d8"]
    dt["def_drives"] = dt[["d0", "d3", "d6", "d7", "d8"]].sum(axis=1)
    # base team-game pairs
    hp = games[["gid", "gameday", "season", "since", "home_team"]].rename(columns={"home_team": "team"})
    ap = games[["gid", "gameday", "season", "since", "away_team"]].rename(columns={"away_team": "team"})
    base = pd.concat([hp, ap], ignore_index=True).drop_duplicates(["gid", "team"])
    tp = base.merge(ct, on=["gid", "team"], how="left").merge(dt, on=["gid", "team"], how="left")
    for c in ["off_drives", "c0", "c3", "c6", "c7", "c8", "def_drives", "d0", "d3", "d6", "d7", "d8"]:
        tp[c] = pd.to_numeric(tp[c], errors="coerce").fillna(0.0)
    # rolling priors per team (window 17 games, strictly earlier dates)
    tp = tp.sort_values(["team", "gameday", "gid"]).reset_index(drop=True)
    dates = tp["gameday"].to_numpy()
    n = len(tp)
    off_cols = ["off_drives", "c0", "c3", "c6", "c7", "c8"]
    def_cols = ["def_drives", "d0", "d3", "d6", "d7", "d8"]
    out = {f"off_{c}": np.full(n, np.nan) for c in off_cols}
    out.update({f"def_{c}": np.full(n, np.nan) for c in def_cols})
    vals = {c: tp[c].to_numpy(float) for c in off_cols + def_cols}
    for _, idx in tp.groupby("team", sort=False).indices.items():
        idx = np.asarray(idx)
        for pos, ii in enumerate(idx):
            if pos == 0:
                continue
            prior = idx[max(0, pos - 17):pos]
            prior = prior[dates[prior] < dates[ii]]
            if len(prior) == 0:
                continue
            for c in off_cols + def_cols:
                v = vals[c][prior]
                if v.sum() > 0 or "drives" in c:
                    out[f"off_{c}" if c in off_cols else f"def_{c}"][ii] = float(np.mean(v))
    for c in off_cols:
        tp["prior_" + c] = out["off_" + c]
    for c in def_cols:
        tp["prior_" + c] = out["def_" + c]
    # rates from summed counts
    off_m = tp["prior_off_drives"]
    for k in CATS:
        col = f"prior_c{k}"
        tp[f"pbp_off_p{k}"] = np.where(off_m > 0, tp[col] / off_m, np.nan)
    def_m = tp["prior_def_drives"]
    for k in CATS:
        col = f"prior_d{k}"
        tp[f"pbp_def_p{k}"] = np.where(def_m > 0, tp[col] / def_m, np.nan)
    tp["pbp_off_dr_pg"] = np.where(off_m > 0, off_m, np.nan)
    tp["pbp_def_dr_pg"] = np.where(def_m > 0, def_m, np.nan)
    # league prior by game date
    lg = drives.groupby("gameday").agg(total_drives=("cat", "size")).reset_index().sort_values("gameday")
    dct = drives.groupby(["gameday", "cat"]).size().unstack(fill_value=0)
    for k in CATS:
        if k not in dct.columns:
            dct[k] = 0
    dct = dct[CATS].reset_index()
    dct.columns = ["gameday", "l0", "l3", "l6", "l7", "l8"]
    lg = lg.merge(dct, on="gameday", how="left")
    tg_count = games.groupby("gameday").size().rename("games").reset_index()
    lg = lg.merge(tg_count, on="gameday", how="left")
    lg["team_games"] = lg["games"] * 2.0
    cum_dr = lg["total_drives"].cumsum().shift(1)
    cum_tg = lg["team_games"].cumsum().shift(1)
    lg["pbp_lg_dr_pg"] = cum_dr / cum_tg
    for k, col in zip(CATS, ["l0", "l3", "l6", "l7", "l8"]):
        lg[f"pbp_lg_p{k}"] = lg[col].cumsum().shift(1) / cum_dr
    lg = lg[["gameday", "pbp_lg_dr_pg"] + [f"pbp_lg_p{k}" for k in CATS]]
    log(f"pbp team-games={len(tp):,} with prior drives={tp['pbp_off_dr_pg'].notna().sum():,} "
        f"league dates={len(lg):,}")
    return tp, lg, drives[["gid", "team", "cat"]].copy()


def _nw_rates(td_pg, fg_pg, two_pg, pat_pg, drv_pg):
    drv = np.maximum(np.atleast_1d(np.asarray(drv_pg, float)), 1e-6)
    td = np.atleast_1d(np.asarray(td_pg, float)) / drv
    fg = np.atleast_1d(np.asarray(fg_pg, float)) / drv
    two = np.atleast_1d(np.asarray(two_pg, float)) / drv
    pat = np.atleast_1d(np.asarray(pat_pg, float)) / drv
    p8 = np.clip(two, 0.0, 0.30)
    p7 = np.clip(np.minimum(pat, np.maximum(td - two, 0.0)), 0.0, 0.60)
    p6 = np.clip(td - p7 - p8, 0.0, 0.30)
    p3 = np.clip(fg, 0.0, 0.40)
    p0 = np.clip(1.0 - (p3 + p6 + p7 + p8), 0.05, 0.999)
    arr = np.stack([p0, p3, p6, p7, p8], axis=1)
    arr = np.maximum(arr, 1e-6)
    return arr / arr.sum(axis=1, keepdims=True)


def build_side_features(games, week_df, week_lg, pbp_team, pbp_lg):
    log("assembling causal side-level features (strictly prior dates) ...")
    wk = week_df.set_index(["gid", "team"])
    pb = pbp_team.set_index(["gid", "team"]) if len(pbp_team) else None
    lgw = week_lg.set_index("gameday")
    lgp = pbp_lg.set_index("gameday") if len(pbp_lg) else None
    wcols = ["prior_" + c for c in ["plays", "td", "fg", "two", "pat", "to", "pass_rate"]]
    acols = ["prior_allow_" + c for c in ["plays", "td", "fg", "two", "pat", "to", "pass_rate"]]
    rows = []
    for r in games.itertuples(index=False):
        gid = str(r.gid)
        for side, team, opp, rest, orest, hflag in [
            ("home", str(r.home_team), str(r.away_team), r.home_rest, r.away_rest, 1.0),
            ("away", str(r.away_team), str(r.home_team), r.away_rest, r.home_rest, 0.0),
        ]:
            rec = dict(gid=gid, date=str(r.gdate), season=int(r.season), since=str(r.since),
                       side=side, team=team, opp=opp, home_flag=hflag,
                       dome=float(r.dome), bad_weather=float(r.bad_weather),
                       wind10=float(r.wind10) if pd.notna(r.wind10) else 0.0,
                       cold_le32=float(r.cold_le32) if pd.notna(r.cold_le32) else 0.0,
                       rest_diff=float(pd.to_numeric(rest, errors="coerce") or 0.0)
                       - float(pd.to_numeric(orest, errors="coerce") or 0.0),
                       div_game=float(r.div_game))
            def get_row(df, key):
                try:
                    return df.loc[key]
                except Exception:
                    return None
            t_w = get_row(wk, (gid, team))
            o_w = get_row(wk, (gid, opp))
            fb = {"plays": 64.0, "td": 2.4, "fg": 1.4, "two": 0.12, "pat": 2.2,
                  "to": 1.3, "pass_rate": 0.57}
            for c in ["plays", "td", "fg", "two", "pat", "to", "pass_rate"]:
                rec["own_" + c + "_pg"] = (float(t_w["prior_" + c])
                                           if t_w is not None else fb[c])
                rec["opp_allow_" + c + "_pg"] = (float(o_w["prior_allow_" + c])
                                                 if o_w is not None else fb[c])
            # league week priors
            try:
                lr = lgw.loc[r.gameday]
                rec["lg_plays_pg"] = float(lr["lg_plays_pg"])
                rec["lg_td_pg"] = float(lr["lg_td_pg"])
                rec["lg_fg_pg"] = float(lr["lg_fg_pg"])
                rec["lg_two_pg"] = float(lr["lg_two_pg"])
                rec["lg_pat_pg"] = float(lr["lg_pat_pg"])
                rec["lg_to_pg"] = float(lr["lg_to_pg"])
            except Exception:
                rec["lg_plays_pg"] = 64.0
                rec["lg_td_pg"] = 2.4
                rec["lg_fg_pg"] = 1.4
                rec["lg_two_pg"] = 0.12
                rec["lg_pat_pg"] = 2.2
                rec["lg_to_pg"] = 1.3
            # NW proxies
            nw_own = _nw_rates(rec["own_td_pg"], rec["own_fg_pg"], rec["own_two_pg"],
                               rec["own_pat_pg"], rec["own_plays_pg"] / 5.6)
            nw_opp = _nw_rates(rec["opp_allow_td_pg"], rec["opp_allow_fg_pg"],
                               rec["opp_allow_two_pg"], rec["opp_allow_pat_pg"],
                               rec["opp_allow_plays_pg"] / 5.6)
            nw_lg = _nw_rates(rec["lg_td_pg"], rec["lg_fg_pg"], rec["lg_two_pg"],
                              rec["lg_pat_pg"], rec["lg_plays_pg"] / 5.6)
            rec["nw_own_dr_pg"] = rec["own_plays_pg"] / 5.6
            rec["nw_opp_dr_pg"] = rec["opp_allow_plays_pg"] / 5.6
            rec["nw_lg_dr_pg"] = rec["lg_plays_pg"] / 5.6
            for i, k in enumerate(CATS):
                rec[f"nw_own_p{k}"] = float(nw_own[0, i])
                rec[f"nw_opp_p{k}"] = float(nw_opp[0, i])
                rec[f"nw_lg_p{k}"] = float(nw_lg[0, i])
            # PBP priors
            t_p = get_row(pb, (gid, team)) if pb is not None else None
            o_p = get_row(pb, (gid, opp)) if pb is not None else None
            def gv(row, col):
                if row is None:
                    return np.nan
                try:
                    v = float(row[col])
                    return v if math.isfinite(v) else np.nan
                except Exception:
                    return np.nan
            rec["pbp_own_dr_pg"] = gv(t_p, "pbp_off_dr_pg")
            rec["pbp_opp_dr_pg"] = gv(o_p, "pbp_def_dr_pg")
            for k in CATS:
                rec[f"pbp_own_p{k}"] = gv(t_p, f"pbp_off_p{k}")
                rec[f"pbp_opp_p{k}"] = gv(o_p, f"pbp_def_p{k}")
            try:
                lr2 = lgp.loc[r.gameday]
                rec["pbp_lg_dr_pg"] = float(lr2["pbp_lg_dr_pg"])
                for k in CATS:
                    rec[f"pbp_lg_p{k}"] = float(lr2[f"pbp_lg_p{k}"])
            except Exception:
                rec["pbp_lg_dr_pg"] = np.nan
                for k in CATS:
                    rec[f"pbp_lg_p{k}"] = np.nan
            rows.append(rec)
    sf = pd.DataFrame(rows)
    sf["own_pass_rate"] = sf["own_pass_rate_pg"]
    sf["opp_allow_pass_rate"] = sf["opp_allow_pass_rate_pg"]
    # final feature columns: PBP exact prior if available else NW proxy
    for name, pcol in [("own_dr_pg", "pbp_own_dr_pg"), ("opp_dr_pg", "pbp_opp_dr_pg")]:
        pass
    sf["own_dr_pg"] = sf["pbp_own_dr_pg"].where(sf["pbp_own_dr_pg"].notna(), sf["nw_own_dr_pg"])
    sf["opp_dr_pg"] = sf["pbp_opp_dr_pg"].where(sf["pbp_opp_dr_pg"].notna(), sf["nw_opp_dr_pg"])
    for k in CATS:
        for dst, pcol, ncol in [
            (f"own_p{k}", f"pbp_own_p{k}", f"nw_own_p{k}"),
            (f"opp_p{k}", f"pbp_opp_p{k}", f"nw_opp_p{k}"),
            (f"lg_p{k}", f"pbp_lg_p{k}", f"nw_lg_p{k}"),
        ]:
            sf[dst] = sf[pcol].where(sf[pcol].notna(), sf[ncol])
    sf["pbp_has_prior"] = (sf["pbp_own_dr_pg"].notna() & sf["pbp_opp_dr_pg"].notna()).astype(int)
    # creative features
    sf["two_pt_lg"] = sf["lg_two_pg"] / 5.6
    sf["two_pt_team"] = 0.5 * (sf["own_two_pg"] + sf["opp_allow_two_pg"]) / 5.6
    sf["pace_x_pass"] = 0.5 * (sf["own_plays_pg"] + sf["opp_allow_plays_pg"]) * \
                        0.5 * (sf["own_pass_rate"] + sf["opp_allow_pass_rate"])
    sf["two_pt_x_dome"] = sf["two_pt_lg"] * sf["dome"]
    sf["pass_mismatch"] = (sf["own_pass_rate"] - sf["opp_allow_pass_rate"]).abs()
    sf["to_mismatch"] = sf["own_to_pg"] - sf["opp_allow_to_pg"]
    sf["opp_scoring_allowed"] = sf["opp_allow_td_pg"] + sf["opp_allow_fg_pg"]
    sf["dome_x_pass"] = sf["dome"] * sf["own_pass_rate"]
    # numeric safety
    for c in BASE_FEATS + CREATIVE_FEATS + RATE_FEATS:
        sf[c] = pd.to_numeric(sf[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
    log(f"side feature rows={len(sf):,} pbp_prior_share={sf['pbp_has_prior'].mean():.3f}")
    return sf


# ---------------------------------------------------------------------------
# Compound-Poisson drive-scoring model + B1 baseline
# ---------------------------------------------------------------------------
def _prep_xy(df, cols, mu=None, sd=None):
    X = df[cols].to_numpy(float)
    if mu is None:
        mu = np.nanmean(X, axis=0)
        mu = np.where(np.isfinite(mu), mu, 0.0)
        sd = np.nanstd(X, axis=0)
        sd = np.where(sd > 1e-8, sd, 1.0)
    Z = (X - mu) / sd
    Z = np.where(np.isfinite(Z), Z, 0.0)
    return Z, mu, sd


NW_ADJ = {
    "dome": np.array([-0.03, 0.01, 0.0, 0.04, 0.0]),
    "bad_weather": np.array([0.06, -0.03, -0.01, -0.06, -0.01]),
    "rest_diff": np.array([-0.01, 0.0, 0.0, 0.01, 0.0]),
    "two_pt_lg": np.array([0.0, 0.0, -0.05, -0.10, 0.25]),
    "two_pt_team": np.array([0.0, 0.0, -0.05, -0.10, 0.25]),
    "pace_x_pass": np.array([-0.002, 0.0, 0.0, 0.002, 0.0]),
    "pass_mismatch": np.array([-0.05, 0.02, 0.0, 0.05, 0.0]),
    "to_mismatch": np.array([0.01, -0.005, 0.0, -0.01, 0.0]),
    "opp_scoring_allowed": np.array([-0.02, 0.01, 0.0, 0.02, 0.0]),
    "dome_x_pass": np.array([-0.01, 0.0, 0.0, 0.01, 0.0]),
}


def predict_cp_nw(sf, creative=False):
    drv_own = sf["nw_own_dr_pg"].to_numpy(float)
    drv_opp = sf["nw_opp_dr_pg"].to_numpy(float)
    drv_lg = sf["nw_lg_dr_pg"].to_numpy(float)
    lam = np.clip(0.45 * drv_own + 0.45 * drv_opp + 0.10 * drv_lg, 4.0, 20.0)
    own = sf[[f"nw_own_p{k}" for k in CATS]].to_numpy(float)
    opp = sf[[f"nw_opp_p{k}" for k in CATS]].to_numpy(float)
    lg = sf[[f"nw_lg_p{k}" for k in CATS]].to_numpy(float)
    num = own * np.maximum(drv_own, 0.5)[:, None] + opp * np.maximum(drv_opp, 0.5)[:, None] \
        + lg * 12.0
    den = (np.maximum(drv_own, 0.5) + np.maximum(drv_opp, 0.5) + 12.0)[:, None]
    p = np.maximum(num / den, 1e-6)
    p /= p.sum(axis=1, keepdims=True)
    if creative:
        adj = np.zeros_like(p)
        for c, beta in NW_ADJ.items():
            v = sf[c].to_numpy(float)
            v = np.where(np.isfinite(v), v, 0.0)
            adj += v[:, None] * beta[None, :]
        logp = np.log(p) + adj
        logp -= logp.max(axis=1, keepdims=True)
        p = np.exp(logp)
        p /= p.sum(axis=1, keepdims=True)
    out = pd.DataFrame({"gid": sf["gid"].astype(str).to_numpy(),
                        "side": sf["side"].astype(str).to_numpy(), "lam": lam})
    for i, k in enumerate(CATS):
        out[f"p{k}"] = p[:, i]
    return out


def fit_cp_pbp(sf, drives_df, train_gids, creative=False):
    tr = sf[sf["gid"].astype(str).isin(train_gids)].copy()
    td = drives_df.groupby(["gid", "team"]).size().rename("y_drives").reset_index()
    td["gid"] = td["gid"].astype(str)
    td["team"] = td["team"].astype(str)
    tr = tr.merge(td, on=["gid", "team"], how="inner")
    cols_lam = X_LAM_BASE + (CREATIVE_FEATS if creative else [])
    Xl, mu_l, sd_l = _prep_xy(tr, cols_lam)
    lam_model = PoissonRegressor(alpha=1.0, max_iter=500)
    lam_model.fit(Xl, tr["y_drives"].to_numpy(float))
    cols_m = X_MULT_BASE + (CREATIVE_FEATS if creative else [])
    dr = drives_df.copy()
    dr["gid"] = dr["gid"].astype(str)
    dr["team"] = dr["team"].astype(str)
    need = sorted(set(cols_lam) | set(cols_m))
    dr = dr.merge(tr[["gid", "team"] + need], on=["gid", "team"], how="inner")
    Xm, mu_m, sd_m = _prep_xy(dr, cols_m)
    ylab = dr["cat"].astype(int).to_numpy()
    classes = np.array(sorted(int(c) for c in np.unique(ylab)))
    if len(classes) < 2:
        multi = None
    else:
        multi = LogisticRegression(C=0.5, max_iter=400)
        multi.fit(Xm, ylab)
    return dict(kind="pbp", creative=bool(creative), cols_lam=cols_lam, cols_m=cols_m,
                mu_l=mu_l, sd_l=sd_l, lam_model=lam_model,
                mu_m=mu_m, sd_m=sd_m, multi=multi,
                classes=multi.classes_.astype(int) if multi is not None else classes,
                n_train_games=int(tr["gid"].nunique()), n_train_drives=int(len(dr)),
                lam_drives_mean=float(tr["y_drives"].mean()))


def predict_cp_pbp(sf_test, fit):
    Xl, _, _ = _prep_xy(sf_test, fit["cols_lam"], fit["mu_l"], fit["sd_l"])
    lam = np.clip(fit["lam_model"].predict(Xl), 3.0, 20.0)
    Xm, _, _ = _prep_xy(sf_test, fit["cols_m"], fit["mu_m"], fit["sd_m"])
    if fit["multi"] is None:
        p = np.full((len(sf_test), 5), 0.2)
    else:
        pr = fit["multi"].predict_proba(Xm)
        p = np.full((len(sf_test), 5), 1e-6)
        for j, c in enumerate(fit["classes"]):
            if int(c) in CATS:
                p[:, CATS.index(int(c))] = pr[:, j]
        p = np.maximum(p, 1e-6)
        p /= p.sum(axis=1, keepdims=True)
    out = pd.DataFrame({"gid": sf_test["gid"].astype(str).to_numpy(),
                        "side": sf_test["side"].astype(str).to_numpy(), "lam": lam})
    for i, k in enumerate(CATS):
        out[f"p{k}"] = p[:, i]
    return out


def _cp_team_pmfs(lam, p):
    Pz = p[:, 0:1] + p[:, 1:2] * _ROOTS_K[3][None, :] + p[:, 2:3] * _ROOTS_K[6][None, :] \
        + p[:, 3:4] * _ROOTS_K[7][None, :] + p[:, 4:5] * _ROOTS_K[8][None, :]
    G = np.exp(lam[:, None] * (Pz - 1.0))
    pmf = np.real(np.fft.ifft(G, axis=1))
    pmf = np.maximum(pmf, 0.0)
    s = pmf.sum(axis=1, keepdims=True)
    return pmf / np.maximum(s, 1e-12)


def build_cp_cdfs(games_sub, pred_df):
    idx = pred_df.assign(gid=pred_df["gid"].astype(str)).set_index(["gid", "side"])
    n = len(games_sub)
    lam_h = np.empty(n); lam_a = np.empty(n)
    ph = np.empty((n, 5)); pa = np.empty((n, 5))
    for i, gid in enumerate(games_sub["gid"].astype(str)):
        rh = idx.loc[(gid, "home")]
        ra = idx.loc[(gid, "away")]
        lam_h[i] = float(rh["lam"]); lam_a[i] = float(ra["lam"])
        ph[i] = [float(rh[f"p{k}"]) for k in CATS]
        pa[i] = [float(ra[f"p{k}"]) for k in CATS]
    pmfh = _cp_team_pmfs(lam_h, ph)
    pmfa = _cp_team_pmfs(lam_a, pa)
    rh = np.fft.rfft(pmfh, FFT_PAD, axis=1)
    ra = np.fft.rfft(pmfa, FFT_PAD, axis=1)
    tot = np.fft.irfft(rh * ra, FFT_PAD, axis=1)[:, :len(TOT_GRID)]
    tot = np.maximum(tot, 0.0)
    tot /= np.maximum(tot.sum(axis=1, keepdims=True), 1e-12)
    corr = np.fft.irfft(rh * np.conj(ra), FFT_PAD, axis=1)
    marg = np.concatenate([corr[:, FFT_PAD - 120:FFT_PAD], corr[:, 0:121]], axis=1)
    marg = np.maximum(marg, 0.0)
    marg /= np.maximum(marg.sum(axis=1, keepdims=True), 1e-12)
    return dict(total_grid=TOT_GRID, total_cdf=np.cumsum(tot, axis=1),
                margin_grid=MARG_GRID, margin_cdf=np.cumsum(marg, axis=1))


def _hist_w(d):
    d = np.asarray(d, float)
    d = d[np.isfinite(d)]
    bins = np.concatenate([D_GRID - 0.25, [D_GRID[-1] + 0.25]])
    h, _ = np.histogram(np.clip(d, D_GRID[0], D_GRID[-1]), bins=bins)
    h = h.astype(float)
    g = np.exp(-0.5 * (D_GRID / 9.0) ** 2)
    g = g / g.sum()
    if h.sum() <= 0:
        return g
    w = 0.97 * (h / h.sum()) + 0.03 * g
    return w / w.sum()


def fit_b1(train_games):
    tr = train_games[train_games["home_score"].notna() & train_games["away_score"].notna()
                     & train_games["total_line"].notna() & train_games["spread_line"].notna()].copy()
    out = {}
    for market in ["total", "margin"]:
        if market == "total":
            y = (tr["home_score"] + tr["away_score"]).to_numpy(float)
            L = tr["total_line"].to_numpy(float)
        else:
            y = (tr["home_score"] - tr["away_score"]).to_numpy(float)
            L = tr["spread_line"].to_numpy(float)
        ok = np.isfinite(y) & np.isfinite(L)
        out[market] = _hist_w((y - L)[ok])
    out["n_train"] = int(len(tr))
    return out


B1_TOT_GRID = np.arange(-20, 161)


def build_b1_cdfs(games_sub, b1):
    n = len(games_sub)
    tot = np.zeros((n, len(B1_TOT_GRID)))
    marg = np.zeros((n, len(MARG_GRID)))
    Lt = games_sub["total_line"].to_numpy(float)
    Lm = games_sub["spread_line"].to_numpy(float)
    for i in range(n):
        if np.isfinite(Lt[i]):
            dens = np.interp(B1_TOT_GRID - Lt[i], D_GRID, b1["total"], left=1e-9, right=1e-9)
            s = dens.sum()
            tot[i] = dens / s if s > 0 else 1.0 / len(B1_TOT_GRID)
        else:
            tot[i] = 1.0 / len(B1_TOT_GRID)
        if np.isfinite(Lm[i]):
            dens = np.interp(MARG_GRID - Lm[i], D_GRID, b1["margin"], left=1e-9, right=1e-9)
            s = dens.sum()
            marg[i] = dens / s if s > 0 else 1.0 / len(MARG_GRID)
        else:
            marg[i] = 1.0 / len(MARG_GRID)
    return dict(total_grid=B1_TOT_GRID, total_cdf=np.cumsum(tot, axis=1),
                margin_grid=MARG_GRID, margin_cdf=np.cumsum(marg, axis=1))


def cdf_gt(grid, cdf, row_idx, lines):
    idx = np.searchsorted(grid, np.asarray(lines, float), side="right") - 1
    out = np.ones(len(lines), dtype=float)
    ok = idx >= 0
    out[ok] = 1.0 - cdf[np.asarray(row_idx)[ok], idx[ok]]
    return np.clip(out, 1e-6, 1 - 1e-6)


def cdf_lt(grid, cdf, row_idx, bounds):
    idx = np.searchsorted(grid, np.asarray(bounds, float), side="left") - 1
    out = np.zeros(len(bounds), dtype=float)
    ok = idx >= 0
    out[ok] = cdf[np.asarray(row_idx)[ok], idx[ok]]
    return np.clip(out, 1e-6, 1 - 1e-6)


def predict_legs_from_cdfs(legs, cdfs):
    p = np.full(len(legs), np.nan)
    row = legs["row"].to_numpy(int)
    lines = legs["line"].to_numpy(float)
    mt = (legs["market"] == "total").to_numpy()
    if mt.any():
        p[mt] = cdf_gt(cdfs["total_grid"], cdfs["total_cdf"], row[mt], lines[mt])
    ms = (legs["market"] == "spread").to_numpy()
    if ms.any():
        idx = np.where(ms)[0]
        th = legs["team_home"].astype(bool).to_numpy()[idx]
        if th.any():
            ii = idx[th]
            p[ii] = cdf_gt(cdfs["margin_grid"], cdfs["margin_cdf"], row[ii], lines[ii])
        if (~th).any():
            ii = idx[~th]
            p[ii] = cdf_lt(cdfs["margin_grid"], cdfs["margin_cdf"], row[ii], -lines[ii])
    return np.clip(p, 1e-6, 1 - 1e-6)


def add_score_tests(prefix, part, family, variant, market, fold, y, p_model, p_base,
                    gid, date, bands, baseline="B1_market_close"):
    out = []
    for metric in ["brier", "logloss"]:
        lm = (p_model - y) ** 2 if metric == "brier" else _ll(p_model, y)
        lb = (p_base - y) ** 2 if metric == "brier" else _ll(p_base, y)
        for band, lo, hi in bands:
            mask = np.ones(len(y), dtype=bool)
            if lo is not None:
                mask = (p_base >= lo) & (p_base <= hi)
            if mask.sum() < MIN_CELL_N:
                continue
            dv = (lm - lb)[mask]
            cl_list = [("gid", np.asarray(gid)[mask])]
            if band == "all_alt":
                cl_list.append(("date", np.asarray(date)[mask]))
            for cl_name, clv in cl_list:
                bd = boot_delta(dv, clv, seed=next_seed())
                rec = dict(
                    id=f"{prefix}|{variant}|{market}|{fold}|{metric}|{band}|{cl_name}|{baseline}",
                    part=part, family=family, kind="score", variant=variant, market=market,
                    fold=fold, metric=metric, band=band, cluster=cl_name,
                    baseline=baseline, n=int(mask.sum()),
                    n_games=int(pd.Series(np.asarray(gid)[mask]).nunique()),
                    delta=float(np.mean(dv)), ci=bd["ci"], p_value=bd["p_two"],
                    base_loss=float(lb[mask].mean()), model_loss=float(lm[mask].mean()),
                    status="ok")
                TESTS.append(rec)
                out.append(rec)
    return out


def build_hist_legs(test_games):
    g = test_games.reset_index(drop=True)
    rows = []
    for i, r in enumerate(g.itertuples(index=False)):
        if pd.isna(r.home_score) or pd.isna(r.away_score):
            continue
        hs, as_ = float(r.home_score), float(r.away_score)
        tot = hs + as_
        tl = float(r.total_line) if pd.notna(r.total_line) else np.nan
        if np.isfinite(tl):
            gdate = str(r.gdate)
            for off in ALT_OFFSETS:
                line = tl + off
                rows.append((i, str(r.gid), gdate, "total", False, line, float(tot > line)))
        sp = float(r.spread_line) if pd.notna(r.spread_line) else np.nan
        if np.isfinite(sp):
            mh = hs - as_
            fav_line = abs(sp)
            exp_home = sp
            for team_home in (True, False):
                mu_team = exp_home if team_home else -exp_home
                is_fav = mu_team > 0
                margin_team = mh if team_home else -mh
                for line in SPREAD_LINES:
                    alt = not (is_fav and abs(line - fav_line) < 1e-6)
                    if not alt:
                        continue
                    rows.append((i, str(r.gid), gdate, "spread", bool(team_home),
                                 float(line), float(margin_team > line)))
    legs = pd.DataFrame(rows, columns=["row", "gid", "date", "market", "team_home",
                                       "line", "y"])
    return g, legs


# ---------------------------------------------------------------------------
# F3 real Kalshi panel + full Dec-2026 coverage gate
# ---------------------------------------------------------------------------
def load_results_map():
    res_map = {}
    n_res = 0
    res_dates = set()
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
            tkr = str(o.get("ticker"))
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res_map[tkr] = o.get("result")
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    res_dates.add(utc_to_et_date(ts))
                except Exception:
                    pass
    return res_map, n_res, sorted(res_dates)


def load_f3_panel(games):
    log("scanning quote_time_log + results.jsonl (coverage gate + KXNFL series) ...")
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
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    series_sql = ",".join("'" + s + "'" for s in F3_SERIES)
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip-30), minutes_to_tip DESC, snapshot_ts_utc) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ({series_sql}) AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gk, max(sd) sd,
               max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf = qdf[~qdf["sd"].isin(list(NOV_EXCL))].copy()
    sp_yes = qdf["ya"] - qdf["yb"]
    sp_no = qdf["na"] - qdf["nb"]
    qdf = qdf[(sp_yes >= -1e-9) & (sp_yes <= SPREAD_MAX + 1e-9)
              & (sp_no >= -1e-9) & (sp_no <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["sp_yes"] = sp_yes
    qdf["sp_no"] = sp_no
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["market"] = np.where(qdf["series"].str.endswith("TOTAL"), "total", "spread")
    cov_series = {}
    for s in F3_SERIES:
        z = qdf[qdf["series"] == s]
        cov_series[s] = dict(rows=int(len(z)), tickers=int(z["ticker"].nunique()),
                             games=int(z["gk"].nunique()), et_dates=int(z["sd"].nunique()),
                             date_min=str(z["sd"].min()) if len(z) else None,
                             date_max=str(z["sd"].max()) if len(z) else None)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        full_f3_coverage_gate=full_gate, cov_series=cov_series,
        note=("Full multi-sport Dec-2026 quote_time_log + results.jsonl coverage gate; "
              "ET slate_date = game_start_utc -> America/New_York; Nov 28-29 excluded; "
              "results.jsonl has 0 settled KXNFL rows so NFL outcomes use data/raw/nfl_games.csv scores."))
    log(f"coverage gate={full_gate} date={cov_all['d0']}..{cov_all['d1']} legs={cov_all['legs']:.0f} "
        f"KXNFLSPREAD rows={cov_series['KXNFLSPREAD']['rows']} KXNFLTOTAL rows={cov_series['KXNFLTOTAL']['rows']} "
        f"series_et_dates={cov_series['KXNFLSPREAD']['et_dates']}")
    g26 = games[(games["season"] == 2026) & (games["gameday"].notna())].copy()
    g26["gdate"] = g26["gameday"].dt.strftime("%Y-%m-%d")
    idx_map = {}
    for i, r in enumerate(g26.reset_index(drop=True).itertuples(index=False)):
        key = (str(r.gdate), frozenset({str(r.home_team).upper(), str(r.away_team).upper()}))
        idx_map.setdefault(key, i)
    g26r = g26.reset_index(drop=True)
    rows = []
    n_unmapped_gk = 0
    gm = {}
    for gk, z in qdf.groupby("gk"):
        sd = str(z["sd"].iloc[0])
        pair = parse_game_key(gk)
        if pair is None:
            n_unmapped_gk += 1
            continue
        pair = frozenset({p.upper() for p in pair})
        gi = idx_map.get((sd, pair))
        if gi is None:
            for off in (-1, 1):
                d2 = (pd.Timestamp(sd) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
                gi = idx_map.get((d2, pair))
                if gi is not None:
                    break
        if gi is None:
            n_unmapped_gk += 1
            continue
        r0 = g26r.iloc[gi]
        gm[gk] = dict(gid=str(r0["gid"]), sd=sd, home_team=str(r0["home_team"]),
                      away_team=str(r0["away_team"]),
                      home_score=pd.to_numeric(r0["home_score"], errors="coerce"),
                      away_score=pd.to_numeric(r0["away_score"], errors="coerce"),
                      closing_total_line=pd.to_numeric(r0["total_line"], errors="coerce"),
                      closing_spread_line=pd.to_numeric(r0["spread_line"], errors="coerce"))
    legs = []
    n_drop = 0
    for r in qdf.itertuples(index=False):
        if r.gk not in gm:
            continue
        ginfo = gm[r.gk]
        hs, as_ = ginfo["home_score"], ginfo["away_score"]
        if pd.isna(hs) or pd.isna(as_):
            n_drop += 1
            continue
        line = float(r.line)
        if r.market == "total":
            y = float((hs + as_) > line)
            team_home = False
            team_abbr = None
            exp_margin = float(ginfo["closing_total_line"])
            cl_main = ginfo["closing_total_line"]
            alt = bool(pd.notna(cl_main) and abs(line - float(cl_main)) > 0.25)
            if pd.isna(cl_main):
                alt = True
        else:
            tname = str(r.title).split(" wins by over")[0].strip()
            team_abbr = TITLE_TO_ABBR.get(tname)
            if team_abbr is None:
                n_drop += 1
                continue
            ht = str(ginfo["home_team"]).upper()
            at = str(ginfo["away_team"]).upper()
            if team_abbr == ht:
                team_home = True
                margin = float(hs - as_)
                exp_margin = float(ginfo["closing_spread_line"])
            elif team_abbr == at:
                team_home = False
                margin = float(as_ - hs)
                exp_margin = float(-ginfo["closing_spread_line"])
            else:
                n_drop += 1
                continue
            y = float(margin > line)
            cs = ginfo["closing_spread_line"]
            if pd.isna(cs):
                alt = True
            else:
                fav_line = abs(float(cs))
                is_fav = exp_margin > 0
                if is_fav:
                    alt = abs(line - fav_line) > 0.25
                else:
                    alt = line > 0.5
        legs.append(dict(
            ticker=r.ticker, series=r.series, market=r.market, gid=ginfo["gid"],
            gk=r.gk, sd=ginfo["sd"], line=line, y_yes=y, alt=alt,
            team_home=team_home, team_abbr=team_abbr,
            ya=float(r.ya), na=float(r.na), yb=float(r.yb), nb=float(r.nb),
            mid_yes=float(r.mid_yes), sp_yes=float(r.sp_yes), sp_no=float(r.sp_no),
            closing_total_line=ginfo["closing_total_line"],
            closing_spread_line=ginfo["closing_spread_line"], exp_margin=exp_margin,
            snapshot_ts=str(r.snapshot_ts), mtt=float(r.mtt),
        ))
    legdf = pd.DataFrame(legs)
    mapping = dict(
        n_tickers_scanned=int(qdf["ticker"].nunique()),
        n_game_keys_scanned=int(qdf["gk"].nunique()),
        n_game_keys_unmapped=int(n_unmapped_gk),
        n_game_keys_mapped_to_2026=int(len(gm)),
        n_game_keys_scored=int(legdf["gk"].nunique()) if len(legdf) else 0,
        n_rows_dropped_outcome_unavailable=int(n_drop),
        n_alt_legs=int(legdf["alt"].sum()) if len(legdf) else 0,
        n_dates=int(legdf["sd"].nunique()) if len(legdf) else 0,
        date_min=str(legdf["sd"].min()) if len(legdf) else None,
        date_max=str(legdf["sd"].max()) if len(legdf) else None,
        by_series={s: dict(rows=int((legdf["series"] == s).sum()) if len(legdf) else 0,
                           alt=int(((legdf["series"] == s) & (legdf["alt"])).sum()) if len(legdf) else 0)
                   for s in F3_SERIES},
    )
    log(f"F3 mapped legs={len(legdf)} alt={mapping['n_alt_legs']} games={mapping['n_game_keys_scored']} "
        f"dates={mapping['n_dates']} unmapped_gk={n_unmapped_gk} dropped={n_drop}")
    return legdf, coverage, mapping, res_map


# ---------------------------------------------------------------------------
# Walk-forward evaluation
# ---------------------------------------------------------------------------
HIST_VARIANTS = ["CP_NW_BASE", "CP_NW_CREATIVE", "CP_PBP", "CP_PBP_CREATIVE"]
PBP_VARIANTS = ["CP_PBP", "CP_PBP_CREATIVE"]


def predict_variant_set(test_games, sf_sub, legs, variant, fits=None):
    g = test_games.reset_index(drop=True)
    if variant.startswith("CP_NW"):
        pred = predict_cp_nw(sf_sub, creative=(variant == "CP_NW_CREATIVE"))
    else:
        pred = predict_cp_pbp(sf_sub, fits[variant])
    cdfs = build_cp_cdfs(g, pred)
    return predict_legs_from_cdfs(legs, cdfs)


def run_hist_decomp(games, sf, drives_df):
    log("=== F1/F2 OOS compound-Poisson vs B1_market_close ===")
    hist_summaries = []
    for fold in FOLDS_CORE:
        fname = fold["name"]
        tr = games[games["since"].isin(fold["train"])
                    & games["home_score"].notna() & games["away_score"].notna()
                    & games["total_line"].notna() & games["spread_line"].notna()].copy()
        te = games[(games["since"] == fold["test"])
                   & games["home_score"].notna() & games["away_score"].notna()
                   & games["total_line"].notna() & games["spread_line"].notna()].copy()
        log(f"  fold {fname}: train={len(tr)} test={len(te)}")
        sf_te = sf[sf["gid"].astype(str).isin(set(te["gid"].astype(str)))].copy()
        g, legs = build_hist_legs(te)
        b1 = fit_b1(tr)
        p_b1 = predict_legs_from_cdfs(legs, build_b1_cdfs(g, b1))
        pbp_gids = set(tr.loc[tr["since"].isin(ALL_HIST_PBP), "gid"].astype(str))
        fits = {}
        for v in PBP_VARIANTS:
            fits[v] = fit_cp_pbp(sf, drives_df, pbp_gids, creative=(v == "CP_PBP_CREATIVE"))
        preds = {v: predict_variant_set(g, sf_te, legs, v, fits) for v in HIST_VARIANTS}
        for market in ["total", "spread"]:
            m = (legs["market"] == market).to_numpy()
            sub = legs.loc[m].reset_index(drop=True)
            y = sub["y"].to_numpy(float)
            pb = p_b1[m]
            gids = sub["gid"].astype(str).to_numpy()
            dates = sub["date"].astype(str).to_numpy()
            for variant in HIST_VARIANTS:
                pm = preds[variant][m]
                add_score_tests("HIST", "hist", f"hist_{market}", variant, market,
                                fname, y, pm, pb, gids, dates, BANDS_H)
                hist_summaries.append(dict(
                    fold=fname, market=market, variant=variant, n_legs=int(len(y)),
                    n_games=int(pd.Series(gids).nunique()),
                    brier=float(np.mean((pm - y) ** 2)),
                    brier_b1=float(np.mean((pb - y) ** 2)),
                    delta_brier=float(np.mean((pm - y) ** 2 - (pb - y) ** 2)),
                    logloss=float(np.mean(_ll(pm, y))),
                    logloss_b1=float(np.mean(_ll(pb, y))),
                    delta_logloss=float(np.mean(_ll(pm, y) - _ll(pb, y)))))
    log(f"  hist tests added={sum(1 for t in TESTS if t.get('part')=='hist')}")
    return dict(hist_summaries=hist_summaries)


def run_multi_folds(games, sf):
    log("=== multi-season expanding WF (2020-2025) CP_NW vs B1_market_close ===")
    multi_summaries = []
    for fold in FOLDS_MULTI:
        fname = fold["name"]
        tr = games[games["since"].isin(fold["train"])
                    & games["home_score"].notna() & games["away_score"].notna()
                    & games["total_line"].notna() & games["spread_line"].notna()].copy()
        te = games[(games["since"] == fold["test"])
                   & games["home_score"].notna() & games["away_score"].notna()
                   & games["total_line"].notna() & games["spread_line"].notna()].copy()
        if len(tr) < 50 or len(te) < 50:
            continue
        sf_te = sf[sf["gid"].astype(str).isin(set(te["gid"].astype(str)))].copy()
        g, legs = build_hist_legs(te)
        b1 = fit_b1(tr)
        p_b1 = predict_legs_from_cdfs(legs, build_b1_cdfs(g, b1))
        preds = {v: predict_variant_set(g, sf_te, legs, v) for v in ["CP_NW_BASE", "CP_NW_CREATIVE"]}
        for market in ["total", "spread"]:
            m = (legs["market"] == market).to_numpy()
            sub = legs.loc[m].reset_index(drop=True)
            y = sub["y"].to_numpy(float)
            pb = p_b1[m]
            gids = sub["gid"].astype(str).to_numpy()
            dates = sub["date"].astype(str).to_numpy()
            for variant in ["CP_NW_BASE", "CP_NW_CREATIVE"]:
                pm = preds[variant][m]
                add_score_tests("MULTI", "multi", f"multi_{market}", variant, market,
                                fname, y, pm, pb, gids, dates, BANDS_H)
                multi_summaries.append(dict(
                    fold=fname, train_seasons=",".join(fold["train"]), test_season=fold["test"],
                    market=market, variant=variant, n_legs=int(len(y)),
                    brier=float(np.mean((pm - y) ** 2)),
                    brier_b1=float(np.mean((pb - y) ** 2)),
                    delta_brier=float(np.mean((pm - y) ** 2 - (pb - y) ** 2)),
                    delta_logloss=float(np.mean(_ll(pm, y) - _ll(pb, y)))))
        log(f"  {fname} train={len(tr)} test={len(te)}")
    log(f"  multi tests={sum(1 for t in TESTS if t.get('part')=='multi')}")
    return dict(multi_summaries=multi_summaries)


def _prep_f3_legs(legs, f3_games):
    legs = legs.copy().reset_index(drop=True)
    gid_to_row = {str(g): i for i, g in enumerate(f3_games["gid"].astype(str))}
    legs["row"] = [gid_to_row[str(g)] for g in legs["gid"].astype(str)]
    return legs


def predict_f3_variant(legs, f3_games, sf_f3, variant, fits):
    g = f3_games.reset_index(drop=True)
    if variant.startswith("CP_NW"):
        pred = predict_cp_nw(sf_f3, creative=(variant == "CP_NW_CREATIVE"))
    else:
        pred = predict_cp_pbp(sf_f3, fits[variant])
    return predict_legs_from_cdfs(legs, build_cp_cdfs(g, pred))


def run_f3_scoring(f3_alt, f3_games, sf_f3, b1_final, fits_final):
    log("=== F3 real-ask scoring vs B1_market_close AND Kalshi mid ===")
    legs = _prep_f3_legs(f3_alt, f3_games)
    p_b1 = predict_legs_from_cdfs(legs, build_b1_cdfs(f3_games.reset_index(drop=True), b1_final))
    p_mid = np.clip(legs["mid_yes"].to_numpy(float), 1e-6, 1 - 1e-6)
    y = legs["y_yes"].to_numpy(float)
    ya = legs["ya"].to_numpy(float)
    f3_summaries = []
    for variant in HIST_VARIANTS:
        pm_all = predict_f3_variant(legs, f3_games, sf_f3, variant, fits_final)
        for market in ["total", "spread"]:
            m = (legs["market"] == market).to_numpy()
            if m.sum() < MIN_CELL_N:
                continue
            idxm = np.where(m)[0]
            for band, lo, hi in [("all_alt", None, None), ("ya35_70", 0.35, 0.70),
                                 ("ya75_90", 0.75, 0.90)]:
                bm = np.ones(len(idxm), dtype=bool)
                if lo is not None:
                    bm = (ya[idxm] >= lo) & (ya[idxm] <= hi)
                if bm.sum() < MIN_CELL_N:
                    continue
                ii = idxm[bm]
                yv = y[ii]
                gids = legs.loc[ii, "gid"].astype(str).to_numpy()
                dates = legs.loc[ii, "sd"].astype(str).to_numpy()
                for baseline, pbase in [("B1_market_close", p_b1[ii]), ("Kalshi_mid", p_mid[ii])]:
                    for metric in ["brier", "logloss"]:
                        lm = (pm_all[ii] - yv) ** 2 if metric == "brier" else _ll(pm_all[ii], yv)
                        lb = (pbase - yv) ** 2 if metric == "brier" else _ll(pbase, yv)
                        dv = lm - lb
                        cl_list = [("gid", gids)]
                        if band == "all_alt":
                            cl_list.append(("date", dates))
                        for cl_name, clv in cl_list:
                            bd = boot_delta(dv, clv, seed=next_seed())
                            rec = dict(
                                id=f"F3SCORE|{variant}|{market}|{metric}|{band}|{cl_name}|{baseline}",
                                part="f3", family=f"f3_score_{market}_{baseline}",
                                kind="score", variant=variant, market=market, fold="F3",
                                metric=metric, band=band, cluster=cl_name, baseline=baseline,
                                n=int(len(ii)), n_games=int(pd.Series(gids).nunique()),
                                delta=float(np.mean(dv)), ci=bd["ci"], p_value=bd["p_two"],
                                base_loss=float(lb.mean()), model_loss=float(lm.mean()),
                                status="ok")
                            TESTS.append(rec)
                f3_summaries.append(dict(
                    variant=variant, market=market, band=band, n=int(len(ii)),
                    brier=float(np.mean((pm_all[ii] - yv) ** 2)),
                    brier_b1=float(np.mean((p_b1[ii] - yv) ** 2)),
                    brier_mid=float(np.mean((p_mid[ii] - yv) ** 2)),
                    logloss=float(np.mean(_ll(pm_all[ii], yv))),
                    logloss_b1=float(np.mean(_ll(p_b1[ii], yv))),
                    logloss_mid=float(np.mean(_ll(p_mid[ii], yv)))))
    log(f"  F3 score tests={sum(1 for t in TESTS if t.get('part')=='f3' and t.get('kind')=='score')}")
    return f3_summaries


def run_f3_roi(f3_alt, f3_games, sf_f3, fits_final):
    log("=== F3 real-ask taker ROI (alt rungs, exact ceil 0.07 fee, spread<=0.05) ===")
    legs = _prep_f3_legs(f3_alt, f3_games)
    arm_rows = []
    arm_trades = []
    for variant in ["CP_PBP", "CP_PBP_CREATIVE", "CP_NW_BASE"]:
        p = predict_f3_variant(legs, f3_games, sf_f3, variant, fits_final)
        for market_key in ["ALL_ALT", "total", "spread"]:
            base_mask = legs["alt"].to_numpy(bool)
            if market_key != "ALL_ALT":
                base_mask = base_mask & (legs["market"] == market_key).to_numpy()
            if base_mask.sum() < MIN_CELL_N:
                continue
            for band_name, lo, hi in BANDS_F3:
                for policy in ["yes", "no", "edge"]:
                    sub = legs.loc[base_mask].copy()
                    pv = p[base_mask]
                    ya = sub["ya"].to_numpy(float)
                    na = sub["na"].to_numpy(float)
                    yv = sub["y_yes"].to_numpy(float)
                    if policy == "yes":
                        side_yes = np.ones(len(sub), dtype=bool)
                        price = ya
                        won = yv > 0.5
                        model_p = pv
                        keep = (price >= lo) & (price <= hi)
                    elif policy == "no":
                        side_yes = np.zeros(len(sub), dtype=bool)
                        price = na
                        won = yv < 0.5
                        model_p = 1.0 - pv
                        keep = (price >= lo) & (price <= hi)
                    else:
                        ey = pv - ya - kalshi_fee(ya, TAKER)
                        en = (1.0 - pv) - na - kalshi_fee(na, TAKER)
                        s_yes = ey >= en
                        best = np.where(s_yes, ey, en)
                        price_c = np.where(s_yes, ya, na)
                        keep = (best > 0.01) & (price_c >= lo) & (price_c <= hi)
                        side_yes = s_yes
                        price = price_c
                        won = np.where(s_yes, yv > 0.5, yv < 0.5)
                        model_p = np.where(s_yes, pv, 1.0 - pv)
                    arm = f"{variant}|{market_key}|{band_name}|{policy}"
                    sub = sub.loc[keep].copy()
                    if len(sub) < MIN_CELL_N:
                        arm_rows.append(dict(arm=arm, variant=variant, market=market_key,
                                             band=band_name, policy=policy,
                                             n=int(len(sub)), status="skipped_n<min"))
                        continue
                    sub["side"] = np.where(side_yes[keep], "yes", "no")
                    sub["price"] = pd.to_numeric(price[keep], errors="coerce")
                    sub["won"] = np.asarray(won)[keep]
                    sub["model_p"] = np.asarray(model_p)[keep]
                    sub = sub[(sub["price"] > 0) & (sub["price"] < 1) & sub["price"].notna()].copy()
                    if len(sub) < MIN_CELL_N:
                        arm_rows.append(dict(arm=arm, variant=variant, market=market_key,
                                             band=band_name, policy=policy,
                                             n=int(len(sub)), status="skipped_price"))
                        continue
                    price_v = sub["price"].to_numpy(float)
                    won_v = sub["won"].to_numpy(bool)
                    fee = kalshi_fee(price_v, TAKER)
                    profit = np.where(won_v, 1.0 - price_v, -price_v) - fee
                    cost = price_v + fee
                    roi_point = float(profit.sum() / max(cost.sum(), 1e-9))
                    gids = sub["gid"].astype(str).to_numpy()
                    dates = sub["sd"].astype(str).to_numpy()
                    arm_rows.append(dict(
                        arm=arm, variant=variant, market=market_key, band=band_name,
                        policy=policy, n=int(len(sub)),
                        n_games=int(sub["gid"].nunique()), n_dates=int(sub["sd"].nunique()),
                        avg_price=float(price_v.mean()), hit_rate=float(won_v.mean()),
                        roi=roi_point, model_conditioned=bool(policy == "edge"), status="ok"))
                    arm_trades.append(dict(label=arm, variant=variant, market=market_key,
                                           band=band_name, policy=policy, trades=sub))
                    for cl_name, clv in [("gid", gids), ("date", dates)]:
                        br = boot_roi(profit, cost, clv, seed=next_seed())
                        rec = dict(
                            id=f"ROI|{arm}|{cl_name}", part="f3",
                            family=f"f3_roi_{variant}_{market_key}", kind="roi",
                            variant=variant, market=market_key, band=band_name,
                            policy=policy, fold="F3", cluster=cl_name, n=int(len(sub)),
                            n_games=int(sub["gid"].nunique()),
                            n_dates=int(sub["sd"].nunique()),
                            avg_price=float(price_v.mean()), hit_rate=float(won_v.mean()),
                            roi=roi_point, ci=br["ci"], p_value=br["p_two"],
                            n_clusters=br["n_clusters"], status="ok")
                        TESTS.append(rec)
    log(f"  ROI arms={len(arm_trades)} formal ROI tests="
        f"{sum(1 for t in TESTS if t.get('kind')=='roi')}")
    return arm_trades, arm_rows


def run_maker_sim(arm_trades):
    log("=== maker fill-conditional sim (FBQ-404 shadow_sim via maker_fill_simulator) ===")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing", arms=[], shadow_cache_rows=0, n_matched=0,
                    n_maker_arms_matched=0, n_maker_tests=0, shadow_dates=[], shadow_series=[],
                    note="shadow_sim.parquet missing")
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"  maker simulator load failed: {e}")
        return dict(error=str(e), arms=[], shadow_cache_rows=0, n_matched=0,
                    n_maker_arms_matched=0, n_maker_tests=0, shadow_dates=[], shadow_series=[],
                    note=str(e))
    arms_out = []
    matched_total = 0
    matched_store = {}
    for arm in arm_trades:
        tr = arm["trades"]
        if tr is None or len(tr) < MIN_CELL_N:
            continue
        if "slate_date" not in tr.columns:
            tr = tr.copy()
            tr["slate_date"] = tr["sd"].astype(str)
        sm = sh[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid",
                 "L_1c", "fill_1c", "ask"]].copy()
        sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd", "ask": "_sh_ask"})
        m = tr.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
        n_match = int(len(m))
        matched_total += n_match
        arms_out.append(dict(arm=arm["label"], variant=arm["variant"], market=arm["market"],
                             band=arm["band"], policy=arm["policy"], n_trades=int(len(tr)),
                             n_matched=n_match, cov=float(n_match / max(len(tr), 1))))
        if n_match >= MIN_CELL_N:
            m["gid"] = m["_sh_gid"].astype(str)
            m["slate_date"] = m["_sh_sd"].astype(str)
            m["hit"] = m["won"].astype(float)
            matched_store[arm["label"]] = m
            for lim_col, fill_col, tag in [("L_bid", "fill_bid", "bid"), ("L_1c", "fill_1c", "bid1c")]:
                st = ms.cell_stats(m, lim_col, fill_col, B=B_BOOT, seed=next_seed(), include_date=True)
                if st is None:
                    continue
                pt = st["point"]
                for cl_name in ["gid", "date"]:
                    bg = st.get("ci_gid" if cl_name == "gid" else "ci_date", {})
                    p_pos = bg.get("p_roi_fill_pos")
                    rec = dict(
                        id=f"MAKER|{arm['label']}|{tag}|{cl_name}", part="f3", kind="maker",
                        family="f3_maker", variant=arm["variant"], market=arm["market"],
                        band=arm["band"], policy=arm["policy"], fold="F3", cluster=cl_name,
                        n=int(pt.get("n", len(m))), n_fill=int(pt.get("n_fill", 0)),
                        fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                        y_fill=pt.get("y_fill"), adverse_vs_all=pt.get("adverse_vs_all"),
                        roi_uncond=pt.get("roi_uncond_ceil"),
                        roi_fill=pt.get("roi_fill_ceil"),
                        ci=bg.get("roi_fill_ceil"), p_value=p_pos,
                        n_clusters=bg.get("n_clusters"), status="ok")
                    TESTS.append(rec)
    log(f"  maker matched_total={matched_total} matched_arms={len(matched_store)}")
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)), n_matched=int(matched_total),
                n_maker_arms_matched=len(matched_store),
                n_maker_tests=int(sum(1 for t in TESTS if t.get("kind") == "maker")),
                shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
                shadow_series=sorted(sh["series"].astype(str).unique().tolist()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil. shadow_sim cache holds "
                      "NCAAB totals/spreads and NBA/NHL props only; KXNFLSPREAD/KXNFLTOTAL have "
                      "zero overlap, so no maker ROI or |Delta_AS| claim is made."))


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp pred files deleted after)
# ---------------------------------------------------------------------------
def run_frozen_eval(f3_alt, f3_games, sf_f3, fits_final):
    log("=== frozen_evaluator + blind_recompute on primary F3 CP_PBP_CREATIVE diagnostic ===")
    fsum = dict(preds_rows=0, variant="F3_NFL_CP_PBP_CREATIVE_alt_all",
                guidance="F3 mapped real Kalshi KXNFLSPREAD/KXNFLTOTAL alt legs; p_market=real yes ask; taker fee")
    blind_summary = None
    WORK.mkdir(parents=True, exist_ok=True)
    tmp_csv = WORK / "tmp_preds_F3.csv"
    outj = WORK / "tmp_eval_F3.json"
    cpath = WORK / "tmp_claimed.json"
    try:
        if f3_alt is None or len(f3_alt) < 20:
            fsum["error"] = "insufficient F3 alt legs"
            return fsum, blind_summary
        legs = _prep_f3_legs(f3_alt, f3_games)
        p_full = predict_f3_variant(legs, f3_games, sf_f3, "CP_PBP_CREATIVE", fits_final)
        pdf = pd.DataFrame({
            "outcome": legs["y_yes"].astype(int).to_numpy(),
            "p_market": legs["ya"].to_numpy(float),
            "p_model": p_full,
            "date": legs["sd"].astype(str).to_numpy(),
            "gid": legs["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": legs["ticker"].astype(str).to_numpy(),
            "series": legs["series"].astype(str).to_numpy(),
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_NFL_CP_PBP_CREATIVE_alt_all",
               "--family", "fbq602_nfl_compound_poisson_drive_pmf", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keep_keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "20", "--json"]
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
                if "fbq602_work" in s or "tmp_" in s:
                    bj = {"result": bj.get("result"), "n_recomputed": bj.get("n_recomputed"),
                          "tol": bj.get("tol"), "comparisons": bj.get("comparisons")}
            blind_summary = bj
        for pth in (tmp_csv, outj, cpath):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


def key_number_diagnostics(games, sf, fits_final, drives_df):
    log("key-number and drive-outcome diagnostics ...")
    dr = drives_df.merge(games[["gid", "since"]].drop_duplicates("gid"), on="gid", how="left")
    drive_share = {}
    for s, z in dr.groupby("since"):
        vc = z["cat"].value_counts(normalize=True).to_dict()
        drive_share[str(s)] = {str(k): float(vc.get(k, 0.0)) for k in CATS}
    h = games[games["since"].isin(ALL_HIST_PBP)
              & games["home_score"].notna() & games["away_score"].notna()].copy()
    h["abs_margin"] = (h["home_score"] - h["away_score"]).abs()
    h["total"] = h["home_score"] + h["away_score"]
    by_season = []
    for s, z in h.groupby("since"):
        rec = dict(season=str(s), n=int(len(z)), mean_total=float(z["total"].mean()),
                   sd_total=float(z["total"].std()), mean_abs_margin=float(z["abs_margin"].mean()))
        for k in [3, 6, 7, 10, 14]:
            rec[f"P_abs_margin_eq_{k}"] = float((z["abs_margin"] == k).mean())
        rec["P_key_totals"] = float(z["total"].isin([37, 40, 41, 43, 44, 47, 48, 51]).mean())
        by_season.append(rec)
    # model-implied exact key-number mass (final fit diagnostic, not OOS)
    model_mass = None
    try:
        gsub = h.reset_index(drop=True)
        sf_sub = sf[sf["gid"].astype(str).isin(set(gsub["gid"].astype(str)))].copy()
        pred = predict_cp_pbp(sf_sub, fits_final["CP_PBP_CREATIVE"])
        cdfs = build_cp_cdfs(gsub, pred)
        tot_pmf = np.diff(cdfs["total_cdf"], axis=1, prepend=0.0)
        marg_pmf = np.diff(cdfs["margin_cdf"], axis=1, prepend=0.0)
        model_mass = {}
        for k in [3, 6, 7, 10, 14]:
            ip = int(np.where(MARG_GRID == k)[0][0])
            ineg = int(np.where(MARG_GRID == -k)[0][0])
            model_mass[f"P_abs_margin_eq_{k}"] = float((marg_pmf[:, ip] + marg_pmf[:, ineg]).mean())
        keyidx = [int(np.where(TOT_GRID == v)[0][0]) for v in [37, 40, 41, 43, 44, 47, 48, 51]]
        model_mass["P_key_totals"] = float(tot_pmf[:, keyidx].sum(axis=1).mean())
        model_mass["n_games"] = int(len(gsub))
        model_mass["note"] = "final fit CP_PBP_CREATIVE on 2023-2025 (in-sample diagnostic only)"
    except Exception as e:
        model_mass = {"error": str(e)}
    log("  key-number diagnostics done")
    return dict(drive_share_by_season=drive_share, empirical_by_season=by_season,
                model_implied_key_mass=model_mass,
                note=("Exact drive-outcome shares from PBP 2023-2026 fixed_drive score deltas; "
                      "key margin numbers 3/6/7/10/14 and key totals 37/40/41/43/44/47/48/51; "
                      "model mass from exact compound-Poisson FFT PMFs."))


def realvig_audit():
    con = duckdb.connect()
    try:
        game_rows = con.execute(f"""
            SELECT sport, lower(market) market, price_source, count(*) n
            FROM read_parquet('{LEGS_PATH}')
            WHERE sport = 'NFL' AND lower(market) IN ('total','spread')
            GROUP BY 1,2,3
        """).df().to_dict("records")
        tl_rows = con.execute(f"""
            SELECT count(*) n FROM read_parquet('{LEGS_PATH}')
            WHERE sport = 'NFL' AND price_source = 'translated_main_fair'
              AND lower(market) IN ('total','spread')
        """).fetchone()[0]
    except Exception as e:
        game_rows = []
        tl_rows = None
        log(f"realvig audit legs read warning: {e}")
    con.close()
    oh = {}
    try:
        s = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        oh["events_by_sport_nfl"] = [
            dict(n=int(r[0]), date_min=r[1], date_max=r[2]) for r in
            s.execute("SELECT count(*), min(commence_time), max(commence_time) "
                      "FROM events WHERE sport='NFL'").fetchall()]
        s.close()
    except Exception as e:
        oh["error"] = str(e)
    return dict(
        nfl_game_line_price_source_rows=game_rows,
        translated_main_fair_game_line_rows=int(tl_rows) if tl_rows is not None else None,
        odds_hist_game_lines_present=False,
        odds_hist_audit=oh,
        note=("fs_parlay_legs has only NFL player-prop rows (no game total/spread rows; "
              "translated_main_fair game-line rows=0). F1/F2 uses real closing lines from "
              "data/raw/nfl_games.csv; F3 ROI uses real Kalshi asks only. Banned translated_main_fair / "
              "zero-vig synthetic rows are never used for ROI or EDGE claims."))


def apply_multiplicity():
    p = np.array([np.nan if t.get("p_value") is None else float(t.get("p_value")) for t in TESTS], float)
    qbh = bh_adjust(p)
    qholm = holm_adjust(p)
    for t, qb, qh in zip(TESTS, qbh, qholm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    fam = pd.Series([str(t.get("family", "")) for t in TESTS])
    for f in fam.unique():
        idx = np.where(fam.to_numpy() == f)[0]
        qf = bh_adjust(p[idx])
        for i, q in zip(idx, qf):
            TESTS[i]["q_bh_family"] = None if not np.isfinite(q) else float(q)
    n_total = len(TESTS)
    n_p = int(np.isfinite(p).sum())
    log(f"multiplicity: tests={n_total} with_p={n_p} BH<=0.05={int(np.nansum(qbh<=0.05))} "
        f"Holm<=0.05={int(np.nansum(qholm<=0.05))}")
    return dict(n_tests=n_total, n_with_p=n_p,
                n_bh_0_05=int(np.nansum(qbh <= 0.05)),
                n_holm_0_05=int(np.nansum(qholm <= 0.05)),
                n_family_bh_0_05=int(sum(1 for t in TESTS
                                         if t.get("q_bh_family") is not None and t["q_bh_family"] <= 0.05)),
                method="Benjamini-Hochberg + Holm across all formal tests; family-level BH also stored")


def compute_gates(coverage, f3_mapping, maker):
    def is_sig_improve(t):
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh")
        d = t.get("delta")
        return (d is not None and ci[1] is not None and q is not None
                and d < 0 and ci[1] < 0 and q <= 0.05)

    hist_b1 = [t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "score"
               and t.get("fold") in ("F1", "F2") and t.get("metric") in ("brier", "logloss")
               and t.get("baseline") == "B1_market_close" and is_sig_improve(t)]
    key = lambda t: (t.get("variant"), t.get("market"), t.get("metric"),
                     t.get("band"), t.get("cluster"))
    f1_keys = {key(t) for t in hist_b1 if t.get("fold") == "F1"}
    f2_keys = {key(t) for t in hist_b1 if t.get("fold") == "F2"}
    matched_hist = sorted(f1_keys & f2_keys)
    hist_pass_b1_F1 = bool(f1_keys)
    hist_pass_b1_F2 = bool(f2_keys)
    hist_pass_b1_matched = bool(matched_hist)
    hist_kalshi_mid_available = False
    hist_pass_both = bool(hist_pass_b1_matched and hist_kalshi_mid_available)

    # F3 score pass vs BOTH baselines for same key
    f3_score = [t for t in TESTS if t.get("part") == "f3" and t.get("kind") == "score"
                and t.get("metric") in ("brier", "logloss")]
    by_key = {}
    for t in f3_score:
        base = t.get("baseline")
        k = (t.get("variant"), t.get("market"), t.get("metric"), t.get("band"), t.get("cluster"))
        by_key.setdefault(k, {})[base] = t
    f3_b1_pass = [k for k, d in by_key.items() if is_sig_improve(d.get("B1_market_close"))
                  if d.get("B1_market_close") is not None]
    f3_mid_pass = [k for k, d in by_key.items() if d.get("Kalshi_mid") is not None
                   and is_sig_improve(d.get("Kalshi_mid"))]
    f3_both_pass = [k for k in f3_mid_pass if k in set(f3_b1_pass)]

    roi_tests = [t for t in TESTS if t.get("kind") in ("roi", "maker") and t.get("fold") == "F3"]
    roi_groups = {}
    for t in roi_tests:
        base_id = t["id"].rsplit("|", 1)[0]
        roi_groups.setdefault(base_id, {})[t.get("cluster")] = t
    both_pass = []
    gid_only = []
    maker_pass = []
    for base_id, d in roi_groups.items():
        g = d.get("gid")
        dt = d.get("date")
        g_ok = bool(g and g.get("ci") and g["ci"][0] is not None and g["ci"][0] > 0
                    and g.get("q_bh") is not None and g["q_bh"] <= 0.05)
        d_ok = bool(dt and dt.get("ci") and dt["ci"][0] is not None and dt["ci"][0] > 0
                    and dt.get("q_bh") is not None and dt["q_bh"] <= 0.05)
        if g_ok and d_ok:
            both_pass.append(base_id)
            if base_id.startswith("MAKER|"):
                maker_pass.append(base_id)
        elif g_ok:
            gid_only.append(base_id)
    as_pass = [t["id"] for t in TESTS if t.get("family") == "as_reduction"
               and t.get("fold") == "F3" and is_sig_improve(t)]
    n_dates = int(f3_mapping.get("n_dates") or 0)
    f3_series_dates_ge15 = bool(n_dates >= 15)
    taker_or_maker_pass = bool(both_pass) and f3_series_dates_ge15
    edge_flag = bool(hist_pass_both and taker_or_maker_pass)
    deploy_flag = bool(hist_pass_both or bool(as_pass))
    verdict = "EDGE" if edge_flag else ("DEPLOYABLE FIX" if deploy_flag else "NO EDGE")
    return dict(
        verdict=verdict, EDGE=edge_flag, DEPLOYABLE_FIX=deploy_flag,
        hist_pass_b1_F1=hist_pass_b1_F1, hist_pass_b1_F2=hist_pass_b1_F2,
        hist_pass_b1_matched=hist_pass_b1_matched,
        hist_kalshi_mid_baseline_available=hist_kalshi_mid_available,
        hist_pass_both_baselines=hist_pass_both,
        matched_hist_cells=[dict(variant=v, market=mk, metric=me, band=b, cluster=c)
                            for (v, mk, me, b, c) in matched_hist],
        f3_kalshi_mid_pass=bool(f3_mid_pass),
        n_f3_kalshi_mid_pass=len(f3_mid_pass),
        f3_score_b1_pass=bool(f3_b1_pass), n_f3_score_b1_pass=len(f3_b1_pass),
        f3_score_pass_both=bool(f3_both_pass), n_f3_score_pass_both=len(f3_both_pass),
        f3_score_pass_both_cells=[str(k) for k in f3_both_pass[:10]],
        f3_series_et_dates=int(n_dates), f3_series_et_dates_ge15=f3_series_dates_ge15,
        coverage_gate=bool(coverage.get("full_f3_coverage_gate")),
        f3_roi_pass_both=bool(both_pass), n_f3_roi_pass_both=len(both_pass),
        n_f3_roi_pass_gid_only=len(gid_only), f3_roi_root_pass=both_pass[:10],
        maker_roi_pass=bool(maker_pass), n_maker_roi_pass=len(maker_pass),
        maker_matched_trades=int(maker.get("n_matched", 0)),
        maker_shadow_dates=len(maker.get("shadow_dates", []) or []),
        adverse_sel_reduction_pass=bool(as_pass), n_as_pass=len(as_pass),
        gate_note=("EDGE requires beating BOTH B1_market_close AND Kalshi mid on F1/F2 OOS "
                   "Brier/logloss (clustered CI, BH q<=0.05) AND positive real-ask taker or "
                   "fill-conditional maker ROI on 15+ ET-date Dec-2026 F3 (both gid & date CIs>0, "
                   "q<=0.05). Historical Kalshi mid for NFL 2023-2025 is absent locally, and "
                   "KXNFLSPREAD/KXNFLTOTAL F3 spans 9 ET dates (<15), so strict both-gate cannot "
                   "be certified."))


# ---------------------------------------------------------------------------
# Reporting / artifacts
# ---------------------------------------------------------------------------
def fmt(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "-"
    if pct:
        return f"{v*100:.2f}%"
    return f"{v:.{nd}f}"


def md_table(headers, rows):
    L = ["| " + " | ".join(headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def save_outputs(result):
    write_json(OUT_JSON, result)
    log(f"wrote {OUT_JSON.name}")
    r = result
    g = r["gates"]
    cov = r["f3_coverage"]
    L = []
    L.append("# FBQ-602: NFL Exact Compound-Poisson Drive-Scoring PMF "
             "(Drives x {0,3,6,7,8} Points/Drive) for Exact Score, Alt-Spread & Alt-Total Pricing")
    L.append("")
    L.append(f"**Verdict: {g['verdict']}** (`EDGE={g['EDGE']}`, `DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`). "
             "Research only; zero live wiring; zero bets; no API/secrets; no SQLite writes.")
    L.append("")
    L.append("## 1. Data, Split & Structural Limits")
    L.append(f"- Historical games: `data/raw/nfl_games.csv` REG 2020-2026, n={r['data_summary']['n_games']:,}, "
             f"scored={r['data_summary']['n_scored']:,}; seasons={r['data_summary']['seasons']}. "
             "F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; "
             "multi-season expanding WF folds M1-M5 2020-2025; zero gid overlap; Nov 28-29 excluded.")
    L.append(f"- PBP drive outcomes: PBP play-by-play gzip files (2023-2026) in "
             f"`research/nfl_specialist/ns9_cos028/raw/` (fixed_drive score deltas) "
             f"drives={r['data_summary']['n_drives']:,}, games={r['data_summary']['n_drive_games']:,}; "
             "PBP drive-level data starts 2023, so PBP-enriched variants cover F1/F2/F3 while "
             "CP_NW variants cover the 2020-2025 multi-fold WF.")
    L.append(f"- Causal nfl_week priors: `data/raw/nfl_week_*.csv` team-game scoring/plays/TO/pat/2pt "
             f"strictly prior-date rolling <=10 games; side rows={r['data_summary']['n_side_rows']:,} "
             f"(PBP prior share={fmt(r['data_summary']['pbp_prior_share'],3)}).")
    L.append("- Structural limits reported honestly: (a) historical Kalshi mid for NFL 2023-2025 does "
             "not exist locally (quote_time_log begins 2026-12-03), so the strict 'beat BOTH B1 and "
             "Kalshi mid on F1/F2' gate is unverifiable historically; (b) KXNFLSPREAD/KXNFLTOTAL F3 "
             f"spans {g['f3_series_et_dates']} ET dates (<15) while global F3 coverage gate="
             f"{g['coverage_gate']}; (c) shadow_sim has zero KXNFL rows so no maker claim.")
    L.append("")
    L.append("## 2. Exact Compound-Poisson Drive-Scoring PMF")
    L.append("Team score PMF is the exact compound-Poisson discrete distribution "
             "`G(z)=exp(lambda*(sum_k p_k z^k - 1))`, `k in {0,3,6,7,8}`, evaluated on unit roots "
             "and inverted with an exact discrete FFT (no Monte Carlo, no simulation noise). "
             "Home+away score -> total PMF; home-away score -> margin PMF via FFT convolution. "
             "`CP_NW` uses causal nfl_week scoring/plays proxies; `CP_PBP` fits causal expected drives "
             "(PoissonRegressor on prior-drive features) and drive-outcome multinomial "
             "(LogisticRegression on prior drive rates + context) on the train fold only; "
             "`CP_*_CREATIVE` adds t2735u creative features (2pt aggression/league trend, pace x pass, "
             "pass/TO mismatch, dome x pass, opponent scoring allowed).")
    L.append("")
    knd = r["key_number_diagnostics"]
    L.append("### Exact drive-outcome shares (PBP fixed_drive score deltas)")
    rows = []
    for s, d in knd["drive_share_by_season"].items():
        rows.append([s] + [fmt(d.get(str(k)), 4) for k in CATS])
    L.append(md_table(["season", "P(0)", "P(3)", "P(6)", "P(7)", "P(8)"], rows))
    L.append("")
    L.append("### Key-number mass (REG 2023-2025; exact FFT PMF vs empirical, final-fit diagnostic)")
    rows = []
    for z in knd["empirical_by_season"]:
        rows.append([z["season"], z["n"], fmt(z["mean_total"], 2), fmt(z["sd_total"], 2),
                     fmt(z.get("P_abs_margin_eq_3"), 4), fmt(z.get("P_abs_margin_eq_6"), 4),
                     fmt(z.get("P_abs_margin_eq_7"), 4), fmt(z.get("P_abs_margin_eq_10"), 4),
                     fmt(z.get("P_abs_margin_eq_14"), 4), fmt(z.get("P_key_totals"), 4)])
    mm = knd.get("model_implied_key_mass") or {}
    if mm and "error" not in mm:
        rows.append(["MODEL_FFT", mm.get("n_games"), "-", "-",
                     fmt(mm.get("P_abs_margin_eq_3"), 4), fmt(mm.get("P_abs_margin_eq_6"), 4),
                     fmt(mm.get("P_abs_margin_eq_7"), 4), fmt(mm.get("P_abs_margin_eq_10"), 4),
                     fmt(mm.get("P_abs_margin_eq_14"), 4), fmt(mm.get("P_key_totals"), 4)])
    L.append(md_table(["season", "n", "mean_total", "sd_total", "P|m|=3", "P|m|=6",
                       "P|m|=7", "P|m|=10", "P|m|=14", "P(key totals)"], rows))
    L.append("")
    L.append("## 3. F1/F2 OOS Scoring vs B1_market_close (clustered 95% CI, BH q)")
    L.append(f"- Hist formal tests={r['multiplicity']['n_tests']} total; BH<=0.05="
             f"{r['multiplicity']['n_bh_0_05']}, Holm<=0.05={r['multiplicity']['n_holm_0_05']}.")
    L.append(f"- B1 pass F1={g['hist_pass_b1_F1']} F2={g['hist_pass_b1_F2']} "
             f"matched={g['hist_pass_b1_matched']} cells={len(g['matched_hist_cells'])}; "
             f"historical Kalshi-mid baseline available={g['hist_kalshi_mid_baseline_available']}; "
             f"strict both-baseline pass={g['hist_pass_both_baselines']}.")
    hsum = r["hist_summaries"]
    rows = []
    for fold in ["F1", "F2"]:
        for market in ["total", "spread"]:
            for variant in HIST_VARIANTS:
                z = [x for x in hsum if x["fold"] == fold and x["market"] == market
                     and x["variant"] == variant]
                if z:
                    x = z[0]
                    rows.append([fold, market, variant, x["n_legs"], fmt(x["brier"], 5),
                                 fmt(x["brier_b1"], 5), fmt(x["delta_brier"], 5),
                                 fmt(x["delta_logloss"], 5)])
    L.append(md_table(["fold", "market", "variant", "n_alt_legs", "brier", "brier_B1",
                       "delta_brier", "delta_logloss"], rows))
    L.append("")
    L.append("### Multi-season expanding WF 2020-2025 (CP_NW variants vs B1_market_close)")
    rows = []
    for x in r["multi_summaries"]:
        rows.append([x["fold"], x["train_seasons"], x["test_season"], x["market"], x["variant"],
                     x["n_legs"], fmt(x["brier"], 5), fmt(x["brier_b1"], 5),
                     fmt(x["delta_brier"], 5), fmt(x["delta_logloss"], 5)])
    L.append(md_table(["fold", "train", "test", "market", "variant", "n", "brier",
                       "brier_B1", "delta_brier", "delta_logloss"], rows) if rows else "- No multi folds.")
    L.append("")
    L.append("### BH<=0.10 hist/multi cells (improvement = delta<0)")
    cells = sorted([t for t in r["tests"] if t.get("part") in ("hist", "multi")
                    and t.get("q_bh") is not None and t["q_bh"] <= 0.10],
                   key=lambda x: x["q_bh"])[:25]
    if cells:
        L.append(md_table(["id", "n", "delta", "CI", "p", "q_BH"],
                          [[t["id"], t["n"], fmt(t["delta"], 5),
                            f"[{fmt(t['ci'][0],5)},{fmt(t['ci'][1],5)}]",
                            fmt(t["p_value"], 4), fmt(t["q_bh"], 4)] for t in cells]))
    else:
        L.append("- No hist/multi cell reached q_BH<=0.10.")
    L.append("")
    L.append("## 4. F3 Dec-2026 Real Kalshi Asks (ET slate_date, full coverage gate)")
    L.append(f"- Global F3 coverage gate={cov['full_f3_coverage_gate']}: quote_time_log "
             f"{cov['quote_time_log']['rows']:,} rows / {cov['quote_time_log']['unique_legs']:,} legs / "
             f"{cov['quote_time_log']['et_dates']} ET dates ({cov['quote_time_log']['date_min']}.."
             f"{cov['quote_time_log']['date_max']}); results.jsonl {cov['results_jsonl']['n_rows']:,} rows / "
             f"{cov['results_jsonl']['unique_settled_dates']} dates.")
    L.append(f"- KXNFL series: {cov['cov_series']}; mapped tickers={r['f3_mapping']['n_tickers_scanned']}, "
             f"game-keys mapped={r['f3_mapping']['n_game_keys_mapped_to_2026']}, "
             f"scored={r['f3_mapping']['n_game_keys_scored']}, dropped unsettled={r['f3_mapping']['n_rows_dropped_outcome_unavailable']}, "
             f"alt legs={r['f3_mapping']['n_alt_legs']}, ET dates={r['f3_mapping']['n_dates']} "
             f"({r['f3_mapping']['date_min']}..{r['f3_mapping']['date_max']}).")
    L.append("")
    L.append("### F3 scoring vs BOTH B1_market_close and Kalshi mid (alt rungs)")
    rows = []
    for x in r["f3_score_summaries"]:
        rows.append([x["variant"], x["market"], x["band"], x["n"], fmt(x["brier"], 5),
                     fmt(x["brier_b1"], 5), fmt(x["brier_mid"], 5), fmt(x["logloss"], 5),
                     fmt(x["logloss_b1"], 5), fmt(x["logloss_mid"], 5)])
    L.append(md_table(["variant", "market", "band", "n", "brier", "brier_B1", "brier_mid",
                       "logloss", "logloss_B1", "logloss_mid"], rows) if rows else "- No F3 alt legs.")
    L.append(f"- F3 score pass vs B1={g['f3_score_b1_pass']} ({g['n_f3_score_b1_pass']}); "
             f"vs Kalshi mid={g['f3_kalshi_mid_pass']} ({g['n_f3_kalshi_mid_pass']}); "
             f"vs BOTH={g['f3_score_pass_both']} ({g['n_f3_score_pass_both']}).")
    L.append("")
    L.append("### F3 real-ask taker ROI arms (exact ceil 0.07 fee; spread<=0.05; alt rungs)")
    arows = []
    for a in r["roi_arms"]:
        if a.get("status") != "ok":
            continue
        arows.append([a["arm"], a["n"], a["n_games"], a["n_dates"], fmt(a["avg_price"], 3),
                      fmt(a["hit_rate"], 3), fmt(a["roi"], 4, pct=True)])
    arows = sorted(arows, key=lambda x: x[0])[:80]
    L.append(md_table(["arm", "n", "games", "dates", "avg_price", "hit_rate", "roi_post_fee"],
                      arows) if arows else "- No taker arm reached min n.")
    L.append(f"- F3 ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, "
             f"gid-only={g['n_f3_roi_pass_gid_only']}); roots={g['f3_roi_root_pass']}.")
    L.append("")
    L.append("## 5. Maker Fill-Conditional Simulation & Multiplicity")
    mk = r["maker"]
    L.append(f"- maker_fill_simulator.py on `fbq404_work/shadow_sim.parquet`: score_rows="
             f"{mk.get('shadow_cache_rows')}, matched_trades={mk.get('n_matched')}, "
             f"matched_arms={mk.get('n_maker_arms_matched')}, maker_tests={mk.get('n_maker_tests')}.")
    L.append(f"- shadow_sim dates={len(mk.get('shadow_dates') or [])}, series={mk.get('shadow_series')}. "
             f"{mk.get('note')}")
    L.append(f"- |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}).")
    L.append(f"- Multiplicity: {r['multiplicity']['method']}; total tests="
             f"{r['multiplicity']['n_tests']}, with p={r['multiplicity']['n_with_p']}, "
             f"BH<=0.05={r['multiplicity']['n_bh_0_05']}, Holm<=0.05={r['multiplicity']['n_holm_0_05']}, "
             f"family BH<=0.05={r['multiplicity']['n_family_bh_0_05']}.")
    L.append("")
    L.append("## 6. Frozen Evaluator / Blind Recompute & Guardrails")
    L.append(f"- Frozen evaluator variant: {r['frozen_evaluator'].get('variant')}; metrics="
             f"{json.dumps(sanitize(r['frozen_evaluator'].get('metrics')))}")
    L.append(f"- blind_recompute={json.dumps(sanitize(r.get('blind_recompute')))[:600]}")
    L.append(f"- Real-vig audit: {r['realvig_audit']['note']} "
             f"(translated_main_fair game-line rows="
             f"{r['realvig_audit']['translated_main_fair_game_line_rows']}).")
    L.append("- Guardrails: zero translated_main_fair rows; ET slate_date UTC->America/New_York joins; "
             "Nov 28-29 excluded; full multi-date Dec-2026 quote_time_log + results.jsonl coverage gate; "
             "zero SQLite writes (odds_hist.db opened ?mode=ro audit only); read-only derived inputs; "
             "no live wiring/bets/API/secrets/git push; temp prediction dumps deleted.")
    L.append("")
    L.append("## 7. Verdict & Why")
    L.append(f"- **Verdict: {g['verdict']}** (`EDGE={g['EDGE']}`, `DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`).")
    L.append(f"- **{r['why_verdict']}**")
    L.append(f"- Gate note: {g['gate_note']}")
    L.append("")
    L.append("## 8. Artifacts")
    L.append(f"- Script: `{OUT_SCRIPT.name}`; Metrics: `{OUT_JSON.name}`; Report: `{OUT_MD.name}`; "
             "5-line verified summary appended to `MASTER_FINDINGS.md`.")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")
    ml = r["master_lines"]
    try:
        rv = subprocess.run(["python3", str(VERIFY), str(OUT_JSON)], capture_output=True, text=True)
        vtxt = (rv.stdout or "")[-600:]
        log(f"verify_study_evidence rc={rv.returncode}: "
            f"{vtxt.strip().splitlines()[-1] if vtxt.strip() else ''}")
        if rv.returncode == 0:
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n" + "\n".join(ml) + "\n")
            log("appended 5-line summary to MASTER_FINDINGS.md")
        else:
            log(f"verify failed; not appending MASTER_FINDINGS: {vtxt}")
    except Exception as e:
        log(f"verify/append warning: {e}")


def main():
    guard_no_overwrite(OUT_JSON)
    guard_no_overwrite(OUT_MD)
    games = load_games()
    week_df, week_lg = build_week_features(games)
    pbp_team, pbp_lg, drives_df = build_pbp_features(games)
    sf = build_side_features(games, week_df, week_lg, pbp_team, pbp_lg)
    f3_legs_all, coverage, f3_mapping, res_map = load_f3_panel(games)

    hs = run_hist_decomp(games, sf, drives_df)
    ms = run_multi_folds(games, sf)

    f3_gids = sorted(set(f3_legs_all["gid"].astype(str))) if len(f3_legs_all) else []
    f3_games = games[games["gid"].astype(str).isin(f3_gids)].copy().reset_index(drop=True)
    sf_f3 = sf[sf["gid"].astype(str).isin(f3_gids)].copy()
    f3_alt = f3_legs_all[f3_legs_all["alt"]].copy().reset_index(drop=True)
    log(f"F3 games with features/scores={len(f3_games)} legs={len(f3_legs_all)} alt={len(f3_alt)}")

    tr_final = games[games["since"].isin(ALL_HIST_PBP)
                     & games["home_score"].notna() & games["away_score"].notna()
                     & games["total_line"].notna() & games["spread_line"].notna()].copy()
    b1_final = fit_b1(tr_final)
    fits_final = {}
    for v in PBP_VARIANTS:
        fits_final[v] = fit_cp_pbp(sf, drives_df, set(tr_final["gid"].astype(str)),
                                   creative=(v == "CP_PBP_CREATIVE"))
        log(f"final fit {v}: train_games={fits_final[v]['n_train_games']} "
            f"drives={fits_final[v]['n_train_drives']} mean_drives={fits_final[v]['lam_drives_mean']:.2f}")

    f3_summaries = run_f3_scoring(f3_alt, f3_games, sf_f3, b1_final, fits_final)
    arm_trades, arm_rows = run_f3_roi(f3_alt, f3_games, sf_f3, fits_final)
    maker = run_maker_sim(arm_trades)
    frozen_eval, blind_recompute = run_frozen_eval(f3_alt, f3_games, sf_f3, fits_final)
    knd = key_number_diagnostics(games, sf, fits_final, drives_df)
    mult = apply_multiplicity()
    gates = compute_gates(coverage, f3_mapping, maker)

    data_summary = dict(
        n_games=int(len(games)),
        n_scored=int((games["home_score"].notna() & games["away_score"].notna()).sum()),
        seasons={str(k): int(v) for k, v in games["since"].value_counts().sort_index().items()},
        n_drives=int(len(drives_df)),
        n_drive_games=int(drives_df["gid"].nunique()),
        n_side_rows=int(len(sf)), pbp_prior_share=float(sf["pbp_has_prior"].mean()),
        note=("PBP drive outcomes from fixed_drive score deltas 2023-2026; causal nfl_week priors "
              "strictly prior-date rolling; zero gid overlap; Nov 28-29 excluded."))

    matched = gates["matched_hist_cells"]
    both = gates["n_f3_roi_pass_both"]
    if gates["EDGE"]:
        why = (f"Matched F1&F2 OOS Brier/logloss beat vs BOTH baselines in {len(matched)} cell(s) "
               f"and F3 real-ask net-of-fee ROI in {both} arm(s).")
    elif gates["DEPLOYABLE_FIX"]:
        why = "Matched F1/F2 both-baseline beat or F3 adverse-selection reduction passed the gate."
    else:
        why = ("The exact compound-Poisson drive-scoring PMF did not certify the strict both-baseline "
               "gate: historical Kalshi mid is unavailable for F1/F2 (only B1_market_close can be "
               "tested), KXNFLSPREAD/KXNFLTOTAL F3 spans only "
               f"{gates['f3_series_et_dates']} ET dates (<15), and F3 real-ask net-of-fee ROI both-cluster "
               f"pass={gates['f3_roi_pass_both']} (n={both}); no maker overlap (shadow_sim zero KXNFL rows). "
               "F1/F2 B1 beat pass="
               f"{gates['hist_pass_b1_matched']} (cells={len(matched)}).")

    result = dict(
        study=STUDY,
        title="NFL Exact Compound-Poisson Drive-Scoring PMF (Drives x {0,3,6,7,8}) for Exact Score, Alt-Spread & Alt-Total Pricing",
        verdict=gates["verdict"], EDGE=gates["EDGE"], DEPLOYABLE_FIX=gates["DEPLOYABLE_FIX"],
        gates=gates, why_verdict=why, data_summary=data_summary,
        hist_summaries=hs["hist_summaries"], multi_summaries=ms["multi_summaries"],
        key_number_diagnostics=knd, f3_coverage=coverage, f3_mapping=f3_mapping,
        f3_score_summaries=f3_summaries, roi_arms=arm_rows, maker=maker,
        frozen_evaluator=frozen_eval, blind_recompute=blind_recompute,
        realvig_audit=realvig_audit(), multiplicity=mult, tests=TESTS, master_lines=[],
        hist_kalshi_mid_available=False,
        historical_baseline_note=("No historical 2023-2025 Kalshi mid for NFL game alt lines exists "
                                  "locally (quote_time_log starts 2026-12-03); F1/F2 baseline is "
                                  "B1_market_close, Kalshi mid baseline is F3 only."))

    best_rows = sorted([t for t in TESTS if t.get("kind") == "score" and t.get("part") == "hist"],
                       key=lambda x: x["delta"])[:3]
    best_txt = "; ".join(
        f"{t['variant']}|{t['market']}|{t['fold']}|{t['metric']}|{t['band']} "
        f"delta={t['delta']:.5f} q={t['q_bh'] if t['q_bh'] is not None else float('nan'):.3f}"
        for t in best_rows) if best_rows else "none"
    best_txt = best_txt.replace("nan", "-")
    roi_ok = [a for a in arm_rows if a.get("status") == "ok"]
    best_roi = max(roi_ok, key=lambda a: a["roi"]) if roi_ok else None
    best_roi_txt = (f"{best_roi['arm']} n={best_roi['n']} ROI={best_roi['roi']*100:.2f}%"
                    if best_roi else "none")
    result["master_lines"] = [
        "## FBQ-602 verified summary (2026-12-25)",
        f"1. **FBQ-602 NFL exact compound-Poisson drive-scoring PMF (drives x {{0,3,6,7,8}} points/drive, "
        f"exact FFT, zero MC noise): verdict={gates['verdict']}** (EDGE={gates['EDGE']}, "
        f"DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}; B=2000 gid/ET-date bootstrap; formal tests={mult['n_tests']}, "
        f"BH<=0.05={mult['n_bh_0_05']}, Holm<=0.05={mult['n_holm_0_05']}; global F3 coverage gate="
        f"{coverage['full_f3_coverage_gate']}; KXNFL series ET dates={gates['f3_series_et_dates']}).",
        f"2. **Data/model:** games={data_summary['n_games']} scored={data_summary['n_scored']} "
        f"seasons={data_summary['seasons']}; PBP drives={data_summary['n_drives']} "
        f"({data_summary['n_drive_games']} games); F1 2023->2024 and F2 2023-24->2025 plus multi-fold "
        f"M1-M5 2020-2025; key-number mass table (3/6/7/10/14 + key totals) in JSON/MD; "
        f"translated_main_fair rows used=0.",
        f"3. **F1/F2 OOS vs B1_market_close:** B1 pass F1={gates['hist_pass_b1_F1']} "
        f"F2={gates['hist_pass_b1_F2']} matched={gates['hist_pass_b1_matched']} "
        f"cells={len(matched)}; historical Kalshi-mid baseline available=False -> strict both-baseline "
        f"pass=False; best cells={best_txt}.",
        f"4. **F3 Dec-2026 real Kalshi:** mapped alt legs={f3_mapping['n_alt_legs']} "
        f"({f3_mapping['n_game_keys_scored']} games/{f3_mapping['n_dates']} ET dates); F3 score pass "
        f"vs B1={gates['f3_score_b1_pass']} ({gates['n_f3_score_b1_pass']}), vs Kalshi mid="
        f"{gates['f3_kalshi_mid_pass']} ({gates['n_f3_kalshi_mid_pass']}), vs BOTH="
        f"{gates['f3_score_pass_both']} ({gates['n_f3_score_pass_both']}); real-ask taker ROI pass "
        f"both-cluster={gates['f3_roi_pass_both']} (both={both}, gid-only={gates['n_f3_roi_pass_gid_only']}); "
        f"best arm={best_roi_txt}; maker sim matched={maker.get('n_matched')} (shadow_sim zero KXNFL "
        f"rows -> no maker claim); |Delta_AS| pass={gates['adverse_sel_reduction_pass']}.",
        f"5. **Artifacts/guardrails:** `research/freebuff_runs/{OUT_SCRIPT.name}`, "
        f"`research/freebuff_runs/{OUT_JSON.name}`, `research/freebuff_runs/{OUT_MD.name}`; "
        f"frozen_evaluator+blind_recompute on F3 CP_PBP_CREATIVE diagnostic (rows={frozen_eval.get('preds_rows')}) "
        f"then temp preds deleted; ET slate_date joins, Nov 28-29 excluded, spread<=0.05 exact ceil fees, "
        f"no SQLite writes/live wiring/API/secrets/bets/git push.",
    ]

    save_outputs(result)
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
        for p in [HERE / f"{STEM}_preds.csv", HERE / f"{STEM}_predictions.parquet",
                  HERE / f"{STEM}_oos_predictions.parquet"]:
            if p.exists():
                p.unlink()
    except Exception as e:
        log(f"cleanup warning: {e}")
    log(f"DONE verdict={gates['verdict']} tests={mult['n_tests']} BH<=0.05={mult['n_bh_0_05']} "
        f"elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()




