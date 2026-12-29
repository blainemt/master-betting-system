#!/usr/bin/env python3
"""FBQ-615: 100% Pregame Coach-Specific Garbage-Time Pull Propensity x
Blowout Spread -> Star UNDER (main 35-70c) & High-Alt STAR NO (65-90c).

Research only. Strictly read-only inputs (parquet/pickle/JSON + read-only
DuckDB scan + read-only SQLite URI mode=ro audit of data/odds_hist.db).
No bets, no live APIs, no SQLite writes, no secrets, no live wiring.
Writes only under research/freebuff_runs/.

Design
------
Parent FBQ-590 proved a strong live PBP mechanism on STAR_UNDER_ALL but had
zero local live in-game NBA player-prop quotes. FBQ-615 converts the mechanism
into a 100% pregame, leak-free expanding-window coach-pull signal:

  * Coach identity: local PBP/box JSON has no head-coach names, so the coach
    regime proxy is the franchise (team) identity, as in FBQ-590.
  * Box-derived expanding-window coach pull features (available 2023-24..2026-27)
    use ONLY prior games (strict date_et < game date), with empirical-Bayes
    shrinkage toward the expanding global prior:
      - coach_pull_margin_median (threshold where star sit rate crosses 50%)
      - coach_star_sit_rate_ge15 (star sit rate when |final margin| >= 15)
      - coach_star_sit_rate_ge10/ge20/ge25, all, lt8
      - coach_b2b_pull_aggression (B2B minus non-B2B star sit delta)
      - coach_star_min_drop_blowout (star minute loss in |margin|>=15 games)
      - coach_rotation_depth
  * PBP-derived exact Q4 star-exit features (2025-26 summary_slim + 2026-27
    raw summaries, strictly prior games only):
      - pbp_q4_exit_margin_mean (margin at >=6:00-left Q4 star exit)
      - pbp_star_sit_before6_rate, pbp_star_sit_ge15_rate
      - pbp_lead_pull_ge15_rate
      - pbp_q1_2foul_bench_rate
      - pbp_closing_swap_rate
      - pbp_garbage_pace_collapse
    These are supplementary (absent 2023-24/2024-25) and are evaluated in a
    separate PBP arm; primary variants use box-derived features available for
    all seasons.
  * Interactions: pregame |spread| cutoffs 8.5/10.5/12.5, favorite vs underdog,
    star age, star minutes-load, pct_min24, next-day B2B lookahead.
  * t2735u creative candidates (univariate WF tests): coach_pull_margin_minus_
    spread, coach_pull_x_spread_ge85/105/125, coach_pull_x_fav/dog,
    star_age_x_pull, min_load_x_pull, coach_pull_x_next_b2b,
    coach_pull_x_pace, coach_pull_x_opp_pace, coach_pull_x_rotation_depth,
    garbage_pull_index, plus PBP creative variables in the PBP arm.

Fixed chronological split
-------------------------
  F1: train <=2023-24 -> test 2024-25
  F2: train <=2024-25 -> test 2025-26
  F3: Dec-2026 real pregame T-60 Kalshi asks (>=15 ET dates; full coverage)
Nov 28-29 excluded; ET slate_date joins; DNP excluded; real-vig consensus_main
historical only (translated_main_fair rows used = 0); exact ceil taker fees;
spread <= 0.05 on F3; gid + ET-date clustered B=2000 bootstrap; BH + Holm.

Targets
-------
  STAR_UNDER_MAIN_35_70 : star player under (main line), ask 35-70c
  STAR_NO_HIGH_65_90    : star player NO/under, ask 65-90c
    (F3: real Kalshi alt-line NO where available, plus ANY-line diagnostic;
     historical: main-line high-prob under proxy because pre-2026-27 alt-line
     consensus quotes are absent locally -- documented honestly)

Outputs
-------
  fbq615_pregame_coach_pull_star_under.py / .json / .md
  fbq615_pregame_coach_pull_star_under_preds.parquet
  append 5-line verified summary to MASTER_FINDINGS.md
"""
from __future__ import annotations

import glob
import gzip
import importlib.util
import json
import math
import os
import re
import sqlite3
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
STUDY = "FBQ615"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq615_pregame_coach_pull_star_under"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.parquet"
MASTER = HERE / "MASTER_FINDINGS.md"
BASE_PATH = HERE / "fs_nba_base.parquet"
POOLS_PATH = HERE / "slq037_pools.parquet"
PF_PATH = ROOT / "data/nba_factors/player_features.pkl"
ODDS_HIST = ROOT / "data/odds_hist.db"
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
BOX_GLOBS = [str(ROOT / "data/raw/nba_v2/box/*.json"),
             str(ROOT / "data/raw/nba_box/*.json")]
ET = ZoneInfo("America/New_York")

SEED = 6152026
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
MARKET_STAT = {"player_points": "pts", "player_rebounds": "reb",
               "player_assists": "ast", "player_threes": "tpm"}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
HIST_CELLS = ["STAR_UNDER_MAIN_35_70", "STAR_NO_HIGH_65_90"]
F3_CELLS = ["STAR_UNDER_MAIN_35_70", "STAR_NO_HIGH_65_90",
            "STAR_NO_HIGH_65_90_ANY", "STAR_NO_MAIN_65_90"]
SMOKE = os.environ.get("FBQ615_SMOKE") == "1"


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


def date_ord(s):
    return pd.to_datetime(s.astype(str), errors="coerce").map(
        lambda x: x.toordinal() if pd.notna(x) else np.nan)


# ===========================================================================
# 1. Results map + 2026-27 raw boxes + historical box panel
# ===========================================================================
def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0,
              "finalized_binary": 0}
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


def parse_boxes_2026():
    files = []
    for pat in BOX_GLOBS:
        files.extend(sorted(glob.glob(pat)))
    seen = set()
    prows, trows = [], []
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
        home_map = {}
        try:
            comps = (d.get("header") or {}).get("competitions") or []
            for c in (comps[0].get("competitors") or []) if comps else []:
                tm = norm_team((c.get("team") or {}).get("abbreviation", ""))
                if tm and c.get("homeAway") in ("home", "away"):
                    home_map[tm] = 1 if c.get("homeAway") == "home" else 0
        except Exception:
            pass
        team_pts = {}
        g_players = []
        for t in d.get("players", []) or []:
            ab = norm_team((t.get("team") or {}).get("abbreviation", ""))
            if not ab:
                continue
            st = (t.get("statistics") or [{}])[0]
            names = [str(x).upper() for x in (st.get("names") or [])]
            idx = {nm: i for i, nm in enumerate(names)}
            tp = 0.0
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
                pts = _num(gv("PTS"), 0.0) if played else 0.0
                tp += pts
                g_players.append(dict(
                    gid=gid, date_et=date_et, season="2026-27", team=ab,
                    pid=pid, name=name, nn=norm_name(name), posg=pos_group(pos),
                    starter=int(bool(a.get("starter", False))),
                    min=float(mn) if played else 0.0,
                    pts=pts,
                    reb=_num(gv("REB"), 0.0) if played else 0.0,
                    ast=_num(gv("AST"), 0.0) if played else 0.0,
                    tpm=float(tpm) if played else 0.0,
                    played=played, home=home_map.get(ab, 0),
                ))
            team_pts[ab] = tp
        teams = list(team_pts.keys())
        if len(teams) == 2:
            t0, t1 = teams
            trows.append(dict(gid=gid, date_et=date_et, season="2026-27", team=t0,
                              opp=t1, home=home_map.get(t0, 0),
                              pts_total=team_pts[t0], margin=team_pts[t0] - team_pts[t1]))
            trows.append(dict(gid=gid, date_et=date_et, season="2026-27", team=t1,
                              opp=t0, home=home_map.get(t1, 0),
                              pts_total=team_pts[t1], margin=team_pts[t1] - team_pts[t0]))
        prows.extend(g_players)
    box = pd.DataFrame(prows)
    box_team = pd.DataFrame(trows)
    if len(box):
        box = box[box["played"] == 1].drop_duplicates(["gid", "pid"]).copy()
    log(f"2026-27 raw boxes: games={len(seen)}, player_rows={len(box):,}, team_rows={len(box_team):,}")
    return box, box_team


def load_box_all(box_2026):
    log("building combined box panel 2023-24..2026-27 ...")
    pf = pd.read_pickle(PF_PATH)
    pf = pf[pd.to_numeric(pf.get("dnp", 0), errors="coerce").fillna(0) == 0].copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["date_et"] = pf["date"].astype(str).str[:10]
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}
    pf["season"] = pd.to_numeric(pf["season"], errors="coerce").map(smap)
    pf["team"] = pf["team"].map(norm_team)
    pf["opp"] = pf["opp"].map(norm_team)
    pf["played"] = (pd.to_numeric(pf["min"], errors="coerce").fillna(0) > 0).astype(int)
    pf_box = pf[["gid", "date_et", "season", "team", "pid", "starter", "min",
                 "pts", "reb", "ast", "tpm", "played", "home", "opp", "margin"]].copy()
    pf_box["starter"] = pd.to_numeric(pf_box["starter"], errors="coerce").fillna(0).astype(int)
    pf_box["home"] = pd.to_numeric(pf_box["home"], errors="coerce").fillna(0).astype(int)
    for c in ["min", "pts", "reb", "ast", "tpm", "margin"]:
        pf_box[c] = pd.to_numeric(pf_box[c], errors="coerce")
    pf_box = pf_box[pf_box["played"] == 1].copy()
    # team rows from pf
    tg = (pf_box.groupby(["gid", "team"], as_index=False)
          .agg(date_et=("date_et", "first"), season=("season", "first"),
               opp=("opp", "first"), home=("home", "first"),
               pts_total=("pts", "sum"), margin=("margin", "first")))
    # raw 2026-27 box team & players
    b26 = box_2026.copy()
    if len(b26):
        b26["team"] = b26["team"].map(norm_team)
        b26["opp"] = ""
        # map opp/home from team rows
        tt = pd.read_parquet if False else None
        # we pass box_team via global? derive from gid pairing
        team_pair = {}
        for gid, z in b26.groupby("gid"):
            ts = sorted(z["team"].dropna().unique().tolist())
            if len(ts) == 2:
                team_pair[gid] = (ts[0], ts[1])
        opps = []
        for r in b26.itertuples(index=False):
            pair = team_pair.get(r.gid)
            opps.append(pair[1] if pair and r.team == pair[0] else (pair[0] if pair else ""))
        b26["opp"] = opps
        # team totals / margin
        tg26 = (b26.groupby(["gid", "team"], as_index=False)
                .agg(date_et=("date_et", "first"), pts_total=("pts", "sum")))
        m26 = tg26.merge(tg26.rename(columns={"team": "opp", "pts_total": "opp_pts"})
                         [["gid", "opp", "opp_pts"]], on=["gid"], how="left")
        m26 = m26[m26["team"] != m26["opp"]].copy()
        m26["margin"] = m26["pts_total"] - m26["opp_pts"]
        m26 = m26[["gid", "team", "date_et", "opp", "margin"]].drop_duplicates(["gid", "team"])
        b26 = b26.merge(m26.drop(columns=["date_et"]),
                        on=["gid", "team", "opp"], how="left")
        b26["season"] = "2026-27"
        b26["home"] = pd.to_numeric(b26.get("home", 0), errors="coerce").fillna(0).astype(int)
        common = ["gid", "date_et", "season", "team", "pid", "starter", "min",
                  "pts", "reb", "ast", "tpm", "played", "home", "opp", "margin"]
        b26 = b26[common]
        box_all = pd.concat([pf_box[common], b26], ignore_index=True)
        tg26 = (b26.groupby(["gid", "team"], as_index=False)
                .agg(date_et=("date_et", "first"), season=("season", "first"),
                     opp=("opp", "first"), home=("home", "first"),
                     pts_total=("pts", "sum"), margin=("margin", "first")))
        team_all = pd.concat([tg, tg26], ignore_index=True)
    else:
        box_all = pf_box
        team_all = tg
    box_all["gid"] = box_all["gid"].astype(str)
    box_all["pid"] = box_all["pid"].astype(str)
    box_all["date_et"] = box_all["date_et"].astype(str)
    box_all = box_all.sort_values(["pid", "date_et", "gid"]).drop_duplicates(["gid", "pid"])
    box_all["min"] = pd.to_numeric(box_all["min"], errors="coerce").fillna(0.0)
    g = box_all.groupby("pid", sort=False)
    box_all["prior_min_sum"] = g["min"].cumsum() - box_all["min"]
    box_all["prior_min_cnt"] = g.cumcount()
    box_all["prior_min_mean"] = np.where(box_all["prior_min_cnt"] > 0,
                                         box_all["prior_min_sum"] / box_all["prior_min_cnt"].clip(lower=1),
                                         np.nan)
    box_all["star"] = ((box_all["starter"] == 1) &
                       (box_all["prior_min_mean"] >= 28.0) &
                       (box_all["played"] == 1)).astype(int)
    team_all["team"] = team_all["team"].map(norm_team)
    team_all["opp"] = team_all["opp"].map(norm_team)
    team_all["margin"] = pd.to_numeric(team_all["margin"], errors="coerce")
    team_all["margin_abs"] = team_all["margin"].abs()
    team_all = team_all.sort_values(["team", "date_et", "gid"]).drop_duplicates(["gid", "team"])
    # team B2B flags from team schedule dates
    team_dates = (team_all[["team", "date_et"]].drop_duplicates()
                  .sort_values(["team", "date_et"]))
    team_dates["dord"] = date_ord(team_dates["date_et"])
    team_dates["prev_dord"] = team_dates.groupby("team")["dord"].shift(1)
    team_dates["b2b"] = ((team_dates["dord"] - team_dates["prev_dord"]) == 1).astype(int)
    team_all = team_all.merge(team_dates[["team", "date_et", "b2b"]],
                              on=["team", "date_et"], how="left")
    audit = {
        "box_player_rows": int(len(box_all)),
        "box_games": int(box_all["gid"].nunique()),
        "box_team_rows": int(len(team_all)),
        "box_seasons": {str(k): int(v) for k, v in box_all["season"].value_counts().items()},
        "box_dates": [str(box_all["date_et"].min()), str(box_all["date_et"].max())],
        "star_player_games": int(box_all["star"].sum()),
    }
    log(f"box panel rows={len(box_all):,}, games={audit['box_games']:,}, "
        f"star-games={audit['star_player_games']:,}, dates={audit['box_dates']}")
    return box_all, team_all, team_dates, audit


