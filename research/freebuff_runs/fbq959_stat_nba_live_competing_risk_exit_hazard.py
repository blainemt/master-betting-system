#!/usr/bin/env python3
"""FBQ-959: Competing-risk survival model for NBA player exits.

Hypothesis: at fixed in-game landmarks, a discrete-time competing-risk hazard
(foul exit, blowout removal, routine substitution, plus re-entry) that uses
current score, clock, fouls and prior role improves remaining-production
forecasts relative to pregame priors and naive time-scaling, and can be
scored against archived market prices.

Research only. Read-only derived inputs; no SQLite opened; no bets/APIs.
Writes only under research/freebuff_runs/. Heavy work runs locally in bounded
chunks (<512MB); extraction is cached to research/freebuff_runs/fbq959_work/.
"""
from __future__ import annotations

import argparse
import gc
import glob
import importlib.util
import json
import math
import os
import re
import sys
import time
import unicodedata
from collections import defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ-959"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq959_work"
WORK.mkdir(parents=True, exist_ok=True)
STEM = "fbq959_stat_nba_live_competing_risk_exit_hazard"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"

CACHE = ROOT / "research/matchup_features/cos095b_impact/cache"
PLAYERS_PARQ = CACHE / "players.parquet"
PBP_2024 = CACHE / "play_by_play_2024.parquet"
PBP_2025 = CACHE / "play_by_play_2025.parquet"
SLIM_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
RAW_SUM_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")
BASE_PATH = ROOT / "research/runpod_gpu/batch16_build/data/fs_nba_base.parquet"
F3_PANEL = CACHE / "f3_kalshi_panel.parquet"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
SPLIT_PATH = HERE / "fbq911_canonical_dec2026_split.json"

LM_PATH = WORK / "landmarks.parquet"
TR_PATH = WORK / "transitions.parquet"

ET = ZoneInfo("America/New_York")
SEED = 9592026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
ASK_LO, ASK_HI = 0.10, 0.90
BUCKET = 120.0
HORIZON = 2880.0
LANDMARKS = [(720.0, 1, "Q2"), (1440.0, 2, "Q3"), (2160.0, 3, "Q4")]
NOV_EXCL = {"11-28", "11-29"}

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


def norm_team(x) -> str:
    s = str(x or "").strip().upper()
    return TEAM_FIX.get(s, s)


def norm_name(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    s = s.lower().strip().replace("\u2019", "'")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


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


def taker_fee(price):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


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
    return o


def fmt(x, d=4):
    if x is None or not np.isfinite(x):
        return "n/a"
    return f"{x:.{d}f}"


def pct(x, d=2):
    if x is None or not np.isfinite(x):
        return "n/a"
    return f"{100.0 * x:+.{d}f}%"


def fmt_ci(ci, d=4):
    if ci is None or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{ci[0]:+.{d}f}, {ci[1]:+.{d}f}]"


def pct_ci(ci):
    if ci is None or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{100 * ci[0]:+.2f}%, {100 * ci[1]:+.2f}%]"


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


# ===========================================================================
# 1. PBP landmark + transition extraction
# ===========================================================================
def build_box_maps():
    con = duckdb.connect()
    bx = con.execute(f"""
        SELECT CAST(gid AS VARCHAR) gid, CAST(pid AS VARCHAR) pid,
               CAST(team AS VARCHAR) team, CAST(date AS VARCHAR) date,
               CAST(season AS INTEGER) season, starter,
               TRY_CAST(min AS DOUBLE) min, TRY_CAST(pts AS DOUBLE) pts,
               TRY_CAST(reb AS DOUBLE) reb, TRY_CAST(pf AS DOUBLE) pf,
               CAST(player_name AS VARCHAR) player_name
        FROM read_parquet('{PLAYERS_PARQ}')
    """).df()
    con.close()
    bx["gid"] = bx["gid"].astype(str)
    bx["pid"] = bx["pid"].astype(str)
    bx["team_n"] = bx["team"].map(norm_team)
    bx["date_et"] = bx["date"].astype(str).str[:10]
    box = {}
    for r in bx.itertuples(index=False):
        g = str(r.gid)
        d = box.setdefault(g, {
            "date_et": str(r.date_et), "season": int(r.season),
            "rows": {}, "starters": defaultdict(set), "names": {},
        })
        d["rows"][str(r.pid)] = {
            "team": str(r.team_n), "starter": int(r.starter or 0),
            "min": float(r.min) if pd.notna(r.min) else 0.0,
            "pts": float(r.pts) if pd.notna(r.pts) else 0.0,
            "reb": float(r.reb) if pd.notna(r.reb) else 0.0,
            "pf": float(r.pf) if pd.notna(r.pf) else 0.0,
            "player_name": str(r.player_name or ""),
        }
        if int(r.starter or 0) == 1:
            d["starters"][str(r.team_n)].add(str(r.pid))
        d["names"][str(r.pid)] = str(r.player_name or "")
    log(f"box games={len(box):,} rows={len(bx):,} seasons="
        f"{bx.groupby('season')['gid'].nunique().to_dict()}")
    return box


def _empty_game_post():
    return {
        "n": 0, "skip": 0, "bad_subs": 0, "ot": 0,
        "pbp_pts_abs": 0.0, "pbp_pts_n": 0, "pbp_pts_exact": 0,
        "pbp_reb_abs": 0.0, "pbp_reb_n": 0, "pbp_reb_exact": 0,
        "pbp_pf_abs": 0.0, "pbp_pf_n": 0, "pbp_pf_exact": 0,
    }


def extract_game(gid, date_et, season, events, home_team, box_game):
    post = _empty_game_post()
    starters = {tm: set(v) for tm, v in box_game["starters"].items()}
    if len(starters) != 2 or any(len(v) != 5 for v in starters.values()):
        post["skip"] = 1
        return [], [], post
    teams = sorted(starters.keys())
    evs = sorted(events, key=lambda x: (x[0], x[1]))
    if not evs:
        post["skip"] = 1
        return [], [], post
    if any(e[11] for e in evs) or max(e[0] for e in evs) > HORIZON + 1.0:
        post["ot"] = 1
        return [], [], post
    if max(e[0] for e in evs) < 2600.0:
        post["skip"] = 1
        return [], [], post
    post["n"] = 1

    lineup = {tm: set(v) for tm, v in starters.items()}
    on_since = {pid: 0.0 for tm in teams for pid in starters[tm]}
    on_sec = defaultdict(float)
    intervals = defaultdict(list)
    acc = defaultdict(lambda: {"pts": 0.0, "reb": 0.0, "pf": 0.0})
    sub_outs = defaultdict(list)
    sub_ins = defaultdict(list)
    lm_ptr = 0
    lm_rows = []
    last_h, last_a = 0.0, 0.0
    prev_t = 0.0
    opp_of = {teams[0]: teams[1], teams[1]: teams[0]}

    def snapshot(li, L, lh, la, elapsed):
        pace_pts = lh + la
        for tm in teams:
            m_signed = (lh - la) if tm == home_team else (la - lh)
            t_score = lh if tm == home_team else la
            o_score = la if tm == home_team else lh
            for pid in lineup[tm]:
                br = box_game["rows"].get(pid, {})
                lm_rows.append({
                    "gid": gid, "date_et": date_et, "season": season,
                    "team": tm, "opp": opp_of[tm], "pid": pid,
                    "landmark": li, "landmark_t": L,
                    "starter": 1.0 if pid in starters[tm] else 0.0,
                    "fouls": float(acc[pid]["pf"]),
                    "pts_so_far": float(acc[pid]["pts"]),
                    "reb_so_far": float(acc[pid]["reb"]),
                    "min_so_far": float(on_sec.get(pid, 0.0)) / 60.0,
                    "stint_sec": max(0.0, L - on_since.get(pid, L)),
                    "margin_signed": float(m_signed),
                    "margin_abs": abs(float(m_signed)),
                    "team_score": float(t_score),
                    "opp_score": float(o_score),
                    "pace_pts": float(pace_pts),
                    "elapsed_min": float(elapsed),
                    "box_min": float(br.get("min", 0.0)),
                    "box_pts": float(br.get("pts", 0.0)),
                    "box_reb": float(br.get("reb", 0.0)),
                })

    for ev in evs:
        t = max(0.0, min(float(ev[0]), HORIZON))
        if t > prev_t:
            dt = t - prev_t
            for tm in teams:
                for pid in lineup[tm]:
                    on_sec[pid] += dt
            prev_t = t
        while lm_ptr < len(LANDMARKS) and t >= LANDMARKS[lm_ptr][0]:
            L, li, _ = LANDMARKS[lm_ptr]
            snapshot(li, L, last_h, last_a, L / 60.0)
            lm_ptr += 1
        _, idx, tm, pin, pout, h, a, ath, is_sub, is_reb, is_foul, _ = ev
        if h is not None and a is not None:
            try:
                nh, na = float(h), float(a)
            except Exception:
                nh, na = last_h, last_a
            dh, da = nh - last_h, na - last_a
            if dh > 0 and ath:
                acc[ath]["pts"] += dh
            if da > 0 and ath:
                acc[ath]["pts"] += da
            last_h, last_a = nh, na
        if is_reb and ath:
            acc[ath]["reb"] += 1.0
        if is_foul and ath:
            acc[ath]["pf"] += 1.0
        if is_sub and pin and pout:
            if tm in lineup:
                if pout not in lineup[tm]:
                    post["bad_subs"] += 1
                else:
                    lineup[tm].discard(pout)
                    st = on_since.pop(pout, 0.0)
                    intervals[pout].append((st, t))
                    pf_now = acc[pout]["pf"]
                    abs_m = abs(last_h - last_a)
                    if pf_now >= 6:
                        cause = 1
                    elif t >= 2160.0 and abs_m >= 15.0:
                        cause = 3
                    elif pf_now >= 4 and (t < 2160.0 or (pf_now >= 5 and t < 2520.0)):
                        cause = 2
                    else:
                        cause = 4
                    sub_outs[pout].append((t, cause))
                if pin not in lineup[tm]:
                    lineup[tm].add(pin)
                    on_since[pin] = t
                    sub_ins[pin].append(t)

    for tm in teams:
        for pid in list(lineup[tm]):
            st = on_since.pop(pid, 0.0)
            intervals[pid].append((st, HORIZON))

    for pid, br in box_game["rows"].items():
        if br["min"] <= 0 or pid not in acc:
            continue
        post["pbp_pts_n"] += 1
        post["pbp_pts_abs"] += abs(acc[pid]["pts"] - br["pts"])
        post["pbp_pts_exact"] += int(abs(acc[pid]["pts"] - br["pts"]) < 1e-6)
        post["pbp_reb_n"] += 1
        post["pbp_reb_abs"] += abs(acc[pid]["reb"] - br["reb"])
        post["pbp_reb_exact"] += int(abs(acc[pid]["reb"] - br["reb"]) < 1e-6)
        post["pbp_pf_n"] += 1
        post["pbp_pf_abs"] += abs(acc[pid]["pf"] - br["pf"])
        post["pbp_pf_exact"] += int(abs(acc[pid]["pf"] - br["pf"]) < 1e-6)

    tr_rows = []
    for row in lm_rows:
        pid = row["pid"]
        L = row["landmark_t"]
        ivs = intervals.get(pid, [])
        sec_before = sum(max(0.0, min(L, e) - s) for s, e in ivs if e > s and s < L)
        sec_after = sum(max(0.0, e - max(L, s)) for s, e in ivs if e > s and e > L)
        row["rem_min_pbp"] = sec_after / 60.0
        row["rem_min_box"] = max(0.0, row["box_min"] - sec_before / 60.0)
        row["rem_pts"] = max(0.0, row["box_pts"] - row["pts_so_far"])
        row["rem_reb"] = max(0.0, row["box_reb"] - row["reb_so_far"])
        n_b = int(round((HORIZON - L) / BUCKET))
        outs = sub_outs.get(pid, [])
        ins = sub_ins.get(pid, [])
        for k in range(n_b):
            t0 = L + BUCKET * k
            t1 = min(t0 + BUCKET, HORIZON)
            on_start = 1 if any(s <= t0 < e for s, e in ivs) else 0
            ex = 0
            if on_start:
                for (ts, cause) in outs:
                    if t0 < ts <= t1 + 1e-9:
                        ex = cause
                        break
            ent = 0
            if not on_start:
                for ts in ins:
                    if t0 < ts <= t1 + 1e-9:
                        ent = 1
                        break
            tr_rows.append({
                "gid": gid, "date_et": date_et, "season": season,
                "pid": pid, "landmark": row["landmark"], "k": k,
                "on_start": on_start, "exit_cause": ex, "entered": ent,
            })
    return lm_rows, tr_rows, post


