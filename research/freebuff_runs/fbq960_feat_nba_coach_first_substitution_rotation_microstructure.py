#!/usr/bin/env python3
"""FBQ-960: NBA coach rotation microstructure: first-substitution timing,
staggered star pairings and second-unit inheritance -> NBA player prop OOS test.

Research only. Read-only derived inputs; no SQLite opened, no bets, no RFQs/APIs,
no secrets, no live wiring. Writes only under research/freebuff_runs/.

Design
------
1. Reconstruct on-court lineups from local NBA play-by-play substitutions
   2023-24..2026-27 (2023-24/2024-25 full PBP parquet, 2025-26 summary_slim JSON,
   2026-27 raw summary JSON). Box starters + sub events -> lineup timeline.
   Per player-game extract: first-substitution timing, Q1/first-half/full
   on-court seconds, first-half usage (FGA/AST/PTS) while the team's top-usage
   star teammate is off vs on the floor, on-court rate when that star sits,
   on-court at the star's first exit, staggered top-2 star pairings, second-unit
   (both stars off) usage share, after-timeout (ATO) window usage, and shot-diet
   / opportunity-quality event counts (rim, 3PT, assisted FGM, FTA).
   Top-3 team "stars" entering each game are ranked ONLY by strictly prior box
   usage (fga + 0.5*ast per minute, prior 20 games), so stars are causal.
2. Causal per-player state: rolling prior-20-game EB-shrunk means attached with
   strict-earlier-date searchsorted (zero same-day leakage).
3. Historical F1/F2 season walk-forward on fs_nba_base real-vig consensus_main
   (pts, reb, ast, tpm; fair==ask==0 verified). B1_market_close = real-vig
   consensus nv_over. BASE is the minutes-only control (market line + minutes +
   context); ROT adds rotation microstructure; 10 invented candidate variables
   from PBP are each WF-tested vs BASE and included in BH/Holm.
   Pre-registered primary test (chosen before scoring): PTS_OVER_INHERIT_HI
   (2023-24 p67 threshold on rot_inherit_usage_20, ROT model).
4. Dec-2026 F3 real Kalshi asks (KXNBAPTS/KXNBAREB/KXNBAAST/KXNBA3PT) using the
   canonical FBQ-911 Design B rolling-origin 3-fold split (train 12-03..06 ->
   test 12-07..13; train 12-03..13 -> test 12-14..19; train 12-03..19 ->
   test 12-21..27, capped at 12-26 box coverage); fits only on each fold's
   earlier training dates; Nov 28-29 never used for fitting.
5. Fee-adjusted ROI (ceil(7*p*(1-p)*100)/100), spread<=0.05, DNP excluded,
   price-matched placebo, game- and ET-date-clustered B=2000 bootstrap CIs,
   BH and Holm across all tests, frozen_evaluator + blind_recompute on primary
   F3 predictions.

Guardrails: no translated_main_fair rows; real-vig consensus_main historical +
real Kalshi asks F3; no maker-ROI claim; ET slate dates converted from UTC via
America/New_York; no independent SGP baseline; no Nov 28-29 fitting.
"""
from __future__ import annotations

import gc
import glob
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import expit, logit

T0 = time.time()
STUDY = "FBQ-960"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq960_work"
STEM = "fbq960_feat_nba_coach_first_substitution_rotation_microstructure"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
RAW_CACHE = WORK / "raw_player_games.parquet"

CACHE = ROOT / "research/matchup_features/cos095b_impact/cache"
PLAYERS_PARQ = CACHE / "players.parquet"
PBP_2024 = CACHE / "play_by_play_2024.parquet"
PBP_2025 = CACHE / "play_by_play_2025.parquet"
SLIM_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
RAW_SUM_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")
BASE_PATH = ROOT / "research/runpod_gpu/batch16_build/data/fs_nba_base.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
BOX_PATH = ROOT / "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet"
GAMES_PATH = ROOT / "research/runpod_gpu/batch19_build/data/nba_games.parquet"
SHARP_PATH = ROOT / "research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet"
SPLIT_PATH = HERE / "fbq911_canonical_dec2026_split.json"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"

ET = ZoneInfo("America/New_York")
SEED = 9602026
B_BOOT = 2000
C_MODEL = 0.05
TAKER = 0.07
SPREAD_MAX = 0.05
ASK_LO, ASK_HI = 0.10, 0.90
MIN_CELL_N = 30
MIN_ROI_N = 10
MIN_FIT_N = 60
EB_K = 3.0
NOV_EXCL = {"11-28", "11-29"}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
F3_TRAIN_START = "2026-12-03"
F3_TEST_END = "2026-12-26"
F3_DESIGN_B = [
    {"fold": "F3_f1", "train_start": "2026-12-03", "train_end": "2026-12-06",
     "test_start": "2026-12-07", "test_end": "2026-12-13"},
    {"fold": "F3_f2", "train_start": "2026-12-03", "train_end": "2026-12-13",
     "test_start": "2026-12-14", "test_end": "2026-12-19"},
    {"fold": "F3_f3", "train_start": "2026-12-03", "train_end": "2026-12-19",
     "test_start": "2026-12-21", "test_end": "2026-12-26"},
]

TEAM_FIX = {
    "UTA": "UTAH", "UTH": "UTAH", "NOP": "NO", "NOH": "NO", "NOK": "NO",
    "NYK": "NY", "GSW": "GS", "GOS": "GS", "BRK": "BKN", "NJN": "BKN",
    "PHO": "PHX", "SAS": "SA", "SAN": "SA", "WAS": "WSH", "WASN": "WSH",
    "CHO": "CHA", "CHH": "CHA", "DENV": "DEN",
}


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FB = _load_mod("fbq550_helpers", F550_PATH)
bh_adjust = FB.bh_adjust
holm_adjust = FB.holm_adjust
boot_two_metrics = FB.boot_two_metrics
boot_roi = FB.boot_roi
boot_diff_means = FB.boot_diff_means
OffsetLogit = FB.OffsetLogit


def norm_team(x) -> str:
    s = str(x or "").strip().upper()
    return TEAM_FIX.get(s, s)


def norm_name(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    s = s.lower().strip().replace("\u2019", "'")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def et_date(raw) -> str:
    try:
        s = str(raw or "").strip()
        if not s:
            return ""
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo("UTC"))
        return dt.astimezone(ET).strftime("%Y-%m-%d")
    except Exception:
        return str(raw or "")[:10]


def ex_date(d) -> bool:
    return str(d or "")[5:10] in NOV_EXCL


def taker_fee(price):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def pct(x):
    if x is None or not np.isfinite(x):
        return "n/a"
    return f"{100.0 * x:+.2f}%"


def fmt(x, d=4):
    if x is None or not np.isfinite(x):
        return "n/a"
    return f"{x:.{d}f}"


def fmt_ci(ci, d=4):
    if ci is None or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{ci[0]:+.{d}f}, {ci[1]:+.{d}f}]"


def pct_ci(ci):
    if ci is None or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{100 * ci[0]:+.2f}%, {100 * ci[1]:+.2f}%]"


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return None if (math.isnan(x) or math.isinf(x)) else x
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    if o is None:
        return None
    return o


_TESTS: list[dict] = []
_SEED_I = [0]


def next_seed() -> int:
    _SEED_I[0] += 1
    return SEED + 1000 * _SEED_I[0]


def add_test(rec: dict) -> dict:
    _TESTS.append(rec)
    return rec


def clock_sec(s):
    if s is None:
        return None
    s = str(s).strip()
    if not s:
        return None
    try:
        if ":" in s:
            m, sec = s.split(":")
            return float(m) * 60.0 + float(sec)
        return float(s)
    except Exception:
        return None


SEASON_LABEL = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}


# ===========================================================================
# 1. Box maps + causal star ranking (strictly prior box usage)
# ===========================================================================
def load_box():
    con = duckdb.connect()
    con.execute("SET threads=2")
    con.execute("SET memory_limit='900MB'")
    bx = con.execute(f"""
        SELECT CAST(gid AS VARCHAR) gid, CAST(pid AS VARCHAR) pid, CAST(team AS VARCHAR) team,
               CAST(date AS VARCHAR) date, CAST(season AS INTEGER) season,
               CAST(posg AS VARCHAR) posg, TRY_CAST(starter AS DOUBLE) starter,
               TRY_CAST(min AS DOUBLE) min, TRY_CAST(pts AS DOUBLE) pts,
               TRY_CAST(reb AS DOUBLE) reb, TRY_CAST(ast AS DOUBLE) ast,
               TRY_CAST(fga AS DOUBLE) fga, TRY_CAST(fgm AS DOUBLE) fgm,
               TRY_CAST(tpm AS DOUBLE) tpm, TRY_CAST(fta AS DOUBLE) fta,
               CAST(player_name AS VARCHAR) player_name
        FROM read_parquet('{PLAYERS_PARQ}')
    """).df()
    con.close()
    bx["gid"] = bx["gid"].astype(str)
    bx["pid"] = bx["pid"].astype(str)
    bx["team_n"] = bx["team"].map(norm_team)
    bx["date_et"] = bx["date"].astype(str).str[:10]
    for c in ["starter", "min", "pts", "reb", "ast", "fga", "fgm", "tpm", "fta"]:
        bx[c] = pd.to_numeric(bx[c], errors="coerce").fillna(0.0)
    bx = bx.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    played = bx[bx["min"] > 0].copy()
    played["actions"] = played["fga"] + 0.5 * played["ast"]
    g = played.groupby("pid", sort=False)
    played["cnt"] = g.cumcount()
    played["pa20"] = g["actions"].transform(lambda s: s.rolling(20, min_periods=1).sum())
    played["pm20"] = g["min"].transform(lambda s: s.rolling(20, min_periods=1).sum())
    played["p_usage_raw"] = (played["pa20"] + 6.0) / (played["pm20"] + 30.0)
    played["prior_usage"] = g["p_usage_raw"].shift(1)
    played["prior_min"] = (g["pm20"].shift(1) + 30.0 * 12.0) / (g["cnt"].shift(1) + 30.0)
    pmap = played.set_index(["gid", "pid"])[["prior_usage", "prior_min"]].to_dict("index")
    star_ranks = {}
    for (gid, tm), gg in bx.groupby(["gid", "team_n"], sort=False):
        rows = []
        for r in gg.itertuples(index=False):
            v = pmap.get((str(gid), str(r.pid)), {})
            pu = v.get("prior_usage")
            if pu is None or not np.isfinite(pu):
                pu = 0.15 if r.starter > 0.5 else 0.05
            rows.append((float(pu), int(r.starter > 0.5), str(r.pid)))
        rows.sort(key=lambda x: (-x[0], -x[1], x[2]))
        star_ranks[(str(gid), str(tm))] = [x[2] for x in rows[:3]]
    box = {}
    for r in bx.itertuples(index=False):
        gid = str(r.gid)
        d = box.setdefault(gid, {"date_et": str(r.date_et), "season": int(r.season),
                                 "rows": {}, "starters": defaultdict(set)})
        d["rows"][str(r.pid)] = {
            "team": str(r.team_n), "starter": int(r.starter > 0.5),
            "min": float(r.min), "pts": float(r.pts), "reb": float(r.reb),
            "ast": float(r.ast), "fga": float(r.fga), "fgm": float(r.fgm),
            "tpm": float(r.tpm), "fta": float(r.fta),
            "player_name": str(r.player_name or ""),
        }
        if int(r.starter > 0.5) == 1:
            d["starters"][str(r.team_n)].add(str(r.pid))
    log(f"box rows={len(bx):,} games={len(box):,} seasons="
        f"{bx.groupby('season')['gid'].nunique().to_dict()}")
    return bx, box, star_ranks


# ===========================================================================
# 2. PBP extraction: lineups, first-sub timing, star-off inheritance, shot diet
# ===========================================================================
def parse_text_shot(tl: str, txt_l: str):
    if "free throw" in tl:
        return {"is_ft": True, "fga": False, "made": ("makes" in txt_l), "three": False,
                "dist": np.nan, "rim": False, "assist": False}
    if any(k in tl for k in ("jump ball", "rebound", "foul", "turnover", "violation",
                             "timeout", "substitution", "ejection")):
        return None
    shot_keys = ("shot", "layup", "dunk", "tip", "hook", "jumper", "fadeaway", "bank")
    if not any(k in tl for k in shot_keys):
        return None
    made = ("makes" in txt_l) or (" made " in (" " + txt_l + " "))
    three = ("three point" in txt_l) or ("3-point" in txt_l) or ("3pt" in txt_l)
    m = re.search(r"(\d+)-foot", txt_l)
    dist = float(m.group(1)) if m else np.nan
    rim = ("dunk" in tl or "layup" in tl) or (np.isfinite(dist) and dist <= 4.0)
    assist = ("assists" in txt_l) or ("assist" in txt_l)
    return {"is_ft": False, "fga": True, "made": made, "three": three,
            "dist": dist, "rim": rim, "assist": assist}


def new_prow(gid, date_et, season, team, pid, br):
    return {
        "gid": str(gid), "date_et": str(date_et), "season": int(season),
        "team": str(team), "pid": str(pid),
        "starter": float(br.get("starter", 0)) if br else 0.0,
        "box_min": float(br.get("min", 0.0)) if br else 0.0,
        "box_pts": float(br.get("pts", 0.0)) if br else 0.0,
        "box_reb": float(br.get("reb", 0.0)) if br else 0.0,
        "box_ast": float(br.get("ast", 0.0)) if br else 0.0,
        "box_fga": float(br.get("fga", 0.0)) if br else 0.0,
        "box_fgm": float(br.get("fgm", 0.0)) if br else 0.0,
        "box_tpm": float(br.get("tpm", 0.0)) if br else 0.0,
        "box_fta": float(br.get("fta", 0.0)) if br else 0.0,
        "is_s1": 0.0, "is_s2": 0.0, "is_s3": 0.0,
        "is_first_sub_in": 0.0, "is_first_sub_out": 0.0,
        "player_first_out_t": np.nan, "player_first_in_t": np.nan,
        "on_at_s1_exit": 0.0, "on_at_s2_exit": 0.0, "on_at_s3_exit": 0.0,
        "sec_q1": 0.0, "sec_first6": 0.0, "sec_h1": 0.0, "sec_reg": 0.0,
        "fga_q1": 0.0, "ast_q1": 0.0, "pts_q1": 0.0, "fta_q1": 0.0,
        "fga_first6": 0.0, "ast_first6": 0.0, "pts_first6": 0.0,
        "fga_h1": 0.0, "ast_h1": 0.0, "pts_h1": 0.0,
        "fga_reg": 0.0, "ast_reg": 0.0, "pts_reg": 0.0, "fta_reg": 0.0, "fgm_reg": 0.0,
        "fga_rim": 0.0, "fga_3": 0.0, "fgm_assisted": 0.0,
        "ato_h1_sec": 0.0, "ato_reg_sec": 0.0,
        "ato_reg_fga": 0.0, "ato_reg_ast": 0.0, "ato_reg_pts": 0.0,
    }


