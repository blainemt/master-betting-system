#!/usr/bin/env python3
"""FBQ-591: Live In-Game NFL Halftime Deficit (>=10 pts) Trailing-Script
Pass-Volume Surge -> 2H QB/WR Rec-Yds YES & Lead-RB Carry-Drop NO.

Research only. Zero live wiring, zero bets/orders/API calls, no credential reads.
Read-only derived parquet/csv only; read-only SQLite URI (?mode=ro) audit only.
All new files stay inside research/freebuff_runs/. All intermediate prediction
dumps are deleted after frozen_evaluator.py / blind_recompute.py run.

What is tested
--------------
1. First stage (PBP 2023-2026, nflverse): at halftime, teams trailing by >=10
   points show a 2H pass-rate / pass-oe surge; teams leading by >=10 show a
   clock-kill 2H rush shift and lead-RB carry drop. Game/date cluster bootstrap.
2. Historical real-vig market panel (2023-2025, book_2023_2025 consensus_main):
   player_reception_yds + player_rush_yds YES/over main lines, ask=1/over_decimal,
   vig<=0.05, zero translated_main_fair rows. Expanding WF:
   F1 train 2023 -> test 2024; F2 train 2023-24 -> test 2025; zero gid overlap.
   Strictly causal pregame script features are built from prior games only
   (team/opponent halftime-state priors, 2H pass/oe/rush priors, player 2H
   trailing-target / leading-carry priors, and a fold-fit pregame P(trail10 /
   lead10 at half) model). Models are anchored on logit(B1_market_close).
3. F3 Dec-2026 real Kalshi ask audit: full quote_time_log + results.jsonl
   coverage (ET slate_date, Nov 28-29 excluded). NFL has only game-level series
   (KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL) and 0 NFL results rows; derived
   kalshi_2026 player props are 5 ET dates (Dec 24-28) with 0 settled outcomes.
   Therefore no 15+ ET-date settled NFL player-prop real-ask F3 panel exists,
   no Kalshi-mid baseline exists for NFL props, and no EDGE/DEPLOYABLE FIX can
   be certified.
4. Maker (CoS-064 Guardrail 3): maker_fill_simulator.py on
   fbq404_work/shadow_sim.parquet (read-only); shadow_sim has 0 NFL rows.
"""
from __future__ import annotations

import glob
import json
import math
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import LogisticRegression

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STEM = "fbq591_live_nfl_halftime_deficit_pass_surge_props_attd"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
TMP_PREDS = HERE / "_fbq591_tmp_oos_preds.parquet"

RAW = ROOT / "research/nfl_specialist/ns9_cos028/raw"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
NFL_WEEK_GLOB = ROOT / "data/raw/nfl_week_*.csv"
ODDS_DB = ROOT / "data/odds_hist.db"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"

SEED = 5912026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
BAND_LO, BAND_HI = 0.35, 0.70
MIN_CELL_N = 10
NOV_EXCL = {"2026-11-28", "2026-11-29"}
T0 = time.time()
LOG = []

ALIAS = {"JAC": "JAX", "WSH": "WAS", "ARZ": "ARI", "LAR": "LA"}
SKILL_POS = {"QB", "RB", "WR", "TE", "FB"}
MARKETS = ["player_reception_yds", "player_rush_yds"]


def tns(s):
    return s.replace(ALIAS)


def log(msg):
    m = f"[FBQ-591 {time.time()-T0:7.1f}s] {msg}"
    print(m, flush=True)
    LOG.append(m)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return None if not math.isfinite(f) else f
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if isinstance(o, pd.Timestamp):
        return o.strftime("%Y-%m-%d")
    if isinstance(o, Path):
        return str(o)
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(sanitize(obj), fh, indent=2, allow_nan=False)


def protected_target(path):
    """NO-OVERWRITE GUARD: never overwrite a git-tracked report."""
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)],
                           cwd=str(ROOT), capture_output=True, text=True)
        return r.returncode == 0
    except Exception:
        return False


def safe_artifact_path(path):
    if protected_target(path):
        p = path.with_name(path.stem + "_v2" + path.suffix)
        log(f"target {path.name} is git-tracked; writing {p.name} instead")
        return p
    return path


OUT_JSON = safe_artifact_path(OUT_JSON)
OUT_MD = safe_artifact_path(OUT_MD)


def ceil_fee_1c(ask, rate=TAKER):
    a = np.clip(np.asarray(ask, float), 0.0, 1.0)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    x = np.clip(np.asarray(x, float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-x))


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(p.shape, np.nan)
    if len(p) == 0:
        return out
    idx = np.where(np.isfinite(p))[0]
    if len(idx) == 0:
        return out
    pv = p[idx]
    m = len(pv)
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    res = np.empty(m, float)
    res[order] = np.minimum(q, 1.0)
    out[idx] = res
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(p.shape, np.nan)
    if len(p) == 0:
        return out
    idx = np.where(np.isfinite(p))[0]
    if len(idx) == 0:
        return out
    pv = p[idx]
    m = len(pv)
    order = np.argsort(pv)
    q = pv[order] * (m - np.arange(m))
    q = np.maximum.accumulate(q)
    res = np.empty(m, float)
    res[order] = np.minimum(q, 1.0)
    out[idx] = res
    return out