# ===========================================================================
# 2. PBP parsing: exact Q4 star exits, Q1 2-foul bench, closing swaps, pace
# ===========================================================================
def parse_pbp(box_all):
    log("parsing PBP summaries for Q4 star exits / Q1 fouls / closing swaps / pace ...")
    files = []
    seen_stems = set()
    for p in sorted(glob.glob(SLIM_GLOB)):
        files.append((p, "slim", "2025-26"))
    for p in sorted(glob.glob(RAW_V2_GLOB)):
        files.append((p, "raw", "2026-27"))
    for p in sorted(glob.glob(RAW_BLOW_GLOB)):
        files.append((p, "raw", "2026-27"))
    for p in sorted(glob.glob(RAW_FWD_GLOB)):
        files.append((p, "raw", "2026-27"))
    # dedupe by filename stem for raw files (slim season distinct)
    ded = []
    for p, kind, season in files:
        stem = Path(p).name.replace(".json.gz", "").replace(".json", "")
        key = (season, stem)
        if key in seen_stems:
            continue
        seen_stems.add(key)
        ded.append((p, kind, season))
    files = ded
    if SMOKE:
        counts = {}
        lim = []
        for f in files:
            k = f[1]
            counts[k] = counts.get(k, 0) + 1
            if counts[k] <= 60:
                lim.append(f)
        files = lim

    starters = {}
    st = box_all[(box_all["starter"] == 1) & (box_all["played"] == 1)]
    for r in st.itertuples(index=False):
        starters.setdefault((str(r.gid), norm_team(r.team)), set()).add(str(r.pid))

    team_rows, player_rows = [], []
    seen_gid = set()
    meta = {"files": len(files), "games": 0, "by_season": {}, "parse_errors": 0,
            "games_with_starters": 0, "player_rows": 0}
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
            if not raw_date:
                raw_date = (d.get("gameInfo") or {}).get("date") or ""
        if not gid or gid in seen_gid:
            continue
        seen_gid.add(gid)
        date_et = et_date_from_utc(raw_date)
        if not date_et:
            continue
        if date_et >= "2026-07-01":
            season = "2026-27"
        elif date_et >= "2025-07-01":
            season = "2025-26"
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
        if not home_team or not away_team:
            continue
        parsed = []
        for idx, pl in enumerate(plays_raw):
            if kind == "slim":
                period = pl.get("p")
                clock = pl.get("c")
                ttext = str(pl.get("t") or "")
                xtext = str(pl.get("x") or "")
                tid = pl.get("tm")
                ath = [str(a) for a in (pl.get("ath") or []) if a is not None]
                hs = pl.get("h", None)
                as_ = pl.get("a", None)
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
                hs = pl.get("homeScore", None)
                as_ = pl.get("awayScore", None)
            try:
                period_i = int(period)
                csec = (float(clock.split(":")[0]) * 60 + float(clock.split(":")[1])) \
                    if ":" in str(clock) else float(clock)
            except Exception:
                continue
            if not np.isfinite(csec):
                continue
            if period_i <= 4:
                elapsed = (period_i - 1) * 720.0 + (720.0 - csec)
            else:
                elapsed = 2880.0 + (period_i - 5) * 300.0 + (300.0 - csec)
            tm = tmap.get(str(tid), "") if tid is not None else ""
            parsed.append((elapsed, idx, period_i, csec, ttext, xtext, tm, ath, hs, as_))
        if not parsed:
            continue
        parsed.sort(key=lambda r: (r[0], r[1]))
        meta["games"] += 1
        meta["by_season"][season] = meta["by_season"].get(season, 0) + 1
        max_period = max(r[2] for r in parsed)

        st_h = starters.get((gid, home_team), set())
        st_a = starters.get((gid, away_team), set())
        have_starters = len(st_h) >= 4 and len(st_a) >= 4
        if have_starters:
            meta["games_with_starters"] += 1
        on_court = {home_team: set(st_h), away_team: set(st_a)} if have_starters else {}
        on_since = {pid: 0.0 for pid in (st_h | st_a)} if have_starters else {}
        intervals = {pid: [] for pid in (st_h | st_a)} if have_starters else {}
        player_team = {}
        if have_starters:
            for pid in st_h:
                player_team[pid] = home_team
            for pid in st_a:
                player_team[pid] = away_team
        fouls_q1 = {}
        second_foul = {}
        q1_subouts = {}
        last_subout = {}
        seen_fouls = set()
        q4_start_home_margin = None
        score_prev_h = 0.0
        score_prev_a = 0.0
        prev_elapsed = None
        q4_plays_garb = q4_secs_garb = q4_plays_close = q4_secs_close = 0.0
        closing_swaps = {home_team: 0, away_team: 0}
        first_q4_seen = False

        def team_signed_margin(tm, hs, as_):
            if tm == home_team:
                return float(hs) - float(as_)
            return float(as_) - float(hs)

        for (elapsed, idx, period_i, csec, ttext, xtext, tm, ath, hs, as_) in parsed:
            if hs is not None:
                score_prev_h = float(hs)
            if as_ is not None:
                score_prev_a = float(as_)
            if period_i == 4 and not first_q4_seen:
                q4_start_home_margin = score_prev_h - score_prev_a
                first_q4_seen = True
                prev_elapsed = 2160.0
            t_low = ttext.lower()
            abs_m = abs(score_prev_h - score_prev_a)
            # Q4 pace states
            if period_i == 4:
                se = max(prev_elapsed if prev_elapsed is not None else 2160.0, 2160.0)
                delta = max(0.0, elapsed - se)
                if abs_m >= 15.0:
                    q4_secs_garb += delta
                    q4_plays_garb += 1.0
                elif abs_m <= 8.0:
                    q4_secs_close += delta
                    q4_plays_close += 1.0
                prev_elapsed = elapsed
            # fouls in Q1
            if period_i == 1 and "foul" in t_low and "turnover" not in t_low and ath:
                fouler = ath[0]
                key = (period_i, round(csec, 2), fouler)
                if key not in seen_fouls:
                    seen_fouls.add(key)
                    fouls_q1[fouler] = fouls_q1.get(fouler, 0) + 1
                    if fouls_q1[fouler] == 2:
                        second_foul[fouler] = elapsed
            # substitution
            if "substitution" in t_low and len(ath) >= 2 and tm in (home_team, away_team):
                pin, pout = ath[0], ath[1]
                if period_i == 4 and csec <= 300.0 and abs_m <= 8.0:
                    closing_swaps[tm] = closing_swaps.get(tm, 0) + 1
                if period_i == 4:
                    m_signed = team_signed_margin(tm, hs if hs is not None else score_prev_h,
                                                  as_ if as_ is not None else score_prev_a)
                    last_subout[pout] = (elapsed, abs(m_signed), m_signed)
                if period_i == 1:
                    q1_subouts.setdefault(pout, []).append(elapsed)
                if have_starters and tm in on_court:
                    if pout in on_since:
                        s0 = on_since.pop(pout)
                        intervals.setdefault(pout, []).append((s0, elapsed))
                        on_court[tm].discard(pout)
                    on_court[tm].add(pin)
                    on_since[pin] = elapsed
                    intervals.setdefault(pin, [])
                    player_team[pin] = tm
        end_t = max([r[0] for r in parsed] + [2880.0 if max_period >= 4 else 0.0])
        if have_starters:
            for pid, s0 in list(on_since.items()):
                intervals.setdefault(pid, []).append((s0, end_t))
        if q4_start_home_margin is None:
            # game without Q4 (rare)
            q4_start_home_margin = 0.0
        # Q4 team margins at start
        q4_start_margin = {home_team: q4_start_home_margin, away_team: -q4_start_home_margin}
        # team rows
        pace_garb = (q4_plays_garb / (q4_secs_garb / 60.0)) if q4_secs_garb >= 30 else np.nan
        pace_close = (q4_plays_close / (q4_secs_close / 60.0)) if q4_secs_close >= 30 else np.nan
        pace_ratio = (pace_garb / pace_close) if (np.isfinite(pace_garb) and np.isfinite(pace_close)
                                                  and pace_close > 0) else np.nan
        for tm, opp, hf in ((home_team, away_team, 1), (away_team, home_team, 0)):
            team_rows.append(dict(
                gid=gid, date_et=date_et, season=season, team=tm, opp=opp,
                home_flag=hf, q4_start_margin=q4_start_margin[tm],
                q4_start_margin_abs=abs(q4_start_margin[tm]),
                q4_plays_garb=q4_plays_garb, q4_secs_garb=q4_secs_garb,
                q4_plays_close=q4_plays_close, q4_secs_close=q4_secs_close,
                clos_swaps=float(closing_swaps.get(tm, 0)),
                pace_garb=pace_garb, pace_close=pace_close, pace_ratio=pace_ratio,
            ))
        # player rows
        if have_starters:
            for pid, ivs in intervals.items():
                tm = player_team.get(pid, "")
                q4_min = 0.0
                q4_ivs = []
                for a, b in ivs:
                    lo, hi = max(a, 2160.0), min(b, 2880.0)
                    if hi > lo:
                        q4_min += (hi - lo) / 60.0
                        q4_ivs.append((a, b, hi))
                q4_ivs = sorted(q4_ivs, key=lambda x: x[2])
                exit_remaining = 0.0
                exit_margin_abs = 0.0
                exit_team_margin = 0.0
                if len(q4_ivs) == 0:
                    exit_remaining = 720.0
                    exit_margin_abs = abs(q4_start_margin.get(tm, 0.0))
                    exit_team_margin = q4_start_margin.get(tm, 0.0)
                else:
                    last_end = q4_ivs[-1][2]
                    if last_end < 2879.5:
                        exit_remaining = max(0.0, 720.0 - (last_end - 2160.0))
                        so = last_subout.get(pid)
                        if so is not None and abs(so[0] - last_end) < 1e-6:
                            exit_margin_abs = so[1]
                            exit_team_margin = so[2]
                        else:
                            exit_margin_abs = abs(q4_start_margin.get(tm, 0.0))
                            exit_team_margin = q4_start_margin.get(tm, 0.0)
                q1f = fouls_q1.get(pid, 0)
                q1flag = 0
                if q1f >= 2 and pid in second_foul:
                    subs = q1_subouts.get(pid, [])
                    if any(x >= second_foul[pid] - 1e-6 for x in subs):
                        q1flag = 1
                player_rows.append(dict(
                    gid=gid, date_et=date_et, season=season, team=tm, pid=str(pid),
                    q4_min=q4_min, exit_remaining=exit_remaining,
                    exit_margin_abs=exit_margin_abs, exit_team_margin=exit_team_margin,
                    q1_fouls=q1f, q1_twofoul_sub_flag=q1flag,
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
    meta["team_rows"] = int(len(team_df))
    meta["player_rows"] = int(len(player_df))
    meta["dates_by_season"] = {}
    if len(team_df):
        for s in team_df["season"].unique():
            z = team_df[team_df["season"] == s]
            meta["dates_by_season"][str(s)] = [str(z["date_et"].min()),
                                               str(z["date_et"].max()),
                                               int(z["gid"].nunique())]
    log(f"PBP parsed: games={meta['games']} ({meta['by_season']}), "
        f"starter_games={meta['games_with_starters']}, player_rows={meta['player_rows']:,}")
    return team_df, player_df, meta


# ===========================================================================
# 3. PBP star-level events
# ===========================================================================
def build_pbp_star_features(pbp_team, pbp_player, box_all):
    if len(pbp_player) == 0:
        return pd.DataFrame(), pd.DataFrame()
    star_map = box_all[["gid", "pid", "star", "team"]].drop_duplicates(["gid", "pid"]).copy()
    pp = pbp_player.merge(star_map[["gid", "pid", "star"]], on=["gid", "pid"], how="left")
    pp["star"] = pd.to_numeric(pp.get("star", 0), errors="coerce").fillna(0).astype(int)
    sp = pp[pp["star"] == 1].copy()
    if len(sp):
        sp["exit_before6"] = (pd.to_numeric(sp["exit_remaining"], errors="coerce") >= 360.0).astype(int)
        sp["exit_ge15"] = (sp["exit_before6"] == 1) & (pd.to_numeric(sp["exit_margin_abs"], errors="coerce") >= 15.0)
        sp["lead_ge15"] = (sp["exit_before6"] == 1) & (pd.to_numeric(sp["exit_team_margin"], errors="coerce") >= 15.0)
        sp["exit_m"] = np.where(sp["exit_before6"] == 1,
                                pd.to_numeric(sp["exit_margin_abs"], errors="coerce"), np.nan)
        pg = sp.groupby(["gid", "team"], as_index=False).agg(
            star_n=("pid", "count"),
            exit_before6_n=("exit_before6", "sum"),
            exit_ge15_n=("exit_ge15", "sum"),
            lead_ge15_n=("lead_ge15", "sum"),
            exit_m_sum=("exit_m", "sum"),
            exit_m_n=("exit_m", "count"),
            exit_m_med=("exit_m", "median"),
            q1_2foul_star_n=("q1_twofoul_sub_flag", "sum"),
        )
        pg["exit_m_mean"] = pg["exit_m_sum"] / pg["exit_m_n"].clip(lower=1)
    else:
        pg = pd.DataFrame(columns=["gid", "team", "star_n", "exit_before6_n",
                                   "exit_ge15_n", "lead_ge15_n", "exit_m_sum", "exit_m_n",
                                   "exit_m_med", "exit_m_mean", "q1_2foul_star_n"])
    if len(pg) and len(pbp_team):
        dm = pbp_team.drop_duplicates(["gid", "team"]).set_index(["gid", "team"])["date_et"].to_dict()
        pg["date_et"] = [dm.get((g, t), "") for g, t in zip(pg["gid"], pg["team"])]
    pt = pbp_team.copy()
    if len(pg):
        pt = pt.merge(pg.drop(columns=["date_et"], errors="ignore"), on=["gid", "team"], how="left")
        for c in ["star_n", "exit_before6_n", "exit_ge15_n", "lead_ge15_n",
                  "exit_m_sum", "exit_m_n", "q1_2foul_star_n"]:
            pt[c] = pd.to_numeric(pt.get(c, 0), errors="coerce").fillna(0.0)
        pt["exit_m_mean"] = pd.to_numeric(pt.get("exit_m_mean", np.nan), errors="coerce")
        pt["any_q1_2foul_star"] = (pt["q1_2foul_star_n"] > 0).astype(float)
    else:
        for c in ["star_n", "exit_before6_n", "exit_ge15_n", "lead_ge15_n",
                  "exit_m_sum", "exit_m_n", "q1_2foul_star_n", "any_q1_2foul_star"]:
            pt[c] = 0.0
        pt["exit_m_mean"] = np.nan
    return pt, pg


# ===========================================================================
# 4. Prior coach feature builder (box + PBP, strictly prior date)
# ===========================================================================
THRESHOLDS = [8, 10, 12, 14, 15, 16, 18, 20, 22, 25]


def build_box_team_day(box_all, team_all):
    b = box_all.merge(
        team_all[["gid", "team", "margin_abs", "b2b"]].rename(columns={"team": "team"}),
        on=["gid", "team"], how="left")
    b["margin_abs"] = pd.to_numeric(b["margin_abs"], errors="coerce").fillna(0.0)
    b["star"] = pd.to_numeric(b["star"], errors="coerce").fillna(0).astype(int)
    pmm = pd.to_numeric(b["prior_min_mean"], errors="coerce")
    b["sat"] = ((b["star"] == 1) & (b["min"] <= 0.8 * pmm) & pmm.notna()).astype(int)
    b["star_ratio"] = np.where((b["star"] == 1) & pmm.gt(0) & np.isfinite(pmm),
                               b["min"] / pmm, np.nan)
    b["rot10"] = ((b["min"] >= 10.0) & (b["played"] == 1)).astype(int)
    b["b2b"] = pd.to_numeric(b.get("b2b", 0), errors="coerce").fillna(0).astype(int)
    cols = {}
    for t in THRESHOLDS:
        m = b["margin_abs"] >= t
        cols[f"sn{t}"] = (b["star"] * m).astype(float)
        cols[f"ss{t}"] = (b["sat"] * m).astype(float)
    cols["sn_all"] = b["star"].astype(float)
    cols["ss_all"] = b["sat"].astype(float)
    m_lt8 = b["margin_abs"] < 8
    cols["sn_lt8"] = (b["star"] * m_lt8).astype(float)
    cols["ss_lt8"] = (b["sat"] * m_lt8).astype(float)
    m_ge10 = b["margin_abs"] >= 10
    cols["sn_b2b10"] = (b["star"] * m_ge10 * b["b2b"]).astype(float)
    cols["ss_b2b10"] = (b["sat"] * m_ge10 * b["b2b"]).astype(float)
    cols["sn_nb10"] = (b["star"] * m_ge10 * (1 - b["b2b"])).astype(float)
    cols["ss_nb10"] = (b["sat"] * m_ge10 * (1 - b["b2b"])).astype(float)
    cols["star_ratio_sum"] = np.where(b["star"] == 1, b["star_ratio"], 0.0)
    cols["star_ratio_n"] = b["star"].astype(float)
    cols["star_ratio_ge15_sum"] = np.where((b["star"] == 1) & (b["margin_abs"] >= 15),
                                           b["star_ratio"], 0.0)
    cols["star_ratio_ge15_n"] = (b["star"] * (b["margin_abs"] >= 15)).astype(float)
    cols["rot10_sum"] = b["rot10"].astype(float)
    cols["rot10_n"] = (b["played"] == 1).astype(float)
    for k, v in cols.items():
        b[k] = v
    sumcols = [c for c in b.columns if c.startswith(("sn", "ss", "star_ratio", "rot10")) and
               c not in ("star",)]
    g = b.groupby(["gid", "team"], as_index=False).agg(
        date_et=("date_et", "first"), season=("season", "first"),
        margin_abs=("margin_abs", "first"), b2b=("b2b", "first"),
        **{c: (c, "sum") for c in sumcols})
    return g


def _prior_merge(team_day, query, cols, by_team=True):
    """Return prior cumulative sums (including rows from dates strictly before query)."""
    td = team_day.copy()
    td["dord"] = date_ord(td["date_et"])
    if by_team:
        td = td.sort_values(["team", "dord", "gid"])
        for c in cols:
            td["cum_" + c] = td.groupby("team")[c].cumsum()
        q = query[["team", "date_et"]].drop_duplicates().copy()
        q["qord"] = date_ord(q["date_et"])
        q = q.sort_values(["team", "qord"]).reset_index(drop=True)
        right = td[["team", "dord"] + ["cum_" + c for c in cols]].sort_values(["dord"]).reset_index(drop=True)
        out = pd.merge_asof(q.sort_values("qord"), right, by="team",
                            left_on="qord", right_on="dord",
                            direction="backward", allow_exact_matches=False)
        return out.drop(columns=["qord", "dord"], errors="ignore")
    else:
        td = td.sort_values(["dord", "gid"])
        for c in cols:
            td["cum_" + c] = td[c].cumsum()
        q = query[["date_et"]].drop_duplicates().copy()
        q["qord"] = date_ord(q["date_et"])
        q = q.sort_values("qord").reset_index(drop=True)
        right = td[["dord"] + ["cum_" + c for c in cols]].sort_values("dord").reset_index(drop=True)
        out = pd.merge_asof(q, right, left_on="qord", right_on="dord",
                            direction="backward", allow_exact_matches=False)
        return out.drop(columns=["qord", "dord"], errors="ignore")


def _eb_rate(sat, n, g_sat, g_n, fallback, K=KAPPA):
    g = (g_sat + 2.0 * fallback) / (g_n + 2.0)
    return (sat + K * g) / (n + K)


def build_prior_coach_features(box_team_day, pbp_star_team, query_df):
    log(f"building strictly-prior coach features for {query_df[['team','date_et']].drop_duplicates().shape[0]:,} team-dates ...")
    td = box_team_day.copy()
    td["team"] = td["team"].map(norm_team)
    td["date_et"] = td["date_et"].astype(str)
    q = query_df[["team", "date_et"]].drop_duplicates().copy()
    q["team"] = q["team"].map(norm_team)
    q["date_et"] = q["date_et"].astype(str)

    sum_cols = [f"sn{t}" for t in THRESHOLDS] + [f"ss{t}" for t in THRESHOLDS] + [
        "sn_all", "ss_all", "sn_lt8", "ss_lt8", "sn_b2b10", "ss_b2b10",
        "sn_nb10", "ss_nb10", "star_ratio_sum", "star_ratio_n",
        "star_ratio_ge15_sum", "star_ratio_ge15_n", "rot10_sum", "rot10_n"]
    # global prior by date
    gsum = _prior_merge(td, q, sum_cols, by_team=False)
    gsum = gsum.rename(columns={c: "g_" + c for c in gsum.columns if c.startswith("cum_")})
    gsum = gsum.rename(columns={c: c.replace("g_cum_", "g_") for c in gsum.columns})
    tsum = _prior_merge(td, q, sum_cols, by_team=True)
    tsum = tsum.rename(columns={c: c.replace("cum_", "") for c in tsum.columns})
    feat = q.merge(tsum, on=["team", "date_et"], how="left").merge(gsum, on=["date_et"], how="left")
    for c in sum_cols:
        if c in feat.columns:
            feat[c] = pd.to_numeric(feat[c], errors="coerce").fillna(0.0)
        if "g_" + c in feat.columns:
            feat["g_" + c] = pd.to_numeric(feat["g_" + c], errors="coerce").fillna(0.0)

    # prior game counts (team-games with star data)
    td["ngame"] = 1.0
    n_team = _prior_merge(td, q, ["ngame"], by_team=True).rename(columns={"cum_ngame": "coach_n_prior_games"})
    n_glob = _prior_merge(td, q, ["ngame"], by_team=False).rename(columns={"cum_ngame": "g_ngame"})
    feat = feat.merge(n_team, on=["team", "date_et"], how="left").merge(n_glob, on=["date_et"], how="left")
    feat["coach_n_prior_games"] = pd.to_numeric(feat["coach_n_prior_games"], errors="coerce").fillna(0.0)
    feat["g_ngame"] = pd.to_numeric(feat["g_ngame"], errors="coerce").fillna(0.0)

    # EB rates
    rate_fb = {10: 0.35, 12: 0.30, 15: 0.25, 20: 0.15, 25: 0.08, 8: 0.42, 14: 0.27,
               16: 0.22, 18: 0.18, 22: 0.11}
    for t in THRESHOLDS:
        feat[f"coach_pull_rate_ge{t}"] = _eb_rate(
            feat[f"ss{t}"], feat[f"sn{t}"], feat[f"g_ss{t}"], feat[f"g_sn{t}"], rate_fb[t])
    feat["coach_pull_rate_all"] = _eb_rate(feat["ss_all"], feat["sn_all"],
                                            feat["g_ss_all"], feat["g_sn_all"], 0.20)
    feat["coach_pull_rate_lt8"] = _eb_rate(feat["ss_lt8"], feat["sn_lt8"],
                                            feat["g_ss_lt8"], feat["g_sn_lt8"], 0.10)
    feat["coach_star_sit_rate_ge10"] = feat["coach_pull_rate_ge10"]
    feat["coach_star_sit_rate_ge15"] = feat["coach_pull_rate_ge15"]
    feat["coach_star_sit_rate_ge20"] = feat["coach_pull_rate_ge20"]
    feat["coach_star_sit_rate_ge25"] = feat["coach_pull_rate_ge25"]
    rate_b = _eb_rate(feat["ss_b2b10"], feat["sn_b2b10"], feat["g_ss_b2b10"],
                      feat["g_sn_b2b10"], 0.38)
    rate_nb = _eb_rate(feat["ss_nb10"], feat["sn_nb10"], feat["g_ss_nb10"],
                       feat["g_sn_nb10"], 0.32)
    feat["coach_b2b_pull_aggression"] = rate_b - rate_nb
    # star minute ratio drop in blowouts
    g_ratio = (feat["g_star_ratio_ge15_sum"] + 10.0 * 0.90) / (feat["g_star_ratio_ge15_n"] + 10.0)
    t_ratio = (feat["star_ratio_ge15_sum"] + KAPPA * g_ratio) / (feat["star_ratio_ge15_n"] + KAPPA)
    feat["coach_star_min_ratio_ge15"] = t_ratio
    feat["coach_star_min_drop_blowout"] = 1.0 - t_ratio
    g_depth = (feat["g_rot10_sum"] + 10.0) / (feat["g_rot10_n"] + 10.0)
    feat["coach_rotation_depth"] = (feat["rot10_sum"] + 10.0 * g_depth) / (feat["rot10_n"] + 10.0)
    # pull margin threshold: smallest threshold with EB sit rate >= 0.5, shrunk
    def _thr_row(row, prefix_ss, prefix_sn, pg_ss, pg_sn, use_global=False):
        for t in THRESHOLDS:
            if use_global:
                r = _eb_rate(row.get(f"g_{prefix_ss}{t}", 0.0), row.get(f"g_{prefix_sn}{t}", 0.0),
                             row.get(f"g_{pg_ss}{t}", 0.0), row.get(f"g_{pg_sn}{t}", 0.0), rate_fb[t])
            else:
                r = _eb_rate(row.get(f"{prefix_ss}{t}", 0.0), row.get(f"{prefix_sn}{t}", 0.0),
                             row.get(f"g_{pg_ss}{t}", 0.0), row.get(f"g_{pg_sn}{t}", 0.0), rate_fb[t])
            if r >= 0.5:
                return float(t)
        return 26.0
    g_thr = [_thr_row(r, "ss", "sn", "ss", "sn", use_global=True) for _, r in feat.iterrows()]
    t_thr = [_thr_row(r, "ss", "sn", "ss", "sn", use_global=False) for _, r in feat.iterrows()]
    feat["_g_thr"] = g_thr
    feat["_t_thr"] = t_thr
    w = feat["sn12"] / (feat["sn12"] + 10.0)
    feat["coach_pull_margin_threshold"] = w * feat["_t_thr"] + (1 - w) * feat["_g_thr"]
    feat["coach_pull_margin_median"] = feat["coach_pull_margin_threshold"]
    feat = feat.drop(columns=["_g_thr", "_t_thr"], errors="ignore")

    # ---------------- PBP prior features ----------------
    if pbp_star_team is not None and len(pbp_star_team):
        pt = pbp_star_team.copy()
        pt["team"] = pt["team"].map(norm_team)
        pt["date_et"] = pt["date_et"].astype(str)
        pt["ngame"] = 1.0
        pt["exit_m_mean"] = pd.to_numeric(pt.get("exit_m_mean", np.nan), errors="coerce")
        pt["pace_ratio"] = pd.to_numeric(pt.get("pace_ratio", np.nan), errors="coerce")
        pt["pace_ratio"] = pt["pace_ratio"].clip(0.2, 5.0)
        pcols = ["ngame", "star_n", "exit_before6_n", "exit_ge15_n", "lead_ge15_n",
                 "any_q1_2foul_star", "clos_swaps"]
        for c in pcols:
            pt[c] = pd.to_numeric(pt.get(c, 0.0), errors="coerce").fillna(0.0)
        # weighted sums for means
        pt["exit_m_w"] = pt["exit_m_mean"].fillna(0.0) * pt["exit_before6_n"].clip(lower=0)
        pt["exit_m_wn"] = np.where(pt["exit_m_mean"].notna() & (pt["exit_before6_n"] > 0),
                                   pt["exit_before6_n"], 0.0)
        pt["pace_w"] = pt["pace_ratio"].fillna(0.0)
        pt["pace_wn"] = pt["pace_ratio"].notna().astype(float)
        psum_cols = pcols + ["exit_m_w", "exit_m_wn", "pace_w", "pace_wn"]
        gpt = _prior_merge(pt, q, psum_cols, by_team=False).rename(columns={
            c: "g_" + c.replace("cum_", "") for c in _prior_merge(pt, q, psum_cols, by_team=False).columns
            if c.startswith("cum_")})
        tpt = _prior_merge(pt, q, psum_cols, by_team=True).rename(columns={
            c: c.replace("cum_", "") for c in _prior_merge(pt, q, psum_cols, by_team=True).columns})
        pfeat = q.merge(tpt, on=["team", "date_et"], how="left").merge(gpt, on=["date_et"], how="left")
        for c in psum_cols:
            if c in pfeat.columns:
                pfeat[c] = pd.to_numeric(pfeat[c], errors="coerce").fillna(0.0)
            if "g_" + c in pfeat.columns:
                pfeat["g_" + c] = pd.to_numeric(pfeat["g_" + c], errors="coerce").fillna(0.0)
        # mask PBP features where no prior PBP team-game exists
        has_pbp = pfeat["ngame"] > 0
        pfeat["pbp_n_prior_games"] = np.where(has_pbp, pfeat["ngame"], np.nan)
        pfeat["pbp_star_sit_before6_rate"] = np.where(
            has_pbp,
            _eb_rate(pfeat["exit_before6_n"], pfeat["star_n"],
                     pfeat["g_exit_before6_n"], pfeat["g_star_n"], 0.35), np.nan)
        pfeat["pbp_star_sit_ge15_rate"] = np.where(
            has_pbp,
            _eb_rate(pfeat["exit_ge15_n"], pfeat["star_n"],
                     pfeat["g_exit_ge15_n"], pfeat["g_star_n"], 0.20), np.nan)
        pfeat["pbp_lead_pull_ge15_rate"] = np.where(
            has_pbp,
            _eb_rate(pfeat["lead_ge15_n"], pfeat["star_n"],
                     pfeat["g_lead_ge15_n"], pfeat["g_star_n"], 0.10), np.nan)
        pfeat["pbp_q1_2foul_bench_rate"] = np.where(
            has_pbp,
            _eb_rate(pfeat["any_q1_2foul_star"], pfeat["ngame"],
                     pfeat["g_any_q1_2foul_star"], pfeat["g_ngame"], 0.15), np.nan)
        g_em = (pfeat["g_exit_m_w"] + 20.0 * 16.0) / (pfeat["g_exit_m_wn"] + 20.0)
        pfeat["pbp_q4_exit_margin_mean"] = np.where(
            has_pbp, (pfeat["exit_m_w"] + KAPPA * g_em) / (pfeat["exit_m_wn"] + KAPPA), np.nan)
        g_sw = (pfeat["g_clos_swaps"] + 10.0 * 1.0) / (pfeat["g_ngame"] + 10.0)
        pfeat["pbp_closing_swap_rate"] = np.where(
            has_pbp, (pfeat["clos_swaps"] + 10.0 * g_sw) / (pfeat["ngame"] + 10.0), np.nan)
        g_pr = (pfeat["g_pace_w"] + 5.0 * 1.0) / (pfeat["g_pace_wn"] + 5.0)
        pfeat["pbp_garbage_pace_collapse"] = np.where(
            has_pbp, (pfeat["pace_w"] + 5.0 * g_pr) / (pfeat["pace_wn"] + 5.0), np.nan)
        feat = feat.merge(
            pfeat[["team", "date_et", "pbp_n_prior_games", "pbp_star_sit_before6_rate",
                   "pbp_star_sit_ge15_rate", "pbp_lead_pull_ge15_rate",
                   "pbp_q1_2foul_bench_rate", "pbp_q4_exit_margin_mean",
                   "pbp_closing_swap_rate", "pbp_garbage_pace_collapse"]],
            on=["team", "date_et"], how="left")
    else:
        for c in ["pbp_n_prior_games", "pbp_star_sit_before6_rate", "pbp_star_sit_ge15_rate",
                  "pbp_lead_pull_ge15_rate", "pbp_q1_2foul_bench_rate",
                  "pbp_q4_exit_margin_mean", "pbp_closing_swap_rate",
                  "pbp_garbage_pace_collapse"]:
            feat[c] = np.nan
    log(f"coach features built: {feat.shape[0]:,} team-dates, "
        f"box prior games mean={feat['coach_n_prior_games'].mean():.1f}, "
        f"PBP matched share={feat['pbp_n_prior_games'].notna().mean():.3f}")
    return feat


# ===========================================================================
# 5. Historical panel + feature attachment
# ===========================================================================
HIST_COLS = [
    "gid", "pid", "date_et", "season", "market", "stat", "player", "team", "opp",
    "line", "nv_over", "po", "pu", "over", "actual", "min_actual", "min_mean",
    "min_sd", "sd_stat", "mean_stat", "z_mean", "pct_min24", "p_min_lt24",
    "starter_pf", "home", "rest_days", "b2b", "three_in_four", "four_in_six",
    "spread_proxy_home", "blowout_sens", "blowout_rate_prior", "t_blowout_game",
    "t_garbage_game", "pace_game", "margin_actual",
]


def load_hist():
    cols = pd.read_parquet(BASE_PATH).columns
    use = [c for c in HIST_COLS if c in cols]
    b = pd.read_parquet(BASE_PATH, columns=use).copy()
    n_raw = len(b)
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str).str[:10]
    b = b[~b["date_et"].map(ex_date)].copy()
    b["season"] = b["season"].astype(str)
    b["stat"] = b["stat"].astype(str).str.lower()
    if "market" not in b.columns:
        b["market"] = b["stat"].map({v: k for k, v in MARKET_STAT.items()})
    b["team"] = b["team"].map(norm_team)
    b["opp"] = b["opp"].map(norm_team)
    b["nn"] = b["player"].map(norm_name)
    for c in ["line", "nv_over", "po", "pu", "over", "actual", "min_actual", "min_mean",
              "min_sd", "sd_stat", "z_mean", "pct_min24", "p_min_lt24", "starter_pf",
              "home", "rest_days", "b2b", "three_in_four", "four_in_six",
              "spread_proxy_home", "blowout_sens", "blowout_rate_prior",
              "t_blowout_game", "t_garbage_game", "pace_game", "margin_actual"]:
        if c in b.columns:
            b[c] = pd.to_numeric(b[c], errors="coerce")
    b = b[b["min_actual"] > 0].copy()
    b = b[b["nv_over"].notna() & (b["nv_over"] > 0) & (b["nv_over"] < 1)].copy()
    b["y_over"] = b["over"].astype(float)
    b["starter"] = (b["starter_pf"] == 1).astype(float)
    b["star"] = ((b["starter"] == 1) & (b["min_mean"] >= 28.0)).astype(float)
    b["home_flag"] = b["home"].fillna(0).astype(float)
    sp = b["spread_proxy_home"].fillna(0.0)
    b["abs_spread"] = sp.abs()
    b["team_spread"] = np.where(b["home_flag"] == 1, sp, -sp)
    b["team_is_fav"] = (b["team_spread"] > 0).astype(float)
    b["team_is_dog"] = (b["team_spread"] < 0).astype(float)
    for st in STATS:
        b[f"stat_{st}"] = (b["stat"] == st).astype(float)
    # star age from player_features dob
    pf = pd.read_pickle(PF_PATH)
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    dob = pf[["gid", "pid", "dob"]].drop_duplicates(["gid", "pid"])
    b = b.merge(dob, on=["gid", "pid"], how="left")
    dd = pd.to_datetime(b["date_et"], errors="coerce")
    db = pd.to_datetime(b["dob"].astype(str).str[:10], errors="coerce")
    b["star_age"] = ((dd - db).dt.days / 365.25).astype(float)
    b["star_age"] = b["star_age"].fillna(27.0)
    audit = {
        "rows_raw": int(n_raw),
        "excluded_nov28_29": int(n_raw - len(b)),
        "rows": int(len(b)),
        "seasons": {str(k): int(v) for k, v in b["season"].value_counts().items()},
        "games": int(b["gid"].nunique()),
        "dates": [str(b["date_et"].min()), str(b["date_et"].max())],
        "star_rows_35_70": int(((b["star"] == 1) & b["pu"].between(0.35, 0.70)).sum()),
        "star_rows_65_90": int(((b["star"] == 1) & b["pu"].between(0.65, 0.90)).sum()),
        "fair_eq_ask_rate": float((b["nv_over"] - b["pu"]).abs().le(1e-9).mean()),
        "date_nunique": int(b["date_et"].nunique()),
    }
    try:
        legs = pd.read_parquet(HERE / "fs_parlay_legs.parquet",
                               columns=["sport", "price_source", "fair", "ask"])
        audit["banned_translated_main_fair_nba_rows"] = int(
            ((legs["sport"] == "NBA") & (legs["price_source"] == "translated_main_fair")).sum())
        audit["consensus_main_nba_rows"] = int(
            ((legs["sport"] == "NBA") & (legs["price_source"] == "consensus_main")).sum())
    except Exception:
        audit["banned_translated_main_fair_nba_rows"] = None
        audit["consensus_main_nba_rows"] = None
    log(f"historical panel rows={len(b):,}, games={audit['games']:,}, "
        f"seasons={audit['seasons']}, star 35-70={audit['star_rows_35_70']:,}, "
        f"star 65-90={audit['star_rows_65_90']:,}")
    return b, audit


def attach_hist_features(hist, box_all, team_dates, pbp_star_team):
    query = hist[["team", "date_et"]].drop_duplicates().copy()
    feat = build_prior_coach_features(box_all, pbp_star_team, query) if False else None
    return feat


def build_schedule_features(hist_df, f3_df, box_team_dates):
    """Rest days, B2B, next-day B2B from all known team game dates."""
    sched = box_team_dates[["team", "date_et"]].drop_duplicates().copy()
    extra = []
    if hist_df is not None and len(hist_df):
        extra.append(hist_df[["team", "date_et"]].drop_duplicates())
    if f3_df is not None and len(f3_df):
        extra.append(f3_df[["team_n", "date_et"]].rename(columns={"team_n": "team"}).drop_duplicates())
    if extra:
        sched = pd.concat([sched] + extra, ignore_index=True).drop_duplicates()
    sched["team"] = sched["team"].map(norm_team)
    sched["date_et"] = sched["date_et"].astype(str)
    sched["dord"] = date_ord(sched["date_et"])
    sched_set = set(zip(sched["team"], sched["dord"]))
    s2 = sched.sort_values(["team", "dord"]).reset_index(drop=True)
    s2["next_day_b2b"] = [1 if (t, d + 1) in sched_set else 0
                          for t, d in zip(s2["team"], s2["dord"])]
    # prior game date for rest days
    s2["prev_dord"] = s2.groupby("team")["dord"].shift(1)
    s2["rest_days_sched"] = (s2["dord"] - s2["prev_dord"])
    s2["b2b_sched"] = (s2["rest_days_sched"] == 1).astype(int)
    return s2[["team", "date_et", "next_day_b2b", "rest_days_sched", "b2b_sched"]]


# ===========================================================================
# 6. Feature sets and panel construction
# ===========================================================================
BASE_FEATS = [
    "line", "min_mean", "min_sd", "sd_stat", "z_mean", "pct_min24", "p_min_lt24",
    "rest_days", "b2b", "three_in_four", "home_flag", "abs_spread", "team_spread",
    "team_is_fav", "star_age", "blowout_rate_prior", "t_blowout_game",
    "t_garbage_game", "pace_game", "stat_pts", "stat_reb", "stat_ast", "stat_tpm",
]
PULL_FEATS = [
    "coach_pull_margin_median", "coach_star_sit_rate_ge10",
    "coach_star_sit_rate_ge15", "coach_star_sit_rate_ge20",
    "coach_star_sit_rate_ge25", "coach_pull_rate_all", "coach_pull_rate_lt8",
    "coach_b2b_pull_aggression", "coach_star_min_drop_blowout",
    "coach_rotation_depth",
]
INTERACT_EXTRA = [
    "abs_spread_ge85", "abs_spread_ge105", "abs_spread_ge125",
    "pull_x_abs_ge85", "pull_x_abs_ge105", "pull_x_abs_ge125",
    "fav_x_pull", "dog_x_pull", "star_age_x_pull", "min_mean_x_pull",
    "pct_min24_x_pull", "b2b_x_pull", "next_day_b2b", "next_day_b2b_x_pull",
    "next_day_b2b_x_abs_spread", "coach_pull_margin_minus_spread",
    "star_age_x_spread", "min_load_x_spread",
]
CREATIVE_EXTRA = [
    "coach_pull_x_pace", "coach_pull_x_opp_pace", "coach_pull_x_fav",
    "coach_pull_x_dog", "coach_pull_x_rotation", "coach_pull_x_next_b2b",
    "garbage_pull_index", "coach_pull_x_age30", "coach_pull_x_spread125_ge15",
    "coach_min_drop_x_spread105",
]
PBP_FEATS = [
    "pbp_q4_exit_margin_mean", "pbp_star_sit_before6_rate",
    "pbp_star_sit_ge15_rate", "pbp_lead_pull_ge15_rate",
    "pbp_q1_2foul_bench_rate", "pbp_closing_swap_rate",
    "pbp_garbage_pace_collapse",
]
VARIANTS = {
    "M_BASE": BASE_FEATS,
    "M_PULL": BASE_FEATS + PULL_FEATS,
    "M_INTERACT": BASE_FEATS + PULL_FEATS + INTERACT_EXTRA,
    "M_CREATIVE": BASE_FEATS + PULL_FEATS + INTERACT_EXTRA + CREATIVE_EXTRA,
}
T2735U_CANDIDATES = [
    "coach_pull_margin_minus_spread", "pull_x_abs_ge85", "pull_x_abs_ge105",
    "pull_x_abs_ge125", "fav_x_pull", "dog_x_pull", "star_age_x_pull",
    "min_mean_x_pull", "pct_min24_x_pull", "b2b_x_pull", "next_day_b2b_x_pull",
    "coach_pull_x_pace", "coach_pull_x_opp_pace", "coach_pull_x_fav",
    "coach_pull_x_dog", "coach_pull_x_rotation", "coach_pull_x_next_b2b",
    "garbage_pull_index", "coach_pull_x_age30", "coach_pull_x_spread125_ge15",
    "coach_min_drop_x_spread105",
]

PRIMARY_MODEL = "M_INTERACT"


def add_interactions(df):
    d = df.copy()
    asp = pd.to_numeric(d.get("abs_spread", 0.0), errors="coerce").fillna(0.0)
    pull = pd.to_numeric(d["coach_star_sit_rate_ge15"], errors="coerce").fillna(0.25)
    pmed = pd.to_numeric(d["coach_pull_margin_median"], errors="coerce").fillna(20.0)
    age = pd.to_numeric(d.get("star_age", 27.0), errors="coerce").fillna(27.0)
    mm = pd.to_numeric(d.get("min_mean", 30.0), errors="coerce").fillna(30.0)
    p24 = pd.to_numeric(d.get("pct_min24", 0.5), errors="coerce").fillna(0.5)
    b2b = pd.to_numeric(d.get("b2b", 0.0), errors="coerce").fillna(0.0)
    ndb = pd.to_numeric(d.get("next_day_b2b", 0.0), errors="coerce").fillna(0.0)
    fav = pd.to_numeric(d.get("team_is_fav", 0.0), errors="coerce").fillna(0.0)
    dog = pd.to_numeric(d.get("team_is_dog", 0.0), errors="coerce").fillna(0.0)
    pace = pd.to_numeric(d.get("pace_game", 100.0), errors="coerce").fillna(100.0)
    opp_pace = pd.to_numeric(d.get("opp_pace_game", pace), errors="coerce").fillna(100.0)
    rot = pd.to_numeric(d.get("coach_rotation_depth", 10.0), errors="coerce").fillna(10.0)
    drop = pd.to_numeric(d.get("coach_star_min_drop_blowout", 0.1), errors="coerce").fillna(0.1)
    d["abs_spread_ge85"] = (asp >= 8.5).astype(float)
    d["abs_spread_ge105"] = (asp >= 10.5).astype(float)
    d["abs_spread_ge125"] = (asp >= 12.5).astype(float)
    d["pull_x_abs_ge85"] = pull * d["abs_spread_ge85"]
    d["pull_x_abs_ge105"] = pull * d["abs_spread_ge105"]
    d["pull_x_abs_ge125"] = pull * d["abs_spread_ge125"]
    d["fav_x_pull"] = fav * pull
    d["dog_x_pull"] = dog * pull
    d["star_age_x_pull"] = age * pull
    d["min_mean_x_pull"] = mm * pull
    d["pct_min24_x_pull"] = p24 * pull
    d["b2b_x_pull"] = b2b * pull
    d["next_day_b2b"] = ndb
    d["next_day_b2b_x_pull"] = ndb * pull
    d["next_day_b2b_x_abs_spread"] = ndb * asp
    d["coach_pull_margin_minus_spread"] = pmed - asp
    d["star_age_x_spread"] = age * asp
    d["min_load_x_spread"] = mm * asp
    # creative
    d["coach_pull_x_pace"] = pull * (pace / 100.0)
    d["coach_pull_x_opp_pace"] = pull * (opp_pace / 100.0)
    d["coach_pull_x_fav"] = pull * fav
    d["coach_pull_x_dog"] = pull * dog
    d["coach_pull_x_rotation"] = pull * rot
    d["coach_pull_x_next_b2b"] = pull * ndb
    d["garbage_pull_index"] = (pmed - asp) * pull
    d["coach_pull_x_age30"] = pull * (age >= 30).astype(float)
    d["coach_pull_x_spread125_ge15"] = pull * (asp >= 12.5).astype(float)
    d["coach_min_drop_x_spread105"] = drop * (asp >= 10.5).astype(float)
    return d


def hist_side_panel(df, cell, train_all_under=False):
    if cell == "STAR_UNDER_MAIN_35_70":
        mask = (df["star"] == 1) & df["pu"].between(0.35, 0.70) & df["nv_over"].notna()
    elif train_all_under:
        # historical alt lines are absent pre-2026-27: train the high-band model on all
        # main-line star-under rows 35-95c so the market-offset model sees the full price range
        mask = (df["star"] == 1) & df["pu"].between(0.35, 0.95) & df["nv_over"].notna()
    else:
        mask = (df["star"] == 1) & df["pu"].between(0.65, 0.90) & df["nv_over"].notna()
    out = df[mask].copy()
    out["y"] = 1.0 - out["y_over"]
    out["p_market"] = 1.0 - out["nv_over"].clip(1e-6, 1 - 1e-6)
    out["p_B1"] = np.clip(out["p_market"].astype(float), 1e-4, 1 - 1e-4)
    out["ask"] = out["pu"].astype(float)
    out["cost"] = out["ask"] + taker_fee(out["ask"].to_numpy(float))
    out["profit"] = out["y"].astype(float) - out["cost"]
    out["side"] = "no"
    return out


def f3_side_panel(df, cell):
    if cell == "STAR_UNDER_MAIN_35_70":
        mask = (df["star"] == 1) & (df["side_l"] == "no") & (df["is_main"] == 1) & \
               df["no_ask"].between(0.35, 0.70)
    elif cell == "STAR_NO_HIGH_65_90":
        mask = (df["star"] == 1) & (df["side_l"] == "no") & (df["is_main"] == 0) & \
               df["no_ask"].between(0.65, 0.90)
    elif cell == "STAR_NO_MAIN_65_90":
        mask = (df["star"] == 1) & (df["side_l"] == "no") & (df["is_main"] == 1) & \
               df["no_ask"].between(0.65, 0.90)
    else:
        mask = (df["star"] == 1) & (df["side_l"] == "no") & \
               df["no_ask"].between(0.65, 0.90)
    out = df[mask].copy()
    out["y"] = out["y_no"].astype(float)
    out["p_market"] = out["mid_no"].astype(float).clip(1e-6, 1 - 1e-6)
    out["p_B1"] = out["p_market"]
    out["ask"] = out["no_ask"].astype(float)
    out["cost"] = out["ask"] + taker_fee(out["ask"].to_numpy(float))
    out["profit"] = out["y"].astype(float) - out["cost"]
    out["date_et"] = out["date_et"].astype(str)
    return out


def trigger_masks(cell, d):
    out = {}
    pull = pd.to_numeric(d.get("coach_star_sit_rate_ge15", 0.0), errors="coerce").fillna(0.25)
    med = float(pull.median()) if len(pull) else 0.25
    hp = (pull >= med).astype(float)
    asp = pd.to_numeric(d.get("abs_spread", 0.0), errors="coerce").fillna(0.0)
    out["HIGH_PULL"] = hp == 1
    out["HIGH_PULL_SPREAD_GE85"] = (hp == 1) & (asp >= 8.5)
    out["HIGH_PULL_SPREAD_GE105"] = (hp == 1) & (asp >= 10.5)
    out["HIGH_PULL_SPREAD_GE125"] = (hp == 1) & (asp >= 12.5)
    out["HIGH_PULL_FAV"] = (hp == 1) & (pd.to_numeric(d.get("team_is_fav", 0), errors="coerce").fillna(0) == 1)
    out["HIGH_PULL_DOG"] = (hp == 1) & (pd.to_numeric(d.get("team_is_dog", 0), errors="coerce").fillna(0) == 1)
    out["NEXT_B2B_HIGH_PULL"] = (hp == 1) & (pd.to_numeric(d.get("next_day_b2b", 0), errors="coerce").fillna(0) == 1)
    out["SPREAD_GE125"] = asp >= 12.5
    return out


def fit_predict(tr, te, feats):
    feats = [f for f in feats if f in tr.columns]
    Xtr = tr[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = te[[f for f in feats if f in te.columns]].apply(pd.to_numeric, errors="coerce").to_numpy(float) \
        if all(f in te.columns for f in feats) else np.column_stack([
            pd.to_numeric(te[f], errors="coerce").to_numpy(float) if f in te.columns
            else np.full(len(te), np.nan) for f in feats])
    mdl = OffsetLogit(C=C_MODEL).fit(Xtr, tr["y"].to_numpy(float),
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


def eval_roi_arm(sub, cell, trigger, family, fold, model):
    if len(sub) < MIN_ROI_N:
        return None
    roi = boot_roi(sub["profit"].to_numpy(float), sub["cost"].to_numpy(float),
                   sub["gid"].astype(str).to_numpy(), sub["date_et"].astype(str).to_numpy(),
                   seed=next_seed(), B=B_BOOT)
    roi["hit_rate"] = float(sub["y"].mean())
    roi["mean_ask"] = float(sub["ask"].mean())
    roi["n_games"] = int(sub["gid"].nunique())
    roi["n_dates"] = int(sub["date_et"].nunique())
    rec = add_roi_test(f"{fold}|{cell}|{model}|{trigger}|roi", family, fold, cell,
                       model, "roi", roi,
                       extra={"hit_rate": roi["hit_rate"], "mean_ask": roi["mean_ask"],
                              "n_dates": roi["n_dates"], "n_games": roi["n_games"]})
    return rec


def run_hist_folds(hist):
    log("running historical F1/F2 walk-forward ...")
    out = {}
    preds_rows = []
    for fold in FOLDS:
        fname = fold["name"]
        tr_seasons, te_season = fold["train"], fold["test"]
        fout = {"fold": fname, "train_seasons": tr_seasons, "test_season": te_season,
                "cells": {}}
        for cell in HIST_CELLS:
            tr = hist_side_panel(hist[hist["season"].isin(tr_seasons)], cell,
                                 train_all_under=(cell == "STAR_NO_HIGH_65_90"))
            te = hist_side_panel(hist[hist["season"] == te_season], cell)
            if len(tr) < MIN_CELL_N or len(te) < MIN_CELL_N:
                fout["cells"][cell] = {"n_train": int(len(tr)), "n_test": int(len(te)),
                                       "insufficient": True}
                continue
            c_out = {"n_train": int(len(tr)), "n_test": int(len(te)),
                     "n_games_train": int(tr["gid"].nunique()),
                     "n_games_test": int(te["gid"].nunique()),
                     "test_hit_rate": float(te["y"].mean()),
                     "test_mean_ask": float(te["ask"].mean()),
                     "models": {}}
            preds = {}
            for vname, feats in VARIANTS.items():
                p, nf = fit_predict(tr, te, feats)
                preds[vname] = p
                bm = boot_two_metrics(te["y"].to_numpy(float), p,
                                      te["p_B1"].to_numpy(float),
                                      te["gid"].astype(str).to_numpy(),
                                      te["date_et"].astype(str).to_numpy(),
                                      seed=next_seed(), B=B_BOOT)
                c_out["models"][vname] = {
                    "n_features": nf, "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                    "ci_gid_brier": bm["ci_gid"]["d_brier"], "ci_date_brier": bm["ci_date"]["d_brier"],
                    "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                    "p_cons_brier": bm["p_cons"]["d_brier"], "p_cons_ll": bm["p_cons"]["d_ll"],
                    "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                    "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
                }
                add_score_test(f"{fname}|{cell}|{vname}|score", "hist_score", fname,
                               cell, vname, "brier_ll", bm)
            # ROI arms (real-vig under ask pu + exact fee)
            tmasks = trigger_masks(cell, te)
            for tname, mask in tmasks.items():
                sub = te[mask].copy()
                if len(sub) >= MIN_ROI_N:
                    rec = eval_roi_arm(sub, cell, tname, "hist_roi", fname, "TRIGGER_ONLY")
                    if rec:
                        c_out.setdefault("roi_arms", {})[tname] = {
                            "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"],
                            "ci_date": rec["ci_date"], "hit_rate": rec["hit_rate"]}
            for vname in ("M_INTERACT", "M_CREATIVE"):
                p = preds[vname]
                edge = p > (te["ask"].to_numpy(float) + taker_fee(te["ask"].to_numpy(float))) + 0.02
                for tname, mask in tmasks.items():
                    sub = te[mask & edge].copy()
                    if len(sub) >= MIN_ROI_N:
                        rec = eval_roi_arm(sub, cell, f"{tname}_EDGE02", "hist_roi",
                                           fname, vname)
                        if rec:
                            c_out.setdefault("roi_arms", {})[f"{tname}_EDGE02_{vname}"] = {
                                "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"],
                                "ci_date": rec["ci_date"], "hit_rate": rec["hit_rate"]}
                sub = te[edge].copy()
                if len(sub) >= MIN_ROI_N:
                    rec = eval_roi_arm(sub, cell, "ALL_EDGE02", "hist_roi", fname, vname)
                    if rec:
                        c_out.setdefault("roi_arms", {})[f"ALL_EDGE02_{vname}"] = {
                            "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"],
                            "ci_date": rec["ci_date"], "hit_rate": rec["hit_rate"]}
            # OOS prediction rows for primary model
            p = preds[PRIMARY_MODEL]
            z = te[["gid", "pid", "date_et", "y", "p_market", "ask"]].copy()
            z["p_model"] = p
            z["outcome"] = z["y"].astype(float).round().astype(int)
            z["split"] = fold["name"]
            z["fold"] = fold["name"]
            z["cell"] = cell
            z["model"] = PRIMARY_MODEL
            z["ticker"] = te["ticker"].astype(str).to_numpy() if "ticker" in te.columns else ""
            preds_rows.append(z)
            fout["cells"][cell] = c_out
            log(f"  {fname} {cell}: train={len(tr):,} test={len(te):,} "
                f"M_INTERACT dBrier={c_out['models']['M_INTERACT']['d_brier']:+.5f} "
                f"dLL={c_out['models']['M_INTERACT']['d_ll']:+.5f}")
        out[fname] = fout

    # t2735u single-candidate WF tests (incremental over BASE+PULL)
    t2735 = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr_seasons, te_season = fold["train"], fold["test"]
        t2735[fname] = {}
        for cell in HIST_CELLS:
            tr = hist_side_panel(hist[hist["season"].isin(tr_seasons)], cell,
                                 train_all_under=(cell == "STAR_NO_HIGH_65_90"))
            te = hist_side_panel(hist[hist["season"] == te_season], cell)
            if len(tr) < MIN_CELL_N or len(te) < MIN_CELL_N:
                continue
            base = BASE_FEATS + PULL_FEATS
            t2735[fname][cell] = {}
            for cand in T2735U_CANDIDATES:
                feats = base + [cand]
                p, _ = fit_predict(tr, te, feats)
                bm = boot_two_metrics(te["y"].to_numpy(float), p,
                                      te["p_B1"].to_numpy(float),
                                      te["gid"].astype(str).to_numpy(),
                                      te["date_et"].astype(str).to_numpy(),
                                      seed=next_seed(), B=B_BOOT)
                t2735[fname][cell][cand] = {
                    "n": int(bm["n"]), "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                    "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                    "p_cons_ll": bm["p_cons"]["d_ll"],
                }
                add_score_test(f"{fname}|{cell}|T2735U_{cand}|score", "t2735u", fname,
                               cell, f"T2735U_{cand}", "brier_ll", bm)
    return out, t2735, preds_rows