def extract_game(gid, date_et, season, events, tmap, bg, star_map):
    """Per-team top-3 stars star_map={team:[s1,s2,s3]}; slot rank 1..3."""
    post = {"n": 0, "skip": 0, "ot": 0, "bad_subs": 0,
            "fga_abs": 0.0, "fga_n": 0, "fga_exact": 0,
            "ast_abs": 0.0, "ast_n": 0, "ast_exact": 0,
            "pts_abs": 0.0, "pts_n": 0, "pts_exact": 0}
    starters = {tm: set(v) for tm, v in bg["starters"].items()}
    if len(starters) != 2 or any(len(v) != 5 for v in starters.values()):
        post["skip"] = 1
        return [], post
    teams = sorted(starters.keys())
    if not events:
        post["skip"] = 1
        return [], post
    evs = sorted(events, key=lambda x: (x["t_abs"], x["idx"]))
    if max(e["t_abs"] for e in evs) < 2600.0:
        post["skip"] = 1
        return [], post
    is_ot = any(e["t_abs"] > 2881.0 for e in evs)
    post["ot"] = int(is_ot)
    post["n"] = 1

    lineup = {tm: set(v) for tm, v in starters.items()}
    stars = {}
    for tm in teams:
        sl = star_map.get(tm, [])
        pad = [x for x in sorted(starters[tm]) if x not in sl]
        sl = list(sl) + pad
        stars[tm] = sl[:3]
    rank_of = {}
    for tm in teams:
        for k, pid in enumerate(stars[tm], start=1):
            rank_of[(tm, pid)] = k

    prows = {}
    for tm in teams:
        for pid, br in bg["rows"].items():
            if br["team"] == tm and br["min"] > 0:
                p = new_prow(gid, date_et, season, tm, pid, br)
                r = rank_of.get((tm, pid))
                if r:
                    p[f"is_s{r}"] = 1.0
                prows[(tm, pid)] = p
        for pid in starters[tm]:
            if (tm, pid) not in prows:
                p = new_prow(gid, date_et, season, tm, pid, bg["rows"].get(pid))
                r = rank_of.get((tm, pid))
                if r:
                    p[f"is_s{r}"] = 1.0
                prows[(tm, pid)] = p

    def prow(tm, pid):
        key = (tm, pid)
        if key not in prows:
            br = bg["rows"].get(pid)
            p = new_prow(gid, date_et, season, tm, pid, br)
            r = rank_of.get((tm, pid))
            if r:
                p[f"is_s{r}"] = 1.0
            prows[key] = p
        return prows[key]

    team = {}
    for tm in teams:
        team[tm] = {
            "first_sub_t": np.nan, "first_sub_done": False,
            "n_timeouts": 0, "timeout_times": [], "sub_times": [],
            "s_exit_t": {k: np.nan for k in (1, 2, 3)},
            "s_exit_done": {k: False for k in (1, 2, 3)},
            "team_off_h1_sec": {k: 0.0 for k in (1, 2, 3)},
            "team_off_h1_fga": {k: 0.0 for k in (1, 2, 3)},
            "team_off_h1_ast": {k: 0.0 for k in (1, 2, 3)},
            "team_both_off_h1_sec": 0.0, "team_both_off_h1_fga": 0.0,
            "team_both_off_h1_ast": 0.0,
            "team_q1_stagger_sec": 0.0, "team_q1_sec": 0.0,
            "team_first6_fga": 0.0,
            "team_ato_reg_fga": 0.0, "team_ato_reg_ast": 0.0,
            "team_ato_reg_pts": 0.0,
        }
    ato_until = {tm: -1.0 for tm in teams}

    def advance(prev_t, t):
        if t <= prev_t:
            return
        for tm in teams:
            lin = lineup[tm]
            o_q1 = max(0.0, min(t, 720.0) - max(prev_t, 0.0))
            o_f6 = max(0.0, min(t, 360.0) - max(prev_t, 0.0))
            o_h1 = max(0.0, min(t, 1440.0) - max(prev_t, 0.0))
            o_reg = max(0.0, min(t, 2880.0) - max(prev_t, 0.0))
            ato_end = ato_until[tm]
            o_ato_h1 = max(0.0, min(t, 1440.0, ato_end) - max(prev_t, 0.0)) if ato_end > prev_t else 0.0
            o_ato_reg = max(0.0, min(t, 2880.0, ato_end) - max(prev_t, 0.0)) if ato_end > prev_t else 0.0
            s1, s2, s3 = stars[tm]
            star_in = {1: s1 in lin, 2: s2 in lin, 3: s3 in lin}
            both_off = (not star_in[1]) and (not star_in[2])
            stagger = (star_in[1] != star_in[2])
            trec = team[tm]
            if o_q1 > 0:
                trec["team_q1_sec"] += o_q1
                if stagger:
                    trec["team_q1_stagger_sec"] += o_q1
            if o_h1 > 0:
                for k in (1, 2, 3):
                    if not star_in[k]:
                        trec["team_off_h1_sec"][k] += o_h1
                if both_off:
                    trec["team_both_off_h1_sec"] += o_h1
            for pid in list(lin):
                p = prow(tm, pid)
                p["sec_q1"] += o_q1
                p["sec_first6"] += o_f6
                p["sec_h1"] += o_h1
                p["sec_reg"] += o_reg
                p["ato_reg_sec"] += o_ato_reg
                p["ato_h1_sec"] += o_ato_h1
                if o_h1 > 0:
                    for k in (1, 2, 3):
                        if star_in[k]:
                            p[f"on_h1_sec_{k}"] = p.get(f"on_h1_sec_{k}", 0.0) + o_h1
                        else:
                            p[f"off_h1_sec_{k}"] = p.get(f"off_h1_sec_{k}", 0.0) + o_h1
                    if both_off:
                        p["both_off_h1_sec"] = p.get("both_off_h1_sec", 0.0) + o_h1
            # on_reg overlap for stars not needed; on_h1 sufficient

    def bump_shot(tm, t, sh, assister, made, three, rim, is_ft):
        if tm not in lineup:
            return
        lin = lineup[tm]
        if t > 2880.0:
            return
        in_q1 = t < 720.0
        in_f6 = t < 360.0
        in_h1 = t < 1440.0
        s1, s2, s3 = stars[tm]
        star_off = {1: s1 not in lin, 2: s2 not in lin, 3: s3 not in lin}
        both_off = star_off[1] and star_off[2]
        in_ato = t < ato_until[tm]
        trec = team[tm]
        if is_ft:
            if sh and sh in lin:
                p = prow(tm, sh)
                p["fta_reg"] += 1.0
                if in_q1:
                    p["fta_q1"] += 1.0
                if made:
                    p["pts_reg"] += 1.0
                    if in_q1:
                        p["pts_q1"] += 1.0
                    if in_f6:
                        p["pts_first6"] += 1.0
                    if in_h1:
                        p["pts_h1"] += 1.0
                        for k in (1, 2, 3):
                            if star_off[k]:
                                p[f"off_h1_pts_{k}"] = p.get(f"off_h1_pts_{k}", 0.0) + 1.0
                        if both_off:
                            p["both_off_h1_pts"] = p.get("both_off_h1_pts", 0.0) + 1.0
                    if in_ato:
                        p["ato_reg_pts"] += 1.0
                        trec["team_ato_reg_pts"] += 1.0
            return
        pts_val = (3.0 if three else 2.0) if made else 0.0
        if in_f6:
            trec["team_first6_fga"] += 1.0
        if in_h1:
            for k in (1, 2, 3):
                if star_off[k]:
                    trec["team_off_h1_fga"][k] += 1.0
            if both_off:
                trec["team_both_off_h1_fga"] += 1.0
        if in_ato:
            trec["team_ato_reg_fga"] += 1.0
            trec["team_ato_reg_pts"] += pts_val
        if sh and sh in lin:
            p = prow(tm, sh)
            p["fga_reg"] += 1.0
            if in_q1:
                p["fga_q1"] += 1.0
            if in_f6:
                p["fga_first6"] += 1.0
            if in_h1:
                p["fga_h1"] += 1.0
                for k in (1, 2, 3):
                    if star_off[k]:
                        p[f"off_h1_fga_{k}"] = p.get(f"off_h1_fga_{k}", 0.0) + 1.0
                if both_off:
                    p["both_off_h1_fga"] = p.get("both_off_h1_fga", 0.0) + 1.0
            if in_ato:
                p["ato_reg_fga"] += 1.0
            if three:
                p["fga_3"] += 1.0
            if rim:
                p["fga_rim"] += 1.0
            if made:
                p["fgm_reg"] += 1.0
                p["pts_reg"] += pts_val
                if in_q1:
                    p["pts_q1"] += pts_val
                if in_f6:
                    p["pts_first6"] += pts_val
                if in_h1:
                    p["pts_h1"] += pts_val
                    for k in (1, 2, 3):
                        if star_off[k]:
                            p[f"off_h1_pts_{k}"] = p.get(f"off_h1_pts_{k}", 0.0) + pts_val
                if in_ato:
                    p["ato_reg_pts"] += pts_val
                if assister and assister in lin:
                    p["fgm_assisted"] += 1.0
        if assister and assister in lin:
            pa = prow(tm, assister)
            pa["ast_reg"] += 1.0
            if in_q1:
                pa["ast_q1"] += 1.0
            if in_f6:
                pa["ast_first6"] += 1.0
            if in_h1:
                pa["ast_h1"] += 1.0
                for k in (1, 2, 3):
                    if star_off[k]:
                        pa[f"off_h1_ast_{k}"] = pa.get(f"off_h1_ast_{k}", 0.0) + 1.0
                if both_off:
                    pa["both_off_h1_ast"] = pa.get("both_off_h1_ast", 0.0) + 1.0
            if in_ato:
                pa["ato_reg_ast"] += 1.0
                trec["team_ato_reg_ast"] += 1.0
            if in_h1:
                for k in (1, 2, 3):
                    if star_off[k]:
                        trec["team_off_h1_ast"][k] += 1.0
                if both_off:
                    trec["team_both_off_h1_ast"] += 1.0

    prev_t = 0.0
    for ev in evs:
        t_raw = float(ev["t_abs"])
        if t_raw > 2880.0:
            advance(prev_t, 2880.0)
            prev_t = 2880.0
            break
        t = max(0.0, t_raw)
        advance(prev_t, t)
        prev_t = t
        tm = tmap.get(str(ev.get("team_id"))) if ev.get("team_id") is not None else ev.get("team")
        if tm not in lineup:
            tm2 = ev.get("team")
            if tm2 in lineup:
                tm = tm2
            else:
                tm = None
        kind = ev.get("kind")
        if tm is None:
            continue
        if kind == "sub":
            pin, pout = ev.get("p_in"), ev.get("p_out")
            trec = team[tm]
            if pin and pout:
                pin, pout = str(pin), str(pout)
                trec["sub_times"].append(t)
                if not trec["first_sub_done"]:
                    trec["first_sub_done"] = True
                    trec["first_sub_t"] = t
                    prow(tm, pin)["is_first_sub_in"] = 1.0
                    prow(tm, pout)["is_first_sub_out"] = 1.0
                pp = prow(tm, pin)
                if not np.isfinite(pp["player_first_in_t"]):
                    pp["player_first_in_t"] = t
                po = prow(tm, pout)
                if not np.isfinite(po["player_first_out_t"]):
                    po["player_first_out_t"] = t
                for k in (1, 2, 3):
                    if pout == stars[tm][k - 1] and not trec["s_exit_done"][k]:
                        trec["s_exit_done"][k] = True
                        trec["s_exit_t"][k] = t
                if (pin in lineup[tm]) or (pout not in lineup[tm]):
                    post["bad_subs"] += 1
                lineup[tm].discard(pout)
                lineup[tm].add(pin)
                for k in (1, 2, 3):
                    if trec["s_exit_done"][k] and abs(trec["s_exit_t"][k] - t) < 1e-9:
                        for pid in lineup[tm]:
                            prow(tm, pid)[f"on_at_s{k}_exit"] = 1.0
        elif kind == "shot":
            bump_shot(tm, t, str(ev["shooter"]) if ev.get("shooter") else None,
                      str(ev["assister"]) if ev.get("assister") else None,
                      bool(ev.get("made")), bool(ev.get("three")), bool(ev.get("rim")),
                      bool(ev.get("is_ft")))
        elif kind == "timeout":
            team[tm]["n_timeouts"] += 1
            team[tm]["timeout_times"].append(t)
            ato_until[tm] = t + 90.0

    if prev_t < 2880.0:
        advance(prev_t, 2880.0)
        prev_t = 2880.0

    out_rows = []
    for tm in teams:
        trec = team[tm]
        n_to = trec["n_timeouts"]
        if n_to > 0 and trec["sub_times"]:
            n_hit = 0
            for tt in trec["timeout_times"]:
                if any(tt - 1e-9 <= st <= tt + 45.0 for st in trec["sub_times"]):
                    n_hit += 1
            ato_sub_rate = n_hit / float(n_to)
        elif n_to > 0:
            ato_sub_rate = 0.0
        else:
            ato_sub_rate = np.nan
        for (tm2, pid), p in prows.items():
            if tm2 != tm:
                continue
            if p["box_min"] <= 0 and p["sec_reg"] <= 0 and p["fga_reg"] <= 0 and p["ast_reg"] <= 0:
                continue
            p["opp"] = [x for x in teams if x != tm][0]
            p["first_sub_t"] = trec["first_sub_t"]
            p["s1_first_sit_t"] = trec["s_exit_t"][1]
            p["s2_first_sit_t"] = trec["s_exit_t"][2]
            p["s3_first_sit_t"] = trec["s_exit_t"][3]
            p["team_n_timeouts"] = float(n_to)
            p["team_ato_sub_rate"] = ato_sub_rate
            p["team_q1_stagger_sec"] = trec["team_q1_stagger_sec"]
            p["team_q1_sec"] = trec["team_q1_sec"]
            p["team_first6_fga"] = trec["team_first6_fga"]
            p["team_ato_reg_fga"] = trec["team_ato_reg_fga"]
            p["team_ato_reg_ast"] = trec["team_ato_reg_ast"]
            p["team_ato_reg_pts"] = trec["team_ato_reg_pts"]
            for k in (1, 2, 3):
                p[f"team_off_h1_sec_{k}"] = trec["team_off_h1_sec"][k]
                p[f"team_off_h1_fga_{k}"] = trec["team_off_h1_fga"][k]
                p[f"team_off_h1_ast_{k}"] = trec["team_off_h1_ast"][k]
            p["team_both_off_h1_sec"] = trec["team_both_off_h1_sec"]
            p["team_both_off_h1_fga"] = trec["team_both_off_h1_fga"]
            p["team_both_off_h1_ast"] = trec["team_both_off_h1_ast"]
            out_rows.append(p)

    if not is_ot:
        for (tm, pid), p in prows.items():
            br = bg["rows"].get(pid)
            if br is None or br["min"] <= 0:
                continue
            post["fga_n"] += 1
            post["fga_abs"] += abs(p["fga_reg"] - br["fga"])
            post["fga_exact"] += int(abs(p["fga_reg"] - br["fga"]) < 1e-6)
            post["ast_n"] += 1
            post["ast_abs"] += abs(p["ast_reg"] - br["ast"])
            post["ast_exact"] += int(abs(p["ast_reg"] - br["ast"]) < 1e-6)
            post["pts_n"] += 1
            post["pts_abs"] += abs(p["pts_reg"] - br["pts"])
            post["pts_exact"] += int(abs(p["pts_reg"] - br["pts"]) < 1e-6)
    return out_rows, post


def _star_map(gid, bg, star_ranks):
    out = {}
    for tm in bg["starters"].keys():
        sl = list(star_ranks.get((str(gid), str(tm)), []))
        if len(sl) < 3:
            sl += [x for x in bg["starters"][tm] if x not in sl]
        out[tm] = sl[:3]
    return out


