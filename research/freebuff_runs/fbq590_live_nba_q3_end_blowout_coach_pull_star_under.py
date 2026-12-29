#!/usr/bin/env python3
"""FBQ-590: Live In-Game NBA Q3-End Blowout Margin (>=16..>=22 pts) x
Coach-Specific Garbage-Time Pull Rate -> Live Q4 Star-UNDER & Bench-OVER (35-70c).

Research only. Zero live wiring. No bets, no APIs, no SQLite, no git commit/push.
All inputs are read-only derived files / JSON / read-only DuckDB parquet scan.

Data reality audit (reported, not hidden):
  * quote_time_log NBA player-prop quotes are all pregame (minutes_to_tip > 0);
    there are ZERO real in-game NBA player-prop quotes locally. Live_game/capture
    stores game states only (no player props). Therefore F3 real Kalshi asks are
    pregame T-60m asks; any Q3-state trigger backtest on them is a labeled
    pregame-ask proxy, not a live-ask certification.
  * Historical F1/F2 use real-vig consensus_main closing lines in fs_nba_base
    (nv_over / po / pu); translated_main_fair rows are banned and never used.
  * Q3 margin is available for 2023-24..2025-26 from data/nba_factors/pbp_team.pkl
    and re-parsed for 2025-26/2026-27 from PBP JSON. Player-level Q3 stats and Q4
    minutes exist only for 2025-26 (summary_slim) and 2026-27 (raw summaries), so
    player-level mechanism/PBP arms are supplementary and documented as such.
  * No head-coach names exist in local PBP/box JSON; coach-specific garbage-time
    pull rate is modeled as a causal team-coach regime proxy (franchise identity)
    estimated only from the training seasons' starter minutes in large Q3 margins.

Outputs:
  research/freebuff_runs/fbq590_live_nba_q3_end_blowout_coach_pull_star_under.py
  research/freebuff_runs/fbq590_live_nba_q3_end_blowout_coach_pull_star_under.json
  research/freebuff_runs/fbq590_live_nba_q3_end_blowout_coach_pull_star_under.md
  append 5-line verified summary to research/freebuff_runs/MASTER_FINDINGS.md
"""
from __future__ import annotations

import gzip
import glob
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import logit

T0 = time.time()
STUDY = "FBQ590"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq590_live_nba_q3_end_blowout_coach_pull_star_under"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
BASE_PATH = HERE / "fs_nba_base.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
PBP_TEAM_PATH = ROOT / "data/nba_factors/pbp_team.pkl"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
SLIM_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
RAW_V2_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")
RAW_BLOW_GLOB = str(ROOT / "research/nba_specialist/blowout_mixture/cache/summary/*.json")
RAW_FWD_GLOB = str(ROOT / "research/live_game/forward/*/espn_summary/*.gz")
BOX_GLOBS = [str(ROOT / "data/raw/nba_box/*.json"), str(ROOT / "data/raw/nba_v2/box/*.json")]
ET = ZoneInfo("America/New_York")

SEED = 5902026
B_BOOT = 2000
C_MODEL = 0.05
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_ROI_N = 10
KAPPA = 20.0
NOV_EXCL = {"11-28", "11-29"}
PROP_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"]
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
STATS = ["pts", "reb", "ast", "tpm"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
HIST_CELLS = ["STAR_UNDER_ALL", "STAR_UNDER_PTS", "BENCH_OVER_ALL", "BENCH_OVER_PTS"]
F3_CELLS = ["STAR_UNDER_ALL", "STAR_UNDER_PTS", "BENCH_OVER_ALL", "BENCH_OVER_PTS"]


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FB = _load_mod("fbq550_helpers", F550_PATH)
norm_name = FB.norm_name
norm_team = FB.norm_team
pos_group = FB.pos_group
_num = FB._num
parse_espn_stat = FB.parse_espn_stat
taker_fee = FB.taker_fee
bh_adjust = FB.bh_adjust
holm_adjust = FB.holm_adjust
sanitize = FB.sanitize
fmt = FB.fmt
pct = FB.pct
fmt_ci = FB.fmt_ci
pct_ci = FB.pct_ci
boot_two_metrics = FB.boot_two_metrics
boot_roi = FB.boot_roi
boot_diff_means = FB.boot_diff_means
OffsetLogit = FB.OffsetLogit

TESTS: list[dict] = []
_SEED_I = [0]


def next_seed() -> int:
    _SEED_I[0] += 1
    return SEED + 1000 * _SEED_I[0]


def et_date_from_utc(raw) -> str:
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
        return ""


def ex_date(d) -> bool:
    s = str(d or "")
    return s[5:10] in NOV_EXCL


def load_json_any(path: str):
    if path.endswith(".gz"):
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            return json.load(fh)
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


# ===========================================================================
# 1. Results map + raw 2026-27 boxes (ET dates, DNP, starter, player stats)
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


def parse_boxes():
    files = []
    for pat in BOX_GLOBS:
        files.extend(sorted(glob.glob(pat)))
    seen = set()
    rows = []
    for p in files:
        try:
            d = load_json_any(p)
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen:
            continue
        seen.add(gid)
        date_et = et_date_from_utc(d.get("date", ""))
        for t in d.get("players", []) or []:
            ab = norm_team((t.get("team") or {}).get("abbreviation", ""))
            if not ab:
                continue
            st = (t.get("statistics") or [{}])[0]
            names = [str(x).upper() for x in (st.get("names") or [])]
            idx = {nm: i for i, nm in enumerate(names)}
            for a in st.get("athletes", []) or []:
                ath = a.get("athlete", {}) or {}
                pid = str(ath.get("id", "") or "")
                name = str(ath.get("displayName", "") or "")
                pos_obj = ath.get("position") or {}
                pos = str(pos_obj.get("abbreviation", "") or pos_obj.get("name", "") or "")
                vals = a.get("stats", []) or []

                def gv(key, default=None):
                    i = idx.get(key)
                    if i is None or i >= len(vals):
                        return default
                    return vals[i]

                mn = _num(gv("MIN"))
                dnp = bool(a.get("didNotPlay", False))
                played = int((not dnp) and np.isfinite(mn) and mn > 0)
                tpm, _ = parse_espn_stat(gv("3PT"))
                rows.append(dict(
                    gid=gid, date_et=date_et, season="2026-27", team=ab, pid=pid,
                    name=name, nn=norm_name(name), posg=pos_group(pos),
                    starter=int(bool(a.get("starter", False))),
                    min=float(mn) if played else 0.0,
                    pts=_num(gv("PTS"), 0.0) if played else 0.0,
                    reb=_num(gv("REB"), 0.0) if played else 0.0,
                    ast=_num(gv("AST"), 0.0) if played else 0.0,
                    tpm=float(tpm) if played else 0.0,
                    played=played,
                ))
    box = pd.DataFrame(rows)
    box_games = box[["gid", "date_et"]].drop_duplicates() if len(box) else pd.DataFrame(columns=["gid", "date_et"])
    log(f"Box parsed: files={len(files)}, games={len(seen)}, player_rows={len(box):,}, "
        f"ET dates={box_games['date_et'].nunique() if len(box_games) else 0}")
    return box, box_games


# ===========================================================================
# 2. PBP parsing: Q3 margin, player Q3 stats, Q3/Q4 minutes (2025-26, 2026-27)
# ===========================================================================
def parse_pbp(starters_lookup: dict):
    files = []
    for p in sorted(glob.glob(SLIM_GLOB)):
        files.append((p, "slim", "2025-26"))
    for p in sorted(glob.glob(RAW_V2_GLOB)):
        files.append((p, "raw", "2026-27"))
    for p in sorted(glob.glob(RAW_BLOW_GLOB)):
        files.append((p, "raw", "2026-27"))
    for p in sorted(glob.glob(RAW_FWD_GLOB)):
        files.append((p, "raw", "2026-27"))
    if os.environ.get("FBQ590_SMOKE_PBP") == "1":
        counts = {}
        lim = []
        for f in files:
            k = f[1]
            counts[k] = counts.get(k, 0) + 1
            if counts[k] <= 40:
                lim.append(f)
        files = lim

    seen = set()
    team_rows = []
    player_rows = []
    meta = {"files": len(files), "games": 0, "by_season": {}, "parse_errors": 0,
            "games_with_q3": 0, "games_with_starters": 0}
    n_plays = 0

    for path, kind, season in files:
        try:
            d = load_json_any(path)
        except Exception:
            meta["parse_errors"] += 1
            continue
        if kind == "slim":
            gid = str(d.get("id") or (d.get("header") or {}).get("id") or Path(path).stem)
            raw_date = d.get("date") or (d.get("header") or {}).get("date") or ""
        else:
            hdr = d.get("header") or {}
            gid = str(hdr.get("id") or "")
            if not gid:
                bx = d.get("boxscore") or {}
                gid = str(bx.get("gameId") or "")
            if not gid:
                comps = hdr.get("competitions") or [{}]
                if comps and isinstance(comps[0], dict):
                    gid = str(comps[0].get("id") or "")
            comps = hdr.get("competitions") or [{}]
            raw_date = comps[0].get("date") if comps and isinstance(comps[0], dict) else ""
        if not gid or gid in seen:
            continue
        seen.add(gid)
        date_et = et_date_from_utc(raw_date)

        tmap = {}
        home_team = away_team = ""
        if kind == "slim":
            for c in d.get("competitors") or []:
                ab = norm_team(c.get("abbr", ""))
                if c.get("id") is not None and ab:
                    tmap[str(c["id"])] = ab
                if c.get("homeAway") == "home":
                    home_team = ab
                elif c.get("homeAway") == "away":
                    away_team = ab
            plays_raw = d.get("plays") or []
        else:
            bx = d.get("boxscore") or {}
            for t in bx.get("teams") or []:
                tm = t.get("team") or {}
                ab = norm_team(tm.get("abbreviation", ""))
                if tm.get("id") is not None and ab:
                    tmap[str(tm["id"])] = ab
                if t.get("homeAway") == "home":
                    home_team = ab
                elif t.get("homeAway") == "away":
                    away_team = ab
            if not tmap:
                comps = (d.get("header") or {}).get("competitions") or [{}]
                comp0 = comps[0] if comps and isinstance(comps[0], dict) else {}
                for c in comp0.get("competitors") or []:
                    tm = c.get("team") or {}
                    ab = norm_team(tm.get("abbreviation", ""))
                    if tm.get("id") is not None and ab:
                        tmap[str(tm["id"])] = ab
                    if c.get("homeAway") == "home":
                        home_team = ab
                    elif c.get("homeAway") == "away":
                        away_team = ab
            plays_raw = d.get("plays") or []

        parsed = []
        for idx, pl in enumerate(plays_raw):
            if kind == "slim":
                period = pl.get("p")
                clock = pl.get("c")
                ttext = str(pl.get("t") or "")
                xtext = str(pl.get("x") or "")
                tid = pl.get("tm")
                ath = [str(a) for a in (pl.get("ath") or []) if a is not None]
                hs = pl.get("h", 0)
                as_ = pl.get("a", 0)
                score_val = None
                scoring_play = None
            else:
                period = (pl.get("period") or {}).get("number")
                clock = (pl.get("clock") or {}).get("displayValue")
                ttext = str((pl.get("type") or {}).get("text") or "")
                xtext = str(pl.get("text") or "")
                tid = (pl.get("team") or {}).get("id")
                ath = []
                for pp in pl.get("participants") or []:
                    aid = ((pp or {}).get("athlete") or {}).get("id")
                    if aid is not None:
                        ath.append(str(aid))
                hs = pl.get("homeScore", 0)
                as_ = pl.get("awayScore", 0)
                score_val = pl.get("scoreValue")
                scoring_play = pl.get("scoringPlay")
            try:
                period_i = int(period)
                csec = float(clock.split(":")[0]) * 60 + float(clock.split(":")[1]) if ":" in str(clock) else float(clock)
            except Exception:
                continue
            if not np.isfinite(csec):
                continue
            if period_i <= 4:
                elapsed = (period_i - 1) * 720.0 + (720.0 - csec)
            else:
                elapsed = 2880.0 + (period_i - 5) * 300.0 + (300.0 - csec)
            tm = tmap.get(str(tid), "") if tid is not None else ""
            parsed.append((elapsed, idx, period_i, csec, ttext, xtext, tm, ath, hs, as_, score_val, scoring_play))

        if not parsed:
            continue
        parsed.sort(key=lambda r: (r[0], r[1]))
        n_plays += len(parsed)
        meta["games"] += 1
        meta["by_season"][season] = meta["by_season"].get(season, 0) + 1

        # Q3 end score
        q3_h = q3_a = None
        max_period = 0
        for r in parsed:
            if r[2] <= 3 and r[8] is not None and r[9] is not None:
                q3_h, q3_a = r[8], r[9]
            max_period = max(max_period, r[2])
        if q3_h is not None and home_team and away_team:
            meta["games_with_q3"] += 1
            m_home = float(q3_h) - float(q3_a)
            team_rows.append(dict(gid=gid, date_et=date_et, season=season, team=home_team,
                                  opp=away_team, hr=1, margin_q3=m_home, q3_home=float(q3_h), q3_away=float(q3_a)))
            team_rows.append(dict(gid=gid, date_et=date_et, season=season, team=away_team,
                                  opp=home_team, hr=0, margin_q3=-m_home, q3_home=float(q3_h), q3_away=float(q3_a)))

        # player stats through Q3
        q3_pts = {}
        q3_reb = {}
        q3_ast = {}
        q3_tpm = {}
        pid_team = {}
        for (elapsed, idx, period_i, csec, ttext, xtext, tm, ath, hs, as_, score_val, scoring_play) in parsed:
            if ath and tm:
                pid_team.setdefault(ath[0], tm)
            if period_i > 3:
                continue
            t_low = ttext.lower()
            x_low = xtext.lower()
            p0 = ath[0] if ath else None
            if p0 is None:
                continue
            if "rebound" in t_low:
                q3_reb[p0] = q3_reb.get(p0, 0.0) + 1.0
            pts = 0
            if kind == "raw":
                if scoring_play or (score_val is not None and float(score_val or 0) > 0):
                    pts = int(round(float(score_val or 0)))
            else:
                if (" makes " in f" {x_low} ") and "misses" not in x_low and "free throw" not in t_low:
                    if "free throw" in x_low:
                        pts = 1
                    elif "three point" in x_low or "3pt" in x_low:
                        pts = 3
                    else:
                        pts = 2
                elif (" makes " in f" {x_low} ") and "free throw" in x_low and "misses" not in x_low:
                    pts = 1
            if pts > 0:
                q3_pts[p0] = q3_pts.get(p0, 0.0) + pts
                if pts == 3 and ("three point" in x_low or "3pt" in x_low):
                    q3_tpm[p0] = q3_tpm.get(p0, 0.0) + 1.0
                if "assist" in x_low and len(ath) >= 2:
                    q3_ast[ath[1]] = q3_ast.get(ath[1], 0.0) + 1.0

        # Q3/Q4 minutes via substitution tracking from starters
        q3_secs = {}
        q4_secs = {}
        st_h = starters_lookup.get((gid, home_team), set())
        st_a = starters_lookup.get((gid, away_team), set())
        if len(st_h) >= 4 and len(st_a) >= 4:
            meta["games_with_starters"] += 1
            on_court = {home_team: set(st_h), away_team: set(st_a)}
            on_since = {pid: 0.0 for pid in (set(st_h) | set(st_a))}
            last_t = 0.0

            def overlap(a, b, w0, w1):
                return max(0.0, min(b, w1) - max(a, w0))

            for (elapsed, idx, period_i, csec, ttext, xtext, tm, ath, hs, as_, score_val, scoring_play) in parsed:
                if str(ttext).lower() == "substitution" and len(ath) >= 2 and tm in on_court:
                    pin, pout = ath[0], ath[1]
                    if pout in on_since:
                        s0 = on_since.pop(pout)
                        q3_secs[pout] = q3_secs.get(pout, 0.0) + overlap(s0, elapsed, 1440.0, 2160.0)
                        q4_secs[pout] = q4_secs.get(pout, 0.0) + overlap(s0, elapsed, 2160.0, 2880.0)
                        on_court[tm].discard(pout)
                    on_court[tm].add(pin)
                    on_since[pin] = elapsed
                last_t = max(last_t, elapsed)
            end_t = max(last_t, 2880.0 if max_period >= 4 else last_t)
            for pid, s0 in list(on_since.items()):
                q3_secs[pid] = q3_secs.get(pid, 0.0) + overlap(s0, end_t, 1440.0, 2160.0)
                q4_secs[pid] = q4_secs.get(pid, 0.0) + overlap(s0, end_t, 2160.0, 2880.0)

        all_pids = set(q3_pts) | set(q3_reb) | set(q3_ast) | set(q3_tpm) | set(q3_secs) | set(q4_secs)
        for pid in all_pids:
            player_rows.append(dict(
                gid=gid, date_et=date_et, season=season, pid=str(pid),
                team=pid_team.get(pid, ""),
                q3_pts=q3_pts.get(pid, 0.0), q3_reb=q3_reb.get(pid, 0.0),
                q3_ast=q3_ast.get(pid, 0.0), q3_tpm=q3_tpm.get(pid, 0.0),
                q3_min=q3_secs.get(pid, np.nan) / 60.0,
                q4_min=q4_secs.get(pid, np.nan) / 60.0,
            ))

    team_df = pd.DataFrame(team_rows)
    player_df = pd.DataFrame(player_rows)
    if len(team_df):
        team_df["gid"] = team_df["gid"].astype(str)
        team_df["team"] = team_df["team"].map(norm_team)
        team_df["opp"] = team_df["opp"].map(norm_team)
    if len(player_df):
        player_df["gid"] = player_df["gid"].astype(str)
        player_df["pid"] = player_df["pid"].astype(str)
        player_df["team"] = player_df["team"].map(norm_team)
    meta["plays"] = int(n_plays)
    meta["team_rows"] = int(len(team_df))
    meta["player_rows"] = int(len(player_df))
    meta["season_dates"] = {}
    if len(team_df):
        for s in ("2025-26", "2026-27"):
            z = team_df[team_df["season"] == s]
            if len(z):
                meta["season_dates"][s] = [str(z["date_et"].min()), str(z["date_et"].max()), int(z["gid"].nunique())]
    log(f"PBP parsed: games={meta['games']} ({meta['by_season']}), plays={meta['plays']:,}, "
        f"q3_games={meta['games_with_q3']}, starter_games={meta['games_with_starters']}, "
        f"player_rows={meta['player_rows']:,}")
    return team_df, player_df, meta


# ===========================================================================
# 3. Historical panel + causal team-coach garbage-time pull-rate model
# ===========================================================================
HIST_COLS = [
    "gid", "pid", "date_et", "season", "stat", "player", "team", "opp", "line",
    "nv_over", "po", "pu", "over", "actual", "min", "min_mean", "min_sd", "mean_stat",
    "med_stat", "sd_stat", "z_mean", "pct_min24", "p_min_lt24", "starter_pf",
    "min_actual", "blowout_sens", "blowout_proxy", "blowout_rate_prior",
    "spread_proxy_home", "margin_actual", "t_pace", "ot_pace", "pace_game",
    "t_net_rtg", "ot_net_rtg", "t_blowout_game", "t_garbage_game",
    "rest_days", "b2b", "three_in_four", "home", "n_prior", "prior_over_main",
]


def load_hist():
    b = pd.read_parquet(BASE_PATH, columns=[c for c in HIST_COLS if c in pd.read_parquet(BASE_PATH).columns])
    n_raw = len(b)
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str).str[:10]
    b = b[~b["date_et"].map(ex_date)].copy()
    b["season"] = b["season"].astype(str)
    b["stat"] = b["stat"].astype(str).str.lower()
    b["team_n"] = b["team"].map(norm_team)
    b["opp_n"] = b["opp"].map(norm_team)
    b["nn"] = b["player"].map(norm_name)
    for c in ["line", "nv_over", "po", "pu", "over", "actual", "min", "min_mean", "min_sd",
              "sd_stat", "z_mean", "pct_min24", "p_min_lt24", "starter_pf", "min_actual",
              "blowout_sens", "blowout_proxy", "blowout_rate_prior", "spread_proxy_home",
              "margin_actual", "pace_game", "t_blowout_game", "t_garbage_game",
              "rest_days", "b2b", "home", "n_prior", "prior_over_main", "mean_stat"]:
        if c in b.columns:
            b[c] = pd.to_numeric(b[c], errors="coerce")
    b["over_num"] = b["over"]
    b["y_over"] = b["over_num"]
    b["p_mkt_over"] = b["nv_over"].clip(1e-6, 1 - 1e-6)
    b["starter"] = (b["starter_pf"] == 1).astype(float)
    b["star"] = ((b["starter"] == 1) & (b["min_mean"] >= 28.0)).astype(float)
    b["bench_rot"] = ((b["starter"] == 0) & (b["min_mean"] >= 15.0)).astype(float)
    b["home_flag"] = b["home"].fillna(0).astype(float)
    sp = b["spread_proxy_home"].fillna(0.0)
    b["abs_spread"] = sp.abs()
    b["team_spread"] = np.where(b["home_flag"] == 1, sp, -sp)
    for st in STATS:
        b[f"stat_{st}"] = (b["stat"] == st).astype(float)
    # Q3 margin from derived pbp_team (all 3 seasons)
    pbt = pd.read_pickle(PBP_TEAM_PATH).copy()
    pbt["gid"] = pbt["gid"].astype(str)
    pbt["team_n"] = pbt["team"].map(norm_team)
    pbt = pbt[["gid", "team_n", "margin_q3", "max_deficit", "garbage_secs",
               "secs_trail10", "secs_lead10"]].copy()
    for c in ["margin_q3", "max_deficit", "garbage_secs", "secs_trail10", "secs_lead10"]:
        pbt[c] = pd.to_numeric(pbt[c], errors="coerce")
    b = b.merge(pbt, on=["gid", "team_n"], how="left")
    audit = {
        "rows_raw": int(n_raw),
        "excluded_nov28_29": int(n_raw - len(b)),
        "rows": int(len(b)),
        "seasons": {str(k): int(v) for k, v in b["season"].value_counts().items()},
        "games": int(b["gid"].nunique()),
        "margin_q3_match": float(b["margin_q3"].notna().mean()),
        "star_rows_35_70_under": int(((b["star"] == 1) & (1 - b["nv_over"]).between(0.35, 0.70) & b["pu"].between(0.35, 0.70)).sum()),
        "bench_rows_35_70_over": int(((b["bench_rot"] == 1) & b["nv_over"].between(0.35, 0.70) & b["po"].between(0.35, 0.70)).sum()),
        "fair_eq_ask_rate_pre": float((b["nv_over"] - b["pu"]).abs().le(1e-9).mean()),
        "date_range": [str(b["date_et"].min()), str(b["date_et"].max())],
    }
    # Banned synthetic rows available count (never used)
    try:
        legs = pd.read_parquet(LEGS_PATH, columns=["sport", "price_source", "fair", "ask"])
        audit["banned_translated_main_fair_rows_available"] = int(
            ((legs["sport"] == "NBA") & (legs["price_source"] == "translated_main_fair")).sum())
        audit["consensus_main_nba_rows_available"] = int(
            ((legs["sport"] == "NBA") & (legs["price_source"] == "consensus_main")).sum())
        del legs
    except Exception:
        audit["banned_translated_main_fair_rows_available"] = None
        audit["consensus_main_nba_rows_available"] = None
    log(f"Historical panel rows={len(b):,}, seasons={audit['seasons']}, margin_q3_match={audit['margin_q3_match']:.4f}")
    return b, audit