# ===========================================================================
# 7. F3 Dec-2026 real Kalshi panel
# ===========================================================================
def build_f3_panel(hist, box_2026, box_team_2026, res_map):
    log("building Dec-2026 F3 real Kalshi player-prop panel ...")
    res_df = pd.DataFrame({"ticker": list(res_map.keys()),
                           "y_yes_res": list(res_map.values())})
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
    cov["quote_live_rows"] = int(con.execute(
        f"""SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
              AND pregame=false""").fetchone()[0])
    cov["results_finalized_binary"] = int(len(res_map))
    dec_settled = con.execute(f"""
        SELECT q.ticker, any_value(q.sport) sport, any_value(q.series) series,
               any_value(q.game_start_utc) gst
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.game_start_utc IS NOT NULL
        GROUP BY q.ticker
    """).df()
    dec_settled["date"] = pd.to_datetime(dec_settled["gst"], utc=True, errors="coerce") \
        .dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    dec_settled = dec_settled[(dec_settled["date"] >= "2026-12-01") &
                              (dec_settled["date"] <= "2026-12-31") &
                              ~dec_settled["date"].str.slice(5, 10).isin(NOV_EXCL)]
    nba_dec = dec_settled[(dec_settled["sport"] == "NBA") &
                          (dec_settled["series"].isin(PROP_SERIES))]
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
    entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce") \
        .dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31") &
                  ~entry["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry["ticker"] = entry["ticker"].astype(str)
    entry["side_l"] = entry["side"].astype(str).str.lower()
    for c in ["bid", "ask", "line", "proj_minutes"]:
        entry[c] = pd.to_numeric(entry[c], errors="coerce")
    entry = entry.merge(res_df, on="ticker", how="inner")
    entry = entry[entry["y_yes_res"].notna()].copy()
    yes = entry[entry["side_l"] == "yes"].rename(
        columns={"bid": "yes_bid", "ask": "yes_ask"}).copy()
    no = entry[entry["side_l"] == "no"].rename(
        columns={"bid": "no_bid", "ask": "no_ask"}).copy()
    x = yes[["ticker", "series", "line", "player", "team", "game_key", "game_id", "date",
             "minutes_to_tip", "yes_bid", "yes_ask", "proj_minutes", "y_yes_res"]].merge(
        no[["ticker", "no_bid", "no_ask"]], on="ticker", how="inner")
    x = x[(x["yes_ask"] > 0) & (x["yes_ask"] < 1) & (x["no_ask"] > 0) & (x["no_ask"] < 1) &
          (x["yes_ask"] - x["yes_bid"] >= 0) &
          (x["yes_ask"] - x["yes_bid"] <= SPREAD_MAX + 1e-9) &
          (x["no_ask"] - x["no_bid"] >= 0) &
          (x["no_ask"] - x["no_bid"] <= SPREAD_MAX + 1e-9)].copy()
    x["mid_yes"] = (x["yes_bid"] + x["yes_ask"]) / 2.0
    x["mid_no"] = (x["no_bid"] + x["no_ask"]) / 2.0
    x["market"] = x["series"].map(SERIES_STAT)
    x["team_n"] = x["team"].map(norm_team)
    x["nn"] = x["player"].map(norm_name)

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
        spg = sp.groupby("game_id", as_index=False).agg(abs_spread=("line", "max"))
        fav = sp.sort_values("line", ascending=False).drop_duplicates("game_id")[["game_id", "fav_team"]]
        spg = spg.merge(fav, on="game_id", how="left")
    else:
        spg = pd.DataFrame(columns=["game_id", "abs_spread", "fav_team"])
    con.close()

    # main line per (date, game_key, series, nn) via mid_yes distance to 0.5
    x["d50"] = (x["mid_yes"] - 0.5).abs()
    main = (x.sort_values(["date", "game_key", "series", "nn", "d50", "line", "ticker"])
            .groupby(["date", "game_key", "series", "nn"], sort=False).head(1)
            [["date", "game_key", "series", "nn", "line"]]
            .rename(columns={"line": "main_line"}))
    x = x.merge(main, on=["date", "game_key", "series", "nn"], how="left")
    x["is_main"] = (x["line"] == x["main_line"]).astype(int)

    # map to 2026-27 box
    bmap, bmap2 = {}, {}
    if len(box_2026):
        for r in box_2026.itertuples(index=False):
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
            gid=str(br.gid), pid=str(br.pid), date_et=str(r.date), season="2026-27",
            ticker=str(r.ticker), series=str(r.series), market=str(r.market),
            line=float(r.line), player=str(r.player), nn=norm_name(r.player),
            team=norm_team(getattr(br, "team", r.team_n)), team_n=norm_team(br.team),
            game_key=str(r.game_key), game_id=str(r.game_id),
            y_yes=float(r.y_yes_res), y_no=1.0 - float(r.y_yes_res),
            yes_bid=float(r.yes_bid), yes_ask=float(r.yes_ask),
            no_bid=float(r.no_bid), no_ask=float(r.no_ask),
            mid_yes=float(r.mid_yes), mid_no=float(r.mid_no),
            minutes_to_tip=float(r.minutes_to_tip),
            proj_minutes=float(r.proj_minutes) if pd.notna(r.proj_minutes) else np.nan,
            starter=int(getattr(br, "starter", 0)),
            box_min=float(getattr(br, "min", 0.0)),
            posg=str(getattr(br, "posg", "")),
            is_main=int(r.is_main), main_line=float(r.main_line) if pd.notna(r.main_line) else np.nan,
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
    f3["side_l"] = "no"

    # opponent / home / spread
    bt = box_team_2026.copy() if len(box_team_2026) else pd.DataFrame()
    if len(bt):
        bt["team"] = bt["team"].map(norm_team)
        bt["opp"] = bt["opp"].map(norm_team)
        f3 = f3.merge(bt[["gid", "team", "opp", "home"]].drop_duplicates(["gid", "team"])
                      .rename(columns={"team": "team_n", "opp": "opp_n", "home": "home_flag"}),
                      on=["gid", "team_n"], how="left")
    if "opp_n" not in f3.columns:
        f3["opp_n"] = ""
    f3["opp_n"] = f3["opp_n"].fillna("")
    f3["home_flag"] = pd.to_numeric(f3.get("home_flag", 0), errors="coerce").fillna(0.0)
    f3["abs_spread"] = f3["game_id"].map(spg.set_index("game_id")["abs_spread"]) if len(spg) else np.nan
    f3["abs_spread"] = pd.to_numeric(f3["abs_spread"], errors="coerce").fillna(9.0)
    fav_map = spg.set_index("game_id")["fav_team"].to_dict() if len(spg) else {}
    f3["fav_team"] = f3["game_id"].map(fav_map)
    f3["team_spread"] = np.where(f3["team_n"] == f3["fav_team"], f3["abs_spread"], -f3["abs_spread"])
    f3["team_is_fav"] = (f3["team_spread"] > 0).astype(float)
    f3["team_is_dog"] = (f3["team_spread"] < 0).astype(float)

    # prior player minutes from box_all (strictly prior date) & 2025-26 stat priors
    h25 = hist[hist["season"] == "2025-26"].copy()
    p25 = h25.drop_duplicates(["gid", "pid"])
    pm_map = p25.groupby("nn")["min_actual"].agg(["mean", "std"]).to_dict("index")
    pstat = h25.groupby(["nn", "stat"])["actual"].agg(["mean", "std"])
    # prior min from box cumulative by pid/date
    box_all_local = box_2026  # placeholder; actual box_all passed via global below
    stat_mean_map = {(k[0], k[1]): float(v) for k, v in pstat["mean"].items()}
    stat_sd_map = {(k[0], k[1]): float(v) for k, v in pstat["std"].fillna(0).items()}
    f3["mean_stat_prior"] = [stat_mean_map.get((nn, st), np.nan)
                             for nn, st in zip(f3["nn"], f3["market"])]
    f3["sd_stat_prior"] = [stat_sd_map.get((nn, st), np.nan)
                           for nn, st in zip(f3["nn"], f3["market"])]
    f3["sd_stat"] = f3["sd_stat_prior"].fillna(3.0).clip(lower=0.5)
    f3["z_mean"] = ((f3["line"] - f3["mean_stat_prior"]) / f3["sd_stat"]).fillna(0.0)
    f3["min_mean"] = f3["nn"].map({k: v["mean"] for k, v in pm_map.items()})
    f3["min_sd"] = f3["nn"].map({k: v["std"] for k, v in pm_map.items()}).fillna(5.0)
    f3["pct_min24"] = f3["nn"].map(p25.assign(lt24=(p25["min_actual"] < 24).astype(float))
                                   .groupby("nn")["lt24"].mean())
    for c in ["min_mean", "pct_min24"]:
        f3[c] = pd.to_numeric(f3[c], errors="coerce")
    f3["min_mean"] = f3["min_mean"].fillna(
        pd.Series(np.where(f3["starter"] == 1, 30.0, 20.0), index=f3.index))
    f3["pct_min24"] = f3["pct_min24"].fillna(0.5)
    f3["p_min_lt24"] = f3["pct_min24"]
    f3["star"] = ((f3["starter"] == 1) & (f3["min_mean"] >= 28.0)).astype(float)
    f3["star_age"] = 27.0
    # dob mapping from player_features
    pf = pd.read_pickle(PF_PATH)
    pf["pid"] = pf["pid"].astype(str)
    dob_by_pid = pf.drop_duplicates("pid").set_index("pid")["dob"].astype(str).str[:10].to_dict()
    f3["_age_pid"] = f3["pid"].map(dob_by_pid)
    dd = pd.to_datetime(f3["date_et"], errors="coerce")
    db = pd.to_datetime(f3["_age_pid"], errors="coerce")
    f3["star_age"] = ((dd - db).dt.days / 365.25).astype(float).fillna(27.0)
    f3 = f3.drop(columns=["_age_pid"], errors="ignore")
    # team prior context from 2025-26 team means (causal)
    p25_team = p25.groupby("team")[["blowout_rate_prior", "t_blowout_game",
                                    "t_garbage_game", "pace_game"]].mean()
    for c in ["blowout_rate_prior", "t_blowout_game", "t_garbage_game", "pace_game"]:
        f3[c] = f3["team_n"].map(p25_team[c]).fillna(float(hist[c].median()))
    for st in STATS:
        f3[f"stat_{st}"] = (f3["market"] == st).astype(float)
    # schedule features from box_team_2026 dates + F3 dates
    f3["date_et"] = f3["date_et"].astype(str)
    f3["rest_days"] = 2.0
    f3["b2b"] = 0.0
    f3["three_in_four"] = 0.0
    f3["next_day_b2b"] = 0.0
    f3["blowout_sens"] = 0.0
    f3["opp_pace_game"] = f3["pace_game"]
    f3["star_age_x_spread"] = f3["star_age"] * f3["abs_spread"]
    f3["min_load_x_spread"] = f3["min_mean"] * f3["abs_spread"]

    # ET audit: quote vs box vs PBP dates
    if len(box_2026):
        bdate = box_2026.drop_duplicates("gid").set_index("gid")["date_et"].to_dict()
        f3["box_date"] = f3["gid"].map(bdate)
    else:
        f3["box_date"] = f3["date_et"]
    et_mismatch_box = int((f3["box_date"].notna() &
                           (f3["box_date"].astype(str) != f3["date_et"].astype(str))).sum())
    cov.update({
        "featured_tickers": int(f3["ticker"].nunique()),
        "featured_rows": int(len(f3)),
        "featured_et_dates": int(f3["date_et"].nunique()),
        "featured_games": int(f3["gid"].nunique()),
        "featured_date_range": [str(f3["date_et"].min()), str(f3["date_et"].max())],
        "main_line_rows": int(f3["is_main"].sum()),
        "alt_line_rows": int((f3["is_main"] == 0).sum()),
        "et_mismatch_quote_vs_box": et_mismatch_box,
        "translated_main_fair_used": 0,
    })
    log(f"F3 matched rows={len(f3):,}, tickers={cov['featured_tickers']:,}, "
        f"dates={cov['featured_et_dates']}, games={cov['featured_games']}, "
        f"main={cov['main_line_rows']:,}, alt={cov['alt_line_rows']:,}, "
        f"unmatched={n_unmatched}, dnp={n_dnp}, ET mismatch={et_mismatch_box}")
    return f3, cov, spg


# ===========================================================================
# 8. F3 evaluation
# ===========================================================================
def train_final_models(hist):
    models = {}
    for cell in HIST_CELLS:
        tr = hist_side_panel(hist, cell, train_all_under=(cell == "STAR_NO_HIGH_65_90"))
        models[cell] = {}
        if len(tr) < MIN_CELL_N:
            continue
        for vname, feats in VARIANTS.items():
            fs = [f for f in feats if f in tr.columns]
            X = tr[fs].apply(pd.to_numeric, errors="coerce").to_numpy(float)
            mdl = OffsetLogit(C=C_MODEL).fit(X, tr["y"].to_numpy(float),
                                              logit(tr["p_B1"].to_numpy(float)))
            models[cell][vname] = (mdl, fs)
    return models


def train_pbp_model(hist):
    """Supplementary arm: train on 2025-26 only (PBP available), predict F3."""
    tr = hist_side_panel(hist[hist["season"] == "2025-26"], "STAR_UNDER_MAIN_35_70")
    tr2 = hist_side_panel(hist[hist["season"] == "2025-26"], "STAR_NO_HIGH_65_90",
                          train_all_under=True)
    out = {}
    for cell_name, trx in (("STAR_UNDER_MAIN_35_70", tr), ("STAR_NO_HIGH_65_90", tr2)):
        fs = [f for f in (BASE_FEATS + PULL_FEATS + INTERACT_EXTRA + PBP_FEATS)
              if f in trx.columns]
        trx = trx[trx["pbp_n_prior_games"].notna()].copy() if "pbp_n_prior_games" in trx.columns else trx
        if len(trx) < MIN_CELL_N:
            continue
        mdl = OffsetLogit(C=C_MODEL).fit(
            trx[fs].apply(pd.to_numeric, errors="coerce").to_numpy(float),
            trx["y"].to_numpy(float), logit(trx["p_B1"].to_numpy(float)))
        out[cell_name] = (mdl, fs)
    return out


def predict_f3(sub, models, cell, pbp_models=None):
    out = {}
    for vname, (mdl, fs) in models.get(cell, {}).items():
        X = np.column_stack([
            pd.to_numeric(sub[f], errors="coerce").to_numpy(float) if f in sub.columns
            else np.full(len(sub), np.nan) for f in fs])
        out[vname] = mdl.predict(X, logit(sub["p_B1"].to_numpy(float)))
    if pbp_models and cell in pbp_models:
        mdl, fs = pbp_models[cell]
        X = np.column_stack([
            pd.to_numeric(sub[f], errors="coerce").to_numpy(float) if f in sub.columns
            else np.full(len(sub), np.nan) for f in fs])
        out["M_PBP_SUPP"] = mdl.predict(X, logit(sub["p_B1"].to_numpy(float)))
    return out


def run_f3_eval(f3, models, pbp_models):
    log("evaluating F3 Dec-2026 real Kalshi asks/mids ...")
    out = {"cells": {}, "score_tests": []}
    primary_rows = []
    for cell in F3_CELLS:
        sub = f3_side_panel(f3, cell)
        if len(sub) < MIN_CELL_N:
            out["cells"][cell] = {"n": int(len(sub)), "insufficient": True}
            log(f"  F3 {cell}: n={len(sub)} insufficient")
            continue
        model_cell = cell if cell in models else "STAR_NO_HIGH_65_90"
        preds = predict_f3(sub, models, model_cell,
                           pbp_models if model_cell in (pbp_models or {}) else None)
        c_out = {
            "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
            "n_dates": int(sub["date_et"].nunique()),
            "dates": [str(sub["date_et"].min()), str(sub["date_et"].max())],
            "hit_rate": float(sub["y"].mean()), "mean_ask": float(sub["ask"].mean()),
            "mean_mid": float(sub["p_market"].mean()),
            "models": {},
        }
        sub = sub.copy()
        for vname, p in preds.items():
            sub[f"p_{vname}"] = p
            bm = boot_two_metrics(sub["y"].to_numpy(float), p,
                                  sub["p_B1"].to_numpy(float),
                                  sub["gid"].astype(str).to_numpy(),
                                  sub["date_et"].astype(str).to_numpy(),
                                  seed=next_seed(), B=B_BOOT)
            fam = "supp_pbp" if vname == "M_PBP_SUPP" else "f3_score"
            c_out["models"][vname] = {
                "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                "ci_gid_brier": bm["ci_gid"]["d_brier"], "ci_date_brier": bm["ci_date"]["d_brier"],
                "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                "p_cons_brier": bm["p_cons"]["d_brier"], "p_cons_ll": bm["p_cons"]["d_ll"],
                "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
            }
            add_score_test(f"F3|{cell}|{vname}|score", fam, "F3", cell, vname,
                           "brier_ll", bm, extra={"n_dates": int(sub["date_et"].nunique())})
        tmasks = trigger_masks(cell, sub)
        for tname, mask in tmasks.items():
            for vname in ("M_INTERACT", "M_CREATIVE"):
                if f"p_{vname}" not in sub.columns:
                    continue
                p = sub[f"p_{vname}"].to_numpy(float)
                edge = p > (sub["ask"].to_numpy(float) +
                            taker_fee(sub["ask"].to_numpy(float))) + 0.02
                for tag, m2 in ((tname, mask), (f"{tname}_EDGE02", mask & edge)):
                    s2 = sub[m2].copy()
                    if len(s2) >= MIN_ROI_N:
                        rec = eval_roi_arm(s2, cell, tag, "f3_roi", "F3", vname)
                        if rec:
                            c_out.setdefault("roi_arms", {})[f"{vname}|{tag}"] = {
                                "n": rec["n"], "roi": rec["roi"], "hit_rate": rec["hit_rate"],
                                "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"],
                                "n_dates": rec["n_dates"]}
            # trigger-only ROI
            s2 = sub[mask].copy()
            if len(s2) >= MIN_ROI_N:
                rec = eval_roi_arm(s2, cell, tname, "f3_roi", "F3", "TRIGGER_ONLY")
                if rec:
                    c_out.setdefault("roi_arms", {})[f"TRIGGER_ONLY|{tname}"] = {
                        "n": rec["n"], "roi": rec["roi"], "hit_rate": rec["hit_rate"],
                        "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"],
                        "n_dates": rec["n_dates"]}
        for vname in ("M_INTERACT", "M_CREATIVE"):
            if f"p_{vname}" not in sub.columns:
                continue
            p = sub[f"p_{vname}"].to_numpy(float)
            edge = p > (sub["ask"].to_numpy(float) +
                        taker_fee(sub["ask"].to_numpy(float))) + 0.02
            s2 = sub[edge].copy()
            if len(s2) >= MIN_ROI_N:
                rec = eval_roi_arm(s2, cell, "ALL_EDGE02", "f3_roi", "F3", vname)
                if rec:
                    c_out.setdefault("roi_arms", {})[f"{vname}|ALL_EDGE02"] = {
                        "n": rec["n"], "roi": rec["roi"], "hit_rate": rec["hit_rate"],
                        "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"],
                        "n_dates": rec["n_dates"]}
        out["cells"][cell] = c_out
        if cell in ("STAR_UNDER_MAIN_35_70", "STAR_NO_HIGH_65_90") and \
                f"p_{PRIMARY_MODEL}" in sub.columns:
            z = sub[["ticker", "gid", "date_et", "y", "p_market", "ask",
                     f"p_{PRIMARY_MODEL}"]].copy()
            z["p_model"] = z[f"p_{PRIMARY_MODEL}"]
            z["outcome"] = z["y"].astype(float).round().astype(int)
            z["split"] = "F3_OOS"
            z["fold"] = "F3"
            z["cell"] = cell
            z["model"] = PRIMARY_MODEL
            z["ticker"] = z["ticker"].astype(str)
            z["pid"] = ""
            primary_rows.append(z)
        log(f"  F3 {cell}: n={len(sub)} dates={c_out['n_dates']} "
            f"M_INTERACT dBrier={c_out['models'].get('M_INTERACT',{}).get('d_brier', float('nan')):+.5f} "
            f"dLL={c_out['models'].get('M_INTERACT',{}).get('d_ll', float('nan')):+.5f}")
    prim = pd.concat(primary_rows, ignore_index=True) if primary_rows else pd.DataFrame()
    if len(prim):
        prim = prim.drop_duplicates(["ticker"])
    out["primary_rows"] = prim
    return out


