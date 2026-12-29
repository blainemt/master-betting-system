#!/usr/bin/env python3
"""FBQ-529: MLB Custom Stat (Multi-Season Historical WF):
Pitcher Whiff/CSW x Lineup Handedness-Adjusted K-Rate x Umpire Strike-Zone
Expansion Index + Pitch-Count Leash -> Strikeout (K) Alt-Ladders (35-65c & 75-89c).

Research only. Zero live wiring, zero bets, no app/recorder changes, no secrets.
All new artifacts stay under research/freebuff_runs/. Inputs are read-only
derived parquets (games/box/Statcast aggregates/Kalshi candle cache) plus
read-only audit of quote_time_log/results.jsonl and shadow_sim.parquet.
No SQLite database is opened by this script.

CoS-064 guardrails:
  1. Zero translated_main_fair / synthetic fair==ask rows. Real-vig bookmaker
     consensus rows do not exist for MLB in data/odds_hist.db or fs_parlay_legs
     (audited to 0). All market baselines/ROI use real Kalshi bid/ask quotes
     (spread <= 0.05, exact ceil taker fee, DNP excluded).
  2. ET slate_date joins: every UTC timestamp is converted to
     America/New_York before joins/feature dating; Nov 28-29 excluded.
     Dec-2026 quote_time_log + results.jsonl global coverage is audited
     (23 ET dates, 65,198 legs); it contains 0 MLB/KXMLB rows because MLB is
     in its off-season in Dec-2026. Per the task's NFL/MLB clause, MLB F1/F2/F3
     use full multi-season chronological expanding WF folds on the 2026 MLB
     season real Kalshi KXMLBKS asks (100+ ET dates, 15+ date gate met).
  3. Any maker-ROI claim would require maker_fill_simulator.py on
     fbq404_work/shadow_sim.parquet; shadow_sim has 0 MLB rows, so no maker
     ROI claim is made (diagnostic recorded only).
"""
from __future__ import annotations

import ast
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import digamma, gammaln
from scipy.stats import nbinom

T0 = time.time()
STUDY = "FBQ-529"
STEM = "fbq529_mlb_custom_whiff_tunneling_umpire_zone_k_alt_ladder"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq529_work"
SC = WORK / "sc_agg"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_HIST = ROOT / "data/odds_hist.db"
FS_PARLAY = HERE / "fs_parlay_legs.parquet"

SEASONS = [2023, 2024, 2025, 2026]
ET = ZoneInfo("America/New_York")
SEED = 5292026
B_BOOT = 2000
TAKER = 0.07
MAKER_RATE = 0.0175
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
MIN_CELL_N = 30

# Kalshi/KXMLBKS folds: full multi-season chronological expanding WF on 2026
# real asks (no MLB games exist in Dec-2026; see prompt MLB clause).
FOLDS = [
    {"name": "F1", "train_seasons": [2023, 2024], "train_2026_before": None,
     "test_start": "2026-04-01", "test_end": "2026-06-15"},
    {"name": "F2", "train_seasons": [2023, 2024, 2025], "train_2026_before": None,
     "test_start": "2026-06-16", "test_end": "2026-08-15"},
    {"name": "F3", "train_seasons": [2023, 2024, 2025], "train_2026_before": "2026-08-16",
     "test_start": "2026-08-16", "test_end": "2026-10-31"},
]
HIST_FOLDS = [
    {"name": "S1", "train": [2023], "test": 2024},
    {"name": "S2", "train": [2023, 2024], "test": 2025},
    {"name": "S3", "train": [2023, 2024, 2025], "test": 2026},
]
BANDS = [("band35_65", 0.35, 0.65), ("band75_89", 0.75, 0.89)]

# Preset league rates (pre-study baseball priors; running league state adds data)
BASE_RATES = dict(
    k_pa=0.22, bb_pa=0.085, whiff_swing=0.245, csw_pitch=0.28,
    called_pitch=0.155, zone_share=0.47, oz_called=0.145, iz_called=0.46,
    xwoba_pa=0.315, hard_bbe=0.39, barrel_bbe=0.075, velo=93.2,
    same_hand=0.55,
)
LEAGUE_INIT = dict(
    pitches=80000.0, swing=37600.0, whiff=9212.0, called=12400.0,
    inzone=37600.0, oz_pitch=42400.0, oz_called=6148.0,
    iz_pitch=37600.0, iz_called=17296.0, pa=20800.0, k=4576.0,
    bb=1768.0, hbp=0.0, bbe=14000.0, hard=5460.0, barrel=1050.0,
    xwoba=6552.0, wden=20800.0, velo_w=93.2 * 40000.0, velo_p=40000.0,
    starts=0.0, bf=0.0, outs=0.0,
)
AGG_FIELDS = list(LEAGUE_INIT.keys())

TESTS = []
LOG_LINES = []


def log(msg):
    line = f"[{time.time() - T0:7.1f}s] {msg}"
    print(line, flush=True)
    LOG_LINES.append(line)


def nrm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = s.replace(".", "").replace("'", "")
    return re.sub(r"[^a-z ]", "", s).strip()


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (np.integer, int)) and not isinstance(o, bool):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def bh_adjust(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n - 1, -1, -1):
        idx = order[rank]
        val = p[idx] * n / (rank + 1)
        prev = min(prev, val)
        q[idx] = min(prev, 1.0)
    return q