def compute_pull_map(hist_train: pd.DataFrame) -> dict:
    t = hist_train[(hist_train["starter"] == 1) & hist_train["margin_q3"].notna() &
                   (hist_train["min_actual"] > 0) & (hist_train["min_mean"] > 0)].copy()
    t = t.sort_values("date_et").drop_duplicates(["gid", "pid"])
    abs_m = t["margin_q3"].abs()
    rates_by_thr = {}
    summaries = {}
    for thr in (16, 18, 20, 22):
        sub = t[abs_m >= thr].copy()
        if len(sub) == 0:
            rates_by_thr[thr] = {}
            summaries[thr] = {"global": 0.2, "n": 0, "n_short": 0, "n_teams": 0}
            continue
        sub["short"] = (sub["min_actual"] / sub["min_mean"] <= 0.80).astype(float)
        glob = float(sub["short"].mean())
        agg = sub.groupby("team_n")["short"].agg(["sum", "count"])
        rates = ((agg["sum"] + KAPPA * glob) / (agg["count"] + KAPPA)).to_dict()
        rates_by_thr[thr] = {str(k): float(v) for k, v in rates.items()}
        summaries[thr] = {"global": glob, "n": int(len(sub)), "n_short": int(sub["short"].sum()),
                          "n_teams": int(len(rates))}
    teams = sorted(set().union(*[set(r.keys()) for r in rates_by_thr.values()])) if rates_by_thr else []
    coach_thr = {}
    for tm in teams:
        chosen = 22
        for thr in (16, 18, 20, 22):
            if rates_by_thr.get(thr, {}).get(tm, 0.0) >= 0.5:
                chosen = thr
                break
        coach_thr[tm] = chosen
    r16 = rates_by_thr.get(16, {})
    med = float(np.median(list(r16.values()))) if r16 else 0.2
    return {
        "rates16": r16, "rates18": rates_by_thr.get(18, {}),
        "rates20": rates_by_thr.get(20, {}), "rates22": rates_by_thr.get(22, {}),
        "coach_thr": coach_thr, "global16": summaries[16]["global"],
        "high_pull_thr": med, "summaries": summaries,
    }


def attach_ctx(df: pd.DataFrame, pm: dict) -> pd.DataFrame:
    out = df.copy()
    tm = out["team_n"]
    out["coach_pull_rate"] = tm.map(pm["rates16"]).fillna(pm["global16"]).astype(float)
    out["coach_pull_rate18"] = tm.map(pm["rates18"]).fillna(pm["summaries"][18]["global"]).astype(float)
    out["coach_pull_threshold"] = tm.map(pm["coach_thr"]).fillna(18.0).astype(float)
    out["high_pull"] = (out["coach_pull_rate"] > pm["high_pull_thr"]).astype(float)
    m = pd.to_numeric(out["margin_q3"], errors="coerce")
    out["abs_margin_q3"] = m.abs()
    out["team_margin_q3"] = m
    out["is_leading"] = (m > 0).astype(float)
    out["lead_q3"] = np.maximum(m, 0.0)
    out["trail_q3"] = np.maximum(-m, 0.0)
    for thr in (16, 18, 20, 22):
        out[f"b{thr}"] = (out["abs_margin_q3"] >= thr).astype(float)
        out[f"lead_b{thr}"] = (m >= thr).astype(float)
        out[f"trail_b{thr}"] = (m <= -thr).astype(float)
    pr = out["coach_pull_rate"]
    hp = out["high_pull"]
    out["lead_b16_x_pull"] = out["lead_b16"] * pr
    out["lead_b18_x_pull"] = out["lead_b18"] * pr
    out["lead_b20_x_pull"] = out["lead_b20"] * pr
    out["abs_b16_x_pull"] = out["b16"] * pr
    out["abs_b18_x_pull"] = out["b18"] * pr
    out["abs_b20_x_pull"] = out["b20"] * pr
    out["lead_b16_x_highpull"] = out["lead_b16"] * hp
    out["lead_b18_x_highpull"] = out["lead_b18"] * hp
    out["lead_b20_x_highpull"] = out["lead_b20"] * hp
    out["abs_b16_x_highpull"] = out["b16"] * hp
    out["abs_b18_x_highpull"] = out["b18"] * hp
    out["abs_b20_x_highpull"] = out["b20"] * hp
    out["pull_x_abs_margin_sq"] = pr * (out["abs_margin_q3"] ** 2) / 100.0
    ts = pd.to_numeric(out.get("team_spread", 0.0), errors="coerce").fillna(0.0)
    asp = pd.to_numeric(out.get("abs_spread", 0.0), errors="coerce").fillna(0.0)
    out["margin_surprise"] = m.fillna(0.0) - ts
    out["blowout_surprise"] = out["abs_margin_q3"].fillna(0.0) - asp
    gsec = pd.to_numeric(out.get("garbage_secs", 0.0), errors="coerce").fillna(0.0) / 60.0
    out["garbage_x_pull"] = gsec * pr
    sens = pd.to_numeric(out.get("blowout_sens", 0.0), errors="coerce").fillna(0.0)
    out["star_min_sens_x_lead"] = sens * out["lead_b16"]
    p24 = pd.to_numeric(out.get("pct_min24", 0.5), errors="coerce").fillna(0.5)
    out["pct_min24_x_lead_b16"] = p24 * out["lead_b16"]
    out["home_lead_b16"] = out["home_flag"].fillna(0.0) * out["lead_b16"]
    rest = pd.to_numeric(out.get("rest_days", 2.0), errors="coerce").fillna(2.0)
    out["rest_lead_b16"] = rest * out["lead_b16"]
    pace = pd.to_numeric(out.get("pace_game", 100.0), errors="coerce").fillna(100.0)
    out["pace_x_lead_b16"] = pace * out["lead_b16"]
    return out