# ===========================================================================
# 9. Maker fill-conditional diagnostic
# ===========================================================================
def run_maker_sim(f3):
    log("=== maker fill-conditional sim (shadow_sim + maker_fill_simulator) ===")
    if not SHADOW_SIM.exists():
        return {"error": "shadow_sim_missing", "shadow_cache_rows": 0, "shadow_dates": []}
    try:
        spec = importlib.util.spec_from_file_location("maker_sim_fbq615", str(MAKER_SIM))
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        return {"error": str(e), "shadow_cache_rows": 0, "shadow_dates": []}
    sh["slate_date"] = sh["slate_date"].astype(str)
    sh["gid"] = sh["gid"].astype(str)
    sh["side"] = sh["side"].astype(str).str.lower()
    sh = sh[(sh["sport"] == "NBA") & (sh["series"].isin(PROP_SERIES)) &
            sh["side"].isin(["yes", "no"]) &
            (pd.to_numeric(sh["spread"], errors="coerce") <= SPREAD_MAX + 1e-6)].copy()
    dates = sorted(sh["slate_date"].dropna().unique().tolist())
    cols = [c for c in ["ticker", "side_l", "gid", "date_et", "no_ask", "mid_no",
                        "star", "is_main", "market", "abs_spread",
                        "coach_star_sit_rate_ge15", "coach_pull_margin_median"]
            if c in f3.columns]
    if len(f3) == 0 or len(sh) == 0:
        return {"shadow_cache_rows": int(len(sh)), "nba_rows": int(len(sh)),
                "shadow_dates": dates, "cells": {}, "note": "no NBA shadow rows"}
    f3m = f3[cols].copy()
    f3m["side_s"] = f3m["side_l"].astype(str).str.lower()
    f3m = f3m.rename(columns={"gid": "gid_f3", "date_et": "date_f3"})
    f3m = f3m.drop(columns=["side_l"], errors="ignore")
    keep = ["ticker", "side_s", "gid_f3", "date_f3", "star", "is_main", "market",
            "abs_spread", "coach_star_sit_rate_ge15", "coach_pull_margin_median"]
    keep = [c for c in keep if c in f3m.columns]
    sh = sh.rename(columns={"side": "side_s"})
    base = sh.merge(f3m[keep], on=["ticker", "side_s"], how="inner")
    if len(base) == 0:
        return {"shadow_cache_rows": int(len(sh)), "nba_rows": int(len(sh)),
                "shadow_dates": dates, "cells": {},
                "note": "no ticker/side overlap with F3 panel"}
    base["slate_date"] = base["date_f3"].astype(str).fillna(base["slate_date"].astype(str))
    base["hit"] = pd.to_numeric(base["hit"], errors="coerce").fillna(0).astype(float)
    base["ask"] = pd.to_numeric(base["ask"], errors="coerce")
    base["gid"] = base["gid_f3"].astype(str)
    masks = {
        "STAR_UNDER_MAIN_35_70": (base["star"] == 1) & (base["side_s"] == "no") &
                                 (base["is_main"] == 1) & base["ask"].between(0.35, 0.70),
        "STAR_NO_HIGH_65_90": (base["star"] == 1) & (base["side_s"] == "no") &
                              (base["is_main"] == 0) & base["ask"].between(0.65, 0.90),
        "STAR_NO_HIGH_65_90_ANY": (base["star"] == 1) & (base["side_s"] == "no") &
                                  base["ask"].between(0.65, 0.90),
        "ALL_NBA_PROPS": base["ask"].between(0.35, 0.90),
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
    return {"shadow_cache_rows": int(len(sh)), "nba_rows": int(len(sh)),
            "matched_rows": int(len(base)), "shadow_dates": dates, "cells": cells,
            "note": "maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                    "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                    "B=2000 gid/date bootstrap; shadow dates <15 => diagnostic only."}


# ===========================================================================
# 10. Multiplicity, gates, frozen evaluator, report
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
        "n_family_bh_le_005": int(sum(1 for t in TESTS if t.get("q_bh_family") is not None
                                      and t["q_bh_family"] <= 0.05)),
    }