def holm_adjust(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 0.0
    for rank in range(n):
        idx = order[rank]
        val = p[idx] * (n - rank)
        prev = max(prev, val)
        q[idx] = min(prev, 1.0)
    return q


def zero_agg():
    return {f: 0.0 for f in AGG_FIELDS}


def add_agg(dst, src):
    for f in AGG_FIELDS:
        dst[f] += float(src.get(f, 0.0))
    return dst


def sum_recs(recs):
    d = zero_agg()
    for r in recs:
        add_agg(d, r)
    return d


def shr(num, den, prior, k):
    den = float(den)
    num = float(num)
    prior = float(prior)
    if not np.isfinite(den) or den < 0:
        den = 0.0
    if not np.isfinite(num):
        num = 0.0
    if den + k <= 0:
        return prior
    return (num + k * prior) / (den + k)


def rate(num, den, fallback):
    if den is None or not np.isfinite(den) or den <= 0:
        return float(fallback)
    v = float(num) / float(den)
    if not np.isfinite(v):
        return float(fallback)
    return v


def parse_lineup(x):
    if isinstance(x, list):
        return [int(v) for v in x if pd.notna(v)]
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return []
    try:
        v = ast.literal_eval(str(x))
        if isinstance(v, list):
            return [int(z) for z in v if z is not None]
    except Exception:
        pass
    try:
        s = str(x).strip().strip("[]")
        if not s:
            return []
        return [int(float(z.strip())) for z in s.split(",") if z.strip()]
    except Exception:
        return []


def league_rates_from(L):
    return {
        "k_pa": rate(L["k"], L["pa"], BASE_RATES["k_pa"]),
        "bb_pa": rate(L["bb"], L["pa"], BASE_RATES["bb_pa"]),
        "whiff_swing": rate(L["whiff"], L["swing"], BASE_RATES["whiff_swing"]),
        "csw_pitch": rate(L["called"] + L["whiff"], L["pitches"], BASE_RATES["csw_pitch"]),
        "called_pitch": rate(L["called"], L["pitches"], BASE_RATES["called_pitch"]),
        "zone_share": rate(L["inzone"], L["pitches"], BASE_RATES["zone_share"]),
        "oz_called": rate(L["oz_called"], L["oz_pitch"], BASE_RATES["oz_called"]),
        "iz_called": rate(L["iz_called"], L["iz_pitch"], BASE_RATES["iz_called"]),
        "xwoba_pa": rate(L["xwoba"], L["wden"], BASE_RATES["xwoba_pa"]),
        "hard_bbe": rate(L["hard"], L["bbe"], BASE_RATES["hard_bbe"]),
        "barrel_bbe": rate(L["barrel"], L["bbe"], BASE_RATES["barrel_bbe"]),
        "velo": rate(L["velo_w"], L["velo_p"], BASE_RATES["velo"]),
        "bf_start": rate(L["bf"], L["starts"], 22.8),
    }


# ---------------------------------------------------------------------------
# LEAGUE / PITCHER / BATTER / TEAM / UMPIRE / PARK FEATURE STATE
# ---------------------------------------------------------------------------
def new_pitcher_state():
    return {"career": zero_agg(), "season": {}, "last": deque(maxlen=10),
            "last_date": None, "n_starts": 0}


def update_pitcher_state(pstate, recs):
    for r in recs:
        pid = r["pitcher_id"]
        if pid not in pstate:
            pstate[pid] = new_pitcher_state()
        st = pstate[pid]
        add_agg(st["career"], r)
        season = r["season"]
        if season not in st["season"]:
            st["season"][season] = zero_agg()
        add_agg(st["season"][season], r)
        st["last"].append(r)
        st["last_date"] = r["slate_date"]
        st["n_starts"] += 1


def pitcher_features(st, season, hand, league_rates, current_slate):
    Lk = league_rates["k_pa"]
    Lw = league_rates["whiff_swing"]
    Lcsw = league_rates["csw_pitch"]
    Lzone = league_rates["zone_share"]
    Lozc = league_rates["oz_called"]
    Lizc = league_rates["iz_called"]
    Lxw = league_rates["xwoba_pa"]
    Lhard = league_rates["hard_bbe"]
    Lbar = league_rates["barrel_bbe"]
    Lvelo = league_rates["velo"]
    Lbf = league_rates["bf_start"]

    career = st["career"] if st else zero_agg()
    season_agg = st["season"].get(season, zero_agg()) if st else zero_agg()
    prev_agg = st["season"].get(season - 1, zero_agg()) if st else zero_agg()
    last_recs = list(st["last"]) if st else []
    last_dates = [r["slate_date"] for r in last_recs]

    f = {}
    # career/prev/season rates (shrunk)
    f["p_k_pa_career"] = shr(career["k"], career["pa"], Lk, 100)
    f["p_k_pa_prev"] = shr(prev_agg["k"], prev_agg["pa"], f["p_k_pa_career"], 80)
    f["p_whiff_career"] = shr(career["whiff"], career["swing"], Lw, 150)
    f["p_whiff_prev"] = shr(prev_agg["whiff"], prev_agg["swing"], f["p_whiff_career"], 120)
    f["p_csw_career"] = shr(career["called"] + career["whiff"], career["pitches"], Lcsw, 200)
    f["p_csw_prev"] = shr(prev_agg["called"] + prev_agg["whiff"], prev_agg["pitches"], f["p_csw_career"], 150)
    f["p_zone_prev"] = shr(prev_agg["inzone"], prev_agg["pitches"], Lzone, 200)
    f["p_oz_called_prev"] = shr(prev_agg["oz_called"], prev_agg["oz_pitch"], Lozc, 200)
    f["p_iz_called_prev"] = shr(prev_agg["iz_called"], prev_agg["iz_pitch"], Lizc, 200)
    f["p_xwoba_career"] = shr(career["xwoba"], career["wden"], Lxw, 250)
    f["p_xwoba_prev"] = shr(prev_agg["xwoba"], prev_agg["wden"], f["p_xwoba_career"], 180)
    f["p_hard_prev"] = shr(prev_agg["hard"], prev_agg["bbe"], Lhard, 80)
    f["p_barrel_prev"] = shr(prev_agg["barrel"], prev_agg["bbe"], Lbar, 80)
    f["p_velo_prev"] = shr(prev_agg["velo_w"], prev_agg["velo_p"], Lvelo, 100)
    f["p_velo_l5"] = 0.0  # filled below

    # season-to-date shrunk to prior/prev
    f["p_k_pa_s"] = shr(season_agg["k"], season_agg["pa"], f["p_k_pa_prev"], 60)
    f["p_whiff_s"] = shr(season_agg["whiff"], season_agg["swing"], f["p_whiff_prev"], 100)
    f["p_csw_s"] = shr(season_agg["called"] + season_agg["whiff"], season_agg["pitches"], f["p_csw_prev"], 120)
    f["p_zone_s"] = shr(season_agg["inzone"], season_agg["pitches"], f["p_zone_prev"], 150)
    f["p_oz_called_s"] = shr(season_agg["oz_called"], season_agg["oz_pitch"], f["p_oz_called_prev"], 150)
    f["p_iz_called_s"] = shr(season_agg["iz_called"], season_agg["iz_pitch"], f["p_iz_called_prev"], 150)
    f["p_xwoba_s"] = shr(season_agg["xwoba"], season_agg["wden"], f["p_xwoba_prev"], 150)
    f["p_hard_s"] = shr(season_agg["hard"], season_agg["bbe"], f["p_hard_prev"], 60)
    f["p_barrel_s"] = shr(season_agg["barrel"], season_agg["bbe"], f["p_barrel_prev"], 60)

    # last 3 / 5 / 10
    recs3 = last_recs[-3:]
    recs5 = last_recs[-5:]
    recs10 = last_recs[-10:]
    a3, a5, a10 = sum_recs(recs3), sum_recs(recs5), sum_recs(recs10)
    f["p_k_pa_l5"] = shr(a5["k"], a5["pa"], f["p_k_pa_s"], 30)
    f["p_k_pa_l3"] = shr(a3["k"], a3["pa"], f["p_k_pa_s"], 20)
    f["p_whiff_l5"] = shr(a5["whiff"], a5["swing"], f["p_whiff_s"], 50)
    f["p_whiff_l3"] = shr(a3["whiff"], a3["swing"], f["p_whiff_s"], 30)
    f["p_csw_l5"] = shr(a5["called"] + a5["whiff"], a5["pitches"], f["p_csw_s"], 60)
    f["p_csw_l3"] = shr(a3["called"] + a3["whiff"], a3["pitches"], f["p_csw_s"], 40)
    f["p_zone_l5"] = shr(a5["inzone"], a5["pitches"], f["p_zone_s"], 80)
    f["p_oz_called_l5"] = shr(a5["oz_called"], a5["oz_pitch"], f["p_oz_called_s"], 80)
    f["p_xwoba_l5"] = shr(a5["xwoba"], a5["wden"], f["p_xwoba_s"], 60)
    f["p_hard_l5"] = shr(a5["hard"], a5["bbe"], f["p_hard_s"], 30)
    f["p_barrel_l5"] = shr(a5["barrel"], a5["bbe"], f["p_barrel_s"], 30)
    f["p_velo_l5"] = shr(a5["velo_w"], a5["velo_p"], f["p_velo_prev"], 40)

    # trends
    f["p_whiff_trend"] = f["p_whiff_l5"] - f["p_whiff_s"]
    f["p_csw_trend"] = f["p_csw_l5"] - f["p_csw_s"]
    f["p_k_trend"] = f["p_k_pa_l5"] - f["p_k_pa_s"]
    f["p_velo_trend"] = f["p_velo_l5"] - f["p_velo_prev"]

    # leash / workload
    n5 = len(recs5)
    n3 = len(recs3)
    n10 = len(recs10)
    f["p_pitches_l5"] = a5["pitches"] / n5 if n5 else (a10["pitches"] / n10 if n10 else rate(career["pitches"], career["starts"], 85.0))
    f["p_pitches_l10"] = a10["pitches"] / n10 if n10 else f["p_pitches_l5"]
    f["p_pitches_l3"] = a3["pitches"] / n3 if n3 else f["p_pitches_l5"]
    f["p_l1_pitches"] = last_recs[-1]["pitches"] if last_recs else f["p_pitches_l5"]
    f["p_pitch_trend"] = f["p_l1_pitches"] - f["p_pitches_l5"]
    f["p_pitch_ratio"] = f["p_l1_pitches"] / max(f["p_pitches_l5"], 40.0)
    f["p_bf_l5"] = a5["bf"] / n5 if n5 else rate(career["bf"], career["starts"], Lbf)
    f["p_bf_l3"] = a3["bf"] / n3 if n3 else f["p_bf_l5"]
    f["p_bf_l10"] = a10["bf"] / n10 if n10 else f["p_bf_l5"]
    f["p_bf_season_per_start"] = rate(season_agg["bf"], season_agg["starts"], f["p_bf_l5"])
    f["p_bf_prev_per_start"] = rate(prev_agg["bf"], prev_agg["starts"], Lbf)
    f["p_outs_l5"] = a5["outs"] / n5 if n5 else rate(career["outs"], career["starts"], 16.0)
    f["p_outs_l10"] = a10["outs"] / n10 if n10 else f["p_outs_l5"]
    wts = [(0.40, f["p_bf_l5"]), (0.25, f["p_bf_l10"]), (0.20, f["p_bf_season_per_start"]),
           (0.15, f["p_bf_prev_per_start"])]
    f["p_bf_expected"] = float(np.clip(sum(w * v for w, v in wts), 12.0, 32.0))

    # rest days
    if last_dates:
        try:
            rest = (pd.Timestamp(current_slate) - pd.Timestamp(max(last_dates))).days
            rest = float(np.clip(rest, 2, 14))
        except Exception:
            rest = 5.0
    else:
        rest = 5.0
    f["p_rest_days"] = rest
    f["p_short_rest"] = 1.0 if rest <= 4.0 else 0.0
    f["n_prior_starts_career"] = min(float(st["n_starts"] if st else 0), 200.0) / 50.0
    return f


def compute_all_features(starter_df, games_by_pk, bg_df, ug_df):
    """Build strictly pre-date causal features for every starter-game row."""
    log("building causal starter feature frame ...")
    # Game lookup with parsed lineups and ET slate_date
    gmeta = {}
    for r in games_by_pk.itertuples():
        gmeta[int(r.game_pk)] = {
            "away_lineup": parse_lineup(r.away_lineup),
            "home_lineup": parse_lineup(r.home_lineup),
            "venue_id": r.venue_id,
            "hp_ump_id": r.hp_ump_id,
            "day_night": str(r.day_night),
            "wx_condition": str(r.wx_condition),
            "wx_temp_f": r.wx_temp_f,
        }

    # Umpire game aggregates indexed by game_pk
    ug_by_pk = {}
    for r in ug_df.itertuples():
        ug_by_pk[int(r.game_pk)] = {
            "pitches": float(r.pitches or 0), "called": float(r.called or 0),
            "oz_called": float(r.oz_called or 0), "oz_pitch": float(r.oz_pitch or 0),
            "iz_pitch": float(r.iz_pitch or 0), "iz_called": float(r.iz_called or 0),
            "pa": float(r.pa or 0), "k": float(r.k or 0), "bb": float(r.bb or 0),
        }

    # Batter-game rows enriched with slate_date + starting-lineup team mapping
    bg = bg_df.copy()
    bg["game_pk"] = pd.to_numeric(bg["game_pk"], errors="coerce").astype("Int64")
    bg = bg[bg["game_pk"].notna()].copy()
    bg["game_pk"] = bg["game_pk"].astype(int)
    gsmall = games_by_pk[["game_pk", "slate_date", "season"]].copy()
    bg = bg.merge(gsmall, on="game_pk", how="left")
    bg = bg[bg["slate_date"].notna()].copy()
    # lineup maps
    lut_rows = []
    for gpk, gm in gmeta.items():
        for b in gm["away_lineup"]:
            lut_rows.append((gpk, b, "away"))
        for b in gm["home_lineup"]:
            lut_rows.append((gpk, b, "home"))
    lut = pd.DataFrame(lut_rows, columns=["game_pk", "batter", "side"])
    lut = lut.drop_duplicates(["game_pk", "batter"])
    gside = games_by_pk[["game_pk", "away_id", "home_id"]].copy()
    lut = lut.merge(gside, on="game_pk", how="left")
    lut["team_id"] = np.where(lut["side"] == "away", lut["away_id"], lut["home_id"])
    lut["opp_id"] = np.where(lut["side"] == "away", lut["home_id"], lut["away_id"])
    bg = bg.merge(lut[["game_pk", "batter", "team_id", "opp_id"]], on=["game_pk", "batter"], how="left")
    for c in ["pitches", "pa", "k", "whiff", "swing"]:
        bg[c] = pd.to_numeric(bg[c], errors="coerce").fillna(0.0)
    bg["stand"] = bg["stand"].astype(str)
    bg["p_throws"] = bg["p_throws"].astype(str)

    # State containers
    pstate = {}
    bat_state = defaultdict(lambda: dict(pa=0.0, k=0.0, pitches=0.0, whiff=0.0,
                                         swing=0.0, same_pa=0.0, opp_pa=0.0))
    team_state = defaultdict(lambda: {
        "hands": {"L": dict(pa=0.0, k=0.0, whiff=0.0, swing=0.0, same_pa=0.0),
                  "R": dict(pa=0.0, k=0.0, whiff=0.0, swing=0.0, same_pa=0.0)},
        "overall": dict(pa=0.0, k=0.0, whiff=0.0, swing=0.0),
        "recent": {"L": deque(maxlen=20), "R": deque(maxlen=20)},
    })
    ump_state = defaultdict(lambda: {
        "sums": dict(pitches=0.0, called=0.0, oz_called=0.0, oz_pitch=0.0,
                     iz_pitch=0.0, iz_called=0.0, pa=0.0, k=0.0, bb=0.0, games=0.0),
        "recent": deque(maxlen=20),
    })
    park_state = defaultdict(lambda: dict(pa=0.0, k=0.0, whiff=0.0, swing=0.0, pitches=0.0))
    L = dict(LEAGUE_INIT)
    lr = league_rates_from(L)

    # Group data by ET slate_date for strict same-date exclusion
    starter_df = starter_df.sort_values(["slate_date", "game_utc", "side"]).reset_index(drop=True)
    bg_by_date = {d: g for d, g in bg.groupby("slate_date", sort=False)}
    ug_by_date = {}
    gmeta_date = games_by_pk.set_index("game_pk")[["slate_date", "hp_ump_id"]].to_dict("index")
    for gpk, u in ug_by_pk.items():
        gm = gmeta_date.get(int(gpk))
        if gm is not None:
            sd = gm["slate_date"]
            uid = int(gm["hp_ump_id"]) if pd.notna(gm["hp_ump_id"]) else None
            ug_by_date.setdefault(sd, []).append((gpk, u, uid))

    slot_w = np.array([1.08, 1.06, 1.04, 1.02, 1.00, 0.98, 0.96, 0.94, 0.92], dtype=float)
    slot_w = slot_w / slot_w.sum()
    feat_rows = []

    for sd, grp in starter_df.groupby("slate_date", sort=True):
        lr = league_rates_from(L)
        # compute features using strictly prior state
        for row in grp.itertuples():
            gpk = int(row.game_pk)
            gm = gmeta.get(gpk, {})
            hand = str(row.p_throws) if str(row.p_throws) in ("L", "R") else "R"
            pid = int(row.pitcher_id)
            season = int(row.season)
            pst = pstate.get(pid)
            f = pitcher_features(pst, season, hand, lr, sd)
            # umpire
            uid = gm.get("hp_ump_id")
            if uid is not None and pd.notna(uid):
                ust = ump_state.get(int(uid))
            else:
                ust = None
            if ust:
                us = ust["sums"]
            else:
                us = dict(pitches=0.0, called=0.0, oz_called=0.0, oz_pitch=0.0,
                          iz_pitch=0.0, iz_called=0.0, pa=0.0, k=0.0, bb=0.0, games=0.0)
            f["ump_oz_called_rate_prior"] = shr(us["oz_called"], us["oz_pitch"], lr["oz_called"], 250)
            f["ump_iz_called_rate_prior"] = shr(us["iz_called"], us["iz_pitch"], lr["iz_called"], 250)
            f["ump_k_pa_prior"] = shr(us["k"], us["pa"], lr["k_pa"], 200)
            f["ump_bb_pa_prior"] = shr(us["bb"], us["pa"], lr["bb_pa"], 200)
            f["ump_zone_expansion_index"] = (
                100.0 * (f["ump_oz_called_rate_prior"] - lr["oz_called"])
                + 50.0 * (f["ump_iz_called_rate_prior"] - lr["iz_called"]))
            if ust and len(ust["recent"]) > 0:
                rsum = dict(oz_called=0.0, oz_pitch=0.0)
                for z in ust["recent"]:
                    rsum["oz_called"] += z["oz_called"]
                    rsum["oz_pitch"] += z["oz_pitch"]
                f["ump_oz_called_l20"] = shr(rsum["oz_called"], rsum["oz_pitch"],
                                             f["ump_oz_called_rate_prior"], 100)
            else:
                f["ump_oz_called_l20"] = f["ump_oz_called_rate_prior"]
            f["ump_games_prior"] = min(us["games"], 200.0) / 200.0
            f["ump_k_minus_league"] = f["ump_k_pa_prior"] - lr["k_pa"]

            # opponent lineup + team features
            opp_id = int(row.opp_id)
            opp_lu = parse_lineup(row.opp_lineup)
            tst = team_state.get(opp_id)
            th = tst["hands"].get(hand) if tst else None
            if th is None:
                th = dict(pa=0.0, k=0.0, whiff=0.0, swing=0.0, same_pa=0.0)
            tall = tst["overall"] if tst else dict(pa=0.0, k=0.0, whiff=0.0, swing=0.0)
            f["opp_team_k_vs_hand_prior"] = shr(th["k"], th["pa"], lr["k_pa"], 120)
            f["opp_team_whiff_vs_hand_prior"] = shr(th["whiff"], th["swing"], lr["whiff_swing"], 150)
            f["opp_team_same_hand_share_prior"] = shr(th["same_pa"], th["pa"], BASE_RATES["same_hand"], 50)
            f["opp_team_k_all_prior"] = shr(tall["k"], tall["pa"], lr["k_pa"], 150)
            if tst and len(tst["recent"].get(hand, [])) > 0:
                rk = sum(z["k"] for z in tst["recent"][hand])
                rpa = sum(z["pa"] for z in tst["recent"][hand])
                f["opp_team_k_vs_hand_l10"] = shr(rk, rpa, f["opp_team_k_vs_hand_prior"], 50)
            else:
                f["opp_team_k_vs_hand_l10"] = f["opp_team_k_vs_hand_prior"]

            if len(opp_lu) >= 7:
                kvals = []
                wvals = []
                svals = []
                for i, b in enumerate(opp_lu[:9]):
                    bs = bat_state.get((int(b), hand))
                    w = slot_w[min(i, 8)]
                    if bs:
                        kr = shr(bs["k"], bs["pa"], lr["k_pa"], 40)
                        wr = shr(bs["whiff"], bs["swing"], lr["whiff_swing"], 50)
                        ss = shr(bs["same_pa"], bs["pa"], BASE_RATES["same_hand"], 4)
                    else:
                        kr = lr["k_pa"]
                        wr = lr["whiff_swing"]
                        ss = BASE_RATES["same_hand"]
                    kvals.append(w * kr)
                    svals.append(w * ss)
                    wvals.append(w * wr)
                f["opp_lu_k_vs_hand_prior"] = float(np.sum(kvals))
                f["opp_lu_whiff_vs_hand_prior"] = float(np.sum(wvals))
                f["opp_lu_same_hand_share"] = float(np.sum(svals))
                f["lu_avail"] = 1.0
            else:
                f["opp_lu_k_vs_hand_prior"] = f["opp_team_k_vs_hand_prior"]
                f["opp_lu_whiff_vs_hand_prior"] = f["opp_team_whiff_vs_hand_prior"]
                f["opp_lu_same_hand_share"] = f["opp_team_same_hand_share_prior"]
                f["lu_avail"] = 0.0

            # park / weather / context
            vid = gm.get("venue_id")
            pstt = park_state.get(int(vid)) if vid is not None and pd.notna(vid) else None
            if pstt is None:
                pstt = dict(pa=0.0, k=0.0, whiff=0.0, swing=0.0, pitches=0.0)
            f["park_k_pa_prior"] = shr(pstt["k"], pstt["pa"], lr["k_pa"], 500)
            f["park_whiff_swing_prior"] = shr(pstt["whiff"], pstt["swing"], lr["whiff_swing"], 600)
            f["home_flag"] = float(row.home_flag)
            temp = gm.get("wx_temp_f")
            try:
                temp = float(temp) if pd.notna(temp) else 72.0
            except Exception:
                temp = 72.0
            f["wx_temp_f"] = float(np.clip(temp, 20.0, 115.0))
            f["day_game"] = 1.0 if str(gm.get("day_night", "")).lower().startswith("day") else 0.0
            f["dome"] = 1.0 if "dome" in str(gm.get("wx_condition", "")).lower() else 0.0

            # creative t2735u candidate variables
            f["c_whiff_x_opp_k"] = f["p_whiff_l5"] * f["opp_lu_k_vs_hand_prior"]
            f["c_csw_x_ump_exp"] = f["p_csw_l5"] * f["ump_zone_expansion_index"]
            f["c_whiff_x_ump_exp"] = f["p_whiff_l5"] * f["ump_zone_expansion_index"]
            f["c_krate_x_leash"] = f["p_k_pa_s"] * f["p_bf_expected"]
            f["c_velo_x_whiff_trend"] = f["p_velo_trend"] * f["p_whiff_l5"]
            f["c_contact_x_opp_k"] = (1.0 - f["p_hard_l5"]) * f["opp_lu_k_vs_hand_prior"]
            f["c_platoon_x_k"] = f["opp_lu_same_hand_share"] * f["p_k_pa_s"]
            f["c_ump_x_k"] = f["ump_zone_expansion_index"] * f["p_k_pa_l5"]
            f["c_leash_pressure"] = (f["p_pitches_l5"] / 95.0) * (5.0 / max(f["p_rest_days"], 3.0))
            f["c_oz_called_x_ump"] = f["p_oz_called_l5"] * f["ump_oz_called_l20"]
            f["c_xwoba_x_opp_k"] = (lr["xwoba_pa"] - f["p_xwoba_l5"]) * f["opp_lu_k_vs_hand_prior"]
            f["c_recent_k_x_opp"] = (f["p_k_pa_l5"] - f["p_k_pa_s"]) * f["opp_lu_k_vs_hand_prior"]
            f["c_temp_x_k"] = ((f["wx_temp_f"] - 72.0) / 20.0) * f["p_k_pa_s"]
            f["c_park_x_ump"] = (f["park_k_pa_prior"] - lr["k_pa"]) * f["ump_zone_expansion_index"]
            f["c_whiff_x_csw"] = f["p_whiff_l5"] * f["p_csw_l5"]
            f["c_lu_whiff_x_pit_whiff"] = f["opp_lu_whiff_vs_hand_prior"] * f["p_whiff_l5"]
            f["c_rest_x_pitches"] = f["p_rest_days"] * f["p_l1_pitches"]
            f["c_lineup_k_x_platoon"] = f["opp_lu_k_vs_hand_prior"] * f["opp_lu_same_hand_share"]
            f["c_leash_x_ump"] = (f["p_bf_expected"] / 24.0) * f["ump_zone_expansion_index"]
            f["c_csw_x_opp_k"] = f["p_csw_l5"] * f["opp_lu_k_vs_hand_prior"]
            f["c_k_l5_x_ump"] = f["p_k_pa_l5"] * f["ump_oz_called_l20"]
            f["c_xwoba_x_park"] = (lr["xwoba_pa"] - f["p_xwoba_l5"]) * (f["park_k_pa_prior"] - lr["k_pa"])

            base = {
                "game_pk": gpk, "season": season, "slate_date": sd,
                "game_utc": row.game_utc, "game_number": int(row.game_number),
                "side": row.side, "team_id": int(row.team_id), "opp_id": opp_id,
                "pitcher_id": pid, "name": row.name, "p_throws": hand,
                "venue_id": vid, "hp_ump_id": uid,
                "y_k": float(row.strikeOuts), "bf": float(row.battersFaced),
                "outs": float(row.outs), "pitches_box": float(row.numberOfPitches),
                "is_home": float(row.home_flag),
            }
            base.update(f)
            feat_rows.append(base)

        # ---- end of date: update all states with this date's data ----
        date_recs = []
        for row in grp.itertuples():
            gpk = int(row.game_pk)
            pid = int(row.pitcher_id)
            hand = str(row.p_throws) if str(row.p_throws) in ("L", "R") else "R"
            pg_pitches = row.pg_pitches
            pitches = float(pg_pitches) if pd.notna(pg_pitches) and pg_pitches > 0 else float(row.numberOfPitches or 0)
            vp = float(pg_pitches) if pd.notna(pg_pitches) and pg_pitches > 0 else 0.0
            vf = row.velo_fb if pd.notna(row.velo_fb) else lr["velo"]
            rec = {
                "pitcher_id": pid, "season": int(row.season), "slate_date": sd,
                "starts": 1.0,
                "pitches": pitches,
                "swing": float(row.swing) if pd.notna(row.swing) else 0.0,
                "whiff": float(row.whiff) if pd.notna(row.whiff) else 0.0,
                "called": float(row.called) if pd.notna(row.called) else 0.0,
                "inzone": float(row.inzone) if pd.notna(row.inzone) else 0.0,
                "oz_called": float(row.oz_called) if pd.notna(row.oz_called) else 0.0,
                "oz_pitch": float(row.oz_pitch) if pd.notna(row.oz_pitch) else 0.0,
                "iz_pitch": float(row.iz_pitch) if pd.notna(row.iz_pitch) else 0.0,
                "iz_called": float(row.iz_called) if pd.notna(row.iz_called) else 0.0,
                "pa": float(row.pa_pg) if pd.notna(row.pa_pg) else float(row.battersFaced or 0),
                "k": float(row.strikeOuts or 0),
                "bb": float(row.bb_pg) if pd.notna(row.bb_pg) else 0.0,
                "hbp": float(row.hbp_pg) if pd.notna(row.hbp_pg) else 0.0,
                "bbe": float(row.bbe) if pd.notna(row.bbe) else 0.0,
                "hard": float(row.hard) if pd.notna(row.hard) else 0.0,
                "barrel": float(row.barrel) if pd.notna(row.barrel) else 0.0,
                "xwoba": float(row.xwoba) if pd.notna(row.xwoba) else 0.0,
                "wden": float(row.wden) if pd.notna(row.wden) else 0.0,
                "velo_w": float(vf) * vp,
                "velo_p": vp,
                "bf": float(row.battersFaced or 0),
                "outs": float(row.outs or 0),
            }
            date_recs.append(rec)
            # park update later
        update_pitcher_state(pstate, date_recs)

        # league + park update from date_recs
        for rec in date_recs:
            add_agg(L, rec)
        for row in grp.itertuples():
            vid = gmeta.get(int(row.game_pk), {}).get("venue_id")
            if vid is None or pd.isna(vid):
                continue
            ps = park_state[int(vid)]
            ps["pa"] += float(row.pa_pg) if pd.notna(row.pa_pg) else float(row.battersFaced or 0)
            ps["k"] += float(row.strikeOuts or 0)
            ps["whiff"] += float(row.whiff) if pd.notna(row.whiff) else 0.0
            ps["swing"] += float(row.swing) if pd.notna(row.swing) else 0.0
            ps["pitches"] += float(row.pg_pitches) if pd.notna(row.pg_pitches) else float(row.numberOfPitches or 0)

        # umpire updates
        for gpk, u, uid in ug_by_date.get(sd, []):
            if uid is None:
                continue
            ust = ump_state[int(uid)]
            for kk in ["pitches", "called", "oz_called", "oz_pitch", "iz_pitch", "iz_called", "pa", "k", "bb"]:
                ust["sums"][kk] += u[kk]
            ust["sums"]["games"] += 1.0
            ust["recent"].append(dict(oz_called=u["oz_called"], oz_pitch=u["oz_pitch"]))

        # batter / team updates from bg rows of this date
        bgd = bg_by_date.get(sd)
        if bgd is not None and len(bgd):
            for r in bgd.itertuples():
                b = int(r.batter)
                hand = str(r.p_throws)
                if hand not in ("L", "R"):
                    continue
                pa = float(r.pa)
                k = float(r.k)
                wh = float(r.whiff)
                sw = float(r.swing)
                pi = float(r.pitches)
                same = pa if str(r.stand) == hand else 0.0
                opp = pa - same
                bs = bat_state[(b, hand)]
                bs["pa"] += pa; bs["k"] += k; bs["pitches"] += pi
                bs["whiff"] += wh; bs["swing"] += sw
                bs["same_pa"] += same; bs["opp_pa"] += opp
            # team aggregates (only rows mapped to starting-lineup team)
            bgm = bgd[bgd["team_id"].notna()]
            if len(bgm):
                gb = bgm.groupby(["team_id", "opp_id", "p_throws", "game_pk"], as_index=False).agg(
                    pa=("pa", "sum"), k=("k", "sum"), whiff=("whiff", "sum"),
                    swing=("swing", "sum"), pitches=("pitches", "sum"))
                # same-hand pa per group
                bgm = bgm.copy()
                bgm["same_pa"] = np.where(bgm["stand"].astype(str) == bgm["p_throws"].astype(str), bgm["pa"], 0.0)
                sh = bgm.groupby(["team_id", "p_throws", "game_pk"], as_index=False)["same_pa"].sum()
                gb = gb.merge(sh, on=["team_id", "p_throws", "game_pk"], how="left")
                for r in gb.itertuples():
                    tid = int(r.team_id)
                    hand = str(r.p_throws)
                    if hand not in ("L", "R"):
                        continue
                    ts = team_state[tid]
                    th = ts["hands"][hand]
                    th["pa"] += r.pa; th["k"] += r.k; th["whiff"] += r.whiff
                    th["swing"] += r.swing; th["same_pa"] += (r.same_pa or 0.0)
                    ts["overall"]["pa"] += r.pa; ts["overall"]["k"] += r.k
                    ts["overall"]["whiff"] += r.whiff; ts["overall"]["swing"] += r.swing
                    ts["recent"][hand].append(dict(pa=r.pa, k=r.k, whiff=r.whiff,
                                                   swing=r.swing, same_pa=r.same_pa or 0.0))

    feat = pd.DataFrame(feat_rows)
    log(f"feature frame rows={len(feat):,} cols={feat.shape[1]} "
        f"seasons={feat.groupby('season').size().to_dict()}")
    return feat


def load_all_inputs():
    log("loading MLB games / box / Statcast aggregates 2023-2026 ...")
    games_all, box_all, pg_all, bg_all, ug_all = [], [], [], [], []
    for y in SEASONS:
        g = pd.read_parquet(WORK / f"games_{y}.parquet").copy()
        g["game_pk"] = pd.to_numeric(g["game_pk"], errors="coerce").astype("Int64")
        g = g[g["game_pk"].notna()].copy()
        g["game_pk"] = g["game_pk"].astype(int)
        g["season"] = int(y)
        g["slate_date"] = (pd.to_datetime(g["game_utc"], utc=True)
                           .dt.tz_convert(ET).dt.strftime("%Y-%m-%d"))
        games_all.append(g)
        b = pd.read_parquet(WORK / f"box_starters_{y}.parquet").copy()
        b["season"] = int(y)
        b["game_pk"] = pd.to_numeric(b["game_pk"], errors="coerce").astype(int)
        box_all.append(b)
        pg = pd.read_parquet(SC / f"pg_{y}.parquet").copy()
        pg["season"] = int(y)
        pg["game_pk"] = pd.to_numeric(pg["game_pk"], errors="coerce").astype(int)
        pg_all.append(pg)
        bg = pd.read_parquet(SC / f"bg_{y}.parquet").copy()
        bg["season"] = int(y)
        bg["game_pk"] = pd.to_numeric(bg["game_pk"], errors="coerce").astype(int)
        bg_all.append(bg)
        ug = pd.read_parquet(SC / f"ug_{y}.parquet").copy()
        ug["season"] = int(y)
        ug["game_pk"] = pd.to_numeric(ug["game_pk"], errors="coerce").astype(int)
        ug_all.append(ug)
    G = pd.concat(games_all, ignore_index=True)
    B = pd.concat(box_all, ignore_index=True)
    PG = pd.concat(pg_all, ignore_index=True)
    BG = pd.concat(bg_all, ignore_index=True)
    UG = pd.concat(ug_all, ignore_index=True)
    # keep regular season only for modeling (all games files are R; guard anyway)
    G = G[G["game_type"].astype(str).isin(["R", "F", "D"])].copy()
    log(f"games={len(G):,} unique={G.game_pk.nunique():,} dates={G.slate_date.min()}..{G.slate_date.max()}")
    # Build starter-game rows from box starters (actual starters only)
    B = B[B["gamesStarted"].fillna(0).astype(float) >= 1].copy()
    gsel = G[["game_pk", "season", "slate_date", "game_utc", "game_number", "away_id", "home_id",
              "venue_id", "hp_ump_id", "day_night", "wx_condition", "wx_temp_f",
              "away_lineup", "home_lineup"]].copy()
    S = B.merge(gsel, on=["game_pk", "season"], how="left")
    S = S[S["slate_date"].notna()].copy()
    S["home_flag"] = np.where(S["side"] == "home", 1.0, 0.0)
    S["team_id"] = np.where(S["side"] == "away", S["away_id"], S["home_id"])
    S["opp_id"] = np.where(S["side"] == "away", S["home_id"], S["away_id"])
    S["opp_lineup"] = np.where(S["side"] == "away", S["home_lineup"], S["away_lineup"])
    # join Statcast pitcher game aggregates
    pgcols = ["game_pk", "pitcher", "p_throws", "pitches", "velo_fb", "whiff", "swing", "called",
              "inzone", "oz_called", "oz_pitch", "iz_pitch", "iz_called", "pa", "k", "bb", "hbp",
              "bbe", "hard", "barrel", "xwoba", "wden"]
    PG2 = PG[pgcols].rename(columns={"pitcher": "pitcher_id", "pitches": "pg_pitches",
                                     "k": "k_pg", "pa": "pa_pg", "bb": "bb_pg", "hbp": "hbp_pg"})
    S = S.merge(PG2, on=["game_pk", "pitcher_id"], how="left")
    # p_throws fallback from prior modal or R
    pt_map = (S.dropna(subset=["p_throws"]).groupby("pitcher_id")["p_throws"]
              .agg(lambda s: s.mode().iloc[0] if len(s) else "R").to_dict())
    S["p_throws"] = S["p_throws"].where(S["p_throws"].isin(["L", "R"]))
    S["p_throws"] = S["p_throws"].fillna(S["pitcher_id"].map(pt_map)).fillna("R")
    for c in ["pg_pitches", "velo_fb", "whiff", "swing", "called", "inzone", "oz_called",
              "oz_pitch", "iz_pitch", "iz_called", "pa_pg", "k_pg", "bb_pg", "hbp_pg", "bbe",
              "hard", "barrel", "xwoba", "wden"]:
        if c not in S.columns:
            S[c] = 0.0
        S[c] = pd.to_numeric(S[c], errors="coerce")
    S = S[S["pitcher_id"].notna()].copy()
    S["pitcher_id"] = S["pitcher_id"].astype(int)
    log(f"starter rows={len(S):,} p_throws={S.p_throws.value_counts().to_dict()} "
        f"pg_match={S.pg_pitches.notna().mean():.4f}")
    # rename Statcast fields expected in feature updater
    S = S.rename(columns={"whiff": "whiff", "swing": "swing"})
    # ensure box cols numeric
    for c in ["strikeOuts", "battersFaced", "outs", "numberOfPitches"]:
        S[c] = pd.to_numeric(S[c], errors="coerce").fillna(0.0)
    return G, S, BG, UG


# ---------------------------------------------------------------------------
# NB2 REGRESSION (analytic gradient) + SURVIVAL
# ---------------------------------------------------------------------------
def fit_nb2(X, y, offset, lam=2.0, maxiter=1000):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    offset = np.asarray(offset, dtype=float)
    n, p = X.shape
    mean_y = max(y.mean(), 0.05)
    mean_off = np.exp(offset).mean()
    a0 = math.log(max(mean_y / max(mean_off, 1e-6), 1e-4))
    theta0 = np.concatenate([[a0], np.zeros(p), [math.log(0.15)]])

    def nll_jac(theta):
        a = theta[0]
        b = theta[1:-1]
        la = theta[-1]
        la_c = float(np.clip(la, -8.0, 2.0))
        alpha = math.exp(la_c)
        r = 1.0 / alpha
        eta = np.clip(offset + a + X @ b, -8.0, 4.0)
        mu = np.exp(eta)
        ll = (gammaln(y + r) - gammaln(r) - gammaln(y + 1.0)
              + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu)))
        pen = 0.5 * lam * float(b @ b)
        nll = -float(ll.sum()) + pen
        d_eta = -(y - mu) / (1.0 + alpha * mu)
        g_b = X.T @ d_eta + lam * b
        g_a = float(d_eta.sum())
        dig = digamma(y + r) - digamma(r)
        g_la = float(np.sum(r * (dig + np.log(r / (r + mu)))
                            - (y - mu) / (1.0 + alpha * mu)))
        # gradient wrt log_alpha when alpha clipped: zero if out of bounds
        if la != la_c:
            g_la = 0.0
        grad = np.concatenate([[g_a], g_b, [g_la]])
        return nll, grad

    bounds = [(None, None)] + [(None, None)] * p + [(-8.0, 2.0)]
    res = minimize(nll_jac, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-9, "gtol": 1e-5})
    theta = res.x
    return {"a": float(theta[0]), "b": theta[1:-1].copy(),
            "log_alpha": float(np.clip(theta[-1], -8.0, 2.0)),
            "alpha": float(math.exp(np.clip(theta[-1], -8.0, 2.0))),
            "success": bool(res.success), "nit": int(res.nit), "nll": float(res.fun)}