class BufferWriter:
    def __init__(self, path, schema, chunk_rows=120000):
        self.path = path
        self.writer = pq.ParquetWriter(str(path), schema, compression="zstd")
        self.schema = schema
        self.buf = []
        self.chunk_rows = chunk_rows

    def add(self, rows):
        self.buf.extend(rows)
        if len(self.buf) >= self.chunk_rows:
            self.flush()

    def flush(self):
        if not self.buf:
            return
        df = pd.DataFrame(self.buf)
        for f in self.schema:
            if f.name not in df.columns:
                df[f.name] = np.nan
        tbl = pa.Table.from_pandas(df[list(self.schema.names)], schema=self.schema,
                                   preserve_index=False)
        self.writer.write_table(tbl)
        self.buf = []

    def close(self):
        self.flush()
        self.writer.close()


LM_SCHEMA = pa.schema([
    ("gid", pa.string()), ("date_et", pa.string()), ("season", pa.int32()),
    ("team", pa.string()), ("opp", pa.string()), ("pid", pa.string()),
    ("landmark", pa.int32()), ("landmark_t", pa.float64()),
    ("starter", pa.float64()), ("fouls", pa.float64()),
    ("pts_so_far", pa.float64()), ("reb_so_far", pa.float64()),
    ("min_so_far", pa.float64()), ("stint_sec", pa.float64()),
    ("margin_signed", pa.float64()), ("margin_abs", pa.float64()),
    ("team_score", pa.float64()), ("opp_score", pa.float64()),
    ("pace_pts", pa.float64()), ("elapsed_min", pa.float64()),
    ("box_min", pa.float64()), ("box_pts", pa.float64()), ("box_reb", pa.float64()),
    ("rem_min_pbp", pa.float64()), ("rem_min_box", pa.float64()),
    ("rem_pts", pa.float64()), ("rem_reb", pa.float64()),
])
TR_SCHEMA = pa.schema([
    ("gid", pa.string()), ("date_et", pa.string()), ("season", pa.int32()),
    ("pid", pa.string()), ("landmark", pa.int32()), ("k", pa.int32()),
    ("on_start", pa.int32()), ("exit_cause", pa.int32()), ("entered", pa.int32()),
])


def extract_all():
    log("building box maps ...")
    box = build_box_maps()
    gids_by_season = defaultdict(set)
    for g, d in box.items():
        gids_by_season[int(d["season"])].add(g)
    lm_buf = BufferWriter(LM_PATH, LM_SCHEMA)
    tr_buf = BufferWriter(TR_PATH, TR_SCHEMA)
    agg = _empty_game_post()
    agg_src = {}

    def parse_parquet(pbp_path, season_int, gids):
        log(f"parquet season={season_int} games={len(gids)} ...")
        con = duckdb.connect()
        con.execute("SET threads=2")
        con.execute("SET memory_limit='900MB'")
        tm_df = con.execute(f"""
            SELECT DISTINCT CAST(game_id AS VARCHAR) gid, home_team_id, home_team_abbrev,
                            away_team_id, away_team_abbrev
            FROM read_parquet('{pbp_path}')
        """).df()
        tmap_by_gid = {}
        home_by_gid = {}
        for r in tm_df.itertuples(index=False):
            ha = norm_team(r.home_team_abbrev)
            tmap_by_gid[str(r.gid)] = {
                str(int(r.home_team_id)): ha,
                str(int(r.away_team_id)): norm_team(r.away_team_abbrev),
            }
            home_by_gid[str(r.gid)] = ha
        n_ok = 0
        gl = sorted(gids)
        for i in range(0, len(gl), 80):
            chunk = gl[i:i + 80]
            in_list = ",".join("'" + g.replace("'", "") + "'" for g in chunk)
            df = con.execute(f"""
                SELECT CAST(game_id AS VARCHAR) gid, order_index, period_number,
                       clock_display_value, type_text, team_id,
                       home_score, away_score, sub_in_player_id, sub_out_player_id,
                       is_substitution, athlete_id_1, foul_player_id, rebound_player_id
                FROM read_parquet('{pbp_path}')
                WHERE CAST(game_id AS VARCHAR) IN ({in_list})
                ORDER BY CAST(game_id AS VARCHAR), order_index
            """).df()
            if not len(df):
                continue
            for gid, g in df.groupby("gid", sort=False):
                gstr = str(gid)
                bg = box.get(gstr)
                if bg is None:
                    continue
                tmap = tmap_by_gid.get(gstr, {})
                home_abbr = home_by_gid.get(gstr)
                if home_abbr is None:
                    home_abbr = next(iter(tmap.values()), None)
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
                    tm = tmap.get(str(int(r.team_id))) if pd.notna(r.team_id) else None
                    typ = str(r.type_text or "")
                    tl = typ.lower()
                    is_sub = bool(r.is_substitution) or ("substitution" in tl)
                    pin = str(int(r.sub_in_player_id)) if pd.notna(r.sub_in_player_id) else None
                    pout = str(int(r.sub_out_player_id)) if pd.notna(r.sub_out_player_id) else None
                    if "substitution" in tl and (pin is None or pout is None):
                        pin = None
                        pout = None
                    ath = None
                    if "rebound" in tl and pd.notna(r.rebound_player_id):
                        ath = str(int(r.rebound_player_id))
                    elif "foul" in tl and pd.notna(r.foul_player_id):
                        ath = str(int(r.foul_player_id))
                    elif pd.notna(r.athlete_id_1):
                        ath = str(int(r.athlete_id_1))
                    h = float(r.home_score) if pd.notna(r.home_score) else None
                    a = float(r.away_score) if pd.notna(r.away_score) else None
                    is_reb = ("rebound" in tl) and ("team rebound" not in tl) and ath is not None
                    is_foul = ("foul" in tl) and ("technical" not in tl) and ("no foul" not in tl)
                    events.append((t_abs, idx, tm, pin, pout, h, a, ath, is_sub,
                                   is_reb, is_foul, per > 4))
                if not events:
                    continue
                lm_rows, tr_rows, post = extract_game(
                    gstr, bg["date_et"], season_int, events, home_abbr, bg)
                for k in agg:
                    agg[k] += post[k]
                lm_buf.add(lm_rows)
                tr_buf.add(tr_rows)
                n_ok += post["n"]
            del df
            gc.collect()
        con.close()
        agg_src[f"season_{season_int}"] = {"games_ok": int(n_ok), "source": "parquet"}

    def parse_json(dir_glob, kind, season_int, gids):
        files = sorted(glob.glob(dir_glob))
        log(f"json {kind} season={season_int} files={len(files)} ...")
        n_ok = 0
        n_files = 0
        for p in files:
            n_files += 1
            try:
                d = json.load(open(p, "r", encoding="utf-8"))
            except Exception:
                continue
            if kind == "slim":
                gid = str(d.get("id", ""))
                if gid not in gids:
                    continue
                tmap = {str(c.get("id")): norm_team(c.get("abbr"))
                        for c in (d.get("competitors") or [])}
                plays = d.get("plays") or []
                home_team = None
                for c in (d.get("competitors") or []):
                    if str(c.get("homeAway", "")).lower() == "home":
                        home_team = norm_team(c.get("abbr"))
            else:
                hdr = d.get("header") or {}
                gid = str(hdr.get("id", ""))
                if gid not in gids:
                    continue
                tmap = {}
                for t in (d.get("boxscore") or {}).get("teams") or []:
                    tm = t.get("team") or {}
                    if tm.get("id") and tm.get("abbreviation"):
                        tmap[str(tm["id"])] = norm_team(tm["abbreviation"])
                comps = hdr.get("competitions") or [{}]
                if not tmap:
                    for c in comps[0].get("competitors", []) or []:
                        tm = c.get("team") or {}
                        if tm.get("id") and tm.get("abbreviation"):
                            tmap[str(tm["id"])] = norm_team(tm["abbreviation"])
                plays = d.get("plays") or []
                home_team = None
                for c in comps[0].get("competitors", []) or []:
                    if str(c.get("homeAway", "")).lower() == "home":
                        home_team = norm_team((c.get("team") or {}).get("abbreviation"))
            bg = box.get(gid)
            if bg is None or not plays:
                continue
            events = []
            for idx, pl in enumerate(plays):
                if kind == "slim":
                    per = pl.get("p")
                    clk = pl.get("c")
                    typ = str(pl.get("t") or "")
                    tm = pl.get("tm")
                    h, a = pl.get("h"), pl.get("a")
                    ath_l = pl.get("ath") or []
                else:
                    per = (pl.get("period") or {}).get("number")
                    clk = (pl.get("clock") or {}).get("displayValue")
                    typ = str((pl.get("type") or {}).get("text") or "")
                    tm = (pl.get("team") or {}).get("id")
                    h, a = pl.get("homeScore"), pl.get("awayScore")
                    ath_l = [str(((x.get("athlete") or {}).get("id", "")))
                             for x in (pl.get("participants") or [])]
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
                tm_n = tmap.get(str(tm)) if tm is not None else None
                tl = typ.lower()
                is_sub = "substitution" in tl
                pin = str(ath_l[0]) if (is_sub and len(ath_l) >= 2) else None
                pout = str(ath_l[1]) if (is_sub and len(ath_l) >= 2) else None
                ath = str(ath_l[0]) if (ath_l and ath_l[0]) else None
                is_reb = ("rebound" in tl) and ("team rebound" not in tl) and ath is not None
                is_foul = ("foul" in tl) and ("technical" not in tl) and ("no foul" not in tl)
                events.append((t_abs, idx, tm_n, pin, pout,
                               float(h) if h is not None else None,
                               float(a) if a is not None else None,
                               ath, is_sub, is_reb, is_foul, per_i > 4))
            if not events:
                continue
            if home_team is None:
                home_team = sorted(bg["starters"].keys())[0]
            lm_rows, tr_rows, post = extract_game(
                gid, bg["date_et"], season_int, events, home_team, bg)
            for k in agg:
                agg[k] += post[k]
            lm_buf.add(lm_rows)
            tr_buf.add(tr_rows)
            n_ok += post["n"]
        agg_src[f"season_{season_int}"] = {"files": int(n_files), "games_ok": int(n_ok),
                                          "source": kind}

    parse_parquet(PBP_2024, 2023, gids_by_season[2023])
    parse_parquet(PBP_2025, 2024, gids_by_season[2024])
    parse_json(SLIM_GLOB, "slim", 2025, gids_by_season[2025])
    parse_json(RAW_SUM_GLOB, "raw", 2026, gids_by_season[2026])
    lm_buf.close()
    tr_buf.close()
    audit = {
        "sources": agg_src,
        "games_ok": int(agg["n"]), "skipped": int(agg["skip"]), "ot_excluded": int(agg["ot"]),
        "bad_subs": int(agg["bad_subs"]),
        "pts_mae": float(agg["pbp_pts_abs"] / max(1, agg["pbp_pts_n"])),
        "pts_exact_frac": float(agg["pbp_pts_exact"] / max(1, agg["pbp_pts_n"])),
        "reb_mae": float(agg["pbp_reb_abs"] / max(1, agg["pbp_reb_n"])),
        "reb_exact_frac": float(agg["pbp_reb_exact"] / max(1, agg["pbp_reb_n"])),
        "pf_mae": float(agg["pbp_pf_abs"] / max(1, agg["pbp_pf_n"])),
        "pf_exact_frac": float(agg["pbp_pf_exact"] / max(1, agg["pbp_pf_n"])),
    }
    json.dump(audit, open(WORK / "extract_audit.json", "w"), indent=1)
    log(f"extraction done: {audit}")
    return audit