def _cluster_prep(vals, clusters):
    v = np.asarray(vals, float)
    ok = np.isfinite(v)
    v = v[ok]
    cl = np.asarray(clusters, dtype=object)[ok]
    codes, uniq = pd.factorize(pd.Series(list(cl)).astype(str), sort=False)
    C = len(uniq)
    sums = np.bincount(codes, weights=v, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    return sums, cnts, C


def boot_mean_delta(delta_rows, clusters, B=B_BOOT, seed=SEED):
    sums, cnts, C = _cluster_prep(delta_rows, clusters)
    if len(sums) == 0:
        return None, [None, None], 1.0
    point = float(sums.sum() / cnts.sum())
    if C < 2:
        return point, [None, None], 1.0
    rng = np.random.default_rng(int(seed))
    idx = rng.integers(0, C, size=(B, C))
    den = cnts[idx].sum(axis=1)
    draws = sums[idx].sum(axis=1) / np.where(den > 0, den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0


def boot_ratio(num_rows, den_rows, clusters, B=B_BOOT, seed=SEED):
    num = np.asarray(num_rows, float)
    den = np.asarray(den_rows, float)
    ok = np.isfinite(num) & np.isfinite(den) & (den > 0)
    num, den = num[ok], den[ok]
    clusters = np.asarray(clusters, dtype=object)[ok]
    if len(num) == 0 or den.sum() <= 0:
        return None, [None, None], 1.0
    point = float(num.sum() / den.sum())
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    nsum = np.bincount(codes, weights=num, minlength=C)
    dsum = np.bincount(codes, weights=den, minlength=C)
    if C < 2:
        return point, [None, None], 1.0
    rng = np.random.default_rng(int(seed))
    idx = rng.integers(0, C, size=(B, C))
    nd = dsum[idx].sum(axis=1)
    draws = nsum[idx].sum(axis=1) / np.where(nd > 0, nd, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0


def boot_diff_means(a_vals, a_cl, b_vals, b_cl, B=B_BOOT, seed=SEED):
    """Cluster-bootstrap difference of means (group A - group B)."""
    sa, ca, Ca = _cluster_prep(a_vals, a_cl)
    sb, cb, Cb = _cluster_prep(b_vals, b_cl)
    if ca.sum() == 0 or cb.sum() == 0:
        return None, [None, None], 1.0
    point = float(sa.sum() / ca.sum() - sb.sum() / cb.sum())
    if Ca < 2 or Cb < 2:
        return point, [None, None], 1.0
    rng = np.random.default_rng(int(seed))
    ia = rng.integers(0, Ca, size=(B, Ca))
    ib = rng.integers(0, Cb, size=(B, Cb))
    da = ca[ia].sum(axis=1)
    db = cb[ib].sum(axis=1)
    ma = sa[ia].sum(axis=1) / np.where(da > 0, da, np.nan)
    mb = sb[ib].sum(axis=1) / np.where(db > 0, db, np.nan)
    draws = (ma - mb)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0


# ---------------------------------------------------------------------------
# 1. Load games / weekly stats / PBP 2023-2026 and build strictly-causal features
# ---------------------------------------------------------------------------
GCOLS = ["game_id", "season", "game_type", "week", "gameday", "weekday",
         "home_team", "away_team", "home_rest", "away_rest", "home_coach",
         "away_coach", "spread_line", "total_line", "roof", "surface", "temp",
         "wind", "div_game", "home_score", "away_score"]
gm_all = pd.read_csv(NFL_GAMES, low_memory=False, usecols=GCOLS)
gm_all = gm_all[(gm_all["game_type"] == "REG") & gm_all["season"].between(2020, 2026)].copy()
for c in ["home_team", "away_team"]:
    gm_all[c] = tns(gm_all[c].astype(str))
gm_all["gameday"] = pd.to_datetime(gm_all["gameday"], errors="coerce")
gm_all["spread_line"] = pd.to_numeric(gm_all["spread_line"], errors="coerce")
gm_all["total_line"] = pd.to_numeric(gm_all["total_line"], errors="coerce")
for c in ["home_rest", "away_rest"]:
    gm_all[c] = pd.to_numeric(gm_all[c], errors="coerce")
gm_all = gm_all.dropna(subset=["gameday"])
gm = gm_all[gm_all["season"].between(2023, 2026)].copy()

home = gm.assign(team=gm["home_team"], opponent=gm["away_team"], home_flag=1.0)
away = gm.assign(team=gm["away_team"], opponent=gm["home_team"], home_flag=0.0)
tf_sched = pd.concat([home, away], ignore_index=True)
tf_sched = tf_sched[["game_id", "season", "week", "gameday", "team", "opponent",
                     "home_flag", "spread_line", "total_line", "roof", "surface",
                     "temp", "wind", "div_game"]].copy()
for c in ["spread_line", "total_line", "wind"]:
    tf_sched[c] = pd.to_numeric(tf_sched[c], errors="coerce")
tf_sched["team_spread"] = np.where(tf_sched["home_flag"] == 1.0,
                                   tf_sched["spread_line"], -tf_sched["spread_line"])
tf_sched["team_implied_total"] = tf_sched["total_line"] / 2.0 - tf_sched["team_spread"] / 2.0
tf_sched["abs_spread"] = tf_sched["spread_line"].abs()
log(f"games REG 2020-2026={len(gm_all)} 2023-2026={len(gm)} team-games={len(tf_sched)}")

# Weekly player stats 2023-2026 (positions + zero-game roster base for PBP priors).
WCOLS = ["player_id", "position", "season", "week", "season_type", "game_id",
         "team", "opponent_team", "carries", "targets", "receptions",
         "receiving_yards", "rushing_yards"]
ws = []
for y in range(2023, 2027):
    p = ROOT / f"data/raw/nfl_week_{y}.csv"
    if p.exists():
        d = pd.read_csv(p, low_memory=False, usecols=WCOLS)
        ws.append(d[d["season_type"] == "REG"])
w = pd.concat(ws, ignore_index=True)
w["team"] = tns(w["team"].astype(str))
w["opponent_team"] = tns(w["opponent_team"].astype(str))
for c in WCOLS[8:]:
    w[c] = pd.to_numeric(w[c], errors="coerce").fillna(0.0)
w["pos"] = w["position"].astype(str).str.upper()
w = w.merge(gm_all[["game_id", "gameday"]].drop_duplicates("game_id"), on="game_id", how="left")
w = w[w["gameday"].notna()].copy()
w = w.drop_duplicates(["game_id", "player_id"]).reset_index(drop=True)
pos_map = (w.sort_values(["gameday"]).groupby("player_id")["pos"].last().to_dict())
skill_weekly = w[w["pos"].isin(SKILL_POS)].copy()
log(f"weekly 2023-2026 rows={len(w)} skill rows={len(skill_weekly)}")

# PBP 2023-2026 REG: halftime scores, 2H team pass/oe/rush, player half splits.
PCOLS = ["season", "season_type", "week", "game_id", "game_date", "play_id",
         "posteam", "defteam", "home_team", "away_team", "qtr", "play_type",
         "pass", "rush", "pass_attempt", "rush_attempt", "qb_kneel", "qb_spike",
         "complete_pass", "passing_yards", "receiving_yards", "rushing_yards",
         "passer_player_id", "receiver_player_id", "rusher_player_id",
         "total_home_score", "total_away_score", "pass_oe"]
ps = []
for y in range(2023, 2027):
    p = RAW / f"play_by_play_{y}.csv.gz"
    if p.exists():
        d = pd.read_csv(p, low_memory=False, usecols=PCOLS)
        ps.append(d[d["season_type"] == "REG"])
pbp = pd.concat(ps, ignore_index=True)
for c in ["posteam", "defteam", "home_team", "away_team"]:
    pbp[c] = tns(pbp[c].astype(str))
NUMC = ["season", "week", "qtr", "pass", "rush", "pass_attempt", "rush_attempt",
        "qb_kneel", "qb_spike", "complete_pass", "passing_yards", "receiving_yards",
        "rushing_yards", "total_home_score", "total_away_score", "pass_oe"]
for c in NUMC:
    pbp[c] = pd.to_numeric(pbp[c], errors="coerce")
pbp["gameday"] = pd.to_datetime(pbp["game_date"], errors="coerce")
pbp["is_valid"] = (pbp["play_type"].isin(["pass", "run"])
                   & ~(pbp["qb_kneel"].fillna(0) > 0)
                   & ~(pbp["qb_spike"].fillna(0) > 0))
pbp["half"] = np.where(pbp["qtr"] <= 2, 1, np.where(pbp["qtr"] <= 4, 2, 3))
pbu = pbp[pbp["is_valid"] & pbp["half"].isin([1, 2])].copy()
pbu["is_pass"] = (pbu["pass"].fillna(0) > 0).astype(float)
pbu["is_rush"] = (pbu["rush"].fillna(0) > 0).astype(float)
log(f"PBP REG seasons={sorted(pbp['season'].unique().tolist())} games={pbp['game_id'].nunique()} "
    f"valid_plays={len(pbu)}")

# Halftime state per team-game.
q2 = (pbp[pbp["qtr"] <= 2].sort_values(["game_id", "play_id"])
      .groupby("game_id").tail(1))
q2 = q2[["game_id", "season", "week", "game_date", "home_team", "away_team",
         "total_home_score", "total_away_score", "gameday"]].copy()
q2 = q2.rename(columns={"total_home_score": "home_h1", "total_away_score": "away_h1"})
h_rows = q2.assign(team=q2["home_team"], opponent=q2["away_team"],
                   h1_own=q2["home_h1"], h1_opp=q2["away_h1"], home_flag=1.0)
a_rows = q2.assign(team=q2["away_team"], opponent=q2["home_team"],
                   h1_own=q2["away_h1"], h1_opp=q2["home_h1"], home_flag=0.0)
halves = pd.concat([h_rows, a_rows], ignore_index=True)
halves["half_diff"] = halves["h1_own"] - halves["h1_opp"]
halves["trail10"] = (halves["half_diff"] <= -10).astype(float)
halves["lead10"] = (halves["half_diff"] >= 10).astype(float)
log(f"halftime rows={len(halves)} trail10={int(halves['trail10'].sum())} "
    f"(rate={halves['trail10'].mean():.3f}) lead10={int(halves['lead10'].sum())}")

# Team half stats.
th = pbu.groupby(["game_id", "posteam", "half"], as_index=False).agg(
    n_plays=("play_id", "size"), pass_plays=("is_pass", "sum"),
    rush_plays=("is_rush", "sum"), pass_oe=("pass_oe", "mean"),
    pass_yds=("passing_yards", "sum"), rush_yds=("rushing_yards", "sum"))
th["pass_rate"] = th["pass_plays"] / th["n_plays"].replace(0, np.nan)
th["rush_rate"] = th["rush_plays"] / th["n_plays"].replace(0, np.nan)
h1t = th[th["half"] == 1].drop(columns=["half"]).add_suffix("_1").rename(
    columns={"game_id_1": "game_id", "posteam_1": "posteam"})
h2t = th[th["half"] == 2].drop(columns=["half"]).add_suffix("_2").rename(
    columns={"game_id_2": "game_id", "posteam_2": "posteam"})
thw = h1t.merge(h2t, on=["game_id", "posteam"], how="inner")
thw["rush_rate_1"] = thw["rush_rate_1"].astype(float)
thw["rush_rate_2"] = thw["rush_rate_2"].astype(float)

tg = halves.merge(thw, left_on=["game_id", "team"], right_on=["game_id", "posteam"], how="left")
tg = tg.drop(columns=["posteam"])
tg = tg[tg["n_plays_2"].notna() & (tg["n_plays_2"] > 0)].copy()
tg["poe_2h_f"] = pd.to_numeric(tg["pass_oe_2"], errors="coerce")
tg["pass_rate_2h"] = pd.to_numeric(tg["pass_rate_2"], errors="coerce")
tg["pass_rate_1h"] = pd.to_numeric(tg["pass_rate_1"], errors="coerce")
tg["rush_rate_2h"] = pd.to_numeric(tg["rush_rate_2"], errors="coerce")
tg["poe_2h_minus_1h"] = pd.to_numeric(tg["pass_oe_2"], errors="coerce") - pd.to_numeric(tg["pass_oe_1"], errors="coerce")
tg["pass_rate_2h_minus_1h"] = tg["pass_rate_2h"] - tg["pass_rate_1h"]
tg["one"] = 1.0
log(f"team-games with 2H plays={len(tg)} seasons={sorted(tg['season'].unique().tolist())}")


def add_prior_cond(df, key_col, val_col, ind_col, weight, out_col, fallback,
                   date_col="gameday"):
    """Strictly-prior smoothed conditional mean per key (date-shifted league prior)."""
    d = df.sort_values([key_col, date_col, "game_id"]).copy()
    v = pd.to_numeric(d[val_col], errors="coerce").fillna(float(fallback))
    ind = pd.to_numeric(d[ind_col], errors="coerce").fillna(0.0)
    d["_num"] = v * ind
    d["_den"] = ind
    daily = d.groupby(date_col)[["_num", "_den"]].sum().sort_index()
    cum = daily.cumsum().shift(1)
    lg = (cum["_num"].fillna(0.0) + float(fallback) * weight) / (
        cum["_den"].fillna(0.0) + weight)
    lg_map = d[date_col].map(lg).astype(float).fillna(float(fallback))
    g = d.groupby(key_col, sort=False)
    cum_num = g["_num"].cumsum() - d["_num"]
    cum_den = g["_den"].cumsum() - d["_den"]
    d[out_col] = (cum_num + weight * lg_map) / (cum_den + weight)
    return d


# Team/opponent script priors (strictly prior games per team).
tg = add_prior_cond(tg, "team", "trail10", "one", 8, "tf_team_trail10_rate_prior", 0.18)
tg = add_prior_cond(tg, "team", "lead10", "one", 8, "tf_team_lead10_rate_prior", 0.18)
tg = add_prior_cond(tg, "team", "poe_2h_f", "one", 8, "tf_team_2h_pass_oe_prior", 0.0)
tg = add_prior_cond(tg, "team", "poe_2h_f", "trail10", 4, "tf_team_2h_pass_oe_trail10_prior", 0.0)
tg = add_prior_cond(tg, "team", "poe_2h_f", "lead10", 4, "tf_team_2h_pass_oe_lead10_prior", 0.0)
tg = add_prior_cond(tg, "team", "pass_rate_2h", "one", 8, "tf_team_2h_pass_rate_prior", 0.55)
tg = add_prior_cond(tg, "team", "pass_rate_2h", "trail10", 4, "tf_team_2h_pass_rate_trail10_prior", 0.58)
tg = add_prior_cond(tg, "team", "pass_rate_2h", "lead10", 4, "tf_team_2h_pass_rate_lead10_prior", 0.47)
tg = add_prior_cond(tg, "team", "rush_rate_2h", "lead10", 4, "tf_team_2h_rush_rate_lead10_prior", 0.55)
tg["tf_team_trail10_poe_surge_prior"] = (
    tg["tf_team_2h_pass_oe_trail10_prior"] - tg["tf_team_2h_pass_oe_prior"])
tg["tf_team_trail10_pass_rate_surge_prior"] = (
    tg["tf_team_2h_pass_rate_trail10_prior"] - tg["tf_team_2h_pass_rate_prior"])
opp_cols = {"tf_team_lead10_rate_prior": "tf_opp_lead10_rate_prior",
            "tf_team_trail10_rate_prior": "tf_opp_trail10_rate_prior",
            "tf_team_2h_pass_oe_prior": "tf_opp_2h_pass_oe_prior"}
opp = tg[["game_id", "team"] + list(opp_cols.keys())].rename(
    columns={"team": "opponent", **opp_cols})
tg = tg.merge(opp, on=["game_id", "opponent"], how="left")

TEAM_FEATS = ["tf_team_trail10_rate_prior", "tf_team_lead10_rate_prior",
              "tf_team_2h_pass_oe_prior", "tf_team_2h_pass_oe_trail10_prior",
              "tf_team_2h_pass_oe_lead10_prior", "tf_team_2h_pass_rate_prior",
              "tf_team_2h_pass_rate_trail10_prior", "tf_team_2h_pass_rate_lead10_prior",
              "tf_team_2h_rush_rate_lead10_prior", "tf_team_trail10_poe_surge_prior",
              "tf_team_trail10_pass_rate_surge_prior", "tf_opp_lead10_rate_prior",
              "tf_opp_trail10_rate_prior", "tf_opp_2h_pass_oe_prior"]
log(f"team prior sample: trail10_rate={tg['tf_team_trail10_rate_prior'].mean():.3f} "
    f"trail10_poe_surge={tg['tf_team_trail10_poe_surge_prior'].mean():.2f}")

# PBP player half splits.
r = pbu[(pbu["pass_attempt"].fillna(0) > 0) & pbu["receiver_player_id"].notna()].copy()
r["pid"] = r["receiver_player_id"].astype(str)
rg = r.groupby(["game_id", "posteam", "pid", "half"], as_index=False).agg(
    targets=("pass_attempt", "sum"), receptions=("complete_pass", "sum"),
    rec_yds=("receiving_yards", "sum"))
ru = pbu[(pbu["rush_attempt"].fillna(0) > 0) & pbu["rusher_player_id"].notna()].copy()
ru["pid"] = ru["rusher_player_id"].astype(str)
rug = ru.groupby(["game_id", "posteam", "pid", "half"], as_index=False).agg(
    carries=("rush_attempt", "sum"), rush_yds=("rushing_yards", "sum"))
pa = pbu[(pbu["pass_attempt"].fillna(0) > 0) & pbu["passer_player_id"].notna()].copy()
pa["pid"] = pa["passer_player_id"].astype(str)
pag = pa.groupby(["game_id", "posteam", "pid", "half"], as_index=False).agg(
    pass_att=("pass_attempt", "sum"), pass_yds=("passing_yards", "sum"))
pbp_pl = rg.merge(rug, on=["game_id", "posteam", "pid", "half"], how="outer")
pbp_pl = pbp_pl.merge(pag, on=["game_id", "posteam", "pid", "half"], how="outer")
for c in ["targets", "receptions", "rec_yds", "carries", "rush_yds", "pass_att", "pass_yds"]:
    pbp_pl[c] = pd.to_numeric(pbp_pl[c], errors="coerce").fillna(0.0)
pbp_pl = pbp_pl.rename(columns={"posteam": "team"})
p1 = pbp_pl[pbp_pl["half"] == 1].drop(columns=["half"]).add_suffix("_1").rename(
    columns={"game_id_1": "game_id", "team_1": "team", "pid_1": "pid"})
p2 = pbp_pl[pbp_pl["half"] == 2].drop(columns=["half"]).add_suffix("_2").rename(
    columns={"game_id_2": "game_id", "team_2": "team", "pid_2": "pid"})
pbp_w = p1.merge(p2, on=["game_id", "team", "pid"], how="outer")

# Team half target/carry totals.
tt = pbu[pbu["pass_attempt"].fillna(0) > 0].groupby(["game_id", "posteam", "half"]).size().rename("team_tgt").reset_index()
tc = pbu[pbu["rush_attempt"].fillna(0) > 0].groupby(["game_id", "posteam", "half"]).size().rename("team_car").reset_index()
tt1 = tt[tt["half"] == 1].drop(columns=["half"]).rename(columns={"posteam": "team", "team_tgt": "team_tgt_1"})
tt2 = tt[tt["half"] == 2].drop(columns=["half"]).rename(columns={"posteam": "team", "team_tgt": "team_tgt_2"})
tc1 = tc[tc["half"] == 1].drop(columns=["half"]).rename(columns={"posteam": "team", "team_car": "team_car_1"})
tc2 = tc[tc["half"] == 2].drop(columns=["half"]).rename(columns={"posteam": "team", "team_car": "team_car_2"})
team_tot = tt1.merge(tt2, on=["game_id", "team"], how="outer").merge(
    tc1, on=["game_id", "team"], how="outer").merge(tc2, on=["game_id", "team"], how="outer")

# Player-game base from weekly (includes zero-usage games) + PBP half splits.
pg = skill_weekly[["game_id", "player_id", "team", "pos", "gameday"]].copy()
pg = pg.rename(columns={"player_id": "pid"})
pg = pg.merge(pbp_w, on=["game_id", "team", "pid"], how="left")
for c in ["targets_1", "receptions_1", "rec_yds_1", "carries_1", "rush_yds_1",
          "pass_att_1", "pass_yds_1", "targets_2", "receptions_2", "rec_yds_2",
          "carries_2", "rush_yds_2", "pass_att_2", "pass_yds_2"]:
    if c not in pg.columns:
        pg[c] = 0.0
    pg[c] = pd.to_numeric(pg[c], errors="coerce").fillna(0.0)
pg = pg.merge(team_tot, on=["game_id", "team"], how="left")
for c in ["team_tgt_1", "team_tgt_2", "team_car_1", "team_car_2"]:
    pg[c] = pd.to_numeric(pg[c], errors="coerce").fillna(0.0)
pg["tgt_share_1"] = np.where(pg["team_tgt_1"] > 0, pg["targets_1"] / pg["team_tgt_1"], 0.0)
pg["tgt_share_2"] = np.where(pg["team_tgt_2"] > 0, pg["targets_2"] / pg["team_tgt_2"], 0.0)
pg["carry_share_1"] = np.where(pg["team_car_1"] > 0, pg["carries_1"] / pg["team_car_1"], 0.0)
pg["carry_share_2"] = np.where(pg["team_car_2"] > 0, pg["carries_2"] / pg["team_car_2"], 0.0)
pg = pg.merge(tg[["game_id", "team", "trail10", "lead10", "half_diff"]],
              on=["game_id", "team"], how="left")

pg = pg.sort_values(["pid", "gameday", "game_id"]).reset_index(drop=True)
for src, dst in [("tgt_share_2", "pl_2h_tgt_share_prior"),
                 ("tgt_share_1", "pl_1h_tgt_share_prior"),
                 ("rec_yds_2", "pl_2h_rec_yds_prior"),
                 ("rec_yds_1", "pl_1h_rec_yds_prior"),
                 ("carry_share_2", "pl_2h_carry_share_prior"),
                 ("carry_share_1", "pl_1h_carry_share_prior"),
                 ("carries_2", "pl_2h_carries_prior"),
                 ("rush_yds_2", "pl_2h_rush_yds_prior"),
                 ("pass_att_2", "pl_2h_pass_att_prior"),
                 ("pass_yds_2", "pl_2h_pass_yds_prior")]:
    pg[dst] = pg.groupby("pid", sort=False)[src].transform(
        lambda s: s.shift(1).ewm(span=5, min_periods=1, adjust=False).mean())

pg["one"] = 1.0
pg = add_prior_cond(pg, "pid", "tgt_share_2", "trail10", 3, "pl_2h_tgt_share_trail10_prior", 0.16)
pg = add_prior_cond(pg, "pid", "rec_yds_2", "trail10", 3, "pl_2h_rec_yds_trail10_prior", 10.0)
pg = add_prior_cond(pg, "pid", "carry_share_2", "lead10", 3, "pl_2h_carry_share_lead10_prior", 0.32)
pg = add_prior_cond(pg, "pid", "carries_2", "lead10", 3, "pl_2h_carries_lead10_prior", 6.0)
pg = add_prior_cond(pg, "pid", "pass_att_2", "trail10", 3, "pl_2h_pass_att_trail10_prior", 12.0)
pg["pl_trail10_tgt_share_delta"] = pg["pl_2h_tgt_share_trail10_prior"] - pg["pl_2h_tgt_share_prior"]
pg["pl_trail10_rec_yds_delta"] = pg["pl_2h_rec_yds_trail10_prior"] - pg["pl_2h_rec_yds_prior"]
pg["pl_lead10_carry_share_delta"] = pg["pl_2h_carry_share_lead10_prior"] - pg["pl_2h_carry_share_prior"]
pg["pl_lead10_carries_delta"] = pg["pl_2h_carries_lead10_prior"] - pg["pl_2h_carries_prior"]

PL_FEATS = ["pl_2h_tgt_share_prior", "pl_1h_tgt_share_prior", "pl_2h_rec_yds_prior",
            "pl_1h_rec_yds_prior", "pl_2h_carry_share_prior", "pl_1h_carry_share_prior",
            "pl_2h_carries_prior", "pl_2h_rush_yds_prior", "pl_2h_pass_att_prior",
            "pl_2h_pass_yds_prior", "pl_2h_tgt_share_trail10_prior",
            "pl_2h_rec_yds_trail10_prior", "pl_2h_carry_share_lead10_prior",
            "pl_2h_carries_lead10_prior", "pl_2h_pass_att_trail10_prior",
            "pl_trail10_tgt_share_delta", "pl_trail10_rec_yds_delta",
            "pl_lead10_carry_share_delta", "pl_lead10_carries_delta"]
log(f"player prior rows={len(pg)} pids={pg['pid'].nunique()} "
    f"trail10_tgt_delta={pg['pl_trail10_tgt_share_delta'].mean():.4f} "
    f"lead10_carry_delta={pg['pl_lead10_carry_share_delta'].mean():.4f}")

# ---------------------------------------------------------------------------
# 2. First-stage live mechanism (PBP 2023-2026)
# ---------------------------------------------------------------------------
def mech_compare(df, mask_a, mask_b, metric, seed_off=0):
    da = df[mask_a]
    db = df[mask_b]
    a = pd.to_numeric(da[metric], errors="coerce").to_numpy(float)
    b = pd.to_numeric(db[metric], errors="coerce").to_numpy(float)
    gida = da["game_id"].astype(str).to_numpy()
    gidb = db["game_id"].astype(str).to_numpy()
    dcol = "game_date" if "game_date" in df.columns else "gameday"
    dta = da[dcol].astype(str).to_numpy()
    dtb = db[dcol].astype(str).to_numpy()
    ok_a = np.isfinite(a)
    ok_b = np.isfinite(b)
    diff, ci_g, p_g = boot_diff_means(a, gida, b, gidb, seed=SEED + seed_off)
    _, ci_d, p_d = boot_diff_means(a, dta, b, dtb, seed=SEED + seed_off + 7)
    return {
        "metric": metric, "n_a": int(len(a)), "n_b": int(len(b)),
        "mean_a": float(np.mean(a)) if len(a) else None,
        "mean_b": float(np.mean(b)) if len(b) else None,
        "diff": diff, "ci95_gid": ci_g, "p_le0_gid": p_g,
        "ci95_date": ci_d, "p_le0_date": p_d,
    }


mech = {"trail10_vs_other": {}, "lead10_vs_other": {}, "by_season": {}}
ta, tb = tg["trail10"] == 1.0, tg["trail10"] == 0.0
la, lb = tg["lead10"] == 1.0, tg["lead10"] == 0.0
for i, m in enumerate(["pass_oe_2", "poe_2h_f", "poe_2h_minus_1h", "pass_rate_2h",
                       "pass_rate_2h_minus_1h", "rush_rate_2h"]):
    mech["trail10_vs_other"][m] = mech_compare(tg, ta, tb, m, seed_off=10 + i)
for i, m in enumerate(["pass_oe_2", "poe_2h_f", "pass_rate_2h", "rush_rate_2h",
                       "pass_rate_2h_minus_1h"]):
    mech["lead10_vs_other"][m] = mech_compare(tg, la, lb, m, seed_off=40 + i)
for yr in (2023, 2024, 2025, 2026):
    sub = tg[tg["season"] == yr]
    sa, sb = sub["trail10"] == 1.0, sub["trail10"] == 0.0
    mech["by_season"][str(yr)] = {
        "n_trail10": int(sa.sum()), "n_other": int(sb.sum()),
        "pass_oe_2h": mech_compare(sub, sa, sb, "poe_2h_f", seed_off=70 + yr),
        "pass_rate_2h": mech_compare(sub, sa, sb, "pass_rate_2h", seed_off=90 + yr),
    }

# Lead-RB carry drop (lead RB identified at halftime = most 1H carries on team).
lead_pg = pg[pg["pos"].isin(["RB", "FB"]) & (pg["carries_1"] >= 1)].copy()
lead_pg = lead_pg.sort_values(["game_id", "team", "carries_1", "pid"],
                              ascending=[True, True, False, True])
lr = lead_pg.groupby(["game_id", "team"]).head(1).copy()
lr["lead_rb_share_2"] = np.where(lr["team_car_2"] > 0, lr["carries_2"] / lr["team_car_2"], np.nan)
lr = lr.merge(tg[["game_id", "team", "lead10", "trail10", "rush_rate_2h"]],
              on=["game_id", "team"], how="left", suffixes=("", "_tg"))
lr = lr.merge(q2[["game_id", "game_date"]].drop_duplicates("game_id"), on="game_id", how="left")
mech["lead_rb"] = {
    "n_team_games": int(len(lr)),
    "lead10_vs_other": {
        "carries_2": mech_compare(lr, lr["lead10"] == 1.0, lr["lead10"] == 0.0, "carries_2", 120),
        "lead_rb_share_2": mech_compare(lr, lr["lead10"] == 1.0, lr["lead10"] == 0.0, "lead_rb_share_2", 121),
        "rush_rate_2h": mech_compare(lr, lr["lead10"] == 1.0, lr["lead10"] == 0.0, "rush_rate_2h", 122),
    },
    "trail10_vs_other": {
        "carries_2": mech_compare(lr, lr["trail10"] == 1.0, lr["trail10"] == 0.0, "carries_2", 123),
    },
}

# WR/TE 2H target/yard lift and QB 2H pass volume on trailing teams.
wt = pg[(pg["pos"].isin(["WR", "TE"])) & (pg["targets_1"] >= 1)].copy()
qb = pg[(pg["pos"] == "QB") & (pg["pass_att_1"] >= 1)].copy()
mech["player_live"] = {
    "wr_te_targets2_trail10_vs_other": mech_compare(wt, wt["trail10"] == 1.0, wt["trail10"] == 0.0, "targets_2", 130),
    "wr_te_rec_yds2_trail10_vs_other": mech_compare(wt, wt["trail10"] == 1.0, wt["trail10"] == 0.0, "rec_yds_2", 131),
    "qb_pass_att2_trail10_vs_other": mech_compare(qb, qb["trail10"] == 1.0, qb["trail10"] == 0.0, "pass_att_2", 132),
    "qb_pass_yds2_trail10_vs_other": mech_compare(qb, qb["trail10"] == 1.0, qb["trail10"] == 0.0, "pass_yds_2", 133),
}
log(f"mechanism trail10 2H poe diff={mech['trail10_vs_other']['poe_2h_f']['diff']:.2f} "
    f"CI={mech['trail10_vs_other']['poe_2h_f']['ci95_gid']} "
    f"pass_rate diff={mech['trail10_vs_other']['pass_rate_2h']['diff']:.3f}; "
    f"lead RB 2H carries diff={mech['lead_rb']['lead10_vs_other']['carries_2']['diff']:.2f}")

# ---------------------------------------------------------------------------
# 3. Historical real-vig market panel + causal script features
# ---------------------------------------------------------------------------
clean_df = pd.read_parquet(CLEAN)
panel_all = clean_df[clean_df["source"].astype(str) == "book_2023_2025"].copy()
panel = panel_all[panel_all["market"].isin(MARKETS)].copy()
panel["ask"] = 1.0 / pd.to_numeric(panel["over_decimal"], errors="coerce")
panel["market_p"] = pd.to_numeric(panel["market_p"], errors="coerce")
panel["line"] = pd.to_numeric(panel["line"], errors="coerce")
panel["actual"] = pd.to_numeric(panel["actual"], errors="coerce")
panel["y"] = pd.to_numeric(panel["y"], errors="coerce")
panel["vig"] = panel["ask"] - panel["market_p"]
n_raw = len(panel)
panel = panel[panel["y"].notna() & panel["ask"].gt(0) & panel["ask"].lt(1) &
              panel["market_p"].between(1e-3, 1 - 1e-3) &
              panel["vig"].le(0.05) & panel["line"].notna()].copy()
log(f"market panel raw={n_raw} real-vig valid={len(panel)} "
    f"(rec={int((panel['market']=='player_reception_yds').sum())}, "
    f"rush={int((panel['market']=='player_rush_yds').sum())})")

panel["team"] = tns(panel["team"].astype(str))
panel["opponent"] = tns(panel["opponent"].astype(str))
panel["game_id"] = panel["gid"].astype(str)
panel["pid"] = panel["pid"].astype(str)
panel["date_et"] = pd.to_datetime(panel["date"]).dt.strftime("%Y-%m-%d")
panel["game_date"] = pd.to_datetime(panel["date"], errors="coerce")
panel["pos"] = panel["position"].astype(str).str.upper()
panel["market_rush"] = (panel["market"] == "player_rush_yds").astype(float)
panel["is_wr_te"] = panel["pos"].isin(["WR", "TE"]).astype(float)
panel["is_rb"] = panel["pos"].isin(["RB", "FB"]).astype(float)
panel["log_line"] = np.log(np.clip(panel["line"], 1.0, 300.0))
panel["line_rel_stat"] = np.where(
    panel["market"] == "player_reception_yds",
    panel["line"] - pd.to_numeric(panel["receiving_yards_ewm5"], errors="coerce"),
    panel["line"] - pd.to_numeric(panel["rushing_yards_ewm5"], errors="coerce"))
panel["logit_market"] = logit(panel["market_p"])

# Merge team script priors, opponent priors (already in tg), schedule.
tf_m = tg[["game_id", "team"] + TEAM_FEATS].drop_duplicates(["game_id", "team"])
panel = panel.merge(tf_m, on=["game_id", "team"], how="left")
# Merge player script priors.
pg_m = pg[["game_id", "pid"] + PL_FEATS].drop_duplicates(["game_id", "pid"])
panel = panel.merge(pg_m, on=["game_id", "pid"], how="left")
# Merge schedule columns if any missing.
sched_cols = ["game_id", "team", "team_spread", "team_implied_total", "abs_spread",
              "total_line", "home_flag"]
need_sched = [c for c in sched_cols if (c in ("game_id", "team")) or (c not in panel.columns)]
panel = panel.merge(tf_sched[need_sched], on=["game_id", "team"], how="left")
# Halftime state (for diagnostics only; never used as pregame feature).
state = tg[["game_id", "team", "trail10", "lead10", "half_diff"]].drop_duplicates(["game_id", "team"])
panel = panel.merge(state, on=["game_id", "team"], how="left")

BASE_FEATS = [
    "targets_ewm5", "targets_ewm10", "carries_ewm5", "carries_ewm10", "receptions_ewm5",
    "receiving_yards_ewm5", "receiving_yards_ewm10", "rushing_yards_ewm5", "rushing_yards_ewm10",
    "snap_pct_ewm5", "target_share_ewm5", "air_yards_share_ewm5", "wopr_ewm5",
    "rz_carries_ewm5", "rz_targets_ewm5", "inside5_carries_ewm5", "inside5_targets_ewm5",
    "rz_carry_share_ewm5", "rz_target_share_ewm5", "games_played_prior",
    "team_pass_rate_ewm5", "team_implied_total", "abs_spread", "total_line", "home_flag",
    "dome", "wind_mph", "div_game", "line", "log_line", "line_rel_stat", "market_rush",
    "opp_def_pass_epa_per_play_ewm5",
]
SCRIPT_CORE = TEAM_FEATS + PL_FEATS
SCRIPT_CREAT = [
    "p_trail10_pregame", "p_lead10_pregame",
    "script_trail_tgt_exposure", "script_trail_rec_exp", "script_trail_team_exp",
    "script_lead_rb_exp", "script_lead_carries_exp", "script_trail_x_wr",
    "script_trail_team_x_target", "script_lead_team_x_rb",
    "script_trail_exposure_abs", "script_lead_exposure_abs",
]
for c in BASE_FEATS + SCRIPT_CORE:
    if c not in panel.columns:
        raise SystemExit(f"missing feature column: {c}")
    panel[c] = pd.to_numeric(panel[c], errors="coerce").replace([np.inf, -np.inf], np.nan)

feature_cov = {}
for season in (2023, 2024, 2025):
    sub = panel[panel["nfl_season"] == season]
    feature_cov[str(season)] = {c: float(sub[c].notna().mean()) for c in SCRIPT_CORE}

# ---------------------------------------------------------------------------
# 4. Models and expanding walk-forward evaluation
# ---------------------------------------------------------------------------
def as_num(x):
    return pd.to_numeric(x, errors="coerce")


def fit_logit(df, cols, C=0.1, ycol="y", equalize=True):
    X = df[cols].apply(as_num).to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    keep = np.where(~np.all(np.isnan(X), axis=0) & (np.nanstd(X, axis=0) > 1e-12))[0]
    if len(keep) == 0:
        keep = np.arange(min(1, X.shape[1]))
    med = np.nanmedian(X[:, keep], axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xk = np.where(np.isnan(X[:, keep]), med, X[:, keep])
    mu = Xk.mean(axis=0)
    sd = Xk.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    Z = np.clip((Xk - mu) / sd, -8.0, 8.0)
    sw = None
    if equalize:
        cnt = df.groupby(["gid", "pid", "market"])[ycol].transform("size").to_numpy(float)
        sw = 1.0 / np.maximum(cnt, 1.0)
    lr = LogisticRegression(C=C, max_iter=2000, solver="lbfgs")
    lr.fit(Z, df[ycol].to_numpy(float), sample_weight=sw)
    return {"cols": cols, "keep": keep, "med": med, "mu": mu, "sd": sd, "lr": lr}


def pred_logit(model, df):
    X = df[model["cols"]].apply(as_num).to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    Xk = X[:, model["keep"]]
    Xk = np.where(np.isnan(Xk), model["med"], Xk)
    Z = np.clip((Xk - model["mu"]) / model["sd"], -8.0, 8.0)
    return np.clip(model["lr"].predict_proba(Z)[:, 1], 1e-4, 1.0 - 1e-4)


def prep_tree_X(df, cols):
    X = df[cols].apply(as_num).to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    return X


def make_equalize_weights(df):
    cnt = df.groupby(["gid", "pid", "market"])["y"].transform("size").to_numpy(float)
    return 1.0 / np.maximum(cnt, 1.0)


def fit_lgbm(df, cols, seed):
    import lightgbm as lgb
    X = prep_tree_X(df, cols)
    y = df["y"].to_numpy(float)
    w = make_equalize_weights(df)
    mdl = lgb.LGBMClassifier(
        n_estimators=400, learning_rate=0.03, num_leaves=15, min_child_samples=80,
        subsample=0.8, colsample_bytree=0.8, reg_lambda=1.0, random_state=seed,
        n_jobs=2, verbose=-1, force_col_wise=True)
    mdl.fit(X, y, sample_weight=w)
    return {"cols": cols, "mdl": mdl}


def pred_lgbm(model, df):
    X = prep_tree_X(df, model["cols"])
    return np.clip(model["mdl"].predict_proba(X)[:, 1], 1e-4, 1.0 - 1e-4)


def fit_catboost(df, cols, seed):
    from catboost import CatBoostClassifier
    X = prep_tree_X(df, cols)
    y = df["y"].to_numpy(float)
    w = make_equalize_weights(df)
    mdl = CatBoostClassifier(
        iterations=250, depth=4, learning_rate=0.05, l2_leaf_reg=6.0,
        random_seed=seed, verbose=False, allow_writing_files=False,
        thread_count=2, loss_function="Logloss", bootstrap_type="Bernoulli",
        subsample=0.8)
    mdl.fit(X, y, sample_weight=w)
    return {"cols": cols, "mdl": mdl}


def pred_catboost(model, df):
    X = prep_tree_X(df, model["cols"])
    return np.clip(model["mdl"].predict_proba(X)[:, 1], 1e-4, 1.0 - 1e-4)


# Game-level pregame script probability models (fold-fit; causal within fold).
GAME_FEATS = ["team_spread", "team_implied_total", "abs_spread", "total_line", "home_flag"]
tg_sched = tg[["game_id", "team", "season", "home_flag", "trail10", "lead10"]].merge(
    tf_sched[["game_id", "team", "team_spread", "team_implied_total", "abs_spread",
              "total_line", "home_flag"]].rename(columns={"home_flag": "home_flag_s"}),
    on=["game_id", "team"], how="left")
for c in ["team_spread", "team_implied_total", "abs_spread", "total_line"]:
    tg_sched[c] = pd.to_numeric(tg_sched[c], errors="coerce")
tg_sched["home_flag"] = tg_sched["home_flag_s"].fillna(tg_sched["home_flag"])
for c in GAME_FEATS:
    tg_sched[c] = tg_sched[c].fillna(tg_sched[c].median())


def fit_game_prob(df, ycol):
    X = df[GAME_FEATS].apply(as_num).to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xk = np.where(np.isnan(X), med, X)
    mu = Xk.mean(axis=0)
    sd = Xk.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    Z = np.clip((Xk - mu) / sd, -8.0, 8.0)
    lr = LogisticRegression(C=1.0, max_iter=1000, solver="lbfgs")
    lr.fit(Z, df[ycol].to_numpy(float))
    return {"med": med, "mu": mu, "sd": sd, "lr": lr}


def pred_game_prob(mdl, df):
    X = df[GAME_FEATS].apply(as_num).to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    Xk = np.where(np.isnan(X), mdl["med"], X)
    Z = np.clip((Xk - mdl["mu"]) / mdl["sd"], -8.0, 8.0)
    return np.clip(mdl["lr"].predict_proba(Z)[:, 1], 1e-4, 1 - 1e-4)


FOLDS = [("F1", [2023], 2024), ("F2", [2023, 2024], 2025)]
LINEAR_VARIANTS = ["M_PLATT", "M_SCRIPT", "M_CLEAN", "M_SCRIPT_CORE", "M_FULL"]
TREE_VARIANTS = ["M_LGBM", "M_CATBOOST"]
ALL_VARIANTS = LINEAR_VARIANTS + TREE_VARIANTS
PRIMARY_VARIANTS = ["M_FULL", "M_LGBM"]
FEAT_SETS = {
    "M_PLATT": ["logit_market"],
    "M_SCRIPT": ["logit_market"] + SCRIPT_CORE + SCRIPT_CREAT,
    "M_CLEAN": ["logit_market"] + BASE_FEATS,
    "M_SCRIPT_CORE": ["logit_market"] + BASE_FEATS + SCRIPT_CORE,
    "M_FULL": ["logit_market"] + BASE_FEATS + SCRIPT_CORE + SCRIPT_CREAT,
    "M_LGBM": ["logit_market"] + BASE_FEATS + SCRIPT_CORE + SCRIPT_CREAT,
    "M_CATBOOST": ["logit_market"] + BASE_FEATS + SCRIPT_CORE + SCRIPT_CREAT,
}

hist = panel[panel["nfl_season"].isin([2023, 2024, 2025])].copy()
formal_cells = []
fold_summaries = {}
oos_primary = []


def add_script_composites(df, p_trail, p_lead):
    d = df.copy()
    d["p_trail10_pregame"] = p_trail
    d["p_lead10_pregame"] = p_lead
    d["script_trail_tgt_exposure"] = d["p_trail10_pregame"] * d["pl_trail10_tgt_share_delta"]
    d["script_trail_rec_exp"] = d["p_trail10_pregame"] * d["pl_trail10_rec_yds_delta"]
    d["script_trail_team_exp"] = d["p_trail10_pregame"] * d["tf_team_trail10_poe_surge_prior"]
    d["script_lead_rb_exp"] = d["p_lead10_pregame"] * d["pl_lead10_carry_share_delta"]
    d["script_lead_carries_exp"] = d["p_lead10_pregame"] * d["pl_lead10_carries_delta"]
    d["script_trail_x_wr"] = d["script_trail_tgt_exposure"] * d["is_wr_te"]
    d["script_trail_team_x_target"] = (d["p_trail10_pregame"]
                                       * d["tf_team_2h_pass_rate_trail10_prior"]
                                       * d["pl_2h_tgt_share_prior"])
    d["script_lead_team_x_rb"] = (d["p_lead10_pregame"]
                                  * d["tf_team_2h_rush_rate_lead10_prior"]
                                  * d["pl_2h_carry_share_prior"])
    d["script_trail_exposure_abs"] = d["p_trail10_pregame"] * d["pl_2h_rec_yds_trail10_prior"]
    d["script_lead_exposure_abs"] = d["p_lead10_pregame"] * d["pl_2h_carries_lead10_prior"]
    d["high_script"] = np.where(d["market_rush"] == 1,
                                d["p_lead10_pregame"] >= 0.40,
                                d["p_trail10_pregame"] >= 0.40).astype(float)
    return d


for fold, train_seasons, test_season in FOLDS:
    # Fold-fit pregame P(trail10 / lead10 at half) from train-season team-games.
    tg_tr = tg_sched[tg_sched["season"].isin(train_seasons)].copy()
    tg_all_f = tg_sched.copy()
    m_tr = fit_game_prob(tg_tr, "trail10")
    m_ld = fit_game_prob(tg_tr, "lead10")
    tg_all_f["p_trail10_game"] = pred_game_prob(m_tr, tg_all_f)
    tg_all_f["p_lead10_game"] = pred_game_prob(m_ld, tg_all_f)
    p_map = tg_all_f[["game_id", "team", "p_trail10_game", "p_lead10_game"]]

    tr = hist[hist["nfl_season"].isin(train_seasons)].copy()
    te_ = hist[(hist["nfl_season"] == test_season) &
               (hist["ask"] >= BAND_LO) & (hist["ask"] <= BAND_HI)].copy()
    gid_overlap = len(set(tr["gid"].astype(str)) & set(te_["gid"].astype(str)))
    assert gid_overlap == 0, f"gid overlap {fold}"
    tr = tr.merge(p_map, on=["game_id", "team"], how="left")
    te_ = te_.merge(p_map, on=["game_id", "team"], how="left")
    tr = add_script_composites(tr, tr["p_trail10_game"].fillna(0.18), tr["p_lead10_game"].fillna(0.18))
    te_ = add_script_composites(te_, te_["p_trail10_game"].fillna(0.18), te_["p_lead10_game"].fillna(0.18))
    # Map composites into hist so future folds see them? No: each fold recomputes for its rows.
    log(f"{fold}: train_rows={len(tr)} test_band={len(te_)} hit={te_['y'].mean():.4f} "
        f"high_script_test={int(te_['high_script'].sum())} gid_overlap={gid_overlap}")

    y = te_["y"].to_numpy(float)
    pm = te_["market_p"].to_numpy(float)
    ask = te_["ask"].to_numpy(float)
    fee = ceil_fee_1c(ask)
    gid_cl = te_["gid"].astype(str).to_numpy()
    date_cl = te_["date_et"].astype(str).to_numpy()
    mk_cl = te_["market"].astype(str).to_numpy()
    hs_cl = te_["high_script"].to_numpy(float)
    fold_summaries[fold] = {
        "train_seasons": train_seasons, "test_season": test_season,
        "n_train_rows": int(len(tr)), "n_train_games": int(tr["gid"].nunique()),
        "n_test_band_rows": int(len(te_)), "n_test_games": int(te_["gid"].nunique()),
        "n_test_dates": int(te_["date_et"].nunique()), "gid_overlap": int(gid_overlap),
        "test_hit_rate": float(te_["y"].mean()),
        "n_test_high_script": int(te_["high_script"].sum()),
        "p_trail10_mean": float(te_["p_trail10_pregame"].mean()),
        "p_lead10_mean": float(te_["p_lead10_pregame"].mean()),
        "variants": {},
    }
    preds = {}
    _t = time.time()
    for vname in LINEAR_VARIANTS:
        cols = FEAT_SETS[vname]
        mdl = fit_logit(tr, cols, C=0.1, equalize=True)
        preds[vname] = pred_logit(mdl, te_)
    log(f"{fold} linear done {time.time()-_t:.1f}s")
    _t = time.time()
    try:
        ml = fit_lgbm(tr, FEAT_SETS["M_LGBM"], SEED + 17 + len(formal_cells))
        preds["M_LGBM"] = pred_lgbm(ml, te_)
    except Exception as e:
        log(f"LightGBM failed ({type(e).__name__}: {e}); skipping M_LGBM")
    log(f"{fold} lgbm done {time.time()-_t:.1f}s")
    _t = time.time()
    try:
        mc = fit_catboost(tr, FEAT_SETS["M_CATBOOST"], SEED + 29)
        preds["M_CATBOOST"] = pred_catboost(mc, te_)
    except Exception as e:
        log(f"CatBoost failed ({type(e).__name__}: {e}); skipping M_CATBOOST")
    log(f"{fold} catboost done {time.time()-_t:.1f}s")

    for vname in ALL_VARIANTS:
        if vname not in preds:
            continue
        p = preds[vname]
        sel = p >= (ask + fee)
        bm, bmod = brier(pm, y), brier(p, y)
        lm, lmod = logloss(pm, y), logloss(p, y)
        d_brier = (y - pm) ** 2 - (y - p) ** 2
        d_ll = (-(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pm, 1e-6, 1 - 1e-6)))) - \
               (-(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1 - 1e-6))))
        fold_summaries[fold]["variants"][vname] = {
            "n_features": len(FEAT_SETS.get(vname, [])),
            "brier_market": bm, "brier_model": bmod, "delta_brier": bm - bmod,
            "logloss_market": lm, "logloss_model": lmod, "delta_logloss": lm - lmod,
            "n_selected": int(sel.sum()),
            "hit_rate_selected": float(y[sel].mean()) if sel.sum() else None,
            "mean_p_model_minus_ask": float(np.mean(p - ask)),
        }
        # Family 1: overall B1 metric comparisons.
        for metric, d, base_m, mod_m in [("brier", d_brier, bm, bmod), ("logloss", d_ll, lm, lmod)]:
            for clname, clvals in [("gid", gid_cl), ("date_et", date_cl)]:
                eff, ci, ple0 = boot_mean_delta(d, clvals, B=B_BOOT,
                                                seed=SEED + 100 + len(formal_cells))
                formal_cells.append({
                    "family": "hist_b1", "fold": fold, "variant": vname,
                    "market": "pooled", "metric": metric, "cluster": clname, "n": int(len(y)),
                    "market_metric": float(base_m), "model_metric": float(mod_m),
                    "effect": eff, "ci95": ci, "p_one_sided": float(ple0),
                })
        # Family 2: selection ROI post-fee.
        num_sel = y[sel] - ask[sel] - fee[sel]
        den_sel = ask[sel] + fee[sel]
        for clname, clvals in [("gid", gid_cl), ("date_et", date_cl)]:
            roi, ci, ple0 = boot_ratio(num_sel, den_sel, clvals[sel], B=B_BOOT,
                                       seed=SEED + 200 + len(formal_cells))
            formal_cells.append({
                "family": "selection_roi", "fold": fold, "variant": vname,
                "market": "pooled", "metric": "roi_post_fee_1contract", "cluster": clname,
                "n": int(len(y)), "n_selected": int(sel.sum()),
                "hit_rate_selected": float(y[sel].mean()) if sel.sum() else None,
                "effect": roi, "ci95": ci,
                "p_one_sided": float(ple0) if roi is not None else 1.0,
            })
        if vname in PRIMARY_VARIANTS:
            # Family 3: market-specific cells (rec yds / rush yds).
            for market in MARKETS:
                mm = mk_cl == market
                if mm.sum() < MIN_CELL_N:
                    continue
                y_mk = y[mm]
                pm_mk = pm[mm]
                p_mk = p[mm]
                d_b = (y_mk - pm_mk) ** 2 - (y_mk - p_mk) ** 2
                d_l = (-(y_mk * np.log(np.clip(pm_mk, 1e-6, 1 - 1e-6)) + (1 - y_mk) * np.log(np.clip(1 - pm_mk, 1e-6, 1 - 1e-6)))) - \
                      (-(y_mk * np.log(np.clip(p_mk, 1e-6, 1 - 1e-6)) + (1 - y_mk) * np.log(np.clip(1 - p_mk, 1e-6, 1 - 1e-6))))
                for metric, d_m, base_v, mod_v in [
                        ("brier", d_b, brier(pm_mk, y_mk), brier(p_mk, y_mk)),
                        ("logloss", d_l, logloss(pm_mk, y_mk), logloss(p_mk, y_mk))]:
                    for clname, clvals in [("gid", gid_cl[mm]), ("date_et", date_cl[mm])]:
                        eff, ci, ple0 = boot_mean_delta(d_m, clvals, B=B_BOOT,
                                                        seed=SEED + 300 + len(formal_cells))
                        formal_cells.append({
                            "family": "market_b1", "fold": fold, "variant": vname,
                            "market": market, "metric": metric, "cluster": clname,
                            "n": int(mm.sum()), "market_metric": float(base_v),
                            "model_metric": float(mod_v), "effect": eff, "ci95": ci,
                            "p_one_sided": float(ple0),
                        })
            # Family 4: pregame high-script-exposure subgroup cells.
            hm = hs_cl == 1.0
            if hm.sum() >= MIN_CELL_N:
                y_h = y[hm]
                pm_h = pm[hm]
                p_h = p[hm]
                d_b = (y_h - pm_h) ** 2 - (y_h - p_h) ** 2
                d_l = (-(y_h * np.log(np.clip(pm_h, 1e-6, 1 - 1e-6)) + (1 - y_h) * np.log(np.clip(1 - pm_h, 1e-6, 1 - 1e-6)))) - \
                      (-(y_h * np.log(np.clip(p_h, 1e-6, 1 - 1e-6)) + (1 - y_h) * np.log(np.clip(1 - p_h, 1e-6, 1 - 1e-6))))
                for metric, d_m, base_v, mod_v in [
                        ("brier", d_b, brier(pm_h, y_h), brier(p_h, y_h)),
                        ("logloss", d_l, logloss(pm_h, y_h), logloss(p_h, y_h))]:
                    for clname, clvals in [("gid", gid_cl[hm]), ("date_et", date_cl[hm])]:
                        eff, ci, ple0 = boot_mean_delta(d_m, clvals, B=B_BOOT,
                                                        seed=SEED + 400 + len(formal_cells))
                        formal_cells.append({
                            "family": "script_high_b1", "fold": fold, "variant": vname,
                            "market": "high_script", "metric": metric, "cluster": clname,
                            "n": int(hm.sum()), "market_metric": float(base_v),
                            "model_metric": float(mod_v), "effect": eff, "ci95": ci,
                            "p_one_sided": float(ple0),
                        })
        if vname == "M_FULL":
            oos_primary.append(pd.DataFrame({
                "fold": fold, "gid": gid_cl, "pid": te_["pid"].astype(str).to_numpy(),
                "market": mk_cl, "date_et": date_cl, "y": y, "market_p": pm,
                "p_model": p, "ask": ask, "fee": fee, "selected": sel,
                "line": te_["line"].to_numpy(float),
                "high_script": hs_cl,
            }))