def extract_all(box, star_ranks):
    log("extracting PBP rotation microstructure 2023-24..2026-27 ...")
    all_rows = []
    agg = defaultdict(float)
    agg_src = {}

    def add_post(p):
        for k, v in p.items():
            agg[k] += v

    def parse_parquet(pbp_path, season_int):
        gids = sorted(g for g, d in box.items() if d["season"] == season_int)
        con = duckdb.connect()
        con.execute("SET threads=2")
        con.execute("SET memory_limit='900MB'")
        tm_df = con.execute(f"""
            SELECT DISTINCT CAST(game_id AS VARCHAR) gid, home_team_id, home_team_abbrev,
                            away_team_id, away_team_abbrev
            FROM read_parquet('{pbp_path}')
        """).df()
        tmap_by_gid = {}
        for r in tm_df.itertuples(index=False):
            tmap_by_gid[str(r.gid)] = {
                str(int(r.home_team_id)): norm_team(r.home_team_abbrev),
                str(int(r.away_team_id)): norm_team(r.away_team_abbrev),
            }
        n_ok = 0
        for i in range(0, len(gids), 60):
            chunk = gids[i:i + 60]
            in_list = ",".join("'" + g.replace("'", "") + "'" for g in chunk)
            df = con.execute(f"""
                SELECT CAST(game_id AS VARCHAR) gid, order_index, period_number,
                       clock_display_value, type_text, text, team_id,
                       sub_in_player_id, sub_out_player_id, is_substitution,
                       shooting_play, is_field_goal, is_free_throw, is_made_shot,
                       is_assisted, shot_distance, score_value, athlete_id_1,
                       athlete_id_2, is_timeout
                FROM read_parquet('{pbp_path}')
                WHERE CAST(game_id AS VARCHAR) IN ({in_list})
                ORDER BY CAST(game_id AS VARCHAR), order_index
            """).df()
            if not len(df):
                continue
            for gid, g in df.groupby("gid", sort=False):
                gstr = str(gid)
                bg = box.get(gstr)
                if bg is None or bg["season"] != season_int:
                    continue
                tmap = tmap_by_gid.get(gstr, {})
                events = []
                for idx, r in enumerate(g.itertuples(index=False)):
                    per = int(r.period_number) if pd.notna(r.period_number) else 0
                    rem = clock_sec(r.clock_display_value)
                    if per < 1 or rem is None:
                        continue
                    plen = 720.0 if per <= 4 else 300.0
                    pstart = (per - 1) * 720.0 if per <= 4 else 2880.0 + (per - 5) * 300.0
                    rem = max(0.0, min(rem, plen))
                    t_abs = pstart + (plen - rem)
                    tl = str(r.type_text or "").lower()
                    tl_txt = str(r.text or "").lower()
                    tm = tmap.get(str(int(r.team_id))) if pd.notna(r.team_id) else None
                    is_sub = bool(r.is_substitution) or ("substitution" in tl)
                    if is_sub:
                        pin = str(int(r.sub_in_player_id)) if pd.notna(r.sub_in_player_id) else None
                        pout = str(int(r.sub_out_player_id)) if pd.notna(r.sub_out_player_id) else None
                        events.append({"t_abs": t_abs, "idx": idx, "team": tm,
                                       "kind": "sub", "p_in": pin, "p_out": pout})
                        continue
                    if bool(r.is_timeout) or "timeout" in tl:
                        events.append({"t_abs": t_abs, "idx": idx, "team": tm,
                                       "kind": "timeout"})
                        continue
                    if r.is_free_throw or ("free throw" in tl):
                        sh = str(int(r.athlete_id_1)) if pd.notna(r.athlete_id_1) else None
                        made = bool(r.score_value and float(r.score_value) > 0)
                        events.append({"t_abs": t_abs, "idx": idx, "team": tm,
                                       "kind": "shot", "is_ft": True, "shooter": sh,
                                       "assister": None, "made": made, "three": False,
                                       "rim": False})
                        continue
                    if (bool(r.is_field_goal) or bool(r.shooting_play)) and pd.notna(r.athlete_id_1):
                        sh = str(int(r.athlete_id_1))
                        ass = str(int(r.athlete_id_2)) if (bool(r.is_assisted) and pd.notna(r.athlete_id_2)) else None
                        made = bool(r.is_made_shot)
                        three = ("three point" in tl_txt) or ("3-point" in tl_txt) or (made and float(r.score_value or 0) == 3)
                        dist = float(r.shot_distance) if pd.notna(r.shot_distance) else np.nan
                        rim = bool(np.isfinite(dist) and dist <= 4.0)
                        events.append({"t_abs": t_abs, "idx": idx, "team": tm,
                                       "kind": "shot", "is_ft": False, "shooter": sh,
                                       "assister": ass, "made": made, "three": three,
                                       "rim": rim})
                if not events:
                    continue
                sm = _star_map(gstr, bg, star_ranks)
                rows, post = extract_game(gstr, bg["date_et"], season_int, events,
                                          {}, bg, sm)
                all_rows.extend(rows)
                add_post(post)
                n_ok += int(post["n"])
            del df
            gc.collect()
        con.close()
        agg_src[SEASON_LABEL.get(season_int, str(season_int))] = {
            "games_parsed": int(n_ok), "pbp_rows_source": "parquet"}

    def parse_json(pattern, kind, season_int):
        files = sorted(glob.glob(pattern))
        n_files = 0
        n_ok = 0
        for p in files:
            n_files += 1
            try:
                d = json.load(open(p))
            except Exception:
                continue
            if kind == "slim":
                gid = str(d.get("id", ""))
                raw_date = str(d.get("date", ""))
                tmap = {str(c.get("id")): norm_team(c.get("abbr")) for c in (d.get("competitors") or [])}
                plays = d.get("plays") or []
            else:
                hdr = d.get("header") or {}
                gid = str(hdr.get("id", ""))
                comps = hdr.get("competitions") or [{}]
                raw_date = str(comps[0].get("date", "") if comps else "")
                tmap = {}
                for t in (d.get("boxscore") or {}).get("teams") or []:
                    tm = t.get("team") or {}
                    if tm.get("id") and tm.get("abbreviation"):
                        tmap[str(tm["id"])] = norm_team(tm["abbreviation"])
                plays = d.get("plays") or []
            bg = box.get(gid)
            if bg is None or bg["season"] != season_int or not plays:
                continue
            date_et = et_date(raw_date) if raw_date else bg["date_et"]
            events = []
            for idx, pl in enumerate(plays):
                if kind == "slim":
                    per = pl.get("p")
                    clk = pl.get("c")
                    typ = str(pl.get("t") or "")
                    tm_id = pl.get("tm")
                    txt = str(pl.get("x") or "")
                    ath = pl.get("ath") or []
                else:
                    per = (pl.get("period") or {}).get("number")
                    clk = (pl.get("clock") or {}).get("displayValue")
                    typ = str((pl.get("type") or {}).get("text") or "")
                    tm_id = (pl.get("team") or {}).get("id")
                    txt = str(pl.get("text") or "")
                    ath = [str(((x.get("athlete") or {}).get("id", ""))) for x in (pl.get("participants") or [])]
                try:
                    per_i = int(per)
                except Exception:
                    continue
                rem = clock_sec(clk)
                if per_i < 1 or rem is None:
                    continue
                plen = 720.0 if per_i <= 4 else 300.0
                pstart = (per_i - 1) * 720.0 if per_i <= 4 else 2880.0 + (per_i - 5) * 300.0
                rem = max(0.0, min(rem, plen))
                t_abs = pstart + (plen - rem)
                tl = typ.lower()
                tm = tmap.get(str(tm_id)) if tm_id is not None else None
                if "substitution" in tl:
                    pin = str(ath[0]) if len(ath) >= 2 else None
                    pout = str(ath[1]) if len(ath) >= 2 else None
                    events.append({"t_abs": t_abs, "idx": idx, "team": tm,
                                   "kind": "sub", "p_in": pin, "p_out": pout})
                    continue
                if "timeout" in tl:
                    events.append({"t_abs": t_abs, "idx": idx, "team": tm, "kind": "timeout"})
                    continue
                sh = parse_text_shot(tl, txt.lower())
                if sh is None:
                    continue
                shooter = str(ath[0]) if (sh["fga"] or sh["is_ft"]) and len(ath) >= 1 else None
                assister = None
                if sh["assist"] and len(ath) >= 2:
                    assister = str(ath[1])
                events.append({"t_abs": t_abs, "idx": idx, "team": tm, "kind": "shot",
                               "is_ft": sh["is_ft"], "shooter": shooter,
                               "assister": assister, "made": sh["made"],
                               "three": sh["three"], "rim": sh["rim"]})
            if not events:
                continue
            sm = _star_map(gid, bg, star_ranks)
            rows, post = extract_game(gid, date_et, season_int, events, tmap, bg, sm)
            all_rows.extend(rows)
            add_post(post)
            n_ok += int(post["n"])
        agg_src[SEASON_LABEL.get(season_int, str(season_int))] = {
            "files": int(n_files), "games_parsed": int(n_ok), "pbp_rows_source": kind}

    parse_parquet(PBP_2024, 2023)
    parse_parquet(PBP_2025, 2024)
    parse_json(SLIM_GLOB, "slim", 2025)
    parse_json(RAW_SUM_GLOB, "raw", 2026)

    raw = pd.DataFrame(all_rows)
    raw = raw.drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)
    raw["date_ord"] = pd.to_datetime(raw["date_et"], errors="coerce").map(
        lambda x: x.toordinal() if pd.notna(x) else -1).astype(np.int64)
    audit = {
        "sources": agg_src,
        "rows": int(len(raw)),
        "games": int(raw["gid"].nunique()),
        "dates": int(raw["date_et"].nunique()),
        "season_counts": {str(k): int(v) for k, v in raw["season"].map(SEASON_LABEL).value_counts().items()},
        "skipped_games": int(agg.get("skip", 0)),
        "ot_games": int(agg.get("ot", 0)),
        "bad_subs": int(agg.get("bad_subs", 0)),
        "fga_mae": float(agg["fga_abs"] / max(1, agg["fga_n"])),
        "fga_exact": float(agg["fga_exact"] / max(1, agg["fga_n"])),
        "ast_mae": float(agg["ast_abs"] / max(1, agg["ast_n"])),
        "ast_exact": float(agg["ast_exact"] / max(1, agg["ast_n"])),
        "pts_mae": float(agg["pts_abs"] / max(1, agg["pts_n"])),
        "pts_exact": float(agg["pts_exact"] / max(1, agg["pts_n"])),
        "first_sub_found_frac": float(
            raw.drop_duplicates(["gid", "team"])["first_sub_t"].notna().mean()),
        "star1_exit_found_frac": float(
            raw.drop_duplicates(["gid", "team"])["s1_first_sit_t"].notna().mean()),
    }
    WORK.mkdir(parents=True, exist_ok=True)
    raw.to_parquet(RAW_CACHE, index=False)
    log(f"  extracted rows={local_fmt(len(raw))} games={local_fmt(audit['games'])} "
        f"skipped={audit['skipped_games']} ot={audit['ot_games']} "
        f"fga_exact={audit['fga_exact']:.3f} ast_exact={audit['ast_exact']:.3f} "
        f"pts_exact={audit['pts_exact']:.3f} first_sub={audit['first_sub_found_frac']:.3f}")
    return raw, audit


def local_fmt(n):
    return f"{int(n):,}"


# ===========================================================================
# 3. Causal prior-20-game EB rotation state
# ===========================================================================
def _sel(d, prefix, ranks):
    """Select per-row column prefix_{rank} with ranks array in {1,2,3}."""
    a1 = pd.to_numeric(d[f"{prefix}_1"], errors="coerce").to_numpy(float)
    a2 = pd.to_numeric(d[f"{prefix}_2"], errors="coerce").to_numpy(float)
    a3 = pd.to_numeric(d[f"{prefix}_3"], errors="coerce").to_numpy(float)
    out = np.where(ranks == 1, a1, np.where(ranks == 2, a2, a3))
    return out


ROT_CORE = [
    "rot_inherit_usage_20", "rot_inherit_rate_20", "rot_inherit_fga_share_20",
    "rot_on_at_first_sit_20", "rot_first_sub_t_20", "rot_own_first_out_t_20",
    "rot_first_sub_in_rate_20", "rot_q1_min_20", "rot_star_overlap_20",
    "rot_second_unit_rate_20", "rot_second_unit_fga_share_20",
    "rot_stagger_team_20", "rot_ato_sub_rate_20", "rot_ato_fga_share_20",
]
INVENTED = [
    "cand_rim_rate_20", "cand_three_rate_20", "cand_assist_per_fga_20",
    "cand_pts_per_fga_20", "cand_assisted_fgm_rate_20", "cand_q1_min_x_b2b",
    "cand_second_unit_usage_20", "cand_q1_fga_per_min_20",
    "cand_first6_fga_share_20", "cand_q1_fga_lift_20",
]
ROT_SPECS = [
    ("rot_inherit_usage_20", "inherit_lift_fga_g", 0.0, 3.0),
    ("rot_inherit_rate_20", "inherit_rate_g", 0.35, 3.0),
    ("rot_inherit_fga_share_20", "inherit_fga_share_g", 0.18, 3.0),
    ("rot_on_at_first_sit_20", "on_at_first_sit_g", 0.55, 3.0),
    ("rot_first_sub_t_20", "first_sub_t_n_g", 0.45, 3.0),
    ("rot_own_first_out_t_20", "own_first_out_t_n_g", 0.60, 3.0),
    ("rot_first_sub_in_rate_20", "is_first_sub_in_g", 0.12, 3.0),
    ("rot_q1_min_20", "q1_min_g", 6.0, 3.0),
    ("rot_star_overlap_20", "star_overlap_g", 0.50, 3.0),
    ("rot_second_unit_rate_20", "second_unit_rate_g", 0.28, 3.0),
    ("rot_second_unit_fga_share_20", "second_unit_fga_share_g", 0.18, 3.0),
    ("rot_stagger_team_20", "stagger_team_g", 0.30, 3.0),
    ("rot_ato_sub_rate_20", "ato_sub_rate_g", 0.35, 3.0),
    ("rot_ato_fga_share_20", "ato_fga_share_g", 0.18, 3.0),
    ("cand_rim_rate_20", "rim_rate_g", 0.35, 3.0),
    ("cand_three_rate_20", "three_rate_g", 0.30, 3.0),
    ("cand_assist_per_fga_20", "assist_per_fga_g", 0.16, 3.0),
    ("cand_pts_per_fga_20", "pts_per_fga_g", 1.05, 3.0),
    ("cand_assisted_fgm_rate_20", "assisted_fgm_rate_g", 0.55, 3.0),
    ("cand_second_unit_usage_20", "second_unit_usage_g", 0.35, 3.0),
    ("cand_q1_fga_per_min_20", "q1_fga_pm_g", 0.35, 3.0),
    ("cand_first6_fga_share_20", "first6_fga_share_g", 0.18, 3.0),
    ("cand_q1_fga_lift_20", "q1_fga_lift_g", 0.0, 3.0),
]


def build_state(raw: pd.DataFrame):
    log("building causal prior-20 rotation state ...")
    d = raw.copy()
    d = d[pd.to_numeric(d["sec_reg"], errors="coerce").fillna(0) > 0].copy()
    is_s1 = pd.to_numeric(d["is_s1"], errors="coerce").fillna(0).to_numpy() > 0.5
    is_s2 = pd.to_numeric(d["is_s2"], errors="coerce").fillna(0).to_numpy() > 0.5
    rp = np.where(is_s1, 2, 1)
    rs = np.where(is_s1, 3, np.where(is_s2, 3, 2))

    def num(c):
        return pd.to_numeric(d[c], errors="coerce").fillna(0.0).to_numpy(float)

    sec_q1 = num("sec_q1")
    sec_f6 = num("sec_first6")
    sec_h1 = num("sec_h1")
    sec_reg = num("sec_reg")
    fga_q1 = num("fga_q1")
    fga_h1 = num("fga_h1")
    fga_reg = num("fga_reg")
    ast_reg = num("ast_reg")
    pts_reg = num("pts_reg")
    fta_reg = num("fta_reg")
    fgm_reg = num("fgm_reg")
    fga_rim = num("fga_rim")
    fga_3 = num("fga_3")
    fgm_assisted = num("fgm_assisted")
    fga_f6 = num("fga_first6")
    team_f6_fga = num("team_first6_fga")
    team_ato_fga = num("team_ato_reg_fga")
    ato_reg_fga = num("ato_reg_fga")
    ato_reg_sec = num("ato_reg_sec")
    both_off_sec = num("both_off_h1_sec")
    both_off_fga = num("both_off_h1_fga")
    team_both_off_sec = num("team_both_off_h1_sec")
    team_both_off_fga = num("team_both_off_h1_fga")
    team_q1_stag = num("team_q1_stagger_sec")
    team_q1_sec = num("team_q1_sec")
    team_to = num("team_n_timeouts")
    team_ato_rate = pd.to_numeric(d["team_ato_sub_rate"], errors="coerce").to_numpy(float)
    first_sub_t = pd.to_numeric(d["first_sub_t"], errors="coerce").to_numpy(float)
    p_first_out = pd.to_numeric(d["player_first_out_t"], errors="coerce").to_numpy(float)
    p_first_in = pd.to_numeric(d["player_first_in_t"], errors="coerce").to_numpy(float)
    first_sub_in = num("is_first_sub_in")

    off_sec = _sel(d, "off_h1_sec", rp)
    off_fga = _sel(d, "off_h1_fga", rp)
    off_ast = _sel(d, "off_h1_ast", rp)
    team_off_sec = _sel(d, "team_off_h1_sec", rp)
    team_off_fga = _sel(d, "team_off_h1_fga", rp)
    on_sec = _sel(d, "on_h1_sec", rp)
    on_sec_s2 = _sel(d, "on_h1_sec", rs)
    s_sit_t = np.where(rp == 2, pd.to_numeric(d["s2_first_sit_t"], errors="coerce").to_numpy(float),
                       pd.to_numeric(d["s1_first_sit_t"], errors="coerce").to_numpy(float))
    on_exit = np.where(rp == 2, num("on_at_s2_exit"), num("on_at_s1_exit"))
    on_exit = np.where(np.isfinite(s_sit_t), on_exit, np.nan)

    eps = 1e-9
    with np.errstate(divide="ignore", invalid="ignore"):
        fga_pm_off = np.where(off_sec >= 120.0, off_fga / (off_sec / 60.0), np.nan)
        on_h1_sec = np.maximum(sec_h1 - off_sec, 0.0)
        on_h1_fga = np.maximum(fga_h1 - off_fga, 0.0)
        fga_pm_on = np.where(on_h1_sec >= 180.0, on_h1_fga / (on_h1_sec / 60.0), np.nan)
        inherit_lift_fga_g = fga_pm_off - fga_pm_on
        ast_pm_off = np.where(off_sec >= 120.0, off_ast / (off_sec / 60.0), np.nan)
        on_h1_ast = np.maximum(pd.to_numeric(d["ast_h1"], errors="coerce").fillna(0).to_numpy(float) - off_ast, 0.0)
        ast_pm_on = np.where(on_h1_sec >= 180.0, on_h1_ast / (on_h1_sec / 60.0), np.nan)
        inherit_lift_ast_g = ast_pm_off - ast_pm_on
        inherit_rate_g = np.where(team_off_sec >= 120.0, off_sec / team_off_sec, np.nan)
        inherit_fga_share_g = np.where(team_off_fga >= 3.0, off_fga / team_off_fga, np.nan)
        star_overlap_g = np.where(sec_h1 >= 300.0, on_sec / sec_h1, np.nan)
        star2_overlap_g = np.where(sec_h1 >= 300.0, on_sec_s2 / sec_h1, np.nan)
        second_unit_rate_g = np.where(team_both_off_sec >= 90.0, both_off_sec / team_both_off_sec, np.nan)
        second_unit_fga_share_g = np.where(team_both_off_fga >= 2.0, both_off_fga / team_both_off_fga, np.nan)
        second_unit_usage_g = np.where(both_off_sec >= 90.0, both_off_fga / (both_off_sec / 60.0), np.nan)
        stagger_team_g = np.where(team_q1_sec >= 600.0, team_q1_stag / team_q1_sec, np.nan)
        ato_sub_rate_g = np.where(team_to > 0, team_ato_rate, np.nan)
        ato_fga_share_g = np.where(team_ato_fga >= 2.0, ato_reg_fga / team_ato_fga, np.nan)
        rim_rate_g = np.where(fga_reg >= 3.0, fga_rim / fga_reg, np.nan)
        three_rate_g = np.where(fga_reg >= 3.0, fga_3 / fga_reg, np.nan)
        assist_per_fga_g = np.where(fga_reg >= 3.0, ast_reg / np.maximum(fga_reg, 1.0), np.nan)
        apps = fga_reg + 0.44 * fta_reg
        pts_per_fga_g = np.where((fga_reg + fta_reg) >= 3.0, pts_reg / np.maximum(apps, 1.0), np.nan)
        assisted_fgm_rate_g = np.where(fgm_reg >= 2.0, fgm_assisted / fgm_reg, np.nan)
        q1_min_g = np.where(sec_reg >= 300.0, sec_q1 / 60.0, np.nan)
        q1_fga_pm_g = np.where(sec_q1 >= 120.0, fga_q1 / (sec_q1 / 60.0), np.nan)
        fga_pm_reg_g = np.where(sec_reg >= 300.0, fga_reg / (sec_reg / 60.0), np.nan)
        q1_fga_lift_g = q1_fga_pm_g - fga_pm_reg_g
        first6_fga_share_g = np.where(team_f6_fga >= 2.0, fga_f6 / team_f6_fga, np.nan)
    g = d.assign(
        inherit_lift_fga_g=inherit_lift_fga_g,
        inherit_lift_ast_g=inherit_lift_ast_g,
        inherit_rate_g=inherit_rate_g,
        inherit_fga_share_g=inherit_fga_share_g,
        star_overlap_g=star_overlap_g,
        star2_overlap_g=star2_overlap_g,
        second_unit_rate_g=second_unit_rate_g,
        second_unit_fga_share_g=second_unit_fga_share_g,
        second_unit_usage_g=second_unit_usage_g,
        stagger_team_g=stagger_team_g,
        ato_sub_rate_g=ato_sub_rate_g,
        ato_fga_share_g=ato_fga_share_g,
        rim_rate_g=rim_rate_g,
        three_rate_g=three_rate_g,
        assist_per_fga_g=assist_per_fga_g,
        pts_per_fga_g=pts_per_fga_g,
        assisted_fgm_rate_g=assisted_fgm_rate_g,
        q1_min_g=q1_min_g,
        q1_fga_pm_g=q1_fga_pm_g,
        q1_fga_lift_g=q1_fga_lift_g,
        first6_fga_share_g=first6_fga_share_g,
        on_at_first_sit_g=on_exit,
        first_sub_t_n_g=np.where(np.isfinite(first_sub_t), first_sub_t / 720.0, np.nan),
        own_first_out_t_n_g=np.where(np.isfinite(p_first_out), p_first_out / 720.0, np.nan),
        is_first_sub_in_g=first_sub_in,
    ).sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    gb = g.groupby("pid", sort=False)
    for out_name, src, center, K in ROT_SPECS:
        v = pd.to_numeric(g[src], errors="coerce")
        ok = v.notna().astype(float)
        vv = v.fillna(0.0)
        tmp = pd.DataFrame({"pid": g["pid"].to_numpy(), "vv": vv.to_numpy(), "ok": ok.to_numpy()})
        rs_ = tmp.groupby("pid", sort=False)["vv"].transform(lambda x: x.rolling(20, min_periods=1).sum())
        rc_ = tmp.groupby("pid", sort=False)["ok"].transform(lambda x: x.rolling(20, min_periods=1).sum())
        g[out_name] = (rs_.to_numpy() + K * center) / (rc_.to_numpy() + K)
    g["rot_star2_overlap_20"] = np.nan
    tmp = pd.DataFrame({"pid": g["pid"].to_numpy(),
                        "vv": pd.to_numeric(g["star2_overlap_g"], errors="coerce").fillna(0.0).to_numpy(),
                        "ok": pd.to_numeric(g["star2_overlap_g"], errors="coerce").notna().astype(float).to_numpy()})
    rs_ = tmp.groupby("pid", sort=False)["vv"].transform(lambda x: x.rolling(20, min_periods=1).sum())
    rc_ = tmp.groupby("pid", sort=False)["ok"].transform(lambda x: x.rolling(20, min_periods=1).sum())
    g["rot_star2_overlap_20"] = (rs_.to_numpy() + 3.0 * 0.5) / (rc_.to_numpy() + 3.0)
    keep = ["pid", "date_ord", "season", "gid", "date_et", "team", "opp"] + ROT_CORE + \
           ["rot_star2_overlap_20"] + [c for c in INVENTED if c in g.columns]
    st = g[keep].drop_duplicates(["pid", "date_ord"], keep="last").reset_index(drop=True)
    log(f"  state rows={len(st):,} players={st['pid'].nunique():,} dates={st['date_et'].nunique():,} "
        f"inherit_usage_sd={float(st['rot_inherit_usage_20'].std()):.4f} "
        f"inherit_rate_mean={float(st['rot_inherit_rate_20'].mean()):.4f}")
    return st