# ===========================================================================
# 2. Causal prior features
# ===========================================================================
def build_priors():
    con = duckdb.connect()
    bx = con.execute(f"""
        SELECT CAST(gid AS VARCHAR) gid, CAST(pid AS VARCHAR) pid,
               CAST(date AS VARCHAR) date, TRY_CAST(season AS INTEGER) season,
               TRY_CAST(min AS DOUBLE) min, TRY_CAST(pts AS DOUBLE) pts,
               TRY_CAST(reb AS DOUBLE) reb, TRY_CAST(pf AS DOUBLE) pf,
               TRY_CAST(starter AS DOUBLE) starter
        FROM read_parquet('{PLAYERS_PARQ}')
    """).df()
    con.close()
    bx["gid"] = bx["gid"].astype(str)
    bx["pid"] = bx["pid"].astype(str)
    bx["date"] = bx["date"].astype(str).str[:10]
    for c in ["min", "pts", "reb", "pf", "starter"]:
        bx[c] = pd.to_numeric(bx[c], errors="coerce").fillna(0.0)
    bx = bx.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    bx["min12"] = bx["min"].clip(0, 48)
    bx["ppm"] = np.where(bx["min12"] > 0.5, bx["pts"] / bx["min12"], np.nan)
    bx["rpm"] = np.where(bx["min12"] > 0.5, bx["reb"] / bx["min12"], np.nan)
    bx["pf36"] = np.where(bx["min12"] > 0.5, bx["pf"] / bx["min12"] * 36.0, np.nan)

    bx2 = bx[["pid", "date", "min", "pts", "reb", "starter", "min12", "ppm", "rpm", "pf36"]].copy()
    agg = bx2.groupby(["pid", "date"], as_index=False).agg(
        min=("min", "sum"), pts=("pts", "sum"), reb=("reb", "sum"),
        starter=("starter", "mean"), min12=("min12", "sum"),
        ppm=("ppm", "mean"), rpm=("rpm", "mean"), pf36=("pf36", "mean"))
    agg = agg.sort_values(["pid", "date"]).reset_index(drop=True)
    g = agg.groupby("pid", sort=False)
    prev_cnt = g.cumcount().astype(float)
    pri = pd.DataFrame({"pid": agg["pid"], "date": agg["date"], "n_prior": prev_cnt})
    for c in ["min", "pts", "reb", "starter", "min12"]:
        s = g[c].cumsum() - agg[c]
        pri[f"p_{c}_sum"] = s
    for c, k0, k in [("min", 8.0, 5.0), ("pts", 1.5, 5.0), ("reb", 1.5, 5.0),
                     ("starter", 0.3, 5.0), ("ppm", 0.4, 5.0), ("rpm", 0.2, 5.0),
                     ("pf36", 3.0, 10.0)]:
        prev_sum = g[c].cumsum() - agg[c]
        isn = (~agg[c].isna()).astype(float)
        prev_n = g[c].transform(lambda x: (~x.isna()).cumsum() - (~x.isna()).astype(int)).astype(float)
        prev_n = prev_n.where(prev_n > 0, 0.0)
        val = (prev_sum.fillna(0.0) + k * k0) / (prev_n + k)
        if c == "min":
            pri["prior_min"] = val
        elif c == "starter":
            pri["prior_starter"] = val
        elif c == "ppm":
            pri["prior_ppm"] = val
        elif c == "rpm":
            pri["prior_rpm"] = val
        elif c == "pf36":
            pri["prior_pf36"] = val
        elif c == "pts":
            pri["prior_pts_per_game_raw"] = val
        elif c == "reb":
            pri["prior_reb_per_game_raw"] = val
    pri["prior_pts_per_game"] = pri["prior_ppm"] * pri["prior_min"]
    pri["prior_reb_per_game"] = pri["prior_rpm"] * pri["prior_min"]
    for stat in ["pts", "reb"]:
        grp = agg.groupby("pid", sort=False)[stat]
        prev_n = grp.cumcount().to_numpy(float)
        prev_sum = (grp.cumsum() - agg[stat]).to_numpy(float)
        prev_sq = (grp.apply(lambda s: (s ** 2).cumsum()) - agg[stat] ** 2).to_numpy(float)
        mean = prev_sum / np.maximum(prev_n, 1.0)
        var = prev_sq / np.maximum(prev_n, 1.0) - mean ** 2
        var = np.where(prev_n >= 3, np.maximum(var, 0.0), np.nan)
        sd = np.sqrt(var)
        glob = 5.5 if stat == "pts" else 2.6
        pri[f"prior_sd_{stat}"] = (sd * prev_n + glob * 6.0) / (prev_n + 6.0)
    pri.to_parquet(WORK / "priors.parquet", index=False)
    log(f"priors rows={len(pri):,} players={pri['pid'].nunique():,}")
    return pri


# ===========================================================================
# 3. Models: competing-risk hazard + production rate
# ===========================================================================
from sklearn.linear_model import LogisticRegression, PoissonRegressor

BASE_HAZ_STATIC = ["fouls", "margin_abs", "margin_signed", "big_flag", "starter",
                   "prior_min", "min_so_far", "prior_pf36", "L2", "L3"]
HAZ_DYN = ["k_min", "rem_left"]
RATE_BASE = ["logM", "starter", "fouls", "margin_abs", "big_flag",
             "pace_per_min", "prior_pf36", "L2", "L3"]
STAT_RATE_ORIG = {
    "pts": ["prior_ppm", "pts_rate_so_far"],
    "reb": ["prior_rpm", "reb_rate_so_far"],
}
PBP_CANDS = ["foul_pressure", "stint_min", "pace_per_min", "margin_x_q4",
             "fouls_x_q4", "hot_ratio"]
HAZ_CANDS = ["foul_pressure", "stint_min", "pace_per_min", "margin_x_q4", "fouls_x_q4"]
RATE_CANDS = ["hot_ratio"]


def _proba_fixed(clf, Xs, n_classes):
    p = clf.predict_proba(Xs)
    out = np.zeros((len(Xs), n_classes), dtype=np.float64)
    for j, c in enumerate(clf.classes_):
        out[:, int(c)] = p[:, j]
    return out


def fit_hazard(lm, tr_rid, tr_k, tr_on, tr_ec, tr_ent, train_mask, static_feats):
    all_feats = list(static_feats) + HAZ_DYN
    S = lm[static_feats].to_numpy(np.float32)
    rid = tr_rid
    m = train_mask[rid]
    k = tr_k.astype(np.float32)
    kmin = 2.0 * k
    remleft = lm["rem_time_min"].to_numpy(np.float32)[rid] - 2.0 * k
    X = np.column_stack([S[rid], kmin, remleft]).astype(np.float32)
    # exit model (on court)
    me = m & (tr_on == 1)
    Xe = X[me]
    ec = tr_ec[me]
    ye = np.where((ec == 1) | (ec == 2), 1, np.where(ec == 3, 2, np.where(ec == 4, 3, 0)))
    mu = Xe.mean(axis=0).astype(np.float64)
    sd = Xe.std(axis=0).astype(np.float64)
    sd[sd < 1e-9] = 1.0
    Xs = ((Xe - mu) / sd).astype(np.float32)
    exit_clf = LogisticRegression(C=0.5, max_iter=150, solver="lbfgs")
    exit_clf.fit(Xs, ye)
    # entry model (off court)
    mn = m & (tr_on == 0)
    Xn = X[mn]
    yn = tr_ent[mn]
    Xsn = ((Xn - mu) / sd).astype(np.float32)
    entry_clf = LogisticRegression(C=0.5, max_iter=150, solver="lbfgs")
    if len(np.unique(yn)) < 2:
        entry_clf = None
        entry_const = float(yn.mean()) if len(yn) else 0.0
    else:
        entry_clf.fit(Xsn, yn)
        entry_const = None
    return {
        "static_feats": list(static_feats), "all_feats": all_feats,
        "mu": mu, "sd": sd, "exit_clf": exit_clf, "entry_clf": entry_clf,
        "entry_const": entry_const,
    }