pvals_main = [c["p_one_sided"] for c in formal_cells]
q_bh = bh_adjust(pvals_main)
q_holm = holm_adjust(pvals_main)
for c, qb, qh in zip(formal_cells, q_bh, q_holm):
    c["q_bh"] = float(qb)
    c["q_holm"] = float(qh)
    c["positive_ci_and_q05_bh"] = bool(
        c["effect"] is not None and c["effect"] > 0 and
        c["ci95"][0] is not None and c["ci95"][0] > 0 and qb <= 0.05)

# ---------------------------------------------------------------------------
# 5. Live halftime-state market diagnostic (NON-TRADEABLE: pregame close only)
# ---------------------------------------------------------------------------
hist_band = hist[(hist["ask"] >= BAND_LO) & (hist["ask"] <= BAND_HI)].copy()
def subset_calib(df, y, pm, gid, date, seed):
    y = np.asarray(y, float); pm = np.asarray(pm, float)
    d = y - pm
    eff, ci_g, p_g = boot_mean_delta(d, gid, seed=seed)
    _, ci_d, p_d = boot_mean_delta(d, date, seed=seed + 3)
    return {"n": int(len(y)), "hit_rate": float(np.mean(y)) if len(y) else None,
            "mean_market_p": float(np.mean(pm)) if len(pm) else None,
            "hit_minus_market_p": eff, "ci95_gid": ci_g, "p_le0_gid": p_g,
            "ci95_date": ci_d, "p_le0_date": p_d}