def attach_prior_features(panel: pd.DataFrame, state: pd.DataFrame, date_col="date_et"):
    out = panel.copy()
    out["_date_ord"] = pd.to_datetime(out[date_col], errors="coerce").map(
        lambda x: x.toordinal() if pd.notna(x) else -1).astype(np.int64)
    out["pid"] = out["pid"].astype(str)
    feature_cols = [c for c in state.columns
                    if c not in ("pid", "date_ord", "gid", "season", "date_et", "team", "opp")]
    for c in feature_cols:
        out[c] = np.nan
    st = state.copy()
    st["pid"] = st["pid"].astype(str)
    st = st.sort_values(["pid", "date_ord"]).reset_index(drop=True)
    st_groups = {}
    for pid, gg in st.groupby("pid", sort=False):
        st_groups[pid] = (gg["date_ord"].to_numpy(), gg[feature_cols].to_numpy(float))
    for pid, g in out.groupby("pid", sort=False):
        sg = st_groups.get(pid)
        if sg is None:
            continue
        rdates, vals = sg
        idx = np.searchsorted(rdates, g["_date_ord"].to_numpy(), side="left") - 1
        valid = idx >= 0
        if not valid.any():
            continue
        pos = g.index.to_numpy()[valid]
        sub = vals[idx[valid]]
        for j, c in enumerate(feature_cols):
            out.loc[pos, c] = sub[:, j]
    return out


# ===========================================================================
# 4. Historical panel (real-vig consensus_main, 4 stats)
# ===========================================================================
STATS = ["pts", "reb", "ast", "tpm"]
STAT_LABEL = {"pts": "PTS", "reb": "REB", "ast": "AST", "tpm": "3PT"}
HIST_COLS = [
    "gid", "pid", "date_et", "season", "stat", "player", "team", "opp", "line",
    "nv_over", "po", "pu", "over", "actual", "min", "min_mean", "min_sd", "mean_stat",
    "med_stat", "sd_stat", "z_mean", "pct_min24", "p_min_lt24", "starter_pf",
    "posg_pf", "arch_pf", "rest_days", "b2b", "home", "n_prior", "prior_over_main",
    "nbooks_all", "pace_game", "spread_proxy_home", "blowout_proxy",
]
BASE_FEATS = [
    "line", "min_proj", "sd_stat", "mean_stat", "z_mean", "pct_min24", "p_min_lt24",
    "starter_rate", "is_guard", "is_wing", "is_center", "rest_days", "b2b",
    "home_flag", "abs_spread", "pace_game",
]
ROT_MODEL_FEATS = BASE_FEATS + ROT_CORE + ["rot_star2_overlap_20"]
MODEL_FEATS = {"BASE": BASE_FEATS, "ROT": ROT_MODEL_FEATS}
for _c in INVENTED:
    MODEL_FEATS[_c] = BASE_FEATS + [_c]


def load_hist(state: pd.DataFrame):
    log("loading historical real-vig consensus main panel (pts/reb/ast/tpm) ...")
    con = duckdb.connect()
    con.execute("SET threads=2")
    con.execute("SET memory_limit='900MB'")
    have = [c[0] for c in con.execute(
        f"DESCRIBE SELECT * FROM read_parquet('{BASE_PATH}')").fetchall()]
    cols = [c for c in HIST_COLS if c in have]
    b = con.execute(
        f"SELECT {', '.join(cols)} FROM read_parquet('{BASE_PATH}') "
        f"WHERE stat IN ('pts','reb','ast','tpm')").df()
    con.close()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str).str[:10]
    b["season"] = b["season"].astype(str)
    b["stat"] = b["stat"].astype(str).str.lower()
    b = b[~b["date_et"].map(ex_date)].copy()
    for c in ["line", "nv_over", "po", "pu", "over", "actual", "min_mean", "min_sd",
              "mean_stat", "sd_stat", "z_mean", "pct_min24", "p_min_lt24", "starter_pf",
              "rest_days", "b2b", "home", "n_prior", "prior_over_main", "nbooks_all",
              "pace_game", "spread_proxy_home", "blowout_proxy"]:
        if c in b.columns:
            b[c] = pd.to_numeric(b[c], errors="coerce")
    if "blowout_proxy" in b.columns:
        b["abs_spread"] = b["blowout_proxy"].abs()
    else:
        b["abs_spread"] = np.nan
    if "spread_proxy_home" in b.columns:
        b["abs_spread"] = b["abs_spread"].fillna(b["spread_proxy_home"].abs())
    b["abs_spread"] = b["abs_spread"].fillna(8.0)
    b["home_flag"] = b["home"].fillna(0).astype(float)
    b["posg_pf"] = b["posg_pf"].astype(str).str.upper().str[:1]
    b["arch_pf"] = b["arch_pf"].astype(str).str.lower()
    b["is_guard"] = (b["posg_pf"] == "G").astype(float)
    b["is_wing"] = (b["posg_pf"] == "F").astype(float)
    b["is_center"] = (b["posg_pf"] == "C").astype(float)
    b["min_proj"] = b["min_mean"]
    b["starter_rate"] = b["starter_pf"]
    b["y_over"] = pd.to_numeric(b["over"], errors="coerce")
    b["p_mkt_over"] = pd.to_numeric(b["nv_over"], errors="coerce").clip(1e-6, 1 - 1e-6)
    b["team_n"] = b["team"].map(norm_team)
    fair_eq = ((b["nv_over"] - b["po"]).abs().le(1e-9) |
               (b["nv_over"] - b["pu"]).abs().le(1e-9))
    fair_eq_rate = float(fair_eq.mean()) if len(b) else 0.0
    n_banned = int(fair_eq.sum())
    b = b[~fair_eq].copy()
    b["po"] = pd.to_numeric(b["po"], errors="coerce")
    b["pu"] = pd.to_numeric(b["pu"], errors="coerce")
    b["nv_over"] = pd.to_numeric(b["nv_over"], errors="coerce")
    b = attach_prior_features(b, state, "date_et")
    b["cand_q1_min_x_b2b"] = pd.to_numeric(b["rot_q1_min_20"], errors="coerce") * b["b2b"].fillna(0.0)
    thresholds = {}
    for stat in STATS:
        tr = b[(b["season"] == "2023-24") & (b["stat"] == stat)]
        v = pd.to_numeric(tr["rot_inherit_usage_20"], errors="coerce").dropna()
        thresholds[stat] = {"hi_q67": float(v.quantile(0.67)) if len(v) else 0.0,
                            "lo_q33": float(v.quantile(0.33)) if len(v) else 0.0,
                            "n": int(len(v))}
    cov_core = {c: float(pd.to_numeric(b[c], errors="coerce").notna().mean()) for c in ROT_CORE}
    cov_inv = {c: float(pd.to_numeric(b[c], errors="coerce").notna().mean()) for c in INVENTED}
    audit = {
        "rows_raw": int(len(b)),
        "seasons": {str(k): int(v) for k, v in b["season"].value_counts().items()},
        "games": int(b["gid"].nunique()),
        "dates": int(b["date_et"].nunique()),
        "date_range": [str(b["date_et"].min()), str(b["date_et"].max())],
        "fair_eq_ask_rate": fair_eq_rate,
        "fair_eq_ask_rows_dropped": n_banned,
        "po_pu_vig_mean": float((b["po"] + b["pu"] - 1.0).mean()),
        "translated_main_fair_used": 0,
        "rot_feature_coverage": cov_core,
        "rot_feature_coverage_mean": float(np.mean(list(cov_core.values()))),
        "invented_feature_coverage": cov_inv,
        "stat_counts": {str(k): int(v) for k, v in b["stat"].value_counts().items()},
        "thresholds_2023_24": thresholds,
    }
    log(f"  hist rows={len(b):,} games={audit['games']:,} dates={audit['dates']:,} "
        f"fair==ask={fair_eq_rate:.6f} dropped={n_banned} "
        f"rot_cov={audit['rot_feature_coverage_mean']:.3f} "
        f"thr={{k:(round(v['lo_q33'],3), round(v['hi_q67'],3)) for k,v in thresholds.items()}}")
    return b, audit, thresholds


CELL_DEFS = []
for _st in STATS:
    _lab = STAT_LABEL[_st]
    CELL_DEFS += [
        {"cell": f"{_lab}_OVER_ALL", "stat": _st, "side": "over", "mask": "all", "primary": False},
        {"cell": f"{_lab}_UNDER_ALL", "stat": _st, "side": "under", "mask": "all", "primary": False},
        {"cell": f"{_lab}_OVER_INHERIT_HI", "stat": _st, "side": "over", "mask": "inherit_hi",
         "primary": (_st == "pts")},
        {"cell": f"{_lab}_UNDER_INHERIT_HI", "stat": _st, "side": "under", "mask": "inherit_hi", "primary": False},
        {"cell": f"{_lab}_OVER_INHERIT_LO", "stat": _st, "side": "over", "mask": "inherit_lo", "primary": False},
        {"cell": f"{_lab}_UNDER_INHERIT_LO", "stat": _st, "side": "under", "mask": "inherit_lo", "primary": False},
    ]
CELLS = [c["cell"] for c in CELL_DEFS]
PRIMARY_CELL = "PTS_OVER_INHERIT_HI"


def _apply_cell(df, cdef, thresholds, f3=False):
    base = df[df["stat"] == cdef["stat"]].copy()
    m = cdef["mask"]
    if m == "inherit_hi":
        thr = thresholds[cdef["stat"]]["hi_q67"]
        base = base[pd.to_numeric(base["rot_inherit_usage_20"], errors="coerce") >= thr]
    elif m == "inherit_lo":
        thr = thresholds[cdef["stat"]]["lo_q33"]
        base = base[pd.to_numeric(base["rot_inherit_usage_20"], errors="coerce") <= thr]
    side_over = cdef["side"] == "over"
    if not f3:
        if side_over:
            out = base[base["po"].between(ASK_LO, ASK_HI) & base["p_mkt_over"].between(1e-4, 1 - 1e-4)].copy()
            out["y"] = out["y_over"].astype(float)
            out["p_market"] = out["p_mkt_over"].astype(float)
            out["ask"] = out["po"].astype(float)
        else:
            out = base[base["pu"].between(ASK_LO, ASK_HI) & base["p_mkt_over"].between(1e-4, 1 - 1e-4)].copy()
            out["y"] = 1.0 - out["y_over"].astype(float)
            out["p_market"] = (1.0 - out["p_mkt_over"]).astype(float)
            out["ask"] = out["pu"].astype(float)
    else:
        if side_over:
            out = base[base["yes_ask"].between(ASK_LO, ASK_HI)].copy()
            out["y"] = out["y_yes"].astype(float)
            out["p_market"] = out["mid_yes"].astype(float)
            out["ask"] = out["yes_ask"].astype(float)
            if "b1_close_over" in out.columns:
                out["p_B1_close"] = pd.to_numeric(out["b1_close_over"], errors="coerce")
        else:
            out = base[base["no_ask"].between(ASK_LO, ASK_HI)].copy()
            out["y"] = 1.0 - out["y_yes"].astype(float)
            out["p_market"] = out["mid_no"].astype(float)
            out["ask"] = out["no_ask"].astype(float)
            if "b1_close_over" in out.columns:
                out["p_B1_close"] = 1.0 - pd.to_numeric(out["b1_close_over"], errors="coerce")
    out["side"] = cdef["side"]
    out["p_B1"] = np.clip(out["p_market"].astype(float), 1e-4, 1 - 1e-4)
    out["cost"] = out["ask"].astype(float) + taker_fee(out["ask"].to_numpy(float))
    out["profit"] = out["y"].astype(float) - out["cost"]
    out["date_et"] = out["date_et"].astype(str)
    out["gid"] = out["gid"].astype(str)
    return out


def hist_cell_panel(df, cell, thresholds):
    cdef = next(c for c in CELL_DEFS if c["cell"] == cell)
    return _apply_cell(df, cdef, thresholds, f3=False)


# ===========================================================================
# 5. F3 Dec-2026 real Kalshi panel (4 NBA prop series)
# ===========================================================================
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}