def simulate_hazard(lm_sub, hz):
    """Simulate expected remaining on-court minutes and exit-cause probs."""
    sf = hz["static_feats"]
    S = lm_sub[sf].to_numpy(np.float32)
    n = len(lm_sub)
    L = float(lm_sub["landmark_t"].iloc[0])
    n_b = int(round((HORIZON - L) / BUCKET))
    rem_t = lm_sub["rem_time_min"].to_numpy(np.float32)
    mu, sd = hz["mu"], hz["sd"]
    p_on = np.ones(n, dtype=np.float64)
    E_min = np.zeros(n, dtype=np.float64)
    cause_E = np.zeros((n, 3), dtype=np.float64)
    for k in range(n_b):
        ncol = S.shape[1] + 2
        Xk = np.empty((n, ncol), dtype=np.float32)
        Xk[:, :S.shape[1]] = S
        Xk[:, -2] = 2.0 * k
        Xk[:, -1] = rem_t - 2.0 * k
        Xs = ((Xk - mu) / sd).astype(np.float32)
        pe_cls = _proba_fixed(hz["exit_clf"], Xs, 4)
        pe_exit = np.clip(pe_cls[:, 1:].sum(axis=1), 0.0, 1.0)
        if hz["entry_clf"] is None:
            p_in = np.full(n, hz["entry_const"] if hz["entry_const"] is not None else 0.0)
        else:
            p_in = _proba_fixed(hz["entry_clf"], Xs, 2)[:, 1]
        E_min += p_on * (1.0 - 0.5 * pe_exit) * 2.0
        cause_E += p_on[:, None] * pe_cls[:, 1:]
        p_on = p_on * (1.0 - pe_exit) + (1.0 - p_on) * p_in
    return E_min, cause_E / max(n_b, 1)


def rate_matrix(df_sub, M_vals, stat, extra_feats):
    d = {"logM": np.log1p(np.maximum(M_vals, 0.0))}
    for c in RATE_BASE[1:] + STAT_RATE_ORIG[stat] + list(extra_feats):
        d[c] = df_sub[c].to_numpy(np.float64) if c in df_sub.columns else np.zeros(len(df_sub))
    cols = RATE_BASE + STAT_RATE_ORIG[stat] + list(extra_feats)
    return np.column_stack([d[c] for c in cols]), cols


def fit_rate_predict(lm, train_mask, test_mask, M_map, stat, extra_feats, sigma_train):
    tr_sub = lm[train_mask].copy()
    Xtr, cols = rate_matrix(tr_sub, M_map["train"][train_mask], stat, extra_feats)
    mu = Xtr.mean(0)
    sd = Xtr.std(0)
    sd[sd < 1e-9] = 1.0
    Xs = (Xtr - mu) / sd
    ytr = tr_sub[f"rem_{stat}"].to_numpy(float)
    model = PoissonRegressor(alpha=1e-4, max_iter=300)
    model.fit(Xs, ytr)
    pred_tr = np.clip(model.predict(Xs), 0.0, None)
    resid_sd = float(np.sqrt(np.mean((ytr - pred_tr) ** 2))) if sigma_train is None else sigma_train
    preds = {}
    for tag, mask in [("train", train_mask), ("test", test_mask)]:
        sub = lm[mask]
        Xv, _ = rate_matrix(sub, M_map[tag][mask], stat, extra_feats)
        Xsv = (Xv - mu) / sd
        preds[tag] = np.clip(model.predict(Xsv), 0.0, None)
    return preds, resid_sd


# ===========================================================================
# 4. Bootstrap helpers & market line builders
# ===========================================================================
def boot_paired(d, gid, date, seed=0, B=B_BOOT):
    d = np.asarray(d, float)
    gid = np.asarray(gid)
    date = np.asarray(date)
    out = {"n": int(len(d)), "mean": float(np.mean(d)) if len(d) else None}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
        C = len(uniq)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        sums = np.bincount(codes, weights=d, minlength=C)
        cnt = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + (31 if tag == "gid" else 37))
        idx = rng.integers(0, C, size=(B, C))
        cb = cnt[idx].sum(1)
        draw = sums[idx].sum(1) / np.maximum(cb, 1.0)
        out[f"ci_{tag}"] = [float(np.nanpercentile(draw, 2.5)),
                            float(np.nanpercentile(draw, 97.5))]
        out[f"p_{tag}"] = float((np.sum(draw >= 0.0) + 1.0) / (B + 1.0))
    vals = [x for x in [out.get("p_gid"), out.get("p_date")] if x is not None]
    out["p_no_improve"] = float(max(vals)) if vals else None
    return out


def price_matched_placebo(elig_ask, elig_profit, elig_cost, sel_ask, seed=0, n_iter=150):
    if len(sel_ask) == 0:
        return {"n": 0, "roi": None}
    bins_all = np.round(np.asarray(elig_ask, float) / 0.02).astype(int)
    sel_bins = np.round(np.asarray(sel_ask, float) / 0.02).astype(int)
    rng = np.random.default_rng(seed)
    rois = []
    for _ in range(n_iter):
        idxs = []
        for b in np.unique(sel_bins):
            c = int((sel_bins == b).sum())
            pool = np.where(bins_all == b)[0]
            if len(pool) < c:
                pool = np.where(np.abs(np.asarray(elig_ask) - b * 0.02) <= 0.05)[0]
            if len(pool) == 0:
                continue
            take = rng.choice(pool, size=min(c, len(pool)), replace=False)
            idxs.extend(take.tolist())
        if not idxs:
            continue
        idxs = np.array(idxs)
        cost = float(np.sum(np.asarray(elig_cost)[idxs]))
        prof = float(np.sum(np.asarray(elig_profit)[idxs]))
        if cost > 0:
            rois.append(prof / cost)
    return {"n": int(len(sel_ask)), "roi": float(np.mean(rois)) if rois else None}


def load_data_for_analysis():
    log("loading landmarks, priors, transitions ...")
    lm = pd.read_parquet(LM_PATH)
    pri = pd.read_parquet(WORK / "priors.parquet")
    pri = pri.rename(columns={"date": "date_et"})
    keep_pri = ["pid", "date_et", "n_prior", "prior_min", "prior_starter", "prior_ppm",
                "prior_rpm", "prior_pf36", "prior_pts_per_game", "prior_reb_per_game",
                "prior_sd_pts", "prior_sd_reb", "p_min_sum", "p_pts_sum", "p_reb_sum",
                "p_starter_sum"]
    lm = lm.merge(pri[keep_pri], on=["pid", "date_et"], how="left")
    lm = lm[~(lm["date_et"].astype(str).str[5:10].isin(NOV_EXCL))].copy()
    lm = lm[lm["n_prior"].fillna(0) >= 3].reset_index(drop=True)
    # derived features
    lm["big_flag"] = (lm["margin_abs"] >= 15.0).astype(float)
    lm["q4"] = (lm["landmark"] == 3).astype(float)
    lm["L2"] = (lm["landmark"] == 2).astype(float)
    lm["L3"] = (lm["landmark"] == 3).astype(float)
    lm["foul_pressure"] = lm["fouls"] / np.maximum(1.0, 6.0 - lm["fouls"])
    lm["stint_min"] = lm["stint_sec"] / 60.0
    lm["pace_per_min"] = lm["pace_pts"] / np.maximum(1.0, lm["elapsed_min"])
    lm["margin_x_q4"] = lm["margin_abs"] * lm["q4"]
    lm["fouls_x_q4"] = lm["fouls"] * lm["q4"]
    lm["rem_time_min"] = (HORIZON - lm["landmark_t"]) / 60.0
    lm["pts_rate_so_far"] = ((lm["pts_so_far"] + lm["prior_ppm"].fillna(0.4) * 4.0)
                             / (lm["min_so_far"] + 4.0))
    lm["reb_rate_so_far"] = ((lm["reb_so_far"] + lm["prior_rpm"].fillna(0.2) * 4.0)
                             / (lm["min_so_far"] + 4.0))
    lm["hot_ratio"] = np.clip(lm["pts_rate_so_far"] / np.maximum(lm["prior_ppm"].fillna(0.4), 0.05), 0.2, 2.5)
    lm["player_norm"] = ""
    # player names (for F3 panel join)
    con = duckdb.connect()
    pn = con.execute(f"""
        SELECT CAST(gid AS VARCHAR) gid, CAST(pid AS VARCHAR) pid,
               CAST(player_name AS VARCHAR) player_name
        FROM read_parquet('{PLAYERS_PARQ}')
    """).df()
    con.close()
    pn["gid"] = pn["gid"].astype(str)
    pn["pid"] = pn["pid"].astype(str)
    pn = pn.drop_duplicates(["gid", "pid"])
    pn["player_norm"] = pn["player_name"].map(norm_name)
    lm = lm.drop(columns=["player_norm"]).merge(
        pn[["gid", "pid", "player_norm"]], on=["gid", "pid"], how="left")
    lm["player_norm"] = lm["player_norm"].fillna("")
    # transitions joined to landmark row ids
    tr = pd.read_parquet(TR_PATH, columns=["gid", "pid", "landmark", "k", "on_start",
                                           "exit_cause", "entered"])
    key = lm[["gid", "pid", "landmark"]].copy()
    key["rid"] = np.arange(len(lm), dtype=np.int32)
    tr = tr.merge(key, on=["gid", "pid", "landmark"], how="inner")
    tr_rid = tr["rid"].to_numpy(np.int32)
    tr_k = tr["k"].to_numpy(np.int8)
    tr_on = tr["on_start"].to_numpy(np.int8)
    tr_ec = tr["exit_cause"].to_numpy(np.int8)
    tr_ent = tr["entered"].to_numpy(np.int8)
    del tr, key
    gc.collect()
    log(f"analysis lm rows={len(lm):,} games={lm.gid.nunique():,} tr rows={len(tr_rid):,} "
        f"seasons={lm.groupby('season')['gid'].nunique().to_dict()}")
    return lm, tr_rid, tr_k, tr_on, tr_ec, tr_ent