live_diag = {}
for label, mkt, state_col, state_val, flip in [
        ("rec_yes_trail10", "player_reception_yds", "trail10", 1.0, False),
        ("rec_yes_not_trail10", "player_reception_yds", "trail10", 0.0, False),
        ("rush_no_lead10", "player_rush_yds", "lead10", 1.0, True),
        ("rush_no_not_lead10", "player_rush_yds", "lead10", 0.0, True)]:
    sub = hist_band[(hist_band["market"] == mkt) & (hist_band[state_col] == state_val)]
    if len(sub) == 0:
        live_diag[label] = {"n": 0}
        continue
    yy = (1.0 - sub["y"].to_numpy(float)) if flip else sub["y"].to_numpy(float)
    pp = (1.0 - sub["market_p"].to_numpy(float)) if flip else sub["market_p"].to_numpy(float)
    live_diag[label] = subset_calib(sub, yy, pp, sub["gid"].astype(str).to_numpy(),
                                    sub["date_et"].astype(str).to_numpy(), SEED + 500 + len(live_diag))
live_diag["note"] = ("NON-TRADEABLE diagnostic: uses realized halftime state against pregame "
                     "B1_market_close; no live halftime quote (B1_live_market) exists in allowed "
                     "inputs, so this cannot support an ROI/EDGE claim.")