def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0, "finalized_binary": 0}
    with open(RESULTS_PATH, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            tk = str(o.get("ticker", ""))
            rr = str(o.get("result", "")).lower()
            if o.get("status") == "finalized" and rr in ("yes", "no") and tk:
                res[tk] = 1 if rr == "yes" else 0
                counts[rr] += 1
                counts["finalized_binary"] += 1
            elif rr == "scalar":
                counts["scalar"] += 1
            elif rr == "void":
                counts["void"] += 1
            else:
                counts["other"] += 1
    return res, counts


def build_f3(hist: pd.DataFrame, bx: pd.DataFrame, state: pd.DataFrame, thresholds: dict):
    log("building F3 Dec-2026 real Kalshi props panel (4 series) ...")
    res_map, res_counts = load_results_map()
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y_yes_res": list(res_map.values())})
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'")
    con.execute("SET threads=2")
    con.register("res", res_df)
    cov = {}
    cov["quote_files"] = int(len(glob.glob(QUOTE_GLOB)))
    cov["quote_rows_total"] = int(con.execute(
        f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchone()[0])
    all_dec = con.execute(f"""
        SELECT count(*) AS sides, count(DISTINCT q.ticker) AS tickers,
               count(DISTINCT CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS dates
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
        JOIN res ON q.ticker = res.ticker
        WHERE q.side IN ('yes','no') AND CAST(q.game_start_utc AS TIMESTAMPTZ) IS NOT NULL
          AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
              BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
    """).fetchdf().iloc[0]
    cov["dec_all_sport_settled_sides"] = int(all_dec["sides"])
    cov["dec_all_sport_settled_dates"] = int(all_dec["dates"])
    nba_dec = con.execute(f"""
        SELECT count(DISTINCT q.ticker) AS tickers,
               count(DISTINCT CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS dates,
               count(DISTINCT CASE WHEN q.side IN ('yes','no') THEN q.ticker || '|' || q.side END) AS sides
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
        JOIN res ON q.ticker = res.ticker
        WHERE q.sport='NBA' AND q.series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
          AND CAST(q.game_start_utc AS TIMESTAMPTZ) IS NOT NULL
          AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
              BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
    """).fetchdf().iloc[0]
    cov["dec_nba_prop_settled_tickers"] = int(nba_dec["tickers"])
    cov["dec_nba_prop_settled_dates"] = int(nba_dec["dates"])
    cov["dec_nba_prop_settled_sides"] = int(nba_dec["sides"])
    cov["results_finalized_binary"] = int(res_counts["finalized_binary"])
    cov["translated_main_fair_used"] = 0

    entry = con.execute(f"""
        WITH q AS (
            SELECT ticker, side, series, line, player, team, game_key, game_id,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, bid, ask, proj_minutes,
                   ROW_NUMBER() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
              AND side IN ('yes','no') AND pregame AND ask_valid
              AND bid > 0 AND ask > 0 AND ask < 1
              AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX}
              AND minutes_to_tip > 5 AND minutes_to_tip < 400 AND game_start_utc IS NOT NULL
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """).df()
    entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31")].copy()
    entry["ticker"] = entry["ticker"].astype(str)
    entry["side_l"] = entry["side"].astype(str).str.lower()
    for c in ["bid", "ask", "line", "proj_minutes"]:
        entry[c] = pd.to_numeric(entry[c], errors="coerce")
    entry = entry.merge(res_df, on="ticker", how="inner")
    entry = entry[entry["y_yes_res"].notna()].copy()
    cov["f3_near_t60_sides_raw"] = int(len(entry))
    yes = entry[entry["side_l"] == "yes"].rename(columns={"bid": "yes_bid", "ask": "yes_ask"}).copy()
    no = entry[entry["side_l"] == "no"].rename(columns={"bid": "no_bid", "ask": "no_ask"}).copy()
    x = yes[["ticker", "series", "line", "player", "team", "game_key", "game_id", "date",
             "minutes_to_tip", "yes_bid", "yes_ask", "proj_minutes", "y_yes_res"]].merge(
        no[["ticker", "no_bid", "no_ask"]], on="ticker", how="inner")
    x = x[(x["yes_ask"] > 0) & (x["yes_ask"] < 1) & (x["no_ask"] > 0) & (x["no_ask"] < 1) &
          ((x["yes_ask"] - x["yes_bid"]) <= SPREAD_MAX + 1e-9) &
          ((x["no_ask"] - x["no_bid"]) <= SPREAD_MAX + 1e-9)].copy()
    x["mid_yes"] = (x["yes_bid"] + x["yes_ask"]) / 2.0
    x["mid_no"] = (x["no_bid"] + x["no_ask"]) / 2.0
    x["team_n"] = x["team"].map(norm_team)
    x["nn"] = x["player"].map(norm_name)
    x["stat"] = x["series"].astype(str).map(SERIES_STAT)

    sp = con.execute(f"""
        WITH s AS (
            SELECT ticker, game_id, line, bid, ask,
                   ROW_NUMBER() OVER (PARTITION BY ticker
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series='KXNBASPREAD' AND side='yes' AND pregame AND ask_valid
              AND line IS NOT NULL AND game_id IS NOT NULL AND minutes_to_tip > 5
              AND bid > 0 AND ask > 0 AND ask < 1
        )
        SELECT ticker, game_id, line, (bid + ask) / 2.0 AS mid FROM s WHERE rn = 1
    """).df()
    spg = pd.DataFrame(columns=["game_id", "abs_spread", "fav_team"])
    if len(sp):
        sp["fav_raw"] = sp["ticker"].str.split("-").str[-1].str.replace(r"[0-9]+$", "", regex=True)
        sp["fav_team"] = sp["fav_raw"].map(norm_team)
        sp["line"] = pd.to_numeric(sp["line"], errors="coerce")
        sp["d50"] = (sp["mid"] - 0.5).abs()
        sp = sp.sort_values(["game_id", "d50", "line"]).drop_duplicates("game_id")
        spg = sp[["game_id", "line", "fav_team"]].rename(columns={"line": "abs_spread"})
    ml = con.execute(f"""
        WITH s AS (
            SELECT ticker, game_id, bid, ask,
                   ROW_NUMBER() OVER (PARTITION BY ticker
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series='KXNBAGAME' AND side='yes' AND pregame AND ask_valid
              AND game_id IS NOT NULL AND minutes_to_tip > 5 AND bid > 0 AND ask > 0 AND ask < 1
        )
        SELECT ticker, game_id, (bid + ask) / 2.0 AS mid FROM s WHERE rn = 1
    """).df()
    if len(ml):
        ml["fav_raw"] = ml["ticker"].str.split("-").str[-1]
        ml["fav_team"] = ml["fav_raw"].map(norm_team)
        ml = ml.sort_values(["game_id", "mid"], ascending=[True, False]).drop_duplicates("game_id")
        from scipy.stats import norm as _norm
        ml["abs_spread_ml"] = (np.abs(_norm.ppf(np.clip(ml["mid"], 0.05, 0.95))) * 12.5).clip(1.0, 28.0)
        need = set(ml["game_id"]) - set(spg["game_id"])
        if need:
            add = ml[ml["game_id"].isin(need)][["game_id", "abs_spread_ml", "fav_team"]].rename(
                columns={"abs_spread_ml": "abs_spread"})
            spg = pd.concat([spg, add], ignore_index=True)
    con.close()
    x["abs_spread"] = pd.to_numeric(x["game_id"].astype(str).map(spg.set_index("game_id")["abs_spread"].to_dict()), errors="coerce")
    x["fav_team"] = x["game_id"].astype(str).map(spg.set_index("game_id")["fav_team"].to_dict())
    x["abs_spread"] = x["abs_spread"].fillna(8.0)
    x["team_spread"] = np.where(x["team_n"].astype(str) == x["fav_team"].astype(str), x["abs_spread"], -x["abs_spread"])
    x = x[(x["date"] >= F3_TRAIN_START) & (x["date"] <= F3_TEST_END)].copy()

    x["d50"] = (x["mid_yes"] - 0.5).abs()
    main = (x.sort_values(["date", "game_key", "series", "player", "team", "d50", "line", "ticker"])
            .groupby(["date", "game_key", "series", "player", "team"], sort=False).head(1)
            [["date", "game_key", "series", "player", "team", "line"]]
            .rename(columns={"line": "main_line"}))
    x = x.merge(main, on=["date", "game_key", "series", "player", "team"], how="left")
    x = x[x["line"] == x["main_line"]].copy()
    cov["main_rows_pre_box"] = int(len(x))
    cov["main_tickers"] = int(x["ticker"].nunique())
    cov["main_et_dates"] = int(x["date"].nunique())

    bxx = pd.read_parquet(BOX_PATH).copy()
    bxx["game_id"] = bxx["game_id"].astype(str).str.replace(r"\.0$", "", regex=True)
    bxx["nn"] = bxx["player"].map(norm_name)
    bxx["team_n"] = bxx["team"].map(norm_team)
    x["game_id_s"] = x["game_id"].astype(str).str.replace(r"\.0$", "", regex=True)
    bmap = {}
    for r in bxx.itertuples(index=False):
        bmap.setdefault((str(r.game_id), r.nn), r)
    bmap2 = {}
    for r in bxx.itertuples(index=False):
        bmap2.setdefault((str(r.date)[:10], r.nn, r.team_n), r)
    rows = []
    n_unmatched = n_dnp = n_mismatch = 0
    for r in x.itertuples(index=False):
        br = bmap.get((str(r.game_id_s), r.nn))
        if br is None:
            br = bmap2.get((str(r.date), r.nn, norm_team(r.team)))
        if br is None:
            n_unmatched += 1
            continue
        if bool(getattr(br, "dnp", False)) or float(getattr(br, "minutes", 0.0) or 0.0) <= 0:
            n_dnp += 1
            continue
        stat = str(r.stat)
        actual_box = float(br.pts if stat == "pts" else br.reb if stat == "reb" else br.ast if stat == "ast" else br.tpm)
        over_box = None if not np.isfinite(actual_box) else int(actual_box > float(r.line))
        if over_box is not None and over_box != int(float(r.y_yes_res)):
            n_mismatch += 1
        rows.append(dict(
            ticker=str(r.ticker), series=str(r.series), stat=stat, line=float(r.line),
            player=str(r.player), nn=str(r.nn), team_q=str(r.team),
            team_n=norm_team(getattr(br, "team", r.team)), opp_n=norm_team(getattr(br, "opp", "")),
            game_key=str(r.game_key), game_id=str(r.game_id_s), date=str(r.date),
            minutes_to_tip=float(r.minutes_to_tip),
            proj_minutes=float(r.proj_minutes) if pd.notna(r.proj_minutes) else np.nan,
            yes_bid=float(r.yes_bid), yes_ask=float(r.yes_ask),
            no_bid=float(r.no_bid), no_ask=float(r.no_ask),
            mid_yes=float(r.mid_yes), mid_no=float(r.mid_no),
            y_yes=float(r.y_yes_res), abs_spread=float(r.abs_spread), team_spread=float(r.team_spread),
            pid=str(br.pid).replace(".0", ""), box_starter=int(bool(getattr(br, "starter", False))),
            box_min=float(getattr(br, "minutes", 0.0) or 0.0),
            box_pts=float(br.pts), box_reb=float(br.reb), box_ast=float(br.ast), box_tpm=float(br.tpm),
            box_over=over_box,
        ))
    f3 = pd.DataFrame(rows)
    cov["box_unmatched"] = int(n_unmatched)
    cov["dnp_excluded"] = int(n_dnp)
    cov["settlement_vs_box_mismatch"] = int(n_mismatch)
    cov["box_matched_rows"] = int(len(f3))
    if not len(f3):
        return f3, cov
    box_date_map = bxx.drop_duplicates("game_id").set_index("game_id")["date"].astype(str).str[:10].to_dict()
    f3["box_date"] = f3["game_id"].map(box_date_map)
    cov["et_mismatch_quote_vs_box"] = int(((f3["box_date"].notna()) &
                                           (f3["box_date"].astype(str) != f3["date"].astype(str))).sum())

    # schedule / rest days
    gm = pd.read_parquet(GAMES_PATH).copy()
    gm["gid"] = gm["gid"].astype(str).str.replace(r"\.0$", "", regex=True)
    gm["date"] = gm["date"].astype(str).str[:10]
    gmap = gm.drop_duplicates("gid").set_index("gid")[["date", "home", "away"]].to_dict("index")
    f3["home_flag"] = 0.0
    for i, r in f3.iterrows():
        g = gmap.get(str(r["game_id"]))
        if g is None:
            continue
        f3.at[i, "home_flag"] = 1.0 if norm_team(r["team_n"]) == norm_team(g.get("home")) else 0.0
        if not f3.at[i, "opp_n"]:
            f3.at[i, "opp_n"] = norm_team(g.get("away") if f3.at[i, "home_flag"] == 1.0 else g.get("home"))
    sched = gm[gm["date"] >= "2023-10-01"][["gid", "date", "home", "away"]].copy()
    recs = []
    sched_both = pd.concat([
        sched[["gid", "date", "home"]].rename(columns={"home": "team"}),
        sched[["gid", "date", "away"]].rename(columns={"away": "team"}),
    ]).dropna()
    sched_both["team"] = sched_both["team"].map(norm_team)
    for tm, gg in sched_both.groupby("team"):
        gg = gg.sort_values("date")
        prev = gg["date"].shift(1)
        diff = (pd.to_datetime(gg["date"]) - pd.to_datetime(prev)).dt.days
        for gid, d, rd in zip(gg["gid"], gg["date"], diff):
            recs.append((str(gid), tm, d, rd))
    sched_df = pd.DataFrame(recs, columns=["gid", "team_n", "date", "rest_days"]).drop_duplicates(["gid", "team_n"])
    f3 = f3.merge(sched_df[["gid", "team_n", "rest_days"]], left_on=["game_id", "team_n"],
                  right_on=["gid", "team_n"], how="left")
    f3["rest_days"] = pd.to_numeric(f3["rest_days"], errors="coerce").fillna(3.0).clip(0, 10)
    f3["b2b"] = (f3["rest_days"] <= 1).astype(float)

    # player meta + prior-season (2025-26) box stats
    hb = hist.copy()
    hb["pid"] = hb["pid"].astype(str)
    hb = hb.sort_values("season")
    meta = hb.groupby("pid").tail(1).set_index("pid")[["posg_pf", "arch_pf"]].to_dict("index")
    pos_map = bx.copy()
    pos_map["pid"] = pos_map["pid"].astype(str)
    pos_map = pos_map.dropna(subset=["posg"]).groupby("pid")["posg"].agg(
        lambda s: s.mode().iloc[0] if len(s.mode()) else "F").to_dict()
    f3["posg_pf"] = [str(meta.get(p, {}).get("posg_pf", pos_map.get(p, "F"))).upper()[:1] for p in f3["pid"]]
    f3["arch_pf"] = [str(meta.get(p, {}).get("arch_pf", "unknown")).lower() for p in f3["pid"]]
    f3["is_guard"] = (f3["posg_pf"] == "G").astype(float)
    f3["is_wing"] = (f3["posg_pf"] == "F").astype(float)
    f3["is_center"] = (f3["posg_pf"] == "C").astype(float)

    p25 = bx[bx["season"] == 2025].copy()
    p25["pid"] = p25["pid"].astype(str)
    played = p25[p25["min"] > 0].copy()
    base_prior = played.groupby("pid").agg(min_mean_p=("min", "mean")).reset_index()
    lt24 = played.assign(v=(played["min"] < 24).astype(float)).groupby("pid")["v"].mean().rename("pct_min24").reset_index()
    lt20 = played.assign(v=(played["min"] < 20).astype(float)).groupby("pid")["v"].mean().rename("p_min_lt24").reset_index()
    sr = p25.groupby("pid")["starter"].mean().rename("starter_rate").reset_index()
    base_prior = base_prior.merge(lt24, on="pid", how="left").merge(lt20, on="pid", how="left").merge(sr, on="pid", how="left")
    stat_maps = {}
    defaults = {"pts": (12.0, 5.0), "reb": (5.0, 3.0), "ast": (3.0, 2.0), "tpm": (1.5, 1.3)}
    for stat in STATS:
        pm = played.groupby("pid").agg(mean_stat=(stat, "mean"), sd_stat=(stat, "std"),
                                       n_prior=(stat, "size")).reset_index()
        mp = pm.merge(base_prior, on="pid", how="left").set_index("pid").to_dict("index")
        stat_maps[stat] = mp
    for stat in STATS:
        mask = f3["stat"] == stat
        dflt_m, dflt_s = defaults[stat]
        mp = stat_maps[stat]
        f3.loc[mask, "mean_stat"] = [float(mp.get(p, {}).get("mean_stat", dflt_m) or dflt_m) for p in f3.loc[mask, "pid"]]
        f3.loc[mask, "sd_stat"] = np.maximum(0.3, [float(mp.get(p, {}).get("sd_stat", dflt_s) or dflt_s) for p in f3.loc[mask, "pid"]])
    f3["pct_min24"] = [float(stat_maps["pts"].get(p, {}).get("pct_min24", 0.5) or 0.5) for p in f3["pid"]]
    f3["p_min_lt24"] = [float(stat_maps["pts"].get(p, {}).get("p_min_lt24", 0.5) or 0.5) for p in f3["pid"]]
    f3["starter_rate"] = [float(stat_maps["pts"].get(p, {}).get("starter_rate", 0.5) or 0.5) for p in f3["pid"]]
    f3["n_prior"] = [float(stat_maps["pts"].get(p, {}).get("n_prior", 0.0) or 0.0) for p in f3["pid"]]
    f3["min_mean_prior"] = [float(stat_maps["pts"].get(p, {}).get("min_mean_p", 24.0) or 24.0) for p in f3["pid"]]
    f3["min_proj"] = pd.to_numeric(f3["proj_minutes"], errors="coerce").fillna(f3["min_mean_prior"])
    f3["z_mean"] = ((f3["line"] - f3["mean_stat"]) / f3["sd_stat"]).fillna(0.0)
    hb25 = hist[hist["season"] == "2025-26"]
    pace_map = hb25.groupby("team_n")["pace_game"].mean().to_dict()
    med_pace = float(hb25["pace_game"].median()) if len(hb25) else 100.0
    f3["pace_game"] = f3["team_n"].map(pace_map).fillna(med_pace)

    f3["date_et"] = f3["date"].astype(str)
    f3 = attach_prior_features(f3, state, "date_et")
    f3["cand_q1_min_x_b2b"] = pd.to_numeric(f3["rot_q1_min_20"], errors="coerce") * f3["b2b"].fillna(0.0)
    f3["gid"] = f3["game_id"].astype(str)
    cov["rot_feature_coverage"] = float(pd.to_numeric(f3["rot_inherit_usage_20"], errors="coerce").notna().mean())
    cov["rot_feature_coverage_by_month"] = {}
    for dt, gg in f3.groupby(f3["date"].astype(str).str[:7]):
        cov["rot_feature_coverage_by_month"][str(dt)] = float(
            pd.to_numeric(gg["rot_inherit_usage_20"], errors="coerce").notna().mean())

    # B1 market close (real-vig sportsbook close for 4 stats)
    log("  loading sharp_event_odds closes ...")
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'")
    con.execute("SET threads=2")
    sdf = con.execute(f"""
        SELECT player, market, point, outcome, price, bookmaker, commence_time
        FROM read_parquet('{SHARP_PATH}')
        WHERE lower(sport)='nba' AND player IS NOT NULL AND kind IN ('close','close_alts')
          AND market IN ('player_points','player_points_alternate',
                         'player_rebounds','player_rebounds_alternate',
                         'player_assists','player_assists_alternate',
                         'player_threes','player_threes_alternate')
    """).df()
    con.close()
    f3["b1_close_over"] = np.nan
    f3["n_books_close"] = 0
    if len(sdf):
        sdf["date"] = pd.to_datetime(sdf["commence_time"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        sdf["nn"] = sdf["player"].map(norm_name)
        sdf["stat"] = np.select(
            [sdf["market"].str.contains("reb"), sdf["market"].str.contains("assist"),
             sdf["market"].str.contains("three")],
            ["reb", "ast", "tpm"], default="pts")
        sdf["price"] = pd.to_numeric(sdf["price"], errors="coerce")
        sdf["imp"] = np.where(sdf["price"] > 0, 100.0 / (sdf["price"] + 100.0),
                              (-sdf["price"]) / ((-sdf["price"]) + 100.0))
        piv = sdf.pivot_table(index=["date", "nn", "stat", "point", "bookmaker"], columns="outcome",
                              values="imp", aggfunc="mean").reset_index()
        if "Over" in piv.columns and "Under" in piv.columns:
            piv = piv.dropna(subset=["Over", "Under"])
            piv["novig_over"] = piv["Over"] / (piv["Over"] + piv["Under"])
            agg = piv.groupby(["date", "nn", "stat", "point"], as_index=False).agg(
                b1_close_val=("novig_over", "median"), n_books_val=("novig_over", "count"))
            f3 = f3.merge(agg, left_on=["date", "nn", "stat", "line"],
                          right_on=["date", "nn", "stat", "point"], how="left")
            f3["b1_close_over"] = pd.to_numeric(f3["b1_close_val"], errors="coerce")
            f3["n_books_close"] = pd.to_numeric(f3["n_books_val"], errors="coerce").fillna(0).astype(int)
            f3 = f3.drop(columns=["point", "b1_close_val", "n_books_val"], errors="ignore")
    cov["b1_close_matched_rows"] = int(pd.to_numeric(f3["b1_close_over"], errors="coerce").notna().sum())
    cov["featured_rows_pre_ask"] = int(len(f3))
    cov["featured_tickers"] = int(f3["ticker"].nunique())
    cov["featured_et_dates"] = int(f3["date"].nunique())
    cov["featured_games"] = int(f3["gid"].nunique())
    cov["featured_date_range"] = [str(f3["date"].min()), str(f3["date"].max())]
    cov["stat_counts"] = {str(k): int(v) for k, v in f3["stat"].value_counts().items()}
    cov["thresholds_used"] = thresholds
    log(f"  F3 matched rows={len(f3):,} dates={cov['featured_et_dates']} games={cov['featured_games']} "
        f"b1_close={cov['b1_close_matched_rows']:,} rot_cov={cov['rot_feature_coverage']:.3f} "
        f"stats={cov['stat_counts']}")
    return f3, cov


# ===========================================================================
# 6. Modelling / evaluation
# ===========================================================================
def fit_predict(tr, te, feats):
    fs = [f for f in feats if f in tr.columns and f in te.columns]
    if len(tr) < MIN_FIT_N or not len(te) or not fs:
        return np.clip(te["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4) if len(te) else np.array([])
    Xtr = tr[fs].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = np.column_stack([pd.to_numeric(te[f], errors="coerce").to_numpy(float) for f in fs])
    mdl = OffsetLogit(C=C_MODEL).fit(Xtr, tr["y"].to_numpy(float), logit(tr["p_B1"].to_numpy(float)))
    return mdl.predict(Xte, logit(te["p_B1"].to_numpy(float)))


def fit_predict_folds(df, feats, fold_specs):
    p = np.full(len(df), np.nan)
    fold_lab = np.array([""] * len(df), dtype=object)
    log_rows = []
    for fspec in fold_specs:
        tr = df[(df["date_et"] >= fspec["train_start"]) & (df["date_et"] <= fspec["train_end"])]
        te_mask = (df["date_et"] >= fspec["test_start"]) & (df["date_et"] <= fspec["test_end"])
        te_idx = df.index[te_mask]
        if len(te_idx) == 0:
            continue
        if len(tr) < MIN_FIT_N:
            pred = np.clip(df.loc[te_idx, "p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)
            status = "fallback"
        else:
            pred = fit_predict(tr, df.loc[te_idx], feats)
            status = "fit"
        pos = df.index.get_indexer(te_idx)
        p[pos] = pred
        fold_lab[pos] = fspec["fold"]
        log_rows.append((fspec["fold"], len(tr), len(te_idx), status))
    return p, fold_lab, log_rows


def price_matched_placebo(df, sel_mask, ask_lo=ASK_LO, ask_hi=ASK_HI):
    d = df.copy()
    d["sel"] = np.asarray(sel_mask, bool)
    ask = pd.to_numeric(d["ask"], errors="coerce").clip(ask_lo, ask_hi - 1e-9)
    edges = np.arange(ask_lo, ask_hi + 0.05, 0.05)
    d["bucket"] = np.clip(np.digitize(ask, edges) - 1, 0, len(edges) - 2)
    prof_p = cost_p = 0.0
    n_pl = 0
    for b, g in d.groupby("bucket"):
        s = g[g["sel"]]
        if not len(s):
            continue
        u = g[~g["sel"]]
        if len(u) == 0:
            u = d[~d["sel"]]
        if len(u) == 0:
            continue
        ns = len(s)
        prof_p += ns * float(u["profit"].mean())
        cost_p += ns * float(u["cost"].mean())
        n_pl += ns
    return {"n": int(n_pl), "roi": float(prof_p / cost_p) if cost_p > 0 else None}


def eval_score(tag_family, fold, cell, model, y, p_model, p_mkt, gid, date, extra=None):
    bm = boot_two_metrics(y, p_model, p_mkt, gid, date, seed=next_seed(), B=B_BOOT)
    recs = []
    for metric in ("brier", "logloss"):
        p = bm.get("p_cons", {}).get("d_brier" if metric == "brier" else "d_ll")
        rec = {
            "id": f"{fold}|{cell}|{model}|{metric}", "kind": "score", "family": tag_family,
            "fold": fold, "cell": cell, "model": model, "metric": metric,
            "n": int(bm["n"]), "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
            "ci_gid_brier": bm["ci_gid"]["d_brier"], "ci_date_brier": bm["ci_date"]["d_brier"],
            "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
            "p_raw": p, "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
            "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
            "hit_rate": bm["hit_rate"],
        }
        if extra:
            rec.update(extra)
        recs.append(add_test(rec))
    return bm, recs


def eval_roi(fold, cell, model, arm, sub, family, extra=None):
    if len(sub) < MIN_ROI_N:
        return None
    roi = boot_roi(sub["profit"].to_numpy(float), sub["cost"].to_numpy(float),
                   sub["gid"].astype(str).to_numpy(), sub["date_et"].astype(str).to_numpy(),
                   seed=next_seed(), B=B_BOOT)
    roi["hit_rate"] = float(sub["y"].mean())
    roi["mean_ask"] = float(sub["ask"].mean())
    roi["n_games"] = int(sub["gid"].nunique())
    roi["n_dates"] = int(sub["date_et"].nunique())
    rec = {
        "id": f"{fold}|{cell}|{model}|{arm}|roi", "kind": "roi", "family": family,
        "fold": fold, "cell": cell, "model": model, "arm": arm, "metric": "roi",
        "n": int(roi["n"]), "n_games": roi["n_games"], "n_dates": roi["n_dates"],
        "roi": roi["roi"], "p_raw": roi.get("p_le0_cons"),
        "ci_gid": roi.get("ci_gid"), "ci_date": roi.get("ci_date"),
        "hit_rate": roi["hit_rate"], "mean_ask": roi["mean_ask"],
        "cost_sum": roi.get("cost_sum"), "mean_profit": float(sub["profit"].mean()),
    }
    if extra:
        rec.update(extra)
    return add_test(rec), roi


def run_hist_folds(hist, thresholds):
    log("running historical F1/F2 walk-forward ...")
    out = {}
    oos_store = {}
    for fold in FOLDS:
        tr = hist[hist["season"].isin(fold["train"])].copy()
        te = hist[hist["season"] == fold["test"]].copy()
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        chrono = bool(pd.to_datetime(tr["date_et"]).max() < pd.to_datetime(te["date_et"]).min())
        fout = {"train_rows": int(len(tr)), "test_rows": int(len(te)),
                "train_seasons": fold["train"], "test_season": fold["test"],
                "gid_overlap": int(overlap), "chronology": chrono,
                "train_dates": [str(tr["date_et"].min()), str(tr["date_et"].max())],
                "test_dates": [str(te["date_et"].min()), str(te["date_et"].max())],
                "cells": {}}
        for cell in CELLS:
            trc = hist_cell_panel(tr, cell, thresholds)
            tec = hist_cell_panel(te, cell, thresholds)
            if len(trc) < MIN_FIT_N or len(tec) < MIN_CELL_N:
                fout["cells"][cell] = {"insufficient": True, "n_train": int(len(trc)),
                                       "n_test": int(len(tec))}
                continue
            c_out = {"n_train": int(len(trc)), "n_test": int(len(tec)),
                     "n_games": int(tec["gid"].nunique()), "n_dates": int(tec["date_et"].nunique()),
                     "hit_rate": float(tec["y"].mean()), "mean_ask": float(tec["ask"].mean()),
                     "models": {}, "roi": {}}
            preds = {}
            for mname in ("BASE", "ROT"):
                preds[mname] = fit_predict(trc, tec, MODEL_FEATS[mname])
            for mname in ("BASE", "ROT"):
                bm, _ = eval_score("hist_score", fold["name"], cell, mname,
                                   tec["y"].to_numpy(float), preds[mname],
                                   np.clip(tec["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4),
                                   tec["gid"].astype(str).to_numpy(), tec["date_et"].astype(str).to_numpy(),
                                   extra={"vs": "B1_market_close", "n_dates": int(tec["date_et"].nunique())})
                c_out["models"][mname] = {
                    "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                    "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                    "p_cons_ll": bm["p_cons"]["d_ll"], "p_cons_brier": bm["p_cons"]["d_brier"],
                    "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                    "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
                }
            # candidate tests on primary-direction cells
            if next(c for c in CELL_DEFS if c["cell"] == cell)["mask"] == "inherit_hi" and \
                    next(c for c in CELL_DEFS if c["cell"] == cell)["side"] == "over":
                for cand in INVENTED:
                    pc = fit_predict(trc, tec, MODEL_FEATS[cand])
                    eval_score("hist_candidate", fold["name"], cell, cand,
                               tec["y"].to_numpy(float), pc,
                               np.clip(tec["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4),
                               tec["gid"].astype(str).to_numpy(), tec["date_et"].astype(str).to_numpy(),
                               extra={"vs": "B1_market_close", "n_dates": int(tec["date_et"].nunique())})
            # ROI arms
            for mname in ("BASE", "ROT"):
                tcopy = tec.copy()
                tcopy["p_model"] = preds[mname]
                tcopy["fold"] = fold["name"]
                fee = taker_fee(tcopy["ask"].to_numpy(float))
                edge = preds[mname] > (tcopy["ask"].to_numpy(float) + fee)
                edge2 = preds[mname] > (tcopy["ask"].to_numpy(float) + fee + 0.02)
                for arm, mask in [("ALL", np.ones(len(tcopy), bool)), ("EDGE0", edge), ("EDGE2", edge2)]:
                    s2 = tcopy[mask].copy()
                    res = eval_roi(fold["name"], cell, mname, arm, s2, "hist_roi",
                                   extra={"vs": "real_vig_consensus_main"})
                    if res is None:
                        continue
                    rec, roi = res
                    pl = price_matched_placebo(tcopy, mask) if arm != "ALL" else {"n": int(len(tcopy)), "roi": roi["roi"]}
                    rec["placebo_roi"] = pl.get("roi")
                    c_out["roi"].setdefault(mname, {})[arm] = {
                        "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"],
                        "ci_date": rec["ci_date"], "placebo_roi": rec.get("placebo_roi"),
                    }
                key = (cell, mname)
                oos_store.setdefault(key, []).append(
                    tcopy[["gid", "date_et", "y", "p_market", "ask", "cost", "profit", "p_model", "fold"]].copy())
            fout["cells"][cell] = c_out
            log(f"  {fold['name']} {cell}: train={len(trc):,} test={len(tec):,} "
                f"ROT dBrier={c_out['models']['ROT']['d_brier']:+.5f} dLL={c_out['models']['ROT']['d_ll']:+.5f}")
        out[fold["name"]] = fout
    return out, oos_store


def run_f3(f3, thresholds):
    log("running F3 Dec-2026 Design B rolling-origin folds ...")
    out = {"cells": {}, "folds_used": F3_DESIGN_B, "test_et_dates": []}
    oos_store = {}
    primary_preds = None
    for cell in CELLS:
        cdef = next(c for c in CELL_DEFS if c["cell"] == cell)
        sub = _apply_cell(f3, cdef, thresholds, f3=True)
        sub = sub[(sub["date_et"] >= F3_TRAIN_START) & (sub["date_et"] <= F3_TEST_END)].copy()
        if len(sub) < MIN_CELL_N:
            out["cells"][cell] = {"n": int(len(sub)), "insufficient": True}
            continue
        c_out = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                 "n_dates": int(sub["date_et"].nunique()), "models": {}, "roi": {},
                 "walk_forward": []}
        fold_store = {}
        for mname in ("BASE", "ROT"):
            p, flab, lrows = fit_predict_folds(sub, MODEL_FEATS[mname], F3_DESIGN_B)
            sub[f"p_{mname}"] = p
            if mname == "ROT":
                c_out["walk_forward"] = lrows
            test_mask = np.array([x != "" for x in flab])
            c_out.setdefault("n_test", int(test_mask.sum()))
            c_out.setdefault("n_test_games", int(sub.loc[test_mask, "gid"].nunique()))
            c_out.setdefault("n_test_dates", int(sub.loc[test_mask, "date_et"].nunique()))
            if mname == "ROT":
                out["test_et_dates"] = sorted(sub.loc[test_mask, "date_et"].astype(str).unique().tolist())
            if test_mask.sum() >= MIN_CELL_N:
                te = sub[test_mask]
                pv = p[test_mask]
                bm, _ = eval_score("f3_score_mid", "F3", cell, mname,
                                   te["y"].to_numpy(float), pv,
                                   te["p_market"].to_numpy(float),
                                   te["gid"].astype(str).to_numpy(), te["date_et"].astype(str).to_numpy(),
                                   extra={"vs": "Kalshi_mid", "n_dates": int(te["date_et"].nunique())})
                c_out["models"][mname] = {
                    "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                    "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                    "p_cons_ll": bm["p_cons"]["d_ll"], "p_cons_brier": bm["p_cons"]["d_brier"],
                    "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                    "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
                    "n_test": int(len(te)), "n_test_dates": int(te["date_et"].nunique()),
                }
                mclose = test_mask & pd.to_numeric(sub["p_B1_close"], errors="coerce").notna().to_numpy()
                if mclose.sum() >= MIN_CELL_N:
                    tec = sub[mclose]
                    bm2, _ = eval_score("f3_score_close", "F3", cell, mname,
                                        tec["y"].to_numpy(float), p[mclose],
                                        pd.to_numeric(tec["p_B1_close"], errors="coerce").to_numpy(float),
                                        tec["gid"].astype(str).to_numpy(), tec["date_et"].astype(str).to_numpy(),
                                        extra={"vs": "B1_market_close",
                                               "n_dates": int(tec["date_et"].nunique())})
                    c_out["models"][mname]["b1_close"] = {
                        "n": int(bm2["n"]), "d_brier": bm2["d_brier"], "d_ll": bm2["d_ll"],
                        "ci_gid_ll": bm2["ci_gid"]["d_ll"], "ci_date_ll": bm2["ci_date"]["d_ll"],
                        "p_cons_ll": bm2["p_cons"]["d_ll"], "p_cons_brier": bm2["p_cons"]["d_brier"],
                    }
                tcopy = te.copy()
                tcopy["p_model"] = pv
                tcopy["fold"] = te["date_et"].map(
                    lambda d: next((f["fold"] for f in F3_DESIGN_B
                                    if f["test_start"] <= str(d) <= f["test_end"]), ""))
                fee = taker_fee(tcopy["ask"].to_numpy(float))
                edge = pv > (tcopy["ask"].to_numpy(float) + fee)
                edge2 = pv > (tcopy["ask"].to_numpy(float) + fee + 0.02)
                for arm, mask in [("ALL", np.ones(len(tcopy), bool)), ("EDGE0", edge), ("EDGE2", edge2)]:
                    s2 = tcopy[mask].copy()
                    res = eval_roi("F3", cell, mname, arm, s2, "f3_roi",
                                   extra={"vs": "real_Kalshi_ask"})
                    if res is None:
                        continue
                    rec, roi = res
                    pl = price_matched_placebo(tcopy, mask) if arm != "ALL" else {"n": int(len(tcopy)), "roi": roi["roi"]}
                    rec["placebo_roi"] = pl.get("roi")
                    c_out["roi"].setdefault(mname, {})[arm] = {
                        "n": rec["n"], "n_dates": rec["n_dates"], "roi": rec["roi"],
                        "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"],
                        "placebo_roi": rec.get("placebo_roi"),
                    }
                oos_store.setdefault((cell, mname), []).append(
                    tcopy[["gid", "date_et", "y", "p_market", "ask", "cost", "profit", "p_model", "fold"]].copy())
                if cell == PRIMARY_CELL and mname == "ROT":
                    primary_preds = tcopy.copy()
        # candidate tests on primary-direction cells
        if cdef["mask"] == "inherit_hi" and cdef["side"] == "over":
            for cand in INVENTED:
                pc, flab, _ = fit_predict_folds(sub, MODEL_FEATS[cand], F3_DESIGN_B)
                tm = np.array([x != "" for x in flab])
                if tm.sum() >= MIN_CELL_N:
                    te = sub[tm]
                    eval_score("f3_candidate", "F3", cell, cand,
                               te["y"].to_numpy(float), pc[tm], te["p_market"].to_numpy(float),
                               te["gid"].astype(str).to_numpy(), te["date_et"].astype(str).to_numpy(),
                               extra={"vs": "Kalshi_mid", "n_dates": int(te["date_et"].nunique())})
        out["cells"][cell] = c_out
        log(f"  F3 {cell}: n={c_out['n']:,} n_test={c_out.get('n_test',0):,} "
            f"dLL_ROT={c_out['models'].get('ROT',{}).get('d_ll',float('nan')):+.5f}")
    return out, oos_store, primary_preds


def run_pooled_roi(oos_hist, oos_f3):
    log("running pooled OOS ROI tests ...")
    pooled = {}
    all_store = {}
    for key, lst in oos_hist.items():
        all_store.setdefault(key, []).extend(lst)
    for key, lst in oos_f3.items():
        all_store.setdefault(key, []).extend(lst)
    for (cell, mname), lst in all_store.items():
        d = pd.concat(lst, ignore_index=True)
        if len(d) < MIN_ROI_N:
            continue
        fee = taker_fee(d["ask"].to_numpy(float))
        edge = d["p_model"].to_numpy(float) > (d["ask"].to_numpy(float) + fee)
        edge2 = d["p_model"].to_numpy(float) > (d["ask"].to_numpy(float) + fee + 0.02)
        for arm, mask in [("ALL", np.ones(len(d), bool)), ("EDGE0", edge), ("EDGE2", edge2)]:
            s2 = d[mask].copy()
            res = eval_roi("POOLED", cell, mname, arm, s2, "pooled_roi",
                           extra={"vs": "real_prices_F1F2F3"})
            if res is None:
                continue
            rec, roi = res
            pl = price_matched_placebo(d, mask) if arm != "ALL" else {"n": int(len(d)), "roi": roi["roi"]}
            rec["placebo_roi"] = pl.get("roi")
            pooled.setdefault(f"{cell}|{mname}|{arm}", {
                "n": rec["n"], "n_dates": rec["n_dates"], "roi": rec["roi"],
                "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"],
                "placebo_roi": rec.get("placebo_roi"),
            })
    return pooled


def run_empirical(hist, thresholds):
    log("running empirical inheritance coupling ...")
    emp = {}
    for stat in STATS:
        sub = hist[(hist["stat"] == stat) & hist["rot_inherit_usage_20"].notna()].copy()
        thr = thresholds[stat]
        sub["flag"] = np.where(sub["rot_inherit_usage_20"] >= thr["hi_q67"], 1.0,
                               np.where(sub["rot_inherit_usage_20"] <= thr["lo_q33"], 0.0, np.nan))
        sub["resid_line"] = pd.to_numeric(sub["actual"], errors="coerce") - pd.to_numeric(sub["line"], errors="coerce")
        sub["resid_mkt"] = pd.to_numeric(sub["y_over"], errors="coerce") - pd.to_numeric(sub["p_mkt_over"], errors="coerce")
        for oname, col in [("resid_line", "resid_line"), ("resid_mkt", "resid_mkt")]:
            ok = sub[sub["flag"].notna()].copy()
            bm = boot_diff_means(ok[col].to_numpy(float), ok["flag"].to_numpy(float),
                                 ok["gid"].astype(str).to_numpy(), ok["date_et"].astype(str).to_numpy(),
                                 seed=next_seed(), B=B_BOOT)
            emp[f"{stat}|hi_vs_lo|{oname}"] = bm
            add_test({"id": f"EMP|{stat}|hi_vs_lo|{oname}", "kind": "empirical", "family": "empirical",
                      "fold": "ALL", "cell": stat, "model": "rot_inherit_usage_20", "metric": oname,
                      "n": bm["n"], "delta": bm["delta"], "ci_gid": bm["ci_gid"], "ci_date": bm["ci_date"],
                      "p_raw": bm["p_cons"]})
    return emp


# ===========================================================================
# 7. Multiplicity, gates, frozen evaluator
# ===========================================================================
def apply_multiplicity(tests):
    pv = [t.get("p_raw") for t in tests]
    qbh = bh_adjust(pv)
    qholm = holm_adjust(pv)
    for t, qb, qh in zip(tests, qbh, qholm):
        t["q_bh"] = None if qb is None or not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if qh is None or not np.isfinite(qh) else float(qh)
    n_bh = sum(1 for t in tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05)
    n_holm = sum(1 for t in tests if t.get("q_holm") is not None and t["q_holm"] <= 0.05)

    def beneficial(t):
        if t.get("q_bh") is None:
            return False
        if t["kind"] == "roi":
            return (t.get("roi") or 0) > 0
        if t["kind"] == "score":
            return (t.get("d_ll") is not None and t["d_ll"] < 0) or \
                   (t.get("d_brier") is not None and t["d_brier"] < 0)
        if t["kind"] == "empirical":
            return (t.get("delta") or 0) > 0
        return True

    n_bh_b = sum(1 for t in tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05 and beneficial(t))
    n_holm_b = sum(1 for t in tests if t.get("q_holm") is not None and t["q_holm"] <= 0.05 and beneficial(t))
    by_family = {}
    for t in tests:
        fam = t.get("family", "other")
        d = by_family.setdefault(fam, {"n": 0, "bh_le_005": 0, "holm_le_005": 0})
        d["n"] += 1
        if t.get("q_bh") is not None and t["q_bh"] <= 0.05:
            d["bh_le_005"] += 1
        if t.get("q_holm") is not None and t["q_holm"] <= 0.05:
            d["holm_le_005"] += 1
    return {
        "n_tests": int(len(tests)),
        "n_bh_le_005": int(n_bh), "n_bh_le_005_beneficial": int(n_bh_b),
        "n_holm_le_005": int(n_holm), "n_holm_le_005_beneficial": int(n_holm_b),
        "by_family": by_family,
    }


def compute_gates(hist_res, f3_res, cov, tests, pooled, pbp_audit, hist_audit):
    def model_beats(fold, cell, model, vs, metric, require_bh=False):
        for t in tests:
            if (t.get("kind") == "score" and t.get("fold") == fold and t.get("cell") == cell and
                    t.get("model") == model and t.get("vs") == vs and t.get("metric") == metric):
                val = t["d_ll"] if metric == "logloss" else t["d_brier"]
                okp = (val is not None and val < 0 and t.get("p_raw") is not None and t["p_raw"] <= 0.05)
                if require_bh:
                    okp = okp and (t.get("q_bh") is not None and t["q_bh"] <= 0.05)
                return bool(okp)
        return False

    def beats_both(fold, cell, model, vs, require_bh=False):
        return (model_beats(fold, cell, model, vs, "brier", require_bh) and
                model_beats(fold, cell, model, vs, "logloss", require_bh))

    pooled_roi_tests = [t for t in tests if t.get("kind") == "roi" and t.get("fold") == "POOLED"]
    fold_roi = {(t["cell"], t["model"], t["arm"], t["fold"]): t
                for t in tests if t.get("kind") == "roi" and t.get("fold") in ("F1", "F2")}
    roi_passing = []
    edge_candidates = []
    for t in pooled_roi_tests:
        roi_v = t.get("roi")
        ci_g = t.get("ci_gid") or [None, None]
        ci_d = t.get("ci_date") or [None, None]
        pl = t.get("placebo_roi")
        pass_roi = (roi_v is not None and roi_v > 0 and ci_g[0] is not None and ci_g[0] > 0 and
                    ci_d[0] is not None and ci_d[0] > 0 and t.get("n", 0) >= 50 and
                    t.get("n_dates", 0) >= 15 and t.get("q_bh") is not None and t["q_bh"] <= 0.05 and
                    t.get("q_holm") is not None and t["q_holm"] <= 0.05 and
                    (pl is not None and roi_v > pl))
        if pass_roi:
            roi_passing.append(t["id"])
        cell, model, arm = t["cell"], t["model"], t["arm"]
        f1 = fold_roi.get((cell, model, arm, "F1"))
        f2 = fold_roi.get((cell, model, arm, "F2"))
        dir_ok = (f1 is not None and f2 is not None and (f1.get("roi") or 0) > 0 and (f2.get("roi") or 0) > 0)
        hist_ok = all(beats_both(f, cell, model, "B1_market_close") for f in ("F1", "F2"))
        f3_mid_ok = beats_both("F3", cell, model, "Kalshi_mid")
        f3_close_ok = beats_both("F3", cell, model, "B1_market_close")
        if pass_roi and dir_ok and hist_ok and f3_mid_ok and f3_close_ok:
            edge_candidates.append({"id": t["id"], "cell": cell, "model": model, "arm": arm,
                                    "roi": roi_v, "n": t["n"], "n_dates": t["n_dates"]})

    f3_test_dates = len(f3_res.get("test_et_dates", []))
    f3_rows_total = 0
    for c, v in f3_res.get("cells", {}).items():
        if "models" in v and "ROT" in v["models"]:
            f3_rows_total += int(v["models"]["ROT"].get("n_test", 0))
    full_dec_gate = bool(cov.get("dec_nba_prop_settled_dates", 0) >= 15 and
                         cov.get("dec_nba_prop_settled_sides", 0) >= 23000)
    coverage_gate = bool(full_dec_gate and f3_test_dates >= 15)
    hist_pass = {}
    f3_mid_pass = {}
    f3_close_pass = {}
    for cell in CELLS:
        hist_pass[cell] = beats_both("F1", cell, "ROT", "B1_market_close") and \
                          beats_both("F2", cell, "ROT", "B1_market_close")
        f3_mid_pass[cell] = beats_both("F3", cell, "ROT", "Kalshi_mid")
        f3_close_pass[cell] = beats_both("F3", cell, "ROT", "B1_market_close")
    matched_hist = [c for c in CELLS if hist_pass[c]]
    f3_mid_any = any(f3_mid_pass.values())
    f3_close_any = any(f3_close_pass.values())
    EDGE = bool(len(edge_candidates) > 0 and coverage_gate and f3_test_dates >= 15)
    DEPLOYABLE_FIX = bool((not EDGE) and len(matched_hist) > 0 and f3_mid_any)
    if EDGE:
        verdict = "EDGE"
    elif DEPLOYABLE_FIX:
        verdict = "DEPLOYABLE FIX"
    elif cov.get("featured_rows_pre_ask", 0) < MIN_ROI_N or f3_test_dates == 0:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    gates = {
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": coverage_gate, "full_dec_coverage_gate": full_dec_gate,
        "f3_test_max_et_dates": int(f3_test_dates), "f3_test_ge15": bool(f3_test_dates >= 15),
        "f3_test_rows_sum": int(f3_rows_total),
        "primary_cell": PRIMARY_CELL,
        "roi_passing_all_roi_gates": roi_passing,
        "edge_roi_candidates_passing": edge_candidates,
        "hist_rot_b1_pass_by_cell": hist_pass,
        "matched_hist_cells": matched_hist,
        "f3_rot_beats_kalshi_mid_by_cell": f3_mid_pass,
        "f3_rot_beats_b1_close_by_cell": f3_close_pass,
        "f3_mid_any": bool(f3_mid_any), "f3_close_any": bool(f3_close_any),
        "strongest_counterargument": (
            "The prop line already embeds season minutes, starter status and team context; "
            "first-substitution timing and star-off inheritance are noisy game-to-game, coaches "
            "change rotations with fouls, matchups and blowouts, and the real-vig close plus exact "
            "taker fees plus bid-ask spread will exceed any small residual early-usage gain."),
        "confidence": ("moderate-high for NO EDGE on the pregame coach first-substitution / "
                       "star-inheritance ROI hypothesis; low beyond Dec-2026 and for live-only use"),
    }
    return gates


def run_frozen_eval(primary_preds):
    log("running frozen_evaluator + blind_recompute on primary F3 predictions ...")
    fsum = {"primary_cell": PRIMARY_CELL, "rows_attempted": 0}
    blind = {}
    tmp_csv = WORK / "_fbq960_tmp_preds.csv"
    tmp_claim = WORK / "_fbq960_tmp_claim.json"
    tmp_eval = WORK / "_fbq960_tmp_eval.json"
    try:
        if primary_preds is None or not len(primary_preds):
            fsum["error"] = "no primary F3 predictions"
            return fsum, blind
        prim = primary_preds.copy()
        prim["date"] = prim["date_et"].astype(str)
        prim["outcome"] = prim["y"].astype(int)
        cols = ["p_model", "p_market", "ask", "outcome", "date", "et_date", "game_id", "gid", "fold", "cell"]
        prim["cell"] = PRIMARY_CELL
        out = prim[[c for c in cols if c in prim.columns]].copy()
        out.to_csv(tmp_csv, index=False)
        fsum["rows_attempted"] = int(len(out))
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_PRIMARY_PTS_OVER_INHERIT_HI_ROT",
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(tmp_eval)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if tmp_eval.exists():
            raw = json.load(open(tmp_eval))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(tmp_claim, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(tmp_claim), "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in
                         ["result", "tol", "n_recomputed", "split", "comparisons", "notes",
                          "promotion_edge"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (tmp_csv, tmp_claim, tmp_eval):
            try:
                pth.unlink()
            except Exception:
                pass
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind


# ===========================================================================
# 8. Report + master findings
# ===========================================================================
def write_report(res):
    A = []
    g = res["gates"]
    ms = res["multiplicity"]
    cov = res["coverage"]
    ha = res["hist_audit"]
    pa = res["pbp_audit"]
    A.append("# FBQ-960: NBA Coach Rotation Microstructure (First-Substitution Timing, "
             "Staggered Star Pairings, Second-Unit Inheritance) -> NBA Player Props")
    A.append("")
    A.append(f"- Study: `{STUDY}` | generated: {res['generated_utc']} | seed: {SEED} | "
             f"B={B_BOOT} game+ET-date clustered bootstrap")
    A.append(f"- **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    A.append(f"- Formal tests: {ms['n_tests']} | BH q<=0.05: {ms['n_bh_le_005']} (beneficial "
             f"{ms['n_bh_le_005_beneficial']}) | Holm<=0.05: {ms['n_holm_le_005']} (beneficial "
             f"{ms['n_holm_le_005_beneficial']}) | coverage gate={g['coverage_gate']}")
    A.append(f"- Pre-registered primary test: `{PRIMARY_CELL}` (ROT model, rot_inherit_usage_20 "
             f">= 2023-24 p67 threshold {ha['thresholds_2023_24']['pts']['hi_q67']:.4f})")
    A.append(f"- F3 Design B test ET dates={g['f3_test_max_et_dates']} (>=15 required: "
             f"{g['f3_test_ge15']}); F3 test rows summed across cells={g['f3_test_rows_sum']}")
    A.append("")
    A.append("## Bottom Line (strongest counterargument first)")
    A.append(f"- **Counterargument:** {g['strongest_counterargument']}")
    emp = res["empirical"]
    ep = []
    for k, v in emp.items():
        ep.append(f"{k}: delta={fmt(v.get('delta'),4)} CI_gid={fmt_ci(v.get('ci_gid'))} "
                  f"CI_date={fmt_ci(v.get('ci_date'))} p_cons={fmt(v.get('p_cons'),3)}")
    A.append("- Empirical coupling (high vs low prior rot_inherit_usage_20): " + "; ".join(ep) + ".")
    A.append(f"- **Verdict:** **{g['verdict']}**; confidence: {g['confidence']}.")
    A.append("")
    A.append("## Data & Fixed Split")
    A.append(f"- Historical F1/F2 real-vig consensus_main rows={ha['rows_raw']:,} (stats pts/reb/ast/tpm, "
             f"seasons {ha['seasons']}, games={ha['games']}, dates={ha['dates']}, fair==ask="
             f"{ha['fair_eq_ask_rate']:.6f}, dropped={ha['fair_eq_ask_rows_dropped']}, "
             f"po+pu vig mean={ha['po_pu_vig_mean']:.4f}, banned translated_main_fair used="
             f"{ha['translated_main_fair_used']}, date range={ha['date_range']}); "
             f"2023-24 thresholds (p33/p67 of rot_inherit_usage_20): "
             + ", ".join(f"{k}: ({v['lo_q33']:.4f}, {v['hi_q67']:.4f})"
                         for k, v in ha["thresholds_2023_24"].items()) + ".")
    A.append(f"- Historical rotation feature coverage mean={ha['rot_feature_coverage_mean']:.3f}; "
             f"invented coverage mean={float(np.mean(list(ha['invented_feature_coverage'].values()))):.3f}.")
    A.append(f"- PBP rotation extraction raw player-games={pa.get('rows',0):,}, games={pa.get('games',0):,}, "
             f"dates={pa.get('dates',0):,}; season counts={pa.get('season_counts')}; sources="
             f"{pa.get('sources')}; skipped games={pa.get('skipped_games')}, OT games={pa.get('ot_games')}, "
             f"bad subs={pa.get('bad_subs')}; validation vs box: FGA exact={fmt(pa.get('fga_exact'),3)} "
             f"MAE={fmt(pa.get('fga_mae'),3)}, AST exact={fmt(pa.get('ast_exact'),3)}, "
             f"PTS exact={fmt(pa.get('pts_exact'),3)}; first-sub found frac="
             f"{fmt(pa.get('first_sub_found_frac'),3)}, star1 first exit found frac="
             f"{fmt(pa.get('star1_exit_found_frac'),3)}.")
    A.append(f"- F3 Dec-2026 real Kalshi PTS/REB/AST/3PT: quote files={cov.get('quote_files')}, "
             f"quote rows(all sports)={cov.get('quote_rows_total'):,}; full-Dec settled all-sport "
             f"sides={cov.get('dec_all_sport_settled_sides'):,} over {cov.get('dec_all_sport_settled_dates')} "
             f"ET dates; full-Dec settled NBA props tickers={cov.get('dec_nba_prop_settled_tickers'):,} "
             f"over {cov.get('dec_nba_prop_settled_dates')} ET dates "
             f"({cov.get('dec_nba_prop_settled_sides'):,} ticker-sides); main-line pre-box rows="
             f"{cov.get('main_rows_pre_box')}; box-matched rows={cov.get('box_matched_rows')}, "
             f"unmatched={cov.get('box_unmatched')}, DNP excluded={cov.get('dnp_excluded')}, "
             f"settlement-vs-box mismatches={cov.get('settlement_vs_box_mismatch')}, ET quote-vs-box "
             f"mismatches={cov.get('et_mismatch_quote_vs_box')}; B1 close matched rows="
             f"{cov.get('b1_close_matched_rows')}; rotation feature coverage="
             f"{fmt(cov.get('rot_feature_coverage'),3)}; stat counts={cov.get('stat_counts')}; "
             f"date range={cov.get('featured_date_range')}.")
    A.append("- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test "
             "2025-26; F3 canonical FBQ-911 Design B rolling-origin 3 folds (12-03..06 -> 12-07..13; "
             "12-03..13 -> 12-14..19; 12-03..19 -> 12-21..26 box cap; 12-27 holdout not fitted); "
             "zero game overlap; Nov 28-29 excluded; ET slate dates via America/New_York; features "
             "strictly prior-date.")
    A.append("- Guardrails: no translated_main_fair rows; real-vig consensus_main historical + real "
             "Kalshi asks F3; exact ceil taker fee; spread<=0.05; DNP excluded; no maker-ROI claim; "
             "no SQLite opened; no naive independent SGP baseline.")
    A.append("")
    A.append("## Pre-registered Primary Test (`PTS_OVER_INHERIT_HI`, ROT)")
    pr = res.get("primary_summary", {})
    A.append(f"- Historical OOS: F1 dBrier={fmt(pr.get('F1_dBrier'),5)} dLogLoss="
             f"{fmt(pr.get('F1_dLL'),5)} (p_cons_LL={fmt(pr.get('F1_pLL'),4)}); F2 dBrier="
             f"{fmt(pr.get('F2_dBrier'),5)} dLogLoss={fmt(pr.get('F2_dLL'),5)} "
             f"(p_cons_LL={fmt(pr.get('F2_pLL'),4)}) vs B1_market_close.")
    A.append(f"- F3 vs Kalshi mid: dBrier={fmt(pr.get('F3_mid_dBrier'),5)} dLogLoss="
             f"{fmt(pr.get('F3_mid_dLL'),5)} (p_cons_LL={fmt(pr.get('F3_mid_pLL'),4)}); vs B1 close: "
             f"n={pr.get('F3_close_n')} dBrier={fmt(pr.get('F3_close_dBrier'),5)} dLogLoss="
             f"{fmt(pr.get('F3_close_dLL'),5)}.")
    A.append(f"- Pooled OOS ROI (F1+F2+F3 real prices, fee-adjusted): ALL roi={pct(pr.get('pooled_ALL_roi'))} "
             f"n={pr.get('pooled_ALL_n')} dates={pr.get('pooled_ALL_dates')}; EDGE0 roi="
             f"{pct(pr.get('pooled_EDGE0_roi'))} n={pr.get('pooled_EDGE0_n')} dates="
             f"{pr.get('pooled_EDGE0_dates')}; placebo={pct(pr.get('pooled_EDGE0_placebo'))}.")
    if res.get("frozen_evaluator", {}).get("metrics"):
        fm = res["frozen_evaluator"]["metrics"]
        A.append(f"- Frozen evaluator (F3 primary): n={fm.get('n')} hit_rate={fmt(fm.get('hit_rate'),4)} "
                 f"brier={fmt(fm.get('brier_model'),4)} vs market={fmt(fm.get('brier_market'),4)} "
                 f"roi_post_fee={pct(fm.get('roi_post_fee'))}; blind_recompute="
                 f"{res.get('blind_recompute', {}).get('result')}.")
    else:
        A.append(f"- Frozen evaluator: {res.get('frozen_evaluator', {}).get('error', 'not run')}.")
    A.append("")
    A.append("## Historical F1/F2 OOS vs B1_market_close (top cells, BASE vs ROT)")
    rows = []
    for fold in ("F1", "F2"):
        fo = res["hist_folds"].get(fold, {})
        for cell in CELLS:
            c = fo.get("cells", {}).get(cell, {})
            if not c or c.get("insufficient"):
                continue
            for m in ("BASE", "ROT"):
                mm = c.get("models", {}).get(m)
                if not mm:
                    continue
                rows.append([fold, cell, m, c["n_test"], c["n_dates"],
                             fmt(mm["d_brier"], 5), fmt(mm["d_ll"], 5),
                             fmt_ci(mm["ci_gid_ll"], 5), fmt_ci(mm["ci_date_ll"], 5),
                             fmt(mm["p_cons_ll"], 4)])
    A.append(md_table(["fold", "cell", "model", "n_test", "dates", "dBrier", "dLogLoss",
                       "CI_gid_dLL", "CI_date_dLL", "p_cons_LL"], rows[:80]))
    A.append("")
    A.append("## F3 Dec-2026 OOS (Design B folds, real Kalshi asks)")
    rows = []
    for cell in CELLS:
        c = res["f3"].get("cells", {}).get(cell, {})
        if not c or c.get("insufficient"):
            continue
        for m in ("BASE", "ROT"):
            mm = c.get("models", {}).get(m)
            if not mm:
                continue
            rows.append([cell, m, mm.get("n_test"), mm.get("n_test_dates"),
                         fmt(mm["d_brier"], 5), fmt(mm["d_ll"], 5),
                         fmt_ci(mm["ci_gid_ll"], 5), fmt_ci(mm["ci_date_ll"], 5),
                         fmt(mm["p_cons_ll"], 4)])
            if mm.get("b1_close"):
                bc = mm["b1_close"]
                rows.append([cell, m + "|B1close", bc.get("n"), "", fmt(bc["d_brier"], 5),
                             fmt(bc["d_ll"], 5), fmt_ci(bc["ci_gid_ll"], 5),
                             fmt_ci(bc["ci_date_ll"], 5), fmt(bc["p_cons_ll"], 4)])
    A.append(md_table(["cell", "model", "n_test", "dates", "dBrier", "dLogLoss",
                       "CI_gid_dLL", "CI_date_dLL", "p_cons_LL"], rows[:90]))
    A.append("")
    A.append("## Pooled OOS Fee-Adjusted ROI (real prices, top by |roi| / primary)")
    pool_rows = []
    for key, v in sorted(res["pooled_roi"].items(), key=lambda kv: -(kv[1].get("roi") or -9))[:25]:
        pool_rows.append([key, v.get("n"), v.get("n_dates"), pct(v.get("roi")),
                          pct_ci(v.get("ci_gid")), pct_ci(v.get("ci_date")),
                          pct(v.get("placebo_roi"))])
    A.append(md_table(["cell|model|arm", "n", "dates", "ROI", "CI_gid", "CI_date", "placebo_roi"],
                      pool_rows))
    A.append("")
    A.append("## Invented Candidate Variables (autonomous PBP feature discovery, WF-tested vs BASE)")
    cand_src = {
        "cand_rim_rate_20": "nba_plays shot_distance/type layup-dunk (FGA <=4ft share, prior 20g)",
        "cand_three_rate_20": "nba_plays text 'three point' / points_attempted==3 (3PA share)",
        "cand_assist_per_fga_20": "nba_plays assist athlete + FGA (AST/FGA creation ratio)",
        "cand_pts_per_fga_20": "nba_plays scoring_play/score_value + FTA (points per shot attempt)",
        "cand_assisted_fgm_rate_20": "nba_plays is_assisted/assist text (assisted FGM share)",
        "cand_q1_min_x_b2b": "PBP Q1 on-court seconds x fs_nba_base b2b (fatigue micro-context)",
        "cand_second_unit_usage_20": "PBP both top-2 stars off H1 FGA/min (second-unit engine)",
        "cand_q1_fga_per_min_20": "PBP Q1 FGA per on-court minute (fast-start usage)",
        "cand_first6_fga_share_20": "PBP first-6-min FGA / team FGA (early script share)",
        "cand_q1_fga_lift_20": "PBP Q1 FGA/min minus full-game FGA/min (early blitz tendency)",
    }
    rows = []
    for cand in INVENTED:
        f1 = None
        for t in res["tests"]:
            if t.get("kind") == "score" and t.get("family") == "hist_candidate" and \
                    t.get("model") == cand and t.get("metric") == "logloss" and \
                    t.get("fold") == "F1" and t.get("cell") == PRIMARY_CELL:
                f1 = t
        rows.append([cand, cand_src.get(cand, ""), "PBP nba_plays + box",
                     fmt(f1.get("d_ll"), 5) if f1 else "n/a",
                     fmt(f1.get("p_raw"), 4) if f1 else "n/a",
                     fmt(f1.get("q_bh"), 4) if f1 else "n/a"])
    A.append(md_table(["candidate", "verified local source columns", "source", "F1 dLL vs B1",
                       "p_raw", "q_bh"], rows))
    A.append("")
    A.append("## Multiplicity & Gates")
    A.append(f"- Tests by family: {ms['by_family']}")
    A.append(f"- BH q<=0.05: {ms['n_bh_le_005']} (beneficial {ms['n_bh_le_005_beneficial']}); "
             f"Holm<=0.05: {ms['n_holm_le_005']} (beneficial {ms['n_holm_le_005_beneficial']})")
    A.append(f"- ROI passing all ROI gates: {g['roi_passing_all_roi_gates']}; EDGE candidates: "
             f"{g['edge_roi_candidates_passing']}")
    A.append(f"- Hist ROT beats B1 close cells both metrics: {g['matched_hist_cells']}; "
             f"F3 ROT beats Kalshi mid cells: {[k for k, v in g['f3_rot_beats_kalshi_mid_by_cell'].items() if v]}; "
             f"F3 ROT beats B1 close cells: {[k for k, v in g['f3_rot_beats_b1_close_by_cell'].items() if v]}")
    A.append("")
    A.append("## Interpretation")
    if g["verdict"] == "EDGE":
        A.append("- Fee-adjusted OOS ROI at real prices beats both clustered CI lower bounds, BH/Holm, "
                 "n/date and Brier/log-loss gates, and beats a price-matched placebo.")
    else:
        A.append(f"- **Why {g['verdict']}:** {g['strongest_counterargument']}")
        A.append("- Rotation microstructure (first-substitution timing, star-off inheritance, staggered "
                 "star overlap, second-unit and ATO usage) is measured in strict prior-game state but "
                 "does not clear the real-price ROI + clustered-CI + BH/Holm + market-beating gate; "
                 "the minutes-only BASE control already captures most of the market-embedded signal.")
        A.append("- **Next branch 1:** live in-game trigger: at the first actual Q1 substitution/star exit, "
                 "re-estimate the inheritor's remaining minutes and usage live, then trade live Kalshi "
                 "props only with a fill-conditional maker simulation before any maker claim.")
        A.append("- **Next branch 2:** lineup-geometry / teammate-conditional usage with richer play-type "
                 "context (PnR handler vs roll, spot-up vs cutter) and hierarchical shrinkage across "
                 "multi-season coach rosters, pre-registered on a >=15-ET-date forward window.")
    A.append("")
    A.append("## Artifacts")
    A.append(f"- Script: `research/freebuff_runs/{STEM}.py`; metrics JSON: `{STEM}.json`; report: "
             f"`{STEM}.md`; preds CSV kept={res.get('preds_csv_kept', False)}; intermediate raw PBP "
             f"feature cache in fbq960_work deleted after run.")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(A) + "\n")


def append_master(res):
    g = res["gates"]
    ms = res["multiplicity"]
    pr = res.get("primary_summary", {})
    emp = res["empirical"]
    e0 = emp.get("pts|hi_vs_lo|resid_mkt", {})
    lines = [
        f"<!-- FBQ-960 verified summary ({res['generated_utc'][:10]}) -->",
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; "
        f"confidence: {g['confidence']}); strongest counterargument first: prop lines already embed "
        f"season minutes and role, rotation timing is noisy, and real-vig close/Kalshi mid plus exact "
        f"taker fees and spread exceed any small residual early-usage gain.",
        f"2. **Data/guardrails:** historical real-vig consensus_main pts/reb/ast/tpm rows="
        f"{res['hist_audit']['rows_raw']:,} (2023-24..2025-26, fair==ask="
        f"{res['hist_audit']['fair_eq_ask_rate']:.6f}, dropped={res['hist_audit']['fair_eq_ask_rows_dropped']}); "
        f"PBP 2023-24..2026-27 player-games={res['pbp_audit'].get('rows',0):,} games="
        f"{res['pbp_audit'].get('games',0):,} (FGA exact={res['pbp_audit'].get('fga_exact',0):.3f}, "
        f"AST exact={res['pbp_audit'].get('ast_exact',0):.3f}); F3 Dec-2026 real Kalshi 4-series "
        f"settled dates={res['coverage'].get('dec_nba_prop_settled_dates')} sides="
        f"{res['coverage'].get('dec_nba_prop_settled_sides'):,}, Design B test dates="
        f"{g['f3_test_max_et_dates']}; no translated_main_fair, no maker claim, no SQLite opened, "
        f"Nov 28-29 excluded, ET dates.",
        f"3. **Primary `{PRIMARY_CELL}` ROT:** empirical hi-vs-lo rot_inherit_usage_20 residual_mkt "
        f"delta={fmt(e0.get('delta'),4)} CI_gid={fmt_ci(e0.get('ci_gid'))} CI_date="
        f"{fmt_ci(e0.get('ci_date'))} p_cons={fmt(e0.get('p_cons'),3)}; F1/F2 dBrier vs B1 close "
        f"{fmt(pr.get('F1_dBrier'),5)}/{fmt(pr.get('F2_dBrier'),5)}, dLL "
        f"{fmt(pr.get('F1_dLL'),5)}/{fmt(pr.get('F2_dLL'),5)}; F3 vs Kalshi mid dBrier="
        f"{fmt(pr.get('F3_mid_dBrier'),5)} dLL={fmt(pr.get('F3_mid_dLL'),5)}; pooled OOS ROI ALL="
        f"{pct(pr.get('pooled_ALL_roi'))} (n={pr.get('pooled_ALL_n')}, dates={pr.get('pooled_ALL_dates')}), "
        f"EDGE0={pct(pr.get('pooled_EDGE0_roi'))} placebo={pct(pr.get('pooled_EDGE0_placebo'))}.",
        f"4. **Multiplicity/ROI gates:** formal tests={ms['n_tests']}, BH<=0.05={ms['n_bh_le_005']} "
        f"(beneficial {ms['n_bh_le_005_beneficial']}), Holm<=0.05={ms['n_holm_le_005']} (beneficial "
        f"{ms['n_holm_le_005_beneficial']}); ROI passing all ROI gates={g['roi_passing_all_roi_gates']}; "
        f"EDGE candidates={len(g['edge_roi_candidates_passing'])}; frozen_evaluator="
        f"{res.get('frozen_evaluator', {}).get('metrics', {}).get('n')} rows, blind_recompute="
        f"{res.get('blind_recompute', {}).get('result')}.",
        f"5. **Artifacts/next:** `research/freebuff_runs/{STEM}.{{py,json,md}}`; preds CSV kept="
        f"{res.get('preds_csv_kept', False)}; 10 invented PBP candidates WF-tested and included in "
        f"BH/Holm; intermediate PBP cache deleted; next: (i) live in-game first-sub star-exit trigger "
        f"with fill-conditional maker sim, (ii) play-type lineup geometry with multi-season "
        f"hierarchical shrinkage on >=15-ET-date forward window.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n\n")


# ===========================================================================
# 9. Main
# ===========================================================================
def main():
    WORK.mkdir(parents=True, exist_ok=True)
    # overwrite guard
    for pth in (OUT_JSON, OUT_MD):
        if pth.exists():
            r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(pth)],
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"REFUSING to overwrite git-tracked report {pth}")
    bx, box, star_ranks = load_box()
    if RAW_CACHE.exists():
        raw = pd.read_parquet(RAW_CACHE)
        audit_path = WORK / "extract_audit.json"
        if audit_path.exists():
            pbp_audit = json.load(open(audit_path))
        else:
            pbp_audit = {"rows": int(len(raw)), "games": int(raw["gid"].nunique())}
    else:
        raw, pbp_audit = extract_all(box, star_ranks)
        json.dump(sanitize(pbp_audit), open(WORK / "extract_audit.json", "w"), indent=1)
    state = build_state(raw)
    state.to_parquet(WORK / "state.parquet", index=False)
    hist, hist_audit, thresholds = load_hist(state)
    hist_res, oos_hist = run_hist_folds(hist, thresholds)
    f3, cov = build_f3(hist, bx, state, thresholds)
    if len(f3):
        f3_res, oos_f3, primary_preds = run_f3(f3, thresholds)
    else:
        f3_res, oos_f3, primary_preds = {"cells": {}, "test_et_dates": []}, {}, None
    emp = run_empirical(hist, thresholds)
    pooled = run_pooled_roi(oos_hist, oos_f3)
    ms = apply_multiplicity(_TESTS)
    gates = compute_gates(hist_res, f3_res, cov, _TESTS, pooled, pbp_audit, hist_audit)
    fsum, blind = run_frozen_eval(primary_preds)
    # primary summary
    def _find_test(**kw):
        for t in _TESTS:
            if all(t.get(k) == v for k, v in kw.items()):
                return t
        return None
    pr = {}
    for fold in ("F1", "F2"):
        tb = _find_test(kind="score", fold=fold, cell=PRIMARY_CELL, model="ROT",
                        metric="brier", vs="B1_market_close")
        tl = _find_test(kind="score", fold=fold, cell=PRIMARY_CELL, model="ROT",
                        metric="logloss", vs="B1_market_close")
        pr[f"{fold}_dBrier"] = tb.get("d_brier") if tb else None
        pr[f"{fold}_dLL"] = tl.get("d_ll") if tl else None
        pr[f"{fold}_pLL"] = tl.get("p_raw") if tl else None
    tm = _find_test(kind="score", fold="F3", cell=PRIMARY_CELL, model="ROT",
                    metric="logloss", vs="Kalshi_mid")
    tb = _find_test(kind="score", fold="F3", cell=PRIMARY_CELL, model="ROT",
                    metric="brier", vs="Kalshi_mid")
    pr["F3_mid_dLL"] = tm.get("d_ll") if tm else None
    pr["F3_mid_dBrier"] = tb.get("d_brier") if tb else None
    pr["F3_mid_pLL"] = tm.get("p_raw") if tm else None
    tc = _find_test(kind="score", fold="F3", cell=PRIMARY_CELL, model="ROT",
                    metric="logloss", vs="B1_market_close")
    tcb = _find_test(kind="score", fold="F3", cell=PRIMARY_CELL, model="ROT",
                     metric="brier", vs="B1_market_close")
    pr["F3_close_dLL"] = tc.get("d_ll") if tc else None
    pr["F3_close_dBrier"] = tcb.get("d_brier") if tcb else None
    pr["F3_close_n"] = tc.get("n") if tc else None
    for arm in ("ALL", "EDGE0"):
        pv = pooled.get(f"{PRIMARY_CELL}|ROT|{arm}", {})
        pr[f"pooled_{arm}_roi"] = pv.get("roi")
        pr[f"pooled_{arm}_n"] = pv.get("n")
        pr[f"pooled_{arm}_dates"] = pv.get("n_dates")
        pr[f"pooled_{arm}_placebo"] = pv.get("placebo_roi")
    # preds CSV only if EDGE or DEPLOYABLE FIX
    preds_kept = False
    if gates["verdict"] in ("EDGE", "DEPLOYABLE FIX") and primary_preds is not None and len(primary_preds):
        out = primary_preds.copy()
        out["p_market"] = out["p_market"].astype(float)
        out["ask"] = out["ask"].astype(float)
        out["outcome"] = out["y"].astype(int)
        out["cell"] = PRIMARY_CELL
        cols = ["p_model", "p_market", "ask", "outcome", "date_et", "gid", "fold", "cell"]
        out.rename(columns={"date_et": "et_date", "gid": "game_id"})[
            [c for c in ["p_model", "p_market", "ask", "outcome", "et_date", "game_id", "fold", "cell"]
             if c in out.rename(columns={"date_et": "et_date", "gid": "game_id"}).columns]
        ].to_csv(OUT_PREDS, index=False)
        preds_kept = True
    res = {
        "study": STUDY, "generated_utc": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": SEED, "bootstrap_B": B_BOOT, "verdict": gates["verdict"],
        "coverage": cov, "hist_audit": hist_audit, "pbp_audit": pbp_audit,
        "empirical": emp, "hist_folds": hist_res,
        "f3": {k: v for k, v in f3_res.items() if k != "primary_preds"},
        "pooled_roi": pooled, "primary_summary": pr,
        "gates": gates, "multiplicity": ms,
        "frozen_evaluator": fsum, "blind_recompute": blind,
        "tests": _TESTS, "preds_csv_kept": preds_kept,
    }
    res = sanitize(res)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2)
    write_report(res)
    append_master(res)
    shutil.rmtree(WORK, ignore_errors=True)
    log(f"done verdict={gates['verdict']} tests={ms['n_tests']} "
        f"artifacts={OUT_JSON.name},{OUT_MD.name} preds={preds_kept}")


if __name__ == "__main__":
    main()
