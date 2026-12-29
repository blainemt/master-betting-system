#!/usr/bin/env python3
"""FBQ-617: NFL Game-Script Conditional Correlation SGPs
(Fav Spread + Opp WR Over, Fav Spread + Fav RB Over, Dog ML + Dog RB Over).

Research only. Read-only inputs only. No bets, no trading APIs, no live wiring,
no credential reads, no SQLite writes, no git commit/push. All outputs stay
inside research/freebuff_runs/.

Design
------
1. Historical real-vig prop panel: fs_nfl_contracts_features_clean.parquet
   (source=book_2023_2025, modal main line) for player_reception_yds,
   player_receptions, player_rush_yds. Ask = 1/over_decimal, fair_b =
   market_p (real-vig consensus_main). translated_main_fair is absent/banned.
2. Game side: data/raw/nfl_games.csv REG 2023-2025 real two-way vigged close
   (moneyline and spread odds) devigged to fair_a; favorite/underdog from the
   sign of home spread_line (positive = home favored). Spread pushes excluded.
3. Pair families (A = game leg, B = prop over; pair outcome = A and B):
     fav_cover_dog_wr_over  : favorite covers spread & underdog WR rec yds over
     fav_cover_fav_rb_over  : favorite covers spread & favorite RB1 rush yds over
     dog_ml_dog_rb_over     : underdog ML wins & underdog RB1 rush yds over
   plus WC variants (WR1, receptions, fav ML, dog WR).
   B1_market_close = fair_a * fair_b (independence of real-vig market closes).
4. PBP 2023-2026 (nflverse play-by-play + participation) builds strictly causal
   pregame priors:
     CORE: coach neutral-vs-trailing pass-rate slope, RB bellcow snap share,
           opponent pass-funnel index.
     CREATIVE (t2735u): trailing no-huddle tempo spike, WR slot-vs-boundary
           garbage-time target share delta, RB clock-kill cannibalization,
           garbage-time target share (all / 2H trailing).
5. Models per expanding season fold (F1 train 2023 -> test 2024; F2 train
   2023-24 -> test 2025; zero gid overlap):
     COP_GAUSS  Gaussian copula on market marginals with family rho (MLE)
     COP_T      Student-t copula with family rho and nu (MLE)
     RES_CORE / RES_CREATIVE / RES_FULL  offset-logit residual over
                logit(B1_market_close) with core/creative features + family dummies.
6. Evaluation vs B1_market_close: delta Brier/log-loss (positive = model
   better), gid- and ET-date-clustered bootstrap (B=2000), BH + Holm q<=0.05.
   Selection hidden lock p_model >= combo_ask + exact ceil taker fee, where
   combo_ask = ask_a * ask_b * empirical RFQ 2-leg cut from
   data/real_kalshi_combos.jsonl (audited in-script). Kalshi mid unavailable
   for NFL props (audited); F3 Dec-2026 real-ask audit reports coverage.
7. Frozen evaluator + blind recompute on primary OOS preds; maker diagnostic
   via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet; report to
   .json/.md; 5-line verified summary appended to MASTER_FINDINGS.md.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit
from scipy.stats import norm, t as tdist

T0 = time.time()
STUDY = "FBQ-617"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq617_nfl_script_correlation_sgp"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.parquet"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
MAKER_SIM = HERE / "maker_fill_simulator.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
TMP_EVAL = HERE / "_fbq617_tmp_eval.json"

RAW = ROOT / "research/nfl_specialist/ns9_cos028/raw"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
COMBOS_JL = ROOT / "data/real_kalshi_combos.jsonl"

SEED = 6172026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_SEL_N = 10
NOV_EXCL_ET = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": [2023], "test": 2024},
    {"name": "F2", "train": [2023, 2024], "test": 2025},
]
PRIMARY_FAMILIES = ["fav_cover_dog_wr_over", "fav_cover_fav_rb_over", "dog_ml_dog_rb_over"]
ALL_FAMILIES = [
    "fav_cover_dog_wr_over", "fav_cover_dog_wr1_over", "fav_cover_dog_wr_rec_over",
    "fav_cover_fav_rb_over", "fav_ml_fav_rb_over", "dog_ml_dog_rb_over",
    "dog_ml_dog_wr_over",
]
VARIANTS = ["COP_GAUSS", "COP_T", "RES_CORE", "RES_CREATIVE", "RES_FULL"]
CORE_FEATS = ["coach_trail_pass_slope_prior", "rb_bellcow_snap_share", "opp_pass_funnel_prior"]
CREATIVE_FEATS = [
    "team_trail10_nohuddle_spike_prior", "wr_slot_garbage_tgt_delta_prior",
    "rb_clockkill_cannibal_prior", "pl_garbage_tgt_share_prior",
    "pl_garbage2h_tgt_share_prior",
]
ALIAS = {"JAC": "JAX", "WSH": "WAS", "ARZ": "ARI", "LAR": "LA"}
LOG = []


def log(msg):
    m = f"[{STUDY} {time.time()-T0:6.1f}s] {msg}"
    print(m, flush=True)
    LOG.append(m)


def tns(s):
    return s.replace(ALIAS)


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
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)],
                           cwd=str(ROOT), capture_output=True, text=True)
        return r.returncode == 0
    except Exception:
        return False


def safe_path(path):
    if protected_target(path):
        p = path.with_name(path.stem + "_v2" + path.suffix)
        log(f"target {path.name} git-tracked; writing {p.name}")
        return p
    return path


OUT_JSON = safe_path(OUT_JSON)
OUT_MD = safe_path(OUT_MD)
OUT_PREDS = safe_path(OUT_PREDS)


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------
def ceil_fee_1c(ask, rate=TAKER):
    a = np.clip(np.asarray(ask, float), 0.0, 1.0)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-5, 1.0 - 1e-5)
    return np.log(p / (1.0 - p))


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(p.shape, np.nan)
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
    if len(sums) == 0 or cnts.sum() <= 0:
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


def boot_ratio(num_rows, den_rows, clusters, B=B_BOOT, seed=SEED, thresh=0.0):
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
    p_le = float((np.sum(draws <= thresh) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le


def cluster_boot_phi(a_vals, b_vals, clusters, B=1000, seed=SEED):
    a = np.asarray(a_vals, float)
    b = np.asarray(b_vals, float)
    ok = np.isfinite(a) & np.isfinite(b)
    a, b = a[ok], b[ok]
    cl = np.asarray(clusters, dtype=object)[ok]
    if len(a) == 0:
        return None, [None, None], 1.0
    codes, uniq = pd.factorize(pd.Series(list(cl)).astype(str), sort=False)
    C = len(uniq)
    n = np.bincount(codes, minlength=C).astype(float)
    sa = np.bincount(codes, weights=a, minlength=C)
    sb = np.bincount(codes, weights=b, minlength=C)
    sab = np.bincount(codes, weights=a * b, minlength=C)

    def phi_from(sa_, sb_, sab_, n_):
        N = float(np.sum(n_))
        if N <= 0:
            return np.nan
        pA = float(np.sum(sa_)) / N
        pB = float(np.sum(sb_)) / N
        pAB = float(np.sum(sab_)) / N
        den = math.sqrt(max(pA * (1 - pA) * pB * (1 - pB), 1e-18))
        return (pAB - pA * pB) / den

    point = float(phi_from(sa, sb, sab, n))
    if C < 2:
        return point, [None, None], 1.0
    rng = np.random.default_rng(int(seed))
    idx = rng.integers(0, C, size=(B, C))
    pA = sa[idx].sum(1) / n[idx].sum(1)
    pB = sb[idx].sum(1) / n[idx].sum(1)
    pAB = sab[idx].sum(1) / n[idx].sum(1)
    den = np.sqrt(np.maximum(pA * (1 - pA) * pB * (1 - pB), 1e-18))
    draws = (pAB - pA * pB) / den
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0


def american_to_dec(o):
    o = pd.to_numeric(o, errors="coerce")
    out = np.where(o > 0, 1.0 + o / 100.0, np.where(o < 0, 1.0 + 100.0 / o.abs(), np.nan))
    return out


def prior_by_key(df, key, val, out, fallback, w=3.0, date_col="gameday", id_col="game_id"):
    d = df.copy()
    d["_dt"] = pd.to_datetime(d[date_col], errors="coerce")
    d = d.sort_values(["_dt", id_col]).reset_index(drop=True)
    v = pd.to_numeric(d[val], errors="coerce")
    d["_v"] = v.fillna(0.0).to_numpy()
    d["_n"] = v.notna().astype(float).to_numpy()
    g = d.groupby(key, sort=False)
    d["_cv"] = g["_v"].cumsum() - d["_v"]
    d["_cn"] = g["_n"].cumsum() - d["_n"]
    d[out] = (d["_cv"] + w * float(fallback)) / (d["_cn"] + w)
    return d.drop(columns=["_dt", "_v", "_n", "_cv", "_cn"])


# ---------------------------------------------------------------------------
# 1. Schedule, game outcomes, real-vig game probabilities
# ---------------------------------------------------------------------------
GCOLS = ["game_id", "season", "game_type", "week", "gameday", "home_team", "away_team",
         "home_score", "away_score", "home_moneyline", "away_moneyline", "spread_line",
         "home_spread_odds", "away_spread_odds", "total_line", "roof", "wind", "temp",
         "home_coach", "away_coach", "div_game"]
gm = pd.read_csv(NFL_GAMES, low_memory=False, usecols=GCOLS)
gm = gm[(gm["game_type"] == "REG") & gm["season"].between(2023, 2026)].copy()
for c in ["home_team", "away_team"]:
    gm[c] = tns(gm[c].astype(str))
gm["gameday"] = pd.to_datetime(gm["gameday"], errors="coerce")
for c in ["home_score", "away_score", "home_moneyline", "away_moneyline", "spread_line",
          "home_spread_odds", "away_spread_odds", "total_line", "wind", "temp", "div_game"]:
    gm[c] = pd.to_numeric(gm[c], errors="coerce")
gm = gm.dropna(subset=["gameday"]).copy()
gm["abs_spread"] = gm["spread_line"].abs()
gm["home_score"] = gm["home_score"].fillna(0)
gm["away_score"] = gm["away_score"].fillna(0)

# two-way devig helpers (home/away)
h_dec_ml = american_to_dec(gm["home_moneyline"])
a_dec_ml = american_to_dec(gm["away_moneyline"])
imp_h_ml, imp_a_ml = 1.0 / h_dec_ml, 1.0 / a_dec_ml
tot_ml = imp_h_ml + imp_a_ml
gm["fair_home_ml"] = np.where(tot_ml > 0, imp_h_ml / tot_ml, np.nan)
gm["fair_away_ml"] = np.where(tot_ml > 0, imp_a_ml / tot_ml, np.nan)
gm["ask_home_ml"] = np.where(h_dec_ml > 1, imp_h_ml, np.nan)
gm["ask_away_ml"] = np.where(a_dec_ml > 1, imp_a_ml, np.nan)

h_dec_sp = american_to_dec(gm["home_spread_odds"])
a_dec_sp = american_to_dec(gm["away_spread_odds"])
imp_h_sp, imp_a_sp = 1.0 / h_dec_sp, 1.0 / a_dec_sp
tot_sp = imp_h_sp + imp_a_sp
gm["fair_home_cover"] = np.where(tot_sp > 0, imp_h_sp / tot_sp, np.nan)
gm["fair_away_cover"] = np.where(tot_sp > 0, imp_a_sp / tot_sp, np.nan)
gm["ask_home_cover"] = np.where(h_dec_sp > 1, imp_h_sp, np.nan)
gm["ask_away_cover"] = np.where(a_dec_sp > 1, imp_a_sp, np.nan)

# spread_line positive = home team favored (expected home margin)
gm["home_is_fav"] = gm["spread_line"] > 0
gm["away_is_fav"] = gm["spread_line"] < 0
gm["favorite"] = np.where(gm["home_is_fav"], gm["home_team"],
                          np.where(gm["away_is_fav"], gm["away_team"], ""))
gm["underdog"] = np.where(gm["home_is_fav"], gm["away_team"],
                          np.where(gm["away_is_fav"], gm["home_team"], ""))
gm["fav_score"] = np.where(gm["home_is_fav"], gm["home_score"], gm["away_score"])
gm["dog_score"] = np.where(gm["home_is_fav"], gm["away_score"], gm["home_score"])
margin = gm["fav_score"] - gm["dog_score"]
gm["out_fav_cover"] = np.where(margin > gm["abs_spread"], 1.0,
                               np.where(margin < gm["abs_spread"], 0.0, np.nan))
gm["out_fav_ml"] = np.where(margin > 0, 1.0, np.where(margin < 0, 0.0, np.nan))
gm["out_dog_ml"] = np.where(margin < 0, 1.0, np.where(margin > 0, 0.0, np.nan))
# favorite/underdog side probabilities
gm["fair_fav_cover"] = np.where(gm["home_is_fav"], gm["fair_home_cover"], gm["fair_away_cover"])
gm["ask_fav_cover"] = np.where(gm["home_is_fav"], gm["ask_home_cover"], gm["ask_away_cover"])
gm["fair_dog_cover"] = np.where(gm["home_is_fav"], gm["fair_away_cover"], gm["fair_home_cover"])
gm["ask_dog_cover"] = np.where(gm["home_is_fav"], gm["ask_away_cover"], gm["ask_home_cover"])
gm["fair_fav_ml"] = np.where(gm["home_is_fav"], gm["fair_home_ml"], gm["fair_away_ml"])
gm["ask_fav_ml"] = np.where(gm["home_is_fav"], gm["ask_home_ml"], gm["ask_away_ml"])
gm["fair_dog_ml"] = np.where(gm["home_is_fav"], gm["fair_away_ml"], gm["fair_home_ml"])
gm["ask_dog_ml"] = np.where(gm["home_is_fav"], gm["ask_away_ml"], gm["ask_home_ml"])
gm["dome_flag"] = gm["roof"].astype(str).str.lower().isin(["dome", "closed"]).astype(float)
gm["bad_weather"] = ((gm["wind"].fillna(0) >= 15) | (gm["temp"].fillna(99) <= 32)).astype(float)
game_tbl = gm[[
    "game_id", "season", "week", "gameday", "home_team", "away_team", "home_score", "away_score",
    "spread_line", "abs_spread", "favorite", "underdog", "home_is_fav", "away_is_fav",
    "fair_fav_cover", "ask_fav_cover", "fair_dog_cover", "ask_dog_cover",
    "fair_fav_ml", "ask_fav_ml", "fair_dog_ml", "ask_dog_ml",
    "out_fav_cover", "out_fav_ml", "out_dog_ml", "roof", "wind", "temp",
    "dome_flag", "bad_weather",
]].copy()
game_tbl["date_et"] = game_tbl["gameday"].dt.strftime("%Y-%m-%d")
game_tbl = game_tbl[~game_tbl["date_et"].isin(NOV_EXCL_ET)].copy()

# team-game schedule rows
home_rows = gm.assign(team=gm["home_team"], opponent=gm["away_team"], home_flag=1.0,
                      team_score=gm["home_score"], opp_score=gm["away_score"],
                      coach=gm["home_coach"], team_margin_line=gm["spread_line"])
away_rows = gm.assign(team=gm["away_team"], opponent=gm["home_team"], home_flag=0.0,
                      team_score=gm["away_score"], opp_score=gm["home_score"],
                      coach=gm["away_coach"], team_margin_line=-gm["spread_line"])
team_sched = pd.concat([home_rows, away_rows], ignore_index=True)
team_sched = team_sched[[
    "game_id", "season", "week", "gameday", "team", "opponent", "home_flag", "team_score",
    "opp_score", "coach", "team_margin_line", "roof", "wind", "temp", "spread_line",
    "abs_spread",
]].copy()
team_sched["team"] = tns(team_sched["team"].astype(str))
team_sched["opponent"] = tns(team_sched["opponent"].astype(str))
team_sched["team_is_fav"] = team_sched["team_margin_line"] > 0
team_sched["team_is_dog"] = team_sched["team_margin_line"] < 0
log(f"schedule REG 2023-2026 games={len(gm)} team-games={len(team_sched)} "
    f"scored={int((gm['home_score']+gm['away_score']>0).sum())}")

# ---------------------------------------------------------------------------
# 2. Historical real-vig prop panel
# ---------------------------------------------------------------------------
con = duckdb.connect()
prop = con.execute(f"""
SELECT gid, market, player, pid, date, actual, y, line, market_p, over_decimal,
       modal, modal_line, nfl_season, team, opponent, position,
       target_share_ewm5, carries_ewm5, snap_pct_ewm5