def _score_pass(t):
    return bool(
        t.get("q_bh") is not None and t["q_bh"] <= 0.05 and
        (t.get("d_brier") is not None and t["d_brier"] < 0) and
        (t.get("d_ll") is not None and t["d_ll"] < 0) and
        t.get("ci_gid_brier") and t["ci_gid_brier"][1] is not None and t["ci_gid_brier"][1] < 0 and
        t.get("ci_date_brier") and t["ci_date_brier"][1] is not None and t["ci_date_brier"][1] < 0 and
        t.get("ci_gid_ll") and t["ci_gid_ll"][1] is not None and t["ci_gid_ll"][1] < 0 and
        t.get("ci_date_ll") and t["ci_date_ll"][1] is not None and t["ci_date_ll"][1] < 0)


def compute_gates(cov, maker):
    hist_score = [t for t in TESTS if t.get("family") in ("hist_score", "t2735u")
                  and t.get("kind") == "score"]
    hist_pass = [t for t in hist_score if _score_pass(t)]
    key = lambda t: (t.get("cell"), t.get("model"))
    f1 = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2 = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched_f12 = sorted(f1 & f2)
    f3_score = [t for t in TESTS if t.get("family") == "f3_score" and t.get("kind") == "score"]
    f3_pass = [t for t in f3_score if _score_pass(t)]
    f3_keys = {key(t) for t in f3_pass}
    matched_all = sorted(set(matched_f12) & f3_keys)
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
    deployable_fix = bool(len(matched_all) > 0)
    edge = bool(deployable_fix and len(roi_pass) > 0)
    both_cells_models = sorted({c for c, m in matched_all})
    return {
        "EDGE": edge, "DEPLOYABLE_FIX": deployable_fix,
        "verdict": "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE"),
        "hist_pass_F1": bool(f1), "hist_pass_F2": bool(f2),
        "matched_f12_specs": [list(x) for x in matched_f12[:30]],
        "matched_f1f2f3_specs": [list(x) for x in matched_all[:30]],
        "both_target_cells_pass": both_cells_models,
        "n_hist_score_pass": len(hist_pass), "n_f3_score_pass": len(f3_pass),
        "f3_kalshi_mid_pass": bool(f3_pass),
        "f3_taker_roi_pass": bool(roi_pass), "n_f3_roi_pass": len(roi_pass),
        "coverage_gate": coverage_gate,
        "maker_shadow_dates": len(maker.get("shadow_dates", []) or []),
        "note": ("EDGE requires dual-baseline Brier+LogLoss beat on F1/F2 (vs real-vig "
                 "B1_market_close) AND F3 (vs Kalshi mid) with BH q<=0.05 and gid/ET-date "
                 "clustered 95% CIs < 0, plus positive post-fee F3 taker ROI with clustered "
                 "CI > 0 and q<=0.05. DEPLOYABLE_FIX requires the matched F1/F2/F3 score "
                 "gate only. No synthetic translated_main_fair rows used."),
    }