def side_panel(df: pd.DataFrame, cell: str) -> pd.DataFrame:
    if cell.startswith("STAR_UNDER"):
        mask = (df["star"] == 1) & (df["pu"] >= 0.35) & (df["pu"] <= 0.70) & df["nv_over"].notna() & (df["nv_over"] > 0) & (df["nv_over"] < 1)
        out = df[mask].copy()
        out["y"] = 1.0 - out["y_over"]
        out["p_market"] = 1.0 - out["p_mkt_over"]
        out["ask"] = out["pu"]
        out["side"] = "under"
    else:
        mask = (df["bench_rot"] == 1) & (df["po"] >= 0.35) & (df["po"] <= 0.70) & df["nv_over"].notna() & (df["nv_over"] > 0) & (df["nv_over"] < 1)
        out = df[mask].copy()
        out["y"] = out["y_over"]
        out["p_market"] = out["p_mkt_over"]
        out["ask"] = out["po"]
        out["side"] = "over"
    if cell.endswith("_PTS"):
        out = out[out["stat"] == "pts"].copy()
    out["p_B1"] = np.clip(out["p_market"].astype(float), 1e-4, 1 - 1e-4)
    out["cost"] = out["ask"].astype(float) + taker_fee(out["ask"].to_numpy(float))
    out["profit"] = out["y"].astype(float) - out["cost"]
    return out


BASE_FEATS = [
    "abs_spread", "team_spread", "blowout_rate_prior", "t_blowout_game",
    "t_garbage_game", "pace_game", "line", "min_mean", "sd_stat", "z_mean",
    "p_min_lt24", "rest_days", "b2b", "home_flag",
    "stat_pts", "stat_reb", "stat_ast", "stat_tpm",
]
Q3_FEATS = ["abs_margin_q3", "team_margin_q3", "lead_q3", "trail_q3", "is_leading",
            "b16", "b18", "b20", "b22"]
CORE_FEATS = Q3_FEATS + [
    "coach_pull_rate", "coach_pull_threshold", "high_pull",
    "lead_b16_x_pull", "lead_b18_x_pull", "lead_b20_x_pull",
    "abs_b16_x_pull", "abs_b18_x_pull", "abs_b20_x_pull",
    "lead_b16_x_highpull", "lead_b18_x_highpull", "lead_b20_x_highpull",
    "abs_b16_x_highpull", "abs_b18_x_highpull", "abs_b20_x_highpull",
]
CREATIVE_EXTRA = [
    "margin_surprise", "blowout_surprise", "garbage_x_pull",
    "star_min_sens_x_lead", "pct_min24_x_lead_b16", "home_lead_b16",
    "rest_lead_b16", "pull_x_abs_margin_sq", "pace_x_lead_b16",
]
VARIANTS = {
    "M_Q3": BASE_FEATS + Q3_FEATS,
    "M_CORE": BASE_FEATS + CORE_FEATS,
    "M_CREATIVE": BASE_FEATS + CORE_FEATS + CREATIVE_EXTRA,
}
T2735U_CANDIDATES = [
    "lead_b16_x_pull", "abs_b18_x_highpull", "margin_surprise",
    "blowout_surprise", "garbage_x_pull", "star_min_sens_x_lead",
    "pct_min24_x_lead_b16", "pace_x_lead_b16",
]


def fit_predict(tr: pd.DataFrame, te: pd.DataFrame, feats: list[str]):
    feats = [f for f in feats if f in tr.columns]
    Xtr = tr[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = te[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    mdl = FB.OffsetLogit(C=C_MODEL).fit(Xtr, tr["y"].to_numpy(float),
                                        logit(tr["p_B1"].to_numpy(float)))
    p = mdl.predict(Xte, logit(te["p_B1"].to_numpy(float)))
    return p, len(feats)


def add_score_test(tid, family, fold, cell, model, metric, bm, extra=None):
    rec = {
        "id": tid, "kind": "score", "family": family, "fold": fold, "cell": cell,
        "model": model, "metric": metric, "n": int(bm["n"]),
        "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
        "ci_gid_brier": bm["ci_gid"]["d_brier"], "ci_date_brier": bm["ci_date"]["d_brier"],
        "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
        "p_raw": bm.get("p_cons", {}).get("d_ll"),
        "p_brier": bm.get("p_cons", {}).get("d_brier"),
        "p_ll": bm.get("p_cons", {}).get("d_ll"),
        "brier_model": bm.get("brier_model"), "brier_market": bm.get("brier_market"),
        "logloss_model": bm.get("logloss_model"), "logloss_market": bm.get("logloss_market"),
    }
    if extra:
        rec.update(extra)
    TESTS.append(rec)
    return rec


def add_roi_test(tid, family, fold, cell, model, metric, roi, extra=None):
    rec = {
        "id": tid, "kind": "roi", "family": family, "fold": fold, "cell": cell,
        "model": model, "metric": metric, "n": int(roi["n"]),
        "roi": roi.get("roi"), "ci_gid": roi.get("ci_gid"), "ci_date": roi.get("ci_date"),
        "p_raw": roi.get("p_le0_cons"), "cost_sum": roi.get("cost_sum"),
    }
    if extra:
        rec.update(extra)
    TESTS.append(rec)
    return rec


def trigger_masks(cell: str, d: pd.DataFrame):
    out = {}
    if cell.startswith("STAR_UNDER"):
        out["LEAD_B16"] = d["lead_b16"] == 1
        out["LEAD_B18_HIGHPULL"] = (d["lead_b18"] == 1) & (d["high_pull"] == 1)
        out["LEAD_B20_HIGHPULL"] = (d["lead_b20"] == 1) & (d["high_pull"] == 1)
        out["LEAD_B22_HIGHPULL"] = (d["lead_b22"] == 1) & (d["high_pull"] == 1)
        out["LEAD_B16_HIGHPULL"] = (d["lead_b16"] == 1) & (d["high_pull"] == 1)
    else:
        out["ABS_B16"] = d["b16"] == 1
        out["ABS_B18_HIGHPULL"] = (d["b18"] == 1) & (d["high_pull"] == 1)
        out["ABS_B20_HIGHPULL"] = (d["b20"] == 1) & (d["high_pull"] == 1)
        out["ABS_B22_HIGHPULL"] = (d["b22"] == 1) & (d["high_pull"] == 1)
        out["ABS_B16_HIGHPULL"] = (d["b16"] == 1) & (d["high_pull"] == 1)
    return out


def eval_roi_arm(sub: pd.DataFrame, cell: str, trigger: str, family: str, fold: str,
                 model: str, seed_i: int) -> dict | None:
    if len(sub) < MIN_ROI_N:
        return None
    roi = boot_roi(sub["profit"].to_numpy(float), sub["cost"].to_numpy(float),
                   sub["gid"].astype(str).to_numpy(), sub["date_et"].astype(str).to_numpy(),
                   seed=next_seed(), B=B_BOOT)
    roi["hit_rate"] = float(sub["y"].mean())
    roi["mean_ask"] = float(sub["ask"].mean())
    roi["n_games"] = int(sub["gid"].nunique())
    roi["n_dates"] = int(sub["date_et"].nunique())
    rec = add_roi_test(
        f"{fold}|{cell}|{model}|{trigger}|roi", family, fold, cell, model, "roi", roi,
        extra={"hit_rate": roi["hit_rate"], "mean_ask": roi["mean_ask"],
               "n_dates": roi["n_dates"], "n_games": roi["n_games"]})
    return rec


def run_hist_folds(hist: pd.DataFrame):
    log("running historical F1/F2 walk-forward ...")
    fold_out = {}
    fold_models = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr_seasons, te_season = fold["train"], fold["test"]
        pm = compute_pull_map(hist[hist["season"].isin(tr_seasons)])
        hfold = attach_ctx(hist, pm)
        fout = {"fold": fname, "train_seasons": tr_seasons, "test_season": te_season,
                "pull_map_summary": pm["summaries"], "pull_high_threshold": pm["high_pull_thr"],
                "cells": {}}
        for cell in HIST_CELLS:
            tr = side_panel(hfold[hfold["season"].isin(tr_seasons)], cell)
            te = side_panel(hfold[hfold["season"] == te_season], cell)
            if len(tr) < MIN_CELL_N or len(te) < MIN_CELL_N:
                fout["cells"][cell] = {"n_train": int(len(tr)), "n_test": int(len(te)), "insufficient": True}
                continue
            c_out = {"n_train": int(len(tr)), "n_test": int(len(te)),
                     "n_games_train": int(tr["gid"].nunique()), "n_games_test": int(te["gid"].nunique()),
                     "test_hit_rate": float(te["y"].mean()), "test_mean_ask": float(te["ask"].mean()),
                     "models": {}}
            preds_store = {}
            for vname, feats in VARIANTS.items():
                p, nf = fit_predict(tr, te, feats)
                preds_store[vname] = p
                bm = boot_two_metrics(te["y"].to_numpy(float), p, te["p_B1"].to_numpy(float),
                                      te["gid"].astype(str).to_numpy(), te["date_et"].astype(str).to_numpy(),
                                      seed=next_seed(), B=B_BOOT)
                c_out["models"][vname] = {
                    "n_features": nf, "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                    "ci_gid_brier": bm["ci_gid"]["d_brier"], "ci_date_brier": bm["ci_date"]["d_brier"],
                    "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                    "p_cons_brier": bm["p_cons"]["d_brier"], "p_cons_ll": bm["p_cons"]["d_ll"],
                    "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                    "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
                }
                add_score_test(f"{fname}|{cell}|{vname}|score", "hist_score", fname, cell, vname,
                               "brier_ll", bm)
            # trigger & model-edge ROI arms (real-vig closing asks po/pu; pregame ask proxy for live trigger)
            if cell in ("STAR_UNDER_ALL", "BENCH_OVER_ALL"):
                tmasks = trigger_masks(cell, te)
                for tname, mask in tmasks.items():
                    sub = te[mask].copy()
                    if len(sub) >= MIN_ROI_N:
                        rec = eval_roi_arm(sub, cell, tname, "hist_roi", fname, "TRIGGER_ONLY", 0)
                        if rec:
                            c_out.setdefault("roi_arms", {})[tname] = {
                                "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"],
                                "ci_date": rec["ci_date"], "hit_rate": rec["hit_rate"]}
                for vname in ("M_CORE", "M_CREATIVE"):
                    p = preds_store[vname]
                    edge = p > (te["ask"].to_numpy(float) + taker_fee(te["ask"].to_numpy(float))) + 0.02
                    for tname, mask in tmasks.items():
                        sub = te[mask & edge].copy()
                        if len(sub) >= MIN_ROI_N:
                            rec = eval_roi_arm(sub, cell, f"{tname}_EDGE02", "hist_roi", fname,
                                               vname, 0)
                            if rec:
                                c_out.setdefault("roi_arms", {})[f"{tname}_EDGE02_{vname}"] = {
                                    "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"],
                                    "ci_date": rec["ci_date"], "hit_rate": rec["hit_rate"]}
                # also all-row ROI at real-vig closing ask (no trigger)
                eval_roi_arm(te, cell, "ALL", "hist_roi", fname, "ALL", 0)
            fold_models[(fname, cell)] = (tr, te, preds_store)
            fout["cells"][cell] = c_out
            log(f"  {fname} {cell}: train={len(tr):,} test={len(te):,} "
                f"M_CORE dBrier={c_out['models']['M_CORE']['d_brier']:+.5f} "
                f"dLL={c_out['models']['M_CORE']['d_ll']:+.5f}")
        fold_out[fname] = fout

    # t2735u single-candidate WF tests
    t2735 = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr_seasons, te_season = fold["train"], fold["test"]
        pm = compute_pull_map(hist[hist["season"].isin(tr_seasons)])
        hfold = attach_ctx(hist, pm)
        t2735[fname] = {}
        for cell in ("STAR_UNDER_ALL", "BENCH_OVER_ALL"):
            tr = side_panel(hfold[hfold["season"].isin(tr_seasons)], cell)
            te = side_panel(hfold[hfold["season"] == te_season], cell)
            if len(tr) < MIN_CELL_N or len(te) < MIN_CELL_N:
                continue
            base_feats = BASE_FEATS + Q3_FEATS
            t2735[fname][cell] = {}
            for cand in T2735U_CANDIDATES:
                feats = base_feats + [cand]
                p, nf = fit_predict(tr, te, feats)
                bm = boot_two_metrics(te["y"].to_numpy(float), p, te["p_B1"].to_numpy(float),
                                      te["gid"].astype(str).to_numpy(), te["date_et"].astype(str).to_numpy(),
                                      seed=next_seed(), B=B_BOOT)
                t2735[fname][cell][cand] = {
                    "n": int(bm["n"]), "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                    "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                    "p_cons_ll": bm["p_cons"]["d_ll"],
                }
                add_score_test(f"{fname}|{cell}|T2735U_{cand}|score", "t2735u", fname, cell,
                               f"T2735U_{cand}", "brier_ll", bm)
    return fold_out, t2735