# ---------------------------------------------------------------------------
# 6. F3 Dec-2026 real Kalshi ask audit + SQLite read-only audit
# ---------------------------------------------------------------------------
con = duckdb.connect()
q_all = f"""SELECT count(*) AS rows, count(DISTINCT ticker) AS tickers,
 count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS et_dates,
 count(DISTINCT (CAST(snapshot_ts_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS snapshot_et_dates
 FROM read_parquet('{QTL_GLOB}', union_by_name=true)"""
qa = con.execute(q_all).fetchdf().iloc[0].to_dict()
q_sport = f"""SELECT sport, count(*) AS rows, count(DISTINCT ticker) AS tickers,
 count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS et_dates
 FROM read_parquet('{QTL_GLOB}', union_by_name=true) GROUP BY sport ORDER BY rows DESC"""
sport_df = con.execute(q_sport).fetchdf()
q_nfl = f"""SELECT series, market_type, count(*) AS rows, count(DISTINCT ticker) AS tickers,
 count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS et_dates
 FROM read_parquet('{QTL_GLOB}', union_by_name=true) WHERE sport='NFL' GROUP BY 1,2 ORDER BY rows DESC"""
nfl_series_df = con.execute(q_nfl).fetchdf()
q_nfl_props = f"""SELECT count(*) AS rows FROM read_parquet('{QTL_GLOB}', union_by_name=true)
 WHERE sport='NFL' AND (upper(series) LIKE '%PROP%' OR lower(coalesce(market_type,'')) LIKE 'prop%')"""
nfl_prop_rows = int(con.execute(q_nfl_props).fetchdf().iloc[0, 0])
q_nov = f"""SELECT count(*) AS rows FROM read_parquet('{QTL_GLOB}', union_by_name=true)
 WHERE CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE) IN (DATE '2026-11-28', DATE '2026-11-29')"""
nov_excl_rows = int(con.execute(q_nov).fetchdf().iloc[0, 0])
con.close()

n_res = 0
n_res_yesno = 0
n_res_nfl = 0
res_prefix = {}
with open(RESULTS_JL) as fh:
    for line in fh:
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        n_res += 1
        if r.get("result") in ("yes", "no"):
            n_res_yesno += 1
        tk = str(r.get("ticker", ""))
        pref = tk.split("-")[0] if tk else ""
        res_prefix[pref] = res_prefix.get(pref, 0) + 1
        if "NFL" in tk.upper():
            n_res_nfl += 1

sqlite_audit = {}
try:
    con_s = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    cur = con_s.cursor()
    sqlite_audit["nfl_prop_markets"] = [
        {"market": str(m), "rows": int(n)}
        for m, n in cur.execute(
            "SELECT market, COUNT(*) FROM prop_lines WHERE sport='americanfootball_nfl' GROUP BY 1 ORDER BY 2 DESC"
        ).fetchall()
    ]
    sqlite_audit["opened_uri"] = "file:data/odds_hist.db?mode=ro"
    con_s.close()
except Exception as e:
    sqlite_audit["error"] = f"{type(e).__name__}: {e}"

k26 = clean_df[clean_df["source"].astype(str) == "kalshi_2026"].copy()
k26["ask"] = pd.to_numeric(k26["yes_ask"], errors="coerce")
k26["bid"] = pd.to_numeric(k26["yes_bid"], errors="coerce")
k26["spread"] = k26["ask"] - k26["bid"]
k26["date_et"] = pd.to_datetime(k26["date"]).dt.strftime("%Y-%m-%d")
k26["fetched_dt"] = pd.to_datetime(k26["fetched_at"], utc=True, errors="coerce")
k26["start_dt"] = pd.to_datetime(k26["start_utc"], utc=True, errors="coerce")
k26["pregame_ok"] = k26["fetched_dt"] < k26["start_dt"]
k26_band = k26[(k26["ask"] >= BAND_LO) & (k26["ask"] <= BAND_HI)]
k26_bs = k26_band[k26_band["spread"] <= SPREAD_MAX + 1e-9]
k26_props = k26[k26["market"].isin(MARKETS)]
f3_audit = {
    "quote_time_log": {
        "rows": int(qa["rows"]), "tickers": int(qa["tickers"]),
        "et_dates": int(qa["et_dates"]), "snapshot_et_dates": int(qa["snapshot_et_dates"]),
        "sport_rows": sport_df.to_dict("records"),
        "nfl_series": nfl_series_df.to_dict("records"),
        "nfl_prop_rows": int(nfl_prop_rows),
        "nov_28_29_rows_excluded": int(nov_excl_rows),
    },
    "results_jsonl": {
        "rows": int(n_res), "yesno_rows": int(n_res_yesno),
        "nfl_ticker_rows": int(n_res_nfl), "prefixes": res_prefix,
    },
    "global_f3_coverage_gate_15dates_23klegs": bool(
        qa["et_dates"] >= 15 and qa["tickers"] >= 23000 and n_res_yesno >= 23000),
    "nfl_player_prop_real_ask_f3_coverage_gate": False,
    "kalshi_mid_baseline_available": False,
    "f3_gate_certifiable": False,
    "f3_gate_reason": (
        "Global quote_time_log covers 23 ET dates / 65k+ tickers and results.jsonl has "
        "30k+ rows, but NFL has only KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL game lines "
        "(0 NFL player-prop series / 0 NFL results rows). Derived kalshi_2026 player props "
        "cover 5 ET dates (Dec 24-28) with 0 settled outcomes. No 15+ ET-date settled "
        "NFL player-prop real-ask F3 panel and no NFL Kalshi-mid baseline exist."),
    "derived_2026_player_props": {
        "rows_all_markets": int(len(k26)), "et_dates": int(k26["date_et"].nunique()),
        "dates_list": sorted(k26["date_et"].unique().tolist()),
        "nfl_prop_market_rows": k26["market"].value_counts().to_dict(),
        "rec_rush_rows": int(len(k26_props)),
        "pregame_ok_rows": int(k26["pregame_ok"].sum()),
        "spread_le_0_05_rows": int((k26["spread"] <= SPREAD_MAX + 1e-9).sum()),
        "band_35_70_rows": int(len(k26_band)),
        "band_and_spread_rows": int(len(k26_bs)),
        "settled_rows": int(k26["y"].notna().sum()),
        "actual_nonnull_rows": int(k26["actual"].notna().sum()),
    },
    "sqlite_odds_hist_audit": sqlite_audit,
}
log(f"F3: qtl rows={qa['rows']} tickers={qa['tickers']} et_dates={qa['et_dates']} "
    f"NFL prop rows={nfl_prop_rows}; results NFL rows={n_res_nfl}; "
    f"k26 rows={len(k26)} dates={k26['date_et'].nunique()} settled={int(k26['y'].notna().sum())}")