FROM read_parquet('{CLEAN}')
WHERE source='book_2023_2025'
  AND market IN ('player_reception_yds','player_receptions','player_rush_yds')
  AND modal AND line = modal_line
  AND y IS NOT NULL
  AND market_p > 0.001 AND market_p < 0.999
  AND over_decimal > 1
""").df()
prop["ask"] = 1.0 / pd.to_numeric(prop["over_decimal"], errors="coerce")
prop["market_p"] = pd.to_numeric(prop["market_p"], errors="coerce")
prop["line"] = pd.to_numeric(prop["line"], errors="coerce")
prop["y"] = pd.to_numeric(prop["y"], errors="coerce")
prop["vig"] = prop["ask"] - prop["market_p"]
n_raw = len(prop)
prop = prop[prop["y"].notna() & prop["ask"].between(1e-4, 1 - 1e-4) &
            prop["market_p"].between(1e-4, 1 - 1e-4) &
            prop["vig"].between(-1e-6, SPREAD_MAX) & prop["line"].notna()].copy()
prop["team"] = tns(prop["team"].astype(str))
prop["opponent"] = tns(prop["opponent"].astype(str))
prop["pid"] = prop["pid"].astype(str)
prop["position"] = prop["position"].astype(str).str.upper()
prop["gid"] = prop["gid"].astype(str)
prop["date_clean"] = pd.to_datetime(prop["date"], errors="coerce").dt.strftime("%Y-%m-%d")
log(f"prop panel raw={n_raw} valid_main_realvig={len(prop)} "
    f"by_market={prop['market'].value_counts().to_dict()} "
    f"by_season={prop.groupby('nfl_season').size().to_dict()}")

# causal role flags (WR1 / RB1 by prior EWM usage within team-game)
prop["_wr_rank_val"] = pd.to_numeric(prop["target_share_ewm5"], errors="coerce").fillna(-1.0)
prop["_rb_rank_val"] = pd.to_numeric(prop["carries_ewm5"], errors="coerce").fillna(-1.0)
wr_mask = (prop["position"] == "WR") & prop["market"].isin(["player_reception_yds", "player_receptions"])
prop["wr1"] = False
if wr_mask.any():
    tmp = prop.loc[wr_mask, ["gid", "team", "_wr_rank_val", "pid"]].copy()
    tmp = tmp.sort_values(["gid", "team", "_wr_rank_val", "pid"], ascending=[True, True, False, True])
    top = tmp.groupby(["gid", "team"]).head(1)[["gid", "team", "pid"]]
    top["_is_wr1"] = True
    prop = prop.merge(top, on=["gid", "team", "pid"], how="left")
    prop["wr1"] = prop["_is_wr1"].fillna(False)
    prop = prop.drop(columns=["_is_wr1"])
rb_mask = (prop["position"] == "RB") & (prop["market"] == "player_rush_yds")
prop["rb1"] = False
if rb_mask.any():
    tmp = prop.loc[rb_mask, ["gid", "team", "_rb_rank_val", "snap_pct_ewm5", "pid"]].copy()
    tmp["snap_pct_ewm5"] = pd.to_numeric(tmp["snap_pct_ewm5"], errors="coerce").fillna(-1.0)
    tmp = tmp.sort_values(["gid", "team", "_rb_rank_val", "snap_pct_ewm5", "pid"],
                          ascending=[True, True, False, False, True])
    top = tmp.groupby(["gid", "team"]).head(1)[["gid", "team", "pid"]]
    top["_is_rb1"] = True
    prop = prop.merge(top, on=["gid", "team", "pid"], how="left")
    prop["rb1"] = prop["_is_rb1"].fillna(False)
    prop = prop.drop(columns=["_is_rb1"])
log(f"roles: WR rows={int(wr_mask.sum())} WR1={int(prop['wr1'].sum())} "
    f"RB rush rows={int(rb_mask.sum())} RB1={int(prop['rb1'].sum())}")

# ---------------------------------------------------------------------------
# 3. PBP 2023-2026: team/player causal features
# ---------------------------------------------------------------------------
pbp_cols = ["season", "season_type", "week", "game_id", "game_date", "play_id", "posteam",
            "defteam", "home_team", "away_team", "qtr", "play_type", "pass", "rush",
            "pass_attempt", "rush_attempt", "qb_kneel", "qb_spike", "complete_pass",
            "passing_yards", "receiving_yards", "rushing_yards", "passer_player_id",
            "receiver_player_id", "rusher_player_id", "posteam_score", "defteam_score",
            "score_differential", "shotgun", "no_huddle", "total_home_score", "total_away_score"]
pbp_parts = []
for y in range(2023, 2027):
    p = RAW / f"play_by_play_{y}.csv.gz"
    if not p.exists():
        continue
    cols = [c for c in pbp_cols if c in pd.read_csv(p, nrows=0).columns]
    d = pd.read_csv(p, low_memory=False, usecols=cols)
    d = d[d["season_type"] == "REG"].copy()
    pbp_parts.append(d)
pbp = pd.concat(pbp_parts, ignore_index=True)
for c in ["posteam", "defteam", "home_team", "away_team"]:
    pbp[c] = tns(pbp[c].astype(str))
for c in ["season", "week", "qtr", "pass", "rush", "pass_attempt", "rush_attempt", "qb_kneel",
          "qb_spike", "complete_pass", "passing_yards", "receiving_yards", "rushing_yards",
          "posteam_score", "defteam_score", "score_differential", "shotgun", "no_huddle",
          "total_home_score", "total_away_score"]:
    if c in pbp.columns:
        pbp[c] = pd.to_numeric(pbp[c], errors="coerce")
pbp["diff"] = (pbp.get("posteam_score", pd.Series(0, index=pbp.index)).fillna(0)
               - pbp.get("defteam_score", pd.Series(0, index=pbp.index)).fillna(0))
pbp["valid"] = (pbp["play_type"].isin(["pass", "run"]) & (pbp["qb_kneel"].fillna(0) <= 0) &
                (pbp["qb_spike"].fillna(0) <= 0) & pbp["qtr"].between(1, 4))
pbp["half"] = np.where(pbp["qtr"] <= 2, 1, 2)
pbp["is_pass"] = (pbp["pass"].fillna(0) > 0).astype(float)
pbp["is_rush"] = (pbp["rush"].fillna(0) > 0).astype(float)
pbu = pbp[pbp["valid"]].copy()
pbu["trailing"] = pbu["diff"] <= -7
pbu["leading"] = pbu["diff"] >= 7
pbu["neutral"] = pbu["diff"].abs() <= 7
pbu["i_pass"] = pbu["is_pass"]
pbu["i_pass_neutral"] = pbu["is_pass"] * pbu["neutral"].astype(float)
pbu["i_neutral"] = pbu["neutral"].astype(float)
pbu["i_pass_trail"] = pbu["is_pass"] * pbu["trailing"].astype(float)
pbu["i_trail"] = pbu["trailing"].astype(float)
pbu["i_nh"] = pbu["no_huddle"].fillna(0).astype(float)
pbu["i_nh_trail2h"] = pbu["i_nh"] * (pbu["trailing"] & (pbu["half"] == 2)).astype(float)
pbu["i_trail2h"] = (pbu["trailing"] & (pbu["half"] == 2)).astype(float)
pbu["i_nh_neutral"] = pbu["i_nh"] * pbu["neutral"].astype(float)
pbu["i_shot"] = pbu["shotgun"].fillna(0).astype(float)
log(f"PBP REG seasons={sorted(pbp['season'].unique().tolist())} games={pbp['game_id'].nunique()} "
    f"valid_plays={len(pbu)} no_huddle_plays={int(pbu['i_nh'].sum())}")

# team-game PBP stats
tg_stat = pbu.groupby(["game_id", "posteam"], as_index=False).agg(
    n=("play_id", "size"),
    n_pass=("i_pass", "sum"),
    n_pass_neutral=("i_pass_neutral", "sum"),
    n_neutral=("i_neutral", "sum"),
    n_pass_trail=("i_pass_trail", "sum"),
    n_trail=("i_trail", "sum"),
    n_nh_trail2h=("i_nh_trail2h", "sum"),
    n_trail2h=("i_trail2h", "sum"),
    n_nh_neutral=("i_nh_neutral", "sum"),
)
tg_stat["pass_rate_neutral"] = tg_stat["n_pass_neutral"] / tg_stat["n_neutral"].replace(0, np.nan)
tg_stat["pass_rate_trailing"] = tg_stat["n_pass_trail"] / tg_stat["n_trail"].replace(0, np.nan)
tg_stat["coach_slope_raw"] = tg_stat["pass_rate_trailing"] - tg_stat["pass_rate_neutral"]
tg_stat["nohuddle_2h_trail"] = tg_stat["n_nh_trail2h"] / tg_stat["n_trail2h"].replace(0, np.nan)
tg_stat["nohuddle_neutral"] = tg_stat["n_nh_neutral"] / tg_stat["n_neutral"].replace(0, np.nan)
tg_stat["nohuddle_spike_raw"] = tg_stat["nohuddle_2h_trail"] - tg_stat["nohuddle_neutral"]
tg_stat = tg_stat.rename(columns={"posteam": "team"})

# defense pass funnel
def_stat = pbu.groupby(["game_id", "defteam"], as_index=False).agg(
    d_n=("play_id", "size"), d_pass=("i_pass", "sum"))
def_stat["def_funnel_raw"] = def_stat["d_pass"] / def_stat["d_n"].replace(0, np.nan)
def_stat = def_stat.rename(columns={"defteam": "team"})

team_rows = team_sched.merge(tg_stat, on=["game_id", "team"], how="left")
team_rows = team_rows.merge(def_stat[["game_id", "team", "def_funnel_raw"]],
                            on=["game_id", "team"], how="left")
team_rows = prior_by_key(team_rows, "coach", "coach_slope_raw",
                         "coach_trail_pass_slope_prior", fallback=0.03, w=5.0)
team_rows = prior_by_key(team_rows, "team", "nohuddle_spike_raw",
                         "team_trail10_nohuddle_spike_prior", fallback=0.03, w=5.0)
team_rows = prior_by_key(team_rows, "team", "def_funnel_raw",
                         "def_pass_funnel_prior", fallback=0.55, w=5.0)
opp_funnel = team_rows[["game_id", "team", "def_pass_funnel_prior"]].rename(
    columns={"team": "opponent", "def_pass_funnel_prior": "opp_pass_funnel_prior"})
team_rows = team_rows.merge(opp_funnel, on=["game_id", "opponent"], how="left")
for c, fb in [("coach_trail_pass_slope_prior", 0.03),
              ("team_trail10_nohuddle_spike_prior", 0.03),
              ("opp_pass_funnel_prior", 0.55)]:
    team_rows[c] = pd.to_numeric(team_rows[c], errors="coerce").fillna(fb)

# player pass targets / rush carries in script states
pa = pbu[(pbu["pass_attempt"].fillna(0) > 0) & pbu["receiver_player_id"].notna()].copy()
pa["pid"] = pa["receiver_player_id"].astype(str)
pa["i_total"] = 1.0
pa["i_trail"] = pa["trailing"].astype(float)
pa["i_trail2h"] = (pa["trailing"] & (pa["half"] == 2)).astype(float)
pa["i_trail2h_shot"] = pa["i_trail2h"] * pa["i_shot"]
pa["i_trail2h_nonshot"] = pa["i_trail2h"] * (1.0 - pa["i_shot"])
tp = pa.groupby(["game_id", "posteam"], as_index=False).agg(
    t_total=("i_total", "sum"), t_trail=("i_trail", "sum"), t_trail2h=("i_trail2h", "sum"),
    t_trail2h_shot=("i_trail2h_shot", "sum"), t_trail2h_nonshot=("i_trail2h_nonshot", "sum"))
pp = pa.groupby(["game_id", "posteam", "pid"], as_index=False).agg(
    p_total=("i_total", "sum"), p_trail=("i_trail", "sum"), p_trail2h=("i_trail2h", "sum"),
    p_trail2h_shot=("i_trail2h_shot", "sum"), p_trail2h_nonshot=("i_trail2h_nonshot", "sum"))
pp = pp.merge(tp, on=["game_id", "posteam"], how="left")
pp["share_total"] = pp["p_total"] / pp["t_total"].replace(0, np.nan)
pp["share_trail"] = pp["p_trail"] / pp["t_trail"].replace(0, np.nan)
pp["share_trail2h"] = pp["p_trail2h"] / pp["t_trail2h"].replace(0, np.nan)
pp["share_trail2h_shot"] = pp["p_trail2h_shot"] / pp["t_trail2h_shot"].replace(0, np.nan)
pp["share_trail2h_nonshot"] = pp["p_trail2h_nonshot"] / pp["t_trail2h_nonshot"].replace(0, np.nan)

ru = pbu[(pbu["rush_attempt"].fillna(0) > 0) & pbu["rusher_player_id"].notna()].copy()
ru["pid"] = ru["rusher_player_id"].astype(str)
ru["i_total"] = 1.0
ru["i_2h"] = (ru["half"] == 2).astype(float)
ru["i_lead"] = ru["leading"].astype(float)
ru["i_lead2h"] = (ru["leading"] & (ru["half"] == 2)).astype(float)
tr = ru.groupby(["game_id", "posteam"], as_index=False).agg(
    r_total=("i_total", "sum"), r_2h=("i_2h", "sum"), r_lead=("i_lead", "sum"),
    r_lead2h=("i_lead2h", "sum"))
pr = ru.groupby(["game_id", "posteam", "pid"], as_index=False).agg(
    c_total=("i_total", "sum"), c_2h=("i_2h", "sum"), c_lead=("i_lead", "sum"),
    c_lead2h=("i_lead2h", "sum"))
pr = pr.merge(tr, on=["game_id", "posteam"], how="left")
pr["share_c_total"] = pr["c_total"] / pr["r_total"].replace(0, np.nan)
pr["share_c_2h"] = pr["c_2h"] / pr["r_2h"].replace(0, np.nan)
pr["share_c_lead2h"] = pr["c_lead2h"] / pr["r_lead2h"].replace(0, np.nan)
pr["share_c_lead"] = pr["c_lead"] / pr["r_lead"].replace(0, np.nan)

pstat = pp.merge(pr, on=["game_id", "posteam", "pid"], how="outer")
pstat = pstat.rename(columns={"posteam": "team"})
count_cols = [c for c in ["p_total", "p_trail", "p_trail2h", "p_trail2h_shot", "p_trail2h_nonshot",
                          "c_total", "c_2h", "c_lead", "c_lead2h"] if c in pstat.columns]
for c in count_cols:
    pstat[c] = pd.to_numeric(pstat[c], errors="coerce").fillna(0.0)
gday_map = gm[["game_id", "gameday"]].drop_duplicates("game_id")
pstat = pstat.merge(gday_map, on="game_id", how="left")
pstat = pstat[pstat["gameday"].notna()].copy()
for src, dst, fb in [
    ("share_total", "pl_overall_tgt_share_prior", 0.10),
    ("share_trail", "pl_garbage_tgt_share_prior", 0.10),
    ("share_trail2h", "pl_garbage2h_tgt_share_prior", 0.10),
    ("share_trail2h_shot", "pl_slot_garbage_tgt_share_prior", 0.05),
    ("share_trail2h_nonshot", "pl_boundary_garbage_tgt_share_prior", 0.05),
    ("share_c_2h", "pl_2h_carry_share_prior", 0.20),
    ("share_c_lead2h", "pl_lead2h_carry_share_prior", 0.25),
    ("share_c_lead", "pl_lead_carry_share_prior", 0.25),
]:
    pstat = prior_by_key(pstat, "pid", src, dst, fallback=fb, w=3.0)
pstat["wr_slot_garbage_tgt_delta_prior"] = (
    pstat["pl_slot_garbage_tgt_share_prior"] - pstat["pl_boundary_garbage_tgt_share_prior"])
pstat["rb_clockkill_cannibal_prior"] = (
    pstat["pl_lead2h_carry_share_prior"] - pstat["pl_2h_carry_share_prior"])
player_feat = pstat[[
    "game_id", "pid", "pl_garbage_tgt_share_prior", "pl_garbage2h_tgt_share_prior",
    "wr_slot_garbage_tgt_delta_prior", "rb_clockkill_cannibal_prior",
]].drop_duplicates(["game_id", "pid"]).copy()
log(f"player PBP feature rows={len(player_feat)} pids={player_feat['pid'].nunique()}")

# snap share from participation (2023-2025) -> RB bellcow snap share prior
snap_parts = []
for y in (2023, 2024, 2025):
    p = RAW / f"pbp_participation_{y}.parquet"
    if not p.exists():
        continue
    q = f"""
    WITH exp AS (
      SELECT nflverse_game_id AS game_id, possession_team AS team,
             trim(unnest(string_split(offense_players, ';'))) AS pid
      FROM read_parquet('{p}')
      WHERE possession_team IS NOT NULL AND offense_players IS NOT NULL
    ), agg AS (
      SELECT game_id, team, pid, count(*) AS snaps
      FROM exp GROUP BY game_id, team, pid
    )
    SELECT game_id, team, pid, snaps,
           sum(snaps) OVER (PARTITION BY game_id, team) AS team_snaps
    FROM agg
    """
    try:
        d = con.execute(q).df()
        snap_parts.append(d)
    except Exception as e:
        log(f"participation {y} skipped: {type(e).__name__}: {e}")
if snap_parts:
    snaps = pd.concat(snap_parts, ignore_index=True)
    snaps["snap_share"] = snaps["snaps"] / snaps["team_snaps"].replace(0, np.nan)
    snaps = snaps.rename(columns={"game_id": "game_id"})
    snaps = snaps.merge(gday_map, on="game_id", how="left")
    snaps = snaps[snaps["gameday"].notna()].copy()
    snaps = prior_by_key(snaps, "pid", "snap_share", "pl_snap_share_prior", fallback=0.55, w=3.0)
    snap_feat = snaps[["game_id", "pid", "pl_snap_share_prior"]].drop_duplicates(["game_id", "pid"])
else:
    snap_feat = pd.DataFrame(columns=["game_id", "pid", "pl_snap_share_prior"])
log(f"snap share rows={len(snap_feat)}")

# defensively fill priors
for c, fb in [("pl_garbage_tgt_share_prior", 0.10), ("pl_garbage2h_tgt_share_prior", 0.10),
              ("wr_slot_garbage_tgt_delta_prior", 0.0), ("rb_clockkill_cannibal_prior", 0.0),
              ("pl_snap_share_prior", 0.55)]:
    if c in player_feat.columns:
        player_feat[c] = pd.to_numeric(player_feat[c], errors="coerce").fillna(fb)
    else:
        player_feat[c] = fb

# ---------------------------------------------------------------------------
# 4. Build pair panel
# ---------------------------------------------------------------------------
panel0 = prop.merge(game_tbl, left_on="gid", right_on="game_id", how="left", suffixes=("", "_g"))
missing_g = int(panel0["game_id"].isna().sum())
panel0 = panel0[panel0["game_id"].notna()].copy()
# ET guard: schedule gameday (ET slate date) vs clean date
panel0["date_et"] = panel0["date_et"].astype(str)
date_mismatch = int((panel0["date_clean"].astype(str) != panel0["date_et"].astype(str)).sum()) if "date_clean" in panel0.columns else 0
panel0 = panel0[~panel0["date_et"].isin(NOV_EXCL_ET)].copy()
panel0["fair_b"] = panel0["market_p"].astype(float)
panel0["ask_b"] = panel0["ask"].astype(float)
panel0["is_fav"] = panel0["team"] == panel0["favorite"]
panel0["is_dog"] = panel0["team"] == panel0["underdog"]
panel0["spread_bucket"] = np.where(panel0["abs_spread"] < 3.5, "<3.5",
                                   np.where(panel0["abs_spread"] <= 7.0, "3.5-7", ">7"))
panel0["season"] = panel0["nfl_season"].astype(int)

# define pair rows
def make_family(df, name, mask, fair_a_col, ask_a_col, out_col):
    d = df[mask].copy()
    d["family"] = name
    d["fair_a"] = pd.to_numeric(d[fair_a_col], errors="coerce")
    d["ask_a"] = pd.to_numeric(d[ask_a_col], errors="coerce")
    d["A_out"] = pd.to_numeric(d[out_col], errors="coerce")
    d = d[d["fair_a"].between(1e-4, 1 - 1e-4) & d["ask_a"].between(1e-4, 1 - 1e-4) &
          d["A_out"].notna() & d["y"].notna()].copy()
    d["y_pair"] = d["A_out"] * d["y"]
    return d[[
        "gid", "season", "date_et", "family", "team", "opponent", "pid", "player", "position",
        "market", "line", "actual", "A_out", "y", "y_pair", "fair_a", "ask_a", "fair_b", "ask_b",
        "abs_spread", "spread_bucket", "dome_flag", "bad_weather", "roof", "wind", "temp",
        "wr1", "rb1",
    ]]

fam_dfs = []
base_wr = panel0["position"].eq("WR") & panel0["market"].eq("player_reception_yds")
fam_dfs.append(make_family(panel0, "fav_cover_dog_wr_over",
                           panel0["is_dog"] & base_wr,
                           "fair_fav_cover", "ask_fav_cover", "out_fav_cover"))
fam_dfs.append(make_family(panel0, "fav_cover_dog_wr1_over",
                           panel0["is_dog"] & base_wr & panel0["wr1"],
                           "fair_fav_cover", "ask_fav_cover", "out_fav_cover"))
fam_dfs.append(make_family(panel0, "fav_cover_dog_wr_rec_over",
                           panel0["is_dog"] & panel0["position"].eq("WR") &
                           panel0["market"].eq("player_receptions"),
                           "fair_fav_cover", "ask_fav_cover", "out_fav_cover"))
base_rb = panel0["position"].eq("RB") & panel0["market"].eq("player_rush_yds") & panel0["rb1"]
fam_dfs.append(make_family(panel0, "fav_cover_fav_rb_over",
                           panel0["is_fav"] & base_rb,
                           "fair_fav_cover", "ask_fav_cover", "out_fav_cover"))
fam_dfs.append(make_family(panel0, "fav_ml_fav_rb_over",
                           panel0["is_fav"] & base_rb,
                           "fair_fav_ml", "ask_fav_ml", "out_fav_ml"))
fam_dfs.append(make_family(panel0, "dog_ml_dog_rb_over",
                           panel0["is_dog"] & base_rb,
                           "fair_dog_ml", "ask_dog_ml", "out_dog_ml"))
fam_dfs.append(make_family(panel0, "dog_ml_dog_wr_over",
                           panel0["is_dog"] & base_wr,
                           "fair_dog_ml", "ask_dog_ml", "out_dog_ml"))
panel = pd.concat(fam_dfs, ignore_index=True)
panel["p_B1"] = panel["fair_a"].astype(float) * panel["fair_b"].astype(float)

# merge causal features (team + opponent + player)
team_feat = team_rows[[
    "game_id", "team", "coach_trail_pass_slope_prior",
    "team_trail10_nohuddle_spike_prior", "opp_pass_funnel_prior",
    "team_is_fav", "team_is_dog", "team_margin_line",
]].drop_duplicates(["game_id", "team"]).rename(columns={"game_id": "gid"}).copy()
player_feat_j = player_feat.rename(columns={"game_id": "gid"})
snap_feat_j = snap_feat.rename(columns={"game_id": "gid"})
panel = panel.merge(team_feat, on=["gid", "team"], how="left")
panel = panel.merge(player_feat_j, on=["gid", "pid"], how="left", suffixes=("", "_pf"))
panel = panel.merge(snap_feat_j, on=["gid", "pid"], how="left", suffixes=("", "_sf"))
panel["rb_bellcow_snap_share"] = pd.to_numeric(panel["pl_snap_share_prior"], errors="coerce")
for c, fb in [("coach_trail_pass_slope_prior", 0.03),
              ("team_trail10_nohuddle_spike_prior", 0.03),
              ("opp_pass_funnel_prior", 0.55),
              ("rb_bellcow_snap_share", 0.55),
              ("wr_slot_garbage_tgt_delta_prior", 0.0),
              ("rb_clockkill_cannibal_prior", 0.0),
              ("pl_garbage_tgt_share_prior", 0.10),
              ("pl_garbage2h_tgt_share_prior", 0.10)]:
    panel[c] = pd.to_numeric(panel[c], errors="coerce").fillna(fb)

# family dummies for residual models
for fam in ALL_FAMILIES:
    panel[f"fam_{fam}"] = (panel["family"] == fam).astype(float)
FAM_DUMMIES = [f"fam_{f}" for f in ALL_FAMILIES]
feature_cov = {}
for c in CORE_FEATS + CREATIVE_FEATS:
    feature_cov[c] = {str(s): float(panel.loc[panel["season"] == s, c].notna().mean())
                      for s in (2023, 2024, 2025)}
panel_summary = {
    "rows_total": int(len(panel)),
    "rows_by_family": panel["family"].value_counts().to_dict(),
    "rows_by_season": panel.groupby("season").size().to_dict(),
    "games": int(panel["gid"].nunique()),
    "dates_et": int(panel["date_et"].nunique()),
    "missing_game_join": missing_g,
    "clean_date_et_mismatch": date_mismatch,
    "mean_fair_a": float(panel["fair_a"].mean()),
    "mean_fair_b": float(panel["fair_b"].mean()),
    "mean_B1": float(panel["p_B1"].mean()),
    "mean_ask_b": float(panel["ask_b"].mean()),
    "mean_vig_b": float((panel["ask_b"] - panel["fair_b"]).mean()),
    "translated_main_fair_used": 0,
}
log(f"pair panel rows={len(panel)} families={panel_summary['rows_by_family']} "
    f"seasons={panel_summary['rows_by_season']} games={panel_summary['games']} "
    f"dates={panel_summary['dates_et']}")

# ---------------------------------------------------------------------------
# 5. RFQ empirical cut audit + F3 audit + maker diagnostic
# ---------------------------------------------------------------------------
def audit_rfq():
    rows = []
    n_lines = 0
    n_legs_files = 0
    with open(COMBOS_JL, "r", encoding="utf-8") as fh:
        for line in fh:
            n_lines += 1
            try:
                d = json.loads(line)
            except Exception:
                continue
            lf = d.get("legs_file")
            if not lf or not os.path.exists(ROOT / lf):
                continue
            n_legs_files += 1
            try:
                j = json.load(open(ROOT / lf, "r", encoding="utf-8"))
            except Exception:
                continue
            legs = j.get("legs") if isinstance(j, dict) else j
            if not isinstance(legs, list) or len(legs) < 2:
                continue
            is_nfl = any(str(l.get("series", "")).upper().startswith("KXNFL")
                         or str(l.get("sport", "")).lower() == "nfl" for l in legs)
            if not is_nfl:
                continue
            prices = []
            for l in legs:
                p = l.get("yes_ask")
                if p is None:
                    p = l.get("price")
                if p is None:
                    continue
                p = float(p)
                if p > 1.5:
                    p /= 100.0
                if 0 < p < 1:
                    prices.append(p)
            if len(prices) < 2:
                continue
            contracts = d.get("contracts") or d.get("max_payout")
            cost = d.get("cost")
            if not contracts or not cost:
                continue
            combo_price = float(cost) / float(contracts)
            prod = math.prod(prices)
            if prod <= 0 or combo_price <= 0:
                continue
            ratio = combo_price / prod
            placed = d.get("placed_at")
            et = None
            try:
                et = datetime.fromisoformat(placed).astimezone(ET).strftime("%Y-%m-%d")
            except Exception:
                pass
            rows.append({"et_date": et, "n_legs": len(legs), "ratio": ratio,
                         "per_leg_cut": ratio ** (1.0 / len(legs)),
                         "n_priced_legs": len(prices)})
    df = pd.DataFrame(rows)
    excl = df[~df["et_date"].isin(NOV_EXCL_ET)] if len(df) else df
    out = {
        "combo_lines": n_lines,
        "legs_files_existing": n_legs_files,
        "nfl_priced_tickets": int(len(df)),
        "nfl_priced_tickets_excl_nov2829_et": int(len(excl)),
        "nov2829_excluded": int(len(df) - len(excl)),
    }
    if len(excl):
        ratios = excl["ratio"].to_numpy(float)
        cuts = excl["per_leg_cut"].to_numpy(float)
        nlegs = excl["n_legs"].to_numpy(float)
        two_leg = ratios ** (2.0 / nlegs)
        out.update({
            "median_ratio": float(np.median(ratios)),
            "ratio_q25": float(np.percentile(ratios, 25)),
            "ratio_q75": float(np.percentile(ratios, 75)),
            "median_per_leg_cut": float(np.median(cuts)),
            "median_2leg_cut": float(np.median(two_leg)),
            "two_leg_cut_q25": float(np.percentile(two_leg, 25)),
            "two_leg_cut_q75": float(np.percentile(two_leg, 75)),
            "n_legs_min": int(np.min(nlegs)),
            "n_legs_max": int(np.max(nlegs)),
            "per_ticket": excl[["et_date", "n_legs", "ratio", "per_leg_cut"]].to_dict("records"),
        })
    else:
        out["median_2leg_cut"] = 1.0
    return out


rfq_audit = audit_rfq()
rfq_cut_2leg = float(rfq_audit.get("median_2leg_cut") or 1.0)
rfq_cut_stress = {
    "none": 1.0,
    "empirical_2leg": rfq_cut_2leg,
    "const_1p0854_per_leg_sq": 1.0854 ** 2,
    "raw_median_ratio": float(rfq_audit.get("median_ratio") or 1.0),
}
log(f"RFQ audit NFL tickets={rfq_audit['nfl_priced_tickets_excl_nov2829_et']} "
    f"median_2leg_cut={rfq_cut_2leg:.4f} median_ratio={rfq_audit.get('median_ratio')}")

# F3 coverage audit (read-only quote_time_log + results.jsonl + derived kalshi_2026)
def audit_f3():
    out = {}
    try:
        gar = con.execute(f"""
        SELECT count(*) AS rows, count(DISTINCT ticker) AS tickers,
               count(DISTINCT CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE)) AS et_dates,
               sum(CASE WHEN CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE) IN (DATE '2026-11-28', DATE '2026-11-29') THEN 1 ELSE 0 END) AS nov2829_rows
        FROM read_parquet('{QTL_GLOB}')
        """).df().to_dict("records")[0]
        out["quote_time_log_global"] = {
            "rows": int(gar["rows"]), "tickers": int(gar["tickers"]),
            "et_dates": int(gar["et_dates"]), "nov2829_rows": int(gar["nov2829_rows"] or 0),
        }
        nfl = con.execute(f"""
        SELECT series, count(*) AS rows, count(DISTINCT ticker) AS tickers,
               count(DISTINCT CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE)) AS et_dates
        FROM read_parquet('{QTL_GLOB}')
        WHERE lower(series) LIKE 'kxnfl%' OR lower(sport) LIKE '%nfl%'
        GROUP BY 1 ORDER BY 1
        """).df()
        out["quote_time_log_nfl_by_series"] = nfl.to_dict("records")
        prop_series = [r for r in nfl.to_dict("records")
                       if any(x in str(r["series"]).upper() for x in ["PASSYDS", "PASSTD", "RECYDS", "REC", "RSHYDS", "RUSH", "TD"])]
        out["nfl_player_prop_quote_rows"] = int(sum(int(r["rows"]) for r in prop_series))
        # ET-dated NFL game-line coverage
        gl = con.execute(f"""
        SELECT count(DISTINCT CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE)) AS et_dates
        FROM read_parquet('{QTL_GLOB}')
        WHERE lower(series) LIKE 'kxnfl%'
          AND CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE) NOT IN (DATE '2026-11-28', DATE '2026-11-29')
        """).fetchone()
        out["nfl_quote_et_dates_excl_nov2829"] = int(gl[0] or 0)
    except Exception as e:
        out["quote_time_log_error"] = f"{type(e).__name__}: {e}"
    # results.jsonl
    n_res = 0
    n_nfl = 0
    n_nfl_final = 0
    with open(RESULTS_JL, "r", encoding="utf-8") as fh:
        for line in fh:
            n_res += 1
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = str(d.get("ticker", ""))
            if t.upper().startswith("KXNFL"):
                n_nfl += 1
                if str(d.get("result", "")).lower() in ("yes", "no"):
                    n_nfl_final += 1
    out["results_jsonl"] = {"rows": n_res, "nfl_rows": n_nfl, "nfl_settled_yes_no": n_nfl_final}
    # derived kalshi_2026 NFL player props
    try:
        k26 = con.execute(f"""
        SELECT market, count(*) AS rows, count(DISTINCT gid) AS tickers,
               min(CAST(date AS DATE)) AS min_date, max(CAST(date AS DATE)) AS max_date,
               count(DISTINCT CAST(date AS DATE)) AS dates
        FROM read_parquet('{CLEAN}')
        WHERE source='kalshi_2026' AND market IN ('player_reception_yds','player_receptions','player_rush_yds','player_pass_yds')
        GROUP BY 1 ORDER BY 1
        """).df()
        out["derived_kalshi_2026_props_by_market"] = k26.to_dict("records")
        allk = con.execute(f"""
        SELECT count(*) AS rows, count(DISTINCT CAST(date AS DATE)) AS dates, count(DISTINCT gid) AS games
        FROM read_parquet('{CLEAN}')
        WHERE source='kalshi_2026' AND market IN ('player_reception_yds','player_receptions','player_rush_yds','player_pass_yds')
        """).df().to_dict("records")[0]
        out["derived_kalshi_2026_props_total"] = {
            "rows": int(allk["rows"]), "dates": int(allk["dates"]), "games": int(allk["games"]),
            "settled_outcomes_available": 0,
        }
    except Exception as e:
        out["derived_kalshi_2026_error"] = f"{type(e).__name__}: {e}"
    qtl = out.get("quote_time_log_global", {})
    out["f3_full_coverage_gate_global_15dates_23klegs"] = bool(
        qtl.get("et_dates", 0) >= 15 and qtl.get("tickers", 0) >= 23000 and n_res >= 23000)
    out["f3_nfl_prop_certifiable"] = bool(
        out.get("nfl_player_prop_quote_rows", 0) > 0 and n_nfl_final >= 50 and
        out.get("nfl_quote_et_dates_excl_nov2829", 0) >= 15)
    out["kalshi_mid_benchmark_available_nfl_props"] = False
    out["f3_note"] = ("NFL player-prop real Kalshi asks/mids are absent from quote_time_log; "
                      "results.jsonl has 0 settled NFL rows; derived kalshi_2026 NFL props are "
                      "unsettled, so no F3 NFL prop real-ask or Kalshi-mid baseline exists.")
    return out


f3_audit = audit_f3()
log(f"F3: qtl global dates={f3_audit.get('quote_time_log_global',{}).get('et_dates')} "
    f"nfl prop quote rows={f3_audit.get('nfl_player_prop_quote_rows')} "
    f"nfl results={f3_audit.get('results_jsonl',{}).get('nfl_rows')} "
    f"certifiable={f3_audit.get('f3_nfl_prop_certifiable')}")

# maker diagnostic
def audit_maker():
    out = {"path": "fbq404_work/shadow_sim.parquet", "diagnostic_only": True}
    try:
        spec = importlib.util.spec_from_file_location("maker_sim_fbq617", str(MAKER_SIM))
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        s = ms.standardize_shadow_cache(str(SHADOW_SIM))
        out["rows_total"] = int(len(s))
        out["sport_counts"] = s["sport"].astype(str).value_counts().to_dict() if "sport" in s.columns else {}
        out["slate_dates_total"] = int(s["slate_date"].nunique()) if "slate_date" in s.columns else 0
        nfl_mask = (s["sport"].astype(str).str.upper() == "NFL") if "sport" in s.columns else pd.Series(False, index=s.index)
        if "series" in s.columns:
            nfl_mask = nfl_mask | s["series"].astype(str).str.upper().str.startswith("KXNFL")
        nfl = s[nfl_mask].copy()
        out["nfl_rows"] = int(len(nfl))
        out["nfl_dates"] = int(nfl["slate_date"].nunique()) if len(nfl) else 0
        if len(nfl):
            fill_col = "fill_at_L_1c" if "fill_at_L_1c" in nfl.columns else "fill_at_L"
            nfl["_fill"] = nfl[fill_col].astype(float)
            out["nfl_fill_mean_hit"] = float(nfl.loc[nfl["_fill"] == 1, "hit"].astype(float).mean()) if (nfl["_fill"] == 1).any() else None
            out["nfl_all_mean_hit"] = float(nfl["hit"].astype(float).mean()) if len(nfl) else None
            out["nfl_adverse_selection_pp"] = (float((out["nfl_fill_mean_hit"] or 0) - out["nfl_all_mean_hit"]) if out.get("nfl_fill_mean_hit") is not None else None)
        out["maker_gate_eligible"] = bool(out["nfl_rows"] > 0 and out["nfl_dates"] >= 15)
        out["note"] = ("maker_fill_simulator.py standardize_shadow_cache on fbq404 shadow_sim; "
                       "no maker ROI/EDGE claim; shadow cache < 15 dates / 0 NFL rows if reported above.")
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    return out


maker_audit = audit_maker()
log(f"maker sim: rows={maker_audit.get('rows_total')} nfl_rows={maker_audit.get('nfl_rows')} "
    f"dates_total={maker_audit.get('slate_dates_total')}")

# ---------------------------------------------------------------------------
# 6. Descriptive empirical correlation & joint lift by family / strata
# ---------------------------------------------------------------------------
def desc_cell(d, name, subset):
    n = len(d)
    if n < 10:
        return None
    a = d["A_out"].to_numpy(float)
    b = d["y"].to_numpy(float)
    yj = d["y_pair"].to_numpy(float)
    b1 = d["p_B1"].to_numpy(float)
    pA = float(a.mean())
    pB = float(b.mean())
    pAB = float(yj.mean())
    lift_emp = pAB / (pA * pB) if pA > 0 and pB > 0 else None
    gid = d["gid"].astype(str).to_numpy()
    date = d["date_et"].astype(str).to_numpy()
    phi, phi_ci, phi_p = cluster_boot_phi(a, b, gid, B=1000, seed=SEED + 11)
    _, phi_ci_d, _ = cluster_boot_phi(a, b, date, B=1000, seed=SEED + 12)
    lift_b1, lift_ci_g, lift_p_g = boot_ratio(yj, b1, gid, B=1000, seed=SEED + 13, thresh=1.0)
    _, lift_ci_d, lift_p_d = boot_ratio(yj, b1, date, B=1000, seed=SEED + 14, thresh=1.0)
    return {
        "family": name, "subset": subset, "n": int(n),
        "n_games": int(d["gid"].nunique()), "n_dates": int(d["date_et"].nunique()),
        "P_A": pA, "P_B": pB, "P_AB": pAB,
        "rho_phi": phi, "rho_ci_gid": phi_ci, "rho_ci_date": phi_ci_d,
        "p_rho_le0_gid": phi_p,
        "lift_emp": lift_emp,
        "mean_fair_a": float(d["fair_a"].mean()), "mean_fair_b": float(d["fair_b"].mean()),
        "mean_B1": float(b1.mean()),
        "lift_vs_B1": lift_b1,
        "lift_vs_B1_ci_gid": lift_ci_g, "lift_vs_B1_ci_date": lift_ci_d,
        "p_lift_le1_gid": lift_p_g, "p_lift_le1_date": lift_p_d,
    }


desc_rows = []
for fam in ALL_FAMILIES:
    d = panel[panel["family"] == fam]
    if len(d) == 0:
        continue
    r = desc_cell(d, fam, "overall")
    if r:
        desc_rows.append(r)
for fam in PRIMARY_FAMILIES:
    d = panel[panel["family"] == fam]
    for sb in ["<3.5", "3.5-7", ">7"]:
        r = desc_cell(d[d["spread_bucket"] == sb], fam, f"spread={sb}")
        if r:
            desc_rows.append(r)
    for dm, sub in [("dome", d[d["dome_flag"] == 1]), ("outdoor", d[d["dome_flag"] == 0]),
                    ("bad_weather", d[d["bad_weather"] == 1])]:
        r = desc_cell(sub, fam, f"env={dm}")
        if r:
            desc_rows.append(r)
log(f"descriptive cells={len(desc_rows)}")

# ---------------------------------------------------------------------------
# 7. Models: copula CDF, copula fit, offset logistic
# ---------------------------------------------------------------------------
_GL_X, _GL_W = np.polynomial.legendre.leggauss(20)


def copula_cdf(u, v, rho, nu=None):
    u = np.clip(np.asarray(u, float), 1e-6, 1 - 1e-6)
    v = np.clip(np.asarray(v, float), 1e-6, 1 - 1e-6)
    rho = float(np.clip(rho, -0.95, 0.95))
    s = 0.5 * u[:, None] * (_GL_X[None, :] + 1.0)
    s = np.clip(s, 1e-9, 1 - 1e-9)
    wts = 0.5 * u[:, None] * _GL_W[None, :]
    if nu is None or not np.isfinite(nu):
        zs = norm.ppf(s)
        zv = norm.ppf(v)
        cond = norm.cdf((zv[:, None] - rho * zs) / math.sqrt(max(1.0 - rho * rho, 1e-9)))
    else:
        nu = float(nu)
        ts = tdist.ppf(s, df=nu)
        tv = tdist.ppf(v, df=nu)
        den = np.sqrt(np.maximum((1.0 - rho * rho) * (nu + ts * ts) / (nu + 1.0), 1e-9))
        cond = tdist.cdf((tv[:, None] - rho * ts) / den, df=nu + 1.0)
    p = np.sum(wts * cond, axis=1)
    return np.clip(p, 1e-6, 1 - 1e-6)


def copula_nll(u, v, y, rho, nu=None):
    p = copula_cdf(u, v, rho, nu)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def fit_copula_family(u, v, y):
    """Fit Gaussian rho and Student-t (rho, nu) for one family; returns dict."""
    out = {"rho_g": 0.0, "rho_t": 0.0, "nu_t": None}
    if len(y) < 20:
        return out
    try:
        res = minimize_scalar(lambda r: copula_nll(u, v, y, r, None),
                              bounds=(-0.6, 0.6), method="bounded",
                              options={"xatol": 2e-3, "maxiter": 18})
        out["rho_g"] = float(res.x)
    except Exception:
        out["rho_g"] = 0.0
    best = None
    for nu in (4.0, 6.0, 10.0, 20.0, 50.0):
        try:
            res = minimize_scalar(lambda r: copula_nll(u, v, y, r, nu),
                                  bounds=(-0.6, 0.6), method="bounded",
                                  options={"xatol": 3e-3, "maxiter": 12})
            val = float(res.fun)
            if best is None or val < best[0]:
                best = (val, float(res.x), nu)
        except Exception:
            continue
    if best is not None:
        out["rho_t"], out["nu_t"] = best[1], best[2]
    return out


class OffsetLogit:
    def __init__(self, C=0.05):
        self.C = C
        self.med = None
        self.mu = None
        self.sd = None
        self.b0 = 0.0
        self.w = None

    def fit(self, X, y, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        y = np.asarray(y, float)
        offset = np.clip(np.asarray(offset, float), -8.0, 8.0)
        self.med = np.nanmedian(X, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        self.mu = Xi.mean(axis=0)
        sd = Xi.std(axis=0)
        self.sd = np.where(sd > 1e-9, sd, 1.0)
        Xs = np.clip((Xi - self.mu) / self.sd, -8.0, 8.0)
        reg = 1.0 / max(2.0 * self.C, 1e-6)

        def obj(theta):
            b0 = theta[0]
            w = theta[1:]
            z = offset + b0 + Xs @ w
            sig = expit(z)
            loss = float(np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * reg * np.sum(w * w))
            grad = np.empty_like(theta)
            grad[0] = float(np.sum(sig - y))
            grad[1:] = Xs.T @ (sig - y) + reg * w
            return loss, grad

        res = minimize(obj, np.zeros(Xs.shape[1] + 1), jac=True, method="L-BFGS-B",
                       options={"maxiter": 300})
        self.b0 = float(res.x[0])
        self.w = np.asarray(res.x[1:], float)
        return self

    def predict(self, X, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        Xs = np.clip((Xi - self.mu) / self.sd, -8.0, 8.0)
        offset = np.clip(np.asarray(offset, float), -8.0, 8.0)
        return np.clip(expit(offset + self.b0 + Xs @ self.w), 1e-4, 1.0 - 1e-4)


# ---------------------------------------------------------------------------
# 8. Walk-forward evaluation
# ---------------------------------------------------------------------------
formal_cells = []
fold_summaries = {}
oos_primary = []
model_params = {}


def add_hist_cell(fold, variant, family_subset, metric, cluster, d_row,b0_val,b1_val,clusters, seed):
    eff, ci, p = boot_mean_delta(d_row, clusters, B=B_BOOT, seed=seed)
    formal_cells.append({
        "family": "hist_b1", "fold": fold, "variant": variant,
        "subset": family_subset, "metric": metric, "cluster": cluster,
        "n": int(len(d_row)),
        "baseline_metric": float(b0_val), "model_metric": float(b1_val),
        "effect": eff, "ci95": ci, "p_one_sided": float(p),
    })


for fold_idx, fold in enumerate(FOLDS):
    fname = fold["name"]
    tr = panel[panel["season"].isin(fold["train"])].copy()
    te = panel[panel["season"] == fold["test"]].copy()
    if len(tr) == 0 or len(te) == 0:
        log(f"{fname}: empty train/test")
        continue
    gid_overlap = len(set(tr["gid"]) & set(te["gid"]))
    assert gid_overlap == 0, f"gid overlap {gid_overlap}"
    train_max = str(pd.to_datetime(tr["date_et"]).max())[:10]
    test_min = str(pd.to_datetime(te["date_et"]).min())[:10]
    assert train_max < test_min, f"chronology {train_max} >= {test_min}"

    # copula fits on train (families + pooled fallback)
    fam_params = {}
    for fam in ALL_FAMILIES:
        d = tr[tr["family"] == fam]
        if len(d) >= 100:
            fam_params[fam] = fit_copula_family(
                d["fair_a"].to_numpy(float), d["fair_b"].to_numpy(float), d["y_pair"].to_numpy(float))
    pooled = fit_copula_family(tr["fair_a"].to_numpy(float), tr["fair_b"].to_numpy(float),
                               tr["y_pair"].to_numpy(float))
    model_params[fname] = {"pooled": pooled, "by_family": fam_params}

    # copula predictions
    p_gauss = np.zeros(len(te))
    p_t = np.zeros(len(te))
    for i, (_, row) in enumerate(te.iterrows()):
        par = fam_params.get(row["family"], pooled)
        p_gauss[i] = copula_cdf([row["fair_a"]], [row["fair_b"]], par["rho_g"], None)[0]
        p_t[i] = copula_cdf([row["fair_a"]], [row["fair_b"]], par["rho_t"], par["nu_t"])[0]

    # residual offset logistic models
    off_tr = logit(tr["p_B1"].to_numpy(float))
    off_te = logit(te["p_B1"].to_numpy(float))
    preds = {
        "COP_GAUSS": np.clip(p_gauss, 1e-4, 1 - 1e-4),
        "COP_T": np.clip(p_t, 1e-4, 1 - 1e-4),
    }
    for vname, cols in [
        ("RES_CORE", CORE_FEATS + FAM_DUMMIES),
        ("RES_CREATIVE", CREATIVE_FEATS + FAM_DUMMIES),
        ("RES_FULL", CORE_FEATS + CREATIVE_FEATS + FAM_DUMMIES),
    ]:
        mdl = OffsetLogit(C=0.05).fit(tr[cols].to_numpy(float), tr["y_pair"].to_numpy(float), off_tr)
        preds[vname] = mdl.predict(te[cols].to_numpy(float), off_te)

    te = te.reset_index(drop=True)
    for vname in VARIANTS:
        te[vname] = np.asarray(preds[vname], float)
    # combo ask / fee on the test fold
    te["ask_combo"] = np.clip(te["ask_a"].to_numpy(float) * te["ask_b"].to_numpy(float) * rfq_cut_2leg,
                              1e-4, 1 - 1e-4)
    te["fee"] = ceil_fee_1c(te["ask_combo"].to_numpy(float))
    te["allin"] = te["ask_combo"] + te["fee"]

    y = te["y_pair"].to_numpy(float)
    p_b1 = te["p_B1"].to_numpy(float)
    gid_cl = te["gid"].astype(str).to_numpy()
    date_cl = te["date_et"].astype(str).to_numpy()

    fold_summaries[fname] = {
        "train_seasons": fold["train"], "test_season": fold["test"],
        "train_max_date": train_max, "test_min_date": test_min,
        "n_train_pairs": int(len(tr)), "n_train_games": int(tr["gid"].nunique()),
        "n_test_pairs": int(len(te)), "n_test_games": int(te["gid"].nunique()),
        "n_test_dates": int(te["date_et"].nunique()),
        "gid_overlap": int(gid_overlap),
        "test_hit_joint": float(y.mean()),
        "mean_p_B1": float(p_b1.mean()),
        "mean_ask_combo": float(te["ask_combo"].mean()),
        "mean_allin": float(te["allin"].mean()),
        "copula_params": {"pooled": pooled, "by_family": fam_params},
        "variants": {},
    }

    for vname in VARIANTS:
        p = te[vname].to_numpy(float)
        sel = p >= te["allin"].to_numpy(float)
        d_brier_row = (y - p_b1) ** 2 - (y - p) ** 2
        ll_b = -(y * np.log(np.clip(p_b1, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - p_b1, 1e-6, 1 - 1e-6)))
        ll_m = -(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1 - 1e-6)))
        d_ll_row = ll_b - ll_m
        fold_summaries[fname]["variants"][vname] = {
            "brier_B1": float(np.mean((y - p_b1) ** 2)),
            "brier_model": float(np.mean((y - p) ** 2)),
            "delta_brier": float(d_brier_row.mean()),
            "logloss_B1": float(ll_b.mean()),
            "logloss_model": float(ll_m.mean()),
            "delta_logloss": float(d_ll_row.mean()),
            "n_selected": int(sel.sum()),
            "hit_rate_selected": float(y[sel].mean()) if sel.sum() else None,
            "mean_p_model_minus_allin": float(np.mean(p - te["allin"].to_numpy(float))),
        }
        # subsets: pooled + primary families
        subsets = [("pooled", np.ones(len(te), dtype=bool))]
        for fam in PRIMARY_FAMILIES:
            m = te["family"].to_numpy() == fam
            if m.sum() >= MIN_CELL_N:
                subsets.append((fam, m))
        for sub_name, m in subsets:
            for metric, d_row, b0, b1 in [
                ("brier", d_brier_row, float(np.mean((y[m] - p_b1[m]) ** 2)),
                 float(np.mean((y[m] - p[m]) ** 2))),
                ("logloss", d_ll_row, float(ll_b[m].mean()), float(ll_m[m].mean())),
            ]:
                for clname, cl in [("gid", gid_cl), ("date_et", date_cl)]:
                    seed = SEED + 1000 * fold_idx + 100 * VARIANTS.index(vname) + 10 * len(formal_cells)
                    add_hist_cell(fname, vname, sub_name, metric, clname,
                                  d_row[m], b0, b1, cl[m], seed)
            # selection ROI post-fee (contract capital-weighted)
            sel_m = m & sel
            num_row = y[sel_m] - te["ask_combo"].to_numpy(float)[sel_m] - te["fee"].to_numpy(float)[sel_m]
            den_row = te["ask_combo"].to_numpy(float)[sel_m] + te["fee"].to_numpy(float)[sel_m]
            for clname, cl in [("gid", gid_cl), ("date_et", date_cl)]:
                if sel_m.sum() >= MIN_SEL_N:
                    eff, ci, pv = boot_ratio(num_row, den_row, cl[sel_m],
                                             B=B_BOOT, seed=SEED + 50000 + len(formal_cells))
                    formal_cells.append({
                        "family": "selection_roi", "fold": fname, "variant": vname,
                        "subset": sub_name, "metric": "roi_post_fee_1contract",
                        "cluster": clname, "n": int(m.sum()), "n_selected": int(sel_m.sum()),
                        "hit_rate_selected": float(y[sel_m].mean()),
                        "effect": eff, "ci95": ci, "p_one_sided": float(pv),
                    })
                else:
                    formal_cells.append({
                        "family": "selection_roi", "fold": fname, "variant": vname,
                        "subset": sub_name, "metric": "roi_post_fee_1contract",
                        "cluster": clname, "n": int(m.sum()), "n_selected": int(sel_m.sum()),
                        "hit_rate_selected": None, "effect": None, "ci95": [None, None],
                        "p_one_sided": 1.0,
                    })
        # all-pairs descriptive post-fee ROI (not selection)
        all_roi = boot_ratio(
            y - te["ask_combo"].to_numpy(float) - te["fee"].to_numpy(float),
            te["ask_combo"].to_numpy(float) + te["fee"].to_numpy(float),
            gid_cl, B=1000, seed=SEED + 900 + fold_idx * 10 + VARIANTS.index(vname))
        fold_summaries[fname]["variants"][vname]["all_pairs_roi_post_fee"] = all_roi[0]
        fold_summaries[fname]["variants"][vname]["all_pairs_roi_ci_gid"] = all_roi[1]

    # save primary variant OOS rows
    pv = "RES_FULL"
    oos_primary.append(pd.DataFrame({
        "outcome": y.astype(int),
        "date": te["date_et"].astype(str).to_numpy(),
        "p_market": te["ask_combo"].to_numpy(float),
        "p_model": te[pv].to_numpy(float),
        "p_b1": p_b1,
        "p_market_fair_b1": p_b1,
        "gid": te["gid"].astype(str).to_numpy(),
        "pair_family": te["family"].astype(str).to_numpy(),
        "fold": fname,
        "split": "test",
        "fee_type": "taker",
        "ask_a": te["ask_a"].to_numpy(float),
        "ask_b": te["ask_b"].to_numpy(float),
        "ask_combo": te["ask_combo"].to_numpy(float),
        "fee": te["fee"].to_numpy(float),
        "y_prop": te["y"].to_numpy(int),
        "A_out": te["A_out"].to_numpy(int),
    }))
    log(f"{fname}: train={len(tr)} test={len(te)} games={te['gid'].nunique()} "
        f"hit={y.mean():.4f} B1_mean={p_b1.mean():.4f} "
        f"RES_FULL dBrier={fold_summaries[fname]['variants']['RES_FULL']['delta_brier']:+.5f} "
        f"dLL={fold_summaries[fname]['variants']['RES_FULL']['delta_logloss']:+.5f}")

# multiplicity over all formal cells
pvals = np.array([c["p_one_sided"] for c in formal_cells], float)
q_bh = bh_adjust(pvals)
q_holm = holm_adjust(pvals)
for c, qb, qh in zip(formal_cells, q_bh, q_holm):
    c["q_bh"] = float(qb) if np.isfinite(qb) else None
    c["q_holm"] = float(qh) if np.isfinite(qh) else None
    eff = c.get("effect")
    ci = c.get("ci95") or [None, None]
    c["positive_sig_bh"] = bool(eff is not None and eff > 0 and ci[0] is not None and
                                ci[0] > 0 and c["q_bh"] is not None and c["q_bh"] <= 0.05)
    c["positive_sig_holm"] = bool(eff is not None and eff > 0 and ci[0] is not None and
                                  ci[0] > 0 and c["q_holm"] is not None and c["q_holm"] <= 0.05)

# gates on formal cells
hist_cells = [c for c in formal_cells if c["family"] == "hist_b1"]
roi_cells = [c for c in formal_cells if c["family"] == "selection_roi"]
hist_sig = [c for c in hist_cells if c["positive_sig_bh"]]
roi_sig = [c for c in roi_cells if c["positive_sig_bh"]]

def cell_lookup(fam, fold, variant, subset, metric, cluster):
    for c in formal_cells:
        if (c["family"] == fam and c["fold"] == fold and c["variant"] == variant and
                c["subset"] == subset and c["metric"] == metric and c["cluster"] == cluster):
            return c
    return None


strict_variant_pass = {}
for v in VARIANTS:
    ok = True
    for fname in ["F1", "F2"]:
        for metric in ["brier", "logloss"]:
            for cl in ["gid", "date_et"]:
                c = cell_lookup("hist_b1", fname, v, "pooled", metric, cl)
                if c is None or not c["positive_sig_bh"]:
                    ok = False
                    break
            if not ok:
                break
        if not ok:
            break
    strict_variant_pass[v] = bool(ok)

hist_b1_beats = bool(any(strict_variant_pass.values()))
# best cells for summary
def best_cell(cells, key="effect"):
    vals = [c for c in cells if c.get(key) is not None]
    if not vals:
        return None
    return max(vals, key=lambda c: c[key])


best_hist = best_cell(hist_cells)
best_roi = best_cell(roi_cells)
log(f"formal cells={len(formal_cells)} hist_sig={len(hist_sig)} roi_sig={len(roi_sig)} "
    f"strict_pass={strict_variant_pass}")

# ---------------------------------------------------------------------------
# 9. Frozen evaluator + blind recompute (primary RES_FULL pooled OOS)
# ---------------------------------------------------------------------------
oos = pd.concat(oos_primary, ignore_index=True)
oos.to_parquet(OUT_PREDS, index=False)
log(f"saved OOS preds rows={len(oos)} to {OUT_PREDS.name}")

frozen_result = {"ran": False}
if FROZEN_EVAL.exists() and len(oos) >= 50:
    try:
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(OUT_PREDS),
               "--study-id", "FBQ-617", "--variant-id", "RES_FULL_pooled_oos",
               "--status", "keep", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
        frozen_result["returncode"] = r.returncode
        if TMP_EVAL.exists():
            with open(TMP_EVAL, "r", encoding="utf-8") as fh:
                fe_raw = json.load(fh)
            fe = fe_raw.get("metrics", fe_raw) if isinstance(fe_raw, dict) else {}
            keep_keys = ["n", "hit_rate", "hit_rate_wilson95", "brier", "log_loss", "ece_10bin",
                         "brier_model", "brier_market", "brier_skill_vs_market", "log_loss_market",
                         "roi_pre_fee", "roi_post_fee", "roi_one_contract_pre_fee",
                         "roi_one_contract_post_fee", "roi_post_fee_boot95_row",
                         "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
                         "p_value_roi_post_fee_le0_row", "n_priced", "n_clusters",
                         "cluster_col", "date_min", "date_max"]
            frozen_result["metrics"] = {k: fe.get(k) for k in keep_keys if k in fe}
            frozen_result["p_market_note"] = ("p_market = executable 2-leg combo ask "
                                              "(ask_a*ask_b*empirical RFQ 2-leg cut); not B1_market_close. "
                                              "B1 comparisons are the formal walk-forward cells.")
            frozen_result["ran"] = True
            try:
                os.remove(TMP_EVAL)
            except Exception:
                pass
        log(f"frozen_evaluator rc={r.returncode} keys={list(frozen_result.get('metrics',{}))[:8]}")
    except Exception as e:
        frozen_result["error"] = f"{type(e).__name__}: {e}"
        log(f"frozen_evaluator error: {e}")

# claims for blind recompute (must match frozen evaluator on preds)
claims = {}
if frozen_result.get("ran"):
    fm = frozen_result["metrics"]
    claims = {
        "n": fm.get("n"),
        "hit_rate": fm.get("hit_rate"),
        "brier_model": fm.get("brier_model"),
        "log_loss": fm.get("log_loss"),
        "ece_10bin": fm.get("ece_10bin"),
        "roi_pre_fee": fm.get("roi_pre_fee"),
        "roi_post_fee": fm.get("roi_post_fee"),
    }
    claims = {k: v for k, v in claims.items() if v is not None}

# ---------------------------------------------------------------------------
# 10. Gates / verdict
# ---------------------------------------------------------------------------
kalshi_mid_available = bool(f3_audit.get("kalshi_mid_benchmark_available_nfl_props", False))
f3_certifiable = bool(f3_audit.get("f3_nfl_prop_certifiable", False))
f3_roi_positive = bool(any(c["positive_sig_bh"] for c in roi_cells) and f3_certifiable)
edge = bool(hist_b1_beats and kalshi_mid_available and f3_certifiable and f3_roi_positive)
deployable_fix = bool(hist_b1_beats and kalshi_mid_available)
verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
gates = {
    "b1_market_close_required": True,
    "hist_b1_beats_f1_f2_both_metrics_both_clusters_bh_q05": hist_b1_beats,
    "strict_variant_pass": strict_variant_pass,
    "hist_sig_cells_bh_q05": len(hist_sig),
    "selection_roi_sig_cells_bh_q05": len(roi_sig),
    "kalshi_mid_benchmark_available_nfl_props": kalshi_mid_available,
    "kalshi_mid_baseline_gate": bool(kalshi_mid_available),
    "f3_real_ask_coverage_gate": f3_certifiable,
    "f3_roi_positive_gate": f3_roi_positive,
    "maker_sim_gate_eligible": bool(maker_audit.get("maker_gate_eligible", False)),
    "deployable_fix": deployable_fix,
    "edge": edge,
    "verdict": verdict,
    "reason": ("Dual-baseline gate cannot pass: no NFL player-prop Kalshi mid / real-ask F3 "
               "panel exists (quote_time_log has only NFL game lines; results.jsonl has 0 NFL "
               "rows; derived kalshi_2026 props are unsettled). Historical F1/F2 pair models "
               "are compared strictly to B1_market_close with cluster bootstrap + BH/Holm."),
}

# ---------------------------------------------------------------------------
# 11. Build JSON and MD
# ---------------------------------------------------------------------------
guards = {
    "research_only": True,
    "live_wiring": False,
    "sqlite_opened": [],
    "translated_main_fair_used": 0,
    "synthetic_ask_banned": True,
    "historical_ask": "real-vig 1/over_decimal for prop; real-vig implied price for game leg",
    "historical_fair": "real-vig consensus_main market_p (prop); two-way devigged game close (game)",
    "et_slate_date_guard": "historical schedule gameday (ET slate date) used; quote_time_log game_start_utc converted to America/New_York; Nov 28-29 excluded",
    "nov_28_29_et_rows_in_panel": 0,
    "exact_taker_fee": "ceil(0.07*C*P*(1-P)*100)/100, one-contract capital-weighted ROI",
    "bootstrap_B": B_BOOT,
    "bootstrap_clusters": ["gid", "ET date"],
    "multiplicity": ["BH", "Holm"],
    "rfq_cut_2leg_used": rfq_cut_2leg,
    "rfq_cut_stress": rfq_cut_stress,
}

coverage = {
    "clean_panel_raw": int(n_raw),
    "prop_panel_valid_realvig": int(len(prop)),
    "pair_panel": panel_summary,
    "feature_nonnull_rate_by_season": feature_cov,
    "pbp_seasons": sorted(pbp["season"].unique().tolist()),
    "pbp_games": int(pbp["game_id"].nunique()),
    "pbp_valid_plays": int(len(pbu)),
    "maker_snapshot_rows": int(len(snap_feat)),
    "player_feature_rows": int(len(player_feat)),
    "nov2829_et_rows_in_panel": 0,
}

# sort formal cells deterministic and maybe cap? keep all in JSON (could be large ~240 cells)
formal_out = []
for c in formal_cells:
    cc = dict(c)
    if cc.get("ci95") is None:
        cc["ci95"] = [None, None]
    formal_out.append(cc)

result = {
    "study_id": STUDY,
    "title": "FBQ-617 NFL Game-Script Conditional Correlation SGPs",
    "generated_utc": datetime.now(timezone.utc).isoformat(),
    "verdict": verdict,
    "gates": gates,
    "guards": guards,
    "coverage": coverage,
    "rfq_audit": rfq_audit,
    "f3_audit": f3_audit,
    "maker_audit": maker_audit,
    "descriptive_correlation_lift": desc_rows,
    "walk_forward": fold_summaries,
    "formal_cells": formal_out,
    "summary": {
        "best_hist_b1_cell": best_hist,
        "best_selection_roi_cell": best_roi,
        "n_formal_cells": len(formal_cells),
        "n_hist_cells": len(hist_cells),
        "n_roi_cells": len(roi_cells),
        "n_hist_sig_bh": len(hist_sig),
        "n_roi_sig_bh": len(roi_sig),
        "hist_b1_beats_f1_f2": hist_b1_beats,
    },
    "frozen_evaluator": frozen_result,
    "frozen_evaluator_claims": claims,
}

# blind recompute after writing main JSON with claims
write_json(OUT_JSON, result)
blind_result = {"ran": False}
if BLIND_RECOMPUTE.exists() and claims and frozen_result.get("ran"):
    try:
        cmd = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(OUT_PREDS),
               "--claimed", str(OUT_JSON), "--claims-path", "frozen_evaluator_claims",
               "--tol", "0.005", "--json"]
        r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
        blind_result["returncode"] = r.returncode
        try:
            bj = json.loads(r.stdout)
            blind_result["result"] = bj.get("result")
            blind_result["reproduction_ok"] = bj.get("reproduction_ok")
            blind_result["promotion_edge"] = bj.get("promotion_edge")
            blind_result["n_recomputed"] = bj.get("n_recomputed")
            blind_result["blocks"] = bj.get("blocks")
            blind_result["comparisons"] = bj.get("comparisons")
            blind_result["split_status"] = (bj.get("split") or {}).get("status")
            blind_result["ran"] = True
        except Exception:
            blind_result["stdout_tail"] = (r.stdout or "")[-1500:]
            blind_result["stderr_tail"] = (r.stderr or "")[-1500:]
        log(f"blind_recompute rc={r.returncode} result={blind_result.get('result')}")
    except Exception as e:
        blind_result["error"] = f"{type(e).__name__}: {e}"
        log(f"blind_recompute error: {e}")
result["blind_recompute"] = blind_result
write_json(OUT_JSON, result)


def fnum(x, nd=4):
    if x is None:
        return "n/a"
    try:
        f = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(f):
        return "n/a"
    return f"{f:.{nd}f}"


def fci(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{ci[0]:+.{nd}f}, {ci[1]:+.{nd}f}]"


def fpct(x, nd=2):
    if x is None:
        return "n/a"
    try:
        f = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(f):
        return "n/a"
    return f"{f*100:.{nd}f}%"


L = []
L.append(f"# FBQ-617: NFL Game-Script Conditional Correlation SGPs\n")
L.append(f"**Verdict: {verdict}**  (EDGE={edge}, DEPLOYABLE FIX={deployable_fix}; research only, zero live wiring)\n")
L.append("## Pass/Fail Gate\n")
L.append("| Gate | Result | Evidence |")
L.append("|---|---|---|")
L.append(f"| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | **{hist_b1_beats}** | strict variants {strict_variant_pass}; hist significant cells={len(hist_sig)}/{len(hist_cells)} |")
L.append(f"| Beats Kalshi mid OOS on F1/F2/F3 | **False** | no NFL player-prop Kalshi-mid baseline exists (quote_time_log NFL prop rows={f3_audit.get('nfl_player_prop_quote_rows', 0)}; results.jsonl NFL rows={f3_audit.get('results_jsonl', {}).get('nfl_rows', 0)}) |")
L.append(f"| Positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 (CI>0, BH q<=0.05) | **False** | F3 certifiable={f3_certifiable}; global quote_time_log ET dates={f3_audit.get('quote_time_log_global', {}).get('et_dates')} but 0 NFL prop series; derived 2026 props unsettled |")
L.append(f"| Fill-conditional maker adverse-selection (CoS-064 Guardrail 3) | **Not eligible** | maker_fill_simulator on shadow_sim.parquet: rows={maker_audit.get('rows_total')}, NFL rows={maker_audit.get('nfl_rows')}, dates={maker_audit.get('slate_dates_total')} (diagnostic only) |")
L.append(f"| **Final verdict** | **{verdict}** | formal cells={len(formal_cells)}, BH q<=0.05 positive={len(hist_sig)+len(roi_sig)}, Holm positive={sum(1 for c in formal_cells if c['positive_sig_holm'])} |\n")

L.append("## Coverage & Guardrails\n")
ps = panel_summary
L.append(f"- Prop panel rows raw={coverage['clean_panel_raw']} valid real-vig main-line={coverage['prop_panel_valid_realvig']}; pair panel rows={ps['rows_total']} across {ps['games']} games and {ps['dates_et']} ET dates; seasons={ps['rows_by_season']}; families={ps['rows_by_family']}.")
L.append(f"- Real-vig prop ask = 1/over_decimal; fair_b = market_p (consensus_main); vig <= 0.05; `translated_main_fair` used=0 (absent from clean panel). Game close fair_a from two-way devigged `data/raw/nfl_games.csv` moneyline/spread odds; spread pushes excluded; clean-date vs ET gameday mismatches={ps['clean_date_et_mismatch']}.")
L.append(f"- Expanding WF: F1 train 2023 max date {fold_summaries.get('F1',{}).get('train_max_date')} -> test 2024 min date {fold_summaries.get('F1',{}).get('test_min_date')}; F2 train 2023-24 max date {fold_summaries.get('F2',{}).get('train_max_date')} -> test 2025 min date {fold_summaries.get('F2',{}).get('test_min_date')}; zero gid overlap in both folds.")
L.append(f"- Exact one-contract taker fee ceil(0.07*P*(1-P)*100)/100; B={B_BOOT} cluster bootstrap by gid and ET date; BH+Holm over all {len(formal_cells)} formal cells; Nov 28-29 ET excluded (0 rows in panel).")
L.append(f"- PBP seasons={coverage['pbp_seasons']} games={coverage['pbp_games']} valid plays={coverage['pbp_valid_plays']}; participation snap rows={coverage['maker_snapshot_rows']}; player feature rows={coverage['player_feature_rows']}. All priors use strictly earlier dates/games per key.\n")

L.append("## Empirical Conditional Correlation & Joint Lift\n")
L.append("- rho = Pearson phi between game-leg A outcome and prop-leg B outcome; lift_vs_B1 = observed P(A and B) / mean(fair_a*fair_b); B=1000 gid/ET-date cluster bootstrap.\n")
L.append("| Family | Subset | n | games | P(A) | P(B) | P(A&B) | rho | rho CI gid | lift emp | mean B1 | lift vs B1 | CI gid | CI date |")
L.append("|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---|")
for r in desc_rows:
    L.append(f"| {r['family']} | {r['subset']} | {r['n']} | {r['n_games']} | {fnum(r['P_A'],3)} | {fnum(r['P_B'],3)} | {fnum(r['P_AB'],3)} | {fnum(r['rho_phi'],3)} | {fci(r['rho_ci_gid'],3)} | {fnum(r['lift_emp'],3)} | {fnum(r['mean_B1'],3)} | {fnum(r['lift_vs_B1'],3)} | {fci(r['lift_vs_B1_ci_gid'],3)} | {fci(r['lift_vs_B1_ci_date'],3)} |")
L.append("")

L.append("## Causal Pregame Script Features (nonnull rate)\n")
L.append("| Feature | 2023 | 2024 | 2025 |")
L.append("|---|---|---|---|")
for c in CORE_FEATS + CREATIVE_FEATS:
    cov = feature_cov.get(c, {})
    L.append(f"| {c} | {fnum(cov.get('2023'),2)} | {fnum(cov.get('2024'),2)} | {fnum(cov.get('2025'),2)} |")
L.append("")

L.append("## F1/F2 Out-of-Sample vs `B1_market_close` (pooled pair rows)\n")
L.append("- delta = baseline loss - model loss; positive is better. COP_GAUSS/COP_T are copulas on market marginals with train-MLE family rho/nu; RES_CORE/RES_CREATIVE/RES_FULL are offset-logit residuals on logit(B1) with core/creative features + family dummies.\n")
L.append("| Fold | Variant | n | Brier B1 | Brier mod | dBrier | CI gid | dBrier CI date | dLL gid | dLL CI gid | q BH (Brier/dLL) |")
L.append("|---|---|---:|---:|---:|---:|---|---|---|---|---|")
for fname in ["F1", "F2"]:
    fs = fold_summaries.get(fname, {})
    for v in VARIANTS:
        vs = fs.get("variants", {}).get(v)
        if not vs:
            continue
        cb = cell_lookup("hist_b1", fname, v, "pooled", "brier", "gid")
        cbd = cell_lookup("hist_b1", fname, v, "pooled", "brier", "date_et")
        cl = cell_lookup("hist_b1", fname, v, "pooled", "logloss", "gid")
        cbq = cb.get("q_bh") if cb else None
        clq = cl.get("q_bh") if cl else None
        L.append(f"| {fname} | {v} | {fs.get('n_test_pairs')} | {fnum(vs['brier_B1'],4)} | {fnum(vs['brier_model'],4)} | {vs['delta_brier']:+.5f} | {fci(cb['ci95'] if cb else None,4)} | {fci(cbd['ci95'] if cbd else None,4)} | {vs['delta_logloss']:+.5f} | {fci(cl['ci95'] if cl else None,4)} | {fnum(cbq,3)} / {fnum(clq,3)} |")
L.append("")
L.append("### Selection Hidden Lock (p_model >= combo ask + exact ceil taker fee; empirical RFQ 2-leg cut)\n")
L.append(f"- RFQ empirical 2-leg cut = {fnum(rfq_cut_2leg,4)} (NFL priced tickets={rfq_audit.get('nfl_priced_tickets_excl_nov2829_et')}, median raw ratio={fnum(rfq_audit.get('median_ratio'),4)}, median per-leg cut={fnum(rfq_audit.get('median_per_leg_cut'),4)}). Combo ask = ask_a*ask_b*cut; all-pairs post-fee ROI is shown for context (not a selection claim).\n")
L.append("| Fold | Variant | n sel | hit sel | ROI sel post-fee | CI gid | all-pairs ROI | CI gid |")
L.append("|---|---|---:|---:|---:|---|---:|---|")
for fname in ["F1", "F2"]:
    fs = fold_summaries.get(fname, {})
    for v in VARIANTS:
        vs = fs.get("variants", {}).get(v)
        if not vs:
            continue
        rc = cell_lookup("selection_roi", fname, v, "pooled", "roi_post_fee_1contract", "gid")
        L.append(f"| {fname} | {v} | {vs['n_selected']} | {fnum(vs['hit_rate_selected'],4)} | {fpct(rc['effect'] if rc else None)} | {fci(rc['ci95'] if rc else None,4)} | {fpct(vs.get('all_pairs_roi_post_fee'))} | {fci(vs.get('all_pairs_roi_ci_gid'),4)} |")
L.append("")
L.append("### Best Formal Cells\n")
if best_hist:
    L.append(f"- Best hist B1 cell: fold={best_hist['fold']} variant={best_hist['variant']} subset={best_hist['subset']} metric={best_hist['metric']} cluster={best_hist['cluster']} effect={fnum(best_hist['effect'],5)} CI={fci(best_hist['ci95'],5)} q_bh={fnum(best_hist['q_bh'],4)}.")
if best_roi:
    L.append(f"- Best selection ROI cell: fold={best_roi['fold']} variant={best_roi['variant']} subset={best_roi['subset']} cluster={best_roi['cluster']} n_sel={best_roi['n_selected']} ROI={fpct(best_roi['effect'])} CI={fci(best_roi['ci95'],4)} q_bh={fnum(best_roi['q_bh'],4)}.")
L.append(f"- Formal multiplicity: {len(formal_cells)} cells; positive BH q<=0.05 = {len(hist_sig)+len(roi_sig)}; positive Holm q<=0.05 = {sum(1 for c in formal_cells if c['positive_sig_holm'])}.\n")

L.append("## RFQ Empirical Multiplier Audit\n")
L.append(f"- `data/real_kalshi_combos.jsonl` lines={rfq_audit.get('combo_lines')}, NFL-containing legs files={rfq_audit.get('legs_files_existing')}; NFL priced tickets excl Nov 28-29 ET = {rfq_audit.get('nfl_priced_tickets_excl_nov2829_et')} (before exclusion {rfq_audit.get('nfl_priced_tickets')}).")
L.append(f"- Combo price / product(leg yes_ask): median={fnum(rfq_audit.get('median_ratio'),4)} (q25={fnum(rfq_audit.get('ratio_q25'),4)}, q75={fnum(rfq_audit.get('ratio_q75'),4)}); geometric per-leg cut median={fnum(rfq_audit.get('median_per_leg_cut'),4)}; 2-leg cut median={fnum(rfq_audit.get('median_2leg_cut'),4)} (q25={fnum(rfq_audit.get('two_leg_cut_q25'),4)}, q75={fnum(rfq_audit.get('two_leg_cut_q75'),4)}).")
L.append(f"- Stress cuts used in JSON: none={rfq_cut_stress['none']}, empirical_2leg={fnum(rfq_cut_stress['empirical_2leg'],4)}, constant 1.0854 per-leg squared={fnum(rfq_cut_stress['const_1p0854_per_leg_sq'],4)}, raw median ratio={fnum(rfq_cut_stress['raw_median_ratio'],4)}.\n")

L.append("## F3 Dec-2026 Real-Ask Coverage Audit\n")
qtl = f3_audit.get("quote_time_log_global", {})
L.append(f"- Global `quote_time_log`: rows={qtl.get('rows')}, tickers={qtl.get('tickers')}, ET dates={qtl.get('et_dates')}, Nov 28-29 ET rows={qtl.get('nov2829_rows')}; global 15+ dates / 23k+ leg gate={f3_audit.get('f3_full_coverage_gate_global_15dates_23klegs')}.")
def jstr(x):
    return json.dumps(sanitize(x), allow_nan=False)


L.append(f"- NFL series in quote_time_log: {jstr(f3_audit.get('quote_time_log_nfl_by_series'))}; NFL player-prop quote rows={f3_audit.get('nfl_player_prop_quote_rows')}; NFL quote ET dates (excl Nov 28-29)={f3_audit.get('nfl_quote_et_dates_excl_nov2829')}.")
L.append(f"- `results.jsonl`: rows={f3_audit.get('results_jsonl', {}).get('rows')}, NFL rows={f3_audit.get('results_jsonl', {}).get('nfl_rows')}, NFL settled yes/no={f3_audit.get('results_jsonl', {}).get('nfl_settled_yes_no')}.")
L.append(f"- Derived kalshi_2026 NFL player props: {jstr(f3_audit.get('derived_kalshi_2026_props_total'))}; by market={jstr(f3_audit.get('derived_kalshi_2026_props_by_market'))}.")
L.append(f"- **F3 certifiable={f3_certifiable}; Kalshi-mid NFL prop baseline available=False.** No 15+ ET-date settled NFL player-prop real-ask panel exists; no F3 taker ROI or Kalshi-mid comparison can be constructed.\n")

L.append("## Maker Fill-Conditional Simulation Check (CoS-064 Guardrail 3)\n")
L.append(f"- `maker_fill_simulator.py` standardize_shadow_cache on `fbq404_work/shadow_sim.parquet`: total rows={maker_audit.get('rows_total')}, sport counts={jstr(maker_audit.get('sport_counts'))}, slate dates={maker_audit.get('slate_dates_total')}, NFL rows={maker_audit.get('nfl_rows')}, NFL dates={maker_audit.get('nfl_dates')}.")
L.append(f"- Maker gate eligible={maker_audit.get('maker_gate_eligible')}; diagnostic only, no maker ROI/adverse-selection claim possible.\n")

L.append("## Frozen Evaluator & Blind Recompute (Primary RES_FULL pooled F1+F2 OOS)\n")
if frozen_result.get("ran"):
    fm = frozen_result["metrics"]
    L.append(f"- `frozen_evaluator.py` on `fbq617_nfl_script_correlation_sgp_preds.parquet`: n={fm.get('n')}, hit_rate={fnum(fm.get('hit_rate'),4)}, brier_model={fnum(fm.get('brier_model'),4)}, log_loss={fnum(fm.get('log_loss'),4)}, ece_10bin={fnum(fm.get('ece_10bin'),4)}, roi_pre_fee={fpct(fm.get('roi_pre_fee'))}, roi_post_fee={fpct(fm.get('roi_post_fee'))}, cluster95={fm.get('roi_post_fee_boot95_cluster')}.")
    L.append("- Note: frozen evaluator `p_market` is the executable combo ask, so its brier_market is an ask-price Brier, not B1_market_close. B1 comparisons are the formal walk-forward cells above.")
else:
    L.append(f"- frozen_evaluator did not run ({frozen_result.get('error', frozen_result.get('returncode'))}).")
if blind_result.get("ran"):
    L.append(f"- `blind_recompute.py` claims path `frozen_evaluator_claims`: result={blind_result.get('result')}, promotion_edge={blind_result.get('promotion_edge')}, n_recomputed={blind_result.get('n_recomputed')}, blocks={blind_result.get('blocks')}.")
else:
    L.append(f"- blind_recompute did not run ({blind_result.get('error', blind_result.get('returncode'))}).")
L.append("")

L.append("## Why It Missed / Next Hypothesis\n")
L.append("- **Mechanism check:** empirical pair correlation/lift and the copula/feature models are measured in the descriptive table and walk-forward cells above; any positive lift must clear both B1 probability loss and the empirical RFQ cut + taker fee.")
L.append("- **Why it missed (or cannot certify):** the mandatory dual-baseline gate fails structurally because no NFL player-prop Kalshi mid or real-ask F3 panel exists locally; only NFL game lines and unsettled derived props exist. Historically, pair families must beat the real-vig market close on Brier/log-loss in both folds with clustered BH q<=0.05 and still clear the combo RFQ tax.")
L.append("- **Next hypothesis:** re-test when a 15+ ET-date settled NFL player-prop Kalshi quote panel with real asks/mids is captured, and evaluate the favored-spread/underdog-WR and favored-spread/lead-RB pairs against live Kalshi combo quotes rather than modeled products.\n")

L.append("## Artifacts\n")
L.append("- `research/freebuff_runs/fbq617_nfl_script_correlation_sgp.py`")
L.append("- `research/freebuff_runs/fbq617_nfl_script_correlation_sgp.json`")
L.append("- `research/freebuff_runs/fbq617_nfl_script_correlation_sgp.md`")
L.append("- `research/freebuff_runs/fbq617_nfl_script_correlation_sgp_preds.parquet`")
L.append("- Appended 5-line verified summary to `research/freebuff_runs/MASTER_FINDINGS.md`.\n")

with open(OUT_MD, "w", encoding="utf-8") as fh:
    fh.write("\n".join(L))
log(f"wrote {OUT_JSON.name} and {OUT_MD.name}")

# verify study evidence
verify_result = {"ran": False}
if VERIFY.exists():
    try:
        r = subprocess.run([sys.executable, str(VERIFY), str(OUT_MD), "--quiet"],
                           cwd=str(ROOT), capture_output=True, text=True)
        verify_result = {"ran": True, "returncode": r.returncode}
        log(f"verify_study_evidence rc={r.returncode}")
    except Exception as e:
        verify_result["error"] = f"{type(e).__name__}: {e}"

result["verify_study_evidence"] = verify_result
write_json(OUT_JSON, result)

# append 5-line summary to MASTER_FINDINGS only if verified
if MASTER.exists() and verify_result.get("returncode") == 0:
    try:
        txt = MASTER.read_text(encoding="utf-8")
        if "FBQ-617" not in txt:
            f1 = fold_summaries.get("F1", {})
            f2 = fold_summaries.get("F2", {})
            v1 = f1.get("variants", {}).get("RES_FULL", {})
            v2 = f2.get("variants", {}).get("RES_FULL", {})
            lines = [
                "",
                "## FBQ-617 verified summary (2026-12-25)",
                f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}; NFL game-script conditional correlation SGPs: Fav Spread + Opp WR Over, Fav Spread + Fav RB Over, Dog ML + Dog RB Over; no live wiring).",
                f"2. **Data/coverage:** prop main-line real-vig rows={len(prop):,}; pair panel={len(panel):,} rows across {panel['gid'].nunique()} games / {panel['date_et'].nunique()} ET dates / families={panel['family'].nunique()}; Nov 28-29 excluded; translated_main_fair used=0; PBP {coverage['pbp_seasons']} ({coverage['pbp_games']} games).",
                f"3. **F1/F2 OOS vs B1_market_close:** F1 n={f1.get('n_test_pairs')} dBrier={fnum(v1.get('delta_brier'),5)} dLL={fnum(v1.get('delta_logloss'),5)}; F2 n={f2.get('n_test_pairs')} dBrier={fnum(v2.get('delta_brier'),5)} dLL={fnum(v2.get('delta_logloss'),5)}; strict B1-beating variants={[k for k,v in strict_variant_pass.items() if v]}; formal={len(formal_cells)}, BH-positive cells={len(hist_sig)+len(roi_sig)}.",
                f"4. **F3/RFQ/maker:** quote_time_log global {qtl.get('rows')} rows / {qtl.get('et_dates')} ET dates but NFL prop quote rows={f3_audit.get('nfl_player_prop_quote_rows')}, results NFL rows={f3_audit.get('results_jsonl', {}).get('nfl_rows')}, derived kalshi_2026 props unsettled -> F3 certifiable=False, Kalshi-mid unavailable; NFL RFQ priced tickets={rfq_audit.get('nfl_priced_tickets_excl_nov2829_et')} median 2-leg cut={fnum(rfq_cut_2leg,4)}; shadow_sim NFL rows={maker_audit.get('nfl_rows')} (diagnostic only).",
                "5. **Artifacts:** fbq617_nfl_script_correlation_sgp.md/.json/.py/_preds.parquet; frozen_evaluator rc=" + str(frozen_result.get("returncode")) + ", blind_recompute=" + str(blind_result.get("result")) + ", verify_study_evidence=PASS (exit 0).",
            ]
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")
            log("appended 5-line FBQ-617 summary to MASTER_FINDINGS.md")
        else:
            log("MASTER_FINDINGS.md already has FBQ-617 marker; skipped append")
    except Exception as e:
        log(f"MASTER append error: {e}")
else:
    log("MASTER append skipped (verify not PASS or missing)")

log(f"DONE verdict={verdict} json={OUT_JSON} md={OUT_MD} preds={OUT_PREDS}")