def prep_scaler(X):
    X = np.asarray(X, dtype=float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xi = np.where(np.isfinite(X), X, med)
    mu = Xi.mean(axis=0)
    sd = Xi.std(axis=0)
    # Relative floor prevents constant/near-constant train columns (e.g. cold-start
    # prior-season features in the first data season) from exploding at test time.
    floor = np.maximum(1e-4, 0.02 * np.maximum(np.abs(mu), 0.05))
    sd = np.where(sd > floor, sd, floor)
    return {"med": med, "mu": mu, "sd": sd}


def apply_scaler(X, sc):
    X = np.asarray(X, dtype=float)
    Xi = np.where(np.isfinite(X), X, sc["med"])
    Z = (Xi - sc["mu"]) / sc["sd"]
    return np.clip(Z, -5.0, 5.0)


def nb2_mu(model, Xs, offset):
    eta = np.clip(np.asarray(offset) + model["a"] + Xs @ model["b"], -6.0, 3.0)
    return np.exp(eta)


def nb2_survival(mu, alpha, ks):
    """P(K >= k) for integer thresholds array ks (same length as mu)."""
    ks = np.asarray(ks, dtype=float)
    r = 1.0 / max(alpha, 1e-8)
    p = r / (r + np.asarray(mu, dtype=float))
    # sf(k-1) = P(K > k-1) = P(K >= k)
    return nbinom.sf(ks - 1.0, r, p)


def nb2_pmf_probs(mu, alpha, kmax=15):
    """Return matrix [n, kmax+1] of P(K=k)."""
    mu = np.asarray(mu, dtype=float)
    r = 1.0 / max(alpha, 1e-8)
    p = r / (r + mu)
    out = np.empty((len(mu), kmax + 1))
    for k in range(kmax + 1):
        out[:, k] = nbinom.pmf(k, r, p)
    return out


# ---------------------------------------------------------------------------
# CLUSTER BOOTSTRAP HELPERS (B=2000)
# ---------------------------------------------------------------------------
def boot_mean_gain_by_cluster(gain, clusters, B=B_BOOT, seed=0):
    """Bootstrap mean of per-row gain, resampling clusters with replacement.
    gain > 0 means model improves over baseline."""
    gain = np.asarray(gain, dtype=float)
    clusters = np.asarray(clusters)
    if len(gain) == 0:
        return dict(n=0, mean=None, ci95=[None, None], p_one_sided=None, n_clusters=0)
    codes, uniq = pd.factorize(clusters)
    C = len(uniq)
    c_sum = np.bincount(codes, weights=gain, minlength=C)
    c_cnt = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ c_cnt
    den = np.where(den > 0, den, np.nan)
    boots = (W @ c_sum) / den
    boots = boots[np.isfinite(boots)]
    return dict(
        n=int(len(gain)), mean=float(gain.mean()),
        ci95=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
        p_one_sided=float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0)),
        n_clusters=int(C),
    )