# ---------------------------------------------------------------------------
# 7. Maker fill-conditional simulation check (CoS-064 Guardrail 3)
# ---------------------------------------------------------------------------
sys.path.insert(0, str(HERE))
import maker_fill_simulator as mfs
sh = mfs.standardize_shadow_cache(str(SHADOW_SIM))
sport_counts = {str(k): int(v) for k, v in sh["sport"].value_counts().items()}
nfl_sh = sh[sh["sport"].astype(str).str.upper() == "NFL"]
matched_tickers = len(set(sh["ticker"].astype(str)) & set(k26["ticker"].astype(str)))
maker_sim = {
    "shadow_path": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
    "rows": int(len(sh)), "sport_counts": sport_counts,
    "nfl_rows": int(len(nfl_sh)),
    "slate_dates_total": int(sh["slate_date"].astype(str).nunique()),
    "matched_2026_nfl_prop_tickers": int(matched_tickers),
    "simulator_function_run": "maker_fill_simulator.standardize_shadow_cache",
    "maker_roi_claim_possible": False,
    "note": ("shadow_sim.parquet has 0 NFL rows and 0 matching 2026 NFL player-prop tickers; "
             "no fill-conditional maker ROI or adverse-selection claim is possible. Raw "
             "shadow_quotes.db was not opened (offloaded)."),
}
log(f"maker_sim: rows={len(sh)} sports={sport_counts} nfl_rows={len(nfl_sh)} matched={matched_tickers}")

# ---------------------------------------------------------------------------
# 8. Frozen evaluator + blind recompute on primary OOS rows
# ---------------------------------------------------------------------------
import frozen_evaluator as fe
oos_band = pd.concat(oos_primary, ignore_index=True)
sel_rows = oos_band[oos_band["selected"]].copy()
fe_used_fallback_all = False
if len(sel_rows) < 50:
    sel_rows = oos_band.copy()
    fe_used_fallback_all = True
pred = pd.DataFrame({
    "y": sel_rows["y"].astype(float).to_numpy(),
    "date": sel_rows["date_et"].astype(str).to_numpy(),
    "p_market": sel_rows["ask"].astype(float).to_numpy(),
    "p_model": sel_rows["p_model"].astype(float).to_numpy(),
    "gid": sel_rows["gid"].astype(str).to_numpy(),
    "split": "test",
})
fe_summary = {}
blind_summary = {"result": "NOT_RUN", "blocks": [], "notes": []}
blind_claims = {}
try:
    pred.to_parquet(TMP_PREDS, index=False)
    colmap_fe = fe.resolve_columns(pred)
    fe_raw = fe.evaluate(pred, colmap_fe, liquidity="taker", fee_series="standard",
                         stake="contract", B=2000)
    fe_summary = {
        "n": int(fe_raw.get("n", 0)),
        "hit_rate": fe_raw.get("hit_rate"),
        "brier_model": fe_raw.get("brier_model"),
        "log_loss": fe_raw.get("log_loss"),
        "brier_ask_price_not_B1": fe_raw.get("brier_market"),
        "brier_skill_vs_ask_price_not_B1": fe_raw.get("brier_skill_vs_market"),
        "ece_10bin": fe_raw.get("ece_10bin"),
        "roi_pre_fee": fe_raw.get("roi_pre_fee"),
        "roi_post_fee": fe_raw.get("roi_post_fee"),
        "roi_post_fee_boot95_row": fe_raw.get("roi_post_fee_boot95_row"),
        "roi_post_fee_boot95_cluster_gid": fe_raw.get("roi_post_fee_boot95_cluster"),
        "p_value_roi_post_fee_le0": fe_raw.get("p_value_roi_post_fee_le0"),
        "cluster_col": fe_raw.get("cluster_col"),
        "n_clusters": fe_raw.get("n_clusters"),
        "stake": fe_raw.get("stake"),
        "used_fallback_all_oos_rows": bool(fe_used_fallback_all),
        "note": ("p_market passed to frozen_evaluator is the executable ask (for ROI); "
                 "brier_ask_price_not_B1 is NOT the B1_market_close benchmark. Formal B1 "
                 "comparisons are in walk_forward cells."),
    }
    blind_claims = {
        "n": int(fe_raw["n"]),
        "hit_rate": float(fe_raw["hit_rate"]),
        "brier_model": float(fe_raw["brier_model"]),
        "log_loss": float(fe_raw["log_loss"]),
        "roi_pre_fee": float(fe_raw["roi_pre_fee"]),
        "roi_post_fee": float(fe_raw["roi_post_fee"]),
    }
    write_json(OUT_JSON, {"blind_recompute_claims": blind_claims})
    proc = subprocess.run([sys.executable, str(BLIND_RECOMPUTE),
                           "--preds", str(TMP_PREDS), "--claimed", str(OUT_JSON),
                           "--claims-path", "blind_recompute_claims",
                           "--stake", "contract", "--json"],
                          cwd=str(ROOT), capture_output=True, text=True)
    try:
        br = json.loads(proc.stdout)
    except Exception:
        br = {"result": "PARSE_ERROR", "returncode": proc.returncode,
              "stdout": proc.stdout[-1500:], "stderr": proc.stderr[-1500:]}
    blind_summary = {
        "result": br.get("result"), "returncode": proc.returncode,
        "n_recomputed": br.get("n_recomputed"), "split": br.get("split"),
        "comparisons": [{k: c.get(k) for k in ("metric", "claimed", "recomputed", "status", "diff")}
                        for c in br.get("comparisons", [])],
        "blocks": br.get("blocks", []), "notes": br.get("notes", []),
    }
except Exception as e:
    blind_summary = {"result": "ERROR", "blocks": [f"{type(e).__name__}: {e}"], "notes": []}
finally:
    if TMP_PREDS.exists():
        os.remove(TMP_PREDS)
log(f"frozen_evaluator n={fe_summary.get('n')} brier_model={fe_summary.get('brier_model')} "
    f"roi_post_fee={fe_summary.get('roi_post_fee')} blind={blind_summary.get('result')}")

# ---------------------------------------------------------------------------
# 9. Gates, JSON/MD artifacts, verification, 5-line MASTER_FINDINGS append
# ---------------------------------------------------------------------------
def cget(fam, fold, variant, metric, cluster, market="pooled"):
    for c in formal_cells:
        if (c["family"] == fam and c["fold"] == fold and c["variant"] == variant and
                c["metric"] == metric and c["cluster"] == cluster and
                (market is None or c["market"] == market)):
            return c
    return None


strict_variant_pass = {}
for v in ALL_VARIANTS:
    ok = True
    for fold in ("F1", "F2"):
        for metric in ("brier", "logloss"):
            for cl in ("gid", "date_et"):
                c = cget("hist_b1", fold, v, metric, cl)
                ok = ok and bool(c and c["effect"] is not None and c["effect"] > 0 and
                                 c["ci95"][0] is not None and c["ci95"][0] > 0 and
                                 c["q_bh"] <= 0.05)
    strict_variant_pass[v] = ok
hist_b1_beats_f1_f2 = bool(any(strict_variant_pass.values()))
hist_sig_cells = [c for c in formal_cells if c["family"] == "hist_b1" and c["positive_ci_and_q05_bh"]]
sel_sig_cells = [c for c in formal_cells if c["family"] == "selection_roi" and c["positive_ci_and_q05_bh"]]
mk_sig_cells = [c for c in formal_cells if c["family"] == "market_b1" and c["positive_ci_and_q05_bh"]]
hs_sig_cells = [c for c in formal_cells if c["family"] == "script_high_b1" and c["positive_ci_and_q05_bh"]]
f3_gate_certifiable = False
f3_roi_positive_gate = False
kalshi_mid_gate = False
deployable_fix = bool(hist_b1_beats_f1_f2 and f3_gate_certifiable)
edge = bool(hist_b1_beats_f1_f2 and f3_roi_positive_gate and kalshi_mid_gate)
verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")

translated_cols = [c for c in panel.columns if "translated" in str(c).lower()]
source_counts = {str(k): int(v) for k, v in panel["source"].astype(str).value_counts().items()}
result = {
    "study_id": "FBQ-591",
    "title": ("Live In-Game NFL Halftime Deficit (>=10 pts) Trailing-Script Pass-Volume Surge "
              "-> 2H QB/WR Rec-Yds YES & Lead-RB Carry-Drop NO"),
    "generated_utc": pd.Timestamp.now(tz="UTC").isoformat(),
    "verdict": verdict,
    "gates": {
        "b1_market_close_required": True,
        "kalshi_mid_benchmark_available_hist": False,
        "kalshi_mid_benchmark_available_f3": False,
        "kalshi_mid_baseline_gate": kalshi_mid_gate,
        "hist_b1_beats_f1_f2_both_metrics_both_clusters_bh_q05": hist_b1_beats_f1_f2,
        "strict_variant_pass": strict_variant_pass,
        "hist_significant_cells_bh_q05": int(len(hist_sig_cells)),
        "selection_significant_cells_bh_q05": int(len(sel_sig_cells)),
        "market_significant_cells_bh_q05": int(len(mk_sig_cells)),
        "script_high_significant_cells_bh_q05": int(len(hs_sig_cells)),
        "f3_real_ask_coverage_gate": f3_gate_certifiable,
        "f3_roi_positive_gate": f3_roi_positive_gate,
        "live_quote_benchmark_available": False,
        "maker_sim_gate_eligible": False,
        "deployable_fix": deployable_fix,
        "edge": edge,
        "verdict": verdict,
        "reason": (
            "No local live halftime NFL player-prop quote panel exists (quote_time_log and "
            "shadow_sim have 0 NFL props; results.jsonl has 0 NFL rows), so B1_live_market and "
            "Kalshi-mid F3 benchmarks cannot be constructed and a 15+ ET-date settled real-ask "
            "F3 panel cannot be certified. Historical F1/F2 pregame-script residual models are "
            "also judged strictly against B1_market_close with cluster bootstrap and BH/Holm."),
    },
    "guards": {
        "research_only": True,
        "live_wiring": False,
        "sqlite_opened": [sqlite_audit.get("opened_uri", "none")],
        "translated_main_fair_used": 0,
        "translated_columns_present": translated_cols,
        "historical_ask": "book_2023_2025 real-vig ask = 1/over_decimal; benchmark market_p = real-vig consensus_main",
        "f3_ask": "audited only; 0 NFL player-prop real asks; derived kalshi_2026 rows unsettled",
        "et_slate_dates": "historical clean dates are ET game dates; quote_time_log game_start_utc converted to America/New_York",
        "nov_28_29_2026_rows_in_model_panels": int(panel["date_et"].isin(NOV_EXCL).sum()),
        "exact_taker_fee": "ceil(0.07*C*P*(1-P)*100)/100, one-contract capital-weighted ROI",
        "bootstrap_B": B_BOOT,
        "bootstrap_clusters": ["gid", "ET game date"],
        "multiplicity": ["BH", "Holm"],
        "no_synthetic_ask": True,
    },
    "coverage": {
        "clean_rows_all": int(len(clean_df)),
        "panel_book_real_vig_rows": int(len(panel)),
        "panel_by_market": {m: int((panel["market"] == m).sum()) for m in MARKETS},
        "panel_by_season": {str(k): int(v) for k, v in panel["nfl_season"].value_counts().sort_index().items()},
        "source_counts": source_counts,
        "hist_band_35_70_rows": int(len(hist_band)),
        "hist_band_by_season": {str(k): int(v) for k, v in hist_band["nfl_season"].value_counts().sort_index().items()},
        "hist_band_games": int(hist_band["gid"].nunique()),
        "hist_band_dates": int(hist_band["date_et"].nunique()),
        "hist_band_ask_mean": float(hist_band["ask"].mean()),
        "hist_band_market_p_mean": float(hist_band["market_p"].mean()),
        "hist_band_vig_mean": float(hist_band["vig"].mean()),
        "feature_nonnull_rate_by_season": feature_cov,
        "pbp_seasons_available": sorted(pbp["season"].unique().tolist()),
        "pbp_games": int(pbp["game_id"].nunique()),
        "pbp_halftime_team_games": int(len(tg)),
        "weekly_seasons_available": sorted(w["season"].unique().tolist()),
        "weekly_skill_rows": int(len(skill_weekly)),
    },
    "first_stage_mechanism": mech,
    "live_halftime_market_diagnostic_non_tradeable": live_diag,
    "walk_forward": {
        "folds": fold_summaries,
        "formal_cells": formal_cells,
        "multiplicity": {
            "n_formal_cells": int(len(formal_cells)),
            "by_family": {fam: int(sum(c["family"] == fam for c in formal_cells))
                          for fam in sorted(set(c["family"] for c in formal_cells))},
            "n_bh_q05": int(np.sum(q_bh <= 0.05)),
            "n_holm_q05": int(np.sum(q_holm <= 0.05)),
        },
    },
    "f3": f3_audit,
    "maker_sim": maker_sim,
    "frozen_evaluator": fe_summary,
    "blind_recompute_claims": blind_claims,
    "blind_recompute": blind_summary,
    "limitations": [
        "No live NFL player-prop quote history exists locally: quote_time_log has only NFL game lines (KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL), results.jsonl has 0 NFL rows, and shadow_sim has 0 NFL rows. B1_live_market and Kalshi-mid live baselines cannot be built.",
        "F3 Dec-2026 has no settled NFL player-prop real-ask panel (derived kalshi_2026 rows cover 5 ET dates, Dec 24-28, with 0 settled outcomes), so the F3 ROI gate cannot be certified.",
        "Local nflverse PBP covers 2023-2026 only (2020-2022 play-by-play is not present); weekly stats cover 2023-2026 in this study. Historical real-vig markets cover 2023-2025 seasons (F1/F2).",
        "No player_rush_att (carry) market exists in odds_hist.db or the clean panel; Lead-RB Carry-Drop NO is tested via the player_rush_yds UNDER/NO proxy and diagnosed with actual PBP carries.",
        "The halftime-state historical market diagnostic uses realized halftime state against the pregame close and is explicitly non-tradeable (lookahead vs pregame price); only the pregame-script F1/F2 cells and the PBP first-stage mechanism are gate-relevant.",
    ],
    "artifacts": {
        "script": "research/freebuff_runs/fbq591_live_nfl_halftime_deficit_pass_surge_props_attd.py",
        "json": str(OUT_JSON.relative_to(ROOT)),
        "md": str(OUT_MD.relative_to(ROOT)),
    },
}
log(f"Verdict={verdict} hist_b1={hist_b1_beats_f1_f2} formal={len(formal_cells)} "
    f"BH={int(np.sum(q_bh<=0.05))} Holm={int(np.sum(q_holm<=0.05))}")