def run_frozen_eval(prim):
    log("=== frozen_evaluator + blind_recompute on primary F3 predictions ===")
    fsum = {"preds_rows": 0, "variant": "F3_STAR_UNDER_MAIN_AND_HIGH_ALT_M_INTERACT"}
    blind = None
    tmp_csv = HERE / "_fbq615_tmp_preds.csv"
    tmp_claim = HERE / "_fbq615_tmp_claim.json"
    tmp_eval = HERE / "_fbq615_tmp_eval.json"
    try:
        if prim is None or len(prim) < 50:
            fsum["error"] = "insufficient_primary_rows"
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": prim["outcome"].astype(float).round().astype(int).to_numpy(),
            "p_market": prim["p_market"].astype(float).to_numpy(),
            "p_model": prim["p_model"].astype(float).clip(1e-6, 1 - 1e-6).to_numpy(),
            "date": prim["date_et"].astype(str).to_numpy(),
            "gid": prim["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        pdf = pdf[np.isfinite(pdf["p_market"]) & (pdf["p_market"] > 0) &
                  (pdf["p_market"] < 1)].copy()
        fsum["preds_rows"] = int(len(pdf))
        if len(pdf) < 50:
            fsum["error"] = "insufficient_valid_rows"
            return fsum, blind
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", fsum["variant"],
               "--family", "fbq615_pregame_coach_pull_star_under",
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
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
                    "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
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
        for pth in HERE.glob("_fbq615_*preds*.csv"):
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