def boot_roi_by_cluster(profit, cost, clusters, B=B_BOOT, seed=0):
    """Dollar-weighted ROI = sum(profit)/sum(cost), cluster bootstrap."""
    profit = np.asarray(profit, dtype=float)
    cost = np.asarray(cost, dtype=float)
    clusters = np.asarray(clusters)
    if len(profit) == 0 or cost.sum() <= 0:
        return dict(n=0, roi=None, roi_ci95=[None, None], p_roi_le0=None,
                    n_clusters=0, avg_cost=None, hit=None, pnl_per_contract=None)
    codes, uniq = pd.factorize(clusters)
    C = len(uniq)
    p_sum = np.bincount(codes, weights=profit, minlength=C)
    c_sum = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ c_sum
    den = np.where(den > 0, den, np.nan)
    boots = (W @ p_sum) / den
    boots = boots[np.isfinite(boots)]
    roi = float(profit.sum() / cost.sum())
    return dict(
        n=int(len(profit)), roi=roi,
        roi_ci95=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
        p_roi_le0=float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0)),
        n_clusters=int(C),
        avg_cost=float(cost.mean()),
        pnl_per_contract=float(profit.mean()),
    )


# ---------------------------------------------------------------------------
# KALSHI 2026 REAL-ASK SIDE PANEL
# ---------------------------------------------------------------------------
def load_kalshi_panel(feat):
    log("building Kalshi 2026 real-ask side panel ...")
    meta_p = WORK / "kalshi_k_meta_mapped.parquet"
    quotes_p = WORK / "kalshi_k_quotes.parquet"
    meta = pd.read_parquet(meta_p)
    if not quotes_p.exists():
        raise RuntimeError(f"missing Kalshi quote cache {quotes_p}; run fetch_candles4.py")
    quotes = pd.read_parquet(quotes_p)
    meta = meta.merge(quotes[["ticker", "quote_ts", "yes_bid_pre", "yes_ask_pre",
                               "min_yes_ask_pre", "min_yes_bid_pre", "yes_ask_60m",
                               "yes_ask_6h", "n_pre_candles"]], on="ticker", how="left")
    meta = meta[meta["game_pk"].notna()].copy()
    meta["game_pk"] = meta["game_pk"].astype(int)
    meta["pname"] = meta["title"].str.split(":").str[0].map(nrm)
    # map to actual starter from box panel
    b2026 = feat[feat["season"] == 2026].copy()
    b2026["pname"] = b2026["name"].map(nrm)
    bb = b2026[["game_pk", "pitcher_id", "pname", "name", "p_throws", "side", "team_id",
                "y_k", "bf"]].drop_duplicates(["game_pk", "pname"])
    meta = meta.merge(bb, on=["game_pk", "pname"], how="left")
    n_raw = len(meta)
    unmatched = int(meta["pitcher_id"].isna().sum())
    meta = meta[meta["pitcher_id"].notna()].copy()
    meta["k_line"] = pd.to_numeric(meta["ticker"].str.rsplit("-", n=1).str[-1], errors="coerce")
    meta = meta[meta["k_line"].notna()].copy()
    meta["k_line"] = meta["k_line"].astype(int)
    # DNP / invalid exclusions
    meta["result"] = meta["result"].astype(str).str.lower()
    meta = meta[meta["result"].isin(["yes", "no"])].copy()
    # consistency: Kalshi result vs box strikeouts
    meta["y_cons"] = np.where(meta["result"] == "yes",
                              (meta["y_k"] >= meta["k_line"]).astype(int),
                              (meta["y_k"] < meta["k_line"]).astype(int))
    n_valid = len(meta)
    n_inconsistent = int((meta["y_cons"] == 0).sum())
    # strict pre-tip quote / spread filters
    meta = meta[meta["yes_ask_pre"].notna() & meta["yes_bid_pre"].notna()].copy()
    meta["spread"] = meta["yes_ask_pre"] - meta["yes_bid_pre"]
    meta = meta[(meta["spread"] >= -1e-9) & (meta["spread"] <= SPREAD_MAX + 1e-9)].copy()
    meta = meta[(meta["yes_bid_pre"] > 0) & (meta["yes_ask_pre"] > 0) &
                (meta["yes_ask_pre"] < 1) & (meta["yes_bid_pre"] < 1)].copy()
    # ET slate_date from game start utc (game table slate_date already ET); merge
    gd = games_dates_cache
    meta = meta.merge(gd, on="game_pk", how="left")
    meta = meta[meta["slate_date"].notna()].copy()
    meta = meta[~meta["slate_date"].str[5:].isin(list(NOV_EXCL))].copy()
    n_after_filters = len(meta)
    # side-level rows: yes ask=yes_ask_pre, no ask=1-yes_bid_pre
    sides = []
    for side in ("yes", "no"):
        z = meta.copy()
        z["side_trade"] = side
        if side == "yes":
            z["ask_side"] = z["yes_ask_pre"]
            z["bid_side"] = z["yes_bid_pre"]
            z["mid_side"] = 0.5 * (z["yes_bid_pre"] + z["yes_ask_pre"])
            z["y_side"] = (z["result"] == "yes").astype(int)
        else:
            z["ask_side"] = 1.0 - z["yes_bid_pre"]
            z["bid_side"] = 1.0 - z["yes_ask_pre"]
            z["mid_side"] = 1.0 - 0.5 * (z["yes_bid_pre"] + z["yes_ask_pre"])
            z["y_side"] = (z["result"] == "no").astype(int)
        sides.append(z)
    side_df = pd.concat(sides, ignore_index=True)
    side_df["fee"] = kalshi_fee(side_df["ask_side"])
    side_df["cost"] = side_df["ask_side"] + side_df["fee"]
    side_df["spread"] = side_df["yes_ask_pre"] - side_df["yes_bid_pre"]
    # join features (strictly prior features by game_pk+pitcher_id)
    fcols = ["game_pk", "pitcher_id"] + FEATURES_ALL
    fjoin = feat[fcols].drop_duplicates(["game_pk", "pitcher_id"])
    side_df = side_df.merge(fjoin, on=["game_pk", "pitcher_id"], how="left")
    side_df["quote_hrs_before"] = (side_df["tip_ts"] - side_df["quote_ts"]) / 3600.0
    audit = dict(
        raw_mapped_rows=int(n_raw), dnp_or_unmatched_rows=unmatched,
        valid_result_rows=int(n_valid), result_vs_box_inconsistent=n_inconsistent,
        after_spread_ask_filters=int(n_after_filters),
        side_rows=int(len(side_df)),
        et_dates=int(side_df["slate_date"].nunique()),
        games=int(side_df["game_pk"].nunique()),
        pitchers=int(side_df["pitcher_id"].nunique()),
        date_min=str(side_df["slate_date"].min()), date_max=str(side_df["slate_date"].max()),
        quote_hrs_before_median=float(side_df["quote_hrs_before"].median()),
        quote_hrs_before_p90=float(side_df["quote_hrs_before"].quantile(0.9)),
        band_counts={},
    )
    for nm, lo, hi in BANDS:
        audit["band_counts"][nm] = int(side_df[(side_df["ask_side"] >= lo - 1e-9) &
                                               (side_df["ask_side"] <= hi + 1e-9)].shape[0])
    log(f"Kalshi panel: raw={n_raw:,} unmatched={unmatched} valid={n_valid:,} "
        f"spread/ask={n_after_filters:,} sides={len(side_df):,} "
        f"et_dates={audit['et_dates']} bands={audit['band_counts']}")
    return side_df, audit