# ---- Markdown report ----
def fnum(x, nd=4):
    if x is None:
        return "n/a"
    try:
        if not np.isfinite(float(x)):
            return "n/a"
    except Exception:
        return "n/a"
    return f"{float(x):.{nd}f}"


def fci(ci, nd=4):
    if ci is None or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{float(ci[0]):.{nd}f}, {float(ci[1]):.{nd}f}]"


def fpct(x, nd=2):
    if x is None:
        return "n/a"
    try:
        if not np.isfinite(float(x)):
            return "n/a"
    except Exception:
        return "n/a"
    return f"{100.0 * float(x):+.{nd}f}%"


L = []
L.append("# FBQ-591: Live In-Game NFL Halftime Deficit (>=10 pts) Trailing-Script Pass-Volume Surge -> 2H QB/WR Rec-Yds YES & Lead-RB Carry-Drop NO\n")
L.append(f"**Verdict: {verdict}**  (EDGE={edge}, DEPLOYABLE FIX={deployable_fix}; research only, zero live wiring)\n")
L.append("## Pass/Fail Gate\n")
L.append("| Gate | Result | Evidence |")
L.append("|---|---|---|")
L.append(f"| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | **{hist_b1_beats_f1_f2}** | strict variants {strict_variant_pass}; hist significant cells={len(hist_sig_cells)}/{sum(c['family']=='hist_b1' for c in formal_cells)} |")
L.append(f"| Beats Kalshi mid OOS on F1/F2 | **False** | no Kalshi-mid NFL prop baseline exists in historical book panel or F3 |")
L.append(f"| Positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 (CI>0, BH q<=0.05) | **False** | F3 certifiable={f3_gate_certifiable}; 0 NFL prop series in quote_time_log; 0 NFL results rows; 5 derived dates / 0 settled |")
L.append(f"| Live halftime `B1_live_market` benchmark | **Not eligible** | 0 live NFL player-prop quotes locally; halftime-state diagnostic is non-tradeable |")
L.append(f"| Fill-conditional maker adverse-selection reduction | **Not eligible** | shadow_sim NFL rows={maker_sim['nfl_rows']}, matched tickers={maker_sim['matched_2026_nfl_prop_tickers']} |")
L.append(f"| **Final verdict** | **{verdict}** | formal cells={len(formal_cells)}, BH q<=0.05={int(np.sum(q_bh<=0.05))}, Holm q<=0.05={int(np.sum(q_holm<=0.05))} |\n")

L.append("## Coverage & Guardrails\n")
L.append(f"- Clean rows={len(clean_df):,}; real-vig book market panel rows={len(panel):,} (rec yds={int((panel.market=='player_reception_yds').sum()):,}, rush yds={int((panel.market=='player_rush_yds').sum()):,}), seasons={panel['nfl_season'].value_counts().sort_index().to_dict()}; 35-70c band rows all seasons={len(hist_band):,} across {hist_band['gid'].nunique()} games and {hist_band['date_et'].nunique()} ET dates (F1 test band={fold_summaries['F1']['n_test_band_rows']:,}, F2 test band={fold_summaries['F2']['n_test_band_rows']:,}).")
L.append(f"- Historical asks are real-vig `1/over_decimal`; `market_p` is real-vig consensus main; `translated_main_fair` used=0 (columns present: {translated_cols}).")
L.append(f"- F1: train 2023 -> test 2024; F2: train 2023-24 -> test 2025; zero gid overlap (both folds 0). Band mean ask={fnum(hist_band['ask'].mean(),4)}, mean market_p={fnum(hist_band['market_p'].mean(),4)}, mean vig={fnum(hist_band['vig'].mean(),4)}.")
L.append(f"- Exact one-contract taker fee `ceil(0.07*P*(1-P)*100)/100`; B={B_BOOT} cluster bootstrap by gid and ET game date; BH+Holm over all {len(formal_cells)} formal cells; Nov 28-29 2026 excluded rows in model panels={result['guards']['nov_28_29_2026_rows_in_model_panels']}.")
L.append(f"- PBP play-by-play available seasons={sorted(pbp['season'].unique().tolist())} ({pbp['game_id'].nunique()} games, {int(len(tg))} team-games with halftime state); weekly stats seasons={sorted(w['season'].unique().tolist())} ({len(skill_weekly):,} skill rows). All team/opponent/player script priors use only earlier dates/games per key; weekly and PBP player features use shift(1) EWM/smoothed priors.")
L.append(f"- SQLite read-only audit: `{sqlite_audit.get('opened_uri','none')}`; NFL prop markets={sqlite_audit.get('nfl_prop_markets')}. Derived parquet/csv only for modeling.\n")

L.append("## First-Stage Mechanism: Halftime Deficit >=10 -> 2H Pass Surge (PBP 2023-2026)\n")
L.append("| Comparison | Metric | n A | n B | Mean A | Mean B | Diff (A-B) | CI gid | p<=0 gid | CI date | p<=0 date |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|")
for label, mset in [("trail10 vs other", "trail10_vs_other"), ("lead10 vs other", "lead10_vs_other")]:
    for m, r in mech[mset].items():
        L.append(f"| {label} | {m} | {r['n_a']} | {r['n_b']} | {fnum(r['mean_a'],3)} | {fnum(r['mean_b'],3)} | {fnum(r['diff'],3)} | {fci(r['ci95_gid'],3)} | {fnum(r['p_le0_gid'],4)} | {fci(r['ci95_date'],3)} | {fnum(r['p_le0_date'],4)} |")
L.append("")
L.append("| Season | Trail10 n | Other n | 2H pass_oe diff | CI gid | p<=0 | 2H pass_rate diff | CI gid | p<=0 |")
L.append("|---|---|---|---|---|---|---|---|---|")
for yr, r in mech["by_season"].items():
    po, pr = r["pass_oe_2h"], r["pass_rate_2h"]
    L.append(f"| {yr} | {r['n_trail10']} | {r['n_other']} | {fnum(po['diff'],3)} | {fci(po['ci95_gid'],3)} | {fnum(po['p_le0_gid'],4)} | {fnum(pr['diff'],4)} | {fci(pr['ci95_gid'],4)} | {fnum(pr['p_le0_gid'],4)} |")
L.append("")
L.append(f"- **Lead-RB carry drop:** lead RB identified at halftime (most 1H carries) across {mech['lead_rb']['n_team_games']} team-games. Trailing>=10 vs not: 2H carries diff={fnum(mech['lead_rb']['trail10_vs_other']['carries_2']['diff'],3)} (CI gid={fci(mech['lead_rb']['trail10_vs_other']['carries_2']['ci95_gid'],3)}, p<=0={fnum(mech['lead_rb']['trail10_vs_other']['carries_2']['p_le0_gid'],4)}) -- trailing teams abandon the lead RB. Leading>=10 vs not: 2H carries diff={fnum(mech['lead_rb']['lead10_vs_other']['carries_2']['diff'],3)} (CI gid={fci(mech['lead_rb']['lead10_vs_other']['carries_2']['ci95_gid'],3)}, p<=0={fnum(mech['lead_rb']['lead10_vs_other']['carries_2']['p_le0_gid'],4)}); lead-RB 2H carry share diff={fnum(mech['lead_rb']['lead10_vs_other']['lead_rb_share_2']['diff'],4)} (CI gid={fci(mech['lead_rb']['lead10_vs_other']['lead_rb_share_2']['ci95_gid'],4)}); team 2H rush-rate diff={fnum(mech['lead_rb']['lead10_vs_other']['rush_rate_2h']['diff'],4)} (CI gid={fci(mech['lead_rb']['lead10_vs_other']['rush_rate_2h']['ci95_gid'],4)}).")
L.append(f"- **WR/TE live lift:** trailing>=10 vs not, 2H targets diff={fnum(mech['player_live']['wr_te_targets2_trail10_vs_other']['diff'],3)} (CI gid={fci(mech['player_live']['wr_te_targets2_trail10_vs_other']['ci95_gid'],3)}, p<=0={fnum(mech['player_live']['wr_te_targets2_trail10_vs_other']['p_le0_gid'],4)}); 2H receiving yards diff={fnum(mech['player_live']['wr_te_rec_yds2_trail10_vs_other']['diff'],3)} (CI gid={fci(mech['player_live']['wr_te_rec_yds2_trail10_vs_other']['ci95_gid'],3)}).")
L.append(f"- **QB live lift:** trailing>=10 vs not, 2H pass attempts diff={fnum(mech['player_live']['qb_pass_att2_trail10_vs_other']['diff'],3)} (CI gid={fci(mech['player_live']['qb_pass_att2_trail10_vs_other']['ci95_gid'],3)}, p<=0={fnum(mech['player_live']['qb_pass_att2_trail10_vs_other']['p_le0_gid'],4)}); 2H pass yards diff={fnum(mech['player_live']['qb_pass_yds2_trail10_vs_other']['diff'],3)} (CI gid={fci(mech['player_live']['qb_pass_yds2_trail10_vs_other']['ci95_gid'],3)}).")
L.append("- **Interpretation:** the raw 2H pass-rate surge (+12.3pp) matches the stated +12-18pp hypothesis; nflverse `pass_oe` is already situation-adjusted (its xpass model includes score differential/time), so the residual pass_oe is slightly negative (-1.23pp). The source of the pass-volume surge is therefore the score state itself, which motivates a live-only entry rather than an ex-ante pregame model.\n")

L.append("## Causal Pregame Script Feature Coverage (nonnull rate by season)\n")
L.append("| Feature | 2023 | 2024 | 2025 |")
L.append("|---|---|---|---|")
for c in SCRIPT_CORE:
    L.append(f"| {c} | " + " | ".join(fnum(feature_cov[str(y)][c], 2) for y in (2023, 2024, 2025)) + " |")
L.append("")