def load_hist_lines():
    con = duckdb.connect()
    b = con.execute(f"""
        SELECT CAST(gid AS VARCHAR) gid, CAST(pid AS VARCHAR) pid,
               CAST(date_et AS VARCHAR) date_et, CAST(season AS VARCHAR) season,
               CAST(stat AS VARCHAR) stat, TRY_CAST(line AS DOUBLE) b_line,
               TRY_CAST(nv_over AS DOUBLE) b_nv_over, TRY_CAST(po AS DOUBLE) b_po,
               TRY_CAST(pu AS DOUBLE) b_pu, TRY_CAST(over AS DOUBLE) b_over,
               TRY_CAST(actual AS DOUBLE) b_actual, TRY_CAST(mean_stat AS DOUBLE) b_mean_stat,
               TRY_CAST(sd_stat AS DOUBLE) b_sd_stat
        FROM read_parquet('{BASE_PATH}')
        WHERE stat IN ('pts','reb')
    """).df()
    con.close()
    b["stat"] = b["stat"].str.lower()
    b["date_et"] = b["date_et"].astype(str).str[:10]
    b["season_int"] = b["season"].map({"2023-24": 2023, "2024-25": 2024, "2025-26": 2025})
    b = b[~b["date_et"].str[5:10].isin(NOV_EXCL)]
    b = b.drop_duplicates(["gid", "pid", "stat"])
    log(f"hist real-vig lines rows={len(b):,} games={b.gid.nunique():,}")
    return b


def load_f3_lines():
    p = pd.read_parquet(F3_PANEL)
    p = p[p["series"].isin(["KXNBAPTS", "KXNBAREB"])].copy()
    yes = p[p["side"] == "yes"].copy()
    no = p[p["side"] == "no"].set_index("ticker")
    yes["absmid"] = (yes["mid"] - 0.5).abs()
    yes = yes.sort_values(["game_id", "player", "series", "absmid", "line"])
    main = yes.groupby(["game_id", "player", "series"], as_index=False).head(1).copy()
    main["ask_yes"] = main["ask"].astype(float)
    main["bid_yes"] = main["bid"].astype(float)
    main["mid_yes"] = main["mid"].astype(float)
    main["y_yes"] = main["y"].astype(float)
    main["ask_no"] = main["ticker"].map(no["ask"]).astype(float)
    main["bid_no"] = main["ticker"].map(no["bid"]).astype(float)
    main["mid_no"] = main["ticker"].map(no["mid"]).astype(float)
    main["y_no"] = main["ticker"].map(no["y"]).astype(float)
    main["stat"] = main["series"].map({"KXNBAPTS": "pts", "KXNBAREB": "reb"})
    main["player_norm"] = main["player"].map(norm_name)
    main["et_date"] = (pd.to_datetime(main["game_start_utc"], utc=True)
                        .dt.tz_convert(ET).dt.strftime("%Y-%m-%d"))
    main["ask_valid"] = main["ask_valid"].astype(bool)
    main["spread_yes"] = main["ask_yes"] - main["bid_yes"]
    main["spread_no"] = main["ask_no"] - main["bid_no"]
    main = main.rename(columns={"game_id": "gid"})
    main["gid"] = main["gid"].astype(str)
    log(f"F3 Kalshi main lines rows={len(main):,} games={main.gid.nunique():,} "
        f"dates={main.et_date.nunique():,} stats={main.stat.value_counts().to_dict()}")
    return main


# ===========================================================================
# 5. Fold evaluation
# ===========================================================================
_TESTS = []


def add_test(rec):
    _TESTS.append(rec)
    return rec