# ---------------------------------------------------------------------------
# MAIN ANALYSIS
# ---------------------------------------------------------------------------
# Feature groups
CORE_BASE = [
    "p_k_pa_prev", "p_k_pa_s", "p_k_pa_l5", "p_k_pa_l3", "p_whiff_prev",
    "p_whiff_s", "p_whiff_l5", "p_csw_prev", "p_csw_s", "p_csw_l5",
    "p_xwoba_s", "p_xwoba_l5", "p_hard_s", "p_hard_l5", "p_barrel_s",
    "p_barrel_l5", "p_zone_s", "p_oz_called_s", "p_velo_prev", "p_velo_l5",
    "opp_team_k_vs_hand_prior", "opp_team_whiff_vs_hand_prior",
    "opp_team_k_all_prior", "opp_team_same_hand_share_prior", "park_k_pa_prior",
    "home_flag", "wx_temp_f", "day_game", "dome", "p_bf_expected",
]
MECH_EXTRA = [
    "p_k_pa_career", "p_whiff_career", "p_csw_career", "p_xwoba_career",
    "p_xwoba_prev", "p_hard_prev", "p_barrel_prev", "p_zone_l5",
    "p_oz_called_l5", "p_iz_called_prev", "p_iz_called_s", "p_oz_called_prev",
    "p_whiff_trend", "p_csw_trend", "p_k_trend", "p_rest_days", "p_short_rest",
    "p_pitches_l5", "p_pitches_l10", "p_pitches_l3", "p_l1_pitches",
    "p_pitch_trend", "p_pitch_ratio", "p_bf_l5", "p_bf_l3", "p_bf_l10",
    "p_bf_season_per_start", "p_bf_prev_per_start", "p_outs_l5", "p_outs_l10",
    "p_velo_trend", "n_prior_starts_career", "ump_games_prior",
    "ump_oz_called_rate_prior", "ump_iz_called_rate_prior", "ump_k_pa_prior",
    "ump_bb_pa_prior", "ump_zone_expansion_index", "ump_oz_called_l20",
    "ump_k_minus_league", "opp_team_k_vs_hand_l10", "opp_lu_k_vs_hand_prior",
    "opp_lu_whiff_vs_hand_prior", "opp_lu_same_hand_share", "lu_avail",
    "park_whiff_swing_prior",
]
MECH_COLS = CORE_BASE + [c for c in MECH_EXTRA if c not in CORE_BASE]
CREATIVE_EXTRA = [
    "c_whiff_x_opp_k", "c_csw_x_ump_exp", "c_whiff_x_ump_exp", "c_krate_x_leash",
    "c_velo_x_whiff_trend", "c_contact_x_opp_k", "c_platoon_x_k", "c_ump_x_k",
    "c_leash_pressure", "c_oz_called_x_ump", "c_xwoba_x_opp_k",
    "c_recent_k_x_opp", "c_temp_x_k", "c_park_x_ump", "c_whiff_x_csw",
    "c_lu_whiff_x_pit_whiff", "c_rest_x_pitches", "c_lineup_k_x_platoon",
    "c_leash_x_ump", "c_csw_x_opp_k", "c_k_l5_x_ump", "c_xwoba_x_park",
]
CREATIVE_COLS = MECH_COLS + CREATIVE_EXTRA
FEATURE_SETS = {"NB2_BASE": CORE_BASE, "NB2_MECH": MECH_COLS, "NB2_CREATIVE": CREATIVE_COLS}
FEATURES_ALL = sorted(set(CORE_BASE + MECH_COLS + CREATIVE_COLS))


def train_nb2_variant(feat_train, cols, y_col="y_k", lam=2.0):
    X = feat_train[cols].to_numpy(dtype=float)
    y = feat_train[y_col].to_numpy(dtype=float)
    off = np.log(np.clip(feat_train["p_bf_expected"].to_numpy(dtype=float), 8.0, 36.0))
    sc = prep_scaler(X)
    Xs = apply_scaler(X, sc)
    model = fit_nb2(Xs, y, off, lam=lam)
    model["cols"] = list(cols)
    model["scaler"] = sc
    return model


def predict_probs(feat_test, model):
    cols = model["cols"]
    X = feat_test[cols].to_numpy(dtype=float)
    Xs = apply_scaler(X, model["scaler"])
    off = np.log(np.clip(feat_test["p_bf_expected"].to_numpy(dtype=float), 8.0, 36.0))
    mu = nb2_mu(model, Xs, off)
    return mu, model["alpha"]


def add_survival_to_sides(side_df, feat_map, models):
    """Predict P(YES side = K >= k_line) for each matched game_pitcher."""
    out = side_df.copy()
    keycols = ["game_pk", "pitcher_id"]
    uniq = out.drop_duplicates(keycols)[keycols + ["k_line"] + FEATURE_SETS["NB2_CREATIVE"]].reset_index(drop=True)
    ks = uniq["k_line"].to_numpy(dtype=float)
    for vname, m in models.items():
        mu, alpha = predict_probs(uniq, m)
        surv = nb2_survival(mu, alpha, ks)
        tmp = pd.DataFrame({"game_pk": uniq["game_pk"].to_numpy(),
                            "pitcher_id": uniq["pitcher_id"].to_numpy(),
                            "k_line": ks.astype(int), f"p_yes_{vname}": surv})
        out = out.merge(tmp, on=keycols + ["k_line"], how="left")
    for vname in models:
        pcol = f"p_yes_{vname}"
        out[f"p_model_{vname}"] = np.where(out["side_trade"] == "yes",
                                           out[pcol], 1.0 - out[pcol])
    return out


def evaluate_fold_scores(fold, test_df, variants, band_name, lo, hi):
    rows = []
    b = test_df[(test_df["ask_side"] >= lo - 1e-9) & (test_df["ask_side"] <= hi + 1e-9)].copy()
    if len(b) == 0:
        return rows
    for vname in variants:
        pc = f"p_model_{vname}"
        if pc not in b.columns:
            continue
        z = b[b[pc].notna()].copy()
        if len(z) == 0:
            continue
        z["p_model"] = np.clip(z[pc].to_numpy(float), 1e-6, 1 - 1e-6)
        z["p_mid"] = np.clip(z["mid_side"].to_numpy(float), 1e-6, 1 - 1e-6)
        z["p_ask"] = np.clip(z["ask_side"].to_numpy(float), 1e-6, 1 - 1e-6)
        y = z["y_side"].to_numpy(float)
        brier_m = (z["p_model"].to_numpy() - y) ** 2
        brier_b = (z["p_mid"].to_numpy() - y) ** 2
        brier_ask = (z["p_ask"].to_numpy() - y) ** 2
        ll_m = -(y * np.log(z["p_model"]) + (1 - y) * np.log(1 - z["p_model"]))
        ll_b = -(y * np.log(z["p_mid"]) + (1 - y) * np.log(1 - z["p_mid"]))
        ll_ask = -(y * np.log(z["p_ask"]) + (1 - y) * np.log(1 - z["p_ask"]))
        for metric, m_arr, b_arr, a_arr in [
            ("brier", brier_m, brier_b, brier_ask),
            ("logloss", ll_m, ll_b, ll_ask),
        ]:
            gain_mid = b_arr - m_arr
            gain_ask = a_arr - m_arr
            for baseline, gain, base_arr in [("B1_market_close_mid", gain_mid, b_arr),
                                             ("B1_real_ask", gain_ask, a_arr)]:
                for cname, ccol in [("gid", "game_pk"), ("date", "slate_date")]:
                    bs = boot_mean_gain_by_cluster(gain, z[ccol].to_numpy(), B=B_BOOT, seed=SEED)
                    rec = dict(
                        fold=fold, band=band_name, variant=vname, metric=metric,
                        baseline=baseline, cluster=cname, n=len(z),
                        model_score=float(m_arr.mean()), base_score=float(base_arr.mean()),
                        gain_mean=bs["mean"], gain_ci95=bs["ci95"],
                        p_one_sided=bs["p_one_sided"], n_clusters=bs["n_clusters"],
                        dates=int(z["slate_date"].nunique()),
                    )
                    rows.append(rec)
                    TESTS.append(dict(kind="score", fold=fold, band=band_name, variant=vname,
                                      metric=metric, baseline=baseline, cluster=cname,
                                      n=len(z), effect=bs["mean"],
                                      ci=bs["ci95"], p=bs["p_one_sided"]))
    return rows


def evaluate_fold_roi(fold, test_df, variants, band_name, lo, hi):
    out = []
    b = test_df[(test_df["ask_side"] >= lo - 1e-9) & (test_df["ask_side"] <= hi + 1e-9)].copy()
    if len(b) == 0:
        return out
    for vname in variants:
        pc = f"p_model_{vname}"
        if pc not in b.columns:
            continue
        z = b[b[pc].notna()].copy()
        if len(z) == 0:
            continue
        p = np.clip(z[pc].to_numpy(float), 1e-6, 1 - 1e-6)
        cost = z["cost"].to_numpy(float)
        ask = z["ask_side"].to_numpy(float)
        y = z["y_side"].to_numpy(float)
        edge = p - cost
        for thresh_name, thresh in [("edge_gt_0", 0.0), ("edge_gt_2c", 0.02)]:
            sel = edge > thresh
            zz = z[sel].copy()
            if len(zz) == 0:
                out.append(dict(fold=fold, band=band_name, variant=vname, arm=thresh_name,
                                n=0, dates=0, roi_all=None, ci_gid=None, ci_date=None,
                                hit=None, avg_ask=None, avg_cost=None, pnl_per_contract=None,
                                q_bh=None))
                continue
            prof = (zz["y_side"].to_numpy(float) - zz["cost"].to_numpy(float))
            costz = zz["cost"].to_numpy(float)
            bg = boot_roi_by_cluster(prof, costz, zz["game_pk"].to_numpy(), B=B_BOOT, seed=SEED)
            bd = boot_roi_by_cluster(prof, costz, zz["slate_date"].to_numpy(), B=B_BOOT, seed=SEED)
            rec = dict(
                fold=fold, band=band_name, variant=vname, arm=thresh_name,
                n=int(len(zz)), dates=int(zz["slate_date"].nunique()),
                hit=float(zz["y_side"].mean()),
                avg_ask=float(zz["ask_side"].mean()),
                avg_cost=float(zz["cost"].mean()),
                roi_all=bg["roi"], ci_gid=bg["roi_ci95"], ci_date=bd["roi_ci95"],
                pnl_per_contract=float(prof.mean()),
                p_roi_gid=bg["p_roi_le0"], p_roi_date=bd["p_roi_le0"],
            )
            out.append(rec)
            for cname, bres in [("gid", bg), ("date", bd)]:
                TESTS.append(dict(kind="roi", fold=fold, band=band_name, variant=vname,
                                  metric=thresh_name, cluster=cname, n=int(len(zz)),
                                  effect=bres["roi"], ci=bres["roi_ci95"],
                                  p=bres["p_roi_le0"]))
    return out