# ===========================================================================
# 4. F3 Dec-2026 real Kalshi panel + prior features + PBP Q3 margin
# ===========================================================================
def build_f3_panel(hist: pd.DataFrame, hist_all_ctx: pd.DataFrame, pm_all: dict,
                   box: pd.DataFrame, box_games: pd.DataFrame, pbp_team: pd.DataFrame,
                   pbp_player: pd.DataFrame, res_map: dict):
    log("building Dec-2026 F3 NBA real Kalshi player-prop panel ...")
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y_yes_res": list(res_map.values())})
    con = duckdb.connect()
    con.register("res", res_df)
    cov = {}
    cov["quote_files"] = int(len(glob.glob(QUOTE_GLOB)))
    cov["quote_rows"] = int(con.execute(
        f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchone()[0])
    cov["quote_unique_legs"] = int(con.execute(
        f"SELECT count(DISTINCT ticker) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchone()[0])
    cov["quote_et_dates"] = int(con.execute(
        f"""SELECT count(DISTINCT CAST(timezone('America/New_York',
            CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE))
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)""").fetchone()[0])
    cov["results_finalized_binary"] = int(len(res_map))
    # settled NBA featured tickers / ET dates in Dec 2026
    dec_settled = con.execute(f"""
        SELECT q.ticker, any_value(q.sport) sport, any_value(q.series) series,
               any_value(q.game_start_utc) gst
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.game_start_utc IS NOT NULL
        GROUP BY q.ticker
    """).df()
    dec_settled["date"] = pd.to_datetime(dec_settled["gst"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    dec_settled = dec_settled[(dec_settled["date"] >= "2026-12-01") & (dec_settled["date"] <= "2026-12-31") &
                              ~dec_settled["date"].str.slice(5, 10).isin(NOV_EXCL)]
    nba_dec = dec_settled[(dec_settled["sport"] == "NBA") & (dec_settled["series"].isin(PROP_SERIES))]
    cov["settled_nba_dec_tickers"] = int(nba_dec["ticker"].nunique())
    cov["settled_nba_dec_et_dates"] = int(nba_dec["date"].nunique())
    cov["settled_nba_dec_games"] = int(dec_settled[dec_settled["sport"] == "NBA"]["ticker"].nunique())

    q = f"""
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
              AND minutes_to_tip > 5 AND minutes_to_tip < 400
              AND game_start_utc IS NOT NULL
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """
    entry = con.execute(q).df()
    entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31") &
                  ~entry["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry["ticker"] = entry["ticker"].astype(str)
    entry["side_l"] = entry["side"].astype(str).str.lower()
    for c in ["bid", "ask", "line", "proj_minutes"]:
        entry[c] = pd.to_numeric(entry[c], errors="coerce")
    entry = entry.merge(res_df, on="ticker", how="inner")
    entry = entry[entry["y_yes_res"].notna()].copy()
    # pivot yes/no sides on ticker
    yes = entry[entry["side_l"] == "yes"].rename(columns={"bid": "yes_bid", "ask": "yes_ask"}).copy()
    no = entry[entry["side_l"] == "no"].rename(columns={"bid": "no_bid", "ask": "no_ask"}).copy()
    x = yes[["ticker", "series", "line", "player", "team", "game_key", "game_id", "date",
             "minutes_to_tip", "yes_bid", "yes_ask", "proj_minutes", "y_yes_res"]].merge(
        no[["ticker", "no_bid", "no_ask"]], on="ticker", how="inner")
    x = x[(x["yes_ask"] > 0) & (x["yes_ask"] < 1) & (x["no_ask"] > 0) & (x["no_ask"] < 1) &
          (x["yes_ask"] - x["yes_bid"] >= 0) & (x["yes_ask"] - x["yes_bid"] <= SPREAD_MAX + 1e-9) &
          (x["no_ask"] - x["no_bid"] >= 0) & (x["no_ask"] - x["no_bid"] <= SPREAD_MAX + 1e-9)].copy()
    x["mid_yes"] = (x["yes_bid"] + x["yes_ask"]) / 2.0
    x["mid_no"] = (x["no_bid"] + x["no_ask"]) / 2.0
    x["market"] = x["series"].map(SERIES_STAT)
    x["team_n"] = x["team"].map(norm_team)
    x["nn"] = x["player"].map(norm_name)

    # KXNBASPREAD pregame abs spread near T-60 per game_id
    sp = con.execute(f"""
        WITH s AS (
            SELECT ticker, game_id, line, bid, ask,
                   ROW_NUMBER() OVER (PARTITION BY ticker
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series='KXNBASPREAD' AND pregame AND ask_valid
              AND line IS NOT NULL AND game_id IS NOT NULL AND minutes_to_tip > 5
        )
        SELECT ticker, game_id, line FROM s WHERE rn = 1
    """).df()
    if len(sp):
        sp["fav_raw"] = sp["ticker"].str.split("-").str[-1].str.replace(r"[0-9]+$", "", regex=True)
        sp["fav_team"] = sp["fav_raw"].map(norm_team)
        sp["line"] = pd.to_numeric(sp["line"], errors="coerce")
        spg = (sp.groupby("game_id", as_index=False)
               .agg(abs_spread=("line", "max")))
        fav = (sp.sort_values("line", ascending=False).drop_duplicates("game_id")
               [["game_id", "fav_team"]])
        spg = spg.merge(fav, on="game_id", how="left")
    else:
        spg = pd.DataFrame(columns=["game_id", "abs_spread", "fav_team"])
    con.close()

    # map to box player-game (ET date + game_id + normalized name, fallback date+name+team)
    bmap = {}
    bmap2 = {}
    if len(box):
        for r in box.itertuples(index=False):
            bmap.setdefault((str(r.gid), r.nn), r)
            bmap2.setdefault((str(r.date_et), r.nn, norm_team(r.team)), r)
    rows = []
    n_unmatched = n_dnp = 0
    for r in x.itertuples(index=False):
        br = bmap.get((str(r.game_id), r.nn))
        if br is None:
            br = bmap2.get((str(r.date), r.nn, r.team_n))
        if br is None:
            n_unmatched += 1
            continue
        if int(getattr(br, "played", 0)) != 1:
            n_dnp += 1
            continue
        rows.append(dict(
            gid=str(br.gid), pid=str(br.pid), date=str(r.date), season="2026-27",
            ticker=str(r.ticker), series=str(r.series), market=str(r.market),
            line=float(r.line), player=str(r.player), nn=norm_name(r.player), team=norm_team(r.team),
            team_n=norm_team(br.team), opp_n=norm_team(getattr(r, "team", "")),  # overwritten below
            game_key=str(r.game_key), game_id=str(r.game_id),
            y_yes=float(r.y_yes_res), yes_bid=float(r.yes_bid), yes_ask=float(r.yes_ask),
            no_bid=float(r.no_bid), no_ask=float(r.no_ask),
            mid_yes=float(r.mid_yes), mid_no=float(r.mid_no),
            minutes_to_tip=float(r.minutes_to_tip), proj_minutes=float(r.proj_minutes) if pd.notna(r.proj_minutes) else np.nan,
            starter=int(getattr(br, "starter", 0)),
            box_min=float(getattr(br, "min", 0.0)),
            posg=str(getattr(br, "posg", "")),
        ))
    f3 = pd.DataFrame(rows)
    cov.update({
        "entry_tickers_paired": int(x["ticker"].nunique()),
        "unmatched_box": int(n_unmatched),
        "dnp_excluded": int(n_dnp),
        "matched_box": int(len(f3)),
    })
    if len(f3) == 0:
        return f3, cov, spg

    # opponent from pbp_team / box team pair: use parsed PBP team rows to get opp and home flag
    if len(pbp_team):
        pt = pbp_team[["gid", "team", "opp", "hr"]].drop_duplicates(["gid", "team"]).copy()
        pt["gid"] = pt["gid"].astype(str)
        f3["gid"] = f3["gid"].astype(str)
        f3 = f3.drop(columns=["opp_n"], errors="ignore").merge(
            pt.rename(columns={"team": "team_n", "opp": "opp_n", "hr": "hr_pbp"}),
            on=["gid", "team_n"], how="left")
        f3["home_flag"] = pd.to_numeric(f3["hr_pbp"], errors="coerce").fillna(0.0)
    else:
        f3["opp_n"] = ""
        f3["home_flag"] = 0.0

    # prior player features from 2025-26 only (causal)
    h25 = hist[hist["season"] == "2025-26"].copy()
    p25 = h25.drop_duplicates(["gid", "pid"])
    pmin = p25.groupby("nn")["min_actual"].agg(["mean", "std", "count"])
    pmin_fr = p25.assign(lt24=(p25["min_actual"] < 24).astype(float)).groupby("nn")["lt24"].mean()
    pstat = h25.groupby(["nn", "stat"])["actual"].agg(["mean", "std", "count"])
    pm_map = {k: float(v) for k, v in pmin["mean"].items()}
    psd_map = {k: float(v) for k, v in pmin["std"].fillna(0).items()}
    plt24_map = {k: float(v) for k, v in pmin_fr.items()}
    stat_mean_map = {(k[0], k[1]): float(v) for k, v in pstat["mean"].items()}
    stat_sd_map = {(k[0], k[1]): float(v) for k, v in pstat["std"].fillna(0).items()}
    f3["prior_min"] = f3["nn"].map(pm_map)
    f3["prior_min_sd"] = f3["nn"].map(psd_map)
    f3["prior_pct_min24"] = f3["nn"].map(plt24_map)
    f3["min_mean"] = f3["prior_min"].fillna(pd.Series(np.where(f3["starter"] == 1, 30.0, 20.0), index=f3.index))
    f3["min_sd"] = f3["prior_min_sd"].fillna(5.0)
    f3["pct_min24"] = f3["prior_pct_min24"].fillna(0.5)
    f3["p_min_lt24"] = f3["pct_min24"]
    f3["star"] = ((f3["starter"] == 1) & (f3["min_mean"] >= 28.0)).astype(float)
    f3["bench_rot"] = ((f3["starter"] == 0) & (f3["min_mean"] >= 15.0)).astype(float)
    f3["mean_stat_prior"] = [stat_mean_map.get((nn, st), np.nan) for nn, st in zip(f3["nn"], f3["market"])]
    f3["sd_stat_prior"] = [stat_sd_map.get((nn, st), np.nan) for nn, st in zip(f3["nn"], f3["market"])]
    f3["sd_stat"] = f3["sd_stat_prior"].fillna(3.0).clip(lower=0.5)
    f3["z_mean"] = ((f3["line"] - f3["mean_stat_prior"]) / f3["sd_stat"]).fillna(0.0)
    f3["abs_spread"] = f3["game_id"].map(spg.set_index("game_id")["abs_spread"]) if len(spg) else np.nan
    f3["abs_spread"] = pd.to_numeric(f3["abs_spread"], errors="coerce").fillna(9.0)
    fav_map = spg.set_index("game_id")["fav_team"].to_dict() if len(spg) else {}
    f3["fav_team"] = f3["game_id"].map(fav_map)
    f3["team_spread"] = np.where(f3["team_n"] == f3["fav_team"], f3["abs_spread"], -f3["abs_spread"])
    # team prior context from 2025-26 team-games (causal)
    tm25 = p25.groupby("team_n")[["blowout_rate_prior", "t_garbage_game", "t_blowout_game", "pace_game"]].mean()
    for c in ["blowout_rate_prior", "t_garbage_game", "t_blowout_game", "pace_game"]:
        f3[c] = f3["team_n"].map(tm25[c]).fillna(float(hist[c].median()))
    f3["rest_days"] = 2.0
    f3["b2b"] = 0.0
    f3["blowout_sens"] = 0.0
    for st in STATS:
        f3[f"stat_{st}"] = (f3["market"] == st).astype(float)

    # join PBP Q3 margin + player Q3 stats
    if len(pbp_team):
        pt2 = pbp_team[["gid", "team", "margin_q3", "q3_home", "q3_away"]].drop_duplicates(["gid", "team"]).copy()
        pt2["gid"] = pt2["gid"].astype(str)
        f3 = f3.merge(pt2.rename(columns={"team": "team_n"}), on=["gid", "team_n"], how="left")
    if "margin_q3" not in f3.columns:
        f3["margin_q3"] = np.nan
    if len(pbp_player):
        pp = pbp_player[["gid", "pid", "q3_pts", "q3_reb", "q3_ast", "q3_tpm", "q3_min", "q4_min"]].copy()
        pp["gid"] = pp["gid"].astype(str)
        pp["pid"] = pp["pid"].astype(str)
        f3["gid"] = f3["gid"].astype(str)
        f3["pid"] = f3["pid"].astype(str)
        f3 = f3.merge(pp, on=["gid", "pid"], how="left")
    else:
        for c in ["q3_pts", "q3_reb", "q3_ast", "q3_tpm", "q3_min", "q4_min"]:
            f3[c] = np.nan
    f3["garbage_secs"] = 0.0
    f3["blowout_sens"] = 0.0
    f3["pct_min24"] = f3["pct_min24"].fillna(0.5)
    f3["home_flag"] = pd.to_numeric(f3["home_flag"], errors="coerce").fillna(0.0)

    # main line per (date, game_key, series, pid)
    f3["d50"] = (f3["mid_yes"] - 0.5).abs()
    main = (f3.sort_values(["date", "game_key", "series", "pid", "d50", "line", "ticker"])
            .groupby(["date", "game_key", "series", "pid"], sort=False).head(1)
            [["date", "game_key", "series", "pid", "line"]]
            .rename(columns={"line": "main_line"}))
    f3 = f3.merge(main, on=["date", "game_key", "series", "pid"], how="left")
    f3["is_main"] = (f3["line"] == f3["main_line"]).astype(int)

    # attach team-coach pull context
    f3 = attach_ctx(f3, pm_all)
    # ET audit: quote date vs box date vs pbp date
    bdate = box_games.set_index("gid")["date_et"].to_dict() if len(box_games) else {}
    f3["box_date"] = f3["gid"].map(bdate)
    et_mismatch_box = int((f3["box_date"].notna() & (f3["box_date"].astype(str) != f3["date"].astype(str))).sum())
    pdate = pbp_team.drop_duplicates("gid").set_index("gid")["date_et"].to_dict() if len(pbp_team) else {}
    f3["pbp_date"] = f3["gid"].map(pdate)
    et_mismatch_pbp = int((f3["pbp_date"].notna() & (f3["pbp_date"].astype(str) != f3["date"].astype(str))).sum())
    cov.update({
        "featured_tickers": int(f3["ticker"].nunique()),
        "featured_rows": int(len(f3)),
        "featured_et_dates": int(f3["date"].nunique()),
        "featured_games": int(f3["gid"].nunique()),
        "featured_date_range": [str(f3["date"].min()), str(f3["date"].max())],
        "main_line_rows": int(f3["is_main"].sum()),
        "margin_q3_match_share": float(f3["margin_q3"].notna().mean()),
        "et_mismatch_quote_vs_box": et_mismatch_box,
        "et_mismatch_quote_vs_pbp": et_mismatch_pbp,
        "translated_main_fair_used": 0,
    })
    log(f"F3 matched rows={len(f3):,}, tickers={cov['featured_tickers']:,}, dates={cov['featured_et_dates']}, "
        f"games={cov['featured_games']}, main={cov['main_line_rows']:,}, "
        f"q3_match={cov['margin_q3_match_share']:.3f}, unmatched={n_unmatched}, dnp={n_dnp}")

    # expand to side rows with mid/ask/y for formal cells
    sides = []
    for side in ("yes", "no"):
        z = f3.copy()
        z["side"] = side
        if side == "yes":
            z["ask"] = z["yes_ask"]
            z["bid"] = z["yes_bid"]
            z["p_market_mid"] = z["mid_yes"]
            z["y"] = z["y_yes"]
        else:
            z["ask"] = z["no_ask"]
            z["bid"] = z["no_bid"]
            z["p_market_mid"] = z["mid_no"]
            z["y"] = 1.0 - z["y_yes"]
        z["p_B1"] = np.clip(z["p_market_mid"].astype(float), 1e-4, 1 - 1e-4)
        z["cost"] = z["ask"].astype(float) + taker_fee(z["ask"].to_numpy(float))
        z["profit"] = z["y"].astype(float) - z["cost"]
        z["date_et"] = z["date"].astype(str)
        sides.append(z)
    f3_side = pd.concat(sides, ignore_index=True)
    return f3_side, cov, spg


def f3_cell_panel(f3_side: pd.DataFrame, cell: str) -> pd.DataFrame:
    if cell.startswith("STAR_UNDER"):
        mask = (f3_side["star"] == 1) & (f3_side["side"] == "no") & f3_side["is_main"].eq(1) & \
               f3_side["ask"].between(0.35, 0.70)
    else:
        mask = (f3_side["bench_rot"] == 1) & (f3_side["side"] == "yes") & f3_side["is_main"].eq(1) & \
               f3_side["ask"].between(0.35, 0.70)
    if cell.endswith("_PTS"):
        mask = mask & (f3_side["market"] == "pts")
    return f3_side[mask].copy()


def train_final_models(hist: pd.DataFrame, pm_all: dict):
    h = attach_ctx(hist, pm_all)
    models = {}
    for cell in F3_CELLS:
        tr = side_panel(h, cell)
        models[cell] = {}
        if len(tr) < MIN_CELL_N:
            continue
        for vname, feats in VARIANTS.items():
            fs = [f for f in feats if f in tr.columns]
            X = tr[fs].apply(pd.to_numeric, errors="coerce").to_numpy(float)
            mdl = FB.OffsetLogit(C=C_MODEL).fit(X, tr["y"].to_numpy(float),
                                                logit(tr["p_B1"].to_numpy(float)))
            models[cell][vname] = (mdl, fs)
    return models


def predict_f3(df: pd.DataFrame, models: dict, cell: str):
    out = {}
    for vname, (mdl, fs) in models.get(cell, {}).items():
        X = df[[f for f in fs if f in df.columns]].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        if X.shape[1] != len(fs):
            # keep column order, fill missing with NaN (OffsetLogit medians handle)
            X = np.column_stack([
                pd.to_numeric(df[f], errors="coerce").to_numpy(float) if f in df.columns
                else np.full(len(df), np.nan) for f in fs])
        out[vname] = mdl.predict(X, logit(df["p_B1"].to_numpy(float)))
    return out


def run_f3_eval(f3_side: pd.DataFrame, models: dict):
    log("evaluating F3 Dec-2026 real Kalshi asks/mids ...")
    out = {"cells": {}, "score_tests": []}
    primary_rows = []
    for cell in F3_CELLS:
        sub = f3_cell_panel(f3_side, cell)
        if len(sub) < MIN_CELL_N:
            out["cells"][cell] = {"n": int(len(sub)), "insufficient": True}
            continue
        preds = predict_f3(sub, models, cell)
        c_out = {
            "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
            "n_dates": int(sub["date_et"].nunique()),
            "dates": [str(sub["date_et"].min()), str(sub["date_et"].max())],
            "hit_rate": float(sub["y"].mean()), "mean_ask": float(sub["ask"].mean()),
            "mean_mid": float(sub["p_market_mid"].mean()),
            "models": {},
        }
        sub = sub.copy()
        for vname, p in preds.items():
            sub[f"p_{vname}"] = p
            if cell == "STAR_UNDER_ALL" and vname == "M_CORE":
                pass
            bm = boot_two_metrics(sub["y"].to_numpy(float), p, sub["p_B1"].to_numpy(float),
                                  sub["gid"].astype(str).to_numpy(),
                                  sub["date_et"].astype(str).to_numpy(),
                                  seed=next_seed(), B=B_BOOT)
            c_out["models"][vname] = {
                "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                "ci_gid_brier": bm["ci_gid"]["d_brier"], "ci_date_brier": bm["ci_date"]["d_brier"],
                "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                "p_cons_brier": bm["p_cons"]["d_brier"], "p_cons_ll": bm["p_cons"]["d_ll"],
                "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
            }
            add_score_test(f"F3|{cell}|{vname}|score", "f3_score", "F3", cell, vname,
                           "brier_ll", bm, extra={"n_dates": int(sub["date_et"].nunique())})
        # ROI trigger arms + all rows
        tmasks = trigger_masks(cell, sub)
        for tname, mask in tmasks.items():
            for vname in ("M_CORE", "M_CREATIVE"):
                p = sub[f"p_{vname}"].to_numpy(float)
                edge = p > (sub["ask"].to_numpy(float) + taker_fee(sub["ask"].to_numpy(float))) + 0.02
                for tag, m2 in ((tname, mask), (f"{tname}_EDGE02", mask & edge)):
                    s2 = sub[m2].copy()
                    if len(s2) >= MIN_ROI_N:
                        roi = boot_roi(s2["profit"].to_numpy(float), s2["cost"].to_numpy(float),
                                       s2["gid"].astype(str).to_numpy(),
                                       s2["date_et"].astype(str).to_numpy(), seed=next_seed(), B=B_BOOT)
                        roi["hit_rate"] = float(s2["y"].mean())
                        roi["mean_ask"] = float(s2["ask"].mean())
                        roi["n_dates"] = int(s2["date_et"].nunique())
                        roi["n_games"] = int(s2["gid"].nunique())
                        rec = add_roi_test(f"F3|{cell}|{vname}|{tag}|roi", "f3_roi", "F3", cell,
                                           vname, "roi", roi,
                                           extra={"hit_rate": roi["hit_rate"], "mean_ask": roi["mean_ask"],
                                                  "n_dates": roi["n_dates"], "n_games": roi["n_games"],
                                                  "ask_proxy_note": "pregame T-60 ask; live in-game prop quote absent"})
                        c_out.setdefault("roi_arms", {})[f"{vname}|{tag}"] = {
                            "n": rec["n"], "roi": rec["roi"], "hit_rate": rec["hit_rate"],
                            "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"],
                            "n_dates": rec["n_dates"]}
        # all-row ROI (no trigger, model edge)
        for vname in ("M_CORE", "M_CREATIVE"):
            p = sub[f"p_{vname}"].to_numpy(float)
            edge = p > (sub["ask"].to_numpy(float) + taker_fee(sub["ask"].to_numpy(float))) + 0.02
            s2 = sub[edge].copy()
            if len(s2) >= MIN_ROI_N:
                roi = boot_roi(s2["profit"].to_numpy(float), s2["cost"].to_numpy(float),
                               s2["gid"].astype(str).to_numpy(), s2["date_et"].astype(str).to_numpy(),
                               seed=next_seed(), B=B_BOOT)
                roi["hit_rate"] = float(s2["y"].mean())
                roi["mean_ask"] = float(s2["ask"].mean())
                roi["n_dates"] = int(s2["date_et"].nunique())
                roi["n_games"] = int(s2["gid"].nunique())
                rec = add_roi_test(f"F3|{cell}|{vname}|ALL_EDGE02|roi", "f3_roi", "F3", cell,
                                   vname, "roi", roi,
                                   extra={"hit_rate": roi["hit_rate"], "mean_ask": roi["mean_ask"],
                                          "n_dates": roi["n_dates"], "n_games": roi["n_games"]})
                c_out.setdefault("roi_arms", {})[f"{vname}|ALL_EDGE02"] = {
                    "n": rec["n"], "roi": rec["roi"], "hit_rate": rec["hit_rate"],
                    "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"], "n_dates": rec["n_dates"]}
        out["cells"][cell] = c_out
        if cell in ("STAR_UNDER_ALL", "BENCH_OVER_ALL") and "p_M_CORE" in sub.columns:
            z = sub[["ticker", "side", "gid", "date_et", "y", "p_market_mid", "p_M_CORE"]].copy()
            z["cell"] = cell
            primary_rows.append(z)
        log(f"  F3 {cell}: n={len(sub)} dates={c_out['n_dates']} "
            f"M_CORE dBrier={c_out['models']['M_CORE']['d_brier']:+.5f} "
            f"dLL={c_out['models']['M_CORE']['d_ll']:+.5f}")
    prim = pd.concat(primary_rows, ignore_index=True) if primary_rows else pd.DataFrame()
    if len(prim):
        prim = prim.drop_duplicates(["ticker", "side"])
    out["primary_rows"] = prim
    return out


# ===========================================================================
# 5. Maker fill-conditional diagnostic on shadow_sim + maker_fill_simulator
# ===========================================================================
def run_maker_sim(f3_side: pd.DataFrame):
    log("=== maker fill-conditional sim (shadow_sim + maker_fill_simulator) ===")
    if not SHADOW_SIM.exists():
        return {"error": "shadow_sim_missing", "shadow_cache_rows": 0, "shadow_dates": []}
    try:
        spec = importlib.util.spec_from_file_location("maker_sim_fbq590", str(MAKER_SIM))
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        return {"error": str(e), "shadow_cache_rows": 0, "shadow_dates": []}
    sh["slate_date"] = sh["slate_date"].astype(str)
    sh["gid"] = sh["gid"].astype(str)
    sh["side"] = sh["side"].astype(str).str.lower()
    sh = sh[(sh["sport"] == "NBA") & (sh["series"].isin(PROP_SERIES)) & sh["side"].isin(["yes", "no"]) &
            (pd.to_numeric(sh["spread"], errors="coerce") <= SPREAD_MAX + 1e-6)].copy()
    dates = sorted(sh["slate_date"].dropna().unique().tolist())
    cols = [c for c in ["ticker", "side", "gid", "date_et", "ask", "p_market_mid", "star", "bench_rot",
                        "is_main", "market", "lead_b16", "lead_b18", "lead_b20", "b16", "b18", "b20",
                        "high_pull", "coach_pull_rate", "margin_q3", "p_M_CORE", "p_M_CREATIVE"]
            if c in f3_side.columns]
    f3m = f3_side[cols].copy()
    f3m["side"] = f3m["side"].astype(str).str.lower()
    base = sh.merge(f3m, on=["ticker", "side"], how="inner", suffixes=("", "_f3"))
    if len(base) == 0:
        return {"shadow_cache_rows": int(len(sh)), "nba_rows": int(len(sh)), "shadow_dates": dates,
                "cells": {}, "note": "no ticker/side overlap with F3 panel"}
    base["date_et"] = base["date_et"].fillna(base["slate_date"])
    base["hit"] = pd.to_numeric(base["hit"], errors="coerce").fillna(0).astype(float)
    base["ask"] = pd.to_numeric(base["ask"], errors="coerce")
    base["gid"] = base["gid"].astype(str)
    base["slate_date"] = base["date_et"].astype(str)
    # cells
    masks = {
        "STAR_UNDER_MAIN_35_70": (base["star"] == 1) & (base["side"] == "no") & (base["is_main"] == 1) & base["ask"].between(0.35, 0.70),
        "BENCH_OVER_MAIN_35_70": (base["bench_rot"] == 1) & (base["side"] == "yes") & (base["is_main"] == 1) & base["ask"].between(0.35, 0.70),
        "STAR_UNDER_LEAD_B16": (base["star"] == 1) & (base["side"] == "no") & (base["is_main"] == 1) & (base["lead_b16"] == 1),
        "BENCH_OVER_ABS_B16": (base["bench_rot"] == 1) & (base["side"] == "yes") & (base["is_main"] == 1) & (base["b16"] == 1),
        "ALL_NBA_PROPS_35_70": base["ask"].between(0.35, 0.70),
    }
    cells = {}
    for name, mask in masks.items():
        sub = base[mask].copy()
        if len(sub) == 0:
            cells[name] = {"n": 0, "insufficient": True}
            continue
        co = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
              "n_dates": int(sub["slate_date"].nunique())}
        for tag, lim, fill in (("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")):
            try:
                st = ms.cell_stats(sub, lim, fill, B=B_BOOT, seed=next_seed(), include_date=True)
            except Exception as e:
                co[tag] = {"error": str(e)}
                continue
            if st is None:
                continue
            pt = st["point"]
            co[tag] = {
                "n_fill": pt.get("n_fill"), "fill_rate": pt.get("fill_rate"),
                "y_all": pt.get("y_all"), "y_fill": pt.get("y_fill"),
                "adverse_vs_all": pt.get("adverse_vs_all"),
                "realized_minus_ask": pt.get("realized_minus_ask"),
                "roi_fill_ceil": pt.get("roi_fill_ceil"),
                "ci_gid_roi": st.get("ci_gid", {}).get("roi_fill_ceil"),
                "ci_date_roi": st.get("ci_date", {}).get("roi_fill_ceil"),
                "ci_gid_as": st.get("ci_gid", {}).get("adverse_vs_all"),
                "ci_date_as": st.get("ci_date", {}).get("adverse_vs_all"),
            }
            if tag == "bid" and int(pt.get("n_fill") or 0) >= MIN_ROI_N:
                TESTS.append({
                    "id": f"MAKER|{name}|bid|roi_fill", "kind": "roi", "family": "maker",
                    "fold": "F3", "cell": name, "model": "MAKER", "metric": "roi_fill",
                    "n": int(pt.get("n_fill") or 0), "roi": pt.get("roi_fill_ceil"),
                    "ci_gid": co[tag]["ci_gid_roi"], "ci_date": co[tag]["ci_date_roi"],
                    "p_raw": max([x for x in [st.get("ci_gid", {}).get("p_roi_fill_pos"),
                                              st.get("ci_date", {}).get("p_roi_fill_pos")]
                                  if x is not None] or [None]) if st else None,
                    "n_dates": int(sub["slate_date"].nunique()),
                })
        cells[name] = co
    return {"shadow_cache_rows": int(len(sh)), "nba_rows": int(len(sh)), "matched_rows": int(len(base)),
            "shadow_dates": dates, "cells": cells,
            "note": "maker_fill_simulator.standardize_shadow_cache + cell_stats on fbq404_work/shadow_sim.parquet; "
                    "strict min ask <= L at bid and bid+1c; B=2000 gid/date bootstrap; shadow dates <15 => diagnostic only."}


# ===========================================================================
# 6. Mechanism: Q4 minutes / remaining scoring by Q3 margin & team pull regime
# ===========================================================================
def run_mechanism(hist: pd.DataFrame, f3_side: pd.DataFrame, pbp_team: pd.DataFrame,
                  pbp_player: pd.DataFrame, box: pd.DataFrame, pm_25: dict, pm_all: dict):
    log("building Q3-end blowout mechanism tables from PBP player minutes ...")
    out = {}
    if len(pbp_player) == 0:
        return {"error": "no_pbp_player"}
    # 2025-26: fs_nba_base dedup player-game (min/actual/starter/prior min) + pbp_player
    h25 = hist[hist["season"] == "2025-26"].copy()
    pts25 = h25[h25["stat"] == "pts"].copy()
    pg25 = pts25.drop_duplicates(["gid", "pid"])[
        ["gid", "pid", "nn", "team_n", "starter", "min_mean", "min_actual", "actual",
         "margin_actual", "starter_pf"]].copy()
    pg25["star"] = ((pg25["starter_pf"] == 1) & (pg25["min_mean"] >= 28)).astype(float)
    pg25["bench_rot"] = ((pg25["starter_pf"] == 0) & (pg25["min_mean"] >= 15)).astype(float)
    pt25 = pbp_team[pbp_team["season"] == "2025-26"][["gid", "team", "margin_q3"]].drop_duplicates(["gid", "team"])
    pt25 = pt25.rename(columns={"team": "team_n", "margin_q3": "margin_q3_pbp"})
    pp = pbp_player[["gid", "pid", "q3_pts", "q4_min", "q3_min"]].copy()
    pp["gid"] = pp["gid"].astype(str)
    pp["pid"] = pp["pid"].astype(str)
    m25 = pg25.merge(pp, on=["gid", "pid"], how="inner").merge(pt25, on=["gid", "team_n"], how="left")
    m25["abs_margin_q3"] = m25["margin_q3_pbp"].abs()
    m25["lead_b16"] = m25["margin_q3_pbp"] >= 16
    m25["high_pull"] = m25["team_n"].map(pm_25["rates16"]).fillna(pm_25["global16"]) > pm_25["high_pull_thr"]
    m25["remaining_pts"] = m25["actual"] - m25["q3_pts"]
    out["games_2025_26_joined"] = int(m25["gid"].nunique())
    out["players_2025_26_joined"] = int(len(m25))

    def bucket(x):
        if not np.isfinite(x):
            return "unknown"
        x = abs(x)
        if x < 9:
            return "0-8"
        if x < 16:
            return "9-15"
        if x < 18:
            return "16-17"
        if x < 20:
            return "18-19"
        if x < 22:
            return "20-21"
        return "22+"

    m25["margin_bucket"] = m25["margin_q3_pbp"].map(bucket)
    mech = {}
    for role_col in ("star", "bench_rot"):
        z = m25[m25[role_col] == 1].copy()
        if len(z) == 0:
            continue
        by_b = z.groupby("margin_bucket").agg(
            n=("q4_min", "count"), q4_min=("q4_min", "mean"), q3_pts=("q3_pts", "mean"),
            rem_pts=("remaining_pts", "mean"), total_pts=("actual", "mean")).reset_index()
        by_b["margin_bucket"] = pd.Categorical(by_b["margin_bucket"],
                                               ["0-8", "9-15", "16-17", "18-19", "20-21", "22+"], ordered=True)
        by_b = by_b.sort_values("margin_bucket")
        mech["role_" + role_col] = {
            "by_margin_bucket_2025_26": by_b.to_dict("records"),
        }
        # high vs low team pull regime at |margin|>=16
        z16 = z[z["abs_margin_q3"] >= 16].copy()
        if len(z16):
            for col in ("q4_min", "remaining_pts", "actual"):
                d = boot_diff_means(z16[col].fillna(0).to_numpy(float),
                                    z16["high_pull"].astype(float).to_numpy(),
                                    z16["gid"].astype(str).to_numpy(),
                                    z16["gid"].astype(str).to_numpy(),
                                    seed=next_seed(), B=B_BOOT)
                mech["role_" + role_col].setdefault("abs_margin_ge16_highpull_vs_low", {})[col] = {
                    "n_high": d["n_high"], "n_low": d["n_low"], "mean_high": d["mean_high"],
                    "mean_low": d["mean_low"], "delta": d["delta"], "ci_gid": d["ci_gid"]}
    # 2026-27 F3 / box + PBP mechanism (game-level rows)
    if len(f3_side):
        f3g = f3_side.drop_duplicates(["gid", "pid"]).copy()
        if "q4_min" in f3g.columns and f3g["q4_min"].notna().any():
            f3g["remaining_pts"] = f3g["box_min"] * 0  # not enough per-stat final actual; skip
            f3g["margin_bucket"] = f3g["margin_q3"].map(bucket)
            mech_27 = {}
            for role_col in ("star", "bench_rot"):
                z = f3g[f3g[role_col] == 1].copy()
                if len(z) == 0:
                    continue
                by_b = z.groupby("margin_bucket").agg(n=("q4_min", "count"),
                                                      q4_min=("q4_min", "mean")).reset_index()
                mech_27["role_" + role_col] = {"by_margin_bucket": by_b.to_dict("records")}
            out["mechanism_2026_27_f3"] = mech_27
    out["mechanism_2025_26"] = mech
    return out


# ===========================================================================
# 7. Supplementary PBP Q3-stat arm (2025-26 train -> F3)
# ===========================================================================
def run_pbp_q3_arm(hist: pd.DataFrame, f3_side: pd.DataFrame, pm_25: dict):
    log("running supplementary PBP Q3-stat arm (train 2025-26 -> F3) ...")
    h25 = hist[hist["season"] == "2025-26"].copy()
    # attach q3 player stats to hist via merge outside? We need pbp_player; pass via global? use already joined hist q3 columns
    if "q3_pts" not in h25.columns:
        return {"skipped": "q3_player_stats_not_attached_to_hist"}
    feats = BASE_FEATS + Q3_FEATS + ["coach_pull_rate", "high_pull", "lead_b16_x_pull",
                                      "abs_b18_x_highpull", "q3_stat", "q3_stat_minus_line", "q3_min"]
    out = {"models": {}, "tests": []}
    for cell in ("STAR_UNDER_PTS", "BENCH_OVER_PTS"):
        tr_all = side_panel(attach_ctx(h25, pm_25), cell)
        if len(tr_all) < MIN_CELL_N:
            continue
        stcol = tr_all["stat"].str.lower()
        q3_lookup = {"pts": "q3_pts", "reb": "q3_reb", "ast": "q3_ast", "tpm": "q3_tpm"}
        tr_all["q3_stat"] = [float(r.__getattribute__(q3_lookup.get(st, "q3_pts"))) if pd.notna(getattr(r, q3_lookup.get(st, "q3_pts"), np.nan)) else np.nan
                             for r, st in zip(tr_all.itertuples(index=False), stcol)]
        tr_all["q3_stat_minus_line"] = tr_all["q3_stat"] - tr_all["line"]
        tr_all = tr_all[tr_all["q3_stat"].notna()].copy()
        if len(tr_all) < MIN_CELL_N:
            continue
        fs = [f for f in feats if f in tr_all.columns]
        mdl = FB.OffsetLogit(C=C_MODEL).fit(
            tr_all[fs].apply(pd.to_numeric, errors="coerce").to_numpy(float),
            tr_all["y"].to_numpy(float), logit(tr_all["p_B1"].to_numpy(float)))
        # F3
        f3c = f3_cell_panel(f3_side, cell).copy()
        if len(f3c) == 0:
            continue
        st = f3c["market"]
        f3c["q3_stat"] = [float(getattr(r, q3_lookup.get(s, "q3_pts"))) if pd.notna(getattr(r, q3_lookup.get(s, "q3_pts"), np.nan)) else np.nan
                          for r, s in zip(f3c.itertuples(index=False), st)]
        f3c["q3_stat_minus_line"] = f3c["q3_stat"] - f3c["line"]
        f3c = f3c[f3c["q3_stat"].notna()].copy()
        if len(f3c) < MIN_CELL_N:
            continue
        X = np.column_stack([
            pd.to_numeric(f3c[f], errors="coerce").to_numpy(float) if f in f3c.columns
            else np.full(len(f3c), np.nan) for f in fs])
        p = mdl.predict(X, logit(f3c["p_B1"].to_numpy(float)))
        bm = boot_two_metrics(f3c["y"].to_numpy(float), p, f3c["p_B1"].to_numpy(float),
                              f3c["gid"].astype(str).to_numpy(), f3c["date_et"].astype(str).to_numpy(),
                              seed=next_seed(), B=B_BOOT)
        out["models"][cell] = {"n_train": int(len(tr_all)), "n_f3": int(len(f3c)),
                               "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                               "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                               "p_cons_ll": bm["p_cons"]["d_ll"]}
        add_score_test(f"F3|{cell}|PBP_Q3_STATS|score", "supp_pbp_q3", "F3", cell,
                       "PBP_Q3_STATS", "brier_ll", bm,
                       extra={"note": "supplementary train=2025-26 only; no F1/F2; not gate-eligible"})
        # trigger ROI
        for tname, mask in trigger_masks(cell, f3c).items():
            edge = p > (f3c["ask"].to_numpy(float) + taker_fee(f3c["ask"].to_numpy(float)))
            for tag, m2 in ((tname, mask), (f"{tname}_EDGE", mask & edge)):
                s2 = f3c[m2].copy()
                if len(s2) < MIN_ROI_N:
                    continue
                roi = boot_roi(s2["profit"].to_numpy(float), s2["cost"].to_numpy(float),
                               s2["gid"].astype(str).to_numpy(), s2["date_et"].astype(str).to_numpy(),
                               seed=next_seed(), B=B_BOOT)
                roi["hit_rate"] = float(s2["y"].mean())
                roi["mean_ask"] = float(s2["ask"].mean())
                roi["n_dates"] = int(s2["date_et"].nunique())
                rec = add_roi_test(f"F3|{cell}|PBP_Q3_STATS|{tag}|roi", "supp_pbp_q3", "F3", cell,
                                   "PBP_Q3_STATS", "roi", roi,
                                   extra={"hit_rate": roi["hit_rate"], "n_dates": roi["n_dates"],
                                          "note": "supplementary train=2025-26 only; pregame ask proxy"})
                out.setdefault("roi", {})[f"{cell}|{tag}"] = {
                    "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"],
                    "ci_date": rec["ci_date"], "hit_rate": rec["hit_rate"], "n_dates": rec["n_dates"]}
    return out


# ===========================================================================
# 8. Multiplicity, gates, frozen evaluator, report, master append
# ===========================================================================
def apply_multiplicity():
    p = [t.get("p_raw") for t in TESTS]
    ok = [i for i, v in enumerate(p) if v is not None and np.isfinite(float(v))]
    pv = [float(p[i]) for i in ok]
    qbh = bh_adjust(pv) if pv else []
    qh = holm_adjust(pv) if pv else []
    for i, q in zip(ok, qbh):
        TESTS[i]["q_bh"] = float(q)
    for i, q in zip(ok, qh):
        TESTS[i]["q_holm"] = float(q)
    for fam in sorted({t.get("family") for t in TESTS}):
        idxs = [i for i, t in enumerate(TESTS) if t.get("family") == fam
                and t.get("p_raw") is not None and np.isfinite(float(t["p_raw"]))]
        if not idxs:
            continue
        qs = bh_adjust([float(TESTS[i]["p_raw"]) for i in idxs])
        for i, q in zip(idxs, qs):
            TESTS[i]["q_bh_family"] = float(q)
    return {
        "n_tests": len(TESTS),
        "n_with_p": len(pv),
        "n_bh_le_005": int(sum(1 for t in TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
        "n_holm_le_005": int(sum(1 for t in TESTS if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
        "n_family_bh_le_005": int(sum(1 for t in TESTS if t.get("q_bh_family") is not None and t["q_bh_family"] <= 0.05)),
    }


def compute_gates(cov, maker, live_prop_quotes_available=False):
    hist_score = [t for t in TESTS if t.get("family") in ("hist_score", "t2735u") and t.get("kind") == "score"]
    hist_pass = []
    for t in hist_score:
        if (t.get("q_bh") is not None and t["q_bh"] <= 0.05 and
                (t.get("d_brier") or 1) < 0 and (t.get("d_ll") or 1) < 0 and
                t.get("ci_gid_brier") and t["ci_gid_brier"][1] is not None and t["ci_gid_brier"][1] < 0 and
                t.get("ci_date_brier") and t["ci_date_brier"][1] is not None and t["ci_date_brier"][1] < 0 and
                t.get("ci_gid_ll") and t["ci_gid_ll"][1] is not None and t["ci_gid_ll"][1] < 0 and
                t.get("ci_date_ll") and t["ci_date_ll"][1] is not None and t["ci_date_ll"][1] < 0):
            hist_pass.append(t)
    key = lambda t: (t.get("cell"), t.get("model"))
    f1 = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2 = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched = sorted(f1 & f2)
    f3_score = [t for t in TESTS if t.get("family") == "f3_score"]
    f3_score_pass = []
    for t in f3_score:
        if (t.get("q_bh") is not None and t["q_bh"] <= 0.05 and
                (t.get("d_brier") or 1) < 0 and (t.get("d_ll") or 1) < 0 and
                t.get("ci_gid_brier") and t["ci_gid_brier"][1] is not None and t["ci_gid_brier"][1] < 0 and
                t.get("ci_date_brier") and t["ci_date_brier"][1] is not None and t["ci_date_brier"][1] < 0 and
                t.get("ci_gid_ll") and t["ci_gid_ll"][1] is not None and t["ci_gid_ll"][1] < 0 and
                t.get("ci_date_ll") and t["ci_date_ll"][1] is not None and t["ci_date_ll"][1] < 0):
            f3_score_pass.append(t)
    roi_pass = []
    for t in TESTS:
        if t.get("kind") != "roi":
            continue
        r = t.get("roi")
        cig = t.get("ci_gid") or [None, None]
        cid = t.get("ci_date") or [None, None]
        if (r is not None and r > 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05 and
                cig[0] is not None and cig[0] > 0 and cid[0] is not None and cid[0] > 0):
            roi_pass.append(t["id"])
    coverage_gate = bool(
        cov.get("quote_unique_legs", 0) >= 23000 and
        cov.get("quote_et_dates", 0) >= 15 and
        cov.get("results_finalized_binary", 0) >= 23000 and
        cov.get("featured_et_dates", 0) >= 15
    )
    hist_pass_bool = bool(matched)
    f3_mid_pass = bool(f3_score_pass)
    f3_roi_pass = bool(roi_pass)
    # No live in-game prop quotes locally: never certify a live-entry EDGE from pregame T-60 asks.
    EDGE = bool(live_prop_quotes_available and hist_pass_bool and f3_mid_pass and f3_roi_pass)
    DEPLOYABLE_FIX = bool(hist_pass_bool and (f3_mid_pass or False))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "hist_pass_F1": bool(f1), "hist_pass_F2": bool(f2), "hist_matched_pass": hist_pass_bool,
        "matched_hist_specs": [list(x) for x in matched[:20]],
        "n_hist_score_pass": len(hist_pass),
        "f3_kalshi_mid_pass": f3_mid_pass, "n_f3_score_pass": len(f3_score_pass),
        "f3_taker_roi_pass": f3_roi_pass, "n_f3_roi_pass": len(roi_pass),
        "coverage_gate": coverage_gate,
        "live_in_game_prop_quotes_available": live_prop_quotes_available,
        "maker_shadow_dates": len(maker.get("shadow_dates", []) or []),
        "note": ("EDGE requires live in-game prop ask quotes (absent locally) plus matched F1&F2 OOS "
                 "Brier+LogLoss improvement vs B1_market_close, F3 Kalshi-mid score pass, and positive F3 "
                 "real-ask taker ROI (clustered gid/date 95% CI >0, BH q<=0.05). Because no live in-game prop "
                 "quote exists locally, F3 uses pregame T-60 real Kalshi asks/mids as a labeled proxy, so no "
                 "live-entry EDGE can be certified. DEPLOYABLE_FIX = matched F1&F2 B1 pass AND F3 Kalshi-mid "
                 "score pass (Blindspots Pass 178 requires beating both baselines)."),
    }


def run_frozen_eval(prim: pd.DataFrame):
    log("=== frozen_evaluator + blind_recompute on primary F3 predictions ===")
    fsum = {"preds_rows": 0, "variant": "F3_MAIN_STAR_UNDER_BENCH_OVER_35_70_M_CORE"}
    blind = None
    tmp_csv = HERE / "_fbq590_tmp_preds.csv"
    tmp_claim = HERE / "_fbq590_tmp_claim.json"
    tmp_eval = HERE / "_fbq590_tmp_eval.json"
    try:
        if prim is None or len(prim) < 50:
            fsum["error"] = "insufficient_primary_rows"
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": prim["y"].astype(float).round().astype(int).to_numpy(),
            "p_market": prim["p_market_mid"].astype(float).to_numpy(),
            "p_model": prim["p_M_CORE"].astype(float).clip(1e-6, 1 - 1e-6).to_numpy(),
            "date": prim["date_et"].astype(str).to_numpy(),
            "gid": prim["gid"].astype(str).to_numpy(),
            "split": "F3_PREGAME_ASK_PROXY",
        })
        pdf = pdf[np.isfinite(pdf["p_market"]) & (pdf["p_market"] > 0) & (pdf["p_market"] < 1)].copy()
        fsum["preds_rows"] = int(len(pdf))
        if len(pdf) < 50:
            fsum["error"] = "insufficient_valid_rows"
            return fsum, blind
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", fsum["variant"],
               "--family", "fbq590_live_q3_blowout_coach_pull",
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
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "brier_model",
                                                           "brier_market", "log_loss"]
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
                blind = {k: bj.get(k) for k in ["result", "tol", "n_recomputed", "split",
                                                "comparisons", "notes"] if k in bj}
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
        for pth in HERE.glob("_fbq590_*preds*.csv"):
            try:
                pth.unlink()
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def write_report(res):
    cov = res["coverage"]
    ha = res["hist_audit"]
    g = res["gates"]
    ms = res["multiplicity"]
    L = []
    A = L.append
    A("# FBQ-590: Live In-Game NBA Q3-End Blowout Margin (>=16..>=22 pts) x Coach-Specific Garbage-Time Pull Rate -> Live Q4 Star-UNDER & Bench-OVER (35-70c)")
    A("")
    A(f"- Study: `{STUDY}` | generated: {res['generated_utc']} | seed: {SEED} | B={B_BOOT} gid/ET-date clustered bootstrap")
    A(f"- **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    A(f"- Formal tests: {ms['n_tests']} | BH q<=0.05: {ms['n_bh_le_005']} | Holm<=0.05: {ms['n_holm_le_005']} | coverage gate={g['coverage_gate']}")
    A("")
    A("## Strongest Counterargument")
    A("No real in-game NBA player-prop quotes exist locally (`quote_time_log` is 100% pregame, `live_game/capture` has game states only), so the requested Q3-end live entry cannot be priced against a true live ask. Historical F1/F2 compare a Q3-state model against pregame closing prop lines, which overstates tradability because pregame asks predate the Q3 state. The pregame market already prices pregame blowout risk; any residual may be small, eaten by fees/spread, and may not survive game/date clustered bootstrap and BH/Holm multiplicity. Coach identities are not in local JSON, so the coach pull rate is a team-coach regime proxy.")
    A("")
    A("## Data, Structural Gaps & Guardrails")
    A(f"- Historical F1/F2 panel (`fs_nba_base.parquet`, real-vig consensus_main only): rows={ha['rows']:,} (raw {ha['rows_raw']:,}, Nov 28-29 excluded {ha['excluded_nov28_29']:,}), seasons={ha['seasons']}, games={ha['games']:,}, Q3-margin match={fmt(ha['margin_q3_match'],4)}, star-UNDER 35-70 rows={ha['star_rows_35_70_under']:,}, bench-OVER 35-70 rows={ha['bench_rows_35_70_over']:,}.")
    A(f"- Banned synthetic rows: `translated_main_fair` NBA rows available={ha['banned_translated_main_fair_rows_available']:,}; **used=0**. Real-vig `consensus_main` rows available={ha['consensus_main_nba_rows_available']:,}; fair==ask rate after filter={fmt(ha['fair_eq_ask_rate_pre'],6)}.")
    A(f"- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files={cov['quote_files']}, quote rows={cov['quote_rows']:,}, unique legs={cov['quote_unique_legs']:,}, quote ET dates={cov['quote_et_dates']}; results finalized binary={cov['results_finalized_binary']:,}; settled NBA Dec tickers={cov['settled_nba_dec_tickers']:,}, settled ET dates={cov['settled_nba_dec_et_dates']}; paired entry tickers={cov['entry_tickers_paired']:,}; matched box rows={cov['matched_box']:,}, DNP excluded={cov['dnp_excluded']}, unmatched box={cov['unmatched_box']}; featured rows={cov['featured_rows']:,}, tickers={cov['featured_tickers']:,}, main-line rows={cov['main_line_rows']:,}, ET dates={cov['featured_et_dates']} ({cov['featured_date_range'][0]}..{cov['featured_date_range'][1]}), games={cov['featured_games']}, Q3-margin match={fmt(cov['margin_q3_match_share'],3)}.")
    A(f"- ET slate-date audit: quote ET date vs box ET date mismatches={cov['et_mismatch_quote_vs_box']}; quote ET date vs PBP ET date mismatches={cov['et_mismatch_quote_vs_pbp']}; no UTC[:10] slicing on box/quote timestamps.")
    A(f"- **Structural live-quote gap:** `quote_time_log` NBA player-prop rows are 100% pregame (`minutes_to_tip>0`); zero live in-game NBA player-prop quotes exist locally. Live capture has scores only. F3 real Kalshi asks/mids are T-60m pregame proxy quotes; all F3 trigger ROI results are labeled pregame-ask proxies, never live-ask certification.")
    A(f"- **PBP/box coverage:** PBP parsed games={res['pbp_meta']['games']} ({res['pbp_meta']['by_season']}), Q3 score games={res['pbp_meta']['games_with_q3']}, starter games={res['pbp_meta']['games_with_starters']}, player rows={res['pbp_meta']['player_rows']:,}. Player-level Q3 stats/Q4 minutes exist only 2025-26 + 2026-27; 2023-24/2024-25 have team Q3 margin via `pbp_team.pkl` but no PBP player logs. No head-coach names exist in local JSON; coach pull rate is a team-coach regime proxy estimated only from training-season starters in |Q3 margin|>=16..22.")
    A("")
    A("## Q3-End Blowout x Team-Coach Pull Mechanism (PBP 2025-26)")
    mech = res.get("mechanism", {}).get("mechanism_2025_26", {})
    for role in ("role_star", "role_bench_rot"):
        if role not in mech:
            continue
        rows = []
        for r in mech[role].get("by_margin_bucket_2025_26", []):
            rows.append([r.get("margin_bucket"), int(r.get("n", 0)), fmt(r.get("q4_min"), 2),
                         fmt(r.get("q3_pts"), 2), fmt(r.get("rem_pts"), 2), fmt(r.get("total_pts"), 2)])
        if rows:
            A(f"- **{role} by |Q3 margin| bucket (2025-26 PBP):**")
            A(md_table(["margin_bucket", "n", "q4_min", "q3_pts", "remaining_pts", "total_pts"], rows))
        hp = mech[role].get("abs_margin_ge16_highpull_vs_low", {})
        if hp:
            A("- High-pull vs low-pull team-coach regime at |Q3 margin|>=16: " + "; ".join(
                f"{k}: n_high={v['n_high']}, n_low={v['n_low']}, delta={fmt(v.get('delta'),2)} CI={fmt_ci(v.get('ci_gid'),2)}"
                for k, v in hp.items()))
    A("")
    A("## Historical F1/F2 OOS vs B1_market_close (real-vig consensus_main, clustered gid+ET-date B=2000)")
    rows = []
    for fold in ("F1", "F2"):
        fo = res["hist_folds"].get(fold, {})
        for cell in HIST_CELLS:
            co = fo.get("cells", {}).get(cell, {})
            if co.get("insufficient") or "models" not in co:
                continue
            for vname in ("M_Q3", "M_CORE", "M_CREATIVE"):
                m = co["models"].get(vname)
                if not m:
                    continue
                rows.append([fold, cell, vname, co["n_test"], fmt(m["d_brier"], 5), fmt(m["d_ll"], 5),
                             fmt_ci(m["ci_gid_ll"], 4), fmt_ci(m["ci_date_ll"], 4),
                             fmt(m.get("p_cons_ll"), 4)])
    if rows:
        A(md_table(["fold", "cell", "model", "n", "dBrier", "dLogLoss", "CI_gid_dLL", "CI_date_dLL", "p_cons_LL"], rows))
    A("")
    A("### t2735u creative candidate features (incremental over BASE+Q3, F1/F2)")
    rows = []
    for fold in ("F1", "F2"):
        for cell, cands in res["t2735u"].get(fold, {}).items():
            for cand, m in cands.items():
                rows.append([fold, cell, cand, m["n"], fmt(m["d_brier"], 5), fmt(m["d_ll"], 5),
                             fmt(m.get("p_cons_ll"), 4)])
    if rows:
        rows = sorted(rows, key=lambda r: float(r[5]) if r[5] != "-" else 9e9)[:14]
        A(md_table(["fold", "cell", "candidate", "n", "dBrier", "dLogLoss", "p_cons_LL"], rows))
    A("")
    A("## F3 Dec-2026 Real Kalshi (pregame T-60 ask proxy; no live in-game prop quotes locally)")
    rows = []
    for cell in F3_CELLS:
        co = res["f3"].get("cells", {}).get(cell, {})
        if co.get("insufficient") or "models" not in co:
            continue
        for vname in ("M_Q3", "M_CORE", "M_CREATIVE"):
            m = co["models"].get(vname)
            if not m:
                continue
            rows.append([cell, vname, co["n"], co["n_dates"], fmt(co["hit_rate"], 3),
                         fmt(co["mean_ask"], 3), fmt(m["d_brier"], 5), fmt(m["d_ll"], 5),
                         fmt_ci(m["ci_gid_ll"], 4), fmt_ci(m["ci_date_ll"], 4), fmt(m.get("p_cons_ll"), 4)])
    if rows:
        A(md_table(["cell", "model", "n", "dates", "hit", "mean_ask", "dBrier_vs_mid", "dLL_vs_mid", "CI_gid_dLL", "CI_date_dLL", "p_cons_LL"], rows))
    # top F3 ROI arms
    roi_rows = []
    for cell in F3_CELLS:
        co = res["f3"].get("cells", {}).get(cell, {})
        for arm, v in (co.get("roi_arms") or {}).items():
            roi_rows.append([cell, arm, v.get("n"), v.get("n_dates"), fmt(v.get("hit_rate"), 3),
                             pct(v.get("roi")), pct_ci(v.get("ci_gid")), pct_ci(v.get("ci_date"))])
    A("")
    A("### F3 trigger / model-edge taker ROI arms (pregame T-60 real ask + exact ceil fee)")
    if roi_rows:
        roi_rows = sorted(roi_rows, key=lambda r: -float(str(r[5]).replace("%", "").replace("-", "-0")) if r[5] != "-" else 9e9)[:14]
        A(md_table(["cell", "arm", "n", "dates", "hit", "ROI", "CI_gid", "CI_date"], roi_rows))
    else:
        A("- No ROI arms met minimum n.")
    A("")
    A("## Maker Fill-Conditional Diagnostic (CoS-064 Guardrail 3)")
    mk = res.get("maker", {})
    A(f"- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: shadow rows={mk.get('shadow_cache_rows',0):,}, NBA rows={mk.get('nba_rows',0):,}, matched F3 overlap rows={mk.get('matched_rows',0):,}, shadow ET dates={len(mk.get('shadow_dates',[]) or [])} (<15 => diagnostic only).")
    mk_rows = []
    for name, co in (mk.get("cells") or {}).items():
        if not isinstance(co, dict) or co.get("insufficient"):
            continue
        b = co.get("bid", {})
        mk_rows.append([name, co.get("n"), co.get("n_dates"), b.get("n_fill"), fmt(b.get("fill_rate"), 3),
                        fmt(b.get("y_all"), 3), fmt(b.get("y_fill"), 3), fmt(b.get("adverse_vs_all"), 4),
                        pct(b.get("roi_fill_ceil")), pct_ci(b.get("ci_gid_roi")), pct_ci(b.get("ci_date_roi"))])
    if mk_rows:
        A(md_table(["cell", "n", "dates", "n_fill", "fill_rate", "y_all", "y_fill", "adverse_vs_all", "ROI_fill", "CI_gid", "CI_date"], mk_rows))
    A("")
    A("## Supplementary PBP Q3-Stat Arm (train 2025-26 only -> F3; not gate-eligible)")
    pbp_arm = res.get("pbp_q3_arm", {})
    rows = []
    for cell, m in (pbp_arm.get("models") or {}).items():
        rows.append([cell, m.get("n_train"), m.get("n_f3"), fmt(m.get("d_brier"), 5),
                     fmt(m.get("d_ll"), 5), fmt_ci(m.get("ci_gid_ll"), 4),
                     fmt_ci(m.get("ci_date_ll"), 4), fmt(m.get("p_cons_ll"), 4)])
    if rows:
        A(md_table(["cell", "n_train", "n_f3", "dBrier_vs_mid", "dLL_vs_mid", "CI_gid_dLL", "CI_date_dLL", "p_cons_LL"], rows))
    else:
        A("- Supplementary PBP Q3-stat arm could not be fit (insufficient joined PBP Q3 rows).")
    A("")
    A("## Pass/Fail Gate")
    A(f"- `EDGE`: {g['EDGE']} | hist F1 pass={g['hist_pass_F1']}, F2 pass={g['hist_pass_F2']}, matched={g['hist_matched_pass']} ({g['matched_hist_specs']}); F3 Kalshi-mid score pass={g['f3_kalshi_mid_pass']} ({g['n_f3_score_pass']} tests); F3 taker ROI pass={g['f3_taker_roi_pass']} ({g['n_f3_roi_pass']}); live in-game prop quotes available={g['live_in_game_prop_quotes_available']}.")
    A(f"- `DEPLOYABLE_FIX`: {g['DEPLOYABLE_FIX']} | requires matched F1&F2 B1 pass AND F3 Kalshi-mid score pass; verdict={g['verdict']}.")
    A(f"- Verdict note: {g['note']}")
    A("")
    A("## Verification & Artifacts")
    fe = res.get("frozen_evaluator") or {}
    bl = res.get("blind_recompute")
    A(f"- frozen_evaluator variant={fe.get('variant')}, preds_rows={fe.get('preds_rows')}, metrics={json.dumps(fe.get('metrics', {}))}; blind_recompute result={(bl or {}).get('result') if isinstance(bl, dict) else bl}; temp prediction dumps deleted.")
    A(f"- Guardrails: translated_main_fair rows used=0; real-vig consensus_main hist + real Kalshi asks F3; spread<=0.05; exact ceil taker fee; DNP excluded; ET slate_date joins; Nov 28-29 excluded; maker sim run on shadow_sim; no SQLite opened/written; no live wiring/API/secrets/bets/git push.")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`.")
    A(f"- Runtime: {res.get('runtime_sec')}s.")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")


def append_master_summary(res):
    g = res["gates"]
    cov = res["coverage"]
    ha = res["hist_audit"]
    ms = res["multiplicity"]
    f1c = res["hist_folds"].get("F1", {}).get("cells", {})
    f2c = res["hist_folds"].get("F2", {}).get("cells", {})

    def best_cell(fc, cell, v="M_CORE"):
        co = fc.get(cell, {})
        m = (co.get("models") or {}).get(v)
        if not m:
            return "NA"
        return f"n={co.get('n_test')} dBrier={fmt(m['d_brier'],5)} dLL={fmt(m['d_ll'],5)} CI_gid_dLL={fmt_ci(m['ci_gid_ll'],4)}"

    marker = "## FBQ-590 verified summary (2026-12-25)"
    lines = [
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); structural live-quote gap: zero live in-game NBA player-prop quotes locally, so F3 real Kalshi T-60 pregame asks are labeled proxies and no live-entry EDGE is certified.",
        f"2. **Coverage/audit:** F1/F2 real-vig consensus_main panel rows={ha['rows']:,} (Nov28-29 excluded={ha['excluded_nov28_29']:,}, translated_main_fair used=0, banned available={ha['banned_translated_main_fair_rows_available']:,}); PBP parsed games={res['pbp_meta']['games']} ({res['pbp_meta']['by_season']}), player Q3/Q4 rows={res['pbp_meta']['player_rows']:,}; F3 quote_time_log legs={cov['quote_unique_legs']:,} over {cov['quote_et_dates']} ET dates, featured rows={cov['featured_rows']:,} over {cov['featured_et_dates']} ET dates / {cov['featured_games']} games (DNP excluded={cov['dnp_excluded']}, ET mismatches box/pbp={cov['et_mismatch_quote_vs_box']}/{cov['et_mismatch_quote_vs_pbp']}).",
        f"3. **F1/F2 OOS vs B1_market_close:** F1 STAR_UNDER_ALL M_CORE {best_cell(f1c,'STAR_UNDER_ALL')}; F2 STAR_UNDER_ALL M_CORE {best_cell(f2c,'STAR_UNDER_ALL')}; F1 BENCH_OVER_ALL M_CORE {best_cell(f1c,'BENCH_OVER_ALL')}; F2 BENCH_OVER_ALL M_CORE {best_cell(f2c,'BENCH_OVER_ALL')}; matched F1&F2 pass specs={g['matched_hist_specs']}; formal tests={ms['n_tests']}, BH<=0.05={ms['n_bh_le_005']}, Holm<=0.05={ms['n_holm_le_005']}.",
        f"4. **F3 Dec-2026 real Kalshi + maker:** F3 Kalshi-mid score pass={g['f3_kalshi_mid_pass']} ({g['n_f3_score_pass']} passing), taker ROI pass={g['f3_taker_roi_pass']} ({g['n_f3_roi_pass']} passing); coverage gate={g['coverage_gate']} (quote legs {cov['quote_unique_legs']:,}, ET dates {cov['quote_et_dates']}, featured dates {cov['featured_et_dates']}); maker shadow dates={g['maker_shadow_dates']} (<15 diagnostic), fill-conditional AS/ROI on shadow_sim reported; supplementary PBP Q3-stat arm train=2025-26 only reported separately.",
        f"5. **Verification/artifacts:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; frozen_evaluator n={res.get('frozen_evaluator',{}).get('preds_rows',0)} metrics={json.dumps(res.get('frozen_evaluator',{}).get('metrics',{}))}; blind_recompute={(res.get('blind_recompute') or {}).get('result') if isinstance(res.get('blind_recompute'), dict) else None}; temp prediction dumps deleted; zero SQLite, zero live wiring/API/secrets/bets/git push.",
    ]
    txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    if marker in txt:
        log("MASTER_FINDINGS already has FBQ-590 summary; skipping append")
        return False
    block = "\n".join([marker] + lines)
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write(("\n" if txt and not txt.endswith("\n") else "") + block + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")
    return True


# ===========================================================================
# 9. main
# ===========================================================================
def main():
    log(f"start {STUDY}")
    for pth in (OUT_JSON, OUT_MD):
        rel = os.path.relpath(pth, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=str(ROOT),
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")
        if pth.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {rel}")

    res_map, res_counts = load_results_map()
    box, box_games = parse_boxes()
    hist, hist_audit = load_hist()

    # starters lookup for PBP Q3/Q4 minutes: 2025-26 fs_nba_base + 2026-27 box
    start_rows = []
    h_st = hist[hist["starter_pf"] == 1].drop_duplicates(["gid", "pid"])[["gid", "pid", "team_n"]]
    for r in h_st.itertuples(index=False):
        start_rows.append((str(r.gid), norm_team(r.team_n), str(r.pid)))
    if len(box):
        bst = box[(box["starter"] == 1) & (box["played"] == 1)]
        for r in bst.itertuples(index=False):
            start_rows.append((str(r.gid), norm_team(r.team), str(r.pid)))
    starters_lookup = {}
    for gid, tm, pid in start_rows:
        starters_lookup.setdefault((gid, tm), set()).add(pid)

    pbp_team, pbp_player, pbp_meta = parse_pbp(starters_lookup)

    # attach 2025-26 PBP player Q3 stats to hist (for mechanism + supplementary arm)
    pp25 = pbp_player[pbp_player["season"] == "2025-26"][
        ["gid", "pid", "q3_pts", "q3_reb", "q3_ast", "q3_tpm", "q3_min", "q4_min"]].copy()
    pp25["gid"] = pp25["gid"].astype(str)
    pp25["pid"] = pp25["pid"].astype(str)
    hist["gid"] = hist["gid"].astype(str)
    hist["pid"] = hist["pid"].astype(str)
    hist = hist.merge(pp25, on=["gid", "pid"], how="left")

    # historical F1/F2
    hist_folds, t2735 = run_hist_folds(hist)
    # final F3 models trained on all hist seasons (causal)
    pm_all = compute_pull_map(hist)
    models_final = train_final_models(hist, pm_all)
    f3_side, cov, spg = build_f3_panel(hist, attach_ctx(hist, pm_all), pm_all,
                                       box, box_games, pbp_team, pbp_player, res_map)
    cov.update({
        "results_counts": res_counts,
        "box_games": int(box_games["gid"].nunique()) if len(box_games) else 0,
        "box_et_dates": int(box_games["date_et"].nunique()) if len(box_games) else 0,
        "pbp_team_games_2026_27": int(pbp_team[pbp_team["season"] == "2026-27"]["gid"].nunique()) if len(pbp_team) else 0,
        "pbp_team_games_2025_26": int(pbp_team[pbp_team["season"] == "2025-26"]["gid"].nunique()) if len(pbp_team) else 0,
    })
    f3_eval = run_f3_eval(f3_side, models_final) if len(f3_side) else {"cells": {}, "primary_rows": pd.DataFrame()}
    prim = f3_eval.pop("primary_rows", pd.DataFrame())
    maker = run_maker_sim(f3_side) if len(f3_side) else {"cells": {}, "shadow_dates": []}
    pm25 = compute_pull_map(hist[hist["season"] == "2025-26"])
    mechanism = run_mechanism(hist, f3_side, pbp_team, pbp_player, box, pm25, pm_all)
    pbp_q3_arm = run_pbp_q3_arm(hist, f3_side, pm25) if len(f3_side) else {"skipped": "no_f3"}
    frozen_eval, blind = run_frozen_eval(prim)
    mult = apply_multiplicity()
    gates = compute_gates(cov, maker, live_prop_quotes_available=False)

    res = {
        "study": STUDY, "stem": STEM,
        "generated_utc": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": SEED, "bootstrap_B": B_BOOT,
        "verdict": gates["verdict"], "gates": gates,
        "coverage": cov, "hist_audit": hist_audit, "pbp_meta": pbp_meta,
        "hist_folds": hist_folds, "t2735u": t2735, "f3": f3_eval,
        "maker": maker, "mechanism": mechanism, "pbp_q3_arm": pbp_q3_arm,
        "multiplicity": mult, "formal_tests": TESTS,
        "frozen_evaluator": frozen_eval, "blind_recompute": blind,
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "real_vig_consensus_main_used_hist": True,
            "real_kalshi_asks_used_f3": True,
            "et_slate_date_joins": True,
            "nov_28_29_excluded": True,
            "dnp_excluded_f3": True,
            "maker_fill_simulator_run": bool(maker.get("cells") is not None),
            "live_in_game_prop_quotes_available": False,
            "live_roi_or_edge_claimed": False,
            "temp_prediction_dumps_deleted": True,
            "no_sqlite_opened_or_written": True,
            "no_live_wiring_api_secrets_bets_git_push": True,
            "coach_definition": "team-coach regime proxy (no head-coach names in local JSON); training-season starter minutes in |Q3 margin|>=16..22",
            "f3_ask_proxy_note": "T-60m pregame Kalshi ask/mid; zero live in-game NBA player-prop quotes locally",
        },
        "limitations": [
            "No live in-game NBA player-prop quote exists locally; F3 real asks are pregame T-60.",
            "No PBP player-level data for 2023-24/2024-25; player Q3/Q4 logs only 2025-26/2026-27.",
            "No head-coach names locally; team-coach regime proxy used.",
            "Historical asks are real-vig consensus closing prices; Q3 trigger selection on them is not live-executable.",
            "Dec-25 F3 games lack box/PBP and are excluded from matched panel.",
        ],
        "runtime_sec": round(time.time() - T0, 1),
    }
    res = sanitize(res)
    write_report(res)
    OUT_JSON.write_text(json.dumps(res, indent=2), encoding="utf-8")
    append_master_summary(res)
    log(f"done verdict={gates['verdict']} tests={mult['n_tests']} BH={mult['n_bh_le_005']} "
        f"runtime={res['runtime_sec']}s")


if __name__ == "__main__":
    main()
