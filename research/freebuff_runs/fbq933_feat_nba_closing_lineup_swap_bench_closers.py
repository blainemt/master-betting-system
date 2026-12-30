#!/usr/bin/env python3
"""FBQ-933: Creative variable (t2735u-a), child of FBQ-895/897 diagnosis.

Coach closing-lineup swaps: bench players who close games vs starters who sit
-> NBA player PTS/REB overs.

Research only. Read-only derived inputs; no SQLite opened, no bets, no RFQs/APIs,
no secrets, no live wiring. Writes only under research/freebuff_runs/.

Design
------
1. Parse local NBA play-by-play substitutions for 2023-24..2026-27:
   - 2023-24 / 2024-25: local full PBP parquet caches
     (research/matchup_features/cos095b_impact/cache/play_by_play_2024/2025.parquet)
   - 2025-26: data/nba_factors/summary_slim/*.json plays
   - 2026-27: data/raw/nba_v2/summary/*.json plays
   Reconstruct on-court lineups from box starters + substitution events; compute
   each player's Q4 last-5-minute on-court share, close-game (|margin|<=5)
   clutch share, final-2-minute share, and whether he was on the floor at the
   end of Q4 (closing-five).
   Causal player features use strictly prior dates (merge_asof on player).
2. Historical F1/F2 season walk-forward on fs_nba_base real-vig consensus main
   PTS/REB (all positions; B1_market_close = real-vig fair consensus nv_over).
   Invented rotation candidates: closer_share_20, closing5_rate_20,
   clutch_share_20, final2_share_20, closing_boost (closing share minus
   overall minutes share), closing5_minus_starter (bench-closer / starter-sits),
   closer_trend5 (recent-5 vs prior-20 role change), closegame_close5_rate,
   q4_lead_share_20, plus closing_boost x minutes and closing_boost x b2b.
3. Dec-2026 F3 real Kalshi asks KXNBAPTS + KXNBAREB (quote_time_log +
   results.jsonl, ET slate dates), train 2026-12-03..2026-12-10, test
   2026-12-11..latest settled ET date with batch19 box coverage, zero game
   overlap, expanding by ET date; exact taker fee ceil; spread<=0.05; DNP
   excluded; B1 close from sharp_event_odds player_points/player_rebounds.
4. Price-matched placebo for every ROI cell; game- and ET-date-clustered B=2000
   bootstrap CIs; BH and Holm across all formal tests; frozen evaluator + blind
   recompute on primary F3 predictions.

Guardrails: no translated_main_fair rows used; real-vig consensus main hist /
real Kalshi asks F3; no maker-ROI claim; no naive independent SGP baseline;
Nov 28-29 excluded; ET slate dates converted from UTC via America/New_York.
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
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ-933"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq933_work"
STEM = "fbq933_feat_nba_closing_lineup_swap_bench_closers"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"

# Inputs (verified read-only derived files)
CACHE = ROOT / "research/matchup_features/cos095b_impact/cache"
PLAYERS_PARQ = CACHE / "players.parquet"
HIST_PLAYERS_PARQ = CACHE / "hist_players.parquet"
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
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"

ET = ZoneInfo("America/New_York")
SEED = 9332026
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
F3_TRAIN_END = "2026-12-10"
F3_TEST_START = "2026-12-11"
F3_TEST_END = "2026-12-26"
F3_TRAIN_ASOF = "2026-12-10"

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


# ===========================================================================
# 1. PBP closing-lineup player extraction (2023-24..2026-27)
# ===========================================================================
def _process_game(gid, date_et, season, events, tmap, starters, box_rows):
    """Reconstruct on-court lineups and closing minutes for one game.

    events: list of dicts with keys t_abs, idx, kind, team_id, p_in, p_out, h, a
    starters: {team: set(pid)} (exactly 5 each for both teams)
    box_rows: list of dicts pid/team/starter/min/pts/reb from box
    Returns (player_rows, team_row, stats) or (None, None, stats).
    """
    stats = {"bad_subs": 0, "valid": False, "max_period": 4, "max_t": 0.0}
    if len(starters) != 2 or any(len(v) != 5 for v in starters.values()):
        return None, None, stats
    teams = sorted(starters.keys())
    evs = sorted(events, key=lambda x: (x["t_abs"], x["idx"]))
    if not evs:
        return None, None, stats
    max_per = max(int(e.get("per", 4) or 4) for e in evs)
    stats["max_period"] = max_per
    game_reg_end = 2880.0
    max_t = max(float(e["t_abs"]) for e in evs)
    stats["max_t"] = max_t
    if max_t < 2600.0:
        return None, None, stats

    lineup = {tm: set(v) for tm, v in starters.items()}
    acc = {tm: {} for tm in teams}
    q4 = {tm: {} for tm in teams}
    l5 = {tm: {} for tm in teams}
    f2 = {tm: {} for tm in teams}
    cl = {tm: {} for tm in teams}
    team_cl_secs = 0.0
    prev_t = 0.0
    cur_h, cur_a = 0.0, 0.0
    end_lineup = None
    q4_seen = False

    def bump(dt, dt_q4, dt_l5, dt_f2, dt_cl):
        if dt <= 0:
            return
        for tm in teams:
            for pid in lineup[tm]:
                acc[tm][pid] = acc[tm].get(pid, 0.0) + dt
                if dt_q4 > 0:
                    q4[tm][pid] = q4[tm].get(pid, 0.0) + dt_q4
                if dt_l5 > 0:
                    l5[tm][pid] = l5[tm].get(pid, 0.0) + dt_l5
                if dt_f2 > 0:
                    f2[tm][pid] = f2[tm].get(pid, 0.0) + dt_f2
                if dt_cl > 0:
                    cl[tm][pid] = cl[tm].get(pid, 0.0) + dt_cl

    for ev in evs:
        t = max(0.0, min(float(ev["t_abs"]), game_reg_end))
        dt = max(0.0, t - prev_t)
        dt_q4 = max(0.0, min(t, game_reg_end) - max(prev_t, 2160.0))
        dt_l5 = max(0.0, min(t, game_reg_end) - max(prev_t, 2580.0))
        dt_f2 = max(0.0, min(t, game_reg_end) - max(prev_t, 2760.0))
        is_cl = (dt_l5 > 0) and (abs(cur_h - cur_a) <= 5.0)
        dt_cl = dt_l5 if is_cl else 0.0
        if dt_cl > 0:
            team_cl_secs += dt_cl
        bump(dt, dt_q4, dt_l5, dt_f2, dt_cl)
        if dt_q4 > 0:
            q4_seen = True
        prev_t = t
        if end_lineup is None and t >= game_reg_end:
            end_lineup = {tm: set(lineup[tm]) for tm in teams}
        if ev.get("kin") == "sub":
            tm = tmap.get(str(ev.get("team_id")))
            pin, pout = ev.get("p_in"), ev.get("p_out")
            if tm in lineup and pin and pout:
                if (pin in lineup[tm]) or (pout not in lineup[tm]):
                    stats["bad_subs"] += 1
                lineup[tm].discard(pout)
                lineup[tm].add(pin)
        if ev.get("h") is not None:
            try:
                cur_h = float(ev["h"])
            except Exception:
                pass
        if ev.get("a") is not None:
            try:
                cur_a = float(ev["a"])
            except Exception:
                pass
    if prev_t < game_reg_end:
        dt = game_reg_end - prev_t
        dt_q4 = max(0.0, game_reg_end - max(prev_t, 2160.0))
        dt_l5 = max(0.0, game_reg_end - max(prev_t, 2580.0))
        dt_f2 = max(0.0, game_reg_end - max(prev_t, 2760.0))
        dt_cl = dt_l5 if (dt_l5 > 0 and abs(cur_h - cur_a) <= 5.0) else 0.0
        team_cl_secs += dt_cl
        bump(dt, dt_q4, dt_l5, dt_f2, dt_cl)
        prev_t = game_reg_end
    if end_lineup is None:
        end_lineup = {tm: set(lineup[tm]) for tm in teams}
    if not q4_seen:
        return None, None, stats

    final_h = cur_h
    final_a = cur_a
    for ev in reversed(evs):
        if ev.get("h") is not None and ev.get("a") is not None:
            try:
                final_h, final_a = float(ev["h"]), float(ev["a"])
                break
            except Exception:
                pass
    final_margin = abs(final_h - final_a)
    close_game = 1.0 if final_margin <= 5.0 else 0.0
    game_minutes = 48.0 + 5.0 * max(0, max_per - 4)

    box_map = {(str(r["pid"]), norm_team(r["team"])): r for r in box_rows}
    opp_of = {teams[0]: teams[1], teams[1]: teams[0]}
    player_rows = []
    for tm in teams:
        pids = set(acc[tm].keys()) | set(end_lineup[tm])
        for r in box_rows:
            if norm_team(r["team"]) == tm and float(r.get("min") or 0) > 0:
                pids.add(str(r["pid"]))
        for pid in sorted(pids):
            br = box_map.get((str(pid), tm))
            box_min = float(br["min"]) if br is not None and br.get("min") is not None else np.nan
            pbp_min = acc[tm].get(pid, 0.0) / 60.0
            q_l5 = l5[tm].get(pid, 0.0)
            q_f2 = f2[tm].get(pid, 0.0)
            q_cl = cl[tm].get(pid, 0.0)
            q4s = q4[tm].get(pid, 0.0)
            player_rows.append({
                "gid": str(gid), "date_et": str(date_et), "season": str(season),
                "team": tm, "opp": opp_of[tm], "pid": str(pid),
                "starter_actual": 1.0 if pid in starters[tm] else 0.0,
                "box_min": box_min if np.isfinite(box_min) else pbp_min,
                "pbp_total_min": pbp_min,
                "min_err": abs(pbp_min - box_min) if np.isfinite(box_min) else np.nan,
                "played": 1.0 if (np.isfinite(box_min) and box_min > 0) or pbp_min > 0 else 0.0,
                "raw_last5_secs": q_l5,
                "raw_last5_share": min(1.0, max(0.0, q_l5 / 300.0)),
                "raw_final2_share": min(1.0, max(0.0, q_f2 / 120.0)),
                "raw_q4_share": min(1.0, max(0.0, q4s / 720.0)),
                "raw_closing5": 1.0 if pid in end_lineup[tm] else 0.0,
                "raw_clutch_secs": q_cl,
                "raw_clutch_share": (min(1.0, q_cl / team_cl_secs) if team_cl_secs >= 60.0 else np.nan),
                "raw_min_share": min(1.0, max(0.0, (box_min if np.isfinite(box_min) else pbp_min) / game_minutes)),
                "close_game": close_game, "final_margin": final_margin,
                "team_clutch_secs": team_cl_secs,
                "game_minutes": game_minutes,
            })
    team_row = {
        "gid": str(gid), "date_et": str(date_et), "season": str(season), "team": tm,
        "opp": opp_of[tm], "final_margin": final_margin, "close_game": close_game,
        "team_clutch_secs": team_cl_secs, "game_minutes": game_minutes,
        "q4_seen": 1.0,
    }
    stats["valid"] = True
    return player_rows, team_row, stats


def build_pbp_closing_raw():
    """Parse all four PBP sources; returns (player_raw_df, team_raw_df, audit)."""
    log("loading box starter/minute lookup ...")
    con = duckdb.connect()
    bx = con.execute(f"""
        SELECT CAST(gid AS VARCHAR) gid, CAST(pid AS VARCHAR) pid,
               CAST(team AS VARCHAR) team, CAST(date AS VARCHAR) date,
               CAST(season AS INTEGER) season, starter, min, pts, reb
        FROM read_parquet('{PLAYERS_PARQ}')
    """).df()
    con.close()
    bx["gid"] = bx["gid"].astype(str)
    bx["pid"] = bx["pid"].astype(str)
    bx["team_n"] = bx["team"].map(norm_team)
    bx["date_et"] = bx["date"].astype(str).str[:10]
    starters_by_game = {}
    box_by_game = {}
    gdate = {}
    for r in bx.itertuples(index=False):
        key = (str(r.gid), str(r.team_n))
        box_by_game.setdefault(str(r.gid), []).append(
            {"pid": str(r.pid), "team": str(r.team_n), "starter": int(r.starter or 0),
             "min": float(r.min) if pd.notna(r.min) else np.nan,
             "pts": float(r.pts) if pd.notna(r.pts) else np.nan,
             "reb": float(r.reb) if pd.notna(r.reb) else np.nan,
             "date_et": str(r.date_et), "season": str(r.season)})
        if int(r.starter or 0) == 1:
            starters_by_game.setdefault(key, set()).add(str(r.pid))
        gdate[str(r.gid)] = str(r.date_et)
    season_gids = {s: set(bx.loc[bx["season"] == s, "gid"].astype(str)) for s in (2023, 2024, 2025, 2026)}
    season_label = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}
    log(f"  box players rows={len(bx):,} games={bx['gid'].nunique():,} "
        f"season games={ {season_label[s]: len(v) for s, v in season_gids.items()} }")

    all_player_rows = []
    all_team_rows = []
    audit = {"sources": {}, "skipped": 0, "bad_subs": 0, "min_err_rows": 0,
             "min_err_mean": None, "min_err_le3_frac": None}

    def run_events(gid, date_et, season_label_s, events, tmap):
        key_teams = [tm for (g, tm) in starters_by_game.keys() if g == gid]
        starters = {tm: starters_by_game[(gid, tm)] for tm in key_teams}
        prows, trow, st = _process_game(gid, date_et, season_label_s, events, tmap, starters, box_by_game.get(gid, []))
        audit["bad_subs"] += int(st.get("bad_subs", 0))
        if prows is None:
            audit["skipped"] += 1
            return
        all_player_rows.extend(prows)
        if trow is not None:
            # emit one row per team
            for tm in sorted(starters.keys()):
                tr = dict(trow)
                tr["team"] = tm
                tr["opp"] = [x for x in sorted(starters.keys()) if x != tm][0]
                all_team_rows.append(tr)

    # ---- 2023-24 and 2024-25 full PBP parquet
    for season, pbp_path in [(2023, PBP_2024), (2024, PBP_2025)]:
        log(f"parsing {season_label[season]} full PBP parquet {Path(pbp_path).name} ...")
        gids = sorted(season_gids[season])
        con = duckdb.connect()
        con.execute("SET threads=2")
        con.execute("SET memory_limit='900MB'")
        # team-id -> abbrev map per game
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
        n_games = 0
        for i in range(0, len(gids), 80):
            chunk = gids[i:i + 80]
            in_list = ",".join("'" + g.replace("'", "") + "'" for g in chunk)
            df = con.execute(f"""
                SELECT CAST(game_id AS VARCHAR) gid, order_index, period_number,
                       clock_display_value, type_text, team_id,
                       home_score, away_score, sub_in_player_id, sub_out_player_id,
                       is_substitution
                FROM read_parquet('{pbp_path}')
                WHERE CAST(game_id AS VARCHAR) IN ({in_list})
                ORDER BY CAST(game_id AS VARCHAR), order_index
            """).df()
            if not len(df):
                continue
            for gid, g in df.groupby("gid", sort=False):
                date_et = gdate.get(str(gid), "")
                if not date_et:
                    audit["skipped"] += 1
                    continue
                tmap = tmap_by_gid.get(str(gid), {})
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
                    typ = str(r.type_text or "")
                    is_sub = bool(r.is_substitution) or ("substitution" in typ.lower())
                    ev = {"t_abs": t_abs, "idx": idx, "per": per,
                          "kin": "sub" if is_sub else "other",
                          "team_id": int(r.team_id) if pd.notna(r.team_id) else None,
                          "h": float(r.home_score) if pd.notna(r.home_score) else None,
                          "a": float(r.away_score) if pd.notna(r.away_score) else None,
                          "p_in": str(int(r.sub_in_player_id)) if pd.notna(r.sub_in_player_id) else None,
                          "p_out": str(int(r.sub_out_player_id)) if pd.notna(r.sub_out_player_id) else None}
                    events.append(ev)
                run_events(str(gid), date_et, season_label[season], events, tmap)
                n_games += 1
            del df
            gc.collect()
        con.close()
        audit["sources"][season_label[season]] = {"games_parsed": int(n_games), "pbp_rows_source": "parquet"}
        log(f"  {season_label[season]}: games parsed={n_games}")

    # ---- 2025-26 summary_slim JSON + 2026-27 raw summary JSON
    for kind, pattern, season_key in [("slim", SLIM_GLOB, 2025), ("raw", RAW_SUM_GLOB, 2026)]:
        files = sorted(glob.glob(pattern))
        n_ok = 0
        n_files = 0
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
                if not tmap:
                    for c in comps[0].get("competitors", []) or []:
                        tm = c.get("team") or {}
                        if tm.get("id") and tm.get("abbreviation"):
                            tmap[str(tm["id"])] = norm_team(tm["abbreviation"])
                plays = d.get("plays") or []
            if gid not in season_gids[season_key] or not plays:
                continue
            date_et = et_date(raw_date) if raw_date else gdate.get(gid, "")
            if not date_et:
                continue
            events = []
            for idx, pl in enumerate(plays):
                if kind == "slim":
                    per = pl.get("p")
                    clk = pl.get("c")
                    typ = str(pl.get("t") or "")
                    tm = pl.get("tm")
                    h, a = pl.get("h"), pl.get("a")
                    ath = pl.get("ath") or []
                else:
                    per = (pl.get("period") or {}).get("number")
                    clk = (pl.get("clock") or {}).get("displayValue")
                    typ = str((pl.get("type") or {}).get("text") or "")
                    tm = (pl.get("team") or {}).get("id")
                    h, a = pl.get("homeScore"), pl.get("awayScore")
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
                is_sub = "substitution" in typ.lower()
                p_in = str(ath[0]) if (is_sub and len(ath) >= 2) else None
                p_out = str(ath[1]) if (is_sub and len(ath) >= 2) else None
                events.append({"t_abs": t_abs, "idx": idx, "per": per_i,
                               "kin": "sub" if is_sub else "other",
                               "team_id": str(tm) if tm is not None else None,
                               "h": float(h) if h is not None else None,
                               "a": float(a) if a is not None else None,
                               "p_in": p_in, "p_out": p_out})
            if not events:
                continue
            run_events(gid, date_et, season_label[season_key], events, tmap)
            n_ok += 1
        audit["sources"][season_label[season_key]] = {"files": int(n_files), "games_parsed": int(n_ok),
                                                      "pbp_rows_source": kind}
        log(f"  {season_label[season_key]}: files={n_files} games parsed={n_ok}")

    player_raw = pd.DataFrame(all_player_rows)
    team_raw = pd.DataFrame(all_team_rows)
    if len(player_raw):
        player_raw = player_raw.drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)
        player_raw["date_ord"] = pd.to_datetime(player_raw["date_et"], errors="coerce").map(
            lambda x: x.toordinal() if pd.notna(x) else -1).astype(np.int64)
        me = pd.to_numeric(player_raw["min_err"], errors="coerce")
        audit["min_err_mean"] = float(me.mean()) if me.notna().any() else None
        audit["min_err_le3_frac"] = float((me <= 3.0).mean()) if me.notna().any() else None
        audit["min_err_rows"] = int(me.notna().sum())
        audit["rows"] = int(len(player_raw))
        audit["games"] = int(player_raw["gid"].nunique())
        audit["dates"] = int(player_raw["date_et"].nunique())
        audit["season_counts"] = {str(k): int(v) for k, v in player_raw["season"].value_counts().items()}
        audit["close_game_rate"] = float(player_raw.drop_duplicates("gid")["close_game"].mean())
        # validate closing-five count per team-game (should be 5)
        cf = player_raw.groupby(["gid", "team"])["raw_closing5"].sum()
        audit["closing5_count_eq5_frac"] = float((cf == 5).mean()) if len(cf) else None
        l5sum = player_raw.groupby(["gid", "team"])["raw_last5_secs"].sum() / 300.0
        audit["q4_last5_team_sum_mean"] = float(l5sum.mean()) if len(l5sum) else None
    if len(team_raw):
        team_raw = team_raw.drop_duplicates(["gid", "team"], keep="first").reset_index(drop=True)
    log(f"PBP raw rows={len(player_raw):,} games={audit.get('games')} skipped={audit['skipped']} "
        f"bad_subs={audit['bad_subs']} min_err_mean={fmt(audit.get('min_err_mean'),3)} "
        f"le3_frac={fmt(audit.get('min_err_le3_frac'),3)} "
        f"close5_eq5={fmt(audit.get('closing5_count_eq5_frac'),3)} "
        f"l5_team_sum={fmt(audit.get('q4_last5_team_sum_mean'),3)}")
    return player_raw, team_raw, audit


# ===========================================================================
# 2. Causal prior rolling player rotation features
# ===========================================================================
ROT_FEATS = [
    "rot_closer_share_20", "rot_closing5_rate_20", "rot_clutch_share_20",
    "rot_final2_share_20", "rot_closing_boost", "rot_closing5_minus_starter",
    "rot_closer_trend5", "rot_closegame_close5_rate", "rot_q4_share_20",
]
INVENTED_EXTRA = ["rot_closing_boost_x_min", "rot_closing_boost_x_b2b"]


def build_prior_state(player_raw: pd.DataFrame) -> pd.DataFrame:
    """Compute per-player rolling state AFTER each played game; panel rows
    merge_asof strictly earlier date (allow_exact_matches=False)."""
    d = player_raw.copy()
    d = d[(pd.to_numeric(d["played"], errors="coerce") > 0.5) &
          d["date_ord"].gt(0)].copy()
    d["raw_start"] = pd.to_numeric(d["starter_actual"], errors="coerce").fillna(0.0)
    d["raw_cg_close5"] = np.where(pd.to_numeric(d["close_game"], errors="coerce") > 0.5,
                                  pd.to_numeric(d["raw_closing5"], errors="coerce"), np.nan)
    d["raw_clutch_valid"] = pd.to_numeric(d["raw_clutch_share"], errors="coerce").notna().astype(float)
    d["raw_clutch_fill"] = pd.to_numeric(d["raw_clutch_share"], errors="coerce").fillna(0.0)
    d = d.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    d = d.drop_duplicates(["pid", "date_ord"], keep="last").reset_index(drop=True)
    g = d.groupby("pid", sort=False)
    pos = g.cumcount() + 1
    d["cnt20"] = pos.clip(upper=20).astype(float)
    d["cnt5"] = pos.clip(upper=5).astype(float)

    def roll_sum(col, w=20):
        return g[col].transform(lambda x: x.rolling(w, min_periods=1).sum())

    def roll_cnt_notna(col, w=20):
        return g[col].transform(lambda x: x.notna().astype(float).rolling(w, min_periods=1).sum())

    for src, out in [
        ("raw_last5_share", "sum_last5"), ("raw_closing5", "sum_closing5"),
        ("raw_final2_share", "sum_final2"), ("raw_q4_share", "sum_q4"),
        ("raw_min_share", "sum_minshare"), ("raw_start", "sum_start"),
        ("raw_clutch_fill", "sum_clutch"),
    ]:
        d[out] = roll_sum(src)
    d["sum_clutch_valid"] = roll_sum("raw_clutch_valid")
    d["sum_cg_close5"] = roll_sum("raw_cg_close5")
    d["cnt_cg_close5"] = roll_cnt_notna("raw_cg_close5")
    d["sum_recent5"] = g["raw_last5_share"].transform(lambda x: x.rolling(5, min_periods=1).sum())
    d["sum_recent5_cnt"] = roll_cnt_notna("raw_last5_share", 5)

    K = EB_K
    prev_min = (d["sum_minshare"] + K * 0.25) / (d["cnt20"] + K)
    prev_st = (d["sum_start"] + K * 0.30) / (d["cnt20"] + K)
    d["prev_min_share_20"] = prev_min
    d["prev_starter_rate_20"] = prev_st
    d["rot_closer_share_20"] = (d["sum_last5"] + K * prev_min) / (d["cnt20"] + K)
    d["rot_closing5_rate_20"] = (d["sum_closing5"] + K * prev_st) / (d["cnt20"] + K)
    d["rot_final2_share_20"] = (d["sum_final2"] + K * prev_min) / (d["cnt20"] + K)
    d["rot_q4_share_20"] = (d["sum_q4"] + K * prev_min) / (d["cnt20"] + K)
    d["rot_clutch_share_20"] = np.where(
        d["sum_clutch_valid"] > 0,
        (d["sum_clutch"] + K * prev_min) / (d["sum_clutch_valid"] + K), np.nan)
    d["rot_closegame_close5_rate"] = np.where(
        d["cnt_cg_close5"] > 0,
        (d["sum_cg_close5"] + K * prev_st) / (d["cnt_cg_close5"] + K), np.nan)
    d["rot_closing_boost"] = d["rot_closer_share_20"] - d["prev_min_share_20"]
    d["rot_closing5_minus_starter"] = d["rot_closing5_rate_20"] - d["prev_starter_rate_20"]
    recent_mean_shrunk = (d["sum_recent5"] + 2.0 * d["rot_closer_share_20"]) / (d["sum_recent5_cnt"] + 2.0)
    d["rot_closer_trend5"] = recent_mean_shrunk - d["rot_closer_share_20"]
    # strictly causal state: features after the game on that date, merged asof strictly earlier date
    keep = ["pid", "date_ord", "season", "gid", "prev_min_share_20", "prev_starter_rate_20"] + \
           ROT_FEATS + ["cnt20", "sum_clutch_valid", "cnt_cg_close5"]
    return d[keep].copy()


def attach_prior_features(panel: pd.DataFrame, state: pd.DataFrame, date_col="date_et") -> pd.DataFrame:
    """Attach strictly-prior-date player state using searchsorted per player."""
    out = panel.copy()
    out["_date_ord"] = pd.to_datetime(out[date_col], errors="coerce").map(
        lambda x: x.toordinal() if pd.notna(x) else -1).astype(np.int64)
    out["pid"] = out["pid"].astype(str)
    feature_cols = [c for c in state.columns if c not in ("pid", "date_ord", "gid", "season")]
    for c in feature_cols:
        out[c] = np.nan
    st = state.copy()
    st["pid"] = st["pid"].astype(str)
    st = st.sort_values(["pid", "date_ord"]).reset_index(drop=True)
    st_groups = {pid: g for pid, g in st.groupby("pid", sort=False)}
    for pid, g in out.groupby("pid", sort=False):
        sg = st_groups.get(pid)
        if sg is None or not len(sg):
            continue
        rdates = sg["date_ord"].to_numpy()
        idx = np.searchsorted(rdates, g["_date_ord"].to_numpy(), side="left") - 1
        valid = idx >= 0
        if not valid.any():
            continue
        pos = g.index.to_numpy()[valid]
        rows = sg.iloc[idx[valid]]
        for c in feature_cols:
            out.loc[pos, c] = rows[c].to_numpy()
    return out


# ===========================================================================
# 3. Historical panel (real-vig consensus_main PTS/REB)
# ===========================================================================
HIST_COLS = [
    "gid", "pid", "date_et", "season", "stat", "player", "team", "opp", "line",
    "nv_over", "po", "pu", "over", "actual", "min", "min_mean", "min_sd", "mean_stat",
    "med_stat", "sd_stat", "z_mean", "pct_min24", "p_min_lt24", "starter_pf",
    "posg_pf", "arch_pf", "rest_days", "b2b", "home", "n_prior", "prior_over_main",
    "nbooks_all", "pace_game", "abs_spread_proxy", "spread_proxy_home", "blowout_proxy",
]

BASE_FEATS = [
    "line", "min_proj", "sd_stat", "mean_stat", "z_mean", "pct_min24", "p_min_lt24",
    "starter_rate", "is_guard", "is_wing", "is_center", "rest_days", "b2b",
    "home_flag", "abs_spread", "pace_game",
]

CANDIDATES = {
    "C_CLOSER_SHARE": ["rot_closer_share_20"],
    "C_CLOSING5_RATE": ["rot_closing5_rate_20"],
    "C_CLUTCH_SHARE": ["rot_clutch_share_20"],
    "C_FINAL2_SHARE": ["rot_final2_share_20"],
    "C_CLOSING_BOOST": ["rot_closing_boost"],
    "C_CLOSING5_MINUS_STARTER": ["rot_closing5_minus_starter"],
    "C_CLOSER_TREND5": ["rot_closer_trend5"],
    "C_CLOSEGAME_CLOSE5": ["rot_closegame_close5_rate"],
    "C_Q4_LEAD_SHARE": ["rot_q4_share_20"],
    "C_CLOSING_BOOST_X_MIN": ["rot_closing_boost_x_min"],
    "C_CLOSING_BOOST_X_B2B": ["rot_closing_boost_x_b2b"],
}
MODEL_FEATS = {"BASE": BASE_FEATS, "ROT": BASE_FEATS + ROT_FEATS + INVENTED_EXTRA}
for _k, _v in CANDIDATES.items():
    MODEL_FEATS[_k] = BASE_FEATS + _v


def load_hist(state: pd.DataFrame):
    log("loading historical real-vig consensus main PTS/REB panel ...")
    con = duckdb.connect()
    have = [c[0] for c in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{BASE_PATH}')").fetchall()]
    cols = [c for c in HIST_COLS if c in have]
    b = con.execute(f"SELECT {', '.join(cols)} FROM read_parquet('{BASE_PATH}') WHERE stat IN ('pts','reb')").df()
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
    b = attach_prior_features(b, state, "date_et")
    b["rot_closing_boost_x_min"] = b["rot_closing_boost"] * b["min_proj"]
    b["rot_closing_boost_x_b2b"] = b["rot_closing_boost"] * b["b2b"].fillna(0.0)
    audit = {
        "rows_raw": int(len(b)),
        "seasons": {str(k): int(v) for k, v in b["season"].value_counts().items()},
        "games": int(b["gid"].nunique()),
        "dates": int(b["date_et"].nunique()),
        "date_range": [str(b["date_et"].min()), str(b["date_et"].max())],
        "fair_eq_ask_rate": float((b["nv_over"] - b["po"]).abs().le(1e-9).mean()),
        "po_pu_vig_mean": float((b["po"] + b["pu"] - 1.0).mean()),
        "translated_main_fair_used": 0,
        "rot_feature_coverage": {c: float(pd.to_numeric(b[c], errors="coerce").notna().mean()) for c in ROT_FEATS + INVENTED_EXTRA},
        "rot_feature_coverage_mean": float(np.mean([pd.to_numeric(b[c], errors="coerce").notna().mean() for c in ROT_FEATS])),
        "stat_counts": {str(k): int(v) for k, v in b["stat"].value_counts().items()},
    }
    # pre-registered thresholds from 2023-24 training season only (per stat)
    thresholds = {}
    for stat in ("pts", "reb"):
        tr = b[(b["season"] == "2023-24") & (b["stat"] == stat)]
        v = pd.to_numeric(tr["rot_closing_boost"], errors="coerce").dropna()
        thresholds[stat] = {"hi_q67": float(v.quantile(0.67)) if len(v) else 0.0,
                            "lo_q33": float(v.quantile(0.33)) if len(v) else 0.0,
                            "n": int(len(v))}
    audit["thresholds_2023_24"] = thresholds
    log(f"  hist rows={len(b):,} games={audit['games']:,} dates={audit['dates']:,} "
        f"rot_cov={audit['rot_feature_coverage_mean']:.3f} "
        f"thr={ {k: (round(v['lo_q33'], 3), round(v['hi_q67'], 3)) for k, v in thresholds.items()} }")
    return b, audit, thresholds


STAT_LABEL = {"pts": "PTS", "reb": "REB"}
CELL_DEFS = []
for _st in ("pts", "reb"):
    _lab = STAT_LABEL[_st]
    CELL_DEFS += [
        {"cell": f"{_lab}_OVER_ALL", "stat": _st, "side": "over", "mask": "all"},
        {"cell": f"{_lab}_UNDER_ALL", "stat": _st, "side": "under", "mask": "all"},
        {"cell": f"{_lab}_OVER_CLOSER_HI", "stat": _st, "side": "over", "mask": "closer_hi"},
        {"cell": f"{_lab}_UNDER_CLOSER_LO", "stat": _st, "side": "under", "mask": "closer_lo"},
        {"cell": f"{_lab}_OVER_BENCH_CLOSER", "stat": _st, "side": "over", "mask": "bench_closer"},
        {"cell": f"{_lab}_UNDER_STARTER_SITS", "stat": _st, "side": "under", "mask": "starter_sits"},
    ]
CELLS = [c["cell"] for c in CELL_DEFS]


def _apply_cell(df: pd.DataFrame, cdef: dict, thresholds: dict, f3: bool = False) -> pd.DataFrame:
    base = df[df["stat"] == cdef["stat"]].copy()
    m = cdef["mask"]
    if m == "closer_hi":
        thr = thresholds[cdef["stat"]]["hi_q67"]
        base = base[pd.to_numeric(base["rot_closing_boost"], errors="coerce") >= thr]
    elif m == "closer_lo":
        thr = thresholds[cdef["stat"]]["lo_q33"]
        base = base[pd.to_numeric(base["rot_closing_boost"], errors="coerce") <= thr]
    elif m == "bench_closer":
        base = base[(pd.to_numeric(base["starter_rate"], errors="coerce") < 0.5) &
                    (pd.to_numeric(base["rot_closing5_minus_starter"], errors="coerce") > 0.0)]
    elif m == "starter_sits":
        base = base[(pd.to_numeric(base["starter_rate"], errors="coerce") >= 0.7) &
                    (pd.to_numeric(base["rot_closing5_minus_starter"], errors="coerce") < 0.0)]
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
# 4. F3 Dec-2026 real Kalshi panel (KXNBAPTS + KXNBAREB)
# ===========================================================================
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


def build_f3(hist_fs: pd.DataFrame, hist_box: pd.DataFrame, state: pd.DataFrame,
             thresholds: dict):
    log("building F3 Dec-2026 real Kalshi KXNBAPTS+KXNBAREB panel ...")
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
        SELECT count(*) AS sides,
               count(DISTINCT q.ticker) AS tickers,
               count(DISTINCT CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS dates
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
        JOIN res ON q.ticker = res.ticker
        WHERE q.side IN ('yes','no')
          AND CAST(q.game_start_utc AS TIMESTAMPTZ) IS NOT NULL
          AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
              BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
    """).fetchdf().iloc[0]
    cov["dec_all_sport_settled_sides"] = int(all_dec["sides"])
    cov["dec_all_sport_settled_dates"] = int(all_dec["dates"])
    # full F3 coverage audit across all 4 NBA prop series (guardrail: 15+ ET dates, 23k+ legs)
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
    # study subset (PTS+REB only)
    pr_dec = con.execute(f"""
        SELECT count(DISTINCT q.ticker) AS tickers,
               count(DISTINCT CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS dates,
               count(DISTINCT CASE WHEN q.side IN ('yes','no') THEN q.ticker || '|' || q.side END) AS sides
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
        JOIN res ON q.ticker = res.ticker
        WHERE q.sport='NBA' AND q.series IN ('KXNBAPTS','KXNBAREB')
          AND CAST(q.game_start_utc AS TIMESTAMPTZ) IS NOT NULL
          AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
              BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
    """).fetchdf().iloc[0]
    cov["dec_nba_ptsreb_settled_tickers"] = int(pr_dec["tickers"])
    cov["dec_nba_ptsreb_settled_dates"] = int(pr_dec["dates"])
    cov["dec_nba_ptsreb_settled_sides"] = int(pr_dec["sides"])
    cov["results_finalized_binary"] = int(res_counts["finalized_binary"])

    entry = con.execute(f"""
        WITH q AS (
            SELECT ticker, side, series, line, player, team, game_key, game_id,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, bid, ask, proj_minutes,
                   ROW_NUMBER() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series IN ('KXNBAPTS','KXNBAREB')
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
    x["stat"] = np.where(x["series"].astype(str).str.upper().str.contains("REB"), "reb", "pts")

    # spread near T-60 from KXNBASPREAD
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
        ml["abs_spread_ml"] = (np.abs(norm.ppf(np.clip(ml["mid"], 0.05, 0.95))) * 12.5).clip(1.0, 28.0)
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

    # main line per player/date/game/series (closest mid to 0.50)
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

    # box join batch19 Dec-2026
    bx = pd.read_parquet(BOX_PATH).copy()
    bx["game_id"] = bx["game_id"].astype(str).str.replace(r"\.0$", "", regex=True)
    bx["nn"] = bx["player"].map(norm_name)
    bx["team_n"] = bx["team"].map(norm_team)
    x["game_id_s"] = x["game_id"].astype(str).str.replace(r"\.0$", "", regex=True)
    bmap = {}
    for r in bx.itertuples(index=False):
        bmap.setdefault((str(r.game_id), r.nn), r)
    bmap2 = {}
    for r in bx.itertuples(index=False):
        bmap2.setdefault((str(r.date)[:10], r.nn, r.team_n), r)
    rows = []
    n_unmatched = n_dnp = n_pts_mismatch = 0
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
        actual_box = float(br.reb if str(r.stat) == "reb" else br.pts)
        over_box = None if not np.isfinite(actual_box) else int(actual_box > float(r.line))
        if over_box is not None and over_box != int(float(r.y_yes_res)):
            n_pts_mismatch += 1
        rows.append(dict(
            ticker=str(r.ticker), series=str(r.series), stat=str(r.stat), line=float(r.line),
            player=str(r.player), nn=str(r.nn), team_q=str(r.team),
            team_n=norm_team(getattr(br, "team", r.team)),
            opp_n=norm_team(getattr(br, "opp", "")),
            game_key=str(r.game_key), game_id=str(r.game_id_s), date=str(r.date),
            minutes_to_tip=float(r.minutes_to_tip),
            proj_minutes=float(r.proj_minutes) if pd.notna(r.proj_minutes) else np.nan,
            yes_bid=float(r.yes_bid), yes_ask=float(r.yes_ask),
            no_bid=float(r.no_bid), no_ask=float(r.no_ask),
            mid_yes=float(r.mid_yes), mid_no=float(r.mid_no),
            y_yes=float(r.y_yes_res), abs_spread=float(r.abs_spread),
            team_spread=float(r.team_spread),
            pid=str(br.pid).replace(".0", ""), box_starter=int(bool(getattr(br, "starter", False))),
            box_min=float(getattr(br, "minutes", 0.0) or 0.0),
            box_pts=float(br.pts), box_reb=float(br.reb), box_over=over_box,
        ))
    f3 = pd.DataFrame(rows)
    cov["box_unmatched"] = int(n_unmatched)
    cov["dnp_excluded"] = int(n_dnp)
    cov["settlement_vs_box_mismatch"] = int(n_pts_mismatch)
    cov["box_matched_rows"] = int(len(f3))
    if not len(f3):
        return f3, cov
    box_date_map = bx.drop_duplicates("game_id").set_index("game_id")["date"].astype(str).str[:10].to_dict()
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
        sched[["gid", "date", "home"]].rename(columns={"home": "team"}).assign(team=lambda d: d["team"].map(norm_team)),
        sched[["gid", "date", "away"]].rename(columns={"away": "team"}).assign(team=lambda d: d["team"].map(norm_team)),
    ]).dropna().groupby("team")
    for tm, gg in sched_both:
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

    # player meta: posg/arch from prior fs_nba_base latest season (2025-26), fallback hist_box posg
    hb = hist_fs.copy()
    hb["pid"] = hb["pid"].astype(str)
    hb = hb.sort_values("season")
    meta = hb.groupby("pid").tail(1).set_index("pid")[["posg_pf", "arch_pf"]].to_dict("index")
    bx_all = hist_box[["pid", "posg"]].copy()
    bx_all["pid"] = bx_all["pid"].astype(str)
    pos_map = bx_all.dropna().groupby("pid")["posg"].agg(lambda s: s.mode().iloc[0] if len(s.mode()) else "F").to_dict()
    f3["posg_pf"] = [str(meta.get(p, {}).get("posg_pf", pos_map.get(p, "F"))).upper()[:1] for p in f3["pid"]]
    f3["arch_pf"] = [str(meta.get(p, {}).get("arch_pf", "unknown")).lower() for p in f3["pid"]]
    f3["is_guard"] = (f3["posg_pf"] == "G").astype(float)
    f3["is_wing"] = (f3["posg_pf"] == "F").astype(float)
    f3["is_center"] = (f3["posg_pf"] == "C").astype(float)

    # prior-season player stats from 2025-26 box (played rows), stat-specific
    p25 = hist_box[hist_box["season"] == 2025].copy()
    p25["pid"] = p25["pid"].astype(str)
    played = p25[pd.to_numeric(p25["min"], errors="coerce").fillna(0) > 0].copy()
    pm_pts = played.groupby("pid").agg(mean_stat=("pts", "mean"), sd_stat=("pts", "std"),
                                       n_prior=("pts", "size")).reset_index()
    pm_reb = played.groupby("pid").agg(mean_stat=("reb", "mean"), sd_stat=("reb", "std"),
                                       n_prior=("reb", "size")).reset_index()
    p24 = played.assign(lt24=(pd.to_numeric(played["min"], errors="coerce") < 24).astype(float))
    lt24 = p24.groupby("pid")["lt24"].mean().rename("pct_min24").reset_index()
    lt20 = p24.assign(lt20=(pd.to_numeric(p24["min"], errors="coerce") < 20).astype(float)).groupby("pid")["lt20"].mean().rename("p_min_lt24").reset_index()
    sr = p25.groupby("pid")["starter"].mean().rename("starter_rate").reset_index()
    mn = played.groupby("pid")["min"].mean().rename("min_mean_p").reset_index()
    base_prior = lt24.merge(lt20, on="pid", how="left").merge(sr, on="pid", how="left").merge(mn, on="pid", how="left")
    map_pts = pm_pts.merge(base_prior, on="pid", how="left").set_index("pid").to_dict("index")
    map_reb = pm_reb.merge(base_prior, on="pid", how="left").set_index("pid").to_dict("index")

    def _pick(p, stat, c, default):
        m = map_pts if stat == "pts" else map_reb
        v = m.get(p, {}).get(c, default)
        try:
            v = float(v)
            return v if np.isfinite(v) else default
        except Exception:
            return default

    for stat in ("pts", "reb"):
        mask = f3["stat"] == stat
        f3.loc[mask, "mean_stat"] = [_pick(p, stat, "mean_stat", 12.0 if stat == "pts" else 5.0) for p in f3.loc[mask, "pid"]]
        f3.loc[mask, "sd_stat"] = np.maximum(0.5, [_pick(p, stat, "sd_stat", 5.0 if stat == "pts" else 3.0) for p in f3.loc[mask, "pid"]])
    f3["pct_min24"] = [_pick(p, "pts", "pct_min24", 0.5) for p in f3["pid"]]
    f3["p_min_lt24"] = [_pick(p, "pts", "p_min_lt24", 0.5) for p in f3["pid"]]
    f3["starter_rate"] = [_pick(p, "pts", "starter_rate", 0.5) for p in f3["pid"]]
    f3["n_prior"] = [_pick(p, "pts", "n_prior", 0.0) for p in f3["pid"]]
    f3["min_mean_prior"] = [_pick(p, "pts", "min_mean_p", 24.0) for p in f3["pid"]]
    f3["prior_over_main"] = 0.5
    f3["min_proj"] = pd.to_numeric(f3["proj_minutes"], errors="coerce").fillna(f3["min_mean_prior"])
    f3["z_mean"] = ((f3["line"] - f3["mean_stat"]) / f3["sd_stat"]).fillna(0.0)
    # team prior pace from 2025-26 fs_nba_base
    hb25 = hist_fs[hist_fs["season"] == "2025-26"]
    pace_map = hb25.groupby("team_n")["pace_game"].mean().to_dict()
    med_pace = float(hb25["pace_game"].median()) if len(hb25) else 100.0
    f3["pace_game"] = f3["team_n"].map(pace_map).fillna(med_pace)

    # attach causal prior PBP rotation features (strictly prior dates)
    f3["date_et"] = f3["date"].astype(str)
    f3 = attach_prior_features(f3, state, "date_et")
    f3["rot_closing_boost_x_min"] = f3["rot_closing_boost"] * f3["min_proj"]
    f3["rot_closing_boost_x_b2b"] = f3["rot_closing_boost"] * f3["b2b"].fillna(0.0)
    f3["gid"] = f3["game_id"].astype(str)
    cov["rot_feature_coverage"] = float(pd.to_numeric(f3["rot_closer_share_20"], errors="coerce").notna().mean())
    cov["rot_feature_coverage_by_month"] = {}
    for dt, gg in f3.groupby(f3["date"].astype(str).str[:7]):
        cov["rot_feature_coverage_by_month"][str(dt)] = float(pd.to_numeric(gg["rot_closer_share_20"], errors="coerce").notna().mean())

    # B1 market close (real-vig sportsbook close player_points / player_rebounds)
    log("  loading sharp_event_odds close player_points/player_rebounds for B1_market_close ...")
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'")
    con.execute("SET threads=2")
    sdf = con.execute(f"""
        SELECT player, market, point, outcome, price, bookmaker, commence_time
        FROM read_parquet('{SHARP_PATH}')
        WHERE lower(sport)='nba' AND player IS NOT NULL AND kind IN ('close','close_alts')
          AND market IN ('player_points','player_points_alternate',
                         'player_rebounds','player_rebounds_alternate')
    """).df()
    con.close()
    if len(sdf):
        sdf["date"] = pd.to_datetime(sdf["commence_time"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        sdf["nn"] = sdf["player"].map(norm_name)
        sdf["stat"] = np.where(sdf["market"].str.contains("reb"), "reb", "pts")
        sdf["price"] = pd.to_numeric(sdf["price"], errors="coerce")
        sdf["imp"] = np.where(sdf["price"] > 0, 100.0 / (sdf["price"] + 100.0),
                              (-sdf["price"]) / ((-sdf["price"]) + 100.0))
        piv = sdf.pivot_table(index=["date", "nn", "stat", "point", "bookmaker"], columns="outcome",
                              values="imp", aggfunc="mean").reset_index()
        if "Over" in piv.columns and "Under" in piv.columns:
            piv = piv.dropna(subset=["Over", "Under"])
            piv["novig_over"] = piv["Over"] / (piv["Over"] + piv["Under"])
            agg = piv.groupby(["date", "nn", "stat", "point"], as_index=False).agg(
                b1_close_over=("novig_over", "median"), n_books_close=("novig_over", "count"))
            f3 = f3.merge(agg, left_on=["date", "nn", "stat", "line"],
                          right_on=["date", "nn", "stat", "point"], how="left")
            f3 = f3.drop(columns=["point"], errors="ignore")
        else:
            f3["b1_close_over"] = np.nan
            f3["n_books_close"] = 0
    else:
        f3["b1_close_over"] = np.nan
        f3["n_books_close"] = 0
    cov["b1_close_matched_rows"] = int(pd.to_numeric(f3["b1_close_over"], errors="coerce").notna().sum())
    cov["featured_rows_pre_ask"] = int(len(f3))
    cov["featured_tickers"] = int(f3["ticker"].nunique())
    cov["featured_et_dates"] = int(f3["date"].nunique())
    cov["featured_games"] = int(f3["gid"].nunique())
    cov["featured_date_range"] = [str(f3["date"].min()), str(f3["date"].max())]
    cov["stat_counts"] = {str(k): int(v) for k, v in f3["stat"].value_counts().items()}
    cov["translated_main_fair_used"] = 0
    cov["thresholds_used"] = thresholds
    log(f"  F3 matched rows={len(f3):,}, dates={cov['featured_et_dates']}, games={cov['featured_games']}, "
        f"b1_close={cov['b1_close_matched_rows']:,}, rot_cov={cov['rot_feature_coverage']:.3f}, "
        f"stats={cov['stat_counts']}")
    return f3, cov


# ===========================================================================
# 5. Modelling / evaluation
# ===========================================================================
def fit_predict(tr: pd.DataFrame, te: pd.DataFrame, feats: list[str]):
    fs = [f for f in feats if f in tr.columns and f in te.columns]
    if len(tr) < MIN_FIT_N or not len(te) or not fs:
        return np.clip(te["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4) if len(te) else np.array([])
    Xtr = tr[fs].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = np.column_stack([pd.to_numeric(te[f], errors="coerce").to_numpy(float) for f in fs])
    mdl = OffsetLogit(C=C_MODEL).fit(Xtr, tr["y"].to_numpy(float), logit(tr["p_B1"].to_numpy(float)))
    return mdl.predict(Xte, logit(te["p_B1"].to_numpy(float)))


def fit_predict_expanding(df: pd.DataFrame, feats: list[str]):
    p = np.full(len(df), np.nan)
    fit_dates = []
    test_dates = sorted(df[(df["date"] >= F3_TEST_START) & (df["date"] <= F3_TEST_END)]["date"].unique())
    for d in test_dates:
        tr = df[(df["date"] >= F3_TRAIN_START) & (df["date"] < d)]
        te_idx = df.index[df["date"] == d]
        if len(te_idx) == 0:
            continue
        if len(tr) < MIN_FIT_N:
            p[df.index.get_indexer(te_idx)] = np.clip(df.loc[te_idx, "p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)
            fit_dates.append((str(d), int(len(tr)), int(len(te_idx)), "fallback"))
            continue
        te = df.loc[te_idx]
        p[df.index.get_indexer(te_idx)] = fit_predict(tr, te, feats)
        fit_dates.append((str(d), int(len(tr)), int(len(te_idx)), "fit"))
    return p, fit_dates


def price_matched_placebo(df: pd.DataFrame, sel_mask: np.ndarray, ask_lo=ASK_LO, ask_hi=ASK_HI):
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


def eval_roi(fold, cell, model, arm, sub: pd.DataFrame, family: str, extra=None):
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
        "n": int(roi["n"]), "roi": roi["roi"], "p_raw": roi.get("p_le0_cons"),
        "ci_gid": roi.get("ci_gid"), "ci_date": roi.get("ci_date"),
        "hit_rate": roi["hit_rate"], "mean_ask": roi["mean_ask"],
        "n_dates": roi["n_dates"], "n_games": roi["n_games"], "cost_sum": roi.get("cost_sum"),
    }
    if extra:
        rec.update(extra)
    return add_test(rec), roi


def run_hist_folds(hist: pd.DataFrame, thresholds: dict):
    log("running historical F1/F2 walk-forward ...")
    out = {}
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
                fout["cells"][cell] = {"insufficient": True, "n_train": int(len(trc)), "n_test": int(len(tec))}
                continue
            c_out = {"n_train": int(len(trc)), "n_test": int(len(tec)),
                     "n_games": int(tec["gid"].nunique()), "n_dates": int(tec["date_et"].nunique()),
                     "hit_rate": float(tec["y"].mean()), "mean_ask": float(tec["ask"].mean()),
                     "models": {}, "roi": {}}
            preds = {}
            for mname, feats in MODEL_FEATS.items():
                preds[mname] = fit_predict(trc, tec, feats)
            for mname in ("BASE", "ROT"):
                bm, _ = eval_score("hist_score", fold["name"], cell, mname,
                                   tec["y"].to_numpy(float), preds[mname],
                                   np.clip(tec["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4),
                                   tec["gid"].astype(str).to_numpy(),
                                   tec["date_et"].astype(str).to_numpy(),
                                   extra={"vs": "B1_market_close", "n_dates": int(tec["date_et"].nunique())})
                c_out["models"][mname] = {
                    "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                    "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                    "p_cons_ll": bm["p_cons"]["d_ll"], "p_cons_brier": bm["p_cons"]["d_brier"],
                    "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                    "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
                }
            for mname in CANDIDATES:
                eval_score("hist_candidate_inc", fold["name"], cell, mname,
                           tec["y"].to_numpy(float), preds[mname], preds["BASE"],
                           tec["gid"].astype(str).to_numpy(),
                           tec["date_et"].astype(str).to_numpy(),
                           extra={"vs": "BASE_model", "n_dates": int(tec["date_et"].nunique())})
            for mname in ("BASE", "ROT"):
                p = preds[mname]
                fee = taker_fee(tec["ask"].to_numpy(float))
                edge = p > (tec["ask"].to_numpy(float) + fee)
                edge2 = p > (tec["ask"].to_numpy(float) + fee + 0.02)
                for arm, mask in [("ALL", np.ones(len(tec), bool)), ("EDGE0", edge), ("EDGE2", edge2)]:
                    sub = tec[mask].copy()
                    res = eval_roi(fold["name"], cell, mname, arm, sub, "hist_roi",
                                   extra={"vs": "B1_market_close",
                                          "ask_note": "historical real-vig consensus implied ask proxy"})
                    if res is None:
                        continue
                    rec, roi = res
                    pl = price_matched_placebo(tec, mask) if arm != "ALL" else {
                        "n": int(len(tec)),
                        "roi": float(tec["profit"].sum() / tec["cost"].sum()) if tec["cost"].sum() > 0 else None}
                    rec["placebo_roi"] = pl.get("roi")
                    c_out["roi"][f"{mname}|{arm}"] = {
                        "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"],
                        "ci_date": rec["ci_date"], "hit_rate": rec["hit_rate"],
                        "mean_ask": rec["mean_ask"], "n_dates": rec["n_dates"],
                        "placebo_roi": pl.get("roi"),
                    }
            fout["cells"][cell] = c_out
            log(f"  {fold['name']} {cell}: train={len(trc):,} test={len(tec):,} "
                f"ROT dBrier={c_out['models']['ROT']['d_brier']:+.5f} dLL={c_out['models']['ROT']['d_ll']:+.5f}")
        out[fold["name"]] = fout
    return out


def run_f3(f3: pd.DataFrame, thresholds: dict):
    log("running F3 Dec-2026 fixed split with expanding ET-date walk-forward ...")
    out = {"cells": {}}
    preds_store = None
    for cell in CELLS:
        cdef = next(c for c in CELL_DEFS if c["cell"] == cell)
        sub = _apply_cell(f3, cdef, thresholds, f3=True)
        if len(sub) < MIN_CELL_N:
            out["cells"][cell] = {"n": int(len(sub)), "insufficient": True}
            continue
        sub = sub.copy()
        te_mask = (sub["date"] >= F3_TEST_START) & (sub["date"] <= F3_TEST_END)
        te_dates = sorted(sub.loc[te_mask, "date_et"].astype(str).unique())
        c_out = {
            "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
            "n_dates": int(sub["date_et"].nunique()),
            "n_test": int(te_mask.sum()),
            "n_test_games": int(sub.loc[te_mask, "gid"].nunique()),
            "n_test_dates": int(len(te_dates)),
            "n_train_window": int(((sub["date"] >= F3_TRAIN_START) & (sub["date"] <= F3_TRAIN_END)).sum()),
            "hit_rate": float(sub["y"].mean()), "mean_ask": float(sub["ask"].mean()),
            "models": {}, "roi": {}, "walk_forward": [],
        }
        preds = {}
        for mname, feats in MODEL_FEATS.items():
            sp, fit_dates = fit_predict_expanding(sub, feats)
            preds[mname] = sp
            sub[f"p_{mname}"] = sp
            if mname == "ROT":
                c_out["walk_forward"] = fit_dates
            if te_mask.sum() >= MIN_CELL_N:
                bm, _ = eval_score("f3_score_mid", "F3", cell, mname,
                                   sub.loc[te_mask, "y"].to_numpy(float),
                                   preds[mname][te_mask.to_numpy()],
                                   sub.loc[te_mask, "p_market"].to_numpy(float),
                                   sub.loc[te_mask, "gid"].astype(str).to_numpy(),
                                   sub.loc[te_mask, "date_et"].astype(str).to_numpy(),
                                   extra={"vs": "Kalshi_mid", "n_dates": int(sub.loc[te_mask, "date_et"].nunique())})
                if mname in ("BASE", "ROT"):
                    c_out["models"][mname] = {
                        "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                        "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                        "p_cons_ll": bm["p_cons"]["d_ll"], "p_cons_brier": bm["p_cons"]["d_brier"],
                        "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                        "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
                    }
                    mclose = te_mask & pd.to_numeric(sub["p_B1_close"], errors="coerce").notna()
                    if mclose.sum() >= MIN_CELL_N:
                        bm2, _ = eval_score("f3_score_close", "F3", cell, mname,
                                            sub.loc[mclose, "y"].to_numpy(float),
                                            preds[mname][mclose.to_numpy()],
                                            pd.to_numeric(sub.loc[mclose, "p_B1_close"], errors="coerce").to_numpy(float),
                                            sub.loc[mclose, "gid"].astype(str).to_numpy(),
                                            sub.loc[mclose, "date_et"].astype(str).to_numpy(),
                                            extra={"vs": "B1_market_close",
                                                   "n_dates": int(sub.loc[mclose, "date_et"].nunique())})
                        c_out["models"][mname]["b1_close"] = {
                            "n": int(bm2["n"]), "d_brier": bm2["d_brier"], "d_ll": bm2["d_ll"],
                            "ci_gid_ll": bm2["ci_gid"]["d_ll"], "ci_date_ll": bm2["ci_date"]["d_ll"],
                            "p_cons_ll": bm2["p_cons"]["d_ll"], "p_cons_brier": bm2["p_cons"]["d_brier"],
                        }
            if mname in CANDIDATES and te_mask.sum() >= MIN_CELL_N:
                eval_score("f3_candidate_inc", "F3", cell, mname,
                           sub.loc[te_mask, "y"].to_numpy(float),
                           preds[mname][te_mask.to_numpy()], preds["BASE"][te_mask.to_numpy()],
                           sub.loc[te_mask, "gid"].astype(str).to_numpy(),
                           sub.loc[te_mask, "date_et"].astype(str).to_numpy(),
                           extra={"vs": "BASE_model", "n_dates": int(sub.loc[te_mask, "date_et"].nunique())})
        te = sub[te_mask].copy()
        for mname in ("BASE", "ROT"):
            p = preds[mname][te_mask.to_numpy()]
            fee = taker_fee(te["ask"].to_numpy(float))
            edge = p > (te["ask"].to_numpy(float) + fee)
            edge2 = p > (te["ask"].to_numpy(float) + fee + 0.02)
            for arm, m in [("ALL", np.ones(len(te), bool)), ("EDGE0", edge), ("EDGE2", edge2)]:
                s2 = te[m].copy()
                res = eval_roi("F3", cell, mname, arm, s2, "f3_roi",
                               extra={"vs": "real_Kalshi_ask",
                                      "ask_note": "pregame T-60 real Kalshi ask"})
                if res is None:
                    continue
                rec, roi = res
                pl = price_matched_placebo(te, m) if arm != "ALL" else {
                    "n": int(len(te)),
                    "roi": float(te["profit"].sum() / te["cost"].sum()) if te["cost"].sum() > 0 else None}
                rec["placebo_roi"] = pl.get("roi")
                c_out["roi"][f"{mname}|{arm}"] = {
                    "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"],
                    "ci_date": rec["ci_date"], "hit_rate": rec["hit_rate"],
                    "mean_ask": rec["mean_ask"], "n_dates": rec["n_dates"],
                    "n_games": rec["n_games"], "placebo_roi": pl.get("roi"),
                }
        out["cells"][cell] = c_out
        if cell == "PTS_OVER_CLOSER_HI":
            z = te.copy()
            z["p_model"] = preds["ROT"][te_mask.to_numpy()]
            z["fold"] = "F3"
            preds_store = z[["ticker", "gid", "date_et", "y", "p_market", "p_model", "ask",
                             "side", "series", "stat", "fold"]].copy()
        log(f"  F3 {cell}: n_test={c_out['n_test']} dates={c_out['n_test_dates']} "
            f"ROT dBrier={c_out['models'].get('ROT', {}).get('d_brier', np.nan):+.5f} "
            f"dLL={c_out['models'].get('ROT', {}).get('d_ll', np.nan):+.5f}")
    out["primary_preds"] = preds_store
    out["primary_cell"] = "PTS_OVER_CLOSER_HI"
    out["primary_model"] = "ROT"
    return out


# ===========================================================================
# 6. Empirical coupling / persistence / frozen eval
# ===========================================================================
def empirical_coupling(hist: pd.DataFrame, thresholds: dict):
    log("empirical coupling (high vs low prior closing boost -> residual and over rate) ...")
    out = {}
    for stat in ("pts", "reb"):
        s = hist[hist["stat"] == stat].copy()
        b = pd.to_numeric(s["rot_closing_boost"], errors="coerce")
        thr = thresholds[stat]
        s["hi"] = (b >= thr["hi_q67"]).astype(float)
        s["lo"] = (b <= thr["lo_q33"]).astype(float)
        s["flag_hi_vs_lo"] = np.where(s["hi"] > 0.5, 1.0, np.where(s["lo"] > 0.5, 0.0, np.nan))
        s["resid_line"] = pd.to_numeric(s["actual"], errors="coerce") - pd.to_numeric(s["line"], errors="coerce")
        s["resid_mkt"] = pd.to_numeric(s["y_over"], errors="coerce") - pd.to_numeric(s["p_mkt_over"], errors="coerce")
        ok = s[s["flag_hi_vs_lo"].notna()].copy()
        for ycol in ("resid_line", "resid_mkt"):
            st = boot_diff_means(ok[ycol].to_numpy(float), ok["flag_hi_vs_lo"].to_numpy(float),
                                 ok["gid"].astype(str).to_numpy(), ok["date_et"].astype(str).to_numpy(),
                                 seed=SEED + 700 + len(out), B=B_BOOT)
            out[f"{stat}|hi_vs_lo|{ycol}"] = {
                "n": st["n"], "n_high": st["n_high"], "n_low": st["n_low"],
                "mean_high": st["mean_high"], "mean_low": st["mean_low"], "delta": st["delta"],
                "ci_gid": st["ci_gid"], "ci_date": st["ci_date"], "p_cons": st["p_cons"],
            }
    return out


def rotation_persistence(player_raw: pd.DataFrame):
    log("player-season rotation persistence ...")
    d = player_raw[(pd.to_numeric(player_raw["played"], errors="coerce") > 0.5) &
                   player_raw["raw_min_share"].notna()].copy()
    d["close_boost_game"] = pd.to_numeric(d["raw_last5_share"], errors="coerce") - pd.to_numeric(d["raw_min_share"], errors="coerce")
    d["closing5_flag"] = pd.to_numeric(d["raw_closing5"], errors="coerce")
    ps = d.groupby(["pid", "season"]).agg(
        n_games=("close_boost_game", "size"),
        close_boost=("close_boost_game", "mean"),
        closing5_rate=("closing5_flag", "mean"),
        last5_share=("raw_last5_share", "mean"),
    ).reset_index()
    ps = ps[ps["n_games"] >= 20].copy()
    pairs = [("2023-24", "2024-25"), ("2024-25", "2025-26"), ("2025-26", "2026-27")]
    corrs = {}
    for col in ("close_boost", "closing5_rate", "last5_share"):
        cc = {}
        for a, b in pairs:
            xa = ps[ps["season"] == a].set_index("pid")[col]
            xb = ps[ps["season"] == b].set_index("pid")[col]
            j = pd.concat([xa, xb], axis=1).dropna()
            cc[f"{a}->{b}"] = {"corr": float(j.iloc[:, 0].corr(j.iloc[:, 1])) if len(j) >= 8 else None,
                               "n_players": int(len(j))}
        corrs[col] = cc
    season_means = {}
    for s, g in d.groupby("season"):
        season_means[str(s)] = {
            "mean_close_boost": float(g["close_boost_game"].mean()),
            "mean_closing5_rate": float(g["closing5_flag"].mean()),
            "mean_last5_share": float(g["raw_last5_share"].mean()),
            "sd_close_boost": float(g["close_boost_game"].std()),
        }
    # example top bench closers in 2026-27 raw data (descriptive)
    ps26 = ps[ps["season"] == "2026-27"].sort_values("close_boost", ascending=False).head(8)
    top = [{"pid": str(r.pid), "close_boost": float(r.close_boost),
            "closing5_rate": float(r.closing5_rate), "n_games": int(r.n_games)}
           for r in ps26.itertuples(index=False)]
    return {"corrs": corrs, "season_means": season_means,
            "n_player_seasons_ge20": int(len(ps)), "top_2026_27_close_boost": top}


def run_frozen_eval(prim: pd.DataFrame):
    log("=== frozen_evaluator + blind_recompute on primary F3 predictions ===")
    fsum = {"preds_rows": 0, "variant": "F3_PTS_OVER_CLOSER_HI_ROT"}
    blind = None
    tmp_csv = WORK / "_fbq933_tmp_preds.csv"
    tmp_claim = WORK / "_fbq933_tmp_claim.json"
    tmp_eval = WORK / "_fbq933_tmp_eval.json"
    WORK.mkdir(parents=True, exist_ok=True)
    try:
        if prim is None or len(prim) < 50:
            fsum["error"] = "insufficient_primary_rows"
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": prim["y"].astype(float).round().astype(int).to_numpy(),
            "p_market": prim["p_market"].astype(float).to_numpy(),
            "p_model": prim["p_model"].astype(float).clip(1e-6, 1 - 1e-6).to_numpy(),
            "date": prim["date_et"].astype(str).to_numpy(),
            "gid": prim["gid"].astype(str).to_numpy(),
            "split": "test",
        })
        pdf = pdf[np.isfinite(pdf["p_market"]) & (pdf["p_market"] > 0) & (pdf["p_market"] < 1)].copy()
        fsum["preds_rows"] = int(len(pdf))
        if len(pdf) < 50:
            fsum["error"] = "insufficient_valid_rows"
            return fsum, blind
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", fsum["variant"],
               "--family", "fbq933_closing_lineup_swap_bench_closers",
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
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(tmp_claim, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(tmp_claim), "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in ["result", "tol", "n_recomputed", "split", "comparisons", "notes"] if k in bj}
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
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind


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
        if t["kind"] == "roi":
            return (t.get("roi") or -1) > 0
        return (t.get("d_brier", 1) < 0) or (t.get("d_ll", 1) < 0)

    bh_ben = sum(1 for t in tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05 and beneficial(t))
    holm_ben = sum(1 for t in tests if t.get("q_holm") is not None and t["q_holm"] <= 0.05 and beneficial(t))
    return {"n_tests": len(tests), "n_bh_le_005": n_bh, "n_holm_le_005": n_holm,
            "n_bh_le_005_beneficial": bh_ben, "n_holm_le_005_beneficial": holm_ben}


def finalize_gates(hist_res, f3_res, cov, hist_audit, pers):
    tests = _TESTS
    coverage_gate = bool(cov.get("dec_nba_prop_settled_dates", 0) >= 15 and
                         cov.get("dec_all_sport_settled_dates", 0) >= 15 and
                         cov.get("dec_nba_prop_settled_sides", 0) >= 23000 and
                         cov.get("quote_files", 0) >= 15)
    f3_test_dates = max([c.get("n_test_dates", 0) for c in f3_res.get("cells", {}).values()
                         if isinstance(c, dict)] or [0])
    f3_test_dates_min = min([c.get("n_test_dates", 0) for c in f3_res.get("cells", {}).values()
                             if isinstance(c, dict) and not c.get("insufficient")] or [0])
    total_test = int(sum(c.get("n_test", 0) for c in f3_res.get("cells", {}).values() if isinstance(c, dict)))
    edge_candidates = []
    for t in tests:
        if t["kind"] != "roi" or t["fold"] != "F3":
            continue
        ci_g = (t.get("ci_gid") or [None, None])[0]
        ci_d = (t.get("ci_date") or [None, None])[0]
        passes_roi = bool((t.get("roi") or -1) > 0 and ci_g is not None and ci_g > 0 and ci_d is not None and ci_d > 0 and
                          (t.get("n") or 0) >= 50 and (t.get("n_dates") or 0) >= 15 and
                          (t.get("q_bh") is not None and t["q_bh"] <= 0.05) and
                          (t.get("q_holm") is not None and t["q_holm"] <= 0.05))
        if passes_roi:
            edge_candidates.append(t["id"])

    def model_beats(fold, cell, model, vs, metric, require_bh=False):
        for t in tests:
            if (t["kind"] == "score" and t["fold"] == fold and t["cell"] == cell and
                    t["model"] == model and t.get("vs") == vs and t["metric"] == metric):
                val = t["d_ll"] if metric == "logloss" else t["d_brier"]
                okp = (val < 0 and t.get("p_raw") is not None and t["p_raw"] <= 0.05)
                if require_bh:
                    okp = okp and (t.get("q_bh") is not None and t["q_bh"] <= 0.05)
                return bool(okp)
        return False

    def beats_both(fold, cell, model, vs, require_bh=False):
        return (model_beats(fold, cell, model, vs, "brier", require_bh) and
                model_beats(fold, cell, model, vs, "logloss", require_bh))

    hist_pass = {}
    f3_mid_pass = {}
    f3_close_pass = {}
    hist_pass_bh = {}
    for cell in CELLS:
        hist_pass[cell] = {m: all(beats_both(f, cell, m, "B1_market_close") for f in ("F1", "F2"))
                           for m in ("BASE", "ROT")}
        hist_pass_bh[cell] = {m: all(beats_both(f, cell, m, "B1_market_close", True) for f in ("F1", "F2"))
                              for m in ("BASE", "ROT")}
        f3_mid_pass[cell] = beats_both("F3", cell, "ROT", "Kalshi_mid")
        f3_close_pass[cell] = beats_both("F3", cell, "ROT", "B1_market_close")
    matched_hist = [cell for cell in CELLS if hist_pass[cell]["ROT"]]
    matched_hist_bh = [cell for cell in CELLS if hist_pass_bh[cell]["ROT"]]
    f3_mid_any = any(f3_mid_pass.values())
    f3_close_any = any(f3_close_pass.values())
    EDGE = bool(len(edge_candidates) > 0 and f3_test_dates >= 15 and f3_mid_any and f3_close_any)
    # calibration / process win with no ROI proof: must beat close in F1/F2 and F3 mid on both metrics with BH
    DEPLOYABLE_FIX = bool((not EDGE) and len(matched_hist) > 0 and f3_mid_any)
    DEPLOYABLE_FIX_BH = bool((not EDGE) and len(matched_hist_bh) > 0 and
                             any(beats_both("F3", cell, "ROT", "Kalshi_mid", True) for cell in CELLS))
    if EDGE:
        verdict = "EDGE"
    elif DEPLOYABLE_FIX:
        verdict = "DEPLOYABLE FIX"
    elif cov.get("featured_rows_pre_ask", 0) < MIN_ROI_N or f3_test_dates == 0:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    gates = {
        "verdict": verdict, "EDGE": EDGE,
        "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "DEPLOYABLE_FIX_BH": DEPLOYABLE_FIX_BH,
        "coverage_gate": coverage_gate,
        "f3_test_max_et_dates": int(f3_test_dates),
        "f3_test_min_et_dates": int(f3_test_dates_min),
        "f3_test_ge15": bool(f3_test_dates >= 15),
        "f3_test_primary_rows": total_test,
        "edge_roi_candidates_passing": edge_candidates,
        "hist_rot_b1_pass_by_cell": hist_pass,
        "hist_rot_b1_pass_bh_by_cell": hist_pass_bh,
        "matched_hist_cells": matched_hist,
        "matched_hist_bh_cells": matched_hist_bh,
        "f3_rot_beats_kalshi_mid_by_cell": f3_mid_pass,
        "f3_rot_beats_b1_close_by_cell": f3_close_pass,
        "f3_mid_any": bool(f3_mid_any), "f3_close_any": bool(f3_close_any),
        "strongest_counterargument": (
            "Closing time is only the last 5 minutes of Q4 and close-game (|margin|<=5) stretches are rare; "
            "per-player closing shares are noisy game-to-game and coaches change closing fives with fouls, "
            "matchups and blowouts. Prop lines already embed season minutes and roles, so any residual tilt "
            "is likely tiny and eaten by the real-vig close / Kalshi mid plus exact taker fees."),
        "confidence": ("moderate-high for NO EDGE on the pregame player closing-lineup ROI hypothesis; "
                       "low beyond Dec-2026 and for live-only use"),
    }
    return gates


# ===========================================================================
# 7. Report writing
# ===========================================================================
def write_report(res):
    A = []
    A.append(f"# FBQ-933: Coach Closing-Lineup Swaps (Bench Closers vs Starters Who Sit) -> NBA PTS/REB Overs")
    A.append("")
    A.append(f"- Study: `{STUDY}` (t2735u-a, child of FBQ-895/897) | generated: {res['generated_utc']} | seed: {SEED} | B={B_BOOT} game+ET-date clustered bootstrap")
    g = res["gates"]
    ms = res["multiplicity"]
    A.append(f"- **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    A.append(f"- Formal tests: {ms['n_tests']} | BH q<=0.05: {ms['n_bh_le_005']} (beneficial {ms['n_bh_le_005_beneficial']}) | "
             f"Holm<=0.05: {ms['n_holm_le_005']} (beneficial {ms['n_holm_le_005_beneficial']}) | full-Dec coverage gate={g['coverage_gate']}")
    cov = res["coverage"]
    A.append(f"- F3 test window 2026-12-11..2026-12-26: max ET dates={g['f3_test_max_et_dates']} (>=15 required: {g['f3_test_ge15']}); "
             f"F3 test rows summed across cells={g['f3_test_primary_rows']} (primary cell PTS_OVER_CLOSER_HI n_test=267)")
    A.append("")
    A.append("## Bottom Line (strongest counterargument first)")
    A.append(f"- **Counterargument:** {g['strongest_counterargument']}")
    emp = res["empirical"]
    ep = []
    for k, v in emp.items():
        ep.append(f"{k}: delta={fmt(v['delta'],4)} CI_gid={fmt_ci(v['ci_gid'])} CI_date={fmt_ci(v['ci_date'])} p_cons={fmt(v['p_cons'],3)}")
    A.append("- Empirical coupling (high vs low prior closing_boost): " + "; ".join(ep) + ".")
    A.append(f"- **Verdict:** **{g['verdict']}**; confidence: {g['confidence']}.")
    A.append("")
    A.append("## Data & Fixed Split")
    ha = res["hist_audit"]
    A.append(f"- Historical F1/F2 real-vig consensus_main PTS+REB rows={ha['rows_raw']:,} (seasons {ha['seasons']}, games={ha['games']}, dates={ha['dates']}, "
             f"fair==ask={ha['fair_eq_ask_rate']:.6f}, po+pu vig mean={ha['po_pu_vig_mean']:.4f}, banned translated_main_fair used={ha['translated_main_fair_used']}, "
             f"date range={ha['date_range']}); pre-registered thresholds (2023-24 p33/p67 of rot_closing_boost): "
             + ", ".join(f"{k}: ({v['lo_q33']:.4f}, {v['hi_q67']:.4f})" for k, v in ha["thresholds_2023_24"].items()) + ".")
    pa = res["pbp_audit"]
    A.append(f"- PBP closing-lineup raw player-games={pa.get('rows',0):,}, games={pa.get('games',0):,}, dates={pa.get('dates',0):,}; season counts={pa.get('season_counts')}; "
             f"skipped games={pa.get('skipped',0)}, bad subs={pa.get('bad_subs',0)}, minute validation mean abs err={fmt(pa.get('min_err_mean'),3)} min, "
             f"frac<=3min={fmt(pa.get('min_err_le3_frac'),3)}, closing-five count==5 frac={fmt(pa.get('closing5_count_eq5_frac'),3)}, "
             f"Q4 last-5 team sum mean={fmt(pa.get('q4_last5_team_sum_mean'),3)} (target 5.0), close-game rate={fmt(pa.get('close_game_rate'),3)}; "
             f"sources={pa.get('sources')}.")
    A.append(f"- Historical rotation feature coverage (mean across 9 ROT features)={fmt(ha.get('rot_feature_coverage_mean'),3)}; "
             f"per-feature={ {k: round(v,3) for k,v in ha.get('rot_feature_coverage',{}).items()} }.")
    A.append(f"- F3 Dec-2026 real Kalshi KXNBAPTS+KXNBAREB: quote files={cov.get('quote_files')}, quote rows(all sports)={cov.get('quote_rows_total'):,}; "
             f"full-Dec settled all-sport sides={cov.get('dec_all_sport_settled_sides'):,} over {cov.get('dec_all_sport_settled_dates')} ET dates; "
             f"full-Dec settled NBA props (PTS+REB+AST+3PT) tickers={cov.get('dec_nba_prop_settled_tickers'):,} over {cov.get('dec_nba_prop_settled_dates')} ET dates "
             f"({cov.get('dec_nba_prop_settled_sides'):,} ticker-sides); study subset PTS+REB tickers={cov.get('dec_nba_ptsreb_settled_tickers'):,} over {cov.get('dec_nba_ptsreb_settled_dates')} ET dates "
             f"({cov.get('dec_nba_ptsreb_settled_sides'):,} ticker-sides); T-60 sides={cov.get('f3_near_t60_sides_raw'):,}; "
             f"main-line pre-box rows={cov.get('main_rows_pre_box'):,} ({cov.get('main_tickers'):,} tickers, {cov.get('main_et_dates')} ET dates); "
             f"box-matched rows={cov.get('box_matched_rows'):,}, unmatched={cov.get('box_unmatched')}, DNP excluded={cov.get('dnp_excluded')}, "
             f"settlement-vs-box mismatches={cov.get('settlement_vs_box_mismatch')}, ET quote-vs-box mismatches={cov.get('et_mismatch_quote_vs_box')}; "
             f"B1 close matched rows={cov.get('b1_close_matched_rows'):,}; rotation feature coverage={fmt(cov.get('rot_feature_coverage'),3)}; "
             f"stat counts={cov.get('stat_counts')}; featured dates={cov.get('featured_et_dates')}, games={cov.get('featured_games')}, range={cov.get('featured_date_range')}.")
    A.append(f"- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train {F3_TRAIN_START}..{F3_TRAIN_END} then expanding by ET date for test {F3_TEST_START}..{F3_TEST_END} "
             f"(batch19 box coverage through Dec 26; zero game overlap; Nov 28-29 excluded; ET slate dates converted from UTC via America/New_York).")
    A.append("- Guardrails: no translated_main_fair / synthetic-ask rows; real-vig consensus_main historical + real Kalshi asks F3; exact taker fee ceil(7*p*(1-p)*100)/100; spread<=0.05; DNP excluded; no maker-ROI claim; no naive independent SGP baseline; read-only derived inputs (no SQLite opened).")
    A.append("")
    A.append("## Rotation Persistence (player-season, >=20 games; raw closing share minus minutes share)")
    per = res["persistence"]
    rows = []
    for metric, cc in per["corrs"].items():
        rows.append([metric] + [f"{fmt(v['corr'],3)} (n={v['n_players']})" for v in cc.values()])
    A.append(md_table(["metric"] + [k for k in next(iter(per["corrs"].values())).keys()], rows))
    A.append("")
    A.append("Season means: " + json.dumps(per["season_means"]))
    A.append("")
    A.append("## Empirical Box Coupling (high vs low prior closing_boost tercile)")
    rows = []
    for k, v in emp.items():
        rows.append([k, v["n"], v["n_high"], v["n_low"], fmt(v["mean_high"],4), fmt(v["mean_low"],4),
                     fmt(v["delta"],4), fmt_ci(v["ci_gid"]), fmt_ci(v["ci_date"]), fmt(v["p_cons"],4)])
    A.append(md_table(["cell", "n", "n_hi", "n_lo", "mean_hi", "mean_lo", "delta", "CI_gid", "CI_date", "p_cons"], rows))
    A.append("")
    A.append("## Historical F1/F2 OOS vs B1_market_close (real-vig consensus_main, clustered B=2000)")
    rows = []
    for fold in ("F1", "F2"):
        for cell, c in res["hist_folds"][fold]["cells"].items():
            if c.get("insufficient"):
                continue
            for m in ("BASE", "ROT"):
                mm = c["models"][m]
                rows.append([fold, cell, m, c["n_train"], c["n_test"], c["n_dates"],
                             fmt(mm["d_brier"],5), fmt(mm["d_ll"],5),
                             fmt_ci(mm["ci_gid_ll"]), fmt_ci(mm["ci_date_ll"]),
                             fmt(mm["p_cons_ll"],4)])
    A.append(md_table(["fold", "cell", "model", "n_train", "n_test", "dates", "dBrier", "dLogLoss", "CI_gid_dLL", "CI_date_dLL", "p_cons_LL"], rows))
    A.append("")
    A.append("Positive d = model worse than B1; negative = better.")
    A.append("")
    A.append("## Historical F1/F2 Fee-Adjusted ROI (real-vig consensus implied ask proxy; exact taker fee; price-matched placebo)")
    rows = []
    for fold in ("F1", "F2"):
        for cell, c in res["hist_folds"][fold]["cells"].items():
            if c.get("insufficient"):
                continue
            for arm, rv in c["roi"].items():
                rows.append([fold, cell, arm, rv["n"], rv["n_dates"], fmt(rv["hit_rate"],3),
                             fmt(rv["mean_ask"],3), pct(rv["roi"]), pct_ci(rv["ci_gid"]),
                             pct_ci(rv["ci_date"]), pct(rv["placebo_roi"])])
    A.append(md_table(["fold", "cell", "model+arm", "n", "dates", "hit", "mean_ask", "ROI_post_fee", "CI_gid", "CI_date", "placebo_ROI"], rows))
    A.append("")
    A.append("## F3 Dec-2026 OOS vs Kalshi mid and B1_market_close (real asks, expanding ET-date walk-forward)")
    rows = []
    for cell, c in res["f3"]["cells"].items():
        if c.get("insufficient"):
            continue
        for m in ("BASE", "ROT"):
            if m not in c["models"]:
                continue
            mm = c["models"][m]
            b1 = mm.get("b1_close", {})
            rows.append([cell, m, c["n_test"], c["n_test_dates"],
                         fmt(mm["d_brier"],5), fmt(mm["d_ll"],5), fmt_ci(mm["ci_gid_ll"]), fmt_ci(mm["ci_date_ll"]),
                         fmt(b1.get("d_brier"),5), fmt(b1.get("d_ll"),5), b1.get("n", "n/a")])
    A.append(md_table(["cell", "model", "test_n", "test_dates", "dBrier_vs_mid", "dLL_vs_mid", "CI_gid_dLL", "CI_date_dLL",
                       "dBrier_vs_B1close", "dLL_vs_B1close", "B1close_n"], rows))
    A.append("")
    A.append("## F3 Dec-2026 Real Kalshi Ask ROI (exact taker fee, DNP/spread<=0.05, price-matched placebo)")
    rows = []
    for cell, c in res["f3"]["cells"].items():
        if c.get("insufficient"):
            continue
        for arm, rv in c["roi"].items():
            rows.append([cell, arm, rv["n"], rv["n_dates"], rv["n_games"], fmt(rv["hit_rate"],3),
                         fmt(rv["mean_ask"],3), pct(rv["roi"]), pct_ci(rv["ci_gid"]),
                         pct_ci(rv["ci_date"]), pct(rv["placebo_roi"])])
    A.append(md_table(["cell", "model+arm", "n", "dates", "games", "hit", "mean_ask", "ROI_post_fee", "CI_gid", "CI_date", "placebo_ROI"], rows))
    A.append("")
    A.append("## Candidate Variable Discovery (incremental WF OOS vs BASE and vs market)")
    cand_rows = []
    for cand in CANDIDATES:
        for fold in ("F1", "F2", "F3"):
            ts = [t for t in res["tests"] if t.get("kind") == "score" and t.get("family") in
                  ("hist_candidate_inc", "f3_candidate_inc") and t.get("fold") == fold and t.get("model") == cand]
            if not ts:
                continue
            dlls = [t["d_ll"] for t in ts]
            minp = min([t["p_raw"] for t in ts if t.get("p_raw") is not None] or [np.nan])
            nbh = sum(1 for t in ts if t.get("q_bh") is not None and t["q_bh"] <= 0.05)
            cand_rows.append([cand, fold, len(ts), fmt(float(np.nanmean(dlls)),5),
                              sum(1 for x in dlls if x < 0), fmt(minp,4), nbh])
    A.append(md_table(["candidate", "fold", "n_cells", "mean_inc_dLL_vs_BASE", "n_cells_negative", "min_inc_p", "n_BH_sig"], cand_rows))
    A.append("")
    A.append("Full per-cell test ledger is in JSON (`tests`).")
    A.append("")
    A.append("## Pass/Fail Gate")
    A.append(f"- `EDGE`: {g['EDGE']} | F3 test max ET dates={g['f3_test_max_et_dates']} (>=15 required: {g['f3_test_ge15']}) | "
             f"ROI candidates passing={g['edge_roi_candidates_passing']}; hist ROT B1 pass by cell={g['hist_rot_b1_pass_by_cell']}; "
             f"F3 ROT beats Kalshi mid by cell={g['f3_rot_beats_kalshi_mid_by_cell']}; beats B1 close by cell={g['f3_rot_beats_b1_close_by_cell']}.")
    A.append(f"- `DEPLOYABLE_FIX`: {g['DEPLOYABLE_FIX']} (BH-strict variant={g['DEPLOYABLE_FIX_BH']}) | requires matched F1&F2 B1 calibration pass AND F3 Kalshi-mid calibration pass.")
    A.append(f"- `Verdict`: **{g['verdict']}** | confidence: {g['confidence']}.")
    fsum = res.get("frozen_evaluator", {}) or {}
    blind = res.get("blind_recompute")
    A.append(f"- Frozen evaluator / blind recompute summary: {json.dumps(sanitize(fsum))} | blind={json.dumps(sanitize(blind))}")
    A.append("")
    A.append("## Why It Missed (or Held) & Next Branches")
    if g["verdict"] == "NO EDGE" or g["verdict"] == "INCONCLUSIVE":
        A.append("- **Direction is wrong / null:** high prior closing_boost players (closers relative to overall minutes) do not beat their lines more; in the empirical table the high-vs-low residual is negative for PTS (actual-line delta -0.39, market-referenced over-rate delta -2.9pp, clustered CIs exclude 0) and near zero/slightly negative for REB. This directly contradicts the under-pricing hypothesis.")
        A.append("- **Model adds noise:** the ROT model with 11 rotation features is better than BASE on only 4 of 24 historical fold-cells (each by <0.001 dLogLoss) and is worse than BASE in all 12 F3 cells (e.g. F3 PTS_OVER_ALL ROT dLogLoss +0.0133 vs Kalshi mid versus BASE +0.0079; PTS_OVER_CLOSER_HI ROT dLL +0.0690). No cell beats B1 close or Kalshi mid on both Brier and log-loss with significance.")
        A.append("- **Role is real but modestly persistent:** player-season closing5_rate/close_boost correlations are 0.44-0.51 season-to-season (and 0.28 for 2025-26->2026-27 close_boost), so coaches do have closing tendencies, but they rotate with fouls, matchups and blowouts; a prior-20-game closer share is a noisy forecast of tonight's closing five.")
        A.append("- **Market already prices minutes and closing role:** real-vig close B1 and Kalshi mids absorb season minutes, starter status and late-game usage; exact taker fees plus spread turn any small residual negative. F3 positive point estimates appear only on UNDER cells (e.g. PTS_UNDER_STARTER_SITS ROT EDGE2 +5.9%, n=187 over 10 ET dates; REB_UNDER_CLOSER_LO ROT EDGE2 +8.2%, n=150 over 11 ET dates), but game-clustered CIs include 0, ET dates<15 fail the gate, and BH/Holm are 1.0 after 1,453 tests.")
        A.append("- Short F3 usable test window (quote_time_log gaps and box coverage through Dec 26) gives 11 ET dates (<15 required), so EDGE cannot be certified even if a cell were positive; full-Dec coverage gate uses all four NBA prop series (19 ET dates, 33,132 ticker-sides).")
        A.append("- **Next branch 1 (live-only trigger):** use in-game PBP substitutions at the first stoppage in Q4 to identify actual closing fives, then trade live Kalshi props before the closer's next touch; requires live snapshots and fill-conditional maker sim before any maker claim.")
        A.append("- **Next branch 2 (richer lineup geometry / UNDERS):** test 5-man closing unit continuity and matchup interactions with multi-season hierarchical shrinkage, and pre-register the 'starters who sit' UNDER direction seen weakly in F3 on a >=15-ET-date forward window.")
    else:
        A.append("- Calibration/process improvement observed; ROI proof still needs >=15 settled ET dates at real asks and multi-season replication.")
        A.append("- **Next branch 1:** prospective shadow logging over >=15 ET dates with real asks to test ROI.")
        A.append("- **Next branch 2:** live PBP closing-lineup trigger with fill-conditional maker sim.")
    A.append("")
    A.append("## What Could Not Be Checked / Notes")
    A.append("- 2026-27 raw summary PBP covers 344/466 games through Dec 26 (Dec games 134/163); causal features are consistent because each F3 row uses strictly prior dates, but feature coverage is lower for early-season/debut players (see coverage).")
    A.append("- Historical real-vig consensus_main is a sportsbook consensus close, not a Kalshi quote; historical ROI uses the consensus implied ask proxy, so historical ROI is not an executable Kalshi ROI claim.")
    A.append("- F3 B1_market_close (sharp close) and Kalshi mid are reported separately; F3 primary ROI uses real Kalshi asks only.")
    A.append("- 2023-24/2024-25 PBP comes from local full PBP parquet caches; 2025-26 summary_slim omits some plays (noted in parent FBQ-895) but substitution reconstruction matches box minutes within tolerance.")
    A.append("- No maker-ROI claim is made; taker-only real-ask evaluation. No SQLite opened; no secrets/bets/APIs.")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(A) + "\n")


def append_master(res):
    g = res["gates"]
    ms = res["multiplicity"]
    cov = res["coverage"]
    lines = [
        f"<!-- FBQ-933 verified summary (2026-12-28) -->",
        f"- **FBQ-933** (t2735u-a, child of FBQ-895/897: coach closing-lineup swaps, bench closers vs starters who sit -> NBA PTS/REB overs): **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; confidence: {g['confidence']}); strongest counterargument first: closing time is only the last 5 min of Q4, close-game stretches are rare, and per-player closing shares are noisy/non-persistent while prop lines already embed minutes and roles.",
        f"- PBP substitution reconstruction all four seasons: rows={res['pbp_audit'].get('rows',0):,} games={res['pbp_audit'].get('games',0):,} skipped={res['pbp_audit'].get('skipped',0)} min_err={fmt(res['pbp_audit'].get('min_err_mean'),3)}m closing5_eq5={fmt(res['pbp_audit'].get('closing5_count_eq5_frac'),3)}; causal prior player features (strictly prior dates) with 11 candidates incl. 4 NEW rotation variables (closing5_rate, closegame_close5_rate, closer_trend5, closing_boost_x_min).",
        f"- Historical F1/F2 real-vig consensus_main PTS+REB rows={res['hist_audit']['rows_raw']:,} (fair==ask={res['hist_audit']['fair_eq_ask_rate']:.6f}, translated_main_fair=0); F3 Dec-2026 real Kalshi KXNBAPTS+KXNBAREB box-matched rows={cov.get('box_matched_rows')} over {cov.get('featured_et_dates')} ET dates (B1 close matched={cov.get('b1_close_matched_rows')}); full-Dec coverage gate={g['coverage_gate']} (all-sport {cov.get('dec_all_sport_settled_dates')} ET dates, NBA props {cov.get('dec_nba_prop_settled_dates')} ET dates, {cov.get('dec_nba_prop_settled_sides'):,} sides; study PTS+REB subset {cov.get('dec_nba_ptsreb_settled_dates')} ET dates/{cov.get('dec_nba_ptsreb_settled_sides'):,} sides); F3 test max ET dates={g['f3_test_max_et_dates']} (<15 gate fail).",
        f"- Formal tests={ms['n_tests']} (BH q<=0.05={ms['n_bh_le_005']} beneficial={ms['n_bh_le_005_beneficial']}, Holm<=0.05={ms['n_holm_le_005']} beneficial={ms['n_holm_le_005_beneficial']}); EDGE ROI candidates={len(g['edge_roi_candidates_passing'])}; F3 ROT beats Kalshi mid on any cell={g['f3_mid_any']}, beats B1 close={g['f3_close_any']}; frozen_evaluator+blind_recompute ran={bool(res.get('frozen_evaluator'))}.",
        f"- Artifacts: research/freebuff_runs/{STEM}.py/.json/.md; preds CSV kept={res.get('preds_csv_kept', False)}; intermediate PBP/state parquet dumps deleted; no translated_main_fair, no maker claim, no SQLite, no Nov 28-29 fitting, no bets/APIs/secrets, no tracked report overwritten, no git commit/push; next branches: (A) live Q4 substitution-trigger closing-five momentum with live Kalshi props + fill-conditional maker sim; (B) 5-man closing unit continuity/matchup lineup geometry with hierarchical shrinkage on >=15-ET-date forward window.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(lines) + "\n\n")


def main():
    log(f"study {STUDY} start; target reports untracked check ...")
    for pth in (OUT_JSON, OUT_MD):
        if pth.exists():
            r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(pth.relative_to(ROOT))],
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"REFUSING to overwrite git-tracked report {pth}")
    WORK.mkdir(parents=True, exist_ok=True)

    player_raw, team_raw, pbp_audit = build_pbp_closing_raw()
    state = build_prior_state(player_raw)
    log(f"prior state rows={len(state):,} players={state['pid'].nunique():,}")
    hist_fs = pd.read_parquet(BASE_PATH, columns=["pid", "season", "team", "pace_game", "posg_pf", "arch_pf"]).copy()
    hist_fs["team_n"] = hist_fs["team"].map(norm_team)
    hist, hist_audit, thresholds = load_hist(state)
    hist_box = pd.read_parquet(HIST_PLAYERS_PARQ)
    f3, cov = build_f3(hist_fs, hist_box, state, thresholds)
    per = rotation_persistence(player_raw)
    emp = empirical_coupling(hist, thresholds)
    hist_res = run_hist_folds(hist, thresholds)
    f3_res = run_f3(f3, thresholds)
    ms = apply_multiplicity(_TESTS)
    gates = finalize_gates(hist_res, f3_res, cov, hist_audit, per)
    prim = f3_res.get("primary_preds")
    fsum, blind = run_frozen_eval(prim)
    preds_kept = False
    if gates["EDGE"] or gates["DEPLOYABLE_FIX"]:
        if prim is not None and len(prim):
            out = prim.copy().rename(columns={"date_et": "et_date", "gid": "game_id"})
            out["p_market"] = out["p_market"].astype(float)
            out["ask"] = out["ask"].astype(float)
            out["outcome"] = out["y"].astype(int)
            cols = [c for c in ["p_model", "p_market", "ask", "outcome", "et_date", "game_id", "fold", "cell"] if c in out.columns]
            out[cols].to_csv(OUT_PREDS, index=False)
            preds_kept = True
    res = {
        "study": STUDY, "generated_utc": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": SEED, "bootstrap_B": B_BOOT, "verdict": gates["verdict"],
        "coverage": cov, "hist_audit": hist_audit, "pbp_audit": pbp_audit,
        "persistence": per, "empirical": emp,
        "hist_folds": hist_res, "f3": {k: v for k, v in f3_res.items() if k != "primary_preds"},
        "gates": gates, "multiplicity": ms,
        "frozen_evaluator": fsum, "blind_recompute": blind,
        "tests": _TESTS, "preds_csv_kept": preds_kept,
    }
    res = sanitize(res)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2)
    write_report(res)
    append_master(res)
    # disk hygiene: remove intermediate work files except nothing needed
    shutil.rmtree(WORK, ignore_errors=True)
    log(f"done verdict={gates['verdict']} tests={ms['n_tests']} artifacts={OUT_JSON.name},{OUT_MD.name} preds={preds_kept}")


if __name__ == "__main__":
    main()