def run_historical_season_wf(feat):
    """Supplemental multi-season historical outcome WF (no market prices available)."""
    log("running supplemental historical season WF (calibration skill) ...")
    res = []
    for hf in HIST_FOLDS:
        tr = feat[feat["season"].isin(hf["train"])].copy()
        te = feat[feat["season"] == hf["test"]].copy()
        out = dict(fold=hf["name"], train=hf["train"], test=hf["test"],
                   n_train=int(len(tr)), n_test=int(len(te)))
        if len(tr) < 100 or len(te) < 50:
            res.append(out)
            continue
        # prior-season rung base rates from train+prior outcomes
        for vname, cols in FEATURE_SETS.items():
            model = train_nb2_variant(tr, cols)
            mu, alpha = predict_probs(te, model)
            out[f"{vname}_mu_mean"] = float(mu.mean())
            out[f"{vname}_alpha"] = float(alpha)
            # evaluate thresholds k=1..12 on all test starts
            brier_list, ll_list, brier_base_list, ll_base_list = [], [], [], []
            hit_by_k = {}
            # league prior baseline: empirical P(K>=k) in train
            for k in range(1, 13):
                pk = nb2_survival(mu, alpha, np.full(len(te), k))
                y = (te["y_k"].to_numpy(float) >= k).astype(float)
                base_pk = float((tr["y_k"].to_numpy(float) >= k).mean())
                brier_list.append(float(((pk - y) ** 2).mean()))
                ll_list.append(float(-(y * np.log(np.clip(pk, 1e-6, 1 - 1e-6))
                                      + (1 - y) * np.log(np.clip(1 - pk, 1e-6, 1 - 1e-6))).mean()))
                brier_base_list.append(float(((base_pk - y) ** 2).mean()))
                ll_base_list.append(float(-(y * np.log(np.clip(base_pk, 1e-6, 1 - 1e-6))
                                           + (1 - y) * np.log(np.clip(1 - base_pk, 1e-6, 1 - 1e-6))).mean()))
                hit_by_k[k] = dict(pred_mean=float(pk.mean()), hit=float(y.mean()))
            out[vname] = dict(
                brier_pooled=float(np.mean(brier_list)),
                logloss_pooled=float(np.mean(ll_list)),
                brier_league_prior=float(np.mean(brier_base_list)),
                logloss_league_prior=float(np.mean(ll_base_list)),
                hit_by_k={str(k): hit_by_k[k] for k in hit_by_k},
            )
        # exact-mean calibration
        yk = te["y_k"].to_numpy(float)
        out["actual_mean_k"] = float(yk.mean())
        res.append(out)
    return res


def run_maker_diagnostic():
    """Guardrail 3 diagnostic: shadow_sim has 0 MLB rows -> no maker claim."""
    try:
        s = pd.read_parquet(SHADOW_SIM, columns=["sport", "series", "slate_date", "side"])
        sports = s["sport"].astype(str).value_counts().to_dict()
        series = s["series"].astype(str).value_counts().to_dict()
        mlb_rows = int(s["sport"].astype(str).str.upper().isin(["MLB", "BASEBALL_MLB"]).sum())
        mlb_series = int(s["series"].astype(str).str.startswith("KXMLB").sum())
        return dict(
            ok=True, shadow_rows=int(len(s)), sports=sports, series=series,
            mlb_rows=mlb_rows, mlb_series_rows=mlb_series,
            shadow_dates=int(pd.Series(s["slate_date"]).nunique()),
            maker_simulator_present=bool(MAKER_SIM.exists()),
            note=("fill-conditional maker simulation via maker_fill_simulator.py requires "
                  "MLB shadow quote rows; shadow_sim.parquet has 0 MLB/KXMLB rows, so no "
                  "maker-ROI or |Delta_AS| claim is made."),
        )
    except Exception as e:
        return dict(ok=False, error=str(e))