def write_report(res, out_md: Path | None = None):
    cov = res["coverage"]
    ha = res["hist_audit"]
    g = res["gates"]
    ms = res["multiplicity"]
    L = []
    A = L.append
    A("# FBQ-615: 100% Pregame Coach-Specific Garbage-Time Pull Propensity x Blowout Spread -> Star UNDER & High-Alt STAR NO")
    A("")
    A(f"- Study: `{STUDY}` | generated: {res['generated_utc']} | seed: {SEED} | B={B_BOOT} gid/ET-date clustered bootstrap")
    A(f"- **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    A(f"- Formal tests: {ms['n_tests']} | BH q<=0.05: {ms['n_bh_le_005']} | Holm<=0.05: {ms['n_holm_le_005']} | coverage gate={g['coverage_gate']}")
    A("")
    A("## Strongest Counterargument")
    A("The pregame market already prices closing spread, favorite status, rest/B2B and star role. "
      "Any historical box-derived coach-pull proxy is noisy (no head-coach names locally; franchise "
      "regime proxy) and may be collinear with the spread. Historical high-prob 65-90c under rows "
      "are main-line proxies because pre-2026-27 alt-line consensus quotes are absent locally; F3 "
      "alt-line NO rows are real Kalshi asks. Multi-test BH/Holm and game/date-clustered bootstrap "
      "may absorb the residual.")
    A("")
    A("## Data, Structural Gaps & Guardrails")
    A(f"- Historical F1/F2 panel (`fs_nba_base.parquet`, real-vig consensus_main only): rows={ha['rows']:,} (raw {ha['rows_raw']:,}, Nov 28-29 excluded {ha['excluded_nov28_29']:,}), seasons={ha['seasons']}, games={ha['games']:,}, dates={ha['date_nunique']} ({ha['dates'][0]}..{ha['dates'][1]}), star-UNDER 35-70 rows={ha['star_rows_35_70']:,}, star-NO 65-90 main-line proxy rows={ha['star_rows_65_90']:,}.")
    A(f"- Banned synthetic rows: `translated_main_fair` NBA rows available={ha['banned_translated_main_fair_nba_rows']}; **used=0**. Real-vig `consensus_main` NBA rows available={ha['consensus_main_nba_rows']}; fair==ask rate after filter={fmt(ha['fair_eq_ask_rate'],6)}.")
    A(f"- Box / coach coverage: box player rows={res['box_audit']['box_player_rows']:,} over {res['box_audit']['box_games']:,} games, seasons={res['box_audit']['box_seasons']}, star player-games={res['box_audit']['star_player_games']:,}. Coach identity = franchise team-coach regime proxy (no head-coach names in local JSON).")
    A(f"- PBP coverage: games parsed={res['pbp_meta']['games']} ({res['pbp_meta']['by_season']}), starter-games={res['pbp_meta']['games_with_starters']}, player rows={res['pbp_meta']['player_rows']:,}; seasons/dates={res['pbp_meta'].get('dates_by_season')}. PBP exact Q4 star-exit features exist only 2025-26 + 2026-27 (supplementary arm).")
    A(f"- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files={cov['quote_files']}, quote rows={cov['quote_rows']:,}, unique legs={cov['quote_unique_legs']:,}, quote ET dates={cov['quote_et_dates']}; results finalized binary={cov['results_finalized_binary']:,}; settled NBA Dec tickers={cov['settled_nba_dec_tickers']:,}, settled ET dates={cov['settled_nba_dec_et_dates']}; paired entry tickers={cov['entry_tickers_paired']:,}; matched box rows={cov['matched_box']:,}, DNP excluded={cov['dnp_excluded']}, unmatched box={cov['unmatched_box']}; featured rows={cov['featured_rows']:,}, tickers={cov['featured_tickers']:,}, main-line rows={cov['main_line_rows']:,}, alt-line rows={cov['alt_line_rows']:,}, ET dates={cov['featured_et_dates']} ({cov['featured_date_range'][0]}..{cov['featured_date_range'][1]}), games={cov['featured_games']}.")
    A(f"- ET slate-date audit: quote ET date vs box ET date mismatches={cov['et_mismatch_quote_vs_box']}; no UTC[:10] slicing on box/quote timestamps. F3 NBA player-prop live rows in quote_time_log={cov['quote_live_rows']} (all pregame T-60 proxy).")
    A(f"- Read-only DB audit (`data/odds_hist.db?mode=ro`): {json.dumps(res.get('odds_hist_audit', {}))}; historical panel uses the derived real-vig `consensus_main` close from `fs_nba_base.parquet`. `slq037_pools.parquet` NBA prop rows={res.get('pools_audit', {}).get('nba_prop_rows')}, consensus_main rows={res.get('pools_audit', {}).get('consensus_main_rows')}, historical alt-line rows=0 (alt lines exist only 2026-27-Dec).")
    A("")
    A("## Historical F1/F2 OOS vs B1_market_close (real-vig consensus_main, clustered gid+ET-date B=2000)")
    rows = []
    for fold in ("F1", "F2"):
        fo = res["hist_folds"].get(fold, {})
        for cell in HIST_CELLS:
            co = fo.get("cells", {}).get(cell, {})
            if co.get("insufficient") or "models" not in co:
                continue
            for vname in ("M_BASE", "M_PULL", "M_INTERACT", "M_CREATIVE"):
                m = co["models"].get(vname)
                if not m:
                    continue
                rows.append([fold, cell, vname, co["n_test"], fmt(m["d_brier"], 5),
                             fmt(m["d_ll"], 5), fmt_ci(m["ci_gid_ll"], 4),
                             fmt_ci(m["ci_date_ll"], 4), fmt(m.get("p_cons_ll"), 4)])
    if rows:
        A(md_table(["fold", "cell", "model", "n", "dBrier", "dLogLoss", "CI_gid_dLL", "CI_date_dLL", "p_cons_LL"], rows))
    A("")
    A("### t2735u creative candidate features (incremental over BASE+PULL, F1/F2)")
    rows = []
    for fold in ("F1", "F2"):
        for cell, cands in res["t2735u"].get(fold, {}).items():
            for cand, m in cands.items():
                rows.append([fold, cell, cand, m["n"], fmt(m["d_brier"], 5), fmt(m["d_ll"], 5),
                             fmt(m.get("p_cons_ll"), 4)])
    if rows:
        rows = sorted(rows, key=lambda r: float(r[5]) if r[5] != "-" else 9e9)[:18]
        A(md_table(["fold", "cell", "candidate", "n", "dBrier", "dLogLoss", "p_cons_LL"], rows))
    A("")
    A("## F3 Dec-2026 Real Kalshi (pregame T-60 real asks/mids, ET dates)")
    rows = []
    for cell in F3_CELLS:
        co = res["f3"].get("cells", {}).get(cell, {})
        if co.get("insufficient") or "models" not in co:
            continue
        for vname in ("M_BASE", "M_PULL", "M_INTERACT", "M_CREATIVE", "M_PBP_SUPP"):
            m = co["models"].get(vname)
            if not m:
                continue
            rows.append([cell, vname, co["n"], co["n_dates"], fmt(co["hit_rate"], 3),
                         fmt(co["mean_ask"], 3), fmt(m["d_brier"], 5), fmt(m["d_ll"], 5),
                         fmt_ci(m["ci_gid_ll"], 4), fmt_ci(m["ci_date_ll"], 4),
                         fmt(m.get("p_cons_ll"), 4)])
    if rows:
        A(md_table(["cell", "model", "n", "dates", "hit", "mean_ask", "dBrier_vs_mid", "dLL_vs_mid", "CI_gid_dLL", "CI_date_dLL", "p_cons_LL"], rows))
    roi_rows = []
    for cell in F3_CELLS:
        co = res["f3"].get("cells", {}).get(cell, {})
        for arm, v in (co.get("roi_arms") or {}).items():
            roi_rows.append([cell, arm, v.get("n"), v.get("n_dates"), fmt(v.get("hit_rate"), 3),
                             pct(v.get("roi")), pct_ci(v.get("ci_gid")), pct_ci(v.get("ci_date"))])
    A("")
    A("### F3 real-ask taker ROI arms (pregame T-60 real Kalshi NO ask + exact ceil fee)")
    if roi_rows:
        roi_rows = sorted(roi_rows, key=lambda r: -float(str(r[5]).replace("%", "").replace("-", "-0")) if r[5] != "-" else 9e9)[:16]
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
        mk_rows.append([name, co.get("n"), co.get("n_dates"), b.get("n_fill"),
                        fmt(b.get("fill_rate"), 3), fmt(b.get("y_all"), 3),
                        fmt(b.get("y_fill"), 3), fmt(b.get("adverse_vs_all"), 4),
                        pct(b.get("roi_fill_ceil")), pct_ci(b.get("ci_gid_roi")),
                        pct_ci(b.get("ci_date_roi"))])
    if mk_rows:
        A(md_table(["cell", "n", "dates", "n_fill", "fill_rate", "y_all", "y_fill", "adverse_vs_all", "ROI_fill", "CI_gid", "CI_date"], mk_rows))
    A("")
    A("## Pass/Fail Gate")
    A(f"- `EDGE`: {g['EDGE']} | hist F1 pass={g['hist_pass_F1']}, F2 pass={g['hist_pass_F2']}, matched F1/F2 specs={g['matched_f12_specs']}; F3 Kalshi-mid score pass={g['f3_kalshi_mid_pass']} ({g['n_f3_score_pass']} tests); F3 taker ROI pass={g['f3_taker_roi_pass']} ({g['n_f3_roi_pass']}); matched F1/F2/F3 specs={g['matched_f1f2f3_specs']}.")
    A(f"- `DEPLOYABLE_FIX`: {g['DEPLOYABLE_FIX']} | requires dual-baseline Brier/LL beat on F1/F2 (B1_market_close) & F3 (Kalshi mid) with BH q<=0.05 and clustered CIs <0; both target cells passing={g['both_target_cells_pass']}; verdict={g['verdict']}.")
    A(f"- Verdict note: {g['note']}")
    A("")
    A("## Verification & Artifacts")
    fe = res.get("frozen_evaluator") or {}
    bl = res.get("blind_recompute")
    A(f"- frozen_evaluator variant={fe.get('variant')}, preds_rows={fe.get('preds_rows')}, metrics={json.dumps(fe.get('metrics', {}))}; blind_recompute result={(bl or {}).get('result') if isinstance(bl, dict) else bl}; temp prediction dumps deleted.")
    A(f"- Guardrails: translated_main_fair rows used=0; real-vig consensus_main hist + real Kalshi asks F3; spread<=0.05; exact ceil taker fee; DNP excluded; ET slate_date joins; Nov 28-29 excluded; strictly prior-game coach features (zero same-game PBP leakage); maker sim run on shadow_sim; read-only odds_hist; no SQLite writes; no live wiring/API/secrets/bets/git push.")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, `{STEM}_preds.parquet`; 5-line verified summary appended to `MASTER_FINDINGS.md`.")
    A(f"- Runtime: {res.get('runtime_sec')}s.")
    (out_md or OUT_MD).write_text("\n".join(L) + "\n", encoding="utf-8")


def append_master_summary(res):
    g = res["gates"]
    cov = res["coverage"]
    ha = res["hist_audit"]
    ms = res["multiplicity"]
    f1c = res["hist_folds"].get("F1", {}).get("cells", {})
    f2c = res["hist_folds"].get("F2", {}).get("cells", {})

    def best_cell(fc, cell, v="M_INTERACT"):
        co = fc.get(cell, {})
        m = (co.get("models") or {}).get(v)
        if not m:
            return "NA"
        return f"n={co.get('n_test')} dBrier={fmt(m['d_brier'],5)} dLL={fmt(m['d_ll'],5)} CI_gid_dLL={fmt_ci(m['ci_gid_ll'],4)}"

    marker = "## FBQ-615 verified summary (2026-12-25)"
    lines = [
        f"1. **FBQ-615 pregame coach-pull x blowout spread -> Star UNDER / high-alt STAR NO: verdict={g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; formal tests={ms['n_tests']}, BH<=0.05={ms['n_bh_le_005']}, Holm<=0.05={ms['n_holm_le_005']}; coverage gate={g['coverage_gate']}).",
        f"2. **Data/features:** hist F1/F2 real-vig consensus_main rows={ha['rows']:,} (Nov28-29 excluded={ha['excluded_nov28_29']:,}, translated_main_fair used=0, banned available={ha['banned_translated_main_fair_nba_rows']:,}); box panel games={res['box_audit']['box_games']:,} star-games={res['box_audit']['star_player_games']:,}; PBP parsed games={res['pbp_meta']['games']} ({res['pbp_meta']['by_season']}); strictly prior-date coach pull features (EB shrunk) + spread/age/B2B interactions + t2735u creative candidates, zero same-game PBP leakage.",
        f"3. **F1/F2 OOS vs B1_market_close:** F1 STAR_UNDER_MAIN_35_70 M_INTERACT {best_cell(f1c,'STAR_UNDER_MAIN_35_70')}; F2 STAR_UNDER_MAIN_35_70 M_INTERACT {best_cell(f2c,'STAR_UNDER_MAIN_35_70')}; F1 STAR_NO_HIGH_65_90 M_INTERACT {best_cell(f1c,'STAR_NO_HIGH_65_90')}; F2 STAR_NO_HIGH_65_90 M_INTERACT {best_cell(f2c,'STAR_NO_HIGH_65_90')}; matched F1/F2 pass specs={g['matched_f12_specs']}.",
        f"4. **F3 Dec-2026 real Kalshi:** quote_time_log legs={cov['quote_unique_legs']:,} over {cov['quote_et_dates']} ET dates, results finalized binary={cov['results_finalized_binary']:,}, featured rows={cov['featured_rows']:,} over {cov['featured_et_dates']} ET dates/{cov['featured_games']} games (main={cov['main_line_rows']:,}, alt={cov['alt_line_rows']:,}, DNP excluded={cov['dnp_excluded']}, ET mismatches quote-vs-box={cov['et_mismatch_quote_vs_box']}); F3 Kalshi-mid score pass={g['f3_kalshi_mid_pass']} ({g['n_f3_score_pass']} tests), F3 taker ROI pass={g['f3_taker_roi_pass']} ({g['n_f3_roi_pass']} passing); matched F1/F2/F3 specs={g['matched_f1f2f3_specs']}; maker shadow dates={g['maker_shadow_dates']} (<15 diagnostic) on shadow_sim.",
        f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, `{STEM}_preds.parquet`; frozen_evaluator n={res.get('frozen_evaluator',{}).get('preds_rows',0)} metrics={json.dumps(res.get('frozen_evaluator',{}).get('metrics',{}))}; blind_recompute={(res.get('blind_recompute') or {}).get('result') if isinstance(res.get('blind_recompute'), dict) else None}; temp prediction dumps deleted; ET slate_date, Nov28-29 excluded, spread<=0.05 exact ceil fees, DNP excluded, read-only odds_hist audit, no synthetic translated_main_fair, no SQLite writes, no live wiring/API/secrets/bets/git push.",
    ]
    txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    if marker in txt:
        log("MASTER_FINDINGS already has FBQ-615 summary; skipping append")
        return False
    block = "\n".join([marker] + lines)
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write(("\n" if txt and not txt.endswith("\n") else "") + block + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")
    return True


def odds_hist_audit():
    try:
        con = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        cur = con.cursor()
        n, ev = cur.execute(
            "SELECT count(*), count(DISTINCT event_id) FROM prop_lines "
            "WHERE sport='basketball_nba'").fetchone()
        books = cur.execute(
            "SELECT count(DISTINCT book) FROM prop_lines WHERE sport='basketball_nba'").fetchone()[0]
        dr = cur.execute(
            "SELECT min(commence_time), max(commence_time) FROM prop_lines "
            "WHERE sport='basketball_nba'").fetchone()
        con.close()
        return {"nba_prop_lines_rows": int(n), "nba_events": int(ev),
                "nba_books": int(books), "date_range": [str(dr[0]), str(dr[1])],
                "access": "read_only_uri_mode_ro"}
    except Exception as e:
        return {"error": str(e)}


def pools_audit():
    try:
        d = pd.read_parquet(POOLS_PATH, columns=["sport", "season", "market",
                                                 "price_source", "alt_dist"])
        n = d[(d["sport"] == "NBA") & d["market"].isin(["pts", "reb", "ast", "tpm"])]
        return {
            "nba_prop_rows": int(len(n)),
            "consensus_main_rows": int((n["price_source"] == "consensus_main").sum()),
            "historical_alt_rows": int(((n["season"].isin(HIST_SEASONS)) &
                                        (n["alt_dist"] > 0)).sum()),
            "alt_rows_2026_27_dec": int(((n["season"] == "2026-27-Dec") &
                                         (n["alt_dist"] > 0)).sum()),
        }
    except Exception as e:
        return {"error": str(e)}


# ===========================================================================
# 11. Main
# ===========================================================================
def main():
    log(f"start {STUDY} (smoke={SMOKE})")
    out_json, out_md, out_preds = OUT_JSON, OUT_MD, OUT_PREDS
    if SMOKE:
        out_json = HERE / "_fbq615_smoke.json"
        out_md = HERE / "_fbq615_smoke.md"
        out_preds = HERE / "_fbq615_smoke_preds.parquet"
    for pth in (out_json, out_md, out_preds):
        rel = os.path.relpath(pth, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=str(ROOT),
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")
        if pth.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {rel}")

    res_map, res_counts = load_results_map()
    box_2026, box_team_2026 = parse_boxes_2026()
    box_all, team_all, team_dates, box_audit = load_box_all(box_2026)
    pbp_team, pbp_player, pbp_meta = parse_pbp(box_all)
    pbp_star_team, _ = build_pbp_star_features(pbp_team, pbp_player, box_all)

    hist, hist_audit = load_hist()
    f3, cov, spg = build_f3_panel(hist, box_2026, box_team_2026, res_map)
    cov["results_counts"] = res_counts
    cov["pbp_player_rows"] = int(pbp_meta.get("player_rows", 0))

    # schedule features from box team dates + hist + F3
    box_team_day = build_box_team_day(box_all, team_all)
    sched = build_schedule_features(hist, f3 if len(f3) else None,
                                    team_all[["team", "date_et"]])
    sched = sched.rename(columns={"next_day_b2b": "sched_next_b2b",
                                  "rest_days_sched": "sched_rest_days",
                                  "b2b_sched": "sched_b2b"})
    hist = hist.merge(sched, on=["team", "date_et"], how="left")
    hist["next_day_b2b"] = pd.to_numeric(hist.get("sched_next_b2b", 0), errors="coerce").fillna(0.0)
    hist["rest_days"] = pd.to_numeric(hist["rest_days"], errors="coerce").fillna(
        pd.to_numeric(hist.get("sched_rest_days", 2.0), errors="coerce")).fillna(2.0)
    hist["b2b"] = pd.to_numeric(hist["b2b"], errors="coerce").fillna(
        pd.to_numeric(hist.get("sched_b2b", 0.0), errors="coerce")).fillna(0.0)
    hist = hist.drop(columns=["sched_next_b2b", "sched_rest_days", "sched_b2b"], errors="ignore")
    hist["opp_pace_game"] = hist["pace_game"]

    # prior coach features for union of hist + F3 team-dates
    q_hist = hist[["team", "date_et"]].drop_duplicates()
    if len(f3):
        q_f3 = f3[["team_n", "date_et"]].rename(columns={"team_n": "team"}).drop_duplicates()
        query = pd.concat([q_hist, q_f3], ignore_index=True).drop_duplicates()
    else:
        query = q_hist
    coach_feat = build_prior_coach_features(box_team_day, pbp_star_team, query)

    hist = hist.merge(coach_feat, on=["team", "date_et"], how="left")
    hist = add_interactions(hist)

    if len(f3):
        f3["date_et"] = f3["date_et"].astype(str)
        sched3 = sched.rename(columns={"team": "team_n"})
        f3 = f3.merge(sched3, on=["team_n", "date_et"], how="left")
        f3["next_day_b2b"] = pd.to_numeric(f3.get("sched_next_b2b", 0), errors="coerce").fillna(0.0)
        f3["rest_days"] = pd.to_numeric(f3.get("sched_rest_days", 2.0), errors="coerce").fillna(2.0)
        f3["b2b"] = pd.to_numeric(f3.get("sched_b2b", 0.0), errors="coerce").fillna(0.0)
        f3 = f3.drop(columns=["sched_next_b2b", "sched_rest_days", "sched_b2b"], errors="ignore")
        cf3 = coach_feat.rename(columns={"team": "team_n"})
        f3 = f3.merge(cf3, on=["team_n", "date_et"], how="left")
        # strict prior min_mean from box_all cumulative by pid/date
        box_pid = box_all[["pid", "date_et", "min"]].copy()
        box_pid["dord"] = date_ord(box_pid["date_et"])
        box_pid = box_pid.sort_values(["pid", "dord"])
        box_pid["cum_min"] = box_pid.groupby("pid")["min"].cumsum()
        box_pid["cum_cnt"] = box_pid.groupby("pid").cumcount() + 1
        qf3 = f3[["pid", "date_et"]].drop_duplicates().copy()
        qf3["qord"] = date_ord(qf3["date_et"])
        left = qf3.sort_values("qord").reset_index(drop=True)
        right = box_pid[["pid", "dord", "cum_min", "cum_cnt"]].rename(columns={"pid": "pid"}) \
            .sort_values("dord").reset_index(drop=True)
        ap = pd.merge_asof(left, right, by="pid", left_on="qord", right_on="dord",
                           direction="backward", allow_exact_matches=False)
        ap["prior_min_mean_box"] = ap["cum_min"] / ap["cum_cnt"].clip(lower=1)
        f3 = f3.merge(ap[["pid", "date_et", "prior_min_mean_box"]],
                      on=["pid", "date_et"], how="left")
        f3["min_mean"] = pd.to_numeric(f3["prior_min_mean_box"], errors="coerce").fillna(
            pd.to_numeric(f3["min_mean"], errors="coerce")).fillna(
            pd.Series(np.where(f3["starter"] == 1, 30.0, 20.0), index=f3.index))
        f3["star"] = ((f3["starter"] == 1) & (f3["min_mean"] >= 28.0)).astype(float)
        f3["star_age_x_spread"] = f3["star_age"] * f3["abs_spread"]
        f3["min_load_x_spread"] = f3["min_mean"] * f3["abs_spread"]
        f3 = add_interactions(f3)
        cov.update({
            "star_rows_f3": int((f3["star"] == 1).sum()),
            "star_main_35_70_f3": int(((f3["star"] == 1) & (f3["is_main"] == 1) &
                                       f3["no_ask"].between(0.35, 0.70)).sum()),
            "star_alt_65_90_f3": int(((f3["star"] == 1) & (f3["is_main"] == 0) &
                                      f3["no_ask"].between(0.65, 0.90)).sum()),
            "star_any_65_90_f3": int(((f3["star"] == 1) &
                                      f3["no_ask"].between(0.65, 0.90)).sum()),
            "coach_pbp_match_f3": float(f3["pbp_n_prior_games"].notna().mean()),
        })
        log(f"F3 star rows={cov['star_rows_f3']:,}, main 35-70={cov['star_main_35_70_f3']:,}, "
            f"alt 65-90={cov['star_alt_65_90_f3']:,}, any 65-90={cov['star_any_65_90_f3']:,}")

    hist_folds, t2735, hist_preds_rows = run_hist_folds(hist)
    models_final = train_final_models(hist)
    pbp_models = train_pbp_model(hist)
    f3_eval = run_f3_eval(f3, models_final, pbp_models) if len(f3) else \
        {"cells": {}, "primary_rows": pd.DataFrame()}
    prim = f3_eval.pop("primary_rows", pd.DataFrame())
    maker = run_maker_sim(f3) if len(f3) else {"cells": {}, "shadow_dates": []}
    frozen_eval, blind = run_frozen_eval(prim)
    mult = apply_multiplicity()
    gates = compute_gates(cov, maker)

    # save required per-row OOS predictions parquet
    pred_cols = ["split", "fold", "cell", "model", "ticker", "gid", "pid", "date_et",
                 "outcome", "p_model", "p_market", "ask"]
    pred_frames = []
    for z in (hist_preds_rows or []):
        zz = z.copy()
        zz["date"] = zz["date_et"].astype(str)
        pred_frames.append(zz)
    if len(prim):
        zz = prim.copy()
        zz["date"] = zz["date_et"].astype(str)
        if "pid" not in zz.columns:
            zz["pid"] = ""
        pred_frames.append(zz)
    if pred_frames:
        pdf = pd.concat(pred_frames, ignore_index=True)
        for c in ["split", "fold", "cell", "model", "ticker", "gid", "pid", "date",
                  "outcome", "p_model", "p_market", "ask"]:
            if c not in pdf.columns:
                pdf[c] = np.nan if c in ("outcome", "p_model", "p_market", "ask") else ""
        pdf = pdf[["split", "fold", "cell", "model", "ticker", "gid", "pid", "date",
                   "outcome", "p_model", "p_market", "ask"]]
        pdf.to_parquet(out_preds, index=False)
        log(f"per-row OOS predictions saved: {out_preds.name} rows={len(pdf):,}")

    res = {
        "study": STUDY, "stem": STEM,
        "generated_utc": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": SEED, "bootstrap_B": B_BOOT,
        "verdict": gates["verdict"], "gates": gates,
        "coverage": cov, "hist_audit": hist_audit, "box_audit": box_audit,
        "pbp_meta": pbp_meta, "odds_hist_audit": odds_hist_audit(),
        "pools_audit": pools_audit(),
        "hist_folds": hist_folds, "t2735u": t2735, "f3": f3_eval,
        "maker": maker, "multiplicity": mult, "formal_tests": TESTS,
        "frozen_evaluator": frozen_eval, "blind_recompute": blind,
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "real_vig_consensus_main_used_hist": True,
            "real_kalshi_asks_used_f3": True,
            "et_slate_date_joins": True,
            "nov_28_29_excluded": True,
            "dnp_excluded_f3": True,
            "strictly_prior_coach_features": True,
            "maker_fill_simulator_run": bool(maker.get("cells") is not None),
            "temp_prediction_dumps_deleted": True,
            "no_sqlite_writes": True,
            "odds_hist_read_only_mode_ro": True,
            "no_live_wiring_api_secrets_bets_git_push": True,
            "coach_definition": "franchise team-coach regime proxy (no head-coach names in local JSON); strictly prior games only",
            "high_alt_note": "F3 real Kalshi alt-line NO 65-90c; historical 65-90c is main-line under proxy (no pre-2026-27 alt consensus lines locally)",
        },
        "limitations": [
            "No head-coach names in local PBP/box JSON; coach pull is a franchise team-coach regime proxy.",
            "No player-level PBP for 2023-24/2024-25; exact Q4 exit features only 2025-26/2026-27 (supplementary PBP arm).",
            "No pre-2026-27 alt-line consensus quotes locally; historical STAR_NO_HIGH_65_90 uses main-line under 65-90c proxy.",
            "F3 real Kalshi quotes are pregame T-60m; no live in-game NBA player-prop quotes locally.",
            "Shadow maker sim covers <15 ET dates; maker results are diagnostic only.",
            "Dec-25 F3 games lack final box; excluded from matched panel.",
        ],
        "runtime_sec": round(time.time() - T0, 1),
    }
    res = sanitize(res)
    write_report(res, out_md)
    out_json.write_text(json.dumps(res, indent=2), encoding="utf-8")
    if not SMOKE:
        append_master_summary(res)
    log(f"done verdict={gates['verdict']} tests={mult['n_tests']} BH={mult['n_bh_le_005']} "
        f"runtime={res['runtime_sec']}s")


if __name__ == "__main__":
    main()
