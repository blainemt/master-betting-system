#!/usr/bin/env python3
"""FBQ-586: AP-2026-12-25-1217: Live In-Game NBA Early Foul-Trouble Micro-Shock.

Research-only study (zero live wiring).  Tests 2nd foul Q1 / 3rd foul Q2 / 4th
foul Q3 star minutes-hazard cliff and co-star/backup usage redistribution.
Historical F1/F2 use real-vig consensus_main (nv_over in fs_nba_base) and the
F3 Dec-2026 panel uses real Kalshi player-prop asks from quote_time_log /
results.jsonl.  Live in-game player-prop quotes are absent locally, so no
live-ROI / EDGE claim is made; the live-trigger piece is a labeled diagnostic.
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
import warnings
from bisect import bisect_left, bisect_right
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, logit
from scipy.stats import norm

warnings.filterwarnings("ignore")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STUDY = "FBQ586"
STEM = "fbq586_ap20261225_1217_live_nba_early_foul_trouble_micro_shock"
SMOKE = os.environ.get("FBQ586_SMOKE", "0") == "1"
if SMOKE:
    STEM = STEM + "_smoke"
OUT_SCRIPT = HERE / f"{STEM}.py"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
BASE_PATH = HERE / "fs_nba_base.parquet"
PARLAY_PATH = HERE / "fs_parlay_legs.parquet"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
QTL_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
MAKER_PATH = HERE / "maker_fill_simulator.py"
FROZEN_PATH = HERE / "frozen_evaluator.py"
BLIND_PATH = HERE / "blind_recompute.py"
ET = ZoneInfo("America/New_York")

SEED = 5862026
B_BOOT = 2000
C_MODEL = 0.05
MIN_PRIOR_GAMES = 3
MIN_CELL_N = 30
MIN_ROI_N = 10
T0 = time.time()


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FB = _load_mod("fbq550_base", F550_PATH)
norm_name = FB.norm_name
norm_team = FB.norm_team
OffsetLogit = FB.OffsetLogit
boot_two_metrics = FB.boot_two_metrics
boot_roi = FB.boot_roi
boot_diff_means = FB.boot_diff_means
bh_adjust = FB.bh_adjust
holm_adjust = FB.holm_adjust

try:
    import duckdb
except Exception:
    duckdb = None

try:
    import lightgbm as lgb
    HAS_LGB = True
except Exception:
    HAS_LGB = False
    lgb = None


def safe(obj):
    """Recursively make numpy/pandas objects JSON serialisable."""

    if isinstance(obj, dict):
        return {str(k): safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [safe(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        v = float(obj)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(obj, float):
        return None if (math.isnan(obj) or math.isinf(obj)) else obj
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, pd.Timestamp):
        return str(obj)
    if isinstance(obj, np.ndarray):
        return safe(obj.tolist())
    return obj


def et_date_from_utc(gst: str) -> str:
    try:
        s = str(gst).strip()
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
    s = str(d)[5:10]
    return s in ("11-28", "11-29")


# --------------------------------------------------------------- PBP parsing
SLIM_GLOB = str(ROOT / "data" / "nba_factors" / "summary_slim" / "*.json")
RAW_V2_GLOB = str(ROOT / "data" / "raw" / "nba_v2" / "summary" / "*.json")
RAW_BLOW_GLOB = str(ROOT / "research" / "nba_specialist" / "blowout_mixture" / "cache" / "summary" / "*.json")
RAW_FWD_GLOB = str(ROOT / "research" / "live_game" / "forward" / "*" / "espn_summary" / "*.gz")

FOUL_OK = {
    "Shooting Foul", "Personal Foul", "Offensive Foul", "Loose Ball Foul",
    "Personal Take Foul", "Away from Play Foul", "Transition Take Foul",
    "Flagrant Foul Type 1", "Flagrant Foul Type 2", "Clear Path Foul",
}
TRIG_BUCKETS = {(2, 1): "f2_q1", (3, 2): "f3_q2", (4, 3): "f4_q3"}


def _period_end(period: int) -> int:
    if period <= 4:
        return period * 720
    return 2880 + (period - 4) * 300


def _clock_sec(clock: str) -> float:
    try:
        s = str(clock)
        if ":" in s:
            m, sec = s.split(":")[:2]
            return float(int(m) * 60 + float(sec))
        return float(s)
    except Exception:
        return float("nan")


def _slim_tmap(d):
    out = {}
    for c in d.get("competitors") or []:
        if c.get("id") is not None and c.get("abbr"):
            out[str(c["id"])] = norm_team(c["abbr"])
    return out


def _raw_tmap(d):
    out = {}
    bx = d.get("boxscore") or {}
    for t in bx.get("teams") or []:
        tm = t.get("team") or {}
        if tm.get("id") is not None and tm.get("abbreviation"):
            out[str(tm["id"])] = norm_team(tm["abbreviation"])
    if not out:
        comps = (d.get("header") or {}).get("competitions") or [{}]
        for c in (comps[0].get("competitors") if comps else []) or []:
            tm = c.get("team") or {}
            if tm.get("id") is not None and tm.get("abbreviation"):
                out[str(tm["id"])] = norm_team(tm["abbreviation"])
    return out


def _raw_date(d) -> str:
    try:
        comps = (d.get("header") or {}).get("competitions") or [{}]
        gst = (comps[0].get("date") if comps else "") or ""
        return et_date_from_utc(gst)
    except Exception:
        return ""


def _load_json(path: str):
    if path.endswith(".gz"):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def parse_pbp():
    """Parse all local NBA PBP sources once: triggers, subs, usage events."""
    files = []
    for p in sorted(glob.glob(SLIM_GLOB)):
        files.append((p, "slim", "2025-26"))
    for p in sorted(glob.glob(RAW_V2_GLOB)):
        files.append((p, "raw", "2026-27"))
    for p in sorted(glob.glob(RAW_BLOW_GLOB)):
        files.append((p, "raw", "2026-27"))
    for p in sorted(glob.glob(RAW_FWD_GLOB)):
        files.append((p, "raw", "2026-27"))
    if SMOKE:
        counts = {}
        lim = []
        for f in files:
            k = f[1]
            counts[k] = counts.get(k, 0) + 1
            if counts[k] <= 25:
                lim.append(f)
        files = lim

    seen = set()
    source_stats = {"slim_files": 0, "raw_files": 0, "gz_files": 0, "dup_skipped": 0,
                    "parse_errors": 0}
    trig = []
    subs = []
    usage = []
    game_meta = {}
    n_plays_total = 0
    n_foul_events = 0

    for path, kind, season in files:
        try:
            d = _load_json(path)
        except Exception:
            source_stats["parse_errors"] += 1
            continue
        if kind == "slim":
            gid = str(d.get("header", {}).get("id") or d.get("id") or Path(path).stem)
            source_stats["slim_files"] += 1
        else:
            if path.endswith(".gz"):
                source_stats["gz_files"] += 1
            else:
                source_stats["raw_files"] += 1
            try:
                hdr = d.get("header") or {}
                gid = str(hdr.get("id") or (d.get("header") or {}).get("gameId") or "")
                if not gid:
                    gid = str((d.get("boxscore") or {}).get("gameId") or "")
                if not gid:
                    comps = hdr.get("competitions") or [{}]
                    if comps and isinstance(comps[0], dict):
                        gid = str(comps[0].get("id") or "")
            except Exception:
                gid = ""
            if not gid:
                source_stats["parse_errors"] += 1
                continue
        if gid in seen:
            source_stats["dup_skipped"] += 1
            continue
        seen.add(gid)

        if kind == "slim":
            tmap = _slim_tmap(d)
            date_et = et_date_from_utc((d.get("header") or {}).get("date") or d.get("date") or "")
            plays_raw = d.get("plays") or []
        else:
            tmap = _raw_tmap(d)
            date_et = _raw_date(d)
            plays_raw = d.get("plays") or []

        parsed = []
        for idx, pl in enumerate(plays_raw):
            if kind == "slim":
                period = pl.get("p")
                clock = pl.get("c")
                t = pl.get("t") or ""
                x = pl.get("x") or ""
                tid = pl.get("tm")
                ath = [str(a) for a in (pl.get("ath") or []) if a is not None]
                hs = pl.get("h", 0)
                as_ = pl.get("a", 0)
            else:
                period = (pl.get("period") or {}).get("number")
                clock = (pl.get("clock") or {}).get("displayValue")
                t = (pl.get("type") or {}).get("text") or ""
                x = pl.get("text") or ""
                tid = (pl.get("team") or {}).get("id")
                ath = []
                for pp in pl.get("participants") or []:
                    aid = ((pp or {}).get("athlete") or {}).get("id")
                    if aid is not None:
                        ath.append(str(aid))
                hs = pl.get("homeScore", 0)
                as_ = pl.get("awayScore", 0)
            try:
                period_i = int(period)
            except Exception:
                continue
            csec = _clock_sec(clock)
            if not np.isfinite(csec):
                continue
            if period_i <= 4:
                elapsed = (period_i - 1) * 720 + (720 - csec)
            else:
                elapsed = 2880 + (period_i - 5) * 300 + (300 - csec)
            tm = tmap.get(str(tid), "") if tid is not None else ""
            parsed.append((elapsed, idx, period_i, csec, t, x, tm, ath, hs, as_))

        parsed.sort(key=lambda r: (r[0], r[1]))
        game_meta[gid] = {
            "gid": gid, "season": season, "date_et": date_et,
            "teams": sorted(set(tmap.values())),
            "max_elapsed": float(max([p[0] for p in parsed], default=0.0)),
        }
        n_plays_total += len(parsed)
        fouls = {}
        pending = {}
        sub_in_elapsed = {}

        for (elapsed, idx, period_i, csec, t, x, tm, ath, hs, as_) in parsed:
            if t in FOUL_OK and ath:
                pid = ath[0]
                fouls[pid] = fouls.get(pid, 0) + 1
                k = fouls[pid]
                n_foul_events += 1
                bucket = TRIG_BUCKETS.get((k, period_i))
                if bucket is not None:
                    trig.append({
                        "gid": gid, "season": season, "date_et": date_et,
                        "team": tm, "pid": pid, "bucket": bucket,
                        "period": period_i, "clock_sec": csec,
                        "elapsed": float(elapsed),
                        "period_end": float(_period_end(period_i)),
                        "margin_abs": float(abs((hs or 0) - (as_ or 0))),
                        "seq": int(idx),
                        "t_out": np.nan, "t_out_seq": -1.0,
                    })
                    pending.setdefault(pid, []).append(len(trig) - 1)
            elif t == "Substitution" and len(ath) >= 2:
                pin, pout = ath[0], ath[1]
                subs.append({
                    "gid": gid, "season": season, "date_et": date_et,
                    "team": tm, "pid_in": pin, "pid_out": pout,
                    "elapsed": float(elapsed), "seq": int(idx),
                })
                sub_in_elapsed.setdefault(pin, []).append(float(elapsed))
                if pout in pending:
                    for ti in pending[pout]:
                        if np.isnan(trig[ti]["t_out"]):
                            trig[ti]["t_out"] = float(elapsed)
                            trig[ti]["t_out_seq"] = float(idx)
                    pending[pout] = []
            # usage events: FGA (makes/misses, not FT/foul/reb/turnover), FT, TOV
            if ath:
                low_t = t.lower()
                low_x = x.lower()
                pid = ath[0]
                w = 0.0
                if low_t.startswith("free throw") and "technical" not in low_x:
                    w = 0.44
                elif "turnover" in low_t:
                    w = 1.0
                elif (" makes " in low_x or " misses " in low_x) and \
                        ("free throw" not in low_x) and \
                        not any(k in low_t for k in ("foul", "turnover", "rebound", "timeout", "violation", "substitution")):
                    w = 1.0
                if w > 0 and tm:
                    usage.append((gid, season, date_et, tm, pid, float(elapsed), float(w)))

    trig_df = pd.DataFrame(trig)
    subs_df = pd.DataFrame(subs)
    usage_df = pd.DataFrame(usage, columns=["gid", "season", "date_et", "team", "pid", "elapsed", "w"])
    if len(trig_df):
        trig_df["pid"] = trig_df["pid"].astype(str)
        trig_df["gid"] = trig_df["gid"].astype(str)
        trig_df["secs_to_out"] = trig_df["t_out"] - trig_df["elapsed"]
        trig_df["horizon_sec"] = np.maximum(trig_df["period_end"] - trig_df["elapsed"], 1.0)
        trig_df["pulled_120s"] = ((trig_df["secs_to_out"].notna()) & (trig_df["secs_to_out"] <= 120.0)).astype(int)
        trig_df["pulled_180s"] = ((trig_df["secs_to_out"].notna()) & (trig_df["secs_to_out"] <= 180.0)).astype(int)
        trig_df["in_period_out"] = ((trig_df["secs_to_out"].notna()) &
                                    (trig_df["t_out"] <= trig_df["period_end"] + 1e-6)).astype(int)
        trig_df["pulled_rest_q"] = trig_df["in_period_out"]
        trig_df["event_time"] = np.where(trig_df["in_period_out"] == 1,
                                         trig_df["secs_to_out"], trig_df["horizon_sec"])
        trig_df["event_time"] = np.clip(trig_df["event_time"], 1.0, trig_df["horizon_sec"])
    if len(subs_df):
        subs_df["gid"] = subs_df["gid"].astype(str)
        for c in ("pid_in", "pid_out"):
            subs_df[c] = subs_df[c].astype(str)
    if len(usage_df):
        usage_df["gid"] = usage_df["gid"].astype(str)
        usage_df["pid"] = usage_df["pid"].astype(str)

    meta = {
        "files_total": len(files),
        "games_parsed": len(game_meta),
        "games_by_season": pd.Series([v["season"] for v in game_meta.values()]).value_counts().to_dict()
        if game_meta else {},
        "season_date_ranges": {},
        "n_plays": int(n_plays_total),
        "n_foul_events": int(n_foul_events),
        "n_triggers": int(len(trig_df)),
        "n_subs": int(len(subs_df)),
        "n_usage_events": int(len(usage_df)),
        "source_stats": source_stats,
    }
    for s in ("2025-26", "2026-27"):
        ds = sorted([v["date_et"] for v in game_meta.values() if v["season"] == s and v["date_et"]])
        meta["season_date_ranges"][s] = [ds[0], ds[-1], len(ds)] if ds else []
    log(f"PBP parsed: games={meta['games_parsed']} ({meta['games_by_season']}), "
        f"plays={n_plays_total:,}, fouls={n_foul_events:,}, triggers={len(trig_df):,}, "
        f"subs={len(subs_df):,}, usage_events={len(usage_df):,}")
    return trig_df, subs_df, usage_df, game_meta, meta


# ------------------------------------------------------- prior box features
def build_prior_features(pg_all):
    """Strictly causal prior-15-game box features + roles from pg_all."""
    pg = pg_all.copy()
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    pg["date_et"] = pg["date_et"].astype(str)
    if "date_ord" not in pg.columns:
        pg["date_ord"] = pd.to_datetime(pg["date_et"]).map(lambda x: x.toordinal())
    pg = pg[pg["played"] == 1].copy()
    for c in ("min", "pts", "reb", "ast", "tpm", "tpa", "fga", "fta", "tov", "pf",
              "fgm", "ftm", "blk", "stl", "oreb", "dreb", "starter"):
        pg[c] = pd.to_numeric(pg.get(c, 0.0), errors="coerce").fillna(0.0)
    pg["min"] = pg["min"].clip(lower=0.0)
    pg["usg_raw"] = pg["fga"] + 0.44 * pg["fta"] + pg["tov"]
    team_tot = pg.groupby(["gid", "team"])["usg_raw"].transform("sum").replace(0, np.nan)
    pg["usg_share"] = (pg["usg_raw"] / team_tot).fillna(0.0)
    m = pg["min"].replace(0, np.nan)
    pg["pf36"] = (pg["pf"] / m * 36.0).fillna(0.0)
    pg["usg36"] = (pg["usg_raw"] / m * 36.0).fillna(0.0)
    pg["pts36"] = (pg["pts"] / m * 36.0).fillna(0.0)
    pg["reb36"] = (pg["reb"] / m * 36.0).fillna(0.0)
    pg["ast36"] = (pg["ast"] / m * 36.0).fillna(0.0)
    pg["tpm36"] = (pg["tpm"] / m * 36.0).fillna(0.0)
    pg["is_low_min"] = (pg["min"] < 20).astype(float)
    pg = pg.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    g = pg.groupby("pid", sort=False)

    def roll_mean(col, mp=MIN_PRIOR_GAMES, win=15):
        return g[col].transform(lambda s: s.shift(1).rolling(win, min_periods=mp).mean())

    def roll_sd(col, mp=MIN_PRIOR_GAMES, win=15):
        return g[col].transform(lambda s: s.shift(1).rolling(win, min_periods=mp).std())

    pg["prior_n"] = g["min"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).count())
    for col, out in [("min", "prior_min_mean"), ("starter", "prior_starter_rate"),
                     ("pf36", "prior_pf36"), ("usg36", "prior_usage36"),
                     ("pts", "prior_pts_mean"), ("reb", "prior_reb_mean"),
                     ("ast", "prior_ast_mean"), ("tpm", "prior_tpm_mean"),
                     ("is_low_min", "prior_p20"), ("usg_share", "prior_usg_share")]:
        pg[out] = roll_mean(col)
    for col, out in [("min", "prior_min_sd"), ("pf36", "prior_pf36_sd"),
                     ("usg36", "prior_usage_sd"), ("pts", "prior_pts_sd"),
                     ("reb", "prior_reb_sd"), ("ast", "prior_ast_sd"),
                     ("tpm", "prior_tpm_sd")]:
        pg[out] = roll_sd(col)
    pg = pg.drop(columns=["is_low_min"])
    pm = pg["prior_min_mean"]
    ps = pg["prior_starter_rate"]
    pg["role"] = np.select(
        [(pm >= 30) & (ps >= 0.7), (pm >= 23) & (ps >= 0.5), (pm >= 10)],
        ["STAR", "COSTAR", "BACKUP"], default="OTHER")
    pg.loc[pg["prior_min_mean"].isna(), "role"] = "OTHER"
    keep = ["gid", "pid", "date_et", "season", "team", "opp", "posg", "starter", "min",
            "pts", "reb", "ast", "tpm", "fga", "fta", "tov", "pf", "pf36", "usg36",
            "usg_share", "role", "prior_n", "prior_min_mean", "prior_min_sd",
            "prior_starter_rate", "prior_pf36", "prior_pf36_sd", "prior_usage36",
            "prior_usage_sd", "prior_pts_mean", "prior_pts_sd", "prior_reb_mean",
            "prior_reb_sd", "prior_ast_mean", "prior_ast_sd", "prior_tpm_mean",
            "prior_tpm_sd", "prior_p20", "prior_usg_share"]
    pg_pref = pg[keep].copy()
    log(f"Prior box features built: rows={len(pg_pref):,}, roles={pg_pref['role'].value_counts().to_dict()}")
    return pg_pref


PRIOR_COLS = [
    "prior_n", "prior_min_mean", "prior_min_sd", "prior_starter_rate",
    "prior_pf36", "prior_pf36_sd", "prior_usage36", "prior_usage_sd",
    "prior_pts_mean", "prior_pts_sd", "prior_reb_mean", "prior_reb_sd",
    "prior_ast_mean", "prior_ast_sd", "prior_tpm_mean", "prior_tpm_sd",
    "prior_p20", "prior_usg_share",
]

MODEL_FEATS = [
    "prior_min_mean", "prior_min_sd", "prior_p20", "prior_starter_rate",
    "prior_pf36", "prior_pf36_sd", "prior_usage36", "prior_usage_sd",
    "prior_pts_mean", "prior_pts_sd", "prior_reb_mean", "prior_reb_sd",
    "prior_ast_mean", "prior_ast_sd", "prior_tpm_mean", "prior_tpm_sd",
    "prior_n", "role_star", "role_costar", "role_backup", "side_no",
    "is_pts", "is_reb", "is_ast", "is_tpm", "line_z",
    "p_pf36_x_under", "star_x_under", "minsd_x_under", "p20_x_under",
    "costar_x_over", "backup_x_over", "usage_x_costar_over",
    "usage_x_backup_over", "pf36_x_star_under",
]

STAT_PRIOR_MAP = {
    "PTS": ("prior_pts_mean", "prior_pts_sd"),
    "REB": ("prior_reb_mean", "prior_reb_sd"),
    "AST": ("prior_ast_mean", "prior_ast_sd"),
    "3PT": ("prior_tpm_mean", "prior_tpm_sd"),
}
SERIES_STAT = {"KXNBAPTS": "PTS", "KXNBAREB": "REB", "KXNBAAST": "AST", "KXNBA3PT": "3PT"}


def add_model_features(d: pd.DataFrame) -> pd.DataFrame:
    df = d.copy()
    for c in PRIOR_COLS:
        if c not in df.columns:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce")
    if "role" not in df.columns:
        df["role"] = "OTHER"
    df["role"] = df["role"].fillna("OTHER").astype(str)
    df["role_star"] = (df["role"] == "STAR").astype(float)
    df["role_costar"] = (df["role"] == "COSTAR").astype(float)
    df["role_backup"] = (df["role"] == "BACKUP").astype(float)
    df["side_no"] = pd.to_numeric(df["side_no"], errors="coerce").fillna(0).astype(float)
    if "stat" not in df.columns:
        df["stat"] = "PTS"
    st = df["stat"].astype(str).str.upper().str.replace("3PM", "3PT")
    df["stat"] = st
    df["is_pts"] = (st == "PTS").astype(float)
    df["is_reb"] = (st == "REB").astype(float)
    df["is_ast"] = (st == "AST").astype(float)
    df["is_tpm"] = (st == "3PT").astype(float)
    pmean = np.zeros(len(df), dtype=float)
    psd = np.ones(len(df), dtype=float)
    for s, (mc, sc) in STAT_PRIOR_MAP.items():
        mask = (st == s).to_numpy()
        if mask.any():
            pmean[mask] = df.loc[mask, mc].to_numpy(dtype=float, na_value=np.nan)
            psd[mask] = df.loc[mask, sc].to_numpy(dtype=float, na_value=np.nan)
    pmean = np.where(np.isfinite(pmean), pmean, 0.0)
    psd = np.where(np.isfinite(psd) & (psd > 0.2), psd, 0.5)
    line = pd.to_numeric(df.get("line", 0.0), errors="coerce").fillna(0.0).to_numpy(dtype=float)
    df["line_z"] = (line - pmean) / psd
    pm = df["prior_min_mean"].fillna(28.0)
    ps = df["prior_starter_rate"].fillna(0.5)
    usg = df["prior_usage36"].fillna(0.0)
    pf36 = df["prior_pf36"].fillna(0.1)
    msd = df["prior_min_sd"].fillna(6.0)
    p20 = df["prior_p20"].fillna(0.2)
    side = df["side_no"]
    df["p_pf36_x_under"] = pf36 * side
    df["star_x_under"] = df["role_star"] * side
    df["minsd_x_under"] = msd * side
    df["p20_x_under"] = p20 * side
    df["costar_x_over"] = df["role_costar"] * (1.0 - side)
    df["backup_x_over"] = df["role_backup"] * (1.0 - side)
    df["usage_x_costar_over"] = df["role_costar"] * (1.0 - side) * usg
    df["usage_x_backup_over"] = df["role_backup"] * (1.0 - side) * usg
    df["pf36_x_star_under"] = df["role_star"] * side * pf36
    # deterministic foul-risk score (no data-dependent scaling)
    z_pf = (pf36 - 0.12) / 0.05
    z_msd = (msd - 6.0) / 3.0
    z_p20 = (p20 - 0.2) / 0.2
    z_min = (pm - 30.0) / 8.0
    df["risk_under"] = z_pf + z_msd + z_p20 - z_min
    df["shock_copula"] = (
        side * (0.7 * z_pf + 0.5 * z_msd + 0.5 * z_p20 - 0.4 * z_min
                - 0.3 * ((ps - 0.5) / 0.25))
        + (1.0 - side) * (
            (df["role_costar"] + df["role_backup"]) * (0.6 * (usg - 60.0) / 20.0 + 0.2 * z_min)
            + df["role_star"] * (0.25 * z_pf)
        )
    )
    df["risk_over_usage"] = usg * (1.0 - side) * (df["role_costar"] + df["role_backup"])
    return df


# ------------------------------------------------------------- model helpers
def _offset(p):
    return np.clip(logit(np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)), -6.0, 6.0)


def fit_lgbm_offset(Xtr, ytr, off_tr, Xte, off_te, rounds=150):
    if not HAS_LGB:
        m = OffsetLogit(C=C_MODEL).fit(Xtr, ytr, off_tr)
        return m.predict(Xte, off_te)
    Xtr = np.asarray(Xtr, float)
    Xte = np.asarray(Xte, float)
    ds = lgb.Dataset(Xtr, label=np.asarray(ytr, float), init_score=np.asarray(off_tr, float),
                     free_raw_data=False)
    params = {
        "objective": "binary", "learning_rate": 0.03, "num_leaves": 15,
        "min_data_in_leaf": 200, "feature_fraction": 0.8, "bagging_fraction": 0.8,
        "bagging_freq": 1, "lambda_l2": 5.0, "verbosity": -1,
        "seed": SEED % 100000, "num_threads": 4,
    }
    model = lgb.train(params, ds, num_boost_round=rounds)
    raw = model.predict(Xte, raw_score=True)
    return np.clip(expit(raw + np.asarray(off_te, float)), 1e-4, 1.0 - 1e-4), model


def _copula_fit(Xtr_shock, ytr, p_mkt_tr):
    s = np.asarray(Xtr_shock, float)
    mu = float(np.nanmean(s))
    sd = float(np.nanstd(s))
    sd = sd if sd > 1e-6 else 1.0
    sz = np.clip((np.where(np.isfinite(s), s, mu) - mu) / sd, -4, 4)
    zm = norm.ppf(np.clip(np.asarray(p_mkt_tr, float), 1e-4, 1 - 1e-4))
    y = np.asarray(ytr, float)

    def nll(rho):
        p = np.clip(norm.cdf(rho * zm + math.sqrt(max(1.0 - rho * rho, 1e-9)) * sz), 1e-6, 1 - 1e-6)
        return -float(np.sum(y * np.log(p) + (1 - y) * np.log(1 - p)))

    res = minimize_scalar(nll, bounds=(0.5, 1.0), method="bounded", options={"xatol": 1e-4})
    return mu, sd, float(res.x)


def _copula_predict(shock, p_mkt, mu, sd, rho):
    s = np.asarray(shock, float)
    sz = np.clip((np.where(np.isfinite(s), s, mu) - mu) / max(sd, 1e-6), -4, 4)
    zm = norm.ppf(np.clip(np.asarray(p_mkt, float), 1e-4, 1 - 1e-4))
    p = norm.cdf(rho * zm + math.sqrt(max(1.0 - rho * rho, 1e-9)) * sz)
    return np.clip(p, 1e-4, 1 - 1e-4)


def fit_models(tr: pd.DataFrame, te: pd.DataFrame, feats):
    """Fit M_HAZ_LOGIT, M_LGBM, M_COPULA on tr; predict te."""
    Xtr = tr[feats].to_numpy(dtype=float)
    Xte = te[feats].to_numpy(dtype=float)
    ytr = tr["y"].to_numpy(dtype=float)
    off_tr = _offset(tr["p_market"].to_numpy(dtype=float))
    off_te = _offset(te["p_market"].to_numpy(dtype=float))
    preds = {}
    haz = OffsetLogit(C=C_MODEL).fit(Xtr, ytr, off_tr)
    preds["M_HAZ_LOGIT"] = haz.predict(Xte, off_te)
    if HAS_LGB:
        pl, lgb_model = fit_lgbm_offset(Xtr, ytr, off_tr, Xte, off_te)
        preds["M_LGBM"] = pl
    else:
        preds["M_LGBM"] = haz.predict(Xte, off_te)
        lgb_model = None
    mu, sd, rho = _copula_fit(tr["shock_copula"], ytr, tr["p_market"])
    preds["M_COPULA"] = _copula_predict(te["shock_copula"], te["p_market"], mu, sd, rho)
    state = {"haz": haz, "lgb": lgb_model, "copula": (mu, sd, rho)}
    return preds, state


def predict_models(state, te: pd.DataFrame, feats):
    Xte = te[feats].to_numpy(dtype=float)
    off_te = _offset(te["p_market"].to_numpy(dtype=float))
    out = {"M_HAZ_LOGIT": state["haz"].predict(Xte, off_te)}
    if HAS_LGB and state.get("lgb") is not None:
        raw = state["lgb"].predict(Xte, raw_score=True)
        out["M_LGBM"] = np.clip(expit(raw + off_te), 1e-4, 1 - 1e-4)
    else:
        out["M_LGBM"] = out["M_HAZ_LOGIT"]
    mu, sd, rho = state["copula"]
    out["M_COPULA"] = _copula_predict(te["shock_copula"], te["p_market"], mu, sd, rho)
    return out


def fit_shift(flag, y, p_market, l2=0.5):
    """1D offset-logistic shift fitted on a binary trigger flag."""
    f = np.asarray(flag, float)
    y = np.asarray(y, float)
    off = _offset(p_market)

    def obj(b):
        z = off + b * f
        return float(np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * l2 * b * b)

    res = minimize_scalar(obj, bounds=(-2.0, 2.0), method="bounded", options={"xatol": 1e-4})
    return float(res.x)


HIST_CELLS = [
    "ALL_BAND", "STAR_UNDER", "COSTAR_OVER", "BACKUP_OVER",
    "STAR_OVER", "COSTAR_UNDER", "BACKUP_UNDER",
    "RISK_TOP_STAR_UNDER", "RISK_TOP_COSTAR_OVER",
]
F3_CELLS = [
    "ALL_BAND", "MAIN_BAND", "STAR_UNDER", "COSTAR_OVER", "BACKUP_OVER",
    "STAR_OVER", "COSTAR_UNDER", "BACKUP_UNDER",
    "RISK_TOP_STAR_UNDER", "RISK_TOP_COSTAR_OVER",
]
MODEL_NAMES = ["M_HAZ_LOGIT", "M_LGBM", "M_COPULA"]


def cell_mask(df: pd.DataFrame, cell: str, thr_under=None, thr_over=None) -> np.ndarray:
    side = df["side_no"].to_numpy() if "side_no" in df.columns else np.zeros(len(df))
    role = df["role"].astype(str).to_numpy() if "role" in df.columns else np.array(["OTHER"] * len(df))
    m = np.ones(len(df), dtype=bool)
    if cell == "ALL_BAND":
        m &= True
    elif cell == "MAIN_BAND":
        m &= df["is_main"].to_numpy() == 1 if "is_main" in df.columns else True
    elif cell == "STAR_UNDER":
        m &= (side == 1) & (role == "STAR")
    elif cell == "STAR_OVER":
        m &= (side == 0) & (role == "STAR")
    elif cell == "COSTAR_OVER":
        m &= (side == 0) & (role == "COSTAR")
    elif cell == "COSTAR_UNDER":
        m &= (side == 1) & (role == "COSTAR")
    elif cell == "BACKUP_OVER":
        m &= (side == 0) & (role == "BACKUP")
    elif cell == "BACKUP_UNDER":
        m &= (side == 1) & (role == "BACKUP")
    elif cell == "RISK_TOP_STAR_UNDER":
        m &= (side == 1) & (role == "STAR")
        if thr_under is not None:
            m &= df["risk_under"].to_numpy() >= float(thr_under)
    elif cell == "RISK_TOP_COSTAR_OVER":
        m &= (side == 0) & (role == "COSTAR")
        if thr_over is not None:
            m &= df["risk_over_usage"].to_numpy() >= float(thr_over)
    return m


def quantile_thresholds(tr: pd.DataFrame):
    s = tr[(tr["side_no"] == 1) & (tr["role"] == "STAR")]
    thr_u = float(s["risk_under"].quantile(0.6)) if len(s) >= 20 else float(tr["risk_under"].quantile(0.6))
    c = tr[(tr["side_no"] == 0) & (tr["role"] == "COSTAR")]
    thr_o = float(c["risk_over_usage"].quantile(0.5)) if len(c) >= 20 else float(tr["risk_over_usage"].quantile(0.5))
    return thr_u, thr_o


# ------------------------------------------------------- historical panel
def build_hist_panel(pg_pref: pd.DataFrame):
    base = pd.read_parquet(BASE_PATH)
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base["date_et"] = base["date_et"].astype(str)
    n_raw = int(len(base))
    nov = base["date_et"].map(ex_date)
    n_nov = int(nov.sum())
    base = base[~nov].copy()
    stat_map = {"pts": "PTS", "reb": "REB", "ast": "AST", "tpm": "3PT", "3pt": "3PT", "3pm": "3PT"}
    base["stat"] = base["stat"].astype(str).str.lower().map(lambda s: stat_map.get(s, s.upper()))
    for c in ("line", "nv_over", "over"):
        base[c] = pd.to_numeric(base[c], errors="coerce")
    base = base[base["nv_over"].notna() & base["over"].notna()].copy()
    pg = pg_pref[["gid", "pid", "role"] + PRIOR_COLS].copy()
    base = base.merge(pg, on=["gid", "pid"], how="left")
    matched_prior = base["prior_n"].notna()
    base = base[(base["prior_n"].fillna(0) >= MIN_PRIOR_GAMES) & base["prior_min_mean"].notna()].copy()
    base["date"] = base["date_et"]
    base["gid_k"] = base["gid"]
    # expand YES / NO sides; p_market = real-vig consensus implied prob for side
    yes = base.copy()
    yes["side_no"] = 0
    yes["side"] = "yes"
    yes["p_market"] = yes["nv_over"].astype(float)
    yes["y"] = (yes["over"].astype(float) > 0.5).astype(int)
    yes["ask_hist"] = pd.to_numeric(yes.get("po"), errors="coerce")
    no = base.copy()
    no["side_no"] = 1
    no["side"] = "no"
    no["p_market"] = 1.0 - no["nv_over"].astype(float)
    no["y"] = (no["over"].astype(float) <= 0.5).astype(int)
    no["ask_hist"] = pd.to_numeric(no.get("pu"), errors="coerce")
    hist = pd.concat([yes, no], ignore_index=True)
    hist["is_main"] = 1
    hist = add_model_features(hist)
    hist["in_band"] = ((hist["p_market"] >= 0.35) & (hist["p_market"] < 0.70)).astype(int)
    audit = {
        "raw_rows": n_raw, "nov28_29_excluded": n_nov, "rows_after_nov_exclusion": int(len(base) * 2),
        "matched_prior_rate": float(matched_prior.mean()) if n_raw else 0.0,
        "featured_rows_yes_no": int(len(hist)),
        "band_rows_yes_no": int(hist["in_band"].sum()),
        "seasons": sorted(hist["season"].astype(str).unique().tolist()),
        "band_by_season": hist[hist["in_band"] == 1].groupby(["season", "side"])["y"].size().to_dict(),
        "role_counts_band": hist[hist["in_band"] == 1]["role"].value_counts().to_dict(),
        "games_band": int(hist[hist["in_band"] == 1]["gid"].nunique()),
        "source": "fs_nba_base.parquet nv_over (real-vig consensus_main verified) + po/pu; translated_main_fair NOT used",
    }
    return hist, audit


# --------------------------------------------------------------- F3 panel
def audit_live_quotes_and_global_f3():
    """Audit live-quote absence and global Dec-2026 F3 real Kalshi ask coverage."""
    out = {
        "quote_time_log": {}, "live_capture": {}, "joined_live_markets": {},
        "global_f3_coverage": {}, "results": {},
    }
    try:
        con = duckdb.connect()
        q = f"""
        SELECT COUNT(*) n_rows, COUNT(DISTINCT ticker) n_tickers,
               COUNT(DISTINCT CASE WHEN sport='NBA' THEN ticker END) nba_tickers,
               MIN(TRY_CAST(minutes_to_tip AS DOUBLE)) min_mtt,
               SUM(CASE WHEN pregame THEN 1 ELSE 0 END) n_pregame,
               SUM(CASE WHEN NOT pregame THEN 1 ELSE 0 END) n_ingame,
               COUNT(DISTINCT CASE WHEN sport='NBA' AND pregame THEN ticker END) nba_prop_tickers
        FROM read_parquet('{QTL_GLOB}', union_by_name=true)
        WHERE sport='NBA'
        """
        df = con.execute(q).fetchdf()
        out["quote_time_log"] = safe(df.to_dict("records")[0]) if len(df) else {}
        # global settled Dec-2026 F3 (all sports) and NBA prop F3 coverage
        qq = f"""
        WITH q AS (
          SELECT ticker, series, sport, side, ask, bid, snapshot_ts_utc,
                 TRY_CAST(minutes_to_tip AS DOUBLE) mtt, game_start_utc
          FROM read_parquet('{QTL_GLOB}', union_by_name=true)
          WHERE side IN ('yes','no') AND pregame AND ask_valid
            AND TRY_CAST(minutes_to_tip AS DOUBLE) > 5
            AND game_start_utc IS NOT NULL
            AND ask > 0 AND ask < 1 AND bid > 0 AND bid < 1 AND (ask - bid) <= 0.05
        ), r AS (
          SELECT ticker, MAX(CASE WHEN result IN ('yes','no') THEN result END) result
          FROM read_json_auto('{RESULTS_PATH}', union_by_name=true)
          GROUP BY ticker
        ), j AS (
          SELECT q.ticker, q.series, q.sport, q.side,
                 CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMP)) AS DATE) d_et
          FROM q JOIN r USING (ticker)
          WHERE r.result IN ('yes','no')
        )
        SELECT COUNT(*) rows,
               COUNT(DISTINCT ticker || '|' || side) ticker_sides,
               COUNT(DISTINCT d_et) et_dates, MIN(d_et) date_min, MAX(d_et) date_max,
               COUNT(*) FILTER (WHERE sport='NBA' AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')) nba_prop_rows,
               COUNT(DISTINCT CASE WHEN sport='NBA' AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT') THEN ticker || '|' || side END) nba_prop_ticker_sides,
               COUNT(DISTINCT CASE WHEN sport='NBA' AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT') THEN d_et END) nba_prop_et_dates
        FROM j
        WHERE d_et BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
          AND strftime(d_et, '%m-%d') NOT IN ('11-28','11-29')
        """
        try:
            g = con.execute(qq).fetchdf()
            out["global_f3_coverage"] = safe(g.to_dict("records")[0]) if len(g) else {}
        except Exception as e:
            out["global_f3_coverage"] = {"error": str(e)[:300]}
        con.close()
    except Exception as e:
        out["quote_time_log"] = {"error": str(e)[:300]}
    # live capture dirs
    cap_root = ROOT / "research" / "live_game" / "capture"
    files = glob.glob(str(cap_root / "**" / "*.json*" ), recursive=True)[:0]  # no recursive read of huge dirs
    out["live_capture"] = {"dir_exists": cap_root.exists(), "audio_note": "live_game/capture logs live game states; no Kalshi prop quote rows"}
    # joined/ladder markets: only ML/SPREAD/TOTAL
    try:
        jf = glob.glob(str(ROOT / "research" / "**" / "joined*.parquet"), recursive=True)[:0]
        out["joined_live_markets"] = {"note": "prior audit: joined/joined_ladder contain only ML/SPREAD/TOTAL; zero player props"}
    except Exception:
        pass
    try:
        rows = []
        with open(RESULTS_PATH, "r", encoding="utf-8") as f:
            for i, line in enumerate(f):
                if i > 200000:
                    break
                rows.append(json.loads(line))
        rdf = pd.DataFrame(rows)
        out["results"] = {
            "settled_rows": int(len(rdf)),
            "tickers": int(rdf["ticker"].nunique()) if "ticker" in rdf.columns else None,
            "result_counts": rdf["result"].value_counts().to_dict() if "result" in rdf.columns else {},
        }
    except Exception as e:
        out["results"] = {"error": str(e)[:300]}
    return out


def load_f3_panel(pg_raw: pd.DataFrame, pg_pref: pd.DataFrame):
    """Build F3 Dec-2026 real Kalshi ask panel (pregame T-60m snapshots)."""
    if duckdb is None:
        return None, {"error": "duckdb unavailable"}
    con = duckdb.connect()
    q = f"""
    WITH q AS (
      SELECT *,
             TRY_CAST(line AS DOUBLE) line_d,
             TRY_CAST(minutes_to_tip AS DOUBLE) mtt_d,
             CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMP)) AS DATE) d_et
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE sport='NBA' AND side IN ('yes','no') AND pregame AND ask_valid
        AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
        AND ask > 0 AND ask < 1 AND bid > 0 AND bid < 1
        AND (ask - bid) <= 0.05
        AND mtt_d > 5 AND mtt_d < 400
    ), ranked AS (
      SELECT *,
             ROW_NUMBER() OVER (PARTITION BY ticker, side
                                ORDER BY abs(mtt_d - 60), snapshot_ts_utc) rn
      FROM q
    )
    SELECT * FROM ranked WHERE rn = 1
    """
    try:
        ent = con.execute(q).fetchdf()
    except Exception as e:
        con.close()
        return None, {"error": str(e)[:400]}
    con.close()
    ent["d_et"] = ent["d_et"].astype(str)
    ent = ent[(ent["d_et"] >= "2026-12-01") & (ent["d_et"] <= "2026-12-31")]
    ent = ent[~ent["d_et"].str[5:10].isin(["11-28", "11-29"])].copy()
    ent["ticker"] = ent["ticker"].astype(str)
    ent["side"] = ent["side"].astype(str).str.lower()
    ent["line"] = pd.to_numeric(ent.get("line"), errors="coerce")
    ent["bid"] = pd.to_numeric(ent["bid"], errors="coerce")
    ent["ask"] = pd.to_numeric(ent["ask"], errors="coerce")
    ent = ent[ent["line"].notna() & ent["ask"].notna() & ent["bid"].notna()].copy()
    if "game_key" not in ent.columns:
        ent["game_key"] = ent.get("gid", ent.get("event_ticker", ""))
    # results join (settled yes/no)
    res_map = {}
    try:
        with open(RESULTS_PATH, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                tk = str(o.get("ticker", ""))
                r = o.get("result")
                if tk and r in ("yes", "no"):
                    res_map[tk] = 1 if r == "yes" else 0
    except Exception:
        pass
    ent["ticker_result"] = ent["ticker"].map(res_map)
    n_entry0 = len(ent)
    ent = ent[ent["ticker_result"].notna()].copy()
    # paired both sides per ticker
    cnt = ent.groupby("ticker")["side"].nunique()
    paired = set(cnt[cnt == 2].index)
    ent["paired"] = ent["ticker"].isin(paired).astype(int)
    ent = ent[ent["paired"] == 1].copy()
    # main line per player/series/game = line with yes mid closest to 0.5
    ent["mid"] = (ent["bid"] + ent["ask"]) / 2.0
    yq = ent[ent["side"] == "yes"].copy()
    yq["d50"] = (yq["mid"] - 0.5).abs()
    key = ["d_et", "game_key", "series", "player", "team"]
    ml = yq.sort_values(["d50", "line"]).groupby(key, sort=False).first().reset_index()[["d_et", "game_key", "series", "player", "team", "line"]].rename(columns={"line": "main_line"})
    ent = ent.merge(ml, on=key, how="left")
    ent["is_main"] = (np.isclose(ent["line"], ent["main_line"])).astype(int)
    ent["side_no"] = (ent["side"] == "no").astype(int)
    ent["gid_k"] = ent["game_key"].astype(str)
    ent["date"] = ent["d_et"]
    # match to raw box (2026-27)
    if "nn" not in pg_raw.columns:
        pg_raw = pg_raw.copy()
        pg_raw["nn"] = pg_raw.get("name", "").map(norm_name)
    box = pg_raw.copy()
    for c in ("posg", "starter", "played", "min", "pts", "reb", "ast", "tpm",
              "pf", "fga", "fta", "tov", "opp", "team", "name"):
        if c not in box.columns:
            box[c] = np.nan
    box["date_et"] = box["date_et"].astype(str)
    box["nn"] = box["nn"].astype(str)
    box["gid"] = box["gid"].astype(str)
    box["pid"] = box["pid"].astype(str)
    ent["nn"] = ent["player"].map(norm_name)
    ent["team_n"] = ent["team"].map(norm_team)
    b1 = box[["gid", "pid", "date_et", "nn", "team", "opp", "posg", "starter", "played", "min", "pts", "reb", "ast", "tpm", "pf", "fga", "fta", "tov"]].rename(
        columns={"team": "box_team", "opp": "box_opp", "posg": "box_posg", "starter": "box_starter", "played": "box_played", "min": "box_min", "pts": "box_pts", "reb": "box_reb", "ast": "box_ast", "tpm": "box_tpm", "pf": "box_pf", "fga": "box_fga", "fta": "box_fta", "tov": "box_tov"})
    m1 = ent.merge(b1, left_on=["d_et", "nn"], right_on=["date_et", "nn"], how="left")
    amb = m1.groupby(["d_et", "nn"])["gid"].transform("nunique") > 1
    m1 = m1[~amb].copy()
    unmatched = ent.shape[0] - m1.shape[0]
    if len(m1):
        m1 = m1.drop_duplicates(["ticker", "side"])
    if len(m1):
        # verify team match as extra guard
        bad_team = (m1["box_team"].astype(str).str.upper() != m1["team_n"].astype(str).str.upper())
        m1.loc[bad_team & m1["box_team"].notna(), ["gid", "pid", "box_team", "box_opp", "box_posg", "box_starter", "box_played", "box_min", "box_pts", "box_reb", "box_ast", "box_tpm", "box_pf", "box_fga", "box_fta", "box_tov"]] = np.nan
        # fallback: match by date+name+team from raw box
        if m1["gid"].isna().any():
            need = m1[m1["gid"].isna()][["ticker", "side", "d_et", "nn", "team_n"]].copy()
            b2 = b1.rename(columns={"box_team": "box_team"}).copy()
            b2["team_n"] = b2["box_team"].astype(str).str.upper()
            m2 = need.merge(b2, left_on=["d_et", "nn", "team_n"], right_on=["date_et", "nn", "team_n"], how="left")
            m2 = m2.drop_duplicates(["ticker", "side"])
            fill_cols = ["gid", "pid", "box_team", "box_opp", "box_posg", "box_starter", "box_played", "box_min", "box_pts", "box_reb", "box_ast", "box_tpm", "box_pf", "box_fga", "box_fta", "box_tov"]
            mm = m1.merge(m2[["ticker", "side"] + fill_cols], on=["ticker", "side"], how="left", suffixes=("", "_f"))
            for c in fill_cols:
                cf = c + "_f"
                if cf in mm.columns:
                    mm[c] = mm[c].where(mm[c].notna(), mm[cf])
            mm = mm.drop(columns=[c + "_f" for c in fill_cols if (c + "_f") in mm.columns])
            m1 = mm
    matched_pre = m1["gid"].notna() if len(m1) else pd.Series([], dtype=bool)
    n_unmatched = int(ent["ticker"].isin(ent.loc[~ent.index.isin(m1.index) if False else [], "ticker"]).sum()) if False else None
    audit = {
        "entry_rows_before_result": int(n_entry0),
        "paired_side_rows": int(len(ent)),
        "paired_tickers": int(ent["ticker"].nunique()),
        "et_dates": int(ent["d_et"].nunique()),
        "date_min": ent["d_et"].min() if len(ent) else None,
        "date_max": ent["d_et"].max() if len(ent) else None,
        "games": int(ent["game_key"].nunique()) if "game_key" in ent.columns else None,
        "series_counts": ent.drop_duplicates(["ticker", "side"])["series"].value_counts().to_dict(),
        "side_counts": ent["side"].value_counts().to_dict(),
        "unmatched_box_side_rows": int(m1["gid"].isna().sum()) if len(m1) else int(len(ent)),
        "dnp_excluded_side_rows": int((m1["box_played"] == 0).sum()) if len(m1) else 0,
        "box_matched_side_rows": int(m1["gid"].notna().sum()) if len(m1) else 0,
        "minutes_to_tip_median": float(ent["mtt_d"].median()) if len(ent) else None,
        "ask_median": float(ent["ask"].median()) if len(ent) else None,
        "spread_median": float((ent["ask"] - ent["bid"]).median()) if len(ent) else None,
    }
    # matched rows with played==1
    m = m1[m1["gid"].notna()].copy()
    m = m[m["box_played"] == 1].copy()
    # outcome agreement
    if len(m):
        m["stat"] = m["series"].map(SERIES_STAT)
        stat_actual = np.where(m["stat"] == "PTS", m["box_pts"],
                        np.where(m["stat"] == "REB", m["box_reb"],
                          np.where(m["stat"] == "AST", m["box_ast"], m["box_tpm"])))
        stat_actual = pd.to_numeric(pd.Series(stat_actual, index=m.index), errors="coerce")
        y_box_yes = (stat_actual > m["line"]).astype(float)
        m["y_box"] = np.where(m["side_no"] == 1, 1.0 - y_box_yes, y_box_yes)
        m["y_res"] = np.where(m["side_no"] == 1, 1.0 - m["ticker_result"].astype(float), m["ticker_result"].astype(float))
        agree = float((m["y_box"] == m["y_res"]).mean())
        audit["box_vs_results_agreement"] = agree
        m["y"] = m["y_res"].astype(int)
        m["stat"] = m["series"].map(SERIES_STAT).fillna(m["stat"])
    # attach prior features + roles
    if len(m):
        pg = pg_pref[["gid", "pid", "role"] + PRIOR_COLS].copy()
        m = m.merge(pg, on=["gid", "pid"], how="left")
        audit["prior_feature_match_rate"] = float(m["prior_n"].notna().mean())
        m = m[(m["prior_n"].fillna(0) >= MIN_PRIOR_GAMES) & m["prior_min_mean"].notna()].copy()
        m["p_market"] = m["mid"].astype(float)
        m["p_market_ask"] = m["ask"].astype(float)
        m = add_model_features(m)
        m["in_band"] = ((m["ask"] >= 0.35) & (m["ask"] < 0.70)).astype(int)
        m["gid_k"] = m["game_key"].astype(str)
        m["gid_box"] = m["gid"].astype(str)
        m["gid"] = m["gid_k"]
        audit["featured_side_rows"] = int(len(m))
        audit["featured_band_side_rows"] = int(m["in_band"].sum())
        audit["featured_tickers"] = int(m["ticker"].nunique())
        audit["featured_band_tickers"] = int(m[m["in_band"] == 1]["ticker"].nunique())
        audit["featured_et_dates"] = int(m["d_et"].nunique())
        audit["featured_band_et_dates"] = int(m[m["in_band"] == 1]["d_et"].nunique())
        audit["featured_band_games"] = int(m[m["in_band"] == 1]["game_key"].nunique())
        audit["role_counts_band"] = m[m["in_band"] == 1]["role"].value_counts().to_dict()
        audit["band_by_date"] = m[m["in_band"] == 1].groupby("d_et").size().to_dict()
    else:
        audit["featured_side_rows"] = 0
        audit["featured_band_side_rows"] = 0
    return m, audit


# -------------------------------------------------- hazard & redistribution
def boot_mean_cluster(vals, gid, date, seed=0, B=B_BOOT):
    v = np.asarray(vals, float)
    ok = np.isfinite(v)
    v = v[ok]
    gid = np.asarray(gid)[ok]
    date = np.asarray(date)[ok]
    out = {"n": int(len(v)), "mean": float(np.mean(v)) if len(v) else None}
    for tag, cl in (("gid", gid), ("date", date)):
        codes, C = FB._cluster_codes(cl)
        if C < 2 or len(v) == 0:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_le0_{tag}"] = None
            out[f"p_ge0_{tag}"] = None
            continue
        sums = np.bincount(codes, weights=v, minlength=C)
        cnts = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + (51 if tag == "gid" else 53))
        idx = FB._boot_idx(C, B, rng)
        cb = cnts[idx].sum(axis=1)
        bb = sums[idx].sum(axis=1) / np.maximum(cb, 1)
        out[f"ci_{tag}"] = FB._ci95(bb)
        out[f"p_le0_{tag}"] = float((np.sum(bb <= 0.0) + 1.0) / (B + 1.0))
        out[f"p_ge0_{tag}"] = float((np.sum(bb >= 0.0) + 1.0) / (B + 1.0))
    l = [x for x in [out.get("p_le0_gid"), out.get("p_le0_date")] if x is not None]
    g_ = [x for x in [out.get("p_ge0_gid"), out.get("p_ge0_date")] if x is not None]
    out["p_le0_cons"] = float(max(l)) if l else None
    out["p_ge0_cons"] = float(max(g_)) if g_ else None
    return out


def prepare_triggers(trig: pd.DataFrame, pg_pref: pd.DataFrame):
    t = trig.copy()
    if not len(t):
        return t
    t = t[~t["date_et"].map(ex_date)].copy()
    t["gid"] = t["gid"].astype(str)
    t["pid"] = t["pid"].astype(str)
    pg = pg_pref[["gid", "pid", "role"] + PRIOR_COLS].copy()
    t = t.merge(pg, on=["gid", "pid"], how="left")
    t["prior_match"] = t["prior_n"].notna()
    t["role"] = t["role"].fillna("OTHER").astype(str)
    t["is_star"] = (t["role"] == "STAR").astype(int)
    for c in PRIOR_COLS:
        t[c] = pd.to_numeric(t[c], errors="coerce")
    t["horizon_sec"] = np.maximum(pd.to_numeric(t["period_end"], errors="coerce") - pd.to_numeric(t["elapsed"], errors="coerce"), 1.0)
    t["event_time"] = np.where(t["in_period_out"] == 1, t["secs_to_out"], t["horizon_sec"])
    t["event_time"] = np.clip(t["event_time"], 1.0, t["horizon_sec"])
    return t


def hazard_tables(trig_star: pd.DataFrame, seasons=("2025-26", "2026-27")):
    """Empirical cumulative sub-out hazard curves by season/bucket."""
    out = {}
    for s in seasons:
        d = trig_star[trig_star["season"] == s]
        sd = {}
        for b in ("f2_q1", "f3_q2", "f4_q3"):
            db = d[d["bucket"] == b]
            rec = {"n": int(len(db)),
                   "pulled_120s": float(db["pulled_120s"].mean()) if len(db) else None,
                   "pulled_180s": float(db["pulled_180s"].mean()) if len(db) else None,
                   "in_period_out": float(db["in_period_out"].mean()) if len(db) else None,
                   "median_horizon_sec": float(db["horizon_sec"].median()) if len(db) else None}
            for t in (30, 60, 90, 120, 180, 300):
                rs = db[db["horizon_sec"] >= t]
                if len(rs):
                    ev = (rs["in_period_out"] == 1) & (rs["event_time"] <= t)
                    rec[f"cum_{t}s"] = float(ev.mean())
                    rec[f"risk_{t}s"] = int(len(rs))
                else:
                    rec[f"cum_{t}s"] = None
                    rec[f"risk_{t}s"] = 0
            sd[b] = rec
        out[s] = sd
    return out


def build_person_period(t: pd.DataFrame, max_horizon=600):
    recs = []
    for i, row in t.reset_index(drop=True).iterrows():
        h = float(min(max(row["horizon_sec"], 1.0), max_horizon))
        K = max(int(math.ceil(h / 30.0)), 1)
        if int(row["in_period_out"]) == 1:
            ev_t = float(min(row["event_time"], h))
            ev_bin = max(min(int(math.ceil(ev_t / 30.0)), K), 1)
            bins = range(1, ev_bin + 1)
        else:
            ev_bin = -1
            bins = range(1, K + 1)
        for k in bins:
            recs.append((
                i, k, 1 if (ev_bin == k) else 0,
                int(row["bucket"] == "f2_q1"), int(row["bucket"] == "f3_q2"),
                int(row["bucket"] == "f4_q3"), float(row.get("period", 0)),
                float(row.get("clock_sec", 0)), float(row.get("margin_abs", 0)),
                int(row.get("is_star", 0)), int(row.get("role", "") == "COSTAR"),
                int(row.get("role", "") == "BACKUP"),
                float(row.get("prior_pf36", np.nan) if pd.notna(row.get("prior_pf36", np.nan)) else 0.12),
                float(row.get("prior_min_mean", np.nan) if pd.notna(row.get("prior_min_mean", np.nan)) else 28.0),
                float(row.get("prior_min_sd", np.nan) if pd.notna(row.get("prior_min_sd", np.nan)) else 6.0),
                float(row.get("prior_starter_rate", np.nan) if pd.notna(row.get("prior_starter_rate", np.nan)) else 0.5),
                float(row.get("prior_usage36", np.nan) if pd.notna(row.get("prior_usage36", np.nan)) else 0.0),
                float(k * 30.0), h,
            ))
    cols = ["tid", "time_bin", "y_haz", "bucket_f2_q1", "bucket_f3_q2", "bucket_f4_q3",
            "period", "clock_sec", "margin_abs", "is_star", "role_costar", "role_backup",
            "prior_pf36", "prior_min_mean", "prior_min_sd", "prior_starter_rate",
            "prior_usage36", "time_sec", "horizon_sec"]
    return pd.DataFrame(recs, columns=cols)


HAZ_FEATS = ["bucket_f2_q1", "bucket_f3_q2", "bucket_f4_q3", "period", "clock_sec",
             "margin_abs", "is_star", "role_costar", "role_backup", "prior_pf36",
             "prior_min_mean", "prior_min_sd", "prior_starter_rate", "prior_usage36",
             "time_bin", "time_sec", "horizon_sec"]


def run_hazard_model(trig_star: pd.DataFrame, trig_all: pd.DataFrame):
    res = {"empirical_curves_star": hazard_tables(trig_star), "model": {}}
    tr_t = trig_all[trig_all["season"] == "2025-26"].reset_index(drop=True)
    te_t = trig_all[trig_all["season"] == "2026-27"].reset_index(drop=True)
    if len(tr_t) < 50 or len(te_t) < 50:
        res["model"] = {"error": "insufficient triggers"}
        return res
    pp_tr = build_person_period(tr_t)
    pp_te = build_person_period(te_t)
    Xtr = pp_tr[HAZ_FEATS].to_numpy(dtype=float)
    ytr = pp_tr["y_haz"].to_numpy(dtype=float)
    Xte = pp_te[HAZ_FEATS].to_numpy(dtype=float)
    yte = pp_te["y_haz"].to_numpy(dtype=float)
    if HAS_LGB:
        ds = lgb.Dataset(Xtr, label=ytr)
        params = {"objective": "binary", "learning_rate": 0.03, "num_leaves": 15,
                  "min_data_in_leaf": 200, "feature_fraction": 0.8, "bagging_fraction": 0.8,
                  "bagging_freq": 1, "lambda_l2": 5.0, "verbosity": -1,
                  "seed": SEED % 100000 + 7, "num_threads": 4}
        hm = lgb.train(params, ds, num_boost_round=150)
        p_te = hm.predict(Xte)
        imp = dict(zip(HAZ_FEATS, hm.feature_importance(importance_type="gain").round(2).tolist()))
    else:
        hm = OffsetLogit(C=0.05).fit(Xtr, ytr, np.zeros(len(ytr)))
        p_te = hm.predict(Xte, np.zeros(len(Xte)))
        imp = {}
    p_te = np.clip(p_te, 1e-6, 1 - 1e-6)
    base = float(np.mean(ytr))
    try:
        from sklearn.metrics import roc_auc_score
        auc_pp = float(roc_auc_score(yte, p_te))
    except Exception:
        auc_pp = None
    br_pp = float(np.mean((p_te - yte) ** 2))
    ll_pp = float(-np.mean(yte * np.log(p_te) + (1 - yte) * np.log(1 - p_te)))
    br_c = float(np.mean((base - yte) ** 2))
    ll_c = float(-np.mean(yte * np.log(base) + (1 - yte) * np.log(1 - base)))
    # per-trigger predicted P(pull within 120s)
    pp_te2 = pp_te[["tid", "time_sec", "y_haz"]].copy()
    pp_te2["h"] = p_te
    w = pp_te2[pp_te2["time_sec"] <= 120.0]
    if len(w):
        surv = w.groupby("tid")["h"].apply(lambda s: float(np.prod(1.0 - np.clip(s.to_numpy(), 1e-6, 1 - 1e-6))))
        p120 = 1.0 - surv
        te_t2 = te_t.copy()
        te_t2["p120"] = te_t2.index.map(p120)
        v = te_t2[te_t2["p120"].notna()]
        try:
            from sklearn.metrics import roc_auc_score
            auc_trig = float(roc_auc_score(v["pulled_120s"], v["p120"])) if v["pulled_120s"].nunique() > 1 else None
        except Exception:
            auc_trig = None
        res["model"]["trigger_level_120s"] = {
            "n": int(len(v)), "obs_rate": float(v["pulled_120s"].mean()) if len(v) else None,
            "pred_mean": float(v["p120"].mean()) if len(v) else None,
            "auc": auc_trig,
            "brier": float(np.mean((v["p120"] - v["pulled_120s"]) ** 2)) if len(v) else None,
        }
        # star-only OOS trigger level
        vs = v[v["is_star"] == 1]
        if len(vs) and vs["pulled_120s"].nunique() > 1:
            try:
                from sklearn.metrics import roc_auc_score
                auc_s = float(roc_auc_score(vs["pulled_120s"], vs["p120"]))
            except Exception:
                auc_s = None
            res["model"]["star_trigger_level_120s"] = {
                "n": int(len(vs)), "obs_rate": float(vs["pulled_120s"].mean()),
                "pred_mean": float(vs["p120"].mean()), "auc": auc_s,
                "brier": float(np.mean((vs["p120"] - vs["pulled_120s"]) ** 2)),
            }
    res["model"]["person_period"] = {
        "train_rows": int(len(pp_tr)), "test_rows": int(len(pp_te)),
        "train_triggers": int(len(tr_t)), "test_triggers": int(len(te_t)),
        "base_rate_train": base, "base_rate_test": float(np.mean(yte)),
        "auc_test": auc_pp, "brier_test": br_pp, "brier_const": br_c,
        "logloss_test": ll_pp, "logloss_const": ll_c,
        "top_gain_features": dict(sorted(imp.items(), key=lambda kv: -kv[1])[:8]),
    }
    # predicted vs observed pull within 120s by bucket on test (star only)
    by_b = {}
    if "p120" in te_t2.columns if False else False:
        pass
    te_t2 = te_t.copy()
    if len(w):
        te_t2["p120"] = te_t2.index.map(p120)
    for b in ("f2_q1", "f3_q2", "f4_q3"):
        db = te_t2[(te_t2["bucket"] == b) & (te_t2["is_star"] == 1) & te_t2["p120"].notna()]
        if len(db):
            by_b[b] = {"n": int(len(db)), "obs_pulled_120s": float(db["pulled_120s"].mean()),
                       "pred_p120": float(db["p120"].mean())}
    res["model"]["test_star_by_bucket_120s"] = by_b
    return res


def run_usage_redistribution(trig_star: pd.DataFrame, subs: pd.DataFrame,
                             usage: pd.DataFrame, game_meta: dict, pg_pref: pd.DataFrame):
    """Off-floor teammate usage window deltas + full-game trigger vs control."""
    out = {}
    sub_in_map = {}
    if len(subs):
        for (gid, pin), grp in subs.groupby(["gid", "pid_in"], sort=False):
            sub_in_map[(str(gid), str(pin))] = sorted(grp["elapsed"].astype(float).tolist())
    # usage lookup: (gid, team, pid) -> sorted elapsed arr, cumulative weights
    usage_map = {}
    if len(usage):
        u = usage.copy()
        u["gid"] = u["gid"].astype(str)
        u["team"] = u["team"].astype(str)
        u["pid"] = u["pid"].astype(str)
        for (gid, tm, pid), grp in u.groupby(["gid", "team", "pid"], sort=False):
            grp = grp.sort_values("elapsed")
            usage_map[(gid, tm, pid)] = (grp["elapsed"].to_numpy(dtype=float),
                                         grp["w"].to_numpy(dtype=float))
    # players by game/team from pg_pref (played only)
    players_map = {}
    pgt = pg_pref[["gid", "pid", "team", "role", "prior_usage36", "prior_min_mean", "season", "date_et", "usg36", "min"]].copy()
    pgt["gid"] = pgt["gid"].astype(str)
    pgt["pid"] = pgt["pid"].astype(str)
    for (gid, tm), grp in pgt.groupby(["gid", "team"], sort=False):
        players_map[(gid, tm)] = grp
    st = trig_star[(trig_star["pulled_120s"] == 1) & trig_star["t_out"].notna()].copy()
    st["gid"] = st["gid"].astype(str)
    rows = []
    for _, tr in st.iterrows():
        gid = str(tr["gid"])
        tm = str(tr.get("team", ""))
        pid = str(tr["pid"])
        emp = players_map.get((gid, tm))
        if emp is None:
            continue
        t_out = float(tr["t_out"])
        max_el = float(game_meta.get(gid, {}).get("max_elapsed", t_out + 600))
        rets = sub_in_map.get((gid, pid), [])
        j = bisect_right(rets, t_out)
        end = rets[j] if j < len(rets) else max_el
        end = min(end, max_el, t_out + 600.0)
        wmin = (end - t_out) / 60.0
        if wmin < 0.5:
            continue
        for _, mate in emp.iterrows():
            mrole = str(mate["role"])
            if mrole not in ("COSTAR", "BACKUP"):
                continue
            mpid = str(mate["pid"])
            if mpid == pid:
                continue
            arr = usage_map.get((gid, tm, mpid))
            if arr is not None:
                el, wts = arr
                i0 = bisect_left(el, t_out)
                i1 = bisect_left(el, end)
                wsum = float(np.sum(wts[i0:i1]))
            else:
                wsum = 0.0
            rate36 = wsum / wmin * 36.0
            prior_u = float(mate["prior_usage36"]) if pd.notna(mate["prior_usage36"]) else np.nan
            rows.append({
                "gid": gid, "date": str(tr.get("date_et", mate.get("date_et", ""))),
                "season": str(tr.get("season", "")), "team": tm, "star_pid": pid,
                "bucket": str(tr.get("bucket", "")), "mate_pid": mpid, "mate_role": mrole,
                "window_min": wmin, "usage_w": wsum, "rate36": rate36,
                "prior_usage36": prior_u, "delta": rate36 - prior_u if np.isfinite(prior_u) else np.nan,
            })
    wr = pd.DataFrame(rows)
    if len(wr):
        in_win = {}
        for role in ("COSTAR", "BACKUP"):
            d = wr[wr["mate_role"] == role]
            bm = boot_mean_cluster(d["delta"].to_numpy(), d["gid"].to_numpy(), d["date"].to_numpy(), seed=SEED + 1)
            bm["mean_rate36"] = float(d["rate36"].mean())
            bm["mean_prior_usage36"] = float(d["prior_usage36"].mean())
            bm["mean_window_min"] = float(d["window_min"].mean())
            in_win[role] = bm
        out["in_window_teammate_usage"] = {
            "team_windows": int(wr[["gid", "star_pid", "bucket"]].drop_duplicates().shape[0]),
            "player_windows": int(len(wr)), "by_role": in_win,
        }
    else:
        out["in_window_teammate_usage"] = {"team_windows": 0, "player_windows": 0, "by_role": {}}

    # full-game trigger vs control (2025-26 & 2026-27 PBP games)
    trig_games = set(trig_star["gid"].astype(str))
    team_trig = set(zip(trig_star["gid"].astype(str), trig_star["team"].astype(str)))
    pid_trig = set(zip(trig_star["gid"].astype(str), trig_star["pid"].astype(str)))
    fg = pgt[pgt["gid"].isin(trig_games)].copy()
    fg["team_trig"] = [1 if (g, t) in team_trig else 0 for g, t in zip(fg["gid"], fg["team"])]
    fg["pid_trig"] = [1 if (g, p) in pid_trig else 0 for g, p in zip(fg["gid"], fg["pid"])]
    full = {}
    for role, flag_col, metric in (("STAR", "pid_trig", "min"), ("STAR", "pid_trig", "usg36"),
                                   ("COSTAR", "team_trig", "usg36"), ("BACKUP", "team_trig", "usg36")):
        d = fg[fg["role"] == role]
        bd = boot_diff_means(d[metric].to_numpy(), d[flag_col].to_numpy(), d["gid"].to_numpy(), d["date_et"].to_numpy(), seed=SEED + 2)
        key = f"{role}_{metric}_trigger_minus_control"
        full[key] = bd
    out["full_game_trigger_vs_control"] = full
    return out


# ------------------------------------------------------------- evaluations
def add_prob_tests(tests, bt, family, fold, cell, model, metric, extra=None):
    key = "d_brier" if metric == "d_brier" else "d_ll"
    ci_g = bt.get("ci_gid", {}).get(metric, [None, None])
    ci_d = bt.get("ci_date", {}).get(metric, [None, None])
    pg = bt.get("p_gid", {}).get(metric)
    pd_ = bt.get("p_date", {}).get(metric)
    est = bt.get(key)
    vals = [x for x in (pg, pd_) if x is not None]
    p_raw = min(1.0, max(vals)) if vals else 1.0
    strict_pre = bool(est is not None and est < 0 and ci_g[1] is not None and ci_g[1] < 0
                      and ci_d[1] is not None and ci_d[1] < 0 and p_raw < 0.05)
    rec = {
        "id": f"{family}__{fold}__{cell}__{model}__{metric}", "family": family,
        "fold": fold, "cell": cell, "model": model, "metric": metric,
        "n": int(bt.get("n", 0)), "estimate": safe(est),
        "ci_gid": safe(ci_g), "ci_date": safe(ci_d),
        "p_gid": safe(pg), "p_date": safe(pd_), "p_raw": safe(p_raw),
        "direction": "less", "strict_pre": strict_pre,
    }
    if extra:
        rec.update(extra)
    tests.append(rec)
    return rec


def add_mean_test(tests, bm, family, fold, cell, model, metric, direction="less", extra=None):
    ci_g = bm.get("ci_gid", [None, None])
    ci_d = bm.get("ci_date", [None, None])
    if direction == "less":
        vals = [x for x in (bm.get("p_le0_gid"), bm.get("p_le0_date")) if x is not None]
        p_raw = min(1.0, max(vals)) if vals else 1.0
        strict_pre = bool(bm.get("mean") is not None and bm["mean"] < 0
                          and ci_g[1] is not None and ci_g[1] < 0
                          and ci_d[1] is not None and ci_d[1] < 0 and p_raw < 0.05)
    else:
        vals = [x for x in (bm.get("p_ge0_gid"), bm.get("p_ge0_date")) if x is not None]
        p_raw = min(1.0, max(vals)) if vals else 1.0
        strict_pre = bool(bm.get("mean") is not None and bm["mean"] > 0
                          and ci_g[0] is not None and ci_g[0] > 0
                          and ci_d[0] is not None and ci_d[0] > 0 and p_raw < 0.05)
    rec = {
        "id": f"{family}__{fold}__{cell}__{model}__{metric}", "family": family,
        "fold": fold, "cell": cell, "model": model, "metric": metric,
        "n": int(bm.get("n", 0)), "estimate": safe(bm.get("mean")),
        "ci_gid": safe(ci_g), "ci_date": safe(ci_d),
        "p_gid": safe(bm.get("p_le0_gid" if direction == "less" else "p_ge0_gid")),
        "p_date": safe(bm.get("p_le0_date" if direction == "less" else "p_ge0_date")),
        "p_raw": safe(p_raw), "direction": direction, "strict_pre": strict_pre,
    }
    if extra:
        rec.update(extra)
    tests.append(rec)
    return rec


def add_roi_test(tests, roi, family, fold, cell, model, metric, n_dates=None, extra=None):
    ci_g = roi.get("ci_gid", [None, None])
    ci_d = roi.get("ci_date", [None, None])
    vals = [x for x in (roi.get("p_le0_gid"), roi.get("p_le0_date")) if x is not None]
    p_raw = min(1.0, max(vals)) if vals else 1.0
    est = roi.get("roi")
    strict_pre = bool(est is not None and est > 0 and ci_g[0] is not None and ci_g[0] > 0
                      and ci_d[0] is not None and ci_d[0] > 0 and p_raw < 0.05)
    rec = {
        "id": f"{family}__{fold}__{cell}__{model}__{metric}", "family": family,
        "fold": fold, "cell": cell, "model": model, "metric": metric,
        "n": int(roi.get("n", 0)), "n_dates": n_dates, "estimate": safe(est),
        "ci_gid": safe(ci_g), "ci_date": safe(ci_d),
        "p_gid": safe(roi.get("p_le0_gid")), "p_date": safe(roi.get("p_le0_date")),
        "p_raw": safe(p_raw), "direction": "greater", "strict_pre": strict_pre,
    }
    if extra:
        rec.update(extra)
    tests.append(rec)
    return rec


def run_hist_study(hist: pd.DataFrame, tests):
    folds = [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])]
    res = {"folds": {}, "model_feats": MODEL_FEATS}
    for fold, trs, tes in folds:
        tr_full = hist[(hist["season"].isin(trs)) & (hist["in_band"] == 1)].copy()
        te_full = hist[(hist["season"].isin(tes)) & (hist["in_band"] == 1)].copy()
        overlap = len(set(tr_full["gid"]) & set(te_full["gid"]))
        thr_u, thr_o = quantile_thresholds(tr_full)
        preds, state = fit_models(tr_full, te_full, MODEL_FEATS)
        fres = {
            "train_seasons": trs, "test_seasons": tes,
            "train_rows": int(len(tr_full)), "test_rows": int(len(te_full)),
            "train_games": int(tr_full["gid"].nunique()),
            "test_games": int(te_full["gid"].nunique()),
            "test_dates": int(te_full["date"].nunique()),
            "gid_overlap": int(overlap), "thr_risk_under": float(thr_u),
            "thr_risk_over": float(thr_o), "cells": {},
        }
        for cell in HIST_CELLS:
            m = cell_mask(te_full, cell, thr_u, thr_o)
            sub = te_full[m]
            if len(sub) < MIN_CELL_N:
                fres["cells"][cell] = {"n": int(len(sub)), "skipped": True}
                continue
            crec = {
                "n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
                "n_games": int(sub["gid"].nunique()),
                "hit_rate": float(sub["y"].mean()),
                "mean_p_market": float(sub["p_market"].mean()), "models": {},
            }
            for mod in MODEL_NAMES:
                bt = boot_two_metrics(sub["y"].to_numpy(float), preds[mod][m],
                                      sub["p_market"].to_numpy(float),
                                      sub["gid"].to_numpy(), sub["date"].to_numpy(),
                                      seed=SEED + 1000 + len(tests))
                crec["models"][mod] = bt
                add_prob_tests(tests, bt, "FBQ586_HIST_PROB", fold, cell, mod, "d_brier")
                add_prob_tests(tests, bt, "FBQ586_HIST_PROB", fold, cell, mod, "d_ll")
            fres["cells"][cell] = crec
        res["folds"][fold] = fres
        log(f"hist {fold}: train={len(tr_full):,} test={len(te_full):,} overlap={overlap}; "
            f"cells={list(fres['cells'].keys())}")
    return res


CAND_COLS = [
    ("c_min_sd", "prior_min_sd"),
    ("c_p20", "prior_p20"),
    ("c_pf36_sd", "prior_pf36_sd"),
    ("c_usage36", "prior_usage36"),
    ("c_starter_rate", "prior_starter_rate"),
    ("c_min_x_pf", "min_x_pf"),
    ("c_under_risk", "under_risk_feat"),
    ("c_costar_usage", "costar_usage_feat"),
    ("c_backup_usage", "backup_usage_feat"),
    ("c_star_under_foul", "star_under_foul_feat"),
    ("c_abs_line_z", "abs_line_z"),
]


def add_candidate_cols(d: pd.DataFrame) -> pd.DataFrame:
    df = d.copy()
    side = df["side_no"].astype(float)
    df["min_x_pf"] = df["prior_min_mean"].fillna(28.0) * df["prior_pf36"].fillna(0.12)
    df["under_risk_feat"] = df["risk_under"] * side
    df["costar_usage_feat"] = df["role_costar"] * (1.0 - side) * df["prior_usage36"].fillna(0.0)
    df["backup_usage_feat"] = df["role_backup"] * (1.0 - side) * df["prior_usage36"].fillna(0.0)
    df["star_under_foul_feat"] = df["role_star"] * side * df["prior_pf36"].fillna(0.12)
    df["abs_line_z"] = df["line_z"].abs()
    return df


def run_t2735u(hist: pd.DataFrame, f3_band: pd.DataFrame, tests):
    """Autonomously invented / candidate features WF-tested on F1/F2/F3."""
    res = {"candidates": {}, "pbp_team_rate": {}}
    h = add_candidate_cols(hist)
    folds = [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])]
    for fold, trs, tes in folds:
        tr = h[(h["season"].isin(trs)) & (h["in_band"] == 1)]
        te = h[(h["season"].isin(tes)) & (h["in_band"] == 1)]
        off_tr = _offset(tr["p_market"].to_numpy(float))
        off_te = _offset(te["p_market"].to_numpy(float))
        ytr = tr["y"].to_numpy(float)
        for cname, col in CAND_COLS:
            m = OffsetLogit(C=C_MODEL).fit(tr[[col]].to_numpy(float), ytr, off_tr)
            p = m.predict(te[[col]].to_numpy(float), off_te)
            bt = boot_two_metrics(te["y"].to_numpy(float), p,
                                  te["p_market"].to_numpy(float),
                                  te["gid"].to_numpy(), te["date"].to_numpy(),
                                  seed=SEED + 2000 + len(tests))
            rec = add_prob_tests(tests, bt, "FBQ586_T2735U", fold, "ALL_BAND", cname, "d_brier")
            add_prob_tests(tests, bt, "FBQ586_T2735U", fold, "ALL_BAND", cname, "d_ll")
            res["candidates"].setdefault(cname, {})[fold] = {
                "d_brier": bt["d_brier"], "d_ll": bt["d_ll"],
                "p_cons_brier": bt["p_cons"]["d_brier"],
                "p_cons_ll": bt["p_cons"]["d_ll"],
            }
    # F3 zero-refit: fit candidate on all hist band, evaluate F3 band vs mid
    if f3_band is not None and len(f3_band):
        tr = h[h["in_band"] == 1]
        te = add_candidate_cols(f3_band)
        off_tr = _offset(tr["p_market"].to_numpy(float))
        off_te = _offset(te["p_market"].to_numpy(float))
        ytr = tr["y"].to_numpy(float)
        for cname, col in CAND_COLS:
            m = OffsetLogit(C=C_MODEL).fit(tr[[col]].to_numpy(float), ytr, off_tr)
            p = m.predict(te[[col]].to_numpy(float), off_te)
            bt = boot_two_metrics(te["y"].to_numpy(float), p,
                                  te["p_market"].to_numpy(float),
                                  te["gid"].to_numpy(), te["date"].to_numpy(),
                                  seed=SEED + 2500 + len(tests))
            add_prob_tests(tests, bt, "FBQ586_T2735U", "F3", "ALL_BAND", cname, "d_brier")
            add_prob_tests(tests, bt, "FBQ586_T2735U", "F3", "ALL_BAND", cname, "d_ll")
            res["candidates"].setdefault(cname, {})["F3"] = {
                "d_brier": bt["d_brier"], "d_ll": bt["d_ll"],
                "p_cons_brier": bt["p_cons"]["d_brier"],
                "p_cons_ll": bt["p_cons"]["d_ll"],
            }
    res["note"] = ("11 box-derived candidate features tested univariately via offset logistic "
                   "on F1/F2 and zero-refit F3; PBP team trigger-rate candidate evaluated separately "
                   "(no 2023-24/2024-25 PBP history).")
    return res


def build_team_trigger_rate(trig_all: pd.DataFrame, pg_pref: pd.DataFrame):
    """Team star-trigger game rate by season (causal prior-season for F3)."""
    t = trig_all.copy()
    t["gid"] = t["gid"].astype(str)
    if not len(t):
        return {}
    t["team"] = t["team"].map(norm_team)
    st = t[t["is_star"] == 1]
    out = {}
    for s in ("2025-26", "2026-27"):
        teams = set()
        for gid, grp in pg_pref[pg_pref["season"] == s].groupby("gid"):
            for tm in grp["team"].dropna().unique():
                teams.add((gid, norm_team(tm)))
        # count games per team from pg_pref gids
        gd = pg_pref[pg_pref["season"] == s].drop_duplicates(["gid", "team"])
        gd["team"] = gd["team"].map(norm_team)
        denom = gd.groupby("team")["gid"].nunique().to_dict()
        trig_games = st[st["season"] == s].drop_duplicates(["gid", "team"]).groupby("team")["gid"].nunique().to_dict()
        out[s] = {tm: trig_games.get(tm, 0) / max(denom.get(tm, 0), 1) for tm in denom}
    return out


def run_f3_study(f3: pd.DataFrame, hist: pd.DataFrame, tests):
    tr_all = hist[hist["in_band"] == 1].copy()
    band = f3[f3["in_band"] == 1].copy() if len(f3) else f3.copy()
    thr_u, thr_o = quantile_thresholds(tr_all)
    res = {"thr_risk_under": float(thr_u), "thr_risk_over": float(thr_o),
           "band_rows": int(len(band)), "cells": {}}
    if len(band) < 50:
        res["error"] = "insufficient F3 band rows"
        return res, band, None, (thr_u, thr_o)
    preds, state = fit_models(tr_all, band, MODEL_FEATS)
    for mod in MODEL_NAMES:
        band["p_" + mod] = preds[mod]
    band["fee"] = FB.taker_fee(band["ask"].to_numpy(float))
    band["cost"] = band["ask"].to_numpy(float) + band["fee"].to_numpy(float)
    res["coverage"] = {
        "band_rows": int(len(band)), "band_tickers": int(band["ticker"].nunique()),
        "band_et_dates": int(band["date"].nunique()),
        "band_games": int(band["gid"].nunique()),
        "band_games_box": int(band["gid_box"].nunique()) if "gid_box" in band else None,
        "role_counts": band["role"].value_counts().to_dict(),
        "tickers": int(band["ticker"].nunique()),
    }
    for cell in F3_CELLS:
        m = cell_mask(band, cell, thr_u, thr_o)
        sub = band[m]
        if len(sub) < MIN_CELL_N:
            res["cells"][cell] = {"n": int(len(sub)), "skipped": True}
            continue
        nd = int(sub["date"].nunique())
        crec = {
            "n": int(len(sub)), "n_dates": nd, "n_games": int(sub["gid"].nunique()),
            "hit_rate": float(sub["y"].mean()),
            "mean_ask": float(sub["ask"].mean()), "mean_mid": float(sub["mid"].mean()),
            "mean_fee": float(sub["fee"].mean()), "models": {},
        }
        cost = sub["cost"].to_numpy(float)
        prof = sub["y"].to_numpy(float) - cost
        roi_all = boot_roi(prof, cost, sub["gid"].to_numpy(), sub["date"].to_numpy(),
                           seed=SEED + 3000 + len(tests))
        crec["roi_ALL"] = roi_all
        add_roi_test(tests, roi_all, "FBQ586_F3_ROI", "F3", cell, "ALL", "ROI_ALL", n_dates=nd)
        for mod in MODEL_NAMES:
            pmod = sub["p_" + mod].to_numpy(float)
            bt = boot_two_metrics(sub["y"].to_numpy(float), pmod, sub["mid"].to_numpy(float),
                                  sub["gid"].to_numpy(), sub["date"].to_numpy(),
                                  seed=SEED + 3500 + len(tests))
            crec["models"][mod] = bt
            add_prob_tests(tests, bt, "FBQ586_F3_PROB", "F3", cell, mod, "d_brier")
            add_prob_tests(tests, bt, "FBQ586_F3_PROB", "F3", cell, mod, "d_ll")
            edge = pmod >= cost
            ne = int(edge.sum())
            if ne >= MIN_ROI_N:
                se = sub.loc[edge]
                r_e = boot_roi(se["y"].to_numpy(float) - se["cost"].to_numpy(float),
                               se["cost"].to_numpy(float), se["gid"].to_numpy(),
                               se["date"].to_numpy(), seed=SEED + 3900 + len(tests))
                r_e["n_dates"] = int(se["date"].nunique())
                crec["models"][mod]["roi_EDGE"] = r_e
                add_roi_test(tests, r_e, "FBQ586_F3_ROI", "F3", cell, mod, "ROI_EDGE",
                             n_dates=int(se["date"].nunique()))
            else:
                crec["models"][mod]["roi_EDGE"] = {"n": ne, "skipped": True}
        res["cells"][cell] = crec
    res["predictions"] = band
    log(f"F3 evaluated: band_rows={len(band):,} dates={res['coverage']['band_et_dates']} games={res['coverage']['band_games']}; "
        f"cells={list(res['cells'].keys())}")
    return res, band, state, (thr_u, thr_o)


def run_live_trigger_diag(hist: pd.DataFrame, f3_band: pd.DataFrame,
                          trig_all: pd.DataFrame, tests):
    out = {
        "live_quote_available": False, "tradeable": False,
        "reason": ("quote_time_log NBA player-prop rows are 100% pregame (min minutes_to_tip 16.7; "
                   "zero in-game rows) and live capture/joined markets contain no player props; "
                   "this is a non-tradeable diagnostic using pregame T-60m asks as a stale-price proxy."),
        "train_season": "2025-26", "test_panel": "F3_Dec2026_pregame_proxy", "cells": {},
    }
    if f3_band is None or not len(f3_band) or trig_all is None or not len(trig_all):
        out["error"] = "missing inputs"
        return out
    t = trig_all.copy()
    t["gid"] = t["gid"].astype(str)
    t["pid"] = t["pid"].astype(str)
    t["team"] = t["team"].map(norm_team)
    st = t[t["is_star"] == 1]
    sets_tr = {
        "star_pid": set(zip(st[st["season"] == "2025-26"]["gid"], st[st["season"] == "2025-26"]["pid"])),
        "team": set(zip(st[st["season"] == "2025-26"]["gid"], st[st["season"] == "2025-26"]["team"])),
    }
    sets_te = {
        "star_pid": set(zip(st[st["season"] == "2026-27"]["gid"], st[st["season"] == "2026-27"]["pid"])),
        "team": set(zip(st[st["season"] == "2026-27"]["gid"], st[st["season"] == "2026-27"]["team"])),
    }

    def _flags(d, game_col, sets):
        g = d[game_col].astype(str)
        p = d["pid"].astype(str)
        tm = d["team"].map(norm_team)
        side = d["side_no"].astype(int)
        role = d["role"].astype(str)
        f_su = (side == 1) & (role == "STAR") & pd.Series([(a, b) in sets["star_pid"] for a, b in zip(g, p)], index=d.index)
        f_co = (side == 0) & (role == "COSTAR") & pd.Series([(a, b) in sets["team"] for a, b in zip(g, tm)], index=d.index)
        f_bo = (side == 0) & (role == "BACKUP") & pd.Series([(a, b) in sets["team"] for a, b in zip(g, tm)], index=d.index)
        return {"STAR_UNDER": f_su.astype(int), "COSTAR_OVER": f_co.astype(int), "BACKUP_OVER": f_bo.astype(int)}

    htrain = hist[(hist["season"] == "2025-26") & (hist["in_band"] == 1)].copy()
    htrain["gid"] = htrain["gid"].astype(str)
    fl_tr = _flags(htrain, "gid", sets_tr)
    f3b = f3_band.copy()
    f3b["gid_box"] = f3b["gid_box"].astype(str)
    f3b["team"] = f3b["team"].astype(str)
    fl_te = _flags(f3b, "gid_box", sets_te)
    for cell in ("STAR_UNDER", "COSTAR_OVER", "BACKUP_OVER"):
        rec = {"tradeable": False}
        mtr = cell_mask(htrain, cell)
        sub_tr = htrain[mtr]
        f_tr = fl_tr[cell][mtr].to_numpy()
        if len(sub_tr) >= 20 and 0 < f_tr.sum() < len(sub_tr):
            bc = fit_shift(f_tr, sub_tr["y"].to_numpy(float), sub_tr["p_market"].to_numpy(float))
            td = boot_diff_means(sub_tr["y"].to_numpy(float), f_tr,
                                 sub_tr["gid"].to_numpy(), sub_tr["date"].to_numpy(),
                                 seed=SEED + 4000 + len(tests))
            rec.update({
                "shift_b": float(bc), "train_n": int(len(sub_tr)),
                "train_trigger_n": int(f_tr.sum()),
                "train_trigger_rate": float(f_tr.mean()),
                "train_trigger_hit_rate": float(sub_tr.loc[f_tr > 0, "y"].mean()) if (f_tr > 0).any() else None,
                "train_nontrigger_hit_rate": float(sub_tr.loc[f_tr == 0, "y"].mean()) if (f_tr == 0).any() else None,
                "train_trigger_minus_control": td,
            })
        else:
            rec["shift_b"] = None
            rec["train_n"] = int(len(sub_tr))
            rec["train_trigger_n"] = int(f_tr.sum())
        mte = cell_mask(f3b, cell)
        sub_te = f3b[mte]
        f_te = fl_te[cell][mte].to_numpy()
        tt = sub_te[f_te > 0]
        rec.update({"test_n": int(len(sub_te)), "test_trigger_n": int(len(tt)),
                    "test_non_trigger_n": int((f_te == 0).sum())})
        if len(tt) >= 5:
            trec = {
                "n": int(len(tt)), "n_dates": int(tt["d_et"].nunique()),
                "n_games": int(tt["gid_box"].nunique()),
                "hit_rate": float(tt["y"].mean()),
                "mean_ask": float(tt["ask"].mean()), "mean_mid": float(tt["mid"].mean()),
                "note": "non-tradeable diagnostic; pregame T-60m quote, trigger is live in-game",
            }
            if rec.get("shift_b") is not None:
                p_shift = np.clip(expit(_offset(tt["mid"].to_numpy(float)) + rec["shift_b"]), 1e-4, 1 - 1e-4)
                trec["mean_shift_model"] = float(np.mean(p_shift))
                if len(tt) >= MIN_CELL_N and tt["d_et"].nunique() >= 2:
                    bt = boot_two_metrics(tt["y"].to_numpy(float), p_shift,
                                          tt["mid"].to_numpy(float), tt["gid"].to_numpy(),
                                          tt["d_et"].to_numpy(), seed=SEED + 4500 + len(tests))
                    trec["vs_mid"] = bt
                    add_prob_tests(tests, bt, "FBQ586_F3_LIVE_TRIGGER_MECH", "F3_TRIG", cell,
                                   "M_TRIGGER_SHIFT", "d_brier", extra={"tradeable": False})
                    add_prob_tests(tests, bt, "FBQ586_F3_LIVE_TRIGGER_MECH", "F3_TRIG", cell,
                                   "M_TRIGGER_SHIFT", "d_ll", extra={"tradeable": False})
                    hm = boot_mean_cluster(tt["y"].to_numpy(float) - tt["mid"].to_numpy(float),
                                           tt["gid"].to_numpy(), tt["d_et"].to_numpy(), seed=SEED + 4600 + len(tests))
                    trec["hit_minus_mid"] = hm
                    add_mean_test(tests, hm, "FBQ586_F3_LIVE_TRIGGER_MECH", "F3_TRIG", cell,
                                  "M_TRIGGER_SHIFT", "hit_minus_mid", direction="greater",
                                  extra={"tradeable": False})
                    ha = boot_mean_cluster(tt["y"].to_numpy(float) - tt["ask"].to_numpy(float),
                                           tt["gid"].to_numpy(), tt["d_et"].to_numpy(), seed=SEED + 4700 + len(tests))
                    trec["hit_minus_ask"] = ha
                    add_mean_test(tests, ha, "FBQ586_F3_LIVE_TRIGGER_MECH", "F3_TRIG", cell,
                                  "M_TRIGGER_SHIFT", "hit_minus_ask", direction="greater",
                                  extra={"tradeable": False})
            if len(sub_te) >= MIN_CELL_N and tt["d_et"].nunique() >= 2:
                trec["trigger_vs_nontrigger_hit"] = boot_diff_means(
                    sub_te["y"].to_numpy(float), f_te, sub_te["gid"].to_numpy(),
                    sub_te["d_et"].to_numpy(), seed=SEED + 4800 + len(tests))
            rec["test_trigger"] = trec
        out["cells"][cell] = rec
    return out


def run_maker_sim(f3_band: pd.DataFrame, tests):
    res = {
        "note": ("FBQ-400 maker_fill_simulator fill-conditional diagnostic on shadow_sim.parquet; "
                 "raw shadow_quotes.db absent; 9 ET dates (<15), so no maker ROI/EDGE claim is allowed"),
        "maker_claim_allowed": False, "cells": {},
    }
    try:
        MS = _load_mod("fbq586_maker_sim", MAKER_PATH)
        sdf = MS.standardize_shadow_cache(SHADOW_SIM)
    except Exception as e:
        res["error"] = str(e)[:300]
        return res
    sdf["sport"] = sdf["sport"].astype(str).str.upper()
    d = sdf[(sdf["sport"] == "NBA") & (sdf["series"].isin(list(SERIES_STAT.keys())))].copy()
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["spread"] = pd.to_numeric(d["spread"], errors="coerce")
    d["hit"] = pd.to_numeric(d["hit"], errors="coerce")
    d = d[(d["spread"] <= 0.05 + 1e-9) & (d["ask"] >= 0.35) & (d["ask"] < 0.70) & d["hit"].notna()].copy()
    if f3_band is not None and len(f3_band):
        mm = f3_band[["ticker", "side", "role", "side_no", "is_main"]].drop_duplicates(["ticker", "side"])
        d = d.merge(mm, on=["ticker", "side"], how="left")
    if "side_no" not in d.columns:
        d["side_no"] = (d["side"].astype(str).str.lower() == "no").astype(int)
    d["side_no"] = pd.to_numeric(d["side_no"], errors="coerce").fillna(0).astype(int)
    res["audit"] = {
        "nba_prop_rows": int(len(d)), "et_dates": int(d["slate_date"].nunique()),
        "dates": sorted(d["slate_date"].astype(str).unique().tolist()),
        "games": int(d["gid"].nunique()),
        "series": d["series"].value_counts().to_dict(),
        "role_matched_rows": int(d["role"].notna().sum()) if "role" in d.columns else 0,
    }
    role = d["role"].fillna("") if "role" in d.columns else pd.Series("", index=d.index)
    cell_defs = [
        ("ALL_NBA_35_70", pd.Series(True, index=d.index)),
        ("MAIN_BAND", d["is_main"].fillna(0).astype(float) == 1 if "is_main" in d.columns else pd.Series(False, index=d.index)),
        ("STAR_UNDER", (role == "STAR") & (d["side_no"] == 1)),
        ("COSTAR_OVER", (role == "COSTAR") & (d["side_no"] == 0)),
        ("BACKUP_OVER", (role == "BACKUP") & (d["side_no"] == 0)),
    ]
    variants = [("bid", "L_bid", "fill_bid"), ("bid_1c", "L_1c", "fill_1c"),
                ("mid", "L_mid", "fill_mid")]
    for ci, (cname, mask) in enumerate(cell_defs):
        sub = d[mask.fillna(False) & d["hit"].notna()].copy()
        if len(sub) < 10:
            res["cells"][cname] = {"n": int(len(sub)), "skipped": True}
            continue
        crec = {"n": int(len(sub)), "n_dates": int(sub["slate_date"].nunique()),
                "n_games": int(sub["gid"].nunique()), "variants": {}}
        for vi, (vname, lcol, fcol) in enumerate(variants):
            if lcol not in sub.columns or fcol not in sub.columns:
                continue
            cs = MS.cell_stats(sub, lcol, fcol, B=B_BOOT, seed=SEED + 7000 + ci * 10 + vi, include_date=True)
            if cs is None:
                continue
            pt = cs.get("point", {})
            crec["variants"][vname] = {"point": pt, "ci_gid": cs.get("ci_gid"), "ci_date": cs.get("ci_date")}
            nd = int(pt.get("n_dates") or sub["slate_date"].nunique())
            roi = {
                "n": int(pt.get("n") or len(sub)), "roi": pt.get("roi_fill_ceil"),
                "ci_gid": cs.get("ci_gid", {}).get("roi_fill_ceil"),
                "ci_date": cs.get("ci_date", {}).get("roi_fill_ceil"),
                "p_le0_gid": cs.get("ci_gid", {}).get("p_roi_fill_pos"),
                "p_le0_date": cs.get("ci_date", {}).get("p_roi_fill_pos"),
            }
            add_roi_test(tests, roi, "FBQ586_MAKER", "SHADOW", cname, "M_MAKER_" + vname,
                         "roi_fill_ceil" if False else f"roi_fill_{vname}", n_dates=nd,
                         extra={"n_fill": pt.get("n_fill"), "maker_claim_allowed": False})
            ci_g = cs.get("ci_gid", {}).get("adverse_vs_all", [None, None])
            ci_d = cs.get("ci_date", {}).get("adverse_vs_all", [None, None])
            est = pt.get("adverse_vs_all")
            strict = bool(ci_g[1] is not None and ci_d[1] is not None and
                          ci_g[1] < 0 and ci_d[1] < 0)
            tests.append({
                "id": f"FBQ586_MAKER__SHADOW__{cname}__M_MAKER_{vname}__adverse_vs_all",
                "family": "FBQ586_MAKER", "fold": "SHADOW", "cell": cname,
                "model": "M_MAKER_" + vname, "metric": f"adverse_vs_all_{vname}",
                "n": int(pt.get("n") or len(sub)), "n_fill": pt.get("n_fill"),
                "n_dates": nd, "estimate": safe(est), "ci_gid": safe(ci_g),
                "ci_date": safe(ci_d), "p_raw": 0.025 if strict else 0.5,
                "direction": "less", "strict_pre": strict, "p_source": "ci_implied",
                "maker_claim_allowed": False,
            })
        res["cells"][cname] = crec
    log(f"maker sim: NBA rows={res['audit']['nba_prop_rows']:,} dates={res['audit']['et_dates']} "
        f"role_matched={res['audit']['role_matched_rows']}")
    return res


def apply_multiplicity(tests):
    p = np.array([t.get("p_raw") if t.get("p_raw") is not None else 1.0 for t in tests], float)
    q = bh_adjust(p)
    h = holm_adjust(p)
    for t, qi, hi in zip(tests, q, h):
        t["q_bh"] = float(qi) if np.isfinite(qi) else None
        t["p_holm"] = float(hi) if np.isfinite(hi) else None
    for fam in sorted(set(t["family"] for t in tests)):
        idx = [i for i, t in enumerate(tests) if t["family"] == fam]
        qf = bh_adjust(p[idx])
        hf = holm_adjust(p[idx])
        for j, i in enumerate(idx):
            tests[i]["q_bh_family"] = float(qf[j]) if np.isfinite(qf[j]) else None
            tests[i]["p_holm_family"] = float(hf[j]) if np.isfinite(hf[j]) else None
    for t in tests:
        q_use = t.get("q_bh")
        qf_use = t.get("q_bh_family")
        t["pass_bh"] = bool(t.get("strict_pre") and q_use is not None and q_use <= 0.05)
        t["pass_bh_family"] = bool(t.get("strict_pre") and qf_use is not None and qf_use <= 0.05)
        t["pass_holm"] = bool(t.get("strict_pre") and t.get("p_holm") is not None and t["p_holm"] <= 0.05)
    by_fam = {}
    for fam in sorted(set(t["family"] for t in tests)):
        ft = [t for t in tests if t["family"] == fam]
        by_fam[fam] = {
            "n": len(ft),
            "strict_pre": int(sum(bool(t.get("strict_pre")) for t in ft)),
            "bh_le_005": int(sum(bool(t.get("pass_bh")) for t in ft)),
            "bh_family_le_005": int(sum(bool(t.get("pass_bh_family")) for t in ft)),
            "holm_le_005": int(sum(bool(t.get("pass_holm")) for t in ft)),
        }
    return {
        "n_formal_tests": len(tests),
        "n_strict_pre": int(sum(bool(t.get("strict_pre")) for t in tests)),
        "bh_le_005": int(sum(bool(t.get("pass_bh")) for t in tests)),
        "bh_family_le_005": int(sum(bool(t.get("pass_bh_family")) for t in tests)),
        "holm_le_005": int(sum(bool(t.get("pass_holm")) for t in tests)),
        "by_family": by_fam,
    }


def audit_vig_verification():
    """Audit real-vig consensus vs banned translated_main_fair rows."""
    out = {"translated_main_fair_nba_rows": None, "translated_main_fair_used": 0,
           "consensus_main_nba_rows": None, "nv_over_match_rows": 0,
           "nv_over_match_rate": None, "nv_over_max_abs_diff": None}
    try:
        import pyarrow.parquet as pq
        sch = pq.ParquetFile(PARLAY_PATH).schema.names
        cols = [c for c in ("sport", "price_source", "side", "fair", "ask", "gid", "date",
                            "market", "line", "entity") if c in sch]
        pl = pd.read_parquet(PARLAY_PATH, columns=cols)
        nba = pl[pl["sport"].astype(str) == "NBA"]
        tr = nba[nba["price_source"] == "translated_main_fair"]
        out["translated_main_fair_nba_rows"] = int(len(tr))
        out["translated_main_fair_fair_eq_ask_rows"] = int(((tr["fair"] - tr["ask"]).abs() < 1e-9).sum())
        cons = nba[(nba["price_source"] == "consensus_main") & (nba["side"].astype(str).str.upper() == "YES")].copy()
        out["consensus_main_nba_rows_all_sides"] = int((nba["price_source"] == "consensus_main").sum())
        out["consensus_main_nba_yes_rows"] = int(len(cons))
        smap = {"pts": "PTS", "reb": "REB", "ast": "AST", "tpm": "3PT"}
        cons["stat"] = cons["market"].astype(str).str.lower().map(smap)
        cons["nn"] = cons["entity"].map(norm_name)
        cons["line"] = pd.to_numeric(cons["line"], errors="coerce")
        base = pd.read_parquet(BASE_PATH, columns=["gid", "date_et", "stat", "line", "player", "nv_over"])
        base["stat"] = base["stat"].astype(str).str.lower().map(smap)
        base["nn"] = base["player"].map(norm_name)
        base["line"] = pd.to_numeric(base["line"], errors="coerce")
        base["gid"] = base["gid"].astype(str)
        cons["gid"] = cons["gid"].astype(str)
        m = base.merge(cons[["gid", "date", "stat", "line", "nn", "fair"]],
                       left_on=["gid", "date_et", "stat", "line", "nn"],
                       right_on=["gid", "date", "stat", "line", "nn"], how="left")
        ok = m["fair"].notna()
        out["nv_over_match_rows"] = int(ok.sum())
        out["nv_over_match_rate"] = float(ok.mean()) if len(m) else None
        out["nv_over_max_abs_diff"] = float((m.loc[ok, "nv_over"] - m.loc[ok, "fair"]).abs().max()) if ok.any() else None
        out["base_rows"] = int(len(base))
    except Exception as e:
        out["error"] = str(e)[:300]
    return out


def run_frozen_eval(band: pd.DataFrame):
    fsum = {"preds_rows": 0, "variant": None}
    blind_summary = None
    tmp_preds = str(HERE / f".tmp_{STUDY}_preds.csv")
    tmp_eval = str(HERE / f".tmp_{STUDY}_eval.json")
    tmp_claim = str(HERE / f".tmp_{STUDY}_claim.json")
    try:
        if band is None or "p_M_HAZ_LOGIT" not in band.columns:
            fsum["error"] = "no F3 primary predictions"
            return fsum, blind_summary
        sub = band[band["ask"].notna() & band["p_M_HAZ_LOGIT"].notna()].copy()
        variant = "FBQ586_F3_M_HAZ_LOGIT_35_70_ALL"
        fsum["variant"] = variant
        if len(sub) < 40:
            fsum["error"] = "fewer than 40 primary rows"
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": sub["y"].astype(int).to_numpy(),
            "p_market": np.clip(sub["ask"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(sub["p_M_HAZ_LOGIT"].to_numpy(float), 0.005, 0.995),
            "p_close": np.clip(sub["mid"].to_numpy(float), 0.005, 0.995),
            "date": sub["date"].astype(str).to_numpy(),
            "gid": sub["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        fsum["n_dates"] = int(sub["date"].nunique())
        pdf.to_csv(tmp_preds, index=False)
        cmd = [sys.executable, str(FROZEN_PATH), "eval", "--preds", tmp_preds,
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "fbq586_nba_early_foul_micro_shock", "--status", "discard",
               "--liquidity", "taker", "--stake", "dollar", "--no-log", "--out", tmp_eval]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(tmp_eval):
            raw = json.load(open(tmp_eval))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "roi_post_fee", "brier_model"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(tmp_claim, "w"))
            bcmd = [sys.executable, str(BLIND_PATH), "--preds", tmp_preds,
                    "--claimed", tmp_claim, "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--stake", "dollar", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                      "stderr": br.stderr[-300:], "code": br.returncode}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in
                                 ["result", "tol", "n_recomputed", "split",
                                  "comparisons", "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (tmp_preds, tmp_eval, tmp_claim):
            try:
                os.remove(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind_summary


def append_master(res):
    marker = "## FBQ-586 verified summary"
    if MASTER.exists():
        try:
            txt = MASTER.read_text(encoding="utf-8")
            if marker in txt:
                log("MASTER append skipped (duplicate marker present)")
                return False
        except Exception:
            pass
    g = res["gates"]
    dc = res["data_coverage"]
    f3c = res["f3_study"].get("coverage", {}) if isinstance(res.get("f3_study"), dict) else {}
    h = res["hist_study"]["folds"]
    lines = [
        f"1. **FBQ-586 NBA early foul-trouble live micro-shock: verdict={res['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); formal tests={g['n_formal_tests']}, "
        f"BH q<=0.05={g['bh_le_005']}, Holm<=0.05={g['holm_le_005']}; B={B_BOOT} gid/ET-date clustered.",
        f"2. **Data/coverage:** NBA PBP games parsed={dc['pbp']['games_parsed']} "
        f"(2025-26={dc['pbp']['games_by_season'].get('2025-26', 0)}, 2026-27={dc['pbp']['games_by_season'].get('2026-27', 0)}; "
        f"no 2023-24/2024-25 PBP); triggers={dc['pbp']['n_triggers']} (star={res['mechanism']['trigger_counts'].get('star_total', 0)}); "
        f"hist real-vig consensus rows YES+NO={dc['hist_panel']['featured_rows_yes_no']} "
        f"(banned translated_main_fair used=0, audited={dc['vig_audit'].get('translated_main_fair_nba_rows')}); "
        f"F3 real Kalshi ask band side rows={f3c.get('band_rows')} / tickers={f3c.get('band_tickers')} / "
        f"ET dates={f3c.get('band_et_dates')} / games={f3c.get('band_games')}.",
        f"3. **Live-quote gap:** quote_time_log NBA prop rows are 100% pregame (in-game rows={res['data_coverage']['live_quotes'].get('quote_time_log', {}).get('n_ingame')}, "
        f"min minutes_to_tip={res['data_coverage']['live_quotes'].get('quote_time_log', {}).get('min_mtt')}); "
        f"f3_live_quote_coverage_gate={g['f3_live_quote_coverage_gate']}; no live taker/maker ROI or EDGE claim; "
        f"F3 live-trigger piece is a labeled non-tradeable pregame-ask diagnostic.",
        f"4. **Results:** F1/F2 hist pass (model/cells)={len(g['hist_prob_hits'])}; F3 prob pass={len(g['f3_prob_hits'])}; "
        f"F3 taker ROI pass={len(g['f3_roi_hits'])}; F3 live-trigger mech pass={len(g['live_trigger_hits'])}; "
        f"maker shadow rows={res['maker_sim'].get('audit', {}).get('nba_prop_rows')} / dates={res['maker_sim'].get('audit', {}).get('et_dates')} "
        f"(<15 diagnostic, maker_claim_allowed=False); frozen_evaluator ROI={res.get('frozen_evaluator', {}).get('metrics', {}).get('roi_post_fee')}, "
        f"blind={res.get('blind_recompute', {}).get('result')}.",
        f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this 5-line append; "
        f"ET slate_date UTC->America/New_York everywhere; Nov 28-29 excluded; zero translated_main_fair/synthetic-ask rows; "
        f"maker_fill_simulator.py run on shadow_sim.parquet; frozen_evaluator+blind_recompute temp preds deleted; "
        f"no SQLite opened/written, no live wiring/API/secrets/bets/git push.",
    ]
    with open(MASTER, "a", encoding="utf-8") as f:
        f.write("\n" + marker + " (2026-12-25)\n" + "\n".join(lines) + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")
    return True


def compute_gates(res, tests, formal_summary):
    def find_test(family, fold, cell, model, metric):
        for t in tests:
            if (t["family"] == family and t["fold"] == fold and t["cell"] == cell
                    and t["model"] == model and t["metric"] == metric):
                return t
        return None

    hist_hits = []
    hist_pass_detail = {}
    for mod in MODEL_NAMES:
        for cell in HIST_CELLS:
            ok = True
            det = {}
            for fold in ("F1", "F2"):
                for metric in ("d_brier", "d_ll"):
                    t = find_test("FBQ586_HIST_PROB", fold, cell, mod, metric)
                    if t is None or not t.get("pass_bh"):
                        ok = False
                        det[f"{fold}_{metric}"] = None if t is None else {
                            "est": t.get("estimate"), "q": t.get("q_bh"),
                            "ci_gid": t.get("ci_gid"), "ci_date": t.get("ci_date")}
                    else:
                        det[f"{fold}_{metric}"] = True
            if ok:
                hist_hits.append({"model": mod, "cell": cell})
            if cell in ("ALL_BAND", "STAR_UNDER", "COSTAR_OVER", "BACKUP_OVER", "RISK_TOP_STAR_UNDER"):
                hist_pass_detail[f"{mod}__{cell}"] = det
    f3_prob = {}
    for cell in F3_CELLS:
        for mod in MODEL_NAMES:
            ok = True
            for metric in ("d_brier", "d_ll"):
                t = find_test("FBQ586_F3_PROB", "F3", cell, mod, metric)
                if t is None or not t.get("pass_bh"):
                    ok = False
            if ok:
                f3_prob[(mod, cell)] = True
    f3_prob_hits = [{"model": m, "cell": c} for (m, c) in f3_prob]
    f3_roi_hits = []
    for t in tests:
        if (t["family"] == "FBQ586_F3_ROI" and t.get("pass_bh")
                and (t.get("n") or 0) >= 20 and (t.get("n_dates") or 0) >= 15):
            f3_roi_hits.append({
                "cell": t["cell"], "model": t["model"], "metric": t["metric"],
                "n": t["n"], "n_dates": t["n_dates"], "roi": t["estimate"],
                "ci_gid": t["ci_gid"], "ci_date": t["ci_date"], "q_bh": t["q_bh"],
            })
    live_hits = [{"cell": t["cell"], "model": t["model"], "metric": t["metric"],
                  "n": t["n"], "estimate": t["estimate"], "q_bh": t["q_bh"],
                  "tradeable": False}
                 for t in tests if t["family"] == "FBQ586_F3_LIVE_TRIGGER_MECH" and t.get("pass_bh")]
    maker_as_pass = [t for t in tests if t["family"] == "FBQ586_MAKER"
                     and str(t["metric"]).startswith("adverse_vs_all") and t.get("pass_bh")]
    maker_as_eligible = [t for t in maker_as_pass if t.get("maker_claim_allowed")]
    gfc = res["data_coverage"]["live_quotes"].get("global_f3_coverage", {})
    f3_global_gate = bool((gfc.get("rows") or 0) >= 23000 and (gfc.get("et_dates") or 0) >= 15)
    f3_live_gate = False  # zero in-game NBA prop quote rows in quote_time_log
    deploy = []
    for h in hist_hits:
        if f3_prob.get((h["model"], h["cell"])):
            deploy.append({"model": h["model"], "cell": h["cell"],
                           "basis": "F1/F2+F3 Brier/logloss vs B1/mid"})
    for t in maker_as_eligible:
        deploy.append({"cell": t["cell"], "model": t["model"],
                       "basis": "fill-conditional |Delta_AS| reduction"})
    edge_hits = []
    verdict = "EDGE" if edge_hits else ("DEPLOYABLE_FIX" if deploy else "NO EDGE")
    return {
        "EDGE": bool(edge_hits), "DEPLOYABLE_FIX": bool(deploy), "verdict": verdict,
        "edge_hits": edge_hits, "deployable_hits": deploy,
        "hist_prob_hits": hist_hits, "hist_pass_detail": hist_pass_detail,
        "f3_prob_hits": f3_prob_hits, "f3_roi_hits": f3_roi_hits,
        "f3_proxy_roi_hits": f3_roi_hits,
        "live_trigger_hits": live_hits,
        "maker_as_pass_count": len(maker_as_pass),
        "maker_as_eligible_count": len(maker_as_eligible),
        "f3_global_coverage_gate": f3_global_gate,
        "f3_live_quote_coverage_gate": f3_live_gate,
        "kalshi_mid_hist_available": False,
        "n_formal_tests": formal_summary["n_formal_tests"],
        "bh_le_005": formal_summary["bh_le_005"],
        "holm_le_005": formal_summary["holm_le_005"],
        "note": ("F1/F2 benchmark is real-vig consensus_main (nv_over); historical Kalshi mid is not "
                 "available locally, so F3 real Kalshi mid serves as the Kalshi-mid baseline. "
                 "Live in-game NBA player-prop quotes are absent locally, so live ROI/EDGE cannot be certified."),
    }


def _fv(x, nd=4):
    if x is None:
        return "NA"
    try:
        v = float(x)
        if not np.isfinite(v):
            return "NA"
        return f"{v:.{nd}f}"
    except Exception:
        return str(x)


def _ci(ci, nd=4):
    if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{_fv(ci[0], nd)},{_fv(ci[1], nd)}]"


def _table(headers, rows):
    L = ["| " + " | ".join(headers) + " |",
         "| " + " | ".join(["---"] * len(headers)) + " |"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def build_report(res):
    dc = res["data_coverage"]
    mech = res["mechanism"]
    hs = res["hist_study"]
    f3 = res["f3_study"]
    live = res["f3_live_trigger_diag"]
    mk = res["maker_sim"]
    g = res["gates"]
    L = []
    L.append(f"# FBQ-586: Live In-Game NBA Early Foul-Trouble Micro-Shock (2nd Q1 / 3rd Q2 / 4th Q3)")
    L.append("")
    L.append(f"- Study: `{STUDY}` | stem: `{STEM}` | generated: {res['generated']}")
    L.append(f"- **Verdict: {res['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    L.append(f"- Formal tests: {g['n_formal_tests']} | BH q<=0.05: {g['bh_le_005']} | Holm<=0.05: {g['holm_le_005']} | B={B_BOOT} gid/ET-date clustered bootstrap")
    L.append(f"- Coverage gates: F3 global pregame quote gate={g['f3_global_coverage_gate']}; "
             f"**F3 live in-game player-prop quote gate={g['f3_live_quote_coverage_gate']}**")
    L.append("")
    L.append("## 1. Data Audit & Coverage")
    pbp = dc["pbp"]
    L.append(f"- NBA PBP parsed: {pbp['games_parsed']} games ({pbp['games_by_season']}), "
             f"plays={pbp['n_plays']:,}, foul events={pbp['n_foul_events']:,}, triggers={pbp['n_triggers']:,}, "
             f"subs={pbp['n_subs']:,}, usage events={pbp['n_usage_events']:,}; seasons={pbp['season_date_ranges']}.")
    L.append(f"- Structural PBP gap: NBA PBP exists only for 2025-26 and 2026-27 locally; **no PBP for 2023-24 or 2024-25**, "
             f"so F1/F2 test the pregame foul-trouble risk component only (pregame box priors vs B1 real-vig consensus); "
             f"the live micro-shock mechanism is evaluated on PBP 2025-26 -> 2026-27 walk-forward and a labeled F3 diagnostic.")
    hp = dc["hist_panel"]
    vig = dc["vig_audit"]
    L.append(f"- Historical F1/F2 panel: `fs_nba_base.parquet` raw={hp['raw_rows']:,}, Nov 28-29 excluded={hp['nov28_29_excluded']:,}, "
             f"YES+NO side rows={hp['featured_rows_yes_no']:,}, 35-70c band={hp['band_rows_yes_no']:,}, games={hp['games_band']}, "
             f"prior-match={hp['matched_prior_rate']:.3f}, roles={hp['role_counts_band']}.")
    L.append(f"- Real-vig audit: consensus_main NBA rows={vig.get('consensus_main_nba_rows_all_sides')}, "
             f"nv_over match={vig.get('nv_over_match_rows')}/{vig.get('base_rows')} ({_fv(vig.get('nv_over_match_rate'),4)}), "
             f"max|nv_over-fair|={vig.get('nv_over_max_abs_diff')}; banned translated_main_fair NBA rows={vig.get('translated_main_fair_nba_rows')} "
             f"(fair==ask rows={vig.get('translated_main_fair_fair_eq_ask_rows')}), **used=0**.")
    f3a = dc["f3_panel"]
    lq = dc["live_quotes"]
    qt = lq.get("quote_time_log", {})
    L.append(f"- Live-quote audit: quote_time_log NBA rows={qt.get('n_rows')}, tickers={qt.get('n_tickers')}, "
             f"pregame rows={qt.get('n_pregame')}, **in-game rows={qt.get('n_ingame')}**, min minutes_to_tip={qt.get('min_mtt')}; "
             f"joined/ladder markets contain only ML/SPREAD/TOTAL (no player props). No real live in-game prop quote exists locally.")
    L.append(f"- Global Dec-2026 F3 real Kalshi ask panel (all sports): {lq.get('global_f3_coverage')}.")
    L.append(f"- F3 NBA player-prop panel (pregame T-60m real asks, spread<=0.05, paired both sides, Nov 28-29 excluded): "
             f"paired side rows={f3a.get('paired_side_rows')}, tickers={f3a.get('paired_tickers')}, ET dates={f3a.get('et_dates')} "
             f"({f3a.get('date_min')}..{f3a.get('date_max')}), games={f3a.get('games')}, series={f3a.get('series_counts')}; "
             f"box unmatched side rows={f3a.get('unmatched_box_side_rows')}, DNP excluded={f3a.get('dnp_excluded_side_rows')}, "
             f"box-vs-results agreement={f3a.get('box_vs_results_agreement')}; band side rows={f3a.get('featured_band_side_rows')}, "
             f"band tickers={f3a.get('featured_band_tickers')}, band ET dates={f3a.get('featured_band_et_dates')}, "
             f"band games={f3a.get('featured_band_games')}.")
    L.append("")
    L.append("## 2. Trigger Mechanism & Discrete-Time Hazard")
    tc = mech["trigger_counts"]
    L.append(f"- Triggers after Nov 28-29 exclusion: total={tc.get('total')} (star={tc.get('star_total')}); "
             f"prior-match={tc.get('prior_match_rate')}; by season/bucket={tc.get('by_season_bucket')}.")
    rows = []
    for s in ("2025-26", "2026-27"):
        sd = mech["hazard"]["empirical_curves_star"].get(s, {})
        for b in ("f2_q1", "f3_q2", "f4_q3"):
            r = sd.get(b, {})
            rows.append([s, b, r.get("n"), _fv(r.get("pulled_120s"), 3), _fv(r.get("pulled_180s"), 3),
                         _fv(r.get("in_period_out"), 3), _fv(r.get("median_horizon_sec"), 1),
                         _fv(r.get("cum_30s"), 3), _fv(r.get("cum_60s"), 3), _fv(r.get("cum_120s"), 3)])
    L.append("\n**Star early-foul-trouble pull hazard (next sub-out):**\n")
    L.append(_table(["season", "bucket", "n", "pull<=120s", "pull<=180s", "out_in_Q", "med_horizon_s",
                     "cum_30s", "cum_60s", "cum_120s"], rows))
    hm = mech["hazard"].get("model", {})
    pp = hm.get("person_period", {})
    L.append(f"\n- Discrete-time 30s-bin hazard model WF 2025-26 -> 2026-27: train_rows={pp.get('train_rows')}, "
             f"test_rows={pp.get('test_rows')}, triggers={pp.get('train_triggers')}->{pp.get('test_triggers')}, "
             f"AUC={_fv(pp.get('auc_test'))}, Brier={_fv(pp.get('brier_test'))} (const {_fv(pp.get('brier_const'))}), "
             f"logloss={_fv(pp.get('logloss_test'))} (const {_fv(pp.get('logloss_const'))}); "
             f"top gain={pp.get('top_gain_features')}.")
    if hm.get("trigger_level_120s"):
        tl = hm["trigger_level_120s"]
        L.append(f"- OOS trigger-level P(pulled within 120s): n={tl.get('n')}, obs={_fv(tl.get('obs_rate'),3)}, "
                 f"pred={_fv(tl.get('pred_mean'),3)}, AUC={_fv(tl.get('auc'))}, Brier={_fv(tl.get('brier'))}; "
                 f"star-only={hm.get('star_trigger_level_120s')}.")
    L.append("")
    L.append("## 3. Co-Star / Backup Usage Redistribution")
    us = mech["usage"]
    iw = us.get("in_window_teammate_usage", {})
    L.append(f"- Off-floor teammate windows (star pull<=120s, window to next sub-in, cap 600s): "
             f"team_windows={iw.get('team_windows')}, player_windows={iw.get('player_windows')}.")
    rows = []
    for role in ("COSTAR", "BACKUP"):
        r = iw.get("by_role", {}).get(role, {})
        rows.append([role, r.get("n"), _fv(r.get("mean_window_min"), 2), _fv(r.get("mean_prior_usage36"), 2),
                     _fv(r.get("mean_rate36"), 2), _fv(r.get("mean"), 3), _ci(r.get("ci_gid"), 3),
                     _ci(r.get("ci_date"), 3), _fv(r.get("p_le0_cons"), 4)])
    L.append("\n" + _table(["role", "n_windows", "win_min", "prior_usg36", "window_usg36", "delta",
                            "CI_gid", "CI_date", "p_le0_cons"], rows))
    fg = us.get("full_game_trigger_vs_control", {})
    rows = []
    for k, r in fg.items():
        rows.append([k, r.get("n"), r.get("n_high"), r.get("n_low"), _fv(r.get("mean_high"), 3),
                     _fv(r.get("mean_low"), 3), _fv(r.get("delta"), 3), _ci(r.get("ci_gid"), 3),
                     _ci(r.get("ci_date"), 3), _fv(r.get("p_cons"), 4)])
    L.append("\n**Full-game trigger vs control (2025-26 + 2026-27 PBP games):**\n")
    L.append(_table(["metric", "n", "n_trig", "n_ctrl", "trig_mean", "ctrl_mean", "delta",
                     "CI_gid", "CI_date", "p_cons"], rows))
    L.append("")
    L.append("## 4. Historical F1/F2 OOS vs B1 real-vig consensus")
    rows = []
    for fold in ("F1", "F2"):
        fd = hs["folds"].get(fold, {})
        for cell in ("ALL_BAND", "STAR_UNDER", "COSTAR_OVER", "BACKUP_OVER", "RISK_TOP_STAR_UNDER"):
            cr = fd.get("cells", {}).get(cell, {})
            for mod in MODEL_NAMES:
                mt = cr.get("models", {}).get(mod)
                if mt:
                    rows.append([fold, cell, mod, mt.get("n"), _fv(mt.get("d_brier")),
                                 _ci(mt.get("ci_gid", {}).get("d_brier")),
                                 _fv(mt.get("d_ll")), _fv(mt.get("p_cons", {}).get("d_ll"), 4)])
    L.append(f"- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; "
             f"gid overlap={hs['folds']['F1'].get('gid_overlap')}/{hs['folds']['F2'].get('gid_overlap')}.")
    L.append("\n" + _table(["fold", "cell", "model", "n", "dBrier", "CI_gid", "dLogLoss", "p_cons_LL"], rows))
    L.append(f"\n- Full per-cell results for all {len(HIST_CELLS)} cells/models in JSON; "
             f"hist pass cells (BOTH F1 & F2 Brier and logloss, CI<0, BH q<=0.05)={len(g['hist_prob_hits'])}.")
    L.append("")
    L.append("## 5. F3 Dec-2026 Real Kalshi Ask Panel (pregame T-60m proxy)")
    fc = f3.get("coverage", {})
    L.append(f"- Band side rows={fc.get('band_rows')}, tickers={fc.get('band_tickers')}, ET dates={fc.get('band_et_dates')}, "
             f"games={fc.get('band_games')}, roles={fc.get('role_counts')}. "
             f"Models fitted on all hist 35-70c band rows, zero refit on F3; baseline = Kalshi mid (B1_live_market proxy), "
             f"taker ROI uses real ask + exact ceil fee with spread<=0.05.")
    rows = []
    for cell in F3_CELLS:
        cr = f3.get("cells", {}).get(cell, {})
        if cr.get("skipped"):
            continue
        ra = cr.get("roi_ALL", {})
        for mod in MODEL_NAMES:
            mt = cr.get("models", {}).get(mod, {})
            re = mt.get("roi_EDGE", {}) if isinstance(mt, dict) else {}
            rows.append([cell, mod, cr.get("n"), _fv(mt.get("d_brier")), _fv(mt.get("d_ll")),
                         _fv(ra.get("roi")), _fv(re.get("roi")), re.get("n") if re else None])
    L.append("\n" + _table(["cell", "model", "n", "dBrier_vs_mid", "dLogLoss_vs_mid", "ROI_ALL", "ROI_EDGE", "n_EDGE"], rows))
    L.append(f"\n- F3 prob pass (Brier+logloss vs mid, CI<0, BH q<=0.05)={len(g['f3_prob_hits'])}; "
             f"F3 taker ROI pass (15+ dates, CI>0, BH q<=0.05)={len(g['f3_roi_hits'])}.")
    L.append("")
    L.append("## 6. F3 Live Early-Foul-Trigger Diagnostic (NON-TRADEABLE)")
    L.append(f"- {live.get('reason')}")
    rows = []
    for cell in ("STAR_UNDER", "COSTAR_OVER", "BACKUP_OVER"):
        r = live.get("cells", {}).get(cell, {})
        tt = r.get("test_trigger", {}) or {}
        hm_ = tt.get("hit_minus_mid", {}) or {}
        rows.append([cell, _fv(r.get("shift_b"), 3), r.get("train_trigger_n"), tt.get("n"), tt.get("n_dates"),
                     _fv(tt.get("hit_rate"), 3), _fv(tt.get("mean_ask"), 3), _fv(tt.get("mean_mid"), 3),
                     _fv(hm_.get("mean"), 3), _ci(hm_.get("ci_date"), 3),
                     _fv((tt.get("vs_mid") or {}).get("d_brier"))])
    L.append("\n" + _table(["cell", "train_b", "train_trig_n", "F3_trig_n", "F3_dates", "hit", "mean_ask",
                            "mean_mid", "hit-mid", "CI_date_hit-mid", "dBrier_vs_mid"], rows))
    L.append(f"\n- Live-trigger mech pass (BH q<=0.05)={len(g['live_trigger_hits'])}; all labeled tradeable=False.")
    L.append("")
    L.append("## 7. Maker Fill-Conditional Diagnostic")
    ma = mk.get("audit", {})
    L.append(f"- {mk.get('note')}; NBA prop rows={ma.get('nba_prop_rows')}, ET dates={ma.get('et_dates')} "
             f"({ma.get('dates')}), games={ma.get('games')}, series={ma.get('series')}, "
             f"role-matched rows={ma.get('role_matched_rows')}, maker_claim_allowed={mk.get('maker_claim_allowed')}.")
    rows = []
    for cname, cr in mk.get("cells", {}).items():
        if cr.get("skipped"):
            continue
        for vname, vr in cr.get("variants", {}).items():
            pt = vr.get("point", {})
            rows.append([cname, vname, pt.get("n"), pt.get("n_fill"), _fv(pt.get("fill_rate"), 3),
                         _fv(pt.get("y_all"), 3), _fv(pt.get("y_fill"), 3),
                         _fv(pt.get("adverse_vs_all"), 4), _fv(pt.get("roi_fill_ceil"), 4),
                         _fv(pt.get("roi_uncond_ceil"), 4)])
    L.append("\n" + _table(["cell", "variant", "n", "n_fill", "fill_rate", "y_all", "y_fill",
                            "adverse_vs_all", "ROI_fill_ceil", "ROI_uncond_ceil"], rows))
    L.append("")
    L.append("## 8. Candidate Features (t2735u) & Multiplicity")
    rows = []
    for c, rec in res["t2735u_candidates"].get("candidates", {}).items():
        r = [c]
        for fold in ("F1", "F2", "F3"):
            v = rec.get(fold, {})
            r.append(_fv(v.get("d_brier")))
        rows.append(r)
    L.append("\n" + _table(["candidate", "F1_dBrier", "F2_dBrier", "F3_dBrier"], rows))
    L.append(f"\n- {res['t2735u_candidates'].get('note')}")
    L.append(f"- Formal multiplicity: tests={g['n_formal_tests']}, strict_pre={res['formal_summary'].get('n_strict_pre')}, "
             f"BH q<=0.05={g['bh_le_005']}, BH family q<=0.05={res['formal_summary'].get('bh_family_le_005')}, "
             f"Holm<=0.05={g['holm_le_005']}; by_family={res['formal_summary'].get('by_family')}.")
    L.append("")
    L.append("## 9. Gates, Frozen Evaluation & Guardrails")
    L.append(f"- Gates: EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}, verdict={g['verdict']}; "
             f"hist_prob_hits={g['hist_prob_hits']}; f3_prob_hits={g['f3_prob_hits']}; f3_roi_hits={g['f3_roi_hits']}; "
             f"live_trigger_hits={g['live_trigger_hits']}; f3_live_quote_coverage_gate={g['f3_live_quote_coverage_gate']}.")
    L.append(f"- frozen_evaluator: `{json.dumps(safe(res.get('frozen_evaluator')), default=str)[:700]}`")
    L.append(f"- blind_recompute: `{json.dumps(safe(res.get('blind_recompute')), default=str)[:700]}`")
    L.append("- Guardrails: zero `translated_main_fair` (fair==ask) rows used; real-vig consensus_main for F1/F2; "
             "real Kalshi asks (pregame T-60m) with spread<=0.05 and exact ceil taker fees for F3; ET slate dates everywhere; "
             "Nov 28-29 excluded; DNP excluded; maker_fill_simulator.py run on shadow_sim.parquet; temp prediction dumps deleted; "
             "no SQLite opened/written; no live wiring/API/secrets/bets/git push.")
    L.append("- Limitations: (1) no NBA PBP for 2023-24/2024-25, so F1/F2 cannot test live hazard/usage mechanisms; "
             "(2) no live in-game NBA player-prop quotes exist locally, so live micro-shock ROI/EDGE is untestable and "
             "the F3 live-trigger piece uses stale pregame prices; (3) shadow_sim maker data cover only 9 ET dates (<15); "
             "(4) historical Kalshi mid is unavailable, so F1/F2 use real-vig consensus_main only.")
    L.append("")
    L.append("## 10. Artifacts")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- Metrics JSON: `research/freebuff_runs/{STEM}.json`")
    L.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    L.append(f"- MASTER_FINDINGS: 5-line verified summary appended (duplicate-guarded)")
    return "\n".join(L) + "\n"


def trigger_counts_summary(trig_all):
    out = {"total": int(len(trig_all))}
    if not len(trig_all):
        return out
    st = trig_all[trig_all["is_star"] == 1]
    out["star_total"] = int(len(st))
    out["prior_match_rate"] = float(trig_all["prior_match"].mean())
    out["all_by_bucket"] = trig_all["bucket"].value_counts().to_dict()
    out["star_by_bucket"] = st["bucket"].value_counts().to_dict()
    out["star_pulled_120s"] = float(st["pulled_120s"].mean()) if len(st) else None
    out["star_pulled_120s_by_bucket"] = st.groupby("bucket")["pulled_120s"].mean().to_dict()
    out["role_counts"] = trig_all["role"].value_counts().to_dict()
    by = {}
    for s in ("2025-26", "2026-27"):
        d = trig_all[trig_all["season"] == s]
        ds = d[d["is_star"] == 1]
        by[s] = {
            "all": int(len(d)), "star": int(len(ds)),
            "all_by_bucket": d["bucket"].value_counts().to_dict(),
            "star_by_bucket": ds["bucket"].value_counts().to_dict(),
            "star_pulled_120s": float(ds["pulled_120s"].mean()) if len(ds) else None,
            "star_pulled_120s_by_bucket": ds.groupby("bucket")["pulled_120s"].mean().to_dict(),
        }
    out["by_season_bucket"] = by
    return out


def main():
    log(f"start SMOKE={SMOKE}")
    pg_all, tg_all, pg_raw = FB.load_combined_box()
    log(f"box loaded: pg_all={len(pg_all):,}, pg_raw={len(pg_raw):,}")
    pg_pref = build_prior_features(pg_all)

    trig_raw, subs, usage, gmeta, pbp_meta = parse_pbp()
    trig_all = prepare_triggers(trig_raw, pg_pref)
    if len(trig_all):
        trig_star = trig_all[trig_all["is_star"] == 1].copy()
        trig_model = trig_all[trig_all["prior_match"].fillna(False)].copy()
        trig_star_model = trig_star[trig_star["prior_match"].fillna(False)].copy()
    else:
        trig_star = trig_all.copy()
        trig_model = trig_all.copy()
        trig_star_model = trig_all.copy()
    trig_counts = trigger_counts_summary(trig_all)
    log(f"triggers: total={trig_counts.get('total')} star={trig_counts.get('star_total')} "
        f"by_season={trig_counts.get('by_season_bucket')}")

    hazard_res = run_hazard_model(trig_star_model, trig_model)
    log("hazard model done")
    usage_res = run_usage_redistribution(trig_star_model, subs, usage, gmeta, pg_pref)
    log("usage redistribution done")

    vig_audit = audit_vig_verification()
    log(f"vig audit: {vig_audit}")
    hist, hist_audit = build_hist_panel(pg_pref)
    log(f"hist panel: {hist_audit}")

    live_audit = audit_live_quotes_and_global_f3()
    log(f"live/global F3 audit done")
    f3, f3_audit = load_f3_panel(pg_raw, pg_pref)
    if f3 is None:
        f3 = pd.DataFrame()
    log(f"F3 panel: { {k: v for k, v in f3_audit.items() if k not in ('band_by_date',)} }")

    tests = []
    hist_res = run_hist_study(hist, tests)
    f3_res, f3_band, f3_state, f3_thr = run_f3_study(f3, hist, tests)
    if f3_band is None:
        f3_band = pd.DataFrame()
    f3_res_json = {k: v for k, v in f3_res.items() if k != "predictions"}
    t2735u_res = run_t2735u(hist, f3_band if len(f3_band) else None, tests)
    live_diag = run_live_trigger_diag(hist, f3_band if len(f3_band) else None, trig_all, tests)
    maker_res = run_maker_sim(f3_band if len(f3_band) else None, tests)
    formal_summary = apply_multiplicity(tests)
    log(f"formal tests={formal_summary['n_formal_tests']} bh={formal_summary['bh_le_005']} holm={formal_summary['holm_le_005']}")

    res = {
        "study": STUDY, "stem": STEM,
        "title": "Live In-Game NBA Early Foul-Trouble Micro-Shock (2nd Q1 / 3rd Q2 / 4th Q3) -> Star Minutes-Hazard Cliff & Co-Star Usage Redistribution (35-70c)",
        "generated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "seed": SEED, "bootstrap_B": B_BOOT,
        "data_coverage": {
            "pbp": pbp_meta, "hist_panel": hist_audit, "f3_panel": f3_audit,
            "live_quotes": live_audit, "vig_audit": vig_audit,
        },
        "mechanism": {"trigger_counts": trig_counts, "hazard": hazard_res, "usage": usage_res},
        "hist_study": hist_res,
        "f3_study": f3_res_json,
        "f3_live_trigger_diag": live_diag,
        "maker_sim": maker_res,
        "t2735u_candidates": t2735u_res,
        "formal_tests": tests,
        "formal_summary": formal_summary,
        "gates": {},
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "synthetic_ask_roi_claims": 0,
            "real_vig_consensus_main_used_hist": True,
            "real_kalshi_asks_used_f3": True,
            "et_slate_date_joins": True,
            "nov_28_29_excluded": True,
            "dnp_excluded_f3": True,
            "maker_fill_simulator_run": True,
            "maker_claim_allowed": False,
            "live_in_game_prop_quotes_available": False,
            "live_roi_or_edge_claimed": False,
            "temp_prediction_dumps_deleted": True,
            "no_sqlite_opened_or_written": True,
            "no_live_wiring_api_secrets_bets_git_push": True,
        },
        "limitations": [
            "No NBA PBP available locally for 2023-24 or 2024-25; F1/F2 only test pregame foul-trouble risk priors vs real-vig consensus_main.",
            "No live in-game NBA player-prop Kalshi quotes exist in allowed local inputs (quote_time_log NBA rows 100% pregame); live micro-shock ROI/EDGE cannot be certified.",
            "F3 live-trigger piece uses pregame T-60m real asks as a stale-price proxy and is labeled non-tradeable.",
            "maker_fill_simulator shadow_sim NBA prop rows cover only 9 ET dates (<15), so maker results are diagnostic only.",
            "Historical Kalshi mid is unavailable locally; F1/F2 benchmark is real-vig consensus_main, while F3 uses real Kalshi mid as the Kalshi-mid baseline.",
        ],
    }
    gates = compute_gates(res, tests, formal_summary)
    res["gates"] = gates
    res["verdict"] = gates["verdict"]
    log(f"gates: verdict={gates['verdict']} EDGE={gates['EDGE']} DEPLOYABLE={gates['DEPLOYABLE_FIX']} "
        f"hist_hits={len(gates['hist_prob_hits'])} f3_prob_hits={len(gates['f3_prob_hits'])} "
        f"f3_roi_hits={len(gates['f3_roi_hits'])}")

    fsum, blind_sum = run_frozen_eval(f3_band if len(f3_band) else None)
    res["frozen_evaluator"] = fsum
    res["blind_recompute"] = blind_sum
    res["runtime_sec"] = round(time.time() - T0, 1)

    payload = safe(res)
    OUT_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    OUT_MD.write_text(build_report(payload), encoding="utf-8")
    log(f"wrote {OUT_JSON.name} and {OUT_MD.name}")
    if not SMOKE:
        append_master(payload)
    else:
        log("SMOKE run: skipped MASTER append")
    print(json.dumps({
        "verdict": gates["verdict"], "EDGE": gates["EDGE"],
        "DEPLOYABLE_FIX": gates["DEPLOYABLE_FIX"],
        "formal_tests": gates["n_formal_tests"], "bh_le_005": gates["bh_le_005"],
        "holm_le_005": gates["holm_le_005"],
        "hist_prob_hits": len(gates["hist_prob_hits"]),
        "f3_prob_hits": len(gates["f3_prob_hits"]), "f3_roi_hits": len(gates["f3_roi_hits"]),
        "f3_live_quote_coverage_gate": gates["f3_live_quote_coverage_gate"],
        "triggers": trig_counts.get("total"), "star_triggers": trig_counts.get("star_total"),
        "pbp_games": pbp_meta.get("games_parsed"),
        "hist_band_rows": hist_audit.get("band_rows_yes_no"),
        "f3_band_rows": f3_audit.get("featured_band_side_rows"),
        "f3_band_dates": f3_audit.get("featured_band_et_dates"),
        "frozen_metrics": fsum.get("metrics"), "blind_result": (blind_sum or {}).get("result"),
        "runtime_sec": res["runtime_sec"],
    }, indent=2), flush=True)


if __name__ == "__main__":
    main()