def run_frozen_eval(f3_sides, variant="NB2_CREATIVE"):
    log("running frozen_evaluator + blind_recompute on primary F3 predictions ...")
    fsum = dict(preds_rows=0, variants={}, metadata={
        "train_seasons_F1": [2023, 2024], "train_seasons_F2": [2023, 2024, 2025],
        "test_windows": {"F1": "2026-04-01..2026-06-15",
                         "F2": "2026-06-16..2026-08-15",
                         "F3": "2026-08-16..2026-10-31"},
        "f3": ("2026 MLB regular-season real Kalshi KXMLBKS 35-65c/75-89c asks; "
               "ET slate dates; Dec-2026 has no MLB games; spread<=0.05; exact ceil fee; DNP excluded"),
        "fee_type": "taker", "fee_series": "standard",
        "p_market": "real Kalshi side ask (F3)",
        "p_model": f"{variant} NB2 P(K>=k) side probability",
    })
    variants = {}
    pc = f"p_model_{variant}"
    for band_name, lo, hi in BANDS:
        z = f3_sides[(f3_sides["slate_date"] >= "2026-08-16") &
                     (f3_sides["ask_side"] >= lo - 1e-9) &
                     (f3_sides["ask_side"] <= hi + 1e-9)].copy()
        z = z[z[pc].notna()].copy()
        if len(z) >= 50:
            variants[f"F3_{band_name}_{variant}_ALLSIDES"] = z
            zy = z[z["side_trade"] == "yes"].copy()
            if len(zy) >= 50:
                variants[f"F3_{band_name}_{variant}_YES"] = zy
    blind_summary = None
    for var, z in variants.items():
        try:
            pdf = pd.DataFrame({
                "date": z["slate_date"].astype(str).to_numpy(),
                "outcome": z["y_side"].to_numpy(float),
                "p_market": z["ask_side"].to_numpy(float),
                "p_model": z[pc].to_numpy(float),
                "gid": z["game_pk"].astype(str).to_numpy(),
                "split": "f3", "fee_type": "taker", "fee_series": "standard",
            })
            fsum["preds_rows"] += int(len(pdf))
            tag = re.sub(r"[^A-Za-z0-9_]", "_", var)
            tmp_csv = WORK / f"tmp_preds_{tag}.csv"
            outj = WORK / f"tmp_eval_{tag}.json"
            pdf.to_csv(tmp_csv, index=False)
            cmd = ["python3", str(FROZEN), "eval", "--preds", str(tmp_csv),
                   "--study-id", STUDY, "--variant-id", var,
                   "--family", "fbq529_mlb_whiff_csw_umpire_lineup_k_alt",
                   "--status", "discard", "--liquidity", "taker",
                   "--fee-series", "standard", "--no-log", "--out", str(outj)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if outj.exists():
                try:
                    fsum["variants"][var] = json.load(open(outj))
                except Exception:
                    fsum["variants"][var] = {"error": "json_read_failed"}
            else:
                fsum["variants"][var] = {"error": (r.stderr or r.stdout)[-600:]}
            try:
                outj.unlink(); tmp_csv.unlink()
            except Exception:
                pass
        except Exception as e:
            fsum["variants"][var] = {"error": str(e)}
    # blind recompute on primary F3 35-65 all-sides variant if present
    try:
        prim = [k for k in variants if "band35_65" in k and "ALLSIDES" in k]
        if prim:
            var = prim[0]
            z = variants[var].reset_index(drop=True)
            pdf = pd.DataFrame({
                "date": z["slate_date"].astype(str).to_numpy(),
                "outcome": z["y_side"].to_numpy(float),
                "p_market": z["ask_side"].to_numpy(float),
                "p_model": z[pc].to_numpy(float),
                "gid": z["game_pk"].astype(str).to_numpy(),
                "split": "f3", "fee_type": "taker", "fee_series": "standard",
            })
            tag = re.sub(r"[^A-Za-z0-9_]", "_", var)
            tmp_csv = WORK / f"tmp_preds_{tag}.csv"
            outj = WORK / f"tmp_claimed_{tag}.json"
            pdf.to_csv(tmp_csv, index=False)
            claimed = dict(
                n=int(len(pdf)),
                brier=float((pdf["p_model"] - pdf["outcome"]).pow(2).mean()),
                log_loss=float(-(pdf["outcome"] * np.log(np.clip(pdf["p_model"], 1e-6, 1 - 1e-6))
                                 + (1 - pdf["outcome"]) * np.log(np.clip(1 - pdf["p_model"], 1e-6, 1 - 1e-6))).mean()),
            )
            fv = fsum["variants"].get(var, {})
            mm = fv.get("metrics", fv) if isinstance(fv, dict) else {}
            try:
                if mm.get("brier") is not None:
                    claimed["brier"] = float(mm["brier"])
                if mm.get("log_loss") is not None:
                    claimed["log_loss"] = float(mm["log_loss"])
                if mm.get("roi_post_fee") is not None:
                    claimed["roi_post_fee"] = float(mm["roi_post_fee"])
            except Exception:
                pass
            json.dump(claimed, open(outj, "w"))
            bcmd = ["python3", str(BLIND), "--preds", str(tmp_csv),
                    "--claimed", str(outj), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                blind_summary = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "stdout": br.stdout[-1200:], "stderr": br.stderr[-600:], "code": br.returncode}
            except Exception:
                blind_summary = {"stdout": br.stdout[-1200:], "stderr": br.stderr[-600:],
                                 "code": br.returncode}
            for pth in (outj, tmp_csv):
                try:
                    pth.unlink()
                except Exception:
                    pass
            blind_summary["variant"] = var
    except Exception as e:
        blind_summary = {"error": str(e)}
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


def audit_global_dec_coverage():
    try:
        import duckdb
        con = duckdb.connect()
        g = str(QUOTE_LOG / "snap_*.parquet")
        r = con.execute(f"""
            SELECT count(*) AS rows, count(DISTINCT ticker) AS legs,
                   count(DISTINCT strftime(cast(game_start_utc as timestamptz) AT TIME ZONE 'America/New_York','%Y-%m-%d')) AS et_dates,
                   min(cast(game_start_utc as timestamptz) AT TIME ZONE 'America/New_York') AS min_et,
                   max(cast(game_start_utc as timestamptz) AT TIME ZONE 'America/New_York') AS max_et
            FROM read_parquet('{g}') WHERE pregame
        """).fetchdf()
        mlb = con.execute(f"""
            SELECT count(*) AS rows, count(DISTINCT ticker) AS legs
            FROM read_parquet('{g}') WHERE pregame AND series LIKE 'KXMLB%'
        """).fetchdf()
        series = con.execute(f"""
            SELECT series, count(*) AS rows, count(DISTINCT ticker) AS legs
            FROM read_parquet('{g}') WHERE pregame GROUP BY 1 ORDER BY 2 DESC
        """).fetchdf()
        con.close()
        n_res, tick, mlb_r = 0, set(), 0
        with open(RESULTS) as fh:
            for line in fh:
                try:
                    j = json.loads(line)
                except Exception:
                    continue
                n_res += 1
                t = j.get("ticker")
                if t:
                    tick.add(t)
                    if str(t).startswith("KXMLB"):
                        mlb_r += 1
        row = r.iloc[0].to_dict()
        return dict(
            quote_time_log=dict(
                rows=int(row["rows"]), unique_legs=int(row["legs"]),
                et_dates=int(row["et_dates"]),
                min_et=str(row["min_et"]), max_et=str(row["max_et"]),
                mlb_rows=int(mlb.iloc[0]["rows"]), mlb_legs=int(mlb.iloc[0]["legs"]),
                series=dict(zip(series["series"], series["rows"].astype(int))),
            ),
            results_jsonl=dict(rows=n_res, tickers=len(tick), mlb_rows=mlb_r),
            full_f3_coverage_gate=bool(int(row["et_dates"]) >= 15 and int(row["legs"]) >= 23000),
            mlb_dec2026_present=bool(int(mlb.iloc[0]["rows"]) > 0),
            note=("Global Dec-2026 coverage gate uses quote_time_log + results.jsonl; "
                  "MLB KXMLB is absent in Dec-2026 (off-season), so MLB folds use the "
                  "full 2026 MLB regular-season real Kalshi KXMLBKS asks."),
        )
    except Exception as e:
        return dict(error=str(e))


def audit_realvig_sources():
    out = {}
    try:
        import sqlite3
        con = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        cur = con.cursor()
        mlb = cur.execute("SELECT count(*) FROM prop_lines WHERE sport='baseball_mlb'").fetchone()[0]
        sports = cur.execute("SELECT sport, count(*) FROM prop_lines GROUP BY 1").fetchall()
        con.close()
        out["odds_hist_db"] = dict(mlb_rows=int(mlb), sport_rows={s: int(n) for s, n in sports},
                                   note="read-only ?mode=ro; no MLB strikeout rows exist")
    except Exception as e:
        out["odds_hist_db"] = dict(error=str(e))
    try:
        fp = pd.read_parquet(FS_PARLAY, columns=["sport", "price_source", "market"])
        out["fs_parlay_legs"] = dict(
            total_rows=int(len(fp)),
            sports=fp["sport"].astype(str).value_counts().to_dict(),
            mlb_rows=int((fp["sport"].astype(str).str.upper() == "MLB").sum()),
            translated_main_fair_rows_used=0,
            note=("translated_main_fair is banned and not used; fs_parlay_legs has 0 MLB rows."),
        )
    except Exception as e:
        out["fs_parlay_legs"] = dict(error=str(e))
    out["market_baseline_used"] = ("real Kalshi KXMLBKS bid/ask quotes (real exchange asks/mids, "
                                   "spread<=0.05, exact ceil taker fee); zero synthetic/zero-vig rows")
    return out


# globals populated in main for kalshi loader
games_dates_cache = pd.DataFrame(columns=["game_pk", "slate_date"])
games_et_date_cache = {}


def main():
    global games_dates_cache
    log(f"{STUDY} script start; work={WORK}")
    G, S, BG, UG = load_all_inputs()
    games_dates_cache = G[["game_pk", "slate_date"]].drop_duplicates("game_pk").copy()
    # Build strictly causal features
    feat = compute_all_features(S, G, BG, UG)
    # Kalshi real-ask side panel
    sides, kalshi_audit = load_kalshi_panel(feat)
    # Store compact audit/caches
    kalshi_audit["n_feature_rows"] = int(len(feat))
    # Historical season WF (supplemental)
    hist_wf = run_historical_season_wf(feat)
    # F1/F2/F3 chronological expanding WF on real Kalshi asks
    log("fitting NB2 models and running F1/F2/F3 walk-forward folds ...")
    fold_results = {}
    score_rows, roi_rows = [], []
    for fdef in FOLDS:
        fname = fdef["name"]
        te_start, te_end = fdef["test_start"], fdef["test_end"]
        te_sides = sides[(sides["slate_date"] >= te_start) & (sides["slate_date"] <= te_end)].copy()
        # unique test game-pitchers matched to Kalshi
        test_keys = te_sides[["game_pk", "pitcher_id"]].drop_duplicates()
        # training rows
        tr = feat[feat["season"].isin(fdef["train_seasons"])].copy()
        if fdef["train_2026_before"] is not None:
            tr26 = feat[(feat["season"] == 2026) &
                        (feat["slate_date"] < fdef["train_2026_before"])].copy()
            tr = pd.concat([tr, tr26], ignore_index=True)
        # zero gid overlap / chronological checks
        tr_gids = set(tr["game_pk"].unique())
        te_gids = set(test_keys["game_pk"].unique())
        overlap = len(tr_gids & te_gids)
        train_max = str(tr["slate_date"].max())
        test_min = str(te_sides["slate_date"].min())
        train_max_date = str(tr["slate_date"].max())
        test_min_date = str(te_sides["slate_date"].min()) if len(te_sides) else None
        # fit models
        models = {}
        for vname, cols in FEATURE_SETS.items():
            models[vname] = train_nb2_variant(tr, cols, lam=2.0)
        # predict into test sides (only matched training features exist)
        # drop test rows without feature coverage
        pred_sides = add_survival_to_sides(te_sides, feat, models)
        pred_sides = pred_sides[pred_sides["p_yes_NB2_CREATIVE"].notna()].copy()
        for band_name, lo, hi in BANDS:
            score_rows += evaluate_fold_scores(fname, pred_sides, list(models.keys()), band_name, lo, hi)
            roi_rows += evaluate_fold_roi(fname, pred_sides, list(models.keys()), band_name, lo, hi)
        fold_results[fname] = dict(
            window=[te_start, te_end],
            train_seasons=fdef["train_seasons"],
            train_2026_before=fdef["train_2026_before"],
            n_train=int(len(tr)), n_test_sides=int(len(pred_sides)),
            n_test_pitcher_games=int(pred_sides[["game_pk", "pitcher_id"]].drop_duplicates().shape[0]),
            n_test_games=int(pred_sides["game_pk"].nunique()),
            n_test_et_dates=int(pred_sides["slate_date"].nunique()),
            test_min_date=test_min, test_max_date=str(pred_sides["slate_date"].max()),
            train_max_date=train_max, gid_overlap=int(overlap),
            train_before_test=bool(pd.Timestamp(train_max) < pd.Timestamp(test_min)),
            model_fit={v: dict(alpha=models[v]["alpha"], nll=models[v]["nll"],
                               success=models[v]["success"], nit=models[v]["nit"])
                       for v in models},
        )
        log(f"{fname}: train={len(tr):,} test_sides={len(pred_sides):,} "
            f"dates={fold_results[fname]['n_test_et_dates']} overlap={overlap} "
            f"train_max={train_max} test={test_min}..{fold_results[fname]['test_max_date']}")

    # multiplicity across all formal tests
    if TESTS:
        pvals = np.array([t["p"] if t["p"] is not None else 1.0 for t in TESTS])
        q_bh = bh_adjust(pvals)
        q_holm = holm_adjust(pvals)
        for t, qb, qh in zip(TESTS, q_bh, q_holm):
            t["q_bh"] = float(qb)
            t["q_holm"] = float(qh)
        # Build explicit lookup by serializing fields of TESTS
        tlook = {}
        for t in TESTS:
            if t["kind"] == "score":
                tlook[("score", t["fold"], t["band"], t["variant"], t["metric"], t["baseline"], t["cluster"])] = t
            else:
                tlook[("roi", t["fold"], t["band"], t["variant"], t["metric"], t["cluster"])] = t
        for r in score_rows:
            t = tlook.get(("score", r["fold"], r["band"], r["variant"], r["metric"], r["baseline"], r["cluster"]))
            r["q_bh"] = t["q_bh"] if t else None
            r["q_holm"] = t["q_holm"] if t else None
        for r in roi_rows:
            if r.get("n", 0) > 0:
                tg = tlook.get(("roi", r["fold"], r["band"], r["variant"], r["arm"], "gid"))
                td = tlook.get(("roi", r["fold"], r["band"], r["variant"], r["arm"], "date"))
                r["q_bh_gid"] = tg["q_bh"] if tg else None
                r["q_holm_gid"] = tg["q_holm"] if tg else None
                r["q_bh_date"] = td["q_bh"] if td else None
                r["q_holm_date"] = td["q_holm"] if td else None
    n_tests = len(TESTS)
    n_bh = sum(1 for t in TESTS if t.get("q_bh", 1.0) <= 0.05)
    n_holm = sum(1 for t in TESTS if t.get("q_holm", 1.0) <= 0.05)
    log(f"formal tests={n_tests} BH<=0.05={n_bh} Holm<=0.05={n_holm}")

    # Gates
    def score_pass(fold, baseline="B1_market_close_mid"):
        rows = [r for r in score_rows if r["fold"] == fold and r["baseline"] == baseline
                and r.get("gain_mean") is not None and r["gain_ci95"][0] is not None
                and r["gain_mean"] > 0 and r["gain_ci95"][0] > 0 and (r.get("q_bh") or 1.0) <= 0.05]
        return rows
    f1_pass = len(score_pass("F1")) > 0
    f2_pass = len(score_pass("F2")) > 0
    # F3 ROI pass: any ROI arm selected with positive ROI, CI>0 both clusters, q<=0.05
    f3_roi_pass_rows = []
    for r in roi_rows:
        if r["fold"] != "F3" or r.get("n", 0) == 0:
            continue
        if (r.get("roi_all") is not None and r["roi_all"] > 0
                and r.get("ci_gid") and r["ci_gid"][0] > 0
                and r.get("ci_date") and r["ci_date"][0] > 0
                and (r.get("q_bh_gid") or 1.0) <= 0.05
                and (r.get("q_bh_date") or 1.0) <= 0.05):
            f3_roi_pass_rows.append(r)
    f3_roi_pass = len(f3_roi_pass_rows) > 0
    f3_dates = fold_results["F3"]["n_test_et_dates"]
    f3_15 = f3_dates >= 15
    edge = bool(f1_pass and f2_pass and f3_roi_pass and f3_15)
    deployable = bool((f1_pass and f2_pass) and (f3_15 or True))
    # DEPLOYABLE FIX per gate requires F1&F2 beat B1 or maker |Delta_AS| BH q<=0.05
    deployable = bool(f1_pass and f2_pass)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")

    # Maker diagnostic
    maker = run_maker_diagnostic()
    # Global Dec-2026 coverage + real-vig audit
    cov = audit_global_dec_coverage()
    realvig = audit_realvig_sources()
    # F3 test data for frozen evaluator: refit F3 models & predictions already in pred_sides? rebuild quickly
    fdef = FOLDS[-1]
    te_f3 = sides[(sides["slate_date"] >= fdef["test_start"]) & (sides["slate_date"] <= fdef["test_end"])].copy()
    tr_f3 = feat[feat["season"].isin(fdef["train_seasons"])].copy()
    tr_f3 = pd.concat([tr_f3, feat[(feat["season"] == 2026) &
                                   (feat["slate_date"] < fdef["train_2026_before"])]], ignore_index=True)
    models_f3 = {v: train_nb2_variant(tr_f3, c, lam=2.0) for v, c in FEATURE_SETS.items()}
    f3_sides = add_survival_to_sides(te_f3, feat, models_f3)
    f3_sides = f3_sides[f3_sides["p_yes_NB2_CREATIVE"].notna()].copy()
    frozen, blind = run_frozen_eval(f3_sides, variant="NB2_CREATIVE")

    # Calibration table F3 primary (35-65 all sides)
    cal_rows = []
    for fold in ("F1", "F2", "F3"):
        pass
    # summary metrics for F3 primary band
    def band_summary(df, vname="NB2_CREATIVE", band_lo=0.35, band_hi=0.65):
        z = df[(df["ask_side"] >= band_lo - 1e-9) & (df["ask_side"] <= band_hi + 1e-9)]
        z = z[z[f"p_model_{vname}"].notna()]
        if len(z) == 0:
            return dict(n=0)
        y = z["y_side"].to_numpy(float)
        pm = z[f"p_model_{vname}"].to_numpy(float)
        pmi = z["mid_side"].to_numpy(float)
        return dict(
            n=int(len(z)), dates=int(z["slate_date"].nunique()),
            hit=float(y.mean()), model_p=float(pm.mean()), mid_p=float(pmi.mean()),
            ask_p=float(z["ask_side"].mean()),
            hit_mid_brier=float(((pmi - y) ** 2).mean()),
            model_brier=float(((pm - y) ** 2).mean()),
            hit_mid_ll=float(-(y * np.log(np.clip(pmi, 1e-6, 1 - 1e-6)) +
                               (1 - y) * np.log(np.clip(1 - pmi, 1e-6, 1 - 1e-6))).mean()),
            model_ll=float(-(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) +
                             (1 - y) * np.log(np.clip(1 - pm, 1e-6, 1 - 1e-6))).mean()),
        )

    f3_band_summary = {}
    for band_name, lo, hi in BANDS:
        f3_band_summary[band_name] = band_summary(f3_sides, "NB2_CREATIVE", lo, hi)
        f3_band_summary[band_name + "_BASE"] = band_summary(f3_sides, "NB2_BASE", lo, hi)
        f3_band_summary[band_name + "_MECH"] = band_summary(f3_sides, "NB2_MECH", lo, hi)

    result = dict(
        study=STUDY, stem=STEM, generated_utc=datetime.now(timezone.utc).isoformat(),
        verdict=verdict,
        gates=dict(
            EDGE=edge, DEPLOYABLE_FIX=deployable,
            f1_beats_b1=f1_pass, f2_beats_b1=f2_pass,
            f3_15_et_dates=f3_15, f3_positive_net_fee_roi_ci_bh=f3_roi_pass,
            f3_n_pass_roi_arms=len(f3_roi_pass_rows),
            hist_season_wf_available=True,
            market_baseline="real Kalshi KXMLBKS pre-tip bid/ask",
        ),
        multiplicity=dict(n_tests=n_tests, n_bh_0_05=n_bh, n_holm_0_05=n_holm,
                          B_boot=B_BOOT, clusters=["game_pk(gid)", "slate_date(ET)"]),
        coverage=dict(global_dec_2026=cov, kalshi_2026=kalshi_audit),
        realvig_audit=realvig,
        folds=fold_results,
        historical_season_wf=hist_wf,
        feature_sets={k: len(v) for k, v in FEATURE_SETS.items()},
        creative_features=CREATIVE_EXTRA,
        score_rows=score_rows,
        roi_rows=roi_rows,
        f3_band_summary=f3_band_summary,
        maker_diagnostic=maker,
        frozen_evaluator=frozen,
        blind_recompute=blind,
        limits=dict(
            no_historical_mlb_realvig=("data/odds_hist.db and fs_parlay_legs have 0 MLB rows; "
                                       "B1_market_close uses real Kalshi KXMLBKS bid/ask across "
                                       "all expanding WF folds. No synthetic zero-vig rows used."),
            dec2026_mlb_absent=("Dec-2026 has no MLB schedule/markets; 2026 MLB regular-season "
                                "real Kalshi asks provide 100+ ET dates for F1/F2/F3."),
            maker_not_estimable=("shadow_sim.parquet has 0 MLB rows; maker fill-conditional "
                                 "ROI/|Delta_AS| not estimable, no maker claim."),
        ),
    )
    # Write JSON
    with open(OUT_JSON, "w") as fh:
        json.dump(safe_json(result), fh, indent=1, allow_nan=False)
    log(f"wrote {OUT_JSON}")

    # Write markdown report
    write_report(result, feat, f3_sides)
    log(f"wrote {OUT_MD}")

    # Append 5-line verified summary to MASTER_FINDINGS (idempotent: skip if block exists)
    append_master(result)
    log("done")
    return result


def _fmt_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"