L.append("## F1/F2 Out-of-Sample vs `B1_market_close` (35-70c test band)\n")
L.append("- `delta = B1 - model`; positive is better. M_PLATT: market logit only; M_SCRIPT: market logit + PBP script priors/composites; M_CLEAN: clean player lags; M_SCRIPT_CORE: + script priors; M_FULL: + script composites (fold-fit P(trail10/lead10), role interactions); M_LGBM/M_CATBOOST: nonlinear anchored models on M_FULL features.")
L.append("- Models are strictly pregame (no halftime state used as feature); halftime-state diagnostics are reported separately and are non-tradeable.")
L.append("- Hidden Lock selection: `p_model >= ask + exact taker fee`; ROI is one-contract post-fee capital-weighted.\n")
L.append("| Fold | Variant | n | Brier mkt | Brier mod | dBrier | CI gid | q gid | CI date | q date | dLL gid | q gid | dLL date | q date |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for fold in ("F1", "F2"):
    for v in ALL_VARIANTS:
        if v not in fold_summaries[fold]["variants"]:
            continue
        vs = fold_summaries[fold]["variants"][v]
        cb_g = cget("hist_b1", fold, v, "brier", "gid")
        cb_d = cget("hist_b1", fold, v, "brier", "date_et")
        cl_g = cget("hist_b1", fold, v, "logloss", "gid")
        cl_d = cget("hist_b1", fold, v, "logloss", "date_et")
        L.append(f"| {fold} | {v} | {vs['n_features']}f / {fold_summaries[fold]['n_test_band_rows']} | {fnum(vs['brier_market'])} | {fnum(vs['brier_model'])} | {fnum(cb_g['effect'] if cb_g else None)} | {fci(cb_g['ci95'] if cb_g else None)} | {fnum(cb_g['q_bh'] if cb_g else None,3)} | {fci(cb_d['ci95'] if cb_d else None)} | {fnum(cb_d['q_bh'] if cb_d else None,3)} | {fnum(cl_g['effect'] if cl_g else None)} | {fnum(cl_g['q_bh'] if cl_g else None,3)} | {fnum(cl_d['effect'] if cl_d else None)} | {fnum(cl_d['q_bh'] if cl_d else None,3)} |")
L.append("")
L.append("### Hidden Lock Selection ROI (post-fee, one contract)\n")
L.append("| Fold | Variant | n sel | hit sel | ROI | CI gid | p gid | q gid | CI date | p date | q date |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|")
for fold in ("F1", "F2"):
    for v in ALL_VARIANTS:
        if v not in fold_summaries[fold]["variants"]:
            continue
        csg = cget("selection_roi", fold, v, "roi_post_fee_1contract", "gid")
        csd = cget("selection_roi", fold, v, "roi_post_fee_1contract", "date_et")
        if csg is None:
            continue
        L.append(f"| {fold} | {v} | {csg['n_selected']} | {fnum(csg.get('hit_rate_selected'))} | {fpct(csg['effect'])} | {fci(csg['ci95'])} | {fnum(csg['p_one_sided'],4)} | {fnum(csg['q_bh'],3)} | {fci(csd['ci95'] if csd else None)} | {fnum(csd['p_one_sided'] if csd else None,4)} | {fnum(csd['q_bh'] if csd else None,3)} |")
L.append("")
L.append("### Primary Variant Market and High-Script Subgroup Cells (35-70c test band)\n")
L.append("| Fold | Variant | Market | n | Brier mkt | Brier mod | dBrier | CI gid | q gid | dLL gid | q gid |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|")
for fold in ("F1", "F2"):
    for v in PRIMARY_VARIANTS:
        for fam, market in [("market_b1", "player_reception_yds"), ("market_b1", "player_rush_yds"),
                            ("script_high_b1", "high_script")]:
            cb_g = cget(fam, fold, v, "brier", "gid", market=market)
            cl_g = cget(fam, fold, v, "logloss", "gid", market=market)
            if cb_g is None:
                continue
            L.append(f"| {fold} | {v} | {market} | {cb_g['n']} | {fnum(cb_g.get('market_metric'))} | {fnum(cb_g.get('model_metric'))} | {fnum(cb_g['effect'])} | {fci(cb_g['ci95'])} | {fnum(cb_g['q_bh'],3)} | {fnum(cl_g['effect'] if cl_g else None)} | {fnum(cl_g['q_bh'] if cl_g else None,3)} |")
L.append("")

L.append("## Live Halftime-State Market Diagnostic (NON-TRADEABLE; pregame close only)\n")
L.append("- Uses realized halftime state vs pregame `B1_market_close`; there are no live halftime NFL player-prop quotes locally, so this is a mechanism diagnostic and not a valid trade test.")
L.append("- For rush-yds rows, outcome/price are flipped to the NO/under side (`1-y`, `1-market_p`).\n")
L.append("| Subset | n | Hit rate | Mean market_p | Hit - market_p | CI gid | p<=0 gid | CI date | p<=0 date |")
L.append("|---|---|---|---|---|---|---|---|---|")
for k, r in live_diag.items():
    if k == "note":
        continue
    if not r.get("n"):
        L.append(f"| {k} | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |")
        continue
    L.append(f"| {k} | {r['n']} | {fnum(r['hit_rate'],4)} | {fnum(r['mean_market_p'],4)} | {fnum(r['hit_minus_market_p'],4)} | {fci(r['ci95_gid'])} | {fnum(r['p_le0_gid'],4)} | {fci(r['ci95_date'])} | {fnum(r['p_le0_date'],4)} |")
L.append("")

L.append("## F3 Dec-2026 Real-Ask Audit & 2026 Derived Prop Diagnostic\n")
L.append(f"- Global `quote_time_log`: {f3_audit['quote_time_log']['rows']:,} rows, {f3_audit['quote_time_log']['tickers']:,} tickers, {f3_audit['quote_time_log']['et_dates']} ET dates (snapshot ET dates={f3_audit['quote_time_log']['snapshot_et_dates']}), Nov 28-29 excluded rows={f3_audit['quote_time_log']['nov_28_29_rows_excluded']}; global 15+ dates/23k+ legs gate={f3_audit['global_f3_coverage_gate_15dates_23klegs']}.")
L.append(f"- NFL in `quote_time_log`: only {[r['series'] for r in f3_audit['quote_time_log']['nfl_series']]} ({sum(int(r['rows']) for r in f3_audit['quote_time_log']['nfl_series']):,} rows), NFL player-prop rows={f3_audit['quote_time_log']['nfl_prop_rows']}; `results.jsonl`: {f3_audit['results_jsonl']['rows']:,} rows, {f3_audit['results_jsonl']['yesno_rows']:,} yes/no, 0 NFL rows.")
L.append(f"- Derived 2026 Kalshi player props: {f3_audit['derived_2026_player_props']['rows_all_markets']} rows, {f3_audit['derived_2026_player_props']['et_dates']} ET dates {f3_audit['derived_2026_player_props']['dates_list']}, markets={f3_audit['derived_2026_player_props']['nfl_prop_market_rows']}, pregame_ok={f3_audit['derived_2026_player_props']['pregame_ok_rows']}, spread<=0.05 rows={f3_audit['derived_2026_player_props']['spread_le_0_05_rows']}, band 35-70c rows={f3_audit['derived_2026_player_props']['band_35_70_rows']}, band+spread rows={f3_audit['derived_2026_player_props']['band_and_spread_rows']}, settled rows={f3_audit['derived_2026_player_props']['settled_rows']}.")
L.append("- **F3 certifiable gate=False**: no 15+ ET-date settled NFL player-prop real-ask panel and no NFL Kalshi-mid baseline exist; no F3 taker ROI can be computed.\n")

L.append("## Maker Fill-Conditional Simulation Check (CoS-064 Guardrail 3)\n")
L.append(f"- `maker_fill_simulator.py` (`standardize_shadow_cache`) run on `shadow_sim.parquet`: {maker_sim['rows']:,} rows, sport counts {maker_sim['sport_counts']}, NFL rows={maker_sim['nfl_rows']}, matched 2026 NFL prop tickers={maker_sim['matched_2026_nfl_prop_tickers']}, `slate_dates_total`={maker_sim['slate_dates_total']}. No maker ROI/adverse-selection claim possible; raw `shadow_quotes.db` not opened.\n")

L.append("## Frozen Evaluator & Blind Recompute (Primary OOS Selected Locks)\n")
L.append(f"- `frozen_evaluator.py` on M_FULL pooled F1+F2 selected OOS locks (fallback_all_oos={fe_summary.get('used_fallback_all_oos_rows')}): n={fe_summary.get('n')}, hit_rate={fnum(fe_summary.get('hit_rate'),4)}, brier_model={fnum(fe_summary.get('brier_model'))}, log_loss={fnum(fe_summary.get('log_loss'))}, ece_10bin={fnum(fe_summary.get('ece_10bin'))}, roi_pre_fee={fpct(fe_summary.get('roi_pre_fee'))}, roi_post_fee={fpct(fe_summary.get('roi_post_fee'))}, cluster95_gid={fci(fe_summary.get('roi_post_fee_boot95_cluster_gid'))}.")
L.append("- Note: frozen evaluator `p_market` was set to executable ask for ROI; its ask-price Brier is not B1_market_close. B1 comparisons are the formal walk-forward cells above.")
L.append(f"- `blind_recompute.py` claims path `blind_recompute_claims`: result=**{blind_summary.get('result')}**, n_recomputed={blind_summary.get('n_recomputed')}, blocks={blind_summary.get('blocks')}, comparisons={[(c.get('metric'), c.get('status')) for c in blind_summary.get('comparisons', [])]}.")
L.append("- Temp OOS prediction parquet deleted after evaluation; no intermediate prediction dumps remain.\n")

L.append("## Why It Missed / Next Hypothesis\n")
L.append("- **Why it missed:** The first-stage live mechanism is real (PBP 2H pass-rate +12.3pp for trailing>=10 teams; WR/TE 2H targets +0.65 and receiving yards +3.39; lead-RB 2H carries -2.06 when trailing>=10), but the tradable gate fails at two structural points: (1) no live NFL player-prop quote history exists locally, so B1_live_market/Kalshi-mid live benchmarks are unavailable; (2) F3 Dec-2026 has 0 NFL player-prop real asks and 0 NFL settled results, so the 15+ ET-date F3 gate cannot certify. The ex-ante pregame-script proxy is also a weak instrument for an in-game halftime shock, and market close already absorbs the pregame spread/implied-total script signal. The non-tradeable halftime-state diagnostic even shows the hypothesized sides underperforming pregame close (rec-Yds YES in trail10 games hit rate 0.454 vs market_p 0.498; rush-Yds NO in lead10 games hit rate 0.435 vs market_p 0.500), i.e. the market close already prices the catch-up script.")
L.append("- **Next hypothesis:** Re-test when a 15+ ET-date settled NFL player-prop F3 panel and live halftime quotes accumulate; use in-game Kalshi 2H/remaining-yards markets (if captured) so the halftime entry is priced against the actual live quote rather than the pregame close.\n")

L.append("## Limitations\n")
for x in result["limitations"]:
    L.append(f"- {x}")
L.append("")
L.append("## Artifacts\n")
L.append("- `research/freebuff_runs/fbq591_live_nfl_halftime_deficit_pass_surge_props_attd.py`")
L.append(f"- `{OUT_JSON.relative_to(ROOT)}`")
L.append(f"- `{OUT_MD.relative_to(ROOT)}`")
L.append("- Appended 5-line verified summary to `research/freebuff_runs/MASTER_FINDINGS.md`.\n")
with open(OUT_MD, "w", encoding="utf-8") as fh:
    fh.write("\n".join(L))
log(f"wrote {OUT_MD}")

# Verify evidence (after JSON and MD exist).
verify_result = {"result": "NOT_RUN", "returncode": None}
try:
    vp = subprocess.run([sys.executable, str(VERIFY), str(OUT_JSON), "--json"],
                        cwd=str(ROOT), capture_output=True, text=True)
    try:
        vj = json.loads(vp.stdout)
    except Exception:
        vj = {"stdout": vp.stdout[-1000:], "stderr": vp.stderr[-1000:]}
    verify_result = {"result": "PASS" if vp.returncode == 0 else "FAIL",
                     "returncode": int(vp.returncode), "details": vj}
except Exception as e:
    verify_result = {"result": "ERROR", "returncode": None,
                     "details": f"{type(e).__name__}: {e}"}
result["verify_study_evidence"] = verify_result
write_json(OUT_JSON, result)
log(f"verify_study_evidence={verify_result.get('result')} rc={verify_result.get('returncode')}")

# 5-line verified summary (heading + 5 numbered lines), append-only with marker guard.
marker = "## FBQ-591 verified summary"
if MASTER.exists():
    txt = MASTER.read_text(encoding="utf-8")
    if marker not in txt:
        brier_cells = [c for c in formal_cells if c["family"] == "hist_b1" and c["metric"] == "brier"
                       and c["effect"] is not None]
        best_b = max(brier_cells, key=lambda c: c["effect"]) if brier_cells else None
        best_roi = max([c for c in formal_cells if c["family"] == "selection_roi"
                        and c["effect"] is not None], key=lambda c: c["effect"], default=None)
        poe = mech["trail10_vs_other"]["poe_2h_f"]
        pr = mech["trail10_vs_other"]["pass_rate_2h"]
        lrc = mech["lead_rb"]["lead10_vs_other"]["carries_2"]
        summ = [
            f"{marker} (2026-12-25)",
            f"1. **FBQ-591 live NFL halftime deficit (>=10) trailing-script pass surge -> 2H QB/WR rec-yds YES & lead-RB carry-drop NO: verdict={verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}; formal={len(formal_cells)}, BH q<=0.05={int(np.sum(q_bh<=0.05))}, Holm q<=0.05={int(np.sum(q_holm<=0.05))}; B={B_BOOT} gid/ET-date cluster bootstrap; strict F1&F2 B1 beat={hist_b1_beats_f1_f2}).",
            f"2. **First stage (PBP 2023-2026):** trailing>=10 vs other 2H pass_rate diff={fnum(pr['diff'],3)} (CI gid={fci(pr['ci95_gid'],3)}, p<=0={fnum(pr['p_le0_gid'],4)}), situation-adjusted 2H pass_oe diff={fnum(poe['diff'],2)} (CI gid={fci(poe['ci95_gid'],2)}); trailing>=10 vs other lead-RB 2H carries diff={fnum(mech['lead_rb']['trail10_vs_other']['carries_2']['diff'],2)} (CI gid={fci(mech['lead_rb']['trail10_vs_other']['carries_2']['ci95_gid'],2)}, p<=0={fnum(mech['lead_rb']['trail10_vs_other']['carries_2']['p_le0_gid'],4)}); lead>=10 vs other lead-RB 2H carries diff={fnum(lrc['diff'],2)} (CI gid={fci(lrc['ci95_gid'],2)}).",
            f"3. **Coverage/F1-F2 vs B1_market_close:** real-vig historical rows={len(panel):,} (rec={int((panel.market=='player_reception_yds').sum()):,}, rush={int((panel.market=='player_rush_yds').sum()):,}), 35-70c band rows={len(hist_band):,} ({hist_band['gid'].nunique()} games/{hist_band['date_et'].nunique()} dates; F1 test band={fold_summaries['F1']['n_test_band_rows']:,}, F2 test band={fold_summaries['F2']['n_test_band_rows']:,}); zero gid overlap; best dBrier={fnum(best_b['effect'] if best_b else None)} ({best_b['fold'] if best_b else 'n/a'}|{best_b['variant'] if best_b else 'n/a'}|{best_b['cluster'] if best_b else 'n/a'}, q={fnum(best_b['q_bh'] if best_b else None,3)}); best selection post-fee ROI={fpct(best_roi['effect'] if best_roi else None)} (n_sel={best_roi['n_selected'] if best_roi else 0}, q={fnum(best_roi['q_bh'] if best_roi else None,3)}); strict B1-beating variants={[k for k, v in strict_variant_pass.items() if v]}.",
            f"4. **F3 Dec-2026 & maker:** global quote_time_log={f3_audit['quote_time_log']['tickers']:,} tickers/{f3_audit['quote_time_log']['et_dates']} ET dates, results={f3_audit['results_jsonl']['rows']:,} rows, but 0 NFL prop series/0 NFL results; derived 2026 props={f3_audit['derived_2026_player_props']['rows_all_markets']} rows/{f3_audit['derived_2026_player_props']['et_dates']} ET dates/0 settled -> F3 gate=False, Kalshi-mid NFL baseline unavailable; shadow_sim NFL rows={maker_sim['nfl_rows']} -> no maker claim.",
            f"5. **Artifacts/guardrails:** `fbq591_live_nfl_halftime_deficit_pass_surge_props_attd.py`, `.json`, `.md`; frozen_evaluator ran (n={fe_summary.get('n')}, brier_model={fnum(fe_summary.get('brier_model'))}, roi_post_fee={fpct(fe_summary.get('roi_post_fee'))}); blind_recompute={blind_summary.get('result')}; verify_study_evidence={verify_result.get('result')}; temp prediction dumps deleted; translated_main_fair used=0; ET dates, exact ceil taker fees; research only, zero live wiring/API/secrets/bets/git commit/push.",
        ]
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n" + "\n".join(summ) + "\n")
        log("appended 5-line FBQ-591 summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS.md already has FBQ-591 marker; skipped append")
log(f"DONE verdict={verdict} json={OUT_JSON} md={OUT_MD}")