def evaluate_fold(lm, TR, name, train_mask, test_mask, market, hist_lines, f3_lines,
                  extra_haz=None, extra_rate_pts=None, extra_rate_reb=None,
                  collect=True, seed=0, landmark_eval=(2, 3)):
    tr_rid, tr_k, tr_on, tr_ec, tr_ent = TR
    extra_haz = list(extra_haz or [])
    extra_rate_pts = list(extra_rate_pts or [])
    extra_rate_reb = list(extra_rate_reb or [])
    static_feats = BASE_HAZ_STATIC + extra_haz
    hz = fit_hazard(lm, tr_rid, tr_k, tr_on, tr_ec, tr_ent, train_mask, static_feats)
    M_map = {"train": np.zeros(len(lm)), "test": np.zeros(len(lm))}
    for L in (1, 2, 3):
        for tag, mask in [("train", train_mask), ("test", test_mask)]:
            idx = np.where(mask & (lm["landmark"].to_numpy() == L))[0]
            if len(idx) == 0:
                continue
            sub = lm.iloc[idx]
            E_min, _ = simulate_hazard(sub, hz)
            M_map[tag][idx] = E_min
    preds = {}
    preds["pts"], sd_pts = fit_rate_predict(
        lm, train_mask, test_mask, M_map, "pts", extra_rate_pts, None)
    preds["reb"], sd_reb = fit_rate_predict(
        lm, train_mask, test_mask, M_map, "reb", extra_rate_reb, None)
    sig = {"pts": sd_pts, "reb": sd_reb}
    out = {"fold": name, "market": market, "n_train_lm": int(train_mask.sum()),
           "n_test_lm": int(test_mask.sum()), "models": {}}
    te_idx = np.where(test_mask)[0]
    te = lm.iloc[te_idx].copy()
    te["M_hat"] = M_map["test"][te_idx]
    te["rem_pts_hat"] = preds["pts"]["test"]
    te["rem_reb_hat"] = preds["reb"]["test"]
    # residual sigma from train
    tr_idx = np.where(train_mask)[0]
    tr_sub = lm.iloc[tr_idx].copy()
    for stat in ("pts", "reb"):
        pass
    # baselines (state-hybrid naive time scaling and pregame prior)
    frac = te["rem_time_min"].to_numpy(float) / 48.0
    for stat, sg in sig.items():
        prior_pg = te[f"prior_{stat}_per_game"].to_numpy(float)
        prior_sd = te[f"prior_sd_{stat}"].to_numpy(float)
        prior_sd = np.where(np.isfinite(prior_sd) & (prior_sd > 0), prior_sd, 5.5 if stat == "pts" else 2.6)
        te[f"mean_hybrid_{stat}"] = te[f"{stat}_so_far"].to_numpy(float) + prior_pg * frac
        te[f"pregame_{stat}"] = prior_pg
        te[f"pregame_sd_{stat}"] = prior_sd
        te[f"sd_resid_{stat}"] = sg
    # --- predictive RMSE/MSE on all test rows ---
    for stat in ("pts", "reb"):
        y = te[f"rem_{stat}"].to_numpy(float)
        if not len(y):
            continue
        pm = te[f"rem_{stat}_hat"].to_numpy(float)
        ph = te[f"mean_hybrid_{stat}"].to_numpy(float) - te[f"{stat}_so_far"].to_numpy(float)
        pp = te[f"prior_{stat}_per_game"].to_numpy(float) * frac
        for L in landmark_eval:
            m = te["landmark"].to_numpy() == L
            if m.sum() < 10:
                continue
            rng_g = te["gid"].to_numpy()[m]
            rng_d = te["date_et"].to_numpy()[m]
            res = {}
            for tag, pr in [("cr", pm), ("hybrid", ph), ("prior", pp)]:
                res[tag] = {"rmse": float(np.sqrt(np.mean((y[m] - pr[m]) ** 2))),
                            "mae": float(np.mean(np.abs(y[m] - pr[m]))),
                            "mse": float(np.mean((y[m] - pr[m]) ** 2))}
            d_mse = (y[m] - pm[m]) ** 2 - (y[m] - ph[m]) ** 2
            bp = boot_paired(d_mse, rng_g, rng_d, seed=seed + (11 if stat == "pts" else 13) + L)
            out["models"].setdefault(stat, {})[f"L{L}"] = {
                "n": int(m.sum()), "rmse": {k: res[k]["rmse"] for k in res},
                "mae": {k: res[k]["mae"] for k in res},
                "delta_rmse_cr_minus_hybrid": res["cr"]["rmse"] - res["hybrid"]["rmse"],
                "mse_diff_cr_minus_hybrid": {"mean": bp.get("mean"),
                    "ci_gid": bp.get("ci_gid"), "ci_date": bp.get("ci_date"),
                    "p_raw": bp.get("p_no_improve")},
            }
            if collect:
                add_test({"id": f"{name}|{stat}|L{L}|mse_cr_vs_hybrid", "fold": name,
                          "market": market, "stat": stat, "landmark": L,
                          "kind": "mse", "metric": "mse_rem", "n": int(m.sum()),
                          "delta": bp.get("mean"), "ci_gid": bp.get("ci_gid"),
                          "ci_date": bp.get("ci_date"), "p_raw": bp.get("p_no_improve"),
                          "beneficial": bool((bp.get("mean") or 0) < 0)})
    # --- market scoring (Brier/logloss) + diagnostic ROI ---
    for stat in ("pts", "reb"):
        # join te with lines
        te["stat"] = stat
        if market == "hist":
            if hist_lines is None:
                continue
            ln = hist_lines[hist_lines["stat"] == stat].copy()
            ln = ln[ln["season_int"] == int(te["season"].mode().iloc[0])] if len(te) else ln
            ln = ln.drop(columns=["season_int"])
            j = te.merge(ln, on=["gid", "pid", "stat", "date_et"], how="inner")
        else:
            if f3_lines is None:
                continue
            ln = f3_lines[f3_lines["stat"] == stat].copy()
            j = te.merge(ln, on=["gid", "player_norm", "stat"], how="inner",
                         suffixes=("", "_f3"))
        if len(j) < 5:
            out.setdefault("market_eval", {})[stat] = {"n_join": int(len(j))}
            continue
        frac_j = j["rem_time_min"].to_numpy(float) / 48.0
        for L in landmark_eval:
            jl = j[j["landmark"] == L].copy()
            if len(jl) < 5:
                continue
            m_sub = jl
            sg = m_sub[f"sd_resid_{stat}"].to_numpy(float) if False else sig[stat]
            mean_cr = m_sub[f"{stat}_so_far"].to_numpy(float) + m_sub[f"rem_{stat}_hat"].to_numpy(float)
            mean_hy = m_sub[f"mean_hybrid_{stat}"].to_numpy(float)
            mean_pr = m_sub[f"pregame_{stat}"].to_numpy(float)
            line = m_sub["b_line"].to_numpy(float) if market == "hist" else m_sub["line"].to_numpy(float)
            if market == "hist":
                p_mkt = np.clip(m_sub["b_nv_over"].to_numpy(float), 1e-6, 1 - 1e-6)
                y_over = m_sub["b_over"].to_numpy(float)
            else:
                p_mkt = np.clip(m_sub["mid_yes"].to_numpy(float), 1e-6, 1 - 1e-6)
                y_over = m_sub["y_yes"].to_numpy(float)
            def p_from_mean(mu, sd):
                z = (line - mu) / np.maximum(sd, 0.2)
                return np.clip(1.0 - norm.cdf(z), 1e-6, 1 - 1e-6)
            p_cr = p_from_mean(mean_cr, sg)
            p_hy = p_from_mean(mean_hy, sg)
            p_pr = p_from_mean(mean_pr, m_sub[f"pregame_sd_{stat}"].to_numpy(float))
            g = m_sub["gid"].to_numpy()
            d = m_sub["date_et"].to_numpy()
            bm = boot_two_metrics(y_over, p_cr, p_mkt, g, d,
                                  seed=seed + (51 if stat == "pts" else 53) + L, B=B_BOOT)
            bh = boot_two_metrics(y_over, p_cr, p_hy, g, d,
                                  seed=seed + (61 if stat == "pts" else 63) + L, B=B_BOOT)
            bp = boot_two_metrics(y_over, p_cr, p_pr, g, d,
                                  seed=seed + (71 if stat == "pts" else 73) + L, B=B_BOOT)
            out.setdefault("market_eval", {}).setdefault(stat, {})[f"L{L}"] = {
                "n": int(len(m_sub)), "n_games": int(m_sub["gid"].nunique()),
                "n_dates": int(m_sub["date_et"].nunique()),
                "p_model_mean": float(p_cr.mean()), "p_mkt_mean": float(p_mkt.mean()),
                "hit_rate": float(y_over.mean()),
                "vs_market": {"d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                              "ci_gid_brier": bm["ci_gid"]["d_brier"],
                              "ci_date_brier": bm["ci_date"]["d_brier"],
                              "ci_gid_ll": bm["ci_gid"]["d_ll"],
                              "ci_date_ll": bm["ci_date"]["d_ll"],
                              "p_cons_brier": bm["p_cons"]["d_brier"],
                              "p_cons_ll": bm["p_cons"]["d_ll"],
                              "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                              "ll_model": bm["logloss_model"], "ll_market": bm["logloss_market"]},
                "vs_hybrid": {"d_brier": bh["d_brier"], "d_ll": bh["d_ll"],
                              "ci_gid_brier": bh["ci_gid"]["d_brier"],
                              "ci_date_brier": bh["ci_date"]["d_brier"],
                              "p_cons_brier": bh["p_cons"]["d_brier"],
                              "p_cons_ll": bh["p_cons"]["d_ll"],
                              "brier_model": bh["brier_model"], "brier_hybrid": bh["brier_market"]},
                "vs_prior": {"d_brier": bp["d_brier"], "d_ll": bp["d_ll"],
                             "p_cons_brier": bp["p_cons"]["d_brier"]},
            }
            if collect:
                add_test({"id": f"{name}|{stat}|L{L}|brier_cr_vs_market", "fold": name,
                          "market": market, "stat": stat, "landmark": L,
                          "kind": "brier_vs_market", "metric": "brier", "n": int(len(m_sub)),
                          "delta": bm["d_brier"], "ci_gid": bm["ci_gid"]["d_brier"],
                          "ci_date": bm["ci_date"]["d_brier"],
                          "p_raw": bm["p_cons"]["d_brier"],
                          "beneficial": bool(bm["d_brier"] < 0)})
                add_test({"id": f"{name}|{stat}|L{L}|ll_cr_vs_market", "fold": name,
                          "market": market, "stat": stat, "landmark": L,
                          "kind": "ll_vs_market", "metric": "logloss", "n": int(len(m_sub)),
                          "delta": bm["d_ll"], "ci_gid": bm["ci_gid"]["d_ll"],
                          "ci_date": bm["ci_date"]["d_ll"],
                          "p_raw": bm["p_cons"]["d_ll"],
                          "beneficial": bool(bm["d_ll"] < 0)})
                add_test({"id": f"{name}|{stat}|L{L}|brier_cr_vs_hybrid", "fold": name,
                          "market": market, "stat": stat, "landmark": L,
                          "kind": "brier_vs_hybrid", "metric": "brier", "n": int(len(m_sub)),
                          "delta": bh["d_brier"], "ci_gid": bh["ci_gid"]["d_brier"],
                          "ci_date": bh["ci_date"]["d_brier"],
                          "p_raw": bh["p_cons"]["d_brier"],
                          "beneficial": bool(bh["d_brier"] < 0)})
            # diagnostic ROI (L3 primary only) using positive-EV bet rule
            if L == 3:
                if market == "hist":
                    ask_o = m_sub["b_po"].to_numpy(float)
                    ask_u = m_sub["b_pu"].to_numpy(float)
                    sp_o = np.zeros(len(m_sub)); sp_u = np.zeros(len(m_sub))
                    valid = (np.isfinite(ask_o) & np.isfinite(ask_u)
                             & (ask_o >= ASK_LO) & (ask_o <= ASK_HI)
                             & (ask_u >= ASK_LO) & (ask_u <= ASK_HI))
                else:
                    ask_o = m_sub["ask_yes"].to_numpy(float)
                    ask_u = m_sub["ask_no"].to_numpy(float)
                    sp_o = m_sub["spread_yes"].to_numpy(float)
                    sp_u = m_sub["spread_no"].to_numpy(float)
                    valid = (m_sub["ask_valid"].to_numpy(bool) & np.isfinite(ask_o)
                             & np.isfinite(ask_u) & (ask_o >= ASK_LO) & (ask_o <= ASK_HI)
                             & (ask_u >= ASK_LO) & (ask_u <= ASK_HI)
                             & (sp_o <= SPREAD_MAX + 1e-9) & (sp_u <= SPREAD_MAX + 1e-9))
                fee_o = taker_fee(np.where(np.isfinite(ask_o), ask_o, 0.5))
                fee_u = taker_fee(np.where(np.isfinite(ask_u), ask_u, 0.5))
                ev_o = p_cr - (ask_o + fee_o)
                ev_u = (1.0 - p_cr) - (ask_u + fee_u)
                sel_o = valid & (ev_o > 0.0)
                sel_u = valid & (ev_u > 0.0) & ~sel_o
                profit = np.zeros(len(m_sub)); cost = np.zeros(len(m_sub)); ybet = np.zeros(len(m_sub)); askbet = np.zeros(len(m_sub))
                profit[sel_o] = y_over[sel_o] - (ask_o[sel_o] + fee_o[sel_o])
                cost[sel_o] = ask_o[sel_o] + fee_o[sel_o]
                ybet[sel_o] = y_over[sel_o]; askbet[sel_o] = ask_o[sel_o]
                profit[sel_u] = (1.0 - y_over[sel_u]) - (ask_u[sel_u] + fee_u[sel_u])
                cost[sel_u] = ask_u[sel_u] + fee_u[sel_u]
                ybet[sel_u] = 1.0 - y_over[sel_u]; askbet[sel_u] = ask_u[sel_u]
                sel = sel_o | sel_u
                roi_info = {"n_eligible": int(valid.sum()), "n_bets": int(sel.sum())}
                if sel.sum() >= 10:
                    r = boot_roi(profit[sel], cost[sel], g[sel], d[sel],
                                 seed=seed + 81, B=B_BOOT)
                    el_ask = np.concatenate([ask_o[valid], ask_u[valid]])
                    el_prof = np.concatenate([y_over[valid] - (ask_o[valid] + fee_o[valid]),
                                              (1.0 - y_over[valid]) - (ask_u[valid] + fee_u[valid])])
                    el_cost = np.concatenate([ask_o[valid] + fee_o[valid], ask_u[valid] + fee_u[valid]])
                    pl = price_matched_placebo(el_ask, el_prof, el_cost, askbet[sel], seed=seed + 83)
                    roi_info.update({
                        "n": int(sel.sum()),
                        "n_games": int(pd.Series(g[sel]).nunique()),
                        "n_dates": int(pd.Series(d[sel]).nunique()),
                        "roi": r["roi"], "ci_gid": r["ci_gid"], "ci_date": r["ci_date"],
                        "p_le0_cons": r.get("p_le0_cons"), "hit_rate": float(ybet[sel].mean()),
                        "mean_ask": float(askbet[sel].mean()), "placebo_roi": pl["roi"],
                    })
                    if collect:
                        add_test({"id": f"{name}|{stat}|L3|roi_diag", "fold": name,
                                  "market": market, "stat": stat, "landmark": 3,
                                  "kind": "roi", "metric": "roi", "n": int(sel.sum()),
                                  "delta": r["roi"], "ci_gid": r["ci_gid"], "ci_date": r["ci_date"],
                                  "p_raw": r.get("p_le0_cons"),
                                  "beneficial": bool((r["roi"] or -1) > 0)})
                out["market_eval"][stat][f"L{L}"]["roi_diag"] = roi_info
    return out, {"sd_pts": sd_pts, "sd_reb": sd_reb}


def run_candidate_tests(lm, TR, folds, hist_lines, f3_lines, base_rmse, candidates):
    """Feature-discovery candidates: add one candidate and test dMSE on test rows."""
    res = {}
    for cand in candidates:
        res[cand] = {}
        for fold in folds:
            name, train_mask, test_mask, market = fold
            extra_haz = [cand] if cand in HAZ_CANDS else []
            extra_rp = [cand] if cand in RATE_CANDS else []
            out, _ = evaluate_fold(lm, TR, name, train_mask, test_mask, market,
                                   hist_lines, f3_lines, extra_haz=extra_haz,
                                   extra_rate_pts=extra_rp, collect=False,
                                   seed=SEED + 9000 + abs(hash(cand)) % 1000,
                                   landmark_eval=(3,))
            m = out["models"].get("pts", {}).get("L3")
            if m is None:
                continue
            key = f"{name}|pts|L3"
            base = base_rmse.get(key)
            d_rmse = m["rmse"]["cr"] - base if base is not None else None
            md = m["mse_diff_cr_minus_hybrid"]
            # formal test: candidate vs base model MSE on same test rows is not directly paired;
            # use candidate model vs hybrid MSE (same reference baseline) for dMSE test
            p_raw = md.get("p_raw")
            rec = {"id": f"{name}|pts|L3|cand_{cand}_vs_hybrid_mse", "fold": name,
                   "market": market, "stat": "pts", "landmark": 3,
                   "kind": "candidate_mse", "metric": "mse_rem", "n": m["n"],
                   "delta": md.get("mean"), "ci_gid": md.get("ci_gid"),
                   "ci_date": md.get("ci_date"), "p_raw": p_raw,
                   "beneficial": bool((md.get("mean") or 0) < 0),
                   "cand": cand, "rmse": m["rmse"]["cr"],
                   "delta_rmse_vs_base": d_rmse}
            add_test(rec)
            res[cand][name] = rec
    return res


def run_analysis():
    global _TESTS
    _TESTS = []
    from sklearn.linear_model import LogisticRegression as _LR  # noqa
    lm, tr_rid, tr_k, tr_on, tr_ec, tr_ent = load_data_for_analysis()
    TR = (tr_rid, tr_k, tr_on, tr_ec, tr_ent)
    hist_lines = load_hist_lines()
    f3_lines = load_f3_lines()
    season = lm["season"].to_numpy()
    date = lm["date_et"].astype(str).to_numpy()
    folds = []
    folds.append(("F1", season == 2023, season == 2024, "hist"))
    folds.append(("F2", np.isin(season, [2023, 2024]), season == 2025, "hist"))
    f3_specs = [("F3a", "2026-12-03", "2026-12-06", "2026-12-07", "2026-12-13"),
                ("F3b", "2026-12-03", "2026-12-13", "2026-12-14", "2026-12-19"),
                ("F3c", "2026-12-03", "2026-12-19", "2026-12-21", "2026-12-27")]
    for nm, t0, t1, te0, te1 in f3_specs:
        trm = (season == 2026) & (date >= t0) & (date <= t1)
        tem = (season == 2026) & (date >= te0) & (date <= te1)
        folds.append((nm, trm, tem, "f3"))
    fold_results = {}
    base_rmse = {}
    for i, (nm, trm, tem, market) in enumerate(folds):
        if trm.sum() == 0 or tem.sum() == 0:
            log(f"fold {nm} empty train/test ({trm.sum()}/{tem.sum()}), skipping")
            continue
        log(f"running fold {nm} market={market} train={trm.sum():,} test={tem.sum():,}")
        out, sg = evaluate_fold(lm, TR, nm, trm, tem, market, hist_lines, f3_lines,
                                seed=SEED + 100 * i, landmark_eval=(2, 3))
        fold_results[nm] = out
        for stat in ("pts", "reb"):
            for L in (2, 3):
                m = out["models"].get(stat, {}).get(f"L{L}")
                if m:
                    base_rmse[f"{nm}|{stat}|L{L}"] = m["rmse"]["cr"]
        log(f"  {nm} done: " + "; ".join(
            f"{st}L{L} rmse_cr={out['models'][st][f'L{L}']['rmse']['cr']:.3f}"
            for st in ("pts", "reb") for L in (2, 3)
            if st in out.get("models", {}) and f"L{L}" in out["models"][st]))
    # feature-discovery candidate tests on F1/F2 (pts, L3)
    cand_folds = [f for f in folds if f[0] in ("F1", "F2")]
    log("running feature-discovery candidate tests (F1,F2; pts L3) ...")
    cand_results = run_candidate_tests(lm, TR, cand_folds, hist_lines, f3_lines,
                                       base_rmse, PBP_CANDS)
    # multiplicity across all collected tests
    pvals = [t.get("p_raw") for t in _TESTS]
    q_bh = bh_adjust(pvals)
    q_hm = holm_adjust(pvals)
    for t, qb, qh in zip(_TESTS, q_bh, q_hm):
        t["q_bh"] = None if qb is None or not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if qh is None or not np.isfinite(qh) else float(qh)
    n_bh = int(sum(1 for t in _TESTS if (t.get("q_bh") or 1) <= 0.05))
    n_bh_ben = int(sum(1 for t in _TESTS if (t.get("q_bh") or 1) <= 0.05 and t.get("beneficial")))
    n_hm = int(sum(1 for t in _TESTS if (t.get("q_holm") or 1) <= 0.05))
    n_hm_ben = int(sum(1 for t in _TESTS if (t.get("q_holm") or 1) <= 0.05 and t.get("beneficial")))
    # gates / verdict
    def find_test(tid):
        for t in _TESTS:
            if t["id"] == tid:
                return t
        return None
    # primary predictive hypothesis: pts & reb at L3, MSE vs hybrid in F1 & F2, consistent F3 sign
    prim_pts = [find_test(f"{f}|pts|L3|mse_cr_vs_hybrid") for f in ("F1", "F2", "F3a", "F3b", "F3c")]
    prim_reb = [find_test(f"{f}|reb|L3|mse_cr_vs_hybrid") for f in ("F1", "F2", "F3a", "F3b", "F3c")]
    def pass_fold(t):
        return bool(t is not None and t.get("delta") is not None and t["delta"] < 0
                    and t.get("ci_gid") and t["ci_gid"][1] is not None and t["ci_gid"][1] < 0
                    and t.get("q_bh") is not None and t["q_bh"] <= 0.05)
    f1_pts = find_test("F1|pts|L3|mse_cr_vs_hybrid")
    f2_pts = find_test("F2|pts|L3|mse_cr_vs_hybrid")
    f1_reb = find_test("F1|reb|L3|mse_cr_vs_hybrid")
    f2_reb = find_test("F2|reb|L3|mse_cr_vs_hybrid")
    def direction_ok(ts):
        vals = [t.get("delta") for t in ts if t is not None and t.get("delta") is not None]
        return bool(vals) and all(v < 0 for v in vals)
    deployable = bool((pass_fold(f1_pts) and pass_fold(f2_pts) and direction_ok(prim_pts))
                      or (pass_fold(f1_reb) and pass_fold(f2_reb) and direction_ok(prim_reb)))
    # live market quotes absent -> EDGE impossible
    live_quotes_available = False
    verdict = "EDGE" if False else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    # coverage summary
    cov = {
        "n_lm_rows": int(len(lm)), "games": int(lm.gid.nunique()),
        "seasons": {str(k): int(v) for k, v in lm.groupby("season")["gid"].nunique().items()},
        "dates": int(lm.date_et.nunique()),
        "landmarks": {str(k): int(v) for k, v in lm.landmark.value_counts().sort_index().items()},
        "f3_lm_games": int(lm[lm.season == 2026].gid.nunique()),
        "f3_lm_dates": sorted(lm[lm.season == 2026].date_et.unique().tolist()),
        "live_market_quotes_available": live_quotes_available,
        "hist_lines_rows": int(len(hist_lines)),
        "f3_main_lines_rows": int(len(f3_lines)),
        "f3_main_lines_games_in_pbp": int(f3_lines.gid.isin(set(lm.gid)).sum()),
    }
    extract_audit = json.load(open(WORK / "extract_audit.json"))
    result = sanitize({
        "study": STUDY, "verdict": verdict, "deployable_fix": deployable,
        "edge": False, "live_quotes_available": live_quotes_available,
        "coverage": cov, "extract_audit": extract_audit,
        "folds": fold_results, "candidate_results": cand_results,
        "tests": _TESTS,
        "multiplicity": {"n_tests": len(_TESTS), "n_bh_le_005": n_bh,
                         "n_bh_le_005_beneficial": n_bh_ben,
                         "n_holm_le_005": n_hm, "n_holm_le_005_beneficial": n_hm_ben},
    })
    json.dump(result, open(OUT_JSON, "w"), indent=1)
    write_report(result)
    log(f"analysis complete verdict={verdict} tests={len(_TESTS)} "
        f"BH_ben={n_bh_ben} Holm_ben={n_hm_ben}")
    return result


def write_report(res):
    cov = res["coverage"]
    ex = res["extract_audit"]
    folds = res["folds"]
    ms = res["multiplicity"]
    L = []
    L.append("# FBQ-959: Competing-Risk Survival Model for NBA Player Exits")
    L.append("")
    L.append(f"- Study: `FBQ-959` | generated: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} | seed: {SEED} | B={B_BOOT}")
    L.append(f"- **Verdict: {res['verdict']}** (EDGE=False, DEPLOYABLE_FIX={res['deployable_fix']})")
    L.append(f"- Formal tests: {ms['n_tests']} | BH q<=0.05: {ms['n_bh_le_005']} (beneficial {ms['n_bh_le_005_beneficial']}) | Holm<=0.05: {ms['n_holm_le_005']} (beneficial {ms['n_holm_le_005_beneficial']})")
    L.append("")
    L.append("## Bottom Line (strongest counterargument first)")
    L.append("- **Counterargument:** The NBA market and standard pregame projections already encode each player's minutes, foul rate, role and blowout tendency. In-game score, clock and fouls are visible to live traders, so any remaining production adjustment is likely priced live; fees and spread can exceed the residual. Also, no archived live in-game quotes were available locally, so ROI cannot be certified against executable live prices.")
    L.append(f"- **Verdict basis:** No live in-game market quotes are present locally (quote_time_log/panel are pregame only: `pregame=True`); historical lines are pregame real-vig consensus and F3 panel is T-16..27 min pregame real Kalshi asks. EDGE is therefore structurally unavailable and the verdict is capped below EDGE. Predictive tests are reported across F1/F2/F3.")
    L.append(f"- **Deployable-fix gate:** {'PASS' if res['deployable_fix'] else 'FAIL'} on the pre-registered primary check (competing-risk model MSE vs naive state-adjusted hybrid at Q4 start, pts and rebounds, F1+F2 significant and F3 same direction).")
    L.append("")
    L.append("## Data & Fixed Split")
    L.append(f"- PBP extraction: games_ok={ex['games_ok']:,}, OT excluded={ex['ot_excluded']}, skipped={ex['skipped']}, bad_subs={ex['bad_subs']}; validation vs box: pts MAE={fmt(ex['pts_mae'],4)} exact={fmt(ex['pts_exact_frac'],4)}, reb MAE={fmt(ex['reb_mae'],4)} exact={fmt(ex['reb_exact_frac'],4)}, pf MAE={fmt(ex['pf_mae'],4)} exact={fmt(ex['pf_exact_frac'],4)}; sources={ex['sources']}.")
    L.append(f"- Landmark rows={cov['n_lm_rows']:,} games={cov['games']:,} dates={cov['dates']:,} seasons={cov['seasons']}; landmarks per type={cov['landmarks']}; priors strictly prior date (n_prior>=3).")
    L.append(f"- Historical real-vig consensus lines (PTS+REB) rows={cov['hist_lines_rows']:,}; fair==ask banned rows used=0. F3 Kalshi main lines rows={cov['f3_main_lines_rows']:,} (games matched to PBP={cov['f3_main_lines_games_in_pbp']:,}); F3 dates={cov['f3_lm_dates']}.")
    L.append("- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 canonical FBQ-911 Design B rolling-origin folds on 2026-27 Dec ET dates (train 12-03..06 -> test 12-07..13; train 12-03..13 -> test 12-14..19; train 12-03..19 -> test 12-21..27). Nov 28-29 excluded; ET dates from America/New_York; zero game overlap.")
    L.append("- Guardrails: no SQLite opened; synthetic-ask `translated_main_fair` rows used=0; historical real-vig consensus; F3 real Kalshi asks; exact taker fee ceil(0.07*p*(1-p)*100)/100; spread<=0.05 for F3; DNP excluded via box min>0; no maker-ROI claim; no independent SGP baseline; no bets/APIs.")
    L.append("")
    L.append("## Model")
    L.append("- Discrete-time competing-risk hazard in 2-minute buckets from each landmark (Q2/Q3/Q4 start) to regulation end: exit causes = foul exit (foul-out + foul-trouble sub), blowout removal (Q4, |margin|>=15), routine substitution; plus re-entry hazard. Multinomial logistic exit hazard + binary logistic entry hazard, fitted on earlier-season (or earlier-date) transitions only, then forward-simulated to expected remaining on-court minutes (re-entry allowed).")
    L.append("- Remaining points/rebounds = Poisson rate model on simulated expected remaining minutes (`logM`) plus causal prior rate, observed rate so far, fouls, margin, pace and landmark. Baselines: B1_market_close (pregame real-vig / Kalshi mid), B_prior (pregame prior mean/sd), B_hybrid (points so far + prior per-game rate x remaining time fraction, same residual sigma).")
    L.append("- Feature-discovery candidates from local PBP (WF-tested, included in BH/Holm): `foul_pressure`, `stint_min` (continuous on-court fatigue), `pace_per_min` (game pace so far), `margin_x_q4`, `fouls_x_q4`, `hot_ratio` (shrunk observed vs prior scoring rate).")
    L.append("")
    L.append("## Predictive Results (remaining production, test landmarks Q3/Q4)")
    rows = []
    for nm in ["F1", "F2", "F3a", "F3b", "F3c"]:
        if nm not in folds:
            continue
        for stat in ("pts", "reb"):
            for LL in (2, 3):
                m = folds[nm].get("models", {}).get(stat, {}).get(f"L{LL}")
                if not m:
                    continue
                md = m["mse_diff_cr_minus_hybrid"]
                rows.append([nm, stat.upper(), f"Q{LL+1}", m["n"],
                             fmt(m["rmse"]["cr"]), fmt(m["rmse"]["hybrid"]),
                             fmt(m["rmse"]["prior"]),
                             fmt(m["delta_rmse_cr_minus_hybrid"]),
                             fmt_ci(md.get("ci_gid")), fmt_ci(md.get("ci_date")),
                             fmt(md.get("p_raw"))])
    L.append(md_table(["Fold", "Stat", "Landmark", "n", "RMSE_CR", "RMSE_naive", "RMSE_pregame",
                       "dRMSE(CR-naive)", "MSE d CI_gid", "MSE d CI_date", "p_no_impr"], rows))
    L.append("")
    L.append("## Market Scoring (Brier / log-loss) and Diagnostic ROI")
    L.append("NOTE: market prices are pregame (real-vig consensus close historical; real Kalshi T-16..27m asks F3), NOT live in-game quotes. Beating pregame B1 mostly reflects in-game information being newer than a stale pregame line; it is NOT evidence of live-market edge. ROI rows are diagnostic only and NOT executable live.")
    L.append("")
    rows = []
    for nm in ["F1", "F2", "F3a", "F3b", "F3c"]:
        if nm not in folds:
            continue
        me = folds[nm].get("market_eval", {})
        for stat in ("pts", "reb"):
            for LL in (2, 3):
                d = me.get(stat, {}).get(f"L{LL}")
                if not d or "vs_market" not in d:
                    continue
                vm = d["vs_market"]; vh = d["vs_hybrid"]
                rows.append([nm, stat.upper(), f"Q{LL+1}", d["n"], d["n_games"], d["n_dates"],
                             fmt(vm["brier_model"]), fmt(vm["brier_market"]), fmt(vm["d_brier"]),
                             fmt_ci(vm["ci_gid_brier"]), fmt_ci(vm["ci_date_brier"]),
                             fmt(vm["d_ll"]), fmt(vm["p_cons_ll"]),
                             fmt(vh["d_brier"]), fmt(vh["p_cons_brier"])])
    L.append(md_table(["Fold", "Stat", "LM", "n", "games", "dates", "Brier_CR", "Brier_mkt",
                       "dBrier(CR-mkt)", "CI_gid", "CI_date", "dLL(CR-mkt)", "pLL",
                       "dBrier(CR-hybrid)", "pBrier_hyb"], rows))
    L.append("")
    rows = []
    for nm in ["F1", "F2", "F3a", "F3b", "F3c"]:
        if nm not in folds:
            continue
        me = folds[nm].get("market_eval", {})
        for stat in ("pts", "reb"):
            d = me.get(stat, {}).get("L3", {})
            r = d.get("roi_diag") if d else None
            if not r:
                continue
            if "roi" in r:
                rows.append([nm, stat.upper(), r["n_eligible"], r["n"], r["n_dates"],
                             pct(r["roi"]), pct_ci(r["ci_gid"]), pct_ci(r["ci_date"]),
                             fmt(r.get("p_le0_cons")), pct(r.get("placebo_roi"))])
            else:
                rows.append([nm, stat.upper(), r.get("n_eligible"), r.get("n_bets"), "-",
                             "n<10", "-", "-", "-", "-"])
    L.append(md_table(["Fold", "Stat", "eligible", "bets", "dates", "ROI_diag", "CI_gid",
                       "CI_date", "p_le0", "placebo_ROI"], rows))
    L.append("")
    L.append("## Feature-Discovery Candidates (WF test, pts Q4 primary)")
    rows = []
    for t in res["tests"]:
        if t.get("kind") == "candidate_mse":
            rows.append([t["fold"], t.get("cand"), t["n"], fmt(t.get("delta")),
                         fmt_ci(t.get("ci_gid")), fmt_ci(t.get("ci_date")),
                         fmt(t.get("p_raw")), fmt(t.get("q_bh")), fmt(t.get("q_holm")),
                         fmt(t.get("rmse")), fmt(t.get("delta_rmse_vs_base"))])
    L.append(md_table(["Fold", "Candidate", "n", "dMSE(cand-naive)", "CI_gid", "CI_date",
                       "p_raw", "q_BH", "q_Holm", "RMSE", "dRMSE_vs_base"], rows))
    L.append("")
    L.append("## What Could Not Be Checked / Limitations")
    L.append("- No archived live in-game NBA prop quotes are available locally; all historical and F3 prices are pregame. Therefore no executable live-market ROI or EDGE claim can be made.")
    L.append("- OT games excluded (188) to keep a clean 48-minute horizon; results apply to regulation games.")
    L.append("- Hazard covariates at future buckets are held at landmark values (static approximation); margin/fouls trajectories are not simulated. Re-entry hazard is player-level only and does not include team-lineup constraints.")
    L.append("- F3 folds train on short early-December windows and PBP coverage is partial (raw summary files cover 329 box games of 466 in 2026-27 through Dec 26).")
    L.append("- Historical real-vig consensus is a sportsbook consensus, not a Kalshi quote; its ROI diagnostic is non-executable.")
    L.append("- No maker-ROI claim is made; taker-only, spread<=0.05 F3, exact ceil fee.")
    L.append("")
    L.append("## Next Branches (if no edge)")
    L.append("1. Live-quote evaluation: capture in-game Kalshi NBA prop asks around the first stoppage of Q4 and test the hazard forecast against live asks (requires live snapshots and fill simulation).")
    L.append("2. Joint lineup-state model: simulate all 10 on-court players with team-level substitution constraints and time-varying fouls/margin trajectories, plus hierarchical player-season shrinkage, and pre-register on a >=15-ET-date forward window.")
    open(OUT_MD, "w").write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")


def append_master(res):
    if not MASTER.exists():
        return
    cov = res["coverage"]
    ms = res["multiplicity"]
    lines = [
        f"- FBQ-959 (2026-12-29): Competing-risk NBA player exit hazard (foul/blowout/routine + re-entry) from PBP landmarks 2023-24..2026-27 ({cov['n_lm_rows']:,} player-landmark rows, {cov['games']:,} reg games). Verdict: {res['verdict']} (EDGE=False, DEPLOYABLE_FIX={res['deployable_fix']}); no local live in-game quotes so EDGE capped.",
        f"- FBQ-959: Formal tests={ms['n_tests']} (BH q<=0.05={ms['n_bh_le_005']} beneficial={ms['n_bh_le_005_beneficial']}, Holm<=0.05={ms['n_holm_le_005']} beneficial={ms['n_holm_le_005_beneficial']}). Predictive RMSE vs naive time-scaled hybrid and Brier/log-loss vs pregame market reported per fold/landmark/stat in JSON+MD.",
        f"- FBQ-959: Extraction validated vs box (pts exact={fmt(res['extract_audit']['pts_exact_frac'],4)}, reb exact={fmt(res['extract_audit']['reb_exact_frac'],4)}, min corr~0.999); OT excluded={res['extract_audit']['ot_excluded']}, skipped={res['extract_audit']['skipped']}.",
        f"- FBQ-959: F3 canonical FBQ-911 folds on Dec-2026 real Kalshi asks (pregame main lines, n matched to PBP={cov['f3_main_lines_games_in_pbp']:,}); historical real-vig consensus diagnostic ROI only, non-executable.",
        f"- FBQ-959: Feature-discovery candidates (foul_pressure, stint_min, pace_per_min, margin_x_q4, fouls_x_q4, hot_ratio) WF-tested and included in BH/Holm; no maker claim; no SQLite opened; read-only inputs.",
    ]
    with open(MASTER, "a") as f:
        f.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="all",
                    choices=["extract", "priors", "analyze", "all"])
    args = ap.parse_args()
    if args.stage in ("extract", "all"):
        if (args.stage == "all" and LM_PATH.exists() and TR_PATH.exists()
                and (WORK / "extract_audit.json").exists()):
            log("extraction cache present, reusing")
        else:
            extract_all()
    if args.stage in ("priors", "all"):
        build_priors()
    if args.stage in ("analyze", "all"):
        res = run_analysis()
        append_master(res)
    log("done stage=" + args.stage)


if __name__ == "__main__":
    main()