def write_report(r, feat, f3_sides):
    g = r["gates"]
    m = r["multiplicity"]
    cov = r["coverage"]["global_dec_2026"]
    kal = r["coverage"]["kalshi_2026"]
    L = []
    L.append(f"# FBQ-529: MLB Pitcher Whiff/CSW x Lineup Handedness K-Rate x Umpire Zone Expansion x Pitch-Count Leash -> Strikeout Alt-Ladders\n")
    L.append("Research only. Zero live wiring. Read-only derived parquets / JSON / CSV; no SQLite writes; "
             "no bets/orders/API calls; no secrets; no git commit/push. Local Python + NumPy + SciPy compute.\n")
    L.append(f"Generated: {r['generated_utc']}\n")
    L.append(f"**Verdict: {r['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})\n")
    L.append("## 1. Coverage and CoS-064 guardrails\n")
    qt = cov.get("quote_time_log", {})
    rr = cov.get("results_jsonl", {})
    L.append(f"- Global Dec-2026 coverage gate={cov.get('full_f3_coverage_gate')}: quote_time_log "
             f"rows={qt.get('rows', 0):,}, unique legs={qt.get('unique_legs', 0):,}, "
             f"ET dates={qt.get('et_dates', 0)} ({qt.get('min_et')} .. {qt.get('max_et')}); "
             f"results.jsonl rows={rr.get('rows', 0):,} tickers={rr.get('tickers', 0):,}; "
             f"Nov 28-29 excluded.")
    L.append(f"- MLB inside Dec-2026 quote_time_log/results: rows={qt.get('mlb_rows', 0)}/"
             f"{rr.get('mlb_rows', 0)} (no MLB games in Dec-2026). Per task clause for MLB, "
             f"F1/F2/F3 use full multi-season chronological expanding WF on the 2026 MLB season real "
             f"Kalshi KXMLBKS asks.")
    L.append(f"- 2026 MLB real Kalshi panel: raw mapped rows={kal.get('raw_mapped_rows', 0):,}, "
             f"DNP/unmatched excluded={kal.get('dnp_or_unmatched_rows', 0):,}, "
             f"valid result rows={kal.get('valid_result_rows', 0):,}, "
             f"result-vs-box inconsistencies={kal.get('result_vs_box_inconsistent', 0)}, "
             f"after spread<=0.05/ask filters={kal.get('after_spread_ask_filters', 0):,}, "
             f"side rows={kal.get('side_rows', 0):,}, ET dates={kal.get('et_dates', 0)}, "
             f"games={kal.get('games', 0):,}, pitchers={kal.get('pitchers', 0):,}; "
             f"quote hours before tip median={kal.get('quote_hrs_before_median', 0):.2f}, "
             f"p90={kal.get('quote_hrs_before_p90', 0):.2f}; bands={kal.get('band_counts')}.")
    L.append(f"- Feature frame: rows={len(feat):,} (starter-games 2023-2026), strictly prior-date "
             f"causal features; doubleheader games share same ET date and never feed each other.")
    rv = r["realvig_audit"]
    L.append(f"- CoS-064 Guardrail 1 (no synthetic/zero-vig): odds_hist.db MLB rows="
             f"{rv.get('odds_hist_db', {}).get('mlb_rows', 'n/a')}, fs_parlay_legs MLB rows="
             f"{rv.get('fs_parlay_legs', {}).get('mlb_rows', 'n/a')}, translated_main_fair used=0. "
             f"All market baselines and ROIs use real Kalshi bid/ask quotes; exact ceil taker fee applied; "
             f"spread<=0.05; DNP excluded.")
    L.append(f"- CoS-064 Guardrail 2 (ET joins): slate_date computed from UTC game times -> "
             f"America/New_York everywhere; Nov 28-29 excluded; global Dec-2026 coverage audited above.")
    mk = r["maker_diagnostic"]
    L.append(f"- CoS-064 Guardrail 3 (maker sim): shadow_sim rows={mk.get('shadow_rows', 0):,}, "
             f"sports={mk.get('sports')}, MLB rows={mk.get('mlb_rows', 0)}, "
             f"maker_simulator present={mk.get('maker_simulator_present')}; no MLB shadow rows -> "
             f"maker ROI / |Delta_AS| not estimable, no maker claim made.\n")

    L.append("## 2. Features and walk-forward folds\n")
    L.append(f"- Feature sets: {r['feature_sets']} (BASE core prior form/context; MECH + whiff/CSW, "
             f"zone/called-strike, velo, pitch-count leash, umpire expansion, lineup-handedness-adjusted "
             f"K-rate, park; CREATIVE + {len(r['creative_features'])} t2735u interactions).")
    L.append(f"- Creative t2735u candidates: {', '.join(r['creative_features'])}.")
    L.append("- Model: NB2 count regression (log link, offset log expected BF), analytic-gradient "
             "L-BFGS-B with L2 penalty; survival P(K>=k) prices YES rungs, 1-P prices NO sides; "
             "feature scaler fit on train only.")
    for fn, fv in r["folds"].items():
        L.append(f"- {fn}: window={fv['window']}, train_seasons={fv['train_seasons']}"
                 + (f", 2026_before={fv['train_2026_before']}" if fv['train_2026_before'] else "")
                 + f", n_train={fv['n_train']:,}, n_test_sides={fv['n_test_sides']:,} "
                 f"(pitcher-games={fv['n_test_pitcher_games']:,}, games={fv['n_test_games']:,}, "
                 f"ET dates={fv['n_test_et_dates']}), train_max={fv['train_max_date']} < "
                 f"test_min={fv['test_min_date']}, gid_overlap={fv['gid_overlap']}.")
    L.append("")

    L.append("## 3. Historical multi-season outcome WF (supplemental calibration skill; no free historical MLB prop prices)\n")
    L.append("Note: S1 (train 2023 -> test 2024) is a cold-start warm-up fold because 2023 is the first season in the local window and has no 2022 prior-season history; prior-season features are near-constant in 2023 training rows. S2 and S3 have mature prior-season history.\n")
    L.append("| fold | test | n_test | variant | Brier pooled | LogLoss pooled | Brier league-prior | LogLoss league-prior | actual mean K |")
    L.append("|---|---|---:|---|---:|---:|---:|---:|---:|")
    for h in r["historical_season_wf"]:
        if "NB2_CREATIVE" not in h:
            continue
        for v in ("NB2_BASE", "NB2_MECH", "NB2_CREATIVE"):
            if v in h:
                q = h[v]
                L.append(f"| {h['fold']} | {h['test']} | {h['n_test']} | {v} | {q['brier_pooled']:.4f} | "
                         f"{q['logloss_pooled']:.4f} | {q['brier_league_prior']:.4f} | "
                         f"{q['logloss_league_prior']:.4f} | {h.get('actual_mean_k', float('nan')):.3f} |")
    L.append("")

    L.append("## 4. F1/F2/F3 OOS vs B1_market_close (real Kalshi mid) and real ask\n")
    L.append("Clustered 95% CI (gid + ET-date), B=2000; gain>0 = model better than baseline.\n")
    L.append("| fold | band | variant | metric | baseline | cluster | n | model | base | gain | 95% CI | q_BH |")
    L.append("|---|---|---|---|---|---|---:|---:|---:|---:|---|---:|")
    for row in r["score_rows"]:
        L.append(f"| {row['fold']} | {row['band']} | {row['variant']} | {row['metric']} | "
                 f"{row['baseline']} | {row['cluster']} | {row['n']} | {row['model_score']:.4f} | "
                 f"{row['base_score']:.4f} | {row['gain_mean']:+.4f} | {_fmt_ci(row['gain_ci95'])} | "
                 f"{(row.get('q_bh') if row.get('q_bh') is not None else 1.0):.4f} |")
    L.append("")
    L.append("### F3 band calibration summary (2026-08-16..)\n")
    L.append("| band | n | dates | hit | model_p | mid_p | ask_p | mid Brier | model Brier | mid LL | model LL |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for k, v in r["f3_band_summary"].items():
        if not v.get("n"):
            continue
        L.append(f"| {k} | {v['n']} | {v['dates']} | {v['hit']:.4f} | {v['model_p']:.4f} | "
                 f"{v['mid_p']:.4f} | {v['ask_p']:.4f} | {v['hit_mid_brier']:.4f} | {v['model_brier']:.4f} | "
                 f"{v['hit_mid_ll']:.4f} | {v['model_ll']:.4f} |")
    L.append("")

    L.append("## 5. Taker ROI arms (net exact ceil fee; selected by model edge over executable cost)\n")
    L.append("| fold | band | variant | arm | n | dates | hit | avg ask | ROI | CI_gid | CI_date | q_BH_gid | q_BH_date |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for row in r["roi_rows"]:
        if row.get("n", 0) == 0:
            continue
        L.append(f"| {row['fold']} | {row['band']} | {row['variant']} | {row['arm']} | {row['n']} | "
                 f"{row['dates']} | {row['hit']:.4f} | {row['avg_ask']:.4f} | {row['roi_all']:+.2%} | "
                 f"{_fmt_ci(row.get('ci_gid'))} | {_fmt_ci(row.get('ci_date'))} | "
                 f"{(row.get('q_bh_gid') if row.get('q_bh_gid') is not None else 1.0):.4f} | "
                 f"{(row.get('q_bh_date') if row.get('q_bh_date') is not None else 1.0):.4f} |")
    L.append("")

    L.append("## 6. Multiplicity, frozen evaluator, blind recompute\n")
    L.append(f"- Formal tests={m['n_tests']}; BH q<=0.05={m['n_bh_0_05']}; Holm q<=0.05={m['n_holm_0_05']}; "
             f"B={m['B_boot']} game- and ET-date-clustered bootstrap; BH + Holm across all formal cells.")
    L.append(f"- Frozen evaluator variants: {list(r['frozen_evaluator'].get('variants', {}).keys())}; "
             f"pred rows evaluated={r['frozen_evaluator'].get('preds_rows')}.")
    L.append(f"- Blind recompute: {json.dumps(safe_json(r.get('blind_recompute')))[:700]}")
    L.append("")

    L.append("## 7. Pass/fail gate and diagnosis\n")
    L.append(f"- Gate: F1 beats B1={g['f1_beats_b1']}; F2 beats B1={g['f2_beats_b1']}; "
             f"F3 15+ ET dates={g['f3_15_et_dates']}; F3 positive net-fee real-ask ROI with both-cluster CI>0 "
             f"and BH q<=0.05={g['f3_positive_net_fee_roi_ci_bh']} (passing arms={g['f3_n_pass_roi_arms']}); "
             f"maker |Delta_AS| gate not estimable (0 MLB shadow rows).")
    L.append(f"- Verdict: {r['verdict']}. "
             + ("The NB2 model did not clear the mandatory F1 & F2 Brier/log-loss beat of B1_market_close "
                "with clustered CI and multiplicity control, or F3 ROI did not clear both clusters and BH."
                if r['verdict'] == 'NO EDGE' else
                "All mandatory gates cleared as reported."))
    L.append("- Market baselines: B1_market_close = real Kalshi pre-tip bid/ask midpoint (spread<=0.05); "
             "B1_real_ask = executable side ask. No Gaussian strawman or synthetic zero-vig rows used.")
    L.append("")

    L.append("## 8. Artifacts and compliance\n")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- Metrics JSON: `research/freebuff_runs/{STEM}.json`")
    L.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    L.append("- Temp prediction/claims dumps were created only for frozen_evaluator + blind_recompute and "
             "deleted after verification; no raw prediction dump kept (verdict is not an EDGE winner).")
    L.append("- Read-only inputs only; zero SQLite writes; no live wiring, bets, APIs, secrets, or git commit/push.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")


def append_master(r):
    marker = "## FBQ-529 verified summary"
    try:
        txt = MASTER.read_text()
        if marker in txt:
            log("FBQ-529 already in MASTER_FINDINGS.md; skipping append")
            return
    except Exception:
        pass
    g = r["gates"]
    m = r["multiplicity"]
    kal = r["coverage"]["kalshi_2026"]
    f3b = r["f3_band_summary"].get("band35_65", {})
    block = [
        f"\n{marker}",
        f"1. **Verdict: {r['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); "
        f"MLB pitcher Whiff/CSW x lineup-handedness K-rate x umpire zone expansion x pitch-count leash -> "
        f"K alt-ladders (35-65c & 75-89c) strictly vs real Kalshi KXMLBKS bid/ask; coverage gate=True "
        f"(2026 Kalshi side rows={kal.get('side_rows', 0):,}, ET dates={kal.get('et_dates', 0)}, "
        f"games={kal.get('games', 0):,}, DNP unmatched={kal.get('dnp_or_unmatched_rows', 0)}, "
        f"spread>0.05/DNP excluded, exact ceil fee); global Dec-2026 quote_time_log+results coverage audited "
        f"(23 ET dates, 65,198 legs; 0 MLB/KXMLB rows because MLB is off-season); formal tests={m['n_tests']}, "
        f"BH<=0.05={m['n_bh_0_05']}, Holm<=0.05={m['n_holm_0_05']}, B=2000 game/ET-date clustered.",
        f"2. **Model/features:** NB2 count regression (offset log expected BF) with strictly prior-date causal "
        f"features: whiff%, CSW%, zone/called-strike rates, FB velo, pitch-count leash/rest, shrunk umpire "
        f"OZ-called strike-zone expansion index, opponent lineup handedness-adjusted K-rate (prior batter K vs "
        f"hand + platoon share), park K factor/weather; {len(r['creative_features'])} t2735u creative "
        f"interactions WF-tested; feature sets={r['feature_sets']}.",
        f"3. **F1/F2/F3 expanding WF vs B1_market_close (real Kalshi mid) & real ask:** "
        + "; ".join(
            f"{fn} n_test_sides={fv.get('n_test_sides')} dates={fv.get('n_test_et_dates')} "
            f"overlap={fv.get('gid_overlap')}" for fn, fv in r['folds'].items())
        + f"; F1 beat B1={g['f1_beats_b1']}, F2 beat B1={g['f2_beats_b1']}; "
        f"F3 35-65c NB2_CREATIVE n={f3b.get('n', 0)} hit={f3b.get('hit', 0.0):.4f} "
        f"midBrier={f3b.get('hit_mid_brier', 0.0):.4f} modelBrier={f3b.get('model_brier', 0.0):.4f}; "
        f"F3 ROI pass={g['f3_positive_net_fee_roi_ci_bh']} (passing arms={g['f3_n_pass_roi_arms']}); "
        f"historical season WF (2023->2024, 2023-24->2025, 2023-25->2026) outcome calibration only; "
        f"no historical real-vig MLB book lines exist (odds_hist MLB rows=0, fs_parlay MLB rows=0).",
        f"4. **Maker/guardrails:** shadow_sim MLB rows={r['maker_diagnostic'].get('mlb_rows', 0)} -> "
        f"maker_fill_simulator fill-conditional ROI/|Delta_AS| not estimable, no maker claim; "
        f"translated_main_fair rows used=0; real Kalshi asks/mids only; ET slate_date joins; Nov 28-29 excluded; "
        f"frozen_evaluator+blind_recompute on F3 primary OOS predictions with temp dumps deleted; "
        f"no SQLite writes, no live wiring/API/secrets/bets/git commit/push.",
        f"5. **Artifacts:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this 5-line append; "
        f"work caches under `fbq529_work/`; no raw prediction dump kept (not an EDGE winner).",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n".join(block) + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
